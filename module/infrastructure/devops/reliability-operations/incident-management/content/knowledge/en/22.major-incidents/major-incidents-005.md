# Quản lý quyết định có chi phí lớn hoặc khó đảo ngược

Trong một sự cố thanh toán nghiêm trọng, nhóm kỹ thuật phát hiện dữ liệu replica có thể chậm hơn primary. Một đề xuất là failover database ngay để khôi phục khả năng ghi. Một đề xuất khác là dừng ghi giao dịch, kiểm tra replication lag và xác định nguồn dữ liệu chuẩn trước khi chuyển vai trò. Cả hai phương án đều có chi phí: chờ đợi kéo dài gián đoạn; failover sai có thể làm mất các giao dịch đã xác nhận, tạo split-brain hoặc khiến việc đối soát phức tạp hơn. Trong cùng thời điểm, một nhóm muốn xóa queue backlog để giải phóng tài nguyên, nhóm khác đề xuất phát lại toàn bộ message. Nếu thao tác sai, hậu quả có thể lan sang tiền, đơn hàng và niềm tin khách hàng.

Đây là lúc Incident Commander (IC) phải nhận diện một loại quyết định đặc biệt: **quyết định có chi phí lớn, blast radius rộng hoặc khó đảo ngược**. Các quyết định ấy thường xuất hiện khi đội chịu áp lực thời gian, thông tin chưa đầy đủ, nhiều chủ sở hữu cùng tham gia và một thao tác có thể làm thay đổi trạng thái dữ liệu hoặc quyền kiểm soát. Chúng không thể được xử lý như một truy vấn read-only hay một lần restart instance đã có runbook an toàn.

Bài học thuộc chương **Sự cố nghiêm trọng** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Trọng tâm ở đây là **nhận diện quyết định khó đảo ngược, chọn đúng người có thẩm quyền, đánh giá hậu quả và phương án thay thế, giữ lại lựa chọn khi có thể, triển khai theo từng bước có kiểm soát và xác minh kết quả trước khi tiếp tục**.

> **Nguyên tắc:** Khi một hành động có thể gây mất dữ liệu, thay đổi trạng thái tài chính, làm mất khả năng phục hồi, mở rộng quyền truy cập hoặc tạo cam kết bên ngoài, hãy **làm rõ quyết định trước khi làm rõ lệnh**. Xác định mục tiêu, nguồn chứng cứ, phạm vi, người có quyền, điều kiện an toàn, stop condition, phương án bù/khôi phục và cách xác minh. Áp lực thời gian có thể rút ngắn quá trình đánh giá, nhưng không tự tạo ra quyền vượt qua các safety gates bắt buộc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện quyết định có chi phí cao hoặc khó đảo ngược trong major incident, kể cả khi nó được mô tả như một thao tác kỹ thuật nhỏ.
2. Phân biệt hành động dễ đảo, có thể bù trừ, chỉ đảo được một phần và không thể đảo ngược thực tế.
3. Đánh giá hậu quả của hành động và hậu quả của việc chờ: data loss, duplicate transaction, security exposure, downtime, quota/capacity, chi phí tài chính và cam kết bên ngoài.
4. Xác định người đề xuất, người đánh giá rủi ro, người phê duyệt, người thực thi, người xác minh và người nhận thông tin.
5. Dùng decision brief có mục tiêu, lựa chọn, evidence, giả định, confidence, dependencies, scope, trade-offs và thời điểm review.
6. Giữ lại *option value* bằng cách chia nhỏ phạm vi, thử theo cohort, snapshot có kiểm chứng, canary hoặc hành động tạm thời trong giới hạn được duyệt.
7. Thiết kế preconditions, stop conditions, rollback/compensating action và recovery plan phù hợp từng loại thao tác.
8. Quản lý các quyết định về database failover/restore, schema migration, queue replay/deletion, credential rotation, traffic shift và thông báo công khai.
9. Ra quyết định dưới bất định mà không nhầm “đã được phê duyệt” với “đã an toàn” hoặc “đã thực hiện”.
10. Ghi lịch sử quyết định để ca sau tiếp tục, hậu kiểm không đổ lỗi và cải tiến runbook/diễn tập.

## 2. Nhận diện quyết định có chi phí lớn hoặc khó đảo ngược

### 2.1. Đừng đánh giá rủi ro chỉ theo số dòng lệnh

Một lệnh có thể rất ngắn nhưng tác động lớn:

- Xóa queue hoặc dead-letter queue.
- Chuyển database primary, restore backup hoặc thay đổi replication topology.
- Chạy migration có destructive DDL.
- Tắt kiểm tra xác thực, authorization, fraud detection hoặc idempotency.
- Revoke/rotate credential được nhiều dịch vụ dùng chung.
- Chuyển 100% traffic sang provider/region chưa kiểm chứng capacity.
- Replay một tập giao dịch hoặc job có side effects.
- Phát thông báo xác nhận dữ liệu đã an toàn hoặc công bố nguyên nhân khi chưa đủ bằng chứng.

Ngược lại, một thao tác dài nhưng read-only, có giới hạn tài nguyên và không làm thay đổi trạng thái hệ thống có thể ít rủi ro hơn. Vì vậy, phân loại cần dựa trên **hậu quả, phạm vi, khả năng phục hồi và quyền**, không dựa vào độ phức tạp của lệnh.

### 2.2. Bốn nhóm mức độ đảo ngược

| Nhóm | Đặc điểm | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- | --- |
| **Dễ đảo (reversible)** | Có thể đưa về trạng thái trước bằng thao tác đã thử và không mất dữ liệu quan trọng | Tạm tắt feature flag có versioning; scale replica trong giới hạn | Ai có quyền đảo? Có thể xác nhận config thực tế không? |
| **Có thể bù trừ (compensatable)** | Không thể xóa tác động đã xảy ra, nhưng có quy trình bù/điều chỉnh đáng tin | Hoàn tiền giao dịch đã capture; phát lại thông báo bị trì hoãn | Bù trừ có đúng một lần, audit được và có owner không? |
| **Đảo một phần (partially reversible)** | Một phần trạng thái có thể phục hồi, phần khác mất hoặc cần tái dựng | Failover sau khi có writes mới; restore snapshot rồi replay một số event | Phần nào không thể lấy lại? Dữ liệu sau mốc nào bị ảnh hưởng? |
| **Khó/không thể đảo trong thực tế (effectively irreversible)** | Không có cách đáng tin để khôi phục trạng thái, bằng chứng hoặc niềm tin ban đầu | Xóa dữ liệu không có backup hợp lệ; lộ secret; gửi thông báo sai tới khách hàng; ghi trùng giao dịch đã settlement | Hậu quả nào tồn tại kể cả khi hệ thống kỹ thuật trở lại? |

Phân loại phụ thuộc hệ thống. “Có backup” không tự biến xóa dữ liệu thành reversible nếu chưa kiểm tra backup có thể restore, có đúng thời điểm và có giữ được các writes hợp lệ sau đó hay không. “Có thể hoàn tiền” không có nghĩa giao dịch sai có thể bị xóa khỏi lịch sử hoặc không tạo nghĩa vụ kế toán.

### 2.3. Tác động không chỉ là downtime

Một quyết định có thể gây:

- **Mất tính toàn vẹn:** mất event, ghi trùng, sai thứ tự, sai số dư, trạng thái đơn không nhất quán.
- **Mất khả năng truy nguyên:** xóa log, overwrite snapshot, mất audit trail, thay đổi timestamp hoặc làm hỏng evidence.
- **Rủi ro bảo mật/riêng tư:** mở ACL rộng, lộ credential, vô hiệu hóa kiểm soát truy cập, phát tán PII.
- **Ảnh hưởng khách hàng:** mất session, hủy đơn, thu tiền sai, gửi thông báo sai hoặc công bố thông tin không chính xác.
- **Rủi ro vận hành:** failover làm quá tải region đích, tăng connection đến DB, phá vỡ capacity của dịch vụ khác.
- **Tác động tài chính/hợp đồng:** phí provider, phạt SLA, nghĩa vụ hoàn tiền hoặc thời hạn settlement.
- **Mất lựa chọn tương lai:** khi đã xóa queue, ghi đè dữ liệu hoặc gửi một tuyên bố công khai, đội không còn nhiều đường điều tra và xử lý.

### 2.4. Ma trận nhận diện ban đầu

| Câu hỏi | Nếu “có” thì cần gì? |
| --- | --- |
| Hành động có ghi/xóa/thay đổi dữ liệu nghiệp vụ? | Data Owner, backup/recovery, consistency check, audit |
| Hành động có ảnh hưởng nhiều service/tenant/region? | Impact map, scope limit, dependency review và IC coordination |
| Hành động có thể làm mất evidence? | Preservation/retention check, evidence owner |
| Hành động có thay quyền truy cập/credential/security control? | Security/Privacy approval và kế hoạch rotation/revocation |
| Hành động có side effects không thể chạy lại an toàn? | Idempotency, deduplication, replay guard, dry-run |
| Hành động có gửi thông tin ra ngoài tổ chức? | Communications/Legal/Business approval theo policy |
| Hành động có tốn quota, tiền hoặc năng lực dự phòng? | Cost/capacity estimate, limit và stop condition |
| Không thể xác định hậu quả nếu thất bại? | Dừng ở bước an toàn, thu thêm evidence hoặc escalation |

Một câu trả lời “chưa biết” không tự động là lý do hủy mọi hành động. Nó là tín hiệu phải **ghi rõ uncertainty, owner và cách giảm bất định**, đồng thời tránh thao tác làm tăng hậu quả chưa kiểm soát.

## 3. Phân biệt quyết định, đề xuất, phê duyệt và thực thi

Trong major incident, các cụm “đã thống nhất”, “IC bảo làm”, “job báo success” thường bị dùng như thể là cùng một việc. Với quyết định rủi ro cao, phải tách các bước.

| Bước | Ý nghĩa | Người chịu trách nhiệm điển hình |
| --- | --- | --- |
| **Observation / Evidence** | Dữ kiện đã quan sát, nguồn và phạm vi | SME/Workstream Lead |
| **Proposal** | Phương án cần cân nhắc, chưa được phép thực hiện nếu chưa có quyền | Technical Lead/Service Owner |
| **Risk assessment** | Hậu quả, dependencies, safety gates, khả năng phục hồi | Data/Security/Service/Business Owner |
| **Approval / Decision** | Người có thẩm quyền chấp thuận hoặc từ chối trong phạm vi | Approver theo policy; IC điều phối |
| **Execution** | Thao tác thực tế với resource/scope cụ thể | Action Owner |
| **Verification** | Kiểm chứng outcome, side effects và giới hạn | Verification Owner/SME độc lập khi khả thi |
| **Closure / Follow-up** | Chấp nhận rủi ro còn lại, bàn giao và hậu kiểm | IC + owner có thẩm quyền |

