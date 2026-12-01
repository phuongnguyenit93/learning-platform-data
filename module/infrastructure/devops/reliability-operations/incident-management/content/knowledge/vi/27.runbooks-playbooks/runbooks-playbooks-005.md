# Ghi điều kiện dừng, điểm chuyển cấp và phương án hoàn nguyên

Runbook và playbook chỉ hữu ích khi người trực biết khi nào tiếp tục, khi nào phải dừng, lúc nào cần gọi người có thẩm quyền và cách đưa hệ thống về trạng thái an toàn. Một lệnh có thể chạy thành công về mặt kỹ thuật nhưng làm tăng lỗi, mất dữ liệu hoặc mở rộng blast radius. Một thao tác hoàn nguyên có thể khôi phục binary nhưng không đảo được database migration hay giao dịch đã gửi tới nhà cung cấp bên ngoài. Vì vậy, runbook phải mô tả các decision gate có thể kiểm chứng, không chỉ liệt kê các bước thực hiện.

Bài thuộc chương **Runbook và playbook** của module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn ghi rõ điều kiện dừng, điểm chuyển cấp và phương án hoàn nguyên trong runbook/playbook ứng cứu. Nội dung bao gồm trigger và threshold; preconditions; stop/abort conditions; escalation matrix; quyền quyết định và dual control; rollback, restore và compensating action; checkpoints/validation; xử lý khi hoàn nguyên thất bại; an toàn lệnh; decision log; kiểm thử runbook và chỉ số đánh giá.

> **Nguyên tắc:** Mỗi hành động quan trọng phải có điều kiện bắt đầu, điều kiện tiếp tục, điều kiện dừng, người quyết định, cách xác minh và phương án nếu kết quả không như dự kiến. Khi không chắc trạng thái dữ liệu, quyền hạn hoặc phạm vi tác động, dừng ở checkpoint an toàn và chuyển cấp. Không tiếp tục chỉ vì runbook còn bước tiếp theo.

Các ngưỡng, thời gian, vai trò và ví dụ trong bài là minh họa đào tạo. Hãy dùng severity matrix, change policy, risk appetite, SLO, data recovery policy và quyền phê duyệt thực tế của tổ chức. Không sao chép ngưỡng mẫu thành production threshold khi chưa được owner phê duyệt và kiểm thử.

## 1. Vì sao runbook cần stop conditions và decision gates?

Một checklist thuần túy thường giả định mọi bước đều thành công và môi trường luôn giống nhau. Trong incident thật, điều kiện có thể thay đổi giữa hai bước: dependency vừa phục hồi, queue đã phát sinh backlog mới, traffic chuyển vùng, schema đã thay đổi hoặc người trực phát hiện dữ liệu không nhất quán.

Stop conditions bảo vệ hệ thống khỏi tiếp tục thao tác trong điều kiện không còn an toàn. Escalation points chuyển quyết định tới đúng người khi vượt quyền hạn, rủi ro hoặc chuyên môn của người trực. Reversal plan giúp giảm thiểu hậu quả khi thay đổi không đạt, nhưng phải tính tới side effect và tính đảo ngược thực tế.

Một runbook trưởng thành trả lời:

- Điều kiện nào cho phép bắt đầu?
- Bằng chứng nào phải kiểm tra trước khi hành động?
- Điều kiện nào cho phép tiếp tục sang bước tiếp theo?
- Điều kiện nào bắt buộc dừng hoặc abort?
- Ai được quyền quyết định tiếp tục, dừng, rollback hoặc chấp nhận rủi ro?
- Khi nào phải chuyển cấp và chuyển cho vai trò nào?
- Hành động nào có thể đảo ngược, hành động nào cần compensation/restore?
- Làm sao xác nhận kết quả và phát hiện side effect?
- Nếu không thể hoàn nguyên, trạng thái an toàn tiếp theo là gì?

## 2. Phân biệt stop, pause, abort, rollback và escalate

