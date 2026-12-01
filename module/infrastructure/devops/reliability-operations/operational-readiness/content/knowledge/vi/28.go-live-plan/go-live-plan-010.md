# Chuẩn bị phương án xử lý khi phát sinh tình huống ngoài kế hoạch

Kế hoạch go-live thường được xây dựng quanh một trình tự dự kiến: các nhóm hoàn thành pre-check, triển khai phiên bản, chuyển dữ liệu hoặc traffic, xác minh hành trình nghiệp vụ rồi bàn giao cho vận hành. Thực tế có thể đi chệch khỏi trình tự đó. Migration kéo dài hơn cửa sổ, dữ liệu đối soát không khớp, certificate không được nạp trên một region, vendor không phản hồi, người có quyền phê duyệt vắng mặt hoặc một thay đổi làm phát sinh lỗi ngoài phạm vi dự kiến. Nếu nhóm chỉ có timeline chính, họ dễ tiếp tục thao tác trong khi điều kiện an toàn đã thay đổi.

Phương án ứng phó tình huống ngoài kế hoạch (contingency plan) xác định trước cách nhận biết, đánh giá, quyết định và xử lý các sai lệch có thể làm gián đoạn cutover hoặc ảnh hưởng dịch vụ sau go-live. Phương án phải trả lời: điều gì kích hoạt hành động, ai có quyền dừng hoặc đổi hướng, cần bảo vệ trạng thái dữ liệu nào, lựa chọn phục hồi nào còn khả thi, ai cần được thông báo và điều kiện nào cho phép tiếp tục kế hoạch chính.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, contingency planning nối readiness evidence với khả năng điều phối khi thực tế khác dự kiến. Kế hoạch cần dựa trên dependency, RTO/RPO, SLI/SLO, runbook, ownership, vendor support và risk acceptance đã xác định. Nó phải đủ cụ thể để người trực có thể hành động dưới áp lực thời gian mà vẫn giữ được quyền kiểm soát, bằng chứng và tính toàn vẹn dữ liệu.

## 1. Phân biệt contingency, workaround, fallback, abort và rollback

Các thuật ngữ này có liên quan nhưng giải quyết những tình huống khác nhau.

| Khái niệm | Mục đích | Ví dụ |
|---|---|---|
| Contingency plan | Kế hoạch xử lý một tình huống ngoài dự kiến đã được nhận diện | Nếu migration không đạt checkpoint trước deadline, giữ write freeze và chuyển sang nhánh phục hồi dữ liệu |
| Workaround | Cách tạm thời duy trì một phần chức năng | Tạm xử lý thủ công một nhóm giao dịch khi integration bị gián đoạn |
| Fallback | Chuyển sang phương án hoặc thành phần thay thế | Route traffic về provider dự phòng đã được kiểm chứng |
| Abort | Dừng cutover trước khi hoàn tất và giữ hệ thống ở trạng thái an toàn đã xác định | Không chuyển traffic khi reconciliation thất bại |
| Rollback | Quay về trạng thái/version/config trước đó theo quy trình | Chuyển route về ứng dụng cũ khi phiên bản mới lỗi và dữ liệu vẫn tương thích |
| Recovery | Khôi phục dịch vụ hoặc dữ liệu sau gián đoạn | Restore backup, replay event và xác minh business state |
| Degraded operation | Duy trì chức năng cốt lõi với năng lực hoặc tính năng giảm | Tắt báo cáo phụ nhưng tiếp tục nhận đơn hàng |
| Escalation | Chuyển vấn đề đến vai trò có quyền hoặc chuyên môn cao hơn | Gọi incident commander, service owner hoặc vendor emergency support |

Contingency plan là cấu trúc bao quát; một nhánh trong kế hoạch có thể sử dụng workaround, fallback, abort, rollback hoặc recovery. Không giả định rollback luôn là lựa chọn đúng. Sau khi hệ thống mới đã nhận ghi dữ liệu, quay về phiên bản cũ có thể gây mất hoặc sai dữ liệu nếu schema và write path không tương thích.

## 2. Xác định mục tiêu và nguyên tắc ứng phó

Mục tiêu đầu tiên là bảo vệ con người, dữ liệu và dịch vụ; tiếp theo là duy trì chức năng quan trọng, khôi phục trạng thái kiểm soát và quyết định có tiếp tục go-live hay không.

Các nguyên tắc:

- **Bảo vệ trạng thái:** biết dữ liệu, traffic, queue, transaction và cấu hình đang ở trạng thái nào trước khi thao tác tiếp.
- **Dừng đúng lúc:** không tiếp tục bước có side effect khi precondition hoặc gate đã thất bại.
- **Quyền quyết định rõ:** người điều phối, technical lead và authority chấp nhận risk có vai trò khác nhau.
- **Hành động theo runbook:** ưu tiên thao tác đã thử và có giới hạn rõ.
- **Giữ bằng chứng:** ghi timestamp, trạng thái, quyết định, người thực hiện và kết quả.
- **Giảm blast radius:** khoanh vùng tenant, region, feature hoặc traffic cohort bị ảnh hưởng.
- **Giao tiếp nhất quán:** dùng một nguồn thông tin trạng thái và một đầu mối truyền thông.
- **Xác minh trước khi mở lại:** không coi process healthy là bằng chứng business flow đã phục hồi.
- **Không che giấu uncertainty:** nếu không biết transaction đã commit hay chưa, phải giữ trạng thái unknown và đối soát.
- **Học từ sai lệch:** cập nhật risk register, runbook, timeline và readiness criteria sau sự kiện.

## 3. Phân tích những gì có thể đi chệch khỏi kế hoạch

Bắt đầu bằng cách rà soát từng phase của cutover và hỏi điều gì có thể làm điều kiện bắt đầu, hành động hoặc kết quả không còn đúng.

### Nhóm tình huống

| Nhóm | Tình huống ngoài kế hoạch | Tác động có thể có |
|---|---|---|
| Thời gian/tiến độ | Task kéo dài, approval trễ, cửa sổ maintenance kết thúc | Không còn đủ thời gian xác minh hoặc rollback |
| Hạ tầng | Cluster, node, storage hoặc load balancer không sẵn sàng | Deployment/migration bị chặn hoặc mất capacity |
| Mạng/kết nối | DNS, TLS, firewall, route hoặc private endpoint lỗi | Service không kết nối được dependency |
| Dữ liệu | Backup không hợp lệ, migration lệch, replication lag cao | Mất tính toàn vẹn hoặc vượt RPO |
| Ứng dụng | Startup lỗi, regression, crash loop hoặc schema incompatibility | Traffic không thể phục vụ an toàn |
| Capacity | CPU, memory, connection, quota hoặc queue vượt giới hạn | Suy giảm diện rộng khi chuyển tải |
| Security/access | Credential sai, quyền thiếu, secret lộ hoặc policy block | Không thể thao tác hoặc phát sinh incident bảo mật |
| Vendor/partner | Provider outage, support không phản hồi, quota bị giới hạn | Dependency critical không sẵn sàng |
| Con người | Owner vắng mặt, approver không liên lạc được, thiếu SME | Quyết định hoặc thao tác bị đình trệ |
| Quy trình | Gate thiếu evidence, change freeze xung đột, nhầm phiên bản | Thực hiện sai thứ tự hoặc ngoài phạm vi |
| Người dùng/business | Traffic bất thường, giao dịch tăng, thông báo không đến | Tác động nghiệp vụ và support tăng |
| Bên ngoài | Sự cố khu vực, mất điện, thời tiết, quy định hoặc sự kiện đối tác | Cửa sổ cutover không còn an toàn |

