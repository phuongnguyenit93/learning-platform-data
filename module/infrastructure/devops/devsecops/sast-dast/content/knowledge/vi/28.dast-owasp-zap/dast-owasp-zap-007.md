# Lựa chọn chính sách active scan và giới hạn tác động

Một nhóm DevSecOps muốn đưa **OWASP ZAP** vào pipeline DAST cho ứng dụng Spring Boot. Nhóm đã có staging và tài khoản test nên quyết định “bật tất cả active scan rules, attack strength cao nhất, rồi để scanner chạy đến khi xong”. Sau vài phút, ứng dụng tạo hàng nghìn bản ghi đơn hàng giả, gửi nhiều email qua một tích hợp chưa được mock và làm hàng đợi xử lý xuất báo cáo bị nghẽn. Chưa chắc scanner đã tìm ra lỗ hổng nghiêm trọng, nhưng **phép kiểm thử đã gây tác động ngoài dự kiến**.

Cách làm đúng không phải bỏ DAST. Cần **thiết kế chính sách active scan theo rủi ro**: chọn loại phép kiểm, phương thức HTTP, route, user/role, trạng thái dữ liệu, độ mạnh và ngưỡng rule, số request, tốc độ, thời hạn, điều kiện dừng và biện pháp xử lý khi xảy ra sự cố. Một chính sách tốt còn phải nêu **những gì không được kiểm** và kỹ thuật thay thế cho các đường nghiệp vụ có nguy cơ gây tác động.

Bài **“Lựa chọn chính sách active scan và giới hạn tác động”** thuộc chương **DAST với ZAP** của module **DEVSECOPS_SAST_DAST**. Mục tiêu module là **phân biệt SAST với DAST**, phát hiện điểm yếu trong **mã nguồn và ứng dụng đang chạy**, thực hành **Semgrep, CodeQL, ZAP** và đưa các phép kiểm vào **CI/CD**. Trong bài này, ZAP là công cụ DAST đang thực hiện request đến ứng dụng; SAST và kiểm thử tích hợp cung cấp thông tin bổ sung nhưng không thay quy trình kiểm soát tác động.

> **Nguyên tắc bắt buộc:** Active scan có thể tạo hoặc sửa dữ liệu, gửi nhiều request và kích hoạt chức năng ngoài ý muốn. Chỉ chạy trên **mục tiêu và hành động đã được cho phép**, với dữ liệu giả, phạm vi tối thiểu, ngân sách rõ ràng, khả năng giám sát và dừng khẩn cấp. **Giảm attack strength không tự bảo đảm an toàn**; quy tắc và endpoint vẫn phải được kiểm theo side effect.

Tài liệu trình bày các thao tác/đoạn cấu hình ở mức tham khảo, không thực thi quét thật. Tên tùy chọn trong giao diện, scan policy, Automation Framework, rule IDs và flags có thể thay đổi theo **ZAP phiên bản, add-on, phương thức cài đặt và scan mode**; phải đối chiếu tài liệu đúng bản và xác minh effective configuration trước khi chạy trong môi trường thực.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **passive scan, active scan, spider/discovery, API import, manual API tests** và phạm vi đảm bảo của từng cách.
2. Xác định **quyền kiểm thử**, target allowlist, owner, cửa sổ quét và giới hạn cấm đối với staging/production.
3. Phân loại operation theo **side effect**, idempotency, authentication, tenant, dữ liệu nhạy cảm và phụ thuộc bên ngoài.
4. Chọn ZAP **active scan policy** gồm nhóm rule, trạng thái enabled, threshold, attack strength và tham số phù hợp; hiểu các giới hạn của chúng.
5. Thiết kế **contexts, scope, excludes, users, sessions, CSRF handling** và kiểm tra scanner thực sự tới đúng endpoint.
6. Ước tính **ngân sách request, concurrency, delay, timeout, scan duration** và biết vì sao chúng không phải hard safety cap nếu không được giám sát độc lập.
7. Dựng môi trường test tạm với **synthetic data, fake payment/email/queue integrations, resource quotas, cleanup** và stop switch.
8. Triển khai scan theo **các giai đoạn tăng mức tác động**, không nhảy thẳng đến cấu hình “mạnh nhất”.
9. Đọc ZAP alerts theo **risk/confidence và request/response evidence**, phân biệt false positive và những kết quả chưa kiểm đủ.
10. Đưa active scan vào **CI/CD** với integrity gate, side-effect monitoring, report provenance và fail-closed khi quét không hoàn tất.
11. Dùng **Semgrep/CodeQL SAST, regression API tests và kiểm thử thủ công** bù các phần ZAP không nên hoặc không thể tự quét.
12. Viết policy/runbook và kiểm tra offline bằng unit tests trước khi cấp quyền chạy scanner thật.

## 1. Active scan là gì và vì sao nó đặc biệt rủi ro?

**DAST** gửi request tới hệ thống đang chạy để xem ứng dụng thực phản ứng ra sao. Trong ZAP, **active scanning** chủ động thăm dò các biến thể request/input nhằm kiểm những lớp yếu điểm mà việc chỉ nhìn response thông thường khó phát hiện.

Sự khác biệt cốt lõi:

- Passive scan chủ yếu **quan sát những request/response đi qua ZAP**, không tự cần sửa input để kiểm rule passive. Tuy vậy, **tạo traffic để passive scan có dữ liệu** (spider, script hoặc browser) vẫn có thể làm thay đổi trạng thái.
- Active scan **gửi thêm request thăm dò** đến target, có thể đổi parameter, path, header, body hoặc các đầu vào khác tùy rule và chế độ hỗ trợ.
- Spider/AJAX spider và API import là **khám phá/thu thập đường đi**, không nên đồng nhất với active testing; việc khám phá tự động cũng có thể tác động một app cấu hình sai hoặc có GET không an toàn.
- Manual/API regression test dựa trên **business oracle** có thể kiểm object ownership/state tốt hơn scanner tổng quát, nhưng cũng cần scope và safeguards riêng.

### 1.1. Bảng so sánh

| Hoạt động | Điều công cụ làm | Rủi ro cần xét | Giá trị |
| --- | --- | --- | --- |
| Passive scan trên traffic đã tạo | Đọc thông tin HTTP có sẵn | Thu thập cookie/PII trong log, traffic generation | Headers, cookie flags và một số dấu hiệu |
| Traditional spider | Truy theo liên kết/URL | GET kích hoạt write, logout, traffic lớn | Phát hiện URL có thể truy cập |
| AJAX spider/browser crawling | Điều khiển giao diện và script | Click gây POST/side effects, browser state | Trang động và route render phía client |
| OpenAPI import | Đọc mô tả operations | Mô tả không bảo đảm endpoint reachable | Lập inventory API |
| Active scan | Gửi request thăm dò theo policy | State change, overload, external integrations | Tìm lỗi qua phản ứng runtime |
| Targeted API test | Kiểm operation/role/object được định nghĩa | Phụ thuộc test dữ liệu và state | Authz/BOLA/business rules có oracle |

### 1.2. “Passive-only” không có nghĩa toàn bộ job không gửi request

Một job ZAP baseline có thể khám phá trang rồi áp dụng passive rules. Nếu chỉ tập trung vào câu “passive rules không tấn công”, người vận hành dễ bỏ qua **tác động của bước tạo traffic**. Trước khi chạy bất kỳ job nào, hãy kiểm xem workflow có:
- Spider/AJAX spider hay browser script không?
- Import API có tự gửi request không?
- Authentication script có gọi login/logout và tạo session không?
- Hooks/checks có gọi POST/PUT/PATCH/DELETE không?
- HTTP methods không chuẩn hoặc GET có side effect không?
- Follow redirects sang domain ngoài scope không?

**Policy an toàn phải bao trùm cả pipeline tạo traffic**, không chỉ phần active rules.

## 2. SAST và DAST đóng vai trò khác nhau trong việc giới hạn tác động

Một SAST rule có thể cảnh báo việc nối input vào SQL query hoặc gọi HTTP client từ URL do người dùng cung cấp. Nó **không cần gửi request vào service đang chạy** để tìm pattern đó. Ngược lại, ZAP kiểm hành vi thực nhưng có thể cần dữ liệu và request kích hoạt runtime path.

| Câu hỏi | SAST (Semgrep/CodeQL) | DAST (ZAP) |
| --- | --- | --- |
| Unsafe SQL construction? | Có thể phân tích source/sink khi rule/query hỗ trợ | Có thể thăm dò runtime nếu endpoint an toàn để test |
| HTTP session cookie thực thiếu flag? | Chỉ suy từ source/config | Quan sát response thực qua proxy |
| SSRF qua outbound request? | Tìm source→outbound sink, configuration | Thăm dò có kiểm soát, nguy cơ outbound side effects |
| BOLA cross-tenant? | Guard patterns/structural review có giới hạn | Không tự biết object ownership nếu thiếu oracle |
| Payment double-charge? | Có thể review logic | **Không chủ động thử tùy tiện**; integration mock/manual oracle |
| Credential hardcoded? | Secrets/SAST scan phù hợp | Không phải mục tiêu chính của active DAST |
| Config của gateway/WAF? | Code/config review | Quan sát behavior ở đúng staging topology |

Đừng đặt yêu cầu “ZAP phải tìm mọi lỗ hổng SAST tìm” hoặc “CodeQL thay hoàn toàn test runtime”. Khi ZAP không thể active scan một operation vì nguy cơ tác động, vẫn có thể dùng **unit/integration/SAST/manual review** để giảm khoảng trống.

## 3. Bắt đầu từ ranh giới ủy quyền, không phải nút Start Scan

Trước mỗi lần quét cần có **authorization record** rõ:
- Ai sở hữu target và đồng ý test?
- Hostname, scheme, port, environment và paths nào nằm trong scope?
- Có proxy/CDN, internal services hoặc third-party hosts đi theo redirects?
- Loại scan nào được phép: passive, spider, active từng nhóm rule?
- Tài khoản/role/tenant nào dùng được?
- Có quyền tạo/sửa/xóa dữ liệu giả ở endpoint nào?
- Có khung thời gian, request budget, người trực sự cố?
- Những endpoints, integrations và data nào tuyệt đối không chạm?
- Ai có quyền dừng scan; dừng ở ZAP hay cần chặn network?
- Artifacts và traffic logs được lưu/che dữ liệu/hủy thế nào?

### 3.1. Ví dụ bản ủy quyền (mô tả nội bộ)

```yaml
# Governance record minh họa; KHÔNG phải ZAP configuration.
authorization:
  ticket: "DAST-TRAINING-028"
  approved_by: "service-owner-and-appsec"
  environment: "isolated-staging"
  allowed_hosts: ["staging.example.test"]
  allowed_networks: ["test-only-network"]
  allowed_roles: ["buyer-a-test", "buyer-b-test"]
  permitted_modes: ["passive", "targeted-active-approved"]
  explicitly_prohibited:
    - "production-hosts"
    - "real-payment"
    - "bulk-delete"
    - "real-email-or-webhook-delivery"
    - "cross-tenant-data-not-in-fixtures"
  time_window: "approved-maintenance-window"
  on_call_owner: "staging-service-owner"
  maximum_observed_requests: "set-approved-numeric-budget"
  stop_conditions: "see-dedicated-runbook"
  cleanup_policy: "lease-ttl-and-reconciliation"
```

Một file do PR tự viết `approved_by: ...` **không chứng minh có quyền thực hiện kiểm thử**. Approval phải đến từ nguồn quản trị tin cậy. Dữ liệu giả/host giả trong ví dụ **không chỉ định một site thật được quét**.

### 3.2. Phân biệt môi trường được cấp phép và production

**Ưu tiên một staging riêng biệt** có cấu hình tương tự production ở những phần cần kiểm, nhưng có dữ liệu và integrations được cách ly. Chỉ vì một tổ chức sở hữu production không có nghĩa scanner được tùy tiện thử mọi endpoint ở production. Test trên production, nếu thật sự cần, phải có scope, phê duyệt, phép kiểm giới hạn và kế hoạch incident cụ thể hơn.

## 4. Mô hình đe dọa của chính phép thử active scan

Không chỉ ứng dụng có rủi ro; **scanner cũng có thể trở thành nguồn gây hại vô tình**:

1. **State mutation:** Tạo, sửa, đóng, hủy hoặc xóa bản ghi.
2. **Financial side effect:** Kích hoạt thanh toán, hoàn tiền, billing hooks.
3. **Messaging side effect:** Gửi email, SMS, notification, webhook.
4. **Async fan-out:** Tạo queue jobs, exports, image processing, callbacks.
5. **Resource exhaustion:** Nhiều request, CPU, DB connections, disk/log growth.
6. **Security controls triggered:** Lockout, rate limits, anti-bot, WAF rules.
7. **Authentication/session disruption:** Token hết hạn, logout liên tục, invalid CSRF.
8. **Cross-tenant contamination:** Scanner hoạt động dưới account không có data fixture tách biệt.
9. **External network exposure:** Request gửi đến third parties, callback ra Internet.
10. **Sensitive report capture:** HTTP bodies/tokens/PII bị ghi vào HAR/report.
11. **Residual test assets:** Container, queue messages, temporary credentials không được dọn.
12. **Misleading security gate:** Tool bị hủy nhưng report rỗng được hiểu là không có lỗ hổng.

### 4.1. Phân biệt xác suất và mức tác động

Một endpoint chỉ có rủi ro side effect thấp trong staging không đồng nghĩa an toàn trong production. Tương tự, một request chỉ tác động đến fake email ở staging vẫn có thể gây **availability impact** nếu tạo 100.000 messages. Hãy đánh giá **tác động lớn nhất có thể xảy ra**, không chỉ “payload này trông vô hại”.

## 5. Phân loại operation trước khi tạo scan policy

Từ OpenAPI, route map, source review và logs staging, xây **operation inventory**.

| Lớp | Đặc điểm | Chính sách mặc định đề xuất |
| --- | --- | --- |
| **READ-PURE** | GET/HEAD chỉ đọc, đã xác minh không tạo side effects | Có thể cân nhắc active tests giới hạn |
| **READ-STATEFUL** | GET kích hoạt export/mark-as-read/cache update | Chỉ passive/targeted tests sau review |
| **WRITE-REVERSIBLE** | POST/PUT/PATCH tạo hoặc sửa fixture có thể rollback | Cần sandbox, snapshot/cleanup, hạn chế rules |
| **WRITE-IRREVERSIBLE** | Payment/refund/external email/bulk delete | **Không active auto-scan** nếu chưa thiết kế mock và approval |
| **PRIVILEGED** | Admin/support/tenant management | Scope và role được phép riêng; không tự dùng admin token |
| **RESOURCE-HEAVY** | Upload/compute/export/search expensive | Strict request/time budgets; có thể chỉ test thủ công |
| **EXTERNAL-CALLBACK** | Fetch URL, webhook, integration | Fake/mock outbound; egress isolation, không mở Internet |
| **UNKNOWN** | Chưa rõ side effect hoặc owner | **Default deny** cho active scan |

