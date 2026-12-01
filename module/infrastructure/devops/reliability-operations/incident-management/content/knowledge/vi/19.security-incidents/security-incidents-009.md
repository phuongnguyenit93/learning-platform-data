# Xác định điều kiện bàn giao, phục hồi và theo dõi sau sự cố bảo mật

> **Chương:** Sự cố bảo mật  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Trọng tâm:** Một sự cố bảo mật không kết thúc chỉ vì cảnh báo đã im lặng hoặc dịch vụ trả HTTP 200 trở lại. Tổ chức cần xác minh rủi ro đã được kiểm soát, phục hồi dịch vụ và dữ liệu an toàn, chuyển giao phần việc còn tồn cho đúng chủ sở hữu, duy trì giám sát tăng cường và khép lại các hành động cải tiến. Bài học xây dựng tiêu chí bàn giao giữa Security Incident Response và đội vận hành, điều kiện phục hồi, risk acceptance, theo dõi sau sự cố và post-incident review theo cách không đổ lỗi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt các trạng thái **contained, eradicated, service restored, stabilized, residual risk accepted, incident closed** và giải thích bằng chứng cần có cho từng trạng thái.
2. Xác định tiêu chí thoát khỏi giai đoạn ứng phó khẩn cấp (*exit criteria*) theo rủi ro bảo mật, tác động người dùng, tính đúng đắn dữ liệu và khả năng quan sát.
3. Thiết kế quy trình bàn giao từ Security Incident Lead/Incident Commander sang Service Owner, SRE, Data Owner và nhóm theo dõi dài hạn.
4. Tạo gói handoff có timeline, phạm vi, quyết định, evidence references, trạng thái kiểm soát, giới hạn điều tra, residual risks, owner và deadline.
5. Lập kế hoạch eradication và recovery đáng tin cậy: xử lý identity/credential, cấu hình, artifact, persistence, backup, dependency và đường truy cập tương đương.
6. Kiểm chứng khôi phục bằng synthetic, SLI/SLO, domain outcomes, data reconciliation, audit freshness và security validation.
7. Thiết lập heightened monitoring/hypercare với ngưỡng, người trực, thời gian, điều kiện escalation và tiêu chí kết thúc.
8. Quản lý ngoại lệ, risk acceptance, temporary controls và quyền break-glass có thời hạn, phê duyệt và audit.
9. Tổ chức post-incident review, action tracking, runbook updates, tabletop và kiểm tra hiệu lực.
10. Đánh giá sự cố theo điều kiện và thông tin có tại thời điểm quyết định, tránh hindsight bias và đổ lỗi cá nhân.

## 2. Bàn giao là một quyết định vận hành có bằng chứng

Khi sự cố được phát hiện, Incident Command tập trung giảm thiệt hại và kiểm soát rủi ro đang diễn ra. Khi tình hình ổn định hơn, các nhóm cần chuyển từ nhịp phản ứng khẩn cấp sang công việc phục hồi và theo dõi có kế hoạch.

Bàn giao quá sớm có thể khiến quyền truy cập trái phép, persistence, session cũ hoặc dữ liệu sai vẫn tồn tại. Bàn giao quá muộn có thể làm đội incident trở thành điểm nghẽn, không rõ ai chịu trách nhiệm cho công việc dài hạn và không giải phóng được năng lực ứng phó.

Một lần bàn giao tốt trả lời được:

- **Điều gì đã xảy ra?** Các sự kiện và tác động đã xác minh, khoảng thời gian và phạm vi.
- **Điều gì đã được kiểm soát?** Biện pháp containment nào có hiệu lực, ở đâu và theo bằng chứng nào.
- **Điều gì còn chưa biết?** Khoảng mù telemetry, nguồn chưa đối chiếu, actor/session/tenant chưa rõ.
- **Dịch vụ đã phục hồi tới mức nào?** Hành trình người dùng, dữ liệu, backlog, SLI và residual.
- **Ai nhận phần việc còn lại?** Owner có thẩm quyền, deadline, acceptance criteria và đường escalation.
- **Điều gì sẽ khiến incident được mở lại?** Trigger, ngưỡng và người quyết định.

Bàn giao không phải là chuyển một ticket cho đội khác. Đó là chuyển **trách nhiệm, ngữ cảnh, quyền quyết định và nghĩa vụ theo dõi** mà không làm mất những rủi ro còn tồn.

## 3. Các trạng thái cần tách biệt

| Trạng thái | Ý nghĩa | Bằng chứng điển hình |
| --- | --- | --- |
| **Detected / Declared** | Có tín hiệu đủ để kích hoạt quy trình | Alert, report, triage và incident declaration |
| **Contained** | Đường gây hại đã bị hạn chế đủ theo mục tiêu containment | Effective deny, isolation, access restriction và telemetry phù hợp |
| **Eradicated** | Nguyên nhân/persistence đã được xử lý trong phạm vi xác định | Artifact/config/identity remediation, scan và kiểm tra đường tái xâm nhập |
| **Service restored** | Chức năng và hành trình người dùng đã hoạt động trở lại theo tiêu chí | Synthetic, SLI, domain outcome và xác nhận service owner |
| **Stabilized** | Dịch vụ duy trì ổn định qua cửa sổ quan sát phù hợp | Error/latency/queue/correctness ổn định và không có dấu hiệu tái diễn |
| **Transferred** | Chủ sở hữu mới đã nhận rõ trách nhiệm và công việc tồn | Handoff được chấp nhận, owner/deadline/escalation rõ |
| **Closed** | Các điều kiện đóng theo policy đã đạt hoặc phần tồn được quản lý đúng thẩm quyền | Closure decision, residual register, approvals và follow-up ownership |

Các trạng thái có thể chồng lấn theo hệ thống và loại sự cố. Ví dụ, dịch vụ có thể được phục hồi trước khi điều tra xác định đầy đủ nguồn gốc. Khi đó cần ghi rõ **service restored** nhưng **security investigation remains open/under follow-up**. Không ép mọi hoạt động vào một nhãn “resolved”.

## 4. Ba đường công việc sau containment

```mermaid
flowchart TD
    A[Security incident detected] --> B[Incident Command + containment]
    B --> C[Security assurance]
    B --> D[Service and data recovery]
    B --> E[Evidence and investigation]
    C --> F[Eradication and access validation]
    D --> G[Restore, reconcile and stabilize]
    E --> H[Scope, timeline and unknowns]
    F --> I[Joint exit review]
    G --> I
    H --> I
    I --> J{Handoff criteria met?}
    J -- No --> K[Keep incident command / assign focused response]
    K --> C
    K --> D
    K --> E
    J -- Yes --> L[Accepted handoff + heightened monitoring]
    L --> M[Follow-up, review and improvements]
    M --> N[Close by policy]
```

Ba đường có thể chạy song song nhưng cần trao đổi bằng evidence references và một timeline thống nhất. Security assurance xác nhận rủi ro; service/data recovery xác nhận trải nghiệm và tính đúng; evidence/investigation duy trì provenance và các câu hỏi còn mở.

## 5. Exit criteria: điều kiện chuyển khỏi nhịp ứng phó khẩn

Không có một bộ tiêu chí chung cho mọi incident. Trước khi bàn giao, Incident Commander và Security Incident Lead cần xác định các gate theo severity, loại dữ liệu, blast radius, độ tin cậy của nguồn và mức rủi ro còn lại.

### 5.1. Bộ gate tối thiểu

