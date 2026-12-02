# Ghi nhận dòng thời gian, nguyên nhân và biện pháp ngăn tái diễn

## 1. Vì sao sự cố triển khai cần timeline và phân tích nguyên nhân?

Một lần release có thể đi qua build, approval, rollout, health check, traffic shift, database migration và nhiều dependency. Khi lỗi xuất hiện, thông tin thường nằm rải rác ở CI/CD, Kubernetes, cloud control plane, load balancer, application logs, metrics, traces, database và cuộc trao đổi của đội vận hành.

Nếu chỉ ghi “deploy lúc 10:00, lỗi lúc 10:05, rollback lúc 10:10”, đội điều tra chưa biết:

- Artifact và cấu hình nào thực sự được triển khai?
- Traffic bắt đầu đi tới phiên bản mới lúc nào, theo tỷ lệ nào?
- Health check có phát hiện lỗi hay vẫn báo healthy?
- Request đầu tiên bị ảnh hưởng xảy ra trước hay sau khi chuyển traffic?
- Database, queue hoặc cache đã thay đổi gì trong khoảng thời gian đó?
- Quyết định rollback dựa trên tín hiệu nào và ai thực hiện?
- Điều kiện nào khiến sự cố có thể xảy ra, và kiểm soát nào đã không ngăn được nó?

Timeline là bản ghi có thứ tự của các sự kiện quan trọng. Phân tích nguyên nhân kết nối những sự kiện đó thành lời giải thích có bằng chứng. Biện pháp ngăn tái diễn chuyển kết luận thành thay đổi có owner, thời hạn và cách xác minh.

Trong module này, việc điều tra tập trung vào Recreate, Rolling Update, Blue-Green và Canary trên Kubernetes hoặc cloud. Cần xét cả downtime, capacity, routing, health checks, compatibility của dữ liệu và khả năng rollback.

## 2. Phân biệt symptom, trigger, root cause và contributing factor

Không nên gọi mọi điều nhìn thấy trong dashboard là nguyên nhân gốc.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Symptom | Biểu hiện người dùng hoặc hệ thống nhìn thấy | 5xx tăng lên 12%, p95 tăng |
| Trigger | Sự kiện gần thời điểm bắt đầu sự cố | Traffic được chuyển 25% sang release mới |
| Root cause | Điều kiện kỹ thuật hoặc kiểm soát nền tảng khiến lỗi có thể xảy ra | Candidate dùng connection pool mặc định quá lớn, làm database cạn connection khi nhận tải thật |
| Contributing factor | Yếu tố làm tăng xác suất hoặc mức độ ảnh hưởng | Canary gate chỉ kiểm tra Pod Ready, không theo dõi database saturation |
| Detection gap | Lý do hệ thống không phát hiện sớm hoặc không cảnh báo đúng | Alert chỉ dùng service-wide average nên lỗi ở candidate bị che khuất |
| Recovery gap | Yếu tố làm phục hồi chậm hoặc rủi ro hơn | Nhóm Blue đã bị scale về 0 trước khi rollback window kết thúc |

Một incident có thể có nhiều nguyên nhân gốc và nhiều yếu tố góp phần. Root cause nên giải thích được bằng chứng, không phải là một nhãn chung như “human error”, “deploy lỗi” hoặc “thiếu monitoring”.

Ví dụ: “kỹ sư bấm deploy” mô tả hành động, không giải thích vì sao một hành động được phép làm production gián đoạn. Cần xem approval, guardrail, blast radius, validation và khả năng rollback đã được thiết kế ra sao.

## 3. Incident lifecycle và vai trò điều phối

Một quy trình điều tra triển khai thường có các giai đoạn:

1. **Detect:** phát hiện qua alert, SLO, customer report hoặc synthetic test.
2. **Declare:** xác nhận incident, severity, service và incident commander.
3. **Stabilize:** giảm tác động, dừng promotion hoặc chuyển traffic về phiên bản an toàn.
4. **Preserve evidence:** lưu timeline, deployment revision, logs, metrics, traces và trạng thái tài nguyên.
5. **Diagnose:** hình thành và kiểm tra giả thuyết bằng dữ liệu.
6. **Recover:** khôi phục chức năng, xác minh business outcome và backlog.
7. **Review:** viết postmortem blameless, thống nhất nguyên nhân và phạm vi ảnh hưởng.
8. **Prevent:** tạo action items, theo dõi thực hiện và kiểm chứng hiệu quả.

Vai trò có thể gộp ở đội nhỏ, nhưng trách nhiệm cần rõ:

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident commander | Điều phối, đặt ưu tiên, quyết định hoặc xác nhận containment/rollback |
| Operations lead | Thực hiện thao tác runtime, traffic và recovery |
| Technical investigator | Thu thập evidence, kiểm tra giả thuyết và dựng timeline |
| Communications lead | Cập nhật trạng thái cho stakeholder theo cadence |
| Scribe | Ghi quyết định, thời điểm, actor và kết quả |
| Service owner | Xác nhận business behavior, compatibility và corrective actions |

