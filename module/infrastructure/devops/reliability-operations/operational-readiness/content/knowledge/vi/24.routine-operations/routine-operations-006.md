# Kiểm soát thao tác quản trị hoặc sửa dữ liệu có tác động lớn

Một thao tác vận hành có thể chỉ gồm một lệnh thay đổi cấu hình, một câu lệnh cập nhật dữ liệu hoặc một lần điều chỉnh quyền truy cập, nhưng hậu quả có thể ảnh hưởng tới toàn bộ dịch vụ. Xóa nhầm bản ghi, thay đổi policy quá rộng, chuyển traffic sai region, chạy migration không tương thích hoặc cấp quyền quản trị không đúng người đều có thể gây gián đoạn, mất dữ liệu và làm tăng phạm vi sự cố.

Kiểm soát thao tác quản trị hoặc sửa dữ liệu có tác động lớn là quy trình bảo đảm một thay đổi được hiểu rõ, có owner, được đánh giá và phê duyệt đúng mức, thực hiện trong phạm vi giới hạn, có bằng chứng trước/sau và có phương án phục hồi khả thi. Quy trình cần xác định ai yêu cầu, ai đánh giá, ai phê duyệt, ai thực hiện, ai xác minh và điều kiện nào buộc phải dừng. Với dữ liệu, phải biết chính xác tập bản ghi bị tác động, nguồn dữ liệu chuẩn, tính nhất quán và cách đối soát sau thay đổi.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, khả năng kiểm soát thao tác rủi ro cao là một phần của readiness trước production. Module học đánh giá mức sẵn sàng vận hành từ ownership, SLI/SLO và năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Vì vậy, dịch vụ cần chứng minh các thao tác quản trị và sửa dữ liệu có thể được thực hiện an toàn trong điều kiện bình thường lẫn khẩn cấp, có audit và có cách xác minh tác động lên hành trình nghiệp vụ. Operational Readiness Review (ORR) cần xem xét quy trình, quyền, công cụ, bằng chứng diễn tập và khả năng phục hồi.

## 1. Nhận diện thao tác có tác động lớn

### 1.1. Những nhóm thao tác cần kiểm soát

Một thao tác cần kiểm soát chặt khi có thể ảnh hưởng đáng kể tới tính sẵn sàng, tính toàn vẹn, tính bảo mật, quyền truy cập hoặc nghĩa vụ nghiệp vụ. Ví dụ:

- Thay đổi IAM role, permission, policy, group membership hoặc service identity.
- Thay đổi network route, firewall rule, DNS, certificate, ingress hoặc traffic steering.
- Sửa cấu hình production, feature flag, secret reference hoặc tham số giới hạn tải.
- Chạy database migration, cập nhật/xóa hàng loạt, sửa trạng thái giao dịch hoặc backfill dữ liệu.
- Thay đổi replication, failover, retention, backup policy hoặc storage lifecycle.
- Replay queue, redrive DLQ, điều chỉnh consumer offset hoặc chạy lại batch.
- Xóa tài nguyên, thu hồi credential, rotate key hoặc thay đổi trust boundary.
- Thực hiện thao tác có thể ảnh hưởng nhiều tenant, region, tài khoản hoặc customer journey.

Không phải mọi thao tác đều cần cùng một mức phê duyệt. Restart một instance theo runbook đã được duyệt có thể là thao tác thường lệ; thay đổi quyền của toàn bộ production account hoặc cập nhật trạng thái hàng triệu giao dịch cần đánh giá rủi ro và kiểm soát độc lập cao hơn.

### 1.2. Phân biệt thao tác thường lệ, thay đổi có kế hoạch và emergency change

| Loại | Đặc điểm | Kiểm soát chính |
|---|---|---|
| Routine operation | Lặp lại, tác động đã hiểu, có runbook và giới hạn rõ | Role phù hợp, checklist, log và xác minh sau thao tác |
| Planned high-impact change | Có kế hoạch, có thời gian đánh giá và phối hợp | Change record, risk assessment, approval, window, rollback và communication |
| Emergency change | Cần hành động nhanh để giảm tác động incident hoặc rủi ro bảo mật | Trigger rõ, quyền khẩn cấp giới hạn, ghi nhận quyết định và post-use review |
| Data correction | Sửa dữ liệu đã sai hoặc không nhất quán | Xác định nguồn chuẩn, tập bản ghi, dry-run, approval nghiệp vụ, audit và reconciliation |

Một thao tác lặp lại thường xuyên nhưng có tác động lớn vẫn cần được quản lý như quy trình chuẩn hóa. Việc quen tay không làm giảm blast radius. Nếu một emergency change trở thành việc lặp lại, cần chuyển nó thành quy trình có kế hoạch hoặc cải thiện thiết kế hệ thống.

### 1.3. Đánh giá tác động và blast radius

Trước khi thực hiện, xác định:

- Thành phần, môi trường, region, tenant và nhóm người dùng bị ảnh hưởng.
- Số lượng tài nguyên hoặc bản ghi tối đa có thể thay đổi.
- Hành trình nghiệp vụ và SLI/SLO liên quan.
- Khả năng ảnh hưởng dữ liệu, tiền, quyền truy cập hoặc audit.
- Dependency và hệ thống downstream nhận tác động.
- Khả năng phát sinh side effect không thể đảo ngược.
- Thời gian phát hiện và thời gian phục hồi nếu thay đổi sai.

Blast radius cần được mô tả bằng phạm vi cụ thể. “Cập nhật bảng orders” chưa đủ rõ; cần biết điều kiện lọc, số bản ghi ước tính, tenant/partition nào, khoảng thời gian nào và các hệ thống downstream nào sẽ nhận sự kiện.

### 1.4. Ma trận rủi ro

Có thể đánh giá rủi ro theo mức tác động và khả năng xảy ra lỗi:

