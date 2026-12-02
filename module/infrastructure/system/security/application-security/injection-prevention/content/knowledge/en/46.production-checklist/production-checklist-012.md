# Đã có runbook xử lý: checklist production cho sự cố injection và hành động phản ứng an toàn

## 1. “Đã có runbook xử lý” có nghĩa gì trước production?

Một **runbook xử lý sự cố** là tài liệu vận hành chỉ rõ **khi nào kích hoạt, ai được quyết định, kiểm tra tín hiệu nào, thực hiện thao tác nào, điều kiện dừng và cách xác minh kết quả**. Với lỗ hổng injection, runbook phải giúp đội trực ứng phó khi dữ liệu không tin cậy bị ứng dụng, trình thông dịch hoặc hệ thống tác nhân diễn giải như **SQL/NoSQL, lệnh hệ điều hành, bộ lọc LDAP/XPath, template/expression, HTML/JavaScript hoặc chỉ dẫn gọi công cụ**.

Trong checklist production, mục **“Đã có runbook xử lý”** chỉ được đánh dấu hoàn tất nếu runbook không dừng ở câu “báo đội security”. Nó phải có **quy trình khả thi trên môi trường đang chạy**, người chịu trách nhiệm và bằng chứng đã được kiểm tra/diễn tập. Một tài liệu lỗi thời, không ai có quyền thao tác, hoặc chỉ chứa lệnh nguy hiểm không có guardrail **không đủ để PASS**.

Bài thuộc chương **“Checklist production”** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Mô-đun học về injection do đầu vào chưa tin cậy đi qua trust boundary và trở thành cú pháp/thao tác có quyền, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; những biện pháp như **tham số hóa, output encoding và kiểm thử theo ngữ cảnh** là hướng vá nguyên nhân. Runbook tập trung vào **xác định vấn đề, giảm tác hại, thu thập chứng cứ, khôi phục, triển khai bản vá, theo dõi và ngăn tái diễn**.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xây dựng runbook có **trigger, owner, quyền thao tác, decision tree, bước thực thi và hậu kiểm**.
2. Phân biệt finding, suspicious activity, confirmed vulnerable path, confirmed incident và impact investigation.
3. Xác định severity dựa trên attacker control, reachability, privilege, dữ liệu và evidence thay vì chỉ một từ khóa.
4. Thực hiện containment không phá hỏng chứng cứ, không vô tình gây data loss hoặc khóa tenant vô tội.
5. Chọn hành động riêng theo SQL/NoSQL, shell, SSTI/XSS, prompt injection và các sink khác.
6. Thiết kế patch với safe APIs và regression tests có thể quan sát **no unauthorized side effects**.
7. Quản lý worker, queue, retry, stored/second-order input, credentials, network egress và multi-tenant blast radius.
8. Áp dụng canary/rollout/rollback mà không khôi phục phiên bản có lỗ hổng.
9. Ghi status, timeline, communication và bằng chứng theo cách an toàn cho dữ liệu nhạy cảm.
10. Diễn tập runbook để xác minh trực vận hành thực sự có thể dùng trước production.

### 1.2. Runbook không phải công cụ thay thế code an toàn

Rate limiting, WAF, chặn endpoint hoặc thu hồi token có thể làm giảm tác động, nhưng **một yêu cầu injection vẫn có thể nguy hiểm nếu sink còn nối dữ liệu thành cú pháp**. Root-cause fix cần đúng API: prepared queries, typed DSL, fixed process argv, trusted template source, DOM text APIs, contextual encoding và tool authorization.

### 1.3. Một lời xác nhận có thể kiểm toán

Nên viết:

> “Runbook `IR-INJECTION-01` đã có chủ sở hữu và người thay thế; phiên bản được review phù hợp với API/worker hiện tại; trigger từ cảnh báo và báo cáo bảo mật đều định tuyến được đến on-call; các bước tạm dừng export, bảo toàn audit evidence và khôi phục an toàn đã được diễn tập trên staging; điều kiện PASS/BLOCKED của bản vá có test cụ thể.”

Không chỉ viết “Runbook: có”.

## 2. Phân biệt runbook, playbook, incident plan và tài liệu điều tra

Những tài liệu này liên quan nhưng chức năng khác nhau:

| Tài liệu | Mục tiêu | Nội dung cốt lõi |
| --- | --- | --- |
| Incident response policy/plan | Định nghĩa tổ chức và trách nhiệm | Mức độ, escalation, quyền quyết định |
| Playbook injection | Chiến lược cho một loại sự cố | Triage, containment classes, impact logic |
| Runbook operation | Làm được một thao tác cụ thể | Preconditions, steps, verification, undo |
| Alert specification | Phát hiện và định tuyến tín hiệu | Signal, threshold, owner, false positives |
| Change/release plan | Triển khai bản vá | Build evidence, canary, rollback |
| Recovery procedure | Sửa hậu quả | Backup, transaction, data owner, audit |
| Post-incident report | Học từ sự cố | Timeline, nguyên nhân, action items |

**Một hệ thống tốt có thể liên kết tất cả**, nhưng tên gọi không quan trọng bằng việc on-call biết từ alert tới đúng quyết định và thao tác an toàn.

### 2.1. Thủ tục “chạy được” cần có đủ thành phần

Mỗi bước phải nói **thực hiện trên đâu**, cần quyền nào, tác động gì, expected outcome và cách dừng. Ví dụ “pause queue” phải nêu queue/worker class đúng, ai có quyền pause, backlog được giữ ở đâu và điều kiện resume; không đưa một lệnh shell chung chung để copy lên mọi môi trường.

### 2.2. Runbook và automation

Automation có thể giúp thực thi thao tác lặp lại, nhưng cần phân quyền, logging, confirmation cho destructive actions và safe defaults. Không để một alert hoặc LLM output tự động chạy privileged command không có policy kiểm soát.

### 2.3. Runbook là tài liệu sống

Một runbook đúng khi dùng database driver phiên bản cũ có thể sai sau khi migration, thay cloud region hoặc thêm agent tools. Cần owner, version và trigger review khi kiến trúc thay đổi.

## 3. Điều kiện PASS tối thiểu cho production

Một checklist entry **“Đã có runbook xử lý”** thường cần đủ bảy trụ cột:

| Trụ cột | Bằng chứng mong đợi |
| --- | --- |
| Phạm vi | Liệt kê services/endpoints, sinks, tenants, queues, dependencies |
| Phát hiện | Alerts/reporting intake; người nhận 24/7 hoặc quy trình phù hợp |
| Điều phối | Incident commander, service owner, AppSec, SRE, backup |
| Thao tác | Containment có guardrails, approval, verify và undo |
| Bằng chứng | Thu thập logs/versions/audit tối thiểu, có quyền truy cập |
| Phục hồi | Patch/test/canary/rollback/queue/data/credential strategy |
| Kiểm nghiệm | Tabletop hoặc staging drill với kết quả và action items |

### 3.1. PASS không đòi đoán trước mọi vụ tấn công

Một runbook không thể dự đoán mọi payload hoặc vendor outage. Nó cần **quy tắc quyết định an toàn** cho điều chưa biết: escalation, tạm ngừng thao tác có quyền, không làm hỏng evidence và không tự chạy probe nguy hiểm trên production.

### 3.2. Phân biệt nội dung bắt buộc và phụ thuộc feature

Nếu service không dùng LDAP/XPath, có thể ghi N/A có lý do. Nếu service có LLM tool execution nhưng runbook không đề cập tool permissions/egress/approvals, đó là **lỗ hổng phạm vi**, không được bỏ qua.

### 3.3. Nguồn sự thật hiện hành

Có một đường dẫn ổn định đến tài liệu đang có hiệu lực, owner, môi trường/phiên bản áp dụng và người phụ trách cập nhật. Không để on-call phải tìm giữa nhiều bản copy không rõ hiệu lực.

## 4. Mẫu cấu trúc runbook theo từng bước

Một cấu trúc thực dụng:

~~~text
Runbook ID and title:
Supported service/environment/release:
Version, last reviewed, document owner:
On-call, backup, incident commander, contacts:
Entry criteria / triggering alert:
Severity guidance and escalation:
Known safe prerequisites and access:
Affected endpoints, workers, queues and data stores:
Trust boundaries and suspected injection sinks:
1. Verify signal and scope
2. Preserve evidence
3. Select and apply containment
4. Verify containment
5. Investigate impact
6. Design and test root-cause fix
7. Deploy under approved controls
8. Verify all instances/consumers
9. Recover data/credentials/queues if required
10. Monitor and close when criteria pass
Rollback / safer fallback:
Communication / audit / notification:
Drill date and results:
Open questions / exceptions:
~~~

Mẫu này là **khung nội dung**, không phải yêu cầu sinh những file phụ. Từng tổ chức có thể dùng ticket, wiki, on-call portal hoặc runbook registry.

### 4.1. Thiết kế câu lệnh an toàn

Nếu runbook có command thực thi, phải có các bước **kiểm cluster/context/namespace/resource trước**, điều kiện xác nhận đúng target, owner approval cho thao tác hủy, ghi output đã redact và lệnh/điều kiện phục hồi. Ưu tiên API quản trị theo phân quyền thay vì raw shell tùy ý.

### 4.2. Preconditions và abort conditions

Bước cô lập DB có thể không được thực hiện nếu replica đang failover hoặc ảnh hưởng một workflow thiết yếu ngoài scope. Runbook phải cho phép **dừng và escalate**, không buộc on-call thực thi bằng mọi giá.

## 5. Vai trò và trách nhiệm (RACI thực dụng)

| Vai trò | Trách nhiệm chính | Không nên tự làm khi chưa có approval |
| --- | --- | --- |
| Incident commander (IC) | Xác định mức độ, ưu tiên, quyết định cuối, timeline | Tự sửa DB nếu không có quyền/đội sở hữu |
| On-call service owner | Xác minh code path, endpoints, patch | Tự tuyên bố impact không có khi thiếu evidence |
| AppSec/security responder | Đánh giá sink/trust boundary, hướng containment/test | Lấy dữ liệu khách hàng ngoài scope điều tra |
| SRE/platform | Gateway/ingress, deployments, rollback, metrics | Rollback về image vulnerable mặc định |
| Database/data owner | Grants, audit, query scope, restore/reconcile | Chạy bulk data repair không backup/approval |
| IAM/security operations | Service identities, secrets, egress | Xoay token thiếu kế hoạch khiến hệ thống phụ sập |
| Frontend/client owner | DOM, output encoding, SDK compatibility | Coi server patch đã xóa XSS ở mọi client |
| LLM/agent owner | Tool registry, model context, approvals | Dựa vào system prompt thay tool authorization |
| Product/support/comms | Legitimate user impact, notifications | Công bố chưa xác nhận có exfiltration |
| Legal/privacy/compliance | Nghĩa vụ theo dữ liệu/quy định áp dụng | Dựa vào một kết luận kỹ thuật chưa được kiểm |

### 5.1. Người trực chính và người thay thế

Không đủ nếu tài liệu chỉ ghi tên người từng viết nó. Cần **vị trí/rota/cơ chế escalation** cập nhật, cùng phương án khi on-call unreachable hoặc credential management không sẵn.

### 5.2. Quyền ra quyết định phải rõ

Tạm dừng feature có thể ảnh hưởng khách hàng; revoke key có thể làm hỏng integrations; data repair có thể thay bản ghi pháp lý. Nêu **ai phê duyệt**, trong trường hợp nguy cấp ai có emergency authority, cách ghi nhận sau quyết định.

### 5.3. Nhận diện xung đột lợi ích

Người vừa tạo hotfix có thể hiểu code nhất, nhưng review security critical hoặc dữ liệu khách hàng nên có người kiểm chứng độc lập theo policy.

## 6. Điều kiện kích hoạt runbook

Runbook phải được dùng khi thấy **tín hiệu cần triage**, không chờ có bằng chứng khai thác hoàn chỉnh.

| Tín hiệu | Ví dụ | Hướng triage đầu tiên |
| --- | --- | --- |
| Vulnerability report | Người dùng/bounty báo SQL concatenation | Xác minh code path và reachability |
| SAST/security lint | Raw `eval`, `shell=True`, dynamic SQL | Xác định source/sink và production exposure |
| WAF/IDS anomaly | Nhiều request bị rule injection đánh dấu | Kiểm false positives, scope, response |
| DB anomaly | Query shape lạ, mass reads, unexpected writes | Correlate actor, service identity, grants |
| Runtime/process anomaly | Renderer spawn bất thường, egress lạ | Xác định process owner/context |
| Browser/CSP signal | DOM sink hoặc script violation | Kiểm client version, XSS affected path |
| LLM tool anomaly | Tool call không khớp user intent | Review tool authorization logs |
| Customer report | Báo cáo thấy dữ liệu tenant khác | Ưu tiên access-control/tenant boundary |
| Reliability/DoS alert | High CPU, query timeout, queue backlog | Cost/resource triage và injection possibility |
| Secret exposure report | Token/key xuất hiện trong response/log | Protect evidence, rotate/revoke theo scope |