| Hành động | Ý nghĩa | Ví dụ |
|---|---|---|
| **Pause** | Tạm ngừng để thu thập bằng chứng hoặc chờ điều kiện | Dừng rollout ở canary |
| **Stop** | Không thực hiện bước tiếp theo; giữ trạng thái hiện tại an toàn | Ngừng mở rộng traffic |
| **Abort** | Hủy một quy trình đang chạy theo cách có kiểm soát | Hủy migration trước destructive phase |
| **Rollback** | Đưa code/config/resource về trạng thái trước đó khi tương thích | Revert application release |
| **Compensate** | Thực hiện hành động nghiệp vụ để sửa side effect không thể undo trực tiếp | Hoàn tiền hoặc điều chỉnh ledger |
| **Restore** | Khôi phục dữ liệu/resource từ backup hoặc snapshot | Restore database theo recovery plan |
| **Escalate** | Chuyển quyết định hoặc xử lý lên role/authority phù hợp | Gọi IC, service owner hoặc security lead |

Stop không tự động có nghĩa rollback. Khi chưa hiểu trạng thái dữ liệu, dừng thao tác có thể an toàn hơn việc cố đưa hệ thống về trạng thái cũ. Escalate cũng không có nghĩa chuyển hết trách nhiệm; người đang thao tác vẫn phải giữ hệ thống ở trạng thái an toàn và ghi nhận context cho người nhận.

## 3. Mô hình decision gate cho một thao tác rủi ro

Mỗi thao tác nên đi qua các cổng sau:

1. **Intent gate:** mục tiêu và phạm vi của thao tác có rõ không?
2. **Authority gate:** người thực hiện và người phê duyệt có đúng quyền không?
3. **Precondition gate:** dependency, data state, backup, target và access đã sẵn sàng chưa?
4. **Execution gate:** có thể giới hạn blast radius và dừng giữa chừng không?
5. **Validation gate:** kết quả kỹ thuật, nghiệp vụ và dữ liệu có đạt không?
6. **Exit gate:** tiếp tục, mở rộng, rollback, compensate hay giữ degraded mode?
7. **Handoff gate:** owner, residual risk, expiry và next review đã được xác nhận chưa?

Nếu một gate không đạt, runbook phải nói rõ hành động: pause, stop, escalate, chuyển phương án hoặc kết thúc an toàn. Không dùng một điều kiện mơ hồ như “nếu có vấn đề thì liên hệ quản lý”.

## 4. Viết preconditions trước khi thực hiện

Preconditions là những điều kiện phải đúng trước khi chạy thao tác. Ví dụ:

- Incident ID, service, environment, region và change reference đã được xác minh;
- Người thực hiện có role và quyền đúng scope;
- Approval đã được ghi nhận khi policy yêu cầu;
- Artifact/config target đúng checksum/version;
- Backup/snapshot hoặc recovery point đủ mới và có thể đọc;
- Schema/data compatibility đã được kiểm tra;
- Target pool/region có capacity;
- In-flight requests, workers và queue được xử lý;
- Dashboard/alert đủ freshness để đánh giá;
- Có owner theo dõi và kênh escalation;
- Có stop condition và reversal/compensation path.

Một precondition cần cách xác minh. Ví dụ “backup exists” chưa đủ; phải kiểm tra timestamp, integrity, restore test và RPO/RTO phù hợp.

## 5. Viết điều kiện tiếp tục và checkpoint

Không chỉ mô tả điều kiện dừng. Runbook cũng phải định nghĩa khi nào được tiếp tục.

Checkpoint có thể yêu cầu:

- Health check và critical journey pass;
- Error/latency/saturation trong ngưỡng đã duyệt;
- Queue age/backlog không tăng ngoài giới hạn;
- Data integrity/reconciliation không có mismatch mới;
- Dependency và target capacity khỏe;
- Không có security/privacy alert chưa xử lý;
- Change state và runtime version khớp;
- Người có thẩm quyền xác nhận nếu bước tiếp theo có risk cao.