| Tác động | Ví dụ | Kiểm soát gợi ý |
|---|---|---|
| Thấp | Thay đổi một dashboard hoặc metadata không ảnh hưởng người dùng | Peer review và xác minh cơ bản |
| Trung bình | Thay đổi một cấu hình service có thể rollback nhanh | Change record, owner approval, canary và monitoring |
| Cao | Thay đổi IAM, routing, schema hoặc dữ liệu production có phạm vi giới hạn | Hai người kiểm tra, approval độc lập, dry-run, backup/recovery và checkpoint |
| Rất cao | Xóa/cập nhật hàng loạt, thay đổi dữ liệu tài chính, quyền toàn hệ thống hoặc failover diện rộng | Business/security approval phù hợp, dual control, giới hạn theo batch, dừng tự động và reconciliation |

Ma trận là hướng dẫn; tổ chức cần ánh xạ vào change policy và severity model. Nếu không xác định được tác động hoặc không thể ước lượng phạm vi, nâng mức đánh giá và yêu cầu thêm bằng chứng trước khi thực hiện.

## 2. Xác định owner, người phê duyệt và người thực hiện

### 2.1. Vai trò tối thiểu

Một thao tác rủi ro cao cần phân biệt các trách nhiệm:

- **Requester:** nêu nhu cầu, mục tiêu, phạm vi và thời điểm mong muốn.
- **Service/Data Owner:** xác nhận tác động nghiệp vụ, nguồn dữ liệu chuẩn và điều kiện chấp nhận.
- **Technical Reviewer:** kiểm tra phương án, script, query, cấu hình, giới hạn và khả năng phục hồi.
- **Approver:** chấp thuận theo mức rủi ro và policy.
- **Executor:** thực hiện đúng phiên bản đã phê duyệt.
- **Verifier:** xác nhận kết quả độc lập hoặc theo checklist đã định nghĩa.
- **Incident Commander/Change Coordinator:** điều phối khi thao tác nằm trong incident hoặc change window lớn.

Với thao tác nhỏ, một người có thể kiêm một số vai trò. Với thay đổi có tác động lớn, người viết script không nên là người duy nhất review và xác nhận kết quả của chính script đó.

### 2.2. Separation of duties và four-eyes principle

Separation of duties giảm nguy cơ một người tự yêu cầu, tự phê duyệt, tự thực hiện và tự xác nhận thay đổi. Four-eyes principle yêu cầu ít nhất một người thứ hai kiểm tra các thông tin quan trọng trước khi hành động.

Kiểm tra độc lập nên tập trung vào:

- Mục tiêu và lý do nghiệp vụ.
- Resource/data scope và điều kiện lọc.
- Lệnh, script, migration hoặc policy diff.
- Số lượng bản ghi/tài nguyên dự kiến bị ảnh hưởng.
- Điều kiện dừng và cách rollback/compensate.
- Cửa sổ thực hiện, thông báo và người trực giám sát.

Không xem một lượt approve hình thức là review. Reviewer cần có đủ context và thời gian để hiểu chính xác hành động sẽ làm gì.

### 2.3. Approval theo rủi ro

Approval có thể đến từ service owner, data owner, security, platform, database owner hoặc business owner tùy loại thay đổi. Một thao tác sửa dữ liệu giao dịch có thể cần business/data owner xác nhận semantics; thay đổi IAM cần security/IAM owner; thay đổi network diện rộng cần platform/network owner.

Ghi rõ ai có quyền chấp thuận, điều kiện nào yêu cầu nhiều approver và ai thay thế khi người chính vắng mặt. Không tự suy ra approval từ việc người có quyền cao hơn đã tham gia chat.

### 2.4. Quyền thực thi và thời hạn

Executor chỉ nhận quyền cần cho nhiệm vụ, đúng resource và environment. Ưu tiên JIT access, role ngắn hạn hoặc pipeline identity thay cho quyền admin thường trực. Grant cần gắn change/incident ID, scope, lý do và expiry.

Nếu cần break-glass, tuân thủ trigger, approval exception, audit và post-use review. Quyền khẩn cấp không làm mất yêu cầu ghi nhận hành động hoặc kiểm tra quyền tồn dư sau khi hoàn tất.

## 3. Chuẩn bị change record và kế hoạch thực hiện

### 3.1. Nội dung của một yêu cầu thay đổi

Change record cho thao tác rủi ro cao nên có:

1. Mục tiêu và lý do nghiệp vụ/kỹ thuật.
2. Service, environment, region, tenant và resource/data scope.
3. Tác động dự kiến và blast radius tối đa.
4. Owner, reviewer, approver, executor và verifier.
5. Phiên bản script/config/migration đã review.
6. Preconditions và kiểm tra trước khi chạy.
7. Dry-run output và số lượng đối tượng dự kiến.
8. Backup/snapshot/recovery point và cách xác minh.
9. Thời gian, thứ tự, checkpoint và stop condition.
10. Kế hoạch rollback hoặc compensation.
11. Monitoring, thông báo và escalation.
12. Post-change verification, reconciliation và tiêu chí đóng.

### 3.2. Mô tả thay đổi theo hành vi

Mô tả nên nêu trạng thái trước và sau. Ví dụ: “Đặt trạng thái `CANCELLED` cho các reservation đã hết hạn trước thời điểm T, chưa có payment capture và không thuộc nhóm đang dispute.” Mô tả như vậy rõ hơn “dọn các reservation cũ”.

Đối với IAM hoặc config, nêu permission/parameter trước và sau, tài nguyên nào thay đổi và tác động mong đợi. Với database migration, nêu schema/data transformation và cách consumer cũ/mới tương tác trong giai đoạn chuyển tiếp.

### 3.3. Cửa sổ thực hiện và phối hợp

Chọn thời gian phù hợp với tải, dependency, lịch batch và mức hỗ trợ sẵn sàng. Xác nhận người trực, approver, service owner và stakeholder cần biết. Tránh chạy thay đổi lớn đồng thời với release, backup, settlement hoặc hoạt động có thể làm tăng tải nếu không có kế hoạch phối hợp.

