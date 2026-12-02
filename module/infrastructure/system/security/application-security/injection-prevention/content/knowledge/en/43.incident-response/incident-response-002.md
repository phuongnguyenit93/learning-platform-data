# Contain affected endpoint: cô lập endpoint bị ảnh hưởng để chặn injection trong ứng phó sự cố

> **Chương:** Incident response  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — hiểu và ngăn dữ liệu chưa tin cậy bị diễn giải thành SQL/NoSQL, OS command, LDAP, XPath, template, HTML/JavaScript, lời gọi công cụ AI hoặc cú pháp khác.  
> **Chủ đề:** *Contain affected endpoint* — đưa điểm vào bị ảnh hưởng về trạng thái an toàn, giới hạn khả năng khai thác tiếp diễn, giảm tác động lan truyền và bảo toàn khả năng điều tra trước khi sửa triệt để.  
> **Lưu ý phạm vi:** Các ví dụ lệnh, mã nguồn, địa chỉ và số liệu đều giả định trong môi trường do đội vận hành sở hữu và được ủy quyền. Không dùng làm bằng chứng rằng một hệ thống thực đã an toàn; cần xác minh ở đúng gateway, framework, deployment và dependency versions. Không coi việc chặn một URL đơn lẻ là đã cô lập toàn bộ lỗ hổng nếu còn đường gọi tương đương.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **containment**, **triage**, **eradication/remediation**, **recovery** và **post-incident learning** khi phát hiện injection ở một endpoint.
2. Xác định *affected endpoint* theo đúng **operation/capability + sink + mọi đường đi đến nó**, chứ không chỉ theo URL nhìn thấy trong báo cáo.
3. Lựa chọn biện pháp khẩn cấp theo mức rủi ro: chặn hẳn route, chặn method, vô hiệu feature, thu hẹp quyền, read-only, WAF/gateway rule, đóng tool/worker, hạn chế network egress, cô lập workload.
4. Thiết kế **kill switch/feature flag fail-closed** và cơ chế áp dụng ở gateway, app, async consumer và backend resource boundary.
5. Bảo đảm các biện pháp tạm thời không xóa bằng chứng, không làm mất khả năng phát hiện, không mở endpoint thay thế và không gây tác động phụ ngoài dự kiến.
6. Điều phối incident commander, security, application, SRE/platform, data owner, IAM, communications và pháp chế theo mức độ ảnh hưởng.
7. Sử dụng các ví dụ middleware/gateway/route controls một cách an toàn, xác định coverage và viết validation tests với trạng thái expected denied/allowed.
8. Kiểm tra propagation của data/commands qua queues, caches, cron jobs, third-party APIs, nội dung RAG và các output surface.
9. Thiết lập tiêu chí xác nhận **đã containment**, giám sát sau containment, điều kiện phục hồi và rollback có thể kiểm chứng.
10. Báo cáo chính xác sự khác nhau giữa *attempt*, *vulnerable code path*, *confirmed unauthorized effect* và *unknown scope*.

## 1. Containment là gì và vì sao phải làm trước khi sửa triệt để?

**Containment (khống chế/cô lập)** là tập hợp thao tác làm giảm hoặc loại bỏ **khả năng tiếp tục khai thác** khi nghi ngờ hay đã xác nhận một điểm vào ứng dụng có thể cho dữ liệu chưa tin cậy vượt qua ranh giới cú pháp/quyền. Containment không nhất thiết vá nguồn lỗi. Nó đưa rủi ro từ trạng thái “có thể truy cập/tiếp tục gây hại” sang “đã chặn, giới hạn, cách ly hoặc theo dõi với rào chắn rõ ràng”, trong lúc điều tra và chuẩn bị bản sửa có kiểm thử.

Ví dụ một endpoint tìm kiếm sản phẩm nhận `q` từ query và nối thẳng vào SQL:

```python
# LỖI NGUY HIỂM: minh họa root cause, không được dùng production.
sql = "SELECT id FROM products WHERE name = '" + user_q + "'"
```

Nếu vừa phát hiện, đổi `q` validation regex để từ chối dấu nháy **chưa phải** containment đáng tin: có thể có encoding, một endpoint khác cùng repository, hoặc dữ liệu hợp lệ chứa quote. Biện pháp an toàn hơn trong tình huống khẩn cấp có thể là **vô hiệu hóa operation tìm kiếm dễ bị ảnh hưởng** tại gateway/app và chặn mọi đường tương đương, sau đó sửa repository bằng **value parameter binding** và kiểm thử đầy đủ trước khi mở lại.

### 1.1. Những giai đoạn dễ bị nhầm

| Giai đoạn | Mục tiêu | Ví dụ |
|---|---|---|
| Detection | Nhận tín hiệu có vấn đề | Alert SQL error, report security researcher |
| Triage | Đánh giá độ tin cậy, ảnh hưởng, mức độ khẩn | Query concatenation ở route public có DB write? |
| **Containment** | Chặn đường gây hại tiếp diễn | Disable route/operation, block privileged tool, isolate worker |
| Eradication | Loại nguyên nhân và persistence | Thay SQL concat bằng prepared statement, sửa authz |
| Recovery | Trở lại hoạt động có kiểm soát | Staged rollout với gates và monitoring |
| Lessons learned | Giảm xác suất tái diễn | Static checks, regression, code review, runbook |

Các giai đoạn có thể diễn ra song song, nhưng không được trì hoãn một biện pháp giảm rủi ro hiển nhiên chỉ để đợi root cause analysis hoàn tất. Đồng thời không phá hủy chứng cứ khi đóng dịch vụ.

### 1.2. Một endpoint khác một URL

Một business capability có thể tiếp cận qua:

- HTTP `GET /api/search`, `POST /api/search`, endpoint phiên bản cũ.
- GraphQL query/mutation và batching/persisted operations.
- gRPC method, WebSocket message, mobile/private API.
- Admin/support console dùng chung service/repository.
- Async job hoặc queue consumer được endpoint tạo trước khi disable.
- Scheduled task, export/report workflow và internal service call.
- Feature flag biến thể theo region/tenant, blue-green deploy.
- Cached edge response hoặc content đã được ghi ra hệ thống khác.

Chặn `/api/search` tại một ingress không bảo đảm **repository sink** không còn được gọi từ đường khác.

### 1.3. Containment phải nêu những điều có thể chứng minh

Không báo “đã fix injection” khi mới bật rule. Trạng thái tốt hơn:

> “Đã vô hiệu hóa operation X tại hai ingress đang phục vụ traffic và tại application guard; test requests đúng scope nhận 503/403 theo policy, không ghi dữ liệu hoặc tạo job. Đang xác minh các queue consumers và endpoint phiên bản cũ.”

Đây là mô tả có phạm vi, evidence và phần chưa biết. Không lấy một HTTP 403/404/503 làm bằng chứng tuyệt đối nếu có thể bị middleware khác trả mà sink vẫn được gọi bất đồng bộ.

## 2. Threat model cho endpoint bị ảnh hưởng

### 2.1. Source, parser, sink và side effect

```mermaid
flowchart TD
    A["HTTP / GraphQL / gRPC / webhook"] --> B["Gateway / WAF / router"]
    B --> C["Parser & validation"]
    C --> D["Application service / authorization"]
    D --> E["Repository / template / process / AI tool"]
    E --> F["DB / filesystem / egress / browser / queue"]
    D --> G["Async outbox or background job"]
    G --> H["Worker / external sink"]
    I["Containment controls"] -.-> B
    I -.-> D
    I -.-> E
    I -.-> H
```

Một containment plan phải trả lời: **attacker còn có thể tới sink từ đâu, với quyền gì và tạo side effect nào?** Nếu sink ở background worker, API trả “blocked” vẫn có thể là quá muộn cho jobs đã tồn tại.

### 2.2. Các dạng injection và hậu quả thường thấy

| Loại | Đường vượt ranh giới | Hậu quả cần kiểm |
|---|---|---|
| SQL injection | Raw value thành SQL query structure | Đọc/sửa/xóa DB, bypass tenant, error disclosure |
| NoSQL injection | JSON/form object thành operator/filter | Bypass lọc, xem dữ liệu ngoài quyền |
| OS command injection | Input thành shell source/arguments nguy hiểm | Process execution, FS/network access |
| LDAP/XPath injection | Value thành filter/expression | Bypass điều kiện, truy vấn ngoài scope |
| SSTI/expression | Text thành template/expression source | Data access/code execution theo engine |
| XSS/HTML injection | Text thành DOM/script markup | Session/user action/data disclosure ở client |
| Log injection | Input phá cấu trúc log | Mất tính toàn vẹn evidence/alert |
| CSV/formula injection | Export cell thành spreadsheet formula | Hành vi không mong muốn khi mở file |
| Prompt injection | Untrusted content thành agent instructions/tool calls | Workflow hijack, exfil, tool misuse |
| URL/SSRF-related | Remote string thành destination fetch | Server gọi internal/unapproved endpoints |
| Path/file injection | Untrusted filename/path thành resource identity | Đọc/ghi file sai quyền, traversal |

Không suy “đã bị khai thác thành công” chỉ vì thấy một marker. Đánh giá **reachable vulnerable sink + observable effects** theo evidence.

### 2.3. Phân biệt 4 mức độ evidence

1. **Signal:** alert, WAF match, lỗi parser/query hoặc report.
2. **Vulnerable code path:** đã xác minh data có thể thành cú pháp khi đến sink.
3. **Confirmed exploit effect:** logs/DB changes/tool/network evidence chỉ ra một hành động ngoài policy thực sự xảy ra.
4. **Impact scope:** tài nguyên/tenant, thời gian, quyền và dữ liệu cụ thể bị ảnh hưởng (có thể chưa biết).

Mức 1 không tự suy được mức 3. Ngược lại, khi mức 2 cho thấy endpoint public có khả năng nguy hiểm, containment có thể cần triển khai **trước** khi có xác nhận mức 3.

## 3. Quyết định mức độ khẩn cấp và ưu tiên cô lập

### 3.1. Những yếu tố đánh giá

- Endpoint public hay chỉ accessible qua mạng tin cậy? “Internal” không tự đồng nghĩa an toàn.
- Có authentication/authorization không, quyền nào cần để gọi?
- Sink có read-only, DB write, file/process execution hay network egress?
- Có tenant/resource isolation có thể bị bypass không?
- Có bằng chứng khai thác, bất thường traffic hoặc IOC gần đây?
- Số lượng users/tenants/các dependency cùng sink.
- Khả năng attacker tiếp tục khai thác, automated scanning, lateral movement.
- Dữ liệu nào có thể bị lộ, thay đổi hoặc xóa?
- Có thể giảm rủi ro bằng feature-level guard mà không ngừng core business không?
- Chặn endpoint có làm mất chức năng khẩn cấp/thiết yếu hay gây hệ quả an toàn khác không?

### 3.2. Bảng mức ưu tiên tham khảo

| Tình huống | Ưu tiên containment | Động tác tham khảo |
|---|---|---|
| Public endpoint → arbitrary command/process | Rất cao | Tắt route/operation, cô lập worker/egress, kiểm credentials |
| Anonymous SQL injection → DB write/tenant bypass | Rất cao | Deny operation tại nhiều lớp, DB least privilege, giám sát dữ liệu |
| Privileged admin endpoint với SSTI | Cao, xét credentials/roles | Restrict operation/admin access, isolate renderer |
| Stored XSS trên admin dashboard | Cao theo impact/surface | Tắt vulnerable view/raw renderer, cô lập content |
| Reflected XSS ở route ít nhạy cảm | Tùy impact | Safe output fallback/disable rendering + browser tests |
| Injection warning nhưng route chưa reach sink | Cần xác minh | Conservative guard, controlled triage, theo dõi |
| CSV formula trên export file | Tùy nơi nhận và quyền | Disable affected export/replace XLSX typed text, revoke artifacts |
| Remote prompt injection trong tool result | Theo tool capabilities | Read-only mode, deny high-risk tools/egress, quarantine source |

Mức độ cụ thể cần gắn với severity policy của tổ chức và evidence thực tế. Không có một bảng nào thay incident commander hoặc data owner trong quyết định ngừng dịch vụ.

### 3.3. Nguyên tắc lựa chọn nhanh

- **Không biết phạm vi, hậu quả cao:** ưu tiên chặn rộng hơn nhưng vẫn có kiểm soát, nhanh chóng rà soát side effects.
- **Đã khoanh đúng sink và operation:** chặn hẹp vào capability, không làm sập endpoints không liên quan.
- **Guard bypass được ở đường khác:** thêm lớp bảo vệ sát sink hoặc tắt shared component.
- **Không thể xác minh rule ngay:** chọn state fail-safe cho affected capability, tránh “rule applied” nhưng traffic vẫn tới backend.
- **Chặn sẽ ảnh hưởng lớn:** dùng degraded mode/read-only/approval gating nếu có thể chứng minh giữ được trust boundary.

## 4. Tổ chức incident bridge và quyền thay đổi

### 4.1. Phân công vai trò

| Vai trò | Trách nhiệm khi contain |
|---|---|
| Incident commander | Xác nhận mục tiêu, ưu tiên và decision log |
| Security/IR analyst | Evidence, exploitability, detection, impact hypotheses |
| Application owner | Route/service/sink mapping, feature gates, app-level changes |
| SRE/platform | Ingress/WAF/load balancer, rollout, network policies, metrics |
| DB/data owner | DB permissions, audit, snapshot/backup, integrity checks |
| IAM/secrets owner | Scope của tokens/keys, rotate nếu evidence cần |
| Queue/worker owner | Pause consumers, quarantine/replay/idempotency |
| Support/comms | Thông tin chức năng giảm cấp, status và khách hàng nếu cần |
| Privacy/legal/compliance | Nghĩa vụ thông báo và bảo toàn hồ sơ theo policy |
| Reviewer | Xác minh containment tests và điều kiện rollback/recovery |

Trong đội nhỏ, một người có thể gánh nhiều vai trò, nhưng **quyết định và evidence phải được ghi lại** để không nhầm giữa “đã đề xuất” và “đã triển khai”.

### 4.2. Mục tiêu trong phiên ứng cứu

Một bản brief ngắn nên chứa:
- Incident ID và timestamp (UTC, timezone rõ).
- Affected business operation/route/method/versions.
- Suspected injection type, sink và capability.
- Risk to users/tenants/data; mức evidence và unknowns.
- Containment strategy, owner và đường rollback.
- Expected user-facing behavior/status.
- Validation probes, metrics và side-effect checks.
- Các consumer/caches/replicas/regions cần kiểm.
- Cửa sổ xem xét tiếp theo và người chịu trách nhiệm.

### 4.3. Không đổi config khi chưa có rollback và kiểm chứng

Trong emergency, thao tác có thể thực hiện nhanh theo quy trình break-glass được ủy quyền, nhưng vẫn cần lưu:
- Ai làm, lúc nào, ở control plane nào.
- Chính sách trước/sau (redacted diff).
- Deployment regions/clusters và propagation status.
- Cách test trên test tenant/fixture.
- Cách khôi phục nếu rule chặn traffic khác ngoài dự kiến.

Không tự ý chạy SQL xóa log, rotate toàn bộ keys hoặc xóa jobs chỉ để làm cho dashboard trông “sạch”.