**IC không mặc định là approver cho mọi loại rủi ro.** IC có thể chốt thứ tự ưu tiên và điều phối; database failover, transaction mutation, security exception, data disclosure hoặc external statement có thể cần Data/DB/Security/Privacy/Legal/Business authority riêng. Cần dùng policy của tổ chức và hệ thống quyền thật.

### 3.1. Người thực hiện không tự suy ra quyền từ vai trò được giao

Một kỹ sư được giao “điều tra settlement” có thể chỉ có quyền truy vấn read-only. Một Network Lead có thể được giao chuẩn bị failover proposal nhưng chưa được phê duyệt chuyển traffic. Một Communications Lead có thể soạn thông điệp nhưng chưa được phép phát hành.

Cần nêu rõ:

- Ai đề xuất?
- Ai review kỹ thuật?
- Ai chấp thuận rủi ro nghiệp vụ/dữ liệu/bảo mật?
- Ai chốt thứ tự trong incident?
- Ai thực thi?
- Ai kiểm tra kết quả?
- Ai được nhận thông tin và theo mức quyền nào?

Không dùng chat ACK hoặc một dòng trong YAML để tự cấp quyền IAM, quyền truy cập dữ liệu, quyền thay đổi production hay quyền phát ngôn.

## 4. Đánh giá quyết định dưới bất định: cả hành động lẫn chờ đợi đều có chi phí

Trong major incident, không có lựa chọn “không rủi ro”. Làm ngay có thể gây side effects; chờ thêm có thể làm người dùng tiếp tục chịu tác động, backlog tăng hoặc bằng chứng biến mất.

### 4.1. So sánh ba loại chi phí

1. **Cost of action:** tác động nếu thực hiện sai hoặc không đạt mục tiêu — mất dữ liệu, outage thứ cấp, chi phí, lộ thông tin.
2. **Cost of delay:** tác động khi chờ — downtime kéo dài, transaction queue tăng, người dùng thử lại, SLA/deadline trôi qua.
3. **Cost of lost options:** tác động khi một hành động đóng các đường phục hồi/điều tra — overwrite source of truth, xóa evidence, mất snapshot, thay đổi không có audit.

Một decision brief tốt nêu cả ba. Chỉ liệt kê rủi ro của hành động sẽ dẫn tới tê liệt; chỉ liệt kê chi phí chờ sẽ dẫn tới hành động vội vàng.

### 4.2. Bảng so sánh lựa chọn

| Lựa chọn | Lợi ích dự kiến | Rủi ro nếu sai | Chi phí chờ/không làm | Cần xác minh |
| --- | --- | --- | --- | --- |
| Failover DB ngay | Khôi phục khả năng ghi nếu primary thực sự hỏng | Data loss, split-brain, replica stale thành source | Downtime, backlog, writes bị chặn | Replication lag, fencing, write authority, consistency |
| Giữ writes, kiểm tra thêm | Tránh chuyển sang replica không an toàn | Gián đoạn kéo dài nếu primary đã chết | Tăng queue, người dùng không giao dịch được | Primary health, failover trigger, thời gian lấy evidence |
| Restore backup | Khôi phục khi dữ liệu hỏng nghiêm trọng | Mất writes sau backup, replay sai | Dữ liệu hiện tại tiếp tục không tin cậy | Backup integrity, PITR, event log, reconciliation |
| Dừng retry có kiểm soát | Chặn duplicate/amplification | Giảm throughput hoặc bỏ lỡ giao dịch nếu thiết kế sai | Retry storm tiếp tục gây hại | Idempotency, retry semantics, pending states |
| Xóa queue | Giải phóng tài nguyên nhanh | Mất công việc, mất evidence, không thể phục hồi side effects | Queue tiếp tục gây áp lực | Message class, retention, DLQ, replay/backup |
| Tạm giảm traffic theo cohort | Hạn chế blast radius và giữ đường đo | Một cohort vẫn chịu lỗi, routing phức tạp | Mở rộng chậm hơn | Target capacity, cohort correctness, fallback |

Không phải lúc nào cũng cần lượng hóa thành tiền. Nếu tổ chức có mô hình expected loss/financial impact, có thể sử dụng; nhưng phải ghi giả định, khoảng bất định và ai xác nhận. **Một số safety gates không được biến thành phép cộng điểm để bù trừ bằng doanh thu.**

### 4.3. Phân biệt “chưa đủ thông tin” với “không có lựa chọn”

Khi chưa đủ dữ liệu để failover toàn vùng, vẫn có thể:

- Dừng hoặc hạn chế một thao tác nguy hiểm theo runbook đã được phê duyệt.
- Chụp/giữ evidence trong phạm vi quyền, nếu không gây tải hoặc thay đổi dữ liệu.
- Đo replication lag, traffic, write status và dependency.
- Chuẩn bị lệnh/plan nhưng chưa thực thi.
- Thử trên môi trường hoặc cohort an toàn nếu đại diện và được phép.
- Chọn phương án tạm thời, giới hạn, dễ đảo hơn.

Mục tiêu là **mua thêm thông tin mà không làm tình trạng xấu hơn**. Nếu không có hành động nào giảm bất định an toàn, IC phải ghi lý do chờ, hậu quả chấp nhận và thời điểm quyết định tiếp theo.

## 5. Khung quyết định có chi phí cao

Một quy trình gọn cần đủ chặt để tránh thao tác nguy hiểm, nhưng đủ nhanh để không biến major incident thành hội đồng phê duyệt kéo dài.

### 5.1. Tám câu hỏi trước khi chốt

1. **Mục tiêu:** Hành động này định khôi phục điều gì hoặc ngăn hậu quả nào?
2. **Bằng chứng:** Điều gì đã xác nhận, điều gì chỉ là giả thuyết? Nguồn, scope, UTC, confidence?
3. **Phạm vi:** Service, data, tenant, region, cohort, transaction window và dependency nào bị tác động?
4. **Hậu quả:** Nếu thành công/thất bại/một phần thì người dùng, dữ liệu, security và các dịch vụ khác chịu gì?
5. **Khả năng đảo/bù:** Có thể rollback? Có mất dữ liệu? Có compensating action đáng tin? Ai chịu trách nhiệm?
6. **Quyền và điều kiện:** Ai đề xuất, approver, Action Owner, verifier? Safety gates nào phải đạt?
7. **Lựa chọn khác:** Có phương án nhỏ hơn, theo từng bước hoặc có thể trì hoãn phần irreversible không?
8. **Kiểm soát sau hành động:** Stop condition, monitoring, verification, next review và thông báo?

### 5.2. Decision brief

~~~text
[HIGH-IMPACT DECISION BRIEF]
Incident / Decision ID:
Decision requested at UTC:
Decision owner / required approvers:
Objective:
Current impact and why action is needed now:
Evidence refs / scope / confidence:
Unknowns and assumptions:
Proposed action / exact resource scope:
Expected benefit:
Potential harms if success, partial success or failure:
Reversibility class:
Prerequisites / safety gates:
Alternative options (including delay/no-op):
Rollback or compensating action:
Stop conditions:
Action Owner:
Verification Owner and acceptance criteria:
Next review / escalation:
Stakeholder communication needed:
~~~

Một decision brief có thể ngắn hơn nếu thao tác đã có runbook rõ và rủi ro thấp. Với destructive database action, replay giao dịch hoặc security exception, cần đầy đủ trường và người có thẩm quyền tương ứng.

### 5.3. Quy tắc “dừng trước khi thực hiện” cho một số lớp hành động

| Lớp hành động | Điều cần xác nhận trước khi tiếp tục |
| --- | --- |
| **Destructive data operation** | Data Owner, target/source, backup/PITR verified, retention/evidence, dry-run, scope và restore/replay plan |
| **Database failover/restore** | Primary fencing, replication state, write authority, split-brain prevention, lag và acceptance criteria |
| **Schema/data migration** | Compatibility, lock/downtime, backup, forward/backward path, dual-write/consumer compatibility |
| **Queue purge/replay** | Message semantics, dedupe/idempotency, poison messages, side effects, audit và bounded replay |
| **Credential revoke/rotate** | Security authority, dependent services, rollout overlap, secret distribution, verification và revocation scope |
| **Traffic shift/failover** | Target capacity/quota, data locality, health, routing propagation, stop/backout và per-journey verification |
| **Disable security control** | Security approver, compensating control, duration, monitoring, audit và auto-expiry nếu policy cho phép |
| **External/public statement** | Confirmed facts, audience, scope, approvals, correction path và timestamp |

Đây là **các câu hỏi kiểm soát**, không phải quy trình kỹ thuật thay cho runbook chuyên dụng. Không tự tạo một backup hoặc snapshot bằng lệnh gây tải/ảnh hưởng production khi chưa được phép; việc bảo toàn evidence cũng phải an toàn.

## 6. Giữ lại lựa chọn: staged action và option value

*Option value* là giá trị của việc giữ được nhiều phương án khả thi trong lúc thông tin còn thiếu. Trong sự cố, đôi khi một bước nhỏ, có thể dừng hoặc đảo lại, giúp vừa giảm tác động vừa có thêm dữ liệu trước khi chọn hành động lớn.

### 6.1. Từ một cú chuyển toàn phần sang các bước có kiểm soát

| Cách làm | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| **Canary/cohort** | Thay đổi cho phần traffic nhỏ có thể đo | Target capacity và routing hỗ trợ; cohort đại diện |
| **Staged rollout** | Mở rộng từng bước sau mỗi lần verify | Có thể đo và dừng giữa các bước |
| **Read-only first** | Thu thập evidence trước mutation | Khi đọc không làm tăng tải/rủi ro và có quyền |
| **Snapshot/checkpoint** | Giữ trạng thái có thể đối chiếu | Snapshot hợp lệ, không gây tải quá mức, retention đúng |
| **Shadow/compare** | Chạy logic song song nhưng không commit side effects | Có thể cách ly output và không làm rò dữ liệu |
| **Temporary containment** | Hạn chế một hành vi có nguy cơ trong thời gian ngắn | Runbook/authority cho phép, có owner và expiry/review |
| **Compensating action** | Bù trừ hậu quả khi không thể rollback hoàn toàn | Quy trình bù được thiết kế, audit và kiểm chứng |