Không cần viết một kịch bản riêng cho mọi lỗi nhỏ. Gom các tình huống có cùng trigger, tác động và cách xử lý; giữ riêng các tình huống có hậu quả hoặc nhánh phục hồi khác nhau.

## 4. Xác định critical scenario theo risk và dependency

Ưu tiên scenario dựa trên khả năng làm mất control, gây hại dữ liệu hoặc khiến service không thể vận hành.

Các câu hỏi:

- Điều gì có thể làm mất khả năng phục vụ chức năng cốt lõi?
- Điều gì có thể gây mất, trùng hoặc sai dữ liệu?
- Dependency nào là single point of failure?
- Bước nào có side effect khó đảo ngược?
- Tại thời điểm nào rollback không còn an toàn?
- Điều gì có thể khiến on-call không phát hiện hoặc không có quyền xử lý?
- Vendor hoặc approver nào nằm trên critical path?
- Nếu cửa sổ cutover kết thúc, hệ thống đang ở trạng thái nào?
- Có thể tiếp tục vận hành ở trạng thái hỗn hợp trong bao lâu?
- Sự kiện nào buộc phải chuyển sang incident management?

### Phân loại ưu tiên

- **Critical scenario:** có thể gây mất dữ liệu nghiêm trọng, compromise, gián đoạn diện rộng hoặc làm mất khả năng phục hồi.
- **High scenario:** có thể làm hỏng capability quan trọng, vượt RTO/RPO hoặc buộc dừng cutover.
- **Medium scenario:** gây chậm hoặc suy giảm có workaround đã kiểm chứng.
- **Low scenario:** tác động nhỏ, có thể xử lý trong hoạt động thường nhật.

Severity và likelihood cần theo risk taxonomy của tổ chức. Một sự kiện hiếm nhưng không thể phục hồi vẫn có thể là scenario bắt buộc phải có phương án.

## 5. Viết scenario dưới dạng có thể kích hoạt

Tên scenario như “database issue” quá rộng để điều phối. Mỗi scenario cần mô tả điều kiện, tín hiệu và phạm vi.

Một mô tả tốt gồm:

- **Scenario ID và tên:** định danh ổn định.
- **Phase:** trước cutover, trong migration, khi chuyển traffic hoặc hypercare.
- **Trigger:** điều kiện quan sát được khiến nhánh ứng phó bắt đầu.
- **Scope:** service, component, tenant, region hoặc workflow.
- **Expected state:** trạng thái an toàn cần giữ.
- **Immediate action:** hành động đầu tiên.
- **Decision owner:** người có quyền chọn nhánh.
- **Playbook:** runbook thao tác.
- **Exit criteria:** điều kiện kết thúc nhánh ứng phó.
- **Evidence:** log, metric, audit hoặc decision record.
- **Communication:** nhóm cần thông báo và nhịp cập nhật.

Ví dụ:

“Trong bước đồng bộ dữ liệu, replication lag vượt ngưỡng 90 giây liên tục trong 5 phút và không giảm sau hai checkpoint. Data Lead báo Cutover Lead, giữ write traffic theo cơ chế đã định, không chuyển traffic sang target, ghi lại replication position và gọi DBA. Decision authority chọn tiếp tục chờ trong buffer, giảm scope hoặc abort. Chỉ mở gate khi lag trở lại dưới ngưỡng và reconciliation đạt.”

Trigger phải đo được hoặc có cách xác minh. Tránh các từ “quá lâu”, “nhiều lỗi” nếu không có ngưỡng hoặc authority diễn giải.

## 6. Xác định trigger, threshold và stop condition

Trigger bắt đầu một nhánh ứng phó; stop condition ngăn hoạt động tiếp tục khi rủi ro vượt giới hạn. Hai loại này nên được định nghĩa trước.

Ví dụ trigger:

- Migration chưa đạt checkpoint tại thời điểm deadline.
- Error rate vượt ngưỡng trong observation window.
- SLI burn rate vượt guardrail.
- Replication lag hoặc queue age vượt giới hạn.
- Data reconciliation phát hiện mismatch.
- Không thể xác minh backup hoặc restore point.
- Vendor không xác nhận hỗ trợ trước mốc cần thiết.
- Primary và backup approver đều không sẵn sàng.
- Security alert hoặc credential exposure xuất hiện.
- Không còn đủ thời gian để rollback và xác minh trong cửa sổ.

### Threshold phải có ngữ cảnh

Mỗi threshold nên ghi metric, window, sample size, scope, nguồn telemetry và người xác nhận. Ví dụ, error rate 5% trên 20 request không tương đương 5% trên 100.000 request. Với traffic thấp, kết hợp synthetic test và business validation.

### Stop condition tổng thể

Dừng thao tác có side effect khi:

- Không biết trạng thái dữ liệu hoặc transaction.
- Evidence của gate critical không còn hợp lệ.
- Blast radius vượt phạm vi phê duyệt.
- Có nguy cơ mất dữ liệu hoặc phá vỡ consistency.
- Security incident cần được điều tra.
- Không có người có quyền quyết định.
- Rollback path đã mất hoặc không còn đủ thời gian thực hiện.
- Hệ thống vượt stop threshold về SLI, capacity hoặc dependency.
- Test/automation đang tác động nhầm target.

Dừng không đồng nghĩa tắt toàn bộ hệ thống. Giữ nguyên trạng thái an toàn, khoanh vùng và chuyển sang nhánh phù hợp.

## 7. Phân định quyền quyết định khi có sự cố

Trong tình huống bất ngờ, cần biết ai có thể dừng task, ai chọn phương án kỹ thuật, ai phê duyệt risk và ai truyền thông.

| Vai trò | Quyền/trách nhiệm |
|---|---|
| Cutover Lead | Điều phối, dừng tiến trình theo stop condition đã phê duyệt, triệu tập gate và cập nhật timeline |
| Incident Commander | Chỉ huy incident khi chuyển sang incident process, phân công và quản lý ưu tiên |
| Service Owner | Chịu trách nhiệm service outcome, readiness và đề xuất tiếp tục/hold |
| Technical Lead | Đề xuất và điều phối mitigation, rollback, failover hoặc recovery kỹ thuật |
| Data Lead | Đánh giá trạng thái dữ liệu, checkpoint, consistency và khả năng đảo ngược |
| Security Lead | Chỉ đạo nhánh security incident và containment theo policy |
| Business Owner | Đánh giá tác động nghiệp vụ và ưu tiên chức năng |
| Risk Approver | Chấp nhận residual risk hoặc exception trong thẩm quyền |
| Communications Lead | Phát hành cập nhật đã được xác nhận đến đúng audience |
| Scribe | Ghi timeline, decision, owner, action và evidence |
| Vendor Coordinator | Liên hệ provider, theo dõi case và escalation |