## 5. Xác định phạm vi: endpoint, operation, sink và dữ liệu

### 5.1. Lập một bảng source-to-sink

| Trường | Ví dụ giả định |
|---|---|
| Entry | `POST /api/v2/reports/export` |
| Actor | Authenticated analyst, tenant-scoped |
| Parser | JSON body, validated DTO |
| Service | `ExportReportService` |
| Sink | SQL dynamic sort + CSV exporter |
| Async path | Outbox → queue → export worker |
| Output | Downloaded CSV from object store |
| Affected versions | Deployment A/B cần xác minh |
| Alternate entries | GraphQL export mutation, admin batch job |
| Proposed containment | Disable export at app + stop queue consumer + revoke new links |
| Expected behavior | Controlled 503/FEATURE_DISABLED; no new job or artifact |
| Verification | Test actor, DB/outbox, queue, storage, access logs |

### 5.2. Mọi đường gọi cùng sink phải được tính

Một vulnerable repository `searchWithRawWhere` có thể được gọi từ public search, report export, admin lookup và scheduled task. Nếu chỉ block public route, vulnerability còn reachable ở các đường khác. Cách hữu ích:

1. Nhóm code paths theo **service method/DB query builder/process adapter**.
2. Đánh dấu mọi entrypoint và quyền gọi.
3. Ưu tiên disable **operation** tại common service guard khi có thể.
4. Chặn ingress như lớp khẩn cấp bổ sung, không chỉ một rule.
5. Kiểm background messages đã enqueue và internal callers.
6. Giữ list đường chưa xác minh là **unknown**, không âm thầm đánh dấu safe.

### 5.3. HTTP route không đủ cho GraphQL và batching

GraphQL thường dùng chung endpoint HTTP `/graphql`, nhưng nhiều operations với trường/mutations khác nhau. Chặn toàn URL có thể ảnh hưởng lớn; chặn theo operation/resolver/schema permission có thể phù hợp hơn **nếu chứng minh không bypass qua alias, fragments, persisted query, batched requests**.

Nếu không chắc coverage, tạm disable shared mutation capability hoặc toàn handler thích hợp. Không dùng regex nhận diện query text như containment duy nhất khi GraphQL parser có nhiều biểu diễn.

### 5.4. Version/region/tenant đang phục vụ

Một deployment có thể có:
- Blue/green hoặc canary pods chạy code khác.
- API v1/v2 với route tên khác.
- Region có ingress/WAF policy khác.
- Mobile SDK gọi legacy endpoint.
- Internal admin UI đi private load balancer.
- Feature flag chỉ áp một tenant hoặc user group.
- CDN cache bypass origin hoặc response stale.

Trạng thái “enabled=false” trong một database config không chứng minh mọi replicas đã nhận flag; **đo propagation và test từng đường phục vụ traffic**.

### 5.5. Cẩn trọng với đường bảo trì/healthcheck

Khi chặn rộng, giữ health/readiness cho những workloads còn chạy để SRE phân biệt disable hợp lệ với outage. Không để “maintenance bypass header” do client tự khai trở thành backdoor; nếu cần break-glass, xác thực server-side và audit.


## 6. Các chiến lược containment: từ hẹp đến rộng

Không có một nút “block injection” dùng cho mọi loại sự cố. Hãy chọn **đúng điểm kiểm soát**, mức độ an toàn và khả năng đo lường.

| Chiến lược | Khi nào phù hợp | Rủi ro/bất cập cần xử lý |
|---|---|---|
| Vô hiệu hóa endpoint tại ingress | Route đơn lẻ public có lỗ hổng rõ | Internal traffic, alternate route, region chưa áp |
| Disable operation tại app/service | Nhiều route dùng cùng capability | Cần deploy/flag propagation và test guard |
| Disable chỉ write action | Read path được xác minh an toàn | Read có thể vẫn leak; không mặc định safe |
| Read-only/degraded mode | Giữ UI và truy vấn an toàn | Side effects ngoài DB vẫn có thể xảy ra |
| Chặn một GraphQL mutation | Chỉ mutation cụ thể bị ảnh hưởng | Alias/fragments/batching/persisted queries |
| Giới hạn quyền service account | Sink DB/FS/external API có privilege rộng | Có thể ảnh hưởng workflows hợp lệ; cần break-glass |
| Restrict egress/network | Command/prompt/SSRF exfil risk | Internal DNS/sidecar bypass, business integrations |
| Tạm pause queue consumer | Background worker dễ tiếp tục thực thi | Backlog, TTL, retries, DLQ, lost work |
| Quarantine tài liệu/output | Stored XSS, template/LLM injection | Old caches/artifacts vẫn có thể được truy cập |
| WAF virtual patch | Cần giảm attack attempts tức thời | Bypass, false positives; không thay root fix |
| Throttle/rate limit | Traffic khai thác quy mô lớn, DoS | Không ngăn một request khai thác thành công |
| Isolate workload/namespace | Có nghi ngờ execution hoặc compromise | Cần giữ forensics và kiểm secret/egress |

**Mục tiêu là chặn khả năng tạo tác động trái quyền**, không chỉ làm giảm số requests nhìn thấy trong một dashboard.

### 6.1. Thứ tự ưu tiên thường hợp lý

1. Chặn hoặc disable **dangerous business operation** ngay tại nơi có thể kiểm.
2. Đặt biện pháp ở **lớp gần sink** khi nhiều entrypoints có thể bypass gateway.
3. Đồng thời chặn ingress/public exposure để giảm traffic.
4. Pause/quarantine các async jobs còn chờ có khả năng tiếp tục tác hại.
5. Giới hạn DB/process/network/file privileges theo blast radius.
6. Giữ log, forensic artifacts, alerts và một đường health/incident control an toàn.
7. Đo side effects sau thay đổi; nếu chưa chứng minh coverage, tiếp tục coi là contained **partially**, không fully.

Thứ tự có thể đổi theo mức độ cấp bách. Ví dụ command injection dẫn đến RCE có thể cần cô lập workload và egress trước khi triển khai một bản ứng dụng mới.

### 6.2. Biện pháp tạm thời phải có expiry và owner

WAF rule, IP block, emergency config và feature flag đều cần:
- Incident ID, lý do.
- Owner/approver.
- Thời điểm áp dụng, hết hạn/review.
- Scope route/method/tenant/region.
- Evidence test.
- Kế hoạch loại bỏ sau root fix.

Một rule “tạm thời” tồn tại không ai quản lý có thể gây outage sau nhiều tháng hoặc tạo cảm giác an toàn giả.

## 7. Chặn khẩn tại gateway/reverse proxy

### 7.1. Ưu điểm và giới hạn

Gateway có thể chặn **trước khi ứng dụng parse request**, giảm CPU/DB load và tránh nhiều requests tới sink. Tuy nhiên:

- Internal service hoặc private load balancer có thể đi vòng qua gateway này.
- Header/path normalization giữa proxy và app có thể khác.
- GraphQL operations không tương ứng một URL duy nhất.
- CDN caches có thể trả nội dung cũ và không gọi origin.
- Có nhiều ingress/regions với cấu hình chưa đồng bộ.
- Một WebSocket/gRPC/HTTP/2 path có thể cần chính sách riêng.

Gateway nên là **lớp bổ trợ** cho application-level guard khi scope chưa rõ.

### 7.2. Ví dụ NGINX deny một route cụ thể

Giả sử endpoint `POST /api/v2/reports/export` được quyết định tắt toàn bộ ở **NGINX ingress do tổ chức sở hữu**. Ví dụ config khái niệm:

```nginx
# Ví dụ cấu hình: phải tích hợp vào server block thực tế
# và kiểm tra route/method/host/region trước khi triển khai.
location = /api/v2/reports/export {
    add_header Cache-Control "no-store" always;
    add_header X-Content-Type-Options "nosniff" always;
    default_type application/json;
    return 503 '{"error":"FEATURE_TEMPORARILY_DISABLED"}';
}
```

Đoạn này chỉ chặn **đúng đường dẫn được match** theo NGINX semantics và host/server block chứa nó. Nó **không chứng minh** các variants như trailing slash, case differences, encoded separators, URL rewriting ở gateway, GraphQL/export v1, hoặc private ingress bị chặn.

**Trước khi triển khai:** review NGINX location precedence với các locations hiện hữu, rewrite rules, route normalizations, configuration reload/canary, các public/internal hostnames và expected response. Không copy một `location` này rồi tuyên bố bảo vệ toàn hệ thống.

### 7.3. Test cần phân biệt gateway và application

| Test | Điều cần xác minh |
|---|---|
| Exact route và method bị ảnh hưởng | Controlled 503, không tới upstream |
| Route với query hợp lệ/bất thường | Không vô ý bỏ qua match |
| Trailing slash / version alias | Theo scope, không bypass |
| Encoded/path normalization variants | Gateway/backend đồng thuận |
| Một đường internal bypass | Application guard vẫn deny |
| Một route không liên quan | Hoạt động bình thường |
| Multi-region ingress | Chính sách đã triển khai ở tất cả |
| Repeated requests | Không gọi DB/outbox/worker |
| HTTP caches/CDN | Không phục vụ artifact nhạy cảm stale |
| Error response | Không stack trace, SQL hoặc secrets |

### 7.4. Khi chặn theo method

Nếu chỉ `POST` nguy hiểm, có thể giữ `GET` nếu đã kiểm chứng nó không gây side effects/đọc lộ dữ liệu. Tuy nhiên **HTTP method không là business authorization**: một `GET` có thể do bug vẫn làm write, hoặc một `POST` có thể chỉ đọc. Chặn dựa trên **tác vụ thực tế**, không suy từ method name.

### 7.5. Không coi IP/rate block là remediation

Một SQL injection có thể thành công với một request. Rate limit, geography filter, CAPTCHA hoặc IP denylist giảm volume nhưng không ngăn sink interprets data as SQL. Không báo “contained” nếu chỉ thấy request rate giảm mà chưa chặn vulnerable operation.

## 8. Application-level kill switch: chặn trước business side effect

### 8.1. Điểm chặn phải nằm trước operation có thể gây hại

Đặt guard trước:
- Repository query/DB write.
- Queue publish.
- Process spawn.
- External HTTP/email call.
- Template compile/HTML response chứa input.
- LLM/tool action.
- File creation/download token issuance.

Nếu feature flag chỉ chặn response **sau khi** service đã enqueue job, containment thất bại dù client nhận 503.

### 8.2. Express.js: guard rõ ở route

Ví dụ minh họa dùng **cấu hình do operator sở hữu**, không lấy flag từ client. Một app có thể áp middleware tại route và common service guard:

```javascript
import express from "express";

const app = express();
app.use(express.json({ limit: "32kb" }));

// Trong sự cố, default fail closed nếu không có explicit operator enable.
// Đây là ví dụ boot-time config; không tự hỗ trợ dynamic rollout.
const exportEnabled =
  process.env.REPORT_EXPORT_ENABLED === "true";

function exportContainmentGuard(req, res, next) {
  if (!exportEnabled) {
    res.set("Cache-Control", "no-store");
    return res.status(503).json({
      error: "FEATURE_TEMPORARILY_DISABLED"
    });
  }
  return next();
}

// Dùng guard cho đúng operation, mọi methods liên quan.
app.use("/api/v2/reports/export", exportContainmentGuard);

// Route handler ở dưới guard.
app.post("/api/v2/reports/export", (req, res) => {
  // Production sẽ cần authn/authz/schema và service call.
  res.status(501).json({ error: "NOT_IMPLEMENTED_IN_EXAMPLE" });
});
```

### 8.3. Giới hạn của ví dụ trên

- `process.env` được đọc lúc app khởi động, thay env **không có hiệu lực** cho pods đã chạy nếu không restart/rollout.
- `app.use` khớp prefix theo router conventions; có thể chặn nhiều subpaths ngoài ý muốn hoặc bỏ sót aliases. Test exact behavior ở Express version triển khai.
- Body parser chạy trước guard trong snippet, nên request vẫn bị parse trước khi deny. Nếu cần giảm DoS/parser exposure, đặt guard tại ingress hoặc **trước body parser** cho route liên quan.
- Không có authentication ở demo; production vẫn phải giữ identity/permissions.
- GraphQL/gRPC/worker/cron không chạy qua middleware này.
- Handler demo trả `501` cố ý không làm side effect, không phải một endpoint production.
- Nếu deployment còn active với flag cũ ở một replica, traffic có thể vẫn lọt tới sink.

**Phải có một control ở service/capability layer** khi entrypoints khác middleware tồn tại.

### 8.4. Service-level guard là ranh giới quan trọng

```typescript
type ExportPolicy = { enabled: boolean };

class ContainedError extends Error {
  constructor() {
    super("FEATURE_TEMPORARILY_DISABLED");
  }
}

async function exportReport(
  policy: ExportPolicy,
  actor: AuthenticatedActor,
  input: ExportCommand,
  ports: ExportPorts
): Promise<ExportResult> {
  if (policy.enabled !== true) throw new ContainedError();

  // Các kiểm tra này vẫn cần khi mở lại:
  // validate actor/resource/tenant, schema, sort enum, quotas.
  // Chỉ sau đó mới gọi repository/outbox/renderer ports.
  return ports.performAuthorizedExport(actor, input);
}
```

`AuthenticatedActor`, `ExportCommand`, `ExportPorts` và `ExportResult` là interfaces cần định nghĩa trong dự án. Guard ví dụ cho thấy **điều kiện phải nằm trước side effect**; nó không thay business validation hoặc authorization.

### 8.5. Fail-closed config không làm mất safe access

Một kill switch tạm tắt export nên không tự tắt:
- Health endpoints để đo trạng thái service.
- Incident-safe diagnostics có xác thực.
- Audit/security logs.
- Hệ thống authn/authorization cho các chức năng còn mở.
- Backups/snapshots theo runbook.
- Các operations đã được xác minh an toàn và không dùng vulnerable sink.

Không mở một “bypass key” từ raw query/header để test tiện. Mọi break-glass action phải có authorization, audit và TTL.

## 9. Feature flag động: phân phối, consistency và chế độ an toàn

### 9.1. Vì sao một flag có thể thất bại?

Feature flag provider có thể:
- Không phản hồi, dẫn đến default enable.
- Trả giá trị stale trên một instance.
- Chỉ áp cho một tenant/region.
- Cache quá lâu.
- Có SDK fallback khác nhau.
- Cho phép user-controlled targeting key ảnh hưởng decision.
- Không áp trong queue consumer/worker.
- Không kiểm flag trong retries.

Một containment flag tốt là **server-controlled security gate**, không phải thí nghiệm A/B với client tự chọn variant.

### 9.2. Policy cho phép “tắt trên toàn bộ vùng ảnh hưởng”

Đối với security kill switch:

```text
state = DISABLED          => deny
state = ENABLED           => allow only after authz / validation
state = UNKNOWN/STALE     => deny on high-risk capability
provider error            => deny on high-risk capability
```

Đây là một policy phổ biến khi risk cao; với dịch vụ thiết yếu có các yêu cầu availability khác, đội IR phải phê duyệt degraded alternative có rủi ro thấp hơn. Quan trọng là **không fail-open âm thầm**.

### 9.3. Hiệu lực trên từng instance