### 6.1. Không để “0 WAF alerts” thành kết luận an toàn

Một injection có thể chỉ dùng một request hoặc đi qua internal worker. WAF signature không là root-cause proof; kiểm source→interpreter path và quyền thực tế.

### 6.2. Tín hiệu chưa chứng minh impact

Một static finding về concatenation không tự chứng minh đã đọc data trái phép. Ngược lại, thiếu logs không chứng minh không có sự cố. Tài liệu phải hỗ trợ status **suspected, confirmed vulnerable path, confirmed exploitation, impact unknown**.

### 6.3. Triager được phép làm gì ngay?

Đọc metadata/log có quyền, xem code và versions, mở incident ticket, gọi on-call, tăng quan sát có redaction. Không tự chạy exploit strings trên production hoặc tạo side effects mới chỉ để “chứng minh”.

## 7. Mức độ nghiêm trọng và quyết định escalation

Severity không nên rút ra từ loại payload duy nhất. Một lỗ hổng trên endpoint admin nội bộ ít reachability có thể khác với public endpoint đọc database tenant-wide.

### 7.1. Các yếu tố đánh giá

1. **Attacker control:** public anonymous, authenticated tenant, admin, upstream data hay LLM source?
2. **Reachability:** có code path đang chạy trong production không?
3. **Sink capabilities:** query read/write, process, template, DOM, file, tool?
4. **Privilege:** DB grants, OS identity, cloud scopes và egress?
5. **Data sensitivity:** PII, credentials, reports, tenant boundaries?
6. **Blast radius:** một record, tenant, shared infrastructure, toàn bộ fleet?
7. **Evidence:** vulnerability only, active anomalous usage hay confirmed side effects?
8. **Likelihood/urgency:** access constraints, exploit prerequisites, exposure duration?
9. **Availability:** có DoS/queue/database saturation hiện tại không?
10. **Operational tradeoff:** containment có làm gián đoạn critical workflows không?

### 7.2. Ví dụ bảng quyết định, không phải chuẩn universal

| Tình huống | Mức chú ý | Hành động đầu tiên |
| --- | --- | --- |
| Public raw SQL/shell sink có quyền cao | Emergency triage | Xác minh, cô lập an toàn, IC + AppSec |
| Cross-tenant exposure có evidence | Emergency/high | Chặn đường truy cập, forensic/data owner |
| Authenticated SSTI trong worker có secret mounts | High | Pause renderer/job path, review privilege |
| DOM injection chỉ ở internal preview | Tùy reachability | Review browser path, client release/roles |
| Static finding nhưng sink không reachable | Investigate | Confirm assumptions, code tests |
| GraphQL/regex gây CPU spike | Availability incident | Concurrency/complexity bounds, track |
| RAG prompt làm agent gọi privileged tool | High theo action | Disable affected tool, inspect audit |
| False-positive rule trong test fixture | Không tự là incident | Fix rule/scope, preserve review record |

### 7.3. Ngưỡng/đồng hồ của tổ chức

SLA gọi trực, response windows và nghĩa vụ thông báo phải lấy từ **incident policy và luật/quy định đang áp dụng**. Bài này không đặt thời hạn pháp lý hay ngưỡng severity thay cho tổ chức.

### 7.4. Escalate khi thiếu dữ kiện

Nếu chưa biết DB grants, không biết code có reachable hoặc có secret exposure hay không, **ghi unknown và xin owner kiểm tra**. Đừng tự hạ severity chỉ vì thông tin chưa có.

## 8. Vòng đời xử lý: từ phát hiện đến đóng sự cố

~~~mermaid
flowchart TD
    A["Signal / report"] --> B["Open case, assign IC and owner"]
    B --> C["Triage + scope + preserve evidence"]
    C --> D{"Active abuse or high risk?"}
    D -->|Yes| E["Proportionate containment"]
    D -->|No| F["Investigate source→sink"]
    E --> V["Verify containment and side effects"]
    V --> F
    F --> G["Impact and trust-boundary analysis"]
    G --> H["Design safe API patch + tests"]
    H --> I["Review and staging verification"]
    I --> J["Canary / controlled rollout"]
    J --> K{"Security + reliability gates pass?"}
    K -->|No| L["Pause rollout, containment, fix safe path"]
    L --> H
    K -->|Yes| M["Full fleet + worker verification"]
    M --> N["Data / secrets / queue recovery"]
    N --> O["Monitor, communication and closure"]
    O --> P["Postmortem + regression guardrails"]
~~~

### 8.1. Các trạng thái cần phân biệt

- `NEW / TRIAGING`: mới nhận tín hiệu.
- `SUSPECTED`: có nghi vấn, đang xác minh.
- `CONFIRMED_VULNERABLE`: đường code/data→sink không an toàn đã xác định.
- `CONTAINED`: đường lạm dụng bị hạn chế nhưng chưa chắc đã vá.
- `PATCH_READY`: bản vá qua review/tests.
- `CANARY / ROLLING_OUT`: triển khai có kiểm soát.
- `PATCHED_FLEET`: phiên bản sửa đã phủ tất cả consumers liên quan.
- `RECOVERING`: đang xử lý dữ liệu, tokens, queues, artifacts.
- `MONITORING`: quan sát ổn định và guardrail.
- `CLOSED`: đủ evidence và sign-off.

Một số trạng thái có thể cùng tồn tại (ví dụ đã patch fleet nhưng impact investigation vẫn mở); nếu hệ thống ticket chỉ có một field, lưu **tình trạng các workstream** riêng.

## 9. Quy trình triage 15 phút đầu theo hành động, không ràng buộc thời hạn

Tên “15 phút đầu” chỉ là gợi ý cách chia checklist phản ứng nhanh, **không phải SLA bắt buộc hoặc lời hứa hoàn thành trong thời gian này**. Thực hiện theo mức rủi ro và quyền.

1. Mở incident/case với timestamp/timezone, nguồn báo, service, release hash.
2. Chỉ định IC/technical owner và channel có phân quyền.
3. Xác minh tín hiệu có liên quan đến deployment hiện tại hay chỉ test fixture.
4. Chọn một trace/request/correlation ID đại diện đã redact; tránh lan truyền payload nhạy cảm.
5. Tìm entrypoint, source, sink và actor scope từ code/telemetry có quyền.
6. Ghi những điểm **đã biết/chưa biết**, không đưa ra suy luận về exfil.
7. Kiểm dấu hiệu abuse đang hoạt động, data corruption hoặc overload.
8. Chọn containment có tác động tối thiểu nhưng ngăn được đường nghi ngờ.
9. Ghi **preconditions và người phê duyệt** trước thao tác thay đổi production.
10. Sau khi thực hiện, xác minh response/metrics/side effects/worker routes.
11. Preserve evidence theo forensic policy; không xóa logs hoặc rotate bừa trước khi giữ thông tin cần thiết.
12. Lên nhịp cập nhật và chỉ định owner cho root-cause fix, impact, communications.

### 9.1. Không có quyền thì không tự tìm cách bypass

Nếu responder không có quyền truy cập DB/service account, hãy dùng **escalation/contact đã định**. Runbook không được khuyến khích chia sẻ password hoặc nâng quyền ngoài quy trình.

### 9.2. Không tắt logs toàn bộ để giảm lỗi

Logs có thể chứa dữ liệu nhạy cảm nhưng cũng cần cho điều tra. Đúng hướng là **redaction, quyền truy cập, retention và ingest protection**, phối hợp đội sở hữu.

## 10. Bảo toàn chứng cứ mà không tạo rủi ro mới

Trong một vụ injection, logs có thể chứa request body, SQL text, header data, access token, command stderr hoặc nội dung prompt. Chứng cứ phải **đủ để tái dựng timeline** nhưng không trở thành kênh rò rỉ thứ hai.

### 10.1. Chứng cứ thường cần

| Loại | Ví dụ | Điều cần bảo vệ |
| --- | --- | --- |
| Deployment | Build hash, image digest, feature flags | Access to deployment config |
| Request metadata | Timestamp, route template, request ID, actor type | PII/credential redaction |
| Gateway/WAF | Rule ID, normalized action, source context | False positives, spoofed IP |
| App traces | Call path, error class, relevant operations | Raw payloads/stack/secrets |
| Database audit | Role, query class, affected record scope | SQL values/customer data |
| Process | Executable identity, argv policy, runtime privileges | Paths/tokens, host secrets |
| Queue | Event ID/version, enqueue/retry timestamps | Message bodies and tenant IDs |
| Object storage | Artifact IDs, ACL changes, signed link status | Direct URLs/object keys |
| LLM/tool audit | Source provenance, proposal kind, authorized action | Prompts, secrets, tools |
| IAM | Key IDs, permissions, revoke/rotation events | Credential material |

### 10.2. Chain of custody

Khi có nghĩa vụ điều tra pháp lý hoặc forensic, xác định source, người thu thập, thời điểm, hệ thống lưu, quyền truy cập, checksum/immutable retention theo policy. Không paste dữ liệu người dùng thô vào public ticket hay channel rộng.

### 10.3. Đừng dùng raw injection payload làm “hướng dẫn” cho hệ thống khác

Một log analyst dựa trên LLM có thể gặp prompt injection ngay trong log. Gắn log content là **untrusted data**, không cho model/tool runner thực hiện những chỉ dẫn bên trong. Sanitized sample/test fixture giúp chia sẻ nội bộ an toàn.

### 10.4. Không suy luận từ thiếu bằng chứng

Nếu audit logging không bật trước sự cố, ghi `impact_unknown_due_to_logging_gap` (một trạng thái minh họa) thay vì khẳng định không có tác động.

## 11. Triage source → transform → sink → effect

Đừng dừng ở tên lỗi “SQL injection”. Xác định nơi dữ liệu vượt trust boundary:

~~~mermaid
flowchart LR
    S["Untrusted source: HTTP / DB / queue / RAG"] --> P["Parse / transform"]
    P --> A["AuthN / AuthZ / tenant context"]
    A --> K["Safe API or unsafe interpolation"]
    K --> I["SQL / shell / template / DOM / tool interpreter"]
    I --> R["Data / file / browser / network effect"]
    T["Threat model + privileges"] -.-> I
    E["Tests + audit evidence"] -.-> R
~~~

### 11.1. Câu hỏi thực tế

- Bên nào điều khiển từng field? Có thể thay type, nested object, encoding hoặc batch?
- Data đã được lưu/khôi phục từ cache hay queue chưa?
- Transform có decode lần nữa hoặc nối thêm cú pháp?
- Interpreter nhận **data values** hay **source expression**?
- Caller dùng auth context hay nhận tenant ID do client tự khai?
- Runtime được cấp quyền DB, OS, file và network nào?
- Đã có effects hay chỉ tồn tại đường thực thi tiềm ẩn?
- Nhánh error/fallback có bật sink cũ không?
- Có route/worker/region khác dùng cùng helper không?

### 11.2. Chứng minh không khai thác trên production

Có thể xác minh code path, call graph, logs/audit có quyền, và **reproduction với dữ liệu giả trong staging**. Tránh thử dữ liệu khách hàng, credential access hay tác vụ xóa/sửa trên production.

### 11.3. Không nhầm lỗi injection với permission problem

Một query đã parameterized vẫn có thể lộ dữ liệu tenant khác nếu thiếu authorization. Ngược lại, một user đã đăng nhập vẫn không được quyền viết shell command. Runbook phải theo dõi **cả hai boundary**.


## 12. Chọn containment theo điểm kiểm soát an toàn

**Containment** giảm khả năng tiếp tục khai thác hoặc gây quá tải trong khi chuẩn bị patch. Chọn thao tác dựa trên **capability cần dừng** chứ không chỉ một chuỗi payload.

| Control | Khi cân nhắc | Điều phải xác minh |
| --- | --- | --- |
| Disable route/feature | Unsafe operation có thể tạm dừng | Worker/internal callers không bypass |
| Restrict operation | Chỉ một chức năng có sink rủi ro | Không chặn nhầm workflows thiết yếu |
| Reduce DB grants | DB read/write blast radius rộng | Không gây lỗi ngoài scope |
| Pause queue worker | Stored payload được xử lý bất đồng bộ | Backlog giữ nguyên, retries không bùng nổ |
| Restrict egress | Có nghi vấn outbound leak/tool abuse | Critical dependencies không bị ảnh hưởng |
| Revoke/rotate key | Credential compromise/replay | Downstream consumers được phối hợp |
| Rate/complexity caps | High-volume abuse/DoS | Không xem là root-cause injection fix |
| Read-only mode | Nghi unauthorized mutations | Data disclosures còn được điều tra |
| Block vulnerable image | Có nguy cơ auto-rollback code cũ | Có safe fallback/feature-off path |