Mỗi checkpoint cần ghi thời điểm, metric/source, phạm vi và người xác nhận. Không chuyển bước chỉ vì một health endpoint trả 200.

## 6. Thiết kế stop conditions có thể đo được

Một stop condition tốt mô tả bốn phần:

1. **Signal:** metric, event hoặc observation nào được theo dõi;
2. **Threshold/logic:** điều kiện cụ thể nào kích hoạt dừng;
3. **Scope/window:** phạm vi và thời gian đánh giá;
4. **Action/owner:** dừng gì, ai được gọi, trạng thái an toàn tiếp theo.

Ví dụ minh họa:

| Signal | Điều kiện dừng | Hành động |
|---|---|---|
| Error ratio | Vượt guardrail trong cửa sổ đã định | Pause rollout, giữ canary scope |
| p99 latency | Vượt budget và tiếp tục tăng | Stop traffic expansion, kiểm tra dependency |
| Data mismatch | Có mismatch mới sau migration | Stop writes/replay, gọi data owner |
| Queue age | Backlog vượt capacity/age limit | Dừng producer hoặc load shed theo policy |
| Payment outcome | Không xác định được giao dịch đã capture hay chưa | Stop retry, chuyển reconciliation |
| Security signal | Phát hiện unauthorized access/exposure | Cô lập theo security playbook, preserve evidence |
| Target capacity | Pool nhận traffic không đủ headroom | Không chuyển thêm traffic |
| Telemetry freshness | Dashboard/collector stale | Không dùng số liệu đó để promote/recover |

Threshold phải theo SLO/risk policy và được test. Nếu threshold không thể đo tự động, mô tả cách kiểm tra thủ công và người xác nhận.

## 7. Điều kiện dừng khẩn cấp và stop-work authority

Bất kỳ responder nào phát hiện nguy cơ rõ ràng về data loss, security exposure, unsafe command, wrong environment hoặc blast radius tăng cần có cách yêu cầu stop-work ngay. Runbook nên chỉ rõ:

- Ai có quyền dừng một thao tác;
- Cách phát tín hiệu stop trong bridge/channel;
- Cách đưa job/rollout về trạng thái pause an toàn;
- Ai chịu trách nhiệm giữ state và bảo toàn evidence;
- Ai có thẩm quyền quyết định tiếp tục hoặc chuyển phương án;
- Khi nào cần dual control hoặc specialist review.

Stop-work không phải là quyết định cuối cùng về incident. Nó là cơ chế ngăn tác động tiếp tục trong khi người có thẩm quyền đánh giá.

## 8. Phân loại stop conditions theo failure domain

### 8.1. Application/release

Dừng rollout nếu error rate, latency, crash, business rejection hoặc critical journey xấu hơn baseline theo guardrail; version không đồng nhất; canary không đại diện; hoặc telemetry thiếu.

### 8.2. Database/data

Dừng migration, replay hoặc restore nếu checksum/mapping mismatch, replication lag vượt policy, transaction state không rõ, backup integrity fail hoặc schema không tương thích với consumer đang chạy.

### 8.3. Infrastructure/network

Dừng traffic shift nếu target thiếu capacity, routing convergence không đạt, health của zone/region không ổn định hoặc có dấu hiệu split-brain.

### 8.4. Security/privacy

Dừng thao tác và chuyển cấp theo security playbook khi phát hiện credential compromise, access bất thường, data exposure, audit gap hoặc hành động có thể phá hủy evidence.

### 8.5. Operational safety

Dừng nếu operator không xác định được target, command sẽ tác động rộng hơn scope, approval thiếu, runbook version sai hoặc không có người theo dõi hậu quả.

## 9. Escalation points và ma trận chuyển cấp

### 9.1. Chuyển cấp theo loại quyết định