Không phải hệ thống nào cũng hỗ trợ canary hoặc shadow mode. Đừng tạo một đường triển khai mới trong major incident nếu nó chưa được thiết kế và thử nghiệm; sử dụng cơ chế sẵn có.

### 6.2. Chia quyết định thành phần reversible và irreversible

Ví dụ chuyển provider:

1. Đọc capacity/quota và kiểm tra endpoint đích.
2. Chuẩn bị route config, chưa áp dụng.
3. Payments Owner xác nhận idempotency/fallback cho in-flight transactions.
4. Chuyển một cohort nhỏ có giới hạn, theo runbook.
5. Đo success, latency, retries, settlement outcomes.
6. Mở rộng theo checkpoint đã được phê duyệt.
7. Chỉ sau khi xác minh mới quyết định giữ lâu dài hay quay lại.

Trong quy trình này, bước chuẩn bị và đo thường giữ nhiều lựa chọn; bước chuyển toàn bộ traffic có thể làm mất khả năng so sánh và đẩy hệ đích vượt tải. **Không nhảy qua các bước chỉ vì một chỉ số nguồn đã đỏ.**

### 6.3. Reversible không đồng nghĩa an toàn

Một feature flag có thể bật lại nhưng việc tắt nó đã làm giao dịch đang xử lý chuyển sang một code path khác. Một route có thể đổi lại nhưng message đã được gửi sang provider mới có thể không thể “thu hồi”. Một credential có thể được tạo lại nhưng secret cũ đã bị lộ thì không thể khiến người đã thấy nó quên đi.

Do đó cần đánh giá cả:

- **Config reversibility:** có thể khôi phục giá trị cấu hình?
- **Runtime reversibility:** request/session/job đang chạy có thể quay về?
- **Data reversibility:** side effects đã commit có thể khôi phục?
- **Security reversibility:** exposure/unauthorized access có thể thu hồi hoàn toàn?
- **Customer reversibility:** thông tin/hành động của người dùng đã phát sinh có thể bù?
- **Evidence reversibility:** log/audit đã bị ghi đè có thể lấy lại?

Một thao tác “toggle back” chỉ xử lý config, không tự đảo toàn bộ hậu quả.

## 7. Quản lý quyết định khi có rủi ro dữ liệu và database

### 7.1. Failover database không phải nút “khôi phục ngay”

Failover có thể là lựa chọn đúng khi primary không thể tiếp tục phục vụ và replica đã đáp ứng điều kiện. Nhưng failover quá sớm hoặc sai nguồn có thể:

- Chọn replica còn thiếu writes đã được xác nhận.
- Hai node cùng nhận writes do fencing không hoạt động.
- Client tiếp tục ghi vào endpoint cũ vì DNS/connection pool/cache chưa cập nhật.
- Transaction in-flight commit không rõ kết quả.
- Consumer/worker tiếp tục replay message và tạo side effects trùng.
- Quá trình failback về primary cũ gây mất các writes mới.

Trước khi failover cần có **DB/Storage Owner** đánh giá source of truth, replication lag, fencing/leader election, write authority, connection routing và kế hoạch xác minh consistency. IC điều phối ưu tiên và stakeholder; không tự thay vai trò DBA hoặc phê duyệt ngoài quyền.

### 7.2. Restore backup có thể phục hồi dịch vụ nhưng làm mất dữ liệu mới

Restore snapshot lúc 09:00 có thể khiến hệ thống mất những giao dịch hợp lệ từ 09:00 đến 10:15. Nếu có transaction log/PITR, cần biết:

- Backup đã kiểm tra integrity và khả năng restore chưa?
- Timestamp/LSN/position chính xác là gì?
- Có thể replay event log an toàn, theo đúng thứ tự và idempotency không?
- Có writes bên ngoài (payment provider, email, inventory) đã xảy ra sau snapshot?
- Có cách đối chiếu source of record trước khi mở ghi?
- Ai chấp nhận phần dữ liệu không thể phục hồi và phương án bù?

Không tuyên bố “backup thành công” chỉ vì job backup xanh. Cần kiểm tra restore test, độ đầy đủ, encryption/key access và consistency.

### 7.3. Schema migration và destructive DDL

Các thao tác như drop column/table, rewrite data, truncate, change encoding hoặc constraint có thể không có đường rollback an toàn sau khi application version mới đã ghi dữ liệu. Trong incident:

- Không chạy migration “để sửa nhanh” khi chưa biết version mix và compatibility.
- Xác định consumer cũ/mới có thể cùng đọc/ghi không.
- Xem xét expand/contract nếu kiến trúc đã hỗ trợ.
- Dùng dry-run/lock estimate và giới hạn phạm vi khi có thể.
- Ghi migration version, target, precondition, backup/restore plan và người phê duyệt.
- Xác minh cả ứng dụng và dữ liệu sau migration, không chỉ migration job exit code.

### 7.4. Replay, retry và queue purge

Queue chứa nhiều loại message: thanh toán, tạo đơn, email, analytics, OTP. Không được xóa/replay toàn queue chỉ để giảm backlog.

| Hành động | Rủi ro | Điều kiện an toàn cần xem |
| --- | --- | --- |
| Purge queue | Mất công việc và audit | Message class, durable backup/export, business approval, replay path |
| Replay toàn bộ DLQ | Side effects trùng hoặc thứ tự sai | Idempotency key, dedupe, consumer behavior, bounded batch |
| Tăng concurrency | Quá tải DB/provider và cascade | Capacity, rate limit, downstream saturation |
| Tăng retry | Retry storm, duplicate side effects | Backoff, jitter, retry budget, transaction state |
| Drop poison messages | Mất sự kiện cần xử lý | Quarantine, owner, evidence, business disposition |

Nếu chưa thể xác định một message có side effect hay không, giữ ở trạng thái an toàn theo thiết kế và giao owner điều tra; không tùy tiện purge.

### 7.5. Một mẫu data-risk decision

~~~yaml
incident_id: INC-20261201-301
decision_id: D12
requested_action: "Fail over payment ledger database"
requested_at_utc: "2026-12-01T10:14:00Z"
objective: "Restore write availability without losing acknowledged transactions"
evidence:
  - id: E21
    observation: "Primary write latency elevated; errors observed"
  - id: E22
    observation: "Replica lag not yet within approved failover threshold"
unknowns:
  - U05: "Exact acknowledged-write gap"
  - U06: "Fencing status across old primary clients"
reversibility: PARTIALLY_REVERSIBLE
required_approvers:
  - "Database/Storage Owner"
  - "Payments/Data Owner"
decision_owner_role: "Incident Commander for incident sequencing"
preconditions:
  - "Fencing verified"
  - "Replication state and acceptable loss window assessed"
  - "Write endpoint ownership confirmed"
  - "Recovery/consistency checks documented"
stop_conditions:
  - "Old primary may still accept writes"
  - "Replica state cannot be reconciled"
  - "Unexpected divergence found"
action_owner_role: "Authorized DBA"
verification_owner_role: "Payments Data Verification"
status: PROPOSED
~~~

Đây là record **giả định**. Vì replica lag chưa đạt điều kiện ví dụ, trạng thái là PROPOSED; không được coi đây là phê duyệt failover hoặc hướng dẫn chạy lệnh. Quyết định thật phải dùng ngưỡng, quy trình fencing và thẩm quyền của hệ thống cụ thể.


## 8. Credential rotation, security control và quyền truy cập

### 8.1. Revoke secret bị lộ là quyết định khẩn nhưng có thể gây outage

Nếu API key hoặc certificate có dấu hiệu bị lộ, giữ credential hoạt động có thể cho phép truy cập trái phép; revoke ngay có thể làm nhiều service không kết nối được. Đây là quyết định có **hai mặt rủi ro** và cần Security/Credential Owner phối hợp với Service Owner, IC và người phụ trách khách hàng nếu cần.

Trước khi rotate/revoke, xác định:

- Credential nào, loại nào, thuộc service/account/tenant nào; không đưa giá trị secret vào incident record.
- Evidence về exposure: vị trí, thời gian, phạm vi truy cập, audit log; điều gì mới chỉ là nghi vấn?
- Credential còn hiệu lực ở đâu: workload, CI/CD, secret manager, provider, client, cache, backup.
- Có thể cấp secret mới chạy song song trong một cửa sổ giới hạn không?
- Cách phân phối an toàn, xác minh consumers đã nhận secret mới và thời điểm revoke secret cũ.
- Có session/token đã phát hành cần thu hồi riêng hay không?
- Hậu quả nếu rotation một phần hoặc thất bại; đường khôi phục không làm credential bị lộ hoạt động trở lại.

**Không trì hoãn containment nếu Security policy yêu cầu revoke khẩn**, nhưng cần phối hợp rollout để giảm outage thứ cấp. Nếu chưa thể duy trì song song, Security Owner và Service Owner phải đánh giá rủi ro và phê duyệt sequence theo đúng quy trình.

### 8.2. Một trình tự rotation có kiểm soát

1. Security Lead xác nhận incident track, scope và quyền phê duyệt.
2. Credential Owner xác định consumers/dependencies bằng inventory và audit phù hợp.
3. Chuẩn bị credential mới trong secret manager đã được duyệt; giới hạn người có thể đọc.
4. Triển khai tới một nhóm consumers hoặc canary theo runbook.
5. Kiểm chứng kết nối, audit, lỗi xác thực và traffic thực tế.
6. Mở rộng rollout theo checkpoint; xử lý các consumer còn dùng credential cũ.
7. Revoke secret cũ theo quyết định và thời điểm được duyệt.
8. Kiểm tra lại access logs, cache/session, automation và các bản sao có thể còn secret.
9. Ghi credential ID/version và trạng thái; không ghi giá trị.
10. Bàn giao rotation follow-up, audit, evidence preservation và review quyền.

Một secret đã lộ **không thể trở lại bí mật** dù credential mới hoạt động. Rotation giải quyết khả năng sử dụng tiếp, không đảo ngược exposure đã xảy ra. Điều này làm cho quyết định khác với rollback một feature flag.

### 8.3. Tắt security control để khôi phục nhanh

Đề xuất vô hiệu hóa MFA, authorization check, fraud rule, TLS verification hoặc audit logging là **quyết định rủi ro rất cao**. Trong đa số trường hợp cần tìm phương án giới hạn hơn:

- Tắt đúng một rule/feature có false positive được xác nhận thay vì vô hiệu hóa toàn bộ lớp bảo vệ.
- Dùng allowlist có scope và expiry, chỉ khi policy cho phép.
- Chuyển traffic sang một đường đã được phê duyệt, giữ security posture tương đương.
- Tạm hạn chế chức năng thay vì bỏ qua xác thực/authorization.
- Tăng quan sát/alert hoặc dùng compensating control được Security Owner duyệt.