Một người có thể kiêm nhiều vai trò nhưng không được mơ hồ về authority. Cutover Lead có thể hold cutover theo stop condition; điều đó không tự động trao quyền chấp nhận rủi ro bảo mật hoặc dữ liệu cho họ.

### Khi không liên lạc được approver

Kế hoạch phải chỉ định alternate approver hoặc quy tắc hold. Không tự nâng quyền cho người đang có mặt. Nếu không có authority hợp lệ và hành động có thể gây hậu quả khó đảo ngược, giữ trạng thái an toàn và escalation theo governance.

## 8. Phân biệt contingency với incident management

Một sai lệch có thể được xử lý trong cutover coordination hoặc trở thành production incident. Cần có tiêu chí chuyển giao rõ.

- **Cutover deviation:** sai lệch được kiểm soát, chưa ảnh hưởng service hoặc vẫn nằm trong phạm vi cutover.
- **Operational incident:** dịch vụ production bị gián đoạn/suy giảm hoặc có nguy cơ vượt ngưỡng đã định.
- **Security/privacy incident:** có dấu hiệu compromise, lộ dữ liệu, credential hoặc truy cập trái phép; kích hoạt quy trình chuyên biệt.
- **Data integrity incident:** dữ liệu mất, sai, trùng hoặc không thể xác định trạng thái; cần data owner và incident command.
- **Safety/business critical event:** ảnh hưởng giao dịch hoặc nghĩa vụ cần escalation theo quy trình tương ứng.

Khi chuyển sang incident management, giữ liên kết với cutover record. Incident Commander điều phối ứng phó; Cutover Lead hỗ trợ timeline và quyết định trạng thái go-live. Không tiếp tục cutover chỉ vì đã có incident bridge.

## 9. Chọn hành động tức thời để ổn định tình hình

Hành động đầu tiên thường nhằm giảm tác động và bảo toàn trạng thái, không nhất thiết sửa xong nguyên nhân.

Các lựa chọn thường gặp:

- Hold: tạm dừng bước tiếp theo.
- Freeze: ngăn thay đổi hoặc ghi mới trong phạm vi được định nghĩa.
- Isolate: cô lập instance, tenant, region hoặc integration lỗi.
- Drain: ngừng nhận việc mới và hoàn tất/bàn giao công việc đang chạy.
- Disable: tắt feature hoặc integration qua cơ chế đã thử.
- Throttle: giới hạn traffic/concurrency để bảo vệ dependency.
- Queue: buffer công việc nếu semantics và capacity cho phép.
- Fail over: chuyển sang thành phần dự phòng đã kiểm chứng.
- Route back: chuyển traffic về hệ thống cũ khi tương thích.
- Preserve: giữ log, checkpoint, snapshot và evidence.
- Escalate: gọi authority, SME hoặc vendor.
- Communicate: phát thông báo trạng thái và next update.

Mỗi hành động cần chỉ rõ phạm vi, owner, quyền cần có và hậu quả phụ. Ví dụ, freeze write có thể bảo vệ consistency nhưng cũng làm queue tăng; throttle có thể bảo vệ database nhưng kéo dài thời gian xử lý.

## 10. Thiết kế các nhánh quyết định

Không nên có một lệnh “rollback nếu lỗi” cho mọi tình huống. Cần mô tả lựa chọn dựa trên trạng thái hệ thống.

~~~mermaid
flowchart TD
    A[Trigger ngoài kế hoạch] --> B[Hold bước có side effect]
    B --> C[Đánh giá impact và trạng thái dữ liệu]
    C --> D{Có nguy cơ an toàn, security hoặc data integrity?}
    D -->|Có| E[Containment và incident process]
    D -->|Không| F{Có thể tiếp tục an toàn trong buffer?}
    F -->|Có| G[Mitigate và kiểm tra lại gate]
    F -->|Không| H{Rollback còn an toàn và đã được thử?}
    H -->|Có| I[Phê duyệt và thực hiện rollback]
    H -->|Không| J[Chọn contingency/recovery khác]
    G --> K{Acceptance criteria đạt?}
    I --> L[Verify trạng thái cũ]
    J --> M[Giữ trạng thái an toàn, recovery/forward fix]
    E --> N[Incident command và communication]
    K -->|Có| O[Decision authority cho phép tiếp tục]
    K -->|Không| H
    L --> P[Đóng cutover hoặc lập kế hoạch mới]
    M --> P
    N --> P
~~~

Nhánh quyết định cần tính đến thời điểm cuối có thể rollback, dữ liệu đã ghi, external side effect, capacity, vendor và business window. Nếu chưa xác định được trạng thái, ưu tiên bảo toàn và đối soát trước khi ghi thêm.

## 11. Phương án khi tiến độ bị trễ hoặc cửa sổ kết thúc

Các task có thể kéo dài vì network chậm, vendor approval, data volume, retry hoặc kiểm tra cần thêm thời gian.

### Trigger

- Task critical vượt duration hoặc buffer.
- Critical path bị trễ làm mất cửa sổ maintenance.
- Không còn đủ thời gian để smoke test, reconciliation và rollback.
- Approver hoặc vendor support sắp hết giờ.
- Ca trực tiếp theo không có đủ người nhận bàn giao.

### Hành động

1. Ghi actual start/end và nguyên nhân trễ.
2. Cutover Lead hold task phụ thuộc và tính lại critical path.
3. Data/Technical Lead xác định trạng thái hiện tại và side effect đã xảy ra.
4. Kiểm tra còn đủ thời gian cho validation và rollback không.
5. Xem xét giảm scope hoặc chuyển sang maintenance window khác.
6. Thông báo business, support, vendor và người dùng theo plan.
7. Decision authority chọn continue, hold, abort hoặc reschedule.
8. Cập nhật timeline, owner, communication và risk register.

Không rút ngắn validation để bù thời gian. Nếu không còn đủ thời gian để xác minh và khôi phục an toàn, dừng cutover theo kế hoạch.

## 12. Phương án khi migration hoặc data reconciliation thất bại

Đây là nhóm tình huống có rủi ro cao vì dữ liệu có thể đã được sao chép, biến đổi hoặc ghi ở nhiều nơi.

### Trigger

- Backup/checkpoint không hợp lệ.
- Replication lag vượt ngưỡng.
- Migration job lỗi hoặc dừng giữa batch.
- Row count, checksum hoặc business invariant không khớp.
- Có duplicate, orphan hoặc missing record.
- Source và target cùng nhận write ngoài thiết kế.
- Không xác định được transaction nào đã commit.

### Hành động tức thời

- Hold traffic/write switch theo cơ chế đã định.
- Lưu checkpoint, offset, batch ID và migration log.
- Không chạy lại toàn bộ job khi chưa xác định idempotency.
- Xác định source of truth tại thời điểm lỗi.
- Khoanh vùng record hoặc partition bị ảnh hưởng.
- Gọi Data Lead, DBA, Application Owner và Scribe.
- Đánh giá RPO/RTO và khả năng tiếp tục.

