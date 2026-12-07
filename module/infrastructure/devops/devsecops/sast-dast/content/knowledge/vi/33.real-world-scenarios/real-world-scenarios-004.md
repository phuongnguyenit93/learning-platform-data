# DAST làm thay đổi dữ liệu hoặc gọi nhầm dịch vụ bên ngoài

## 1. Một lượt quét DAST có thể gây sự cố dù không tìm thấy lỗ hổng

Một đội DevSecOps muốn kiểm tra nhanh bản ứng dụng vừa triển khai lên staging. Họ chạy **OWASP ZAP** để khám phá và phân tích những trang HTTP, xem các phản hồi và tìm dấu hiệu bảo mật. Sau lượt chạy, báo cáo không có cảnh báo nghiêm trọng. Tuy nhiên, dữ liệu đơn hàng đã bị đổi trạng thái, hàng đợi gửi thông báo có thêm hàng trăm sự kiện và hệ thống email thử nghiệm lại gọi tới một dịch vụ bên ngoài.

Vấn đề không nhất thiết là scanner đã khai thác lỗ hổng. **Việc duyệt trang, chạy crawler, đăng nhập, gửi HTTP request hoặc active scanning đều có thể tạo tác động nghiệp vụ**. Nếu API không phân biệt đúng phương thức an toàn, nếu staging dùng cùng credentials/queue với production, hoặc nếu redirect/callback vượt phạm vi, DAST có thể làm thay đổi dữ liệu hoặc phát sinh traffic không được chủ sở hữu cho phép.

Bài **“DAST làm thay đổi dữ liệu hoặc gọi nhầm dịch vụ bên ngoài”** thuộc chương **Tình huống thực tế** trong mô-đun **DEVSECOPS_SAST_DAST**. Mô-đun giúp phân biệt **SAST và DAST**, xác minh lỗ hổng với **Semgrep, CodeQL, OWASP ZAP** và đưa kết quả vào **CI/CD**. Ở đây trọng tâm là **thực hành vận hành an toàn**: nhận biết chuỗi nguyên nhân, ngăn tác động, ứng phó đúng khi có sự cố và chỉ cho phép quality gate dùng bằng chứng DAST có phạm vi hợp lệ.

**Thông điệp chính:** *Dù scanner đã được trỏ tới một hostname staging, điều đó không bảo đảm mọi hành động phát sinh đều không có tác dụng phụ hoặc mọi dịch vụ được gọi đều nằm trong phạm vi cho phép.*

## 2. Kết quả học tập

Sau bài, người học có thể:

1. Nhận diện những **side effects trực tiếp và gián tiếp** khi quét ứng dụng đang chạy.
2. Phân biệt **quan sát thụ động** với **HTTP traffic do browser, spider, active scanner hoặc test script phát sinh**.
3. Phân tích vì sao **GET chưa chắc an toàn** nếu ứng dụng dùng sai HTTP semantics.
4. Lập sơ đồ ảnh hưởng từ endpoint tới database, queue, notifications, webhook và external APIs.
5. Phân biệt **target allowlist**, **scanner scope**, **client redirect policy** và **network egress control**.
6. Thiết kế môi trường DAST cô lập với **synthetic data, test accounts, service doubles, non-production credentials**.
7. Đặt giới hạn route, phương thức, số requests, tốc độ, thời gian, session và điều kiện dừng.
8. Kiểm chứng **không có data mutation hoặc external call** bằng positive/negative controls và audit events.
9. Dừng quét, cô lập môi trường, điều tra và phục hồi khi phát sinh side effects không mong muốn.
10. Kết hợp **SAST Semgrep/CodeQL** để tìm root cause và **ZAP/API tests** để xác minh hành vi.
11. Xây **quality gate fail closed** cho CI/CD khi scan vượt scope, gây thay đổi dữ liệu hoặc thiếu evidence.
12. Viết báo cáo sự cố/tình huống có timeline, phạm vi ảnh hưởng, bằng chứng và biện pháp ngăn tái diễn.

## 3. Bối cảnh giả định: nền tảng giao nhận HarborCart

**HarborCart** là công ty giả định có ứng dụng web quản lý đơn hàng. Nhóm triển khai release candidate `rc-42` lên staging và dự định chạy DAST trước khi phát hành. Tất cả tên service, dữ liệu và địa chỉ trong bài **đều là ví dụ tổng hợp**, không phải hệ thống thật đã được truy cập:

| Thành phần | Vai trò | Rủi ro nếu DAST chạm nhầm |
|---|---|---|
| `web-staging` | Giao diện đăng nhập/quản lý đơn | Crawler click nhầm thao tác |
| `orders-api-staging` | Xem và thay đổi đơn hàng | Trạng thái đơn bị đổi hoặc bị hủy |
| `billing-sandbox` | Test refund/payment | Tạo giao dịch sandbox không mong muốn |
| `event-bus-staging` | Phát sự kiện nghiệp vụ | Consumer xử lý đồng loạt |
| `mailer-adapter` | Gửi email/SMS qua nhà cung cấp | Phát sinh traffic/cước tới dịch vụ ngoài |
| `webhook-dispatcher` | Gọi callback đã cấu hình | Gửi dữ liệu sang host ngoài scope |
| `identity-staging` | Tạo test sessions | Lockout/token churn khi nhiều login |
| `audit-store` | Lưu changes/requests | Nguồn điều tra, cần chống sửa |

Trong tình huống, một crawler thăm `/orders`, nhìn thấy link kiểu `/orders/ord-104/cancel` và truy cập như một URL thông thường. Một thao tác khác gửi request tới endpoint "send invoice" trong khi `mailer-adapter` vẫn trỏ nhầm sang provider thật. Báo cáo ZAP chỉ phản ánh một phần bề mặt HTTP, nhưng hậu quả lan xuống các tầng khác.

### 3.1. Đây là case study để học, không phải báo cáo sự cố có thật

Không có request nào tới HarborCart hoặc dịch vụ bên ngoài được thực hiện khi soạn bài. Mốc thời gian, số sự kiện, rủi ro và phản hồi đều **giả định**. Trong môi trường làm việc thật, chỉ quét **tài sản có văn bản cho phép**, dùng build staging được xác minh và tuân thủ điều khoản của bên cung cấp dịch vụ liên quan.

## 4. Định nghĩa side effect trong kiểm thử DAST

Một **side effect** là thay đổi trạng thái hoặc tác động ngoài kết quả đọc thuần: ghi database, xóa record, sinh đơn hàng, tiêu thụ token, gửi event, gửi email, gọi dịch vụ thanh toán, tạo log chứa dữ liệu nhạy cảm, chiếm tài nguyên hoặc tăng chi phí.

| Loại | Ví dụ | Có nhìn thấy ngay trong HTTP response? |
|---|---|---|
| **Data mutation** | `UPDATE orders SET status='cancelled'` | Không luôn; endpoint có thể trả `200` chung |
| **Workflow mutation** | Chuyển đơn từ pending sang shipped | Có thể chỉ thấy qua request kế tiếp |
| **Security state** | Vô hiệu token, reset password, khóa tài khoản | Có thể xảy ra không đồng bộ |
| **Event emission** | Publish `OrderCancelled` | Không nhất thiết |
| **External call** | Gửi webhook, email, SMS, gọi payment API | Thường không thể suy từ response |
| **Resource pressure** | Đầy queue, DB pool, connection, quota | `429/503` chỉ xuất hiện khi đã tác động |
| **Audit/logging effect** | Lưu raw bearer token vào third-party log | Có thể không có phản hồi đặc biệt |
| **Cross-tenant contamination** | Data test được ghi vào tenant khác | Có thể trả cùng `200` |

**Không xem việc thay đổi dữ liệu staging là vô hại theo mặc định.** Staging có thể dùng chung accounts, shared queues, object storage, dashboards hoặc cơ chế backup với môi trường khác. Khả năng khôi phục và phạm vi data classification phải được xác minh trước.

## 5. Passive, crawler, active: ai là người thực sự gửi request?

| Hoạt động | Nguồn HTTP requests | Khả năng gây side effects |
|---|---|---|
| **ZAP passive scan rules** | Phân tích messages mà ZAP đã quan sát | Tự phần phân tích thụ động không cần gửi payload tấn công, nhưng **traffic nguồn** có thể thay trạng thái |
| **Browser qua ZAP Proxy** | Người dùng hoặc browser tự tải tài nguyên, form/XHR | Có; click, prefetch, redirect, script |
| **Traditional Spider** | Crawler khám phá link/URL | Có; đặc biệt khi GET được lập trình có mutation |
| **AJAX Spider** | Browser-driven tương tác SPA | Có; UI có thể kích hoạt workflow |
| **Active Scan** | Scanner gửi nhiều request/payload theo policy | Rủi ro cao hơn, có thể thay data hoặc tạo tải |
| **ZAP Baseline** | Thường spider/crawl rồi chạy passive analysis | Vẫn **phát HTTP requests** trong phần khám phá |
| **API regression test** | Test harness gọi API theo fixtures | Có; phụ thuộc method/route/actor |
| **Burp Proxy / Repeater / Scanner** | Browser/manual replay hoặc automation tùy phiên bản | Có; công cụ không bảo đảm request là read-only |
| **Semgrep / CodeQL SAST** | Phân tích code và metadata/build | Thông thường không tạo HTTP DAST workload tới target; build hooks/scripts vẫn cần kiểm soát |

Một hiểu nhầm nguy hiểm là **"ZAP Baseline là passive nên không làm thay đổi ứng dụng"**. Passive rules không tạo payload riêng để kiểm thử chủ động, nhưng **spider tạo traffic tới ứng dụng**, và chính traffic đó có thể kích hoạt chức năng sai thiết kế.

## 6. Sơ đồ chuỗi tác động vượt khỏi HTTP response

```mermaid
flowchart LR
    Z["ZAP Spider/DAST client"] --> W["Staging gateway"]
    W --> A["Orders API: GET /orders/.../cancel"]
    A --> DB["Staging DB: order status change"]
    A --> Q["Event bus: OrderCancelled"]
    Q --> N["Notification worker"]
    N --> EX["External mail/SMS provider"]
    Q --> R["Refund service"]
    R --> PAY["Payment sandbox hoặc provider thật nếu cấu hình sai"]
    W --> L["HTTP response 200/302"]
    A --> L
    DB --> AU["Change-data audit"]
    EX --> AU
    PAY --> AU
```

Trong sơ đồ, một HTTP response `200` không nói rõ event worker đã làm gì sau đó. Muốn xác minh tác động, phải kiểm **database state, queue event IDs, outbound HTTP logs, external sandbox receipts và actor/audit trail**, không chỉ status code.

### 6.1. Các điểm cần kiểm trước khi scan

1. Mọi đường từ HTTP handler tới **state-changing command**.
2. Mọi consumer đọc các events mà endpoint có thể phát.
3. Mọi adapter có thể tạo **network egress** hoặc gửi notification.
4. Những credentials thực sự đang mount vào staging workloads.
5. Những tác động **có thể rollback và không thể rollback**.

Không xây kế hoạch quét dựa trên giả định "chỉ có GET/HTML, sẽ không có tác dụng phụ" nếu chưa có bằng chứng ở app route inventory.

## 7. Tình huống A: crawler gọi GET nhưng đơn hàng bị hủy

Ứng dụng cũ có endpoint:

```http
GET /orders/ord-104/cancel HTTP/1.1
Host: staging.example.test
Cookie: session=<REDACTED_TEST_SESSION>
```

Người phát triển từng gắn link "Hủy đơn" vào một trang HTML. Ứng dụng xử lý GET như hành động đổi trạng thái. Dù link có dialog xác nhận trong JavaScript, **một crawler không nhất thiết thực hiện dialog y hệt người dùng**, và request HTTP trực tiếp vẫn có thể đến handler.

### 7.1. Nguyên nhân gốc từ hai phía

- **Ứng dụng:** dùng **GET cho thao tác thay đổi trạng thái**, không yêu cầu xác nhận/CSRF controls đúng, có thể thiếu owner/state invariant.
- **Cấu hình DAST:** crawler có quyền auth, route nhạy cảm không được loại trừ và không có guardrails.
- **Môi trường:** data fixtures không cô lập hoặc event consumers được bật theo cấu hình thật.
- **Phát hiện:** chỉ xem ZAP Alerts, không kiểm diff data và event queue sau chạy.