| Trigger | Vai trò cần gọi | Quyết định cần hỗ trợ |
|---|---|---|
| Severity/scope vượt ngưỡng | Incident Commander / duty manager | Severity, staffing, coordination |
| Root cause/dependency ngoài phạm vi team | Service owner / technical lead | Architecture, dependency action |
| Data integrity hoặc restore risk | Data owner / DBA / recovery lead | Stop writes, restore, reconciliation |
| Security/privacy indicator | Security incident lead / privacy | Containment, evidence, notification |
| Customer/business impact lớn | Business owner / communications | Workaround, customer messaging |
| Change vượt quyền hoặc destructive | Change approver / platform owner | Approval, rollback, maintenance |
| Risk acceptance vượt appetite | Risk authority / accountable executive | Chấp nhận, giảm thiểu hoặc từ chối risk |
| Handoff không đạt | Service owner / operations manager | Ownership, staffing, readiness |

Tên role và escalation path phải lấy từ on-call/service catalog đã được xác minh. Không dùng tên cá nhân hard-code nếu rotation có thể thay đổi.

### 9.2. Chuyển cấp theo thời gian

Ngoài trigger theo signal, có thể có time-based escalation khi:

- Không acknowledge trong thời hạn policy;
- Không có owner cho action quan trọng;
- Mitigation không đạt sau số lần thử đã định;
- Incident không có tiến triển qua checkpoint;
- Risk review hoặc expiry bị quá hạn;
- Không có approval cho bước critical.

Không chờ hết timer nếu đã có trigger khẩn cấp. Timer là backstop, không phải lý do trì hoãn escalation.

### 9.3. Nội dung escalation handoff

Một escalation message nên có incident ID/severity/state; signal và threshold đã chạm; thời điểm/phạm vi; thao tác đang dừng; điều đã thử và kết quả; data/security concern; quyết định cần người nhận đưa ra; owner đang giữ state; next checkpoint.

## 10. Phân biệt escalation kỹ thuật và escalation quyền hạn

Có hai lý do khác nhau để chuyển cấp:

- **Technical escalation:** cần chuyên môn, quyền truy cập hoặc hiểu biết về dependency/domain;
- **Authority escalation:** quyết định vượt quyền của người trực, ví dụ chấp nhận risk, restore dữ liệu, thông báo khách hàng hoặc thay đổi production ngoài change window.

Một người có chuyên môn cao không mặc nhiên có quyền chấp nhận business/security risk. Runbook phải nêu cả specialist và decision authority.

## 11. Approval, dual control và break-glass

### 11.1. Khi nào cần approval?

Tổ chức thường yêu cầu approval cho thao tác có thể gây mất dữ liệu, ảnh hưởng nhiều tenant/region, thay đổi access/security, restore backup, chuyển write ownership, xóa/replay queue hoặc thay đổi routing diện rộng. Danh sách cụ thể phải theo policy.

### 11.2. Dual control

Với thao tác rủi ro cao, người thực hiện và người xác nhận nên tách biệt. Người thứ hai kiểm tra target, scope, command, preconditions và rollback plan trước khi execute. Không dùng dual control hình thức bằng cách chỉ thêm người vào chat mà không có read-back.

### 11.3. Break-glass

Nếu cần vượt quy trình thông thường để bảo vệ dịch vụ, dùng break-glass theo policy: identity riêng, lý do, scope, expiry, audit, notification và post-action review. Không chia sẻ tài khoản hoặc secret chung.

## 12. Phương án hoàn nguyên: rollback, restore và compensation

| Phương án | Dùng khi | Giới hạn |
|---|---|---|
| **Rollback** | Đưa code/config/routing về trạng thái trước | Có thể không đảo side effect hoặc data migration |
| **Restore** | Khôi phục data/resource từ snapshot/backup | Có thể mất dữ liệu sau recovery point, cần reconcile |
| **Compensating action** | Sửa hậu quả nghiệp vụ không thể undo | Cần idempotency, approval và audit |
| **Forward fix** | Sửa lỗi trên version hiện tại | Cần test, rollout và rollback plan mới |
| **Contain/degrade** | Giữ trạng thái an toàn trong khi chưa thể reverse | Chức năng có thể bị giới hạn |

