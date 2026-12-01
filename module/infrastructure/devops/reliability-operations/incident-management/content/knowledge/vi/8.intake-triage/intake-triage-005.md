# Kiểm tra thay đổi gần nhất và các sự cố đang diễn ra

Khi một dịch vụ bắt đầu chậm, lỗi hoặc trả kết quả không đúng, một trong những câu hỏi đầu tiên của đội trực là: **gần đây hệ thống đã thay đổi điều gì, và hiện có sự cố nào khác đang diễn ra có thể liên quan không?** Một bản deploy vừa hoàn tất có thể làm lộ lỗi; một feature flag chỉ bật cho một nhóm tenant có thể tạo blast radius hẹp; một certificate sắp hết hạn có thể làm một dependency mất kết nối; một sự cố ở identity provider có thể khiến nhiều dịch vụ cùng báo lỗi; hoặc một incident khác đang xử lý có thể đã thay đổi routing, capacity hay traffic.

Kiểm tra change và active incidents giúp đội hình thành các giả thuyết có căn cứ, tìm đúng owner, phát hiện quan hệ phụ thuộc và tránh điều tra từng tín hiệu như những sự kiện rời rạc. Tuy nhiên, **thay đổi xảy ra trước sự cố không tự động là nguyên nhân**, và hai incident có cùng triệu chứng không nhất thiết là cùng một sự cố. Mục tiêu của bước triage là thu thập bằng chứng, xác định phạm vi và điều phối an toàn; việc chứng minh root cause cần điều tra sâu hơn.

Bài học **Kiểm tra thay đổi gần nhất và các sự cố đang diễn ra** thuộc chương **Tiếp nhận và đánh giá** của module `DEVOPS_INCIDENT_MANAGEMENT`. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Bài học này tập trung vào việc dựng bối cảnh change/incident trong giai đoạn intake/triage để hỗ trợ đánh giá impact và lựa chọn bước ứng cứu tiếp theo.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định các thay đổi gần đây theo service, dependency, region, tenant, client và khoảng thời gian liên quan.
2. Phân biệt thời điểm change được yêu cầu, phê duyệt, triển khai, có hiệu lực và thời điểm impact bắt đầu.
3. Tìm các incident đang mở, incident liên quan, maintenance, degradation và hoạt động ứng cứu có thể ảnh hưởng tới cùng hệ thống.
4. Dùng timeline, scope, dependency graph, cohort và evidence để xếp hạng giả thuyết liên quan.
5. Phân biệt tương quan thời gian, liên hệ kỹ thuật và quan hệ nhân quả đã được xác minh.
6. Xác định owner của change/incident, trạng thái thực tế và cách phối hợp với Incident Commander.
7. Đánh giá an toàn trước khi đề xuất rollback, disable flag, failover hoặc thao tác khôi phục.
8. Ghi lại kết quả kiểm tra, unknowns, next action và evidence trong incident record.

## 1. Vì sao phải kiểm tra change và incident đang diễn ra?

Một dịch vụ là hệ thống sống: code, cấu hình, dữ liệu, hạ tầng, network, identity, certificate, dependency, traffic và thao tác vận hành liên tục thay đổi. Khi impact xuất hiện, change gần nhất là một nguồn bằng chứng quan trọng vì nó có thể:

- Thay đổi code path, query, retry, timeout, concurrency hoặc cache.
- Thay đổi traffic routing, load balancing, DNS, firewall hoặc network policy.
- Bật/tắt feature flag, thay cohort, quota hoặc entitlement.
- Thay schema, migration, index, permission hoặc data contract.
- Thay secret, key, certificate, identity provider hoặc token policy.
- Thay autoscaling, resource limit, node pool, storage hoặc database configuration.
- Thay dependency version, endpoint, provider region hoặc API contract.
- Thực hiện failover, maintenance, data replay, queue drain hoặc mitigation trong một incident khác.
- Thay alert, dashboard, sampling hoặc log pipeline khiến impact được phát hiện khác trước.

Nếu bỏ qua change history, đội có thể điều tra sai tầng, bỏ sót một sự cố đang lan qua dependency hoặc lặp lại thao tác đã được một IC khác điều phối. Nếu chỉ đổ lỗi cho change gần nhất, đội có thể rollback một cách nguy hiểm hoặc che mất nguyên nhân thực.

### 1.1. Ba câu hỏi triage

1. **What changed?** Những code/config/data/infra/traffic/operational changes nào xảy ra trong khoảng liên quan?
2. **What is already happening?** Có incident, degradation, maintenance, failover, mitigation hay vendor event nào đang mở?
3. **What is the evidence of connection?** Change/incident đó có trùng scope, time window, dependency, cohort hoặc failure mode với impact hiện tại không?

Ba câu hỏi này phải được trả lời riêng. Một change có thể là nghi phạm nhưng không liên quan; một incident khác có thể tác động trực tiếp dù không có change mới ở service đang báo lỗi.

## 2. Phân biệt các mốc của change

Một change có nhiều timestamp; chỉ nhìn thời điểm merge hoặc thông báo triển khai là chưa đủ.

| Mốc | Ý nghĩa | Ví dụ |
|---|---|---|
| Proposed | Thay đổi được đề xuất | PR hoặc change request được tạo |
| Approved | Có người có thẩm quyền phê duyệt | CAB/owner approval |
| Merged/built | Code được hợp nhất hoặc artifact được tạo | Build image v2.4.1 |
| Deployment started | Hệ thống bắt đầu rollout | Canary bắt đầu nhận traffic |
| Deployment completed | Controller báo rollout hoàn tất | Tất cả target được cập nhật |
| Serving effective | Traffic thực tế bắt đầu đi qua revision/config mới | Route/flag cohort đã đổi |
| Observed impact | User/business outcome bắt đầu suy giảm | Completion giảm ở cohort mới |
| Rollback requested | Có yêu cầu quay lại | IC/owner phê duyệt |
| Rollback effective | Hành vi thực tế trở về trạng thái trước | Traffic không còn vào revision lỗi |

**Deployment completed không đồng nghĩa change đã có hiệu lực với mọi người dùng.** Rollout có thể theo canary, tenant allowlist, region, app version hoặc feature flag. Tương tự, lệnh rollback được chấp nhận không chứng minh mọi session, queue consumer hoặc cached config đã trở về trạng thái cũ.

### 2.1. Ghi timestamp có timezone

Ghi ISO 8601 với timezone, ví dụ `2026-12-01T09:12:00Z` hoặc `2026-12-01T16:12:00+07:00`. Dùng UTC để đối chiếu các nguồn đa vùng; giữ offset địa phương nếu cần cho lịch vận hành. Không dùng các cụm như “sáng nay”, “vừa deploy” hoặc “khoảng 9 giờ” làm timestamp duy nhất.

### 2.2. Event time và ingestion time

Change audit, deployment controller, runtime telemetry và log collector có thể ghi các mốc khác nhau. Hãy ghi rõ:

- Thời điểm change xảy ra tại hệ thống nguồn.
- Thời điểm event được ghi nhận.
- Thời điểm dữ liệu được ingest vào hệ quan sát.
- Sai số clock hoặc độ trễ đã biết.

Nếu deployment audit tới muộn, không được kết luận change xảy ra sau impact chỉ vì record xuất hiện sau. Kiểm tra timestamp nguồn và sequence/audit ID.

