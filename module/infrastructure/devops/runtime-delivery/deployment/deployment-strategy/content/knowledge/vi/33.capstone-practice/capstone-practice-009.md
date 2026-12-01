# Triển khai theo vòng trên nhiều nhóm và dừng chiến dịch khi một nhóm lỗi

**Chương: Thực hành tổng hợp**

Bài học thuộc dịch vụ DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY. Capstone này kết hợp việc lựa chọn Recreate, Rolling Update, Blue-Green và Canary với điều phối một chiến dịch phát hành qua nhiều nhóm workload, cluster, region hoặc cohort người dùng. Người học phải chuẩn bị release, xác định thứ tự rollout, triển khai từng vòng, kiểm tra sức khỏe và business signal, rồi dừng toàn chiến dịch ngay khi một nhóm không đạt gate.

Một chiến dịch nhiều nhóm không chỉ là chạy cùng một lệnh nhiều lần. Các nhóm có thể khác nhau về tải, capacity, dependency, traffic routing, data locality và khả năng phục hồi. Nếu một nhóm phát hiện lỗi, hệ thống điều phối phải ngăn nhóm tiếp theo bắt đầu, chặn việc tăng exposure ở các nhóm đang triển khai, thu thập trạng thái thực tế và áp dụng quyết định containment phù hợp.

**Dừng chiến dịch** có nghĩa là ngừng mọi tiến triển mới của release campaign và đưa các nhóm đang chạy về trạng thái an toàn đã định nghĩa. Nó không tự động có nghĩa là rollback mọi nhóm đã triển khai. Rollback phạm vi nào phải dựa trên phạm vi lỗi, tính tương thích dữ liệu và trạng thái thực tế của từng nhóm.

## 1. Mục tiêu capstone

Sau bài thực hành, người học có thể:

- Lập kế hoạch phát hành một artifact tới nhiều nhóm theo thứ tự và giới hạn concurrency.
- Chọn deployment strategy phù hợp cho từng nhóm theo downtime, risk, capacity và recovery.
- Xây dựng campaign state machine với checkpoint và trạng thái có thể truy vết.
- Định nghĩa health gate, business gate, sample size và observation window cho từng nhóm.
- Dừng toàn chiến dịch khi một nhóm lỗi, kể cả khi pipeline runner hoặc một controller bị gián đoạn.
- Ngăn nhóm mới bắt đầu và ngăn wave tiếp theo tăng traffic sau lệnh halt.
- Xử lý request, connection, worker, queue và migration đang chạy tại thời điểm dừng.
- Quyết định rollback một nhóm hay toàn bộ các nhóm đã triển khai.
- Bảo đảm image, config, schema và event compatibility trong toàn bộ campaign.
- Đối chiếu kết quả, thời gian dừng, thời gian phục hồi và evidence sau diễn tập.

## 2. Bối cảnh bài tập

Một dịch vụ `catalog-api` chuẩn bị phát hành phiên bản `4.9.0` tới nhiều môi trường và nhóm người dùng. Release thay đổi logic tìm kiếm, cache key và một phần API response. Có worker nền cập nhật search index. Các nhóm production nằm ở nhiều cluster/region; một số dùng chung database và message broker.

Release team cần triển khai theo vòng để giới hạn blast radius. Campaign có các nhóm:

| Nhóm | Phạm vi | Mục tiêu | Strategy minh họa |
|---|---|---|---|
| G0 | Staging và internal users | Xác minh artifact, config, smoke test | Blue-Green |
| G1 | Nhóm tenant thử nghiệm nhỏ | Quan sát traffic thật ở tỷ lệ thấp | Canary |
| G2 | Production cluster A | Kiểm chứng rollout trên một cluster | Rolling Update |
| G3 | Production cluster B | Cutover có pool dự phòng | Blue-Green |
| G4 | Các cluster/tenant còn lại | Mở rộng sau khi các vòng trước đạt | Rolling Update theo wave |

Các tên nhóm và tỷ lệ traffic là dữ liệu lab. Trong môi trường thật, owner phải xác định cohort, region, tenant, cluster và data residency chính xác. Không đưa dữ liệu cá nhân vào campaign manifest.

## 3. Phân biệt campaign, ring, group và wave

Các khái niệm cần thống nhất trước khi thiết kế orchestration:

- **Campaign:** toàn bộ chiến dịch phát hành của một release ID tới một tập nhóm.
- **Ring:** tầng rollout theo mức độ rủi ro, thường đi từ internal/test tới production rộng hơn.
- **Group:** một đơn vị có thể triển khai và đánh giá độc lập, ví dụ cluster, region, tenant cohort hoặc node pool.
- **Wave:** một đợt triển khai hoặc tăng traffic bên trong một group.
- **Checkpoint:** trạng thái đã được ghi nhận bằng evidence, cho phép quyết định tiếp tục, giữ hoặc rollback.
- **Promotion:** quyết định cho phép chuyển sang wave/group kế tiếp.
- **Global halt:** trạng thái dừng tiến triển toàn campaign khi có lỗi hoặc tín hiệu không đủ tin cậy.