Runbook cần chỉ rõ phương án nào áp dụng cho loại thay đổi và data state cụ thể. Không ghi “rollback” chung chung cho database, payment và distributed workflow.

## 13. Xác định rollback preconditions

Trước khi hoàn nguyên, xác minh:

- Target version/config đúng và còn khả dụng;
- Old/new schema tương thích;
- State đã ghi có thể đọc bởi target;
- In-flight request/job đã drain hoặc có thể resume an toàn;
- External side effects đã được xác định;
- Queue/replay không tạo duplicate;
- Capacity và dependency đủ để nhận traffic;
- Snapshot/backup đã kiểm tra nếu restore;
- Approval và operator đúng quyền;
- Validation và stop conditions sẵn sàng.

Nếu precondition không đạt, dừng rollback và chuyển sang forward fix, isolation, compensation hoặc specialist review.

## 14. Rollback không an toàn: cách xử lý thay thế

Ví dụ các trường hợp không thể undo trực tiếp:

- Database migration đã xóa hoặc chuyển đổi dữ liệu;
- Payment provider đã nhận capture/refund;
- Event đã phát ra consumer bên ngoài;
- Email/SMS/notification đã gửi;
- Credential đã bị lộ hoặc đã rotate;
- Traffic đã ghi vào hai vùng có consistency khác nhau.

Cách xử lý có thể là forward fix, reconciliation, compensating transaction, restore tới recovery point có kiểm soát, hoặc giữ degraded/read-only mode. Ghi rõ data gap, duplicate risk và người chấp nhận hậu quả.

## 15. Checkpoint và validation sau hoàn nguyên

Validation cần kiểm tra nhiều lớp:

1. **Technical:** process/instance/version/config đúng;
2. **Service:** health, error, latency, saturation;
3. **Journey:** user workflow quan trọng hoạt động;
4. **Data:** integrity, reconciliation, duplicate/missing records;
5. **Dependency:** downstream/provider và queue ổn định;
6. **Security:** access, audit và control không bị vô hiệu;
7. **Operational:** alert, paging, runbook và ownership hoạt động.

Định nghĩa stability window theo policy. Một lần health check xanh không chứng minh hệ thống đã ổn định. Nếu validation fail, dừng mở rộng, giữ scope an toàn và chuyển cấp.

## 16. Điều kiện dừng sau khi rollback

Rollback cũng có thể thất bại. Dừng hoặc không tiếp tục mở traffic nếu:

- Error/latency xấu hơn;
- Data mismatch xuất hiện;
- Version/schema compatibility không đúng;
- Queue replay tạo duplicate;
- Target pool thiếu capacity;
- Routing không hội tụ;
- Security control bị mất;
- Telemetry không đủ để xác minh;
- Operator không thể xác định state hiện tại.

Runbook cần mô tả trạng thái an toàn kế tiếp: giữ traffic giới hạn, read-only, isolate dependency, pause workers, stop writes hoặc chuyển incident sang recovery specialist. Không thử rollback lặp đi lặp lại nếu mỗi lần có thể tạo thêm side effect.

## 17. Thiết kế command step an toàn

Mỗi command/action trong runbook nên có:

- Mục tiêu và tác động;
- Environment/account/cluster/project;
- Resource selector cụ thể;
- Read-only precheck;
- Expected output;
- Approval reference;
- Execute step;
- Postcheck;
- Stop condition;
- Undo/compensation path;
- Audit record.

Ưu tiên dry-run/plan/read-only query trước mutation. Dùng explicit target thay vì wildcard; tránh command phụ thuộc current context không được xác minh. Không đưa secret vào command history, output hoặc incident chat.

### 17.1. Tách precheck và mutation

Ví dụ trình tự khái niệm:

```text
1. Read current deployment and target scope.
2. Verify environment, service, region and artifact digest.
3. Verify schema compatibility and in-flight work.
4. Obtain required approval.
5. Apply change to the smallest safe cohort.
6. Read back actual runtime state.
7. Validate service, journey and data guardrails.
8. Promote, stop or reverse according to the decision gate.
```

