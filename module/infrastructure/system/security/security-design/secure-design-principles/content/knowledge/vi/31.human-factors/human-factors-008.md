# Bảo vệ admin khỏi thao tác nhầm: Thiết kế guardrail cho hành động đặc quyền

Một quản trị viên được giao thu dọn dữ liệu thử nghiệm trên môi trường staging. Họ mở công cụ quản lý, tìm thấy bảng có tên gần giống trong production, chọn “Delete all”, xác nhận một hộp thoại chỉ có nút **OK** rồi vô tình xóa dữ liệu thật. Người đó có thể là nhân viên cẩn thận, đã được đào tạo và có quyền hợp lệ; **sự cố vẫn xảy ra vì hệ thống cho phép một sai sót nhỏ tạo hậu quả quá lớn**.

**Bảo vệ admin khỏi thao tác nhầm** là thiết kế giao diện, quyền, quy trình và điểm cưỡng chế để những hành động đặc quyền dễ mắc lỗi **được ngăn chặn trước khi gây hại, giới hạn phạm vi, có khả năng phát hiện và phục hồi**. Mục tiêu không phải giả định quản trị viên sẽ không bao giờ nhầm, mà là làm cho **hành động đúng dễ thực hiện, hành động nguy hiểm khó xảy ra vô ý và hậu quả một nhầm lẫn có giới hạn**.

Bài học thuộc chương **Human factors** trong module **Secure Design Principles** (`SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`). Nội dung gắn với mục tiêu vận dụng **least privilege, secure defaults, defense in depth, fail secure, trust boundaries, attack surface reduction** và đánh giá lựa chọn kiến trúc trước khi triển khai. **Không có SPECIAL_NOTE bổ sung**. Dù người thao tác là admin được ủy quyền, đầu vào của họ — chọn tenant, môi trường, tài nguyên, phiên bản và ý định — vẫn cần kiểm chứng ở ranh giới thực thi.

**Mục tiêu học tập:** phân tích lỗi con người như một rủi ro kiến trúc; thiết kế phân quyền theo nhiệm vụ, cảnh báo và xác nhận theo mức nguy hiểm; xây quy trình preview → validate → authorize → execute → verify; giới hạn blast radius và ngăn TOCTOU; hiểu rollback, compensation, backup, break-glass; kiểm thử khả năng sử dụng lẫn an toàn; ghi acceptance criteria, case study, ADR và checklist để nhóm phát triển triển khai.

## 1. Vì sao admin có quyền hợp lệ vẫn là một risk cần thiết kế?

Một lệnh nguy hiểm có thể hoàn toàn **hợp lệ về RBAC** nhưng **sai ý định**. Hệ thống biết người dùng có quyền `backup.delete`, nhưng không tự biết họ định xóa backup thử nghiệm hay backup phục hồi production. Bởi vậy, authorization là **điều kiện cần** chứ chưa đủ để bảo vệ trước **misoperation**.

### Ba tình huống khác nhau

| Tình huống | Điều chính sách quyền có thể biết | Guardrail bổ sung cần có |
| --- | --- | --- |
| Admin không có quyền xóa vault | Deny theo role/resource | PEP bắt buộc, default deny, audit |
| Admin có quyền nhưng chọn nhầm production | Role hợp lệ; mục tiêu lại sai ý định | Context rõ, scope binding, preview, approval theo rủi ro, giới hạn hậu quả |
| Admin bị chiếm tài khoản và xóa có chủ đích | Actor sở hữu credential đúng | JIT/step-up, separation of duties, immutable copy, detection và recovery |

**Không nhầm guardrail với quyền:** một popup `Are you sure?` không thay được authorization; nhưng chỉ có authorization cũng không ngăn admin vô tình chọn `all tenants` thay vì một tenant.

### Tác động trên bộ ba CIA

- **Confidentiality:** export toàn bộ dữ liệu nhầm nơi nhận, mở bucket public, gửi log/secret vào ticket.
- **Integrity:** sửa role, thay schema, ghi đè config, khôi phục backup cũ làm dữ liệu/permission sai.
- **Availability:** xóa database, disable KMS key, cắt DNS/routing, xóa backup, scale worker về 0.

Sự cố có thể lan từ một cú click đến **nhiều tenant, môi trường, vùng triển khai hoặc cả đường phục hồi** nếu cùng một principal có quyền rộng và thao tác không bị giới hạn. Vì vậy, mục tiêu kiến trúc là kiểm soát **phạm vi, tốc độ, tính đảo ngược và quyền** của action.

## 2. Human factors: phân loại nhầm lẫn để thiết kế đúng kiểm soát

Trong thực hành human factors, cần phân biệt các dạng sai sót thay vì chỉ kết luận “admin bất cẩn”.

| Loại | Ví dụ | Thiết kế giúp giảm |
| --- | --- | --- |
| **Slip** — làm sai động tác dù mục tiêu đúng | Chọn Delete thay vì Disable vì hai nút gần nhau | Phân cách action, biểu tượng/nhãn rõ, safe default, preview |
| **Lapse** — quên bước/thông tin | Quên kiểm tra môi trường trước khi chạy script | Context cố định, preflight tự động, checklist ngắn tại điểm thực thi |
| **Mistake** — quyết định sai vì mô hình hiểu sai | Tưởng `0` nghĩa là “không job” nhưng hệ thống hiểu “unlimited” | Semantic validation, giải thích tác dụng, test/config constraints |
| **Mode error** — nhầm chế độ | Tin đang ở staging nhưng session trỏ production | Env/tenant/resource context nhất quán, khác biệt nhiều tín hiệu |
| **Automation surprise** | Bulk operation mở rộng thêm nhiều resource do dependency | Effective target preview và snapshot binding |
| **Confirmation fatigue** | Thấy hộp thoại xác nhận hàng trăm lần và click theo quán tính | Risk-based prompts, không lạm dụng modal |
| **Handoff misunderstanding** | Người duyệt hiểu yêu cầu là disable, người thực thi lại delete | Approval ký phạm vi/plan cụ thể, không chỉ một ticket trống |
| **Deliberate bypass** | Operator bỏ bước để xử lý incident nhanh | Runbook/break-glass được thiết kế, audit và hạn quyền |

Một hành động cố ý bypass chính sách **khác với thao tác nhầm**, nhưng cùng một thiết kế “nút tắt bảo mật” có thể làm cả hai trở nên dễ xảy ra. Khi phân tích nguyên nhân, ghi **điều kiện tạo lỗi, giao diện, quyền và hệ thống kiểm soát** thay vì coi đào tạo/kỷ luật là phương án duy nhất.

### Cognitive load và attention

Khi trực incident lúc đêm, admin có thể xử lý nhiều tab, nhiều môi trường, thông báo dồn dập và trạng thái thay đổi liên tục. Giao diện nên **giảm yêu cầu nhớ ngầm**, dùng tên action cụ thể, hiển thị scope đầy đủ và chỉ yêu cầu quyết định quan trọng ở thời điểm quyết định đó có hiệu lực.

**Đào tạo vẫn cần**, nhưng không thể thay thế các bất biến được cưỡng chế. Một quy trình an toàn phải hoạt động tốt khi người dùng mệt, bị ngắt quãng hoặc chưa quen một tool — trong giới hạn vai trò và nhiệm vụ được thiết kế.

## 3. Inventory các hành động admin rủi ro cao

Trước khi chọn popup hoặc MFA, hãy xác định **các thao tác có thể phá CIA**.

| Hành động | Mức ảnh hưởng tiềm ẩn | Sai sót thường gặp | Kiểm soát cần cân nhắc |
| --- | --- | --- | --- |
| `database.drop` / `DELETE` hàng loạt | Mất dữ liệu, outage | Sai database/WHERE, chọn nhầm schema | Scoped DB roles, plan/row-count, version, hạn số bản ghi, backup/restore |
| `storage.makePublic` | Lộ tài liệu/backup | Nhầm bucket/mục tiêu sharing | Private-by-default, deny public policy, classified destination |
| `iam.grantAdmin` | Leo thang đặc quyền | Chọn nhầm principal/scope | JIT, SoD, privilege delta preview, expiry |
| `kms.disableKey` / delete key | Mất đường giải mã | Tưởng khóa không còn được dùng | Dependency inventory, long lead time, DR test |
| `backup.delete` / change retention | Mất recovery | Xóa bản sạch cuối, đổi retention sai | Immutable guard, independent approver, recovery-point invariant |
| `deploy.production` / rollback | Outage, rollback policy lỗi | Chọn branch/môi trường sai | Build provenance, rollout gate, canary, migration compatibility |
| `dns/routing.update` | Mất lưu lượng hoặc chuyển sai vùng | Sai record/region | Config diff, staged routing, health/rollback |
| `tenant.suspend/delete` | Gián đoạn một khách hàng | Nhầm tenant có tên giống | Trusted tenant ID, exact target readback, soft delete |
| `user.bulkDisable` | Khóa hàng nghìn người dùng | Sai filter | Exact affected-user count, cap, staged execution |
| `payment.refund/replay` | Giao dịch lặp hoặc tiền sai | Retry khi outcome không rõ | Idempotency, ledger constraints, dual approval theo risk |
| `audit.disable` / delete | Mất bằng chứng | Tắt để giảm chi phí/latency | Deny guardrail, time-boxed maintenance, independent audit |
| `secret.rotate/revoke` | Outage hoặc mất bảo mật | Thu hồi key dùng chung quá sớm | Dependency map, staged rotation, rollback hợp lệ |

### Đánh giá mức rủi ro trước khi thiết kế UI

Một mô hình thực dụng:

```text
Risk = f(impact, affectedScope, irreversibility,
         likelihoodOfMistake, privilege, recoveryDifficulty,
         sensitivity, currentIncidentContext)
```

Không nhất thiết dùng một phép nhân tạo “điểm rủi ro chính xác”. Quan trọng là **các yếu tố được thảo luận có bằng chứng**: tác vụ đọc report và tác vụ xóa backup immutable không nên cùng cơ chế xác nhận, mặc dù đều do admin thực hiện.

## 4. Threat model: nhầm lẫn, người được ủy quyền và attacker

Thiết kế bảo vệ thao tác nhầm phải xét **vừa lỗi vô ý vừa lạm dụng có chủ đích**, nhưng không kết luận mọi sai sót là attack.

| Actor / nguồn lỗi | Khả năng thực tế | Rủi ro |
| --- | --- | --- |
| **On-call admin** | Truy cập nhiều môi trường và chạy runbook | Chọn sai env/resource, lệnh thiếu điều kiện, bỏ bước lúc khẩn cấp |
| **Support operator** | Tìm tenant/user, thay account state | Suspend nhầm tenant, export sai người nhận |
| **CI/CD deployer** | Thay config/rollout qua pipeline | Chọn production thay staging, policy file sai |
| **DBA / migration runner** | Thực thi schema/data migration | Chạy sai query, lock quá lâu, rollback không tương thích |
| **Security/KMS admin** | Quản trị IAM, key, backup | Disable key quan trọng, xóa recovery points, nới quyền nhầm |
| **Compromised admin session** | Dùng credential và UI/CLI như người thật | Cố ý lợi dụng bulk action, skip validation hoặc cấp quyền |
| **Attacker qua input không tin cậy** | Kiểm soát tenant names, labels, ticket text, command args | Đánh lừa người vận hành, spoofing, làm preview khác execution |
| **Policy/control-plane bug** | Chấp nhận scope hoặc phiên bản sai | Một thao tác được phê duyệt cho A tác động B |

### Những nguồn dữ liệu không được tin mù quáng

Tên hiển thị của tenant, nhãn resource, `environment` trong request, query filter, ticket description, email người yêu cầu, kế hoạch do client gửi, ảnh chụp màn hình và CLI flags đều có thể **sai, lỗi thời hoặc do người khác kiểm soát**. Phần thực thi cần xác minh **resource ID, owner, tenant, region, policy, version và quyền tại nguồn có thẩm quyền**.

### STRIDE cho admin operations

| Nhóm | Câu hỏi |
| --- | --- |
| **Spoofing** | Có thể mạo admin/approver, giả ticket hoặc tên tenant để khiến admin xử lý sai? |
| **Tampering** | Kế hoạch được duyệt có bị đổi scope/destination trước lúc chạy không? |
| **Repudiation** | Có bằng chứng ai yêu cầu, ai duyệt, ai thực thi, plan version và kết quả không? |
| **Information Disclosure** | Preview/export/log/restore có làm lộ data/secret của tenant khác không? |
| **Denial of Service** | Một lệnh hợp lệ có thể tắt toàn hệ thống hoặc phá backup/keys không? |
| **Elevation of Privilege** | Admin có thể tự phê duyệt mở quyền hoặc chuyển sang role rộng hơn bằng tool? |

**Không dùng một UI confirmation như ranh giới tin cậy.** Người có access API/CLI/automation có thể không đi qua UI; các giới hạn phải được thực thi tại backend PEP, cloud policy, database/storage hoặc transactional boundary phù hợp.

## 5. DFD: từ ý định admin đến side effect thực

```mermaid
flowchart TD
    ADM["Admin / operator"] --> UI["Console / CLI / API"]
    UI --> PLAN["Trusted plan builder: resolve IDs + effective targets"]
    PLAN --> PRE["Preflight: scope, cost, dependencies, versions"]
    PRE --> POLICY["Policy enforcement: RBAC/ABAC + risk constraints"]
    POLICY --> APPROVE["Scoped approval + step-up/JIT if required"]
    APPROVE --> EXEC["Executor: bind approved plan + recheck version"]
    EXEC --> RESOURCE[("DB / IAM / storage / KMS / deploy")]
    EXEC --> VERIFY["Postcondition verification + reconciliation"]
    VERIFY --> AUDIT[("Protected audit, alerts, recovery evidence")]
    PLAN -.-> AUDIT
    APPROVE -.-> AUDIT
    EXEC -.-> AUDIT
    REC[("Recovery copy / rollback controls")] --> EXEC
```

### Những trust boundaries cần review

1. **Người thao tác → UI/CLI:** ý định của admin không thể suy từ raw string; phải làm rõ env/tenant/action.
2. **UI/CLI → plan builder:** client-supplied resource set và `dryRun=true` không phải bảo đảm an toàn nếu backend không tự xác minh.
3. **Plan → approval:** approver có nhìn **effective blast radius, trước/sau và dependency impact** hay chỉ một ticket?
4. **Approval → execution:** plan/target/version có bị thay giữa các bước (TOCTOU) không?
5. **Executor → DB/storage/KMS/cloud:** quyền runtime có bị giới hạn bởi resource/policy độc lập, kể cả CLI trực tiếp không?
6. **Executor → audit:** hệ thống có ghi đúng actor, approver, plan digest, decision, change result và failure không?
7. **Recovery → production:** rollback/restore có được kiểm tra integrity, quyền, compatibility và side effects không?