Không để nhiều người đồng thời thay đổi production mà không ghi nhận. Mỗi thao tác cần có owner, mục tiêu và kết quả quan sát được.

## 4. Thu thập timeline: timestamp, nguồn và độ tin cậy

### 4.1. Dùng UTC và giữ cả thời điểm xảy ra lẫn thời điểm ghi nhận

Mỗi event nên có:

- `event_time`: thời điểm nguồn nói hành động xảy ra.
- `observed_at`: thời điểm hệ thống điều tra nhận hoặc ghi nhận event.
- `source`: hệ thống tạo bằng chứng.
- `actor`: user, workload identity hoặc controller.
- `correlation_id`: liên kết request, deployment hoặc incident.
- `confidence`: mức tin cậy nếu thời điểm được suy ra hoặc thiếu chính xác.

Đồng bộ clock của runner, cluster nodes, cloud workloads, database và log collector bằng nguồn thời gian tin cậy. Clock skew có thể khiến log từ hai hệ thống có vẻ sai thứ tự.

Nếu source chỉ ghi phút hoặc event đến trễ, không tự tạo độ chính xác đến mili giây. Giữ nguyên precision gốc và đánh dấu khoảng thời gian ước lượng.

### 4.2. Phân biệt thời gian sự kiện và thời gian ingestion

Ví dụ log ứng dụng được buffer 90 giây trước khi gửi tới collector. Timestamp ingestion không phải thời điểm request xảy ra. Dùng event timestamp khi dựng chronology, nhưng ghi ingestion delay để hiểu giới hạn dữ liệu.

### 4.3. Nguồn evidence cần xem

| Nguồn | Thông tin cần lấy |
| --- | --- |
| Change/PR system | Change ID, review, approval, commit SHA |
| CI/CD | Pipeline/job ID, artifact digest, test, deploy start/end |
| GitOps controller | Source revision, reconcile/sync, health và drift |
| Kubernetes API audit | Actor, verb, resource, namespace, request ID, result |
| Kubernetes events | Scheduling, probe failure, restart, eviction, rollout |
| Cloud audit | API action, principal, resource, region, result |
| Load balancer/ingress | Target health, traffic weight, request distribution, drain |
| Application logs | Exception, error code, release ID, request ID |
| Metrics | Error rate, latency, saturation, throughput, SLO |
| Distributed traces | Dependency call sequence, timing, error propagation |
| Database | Connection, lock, query latency, migration, schema version |
| Queue/event system | Backlog, oldest age, retry, DLQ, consumer lag |
| Customer support | Thời điểm và nhóm người dùng bị ảnh hưởng |

Không chỉ thu thập nguồn dễ truy cập. Chọn nguồn có thể xác nhận hoặc bác bỏ giả thuyết cụ thể.

## 5. Xây dựng deployment timeline

Timeline nên ghi sự kiện có ý nghĩa với sự cố, không phải mọi log line. Tối thiểu cần:

- Trạng thái trước release và release ID.
- Change/PR approval và artifact digest.
- Bắt đầu deployment, từng rollout step và thời điểm traffic đổi.
- Health/readiness/synthetic result.
- Metric đầu tiên vượt guardrail và request đầu tiên lỗi.
- Alert, customer report và incident declaration.
- Các quyết định pause, rollback, scale hoặc traffic shift.
- Thời điểm phục hồi và xác minh business flow.

### 5.1. Mẫu timeline

| UTC | Sự kiện | Nguồn | Actor | Bằng chứng/kết quả |
| --- | --- | --- | --- | --- |
| 09:42:10 | PR được approve cho production | SCM | approver-17 | commit SHA, approval ID |
| 09:48:32 | Build artifact hoàn tất | CI | pipeline-882 | image digest |
| 10:00:04 | Canary bắt đầu ở 5% | deploy controller | release-bot | deployment ID, weight |
| 10:03:15 | p95 candidate vượt baseline | metrics | alert manager | dashboard/query |
| 10:04:02 | 5xx alert firing | monitoring | alert manager | alert ID |
| 10:05:20 | Promotion được pause | release controller | on-call | rollout state |
| 10:07:40 | Traffic về stable | load balancer | on-call | before/after weight |
| 10:11:05 | Smoke test và business flow đạt | synthetic | verifier | test run ID |

Các mốc trên là ví dụ minh họa. Timeline thực tế phải dùng evidence của incident đang điều tra.

### 5.2. Ghi cả quyết định và lý do

“Rollback lúc 10:07” chưa đủ. Ghi:

- Ai đề xuất và ai quyết định.
- Tín hiệu nào kích hoạt quyết định.
- Phạm vi: một region, một service, một route hay toàn fleet.
- Target version và traffic/resource trước/sau.
- Có pause consumer, queue hoặc background job không.
- Kết quả sau thao tác và bước xác minh tiếp theo.

### 5.3. Không chỉnh sửa raw evidence

Giữ raw log/event theo retention policy. Timeline là bản tổng hợp có reference tới raw source. Nếu phát hiện sai timestamp hoặc kết luận mới, thêm annotation hoặc revision; không ghi đè evidence gốc.

## 6. Phân tích timeline theo từng chiến lược triển khai

### 6.1. Recreate

Recreate dừng nhóm cũ rồi tạo nhóm mới. Timeline cần làm rõ:

- Thời điểm endpoint ngừng phục vụ.
- Thời gian terminate/shutdown nhóm cũ.
- Thời gian provision, bootstrap và startup nhóm mới.
- Readiness/health check đầu tiên pass.
- Thời điểm load balancer đăng ký target mới.
- Thời điểm request đầu tiên thành công.
- Thời điểm rollback hoặc tạo lại nhóm cũ nếu cần.

Điều tra downtime cần tách thời gian chờ provision, startup, migration và routing. Nếu service chỉ lỗi trong khoảng không có healthy target, nguyên nhân có thể liên quan tới sequencing/capacity. Nếu target đã healthy nhưng request vẫn lỗi, xem application/dependency behavior.

### 6.2. Rolling Update

Rolling Update thay instance theo từng đợt; phiên bản cũ và mới có thể cùng tồn tại. Timeline cần ghi:

- Replicas desired/available/updated theo thời gian.
- maxSurge, maxUnavailable và rollout strategy.
- Pod/instance nào thuộc release nào.
- Readiness/liveness/startup probe transitions.
- PDB, scheduling, resource pressure và eviction.
- Traffic distribution tới từng version.
- Thời điểm version cũ ngừng nhận traffic.

Nếu lỗi bắt đầu khi tỷ lệ instance mới tăng, kiểm tra tương thích giữa old/new, shared database/cache/session và dependency. Nếu Pod Ready nhưng lỗi 5xx, readiness có thể chưa phản ánh khả năng phục vụ thực.

### 6.3. Blue-Green

Hai nhóm chạy song song, thường cùng dùng database hoặc dependency. Timeline cần ghi:

- Blue/Green release identity và capacity.
- Thời điểm Green provision/bootstrapping/warm-up hoàn tất.
- Health/synthetic checks trước khi nhận traffic.
- Traffic weight trước/sau từng lần cutover.
- Sticky session, long-lived connection và drain.
- Database/schema/cache/event writes trong thời gian coexistence.
- Thời điểm Blue bị scale down hoặc retire.

Nếu rollback thất bại, kiểm tra Blue còn warm và đủ capacity không; schema hoặc dữ liệu do Green tạo có tương thích với code Blue không; connection/session đã drain hay chưa.

### 6.4. Canary

Canary chuyển một phần traffic sang candidate trước khi mở rộng. Timeline cần ghi:

- Weight và request count thực tế theo version.
- Sample size và thời gian quan sát ở mỗi step.
- Baseline, candidate metrics và guardrail.
- Pause/HOLD/ABORT/Promotion events.
- Cohort/tenant/region hoặc route nhận candidate.
- Event producer có phát payload mới ra toàn bộ downstream không.

Nếu canary không phát hiện lỗi, kiểm tra sample có đủ đại diện không, traffic có thực sự tới candidate không, metric có bị gộp với stable không và lỗi có chỉ xuất hiện dưới tải hoặc business flow nhất định không.

## 7. Bảo toàn evidence trong lúc xử lý

Ổn định dịch vụ là ưu tiên, nhưng một số evidence có thể biến mất sau restart, scale down hoặc rollback. Nếu có thể, capture trước thao tác mà không trì hoãn containment:

- Release ID, image digest, config revision và deployment controller state.
- Replica/instance list cùng version và zone.
- Traffic weights, backend target health và connection state.
- Logs, traces, alert payload và metric query window.
- Database migration/schema version và connection metrics.
- Queue backlog, consumer offset/checkpoint, retry và DLQ.
- Audit event cho thao tác manual/automated.
- Snapshot hoặc diff của resource khi phù hợp.

Không chụp/ghi secret hoặc dữ liệu khách hàng không cần thiết. Dùng reference tới kho evidence có phân quyền và giữ raw data theo policy.

### 7.1. Evidence bundle

Một incident bundle nên có:

~~~text
incident/
  incident-record.md
  timeline.csv
  change-and-approval.json
  deployment-metadata.json
  rollout-events.json
  traffic-before-after.json
  metric-queries.md
  trace-and-log-references.md
  database-and-queue-state.md
  audit-event-references.md
  recovery-verification.md
~~~

Đây là cấu trúc gợi ý. Lưu file trong hệ thống incident/evidence được tổ chức phê duyệt; không tự tạo nơi lưu mới chứa dữ liệu nhạy cảm.

## 8. Từ timeline tới giả thuyết nguyên nhân

Sau khi dựng timeline, viết các giả thuyết có thể kiểm chứng. Mỗi giả thuyết cần nêu:

1. **Claim:** điều gì được cho là đã xảy ra.
2. **Evidence:** log, metric, trace, audit hoặc state nào ủng hộ.
3. **Counter-evidence:** dữ liệu nào có thể bác bỏ.
4. **Test:** truy vấn hoặc thử nghiệm nào phân biệt giả thuyết với giả thuyết khác.
5. **Conclusion:** confirmed, rejected hoặc unresolved.

Ví dụ:

| Giả thuyết | Evidence cần tìm | Cách bác bỏ |
| --- | --- | --- |
| Candidate làm cạn DB connections | Connection count tăng theo candidate request; pool wait tăng | Connection count không đổi và lỗi xuất hiện trước candidate traffic |
| Readiness probe quá nông | Pod Ready nhưng dependency call thất bại | Probe đã xác minh dependency và synthetic test vẫn pass |
| Canary sample không đại diện | Candidate chỉ nhận request GET nhẹ | Traffic mix candidate giống production và lỗi vẫn không tái hiện |
| Migration phá compatibility | Code cũ lỗi sau khi schema thay đổi | Schema trước/sau tương thích và lỗi xuất hiện trước migration |
| Load balancer giữ target cũ | Traffic vẫn tới Blue sau cutover | Access logs xác nhận toàn bộ request mới tới Green |

Không chọn giả thuyết chỉ vì nó phù hợp với câu chuyện ban đầu. Giữ các giả thuyết cạnh tranh cho tới khi evidence phân biệt được chúng.

## 9. Phân tích nguyên nhân: 5 Whys, fishbone và causal graph

### 9.1. 5 Whys

5 Whys giúp đi từ triệu chứng tới điều kiện hệ thống sâu hơn. Không cần đúng năm câu hỏi; dừng khi đã tìm được cơ chế có thể kiểm soát và có bằng chứng.

Ví dụ:

1. Vì sao request bị timeout? Vì candidate chờ DB connection quá lâu.
2. Vì sao pool hết connection? Vì mỗi instance candidate mở pool lớn hơn cấu hình production.
3. Vì sao cấu hình lớn được đưa vào release? Vì chart value mới không được kiểm tra với max replica count.
4. Vì sao CI không phát hiện? Vì test chỉ chạy một instance và dataset nhỏ.
5. Vì sao canary không dừng sớm? Vì gate theo dõi CPU và 5xx service-wide, không theo dõi DB pool wait theo release.

Kết luận có thể là nhiều kiểm soát cùng thiếu: capacity model, test topology và canary signal. Không kết luận “người triển khai quên kiểm tra” nếu quy trình không cung cấp bằng chứng hoặc guardrail cần thiết.

### 9.2. Fishbone / Ishikawa

Nhóm nguyên nhân theo các nhánh:

- **Code:** logic, dependency version, concurrency, timeout.
- **Configuration:** env var, resource limits, pool size, feature flag.
- **Data:** schema, migration, cache/session format, event contract.
- **Infrastructure:** capacity, network, DNS, load balancer, quota.
- **Deployment process:** sequencing, rollout policy, approval, health gate.
- **Observability:** metric aggregation, sampling, alert delay, missing labels.
- **People/coordination:** ownership, handoff, runbook, incident communication.

Fishbone dùng để mở rộng phạm vi tìm kiếm, không tự chứng minh nhánh nào là root cause.

### 9.3. Causal graph

Vẽ quan hệ nhân quả giúp tránh gán mọi sự kiện nối tiếp thành nguyên nhân:

~~~mermaid
flowchart TD
    A[Candidate config increases DB pool per instance] --> B[Aggregate DB connections exceed safe capacity]
    B --> C[Connection wait and request timeout rise]
    C --> D[5xx and p95 breach]
    E[Canary gate lacks per-version DB saturation] --> F[Promotion continues]
    F --> G[More traffic reaches candidate]
    G --> B
    H[Stable group retained] --> I[Rollback can restore service]
~~~

Trong ví dụ, cấu hình pool là cơ chế gây quá tải; thiếu metric per-version làm tăng blast radius; giữ stable capacity giúp recovery. Cần kiểm tra từng cạnh bằng evidence, không chỉ dựa vào sơ đồ.

## 10. Đánh giá kiểm soát đã hoạt động ra sao

