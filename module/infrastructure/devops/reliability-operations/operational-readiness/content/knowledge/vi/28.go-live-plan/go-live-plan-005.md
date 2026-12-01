# Xác định điều kiện tạm dừng, hủy hoặc quay lui kế hoạch

Kế hoạch go-live cần mô tả cả cách đưa dịch vụ vào production lẫn cách dừng lại khi điều kiện thực tế không còn an toàn. Một đợt triển khai có thể gặp lỗi sau khi traffic đã chuyển, dữ liệu đã được ghi theo schema mới hoặc một dependency bắt đầu quá tải. Nếu nhóm chỉ chuẩn bị lịch triển khai và bước kiểm tra thành công, họ có thể không biết khi nào phải dừng rollout, khi nào hủy phần còn lại của kế hoạch và khi nào cần rollback hoặc forward-fix.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, go-live là một hoạt động vận hành có kiểm soát, liên quan đến readiness, ownership, SLI/SLO, capacity, alerting, runbook, incident response và continuity. Bài học này hướng dẫn cách xác định trigger và threshold trước khi triển khai, phân biệt pause/cancel/rollback/forward-fix, đánh giá khả năng đảo ngược của thay đổi, phân quyền quyết định, điều phối các bước dừng và phục hồi, truyền thông cho stakeholder, rồi lưu bằng chứng để chứng minh kế hoạch có thể được kiểm soát. Mục tiêu là giúp nhóm nhận ra điều kiện không còn an toàn đủ sớm và thực hiện hành động phù hợp với trạng thái thực tế của service và dữ liệu.

## 1. Vì sao go-live plan phải có điều kiện dừng?

Go-live diễn ra trong một khoảng thời gian mà nhiều thành phần cùng thay đổi: application version, configuration, database schema, traffic routing, feature flag, background worker, credential, network rule và hành vi của dependency. Một bước có thể thành công riêng lẻ nhưng cả hệ thống vẫn không đạt mục tiêu khi các thành phần phối hợp.

Điều kiện dừng giúp nhóm:

- Ngăn rollout mở rộng khi tín hiệu cho thấy lỗi hoặc rủi ro đang tăng.
- Giới hạn blast radius bằng cách dừng ở wave hoặc scope hiện tại.
- Tránh tiếp tục ghi dữ liệu trong trạng thái không nhất quán.
- Bảo vệ người dùng khi critical journey, security control hoặc capacity không đạt.
- Chọn đúng hành động: chờ và điều tra, hủy kế hoạch chưa triển khai, rollback, hoặc sửa tiến về phía trước.
- Phân định quyền quyết định và trách nhiệm thực thi.
- Giữ một timeline có thể kiểm tra cho incident/change review và ORR.

Một kế hoạch tốt định nghĩa điều kiện dừng trước khi có áp lực từ lịch phát hành. Nếu nhóm đợi đến khi production lỗi mới thống nhất threshold và authority, họ có thể tranh luận quá lâu trong khi tác động tiếp tục lan rộng.

### 1.1. Bốn câu hỏi phải có câu trả lời

1. Tín hiệu nào cho thấy kế hoạch không còn đáp ứng điều kiện an toàn?
2. Ai có quyền yêu cầu pause, cancel hoặc rollback, và ai có thể thực thi ngay để bảo vệ service?
3. Hành động nào an toàn nhất với trạng thái hiện tại của traffic, transaction, schema và dữ liệu?
4. Cần kiểm tra gì trước khi tiếp tục, kết thúc hoặc xác nhận phục hồi?

### 1.2. Kế hoạch triển khai là một quyết định có giới hạn

Approval go-live chỉ áp dụng cho release, scope, thời gian, điều kiện và assumption đã được review. Nếu version, traffic scope, dependency, maintenance window, owner hoặc risk thay đổi đáng kể, decision có thể cần review lại. Không xem một approval cũ là giấy phép vô thời hạn cho mọi lần thử tiếp theo.

## 2. Phân biệt pause, cancel, rollback và forward-fix

Các thuật ngữ này mô tả hành động khác nhau và cần được dùng nhất quán trong change record, runbook và incident communication.

| Hành động | Khi nào dùng | Kết quả mong đợi | Điều kiện tiếp tục |
|---|---|---|---|
| **Pause / Hold** | Tín hiệu bất thường, thiếu evidence hoặc điều kiện chưa rõ trong khi có thể giữ trạng thái hiện tại an toàn. | Dừng bước rollout tiếp theo, giữ scope hiện tại và điều tra. | Tín hiệu ổn định, nguyên nhân được hiểu và authority chấp thuận resume. |
| **Cancel / Abort plan** | Kế hoạch chưa bắt đầu hoặc chưa đi đến bước không thể đảo ngược; precondition không còn đúng, window hết hạn hoặc approval bị thu hồi. | Không tiếp tục kế hoạch đã duyệt; chuyển sang lịch/plan mới hoặc kết thúc release attempt. | Cần kế hoạch mới hoặc approval mới theo policy. |
| **Rollback** | Thay đổi đã được áp dụng và có đường quay về trạng thái trước đó đã được kiểm chứng, an toàn với dữ liệu và side effect. | Khôi phục version/config/traffic hoặc state trước đó trong phạm vi xác định. | Verification cho thấy service và dữ liệu đạt recovery criteria. |
| **Forward-fix** | Rollback không an toàn, không khả thi hoặc sẽ làm mất dữ liệu; có bản sửa tiến về phía trước được kiểm soát. | Sửa lỗi trên trạng thái hiện tại và đưa service về trạng thái ổn định. | Fix được test, rollout và verify theo change/incident control. |
| **Stop traffic / Contain** | Cần ngăn request hoặc side effect mới để hạn chế tác động. | Giới hạn hoặc chặn traffic/operation có rủi ro. | Có điều kiện an toàn để mở lại hoặc chuyển sang recovery. |