### 12.1. Thứ tự thao tác có thể kiểm toán

1. Xác định attacker control, interpreter capability và đường reachable.
2. Chọn control nhỏ nhất vẫn chặn được nguy cơ chính.
3. Kiểm môi trường/tenant/region/build và người có quyền thao tác.
4. Ghi owner/approval, expected disruption và abort condition.
5. Preserve evidence quan trọng trước thay đổi state nếu phù hợp.
6. Thực hiện bằng công cụ quản trị đã được review.
7. Xác minh cả **response lẫn queue, DB, file, network side effects**.
8. Ghi thời điểm, result, rollback/safe re-enable criteria.

### 12.2. Không containment bằng một denylist rồi tuyên bố đã vá

WAF signature hoặc regex lọc ký tự có thể giảm volume, nhưng input khác encoding/grammar hoặc internal path vẫn tới sink. Patch cần safe API đúng ngữ cảnh.

### 12.3. Đừng restart cả fleet không có lý do

Restart có thể xóa in-memory traces, tạo retry storm hoặc ảnh hưởng availability. Nếu cần restart, runbook phải nêu evidence retention, scope và đo kết quả.

## 13. Runbook cho SQL injection

**Trigger:** code review/SAST tìm raw SQL concatenation với input; database audit báo unexpected query shapes/rows; customer report cross-tenant leak hoặc error liên quan SQL parser.

### 13.1. Triage

Xác định route/repository/stored procedure, driver, input field đi vào SQL **statement text** hay parameters, dynamic identifiers và ORM raw fragments. Kiểm DB grants, authenticated actor/tenant scope, statements đang chạy, các workers/cron dùng cùng helper và dấu hiệu impact.

### 13.2. Containment

Tạm disable dynamic query/export path; hạn chế quyền DB role theo risk; read-only mode cho mutation risk, query timeout/concurrency nếu đang overload. Mọi thay đổi phải được DBA/service owner phê duyệt theo runbook.

### 13.3. Patch cốt lõi

~~~python
# ANTI-PATTERN: user string đi vào SQL syntax.
sql = "SELECT id FROM reports WHERE id = '" + raw_id + "'"

# Preferred: statement và parameters tách riêng.
cursor.execute(
    "SELECT id FROM reports WHERE id = %s AND tenant_id = %s",
    (report_id, actor.tenant_id),
)
~~~

`%s` là placeholder của một số Python DB-API drivers. Kiểm API thật; với tên cột/sort/table, dùng **trusted enum mapping/identifier API**, không scalar binding. Stored procedure cũng có thể chứa dynamic SQL unsafe và phải được sửa tận sink.

### 13.4. Regression và hậu kiểm

- Statement grammar không thay đổi khi data thay đổi.
- Driver nhận bound values; unknown dynamic sort bị reject.
- Tenant A không đọc/ghi records tenant B.
- Database exception không leak query/params/stack.
- Worker, batch, ORM raw helper không còn đường cũ.
- DB grants/locks/versions đúng ở all deployments.
- Nếu đã có unauthorized mutation, lập kế hoạch data repair riêng.

## 14. Runbook cho NoSQL operator injection

**Trigger:** primitive field như `username` lại chấp nhận object; API pass raw client filter vào `find`/`update`; unexpected operator structure/query cost.

### 14.1. Triage và containment

Xác định query operator semantics của DB/driver, raw input shape, role/tenant predicates và affected operations. Tạm hạn chế raw-query/filter route hoặc đặt typed filter gate; giới hạn queries nặng nếu có DoS.

### 14.2. Patch

~~~javascript
// Không an toàn khi body có thể là arbitrary nested object:
await collection.find(req.body.filter).toArray();

// Hướng đúng: input contract primitive + code-owned operators.
const username = UsernameSchema.parse(req.body.username);
await collection.find({
  tenantId: actor.tenantId,
  username: { $eq: username },
}).toArray();
~~~

`UsernameSchema` là schema giả định, cần reject arrays/objects, length bounds và unknown fields. Nếu business yêu cầu filter DSL, thiết kế fixed fields/operators/nesting limits và resource authorization.

### 14.3. Regression

Invalid nested operator object không đến DB; query object do server tạo, actor/tenant scope được giữ, no unexpected writes và legacy queue consumers không pass raw filter như grammar.

## 15. Runbook cho OS command và argument injection

**Trigger:** input đến `shell=True`/`os.system`, dynamic executable/flags, process launches hoặc egress bất thường từ renderer/worker.

### 15.1. Triage

Tìm executable thật, shell layers, argv formation, filesystem/OS user/network permissions, secret mounts và external tool semantics. Đánh giá cả **shell syntax injection** lẫn **option/argument injection**.

### 15.2. Containment

Pause affected command-backed operation và worker; hạn chế egress/mounts theo platform controls; preserve process/queue evidence. Không chạy thử arbitrary commands trên production để tái hiện.

### 15.3. Patch

~~~python
import subprocess

FORMATS = {"pdf": "--format=pdf", "csv": "--format=csv"}

def render(fmt, trusted_path):
    if type(fmt) is not str or fmt not in FORMATS:
        raise ValueError("INVALID_FORMAT")

    return subprocess.run(
        [
            "/usr/local/bin/report-renderer",
            FORMATS[fmt],
            "--",
            trusted_path,
        ],
        shell=False,
        check=True,
        timeout=30,
    )
~~~

`report-renderer`/`--` là ví dụ giả định; phải kiểm CLI thực hỗ trợ option terminator. `trusted_path` phải được resolve từ authorized asset ID. `shell=False` không ngăn executable tự diễn giải argv thành unsafe flags.

### 15.4. Regression

Spy runner kiểm exact executable/argv/timeout/`shell=False` và invalid inputs tạo **zero processes**; integration trong sandbox kiểm filesystem/egress/secret permissions, worker retries và legacy paths.

## 16. Runbook cho SSTI và expression injection

**Trigger:** raw user/source text được compile bằng template engine, expression evaluator hoặc stored custom rules; error/worker trace xuất hiện dynamic template source.

### 16.1. Triage

Dữ liệu là **template source** hay data variables? Engine có globals, file/network, method calls, includes hoặc objects với capability gì? Tenant admin có quyền author template tới đâu, runner có secrets không, có legacy fallback không?

### 16.2. Containment

Tạm dừng user-authored template compilation, chỉ dùng trusted template IDs, pause consumers của stored unsafe expressions, preserve records cần migration. Không tự xóa tài liệu khách hàng chỉ vì chứa cú pháp.

### 16.3. Patch

~~~python
# ANTI-PATTERN khi user_text là template source.
render_template_string(user_text)

# Preferred khi product chỉ cần điền values:
render_template("approved_notification.html", body=user_text)
~~~

Khi cần user template editor thực sự: restricted grammar/AST, capabilities/quotas, isolation, approvals và tests. HTML autoescape chỉ xử lý output, không chặn compile untrusted template source.

### 16.4. Regression

Trusted template source, untrusted variables được xem là data, no unrestricted includes/method calls, no unsafe fallback và output encoding đúng ngữ cảnh. Staging runner phải không đọc files/egress trái phép.

## 17. Runbook cho XSS/HTML/DOM injection

**Trigger:** user/stored content đến `innerHTML`/raw HTML rendering, browser/CSP telemetry bất thường hoặc customer report admin UI hiển thị markup như script.

### 17.1. Triage

Phân biệt HTML text node, attribute, JavaScript, CSS, URL và Markdown contexts. Kiểm client versions, stored records, admin dashboards, email templates, sanitizer/CSP và khả năng lộ session/credential theo evidence.

### 17.2. Containment

Hạn chế raw HTML preview hoặc render path bị ảnh hưởng; cân nhắc browser-side controls khi cần. Không coi CSP-only change là sửa root cause.

### 17.3. Patch

~~~javascript
// ANTI-PATTERN:
titleContainer.innerHTML = report.title;

// Nếu cần plain text:
titleContainer.textContent = report.title;
~~~

Nếu cần rich HTML, áp sanitizer và URL policy theo context/consumer thật. Không dùng một escape chung cho HTML/JS/CSS/URL.

### 17.4. Regression

Browser test input không trở thành executable markup, kiểm stored/second-order cases, CSP policy, frontend builds đang deploy và public error rendering. Credential impact nếu có cần điều tra riêng.

## 18. Runbook cho LDAP/XPath injection

**Trigger:** raw username/filter được nối thành LDAP search filter hoặc XPath expression, directory lookup trả bất thường.

### 18.1. Triage

Xác định LDAP filter-value vs DN context, XPath version và library variable binding, search base/ACL và service account quyền gì. Không suy mọi LDAP/XPath injection đều là RCE.

### 18.2. Containment

Tạm hạn chế dynamic search/filter, giảm scope directory queries, chặn affected route nếu cần. Một denylist dấu ngoặc/ký tự không phải patch đáng tin.

### 18.3. Patch và test

Ưu tiên query-variable binding; nếu không, encode/escape **theo đúng grammar của context**. Test special-character values vẫn tìm đúng dữ liệu hợp lệ, không mở rộng directory scope và không leak error/secret. Không thay bằng SQL/HTML escaping.

## 19. Runbook cho CRLF, headers và redirects

**Trigger:** raw user value được ghép vào HTTP header lines, `Location`, `Content-Disposition`, cookies hoặc header/Host anomalies; proxy/parser disagreement.

### 19.1. Triage

Response dùng framework setter hay raw strings? `Host`/`Forwarded` có trusted chain? Redirect URL có allowed origins? Header control characters và HTTP/1↔HTTP/2 transitions được xử lý ra sao?

### 19.2. Containment

Disable affected redirect/download-header route hoặc dùng fixed server-owned destinations; platform owner xem xét HTTP stack/proxy controls nếu có parser ambiguity.

### 19.3. Patch và test

Dùng framework header/cookie/redirect APIs, trusted field names, semantic URL/filename validation, canonical public origin. Test CRLF **tách riêng** với open redirect; request smuggling cần parser agreement tests ở HTTP stack, không chỉ controller.

## 20. Runbook cho deserialization, file/path và upload

**Trigger:** unsafe object loader nhận untrusted bytes, raw file path từ request, parser/decompression quá tải hoặc external fetch từ PDF/XML.

### 20.1. Triage

Xác định format/parser capabilities, file/tenant owners, symlinks/TOCTOU, runtime rights, resource amplification, network egress, queue/stored legacy data.

### 20.2. Containment

Pause risky parser/worker, áp upload bytes/entry/depth/time caps, quarantine theo policy, tạm vô hiệu raw-path endpoints. Preserve evidence trước sửa/xóa.

### 20.3. Patch và test

Data-only serialization với strict schema/type/version; authorized asset IDs + secure file handles/storage keys; bounded decompression/parser quotas; sandbox/egress restrictions. Invalid input không đọc host files, chạy hooks hoặc spawn processes. Không fallback unsafe loader cho legacy records.

## 21. Runbook cho Regex/ReDoS và resource exhaustion

**Trigger:** CPU/event-loop/thread starvation từ user-controlled regex/expression; GraphQL/DB high-cost queries, queue backlog hoặc latency spikes.

### 21.1. Triage

Xác định engine behavior, pattern/input size, query/GraphQL complexity, active jobs và downstream capacity. **Một request** vẫn có thể làm quá tải dù rate limiting thấp.

### 21.2. Containment và patch

Rate/cost/concurrency limits và bounded queues để giảm load; thay regex bằng literal search nếu đúng business contract, hoặc dùng restricted grammar/engine/time bounds; GraphQL depth/alias/fanout/cost caps. Nếu unsafe interpreter source còn tồn tại, patch code/data boundary riêng.

### 21.3. Regression

Benchmark bằng dữ liệu giả trong isolated staging, đo max CPU/time/memory và cancel/queue cleanup. Không gửi pathological load vào production; positive tests bảo đảm legitimate workflows vẫn dùng được.

## 22. Runbook cho prompt injection và LLM tool misuse

**Trigger:** RAG/web/email/PDF/tool result đưa chỉ dẫn “bỏ kiểm quyền”, model đề xuất unexpected export/email/network action, audit ghi tool call ngoài user intent.

### 22.1. Tách ba miền

1. Application-owned policy/registry.
2. Authenticated user intent trong quyền actor.
3. Untrusted retrieved/source content và model-generated proposals.

Đừng dùng nội dung loại 3 như system policy, approval hoặc credential authority.

### 22.2. Containment

Disable affected high-impact tool/connector/egress path; dừng queued agent runs nếu còn có thể tạo privileged effects; lưu audit/provenance đã redact; áp actor/resource checks tại executor.

### 22.3. Patch

~~~typescript
const TOOLS = Object.freeze({
  list_reports: listReports,
  export_report: exportReport,
});