Điều tra không dừng ở câu hỏi “có lỗi gì trong code?”. Hãy kiểm tra các lớp phòng vệ:

| Lớp kiểm soát | Câu hỏi điều tra |
| --- | --- |
| Pre-deploy validation | Có test đúng artifact, config và migration không? |
| Approval | Approval có gắn với digest, environment và scope thật không? |
| Capacity | Có đủ headroom/quota cho rollout strategy không? |
| Readiness | Probe phản ánh khả năng nhận traffic thật không? |
| Traffic control | Có thể pause, shift và rollback độc lập không? |
| Observability | Metric/log/trace phân biệt release và cohort không? |
| Compatibility | Old/new code có cùng đọc/ghi schema và event không? |
| Rollback | Target cũ còn healthy, đủ capacity và dữ liệu tương thích không? |
| Access control | Ai có thể thay đổi runtime ngoài pipeline? |
| Recovery verification | Có xác nhận business flow sau rollback không? |

Một kiểm soát có thể tồn tại trên giấy nhưng không hiệu quả trong incident. Ghi rõ policy được cấu hình, có chạy, có tạo tín hiệu và có tác động tới quyết định hay không.

## 11. Các mẫu nguyên nhân thường gặp theo deployment strategy

### 11.1. Recreate

| Dấu hiệu | Hướng điều tra |
| --- | --- |
| Downtime dài hơn dự kiến | Provision time, image pull, startup, migration và target registration |
| Không có healthy endpoint | Trình tự stop/start, readiness và load balancer health |
| Rollback chậm | Image cũ, quota, bootstrap, database compatibility |
| Service lên nhưng request lỗi | Config/dependency drift và smoke test |

### 11.2. Rolling Update

| Dấu hiệu | Hướng điều tra |
| --- | --- |
| Lỗi tăng khi rollout đạt một tỷ lệ nhất định | Version skew, shared data và dependency compatibility |
| Capacity tụt trong rollout | maxUnavailable, maxSurge, PDB và scheduling |
| Pod Ready nhưng request lỗi | Readiness probe và dependency health |
| Rollout treo | Image pull, startup, probe, quota hoặc unavailable replicas |

### 11.3. Blue-Green

| Dấu hiệu | Hướng điều tra |
| --- | --- |
| Green healthy nhưng lỗi sau cutover | Traffic mix, config, dependency và data compatibility |
| Rollback về Blue vẫn lỗi | Schema/data write mới, session/cache, connection và capacity |
| Traffic không đúng weight | Sticky session, connection reuse, DNS cache hoặc listener rule |
| Chi phí tăng bất thường | Overlap duration, autoscaling và nhóm standby chưa retire |

### 11.4. Canary

| Dấu hiệu | Hướng điều tra |
| --- | --- |
| Canary pass nhưng lỗi khi 100% | Sample size, workload mix, saturation và nonlinear capacity |
| Metric không phản ánh candidate | Thiếu release label hoặc service-wide aggregation che lỗi |
| Candidate không nhận đủ traffic | Routing rule, cohort selection, sticky session |
| Event downstream lỗi dù HTTP canary pass | Producer event không được canary độc lập hoặc schema consumer không tương thích |

## 12. Phân biệt nguyên nhân kỹ thuật với yếu tố góp phần

Một phân tích cân bằng cần nói rõ:

- Cơ chế kỹ thuật trực tiếp tạo lỗi.
- Vì sao thay đổi đó lọt qua validation.
- Vì sao rollout cho phép lỗi lan rộng.
- Vì sao monitoring không phát hiện hoặc cảnh báo chậm.
- Vì sao rollback mất thời gian hoặc không an toàn.
- Yếu tố nào làm tác động lớn hơn nhưng không trực tiếp tạo lỗi.

Ví dụ: schema migration xóa cột cũ làm phiên bản Blue không đọc được dữ liệu sau khi Green rollback. Root cause của rollback failure là migration phá compatibility trong rollback window. Việc thiếu integration test old code/new schema và thiếu migration gate là contributing factors. Người chạy migration là actor trong timeline, không phải lời giải thích đầy đủ.

## 13. Đánh giá blast radius và mức độ ảnh hưởng

Ghi nhận phạm vi theo dữ liệu:

- Thời gian bắt đầu/kết thúc ảnh hưởng.
- Số request, user, tenant hoặc transaction bị ảnh hưởng.
- Region, zone, cluster, namespace và service.
- Release ID, version, image digest và config revision.
- Tỷ lệ traffic vào candidate theo thời gian.
- Số lỗi, timeout, retry, duplicate hoặc message backlog.
- Dữ liệu sai/mất, side effect và transaction cần đối soát.
- SLO/SLI bị vi phạm và thời gian phục hồi.