Pause có thể là bước đầu trước rollback, nhưng không tự động đồng nghĩa với rollback. Cancel áp dụng cho kế hoạch hoặc release attempt chưa tiếp tục; rollback tác động lên thay đổi đã triển khai. Forward-fix là một phương án phục hồi khi quay lại trạng thái cũ không còn an toàn.

### 2.1. Pause không phải là trạng thái vô thời hạn

Khi pause, ghi rõ:

- Thời điểm và lý do dừng.
- Wave, tenant, region, feature hoặc component đang ở trạng thái nào.
- Traffic và background processing có tiếp tục không.
- Ai chịu trách nhiệm điều tra.
- Thời điểm review tiếp theo.
- Điều kiện resume, cancel hoặc rollback.
- Hạn tối đa của trạng thái hold nếu policy quy định.

Nếu chưa biết service có an toàn khi tiếp tục nhận traffic hay không, phải chọn biện pháp containment phù hợp thay vì chỉ dừng pipeline deployment.

### 2.2. Cancel không xóa bỏ trách nhiệm sau triển khai một phần

Một plan có thể bị cancel sau khi đã thực hiện một số bước chuẩn bị hoặc thay đổi. Khi đó phải ghi những gì đã thay đổi, cleanup nào cần làm, tài nguyên nào còn tồn tại và liệu service có cần rollback/forward-fix riêng hay không. Hủy lịch triển khai không tự động đảo ngược side effect đã xảy ra.

## 3. Xây dựng go-live state model

Kế hoạch nên mô tả trạng thái triển khai để các nhóm biết đang ở bước nào và điều kiện chuyển trạng thái. State model giúp tránh việc một nhóm nghĩ rollout đã dừng trong khi nhóm khác vẫn tiếp tục chuyển traffic hoặc chạy migration.

```mermaid
stateDiagram-v2
    [*] --> Planned
    Planned --> Ready: Preconditions and approvals pass
    Planned --> Cancelled: Window/approval/precondition invalid
    Ready --> Deploying: Authorized start
    Deploying --> Paused: Stop trigger or uncertainty
    Deploying --> Validating: Deployment steps complete
    Validating --> Paused: Validation inconclusive or threshold breached
    Validating --> Monitoring: Success criteria pass
    Paused --> Deploying: Resume approved
    Paused --> Cancelled: Plan withdrawn before irreversible change
    Paused --> RollingBack: Rollback selected and safe
    Paused --> ForwardFix: Rollback unsafe or unavailable
    Monitoring --> Completed: Observation window passes
    Monitoring --> Paused: Guardrail breached
    Monitoring --> RollingBack: Rollback decision
    Monitoring --> ForwardFix: Forward recovery decision
    RollingBack --> RecoveryValidation
    ForwardFix --> RecoveryValidation
    RecoveryValidation --> Completed: Recovery criteria pass
    RecoveryValidation --> Incident: Recovery not verified
    Cancelled --> [*]
    Completed --> [*]
    Incident --> [*]
```

Tên trạng thái có thể khác giữa các tổ chức. Điều quan trọng là định nghĩa transition, owner, evidence và hành động được phép tại mỗi trạng thái.

### 3.1. Trạng thái cần được đồng bộ

Go-live coordinator cần có một nguồn trạng thái chung cho deployment pipeline, change record, incident channel và operations dashboard. Mỗi lần chuyển trạng thái cần timestamp, người quyết định, scope và reference. Tránh cập nhật trạng thái trong một chat mà không ghi lại vào hệ thống quản lý change.

### 3.2. Một plan có thể có nhiều trạng thái theo component

Application có thể đã deploy nhưng traffic chưa chuyển; database migration có thể đã hoàn tất trong khi worker vẫn chưa bật; một region có thể đã nhận traffic trong khi region khác chưa bắt đầu. Không ghi chung “50% complete” nếu điều đó che khuất trạng thái từng thành phần. Theo dõi riêng:

- Artifact/version đã triển khai.
- Configuration/feature flag.
- Database/schema/data migration.
- Traffic routing và tenant/region scope.
- Worker, scheduler, queue và integration.
- Credential/certificate/network change.

## 4. Xác định precondition trước khi bắt đầu

Pause/cancel thường dễ hơn khi nhóm đã xác định những điều kiện phải đúng trước go-live. Precondition giúp phát hiện một plan không còn hợp lệ trước khi tạo side effect.

### 4.1. Precondition về release và change

- Artifact, checksum, version và configuration đã được xác định.
- Change approval còn hiệu lực và đúng scope.
- Release window, timezone và duration đã được xác nhận.
- Không có conflict với maintenance, freeze hoặc business-critical event.
- Migration order và dependency sequence đã được kiểm tra.
- Rollback/forward-fix plan phù hợp với thay đổi thực tế.
- Stop authority, operator và backup contact sẵn sàng.

### 4.2. Precondition về service readiness

- Service owner, technical owner và on-call rotation xác nhận coverage.
- Critical SLI/SLO, dashboard và alert route đang hoạt động.
- Runbook và escalation path có thể truy cập.
- Capacity và dependency ở trạng thái đủ ổn định.
- Backup/recovery point và restore evidence phù hợp với thay đổi.
- Security finding và access control đáp ứng release gate.
- Synthetic journey và smoke test có baseline.

### 4.3. Precondition về người và phối hợp

- Incident commander hoặc go-live lead được chỉ định.
- Người có quyền pause/cancel/rollback tham gia hoặc có đường liên hệ.
- Vendor/provider support có thể được gọi nếu dependency liên quan.
- Support/customer communication đã sẵn sàng.
- Người ghi timeline, decision và evidence đã được phân công.
- Handover giữa ca trực và thời điểm hết coverage được tính đến.

### 4.4. Precondition hết hiệu lực

Precondition có thể hết hiệu lực khi:

- Release artifact hoặc configuration thay đổi.
- Approval hoặc maintenance window hết hạn.
- Một dependency phát sinh incident hoặc maintenance notice.
- Capacity/SLI/SLO xấu đi so với baseline.
- On-call hoặc decision owner không còn khả dụng.
- Backup/recovery point mới nhất không đáp ứng policy.
- Có security advisory hoặc change freeze mới.