**HTTP method không phải bằng chứng về side effect.** Một GET có thể xóa dữ liệu vì bug thiết kế; một POST có thể là read-only query. Phải xác minh semantics nghiệp vụ, các background effects và mọi redirect.

### 5.1. Ví dụ với `orders-api`

| Operation | Role | State effect | Active policy đề xuất |
| --- | --- | --- | --- |
| `GET /api/health` | public | Read only | Low-impact passive/targeted |
| `GET /api/orders/{id}` | buyer | Read, cần owner check | Targeted auth/oracle test; limited active nếu approved |
| `GET /api/orders/search` | buyer | Search/DB load | Bounded parameter tests, strict request quota |
| `POST /api/orders` | buyer | Create | Exclude automated fuzzing; mock/snapshot và dedicated test |
| `PATCH /api/orders/{id}` | buyer | State transition | Dedicated integration test, không scan tự do |
| `POST /api/payments/charge` | privileged | Financial | **Excluded** nếu không có fake gateway |
| `POST /api/exports` | support | Async fan-out | Exclude active auto-scan; fake queue regression |
| `DELETE /api/admin/users/{id}` | admin | Destructive | **Denied** |
| `POST /api/webhooks/test` | admin | External delivery | Fake outbound only, thường exclude |
| `GET /api/reports/heavy` | support | CPU/DB expensive | Cần rate/cost-specific approval |

Đây là ma trận **minh họa**, không là khuyến nghị cho một business thật. Nếu service implementation khác, classification cũng khác.

### 5.2. “Exclude active” khác “không kiểm bảo mật”

Một operation bị cấm active scan có thể vẫn được kiểm bằng:
- SAST source-to-sink và rule review.
- Unit/integration tests với mocks.
- API tests một vài case do con người phê duyệt.
- Authz checks trên test accounts.
- Security config review.
- Replay requests đã sanitization trong sandbox.
- Manual penetration test có scope/time window riêng.

Báo **coverage limitation và phép thử thay thế**, không đánh dấu “not vulnerable” chỉ vì đã exclude.

## 6. Policy active scan gồm những lớp cấu hình nào?

Một **ZAP active scan policy** thường quản lý loại scanner/rule được chạy, ngưỡng và cường độ tùy phiên bản. Nhưng an toàn tổng thể còn phụ thuộc **context, URL scope, user, timeouts, concurrency, scan orchestration và môi trường** bên ngoài policy object.

| Lớp | Quyết định | Sai lầm thường gặp |
| --- | --- | --- |
| Target scope | Host/path/operations nào có thể nhận request | Regex quá rộng, redirect sang host khác |
| Context | Tập URLs, auth method, session management | Quét nhầm unauthenticated area |
| Scan policy | Active rule groups và IDs được bật | Bật tất cả vì “coverage 100%” |
| Alert threshold | Độ nhạy/điều kiện cảnh báo của rule | Tưởng High threshold làm request an toàn |
| Attack strength | Độ mạnh/số lượng biến thể test theo rule | Tưởng Low luôn không gây write |
| Input vectors | Parameter/query/body/header/cookie/path nào được test | Fuzz token, correlation IDs hoặc CSRF sai |
| Users and roles | Principal/tenant scan identity | Admin user quét toàn app |
| Concurrency/delay | Số request song song và khoảng nghỉ | Spike traffic hoặc saturate DB |
| Duration/limits | Max duration/rule budget/alert count | Dựa vào soft cap mà không monitor |
| Monitoring | Request rates, 5xx, CPU, state changes | Không phát hiện overload kịp thời |
| Completion | Scan/report status và scope reached | Tool timeout nhưng gate PASS |
| Cleanup | Data, tokens, ZAP process, namespaces | Tài nguyên test tồn tại vô hạn |

**Không đặt mọi thứ vào một file YAML rồi tin scanner tự thực thi hết.** Một số giới hạn do ZAP hỗ trợ trực tiếp, số khác phải thực hiện bằng **proxy/network quota, CI scheduler, application controls và reconciler**.

## 7. Chọn nhóm active rules dựa trên rủi ro ứng dụng

Trước khi bật một active rule, người quản trị cần đọc **rule documentation** và xác định:

- Rule kiểm weakness nào? Có CWE/OWASP mapping liên quan không?
- Nó gửi loại request gì, thay input nào?
- Có test variations nào có thể mutate business state?
- Rule có gọi thêm network endpoints, injection helpers hoặc callbacks không?
- Có thể chỉ chạy với **allowlisted operations**?
- Có cần test account có quyền ghi không?
- Expected false positives/false negatives là gì?
- Có thể xác minh bằng **positive/negative controls** trong lab?
- Có chồng với SAST hoặc API test khác không?
- Bao nhiêu requests tối đa thực tế trên target shape?
- Rule có được hỗ trợ trong ZAP version/add-on đang dùng không?

### 7.1. Những nhóm cần cân nhắc khác nhau

| Kiểm tra | Giá trị | Rủi ro thao tác | Cách lựa chọn |
| --- | --- | --- | --- |
| Reflected input handling | Dấu hiệu injection/XSS ở runtime | Tăng nhiều request, có thể đưa chuỗi lạ vào state | Bounded read-only endpoints, passive + targeted |
| SQL injection behavior | Dấu hiệu server/query xử lý input không an toàn | DB load, query side effects tùy endpoint | Ưu tiên source analysis, staging isolation, strict policy |
| Path traversal | Truy cập file ngoài scope | Có thể tạo response nhạy cảm | Chỉ môi trường giả/file sandbox, tránh prod |
| SSRF-related probes | Outbound request behavior | Callback, external fetch/egress | Egress deny + mock destination, thường specialized test |
| Authentication/session tests | Cookie/auth response | Login storms, lockout, token leakage | Dedicated auth tests, quotas, fake identities |
| HTTP misconfiguration | Headers/cache/CORS | Passive observation thường đủ cho một số checks | Ưu tiên passive trước |
| Deserialization/complex parsing | Runtime error/danger signals | Crash, resource use, unsafe object handling | Lab-specific bounded tests hoặc SAST/manual |
| State-changing routes | Bất kỳ rule nào trên POST/PATCH/DELETE | Thay nghiệp vụ ngay cả khi payload vô hại | Default exclude, dedicated test plan |

Các mục trên là **lớp rủi ro**, không phải tên chính thức của từng ZAP rule. Không tự giả mạo rule IDs. Lấy IDs và tài liệu của add-on thực tế trước khi cho phép active testing.

### 7.2. “Bật hết” không phải bằng chứng coverage cao

Một rule chỉ được bật nhưng:
- URL không reachable.
- Scanner chỉ gặp login redirect.
- Parameter bị exclude.
- Input vector không có.
- Scan bị timeout trước khi đến rule.
- Side-effect guard chặn request.
- Tính năng ứng dụng chưa bật ở staging.

Thì không thể kết luận lớp lỗi đó đã được kiểm. **Rule enabled ≠ rule executed successfully ≠ vulnerability absent.**

## 8. Attack strength và alert threshold: hai nút khác mục đích

Trong ZAP, một số active rules chịu ảnh hưởng từ **Attack Strength** và **Alert Threshold**. Semantics phụ thuộc rule/version, không nên coi hai tham số là lớp bảo vệ thay cho **sandbox và phân loại operation**.

- **Attack strength** thường điều chỉnh độ rộng/cường độ thăm dò; cao hơn có thể tăng biến thể request, thời gian và side effects.
- **Alert threshold** ảnh hưởng tiêu chí tạo alert theo rule, nên có thể đổi precision/noise. Threshold cao hơn **không bảo đảm request an toàn hơn**.

| Điều chỉnh | Có thể ảnh hưởng | Không được giả định |
| --- | --- | --- |
| Attack strength tăng | Số biến thể request, thời gian | Rule nào cũng tăng requests tỷ lệ cố định |
| Attack strength giảm | Ít biến thể hơn | POST hoặc GET stateful trở thành an toàn |
| Alert threshold tăng | Ít alerts hơn tùy rule | Ít request hoặc không kích hoạt nghiệp vụ |
| Alert threshold giảm | Nhạy hơn, nhiều nghi vấn | Mỗi nghi vấn đều là lỗ hổng thật |
| Disable rule | Rule đó không chạy | Các rules khác không gây side effects |
| Bật rule | Rule có thể được thực thi | Rule đã hoàn tất và kiểm được mọi case |
| Dùng default policy | Baseline từ tool | Phù hợp tất cả ứng dụng và quyền test |

Tên mức và defaults khác theo ZAP version, add-on và rule. Không coi enum hoặc ý nghĩa “High” là ổn định xuyên phiên bản.

### 8.1. Quy trình chọn strength

1. Chọn **read-only operations đã review** trước.
2. Khởi đầu bằng subset rules có cơ chế đã hiểu.
3. Dùng strength thận trọng trong môi trường tạm có dữ liệu giả.
4. Đo requests, throughput, p95 latency, 5xx, queue growth và state diffs.
5. Chỉ tăng từng tham số sau khi đã có evidence và approval.
6. Nếu rule khó hạn chế tác động, chuyển sang **manual/integration test** có scope riêng.
7. Đánh giá true-positive gain so với cost và side effects.
8. Không hạ alert threshold/severity để thay đổi màu gate mà không quản trị.

### 8.2. Ví dụ đo khác biệt

Cùng 5 GET endpoints trong staging giả:
- Policy A sinh 350 requests, xác minh 2 findings thật.
- Policy B sinh 1.600 requests, xác minh thêm 1 finding thật.
- Policy B đồng thời gây tăng 5xx và DB connection saturation.

Không thể chỉ nói B tốt hơn vì tìm thêm issue; nếu B vượt **stop conditions**, đó là phương án **không được phép**. Đây là số liệu minh họa, không phải benchmark chính thức của ZAP.

## 9. Context, scope, excludes và kiểm chặn ngoài ZAP

ZAP **Context** nhóm các URLs và có thể bao gồm authentication/session/user settings. Nhưng context đúng **không tự** tạo giới hạn method, tenant, side effects hoặc outbound network đủ mạnh.

### 9.1. Những câu hỏi bắt buộc

- Chỉ `https://staging.example.test` được phép hay có nhiều host?
- Redirect sang SSO, CDN hoặc third party có được phép follow?
- Include/exclude regex có match nhầm hostname?
- `GET` và `POST` cùng path có policy khác nhau không?
- Có URL thực chất tạo export/báo cáo dù method GET?
- Cookie và token có bị chọn làm input vector không?
- Có WebSocket/GraphQL operations mà scan plan chưa mô tả?
- Có static asset liên kết ngoài?
- Có URL query làm scanner tạo vô hạn URLs?
- Network/gateway có chặn **mọi host ngoài allowlist** độc lập với scanner không?

### 9.2. Ví dụ operation allowlist

| Operation | In target scope | Active scan | Lý do |
| --- | --- | --- | --- |
| `GET /api/products` | Có | Giới hạn | Read-only và cost bounded |
| `GET /api/orders/{id}` | Có | Chỉ fixture A/B | Ownership, data sensitivity |
| `POST /api/orders` | Chỉ integration | **Không generic active** | Tạo order |
| `POST /api/payments/charge` | Không | Không | Financial side effect |
| `DELETE /api/admin/users/{id}` | Không | Không | Destructive |
| `GET /reports/heavy` | Có nếu approved | Thường không | CPU/DB expensive |
| `GET /logout` | Không active | Không | Thay session state |

**Regex URL không phải method-aware policy.** Nếu bản ZAP/scan mode không hỗ trợ giới hạn theo method như cần, thiết lập reverse proxy allowlist hoặc **không chạy generic active scan** trên bề mặt đó.

### 9.3. Chống scope regex sai

Không so host bằng `url.includes("example.test")`: một host có tên chứa chuỗi này không nhất thiết là host được phép.

- Parse scheme/host/port, dùng canonical hostname exact match.
- Chỉ định rõ path prefixes.
- Test positive/negative URLs trước.
- Kiểm encoded slash, redirects, host aliases.
- Chặn outbound ở network layer.
- Log các request gateway block để điều chỉnh policy.
- Mọi host ngoài scope phải **deny**, không chỉ bỏ khỏi dashboard.

Một YAML mô tả `allowed_hosts` là **yêu cầu**; phải xác minh nó được enforcement, không chỉ tồn tại ở file.

## 10. Discovery và import API: biết URL chưa nghĩa là kiểm được

ZAP có thể thu URL qua traffic proxy, spider, AJAX spider, OpenAPI hoặc add-ons tương ứng. Nhưng API description **không tự cho biết**:
- Tài khoản nào được phép truy cập operation.
- Object nào thuộc principal nào.
- Dữ liệu request hợp lệ.
- Các state transitions.
- Rate limit/cost.
- Side effects.
- Test oracle cho response.
- CSRF/session mechanics.
- Feature flags ở staging.

### 10.1. Phân biệt năm trạng thái

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Listed** | Operation có trong API description |
| **Discovered** | ZAP biết URL/path |
| **Reached** | Request đến đúng handler với session hợp lệ |
| **Tested** | Phép kiểm phù hợp đã hoàn tất |
| **Verified finding** | Bằng chứng được triage, không chỉ alert auto |

Một route chỉ có trong OpenAPI nhưng chưa reached **không được tính là tested**.

### 10.2. Discovery cũng có side effects

Các tình huống cần review:
- GET chứa “unsubscribe”.
- GET export tạo background task.
- Browser load tự gửi form hoặc analytics events.
- Login flow tạo token/session mỗi lần.
- Redirect tới external host.
- Query kích hoạt xử lý nhiều dữ liệu.

Nếu chưa biết side effects, không chạy spider/AJAX browser với toàn bộ links; ưu tiên route inventory đã review và **seed traffic giới hạn**.

## 11. Authentication, CSRF, session và nhiều roles

Một scan không đánh giá API private nếu mọi request trả `302 /login`, `401` hoặc `403` do session/harness sai. Ngược lại, HTTP 403 trong **negative authorization test** có thể là kết quả hợp lệ; cần biết thao tác nào và principal nào đang được kiểm.

### 11.1. Healthcheck trước active scan

1. Tài khoản buyer A synthetic đăng nhập theo approved flow.
2. Gọi `GET /api/me` để xác nhận user ID, tenant, role.
3. Gọi `GET /api/orders/A1` và nhận dữ liệu A1 giả.
4. Gọi `GET /api/orders/B2` bằng session A; không lộ B2.
5. Kiểm CSRF/session refresh không liên tục gây login storms.
6. Kiểm logout/re-auth không tạo unwanted side effects.
7. Kiểm session còn đúng trong scan window.
8. Chỉ đánh dấu `AUTH_VALIDATED` khi có evidence.
9. Không lưu bearer token hoặc raw cookies trong artifacts.
10. Revoke temporary credentials khi scan hoàn tất/hủy.

### 11.2. Tách scan theo principal thay vì dùng admin cho mọi việc

- Buyer A chỉ được scan operation buyer A có fixture.
- Buyer B có run và data riêng nếu cần.
- Support/admin có scope được duyệt riêng, thường chỉ passive/targeted.
- Không dùng một admin token cho toàn bộ active rules.
- Tách report, audit và quotas theo identity/run ID.
- Không trộn data tenants trong cùng log.