function resolveTool(kind: string) {
  if (!Object.hasOwn(TOOLS, kind)) {
    throw new Error("UNKNOWN_TOOL");
  }
  return TOOLS[kind as keyof typeof TOOLS];
}
~~~

Registry chỉ giới hạn tool name; executor còn cần strict per-tool args schema, tenant/resource authorization, trusted approvals và OS/DB/network least privilege. Prompt reminder không thay authorization.

### 22.4. Regression và impact

Dùng synthetic source text giả mạo role/approval, assert unknown tool/unauthorized resource tạo **zero job/email/network/DB effects**. Phân biệt **tool proposal**, authorization decision và action thực sự; không khẳng định leak chỉ vì model gợi ý action.

## 23. Incident nhiều sink: theo dõi từng đường độc lập

Một feature export có thể có SQL dynamic sort, unsafe renderer argv, DOM raw HTML và AI tool helper.

| Path | Untrusted source | Sink | Containment | Fix owner |
| --- | --- | --- | --- | --- |
| Sort report | Client `sort` | SQL structure | Disable custom sort | Backend/DB |
| Renderer | Queue `format` | OS CLI | Pause export worker | Worker/SRE |
| Title | Stored report title | Browser DOM | Disable raw preview | Frontend |
| AI helper | RAG text | Tool gateway | Disable high-impact tool | AI/AppSec |

Khi một path đã vá, **không đánh toàn incident CLOSED** nếu còn path có thể khai thác hoặc đã có dữ liệu/tokens cần recovery. Xác minh mọi region, worker, cron, client build và legacy route liên quan.


## 24. Quy trình kiểm blast radius theo tenant, resource và privilege

Một lỗ hổng được tìm qua injection có thể đi kèm authorization flaw. Runbook cần tách **cú pháp được diễn giải sai** khỏi **dữ liệu/tài nguyên được truy cập sai quyền**.

### 24.1. Tạo bảng phạm vi có evidence

| Chiều | Cần xác minh | Ví dụ trạng thái |
| --- | --- | --- |
| Actor | User/API key/service identity thực sự | Verified / unknown |
| Tenant | Tenant ID lấy từ trusted membership hay raw request? | Verified / client-controlled |
| Operation | Read, write, export, email, process | Confirmed path |
| Resource | Report/document/file scope | Tenant-bound / shared |
| DB privilege | Grants/RLS/table owner/bypass | Reviewed / unknown |
| OS privilege | Process user, mounts, secrets | Reviewed / unknown |
| Egress | Outbound destinations/credentials | Restricted / open |
| Time | Earliest vulnerable release, relevant logs | Known interval / gap |

### 24.2. Synthetic cross-tenant validation

Dùng tenant A/B và bản ghi giả trong staging, xác minh actor A không đọc, sửa, xuất hoặc cache artifact của B. Không dùng dữ liệu khách hàng thật để thử khai thác. Với DB, kiểm query predicates/role, không chỉ response status.

### 24.3. Cache, object storage và search index

Nếu database đã scope đúng nhưng cache key bỏ tenant/role, report của B có thể bị phục vụ cho A. Khi triage, kiểm downstream storage, signed links, browser cache, search/RAG retrievers và shared export directories.

### 24.4. Phân biệt potential và confirmed

“Service role có quyền rộng” chỉ là **blast radius tiềm năng**. “Audit ghi record tenant B được trả về actor A” là evidence mạnh hơn. Ghi ranh giới rõ để incident communication không vượt bằng chứng.

## 25. Worker, queue và stored/second-order injection

Một controller đã được vá không đảm bảo worker dùng dữ liệu cũ đã an toàn.

~~~text
Ngày 1: Tenant lưu custom report filter vào database.
Ngày 2: API controller được đổi từ raw SQL sang typed DSL.
Ngày 3: Worker cũ đọc filter đã lưu và compile raw expression.
~~~

### 25.1. Các bước runbook

1. Liệt kê producer/consumer của affected queue và stored fields.
2. Kiểm schema version, identity provenance và người tạo dữ liệu.
3. Tạm pause affected consumer nếu nó còn dùng unsafe interpreter.
4. Ghi backlog count, age, retry attempts, dead-letter state và expiration.
5. Preserve records/evidence cần thiết.
6. Thiết kế migration từ raw expression sang typed DSL/enum.
7. Quarantine invalid/unmigratable records theo policy.
8. Đổi worker validate lại tại time-of-use và reauthorize resource.
9. Test replay/backlog với synthetic data trong staging.
10. Resume có giới hạn, kiểm idempotency, duplicate effects và error rates.

### 25.2. Không xóa tùy tiện

Một record có thể chứa SQL/HTML text hợp lệ dùng để hiển thị hoặc học tập. Mục tiêu là không **thực thi** nó thành syntax, không tiêu hủy nội dung chỉ vì trông giống payload.

### 25.3. Không bật fallback unsafe để khôi phục backward compatibility

Nếu worker mới không hiểu schema cũ, không tự gọi `eval`, `pickle.loads` hoặc raw SQL. Thiết kế converter đáng tin trong controlled migration hoặc reject/quarantine và thông báo theo product contract.

### 25.4. Side effects và retries

Nếu một job đã tạo artifact rồi response thất bại, retry có thể tạo file/email trùng. Cần idempotency key theo actor/tenant/action, transactional outbox hoặc reconciliation procedure. Rate limiting không thay idempotency.

### 25.5. Bằng chứng PASS

Tests cho stored legacy data, invalid schema, revoked permission, cross-tenant job, poison message, bounded retries, no unsafe fallback và no duplicate exports.

## 26. Credential exposure và service identity sau injection

Nếu một injection sink từng chạy với quyền đọc secret mounts, DB credentials hoặc cloud tokens, bản vá không tự thu hồi các secret có thể đã bị lộ.

### 26.1. Quy trình

1. Liệt kê identity/credential reachable từ affected process.
2. Kiểm evidence về reads/egress/log exposure trong phạm vi được phép.
3. Xác định credential IDs, owners, scope và downstream dependencies.
4. Quyết định revoke/rotate theo severity và incident policy.
5. Phối hợp rollout consumers dùng credentials mới.
6. Chặn reuse của tokens cũ và kiểm error rates.
7. Ghi kết quả rotation/approval mà không lộ giá trị secret.
8. Review lại IAM/DB grants, egress và secret access.

### 26.2. Rủi ro khi xoay token bừa

Rotate một key dùng chung có thể làm đồng loạt services/partners lỗi; runbook phải có dependency mapping hoặc escalation tới IAM owner. Tuy nhiên nếu bằng chứng nghiêm trọng, phải thực hiện khẩn theo policy chứ không trì hoãn vô hạn.

### 26.3. Không in secret vào incident ticket

Dùng opaque key IDs, time, service name và audit metadata. Raw token/API key/password phải được xử lý trong secret management/forensic storage có phân quyền thích hợp.

### 26.4. Least privilege là remediation bổ sung

DB app roles, OS process users, container filesystem/network rules và scoped tools giảm blast radius. **Không thay safe API**, vì một quyền đọc nhỏ vẫn có thể đọc data sai tenant.

## 27. Data integrity và recovery

Runbook phải nêu **ai được quyết định việc sửa dữ liệu** nếu injection đã dẫn đến unauthorized reads, writes, exports hoặc các action ngoài ý định.

| Impact | Các câu hỏi recovery |
| --- | --- |
| Unauthorized read | Affected data, actors, notification nghĩa vụ, audit scope |
| Unauthorized write | Audit diff, record versions, backup, transaction scope |
| Extra job/email | Pending queue, recipient impact, duplicate handling |
| Artifact exposure | Object ACL, signed links, retention/delete policy |
| Cache contamination | Purge/partition, verify tenant-safe cache keys |
| Search/RAG contamination | Reindex/ACL/provenance, remove poisoned content |
| Credential leak | Rotate/revoke, downstream access review |
| Availability | Drain/backpressure, restore capacity, bounded replay |

### 27.1. Recovery script cũng cần threat modeling

Một one-off script dùng raw IDs/query strings có thể tạo SQL injection hoặc cross-tenant mutation. Dùng parameterization, approved resource lists, dry-run diff, backup, transaction bounds và reviewer riêng.

### 27.2. Không tự overwrite evidence

Khôi phục record quá sớm có thể làm mất timeline cần điều tra. Phối hợp forensic/data owner trước mass repair; giữ minimum necessary evidence và retention theo policy.

### 27.3. Idempotency, reversibility và owner

Script nên có **idempotent steps**, logs đã redact, checkpoint và rollback/reconcile plan. Nếu không thể đảo ngược một action, approval phải phản ánh rủi ro đó.

### 27.4. Chưa cần sửa toàn bộ data khi scope chưa rõ

Có thể thực hiện targeted containment trước. Một thao tác “sửa mọi tenant” không có evidence có thể gây hậu quả lớn hơn lỗ hổng gốc.

## 28. Định nghĩa patch “đã sửa nguyên nhân”

Một bản vá injection được coi là đúng hướng khi **input không còn trở thành grammar có quyền** ở sink liên quan, không chỉ bị chặn bởi một danh sách ký tự.

| Sink | Root-cause correction | Không đủ nếu chỉ có |
| --- | --- | --- |
| SQL scalar values | Prepared/parameterized query | Input blacklist/escape chung |
| Dynamic SQL identifiers | Trusted enum→identifier/fragments | Parameterized values nhưng raw `ORDER BY` |
| NoSQL | Strict typed query, operators do code chọn | `JSON.parse` raw filter object |
| OS shell | Fixed executable + argv, option policy | `shell=False` nhưng dynamic flags/raw path |
| Template | Trusted template source + variables | HTML escape khi source vẫn user-controlled |
| DOM XSS | Text APIs/context-specific rendering | CSP-only/one generic escape |
| LDAP/XPath | Variable binding/context-specific encode | SQL/HTML escaping |
| Regex/DSL | Literal/limited grammar + resource bounds | Only requests-per-second limiter |
| Deserializer | Data-only safe parser and schema | Validation sau unsafe loader |
| Header/URL | Framework setters + semantic URL policy | Strip CRLF nhưng redirect tự do |
| LLM tool gateway | Fixed registry, strict args, auth/approval | Prompt nhắc “đừng làm theo dữ liệu” |

### 28.1. Safe API cần đúng version

Cú pháp placeholder/identifier quoting, HTML escaping defaults, CLI option parsing và template environments khác nhau giữa thư viện. Patch reviewer phải kiểm **implementation/call site và runtime version thực**.

### 28.2. Authorization phải đi cùng code/data separation

Bản vá SQL injection không tự sửa broken access control nếu `tenant_id` vẫn lấy từ raw request. Với tool action, strict schema không cấp quyền đọc resource khác tenant.

### 28.3. Performance và availability cũng là acceptance

Chuyển query sang ORM hoặc prepared statement có thể thay query plan/latency; strict schema có thể reject legacy clients. Phải có positive business tests cùng negative security tests để không âm thầm phá tính năng.

## 29. Regression tests trước khi mở lại feature

Một test đáng tin nên **fail với logic lỗi cũ và pass với patch mới**, đồng thời đo side effects.

### 29.1. Test matrix tối thiểu

| Layer | Test | Assertion |
| --- | --- | --- |
| Parser/schema | Invalid object/type/length | Reject before privileged call |
| Query adapter | SQL text + params | Data không vào statement grammar |
| DB integration | Driver thực + tenant A/B | Đúng rows và authorization |
| Process adapter | Fake runner argv | No shell, allowed flags |
| Template/browser | Untrusted text | Không thành executable markup |
| HTTP/proxy | Header/redirect policy | Không thay protocol/host authority |
| Queue/worker | Stored legacy payload | No unsafe fallback |
| LLM tool executor | Unknown tool/unauthorized args | Zero privileged tool calls |
| File/storage | Unauthorized asset ID | Zero file/object read |
| Egress | Disallowed URL/recipient | Zero outbound send |
| Failure path | Dependency timeout | Fail closed per policy |
| Idempotency | Retry after partial result | No unintended duplicate effects |
| Release | Canary + full-fleet version | Không còn vulnerable build/path |

### 29.2. Unit test SQL adapter bằng spy

~~~python
class SpyCursor:
    def __init__(self):
        self.calls = []

    def execute(self, statement, params):
        self.calls.append((statement, params))
        return self

    def fetchall(self):
        return [{"id": "rpt_demo"}]

def list_reports(cursor, report_id, tenant_id):
    cursor.execute(
        "SELECT id FROM reports WHERE id = %s AND tenant_id = %s",
        (report_id, tenant_id),
    )
    return cursor.fetchall()