Khi precondition quan trọng không còn đúng, dừng trước bước tiếp theo và đánh giá lại. Không tự giả định approval cũ vẫn áp dụng.

## 5. Xác định trigger và threshold để pause

Trigger là sự kiện hoặc tín hiệu khiến nhóm phải đánh giá/dừng bước tiếp theo. Threshold là ngưỡng cụ thể được định nghĩa trước. Một trigger có thể là điều kiện định tính, nhưng cần mô tả cách xác minh và người chịu trách nhiệm.

### 5.1. Nhóm trigger phổ biến

| Nhóm | Trigger ví dụ | Hành động ban đầu |
|---|---|---|
| User impact | Critical journey error tăng hoặc transaction fail. | Pause traffic expansion, xác minh impact. |
| SLI/SLO | Availability/latency/error vượt rollout guardrail. | Giữ wave hiện tại, kiểm tra dashboard và sample. |
| Capacity | CPU, memory, connection, queue hoặc saturation chạm giới hạn. | Dừng tăng tải, bảo vệ capacity và dependency. |
| Data integrity | Mismatch, duplicate, missing record hoặc migration lag bất thường. | Dừng write/replay liên quan, bảo toàn evidence. |
| Security | Unauthorized access, secret exposure hoặc security control fail. | Contain, pause release và gọi security incident process. |
| Dependency | Provider outage, rate limit hoặc network failure. | Dừng rollout phụ thuộc, xem xét degraded mode. |
| Deployment | Health check fail, crash loop hoặc version mismatch. | Dừng bước kế tiếp và xác định phạm vi. |
| Observability | Mất telemetry/alert khiến không thể đánh giá trạng thái. | Không mở rộng rollout khi thiếu tín hiệu critical. |
| Change control | Approval hết hạn, scope khác plan hoặc change conflict. | Hold cho đến khi review/approval lại. |
| People/coordination | Không có người trực hoặc decision authority. | Hold trước khi thực hiện bước rủi ro tiếp theo. |

### 5.2. Định nghĩa threshold có ngữ cảnh

Với mỗi threshold, ghi:

- Metric hoặc event chính xác.
- Nguồn dữ liệu, query/alert version và owner.
- Aggregation, percentile và observation window.
- Baseline và target/guardrail.
- Sample size tối thiểu và cách xử lý missing data.
- Scope theo region, tenant, route hoặc transaction type.
- Trigger tự động hay cần xác nhận của người.
- Hành động khi threshold bị vượt.

Ví dụ “latency cao” chưa đủ. Cần nêu latency percentile, endpoint/critical journey, measurement window, baseline và ngưỡng rollout. Con số phải được lấy từ SLO, load test, business requirement hoặc policy của service; không sao chép threshold của dịch vụ khác.

### 5.3. Threshold theo SLI/SLO và error budget

Trong progressive rollout, có thể dùng burn rate hoặc mức suy giảm SLI để quyết định có mở rộng wave không. Phải thống nhất:

- SLI nào bảo vệ critical journey.
- Window ngắn để phát hiện regression và window dài để đánh giá xu hướng.
- Điều kiện đủ sample.
- Error budget policy và ngưỡng stop.
- Tín hiệu nào cần pause ngay dù chưa đủ thời gian quan sát.

Không dùng một dashboard tổng availability để bỏ qua lỗi tập trung ở một tenant, region hoặc transaction class. Phân tích theo đúng scope của rollout.

### 5.4. Khi telemetry thiếu hoặc không đáng tin

Thiếu telemetry không phải bằng chứng rằng hệ thống khỏe. Nếu mất metric, alert route hoặc synthetic probe quan trọng, nhóm không thể xác minh safety criteria. Pause rollout expansion, khôi phục khả năng quan sát hoặc dùng phương pháp kiểm tra thay thế đã được phê duyệt trước.

## 6. Xác định trigger để cancel kế hoạch

Cancel thường phù hợp trước khi bắt đầu hoặc khi plan không còn đáp ứng điều kiện để thực hiện. Cancel không phải cách xử lý thay cho rollback nếu thay đổi đã tạo side effect trong production.

### 6.1. Các trường hợp nên xem xét cancel

- Approval bị thu hồi hoặc hết hạn.
- Artifact/configuration không đúng với bản đã review.
- Maintenance window bị vendor thay đổi hoặc không còn đủ thời gian.
- Change conflict với freeze, incident hoặc business event.
- Dependency/precondition critical không đạt và không có phương án thay thế.
- Người có thẩm quyền hoặc on-call coverage không sẵn sàng.
- Test mới phát hiện lỗi làm mất tính hợp lệ của plan.
- Scope/architecture thay đổi đáng kể khiến risk assessment cũ không còn đúng.
- Có security/legal/compliance restriction mới.
- Không thể bảo đảm recovery path hoặc monitoring trong thời gian triển khai.

### 6.2. Cancel trước và sau khi có side effect

Trước side effect: dừng pipeline, giải phóng reservation nếu an toàn, thông báo stakeholder và tạo plan mới khi điều kiện đạt.

Sau side effect: lập danh sách bước đã hoàn tất, trạng thái data/config/traffic, các resource tạm và transaction đang pending. Quyết định riêng cleanup, rollback hoặc forward-fix. Không đánh dấu release “cancelled” rồi bỏ mặc hệ thống ở trạng thái một phần.

### 6.3. Cancel và reschedule

Khi reschedule, xác minh lại:

- Approval và change reference.
- Artifact, config và migration script.
- Dependency health, vendor window và capacity.
- Backup/recovery point.
- On-call coverage và support contact.
- Baseline metric và release readiness evidence.
- Thời hạn hiệu lực của test/approval.

Không sao chép nguyên trạng một plan cũ nếu assumption đã thay đổi.

## 7. Quyết định rollback hay forward-fix

