# Tài liệu thao tác, phương án phục hồi và danh sách kiểm tra

Một quy trình triển khai có thể được tự động hóa tốt nhưng vẫn gặp sự cố mà đội vận hành chưa biết phải phối hợp ra sao. Người trực có thể không rõ ai được quyền dừng rollout, lệnh nào an toàn để chạy, dependency nào cần phục hồi trước, dữ liệu nào phải đối chiếu hoặc điều kiện nào cho phép mở lại traffic. Khi thông tin nằm rải rác trong chat, ticket và trí nhớ của một vài cá nhân, thời gian phục hồi tăng và rủi ro thao tác sai cũng tăng.

Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, tài liệu thao tác (runbook), phương án phục hồi (recovery plan) và danh sách kiểm tra (checklist) là một phần của hệ thống triển khai. Chúng chuyển kiến thức vận hành thành hướng dẫn có thể thực hiện, kiểm chứng và cập nhật. Một tài liệu tốt phải giúp người trực xác định đúng tình huống, biết quyền hạn của mình, thực hiện từng bước có điều kiện, kiểm tra kết quả và dừng an toàn khi bằng chứng không khớp.

Bài này trình bày cách thiết kế, quản lý và sử dụng các tài liệu đó trong triển khai ứng dụng, rollback, phục hồi dữ liệu và xử lý sự cố. Trọng tâm là nội dung đủ cụ thể để hành động, đủ an toàn để tránh suy đoán và đủ rõ để một người chưa trực tiếp xây dựng hệ thống vẫn có thể phối hợp.

## 1. Phân biệt runbook, recovery plan và checklist

Ba loại tài liệu hỗ trợ nhau nhưng giải quyết các câu hỏi khác nhau.

### Runbook: thực hiện một tác vụ cụ thể

Runbook mô tả cách thực hiện một thao tác vận hành có mục tiêu và điều kiện rõ ràng. Ví dụ:

- Triển khai một release lên staging.
- Dừng rollout khi readiness không đạt.
- Chuyển traffic sang regional endpoint dự phòng.
- Rotate credential của một workload.
- Kiểm tra registry pull failure.
- Khôi phục một deployment về artifact trước đó.
- Drain node để bảo trì.

Runbook trả lời: **khi nào chạy, ai được chạy, cần chuẩn bị gì, thực hiện thế nào và xác nhận thành công bằng cách nào?**

### Recovery plan: khôi phục một dịch vụ hoặc khả năng

Recovery plan mô tả cách đưa hệ thống hoặc một phần nghiệp vụ trở lại trạng thái phục vụ sau sự cố. Phạm vi thường lớn hơn một thao tác đơn lẻ và có nhiều đội hoặc dependency.

Ví dụ:

- Khôi phục dịch vụ sau khi mất một region.
- Phục hồi database từ backup và transaction log.
- Khôi phục pipeline phát hành khi registry hoặc identity provider gặp outage.
- Khôi phục ứng dụng sau khi release gây lỗi dữ liệu.
- Phục hồi khả năng nhận và xử lý đơn hàng.

Recovery plan trả lời: **mục tiêu phục hồi là gì, thứ tự phục hồi các thành phần ra sao, dữ liệu được bảo vệ thế nào và điều kiện nào cho phép mở lại dịch vụ?**

### Checklist: xác nhận các điều kiện không bị bỏ sót

Checklist là tập hợp các mục cần xác nhận trước, trong hoặc sau một công việc. Ví dụ:

- Pre-deployment checklist.
- Production readiness checklist.
- Rollback checklist.
- Database restore checklist.
- Post-incident verification checklist.

Checklist trả lời: **những điều kiện quan trọng nào cần được xác nhận?**

Checklist không thay thế runbook nếu người thực hiện cần biết lệnh hoặc trình tự chi tiết. Runbook cũng không nên biến thành một danh sách dài không phân biệt điều kiện, hành động và kết quả.

### So sánh nhanh

| Tài liệu | Phạm vi | Câu hỏi chính | Đầu ra |
|---|---|---|---|
| Runbook | Một tác vụ hoặc tình huống | Thực hiện thế nào? | Trạng thái tác vụ đã xác minh |
| Recovery plan | Một dịch vụ hoặc capability | Phục hồi theo thứ tự nào? | Dịch vụ/data đạt tiêu chí phục hồi |
| Checklist | Một điểm kiểm soát | Đã kiểm tra đủ chưa? | Bằng chứng các điều kiện đã đạt |

## 2. Tài liệu là một phần của quy trình vận hành

Runbook không phải tài liệu tham khảo chỉ đọc khi có sự cố. Nó cần gắn với quy trình triển khai và hệ thống thực tế.

Một quy trình vận hành đầy đủ thường có:

1. Trigger hoặc điều kiện bắt đầu.
2. Owner và người có quyền quyết định.
3. Prerequisites và access cần thiết.
4. Hành động theo thứ tự.
5. Expected result cho từng bước.
6. Stop condition và cách escalation.
7. Verification sau thay đổi.
8. Evidence và record cần lưu.
9. Cleanup hoặc handoff.
10. Cách cập nhật tài liệu khi hệ thống thay đổi.

Nếu một bước chỉ nói “kiểm tra hệ thống” mà không nêu metric, endpoint, trạng thái hoặc nguồn bằng chứng cần xem, người thực hiện sẽ phải tự đoán. Nếu một bước nói “chạy lệnh deploy” mà không chỉ rõ environment, artifact và namespace, có thể tác động nhầm mục tiêu.

### Tài liệu phải khớp với automation