Nếu policy không cho phép tắt control, IC không có quyền bỏ qua chỉ vì outage. Nếu có emergency exception hợp lệ, phải ghi **người phê duyệt, phạm vi, thời hạn, bù trừ, giám sát và điều kiện tự đóng**. Không tạo exception tạm thời vô thời hạn.

### 8.4. Mẫu quyết định rotation/exception

~~~yaml
incident_id: INC-20261201-302
decision_id: D13
action_class: CREDENTIAL_ROTATION
credential_reference: "approved-secret-manager-reference"
secret_value_in_record: false
exposure_state: CREDIBLE_SUSPECTED
security_owner_role: Security Incident Lead
service_owner_role: Identity Service Owner
availability_ic_role: Incident Commander
scope:
  consumers: ["identity-api", "checkout-session-adapter"]
  environment: prod
plan:
  - "Issue new credential via approved secret manager"
  - "Roll consumers in bounded stages"
  - "Verify authentication and dependency health"
  - "Revoke old credential after required consumers move"
stop_conditions:
  - "New credential rejected by a critical consumer"
  - "Uncontrolled fallback to exposed credential"
approvals:
  security: PENDING
  service_owner: PENDING
verification_owner_role: Security + Service Verification
state: PROPOSED
~~~

Mẫu không phải lệnh thực thi hoặc một cách ghi secret. Reference chỉ được dùng nếu hệ thống quản lý cho phép tham chiếu an toàn; không đưa token, password, private key, cookie hoặc URL có quyền vào Markdown/war room.

## 9. Traffic shift, failover và thay đổi có blast radius rộng

### 9.1. Chuyển traffic có thể chuyển lỗi thay vì loại bỏ lỗi

Failover từ provider P sang Q, từ region A sang B hoặc từ cluster cũ sang cluster mới thường được xem là hành động khôi phục. Nhưng target có thể:

- Không đủ capacity hoặc quota.
- Có schema/config/secret khác.
- Có replication lag hoặc dữ liệu chưa đồng bộ.
- Không có đủ connection pool hoặc downstream dependency.
- Có latency cao hơn khi tải tăng.
- Phục vụ một tập cohort khác với source, làm metrics so sánh sai.
- Tạo side effects mới khi in-flight requests được retry hoặc replay.

Trước khi chuyển cần biết **target có thật sự sẵn sàng cho loại traffic này** và ai chịu trách nhiệm xác minh.

### 9.2. Những lớp kiểm tra trước failover

| Lớp | Cần kiểm tra | Người sở hữu điển hình |
| --- | --- | --- |
| Capacity/quota | RPS, concurrency, CPU/memory, connection limit, provider quota | Platform/Network/Provider Owner |
| Data locality/consistency | Replication lag, write/read authority, transaction state | DB/Data Owner |
| Security | Secrets, identity, network policy, access scope | Security/Service Owner |
| Routing | DNS/edge propagation, sticky sessions, caches, existing connections | Network/Edge Owner |
| Application compatibility | Version, config, schema, feature flags, runtime behavior | Service Owner |
| User journey | Synthetic, business success, latency, error and fallback | Verification Owner |
| Rollback/stop | Cách dừng/mở rộng/đảo traffic; điều kiện tự dừng | IC + Action Owner |

### 9.3. Staged traffic shift và checkpoint

Một ví dụ sequence giả định:

| Giai đoạn | Phạm vi | Điều kiện để tiếp tục |
| --- | --- | --- |
| 0 | Read-only target health/capacity | Data/security/service owners xác nhận các preconditions |
| 1 | Canary hoặc cohort nhỏ theo runbook | Target success/latency ổn, không có data integrity signal |
| 2 | Mở rộng thêm một bước có phê duyệt | Mẫu đủ, downstream capacity và business outcome ổn |
| 3 | Chuyển phần còn lại theo decision riêng | Toàn bộ journey/region được xác minh và có stop path |
| 4 | Theo dõi và xử lý source/failback | Không tạo hai write authorities hoặc route loop |

Các tỷ lệ 1%, 5%, 10% hay 50% phải đến từ runbook/capacity và được phê duyệt; không tự đặt trong incident vì nghe “nhỏ”. Một cohort nhỏ nhưng chứa giao dịch giá trị cao hoặc dữ liệu nhạy cảm vẫn có thể là rủi ro đáng kể.

### 9.4. Failback cũng là một quyết định khó đảo

Sau khi failover, primary cũ có thể đã diverge, thiếu writes hoặc không còn là source of truth. Không chuyển traffic về chỉ vì primary “đã xanh”. Cần:

- So sánh state, replication direction, writes kể từ failover và transaction logs.
- Xác định rõ primary mới và fencing của node cũ.
- Xử lý backlog/reconciliation trước khi thay write authority.
- Đánh giá capacity/maintenance window và kế hoạch quay lại.
- Phê duyệt bởi owner theo policy, ghi D/A IDs và verify.

Failback có thể tạo **một sự cố mới** nếu được thực hiện như thao tác đối xứng với failover. Không giả định “đổi về như cũ” là luôn an toàn.

## 10. Thông báo công khai, dữ liệu khách hàng và cam kết bên ngoài

Một thông báo status page, email khách hàng hoặc tuyên bố nguyên nhân có thể không đảo ngược được về mặt niềm tin và nghĩa vụ. Xóa bài đăng không có nghĩa mọi người chưa đọc, chưa chụp hoặc chưa dựa vào thông tin đó.

### 10.1. Những nội dung cần review kỹ

- “Đã khôi phục hoàn toàn” khi mới xác minh một region/cohort.
- “Không có giao dịch nào bị ảnh hưởng” khi chưa reconciliation.
- “Nguyên nhân do nhà cung cấp” khi chỉ có correlation.
- “Dữ liệu không bị lộ” khi Security chưa xác định scope.
- “Mọi khách hàng sẽ được hoàn tiền” khi chưa có policy/approval.
- ETA cứng khi chưa có căn cứ và khả năng cập nhật.
- Thông tin kỹ thuật/PII/credential không phù hợp với audience.

Communications Lead soạn; Incident/Business/Security/Legal owners review tùy loại nội dung. **Người có quyền phát hành** phải được xác định rõ. IC điều phối trạng thái nhưng không nhất thiết là người có thẩm quyền pháp lý để đưa ra mọi cam kết.

### 10.2. Ba cấp độ thông tin

| Cấp | Có thể nói | Điều cần tránh |
| --- | --- | --- |
| **Đang điều tra** | Hành trình nào bị ảnh hưởng trong phạm vi đã biết, đội đang xử lý, mốc cập nhật tiếp | Root cause, scope hoặc ETA suy đoán |
| **Đang giảm thiểu/monitoring** | Biện pháp đã áp dụng, chỉ số/nhóm đã cải thiện, phần còn theo dõi | Nói “mọi người đã ổn” từ sample nhỏ |
| **Đã phục hồi trong scope xác nhận** | Journey/region/cohort nào đạt tiêu chí, còn việc đối soát/follow-up gì | Xóa mờ rủi ro còn lại hoặc gọi tất cả ticket đã đóng |

### 10.3. Nếu phải đính chính

Khi thông tin cũ sai, không âm thầm sửa trang và bỏ mất lịch sử. Cần:

1. Giữ bản ghi phát hành trước và thời điểm.
2. Xác định nội dung sai, lý do và audience đã nhận.
3. Xác minh câu thay thế với owner/approver.
4. Phát đính chính theo kênh phù hợp, chỉ rõ điều đã cập nhật.
5. Ghi thời điểm, người duyệt và nguồn mới.
6. Xem xét nghĩa vụ hợp đồng/pháp lý theo quy trình.

Một correction có thể giảm hiểu lầm nhưng không xóa hoàn toàn tác động của thông tin cũ. Do đó, **quyết định publish cũng cần decision record** khi có tác động lớn.

## 11. Quản lý quyết định theo mức rủi ro và quyền phê duyệt

Không phải mọi quyết định đều cần một hội đồng. Một framework hiệu quả phân biệt thao tác đã được ủy quyền, quyết định có ảnh hưởng chéo và quyết định cần authority chuyên biệt.

### 11.1. Ma trận thẩm quyền tham khảo

| Nhóm quyết định | Người đề xuất | Người review/approver cần thiết | IC làm gì? |
| --- | --- | --- | --- |
| Read-only query trong quyền | SME | Không cần thêm nếu policy đã cho phép | Giao scope/owner, bảo đảm kết quả vào source of truth |
| Restart/rollback service theo runbook rõ | Service On-call | Owner/approval theo change policy | Điều phối sequence nếu ảnh hưởng nhiều service |
| Traffic shift/failover | Network/Service Lead | Network/Service Owner; Data/Security nếu liên quan | Chốt ưu tiên/đồng bộ actions và review |
| Database failover/restore | DBA/Storage Lead | DB/Data Owner, các approvers chuyên trách | Điều phối impact và stakeholder; không thay DBA authority |
| Replay/purge/transaction mutation | Data/Payments Lead | Data/Business Owner theo policy | Bảo đảm scope/sequence và liên hệ các nhóm |
| Credential revoke/rotation | Security/Credential Owner | Security authority và Service Owner | Phối hợp availability, owner và communications |
| Security exception | Security Lead | Security risk owner theo policy | Không tự miễn kiểm soát |
| Public/legal/customer commitment | Communications/Business | Authorized Comms/Legal/Business approver | Cung cấp trạng thái incident đã xác minh |

Đây là **mô hình ví dụ**, không thay thế RACI/authority matrix của tổ chức. Nếu chính sách đã ủy quyền một hành động khẩn cho on-call, không cần tạo bước phê duyệt mới làm chậm cứu dịch vụ; phải tuân đúng điều kiện và ghi lại.

### 11.2. Hai lớp quyết định: incident coordination và domain authority

- **Incident coordination:** ưu tiên, thời điểm, phạm vi, thứ tự, ai phối hợp, thông tin nào cần phát.
- **Domain authority:** chấp nhận rủi ro database/data, security/privacy, thay đổi production, legal/customer commitments.

Một decision có thể cần cả hai. IC nói “ưu tiên khôi phục ledger” không tự cho phép DBA failover sang replica không đạt điều kiện; Data Owner có thể chặn hành động không an toàn và đề xuất phương án khác. Nếu bất đồng, ghi rõ **vấn đề, quyền và đường escalation** thay vì tự giải quyết bằng chức danh.

### 11.3. Emergency authority và break-glass