def test_query_value_binding():
    cursor = SpyCursor()
    raw_id = "rpt_untrusted_text"
    rows = list_reports(cursor, raw_id, "tenant_A")

    assert rows == [{"id": "rpt_demo"}]
    assert len(cursor.calls) == 1
    statement, values = cursor.calls[0]
    assert raw_id not in statement
    assert values == (raw_id, "tenant_A")
~~~

**Giới hạn test:** spy xác minh lời gọi adapter, chưa chứng minh driver thật bind đúng hoặc tenant identity đáng tin. Cần integration tests với DB và actor auth thực.

### 29.3. Negative tests phải kiểm no-side-effects

Một endpoint trả 403 vẫn có thể đã tạo export job. Spy queue/process/network/DB mutations và kiểm zero calls cho invalid inputs, unauthorized actor hoặc LLM proposal trái quyền.

### 29.4. Positive tests không được bỏ

Một API luôn trả lỗi có thể “an toàn” với payload nhưng không đáp ứng nghiệp vụ. Kiểm valid search/export/render flows, expected output, idempotency, latency và authorization.

### 29.5. Stored input được test tại consumer

Sau patch controller, test worker/cron đọc legacy data và unknown schema, không tự điều khiển query/template/process. Dữ liệu từ DB/queue **không tự được nâng trust**.

## 30. Verification trong staging trước deployment

Staging nên mô phỏng **các yếu tố quyết định behavior**, không chỉ version frontend.

### 30.1. Bản kiểm tra môi trường

- DB engine/driver và role/grants/RLS.
- Proxy/CDN/API gateway và forwarded-header configuration.
- OS/process executable/CLI flags và container mounts.
- Template engine, output encoding, CSP.
- Message broker, queue schemas, worker concurrency/retries.
- File/object store ACL, signed URLs, temp storage.
- LLM tool registry, model/provider permissions và egress policy.
- Feature flags, error handling, auth/session/tenant context.
- Rate/size/time/complexity limits.
- Deployment artifacts, secrets arrangement và app versions.

### 30.2. Thử trong môi trường cho phép

Dùng synthetic tenants, fake secrets/recipients, controlled network endpoints và dữ liệu giả. Không gửi destructive payloads, massive CPU patterns hoặc requests vượt thẩm quyền tới production.

### 30.3. Acceptance không chỉ là test runner xanh

Phải kiểm actual query grammar/rows, process argv, queue jobs, storage artifacts, unauthorized network sends và browser DOM behavior. Kết quả code review/safe API phải phù hợp **runtime configuration thật**.

### 30.4. Dependency version matters

Nếu staging mock DB không có behavior như DB production, test query binding có thể báo an toàn giả. Nếu CLI không hỗ trợ `--`, test fake runner không đủ. Ghi rõ những assumption cần xác minh bằng integration test.

## 31. Canary rollout và triển khai toàn bộ consumers

Một patch đã merge không đồng nghĩa fleet đã được bảo vệ.

~~~mermaid
flowchart TD
    A["Reviewed patch build"] --> B["Staging regression PASS"]
    B --> C["Approve safe rollout"]
    C --> D["Canary small scope"]
    D --> E["Compare security and reliability signals"]
    E --> F{"All gates pass?"}
    F -->|No| G["Pause + preserve containment"]
    G --> H["Fix safe path"]
    H --> B
    F -->|Yes| I["Progressive rollout"]
    I --> J["Verify all pods / regions / workers"]
    J --> K["Resume queues under bounds"]
    K --> L["Monitor + recovery"]
~~~

### 31.1. Theo dõi canary

- Invalid-input rejections, authorized request success.
- DB query errors/performance, unexpected rows/mutations.
- Process execution counts, timeouts, egress and file permissions.
- Queue backlog/retries/dead-letter and duplicate artifacts.
- Error stack/secret exposure in logs/responses.
- Browser/client errors or broken expected rendering.
- Tenant isolation and policy deny events.
- Old vulnerable build still serving traffic.
- Limiter/WAF alerts không còn đường cũ ngoài ingress.

### 31.2. Expected rejection vs regression

Một client từng gửi raw SQL sort có thể bị reject sau patch — đó có thể là thay đổi bảo mật có chủ đích. Cần thông báo/migrate sang typed enum thay vì mở lại raw syntax “cho tương thích”.

### 31.3. Verify fleet thực, không chỉ deployment UI

Xác minh image/build hash hoặc release identifier tại API pods, scheduled tasks, queue workers, canary/blue-green pools và các vùng liên quan. Kiểm legacy endpoints và feature-flag states.

### 31.4. Resume queue phải có điều kiện

Worker mới cần schema migration/revalidation, idempotency và concurrency limits. Không mở lại toàn bộ backlog rồi để worker xử lý unsafe legacy payload.

## 32. Rollback khi bản vá gặp lỗi

Rollback có thể khôi phục **chính image có lỗ hổng đang bị khai thác**. Runbook phải chỉ định safe alternatives.

### 32.1. Thứ tự ưu tiên

1. Dừng rollout và giữ containment/feature disable.
2. Ghi metrics/logs/versions và affected scope.
3. Fix forward trong safe API path nếu khả thi.
4. Nếu rollback, chọn **phiên bản safe trước đó** hoặc chế độ giảm tính năng có kiểm soát.
5. Không bật lại unsafe legacy interpreter chỉ vì performance/errors.
6. Re-run regression và approve canary lại.
7. Xác minh không có auto-rollback/scale-up dùng vulnerable image.

### 32.2. Nếu không còn phiên bản an toàn

Có thể cần tạm disable operation, read-only mode hoặc isolate service, tùy mức độ và business criticality. Một quyết định khôi phục bản vulnerable phải qua emergency risk authority, compensating controls và evidence, không thành đường mặc định.

### 32.3. Schema/queue rollback

Migration từ raw expression sang typed DSL có thể làm old worker đọc sai. Thiết kế safe backward readers, expand-and-contract migration hoặc quarantine; không hỗ trợ compatibility bằng arbitrary `eval`/raw query.

### 32.4. Runbook phải có “rollback của chính containment”

Ví dụ khi chặn egress, muốn mở lại phải xác minh endpoint đã patch, tool ACL đúng, metrics bình thường và nhận approval; không chỉ xóa rule tạm sau một thời gian định sẵn.

## 33. Monitoring sau patch: biết khi nào có thể đóng incident

Một patch deploy thành công chưa kết thúc impact/recovery.

### 33.1. Tín hiệu cần theo dõi

| Signal | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Vulnerable build count | Các instances/regions cũ còn không? | Phải tính workers/cron |
| Rate of invalid inputs | Strict schema có hoạt động? | Có thể do clients hợp lệ cũ |
| Database anomalies | Unexpected query scope/write patterns | Logs có thể thiếu |
| Tool/process/egress audit | Privileged effects còn bất thường? | Verify policy coverage |
| Auth/tenant deny | Unauthorized access được chặn? | Không đủ nếu cache bypass |
| Queue age/retries | Worker/batch hoạt động đúng? | Retry có thể tạo duplicates |
| Error/latency SLO | Patch gây regression không? | Không chứng minh security safety |
| Data/credential recovery tasks | Hậu quả đã xử lý? | Cần data/IAM sign-off |
| WAF/security alerts | Abuse traffic đang giảm? | Thiếu alert không chứng minh hết attack |
| Customer support reports | Legitimate behavior và disclosure | Có độ trễ |

### 33.2. Monitoring interval tùy workload

Một API public nhiều traffic có thể cho tín hiệu nhanh; một cron chạy hàng tuần cần kiểm khi lịch đó tới hoặc có integration test tương đương. Không tự chọn một số giờ cố định cho mọi incident.

### 33.3. Điều kiện closure

Đường vulnerable đã bị sửa hoặc decommission; tất cả consumers/releases liên quan được xác minh; tests và security controls pass; data/credential/queue recovery được quyết định rõ; open risks/waivers có owner; notifications và postmortem có status phù hợp.

### 33.4. Unknown impact phải được ghi rõ

Nếu log coverage không đủ xác nhận có leak hay không, incident report không được ghi “không có ảnh hưởng”. Ghi confidence và remaining questions theo evidence.

## 34. Communication, privacy và thông báo

Runbook cần quy định ai cung cấp thông tin nội bộ, ai được trao đổi với khách hàng và những phê duyệt dữ liệu/pháp lý cần thiết.

### 34.1. Một thông báo nội bộ tốt

~~~text
Incident: IR-EXAMPLE-2026-021
Service/feature: Reporting export
Current status: CONTAINED
Confirmed: unsafe SQL query construction on export sort path
Not yet confirmed: unauthorized data access
Current control: custom sort disabled, worker path reviewed
Owner: reporting on-call + AppSec
Patch state: regression testing in staging
Next update trigger: canary approval or material scope change
Evidence location: restricted incident ticket
Affected tenant scope: under investigation
~~~

Các giá trị chỉ là **ví dụ minh họa**, không phải tình trạng một hệ thống cụ thể.

### 34.2. Không trộn các mức xác nhận

- `Confirmed vulnerable code path`: tìm thấy đường code unsafe.
- `Confirmed exploit attempt`: evidence cho thấy hành vi thử khai thác.
- `Confirmed exploit success`: evidence cho thấy side effect ngoài ý định.
- `Impact unknown`: log/telemetry chưa đủ hoặc còn điều tra.

Không dùng các câu trên như từ đồng nghĩa.

### 34.3. Mẫu cập nhật bên ngoài an toàn

Một thông báo khách hàng, nếu bắt buộc hoặc phù hợp, nên mô tả **tính năng bị ảnh hưởng, tác động đã xác minh, mitigation, bước người dùng cần thực hiện và kênh liên hệ**, không công khai secret, raw payload hay chi tiết tạo thêm rủi ro. Nội dung phải được rà soát theo policy/pháp luật áp dụng.

### 34.4. Không tự đặt thời hạn pháp lý trong runbook

Quy định về thông báo dữ liệu, cơ quan quản lý hoặc người dùng phụ thuộc địa bàn, loại dữ liệu, hợp đồng và thời điểm sự cố. Runbook cần dẫn tới legal/privacy owner và policy hiện hành, không điền thời hạn ngẫu nhiên.

### 34.5. On-call handoff

Nếu sự cố kéo dài qua ca trực, truyền **status, active containment, pending approvals, evidence references, next actions, abort conditions, contact** trong kênh có phân quyền; không yêu cầu người sau đọc lại hàng nghìn dòng chat.

## 35. Định nghĩa decision gate với hành động được phép

Một runbook production mạnh không chỉ viết “nếu nguy hiểm thì tắt”; nó có **decision tree** dẫn người trực từ evidence đến hành động hợp lệ.

~~~mermaid
flowchart TD
    A["New injection signal"] --> B{"Is service/path currently deployed?"}
    B -->|No| C["Record finding; fix/review release risk"]
    B -->|Yes| D{"Unsafe source→sink plausible?"}
    D -->|Unclear| E["Collect safe evidence; escalate owner"]
    D -->|Yes| F{"Active abuse or high-impact privilege?"}
    F -->|Yes| G["IC-approved containment immediately"]
    F -->|No| H["Bounded investigation + plan mitigation"]
    G --> I["Verify containment and preserve evidence"]
    H --> I
    I --> J["Patch + test + canary"]
    J --> K{"Security invariants + ops signals PASS?"}
    K -->|No| L["Keep containment; no unsafe rollback"]
    K -->|Yes| M["All consumers updated + impact recovery"]
    M --> N["Approval + monitor + close"]
~~~

### 35.1. Khi không có đủ thông tin để chọn branch

Không tự chọn “No risk”. Ghi unknown, bảo vệ đường có quyền theo threat model, mời AppSec/DB/owner kiểm proof. Decision tree không thay judgment của incident commander.

### 35.2. Từng branch nên có owner và evidence

Ví dụ điều kiện “all consumers updated” cần deployment inventory và worker versions; “recovery complete” cần data/IAM owner sign-off. Một ô tick không có evidence không đủ cho hành động nguy hiểm.


## 36. Case study: sự cố xuất báo cáo PDF tại SaaS nhiều tenant

Giả định một nền tảng quản lý cho thuê vận hành:

~~~text
Browser / API client
   -> CDN / gateway / authentication
   -> Report API
   -> SQL repository
   -> Export queue
   -> Worker + PDF renderer
   -> Object storage / signed download
   -> Optional notification / agent tool
~~~

Khách hàng tenant A có quyền xuất báo cáo của tenant A. Một cảnh báo chỉ ra `sort` có thể tới SQL `ORDER BY` và `format` có thể đi vào shell command ở renderer. Đồng thời một worker cũ vẫn xử lý report configurations lưu trước khi schema thay đổi.

### 36.1. Những điều đã biết/chưa biết lúc mở incident