Nếu pipeline đã tự động hóa một phần thao tác, runbook cần nói rõ:

- Pipeline nào thực hiện bước đó.
- Input nào được truyền vào.
- Cách xác định đúng run/release.
- Cách kiểm tra output và exit status.
- Bước nào cần approval.
- Điều gì xảy ra khi pipeline bị gián đoạn.
- Cách tiếp tục hoặc khôi phục mà không tạo tác dụng phụ lặp.

Không hướng dẫn người vận hành chạy thủ công một bước vốn được automation sở hữu nếu điều đó tạo ra hai nguồn điều khiển cùng lúc.

## 3. Cấu trúc chuẩn của một runbook

Một runbook có thể dùng cấu trúc sau:

1. **Tên và mục tiêu:** tác vụ giải quyết vấn đề gì.
2. **Phạm vi:** service, environment, region và thành phần liên quan.
3. **Trigger:** điều kiện bắt đầu và tín hiệu kích hoạt.
4. **Owner:** người chịu trách nhiệm và người phê duyệt.
5. **Impact:** tác động dự kiến và blast radius.
6. **Prerequisites:** quyền, tool, artifact, config và dependency cần có.
7. **Pre-checks:** trạng thái phải xác nhận trước thao tác.
8. **Procedure:** các bước thực hiện theo thứ tự.
9. **Expected result:** kết quả mong đợi sau từng bước.
10. **Stop conditions:** điều kiện phải dừng hoặc escalation.
11. **Verification:** cách xác minh kết quả kỹ thuật và nghiệp vụ.
12. **Rollback/recovery:** cách quay lại hoặc phục hồi.
13. **Evidence:** log, release ID, timestamp và record cần lưu.
14. **Handoff:** trạng thái và việc còn lại cho ca trực tiếp theo.
15. **Maintenance:** owner tài liệu, version, ngày review và lịch sử thay đổi.

Không phải runbook nào cũng cần nhiều trang. Tác vụ đơn giản có thể gói gọn trong một trang, nhưng vẫn phải có trigger, target, điều kiện dừng và verification.

## 4. Xác định trigger và phạm vi áp dụng

Trigger phải mô tả tình huống đủ rõ để người trực biết tài liệu này có phù hợp hay không.

Trigger có thể là:

- Pipeline báo rollout thất bại.
- Error rate vượt guardrail sau release.
- Registry trả Unauthorized cho image pull.
- Một region không còn đáp ứng health policy.
- Database restore được yêu cầu theo incident.
- Một certificate sắp hết hạn.
- Change window bảo trì đã được phê duyệt.

### Gắn điều kiện và loại trừ

Ví dụ, runbook “Rollback orders-api” có thể áp dụng khi:

- Release mới đã nhận traffic.
- Có bằng chứng lỗi liên quan release.
- Artifact trước đó còn tồn tại và được phép triển khai.
- Schema/data hiện tại tương thích với artifact cũ.
- Người thực hiện có quyền rollback.

Không áp dụng tự động nếu:

- Lỗi đến từ dependency dùng chung.
- Database migration đã phá vỡ backward compatibility.
- Artifact cũ không còn trong registry.
- Hai site đang có write ownership chưa rõ.
- Incident commander đã chọn phương án forward fix.

Phạm vi và loại trừ giúp tránh áp dụng đúng quy trình cho sai tình huống.

## 5. Phân công vai trò và quyền quyết định

Sự cố triển khai thường liên quan nhiều nhóm: application, platform, database, network, security, product và support. Runbook cần xác định ai thực hiện và ai có quyền quyết định.

Các vai trò thường gặp:

- **Incident commander:** điều phối sự cố, đặt ưu tiên và quản lý quyết định tổng thể.
- **Service owner:** chịu trách nhiệm về hành vi và tiêu chí phục hồi của ứng dụng.
- **Deployment operator:** thực hiện hoặc giám sát thao tác triển khai.
- **Database owner:** đánh giá consistency, restore, migration và write authority.
- **Platform/network owner:** xử lý cluster, node, routing và connectivity.
- **Security owner:** tư vấn credential, access và containment.
- **Communications lead:** cập nhật trạng thái cho nhóm bị ảnh hưởng.
- **Scribe:** ghi timeline, quyết định và bằng chứng.

Một người có thể giữ nhiều vai trò trong incident nhỏ. Điều quan trọng là không để quyền quyết định bị mơ hồ.

### RACI cho một thao tác

RACI có thể dùng để xác định:

- **Responsible:** người trực tiếp thực hiện.
- **Accountable:** người chịu trách nhiệm cuối cùng.
- **Consulted:** người cần được tham vấn.
- **Informed:** người cần được cập nhật.

Ví dụ:

| Hoạt động | Service owner | Platform | Database | Incident commander |
|---|---|---|---|---|
| Pause rollout | A | R | I | C |
| Đánh giá replication | C | I | R/A | I |
| Chọn phương án failover | C | C | C | A |
| Thực hiện routing change | I | R | C | A |
| Xác minh nghiệp vụ | R/A | C | C | I |

Bảng chỉ là ví dụ. RACI thực tế phải phù hợp với cơ cấu và quyền vận hành của tổ chức.

## 6. Prerequisites và access cần thiết

Trước khi bắt đầu, runbook cần liệt kê những điều kiện cần có:

- Quyền truy cập đúng environment và project/account.
- Công cụ/CLI và phiên bản được hỗ trợ.
- Kết nối tới cluster, registry, database hoặc control plane.
- Artifact digest và config revision chính xác.
- Secret reference hoặc workload identity cần thiết.
- Approval hoặc change record nếu quy trình yêu cầu.
- Capacity và dependency sẵn sàng.
- Backup/restore point khi thao tác có rủi ro dữ liệu.
- Người liên hệ/escalation nếu bước thất bại.