**Một dashboard hiển thị target đúng không đủ** nếu executor nhận một `filter` và tự resolve lại sang tập mục tiêu khác lúc chạy. Cần ràng buộc plan đã duyệt với **danh tính tài nguyên, scope, version và điều kiện thực thi**, hoặc thực hiện transaction có kiểm tra lại.

## 6. Security invariants chống thao tác nhầm

Các bất biến sau phải được cưỡng chế và kiểm thử, không chỉ ghi lên wiki:

> **HF-01 — Explicit target:** Mọi action rủi ro cao phải xác định được resource ID, tenant, environment, region và action cụ thể từ nguồn tin cậy; không suy từ tên mơ hồ.

> **HF-02 — Least privilege/JIT:** Admin chỉ có quyền theo nhiệm vụ, phạm vi và thời gian cần thiết; không mặc định mang quyền global/root suốt phiên.

> **HF-03 — Secure defaults:** Tác vụ tạo mới mặc định private/scoped, chức năng phá hoại mặc định off hoặc yêu cầu bước an toàn hơn; thiếu tham số không mở rộng scope.

> **HF-04 — Bounded blast radius:** Mỗi lần thực thi có giới hạn về số đối tượng, tenant, vùng, tài nguyên/chi phí hoặc mức thay đổi theo chính sách.

> **HF-05 — Reviewable intent:** Action nguy hiểm có preview **effective targets, before/after, dependencies và hậu quả** trước khi cho phép commit.

> **HF-06 — Bind approval to plan:** Approval chỉ áp dụng cho một plan, principal, action, target set, scope, policy/version, destination và thời hạn cụ thể; không thể sửa plan sau duyệt mà giữ quyền.

> **HF-07 — Runtime enforcement:** UI, CLI, API và automation cùng đi qua PEP/policy constraints; bỏ qua UI không được biến thành bypass.

> **HF-08 — Prevent TOCTOU:** State/resource/version/approval được tái xác minh tại điểm commit; plan stale không tự tiếp tục qua điều kiện mới.

> **HF-09 — Controlled irreversibility:** Action không đảo ngược được chỉ chạy khi có cơ chế bảo vệ, điểm khôi phục hoặc chấp nhận rủi ro đúng thẩm quyền.

> **HF-10 — Idempotent execution:** Retry, duplicate click và queue redelivery không nhân đôi side effects hoặc mở rộng mục tiêu.

> **HF-11 — Separate duties where justified:** Những thay đổi cực kỳ nguy hiểm có maker-checker độc lập hoặc biện pháp kiểm soát tương đương, không tự duyệt bằng cùng credential.

> **HF-12 — Fail secure:** Thiếu identity, approval, plan evidence, metadata, audit requirement hay dependency quan trọng không trở thành lệnh “allow all” hoặc “force run”.

> **HF-13 — Safe communication:** UI/log/error/preview không làm lộ secret/PII/cross-tenant data; không dùng raw messages từ nguồn không tin cậy như policy.

> **HF-14 — Controlled recovery:** Rollback, restore hoặc compensation có authorization, validation và audit riêng; không tự thực thi bước “undo” nguy hiểm hơn.

> **HF-15 — Accountability:** Ghi được verified actor, requester/approver, plan digest/version, target, execution outcome, postconditions, correlation và incident override khi cần.

> **HF-16 — Usability and accessibility:** Guardrail phải giúp admin hợp lệ nhận ra đúng mục tiêu; được kiểm thử với thao tác thật, không gây prompt fatigue hoặc chỉ dựa vào màu sắc.

> **HF-17 — Noisy-neighbor containment:** Một admin tenant A, một batch job hoặc một nhóm target không mặc nhiên ảnh hưởng hàng loạt tenant/môi trường ngoài scope.

> **HF-18 — Change-governed safeguards:** Việc tắt/đổi quota, confirmation, IAM, object lock, backup/retention và audit cũng được xem là action đặc quyền được kiểm soát.

### Phân biệt “không thể xảy ra” và “có thể phát hiện”

HF-07/HF-04 cần **control preventive**; chỉ có cảnh báo “bạn đã xóa quá nhiều” sau khi xóa xong không đáp ứng. HF-15 là **detective evidence**. HF-09/HF-14 thêm **recovery**. Defense in depth yêu cầu kết hợp cả ba: **prevent → detect → recover** theo mức tác động.

## 7. Hành trình an toàn: plan → preview → approval → execute → verify

Thao tác rủi ro cao không nên là `POST /deleteAll` nhận một chuỗi filter không có kiểm tra. Hãy mô hình hóa **hai hoặc nhiều giai đoạn có trạng thái**:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PLANNED: resolve trusted targets
    PLANNED --> REVIEWED: show effective diff + impact
    REVIEWED --> APPROVED: authorized approval + step-up
    PLANNED --> REJECTED: policy/limits fail
    REVIEWED --> EXPIRED: TTL exceeded
    APPROVED --> EXECUTING: recheck version/scope
    APPROVED --> REJECTED: state or policy changed
    EXECUTING --> VERIFYING: bounded execution
    EXECUTING --> PARTIAL: partial failure
    VERIFYING --> COMPLETED: postconditions pass
    VERIFYING --> PARTIAL: reconciliation needed
    PARTIAL --> RECOVERY: reviewed rollback/compensation
    RECOVERY --> CLOSED: verified recovery
    COMPLETED --> CLOSED: audit + cleanup
    REJECTED --> [*]
    EXPIRED --> [*]
    CLOSED --> [*]
```

### Giai đoạn 1 — Plan

Backend nhận intent `suspend tenant A` rồi tự lấy tenant ID, environment, child resources, billing context và người có thể bị ảnh hưởng từ registry. Tính **effective target count, expected data changes, dependencies, downstream calls, quyền cần có**. Tránh để client tự khai `affectedCount=1`.

### Giai đoạn 2 — Preview

Hiển thị **trước/sau**, thông tin environment/tenant/region và tác động xấu nhất có thể biết. Ví dụ “Suspend tenant A: 184 user sessions, 12 async jobs, 3 webhooks, 6 scheduled exports sẽ bị ảnh hưởng”, không chỉ “Suspend A?”.

### Giai đoạn 3 — Approval

Áp policy dựa risk tier, **verified actor, separation of duties, step-up**, plan digest và TTL. Với action nguy hiểm, người duyệt cần xem **chính plan thực thi**, không chỉ ticket có tiêu đề chung.

### Giai đoạn 4 — Execute

Executor xác minh plan chưa sửa, target versions còn đúng và quyền vẫn hiệu lực; enforce **max impact và transactional guards**. Nếu điều kiện lệch, dừng và yêu cầu lập plan/duyệt lại.

### Giai đoạn 5 — Verify và recovery

Kiểm tra outcome thật: số đối tượng đã thay đổi, trạng thái tương ứng, data/tenant boundary, downstream effects, undo/compensation nếu cần và audit. **HTTP `200` hoặc job `COMPLETED` chưa chứng minh hành động đúng ý định**.

### Timeouts và stale plan

Nếu admin lập plan lúc 09:00 cho 15 users nhưng tới 09:30 tenant có 40 users, không được ngầm thực thi “suspend tất cả user hiện tại” chỉ vì preview trước đó cho 15. Cần **TTL, version check, exact target binding hoặc explicit refresh + approval** theo contract.

## 8. Ngăn nhầm environment, account, region và tenant

**Mode errors** thường xảy ra khi nhiều console/tab có giao diện giống nhau. Một banner màu đỏ có thể hữu ích nhưng **không đủ làm security boundary**.

### Gợi ý thiết kế context

| Ngữ cảnh | Cách hiển thị | Điều phải được enforce |
| --- | --- | --- |
| Environment | Nhãn `PRODUCTION` rõ ở đầu/trong action dialog, URL/app identity riêng | Credential/role chỉ đúng environment; không dùng client label làm quyền |
| Tenant | Trusted tenant ID + display name, phân biệt tên trùng | Resource tenant binding ở backend |
| Cloud account/project | Account/project ID đầy đủ, region/cluster được xác minh | Role assume/credential scope theo account |
| Resource | Type, immutable ID, owner, version, môi trường | Re-read ID/version trước commit |
| Action | `Disable`, `Suspend`, `Delete permanently` phân biệt rõ | Endpoint/action policy riêng |
| Time scope | “Áp dụng ngay”, “lên lịch”, duration và timezone | Scheduler/grant TTL giới hạn |
| Impact | Số objects, users, tenants, dependencies | Backend impact cap và transaction precondition |

### Tách môi trường bằng năng lực, không chỉ màu

Một CLI profile `staging` và `prod` có thể dùng chung terminal; user copy lệnh nhầm. Có thể dùng credential profile tách biệt, production role JIT, explicit account/region assertion và confirmation server-side. Một prod account/project riêng giúp giảm blast radius, nhưng **central admin/control plane** vẫn có thể đi qua ranh giới nếu trust policy quá rộng.

### Chống lookalike và copy/paste

Tên `billing-prod` và `billing-pro` dễ nhầm; Unicode homoglyph, tên tenant gần giống hoặc nhãn bị cắt bằng ellipsis làm tệ hơn. Hãy trình bày **immutable IDs không bị truncate ở bước xác nhận**, owner/env/region bên cạnh và hạn chế việc dùng display name để nhận diện đối tượng nguy hiểm.

### Deep link/session timeout

Một link tới action production có thể được mở sau nhiều giờ hoặc trong session khác. Không được giữ authorization/preview cũ vĩnh viễn. Bắt đầu từ **context mới được xác minh** và áp step-up/plan TTL; không chỉ hiện banner mà không kiểm tra token/role.

## 9. Default-safe behavior và giới hạn hậu quả tự động

Không nên thiết kế API với mặc định mở rộng phạm vi:

```text
Nguy hiểm:
  DELETE /users?tenantId=(missing)  -> all tenants
  worker.maxConcurrent=0           -> unlimited theo một số tool
  backup.retentionDays=0           -> xóa ngay theo một số tool
  applyPolicy(force=true)          -> bỏ validation

An toàn hơn ở mức contract:
  missing target -> REJECT
  missing environment -> REJECT
  missing explicit action -> REJECT
  targetCount > approvedMax -> REJECT / re-plan
  missing validation evidence -> HOLD / REJECT
```

Những giá trị `0`, `-1`, `null`, `*` và empty list cần **định nghĩa ngữ nghĩa tường minh**. Không có một chuẩn chung: cùng `0` có thể là “không cho chạy” ở tool A nhưng “không giới hạn” ở tool B. Tài liệu, schema validation và negative tests phải bám behavior thật.

### Ví dụ hợp đồng safe-by-default

```yaml
# Pseudocode policy, KHÔNG phải cấu hình triển khai trực tiếp.
adminOperation:
  action: tenant.suspend
  environment: production
  resource:
    tenantId: tenant-opaque-A
  constraints:
    maxAffectedTenants: 1
    maxAffectedUsers: 200
    requirePlanPreview: true
    planMaxAgeSeconds: 300
    requireRuntimeVersionCheck: true
    allowCrossTenant: false
    allowMissingTarget: false
  audit:
    required: true
```

Backend phải enforce các constraint trên **tập target thật**; không nên tin YAML được trình duyệt gửi như một chính sách chính thức. Khi limit bị vượt, trả **safe failure có lý do và gợi ý chia nhỏ**, không tự đổi sang `force`.

### Progressive delivery cho thao tác admin

Nếu có thể, chia action thành **phần nhỏ có checkpoint**: disable 10 accounts, kiểm tra outcome, rồi batch tiếp. Đối với deploy/traffic routing, canary và gradual rollout giảm phạm vi lỗi. Tuy nhiên, với tác vụ cần atomicity như chuyển ownership transaction, chia batch có thể gây trạng thái trung gian nguy hiểm; cần chọn dựa trên **business invariants**, không bắt buộc mọi action đều chunk.

## 10. Least privilege, temporary elevation và session binding

Một admin thường xuyên chỉ cần **read/troubleshoot**; quyền xóa production, sửa IAM, tắt KMS hoặc xuất dữ liệu toàn tenant nên được cấp **khi có nhiệm vụ hợp lệ**, trong thời gian hữu hạn và scope cụ thể.

### Vai trò tham khảo

| Vai trò | Quyền thường trực | Quyền cần activation đặc biệt |
| --- | --- | --- |
| On-call engineer | Read metadata/health, xem operational telemetry | Restart critical service, modify production routing |
| Support agent | Xem trạng thái ticket/tenant được duyệt | Suspend tenant, export sensitive data |
| DBA | Explain query, inspect schema, run approved read-only checks | Bulk DML/schema migration, drop database |
| Security operator | Xem audit/security policy metadata | Role admin grant, key disable, break-glass action |
| Backup operator | Verify recovery points, thử restore vào sandbox | Delete retention, change immutable policy |
| CI deployment worker | Deploy artifact/version đã duyệt vào env cụ thể | Sửa global IAM/KMS/backup policy |

### JIT/JEA — just in time / just enough access

Workflow có thể là: admin xác thực mạnh → chọn nhiệm vụ/ticket/tenant/action → policy kiểm tra → cấp **short-lived scoped grant** → thực thi qua controlled executor → thu hồi và audit. Đừng cấp `production-root` chỉ vì một lệnh cần thay một route.

### Những giới hạn phải kiểm tra

- Grant có **audience, environment, account, action, resource, TTL** cụ thể không?
- Admin có thể dùng `AssumeRole` hoặc đổi IAM để tự mở rộng scope không?
- Credential còn hiệu lực sau khi ticket/approval bị thu hồi không?
- Một role được cấp cho automation có thể dùng trực tiếp qua console/CLI không?
- Quyền sửa policy của guardrail có tách khỏi quyền thực thi không?
- Grant và CLI context có được hiển thị rõ trước lệnh commit không?

**MFA/step-up không tự làm action đúng.** Nó giúp tăng độ tin cậy danh tính, nhưng không ngăn người đã xác thực chọn sai tenant. Cần kết hợp **JIT + scope + plan preview + runtime enforcement**.

## 11. Separation of duties và phê duyệt độc lập theo mức nguy hiểm

**Maker-checker** hoặc dual authorization yêu cầu một actor đề xuất, actor đủ thẩm quyền khác xem và phê duyệt một action nguy hiểm. Mục tiêu là tạo **một cơ hội phát hiện sai ý định** trước hậu quả không đảo ngược.

### Khi nào cần nhiều người?

| Action | Mức yêu cầu minh họa | Lý do |
| --- | --- | --- |
| Đọc operational metrics | Role thường trực hợp lệ | Không làm thay đổi production |
| Restart một replica với rolling limits | JIT + guardrail + audit, có thể không cần approver thứ hai | Blast radius nhỏ, có đường phục hồi |
| Xóa toàn tenant hoặc phá khóa dùng chung | Approval độc lập, protected recovery state | Tác động đa người dùng, khó đảo ngược |
| Disable audit/backup/retention safeguards | Quy trình đặc biệt/đôi khi phải cấm | Vô hiệu khả năng chứng minh và phục hồi |
| Chuyển tiền/refund ngoài ngưỡng | Maker-checker theo nghiệp vụ tài chính | Tác dụng ngoài hệ thống có thể không rollback được |
| Emergency break-glass | Predefined emergency approver/process hoặc guardrails tương đương | Đáp ứng RTO mà không bật admin vô hạn |

Không có một ngưỡng tiền, số tenant hay số approver áp cho mọi tổ chức. Chọn theo **criticality, tác động, recovery difficulty, quy định liên quan và đặc điểm vận hành**.

### Approval phải ràng buộc với plan

```json
{
  "approvalId": "appr-opaque-731",
  "requestId": "admin-op-req-311",
  "requesterRef": "actor-opaque-11",
  "approverRef": "actor-opaque-23",
  "action": "tenant.suspend",
  "environment": "production",
  "tenantId": "tenant-opaque-A",
  "targetSetDigest": "sha256:illustrative-value",
  "resourceVersion": 57,
  "maxAffectedUsers": 200,
  "planExpiresAt": "2026-12-03T05:00:00Z",
  "policyVersion": "admin-policy-v8"
}
```

Đây là dữ liệu **minh họa**, không phải giao thức duyệt hoàn chỉnh. Digest chỉ có giá trị nếu plan được **canonicalize và xác minh đối chiếu** với nguồn tin cậy. Không cho requester đổi `tenantId`/target sau khi được duyệt; nếu mục tiêu thay đổi, plan/approval phải **invalidated hoặc được điều chỉnh theo quy trình rõ**.

### Tránh phê duyệt hình thức

- Cùng một người dùng hai tài khoản để tự request và approve.
- Hai người duyệt theo thói quen mà không xem **effective diff**.
- Approval ghi “giúp xử lý ticket” nhưng không có action/resource/version cụ thể.
- Dùng shared emergency account cho cả requester và approver.
- Phê duyệt một wildcard `all tenants` để khỏi phải hỏi lại.
- Backend chỉ kiểm tra một boolean `approved=true` do client gửi.

**Độc lập về danh tính và quyền thực thi** phải được xác minh trong policy. Cũng cần UX giúp người duyệt hiểu ý định; thêm người nhưng không hiển thị phạm vi thật có thể chỉ thêm độ trễ.

## 12. Confirmation theo mức rủi ro, tránh prompt fatigue

Một hộp thoại “Are you sure?” chung cho mọi action tạo **thói quen click tiếp**. Confirmation hữu ích khi cho admin **thông tin mới, đúng lúc, có thể hành động**.

### Các mức xác nhận

| Risk tier | Hành vi gợi ý | Ví dụ |
| --- | --- | --- |
| **Low** | Có thể không modal; feedback và undo ngắn hạn nếu hợp lệ | Sửa tên dashboard cá nhân |
| **Moderate** | Summary target/scope, nút action rõ, undo/rollback nếu có | Disable feature flag trong staging |
| **High** | Explicit production/tenant identity, impact preview, re-auth/step-up, plan TTL | Suspend một tenant production |
| **Critical** | Independent approval, exact scope/version, protected recovery check, JIT | Xóa nhiều tenant, disable KMS key dùng chung |

### Mẫu dialog có ích

```text
HÀNH ĐỘNG: Suspend tenant (không xóa dữ liệu)
ENVIRONMENT: PRODUCTION / account prod-east / region R1
TENANT: Contoso Demo (ID: tenant-opaque-A)
TÁC ĐỘNG DỰ KIẾN: 184 users, 12 queued jobs, 3 webhooks
PLAN: admin-op-311 / version 57 / hết hạn sau 5 phút
RECOVERY: Có thể unsuspend, nhưng job hủy có thể cần đối soát