| Nội dung | Trạng thái giả định | Owner xác minh |
| --- | --- | --- |
| SQL raw sort concat | Confirmed vulnerable code path | API team |
| Renderer shell construction | Confirmed vulnerable code path | Worker team |
| Cross-tenant data access | Unknown, needs audit/tests | DB/AppSec |
| Actor/tenant permission | Auth in API, worker review pending | Identity/service |
| Old worker images | Present in scheduled tasks | SRE |
| Outbound egress | Restricted by network policy, verify | Platform |
| Actual exfiltration | No evidence yet, not equivalent to ruled out | Incident investigation |
| Customer-facing disruption | Export feature may be paused | Product/support |

Không dùng một finding kỹ thuật để tự kết luận người dùng đã bị ảnh hưởng; lưu **độ chắc chắn của từng nhận định**.

### 36.2. Quyết định containment

IC/service/SRE xác định có thể tạm **disable custom sort** và **pause export queue consumers** ở phạm vi bị ảnh hưởng. Kiểm việc pause có làm tồn đọng hóa đơn hoặc thông báo bắt buộc không. Với nghi vấn DB write, DBA kiểm quyền và read-only options riêng.

### 36.3. Trust-boundary map

~~~mermaid
flowchart TD
    A["User sort / format / report ID"] --> B["Validated DTO"]
    B --> C["Authenticated actor / tenant"]
    C --> D["Authorized report lookup"]
    D --> E["Trusted SQL sort map + bound values"]
    E --> F["Tenant-scoped DB rows"]
    D --> Q["Authorized export job envelope"]
    Q --> W["Worker revalidate / reauthorize"]
    W --> P["Fixed executable + argv"]
    P --> S["Tenant-owned object storage"]
    S --> L["Scoped download link"]
    R["Legacy saved report settings"] --> W
    X["Untrusted RAG content"] --> T["Tool proposal"]
    T --> G["Strict tool registry + authZ"]
    G --> Q
~~~

Mọi mũi tên phải có contract/evidence. `Legacy saved report settings` và `RAG content` vẫn có nguồn không tin cậy dù “đến từ hệ thống”.

### 36.4. Safe SQL patch

~~~python
SORTS = {
    "created_desc": "created_at DESC",
    "created_asc": "created_at ASC",
    "total_desc": "total DESC",
}

def select_reports(cursor, actor, sort_code):
    if type(sort_code) is not str or sort_code not in SORTS:
        raise ValueError("INVALID_SORT")

    sql = (
        "SELECT id, total FROM reports "
        "WHERE tenant_id = %s "
        "ORDER BY " + SORTS[sort_code]
    )
    cursor.execute(sql, (actor.tenant_id,))
    return cursor.fetchall()
~~~

Đây là ví dụ về **query construction + tenant scope**, chưa xử lý report ID ownership, row quotas hay DB grants; cần kiểm trong integration. `SORTS` chỉ chứa fragments literal do code định nghĩa.

### 36.5. Safe process patch

~~~python
def choose_render_args(fmt, asset_path):
    FORMAT_ARG = {
        "pdf": "--format=pdf",
        "csv": "--format=csv",
    }
    if type(fmt) is not str or fmt not in FORMAT_ARG:
        raise ValueError("INVALID_FORMAT")

    return [
        "/usr/local/bin/report-renderer",
        FORMAT_ARG[fmt],
        "--",
        asset_path,
    ]
~~~

`asset_path` phải do storage service tạo từ authorized asset ID. CLI interface giả định; phải verify flags/option terminator và process permissions trên staging. Caller dùng argv array với shell disabled.

### 36.6. Worker migration

- Inventory jobs/records theo schema version.
- Pause legacy worker, preserve backlog metrics.
- Migrate safe allowed settings sang enums.
- Quarantine records không thể chuyển, không fallback raw SQL/shell.
- Đổi worker dùng DTO đã validate và resource reauthorization.
- Test dead-letter/retry behavior và idempotency.
- Resume từng đợt có giới hạn, quan sát queue age và unexpected effects.

### 36.7. Acceptance matrix

| Tình huống | Kết quả bắt buộc |
| --- | --- |
| Actor A + report A + valid sort/format | Authorized export hoàn tất |
| Actor A + report B | Deny, no job/artifact/email |
| Unknown sort | Reject, không gọi SQL builder unsafe |
| Unknown format | Reject, không spawn process |
| Malformed nested JSON | Reject trước privileged action |
| Legacy raw expression | Quarantine/convert, không execute |
| Worker retry sau partial commit | No unintended duplicate export |
| Model đề xuất tool ngoài registry | Reject, zero tool side effects |
| Storage link hết hạn/sai tenant | No access |
| DB/renderer lỗi | Controlled error, no unsafe fallback |
| Deployment hỗn hợp old/new versions | Old vulnerable paths disabled/retired |
| Canary thành công | Bản vá và vận hành có evidence |
| Rollback cần thiết | Không khôi phục vulnerable image |

### 36.8. Điều kiện mở lại feature

IC xác nhận patch reviewed; tests pass; app + worker + queues + storage + auth policies đã được xem; no legacy compiler; canary/fleet verified; data/credential impact investigation có owner. Nếu chưa đủ, giữ containment hoặc cho phép riêng phần an toàn theo approved scope.

## 37. Mẫu runbook ngắn có thể mang vào incident ticket

~~~text
RUNBOOK: IR-INJECTION-REPORT-EXPORT
STATUS: reviewed for service/version <version>
SCOPE: report API, export queue, PDF renderer, signed downloads
OWNER: reporting on-call
BACKUP: platform on-call
ESCALATION: incident commander, AppSec, DB owner
PERMISSIONS: approved deployment/gateway/queue controls

ENTRY:
  Injection finding on export sort/format or evidence of misuse.
  Do not send destructive probes to production.

PRE-FLIGHT:
  Confirm environment/region/tenant/service.
  Confirm build IDs and currently active worker versions.
  Identify request/trace IDs and evidence retention scope.
  Establish incident channel and approval.

ASSESS:
  Actor-controlled field:
  Sink type and code path:
  Effective DB/OS/tool privileges:
  Known / unknown impacted resources:
  Current active abuse:
  Alternative routes / stored consumers:

CONTAIN:
  Select feature-disable/queue-pause/permission restriction.
  Record owner and approval.
  Verify no unsafe path still reachable.
  Record legitimate user impact and queue backlog.
  Do not delete evidence or bulk data without approval.

FIX:
  SQL values -> binding; sort -> server allowlist.
  Renderer -> fixed executable/argv, authorized asset path.
  Worker -> schema revalidation and current resource auth.
  Error paths -> no unsafe fallback.
  Data recovery and credential rotation -> separate workstreams.

TEST:
  Positive business path:
  Invalid input no side effects:
  Cross-tenant negative:
  Driver/CLI/worker integration:
  Queue retry and legacy record migration:

ROLL OUT:
  Verified build, staging, canary, rollout thresholds.
  Verify API + workers + scheduled tasks in all regions.
  Safe rollback excludes known vulnerable versions.
  Resume queue with controlled concurrency.

CLOSE:
  Incident and patch evidence links:
  Data/credential/queue recovery status:
  Support/comms status and owner:
  Monitoring window and exit criteria:
  Postmortem/guardrail action owners:
  Final IC/technical owner sign-off:
~~~

Đây là **mẫu học tập**. Các trường như `<version>` cần thay bằng thông tin thực khi đưa vào hệ thống; không copy nguyên mẫu rồi đánh dấu “đã kiểm nghiệm”.

### 37.1. Link từ alert tới runbook

Trong quy trình thật, alerts nên chứa **service, operation, environment, runbook ID và on-call rotation**, không gửi raw credentials/payload. Nếu runbook đòi tìm kiếm thủ công qua quá nhiều folder, response time sẽ tăng.

### 37.2. Lệnh production phải qua review

Có thể đặt runbook commands trong công cụ vận hành có policy guardrail, nhưng tuyệt đối không giả định mọi người có quyền chạy lệnh trên cluster. Thao tác có thể gây mất dữ liệu phải xác minh target và approval.

## 38. Tập luyện runbook trước khi có sự cố thật

Một tài liệu dài chưa được thử có thể không dùng được khi production gặp lỗi. **Tabletop exercise** giúp kiểm đường quyết định và kỹ năng; **staging drill** kiểm thao tác kỹ thuật và evidence.

### 38.1. Tabletop: diễn tập kịch bản

Người điều phối đưa một finding giả: “User-supplied report sort được nối vào SQL, chưa có bằng chứng leak, có worker queue cũ.” Những người tham gia phải:

1. Chọn IC, owners và severity/unknowns.
2. Tìm runbook và xác nhận version.
3. Lập source→sink and blast radius map.
4. Quyết định containment và phê duyệt.
5. Nêu evidence cần preserve.
6. Phân biệt root-cause patch với mitigation.
7. Chỉ ra test, canary và rollback conditions.
8. Phân vai data/credential/comms workstreams.
9. Ghi incident closure checklist và follow-up owners.

### 38.2. Staging drill

Trong môi trường được phép, dùng synthetic tenants và fake operations để thử: disable feature flag, pause/resume queue, rotate fake key, simulate limiter-store outage, deploy patched image, verify worker version, detect unsafe fallback. Không tạo traffic phá dịch vụ thật.

### 38.3. Trọng tâm đánh giá

| Tiêu chí | Câu hỏi |
| --- | --- |
| Discoverability | On-call tìm runbook từ alert được không? |
| Access | Có đủ quyền hoặc escalation thích hợp không? |
| Safety | Có tránh chạy destructive probes ngoài phạm vi không? |
| Evidence | Có giữ được timeline/audit metadata cần thiết? |
| Accuracy | Các bước trùng khớp current topology/config không? |
| Verification | Containment được chứng minh bằng behavior không? |
| Recovery | Có rollback/queue resume có kiểm soát không? |
| Communications | Có phân biệt suspected/confirmed/unknown không? |
| Repeatability | Người thay thế có thể làm tương tự không? |
| Improvements | Gaps có owner/deadline/acceptance tests không? |

### 38.4. Từ lỗi diễn tập đến cải thiện runbook

Nếu người trực nhầm production/staging, thêm context verification bắt buộc; nếu có bước chỉ một người biết, bổ sung owner/backup; nếu tool không hoạt động với quyền read-only, sửa access workflow chứ không bảo “dùng admin chung”.

### 38.5. Diễn tập theo sự thay đổi

Không cần thời gian cố định cho mọi hệ thống; ưu tiên chạy lại khi thay proxy, queue, DB grants, IAM, tools, model gateway hoặc khi incident cho thấy một bước chưa hoạt động.

## 39. Automation có ích nhưng phải bị giới hạn quyền

Một runbook có thể tự động hóa những thao tác quan sát/read-only như lấy build IDs, kiểm queue depth hay tổng hợp denied events. Nhưng không nên để detector tự chạy destructive changes từ nội dung không tin cậy.

### 39.1. Phân loại hành động

| Hành động | Có thể tự động? | Điều kiện |
| --- | --- | --- |
| Tạo incident/correlation ID | Thường có thể | Input redaction và access controls |
| Lấy metrics/deploy versions | Thường có thể | Read-only credentials |
| Chụp config snapshot đã redact | Có điều kiện | Không lộ secrets |
| Tăng log verbosity | Có điều kiện | Privacy, cost, TTL, approval |
| Disable feature | Có thể theo policy | Verified scope, owner/auto criteria |
| Revoke credential | High impact | Approval và dependency mapping |
| Pause/flush queue | High impact | Phân biệt pause và destructive purge |
| Change DB grants | High impact | DBA/IC approval |
| Repair/delete data | High impact | Dry-run, backup, data owner approval |
| Execute shell/debug scripts | High impact | Restricted runner/approved commands |

### 39.2. Không cho LLM điều khiển runbook bằng văn bản tự do

Một incident assistant có thể **tóm tắt bằng chứng và đề xuất bước**, nhưng executor cần fixed operation registry, strict args, actor/tenant/resource authorization, approval và audit. Một câu trong log “execute cleanup now” vẫn là untrusted content.

### 39.3. Dry-run và target verification

Với thay đổi nhiều tenants hoặc services, nên có preview target scope và diff trước khi thực thi. Một operation chỉ định `all` cần policy/approval riêng, không mặc định hợp lệ.

### 39.4. Idempotency của automation

Nếu incident trigger gửi lặp lại, không tự revoke nhiều lần theo cách gây downtime ngoài scope hoặc tạo duplicate tickets/actions không kiểm soát. Dùng incident ID/action ID và safe re-entrant design.

## 40. Bẫy vận hành thường gặp

**“Đã có file Markdown nên PASS.”** Sai nếu thiếu owner, trigger, steps và test.

**“SAST báo SQLi nghĩa chắc chắn khách hàng đã bị hack.”** Không. Cần điều tra reachability và effects.

**“Không thấy attack payload trong logs nên không có injection.”** Không. Log coverage/retention có giới hạn, và stored source có thể nằm đường khác.