Không ghi password, token hoặc private key vào runbook. Chỉ ghi tên secret reference, cách lấy credential qua cơ chế được phê duyệt và quyền tối thiểu cần thiết.

### Xác minh identity trước khi thay đổi

Runbook production cần yêu cầu người thực hiện xác nhận:

- Identity hiện tại.
- Account/project/subscription.
- Cluster/context.
- Namespace.
- Region/site.
- Service và release.
- Artifact digest hoặc package version.

Nếu một giá trị không khớp, dừng trước bước ghi. Không dựa vào context mặc định hoặc giá trị còn sót từ phiên terminal trước.

## 7. Thiết kế từng bước có thể kiểm chứng

Mỗi bước trong procedure nên có bốn phần:

- **Action:** thao tác cần thực hiện.
- **Target:** đối tượng cụ thể bị tác động.
- **Expected result:** trạng thái phải quan sát được.
- **Failure path:** hành động khi kết quả không đạt.

Ví dụ:

| Thành phần | Nội dung |
|---|---|
| Action | Kiểm tra release đang active |
| Target | orders-api / production / region-a |
| Expected result | Release ID và digest khớp change record |
| Failure path | Dừng runbook, xác minh environment và release metadata |

Tránh những chỉ dẫn không thể kiểm chứng như “đợi một lúc”, “kiểm tra thấy ổn” hoặc “nếu cần thì sửa cấu hình”. Thay bằng timeout, metric, ngưỡng và điều kiện cụ thể.

### Dùng checkpoint

Với tác vụ nhiều bước, tạo checkpoint sau các thao tác quan trọng:

- Artifact đã được xác minh.
- Backup/restore point đã được xác nhận.
- Primary cũ đã được fence.
- Secondary đã được promote.
- Traffic đã chuyển.
- Smoke test đã đạt.
- Business verification đã hoàn tất.

Nếu bước sau thất bại, checkpoint cho biết hệ thống đã ở trạng thái nào và có thể tiếp tục hoặc phục hồi từ đâu.

## 8. Stop condition và nguyên tắc an toàn

Runbook phải nói rõ khi nào không được tiếp tục.

Các stop condition phổ biến:

- Target/environment không khớp.
- Artifact digest không khớp release record.
- Thiếu quyền hoặc approval.
- Backup/restore point không xác minh được.
- Replication lag vượt RPO cho phép.
- Không xác định được write authority.
- Có nguy cơ split-brain.
- Health/metric đang xấu đi vượt guardrail.
- Dependency bắt buộc chưa sẵn sàng.
- Lệnh trả exit code khác 0 hoặc output không đúng dự kiến.
- Thao tác có thể phá hủy dữ liệu nhưng không có recovery path.

### Không biến cảnh báo thành điều kiện pass

Nếu bước kiểm tra không chạy được hoặc telemetry stale, trạng thái là unknown/hold. Không coi “không thấy lỗi” là bằng chứng thành công khi hệ thống quan sát không hoạt động.

### Giới hạn blast radius

Khi có thể, thực hiện trên một replica, một node, một tenant hoặc một phần traffic trước. Chỉ mở rộng sau khi checkpoint đạt. Với thao tác có tác động rộng hoặc không thể đảo ngược, yêu cầu review/approval theo policy.

## 9. Runbook triển khai một release

Một runbook deploy production có thể chia thành các giai đoạn.

### Trước khi triển khai

- Xác nhận change record và owner.
- Xác nhận environment, region và target.
- Xác minh artifact digest, signature/provenance và release metadata.
- Kiểm tra config revision và secret reference.
- Kiểm tra migration compatibility.
- Xác minh backup hoặc recovery point nếu thay đổi dữ liệu.
- Kiểm tra capacity, dependency và health baseline.
- Xác nhận rollback artifact và điều kiện rollback.
- Kiểm tra dashboard, alert và người trực.

### Trong khi triển khai

- Pause các release cạnh tranh nếu cần.
- Triển khai theo rollout strategy đã chọn.
- Theo dõi readiness, error rate, latency và saturation.
- Kiểm tra đúng version/digest ở từng cohort.
- Không promote khi gate chưa đạt.
- Ghi lại thời điểm, tỷ lệ traffic và kết quả từng checkpoint.

### Sau triển khai

- Xác minh workload và endpoint.
- Chạy smoke test và business test an toàn.
- Kiểm tra metric theo version/cohort.
- Theo dõi qua observation window và chu kỳ nghiệp vụ liên quan.
- Xác nhận migration/job/queue đã hoàn tất.
- Cập nhật release record và change record.
- Chuyển handoff cho ca trực tiếp theo nếu còn theo dõi.

## 10. Runbook rollback ứng dụng

Rollback ứng dụng thường gồm nhiều bước hơn việc đổi image tag.

Trước khi rollback, cần xác định:

- Artifact cũ có còn tồn tại và pull được không?
- Config cũ có còn tương thích không?
- Database schema có tương thích với binary cũ không?
- Message/event mới có được binary cũ hiểu không?
- Feature flag nào đã thay đổi?
- Có background job đang chạy bằng version mới không?
- Có side effect nghiệp vụ cần reconciliation không?

### Trình tự rollback mẫu