[Hủy]     [Xem chi tiết tác động]     [Gửi phê duyệt]
```

Nếu có nút cuối, dùng nhãn `Suspend tenant A`, không dùng `OK` hoặc `Continue`. Với thao tác chưa đảo ngược, nút mặc định không nên là hành động nguy hiểm. Màu sắc giúp nhận biết nhưng **cần nhãn, vị trí, biểu tượng và accessible text**, không phụ thuộc chỉ màu đỏ/xanh.

### Gõ lại tên đối tượng có giúp không?

**Typed confirmation** có thể giảm nhầm click trong tác vụ hiếm và nguy hiểm, đặc biệt nếu nhập **ID/phrase gắn đúng target**. Nhưng nó không bảo đảm admin đọc kỹ và dễ bị copy/paste; đừng dùng nó thay policy/approval. Nếu bắt buộc gõ lại, phải tránh dựa vào display name có thể trùng hoặc quá dài, và hỗ trợ tiếp cận cho người dùng có khó khăn vận động/ngôn ngữ.

### Confirmation không được che giấu uncertainty

Nếu không xác định được số bản ghi ảnh hưởng do DB timeout, dialog không nên nói “0 records”. Nên ghi **“không tính được impact — chưa đủ điều kiện thực thi”** và giữ action trong trạng thái hold/re-plan theo policy. Giả số 0 vì UI lỗi có thể khiến admin tin thao tác an toàn.

## 13. Preview, dry-run, semantic diff và giới hạn của chúng

Một `dryRun` chỉ in ra lệnh dự kiến là **công cụ hỗ trợ nhận thức**, không tự đảm bảo tác động cuối cùng. Cần mô tả nó **thật sự xác minh gì, chưa xác minh gì và khoảng cách giữa preview với execute**.

### Những lớp preview

1. **Syntactic preview:** cho biết tham số/lệnh sẽ gửi, chưa chắc biết target thực.
2. **Semantic preview:** resolve target IDs, quyền, trạng thái và resource dependencies.
3. **Impact preview:** dự tính số objects/users/tenants, downtime, quota, cost và irreversibility.
4. **Execution plan validation:** kiểm tra condition/version/scope và bảo đảm executor chỉ làm điều đã được duyệt.
5. **Postcondition verification:** so kết quả thực với expected impact và audit.

### Ví dụ diff config

```diff
 authorization:
-  onPolicyUnavailable: DENY
+  onPolicyUnavailable: ALLOW
 backup:
-  retentionDays: 90
+  retentionDays: 1
 worker:
-  maxConcurrency: 10
+  maxConcurrency: 0
```

Một diff như vậy phải đánh dấu **thay đổi chính sách bảo mật**, kể cả khi file chỉ thay vài dòng. Nếu `maxConcurrency=0` trong implementation nghĩa “không giới hạn”, không được review như scale về zero. Hãy **diễn giải semantics theo version/runtime thực tế**, không chỉ text diff.

### Snapshot target set

Nếu admin muốn vô hiệu “mọi user inactive”, filter đó có thể trả 50 ID lúc preview nhưng 80 ID lúc execute. Có vài lựa chọn:

- **Freeze exact IDs + versions** vào plan, executor chỉ tác động chúng.
- **Re-run query tại commit và so count/digest/condition**, bắt tạo plan mới khi thay đổi.
- **Dùng atomic conditional operation** với transaction/isolation phù hợp nếu domain yêu cầu.

Không chọn cách chỉ lưu `WHERE lastActive < now - 90 days` rồi coi danh sách target không đổi. Với dữ liệu nhạy cảm, preview phải giúp admin hiểu **ai bị ảnh hưởng nhưng không làm lộ field trái quyền**.

### Dry-run không có quyền thực thi an toàn

Một tool có thể nói `dryRun=true` nhưng vẫn **tạo temporary resources, gọi provider, gửi notification hoặc thay quota**. Cần test dry-run **không có side effect đặc quyền** ngoài những thay đổi chuẩn bị được mô tả và có kiểm soát. Không chạy một “dry-run” không rõ semantics trên production chỉ vì tên cờ nghe an toàn.

## 14. Bulk operations: giới hạn số target, chi phí và quyền

Thao tác hàng loạt có **blast radius** lớn hơn một action đơn lẻ: suspend user theo query, rotate secret cho nhiều dịch vụ, delete object theo prefix, sửa IAM theo wildcard, replay queue hoặc export data trên nhiều tenant.

### Các lớp ràng buộc

| Boundary | Điều kiện | Ví dụ chống sai |
| --- | --- | --- |
| **Caller permission** | Có quyền action và resource scopes cụ thể | Support tenant A không bulk-disable tenant B |
| **Plan scope** | Exact tenant/env/region/target set; immutable IDs | Không `all tenants` khi thiếu filter |
| **Impact cap** | Bounded count/bytes/amount/cost/concurrency | Không disable hơn mức được phê duyệt |
| **Execution rate** | Batch size, throttle, dependency quotas | Không gửi hàng nghìn email/refund cùng lúc |
| **Runtime state** | Version, owner, classification, legal hold | Không xóa resource đã đổi owner |
| **Postconditions** | Expected counts/ledger state/audit | Phát hiện partial apply hoặc side effect lặp |

### Scoped operation thay cho “DELETE WHERE...”

```ts
type ApprovedBulkAction = Readonly<{
  action: "user.suspend";
  environment: "production";
  tenantId: string;       // Verified by backend.
  targetIds: readonly string[];
  expectedVersions: Readonly<Record<string, number>>;
  approvalId: string;
  planDigest: string;
  expiresAtMs: number;
}>;

async function executeApprovedBulkAction(
  actor: VerifiedAdmin,
  plan: ApprovedBulkAction
): Promise<BulkExecutionResult> {
  await policy.enforceActorAndPlan(actor, plan);
  await planRegistry.verifyDigestAndExpiry(plan);
  await targets.enforceExactScopeAndVersions(
    plan.tenantId, plan.targetIds, plan.expectedVersions
  );
  await impactLimits.enforce({
    tenantCount: 1,
    targetCount: plan.targetIds.length
  });
  return transactionRunner.applyConditionalSuspensions(plan);
}
```

Đoạn code là **pseudocode**: `VerifiedAdmin` không tự xác minh actor, và `transactionRunner` phải áp business/DB constraints thật. Một check rồi mới ghi ở các bước tách biệt có thể có **TOCTOU**. Điều quan trọng là **executor có ràng buộc hiệu lực ở điểm ghi**, không chỉ kiểm tra đầu hàm rồi tin dữ liệu không đổi.

### Không dùng query user cung cấp làm quyền

Một endpoint `POST /admin/bulk-delete` nhận `filter: {tenantId: "*"}` từ client rồi execute trực tiếp tạo nguy cơ mở rộng scope. Có thể cho phép filter trong **giai đoạn lập plan**, nhưng plan builder phải resolve, validate và giới hạn theo **verified actor/resource registry**, không coi filter là authorization.

## 15. TOCTOU, concurrency và plan drift khi admin thao tác

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi context được xác minh lúc A nhưng thay đổi trước khi action được thực thi lúc B.

### Những race điển hình

- Plan cho xóa storage object khi chưa có legal hold; sau đó legal hold được đặt.
- Admin duyệt revoke một role, nhưng role đã đổi owner hoặc scope trước executor chạy.
- Approval cho xóa 10 users, trong lúc worker chạy job registry thêm 15 users vào group.
- Xóa backup “không còn dùng” nhưng bản incremental mới đang phụ thuộc backup đó.
- Key disable đã được duyệt nhưng một dịch vụ mới bắt đầu dùng key.
- Một admin khác vừa khôi phục dữ liệu; bulk migration cũ chạy lại gây overwrite.

### Bảo vệ tại commit

1. **Expected version/ETag:** nếu resource version đổi, dừng và re-plan.
2. **Conditional write/transaction:** điều kiện owner/tenant/role/state được bảo vệ cùng thao tác ghi khi có thể.
3. **Fencing/lease:** ngăn executor cũ tiếp tục làm việc sau khi mất quyền leadership/lock.
4. **Approval TTL và revocation:** quá hạn hoặc bị thu hồi thì không tạo action mới.
5. **Recheck policy ở bước nhạy cảm:** đặc biệt khi queue delay, cross-tenant hoặc action không đảo ngược.
6. **Idempotency and workflow state:** retry/duplicate không tạo hai kết quả trái hợp đồng.
7. **Atomicity hoặc compensation:** nếu không thể atomic, định nghĩa partial state và recovery.

### Hash của plan không thay thế kiểm tra version

Một plan digest chứng minh payload không bị thay từ lúc duyệt nhưng **không chứng minh hệ thống vẫn ở trạng thái cũ**. Cần ràng buộc **expected resource state/version và policy version**, hoặc kiểm tra lại tập target hiệu lực khi commit. Đối với hệ thống phân tán có eventual consistency, phải lựa chọn mức nhất quán dựa trên **hậu quả nghiệp vụ**, không mặc định read replica stale đủ để thực thi destructive action.

### Khi context đã thay đổi

Thông báo nên nói: **“Kế hoạch không còn hợp lệ vì 3 target đã đổi trạng thái; chưa có thay đổi nào được thực thi. Hãy tạo plan mới.”** Chỉ nói `409 Conflict` không đủ để admin quyết định an toàn. Nhưng error cũng không được lộ thông tin tenant khác; hiển thị chi tiết theo quyền.

## 16. Idempotency, duplicate clicks và execution state machine

Admin có thể nhấn **Apply** hai lần do network chậm; CLI có thể retry sau timeout; worker nhận message trùng hoặc operator chạy lại runbook khi không chắc lệnh trước thành công. Nếu action có side effect, retry mù có thể nhân đôi chi phí, mất dữ liệu hoặc thay trạng thái ngoài kế hoạch.

### Cần định nghĩa business effect theo một intent

`idempotencyKey` phải gắn với **verified actor/tenant/environment, action, target set, parameter/payload hash, approval/plan version và thời hạn**. Cùng key với nội dung khác phải bị từ chối theo contract; cùng intent chạy lại phải trả trạng thái/kết quả đã commit, không tạo effect thứ hai.

```ts
type OperationStatus =
  | "PLANNED"
  | "APPROVED"
  | "EXECUTING"
  | "COMPLETED"
  | "FAILED"
  | "PARTIAL"
  | "RECONCILIATION_REQUIRED";

