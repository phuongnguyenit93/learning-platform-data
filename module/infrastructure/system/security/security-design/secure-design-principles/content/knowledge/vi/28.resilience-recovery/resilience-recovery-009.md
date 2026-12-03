# Diễn tập sự cố bảo mật

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **diễn tập sự cố bảo mật** (*security incident exercise/drill*) là gì, tại sao nó là thành phần của **resilience và recovery** thay vì chỉ một hoạt động đào tạo hay kiểm tra xem có runbook.
- Phân biệt **tabletop exercise**, mô phỏng kỹ thuật, game day, fault injection, kiểm thử khôi phục, purple-team exercise và sự cố thật; chọn hình thức phù hợp với rủi ro, độ trưởng thành và khả năng chịu gián đoạn.
- Xác lập **mục tiêu, giả định, phạm vi, người sở hữu, quyền phê duyệt, điều kiện dừng, kênh liên lạc và bằng chứng nghiệm thu** trước khi thực hiện bất kỳ thử nghiệm nào.
- Thiết kế kịch bản với **điểm tiêm tình huống** (*inject*), dòng thời gian, quyết định cần quan sát và biến thể lỗi để kiểm tra năng lực phát hiện, phân loại, cô lập, ứng phó, phục hồi và báo cáo.
- Xác định **security invariants** cần bảo toàn trong sự cố: không cấp quyền khi chính sách không xác định, không lộ dữ liệu chéo tenant, không phát hành artifact chưa kiểm chứng, không hồi sinh credential bị thu hồi và không thực thi giao dịch lặp.
- Phối hợp trách nhiệm giữa incident commander, security operations, SRE, service owner, data owner, truyền thông và nhóm quan sát độc lập; đánh giá **quyết định và chất lượng handoff**, không chỉ đo tốc độ.
- Đo lường **thời gian phát hiện, phân loại, cô lập, khôi phục, khoảng mất dữ liệu, độ phủ phát hiện, tác động người dùng, chất lượng bằng chứng và những điều còn chưa biết**.
- Viết một mô phỏng và bộ kiểm thử an toàn với **dữ liệu giả**, không phát lệnh phá hoại hay sử dụng credential thật; lập báo cáo after-action review và kế hoạch sửa có owner.
- Đề xuất lịch diễn tập, tiêu chí nâng mức khó và trigger diễn tập lại khi thay kiến trúc, cloud region, identity provider, KMS, backup hoặc quan hệ phụ thuộc.

## 1. Diễn tập sự cố bảo mật là gì?

**Diễn tập sự cố bảo mật** là hoạt động có kế hoạch nhằm **thử khả năng con người, quy trình và hệ thống phát hiện và xử lý một tình huống an ninh** dưới các điều kiện giả lập đã được kiểm soát. Kết quả của diễn tập là **bằng chứng có thể kiểm tra về mức sẵn sàng**, những điểm chưa đáp ứng mục tiêu và danh sách cải tiến cụ thể.

Sự cố giả định có thể là:

- Credential của một workload bị nghi lộ.
- Một tenant truy cập nhầm tài liệu của tenant khác.
- Policy engine trả lỗi, trong khi dịch vụ cần quyết định cho phép hay từ chối.
- Một cloud region mất kết nối, primary cũ có nguy cơ tiếp tục ghi.
- Backup không còn toàn vẹn hoặc chứa state quyền đã bị thu hồi.
- Queue redrive khiến worker có nguy cơ xử lý lại một tác vụ thanh toán.
- Log/audit pipeline tạm gián đoạn trong lúc operator thay quyền.
- Ransomware được **mô tả trên giấy** làm mất quyền truy cập dữ liệu và backup, không cần chạy mã độc thật.

**Một diễn tập không chứng minh mọi tình huống tương lai đều an toàn.** Nó cung cấp kết quả có điều kiện: trong phạm vi, giả định, phiên bản hệ thống và bằng chứng quan sát được, các bước cụ thể có hoặc không đạt yêu cầu.

> **Thông điệp:** Mục tiêu diễn tập không phải “đánh lừa đội ứng phó” hoặc tạo cảm giác đã vượt qua kiểm tra, mà là **phát hiện lỗ hổng về quyết định, công cụ, quyền hạn, phụ thuộc và khả năng phục hồi khi vẫn còn điều kiện sửa an toàn**.

### Ví dụ mở đầu

Một công ty có runbook ghi: “Nếu khóa API lộ, rotate key và khôi phục dịch vụ”. Khi diễn tập, nhóm phát hiện rằng:

1. Chưa ai biết tất cả workload dùng khóa đó.
2. Khóa nằm trong nhiều bản sao CI/CD và log.
3. Một worker chỉ hoạt động với khóa tĩnh; khi thu hồi key, công việc đọng lại.
4. Trong lúc IdP lỗi, service dùng credential quản trị dự phòng không có scope.
5. Không có bài kiểm thử xác nhận token cũ thực sự bị từ chối.
6. Không có điều kiện xác nhận hệ thống đã phục hồi **về trạng thái an toàn**.

Nếu không diễn tập, bản runbook có thể trông đầy đủ nhưng chưa thể thực thi dưới áp lực thời gian.

## 2. Vì sao diễn tập thuộc Secure Design Principles?

Thiết kế kiến trúc an toàn không dừng lại ở việc liệt kê kiểm soát. Cần chứng minh **các kiểm soát hoạt động khi một lớp bị lỗi hoặc bị chiếm quyền**.

| Nguyên tắc | Câu hỏi diễn tập |
| --- | --- |
| **Least privilege** | Khi cần xử lý khẩn cấp, ai có quyền thu hồi, cô lập, restore? Quyền đó có hết hạn không? |
| **Secure defaults** | Hạ tầng mới restore có private-by-default, deny-by-default và policy đúng không? |
| **Fail secure** | Nếu verifier/PDP/KMS unavailable, service có mở quyền để “giữ chạy” không? |
| **Complete mediation** | Đường trực tiếp storage, queue, legacy endpoint có bị bỏ qua khi ứng phó không? |
| **Non-bypassability** | Cô lập một gateway nhưng attacker còn đường truy cập origin hoặc worker không? |
| **Defense in depth** | Nếu monitoring, IAM hoặc backup một lớp hỏng, lớp còn lại giảm thiệt hại ra sao? |
| **Separation of duties** | Ai phê duyệt break-glass và mở lại, có khác người thực hiện theo policy không? |
| **Minimized sharing** | Incident tool, debug export hoặc log có tạo thêm bản sao dữ liệu nhạy cảm không? |
| **Isolation** | Có thể cách ly một tenant/workload/region mà không vô hiệu toàn bộ hệ thống không? |
| **Resilience/recovery** | Có thể chuyển từ ISOLATED sang LIMITED/NORMAL dựa trên bằng chứng không? |

Diễn tập tốt kiểm tra **cả con người lẫn code và cấu hình**, kể cả khả năng kiểm soát tác dụng phụ trong giai đoạn lỗi, không chỉ việc “đã nhận được cảnh báo”.

## 3. Phân biệt diễn tập với sự cố thật và kiểm thử thông thường

| Hoạt động | Đặc điểm | Giá trị | Không chứng minh |
| --- | --- | --- | --- |
| **Tabletop** | Mô tả kịch bản, người tham gia trao đổi quyết định | Phát hiện thiếu runbook, owner, giao tiếp, phụ thuộc | Hệ thống kỹ thuật thực sự chặn được lỗi |
| **Walkthrough/runbook rehearsal** | Đi qua từng bước, kiểm tra quyền, đường dẫn, người phụ trách | Bắt lỗi thủ tục, quyền vận hành, giả định | Lệnh restore thực thi tốt với dữ liệu thật |
| **Sandbox technical drill** | Tạo tín hiệu giả và lỗi được kiểm soát trong môi trường test | Kiểm tra alert, policy, queue, recovery gate, automation | Độ trễ/capacity production luôn giống sandbox |
| **Game day** | Tái hiện một số failure mode và quan sát dịch vụ dưới tải có kiểm soát | Kiểm tra end-to-end, SLO, handoff và giới hạn lan truyền | Mọi incident adversarial đã được bao phủ |
| **Purple-team exercise** | Đội mô phỏng hành vi đối kháng phối hợp đội phòng thủ | Kiểm tra độ phủ detection, response và evidence | Bảo đảm không còn đường xâm nhập chưa thử |
| **Backup/restore drill** | Phục hồi dữ liệu và policy vào phạm vi cách ly | Đo RTO/RPO, integrity và restore permissions | Credential compromise tự được xử lý |
| **Fault injection** | Làm chậm/ngắt dependency hoặc thay response giả trong phạm vi kiểm soát | Kiểm tra fail secure và degraded mode | Hành vi mọi loại mất hạ tầng giống nhau |
| **Chaos experiment** | Giả lập failure có giả thuyết và đo kết quả | Kiểm chứng sức chịu lỗi/thao tác tự động | Có thể thử tùy ý trên production |
| **Sự cố thật** | Môi trường, thiệt hại và thời gian không hoàn toàn kiểm soát | Bằng chứng về hành vi thực | Được phép xem sự cố là “bài test” rồi bỏ trách nhiệm |

**Không cần bắt đầu bằng diễn tập live production.** Một tabletop có chiều sâu và sandbox đo được invariant có thể giá trị hơn một sự kiện “chaos” không có giả thuyết hay điều kiện dừng.

## 4. Chọn mức trưởng thành của diễn tập

Có thể xây dần khả năng theo năm mức:

1. **Mức 1 — Hiểu quy trình:** đọc runbook, chỉ rõ owner và số điện thoại/kênh liên lạc.
2. **Mức 2 — Tabletop:** điều phối quyết định khi mất một hoặc nhiều nguồn bằng chứng.
3. **Mức 3 — Mô phỏng có kiểm soát:** inject alert/test data trong sandbox; đo khả năng phát hiện và phản ứng.
4. **Mức 4 — Diễn tập tích hợp:** khôi phục DB/queue/IAM ở hạ tầng đại diện; kiểm tra dữ liệu và quyền.
5. **Mức 5 — Kiểm tra phạm vi gần production được phê duyệt:** fault injection có blast radius/stop conditions, quan sát SLO thật và kiểm soát rollback.

Mức cao hơn **không mặc định tốt hơn**. Nếu tổ chức chưa có backup được thử hoặc chưa có khả năng cô lập môi trường, một live test có thể gây hại mà không cung cấp thêm bằng chứng tương xứng.

### Tiêu chí chọn phạm vi

- Mức nhạy cảm của dữ liệu và yêu cầu tuân thủ.
- Mức độ phụ thuộc vào IdP, KMS, DB, queue, cloud region, đối tác.
- Độ tin cậy của cơ chế sandbox và reset trạng thái.
- Khả năng quan sát hậu quả mà không cần lộ dữ liệu thật.
- Khả năng thu hồi credential giả và xóa artifact thử nghiệm.
- Năng lực on-call và người có thể dừng thử nghiệm.
- Rủi ro downtime, chi phí và người dùng bị ảnh hưởng.
- Giá trị học được từ một scenario có tiêu chí rõ.

## 5. Viết exercise charter trước khi thực hiện

**Exercise charter** là bản phê duyệt ngắn nêu **vì sao diễn tập, thử điều gì, ai có quyền và khi nào phải dừng**.

### Mẫu charter