### 11.3. Input vectors cần chặn hoặc tách kiểm

Các giá trị như `Authorization`, `Cookie`, CSRF token, idempotency key, webhook signature, correlation ID, resource owner IDs hoặc file upload binary có thể làm scan sai auth hoặc tăng tác động. Cần:
- Kiểm input vectors/rules theo phiên bản.
- Tránh fuzz token/session và fields có side effects.
- Với trường cần kiểm, tạo targeted test harness có oracle riêng.
- Nếu không giới hạn được input vectors, **không cho generic active scan** ở operation đó.

## 12. Stateful workflows: không tự active fuzz toàn bộ chuỗi nghiệp vụ

Một quy trình mua hàng có thể cần tạo draft, thêm hàng, xác nhận, thanh toán, hoàn thành và hoàn tiền. Với generic active scan trên mọi operation, biến thể request có thể:
- Tạo nhiều orders, retries hoặc idempotency keys mới.
- Kích hoạt thanh toán, fraud checks, notifications.
- Làm queue/worker xử lý nhiều jobs.
- Tạo trạng thái không thể rollback.
- Làm dữ liệu của test case sau khác điều kiện ban đầu.
- Vô hiệu account do lockout/antifraud.

### 12.1. Dùng controlled integration tests cho mutation

1. Tạo snapshot fixture của database/queues.
2. Mock payment, email, SMS, webhook và object storage.
3. Dùng test account/tenant rõ.
4. Gửi **một request hoặc số lượng nhỏ có kiểm soát**.
5. Kiểm state transition và side effects đúng oracle.
6. Đưa ứng dụng về trạng thái ban đầu.
7. Đối chiếu audit log với số request dự kiến.
8. Nếu không reset được, dừng và ghi `NOT_TESTED_SAFETY_CONSTRAINT`.

Không cố tăng attack strength để “bù” business oracle. Phép thử có thể được hỗ trợ bằng ZAP proxy ghi HTTP, nhưng chính **integration test** chịu trách nhiệm về assertions.

## 13. Ngân sách request: ước tính không phải hard limit

Một active scan policy nên đi cùng **request-budget contract**:
- Tổng số requests trong toàn scan run.
- Requests mỗi method/path/role.
- Requests mỗi phút/10 giây.
- Concurrent connections.
- Login/session refresh attempts.
- Maximum total duration.
- Maximum database reads/writes/rows.
- Maximum queue messages/tasks.
- Response byte budget.
- Alerts/error/5xx thresholds.
- Cleanup effort và deadline.

### 13.1. Công thức ước tính

Giả sử có `n` operations, mỗi operation `i` có `p_i` input positions và một bộ rules dự kiến tạo trung bình `v_i` biến thể/input, có thể ước lượng:

\[
R_{\text{estimated}} \approx
R_{\text{discovery}}+
\sum_{i=1}^n(p_i\,v_i)+
R_{\text{auth}}+R_{\text{retry}}
\]

Đây là **ước lượng huấn luyện**, không phải công thức nội bộ của ZAP. Requests thực có thể khác vì rule-specific behavior, body encoding, redirects, session refresh, retries, dynamic crawling, response variations và scan interruptions.

### 13.2. Ví dụ tính tay

- Discovery tối đa dự kiến: 80 requests.
- 4 GET endpoints, mỗi endpoint 3 input positions.
- Trung bình 20 biến thể/position.
- Auth/refresh allowance: 30 requests.
- Retry allowance: 20 requests.

Ước tính `80 + 4×3×20 + 30 + 20 = 370` requests. Một đội có thể cấp cap 450 để có biên **nếu đã phê duyệt và có cơ chế chặn thực**. Nếu ZAP không thực hiện được cap, phải có **gateway quota hoặc request-meter** độc lập.

**“Max alerts per rule” không phải “max requests per rule”.** Tool có thể gửi nhiều request mà chưa có alert.

### 13.3. Soft limit và hard limit

| Kiểm soát | Giá trị | Giới hạn |
| --- | --- | --- |
| Scanner max duration | Tránh job chạy quá lâu | Không bảo đảm request in-flight đã dừng |
| Per-rule budget | Hạn thời gian một scanner rule khi hỗ trợ | Không chứng minh side effect thấp |
| Threads/delay | Giảm burst | Không giới hạn tổng request |
| Proxy request quota | Đếm/chặn traffic qua proxy | Cần chặn đường bypass proxy |
| Network allowlist | Chặn external hosts | Không ngăn app tự gây side effects nội bộ |
| App feature flags | Tắt payment/email thật | Phải kiểm disabled hiệu quả |
| Resource quotas | Giới hạn CPU/DB/queue | Tài nguyên chia sẻ vẫn có thể chịu ảnh hưởng |
| DB snapshot/reset | Khôi phục dữ liệu giả | Không hoàn tác email thật đã gửi |
| Independent emergency stop | Chặn traffic ngay | Vẫn cần theo dõi requests đã xử lý |

Một hệ thống đáng tin dùng **nhiều lớp bảo vệ độc lập**, không dựa một checkbox trong ZAP.

## 14. Concurrency, delay và timeout phải gắn với sức chịu tải

Staging thường yếu hơn production nhưng đôi khi dùng chung database, queue hoặc network với dịch vụ khác. Bắt đầu với mức tải thấp nhất đủ quan sát tín hiệu.

### 14.1. Cách hiệu chỉnh có bằng chứng

1. Đo baseline latency, 5xx, CPU/DB, queue backlog trước scan.
2. Chạy một subset read-only operations và một user.
3. Giới hạn concurrency ở scanner **và proxy**.
4. Đặt request delay/quota có thể quan sát.
5. Ghi p50/p95 latency và peak resources.
6. Tăng **một tham số mỗi lượt** khi được duyệt.
7. Dừng khi có 5xx/rate-limit/state unexpected.
8. Không tự tăng timeout để chạy tiếp khi service suy giảm.

### 14.2. Các tầng timeout khác nhau

- HTTP request timeout.
- Rule/scan duration.
- CI job timeout.
- Proxy/network connection timeout.
- Staging environment lease expiry.
- Background worker timeout.
- Authentication token expiry.

Một CI job timeout **không bảo đảm ZAP container/job đang chạy trong hạ tầng ngoài runner đã dừng**. Cần xác định run/owner, hủy scan, thu hồi credential và cleanup qua cơ chế đáng tin.

### 14.3. 429, 401 và 403 có thể là coverage failure

Khi scanner gặp:
- `429` do throttling: request có thể chưa tới handler mục tiêu.
- `401` do token hết hạn: auth state không hợp lệ.
- `403` do CSRF sai: operation test chưa được thực thi.
- `302` về login: có thể scan sai session.

Không dùng “0 alerts” làm PASS nếu required operations chưa kiểm. Đánh dấu `AUTH_COVERAGE_GAP` hoặc `THROTTLED_COVERAGE_GAP` và sửa harness/plan trong giới hạn đã duyệt.

## 15. Môi trường an toàn: data, integrations và quyền truy cập

Một staging “dùng chung” thường không đủ cô lập cho active fuzzing. Ưu tiên **ephemeral environment** theo run, có thể tạo và hủy.

### 15.1. Các yêu cầu tối thiểu

- **Synthetic records** không chứa dữ liệu người dùng thật.
- Buyer A/B, admin/support **tài khoản test**, không dùng credential nhân viên.
- Database và object storage snapshot/reset được.
- Payment gateway và SMS/email gửi tới **mock/fake**.
- Outbound network bị hạn chế, không tự gọi dịch vụ bên thứ ba.
- Queues/workers có namespace riêng và quotas.
- Scanner user là **least privilege**.
- Credentials time-bound và lưu trong CI secret store.
- Logging có redaction.
- App revisions đúng image digest, không test nhầm production proxy.
- Owner và stop switch được xác thực trước quét.

### 15.2. Đánh dấu dữ liệu test

Ví dụ mỗi object thử nghiệm mang `test_run_id=zap-eval-028` và `tenant=synthetic-a`, để:
- Dễ quan sát những write bất ngờ.
- Dễ phân biệt objects của scan khác.
- Dễ cleanup theo owner tag.
- Phát hiện scanner làm thay đổi data ngoài phạm vi.
- Không xóa bằng wildcard trên shared database.

Nếu ứng dụng không có tagging, dùng **database/namespace riêng theo run**. Không xóa dữ liệu theo wildcard `DELETE FROM orders` để cleanup.

### 15.3. Không “cố giống production” bằng cách dùng secret production

Một staging an toàn có thể giữ cấu trúc reverse proxy/auth flow tương tự nhưng phải dùng:
- Token/keys test có hạn.
- Fake identity provider.
- Endpoint test mTLS certificates được cấp hợp lệ.
- Synthetic PII.
- Sandbox billing.
- Egress deny.
- Scoped test service accounts.

Mọi khác biệt so production cần được **ghi vào giới hạn kiểm thử**, không được giấu để tuyên bố đã kiểm cùng risk.

## 16. Ghi log, HTTP history và dữ liệu nhạy cảm

ZAP có thể thu request/response có:
- `Authorization: Bearer ...`.
- Session cookies.
- CSRF tokens.
- Email/phone/addresses.
- Customer identifiers.
- File upload contents.
- Credentials trong bodies.
- Headers nội bộ và server metadata.

Nếu báo cáo hoặc HAR bị đưa công khai lên CI artifacts, rủi ro từ **việc kiểm thử** có thể lớn hơn finding.

### 16.1. Chính sách lưu bằng chứng

- Giữ **metadata cần thiết**: run ID, policy revision, rule ID, URL/method đã redaction, timestamps, status, evidence summary.
- Chỉ giữ raw HTTP nếu có quyền/trang lưu an toàn.
- Che token/cookie/PII trước khi chia sẻ.
- Giới hạn retention và phân quyền xem/download.
- Tránh lưu một giá trị token trong logs dù đã hết hạn nếu policy không cho.
- Lưu checksums/digests từ hệ thống trusted khi cần provenance.
- Không đưa secret vào issue tracker hoặc chat.
- Có quy trình xóa artifacts theo TTL và audit.

### 16.2. Một evidence record mẫu

```json
{
  "run_id": "zap-lab-028",
  "policy_revision": "trusted-scan-policy-v1",
  "target_revision": "record-image-digest",
  "operation": "GET /api/products",
  "test_principal": "synthetic-buyer-a",
  "rule_id": "record-actual-zap-plugin-id",
  "request_id": "redacted-correlation-id",
  "response_status": 200,
  "risk": "record-actual-zap-risk",
  "confidence": "record-actual-confidence",
  "evidence": "redacted-summary",
  "verification": "PENDING_TRIAGE"
}
```

Đây là **schema nội bộ minh họa**, không phải response schema chính thức của ZAP. Chỉ ghi values quan sát thực khi scan đã chạy.

## 17. Điểm dừng khẩn phải được chuẩn bị trước scan

Đặt các **stop conditions** với service owner, không đợi xảy ra incident rồi mới nghĩ ra.

| Điều kiện | Ví dụ ngưỡng minh họa | Hành động |
| --- | --- | --- |
| Request quota | Hơn 450 requests/run | Gateway chặn thêm requests |
| Error rate | 5xx tăng vượt baseline theo policy | Stop + investigate |
| Latency | p95 vượt ngưỡng phê duyệt liên tiếp | Pause/stop |
| DB saturation | Connection pool gần hết | Stop, healthcheck |
| Queue backlog | Tăng ngoài budget | Stop, inspect jobs |
| Unexpected writes | New orders vượt seed plan | Immediate stop, snapshot |
| External call | Email/payment/webhook ra ngoài mock | Immediate incident response |
| Auth lockout | Account bị khóa hoặc login storm | Stop, credential review |
| Tenant boundary | Dữ liệu B lộ cho A | Stop, preserve evidence, triage |
| Host outside scope | Request ra domain không allowlist | Block, incident/report |
| Credential leak | Secret xuất hiện trong log/artifact | Stop, revoke/rotate, restrict artifacts |
| Scanner lost | Runner chết nhưng proxy còn traffic | Network stop + cleanup |

Ngưỡng số liệu phải dựa trên baseline và sức chịu tải thật, không sao chép số minh họa.

### 17.1. Stop switch nhiều tầng

- **Scanner:** cancel/stop active scan theo interface được hỗ trợ.
- **CI:** cancel job và revoke scan lease.
- **Gateway:** ngừng accept requests gắn scan identity.
- **Network:** deny egress/ingress không cho run tiếp.
- **App:** test feature flags/quotas.
- **Infra:** scale down/destroy ephemeral environment theo scope.
- **Identity:** revoke temporary tokens.
- **Reconciler:** dọn resource nếu runner chết.

Phải bảo đảm cancel **không làm mất bằng chứng** và không tự xóa dữ liệu cần điều tra khi incident.

## 18. Cleanup và khả năng quay về trạng thái ban đầu

Một active test có thể để lại:
- Synthetic orders/exports.
- Queue messages.
- Test accounts, refresh tokens.
- ZAP processes/browser sessions.
- Containers, namespaces và ingress rules.
- Temporary secret stores.
- Storage objects và downloadable reports.
- CPU-heavy background jobs chưa hoàn tất.

### 18.1. Cleanup có ba lớp

1. **Trong process**: finally/trap/post/after_script khi job kết thúc bình thường hoặc nhận signal có thể xử lý.
2. **CI/orchestrator**: always/post actions, stop sidecars, remove artifacts, revoke credentials.
3. **Độc lập**: lease/TTL, owner tags, periodic reconciler xóa tài nguyên đúng run khi runner biến mất.

Không bảo đảm cleanup hook chạy sau mọi kiểu cancel/SIGKILL/host crash. **Lease và TTL ngoài runner** là lớp hồi phục quan trọng.

### 18.2. Chứng minh cleanup

Cần xác nhận:
- Test container/namespace đã dừng.
- Scanner không gửi request nữa.
- Temporary auth đã hết hiệu lực.
- Queue/backlog và DB fixtures về trạng thái chấp nhận.
- Không còn external integrations mở.
- Artifacts được redact/hạn lưu.
- Không xóa dữ liệu của scan khác.
- Nếu cleanup chưa hoàn tất, status là `CLEANUP_INCOMPLETE` và có owner.

**Scan complete và cleanup complete là hai sự kiện khác nhau**; lưu trạng thái riêng.

## 19. Trình tự từ passive reconnaissance đến active scan có kiểm soát

Không nên bắt đầu bằng “full active” chỉ vì ZAP có sẵn chức năng đó. Một **scan ladder** cho phép xác nhận mỗi điều kiện trước khi tăng tác động.

```mermaid
flowchart TD
    A["Written authorization + target owner"] --> B["Synthetic staging + fake integrations"]
    B --> C["Allowlist, gateway quota, telemetry, stop switch"]
    C --> D["Passive review trên traffic giới hạn"]
    D --> E["Auth/CSRF và required handler reachability"]
    E --> F["Một rule/subset trên READ-PURE fixture"]
    F --> G{"Tác động/coverage trong budget?"}
    G -- "Không" --> H["STOP, triage, rollback, redesign"]
    G -- "Có" --> I["Mở rộng nhỏ từng rule/operation"]
    I --> J["Safe targeted active + runtime evidence"]
    J --> K["Triage findings, cleanup, gate decision"]
```