Không trộn ring với group. Một ring có thể chứa nhiều group, nhưng phải đặt giới hạn số group chạy đồng thời. Nếu campaign cần dừng khi bất kỳ group nào lỗi, policy phải áp dụng ở cấp campaign chứ không chỉ ở từng pipeline riêng lẻ.

## 4. Nguyên tắc điều phối chiến dịch

Một campaign đáng tin cậy cần các nguyên tắc sau:

1. **One release identity:** tất cả group triển khai cùng artifact digest và release metadata đã phê duyệt.
2. **Ordered progression:** group chỉ bắt đầu khi prerequisite và promotion gate của vòng trước đạt.
3. **Bounded concurrency:** giới hạn số group/wave chạy đồng thời để không vượt capacity và khả năng giám sát.
4. **Fail-fast:** một group có hard failure sẽ kích hoạt global halt.
5. **No implicit rollback:** halt không tự động xóa hoặc rollback mọi workload; quyết định recovery được thực hiện theo policy.
6. **Idempotent control:** gửi lại halt/pause không tạo trạng thái sai hoặc thao tác lặp nguy hiểm.
7. **Observed state wins:** trước resume/rollback phải đọc trạng thái thực từ cluster, routing và dependency, không chỉ tin pipeline log.
8. **Evidence before promotion:** không promote khi health, business hoặc telemetry gate là UNKNOWN/STALE.

Campaign controller cần có một nguồn trạng thái authoritative. Pipeline, Kubernetes controller, GitOps controller và routing controller có thể cập nhật trạng thái riêng; campaign coordinator phải đối chiếu chúng trước khi tiến triển.

## 5. Campaign state machine

State machine mẫu:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> VALIDATING
    VALIDATING --> READY: preflight pass
    VALIDATING --> REJECTED: preflight fail
    READY --> RUNNING
    RUNNING --> HALTING: group hard failure
    RUNNING --> PROMOTING: group gates pass
    PROMOTING --> RUNNING: next group eligible
    PROMOTING --> COMPLETED: all groups promoted
    HALTING --> HALTED: no new work and active work reconciled
    HALTED --> RECOVERY_DECISION
    RECOVERY_DECISION --> RESUMING: issue fixed and gates fresh
    RECOVERY_DECISION --> ROLLING_BACK: rollback approved
    RECOVERY_DECISION --> ABORTED: campaign abandoned
    RESUMING --> RUNNING
    ROLLING_BACK --> VERIFYING_RECOVERY
    VERIFYING_RECOVERY --> HALTED: recovery incomplete
    VERIFYING_RECOVERY --> ABORTED: campaign closed after rollback
    COMPLETED --> [*]
    ABORTED --> [*]
    REJECTED --> [*]
~~~

Các trạng thái có ý nghĩa:

| Trạng thái | Ý nghĩa |
|---|---|
| DRAFT | Kế hoạch đang được chuẩn bị |
| VALIDATING | Kiểm tra artifact, config, group, capacity và policy |
| READY | Đủ điều kiện bắt đầu |
| RUNNING | Campaign đang tiến triển |
| PROMOTING | Đánh giá gate và quyết định mở group/wave kế tiếp |
| HALTING | Đã phát lệnh halt, đang chặn dispatch và đối soát workload đang chạy |
| HALTED | Không còn tiến triển mới; trạng thái active đã được xác minh hoặc đánh dấu UNKNOWN |
| RECOVERY_DECISION | Owner chọn resume, rollback hoặc abort |
| RESUMING | Tiếp tục từ checkpoint sau khi gate được chạy lại |
| ROLLING_BACK | Thực hiện recovery đã được phê duyệt |
| VERIFYING_RECOVERY | Xác minh traffic, workload, data và business state |
| COMPLETED | Tất cả group đã đạt promotion/final gate |
| ABORTED | Campaign kết thúc mà không tiếp tục rollout |

Không chuyển từ HALTING sang HALTED chỉ vì pipeline trả về thành công. Phải xác nhận không có group mới được dispatch, controller không tự tăng wave và các workload đang chạy đã được xử lý hoặc đánh dấu rõ trạng thái chưa xác định.

## 6. Thiết kế group và thứ tự rollout

Group nên được chia theo ranh giới có thể quan sát và kiểm soát:

- Cluster hoặc region có health signal độc lập.
- Tenant cohort có thể định tuyến riêng.
- Node pool hoặc workload pool có capacity riêng.
- Business domain có blast radius và owner rõ ràng.