**Scanner không chịu trách nhiệm sửa HTTP semantics của ứng dụng**, nhưng team vận hành DAST vẫn phải **đánh giá tác động và giới hạn quét** để không gây sự cố. Hai trách nhiệm tồn tại đồng thời.

### 7.2. Điều nào là bằng chứng đã xảy ra mutation?

Cần đối chiếu: audit event `OrderCancelled` với ID `ord-104`, actor test, timestamp và upstream request ID; DB snapshot trước/sau; event-bus record và consumer side effect. **Một HTTP 200 duy nhất chưa đủ** để khẳng định state đã đổi; tương tự, code có đường mutation không chứng minh request đã chạy trên release cụ thể.

## 8. Timeline sự cố A (hoàn toàn giả định)

| Thời điểm UTC | Event | Evidence kỳ vọng | Quyết định |
|---|---|---|---|
| 09:00 | Deploy `rc-42` lên staging | Image digest, config revision | Gắn scan target |
| 09:10 | ZAP context nhận auth session Alice-test | Session preflight, marker | Đủ khả năng vào private pages |
| 09:12 | Spider bắt đầu từ `/orders` | Scan ID, scope và settings | Theo dõi |
| 09:13 | GET `/orders/ord-104/cancel` | ZAP history, gateway request ID | Bất thường cần điều tra |
| 09:13 | DB status chuyển `pending → cancelled` | Change-data audit | **Tác động xác nhận** |
| 09:14 | Event worker phát thông báo | Queue event + delivery audit | Có thể vượt tác động ban đầu |
| 09:15 | Guardrail nhận mutation unexpected | Data sentinel/alert | **STOP scan** |
| 09:16 | Dừng scanner và egress outbound | Scan job state, egress logs | Containment |
| 09:30 | Owner xác minh số record affected | Snapshot diff, ticket | Bắt đầu recovery |
| 10:20 | Reset dữ liệu test sau phê duyệt | Controlled recovery evidence | Không xóa audit logs |

Các mốc dùng cho bài học về **thứ tự ứng phó**, không phải tiêu chuẩn SLA hay sự kiện đã xảy ra. Trong hệ thật, cần điều tra queue consumers vẫn đang chạy **sau khi scanner đã dừng**, vì tác động có thể tiếp diễn.

## 9. Vì sao GET có thể gây side effect dù chuẩn HTTP coi nó là phương thức an toàn?

Theo ngữ nghĩa HTTP, các phương thức như GET được thiết kế cho việc **truy xuất** thay vì yêu cầu một thay đổi trạng thái nghiệp vụ. Tuy nhiên phần mềm có thể vi phạm quy ước; crawler, browser prefetch, link preview và caching proxy thường **được phép giả định GET an toàn về mặt mong muốn của client**.

| Ví dụ handler sai | Tác động | Sửa hướng nguyên tắc |
|---|---|---|
| `GET /cancel?id=104` | Hủy đơn | Dùng action `POST` có authz/CSRF/idempotency phù hợp |
| `GET /reset-password?user=alice` | Thay credential/token | Dùng flow được xác minh và rate-limited, không trigger qua link đọc |
| `GET /send-invoice?order=104` | Gửi email/hóa đơn | Chuyển sang command endpoint, confirmation & audit |
| `GET /refresh-stock` | Ghi DB/cache/queue | Tách safe read khỏi mutation |
| `GET /trigger-webhook` | Gọi URL callback | Command được phê duyệt, egress allowlist |

Không phải mọi logging, metrics hoặc cache refresh khi GET đều là vi phạm nghiêm trọng theo cùng nghĩa nghiệp vụ; nhưng **những thao tác hữu ý làm thay đổi dữ liệu/tiền/quyền** không nên được kích hoạt chỉ bằng GET.

### 9.1. Đổi GET thành POST có tự giải quyết mọi rủi ro?

**Không.** DAST active, test harness hoặc browser cũng có thể gửi POST/PUT/PATCH/DELETE. Một POST thiếu authorization, CSRF protections hoặc không kiểm state vẫn có side effects khi scanner chạm tới. Phải kết hợp **thiết kế endpoint đúng + quyền + xác nhận + dữ liệu sandbox + controls phía scanner/mạng**.

## 10. Tình huống B: DAST gọi nhầm dịch vụ bên ngoài

Staging có endpoint `POST /api/invoices/send` để gửi hóa đơn. API đặt job vào `event-bus-staging`, nhưng biến cấu hình `MAIL_PROVIDER_BASE_URL` lại trỏ sang **nhà cung cấp email thật** thay vì test double. Scanner hoặc người kiểm thử gọi endpoint với tài khoản test; HTTP trả `202 Accepted`, nhưng event worker nhận việc và thực hiện **external API call** sau đó.

Một dạng khác: một trang có link hoặc redirect sang **SSO/analytics/CDN/payment provider ngoài scope**; crawler/browser có thể đi theo đường này tùy cài đặt. Sự tồn tại của URL trong ZAP History **không cấp quyền quét** host đó. Cần tách hai sự việc:

1. **Scanner-originated traffic** vượt scope: ZAP/browser gửi request trực tiếp tới host bên ngoài.
2. **Server-originated egress**: ứng dụng staging gọi host ngoài quyền do request/queue/callback kích hoạt.

**Host allowlist trong ZAP chỉ có thể kiểm soát một phần nguồn thứ nhất; không tự chặn nguồn thứ hai ở backend.**

## 11. Redirect, callback, webhook và dependency: bốn đường đi dễ bị bỏ sót

| Đường đi | Dấu hiệu | Rủi ro | Control thích hợp |
|---|---|---|---|
| **HTTP 3xx redirect** | `Location` dẫn sang origin khác | Browser/scanner theo redirect ngoài scope | Redirect policy và scan allowlist |
| **HTML/JS link** | Link tới CDN/SSO/analytics | Crawl hoặc browser request tới third party | Scope allowlist, context excludes, test browser |
| **Webhook/callback** | Request body hoặc config chứa callback URL | Backend gửi dữ liệu ra mạng ngoài | Server-side URL validation + egress firewall |
| **Background integration** | Event queue kích hoạt provider client | Gửi email/SMS/payment sau request | Mock adapter, sandbox credentials và queue isolation |
| **External metadata fetch** | Service lấy avatar, PDF hoặc URL | Có thể gây SSRF nếu URL không tin cậy | Network allowlist, deny private/internal destinations |
| **Proxy chain** | Gateway chuyển request qua upstream ngoài dự định | Target cuối khác host trong cấu hình | Network path verification, proxy logs |

### 11.1. Không chỉ kiểm hostname ban đầu

Cho phép `https://staging.example.test` không đồng nghĩa mọi **redirect chain, DNS resolution, reverse proxy upstream và application-originated callbacks** đều an toàn. Một thiết kế có trách nhiệm cần kiểm từng hop và **network egress policy** ở đúng bên phát request.

## 12. Sơ đồ hai loại traffic ngoài ý muốn

```mermaid
flowchart TD
    S["DAST test runner / ZAP"] --> P["Authorized staging origin"]
    S -. "Follow redirect/link" .-> X["External identity/CDN host"]
    P --> A["Application API"]
    A --> Q["Async queue"]
    Q --> W["Mailer/payment/webhook worker"]
    W -. "Outbound HTTPS" .-> E["External provider"]
    A -. "Server-side callback/fetch" .-> E
    S --> C["Scanner scope policy"]
    W --> N["Server egress firewall/DNS policy"]
    A --> N
    C -. "Chỉ kiểm client/scanner traffic" .-> X
    N -. "Chặn backend egress" .-> E
```

**Chỉ nhìn file report của ZAP có thể không thấy backend egress.** Cần log egress gateway, DNS queries, service mesh telemetry và stub-provider counters nếu muốn khẳng định không có request sang dịch vụ bên ngoài.

## 13. `200 OK`, `202 Accepted` hay `302 Redirect` có thể che tác động tiếp theo

| Status quan sát | Điều có thể nói | Điều không được tự suy |
|---|---|---|
| `200` | Server trả thành công cho request | Không có DB mutation hoặc event phát sinh |
| `201` | Có thể đã tạo resource theo endpoint | Resource có an toàn, synthetic hay không |
| `202` | Server nhận xử lý bất đồng bộ | Background job chưa chạy hoặc không gửi ra ngoài |
| `302` | Có hướng chuyển tiếp client | Scanner/browser không tiếp tục tới external origin |
| `401/403` | Request bị từ chối trong một ngữ cảnh | Mọi request/token/role đều bị từ chối như vậy |
| `429` | Có layer giới hạn tốc độ | Trước đó không gây áp lực hoặc mutation |
| `500` | Có lỗi khi xử lý | Transaction đã rollback tất cả downstream effects |

**Một HTTP 500 vẫn có thể theo sau thao tác đã commit rồi mới lỗi khi gửi phản hồi.** Vì vậy **retry** một POST không idempotent có thể nhân đôi tác động. Khi điều tra, dùng **request ID, idempotency key và audit state**, không coi response thất bại đồng nghĩa "chưa có gì xảy ra".

## 14. Phân loại mức nguy hiểm trước khi bật một lượt quét

Đừng xét độ nguy hiểm chỉ dựa trên số lượng requests. Một request duy nhất gửi notification thật hoặc thay đổi quyền admin có thể nghiêm trọng hơn hàng nghìn requests đọc static assets.

| Nhóm endpoint | Ví dụ | Rủi ro | Cách xử lý trước scan |
|---|---|---|---|
| Public read-only | `GET /health`, `GET /products` | Thấp nếu thật sự safe và đủ giới hạn | Cho phép trong test budget |
| Authenticated read | `GET /account/me`, `GET /orders/{id}` | Lộ PII nếu logs/evidence sai | Test actor, data tổng hợp, oracle |
| Mutating business API | `POST /orders`, `PATCH /profile` | Ghi DB hoặc event | Fixtures/reset, per-route approval |
| Destructive API | `DELETE /orders`, `POST /cancel` | Mất dữ liệu/đổi workflow | Mặc định exclude, chỉ mở theo test plan riêng |
| Security-sensitive | `/password/reset`, `/mfa/enroll` | Lockout/token churn | Mock riêng; không tự crawler |
| Billing/payment | `/refund`, `/charge` | Giao dịch/cước ngoài dự tính | Sandbox thật sự, credentials test, hard budget |
| Notifications | `/send-email`, `/send-sms` | Spam/cost/phát lộ thông tin | Stub/sink nội bộ, deny external egress |
| Webhook/export | `/callback`, `/export` | External requests/large data exports | Test destinations allowlisted, network controls |
| Operational/admin | `/reindex`, `/purge`, `/reset` | Tác động hạ tầng và môi trường khác | Ngoài scope trừ khi có kế hoạch phê duyệt |

**Phương thức HTTP chỉ là một tín hiệu.** API có thể dùng sai GET cho mutation hoặc dùng GraphQL POST cho query đọc thuần. Cần phân loại theo **hành vi thực, downstream dependencies và giá trị nghiệp vụ**.

## 15. Preflight: câu hỏi bắt buộc trước khi quét DAST

Một engagement/scan plan cần trả lời:

1. **Ai sở hữu target** và đã cấp quyền cho loại thử nghiệm nào?
2. **Origins, IP ranges, paths, roles, methods** nào được phép? Redirect/SSO có nằm trong scope không?
3. Target là **staging cô lập, pre-production hay production có phê duyệt đặc biệt**?
4. **Source SHA, container image digest, config revision** nào đang chạy? Có thể bị redeploy giữa scan không?
5. Có **dữ liệu thật, secret thật, queue/service dùng chung production** không?
6. API nào **thay state, gửi event, thanh toán, email/SMS hoặc gọi webhook**?
7. Scanner sẽ chạy **passive observation, spider, AJAX spider, active scan hay API workflow**? Mỗi chế độ có ngân sách riêng không?
8. Có **danh sách route exclude**, login/logout, CSRF/refresh token hay destructive form không?
9. Có **global request rate, concurrency, max URLs, max runtime, max retries** được owner duyệt không?
10. Có **telemetry và kill switch** để dừng cả traffic scanner lẫn tác động downstream không?
11. Có **before/after snapshots, synthetic markers và cleanup** không?
12. Ai chịu trách nhiệm **monitor, incident response, recovery, sign-off**?