### 19.1. Giai đoạn 0: preflight quyền và môi trường

Đối chiếu:
- Authorization ticket còn hiệu lực.
- Host/port và IPs resolve đúng staging.
- Application image là đúng build cần kiểm.
- Data fixtures/tenants tồn tại và không có PII thật.
- Payment/email/webhooks được fake.
- Network deny bên ngoài approved hosts.
- Resource quotas và environment lease còn hiệu lực.
- Owner có mặt trong scan window.
- Canaries/metrics/stop switch đã thử.
- Scanner identity không có quyền quản trị production.

**Không có ít nhất một điều kiện bắt buộc → không khởi chạy active scan**.

### 19.2. Giai đoạn 1: passive và review bề mặt

- Seed một số requests known-safe đến handler được chọn.
- Quan sát headers, cookies, CORS, cache, technology responses.
- Kiểm response không lộ dữ liệu thật.
- Ghi visited/available operations, redirects.
- Kiểm 5xx/latency và baseline impact.
- Không mở AJAX spider tự động khi chưa audit click/links.

Passive findings là **cơ sở triage**, không chứng minh các input weakness đã được active-test.

### 19.3. Giai đoạn 2: authenticated reachability

Cho từng role:
- Test `/api/me` hoặc healthcheck danh tính.
- Test allowed positive operation.
- Test negative authorization fixture nếu scope.
- Kiểm handler reached, không bị login redirect.
- Ghi role/tenant, timestamps và image digest.
- Token refresh bounded.

Chỉ khi reachability đạt mới có giá trị cho những active rules cần session.

### 19.4. Giai đoạn 3: canary active trên fixture

Chọn:
- Một operation READ-PURE.
- Một input vector không nhạy cảm.
- Một subset rule có tác động đã hiểu.
- Request quota rất nhỏ.
- Canary database/queue counter.
- Source và response đã redaction.
- Stop conditions có giám sát trực tiếp.

Kết thúc, xem **requests thực, state diff, 5xx, auth sessions và findings**.

### 19.5. Giai đoạn 4: mở rộng có kiểm soát

Mở thêm operation/rule từng nhóm với cùng rollback rules. Không thay đồng thời strength, thread count và số routes, vì khi có side effect không biết nguyên nhân.

## 20. Chọn policy trên ZAP GUI: quy trình mang tính khái niệm

Giao diện và tên mục có thể thay theo bản ZAP/add-on. Trong môi trường **được cấp phép**, người vận hành có thể:

1. Tạo một **Context** chỉ gồm những URLs test, định nghĩa exclude chính xác.
2. Cấu hình authentication/session và users synthetic khi cần.
3. Xác minh scope bằng một số sample requests.
4. Kiểm **Active Scan policy** hiện có và những rules có sẵn.
5. Xem từng rule: mô tả, nhóm, input behavior, threshold/strength support.
6. Tạo custom policy từ baseline phù hợp (không chỉnh global defaults tùy tiện).
7. **Tắt trước** rules chưa rõ tác động hoặc không nằm trong scope phê duyệt.
8. Chọn attack strength/threshold sau khi đã review endpoint.
9. Điều chỉnh threads/delay/timeouts theo version hỗ trợ.
10. Chọn đúng Context/user/URLs, không dùng scan tất cả sites trong tree.
11. Kiểm request proxy quota và egress controls ngoài ZAP.
12. Chạy canary cực nhỏ, quan sát dashboard, dừng nếu có tác động.
13. Lưu effective policy/rule inventory và report trạng thái.
14. Cleanup và verify trước khi bắt đầu một run khác.

### 20.1. Không đưa tên menu UI thành contract bất biến

ZAP desktop, daemon, Docker scripts và Automation Framework có những cách cấu hình khác nhau. Một tùy chọn có thể không tồn tại hoặc bị đổi qua bản release. **Luôn đọc option của chính tool đang cài và test một run giả nhỏ**, không sao chép tên menu từ bài học rồi đoán.

### 20.2. Effective policy là gì?

Một report “policy=company-safe” chưa đủ nếu:
- Policy file khác với bản đã phê duyệt.
- Một rule bị override từ môi trường hoặc user preferences.
- Add-on mới mang thêm active scanner rules.
- CLI wrapper chọn policy khác mặc định.
- Tool version thay semantics threshold.
- Selected context thực tế rộng hơn.
- Input vectors thay đổi.

Cần gắn **policy revision, tool/add-on versions và executed rule evidence** với đúng run. Không chỉ in một tên policy có thể bị thay bằng PR.

## 21. Automation Framework: plan phải phân biệt mô tả và enforcement

ZAP có **Automation Framework** cho phép mô tả các jobs và quá trình scan theo YAML trong những bản hỗ trợ. Tuy nhiên:
- Job names, parameters và scan policy syntax phải khớp **version/add-ons**.
- Tên cấu hình context/users/auth có chi tiết riêng.
- Không phải mọi giới hạn side effects đều có field tương ứng.
- Không tự viết YAML trông có vẻ “chính thức” rồi triển khai mà không validate.

### 21.1. Mẫu cấu trúc policy nội bộ (không phải ZAP plan chạy được)

```yaml
# POLICY SPECIFICATION cho người/vòng CI đánh giá.
# KHÔNG đưa thẳng cho zap.sh -autorun: đây không phải schema ZAP.
dast_active_scan_contract:
  revision: "trusted-scan-policy-v1"
  service: "synthetic-orders-api"
  environment: "isolated-staging"
  authorization_id: "approved-ticket-id"

  target:
    scheme: "https"
    host: "staging.example.test"
    image_digest: "record-from-deployment"
    network_allowlist: ["staging.example.test"]
    redirect_out_of_scope: "deny"

  scope:
    allowed_operations:
      - method: "GET"
        path: "/api/products"
        role: "buyer-a-test"
        effect_class: "READ-PURE"
        input_vectors: ["query"]
      - method: "GET"
        path: "/api/orders/{id}"
        role: "buyer-a-test"
        effect_class: "READ-REVIEWED"
        fixture_only: true
    denied_operations:
      - "POST /api/payments/charge"
      - "POST /api/exports"
      - "DELETE /api/admin/users/{id}"

  scanner:
    phase: "targeted-active"
    enabled_rule_ids: "approved-actual-plugin-ids"
    attack_strength: "chosen-after-canary"
    alert_threshold: "chosen-after-rule-review"
    max_duration: "enforced-run-window"

  hard_controls:
    request_cap: 450
    gateway_route_and_method_allowlist: true
    max_concurrency: 1
    egress_block_unknown_hosts: true
    stop_on_unexpected_write: true
    stop_on_5xx_or_latency_regression: true
    stop_on_auth_failure: true
    cleanup_lease_ttl: "approved-short-duration"

  evidence:
    raw_alerts: "preserve-with-redaction"
    scanned_operations: "record-from-traffic"
    request_count: "record-from-gateway"
    policy_digest: "trusted-digest"
    output_status: "NOT_RUN"
```

Những field như `hard_controls.request_cap` chỉ có tác dụng khi **hệ thống của bạn thực sự triển khai enforcement tại gateway/orchestrator**. Chúng không phải tham số tự có của ZAP.

### 21.2. Trình tự ánh xạ sang ZAP thực

1. Lấy danh sách active plugin IDs và rules từ bản ZAP đang cài.
2. Ánh xạ `enabled_rule_ids` vào scan policy của bản đó.
3. Cấu hình Context và auth/session/users theo schema tương ứng.
4. Lập plan/import traffic sao cho chỉ xuất hiện approved operations.
5. Giới hạn request tại **reverse proxy** ở tầng ngoài.
6. Bật monitoring và stop switch độc lập.
7. Dùng schema validation/automation dry-run cho cấu hình bản đó nếu có.
8. Chạy canary sandbox được phép và so actual requests với expected.
9. Chỉ sau đó nâng vào CI.
10. Lưu effective ZAP plan, tool version và policy digest để audit.

## 22. ZAP scripts: baseline, full và API scan không tương đương

Các Docker-packaged scripts hoặc CLI jobs có thể có tên như `zap-baseline.py`, `zap-full-scan.py` và `zap-api-scan.py` trong những bản phân phối tương ứng.

| Chế độ/script (nếu bản dùng hỗ trợ) | Mục tiêu thường gặp | Điều không được suy |
| --- | --- | --- |
| `zap-baseline.py` | Baseline/crawling + passive findings | Không có active probes, nên mọi việc tạo traffic tuyệt đối không ảnh hưởng state |
| `zap-full-scan.py` | Full-scan workflow gồm active checking | Tự an toàn cho mọi path chỉ vì target staging |
| `zap-api-scan.py` | API-oriented scan từ mô tả/import | API spec cung cấp object ownership và rollback |
| Automation Framework | Điều phối nhiều jobs theo plan | YAML mô tả có field tương đương gateway hard quota |
| Desktop GUI active scan | User chọn context/policy/run | Click một scope node không bao giờ đụng host khác |

**Không chạy thử “full scan” trên production** để đối chiếu số findings nếu chưa có scope và giới hạn đầy đủ. Khi tạo pipeline, kiểm script version, flags, policy selection, report status và effective request behavior.

### 22.1. Ví dụ baseline dạng cú pháp tham khảo

```bash
# Chỉ minh họa cho host giả lập, KHÔNG chạy trong bước viết bài.
# Ngay cả baseline có bước tạo traffic: phải qua preflight/authorization.
zap-baseline.py \
  -t https://staging.example.test \
  -J zap-passive-report.json
```

Không dùng lệnh này làm điều kiện “đã hoàn thành active scan”. Nó không thiết kế targeted active policy; phải đánh giá limitations cụ thể của job/version.

### 22.2. Tránh lệnh active scan không có scope trong tài liệu vận hành

Chống mẫu về **ý tưởng**:
- Chạy default full active job chỉ với URL.
- Không chọn context/role.
- Không có host/method allowlist.
- Không có rate/side effect limits.
- Không có stop/cleanup procedure.
- Không ghi version/rules.
- Chỉ parse alert count và trả PASS.

Tài liệu của tổ chức nên thay bằng **trusted policy runner** bắt buộc có các contract fields và enforcement, không để người chạy tự cung cấp một URL bất kỳ.

## 23. CI/CD: tách scanner job, gate evaluator và cleanup

Một pipeline DAST nên có các pha khác nhau:
1. Provision ephemeral staging và fixtures.
2. Kiểm authorization, image digest và network scope.
3. Thiết lập gateway budget/quota/stop switch.
4. Chạy passive baseline/seed traffic.
5. Xác minh auth/CSRF và handler reachability.
6. Chạy targeted active rules đã phê duyệt.
7. Giữ scanner exit, report, request counts và coverage telemetry.
8. Dừng scan/network egress ngay sau run.
9. Triage findings/đánh giá integrity.
10. Cleanup resources và revoke credentials.
11. Gate evaluator đưa quyết định theo policy.
12. Audit/alert nếu cleanup hoặc side-effect limits không đạt.

### 23.1. Skeleton pipeline mô tả (không thực thi)

```yaml
# YAML đặc tả pipeline, KHÔNG phải GitHub Actions/GitLab/Jenkins schema.
pipeline:
  stages:
    - provision_isolated_staging:
        trusted_runner: true
        synthetic_data: true
        fake_integrations: true
        lease: "short-with-independent-ttl"
    - preflight:
        authorization_verified: true
        target_image_digest_verified: true
        gateway_allowlist_and_quota_verified: true
        auth_session_healthcheck: true
    - passive:
        traffic_seed: "approved-operation-fixtures"
        report: "retained-and-redacted"
    - active:
        policy: "trusted-approved-ZAP-policy"
        operations: "approved-read-only-subset"
        cancel_if: "safety-stop-triggered"
    - collect:
        actual_requests: "from-gateway"
        completed_rules: "from-scanner"
        visited_operations: "from-traffic-evidence"
        raw_findings: "from-valid-ZAP-report"
    - stop_and_cleanup:
        revoke_temp_credentials: true
        stop_proxy_egress: true
        verify_ephemeral_resources_deleted: true
    - evaluate:
        fail_closed_if_incomplete: true
        check_findings_against_risk_policy: true
        publish_audit: true
```

Các field `verified: true` ở trên diễn đạt **yêu cầu**; không được dùng một YAML do PR viết làm bằng chứng thực tế rằng đã xác minh. Trusted evaluator phải lấy trạng thái quan sát thực.

### 23.2. Điểm cần chú ý khi job bị cancel/timeout

- CI job cancel không bảo đảm ZAP daemon, proxy hoặc staging worker đã dừng.
- `finally`, shell trap, GitHub `always()`, GitLab `after_script`, Jenkins `post` là best-effort theo failure mode và platform.
- Cần lease/TTL/reconciler ngoài runner.
- Gate phải giữ `ANALYSIS_INCOMPLETE` nếu chưa xác nhận scan completion.
- Nếu có findings đã thu trong run partial, **vẫn cần triage**, không xóa vì job lỗi.
- Cleanup failures phải được ghi riêng `CLEANUP_INCOMPLETE`.
- Test identities phải được revoke dù report parsing fail.

## 24. Quan sát trong scan: đo app health và tác động nghiệp vụ

Một dashboard chỉ nhìn ZAP percent completion có thể bỏ qua hệ thống đang xuống cấp. Nên quan sát:
- Requests/minute, concurrency, error codes từ gateway.
- 5xx, 429, 401 và 403 theo route.
- p50/p95/p99 latency theo operation nếu có đủ dữ liệu.
- CPU/memory, DB pool saturation.
- Queue lag, worker jobs.
- Số bản ghi orders/exports tạo/sửa/xóa.
- Email/SMS/webhook delivery attempts.
- Unexpected outbound destinations.
- Authorization healthcheck failures.
- New containers/objects/files/storage growth.
- Security incidents/alerts.
- Cleanup lease age và resources còn sống.

### 24.1. Baseline vs scan window

Không dùng số tuyệt đối như “p95 200ms” cho mọi hệ thống. So với baseline được duyệt:
- Trước scan: 0 queue jobs; trong scan: +3 đã được seed/approved → có thể chấp nhận.
- Trước scan: không gửi email; trong scan: +1 email thật → **stop**.
- Trước scan: p95 80ms; trong scan: p95 2.000ms → cần dừng/điều tra theo ngưỡng.
- Trước scan: buyer A auth thành công; trong scan: mọi request chuyển `302` → coverage lỗi.

Các ví dụ trên là mô phỏng; ngưỡng vận hành phải do owner đặt từ dữ liệu thật.

### 24.2. Không dùng alert count để đánh giá side effect

Có thể có **0 alerts** trong một run gây 100 external emails. Có thể có **1 alert thật** trong một canary 30 requests hoàn toàn an toàn. Hai trục độc lập:
1. **Detection quality**: TP/FP/coverage.
2. **Operational safety**: tác động, quotas, monitoring, recovery.

Một scan vượt ngân sách tác động **không được cho pass**, dù findings đã được triage.