Tiêu chí chọn thứ tự:

- Bắt đầu từ group ít rủi ro và dễ phục hồi.
- Chọn group có traffic đủ đại diện để kiểm chứng.
- Không đặt tất cả group phụ thuộc cùng một database vào một wave nếu có thể tránh.
- Giới hạn số region/cluster bị thay đổi đồng thời.
- Đưa group có dependency đặc biệt hoặc data residency riêng vào wave có owner phù hợp.
- Có thể dừng giữa các ring mà không để dependency ở trạng thái không tương thích.

Ví dụ thứ tự:

| Ring | Group | Exposure mục tiêu | Điều kiện để bắt đầu |
|---|---|---:|---|
| 0 | G0 staging/internal | Synthetic và internal | Artifact/config/security gates |
| 1 | G1 tenant thử nghiệm | 1–5% | G0 đạt smoke và data checks |
| 2 | G2 cluster A | Theo traffic của cluster | G1 đạt observation window |
| 3 | G3 cluster B | Cutover sau warm-up | G2 đạt và capacity đủ |
| 4 | G4 các group còn lại | Tăng theo wave | G3 đạt và campaign owner promote |

Tỷ lệ exposure phải được định nghĩa theo cách routing thực sự hoạt động. 5% request ở gateway không đồng nghĩa 5% job queue, database write hoặc internal service traffic.

## 7. Chọn strategy riêng cho từng group

Không bắt buộc mọi group dùng cùng một strategy. Cần thống nhất artifact và release objective, nhưng strategy có thể thay đổi theo điều kiện group.

| Điều kiện group | Strategy có thể chọn | Lý do |
|---|---|---|
| Staging có thể dừng và dựng lại | Recreate | Đơn giản, phù hợp kiểm thử có maintenance |
| Stateless service, readiness tốt, có surge | Rolling Update | Thay Pod theo đợt và giới hạn unavailable |
| Có spare capacity và cần cutover nhanh | Blue-Green | Chuẩn bị pool mới trước khi chuyển traffic |
| Cần quan sát Candidate trên traffic thật | Canary | Giới hạn exposure và tăng theo wave |
| Worker có ordering/lease phức tạp | Staged consumer rollout | Điều khiển group/partition ownership riêng |
| Schema chưa tương thích mixed-version | Chưa promote | Phải xử lý expand-contract trước |

Mỗi group phải ghi strategy, routing mechanism, rollback target, capacity reserve và owner. Không đổi strategy giữa campaign mà không tạo checkpoint và cập nhật plan đã phê duyệt.

## 8. Campaign manifest và release metadata

Ví dụ cấu hình campaign minh họa:

~~~yaml
apiVersion: delivery.example.io/v1
kind: ReleaseCampaign
metadata:
  name: catalog-4-9-0
spec:
  release:
    id: catalog-4.9.0
    image: registry.example.com/catalog-api@sha256:0123456789abcdef
    configRevision: catalog-config-219
    schemaVersion: migration-52-expand
  policy:
    failureMode: halt-all
    maxConcurrentGroups: 1
    requireFreshTelemetry: true
    requirePromotionApproval: true
  gates:
    minimumObservation: 10m
    minimumRequests: 1000
    errorRateHardLimit: 2%
    p95LatencyHardLimit: 300ms
  groups:
    - id: G0
      ring: 0
      target: staging
      strategy: blue-green
    - id: G1
      ring: 1
      target: tenant-cohort-a
      strategy: canary
      trafficSteps: [1%, 5%]
    - id: G2
      ring: 2
      target: production-cluster-a
      strategy: rolling-update
    - id: G3
      ring: 3
      target: production-cluster-b
      strategy: blue-green
~~~

Đây là schema giả định để minh họa khái niệm, không phải CRD Kubernetes chuẩn. Khi triển khai thật, chuyển các field thành cấu hình được hệ thống orchestration hỗ trợ.

Manifest cần lưu:

- Release ID và image digest bất biến.
- Config/Secret reference version, không chứa secret plaintext.
- Database schema và event schema version.
- Danh sách group, ring, thứ tự và owner.
- Strategy và traffic/routing policy theo group.
- Health/business gates và observation window.
- Max concurrency và failure policy.
- Rollback target và data recovery reference.
- Campaign timeout, halt reason và approval record.

## 9. Promotion gate cho từng group

Một group chỉ được promote khi tất cả gate bắt buộc đạt:

| Gate | Evidence | Điều kiện |
|---|---|---|
| Artifact | Image digest, signature/provenance | Đúng release đã duyệt |
| Config | Config revision và secret reference | Đúng version, không lộ secret |
| Capacity | Ready replicas, node headroom, dependency quota | Đủ cho tải và rollback |
| Health | Startup/readiness/restart | Trong ngưỡng |
| Traffic | Actual route weight/request share | Đúng kế hoạch |
| SLI | Availability, error, p95/p99 | Đạt ngưỡng trong observation window |
| Business | Synthetic transaction và business invariant | Thành công |
| Async | Queue lag, oldest age, in-flight, DLQ | Trong SLA |
| Data | Schema/event compatibility và reconciliation | Không có sai lệch |
| Telemetry | Freshness, coverage, sample count | Đủ tin cậy |
| Recovery | Rollback target và RTO | Có thể thực hiện |

Gate có các trạng thái PASS, FAIL, UNKNOWN, STALE hoặc INCONCLUSIVE. Chỉ PASS mới cho phép promotion. UNKNOWN/STALE không được coi là lỗi đã khắc phục; phải giữ campaign ở trạng thái hold cho đến khi có evidence mới.

## 10. Định nghĩa failure policy và ngưỡng dừng

Campaign cần phân biệt hard failure, soft warning và tín hiệu không đủ tin cậy.

| Loại | Ví dụ | Hành động |
|---|---|---|
| Hard failure | Data corruption, duplicate charge, security incident, business invariant fail | Kích hoạt global halt ngay |
| SLO failure | Error/latency vượt hard threshold trong số cửa sổ liên tiếp đã định | Global halt |
| Capacity failure | Pod Pending, OOM/restart hoặc dependency saturation vượt ngưỡng | Halt group/campaign theo policy |
| Async failure | Oldest message age vượt SLA, DLQ tăng bất thường | Halt promotion và điều tra |
| Soft warning | Metric xấu hơn baseline nhưng chưa vượt hard limit | Giữ wave, tăng quan sát |
| Unknown/stale | Metrics mất, sample quá ít hoặc telemetry collector stale | Không promote; hold và khôi phục evidence |

Ví dụ ngưỡng lab: error rate Candidate cao hơn 2% trong hai cửa sổ 5 phút, p95 vượt 300 ms trong hai cửa sổ, hoặc synthetic transaction thất bại liên tiếp. Các giá trị phải được hiệu chỉnh theo SLO, traffic và business criticality của service.

Một hard failure như dữ liệu sai hoặc side effect trùng lặp có thể kích hoạt halt ngay, không chờ hết metric window. Không dùng một threshold chung cho mọi service.

## 11. Global halt: dừng chiến dịch ở tất cả nhóm

Khi một group lỗi:

1. Ghi nhận failure event với campaign ID, group ID, release ID và timestamp.
2. Chuyển campaign sang HALTING bằng thao tác nguyên tử hoặc cơ chế compare-and-set.
3. Ngăn scheduler dispatch group/wave mới.
4. Gửi halt signal đến các pipeline/controller đang hoạt động.
5. Ngăn promotion và tăng traffic ở mọi group.
6. Đưa Candidate exposure của group lỗi về trạng thái an toàn theo policy.
7. Xử lý request/connection/job đang in-flight.
8. Đọc trạng thái thực tế từ từng group và routing controller.
9. Ghi group nào đã halt, group nào còn đang reconcile hoặc UNKNOWN.
10. Chỉ chuyển HALTED khi không còn tiến triển mới và trạng thái active đã được đối soát.

Nếu có nhiều group cùng báo lỗi gần như đồng thời, chỉ một transition đầu tiên cần thắng để ghi halt reason chính; các failure event còn lại vẫn được lưu làm evidence. Không được bỏ mất lỗi thứ hai vì nó có thể cho thấy blast radius rộng hơn.

Pseudocode minh họa cho coordinator:

~~~text
on_group_failure(event):
    record_failure_event(event)

    changed = compare_and_set_campaign_state(
        campaign_id=event.campaign_id,
        expected_state="RUNNING",
        new_state="HALTING"
    )

    if changed:
        generation = increment_campaign_generation(event.campaign_id)
        cancel_pending_dispatches(event.campaign_id, generation)

    generation = read_current_generation(event.campaign_id)
    for group in list_active_groups(event.campaign_id):
        issue_idempotent_halt(
            group_id=group.id,
            generation=generation,
            idempotency_key=f"{event.campaign_id}:{group.id}:{generation}:halt"
        )

    reconcile_actual_state(event.campaign_id, generation)
~~~

Đây là logic minh họa, không phải API của một sản phẩm cụ thể. Việc gửi halt signal có thể thất bại hoặc timeout; coordinator phải retry idempotently, đọc actual state và giữ group ở UNKNOWN cho đến khi có xác nhận. Không chuyển sang HALTED chỉ vì đã gửi hết lệnh.

## 12. Halt campaign không đồng nghĩa rollback toàn bộ