| Gate | Câu hỏi phải trả lời | Owner xác nhận |
| --- | --- | --- |
| **G1 — Threat control** | Hành vi gây hại đã bị chặn trong phạm vi đã xác minh? | Security Incident Lead |
| **G2 — Identity and access** | Credential, session, role, key và đường truy cập liên quan đã được xử lý? | IAM/Security Owner |
| **G3 — Eradication** | Persistence, vulnerable path, malicious artifact/config đã được loại bỏ hoặc quản lý? | Security + Platform/Service |
| **G4 — Service recovery** | Các hành trình quan trọng hoạt động đúng và đạt ngưỡng? | Service Owner/SRE |
| **G5 — Data integrity** | Dữ liệu, giao dịch, queue và đối soát đã có kết quả/owner? | Data/Domain Owner |
| **G6 — Observability** | Log, alert, audit, notification và nguồn độc lập đủ mới/đủ coverage? | Security/Observability |
| **G7 — Evidence** | Chứng cứ được bảo toàn, giới hạn và access control được ghi? | Evidence/Forensics Lead |
| **G8 — Residual risk** | Rủi ro chưa giải quyết có owner, control, deadline và approver? | Risk Owner/IC |
| **G9 — Handoff** | Đội nhận hiểu tình trạng, nhận trách nhiệm và có khả năng thực hiện? | Receiving Owner |
| **G10 — Communications** | Nhóm cần biết đã nhận update/hướng dẫn đã duyệt? | Communications/IC |

Một gate không đạt không nhất thiết buộc mọi dịch vụ tiếp tục ngừng hoạt động. Nó có thể yêu cầu giữ một phần containment, hạn chế một chức năng, tăng giám sát hoặc giữ incident ở trạng thái điều tra. Quyết định phải nêu **phạm vi cho phép và rủi ro chấp nhận**, không đánh dấu toàn hệ thống là an toàn.

### 5.2. Exit criteria phải đo được

Tránh tiêu chí mơ hồ như “không còn dấu hiệu bất thường”. Hãy định nghĩa:

- Nguồn audit nào phải hoạt động và freshness tối đa bao nhiêu.
- Những identity/resource/region/tenant nào thuộc phạm vi xác minh.
- Phép thử nào phải bị từ chối và phép thử hợp lệ nào phải thành công.
- SLI/domain journey nào cần đạt, trong bao lâu và với cỡ mẫu nào.
- Backlog/transaction nào cần đối soát, ai xác nhận và cutoff nào được dùng.
- Residual risk nào có thể bàn giao, ai có quyền chấp nhận và khi nào review.

Ví dụ: “Không có old-key usage trong audit đủ mới của ba account đã kiểm tra” cụ thể hơn “không còn hoạt động lạ”. Nhưng vẫn phải nêu các account/region chưa có audit, nếu có.

## 6. Containment không đồng nghĩa eradication

Containment hạn chế khả năng gây hại. Nó không tự loại bỏ nguyên nhân hoặc mọi persistence.

| Biện pháp containment | Câu hỏi eradication tiếp theo |
| --- | --- |
| Disable một API key | Có key khác, token đã cấp, session hoặc role path tương đương? |
| Isolate một host | Có persistence, image độc hại, identity hoặc lateral movement sang host khác? |
| Block một IP/domain | Có endpoint khác, DNS alias, alternate route hoặc credential-based access? |
| Tạm khóa account | Có session còn sống, service principal, recovery factor hoặc delegated permission? |
| Chặn một API route | Có route/version/region khác cùng lỗi authorization? |
| Dừng pipeline CI/CD | Artifact đã phát hành, runner identity và signing key có còn tin cậy? |
| Tắt integration | Queue, retry, webhook secret và dữ liệu pending được xử lý thế nào? |

Khi bàn giao, phải ghi rõ biện pháp nào chỉ là **temporary containment**, biện pháp nào là **permanent remediation**, và điều kiện/owner để loại bỏ kiểm soát tạm.

## 7. Eradication: xác minh nguyên nhân và đường tái diễn

Eradication cần được thiết kế theo threat model của incident, không chỉ theo biểu hiện đầu tiên.

### 7.1. Các lớp cần rà soát

1. **Identity:** user, service principal, workload identity, role, delegated access.
2. **Credentials:** key, password, token, certificate, SSH key, recovery factor.
3. **Sessions:** access/refresh token, active session, connection pool, cached credentials.
4. **Persistence:** scheduled task, startup config, webhook, OAuth grant, service, runner, backdoor.
5. **Artifact:** image, package, build output, script, plugin, deployment bundle.
6. **Configuration:** IAM policy, network rule, trust relationship, admission policy, feature flag.
7. **Data plane:** database access, object permissions, queue subscriptions, replication, exports.
8. **Control plane:** audit settings, log forwarding, retention, admin role và management API.
9. **Third parties:** partner credential, integration app, support account và vendor access.
10. **Recovery systems:** backup, snapshot, golden image, DR environment và restore automation.

### 7.2. Không khẳng định “đã loại bỏ hoàn toàn” khi phạm vi chưa đầy đủ

Nếu có region, account, endpoint hoặc partner source chưa kiểm chứng, ghi chính xác:

- Phạm vi đã rà soát.
- Phạm vi chưa thể rà soát.
- Lý do và tác động của khoảng trống.
- Biện pháp bù đang áp dụng.
- Người chịu trách nhiệm và deadline hoàn tất.

Một finding chưa xác định được nguồn gốc có thể vẫn được bàn giao nếu threat đã được kiểm soát theo tiêu chí, nhưng phải ghi rõ đây là **unknown có quản lý**, không phải root cause đã đóng.

## 8. Identity, credential và quyền truy cập sau sự cố

Một trong các nguyên nhân phổ biến khiến incident tái diễn là quyền khẩn hoặc credential cũ vẫn còn tồn tại sau khi đội đã chuyển sang công việc bình thường.

### 8.1. Checklist identity/access

- Xác nhận credential nghi compromise đã bị revoke/disable theo issuer semantics.
- Xác minh token/session/refresh token và connection còn hiệu lực được xử lý.
- Kiểm tra key/role/trust path khác có cùng năng lực gây hại.
- Rà lại privilege được cấp trong lúc ứng phó.
- Thu hồi break-glass và quyền tạm sau khi không còn cần.
- Kiểm tra service accounts, CI runner, support/vendor accounts và automation.
- Xác nhận quyền mới theo least privilege và owner.
- Đảm bảo audit access/revoke đủ mới và có coverage.
- Kiểm tra consumer hợp lệ đã chuyển sang credential mới.
- Ghi exception còn lại và ngày hết hạn.

### 8.2. Bảng theo dõi quyền tạm

| Access grant | Lý do | Approver | Owner | Expiry/review | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| Break-glass role A | Khôi phục audit collector | Security + Platform | Platform on-call | Hết khi verify xong | Thu hồi cần xác nhận |
| Vendor support access | Đối chiếu provider request | Partner/Security | Partner Owner | Mốc theo hợp đồng | Đang review |
| Temporary admin policy | Containment khẩn | IC/Security theo policy | IAM Owner | Review trong cửa sổ ngắn | Chờ thu hồi |
| Elevated read access | Đối soát dữ liệu | Data Owner | Data Ops | Kết thúc task | Cần access audit |

Không để một quyền “tạm” tồn tại vô thời hạn vì quên ticket. Hệ thống nên có expiry, owner và cảnh báo; nếu cần gia hạn, phải có lý do và phê duyệt mới.

## 9. Phục hồi dịch vụ từ nguồn đáng tin

Sau containment, đội vận hành cần chắc chắn rằng service được dựng lại từ **artifact, identity, config và dữ liệu đủ tin cậy**.

### 9.1. Các câu hỏi trước restore