Đây là trình tự huấn luyện, không phải command production. Runbook thật cần command syntax và permission theo nền tảng cụ thể.

## 18. Decision log và audit trail

Mỗi decision gate quan trọng nên ghi:

- Incident/change/runbook ID và version;
- Decision ID, timestamp/timezone;
- Signal, threshold và evidence reference;
- Scope và current state;
- Options được xem xét;
- Quyết định: continue, pause, stop, abort, rollback, compensate hoặc escalate;
- Decision owner/approver;
- Operator;
- Expected outcome và stop condition;
- Validation result;
- Residual risk và next checkpoint.

Ghi cả quyết định không thực hiện rollback và lý do. Điều này giúp postmortem hiểu tại sao đội chọn forward fix hoặc containment.

## 19. Ví dụ stop/escalation/rollback policy

YAML minh họa:

```yaml
runbook_id: RB-DEPLOY-042
version: 3
service: checkout-api
environment: production

preconditions:
  - "Incident/change reference is valid"
  - "Target artifact digest is verified"
  - "Previous version is schema-compatible"
  - "Receiving pool has sufficient capacity"
  - "Approver and operator are identified"

checkpoints:
  canary:
    scope: "approved canary cohort"
    observe:
      - "HTTP error ratio"
      - "p99 latency"
      - "synthetic checkout"
      - "payment reconciliation"
    promote_only_if: "all approved guardrails pass"

stop_conditions:
  - signal: "data_integrity_mismatch"
    action: "STOP_WRITES_AND_ESCALATE_TO_DATA_OWNER"
  - signal: "security_exposure"
    action: "ISOLATE_AND_TRIGGER_SECURITY_PLAYBOOK"
  - signal: "telemetry_stale"
    action: "PAUSE_PROMOTION_AND_RESTORE_OBSERVABILITY"

escalation:
  - trigger: "decision_exceeds_operator_authority"
    route: "incident_commander"
  - trigger: "data_restore_or_reconciliation_required"
    route: "data_recovery_lead"

reversal:
  strategy: "application_rollback_if_compatible"
  otherwise: "forward_fix_or_compensating_action"
  owner: "service-owner"
  approval_required: true

audit:
  record_decision: true
  preserve_command_output_reference: true
  record_actor_and_approver: true
```

Các signal, route và action trong YAML là ví dụ. Cấu hình thật cần schema validation, severity mapping, owner, threshold, approval, timeout và test cases.

## 20. Mẫu decision record

```markdown
# Decision Record — INC-EXAMPLE-042

- Decision ID:
- Runbook ID/version:
- Incident severity/state:
- Service/environment/region:
- Timestamp/timezone:
- Decision owner:
- Operator:
- Approver/reference:

## Signal and evidence
- Trigger:
- Threshold/window:
- Evidence links:
- Data/security considerations:

## Decision
- Continue / Pause / Stop / Abort / Rollback / Compensate / Escalate:
- Scope:
- Rationale:
- Preconditions verified:
- Expected outcome:
- Stop conditions:

## Validation
- Technical:
- User journey:
- Data integrity:
- Dependency:
- Security:
- Result:

## Follow-up
- Residual risk:
- Owner:
- Next checkpoint:
- Handoff/escalation:
```

## 21. Kiểm thử runbook và playbook

### 21.1. Tabletop

Đọc tình huống và yêu cầu responder chỉ ra trigger, preconditions, stop condition, escalation route, authority và reversal plan. Đánh giá khả năng tìm thông tin, không chỉ nhớ tên bước.

### 21.2. Simulation

Dùng sandbox hoặc staging để thử lệnh, expected output, timeout, partial success, rollback và validation. Kiểm tra command nhắm đúng environment và không tác động tài nguyên ngoài scope.

### 21.3. Game day/failure injection

Thử dependency timeout, queue full, stale telemetry, schema incompatibility, capacity shortage, credential expiry, failed rollback và approval service unavailable. Ghi nhận responder có dừng đúng lúc và chuyển cấp đúng người không.