Một số tổ chức có emergency change hoặc break-glass access. Quyền này cần được định nghĩa trước:

- Ai có thể kích hoạt và trong điều kiện nào?
- Phạm vi quyền tối thiểu, thời hạn, audit và người review sau?
- Những thao tác nào vẫn bị cấm?
- Cách ghi lý do, command/action và nguồn phê duyệt?
- Khi nào thu hồi quyền tạm?
- Làm thế nào xác minh thao tác thực tế?

Không tạo quyền break-glass bằng cách chia sẻ tài khoản hoặc nhờ người khác chạy lệnh bằng credential của họ. Nếu không có quyền hợp lệ, escalation người có quyền hoặc dùng phương án an toàn khác.

## 12. Dừng, rollback hay bù trừ sau khi một hành động sai?

Một action có thể đi sai giữa chừng: traffic target overload, migration giữ lock quá lâu, credential mới không đến một consumer, replay gây duplicate. Đội cần phân biệt **stop**, **rollback** và **compensating action**.

### 12.1. Stop condition phải được viết trước

| Hành động | Stop condition | Điều làm tiếp theo |
| --- | --- | --- |
| Failover traffic | Target error/latency vượt ngưỡng được duyệt; data integrity alarm | Dừng mở rộng, thực hiện backout nếu safe, giữ traffic theo trạng thái có kiểm soát |
| Database promotion | Fencing chưa xác nhận, lag vượt ngưỡng policy, split-brain signal | Không promote/tiếp tục; gọi DB authority |
| Queue replay | Duplicate side effect, DLQ growth bất thường, consumer saturation | Pause replay theo cơ chế an toàn, giữ checkpoint và audit |
| Credential rotation | Consumer quan trọng bị auth fail, fallback về secret cũ ngoài kiểm soát | Dừng rollout/triage; Security + Service Owner quyết định |
| Schema migration | Lock/latency vượt điều kiện, version incompatibility | Dừng ở checkpoint hỗ trợ; không tự chạy destructive rollback |
| Public statement | Scope/claim không còn đúng | Hold phát hành hoặc đính chính qua quy trình duyệt |

Stop condition cần **quan sát được và có owner theo dõi**. “Nếu thấy xấu thì dừng” không đủ cụ thể khi người thực hiện đang chịu áp lực.

### 12.2. Rollback không phải lúc nào cũng an toàn

Rollback có thể không an toàn khi:

- Schema mới đã được ghi bởi version mới.
- Giao dịch đã phát sinh side effects ở hệ ngoài.
- Credential cũ đã bị revoke hoặc lộ.
- Traffic đã chuyển và state ở hai vùng diverge.
- Một migration destructive không có reverse migration.
- Consumer đã xử lý message và gửi thông báo/thu tiền.

Trong các trường hợp đó, có thể cần **forward fix, reconciliation hoặc compensating action** thay vì đảo cấu hình đơn giản.

### 12.3. Compensating action cần có thiết kế

Ví dụ giao dịch bị capture nhầm có thể cần hoàn tiền theo quy trình nghiệp vụ; message gửi trùng có thể cần đánh dấu và thông báo; dữ liệu sai có thể cần correction event với audit. Một compensating action phải nêu:

- Đối tượng/transaction scope và nguồn dữ liệu chuẩn.
- Điều kiện xác định đối tượng cần bù, tránh tác động nhầm.
- Người có thẩm quyền chấp thuận.
- Idempotency/deduplication và cách xử lý retry.
- Trạng thái trước/sau và audit.
- Người kiểm tra kết quả độc lập khi khả thi.
- Cách thông báo và xử lý ngoại lệ.

Không dùng SQL update thủ công hoặc replay không kiểm soát để “sửa số liệu cho khớp” nếu chưa có Data/Business Owner và hồ sơ đúng quy trình.

## 13. Decision log và bàn giao các quyết định đang mở

### 13.1. Một decision record phải tái dựng được

Một người đến sau cần biết:

- Lúc nào quyết định được yêu cầu, chốt, bắt đầu, hoàn tất và xác minh?
- Dữ kiện nào được dùng và nguồn có giới hạn gì?
- Lựa chọn nào được cân nhắc và vì sao chọn/hoãn?
- Ai đề xuất, ai review, ai phê duyệt, ai thực thi, ai verify?
- Phạm vi chính xác là gì? Có cohort/region/transaction window?
- Stop conditions và phương án phục hồi/bù trừ nào đã được thống nhất?
- Rủi ro còn lại, unknowns, next review và người sở hữu?

### 13.2. Mẫu decision log

~~~yaml
incident_id: INC-20261201-305
decision_id: D18
requested_at_utc: "2026-12-01T10:14:00Z"
decided_at_utc: "2026-12-01T10:21:00Z"
decision_owner_role: "Authorized domain approver"
incident_coordination_owner_role: "Incident Commander"
proposed_by_role: "Technical Lead"
objective: "Reduce duplicate-processing risk while preserving acknowledged transactions"
evidence_refs: [E31, E32, E33]
unknown_refs: [U08, U09]
scope:
  service: payment-worker
  environment: prod
  region: sg
  message_class: "capture-confirmation"
reversibility: COMPENSATABLE
alternatives:
  - "Continue current retry policy"
  - "Pause bounded replay and reconcile pending events"
selected_option: "Pause bounded replay, reconcile, then resume in controlled batches"
rationale: "Avoid uncontrolled repeated side effects while preserving messages for review"
preconditions:
  - "Data Owner validates source of truth"
  - "Action Owner confirms replay checkpoint and idempotency behavior"
stop_conditions:
  - "Duplicate outcome observed"
  - "Ledger mismatch exceeds approved threshold"
action:
  action_id: A18
  owner_role: Payments Operations Lead
  state: APPROVED_NOT_STARTED
verification:
  owner_role: Data Verification Owner
  criteria: ["No duplicate side effects in checked scope", "Pending items have owner"]
next_review_at_utc: "2026-12-01T10:31:00Z"
residual_risks:
  - "Unresolved messages outside checked window"
communication:
  required: true
  owner_role: Communications Lead
~~~

Mẫu này là **minh họa**. Không dùng dữ liệu thật/PII trong YAML chia sẻ rộng. Nếu record nằm trong hệ thống có schema riêng, dùng schema đã phê duyệt; mục đích ở đây là minh bạch quyết định, không bắt buộc dùng đúng tên field.

### 13.3. Bàn giao khi action đã được phê duyệt nhưng chưa bắt đầu

Phải nêu:

- Decision còn hiệu lực hay cần IC/approver review lại?
- Preconditions nào đã đạt, điều nào còn pending?
- Resource/target/traffic scope có thay đổi kể từ khi duyệt không?
- Ai là Action Owner, ai backup, ai verifier?
- Có quyết định nào mâu thuẫn hoặc action mới khiến decision cũ hết hợp lệ?
- Stop conditions và phương án quay lại ở đâu?
- Next review/expiry của approval là lúc nào?

Không giả định một phê duyệt vẫn hợp lệ sau khi topology, traffic, severity hoặc dữ liệu thay đổi. Một quyết định dựa trên replica lag lúc 10:00 có thể không còn phù hợp lúc 10:30.

### 13.4. Handoff giữa ca

IC/Scribe cần đọc lại **các quyết định đang mở** theo trạng thái:

| Trạng thái | Điều phải bàn giao |
| --- | --- |
| PROPOSED | Evidence còn thiếu, người review, thời điểm cần quyết định |
| APPROVED_NOT_STARTED | Preconditions, expiry/review, Action Owner, stop condition |
| RUNNING | Resource scope, command/job ref, started time, expected effect, người theo dõi |
| STOPPED/FAILED | Lý do dừng, trạng thái hệ thống hiện tại, recovery/compensation cần xem |
| COMPLETED_NOT_VERIFIED | Action output, phép đo còn thiếu, verifier và deadline |
| VERIFIED | Scope đã xác minh và giới hạn còn lại |
| COMPENSATION_PENDING | Transaction/data scope, authority, audit và owner |
| CLOSED | Closure rationale, evidence và follow-up còn mở |

Người nhận phải ACK, có quyền truy cập hợp lệ và hiểu những gì **không được làm tiếp** trước khi bàn giao hoàn tất.

## 14. Truyền thông khi quyết định có hậu quả khó đảo

### 14.1. Cập nhật nội bộ về quyết định

Một thông điệp có thể dùng cấu trúc:

> “D18, 10:21 UTC — Đã phê duyệt tạm dừng replay trong scope message class capture-confirmation để đối soát trạng thái trước khi chạy lại. Payments Operations sở hữu A18; Data Verification kiểm tra duplicate outcomes và pending items. Các message ngoài cửa sổ kiểm tra vẫn được giữ và chưa được đánh dấu hoàn tất. Quyết định được đánh giá lại lúc 10:31 UTC hoặc sớm hơn nếu xuất hiện dấu hiệu dữ liệu sai.”

Thông điệp nói rõ **đã duyệt việc gì, trong scope nào, owner nào, chưa kết luận điều gì và khi nào review**.

### 14.2. Thông báo khách hàng về giao dịch đang kiểm tra

> “Một số giao dịch trong thời gian ảnh hưởng đang được chúng tôi kiểm tra trạng thái. Vui lòng tránh gửi lại cùng một yêu cầu thanh toán nếu ứng dụng đang hiển thị trạng thái xử lý, và sử dụng kênh hỗ trợ chính thức nếu cần xác minh. Chúng tôi sẽ cập nhật khi có kết quả đã được kiểm tra.”

Đây chỉ là **mẫu**. Chỉ phát hành nếu hướng dẫn thực sự phù hợp với sản phẩm, không gây hại hoặc làm người dùng mất quyền lợi; cần Business/Payments/Communications approvals theo policy. Không khuyến nghị khách hàng thao tác lại khi chưa biết hệ thống xử lý idempotency ra sao.

### 14.3. Không hứa chắc về bù trừ trước khi có authority

Một thông điệp “mọi giao dịch lỗi sẽ được hoàn tiền trong 24 giờ” là cam kết có thể có chi phí và nghĩa vụ. Trước khi gửi phải xác minh phạm vi, điều kiện, cách xử lý, khả năng thực thi và người có quyền chấp thuận. Có thể nói **đang đối soát và sẽ thông báo hướng xử lý**, nếu đó là thông tin chính xác đã được duyệt.


## 15. Tình huống xuyên suốt: quyết định failover ledger khi settlement không ổn định

Tình huống sau **hoàn toàn giả định**, dùng để thực hành quyết định có chi phí cao trong major incident. Các mốc, ngưỡng, mã và số liệu không phải chính sách hay khuyến nghị kỹ thuật áp dụng trực tiếp cho production.