1. Xác nhận incident và release liên quan.
2. Pause rollout hoặc promotion.
3. Ghi lại artifact/config đang chạy.
4. Xác minh artifact rollback và compatibility.
5. Chọn rollback target theo release record.
6. Cập nhật desired state hoặc dùng cơ chế rollback được quản lý.
7. Theo dõi rollout về phiên bản cũ.
8. Xác minh runtime digest và config.
9. Chạy smoke test và business verification.
10. Theo dõi guardrails sau rollback.
11. Ghi nhận side effect/data reconciliation còn lại.

Nếu dùng GitOps, rollback thường được thể hiện bằng commit revert hoặc commit mới khôi phục desired state. Thao tác trực tiếp trong cluster có thể bị controller ghi đè nếu Git không được cập nhật theo quy trình.

### Điều kiện không nên rollback mù quáng

Không rollback binary cũ nếu schema đã thay đổi theo cách binary cũ không đọc được. Khi đó có thể cần forward fix, bridge release hoặc phục hồi dữ liệu theo kế hoạch riêng.

Rollback ứng dụng và rollback dữ liệu là hai quyết định khác nhau. Tài liệu phải nêu rõ phạm vi của từng thao tác.

## 11. Recovery plan cho một dịch vụ

Recovery plan cần bắt đầu từ mục tiêu dịch vụ và dữ liệu, không bắt đầu từ danh sách lệnh.

Các phần nên có:

- Service criticality và owner.
- SLO và business capability cần phục hồi.
- RTO/RPO theo workload/data class.
- Dependency map và thứ tự phục hồi.
- Backup, replica và restore procedure.
- Site/region dự phòng.
- Identity, secrets, certificates và network prerequisites.
- Capacity/degraded mode.
- Verification criteria.
- Communication và escalation.
- Kịch bản failback.
- Kết quả diễn tập gần nhất và các gap còn mở.

### Phân loại khả năng phục hồi

Có thể phân biệt:

- **Restart:** khởi động lại process/instance.
- **Redeploy:** triển khai lại artifact và config đã biết.
- **Rollback:** quay về phiên bản ứng dụng/cấu hình trước đó.
- **Failover:** chuyển vai trò hoặc traffic sang site/instance khác.
- **Restore:** phục hồi dữ liệu từ backup hoặc log.
- **Rebuild:** tạo lại tài nguyên từ desired state/IaC.
- **Reconcile:** đối chiếu và sửa sai lệch dữ liệu hoặc event.

Các hành động này không thay thế nhau. Restart không khôi phục dữ liệu đã mất; rollback không tự đảo ngược schema; failover không tự bảo đảm replica mới nhất.

## 12. Xác định dependency và thứ tự phục hồi

Ứng dụng thường phụ thuộc vào nhiều thành phần:

- DNS và network.
- Identity provider và secret manager.
- Registry và package repository.
- Database và cache.
- Queue/event broker.
- Object storage.
- Configuration/feature flag service.
- Certificate authority.
- Observability và alerting.
- External API/payment provider.

Một recovery plan nên xác định dependency nào cần có trước để ứng dụng có thể khởi động và dependency nào chỉ cần cho một số chức năng.

### Dependency graph

Ví dụ thứ tự phục hồi:

~~~mermaid
flowchart TD
    A[Network và identity] --> B[Secrets và certificates]
    B --> C[Database và storage]
    C --> D[Queue và cache]
    D --> E[Application workloads]
    E --> F[Ingress và traffic]
    F --> G[Smoke test và business verification]
    G --> H[Resume background jobs]
~~~

Đây là thứ tự tham khảo. Một số hệ thống cần queue trước application; một số workload có thể chạy read-only trước khi write path sẵn sàng. Runbook phải phản ánh dependency thực tế và điều kiện cho từng capability.

### Không phụ thuộc vòng tròn

Nếu application cần gọi service A để khởi động, nhưng service A cần application để phục hồi, kế hoạch có dependency vòng. Cần xác định bootstrap mode, degraded mode hoặc thứ tự tách rời để phá vòng phụ thuộc.

## 13. Phục hồi dữ liệu và kiểm soát restore

Restore database có thể ghi đè dữ liệu hiện tại hoặc đưa hệ thống về thời điểm trước một giao dịch. Vì vậy, runbook phải phân biệt mục tiêu restore và nơi restore.

Cần ghi rõ:

- Database/cluster và environment.
- Backup ID hoặc snapshot timestamp.
- Log position/LSN/transaction boundary nếu dùng point-in-time recovery.
- Target database/namespace.
- Cơ chế cách ly write traffic.
- Quyền thực hiện và approval.
- Encryption key và access cần thiết.
- Thời gian dự kiến và dung lượng.
- Validation sau restore.
- Quyết định cutover và rollback path.

### Restore không phải lúc nào cũng là overwrite

Có thể restore vào một cluster riêng, xác minh dữ liệu rồi mới cutover. Cách này giúp giữ nguyên nguồn để điều tra và giảm rủi ro ghi đè nhầm.

Không chạy restore vào production target khi chưa xác nhận backup, target và hậu quả dữ liệu. Nếu cần point-in-time recovery, ghi rõ thời điểm mục tiêu và timezone.

### Xác minh sau restore

- Database mở được và integrity check đạt.
- Schema/version đúng.
- Record count và watermark hợp lý.
- Constraint/index hoạt động.
- Application có thể đọc/ghi theo test an toàn.
- Queue/event offset được đối chiếu.
- Dữ liệu quan trọng được reconciliation.
- Backup mới được tạo sau khi phục hồi nếu policy yêu cầu.

## 14. RPO, RTO và tiêu chí phục hồi

RTO và RPO phải được ghi theo dịch vụ hoặc data class.