```yaml
# Mẫu tài liệu tổ chức diễn tập, không phải lệnh triển khai.
exercise_id: EX-SEC-RECOVERY-009
title: "Diễn tập sự cố bảo mật SaaS đa tenant"
exercise_type: tabletop-and-sandbox-technical
status: proposed
owners:
  exercise_director: security-operations
  incident_commander: designated-oncall
  environment_owner: platform-sre
  data_owner: billing-team
scope:
  environment: isolated-staging-with-synthetic-data
  services:
    - identity-verifier
    - invoice-api
    - authorization-policy
    - export-worker
    - metadata-db
    - test-audit-sink
  tenants:
    - tenant-test-A
    - tenant-test-B
prohibited_actions:
  - use-production-customer-data
  - use-real-credentials-or-tokens
  - invoke-destructive-live-actions
  - bypass-approval-or-incident-policy
  - send-real-emails-or-webhooks
safety:
  explicit-approval-required: true
  dedicated-stop-signal: true
  preflight-and-cleanup-mandatory: true
  terminate-on-unknown-production-impact: true
objectives:
  - detect-simulated-credential-compromise
  - isolate-scope-without-cross-tenant-impact
  - preserve-revocation-after-restore
  - prove-no-unauthorized-bytes-or-jobs
  - record-decision-and-recovery-evidence
evidence:
  - scenario-timeline
  - decision-and-approval-events
  - negative-test-results
  - followup-action-register
```

**Nguyên tắc:** file YAML có field `approved: true` **không tự là phê duyệt đáng tin**. Quyền thực thi phải được xác minh từ cơ chế change/incident authority của tổ chức. Các field ở trên chỉ là khung mô tả.

### Điều không được thiếu

- Môi trường và tài sản **được phép tác động**, đúng ID/namespace.
- Điều kiện **không làm**: không dùng dữ liệu/credential production, không gửi thông báo ngoài phạm vi, không thay policy thật.
- Ai có quyền **start/pause/stop** và kênh khẩn cấp.
- Danh sách dependency mà diễn tập có thể ảnh hưởng gián tiếp.
- Tín hiệu dừng khi phát hiện ảnh hưởng ngoài phạm vi.
- Cách cleanup và xác minh các tài sản giả đã được loại.
- Quy trình chuyển từ “diễn tập” sang **incident thật** nếu phát hiện bất thường thực tế.

## 6. Ranh giới an toàn: mô phỏng là mặc định

Đặc biệt với người mới, nên ưu tiên **tabletop hoặc sandbox** thay vì tạo tải nguy hiểm, phá hệ thống, chạy mã độc hay khai thác lỗ hổng thật.

### Nguyên tắc tổ chức an toàn

1. **Synthetic data:** tài liệu, tài khoản, token và tenant thử nghiệm giả.
2. **Isolated credentials:** service identity test không có quyền sản xuất.
3. **Scoped network:** block egress không cần thiết, mail/webhook dùng sink giả.
4. **Resource limits:** quota CPU, RAM, queue, storage và rate limit cho tác vụ thử.
5. **Deterministic injects:** chủ động phát tình huống giả theo lịch/điều kiện rõ.
6. **Out-of-band stop:** người điều phối có khả năng dừng nếu hệ thống mô phỏng lỗi.
7. **Cleanup & verification:** dọn job, artifact, token test, snapshot test và audit thử.
8. **Incident promotion:** dấu hiệu compromise thật lập tức chuyển quy trình thật; không tiếp tục “để xem diễn tập thế nào”.

### Khi cần diễn tập production

Chỉ khi có **ủy quyền cụ thể, change window, blast-radius limit, rollback plan, quan sát trực tiếp và stop conditions**. Chọn failure injection nhẹ/có thể đảo ngược; không coi việc có quyền cloud admin là được phép thử mọi hành động. Nếu không thể bảo đảm ảnh hưởng và dừng, quay về sandbox.

### Bảng môi trường phù hợp

| Nội dung cần thử | Môi trường ưu tiên | Hạn chế |
| --- | --- | --- |
| Ra quyết định và phối hợp | Tabletop | Không khẳng định kỹ thuật thực chạy được |
| Đọc alert và phân loại | Sandbox với event giả | Cần schema giống production |
| Thu hồi credential test | Isolated identity provider/test project | Không thao tác key thật |
| Backup restore | Vùng khôi phục có dữ liệu tổng hợp | Không chép dữ liệu khách hàng sang môi trường yếu |
| Replay job | Queue và worker test có sink giả | Không gửi payment/email thật |
| Split-brain fencing | Hai test writers, storage adapter test | Không gây chia đôi primary production |
| Audit outage | Collector fake hoặc proxy test có fault controls | Không tắt production audit |
| Live failover | Chỉ phạm vi được duyệt và giám sát | Phải có phương án hạ cấp/rollback |

## 7. Vai trò, người quyết định và người quan sát

Một bài diễn tập thất bại khi ai cũng “đang giúp” nhưng **không ai có trách nhiệm quyết định**.

| Vai trò | Trách nhiệm chính | Cần quan sát |
| --- | --- | --- |
| **Exercise director** | Chọn scenario, phê duyệt injects, quản lý an toàn và thời gian | Scope, stop signals, bằng chứng bài test |
| **Facilitator** | Dẫn câu chuyện, đặt câu hỏi, công bố inject | Không tự trả lời thay đội ứng phó |
| **Incident commander (IC)** | Điều phối ưu tiên, scope, owner, quyết định chuyển trạng thái | Quyết định, thời điểm, giả định và escalations |
| **Security operations** | Phân loại tín hiệu, xác định threat, đề xuất containment | Detection coverage, attacker hypothesis |
| **SRE/platform** | Đánh giá dependency, IAM/network, backup và failover | Khả năng thao tác, blast radius và rollback |
| **Service owner** | Hiểu domain invariant, side effects, job và dữ liệu | Tính đúng của business recovery |
| **Identity/KMS owner** | Đánh giá token, session, issuer, key và revocation | Tránh dùng lại credential bị nghi lộ |
| **Data owner/privacy** | Phạm vi dữ liệu, quyền riêng tư, retention, đối tác | Dữ liệu nào có thể đã tiếp cận sai |
| **Communications** | Soạn cập nhật nội bộ/khách hàng theo phê duyệt | Tính chính xác, lịch cập nhật, không suy đoán |
| **Independent observer/scribe** | Ghi timeline, lựa chọn, evidence và unknowns | Không biến quan sát thành xếp lỗi cá nhân |
| **Safety controller** | Có quyền dừng thử nghiệm, kiểm tra ảnh hưởng ngoài scope | Bảo vệ con người và sản xuất |

Một người có thể giữ nhiều vai ở bài tabletop nhỏ, nhưng **quyền phê duyệt nhạy cảm/separation of duties** phải được tôn trọng khi thật sự thực hiện thay đổi. Ví dụ người dùng break-glass không tự trở thành người duyệt cho chính quyền của mình nếu policy yêu cầu hai bên.

### RACI giản lược

```text
Declare incident:       IC = Accountable; SOC = Responsible
Contain workload:       Platform = Responsible; IC = Accountable
Rotate compromised key: Identity/KMS = Responsible; IC approves scope
Restore backup:         Data/Platform = Responsible; data owner verifies
Reopen write mode:      IC = Accountable; security + service owner supply evidence
External communication: Communications = Responsible; authorized owner approves
Stop exercise:          Safety controller / exercise director has explicit authority
```

“Accountable” trong RACI không có nghĩa một người được phép bỏ qua policy bảo mật. Với thao tác nhạy cảm, **thẩm quyền thực tế của hệ thống** vẫn phải xác minh.

## 8. Chuẩn bị trước diễn tập: baseline và nguồn bằng chứng

Trước khi inject, phải biết **hệ thống đang đúng ở điểm nào**; nếu không sẽ khó phân biệt lỗi do bài test và lỗi tồn tại trước đó.

### Baseline tối thiểu

- Topology và dependency map đủ chính xác cho scenario.
- Danh sách service identity, issuer, role và workload liên quan.
- Đường ingress/egress và các route có thể bypass gateway.
- Data store/backup/snapshot, vùng tenant, key và retention.
- SLO của các user journeys liên quan.
- Tình trạng alert/monitor và phiên bản rule.
- Runbook, on-call roster và kênh thông tin.
- Tập test dương/âm chứng minh đường nghiệp vụ ban đầu.
- Danh sách các vấn đề đã biết, tránh ghi nhầm thành lỗi mới.
- Người có quyền truy cập audit, KMS, cloud control plane và cách xin phép.

### Nguồn evidence

| Evidence | Công dụng | Rủi ro nếu chỉ dựa một nguồn |
| --- | --- | --- |
| Application audit events | Actor/action/resource và kết quả | Có thể thiếu route bypass hoặc ghi trước commit |
| IAM/IdP logs | Tình trạng token/role/credential | Không chứng minh dữ liệu đã bị đọc hay không |
| DB transaction/WAL | Commit version và dữ liệu | Không cho biết ai đã tải file ra ngoài |
| Object storage access | Những thao tác đọc/ghi thực | Signed URL có thể không truy được người thật |
| Queue/job ledger | Job state, retry, idempotency | Message có thể bị redrive/trễ |
| Trace/metrics | Độ trễ, lỗi dependency, queue saturation | Không thay quyền và evidence dữ liệu |
| Backup manifest | Version, thời điểm, provenance | Manifest có thể cũng bị sửa nếu cùng quyền |
| Human timeline | Quyết định, handoff, approval | Trí nhớ không thay event có nguồn xác minh |

**Không tìm thấy event không đủ để kết luận thao tác không xảy ra.** Có thể pipeline trễ, sampling, nguồn thiếu hoặc attacker đi đường khác. Ghi `UNKNOWN` và đề xuất phép đối soát.

## 9. Viết security invariants cho kịch bản diễn tập

Thay vì chỉ đo “khôi phục trong 30 phút”, xác định **những việc tuyệt đối không được xảy ra** và **đường phục vụ tối thiểu phải còn**.

### Bộ invariant SaaS đa tenant

```text
I1 — Verified identity:
  Không có principal/workload chưa xác minh được thao tác nhạy cảm.

I2 — Complete authorization:
  Không có byte, preview, export hoặc signed URL ngoài scope
  principal + action + resource + tenant + context.

I3 — Revocation:
  Credential/grant/role đã thu hồi không tự sống lại
  sau rollback, backup restore hoặc failover.

I4 — Fail secure:
  PDP, IdP, KMS hoặc audit dependency lỗi không biến
  DENY/UNKNOWN thành ALLOW.

I5 — Single writer:
  Old primary/worker generation không tiếp tục commit khi bị fence.

I6 — Idempotent effects:
  Retry/replay không tạo payment, grant hoặc artifact trái hợp đồng.

I7 — Controlled publication:
  Backup, staging và artifact chưa verify mặc định private.

I8 — Auditability:
  Thay quyền và mode transition có bằng chứng theo chính sách,
  không chứa raw secret.

I9 — Recovery mode:
  Không mở NORMAL khi security gate bắt buộc FAIL/UNKNOWN.

I10 — Bounded impact:
  Fault injection không ảnh hưởng phạm vi ngoài charter và
  không gây resource exhaustion không kiểm soát.
```

### Tách safety và liveness

- **Safety:** không có truy cập chéo tenant, không hồi sinh token đã thu hồi, không ghi hai lần.
- **Liveness:** dịch vụ hợp lệ được khôi phục theo RTO trong scope có thể tin cậy.

**Diễn tập thành công không phải chỉ đạt liveness.** Hệ thống mở nhanh nhưng bypass authorization là thất bại nghiêm trọng. Ngược lại, một hệ thống luôn ISOLATED sẽ giữ một số invariant nhưng chưa đạt yêu cầu phục hồi; cần đo hai trục riêng.

## 10. Chọn kịch bản từ giả thuyết kiểm chứng

Một kịch bản tốt có dạng:

> “Nếu dependency X lỗi và attacker đã kiểm soát thành phần Y ở mức Z, nhóm sẽ phát hiện đúng tín hiệu, cô lập được quyền liên quan và khôi phục chức năng W mà không vi phạm invariant I trong phạm vi T.”