Sau global halt, nhóm cần phân loại trạng thái từng group:

| Trạng thái group khi halt | Xử lý ban đầu |
|---|---|
| Chưa bắt đầu | Giữ PLANNED, không dispatch |
| Đang preflight | Dừng trước khi tạo workload nếu an toàn |
| Candidate đã tạo, traffic 0% | Giữ hoặc cleanup theo policy, không promote |
| Đang rollout/traffic shift | Dừng wave tiếp theo, reconcile route và workload |
| Đã promote và healthy | Giữ trạng thái hiện tại, không tiếp tục campaign |
| Đã promote nhưng cùng dependency với group lỗi | Đánh giá blast radius và có thể cần global containment |
| Trạng thái không xác định | Cô lập progression, thu thập state; không tự resume |

Rollback từng group có thể đủ nếu lỗi chỉ nằm ở một cohort và dữ liệu/dependency được cô lập. Nếu lỗi nằm trong artifact chung, schema chung hoặc dependency dùng chung, nhiều group đã promote có thể bị ảnh hưởng và cần rollback/roll-forward toàn campaign.

Không tự động rollback mọi group chỉ vì một group fail. Nhưng cũng không giữ nguyên các group đã promote nếu đã có bằng chứng lỗi ảnh hưởng toàn hệ thống. Quyết định phải có incident/release owner và evidence.

## 13. Điều khiển workload đang chạy và tránh race condition

Lệnh halt có thể đến khi pipeline đang tạo resource, controller đang tăng replica hoặc routing đang cập nhật. Cần xử lý các race condition:

- Group được dispatch ngay trước thời điểm campaign đổi sang HALTING.
- Pipeline retry sau timeout và tạo lại resource.
- Controller tự động tiếp tục vì desired state vẫn là Candidate.
- GitOps reconcile ghi Candidate trở lại sau rollback thủ công.
- Traffic weight đã được gửi nhưng response từ routing API bị mất.
- Worker đang giữ lease tiếp tục ghi sau khi campaign halt.
- Một group báo PASS trễ sau khi campaign đã HALTED.

Thiết kế an toàn:

- Mỗi campaign có generation/epoch tăng khi halt hoặc resume.
- Mỗi action mang campaign ID, group ID, generation và idempotency key.
- Controller từ chối action có generation cũ.
- Scheduler kiểm tra campaign state ngay trước dispatch.
- Mỗi group ghi actual state và last acknowledged action.
- Reconcile loop đưa resource về desired state phù hợp với HALTED.
- Event đến trễ được lưu nhưng không tự kích hoạt promotion.

Nếu trạng thái routing chưa rõ vì timeout, đọc lại route thực tế trước khi gửi action tiếp theo. Không gửi lặp thao tác tăng/giảm weight một cách mù quáng.

## 14. Xử lý traffic, session và connection khi halt

Dừng campaign không nhất thiết làm traffic dừng. Tách rõ các thao tác:

- Stop promotion: không tăng wave/group tiếp theo.
- Freeze routing: giữ nguyên weight hiện tại.
- Remove exposure: đặt Candidate weight về 0 nếu Candidate không an toàn.
- Drain: ngừng nhận request mới và chờ connection đang xử lý.
- Rollback route: chuyển traffic về Stable/Blue đã xác minh.
- Isolate: chặn Candidate khỏi dependency hoặc egress nguy hiểm.

Với HTTP, kiểm tra keep-alive, HTTP/2, gRPC, WebSocket và sticky session. Với internal service-to-service, kiểm tra routing giữa các service. Với worker, kiểm soát consumer ownership riêng; route HTTP về 0 không dừng queue consumer.

Không đặt Candidate weight về 0 nếu thao tác đó làm mất khả năng hoàn tất một transaction quan trọng mà chưa có cơ chế drain. Chọn graceful shutdown, timeout và retry phù hợp.

## 15. Data compatibility, migration và shared dependency

Campaign nhiều group thường dùng chung database, broker, cache hoặc event schema. Một group có thể ghi dữ liệu mà group khác đọc.

Trước campaign:

- Áp dụng Expand-Contract để code cũ/mới cùng hoạt động.
- Kiểm tra producer/consumer schema compatibility.
- Xác định migration chạy một lần toàn hệ thống hay theo group.
- Có lock/leader để không chạy migration trùng.
- Backfill có checkpoint và idempotency.
- Ghi rõ dữ liệu đã được ghi bởi version nào.
- Kiểm tra rollback code cũ đọc được dữ liệu mới.
- Có compensation/roll-forward/restore plan nếu không thể đảo ngược.

Nếu một migration destructive đã chạy trên shared database, rollback riêng group có thể không an toàn dù traffic của group đó đã được chuyển về Stable. Cần đánh giá schema/data state toàn hệ thống trước khi chọn recovery.