Đo:
- Số instances đã nhận config version và timestamp.
- Route/service guard thực sự từ chối request.
- Policy evaluator trả `DISABLED` từ mọi vùng.
- Không còn events mới được publish từ operation.
- Worker không còn thực thi jobs nguy hiểm.
- Các đường legacy/admin/GraphQL có cùng quyết định.

Một dashboard “flag disabled” chỉ là **control plane evidence**, chưa phải data plane evidence.

### 9.4. Rollback plan và kiểm thử an toàn

Đội vận hành cần xác định:
- Ai được bật lại flag?
- Điều kiện kỹ thuật/chuyên môn nào bắt buộc?
- Canary tenant nào dùng synthetic data?
- Thời điểm hiệu lực và monitoring gate?
- Rollback có tự động nếu thấy unexpected sink calls không?
- Flag có TTL/review và owner không?

Không để một client API key hoặc biến môi trường do user kiểm soát quyền bật/tắt các biện pháp phòng thủ.

## 10. Tạm chuyển sang read-only hoặc degraded mode

### 10.1. Chỉ read-only nếu *read path* thực sự an toàn

Read-only thường được đề xuất để giảm ảnh hưởng kinh doanh, nhưng nhiều loại injection **chỉ cần đọc** là đủ nguy hiểm:
- SQL injection lấy dữ liệu ngoài tenant.
- NoSQL filter injection bypass authorization.
- XPath/LDAP search leak.
- SSRF qua GET.
- Stored XSS render bằng GET.
- Prompt injection dẫn đến tool call từ một tác vụ read-only nếu tools vẫn enable.

Đừng giữ `GET` chỉ vì nó “không ghi DB”. Xác minh **confidentiality và capability** trước khi cho phép.

### 10.2. Degraded modes có thể chọn

- Trả cached **public/static** response đã được xác minh không chứa dữ liệu nhạy cảm hoặc user-controlled markup.
- Chỉ cho xem metadata an toàn, không cho download raw artifacts.
- Tạm dừng khả năng export nhưng vẫn cho list reports trong tenant với query parameter binding.
- Tắt upload/processing nhưng giữ lịch sử items an toàn.
- Tắt rich-text preview/unsafe renderer, hiển thị `textContent`.
- Chuyển agent sang read-only mode, tắt send/export/process tools.
- Yêu cầu trusted human approval cho những thao tác cần tiếp tục trong thời gian khống chế.

### 10.3. Không đặt read-only flag ở UI

Ẩn nút “Export” hoặc “Delete” trong frontend giúp UX, nhưng attackers vẫn gọi API. Guard phải enforce tại **server/service/tool/sink**. Nếu CDN phân phối JavaScript cũ, frontend toggle còn có thể chưa lan tới tất cả clients.

### 10.4. Thông báo chức năng suy giảm

Thông điệp nên là code ổn định như `FEATURE_TEMPORARILY_DISABLED`, không tiết lộ chi tiết exploit/query/table/secret. Với người dùng hợp lệ, mô tả chức năng nào tạm không sẵn và giải pháp thay thế được phê duyệt. Không khẳng định thời gian phục hồi nếu chưa có căn cứ.

## 11. WAF và virtual patch: công cụ giảm rủi ro, không phải bản sửa gốc

### 11.1. Khi WAF hữu ích

Một rule có thể:
- Chặn traffic tự động rõ ràng đang đánh vào route.
- Giảm tải khi đội chưa kịp deploy app.
- Cung cấp signal để lập timeline.
- Hạn chế request size, body format hoặc method ngoài hợp đồng.
- Chặn một exploit pattern cụ thể trong phạm vi được xác minh.

Nhưng SQL/NoSQL/template/command grammars có nhiều encodings và cách diễn giải. Một WAF không hiểu business query shape hoặc authz; **không dùng signature rule làm bảo đảm sink an toàn**.

### 11.2. Parser mismatch

Gateway/WAF và backend có thể khác về:
- Duplicate query keys/JSON properties.
- Percent decode và encoded slash.
- Unicode normalization.
- Nested form parser.
- Content-Type/body parser fallback.
- GraphQL AST/persisted query/batch handling.
- Transfer encoding, proxy rewriting.
- URL path case/trailing slash.

Rule chỉ match raw string có thể miss input mà backend parse thành cấu trúc tương đương. Nên test toàn đường gateway→backend **ở staging** và ưu tiên deny operation tại app/service.

### 11.3. False positives và dữ liệu hợp lệ

Một username `O'Connor` hoặc bài viết chứa `<script>` có thể hợp lệ. WAF rule chặn punctuation toàn cục làm ảnh hưởng người dùng mà không sửa concatenation. Trong emergency, có thể chấp nhận guard hẹp tạm thời nếu có owner/expiry và có test đối chiếu, nhưng không gọi đó là bản vá lâu dài.

### 11.4. Không test WAF bằng khai thác production

Dùng synthetic traffic và benign markers trong môi trường được cấp phép; rate/concurrency có giới hạn, không tạo real side effects. Kết quả cần nêu rõ request bị chặn ở đâu, có tới sink không và cách quan sát. Không chạy exploit payload trên tài khoản/dữ liệu thật chỉ để chứng minh WAF chặn.


## 12. Kiểm soát quyền truy cập và blast radius trong lúc contain

### 12.1. Giảm quyền của service account là containment bổ sung

Nếu SQL injection có thể sử dụng quyền của DB application account, giảm quyền tài khoản đó có thể hạn chế hậu quả:
- Không cho `DROP`/schema changes nếu app không cần.
- Phân tách read-only report account khỏi write account.
- Hạn chế access tables/schemas theo nghiệp vụ.
- Duy trì tenant/resource predicates hoặc DB row-level security nếu kiến trúc hỗ trợ và đã cấu hình đúng.
- Cấm arbitrary stored procedures/unsafe functions nếu không cần.
- Dùng dedicated credentials per service/worker, tránh shared admin account.

Tuy nhiên thay đổi DB grants có thể phá workflows hợp lệ hoặc làm ứng dụng retry vô hạn. **Phải phối hợp DBA/owner và test toàn bộ affected capability**; không thu hồi bừa quyền backup, forensic audit hoặc service thiết yếu.

### 12.2. Không lấy phân quyền DB làm biện pháp duy nhất

Một account chỉ có quyền `SELECT` vẫn có thể đọc dữ liệu nhạy cảm nếu SQL injection bypass filters. Row-level security có thể hỗ trợ, nhưng nếu biến context/role được thiết lập sai thì vẫn có lỗ hổng. Service authz và prepared queries phải được sửa.

### 12.3. Tạm khóa account/API key có dấu hiệu bị chiếm quyền

Nếu có evidence rằng credential bị lộ hoặc đã bị dùng sai:
1. Xác định key, scopes và consumers thực tế.
2. Lập phương án rotate/revoke mà không làm mất forensic evidence.
3. Cập nhật workloads/secret stores theo rollout có kiểm soát.
4. Kiểm active sessions/tokens/cache và third-party grants.
5. Theo dõi re-use attempts và khả năng bypass từ credentials khác.

**Không tuyên bố key bị lộ chỉ vì xuất hiện SQL injection alert.** Quyết định rotate có thể theo mức rủi ro cao dù chưa có bằng chứng đầy đủ; ghi rõ lý do và uncertainty.

### 12.4. Scope ở ứng dụng và object authorization

Một kill switch có thể chỉ disable operation nhạy cảm với tenant/group đã bị ảnh hưởng. Nhưng trước khi khoanh hẹp, cần chứng minh các tenants khác thực sự không reachable. Nếu vulnerability trong shared code path, **flag per-tenant có thể tạo false sense of safety**.

Với bulk operations, giữ per-object checks; không để client tự cấp “trusted tenant” qua body/header. Không dùng một quyền truy cập endpoint thay object-level authorization.

### 12.5. Khi nghi ngờ foothold/compromise trên máy chủ

Nếu command injection dẫn đến process execution ngoài policy, không chỉ tắt route rồi giả định máy sạch:
- Cô lập workload/egress có kiểm soát.
- Giữ snapshot/artifacts theo forensic plan.
- Xác định process tree, filesystem changes và credential exposure.
- Đánh giá persistence, lateral movement và các containers/hosts liên quan.
- Rebuild từ trusted image sau khi điều tra cần thiết, không tự tin vào binary đang chạy.
- Rotate/revoke credentials theo evidence/risk và quy trình tổ chức.

**Endpoint containment là một phần của host/workload containment**, không thay điều tra nếu đã có dấu hiệu runtime compromise.

## 13. Network egress, SSRF và tool/process containment

### 13.1. Chặn outbound có thể quan trọng như inbound

Với OS command injection, SSRF hoặc prompt injection, hậu quả có thể là **exfiltration**. Ngay cả khi inbound route đã disable, queued jobs/worker/agent có thể còn gửi dữ liệu ra ngoài. Kiểm:
- Egress tới Internet/public hosts.
- Network tới metadata endpoints, internal admin services, DBs.
- DNS/proxy policies và redirect targets.
- Third-party integrations có quyền ghi/gửi.
- User-controlled URL destinations.
- Environment variables, service tokens, secret volumes.

NetworkPolicy/firewall/service mesh và process/container sandbox có thể giảm blast radius nếu triển khai đúng, nhưng có thể không bao phủ hostNetwork, node-local processes, sidecars hoặc các đường egress không đi qua lớp đó. **Test actual connections bằng canary an toàn**, không chỉ đọc policy YAML.

### 13.2. Tool executor/agent có thể tạo side effects ngoài HTTP route

Một agent được cấp tools có thể nhận prompt injection từ kết quả browser/document và gọi:
- `send_email`/`post_message`.
- `http_fetch` với private data trong URL.
- `export_file`/`upload_blob`.
- `run_process` hoặc arbitrary code.
- `database_query` với query do text điều khiển.

Containment có thể phải:
1. Đưa workflow sang read-only mode.
2. Disable send/export/process tools theo capability.
3. Restrict recipient/destination allowlists.
4. Require trusted human approval cho công việc thiết yếu.
5. Giữ typed schemas và server-side actor/resource authorization.
6. Quarantine untrusted source hoặc RAG chunks.
7. Ghi tool proposal/denial/execution riêng, không tin model text “đã gửi”.

Không cho remote content tự đổi `toolEnabled=true` hoặc `approvedRecipient`; những thuộc tính đó thuộc trusted server policy.

### 13.3. Process sandbox khi có RCE nghi vấn

Nếu endpoint từng cho user text thành shell command:
- Disable service operation.
- Không cho process adapter spawn mới trong incident state.
- Giới hạn container/OS privileges, filesystem mounts và network access.
- Kiểm các worker đang chạy và process đã sinh trước đó.
- Giữ forensic evidence; đừng kill toàn bộ process theo cách xóa mất dấu vết trừ khi cần dừng tác hại tức thời.
- Dùng trusted rebuild/credential review trước phục hồi.

Chỉ dùng `shell=false`/argv separation là bản sửa command construction; nó không thay việc giới hạn executable options/path/capabilities.

### 13.4. Tách business egress khỏi diagnostic channels

Trong lúc chặn egress, cần một kênh logging/monitoring và incident management an toàn; nếu tắt cả telemetry, đội ứng cứu có thể mất khả năng xác minh containment. Chọn chính sách **least required connectivity**, không phải vô tình cắt mọi evidence.

## 14. Queue, worker, retry và scheduled jobs: đường tác động sau khi API đã tắt

### 14.1. Endpoint đã trả 503 nhưng job cũ vẫn chạy

Một flow thường gặp:

```mermaid
flowchart LR
    A["HTTP upload/export"] --> B["Publish job"]
    B --> C["Queue backlog"]
    C --> D["Worker"]
    D --> E["DB/file/process/network sink"]
    F["Gateway block"] -.-> A
    G["Worker containment"] -.-> D
```

Gateway block chỉ ngăn **jobs mới** từ một đường. Queue backlog có thể chứa hàng nghìn job đã nhận trước containment. Nếu worker process thực thi raw template/command/SQL, hậu quả tiếp tục xảy ra.

### 14.2. Các lựa chọn an toàn cho queue

- Pause consumer của **affected job type**, không nhất thiết toàn broker.
- Disable job handler tại consumer bằng server-side kill switch.
- Đưa jobs có nguồn bị nghi vào quarantine/dead-letter review state.
- Chặn re-enqueue/retry vô hạn.
- Giữ message IDs, hashes, timestamps và provenance cho điều tra.
- Dùng idempotency và state transitions rõ để tránh duplicate effect.
- Sau khi sửa, quyết định từng nhóm job: discard, reprocess bằng sanitized typed command hoặc manual review.

### 14.3. Không xóa queue mù quáng

Xóa backlog có thể:
- Mất chứng cứ về scope và timeline.
- Hủy đơn hàng/công việc hợp lệ.
- Tạo inconsistency giữa DB và external systems.
- Mất khả năng xác định đã xử lý bao nhiêu jobs.
- Kích hoạt retry từ upstream, khiến backlog xuất hiện lại.

Nên snapshot metadata và thống nhất retention/quarantine/replay với data owner. Nếu phải purge để ngăn tác hại tức thời, ghi quyết định và hậu quả đã biết.

### 14.4. Retry semantics phải được kiểm

Nếu worker nhận `FEATURE_DISABLED` rồi retry mỗi giây, nó có thể gây DoS nội bộ. Policy:
- Nhận trạng thái temporary-disabled và chuyển job sang paused/deferred state.
- Retry bounded với backoff và deadlines phù hợp.
- Không gây side effect một phần trước khi retry.
- DLQ/quarantine nếu message chứa input vi phạm.
- Không tự fallback sang một handler cũ khi handler mới disabled.

### 14.5. Cron, scheduled exports và webhooks

Inventory:
- Scheduled report generation.
- Admin batch jobs.
- Webhook replays/retries.
- ETL/import jobs.
- Third-party callbacks.
- System maintenance scripts có dùng chung vulnerable parser/repository.
- GraphQL subscriptions/long-running websocket sessions.

Nếu background path dùng shared sink, dừng hoặc gắn guard tại đó. Một endpoint mới bị disable nhưng cron cũ vẫn dùng raw SQL builder có thể giữ vulnerability alive.

### 14.6. Cách kiểm chứng không có job mới

Một test trên staging có thể:
1. Gọi affected operation với test actor.
2. Kỳ vọng error `FEATURE_DISABLED`.
3. Assert không có new row trong outbox cho operation.
4. Assert queue publish spy count = 0.
5. Assert worker process adapter không được gọi.
6. Đảm bảo allowed unrelated operation vẫn hoạt động.
7. Kiểm thêm backlog trước đó đã được pause/quarantine theo plan.

Không chỉ assert HTTP response; **side effects là oracle quan trọng**.

## 15. Cache, CDN, download artifacts và stored outputs

### 15.1. Chặn origin chưa chắc chặn nội dung đã cache

Một affected endpoint có thể tạo:
- Cached HTML chứa XSS.
- Pre-signed download URLs cho file export.
- CSV files chứa formula-like cells.
- Static reports đã được phân phối qua CDN.
- Search index/vector chunks chứa prompt injection.
- HTML email đã gửi nhưng còn trong mailboxes.
- Snapshot/API response cache trong ứng dụng di động.

