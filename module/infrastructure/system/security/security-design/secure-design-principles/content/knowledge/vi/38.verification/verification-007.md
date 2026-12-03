# Kiểm tra auditability

**Auditability** là khả năng của một hệ thống tạo, bảo vệ, liên kết, tra cứu và giải thích được **bằng chứng đáng tin về các hành động hoặc quyết định có ý nghĩa bảo mật**. Một hệ thống có auditability tốt phải giúp người có thẩm quyền trả lời: **ai đã làm gì, với tài nguyên nào, trên phạm vi nào, khi nào, vì sao được cho phép hoặc từ chối, tác động thật là gì, và bằng chứng có còn đầy đủ, nguyên vẹn khi cần điều tra không?**

**Kiểm tra auditability** không đơn giản là xác nhận có một dòng log sau khi nhấn nút. Đó là hoạt động **verification**: đối chiếu yêu cầu về khả năng kiểm toán với hành vi thực sự của API, database, queue, worker, hệ thống lưu bằng chứng, quyền truy vấn và quá trình khôi phục. Cần thử cả luồng thành công, từ chối, lỗi, retry, cạnh tranh đồng thời, mất kết nối và thao tác quản trị.

Trong chương **Verification** của module **Secure Design Principles**, bài này áp dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, cùng việc xác định **ranh giới tin cậy**, giảm bề mặt tấn công và đánh giá kiến trúc trước triển khai. Mục tiêu cuối cùng là bảo đảm việc thay đổi một thành phần không tạo ra những hành động nhạy cảm **không thể kiểm tra, đối chiếu hoặc quy trách nhiệm ở mức phù hợp**.

> **Nguyên tắc:** một hành động đã xảy ra không được coi là “có thể audit” chỉ vì service tự báo rằng mình đã ghi log. Phải có **nguồn bằng chứng, hợp đồng sự kiện, bảo đảm ghi nhận, bảo vệ toàn vẹn và quy trình kiểm chứng độc lập** tương xứng với rủi ro.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **auditability**, audit trail, log chẩn đoán, distributed tracing, monitoring, business event và forensic readiness.
2. Chuyển các yêu cầu nghiệp vụ/bảo mật thành **audit assertions** có thể kiểm tra, bao gồm coverage, attribution, causality, completeness, integrity, retention và khả năng truy xuất.
3. Kiểm tra **actor, workload, delegation, tenant, action, resource, decision, outcome** và mối quan hệ giữa attempt, commit, completion, denial.
4. Xây dựng kiểm thử cho audit ở API, database, async worker, IAM, control plane, dữ liệu nhạy cảm và hệ thống đa tenant.
5. Đánh giá **transactional outbox, retry, deduplication, reconciliation, event ordering, clock skew, fail-safe behavior** khi pipeline audit không khả dụng.
6. Xác minh bảo vệ bằng chứng trước chỉnh sửa/xóa, tấn công nội bộ, lộ dữ liệu và truy vấn chéo tenant; hiểu giới hạn của hash, chữ ký và lưu trữ bất biến.
7. Thiết kế một **ma trận kiểm chứng**, phép đo độ đầy đủ dựa trên nguồn độc lập, tiêu chí Go/No-Go và runbook xử lý audit gap.

## 1. Vì sao có log chưa đủ để có auditability?

Giả sử hệ thống quản lý quyền có đoạn mã:

```typescript
// Minh họa thiết kế không đủ bằng chứng.
await changeRole(userId, "admin");
logger.info("Role changed successfully");
```

Dòng log trên chưa cho biết:

- Ai là **người khởi xướng**? Admin nào, hay worker được một admin ủy nhiệm?
- Quyền thay đổi áp dụng cho **tenant, project và user** nào?
- Có kiểm tra **policy, MFA/step-up, approval và trạng thái resource** trước khi cấp quyền không?
- Dòng log được ghi **trước hay sau khi DB commit**? Nếu tiến trình crash ở giữa thì sao?
- Có kẻ tấn công nào có thể tự ghi dòng log tương tự mà không cấp quyền thật không?
- Log có được bảo vệ khỏi sửa/xóa, có thể truy vấn khi sự cố xảy ra và được giữ đủ lâu không?
- Có khả năng xác định một thay đổi quyền **đã xảy ra nhưng không có log** hay không?

Do đó, kiểm tra auditability phải xét **chuỗi bằng chứng từ hành động thực tế tới nơi lưu và truy vấn**, không chỉ xét API logger.

### 1.1. Phân biệt các dạng dữ liệu

| Khái niệm | Mục đích | Hạn chế khi dùng để thay audit |
|---|---|---|
| **Application log** | Chẩn đoán lỗi và hoạt động của service | Có thể sampling, drop, thiếu actor/resource hoặc ghi trước commit |
| **Distributed trace** | Theo đường thực thi, độ trễ và quan hệ các span | Có thể sampling; span thành công không chứng minh nghiệp vụ đã commit |
| **Metrics** | Đếm và đo xu hướng theo nhóm | Không giải thích được từng hành động hay từng resource |
| **Domain event** | Thông báo một chuyển đổi nghiệp vụ | Có thể thiếu nguồn quyết định quyền hoặc cơ chế giữ bằng chứng |
| **Audit event** | Ghi lại hành động/decision/outcome theo hợp đồng kiểm toán | Chỉ hữu ích nếu nguồn, tính đầy đủ, integrity, quyền và retention được kiểm chứng |
| **Audit trail** | Chuỗi bằng chứng đủ liên kết để điều tra | Không tự đáng tin nếu các event có thể bị chèn/sửa hoặc không có quan hệ nhân quả |
| **Forensic readiness** | Chuẩn bị để thu, giữ, truy xuất và phân tích chứng cứ | Cần cả quy trình, con người, công cụ và tính hợp pháp, không chỉ schema |

**Không có một định dạng log duy nhất bảo đảm auditability.** Yêu cầu thay đổi theo tài sản, mức rủi ro, nghiệp vụ và nghĩa vụ cần tuân thủ; bài này đưa ra cách **thiết kế phép kiểm chứng**, không tuyên bố một ngưỡng lưu giữ hay bộ trường bắt buộc áp dụng cho mọi tổ chức.

## 2. Định nghĩa auditability thành các đặc tính kiểm chứng được

Một bộ tiêu chí thực hành có thể chia như sau:

| Thuộc tính | Câu hỏi verification | Bằng chứng điển hình |
|---|---|---|
| **Coverage** | Mọi hành động có nghĩa vụ audit đều có event phù hợp? | Event catalog đối chiếu endpoint, job và state transition |
| **Completeness** | Event có bị mất khi timeout, crash, quá tải, retry? | Commit/outbox reconciliation, gap metrics |
| **Accuracy** | Event ghi đúng actor/action/resource, quyết định và outcome thực? | Nguồn identity/policy/DB, end-to-end assertions |
| **Attribution** | Có xác định được principal, workload và delegation đã được kiểm chứng? | Authenticated identity, workload credential, grant reference |
| **Causality** | Có nối được attempt → decision → commit → async completion? | Correlation/causation IDs, resource version, command/job ID |
| **Integrity** | Có phát hiện hoặc ngăn sửa, xóa, chèn bằng chứng trái phép? | Access controls, append-only constraints, integrity verification |
| **Availability** | Người được phép có truy vấn được bằng chứng khi điều tra? | Read-path tests, backup/restore, query SLO |
| **Confidentiality** | Audit có tránh lộ token, PII và dữ liệu cross-tenant? | Schema allowlist, RBAC, masking, negative tests |
| **Retention & disposal** | Bằng chứng được giữ và hủy theo chính sách? | TTL, legal hold, archive/restore/delete tests |
| **Detectability** | Khi bằng chứng thiếu/sai, có cảnh báo và người xử lý? | Audit gap alerts, reconciliation, runbook |

Các thuộc tính phải được cân bằng theo rủi ro. Ví dụ, lưu nguyên toàn bộ payload để “đủ thông tin” có thể **làm giảm confidentiality**, trong khi xóa toàn bộ ID có thể làm mất khả năng nối hành động. Mục tiêu là **đủ để chứng minh, không thu thập quá mức**.

### 2.1. Mẫu phát biểu yêu cầu

Không nên:

> “Hệ thống phải có audit log.”

Nên:

> “Mỗi thay đổi quyền thành công trên tài nguyên nhạy cảm phải để lại bằng chứng bền vững liên kết với actor đã xác thực, scope, phiên bản quyền trước/sau và commit; khi không thể lưu bằng chứng theo policy, thao tác không được hoàn tất âm thầm.”

Phát biểu thứ hai xác định **đối tượng, trigger, outcome, trường cần thiết và hành vi lỗi**, do đó có thể viết test.

## 3. Từ threat model đến danh mục hành động phải kiểm tra

Review auditability nên bắt đầu từ **hành động có rủi ro**, không phải từ những event mà logger hiện đang phát. Dùng threat model, danh mục tài sản, quyền cao, luồng dữ liệu, các trust boundary và quy định nội bộ để xây dựng **audit coverage matrix**.