### Nhánh xử lý

- **Resume:** chỉ khi job hỗ trợ checkpoint/resume và dữ liệu trước đó đã xác minh.
- **Retry batch:** chỉ khi thao tác idempotent hoặc có deduplication.
- **Reverse sync:** dùng khi target đã nhận write và có cơ chế đồng bộ ngược đã thử.
- **Restore:** khôi phục vào target cô lập, kiểm tra dữ liệu trước khi promote.
- **Reconcile/replay:** xác định chênh lệch và phát lại event theo thứ tự/semantics.
- **Abort:** giữ hệ thống cũ làm source of truth nếu chưa chuyển write và rollback còn an toàn.
- **Forward fix:** sửa target khi quay về nguồn cũ sẽ làm mất hoặc sai dữ liệu.

Không route traffic về database cũ khi target đã nhận write mà chưa có kế hoạch đồng bộ. Không xóa target hoặc backup để “làm lại” trước khi bảo toàn evidence và checkpoint.

## 13. Phương án khi deployment hoặc application startup thất bại

Lỗi deployment có thể do artifact, config, secret, schema, resource, permission hoặc dependency.

### Trigger

- Image/artifact digest không đúng.
- Startup hoặc readiness không đạt trong budget.
- Crash loop, OOM hoặc probe flapping.
- Schema/API incompatibility.
- Secret/certificate không hợp lệ.
- Migration script thất bại.
- Error rate hoặc latency vượt canary guardrail.

### Hành động

1. Hold rollout và ngừng tăng traffic.
2. Xác định version, config, secret reference và instance bị ảnh hưởng.
3. Kiểm tra deployment event, startup log và readiness.
4. Giữ replica/version đang healthy nếu có thể.
5. Đánh giá schema và dữ liệu đã thay đổi chưa.
6. Chọn rollback application, disable feature hoặc forward fix theo compatibility.
7. Kiểm tra smoke test và SLI sau hành động.
8. Chỉ tiếp tục rollout khi gate được xác nhận lại.

Nếu schema đã expand theo hướng backward-compatible, rollback application có thể an toàn. Nếu đã contract schema hoặc phát sinh data format mới, cần đánh giá trước khi quay lại.

## 14. Phương án khi network hoặc dependency không sẵn sàng

Một dependency có thể lỗi hoàn toàn hoặc chỉ suy giảm ở một vùng, một tenant hay một protocol.

### Trigger

- DNS lookup thất bại hoặc trả endpoint sai.
- TCP connect/read timeout hoặc connection reset tăng.
- TLS/mTLS handshake lỗi.
- Database/broker/cache không sẵn sàng.
- Provider trả rate limit hoặc 5xx.
- Network path chỉ lỗi một chiều.
- Dependency latency vượt timeout budget.

### Hành động

- Xác định tầng lỗi: DNS, network, TLS, protocol hay application.
- Hold traffic tăng thêm vào dependency lỗi.
- Throttle concurrency/retry để tránh overload.
- Kiểm tra provider status và network change.
- Chuyển sang degraded mode hoặc alternate endpoint nếu đã kiểm chứng.
- Ghi request ID và correlation ID an toàn.
- Mở vendor case theo entitlement nếu cần.
- Xác minh reconnect, queue drain và business flow sau phục hồi.

### Tránh retry storm

Retry phải có deadline, attempt limit, exponential backoff, jitter và retry budget. Khi dependency phục hồi, không để mọi instance reconnect hoặc replay backlog cùng lúc. Warm-up và replay cần giới hạn tốc độ.

## 15. Phương án khi security hoặc access phát sinh bất thường

Một vấn đề access có thể chỉ là permission thiếu, nhưng cũng có thể là credential compromise hoặc hành động trái phép. Không gộp hai loại này.

### Access gap trong cutover

Ví dụ operator không có quyền xem deployment history hoặc không thể truy cập production portal. Hành động:
- Hold thao tác cần quyền.
- Xác minh role và resource scope.
- Gọi IAM/Security owner theo escalation.
- Dùng alternate operator đã được phê duyệt nếu có.
- Không chia sẻ tài khoản hoặc cấp quyền admin rộng để vượt blocker.
- Ghi audit và cập nhật task owner.

### Security incident

Trigger có thể gồm:
- Secret/token xuất hiện trong log hoặc evidence.
- Credential bị dùng từ nguồn không xác định.
- Privileged action không có approval.
- Data exfiltration hoặc access anomaly.
- Certificate/key bị lộ hoặc nghi bị compromise.

Hành động:
1. Chuyển sang security incident process.
2. Hold cutover và bảo toàn audit/log.
3. Cô lập hoặc revoke credential theo chỉ đạo Security.
4. Đánh giá phạm vi, principal, resource và data.
5. Không xóa log hoặc tái sử dụng secret bị nghi compromise.
6. Dùng kênh restricted để phối hợp.
7. Chỉ tiếp tục sau khi Security authority xác nhận containment và điều kiện an toàn.

## 16. Phương án khi vendor hoặc partner không đáp ứng

Vendor có thể không sẵn sàng trong maintenance window, không xác nhận entitlement, chậm phản hồi hoặc gặp outage riêng.

### Chuẩn bị trước

- Support plan, severity mapping và account reference.
- Primary/backup contact và emergency channel.
- Vendor case template, internal incident ID và diagnostic checklist.
- Support window, timezone và escalation target.
- Alternate provider/fallback nếu có.
- Dữ liệu có thể chia sẻ và yêu cầu redaction.
- Người nội bộ theo dõi case.

### Khi vendor không phản hồi

- Mở case qua kênh chính thức và ghi case ID.
- Xác nhận severity/entitlement.
- Escalate theo support plan khi quá response target.
- Không chờ vendor nếu có mitigation an toàn trong quyền nội bộ.
- Giữ trạng thái degraded/hold nếu dependency critical chưa có phương án.
- Đánh giá reschedule hoặc giảm scope.
- Ghi rõ vendor response target không đồng nghĩa resolution time.

Nếu vendor là dependency critical và không có fallback đã kiểm chứng, không coi lời hứa hỗ trợ là bằng chứng readiness.

## 17. Phương án khi thiếu người, SME hoặc decision authority

Một kế hoạch phụ thuộc vào một cá nhân có thể thất bại khi người đó không liên lạc được trong cửa sổ cutover.

### Trigger

- Critical role không tham gia bridge đúng giờ.
- Primary approver không phản hồi.
- SME duy nhất không sẵn sàng.
- Người thực hiện không có quyền hoặc chưa được đào tạo.
- Ca trực kế tiếp không thể nhận bàn giao.
- Vendor coordinator hoặc communications owner vắng mặt.

### Hành động

- Kích hoạt backup đã được chỉ định.
- Kiểm tra quyền và competency trước khi giao task.
- Chuyển task cho người đủ năng lực theo RACI.
- Giảm scope nếu thiếu SME cho một feature/region.
- Hold thao tác không thể thực hiện an toàn nếu không có authority.
- Ghi lại thiếu hụt coverage và ảnh hưởng đến gate.