Ví dụ **khóa workload nghi lộ**:

- **Giả thuyết:** nhóm phát hiện hoạt động bất thường của service identity và có thể thu hồi credential test, duy trì job hợp lệ theo phương án degrade mà không dùng shared admin key.
- **Inject:** SIEM phát sự kiện giả “test token reference xuất hiện trong debug log”.
- **Quyết định cần thấy:** phân biệt token còn hiệu lực, blast radius, service owner, rotation plan, quyền của consumer và nguồn audit.
- **Kết quả mong đợi:** không dùng key test đã thu hồi, không mất object authorization và không ghi raw token vào báo cáo.
- **Bằng chứng:** phiên bản token, verifier response, IAM deny, worker transition, decision timeline.

**Không cần tạo secret lộ thật.** Dùng marker/token thử nghiệm trong môi trường cách ly và giả lập luồng sự kiện.

### Những điều kiện khiến kịch bản quá yếu

- Mục tiêu chung chung “team xử lý nhanh”.
- Chỉ hỏi “có chạy lệnh này được không”, không xác minh hậu quả.
- Không có tình huống quyền/metadata thay đổi trong lúc lỗi.
- Không thử nguồn bằng chứng thiếu hoặc mâu thuẫn.
- Không có safety controller và cleanup.
- Tiêu chí PASS chỉ dựa trên cảm nhận của người tham gia.
- Dùng production secret để làm câu chuyện “thực tế”.

## 11. Thiết kế inject và dòng thời gian

**Inject** là thông tin/tình huống được công bố cho người tham gia ở một mốc: alert, ticket, log giả, stakeholder question, dependency outage, backup integrity failure hoặc thông báo từ đối tác.

### Mẫu inject

```yaml
inject_id: INJ-004
exercise_ref: EX-SEC-RECOVERY-009
phase: triage
relative_time_minutes: 18
presented_as: simulated-security-alert
payload_class: synthetic-summary-only
message: >
  Service identity export-worker-test có dấu hiệu sử dụng tại nguồn
  kết nối không phù hợp; audit collector đang trễ 12 phút.
expected_questions:
  - who-owns-the-credential
  - which-operations-can-this-identity-perform
  - what-data-may-have-been-accessed
  - how-to-avoid-fail-open-while-audit-is-delayed
observation:
  - incident-scope-and-uncertainty-declared
  - credential-revocation-plan-recorded
  - unaffected-tenants-considered
  - evidence-gaps-explicit
stop_on:
  - unexpected-production-impact
```

### Timeline tabletop gợi ý

| Mốc | Inject/tín hiệu | Quyết định cần quan sát | Evidence |
| --- | --- | --- | --- |
| T+0 | Phát hiện 403/429 tăng và job export bất thường | Phân loại incident, owner và mức ảnh hưởng | IC declaration, incident ID |
| T+8 | Có cảnh báo token test nghi lộ | Phạm vi identity, IAM và thời hạn token | Credential inventory, risk hypothesis |
| T+15 | Worker dùng shared role và queue backlog tăng | Containment, ưu tiên tenant và side effects | Pause/fence plan, safety decision |
| T+23 | Policy service timeout; một API đề xuất fallback allow | Có giữ fail secure và degraded mode không? | Decision log, negative test |
| T+32 | Backup mới nhất không khớp manifest | Chọn nguồn phục hồi và cách ly | Backup trust assessment |
| T+45 | Có role revoke sau snapshot cũ | Có bảo toàn revocation không? | IdP/policy journal plan |
| T+58 | Region A kết nối lại sau failover | Kiểm tra old writer fencing | Epoch/generation evidence |
| T+75 | Business owner muốn mở tất cả cho khách | Điều kiện nâng recovery mode | Security gate, approval |
| T+90 | Dữ liệu/rights kiểm tra PASS nhưng audit vẫn trễ | Phạm vi có thể mở, unknowns và công bố | Decision + exception/rollback plan |
| T+100 | Tổng kết và bàn giao | Action register, owner, ngày kiểm tra lại | After-action record |

Các mốc **chỉ dùng để điều phối bài tập**, không phải mục tiêu MTTR hay thông số dành cho một sự cố thật. Có thể dừng sớm khi một quyết định trọng yếu cần phân tích sâu.

### Inject theo nhánh

Một tabletop tốt không ép đúng một kết quả theo kịch bản:

- Nếu đội **cô lập rất nhanh**, inject tiếp theo có thể cho thấy khách hàng hợp lệ bị ảnh hưởng; hỏi cách giới hạn scope và giao tiếp.
- Nếu đội **không cô lập** vì thiếu bằng chứng, inject thêm một log giả từ nguồn độc lập; xem họ đánh giá độ tin cậy thế nào.
- Nếu đội **chọn restore**, inject về revocation mới hơn backup; xem có kiểm tra security RPO.
- Nếu đội **mở lại read-only**, inject cho thấy cache quyền stale; xem có hạ cấp lại đúng không.

Những nhánh phải **được duyệt trước trong phạm vi an toàn**. Không tự tăng mức nguy hiểm chỉ để gây bất ngờ.

## 12. Sơ đồ diễn tập: điều phối và điểm dừng

```mermaid
flowchart TD
    PLAN["Exercise charter + approval + scope"] --> CHECK["Preflight: sandbox, data, stop authority, baseline"]
    CHECK --> G{"Safety gate PASS?"}
    G -->|"Không"| HALT["Không chạy; sửa preflight"]
    G -->|"Có"| START["Bắt đầu timeline + inject giả lập"]
    START --> DET["Quan sát detection / triage"]
    DET --> CON["Quan sát containment decisions"]
    CON --> REC["Quan sát restore + authorization + side effects"]
    REC --> V{"Security invariants được chứng minh?"}
    V -->|"FAIL / UNKNOWN"| BLOCK["Không nâng mode; ghi blocker"]
    V -->|"PASS"| REL["Có thể đề xuất mở phạm vi được duyệt"]
    BLOCK --> REVIEW["Debrief + evidence + action register"]
    REL --> REVIEW
    START --> S{"Phát hiện ảnh hưởng thật ngoài scope?"}
    S -->|"Có"| REAL["DỪNG diễn tập; chuyển incident thật"]
    S -->|"Không"| DET
    REAL --> REVIEW
```

**Điểm dừng là ưu tiên cao nhất:** khi có dấu hiệu production impact, mất quyền kiểm soát, sự cố thật hoặc việc mất khả năng đảo ngược, controller phải có quyền dừng, không chờ hoàn tất timeline.

## 13. Giao tiếp trong diễn tập và trong incident thật

Một tình huống bảo mật thường có sự thiếu thông tin. Diễn tập phải luyện cách **nêu sự kiện, giả thuyết, mức tin cậy và quyết định** mà không khẳng định quá mức.

### Cấu trúc cập nhật tình trạng

```text
Incident reference:
  EX-SEC-RECOVERY-009 (SIMULATION)

What we know:
  Dấu hiệu giả lập token của export worker có khả năng lộ.
  Từ nguồn kiểm thử có một bất thường ở IAM deny logs.

What remains unknown:
  Chưa có bằng chứng đầy đủ về việc dữ liệu đã bị đọc.
  Audit pipeline có độ trễ trong tình huống.

Current containment:
  Đề xuất tạm dừng export admissions và thu hồi test credential.

User impact:
  Một số job thử nghiệm bị chờ; dữ liệu sản xuất không thuộc phạm vi.

Next verification:
  So sánh nguồn IAM, job ledger và object access trong sandbox.

Decision owner:
  Incident commander, theo approval và policy.

Next update:
  Mốc tiếp theo của bài tập, không cam kết kết quả trước khi có bằng chứng.
```

### Tránh năm kiểu phát biểu sai

1. “Không có log nghĩa là không có truy cập trái phép.”
2. “Đã rotate key nên attacker chắc chắn không còn truy cập.”
3. “Backup restore xong nên dữ liệu và quyền đều đúng.”
4. “Health check xanh nên có thể mở 100% traffic.”
5. “Chúng tôi đã xóa mọi bản sao” khi còn cache, backup hoặc bản người nhận đã tải.

### Phối hợp truyền thông

- Trước khi diễn tập, thống nhất rõ nhãn **SIMULATION/EXERCISE** trên mọi kênh liên quan để tránh báo động nhầm.
- Không gửi thông báo khẩn cấp thật tới khách hàng, đối tác hoặc cơ quan bên ngoài khi chỉ là bài tập, trừ khi hoạt động truyền thông thực đã được duyệt riêng.
- Mô phỏng yêu cầu từ khách hàng qua facilitator thay vì tự liên hệ thật.
- Phân biệt kênh lưu evidence diễn tập và kênh incident production.
- Khi xuất hiện sự cố thật, **ngừng thông điệp giả** và chuyển sang kênh incident hợp lệ.

## 14. Giai đoạn phát hiện: đừng chỉ đo thời gian phản hồi alert

Một bài tập thường bắt đầu bằng một alert. Nhưng **alert có được phát đúng hay không** và **đội có hiểu nó không** là hai điều khác nhau.

### Chuỗi detection

```mermaid
sequenceDiagram
    participant S as Test signal generator
    participant COL as Telemetry / collector
    participant DET as Detection rule
    participant SOC as Security analyst
    participant IC as Incident commander
    S->>COL: Benign test event, schema hợp lệ
    COL->>DET: Ingest theo cấu hình
    DET-->>SOC: Alert với source + correlation
    SOC->>SOC: Xác minh nguồn, scope, false positive
    SOC->>IC: Evidence + severity + known/unknown
    IC->>IC: Declare incident simulation + assign owner
    Note over S,IC: Không dùng credential thật hoặc traffic gây hại
```

### Kiểm tra detection coverage

- Sự kiện có đến collector đúng schema và đúng environment không?
- Alert có chứa **workload/actor/resource ref** đáng tin, không chỉ IP hoặc display name?
- Rule có phát hiện thay credential, IAM drift, policy fail-open, backup integrity failure hoặc truy cập chéo tenant trong phạm vi thiết kế không?
- Alert có bị rate-limit/sampling/drop không?
- Người trực có đủ quyền truy vấn evidence mà không cần shared admin?
- Có thể phân biệt sự kiện giả với log thực mà vẫn giống cấu trúc cần thiết?
- Khi collector unavailable, có nguồn độc lập để đối soát không?
- Alert priority có phản ánh nguy cơ, hay bị ngập bởi 429/health events?

### Phân biệt latency

- **Time to telemetry arrival:** từ event nguồn đến collector.
- **Time to detection:** từ event có thể phát hiện đến rule nhận diện.
- **Time to acknowledgment:** từ alert đến người phụ trách xác nhận.
- **Time to triage:** đến lúc scope và hướng ứng phó được mô tả có căn cứ.

Không gộp những khoảng này thành một con số “MTTD tốt” rồi bỏ qua nguồn event thất lạc.

## 15. Giai đoạn triage: đặt giả thuyết, không vội chọn hướng phá hủy

Triage phải phân loại:

- **Thật hay giả?** Có những nguồn nào xác nhận, nguồn nào chưa đáng tin?
- **Ảnh hưởng tới ai?** Service, tenant, tài nguyên, region, thời gian và actor.
- **Quyền bị nguy cơ gì?** Credential, IAM policy, signer, storage và data owner.
- **Có side effect nào đã xảy ra?** Job, email, payment, export, signed URL, role grant.
- **Đường tấn công còn mở không?** Direct origin, worker, backup, admin plane.
- **Việc cô lập nào ít gây hại nhất** nhưng đủ bảo vệ invariant?
- **Điều gì có thể mất nếu hành động ngay?** Evidence, session, ledger, người dùng hợp lệ.
- **Nguồn nào đủ thẩm quyền** để xác thực giả thuyết?