Không nhân bản message production sang Candidate worker có side effect. Dùng sandbox stream, read-only consumer hoặc synthetic job khi thử.

## 16. Capacity và concurrency giữa các group

Triển khai nhiều group đồng thời có thể làm peak resource tăng vượt mức tính cho một group:

- Node/VM capacity và quota theo region.
- Database connection và query rate tổng.
- Cache warm-up và memory.
- Broker consumer, partition và lag.
- Network egress/cross-zone.
- Load balancer target và connection.
- Telemetry ingestion và cardinality.
- License và external API quota.

Một campaign nên định nghĩa:

- `maxConcurrentGroups`.
- `maxConcurrentWavesPerGroup`.
- Global resource budget.
- Per-region/per-cluster capacity reserve.
- Dependency concurrency limit.
- Rollback reserve.
- Thời gian warm-up và observation window.

Nếu tất cả group dùng chung database, giới hạn concurrency phải xét tổng connection và write load, không chỉ CPU từng cluster. Khi global halt, không tự scale tất cả Candidate về 0 nếu điều đó làm job in-flight bị mất; xử lý theo workload shutdown semantics.

## 17. Observability ở cấp group và campaign

Dashboard cần drill-down từ campaign đến ring, group và version.

| Cấp | Metrics/evidence |
|---|---|
| Campaign | State, halt reason, active groups, dispatch queue, elapsed time |
| Ring | Group promoted/held/failed, ring observation duration |
| Group | Desired/ready/available replicas, Pod condition, route weight |
| Version | RPS/job rate, error, p95/p99, CPU/memory, restart |
| Dependency | DB pool/latency, cache, broker lag, external API |
| Business | Synthetic transaction, invariant, order/payment/search success |
| Data | Schema version, migration state, reconciliation result |
| Recovery | Rollback target, RTO, drain, in-flight work |
| Telemetry | Freshness, coverage, sample count, alert delivery |

Mọi metric quan trọng phải có dimension group và release/version nhưng cần kiểm soát cardinality. Không gắn user ID hoặc dữ liệu cá nhân vào label.

Một dashboard tổng hợp có thể che một group lỗi. Promotion phải dựa trên gate riêng của group và campaign-wide gate, không chỉ nhìn average toàn campaign.

## 18. Ví dụ diễn tiến: G2 lỗi và toàn campaign phải dừng

Giả sử campaign chạy tuần tự:

| Thời điểm | Group | Trạng thái | Kết quả |
|---|---|---|---|
| T0 | G0 | Completed | Smoke test và synthetic pass |
| T1 | G1 | Promoted | Canary 1% rồi 5%, đủ sample |
| T2 | G2 | Deploying | Rolling Update cluster A |
| T3 | G2 | Verifying | p95 vượt hard limit và error rate tăng |
| T4 | Campaign | HALTING | Không dispatch G3/G4, freeze promotion |
| T5 | G1 | Held | Không tăng exposure; đánh giá có cùng dependency bị ảnh hưởng không |
| T6 | G2 | Recovery | Route/rollout được xử lý theo rollback decision |
| T7 | Campaign | HALTED | Tất cả group đã được reconcile hoặc đánh dấu UNKNOWN |

Hành động cụ thể:

1. G2 phát hiện hard SLO failure trong gate.
2. Campaign coordinator ghi halt event và đổi state sang HALTING.
3. Scheduler từ chối dispatch G3.
4. G1 đang ở 5% không tự tăng lên wave tiếp theo; route được giữ hoặc giảm theo policy.
5. G2 dừng rollout progression, Candidate exposure được freeze/withdraw nếu cần.
6. Kiểm tra G0/G1 có dùng chung database/cache/API đang bị Candidate gây tải không.
7. Incident owner quyết định rollback G2 hay toàn bộ group bị ảnh hưởng.
8. Chạy recovery gate và ghi RTO.
9. Campaign chỉ resume sau approval mới và gate fresh.

Nếu G2 lỗi do bug chỉ xảy ra ở cluster A nhưng G1 healthy và isolated, có thể rollback G2 rồi giữ G1 ở trạng thái đã biết an toàn. Nếu lỗi do schema migration chung hoặc shared dependency, phải xem xét tất cả group đã promote.

## 19. Ma trận quyết định rollback theo phạm vi