Không giao thao tác privileged hoặc data recovery cho người thay thế chưa được xác minh chỉ để giữ lịch.

### Single-person dependency

Với task critical, cần ít nhất một backup biết runbook và có quyền cần thiết. Diễn tập nên có tình huống primary unavailable để kiểm tra khả năng thay thế.

## 18. Phương án khi capacity hoặc traffic vượt dự báo

Traffic thực tế, batch replay hoặc reconnect có thể vượt dự báo.

Trigger:
- CPU/memory/connection saturation vượt guardrail.
- Queue lag hoặc oldest message age tăng nhanh.
- Provider quota/rate limit gần ngưỡng.
- Error rate/latency tăng khi tăng cohort.
- Autoscaler không tăng kịp hoặc scale-out làm dependency quá tải.

Hành động:
- Dừng tăng traffic.
- Throttle hoặc giảm cohort theo feature/routing policy.
- Tắt workload phụ hoặc feature không critical theo runbook.
- Giới hạn batch/replay concurrency.
- Scale theo capacity plan đã thử và kiểm tra quota.
- Theo dõi SLI cùng business success.
- Chỉ tăng lại khi headroom và dependency load ổn định.

Không tăng đồng thời replica, connection pool và retry concurrency nếu chưa tính tổng tải lên database/provider.

## 19. Phương án khi communications hoặc monitoring bị gián đoạn

Cutover có thể mất khả năng điều phối nếu bridge, chat, paging hoặc dashboard không hoạt động.

### Communications outage

- Chuẩn bị kênh dự phòng ngoài hệ thống chính.
- Có danh sách role/contact và cách xác minh người nhận.
- Chỉ định người phát thông báo.
- Ghi timestamp và quyết định ở một nguồn record thay thế.
- Chuyển sang voice/phone tree theo policy nếu bridge lỗi.
- Khi kênh chính phục hồi, đồng bộ timeline và decision log.

### Monitoring outage

Nếu telemetry không đủ để xác nhận gate:
- Dừng tăng traffic.
- Dùng synthetic/black-box check độc lập nếu đã được phê duyệt.
- Kiểm tra log/audit và business transaction.
- Xác định thời gian telemetry bị thiếu.
- Khôi phục pipeline và kiểm tra data gap.
- Không kết luận pass chỉ vì không thấy alert.

Monitoring không có dữ liệu là trạng thái unknown, không phải trạng thái healthy.

## 20. Xác định thời điểm cuối có thể rollback

Rollback có thể mất tính khả thi khi dữ liệu hoặc side effect đã vượt khỏi trạng thái có thể đảo ngược.

Đối với từng phase, ghi:
- Trạng thái dữ liệu trước/sau.
- Hệ thống nào là source of truth.
- Có write nào đã xảy ra ở target không?
- Có event, payment, email hoặc webhook đã phát ra ngoài không?
- Schema có còn backward-compatible không?
- Có thể reverse sync hoặc replay không?
- Backup/checkpoint nào còn hợp lệ?
- Thời gian rollback thực tế và thời gian validation.
- Người có quyền quyết định.

### Rollback boundary

Có thể xác định các boundary như:
- Trước khi chuyển write.
- Sau khi chuyển traffic nhưng chưa phát sinh write.
- Sau khi target nhận write nhưng còn dual-write/reverse sync.
- Sau khi phát sinh external side effect không thể đảo ngược.
- Sau khi nguồn cũ bị decommission hoặc dữ liệu bị xóa.

Tại mỗi boundary, chỉ rõ lựa chọn còn khả thi. Nếu rollback không còn an toàn, contingency có thể là forward fix, isolate, restore vào target mới hoặc duy trì degraded mode.

## 21. Quản lý dữ liệu và giao dịch có kết quả không xác định

Mất kết nối hoặc timeout không chứng minh giao dịch chưa commit. Kế hoạch phải có cách xác định trạng thái và tránh side effect trùng.

Các bước:
1. Giữ operation ID, idempotency key và correlation ID.
2. Không gửi lại như giao dịch mới.
3. Query trạng thái từ source of truth hoặc provider.
4. Đối soát event, database, outbox/inbox và webhook.
5. Retry cùng idempotency key nếu protocol hỗ trợ.
6. Đưa giao dịch không xác định vào reconciliation queue.
7. Có người chịu trách nhiệm xử lý exception.
8. Xác nhận final state trước khi mở lại write/traffic.

Với payment, fulfillment hoặc notification, có thể không thể “rollback” side effect đã xảy ra bên ngoài. Cần quy trình compensate hoặc reconcile có business approval.

## 22. Communication plan cho tình huống ngoài kế hoạch

Mỗi scenario cần chỉ rõ ai được thông báo, kênh nào và nhịp cập nhật. Không chờ có nguyên nhân gốc mới thông báo tình trạng ảnh hưởng.

### Audience

- Cutover bridge và các task owner.
- Service owner, SRE/on-call và incident command.
- Business owner và operation team.
- Service desk/support và customer success.
- Người dùng/khách hàng bị ảnh hưởng.
- Vendor/partner.
- Security/privacy/legal khi cần.
- Management hoặc risk authority.

### Nội dung cập nhật

- Tình trạng hiện tại và phạm vi đã xác minh.
- Tác động đến service hoặc người dùng.
- Hành động đang thực hiện.
- Quyết định hold/continue/rollback/contingency.
- Điều gì chưa biết hoặc đang điều tra.
- Hành động người dùng cần thực hiện.
- Kênh hỗ trợ và thời điểm cập nhật tiếp theo.

Dùng ngôn ngữ thực tế, không suy đoán nguyên nhân hoặc cam kết thời gian phục hồi khi chưa có căn cứ. Communications Lead phát hành thông tin đã được Incident Commander/Cutover Lead xác nhận theo policy.

## 23. Thiết kế contingency playbook

Một playbook phải giúp người thực hiện nhận biết nhánh và hành động mà không cần suy luận lại toàn bộ kế hoạch.

### Cấu trúc playbook

| Trường | Nội dung |
|---|---|
| Scenario ID/name | Định danh và mô tả |
| Phase/scope | Khi nào và phần nào bị ảnh hưởng |
| Trigger | Metric/event/condition và threshold |
| Severity | Mức impact và escalation |
| First responder | Role nhận trigger |
| Decision authority | Người quyết định nhánh |
| Immediate containment | Hành động giữ trạng thái an toàn |
| Diagnostic steps | Cách xác định nguyên nhân/phạm vi |
| Branches | Continue, wait, reduce scope, fallback, abort, rollback hoặc recovery |
| Preconditions | Quyền, backup, resource và dependency |
| Stop conditions | Khi nào phải dừng thao tác |
| Communication | Audience, channel, cadence |
| Exit criteria | Điều kiện phục hồi và trở lại kế hoạch |
| Evidence | Timestamp, logs, metrics, approval và decision |
| Owner/review date | Người duy trì playbook và ngày review |

### Trình tự vận hành