Rollback không phải lúc nào cũng là phương án an toàn nhất. Một migration có thể thay đổi schema không tương thích ngược; một transaction có thể đã tạo side effect bên ngoài; một certificate hoặc key rotation có thể làm credential cũ không còn hợp lệ. Trước khi rollback, nhóm phải hiểu chính xác trạng thái hiện tại và tác động của việc quay lại.

### 7.1. Câu hỏi trước khi rollback

- Thay đổi nào đã được áp dụng và ở phạm vi nào?
- Có thể đưa application/config/traffic về version cũ không?
- Version cũ có đọc được dữ liệu/schema mới không?
- Có transaction, event, webhook hoặc external side effect đã commit không?
- Có thể đảo ngược migration mà không mất dữ liệu không?
- Rollback có làm tăng outage hoặc tạo split-brain không?
- Có backup/checkpoint phù hợp và restore đã được thử không?
- Ai phê duyệt và ai thực thi từng bước?
- Post-rollback validation nào chứng minh service đã phục hồi?

### 7.2. Chọn forward-fix khi nào?

Forward-fix có thể phù hợp khi:

- Schema/data đã tiến lên và code cũ không tương thích.
- Rollback sẽ mất transaction hoặc side effect hợp lệ.
- Endpoint/API cũ đã bị vendor tắt.
- Migration không đảo ngược nhưng có thể sửa bằng migration bổ sung an toàn.
- Bản sửa nhỏ hơn và có thể triển khai trong trạng thái đã containment.
- Rollback tạo ra rủi ro lớn hơn so với tiếp tục ở trạng thái hiện tại.

Forward-fix vẫn cần change/incident control, test, canary, stop criteria và recovery plan. Không gọi một bản hotfix chưa review là forward-fix có kiểm soát.

### 7.3. Khi nào cần stop traffic trước?

Nếu tiếp tục nhận request có thể làm tăng corruption, duplicate hoặc external side effect, có thể cần disable feature, read-only mode, rate limit hoặc chặn một route trước khi rollback/forward-fix. Việc stop traffic phải có scope rõ và thông báo phù hợp; giữ nguyên các hành trình an toàn nếu có thể.

### 7.4. Rollback application không đồng nghĩa rollback data

Đây là điểm cần đặc biệt chú ý. Application có thể quay về version cũ trong khi database schema, event format hoặc dữ liệu đã được nâng cấp. Plan phải tách riêng:

- Application artifact rollback.
- Configuration/feature flag rollback.
- Traffic/routing rollback.
- Database/schema/data migration recovery.
- Queue/event replay hoặc compensation.
- External provider/partner state reconciliation.

Không thực hiện một lệnh rollback tổng hợp nếu các thành phần có tính đảo ngược khác nhau.

## 8. Thiết kế thay đổi có thể đảo ngược

Khả năng rollback được tạo ra từ thiết kế và rehearsal trước go-live, không phải chỉ từ một mục “rollback command” trong runbook.

### 8.1. Expand-and-contract cho schema

Một chiến lược thường dùng:

1. Expand: thêm schema/field tương thích với cả code cũ và code mới.
2. Deploy code mới theo wave, đọc/ghi theo contract tương thích.
3. Backfill hoặc dual-read/dual-write theo thiết kế đã kiểm thử.
4. Xác minh dữ liệu và consumer đã chuyển.
5. Contract: loại bỏ field/API cũ trong release sau khi không còn consumer.

Không xóa hoặc đổi nghĩa field ngay trong cùng một bước nếu code cũ vẫn có thể chạy trong rollback window.

### 8.2. Feature flag

Feature flag có thể giúp tắt chức năng mới mà không cần redeploy. Cần xác định:

- Flag owner, default state và scope.
- Có thể thay đổi độc lập với artifact không?
- Có ảnh hưởng data write hoặc side effect không?
- Có propagation delay giữa region không?
- Có audit và rollback flag state không?
- Khi flag off, hệ thống có trở lại behavior an toàn không?
- Flag có expiry và cleanup plan không?

Tắt flag không tự đảo ngược dữ liệu đã ghi hoặc external action đã gửi.

### 8.3. Canary và progressive delivery

Rollout theo wave giúp giới hạn blast radius. Mỗi wave cần:

- Scope rõ (traffic, tenant, region hoặc instance).
- Success/stop threshold.
- Observation window.
- Capacity và dependency headroom.
- Người xác nhận kết quả.
- Cách dừng và cách quay lại scope trước.

Không mở wave tiếp theo chỉ vì deployment pipeline báo xanh; cần kiểm tra user journey và operational signal.

### 8.4. Backup, checkpoint và restore

Nếu thay đổi có thể tác động dữ liệu, ghi rõ recovery point, backup ID, encryption/key dependency, restore method và RTO/RPO. Kiểm tra restore evidence trước change có rủi ro. Backup mới tạo nhưng chưa restore không chứng minh khả năng khôi phục.

### 8.5. External side effects

Payment, email, SMS, webhook, shipment và partner API có thể không thể rollback. Cần idempotency, deduplication, outbox, compensation và reconciliation. Ghi rõ side effect nào đã gửi, provider reference và cách xác minh trạng thái cuối.

## 9. Xác định điều kiện tiếp tục rollout

Resume không phải thao tác mặc định sau khi alert biến mất. Nhóm cần chứng minh điều kiện đã ổn định và nguyên nhân hoặc uncertainty đã được xử lý đủ.

### 9.1. Resume criteria

- Trigger pause đã được giải thích hoặc có mitigation được duyệt.
- SLI/SLO trở lại trong resume threshold qua observation window đã định.
- Capacity và dependency còn đủ headroom cho wave tiếp theo.
- Data integrity và transaction state được kiểm tra.
- Deployment artifact/config đúng với plan.
- Monitoring/alert và on-call coverage hoạt động.
- Các side effect, queue và background job có trạng thái xác định.
- Decision owner chấp thuận resume theo authority matrix.
- Plan và stakeholder update phản ánh mọi thay đổi.

### 9.2. Resume từ checkpoint