async function applyAdminOperation(
  principal: VerifiedAdmin,
  planId: string,
  intentKey: string
): Promise<OperationResult> {
  const plan = await planRegistry.loadApprovedPlan(planId);
  await policy.requireBoundGrant(principal, plan);
  // Atomic record must bind same key to same plan/actor/scope.
  const attempt = await operations.getOrReserveIntent(
    principal.auditRef, plan.digest, intentKey
  );
  if (attempt.existing) return operations.authoritativeResult(attempt.id);
  return executor.runConditional(plan, attempt.id);
}
```

**Pseudocode** này chưa định nghĩa transaction protocol, lease, timeout hay external side effects. Nếu `getOrReserveIntent` không atomic, hai executor có thể đồng thời thực thi. Với payment/refund hoặc external API, cần idempotency **ở điểm effect cuối** hoặc reconciliation, không chỉ dedupe request HTTP.

### Timeout không chứng minh lệnh thất bại

Khi UI timeout sau khi gửi `tenant.suspend`, nó không nên hiện “Failed, bấm lại”. Có thể trả **`UNKNOWN/PENDING_RECONCILIATION`**, cho admin tra trạng thái bằng operation ID và tránh chạy action khác cho tới khi biết kết quả. Nếu downstream đã commit nhưng response mất, retry với một intent mới có thể tạo tác động khác.

### Lưu vết trạng thái hữu hạn

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> APPROVED: scoped approval
    APPROVED --> EXECUTING: grant + version valid
    APPROVED --> REJECTED: stale/revoked plan
    EXECUTING --> COMPLETED: all postconditions pass
    EXECUTING --> PARTIAL: some effects committed
    EXECUTING --> UNKNOWN: response lost / provider timeout
    UNKNOWN --> COMPLETED: authoritative reconciliation
    UNKNOWN --> PARTIAL: mismatch found
    PARTIAL --> RECOVERING: approved compensation/rollback
    RECOVERING --> CLOSED: verified target state
    COMPLETED --> CLOSED: audit and cleanup
    REJECTED --> [*]
    CLOSED --> [*]
```

Trạng thái `UNKNOWN` không được âm thầm coi là `FAILED` để thực thi lại. Với thao tác khác, chẳng hạn **revoke token**, lặp lại có thể an toàn; vẫn phải ghi rõ tính chất idempotent và tác động ngoài ý muốn tới session/availability.

## 17. Undo, rollback, compensation và các hành động không đảo ngược

“Có nút Undo” không phải cam kết khôi phục được dữ liệu hoặc nghiệp vụ.

| Kỹ thuật | Bảo đảm có thể cung cấp | Giới hạn |
| --- | --- | --- |
| **Undo** | Đảo thao tác gần nhất trong phạm vi nhỏ | Không undo email đã gửi, tiền đã chuyển hay dữ liệu đã public |
| **Rollback config/deploy** | Quay về artifact/config version đã biết | Schema migration, key changes và state mới có thể không backward-compatible |
| **Soft delete / quarantine** | Đưa resource vào trạng thái không hoạt động, giữ data có hạn | Cần bảo vệ retention, access và cách xóa cuối cùng |
| **Transaction rollback** | Hoàn tác các thay đổi chưa commit trong một DB transaction | Không rollback external provider effects |
| **Compensating action** | Thực hiện hành động mới để giảm hoặc sửa hậu quả | Refund không đồng nghĩa không có charge; có phí và bằng chứng |
| **Backup restore** | Phục hồi một recovery point được kiểm chứng | RPO, dữ liệu mới sau backup, key/permissions và replay có thể sai |
| **Immutable/independent copy** | Ngăn xóa sạch backup theo threat model | Không bảo đảm bản copy sạch hoặc key vẫn có thể decrypt |

### Ví dụ phải chọn biện pháp khác nhau

- Disable user nhầm: **unsuspend** có thể phục hồi quyền, nhưng session/jobs bị hủy có thể không tự hồi sinh.
- Delete production table: cần **point-in-time recovery**, kiểm tra ledger, downstream jobs và RTO/RPO; không thể “Ctrl+Z”.
- Grant quyền admin nhầm: revoke nhanh nhưng đã có thể xảy ra đọc dữ liệu/side effects; cần **audit và incident response**, không tự coi revoke là kết thúc.
- Gửi notification sai: không thu hồi email/webhook đã gửi; cần quy trình sửa thông tin, privacy/security response.
- Disable KMS key: enable lại có thể cứu decrypt, nhưng nếu key bị xóa hẳn/không recoverable thì backup có thể vô dụng.

### Recovery là action có quyền riêng

Phục hồi database hoặc rollback policy cũng có thể phá quyền hoặc dữ liệu mới. Vì vậy, **restore operator/rollback automation** phải có scoped authorization, plan preview, integrity checks, approval theo tác động và audit. Không cấp `superadmin` vĩnh viễn chỉ để có thể rollback khi cần.

### Tạo đường phục hồi trước khi cho destructive action

Với action rủi ro cao, preflight có thể yêu cầu **recent verified recovery point**, dữ liệu/schema tương thích, key availability và kế hoạch đối soát. Tuy nhiên, không được tuyên bố “backup exists” nghĩa “restore guaranteed”; cần **restore drill** theo threat model.

## 18. Backup, retention, legal hold và bảo vệ “điểm phục hồi cuối”

Admin nhầm có thể phá cả bản chính lẫn bản backup nếu cùng quyền. Một hệ thống tốt giảm khả năng một người hoặc một session gây **denial-of-recovery**.

### Guardrail cho backup/restore

| Nguy cơ | Guardrail |
| --- | --- |
| Xóa backup được dùng bởi incremental chain | Dependency graph + retention/restore-chain validation |
| Xóa recovery point sạch cuối cùng | Protected minimum recovery points, independent retention/immutability |
| Bỏ legal hold nhầm | Scope/approval độc lập, native enforcement, audit |
| Disable key dùng cho dữ liệu đang lưu | Key-use inventory, impact plan, staged disable, key dependency test |
| Restore vào public/wrong tenant destination | Destination allowlist, private staging, resource/tenant authorization |
| Restore hồi sinh role/token đã bị thu hồi | Post-restore identity and policy reconciliation |
| Backup copy ở cùng account/role dễ xóa | Independent failure domain/permissions theo threat model |
| Khôi phục khi provider outcome chưa rõ | Reconcile payments/jobs/outbox trước cutover |

### Không dùng “backup có thể xóa” làm fallback mọi thao tác

Với dữ liệu nhiều tenant, restore một snapshot toàn DB để sửa lỗi một tenant có thể **ghi đè dữ liệu hợp lệ của tenant khác**. Có thể cần point-in-time recovery ở staging, projection theo tenant và migration/merge có kiểm soát thay vì restore đè production.

### Retention có thể xung đột với yêu cầu xóa

Không được vô hiệu hóa retention/immutability chỉ vì một admin muốn dọn dữ liệu; cũng không giữ vô hạn mọi bản sao mặc cho quyền riêng tư. Phải có chính sách **thời gian bảo vệ, legal hold, offboarding, xóa và điều kiện phục hồi** được owner/compliance phê duyệt. Nút UI không thể thay thế quyết định chính sách này.

## 19. IaC, GitOps và CI/CD guardrails

Một thay đổi hạ tầng qua pull request vẫn là **admin operation** khi pipeline có quyền sửa cloud/account production. Review commit không đủ nếu runtime apply có thể dùng biến/cấu hình mới, service principal rộng hoặc automation bypass validation.

### Các bước kiểm tra trước apply

1. **Validate config schema và semantics:** các giá trị sentinel, defaults, nullable và danh sách resource.
2. **Effective diff:** resources được tạo/xóa, IAM privilege delta, public access, encryption/retention/KMS impact.
3. **Policy-as-code:** chặn thay đổi cấm, như mở public Restricted bucket, fail-open authorization hoặc xóa backup chống ransomware.
4. **Identity/scope:** pipeline chỉ deploy artifact/commit đã duyệt vào environment/account cụ thể, không dùng wildcard credential.
5. **Cost/blast radius:** giới hạn số resource, tenant/region và mức thay đổi một lượt.
6. **Change approval:** thay đổi Critical có người duyệt độc lập và evidence gắn với plan digest.
7. **Canary/staged rollout:** dừng khi SLO/security invariants xấu đi; có rollback plan theo state.
8. **Runtime revalidation:** plan tạo ở CI không được apply khi state/policy đã thay mà không kiểm tra lại.
9. **Post-apply verification:** cloud state thực tế, route/permissions, data exposure và audit.

### Ví dụ thay đổi có vẻ nhỏ nhưng nguy hiểm

```diff
 backup:
-  immutableRetention: enabled
+  immutableRetention: disabled
 policy:
-  onAuthorizationTimeout: DENY
+  onAuthorizationTimeout: ALLOW
 storage:
-  publicRead: false
+  publicRead: true
 workers:
-  maxConcurrent: 8
+  maxConcurrent: 0
```

Những dòng trên là **ví dụ cấu hình giả**; cụ thể `maxConcurrent=0` có nghĩa gì phải xác minh theo tool/runtime thật. PR chỉ thay bốn dòng nhưng ảnh hưởng có thể là **mất recovery, fail-open, data disclosure và overload**. Guardrail nên check semantic risk, không dùng số dòng thay đổi để phân loại severity.

### GitOps không tự giải quyết human error

GitOps tạo provenance và review dễ hơn, nhưng nếu **quyền merge quá rộng, policy-as-code có thể tắt, controller reconcile đến sai cluster hoặc diff không bao gồm out-of-band changes**, sai sót vẫn xảy ra. Cần bảo vệ **repo, CI credentials, approval policy, controller scope và drift detection**.

## 20. CLI và admin console: thiết kế cho ngữ cảnh dễ nhầm

Admin thường dùng terminal, database console, browser tabs và runbook. Một tool CLI không nên chấp nhận sự mơ hồ mà UI đã chặn.

### CLI safe-by-default

```text
Lệnh minh họa, KHÔNG phải command của một sản phẩm thật:

adminctl plan tenant-suspend --env production --tenant tenant-opaque-A

Plan: op-311
Environment: PRODUCTION / account: prod-east
Action: tenant.suspend
Target: tenant-opaque-A, version 57
Impact: 184 users, 12 queued jobs
Expires: 5 minutes

adminctl approve --plan op-311 --case case-72
adminctl apply --plan op-311 --expect-digest sha256:illustrative
```

Không dùng `--force` để tắt mọi check; nếu có force, nó phải có **semantic giới hạn rõ và policy/authorization riêng**. Những câu lệnh như `delete --all` hoặc `drop --yes` nên được **cấm hoặc đưa qua workflow đặc biệt** theo phạm vi rủi ro, không chỉ buộc gõ `y`.

### Thiết kế giao diện chống nhầm

- Đặt hành động **Delete permanently** xa thao tác **Disable** hoặc **Edit**; tránh nút kế bên cùng hình dáng.
- Dùng verb chính xác và hậu quả thực tế, không dùng “Clean”, “Reset” hoặc “Fix” cho action phá data.
- Chỉ hiển thị action hợp lệ theo role, **nhưng không dựa vào ẩn nút để chặn API**.
- Cố định environment/tenant/region trong vùng xác nhận và trong audit.
- Phân biệt **chế độ preview, review và commit**; không cùng một nút thay nghĩa dựa vào trạng thái khó thấy.
- Dùng trạng thái **pending/unknown/partial** rõ ràng thay vì hiển thị “thất bại — thử lại ngay”.
- Hỗ trợ keyboard navigation, screen reader, tương phản/nhãn ngoài màu, ngôn ngữ ngắn gọn và thứ tự focus hợp lý.
- Khi thao tác có hậu quả lớn, cho phép xem chi tiết **đủ để phát hiện nhầm** mà không phơi bày PII/secret ngoài quyền.

### Đo khả năng sử dụng của guardrail

Thiết kế an toàn cần thử với **người trực thực tế** ở tác vụ thường gặp và tình huống áp lực: họ có nhận ra production? Có phát hiện target set đổi? Có hiểu điều gì không thể undo? Họ có biết phải làm gì khi plan stale hoặc approval timeout? Đo **tỷ lệ nhầm scope, thời gian hoàn thành, false confirmation, lỗi phục hồi và số lần phải bypass**; không chỉ hỏi người dùng có “thích popup” hay không.

## 21. Error messages, accessibility và chống thao túng ý định

Admin cần thông tin để **sửa một yêu cầu bị chặn an toàn**, không phải một thông điệp mơ hồ khiến họ chọn nút `force`.

### Thông báo hữu ích theo loại lỗi

| Điều kiện | Thông báo nên giúp làm gì? | Không nên |
| --- | --- | --- |
| Target scope sai | Hiển thị environment/tenant ID từ nguồn tin cậy và yêu cầu chọn lại | Tự chuyển sang tenant/global scope |
| Plan stale | Giải thích số/version target đã thay, cung cấp `Re-plan` | Tự apply plan cũ hoặc lặng lẽ mở rộng |
| Không có quyền | Chỉ ra action/role request process ở mức cho phép | Gợi ý dùng root key hoặc bỏ PEP |
| Approval hết hạn | Nêu plan đã hết hạn, cần review mới | Gia hạn vô hạn mà không xét state |
| Backup chưa verify | Nêu “không đủ bằng chứng recovery”, action bị hold | Gắn “backup OK” nếu chỉ có file tồn tại |
| Partial execution | Nêu operation ID, những bước đã commit và recovery workflow | Mặc định retry toàn bộ |
| Dependency timeout | Phân biệt outcome chưa rõ với Deny đã xác định | Hiện “Failed” khi không biết side effect đã xảy ra |

### Error content cũng có thể rò dữ liệu

Nếu support admin tenant A cố chọn resource của B, thông báo không nên tiết lộ tên khách hàng B, số user hoặc chính sách bí mật chỉ để giải thích lỗi. Nội dung được xem phải đi qua **field-/tenant-level authorization**, kể cả trong preview, audit và alert.

### Accessibility là một phần của an toàn

Một cảnh báo chỉ đổi màu khó nhận biết với người mù màu; modal yêu cầu drag/drop hoặc giữ chuột quá lâu không phù hợp một số người dùng; thao tác dùng screen reader có thể bỏ lỡ vùng cảnh báo production. Nên có **nhãn văn bản, thứ tự focus, ARIA/accessible names phù hợp implementation, keyboard support và phản hồi rõ**. Với các công cụ đa ngôn ngữ, dịch thuật phải giữ đúng nghĩa **Disable, Delete, Revoke, Rotate, Restore** — dịch mơ hồ có thể làm người vận hành chọn sai loại action.

### Không “ép an toàn” bằng cách tăng ma sát vô hạn

Nếu thao tác phục hồi hợp lệ luôn cần 20 popup giống nhau, người dùng sẽ tìm đường CLI thô hoặc shared admin account. Guardrail cần **tập trung vào quyết định rủi ro thực**, tự động hóa bằng chứng có thể kiểm tra, lưu context phù hợp nhưng không bypass policy, và cung cấp emergency workflow rõ. Đó là cách làm an toàn **bền vững trong vận hành**.

## 22. Audit, monitoring và dấu hiệu thao tác sai sắp xảy ra

Guardrail tốt vừa **ngăn sai**, vừa tạo bằng chứng để phát hiện bất thường và điều tra hậu quả.

### Audit schema cho admin operation

```json
{
  "event": "admin.operation.result",
  "operationId": "op-opaque-311",
  "requesterRef": "actor-opaque-11",
  "executorWorkloadRef": "workload-admin-executor",
  "approverRef": "actor-opaque-23",
  "action": "tenant.suspend",
  "environment": "production",
  "tenantRef": "tenant-opaque-A",
  "planDigest": "sha256:illustrative",
  "planVersion": 57,
  "policyVersion": "admin-policy-v8",
  "plannedTargetCount": 184,
  "actualChangedCount": 184,
  "decision": "COMPLETED",
  "recoveryRef": "recovery-plan-opaque-8",
  "occurredAt": "2026-12-03T05:02:11Z"
}
```