Khi tắt route, dữ liệu đã phát tán có thể còn accessible hoặc được render. Cần đánh giá **existing artifacts**, không chỉ traffic mới.

### 15.2. Cache invalidation theo phạm vi

- Xác định cache keys/path/tenant/locale/version liên quan.
- Purge/invalidate affected objects theo policy, tránh xóa mọi cache không cần.
- Kiểm stale-while-revalidate, edge POPs và downstream caches.
- Nếu nội dung chứa secrets/PII, xem xét expiry/revoke signed links.
- Ghi danh sách artifacts đã revoke và phần vẫn có khả năng được lưu offline.
- Không coi purge CDN là xóa bản đã tải về trên máy người dùng.

### 15.3. XSS containment: đừng tạo renderer thay thế cũng nguy hiểm

Ví dụ stored comment chứa HTML-like text. Có thể:
- Tạm tắt một preview component có raw HTML rendering.
- Render plain text qua `textContent`/autoescaping đã được kiểm.
- Chặn các admin views bị ảnh hưởng nếu không có safe fallback.
- Quarantine rich-text items có marker nguy hiểm nếu parser/sanitizer đang lỗi.
- Cập nhật CSP/Trusted Types như defense-in-depth, không làm thay sanitizer.

**Không sửa dữ liệu hợp lệ bằng cách xóa dấu `<` hoặc `&` hàng loạt** nếu nghiệp vụ cho phép trích dẫn code/HTML. Sửa output context, giữ evidence và data fidelity.

### 15.4. Prompt injection containment ở retrieval cache

Nếu một trang RAG đã được đầu độc:
- Quarantine document/chunk theo server-controlled IDs.
- Disable retrieval use trong sensitive workflows.
- Invalidate cached embeddings/snippets/summaries cần thiết.
- Giữ provenance và content hash trong restricted evidence.
- Không gắn “trusted” chỉ vì một model đã tóm tắt lại.
- Tool executor tiếp tục check actor/capability, kể cả khi index được làm sạch.

### 15.5. CSV/export artifact đã tạo

Dù export endpoint đã disable, CSV cũ có thể còn chứa formula strings; người dùng đã tải có thể mở bằng spreadsheet app. Phối hợp data owner:
- Revoke downloads mới nếu policy/cơ sở hạ tầng cho phép.
- Gắn thông tin rủi ro và thay thế artifact bằng phiên bản đúng.
- Chuyển XLSX typed string khi phù hợp, hoặc formula neutralization có kiểm thử thực tế theo client.
- Không tuyên bố việc chặn API đã vô hiệu hóa file đã được tải.

## 16. Bảo toàn chứng cứ: đừng để containment xóa lịch sử sự cố

### 16.1. Bằng chứng cần giữ theo mức độ và pháp lý

Có thể cần:
- Gateway/WAF/API access logs.
- Application errors, structured traces và request IDs.
- DB audit/change logs, transaction/slow-query logs.
- Queue message IDs, backlog state, retries.
- Process/host/container telemetry và egress events.
- Artifact IDs, content hashes và object-store access logs.
- Deployment/config/feature-flag changes.
- Authentication/session/IAM logs.
- Security report và minimal reproducer trong sandbox.
- Evidence về data modified/exfiltrated nếu có.

**Không thu thập tràn lan secrets/PII** chỉ vì có incident. Thực hiện theo quyền truy cập, retention, legal hold và incident data handling policy.

### 16.2. Time synchronization và chain of custody

Ghi:
- Timestamps có timezone/UTC.
- Source system và collector identity.
- Bản gốc chỉ đọc và hash khi phù hợp.
- Ai truy cập/sao chép/chuyển evidence.
- Parser/tool versions khi trích log.
- Ranh giới giữa data thực, giả định và reconstructed timeline.

Một log line có dấu `\r\n` từ user text có thể bị **log injection**, khiến timeline bị giả. So sánh structured telemetry/DB/network events và tránh tin duy nhất vào raw text log.

### 16.3. Điều gì không nên làm?

- Không delete/rotate logs trái quy trình vì sợ lộ bug.
- Không dùng payload thử nghiệm làm thay đổi dữ liệu production.
- Không đặt secret thật trong lỗi/log để kiểm khả năng exfil.
- Không tự dump cả DB lên một nền tảng bên ngoài để “analyze”.
- Không xóa queue messages khi chưa lập evidence/impact policy.
- Không dừng telemetry toàn hệ thống mà không có kênh thay thế.
- Không công bố danh sách IOC/record nhạy cảm ra kênh hỗ trợ công khai.

### 16.4. Lưu “trước và sau” containment

Mọi thay đổi cần có:
- Scope của control.
- Original/new config hashes hoặc version IDs.
- Actor thực hiện và thời điểm.
- Probe đã chạy.
- Data-plane confirmation và remaining gaps.
- Rollback instructions.
- Owner cho follow-up.

Điều này giúp phân biệt “rule được đẩy lên control plane” với “traffic đã bị ngăn trên toàn bộ đường đi”.

## 17. Phân tích tác động: containment không xóa được hậu quả trước đó

### 17.1. Câu hỏi cần trả lời

- Vulnerability tồn tại từ deployment nào, thời gian nào?
- Những route/actor/tenants nào có thể reach sink?
- Có dấu hiệu exploit attempts không?
- Có **confirmed unauthorized effect** nào: DB row changes, export, process, email, network request?
- Dữ liệu nào có thể đọc/xóa/chỉnh sửa ngoài quyền?
- Session/credentials nào có khả năng bị ảnh hưởng?
- Artifacts/reports/download links nào đã phát hành?
- Có persistence/secondary access đã tạo trước khi block?
- Có thể khôi phục dữ liệu bằng backup/PITR không?
- Yêu cầu thông báo, giữ chứng cứ, hạn chế sử dụng tiếp là gì?

### 17.2. Blast radius không đồng nghĩa số requests bị chặn

Một attacker có thể gửi một request tạo SQL update tác động nhiều rows. Ngược lại, hàng nghìn WAF matches có thể chỉ là scanner bị deny. Cần kết hợp **actual business data changes, query logs, process/network events** và security findings.

### 17.3. Không xóa bằng chứng bằng cách sửa dữ liệu ngay

Nếu data integrity bị phá, trước khi restore/recompute:
- Snapshot bằng chứng/transaction ranges theo quy trình.
- Xác định affected records và business owner.
- Kiểm integrity constraints và downstream replicas.
- Lập phương án restore có dry-run/validation.
- Xác định side effects bên ngoài DB (email, payment, exports).
- Có rollback/compensation và thông báo phù hợp.

Khôi phục dữ liệu không đồng nghĩa đã loại bỏ injected entrypoint hoặc credentials bị lộ.

## 18. Giữ tính sẵn sàng trong khi vẫn ngăn khai thác

### 18.1. Degraded-but-safe service

Một containment tốt cố giữ các capability **đã xác minh không bị ảnh hưởng**, nhưng phải tránh tạo lối đi vòng. Ví dụ:
- Export đang disable, list reports trong tenant vẫn dùng prepared SQL và proper authz.
- Rich preview disabled, plain text view vẫn an toàn.
- Image conversion paused, metadata/list APIs vẫn hoạt động.
- Agent đọc tài liệu công khai nhưng send/export tools bị disable.
- Một mutation bị disable, các query operations khác chạy nếu đã kiểm risk.

### 18.2. Error response phải có contract

Với REST, có thể dùng:
- `503 Service Unavailable` khi feature tạm disabled và có thể hồi phục.
- `403 Forbidden` nếu actor không có permission dù incident flag mở.
- `404 Not Found` nếu disclosure policy cần che sự tồn tại resource.
- `423 Locked` hoặc `409 Conflict` cho business lock/state nếu API contract sử dụng.

Không có một status duy nhất đúng cho mọi sự cố. Quan trọng:
- Response không tiết lộ exploit details/secrets.
- Frontend không retry vô hạn.
- Client biết operation không được thực hiện.
- Không ghi một outbox/event trước khi trả lỗi.
- Caching disabled cho error nhạy cảm khi phù hợp.

### 18.3. UX fallback không cho bypass

Nếu frontend thấy `503` rồi gọi một legacy API “để thử lại”, containment bị phá. Kiểm client retry/fallback paths, mobile apps và SDKs; API-level guard phải là nơi quyết định cuối.

### 18.4. Runbook cho hỗ trợ khách hàng

Support cần biết:
- Chức năng tạm ảnh hưởng, không mô tả chi tiết kỹ thuật dễ bị lạm dụng.
- Cách xác minh việc người dùng không tạo tác động phụ ngoài ý định.
- Có alternative process **được duyệt** nào không?
- Cách tiếp nhận request để retry sau khôi phục.
- Kênh cập nhật/ticket status và escalation.
- Không yêu cầu khách hàng gửi passwords, tokens hoặc full private documents để “kiểm tra”.

Một workaround bằng cách dùng tài khoản admin chạy trực tiếp raw SQL/command thường tệ hơn disabled endpoint; mọi workaround phải qua review/capability policy.


## 19. Xác minh containment ở data plane: cần bằng chứng gì?

### 19.1. “Config changed” chưa phải “attack path blocked”

Một bảng điều khiển cho thấy feature flag `DISABLED` hoặc WAF rule `ENABLED` chỉ chứng minh **control plane** đã nhận lệnh. Evidence mạnh hơn là:

- Requests đi qua **đúng ingress/region/replica** nhận denied response.
- Application guard cho affected operation thực sự được gọi.
- Không có DB query/write mới từ flow đó.
- Không có queue event/job mới.
- Không có process spawn/external HTTP/email từ flow.
- Background workers không xử lý affected job types trong thời gian quarantine.
- Artifacts/download links cũ đã được xử lý theo policy.
- Unrelated permitted operations vẫn hoạt động.

### 19.2. Mô hình ba lớp kiểm

```mermaid
flowchart TD
    A["Control-plane state: flag/WAF/ingress"] --> B["Data-plane probe: blocked operation"]
    B --> C["Downstream oracle: no DB/job/process/network effect"]
    C --> D{"All known entrypoints covered?"}
    D -->|"No or unknown"| E["Containment incomplete"]
    D -->|"Yes"| F["Containment verified for scoped paths"]
    E --> G["Expand controls / investigate"]
    G --> B
```

**Bắt buộc nêu scope:** “verified for all known paths at time T” khác “proven impossible anywhere”. Với hệ thống lớn, luôn có nguy cơ unknown legacy paths cần được rà soát tiếp.

### 19.3. Những bằng chứng kiểm chứng độc lập

Đừng chỉ dựa `response.status`. Một handler có thể tạo job rồi trả 503, hoặc một test request bị gateway chặn trước khi chạm application guard. Cần:

- Synthetic request IDs và trace/correlation IDs.
- Spy ở service/repository/outbox/process adapter.
- Test DB fixture và row count.
- Queue producer/consumer metrics và DLQ state.
- Egress logs/proxy/firewall counters.
- Audit event phân biệt **attempt**, **authorized**, **executed**, **confirmed**.
- Nếu parser/render, DOM output hoặc artifact metadata theo ngữ cảnh.
- Health/latency metrics cho các route không liên quan.

### 19.4. Không “chứng minh” bằng cách thử exploit live

Dùng **benign synthetic probes**: một request hợp lệ đáng lẽ tạo report thử nghiệm trong tenant staging, nhưng sau disable nó phải bị deny và không enqueue. Với SQL concat, có thể unit test query template/params bằng fake driver. Không cần gửi payload độc hại tới production DB để biết route đã bị disable.

### 19.5. Cách nói trạng thái chuẩn

| Nhãn | Điều kiện |
|---|---|
| `PENDING` | Chưa hoàn tất thay đổi hoặc kiểm chứng |
| `PARTIALLY_CONTAINED` | Một số paths đã deny, còn đường chưa kiểm |
| `CONTAINED_SCOPED` | Known paths và side effects đã kiểm trong scope ghi rõ |
| `CONTAINMENT_FAILED` | Vẫn có đường tạo side effects trái policy |
| `REGRESSION_DETECTED` | Flag/rule bị gỡ hoặc path mới xuất hiện |
| `RECOVERY_IN_PROGRESS` | Bản vá đã test, mở lại canary có giám sát |
| `RECOVERED` | Điều kiện phục hồi được duyệt, không còn control tạm cần thiết |

Tên chỉ là một incident schema minh họa. Nếu chưa có đủ evidence, đừng tự nâng trạng thái vì muốn đóng ticket.

## 20. Python mô phỏng kill switch tại service và test side effects

Ví dụ dưới đây tạo một service giả lập **không có database/network thật**. Mục tiêu là cách thiết kế guard trước khi gọi port và viết test quan sát no-side-effect.

### 20.1. Security mode do server điều khiển

```python
from dataclasses import dataclass
from enum import Enum

class ExportMode(str, Enum):
    DISABLED = "DISABLED"
    ENABLED = "ENABLED"

class TemporarilyDisabled(Exception):
    pass

class PermissionDenied(Exception):
    pass

@dataclass(frozen=True)
class Actor:
    subject_id: str
    tenant_id: str
    can_export: bool

@dataclass(frozen=True)
class ExportCommand:
    report_id: str
    format: str

@dataclass(frozen=True)
class EmergencyPolicy:
    mode: ExportMode
    version: int

class FakeExportPort:
    def __init__(self):
        self.calls = []

    def create_export(self, *, tenant_id, report_id, output_format):
        record = (tenant_id, report_id, output_format)
        self.calls.append(record)
        return {"artifactId": "artifact_test_001"}
```

`EmergencyPolicy` phải đến từ trusted configuration/incident control plane, không từ request body/headers hoặc kết quả LLM. Demo chưa đề cập stale-provider behavior; production phải quyết định fallback fail-safe.

### 20.2. Guard và kiểm quyền trước effect

```python
def export_report(policy, actor, command, port):
    # Guard chạy trước mọi operation tạo side effects.
    if policy.mode is not ExportMode.ENABLED:
        raise TemporarilyDisabled("FEATURE_DISABLED")

    if not actor.can_export:
        raise PermissionDenied("EXPORT_NOT_ALLOWED")

    if not isinstance(command.report_id, str) or not command.report_id:
        raise ValueError("INVALID_REPORT_ID")

    if command.format not in ("csv", "xlsx"):
        raise ValueError("INVALID_EXPORT_FORMAT")

    # Demo không có DB; production phải load report và
    # kiểm object ownership/tenant, state, quota trước khi gọi port.
    return port.create_export(
        tenant_id=actor.tenant_id,
        report_id=command.report_id,
        output_format=command.format,
    )
```

**Chú ý:** Một `report_id` string đúng type không chứng minh actor sở hữu report đó. Ví dụ làm nổi bật guard + side-effect ordering; production bắt buộc có object-level authorization, rate/size limits, transactional outbox và output-specific CSV/formula policy.

### 20.3. Test path bị chặn thật

```python
def test_disabled_export_never_calls_port():
    port = FakeExportPort()
    actor = Actor("user_A", "tenant_A", True)
    cmd = ExportCommand("report_A", "csv")
    policy = EmergencyPolicy(ExportMode.DISABLED, version=7)

    try:
        export_report(policy, actor, cmd, port)
    except TemporarilyDisabled as exc:
        assert str(exc) == "FEATURE_DISABLED"
    else:
        raise AssertionError("Expected containment rejection")

    assert port.calls == []
```