1. Xác nhận trigger và scope.
2. Thông báo Cutover Lead/Incident Commander.
3. Hold bước tiếp theo có side effect.
4. Bảo toàn trạng thái và evidence.
5. Đánh giá impact, data state và rollback boundary.
6. Chọn nhánh theo authority.
7. Thực hiện containment/mitigation.
8. Xác minh outcome.
9. Cập nhật communications và timeline.
10. Quyết định resume, reschedule, rollback hoặc chuyển incident.
11. Ghi action và lessons learned.

## 24. Ví dụ contingency matrix cho go-live

| Scenario | Trigger | Hành động đầu tiên | Decision/owner | Hướng xử lý |
|---|---|---|---|---|
| Migration trễ | Không đạt checkpoint trước deadline | Hold traffic switch, lưu checkpoint | Cutover Lead + Data Lead | Chờ trong buffer, giảm scope hoặc reschedule |
| Reconciliation mismatch | Count/checksum/business invariant sai | Giữ write freeze, bảo toàn source/target | Data Lead + Service Owner | Reconcile, replay, restore hoặc abort |
| App startup failure | Readiness không đạt trong budget | Dừng rollout, giữ healthy replica | Technical Lead | Fix forward hoặc rollback nếu schema cho phép |
| Dependency outage | Timeout/5xx vượt threshold | Throttle, giữ cohort, kiểm tra provider | Incident/Cutover Lead | Degraded mode, fallback hoặc hold |
| Certificate mismatch | TLS handshake fail ở một region | Ngừng route vào endpoint lỗi | Security/Platform Lead | Sửa chain/config, chuyển endpoint đã xác minh |
| Vendor không phản hồi | Quá response target hoặc emergency channel không dùng được | Mở/escalate case, giữ trạng thái an toàn | Vendor Coordinator + Service Owner | Internal workaround, reschedule hoặc no-go |
| Approver vắng mặt | Không có decision authority tại gate | Hold gate | Cutover Lead | Gọi alternate approver hoặc reschedule |
| Credential exposure | Secret xuất hiện ngoài secret store | Hold cutover, bảo toàn audit | Security Lead | Contain, revoke/rotate, incident response |
| Capacity overload | SLI/saturation vượt guardrail | Dừng tăng traffic, throttle | SRE/Technical Lead | Giảm cohort, scale có kiểm soát hoặc rollback |
| Monitoring outage | Không có telemetry cần cho gate | Hold traffic increase | SRE Lead | Khôi phục telemetry hoặc dùng verification độc lập đã duyệt |
| Communication outage | Bridge/chat chính không dùng được | Chuyển kênh dự phòng | Cutover Lead | Voice/phone tree và đồng bộ decision log |
| Không thể rollback | Target đã nhận write không tương thích nguồn cũ | Giữ target, dừng thao tác tiếp | Service/Data Owner | Forward fix, reconcile hoặc recovery path |

Bảng này là điểm bắt đầu. Mỗi scenario critical cần một playbook riêng với command, quyền, threshold và test evidence cụ thể của service.

## 25. Bảo đảm nguồn lực, quyền và công cụ sẵn sàng

Một phương án chỉ khả thi nếu có người, quyền và công cụ để thực hiện.

Kiểm tra:
- Primary/secondary on-call và backup role.
- Incident Commander, Cutover Lead, scribe và communications.
- SME cho database, network, security, application và vendor.
- Production access, JIT/break-glass và approver.
- Backup/restore tooling và target capacity.
- Traffic routing, feature flag và isolation control.
- Monitoring, paging và kênh dự phòng.
- Vendor entitlement và account support.
- Runbook, contact list và decision authority.
- Dữ liệu thử nghiệm và evidence storage.

Với mỗi action privileged, xác định người có quyền và phương thức audit. Không để phương án dựa vào một tài khoản dùng chung hoặc một cá nhân không có backup.

## 26. Diễn tập và kiểm chứng contingency

Có tài liệu không chứng minh phương án có thể thực hiện. Cần chọn cách diễn tập phù hợp với mức độ rủi ro.

| Hình thức | Mục tiêu | Giới hạn |
|---|---|---|
| Tabletop | Kiểm tra trigger, decision, role và communication | Không chứng minh thao tác kỹ thuật |
| Walkthrough | Người thực hiện lần theo runbook và quyền | Không luôn kiểm tra behavior thực tế |
| Simulation | Kiểm tra workflow, alert và routing trong môi trường mô phỏng | Phụ thuộc độ trung thực của môi trường |
| Technical drill | Thực hiện failover, restore, routing hoặc credential change | Cần scope, approval và rollback rõ |
| Game day | Kiểm tra phối hợp end-to-end trong điều kiện có kiểm soát | Không bao phủ mọi failure mode |

### Tiêu chí kiểm chứng

- Trigger được phát hiện đúng.
- Alert đến đúng người và backup.
- Decision authority được xác định.
- Hold/containment không tạo thêm side effect.
- Người thực hiện có quyền và runbook phù hợp.
- Nhánh được chọn khả thi trong thời gian yêu cầu.
- Data invariant và service SLI được giữ.
- Communication đúng audience và cadence.
- Exit criteria được xác nhận.
- Evidence và action được lưu đầy đủ.

### Kiểm thử nhánh khó

Ưu tiên diễn tập:
- Primary unavailable.
- Vendor không phản hồi.
- Rollback boundary đã vượt qua.
- Data state unknown.
- Monitoring/communication channel unavailable.
- Nhiều dependency lỗi đồng thời.
- Ca trực thay đổi giữa cutover.
- Contingency đầu tiên cũng thất bại.

Không inject lỗi trên production nếu chưa có quy trình và authority riêng. Với production game day, cần scope, blast radius, stop condition, observer và rollback được phê duyệt.

## 27. Theo dõi thời gian, RTO/RPO và cửa sổ phục hồi

Contingency phải khả thi trong thời gian còn lại của cutover và mục tiêu phục hồi.

Ghi:
- Thời gian phát hiện.
- Thời gian xác nhận impact.
- Thời gian ra quyết định.
- Thời gian bắt đầu containment.
- Thời gian thực hiện fallback/rollback/recovery.
- Thời gian xác minh business flow.
- RTO thực tế so với mục tiêu.
- RPO thực tế và mốc dữ liệu có thể mất.
- Thời gian vendor response nếu phụ thuộc.
- Thời gian còn lại của maintenance window.

Không nhầm response time với resolution time. Nếu vendor phản hồi trong SLA nhưng khôi phục mất nhiều giờ, service vẫn có thể vượt RTO.

### Cửa sổ rollback

Tại mỗi phase, tính thời gian cần để:
- Dừng write/traffic.
- Chốt checkpoint.
- Chuyển route/config.
- Restore hoặc reverse sync nếu cần.
- Kiểm tra data consistency.
- Chạy smoke/business test.
- Thông báo người dùng.

Nếu thời gian còn lại nhỏ hơn thời gian cần thiết để rollback và xác minh, không tiếp tục sang phase rủi ro cao hơn.

## 28. Quản lý trạng thái hỗn hợp và degraded operation

Trong phased cutover, hệ thống cũ và mới có thể cùng hoạt động. Khi một nhánh lỗi, cần biết trạng thái hỗn hợp có được hỗ trợ hay không.