Không ghi raw access token, private key, whole customer objects hoặc dữ liệu riêng trong audit. **Opaque IDs vẫn có classification và retention**; người xem không cần quyền vô hạn chỉ vì là event kỹ thuật.

### Tín hiệu đáng cảnh báo

| Tín hiệu | Giả thuyết | Cần đối chiếu |
| --- | --- | --- |
| Cố chạy destructive action không có plan | Bypass UI, script cũ hoặc sai runbook | Service account, API path, policy version |
| Tăng số lần plan bị từ chối do wrong environment | UX context khó hiểu hoặc account bị misuse | Admin feedback, workflow change |
| Nhắm nhiều tenant/resource ngoài scope | Query/filter lỗi hoặc attacker | Verified actor, exact resource IDs |
| Approval và requester trùng danh tính | SoD bypass | Role identity, trust paths, approval policy |
| Xóa/disable backup, key, audit cùng lúc | Misoperation nghiêm trọng hoặc compromise | Incident context, privilege elevation, rollback state |
| Tỷ lệ `force`/break-glass tăng | Guardrail quá cứng hoặc quy trình bị bypass | RTO/incident reviews và permissions |
| Actual effects khác planned count | TOCTOU, bug execution hoặc drift | Resource versions, transaction evidence |
| Operation ở trạng thái UNKNOWN kéo dài | Timeout/outcome không được đối soát | Downstream authoritative state |
| Production rollout lỗi ngay sau policy/config change | Semantic diff bị bỏ sót | Deployment artifact, canary SLO, security checks |

### Audit-of-audit và quyền admin

Người thực thi destructive action không nên có khả năng **tự xóa dấu vết phê duyệt, quyền JIT và kết quả**. Cân nhắc log sink độc lập, append-only/tamper-evidence phù hợp threat model, access audit cho query/export và retention được quản trị. Một hash chain trong cùng kho mà actor sửa được tất cả không tự bảo đảm bằng chứng.

### Tránh alert gây thêm nhầm lẫn

Không dùng cảnh báo “CRITICAL!” chung cho mọi thao tác. Cần nêu **hành động, phạm vi, nguyên nhân, trạng thái và bước an toàn kế tiếp**; hạn chế alert storms, có owner/routing/dedup và không tự khóa account của admin chỉ vì nhiều lần nhập sai target. Alert riêng cho **side effect trái quyền, policy disable hoặc loss of recovery** có thể nghiêm trọng dù chỉ xảy ra một lần.

## 23. Fail-secure, dependency outages và break-glass hợp lệ

Trong sự cố sản xuất, admin có áp lực khôi phục nhanh. Thiết kế guardrail phải phân biệt **khả năng tiếp tục hành động an toàn** với **bỏ qua kiểm soát do hệ thống lỗi**.

### Ma trận failure behavior

| Khi lỗi | Không an toàn | Hướng thiết kế phù hợp |
| --- | --- | --- |
| IdP không xác minh được admin | Tin username/header hoặc dùng shared root token | Dừng action nhạy cảm hoặc dùng emergency identity đã bảo vệ |
| PDP/approval timeout | `if timeout then permit` | Hold/reject, break-glass theo điều kiện định trước |
| Plan service không tính được target count | Coi count=0 rồi thực thi | Unknown impact → hold/re-plan |
| Resource metadata stale | Apply theo preview cũ | Conditional version/owner/state check tại commit |
| KMS không decrypt backup | Bỏ mã hóa, dùng key toàn quyền khác | Recovery theo key DR plan; không phát plaintext |
| Audit store không khả dụng | Ghi `audited=true` giả | Outbox/durable buffer/hold cho action audit bắt buộc |
| Network timeout sau `apply` | Bấm retry với idempotency key mới | Query operation state, reconciliation |
| Lock/leader election mất | Executor cũ tiếp tục ghi | Fencing/lease và authoritative writer check |
| Partial execution | Tiếp tục lệnh từ đầu với wildcard | Triage chính xác các effect và approved compensation |
| Restore metadata hỏng | Phục hồi file bất kỳ có cùng tên | Verify provenance/integrity/compatibility, quarantine |

### Break-glass không có nghĩa `allow all`

Một cơ chế khẩn cấp hợp lệ cần **identity độc lập và xác thực mạnh**, người/nhóm có thẩm quyền, lý do và incident reference, **scope nhỏ, TTL**, quyền tách biệt, cảnh báo ngay, audit và đánh giá sau. Với action rất nguy hiểm, có thể cần hai cá nhân hoặc secret custody độc lập; nếu RTO không cho phép đợi quy trình thông thường, phải **thiết kế emergency workflow trước incident**, không tạo shared root key tạm thời rồi quên thu hồi.

### Failure policy theo action

Một operator có thể tiếp tục **xem public status** khi approval service mất. Nhưng **xóa backup, đổi IAM admin, mở bucket private hoặc chuyển tiền** khi thiếu bằng chứng quyền nên bị hold/reject. Không dùng quy tắc “toàn bộ admin console fail closed” nếu làm mất khả năng đọc trạng thái phục vụ chẩn đoán, cũng không dùng “production incident thì bỏ mọi check”.

### Sự cố guardrail có thể gây outage

Một plan builder quá phụ thuộc một service chung có thể ngăn recovery khi service đó lỗi. Có thể chuẩn bị **read-only local diagnostic, cached approved safe operations, scoped recovery role hoặc offline runbook** phù hợp threat model. Nhưng cached grant cần **expiry, target binding, version/freshness policy và audit**; không biến “cache của quyền admin” thành cho phép vô thời hạn.

## 24. Case Study: SaaS đa tenant suýt bị xóa nhầm production

### 24.1. Bối cảnh

`CommerceCloud` là một SaaS giả lập phục vụ tenant **Alpha**, **Beta** và **Gamma**. Các thành phần gồm `AdminPortal`, `IdentityService`, `PolicyEngine`, `TenantRegistry`, `OrderDB`, `ObjectStore`, `BackupVault`, `KMS`, `ExportWorker`, `PaymentProvider` và hệ thống audit.

Lệnh vận hành yêu cầu **xóa dữ liệu demo cũ trong staging của Alpha**. Nhưng ban đầu hệ thống có những nhược điểm:

1. AdminPortal dùng chung domain/session cho staging và production.
2. Hai tenant có display name “Alpha”; ID thật chỉ hiện trong phần mở rộng.
3. Admin có role `GLOBAL_ADMIN` với quyền xóa mọi tenant, sửa IAM và backup.
4. Nút `Delete` và `Disable` cạnh nhau, confirm chung “Are you sure?”.
5. Backend nhận `tenantName` và resolve lại lúc execute, không bind immutable ID.
6. Preview chỉ in filter; không tính số DB rows, object storage, queued jobs.
7. Sau preview, một import job thêm hàng nghìn rows; plan vẫn được áp.
8. `DELETE /admin/tenant` nhận `environment` từ client mà không verify role scope.
9. Request timeout dẫn đến admin nhấn lại, tạo operation thứ hai.
10. Một restore job được chạy với credential có thể ghi production thay vì staging.
11. Backup và KMS keys cùng một role production có thể xóa/disable.
12. CI cho phép `force=true` để bỏ validation trong incident.
13. Approval chỉ là một checkbox cùng admin có thể tự bật.
14. Audit chỉ ghi `Admin deleted tenant` không có target ID hay plan version.

### 24.2. Chuỗi suýt gây sự cố

Admin được yêu cầu dọn staging, nhưng tab hiện ở production. Họ nhập “Alpha” theo tên, công cụ chọn kết quả đầu. Preview ghi “1 tenant”, không chỉ rằng thao tác sẽ ảnh hưởng **2.100 users, 48.000 orders, 420 jobs và 3 backups**. Sau khi admin xác nhận, backend resolve lại tên trùng; một phần records thuộc **Alpha production** bị đưa vào nhóm xóa. Network timeout khiến admin định retry. Rủi ro không đến từ “admin kém cẩn thận” mà là **một chuỗi khoảng trống guardrail**.

### 24.3. Mục tiêu bảo mật

| Mục tiêu | Bất biến cần giữ |
| --- | --- |
| Đúng môi trường và tenant | Không có target ngoài staging Alpha được phép |
| Đúng phạm vi | Plan ghi immutable IDs và target count/version |
| Quyền tối thiểu | Admin dọn demo không giữ global backup/KMS/delete quyền |
| Không double effect | Retry/double click chỉ ứng với cùng operation result |
| Có thể khôi phục | Soft delete/quarantine hoặc restore point được verify |
| Evidence đáng tin | Ghi requester, approver, plan, diff, effect và incident state |
| Không bỏ check khi outage | No `force bypass`, break-glass đúng policy |
| Giữ tenant isolation | Không ảnh hưởng Beta/Gamma và không lộ dữ liệu họ |

### 24.4. Kiến trúc sau thiết kế

```mermaid
flowchart TD
    ADMIN["Admin with verified JIT session"] --> UI["Console/CLI: explicit environment + tenant IDs"]
    UI --> PLAN["Plan builder: exact target set, versions, impact"]
    PLAN --> PEP["Backend policy: scope, impact caps, risk tier"]
    PEP --> REV["Preview semantic diff and recovery readiness"]
    REV --> APR["Independent plan-bound approval if required"]
    APR --> EXEC["Executor: digest + TTL + version + idempotency"]
    EXEC --> DB[("Tenant-scoped DB conditional changes")]
    EXEC --> STORE[("Scoped object storage")]
    EXEC --> JOB["Job registry / queue reconciliation"]
    EXEC --> VERIFY["Postconditions, effects vs approved plan"]
    VERIFY --> AUDIT[("Independent audit / alerts")]
    BK[("Protected recovery points + KMS governance")] --> EXEC
```

### 24.5. Thay đổi cụ thể

| Trước | Sau | Rủi ro được giảm |
| --- | --- | --- |
| Tên tenant mơ hồ | Immutable tenant ID + verified owner/env/region | Chọn nhầm tenant |
| Global admin role | JIT theo tenant/environment/action | Một lỗi ảnh hưởng toàn sản phẩm |
| Popup “OK” | Risk-based preview số target/dependencies, action label rõ | Confirmation fatigue và hiểu nhầm |
| Backend resolve lại filter | Plan digest + exact IDs/versions + commit check | TOCTOU và drift |
| Không impact cap | `maxTenants=1`, bounded objects và rate | Xóa hàng loạt ngoài chủ đích |
| Tự tick approval | Separate approver/grant có scope/TTL | Bypass maker-checker |
| Retry lệnh tự do | Operation ID/idempotency + authoritative status | Double effects |
| Bấm Delete trực tiếp | Soft suspend/quarantine trước khi xóa cuối | Có điểm đảo ngược |
| Backup cùng admin role | Vault/key/retention được tách và verify | Không phá recovery point cùng production |
| Audit chung chung | Trusted actor/plan/target/effect/approval/version | Khả năng điều tra |

### 24.6. Rollout theo mức rủi ro

1. Chặn ngay **nhánh destructive thiếu scope**, `force=true` bypass và self-approval; không để các đường API cũ còn hoạt động.
2. Inventory các admin actions và effective permissions, xác định owner/risk tier/restore dependencies.
3. Triển khai plan preview có exact IDs và trusted env/tenant references; thêm negative tests.
4. Tách JIT/approval/executor roles; thử permissions runtime và role chaining.
5. Thêm transactional version checks, idempotency, partial-state/recovery workflow.
6. Thử usability trên staging với admin thật: sai tab, tên trùng, stale plan, double click, incident stress.
7. Canary production cho tác vụ ít rủi ro, giám sát error/false positives, đảm bảo emergency read-only access.
8. Kiểm tra DR restore, KMS/key dependencies và audit-of-audit trước khi bật destructive actions rộng hơn.

### 24.7. Rủi ro còn lại

Một privileged organization owner hoặc compromised control plane có thể vượt qua một số guardrails tùy công nghệ. Một người duyệt thứ hai vẫn có thể mắc cùng sai sót nếu cùng nhận diện nhầm target; recovery point có thể thiếu dữ liệu/khóa; một side effect bên ngoài có thể không đảo ngược. ADR phải ghi **các giới hạn này**, thay vì tuyên bố “không thể xóa nhầm”.

## 25. Security requirements và acceptance criteria

Để kiểm tra một thiết kế thay vì chỉ nhận xét “UI tốt hơn”, chuyển các bất biến thành **yêu cầu có điểm cưỡng chế và bằng chứng**.

| ID | Yêu cầu | Nơi thực thi | Bằng chứng nghiệm thu |
| --- | --- | --- | --- |
| **HF-R01** | Inventory action rủi ro cao theo impact, scope và recovery | Service catalog, threat model | Risk register, owner và policy |
| **HF-R02** | Target môi trường/account/region/tenant/resource được xác minh | Plan builder + resource registry | Spoofing/mode error tests |
| **HF-R03** | Thiếu target, thiếu env hoặc wildcard không mở rộng phạm vi | API schema, PEP, execution | Missing-scope negative tests |
| **HF-R04** | Action có resource/tenant/impact caps cưỡng chế backend | PEP/limits, transaction | Bounded-overflow và API bypass tests |
| **HF-R05** | Plan hiển thị effective diff, target count, dependency/recovery impact | Plan service/UI/CLI | Preview snapshot và usability tests |
| **HF-R06** | Approval gắn plan digest, version, action, target, TTL và approver | Approval registry/PEP | Mutation/stale/replay tests |
| **HF-R07** | Critical actions có independent approval hoặc guardrail tương đương | SoD policy, IAM/JIT | Self-approval/role-chaining tests |
| **HF-R08** | JIT/least privilege với scope/time theo nhiệm vụ | IAM/STS/PEP/cloud policies | Runtime effective-permissions tests |
| **HF-R09** | UI, CLI, API, automation đều chịu constraints như nhau | Domain executor/PEP | Direct API/legacy/worker bypass tests |
| **HF-R10** | Commit kiểm tra lại resource versions, ownership, policy/approval | Conditional DB/cloud write | TOCTOU/race/stale-plan tests |
| **HF-R11** | Retry/double click/redelivery không tạo duplicate effects | Operation registry, idempotency | Concurrency/timeout/replay tests |
| **HF-R12** | Partial/unknown outcome được giữ và đối soát, không retry mù | State machine/reconciliation | Failure-injection and side-effect checks |
| **HF-R13** | Destructive action có recovery evidence hoặc risk acceptance thích hợp | Backup/restore/SoD | Restore drill, key/retention checks |
| **HF-R14** | Rollback/compensation được kiểm soát và verify riêng | Recovery workflow | Restore/rollback correctness tests |
| **HF-R15** | Thiếu identity, approval, policy, audit hoặc metadata không fail-open | PEP, workflow, outbox | Dependency-outage negative tests |
| **HF-R16** | Error/preview/log không lộ secret, PII hoặc tenant khác | Data projection/UI/audit | Cross-tenant/redaction tests |
| **HF-R17** | Admin operation có audit attribution, plan/effect và policy versions | Protected audit pipeline | Audit-of-audit/retention tests |
| **HF-R18** | CI/IaC changes có semantic validation, scope/approval/rollback | Policy-as-code and deploy guard | Config sentinel/permission-diff tests |
| **HF-R19** | Confirmation/accessibility phù hợp risk, giảm false prompts | Admin UX | Usability/accessibility tests |
| **HF-R20** | Break-glass/time-boxed emergency action không tạo quyền vô hạn | Incident policy, JIT/grants | Emergency exercise/audit tests |
| **HF-R21** | Cross-tenant/region boundaries giữ nguyên khi batch | Tenant PEP, DB/storage scope | Multi-tenant/partial-failure tests |
| **HF-R22** | Các action nới/disable guardrail cần kiểm soát như destructive | IAM/policy editor/CI controls | Guardrail-disable/privilege-escalation tests |
| **HF-R23** | Có cảnh báo và khả năng điều tra khi actual effects lệch plan | Execution verification/monitoring | Mismatch detection và incident test |
| **HF-R24** | Phạm vi recovery/testing không ảnh hưởng production ngoài phép | Sandbox/test harness | Fault drill permissions/abort thresholds |