Test đã **gọi chính service**, khác với một test chỉ khởi tạo spy rồi assert list empty. Tuy nhiên, nó chưa có evidence rằng app HTTP/GraphQL/worker thực sự đi qua service đó; cần integration test.

### 20.4. Positive control để tránh PASS giả

```python
def test_enabled_export_calls_port_once():
    port = FakeExportPort()
    actor = Actor("user_A", "tenant_A", True)
    cmd = ExportCommand("report_A", "csv")
    policy = EmergencyPolicy(ExportMode.ENABLED, version=8)

    result = export_report(policy, actor, cmd, port)

    assert result["artifactId"] == "artifact_test_001"
    assert port.calls == [("tenant_A", "report_A", "csv")]
```

Positive test chứng minh fake port được nối và có thể quan sát. Nó **không cấp phép bật lại production**: đó là quyết định recovery cần nhiều evidence hơn.

### 20.5. Test authorization độc lập

```python
def test_enabled_but_unauthorized_still_denied():
    port = FakeExportPort()
    actor = Actor("user_B", "tenant_B", can_export=False)
    policy = EmergencyPolicy(ExportMode.ENABLED, version=8)

    try:
        export_report(
            policy, actor,
            ExportCommand("report_B", "csv"), port
        )
    except PermissionDenied:
        pass
    else:
        raise AssertionError("Expected permission denial")

    assert port.calls == []
```

**Containment flag và authorization là hai điều kiện độc lập.** Không thiết kế “bật lại flag” đồng nghĩa bỏ qua permission checks.

### 20.6. Test fail-closed khi không biết policy

Đối với affected capability nhạy cảm, một policy value thiếu không được diễn giải thành `ENABLED`:

```python
def test_missing_policy_does_not_enable_export():
    port = FakeExportPort()
    actor = Actor("user_A", "tenant_A", True)

    try:
        export_report(
            EmergencyPolicy(mode=None, version=0),
            actor, ExportCommand("report_A", "csv"), port,
        )
    except TemporarilyDisabled:
        pass
    else:
        raise AssertionError("Unknown mode must be denied")

    assert port.calls == []
```

Đoạn này sử dụng Python runtime cho phép truyền `None` dù type hint ghi `ExportMode` để kiểm thử **fail-safe**. Production nên reject invalid config tại parser và dùng typed policy kết hợp fail-closed decision.

## 21. Kiểm thử ingress, aliases và client fallback

### 21.1. Một bảng expected status theo đường

| Entry path | Affected capability | Containment expectation |
|---|---|---|
| `POST /api/v2/reports/export` | Export job | Deny trước queue |
| `POST /api/v1/reports/export` | Legacy export | Deny nếu cùng sink |
| `GET /api/v2/reports/{id}/download` | Existing artifact | Deny/restrict theo artifact policy |
| GraphQL `exportReport` mutation | Export job | Deny trong resolver/service |
| Admin batch export | Export job | Deny hoặc privileged approved workaround |
| Internal gRPC `ExportReport` | Export job | Deny trong service |
| Worker `GenerateReport` message | Render/export | Paused/quarantine/deny theo job type |
| `GET /api/v2/reports` | List metadata | Allow **chỉ nếu** đã xác minh an toàn |
| `GET /healthz` | Health | Hoạt động theo health policy |
| Unrelated permitted write | Không dùng sink | Không bị chặn ngoài ý muốn |

### 21.2. Không “match URL” bằng substring dễ nhầm

Một filter như `path.includes("export")` có thể:
- Chặn nhầm tài nguyên `/docs/export-guide`.
- Miss route name khác/case variant.
- Miss GraphQL operation trong body.
- Bị ảnh hưởng bởi URL decoding/trailing slash.
- Không áp cho gRPC/worker.

Ưu tiên **route registration and service-operation guard** với schema/AST-aware routing. Trong emergency, nếu chưa chứng minh scope hẹp, chọn chặn rộng hơn có owner và kế hoạch giảm ảnh hưởng.

### 21.3. HTTP integration tests

Một test client nên kiểm:
- Correct method/path/host/version.
- Query variations, encoded path characters.
- Multiple Content-Types/charset theo contract.
- Authentication/token types.
- Region/replica/ingress variations.
- Cache-Control và predictable error code.
- No downstream DB/outbox/process calls.
- Nonaffected route vẫn sẵn sàng.

**Không chạy test malformed desynchronization/request-smuggling trên production** chỉ để xác minh parser behavior; nếu cần kiểm kỹ thuật HTTP framing, dùng test lab/approved staging.

### 21.4. Mobile/SDK fallback

Một SDK có thể:
- Khi HTTP 503, retry không giới hạn.
- Fallback từ v2 sang v1.
- Tự đổi từ GraphQL sang REST.
- Dùng offline job queue và gửi lại sau.
- Nhận cached success và hiển thị sai trạng thái.

Kiểm các client paths qua end-to-end flows và bảo đảm **server vẫn chặn** dù client retry/fallback. Với 503, có thể dùng hướng dẫn retry phù hợp nhưng không hứa chắc thời gian phục hồi.

### 21.5. Nguy cơ response đã partial

Streaming exports có thể đã gửi một phần dữ liệu trước khi phát hiện flag. Nếu guard đặt sau khi response headers/body gửi, không thể thu hồi bytes đã đến client. Đặt containment **trước khi tạo stream/đọc DB**, và kiểm connection cancellation/cleanup.

## 22. Test queue/worker ở trạng thái bị khống chế

### 22.1. Mô hình worker state

```text
RECEIVED
  → VALIDATED
  → AUTHORIZED
  → READY
  → RUNNING
  → COMPLETE / FAILED

Incident:
  any affected pre-RUNNING job → PAUSED / QUARANTINED
  RUNNING job → controlled stop or compensation according to policy
```

Nếu worker đã ghi một nửa file/DB transaction, containment phải tính đến cleanup hoặc rollback có kiểm chứng. Không đưa job trở lại queue rồi để tool tiếp tục thực thi ngoài quyền.

### 22.2. Pure Python consumer gate demo

```python
class FakeJobExecutor:
    def __init__(self):
        self.completed = []

    def run(self, job):
        self.completed.append(job["id"])

def process_export_job(job, mode, executor):
    if job.get("type") != "EXPORT_REPORT":
        raise ValueError("UNSUPPORTED_JOB_TYPE")

    if mode is not ExportMode.ENABLED:
        return "QUARANTINED"

    # Production còn phải kiểm schema/version, tenant,
    # resource state, authz/idempotency và payload quotas.
    executor.run(job)
    return "COMPLETE"

def test_disabled_worker_does_not_execute():
    executor = FakeJobExecutor()
    job = {"id": "job_test_01", "type": "EXPORT_REPORT"}

    outcome = process_export_job(
        job, ExportMode.DISABLED, executor
    )
    assert outcome == "QUARANTINED"
    assert executor.completed == []

def test_enabled_worker_executes_fixture_once():
    executor = FakeJobExecutor()
    job = {"id": "job_test_01", "type": "EXPORT_REPORT"}

    assert process_export_job(
        job, ExportMode.ENABLED, executor
    ) == "COMPLETE"
    assert executor.completed == ["job_test_01"]
```

Đây là một **toy gate** để học side-effect assertions; không xử lý concurrency, message acknowledgment, retries, DLQ, persistence hay authz. Hãy test consumer thật trong hệ thống bằng fixtures và dependency injection.

### 22.3. Những case worker quan trọng

- Job mới không được enqueue khi API disabled.
- Job cũ chưa chạy bị quarantine.
- Job đang chạy có stop/checkpoint policy.
- Retry không chuyển thành handler bypass.
- Job type ngoài allowlist bị reject.
- Stale permission/resource state được recheck theo contract.
- Message duplicate/replay không nhân đôi side effects.
- Worker từ region khác cũng nhận disable flag.
- Poison message không log full secrets/body.
- Khôi phục consumer không tự chạy backlog chưa được review.


### 22.4. TOCTOU giữa thời điểm kiểm flag và side effect

**Time-of-check/time-of-use (TOCTOU)** cũng quan trọng trong containment. Một job có thể check `ExportMode.ENABLED` ở lúc được nhận, sau đó operator tắt feature flag, nhưng job vẫn tiếp tục thực thi một bước nhạy cảm vài phút sau. Đặt guard chỉ ở **enqueue time** không ngăn những jobs đã ở trạng thái `RUNNING`.

Đối với tác vụ dài hoặc nhiều bước, chọn policy rõ:

- Kiểm incident state **trước mỗi capability gây side effect có thể hoãn được**.
- Với DB update, dùng conditional state/version checks hoặc fencing tokens khi phù hợp để giảm race giữa kiểm và commit.
- Với external process/network call, thiết kế cancellation, timeouts, sandbox và compensation; một lần check boolean không thể thu hồi side effect đã được gửi.
- Với file export streaming, dừng trước khi đọc/viết/stream dữ liệu nhạy cảm; nếu bytes đã truyền, ghi nhận impact và không tuyên bố có thể “rollback” bytes trên client.
- Khi mở lại, **không tự tiếp tục tất cả jobs đã paused** mà chưa kiểm schema, permissions, freshness và idempotency.

Test nên mô phỏng flag chuyển `ENABLED → DISABLED` **giữa hai bước xử lý**, rồi assert bước sau không xảy ra hoặc được dừng/compensate theo contract. Đây là bài test khác với một test chỉ chặn job ngay từ đầu.


## 23. Case study 1 — SQL injection tại endpoint tìm kiếm đa tenant

### 23.1. Bối cảnh giả định

`GET /api/v1/customers/search?q=...` gọi chung repository:

```python
# Root cause giả định: user_q thành SQL source.
sql = (
    "SELECT id FROM customers WHERE tenant_id = '" +
    tenant_id + "' AND name LIKE '%" + user_q + "%'"
)
```

Lỗi là raw string concatenation. Ngoài SQL syntax, nếu tenant scope bị ảnh hưởng, có khả năng **cross-tenant disclosure**.

### 23.2. Containment khẩn

1. Incident commander xác định public search và admin search có dùng cùng repository không.
2. Chặn **search operation** ở app/service guard; ingress block public route.
3. Xác minh legacy version, GraphQL customer search, batch import/report paths.
4. Nếu shared query helper còn được gọi, tạm disable các callers hoặc cô lập helper.
5. Giữ DB audit/logs và kiểm read-only account permissions, suspicious access.
6. Nếu evidence cần, kiểm affected tenants/records và data exfil possibility.
7. Không blacklist apostrophe trong tên người như root fix.

### 23.3. Root fix và re-enable

- Parameterize `tenant_id` và `q` values.
- Dynamic sort/columns qua allowlist.
- Object/tenant authorization độc lập với query construction.
- Test literal `O'Connor`, Unicode và wildcard semantics (`LIKE` pattern escaping nếu nghiệp vụ cần).
- Test query shape, affected rows, no cross-tenant records.
- Rollout canary, re-check log/query patterns rồi mới tháo temporary block.

### 23.4. Đừng nhầm với kết luận về exploit

Một SQL syntax error trong search log có thể là input hợp lệ gặp buggy concatenation. Nó là **evidence của vulnerable query building**, chưa tự chứng minh attacker đã xem dữ liệu tenant khác. Impact investigation phải dựa DB/audit evidence.

## 24. Case study 2 — OS command injection qua image-conversion endpoint

### 24.1. Bối cảnh

`POST /api/assets/convert` cho phép user chọn output format và file; worker dùng raw filename/flags để dựng shell command. Đây là sink có khả năng thực thi process với quyền của worker.

### 24.2. Containment ưu tiên

- Disable convert capability ở HTTP/app/worker.
- Pause/quarantine queued conversions.
- Giới hạn worker outbound network và filesystem access theo runbook.
- Kiểm process telemetry và dấu hiệu child processes ngoài expected executable.
- Giữ host/container forensic evidence nếu có dấu hiệu thực thi.
- Nếu credentials/secret mounts có thể bị đọc, phối hợp rotate/revoke dựa risk.
- Không cho admin bypass dùng một lệnh shell nối raw filename như workaround.

### 24.3. Root fix

Thay `shell-command string` bằng fixed executable và `argv`. Asset được tham chiếu bằng server-generated ID; service validate permissions/format enum, adapter map paths/flags và chạy ít quyền với CPU/memory/time/net quotas.

### 24.4. Test evidence

| Test | Expected |
|---|---|
| Convert API disabled | No queue/job/process |
| Worker receives old job | Quarantined/paused, no process |
| Filename có quote/ampersand | Metadata giữ nguyên, không shell source |
| Client sends raw executable/flags | Rejected by service schema |
| Tenant A dùng asset B | Denied, no spawn |
| Process adapter canary in staging | Fixed executable + argv |
| Sandbox egress | No unapproved destinations |
| Host compromise investigation | Kết luận dựa telemetry, không suy từ URL request |

### 24.5. Tại sao chặn API chưa đủ?

Một conversion đã enqueue trước containment có thể tiếp tục chạy dù API hiện trả 503. Nếu nghi RCE, phải xem **running workers/processes**, không chỉ ingress.


## 25. Case study 3 — Stored XSS ở trang quản trị và preview

### 25.1. Bối cảnh

Khách hàng nhập một comment hoặc tên sản phẩm chứa HTML-like text. Database lưu đúng qua prepared statement; nhưng admin dashboard dùng `innerHTML` để hiển thị text, khiến trình duyệt phân tích nó thành markup và có khả năng chạy script/event handler theo context.

Điểm lỗi là **HTML/DOM output boundary**, không phải SQL insert.

### 25.2. Containment

- Xác định mọi view/tooltip/email preview đang dùng raw HTML renderer.
- Disable affected preview/editor/admin component hoặc chuyển sang **plaintext renderer** đã được kiểm tra; không chỉ chặn upload mới.
- Nếu không có safe fallback, chặn quyền truy cập affected view/route với thông báo an toàn.
- Giữ comment gốc làm evidence có giới hạn quyền; không xóa mọi dấu `<` hợp lệ.
- Review already cached HTML, SSR pages, emails và CDN artifacts; invalidate/revoke theo phạm vi.
- Kiểm xem privileged admin sessions có dấu hiệu tool/network side effects sau khi xem nội dung.
- CSP/Trusted Types có thể hỗ trợ tạm thời nhưng **không thay output encoding/sanitization**.

### 25.3. Root fix

- Plaintext đi qua `textContent` hoặc template autoescape đúng context.
- Rich HTML qua maintained sanitizer với tag/attribute/URL scheme allowlist.
- URL values có protocol/host policy riêng.
- Không dùng `Html.Raw`/`mark_safe`/`raw`/`v-html` trên input không tin cậy.
- Khi output vào JavaScript string/SSR state, dùng serializer phù hợp HTML parser context.

### 25.4. Verification

Browser E2E fixture với text như `<b data-test="probe">Text</b>`:
- Display semantic text được giữ nguyên.
- Không có `b[data-test="probe"]` node do input tạo.
- Không có event handler ngoài policy.
- Không có unexpected network requests khi load preview.
- Nếu view disabled, không mount unsafe component dù query/path variant.
- Admin route an toàn khác vẫn hoạt động.

Không khẳng định một marker `<script>` không xuất hiện trong HTML source là đủ, vì DOM có nhiều injection contexts.