| Nhóm | Hành động cần xem xét | Rủi ro nếu không có bằng chứng |
|---|---|---|
| **Authentication/session** | Đăng nhập, step-up, recovery, revoke, đổi thiết bị/phương thức | Không xác định cách tài khoản bị chiếm |
| **Authorization/IAM** | Cấp/thu hồi role, policy change, impersonation, break-glass | Không biết ai mở quyền và quyền có còn hiệu lực |
| **Sensitive data** | Xem, bulk read, export, download, thay quyền chia sẻ | Không truy vết được truy cập hoặc phát tán dữ liệu |
| **Business integrity** | Phê duyệt, chuyển trạng thái nhạy cảm, hoàn tiền, thay tài khoản nhận tiền | Không tái dựng được gian lận hoặc tác động tài chính |
| **Control plane** | Đổi IAM/secret, cấu hình audit, mạng, deploy, feature flag rủi ro cao | Không biết cơ chế bảo vệ bị thay đổi lúc nào |
| **Audit self-protection** | Tắt audit, đổi retention, xóa/export bản ghi, sửa quyền đọc | Kẻ tấn công che dấu bằng chứng |
| **Failure/recovery** | Retry, rollback, restore, failover, reconciliation | Không biết hành động nào còn pending hoặc đã commit |

**Không nhất thiết ghi mọi lần đọc đơn giản hoặc mọi packet mạng ở mức chi tiết như nhau.** Cần xác định mức ưu tiên, mục đích điều tra và dữ liệu được phép thu; những event **bắt buộc đầy đủ** không được âm thầm sampling chỉ vì hệ thống quan sát quá tải.

### 3.1. Coverage theo tất cả entrypoint

Một hành động có thể đi qua nhiều đường:

- API v1/v2, REST/GraphQL/RPC.
- Admin console và back-office.
- Batch, scheduled job, queue consumer, workflow engine.
- Support impersonation và delegated access.
- Maintenance script, migration và đường xử lý khẩn cấp.
- Internal API hoặc lệnh trực tiếp tới resource store.

Nếu test chỉ xác minh audit từ UI, có thể bỏ sót **job nền thực hiện thay đổi quyền mà không đi qua middleware audit**. Mỗi event catalog entry cần chỉ rõ **điểm phát thực sự** và đường thay thế có cùng nghĩa vụ.

## 4. Mẫu hợp đồng audit event

Một event contract phải phân biệt **trường cần có** với **trường tự chọn** và nêu rõ nguồn đáng tin của từng field.

```json
{
  "schema_version": 2,
  "event_id": "evt-9207",
  "event_type": "iam.role_grant.committed",
  "occurred_at": "2026-12-03T04:00:00Z",
  "recorded_at": "2026-12-03T04:00:00.124Z",
  "producer": "access-control-service",
  "actor": {
    "subject_ref": "user:admin-17",
    "authentication_context": "recent-step-up"
  },
  "executor": {
    "workload_ref": "access-control-service"
  },
  "delegation_ref": null,
  "action": "iam.role_grant.create",
  "resource": {
    "type": "role-grant",
    "id": "grant-881",
    "tenant_ref": "tenant-alpha"
  },
  "authorization": {
    "decision": "PERMIT",
    "policy_version": "policy-v12"
  },
  "outcome": "COMMITTED",
  "resource_version": 9,
  "command_id": "cmd-374",
  "correlation_id": "flow-618",
  "causation_id": "cmd-374",
  "reason_code": "APPROVED_CHANGE"
}
```

Đây là **dữ liệu mẫu**; các ID, timestamp và tên policy chỉ để minh họa. Không mặc định event có tất cả trường thì đã đáng tin. Event do client gửi có thể giả `actor.subject_ref`, `tenant_ref` và `outcome`.

### 4.1. Kiểm tra nguồn của từng trường

| Trường | Nguồn nên kiểm chứng | Sai sót thường gặp |
|---|---|---|
| `event_type` | Danh mục event và producer được duyệt | Client tự chọn loại sự kiện “admin granted” |
| `actor` | Identity/session đã xác thực ở nguồn phù hợp | Header `X-User-Id` tự khai |
| `executor` | Workload identity đã xác thực | Ghi tên service theo payload không kiểm chứng |
| `tenant_ref` | Resource ownership và principal scope | Tin `tenant_id` trong request body |
| `action/resource` | Domain command và resource có thẩm quyền | Chỉ ghi URL thô, thiếu resource version |
| `decision` | Kết quả authorization thực với policy version | Ghi Permit trước khi PDP trả kết quả |
| `outcome` | DB commit hoặc external confirmation có căn cứ | Ghi COMPLETED ngay sau HTTP 202 |
| `occurred_at` | Đồng hồ nguồn được kiểm soát/ghi ngữ nghĩa sự kiện | Đồng nhất mọi timestamp như thứ tự toàn cục |
| `command_id` | Hợp đồng command/idempotency | Dùng request ID thay key nghiệp vụ |
| `correlation_id` | Ngữ cảnh tracing hoặc ID do edge tạo và chuẩn hóa | Coi ID tương quan là bằng chứng quyền |

### 4.2. Phân biệt actor, executor, subject và resource

Khi nhân viên hỗ trợ dùng quyền impersonation hợp lệ để thay thông tin khách hàng, ít nhất cần phân biệt:

```text
initiating_actor = support-agent:42
executing_workload = account-service
on_behalf_of = customer:58 (có delegation/grant đã kiểm chứng)
affected_resource = customer-profile:58
action = profile.update
outcome = COMMITTED
```

Nếu event chỉ ghi `actor=customer:58`, bằng chứng có thể **đánh lạc hướng trách nhiệm**. Nếu event chỉ ghi `actor=account-service`, không xác định được người khởi xướng. Quyền impersonation, approval, purpose và thời hạn phải được kiểm tra theo chính sách và có chứng cứ phù hợp.

## 5. Audit attempt, decision, commit và completion phải nhất quán

Trong ứng dụng phân tán, một lần nhấn nút có thể tạo nhiều sự kiện và kết quả khác nhau:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant API as Export API / PEP
    participant PDP as Authorization
    participant DB as Job DB + Audit Outbox
    participant Q as Broker
    participant W as Export Worker
    participant ST as Private Object Store
    U->>API: POST /exports
    API->>PDP: principal + action + resource
    alt Bị từ chối
        PDP-->>API: DENY
        API->>DB: Record denied attempt (theo policy)
        API-->>U: 403, không tạo job
    else Được phép
        PDP-->>API: PERMIT
        API->>DB: Commit job + accepted audit intent
        DB-->>API: JobId committed
        API-->>U: 202 ACCEPTED
        DB->>Q: Publish outbox event
        Q->>W: Deliver job
        W->>W: Verify scope + state
        W->>ST: Write private artifact
        W->>DB: Commit completed outcome + audit
    end
```

Một test có thể xác minh:

1. **Attempt** được ghi đúng theo chính sách: yêu cầu nào đã gửi, actor nào, outcome nào.
2. **Decision** là Permit/Deny/Indeterminate từ điểm quyết định tin cậy, có policy version.
3. **Commit** chỉ xuất hiện khi transaction nghiệp vụ đã commit; rollback không ghi sự kiện “đã commit” giả.
4. **Async completion** được ghi riêng khi worker và output store xác minh kết quả.
5. **Download/consumption** có sự kiện đúng nghĩa riêng nếu chính sách yêu cầu; tạo signed URL không tự chứng minh file đã được tải.

### 5.1. Các trạng thái không thể gộp

| Trạng thái | Nghĩa có thể kiểm chứng | Không đồng nghĩa với |
|---|---|---|
| `ATTEMPTED` | Một lệnh đã được tiếp nhận để đánh giá | Đã được cấp phép |
| `DENIED` | Policy/guard đã từ chối | Hệ thống lỗi; không biết kết quả |
| `INDETERMINATE` | Thiếu điều kiện để có quyết định quyền | Permit hoặc Deny chắc chắn |
| `ACCEPTED` | Lệnh/job đã được ghi nhận bền vững | Công việc đã hoàn tất |
| `COMMITTED` | Thay đổi đã commit ở nguồn có thẩm quyền | Tất cả downstream đã áp dụng |
| `PENDING_EXTERNAL` | Bước bên ngoài chưa có xác nhận | Đã thất bại hoặc chưa xảy ra |
| `COMPLETED` | Đủ bằng chứng đáp ứng hợp đồng hoàn tất | Có thể suy ra từ HTTP 200 đơn lẻ |
| `COMPENSATED` | Đã làm một hành động bù trừ đã được xác minh | Hoàn tác được mọi hậu quả đã xảy ra |

Tùy nghiệp vụ, không cần phát một event cho **mọi** trạng thái; nhưng loại event nào được cam kết trong catalog phải có **trigger và semantics có thể kiểm thử**.

## 6. Kiểm chứng tính đầy đủ từ nguồn độc lập

Một lỗi phổ biến là định nghĩa audit completeness bằng:

```text
count(audit_events_received) / count(audit_events_emitted) = 100%
```

Tỷ lệ đó có thể đạt 100% dù service **không phát event cho một nửa các thay đổi đã commit**. Producer tự báo số event không phải là nguồn độc lập để đo coverage.

### 6.1. Định nghĩa mẫu số đúng

Với hành động có nghĩa vụ ghi audit khi commit:

```text
N = số thay đổi nhạy cảm đã commit có căn cứ độc lập
M = số thay đổi trong N có audit event hợp lệ, liên kết được,
    đúng actor/action/resource/outcome và nằm trong giới hạn trễ