| Nguyên nhân | Phạm vi có thể xử lý | Điều kiện |
|---|---|---|
| Candidate config sai riêng một group | Rollback group | Config/secret scope riêng, không ảnh hưởng group khác |
| Node/zone failure riêng một group | Failover hoặc rollback group | Shared service và data còn healthy |
| Bug trong artifact chung | Có thể rollback mọi group đã nhận artifact | Version cũ tương thích dữ liệu hiện tại |
| Schema migration destructive | Không rollback code mù quáng | Chọn roll-forward, compensation hoặc restore |
| Shared database overload do Candidate | Global containment, có thể rollback nhiều group | Kiểm tra connection/query load và data state |
| Security issue trong image/dependency | Halt toàn campaign và cô lập các group | Phạm vi exposure và credential cần đánh giá |
| Telemetry của một group stale | Hold campaign | Khôi phục evidence trước promotion |
| Duplicate/lost job ở worker group | Dừng consumer và reconcile dữ liệu | Ack/lease/idempotency/side effect đã được kiểm tra |

Phạm vi rollback là quyết định dựa trên dependency graph và data compatibility. “Một group fail” luôn kích hoạt halt theo fail-fast policy, nhưng không tự động xác định phạm vi rollback.

## 20. Runbook global halt khi một group lỗi

**Bước 1 – Xác nhận failure**

- Ghi campaign ID, release ID, group ID và timestamp.
- Xác định hard failure, SLO failure hay telemetry UNKNOWN.
- Lưu dashboard, alert, log và event có liên quan.

**Bước 2 – Kích hoạt global halt**

- Chuyển campaign state sang HALTING.
- Ngăn dispatch group/wave mới.
- Gửi halt signal đến pipeline và rollout controller.
- Ngăn promotion/traffic increase ở các group khác.
- Ghi nhận action ID và generation.

**Bước 3 – Reconcile từng group**

- Group chưa chạy: giữ PLANNED.
- Group đang chạy: dừng progression và kiểm tra workload.
- Group đang exposure: freeze hoặc remove Candidate traffic theo policy.
- Group đã promote: giữ nguyên và đánh giá dependency impact.
- Group không trả lời: đánh dấu UNKNOWN, không tự coi là halted.

**Bước 4 – Bảo vệ dữ liệu và side effect**

- Kiểm tra request/job in-flight.
- Drain connection và consumer theo semantics.
- Xác minh migration, schema, event và checkpoint.
- Kiểm tra duplicate/missing side effect.
- Không reset offset hoặc xóa queue để làm sạch dashboard.

**Bước 5 – Chọn recovery scope**

- Rollback group lỗi nếu phạm vi được cô lập.
- Rollback các group bị ảnh hưởng bởi shared dependency/artifact.
- Roll-forward hoặc compensation nếu dữ liệu không tương thích với code cũ.
- Abort campaign nếu không thể tiếp tục an toàn.

**Bước 6 – Xác minh recovery**

- Health/readiness và synthetic transaction.
- Traffic share và version thực tế.
- Queue lag, oldest age, retry và DLQ.
- Data invariant và reconciliation.
- Capacity, SLO và observation window.
- RTO thực tế và approval.

**Bước 7 – Đóng hoặc resume campaign**

- Chỉ resume với generation mới và approval mới.
- Chạy lại các gate stale.
- Ghi checkpoint group đã hoàn thành và group còn lại.
- Chỉ đánh dấu ABORTED/COMPLETED khi evidence đầy đủ.

## 21. Bài thực hành capstone: triển khai 5 group và halt khi G2 lỗi

Thực hiện trong staging/lab với service giả lập, dữ liệu giả và dependency sandbox. Không chạy fault injection trên production.

### Phần A – Chuẩn bị campaign

1. Tạo Stable `4.8.2` và Candidate `4.9.0` với image digest khác nhau.
2. Ghi config revision, schema version và event version.
3. Tạo campaign G0–G4 theo bảng ở phần 2.
4. Chọn strategy cho từng group và ghi rollback target.
5. Đặt maxConcurrentGroups = 1 để dễ quan sát.
6. Cấu hình fail-fast: một group hard fail sẽ halt toàn campaign.
7. Tạo dashboard theo campaign/group/version.
8. Xác minh Candidate không có quyền tạo side effect production.

### Phần B – Chạy các vòng đầu

1. Deploy G0 bằng Blue-Green trong staging.
2. Chạy health, smoke và synthetic transaction.
3. Promote G0.
4. Deploy G1 bằng Canary ở 1%, sau đó 5%.
5. Đợi đủ sample và observation window.
6. Promote G1 nhưng giữ campaign chưa hoàn tất.
7. Bắt đầu G2 bằng Rolling Update.
8. Ghi ReplicaSet mix, surge, ready Pod và traffic.

### Phần C – Tạo lỗi tại G2

1. Trong sandbox, tạo Candidate latency tăng hoặc readiness failure.
2. Xác minh hard gate phát hiện lỗi.
3. Gửi global halt.
4. Xác minh campaign chuyển HALTING rồi HALTED.
5. Xác minh G3 và G4 chưa được dispatch.
6. Xác minh G1 không tăng traffic/wave.
7. Xác minh G2 không tiếp tục rollout hoặc nhận thêm exposure.
8. Đối soát trạng thái actual của tất cả group.