Phân biệt thời gian phát sinh lỗi, thời gian phát hiện, thời gian tuyên bố incident và thời gian phục hồi. Các khoảng này giúp đánh giá detection latency và recovery latency.

### 13.1. Ví dụ chỉ số incident

| Chỉ số | Cách tính/ý nghĩa |
| --- | --- |
| Time to Detect | Từ lỗi đầu tiên có bằng chứng tới alert/nhận biết |
| Time to Acknowledge | Từ alert tới người chịu trách nhiệm xác nhận |
| Time to Mitigate | Từ khi bắt đầu ảnh hưởng tới khi tác động được chặn |
| Time to Recover | Tới khi service và business flow trở lại mức chấp nhận |
| Change Failure Rate | Tỷ lệ change dẫn tới degradation/incident/rollback theo định nghĩa tổ chức |
| Rollback Duration | Thời gian từ quyết định tới khi rollback được xác minh |

Định nghĩa các chỉ số nhất quán trước khi so sánh giữa service hoặc release.

## 14. Phân tích tương thích dữ liệu và rollback

Rollback application không tự hoàn tác database, queue, cache hoặc side effect bên ngoài. Khi điều tra, cần xác định:

- Migration đã chạy trước hay sau thời điểm code mới nhận traffic?
- Schema mới có giữ tương thích với code cũ không?
- Code mới đã ghi field/event/cache format mà code cũ không hiểu chưa?
- Queue có event do producer mới phát không?
- Có message đang in-flight hoặc retry không?
- Payment, email, shipment hoặc external API đã tạo side effect nào?
- Có cần replay, compensation hoặc roll-forward không?

### 14.1. Expand-contract

Một migration an toàn cho rollout thường chia:

1. Expand schema theo hướng additive.
2. Deploy code đọc/ghi tương thích cả cấu trúc cũ và mới.
3. Backfill có checkpoint và kiểm tra.
4. Chuyển read path khi dữ liệu đã sẵn sàng.
5. Ngừng old writes sau khi không còn code cũ.
6. Contract/xóa cấu trúc cũ khi rollback window đã đóng.

Nếu contract step đã chạy trước khi xác minh compatibility, rollback về code cũ có thể làm sự cố nặng hơn. Đừng chạy down migration phá hủy chỉ để khớp binary cũ.

### 14.2. Event và background job

Ghi event ID, producer release, schema version, consumer version, attempt, checkpoint, DLQ và side-effect reference. Không replay hàng loạt trước khi kiểm tra idempotency và business state. Event đã thành công có thể đã tạo side effect dù invocation sau đó timeout.

## 15. Chuyển kết luận thành biện pháp ngăn tái diễn

Mỗi action item cần:

- **Finding:** phát hiện cụ thể dựa trên evidence.
- **Action:** thay đổi sẽ thực hiện.
- **Owner:** cá nhân/đội chịu trách nhiệm.
- **Due date:** thời hạn.
- **Priority:** ưu tiên theo risk và impact.
- **Verification:** cách chứng minh action hoạt động.
- **Status:** open, in progress, blocked hoặc done.
- **Link:** PR, ticket, test, dashboard hoặc policy.

Action tốt thay đổi một cơ chế, kiểm soát hoặc khả năng phát hiện. Ví dụ:

| Finding | Action cụ thể | Verification |
| --- | --- | --- |
| Canary chỉ đo service-wide 5xx | Thêm error/latency/DB saturation theo release ID | Fault injection trên candidate làm gate HOLD/ABORT |
| Readiness chỉ kiểm tra process | Thêm synthetic dependency check có timeout giới hạn | Dependency test failure khiến target không Ready |
| Rollback mất capacity | Giữ stable capacity tối thiểu trong rollback window | Diễn tập rollback dưới tải đạt RTO |
| Migration xóa cột sớm | Thêm compatibility check và trì hoãn contract migration | Old binary test pass trên schema mới |
| Không biết ai đổi traffic | Gắn actor, deployment ID và before/after weight vào audit | Mọi traffic shift có audit event truy vấn được |

### 15.1. Ưu tiên theo thứ bậc kiểm soát

Ưu tiên:

1. Loại bỏ điều kiện gây lỗi nếu có thể.
2. Thiết kế hệ thống chịu lỗi và giới hạn blast radius.
3. Tự động chặn release khi điều kiện không đạt.
4. Cải thiện phát hiện và cảnh báo.
5. Cải thiện runbook, đào tạo và phối hợp.

Đào tạo và nhắc nhở có ích nhưng không thay thế guardrail kỹ thuật có thể tự kiểm tra.

### 15.2. Action item cần tránh

Các mục như “cẩn thận hơn”, “monitor kỹ hơn”, “review tốt hơn” không đủ cụ thể. Chuyển chúng thành:

- Metric/query nào sẽ được thêm?
- Gate nào sẽ chặn rollout?
- Owner nào cập nhật policy?
- Test nào tái hiện điều kiện lỗi?
- Bằng chứng nào xác nhận thay đổi đã có hiệu lực?

## 16. Đo hiệu quả của corrective actions

Action chỉ được đóng khi có bằng chứng kiểm tra, không phải khi PR merge hoặc ticket chuyển Done.

Ví dụ:

- Chạy test candidate với DB connection limit thấp và xác nhận rollout gate dừng.
- Diễn tập rollback Blue-Green khi Green đã ghi dữ liệu mới.
- Kiểm tra alert phát hiện canary error trong thời gian mục tiêu.
- Xác minh manual traffic change tạo audit event có actor và deployment ID.
- Chạy old consumer/new provider contract test trong CI.
- Đo thời gian phục hồi sau khi giữ stable capacity.

Phân biệt:

- **Implementation complete:** thay đổi đã được đưa vào hệ thống.
- **Control verified:** test hoặc diễn tập chứng minh kiểm soát hoạt động.
- **Outcome effective:** qua một khoảng vận hành đủ đại diện, rủi ro hoặc metric đã cải thiện.

Một action có thể được triển khai nhưng chưa hiệu quả. Giữ trạng thái theo dõi nếu chưa có đủ bằng chứng.

## 17. Viết postmortem blameless

Postmortem tập trung vào hệ thống, điều kiện và quyết định trong bối cảnh lúc đó. Tránh quy lỗi cá nhân bằng cách hỏi:

- Người thực hiện có thông tin và công cụ gì tại thời điểm đó?
- Hệ thống cho phép hoặc khuyến khích hành động nào?
- Guardrail nào tồn tại và vì sao không chặn?
- Tín hiệu nào có sẵn, tín hiệu nào thiếu hoặc bị che khuất?
- Quy trình có hỗ trợ quyết định đúng trong áp lực incident không?

Blameless không có nghĩa bỏ qua trách nhiệm. Vẫn ghi actor và action chính xác trong timeline; phân tích hành động cùng bối cảnh, quyền hạn, thông tin và thiết kế hệ thống.

Postmortem nên được chia sẻ với các đội có dependency liên quan. Mục tiêu là giảm khả năng tái diễn và rút ngắn thời gian phát hiện/phục hồi, không phải tạo danh sách lỗi của một cá nhân.

## 18. Mẫu postmortem

~~~markdown
# Incident: [service] - [short impact]

## Summary
- Incident ID:
- Start / end (UTC):
- Severity:
- Services and environments:
- Customer/business impact:

## Detection and response
- Detection source:
- Time to detect:
- Time to mitigate:
- Time to recover:
- Incident commander:

## Deployment context
- Change / PR:
- Commit SHA:
- Artifact digest:
- Release IDs:
- Strategy: Recreate / Rolling / Blue-Green / Canary
- Traffic and capacity changes:
- Database/config revisions:

## Timeline
| UTC | Event | Source | Actor | Evidence |
| --- | --- | --- | --- | --- |

## Root cause and contributing factors
- Confirmed mechanism:
- Supporting evidence:
- Counter-evidence considered:
- Contributing factors:
- Detection/recovery gaps:

## Recovery and data integrity
- Mitigation / rollback:
- Data and event reconciliation:
- Business verification:

## Corrective actions
| Action | Owner | Priority | Due date | Verification | Status |
| --- | --- | --- | --- | --- | --- |

## What went well / what was difficult

## Follow-up review date
~~~

Mẫu này là khung làm việc. Bỏ mục không liên quan hoặc thêm chi tiết cần thiết, nhưng không bỏ phần impact, timeline, evidence, root cause và corrective actions.

## 19. Runbook dựng timeline và RCA cho deployment incident

### Khi incident đang diễn ra

1. Ghi incident ID, severity, service và incident commander.
2. Xác nhận symptom và phạm vi ảnh hưởng bằng SLI/business signal.
3. Dừng promotion nếu release vẫn đang mở rộng.
4. Capture release ID, artifact digest, config, traffic weights và health state.
5. Chọn containment/rollback theo data compatibility và runbook.
6. Ghi từng quyết định, actor, timestamp, scope và outcome.
7. Xác minh business flow sau recovery.

### Sau khi ổn định

1. Thu thập raw evidence từ CI/CD, cloud/Kubernetes, LB, app, DB và queue.
2. Chuẩn hóa timeline theo UTC, giữ source và confidence.
3. Xác định first bad event, first user impact, detection và mitigation.
4. Lập các giả thuyết cạnh tranh và tìm counter-evidence.
5. Xác nhận root cause, contributing factors và detection/recovery gaps.
6. Kiểm tra compatibility, side effects và data integrity.
7. Viết postmortem blameless.
8. Tạo action items có owner, due date và verification.
9. Theo dõi tới khi control được kiểm chứng.