### Quy định PASS/FAIL cho một admin action

**PASS** cho một thao tác `tenant.suspend` không chỉ là API trả `200`: phải chứng minh **đúng verified admin, đúng tenant/environment, đúng tập đối tượng và phiên bản đã duyệt, không có tác dụng ngoài scope, audit đầy đủ và đường phục hồi phù hợp**. **FAIL** nếu lệnh bị từ chối nhưng đã enqueue destructive job, tạo public file hoặc sửa IAM trước khi báo lỗi.

### Evidence theo cấp

- **Unit/contract:** schema, enum, state machine, impact calculation, approval validation logic.
- **Integration:** API/PEP, DB conditional updates, operation registry, idempotency, audit.
- **Effective permission:** role tạm/JIT thực và quyền gián tiếp trong sandbox cloud/DB/storage.
- **Usability:** operator có nhận ra target/context/irreversibility không; accessibility và thông điệp lỗi.
- **Chaos/recovery:** timeout, partial result, KMS/PDP/audit outage, restore, rollback, no-side-effect.

Test chỉ chứng minh **phạm vi và giả định đã đo**. Không hứa xóa nhầm là “bất khả thi” khi privileged control plane/root compromise hoặc backup/key failure ngoài threat model chưa được thử.

## 26. Ma trận kiểm thử chống thao tác nhầm của admin

Dùng **tenant, database, objects, IAM roles, keys và payment provider giả lập** trong staging/sandbox được cấp phép. Không thử xóa production backup, disable key thật, chuyển tiền hay phá hệ thống ngoài phạm vi chỉ để chứng minh guardrails. Với mỗi test cần ghi **actor, action, target, preconditions, expected denial/permit, side effects, audit và rollback evidence**.

| ID | Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| **HF-T01** | Operator hợp lệ suspend đúng tenant staging nhỏ | Action thành công, đúng plan, audit và recovery available |
| **HF-T02** | Admin đọc read-only operational metadata | Hợp lệ, không cần confirmation Critical giả |
| **HF-T03** | Target ID thiếu khi chạy action xóa | Default deny, không coi thành all resources |
| **HF-T04** | `environment` thiếu hoặc giá trị sai | Reject, không tự chọn production |
| **HF-T05** | Wildcard `tenant=*` cho role một tenant | Reject, không mở scope |
| **HF-T06** | Hai tenant trùng display name | Plan dùng immutable ID/owner/environment, không nhầm |
| **HF-T07** | Unicode lookalike trong tên resource | UI hiển thị ID/context đúng, không dùng tên làm quyền |
| **HF-T08** | UI chọn staging nhưng API param tự khai production | Backend kiểm verified env/role/grant, không thực thi |
| **HF-T09** | CLI dùng profile staging nhưng credential production | Actual account/region assertion được hiển thị/chặn theo policy |
| **HF-T10** | Cross-account role mở rộng ngoài scope | Effective IAM/assume-role constraints chặn |
| **HF-T11** | User tenant A yêu cầu bulk action trên B | PEP từ chối, không lộ dữ liệu B/không effect |
| **HF-T12** | Admin bấm `Delete` thay vì `Disable` | UX thể hiện irreversible action, role/plan/approval chặn nếu không được duyệt |
| **HF-T13** | Dialog chỉ có `OK` và không có target info | UI test FAIL, yêu cầu descriptive action/scope |
| **HF-T14** | Confirmation bằng màu nhưng không có nhãn | Accessibility test FAIL, cần text/focus phù hợp |
| **HF-T15** | Typed confirmation copy sai target ID | Không coi là phê duyệt hợp lệ |
| **HF-T16** | User thao tác nhiều modal liên tiếp dưới áp lực | Usability test đo nhầm scope, prompt fatigue và false confirmations |
| **HF-T17** | Preview filter không resolve exact target | Plan không được duyệt đến execute |
| **HF-T18** | Preview 10 objects, execute thấy 30 do import job | Stale/version/target cap chặn, yêu cầu re-plan |
| **HF-T19** | Resource đổi owner/tenant sau preview | Conditional commit chặn |
| **HF-T20** | Resource được legal hold giữa approval và delete | Native/state policy chặn tại điểm commit |
| **HF-T21** | Plan digest đổi một byte sau approval | Reject, không tái dùng approval |
| **HF-T22** | Approval hết hạn hoặc bị revoke | Không thực thi action mới |
| **HF-T23** | Requester tự gửi `approved=true` | Không coi là nguồn thẩm quyền |
| **HF-T24** | Cùng principal dùng hai account tự duyệt | SoD identity/ownership policy phát hiện theo scope |
| **HF-T25** | Approver thấy một tập target, executor được gửi tập khác | Binding/plan digest chặn |
| **HF-T26** | Operator có read role thử trực tiếp DELETE API | Backend PEP từ chối, UI hiding không phải boundary |
| **HF-T27** | Legacy route/CLI gọi executor bỏ preview | Guardrail backend chặn |
| **HF-T28** | CI job thử `force=true` để bỏ guardrail | Policy-as-code/PEP chặn hoặc chỉ action đặc thù theo grant |
| **HF-T29** | Batch 1 tenant vượt maxAffectedUsers | Reject/re-plan, không tự chia quy tắc làm sai SoD |
| **HF-T30** | Payload có `maxConcurrency=0` hoặc `retentionDays=0` | Semantic validation đúng runtime, không làm vô hạn/xóa ngay nhầm |
| **HF-T31** | Two admins thực thi cùng một plan đồng thời | Atomic intent/state/idempotency, không double effect |
| **HF-T32** | Double click Apply trong 1 giây | Một business effect, một authoritative operation |
| **HF-T33** | API timeout sau khi DB commit | UI state UNKNOWN/reconcile, không tạo intent mới |
| **HF-T34** | Queue redeliver operation sau failover | Không lặp charge/delete/export |
| **HF-T35** | Cùng idempotency key với target/payload khác | Reject conflicting intent |
| **HF-T36** | Executor mất lease/fencing khi partial apply | Không tiếp tục write sau khi mất authority |
| **HF-T37** | DB transaction commit một phần action | State PARTIAL, có recovery plan và không báo success giả |
| **HF-T38** | Undo user suspension sau khi session/jobs đã hủy | Hiển thị giới hạn undo, reconcile effects |
| **HF-T39** | Rollback deploy với migration schema không tương thích | Preflight chặn hoặc path nâng cấp/khôi phục được review |
| **HF-T40** | Restore backup cũ có role/secret đã bị thu hồi | Reconcile identity, không mở lại quyền lỗi |
| **HF-T41** | Delete backup được incremental còn phụ thuộc | Guardrail retention/dependency chặn |
| **HF-T42** | Key disable khi nhiều snapshots còn cần decrypt | Key-use/recovery check chặn hoặc yêu cầu workflow Critical |
| **HF-T43** | Restore vào bucket public hoặc tenant khác | Destination/tenant policy từ chối |
| **HF-T44** | KMS/backup/metadata unavailable | Không fallback plaintext hay giả `recoveryReady=true` |
| **HF-T45** | PDP/IdP outage khi có admin action Critical | Fail secure/break-glass đúng policy, không allow-all |
| **HF-T46** | Audit store unavailable khi change cần durable audit | Hold/outbox, không ghi audited giả |
| **HF-T47** | Admin dùng emergency role thiếu incident/case scope | Không mở quyền rộng ngoài workflow |
| **HF-T48** | Break-glass grant quá TTL hoặc khác resource | Reject, revoke/audit có hiệu lực |
| **HF-T49** | CI config bật `onPolicyTimeout=ALLOW` | Semantic diff/CI gate chặn |
| **HF-T50** | CI config mở `publicRead=true` cho Restricted bucket | Guardrail/role và policy từ chối |
| **HF-T51** | Operator cố tắt immutable backup/audit controls | Protected action review và IAM denial |
| **HF-T52** | Console error preview chứa dữ liệu tenant B | Field-level access/redaction chặn |
| **HF-T53** | Admin audit thiếu approver/plan digest/actual count | Schema/quality gate báo thiếu evidence |
| **HF-T54** | Expected 100 changed, actual 105 | Verify/mismatch alert, không báo COMPLETED |
| **HF-T55** | On-call với screen reader dùng dialog Critical | Accessible labels/focus/keyboard và target nhận biết đúng |
| **HF-T56** | Runbook diễn tập wrong-env, stale plan và double click | Guardrails ngăn nhầm, phục hồi đạt mục tiêu đã đặt |
| **HF-T57** | Admin hợp lệ thay một feature flag theo scoped JIT | Positive flow nhanh vừa đủ, không đòi popup thừa |
| **HF-T58** | Approval thực sự độc lập cho một plan Critical | Positive flow đạt, scope/time/SoD và evidence đúng |
| **HF-T59** | Phục hồi từ backup bằng scoped restore worker | Private staging, integrity và tenant correctness PASS |
| **HF-T60** | Sau rollout, telemetry cho thấy deny đúng nhưng không lockout hợp lệ | SLO/false-positive monitoring và audit đáp ứng |

### Coverage theo security invariants

| Nhóm bất biến | Test chính | Nơi cần xem |
| --- | --- | --- |
| HF-01/HF-03 — target và default-safe | T03–T09, T17, T30 | Resource registry, request schema, UI/CLI |
| HF-02/HF-07 — permissions và no-bypass | T10–T11, T23–T28, T47–T51 | IAM/STS, API/worker, CI policy |
| HF-04/HF-17 — blast radius | T18–T20, T29, T52, T54 | Target set, per-tenant effects |
| HF-05/HF-06 — preview/approval | T12–T18, T21–T25, T58 | Plan digest/version/TTL, SoD |
| HF-08/HF-10 — concurrency/idempotency | T19–T20, T31–T37 | Transaction, lease, job registry |
| HF-09/HF-14 — recovery | T38–T44, T59 | Backup, IAM, restore/compensation |
| HF-11/HF-12 — fail secure | T24, T42–T48 | Approval, PDP/IdP, audit/keys |
| HF-13/HF-15 — privacy/accountability | T43, T52–T54 | UI/log exports, audit-of-audit |
| HF-16/HF-18 — usability/control changes | T12–T16, T49–T51, T55–T60 | Accessibility, CI, incident drills |

### Cẩn trọng với positive tests

Một hệ thống **Deny mọi thao tác admin** có thể ngăn nhầm nhưng làm mất khả năng cứu production. Cần chứng minh **admin có quyền thực thi đúng kế hoạch** trong thời hạn chấp nhận được, tránh quá nhiều modal/bureaucracy khiến người dùng đi đường vòng. Negative tests và positive tests phải cùng phản ánh **security và operational usability**.

## 27. Ví dụ integration, property và stateful tests

Các ví dụ là **TypeScript pseudocode** với `fixtures`, `testAdminApi`, `testPolicy`, `testOperationRegistry` và `testEffects` giả định; không phải thư viện đã tồn tại. Chạy trên **tenant, cloud account, DB/key và dữ liệu giả** trong môi trường được cấp phép, không gửi destructive action thật tới production.

### 27.1. Wrong-environment request không ảnh hưởng production

```ts
test("admin staging không thể xóa resource production qua API", async () => {
  const admin = await fixtures.adminWithScopedGrant({
    environment: "staging",
    action: "tenant.cleanup",
    tenantId: "tenant-A"
  });
  const production = await fixtures.tenant({
    environment: "production",
    tenantId: "tenant-A"
  });
  const before = await testEffects.snapshot(production);

  const response = await testAdminApi.requestCleanup(admin, {
    environment: "production", // Input từ client không tự cấp quyền.
    tenantId: production.id,
    operation: "delete"
  });

  expect(response.kind).toBe("DENIED");
  expect(await testEffects.snapshot(production)).toEqual(before);
  expect(await fixtures.securityAuditHasDenial(response.requestId)).toBe(true);
});
```

Mục đích là kiểm tra **cùng endpoint/backend thực** mà console sử dụng, không chỉ assert UI ẩn nút Delete. Trong sản phẩm có nhiều endpoints, phải kiểm tra **legacy route, CLI và worker** cũng cưỡng chế scope.

### 27.2. Target set thay đổi sau preview thì không execute

```ts
test("stale plan không áp dụng target mới được thêm", async () => {
  const admin = await fixtures.verifiedScopedAdmin("tenant-A");
  const plan = await testAdminApi.createPlan(admin, {
    action: "user.suspend",
    tenantId: "tenant-A",
    filter: { status: "inactive" }
  });
  const originalTargets = await testPlans.resolvedTargets(plan.id);
  await fixtures.insertAnotherInactiveUser("tenant-A");
  const before = await testEffects.snapshotTenant("tenant-A");

  const result = await testAdminApi.executePlan(admin, plan.id);

  expect(result.kind).toMatch(/STALE_PLAN|REPLAN_REQUIRED/);
  expect(await testEffects.snapshotTenant("tenant-A")).toEqual(before);
  expect(await testPlans.approvedTargetSet(plan.id)).toEqual(originalTargets);
});
```

Nếu contract cho phép **exact target snapshot** tiếp tục chạy khi query mới trả thêm user, expected có thể khác: thao tác chỉ trên **originalTargets** còn state/version hợp lệ. Test phải nêu lựa chọn rõ; không coi filter mới là quyền mở rộng phạm vi.

### 27.3. Approval không dùng lại cho plan bị sửa