## 3. Xác định cửa sổ thay đổi cần kiểm tra

Không có một khoảng thời gian cố định phù hợp với mọi dịch vụ. Một thay đổi có thể gây tác động ngay, sau khi cache hết hạn, khi batch chạy, khi certificate rotate, khi token refresh hoặc khi traffic chạm ngưỡng.

Chọn cửa sổ dựa trên:

- Impact onset interval và độ không chắc chắn.
- Loại change và thời điểm có hiệu lực.
- Chu kỳ traffic, batch, cron và business cutoff.
- TTL của cache, token, DNS, secret và certificate.
- Queue retention, retry/backoff và delayed callbacks.
- Thời gian rollout/rollback và thời gian drain session.
- Độ trễ giữa upstream incident và downstream symptom.

### 3.1. Ví dụ cửa sổ khác nhau

| Loại change | Cửa sổ cần xem xét | Vì sao |
|---|---|---|
| Code deploy | Từ trước rollout tới sau khi traffic chuyển | Canary, warm-up, session cũ và rollout từng vùng |
| Feature flag | Lúc flag đổi và cohort bắt đầu nhận code path | Flag có thể bật theo tenant hoặc tỷ lệ |
| Config/secret | Lúc config được publish và lúc process reload | Cache, restart, propagation delay |
| Certificate/key | Thời điểm rotation và handshake/renewal tiếp theo | Client có thể giữ connection cũ |
| DNS/network | Thời điểm record/policy đổi và TTL/connection refresh | Resolver và connection pool cập nhật không đồng đều |
| Database migration | Expand/contract, index build, backfill và consumer rollout | Tác động có thể xuất hiện sau migration |
| Batch/scheduler | Lần chạy trước/sau thay đổi | Impact chỉ xuất hiện ở chu kỳ thực thi |
| Capacity/autoscaling | Trước/sau scale, node replacement hoặc quota change | Tác động phụ thuộc tải |
| Vendor/dependency | Provider event window và callback delay | Downstream có thể thấy lỗi muộn |

### 3.2. Dùng khoảng tìm kiếm có lý do

Ví dụ impact onset ước tính 09:02–09:05 UTC:

- Kiểm tra change trực tiếp từ 08:30 tới 09:30 để bao phủ pre-impact và sau rollout.
- Mở rộng xa hơn nếu cache TTL, batch hoặc token lifetime tạo độ trễ.
- Kiểm tra incident đang mở trước 09:02 vì nó có thể đã thay đổi dependency/routing.
- Không tìm mọi change trong nhiều tuần nếu không có giả thuyết hoặc liên hệ rõ; ghi lý do khi mở rộng cửa sổ.

**Cửa sổ kiểm tra là phạm vi tìm bằng chứng, không phải bằng chứng rằng change trong cửa sổ đó gây ra incident.**

## 4. Những loại change cần kiểm tra

### 4.1. Application và dependency code

Kiểm tra:

- Release/version, commit, image digest và artifact.
- Canary/rolling/blue-green rollout, percentage và target.
- Thay đổi query, connection pool, thread pool, retry, timeout, circuit breaker.
- Cache key, invalidation, serialization và schema contract.
- Thay đổi SDK/client và API compatibility.
- Dependency library, runtime, base image và feature implementation.

Thông tin cần ghi: change ID, service, revision trước/sau, môi trường, region, cohort, start/effective time, rollout state, owner và link tới evidence.

### 4.2. Configuration, feature flag và policy

Config thay đổi mà không cần deploy code:

- Timeout, retry budget, rate limit, quota, concurrency.
- Feature flag, allowlist, experiment allocation và kill switch.
- Routing weight, region preference, tenant mapping.
- Access policy, RBAC, authentication và authorization.
- Autoscaling threshold, resource requests/limits.
- Cache TTL, DNS, proxy và connection settings.

Đừng chỉ xem giá trị hiện tại. Cần lịch sử **giá trị trước/sau, actor, thời điểm publish, propagation và cohort áp dụng**. Một flag hiện OFF có thể đã ON trong 7 phút trước đó; current state không kể hết câu chuyện.

### 4.3. Database, data và migration

Kiểm tra:

- Schema migration, expand/contract và compatibility.
- Index create/drop, query plan, statistics và vacuum/maintenance.
- Backfill, replay, data repair, retention và partition changes.
- Replication, failover, writer ownership và consistency settings.
- Permission, role, encryption key và connection secret.
- CDC, event contract và consumer offsets.

Tác động có thể xuất hiện dưới dạng latency, stale data, duplicate, missing record, lock contention hoặc backlog. API trả 200 không loại trừ data correctness issue.

### 4.4. Infrastructure, network và capacity

Kiểm tra:

- Cluster/node/pool replacement, kernel/runtime patch.
- Autoscaler, quota, resource limit, disk/storage class.
- Load balancer, ingress, service mesh, DNS, firewall và route.
- NAT, connection tracking, TLS policy và proxy.
- Region failover, traffic shift, maintenance và availability zone.
- Certificate, secret, KMS key và identity trust chain.

Một change ở hạ tầng dùng chung có thể ảnh hưởng nhiều service cùng lúc; tìm service khác có cùng dependency hoặc node/region.

### 4.5. External provider và vendor

Kiểm tra:

- Provider status/incident và maintenance notice.
- API version, quota, rate limit và contract change.
- Certificate rotation, IP allowlist và endpoint change.
- Callback/webhook delivery, retry và signing key.
- Region routing, failover và service degradation.

Ghi nhận thông tin vendor là **external evidence**; nếu vendor chưa xác nhận nguyên nhân, không viết như fact nội bộ.

### 4.6. Observability và alerting changes

Một alert mới hoặc metric thay đổi có thể làm thời điểm detection thay đổi mà impact không đổi. Kiểm tra:

- Threshold/window/evaluation interval.
- Label, aggregation, sampling và cardinality.
- Dashboard filter, query revision và data retention.
- Log/trace pipeline, collector, exporter và clock sync.
- Alert routing, notification silence và on-call schedule.

Đừng nhầm “alert vừa được sửa nên mới firing” với “incident vừa bắt đầu”.

## 5. Kiểm tra sự cố đang diễn ra

Một incident khác đang mở có thể là bối cảnh quan trọng, dù chưa rõ có liên hệ. Tìm theo:

- Service, dependency, region, cluster, tenant và user journey.
- Cùng error signature, alert family, trace pattern hoặc business SLI.
- Thời gian bắt đầu/kết thúc và trạng thái hiện tại.
- Mitigation đã áp dụng: routing, flag, rate limit, failover, pause worker.
- Resource dùng chung: database, queue, network, identity, DNS, provider.
- Change/incident links và owner/IC hiện tại.

### 5.1. Phân biệt các trạng thái

| Trạng thái | Ý nghĩa trong triage |
|---|---|
| **Active/declared** | Incident đang được điều phối; cần liên hệ IC và tuân theo command structure |
| **Investigating** | Có incident record nhưng impact/mitigation còn đang xác minh |
| **Mitigating** | Đang thực hiện biện pháp; cần biết scope và tác dụng phụ |
| **Monitoring** | Impact có thể đã giảm, nhưng recovery gate/watch chưa hoàn tất |
| **Resolved/closed** | Incident đã kết thúc theo policy; có thể vẫn có follow-up/residual risk |
| **Maintenance/change window** | Hoạt động có kế hoạch; không tự động loại trừ incident ngoài phạm vi |
| **Vendor incident** | Sự cố ngoài tổ chức; cần xác minh phạm vi và dependency thực tế |