- Image/package đang triển khai có provenance và digest đã xác minh?
- Build pipeline/runner/signing key có nằm trong blast radius?
- Golden image hoặc backup có thể chứa persistence?
- IAM role và secret references có được tái cấp theo chính sách?
- Network/DNS/service mesh/trust configuration có còn đường truy cập cũ?
- Feature flag hoặc emergency block nào phải giữ?
- Restore có ghi đè dữ liệu hợp lệ phát sinh sau cutoff?
- Có đủ capacity và dependency để xử lý backlog?
- Synthetic có đo đúng hành trình quan trọng?
- Có owner xác nhận domain correctness?

### 9.2. Các bước recovery có kiểm soát

1. Xác định nguồn phục hồi và trust assumptions.
2. Tạo bản triển khai/restore plan với scope và change authority.
3. Kiểm tra artifact, config, identity và secret version.
4. Phục hồi vào một cohort/region có thể quan sát khi phù hợp.
5. Chạy health, auth, authorization và synthetic tests.
6. Mở rộng traffic theo gate và failure domain.
7. Đối soát giao dịch, queue, replay và dữ liệu.
8. Giữ monitoring tăng cường và điều kiện dừng/rollback rõ.
9. Thu hồi temporary controls khi đã có xác nhận.
10. Ghi mốc, owner, kết quả và phần chưa thể kiểm chứng.

### 9.3. Rollback không được tái sử dụng nguyên nhân compromise

Nếu image, credential, account hoặc policy cũ bị nghi xâm nhập, rollback về trạng thái cũ có thể mở lại đường gây hại. Chỉ dùng phương án rollback khi Security/Service Owner xác nhận nó **không tái đưa thành phần bị nghi vấn** vào production. Nếu không có rollback an toàn, cần một recovery path khác và chấp nhận service impact được quản trị.

## 10. Phục hồi dữ liệu và đối soát nghiệp vụ

Dịch vụ hoạt động trở lại chưa đủ nếu dữ liệu bị mất, trùng, sai quyền hoặc chưa xử lý hết giao dịch pending.

### 10.1. Những trạng thái cần kiểm tra

- **Pending:** đã nhận nhưng chưa có kết quả cuối.
- **Committed:** kết quả đã được ghi nhận theo nguồn có thẩm quyền.
- **Failed:** thất bại được xác nhận và có cách xử lý.
- **Unknown:** không đủ bằng chứng xác định kết quả.
- **Duplicate:** cùng thao tác được thực hiện nhiều lần.
- **Replayed:** event được xử lý lại có kiểm soát.
- **Reconciled:** kết quả đã được đối chiếu với nguồn chuẩn.

### 10.2. Quy trình đối soát

1. Chốt cutoff/time window và nguồn dữ liệu có thẩm quyền.
2. Xác định danh sách operation/event IDs bị ảnh hưởng.
3. Phân loại pending/committed/failed/unknown.
4. Kiểm tra idempotency trước khi retry/replay.
5. So sánh với provider/ledger/partner nếu nghiệp vụ yêu cầu.
6. Xử lý record lỗi theo quy trình được duyệt.
7. Ghi kết quả, số lượng, sai lệch và exception.
8. Data Owner xác nhận correctness và residual.
9. Không xóa queue/DLQ hoặc thay đổi lịch sử để làm dashboard sạch.
10. Theo dõi các tác vụ chạy theo lịch chưa đến thời điểm thực thi.

### 10.3. Ví dụ bảng reconciliation

| Cohort | Tổng operation | Confirmed success | Confirmed failure | Pending/unknown | Duplicate được xác nhận |
| --- | ---: | ---: | ---: | ---: | ---: |
| Region A, 09:00–09:30 | 1.200 | 1.110 | 30 | 60 | 0 |
| Region B, 09:00–09:30 | 850 | 820 | 10 | 20 | 0 |
| Batch reconciliation | 400 | 392 | 3 | 5 | 0 |

Các số chỉ minh họa. Không coi phép tính tổng tự động là bằng chứng correctness; cần kiểm tra định nghĩa, nguồn, idempotency và trạng thái cuối. “Không có duplicate được ghi nhận” khác với “đã chứng minh không có duplicate” nếu nguồn audit thiếu.

## 11. Xác minh service restored bằng outcome end-to-end

Một health endpoint xanh có thể chỉ xác nhận process đang sống. Một API gateway 2xx có thể trả lời trước khi giao dịch được hoàn tất.

| Lớp xác minh | Ví dụ | Owner |
| --- | --- | --- |
| **Infrastructure** | Pod/VM, CPU, memory, disk, network | Platform/SRE |
| **Application** | Error rate, latency, readiness, dependency health | Service Owner |
| **Authentication/authorization** | User/workload được phép thành công, quyền không hợp lệ bị từ chối | IAM/Security + Service |
| **Synthetic journey** | Đăng nhập, tạo booking, callback, xác nhận kết quả | SRE/QA/Domain |
| **Data correctness** | Ledger, event count, idempotency, tenant boundary | Data/Domain Owner |
| **Customer outcome** | Ticket trend, failed transactions, support reports | Support/Business Owner |
| **Security outcome** | Old credential denied, suspicious path contained, audit fresh | Security Incident Lead |

### 11.1. Định nghĩa SLI phục hồi

Ví dụ với giao dịch thanh toán:

\[
\text{Completion success rate} =
\frac{\text{giao dịch hợp lệ hoàn tất đúng hạn}}
{\text{giao dịch hợp lệ đã đến hạn}}.
\]

Phải định nghĩa “đến hạn”, cách xử lý retry, cancellation, duplicate và cohort. Đừng dùng tổng request 2xx làm thay thế nếu hệ thống xác nhận nghiệp vụ ở bước sau.

### 11.2. Phải kiểm tra cả allow và deny

Một hệ thống phục hồi tốt cần chứng minh:

- Người dùng/workload hợp lệ thực hiện đúng hành động được phép.
- Principal không hợp lệ hoặc ngoài scope bị từ chối.
- Cross-tenant access vẫn bị chặn.
- Legacy credential hoặc session bị nghi vấn không còn đường sử dụng trong phạm vi xác minh.
- Audit ghi nhận cả allow/deny và nguồn thu đang hoạt động.

Chỉ kiểm tra “new key hoạt động” có thể bỏ sót quyền quá rộng. Chỉ kiểm tra “old key bị từ chối” có thể bỏ sót việc service hợp lệ cũng bị khóa.

## 12. Khôi phục observability và tin cậy của telemetry

Một incident không thể được coi là ổn định nếu hệ thống không quan sát được rủi ro liên quan.

### 12.1. Những nguồn cần xác nhận

- Application logs và metrics.
- Identity provider và cloud audit.
- Kubernetes/control plane audit.
- EDR/host/runtime telemetry.
- Database access/audit.
- CI/CD, artifact provenance và deploy events.
- Network/DNS/proxy/egress.
- Queue, DLQ và event streaming.
- Provider/partner logs.
- Alert routing, paging, on-call ACK và status integrations.

### 12.2. Ba thuộc tính cần theo dõi

| Thuộc tính | Câu hỏi | Cách xác minh |
| --- | --- | --- |
| **Presence** | Nguồn kỳ vọng có gửi dữ liệu? | Inventory, heartbeat, source count |
| **Freshness** | Dữ liệu đến có kịp thời? | Last event, ingest lag, queue age |
| **Completeness** | Có đủ account/region/event class? | Expected partitions, drop counters, reconciliation |

Không diễn giải “không có alert” là “không có hành vi bất thường” khi collector, rule hoặc notification chưa hoạt động.

### 12.3. PromQL minh họa cho audit freshness