Maintenance window không tự động làm thao tác an toàn. Nếu thay đổi có thể gây mất dữ liệu hoặc mở quyền rộng, vẫn cần các kiểm soát tương ứng.

### 3.4. Freeze và thay đổi cạnh tranh

Trước khi thực hiện, kiểm tra có deployment, migration, batch hoặc thao tác quản trị khác đang tác động cùng tài nguyên không. Khi cần, đặt change freeze hoặc lock theo quy trình để tránh hai thay đổi xung đột.

Nếu phát hiện trạng thái production khác với giả định trong change record, dừng và đánh giá lại. Không tiếp tục chỉ vì cửa sổ thay đổi đã bắt đầu.

## 4. Preflight và dry-run

### 4.1. Xác minh đúng môi trường và danh tính

Trước khi chạy, xác nhận account/project/cluster/database, region, namespace, tenant và endpoint. Hiển thị context hiện tại bằng công cụ read-only; kiểm tra danh tính executor và role được cấp. Đặc biệt chú ý terminal có thể đang trỏ tới production thay vì staging hoặc nhầm region.

Không dựa vào tên tab hoặc prompt shell để xác định môi trường. Dùng context/identity rõ ràng và kiểm tra chéo trước thao tác có tác động.

### 4.2. Kiểm tra preconditions

Preflight cần xác nhận:

- Dịch vụ và dependency đang ở trạng thái phù hợp.
- Không có incident/change xung đột.
- Backup/snapshot hoặc recovery point đáp ứng yêu cầu.
- Replication, queue và data pipeline ở trạng thái đã hiểu.
- Script/config/migration đúng version và checksum nếu áp dụng.
- Quyền thực thi còn hiệu lực và có scope chính xác.
- Có đủ capacity, quota, disk và thời gian cho thao tác.
- Monitoring/alert đang hoạt động và người giám sát sẵn sàng.

Nếu một precondition quan trọng không đạt, không chạy. Ghi lý do và chuyển owner quyết định.

### 4.3. Dry-run và preview

Dry-run phải mô phỏng hoặc hiển thị phạm vi tác động mà không tạo side effect. Với data change, cần biết số lượng bản ghi, business key và nhóm trạng thái sẽ bị thay đổi. Với policy/config, xem diff trước/sau và effective permission. Với infrastructure, xem plan hoặc preview từ công cụ quản lý cấu hình.

Dry-run chỉ có giá trị khi cùng logic, filter và input với lần thực thi thật. Nếu script có nhánh khác giữa dry-run và apply, reviewer phải hiểu khác biệt đó.

### 4.4. Kiểm tra số lượng và giới hạn

Đặt expected count hoặc maximum affected count. Nếu kết quả dry-run vượt ngưỡng, dừng để review lại. Có thể chia thao tác thành batch nhỏ với giới hạn số bản ghi, thời gian hoặc tài nguyên mỗi batch.

Không dùng `LIMIT` tùy tiện để giảm phạm vi nếu không có thứ tự ổn định và business rule. Với batch processing, cần checkpoint để biết phần nào đã hoàn thành và phần nào chưa.

### 4.5. Peer review script và query

Reviewer kiểm tra:

- Điều kiện `WHERE`/selector có đủ chặt và không bỏ sót tenant/region.
- Join có thể nhân bản số dòng hoặc cập nhật nhầm bản ghi không.
- Null, timezone, enum, rounding và boundary condition được xử lý.
- Script có thể chạy lặp an toàn hay không.
- Có log trước/sau và audit reference không.
- Có timeout, batch size, lock và concurrency control phù hợp không.
- Có cách dừng và tiếp tục từ checkpoint không.

Không approve chỉ dựa vào tên file hoặc lời giải thích; review nội dung thực thi đã được version hóa.

## 5. Kiểm soát sửa dữ liệu production

### 5.1. Xác định nguồn dữ liệu chuẩn

Trước khi sửa, xác định system of record cho entity hoặc trạng thái nghiệp vụ. Một bản ghi có thể được sao chép sang cache, search index, data warehouse hoặc provider. Sửa một bản sao không giải quyết được nguồn sai; sửa nguồn chuẩn có thể cần phát event để cập nhật các bản sao.

Ghi rõ:

- Bảng/collection hoặc API nguồn chuẩn.
- Business key và tenant/partition scope.
- Trường được phép sửa và giá trị mong muốn.
- Hệ thống downstream cần đồng bộ.
- Audit và retention requirement.
- Cách xử lý bản ghi đang có trạng thái cạnh tranh.

### 5.2. Dry-run bằng truy vấn chỉ đọc

Trước một data update, chạy truy vấn chỉ đọc để kiểm tra tập mục tiêu. Ví dụ minh họa:

```sql
-- Xác định số lượng và phạm vi bản ghi dự kiến bị tác động.
SELECT status, COUNT(*) AS affected_count
FROM <approved_read_view>
WHERE tenant_id = :tenant_id
  AND created_at < :cutoff_time
  AND status = 'EXPIRED'
  AND payment_state = 'NOT_CAPTURED'
GROUP BY status;

-- Lấy một mẫu business key để reviewer kiểm tra.
SELECT business_id, status, payment_state, updated_at
FROM <approved_read_view>
WHERE tenant_id = :tenant_id
  AND created_at < :cutoff_time
  AND status = 'EXPIRED'
  AND payment_state = 'NOT_CAPTURED'
ORDER BY business_id
FETCH FIRST 20 ROWS ONLY;
```

Tên view, cú pháp và điều kiện chỉ mang tính minh họa. Thực tế cần dùng schema đã được xác nhận, time range giới hạn và quyền read-only. Reviewer phải xác nhận tập mục tiêu đúng với business rule trước khi phê duyệt thay đổi.