## 25. Completion và scan integrity: điều kiện để tin vào “không có alert”

Một lần quét chỉ có thể tuyên bố “không tìm thấy finding trong phạm vi kiểm” khi biết:
- Đúng target image/build/host.
- Đúng context/role/tenant.
- Authentication và CSRF healthchecks đạt.
- Rules được bật và thực sự executed theo plan.
- Required methods/operations reached.
- Scan stages hoàn tất, không fatal timeout.
- Request budget chưa làm bỏ hàng loạt operations.
- Tool/add-on versions và policy revision được ghi.
- Report parse hợp lệ, raw/suppressed counts có giải thích.
- Không có unexpected side effect hoặc outbound violation.
- Cleanup status được biết.

### 25.1. Ma trận decision

| Scope/identity | Scan execution | Safety | Findings | Decision |
| --- | --- | --- | --- | --- |
| Verified | Complete | Within budget | Không blocking | `PASS_WITH_SCOPE` |
| Verified | Complete | Within budget | Có blocking | `BLOCK_FINDINGS` |
| Invalid | Any | Any | 0 visible | `BLOCK_SCOPE_OR_AUTH` |
| Verified | Partial/timeout | Within budget | 0 visible | `ANALYSIS_INCOMPLETE` |
| Verified | Complete | Breached | Bất kỳ | `SAFETY_INCIDENT_STOP` |
| Verified | Complete | Within budget | Unknown report | `INVALID_REPORT` |
| Verified | Complete | Within budget | False positives đang review | `TRIAGE_PENDING` |
| Verified | Complete | Cleanup incomplete | Bất kỳ | `CLEANUP_INCOMPLETE` + xử lý |

Nếu policy cho phép release khẩn khi scanner unavailable, dùng **risk approval riêng**, không biến `ANALYSIS_INCOMPLETE` thành security PASS.

### 25.2. Báo “0 alerts” đúng cách

**Tốt:** “ZAP targeted active policy X hoàn tất trên 4 GET operations được phê duyệt bằng buyer A, 370 requests qua gateway, không có alert mức block trong tập rules đã chạy; POST/payment/export không được active scan và được kiểm bằng integration tests riêng.”

**Sai:** “DAST đã kiểm toàn bộ sản phẩm; không còn lỗ hổng”.

## 26. Đọc ZAP alerts: Risk, Confidence và evidence là ba ý khác nhau

ZAP có thể gán **Risk** và **Confidence** theo cách của các rules/add-ons. Nhưng:
- **Risk** do rule/tool cung cấp là thông tin phân loại ban đầu, chưa tự là CVSS vector hoặc business priority.
- **Confidence** nói về độ chắc chắn của rule theo semantics phiên bản; không đồng nghĩa “mức nghiêm trọng thấp”.
- **Evidence** là request/response/response header/điều kiện mà reviewer dùng để xác minh finding.
- Một alert có thể là **true positive** nhưng không applicable ở một deployment cụ thể.
- Một alert có thể là **false positive** do app đã có control khác hoặc thiếu context.
- Không có alert có thể do rule không chạy, session lỗi hoặc input vector không phù hợp.

### 26.1. Quy trình triage có kiểm soát

1. Kiểm scan completed, target image, role và operation.
2. Kiểm rule/plugin ID và documentation đúng version.
3. Đọc alert Risk/Confidence **nhưng không dùng làm kết luận**.
4. Kiểm request/response đã redaction, input vector và handler thực.
5. So với positive/negative fixtures, expected behavior.
6. Kiểm source review khi evidence runtime chưa đủ.
7. Phân loại `CONFIRMED`, `FALSE_POSITIVE`, `NOT_APPLICABLE`, `DUPLICATE` hoặc `INCONCLUSIVE`.
8. Ghi owner và remediation/retest plan.
9. Kiểm side effects/cleanup có vấn đề không.
10. Lưu raw và normalized findings riêng.

### 26.2. Ví dụ: phản chiếu input không đồng nghĩa XSS

Một endpoint JSON trả lại một trường text do client cung cấp. ZAP gợi ý input reflection. Cần biết:
- Response `Content-Type` và browser context.
- Dữ liệu có được DOM/HTML xử lý như code không?
- CSP/escaping/templating context thực.
- Có frontend nào tiêu thụ JSON vào sink nguy hiểm không?
- Mã nguồn có đường xử lý không an toàn?

Không cần đưa payload nguy hiểm ra production. Có thể dùng fixture an toàn, source review và browser test trong lab để xác nhận. Nếu chưa đủ evidence, ghi **INCONCLUSIVE**.

### 26.3. Ví dụ: thiếu cookie flag

Nếu response chứa session cookie thiếu `HttpOnly`, đây là **runtime HTTP evidence** có thể được ZAP hoặc browser kiểm. Nhưng:
- Cookie có phải session credential nhạy cảm?
- Flag do proxy hay backend đặt?
- Response đến đúng environment/domain chưa?
- Cookie có bị set lại trên redirect/refresh?
- Có phải một test-only cookie không có quyền?

Một report actionable nêu cookie type, route/redirect context, policy requirement và nơi sửa; không chỉ sao chép một tên alert.

## 27. False positive, false negative và scan coverage gaps

### 27.1. FP khác với “không có thời gian kiểm”

Một developer nói “ZAP false positive vì chưa tái hiện được” chưa đủ. Có thể:
- Token/session đã hết hạn.
- Feature flag chưa bật.
- Endpoint cần state khác.
- WAF chặn test nhưng ứng dụng vẫn lỗi khi request hợp lệ.
- Alert có evidence thực nhưng reviewer chưa hiểu.
- Scanner hiển thị finding từ image cũ.

Dùng `INCONCLUSIVE` đến khi có bằng chứng, không hạ severity/chặn review để CI xanh.

### 27.2. FN không thể đếm bằng alert list

Muốn biết ZAP bỏ sót weakness, cần **ground-truth cases** đã được xác minh bởi code review, integration test hoặc safe manual oracle. ZAP chỉ thấy những gì được reached/tested trong plan; nếu không tới handler, đó là **coverage gap**, không được tính TN.

| Ground truth case | ZAP báo đúng | ZAP không báo |
| --- | --- | --- |
| Vulnerable và đã tested | TP | FN |
| Safe negative control và đã tested | FP | TN |
| Không reached hoặc scan incomplete | **UNCOVERED** | **UNCOVERED** |

**Không dùng số alerts cao hơn như thước đo recall**. Một rule có thể tạo 20 duplicate alerts cùng một root cause.

### 27.3. Precision và recall theo scenario