Giả sử metric `security_audit_last_event_timestamp_seconds` ghi thời gian event gần nhất:

```promql
time() -
security_audit_last_event_timestamp_seconds{
  environment="production",
  source="identity-provider"
} > 300
```

Phép so sánh chỉ minh họa stale source. Cần xử lý trường hợp metric vắng mặt, từng region/account mất riêng lẻ, scrape hỏng và low-volume source. Kết hợp expected-source inventory và alert absence; không đặt ngưỡng 300 giây làm chuẩn cho mọi hệ thống.

## 13. Heightened monitoring và hypercare

Sau khi mở lại traffic, nên có một giai đoạn theo dõi tăng cường với mục tiêu và điều kiện kết thúc rõ. Hypercare không phải một trạng thái mơ hồ kéo dài vô hạn.

### 13.1. Nội dung kế hoạch

| Trường | Câu hỏi |
| --- | --- |
| **Scope** | Service, region, tenant, identity, provider hoặc data flow nào? |
| **Duration** | Cửa sổ theo dõi dựa trên traffic, batch và threat behavior nào? |
| **Signals** | SLI, auth errors, audit, queue, data correctness, EDR, access attempts? |
| **Thresholds** | Ngưỡng cảnh báo, escalation và dừng mở rộng? |
| **Owners** | Ai trực, ai quyết định và ai thay thế khi handoff? |
| **Cadence** | Bao lâu review dashboard, audit và residual register? |
| **Exit criteria** | Điều kiện kết thúc hypercare và ai phê duyệt? |
| **Reopen trigger** | Dấu hiệu nào mở lại incident hoặc kích hoạt incident mới? |

### 13.2. Ví dụ cửa sổ quan sát

Một service có batch mỗi 4 giờ và một job đối soát hằng ngày. Cửa sổ 30 phút không đủ để xác nhận mọi luồng đã phục hồi. Kế hoạch cần bao gồm ít nhất một lần chạy có kiểm soát hoặc một phương pháp kiểm chứng tương đương được Data Owner chấp nhận; các batch ít xảy ra hơn có thể vẫn là follow-up có owner nếu chưa tới lịch. Thời lượng phải dựa trên kiến trúc và risk, không dùng một con số cố định cho mọi incident.

### 13.3. Không tạo cảnh báo vô hạn

Heightened monitoring nên tăng độ nhạy có mục tiêu, thêm nguồn độc lập hoặc review thủ công khi cần. Cảnh báo phải có owner, action và expiry/review; nếu không, alert fatigue sẽ làm giảm khả năng phát hiện tín hiệu thật.

## 14. Điều kiện kết thúc hypercare

Có thể kết thúc theo dõi tăng cường khi:

- Các SLI quan trọng đạt ngưỡng qua cửa sổ phù hợp với chu kỳ tải/batch.
- Synthetic journeys và business outcomes đạt.
- Queue/backlog và giao dịch tồn được xử lý hoặc có owner/ETA được chấp nhận.
- Audit/telemetry đủ presence, freshness và coverage cho phạm vi yêu cầu.
- Không có dấu hiệu tái diễn theo các detection criteria đã thống nhất.
- Temporary access, credential và containment controls đã được xử lý hoặc bàn giao có thời hạn.
- Residual risk có risk owner và review date.
- Service Owner/SRE và Security chấp thuận theo thẩm quyền.
- On-call và support đã nhận handoff/runbook.

Nếu một nguồn quan sát quan trọng vẫn thiếu, cần ghi risk acceptance và control bù theo policy; không đơn giản tắt alert hoặc kết thúc hypercare.

## 15. Residual risk register: quản lý điều chưa thể đóng

Không phải mọi câu hỏi điều tra đều có thể giải quyết trong ca incident. Một residual risk có thể được bàn giao nếu được mô tả và quản lý đúng.

### 15.1. Trường cần có

| Trường | Nội dung |
| --- | --- |
| **Risk ID** | Mã duy nhất liên kết incident |
| **Description** | Điều chưa được giải quyết, không dùng câu mơ hồ |
| **Scope** | Account/region/service/data/identity/time window |
| **Evidence** | Reference, confidence và nguồn |
| **Impact** | Điều gì có thể xảy ra và mức độ |
| **Existing controls** | Biện pháp đang giảm rủi ro |
| **Gap/uncertainty** | Điều chưa biết và lý do |
| **Owner** | Người/nhóm chịu trách nhiệm |
| **Due/review date** | Hạn xử lý và mốc xem xét |
| **Escalation trigger** | Khi nào mở lại hoặc nâng severity |
| **Risk approver** | Người có thẩm quyền chấp nhận nếu chưa xử lý |
| **Closure evidence** | Bằng chứng để đóng risk |

### 15.2. Ví dụ residual register

| ID | Residual | Control tạm | Owner | Hạn/review | Trigger |
| --- | --- | --- | --- | --- | --- |
| R-01 | Audit region-b thiếu 12 phút dữ liệu | Đối chiếu provider audit và alert tăng cường | Security Observability | 2 ngày | Nguồn độc lập cho thấy activity |
| R-02 | Batch cuối ngày chưa chạy sau credential rotation | Kiểm tra lần chạy kế tiếp, giữ đối soát thủ công | Data Ops | Trước batch | Auth failure hoặc mismatch |
| R-03 | Vendor support grant còn cần cho điều tra | Scope read-only, audit và expiry | Partner Owner | 24 giờ review | Scope mở rộng/usage lạ |

Ví dụ chỉ để minh họa cách quản lý. Mốc thời gian thực tế phải theo policy và risk. **Không dùng risk register để hợp thức hóa việc bỏ qua remediation bắt buộc.**

## 16. Risk acceptance và temporary exception

Risk acceptance là quyết định có thẩm quyền rằng một rủi ro còn tồn được chấp nhận trong phạm vi, thời gian và điều kiện cụ thể. Nó không biến rủi ro thành an toàn và không thay thế nghĩa vụ bắt buộc.

### 16.1. Phiếu risk acceptance

```yaml
risk_id: "R-SEC-2026-014"
incident_id: "SEC-2026-018"
description: "Audit coverage for one region remains incomplete"
scope:
  services: ["orders-api"]
  regions: ["region-b"]
  time_window: "2026-12-01T02:00:00Z/2026-12-01T02:20:00Z"
known_impact: "No confirmed impact from available evidence"
unknowns:
  - "Source events during collector gap"
compensating_controls:
  - "Independent provider audit review"
  - "Heightened access monitoring"
owner_role: "security-observability-owner"
risk_approver_role: "authorized-risk-owner"
accepted_until_utc: "2026-12-03T02:00:00Z"
review_at_utc: "2026-12-02T02:00:00Z"
reopen_triggers:
  - "New evidence of access in the affected window"
  - "Audit coverage fails again"
closure_evidence: "Pending"
```

Không điền thông tin nhạy cảm hoặc kết luận pháp lý vào biểu mẫu rộng. Approval phải được lưu trong hệ thống chính thức, gắn với người có quyền và policy version.

### 16.2. Không chấp nhận mọi rủi ro bằng quyết định IC

Incident Commander điều phối và có thể có quyền chấp nhận một số operational trade-offs theo quy chế. Nhưng một số quyết định cần Security, Data Owner, Privacy/Legal, executive risk owner hoặc regulator/contract process. Phải biết **ai có thẩm quyền cho loại rủi ro đó**.

## 17. Handoff package: những gì đội nhận phải có

### 17.1. Cấu trúc bàn giao