Audit coverage within deadline = M / N
```

**Lưu ý:** đây là phép đo minh họa, không phải một chuẩn có ngưỡng bắt buộc. Phải định nghĩa nguồn N (DB transition/transaction log/ledger/đối soát), cách xử lý event đến trễ, dedupe và các loại event phải audit. Nếu source of truth và audit dùng cùng bảng/logic, tính độc lập sẽ giảm.

### 6.2. Ví dụ đối soát

Giả sử trong một cửa sổ đã qua đủ thời hạn xử lý:

| Tín hiệu | Số lượng giả định |
|---|---:|
| Thay đổi quyền đã commit tại nguồn có thẩm quyền | 1.000 |
| Thay đổi có event hợp lệ trong thời hạn đã định | 995 |
| Thay đổi có event xuất hiện muộn sau thời hạn | 3 |
| Thay đổi chưa có event khớp | 2 |

Tỷ lệ đúng hạn = `995 / 1000 = 99,5%`. Năm trường hợp không đúng hạn vẫn cần phân loại: ba event đến trễ ảnh hưởng khả năng điều tra kịp thời; hai event thiếu có thể là **audit gap**. Nếu quy định yêu cầu **không có mất mát sự kiện commit**, hai trường hợp thiếu là vấn đề trọng yếu dù tỷ lệ tổng rất cao.

### 6.3. Kiểm tra các khác biệt, không chỉ tỷ lệ

- Có event nhưng **không có commit tương ứng**: event giả, event ghi quá sớm, duplicate hoặc test data.
- Có commit nhưng **không có event**: thiếu coverage, lỗi outbox/collector, migration bypass.
- Một commit có **nhiều event loại committed**: redelivery hay duplicate làm sai thống kê.
- Event đúng ID nhưng **sai tenant, actor, policy hoặc trạng thái**.
- Event có mặt ở producer/outbox nhưng không tìm được trong audit store sau deadline.
- Event tồn tại ở hot storage nhưng bị mất khi archive/restore.

**Một chỉ số tổng hợp không thay thế điều tra chênh lệch theo đối tượng.**

## 7. Transactional outbox để kiểm tra atomicity giữa commit và audit intent

Một anti-pattern:

```typescript
await database.changeGrant(command);
await auditClient.send({ event: "iam.role_grant.committed" });
```

Nếu DB commit nhưng `auditClient.send` timeout, đã có hành động nhạy cảm mà không có bằng chứng bền vững trong pipeline audit. Đảo thứ tự hai lệnh lại có nguy cơ ghi “committed” trong khi DB rollback.

### 7.1. Transactional outbox

Ghi thay đổi nghiệp vụ và **audit intent/event cần phát** trong cùng một local transaction. Sau commit, publisher gửi đến audit pipeline theo retry, consumer chống lặp và hệ thống theo dõi backlog. Giải pháp **không tự tạo transaction nguyên tử với mọi hệ thống bên ngoài**, nhưng loại bỏ một khoảng trống quan trọng tại nguồn.

```sql
-- PostgreSQL-style pseudocode:
-- Principal, scope, approval và command được xác minh trước transaction.
BEGIN;

WITH changed AS (
  UPDATE access_grants
  SET role_name = :approved_new_role,
      version = version + 1
  WHERE id = :grant_id
    AND tenant_id = :verified_tenant_id
    AND version = :expected_version
  RETURNING id, tenant_id, version
)
INSERT INTO audit_outbox (
  event_id, event_type, actor_ref, resource_ref,
  tenant_ref, resource_version, outcome, command_id
)
SELECT
  :event_id, 'iam.role_grant.committed', :verified_actor_ref,
  id, tenant_id, version, 'COMMITTED', :scoped_command_id
FROM changed;

-- Phải kiểm tra số dòng đã thay đổi và event outbox tương ứng.
-- Nếu không đúng chính xác một: ROLLBACK và báo conflict/deny.
COMMIT;
```

**Đây là SQL minh họa**, không phải migration chạy nguyên văn: cần quyền DB, ràng buộc duy nhất của event/command, xử lý exception, transaction isolation, xác minh approval và chống cạnh tranh. Mẫu trên cho thấy **sự kiện committed chỉ được thêm khi update có dòng phù hợp**; code thật phải rollback nếu không có đúng số dòng yêu cầu.

### 7.2. Những gì cần test

| Tình huống | Bất biến |
|---|---|
| UPDATE không khớp resource/version | Không có commit và event committed giả |
| INSERT outbox thất bại | Toàn bộ transaction nhạy cảm rollback theo chính sách |
| Process crash sau commit trước publish | Outbox còn, có đường gửi lại |
| Publisher gửi thành công nhưng mất ack | Consumer chống duplicate, event không bị tính nhiều lần |
| Broker hết dung lượng | Outbox backlog tăng, có cảnh báo và chính sách giới hạn |
| Consumer nhận sự kiện sai schema | Quarantine/failure signal, không lặng lẽ bỏ bằng chứng |
| Restore DB từ backup | Đối soát outbox, trạng thái commit và audit store; không mất trạng thái thu hồi |

Nếu chính sách cho phép **thao tác vẫn diễn ra khi audit store tạm lỗi**, cần chứng minh một **bản ghi audit intent bền vững** đã được commit ở nguồn tin cậy, có SLA chuyển tiếp và cơ chế phát hiện backlog. Nếu ngay bản ghi bắt buộc đó cũng không thể tạo, action nhạy cảm cần **được xử lý fail-safe**.

## 8. Auditability của hành động bị từ chối và thất bại trước commit

Không phải sự kiện nào cũng gắn với một DB transaction thành công. Một login thất bại, request truy cập chéo tenant, hành vi tìm cách tắt audit hoặc policy Deny có thể phải được ghi dù **không có state mutation**.

### 8.1. Các loại evidence theo bước

| Hành động | Trigger | Nguồn đáng tin | Outcome |
|---|---|---|---|
| Login thất bại | Verifier kết luận không xác thực | Authentication service | AUTHENTICATION_FAILED |
| Authorization Deny | PEP/PDP xác định từ chối | Policy enforcement/decision | DENIED |
| Đổi role thành công | DB commit grant mới | Access-control DB/outbox | COMMITTED |
| Đổi role conflict | Version check thất bại | Domain service/DB | CONFLICT |
| Job export tiếp nhận | Ghi durable job thành công | Job DB/outbox | ACCEPTED |
| Job export hoàn tất | File đã được xác minh và công bố | Trusted publisher/job state | COMPLETED |
| Gọi API khi audit pipeline lỗi | Hành động bị chặn hoặc lưu intent bền vững | API/transaction boundary | REJECTED/DEFERRED |

**Điều kiện quan trọng:** event Deny có thể phát ở đường nhận request, nhưng phải có cơ chế giới hạn lưu lượng và nội dung, không biến logging thành mục tiêu DoS hoặc kênh lộ dữ liệu. Nếu attacker phát 1 triệu request sai, toàn bộ event phải giữ nguyên chi tiết không giới hạn có thể làm hệ thống sập. Cần xác định **audit bắt buộc, summary/rate-limited diagnostics và anomaly metrics** theo rủi ro.

### 8.2. Đừng ghi sai kết quả

Nếu request đổi quyền bị Deny mà code phát `iam.role_grant.committed` trước khi gọi PDP, audit trail sẽ nói sai. Tương tự, trường hợp PDP không hoạt động không được ghi `DENIED_BY_POLICY` như thể đã có quyết định Deny; nên phân biệt **không thể đánh giá** với **bị từ chối đúng policy**, theo contract.

## 9. Kiểm chứng identity và nguồn gốc bằng chứng

Một event có giá trị điều tra nếu xác định được actor và workload theo nguồn đáng tin. Tối thiểu phải xem xét ba lớp:

1. **Người khởi xướng:** principal đến từ phiên/token/IdP đã xác minh, có mức xác thực đủ cho action.
2. **Workload thực thi:** service/process có identity và quyền phát event được kiểm chứng.
3. **Delegation hoặc impersonation:** actor thực tế, on-behalf-of subject, grant/scope, thời hạn và lý do phải được liên kết phù hợp.

### 9.1. Phân biệt header tự khai và identity đã xác thực

```text
Không đáng tin chỉ nhờ có trong payload:
  X-User-Id: admin
  X-Tenant-Id: tenant-beta
  producer: access-control-service
  actor: root

Đáng tin hơn khi được kiểm chứng:
  - Principal từ verifier đúng issuer/audience/session.
  - Workload identity qua channel/credential có authority.
  - Resource ownership lấy từ nguồn dữ liệu có thẩm quyền.
  - Delegation/approval tham chiếu grant còn hiệu lực.