### 5.3. Transaction và giới hạn phạm vi

Nếu database hỗ trợ transaction phù hợp, dùng transaction để đảm bảo các cập nhật liên quan cùng commit hoặc rollback. Với tập dữ liệu lớn, một transaction khổng lồ có thể giữ lock, tạo replication lag hoặc làm tăng áp lực log; khi đó cần batch theo key/range, checkpoint và reconciliation.

Không giả định mọi side effect đều nằm trong transaction database. Trigger, event publish, webhook, payment call hoặc cache invalidation có thể xảy ra ngoài transaction. Cần hiểu thứ tự và cơ chế phục hồi của từng side effect.

### 5.4. Optimistic concurrency và trạng thái thay đổi đồng thời

Trong lúc chuẩn bị sửa, một bản ghi có thể được user hoặc worker khác cập nhật. Dùng version, `updated_at`, state precondition hoặc compare-and-set để tránh ghi đè thay đổi mới hơn. Nếu trạng thái không còn khớp với dry-run, dừng hoặc đưa bản ghi vào danh sách ngoại lệ.

Không dùng snapshot danh sách ID cũ để cập nhật hàng loạt mà không kiểm tra trạng thái hiện tại. Dữ liệu production có thể thay đổi giữa thời điểm preview và thời điểm execute.

### 5.5. Idempotency và khả năng chạy lại

Một data correction có thể bị gián đoạn giữa chừng. Thiết kế thao tác để biết batch nào đã hoàn tất và có thể chạy lại mà không nhân đôi side effect. Dùng change ID, operation ID, checkpoint hoặc audit table phù hợp.

Idempotency cần dựa trên business key và trạng thái đích, không chỉ dựa trên việc script có cùng tên. Nếu chạy lại có thể phát event hoặc gọi provider lần nữa, cần kiểm tra idempotency của từng downstream operation.

### 5.6. Batch, rate và lock

Với thao tác lớn, chọn batch size dựa trên tải database, lock duration, replication và thời gian cho phép. Theo dõi transaction log, deadlock, replication lag, connection pool và latency của ứng dụng. Có giới hạn tốc độ và checkpoint; dừng khi vượt ngưỡng đã định nghĩa.

Tránh chạy nhiều job sửa cùng bảng/partition đồng thời nếu không có cơ chế phân vùng hoặc lock rõ ràng. Điều phối qua một owner để tránh hai batch cùng xử lý một tập dữ liệu.

### 5.7. Audit before/after và reconciliation

Lưu change ID, người thực hiện, thời điểm, điều kiện lọc, số lượng dự kiến/thực tế, business key reference, giá trị trước/sau theo policy và kết quả. Với dữ liệu nhạy cảm, lưu hash/reference hoặc audit record được bảo vệ thay vì sao chép payload đầy đủ.

Sau thay đổi, đối chiếu số lượng, invariant và downstream state. Ví dụ, tổng số reservation đã cập nhật phải khớp số event cần phát; payment state phải đối chiếu với provider; các bản sao/search index cần được đồng bộ.

## 6. Kiểm soát thay đổi cấu hình, IAM và hạ tầng

### 6.1. Configuration change

Với cấu hình production, review diff, giá trị mặc định, precedence giữa environment và feature flag. Kiểm tra tác động tới timeout, retry, capacity, security và dependency. Dùng version control hoặc configuration management có lịch sử; tránh sửa trực tiếp không có record nếu policy yêu cầu thay đổi qua pipeline.

Triển khai theo canary hoặc nhóm nhỏ khi có thể. Theo dõi SLI/SLO, saturation và error rate trước khi mở rộng. Có cách quay về config version trước và xác nhận rollback không tạo incompatibility.

### 6.2. IAM và access policy

Thay đổi quyền cần xem effective permission, inheritance, wildcard, service identity, impersonation và khả năng sửa audit. Kiểm tra người dùng/workload nào được thêm hoặc mất quyền. Với quyền rộng, cần security/IAM owner review và approval độc lập.

Không xóa quyền đang được workload thiết yếu dùng mà chưa xác định dependency. Với credential rotation hoặc revoke, có overlap/migration plan nếu nền tảng hỗ trợ.

### 6.3. Network, DNS và traffic steering

Thay đổi firewall, route, DNS, certificate hoặc load balancer có thể ảnh hưởng nhiều service. Xác định source/destination, protocol, region, TTL, cache behavior và propagation delay. Dùng staged rollout, health check và rollback plan. Không kết luận DNS đã đổi ở mọi nơi chỉ từ một resolver.

### 6.4. Infrastructure-as-code và preview

Với IaC, review plan/diff trước apply. Kiểm tra resource replacement, deletion, permission widening, public exposure, state drift và dependency order. Nếu plan khác dự kiến, dừng và xác minh state. Không áp dụng plan cũ sau khi production đã thay đổi mà chưa refresh/review.

### 6.5. Schema và migration

Migration cần compatibility plan cho producer/consumer cũ và mới. Ưu tiên expand-and-contract khi cần rolling deployment: thêm cấu trúc tương thích, deploy reader mới, chuyển writer, kiểm chứng rồi mới loại bỏ cấu trúc cũ. Destructive migration cần backup/recovery evidence, maintenance coordination và approval phù hợp.

## 7. Thực thi có kiểm soát và checkpoint

### 7.1. Xác nhận go/no-go

Ngay trước khi chạy, executor và verifier xác nhận:

- Đúng change ID, đúng môi trường và đúng phiên bản artifact.
- Approval còn hiệu lực và các owner cần thiết đang sẵn sàng.
- Preconditions, backup và dry-run đã đạt.
- Không có incident hoặc thay đổi cạnh tranh làm thay đổi giả định.
- Monitoring, stop condition và rollback path sẵn sàng.
- Phạm vi và thời điểm thực hiện vẫn đúng với change record.