Một incident ở trạng thái Monitoring vẫn có thể đang ảnh hưởng downstream. Một change window được phê duyệt không có nghĩa mọi tác động trong thời gian đó đều được dự kiến hoặc chấp nhận.

### 5.2. Tìm record trước khi tạo thêm

Trước khi tạo một incident mới, kiểm tra:

1. Có record đang mở cho cùng service/journey/region không?
2. Có incident parent hoặc dependency incident đang điều phối không?
3. Có incident vendor hoặc platform-wide không?
4. Có incident vừa resolved nhưng residual monitoring đang hoạt động không?
5. Có incident mới do một nhóm khác đã tạo nhưng chưa được liên kết không?

Nếu có record cùng episode, phối hợp qua IC/canonical record theo policy. Nếu là episode/service impact độc lập, tạo record riêng và link quan hệ có ý nghĩa. **Không gộp các incident chỉ vì cùng triệu chứng**, và không mở nhiều record trùng mà không có canonical owner.

## 6. Xác định mối liên hệ giữa change và impact

Tương quan thời gian là bước đầu, không phải kết luận nhân quả. Dùng nhiều loại bằng chứng:

### 6.1. Các mức quan hệ

- **Temporal association:** change xảy ra gần onset; chưa có bằng chứng cơ chế.
- **Scope overlap:** cohort/region/revision bị change cũng là nơi impact xuất hiện.
- **Mechanistic plausibility:** có đường kỹ thuật hợp lý từ change tới triệu chứng.
- **Supporting evidence:** trace, log, metric, audit hoặc reproduction hỗ trợ mối liên hệ.
- **Counter-evidence:** nhóm không nhận change vẫn bị ảnh hưởng, hoặc nhóm nhận change không bị ảnh hưởng.
- **Causal confidence:** mức độ tin cậy sau khi kiểm tra giả thuyết đối lập; root cause chính thức có thể cần investigation sâu hơn.

### 6.2. Bảng giả thuyết

| Giả thuyết | Bằng chứng ủng hộ | Bằng chứng phản đối/thiếu | Kiểm tra tiếp |
|---|---|---|---|
| Checkout v2 gây timeout | Onset sau rollout; lỗi tập trung revision v2 | Chưa có trace xác nhận đường lỗi | So sánh v1/v2 theo cùng cohort, kiểm tra trace |
| Inventory incident gây chậm | Inventory latency tăng cùng thời gian; nhiều caller lỗi | Chưa biết các request timeout có đi qua Inventory không | Correlation IDs và dependency spans |
| Payment provider incident gây pending | Callback delay và provider status event | Checkout errors xuất hiện trước provider notice | Đối chiếu provider event time và ledger |
| Alert rule thay đổi làm phát hiện muộn | Evaluation window mới dài hơn | Business SLI cũng bắt đầu xấu | So sánh alert history với business impact |

### 6.3. Không đếm số tín hiệu như phiếu bầu

Năm dashboard lấy dữ liệu từ cùng một metric không phải năm nguồn độc lập. Một Support case có thể được copy thành nhiều ticket. Hãy xem **tính độc lập và độ tin cậy của evidence**, không chỉ số lượng link.

### 6.4. Câu hỏi kiểm tra nhân quả

- Nếu change không xảy ra, impact có còn xuất hiện không?
- Nhóm không nhận change có bị ảnh hưởng không?
- Nhóm nhận change nhưng không có symptom có đặc điểm gì khác?
- Có failure path cụ thể nối change với impact không?
- Rollback/canary comparison có thay đổi symptom trong điều kiện tương đương không?
- Có một incident/dependency khác giải thích tốt hơn không?
- Có thể change chỉ làm lộ một lỗi tồn tại từ trước không?

Trong triage, không cần trả lời hết. Ghi giả thuyết, confidence và bước kiểm tra tiếp theo.

## 7. Change scope và cohort: ai đã nhận thay đổi?

Một change không nhất thiết áp dụng cho toàn bộ production. Xác định:

- Region/zone/cluster/node.
- Service revision/image digest.
- Percentage/canary group.
- Tenant/account allowlist.
- Client/app/SDK version.
- Feature flag và experiment cohort.
- Database shard/partition.
- Queue consumer group.
- DNS resolver/route/connection pool.

### 7.1. Ma trận change × cohort × impact

| Cohort | Change state | Impact evidence | Kết luận ban đầu |
|---|---|---|---|
| Region A / web v5.8 / Checkout v2 | 20% traffic canary | Completion giảm, timeout tăng | Confirmed affected |
| Region A / mobile v5.4 / Checkout v1 | Chưa nhận revision mới | SLI ổn trong cửa sổ đo | Checked unaffected trong phạm vi đo |
| Region B / web v5.8 | Change chưa rollout | Không đủ traffic | Unknown/limited sample |
| Tenant X / flag ON | Feature path mới active | Support reports và error signature | Likely/confirmed theo evidence |
| Tenant Y / flag OFF | Code path cũ | Không thấy symptom trong nguồn kiểm tra | Checked unaffected, có giới hạn |

### 7.2. Đừng dùng tỷ lệ rollout làm tỷ lệ impact

Canary 10% không có nghĩa đúng 10% người dùng bị ảnh hưởng. Traffic có thể lệch theo tenant, region, client hoặc giờ cao điểm; một request có thể retry nhiều lần; một tenant lớn có thể chiếm phần lớn canary. Cần đo actual served cohort và business outcomes.

### 7.3. Config propagation và stale state

Một config update có thể lan dần:

- Control plane ghi nhận giá trị mới.
- Một số instance reload ngay.
- Instance khác giữ cache cũ.
- Session/connection lâu dài tiếp tục dùng state cũ.
- Worker chỉ đọc config khi khởi động.

Ghi riêng **desired state** và **observed effective state**. Dashboard control plane xanh không chứng minh mọi runtime đã nhận cấu hình.

## 8. Active incident có thể thay đổi phạm vi của incident khác

Ví dụ một incident ở shared database khiến đội platform giảm connection quota để bảo vệ hệ thống. Hành động đó có thể giúp database nhưng làm Checkout và Reporting chậm. Incident mới có thể là:

- Hậu quả trực tiếp của dependency incident.
- Một incident service-level cần IC/SEV/impact riêng.
- Một phần của parent incident nếu policy và command structure yêu cầu.

Không tự quyết định quan hệ record chỉ từ tên. Hãy xác định:

1. Incident nào đang điều phối shared resource/change?
2. Mitigation nào đã áp dụng, bởi ai, ở đâu và khi nào có hiệu lực?
3. Service nào hiện chịu impact và có user/business outcome riêng?
4. Có cần một IC/lien để phối hợp nhiều team không?
5. Có một parent record có mục tiêu tổng hợp rõ ràng không?

### 8.1. Ví dụ quan hệ