Ghi rõ bước cuối đã hoàn tất, bước tiếp theo, resource đã thay đổi và operation nào không được chạy lại. Với workflow idempotent có thể resume theo run ID; với mutation không idempotent cần query trạng thái trước.

### 9.3. Không resume khi nguyên nhân chưa rõ

Nếu error biến mất nhưng không biết vì sao, có thể tiếp tục quan sát hoặc chạy test giới hạn. Không mở rộng traffic nếu critical failure mode chưa có explanation, containment hoặc risk decision.

## 10. Quyền quyết định và trách nhiệm

Go-live plan cần xác định ai có thể yêu cầu dừng và ai đưa ra quyết định chính thức. Trong tình huống nguy hiểm, operator/on-call có thể cần quyền pause hoặc containment ngay để giảm impact; việc resume, rollback lớn hoặc chấp nhận risk cần authority phù hợp.

| Vai trò | Trách nhiệm |
|---|---|
| Go-live lead/coordinator | Theo dõi timeline, checklist, state và điều phối các nhóm. |
| Incident commander | Điều phối incident khi có impact; thống nhất priority, communication và recovery. |
| Service owner | Chịu trách nhiệm readiness và tác động của service. |
| Release/deployment owner | Quản lý artifact, pipeline, rollout và deployment checkpoint. |
| Operations/on-call | Theo dõi signal, đề xuất/dùng quyền pause và thực hiện runbook đã ủy quyền. |
| Data owner | Đánh giá schema, data integrity, restore và reconciliation. |
| Security owner | Đánh giá security trigger, containment và access. |
| Business owner | Đánh giá user/business impact và chấp nhận tác động trong thẩm quyền. |
| Change authority | Phê duyệt change, emergency change, cancel/reschedule hoặc rollback theo policy. |
| Communications/support lead | Cập nhật stakeholder, customer support và status message. |

### 10.1. Stop authority

Kế hoạch phải nêu ai được quyền yêu cầu pause ngay khi phát hiện nguy cơ. Nếu một operator có quyền stop-the-line theo policy, họ không cần đợi cuộc họp đầy đủ mới ngăn một thao tác đang gây nguy hiểm. Sau containment, decision authority sẽ review trạng thái và chọn bước tiếp theo.

### 10.2. Decision authority

Ghi rõ ai quyết định:

- Resume rollout.
- Cancel hoặc reschedule.
- Rollback application/config/traffic.
- Thay đổi schema/data recovery plan.
- Chuyển sang forward-fix.
- Mở lại traffic hoặc feature.
- Chấp nhận residual risk hoặc kết thúc incident.

Authority cần phù hợp loại tác động. Ví dụ, quyết định data restore có thể cần data owner; security containment cần security authority; thay đổi business transaction có thể cần business owner.

### 10.3. Người thực thi và người xác minh

Với thao tác critical, tách người thực thi và người verify khi policy yêu cầu. Người chạy command phải ghi command/runbook version, target scope, output reference và kết quả. Người xác minh kiểm tra trạng thái thực tế, không chỉ đọc lại output của người chạy.

## 11. Quy trình pause và triage trong go-live

### Bước 1: Dừng bước mở rộng

Ngăn wave tiếp theo, traffic shift tiếp theo hoặc bật feature tiếp theo. Xác nhận pipeline/scheduler không tiếp tục tự động.

### Bước 2: Bảo vệ trạng thái hiện tại

Nếu cần, disable feature, rate-limit, read-only hoặc isolate route để ngăn thêm tác động. Không thực hiện thao tác mới có thể làm thay đổi dữ liệu khi trạng thái chưa rõ.

### Bước 3: Xác định phạm vi

Ghi release version, region, tenant, traffic percentage, component, transaction và dependency bị ảnh hưởng. So sánh với baseline trước go-live.

### Bước 4: Thu thập evidence

Lưu metric, log, trace, alert, deployment event, config diff, database migration state, queue và external provider reference. Ghi timestamp/timezone và correlation ID.

### Bước 5: Đánh giá impact và recovery option

Xác định user impact, data integrity, security, capacity và khả năng phục hồi. So sánh rollback, forward-fix, degraded mode và tiếp tục hold.

### Bước 6: Đưa ra quyết định

Incident commander/change authority cùng owner liên quan ghi quyết định, scope, lý do, risk và người thực thi.

### Bước 7: Thực hiện và verify

Chạy runbook theo checkpoint, xác minh postcondition và cập nhật trạng thái. Nếu recovery không đạt, giữ incident mở và escalation.

### Bước 8: Truyền thông và review

Thông báo tình trạng, tác động và next update. Sau sự kiện, cập nhật change record, decision log, postmortem và go-live plan.

## 12. Rollback runbook cần có gì?

Rollback runbook phải mô tả được thứ tự, precondition, lệnh/automation được duyệt, expected result, stop condition và validation. Một dòng “redeploy bản cũ” không đủ.

### 12.1. Thông tin đầu vào

- Service, release, environment, region và scope.
- Trigger rollback và decision reference.
- Version hiện tại và target version quay lại.
- Artifact checksum và configuration version.
- Database/schema/data migration state.
- Traffic/feature flag/worker state.
- Backup/checkpoint và restore evidence.
- Dependency/vendor status.
- Owner, executor, verifier và escalation contact.

### 12.2. Thứ tự rollback

Thứ tự phụ thuộc architecture. Một trình tự minh họa:

1. Dừng rollout và ngăn thay đổi tiếp theo.
2. Contain traffic/feature nếu cần.
3. Xác nhận data/write/queue state và bảo toàn evidence.
4. Xác nhận rollback target và compatibility.
5. Quay lại application/config/traffic theo runbook.
6. Khôi phục hoặc reconcile data chỉ theo kế hoạch riêng đã kiểm thử.
7. Resume worker/consumer có giới hạn sau khi xác minh.
8. Chạy smoke/synthetic/critical journey.
9. Theo dõi SLI/SLO, capacity, dependency và data integrity.
10. Ghi recovery result và quyết định mở lại traffic.