### Phần D – Chọn và thực hiện recovery

1. Kiểm tra lỗi chỉ thuộc G2 hay ảnh hưởng shared dependency.
2. Kiểm tra schema, event, worker và side effect.
3. Quyết định rollback G2 hoặc phạm vi rộng hơn.
4. Thực hiện route/workload recovery theo strategy của G2.
5. Chạy health, business và data gates.
6. Ghi RTO và recovery evidence.
7. Chọn resume campaign với generation mới hoặc abort.

### Phần E – Diễn tập lại với lỗi shared dependency

1. Khôi phục lab về baseline.
2. Chạy campaign lại đến G1.
3. Tạo lỗi shared database latency khi G2 bắt đầu.
4. Xác minh các group đã promote có bị ảnh hưởng hay không.
5. Global halt ngay khi gate xác nhận.
6. Quyết định phạm vi rollback/containment dựa trên dependency graph.
7. So sánh với lần lỗi riêng một group.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Campaign | ID, generation, release digest |
| Group plan | G0–G4, ring, target, owner, strategy |
| Concurrency | Max active group/wave |
| Gates | Threshold, sample, observation window |
| Failure | Group, signal, severity, timestamp |
| Halt | State transition, generation, action ID |
| Dispatch | Group/wave đã chạy và bị chặn |
| In-flight | Request, connection, worker, job |
| Routing | Weight/target trước và sau halt |
| Data | Schema/event version, migration, invariant |
| Recovery | Group/global scope, rollback/roll-forward |
| Timing | Detection, halt, reconcile, RTO |
| Result | PASS / FAIL / INCONCLUSIVE và action item |

## 22. Rubric đánh giá capstone

| Năng lực | Trọng số | Bằng chứng đạt |
|---|---:|---|
| Campaign/group model | 10% | Phân biệt campaign, ring, group, wave và checkpoint |
| Strategy selection | 10% | Chọn đúng strategy theo điều kiện từng group |
| Promotion gates | 15% | Gate có threshold, sample, freshness và business signal |
| Global halt | 20% | Ngăn dispatch/promotion và đối soát mọi group |
| In-flight handling | 10% | Xử lý traffic, connection, worker và job an toàn |
| Data compatibility | 10% | Schema/event/migration và idempotency được kiểm tra |
| Recovery decision | 10% | Chọn rollback scope dựa trên dependency và evidence |
| Observability/audit | 5% | Có timeline, action ID, generation và evidence |
| Runbook/communication | 10% | Vai trò, quyết định, RTO và sign-off rõ ràng |

Điểm số là công cụ đánh giá lab. Các hard gate như mất dữ liệu, duplicate side effect không kiểm soát, không dừng được group mới hoặc không xác minh được routing state là lỗi nghiêm trọng và cần khắc phục trước khi công nhận capstone đạt.

## 23. Tiêu chí hoàn thành

Capstone đạt yêu cầu khi người học chứng minh được:

- Campaign có release identity, danh sách group, thứ tự, concurrency và owner.
- Recreate, Rolling Update, Blue-Green và Canary được áp dụng đúng điều kiện từng group.
- Mỗi group có health, SLI, business, data và recovery gate riêng.
- Một group hard fail kích hoạt global halt theo fail-fast policy.
- Không group/wave mới nào được dispatch sau khi campaign vào HALTING.
- Group đang chạy không tự tăng traffic hoặc tiếp tục promotion.
- Traffic, session, connection và worker được xử lý theo trạng thái thực tế.
- Group đã promote được đánh giá theo dependency impact, không rollback mù quáng.
- Schema, event, queue, migration và side effect được bảo vệ.
- Campaign controller xử lý idempotency, stale generation và race condition.
- Telemetry UNKNOWN/STALE không được coi là PASS.
- Có quyết định rollback group hay global kèm evidence và approval.
- Recovery gate, RTO, data reconciliation và observation window được xác minh.
- Có runbook, timeline, audit record và action item sau diễn tập.

Một chiến dịch rollout nhiều nhóm chỉ an toàn khi việc mở rộng được điều khiển bằng checkpoint và bằng chứng ở cả cấp group lẫn campaign. Khi một nhóm lỗi, fail-fast phải ngăn mọi tiến triển mới, nhưng recovery vẫn cần hiểu trạng thái từng workload, traffic, dependency và dữ liệu. Tách global halt khỏi rollback scope giúp đội vận hành dừng chiến dịch nhanh, bảo toàn trạng thái cần thiết và chọn cách phục hồi phù hợp thay vì tạo thêm thay đổi ngoài kiểm soát.