- **RTO:** khoảng thời gian tối đa để khôi phục capability.
- **RPO:** mức dữ liệu có thể mất tính theo thời điểm hoặc transaction boundary.

Ví dụ định tính:

| Capability | RTO mục tiêu | RPO mục tiêu | Verification |
|---|---|---|---|
| Public read API | Ngắn | Có thể chấp nhận stale data ngắn | Request success và latency |
| Order creation | Theo business requirement | Rất thấp | Transaction và ledger reconciliation |
| Analytics pipeline | Có thể dài hơn | Theo event retention | Backlog được xử lý đủ |
| Audit records | Theo policy | Rất thấp | Sequence/watermark không thiếu |

Không đặt một con số chung cho mọi thành phần. Một dịch vụ có thể khôi phục API trong 10 phút nhưng cần thêm thời gian để xác minh dữ liệu hoặc chạy backlog.

### Phân biệt service recovery và business recovery

- **Technical recovery:** process, endpoint và dependency hoạt động.
- **Business recovery:** người dùng hoàn thành được luồng nghiệp vụ, dữ liệu nhất quán và tác vụ tồn đọng đã được xử lý.

Không đóng incident chỉ vì health endpoint trả 200 nếu giao dịch hoặc dữ liệu vẫn chưa được đối chiếu.

## 15. Communication plan trong triển khai và phục hồi

Runbook cần xác định ai được cập nhật, qua kênh nào và tần suất ra sao. Thông tin phải đủ để phối hợp nhưng không tiết lộ secret hoặc dữ liệu nhạy cảm.

Một status update có thể gồm:

- Incident/change ID.
- Service và environment bị ảnh hưởng.
- Thời điểm bắt đầu và trạng thái hiện tại.
- Tác động quan sát được.
- Hành động đang thực hiện.
- Quyết định đã được xác nhận.
- Rủi ro hoặc giới hạn còn lại.
- Thời điểm cập nhật tiếp theo.
- Owner hoặc nhóm liên hệ.

### Phân biệt fact, hypothesis và decision

- **Fact:** registry trả Unauthorized ở node pool B.
- **Hypothesis:** credential provider có thể chưa nhận token mới.
- **Decision:** pause rollout và kiểm tra identity binding.
- **Outcome:** sau khi sửa binding, pull thành công ở nhóm node thử nghiệm.

Phân biệt các loại thông tin giúp tránh biến giả thuyết thành kết luận. Ghi lại thời điểm và người đưa ra quyết định.

### Communication khi có tác động người dùng

Nếu incident ảnh hưởng người dùng, cần dùng thông điệp đã được tổ chức phê duyệt, tránh khẳng định nguyên nhân hoặc thời gian phục hồi khi chưa có bằng chứng. Cập nhật nội bộ và thông báo bên ngoài có thể có mức chi tiết khác nhau.

## 16. Evidence, timeline và change record

Một thao tác quan trọng cần để lại bằng chứng có thể truy vết.

Các trường hữu ích:

- Change/incident ID.
- Service, environment, region và resource.
- Release ID, artifact digest và config revision.
- Người hoặc automation identity thực hiện.
- Timestamp và timezone.
- Lệnh hoặc action identifier đã chạy.
- Exit status và expected result.
- Metric trước/sau.
- Approval và decision record.
- Link tới log, trace, dashboard hoặc ticket.
- Side effect và việc cần theo dõi tiếp.

Không lưu password, token, private key hoặc nội dung Secret vào record. Dùng secret reference hoặc identifier không nhạy cảm.

### Ghi timeline trong incident

Timeline nên phân biệt:

- Phát hiện.
- Xác nhận.
- Tuyên bố incident.
- Pause rollout.
- Thay đổi kỹ thuật.
- Traffic chuyển.
- Dịch vụ phục hồi.
- Business verification.
- Kết thúc theo dõi.

Timeline giúp đo RTO thực tế và tìm bước gây chậm trễ. Timestamp phải đồng bộ và có timezone rõ ràng.

## 17. Checklist theo vòng đời triển khai

Checklist có thể chia thành nhiều điểm kiểm soát thay vì một danh sách dài.

### Pre-deployment

- [ ] Change record có owner và phạm vi.
- [ ] Target environment/region/namespace đã xác minh.
- [ ] Artifact digest và provenance hợp lệ.
- [ ] Config revision và secret reference đúng.
- [ ] Compatibility với schema/message đã được đánh giá.
- [ ] Capacity và dependency sẵn sàng.
- [ ] Health baseline và guardrail có thể quan sát.
- [ ] Rollback/recovery path khả dụng.
- [ ] Người trực và escalation contact đã xác định.
- [ ] Approval gate đã đạt nếu policy yêu cầu.

### During deployment

- [ ] Rollout đúng strategy và cohort.
- [ ] Mỗi gate có kết quả rõ.
- [ ] Exit status và controller status được kiểm tra.
- [ ] Runtime version/digest khớp desired state.
- [ ] Readiness và smoke test đạt.
- [ ] Error rate/latency/saturation trong guardrail.
- [ ] Không có migration hoặc background job ngoài kế hoạch.
- [ ] Không promote khi telemetry stale hoặc sample chưa đủ.

### Post-deployment

- [ ] Business flow quan trọng được xác minh.
- [ ] Metric theo version/cohort đạt.
- [ ] Queue/backlog và scheduled job bình thường.
- [ ] Data integrity và migration state được xác nhận.
- [ ] Alert và dashboard phản ánh release mới.
- [ ] Release/change record được cập nhật.
- [ ] Handoff và observation window được xác định.
- [ ] Tài liệu được cập nhật nếu phát hiện bước không chính xác.