1. **Incident identity:** ID, severity, thời điểm declare và current state.
2. **Executive summary:** điều gì xảy ra, tác động đã xác minh và quyết định quan trọng.
3. **Scope:** service, account, region, tenant, identity, data class và time window.
4. **Timeline:** detected, containment, recovery, communication và các mốc evidence.
5. **Threat status:** indicators, containment, eradication và confidence.
6. **Actions completed:** thay đổi, owner, change reference và kết quả.
7. **Service status:** SLI/SLO, synthetic, user journeys, backlog và residual.
8. **Data status:** reconciliation, pending/unknown, source of truth và cutoff.
9. **Observability:** nguồn audit hoạt động, freshness, completeness và gaps.
10. **Evidence references:** manifest, custody, access policy và limitations.
11. **Residual risks:** risk IDs, controls, owner, deadline, approver.
12. **Next actions:** ưu tiên, acceptance criteria, dependencies và escalation.
13. **Communications:** audience đã thông báo, nội dung/version, next update.
14. **Contacts:** IC/SIL/Service/Data/Partner owner và on-call escalation.
15. **Acceptance:** người giao, người nhận, thời điểm và phạm vi trách nhiệm.

### 17.2. Handoff không chuyển raw secrets

Gói bàn giao dùng reference cho secret/evidence. Người nhận xin quyền truy cập theo quy trình; không copy credential, private key, PII hoặc forensic dump vào file tổng hợp.

## 18. RACI cho chuyển giao và phục hồi

| Hoạt động | IC | Security Lead | SRE/Service | IAM/Platform | Data Owner | Risk Owner |
| --- | --- | --- | --- | --- | --- | --- |
| Đánh giá containment | A/C | **A/R** trong security scope | C | R | I | I |
| Eradication | C | A/C | R | R | C | I |
| Service recovery | C | C | **A/R** | R | C | I |
| Data reconciliation | I | C | R | I | **A/R** | I |
| Evidence/unknowns | C | A | C | R/C | C | I |
| Residual risk acceptance | C | C | C | C | C | **A** theo authority |
| Handoff package | A/C | R | R | C | R | I |
| Nhận trách nhiệm vận hành | I | C | **A** receiving service owner | R | A trong data scope | I |
| Kết thúc hypercare | C | A/C | A/R | C | C | I |
| Incident closure | **A** theo policy | Security sign-off | Service sign-off | C | Data sign-off | C/A theo quy chế |

R = thực hiện, A = chịu trách nhiệm cuối, C = tham vấn, I = thông báo. Bảng cần được điều chỉnh theo cấu trúc thực tế; mỗi quyết định cần một approver có thẩm quyền rõ.

## 19. Họp bàn giao: agenda 20–30 phút

Một buổi handoff nên tập trung vào các quyết định và công việc còn tồn, không đọc lại toàn bộ chat.

1. **5 phút — trạng thái:** incident state, service state, security state, evidence state.
2. **5 phút — scope và bằng chứng:** phạm vi đã xác minh, nguồn thiếu, confidence.
3. **5 phút — phục hồi:** SLI, data reconciliation, backlog, controls còn bật.
4. **5 phút — residual:** risk IDs, temporary grants, deadlines, escalation triggers.
5. **5 phút — nhận trách nhiệm:** receiving owner xác nhận task, quyền, năng lực và cadence.
6. **Cuối buổi — quyết định:** handoff accepted, accepted with conditions hoặc rejected with reason.

### 19.1. Điều kiện người nhận chấp nhận

Người nhận phải có:

- Quyền và công cụ cần thiết.
- On-call/owner cụ thể và người thay thế.
- Ngữ cảnh cùng evidence references.
- Deadline và tiêu chí nghiệm thu.
- Cơ chế gọi lại Security/IC.
- Sự đồng thuận về risk và temporary controls.

Nếu người nhận không đủ năng lực hoặc quyền, chưa phải handoff hoàn chỉnh. IC cần tìm owner khác, bổ sung hỗ trợ hoặc giữ phần incident trong nhịp ứng phó.

## 20. Mẫu handoff record

```yaml
handoff_id: "HO-SEC-2026-018-01"
incident_id: "SEC-2026-018"
handoff_type: "security_to_service_followup"
created_at_utc: "2026-12-01T04:00:00Z"
current_state:
  security: "contained_with_followup"
  service: "restored_under_hypercare"
  investigation: "ongoing"
scope:
  services: ["checkout-callback", "refund-status"]
  regions: ["region-a", "region-b"]
completed:
  - "Old integration credential revoked and denial verified for tested paths"
  - "New credential deployed to identified active consumers"
open_items:
  - id: "R-01"
    owner_role: "security-observability-owner"
    due_utc: "2026-12-03T02:00:00Z"
  - id: "R-02"
    owner_role: "payments-data-owner"
    due_utc: "2026-12-01T18:00:00Z"
evidence_refs:
  - "EVD-2026-042"
  - "EVD-2026-043"
receiving_owner_role: "payments-service-owner"
acceptance:
  status: "pending"
  accepted_at_utc: null
  conditions: []
reopen_triggers:
  - "Old credential usage observed"
  - "Cross-tenant access signal"
  - "Completion SLI breaches agreed threshold"
```

Mẫu minh họa; không điền raw secret hoặc thông tin cá nhân. Trạng thái accepted chỉ được ghi sau khi receiving owner xác nhận.

## 21. Handoff theo nhiều cấp độ

Không phải mọi phần việc đều phải chuyển cùng lúc.

### 21.1. Service recovery handoff

Dành cho SRE/Service Owner khi chức năng cần được phục hồi và ổn định. Cần scope, mitigation, trusted artifact/config, SLI, data backlog, temporary controls và rollback guard.

### 21.2. Security investigation handoff

Dành cho Security/Forensics khi còn xác minh actor, scope, evidence gap, persistence hoặc nghĩa vụ liên quan. Cần chain of custody, access policy, timeline, hypotheses và câu hỏi mở.

### 21.3. Business/data handoff

Dành cho Data/Domain/Support khi cần reconciliation, customer remediation, refunds, account actions hoặc support guidance. Cần danh sách cohort/operation reference có quyền, cutoff, source of truth và tiêu chí hoàn tất.

### 21.4. Risk ownership handoff

Dành cho người có quyền chấp nhận/giảm rủi ro. Cần risk description, impact, uncertainty, controls, expiry, review, triggers và approver.

Một incident có thể chuyển service recovery sang SRE nhưng giữ security investigation ở trạng thái mở. Hãy liên kết các workstream bằng incident ID và risk IDs, không gom thành một task không rõ owner.

## 22. Communication khi chuyển trạng thái

Khi bàn giao, các nhóm cần thông báo đúng mức:

- Nội bộ incident: ai nhận trách nhiệm, việc gì còn tồn, next review.
- On-call/service team: mitigation, monitoring, rollback guard và escalation.
- Security: scope, evidence gaps, access controls và investigation owner.
- Data/Support: giao dịch pending, hướng dẫn người dùng, deadline.
- Executive: service state, security state, residual risk và quyết định cần thiết.
- Khách hàng/đối tác: thông tin đã xác minh, workaround, cập nhật và tác động còn lại.

### 22.1. Mẫu cập nhật sau containment

```text
Incident: SEC-2026-018
As of: [UTC]
Security: Containment đã được xác minh trong phạm vi [scope].
Service: [restored/degraded] theo SLI và synthetic [reference].
Data: [reconciled/pending/unknown] với owner [role].
Evidence: [preserved/limited], các nguồn thiếu [scope].
Handoff: [receiving owner] nhận [workstream] lúc [time].
Residual: [risk IDs], controls [summary], review [time].
Reopen trigger: [conditions].
Next update: [time + channel].
```