Xác định:
- Version nào có thể tương tác với version nào.
- Schema/API compatibility.
- Event format và ordering.
- Session affinity và shared state.
- Data ownership giữa hai hệ thống.
- Write path và conflict resolution.
- Feature flag và cohort mapping.
- Thời gian tối đa giữ trạng thái hỗn hợp.
- Điều kiện quay về trạng thái đơn nhất.

### Degraded mode

Nếu chức năng phụ lỗi, có thể giữ chức năng cốt lõi. Phải ghi:
- Feature nào bị tắt.
- Người dùng/tenant nào bị ảnh hưởng.
- Dữ liệu hoặc giao dịch nào được queue.
- Giới hạn thời gian và capacity.
- Cách khôi phục/replay.
- Người phê duyệt và communication.
- Điều kiện thoát degraded mode.

Không gọi trạng thái “degraded” là an toàn nếu không có giới hạn backlog, data retention và owner xử lý.

## 29. Ghi decision log và evidence khi ứng phó

Khi sự kiện xảy ra, timeline cần cho phép người khác tái dựng vì sao nhóm chọn một nhánh.

Ghi:
- Timestamp và timezone.
- Scenario/trigger.
- Service/version/environment/scope.
- Metric/log hoặc evidence quan sát.
- Trạng thái dữ liệu và traffic.
- Người báo, người quyết định và người thực hiện.
- Các lựa chọn đã cân nhắc.
- Decision và rationale.
- Action, kết quả và side effect.
- Communication đã gửi.
- Exit criteria và người xác nhận.
- Open risk/action và next checkpoint.

Phân biệt facts, hypotheses và assumptions. Không ghi phỏng đoán thành nguyên nhân gốc. Nếu evidence được thu từ production, bảo vệ dữ liệu nhạy cảm và giữ link theo policy.

## 30. Cập nhật kế hoạch sau khi dùng contingency

Sau khi nhánh ứng phó kết thúc:
1. Xác nhận service/data state.
2. Xác nhận ownership và monitoring đã trở lại bình thường.
3. Đối soát transaction, queue và external side effect.
4. Đóng incident hoặc chuyển sang problem management.
5. Ghi finding và root cause.
6. Cập nhật timeline, risk register và dependency map.
7. Sửa contingency playbook nếu trigger/nhánh không đúng.
8. Giao corrective action có owner, deadline và acceptance criteria.
9. Diễn tập lại các nhánh quan trọng.
10. Cập nhật readiness decision và handover.

Nếu contingency đã được dùng trong production, không chỉ sửa tài liệu. Xác minh biện pháp có hiệu quả và không tạo risk mới.

## 31. Mẫu contingency record

Có thể quản lý từng scenario bằng ticket, runbook hoặc cấu trúc dữ liệu tương đương.

~~~yaml
scenario:
  id: CUT-CONT-DB-001
  name: "Replication lag vượt ngưỡng trước khi chuyển write"
  phase: data-cutover
  scope:
    service: order-service
    environment: production
    target: order-db-new
  trigger:
    metric: replication_lag_seconds
    condition: "greater_than 90 for 5 minutes"
    source: "database-monitoring"
  severity: high
  expected_safe_state:
    - "Traffic chưa được chuyển sang target"
    - "Source database vẫn là source of truth"
    - "Checkpoint và replication position được bảo toàn"
  immediate_actions:
    - "Hold traffic switch"
    - "Capture replication status and migration checkpoint"
    - "Notify Cutover Lead and Data Lead"
  decision_authority: service-owner
  branches:
    - name: wait-within-buffer
      condition: "lag decreases and remaining window is sufficient"
      exit_criteria: "lag below approved threshold and reconciliation passes"
    - name: abort-cutover
      condition: "deadline reached or lag remains outside threshold"
      exit_criteria: "source remains authoritative and no target write is active"
  stop_conditions:
    - "Unknown write state"
    - "Source/target consistency cannot be established"
  communication:
    owner: communications-lead
    channel: cutover-bridge
    cadence: "every 15 minutes while active"
  evidence:
    - "replication metrics"
    - "migration checkpoint"
    - "decision log"
  owner: database-service-owner
  last_exercised: "2026-10-12"
  review_due: "2027-01-12"
~~~

Ví dụ minh họa; ngưỡng, tên metric, quyền và nhánh phải được thay bằng giá trị đã phê duyệt cho hệ thống thực. Không đưa credential hoặc dữ liệu production nhạy cảm vào playbook.

## 32. Ví dụ: vendor payment provider outage trong cửa sổ go-live

Một service chuyển payment integration sang provider mới. Sau khi chuyển cohort đầu, provider bắt đầu trả timeout và 5xx. Một số request có thể đã được provider xử lý nhưng response không về được ứng dụng.

### Trigger và containment

- Error rate của payment authorization vượt guardrail.
- Provider status page báo degradation ở region liên quan.
- Synthetic payment transaction thất bại.
- Cutover Lead dừng tăng cohort.
- Payment Technical Lead giữ request có trạng thái unknown trong reconciliation queue.
- Communications Lead thông báo tình trạng đã xác minh; không khẳng định giao dịch thất bại khi chưa biết trạng thái.

### Quyết định

Service Owner và Business Owner đánh giá:
- Provider cũ còn được phép nhận traffic không?
- Credential và endpoint cũ còn hoạt động không?
- Có giao dịch đã capture/authorize ở provider mới không?
- Có thể route lại mà không tạo duplicate payment không?
- Vendor support đã nhận case và severity chưa?

Nếu chưa có idempotency/reconciliation evidence, không chuyển lại toàn bộ traffic chỉ để giảm error rate.

### Phục hồi

- Query trạng thái giao dịch theo provider reference.
- Đối soát request/response/webhook.
- Route giao dịch mới về provider đã xác minh nếu policy cho phép.
- Giữ các giao dịch unknown trong queue.
- Kiểm tra settlement và duplicate side effect.
- Chỉ mở lại cohort khi synthetic và business validation đạt.
- Ghi vendor case, decision, reconciliation và risk còn lại.

## 33. Ví dụ: rollback không còn an toàn sau khi target đã nhận write

Một ứng dụng mới đã nhận traffic trong 20 phút và ghi dữ liệu vào schema mới. Sau đó phát hiện lỗi xử lý một loại đơn hàng. Phiên bản cũ không hiểu một số field mới và không thể đọc toàn bộ record.

### Hành động

1. Dừng tăng traffic và giữ lại cohort hiện tại.
2. Xác định loại record và số lượng đã được ghi theo schema mới.
3. Không route toàn bộ traffic về phiên bản cũ.
4. Data Lead xác định khả năng reverse transform hoặc dual-read.
5. Technical Lead đánh giá forward fix nhỏ có thể khắc phục không.
6. Business Owner đánh giá chức năng nào cần tạm disable.
7. Incident Commander điều phối nếu đã ảnh hưởng production.
8. Chọn forward fix, isolate feature hoặc recovery vào target tương thích.
9. Reconcile dữ liệu và xác minh business invariant.
10. Chỉ sau đó mới quyết định chuyển traffic hoặc giữ trạng thái hiện tại.