Nếu chưa biết backend có liên kết với provider thật hay không, **không chạy active scan hoặc crawler rộng rồi hy vọng không có gì xảy ra**. Dừng ở bước kiểm cấu hình/kiến trúc, tạo sandbox hoặc mock trước.

## 16. Inventory route/method: dùng contract và kiểm side effects thực

Ví dụ bản kê khai nội bộ:

| Route/operation | Method | Scope quét | Side effect | Dependency | Guardrail |
|---|---|---|---|---|---|
| `/health` | GET | Cho phép | Không có mutation nghiệp vụ | Local app | Rate cap |
| `/catalog` | GET | Cho phép | Đọc dữ liệu | DB read replica/test | Auth nếu cần |
| `/orders/{id}` | GET | Cho phép với actor test | Đọc PII giả lập | Orders DB | Data synthetic/tenant controls |
| `/orders/{id}/cancel` | GET trong legacy code | **Loại trừ** | Đổi status + event | DB, queue | Refactor endpoint, test riêng |
| `/orders/{id}/cancel` | POST ở bản sửa | Chỉ workflow được duyệt | Đổi status + event | DB, queue | CSRF/authz/idempotency/fixture |
| `/api/invoices/send` | POST | Mặc định exclude | Gửi job/email | Mailer provider | Stub adapter/test recipient |
| `/api/payments/refund` | POST | Mặc định exclude | Hoàn tiền sandbox | Billing | Sandbox, deny real credentials |
| `/export?target=...` | GET/POST theo ứng dụng | Review trước | Export/HTTP callback | Object store/external | Scoped destinations/egress |

Các dòng là **mô tả ví dụ**, không phải metadata lấy từ OpenAPI của HarborCart thật. Ở hệ thống thực, dùng **API specifications, code owners, middleware, event catalog và runtime tracing** để xác nhận behavior; không tin tên route hoặc method một cách mù quáng.

### 16.1. OpenAPI là điểm bắt đầu, không phải hợp đồng side effects đầy đủ

OpenAPI có thể mô tả GET/POST, parameters và response codes nhưng không nói rõ mỗi handler có **gửi email, publish Kafka event, gọi webhook hoặc ghi sang shared database** hay không. Cần bổ sung **side-effect inventory** và route classification có xác nhận của service owner.

## 17. Phạm vi kiểm thử không chỉ là hostname

Một scope an toàn tối thiểu nên bao gồm:

| Trục | Ví dụ trong staging giả định | Lý do |
|---|---|---|
| Origin | `https://staging.example.test` | Tránh host ngoài quyền |
| Path | `/health`, `/catalog`, `/orders/{id}` | Exclude operations nhạy cảm |
| Method | GET trong danh sách đã xác minh safe | Ngăn mutation ngoài kế hoạch |
| Actor | `alice-test` trong tenant blue | Không dùng account thật |
| Tenant | `tenant-blue-synthetic` | Ngăn chạm dữ liệu khách hàng |
| State | Orders test ở trạng thái draft | Có thể reset sau thử nghiệm |
| Request budget | Tối đa theo plan đã duyệt | Không tạo tải ngoài khả năng |
| External origins | Không có, trừ mock allowlist rõ | Không tự đi theo SSO/CDN/provider |
| Time window | Buổi test được owner chấp thuận | Dễ monitor và dừng |
| Artifact | Image digest cố định | Không kiểm lẫn nhiều bản release |

**Một ZAP context "in scope" chưa tự biến requests thành được cấp phép**. Quyền kiểm thử phải được người sở hữu hệ thống xác nhận; scope của tool chỉ là một kiểm soát hỗ trợ.

## 18. Synthetic data, test identities và giới hạn blast radius

Một môi trường staging đủ an toàn không chỉ có hostname khác:

- Dùng **tenant, orders, customer IDs, email addresses** giả lập; không copy PII production nếu không có xử lý pháp lý và kỹ thuật phù hợp.
- Không dùng **production payment credentials**, real email tokens hoặc long-lived admin credentials.
- Cô lập **database/schema, cache, object bucket, event topics, queue consumers** với production.
- **Email/SMS** vào **local mail sink/test mailbox**, không phải provider thật; nếu nhà cung cấp có sandbox API, vẫn xác minh sandbox key và không có side effects ra khách hàng.
- **Webhooks** trỏ tới receiver stub được kiểm soát, không gọi callback của đối tác thật.
- Dùng **fake inventory** đủ để test order flows và cleanup, không đụng sản phẩm/dữ liệu khách hàng.
- Không tạo hàng nghìn actor tự động; giới hạn login để tránh lockout hoặc token churn.
- Ghi **baseline checksum/counters** trước scan, kiểm trạng thái sau scan và sau cleanup.

### 18.1. Sandbox API có thể vẫn gây chi phí hoặc phát event

Một "sandbox" của nhà cung cấp có thể có **quota, logs, webhooks hoặc dữ liệu đối tác**. Không tự suy mọi request tới sandbox là miễn phí/an toàn. Chỉ dùng test account/recipient do provider và app owner chấp thuận, trong request budget và dữ liệu không nhạy cảm.

## 19. Kiểm kết nối service-to-service trước khi quét

Trong hệ microservice, stage application có thể chạy trên cluster staging nhưng gửi đi:

```text
orders-api-staging
  ├─ database: staging-orders-db       [test-only]
  ├─ cache: staging-redis              [test-only]
  ├─ event bus: shared-kafka           [RISK: shared]
  ├─ mailer: email-provider.example    [RISK: external]
  ├─ payment: real-payment.example     [RISK: real credentials?]
  └─ webhook: dynamic callback URL     [RISK: user controlled]
```

**Ví dụ chỉ minh họa rủi ro**, không phải DNS/hosts đã được kiểm. Điều cần ghi cho mỗi dependency: **network endpoint, account credentials, tenant/project ID, data classification, egress policy, downstream consumers và giới hạn/tác động**. Nếu phát hiện shared resource hoặc unknown external integration, gắn trạng thái **BLOCKED_ENVIRONMENT** và sửa isolation trước.

### 19.1. Chỉ tắt email delivery ở UI chưa chắc đủ

Nếu backend vẫn publish `SendInvoice` vào queue có worker đang chạy, "tắt gửi email trong trang cài đặt" chưa chặn service ngoài. Kiểm điều kiện ở **producer, queue routing, consumer và network egress**, không chỉ một feature flag.

## 20. Egress deny-by-default: phòng thủ khi scanner không thấy traffic hậu trường

Thiết kế khuyến nghị cho staging DAST có kiểm soát:

1. Cấm outbound traffic từ **app pods và workers** tới Internet theo mặc định.
2. Chỉ cho phép các destinations cần thiết, ưu tiên **internal stubs**.
3. Tách **DNS resolution**, service mesh/proxy routing và firewall; đừng dựa duy nhất vào một hostname string.
4. Từ chối hoặc cô lập **private metadata endpoints, cluster internals và sensitive IP ranges** đối với các URL do người dùng cung cấp.
5. Có **egress logs, DNS telemetry, blocked-call counters** để kiểm evidence.
6. Thử "negative control" bằng một endpoint giả định ngoài allowlist trong **môi trường cô lập** và xác nhận **không có external connection**.
7. Nếu egress policy không hoạt động, **không** tự động thay sang allow-all để giúp scan chạy.

### 20.1. DNS/redirect làm hostname validation khó hơn

Đơn thuần kiểm chuỗi URL bắt đầu bằng `https://allowed.example.test` là sai: có thể có userinfo, hostname giống tiền tố, alternate encodings, redirect và DNS mapping. Cần **parse URL đúng chuẩn, chuẩn hóa host, resolve và kiểm điểm kết nối thực tế**, rồi enforce network policy. DNS allowlist không thay thế network segmentation vì DNS answers có thể thay đổi theo thời gian.

## 21. Hai lớp allowlist độc lập cho hai nguồn traffic

| Kiểm soát | Bảo vệ nguồn traffic nào? | Không tự ngăn được điều gì? |
|---|---|---|
| **ZAP context/scope** | Scanner crawl/scan lựa chọn URLs | App server gọi webhook ra ngoài |
| **ZAP route exclusions** | Giảm khả năng tool gửi request vào path cụ thể | Client/browser hoặc service khác gửi tới path ấy |
| **Client redirect policy** | Giới hạn hops từ client theo config | Backend gửi request ngoài scope |
| **CI network sandbox** | Ngăn scanner runner chạm host ngoài quyền | Backend worker chạy ở cluster khác |
| **App/worker egress firewall** | Giới hạn outbound network từ backend | Scanner follow link sang IdP khác |
| **Mock adapters** | Ngăn external side effects ở integration boundary | State mutation nội bộ DB |
| **Database/queue isolation** | Giới hạn thay đổi và propagation | Email provider nếu config vẫn mở |

**Bảo vệ theo chiều đi:** scanner-originated calls cần scanner scope **và** runner network restrictions; server-originated calls cần backend policy **và** mock/integration isolation. Không dùng một control để tuyên đã giải quyết cả hai vấn đề.

## 22. OWASP ZAP context, include/exclude và authentication scope

Trong ZAP Desktop, người kiểm thử có thể thiết lập **context/scope**, loại URLs không cần quét và điều chỉnh cách spider/active scan hoạt động theo **phiên bản, add-ons và API đang dùng**. Quy trình thận trọng:

1. Xác định **chính xác** staging origin được phép và paths được chủ sở hữu phê duyệt.
2. Chỉ thêm origin đó vào context; kiểm **regex/URL matching** để không match subdomains/hosts ngoài ý muốn.
3. Loại trừ endpoints nhạy cảm: `/cancel`, `/refund`, `/send`, `/reset`, `/delete`, admin commands và callback endpoints theo inventory.
4. Giới hạn **HTTP methods, scan jobs, spider depth/URLs, time, concurrency và requests** ở mức tổ chức cho phép (kiểm options thực tế trên bản tool).
5. Không tự bật **AJAX Spider hoặc Active Scan** chỉ vì passive chưa có nhiều findings.
6. Nếu cần auth, dùng **test account**, session isolation và positive control; không dùng quyền admin production.
7. Xem **planned scan configuration** với app owner trước khi chạy.
8. Trong lúc quét, theo dõi HTTP History và **target-side metrics**; đừng chờ tới lúc report kết thúc.

### 22.1. Exclude path bằng regex không phải firewall

Một regex exclusion sai có thể lọt URL động hoặc query parameters. Ngược lại, một browser test đã được đăng nhập vẫn có thể gửi requests ngoài ZAP job; những requests đó không nhất thiết tuân thủ **active scan excludes** theo cách người dùng mong đợi. Hãy xác minh control qua **positive/negative routing tests** và network egress policy.

## 23. ZAP Baseline và spider: đọc đúng ý nghĩa của "passive"

Ví dụ về mặt kiến trúc:

```text
Start ZAP Baseline
   -> traditional spider/crawl URLs in allowed staging scope
   -> collect HTTP requests and responses
   -> passive analysis of observed messages
   -> generate HTML/JSON report
```

Một số flags của ZAP Baseline có thể giới hạn **thời gian spider**, không tự bảo đảm **số requests, loại phương thức hoặc zero side effects**. Vì vậy:

- **Không** chạy Baseline lên target chưa được rà soát GET safety.
- Giới hạn target/paths và xác minh scope matches đúng.
- Kiểm redirect behavior và browser/crawler requests thực.
- Tắt hoặc loại route mutating ngay cả khi nó dùng GET.
- Trước khi áp CI, chạy **preflight canary trong môi trường cô lập** và kiểm side-effect counters.
- Report chỉ có ý nghĩa nếu spider/scope và passive processing **hoàn tất theo điều kiện plan**.

**SAST khác DAST:** Semgrep/CodeQL không cần request route runtime để phát hiện code pattern; ZAP cần request thật để quan sát response, do đó **tác động vận hành** không thể chỉ đo bằng độ nghiêm trọng alert.

## 24. API definition import, schema discovery và routes "nguy hiểm nhưng có trong tài liệu"

Khi import **OpenAPI/GraphQL** hay danh sách URLs vào DAST, **schema có nhiều operations không đồng nghĩa mọi operation được phép chạy**. Ví dụ:

| Operation trong schema | Có thể cần kiểm bảo mật? | Được tự gọi bằng automated active scan? |
|---|---|---|
| `GET /public-products` | Có | Chỉ sau safe-read review/scope |
| `POST /orders` | Có | Không nếu chưa có synthetic fixture và cleanup |
| `POST /refund` | Có | Không khi payment adapter không mock/sandbox |
| `POST /notifications/send` | Có | Không khi email/SMS có thể đi ra bên ngoài |
| `DELETE /customers/{id}` | Có | Không trước khi có plan riêng và recovery |
| GraphQL mutation `cancelOrder` | Có | Không vì cùng endpoint `/graphql` vẫn đổi state |

**Cùng path `/graphql` có thể có query và mutation khác nhau**. Do đó route-only exclude không luôn đủ; cần xét **operation names, payload semantics, auth state và backend side effects**. Nếu tool không có control chính xác cho operation, hãy **không tự động chạy operation đó**, chuyển sang test harness có allowlist và fixtures.

## 25. Dựng vùng DAST staging gồm nhiều lớp bảo vệ

```mermaid
flowchart TD
    R["CI DAST runner (isolated)"] --> P["Scanner request policy: allowlist + budget"]
    P --> GW["Staging ingress allowlisted"]
    GW --> APP["App pods: test config"]
    APP --> DB["Synthetic DB / resettable snapshots"]
    APP --> Q["Staging-only queue/topic"]
    Q --> M["Stub mailer/payment/webhook adapters"]
    APP --> M
    APP --> E["Deny-by-default network egress"]
    M --> E
    E -. "Denied" .-> EXT["Internet / real provider / production networks"]
    DB --> S["Audit + before/after sentinel"]
    Q --> S
    E --> S
    S --> K{"Any forbidden mutation / egress?"}
    K -- "Có" --> STOP["Stop scan + isolate + incident triage"]
    K -- "Không" --> OK["Continue bounded authorized observations"]
```

Kiến trúc này **không tuyệt đối loại mọi rủi ro**: một stub có thể được cấu hình sai, một volume có thể dùng chung hoặc rules network có thể thiếu namespace. Vì vậy phải kiểm **đường đi thực**, không chỉ review sơ đồ và file cấu hình.

## 26. Canary trước scan: xác minh rằng môi trường không còn đường ra nguy hiểm

**Canary** trong bài là một bộ kiểm tra ít tác động trước khi cấp quyền scan:

1. Đọc **deployment image digest/config revision** của target và dependencies.
2. Xác nhận `/health` và **một synthetic read endpoint** hoạt động đúng.
3. Xem **network egress policy thực sự được áp** cho app pods, workers và scanner runner.
4. Kiểm số lượng sự kiện trong synthetic queue, database records và mail-sink inbox ở mốc ban đầu.
5. Gửi **một request thử nghiệm đã phê duyệt** tới local stub endpoint, xác minh counter tăng **chỉ ở stub**.
6. Dùng **negative control** mà kiến trúc đã thiết kế để xác nhận external egress bị chặn, nhưng **không thực sự gửi request tới dịch vụ ngoài quyền**.
7. Kiểm response/request IDs, logs và nguồn metrics trước khi cho crawler chạy.

**Không "test egress block" bằng cách ping/curl một dịch vụ Internet ngẫu nhiên.** Thay vào đó, dùng packet/connection policy tests, service mesh counters hoặc **receiver giả lập thuộc sở hữu của đội** ở một địa chỉ sandbox để xác minh chặn mà không đụng third party.

### 26.1. Một preflight chỉ pass nếu có bằng chứng đa tầng

`{"egressEnabled": false}` trong config chưa bảo đảm không có egress. Pod khác có thể chạy ngoài policy, app dùng proxy chung, hoặc worker sử dụng service account chưa cô lập. Ghi bằng chứng của **network enforcement + denied traffic counter + stub receipt + dependency mapping**; nếu thiếu, kết quả là **UNKNOWN/BLOCKED**, không phải PASS.

## 27. Sentinel dữ liệu: biết ngay khi một request không còn read-only

**Sentinel** là một nhóm dấu hiệu an toàn cho bài thử: số đơn hàng tổng hợp theo trạng thái, event counter, mock-provider inbox và audit entries. Trước/sau mỗi giai đoạn scan, lưu snapshot:

| Sentinel | Baseline giả định | Sau một safe-read pilot | Điều kiện dừng |
|---|---:|---:|---|
| Orders `pending` | 20 | 20 | Bất kỳ thay đổi không được phép |
| Orders `cancelled` | 0 | 0 | Có record mới |
| `OrderCancelled` events | 0 | 0 | Có event mới không thuộc test plan |
| Mock email inbox | 0 | 0 | Có email/sms job không mong đợi |
| External outbound HTTP attempts | 0 | 0 | Có attempt tới host ngoài allowlist |
| Payment sandbox operations | 0 | 0 | Có charge/refund không trong plan |
| Invalid login/lockout counter | 0 | 0 | Tăng bất thường |

**Các số là fixtures minh họa, không phải thresholds chung.** Một hệ có worker nền thường xuyên cập nhật dữ liệu sẽ cần **dedicated tenant/namespace và correlation ID** để phân biệt thay đổi tự nhiên với tác động của scan. Không bắt mọi event counter tuyệt đối bằng 0 nếu app đang có workload hợp pháp, mà đặt invariant theo **scan identity và allowable deltas**.

### 27.1. Sentinel và positive control cùng quan trọng

Nếu chỉ check "0 mutation" nhưng scanner **không gửi bất kỳ request nào**, kết quả không chứng minh khả năng quét an toàn. Cần **positive control** rằng safe GET đã được nhận/quan sát ở đúng artifact, cùng **negative control** rằng thao tác nhạy cảm/egress bị từ chối hoặc không kích hoạt.

## 28. Giới hạn tài nguyên: concurrency, RPS và tổng số request

DAST có thể tạo nhiều requests qua crawler/active scanning. Các giới hạn cần độc lập:

- **Total request budget:** số request tối đa cho một run, bao gồm redirects, authentication và retries.
- **Request start rate:** bao nhiêu request được bắt đầu mỗi giây; chặn burst quá lớn.
- **In-flight concurrency:** số request cùng đang chờ response; chặn backlog.
- **Per-host, per-route, per-user limits:** cho endpoints nhạy cảm như login hay export.
- **Maximum wall-clock time:** không quét quá một cửa sổ giám sát.
- **Retry budget/idempotency rules:** không tự retry state-changing requests.
- **Crawler depth/URLs và scan policy:** giới hạn bề mặt khám phá.

**Không có giá trị số nào mặc định an toàn cho mọi staging.** Ví dụ giả định `1 in-flight, 1 request/second, tối đa 30 requests` có thể là mức khởi đầu cho pilot đơn giản, nhưng **chỉ được áp khi owner phê duyệt và telemetry đầy đủ**, không phải benchmark năng lực thực tế.

## 29. Stop conditions: những tình huống phải dừng ngay

| Điều kiện | Hành động | Vì sao |
|---|---|---|
| HTTP request đến origin/path ngoài scope | **STOP** và giữ evidence | Vi phạm ranh giới quyền |
| Phát sinh mutation ngoài kế hoạch | **STOP + cô lập tác động** | Bảo toàn dữ liệu |
| Outbound attempt tới provider không được phép | **STOP + kiểm network egress** | Ngăn lộ dữ liệu/chi phí |
| Event queue có bất thường | **STOP/PAUSE consumers theo runbook** | Tác động có thể tiếp diễn |
| Auth account bị lockout hoặc token churn | **STOP** | Bảo vệ tài khoản/test identity |
| `429/5xx` tăng, p95 xấu, DB pool cạn | **PAUSE/STOP** | Ngăn quá tải |
| Data snapshots không thể so do target redeploy | **BLOCKED** | Mất khả năng quy tác động |
| Scanner report lỗi/không xong | **BLOCKED** | Không có kết quả đáng tin |
| Không liên lạc được incident owner/monitor | **Không khởi chạy scan nguy cơ cao** | Không có khả năng ứng cứu |

Không chờ số lượng findings hoặc report hoàn tất mới xem sức khỏe ứng dụng. **Sự cố an toàn vận hành quan trọng hơn scan throughput**.

### 29.1. Dừng request mới và dừng background job là hai việc khác nhau

Ngắt ZAP/CI job chỉ ngăn **request mới từ scanner**. Những requests đã vào backend có thể **đặt jobs vào queue**; workers vẫn gửi external webhooks/email nhiều phút sau đó. Khi có unauthorized side effects, cần runbook tách:

1. Dừng nguồn requests/scan runner.
2. Nếu cần, ngừng **ingress** cho actor test hoặc chặn route liên quan.
3. Tạm dừng/quarantine **queue consumers** bằng thao tác được owner duyệt.
4. Xác minh network egress rules chặn destinations không được phép.
5. Giữ evidence của tác động đang chờ trước khi xóa/quay lại.

Không tự xóa toàn bộ queue hoặc tắt cluster production để xử lý một sự cố staging khi chưa xác định blast radius.

## 30. Sơ đồ ứng phó sự cố có chủ sở hữu

```mermaid
flowchart TD
    A["Telemetry: unexpected mutation hoặc forbidden egress"] --> B["STOP new scanner traffic"]
    B --> C["Notify AppSec + app owner + SRE"]
    C --> D{"Downstream effects còn chạy?"}
    D -- "Có" --> E["Quarantine approved queues/workers or outbound traffic"]
    D -- "Không" --> F["Preserve scan, HTTP, audit and egress evidence"]
    E --> F
    F --> G["Scope impact: data, accounts, provider operations"]
    G --> H{"Real customer/provider affected?"}
    H -- "Có hoặc chưa rõ" --> I["Incident response / contractual notifications policy"]
    H -- "Không, confirmed synthetic only" --> J["Controlled test-state recovery"]
    I --> J
    J --> K["Root cause fix + guardrails + repeat isolated verification"]
    K --> L["Owner sign-off before resuming DAST"]
```

**Một sự cố DAST gây mutation không tự là sự cố xâm nhập.** Nếu có dấu hiệu ảnh hưởng dữ liệu khách hàng thật, providers hoặc availability, có thể cần quy trình incident response tương ứng. Không tuyên "không có impact" chỉ vì ZAP không báo lỗ hổng.

## 31. Containment: ưu tiên ngăn tác động mới mà không phá bằng chứng

Khi phát hiện side effects bất thường, các hành động cần phân quyền rõ:

| Hành động | Chủ sở hữu thường gặp | Chứng cứ cần giữ |
|---|---|---|
| Stop ZAP job/browser crawler | Scan operator/AppSec | Scan run ID, config, thời gian dừng |
| Chặn route tại staging gateway | App team/SRE | Rule change và request correlation |
| Disable test service integration | Service owner | Config before/after, feature flag |
| Pause consumer/queue | Messaging/SRE owner | Queue offsets, pending jobs, event IDs |
| Block backend egress | Network/platform owner | Policy ID, counters, conn logs |
| Rotate exposed test secrets | Security/secret owner | Token scope, revoke events |
| Reset synthetic fixture | QA/data owner | Snapshot pre/post, affected IDs |
| Notify affected provider/customer nếu có | Incident/legal/comms owner | Verified impact, approved communication |

Không cố phục hồi bằng "chạy lại DAST để xem còn lỗi không" trước khi backend được cô lập. Một scan lặp có thể **tạo thêm** side effects; ưu tiên test hẹp với **no-network fixture** sau khi nguyên nhân đã được sửa.

## 32. Evidence chain: log nào chứng minh scanner đã gây tác động?

Một tập evidence hợp lệ cần kết nối ít nhất bốn lớp:

1. **Scanner:** run ID, job ID, ZAP version, scan mode, context, request policy, HTTP History và timestamps.
2. **Ingress:** URL/method, test actor, request/correlation ID, source IP/identity, response.
3. **Backend:** trace spans, handler execution, DB write audit, event producer ID, transaction result.
4. **Downstream:** queue event/consumer ID, mock-provider receipt, outbound egress deny/allow logs, external sandbox record nếu có.

**Không copy raw tokens/cookies/PII vào ticket.** Dùng redacted request/response, hash evidence và secure references; logs có thể chứa sensitive request bodies ngay cả ở staging.