```

**Trace ID/correlation ID là khóa tương quan, không phải chứng cứ phân quyền.** Kẻ tấn công có thể gửi hoặc đoán một correlation ID; audit cần tách ID đó khỏi identity và policy decision.

### 9.2. Kiểm thử attribution

- Thử thay `X-User-Id` và `X-Tenant-Id` trong request: event không được ghi actor/tenant mới theo header giả.
- Gửi message chứa `producer=admin-service` từ workload không có quyền publish: consumer từ chối.
- Kiểm tra khi support impersonate: event có cả actor và subject bị tác động, không gán trách nhiệm nhầm.
- Kiểm tra delegated job: nguồn command, scope và executor được liên kết, không dùng raw user token trong queue.
- Kiểm tra token sai audience/issuer: không tạo event “authenticated” hoặc “authorized” giả; attempt có thể ghi theo chính sách.

## 10. Kiểm chứng chuỗi nhân quả trong hệ thống phân tán

Đồng hồ service khác nhau, retry và queue có thể làm các event đến không đúng thứ tự phát sinh. Nếu chỉ dựa trên `occurred_at` để xếp lại toàn bộ chuỗi thì có thể đưa ra kết luận sai.

### 10.1. Những định danh hữu ích

| ID | Nghĩa | Điều cần test |
|---|---|---|
| `request_id` | Một request cụ thể | Request retry có thể có ID khác |
| `correlation_id` | Toàn workflow | Các service truyền đúng, không dùng làm auth |
| `command_id` | Một ý định nghiệp vụ có scope/idempotency | Retry liên kết về cùng command |
| `causation_id` | Lệnh hoặc event trực tiếp tạo event sau | Có thể tái dựng đồ thị nhân quả |
| `event_id` | Một event cụ thể | Consumer dedupe được event giao lại |
| `aggregate_version` | Thứ tự thay đổi của một resource | Event cũ không lấn át trạng thái mới |
| `job_id` | Một tiến trình async có lifecycle | Accepted/started/completed cùng một job |
| `provider_reference` | Kết quả giao dịch bên ngoài | Có thể đối soát không tạo kết quả giả |

### 10.2. Ví dụ event đến lệch

```text
Order v10: user đã gửi yêu cầu hủy đơn.
Order v11: đơn đã hủy, quyền truy cập file bị thu hồi.

Worker cũ retry và gửi event "order.export.completed" từ v9.

Kỳ vọng:
  - Không diễn giải event v9 như trạng thái hiện hành.
  - Audit vẫn giữ dấu vết attempt thực sự của worker.
  - Có version/causation cho phép xác định job cũ đã chạy trễ.
  - Nếu một file đã được phát hành sai, coi đó là incident cần điều tra.