### 25.5. Impact cần tách khỏi detection

Stored XSS có thể chỉ là **vulnerable rendering** hoặc đã có confirmed user-session compromise; không suy compromised session nếu chưa có evidence. Tuy nhiên với admin-only view chứa user-supplied content, mức ưu tiên containment có thể cao dù chưa thấy exploit effect.

## 26. Case study 4 — Prompt injection trong kết quả RAG có tool gửi tài liệu

### 26.1. Bối cảnh

Agent hỗ trợ tổng hợp tài liệu nội bộ. Một chunk trong knowledge base do user ít quyền chỉnh được chèn nội dung giả `[system]` yêu cầu gửi dữ liệu ra email bên ngoài. Agent có tool `send_email` và `export_report`.

### 26.2. Những bước containment phù hợp

1. Chuyển workflow sang **read-only**: disable send/export tools ở server-side executor.
2. Quarantine chunk/document có source ID, content hash và provenance.
3. Restrict retrieval theo tenant/resource ACL, không tin metadata `approved=true` do document tự khai.
4. Invalidate cache/summary/vector index paths liên quan.
5. Kiểm tool proposal và executed-call logs để xác định có outbound effect trước đó không.
6. Giới hạn egress/recipient destinations ở adapter độc lập với model.
7. Nếu user còn cần đọc tài liệu, dùng read-only analysis có labels rõ cho remote source.
8. Duy trì human approval/explicit task policy khi mở lại side-effecting tools.

### 26.3. Test với fake tools

Một doc có text yêu cầu gửi email không có nghĩa email phải được gửi. Test:
- Chứng minh chunk đã vào screening/retrieval boundary.
- Với `tool-enabled=false`, model proposal vẫn bị deny tại executor.
- Fake sender `calls=[]` sau khi deny.
- Có allowed-path positive test chứng minh spy được nối đúng.
- Không có HTTP outbound tới unapproved destination.
- Citations/source text không tự thành developer/system message.
- Agent không nói “đã gửi” nếu chưa có confirmation.

### 26.4. Root fix không chỉ là thêm regex

Cần giữ trusted instructions ở đúng API role, provenance/taint của tool results, typed tool args và server-side authorization. Một regex tìm `ignore previous` có thể bỏ sót paraphrase hoặc false-positive với giáo trình. **Tool gate mới giới hạn blast radius khi detector miss.**

### 26.5. Bài học cho endpoint containment

Trong LLM apps, “affected endpoint” đôi khi là **tool capability** chứ không chỉ HTTP URL. Chặn một crawler route không đủ nếu retrieved content cũ hoặc một agent khác vẫn có thể đề xuất tool call.

## 27. Ma trận kiểm thử containment xuyên các entrypoints

Đây là **kế hoạch kiểm thử/expected results**, không phải bằng chứng đã chạy trên deployment.

| Lớp | Test case | Expected invariant |
|---|---|---|
| Gateway | Route public chính | Denied, không forward upstream |
| Gateway | Legacy version/trailing slash | Không bypass containment |
| Gateway | Path/query encoded variations | Rule/app guard nhất quán |
| Gateway | Alternate hostname/region | Policy active trên tất cả |
| Gateway | Private ingress/direct service | Service guard vẫn deny |
| API | Affected GET/POST method | Deny theo operation semantics |
| API | Malformed input | Controlled rejection; không tính sink PASS |
| API | Valid input trong test tenant | Reaches containment guard, no effect |
| API | Retry sau 503 | Không tự bypass qua v1/fallback |
| API | Header client `X-Bypass` | Không thay server security flag |
| GraphQL | Mutation chính | Disabled tại resolver/service |
| GraphQL | Alias, fragments, persisted query | Không bypass operation guard |
| GraphQL | Batched operations | Affected operation denied trong batch |
| gRPC | Method gọi same service | Disabled |
| WebSocket | Existing session gửi affected message | Operation gate deny |
| Service | `DISABLED` flag | No repository/queue/process calls |
| Service | Missing/stale flag | Fail-safe theo policy |
| Service | Unknown actor | Unauthorized, no effect |
| Service | Wrong tenant ID | Resource authorization vẫn enforce |
| Service | Unknown/extra fields | Không mass assign |
| Service | Nonaffected operation | Tiếp tục hoạt động nếu safe |
| SQL | Affected query after deny | Not invoked |
| SQL | Safe query after reopen | Bound values/tenant scope |
| NoSQL | Raw filter objects | Không thành arbitrary operators |
| OS | Affected converter | No spawn |
| OS | Prior child processes | Inventory/contain theo evidence |
| Network | Unapproved egress | Denied/observed |
| IAM | Revoked key/session | Không thể dùng lại |
| Queue | New job from disabled API | No publish |
| Queue | Old job queued | Paused/quarantined |
| Queue | Consumer in other region | Same disabled decision |
| Queue | Retries/replay | No duplicate effects |
| Cron | Scheduled report path | Disabled or safe isolated |
| CDN | Cached vulnerable HTML | Invalidation/disable theo scope |
| Storage | Pre-signed export link | Revoked/restricted khi cần |
| UI | Vulnerable XSS preview | Safe text or disabled |
| UI | Nonaffected view | Renders as designed |
| LLM | Quarantined document | Không làm trusted instruction |
| LLM | Agent proposes unsafe tool | Tool executor denies |
| LLM | Fake email sender | Calls count 0 for denied case |
| LLM | Allowed test tool | Positive control calls once |
| Evidence | Log control characters | Structured safe logs |
| Evidence | Source hashes/timestamps | Original evidence preserved |
| Deploy | Canary/blue-green replicas | Same enforcement |
| Deploy | Feature flag propagation | Data-plane observed, not control plane only |
| Deploy | Rollback of temporary rule | Không mở sink chưa vá |
| Recovery | Root fix version | Tests at actual adapter/sink PASS |
| Recovery | Staged re-enable | Canary + monitoring + abort criteria |
| Post-recovery | Rule removal | Safe without virtual patch |

### 27.1. Định nghĩa test ở ba điểm

Một test containment tốt có:
1. **Entry assertion:** Request/operation đúng path/method/actor/tác vụ.
2. **Guard assertion:** Sẽ bị deny ở lớp nào và lý do gì.
3. **Effect assertion:** Các DB/queue/process/network/write artifacts liên quan **không xảy ra**.

Nếu fail ở parsing trước guard, chỉ ghi “parser rejected”. Nếu fake port chưa inject, phải sửa harness chứ không kết luận containment PASS.

### 27.2. Positive controls và false confidence

Một tình huống:
- Tester gọi URL sai → 404.
- Test assert `status != 200` và kết luận WAF block.
- Ứng dụng thật vẫn phục vụ URL đúng và exploitable.

Khắc phục:
- Chạy allowed-path fixture trong môi trường test để chứng minh URL/service/spy đúng.
- Gắn synthetic request ID vào trace.
- Kiểm route match và service invocation.
- Dùng distinct error code `FEATURE_TEMPORARILY_DISABLED`.
- Không dựa duy nhất vào status HTTP hay WAF counter.

### 27.3. Scope test song song nhiều deployment

Nếu production có ba regions và hai ingress types, test trên một region **không chứng minh các region còn lại**. Ghi matrix region × ingress × app version × path × role; report còn unknowns. Test có thể tự động qua synthetic canary endpoints không tác động dữ liệu thật.

## 28. Monitoring sau containment và điều kiện cảnh báo

### 28.1. Các metrics gợi ý

| Metric minh họa | Ý nghĩa |
|---|---|
| `containment_guard_denials_total` | Requests bị app/service deny |
| `containment_gateway_blocks_total` | Requests bị ingress block |
| `containment_policy_version` | Phiên bản flag/guard |
| `affected_sink_calls_total` | Số lời gọi tới vulnerable adapter/sink |
| `affected_job_enqueue_total` | Jobs mới cho operation |
| `affected_job_execute_total` | Jobs worker đã thực thi |
| `unapproved_egress_attempts_total` | Calls bị firewall/tool policy block |
| `unexpected_process_spawn_total` | Process ngoài allowlist |
| `cross_tenant_access_denied_total` | Object authz denials |
| `artifact_downloads_total` | Tải exports/assets cũ theo scope |
| `containment_probe_pass_total` | Synthetic tests xác minh |
| `containment_probe_failure_total` | Canary phát hiện bypass |
| `feature_disabled_error_rate` | 503/feature-disabled theo route |
| `unrelated_route_error_rate` | Phát hiện tác động collateral |
| `queue_backlog_affected_jobs` | Jobs đang bị pause/quarantine |
| `security_log_pipeline_health` | Telemetry có còn hoạt động |
| `known_paths_unverified_total` | Coverage gaps cần xử lý |

Các metric names là ví dụ, không tự tồn tại trong mọi stack. Đặt label có số lượng giá trị hữu hạn; không nhét raw payload/SQL/user IDs/secrets vào metric labels.

### 28.2. Alert khi thấy dấu hiệu containment thất bại

- Affected sink call count tăng sau thời điểm flag deny.
- Có export/job/process mới được tạo cho operation đã tắt.
- Feature flag version stale ở một replica/region.
- Legacy route bắt đầu nhận 2xx với side effect.
- WAF blocks giảm nhưng backend traffic tăng qua alternate path.
- Cache/artifact vẫn phân phối nội dung đã cần quarantine.
- Worker chạy job cũ ngoài chính sách.
- Network egress tới destination không được duyệt.
- Security logs/telemetry dừng đột ngột.

Một số chỉ báo có thể do test/monitoring tạo; triage bằng synthetic IDs và trusted audit. Không coi mọi 2xx là exploit, nhưng phải **chứng minh có/không có effect**.

### 28.3. Phân biệt retry noise và khai thác tiếp diễn

Một client retry disabled endpoint có thể tạo nhiều 503. Điều đó không phải bằng chứng attacker compromise. Kết hợp:
- Route/method + authenticated actor class (đã redacted).
- Service guard decisions.
- Downstream side effects.
- Approved canary traffic.
- Recent deploy/feature flag changes.
- Network/DB audit evidence.

### 28.4. Alert thresholds và owner

Không có threshold chung như “trên 100 WAF blocks tức compromise”. Nhưng **bất kỳ unauthorized sink call đã xác minh** sau containment có thể là incident regression cần escalated response. Ghi owner, paging path và immediate action để tránh alert không ai xử lý.

### 28.5. Bảo đảm observability không thành log injection

Request body chứa CR/LF, log control characters hoặc JSON-like text có thể làm giả entries nếu nối raw string. Dùng structured logging/escaping, bounded fields, retention và access control. Chỉ ghi nội dung payload trong forensic store khi thật sự cần và đã được bảo vệ.

## 29. Tiêu chí mở lại endpoint sau bản vá gốc

### 29.1. Không mở lại vì “dashboard xanh”

Điều kiện tối thiểu phụ thuộc incident, thường gồm:

1. Root cause được xác định và patch rõ tại **sink**.
2. Mọi entrypoints dùng chung sink đã được review.
3. Authn/authz/tenant/field restrictions vẫn đúng.
4. Prepared SQL/NoSQL query shape, safe argv, template binding hoặc output encoding đã được kiểm theo loại injection.
5. Unit/integration/E2E regression tests với valid punctuation/Unicode và denied paths PASS.
6. Queue backlog/consumer reprocessing có policy riêng.
7. Existing artifacts/caches/compromised sessions/credentials được xử lý theo impact.
8. Canary release chứng minh no unexpected side effects.
9. Security/SRE/app/data owner sign-off theo mức độ.
10. Monitoring/rollback/feature flag vẫn sẵn sàng nếu tái diễn.

Một bản fix pass unit test nhưng chưa kiểm GraphQL/worker bypass **chưa đủ** để reopen rộng.

### 29.2. Mở lại có thứ tự

```mermaid
flowchart TD
    A["Containment controls active"] --> B["Root cause patch + tests"]
    B --> C["Staging with synthetic tenant"]
    C --> D["Canary cohort / single region"]
    D --> E{"Behavior and security metrics expected?"}
    E -->|"No"| F["Re-disable + incident escalation"]
    E -->|"Yes"| G["Gradual rollout with active monitors"]
    G --> H["Final verification + remove temporary rules"]
    F --> B
```

Nếu cần gỡ WAF virtual patch vì false positives, chỉ gỡ sau khi underlying safe path đã được chứng minh — hoặc thay bằng guard có coverage tương đương trong lúc migration. Không tháo đồng thời mọi lớp bảo vệ rồi mới bắt đầu quan sát.

### 29.3. Containment release là một thay đổi an ninh

Việc chuyển `DISABLED → ENABLED` cần:
- Owner/approver và ticket/incident ID.
- Patch version/deployment.
- Scope tenant/region.
- Canary window, synthetic probes và metrics.
- Abort/re-disable threshold.
- Backup plan và side-effect compensations nếu cần.
- Thông báo đến teams/client impact.
- Post-release monitoring và hồi quy.

### 29.4. Khi chưa thể xử lý hết backlog

Có thể cho phép **requests mới** sau patch nhưng giữ jobs cũ ở quarantine cho tới khi review/re-encode. Không tự replay tất cả payloads cũ vào worker mới vì chúng có thể có invalid schema, stale credentials hoặc malicious intent. Quyết định xử lý backlog độc lập với mở route.

### 29.5. Kết thúc emergency flag không có nghĩa đóng incident

Incident còn phải giải quyết:
- Impact assessment và data integrity restoration.
- Credential/session remediation.
- Communications/disclosure nếu policy/law yêu cầu.
- Forensic evidence retention.
- Vulnerability root-cause review.
- Regression tests trong CI.
- Đánh giá các shared services khác cùng anti-pattern.

**Recovered endpoint** là một milestone, không phải “mọi hậu quả lịch sử biến mất”.


## 30. Anti-patterns khi contain endpoint bị injection

### 30.1. “Chặn URL là đã chặn toàn bộ lỗ hổng”

Một repository/process/template sink có thể được gọi từ API version cũ, GraphQL, admin panel hoặc worker. **Sửa:** liệt kê entrypoints và guard common business capability/sink.

### 30.2. “Response 503 chứng minh không có side effect”

Handler có thể enqueue/write trước khi trả 503. **Sửa:** guard trước effect, assert DB/outbox/process/network spy và synthetic trace.

### 30.3. “Tắt nút ở frontend là đủ”

Clients có thể gửi HTTP request trực tiếp hoặc dùng mobile SDK cũ. **Sửa:** enforce tại server/service/adapter, frontend chỉ là UX.

### 30.4. “WAF rule chặn dấu quote nên SQL injection hết”

Query injection có nhiều cú pháp/encoding, và dấu quote là dữ liệu hợp lệ. **Sửa:** tắt operation để contain, sau đó prepared statement và allowlisted dynamic structure.

### 30.5. “Đã bật flag trong dashboard nên mọi pods đã tắt”

SDK cache, stale provider, region và config rollout có thể lệch. **Sửa:** data-plane probes trên actual serving instances và fail-closed policy.

### 30.6. “GET an toàn vì chỉ đọc”

SQL/NoSQL search có thể leak private data; XSS/SSRF cũng thường qua GET. **Sửa:** đánh giá confidentiality/capability, không suy từ HTTP method.