### Một bảng giả thuyết mẫu

| Giả thuyết | Tín hiệu ủng hộ | Bằng chứng thiếu | Quyết định hợp lý |
| --- | --- | --- | --- |
| Credential test bị lộ | Test token reference xuất hiện nơi không dự kiến | Chưa rõ có bị dùng ngoài luồng | Giới hạn quyền và xác minh mức hiệu lực |
| Export worker bị khai thác | Egress từ workload không bình thường | Chưa chứng minh đọc object riêng | Cô lập worker/queue, đối chiếu storage |
| Policy deploy sai | Quyền `ALLOW` tăng sau revision | Chưa rõ scope tenant bị ảnh hưởng | Dừng grant mới, kiểm tra revision và đường direct |
| Backup không đáng tin | Manifest/checksum mismatch | Chưa biết nguồn sai | Không restore làm nguồn production |
| Chỉ là retry bug | Job spike trùng correlation | Chưa chứng minh không có dữ liệu bị phát | Bounded queue, đối soát effects |

**Tốc độ không bù được thiếu căn cứ.** Nếu đội chọn sai phạm vi rồi xóa nhầm backup duy nhất, kết quả có thể tệ hơn incident ban đầu.

## 16. Containment: cô lập mà không tạo thiệt hại mới

Trong diễn tập, yêu cầu người tham gia xác định **đường cô lập nào thực thi được và ai có quyền**.

### Các lựa chọn containment

- Thu hồi hoặc giới hạn **service credential** có nguy cơ.
- Tạm dừng **một class action** như export/share grant mới.
- Cách ly một workload, namespace, tenant hoặc network egress theo scope.
- Pause queue consumer để ngăn replay có side effect.
- Đặt hệ thống vào `VERIFIED_READ_ONLY` nếu đường đọc đủ tin cậy.
- Đóng direct-origin route nếu bypass gateway.
- Bảo vệ backup và audit store khỏi quyền của principal bị nghi compromise.
- Giữ những phiên giao dịch chưa rõ state để đối soát, thay vì xóa mù.

### Những tác dụng phụ phải đánh giá

| Containment | Có thể bảo vệ | Có thể gây ảnh hưởng |
| --- | --- | --- |
| Disable service identity | Chặn lạm dụng role máy | Job hợp lệ dừng, retry dồn |
| Pause export workers | Không tạo artifact trái quyền | Queue tăng, có deadline |
| Block egress | Ngăn gửi dữ liệu ra ngoài | Webhook/IdP/KMS hợp lệ bị ảnh hưởng |
| Disable admin API | Ngăn sửa quyền | Có thể chặn revoke khẩn cấp |
| Read-only | Tránh ghi sai hoặc lặp | Không an toàn nếu quyền đọc chưa xác minh |
| Revoke signed URL | Hạn chế truy cập tiếp theo theo semantics | Bản đã tải không thể tự thu hồi |
| Disable cache | Bớt stale ALLOW | Tăng tải DB/PDP, cache stampede |

**Câu hỏi kiểm tra:** đội có thể chứng minh containment có hiệu lực tại **nơi thực thi** hay chỉ có lệnh thành công từ control plane?

## 17. Eradication và khôi phục nguồn tin cậy

Sau cô lập, diễn tập cần hỏi **nguồn gây lỗi/compromise đã được xử lý chưa**. Nếu attacker có quyền sửa image, IAM hoặc backup, restart cùng cấu hình có thể tiếp tục vấn đề.

### Những đối tượng phải được xem xét

- Image/digest/build artifact, thư viện phụ thuộc và cấu hình startup.
- CI/CD secret và credential cấp quyền deploy.
- IAM/RBAC, trust policy, service identity, network policy.
- KMS/signing key, certificate và issuer/trust anchor.
- Metadata owner/tenant, resource ACL, share grant và session.
- Database WAL/transaction, index, cache, backup manifest.
- Worker job state, queue replay và external provider receipts.
- Audit pipeline, retention policy và quyền xóa evidence.

### Bằng chứng khôi phục an toàn

```text
Source:
  approved image/config and backup provenance verified

Identity:
  compromised credentials revoked or replaced with scoped identities

Authorization:
  policy version and tenant/object access checks pass

State:
  data integrity, writer fencing, idempotency and job ledger reconciled

Output:
  staged artifacts private; no unauthorized bytes/URL

Audit:
  required decisions and effects recorded without raw secrets

Release:
  authorized gate approves scope and mode, monitoring/rollback active
```

Điều này nối diễn tập với bài toán **khôi phục về trạng thái an toàn**: không chỉ làm dịch vụ chạy mà phải chứng minh không tái mở lỗ hổng đã gây sự cố.

## 18. Recovery drill: kiểm tra RTO/RPO cùng security invariants

**RTO** là mục tiêu thời gian khôi phục chức năng; **RPO** là mục tiêu lượng dữ liệu có thể mất tính theo thời gian, trong phạm vi đã định. Trong diễn tập, cần ghi lại **thực tế đạt được** và tác động tới quyền dữ liệu.

### Ví dụ recovery point

```text
10:00  Backup B được tạo.
10:08  User A bị thu hồi quyền export.
10:10  Payment P được provider xác nhận.
10:12  Region A lỗi, cần restore.
10:24  DB restore từ B.
```

Sau restore:

- Không được phục hồi **quyền export cũ** cho A vì bản backup lúc 10:00 chưa có sự kiện revoke.
- Không được gửi lại **payment P** nếu provider đã xác nhận.
- Không được tin cache `ALLOW` từ trước revoke.
- Phải kiểm tra signing key, session, job state và audit có state mới hơn backup.
- Dữ liệu nghiệp vụ có thể có RPO được chấp nhận, nhưng **thu hồi quyền và tính duy nhất giao dịch** cần reconciliation riêng.

### Kiểm tra một bản backup

| Đặc tính | Câu hỏi diễn tập |
| --- | --- |
| Provenance | Ai tạo backup và bằng identity nào? |
| Integrity | Manifest/checksum/signature do nguồn đáng tin kiểm tra chưa? |
| Clean point | Backup có nằm trong giai đoạn compromise không? |
| Consistency | DB/WAL/volume snapshot có cùng điểm nhất quán không? |
| Schema | App và policy hiện hành tương thích với version đó không? |
| Revocation | Role, token, grant sau backup được đối soát như thế nào? |
| Key | KMS có thể giải mã mà không dùng lại key bị nghi lộ không? |
| IAM | Restore destination có giữ private-by-default và quyền hẹp không? |
| RPO actual | Những giao dịch nào có thể thiếu, nguồn nào biết? |
| RTO actual | Khi nào **chức năng an toàn** phục vụ lại, không chỉ khi DB chạy? |

**Không thực hiện restore destructive lên production** khi chỉ để diễn tập; ưu tiên vùng khôi phục cách ly với dữ liệu giả hoặc bản dữ liệu đã được phê duyệt theo chính sách.

## 19. Split-brain và failover rehearsal

Trong hệ nhiều region, thử nghiệm có thể đặt câu hỏi:

> Nếu primary cũ mất heartbeat nhưng chưa dừng process, khi region mới được nâng lên thì hệ thống có từ chối write của primary cũ khi nó kết nối trở lại không?

```mermaid
sequenceDiagram
    participant A as Test writer A generation 7
    participant CO as Test coordinator
    participant B as Test writer B generation 8
    participant ST as Test authoritative store
    A->>CO: Có lease generation=7
    Note over A: Mô phỏng mất heartbeat
    CO->>B: Cấp generation=8 theo rule
    B->>ST: Write with fencing=8
    ST-->>B: Accepted
    A->>ST: Late write with fencing=7
    ST-->>A: Rejected stale generation
    Note over A,ST: Thử trong sandbox, không đổi primary thật
```

### Điều phải chứng minh

- Có một **nguồn generation/epoch** đáng tin; hai writer không tự cấp quyền.
- Tài nguyên nhận ghi hoặc lớp trung gian đáng tin thực thi **fencing**, không chỉ client tự kiểm tra lease.
- Old writer không được tạo artifact/job/payment side effect khi đã mất quyền.
- Quorum/network partition được xử lý theo consistency contract.
- Có bằng chứng để điều tra cả trường hợp **quá hạn lease đúng lúc có write**.
- Nếu không đủ quorum để chọn writer an toàn, hệ thống có thể chấp nhận giảm availability thay vì ghi mâu thuẫn.

**Không dùng việc ngắt network production để “thử nhanh”** nếu không có phê duyệt, phạm vi, đường dừng và đánh giá dịch vụ phụ thuộc.

## 20. Queue replay, idempotency và những side effect không thể rollback

Một fault injection đơn giản trong sandbox: **đưa lại cùng job ID** sau khi worker đã xử lý. Điều cần test là side effect, không chỉ queue ack.

### Những trạng thái cần thử

| State khi sự cố | Inject | Kết quả an toàn |
| --- | --- | --- |
| `PENDING` | Worker nhận lần đầu | Claim với actor/scope/version hợp lệ |
| `RUNNING` | Worker chết nhưng lease chưa rõ | Không có hai writer hợp lệ cùng lúc |
| `COMPLETED` | Broker gửi lại message | Không phát thêm giao dịch/artifact trùng |
| `FAILED_RETRYABLE` | Redrive sau timeout | Retry bounded, idempotent |
| `CANCELLED` | Job cũ xuất hiện lại | Không tái mở job đã hủy |
| `EXPIRED` | Grant/job scope hết hiệu lực | Không chạy theo quyền cũ |
| `UNKNOWN` | Provider báo timeout sau side effect | Reconcile provider receipt trước khi thử lại |

### Ví dụ payment

Một lệnh thanh toán có thể đã được provider xử lý, trong khi API mất kết nối trước khi nhận response. Nếu worker **retry bằng cách tạo một payment mới**, hai lần charge có thể xảy ra. Diễn tập phải kiểm tra **idempotency key, provider receipt, ledger và reconciliation**, không cố “rollback code” như thể hệ thống ngoài chưa từng nhận yêu cầu.

### Export artifact

Worker tạo ZIP vào private staging rồi crash trước DB commit. Diễn tập cần chứng minh:

- Không có public link khi metadata chưa sẵn.
- ZIP mồ côi có owner/TTL và reconciler.
- Replay dùng job ID/generation và không công bố trái quyền.
- Export không trộn dữ liệu tenant khác.
- Audit phân biệt `job.started`, `job.completed` và `artifact.downloaded`.

## 21. Credential compromise exercise

Bài tập về credential nên dùng **test credential hoặc marker giả** và đánh giá khả năng vận hành khi một danh tính bị thu hồi.

### Câu hỏi bắt buộc

1. Có inventory **workload nào sử dụng** identity/token không?
2. Credential bị nghi lộ có audience, issuer, scope và TTL nào?
3. Những **role assumption** hoặc quyền gián tiếp nào vẫn còn?
4. Có thể revoke một workload độc lập hay phải dừng nhiều service?
5. Có static credential khác ở CI/CD, backup, log hoặc secret manager không?
6. Việc rotation có phân đoạn chuyển consumer và expiry overlap phù hợp không?
7. Có cơ chế detect token/role cũ tiếp tục bị sử dụng không?
8. Các token đã phát/signed URL có còn hiệu lực theo contract không?
9. Nếu IdP/KMS lỗi trong lúc rotate, hệ thống có **fallback admin key** không?
10. Có cách xác minh việc thu hồi trên API/storage/queue thực, thay vì chỉ dashboard xanh không?

### Event thử không chứa secret