### Khi evidence thiếu

Ghi rõ nguồn nào không có, retention đã hết hay correlation ID không được truyền. Không tự suy diễn timestamp hoặc actor. Tạo action để cải thiện telemetry/audit nếu thiếu evidence làm chậm điều tra.

## 20. Bài thực hành: điều tra sự cố Canary gây lỗi database

**Bối cảnh:** Orders API đang chạy v2.7.4. Release v2.8.0 được triển khai bằng Canary: 5%, 25%, 50%, 100%. Ở mức 25%, p95 và 5xx tăng; database connection wait cũng tăng. Đội vận hành pause promotion và chuyển traffic về stable. Database migration additive đã chạy trước release.

### Phần A – Dựng timeline

1. Thu thập PR approval, commit SHA, artifact digest và deployment ID.
2. Lấy thời điểm canary bắt đầu và từng traffic step.
3. Lấy request count/error/latency theo release ID.
4. Lấy database connection count, pool wait và query latency.
5. Ghi alert, pause, rollback và business verification.

**Kết quả cần ghi:** timeline có UTC, source, actor và evidence link.

### Phần B – Kiểm tra giả thuyết

1. Giả thuyết candidate tăng connection pool trên mỗi instance.
2. So sánh config v2.7.4 và v2.8.0.
3. Kiểm tra số instance tối đa và tổng connection budget.
4. So sánh candidate request với stable request qua trace.
5. Kiểm tra readiness/canary gate có metric DB saturation theo version không.
6. Tìm counter-evidence trước khi kết luận.

**Kết quả cần ghi:** root cause, contributing factors và detection gap có bằng chứng.

### Phần C – Kiểm tra recovery và data compatibility

1. Xác minh traffic đã về stable và candidate không còn nhận request mới.
2. Kiểm tra migration additive có giữ schema cũ không.
3. Kiểm tra event/job đã phát hoặc side effect trong thời gian canary.
4. Xác minh order/payment/shipment state và backlog.
5. Ghi các thao tác compensation/reconciliation nếu có.

**Kết quả cần ghi:** recovery verification và data disposition.

### Phần D – Tạo prevention actions

1. Đề xuất giới hạn connection pool theo tổng replica capacity.
2. Thêm metric DB pool wait/saturation theo release ID vào canary gate.
3. Thêm load test với topology gần production.
4. Thêm regression test cho config và rollout capacity.
5. Diễn tập rollback sau migration additive.
6. Gán owner, priority, due date và verification cho từng action.

**Tiêu chí hoàn thành:** người học dựng được timeline có nguồn; phân biệt symptom, trigger, root cause và contributing factor; chứng minh cơ chế lỗi; xác minh rollback/data compatibility; và tạo action items có thể kiểm chứng.

## 21. Checklist timeline, RCA và prevention

### Timeline và evidence

- [ ] Incident ID, severity, service và environment đã rõ.
- [ ] Timestamp dùng UTC và có source.
- [ ] Event time được phân biệt với ingestion time.
- [ ] Có PR/commit, artifact digest, deployment ID và release ID.
- [ ] Có traffic, health, metrics, traces và audit events.
- [ ] Ghi rõ actor, quyết định, scope và outcome.
- [ ] Raw evidence được giữ nguyên và có reference.

### Root cause analysis

- [ ] Symptom, trigger, root cause và contributing factor được phân biệt.
- [ ] Có giả thuyết và evidence ủng hộ/bác bỏ.
- [ ] Kiểm tra các lớp validation, approval, capacity, health, routing và observability.
- [ ] Phân tích strategy-specific failure mode.
- [ ] Kiểm tra database, cache, event, queue và external side effects.
- [ ] Root cause mô tả cơ chế, không đổ lỗi cá nhân.

### Recovery và prevention

- [ ] Rollback/containment có evidence trước/sau.
- [ ] Business flow và data integrity được xác minh.
- [ ] Action có owner, priority, due date và verification.
- [ ] Action thay đổi guardrail/detection/recovery, không chỉ nhắc nhở.
- [ ] Control được kiểm thử hoặc diễn tập.
- [ ] Outcome được theo dõi sau khi triển khai action.
- [ ] Postmortem được chia sẻ và có follow-up review.

**Ghi nhớ:** timeline cho biết điều gì xảy ra và theo thứ tự nào; RCA giải thích cơ chế bằng bằng chứng; corrective actions thay đổi hệ thống để giảm xác suất hoặc mức độ ảnh hưởng của sự cố tiếp theo. Ghi cả rollout, traffic, health, data compatibility và rollback, rồi chỉ đóng action khi kiểm soát đã được xác minh.