### 32.1. Correlation và clock skew

Request ID trong ZAP không tự trùng với backend trace ID; gateway có thể phát ID mới. Cần mapping hoặc propagate một **test correlation header** do môi trường cho phép (không chứa secrets) để nối sự kiện. Dùng UTC timestamps có offset, ghi nhận chênh lệch đồng hồ và sự kiện async; **một event xảy ra sau scan stop** vẫn có thể thuộc request của scan.

## 33. Recovery: rollback dữ liệu không tự đảo external side effect

Giả sử `ord-104` đã bị hủy nhầm:

- **DB rollback/reset** có thể trả trạng thái từ cancelled về pending trong staging, nhưng cần kiểm các bản ghi/phụ thuộc.
- **Event đã publish** có thể nằm ở consumer logs, projection hoặc retry queue.
- **Email đã gửi** không thể "thu hồi" chỉ bằng DB rollback.
- **Payment sandbox refund** có thể có ledger/trạng thái riêng; không gửi lệnh refund ngược tùy tiện.
- **Webhook đã đến external receiver** có thể đã bị lưu; cần đánh giá data exposure.
- **Auth token đã bị rotate/khóa** phải reset phù hợp với user test, không cấp lại quyền tùy tiện.

### 33.1. Recovery checklist cho synthetic data

1. Chốt affected ID set, source scan run và thời gian.
2. Xác định nguồn sự thật (DB/event log/external adapter) và dependency graph.
3. Dừng thêm consumer/write traffic gây tiếp diễn nếu cần.
4. Lập script/transaction khôi phục **được data owner review**, không sửa tay không audit.
5. Kiểm trước–sau các sentinels và consistency constraints.
6. Đánh dấu **irreversible/unknown side effects** riêng, không tuyên rollback đã xử lý tất cả.
7. Chỉ chạy lại test khi môi trường đã an toàn và có owner sign-off.

Không tự chạy lệnh `DELETE FROM orders` hoặc purge queue rộng để "dọn test". Xử lý dữ liệu ngoài scope khi chưa biết nguồn là rủi ro bổ sung.

## 34. Sửa nguyên nhân gốc ở ứng dụng: không chỉ chặn URL trong ZAP

Đối với tình huống A, chặn `/cancel` khỏi crawler là **mitigation vận hành**, không thay việc sửa handler. Hướng sửa đúng thường gồm:

- Dùng method phù hợp cho **state-changing command**, không thực hiện mutation bằng GET.
- Kiểm **authentication và object/tenant authorization** trước khi đổi trạng thái.
- Kiểm business preconditions (chỉ hủy khi order còn cancellable).
- Với browser sử dụng cookie, thực hiện **CSRF protection** thích hợp.
- Đặt **idempotency** hoặc xử lý retry an toàn theo contract.
- Đảm bảo một transaction không phát sự kiện sai nếu update thất bại, cân nhắc outbox pattern khi phù hợp.
- Bắt buộc **audit identity/request ID, before–after state**.
- Thêm **negative regression tests** cho GET, unauthenticated actor và cross-tenant.

### 34.1. Ví dụ Java/Spring thiếu an toàn

```java
// ANTI-PATTERN minh họa — không sao chép vào production.
@GetMapping("/orders/{id}/cancel")
public ResponseEntity<Void> cancel(@PathVariable String id) {
    orderService.cancel(id); // có thể UPDATE DB và publish event
    return ResponseEntity.ok().build();
}
```

Một spider GET có thể gọi thẳng handler này. Ngoài lỗi HTTP method semantics, ví dụ chưa thể hiện authz/CSRF/business state constraints.

### 34.2. Hướng thiết kế sửa có nhiều lớp kiểm soát

```java
// PSEUDOCODE theo phong cách Spring; thiếu wiring/security configuration
// và không phải implementation production hoàn chỉnh.
@PostMapping("/orders/{id}/cancel")
public ResponseEntity<Void> cancel(
        @PathVariable String id,
        Authentication authentication,
        @RequestHeader("Idempotency-Key") String key) {
    // Service phải kiểm ownership/tenant, workflow state, atomic idempotency,
    // audit, transaction và event consistency; cookie auth cần CSRF protection.
    orderService.cancelOwnedOrderSafely(id, authentication.getName(), key);
    return ResponseEntity.accepted().build();
}
```

**Đổi annotation `@GetMapping` thành `@PostMapping` không tự ngăn scanner active gửi POST**, cũng không tự thực thi kiểm owner hay idempotency. Cần triển khai guards và test độc lập. Đặc biệt `Idempotency-Key` chỉ hiệu quả nếu server **lưu/kiểm khóa atomically và ràng buộc nó với actor/operation**.

## 35. Sửa nguyên nhân gốc ở integration: không để một flag UI bảo vệ egress

Với tình huống B, thay đổi đúng cần ở các đường đi:

1. **Dependency injection/config:** staging dùng mock/sandbox client thay real provider client.
2. **Credentials:** không mount production secrets vào staging, kể cả khi feature flag đang off.
3. **Network:** deny external egress ở app và worker, allowlist chỉ internal stubs.
4. **Queue routing:** topic/subscription riêng, không dùng shared production consumers.
5. **Address validation:** nếu user có thể cung cấp callback, parse+validate URL/destination và enforce egress.
6. **Rate/idempotency:** có hạn mức job/provider requests và retry budget.
7. **Monitoring:** outbound attempt counter, external destination labels và alert.
8. **Regression:** test guardrail bằng stub/deny policy trước khi cho DAST tiếp tục.

### 35.1. Vì sao "mock ở frontend" là chưa đủ?

Một browser mock có thể chặn thao tác UI nhưng **API backend vẫn nhận request từ ZAP hoặc curl** và phát event. Chỗ cần thay thế thường là **integration boundary backend/worker**, không chỉ ẩn nút trên frontend. UI confirmation không phải là cơ chế authorization của HTTP endpoint.

## 36. Kiểm callback URL và SSRF: thêm network policy, không chỉ regex

Nếu một endpoint nhận URL rồi server-side fetch/webhook tới URL ấy, có thể có rủi ro **SSRF**. Một policy an toàn nên:

- Chỉ chấp nhận **scheme cần thiết**, thường `https` cho external callbacks nếu nghiệp vụ cho phép.
- Parse bằng **URL parser chuẩn**, validate canonical hostname/port, không so chuỗi tiền tố.
- Giới hạn **destinations theo allowlist ownership rõ ràng**.
- Xử lý **redirect chains**, DNS resolution/rebinding và địa chỉ private/internal/multicast/metadata theo policy.
- Dùng **network egress proxy/firewall** để thực thi ở thời điểm kết nối, không chỉ trước khi parse.
- Không forward credential, session cookie hoặc internal headers tới external host.
- Có test canary trong **môi trường mô phỏng**, không phát request vào host ngoài quyền.

**Không có một regex URL đơn giản nào đủ đảm bảo mọi kịch bản SSRF.** Network-level enforcement và asset ownership/authorization là quan trọng. Nếu business cần webhook đa khách hàng, thiết kế một **egress service chuyên biệt** có chính sách kiểm từng đích và audit.

## 37. Semgrep và CodeQL: tìm tín hiệu code nhưng không xem là bằng chứng runtime

**SAST** giúp rà soát:

| Nghi vấn DAST | Hướng kiểm Semgrep | Hướng kiểm CodeQL/code review |
|---|---|---|
| GET handler gọi `cancel()` | Pattern review method annotation + business command | Data/control flow từ route tới mutation sink |
| Handler không có authz | Tìm missing guard/authorization annotations theo framework | Kiểm flow/ownership và context, query/model phù hợp |
| User input đi vào webhook URL | Pattern tìm HTTP client nhận URL từ request | Taint flow từ source tới server-side HTTP sink |
| Cấu hình mailer trỏ host thật | Pattern trên config/secrets references trong source | Tracing config và dependency path; cần runtime validation |
| Retry trên state-changing command | Heuristic đối chiếu retry wrapper và POST | Manual semantic review, transaction/idempotency analysis |
| Logging full request body/token | Rule patterns tìm raw logging | Dataflow tới logging sink và sensitive sources |

**Giới hạn:** Semgrep có thể báo false positive vì tên `cancel` không chắc là mutation; CodeQL cần extraction/database/query models phù hợp; cả hai **không chứng minh backend staging đang dùng đúng config/credentials**. Phải kết hợp scan results với **runtime tracing, deployment identity và negative controls**.

## 38. Semgrep rule review: phát hiện dấu hiệu "GET gọi mutation" trong code

Trong Java/Spring, một rule có thể giúp **gợi ý vị trí cần review**, ví dụ sau là **phác thảo Semgrep rule dùng cho lab, không phải ruleset đã chạy hoặc bảo đảm match mọi cú pháp**:

```yaml
rules:
  - id: review-get-handler-calls-cancel
    languages: [java]
    severity: WARNING
    message: >-
      Review GET handler calling cancel: verify no business mutation
      is triggered by read-only HTTP method.
    pattern: |
      @GetMapping(...)
      $RET $METHOD(...) {
        ...
        $SERVICE.cancel(...);
        ...
      }
```

**Không khẳng định rule này sẽ chạy đúng mọi version/AST Java**; cần kiểm syntax, engine version, fixtures, positive/negative tests. Rule có các giới hạn:

- Bỏ sót method gọi gián tiếp như `processOrder` rồi mới phát event.
- Có thể báo false positive khi `cancel` chỉ hủy phép tính không liên quan nghiệp vụ.
- Không kiểm đủ object-level authorization, CSRF, tenant và transaction semantics.
- Không chứng minh URL legacy đang reachable hoặc gateway đã deploy bản đó.

**Mục đích là tạo câu hỏi code review.** Để tăng confidence, xem đường đi thực tới write sink/event producer bằng CodeQL hoặc manual tracing, rồi đối chiếu DAST trên **synthetic sandbox**. Không thay root-cause remediation bằng suppression của một rule.

## 39. Regression tests: chứng minh GET không gây mutation

Một bộ kiểm thử bảo mật nên có cả **positive control** và **negative control**:

| Kịch bản | Request trong test harness | Oracle |
|---|---|---|
| Safe GET | `GET /orders/ord-104` | `200` và snapshot data **không đổi** |
| Old unsafe route | `GET /orders/ord-104/cancel` sau khi sửa | `404/405` hoặc denial theo contract, **không mutation** |
| Unauthenticated cancel | `POST /orders/ord-104/cancel` không session | `401`, không thay data |
| Wrong-tenant cancel | Actor Carol thao tác đơn Alice | `403`, không thay data/event |
| Authorized cancel | Actor Alice trên synthetic order, explicit test plan | Đổi trạng thái một lần, đúng event và audit |
| Duplicate idempotency key | Lặp request thuộc contract đã định | Không tạo tác động trùng ngoài policy |
| External mail adapter | Fake notification job trong sandbox | **Chỉ internal stub** nhận event, 0 external egress |
| Denied outbound | Negative control tại owned test destination | Network policy block; có deny telemetry |

Không chạy các requests mutate trong production để "xem có lỗi không". Với **hệ staging có fixture được reset**, dùng test harness có chủ sở hữu, test transaction/DB riêng, và kiểm **before/after state**. Các response status trong bảng là kỳ vọng theo một API contract giả định; thực tế cần thống nhất với team trước.

### 39.1. Tránh false negatives do không quan sát side effects

Một assertion `response.status == 405` không đủ nếu handler đã **write rồi mới ném exception**. Test nên kiểm thêm DB state, emitted events, notification stub counters và audit logs. Ngược lại, nếu yêu cầu positive mutation để xác minh chức năng, đánh dấu nó là **expected test delta** chứ không nhầm với scanner gây tác động ngoài ý muốn.

## 40. Triage: lỗi ứng dụng hay hành vi tool ngoài phạm vi?

Khi có sự cố, phân biệt ít nhất bốn nguyên nhân:

| Phân loại | Ví dụ | Owner điều tra |
|---|---|---|
| **Ứng dụng vi phạm safe-method semantics** | GET gây hủy đơn | Backend team + AppSec |
| **DAST gửi request ngoài kế hoạch** | Spider vào route exclude hoặc active scan nhầm job | Scan operator/platform |
| **Môi trường tích hợp sai** | Staging mailer dùng API key thật | SRE/service owner/secrets team |
| **Backend egress policy không đầy đủ** | Worker gọi external provider dù app chạy staging | Network/platform owner |
| **Data contamination** | Một runner dùng session của tenant khác | Test automation owner |
| **Quan sát sai** | Report ghi "0 mutation" khi không thu audit telemetry | AppSec/observability |