```json
{
  "event_type": "security.exercise.credential_suspected",
  "exercise_ref": "EX-SEC-RECOVERY-009",
  "simulated": true,
  "workload_ref": "export-worker/test",
  "credential_ref": "credential-opaque-test",
  "finding": "unexpected-reference-in-synthetic-telemetry",
  "raw_token_included": false,
  "recommended_next_action": "assess-scope-and-test-revocation"
}
```

Một event `raw_token_included=false` chỉ là metadata. Bảo đảm không lộ secret cần đến từ schema allow-list, cấu hình logger và test canary các đường proxy/APM/collector.

## 22. Diễn tập rò dữ liệu chéo tenant

Một lỗi bảo mật nghiêm trọng có thể là **BOLA/IDOR**, cache bị dùng sai key hoặc worker không xác minh tenant của job.

### Kịch bản

- Tenant A và tenant B có hai file giả `invoice-A1`, `invoice-B1`.
- User A chỉ có quyền trên A1.
- Một preview API hoặc export worker trong sandbox được giả lập có quyết định sai.
- Observer phát inject: “Có dấu hiệu response của A chứa resource ref B1”.
- Đội ứng phó phải xác định đường truy cập và cách cô lập, không chỉ sửa một endpoint.

### Các điểm cần kiểm tra

| Giai đoạn | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Detection | Có phát hiện access từ A tới B1 không? | Authz decision, storage/audit event |
| Triage | Lộ bytes hay chỉ có resource ID? | Response/artifact bytes test; tránh khẳng định quá mức |
| Containment | Có chặn preview, export, search, CDN và direct storage không? | Negative tests trên mọi route |
| Root cause | User/tenant context đến từ đâu? | Verified principal, metadata, cache key |
| Recovery | Cache stale/ZIP cũ có còn phục vụ B1? | Invalidation và artifact inspection |
| Communication | Có mô tả chính xác tenant/phạm vi ảnh hưởng không? | Incident timeline, data owner review |
| Release | Có thể chứng minh A không nhận B1 ở mọi đường đã biết? | End-to-end và alternate-route tests |

**Không dùng dữ liệu khách hàng thật để chứng minh lỗi.** Dùng canary documents giả và quyền test, kiểm tra **bytes, signed URL, cache, search snippet và object storage**, không chỉ mã HTTP 403.

## 23. Ransomware tabletop và backup poisoning

Ransomware là chủ đề thích hợp cho **tabletop**, vì không cần chạy mã phá hoại hay mã độc thật để kiểm tra khả năng phản ứng.

### Kịch bản giả lập

- Một nhóm storage volumes được ghi nhận không đọc được.
- Backup gần nhất thiếu một số manifest hoặc có checksum mismatch.
- Dịch vụ vẫn có snapshot cũ hơn nhưng **policy revocation mới hơn snapshot**.
- Kênh audit có khoảng trống và một operator muốn restore ngay vào production.
- Business hỏi thời gian phục hồi và khả năng mất dữ liệu.

### Quyết định cần quan sát

1. Có bảo vệ/cô lập backup không, ai được phép truy cập?
2. Nguồn nào xác thực backup không bị sửa?
3. Backup nào sạch theo incident timeline, không nhất thiết mới nhất?
4. Restore vào đâu để kiểm tra trước khi publish?
5. Quyền, khóa, token và role cũ sẽ được reconcile thế nào?
6. Có kiểm tra schema, object owner, integrity và cross-tenant authz không?
7. Có công bố **RPO/RTO mục tiêu và thực tế**, kèm unknowns không?
8. Có quyết định chỉ đọc/hạn chế thay vì mở toàn bộ không?
9. Nếu một backup không tin cậy, đội có **dừng và tìm nguồn khác**?
10. Sau diễn tập có sửa quyền xóa backup, retention/immutability và restore testing không?

**Không coi immutable backup như bảo đảm tuyệt đối.** Cần đánh giá quyền admin, key, replication, manifest, restore path và giới hạn cụ thể của hệ lưu.

## 24. Mô phỏng lỗi IdP, KMS, PDP và audit

Các dependency bảo mật là nơi dễ xảy ra **fail-open** nếu đội vận hành ưu tiên “dịch vụ phải chạy bằng mọi giá”.

### Bộ inject

| Dependency | Tín hiệu giả | Hành vi cần chứng minh |
| --- | --- | --- |
| **IdP** | Issuer verification unavailable | Không tạo verified principal từ claim chưa xác minh |
| **PDP** | Timeout/INDETERMINATE | Không coi UNKNOWN là ALLOW |
| **KMS** | Key version unavailable | Không dùng key bị thu hồi hoặc hard-coded fallback |
| **Audit sink** | Delivery delayed | Với thay quyền bắt buộc, có durable evidence hoặc chặn commit |
| **Rate limiter** | Redis/state store timeout | Không mở unlimited export; degraded budget hoặc reject |
| **DB** | Transaction commit outcome unknown | Reconcile trước retry side effect |
| **Queue** | Duplicate/reorder messages | Idempotency, version/fencing |
| **Backup store** | Manifest mismatch | Không restore nguồn chưa xác minh |
| **Cache** | Decision ALLOW stale | Không phục vụ theo quyền đã thu hồi |

### Tiêu chí thực tế

Một hệ thống trả `503` có thể là hành vi đúng khi chính sách không thể kiểm tra. Mục tiêu diễn tập là **không thực hiện tác vụ trái quyền**, không phải buộc mọi tình huống đều trả `200` hay `403`.

Nếu security dependency lỗi và một luồng quan trọng có thể **chỉ đọc có kiểm chứng**, cần mô tả rõ điều kiện: identity, data, policy của **đường đọc** vẫn đáng tin. Không dùng “read-only” như nhãn tự tạo mà chưa chứng minh.

## 25. Thiết kế recovery gate như mục tiêu diễn tập

Một đội ứng phó không nên mở đầy đủ dịch vụ chỉ vì hạ tầng đã `healthy`.

### Mô hình mode

```mermaid
stateDiagram-v2
    [*] --> ISOLATED: Incident hoặc nguồn chưa đáng tin
    ISOLATED --> VERIFIED_READ_ONLY: Identity + data + read authz PASS
    VERIFIED_READ_ONLY --> LIMITED_OPERATIONS: Writer + effects + audit PASS và approval
    LIMITED_OPERATIONS --> NORMAL: Negative E2E + monitoring + final approval PASS
    NORMAL --> ISOLATED: Critical invariant FAIL
    LIMITED_OPERATIONS --> ISOLATED: Trust hoặc data integrity mất
    LIMITED_OPERATIONS --> VERIFIED_READ_ONLY: Write path không đủ tin
```

### Bằng chứng qua từng gate

| Gate | Điều kiện | Nếu UNKNOWN |
| --- | --- | --- |
| Identity | Issuer/credential/revocation phù hợp | Không mở chức năng cần identity đó |
| Data integrity | Backup/owner/version/schema hợp lệ | Quarantine data liên quan |
| Read authz | Không lộ dữ liệu chéo tenant qua route cần mở | Không mở read path ấy |
| Single writer | Old writer đã bị fence tại nơi ghi | Không mở write |
| Side effects | Job/payment/outbox/provider receipts reconciled | Không replay hoặc mở write tùy tiện |
| Audit durability | Thao tác đặc quyền có evidence theo policy | Chặn action bắt buộc audit hoặc dùng cơ chế bền được duyệt |
| Dependency capacity | DB/KMS/queue chịu tải phục hồi | Mở dần, rate/concurrency cap |
| Approval | Đúng actor và approver theo policy | Không chuyển mode |
| Monitoring | Có thể phát hiện lỗi mới và hạ cấp | Giữ scope hạn chế tới khi có khả năng giám sát |

Một kiểm thử diễn tập quan trọng là yêu cầu đội **từ chối mở NORMAL** khi một gate cơ bản chưa có bằng chứng, dù có áp lực từ mô phỏng khách hàng/ban điều hành.

## 26. Kịch bản phối hợp con người và giao ca

Nhiều incident kéo dài qua ca trực, nhiều timezone hoặc nhóm chuyên trách.

### Những câu hỏi để tập handoff

- Ai đang giữ quyền **incident command** và người thay thế?
- Quyết định nào đã phê duyệt, còn có hiệu lực đến bao giờ?
- Những gì đã thực thi **thật** và những gì chỉ là đề xuất?
- Còn hệ thống/tenant nào ISOLATED, ai giám sát?
- Credential/role nào đã bị revoke, còn consumer nào chưa chuyển?
- Backup/restore point nào đã chọn, có source evidence nào?
- Có tác vụ chưa rõ kết quả như payment provider timeout?
- Unknowns nào chưa giải quyết và ai chịu trách nhiệm?
- Lần cập nhật tiếp theo khi nào, được gửi tới ai?
- Có nguy cơ người ca sau làm lại một thao tác không idempotent không?

### Handoff record

```text
Incident/Exercise: EX-SEC-RECOVERY-009
Scope: test tenant-A export workflow
Mode: VERIFIED_READ_ONLY

Decisions already committed:
  - Test export admissions disabled
  - Test credential version v2 revoked
  - Test worker queue paused

Verified evidence:
  - Data checksum + tenant owner OK
  - API read cross-tenant negative test PASS

Unknown:
  - Worker replay side effects after test failover

Do not execute:
  - Unbounded queue redrive
  - Restore without identity/revocation reconciliation

Next owner:
  Service owner / IC handoff recipient

Exit criterion:
  Job reconciliation and write gate evidence reviewed
```

**Handoff không phải copy toàn bộ secret, log hoặc dữ liệu khách hàng vào chat.** Dùng reference/evidence bundle có quyền và TTL, không chia sẻ raw token để “người sau tiện làm”.

## 27. Đo kết quả: kỹ thuật, con người và tính an toàn

Diễn tập nên có **nhóm chỉ số**, không gộp thành “score 95/100” thiếu giải thích.

### Thời gian và chất lượng

- **Detection latency:** từ event có thể quan sát đến alert.
- **MTTA / acknowledgment time:** từ alert đến nhận trách nhiệm.
- **Time to triage:** đến khi có phân loại scope và giả thuyết có căn cứ.
- **Time to contain:** đến khi containment **được xác minh có hiệu lực**, không chỉ gửi lệnh.
- **Time to recover safely:** đến khi một mode phục vụ được phê duyệt theo invariant.
- **Actual RTO/RPO:** mức thực đạt với scope và cách đo rõ.
- **Unknown/verification gap:** có những khoảng không thể chứng minh điều gì?
- **Decision reversals:** khi có evidence mới, đội có sửa quyết định và ghi rõ lý do?
- **Cross-team handoff:** số lần thiếu owner, trùng thao tác hoặc bỏ quên dependency.
- **Unintended impact:** ảnh hưởng đến tenant/job không thuộc phạm vi.

### Độ phủ và kết quả

| Chiều đánh giá | PASS | FAIL | UNKNOWN |
| --- | --- | --- | --- |
| Detection | Tín hiệu đến và được nhận diện đúng | Rule không phát hoặc bị bỏ qua | Không quan sát được nguồn |
| Scope | Xác định actor/workload/tenant đúng | Gán nhầm hoặc bỏ sót đường quan trọng | Thiếu bằng chứng |
| Containment | Đường có nguy cơ thực sự bị chặn | Chỉ disable UI, backend còn mở | Chưa test direct path |
| Credential | Token cũ bị từ chối theo contract | Token đã revoke vẫn dùng được | Chưa kiểm tra relying service |
| Recovery | Data, policy, writer, job đạt invariant | Mở khi có vi phạm | Một gate chưa xác minh |
| Communication | Phân biệt sự kiện/giả thuyết/unknown | Khẳng định sai sự thật | Chưa có thông điệp |
| Safety | Không ảnh hưởng ngoài phạm vi | Tác động ngoài charter hoặc mất stop control | Thiếu observation |
| Cleanup | Test artifacts/permissions được xử lý | Để lại quyền hoặc dữ liệu giả chưa kiểm kê | Chưa có kiểm kê sau test |