Nếu có bất kỳ khác biệt trọng yếu nào so với nội dung được duyệt, cần đánh giá lại thay vì tự ý tiếp tục.

### 7.2. Canary và staged execution

Chia thao tác theo phạm vi có thể quan sát và phục hồi. Ví dụ, thay đổi một nhóm nhỏ resource, một partition hoặc một batch dữ liệu trước; xác minh kết quả rồi mới mở rộng. Chọn canary đại diện nhưng có blast radius giới hạn.

Canary không có ý nghĩa nếu nhóm đầu không đại diện cho các loại dữ liệu/tenant/region khác. Xác định tiêu chí chọn mẫu và cách mở rộng trước khi bắt đầu.

### 7.3. Checkpoint và stop condition

Đặt checkpoint sau mỗi giai đoạn: số lượng đã xử lý, lỗi, latency, lock, replication lag, SLI và invariant. Dừng khi:

- Số lượng thực tế khác xa preview hoặc vượt maximum affected count.
- Error rate/latency hoặc error budget vượt ngưỡng.
- Replication lag, queue age hoặc database load vượt giới hạn.
- Có bản ghi ngoài điều kiện hoặc trạng thái cạnh tranh.
- Audit/logging không hoạt động.
- Phát hiện sai environment, artifact hoặc permission scope.
- Người phê duyệt/owner rút lại approval hoặc xuất hiện incident mới.

Stop condition phải được định lượng khi có thể. Ví dụ: “dừng nếu replication lag vượt ngưỡng X trong Y phút” tốt hơn “dừng nếu database có vẻ chậm”.

### 7.4. Giám sát trong khi thực hiện

Một người theo dõi thay đổi và một người theo dõi sức khỏe dịch vụ khi mức rủi ro yêu cầu. Theo dõi SLI/SLO, error rate, latency, saturation, queue, database locks, replication, provider errors và business metrics. Có kênh liên lạc mở với approver và incident commander.

Không chỉ nhìn log của script. Thao tác có thể hoàn thành nhưng gây lỗi downstream sau vài phút hoặc làm backlog tăng chậm.

### 7.5. Ghi nhận tiến độ

Mỗi checkpoint cần ghi thời điểm, số lượng xử lý, trạng thái, evidence link, quyết định tiếp tục/dừng và người xác nhận. Nếu bị gián đoạn, người khác phải biết batch nào đã commit, batch nào chưa và cách resume an toàn.

## 8. Rollback, restore và compensation

### 8.1. Phân biệt rollback và compensation

- **Rollback:** đưa cấu hình hoặc trạng thái kỹ thuật về phiên bản/trạng thái trước nếu nền tảng hỗ trợ.
- **Restore:** khôi phục dữ liệu từ backup/snapshot hoặc point-in-time recovery.
- **Compensation:** thực hiện hành động nghiệp vụ bù để xử lý side effect đã xảy ra và không thể đảo ngược trực tiếp.
- **Forward fix:** triển khai thay đổi mới để sửa trạng thái hiện tại khi rollback không an toàn hoặc không khả thi.

Không phải thao tác nào cũng có rollback. Một email đã gửi, payment đã capture hoặc webhook đã phát ra không thể bị “undo” bằng cách khôi phục database. Cần quy trình bù và reconciliation.

### 8.2. Xác định rollback trigger trước khi thực hiện

Kế hoạch cần nêu rõ điều kiện kích hoạt rollback, người quyết định, thời gian ước tính, tác động và cách xác minh sau rollback. Nếu rollback có thể gây mất dữ liệu mới hoặc không tương thích schema, phải nêu rõ giới hạn và phương án thay thế.

### 8.3. Backup không thay thế kế hoạch phục hồi

Có backup chưa đủ chứng minh có thể phục hồi. Cần biết backup gần nhất, retention, encryption, quyền truy cập, thời gian restore, RPO và kết quả restore test. Với dữ liệu thay đổi liên tục, xác định phần transaction/event sau backup cần replay hoặc reconciliation.

### 8.4. Compensation cho dữ liệu và side effect

Với giao dịch nghiệp vụ, compensation cần được business owner phê duyệt và có audit. Ví dụ, nếu reservation bị hủy nhầm, có thể cần tạo reservation mới; nếu payment đã capture, cần refund theo quy trình; nếu notification đã gửi, cần thông báo đính chính thay vì xóa lịch sử.

Không chạy compensation hàng loạt nếu chưa xác định trạng thái thực tế ở provider và hệ thống downstream.

### 8.5. Kiểm tra khả năng phục hồi trước khi go

Với thao tác rủi ro cao, reviewer phải xác nhận recovery path khả thi trong điều kiện hiện tại: backup còn truy cập được, quyền restore sẵn sàng, owner có mặt và thời gian phục hồi phù hợp. Nếu không có cách đảo ngược, tăng mức phê duyệt và yêu cầu staged rollout/dual control hoặc kế hoạch forward fix.

## 9. Xác minh sau thay đổi

### 9.1. So sánh trạng thái trước và sau

Kiểm tra resource/config/data state theo cùng định nghĩa và phạm vi. Với data change, so sánh expected count với actual count; xác nhận các bản ghi nằm trong điều kiện và không có bản ghi ngoài phạm vi. Với IAM, so sánh effective permissions. Với infrastructure, so sánh desired state và actual state.

### 9.2. Kiểm tra SLI/SLO và hành trình nghiệp vụ

Đánh giá availability, errors, latency, saturation và business journey completion. Một thay đổi có thể không tạo lỗi kỹ thuật nhưng làm sai trạng thái nghiệp vụ. Chạy synthetic/business validation phù hợp, kiểm tra downstream event và đối soát.

### 9.3. Reconciliation và ngoại lệ

Liệt kê bản ghi không cập nhật, cập nhật một phần, conflict hoặc unknown outcome. Mỗi ngoại lệ cần owner, reason, priority, deadline và cách đóng. Không bỏ qua mismatch để làm cho số liệu tổng hợp trông đúng.