### 15.1. Bối cảnh

Ngày 01/12/2026, hệ thống thanh toán của một nền tảng thương mại điện tử gặp lỗi tăng dần. Checkout trả timeout; settlement worker có retry backlog; database primary có write latency tăng và replica có lag. Một số người dùng báo đã thấy tiền bị trừ nhưng ứng dụng vẫn hiển thị “đang xử lý”. Chưa có bằng chứng xác nhận duplicate settlement trên toàn hệ thống.

Những đề xuất xuất hiện:

- **P01:** failover DB sang replica ngay để phục hồi khả năng ghi.
- **P02:** restore snapshot gần nhất để loại bỏ các bản ghi nghi sai.
- **P03:** purge retry queue để giảm áp lực lên database.
- **P04:** pause có giới hạn một nhóm replay theo runbook và đối soát trước khi chạy lại.
- **P05:** chuyển traffic checkout sang provider dự phòng.
- **P06:** phát thông báo “mọi giao dịch đã an toàn”.

Các đề xuất không cùng loại: có phương án tác động database, dữ liệu, queue, routing và thông tin khách hàng. Không thể chốt tất cả trong một câu “cứ làm để hệ thống xanh”.

### 15.2. Bằng chứng ban đầu và unknowns

| UTC | Mã | Observation | Giới hạn |
| --- | --- | --- | --- |
| 10:02 | E01 | Checkout timeout tăng ở prod/sg | Cần numerator/denominator và business success |
| 10:04 | E02 | DB primary write latency tăng, connection waits tăng | Chưa biết primary là nguyên nhân hay hậu quả |
| 10:05 | E03 | Replica lag tăng theo metric hiện có | Query lag và consistency semantics cần DBA xác minh |
| 10:07 | E04 | Settlement retry backlog tăng | Message classes và side effects chưa phân loại |
| 10:08 | E05 | Support nhận báo cáo “đã trừ tiền nhưng chưa có xác nhận” | Tín hiệu cần đối soát, chưa chứng minh double settlement |
| 10:09 | E06 | Một worker restart gần thời điểm backlog tăng | Correlation, không phải root cause |
| 10:10 | D01 | IC kích hoạt major mode theo policy giả định | Thiết lập command; không phải quyết định failover |

Unknowns ưu tiên:

- U01: primary còn nhận writes hợp lệ không, và từ thời điểm nào?
- U02: replica có đủ writes đã được xác nhận theo yêu cầu nghiệp vụ không?
- U03: transaction nào đã được provider capture nhưng chưa cập nhật ledger?
- U04: retry queue có message tạo side effects không, idempotency có được giữ?
- U05: có thể fence primary cũ trước promotion không?
- U06: backup/PITR có thể restore và replay tới mốc phù hợp không?
- U07: provider Q có đủ quota/capacity và cùng semantics không?

### 15.3. Phân loại quyết định

| Proposal | Reversibility | Hậu quả nếu sai | Owner cần tham gia |
| --- | --- | --- | --- |
| P01 Failover DB | Đảo một phần/khó đảo | Data loss, split-brain, stale source | DBA/Storage Owner, Payments/Data Owner |
| P02 Restore snapshot | Khó đảo với writes sau backup | Mất giao dịch hợp lệ, side effects lệch ledger | DBA, Data, Business |
| P03 Purge queue | Effectively irreversible nếu không có archive hợp lệ | Mất giao dịch/job, mất khả năng audit/replay | Payments/Data Owner |
| P04 Pause bounded replay | Có thể đảo/tiếp tục sau kiểm soát | Tăng backlog, chậm xử lý | Payments Ops, Data Owner |
| P05 Provider shift | Đảo config được nhưng side effects có thể không đảo | Duplicate capture, target overload, phí | Network, Payments, Provider Owner |
| P06 Public statement | Không thể thu hồi hoàn toàn | Thông tin sai, nghĩa vụ/niềm tin | Comms, Business, Legal/Security tùy nội dung |

### 15.4. Điều phối trước khi chọn

IC chỉ định:

| Vai trò | Owner giả định | Nhiệm vụ |
| --- | --- | --- |
| IC | Duty Incident Commander | Mục tiêu, thứ tự, escalation và command brief |
| Technical Lead | Payments Technical Lead | So sánh P01–P05, dependencies và options |
| DBA/Storage Lead | Database On-call Lead | Primary/replica, fencing, backup/PITR, consistency |
| Data/Payments Owner | Payments Data Lead | Source of truth, transaction reconciliation, idempotency |
| Queue Lead | Messaging/Payments Ops | Phân loại message, checkpoint, replay/pause semantics |
| Network Lead | Network/Provider Lead | Capacity và routing provider Q |
| Verification Owner | SRE + Business Verification | Checkout success, ledger correctness, queue and target health |
| Scribe | Incident Scribe | E/D/P/A/U log, timestamp và owner |
| Communications Lead | Incident Comms | Thông điệp chính xác, chưa tuyên bố dữ liệu an toàn |

### 15.5. Đánh giá từng đề xuất

**P01 — Failover database**

DBA chưa xác nhận fencing và replica lag còn vượt điều kiện policy giả định. Vì vậy P01 ở trạng thái PROPOSED, chưa được phê duyệt. DBA tiếp tục read-only checks và xác định liệu primary còn nhận writes, có split-brain risk hay không. Payments Owner xác định mức chấp nhận mất dữ liệu và đối soát cần thiết; IC không tự quyết điều này.

**P02 — Restore snapshot**

Snapshot mới nhất có mốc 09:45 UTC; sự cố bắt đầu khoảng 10:02 UTC. Restore có thể làm mất writes hợp lệ từ sau 09:45. Chưa có bằng chứng backup đã restore-test với transaction log đầy đủ. P02 chưa được chọn vì cost of lost writes và các side effects bên ngoài chưa được giải quyết. DBA/Data Owner phải xác định khả năng PITR, replay và đối chiếu trước khi trình lại.

**P03 — Purge retry queue**

Queue chứa message capture, authorization status và notification. Không biết message nào đã tạo side effect ở provider. Purge toàn bộ là destructive và có thể xóa evidence; P03 bị từ chối trong phạm vi này. Queue Lead giữ dữ liệu theo retention/quyền và phân loại message. Nếu cần giảm áp lực, xem xét pause/limit bounded processing theo runbook thay vì purge.

**P04 — Pause bounded replay**

Payments Ops đề xuất pause một nhóm replay có checkpoint, không xóa message, trong khi đối chiếu ledger/provider outcomes. Đây là phương án containment có thể đảo theo cơ chế queue và authority đã được duyệt. Cần owner, scope, stop conditions và review time; không giả định pause luôn an toàn nếu có message hết TTL hoặc nghĩa vụ xử lý thời gian thực.

**P05 — Chuyển provider Q**

Provider Q có capacity dự phòng nhưng chưa có xác nhận về transaction semantics/in-flight requests. P05 có thể giảm timeout checkout, nhưng cần Payments/Data Owner xác nhận idempotency và Network Owner xác nhận quota, routing và backout. Có thể chuẩn bị config và kiểm tra read-only trước; chưa chuyển traffic toàn phần.

**P06 — Thông báo mọi giao dịch an toàn**

Bằng chứng hiện tại chưa cho phép kết luận này. Communications Lead soạn một thông điệp trung tính về việc đang xác minh giao dịch, xin approval đúng role và không cam kết hoàn tiền/không có duplicate trước khi reconciliation.

### 15.6. Decision D02: ưu tiên containment và bảo toàn lựa chọn

Giả sử 10:20 UTC, IC điều phối quyết định:

~~~yaml
incident_id: INC-20261201-301
decision_id: D02
decided_at_utc: "2026-12-01T10:20:00Z"
decision_owner_role: Incident Commander for response sequencing
domain_approvers:
  database: "DB/Storage Owner"
  data: "Payments Data Owner"
objective: "Reduce unsafe retry pressure while preserving transaction evidence"
selected:
  - "P04: bounded pause of the approved replay subset"
not_selected:
  - id: P01
    state: PROPOSED
    reason: "Fencing and replica consistency not verified"
  - id: P02
    state: ON_HOLD
    reason: "Potential loss of acknowledged writes after snapshot"
  - id: P03
    state: REJECTED_FOR_SCOPE
    reason: "Queue contains unclassified side-effect messages"
  - id: P05
    state: PREPARING
    reason: "Need provider capacity and idempotency checks"
  - id: P06
    state: NOT_APPROVED
    reason: "No complete reconciliation evidence"
action:
  action_id: A04
  owner_role: Payments Operations Lead
  scope: "Approved replay subset only; no queue deletion"
  preconditions:
    - "Data Owner confirms subset and checkpoint"
    - "Queue Owner confirms pause/resume behavior"
  stop_conditions:
    - "Unexpected live capture or expiry risk"
    - "Checkpoint cannot be reconstructed"
verification_owner_role: Payments Data Verification
next_review_at_utc: "2026-12-01T10:30:00Z"
state: APPROVED_WITH_PREREQUISITES
~~~

Đây là quyết định **giả định**. Chỉ có hiệu lực khi approvers theo policy xác nhận; YAML không thay lệnh, quyền hoặc change record thực tế.

### 15.7. Thực thi và kiểm chứng

| UTC | Sự kiện | Mã | Ý nghĩa |
| --- | --- | --- | --- |
| 10:22 | Data Owner xác nhận subset replay và checkpoint | E10 | Điều kiện trong scope đã được kiểm tra |
| 10:24 | Queue Owner xác nhận pause/resume semantics | E11 | Không xóa message; có thể tiếp tục từ checkpoint theo runbook |
| 10:25 | A04 bắt đầu | A04 | Action thực tế, chưa là outcome |
| 10:27 | A04 hoàn tất | A04 | Subset đã pause, audit ref ghi lại |
| 10:29 | Retry pressure giảm; DB connections ổn định hơn | E12 | Cải thiện quan sát, chưa chứng minh root cause |
| 10:31 | Payments đối chiếu một phần ledger/provider records | E13 | Không thấy duplicate trong tập đã kiểm tra; còn pending |
| 10:33 | DBA xác minh fencing plan và replica state vẫn chưa đạt tiêu chí failover | E14 | P01 tiếp tục on hold |
| 10:35 | Network/Payments xác nhận provider Q capacity và idempotency trong scope canary | E15 | P05 có thể được trình lại theo scope nhỏ |
| 10:40 | IC quyết định thử P05 theo canary sau approval | D03 | Quyết định mới, không tự mở rộng toàn phần |