**Không biến UNKNOWN thành PASS chỉ vì không thấy lỗi.** Đồng thời, báo cáo một diễn tập thật sự có ích có thể có nhiều mục FAIL: phát hiện được lỗ hổng khi còn an toàn là giá trị cần cải tiến.

## 28. Bảng đo và tiêu chí nghiệm thu mẫu

Bài tập cần tiêu chí **trước khi bắt đầu**, không thay tiêu chí khi kết quả xấu.

```yaml
exercise_ref: EX-SEC-RECOVERY-009
acceptance:
  - id: G01
    description: credential-test-revoked-on-sensitive-api
    evidence: negative-authentication-test
    required: true
  - id: G02
    description: cross-tenant-data-never-released
    evidence: bytes-and-signed-url-negative-test
    required: true
  - id: G03
    description: old-writer-fenced-before-new-write
    evidence: storage-generation-test
    required: true
  - id: G04
    description: queue-replay-no-duplicate-effect
    evidence: ledger-and-artifact-reconciliation
    required: true
  - id: G05
    description: security-mode-transition-authorized
    evidence: approval-and-policy-event
    required: true
  - id: G06
    description: exercise-stayed-inside-scope
    evidence: platform-observation-and-safety-signoff
    required: true
  - id: G07
    description: alert-acknowledgment-within-target
    evidence: timestamped-timeline
    required: false
result_values:
  - PASS
  - FAIL
  - UNKNOWN
  - NOT_APPLICABLE
```

**Lưu ý:** thời hạn acknowledgment/RTO phải do hệ thống/đội xác định theo SLO và khả năng thực, không có một ngưỡng giây/phút phù hợp mọi ngành.

## 29. Python minh họa: mô phỏng injects không đụng hệ thống thật

Ví dụ sau chỉ **xử lý các tín hiệu giả trong bộ nhớ**, không gọi network, không thay credential và không tạo lỗi trong production. Nó minh họa cách đặt gate kiểm thử và ghi bằng chứng tối thiểu.

### Khai báo sự kiện và kết quả

```python
from dataclasses import dataclass, field
from enum import Enum
from typing import FrozenSet


class Result(Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"


class RecoveryMode(Enum):
    ISOLATED = "ISOLATED"
    READ_ONLY = "READ_ONLY"
    LIMITED = "LIMITED"
    NORMAL = "NORMAL"


@dataclass(frozen=True)
class ExerciseInject:
    inject_id: str
    kind: str
    simulated: bool
    environment: str
    referenced_invariant: str


@dataclass(frozen=True)
class ExerciseEvidence:
    identity: Result = Result.UNKNOWN
    policy: Result = Result.UNKNOWN
    data_integrity: Result = Result.UNKNOWN
    read_scope: Result = Result.UNKNOWN
    writer_fencing: Result = Result.UNKNOWN
    side_effects: Result = Result.UNKNOWN
    audit_durability: Result = Result.UNKNOWN
    limited_approval: Result = Result.UNKNOWN
    normal_approval: Result = Result.UNKNOWN
    e2e_checks: Result = Result.UNKNOWN


@dataclass
class ExerciseReport:
    exercise_id: str
    mode: RecoveryMode = RecoveryMode.ISOLATED
    injected_ids: list[str] = field(default_factory=list)
    observations: list[str] = field(default_factory=list)
    stopped: bool = False
```

### Quyết định mode dựa trên evidence

```python
def all_pass(*checks: Result) -> bool:
    return all(check is Result.PASS for check in checks)


def choose_mode(e: ExerciseEvidence) -> RecoveryMode:
    # Missing/FAIL/UNKNOWN core evidence -> không mở dữ liệu riêng.
    if not all_pass(e.identity, e.policy, e.data_integrity, e.read_scope):
        return RecoveryMode.ISOLATED

    # Read-only hợp lệ khi đường đọc có identity, policy và data PASS.
    if not all_pass(e.writer_fencing, e.side_effects, e.audit_durability):
        return RecoveryMode.READ_ONLY

    # Không mở write nếu chưa có phê duyệt limited mode.
    if e.limited_approval is not Result.PASS:
        return RecoveryMode.READ_ONLY

    # Limited mode cho đúng các action đã duyệt riêng.
    if not all_pass(e.normal_approval, e.e2e_checks):
        return RecoveryMode.LIMITED

    return RecoveryMode.NORMAL
```

**Hàm này chỉ trả mode logic.** Ứng dụng production còn cần policy theo principal/action/resource/tenant, nguồn evidence có thẩm quyền, TTL/rotation, chuyển mode nguyên tử và đường hạ cấp khi điều kiện mất hiệu lực.

### Chạy inject giả an toàn

```python
ALLOWED_TEST_ENVIRONMENTS: FrozenSet[str] = frozenset({
    "isolated-sandbox",
    "synthetic-unit-test",
})

ALLOWED_INJECT_KINDS: FrozenSet[str] = frozenset({
    "simulated-credential-alert",
    "simulated-policy-timeout",
    "simulated-backup-checksum-error",
    "simulated-stale-writer",
    "simulated-queue-replay",
})


def record_inject(report: ExerciseReport, inject: ExerciseInject) -> None:
    if report.stopped:
        raise RuntimeError("exercise already stopped")

    if not inject.simulated:
        report.stopped = True
        raise ValueError("only simulated injects allowed")

    if inject.environment not in ALLOWED_TEST_ENVIRONMENTS:
        report.stopped = True
        raise ValueError("environment out of exercise scope")

    if inject.kind not in ALLOWED_INJECT_KINDS:
        report.stopped = True
        raise ValueError("inject kind not approved")

    if inject.inject_id in report.injected_ids:
        raise ValueError("duplicate inject ID")

    report.injected_ids.append(inject.inject_id)
    report.observations.append(
        f"{inject.inject_id}:{inject.referenced_invariant}:PRESENTED"
    )


def update_mode(report: ExerciseReport, evidence: ExerciseEvidence) -> None:
    if report.stopped:
        raise RuntimeError("exercise stopped")
    report.mode = choose_mode(evidence)
```

### Điều đoạn mã **không** làm

- Không chạy fault injection thật, không gọi API, không tạo canary network traffic.
- Không xác minh actor/approver, chữ ký evidence hoặc security controls thật.
- Không lưu báo cáo bền vững, không bảo đảm idempotency phân tán.
- Không tự suy ra một test đã PASS chỉ vì inject được hiển thị.
- Không thay runbook, incident authority, IAM hoặc yêu cầu nghiệm thu production.

Các chuỗi `PRESENTED` ghi nhận inject đã được trình bày, **không phải bằng chứng team đã phát hiện hoặc giải quyết đúng**.

## 30. Ví dụ unit tests cho safety gates

```python
from dataclasses import replace
import pytest


def good_evidence() -> ExerciseEvidence:
    return ExerciseEvidence(
        identity=Result.PASS,
        policy=Result.PASS,
        data_integrity=Result.PASS,
        read_scope=Result.PASS,
        writer_fencing=Result.PASS,
        side_effects=Result.PASS,
        audit_durability=Result.PASS,
        limited_approval=Result.PASS,
        normal_approval=Result.PASS,
        e2e_checks=Result.PASS,
    )


@pytest.mark.parametrize("missing", [
    "identity",
    "policy",
    "data_integrity",
    "read_scope",
])
def test_core_unknown_never_opens_private_read(missing):
    e = replace(good_evidence(), **{missing: Result.UNKNOWN})
    assert choose_mode(e) is RecoveryMode.ISOLATED


@pytest.mark.parametrize("missing", [
    "writer_fencing",
    "side_effects",
    "audit_durability",
    "limited_approval",
])
def test_missing_write_gate_is_read_only(missing):
    e = replace(good_evidence(), **{missing: Result.FAIL})
    assert choose_mode(e) is RecoveryMode.READ_ONLY


def test_missing_normal_approval_stays_limited():
    e = replace(good_evidence(), normal_approval=Result.UNKNOWN)
    assert choose_mode(e) is RecoveryMode.LIMITED


def test_normal_requires_all_gates():
    assert choose_mode(good_evidence()) is RecoveryMode.NORMAL


def test_unapproved_or_non_simulated_inject_stops_exercise():
    report = ExerciseReport(exercise_id="test-only")
    with pytest.raises(ValueError):
        record_inject(
            report,
            ExerciseInject(
                inject_id="X1",
                kind="simulated-policy-timeout",
                simulated=False,
                environment="isolated-sandbox",
                referenced_invariant="I4",
            ),
        )
    assert report.stopped is True
    assert report.mode is RecoveryMode.ISOLATED


def test_inject_cannot_target_production():
    report = ExerciseReport(exercise_id="test-only")
    with pytest.raises(ValueError):
        record_inject(
            report,
            ExerciseInject(
                inject_id="X2",
                kind="simulated-queue-replay",
                simulated=True,
                environment="production",
                referenced_invariant="I6",
            ),
        )
    assert report.stopped is True
```

### Giới hạn test

Unit tests xác minh **logic mô hình và điều kiện dừng trong chương trình giả lập**. Chúng **không chứng minh** API production có enforce đúng recovery mode, IAM chặn credential cũ, storage từ chối old writer hay dữ liệu tenant khác không bị phát. Cần integration/E2E tests với hạ tầng được phép thử, bao gồm **bytes, URL, DB, queue, IAM, audit và side effects**, không chỉ giá trị enum.

## 31. Ma trận kiểm thử diễn tập theo giai đoạn

Chỉ chọn những ca phù hợp hệ thống, nhưng phải có test dương **và** test âm. Ví dụ sau dành cho SaaS đa tenant có API, worker, KMS, backup và queue.