Không dùng trình tự này như lệnh chung cho mọi hệ thống. Phải dựa trên dependency graph và trạng thái thực tế.

### 12.3. Stop condition trong rollback

Dừng rollback và escalation nếu:

- Target version không tương thích với schema/data hiện tại.
- Artifact/checksum không khớp.
- Backup/checkpoint không hợp lệ hoặc không truy cập được.
- Có dấu hiệu split-brain hoặc nhiều writer.
- Side effect bên ngoài chưa xác định.
- Rollback command tác động ngoài approved scope.
- Verification sau một bước không đạt expected result.

### 12.4. Rollback validation

Kiểm tra:

- Version/config/traffic đúng trạng thái mục tiêu.
- Critical journey hoàn tất theo business semantics.
- SLI/SLO nằm trong recovery threshold.
- Data invariants, queue và transaction được reconcile.
- Security/access và certificate hoạt động.
- Background worker không tạo duplicate hoặc replay sai.
- Alert và on-call nhận tín hiệu bình thường.
- User/support communication phản ánh trạng thái thực.

## 13. Hủy kế hoạch và xử lý trạng thái triển khai một phần

Nếu cancel sau khi đã triển khai một phần, cần tạo inventory trạng thái để không bỏ sót resource hoặc side effect.

### 13.1. Partial deployment inventory

Ghi cho mỗi thành phần:

- Trạng thái trước và sau.
- Version/config đã áp dụng.
- Migration đã chạy đến checkpoint nào.
- Traffic/tenant/region đã chuyển bao nhiêu.
- Feature flag và worker state.
- Request/transaction đang pending.
- Queue/event đã phát hoặc chưa xử lý.
- Credential/certificate/network change.
- Cleanup cần thực hiện và owner.

### 13.2. Quyết định cleanup

Cleanup chỉ thực hiện khi biết resource không còn được dùng và thao tác có thể an toàn. Không xóa database, queue, secret hoặc artifact chỉ vì release bị cancel. Một số resource phải giữ để điều tra, reconciliation hoặc rollback.

### 13.3. Close release attempt

Ghi trạng thái cuối: cancelled-before-change, cancelled-after-partial-deployment, rolled-back, forward-fixed hoặc deferred. Liên kết incident/change, evidence, finding và kế hoạch tiếp theo. Trạng thái cuối cần được service owner/release authority xác nhận.

## 14. Communication khi pause, cancel hoặc rollback

Thông điệp phải rõ hành động và tác động. Không dùng một câu “deployment delayed” nếu traffic đã chuyển và người dùng đang gặp lỗi.

### 14.1. Audience

| Audience | Thông tin cần nhận |
|---|---|
| Release team | Trạng thái pipeline, bước dừng, owner và checkpoint. |
| Operations/on-call | Impact, alert, runbook, scope và escalation. |
| Business owner | User impact, chức năng bị hạn chế và quyết định cần đưa ra. |
| Customer support | Thông điệp người dùng, cách tra cứu và hành động không nên yêu cầu. |
| End user/customer | Tình trạng dịch vụ, ảnh hưởng, workaround an toàn và next update. |
| Security/data team | Evidence, access/data impact và containment cần thực hiện. |
| Vendor/partner | Case reference, dependency symptom, scope và yêu cầu phối hợp. |

### 14.2. Mẫu thông báo pause

```text
Release/change: <reference>
Service/environment: <scope>
Status: PAUSED / HOLD
Time: <timestamp and timezone>

Reason:
- <trigger and evidence>

Current state:
- <deployed version, traffic scope, data/worker state>

Immediate action:
- <stop next wave / contain / observe>

Decision owner:
- <role/team>

Next review:
- <time and channel>
```

### 14.3. Mẫu thông báo rollback/cancel

```text
Release/change: <reference>
Service/environment: <scope>
Status: ROLLBACK IN PROGRESS / CANCELLED
Time: <timestamp and timezone>

Decision:
- <rollback/cancel/forward-fix and authority>

Scope and user impact:
- <affected region, tenant, feature or journey>

Recovery action:
- <runbook/checkpoint reference>

Validation:
- <tests and signals being checked>

Next update:
- <time and channel>
```

Không đưa secret, token, dữ liệu cá nhân hoặc chi tiết exploit vào thông báo chung. Dùng incident channel có access phù hợp cho thông tin nhạy cảm.

## 15. Theo dõi sau rollback hoặc sau khi hủy

Một rollback command kết thúc không có nghĩa service đã phục hồi. Cần observation window và recovery criteria tương tự một incident recovery.

### 15.1. Heightened monitoring

Theo dõi:

- Critical SLI/SLO, error rate và latency.
- Traffic distribution và region/tenant health.
- Database connection, replication lag và data invariant.
- Queue depth, oldest age, DLQ và consumer lag.
- Payment/external side effect và reconciliation.
- CPU/memory/storage/network saturation.
- Alert delivery và on-call acknowledgement.
- Security event, access và secret/certificate state.

### 15.2. Reopen trigger

Định nghĩa điều kiện mở lại incident hoặc kích hoạt hành động khác nếu:

- SLI tiếp tục xấu đi sau khi rollback.
- Data mismatch hoặc duplicate được phát hiện muộn.
- Backlog không drain theo expected rate.
- Dependency/provider tiếp tục lỗi.
- Traffic trở lại gây saturation.
- Có side effect hoặc security event chưa được xử lý.

### 15.3. Review sau sự kiện

Ghi actual timeline, trigger, decision, action, recovery time, user impact và điểm khác biệt so với plan. Cập nhật threshold, runbook, test, dependency map và release strategy nếu có gap. Giữ evidence và decision history theo retention policy.

## 16. Ví dụ xuyên suốt: canary release của Order API

Giả sử Order API phát hành version mới theo canary 5% traffic ở một region. Release gồm application change, database expand migration và bật consumer mới sau khi validation.

### 16.1. Trigger pause