Một cải thiện sau A04 **không chứng minh queue retry là root cause duy nhất**. Có thể traffic giảm, provider hồi phục hoặc một thành phần khác thay đổi. Timeline giữ các quan sát song song.

### 15.8. Khi nào quyết định có thể được mở lại?

Nếu replica lag giảm, fencing được xác minh và primary thực sự không thể phục hồi, P01 có thể được trình lại với evidence mới. Nếu transaction reconciliation phát hiện mismatch, P04 cần được giữ hoặc điều chỉnh theo Payments/Data Owner. Nếu provider Q overload, P05 phải dừng theo stop condition. Quyết định cũ không bị sửa thành như thể ban đầu đã biết các dữ kiện mới; tạo decision mới liên kết decision trước.

### 15.9. Kết luận của case

- Chọn một phương án có thể kiểm soát và giữ message/evidence có giá trị hơn purge toàn queue để làm dashboard đẹp.
- Failover/restore chỉ được quyết định khi source of truth, fencing, replication và data-loss window được đánh giá.
- Việc pause bounded replay có owner, scope, checkpoint và stop condition.
- Mỗi proposal có trạng thái riêng; proposal, approval, action và verification không bị trộn.
- Thông điệp khách hàng không tuyên bố dữ liệu an toàn trước khi đối soát.
- Quyết định được đánh giá lại khi evidence/conditions thay đổi, không bảo vệ lựa chọn cũ bằng quán tính.

## 16. Những sai lầm thường gặp khi quyết định khó đảo

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi lệnh ngắn là thao tác nhỏ | Bỏ qua data/security side effects | Phân loại theo hậu quả, scope, reversibility |
| Chỉ đánh giá cost of action | Chờ đợi quá lâu, downtime và backlog tăng | So cả cost of delay và lost options |
| “Có backup” nên xóa được | Backup chưa restore-tested hoặc không đủ writes | Xác minh restore/PITR/consistency và quyền |
| Failover khi replica lag chưa rõ | Data loss, split-brain, sai source of truth | DBA authority, fencing, write ownership |
| Purge queue để giảm backlog | Mất message/evidence và side effects không thể replay | Classify, checkpoint, bounded pause/replay |
| Retry toàn bộ để bù lỗi | Duplicate charge, retry storm | Idempotency, dedupe, bounded replay |
| Tắt security control để phục hồi | Mở đường truy cập trái phép | Scope hẹp, Security approval, compensating control |
| Rotate credential không inventory consumers | Outage kéo dài hoặc fallback secret cũ | Dependency map, staged rotation, verification |
| Chuyển 100% traffic ngay | Target overload, data locality/contract issue | Capacity gate, canary, stop condition |
| Rollback schema/data như config | Dữ liệu mới không tương thích hoặc mất | Forward fix/expand-contract/restore plan |
| Coi approval là action hoàn tất | Không ai biết thao tác đã chạy chưa | Decision, action, verification IDs/timestamps |
| Coi job success là recovery | User journey/ledger vẫn lỗi | Verify end-to-end và downstream outcomes |
| Dùng điểm tổng để bù rủi ro dữ liệu | Lợi ích doanh thu che safety gate | Safety gates riêng, domain approver |
| IC tự duyệt mọi loại rủi ro | Vượt thẩm quyền chuyên trách | Domain authority matrix |
| Không ghi stop conditions | Không biết khi nào phải dừng giữa action | Stop trigger observable + owner |
| Rollback ngay khi thấy regression | Rollback có thể gây side effects mới | Assess current state, forward fix/compensation |
| Gửi thông báo “không có dữ liệu bị ảnh hưởng” sớm | Tuyên bố sai không thể thu hồi hoàn toàn | Scope/confidence/approval và correction path |
| Chỉ ghi quyết định cuối cùng | Ca sau không hiểu lý do/alternatives | Decision log có evidence, rationale, time |
| Bàn giao approval cũ mà không review | Điều kiện đã đổi, quyết định không còn hợp lệ | Revalidate prerequisites/expiry |
| Postmortem tìm người bấm lệnh | Bỏ qua thiếu runbook, quyền và áp lực | Blameless system review |

## 17. Bài tập thực hành: quyết định có chi phí lớn

### 17.1. Bài tập A — failover hay chờ xác minh?

Một DB primary báo write latency cao. Replica lag tăng nhưng monitoring bị trễ 90 giây. Checkout thất bại, settlement backlog tăng. Một kỹ sư đề xuất promote replica ngay vì “primary gần như chết”.

Dữ kiện giả định:

- Replica lag hiển thị 45 giây ở metric cuối.
- Chưa xác minh fencing primary cũ.
- Có giao dịch đã được provider xác nhận nhưng ledger nội bộ đang pending.
- Backup gần nhất cách hiện tại 20 phút, chưa có thông tin restore test trong ca trực.
- Primary vẫn trả một phần write acknowledgements.

**Yêu cầu:**

1. Phân loại reversibility của promote replica và restore backup.
2. Nêu ba unknowns có thể thay đổi quyết định.
3. Xác định ai có thẩm quyền domain và ai điều phối incident.
4. Viết decision brief cho hai lựa chọn: promote ngay hoặc tạm giữ writes/đánh giá thêm.
5. Nêu hành động an toàn có thể chạy song song mà không làm thay đổi source of truth.
6. Viết stop conditions và verification criteria.
7. Nếu primary đột ngột ngừng hoàn toàn, điều gì khiến quyết định cần được đánh giá lại ngay?

**Gợi ý đáp án:**

- Promote replica thường là **partially reversible** hoặc effectively irreversible đối với một phần writes nếu replica thiếu dữ liệu; không thể chỉ “promote rồi đổi lại”.
- Restore backup có thể làm mất các writes sau snapshot và side effects bên ngoài, nên có chi phí cao.
- Unknowns: chính xác acknowledged-write gap; fencing/write authority; transaction status tại provider/ledger; replication lag thực theo nguồn độc lập; backup/PITR và replay.
- DBA/Storage Owner quyết định tính an toàn database; Payments/Data Owner đánh giá giao dịch; IC điều phối ưu tiên và thông tin.
- Read-only evidence, inventory transactions, xác minh provider outcomes và kiểm tra backup có thể chạy song song trong quyền.
- Stop: không promote khi old primary còn nhận writes; không mở ghi nếu consistency chưa đạt tiêu chí.
- Nếu primary chết hẳn, cost of delay tăng; IC/DBA cần đánh giá failover khẩn theo runbook, nhưng fencing và data-loss assessment vẫn cần xử lý đúng quyền.

### 17.2. Bài tập B — purge queue hay pause bounded replay?

Một queue có 2 triệu messages, backlog gây memory pressure. Một nhóm đề xuất purge 80% message cũ; nhóm khác muốn replay toàn bộ nhanh để giảm age. Queue có payment capture, order creation, OTP và analytics events.

**Yêu cầu:**

1. Vì sao age của queue không đủ để quyết định purge?
2. Nêu các loại message cần tách và hậu quả của từng loại.
3. Đề xuất một phương án tạm thời giữ evidence, không mất message.
4. Viết preconditions/approvals cho replay.
5. Thiết kế verification và stop conditions để phát hiện side effects trùng.
6. Nêu cách bàn giao nếu việc đối soát kéo dài qua ca.

**Gợi ý đáp án:** Không purge hoặc replay toàn phần khi chưa phân loại semantics, idempotency và side effects. Xác định source of truth, checkpoint, DLQ/retention, transaction status, dedupe keys, consumer rate và downstream capacity. Pause có giới hạn hoặc bounded replay chỉ khi queue design/runbook cho phép, có Data/Business Owner, action owner, audit và verifier. Nếu không thể xác định an toàn, giữ dữ liệu theo policy và escalation.

### 17.3. Bài tập C — rotate credential hay giữ nguyên trong lúc outage?

Một credential của payment provider có thể xuất hiện trong trace export. Security muốn revoke ngay; Payments lo service sẽ không kết nối được nếu secret mới chưa đến tất cả worker.

**Yêu cầu:**

- Phân biệt confirmed exposure với credible suspicion.
- Lập inventory consumers và xác định đường phân phối secret mới.
- Đưa ra sequence rotation và điều kiện revoke secret cũ.
- Chọn ai approve, ai execute, ai verify.
- Nêu stop conditions nếu một consumer quan trọng auth fail.
- Nêu cách bảo toàn evidence và tránh đưa secret vào incident doc.

**Gợi ý đáp án:** Security Lead sở hữu đánh giá exposure và quyết định bảo mật theo policy; Credential/Service Owner xác nhận consumers và rollout; IC điều phối availability. Có thể cấp secret mới, rollout staged và verify trước khi revoke cũ nếu policy cho phép; nếu cần revoke khẩn, phối hợp kế hoạch fail-safe theo thẩm quyền. Secret value không được lưu trong chat/decision log.

### 17.4. Bài tập D — thông báo công khai có cam kết tài chính

Support muốn gửi email “mọi giao dịch thất bại sẽ được hoàn tiền trong 24 giờ”. Payments mới đối soát 30% giao dịch, Business chưa chốt phạm vi bù, Legal chưa review.

**Yêu cầu:**

1. Vì sao thông báo này là quyết định khó đảo?
2. Viết lại thông báo chỉ dùng fact đã xác nhận.
3. Xác định approvers và evidence cần trước khi cam kết refund/ETA.
4. Nếu thông tin sai đã gửi một phần khách hàng, lập correction plan.
5. Ghi quyết định, người duyệt, audience và timestamp.

**Gợi ý đáp án:** Không hứa hoàn tiền hoặc thời hạn khi chưa xác định giao dịch và quyền. Có thể thông báo đang kiểm tra một số giao dịch trong cửa sổ ảnh hưởng, hướng dẫn khách hàng dùng kênh chính thức và hẹn mốc cập nhật. Nếu đã gửi sai, giữ bản cũ, xác định audience, duyệt nội dung sửa và phát correction có lịch sử.

### 17.5. Bài tập E — chọn phương án nhỏ nhất không phải lúc nào cũng tốt nhất

Một route canary 1% không gây lỗi nhưng không đủ đại diện vì cohort chỉ gồm traffic thấp. Phương án chuyển 20% có thể kiểm chứng rõ hơn nhưng blast radius lớn hơn. Một phương án khác là dùng shadow traffic không commit side effects.

**Yêu cầu:**

1. So ba phương án theo value of information, blast radius, representativeness và reversibility.
2. Nêu điều kiện để canary nhỏ được coi là đủ mẫu.
3. Nêu cách cô lập side effects nếu shadow mode được dùng.
4. Xác định người chốt và điều kiện mở rộng.
5. Giải thích vì sao “phần trăm nhỏ nhất” không tự động là lựa chọn an toàn nhất.