```mermaid
flowchart TD
    DB["INC-210: Shared DB degradation"] -->|mitigation changes quota| C["Checkout latency"]
    DB -->|mitigation changes quota| R["Reporting backlog"]
    C --> CI["INC-214: Checkout user impact"]
    R --> RI["INC-215: Reporting freshness impact"]
    V["INC-209: Vendor network event"] -->|dependency evidence| DB
    C -->|same-pattern only until verified| F["Change CHG-882: Checkout v2"]
```

Sơ đồ minh họa một incident shared database và hai service-level impact. Tổ chức có thể dùng parent/child hoặc peer links tùy mô hình; điều cần giữ là IC, impact, recovery criteria và owner của từng service.

## 9. Kiểm tra maintenance, scheduled jobs và hoạt động vận hành

Không chỉ deployment tạo thay đổi. Tìm:

- Maintenance window, patching, restart, certificate rotation.
- Backup/restore, failover, replication resync.
- Queue drain/replay, batch backfill, data repair.
- Capacity reservation, quota change, node replacement.
- DNS cutover, firewall update, route change.
- Vendor maintenance hoặc API migration.
- Manual operation, emergency command và feature disable.

### 9.1. Planned work không loại trừ incident

Một maintenance được phê duyệt có thể có impact dự kiến và guardrail. Nhưng nếu:

- Phạm vi vượt kế hoạch.
- Thời gian kéo dài hơn.
- Một nhóm không nằm trong change bị ảnh hưởng.
- Data correctness hoặc security bị ảnh hưởng.
- Rollback/exit criteria không đạt.

thì cần đánh giá incident theo policy. Không ghi “expected maintenance” để bỏ qua tín hiệu user impact ngoài phạm vi.

### 9.2. Change freeze cũng không có nghĩa không có change

Trong change freeze vẫn có thể có:

- Emergency change.
- Auto-scaling, self-healing và certificate rotation.
- Vendor-side change.
- Feature flag do hệ thống khác điều khiển.
- Scheduled job, data retention hoặc token expiry.
- Thay đổi thủ công ngoài quy trình.

Kiểm tra actual state và audit; đừng chỉ dựa trên lịch release.

## 10. Đánh giá an toàn trước khi rollback hoặc đảo change

Khi một change có vẻ liên quan, rollback có thể là biện pháp hợp lý, nhưng không phải lúc nào cũng an toàn.

### 10.1. Câu hỏi trước khi rollback

1. Có IC/owner nào đang điều phối incident và đã phê duyệt hành động chưa?
2. Change có thể đảo ngược không? Có migration/schema/data side effect không?
3. Revision cũ có tương thích với schema/config/data hiện tại không?
4. Rollback có làm mất dữ liệu, ghi trùng, split-brain hoặc phá vỡ consistency không?
5. Có session/worker/queue đang dùng protocol mới không?
6. Có thể canary/disable feature flag/reroute traffic với blast radius nhỏ hơn không?
7. Guardrail, stop condition, verification và rollback-of-rollback là gì?
8. Ai thực hiện, ai quan sát và ai xác nhận effective state?

### 10.2. Phân biệt rollback, roll-forward và containment

| Biện pháp | Mô tả | Khi cần chú ý |
|---|---|---|
| Rollback | Trở về revision/config trước | Compatibility, schema, data writes, stateful clients |
| Roll-forward | Sửa và triển khai phiên bản mới | Thời gian, canary, blast radius và test |
| Disable feature flag | Ngừng code path mới cho cohort | Flag propagation, fallback và data đã tạo |
| Traffic shift | Chuyển request sang vùng/cluster khác | Capacity, replication lag, data locality |
| Rate limit/load shed | Giảm tải hoặc từ chối một phần request | User impact, priority classes và retry storm |
| Pause worker | Dừng xử lý để bảo vệ dependency/data | Queue age, TTL, DLQ và backlog |
| Credential/certificate rotation | Thay key/cert | Trust chain, client propagation và connection reuse |

### 10.3. Không rollback chỉ vì change mới nhất

Nếu lỗi do provider outage hoặc data corruption đã tồn tại trước deploy, rollback có thể không giải quyết vấn đề và còn tạo rủi ro mới. Dùng evidence và decision của IC. Nếu cần hành động bảo vệ khẩn cấp, chọn biện pháp có blast radius kiểm soát được, ghi giả thuyết và verification.

## 11. Quy trình kiểm tra change và active incidents

```mermaid
flowchart TD
    A["Tín hiệu mới / intake"] --> B["Ghi impact onset, journey và scope sơ bộ"]
    B --> C["Xác định cửa sổ change hợp lý"]
    C --> D["Tra change/audit theo service, dependency, cohort"]
    D --> E["Tra active, monitoring và vendor incidents"]
    E --> F["So khớp timeline, scope, dependency và failure mode"]
    F --> G["Ghi evidence ủng hộ, phản đối và unknown"]
    G --> H{"Có liên hệ đủ mạnh để điều phối chung?"}
    H -->|Có| I["Liên hệ IC/owner hiện tại, thống nhất command và record links"]
    H -->|Chưa rõ| J["Giữ giả thuyết riêng, giao owner kiểm tra"]
    H -->|Không| K["Tiếp tục triage incident độc lập"]
    I --> L["Đánh giá mitigation an toàn theo authority"]
    J --> L
    K --> L
    L --> M["Ghi decision, owner, guardrail và verification"]
    M --> N["Cập nhật impact/change snapshot và next update"]
```

### Bước 1 — Chốt impact trước khi tìm change

Ghi journey, onset interval, scope, user/business consequence và confidence. Nếu chưa xác nhận user impact, nói rõ đây là technical signal đang được đánh giá.

### Bước 2 — Xác định cửa sổ và loại change

Chọn khoảng tìm dựa trên onset, rollout, TTL, batch và độ trễ dependency. Kiểm tra code, config, data, infra, security, vendor và observability changes.

### Bước 3 — Tra active incidents

Tìm incident theo service/dependency/region/tenant/failure signature; đọc trạng thái, IC, mitigation và scope. Tôn trọng command structure của incident đang mở.

### Bước 4 — So khớp bằng chứng

Đánh giá time overlap, cohort overlap, mechanism, traces, metrics, audit và counter-evidence. Không biến temporal association thành causal statement.

### Bước 5 — Liên hệ owner và IC

Nếu có khả năng liên quan, đưa evidence và câu hỏi cụ thể cho IC/owner. Không thay đổi routing, flag hoặc deployment một cách độc lập khi incident đã có IC/authority.

### Bước 6 — Chọn hành động an toàn

Rollback/roll-forward/flag/traffic shift/pause chỉ khi người có thẩm quyền quyết định và guardrails rõ. Nếu không có liên hệ đủ mạnh, tiếp tục điều tra các giả thuyết khác.

### Bước 7 — Ghi nhận và cập nhật

Lưu change IDs, incident IDs, evidence links, confidence, owner, decision, next update và phần chưa biết.

## 12. Vai trò và phối hợp trong Incident Command

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Điều phối incident, quyết định ưu tiên/SEV và phê duyệt hành động theo policy |
| **Technical Lead** | Đánh giá cơ chế kỹ thuật, change scope, dependencies và rollback safety |
| **Change Owner** | Cung cấp change record, before/after, rollout state và verification |
| **Service Owner** | Xác định impact của service, recovery criteria và operational risk |
| **SRE/Platform** | Kiểm tra hạ tầng, routing, capacity, telemetry và shared dependencies |
| **Incident Liaison** | Kết nối các IC/team nếu có incident liên quan hoặc shared resource |
| **Scribe** | Ghi timeline, evidence, giả thuyết, quyết định và owner |
| **Comms/Support** | Đồng bộ thông tin tới stakeholder và khách hàng theo scope |
| **Security/Data/Payment Owner** | Xác minh rủi ro chuyên môn và yêu cầu xử lý đặc biệt |