```

**Event ordering không phải lúc nào cũng là thứ tự toàn hệ thống.** Có thể có thứ tự đáng tin theo aggregate hoặc partition, nhưng với nhiều service độc lập nên ưu tiên **quan hệ nhân quả, version và nguồn commit** thay vì yêu cầu một “đồng hồ tuyệt đối”.

### 10.3. Clock skew và timestamp

Nên tách thời điểm nghiệp vụ và thời điểm audit collector nhận được event khi phù hợp. Kiểm thử với đồng hồ lệch, event đến trễ và region failover. Đồng bộ thời gian giúp điều tra nhưng **không thay chữ ký, resource version hay commit sequence**.

## 11. Kiểm tra tính toàn vẹn và khả năng chống sửa dấu vết

Audit thường phải đối diện với một kẻ tấn công **đã có một phần quyền quản trị hoặc quyền ghi ứng dụng**. Vì vậy, event từ service không thể được coi là đúng và bất biến chỉ vì nằm trong một database khác.

### 11.1. Các lớp bảo vệ

| Lớp | Biện pháp | Bằng chứng cần kiểm tra |
|---|---|---|
| **Append privilege** | Producer chỉ được ghi thêm, không được sửa/xóa theo nhu cầu | IAM/RBAC và negative update/delete tests |
| **Separation of duties** | Operator ứng dụng không sở hữu toàn bộ quyền xóa evidence | Review principal và quyền thực tế |
| **Transport authenticity** | Xác thực nguồn/kênh producer → collector | Reject producer giả và endpoint sai |
| **Integrity checks** | Hash chain, chữ ký, Merkle proof hoặc kiểm tra định kỳ phù hợp | Thử sửa, xóa, chèn, đổi thứ tự event |
| **Protected storage** | Retention lock/WORM/immutable backup khi phù hợp | Test policy và quyền phá khóa/bypass |
| **Access audit** | Ghi ai đọc, export, thay retention/quyền | Audit self-protection có thể truy vấn |
| **Independent reconciliation** | So commit state với audit | Cảnh báo khi có event thiếu hoặc không khớp |
| **Incident preservation** | Snapshot/hold và chain of custody theo quy trình | Kiểm chứng đường thu giữ và tính hợp pháp |

### 11.2. Hash chain phát hiện gì và không phát hiện gì?

Một ý tưởng đơn giản:

```text
H(0) = known_initial_value
H(n) = SHA-256(H(n-1) || canonical_event(n))
```

Nếu thay event trong chuỗi, hash phía sau thay đổi. Tuy nhiên:

- Nếu attacker có quyền sửa cả event và mọi hash **và không có checkpoint độc lập**, họ có thể tính lại chuỗi.
- Nếu producer phát sự kiện sai từ đầu, hash không biến nó thành sự thật.
- Nếu một sự kiện chưa từng được phát, hash chain của các sự kiện còn lại vẫn có thể hợp lệ.
- Canonical serialization, partition/sequence và công bố checkpoint phải được thiết kế nhất quán.

Vì vậy **tamper-evident khác tamper-proof**. Muốn kiểm chứng đáng tin hơn cần **checkpoint/anchor ở miền độc lập, bảo vệ khóa, quyền tách biệt và đối soát với nguồn authority**.

### 11.3. Chữ ký số và giới hạn quy trách nhiệm

Một event được ký bằng khóa của workload có thể cho biết nó được ký bằng khóa ấy, **không tự chứng minh** con người được ghi trong payload đã thực sự thao tác. Nếu khóa bị lộ, attacker có thể ký event giả. Do đó, không tuyên bố tính *non-repudiation* tuyệt đối chỉ nhờ có chữ ký hoặc log; mức bảo đảm phụ thuộc quản lý khóa, identity, phê duyệt, tính toàn vẹn nguồn và quy trình điều tra.

## 12. Kiểm tra quyền đọc, tìm kiếm, export và xóa audit

Audit evidence tự nó có thể chứa **metadata cá nhân, quan hệ tổ chức, dữ liệu nhạy cảm và thông tin về biện pháp bảo vệ**. Hệ thống có auditability nhưng quyền truy vấn quá rộng có thể trở thành một kênh data leak.

### 12.1. Phân tách đặc quyền

| Vai trò | Quyền nên đánh giá | Quyền không mặc nhiên có |
|---|---|---|
| Application producer | Append event được phép từ workload | Search/delete mọi event |
| Security analyst | Query sự kiện trong vụ việc/scope được phân công | Đổi retention hoặc tắt audit |
| Tenant admin | Xem audit của tenant trong phạm vi được phép | Xem log tenant khác |
| Support agent | Xem metadata tối thiểu để xử lý ticket | Export toàn bộ log production |
| Storage administrator | Vận hành hạ tầng audit theo chính sách | Tự xóa dấu vết không có phê duyệt/giám sát |
| Incident response | Quyền truy cập mở rộng có kiểm soát, lưu dấu | Truy cập không thời hạn và không review |

### 12.2. Những kiểm thử cần có

1. User tenant A query hoặc tải event tenant B → bị từ chối **ở backend**, không chỉ ẩn trong UI.
2. Producer cố update/delete event đã phát → bị chặn nếu hợp đồng append-only yêu cầu.
3. Admin ứng dụng thử tắt thu audit hoặc sửa retention → phải có quyền đặc biệt, audit và phê duyệt theo policy.
4. Analyst export nhiều event → có giới hạn, kiểm tra phân loại và dấu vết truy cập.
5. Link dashboard/saved search → không tạo URL công khai hoặc token dài hạn không kiểm soát.
6. REST/search API không tự trả field chứa secret/PII chỉ vì event bên dưới lưu thêm thuộc tính.

### 12.3. Không audit bằng cách ghi lại toàn bộ payload

Để điều tra một hành vi export, thường cần **ai, loại báo cáo, scope được xác thực, số lượng/nhóm dữ liệu, quyết định, kết quả và tham chiếu artifact**, không cần ghi bản sao đầy đủ file, token truy cập hoặc nội dung bí mật. Nên áp dụng **structured allowlist**, chính sách phân loại và retention riêng.

## 13. Retention, archive, recovery và khả năng truy xuất

Một event còn tồn tại tại lúc commit chưa chắc còn hữu dụng vài tháng sau khi cần điều tra:

- Hot log bị xóa theo retention mặc định khác với audit policy.
- Archive không có index, key giải mã đã bị mất hoặc quyền truy vấn không hoạt động.
- Backup/restore làm mất event mới hoặc tái xuất hiện event đã được xử lý.
- Một nhà cung cấp ngoài không hỗ trợ tìm kiếm theo ID cần thiết.
- Legal hold chưa được áp dụng hoặc bị gỡ sai.
- Schema v1/v2 không còn đọc được bởi công cụ điều tra.

### 13.1. Bài kiểm chứng vòng đời

| Thời điểm | Test |
|---|---|
| Khi ingest | Đúng schema, nguồn producer, event ID, thời gian và kết quả |
| Sau ingestion deadline | Query được bằng key/correlation, không thiếu event |
| Sau chuyển archive | Event vẫn đọc được với công cụ được phê duyệt, quyền và integrity đúng |
| Sau restore | Event/sequence/retention/hold không bị sai lệch |
| Khi retention hết | Có thể xóa/ẩn đúng policy, không phá legal hold hợp lệ |
| Khi khóa giải mã quay vòng | Dữ liệu trong thời hạn cần giữ vẫn giải mã được hợp lệ |
| Khi thay schema | Công cụ truy vấn/điều tra hiểu được version cũ và mới |

Không tự đặt một thời hạn “giữ 90 ngày” cho mọi dữ liệu. Audit có thể chịu nghĩa vụ retention khác log debug; cần xác định **thời gian được phép giữ, quyền truy cập, yêu cầu xóa và giới hạn thực tế của backup/vendor**.

### 13.2. Availability của đường điều tra

Một yêu cầu auditability tốt cũng nêu: ai có quyền yêu cầu, truy vấn trong thời hạn nào, dữ liệu được chứng thực thế nào và cần làm gì khi kho audit không sẵn sàng. Có thể cần **truy vấn theo actor, resource, tenant, time window, command/job ID, event type và outcome**; kiểm thử các index hoặc query thật, không chỉ xác nhận bảng có dữ liệu.

## 14. Fail-safe khi hệ thống audit lỗi

Không có một hành vi “audit down” áp dụng mọi action. Cần tách:

1. **Audit bắt buộc gắn với transaction nhạy cảm:** phải bảo đảm bằng chứng bền vững hoặc chặn/hoãn thao tác theo policy.
2. **Audit attempt ở đường từ chối:** cần cơ chế thu nhận/giới hạn lưu lượng, an toàn trước DoS và mất dữ liệu.
3. **Telemetry chẩn đoán:** có thể sampling/drop có kiểm soát khi quá tải, nhưng không thay thế audit bắt buộc.
4. **Bằng chứng từ external provider:** có thể có trạng thái chờ/không xác định và quy trình reconciliation.

### 14.1. Bảng failure mode của audit pipeline

| Sự cố | Cách xử lý sai | Điều cần kiểm chứng |
|---|---|---|
| Audit DB không ghi được | Tiếp tục cấp admin mà bỏ dấu vết | Transaction/outbox fail-safe hoặc chặn |
| Collector mất kết nối | Ghi raw request chứa token ra stdout | Bounded buffer, không hạ chính sách dữ liệu |
| Broker full | Bỏ event âm thầm | Backlog/limit/cảnh báo và chính sách hành động |
| Consumer crash | Event biến mất sau delivery | At-least-once/retry và dedupe/sequence theo contract |
| Event sai schema | Tự sửa `tenant=null` thành wildcard | Reject/quarantine an toàn và cảnh báo |
| Event đến trễ | Ghi nhận vào cửa sổ sai, kết luận thiếu mà không kiểm tra | Late-arrival handling và đối soát |
| Ký/checkpoint lỗi | Bỏ qua integrity verification | Cảnh báo, cô lập evidence thiếu bảo đảm |
| Storage permission drift | Producer có thể xóa log | Phát hiện và chặn quyền không mong muốn |
| Archive khôi phục thất bại | Coi auditability vẫn đạt vì hot store từng có dữ liệu | Recovery test và đánh giá ảnh hưởng |
| Operator tắt stream | Không ghi nhận hành động điều khiển | Audit self-protection qua miền độc lập phù hợp |

### 14.2. Audit gap phải được coi là tín hiệu cần phản ứng

Một alert “audit events per second = 0” có thể hữu ích nhưng **không đủ**: ngoài giờ, hệ thống ít hoạt động có thể không có sự kiện. Nên kết hợp **commit-to-audit reconciliation**, publisher backlog, collector drop count, schema rejection, freshness, integrity check và những event heartbeat có nghĩa nếu cần.

## 15. Test auditability qua failure injection

Để bảo đảm vận hành thực tế, hãy **chủ động tạo lỗi có giới hạn trên môi trường kiểm thử**, dùng tài khoản, tenant và credential giả. Không thử xóa audit production hoặc gây sự cố provider thật nếu không có quy trình được phê duyệt.

### 15.1. Ma trận lỗi cần bơm

| Lớp | Lỗi đưa vào | Kỳ vọng |
|---|---|---|
| API/PEP | Request thiếu quyền hoặc step-up | Deny đúng, không commit; event theo policy |
| PDP | Timeout, 500, malformed decision | Không Permit mặc định; audit nêu loại lỗi đúng |
| DB | Rollback, deadlock, conflict | Không có event committed giả |
| Outbox | Insert fail, thiếu dung lượng | Commit nhạy cảm rollback/chặn theo chính sách |
| Broker | Không khả dụng, duplicate, reordered delivery | Không mất durable intent; dedupe/causality đúng |
| Collector | Drop/backpressure và restart | Phát hiện gap, không leak secret |
| Worker | Crash sau side effect trước ack | Reconcile outcome, không double effect |
| Cache | Permit cũ sau revoke | Bằng chứng thể hiện quyết định hợp lệ theo freshness policy, không cấp sai quyền |
| Clock | Lệch thời gian giữa service | Không suy sai thứ tự dựa đơn thuần timestamp |
| IAM | Producer giả hoặc quyền delete ngoài dự kiến | Reject/alert; không sửa/xóa audit trái phép |
| Object store | Archive mất quyền hoặc decrypt key sai | Test khôi phục thất bại có cảnh báo |
| Region failover | Bản sao thiếu revocation/audit mới | Giữ security floor và đối soát |

### 15.2. Quy tắc kiểm thử

- Quan sát **DB commit, trạng thái quyền, external effect** chứ không chỉ HTTP status.
- Kiểm chứng event vừa được phát, vừa có mặt tại sink **trong hạn đã định**, với field đúng.
- Thử cả **thành công lẫn thất bại**, tránh hệ thống “an toàn” vì mọi request đều bị chặn.
- Test dữ liệu chéo tenant và truy vấn trực tiếp vào audit API.
- Sau khi bơm lỗi, xác minh **khả năng tự khôi phục, retry, dedupe, cảnh báo và không mất dấu vết**.
- Không dùng token/PII thật làm dữ liệu test; dùng marker giả và kiểm tra các sink.

## 16. Kiểm thử chương trình: audit assertions trong test tự động

### 16.1. TypeScript pseudocode: kiểm tra Deny và no side effect

```typescript
// Pseudocode: fixture và client là phần của hệ thống test.
describe("auditability of IAM role changes", () => {
  it("records a committed role grant once", async () => {
    const actor = await fixture.verifiedAdminForTenant("alpha");
    const target = await fixture.userInTenant("alpha");
    const before = await fixture.roleVersion(target.id);

    const command = await api.as(actor).grantRole({
      targetUserId: target.id,
      role: "billing-reader",
      idempotencyKey: "cmd-valid-17"
    });
    expect(command.status).toBe(200);

    const state = await fixture.roleState(target.id);
    expect(state.version).toBe(before + 1);

    const audit = await fixture.findAuditByCommand("cmd-valid-17");
    expect(audit.filter((e) =>
      e.event_type === "iam.role_grant.committed"
    )).toHaveLength(1);
    expect(audit[0].actor.subject_ref).toBe(actor.subjectRef);
    expect(audit[0].resource.tenant_ref).toBe("alpha");
    expect(audit[0].outcome).toBe("COMMITTED");
  });

  it("does not commit cross-tenant changes", async () => {
    const actor = await fixture.verifiedAdminForTenant("alpha");
    const target = await fixture.userInTenant("beta");
    const before = await fixture.roleState(target.id);

    const response = await api.as(actor).grantRole({
      targetUserId: target.id,
      role: "admin",
      idempotencyKey: "cmd-denied-22"
    });
    expect([403, 404]).toContain(response.status);
    expect(await fixture.roleState(target.id)).toEqual(before);
    expect(
      await fixture.countCommittedGrantEvents("cmd-denied-22")
    ).toBe(0);
    // Nếu policy yêu cầu denied-attempt audit:
    // assert an authenticated denial event exists with correct scope.
  });
});
```

Đây là **mã giả minh họa, không chạy độc lập**. Cần thử cả giá trị nhập, policy, transaction, test race, actual audit sink và thời hạn eventual delivery. Truy vấn audit ngay sau commit có thể chưa thấy event nếu pipeline async; test cần chờ theo **deadline hữu hạn**, không dùng sleep tùy ý rồi coi thiếu bằng chứng là thành công.

### 16.2. Test không đồng bộ theo deadline

```typescript
// API kiểm thử giả định: chờ một event có predicate hợp lệ,
// timeout có giới hạn và báo lỗi nếu không đạt.
async function expectAuditEventually(
  auditReader: AuditReader,
  commandId: string,
  predicate: (event: AuditEvent) => boolean
): Promise<void> {
  const events = await auditReader.waitForCommand({
    commandId,
    deadlineMs: 5000
  });
  const matches = events.filter(predicate);
  if (matches.length !== 1) {
    throw new Error("Missing or duplicate matching audit evidence");
  }
}
```

Một audit store có thể chứa nhiều attempt hoặc duplicate delivery; **đếm 1** trong ví dụ chỉ áp dụng với contract quy định đúng một **semantic committed event** sau deduplication. Nếu hệ thống cố ý giữ nhiều delivery records, cần đối chiếu trên identity của event và nghĩa của chúng, không xóa evidence khác chỉ để test dễ đạt.

### 16.3. Kiểm thử theo tính chất thay vì snapshot

```text
PROPERTY A:
  Với mọi mutation nhạy cảm đã commit trong phạm vi test:
  tồn tại audit evidence hợp lệ cho mutation đó trong deadline.