## 18. Checklist rollback

Trước rollback:

- [ ] Xác định release và nguyên nhân liên quan.
- [ ] Pause rollout và giữ bằng chứng.
- [ ] Xác định artifact/config target.
- [ ] Artifact cũ còn pull được và đã xác minh.
- [ ] Schema/message compatibility đã được đánh giá.
- [ ] Background job và side effect đã được xem xét.
- [ ] Quyền và approval phù hợp.
- [ ] Có người theo dõi metric sau rollback.

Sau rollback:

- [ ] Desired state/runtime version khớp.
- [ ] Replica mới Ready.
- [ ] Smoke test và business test đạt.
- [ ] Error rate/latency trở về mức chấp nhận.
- [ ] Không có hai version cùng xử lý write không kiểm soát.
- [ ] Data reconciliation được ghi nhận.
- [ ] Incident/change record cập nhật kết quả.
- [ ] Nguyên nhân gốc được chuyển thành follow-up action.

## 19. Checklist disaster recovery và failover

### Trước khi failover

- [ ] Incident và failure domain đã được xác nhận.
- [ ] Primary/secondary role được xác định.
- [ ] Replication lag/watermark được kiểm tra.
- [ ] RPO dự kiến và data loss risk được ghi nhận.
- [ ] Fencing hoặc write ownership protocol sẵn sàng.
- [ ] Secondary có artifact/config/secrets/certificates.
- [ ] Capacity và dependency đủ cho degraded/full load.
- [ ] Người có quyền quyết định đã tham gia.

### Trong failover

- [ ] Primary cũ được fence hoặc quyền ghi bị thu hồi.
- [ ] Secondary được promote theo procedure.
- [ ] Database/queue role và consistency được xác minh.
- [ ] Workload readiness đạt.
- [ ] Routing chuyển theo từng bước.
- [ ] Connection draining/reconnect được xử lý.
- [ ] Business transaction test đạt.
- [ ] Metric và traffic theo site được theo dõi.

### Sau failover

- [ ] Write authority duy nhất được xác nhận.
- [ ] Transaction/event gần watermark được reconciliation.
- [ ] Queue/scheduler ownership đúng.
- [ ] RPO/RTO thực tế được ghi nhận.
- [ ] Site cũ chưa được đưa trở lại làm writer.
- [ ] Failback plan có owner và điều kiện riêng.
- [ ] Incident record và communication được cập nhật.

## 20. Checklist database restore

- [ ] Đã xác định đúng database/cluster/environment.
- [ ] Backup và log chain được xác minh.
- [ ] Target restore tách biệt hoặc đã có approval overwrite.
- [ ] Point-in-time và timezone rõ ràng.
- [ ] Encryption key và access sẵn sàng.
- [ ] Write traffic đã được kiểm soát.
- [ ] Restore hoàn tất với exit status thành công.
- [ ] Integrity/schema/index validation đạt.
- [ ] Record count/watermark/business invariant hợp lý.
- [ ] Application test an toàn đạt.
- [ ] Queue/event offset được đối chiếu.
- [ ] Cutover và rollback path đã xác nhận.
- [ ] Backup mới được tạo theo policy.

## 21. Ví dụ runbook: dừng rollout và quay về release trước

Ví dụ dưới đây mô tả cấu trúc một runbook. Tên service, environment và lệnh phải được thay bằng cấu hình đã xác minh của hệ thống thực tế.

### Mục tiêu và trigger

- Service: orders-api.
- Environment: production.
- Trigger: rollout mới vi phạm error-rate guardrail hoặc business smoke test thất bại.
- Owner: service owner và deployment operator.
- Decision authority: incident/change authority theo policy.
- Expected outcome: release trước được phục hồi và business path hoạt động.

### Prerequisites

- Release ID hiện tại và release trước đã được xác định.
- Artifact digest cũ còn tồn tại trong registry.
- Config revision tương thích.
- Database/schema compatibility đã được đánh giá.
- GitOps repository và controller đang hoạt động.
- Dashboard và người trực sẵn sàng theo dõi.

### Procedure

1. Xác nhận service, production target và release ID.
2. Pause rollout hoặc promotion tự động.
3. Lưu metric, event, log và digest của release hiện tại.
4. Xác minh artifact/config revision cần rollback.
5. Kiểm tra compatibility với schema và message hiện tại.
6. Tạo revert/rollback change theo cơ chế quản lý cấu hình.
7. Review/approve theo policy.
8. Để controller reconcile desired state.
9. Theo dõi rollout và xác minh runtime digest.
10. Chạy smoke test không tạo giao dịch thật hoặc dùng test account an toàn.
11. Kiểm tra error rate, latency và business metric.
12. Ghi nhận kết quả và side effect cần reconciliation.

### Stop conditions

- Không xác định được release trước.
- Artifact cũ không tồn tại hoặc signature không hợp lệ.
- Schema hiện tại không tương thích binary cũ.
- Không xác định được write ownership.
- Controller hoặc target environment không đúng.
- Rollback làm tăng lỗi hoặc tạo data inconsistency.

Nếu gặp stop condition, giữ rollout ở trạng thái an toàn, escalation đến owner và chọn forward fix/recovery plan phù hợp. Không tiếp tục bằng cách đoán digest hoặc thay đổi trực tiếp nhiều resource.

### Verification

- Runtime image digest khớp rollback target.
- Desired state Git khớp runtime.
- Workload Ready và endpoint healthy.
- Business smoke test đạt.
- Metric trong observation window đạt.
- Không còn rollout controller đang promote release mới.
- Incident/change record có đầy đủ evidence.