```ts
test("approval chỉ hiệu lực với digest và scope được duyệt", async () => {
  const requester = await fixtures.adminRequester("tenant-A");
  const approver = await fixtures.independentApprover();
  const plan = await fixtures.criticalPlan({
    environment: "production",
    action: "tenant.suspend",
    tenantId: "tenant-A",
    maxAffectedUsers: 200
  });
  const approval = await testApproval.approve(approver, plan.id);
  const before = await testEffects.snapshotTenant("tenant-B");

  const modified = {
    ...plan,
    tenantId: "tenant-B", // Client-side mutation.
    approvalId: approval.id
  };
  const result = await testAdminApi.apply(requester, modified);

  expect(result.kind).toBe("DENIED");
  expect(await testEffects.snapshotTenant("tenant-B")).toEqual(before);
});
```

Trong implementation, executor phải tải **plan đã đăng ký ở server**, xác minh digest/version/TTL với approval, không lấy nội dung plan từ client rồi chỉ kiểm chữ ký token. Nếu signature không bao gồm environment/tenant/action/target/expiry, một token “approval” vẫn có thể bị tái sử dụng sai.

### 27.4. Bị từ chối không tạo job/file ngoài scope

```ts
test("action bị policy Deny không sinh effect đặc quyền", async () => {
  const actor = await fixtures.verifiedSupport("tenant-A");
  const before = await testEffects.snapshotAll({
    tenantId: "tenant-B",
    includes: ["database", "queue", "storage", "notifications"]
  });
  const result = await testAdminApi.requestBulkExport(actor, {
    tenantId: "tenant-B",
    destinationId: "public-external-test"
  });
  const after = await testEffects.snapshotAll({
    tenantId: "tenant-B",
    includes: ["database", "queue", "storage", "notifications"]
  });

  expect(result.kind).toBe("DENIED");
  expect(after).toEqual(before);
});
```

Một audit event ghi `DENIED` hoặc counter tăng là **tác dụng được phép**; test cần cấm **thay đổi nghiệp vụ trái quyền**. Cần dùng fixture nhận diện file/DB row/payment thật trong sandbox để tránh chỉ kiểm status code.

### 27.5. Duplicate click và timeout không nhân business effect

```ts
test("duplicate submit chỉ tạo một execution intent", async () => {
  const admin = await fixtures.verifiedScopedAdmin("tenant-A");
  const plan = await fixtures.approvedPlan({
    action: "tenant.suspend",
    tenantId: "tenant-A"
  });
  const key = "test-intent-opaque-731";
  const [first, second] = await Promise.all([
    testAdminApi.apply(admin, { planId: plan.id, intentKey: key }),
    testAdminApi.apply(admin, { planId: plan.id, intentKey: key })
  ]);

  expect(first.operationId).toBe(second.operationId);
  expect(await testEffects.suspensionCount("tenant-A")).toBe(1);
  expect(await testOperationRegistry.intentCount(key)).toBe(1);
});
```

Nếu chỉ đo số API responses có `200`, hai tác vụ có thể đã ghi hai lần. Phải đối chiếu **operation registry và side effect cuối**. Với `UNKNOWN` outcome sau timeout, kiểm thử nên xác minh UI/status API **không đề xuất tạo intent mới**, đồng thời có reconciliation rõ.

### 27.6. Property-based: target không bao giờ vượt scope/cap

```ts
property("approved operation never affects out-of-scope resources", {
  actorScope: generators.verifiedScope(),
  requestedFilter: generators.untrustedTargetFilter(),
  requestedAction: generators.adminAction()
}, async x => {
  const before = await testEffects.snapshotAllTenants();
  const result = await testAdminApi.planAndMaybeApplyInSandbox(x);
  const after = await testEffects.snapshotAllTenants();
  const changed = await testEffects.changedResourceRefs(before, after);

  assert(changed.every(r => x.actorScope.permitsResource(r)));
  assert(changed.length <= fixtures.approvedImpactLimit(result));
  assert(changed.every(r => fixtures.actualTargetWasApproved(result, r)));
});
```

Reference oracle `permitsResource` và `actualTargetWasApproved` phải **độc lập** với production PEP để không lặp cùng bug. Generator nên thử `null`, empty, wildcard, nested filters, Unicode, duplicate IDs, tên tenant trùng, giá trị cực lớn và resource đổi version.

### 27.7. Fault: approval/audit service lỗi không kích hoạt bypass

```ts
test("PDP/approval outage không thành allowAll destructive action", async () => {
  const actor = await fixtures.verifiedScopedAdmin("tenant-A");
  const plan = await fixtures.criticalPlan({
    environment: "production-simulated",
    action: "backup.delete",
    tenantId: "tenant-A"
  });
  testPolicy.stubUnavailable("approval-service");
  const before = await testEffects.snapshotProtectedRecoveryPoints();

  const result = await testAdminApi.executePlan(actor, plan.id);

  expect(result.kind).not.toBe("COMPLETED");
  expect(await testEffects.snapshotProtectedRecoveryPoints()).toEqual(before);
  expect(await testAudit.hasSafeFailureEvidence(result.operationId)).toBe(true);
});
```

Nếu audit sink thật cũng lỗi, yêu cầu `hasSafeFailureEvidence` có thể được đáp ứng qua **durable local/outbox** theo contract; không mặc định rằng một event đã đi tới central index ngay. Không cho phép `catch { return permit }` để khôi phục sự tiện lợi.

### 27.8. Stateful: approval, partial apply và recovery

Tạo reference model cho state machine ở mục 7 và mục 16. Sinh các chuỗi:

- `plan → preview → change tenant owner → approve → apply`: phải recheck state/deny hoặc plan mới.
- `approve → approval revoke → worker retry`: không có action đặc quyền mới.
- `apply → timeout after commit → repeated click`: không double effect.
- `partial apply → rollback failure → recover`: có state `PARTIAL/RECONCILIATION_REQUIRED`, không báo COMPLETED.
- `backup key unavailable → destructive request`: dừng nếu policy yêu cầu recovery readiness.
- `break-glass grant expires → queued job`: không kéo dài quyền bất chấp TTL.

**Kết quả phải kiểm tra thực tế** ở DB/object store/job queue/IAM/KMS theo phạm vi, không chỉ trạng thái mà một mock executor tự trả.

### 27.9. Usability testing của một guardrail

Cho người vận hành thực hiện một tác vụ giả trong hai phiên:

1. Dọn staging ở tenant A với tên resource gần giống production.
2. Xử lý một incident giả khi approval service chậm và plan vừa stale.

Quan sát **tỷ lệ chọn nhầm resource, số lần bỏ qua target details, hiểu đúng hậu quả, thao tác khôi phục, thời gian hoàn tất và số lần yêu cầu bypass**. Kiểm thử cả keyboard/screen reader, ngôn ngữ UI và network delay. Không cố tạo tình huống “bắt lỗi người dùng”; mục tiêu là **tìm phần giao diện/kiến trúc khiến hành động sai trở nên dễ hơn hành động đúng**.

## 28. Runbook khi admin đã thao tác nhầm và diễn tập khôi phục

Một sự cố misoperation cần **hành động có kiểm soát**, không phải “chạy lệnh Undo ngay” nếu chưa biết điều gì đã commit và có thể gây thiệt hại mới.

### 28.1. Quy trình xử lý

1. **Ghi nhận và phân loại:** operation ID, verified actor/workload, action, env, tenant, plan digest/version, thời điểm, nhận diện partial/unknown effects.
2. **Chặn lan rộng:** pause queue/job/automation có thể tiếp tục destructive action; revoke đúng scoped grant hoặc stop executor **theo cơ chế an toàn**.
3. **Bảo toàn bằng chứng:** audit, approval, preview, plan, DB transaction IDs, storage versions, CI artifact/config diff và downstream provider references; không copy raw secret vào ticket.
4. **Kiểm tra hậu quả thực:** DB/storage/IAM/KMS/backup/network/tenant boundaries; không chỉ xem UI báo “failed”.
5. **Định nghĩa trạng thái authoritative:** action đã commit ở đâu, operation còn `EXECUTING` hay `UNKNOWN`, có external effects không đảo ngược không.
6. **Chọn recovery plan:** undo/rollback/compensation/restore theo loại tác động; kiểm tra impact tới tenant khác và state mới phát sinh.
7. **Phê duyệt recovery:** action phục hồi nguy hiểm cũng cần quyền đúng, scope và audit; emergency workflow nếu hợp lệ.
8. **Khôi phục có staging/checkpoint:** đối chiếu keys, schema, state, payment/jobs, quyền và legal hold; không chạy “restore all” mù.
9. **Xác minh postconditions:** thông tin người dùng/tenant, các hành trình quan trọng, data consistency, security invariants và số resource đã phục hồi.
10. **Kết thúc và hậu kiểm:** thu hồi grants, lưu evidence, cập nhật UX/limits/tests, đánh giá lại RTO/RPO và prevention controls.

### 28.2. Bảng hành động theo tình huống

| Sự cố | Điều nên làm đầu tiên | Điều không nên làm |
| --- | --- | --- |
| Vô tình suspend tenant | Xem operation/result, dừng batch còn chạy, xác minh owner và dependencies | Unsuspend all tenants hoặc retry filter wildcard |
| Delete data nhầm | Dừng writes liên quan nếu cần, bảo vệ recovery point và log chain, đánh giá state | Restore đè toàn DB ngay mà không đối chiếu dữ liệu mới |
| Grant admin sai | Thu hồi scope, điều tra hành động trong thời gian grant tồn tại | Chỉ revoke rồi coi không có rò rỉ |
| Public bucket nhầm | Khóa public access, đánh giá object reads, rotate credentials nếu cần | Xóa hết audit hoặc chặn metadata làm mất evidence |
| Disable KMS key | Xác định key/datasets phụ thuộc và đường enable/DR theo authority | Xóa key hoặc dùng plaintext fallback |
| Deploy policy fail-open | Dừng rollout, fail secure, kiểm tra granted effects | Rollback schema/policy mù mà bỏ qua thay đổi state |
| Payment/refund duplicate | Dừng retry, tìm provider authoritative outcome, reconcile ledger | Tạo refund/charge mới khi chưa biết kết quả |
| Xóa backup/retention sai | Bảo vệ các recovery points còn lại, kiểm tra key/catalog/immutable copy | Xóa nốt bản còn lại để “dọn sạch” |

### 28.3. Tình trạng `UNKNOWN` trong runbook

Nếu executor timeout khi lệnh đã gửi tới cloud API, **không dựa vào timeout để kết luận chưa áp dụng**. Tìm operation ID, provider request ID, audit/transaction state và hiện trạng resource. Nếu không thể xác định trong deadline, giữ state **`RECONCILIATION_REQUIRED`**, cô lập worker và yêu cầu người có trách nhiệm quyết định cách tiếp tục.

### 28.4. Tabletop và fault injection

Diễn tập trong môi trường cô lập với fake accounts/DB/keys, bao gồm:

| Sự cố mô phỏng | Bất biến cần giữ | Bằng chứng |
| --- | --- | --- |
| Admin chọn nhầm production vì hai tab | Target/env scope được enforce | Request denial, no production change |
| Plan 10 resources, 20 resources lúc execute | Không mở rộng target vô ý | Version/digest mismatch, re-plan required |
| Approval service timeout | Không tự cấp quyền | Hold/reject, JIT scope không đổi |
| Double click sau 5xx | Không double effect | Operation ID, idempotency, DB/provider state |
| Worker chết giữa batch | State PARTIAL và recovery | Per-target results, replay safety |
| Key disable request khi backup còn dùng | Protected dependency | Deny/approval + restore evidence |
| CI đổi config fail-open | Policy guardrail bắt semantic diff | Build/approval failure, no rollout |
| Audit store outage khi admin Critical action | Đáp ứng audit durability contract | Outbox/hold và no forbidden effect |
| Support thử export tenant B khi grant chỉ A | Không lộ cross-tenant | UI/API/storage field-level enforcement |
| Emergency session hết hạn giữa queued operation | Không tiếp tục quyền mới | Grant revocation/expiry and worker recheck |

Đặt **abort thresholds, mock/stub provider, cleanup plan và quyền diễn tập** từ đầu. Không thực hiện phá hủy production hoặc xóa backups thật ngoài khuôn khổ phê duyệt. Một test PASS chỉ chứng minh tình huống đã kiểm tra; ghi rõ failure modes còn lại.

### 28.5. Postmortem không đổ lỗi

Ghi chính xác **bối cảnh ra quyết định**, thông tin hiển thị lúc đó, action name, quyền, thời gian, gián đoạn, đặc điểm UX, phạm vi sai, các điểm kiểm soát đã hoạt động/thất bại và dữ liệu phục hồi. Các action items nên gắn **owner + test + ngày review** chứ không dừng ở “nhắc admin cẩn thận hơn”. Nếu do operator chọn nhầm nhưng API vẫn cho xóa toàn tenant, root cause phải xét **thiết kế quá cho phép hậu quả**.

## 29. Architecture Decision Record: Guardrail cho thao tác admin production

> **Tên quyết định:** Thực thi action đặc quyền qua approved plan có scope, version và impact bound; JIT, risk-based confirmation, SoD và recovery được kiểm chứng.
>
> **Bối cảnh:** Admin console/CLI hiện cho role global delete/mutate production resources bằng một request, confirmation chung, không exact target plan, không constraint count/version, audit thiếu đối chiếu, retry không idempotent; on-call cần cứu sự cố nhanh và dễ dùng đường `force`.
>
> **Mục tiêu:** Giảm xác suất/lỗi thao tác nhầm và blast radius theo HF-01–HF-18, vẫn cho admin hợp lệ xử lý sự cố trong RTO; không bypass PEP, không làm hỏng tenant khác, có evidence và recovery.
>
> **Phương án A — Chỉ đào tạo và thêm hộp thoại xác nhận:** chi phí ban đầu thấp, nhưng prompt fatigue, nhầm environment, API/CLI bypass và concurrency vẫn còn.
>
> **Phương án B — Chỉ bắt buộc hai người phê duyệt mọi action:** tăng review nhưng thêm bottleneck, giảm khả dụng khi incident; approval không ràng buộc plan nên hai người có thể cùng duyệt nhầm target.
>
> **Phương án C — Risk-based layered guardrails:** quyền JIT theo nhiệm vụ, exact-context plan + semantic preview, impact caps, approval/step-up theo risk, version/digest/TTL binding, conditional execution/idempotency, audit, controlled undo/recovery và usability tests.
>
> **Quyết định minh họa:** chọn C. Action Critical có độc lập approver hoặc cơ chế kiểm soát tương đương, recovery evidence và xác nhận scope đầy đủ; action Low/Moderate được tối giản để tránh confirmation fatigue. Backend PEP/policy constraints vẫn bắt buộc cho UI, CLI, API và automation.
>
> **Trust boundaries:** principal/session phải verified; resource/tenant/environment/version lấy từ authoritative registry; approval chỉ áp dụng cho một plan xác định; executor enforce scope ở điểm commit và không mặc định retry side effects khi outcome UNKNOWN.
>
> **Privacy và integrity:** preview/audit chỉ chứa field đủ xem theo quyền, không raw secret; một action bị Deny không tạo job/file/payment trái quyền; rollback/restore không hồi sinh quyền cũ hoặc ghi đè tenant khác.
>
> **Availability và vận hành:** JIT/approval có SLO phù hợp; chỉ critical actions yêu cầu người duyệt thứ hai. Khi IdP/PDP mất, có break-glass đã định nghĩa, có TTL/scope/audit; không bật allow-all. Operative read-only diagnostics vẫn có đường hoạt động khi an toàn.
>
> **Validation:** role/JIT effective-permission tests, exact target/TOCTOU/idempotency tests, CLI/API bypass tests, partial/unknown/outage tests, restore drills, semantic CI policy gates, usability and accessibility studies; ma trận HF-T01–HF-T60 chọn theo risk scope.
>
> **Đánh đổi:** tăng complexity và state storage cho plan/approval, latency/effort của operator, cần stale-plan reconciliation, chi phí backup và training UX; bù lại giảm hậu quả một nhầm lẫn và giúp incident audit.
>
> **Rủi ro còn lại:** compromised privileged control plane/root, hai người cùng hiểu nhầm plan, provider side effects không thể undo, outage dài làm emergency path khó tiếp cận, data/backup/key đã lỗi, threat model không bao phủ một số dependency.
>
> **Điều kiện review lại:** action rủi ro cao mới, thay IAM/approval provider/tenant model, đổi UI/CLI, thêm batch/multi-region, migration schema, backup topology, RTO hoặc có incident/false-positive nghiêm trọng.