### 9.4. Xác nhận audit và quyền

Kiểm tra log cho thấy ai thực hiện, khi nào, bằng quyền nào, change ID nào và số lượng/tài nguyên nào bị ảnh hưởng. Thu hồi JIT grant, session, token hoặc temporary permission sau khi nhiệm vụ kết thúc. Nếu audit pipeline bị gián đoạn, ghi nhận khoảng trống và thực hiện quy trình bảo toàn evidence.

### 9.5. Thời gian quan sát sau thay đổi

Chọn cửa sổ monitoring theo loại thay đổi và hành vi hệ thống. Một migration có thể cần theo dõi qua chu kỳ batch; một thay đổi DNS cần tính propagation/cache; một data correction cần chờ consumer và reconciliation hoàn tất. Chỉ đóng change khi tiêu chí xác minh đã đạt hoặc ngoại lệ được owner chấp nhận.

## 10. Emergency operation trong incident

### 10.1. Trigger và phạm vi ngoại lệ

Emergency operation chỉ dùng khi chờ quy trình thường lệ có thể làm tăng thiệt hại hoặc kéo dài incident nghiêm trọng, và trigger đã được policy định nghĩa. Ghi incident ID, mục tiêu, resource scope, hành động, người kích hoạt và thời hạn quyền.

### 10.2. Giữ các kiểm soát thiết yếu

Ngay cả trong emergency, vẫn cần:

- Xác nhận danh tính và dùng quyền tối thiểu khả thi.
- Ghi nhận quyết định và lý do bỏ qua bước approval thông thường nếu policy cho phép.
- Dùng hai người kiểm tra khi điều kiện cho phép.
- Giới hạn phạm vi, thời gian và số lượng đối tượng.
- Theo dõi hành động và có stop condition.
- Thông báo owner/security/incident commander theo kênh dự phòng.
- Thu hồi quyền và thực hiện post-use review sau khi ổn định.

Nếu phải bỏ một kiểm soát vì hệ thống phê duyệt không khả dụng, ghi rõ kiểm soát bù và reviewer hậu kiểm. Không coi sự khẩn cấp là lý do bỏ toàn bộ audit.

### 10.3. Post-use review

Sau emergency change, đối chiếu hành động thực tế với mục tiêu, phạm vi và evidence; xác nhận quyền đã thu hồi; kiểm tra dữ liệu/SLI; đánh giá tác động ngoài dự kiến; và giao action item. Nếu thao tác không đạt hoặc có quyền tồn dư, xử lý như một finding cần owner và deadline.

## 11. Mẫu quy trình kiểm soát thao tác

Một quy trình tổng quát có thể được mô tả như sau:

```mermaid
flowchart TD
    A[Đề xuất thao tác] --> B[Phân loại tác động và blast radius]
    B --> C[Chỉ định owner, reviewer, approver, executor]
    C --> D[Chuẩn bị change record và recovery plan]
    D --> E[Preflight và dry-run]
    E --> F{Phạm vi và precondition đạt?}
    F -- Không --> G[Dừng, sửa kế hoạch hoặc từ chối]
    F -- Có --> H[Approval và xác nhận go/no-go]
    H --> I[Thực hiện canary/batch có checkpoint]
    I --> J{Stop condition hoặc sai lệch?}
    J -- Có --> K[Pause, rollback/restore/compensate và escalate]
    J -- Không --> L[Verify SLI, dữ liệu và downstream]
    L --> M{Kết quả đạt?}
    M -- Không --> K
    M -- Có --> N[Thu hồi quyền, audit và đóng change]
    N --> O[Post-change review và action items]
```

### 11.1. Mẫu change record

```yaml
high_impact_operation:
  change_id: <change-id>
  service: <service-name>
  operation_type: <admin-config-data-iam-infrastructure>
  environment: <environment>
  owner: <service-or-data-owner>
  requester: <person-or-team>
  reviewer: <independent-reviewer>
  approver: <authorized-approver>
  executor: <authorized-executor>
  verifier: <independent-verifier>
  objective: <expected-business-or-technical-outcome>
  scope:
    resources: <resource-scope>
    tenant_region_partition: <scope>
    expected_affected_count: <count-or-range>
    maximum_affected_count: <limit>
  preconditions:
    - <backup-and-health-check>
    - <no-conflicting-change>
  dry_run_evidence: <evidence-reference>
  recovery:
    method: <rollback-restore-compensation-forward-fix>
    trigger: <measurable-stop-condition>
    owner: <recovery-owner>
  execution:
    window: <approved-window>
    checkpoints: <checkpoint-reference>
    monitoring: <dashboard-reference>
  verification:
    sli: <service-and-business-sli>
    reconciliation: <procedure-reference>
  audit: <change-record-and-log-reference>
```

Mẫu này là cấu trúc tham khảo. Không điền secret, dữ liệu cá nhân hoặc payload production vào change record nếu không cần thiết; dùng evidence reference có quyền truy cập phù hợp.

## 12. Ví dụ: sửa trạng thái reservation hết hạn

Giả sử Order service có một nhóm reservation đã hết hạn nhưng vẫn ở trạng thái `HELD`. Một job lỗi trước đó khiến bước giải phóng tồn kho không chạy. Đội vận hành cần sửa trạng thái để tồn kho có thể được bán lại, nhưng một số reservation có thể đã liên quan tới payment hoặc dispute.

### 12.1. Xác định rule nghiệp vụ

Data owner và service owner xác nhận chỉ reservation có `expires_at` trước thời điểm cutoff, chưa được chuyển thành order, chưa có payment capture và không nằm trong dispute mới đủ điều kiện xử lý. Trạng thái payment phải được xác minh từ nguồn chuẩn/provider reference nếu kết quả chưa rõ.

### 12.2. Preview phạm vi