### 21.4. Review sau thay đổi

Khi architecture, API, permission, threshold hoặc on-call rotation thay đổi, review runbook. Gắn owner, version, last tested date và next review. Runbook cũ có command sai nguy hiểm hơn không có command.

## 22. Chỉ số chất lượng stop conditions và escalation

| Metric | Ý nghĩa | Cách dùng |
|---|---|---|
| **Stop-condition coverage** | Tỷ lệ thao tác rủi ro có stop conditions cụ thể | Phân theo change/runbook class |
| **Precondition pass rate** | Tỷ lệ precheck đạt trước execute | Phân loại fail reason |
| **Unsafe continuation findings** | Số lần tiếp tục dù guardrail không đạt | Review hệ thống và usability |
| **Escalation latency** | Từ trigger tới khi đúng authority nhận việc | Theo role/incident severity |
| **Rollback decision time** | Từ evidence tới quyết định | Tách decision và execution |
| **Reversal success rate** | Tỷ lệ rollback/compensation đạt validation | Không chỉ command exit code |
| **Runbook test coverage** | Tỷ lệ runbook được tabletop/simulation/game day | Theo risk |
| **Stale runbook rate** | Runbook quá hạn review hoặc command mismatch | Theo owner/service |
| **Decision audit completeness** | Tỷ lệ decision có actor, evidence, approver và outcome | Hỗ trợ postmortem |
| **Repeat failure due to missing guardrail** | Incident tái diễn vì thiếu stop/escalation condition | Ưu tiên cải tiến |

Không tối ưu bằng cách tăng số lần rollback hoặc dừng thao tác. Mục tiêu là dừng đúng lúc, chuyển cấp đúng người và phục hồi an toàn.

## 23. Tám tình huống luyện tập

### Tình huống A — Canary vượt error guardrail

**Quan sát:** Error ratio tăng vượt threshold sau khi mở cohort tiếp theo.

**Xử lý:** Pause rollout, giữ cohort hiện tại, ghi signal/window/evidence, gọi rollout owner và IC theo policy. Chỉ rollback khi preconditions và compatibility đạt.

### Tình huống B — Migration phát hiện data mismatch

**Quan sát:** Checksum/reconciliation phát hiện record không khớp.

**Xử lý:** Stop migration/write path theo runbook, preserve logs/snapshot, gọi data recovery lead. Không chạy reverse migration tự động.

### Tình huống C — Người trực không có quyền quyết định restore

**Quan sát:** Backup cần restore nhưng thao tác vượt quyền operator.

**Xử lý:** Giữ trạng thái an toàn, escalate tới data owner/authority, chuẩn bị recovery point và impact analysis; không mượn tài khoản.

### Tình huống D — Rollback application làm lỗi tăng

**Quan sát:** Phiên bản cũ không tương thích schema mới.

**Xử lý:** Stop rollback tiếp, cô lập traffic, xác minh state, chuyển forward fix/compatibility/compensation; cập nhật decision log.

### Tình huống E — Payment outcome uncertain

**Quan sát:** Provider timeout và retry có thể tạo capture trùng.

**Xử lý:** Stop retry, giữ giao dịch uncertain, chạy reconciliation theo payment playbook và chuyển cấp data/business owner.

### Tình huống F — Telemetry stale trong lúc promote

**Quan sát:** Dashboard không ingest dữ liệu mới nhưng biểu đồ phẳng.

**Xử lý:** Pause promotion, khôi phục observability hoặc dùng nguồn độc lập đã xác minh; không coi graph phẳng là pass.

### Tình huống G — Security alert xuất hiện trong thao tác khẩn cấp

**Quan sát:** Credential dùng cho rollback có dấu hiệu bị lộ.

**Xử lý:** Stop thao tác dùng credential, kích hoạt security playbook, preserve evidence và dùng identity break-glass được phê duyệt nếu cần.

### Tình huống H — Không có approver tại thời điểm hết change window

**Quan sát:** Operator muốn tiếp tục vì đã chuẩn bị xong nhưng approval chưa có.