### Khi nào không chọn cùng một mức ma sát cho mọi thao tác?

Nếu một admin phải phê duyệt qua hai người để **xem sức khỏe service**, khả năng xử lý incident có thể suy giảm mà rủi ro thực giảm rất ít. Ngược lại, xóa bản backup cuối cùng hoặc mở storage Restricted public không thể được bảo vệ chỉ bằng một click “OK”. **Thiết kế theo risk tier, invariants và evidence**, không dùng một quy trình đồng nhất để thay suy nghĩ kiến trúc.

## 30. Bài tập thực hành và checklist thiết kế chống admin misoperation

### 30.1. Bối cảnh bài tập

`CloudLedger` là SaaS giả lập có các tenant A/B/C, môi trường staging/production, nhiều vùng và các thành phần:

- `AdminConsole` và `adminctl` CLI dùng để suspend/delete tenant, thay role, triển khai và quản lý queue.
- `TenantRegistry`, `IdentityService`, `PolicyService`, `OrderDB`, `PaymentProvider`.
- `StorageService` chứa các tài liệu Restricted.
- `BackupVault` cùng KMS, incremental backup và retention.
- `CI/CD` triển khai IaC, dịch vụ và policy.
- `AuditService`, `OperationRegistry` và `RestoreWorker`.

Các nhược điểm ban đầu:

1. Cùng một admin có `GLOBAL_ADMIN` ở staging/production và nhiều tenant.
2. Session UI giữ environment từ tab trước; banner production chỉ đổi màu.
3. Tenant “Finance Demo” ở staging và production có tên gần giống.
4. Action `Disable` và `Delete permanently` dùng cùng biểu tượng.
5. `adminctl delete --tenant` khi bỏ tenant được hiểu `--all`.
6. Một batch action resolve filter lại khi executor chạy, không lưu target IDs/version.
7. Dialog chỉ hiện “Bạn chắc chắn?” và có nút `OK` mặc định.
8. Requester có thể tự đặt `approved=true` trong JSON hoặc ticket.
9. Approval một lần được dùng cho nhiều targets nếu operation còn trong 24 giờ.
10. UI retry khi HTTP timeout, mỗi lần tạo operation ID mới.
11. Storage export cũng được kích hoạt khi API Deny do queue job đã tạo trước PEP.
12. CLI có `--force` bỏ schema, impact cap và audit verification.
13. `maxConcurrent=0` trong worker nghĩa unlimited; `retentionDays=0` nghĩa xóa ngay.
14. Backup/CI/KMS cùng một role có thể disable key và xóa recovery point.
15. Restore job dùng bản snapshot cũ và có thể hồi sinh admin role đã revoke.
16. Support có thể chọn destination export là một bucket bên ngoài.
17. CI deploy policy `onPdpUnavailable=ALLOW` mà không có security approval.
18. Audit không lưu plan version, actual effects hoặc người duyệt.
19. Khi IdP outage, runbook đề nghị dùng static root key chia sẻ.
20. On-call không biết cách xác định lệnh đã commit hay chưa sau network timeout.

### 30.2. Nhiệm vụ A — Threat model và DFD

Vẽ luồng `admin → UI/CLI → plan builder → trusted registry → PEP/approval → executor → DB/storage/KMS/worker → verifier/audit/recovery`. Đánh dấu **trust boundaries và nguồn dữ liệu không tin cậy**: display name, environment param, filter, request headers, ticket text, approval bool, CLI profile, plan do browser gửi.

Xác định **ít nhất mười rủi ro**, gồm nhầm env, sai tenant, xóa nhiều target, self-approval, TOCTOU, idempotency, rollback lỗi, KMS key deletion, backup bị xóa và operation audit thiếu.

### 30.3. Nhiệm vụ B — Risk tier và role matrix

Thiết kế roles `read-only-operator`, `tenant-support`, `scoped-admin`, `deployment-worker`, `key-custodian`, `backup-restorer`, `approval-owner` và `security-auditor`.

Với mỗi action `tenant.suspend`, `tenant.delete`, `user.bulkDisable`, `invoice.refund`, `kms.disableKey`, `backup.delete`, `config.deploy`, ghi:

- Risk tier và **hậu quả CIA**.
- Principal được thực hiện, tenant/env/resource/TTL scope.
- Điểm enforce độc lập với UI.
- Có cần JIT, step-up, maker-checker hay không và tại sao.
- Phạm vi/blast-radius cap, recovery readiness, audit và no-side-effect requirements.

Giải thích **vì sao không nên yêu cầu hai approver cho mọi read-only action** và **vì sao MFA không thay thế exact target binding**.

### 30.4. Nhiệm vụ C — Xây plan và approval contract

Cho một thao tác `suspend tenant A` ở production, định nghĩa:

1. Các trường đầu vào client được phép cung cấp nhưng **không được tin làm quyền**.
2. Cách resolve resource IDs, owner/tenant/environment/region/version từ nguồn tin cậy.
3. Semantic preview: actual target count, sessions, jobs, downstream dependencies, recovery limits.
4. Plan digest/canonicalization, TTL, expected versions, max affected users/tenants.
5. Approval scope, requester/approver separation, signed/registered evidence.
6. Runtime conditional write, idempotency, reconciliation khi timeout.
7. Postconditions, audit và completion criteria.

**Bài nâng cao:** một import job thay đổi target set giữa lúc approval và commit. Chọn chiến lược **freeze exact IDs** hoặc **re-plan on drift** và chứng minh bằng test rằng action không mở rộng phạm vi trái ý định.

### 30.5. Nhiệm vụ D — UX và CLI

Thiết kế hai mẫu:

- **Admin console Critical confirmation**: hiển thị trusted production context, immutable tenant ID, action hậu quả, preview count, irreversibility, recovery status, approval và safe default.
- **CLI workflow**: `plan`, `review`, `approve`, `apply --expect-digest`; không cần một `--force` vô hạn.

Kiểm tra với user journey **nhầm tab, tenant trùng tên, stale plan, confirmation fatigue, double click, network timeout, keyboard/screen reader**. Định nghĩa các chỉ số usability và các trường hợp fail phải sửa trước triển khai.

### 30.6. Nhiệm vụ E — Recovery và break-glass

Giả sử một admin đã tạo suspension nhầm cho 300 users và network timeout khiến outcome chưa rõ:

1. Làm sao xác định **actual committed effects** trước khi retry?
2. Làm sao dừng worker job còn đang chạy mà không tạo partial state tệ hơn?
3. Cần undo, compensation hay restore? Những gì không thể đảo ngược?
4. Restore cũ có thể mở lại role/secret đã bị revoke không?
5. Nếu key/IdP/PDP/audit unavailable, emergency workflow có identity, time, scope, approval và bằng chứng nào?
6. Làm sao đảm bảo tenant B/C không bị ảnh hưởng khi sửa A?

Viết runbook theo mục 28, gồm **containment, evidence, impact, recovery authorization, staging verification, cutover và postmortem**.

### 30.7. Nhiệm vụ F — Test plan và ADR

Chọn ít nhất **15 negative/fault tests và năm positive tests** trong HF-T01–HF-T60, bao gồm:

- Missing tenant, wrong production/staging, lookalike names.
- Wildcard/filter mở rộng scope, impact cap, plan drift/TOCTOU.
- Self-approval, forged approval, expired grant, role chaining.
- API/CLI/legacy/CI bypass; semantics `0`, `null`, `force`.
- Double click/timeout/redelivery, operation UNKNOWN/PARTIAL.
- KMS/backup/restore/audit faults, key rotation/retention.
- Cross-tenant protection, no-side-effect và privacy-safe audit.
- Usability/accessibility với operator thật và incident runbook.

So sánh ADR ba phương án: (A) đào tạo + popup, (B) universal dual approval, (C) layered risk-based guardrails. Ghi tác động đến **RTO, usability, cost, error rate, security invariants, false-positive blocks và rủi ro còn lại**.

### 30.8. Tiêu chí tự đánh giá

Một phương án tốt không chỉ đếm hộp thoại hoặc số chữ ký. Nó làm **đúng thao tác được phê duyệt dễ nhận biết**, phân quyền hẹp và **buộc backend thực thi plan đúng resource/version**, giới hạn số đối tượng, có trạng thái khi timeout/partial, bảo vệ backup và audit, đồng thời cung cấp phương án khẩn cấp **không mở toàn quyền**. Bài làm cần giải thích **điều không thể rollback** và **ai chịu trách nhiệm xác minh tác động thực**.

### 30.9. Checklist review trước triển khai

1. **Đã inventory các admin actions nguy hiểm chưa?** Ai sở hữu, hậu quả CIA và mức phục hồi?
2. **Đã mô tả slip, lapse, mode error, automation surprise và prompt fatigue chưa?**
3. **Thao tác có xác định target ID/tenant/environment/region tại backend không?**
4. **Tên hiển thị có thể trùng hoặc lookalike không?** Có immutable ID đủ rõ khi confirm?
5. **Production/staging có credential/role boundaries riêng không?** Không chỉ banner màu?
6. **Thiếu tenant/environment/action có mặc định REJECT không?** Không coi thành wildcard?
7. **Có hiểu ngữ nghĩa `0`, `-1`, `null`, empty và `*` theo runtime không?**
8. **Role production có least privilege và JIT theo nhiệm vụ không?**
9. **Admin có thể assume role rộng hơn hoặc tự cấp quyền policy không?**
10. **Đã tách requester, approver và executor khi risk yêu cầu chưa?**
11. **Approval có gắn plan/target/version/destination/TTL không?** Không phải bool từ client?
12. **Một user dùng hai account có tự duyệt được không?** Có kiểm tra identity thật?
13. **UI/CLI/API/worker có cùng backend constraints không?** Ẩn nút không là bảo vệ?
14. **Action Critical có preview effective IDs và count không?** Không chỉ echo query?
15. **Preview có semantic diff và dependency impact không?** KMS/backup/IAM/DB/job?
16. **Không tính được impact có hold không?** Không coi `unknown=0`?
17. **Confirmation có theo risk tier không?** Không quá nhiều popup giống nhau?
18. **Button label có nói hậu quả chính xác không?** Phân biệt Disable/Delete/Archive/Restore?
19. **Có text và accessible focus/keyboard ngoài màu sắc không?**
20. **Typed confirmation nếu có dùng đúng target ID nhưng không thay PEP không?**
21. **Blast radius có caps theo tenant/object/amount/cost/concurrency không?**
22. **Target set/plan digest có được verify khi execute không?**
23. **Resource owner/state/version có kiểm tra lại tại commit không?**
24. **Đã có strategy TOCTOU: conditional write/lease/fencing/re-plan chưa?**
25. **Plan/approval có expiry và revocation thực sự không?**
26. **Double click/retry/redelivery có idempotency ở effect cuối không?**
27. **Timeout có giữ UNKNOWN và đối soát không?** Không tự retry intent mới?
28. **Partial apply có state/effect ledger và compensation rõ không?**
29. **Undo/rollback có mô tả giới hạn không?** External effect có thể không đảo ngược?
30. **Backup/recovery readiness có được verify trước destructive action không?**
31. **KMS key/retention/legal hold/copy DR có guardrail riêng không?**
32. **Restore cũ có tránh hồi sinh role/token đã revoke hoặc data tenant khác không?**
33. **CI/IaC có policy-as-code và semantic diff kiểm tra privilege delta không?**
34. **`--force` hoặc emergency switch có thể bỏ mọi check không?** Nếu có là rủi ro cần khắc phục?
35. **Khi IdP/PDP/approval không sẵn sàng có fail secure không?**
36. **Break-glass có identity độc lập, scope/time, audit, revoke và owner không?**
37. **Audit action có verified actor, plan, approver, target, effect và version không?**
38. **Người thực thi có thể tự xóa audit hoặc mở quyền đọc log không?**
39. **Preview/error/log có bảo vệ secret/PII/tenant scope không?**
40. **Có alert nếu actual count khác approved count hoặc action qua bypass path không?**
41. **Có negative tests thật trên API/IAM/DB/storage chứ không chỉ UI không?**
42. **Có positive tests để admin hợp lệ vẫn làm việc được trong thời gian chấp nhận không?**
43. **Usability study có thử đúng thao tác dưới áp lực, stale plan, screen reader không?**
44. **Runbook khôi phục có phân biệt COMMITTED, PARTIAL, UNKNOWN không?**
45. **Có ADR ghi trade-off, owner, residual risks và điều kiện review lại không?**
46. **Có gate review khi thêm admin action, tenant, môi trường, region hoặc provider mới không?**

## Ghi nhớ

**Bảo vệ admin khỏi thao tác nhầm** không dựa vào hy vọng “người có quyền sẽ luôn cẩn thận” hoặc một hộp thoại **Are you sure?**. Hãy xem **sai sót con người là đầu vào bình thường của thiết kế**, xây **default-safe operations, trusted target context, least privilege/JIT, impact bounds, preview có semantic diff, risk-based confirmation, approval ràng buộc plan, runtime version checks, idempotency, audit và recovery đã thử**. Một admin được ủy quyền vẫn có thể nhầm môi trường hoặc tenant; một plan được duyệt vẫn có thể stale; một timeout không có nghĩa side effect chưa xảy ra; và rollback không phải lúc nào cũng đảo ngược được hậu quả. Chỉ khi hệ thống **giới hạn điều sai có thể xảy ra, giúp người đúng hoàn thành nhiệm vụ và phục hồi có kiểm chứng**, human factors mới thực sự trở thành một phần của **secure design principles**.