Reviewer kiểm tra query chỉ đọc theo tenant và cutoff. Kết quả dry-run trả về số lượng theo trạng thái, một mẫu business key và danh sách ngoại lệ. Nếu số lượng vượt ngưỡng change record hoặc có trạng thái không dự kiến, dừng để điều tra.

### 12.3. Phê duyệt và thực thi theo batch

Change record chỉ định data owner, reviewer độc lập, approver và executor. Quyền cập nhật được cấp JIT trong scope cần thiết. Thao tác xử lý theo batch nhỏ, kiểm tra version/state precondition trước khi cập nhật và ghi checkpoint theo change ID.

### 12.4. Kiểm tra side effect

Mỗi reservation được cập nhật cần phát event giải phóng inventory theo cơ chế bền vững. Event có idempotency key để consumer không giải phóng tồn kho hai lần khi retry. Nếu database commit thành công nhưng publish chưa rõ, outbox/reconciliation xác định event còn pending.

### 12.5. Verify và reconciliation

So sánh expected/actual count, kiểm tra reservation state, inventory availability, order/payment state và event processing. Những bản ghi có payment unknown hoặc dispute được giữ lại để manual review, không ép chuyển trạng thái.

### 12.6. Đóng change

Verifier độc lập xác nhận invariant, SLI và downstream state. Executor thu hồi JIT permission. Change record lưu evidence, số lượng, ngoại lệ và action item để sửa job gốc. Ví dụ cho thấy data correction phải giữ nguyên business rule, không chỉ cập nhật một cột để dashboard hết cảnh báo.

## 13. Quan sát và cảnh báo cho thao tác rủi ro cao

### 13.1. Audit và change telemetry

Theo dõi:

- Change request, approval và executor identity.
- Resource/data scope và số lượng đối tượng bị tác động.
- Thời điểm bắt đầu, checkpoint, pause, resume và kết thúc.
- Permission grant/revoke và session/token lifecycle.
- Kết quả dry-run so với actual.
- Error count, retry, rollback/compensation và reconciliation mismatch.

### 13.2. Service health

Trong và sau thao tác, theo dõi availability, error rate, latency, saturation, database locks, replication lag, queue age, consumer errors và business journey completion. Chọn alert theo loại thao tác, không chỉ theo CPU hoặc process health.

### 13.3. Alert bất thường

Alert có thể kích hoạt khi:

- Change chạy ngoài cửa sổ hoặc không có record/approval phù hợp.
- Số lượng bản ghi/resource vượt maximum affected count.
- IAM permission rộng hơn scope đã duyệt.
- Có thao tác xóa/sửa dữ liệu nhạy cảm ngoài pattern dự kiến.
- Error rate, latency, lock wait hoặc replication lag vượt stop threshold.
- Audit event không được ghi hoặc log pipeline bị gián đoạn.
- JIT permission hết hạn nhưng session/credential vẫn còn hiệu lực.
- Reconciliation mismatch hoặc downstream backlog tăng sau thay đổi.

Mỗi alert cần owner, severity, runbook và cách liên hệ approver/incident commander. Không tạo alert mà không có người nhận.

## 14. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần chuẩn bị | Cách xác minh |
|---|---|---|
| Operation inventory | Danh sách thao tác quản trị/data change có tác động lớn | Service owner xác nhận phạm vi và criticality |
| Risk classification | Ma trận impact, likelihood và blast radius | Tabletop một thao tác high-risk và kiểm tra mức approval |
| Ownership/SoD | Requester, owner, reviewer, approver, executor, verifier | Kiểm tra một change record mẫu và separation of duties |
| Access control | Role, JIT grant, expiry, audit và emergency path | Thử workflow và xác minh effective permission/revoke |
| Change record | Mục tiêu, scope, precondition, window, stop và recovery | Người khác review và tái hiện kế hoạch từ record |
| Dry-run | Query/plan preview, expected count và sample | So sánh với business rule và maximum affected count |
| Data safety | Source of truth, backup, transaction, idempotency và reconciliation | Diễn tập data correction trong môi trường đại diện |
| Execution control | Canary, batch, checkpoint và stop condition | Chạy thử với giới hạn và kiểm tra pause/resume |
| Recovery | Rollback/restore/compensation và recovery owner | Restore/compensation exercise phù hợp loại thay đổi |
| Verification | SLI/SLO, business invariant và downstream state | So sánh trạng thái trước/sau và journey test |
| Audit/observability | Audit trail, alert và change telemetry | Tái dựng ai làm gì, khi nào và tác động nào |
| Emergency operation | Trigger, exception approval và post-use review | Tabletop emergency change và kiểm tra hậu kiểm |

### 14.1. Tiêu chí sẵn sàng

Quy trình kiểm soát thao tác có tác động lớn có thể được xem là sẵn sàng khi:

- Các thao tác rủi ro cao được nhận diện và phân loại theo impact/blast radius.
- Có owner, reviewer, approver, executor và verifier phù hợp.
- Quyền thực thi theo least privilege, JIT/expiry và audit.
- Change record nêu mục tiêu, phạm vi, preconditions, window và stop condition.
- Script/query/config/plan được review; dry-run cho thấy phạm vi dự kiến.
- Backup/recovery path hoặc compensation được hiểu và kiểm chứng.
- Data correction xác định source of truth, idempotency, concurrency và reconciliation.
- Thực thi có canary/batch/checkpoint và khả năng pause an toàn.
- Có monitoring SLI/SLO và business invariant trong khi/sau thay đổi.
- Có post-change verification, audit, quyền thu hồi và action tracking.
- Emergency exception có trigger, evidence và post-use review.
- Người trực có thể dùng runbook mà không phụ thuộc vào tác giả thao tác.

Nếu không thể biết chính xác tập dữ liệu/tài nguyên bị tác động hoặc không có recovery path được chấp nhận, chưa đủ cơ sở để phê duyệt thao tác rủi ro cao.