Không thông báo “mọi thứ đã an toàn” khi chỉ có một workstream đạt điều kiện.

## 23. Theo dõi sau sự cố: follow-up register

Một incident lớn thường để lại các hành động ở nhiều nhóm. Không nên để chúng nằm rải rác trong chat hoặc chỉ trong postmortem.

### 23.1. Nhóm follow-up

- **Security:** scope, credential cleanup, persistence, detections, access review.
- **Reliability:** SLI, capacity, failover, queue, retry, error handling.
- **Data:** reconciliation, correctness, retention, restore validation.
- **Platform:** IAM, secret delivery, cluster, network, backup, artifact provenance.
- **Observability:** source coverage, alert routing, audit freshness, dashboards.
- **People/process:** escalation, role clarity, training, handoff, vendor contacts.
- **Customer/business:** notification, support backlog, account remediation.
- **Governance:** risk acceptance, legal/privacy actions, contract follow-up.

### 23.2. Action register

| ID | Action | Owner | Priority | Due | Acceptance test | Status |
| --- | --- | --- | --- | --- | --- | --- |
| A-01 | Tách credential dùng chung theo service | IAM/Service Owner | High | Date agreed | Mỗi consumer có identity/scope riêng | Open |
| A-02 | Alert khi audit source mất theo từng account | Observability | High | Date agreed | Tabletop làm mất một partition và alert tới on-call | Open |
| A-03 | Bổ sung synthetic callback end-to-end | SRE | High | Date agreed | Test phát hiện 202 nhưng callback không hoàn tất | Open |
| A-04 | Tự động hết hạn quyền break-glass | Platform | Medium | Date agreed | Quyền hết hạn, audit và cảnh báo review | Open |

Mọi action cần owner cụ thể, deadline, acceptance test và nơi theo dõi. “Security team sẽ cải thiện monitoring” không đủ để nghiệm thu.

## 24. Post-incident review không đổ lỗi

Mục đích của review là hiểu điều kiện kỹ thuật, tổ chức và thông tin đã dẫn đến incident, rồi cải thiện hệ thống. Không đánh giá quyết định chỉ bằng kết quả cuối cùng khi người ra quyết định không có các dữ kiện đó tại thời điểm hành động.

### 24.1. Câu hỏi review

1. Điều gì xảy ra theo timeline đã xác minh?
2. Tín hiệu đầu tiên là gì, ai nhận và khi nào?
3. Các điều kiện nào khiến incident kéo dài hoặc blast radius tăng?
4. Containment nào có hiệu lực và bằng chứng nào hỗ trợ?
5. Quyết định nào có đánh đổi availability, security hoặc correctness?
6. Các nguồn audit/monitoring có đủ presence, freshness, completeness?
7. Người trực có đủ quyền, runbook và thông tin?
8. Bàn giao có rõ owner, scope, residual và acceptance?
9. Service/data recovery đã kiểm chứng tới đâu?
10. Những cải tiến nào có thể ngăn, phát hiện hoặc giảm tác động lần sau?

### 24.2. Ngôn ngữ không đổ lỗi

Tránh: “Kỹ sư quên revoke key nên incident kéo dài.”

Có thể viết: “Quy trình rotation không có bước kiểm chứng old-key usage theo từng consumer; inventory thiếu một batch theo lịch và quyền sở hữu integration chưa rõ. Vì vậy, key cũ tiếp tục được dùng sau khi các worker chính đã chuyển.”

Câu thứ hai mô tả cơ chế và mở ra hành động cụ thể.

### 24.3. Cấu trúc postmortem

- Summary và impact.
- Timeline với event/detection/decision/action/recovery.
- Detection và response.
- Root causes/contributing factors ở mức có bằng chứng.
- Containment, eradication và recovery outcomes.
- Evidence limitations và unknowns.
- Handoff/residual risk.
- Customer/partner communication.
- What went well / what made work harder.
- Action items, owners, due dates và acceptance tests.
- Review date và cách xác nhận hiệu quả.

## 25. Kiểm tra action items sau khi giao

Action item hoàn thành về trạng thái ticket chưa chắc đã giảm rủi ro.

| Loại hành động | Kiểm tra hiệu lực |
| --- | --- |
| Thêm alert | Tạo tín hiệu test và xác minh paging tới đúng người |
| Tách credential | Kiểm tra scope, consumer inventory và old credential denial |
| Sửa authorization | Chạy test allow/deny, cross-tenant và regression |
| Thêm log | Xác minh không chứa secret/PII, freshness và expected-source coverage |
| Cải tiến runbook | Diễn tập trong môi trường an toàn, đo được kết quả |
| Thay đổi quyền | Audit effective permissions và expiry |
| Backup/restore | Restore test và data integrity verification |
| Cải tiến handoff | Receiving team chấp nhận package và thực hiện một follow-up task |

Gắn action với risk ID hoặc failure mode. Khi test thất bại, mở lại action và xem lại mức ưu tiên; không đổi status sang done chỉ vì code đã merge.

## 26. Khi nào phải mở lại incident?

Một incident có thể cần mở lại hoặc tạo incident mới khi xuất hiện bằng chứng cho thấy containment/recovery không đạt, phạm vi mở rộng hoặc hậu quả chưa được kiểm soát.

### 26.1. Reopen triggers

- Credential/session bị revoke vẫn có usage được xác minh.
- Có dấu hiệu persistence hoặc cùng TTP xuất hiện lại trong phạm vi liên quan.
- Một account/region/tenant mới được xác định thuộc blast radius.
- Audit/telemetry quan trọng mất trở lại hoặc phát hiện bị can thiệp.
- Cross-tenant/authorization regression tái xuất hiện.
- SLI/domain completion vượt ngưỡng breach đã định.
- Data reconciliation phát hiện mất/trùng/sai giao dịch đáng kể.
- Temporary access hết hạn nhưng một service vẫn phụ thuộc.
- Partner xác nhận hoạt động nghi vấn mới.
- Risk acceptance hết hạn mà remediation chưa hoàn tất.

### 26.2. Reopen hay incident mới?

Dùng incident ID cũ khi đó là cùng sự kiện/response còn tiếp diễn theo policy. Tạo incident mới khi có sự kiện độc lập hoặc nguyên nhân khác, nhưng liên kết tới incident trước bằng reference. IC/Security xác định để tránh vừa phân mảnh timeline vừa gộp những sự kiện không liên quan.

## 27. Các lỗi bàn giao và phục hồi thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Đóng incident khi alert im lặng | Có thể do telemetry mất hoặc attacker đổi hành vi | Kiểm tra source health và independent evidence |
| Gộp service restored với security closed | Mất owner điều tra/residual | Dùng trạng thái riêng và workstream riêng |
| Chỉ gửi chat transcript cho đội nhận | Thiếu scope, quyết định, risk và acceptance | Handoff package có cấu trúc |
| Temporary admin không có expiry | Quyền tồn sau incident | Grant register, auto-expiry và access review |
| Rollback về image/credential cũ bị nghi compromise | Mở lại đường tấn công | Trusted recovery path và security clearance |
| Chỉ kiểm tra health endpoint | Domain journey hoặc dữ liệu vẫn lỗi | Synthetic E2E và reconciliation |
| Tắt heightened monitoring quá sớm | Không phát hiện tái diễn hoặc batch failure | Exit criteria theo traffic/chu kỳ |
| Risk acceptance không có deadline | Rủi ro bị bỏ quên | Approver, expiry, review và reopen trigger |
| Action item không có test | Không biết control có hiệu lực | Acceptance test và owner |
| Đổ lỗi người trực | Giảm báo cáo và không sửa hệ thống | Phân tích điều kiện và thiết kế |
| Không cập nhật Support/partner | Hướng dẫn cũ gây hành động sai | Audience matrix và communication owner |
| Bỏ qua DR/low-frequency consumers | Lỗi tái xuất hiện muộn | Inventory và kiểm chứng theo lịch |