### 12.1. Câu hỏi cần gửi cho change owner

- Change ID, mục đích và owner?
- Giá trị trước/sau hoặc revision trước/sau?
- Khi nào bắt đầu, hoàn tất và thực sự có hiệu lực?
- Cohort, region, tenant, percentage và dependency nào nhận change?
- Có rollback/roll-forward plan và known risk không?
- Có verification evidence hoặc canary comparison không?
- Có incident/alert khác nào xuất hiện trong cùng thời gian?

### 12.2. Câu hỏi cần gửi cho IC của incident đang mở

- Incident ID, trạng thái và IC hiện tại?
- Impact scope và onset đã xác nhận?
- Mitigation nào đang hoạt động và có tác động phụ gì?
- Shared dependency/resource nào đang được thay đổi?
- Có thể ảnh hưởng tới service/tenant của incident mới không?
- Có cần liaison, parent/peer relationship hoặc một bridge chung không?
- Những hành động nào đã được phê duyệt hoặc đang bị giữ?

## 13. Ghi nhận change/incident correlation

Một record tốt phải cho người đọc biết **điều gì đã được kiểm tra và kết quả ra sao**, không chỉ liệt kê link.

### 13.1. Change assessment table

| Change ID | Loại | Effective time | Scope | Evidence | Quan hệ hiện tại |
|---|---|---|---|---|---|
| CHG-882 | Checkout deploy v2 | 09:00–09:04 UTC | Region A, 20% canary | Deployment audit, routing metric | Temporal + cohort overlap |
| CFG-311 | Retry budget update | 08:55 UTC | Checkout worker pool | Config audit | Mechanism plausible |
| CERT-044 | Provider cert rotation | 08:40 UTC | Payment outbound route | PKI audit, handshake errors | Possible dependency |
| OBS-091 | Alert window change | 08:50 UTC | Checkout alert | Alert history | Detection timing only |

### 13.2. Active incident table

| Incident ID | Service/scope | Status/IC | Mitigation | Quan hệ cần kiểm tra |
|---|---|---|---|---|
| INC-210 | Shared DB / region A | Mitigating / Platform IC | Connection quota giảm | Có thể ảnh hưởng Checkout |
| INC-209 | Vendor network | Monitoring / Vendor liaison | Provider route failover | Có thể ảnh hưởng Payment |
| INC-214 | Checkout | New intake | Chưa có mitigation | Scope đang xác minh |

Các ID và nội dung trong bảng là ví dụ. Không tạo ID giả trong incident record thật.

### 13.3. Evidence register

Mỗi evidence nên ghi:

- ID/link và nguồn.
- Event time và ingestion time nếu khác nhau.
- Time range, timezone, query/version.
- Service, region, tenant/cohort và revision.
- Sampling/retention/known gaps.
- Kết luận nào evidence hỗ trợ hoặc phản đối.
- Người thu thập và thời điểm.

Không lưu raw PII, token, secret hoặc credential trong incident channel; dùng kho evidence có phân quyền theo policy.

## 14. Ví dụ xuyên suốt: Checkout lỗi sau rollout

**Bối cảnh giả định:** Checkout v2 được rollout canary tại region A. Vài phút sau, logical completion giảm và timeout tăng. Support nhận phản ánh đơn không rõ trạng thái. Một incident shared database đang ở trạng thái Mitigating và đã giảm connection quota.

### 14.1. Các giả thuyết ban đầu

| Giả thuyết | Vì sao xem xét | Bằng chứng cần tìm |
|---|---|---|
| Checkout v2 gây lỗi | Rollout gần onset; cohort trùng | Revision-level metrics, traces, canary comparison |
| Retry budget mới làm tăng tải | Config đổi gần thời điểm đó | Config audit, retry ratio, downstream saturation |
| Shared DB mitigation gây pool exhaustion | Incident khác đã giảm quota | IC decision, quota history, connection errors |
| Payment cert rotation gây pending | Provider handshake lỗi có thể làm response trễ | PKI audit, provider events, ledger |
| Alert rule đổi làm detection muộn | Alert evaluation window vừa đổi | Alert history và business SLI |

### 14.2. Cách điều phối

1. Tạo impact statement và provisional scope cho Checkout; ghi logical operations, pending và region.
2. Liên hệ Platform IC của shared DB incident để xác minh quota change, thời điểm và phạm vi.
3. Gọi Checkout Change Owner lấy rollout cohort, revision và rollback safety.
4. Gọi Payment Owner xác minh pending/ledger trước khi khuyên khách hàng retry.
5. So sánh cohort v1/v2 và tenant flag để kiểm tra scope overlap.
6. IC quyết định có rollback, giảm canary, disable flag hoặc điều chỉnh retry sau khi xem guardrails.
7. Ghi mitigation requested và mitigation effective riêng.
8. Cập nhật active incident links và stakeholder communication.

### 14.3. Kết luận tạm thời có trách nhiệm

> Checkout impact bắt đầu trong khoảng 09:02–09:05 UTC tại region A, tập trung ở cohort nhận v2. Retry ratio và DB connection saturation cùng tăng. Shared DB incident đã giảm connection quota trước đó; cả change v2 và quota mitigation đang được kiểm tra. Hiện chưa đủ bằng chứng kết luận một nguyên nhân duy nhất. IC của hai luồng đã được kết nối để xác minh và phối hợp hành động.

Đây là một **provisional correlation statement**, không phải root cause.

## 15. Ví dụ: cùng triệu chứng nhưng incident độc lập

Auth và Checkout cùng báo timeout lúc 14:00. Cả hai dùng chung gateway nhưng khác database, region routing và dependency. Một thay đổi alert threshold vừa được áp dụng cho cả hai.

Không nên lập tức gộp thành một incident platform-wide. Kiểm tra:

- Gateway có latency/5xx thật hay chỉ alert threshold đổi?
- Auth và Checkout có chung cohort, region hoặc request path không?
- Business SLI của hai journey có cùng onset không?
- Có incident DNS/network/provider nào đang mở?
- Có một incident record với IC đã điều phối shared gateway không?

Nếu hai impact độc lập, giữ incident riêng và link `same-pattern` hoặc `same-change` khi phù hợp. Nếu một shared gateway failure thực sự gây cả hai, có thể dùng parent/child hoặc liaison theo policy. **Relationship phải phản ánh evidence và ownership.**

## 16. Ví dụ: không có deploy nhưng có config và certificate change

Một dịch vụ không có release trong 24 giờ, nhưng config timeout giảm từ 10 giây xuống 2 giây và certificate provider được rotate. Client connection pool giữ session cũ, trong khi worker mới dùng cert mới. Một số request fail sau khi connection refresh.

Kiểm tra:

1. Config audit: giá trị trước/sau và propagation.
2. Certificate lifecycle: issuance, trust chain, expiry, rotation, handshake.
3. Process/connection lifecycle: instance nào reload, connection nào được tái sử dụng.
4. Scope: region, worker version, provider endpoint và tenant.
5. Impact: request failures, pending callbacks, queue/backlog.
6. Active incidents: provider status và network events.

Không dùng “không có deploy” để kết luận không có change.

## 17. Ví dụ: active incident tạo impact thứ cấp

Platform IC giảm queue consumer concurrency để bảo vệ database trong incident khác. Reporting backlog tăng; Notification cũng trễ. Hai service cần xác định:

- Đây có phải tác động được dự kiến và nằm trong guardrail đã chấp thuận?
- Backlog có vượt freshness/SLA hoặc sắp chạm TTL không?
- Có user/business impact riêng cần incident record không?
- Có thể điều chỉnh priority/concurrency mà không gây hại cho database không?
- Ai có quyền thay đổi mitigation đang được IC platform điều phối?

Nếu cần record riêng, liên kết với incident platform và giữ owner/recovery criteria của từng service. Không tự tăng concurrency làm phá mitigation chung.

## 18. Những lỗi thường gặp khi kiểm tra change và active incidents

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Đổ lỗi cho deployment gần nhất | Bỏ sót dependency, config hoặc data issue | Dùng timeline, scope và mechanism evidence |
| Chỉ tìm code deploy | Bỏ qua flag, config, cert, DNS, migration, manual ops | Kiểm tra đầy đủ change classes |
| Chỉ xem current config | Không thấy giá trị đã đổi rồi revert | Đọc audit history và propagation |
| Dùng merge time làm effective time | Timeline sai | Kiểm tra serving traffic/runtime state |
| Giả định rollout 10% = 10% user impact | Phân bố traffic/cohort không đồng đều | Đo actual cohort và business outcomes |
| Không kiểm tra incident đang mở | Lặp điều tra, phá mitigation của team khác | Tra record, liên hệ IC và shared owner |
| Gộp mọi symptom giống nhau | Mất ownership và timeline riêng | Xác minh onset, scope, dependency và cause |
| Mở record duplicate | Status/communications phân tán | Chọn canonical theo policy và link duplicate |
| Rollback ngay không kiểm tra schema/data | Gây mất dữ liệu hoặc incompatibility | Kiểm tra safety, authority và guardrails |
| Lệnh rollback thành công = recovery | Traffic/session/queue vẫn dùng state cũ | Xác minh effective state và user outcome |
| Planned maintenance = không phải incident | Bỏ qua impact vượt kế hoạch | So sánh expected scope với observed scope |
| Change freeze = không có change | Bỏ sót vendor, auto, cert và emergency changes | Kiểm tra audit/runtime state |
| Hai dashboard cùng metric được coi là hai nguồn độc lập | Confidence bị thổi phồng | Xác định data lineage |
| Không ghi counter-evidence | Giả thuyết trở thành kết luận | Ghi evidence ủng hộ và phản đối |
| Không chỉ định owner cho unknown | Điều tra dừng ở trạng thái TBD | Giao DRI và next update |
| Ghi caused-by quá sớm | Postmortem và báo cáo sai | Dùng temporal/scope association tới khi xác minh |
| Tự đổi routing trong incident chung | Xung đột command, tăng blast radius | Xin quyết định qua IC/authority |

## 19. Mẫu runbook YAML: change và active-incident assessment

Mẫu sau là **khung ghi nhận minh họa**, không phải schema production. Hãy ánh xạ field, status, relationship và authority sang hệ thống của tổ chức. Không dùng nội dung ví dụ như ID hoặc quyết định thật.

```yaml
assessment:
  id: "CHANGE-CORRELATION-TRIAGE-001"
  incident_id: "INC-EXAMPLE-001"
  assessed_at: "2026-12-01T09:25:00Z"
  timezone: "UTC"
  prepared_by: "Triage/Scribe"
  impact:
    journey: "Checkout / create order"
    onset_interval:
      earliest_plausible: "2026-12-01T09:02:00Z"
      latest_confirmed: "2026-12-01T09:05:00Z"
    scope:
      confirmed:
        - "region-a / web-v5.8 / canary cohort"
      likely:
        - "payment-status operations"
      unknown:
        - "mobile legacy clients"
    current_state: "ONGOING"
    confidence: "MEDIUM"

changes:
  - id: "CHG-EXAMPLE-882"
    type: "APPLICATION_DEPLOYMENT"
    service: "checkout"
    before: "revision-v1"
    after: "revision-v2"
    proposed_at: "PENDING"
    approved_at: "PENDING"
    deployment_started_at: "2026-12-01T09:00:00Z"
    deployment_completed_at: "PENDING"
    serving_effective_at: "PENDING"
    scope:
      regions: ["region-a"]
      rollout: "20-percent-canary"
      tenants: ["cohort-x"]
    owner: "Checkout Change Owner"
    evidence:
      - "Deployment audit link"
      - "Routing/serving revision query"
    relation_to_impact:
      classification: "TEMPORAL_AND_SCOPE_OVERLAP"
      confidence: "MEDIUM"
      supporting: ["Revision-level errors increased"]
      counter_evidence:
        - "PENDING"
      next_check: "Compare v1/v2 under equivalent traffic"

  - id: "CFG-EXAMPLE-311"
    type: "RUNTIME_CONFIGURATION"
    service: "checkout-worker"
    before: "retry-budget-old"
    after: "retry-budget-new"
    effective_at: "2026-12-01T08:55:00Z"
    scope:
      regions: ["region-a"]
      workers: ["pool-a"]
    owner: "Runtime Config Owner"
    relation_to_impact:
      classification: "MECHANISM_PLAUSIBLE"
      confidence: "LOW"
      next_check: "Compare retry ratio and downstream saturation"

active_incidents:
  - id: "INC-EXAMPLE-DB-210"
    service: "shared-database"
    status: "MITIGATING"
    incident_commander: "Platform IC"
    started_at: "2026-12-01T08:40:00Z"
    current_mitigation:
      action: "Connection quota reduced"
      applied_at: "2026-12-01T08:50:00Z"
      effective_at: "PENDING"
      owner: "Platform Lead"
    possible_relationship:
      type: "SHARED_DEPENDENCY_OR_SECONDARY_IMPACT"
      confidence: "MEDIUM"
      evidence: ["Connection saturation in checkout"]
    coordination:
      liaison: "Checkout/Platform liaison"
      contact_channel: "Approved incident channel"

decision:
  causal_conclusion: "NOT_ESTABLISHED"
  current_hypotheses:
    - "Checkout v2 path"
    - "Retry budget configuration"
    - "Shared database mitigation"
  next_actions:
    - owner: "Checkout Technical Lead"
      action: "Compare revision cohorts and trace dependency spans"
      due_or_trigger: "Next IC update"
    - owner: "Platform IC"
      action: "Confirm quota change scope and effective time"
      due_or_trigger: "Before changing shared quota"
    - owner: "Payment Owner"
      action: "Reconcile pending transactions"
      due_or_trigger: "According to payment risk policy"

rollback_safety:
  proposed_action: "PENDING"
  approved_by: "IC/change authority"
  compatibility_checked: false
  data_side_effects_checked: false
  guardrails: []
  verification:
    serving_state: "PENDING"
    business_outcome: "PENDING"

audit:
  evidence_manifest: "Restricted evidence links"
  previous_snapshot: null
  version: 1
  next_update_at: "Set by IC"
```