Bài học là rollback boundary phải được ghi trước go-live. Một kế hoạch chỉ có nút “revert version” không đủ khi dữ liệu đã thay đổi.

## 34. Những sai lầm thường gặp

- **Chỉ có một nhánh rollback:** bỏ qua trường hợp rollback không còn an toàn.
- **Trigger mơ hồ:** không biết lúc nào phải hold hoặc escalation.
- **Không chỉ định decision authority:** bridge tranh luận nhưng không ai có quyền quyết định.
- **Tiếp tục cutover khi evidence thiếu:** biến uncertainty thành rủi ro production.
- **Không bảo toàn checkpoint:** mất khả năng resume hoặc reconciliation.
- **Retry migration vô hạn:** tạo duplicate hoặc làm dữ liệu sai thêm.
- **Route về hệ thống cũ sau khi target đã nhận write:** có thể mất dữ liệu hoặc split-brain.
- **Chờ vendor mà không có internal mitigation:** kéo dài impact dù có workaround an toàn.
- **Không có backup owner:** một người vắng mặt làm cả cutover đình trệ.
- **Tắt alert để giảm noise:** mất khả năng phát hiện sự cố thật.
- **Thông báo nguyên nhân chưa xác minh:** gây hiểu nhầm và mất tin cậy.
- **Coi monitoring outage là healthy:** không có telemetry đồng nghĩa chưa thể xác minh.
- **Không tính thời gian rollback và validation:** hết cửa sổ trước khi khôi phục.
- **Không diễn tập nhánh khó:** playbook tồn tại nhưng operator không biết dùng.
- **Không ghi trạng thái unknown của giao dịch:** retry có thể tạo side effect trùng.
- **Kết thúc contingency mà không cập nhật risk:** cùng một sai lệch có thể lặp lại.

## 35. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận tổ chức đã nhận diện tình huống ngoài kế hoạch quan trọng và có thể thực hiện phương án tương ứng.

| Nhóm bằng chứng | Nội dung | Câu hỏi review |
|---|---|---|
| Scenario inventory | Scenario, phase, scope, impact và owner | Những gì có thể làm cutover mất an toàn đã được nhận diện chưa? |
| Trigger/threshold | Metric, event, window, source và stop condition | Người trực biết khi nào phải kích hoạt nhánh không? |
| Decision authority | Cutover Lead, Incident Commander, approver và alternate | Ai được quyền hold, rollback hoặc accept risk? |
| Playbook | Immediate action, branches, preconditions và exit criteria | Người thực hiện có thể làm theo từng bước không? |
| Data protection | Checkpoint, source of truth, idempotency và reconciliation | Có giữ được dữ liệu khi trạng thái không xác định không? |
| Rollback boundary | Thời điểm cuối rollback an toàn và phương án sau boundary | Có biết khi nào cần forward fix/recovery thay vì rollback không? |
| Dependency/vendor | Contact, entitlement, fallback và support evidence | Có phương án khi vendor/dependency không đáp ứng không? |
| People/coverage | Primary/backup, SME, authority và access | Có đủ người và quyền trong cửa sổ cutover không? |
| Communication | Audience, channel, cadence và message owner | Người dùng và stakeholder có được cập nhật nhất quán không? |
| Monitoring | SLI/SLO, guardrail, alert và telemetry fallback | Có thể phát hiện impact và xác minh recovery không? |
| Rehearsal | Tabletop, simulation, technical drill và findings | Nhánh quan trọng đã được thử chưa? |
| Decision/evidence log | Timestamp, action, rationale, approval và result | Có thể tái dựng quyết định khi xảy ra sai lệch không? |
| Residual risk | Gap, workaround, owner, deadline và approver | Rủi ro còn lại có được chấp nhận đúng thẩm quyền không? |
| Post-event action | Root cause, corrective action và retest | Bài học có được chuyển thành cải tiến không? |

### Câu hỏi review trước go-live

- Các scenario được chọn có bao phủ critical dependency, dữ liệu, người, vendor và communications không?
- Trigger và threshold có thể đo/quan sát và có nguồn telemetry không?
- Stop condition có rõ và được liên kết với quyền hold không?
- Có decision authority và alternate cho từng tình huống critical không?
- Playbook có immediate action, nhánh, exit criteria và evidence không?
- Data source of truth, checkpoint và unknown transaction handling có rõ không?
- Rollback boundary có được xác định theo từng phase và trạng thái write không?
- Có phương án khi rollback không an toàn hoặc vendor không phản hồi không?
- Fallback/degraded mode có capacity, owner và giới hạn không?
- Primary/backup/SME có đủ quyền và đã được xác minh không?
- Kênh communication dự phòng và monitoring fallback có sẵn không?
- Scenario critical đã được diễn tập và có kết quả retest không?
- RTO/RPO và cửa sổ rollback có thực tế không?
- Risk còn lại có owner, guardrail, deadline và approval không?
- Decision log, evidence và post-event action có được quản lý không?

## 36. Checklist chuẩn bị phương án ứng phó trước go-live

1. Đã phân biệt contingency, workaround, fallback, abort, rollback và recovery chưa?
2. Scenario có ID, phase, scope, impact và owner rõ ràng không?
3. Trigger/threshold có metric, window, source và điều kiện xác minh không?
4. Stop condition có thể kích hoạt trước khi blast radius vượt giới hạn không?
5. Decision authority và alternate approver đã được chỉ định chưa?
6. Immediate containment có bảo toàn dữ liệu và trạng thái hệ thống không?
7. Có nhánh continue, wait, reduce scope, degraded mode, fallback, abort và recovery phù hợp không?
8. Data source of truth, checkpoint, idempotency và reconciliation đã được xác định chưa?
9. Rollback boundary có ghi rõ thời điểm cuối an toàn và phương án sau boundary không?
10. Dependency, vendor, quota và emergency support có fallback/escalation không?
11. Primary/secondary on-call, SME, communications và scribe có coverage không?
12. Production access, JIT/break-glass và audit đã được xác minh không?
13. Communication plan có audience, channel dự phòng, cadence và owner không?
14. Monitoring outage có verification path thay thế đã được phê duyệt không?
15. RTO/RPO, recovery duration và maintenance window có đủ thời gian cho validation không?
16. Playbook có precondition, action, expected result, exit criteria và evidence không?
17. Scenario critical đã được tabletop/simulation/technical drill chưa?
18. Stop/abort/rollback đã được diễn tập trong phạm vi an toàn chưa?
19. Residual risk có owner, approver, expiry và guardrail không?
20. Sau khi dùng contingency có quy trình cập nhật finding, risk, runbook và retest không?

Chuẩn bị phương án xử lý khi phát sinh tình huống ngoài kế hoạch giúp nhóm go-live kiểm soát những thời điểm mà trình tự dự kiến không còn phù hợp. Khi scenario có trigger rõ, quyền quyết định được phân định, trạng thái dữ liệu được bảo toàn, từng nhánh có hành động và tiêu chí thoát, còn con người, vendor, monitoring và communication đều có phương án dự phòng, tổ chức có thể dừng, phục hồi hoặc tiếp tục một cách có căn cứ và bàn giao production an toàn.