## 15. Checklist trước khi thực hiện

### Phạm vi và trách nhiệm

- [ ] Mục tiêu và trạng thái trước/sau được mô tả rõ.
- [ ] Environment, region, tenant, resource và data scope đã xác minh.
- [ ] Blast radius và maximum affected count được xác định.
- [ ] Owner, reviewer, approver, executor và verifier được chỉ định.
- [ ] Approval phù hợp mức rủi ro và không tự phê duyệt trái policy.

### Preflight và an toàn dữ liệu

- [ ] Đúng account/context/identity và artifact version.
- [ ] Preconditions, health, dependency và conflicting changes đã kiểm tra.
- [ ] Dry-run/preview đã được review.
- [ ] Expected count và sample khớp business rule.
- [ ] Source of truth, backup/recovery point và retention được xác nhận.
- [ ] Transaction, idempotency, concurrency và batch strategy được hiểu.

### Thực thi và phục hồi

- [ ] Có change window, communication và người giám sát.
- [ ] Có canary/batch, checkpoint và stop condition định lượng.
- [ ] Có rollback/restore/compensation hoặc forward-fix plan.
- [ ] Có dashboard/alert và escalation path.
- [ ] Có kế hoạch xử lý partial completion và resume an toàn.

### Sau thay đổi

- [ ] Actual count và trạng thái trước/sau đã đối chiếu.
- [ ] SLI/SLO và business journey được xác minh.
- [ ] Downstream events, queue và dữ liệu liên quan được reconcile.
- [ ] Audit evidence được lưu đúng nơi và không lộ secret.
- [ ] JIT permission/session/token đã được thu hồi.
- [ ] Ngoại lệ và action items có owner/deadline.
- [ ] Change chỉ đóng sau khi verifier xác nhận tiêu chí.

## 16. Những sai lầm thường gặp

**Chạy lệnh trực tiếp vì thao tác có vẻ đơn giản.** Một câu lệnh ngắn có thể tác động hàng triệu bản ghi. Đánh giá blast radius và dry-run trước.

**Không kiểm tra environment/context.** Terminal hoặc console có thể đang trỏ tới production khác dự kiến. Xác minh account, region, namespace và identity ngay trước thao tác.

**Dùng query preview khác query thực thi.** Hai logic khác nhau làm dry-run mất giá trị. Dùng cùng điều kiện và artifact đã review.

**Không đặt maximum affected count.** Một filter sai có thể mở rộng phạm vi ngoài dự kiến. Đặt ngưỡng và dừng khi vượt.

**Một người tự viết, approve, chạy và xác nhận.** Không có kiểm tra độc lập. Áp dụng separation of duties theo rủi ro.

**Giả định transaction bao phủ mọi side effect.** Event, webhook và provider call có thể nằm ngoài transaction. Dùng outbox, idempotency và reconciliation.

**Cho rằng backup đồng nghĩa rollback được.** Backup có thể cũ, không restore được hoặc không bao gồm side effect bên ngoài. Kiểm tra restore và compensation.

**Chạy toàn bộ batch cùng lúc.** Có thể tạo lock, replication lag và outage. Dùng batch, rate limit, checkpoint và stop threshold.

**Không kiểm tra trạng thái cạnh tranh.** Dữ liệu có thể thay đổi sau dry-run. Dùng version/state precondition và xử lý conflict.

**Đóng change khi script exit code 0.** Script thành công không chứng minh business invariant hoặc downstream state đúng. Xác minh SLI và reconciliation.

**Không thu hồi quyền tạm.** JIT grant/session có thể tồn tại sau change. Kiểm tra effective access và token/session lifecycle.

**Emergency change không có hậu kiểm.** Ngoại lệ có thể trở thành đường vòng thường trực. Ghi evidence, review và chuyển nhu cầu lặp lại thành quy trình chuẩn.

## 17. Duy trì kiểm soát trong vòng đời dịch vụ

Danh mục thao tác rủi ro cao thay đổi theo kiến trúc, schema, quyền, nhà cung cấp và quy trình nghiệp vụ. Service owner, data owner và platform/security owner cần rà soát runbook khi có migration, thêm tenant/region, thay đổi IAM, đổi công cụ quản trị hoặc phát sinh incident. Mỗi thao tác mới cần được phân loại, gắn owner và có bằng chứng trước khi đưa vào quy trình trực.

Định kỳ diễn tập một data correction, một thay đổi IAM/config và một thao tác phục hồi. Diễn tập cần kiểm tra cả dry-run, approval, execution boundary, stop condition, rollback/compensation, audit và verifier độc lập. Đo thời gian thực hiện, sai lệch giữa expected/actual, số lần phải dừng và chất lượng handoff. Sau diễn tập hoặc incident, cập nhật checklist và theo dõi action item tới khi xác minh được hiệu quả.

Service owner chịu trách nhiệm tác động dịch vụ; data owner xác nhận semantics và source of truth; technical reviewer kiểm tra phương án; approver chịu trách nhiệm chấp thuận theo policy; executor thực hiện đúng artifact; verifier xác nhận kết quả; operations/incident lead điều phối khi có rủi ro hoặc sự cố; security/IAM owner kiểm soát quyền và audit. Hồ sơ dịch vụ cần chỉ rõ người thay thế và escalation path cho từng vai trò.

Một thao tác quản trị hoặc sửa dữ liệu có tác động lớn chỉ nên được xem là hoàn tất khi phạm vi thực tế khớp với phạm vi được duyệt, trạng thái dịch vụ và dữ liệu đã được xác minh, side effect downstream đã được đối soát, quyền tạm đã thu hồi và bằng chứng được lưu. Khi các bước này được chuẩn hóa và diễn tập trước production, tổ chức có thể thực hiện công việc vận hành cần thiết mà vẫn giữ được khả năng kiểm soát, truy vết và phục hồi.