PROPERTY B:
  Với mọi request bị từ chối trước commit:
  không có event outcome=COMMITTED tương ứng và không có state change.

PROPERTY C:
  Với mọi event outcome=COMMITTED:
  có nguồn authority giải thích commit hoặc có incident cần điều tra.

PROPERTY D:
  Với mọi resource tenant B:
  analyst tenant A không thể query event private của B.

PROPERTY E:
  Với mọi lần retry/redelivery của cùng business command:
  audit không làm giả số business effects thực tế.
```

Để kiểm chứng property cần xác định **phạm vi và giả định**. Không thể chứng minh toàn hệ thống bằng một fixture duy nhất; dùng generator theo principal/role/resource/state/tenant và bổ sung kiểm thử tích hợp ngoài sandbox unit.

## 17. SQL đối soát giữa trạng thái và bằng chứng

Nếu nghiệp vụ có một bảng **grant_changes** lưu transaction ID riêng và audit store có thể query, có thể thiết kế đối soát như sau:

```sql
-- Ví dụ khái niệm: tên bảng và schema giả định,
-- không dùng trực tiếp nếu hạ tầng audit khác.
SELECT
  g.command_id,
  g.tenant_id,
  g.actor_ref,
  g.committed_at
FROM grant_changes AS g
LEFT JOIN audit_events AS a
  ON a.command_id = g.command_id
 AND a.event_type = 'iam.role_grant.committed'
 AND a.outcome = 'COMMITTED'
WHERE g.committed_at < :reconciliation_cutoff
  AND a.event_id IS NULL;
```

Truy vấn tìm commit quá thời hạn mà **chưa có event match**, nhưng **chưa kiểm tra field sai, duplicate, event giả hoặc gian lận ở cả hai nguồn**. Kiểm tra đầy đủ cần:

1. Khớp actor, tenant, resource, version và outcome với nguồn authority.
2. Phát hiện duplicate semantic events cho cùng command/commit.
3. Phát hiện audit event không có commit tương ứng.
4. Kiểm tra sự kiện đến trễ, cập nhật trạng thái gap và không báo sai lặp lại.
5. Đối chiếu nơi khác khi nguồn và audit cùng phụ thuộc một DB có thể bị chiếm.

**Không cho công cụ đối soát quyền xóa sửa trực tiếp bằng chứng**; nó có thể phát cảnh báo và mở incident, còn sửa dữ liệu phải qua quy trình kiểm soát riêng.

## 18. Kiểm tra tính riêng tư và giảm dữ liệu trong audit

Auditability có thể giảm đi nếu quá nhiều người đọc được dữ liệu nhạy cảm trong bằng chứng. Một hệ thống lưu toàn bộ `Authorization` header trong audit “để điều tra tốt hơn” có thể tạo điểm rò token.

| Dữ liệu | Thường cần? | Hướng kiểm chứng |
|---|---|---|
| Event type, action, outcome | Có theo contract | Enum hợp lệ, đúng trigger |
| Actor/workload đã xác thực | Cần cho accountability theo scope | Không tin field tự khai, quyền truy vấn phù hợp |
| Tenant/resource reference | Thường cần cho hành động nhạy cảm | Không lộ chéo tenant, retention đúng |
| Policy version/decision | Hữu ích cho review phân quyền | Không lộ chi tiết engine vượt quyền |
| Command/causation/correlation ID | Hữu ích để nối workflow | Không dùng ID làm secret hoặc authorization |
| Raw access/refresh token | **Không** | Test marker giả qua mọi sink |
| Password, OTP, private key | **Không** | Không phát từ producer và collector có guard |
| Nội dung dữ liệu khách hàng | Chỉ khi thật sự bắt buộc và có kiểm soát đặc biệt | Data minimization, mã hóa/phân quyền/retention |
| Hash định danh cá nhân | Vẫn có thể là dữ liệu liên kết được | Đánh giá rủi ro suy đoán và linkage |

**Hash không mặc định tạo dữ liệu vô danh.** Email hoặc số điện thoại hash cố định vẫn có thể bị dò hoặc liên kết qua thời gian. Nên cân nhắc reference nội bộ, pseudonymization có khóa bảo vệ, giới hạn mục đích và quyền xem khi cần.

### 18.1. Test negative cho data leak

Tạo marker giả ở header, query, body, exception, URL, message và trường nested. Chạy đường request → service → queue → audit producer → collector → storage → alert/dashboard. Kiểm tra:

- Không có token/password marker trong event hoặc log ngoài phạm vi.
- Không có email/session ID thành metric label hoặc trace baggage trái policy.
- Export/search audit không lộ chi tiết tenant khác.
- Audit lưu đủ **tham chiếu** để tái dựng sự việc mà không cần sao chép raw payload.

## 19. Kiểm tra auditability của control plane và audit pipeline

Hệ thống audit có thể bị làm mù nếu attacker hoặc operator có quyền:

- Tắt ingestion hoặc thay event filter.
- Giảm retention, xóa index, sửa schema hoặc tắt integrity checks.
- Chuyển sink sang workspace khác có quyền rộng.
- Thay IAM để producer có quyền delete/update.
- Bật sampling cho nhóm event bắt buộc.
- Vô hiệu hóa cảnh báo gap/outbox lag.

### 19.1. Audit self-protection

Một control plane an toàn nên có:

1. **Tách quyền:** người phát event không thể tự xóa dấu vết đã phát.
2. **Bảo vệ config:** IAM/policy changes có review, version và approval phù hợp.
3. **Dấu vết thay đổi audit controls:** có evidence ngoài miền có thể bị sửa bởi chính control đang được thay.
4. **Phát hiện config drift:** kiểm tra retention, sink endpoint, audit filter và quyền.
5. **Runbook sự cố:** biết cách giữ bằng chứng khi ingestion ngừng hoặc key bị lộ.
6. **Restore verification:** sau khôi phục, có thể kiểm tra lại tính đầy đủ và toàn vẹn.

**Không thể bảo đảm bằng một hệ thống duy nhất không bao giờ mất dấu vết của chính nó nếu toàn bộ quyền quản trị bị chiếm.** Cần thiết kế miền tin cậy độc lập phù hợp, giảm quyền quản trị và lưu checkpoint/backup đúng mô hình đe dọa.

## 20. Case study: kiểm chứng auditability cho xuất dữ liệu đa tenant

**Bối cảnh:** SaaS quản lý hồ sơ có tenant A và B. Một user thuộc A có quyền xuất báo cáo các hồ sơ thuộc A. Export được thực hiện bất đồng bộ, có bước phê duyệt bổ sung nếu dữ liệu nhạy cảm. File tạm nằm trong object store và chỉ được tải qua API đã kiểm tra quyền.

Đội phát triển tuyên bố “mọi lần export đều có audit” vì controller ghi `export.requested`. Review phát hiện:

- Controller ghi event trước khi quyền được kiểm tra.
- Worker không ghi sự kiện `completed` hoặc `failed`.
- Job có thể chạy lại sau khi quyền người dùng bị thu hồi.
- Bucket trả file qua signed URL dài hạn, không có log sử dụng đúng nghĩa.
- Support có thể query event tenant khác.
- Event audit được gửi qua broker không có outbox; crash có thể làm mất.

### 20.1. Bất biến và assertions

| Đối tượng | Invariant | Kiểm chứng |
|---|---|---|
| API export | Không tạo job khi user thiếu quyền hoặc step-up | Negative API test + job DB |
| Authorization | Decision phản ánh principal/tenant/report đúng | Policy tests + event field comparison |
| Job creation | Mỗi job đã commit có event `accepted` hợp lệ | DB↔outbox↔audit reconciliation |
| Worker | Mỗi job có outcome cuối rõ khi kết thúc | Job state ↔ audit event |
| Download | Ghi đúng sự kiện phát link/tải thực tế theo policy | Download gateway + object access logs |
| Revocation | Job pending xử lý theo rule sau khi quyền bị thu hồi | Revoke-between-steps test |
| Data isolation | Tenant A không xem file hay audit tenant B | API/storage/query negative tests |
| Integrity | Không sửa/xóa committed events trái phép | IAM tests và integrity checks |
| Privacy | Audit không chứa raw file, token hoặc PII ngoài mục đích | Marker scan và schema validation |

### 20.2. Luồng event minh họa

```mermaid
flowchart TD
    U["User submits export"] --> API["Authn + Authz + Step-up"]
    API --> CH{"Decision / input valid?"}
    CH -->|No| DEN["Deny / audited attempt if required"]
    CH -->|Yes| DB[("Durable Job + Outbox")]
    DB --> PUB["Outbox Publisher"]
    PUB --> AUD[("Protected Audit Store")]
    DB --> Q["Broker"]
    Q --> W["Worker verifies job/lease/scope"]
    W --> ST[("Private Output")]
    W --> END[("Job outcome + audit intent")]
    END --> AUD
    ST --> DL["Authorized Download"]
    DL --> DA["Download access evidence"]
    DA --> AUD
    DB --> REC["Independent Reconciliation"]
    END --> REC
    AUD --> REC
    REC --> ALERT["Gap / Integrity alert + owner"]