Trước khi dùng, sửa các field placeholder cho phù hợp và bỏ các nhánh không áp dụng. Không ghi `caused-by` khi `causal_conclusion` chưa được xác minh.

## 20. Mã giả xếp hạng giả thuyết change

Đoạn Python sau chỉ giúp sắp xếp câu hỏi kiểm tra theo các chiều evidence. Nó **không chứng minh nguyên nhân**, không tự rollback và không quyết định SEV.

```python
def assess_change_candidate(candidate):
    """
    Inputs are human-verified booleans from evidence review.
    The score is a triage aid, never a causal probability.
    """
    dimensions = {
        "temporal_overlap": candidate.get("temporal_overlap", False),
        "scope_overlap": candidate.get("scope_overlap", False),
        "mechanism_plausible": candidate.get("mechanism_plausible", False),
        "supporting_evidence": candidate.get("supporting_evidence", False),
        "counter_evidence": candidate.get("counter_evidence", False),
    }

    score = sum(
        dimensions[key]
        for key in (
            "temporal_overlap",
            "scope_overlap",
            "mechanism_plausible",
            "supporting_evidence",
        )
    )

    if dimensions["counter_evidence"]:
        score -= 1

    if score >= 3:
        priority = "HIGHER_INVESTIGATION_PRIORITY"
    elif score == 2:
        priority = "INVESTIGATE_IF_RELEVANT"
    else:
        priority = "LOWER_PRIORITY_OR_INSUFFICIENT_EVIDENCE"

    return {
        "triage_priority": priority,
        "dimension_review": dimensions,
        "score": score,
        "causality_established": False,
        "next_step": candidate.get("next_step", "Assign an owner"),
    }


example = {
    "temporal_overlap": True,
    "scope_overlap": True,
    "mechanism_plausible": True,
    "supporting_evidence": False,
    "counter_evidence": False,
    "next_step": "Compare revision-level business SLI and traces",
}
print(assess_change_candidate(example))
```

Điểm số chỉ sắp xếp ưu tiên kiểm tra theo bốn chiều được khai báo; trọng số chưa được hiệu chỉnh và không đại diện xác suất nhân quả. Nếu evidence không độc lập hoặc input sai, score không có giá trị. IC/Technical Lead vẫn phải đánh giá thực tế.

## 21. Ví dụ truy vấn để tra change và active incidents

Các truy vấn dưới đây là pseudocode. Thay tên bảng, metric, label, trạng thái và timestamp bằng schema đã được xác minh. Tuân thủ quyền truy cập và retention.

### 21.1. SQL: thay đổi trong cửa sổ liên quan

```sql
-- Pseudocode: change audit đã chuẩn hóa.
SELECT
    change_id,
    change_type,
    service_name,
    environment,
    region,
    actor,
    approved_at,
    deployment_started_at,
    deployment_completed_at,
    effective_at,
    before_revision,
    after_revision,
    status
FROM change_audit
WHERE environment = 'production'
  AND effective_at >= TIMESTAMP '2026-12-01 08:30:00 UTC'
  AND effective_at <  TIMESTAMP '2026-12-01 09:45:00 UTC'
  AND (
      service_name IN ('checkout', 'inventory', 'payment')
      OR dependency_group = 'checkout-critical-path'
  )
ORDER BY effective_at;
```

Không lọc chỉ theo service_name nếu dependency hoặc shared infrastructure có thể tạo impact. Nếu effective_at chưa đáng tin, truy vấn theo event time/source và ghi giới hạn.

### 21.2. SQL: incident đang mở theo service/dependency

```sql
-- Pseudocode: incident register với status lifecycle đã chuẩn hóa.
SELECT
    incident_id,
    service_name,
    severity,
    status,
    declared_at,
    last_updated_at,
    incident_commander,
    primary_region,
    dependency_tags,
    mitigation_summary
FROM incident_register
WHERE status IN ('DECLARED', 'INVESTIGATING', 'MITIGATING', 'MONITORING')
  AND (
      service_name IN ('checkout', 'inventory', 'payment')
      OR dependency_tags LIKE '%checkout-critical-path%'
  )
ORDER BY declared_at;
```

Các hệ thống có thể định nghĩa trạng thái khác nhau. Bao gồm Monitoring nếu mitigation hoặc residual impact còn ảnh hưởng. Không đưa dữ liệu nhạy cảm vào kết quả không có phân quyền.

### 21.3. PromQL: so sánh revision theo region

```promql
# Ví dụ minh họa: error rate theo revision và region.
sum by (region, revision) (
  rate(http_requests_total{
    environment="production",
    service="checkout",
    outcome="error"
  }[5m])
)
/
sum by (region, revision) (
  rate(http_requests_total{
    environment="production",
    service="checkout"
  }[5m])
)
```

Metric này chỉ đo request đã tới service theo định nghĩa metric. Đối chiếu business SLI, edge rejects và actual serving cohort trước khi kết luận scope.

## 22. Bảo toàn evidence và audit trail

Trong lúc triage, nhiều người có thể chạy query, chỉnh dashboard, đổi flag hoặc thực hiện mitigation. Nếu không lưu provenance, vài giờ sau không thể tái dựng vì sao đội đã chọn hành động.

### Evidence cần lưu

- Change ID và audit link.
- Incident ID, IC và status tại thời điểm kiểm tra.
- Query/command đã chạy, phiên bản và time range.
- Snapshot metric trước/sau.
- Revision, config version, flag state và cohort.
- Người thực hiện, người phê duyệt và thời điểm.
- Kết quả, error output và giới hạn.
- Quyết định, giả thuyết và counter-evidence.

### Không lưu secret trong incident record

Khi kiểm tra secret/certificate/credential:

- Ghi key/certificate identifier, version, expiry, rotation event và trust status.
- Không paste private key, token, password hoặc raw secret vào incident channel.
- Dùng kho evidence có kiểm soát truy cập.
- Hạn chế log chứa PII/payment data; mask hoặc tham chiếu theo policy.
- Ghi ai đã truy cập và ai xác nhận.

## 23. Khi nào kết thúc bước kiểm tra change/incident?

Không cần chứng minh root cause mới được chuyển sang mitigation hoặc điều tra sâu. Bước triage đủ dùng khi:

- Các change gần nhất có liên quan đã được xác định hoặc giới hạn tìm kiếm được ghi rõ.
- Active incidents và maintenance có khả năng liên quan đã được kiểm tra.
- Time overlap, scope overlap, dependency và evidence được phân loại.
- Giả thuyết và counter-evidence quan trọng được ghi.
- Owner/IC của các luồng liên quan đã được kết nối khi cần.
- Quyết định mitigation thuộc đúng authority và có guardrails.
- Unknowns có DRI và next update.

Nếu chưa tìm thấy change, ghi **“chưa xác định được change liên quan trong cửa sổ đã kiểm tra”**, không ghi “không có change”. Có thể còn thay đổi vendor, auto-scaling, secret rotation hoặc thao tác thủ công chưa được quan sát.

## 24. Bài tập tình huống

**Tình huống A — Deploy ngay trước impact.** Checkout v2 rollout lúc 09:00, completion giảm lúc 09:04, nhưng trace cho thấy Inventory timeout từ trước rollout ở một số request.