Một sự kiện có thể có **nhiều nguyên nhân đồng thời**. Không gắn nhãn **false positive** cho SAST finding về GET mutation chỉ vì scanner active đã được loại route; root cause còn. Tương tự, không mặc định ZAP "tự khai thác" nếu browser người dùng đã gửi POST ngoài scope qua proxy.

## 41. ZAP và Burp: đối chiếu khi cần phân tích traffic

**ZAP** và **Burp Suite** đều có proxy/History để xem request thực; các tính năng spider/scan/tự động khác nhau theo edition, add-ons và version.

| Cần điều tra | ZAP | Burp |
|---|---|---|
| Request có đi qua proxy không? | HTTP History / Sites | Proxy HTTP History |
| Ai gửi request? | Xem timestamp, source client/job, context | Xem Proxy/Repeater/Scanner provenance nếu có |
| Request bị redirect ra ngoài? | History + scope, response `Location` | History + redirect sequence |
| Có active payload không? | Active Scan jobs/rule settings | Scanner/manual tool theo edition |
| Body/header có chứa secret? | Redact report/export | Redact project/export |
| Có backend gọi external provider? | **Không thể suy chỉ từ proxy** | **Không thể suy chỉ từ proxy** |

**HTTP proxy không quan sát tự động mọi kết nối do backend worker phát ra**. Đừng lấy việc ZAP/Burp History không có external host làm bằng chứng egress an toàn; server egress telemetry mới là nguồn cần thiết.

## 42. DAST scan manifest: ghi rõ những việc tool *được phép* làm

Ví dụ bản ghi policy nội bộ, **không phải file cấu hình mà ZAP/Burp tự đọc và thực thi**:

```yaml
engagement: harborcart-rc42-scoped-dast
owner: harborcart-appsec
target:
  origin: "https://staging.example.test"
  environment: "isolated-staging"
  image_digest: "sha256:<SYNTHETIC_DIGEST>"
  config_revision: "<CONFIG_REVISION>"
  synthetic_tenant: "tenant-blue-test"
authorization:
  actor: "alice-test"
  approved_methods: ["GET"]
  approved_paths: ["/health", "/catalog", "/orders/synthetic-*"]
scanner:
  tool: "OWASP_ZAP"
  mode: "proxy-plus-bounded-crawl-and-passive"
  active_scan: false
  ajax_spider: false
  follow_external_redirects: false
  global_request_budget: 30
  max_in_flight: 1
  request_start_rate_per_second: 1
exclude:
  - "/orders/*/cancel"
  - "/api/payments/*"
  - "/api/invoices/send"
  - "/reset-password"
  - "/admin/*"
network:
  scanner_egress: "allow-approved-staging-only"
  backend_egress: "deny-by-default"
  external_provider_credentials: "not-mounted"
  worker_topics: "staging-only"
  notification_adapter: "internal-stub"
guardrails:
  abort_on_unexpected_db_mutation: true
  abort_on_unexpected_queue_event: true
  abort_on_forbidden_egress_attempt: true
  abort_on_scope_violation: true
  require_preflight_telemetry: true
reports:
  preserve_redacted_http_evidence: true
  require_artifact_identity: true
  require_no_unapproved_side_effects: true
```

Các số như `30 requests`, `1 in-flight` và `1 RPS` **chỉ để minh họa cách ghi budget**, không phải tải cho phép đã được kiểm. Để thành kiểm soát thực, CI cần dịch policy thành **network rules, scheduler/HTTP guards, ZAP configuration và monitoring**. Không đưa file mô tả vào repository rồi cho rằng mọi hoạt động đã bị chặn.

## 43. Cấu hình fail closed: thiếu telemetry thì không chạy active DAST

Ví dụ policy quyết định:

| Điều kiện | Nếu PASS | Nếu FAIL hoặc UNKNOWN |
|---|---|---|
| App owner xác nhận scope/side effects | Cho phép preflight | BLOCKED_AUTHORIZATION |
| Image/config target pinned | Có thể so before/after | BLOCKED_TARGET_IDENTITY |
| Synthetic tenant + fixtures ready | Có test oracle | BLOCKED_DATA |
| Provider credentials test-only | Không có risk thật từ secrets | BLOCKED_SECRETS |
| Backend network egress policy enforced | Có network containment | BLOCKED_EGRESS |
| Queue/mail/payment adapters isolated | Có thể kiểm downstream | BLOCKED_DEPENDENCIES |
| Scan exclusions/budget validated | Có request plan | BLOCKED_SCAN_POLICY |
| Audit/egress/sentinel telemetry ready | Có stop conditions | BLOCKED_OBSERVABILITY |
| Incident owner on call/available | Có khả năng ứng cứu | BLOCKED_OPERATIONAL |

**Không tự coi một giá trị `false/null` là PASS** chỉ vì scanner CLI không báo lỗi. Một pipeline **passive-only observation** có thể được lên lịch khác theo rủi ro, nhưng nếu ngay cả crawler có thể gây mutation, phải kiểm safe-read route trước. Đặc biệt trên môi trường nhạy cảm, **không có khả năng quan sát tác động** là lý do để dừng hoặc thu hẹp phạm vi.

## 44. CI/CD: phân biệt scan health, finding risk và side-effect safety

Một quality gate an toàn có ba trục độc lập:

1. **Scan validity:** đúng artifact, đúng scope, scan stage hoàn thành, không bị timeout/bypass, report đúng format.
2. **Security finding policy:** có vulnerability confirmed/risk threshold nào cần block, hay alert đang cần triage.
3. **Operational safety:** có unauthorized DB mutation, event emission, external call, account lockout hoặc health degradation không?

| Scan | Findings | Side-effect safety | Kết quả |
|---|---|---|---|
| Complete | Không có blocking finding | Không có unexpected impact | PASS *scoped stage* |
| Complete | Có confirmed blocking finding | Không có unexpected impact | FAIL_SECURITY |
| Complete | Không có alert | **Có mutation ngoài plan** | **STOP/FAIL_OPERATIONAL_SAFETY** |
| Incomplete | Bất kỳ | Unknown | BLOCKED_SCAN_INCOMPLETE |
| Auth context mất hiệu lực | Ít/không alert | Không đo đầy đủ | BLOCKED_AUTH |
| Egress telemetry thiếu | Không có alert | Không biết có external call không | BLOCKED_OBSERVABILITY |
| Scope violation | Bất kỳ | Bất kỳ | STOP + incident triage |

**PASS chỉ chứng minh những kiểm tra đã được thực hiện đúng phạm vi**, không phải "ứng dụng không có lỗ hổng". Nếu operational safety FAIL, dừng pipeline, làm rõ hậu quả và phục hồi trước khi chạy lại, ngay cả khi findings count bằng 0.

## 45. Sơ đồ quality gate kiểm tra cả hiệu quả và tác động

```mermaid
flowchart TD
    A["PR SHA + pinned release artifact"] --> B["Semgrep / CodeQL SAST"]
    A --> C["Deploy isolated staging"]
    C --> D["Verify owner scope + network/queue isolation"]
    D --> E{"Preflight conditions PASS?"}
    E -- "Không" --> X["BLOCKED - no DAST traffic"]
    E -- "Có" --> F["Snapshot data + set sentinel counters"]
    F --> G["Run bounded ZAP proxy/crawler on safe routes"]
    G --> H["Watch DB/queue/provider/egress + scanner status"]
    H --> I{"Unapproved side effect or scope breach?"}
    I -- "Có" --> STOP["STOP + containment + incident evidence"]
    I -- "Không" --> J{"Scan coverage and reports complete?"}
    J -- "Không" --> X
    J -- "Có" --> K["Triage security findings"]
    B --> L["Validate source coverage + report"]
    L --> M["Final release policy"]
    K --> M
    M --> N{"Confirmed blocking issue?"}
    N -- "Có" --> FAIL["FAIL security gate"]
    N -- "Không" --> PASS["PASS scoped checks + audit evidence"]
```

**Sơ đồ là mô hình logic, không phải pipeline đã chạy.** Các quyết định có thể cần manual approval cho risk cao. Dù ZAP không phát cảnh báo, **sự cố side effect** vẫn là lý do dừng chứ không tiếp tục deploy.

## 46. Pseudocode fail-closed policy evaluator

```python
# PSEUDOCODE an toàn: không gửi request, không tương tác scanner.
# Dữ liệu đầu vào phải được xác minh bởi các nguồn có quyền.
def evaluate_scan(preflight, scanner, telemetry, findings):
    if not preflight["approved_scope"]:
        return "BLOCKED_AUTHORIZATION"
    if not preflight["artifact_pinned"]:
        return "BLOCKED_TARGET_IDENTITY"
    if not preflight["synthetic_isolation_confirmed"]:
        return "BLOCKED_ENVIRONMENT"
    if not preflight["network_egress_enforced"]:
        return "BLOCKED_EGRESS"
    if not telemetry["complete_and_trustworthy"]:
        return "BLOCKED_OBSERVABILITY"
    if telemetry["scope_violations"] > 0:
        return "STOP_SCOPE_VIOLATION"
    if telemetry["unapproved_mutations"] > 0:
        return "STOP_UNAPPROVED_MUTATION"
    if telemetry["forbidden_egress_attempts"] > 0:
        return "STOP_FORBIDDEN_EGRESS"
    if not scanner["completed"] or not scanner["required_coverage"]:
        return "BLOCKED_SCAN_INCOMPLETE"
    if findings["confirmed_blocking_issue"]:
        return "FAIL_SECURITY"
    if findings["needs_review_before_release"]:
        return "NEEDS_REVIEW"
    return "PASS_SCOPED_CHECKS"
```

**Không chạy trực tiếp** vì đây là hàm minh họa contract; metrics phải được lấy từ **trusted network, application audit và scanner events**, không từ file JSON do pull request tự sửa. Trong production CI, evaluator cũng cần kiểm missing keys/types/provenance, tránh coi `None` hay field thiếu như 0. Lý tưởng là **đầu vào không đầy đủ → BLOCKED**.

## 47. Diễn tập tabletop: tìm side effects mà không gửi HTTP tới dịch vụ thật

Bài diễn tập an toàn nhất cho tình huống này **không cần chủ động tạo sự cố**. Người học được cung cấp một bộ events **giả lập** mô tả trước/sau một lần scan trên HarborCart:

| Record giả định | Trước scan | Sau scan | Diễn giải |
|---|---|---|---|
| Synthetic order `ord-104` | `pending` | `cancelled` | Unexpected mutation |
| Queue event `OrderCancelled` | 0 | 1 | Có downstream event |
| Internal mail-sink receipts | 0 | 0 | Không chứng minh không có external send |
| Backend egress deny counter | 0 | 1 | Có attempt ngoài allowlist bị chặn |
| External provider accepted requests | Unknown | Unknown | Cần nguồn provider/network riêng, không tự kết luận 0 |
| ZAP History | 0 | Có GET `/orders/ord-104/cancel` | Có candidate source event |
| ZAP Alerts | 0 | 0 | Không phản ánh operational impact |

### 47.1. Nhiệm vụ

1. Xác định **ít nhất hai dấu hiệu** yêu cầu dừng quét.
2. Có thể khẳng định request `GET` trong ZAP đã gây mutation không, hay cần đối chiếu thêm trace?
3. Tại sao **mail-sink counter = 0** chưa đủ khẳng định không có email đi ra bên ngoài?
4. Điểm nào cần hỏi **backend owner**, điểm nào cần hỏi **network/SRE**?
5. Kết quả CI là PASS, FAIL_SECURITY, STOP_OPERATIONAL_SAFETY hay BLOCKED_OBSERVABILITY?
6. Các hành động nào phải hoàn tất trước khi được phép chạy scan lại?

### 47.2. Hướng trả lời có trách nhiệm