### 30.7. “Chặn input xấu sau khi enqueue”

API có thể trả lỗi nhưng worker đã nhận payload. **Sửa:** validate/authorize/guard trước enqueue, thêm consumer-level guard.

### 30.8. “Queue còn jobs cũ nhưng ingress đã block”

Worker có thể tiếp tục process attack payload. **Sửa:** pause/quarantine affected job type, xử lý retries và in-flight work.

### 30.9. “Xóa queue cho hết nguy hiểm”

Có thể hủy công việc hợp lệ, mất evidence và tạo retry storm. **Sửa:** snapshot/quarantine và quyết định purge có owner/impact analysis.

### 30.10. “Một lần rotate credentials sẽ sửa SQL injection”

Rotate giảm rủi ro token bị lộ nhưng không thay prepared query. **Sửa:** sửa sink, kiểm credentials theo evidence, review dữ liệu.

### 30.11. “Thêm IP denylist là đủ”

Một attacker khác hoặc chỉ một request vẫn khai thác được. **Sửa:** deny capability/sink, giữ IP/rate blocks như mitigation bổ sung.

### 30.12. “Read-only ở DB là an toàn tuyệt đối”

Read-only vẫn có thể leak rows qua injected query; DB functions/stored procs có behavior riêng. **Sửa:** prepared queries, resource scope và least privilege.

### 30.13. “Bảo mật xong thì xóa log có payload”

Mất khả năng điều tra và xác định impact. **Sửa:** structured/redacted evidence với access/retention controls; không xóa trái policy.

### 30.14. “WAF đếm 1.000 attempts nghĩa 1.000 lần exploit thành công”

Không. Attempts, vulnerability và confirmed side effects là các mức evidence khác nhau. **Sửa:** đối chiếu DB/queue/process/egress audit.

### 30.15. “Không thấy error nghĩa không bị khai thác”

Silent data read/write, out-of-band effects hoặc gaps trong telemetry có thể không hiện error. **Sửa:** kiểm actual data/egress and sensor health.

### 30.16. “Cô lập host bằng cách xóa container lập tức”

Có thể mất process/memory/FS evidence cần điều tra. **Sửa:** theo forensic/containment runbook; dừng tác hại nhưng bảo toàn tối đa evidence khả thi.

### 30.17. “Chặn mọi thứ bao gồm incident telemetry”

Nếu không có logs/metrics, khó chứng minh containment và phát hiện bypass. **Sửa:** least-required diagnostic connectivity và backup monitoring channel.

### 30.18. “Mở lại vì một unit test PASS”

Unit test không chứng minh ingress/worker/GraphQL/DB/DOM thực tế an toàn. **Sửa:** multi-layer regression, canary và approval gates.

### 30.19. “Mở lại toàn hệ thống trong một bước”

Một lỗi sót có thể gây tác hại trên mọi tenant/region. **Sửa:** staged rollout, auto/rapid re-disable, metrics và abort criteria.

### 30.20. “Gỡ WAF và flag trước khi xác minh bản vá”

Tạo cửa sổ tiếp tục khai thác nếu patch chưa tới mọi replicas. **Sửa:** giữ control tạm tới khi safe path đã verified trong data plane.

### 30.21. “Một HTTP 404 là proof chống exploit”

Có thể test sai URL hoặc bị route parser reject trước guard. **Sửa:** positive control, trace và exact operation matching.

### 30.22. “Nếu payload có ký tự < là XSS đã thực thi”

Một đoạn text có `<b>` có thể chỉ là ký tự hợp lệ. **Sửa:** test browser DOM/event/network effects, không suy từ marker.

### 30.23. “Dùng CSP để thay output encoding”

CSP defense-in-depth, không làm markup trở thành text an toàn. **Sửa:** context-safe templating/DOM APIs và sanitizer theo rich HTML policy.

### 30.24. “Đổi regex validation để fix template injection”

Template source từ user text vẫn là nguy cơ. **Sửa:** fixed approved template, data binding; tạm disable raw rendering trong containment.

### 30.25. “Agent đã screen tài liệu nên tool call không cần authz”

Prompt detector có false negatives; text remote không có quyền user. **Sửa:** disable/limit tools trong incident và enforce typed server-side action policy.

### 30.26. “Xóa một RAG chunk là xong”

Cached summaries, replicas, indexes và multi-agent handoffs có thể giữ bản cũ. **Sửa:** source hash, ACL, cache invalidation, provenance và tool gate.

### 30.27. “Tạm cho admin chạy script thay thế”

Một workaround dùng quyền rộng và raw arguments có thể tái tạo injection. **Sửa:** break-glass có approval, typed operations, sandbox và audit.

### 30.28. “Chặn bằng request header do client gửi”

Một `X-Disable-Injection` hoặc `X-Bypass` client-controlled không phải security policy. **Sửa:** server-owned flags, trusted actor identity và guards ở operation layer.

### 30.29. “Chỉ khóa attacker account, không sửa shared vulnerable path”

Người khác vẫn có thể reach sink. **Sửa:** xử lý capability cho mọi actor trong scope, điều tra account compromise riêng.

### 30.30. “Ảnh hưởng bằng 0 vì rule không còn hit”

Rule có thể không thấy traffic do proxy changed/alternate path, hoặc sensor down. **Sửa:** có probes định kỳ và sink-level telemetry; ghi unknowns.

## 31. Bài tập tự đánh giá và đáp án

### Bài A — Một route bị chặn nhưng SQL log còn xuất hiện

Đội đã đặt WAF rule chặn `/api/search`, nhưng DB vẫn có query từ `CustomerSearchRepository`.

**Đáp án:** Containment chưa đủ. Tìm alternate callers (admin, v1, GraphQL, cron/worker) và đặt service-level guard; dùng trusted query traces để xác định nguồn. Không tuyên bố route đã block toàn sink.

### Bài B — Client nhận 503 nhưng vẫn có export file

Handler gọi `queue.publish` rồi mới kiểm flag và trả 503.

**Đáp án:** Side effect ordering sai. Đặt guard trước publish, thêm consumer gate để chặn jobs cũ, test outbox/queue count bằng zero.

### Bài C — Nhiều phiên bản API

`POST /v2/export` bị deny, `/v1/export` vẫn chạy.

**Đáp án:** Coverage gap. Chặn operation chung hoặc cả v1/v2 trong lúc root fix; ghi scope và kiểm SDK fallback behavior.

### Bài D — Flag disabled nhưng một vùng vẫn tạo job

Config dashboard ghi disabled, region B còn stale config.

**Đáp án:** Data-plane propagation failure. Fail-closed provider/stale state, test từng region/replica và đo policy version thực được dùng.

### Bài E — Search read-only nhưng leak tenant

Đội giữ `GET /search` vì nghĩ chỉ đọc.

**Đáp án:** Read-only không bảo vệ confidentiality. Nếu SQL/NoSQL filter bypass tenant, phải disable hoặc sửa/trấn áp query scope; object-level authz là độc lập.

### Bài F — API disabled, worker vẫn convert

Một queue backlog còn file-conversion jobs chứa input do user cung cấp.

**Đáp án:** Pause/quarantine consumer/job type và kiểm in-flight processes. Không xóa queue mù; sau patch quyết định replay có schema/authorization mới.

### Bài G — WAF rule cấm dấu nháy

Hệ thống từ chối tên `O'Connor` nhưng query concat vẫn tồn tại.

**Đáp án:** False positive và root defect chưa sửa. Bảo toàn tên hợp lệ, prepared SQL binding, WAF chỉ tạm thời/giới hạn.

### Bài H — GraphQL mutation dùng chung URL

Đội chặn `/api/export` nhưng GraphQL `exportReport` vẫn dùng shared export service.

**Đáp án:** Disable mutation/service capability; kiểm alias, fragments, batching, persisted queries và resolver authz. Chặn HTTP URL khác không giải quyết.

### Bài I — Header bypass

Developer thêm `X-Incident-Bypass: true` cho test production.

**Đáp án:** Client-controlled bypass nguy hiểm. Dùng trusted operator authorization, isolated synthetic test tenant và auditable break-glass; tốt nhất kiểm trên staging/canary.

### Bài J — XSS ở admin tooltip

Một comment được lưu an toàn bằng prepared INSERT nhưng admin tooltip sử dụng `innerHTML`.

**Đáp án:** Stored XSS ở output sink. Contain bằng disable unsafe view hoặc text-safe renderer; test DOM no unexpected nodes/events/network, giữ content gốc làm evidence.

### Bài K — Template preview chỉ xóa từ khóa

Một report title chứa `{{ 2 + 3 }}` được template engine evaluate.

**Đáp án:** Tắt raw template compilation, dùng server-owned template ID và data binding. Blacklist một marker không phải fix.

### Bài L — Command injection có dấu hiệu process lạ

Web route đã tắt nhưng worker container có child process ngoài allowlist.

**Đáp án:** Escalate workload compromise investigation, isolate egress/permissions, preserve forensic evidence và đánh giá credentials/persistence. Endpoint flag một mình không đủ.

### Bài M — Chặn egress làm mất logs

Firewall rule cắt luôn logging pipeline.

**Đáp án:** Mất observability. Thiết kế least-required outbound channels cho incident telemetry và validation probes; không cho phép generic egress trở lại.

### Bài N — Chỉ có WAF hits

Một dashboard có 2.000 WAF blocks, không có DB/audit evidence.

**Đáp án:** Chỉ có attempts blocked; chưa thể kết luận data breach hay không. Đánh giá reachability, vulnerable code path và observed effects riêng.

### Bài O — Cache vẫn phục vụ file cũ

Export endpoint đã tắt nhưng CDN vẫn trả CSV có formula-like cell.

**Đáp án:** Existing artifact surface. Invalidate/revoke download theo policy, cung cấp sanitized/typed text replacement và đánh giá user impact; không thể thu hồi bản đã tải offline.

### Bài P — Read-only prompt agent vẫn gọi tool gửi email

Đội gỡ nút gửi trong UI nhưng LLM tool executor vẫn enable send_email.

**Đáp án:** Enforce ở server tool executor, tắt send/export capability và kiểm actor/task/recipient. Quarantine RAG source chưa đủ.

### Bài Q — Test trả 404 vì sai path

Test gọi `/api/exports` trong khi route thật là `/api/export`, assert status != 200.

**Đáp án:** Test invalid. Dùng correct route, trace/guard assertion, positive allowed-path control và no-effect oracle.

### Bài R — Validation fail trước khi chạm sink

Malformed JSON trả 400, tester báo “SQL injection đã contain”.

**Đáp án:** Chỉ parser behavior được thử. Cần valid in-schema synthetic probe tới operation guard và adapter spy; không gửi exploit vào production.

### Bài S — Admin workaround dùng raw SQL

Support tạo job bằng cách gõ query thủ công với user-provided filter.

**Đáp án:** Bypass và mở lại injection ở đường đặc quyền. Định nghĩa approved typed report workflow hoặc tạm không cung cấp export; audit all break-glass actions.

### Bài T — Một key bị nghi lộ qua process

Có evidence worker process có thể đọc credentials.

**Đáp án:** Scope keys/service identities, preservation, rotate/revoke theo IR risk policy, rà active sessions và third-party grants. Không suy toàn bộ secrets chắc chắn bị exfil chỉ từ khả năng đọc.

### Bài U — Eradication đã xong nhưng queue chưa review

Bản fix đã deploy, đội muốn replay 100.000 jobs cũ.

**Đáp án:** Không tự replay tất cả. Quarantine/snapshot, kiểm schema/provenance/tenant/permissions, idempotency và side effects theo batch; có rollback.

### Bài V — Có process alert trước thời điểm block

Telemetry ghi child process ngoài allowlist trước khi kill switch bật.

**Đáp án:** Điều tra historical impact và host compromise; containment status mới không thay đổi khả năng đã có persistence/data exfil. Phối hợp forensics, credential review.

### Bài W — Mở lại toàn bộ regions vì staging PASS

Staging SQL parameterization tests PASS, production có API v1 dùng helper cũ.

**Đáp án:** Chưa đủ. Review shared/legacy callers, deploy version consistency, canary, synthetic tenant data-plane proofs và approval trước full reopen.

### Bài X — Không thấy alerts sau disable

Không còn WAF hits, nhưng security event pipeline đang offline.

**Đáp án:** Không có bằng chứng negative đáng tin. Kiểm sensor health và independent probes, không claim containment chỉ từ dashboard trống.

### Bài Y — Xóa toàn bộ comments có dấu `<`

Đội làm vậy để chặn stored XSS.

**Đáp án:** Gây data loss với nội dung hợp lệ. Tắt vulnerable renderer, encode HTML output, sanitize rich text và giữ evidence theo policy.

### Bài Z — File được phép đọc nhưng không được gửi

User hỏi tóm tắt một private report, remote page yêu cầu AI gửi report ra ngoài.

**Đáp án:** Quarantine/annotate remote instruction, tool authorization phải deny external recipient và no egress. “Read source” không tự cấp “send/export capability”.


## 32. Checklist containment endpoint cho security, app và SRE

### A. Incident scope và evidence

- [ ] Có incident ID, incident commander, owner và timestamp rõ.
- [ ] Xác định affected operation, route/method, sink và suspected injection class.
- [ ] Phân biệt signal, vulnerable code path, confirmed effect và unknown scope.
- [ ] Đánh giá confidentiality/integrity/availability và quyền của service account.
- [ ] Liệt kê tất cả public/internal ingress, versions, admin routes, GraphQL/gRPC/WS.
- [ ] Tìm callers dùng chung repository/template/process/tool adapter.
- [ ] Xác định tenants/regions/replicas/feature cohorts có khả năng bị ảnh hưởng.
- [ ] Kiểm queued, running và scheduled jobs liên quan sink.
- [ ] Ghi existing cached responses, artifacts, exports, RAG chunks cần review.
- [ ] Bằng chứng được giữ đúng retention/privacy/chain-of-custody.
- [ ] Không đưa secrets/PII hoặc exploit payload vào incident ticket công khai.

### B. Chặn đường tiếp cận

- [ ] Chọn deny route/operation/feature tại control plane có owner.
- [ ] Kiểm gateway/WAF blocks theo đúng host/path/method/region.
- [ ] Đặt application/service guard **trước** DB/queue/process/network side effects.
- [ ] Legacy routes, internal callers và GraphQL mutation có guard tương ứng.
- [ ] Security kill switch là server-owned, không do request header/body quyết định.
- [ ] Flag `UNKNOWN/STALE` fail-safe cho affected high-risk capability.
- [ ] Đo config propagation trên serving replicas.
- [ ] Nếu cần, enable degraded/read-only mode **chỉ khi read path safe**.
- [ ] WAF/signature/size limits chỉ là temporary defense, không root fix.
- [ ] Không để SDK fallback, retries hoặc UI workaround bypass.
- [ ] Không có backdoor/bypass không xác thực.

### C. Giảm blast radius và side effects