*Gợi ý:* Ghi temporal association và scope; kiểm tra onset trước/sau deploy, canary comparison và giả thuyết Inventory. Không kết luận deploy là root cause chỉ từ thứ tự thời gian.

**Tình huống B — Không có deploy, có config change.** Retry timeout giảm từ 10 giây xuống 2 giây; worker restart rải rác; một số tenant bắt đầu thấy lỗi.

*Gợi ý:* Tra config audit, effective state, propagation, worker pool và tenant cohort. Code không đổi không có nghĩa hệ thống không đổi.

**Tình huống C — Incident shared database đang mitigating.** Platform giảm connection quota để bảo vệ DB; Checkout latency tăng và Reporting backlog cũng tăng.

*Gợi ý:* Liên hệ Platform IC, ghi mitigation/effective time, đánh giá impact riêng từng service và không tự tăng quota.

**Tình huống D — Feature flag chỉ bật cho một tenant.** Error rate toàn cầu thấp, tenant X không tạo được đơn.

*Gợi ý:* Tra flag history, allowlist, tenant routing và logical operations. So sánh tenant flag ON/OFF nhưng không giả định cohort không nhận flag hoàn toàn unaffected nếu chưa đo.

**Tình huống E — Certificate rotation ở vendor.** Không có application deploy, nhưng handshake lỗi sau khi connection pool refresh.

*Gợi ý:* Kiểm tra certificate lifecycle, trust chain, endpoint, connection reuse, provider event và delayed callback. Ghi external evidence với nguồn.

**Tình huống F — Alert rule vừa đổi.** Alert firing muộn hơn bình thường, business SLI cho thấy impact bắt đầu trước đó.

*Gợi ý:* Tách alert change khỏi impact onset. Kiểm tra evaluation window, threshold, query và notification routing.

**Tình huống G — Hai incident cùng symptom.** Auth và Checkout timeout cùng lúc nhưng khác dependency và cohort.

*Gợi ý:* Kiểm tra shared gateway/network và business journey riêng. Giữ record độc lập nếu impact/response độc lập; link nếu evidence cho thấy shared cause.

**Tình huống H — Planned maintenance vượt phạm vi.** Database maintenance được duyệt cho region A, nhưng region B cũng bị latency do replication lag.

*Gợi ý:* So sánh expected vs observed scope, kiểm tra replication và incident trigger. Planned change không loại trừ incident ngoài kế hoạch.

**Tình huống I — Change freeze nhưng secret tự rotate.** Không có release trong tuần, nhưng KMS rotation khiến một worker không reload credential.

*Gợi ý:* Tra secret/KMS audit, process reload và worker cohort; giữ secret an toàn, không paste credential vào incident record.

**Tình huống J — Rollback command thành công nhưng lỗi còn.** Controller báo rollback completed, session cũ và queue consumer vẫn dùng config cũ.

*Gợi ý:* Phân biệt controller state với effective state. Kiểm tra serving revision, active sessions, worker reload và business outcome.

**Tình huống K — Vendor incident đã Monitoring.** Provider báo đã phục hồi nhưng callback queue nội bộ vẫn backlog và payment status chưa cập nhật.

*Gợi ý:* Monitoring không đồng nghĩa downstream đã recovery. Đo callback delivery/processing, queue age và user-facing state; liên hệ vendor liaison nếu cần.

**Tình huống L — Change trùng thời gian nhưng khác scope.** Một network policy change xảy ra ở region B, trong khi impact chỉ được xác nhận ở region A.

*Gợi ý:* Ghi counter-evidence và kiểm tra route/shared control plane. Không gắn quan hệ chỉ vì thời gian gần nhau.

**Tình huống M — Manual operation không có change record.** On-call chạy lệnh sửa quota lúc 08:55 nhưng audit trail chưa được cập nhật.

*Gợi ý:* Thu command history/approval/evidence theo policy, ghi người thực hiện và trạng thái; bổ sung audit theo quy trình, không suy đoán.

**Tình huống N — Shared queue tạo tác động trễ.** Một incident upstream được đóng, nhưng consumer pause khiến Reporting và Notification tiếp tục trễ.

*Gợi ý:* Kiểm tra residual mitigation, queue age, TTL và downstream outcome. Tạo incident liên quan nếu cần response riêng; không đóng theo upstream.

## 25. Checklist kiểm tra change và active incidents

**Impact và thời gian**

- [ ] Đã ghi user/business impact, journey, onset interval và scope sơ bộ.
- [ ] Đã tách change proposed/approved/deployed/effective khỏi impact onset và detection.
- [ ] Timestamp có timezone; event time và ingestion time được phân biệt.
- [ ] Cửa sổ tìm kiếm có lý do dựa trên onset, TTL, batch, rollout và dependency delay.

**Change history**

- [ ] Đã kiểm tra application/dependency deployment và revision.
- [ ] Đã kiểm tra config, feature flag, policy, routing và quota.
- [ ] Đã kiểm tra database/schema/migration/data jobs.
- [ ] Đã kiểm tra infrastructure, network, DNS, capacity, certificate, secret và identity.
- [ ] Đã kiểm tra vendor/maintenance/failover/manual operations.
- [ ] Đã kiểm tra observability/alerting changes có thể ảnh hưởng detection.
- [ ] Có before/after, effective state, cohort, region, owner và evidence.

**Active incidents**

- [ ] Đã tìm incident active/investigating/mitigating/monitoring theo service và dependency.
- [ ] Đã kiểm tra IC, scope, mitigation, residual impact và shared resource.
- [ ] Đã kiểm tra vendor incidents và maintenance windows.
- [ ] Không tạo duplicate; record liên quan có canonical/relationship theo policy.
- [ ] Đã liên hệ IC/liaison trước khi thay đổi mitigation do incident khác điều phối.

**Correlation và hành động**

- [ ] Phân biệt temporal association, scope overlap, mechanism và causal evidence.
- [ ] Có supporting evidence và counter-evidence.
- [ ] Không kết luận caused-by chỉ từ change gần nhất.
- [ ] Rollback/roll-forward/flag/traffic shift có authority, safety check, guardrail và verification.
- [ ] Đã ghi change IDs, incident IDs, evidence links, owner, unknowns và next update.
- [ ] Không lưu secret, token, private key hoặc PII không cần thiết trong incident channel.

## Ghi nhớ

**Kiểm tra change gần nhất và incident đang diễn ra là cách dựng bối cảnh cho triage, không phải bài tập tìm người hoặc hệ thống để đổ lỗi.** Xác định impact trước, chọn cửa sổ change phù hợp, kiểm tra code/config/data/infra/security/vendor/observability, tra incident và mitigation đang mở, rồi so khớp timeline, cohort, dependency và failure mode.

Hãy ghi rõ bằng chứng ủng hộ, bằng chứng phản đối và điều chưa biết. Liên hệ IC/owner hiện tại trước khi thay đổi một mitigation đang được điều phối. Chỉ đề xuất rollback hoặc hành động khác khi đã đánh giá compatibility, data side effects, authority, guardrails và cách xác nhận hiệu lực. Một bản triage tốt giúp đội phối hợp nhanh mà vẫn giữ được lịch sử, scope và kết luận trung thực cho điều tra và postmortem.