Sau khi canary nhận traffic, latency p95 của create-order tăng vượt guardrail đã định nghĩa, đồng thời retry rate của một dependency tăng. Dashboard tổng vẫn cho thấy availability tốt, nhưng phân tích theo endpoint cho thấy critical create-order journey bị ảnh hưởng.

Go-live lead dừng mở rộng traffic. Deployment pipeline bị pause; consumer mới chưa được tăng concurrency. Operations xác minh metric, sample và request trace. Incident commander đánh giá có cần rate-limit hoặc tắt feature mới để giảm impact.

### 16.2. Đánh giá rollback

Application version cũ vẫn tương thích với schema đã expand, vì migration được thiết kế theo expand-and-contract. Không có contract migration nào chạy. Nhóm xác nhận transaction đã commit và không có external side effect không thể reconcile.

Rollback application về version trước có thể an toàn theo rehearsal. Data owner xác nhận không cần reverse schema; schema mới được giữ lại trong thời gian tương thích.

### 16.3. Thực hiện và verify

Release authority quyết định rollback application/traffic theo runbook. Sau thao tác, nhóm kiểm tra version, create-order journey, SLI/SLO, queue và data invariant. Heightened monitoring được duy trì trong observation window đã duyệt.

### 16.4. Kết luận

Release attempt được ghi `rolled_back`; incident được đóng sau khi recovery criteria đạt. Finding về query plan và retry behavior có owner, deadline và retest. Lần go-live tiếp theo cần load test bổ sung và approval mới nếu thay đổi làm mất hiệu lực evidence cũ.

## 17. Mẫu go-live stop-control record

```yaml
go_live_control:
  change_ref: CHG-ORDER-2026-041
  service: order-api
  release: "2026.12.1"
  environment: production
  scope:
    region: region-a
    rollout_strategy: canary
    initial_traffic_percent: 5
  authority:
    go_live_lead: release-coordinator
    stop_authority: operations-oncall
    decision_owner: production-change-authority
    data_approver: order-data-owner
  preconditions:
    readiness_review: approved
    artifact_verified: true
    backup_recovery_evidence: REC-EV-2026-19
    oncall_coverage: confirmed
  stop_triggers:
    - id: STOP-SLI-01
      signal: create_order_latency_p95
      threshold_ref: approved-order-slo-guardrail
      window: approved-observation-window
      action: pause_traffic_expansion
    - id: STOP-DATA-02
      signal: order_integrity_mismatch
      threshold_ref: zero_unexplained_mismatch
      action: contain_writes_and_escalate
    - id: STOP-OBS-03
      signal: critical_telemetry_unavailable
      threshold_ref: observability-readiness-policy
      action: hold_next_wave
  recovery:
    application_rollback: runbooks/order-api-rollback
    data_recovery: runbooks/order-data-recovery
    forward_fix_owner: order-api-owner
  review:
    next_checkpoint: after_each_rollout_wave
    evidence_store: controlled-change-evidence/CHG-ORDER-2026-041
```

Đây là mẫu cấu trúc. Traffic percentage, threshold, window, authority và recovery reference phải lấy từ plan và policy thực tế. Một giá trị `true` trong YAML chỉ là dữ liệu cấu hình; ORR cần liên kết tới evidence chứng minh precondition đã đạt.

## 18. Mẫu pause/rollback decision record

```yaml
go_live_decision:
  id: GL-DEC-2026-018
  change_ref: CHG-ORDER-2026-041
  decided_at: "2026-12-01T10:45:00Z"
  current_state: canary_5_percent
  trigger:
    id: STOP-SLI-01
    evidence_ref: dashboards/order-api-canary?from=10:30&to=10:45
    observed_condition: latency_guardrail_breached
  action: rollback_application
  rationale: previous_application_version_is_schema_compatible
  authority:
    decision_owner: production-change-authority
    data_owner_review: approved
  scope:
    regions: [region-a]
    traffic: canary
  execution:
    runbook: runbooks/order-api-rollback
    executor: release-operations
    verifier: service-operations
  validation:
    critical_journey: pending
    data_integrity: pending
    slo_observation: pending
  status: in_progress
```

Mẫu này minh họa decision record, không phải dữ liệu vận hành thật. Evidence reference phải là link/ID hợp lệ trong repository; không dùng URL hoặc giá trị giả như bằng chứng production.

## 19. Bằng chứng cần có trong hồ sơ ORR

| Nhóm | Bằng chứng | Reviewer cần xác minh |
|---|---|---|
| Go-live scope | Release, artifact, environment, region, tenant và rollout strategy. | Kế hoạch áp dụng đúng phạm vi được duyệt. |
| Preconditions | Checklist, approval, owner/on-call, dependency và recovery evidence. | Điều kiện bắt đầu còn hiệu lực. |
| Stop triggers | Metric/event, threshold, window, source và action. | Trigger đo được và dẫn đến hành động rõ. |
| Authority | Stop authority, decision owner, executor và verifier. | Người có quyền và trách nhiệm được chỉ định. |
| Pause/cancel | State transition, timestamp, reason và notification. | Có thể dừng và đồng bộ trạng thái. |
| Rollback/forward-fix | Runbook, compatibility, checkpoint, rehearsal và approval. | Phương án phục hồi khả thi với dữ liệu thực tế. |
| Data/side effect | Migration state, idempotency, queue, transaction và reconciliation. | Không tạo mất/trùng dữ liệu khi dừng hoặc quay lui. |
| Communication | Stakeholder/customer message và update cadence. | Đối tượng liên quan nhận thông tin đúng. |
| Recovery validation | Smoke/synthetic, SLI/SLO, integrity và heightened monitoring. | Service thực sự phục hồi sau hành động. |
| Decision history | Decision record, change/incident reference và approver. | Kết luận có thể truy vết. |
| Lessons/actions | Finding, owner, due date và retest. | Gap được xử lý sau sự kiện. |

Evidence phải có timestamp/timezone, scope, version, source, actor và reviewer. Không chỉ lưu lệnh rollback; phải có kết quả rehearsal và verification sau khi thực thi.