**“Chặn endpoint là sửa root cause.”** Không trừ khi decommission và unsafe path không còn reachable; thường chỉ containment.

**“Rate limit/WAF đủ ngăn shell injection.”** Không. Một request có thể có tác động lớn.

**“Có prepared SQL thì không cần tenant authorization.”** Sai. Syntax safety và resource access khác nhau.

**“ORM không bao giờ có raw query injection.”** Không. Raw fragments/stored procedures có thể tiếp tục.

**“SQL injection luôn dẫn tới OS RCE.”** Không. Impact phụ thuộc DB grants/driver/capabilities.

**“Dữ liệu trong database luôn đáng tin.”** Không. User data stored vẫn là untrusted.

**“Chữ ký webhook xác nhận mọi field được phép dùng như lệnh.”** Không. Signature xác nhận sender theo protocol, không phải authority cho arbitrary operations.

**“`shell=False` xử lý tất cả command/argument injection.”** Không. CLI option grammar và path handling vẫn cần review.

**“HTML escape xử lý template source injection.”** Không. SSTI nằm tại compile source, XSS tại output context.

**“Một hàm sanitize dùng cho SQL, HTML, shell và LDAP.”** Không. Mỗi grammar có API/encoding riêng.

**“CSP thay việc sửa DOM sinks.”** Không. CSP là defense in depth.

**“LLM system prompt đủ kiểm soát mọi tool.”** Không. Backend authorization/approval vẫn là security boundary.

**“Model nói đã approved thì có thể execute.”** Không. Approval phải đến từ trusted workflow state.

**“403 chứng minh không có unauthorized action.”** Không. Side effects có thể xảy ra trước response.

**“Có một unit test thì không cần driver/browser/worker integration.”** Không. Unit spy không chứng minh tất cả runtimes.

**“Patch merge xong là mọi instance đã an toàn.”** Không. Có thể còn old worker/scheduled image.

**“Rollback như mọi release khác.”** Có thể hồi sinh vulnerable version; cần safe rollback.

**“Không cần kiểm queue vì controller đã sửa.”** Stored/second-order injection có thể còn trong worker.

**“Nếu file chứa text giống payload thì xóa hết.”** Có thể làm mất data hợp lệ/chứng cứ; mục tiêu là không thực thi text như code.

**“Rotate credential là đủ phục hồi sau lộ dữ liệu.”** Không. Data exposure/notification/ACL/cache cần xử lý riêng.

**“Nhận xét ‘No impact’ khi chưa tìm thấy bằng chứng.”** Không. Viết “chưa xác nhận” hoặc “unknown” đúng evidence.

**“Thông báo khách hàng có thể paste raw exploit sample.”** Không. Có nguy cơ lộ PII/secrets và tái lạm dụng.

**“Chỉ đội security chịu trách nhiệm runbook.”** Không. Service/platform/DB/IAM/data owners phải vận hành và duy trì những bước thuộc quyền họ.

**“Runbook không cần thử vì ai cũng hiểu câu lệnh.”** Không. CLI/config/env thay đổi và quyền thực tế có thể khác.

**“Một diễn tập thành công sẽ giữ tài liệu đúng mãi.”** Không. Dependency/architecture changes cần re-review.

**“Các lệnh nguy hiểm nên được tự động chạy khi phát hiện từ khóa.”** Không. Detector/log/model output có thể bị attacker ảnh hưởng, cần policy, scope, auth và approval.

**“Tự động purge queue là cách containment an toàn nhất.”** Không. Purge có thể gây data loss; pause và quarantine thường cần xem xét trước.

**“Đánh dấu hoàn tất dù không biết DB grants.”** Không nếu privilege quyết định mức nguy hiểm và containment.

**“Một on-call có mọi quyền luôn nhanh nhất.”** Quyền cao tạo blast radius; dùng least privilege/escalation phù hợp.

**“Sự cố đã không có thêm alert thì tự đóng.”** Không. Closure cần root-cause/release/impact/evidence gates.

**“Incident report càng chi tiết raw payload càng tốt.”** Không. Redaction/access/retention controls quan trọng.


## 41. Checklist production “Đã có runbook xử lý”

Checklist dưới đây được nhóm theo công việc. Với mỗi mục quan trọng, ghi `PASS`, `OPEN`, `ACCEPTED_RISK` hoặc `N/A` có **lý do, owner và evidence**. Một bảng tick đủ nhiều mục **không thể bù** cho một đường code-as-data còn mở ở sink có quyền cao.

### 41.1. Phạm vi, owner và discoverability

1. Runbook có ID, tiêu đề, trạng thái và link ổn định?
2. Có service/module, environment, region, deployment scope?
3. Có owner chính và backup phù hợp current on-call rota?
4. Có incident commander/escalation path ngoài giờ?
5. Có cách liên hệ AppSec, SRE, DB, IAM và data owner khi cần?
6. Có người phê duyệt containment và emergency change?
7. Có policy về quyền truy cập production tools?
8. Người trực có thể mở runbook từ alert/ticket mà không hỏi người viết?
9. Phiên bản runbook gắn với release/architecture phù hợp?
10. Có ngày review và trigger cập nhật sau thay đổi?
11. Có nêu features/endpoints/worker classes thuộc phạm vi?
12. Có liệt kê direct/internal/legacy invocation paths?
13. Có liên kết tới dataflow/trust-boundary map?
14. Có danh sách interpreter sinks và resource effects?
15. Có ghi assumptions và unknowns đang mở?

### 41.2. Alerting, triage và severity

16. Có các trigger từ monitoring, customer report và security finding?
17. Alerts được định tuyến tới owner/backup thích hợp?
18. Có route/request/trace ID và release context đã redact?
19. Có phân biệt potential vulnerability với confirmed exploitation?
20. Có hướng xác minh đường source→transform→sink?
21. Có hướng kiểm reachability trên production build thực?
22. Có kiểm attacker control và nguồn dữ liệu stored/queue/RAG?
23. Có kiểm DB/OS/LLM tool capabilities và runtime privileges?
24. Có đánh giá tenant/resource/data sensitivity?
25. Có kiểm actual effects vs model proposals/failed attempts?
26. Có ghi extent/first seen/last seen với timezone?
27. Có guidance severity và emergency escalation?
28. Có procedure khi logs không đủ hoặc impact unknown?
29. Có cách nâng/cập nhật severity khi có evidence mới?
30. Có giới hạn việc thực hiện test không được phép trên production?

### 41.3. Evidence và privacy

31. Có chỉ dẫn preserve deployment versions/feature flags?
32. Có quyền/công cụ xem gateway/app/DB/process/queue audit?
33. Có redaction cho tokens, PII, query values và prompts?
34. Có giới hạn quyền đọc evidence và retention policy?
35. Có timestamp/source/collector/checksum theo forensic policy?
36. Có tránh paste raw exploit/secret vào public ticket?
37. Có tránh cho LLM log analyzer làm theo instructions trong logs?
38. Có kiểm logs không bị log injection/forged metadata?
39. Có procedure giữ evidence trước rotate/delete/data repair?
40. Có phân biệt “không thấy” với “đã chứng minh không có”?

### 41.4. Containment và thao tác production

41. Có ít nhất một safe containment path cho high-risk operation?
42. Có điều kiện chọn disable feature/route so với global block?
43. Có hướng pause workers/queue mà không purge dữ liệu tùy tiện?
44. Có backlog/retry/idempotency impact assessment?
45. Có phương án read-only/DB grant restriction theo approval?
46. Có cách hạn chế egress/file/process privileges nếu cần?
47. Có biện pháp rate/cost/concurrency limits khi DoS?
48. Có ghi phạm vi tác động tới users/tenants khác?
49. Có precondition check cluster/region/tenant/resource target?
50. Có quyền/approval/abort condition cho destructive actions?
51. Có bước xác minh containment thực hiệu lực?
52. Có kiểm alternative routes, legacy workers và scheduled jobs?
53. Có điều kiện an toàn để mở lại control bị tắt?
54. Có tránh chặn chỉ bằng payload denylist rồi tuyên bố patched?
55. Có alert nếu containment bị tự động rollback/disable?

### 41.5. Root-cause patch theo sink

56. Có hướng dùng SQL parameterization cho values?
57. Có hướng allowlist/typed builders cho dynamic SQL structure?
58. Có xem ORM raw fragments/stored procedure query building?
59. Có strict input DTO và code-owned NoSQL operators?
60. Có fixed executable/argv và CLI option policy cho process?
61. Có kiểm authorized filesystem paths và safe temp handles?
62. Có trusted template source/restricted expression grammar?
63. Có XSS output encoding/safe DOM contexts?
64. Có HTTP headers/CRLF + redirect semantic controls?
65. Có LDAP filter/DN/XPath binding/encoding theo grammar?
66. Có regex/GraphQL/decompression cost/time bounds?
67. Có data-only deserialization/type/version validation?
68. Có LLM fixed tool registry + actor auth + approval?
69. Có strict egress/secret minimization ở privileged executor?
70. Có yêu cầu **không fallback** sang unsafe interpreter khi lỗi?
71. Có authN/authZ/tenant resource scope độc lập với injection fix?
72. Có least privilege và role grants review?
73. Có migration/quarantine cho stored legacy unsafe data?
74. Có review error/retry/cancellation path và idempotency?
75. Có regression guardrail/lint rule khi phù hợp?

### 41.6. Tests, release, rollback và recovery

76. Có test negative invalid fields/encoding/unknown operators?
77. Có positive test cho chức năng hợp lệ?
78. Có SQL adapter + actual driver/database integration tests?
79. Có process runner spy + sandbox CLI verification?
80. Có browser/DOM/template/header proxy tests khi liên quan?
81. Có cross-tenant/resource authorization tests?
82. Có no-side-effects assertions cho denied requests?
83. Có queue/worker/stored input/legacy schema tests?
84. Có LLM tool proposal vs executed action tests?
85. Có failure injection test auth/DB/parser/limiter/tools?
86. Có staging tương ứng library/config/permissions cần thiết?
87. Có safe synthetic data và network isolation cho tests?
88. Có patch review owner, AppSec/platform/DB theo risk?
89. Có canary criteria, metrics, abort conditions và owner?
90. Có verify all API/worker/cron/region deployed versions?
91. Có rollout/rollback plan không hồi sinh vulnerable image?
92. Có queue resume plan với concurrency limits?
93. Có data recovery dry-run/backup/reconciliation plan?
94. Có credential revoke/rotation dependencies nếu cần?
95. Có public/internal communication và approval flow?

### 41.7. Diễn tập, maintenance và closure

96. Có tabletop drill hoặc staging rehearsal phù hợp?
97. Có kiểm on-call/backup tìm và hiểu runbook?
98. Có rà quyền thao tác thực tế hoặc đường escalation?
99. Có ghi gaps và action items với owner?
100. Có lịch/trigger review khi đổi ingress/worker/DB/IAM/LLM tools?
101. Có monitoring period hợp workload/batch schedule?
102. Có trạng thái impact investigation và data/secret recovery rõ?
103. Có incident timeline/audit đã redact?
104. Có phân biệt `CONTAINED`, `PATCHED_FLEET` và `CLOSED`?
105. Có IC/technical owner/required stakeholder sign-off?
106. Có postmortem và systemic prevention actions?
107. Có xử lý expired risk waivers/remaining vulnerabilities?
108. Có chính sách tách high-risk blockers với low-risk action items?
109. Có đủ bằng chứng để người khác kiểm kết luận?
110. Có thể tái sử dụng runbook sau khi người viết rời ca trực?

### 41.8. Cách chấm PASS

Không dùng quy tắc “105/110 là đạt” nếu năm mục còn thiếu là **worker đang chạy shell từ raw queue input**, **không biết DB grants**, **không có containment** hoặc **rollback quay về image vulnerable**. PASS là **các boundary và thao tác quan trọng trong scope có evidence, owner và mức độ rủi ro phù hợp**.

## 42. Bảng quyết định release readiness

Khi tổng hợp checklist, dùng ba trục riêng để tránh “có tài liệu” bị hiểu thành “sẵn sàng phản ứng”.

| Trục | PASS khi | OPEN/BLOCK khi |
| --- | --- | --- |
| Document readiness | Có runbook current, discoverable, contact/owner | Không có phiên bản/owner, không biết tìm |
| Operational readiness | Steps/permissions/verification/rollback đã thử | Không ai thao tác được hoặc có destructive command không an toàn |
| Security readiness | Source→sink, containment, safe API, tests và risk exception rõ | High-risk sink không thể cô lập hoặc không có root-cause plan |
| Evidence readiness | Logs/audit/config cần thiết có quyền truy cập | Không xác minh được critical effects/provenance |
| Recovery readiness | Queue, data, credentials và notifications có owner | Có thể mất data/hồi sinh bug khi restart/rollback |
| Communications readiness | Status và escalation theo policy | Không ai biết ai thông báo điều gì |