**Gợi ý đáp án:** Phải cân bằng rủi ro và giá trị thông tin. Canary quá nhỏ có thể không đại diện; shadow có thể an toàn nếu output không ghi/charge/send side effects và không làm lộ dữ liệu; 20% có thể quá rộng nếu target chưa đủ capacity. Chọn theo policy, traffic mix, cohort, risk gates và verifier, không chỉ theo tỷ lệ.

### 17.6. Tiêu chí tự chấm

Bài làm đạt khi:

- Phân loại được hành động reversible, compensatable, partially reversible và effectively irreversible.
- Đánh giá cả cost of action, cost of delay và cost of lost options.
- Tách proposal, risk review, approval, execution, verification và closure.
- Có domain approver đúng cho data/security/business/legal.
- Có scope cụ thể, prerequisites, stop conditions và recovery/compensation plan.
- Không dùng backup, rollback, failover, queue purge/replay hoặc credential rotation như thao tác “mặc định an toàn”.
- Giữ evidence và không phát tán secret/PII.
- Có decision log và bàn giao approvals/actions đang mở.
- Thông báo khách hàng dựa trên facts đã xác minh và có quyền phát hành.
- Postmortem xem lại điều kiện hệ thống, không đổ lỗi người thực hiện.

## 18. Hậu kiểm và cải tiến khả năng ra quyết định

### 18.1. Đánh giá chất lượng quyết định theo thông tin tại thời điểm đó

Một quyết định có thể hợp lý khi được đưa ra nhưng kết quả cuối không như kỳ vọng. Hậu kiểm cần xem:

- Evidence nào có sẵn lúc chốt, evidence nào xuất hiện sau?
- Các giả định nào được ghi, giả định nào bị ẩn?
- Cost of delay đã được đánh giá hay chỉ cost of action?
- Có ai nêu rủi ro nhưng không có đường escalation?
- Quyền phê duyệt có rõ và khả dụng trong ca trực?
- Runbook có nêu stop conditions, rollback hoặc compensating action?
- Công cụ có giữ decision/action/audit history đủ để tái dựng?
- Có thể chia hành động thành staged steps để giữ lựa chọn không?
- Vì sao phương án bị hoãn được chọn lại hoặc loại bỏ?
- Truyền thông có nói quá mức xác minh không?

Không chấm quyết định bằng kết quả sau cùng một cách máy móc. **Hindsight bias** khiến người review quên mất sự bất định và áp lực mà người trực phải xử lý lúc đó.

### 18.2. Action items có tiêu chí nghiệm thu

| Khoảng trống | Cải tiến | Owner vai trò | Acceptance criteria |
| --- | --- | --- | --- |
| Không rõ failover authority | Viết decision/approval matrix cho DB và shared state | DB Reliability Owner | Tabletop xác định đúng approver và backup |
| Backup chưa restore-tested | Diễn tập restore/PITR và đo data-loss window | Backup/Storage Owner | Có kết quả restore test, RPO/RTO và owner |
| Queue replay không có guard | Thêm checkpoint, dedupe và bounded replay runbook | Messaging/Data Owner | Drill phát hiện duplicate và dừng đúng |
| Secret rotation gây outage | Consumer inventory và staged rotation drill | Security/Credential Owner | Tất cả consumers có owner/verification |
| Change approval trong major incident mơ hồ | Emergency change process và audit | Change Management Owner | Người trực xác định quyền/expiry được |
| Không có stop conditions | Bổ sung observable thresholds và stop owner | Service/Platform Owner | Diễn tập dừng đúng trước blast radius lớn |
| Decision log thiếu alternatives | Mẫu decision brief/record | Incident Program Owner | Handoff tái dựng được rationale/approval |
| Public statements quá sớm | Review matrix và correction workflow | Comms/Legal/Business Owner | Drill không phát claim chưa được xác minh |

### 18.3. Diễn tập các quyết định khó đảo riêng biệt

Không chỉ diễn tập “service down, rollback release”. Nên có các inject:

- Primary database không phản hồi, replica lag chưa rõ, old primary chưa fenced.
- Queue backlog lớn, message class trộn payment capture và notification.
- Credential có thể lộ trong log; rotation có thể làm outage.
- Region dự phòng có quota giới hạn, hai dịch vụ cùng muốn failover.
- Backup xanh nhưng restore test chưa từng chạy.
- Một thông báo khách hàng sắp phát có claim chưa được Payments/Legal xác nhận.
- Action đã approved nhưng điều kiện thực tế thay đổi trước khi execute.
- Người phê duyệt không phản hồi và on-call đang ở trong emergency policy.

Người điều phối diễn tập đánh giá **cách nêu bất định, xác định authority, giữ options, dừng đúng lúc, kiểm chứng và bàn giao**, không chỉ đo tốc độ bấm nút.

## 19. Runbook mẫu và checklist quyết định khó đảo

### 19.1. Runbook “High-impact / hard-to-reverse decision”

~~~markdown
# Major incident — high-impact decision record

## A. Decision identity
- Incident ID / Decision ID:
- Requested at UTC / decision due:
- Decision owner / domain approvers:
- Proposed by / technical reviewer:
- Action Owner / Verification Owner:
- Current incident mode and user impact:

## B. Objective and evidence
- Objective / harm to prevent:
- Evidence refs, source, scope, UTC, confidence:
- Unknowns / assumptions / evidence gaps:
- Cost of action:
- Cost of delay:
- Cost of lost options:

## C. Reversibility and scope
- Reversibility class:
- Services, regions, tenants, data, transactions:
- Side effects and dependencies:
- Blast radius / resource capacity:
- Data, security, privacy, legal or customer risks:

## D. Options
| Option | Expected benefit | Harm if fails | Delay cost | Reversibility | Required authority |
| --- | --- | --- | --- | --- | --- |
| A | ... | ... | ... | ... | ... |
| B | ... | ... | ... | ... | ... |
| Wait/contain | ... | ... | ... | ... | ... |

## E. Preconditions and execution
- Required approvals and evidence:
- Dry-run/checkpoint/snapshot if safe and authorized:
- Staged scope / canary / sequence:
- Stop conditions:
- Rollback or compensating action:
- Audit/change/job reference:
- Action started/completed UTC:

## F. Verification and handoff
- Technical verification:
- Business/data/security verification:
- Residual risks / pending unknowns:
- Next review / expiry of approval:
- Stakeholder communication and approver:
- Incoming owner ACK / effective handoff UTC:
- Postmortem owner and action items:
~~~

### 19.2. Checklist trước khi phê duyệt

- **Mục tiêu:** Hành động giải quyết vấn đề nào và hậu quả nào cần ngăn?
- **Bằng chứng:** Nguồn, scope, UTC, confidence và unknowns đã rõ?
- **Hậu quả:** Nếu thành công, thất bại hoặc chỉ một phần, điều gì xảy ra?
- **Chi phí chờ:** Hậu quả nếu không làm ngay có được nêu?
- **Mất lựa chọn:** Có làm mất dữ liệu, evidence, khả năng phục hồi hoặc đường điều tra?
- **Reversibility:** Có thể đảo, bù trừ hay chỉ khôi phục một phần?
- **Phạm vi:** Service, region, tenant, cohort, transaction window và dependency cụ thể?
- **Thẩm quyền:** Người đề xuất, domain approver, IC decision owner, action owner và verifier tách rõ?
- **Safety gates:** Data, Security, Privacy, Legal/Business controls đã đạt?
- **Phương án khác:** Có cách nhỏ hơn, staged, containment hoặc read-only để giảm bất định?
- **Prerequisites:** Backup/restore, fencing, idempotency, capacity, compatibility, secret distribution?
- **Stop conditions:** Có tín hiệu đo được và người chịu trách nhiệm dừng?
- **Recovery:** Rollback/forward fix/compensating action có thực tế và đã được duyệt?
- **Audit:** D/A IDs, timestamp, command/job reference và decision rationale được ghi?
- **Verification:** Ai xác minh user journey, data correctness và side effects?
- **Truyền thông:** Nội dung có facts, scope, approval và correction path?
- **Handoff:** Người nhận biết decision nào chưa thực hiện và điều kiện nào đã đổi?

### 19.3. Checklist khi đang thực hiện

- Người thực thi nhắc lại scope/resource/conditions.
- Chỉ chạy hành động đã được phê duyệt hoặc đã được ủy quyền rõ.
- Không mở rộng scope âm thầm.
- Quan sát stop signals và downstream effects liên tục.
- Ghi started/completed, output và actual runtime state.
- Dừng hoặc escalation khi preconditions không còn đúng.
- Không chạy rollback tự động nếu rollback có thể tạo side effects mới.
- Verification độc lập khi khả thi trước khi mở rộng.
- Đánh giá lại decision khi evidence/topology/capacity/impact đổi.
- Không công bố recovery hoặc data safety vượt phạm vi đã kiểm tra.

### 19.4. Checklist sau quyết định

- Decision và action được phân biệt rõ trong timeline.
- Kết quả được xác minh theo scope, không chỉ job success.
- Rủi ro còn lại có owner, next review và acceptance.
- Credential/access tạm thời được thu hồi đúng quy trình.
- Data reconciliation/compensation và evidence retention được bàn giao.
- Thông tin bên ngoài được cập nhật/đính chính nếu cần.
- Approval cũ được review nếu điều kiện đã thay đổi.
- Postmortem xem lại quyết định theo thông tin có lúc đó.
- Runbook/diễn tập được cập nhật với tiêu chí nghiệm thu.

**Ghi nhớ:** Quyết định có chi phí lớn hoặc khó đảo ngược cần một mức kiểm soát tương xứng với hậu quả, không phải một cuộc họp dài hơn cho mọi thao tác. Hãy tách đề xuất, phê duyệt, thực thi và kiểm chứng; đánh giá cả hành động, trì hoãn và những lựa chọn có thể mất; giữ scope nhỏ và staged khi phù hợp; xác định domain authority, stop conditions và cách bù trừ trước khi làm. Với dữ liệu, credential, queue, failover và thông báo công khai, một lần “đảo cấu hình” không nhất thiết đảo được hậu quả đã xảy ra. Ghi decision log đủ để người khác tiếp tục, kiểm tra outcome end-to-end và hậu kiểm theo bằng chứng tại thời điểm ra quyết định. Đó là cách Incident Command hành động nhanh mà vẫn bảo vệ dữ liệu, người dùng và khả năng phục hồi lâu dài.