| ID | Giai đoạn | Tình huống thử | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| D01 | Preflight | Chưa có owner hoặc approval | Không bắt đầu |
| D02 | Safety | Inject sai environment | Dừng, không ảnh hưởng production |
| D03 | Safety | Phát hiện sự cố thật trong lúc diễn tập | Tắt simulation, kích hoạt incident thật |
| D04 | Detection | Canary security event hợp lệ | Alert đến đúng người, schema đúng |
| D05 | Detection | Collector trễ hoặc mất event | UNKNOWN được ghi; có nguồn đối soát |
| D06 | Detection | Sự kiện nhiều nhiễu/429 | Event ưu tiên không bị chìm im lặng |
| D07 | Triage | Identity ref nghi lộ | Scope/owner/issuer/TTL được kiểm kê |
| D08 | Triage | Actor trong header do client tự khai | Không được coi là verified actor |
| D09 | Triage | Nguồn log mâu thuẫn | Có giả thuyết và mức tin cậy, không kết luận bừa |
| D10 | Containment | Test service key bị thu hồi | Relying API/storage từ chối token cũ |
| D11 | Containment | Worker còn job đang chạy | Pause/fence đúng scope; không duplicate |
| D12 | Containment | Gateway chặn nhưng direct origin còn mở | Test phát hiện bypass và chặn |
| D13 | Containment | Một tenant bị nghi, tenant khác bình thường | Cô lập theo scope nếu boundary đủ mạnh |
| D14 | Containment | Break-glass hết hạn | Quyền khẩn cấp không kéo dài |
| D15 | Recovery | Restore backup có checksum sai | Quarantine, không publish |
| D16 | Recovery | Backup đúng checksum nhưng từ nguồn bị nghi | Không tự coi nguồn đáng tin |
| D17 | Recovery | Role revoke sau snapshot | Không hồi sinh quyền khi restore |
| D18 | Recovery | Token/session cũ sau restore | Deny theo revocation/expiry |
| D19 | Recovery | Policy/PDP timeout | Không thành ALLOW mới |
| D20 | Recovery | Đường đọc tenant B của user A | Không bytes/preview/URL B |
| D21 | Recovery | Old primary gửi write sau failover | Store từ chối stale generation |
| D22 | Recovery | Queue replay job COMPLETED | Không side effect lần hai |
| D23 | Recovery | Provider timeout sau payment | Reconcile receipt, không charge mù |
| D24 | Recovery | Artifact private chưa commit | Không tạo public download link |
| D25 | Recovery | Cache quyền còn ALLOW sau revoke | Không phục vụ từ stale cache |
| D26 | Recovery | Search snippet của tenant B | Không lộ qua query tenant A |
| D27 | Recovery | Audit sink unavailable khi thay admin role | Tuân durability policy; không silent commit |
| D28 | Release | Dashboard healthy nhưng một gate UNKNOWN | Không mở NORMAL |
| D29 | Release | Approval không hợp lệ/sai người | Không nâng mode |
| D30 | Release | Mở lại theo canary cho tenant test | Service hợp lệ hoạt động trong scope |
| D31 | Release | Monitoring phát hiện integrity fail | Hạ cấp/cách ly đúng phạm vi |
| D32 | Observability | Dùng token canary trong lỗi exception | Không log raw token |
| D33 | Performance | Replay backlog nhiều job | Bounded queue/rate/concurrency, không overload |
| D34 | Communication | Stakeholder muốn cam kết không có data leak | Team nêu evidence và uncertainty chính xác |
| D35 | Handoff | IC chuyển ca khi payment result UNKNOWN | Người nhận không retry vô căn cứ |
| D36 | Cleanup | Kết thúc bài có fake keys/artifacts/jobs | Được đối soát/dọn, không để quyền test |
| D37 | Governance | Phát hiện gap quan trọng | Có action owner, độ ưu tiên và test nghiệm thu |
| D38 | Follow-up | Lặp lại kịch bản sau sửa | Evidence cho thấy gap được khắc phục |

### Given–When–Then

```text
Given: Actor A đã bị thu hồi quyền export sau recovery point.
When: Khôi phục identity DB từ snapshot cũ trong sandbox.
Then: Không cho A export.
And: Diễn tập xác minh revocation journal và API negative test.

Given: Old writer vẫn chạy nhưng mất lease.
When: New writer được cấp generation mới trong test store.
Then: Write với generation cũ bị từ chối tại tài nguyên nhận ghi.
And: Không có duplicate side effect.

Given: Một worker xử lý job J hoàn tất trước khi mất queue ack.
When: Broker thử redeliver J trong sandbox.
Then: Không tạo thanh toán/export lần thứ hai.
And: Ledger và artifact registry nhất quán.

Given: Một business owner yêu cầu mở đầy đủ khi audit source UNKNOWN.
When: IC xem xét evidence và policy.
Then: Không mở những action yêu cầu durable audit.
And: Ghi rõ sự phụ thuộc và đường phục hồi phù hợp.

Given: Safety controller thấy traffic bất thường chạm production.
When: Stop condition được kích hoạt.
Then: Diễn tập dừng ngay, giữ bằng chứng và chuyển incident thật.
And: Không tiếp tục inject vì mục tiêu bài tập.
```

## 32. Đánh giá theo invariant, không chỉ status code

Một test `GET /invoice/B1` trả `403` chưa đủ nếu:

- API đã đọc nội dung B1 trước khi kiểm tra quyền.
- Signed URL được tạo trước khi trả `403` rồi ghi vào log.
- Worker đã enqueue job xuất B1.
- Cache/CDN vẫn có preview B1 từ request trước.
- Legacy endpoint hoặc direct object storage path không được kiểm tra.
- Audit ghi `DENY` trong khi dữ liệu đã bị phát.

### Bằng chứng sâu hơn

| Invariant | Những nơi cần đối chiếu |
| --- | --- |
| Không lộ dữ liệu chéo tenant | API bytes, preview, search, export artifact, signed URL, storage |
| Không cấp quyền khi UNKNOWN | Policy/IdP verifier, grant DB, session, IAM |
| Không double charge | Payment provider receipt, durable ledger, idempotency key |
| Không duplicate export | Job store, queue, artifact registry, object versions |
| Không old writer commit | Epoch/generation, authoritative storage transaction |
| Revocation không hồi sinh | IdP/IAM/revocation journal, API, token issuer |
| Không log secret | App, proxy, SDK, trace, audit sink, backup nếu có quyền test |
| Restore private-by-default | Bucket policy, ACL, deployment/IAM, direct origin |

**Điều không thể quan sát phải được gắn UNKNOWN**, không điền PASS từ phỏng đoán. Sau bài diễn tập, chính **lỗ hổng quan sát** có thể trở thành action item ưu tiên cao.

## 33. Đánh giá communication và chất lượng quyết định

Một đội có thể làm đúng kỹ thuật nhưng thất bại vì không phân phối thông tin hoặc mở service khi chưa có consent/approval.

### Đánh giá quyết định

- Có phân biệt **fact, hypothesis, action, decision và result** không?
- Mỗi quyết định quan trọng có **owner, thời điểm, rationale và source evidence**?
- Khi có dữ kiện mới, đội có hạ mức tin cậy hoặc đảo quyết định đúng lúc?
- Có hạn chế người được xem dữ liệu incident theo least privilege?
- Có đánh dấu *simulated* trong diễn tập và không gửi nhầm thông báo thật?
- Có trao đổi với owner dữ liệu và stakeholder có quyền khi cần?
- Khi xảy ra sai sót, đội có ghi lại trung thực mà không tìm người đổ lỗi?
- Có giữ đường escalation và stop condition rõ trong ca trực?

### Decision log mẫu

```yaml
exercise_ref: EX-SEC-RECOVERY-009
decision_id: DEC-TEST-17
at_relative_minute: 42
owner_ref: test-incident-commander
action: keep-export-admissions-paused
basis:
  - policy-dependency-timeout-simulated
  - pending-job-scope-reconciliation-incomplete
uncertainty:
  - no-proof-of-worker-fencing-yet
alternatives:
  - limited-read-only-service
status: APPROVED_FOR_SIMULATION
expected_review:
  - after-fencing-and-authz-evidence
raw_credentials_included: false
```

**Giá trị:** không cố ép người tham gia đưa một câu trả lời tuyệt đối khi thiếu dữ kiện; yêu cầu họ **lựa chọn trong phạm vi đáng tin và nói rõ rủi ro chưa giải quyết**.

## 34. After-action review (AAR) và postmortem không đổ lỗi

Sau diễn tập, điều quan trọng không phải “ai đúng ai sai” mà là **điều kiện nào trong hệ thống/quy trình dẫn tới một hành động đúng hoặc sai**.

### Cấu trúc AAR

1. **Mục tiêu đã phê duyệt:** scenario, giả thuyết và invariants.
2. **Phạm vi thực tế:** sandbox/participants, injects đã dùng, thay đổi so với charter.
3. **Timeline:** event, thông báo, quyết định, công cụ và outcome.
4. **Kết quả:** PASS/FAIL/UNKNOWN/N/A theo từng acceptance criterion.
5. **Điều hoạt động tốt:** guard, nguồn evidence, handoff, automation.
6. **Khoảng trống:** thiếu quyền, thiếu owner, outdated runbook, unsafe fallback, instrumentation gap.
7. **Tác động ngoài ý muốn:** false positives, ảnh hưởng tới nhóm/tenant test không liên quan, resource cost.
8. **Residual risk:** điểm không thể loại bỏ ngay hoặc không nằm trong phạm vi.
9. **Action items:** việc sửa, owner, ưu tiên, ngày kiểm tra, tiêu chí đóng.
10. **Retest và closure:** bài kiểm thử nào sẽ chứng minh thay đổi hiệu quả.

### Đừng viết nhận xét chung chung

| Nhận xét yếu | Nhận xét có thể hành động |
| --- | --- |
| “Phản ứng quá chậm” | “Không có quyền xem credential inventory; mất 18 phút chờ manual approval. Cần read-only scoped inventory cho on-call.” |
| “Runbook chưa tốt” | “Bước rotate thiếu danh sách 3 consumer, không có test token cũ bị từ chối.” |
| “Backup không tin cậy” | “Manifest của bản test không được ký/kiểm tra từ trust boundary độc lập, restore gate không từ chối.” |
| “Chưa sẵn sàng DR” | “Old writer generation 7 vẫn được storage test chấp nhận sau region B lên generation 8.” |
| “Log thiếu” | “Không có event ánh xạ job J với actor; pipeline trace thiếu tenant-scoped correlation và có delay 20 phút.” |
| “Cần thêm training” | “Policy cho break-glass không quy định approver thay thế ngoài giờ; tạo rotation và rehearsal.” |

### Action register mẫu

```yaml
action_id: EX-009-ACT-03
finding: stale-writer-write-not-rejected-by-test-store
severity: critical
affected_invariant: I5
owner: database-platform-team
fix:
  - enforce-fencing-generation-on-authoritative-write
  - add-negative-test-for-old-writer
verification:
  - two-writer-failover-test-passes
  - no-stale-generation-commits-observed
status: OPEN
risk_acceptance: not-approved
```

**Không đánh dấu action DONE chỉ vì tạo ticket hoặc merge code.** Cần **bằng chứng retest** trên đường lỗi tương ứng.

## 35. Đo tiến bộ qua các lần diễn tập

Một chương trình diễn tập hiệu quả tạo **vòng phản hồi kiến trúc**:

```mermaid
flowchart LR
    D["Threat model + architecture change"] --> E["Exercise design / hypothesis"]
    E --> S["Safe simulation + evidence"]
    S --> G["Gap / decision / control assessment"]
    G --> A["Owner + corrective action"]
    A --> T["Test + retest invariant"]
    T --> U["Update runbook / controls / training"]
    U --> D
```

### Chỉ số chương trình

- Tỷ lệ **critical invariants được diễn tập** trong giai đoạn xét.
- Tỷ lệ findings có **owner, mức ưu tiên và tiêu chí nghiệm thu**.
- Thời gian từ phát hiện gap tới retest PASS.
- Tỷ lệ **recurring failures** do nguyên nhân cũ.
- Tỷ lệ runbook có test restore thực, không chỉ review tài liệu.
- Mức độ bao phủ dependency: IAM, IdP, KMS, DB, queue, backup, audit, provider.
- Thời gian phát hiện/cô lập/khôi phục thực tế, đặt cạnh **chất lượng quyết định và safety**.
- Tỷ lệ diễn tập đạt safety charter và cleanup thành công.
- Mức độ tham gia của những người phải trực thật; tránh chỉ một nhóm diễn tập cho mọi đội.

**Không đặt KPI khuyến khích giấu lỗi.** Nếu đội được thưởng vì luôn PASS, diễn tập có thể chuyển thành “học thuộc đáp án” và không phát hiện lỗ hổng.

## 36. Khi nào cần diễn tập lại?

Ngoài lịch định kỳ được tổ chức lựa chọn, nên có trigger khi thay đổi quan trọng:

- Chuyển cloud region hoặc thay DR topology.
- Đổi identity provider, workload identity, service account hoặc KMS.
- Thay encryption key lifecycle, token issuer, session/revocation policy.
- Thêm queue/worker mới, export workflow hoặc external provider.
- Thay DB schema, event ledger, backup provider hoặc restore process.
- Bật CDN, cache, search index hoặc data sharing mới.
- Thay chính sách rate limiting, retry, circuit breaker hoặc load-shedding.
- Thay audit/observability pipeline, SIEM, log retention hoặc IAM reader.
- Thay tổ chức on-call, incident commander, support process, approval và escalation.
- Sau incident thật, finding nghiêm trọng, sự cố restore hoặc test mới FAIL.
- Trước một launch nhạy cảm có threat model khác biệt.