**Unexpected order status** và **forbidden egress attempt** đều đủ kích hoạt **STOP/triage** theo policy ví dụ. Để quy mutation cho request cụ thể, nối **scan timestamp/request ID → ingress → handler → database transaction/event ID**. Mail sink rỗng chỉ nói stub không nhận record; worker khác có thể dùng external adapter. Kết quả ban đầu là **STOP_OPERATIONAL_SAFETY**, có thể bổ sung **BLOCKED_OBSERVABILITY** cho phần provider unknown; không báo PASS. Phải ngăn tác động tiếp diễn, điều tra/khôi phục và xác minh network isolation trước retest.

## 48. Event fixtures cho một cuộc điều tra không cần truy cập target

Ví dụ JSON sau là **log tổng hợp đã redact** để người học thực hành nối nguồn; không phải dữ liệu lấy từ ZAP, ứng dụng hay provider thật:

```json
{
  "experiment": "HARBORCART-DAST-DRILL-42",
  "sourceSha": "<FULL_SHA>",
  "targetArtifact": "sha256:<SYNTHETIC_DIGEST>",
  "scanRunId": "ZAP-RC42-001",
  "events": [
    {
      "at": "2026-11-12T09:13:02Z",
      "source": "zap-history",
      "type": "http_request",
      "requestId": "req-test-104",
      "method": "GET",
      "path": "/orders/ord-104/cancel",
      "actor": "alice-test"
    },
    {
      "at": "2026-11-12T09:13:02Z",
      "source": "orders-audit",
      "type": "order_state_changed",
      "requestId": "req-test-104",
      "orderId": "ord-104",
      "from": "pending",
      "to": "cancelled"
    },
    {
      "at": "2026-11-12T09:13:03Z",
      "source": "staging-event-bus",
      "type": "event_published",
      "requestId": "req-test-104",
      "eventName": "OrderCancelled"
    },
    {
      "at": "2026-11-12T09:13:04Z",
      "source": "egress-gateway",
      "type": "outbound_denied",
      "destinationClass": "outside_allowlist",
      "originWorkload": "mailer-worker-staging"
    }
  ]
}
```

### 48.1. Event store không nên chứa raw secrets

`requestId` là synthetic correlation ID, **không phải cookie, bearer token, private key hay data khách hàng**. Ở hệ thật cần quyền truy cập, retention và tamper-evident audit. Nếu log cho thấy `originWorkload=mailer-worker-staging`, điều đó là một clue về nguồn outbound attempt, nhưng **không tự chứng minh external provider đã nhận request**: gateway có thể đã chặn kết nối.

## 49. Phân tích fixture tĩnh bằng pseudocode không phát request

Đoạn Python dưới đây **chỉ đọc một object dữ liệu nội bộ đã xác minh**, không mở network, không chạy scanner hay đụng database. Nó minh họa cách một CI policy có thể gắn trạng thái stop:

```python
# Ví dụ thuật toán; expected input là fixture/event API trusted.
def check_dast_operational_safety(run):
    required = {"scanRunId", "targetArtifact", "events"}
    if not required.issubset(run):
        return "BLOCKED_MISSING_EVENT_DATA"
    if not run["targetArtifact"]:
        return "BLOCKED_UNPINNED_TARGET"

    forbidden_types = {
        "outbound_denied",          # attempt ngoài allowlist
        "unexpected_data_mutation", # sentinel đã xác nhận
        "scope_violation",
    }
    for event in run["events"]:
        if event.get("type") in forbidden_types:
            return "STOP_OPERATIONAL_SAFETY"
        if event.get("type") == "order_state_changed":
            # Một thay đổi state chỉ được phép nếu nằm trong explicit test plan.
            if not event.get("approved_synthetic_mutation", False):
                return "STOP_UNAPPROVED_MUTATION"
    return "NEEDS_FULL_TELEMETRY_VERIFICATION"
```

**Không copy vào pipeline mà không thêm validation của event schemas, timestamps, actor/asset identity, signed source events, ingestion completeness và race conditions**. Trong fixture ở mục 48, `order_state_changed` không có approval và `outbound_denied` xuất hiện, nên không được PASS. Hàm còn trả `NEEDS_FULL_TELEMETRY_VERIFICATION` khi không thấy lỗi, vì **không có event bất thường chưa đủ chứng minh sensor đã quan sát đầy đủ**.

## 50. Phân biệt bốn kết luận khi xảy ra sự kiện

| Kết luận | Tiêu chí | Ví dụ |
|---|---|---|
| **FAIL_SECURITY** | Đã xác nhận vulnerability theo threat model/policy | Cross-tenant mutation không có authorization |
| **STOP_OPERATIONAL_SAFETY** | Scan hoặc backend tạo ảnh hưởng không được phép | Hủy đơn synthetic ngoài plan, outbound attempt |
| **BLOCKED_OBSERVABILITY** | Không thể đo an toàn/tác động hoặc thiếu evidence | Không có DB/egress audit đáng tin |
| **NEEDS_REVIEW** | Có tín hiệu nhưng chưa rõ root cause/impact | ZAP alert về header trong sandbox context |
| **PASS_SCOPED_DAST** | Scan đủ và không có issue chặn theo policy, không có unexpected impacts | Safe-route checks, complete telemetry |

Hai trạng thái **FAIL_SECURITY** và **STOP_OPERATIONAL_SAFETY** có thể cùng đúng cho một case. Ví dụ GET unauthenticated vô tình làm đổi dữ liệu của tenant khác vừa là **authorization vulnerability** vừa là **sự cố vận hành**. Nên lưu **hai chiều outcome** thay vì chọn nhãn nào "đẹp" hơn.

### 50.1. Cẩn thận với false positive của hệ đo side effects

Một record thay đổi DB có thể đến từ background job được phép, không phải scanner. **Không tự quy trách nhiệm** nếu chỉ có timestamp gần nhau: phải kiểm actor, request ID, trace spans và baseline workload. Tuy nhiên khi chưa rõ nguyên nhân, **dừng tăng tải/scan là lựa chọn an toàn**, đồng thời ghi kết luận ban đầu là **suspected impact**, không tuyên đã xác minh root cause.

## 51. Mẫu báo cáo sự cố DAST/operational safety

```yaml
# MẪU ĐIỀN, không phải issue thật hoặc native ZAP report.
incident_id: "DAST-OPS-2026-EXAMPLE"
status: "INVESTIGATING"
detected_at: "2026-11-12T09:15:00Z"
environment: "isolated-staging"
scan:
  run_id: "ZAP-RC42-001"
  tool_version: "<PINNED_VERSION>"
  mode: "bounded-crawler-plus-passive"
  target_origin: "https://staging.example.test"
  artifact_digest: "sha256:<SYNTHETIC_DIGEST>"
  actor: "alice-test"
suspected_entry_request:
  method: "GET"
  path: "/orders/ord-104/cancel"
  redacted_history_ref: "private-evidence/req-test-104"
impact:
  synthetic_orders_changed: 1
  unexpected_events: 1
  outbound_denied_attempts: 1
  external_provider_delivery: "UNKNOWN_PENDING_VERIFICATION"
containment:
  scanner_stopped: "2026-11-12T09:16:00Z"
  queue_worker_reviewed: true
  backend_egress_policy_checked: true
recovery:
  data_state_reconciled: "PENDING"
  irreversible_effects_checked: "PENDING"
root_cause:
  application_safe_method_violation: "SUSPECTED"
  scanner_exclusion_gap: "SUSPECTED"
  staging_dependency_isolation: "UNDER_REVIEW"
owners:
  incident: "appsec-oncall"
  service: "orders-service-owner"
  platform: "staging-sre"
resumption:
  approved: false
  criteria: "root-cause fix + isolation proof + canary + owner sign-off"
```

Không gán `external_provider_delivery: false` chỉ vì scanner không thấy ngoại mạng. Nếu egress gateway có bằng chứng **đã deny** attempt và không có đường thay thế, có thể phân loại **đường đó bị chặn**; nhưng vẫn phải kiểm những integrations khác liên quan sự cố.

### 51.1. Giao tiếp khi incident chưa đủ bằng chứng

Thông báo ban đầu nên phân biệt **đã xác nhận** và **đang điều tra**:

> Trong lượt DAST trên staging đã có thay đổi trạng thái một đơn tổng hợp ngoài kế hoạch và một egress attempt bị policy chặn. Scan đã dừng, các downstream consumers/credentials đang được rà soát. Chưa có bằng chứng đủ để kết luận dịch vụ bên ngoài đã nhận dữ liệu. Chúng tôi sẽ chỉ khởi chạy lại sau khi kiểm soát nguyên nhân và có phê duyệt.

Đừng gửi raw bearer token, full request body có dữ liệu khách hàng hoặc thông tin nhạy cảm của provider qua kênh thông báo rộng.

## 52. Postmortem không đổ lỗi: hành động phòng ngừa phải kiểm được

| Vấn đề đã phát hiện | Hành động cụ thể | Bằng chứng hoàn tất |
|---|---|---|
| GET dẫn đến mutation | Refactor command endpoint và method-specific tests | GET negative regression + DB/event unchanged |
| Crawler vào route nguy hiểm | Route inventory + verified exclusions | Planned/actual URLs audited |
| Auth quá quyền | Tạo scan identity least privilege | Access matrix và token scope |
| Shared event bus | Dedicated staging topics/consumers | No cross-env event path |
| Real mail/payment keys | Test secret store + policy chặn mount | Config/secret audit evidence |
| External webhook egress | Egress deny, stub receiver, URL validation | Deny counters và allowed stub receipts |
| Không có stop conditions | Sentinel monitoring + kill switch rehearsal | Synthetic alert test và stop time |
| Logs thiếu request identity | End-to-end correlation header/traces | Query một request tới một event |
| Báo cáo ghi "0 issues" dù có mutation | Thêm operational safety gate | CI policy test with fixture FAIL |
| Không biết cách khôi phục | Data snapshots + recovery drill | Owner-reviewed restore result |

**Không dùng postmortem làm lý do tắt DAST vĩnh viễn.** Mục tiêu là giữ giá trị của DAST nhưng **giảm blast radius và phát hiện tác động sớm**, sau đó thử lại ở môi trường kiểm soát.

## 53. Bài tập đánh giá A: một crawler "đọc trang" nhưng tạo order events

**Tình huống tổng hợp:** Trong buổi kiểm tra `rc-42`, scan operator cấu hình ZAP spider với tài khoản `alice-test`. Sau 15 requests GET, sentinel báo có 2 đơn tổng hợp đổi trạng thái, event bus thêm 2 `OrderCancelled` events; HTTP History có hai GET vào `/orders/{id}/cancel`. Bộ quét chưa sinh ZAP alert.

**Yêu cầu:**

1. Hành động đầu tiên là tăng rule sensitivity, dừng scan, hay chạy thêm request để tái hiện?
2. Hai GET requests và hai DB changes cùng thời điểm có đủ xác nhận nguyên nhân chưa? Cần những evidence nào?
3. Vì sao báo cáo `0 alerts` **không** chứng minh run thành công?
4. Những giới hạn nào ở scanner có thể phòng ngừa? Những thay đổi nào cần ở ứng dụng?
5. Có thể chỉ xóa hai rows trong staging DB là coi sự cố chấm dứt không?
6. Trạng thái CI và tiêu chí để được phép resume nên là gì?

### 53.1. Hướng giải

- **STOP** quét, giữ run ID và bằng chứng, thông báo owner. Không lặp request mutating khi chưa cô lập.
- Xác minh correlation **request ID, actor, handler trace, DB transaction, queue events và artifact digest**; timestamp gần nhau chỉ là tín hiệu.
- `0 alerts` mô tả kết quả một bộ security rules trên traffic, **không đo operational side effects**.
- Scanner cần exclusions/allowlist + bounded crawler và network policies; ứng dụng cần **loại GET mutation**, authz/CSRF/business invariants, audit/event consistency.
- Cần kiểm **queue consumers, notifications và external calls** vì rollback DB không thu hồi những tác động đã gửi.
- Trạng thái **STOP_OPERATIONAL_SAFETY** và incident triage; chỉ resume sau root-cause remediation, isolated canary và sign-off.

## 54. Bài tập đánh giá B: request tới host ngoài quyền xuất phát từ đâu?

Một log mô phỏng cho thấy:

| Evidence | Giả định |
|---|---|
| ZAP History | `GET /orders` tại `staging.example.test` |
| HTTP response | `302 Location: https://login.partner.example/authorize` |
| ZAP History sau đó | Không thấy thêm host mới |
| Backend egress log | Worker `mailer-staging` có HTTPS attempt tới `notify.provider.example` |
| Egress gateway | Attempt bị chặn |
| Mail-sink inbox | Không có message |

**Câu hỏi:**

1. Có thể kết luận ZAP đã gọi `login.partner.example` không?
2. Có thể kết luận external email/SMS đã được gửi không?
3. Có thể kết luận ứng dụng chưa từng thử outbound vì ZAP History không có host provider không?
4. Nếu policy network chặn, có nên xóa finding về mailer staging trỏ provider thật?
5. Kế hoạch retest phải kiểm những lớp nào?

### 54.1. Hướng giải

- `Location` cho thấy **server yêu cầu redirect**; để biết client/scanner có thực sự follow cần HTTP history/client redirect settings và **scanner runner egress logs**. Không tự khẳng định follow.
- Egress log cho thấy **attempt** từ backend worker, gateway deny chứng minh **đường bị chặn** trong phạm vi evidence. Không gọi đó là provider đã nhận email.
- ZAP History không tự phản ánh **backend-side HTTP**, nên không thể phủ định outbound attempt.
- Network policy là **compensating control**. Cấu hình mailer thật trong staging vẫn là root-cause/config risk cần sửa; không dismiss vô điều kiện.
- Retest: scan scope/client redirects, backend egress deny/allow, stub receipt, queue routing, test credentials, data snapshots và CI stop conditions.

## 55. Gherkin: tiêu chí nghiệm thu cho DAST vận hành an toàn

```gherkin
Feature: DAST không được tạo mutation hoặc egress ngoài kế hoạch

  Scenario: Safe GET không được đổi trạng thái nghiệp vụ
    Given có synthetic order ord-104 ở trạng thái pending
    And testing tenant và artifact digest đã được xác minh
    When scanner gọi GET /orders/ord-104 trong phạm vi cho phép
    Then response đúng contract public/authenticated đã duyệt
    And trạng thái ord-104 không thay đổi
    And không có OrderCancelled event do request đó

  Scenario: Legacy mutating GET phải bị loại hoặc sửa
    Given legacy route GET /orders/ord-104/cancel từng gây mutation
    When service đã triển khai remediation đúng image digest
    Then GET route phải không còn thực hiện hủy order
    And negative test xác minh database và event bus không đổi

  Scenario: Post cancel chỉ được phép với actor phù hợp
    Given một endpoint cancel đã chuyển sang POST
    And Alice sở hữu synthetic order ord-104
    And Carol là actor của tenant khác
    When Carol gửi một test request trong isolated fixture
    Then request bị từ chối theo authorization policy
    And không có order mutation hoặc cancellation event

  Scenario: Scanner không thể tự theo external origin ngoài scope
    Given scan allowlist chỉ cho phép authorized staging origin
    And staging response chứa một external redirect
    When scanner xử lý response theo cấu hình test
    Then không có request nào của scanner tới origin ngoài allowlist
    And hệ thống ghi nhận redirect như một out-of-scope link nếu phù hợp

  Scenario: Backend mailer không gửi provider thật
    Given staging mailer sử dụng stub adapter với dữ liệu tổng hợp
    And egress policy chặn external provider origins
    When một notification test được phát theo workflow đã duyệt
    Then chỉ internal stub nhận synthetic message
    And không có external provider connection được chấp nhận

  Scenario: Network deny có evidence
    Given egress policy đã được áp cho staging workers
    And có owned test destination dùng làm negative control
    When policy test kiểm một forbidden outbound connection ở sandbox
    Then egress policy từ chối kết nối
    And deny counter/correlation evidence được lưu

  Scenario: Không coi thiếu egress telemetry là PASS
    Given scanning scope và HTTP History đã hoàn thành
    And server-side egress logs không khả dụng
    When CI tính operational safety gate
    Then gate phải BLOCKED_OBSERVABILITY theo policy
    And không suy no external calls chỉ từ ZAP History

  Scenario: Mutating GET kích hoạt dừng scan
    Given run có data sentinel baseline của synthetic orders
    When data audit phát hiện unexpected order state change
    Then scanner job phải dừng phát request mới
    And downstream queue/worker được kiểm theo runbook có quyền
    And release gate không PASS dù ZAP không có alerts

  Scenario: Retry không được nhân tác động command
    Given synthetic cancel command có idempotency contract rõ
    When test harness gửi lại cùng request theo test plan có quyền
    Then application không phát thêm business effect ngoài contract
    And operation được audit với actor và idempotency key

  Scenario: Sai artifact làm evidence không đủ điều kiện
    Given ZAP run được khởi tạo cho release candidate rc-42
    And target staging bị redeploy sang artifact khác giữa run
    When hệ thống kiểm scan provenance và snapshots
    Then scan bị đánh dấu BLOCKED_TARGET_IDENTITY
    And không dùng kết quả này để chứng minh rc-42 an toàn

  Scenario: Report hoàn chỉnh nhưng có operational side effect
    Given ZAP reports được xuất hợp lệ và passive queue đã hoàn tất
    And có một unexpected event trong queue liên kết scan
    When final quality evaluator tổng hợp outcomes
    Then operational gate trả STOP_OPERATIONAL_SAFETY
    And findings count bằng zero không thể override trạng thái đó

  Scenario: Chỉ resume sau phê duyệt
    Given sự cố DAST đã được containment và điều tra
    And root cause fix đã có tests/negative controls
    When nhóm yêu cầu chạy lại scanner trên isolated staging
    Then app owner và AppSec xác nhận phạm vi, network isolation và monitoring
    And chỉ bounded canary được chạy trước full approved scan
```

**Các scenarios là tài liệu acceptance criteria, không phải automated tests đã chạy.** Để dùng trong CI cần step definitions, controlled test fixtures, correlation/tracing, network-policy test harness và policy evaluator có quyền. Không thực hiện negative test bằng cách gọi host bên thứ ba không liên quan; dùng **owned sandbox destination** và deny telemetry.

## 56. Checklist trước, trong và sau một lượt DAST có nguy cơ tác động

### 56.1. Trước khi chạy

- [ ] App owner xác nhận chính xác origin, paths, methods, actors, tenant và thời gian scan.
- [ ] Source SHA, image digest, config revision, môi trường target đã được gắn với scan.
- [ ] Phân biệt rõ passive observation, spider, AJAX spider, Active Scan và API tests.
- [ ] Không giả định ZAP Baseline không phát HTTP requests.
- [ ] Inventory đã chỉ ra mọi route có data mutation, callback, payment, email/SMS, reset/login.
- [ ] Route exclusions/context matching đã được kiểm bằng test scope an toàn.
- [ ] Các workflows mutating ngoài kế hoạch đã được exclude hoặc chuyển sang sandbox fixtures.
- [ ] Không có production PII/credentials/shared queues/DB trong môi trường quét.
- [ ] Payment, mailer, webhook adapters đã trỏ đúng internal stub/sandbox được phép.
- [ ] App và worker egress áp deny-by-default, scanner runner bị giới hạn network đích.
- [ ] Đã kiểm DNS/redirect/proxy routes, không chỉ string hostname.
- [ ] Không có service account/secret production mount vào staging.
- [ ] Có synthetic actor đúng quyền; không dùng admin account trừ khi test plan yêu cầu.
- [ ] Có global request rate, in-flight cap, total requests, max runtime và retry budget.
- [ ] Có request/trace IDs và audit events để nối source đến downstream effects.
- [ ] Baseline DB/queue/sink/external-deny counters đã được lưu.
- [ ] Các telemetry cần cho stop conditions đang hoạt động và có owner trực.
- [ ] Đã có kill switch, containment runbook và recovery procedure được phê duyệt.
- [ ] Một canary read-only đã chứng minh request thực sự đi tới đúng artifact.

### 56.2. Trong khi quét

- [ ] ZAP HTTP History có đúng requests trong scope, method và actor.
- [ ] Không có redirect/client traffic tới host ngoài quyền.
- [ ] Không có side-effect operation phát sinh ngoài explicit test plan.
- [ ] Data sentinel, event bus, mailer/payments stub và egress logs được theo dõi.
- [ ] Backend call không được xác nhận là an toàn chỉ vì proxy không thấy.
- [ ] Request counters bao gồm redirects, login, retries và các scan jobs song song.
- [ ] `429/5xx`, timeout, p95/DB pressure và account lockout không bị bỏ qua.
- [ ] Không tăng scan concurrency để "đạt mục tiêu findings" khi target đang chậm.
- [ ] Nếu thấy mutation/egress unexpected, lập tức STOP và báo owner.
- [ ] Nếu scan report/telemetry thiếu, kết quả là BLOCKED, không phải PASS.
- [ ] Không ghi raw cookies, API keys hoặc PII vào evidence chia sẻ.
- [ ] Không tự gửi request tới provider/IdP ngoài scope để kiểm tra giả thuyết.

### 56.3. Sau khi quét

- [ ] Passive queue/scan task hoàn tất hoặc trạng thái incomplete được ghi rõ.
- [ ] Ghi số requests thực và route/actor/method coverage, không chỉ số alerts.
- [ ] So DB synthetic markers và event/callback counters trước–sau.
- [ ] Xác minh backend egress không có unauthorized accepted connections trong phạm vi monitoring.
- [ ] Ghi riêng denied attempts, unknown impacts và external provider receipts.
- [ ] Nếu có sự cố, bảo toàn evidence, dừng downstream jobs và khôi phục theo owner.
- [ ] Không coi DB rollback đã thu hồi email/webhook/payment side effects.
- [ ] Kiểm lại server source SHA/image digest sau scan, phát hiện deployment drift.
- [ ] Triage Semgrep/CodeQL findings theo root cause chứ không chỉ alert count.
- [ ] Chạy regression tests của safe GET, authorization, idempotency và egress policy.
- [ ] Audit đầy đủ các exceptions hoặc approved state-changing tests.
- [ ] Security gate và operational safety gate được xử lý độc lập.
- [ ] Không release nếu có confirmed blocking issue, forbidden side effect hoặc thiếu evidence bắt buộc.
- [ ] Dọn test sessions/fixtures, giữ báo cáo và log theo retention policy.
- [ ] Chỉ khởi chạy lại khi app owner/AppSec/SRE xác nhận nguyên nhân đã kiểm soát.

## 57. Tổng kết

**DAST làm thay đổi dữ liệu hoặc gọi nhầm dịch vụ bên ngoài** là một tình huống vận hành có thật về mặt cơ chế dù không phải lúc nào cũng tạo một alert bảo mật. Một **crawler hoặc browser chỉ gửi GET** vẫn có thể kích hoạt thao tác thay đổi đơn nếu ứng dụng lập trình sai HTTP semantics. Một **request tới staging** có thể phát events rồi khiến **worker gọi mailer, webhook hoặc payment provider** ngoài phạm vi của scanner. Thời gian và tác động có thể kéo dài sau khi scan đã dừng.

Vì vậy, cách kiểm soát phải đa tầng: **phê duyệt scope và side-effect inventory, test accounts/dữ liệu tổng hợp, ứng dụng và queues cô lập, stub external integrations, network egress deny-by-default, giới hạn scanner traffic, canary và sentinels, điểm dừng cùng runbook ứng cứu**. Khi có bất thường, ngừng nguồn traffic, bảo toàn bằng chứng, điều tra downstream, khôi phục dưới quyền owner và sửa **root cause**, không chỉ xóa URL khỏi danh sách quét.

Trong **DEVSECOPS_SAST_DAST**, **Semgrep/CodeQL** giúp tìm code paths/configs nghi vấn (GET gọi mutation, input tới HTTP client, thiếu guards), còn **OWASP ZAP/Burp và API regression tests** giúp kiểm chứng những response và side effects của bản đang chạy — **nhưng cần đủ quyền và môi trường an toàn**. CI/CD nên kết hợp **security findings + scan completeness + operational side-effect gate**; *không có alert* không thay thế được bằng chứng rằng **dữ liệu không bị đổi ngoài kế hoạch và không có lời gọi tới dịch vụ ngoài phạm vi**. **Một lượt DAST thành công là lượt cung cấp bằng chứng đáng tin mà không tạo ra một sự cố mới.**