**Xử lý:** Dừng tại approval gate, giữ hệ thống hiện tại, escalate theo authority path. Không suy diễn im lặng là đồng ý.

## 24. Diễn tập và postmortem

### 24.1. Sáu bài tabletop

**Bài tập A — Rollout guardrail.** Nhóm xác định ngưỡng, stop action, escalation và điều kiện resume.

**Bài tập B — Data migration không reversible.** Nhóm phân biệt rollback, restore và compensation; chỉ ra preconditions và authority.

**Bài tập C — Dependency failure lan rộng.** Nhóm chọn isolation/degradation, stop condition và escalation owner.

**Bài tập D — Break-glass operation.** Nhóm kiểm tra identity, approval, audit, expiry và post-action review.

**Bài tập E — Rollback validation fail.** Nhóm quyết định giữ scope, forward fix hoặc chuyển recovery specialist mà không thử đi thử lại.

**Bài tập F — Runbook stale.** Nhóm phát hiện command/target không còn đúng, dừng và mở quy trình cập nhật/approval.

### 24.2. Câu hỏi postmortem

- Runbook có preconditions và cách xác minh rõ?
- Stop conditions có measurable signal, threshold, scope và action?
- Người trực có stop-work authority?
- Escalation path có role/on-call đúng và response time phù hợp?
- Technical escalation và authority escalation có phân biệt?
- Approval/dual control có thực chất?
- Rollback có kiểm tra schema, data và external side effects?
- Restore/compensation có RPO/RTO và audit?
- Checkpoint có kiểm tra business/data/security cùng health?
- Decision log có evidence, owner, approver và outcome?
- Runbook đã được test với failure injection/game day?
- Có action owner và deadline để sửa gap?

Hành động cải tiến nên có owner, deadline và tiêu chí nghiệm thu: stop-condition catalog, escalation matrix, approval map, rollback compatibility tests, safe-command templates, decision record, runbook versioning và game day. Tập trung cải thiện hệ thống và guardrails, không quy lỗi cho cá nhân.

## 25. Checklist cho mỗi runbook/playbook

- [ ] Mục tiêu, scope, service, environment và owner rõ.
- [ ] Runbook version, last tested date và source policy được ghi.
- [ ] Preconditions có cách xác minh và expected result.
- [ ] Trigger có signal, threshold, window và scope.
- [ ] Continue conditions/checkpoints được định nghĩa.
- [ ] Stop/pause/abort conditions có action và owner.
- [ ] Stop-work authority và cách phát tín hiệu rõ.
- [ ] Escalation matrix có trigger, role, route và decision needed.
- [ ] Technical escalation tách khỏi authority/risk escalation.
- [ ] Approval và dual control theo risk class.
- [ ] Break-glass có identity, reason, scope, expiry và audit.
- [ ] Rollback/restore/compensation/forward fix được phân biệt.
- [ ] Reversal preconditions gồm schema, data, side effects và capacity.
- [ ] Stop conditions sau reversal và alternate safe state rõ.
- [ ] Command có explicit target, read-only precheck và expected output.
- [ ] Validation kiểm tra technical, journey, data, dependency, security và operations.
- [ ] Decision log ghi evidence, actor, approver và result.
- [ ] Manual fallback và failure handling được mô tả.
- [ ] Runbook đã tabletop/simulation/game day.
- [ ] Threshold, owner, link và command được review khi hệ thống thay đổi.
- [ ] Findings có owner, due date và verification.

**Ghi nhớ:** Runbook tốt không chỉ nói phải làm gì; nó nói rõ khi nào được làm, khi nào phải dừng, ai có quyền quyết định và làm sao biết thao tác đã an toàn. Ghi stop conditions có thể đo, escalation points theo chuyên môn/quyền hạn, và reversal plan tính cả schema, dữ liệu lẫn side effect. Khi precondition hoặc evidence không đạt, giữ trạng thái an toàn, ghi decision và chuyển cấp thay vì tiếp tục theo quán tính.