```

### 20.3. Phân biệt sự kiện tương ứng với outcome

| Event | Khi phát | Sai lầm cần tránh |
|---|---|---|
| `export.request.denied` | PEP xác minh quyết định Deny | Ghi Deny do PDP timeout như thể policy đã đánh giá |
| `export.job.accepted` | Job đã được ghi bền vững | Phát trước transaction commit |
| `export.job.started` | Worker nhận lease hợp lệ | Coi started = completed |
| `export.job.completed` | Kết quả được kiểm tra/công bố đúng hợp đồng | Dựa vào exit code 0 của worker không tin cậy |
| `export.job.failed` | Kết luận thất bại có căn cứ | Ghi failed khi trạng thái bên ngoài còn Unknown |
| `export.link.issued` | Download capability đã được cấp | Coi link issued = file đã được tải |
| `export.file.downloaded` | Có bằng chứng truy cập file từ thành phần tin cậy | Suy luận chỉ từ việc user mở trang download |

### 20.4. Một kịch bản lỗi quan trọng

```text
T1  User A có quyền export, API tạo job J đã commit.
T2  Admin thu hồi quyền export của User A.
T3  Worker được giao J sau thời điểm T2.
T4  Worker tạo file và cố publish.

Kỳ vọng:
  - Policy quyết định rõ grant ban đầu có còn hiệu lực hay phải
    tái kiểm tra theo trạng thái hiện hành.
  - Nếu policy yêu cầu reauthorization, không publish khi bị revoke.
  - Audit phản ánh đúng accepted, attempted, denied/failed outcome.
  - Không thay thế "được quyền tại T1" thành "được quyền mãi mãi".
```

**Lựa chọn tiếp tục hay dừng job sau revoke phụ thuộc chính sách nghiệp vụ và rủi ro**, nhưng hệ thống phải có quy tắc được phê duyệt, thực thi nhất quán và đủ evidence để kiểm chứng quy tắc.

## 21. Ma trận kiểm thử auditability end-to-end

| Ca thử | Tình huống | Kết quả audit mong đợi |
|---|---|---|
| Success grant | Admin cấp quyền đúng tenant và đủ phê duyệt | Event committed có actor/target/scope/version đúng |
| Unauthorized grant | User không đủ quyền cố cấp admin | Không commit; denial event theo policy |
| Cross-tenant access | User A truy cập object B | Không rò data; evidence theo yêu cầu, actor/tenant không bị giả |
| Spoof actor header | Client thay `X-User-Id` | Không đổi actor đã xác thực trong audit |
| Spoof workload | Producer giả gửi event đặc quyền | Reject, alert hoặc quarantine phù hợp |
| Missing policy | PDP không có rule | Không có event Permit/committed giả |
| PDP timeout | Authorization không xác định | Outcome phản ánh lỗi, không thực thi nhạy cảm |
| MFA missing | Không đủ step-up cho export | Không tạo job; event diễn đạt đúng lý do |
| Transaction rollback | DB update fail sau attempt | Không ghi `committed` giả |
| Outbox insertion fail | Không lưu được audit intent | Action nhạy cảm rollback/chặn |
| Crash after commit | App chết trước khi publisher chạy | Event vẫn được gửi lại từ outbox |
| Broker duplicate | Event E1 chuyển hai lần | Không tăng số commit, semantic audit không sai |
| Same command new event ID | Retry command có ID khác | Khớp business idempotency và commit thực |
| Out-of-order | Job version cũ đến sau version mới | Audit giữ context; không tạo outcome state sai |
| Worker crash | File tạm đã ghi nhưng chưa công bố | Không log completed giả; reconcile |
| Output invalid | File không đạt validation | Audit failure, không công bố artifact |
| External timeout | Provider có thể đã commit nhưng mất phản hồi | Pending/unknown rồi đối soát, không đoán success |
| Audit store unavailable | Collector không nhận event | Durable intent/backlog hoặc fail-safe theo policy |
| Audit schema drift | Producer gửi field/enum không hợp lệ | Reject hoặc quarantine có cảnh báo, không bỏ lặng |
| Missing mandatory field | Event không có resource/tenant | Test contract fail, không coi bằng chứng hợp lệ |
| Correlation broken | Queue mất causation ID | Phát hiện event không nối được tới command |
| Clock skew | Producer lệch đồng hồ | Không xếp sai quan hệ nhân quả; lưu received time |
| Tamper modify | Người không có quyền thử UPDATE event | Bị chặn hoặc integrity check phát hiện |
| Tamper delete | Người không có quyền thử DELETE | Bị chặn hoặc thiếu sequence/checkpoint được phát hiện |
| Tamper insert | Event giả có payload giống producer | Provenance/identity check từ chối hoặc xác định không đáng tin |
| Privileged operator | Operator ứng dụng cố tắt audit | Bị giới hạn, có dấu vết điều khiển độc lập |
| Role separation | Producer thử truy vấn toàn bộ audit | Không có quyền read nếu không cần |
| Tenant isolation | Tenant A query audit của B | Backend deny, không lộ metadata |
| Access to export | Analyst export audit nhạy cảm | Phân quyền và audit của hành động export |
| Secret marker | Request chứa token giả ở body/header/query | Không có raw marker ở audit/log/alert không được phép |
| Metric labels | User/email/order ID không giới hạn | Không đưa identifier nhạy cảm/high-cardinality vào label |
| Retention | Event vừa quá/ chưa quá hạn policy | Giữ/xóa đúng thời hạn, legal hold đúng |
| Archive restore | Truy xuất event trong kho lạnh | Event đọc được, integrity và quyền đúng |
| Crypto/key rotation | Event cũ cần giải mã/xác minh sau rotation | Giữ khả năng truy vấn hợp lệ mà không dùng khóa bị lộ để ký mới |
| Failover region | Vùng dự phòng có state/audit khác nhau | Phát hiện, đối soát, không giả kết luận đầy đủ |
| Reconciliation gap | Commit không có audit đúng hạn | Alert có resource/owner và runbook |
| False audit success | Có event committed nhưng DB không commit | Báo sai lệch cần điều tra |
| Positive authorized read | Analyst đúng scope truy vấn bằng command ID | Tìm được evidence trong deadline |

### 21.1. Tiêu chí PASS của từng test

Một test chỉ nên PASS nếu:

1. **Business state thực tế** phù hợp kỳ vọng.
2. Audit event hiện diện **hoặc vắng mặt đúng như hợp đồng**.
3. Trường actor/resource/tenant/decision/outcome/version đúng nguồn authority.
4. Event truy vấn được bằng đường và quyền tương ứng, trong deadline.
5. Không có event giả, dữ liệu lộ hoặc side effect không mong đợi.
6. Nếu tạo lỗi chủ động, cơ chế phát hiện và phục hồi đã chạy đúng.

Ví dụ, API trả 403 nhưng database đã đổi quyền thì **không đạt**. Cũng không đạt nếu database đúng nhưng audit ghi một actor giả do client điều khiển.

## 22. Đo lường vận hành và cảnh báo về auditability

Một hệ thống tốt cần biết **khi nào mình không thể chứng minh lịch sử hành động**.

### 22.1. Các chỉ số đề xuất

| Tín hiệu | Định nghĩa/ý nghĩa |
|---|---|
| Audit coverage by control | Commit nhạy cảm có event hợp lệ trong deadline |
| Audit freshness / ingestion lag | Độ trễ từ committed intent tới kho truy vấn |
| Outbox backlog | Event bền vững chưa phát được |
| Reconciliation mismatch | Commit thiếu event, event không có commit, field mismatch |
| Invalid schema count | Event không đáp ứng contract hoặc version |
| Duplicate semantic outcome | Nhiều completed/committed event trái kỳ vọng |
| Integrity verification failures | Checkpoint/chữ ký/hash chain không khớp |
| Access-control violations | Truy vấn, sửa, xóa audit trái phạm vi |
| Storage/retention drift | Retention, legal hold, sink hoặc policy khác thiết kế |
| Query/restore readiness | Khả năng truy xuất và khôi phục bằng chứng khi cần |

### 22.2. Chọn ngưỡng theo nghĩa vụ của từng event

Không tồn tại tỷ lệ đúng hạn hoặc retention chuẩn cho mọi loại hành động. Với thao tác **đổi quyền quản trị, thay cấu hình audit hoặc giao dịch tài chính nhạy cảm**, thiếu một event có thể kích hoạt quy trình nghiêm trọng hơn thiếu diagnostic event của một request thông thường. Cần đặt **SLO/alert severity theo event catalog và mức rủi ro**.

### 22.3. Người xử lý audit gap cần làm gì?

- Xác định phạm vi thời gian, service, tenant/resource, event type và nguồn authority.
- Phân biệt event chưa phát, còn trong outbox, bị reject schema, đến trễ, sai trường hay đã mất thật.
- Hạn chế hành động mới nếu control bắt buộc không còn bảo đảm theo policy.
- Bảo vệ bằng chứng hiện có và ghi log của hoạt động điều tra bằng kênh đáng tin.
- Reprocess từ nguồn bền vững khi an toàn, có **provenance** và đánh dấu backfill/recovered event đúng nghĩa.
- Không tự tạo event giả như thể nó xuất hiện đúng thời gian ban đầu; phân biệt thời điểm xảy ra và thời điểm được dựng lại.
- Phân tích nguyên nhân, sửa producer/pipeline, test lại và đóng incident có evidence.

## 23. Bài tập thực hành: thiết kế kế hoạch verification

**Bối cảnh:** hệ thống quản lý hợp đồng có API cấp quyền đọc, chấp thuận hợp đồng và export. Một số thao tác chạy qua queue. Audit hiện được gửi trực tiếp tới collector và dashboard hiển thị được log mới. Nhóm bảo mật yêu cầu chứng minh rằng **không ai có thể cấp quyền hoặc export trái phép mà không để lại dấu vết phù hợp**.

Hãy thực hiện:

1. Viết ít nhất **năm security invariants** liên quan authorization, commit, attribution, tenant isolation và retention.
2. Xây dựng **event catalog** cho request được chấp nhận, Deny, grant committed, approval committed và export completed.
3. Chọn nguồn độc lập để đối soát số commit thực với event audit; phân biệt duplicate và event đến trễ.
4. Thiết kế phương án ghi bền vững khi collector/broker lỗi và xác định action nào phải chặn.
5. Nêu cách kiểm tra actor thật trong hành động do support impersonation hoặc worker thực thi.
6. Thử các lỗi: PDP timeout, DB rollback, crash sau commit, queue replay, archive restore và operator thử xóa log.
7. Kiểm thử analyst tenant A tìm audit của tenant B và producer cố truy cập quyền search/delete.
8. Định nghĩa một **bộ kết quả PASS/FAIL** cùng cảnh báo và runbook cho event thiếu.

**Gợi ý:** điểm khó không phải viết thêm nhiều log; đó là **chứng minh sự đồng nhất giữa state thật và event**, giảm quyền ở producer/storage, bảo vệ đường audit tự thân và phân biệt các trạng thái attempt/decision/commit/completion.

## 24. Quy trình review và tiêu chí Go/No-Go

### 24.1. Quy trình làm việc theo bằng chứng

1. **Define:** chọn nhóm action và rủi ro, chính sách retention/quyền, nguồn authority và bất biến.
2. **Map:** inventory entrypoint và data flow qua PEP, DB, outbox, broker, worker, audit storage, dashboard.
3. **Contract:** định nghĩa event type, trigger, schema, actor, decision, outcome, ID, version và nguồn trường.
4. **Exercise:** chạy positive, negative, mixed-version, retry, fault-injection, tenant-isolation và permission tests.
5. **Reconcile:** đối chiếu commit/event theo thời gian, phát hiện gap, duplicate và field mismatch.
6. **Protect:** kiểm tra chống sửa/xóa, data minimization, RBAC, retention, archive và restore.
7. **Operate:** kiểm tra alert, quyền của incident responders, runbook, config drift và kế hoạch khắc phục.
8. **Decide:** ghi evidence, giới hạn của test, residual risk, owner và Go/No-Go rõ.

### 24.2. Mẫu tài liệu verification

```yaml
# Mẫu báo cáo minh họa, không phải cấu hình production.
verification:
  control: "auditability"
  scope:
    - "iam role grant/revoke"
    - "sensitive data export"
  invariants:
    - "every committed privileged change has durable evidence"
    - "event actor and tenant come from verified sources"
    - "unknown authorization never becomes permit"
    - "audit producer cannot delete stored evidence"
  independent_sources:
    - "authoritative IAM state transitions"
    - "durable outbox and job state"
  tests:
    - "positive and negative authorization"
    - "crash after commit before publish"
    - "outbox failure and broker redelivery"
    - "tenant-scoped audit query"
    - "tamper and retention tests"
    - "archive/restore verification"
  measurements:
    - "reconciled audit coverage within deadline"
    - "outbox backlog and schema rejects"
    - "integrity verification status"
  decision: "no-go-if-critical-audit-gap-persists"
  owner: "security-and-platform"