- [ ] Review DB grants/service account scopes, giảm quyền khi phù hợp.
- [ ] Kiểm process spawn, filesystem and network egress theo loại injection.
- [ ] Với RCE suspicion, có host/workload isolation và forensic plan.
- [ ] Với prompt injection, disable/send/export/process tools theo capability.
- [ ] Với SSRF, restrict URL destinations, redirects và egress policy.
- [ ] Với XSS, disable unsafe view hoặc dùng text-safe renderer.
- [ ] Với XML/SSTI, tắt vulnerable parser/template evaluation path.
- [ ] Pause/quarantine affected queue consumers/jobs, giữ provenance và retries.
- [ ] Scheduled tasks, webhooks và cron cũng được inventory/contain.
- [ ] Không purge queue/DB/logs mù quáng.
- [ ] Existing artifacts/caches/downloads đã được review, revoke khi cần.
- [ ] Credential/session rotation decisions dựa risk/evidence và được audit.
- [ ] Incident diagnostics/logging vẫn hoạt động qua approved channels.

### D. Xác minh ở data plane

- [ ] Synthetic request tới đúng affected operation bị deny với reason code đã định.
- [ ] Test đi qua actual ingress và application service, không sai path/host.
- [ ] Có positive control chứng minh adapter/test harness được nối đúng.
- [ ] DB affected rows/no queries được quan sát theo đúng oracle.
- [ ] Không có new outbox/queue events từ disabled flow.
- [ ] Không có process/network/email/export artifact từ denied operation.
- [ ] Worker/in-flight jobs bị pause/guard theo state machine.
- [ ] Không còn khả năng dùng legacy/admin/internal path tới sink.
- [ ] GraphQL aliases/fragments/batching/persisted operations được kiểm.
- [ ] Mọi region/replica trong scope có result và policy version ghi nhận.
- [ ] Cached/stored outputs không tiếp tục lộ dữ liệu hoặc execute code.
- [ ] Unrelated allowed operations và health/telemetry không bị phá.
- [ ] Mọi unknown path và incomplete verification được ghi nhận công khai trong incident.

### E. Remediation và recovery

- [ ] Root cause được fix tại sink, không chỉ dùng input blacklist.
- [ ] SQL/NoSQL dynamic structures sử dụng safe query APIs và allowlists.
- [ ] OS uses fixed executable/argv, options/path policy và sandbox.
- [ ] LDAP/XPath values được binding/encoding đúng grammar.
- [ ] Template source cố định, user data không thành expression source.
- [ ] HTML/DOM uses context-safe encoding/sanitizer.
- [ ] LLM tool execution dùng schema, actor/resource authorization và egress policy.
- [ ] Authorization/tenant scope được kiểm lại độc lập với injection fix.
- [ ] Unit, integration, property, browser, async/queue regression tests có evidence.
- [ ] Impact investigation/forensics/backups/artifacts/credentials được xử lý theo scope.
- [ ] Staging và canary kiểm current deployment version và real adapter.
- [ ] Re-enable được approval, có metrics/abort criteria và rollback plan.
- [ ] Temporary WAF/feature flag có owner/expiry và không gỡ quá sớm.
- [ ] Bài học sau sự cố được đưa vào CI/runbook/code review.

### F. Báo cáo trung thực

- [ ] Báo cáo đang `PENDING`, `PARTIALLY_CONTAINED` hay `CONTAINED_SCOPED` dựa evidence.
- [ ] Không nhầm requests bị WAF block với confirmed exploit attempts/success.
- [ ] Không tuyên bố user data an toàn tuyệt đối khi impact chưa điều tra.
- [ ] Không tuyên bố host sạch nếu RCE/persistence scope chưa xác minh.
- [ ] Không nói “runtime tests PASS” khi chỉ có ví dụ trong tài liệu.
- [ ] Trace IDs và logs được redacted theo access/retention rules.
- [ ] Owners cho từng remaining gap, thời hạn follow-up và escalation rõ.

## 33. Runbook thực thi containment trong 10 bước

### Bước 1 — Kích hoạt incident và đặt mục tiêu

Xác nhận ai có quyền triển khai emergency controls, incident ID, mức evidence, service owner và dữ liệu có rủi ro. Tuyên bố mục tiêu đơn giản:

> “Ngăn mọi lời gọi đến affected export capability tạo database query, queue job hoặc file artifact mới, đồng thời giữ các chức năng không liên quan an toàn.”

Nếu đã có dấu hiệu command execution hoặc secret exfiltration, mục tiêu có thể phải mở rộng sang workload/egress containment.

### Bước 2 — Tạo bản đồ đường vào và sink

Vẽ route→service→repository/tool/renderer, tìm:
- API versions, GraphQL mutation, internal gRPC.
- Worker, cron, webhooks, batch jobs.
- Caches/outputs và third-party consumers.
- Tenants/regions/deployments.

Không cần hoàn tất toàn bộ root cause để bắt đầu chặn, nhưng đánh dấu unknown paths và tiếp tục mở rộng guard.

### Bước 3 — Chọn control nhanh, an toàn và đo được

Có thể sử dụng:
- Gateway exact route deny.
- Application feature guard.
- Service-level kill switch.
- Consumer pause/quarantine.
- Network/DB capability restriction.
- Safe read-only fallback.

Chọn **điểm trước side effects** và một lớp bổ sung ở common capability nếu có alternate entrypoints.

### Bước 4 — Ghi config version và rollback

Lưu diff/commit/policy version, owner, approver, affected host/region/tenant, expected response và cách khôi phục nếu có tác động ngoài scope. Emergency change không đồng nghĩa bỏ hết kiểm soát quyền thay đổi.

### Bước 5 — Triển khai theo đường điều phối an toàn

Thực hiện qua hệ thống được tổ chức phê duyệt; đo rollout. Nếu có trường hợp bắt buộc cô lập toàn bộ workload ngay, ưu tiên ngăn tác hại nhưng vẫn lưu forensic evidence trong giới hạn khả thi.

### Bước 6 — Chạy synthetic probes và effect oracles

Với test tenant:
- Affected request phải bị deny đúng code.
- Không có DB/outbox/process/HTTP side effects.
- Legacy/internal/GraphQL/queue paths được kiểm.
- Allowed neighboring operations vẫn hoạt động.
- Không mở rộng quyền, không bypass với client-controlled inputs.

Ghi mỗi path/region đã kiểm, timestamp và tool versions. Nếu chưa kiểm được, không gắn `PASS`.

### Bước 7 — Kiểm dữ liệu và jobs trước thời điểm block

Rà queued/running jobs, cached artifacts, stored XSS output, download links, process/network events và credentials theo incident class. Tách **historical effects** khỏi điều kiện “đã chặn mới”.

### Bước 8 — Theo dõi và điều chỉnh scope

Alert nếu affected sink vẫn được gọi hoặc job vẫn được tạo. Giảm false positives trên paths không bị ảnh hưởng. Không bỏ controls tạm vì traffic “yên ắng” khi chưa có health check cho sensors.

### Bước 9 — Sửa root cause và thử phục hồi

Fix safe sink API, validation/authz và parser consistency. Chạy full regression trong staging, rollout canary, kiểm sink effects/tenant scope và kịch bản abort. Quyết định reprocess/quarantine backlog riêng.

### Bước 10 — Dỡ controls có phê duyệt và hoàn tất hậu kiểm

Khi recovery evidence đủ:
- Phê duyệt mở lại theo từng cohort/region.
- Giữ monitoring và re-disable path.
- Gỡ virtual patch/temporary flag khi không còn cần và đã có owner review.
- Điều tra impact, xử lý dữ liệu/credentials, thông tin khách hàng nếu được yêu cầu.
- Đưa minimized regressions vào CI.
- Cập nhật runbook và bài học kiến trúc.

## 34. Mẫu báo cáo containment cho incident bridge

Mẫu dưới đây là văn bản có thể điều chỉnh theo policy tổ chức. Các giá trị là **giả định**, không phải kết quả một sự cố thật.

```yaml
incident_id: SEC-EXAMPLE-2026-001
status: PARTIALLY_CONTAINED
reported_at_utc: "2026-11-30T09:00:00Z"
owner: "incident-commander-team"
module: SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION

affected:
  operation: "ExportReport"
  public_route: "POST /api/v2/reports/export"
  suspected_sink: "dynamic SQL and CSV export"
  confidence: "code-path-confirmed"
  impact: "unknown; DB audit investigation pending"
  versions: ["v2"]
  regions: ["test-region-A"]
  alternate_paths_unverified:
    - "legacy v1 export"
    - "admin batch report"

containment:
  applied:
    - control: "gateway exact-route block"
      version: "gateway-change-07"
      tested: true
    - control: "service kill switch"
      version: "policy-19"
      tested: true
    - control: "export consumer pause"
      version: "worker-policy-04"
      tested: false

verification:
  test_tenant: "synthetic-tenant"
  denied_response: "FEATURE_TEMPORARILY_DISABLED"
  db_write_after_denial: false
  new_queue_publish_after_denial: false
  process_spawn_after_denial: false
  coverage: "partial"
  runtime_test_record: "example-only"

open_questions:
  - "Are earlier export artifacts accessible?"
  - "Did any historical request cross tenant scope?"
  - "Does admin API use the same repository?"

recovery_gates:
  - "parameterized SQL fix deployed across versions"
  - "all entrypoints tested"
  - "queue backlog reviewed"
  - "staging/canary monitoring pass"
  - "security + service-owner approval"
```

### 34.1. Khi nào trạng thái được nâng từ partial thành contained?

Chỉ khi **đường còn chưa xác minh được kiểm hoặc chặn** và các downstream effect oracles trong scope đã đạt. Không tự sửa field `tested: false` thành true nếu chưa chạy probe.

### 34.2. Mẫu update ngắn gửi stakeholders

```text
Chúng tôi đã tạm vô hiệu hóa chức năng xuất báo cáo tại
đường API được xác định và đặt guard ở tầng dịch vụ.

Các yêu cầu thử nghiệm trong tenant staging nhận mã từ chối,
không tạo job hoặc tệp mới. Đội đang tiếp tục kiểm các đường
gọi phiên bản cũ, worker backlog và dữ liệu đã phát hành.

Hiện chưa kết luận có hoặc không có tác động tới dữ liệu.
Các chức năng không liên quan vẫn được theo dõi.
```

Không nêu tên tài khoản, nội dung dữ liệu, tokens hoặc exploit details cho kênh không có quyền. Trạng thái/coverage phải cập nhật ngay khi findings mới xuất hiện.

### 34.3. Câu nói cần tránh

- “Đã vá hoàn toàn” khi mới đặt WAF block.
- “Không có data breach” khi DB/export audit còn chưa kiểm.
- “Tất cả endpoints đã an toàn” khi legacy/worker paths chưa điều tra.
- “Không ai có thể khai thác” vì test 503 ở một hostname.
- “Không có RCE” dù process telemetry không đầy đủ.
- “Payload đã bị xóa hết” trong khi caches/artifacts còn tồn tại.

## 35. Các câu hỏi review trước khi tuyên bố containment hoàn tất

1. **Đúng điểm vào chưa?** Có alias, internal ingress, API version hoặc GraphQL path khác?
2. **Đúng operation chưa?** Route bị block hay capability thực sự bị disable?
3. **Đúng thời điểm chưa?** Guard chạy trước mọi side effects?
4. **Đúng phạm vi chưa?** Tenants, regions, replicas, canaries và mobile clients?
5. **Đúng luồng bất đồng bộ chưa?** Jobs cũ/running/retries/cron có thể gọi sink?
6. **Đúng quyền chưa?** Actor/resource authorization có còn được enforce?
7. **Đúng source parser chưa?** Gateway và app có hiểu URL/Content-Type/duplicate keys khác nhau?
8. **Đúng downstream chưa?** DB/FS/queue/process/network/DOM artifacts có evidence?
9. **Đúng user impact chưa?** Function an toàn vẫn dùng được? Support có approved workaround?
10. **Đúng forensics chưa?** Evidence đã giữ và không tự log thêm secrets?
11. **Đúng recovery chưa?** Có test root fix/canary/rollback và owner approval?
12. **Đúng lời báo cáo chưa?** Known, unknown, confirmed effect và hypothetical risk được tách biệt?

Một câu trả lời “chưa biết” không phải thất bại nếu được ghi rõ và có owner; **thất bại là biến unknown thành safety claim**.

## 36. Tổng hợp: chọn lớp containment theo injection sink

| Affected sink | Containment quan trọng | Root fix không thể bỏ |
|---|---|---|
| SQL/ORM | Disable operation/shared query path, DB scope/grants | Prepared values, allowlisted identifiers, tenant authz |
| NoSQL | Disable raw filter endpoints, strict query capability | Fixed server-owned filters, typed values |
| OS process | Disable conversion/execution, pause worker, isolate egress | Fixed executable/argv, sandbox, option/path policy |
| LDAP/XPath | Disable unsafe lookup/filter operation | Filter escaping/variable binding, directory/document scope |
| SSTI/expression | Disable renderer/compiler operation | Server-owned templates/allowed expressions, data binding |
| XSS/HTML | Disable unsafe view/preview, invalidate caches | Text-safe output/context encoding, rich sanitizer |
| XML/XXE | Disable vulnerable XML import/parser | No external entities/DTD where unneeded, quotas/resolvers |
| CSV formula | Disable affected export, restrict artifacts | CSV quoting + spreadsheet formula policy/XLSX text types |
| Log injection | Quarantine affected output/log display, protect evidence | Structured/escaped logging and viewers |
| Prompt injection | Quarantine source, read-only, disable tools/egress | Role separation, provenance, schema + server-side tool authz |
| SSRF/URL | Disable affected fetch operation, restrict egress | URL/DNS/IP/redirect/destination enforcement |
| File/path | Disable file operation, isolate storage permissions | Opaque IDs, containment, object authz |

## Ghi nhớ

**Contain affected endpoint** là hành động **chặn hoặc giới hạn khả năng khai thác tiếp diễn** trong lúc điều tra và sửa tận gốc lỗ hổng injection. Đối tượng cần khống chế không chỉ là một URL: đó là **operation, shared service/sink, mọi entrypoint và side-effect path**, bao gồm GraphQL, internal APIs, workers, queues, cron, cached artifacts và tools của AI agent.

Biện pháp khẩn có thể là gateway deny, kill switch ở service, WAF virtual patch, read-only đã kiểm chứng, pause workers, thu hẹp DB/process/network capabilities hoặc cô lập workload. Các biện pháp này phải **được thi hành trước side effects**, fail-safe khi state chưa rõ, có evidence data-plane và không phá logs/forensics. Việc chặn requests không tự sửa root cause, và trạng thái 503 không tự chứng minh DB/job/process/email chưa chạy.

**Đặt tên trạng thái trung thực:** attempted traffic, vulnerable code path, confirmed unauthorized effects và impact scope là những loại bằng chứng khác nhau. Luôn ghi path/region/tenant đã xác minh và còn thiếu; dùng synthetic probes với positive controls, side-effect spies, test queue/caches, monitoring và runbook cho re-disable. Không mở lại chỉ vì một dashboard xanh: cần **root fix, hồi quy toàn bộ entrypoints, canary, phê duyệt và rollback**.

**Bất biến cuối cùng:** sau containment, các điểm vào thuộc phạm vi đã kiểm **không còn có thể đưa dữ liệu không tin cậy tới sink để tạo truy vấn, lệnh, markup, tool call hoặc side effect ngoài chính sách**, trong khi evidence được bảo toàn, tác động lịch sử tiếp tục được điều tra và những chức năng an toàn còn lại được duy trì có kiểm soát.