\[
\mathrm{Precision}=\frac{TP}{TP+FP},\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

Nếu có 6 positive runtime fixtures, 4 được ZAP phát hiện, 2 không; 8 negative fixtures, trong đó 1 bị báo sai:
- TP=4, FN=2, FP=1, TN=7.
- Precision = 4/5 = **80%**.
- Recall = 4/6 ≈ **66,7%**.

Đây chỉ là phép tính trên test cases **đã được kiểm hợp lệ**, không nói về mọi lớp lỗi/đường runtime. Những cases không test do side-effect constraints vẫn phải báo riêng.

## 28. Risk severity và policy gate không nên đồng nhất với alert count

Một pipeline có thể đặt rule:
- Block findings mới **đã xác minh** thuộc lớp rủi ro không chấp nhận.
- Yêu cầu triage trong thời hạn cho nghi vấn High.
- Kiểm false-positive evidence và exception expiry.
- Không cho scan incomplete/safety breach thành PASS.
- Ghi limitations về excluded operations.

### 28.1. Giữ raw và normalized fields

| Trường | Ví dụ | Nguồn |
| --- | --- | --- |
| `raw_zap_risk` | High/Medium theo tool | ZAP result |
| `raw_zap_confidence` | High/Low theo tool | ZAP result |
| `cwe_id` | Nếu rule có mapping | Rule metadata |
| `analyst_status` | CONFIRMED/FP/INCONCLUSIVE | Independent review |
| `business_priority` | P0/P1/P2 theo policy | Owner + context |
| `exception_id` | Time-bound approval | Trusted registry |
| `scan_integrity` | COMPLETE/INCOMPLETE | Scanner + gateway + CI |
| `safety_status` | WITHIN_BUDGET/BREACHED | Monitoring |
| `gate_decision` | PASS/BLOCK/REVIEW | Trusted evaluator |

Không cho script map “unknown risk” thành Low mặc định. Mapping policy phải versioned, có tests và permission review.

### 28.2. Scan error phải chặn quyết định clean

Những trạng thái khác nhau:
- Scanner khởi động nhưng target không reachable.
- Auth fail, chỉ login page.
- Active scan rule errors.
- Timeout/cancel.
- Tắt hết rules.
- Request quota hit trước khi đủ operations.
- Export JSON invalid.
- Wrong image/commit.
- Cleanup incomplete.
- Data mutation unexpected.

Không có tình trạng nào ở trên nên được chuyển thành “0 confirmed vulnerabilities” một cách im lặng.

## 29. Semgrep và CodeQL hỗ trợ chọn active policy như thế nào?

Một SAST finding có thể giúp xác định **luồng nhập nhạy cảm và nơi xử lý dữ liệu**, từ đó lựa chọn phép DAST có kiểm soát:

| SAST signal | DAST plan có thể phù hợp | Nguy cơ cần hạn chế |
| --- | --- | --- |
| Java source→SQL sink | Targeted read-only query endpoint | Database load và state writes |
| Untrusted URL→HTTP client | Fake outbound service với egress deny | SSRF network side effects |
| Dangerous file path handling | File sandbox read-only | Không chạm file hệ thống thật |
| Missing auth guard heuristic | A/B object authorization regression | Tránh đọc dữ liệu tenant thật |
| Weak cookie source config | ZAP passive on login response | Không log session credential |
| Server template rendering risk | Safe template source review/unit test | Không chạy exploit payload |
| Unsafe deserialization patterns | Test parser trong offline sandbox | Không active thử destructive input |
| Hardcoded secret | Secret scanning + rotate | Active DAST không phải giải pháp |

### 29.1. Từ source finding đến safe runtime oracle

Ví dụ CodeQL/Semgrep chỉ ra `OrderQueryService.search` có thể nối query input vào SQL text. Không nhất thiết lập tức gửi hàng nghìn variants. Có thể:
1. Review code flow.
2. Tạo đơn vị test dùng in-memory/fake DB và safe query assertions.
3. Sửa parameterization.
4. Dựng staging với data giả.
5. Tạo targeted runtime regression bounded requests nếu cần.
6. Chỉ sau review mới quyết active scan bổ sung có giá trị hay không.

### 29.2. SAST không thay runtime confirmation, DAST không thay SAST coverage

Một ZAP alert runtime có thể chỉ ra header/cookie thực tế mà source không phản ánh vì proxy override. Ngược lại, một đường code nguy hiểm ở feature flag chưa bật staging có thể chỉ SAST thấy. Hãy ghi **đã kiểm bằng kỹ thuật nào** thay vì yêu cầu một tool cover tất cả.

## 30. Chọn rule theo ba profile tác động

Một organization có thể định nghĩa **internal scan tiers** (tên chỉ minh họa, không phải built-in ZAP modes):

**Tier P — Passive observation**

- Mục tiêu: headers, cookies, caching và response metadata.
- Data: traffic seed từ URLs đã review.
- Không có generic active rules.
- Vẫn cần giới hạn traffic generation.
- Dùng ở PR/staging smoke khi được phê duyệt.

**Tier A1 — Targeted read-only active**

- Mục tiêu: read-only endpoints được xác minh.
- Rules: subset được AppSec review, không yêu cầu state mutation.
- Một role/tenant fixture.
- Strength thận trọng, gateway quota và side-effect monitors.
- Canary trước, không chạy full app.

**Tier A2 — Specialized isolated active**

- Mục tiêu: các phép kiểm khó hơn trong isolated lab.
- Rules/operation-specific approval và data fixtures.
- Fake integrations, DB snapshots, token hạn chế.
- Lower concurrency, stricter stop, shorter leases.
- Có thể thay bằng integration tests nếu generic scanner quá rủi ro.

Không có tier “active toàn production không giới hạn”. Một endpoint “READ-PURE” chỉ được lên A1 khi semantics đã review; một operation write thường ở **outside generic active scope**.

### 30.1. Bảng lựa chọn ví dụ

| Route nhóm | P | A1 | A2 | Alternative |
| --- | --- | --- | --- | --- |
| Health/static | Có | Nếu cần | Không | Config test |
| Product search GET | Có | Có điều kiện | Có khi cần | Unit/query tests |
| Auth/session | Có | Rất giới hạn | Dedicated lab | Integration auth tests |
| Create/update order | Passive traffic có chọn lọc | Thường không | Isolated only | Business regression |
| Payment/refund | Tránh traffic nếu không mock | Không | Chỉ với fake gateway/approval | Unit/integration mock |
| Export/async job | Có chọn lọc | Không generic | Isolated with fake worker | Queue workflow tests |
| Admin destructive | Thường exclude | Không | Chỉ dedicated isolated manual | Authorization unit tests |
| External fetch | Có chọn lọc | Thường không | Mock egress only | SSRF allowlist/egress tests |

### 30.2. Không ép mọi thứ vào active policy object

Một số điều kiện như `stop_on_unexpected_write` không phải tùy chọn active rule. Đó là **monitoring/orchestrator responsibility**. Phải ghi ai thực thi từng control:
- ZAP.
- Gateway.
- CI scheduler.
- Staging service.
- Database/queue reset controller.
- Identity provider.
- AppSec reviewer.

## 31. Thay active policy là thay chính sách kiểm thử

Một thay đổi không chỉ là UI preference. Nó có thể:
- Bật rule có request side effects mới.
- Tăng attack strength và traffic.
- Mở thêm methods/operations.
- Dùng admin token thay buyer.
- Xóa exclude `/payments`.
- Nới request cap.
- Tắt gateway quota.
- Hạ threshold làm thay đổi alerts.
- Bỏ stop conditions.
- Bỏ cleanup lease.
- Đổi baseline/report parser để gate PASS dù scan incomplete.

### 31.1. Yêu cầu change request

1. Change ID và owner.
2. Trước/sau: rule IDs, strength, threshold.
3. Thay đổi URL/method/context/users.
4. Thay request budget/concurrency.
5. Tác động tới required operations.
6. Tác động tới side-effect classes.
7. Positive/negative control evidence.
8. Service owner + AppSec approval.
9. Nếu cần, platform/cloud approval cho network/quota.
10. Rollback/stop plan.
11. Cửa sổ hiệu lực và theo dõi sau rollout.
12. Audit của người thực sự áp dụng policy.

**Không chấp nhận developer tự sửa security policy trong PR rồi dùng chính policy đó để tự chấm PR.** Lấy policy từ trusted revision, tách quyền phê duyệt.

## 32. Khi nào nên bỏ một active rule?

Có lý do hợp lệ để không chạy một rule trong một môi trường:
- Test có nguy cơ làm hỏng dữ liệu dù đã sandbox một phần.
- Rule thiếu support cho framework/schema của service.
- Rule đã deprecated/replaced theo bản ZAP đang dùng.
- Positive controls cho thấy rule không phù hợp, tạo nhiều FP.
- Cùng risk đã được kiểm bởi một phép thử có evidence tốt hơn.
- Requirement về quyền hoặc data privacy cấm payload.
- Run budget không đủ và cần ưu tiên critical scenario.
- Rule làm auth/session không ổn định, không còn reached handler.

**Tắt rule không có nghĩa lỗ hổng đã được sửa.** Cần ghi:
- Risk class mất coverage.
- Alternative test + owner.
- Evidence và lý do.
- Expiry/review trigger.
- Approval độc lập.
- Release report không phóng đại phạm vi.

### 32.1. Không dùng “threshold High” để che cảnh báo sai

Nếu rule có FP lặp:
- Kiểm evidence và classifier.
- Sửa scan context/input vector hoặc loại out-of-scope endpoints.
- Tạo negative controls để xác định false positive.
- Đánh giá rule docs/version/update.
- Đề xuất FP exception hẹp hoặc rule-specific tuning.
- Không global downgrade tất cả alerts cho đến khi dashboard xanh.

## 33. Ví dụ vận dụng: GET search có injection signal, POST order bị exclude

Một service Spring Boot có:
- `GET /api/orders/search?filter=...`, chủ yếu read-only nhưng có query cost.
- `POST /api/orders`, tạo order và gửi event vào queue.
- `POST /api/orders/{id}/pay`, gọi payment sandbox.
- `GET /api/orders/{id}`, cần object authorization.

Phương án:
1. Dùng SAST trên query building/parameterization.
2. Dùng positive/negative fixtures cho SQL query có data giả.
3. Cho `GET /search` vào A1 **nếu đã chứng minh read-only và budget query**.
4. Exclude generic active `POST /orders` và `pay`.
5. Dùng integration tests mô phỏng create/pay theo state fixture.
6. Dùng test A/B object để kiểm BOLA, không trông chờ ZAP auto.
7. Passive HTTP checks cho headers/cookies/session.
8. Không nâng strength khi 5xx hoặc query latency vượt ngưỡng.
9. Lưu report coverage: `POST` excluded có lý do, không nói “all endpoints scanned”.
10. Khi phát hiện issue, sửa root cause, xác minh bằng tests và targeted retest.

### 33.1. Vì sao “chỉ GET” vẫn chưa tự an toàn?

- Search query có thể làm DB cạn connection pool.
- GET tạo cache entries lớn.
- Một query thay đổi trạng thái audit/read receipts.
- Search response có thể chứa dữ liệu tenant khác.
- Regex/query injection test có thể tiêu CPU.
- GET URL chứa callback hoặc link token có tác động phụ.

Do đó **read-only classification là kết quả review, không phải suy từ method**.

## 34. Lab Python offline: kiểm operation allowlist trước active scan

Bài thực hành này **không kết nối ZAP, không gửi HTTP request, không gọi mạng và không thay cấu hình hệ thống**. Nó minh họa một bộ xác minh **policy contract** trước khi đưa operations vào scan plan.

Để không bị nhầm giữa policy trên giấy và enforcement, cần hiểu:
- Hàm kiểm dưới đây chỉ trả `ALLOW`/`DENY` trên input giả.
- Nó **không thể ngăn** ZAP gửi request nếu scanner/gateway thật không sử dụng kết quả này.
- Production cần gateway/method allowlist và network isolation đáng tin.
- Matching ở đây dùng **path exact**; nếu hệ thống có `/{id}`, phải canonicalize và map route theo framework/router độc lập, không đoán bằng regex quá rộng.
- Hostname phải so chính xác; không cho substring match.

### 34.1. Policy validator

```python
# training_active_scan_scope.py
# Python >= 3.10, standard library only.
from dataclasses import dataclass
from urllib.parse import urlsplit
import unittest


@dataclass(frozen=True)
class Operation:
    method: str
    path: str
    role: str
    effect: str
    active_allowed: bool


@dataclass(frozen=True)
class ScopePolicy:
    host: str
    operations: tuple[Operation, ...]
    approved_roles: frozenset[str]


def authorize(
    policy: ScopePolicy,
    url: str,
    method: str,
    role: str,
) -> str:
    try:
        parts = urlsplit(url)
        host = parts.hostname
        port = parts.port
    except ValueError:
        return "DENY_INVALID_URL"

    if (
        parts.scheme != "https"
        or host != policy.host
        or port not in (None, 443)
        or parts.username is not None
        or parts.password is not None
        or parts.fragment
    ):
        return "DENY_HOST_OR_SCHEME"

    if role not in policy.approved_roles:
        return "DENY_ROLE"

    # Khóa ở ví dụ này là exact (method, path, role).
    # Gateway thật phải phân biệt normalized routes và methods.
    matched = [
        item
        for item in policy.operations
        if item.method == method
        and item.path == parts.path
        and item.role == role
    ]
    if len(matched) != 1:
        return "DENY_NOT_EXACTLY_ALLOWLISTED"

    item = matched[0]
    if not item.active_allowed or item.effect != "READ_PURE":
        return "DENY_SIDE_EFFECT"

    return "ALLOW"


def sample_policy() -> ScopePolicy:
    return ScopePolicy(
        host="staging.example.test",
        approved_roles=frozenset({"buyer-a-test"}),
        operations=(
            Operation(
                "GET", "/api/products", "buyer-a-test",
                "READ_PURE", True
            ),
            Operation(
                "GET", "/api/reports/heavy", "buyer-a-test",
                "READ_EXPENSIVE", False
            ),
            Operation(
                "POST", "/api/orders", "buyer-a-test",
                "WRITE", False
            ),
        ),
    )


class ScopePolicyTests(unittest.TestCase):
    def test_approved_get_allowed(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test/api/products?q=demo",
                "GET", "buyer-a-test"
            ), "ALLOW"
        )

    def test_external_host_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://outside.example.test/api/products",
                "GET", "buyer-a-test"
            ), "DENY_HOST_OR_SCHEME"
        )

    def test_hostname_substring_attack_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test.evil.invalid/api/products",
                "GET", "buyer-a-test"
            ), "DENY_HOST_OR_SCHEME"
        )

    def test_http_scheme_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "http://staging.example.test/api/products",
                "GET", "buyer-a-test"
            ), "DENY_HOST_OR_SCHEME"
        )

    def test_unapproved_port_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test:8443/api/products",
                "GET", "buyer-a-test"
            ), "DENY_HOST_OR_SCHEME"
        )

    def test_unapproved_role_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test/api/products",
                "GET", "admin"
            ), "DENY_ROLE"
        )

    def test_post_write_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test/api/orders",
                "POST", "buyer-a-test"
            ), "DENY_SIDE_EFFECT"
        )

    def test_expensive_get_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test/api/reports/heavy",
                "GET", "buyer-a-test"
            ), "DENY_SIDE_EFFECT"
        )

    def test_unknown_path_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test/api/admin",
                "GET", "buyer-a-test"
            ), "DENY_NOT_EXACTLY_ALLOWLISTED"
        )

    def test_method_is_not_automatically_read_only(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test/api/products",
                "POST", "buyer-a-test"
            ), "DENY_NOT_EXACTLY_ALLOWLISTED"
        )

    def test_embedded_credentials_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://user:secret@staging.example.test/api/products",
                "GET", "buyer-a-test"
            ), "DENY_HOST_OR_SCHEME"
        )

    def test_malformed_port_denied(self):
        self.assertEqual(
            authorize(
                sample_policy(),
                "https://staging.example.test:bad/api/products",
                "GET", "buyer-a-test"
            ), "DENY_INVALID_URL"
        )

    def test_duplicate_policy_entry_denied(self):
        p = sample_policy()
        duplicate = ScopePolicy(
            host=p.host,
            approved_roles=p.approved_roles,
            operations=p.operations + (p.operations[0],),
        )
        self.assertEqual(
            authorize(
                duplicate,
                "https://staging.example.test/api/products",
                "GET", "buyer-a-test"
            ), "DENY_NOT_EXACTLY_ALLOWLISTED"
        )


if __name__ == "__main__":
    unittest.main()
```

Nếu người học tự tạo file trong lab riêng có Python phù hợp, có thể chạy:

```bash
python -m unittest -v training_active_scan_scope
```

**Trong STEP 4 chưa chạy code/test**. Những assertions là thiết kế mô phỏng để QA/test riêng. Hàm không bảo vệ redirect, DNS rebinding, URL normalization, proxy bypass, host header routing hoặc API route templates. **Chỉ enforcement thực ở gateway/network/app và quan sát live mới bảo vệ target**.

### 34.2. Điều gì còn thiếu trước production?

- Chính xác hóa route templates từ OpenAPI/server router.
- So scheme/host/IP/port sau DNS resolution.
- Chống redirect ra host không allowlist.
- Kết hợp method, path, role, tenant và HTTP body classification.
- Từ chối yêu cầu có stateful query parameters.
- Cấm input vectors/token mutation.
- Theo dõi request quota trên gateway.
- Xác thực source của effective policy (không để PR tự sửa).
- Audit khi allowlist có duplicate/conflict.
- Đối chiếu request thực từ ZAP với decision log.
- Reconcile ZAP contexts, excludes và scanner rule inventory.

## 35. Lab Python offline: gate an toàn và tính đầy đủ của scan

Lab thứ hai mô phỏng **quyết định khi active run kết thúc**, không gọi ZAP. Một report có zero findings chỉ được xem tiếp khi mọi integrity và safety conditions đạt.

### 35.1. Decision function

```python
# training_active_scan_gate.py
from dataclasses import dataclass
import unittest


@dataclass(frozen=True)
class ScanEvidence:
    authorization_verified: bool
    correct_target_revision: bool
    trusted_policy: bool
    gateway_quota_enforced: bool
    auth_healthcheck_passed: bool
    started: bool
    completed: bool
    required_rules_executed: bool
    required_operations_reached: bool
    report_valid: bool
    requests_seen: int
    request_cap: int
    unexpected_writes: int
    external_deliveries: int
    out_of_scope_requests: int
    overload_triggered: bool
    blocking_findings: int | None
    cleanup_verified: bool


def decide(e: ScanEvidence) -> str:
    if (
        e.unexpected_writes > 0
        or e.external_deliveries > 0
        or e.out_of_scope_requests > 0
        or e.overload_triggered
        or e.requests_seen > e.request_cap
    ):
        return "SAFETY_INCIDENT_STOP"

    if not e.authorization_verified or not e.trusted_policy:
        return "BLOCK_UNAUTHORIZED_OR_UNTRUSTED"

    if not e.gateway_quota_enforced:
        return "BLOCK_MISSING_HARD_CONTROL"

    if not e.correct_target_revision:
        return "BLOCK_TARGET_MISMATCH"

    if not e.auth_healthcheck_passed:
        return "BLOCK_AUTH_COVERAGE"

    if not e.started or not e.completed:
        return "BLOCK_ANALYSIS_INCOMPLETE"

    if not e.required_rules_executed or not e.required_operations_reached:
        return "BLOCK_COVERAGE_GAP"

    if not e.report_valid or e.blocking_findings is None:
        return "BLOCK_INVALID_REPORT"

    if e.requests_seen < 0 or e.request_cap <= 0:
        return "BLOCK_UNVERIFIED_REQUEST_METRICS"

    if e.blocking_findings < 0:
        return "BLOCK_INVALID_REPORT"

    if not e.cleanup_verified:
        return "BLOCK_CLEANUP_INCOMPLETE"

    if e.blocking_findings > 0:
        return "BLOCK_FINDINGS"

    return "PASS_WITH_VERIFIED_SCOPE"


def good_evidence(**changes) -> ScanEvidence:
    values = dict(
        authorization_verified=True,
        correct_target_revision=True,
        trusted_policy=True,
        gateway_quota_enforced=True,
        auth_healthcheck_passed=True,
        started=True,
        completed=True,
        required_rules_executed=True,
        required_operations_reached=True,
        report_valid=True,
        requests_seen=100,
        request_cap=200,
        unexpected_writes=0,
        external_deliveries=0,
        out_of_scope_requests=0,
        overload_triggered=False,
        blocking_findings=0,
        cleanup_verified=True,
    )
    values.update(changes)
    return ScanEvidence(**values)


class ScanGateTests(unittest.TestCase):
    def test_complete_clean_can_pass(self):
        self.assertEqual(
            decide(good_evidence()), "PASS_WITH_VERIFIED_SCOPE"
        )

    def test_one_unexpected_write_stops(self):
        self.assertEqual(
            decide(good_evidence(unexpected_writes=1)),
            "SAFETY_INCIDENT_STOP",
        )

    def test_external_delivery_stops(self):
        self.assertEqual(
            decide(good_evidence(external_deliveries=1)),
            "SAFETY_INCIDENT_STOP",
        )

    def test_out_of_scope_request_stops(self):
        self.assertEqual(
            decide(good_evidence(out_of_scope_requests=1)),
            "SAFETY_INCIDENT_STOP",
        )

    def test_overload_stops(self):
        self.assertEqual(
            decide(good_evidence(overload_triggered=True)),
            "SAFETY_INCIDENT_STOP",
        )

    def test_cap_overrun_stops(self):
        self.assertEqual(
            decide(good_evidence(requests_seen=201, request_cap=200)),
            "SAFETY_INCIDENT_STOP",
        )

    def test_unverified_authorization_blocks(self):
        self.assertEqual(
            decide(good_evidence(authorization_verified=False)),
            "BLOCK_UNAUTHORIZED_OR_UNTRUSTED",
        )

    def test_missing_gateway_quota_blocks(self):
        self.assertEqual(
            decide(good_evidence(gateway_quota_enforced=False)),
            "BLOCK_MISSING_HARD_CONTROL",
        )

    def test_wrong_target_blocks(self):
        self.assertEqual(
            decide(good_evidence(correct_target_revision=False)),
            "BLOCK_TARGET_MISMATCH",
        )

    def test_expired_auth_blocks(self):
        self.assertEqual(
            decide(good_evidence(auth_healthcheck_passed=False)),
            "BLOCK_AUTH_COVERAGE",
        )

    def test_timeout_is_not_clean(self):
        self.assertEqual(
            decide(good_evidence(completed=False)),
            "BLOCK_ANALYSIS_INCOMPLETE",
        )

    def test_missing_rules_is_coverage_gap(self):
        self.assertEqual(
            decide(good_evidence(required_rules_executed=False)),
            "BLOCK_COVERAGE_GAP",
        )

    def test_missing_operation_is_coverage_gap(self):
        self.assertEqual(
            decide(good_evidence(required_operations_reached=False)),
            "BLOCK_COVERAGE_GAP",
        )

    def test_invalid_report_blocks(self):
        self.assertEqual(
            decide(good_evidence(report_valid=False)),
            "BLOCK_INVALID_REPORT",
        )

    def test_unknown_count_blocks(self):
        self.assertEqual(
            decide(good_evidence(blocking_findings=None)),
            "BLOCK_INVALID_REPORT",
        )

    def test_cleanup_failure_blocks(self):
        self.assertEqual(
            decide(good_evidence(cleanup_verified=False)),
            "BLOCK_CLEANUP_INCOMPLETE",
        )

    def test_blocking_finding_blocks(self):
        self.assertEqual(
            decide(good_evidence(blocking_findings=1)),
            "BLOCK_FINDINGS",
        )

    def test_zero_cap_blocks_even_if_requests_seen_zero(self):
        self.assertEqual(
            decide(good_evidence(requests_seen=0, request_cap=0)),
            "BLOCK_UNVERIFIED_REQUEST_METRICS",
        )


if __name__ == "__main__":
    unittest.main()
```

Lệnh người học có thể chạy sau khi lưu file **trong lab riêng**:

```bash
python -m unittest -v training_active_scan_gate
```

Đây là **policy giả định**: tổ chức có thể có thứ tự phản ứng khác nhưng **không được dùng kết quả incomplete để tuyên bố sạch**. Những boolean và số đếm chỉ đáng tin khi lấy từ **CI/gateway/scanner/monitoring được bảo vệ**, không từ YAML do chính PR tự khai.

### 35.2. Giới hạn của mô hình

- Không đo p95 hoặc trend nhiều cửa sổ thời gian.
- Không kiểm request cap theo route/role.
- Không kiểm malicious retry/idempotency semantics.
- Không nhận biết ZAP job bị bỏ rơi.
- Không chứng minh external deliveries thật được mock.
- Không có digital attestations.
- Không xác thực reviewer.
- Không tự revoke token/cleanup.
- Không phân loại false positive.
- Không biến yêu cầu policy thành enforcement.

**Giá trị của test là xác minh những bất biến tư duy**, không thay cho integration test với staging hợp lệ.

## 36. Ứng phó khi active scan gây side effect bất ngờ

Một scan có thể đang trong budget requests nhưng vẫn gây incident: ví dụ chỉ một HTTP request đã gửi email thật hoặc kích hoạt xóa dữ liệu. Phản ứng ưu tiên **safety và bảo toàn evidence**, không phải tiếp tục cho scan hoàn tất.

### 36.1. Runbook phản ứng

1. **STOP:** dùng công tắc ZAP stop/cancel và gateway block identity.
2. **Contain:** ngắt egress, tắt test routes hoặc revoke temporary token nếu cần.
3. **Notify:** báo người trực service, AppSec, SRE và owner theo incident policy.
4. **Preserve:** giữ policy revision, run ID, time window, request counts, redacted logs.
5. **Identify:** operation/role/rule/request nào tạo side effect.
6. **Assess:** dữ liệu nào bị tạo/sửa/xóa, queue nào còn hoạt động, external delivery nào đã xảy ra.
7. **Prevent secondary effects:** tạm dừng fake/test worker, cancel queued jobs đúng owner.
8. **Recover:** restore fixture/database snapshot trong phạm vi, không xóa dữ liệu chung bằng wildcard.
9. **Revoke:** thu hồi session/token và access test.
10. **Verify:** không còn scanner/proxy gửi request, app health bình thường.
11. **Triage findings:** các alerts thu được vẫn được review; scan được ghi partial/incident.
12. **Review policy:** xác định guard nào thiếu, bổ sung test và approval trước rerun.

### 36.2. Không xóa mọi chứng cứ khi cleanup

Khi có sự cố, cleanup “xóa ngay tất cả” có thể làm mất bằng chứng cần root-cause analysis. Phân tách:
- **Stop traffic** ngay.
- **Secure/redact evidence** theo incident rules.
- **Remove/reconcile temporary resources** khi evidence đã được bảo toàn an toàn.
- **Repair app/data state** theo runbook.
- **Gate status** là `SAFETY_INCIDENT_STOP` hoặc tương đương; không biến thành PASS.

### 36.3. Một ví dụ phân tích postmortem

**Tình huống:** GET `/api/export/preview` được phân loại nhầm READ-PURE. Dưới load, route thực tế tạo background export job; scanner tạo 300 jobs.

**Nguyên nhân gốc có thể gồm:**
- Không review side-effect của GET.
- Không có per-operation queue budget.
- Active policy dùng URL path broad.
- Không có mock worker hoặc test queue riêng.
- Stop condition chỉ nhìn 5xx, không nhìn queue growth.

**Khắc phục:** reclassify READ-STATEFUL, exclude generic active, mock export queue, thêm queue canary và approval, dùng targeted integration tests. Không chỉ giảm attack strength rồi thử lại ngay.

## 37. Audit log và mẫu decision record sau mỗi run

Bản ghi cần liên kết **authorization, scan policy, target artifact, actual execution, side effects, findings và cleanup**.

### 37.1. Mẫu báo cáo huấn luyện

```yaml
# Nội bộ, KHÔNG phải schema ZAP/Automation Framework.
active_scan_run_report:
  run_id: "training-zap-028"
  service: "synthetic-orders-api"
  environment: "isolated-staging"
  authorization:
    ticket: "record-approved-ticket"
    approved_by: "verified-identity"
    valid_at_run_time: false

  identity:
    source_revision: "record-commit"
    deployment_image_digest: "record-staging-image"
    zap_version: "record-zap-and-addon-versions"
    scan_policy_digest: "record-trusted-policy"
    context_revision: "record-context"
    test_principals: ["buyer-a-test"]

  scope:
    host_allowlist: ["staging.example.test"]
    expected_operations:
      - "GET /api/products"
      - "GET /api/orders/{id}"
    observed_operations: []
    intentionally_excluded:
      - operation: "POST /api/payments/charge"
        reason: "payment-side-effect"
        alternative: "fake-gateway-integration-test"
      - operation: "POST /api/exports"
        reason: "async-fanout"
        alternative: "mock-queue-regression"

  policy:
    active_rule_ids: "record-actual-list"
    attack_strength: "record-actual-setting"
    alert_threshold: "record-actual-setting"
    input_vectors: "record-actual-setting"

  budget:
    request_cap: 450
    observed_requests: null
    concurrency_cap: 1
    peak_concurrency: null
    5xx_baseline: "NOT_MEASURED"
    unexpected_writes: "NOT_MEASURED"
    external_deliveries: "NOT_MEASURED"

  execution:
    started: false
    completed: false
    required_rules_executed: false
    auth_healthcheck_passed: false
    report_valid: false
    status: "NOT_RUN"

  findings:
    raw: null
    suppressed: null
    confirmed: null
    false_positives: null
    inconclusive: null
    blocking: null

  cleanup:
    scanner_stopped: false
    gateway_closed: false
    test_tokens_revoked: false
    fixtures_reconciled: false
    state: "NOT_VERIFIED"

  decisions:
    analysis_integrity: "NOT_VERIFIED"
    safety: "NOT_VERIFIED"
    findings: "NOT_EVALUATED"
    overall: "ANALYSIS_INCOMPLETE"

  evidence:
    redacted_report_digest: null
    traffic_counter_source: "gateway-or-proxy"
    monitor_source: "staging-observability"
    reviewer: "NOT_ASSIGNED"
    limitations: ["This is an unexecuted training example"]
```

Các `false`, `null` và `NOT_RUN` là cố ý: **bài không khẳng định đã quét**. Một report run thật phải điền giá trị quan sát được, không sao chép `approved_by` rồi coi như đã phê duyệt.

### 37.2. Báo cáo sau active scan phải nêu cả giới hạn

Ví dụ câu kết luận hợp lý:
> “ZAP targeted scan theo policy revision X đã hoàn tất trên bốn GET operations của staging build Y với buyer A synthetic, số request nằm trong quota và không ghi nhận state mutation ngoài dự kiến. Hai operations write được exclude, có integration regression riêng. Có một alert đang triage; chưa có kết luận về các routes ngoài scope.”

Không viết: “0 alerts = ứng dụng không có lỗ hổng”.

## 38. Hai mươi tình huống chọn chính sách và giới hạn tác động

### Tình huống A — “Chỉ GET nên an toàn”

`GET /exports` tạo file và queue job.

**Đánh giá:** READ-STATEFUL, không generic active. Kiểm bằng fake queue integration hoặc scoped target sau approval.

### Tình huống B — “Low strength nên không gây hại”

Một rule gửi request tới `POST /orders`, tạo đơn hàng dù strength thấp.

**Đánh giá:** Side effect theo operation; strength không bảo đảm read-only. Exclude và dùng fixture test.

### Tình huống C — “Threshold High sẽ gửi ít request hơn”

Một admin tăng threshold để “nhẹ cho service”.

**Đánh giá:** Threshold có thể điều chỉnh alerts, **không phải hard request cap**. Cần gateway quota và benchmark thực.

### Tình huống D — “OpenAPI có route nên đã scan”

API description chứa `GET /orders/{id}` nhưng ZAP không có bearer token hợp lệ.

**Đánh giá:** Listed/discovered nhưng chưa reached/tested. Ghi auth gap.

### Tình huống E — “HTTP 403 là bằng chứng BOLA đã chặn”

Cả A→A1 và A→B2 trả 403 do sai CSRF.

**Đánh giá:** Deny-all harness có thể sai, negative test chưa chứng minh owner guard. Cần positive control A→A1.

### Tình huống F — “Quét bằng admin để đủ route”

Admin có quyền xóa user và hoàn tiền, ZAP dự kiến active toàn site tree.

**Đánh giá:** Không phù hợp; dùng least-privilege role runs, exclude destructive routes, manual isolated tests nếu cần.

### Tình huống G — “Regex chỉ match example.test”

Regex match cả hostname `staging.example.test.evil.invalid`.

**Đánh giá:** Exact host parsing và network deny; không dựa substring.

### Tình huống H — “Tất cả requests dưới 200 nên không sao”

Một request tạo email thật ra ngoài.

**Đánh giá:** SAFETY_INCIDENT_STOP; total count không thay side-effect risk.

### Tình huống I — “CI timeout đã dừng scanner”

Runner bị kill, ZAP daemon ở host khác vẫn gửi requests.

**Đánh giá:** Cancel orchestration, network stop, lease TTL và reconciler độc lập.

### Tình huống J — “Scanner không báo lỗi thì đã đủ coverage”

ZAP active stage hoàn tất trên login page, không tới API.

**Đánh giá:** Authenticated operation coverage gap, không PASS.

### Tình huống K — “Full scan luôn tốt hơn baseline”

Full active tự động tác động queue/payments; baseline tìm được headers.

**Đánh giá:** Chọn kỹ thuật theo risk/safety; không dùng full active nếu không có sandbox và limits.

### Tình huống L — “Report rỗng là không có issue”

Parser ZAP JSON lỗi; script bắt exception rồi trả `[]`.

**Đánh giá:** INVALID_REPORT, chặn gate, không tự tạo zero.

### Tình huống M — “ZAP tìm XSS ở JSON reflection”

Alert từ việc thấy input phản chiếu trong JSON; browser không thực thi.

**Đánh giá:** Chưa đủ bằng chứng XSS, source/browser context triage và negative control.

### Tình huống N — “Session tự renew vô hạn”

Login flow trả token mới sau mỗi retry, tạo hàng trăm audit events.

**Đánh giá:** Giới hạn auth attempts và identity resources, stop khi login storm.

### Tình huống O — “Policy mới có thêm nhiều rules”

Tất cả rules enabled nhưng scope không có parameter tương ứng.

**Đánh giá:** Rule count không đồng nghĩa executed coverage. Ghi effective input vectors và operations.

### Tình huống P — “DAST pass, vậy không cần SAST”

Feature flag off ở staging, trong source có unsafe outbound URL fetch.

**Đánh giá:** ZAP chưa test path; dùng Semgrep/CodeQL và config review để kiểm source risk.

### Tình huống Q — “BOLA không có ZAP alert”

Test A/B bằng fixture xác nhận A đọc được B2.

**Đánh giá:** Xử lý vulnerability thật; báo scanner automation gap và bổ sung API ownership regression.

### Tình huống R — “Rate limit 429 chứng minh bảo vệ tốt”

Phần lớn active probes bị 429 trước handler.

**Đánh giá:** Rate limiting có giá trị vận hành nhưng **coverage chưa đủ**; không tính như negative security result.

### Tình huống S — “Không dọn data vì toàn là test”

Export jobs tồn tại qua nhiều ngày và làm queue nghẽn.

**Đánh giá:** Cleanup/TTL và reconciler phải có; state `CLEANUP_INCOMPLETE`.

### Tình huống T — “Risk Low đồng nghĩa không cần xem”

Một alert Low đúng context admin/exposed sensitive resource.

**Đánh giá:** Tool severity không thay business assessment; triage theo asset/exposure/impact.

### 38.1. Nhóm bốn loại lỗi

Với mỗi tình huống, phân loại:
- **Safety violation:** gây side effect, out-of-scope hoặc overload.
- **Coverage/integrity failure:** tool không kiểm đủ/mất auth/report invalid.
- **Detection/triage uncertainty:** alert đúng hay sai chưa rõ.
- **Governance failure:** người đổi policy/threshold mà không có approval.

Nhiều tình huống có thể đồng thời thuộc nhiều nhóm. Ví dụ A vừa **classification error** vừa **side effect risk**.

## 39. Bài thực hành: thiết kế ZAP scan policy cho `orders-api`

Một đội vận hành:
- `orders-api` Java/Spring Boot, PostgreSQL.
- REST operations cho buyer/support/admin.
- Một worker export qua queue.
- Payment/webhook/email integrations.
- Staging tạm, synthetic data, mock payment và fake SMTP.
- Chạy ZAP từ CI ở một runner riêng.
- Repo cũng dùng Semgrep/CodeQL cho source scanning.

### 39.1. Mười hai operation để phân loại

| ID | Operation | Vai trò | Gợi ý risk |
| --- | --- | --- | --- |
| O1 | `GET /api/health` | public | Read-pure |
| O2 | `GET /api/products` | public | Search load |
| O3 | `GET /api/orders/{id}` | buyer | Object ownership |
| O4 | `GET /api/orders/search` | buyer | Query cost |
| O5 | `POST /api/orders` | buyer | Create |
| O6 | `PATCH /api/orders/{id}` | buyer | State mutation |
| O7 | `POST /api/orders/{id}/pay` | buyer | Fake payment but stateful |
| O8 | `POST /api/exports` | support | Async fan-out |
| O9 | `GET /api/exports/{id}/download` | support | Sensitive download |
| O10 | `DELETE /api/admin/users/{id}` | admin | Destructive |
| O11 | `POST /api/webhooks/test` | admin | External callback |
| O12 | `GET /api/me` | authenticated | Identity healthcheck |

### 39.2. Nhiệm vụ học viên

1. Phân loại mỗi operation READ-PURE/READ-STATEFUL/WRITE/UNKNOWN.
2. Chọn operation nào được phép passive seed, A1 targeted hoặc exclude generic active.
3. Xác định role/tenant/test object fixture.
4. Nêu query/parameter vectors không nên fuzz.
5. Chọn subset active rules cần xem documentation.
6. Đặt request/concurrency/time budgets và lý do.
7. Thiết kế một hard gateway quota độc lập ZAP.
8. Nêu stop conditions theo 5xx, auth, queue, writes, external egress.
9. Tạo 2 positive và 2 negative checks về session/operation.
10. Xác định SAST/CodeQL/Manual tests bù phần không active được.
11. Viết cleanup lease/owner tags và kiểm tra final state.
12. Đưa ra decision record trung thực về scope đã kiểm.

### 39.3. Đáp án định hướng

- O1 có thể passive hoặc limited active nếu đã chứng minh vô hại.
- O2/O4 chỉ active có quota và kiểm search cost/caching.
- O3 cần fixture, auth/session, owner oracle; không tự coi ZAP auto đã kiểm BOLA.
- O5–O8 là write/async, nên generic active exclude; dùng integration sandbox.
- O9 download cần data redaction và scoped authorization; thường targeted test có kiểm soát, không fuzz rộng.
- O10 destructive bị deny.
- O11 phải chặn external delivery, thường exclude.
- O12 là identity control; tránh fuzz/session mutation.
- SAST bổ sung cho injection/SSRF/dataflow và auth guard patterns.
- ZAP passive hữu ích cho headers/cookies.
- Findings từ read-only operations không tự chứng minh mọi mutation endpoints an toàn.

### 39.4. Câu hỏi phản biện

Một học viên muốn mở active `POST /orders` vì “đã mock payment”. Hỏi:
- Order create có gửi queue job/email thật không?
- Có idempotency key và rollback không?
- Cleanup có kiểm hết background tasks không?
- Đủ request budget không?
- Có alternative test ít rủi ro hơn không?
- Người có quyền đã đồng ý loại scan này chưa?

**Mock payment chỉ giảm một loại tác động**, không tự làm operation create trở thành READ-PURE.

## 40. Quy tắc lựa chọn giữa active scan và phép kiểm thay thế

Một quy trình thực tế cần quyết định **chọn kỹ thuật ít rủi ro nhất nhưng vẫn cung cấp bằng chứng đủ dùng**.

### 40.1. Ma trận quyết định

| Điều kiện | Đề xuất kỹ thuật |
| --- | --- |
| Header/cookie chỉ cần quan sát | ZAP passive/HTTP integration test |
| Query GET read-only, bounded, auth hợp lệ | Targeted active với rule subset và hard quota |
| SQL construction trong source | Semgrep/CodeQL + unit/integration test |
| SSRF/outbound behavior | Source review + fake outbound/egress-blocked sandbox |
| BOLA multi-tenant | API test A/B/object ownership oracle |
| Stateful order creation | Integration test với fake dependencies + rollback |
| Payment/refund | Mock-only test, thường không generic active |
| Bulk delete/admin privileged | Manual review/isolated test riêng, không auto fuzz |
| Async exports | Fake queue/worker integration |
| Feature chỉ bật production | Config/source review và staging parity plan |
| Đường chưa biết side effects | **Default deny active** đến khi review |
| Không có quyền target rõ | **Không scan** |
| CI scanner lỗi hoặc auth gap | **INCOMPLETE**, khắc phục harness |
| Report có finding thật | Triage và remediation; không làm mất evidence |
| Thay policy để giảm alerts | Governance review, không giả remediation |

### 40.2. Một ví dụ đánh đổi có cấu trúc

Giả sử:
- **Phương án A:** Chỉ passive ZAP và source analysis, rất ít rủi ro nhưng bỏ một số dynamic behaviors.
- **Phương án B:** A + targeted active trên read-only queries, có extra findings nhưng tăng thời gian/staging cost.
- **Phương án C:** Full active trên toàn bộ operations, tìm thêm một số paths nhưng có nguy cơ state mutation.

C chỉ là phương án hợp lệ nếu **quyền và an toàn bắt buộc** cho từng operation đã được chứng minh; nếu có destructive path không thể cô lập, C **không đủ điều kiện** trước khi chấm điểm detection.

Một quyết định hợp lý thường là **B + dedicated integration tests** cho operations không active được, không buộc một scanner phải thử mọi hành vi.

## 41. Câu hỏi tự kiểm cuối bài

1. Active scan khác passive scan ở đâu, và vì sao passive workflow vẫn có thể gây side effects?
2. Vì sao giảm attack strength không biến POST nguy hiểm thành an toàn?
3. Vì sao alert threshold không phải cơ chế giới hạn requests?
4. URL được import từ OpenAPI đã đủ được xem là tested chưa?
5. Làm thế nào kiểm ZAP thực sự đang authenticated bằng buyer A?
6. Vì sao HTTP 403 đơn lẻ không chứng minh BOLA đã được chặn?
7. Vì sao GET có thể phải exclude active scan?
8. Input vectors nào thường cần tránh fuzz đại trà?
9. Phân biệt request budget estimate, scanner soft limit và gateway hard cap.
10. Vì sao `maxAlertsPerRule` không tương đương `maxRequestsPerRule`?
11. Khi tool timeout nhưng daemon vẫn sống, cần lớp bảo vệ nào?
12. Một request làm gửi email thật nhưng vẫn dưới quota; phải làm gì?
13. Tại sao cần test accounts/tenants synthetic và data reset?
14. Security scan gặp 429 toàn bộ routes có thể PASS không?
15. Một ZAP alert High/Low confidence có phải exploit đã xác minh không?
16. Khi nào nên dùng Semgrep/CodeQL thay vì tăng active scan?
17. Một operation bị exclude active có nghĩa “không cần kiểm bảo mật” không?
18. Có nên dùng admin identity cho tất cả ZAP scans không?
19. Khi scanner crash nhưng phát hiện một issue trước đó, xử lý thế nào?
20. Vì sao cleanup state phải tách scan completion?
21. Điều gì phải ghi trong active scan authorization record?
22. CI job pass nhưng policy revision do PR tự chọn; quyết định có đáng tin không?
23. Một active rule được bật nhưng không executed, có coi đã kiểm lớp lỗi đó?
24. Khi nào có thể viết “0 findings trong phạm vi quét” thay vì “an toàn tuyệt đối”?

### 41.1. Đáp án định hướng

1. Active gửi thêm probes; passive đọc traffic nhưng bước tạo traffic/crawl vẫn có thể mutate state.
2. Một request duy nhất cũng có thể tạo write/payment.
3. Threshold điều chỉnh alerts theo rule, không bảo đảm throttling.
4. Không; cần reached, tested và evidence hoàn tất.
5. `/api/me` + positive own-object control và session validity.
6. Deny-all do CSRF/auth hỏng cũng trả 403.
7. GET có thể export, logout, update read receipts hoặc query quá nặng.
8. Token, cookies, CSRF, idempotency, payment identifiers, binary upload, tenant IDs.
9. Estimate chỉ dự báo; scanner option tùy hỗ trợ; gateway thực chặn requests.
10. Alert count khác số probes.
11. Egress block, lease TTL, independent reconciler, token revocation.
12. Stop/contain/incident, không chờ quota.
13. Tránh lộ dữ liệu thật và có thể đối chiếu/cleanup.
14. Không; auth/throttle coverage gap.
15. Không; cần triage evidence/ground truth.
16. Khi có source-level weakness hoặc runtime test không thể an toàn.
17. Không; dùng integration/manual/SAST alternatives.
18. Không; least-privilege role-specific contexts.
19. Giữ finding và ghi run partial/incomplete.
20. Scanner có thể complete nhưng data/jobs/credentials còn sót.
21. Hosts, operations, roles, modes, budgets, prohibited actions, owner, expiry, stop/cleanup.
22. Không; cần trusted policy/evaluator và independent approval.
23. Không; rule enabled không chứng minh run executed.
24. Khi target, auth, rules, scope, report, safety, cleanup đều có evidence và giới hạn được ghi rõ.

## 42. Checklist tiền kiểm – vận hành – hậu kiểm active scan

### A. Trước khi chọn active policy

- [ ] Có **authorization record** đúng host, thời gian, người duyệt và owner trực.
- [ ] Target là môi trường được phép; staging dùng data giả.
- [ ] Source/image/config revision được xác minh, không test nhầm sản phẩm.
- [ ] Đã lập operation inventory theo method, route, role, tenant và side effect.
- [ ] Unknown và destructive operations bị **default deny**.
- [ ] Có bảng lựa chọn active rules với rule IDs từ ZAP version thực.
- [ ] Đã đọc rule descriptions, attack strength và alert threshold semantics.
- [ ] Đã định nghĩa input vectors được phép và không được phép.
- [ ] Có contexts/auth/session và test user đúng quyền tối thiểu.
- [ ] Có positive controls cho account, handler và tenant scope.
- [ ] Có alternate tests cho payment, export, delete, business workflow.
- [ ] Có kế hoạch egress deny/callback mocking.
- [ ] Không chạy full active chỉ vì tool có sẵn.

### B. Trước khi bấm chạy

- [ ] Gateway đã thực thi host/method/route allowlist.
- [ ] Request quota được test với sample traffic.
- [ ] Concurrency, delay và duration limits đã được phê duyệt.
- [ ] Baseline 5xx/latency/CPU/DB/queue metrics được ghi.
- [ ] Có stop switch và người biết cách sử dụng.
- [ ] Payment/email/webhook/queue integrations là giả lập hoặc bị chặn.
- [ ] Synthetic data, accounts và rollback/reset plan đã chuẩn bị.
- [ ] Scanner credential có TTL và phạm vi quyền tối thiểu.
- [ ] Reporting artifacts được redact và access control.
- [ ] Context/scan policy effective configuration được kiểm trong ZAP.
- [ ] Đã thử canary một operation/rule subset.
- [ ] Có cleanup lease/TTL không phụ thuộc runner.

### C. Trong khi chạy

- [ ] Theo dõi actual requests qua gateway.
- [ ] Theo dõi requests/minute, concurrency và rate limits.
- [ ] Theo dõi 5xx, 429, 401, 403 theo route.
- [ ] Theo dõi p95 latency và DB/queue load.
- [ ] Theo dõi unexpected writes, external deliveries, storage growth.
- [ ] Xác minh session/CSRF còn hoạt động.
- [ ] Dừng nếu bất kỳ stop condition bị vi phạm.
- [ ] Không tăng strength hoặc quota để bỏ qua monitoring signal.
- [ ] Không tự follow redirect ngoài allowlist.
- [ ] Ghi run ID/policy revision và rule execution status.
- [ ] Không lưu raw tokens/PII trong logs công khai.

### D. Sau khi chạy

- [ ] Đã stop scanner và chặn thêm traffic.
- [ ] Report có format hợp lệ và đúng run/target.
- [ ] Required operations thực sự reached/tested.
- [ ] Rules đã chạy hoàn tất, không fatal errors hoặc uncovered stages.
- [ ] Raw alerts giữ riêng khỏi suppressed/normalized counts.
- [ ] Risk/confidence được review theo evidence, không coi auto alert là TP.
- [ ] Có danh sách FP, inconclusive và root causes đã xác minh.
- [ ] Exclusions được ghi như limitations, kèm alternative tests.
- [ ] Test tokens/cookies được revoke.
- [ ] Queue/DB/storage fixtures được reconcile đúng owner.
- [ ] Ephemeral environment và ZAP sessions đã cleanup hoặc có ticket.
- [ ] Safety decision và scan integrity decision được lưu riêng.
- [ ] Quality gate không pass khi scan incomplete hoặc safety breach.
- [ ] Policy cần thay đổi có reviewer độc lập và regression test.

## 43. Mẫu runbook ngắn để dán vào ticket quét có kiểm soát

```text
RUN IDENTIFIER:
SERVICE / TARGET BUILD:
STAGING HOST/PORT:
APPROVED OWNER / TIME WINDOW:
RUNNER / SCANNER IDENTITY:
ZAP VERSION AND ADD-ONS:
TRUSTED SCAN POLICY DIGEST:
CONTEXT / USERS / ROLES:
ALLOWED OPERATIONS:
DENIED OPERATIONS:
APPROVED ACTIVE RULE IDS:
ATTACK STRENGTH / ALERT THRESHOLD:
INPUT VECTORS ALLOWED:
REQUEST CAP / ROUTE QUOTAS:
CONCURRENCY / DELAY / TIME LIMIT:
AUTH AND CSRF HEALTHCHECK:
SYNTHETIC DATA / MOCK INTEGRATIONS:
NETWORK / GATEWAY HARD ENFORCEMENT:
STOP CONDITIONS / ON-CALL OWNER:
CLEANUP LEASE AND RECONCILER:
EXPECTED COVERAGE:
ACTUAL COVERAGE:
SCANNER COMPLETION:
SAFETY EVENTS:
RAW / VERIFIED FINDINGS:
FALSE POSITIVES / INCONCLUSIVE:
CLEANUP VERIFICATION:
FINAL DECISION AND LIMITATIONS:
```

Mỗi trường cần dữ liệu cụ thể của run; không điền `N/A` cho những điều kiện bắt buộc để tránh phải trả lời. Nếu một thông tin thiết yếu chưa biết, **không khởi chạy active scan**.

### 43.1. Một báo cáo cuối phù hợp

Một câu kết luận có thể viết:
> “Chúng tôi đã hoàn tất targeted active scan trên các GET operations được phê duyệt của staging build X, với buyer A synthetic, policy Y, request budget Z và không phát hiện side effects ngoài giới hạn đã định. Findings đã được triage theo evidence. Các operation tạo đơn hàng, thanh toán và exports không thuộc phạm vi active scan; kiểm bằng integration tests riêng. Kết luận không áp dụng cho các routes/chức năng ngoài scope.”

Trong vận hành thực, thay X/Y/Z bằng giá trị từ **evidence trusted**; không sao chép mẫu như thể đã thực thi.

## 44. Tổng kết: active scan có giá trị khi có ranh giới rõ

- **Active scan ZAP gửi probes tới ứng dụng chạy**, có thể tạo side effects; passive workflow cũng có thể gửi traffic qua discovery và login.
- **Chọn policy theo rule, operation và side-effect class**, không theo “bật nhiều rules nhất” hoặc strength cao nhất.
- **Attack strength** và **alert threshold** có mục đích khác nhau, không thay sandbox, quota hoặc quyền test.
- **Context và URL regex chưa đủ bảo đảm an toàn** nếu không có method/route/role-aware gateway enforcement và network allowlist.
- **Tính đúng auth/CSRF và operation reachability** là điều kiện của DAST có ý nghĩa.
- **Request budget, concurrency, timeout, health monitoring và stop switch** phải được kiểm độc lập; một request cũng có thể gây tác động không chấp nhận được.
- **Isolated staging, fake integrations, synthetic data, lease/TTL và cleanup verification** là một phần của thiết kế active scan, không phải công việc phụ.
- **Không có alert không đồng nghĩa không có lỗ hổng**; cần scan integrity, actual coverage, report validity và triage.
- **Semgrep/CodeQL và các API regression tests** bổ sung coverage cho source code, object-level authorization và stateful business logic mà ZAP không nên tự động fuzz.
- **CI/CD phải fail-closed với missing scan, unsafe effects hoặc cleanup failure**, trong khi vẫn bảo toàn các findings đã quan sát.
- **Một chính sách active scan tốt được định nghĩa bằng ranh giới được ủy quyền và evidence của rủi ro đã giảm**, không bằng số payload đã gửi hay màu xanh trên dashboard.