## 20. Điều kiện nghiệm thu cho pause/cancel/rollback plan

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| GLP-SCOPE-01 | Release scope, version, environment và rollout wave được xác định. | Go-live plan/change record. |
| GLP-PRE-02 | Preconditions và expiry/revalidation trigger được mô tả. | Readiness checklist và approval. |
| GLP-STOP-03 | Stop trigger có metric/event, threshold, window và action. | Guardrail config và alert/test evidence. |
| GLP-AUTH-04 | Stop authority, decision owner, executor và verifier được chỉ định. | Authority/RACI record. |
| GLP-STATE-05 | Pause/cancel/rollback/forward-fix có state transition rõ. | State model và runbook. |
| GLP-CANCEL-06 | Cancel xử lý cả trạng thái triển khai một phần và cleanup. | Partial deployment inventory. |
| GLP-ROLL-07 | Rollback có compatibility, checkpoint và data recovery assessment. | Rollback rehearsal và migration plan. |
| GLP-DATA-08 | Transaction, queue và external side effect có reconciliation. | Data validation/idempotency evidence. |
| GLP-RESUME-09 | Resume criteria và checkpoint được định nghĩa. | Resume checklist/test. |
| GLP-COMMS-10 | Communication cho pause/cancel/rollback có audience và cadence. | Message template và exercise record. |
| GLP-VERIFY-11 | Recovery validation có critical journey, SLI/SLO và integrity check. | Recovery test/monitoring evidence. |
| GLP-ORR-12 | ORR package lưu decision, owner, evidence và follow-up. | Evidence register và decision log. |

Các threshold, observation window và recovery target phải theo SLO, RTO/RPO, traffic profile và policy đã duyệt. Không dùng các giá trị minh họa trong bài làm cấu hình mặc định.

## 21. Những lỗi thường gặp

**Chỉ có rollback command mà không có trigger.** Nhóm không biết khi nào cần dừng. Định nghĩa trigger/threshold trước go-live.

**Dừng pipeline nhưng vẫn để traffic tăng.** Deployment job dừng không bảo vệ user journey nếu routing/worker tiếp tục thay đổi. Kiểm tra toàn bộ rollout control.

**Nhầm pause với rollback.** Quay lui quá sớm có thể tạo thêm rủi ro. Trước hết xác định state, impact và recovery option.

**Hủy plan sau một phần triển khai mà không inventory.** Resource và transaction dang dở bị bỏ sót. Ghi trạng thái từng component.

**Rollback application và database cùng lúc.** Version cũ có thể không tương thích schema mới. Tách recovery của app, config, traffic và data.

**Giả định flag off đảo ngược mọi side effect.** Dữ liệu đã ghi hoặc webhook đã gửi vẫn tồn tại. Dùng reconciliation/compensation.

**Resume khi alert vừa biến mất.** Nguyên nhân có thể chưa được giải quyết. Yêu cầu observation window và resume criteria.

**Threshold không có scope hoặc sample.** Metric tổng có thể che lỗi ở một tenant. Phân tích theo critical journey và rollout scope.

**Không có stop authority.** Các nhóm tranh luận trong lúc tác động tăng. Cho phép stop-the-line theo policy và review sau containment.

**Không truyền thông trạng thái.** Support và người dùng nhận thông tin sai. Dùng message template theo pause/cancel/rollback.

**Đóng change ngay khi lệnh rollback kết thúc.** Service có thể chưa phục hồi dữ liệu hoặc backlog. Chỉ đóng sau recovery validation.

**Không revalidate plan khi reschedule.** Dependency, approval hoặc evidence đã thay đổi. Kiểm tra lại precondition và scope.

## 22. Checklist trước khi phê duyệt go-live plan

- [ ] Release scope, artifact, configuration, environment, region và rollout wave được xác định.
- [ ] Preconditions có owner, evidence và thời hạn hiệu lực.
- [ ] Stop triggers và thresholds gắn với critical SLI/SLO, data và security.
- [ ] Metric source, window, sample và scope được mô tả.
- [ ] Pause, cancel, rollback và forward-fix được phân biệt rõ.
- [ ] Stop authority, decision owner, executor và verifier đã được chỉ định.
- [ ] Pipeline, traffic, worker và feature flag có cách dừng đồng bộ.
- [ ] Partial deployment inventory và cleanup procedure đã sẵn sàng.
- [ ] Rollback compatibility với schema/data đã được đánh giá.
- [ ] Backup/checkpoint và restore evidence phù hợp với thay đổi.
- [ ] External side effect, queue, transaction và reconciliation được kiểm soát.
- [ ] Forward-fix path có owner, test, approval và stop condition.
- [ ] Resume criteria, observation window và checkpoint được định nghĩa.
- [ ] Communication template cho pause/cancel/rollback đã được chuẩn bị.
- [ ] Runbook đã được rehearsal với người thực thi và người xác minh.
- [ ] Recovery validation bao gồm critical journey, SLI/SLO và data integrity.
- [ ] Evidence repository có decision, timestamp, scope, actor và reviewer.
- [ ] Revalidation trigger khi reschedule hoặc thay đổi assumption được xác định.
- [ ] Follow-up action, postmortem và owner được chuẩn bị.

Một go-live plan sẵn sàng khi nhóm biết điều kiện nào khiến phải dừng, ai có quyền yêu cầu dừng, trạng thái hiện tại của từng thành phần và hành động nào an toàn với dữ liệu cùng side effect đã phát sinh. Pause giữ rollout ở trạng thái có thể điều tra; cancel kết thúc một kế hoạch không còn hợp lệ; rollback chỉ phù hợp khi đường quay lui được chứng minh an toàn; forward-fix cần được kiểm soát như một thay đổi mới. Khi trigger, authority, runbook, communication và recovery evidence được chuẩn bị trước, nhóm có thể giới hạn tác động và đưa ra quyết định minh bạch trong suốt quá trình go-live.