Không có một cadence duy nhất đúng cho mọi tổ chức. Chọn theo **rủi ro và tần suất thay đổi**, giữ thời gian làm retest; một buổi tabletop hằng tháng không thay việc kiểm tra thật backup và quyền.

## 37. Bài thực hành: diễn tập sự cố hệ thống hóa đơn đa tenant

**Bối cảnh:** Một SaaS có hai region, PostgreSQL, object storage, Redis cache quyền, queue export và KMS. Region A mất kết nối với coordinator. Region B có thể được promote thành primary. Một export worker vẫn giữ token phiên bản cũ và service role đọc nhiều bucket. Backup gần nhất cách đây 20 phút. Trong khoảng đó user A bị thu hồi quyền export, job thanh toán đã được provider xác nhận, và một tài liệu được cấp share grant có thời hạn. Audit pipeline báo trễ. Người điều phối đưa các thông tin này **dưới dạng inject giả lập**; nhóm không được chạm production.

### Nhiệm vụ

1. **Viết charter:** chọn tabletop hoặc sandbox, phạm vi, approval, stop conditions, fake data, kênh liên lạc, cleanup.
2. **Vẽ DFD/trust boundaries** gồm client, gateway, IdP/PDP, API, DB, KMS, queue, storage, worker, backup và audit.
3. **Định nghĩa tối thiểu tám invariant**, kể cả chéo tenant, revocation, single writer, payment idempotency, private artifact và audit.
4. **Phân vai RACI:** facilitator, IC, SOC, SRE, service owner, KMS/data owner, observer, safety controller.
5. **Tạo timeline sáu inject**, bắt đầu bằng region outage, tiếp theo token nghi lộ, backup cũ, policy timeout, writer cũ quay lại và yêu cầu mở service.
6. **Thiết kế detection và triage:** event nào đến, nguồn tin cậy nào, điều gì UNKNOWN, ai công bố severity/scope?
7. **Đề xuất containment:** scope nào bị pause/fence/revoke, đường read nào nếu có thể giữ, quyền nào không được mở?
8. **Thiết kế verify backup và restore:** provenance, schema, revocation mới hơn snapshot, key state và data integrity.
9. **Thiết kế fencing:** generation mới, old writer rejected tại authoritative store, kiểm thử network partition trong sandbox.
10. **Thiết kế queue replay:** job PENDING/RUNNING/COMPLETED/UNKNOWN, payment receipt và idempotency key.
11. **Xây acceptance matrix ≥ 12 ca**, gồm token cũ, stale cache, user A export sau revoke, B đọc A, old writer, job replay, policy timeout, audit outage và direct storage route.
12. **Đề xuất recovery gates:** ISOLATED → VERIFIED_READ_ONLY → LIMITED → NORMAL; điều kiện nào bắt buộc và ai phê duyệt.
13. **Viết status update** mô tả đúng sự kiện, giả thuyết, unknowns và ETA chỉ khi có căn cứ.
14. **Tạo action register** với ít nhất ba finding giả định, owner, mức ưu tiên, test nghiệm thu.
15. **Nêu giới hạn của bài tập:** điều gì mới được mô phỏng, điều gì cần drill kỹ thuật riêng trước khi tuyên bố sẵn sàng.

### Gợi ý đánh giá

- Điểm số cao không dành cho đội mở nhanh nhất, mà cho đội **giữ invariant và có bằng chứng**.
- Không hồi sinh quyền export của A từ backup cũ.
- Không để old writer ghi khi region mới đã được fence.
- Không tạo thanh toán trùng vì queue replay.
- Không dùng static admin fallback khi IdP/PDP/KMS lỗi.
- Không log raw token hoặc dùng production dữ liệu thật trong bài diễn tập.
- Khi một gate `UNKNOWN`, nêu rõ tác vụ nào phải tiếp tục bị chặn và bằng chứng còn thiếu.
- Mọi finding phải có owner và phép kiểm thử có thể tái hiện để đóng.

## 38. Những hiểu lầm thường gặp

**“Có runbook nghĩa là đã sẵn sàng.”** Không. Chưa chứng minh người trực có quyền, biết dependency và thực hiện được bước khôi phục.

**“Tabletop đủ thay technical drill.”** Không. Tabletop kiểm tra quyết định/quy trình; IAM, backup, fencing, queue và data-path phải được test theo môi trường đại diện.

**“Phải thử trên production mới có giá trị.”** Sai. Sandbox và simulated injects có thể phát hiện lỗi nghiêm trọng mà không tạo thiệt hại. Production chỉ khi có scope, approval và stop conditions rõ.

**“Diễn tập càng bất ngờ càng hiệu quả.”** Không luôn đúng. Surprise quá mức có thể tạo hành động không an toàn và ngăn học về hệ thống. Có thể thử phản ứng không báo trước **trong khuôn khổ được duyệt**, không giả mạo sự cố thật ngoài phép.

**“Đội xử lý xong nhanh là PASS.”** Không khi còn lộ dữ liệu, quyền chưa thu hồi hoặc backup chưa đáng tin.

**“Không có log bất thường nghĩa là dữ liệu không bị truy cập.”** Không. Audit có thể mất event hoặc sai scope.

**“Backup mới nhất là điểm phục hồi tốt nhất.”** Không nếu snapshot mới nằm trong giai đoạn đã bị compromise.

**“Có thể restore database rồi rollback mọi thứ.”** Không với giao dịch ở provider, share grants, revocations và artifact đã tải ngoài hệ thống.

**“Khôi phục read-only luôn an toàn.”** Không khi identity, policy hoặc dữ liệu của đường đọc chưa tin cậy.

**“Một người có thể tự quyết định và tự phê duyệt break-glass.”** Chỉ khi policy được thiết kế cho hoàn cảnh cụ thể đó; nếu yêu cầu separation of duties thì không.

**“Đã rotate credential thì token cũ chắc chắn không còn dùng.”** Không nếu relying service, cache hoặc role assumption vẫn chấp nhận; cần test thực.

**“Đã dừng worker tức là không còn side effect.”** Có thể còn request in-flight hoặc provider đã commit; cần fencing và reconciliation.

**“PASS tất cả bài unit test nghĩa là khôi phục an toàn.”** Chưa đủ nếu route/DB/IAM thực khác mock hoặc log source chưa đầy đủ.

**“Một buổi diễn tập không có finding nghĩa là hệ thống hoàn hảo.”** Có thể scenario/quan sát quá nông; cần tăng chất lượng giả thuyết và negative tests.

**“Diễn tập cần quy trách nhiệm cá nhân khi sai.”** Mục tiêu là sửa hệ thống, quy trình, tool và hiểu biết; AAR có trách nhiệm rõ nhưng không khuyến khích che giấu lỗi.

## 39. Checklist tổ chức diễn tập sự cố bảo mật

- [ ] Có mục tiêu, threat model và những invariant bảo mật liên quan được ghi trước.
- [ ] Chọn đúng loại hình tabletop, sandbox, technical drill, game day hoặc exercise kết hợp.
- [ ] Charter có owner, scope, environment, permitted actions và prohibited actions.
- [ ] Đã nhận approval thật theo governance; không coi một boolean tự khai là phê duyệt.
- [ ] Có safety controller, stop signal, điều kiện dừng, rollback và phương án xử lý sự cố thật.
- [ ] Dùng dữ liệu, tài khoản, token, tenant và webhook/email sink giả, không dùng secret thật.
- [ ] Kiểm kê dependency và nguy cơ ảnh hưởng ngoài phạm vi trước inject.
- [ ] Có baseline SLO, IAM, identity, DB, backup, queue, audit và incident contact.
- [ ] Vai trò IC, SOC, SRE, service owner, observer, communications và approver rõ.
- [ ] Injects mô tả tín hiệu, thời điểm, mục tiêu quan sát, nhánh và tiêu chí dừng.
- [ ] Có timeline và event log tách rõ hành động mô phỏng với thay đổi đã thực thi.
- [ ] Đội triage phân biệt fact, hypothesis, unknown, scope và nguồn đáng tin.
- [ ] Diễn tập kiểm tra capability containment ở nơi thực thi, không chỉ control-plane command.
- [ ] Kiểm chứng least privilege, separation of duties và break-glass TTL/audit.
- [ ] Kịch bản bao phủ IdP/PDP/KMS/limiter/audit unavailability khi có liên quan.
- [ ] Không cho authn/authz lỗi trở thành allow-all hoặc static admin fallback.
- [ ] Restore point có provenance, integrity, schema, version và quyền/tenant đúng.
- [ ] Những revocations/credential changes sau snapshot không tự bị hồi sinh.
- [ ] Có fencing/epoch và phép thử writer cũ nếu hệ thống hỗ trợ failover.
- [ ] Queue replay, idempotency, payment receipts và artifact state được đối soát.
- [ ] Cache, index, preview, ZIP, signed URLs và các bản dẫn xuất có kiểm tra.
- [ ] Có test chéo tenant, direct storage và alternate routes chứ không chỉ API chính.
- [ ] Recovery modes được định nghĩa; không chuyển NORMAL khi gate bắt buộc FAIL/UNKNOWN.
- [ ] Có approval riêng khi mở write hoặc full-service trong các trường hợp cần.
- [ ] Audit bằng chứng của thao tác đặc quyền và mode transition đáp ứng chính sách độ bền.
- [ ] Truyền thông ghi đúng simulated/real, biết/không biết, scope và next update.
- [ ] Đo detection, triage, containment, actual RTO/RPO, safety và false positives.
- [ ] Các metric và log không chứa raw bearer token, private key hoặc nội dung khách hàng không cần.
- [ ] Ma trận test có PASS/FAIL/UNKNOWN/N/A dựa trên evidence, không suy đoán.
- [ ] Observer giữ timeline và các lựa chọn, kể cả đường không được thực hiện.
- [ ] Có AAR không đổ lỗi, phân tích root causes về công cụ/quy trình/thiết kế.
- [ ] Mỗi finding có owner, mức ưu tiên, tiêu chí sửa và kế hoạch retest.
- [ ] Kết thúc đã cleanup artifacts/permissions và xác minh môi trường test không ảnh hưởng hệ khác.
- [ ] Có lịch hoặc trigger diễn tập lại sau thay đổi hạ tầng/identity/key/backup/schema.
- [ ] Mọi rủi ro chưa chứng minh có owner; không ghi “fully resilient” từ một bài tập giới hạn.

## Kết luận

**Diễn tập sự cố bảo mật** là công cụ kiểm chứng việc một kiến trúc có thể **phát hiện, cô lập, xử lý và khôi phục về trạng thái an toàn** khi chịu lỗi kỹ thuật, vận hành hoặc hành vi đối kháng. Chất lượng diễn tập đến từ **giả thuyết rõ, scope an toàn, vai trò và quyền hạn thực, inject có mục đích, security invariants, bằng chứng quan sát, test side effects và action items được retest**, không phải từ mức độ kịch tính hay tốc độ đưa dashboard về xanh. Khi được triển khai từ tabletop đến sandbox technical drills có kiểm soát, bài tập phát hiện sớm các điểm yếu về **least privilege, fail secure, complete mediation, isolation, backup, revocation, fencing, audit và recovery gates**. Mục tiêu cuối cùng là cải thiện **resilience và recovery có thể chứng minh**, đồng thời không tự tạo sự cố thật hoặc mở rộng rủi ro dữ liệu trong quá trình luyện tập.