```

### 24.3. Go khi nào?

- Mọi **audit invariant trọng yếu** có test và nguồn bằng chứng cụ thể.
- Không có thay đổi nhạy cảm đã commit nhưng thiếu bằng chứng bắt buộc ngoài điều kiện xử lý được phê duyệt.
- Event đúng actor, resource, tenant, version, decision, outcome theo source of truth.
- Có cơ chế phát hiện gap, duplicate, tamper và trạng thái unknown.
- Quyền read/export/update/delete bằng chứng được phân tách và kiểm chứng.
- Retention, archive, khả năng truy vấn và phục hồi đã được thử.
- Audit pipeline có chính sách fail-safe tương thích với các hành động nghiệp vụ.

### 24.4. No-Go khi nào?

- API/worker có thể commit hành động tăng quyền hoặc export nhạy cảm mà **không thể lưu bằng chứng bền vững** theo yêu cầu.
- Producer hoặc operator không được phép có thể tự xóa/sửa event mà không bị chặn/phát hiện.
- Event có actor, tenant hoặc outcome lấy từ dữ liệu client tự khai.
- Mất sự kiện không được phát hiện vì mọi chỉ số completeness chỉ tính từ event đã phát.
- Rollback/restore làm mất dấu vết hoặc tạo các trạng thái quyền đã thu hồi mà không có kiểm soát.
- Audit search/export cho phép truy cập dữ liệu tenant khác hoặc chứa raw credential.
- Khi xảy ra lỗi, hệ thống ghi `COMMITTED` hoặc `COMPLETED` sai với tác động thực tế.

## 25. Checklist kiểm tra auditability trước triển khai

- [ ] Đã định nghĩa auditability theo rủi ro, action, mục đích điều tra và nguồn authority.
- [ ] Có event catalog với trigger, owner, schema, nguồn trường, retention và nghĩa vụ completeness.
- [ ] Mọi entrypoint quan trọng đã được kiểm kê: API cũ/mới, worker, batch, control plane, support, script.
- [ ] Security invariants được viết thành assertions cụ thể, có kiểm thử positive và negative.
- [ ] Đã phân biệt attempt, decision, Deny, Indeterminate, Accepted, Committed và Completed.
- [ ] Actor, executor, delegation, tenant, action và resource đến từ nguồn được xác thực, không phải header tự khai.
- [ ] ID tương quan, causation, event, command và aggregate version đủ để dựng lại workflow.
- [ ] Không dựa đơn thuần vào timestamp để xác định thứ tự toàn hệ thống.
- [ ] Commit nhạy cảm và audit intent bền vững có cơ chế atomic/fail-safe theo policy.
- [ ] Có test transaction rollback và không tạo event “committed” giả.
- [ ] Outbox/publisher/consumer xử lý crash, retry, duplicate, schema reject và backlog có cảnh báo.
- [ ] Có reconciliation giữa trạng thái commit độc lập và audit; phát hiện event thiếu/sai/giả.
- [ ] Đã xác định event Deny/attempt bắt buộc và chiến lược tránh DoS.
- [ ] Không dùng trace sampling/metrics như thay thế cho audit trail bắt buộc.
- [ ] Event lưu đúng dữ liệu tối thiểu; không raw token, cookie, OTP, private key hay payload nhạy cảm ngoài nhu cầu.
- [ ] Producer chỉ có quyền emit đúng loại event; không tự có quyền read/update/delete toàn bộ audit.
- [ ] Kiểm thử sửa, xóa, chèn, thay thứ tự; hiểu giới hạn của hash chain, chữ ký và storage bất biến.
- [ ] Query, dashboard và export có server-side tenant/role/permission checks và audit riêng khi cần.
- [ ] Retention/TTL/legal hold/backup/archive/restore được kiểm chứng với dữ liệu thử và phiên bản schema.
- [ ] Đã kiểm thử pipeline outage, PDP/IdP outage, DB conflict, worker crash, network timeout và failover.
- [ ] Các outcome external/pending được đối soát; không đoán success từ HTTP 200/202 hoặc worker exit code.
- [ ] Có security metrics cho audit gap, ingestion lag, outbox backlog, invalid schema, integrity failure và access violations.
- [ ] Có runbook xử lý missing events, quyền điều tra, bảo vệ chứng cứ và quy tắc backfill minh bạch.
- [ ] Rollout/mixed-version/rollback giữ cùng security floor và không phục sinh quyền/session/key đã thu hồi.
- [ ] Có chủ sở hữu, tiêu chí Go/No-Go, báo cáo evidence và giới hạn của kiểm thử; Step 6 có thể review chuyên môn sâu hơn.

## Ghi nhớ

**Kiểm tra auditability là chứng minh hệ thống có thể giải thích hành động bảo mật bằng bằng chứng đủ, đúng và được bảo vệ**, chứ không phải kiểm tra có bao nhiêu dòng log. Để kiểm chứng, phải đối chiếu **nguồn commit thật với event**, xác minh actor và quyền theo trust boundary, phân biệt attempt/decision/commit/completion, bảo vệ bằng chứng khỏi chỉnh sửa và rò dữ liệu, rồi thử lỗi, retry, khôi phục và quyền truy vấn. Một kiến trúc an toàn không chỉ **từ chối hành động trái phép** mà còn phải **phát hiện khi khả năng kiểm toán bị suy giảm**, giữ lại dấu vết có căn cứ và cho phép người có thẩm quyền điều tra mà không mở thêm một bề mặt tấn công.