## 28. Case study A: service đã xanh nhưng batch cuối ngày vẫn dùng credential cũ

### 28.1. Bối cảnh giả định

Một API key của provider bị nghi lộ. Security yêu cầu revoke ngay. Các worker checkout được chuyển sang key mới và synthetic test thành công. Dashboard API xanh. Tuy nhiên, batch reconciliation chạy mỗi ngày vẫn dùng key cũ trong cấu hình riêng.

| Mốc UTC | Quan sát | Quyết định/bằng chứng |
| --- | --- | --- |
| **08:00** | Security nhận cảnh báo credential có thể bị lộ | Tạo incident và phân vai |
| **08:12** | SIL duyệt revoke khẩn | Ghi authority và evidence refs |
| **08:15** | Provider xác nhận old key bị vô hiệu trong test scope | Chưa xác nhận mọi consumer |
| **08:30** | Checkout workers dùng new; synthetic pass | Service cohort chính phục hồi |
| **08:45** | API SLI trở lại ngưỡng | Chưa đủ để đóng |
| **09:00** | SRE kiểm kê consumer và phát hiện batch riêng | Mở residual R-01 |
| **12:00** | Batch test được chạy với new trong môi trường an toàn | Xác nhận auth và output |
| **23:00** | Batch production chạy và đối soát thành công | Data Owner ký xác nhận |
| **Ngày tiếp** | Audit cho thấy không còn old-key usage trong scope có coverage | Security xác nhận gate theo phạm vi |

### 28.2. Bài học

- “Tất cả pod đã chuyển” không có nghĩa mọi consumer đã chuyển.
- Handoff phải có low-frequency jobs và DR.
- Service SLI có thể xanh trong khi một workflow quan trọng chưa chạy.
- Exit criteria phải xét chu kỳ thực tế và business deadline.
- Risk register giúp giữ owner cho phần chưa thể kiểm chứng ngay.

## 29. Case study B: containment xong nhưng telemetry chưa đáng tin

### 29.1. Bối cảnh giả định

Một principal đặc quyền bị nghi sử dụng sai mục đích. Security đã giới hạn role và rotate credential. Tuy nhiên, collector audit của một account bị mất dữ liệu trong khoảng 18 phút. SRE xác nhận dịch vụ phục hồi, nhưng không thể kết luận phạm vi activity trong gap chỉ từ dashboard.

### 29.2. Bàn giao có điều kiện

- **Security:** xác nhận access path đã bị giới hạn, nhưng giữ investigation follow-up về account có gap.
- **Observability Owner:** khôi phục collector, kiểm tra config/audit, đối chiếu provider source và kiểm thử alert absence.
- **Service Owner:** xác nhận service restored và không có lỗi domain mới.
- **Data Owner:** kiểm tra access/data outcomes trong khoảng có thể đối chiếu.
- **Risk Owner:** chấp nhận residual nếu policy cho phép, kèm compensating controls và review deadline.
- **IC:** chỉ chuyển ownership khi receiving owner chấp nhận package và reopen triggers.

### 29.3. Bài học

Không tuyên bố “không có truy cập trái phép trong 18 phút” nếu nguồn chính thiếu dữ liệu. Có thể bàn giao service recovery trong khi giữ security investigation mở, miễn scope, uncertainty và owner được ghi rõ.

## 30. Case study C: phục hồi từ backup nhưng artifact phục hồi không đáng tin

### 30.1. Bối cảnh giả định

Một hệ thống bị sửa cấu hình và một số workload bị nghi cài artifact trái phép. Đội vận hành muốn khôi phục nhanh từ snapshot gần nhất. Security phát hiện snapshot được tạo sau thời điểm compromise ước lượng; pipeline build cũng nằm trong phạm vi nghi vấn.

### 30.2. Các câu hỏi trước restore

- Snapshot có chứa cấu hình hoặc persistence bị nghi?
- Artifact trong registry có provenance và digest đáng tin?
- Build runner/signing key có bị ảnh hưởng?
- Backup có bị sửa/xóa hoặc cùng trust boundary?
- Có clean source và đường build/restore được xác minh?
- Data cutoff có làm mất giao dịch hợp lệ sau snapshot?
- Có cách phục hồi data riêng với code/config không?

### 30.3. Hướng xử lý

Security và Platform chọn nguồn artifact đáng tin theo bằng chứng. Data Owner xác định cutoff, event replay và reconciliation. SRE phục hồi từng cohort, kiểm tra auth/authorization, synthetic và data correctness. Nếu chưa có nguồn backup đủ tin cậy, không tuyên bố eradication; cần giữ containment, xây dựng recovery path được duyệt và quản lý service impact.

## 31. Bài thực hành: quyết định bàn giao sau một security incident

### 31.1. Tình huống

Một nền tảng đặt vé có sự cố cross-tenant authorization. Security đã chặn route nghi vấn. SRE triển khai bản sửa và service SLI trở lại bình thường. Tuy nhiên:

- Audit region-b thiếu dữ liệu 12 phút.
- Một batch export theo lịch chưa chạy sau bản sửa.
- Hai break-glass grants vẫn còn active.
- Partner chưa xác nhận revoke credential cũ đã có hiệu lực ở mọi region.
- Data Owner xác nhận các record kiểm thử đã đúng, nhưng chưa đối soát toàn bộ cohort.
- Support vẫn nhận ticket từ một số khách hàng.
- Executive muốn đóng incident trong ngày.

**Yêu cầu:**

1. Xác định trạng thái riêng của security, service, evidence và data.
2. Đánh giá từng gate G1–G10: pass, conditional hay fail và bằng chứng.
3. Xác định những workstream có thể bàn giao ngay và phần nào cần giữ incident command.
4. Tạo residual risk register cho audit gap, batch export, break-glass và partner revoke.
5. Định nghĩa heightened monitoring và exit criteria phù hợp với batch.
6. Soạn handoff package cho Service Owner và Security follow-up owner.
7. Nêu ai có thẩm quyền thu hồi quyền tạm và ai xác nhận data correctness.
8. Xác định reopen triggers và điều kiện risk acceptance.
9. Viết executive update giải thích vì sao service restored chưa đồng nghĩa incident đã đóng.
10. Đề xuất action items có acceptance tests và một tabletop drill.

### 31.2. Gợi ý lời giải

**Trạng thái:** service có thể restored theo SLI/synthetic đã kiểm tra; security containment có thể đạt một phần nhưng partner revoke chưa được xác minh toàn bộ; evidence bị hạn chế do region-b gap; data correctness chưa đạt vì cohort và batch còn tồn. Không được gắn “fully resolved”.

**Gate:** G1 có thể conditional theo phạm vi; G2 chưa pass nếu partner revoke/session semantics chưa đủ; G3 cần kiểm tra persistence/route coverage; G4 có thể pass cho journey đã test; G5 chưa pass do batch/cohort; G6 fail/conditional do audit gap; G7 conditional nếu evidence đã giữ phần có thể; G8 cần owner/approval; G9 chỉ pass khi receiving owner chấp nhận; G10 tùy audience/cadence.

**Bàn giao:** Service Owner nhận service recovery/hypercare với điều kiện batch và support ticket có owner; Security giữ investigation liên quan audit gap và partner revoke; Data Owner giữ reconciliation; Platform/IAM thu hồi break-glass. IC có thể giảm nhịp incident command hoặc chuyển sang follow-up governance theo policy, nhưng không bỏ các workstream chưa có owner.