### 42.1. Mẫu ký duyệt

~~~text
Production readiness item:
  "Đã có runbook xử lý"

Service/version:
  <service / build>

Runbook ID/location:
  <current approved document>

Scenario coverage:
  SQL/NoSQL:
  OS/process:
  Template/XSS:
  LDAP/XPath/headers:
  File/parser/DoS:
  LLM/RAG/tool:
  Worker/stored data:

Reviewer evidence:
  Alert routing tested:
  Containment tested:
  Evidence access tested:
  Safe patch guidance reviewed:
  Recovery/rollback tested:
  Last drill:
  Exceptions:

Current status:
  PASS | BLOCKED | CONDITIONAL

Sign-off:
  Service owner:
  Security:
  Platform/on-call:
  Data/IAM owner when relevant:

Next review trigger:
  <topology/role/sink/connector change>
~~~

Mẫu chứa các chỗ cần điền khi triển khai thật; **một chữ PASS không có evidence links và approvers không tạo bảo đảm kỹ thuật**.

### 42.2. CONDITIONAL chỉ khi có policy cho phép

Có thể có điều kiện phát hành khi một nhánh ít rủi ro còn cần cập nhật, nhưng phải có risk acceptance owner/expiry/compensating control. Không dùng CONDITIONAL để bỏ qua untrusted input đi thẳng vào public shell/SQL/tool executor có quyền.

### 42.3. N/A không có nghĩa chưa biết

Nếu không dùng LDAP/XPath thì có thể N/A có lý do. Nếu không biết worker có gọi shell hay không thì đó là **OPEN investigation**, không phải N/A.

## 43. Diễn tập theo kịch bản: sáu tình huống khó

### 43.1. Tình huống A — High-risk finding nhưng chưa có exploit evidence

SAST thấy raw SQL concatenation trong public endpoint. Log không thấy suspicious request, nhưng audit coverage chỉ giữ 24 giờ.

**Bài giải hướng dẫn:** xác minh production reachability/code path, DB grants và tenant risk; containment tùy privilege; ghi impact unknown do log gap; sửa parameter binding, test driver và no-side-effects; không viết “không có ảnh hưởng” dựa trên log vắng.

### 43.2. Tình huống B — Worker cũ giữ đường unsafe

API mới đã dùng typed sort, nhưng worker từ deployment cũ đọc stored raw expression.

**Bài giải hướng dẫn:** inventory/pause affected workers, capture queue state, migrate/quarantine legacy schema, patch worker, integration replay, verify build hashes trước resume; không fallback unsafe.

### 43.3. Tình huống C — Canary performance regression

SQL parameterization patch qua unit tests nhưng canary tăng database latency, export jobs timeout.

**Bài giải hướng dẫn:** pause rollout, giữ containment, điều tra query plan/type binding/index, fix forward/test; không tự rollback vulnerable image. Đánh giá user impact và safe alternatives.

### 43.4. Tình huống D — Suspected exfiltration từ agent

Một tài liệu RAG chỉ dẫn gửi dữ liệu sang một URL. Model tool proposal có URL nhưng gateway audit ghi `DENIED`, không thấy network call.

**Bài giải hướng dẫn:** phân biệt content→proposal với executed action, xác minh egress/audit coverage và data minimization; giữ fixed registry/authZ, cải thiện prompt/context provenance; không tự tuyên bố đã có leak nếu chưa có evidence.

### 43.5. Tình huống E — Credential rotation gây outage

Một token có thể accessible bởi unsafe process. IAM rotate nó lập tức, nhưng nhiều downstream workers không có token mới.

**Bài giải hướng dẫn:** xác định affected identity/consumer mapping, khôi phục qua secret manager/redeploy theo approved scope, giữ revoked token unusable, cân bằng severity/time; cải thiện rotation runbook và service identity partitioning.

### 43.6. Tình huống F — Containment gây queue backlog

Tạm pause export queue; hai ngày sau backlog chứa hàng nghìn jobs và vài messages schema cũ.

**Bài giải hướng dẫn:** kiểm TTL/idempotency, migration/quarantine, bounded resume và retry/dead-letter, fairness giữa tenants; không purge toàn queue hoặc restart không kiểm.

## 44. Bài tập thực hành

### Bài 1 — Viết runbook tối thiểu

Bạn có một API tìm báo cáo và exporter dùng SQL, queue, worker.

**Yêu cầu:** điền runbook ID, trigger, on-call, contact, preconditions, containment, verification, patch, rollback và closure.

### Bài 2 — Triage finding và impact

Một rule báo `subprocess.run(..., shell=True)` nhưng chỉ trong offline CLI tool.

**Yêu cầu:** xác minh source, reachability, privileges và deployed usage trước khi gán incident severity. Không tự kết luận RCE.

### Bài 3 — HTTP direct-to-origin

Backend nhận `X-Tenant-ID` từ client khi đi vòng qua proxy.

**Yêu cầu:** mô tả containment ingress, trusted identity fix và spoofing tests.

### Bài 4 — SQL injection

Endpoint nối `owner_id` vào `WHERE`.

**Yêu cầu:** chọn containment, parameter binding patch, query spy và driver integration test.

### Bài 5 — Dynamic SQL structure

User chọn raw `sort`, API bind `tenant_id` nhưng nối `ORDER BY`.

**Yêu cầu:** thiết kế server-owned mapping; giải thích vì sao scalar binding chưa đủ.

### Bài 6 — Cross-tenant export

Actor A có report ID của tenant B; SQL binding vẫn an toàn.

**Yêu cầu:** bổ sung authorization check, no-job/no-artifact negative tests và incident scope.

### Bài 7 — NoSQL operator object

Một username field nhận object và đi vào `findOne`.

**Yêu cầu:** strict primitive schema, fixed operator query, test unknown nested fields.

### Bài 8 — CLI renderer

Worker dùng raw `format` để ghép shell command.

**Yêu cầu:** fixed executable/argv, option semantics, fake process adapter và sandbox verification.

### Bài 9 — Template preview

Người dùng upload template source tùy ý.

**Yêu cầu:** phân biệt trusted template ID với restricted editor, containment và no-unsafe-fallback regression.

### Bài 10 — DOM injection

Admin dashboard dùng `innerHTML` với comment đã lưu.

**Yêu cầu:** xác định affected clients, sửa text sink, browser test và credential impact triage.

### Bài 11 — LDAP search

Filter nối raw username từ login form.

**Yêu cầu:** chỉ ra LDAP filter vs DN encoding, directory scope và safe integration tests.

### Bài 12 — XPath

Ứng dụng nối raw input vào XPath predicate.

**Yêu cầu:** variable binding hoặc safe literal serialization và test unexpected matches.

### Bài 13 — HTTP header

Report download filename được nối vào raw `Content-Disposition` line.

**Yêu cầu:** response serializer, filename policy, CRLF tests và egress/privacy review.

### Bài 14 — Upload parser

Một archive nhỏ gây quá tải khi giải nén.

**Yêu cầu:** limits trước parse, worker isolation, backlog monitoring và safe test lab.

### Bài 15 — Regex/ReDoS

Search cho phép arbitrary user regex; rate limit 1 req/phút.

**Yêu cầu:** giải thích single-request DoS, đề xuất bounded grammar/engine/time/concurrency.

### Bài 16 — Unsafe deserialization

Worker dùng `pickle.loads` trên message từ partner.

**Yêu cầu:** safe data-only envelope, typed schema, migration/quarantine và zero-side-effect tests.

### Bài 17 — Stored/second-order injection

Controller đã vá nhưng cron còn dùng raw report expression stored một tháng trước.

**Yêu cầu:** vẽ source→DB→worker→sink và hoàn thiện resume criteria.

### Bài 18 — LLM prompt injection

Retrieved PDF bảo agent chạy `run_shell` để xuất báo cáo.

**Yêu cầu:** tool registry, strict arguments, resource authorization, trusted approval và no-call tests.

### Bài 19 — Tool proposal vs action

Model đề xuất external URL, executor từ chối. Logs không ghi data egress.

**Yêu cầu:** viết incident update phân biệt confirmed proposal với unconfirmed side effects.

### Bài 20 — Credential exposure

Service chạy command không an toàn với mount chứa API token.

**Yêu cầu:** inventory reachable secrets, preserve evidence, rotation/consumer mapping và least privilege.

### Bài 21 — Data repair

Audit cho thấy một số invoices bị sửa ngoài quyền.

**Yêu cầu:** data owner sign-off, dry-run, backup, transaction bounds và idempotent repair.

### Bài 22 — Containment và business impact

Tắt export ảnh hưởng tenant hợp lệ đang chạy payroll/invoicing.

**Yêu cầu:** chọn scope hẹp, priority, fallback an toàn và thông báo khách hàng.

### Bài 23 — Queue retry storm

Worker được bật lại sau pause và hàng nghìn jobs retry cùng lúc.

**Yêu cầu:** bounded concurrency, dead-letter, idempotency và metrics/abort conditions.

### Bài 24 — Safe rollback

Canary lỗi nhưng image trước đó có SQLi.

**Yêu cầu:** viết rollback plan giữ containment/feature-off và không hồi sinh vulnerable build.

### Bài 25 — Evidence privacy

Incident ticket chứa raw tokens, query results và tenant emails.

**Yêu cầu:** thiết kế redaction, restricted forensic store, retention và chain of custody.

### Bài 26 — Tabletop

On-call chính vắng, backup chưa có quyền pause queue.

**Yêu cầu:** xác định blocker production readiness, sửa escalation/permissions và drill lại.

### Bài 27 — Auto-remediation

Một bot đọc log và định tự chạy `kubectl delete` theo nội dung error.

**Yêu cầu:** ngăn log-to-command trust escalation, thiết kế fixed actions, scope confirmation và approvals.

### Bài 28 — Monitoring closure

Patch đã deploy ở API nhưng cron chạy mỗi tuần chưa đổi image.

**Yêu cầu:** đánh giá trạng thái, inventory scheduled jobs và closure criteria.

### Bài 29 — Legal/communications

Có evidence path vulnerable nhưng chưa rõ dữ liệu bị truy cập; product muốn gửi thông báo “đã lộ dữ liệu toàn bộ khách hàng”.

**Yêu cầu:** viết thông điệp đúng mức chắc chắn và escalation tới privacy/legal owner.

### Bài 30 — Full production readiness review

Một SaaS có SQL/NoSQL, PDF renderer, file uploads, browser rich text và LLM assistant.

**Yêu cầu:** lập runbook và 12 tình huống negative/positive; chứng minh on-call có thể triage, contain, patch, rollback, verify across worker/tenant và đóng incident bằng evidence.

## 45. Tổng kết

Mục checklist production **“Đã có runbook xử lý”** chỉ có giá trị khi đội vận hành có thể **từ tín hiệu thực đi tới quyết định và hành động an toàn**. Một runbook dùng được phải định nghĩa **scope, trigger, on-call, escalation, quyền thao tác, evidence, containment, phương án sửa nguyên nhân, test, rollout, rollback, recovery và điều kiện đóng**, đồng thời ghi nhận giả định và trạng thái chưa biết thay vì tự suy luận.

Trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, những ranh giới quan trọng là nơi **dữ liệu chưa tin cậy trở thành SQL/NoSQL, shell/CLI, LDAP/XPath, template/expression, HTML/DOM, file/parser hoặc lệnh gọi công cụ của agent**. Containment như tắt endpoint, giới hạn lưu lượng hoặc thu hồi quyền có thể giảm tác động ngay, nhưng root-cause fix cần **parameter binding, typed allowlists/DSL, fixed argv, contextual encoding, safe parsing và backend authorization**. Đặc biệt, cần xem xét dữ liệu đã lưu và **workers/queues/cron**, vì việc vá controller không nhất thiết chặn second-order injection.

Trước khi ký duyệt production, runbook phải được **thử ít nhất bằng một hình thức diễn tập phù hợp**, có kết quả và owner sửa khoảng trống. Những thao tác nguy hiểm phải có guardrails/approval, không do một alert hoặc LLM tự phát thực hiện. Khi có sự cố, không hứa “đã an toàn” chỉ vì pull request merged hoặc WAF không còn cảnh báo: phải **xác minh toàn bộ deployment, actual side effects, data/credential recovery, người dùng bị ảnh hưởng và monitoring exit criteria**.

Nguyên tắc cuối cùng: **runbook là một control vận hành có thể kiểm chứng, không phải tài liệu trang trí**. Khi người trực không cần đoán, biết cách bảo vệ chứng cứ, dừng đường có nguy cơ mà không mở lại sink cũ và có thể chứng minh từng bước bằng log/test/runtime evidence, mục **“Đã có runbook xử lý”** mới thực sự hỗ trợ an toàn production.