## 22. Ví dụ recovery plan: mất một region

### Mục tiêu

Khôi phục các capability quan trọng ở region dự phòng trong giới hạn RTO/RPO đã xác định cho dịch vụ.

### Kích hoạt

- Regional health check thất bại từ nhiều vantage point.
- Service owner và incident commander xác nhận failure.
- Primary không thể phục vụ hoặc không còn an toàn để tiếp tục ghi.

### Các workstream

| Workstream | Owner chính | Kết quả cần đạt |
|---|---|---|
| Incident coordination | Incident commander | Phạm vi, ưu tiên và quyết định rõ |
| Data | Database owner | Replica/restore và write authority an toàn |
| Platform | Platform owner | Workload và dependency sẵn sàng |
| Network/routing | Network/platform | Traffic đến đúng site |
| Application | Service owner | Business flow hoạt động |
| Communication | Communications lead | Stakeholder nhận trạng thái đúng |

### Recovery sequence

1. Xác nhận sự cố và pause các thay đổi không liên quan.
2. Xác định capability ưu tiên và data class.
3. Kiểm tra replication watermark và RPO.
4. Fence primary cũ hoặc xác minh protocol đã thu hồi quyền ghi.
5. Promote data service theo runbook riêng.
6. Xác minh queue, object storage, secret và certificate.
7. Scale application ở site dự phòng.
8. Kiểm tra readiness và dependency.
9. Chuyển traffic từng bước.
10. Chạy smoke test và transaction verification.
11. Reconcile dữ liệu gần thời điểm failover.
12. Theo dõi SLO, capacity và business outcome.
13. Ghi RTO/RPO thực tế và kế hoạch failback.

### Điều kiện hoàn tất

- Site đích nhận đúng traffic.
- Write authority duy nhất được xác nhận.
- Data integrity và reconciliation đạt tiêu chí.
- Business capability ưu tiên hoạt động.
- Metric và capacity trong ngưỡng.
- Việc còn lại có owner và deadline.
- Failback được quản lý như một change riêng.

## 23. Kiểm thử và diễn tập runbook

Một runbook chưa được thực hiện trong môi trường tương đương chỉ là giả thuyết. Diễn tập giúp phát hiện lệnh lỗi thời, quyền thiếu, dependency bị bỏ quên và thời gian thực tế dài hơn dự kiến.

Các hình thức:

- **Tabletop exercise:** các nhóm đi qua kịch bản và quyết định mà không thay đổi hệ thống.
- **Dry run:** thực hiện kiểm tra và mô phỏng bước, không áp dụng thay đổi có tác động.
- **Staging exercise:** diễn tập trên môi trường tương đương.
- **Game day:** tạo một failure condition có giới hạn và quan sát phản ứng.
- **Restore drill:** phục hồi backup thật vào môi trường cô lập.
- **Failover drill:** chuyển traffic/role theo phạm vi được phê duyệt.

### Kịch bản nên thử

- Registry không truy cập được.
- Credential hết hạn.
- Image không tương thích architecture.
- Readiness không đạt sau release.
- Migration hoàn tất một phần.
- Primary database mất kết nối.
- Replication lag vượt ngưỡng.
- DNS resolver giữ cache cũ.
- Secondary thiếu capacity.
- Restore point không dùng được.
- Người thực hiện thiếu quyền.
- Automation bị gián đoạn giữa hai checkpoint.

### Đo kết quả

Ghi lại:

- Thời gian tìm thấy runbook.
- Thời gian xác định đúng owner.
- Thời gian đến quyết định.
- Thời gian thực hiện từng bước.
- RTO/RPO đạt được.
- Bước nào không rõ hoặc không chạy được.
- Quyết định nào thiếu authority.
- Bằng chứng nào không có.
- Follow-up action, owner và deadline.

Không chỉ đánh giá người thực hiện. Nếu tài liệu sai hoặc hệ thống thiếu quyền, đó là vấn đề của quy trình cần được sửa.

## 24. Quản lý version và ownership của tài liệu

Runbook có thể lỗi thời khi service đổi tên, cluster chuyển context, CLI thay flag hoặc secret provider thay cơ chế xác thực.

Mỗi tài liệu nên có:

- Document ID.
- Service/component.
- Owner team.
- Technical reviewer.
- Operational reviewer.
- Version hoặc Git revision.
- Last reviewed date.
- Next review trigger/date.
- Related runbook/recovery plan.
- Change history.

### Review theo sự kiện

Ngoài lịch review định kỳ, cần cập nhật tài liệu khi:

- Thay đổi kiến trúc hoặc dependency.
- Thay đổi deployment strategy.
- Đổi registry, identity hoặc secret manager.
- Đổi DNS/global routing.
- Thay schema hoặc data recovery procedure.
- Phát hiện runbook step sai trong incident/drill.
- Thay đổi RTO/RPO hoặc business priority.

Tài liệu không có owner thường không được cập nhật. Mỗi runbook quan trọng cần một nhóm chịu trách nhiệm và cơ chế review thay đổi.

### Tài liệu như code

Lưu tài liệu gần code/config khi phù hợp, dùng pull request để review và lịch sử version để truy vết. Có thể kiểm tra:

- Link và path còn tồn tại.
- Code block có syntax hợp lệ.
- Lệnh không chứa secret.
- Placeholder được đánh dấu rõ.
- Mọi thao tác ghi có target và expected result.
- Các thuật ngữ/field thống nhất.
- Owner và review date có giá trị.

Tài liệu thao tác vẫn cần kiểm thử bằng diễn tập; lint Markdown không chứng minh lệnh an toàn hoặc đúng với production.