**Residual:** mỗi risk có scope, control, owner, due/review, approver và trigger. Break-glass cần xác định mục đích còn cần; nếu không, revoke ngay theo quyền. Partner revoke phải có provider evidence hoặc phương pháp kiểm chứng được duyệt.

**Monitoring:** theo dõi cross-tenant allow/deny, access audit freshness theo region, synthetic theo nhiều tenant, SLI, support tickets, batch outcome, credential usage và quyền tạm. Cửa sổ phải bao phủ chu kỳ batch hoặc có phép kiểm chứng thay thế được Data Owner chấp nhận.

**Executive update mẫu:**

```text
Service state: chức năng tra cứu đã phục hồi theo synthetic và SLI đã xác minh.
Security state: route nghi vấn đã bị chặn; xác minh partner credential và
một khoảng audit region-b vẫn đang được theo dõi.
Data state: record kiểm thử đúng; batch export và đối soát cohort còn owner.
Decision: chuyển service recovery sang Service Owner với hypercare;
giữ Security/Data follow-up theo residual register.
Closure: chưa đủ điều kiện đóng toàn bộ incident cho tới khi các gate
và approvals còn lại đạt hoặc được chấp nhận đúng thẩm quyền.
Next review: [UTC] — [IC/owners].
```

## 32. Runbook: bàn giao, phục hồi và theo dõi sau sự cố bảo mật

```text
TRIGGER
- Threat đã được containment và cần chuyển sang recovery/follow-up.
- Service đã phục hồi một phần nhưng security investigation còn mở.
- Incident Command cần chuyển ownership hoặc giảm nhịp ứng phó.
- Có residual risk, temporary grants hoặc batch/data work chưa hoàn tất.

ASSESS STATE
1. Ghi riêng security, service, evidence và data states.
2. Xác định scope, severity, timeline và confidence.
3. Kiểm tra containment effectiveness và các đường truy cập tương đương.
4. Xác định eradication, credential/session, artifact và configuration status.
5. Kiểm tra evidence preservation, audit presence/freshness/completeness.

RECOVER
6. Chọn trusted artifact, config, identity và backup/restore source.
7. Phê duyệt change/recovery plan và rollback guard.
8. Triển khai theo cohort/failure domain có thể quan sát.
9. Kiểm tra auth, authorization, synthetic và SLI.
10. Đối soát queue, transactions, replay, duplicates và pending work.
11. Xác nhận với Data/Domain Owner.
12. Thu hồi temporary controls khi đã có clearance; giữ control còn cần.

HANDOFF
13. Chuẩn bị package: scope, timeline, decisions, evidence refs, actions.
14. Ghi unknowns, limitations, residual risks và compensating controls.
15. Giao owner, deadline, acceptance tests và escalation triggers.
16. Receiving owner xác nhận quyền, năng lực và trách nhiệm.
17. Ghi acceptance hoặc reason/conditions nếu chưa nhận.
18. Thông báo audience cần biết theo nội dung đã duyệt.

HYPERCARE
19. Đặt scope, duration, signals, thresholds, owners và cadence.
20. Theo dõi SLI, synthetic, audit, access, queue, data correctness.
21. Bao phủ low-frequency jobs hoặc có phép xác minh thay thế được duyệt.
22. Review residual register và risk acceptance theo lịch.
23. Escalate/reopen khi trigger xảy ra.

CLOSE & LEARN
24. Xác nhận exit gates theo policy và từng workstream.
25. Security, Service và Data owner ký xác nhận trong phạm vi.
26. Thu hồi quyền tạm và review access/credential.
27. Chuyển investigation/residual còn mở tới owner chính thức.
28. Lưu communication, approvals, evidence và handoff record.
29. Tổ chức post-incident review không đổ lỗi.
30. Theo dõi action items tới khi acceptance tests đạt.
31. Cập nhật runbook, alert, inventory và training.
32. Diễn tập lại failure mode và kiểm tra khả năng phát hiện tái diễn.
```

## 33. Checklist sẵn sàng vận hành

- [ ] Có định nghĩa riêng cho contained, eradicated, service restored, stabilized, transferred và closed.
- [ ] Exit criteria đo được theo threat, identity, service, data, observability và evidence.
- [ ] Có cách đánh giá containment effectiveness và persistence/alternate paths.
- [ ] Có inventory identity, credentials, sessions, roles, keys, service accounts và vendor access.
- [ ] Temporary/break-glass grants có owner, expiry, approval và audit.
- [ ] Trusted recovery artifacts/config/backup có provenance và kiểm tra integrity.
- [ ] Có rollback guard để tránh tái đưa thành phần bị nghi compromise.
- [ ] Có synthetic end-to-end và allow/deny security tests.
- [ ] SLI đo business outcome, không chỉ health endpoint hoặc gateway 2xx.
- [ ] Có data reconciliation cho pending, unknown, duplicate và replayed operations.
- [ ] Có expected-source inventory và audit freshness/completeness checks.
- [ ] Có residual risk register với owner, due/review, controls và reopen triggers.
- [ ] Có risk acceptance authority theo từng loại rủi ro.
- [ ] Handoff package gồm timeline, scope, decisions, evidence refs và workstreams.
- [ ] Receiving owner xác nhận trách nhiệm, quyền, on-call và acceptance criteria.
- [ ] Heightened monitoring có scope, thresholds, cadence, duration và exit criteria.
- [ ] Hypercare bao phủ batch, DR, partner và low-frequency consumers.
- [ ] Có trạng thái riêng cho service restored và security investigation ongoing.
- [ ] Có mẫu thông báo khi chuyển ownership và khi còn residual risk.
- [ ] Có điều kiện reopen/redeclare khi credential usage, audit gap hoặc data issue tái xuất.
- [ ] Post-incident review không đổ lỗi và đánh giá quyết định theo thông tin lúc đó.
- [ ] Action items có owner, deadline, risk link và acceptance tests.
- [ ] Runbook, detection, inventory, support guidance và training được cập nhật.
- [ ] Đã diễn tập handoff có điều kiện, batch chưa chạy, telemetry gap và recovery từ backup nghi vấn.

## 34. Ghi nhớ

**Bàn giao sau sự cố bảo mật chỉ hoàn tất khi trách nhiệm, bằng chứng, trạng thái dịch vụ và rủi ro còn lại đều có chủ sở hữu rõ ràng.** Containment cho biết khả năng gây hại đã bị hạn chế trong một phạm vi; eradication xử lý nguyên nhân và persistence; service recovery khôi phục hành trình người dùng; stabilization chứng minh hệ thống duy trì ổn định; handoff chuyển giao phần việc còn lại; closure tuân theo policy và approvals. Các trạng thái này không thay thế nhau. Hãy dùng exit gates có thể kiểm chứng, trusted recovery path, data reconciliation, audit freshness, residual risk register và receiving-owner acceptance. Theo dõi tăng cường phải có scope, threshold, cadence, owner và điều kiện kết thúc; quyền tạm phải được review và thu hồi. Nếu còn khoảng mù, batch chưa chạy hoặc partner chưa xác nhận, ghi unknown, control bù và reopen trigger thay vì tuyên bố an toàn tuyệt đối. Post-incident review không đổ lỗi biến bài học thành hành động có người chịu trách nhiệm và acceptance test. Mục tiêu cuối cùng là khôi phục dịch vụ một cách đáng tin, không để phần rủi ro chưa giải quyết biến mất khi incident channel đóng.