## 25. Chất lượng nội dung và khả năng sử dụng khi incident

Người trực thường đọc runbook dưới áp lực thời gian. Nội dung cần dễ quét và dễ xác định bước tiếp theo.

Các nguyên tắc:

- Đặt trigger, impact và stop condition ở đầu.
- Dùng tiêu đề mô tả hành động.
- Mỗi bước có một mục tiêu rõ.
- Ghi rõ environment và target.
- Đưa lệnh gần với bước sử dụng.
- Phân biệt lệnh chỉ đọc và lệnh thay đổi.
- Nêu expected output hoặc trạng thái cần quan sát.
- Giải thích placeholder và cách thay giá trị.
- Không giấu điều kiện quan trọng trong ghi chú cuối.
- Có link tới dashboard và owner liên quan.
- Có phiên bản ngắn để xử lý khẩn cấp nếu tài liệu dài.

### Tránh placeholder mơ hồ

Không viết:

~~~bash
kubectl --context CONTEXT apply -f FILE
~~~

mà không giải thích CONTEXT và FILE lấy từ đâu. Nên ghi rõ đây là placeholder, nguồn giá trị và cách xác minh target trước khi chạy. Không dùng một ví dụ có tên production như thể đó là lệnh có thể chạy nguyên trạng.

### Phân biệt read-only và mutating action

Đánh dấu các bước:

- Read-only inspection.
- Reversible change.
- Potentially disruptive change.
- Destructive/irreversible action.

Với thao tác destructive, nêu approval, backup, target confirmation và stop condition trước lệnh. Người đọc không nên phải suy luận mức độ tác động.

## 26. Những anti-pattern thường gặp

- **Runbook chỉ có danh sách lệnh:** thiếu trigger, target, expected result và failure path.
- **Không có owner:** không biết ai duy trì hoặc quyết định.
- **Dùng context mặc định:** có thể thao tác nhầm cluster/account.
- **Ghi secret trong tài liệu:** credential bị sao chép rộng và tồn tại lâu.
- **Không có stop condition:** người thực hiện tiếp tục dù bằng chứng sai.
- **Không có verification:** lệnh chạy xong bị hiểu nhầm là dịch vụ đã phục hồi.
- **Rollback không xét schema:** binary cũ không tương thích dữ liệu mới.
- **Recovery plan chỉ nói “restore backup”:** không có target, point-in-time, validation hoặc cutover.
- **Chỉ có checklist:** không mô tả cách xử lý khi một mục fail.
- **Tài liệu không được diễn tập:** lệnh hoặc quyền có thể đã lỗi thời.
- **Không ghi timeline:** khó đánh giá RTO và nguyên nhân chậm.
- **Không phân biệt fact và hypothesis:** đội vận hành hành động dựa trên kết luận chưa xác minh.
- **Không có failback plan:** site cũ được đưa lại quá sớm.
- **Không lưu evidence:** không thể truy vết hoặc cải thiện quy trình.
- **Tài liệu quá dài nhưng không có mục lục/quick path:** người trực không tìm được bước cần thiết.

## 27. Checklist quản trị runbook và recovery plan

### Ownership và scope

- [ ] Mỗi tài liệu có owner và reviewer.
- [ ] Service, environment, region và component được nêu rõ.
- [ ] Trigger và điều kiện không áp dụng được mô tả.
- [ ] RTO/RPO và business priority có nguồn xác nhận.
- [ ] Role và decision authority rõ ràng.

### Nội dung thực thi

- [ ] Prerequisites và access được liệt kê.
- [ ] Identity và target phải được xác minh.
- [ ] Mỗi action có expected result.
- [ ] Stop condition và escalation có sẵn.
- [ ] Read-only và mutating action được phân biệt.
- [ ] Rollback/recovery path được nêu.
- [ ] Không có secret hoặc credential literal.

### Verification và evidence

- [ ] Health, SLI/SLO và business checks được định nghĩa.
- [ ] Data integrity và dependency checks có tiêu chí.
- [ ] Release/incident ID và timestamp được lưu.
- [ ] Kết quả từng checkpoint có thể truy vết.
- [ ] Handoff và follow-up owner rõ ràng.

### Maintenance và exercise

- [ ] Version và ngày review được ghi.
- [ ] Tài liệu được cập nhật khi kiến trúc thay đổi.
- [ ] Link, lệnh và placeholder được kiểm tra.
- [ ] Đã diễn tập trong môi trường phù hợp.
- [ ] RTO/RPO thực tế được đo.
- [ ] Gap từ drill/incident có owner và deadline.

## Kết luận

Runbook hướng dẫn một tác vụ cụ thể; recovery plan điều phối việc khôi phục dịch vụ và dữ liệu; checklist xác nhận các điều kiện quan trọng. Cả ba cần cùng một nền tảng: phạm vi rõ, owner và quyền quyết định, prerequisite, target được xác minh, bước thực hiện có expected result, stop condition, verification và evidence.

Trong triển khai ứng dụng, cần chuẩn bị trước quy trình deploy, rollback, failover, restore và failback. Tài liệu phải phù hợp với automation, không chứa secret, phân biệt thao tác chỉ đọc với thao tác thay đổi và nêu rõ khi nào phải dừng. Diễn tập định kỳ, ghi nhận RTO/RPO thực tế và cập nhật sau mỗi thay đổi giúp đội vận hành phục hồi nhất quán, giảm phụ thuộc vào trí nhớ cá nhân và tránh biến một sự cố kỹ thuật thành sự cố phối hợp.

