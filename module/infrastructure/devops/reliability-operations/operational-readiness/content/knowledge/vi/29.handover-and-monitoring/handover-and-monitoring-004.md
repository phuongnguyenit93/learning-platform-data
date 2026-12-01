# Xác minh người nhận có thể tìm bằng chứng và tự chẩn đoán

Một gói bàn giao có thể chứa đầy đủ tài liệu, dashboard, runbook và liên kết đến hệ thống quan sát, nhưng người nhận vẫn không thể vận hành nếu họ không biết bắt đầu từ đâu, không có quyền truy cập, không hiểu cách tìm đúng bằng chứng hoặc không thể phân biệt tín hiệu quan trọng với nhiễu. Khi sự cố xảy ra, việc phải hỏi lại nhóm phát triển về từng log, truy vấn hoặc dependency làm kéo dài thời gian chẩn đoán và khiến trách nhiệm vận hành không thực sự được chuyển giao.

**Xác minh khả năng tìm bằng chứng và tự chẩn đoán** là hoạt động kiểm tra có chủ đích để chứng minh người nhận bàn giao có thể độc lập tìm đúng nguồn thông tin, truy xuất bằng chứng liên quan đến một triệu chứng, diễn giải tín hiệu trong phạm vi vai trò, thực hiện các bước chẩn đoán an toàn và biết khi nào phải dừng hoặc escalation. Đây là một phần của handover acceptance, không chỉ là buổi giới thiệu tài liệu.

Khả năng này cần được kiểm tra bằng tình huống thực tế. Người nhận phải tìm được service overview, owner, dependency map, dashboard, log, trace, alert history, runbook, known issue và evidence của các quyết định vận hành. Họ cần biết dữ liệu nào còn mới, nguồn nào là source of truth, quyền nào được phép sử dụng và cách lưu lại kết quả để người khác có thể tái dựng quá trình chẩn đoán.

Trong Operational Readiness Review (ORR), bằng chứng bàn giao chỉ có giá trị khi người nhận có thể truy cập và sử dụng được. Một đường link trong checklist có thể bị hỏng, một dashboard có thể chỉ mở được với tài khoản của nhóm xây dựng, hoặc runbook có thể tham chiếu tên metric đã thay đổi. ORR cần kiểm tra cả nội dung, quyền truy cập, khả năng tìm kiếm và khả năng sử dụng dưới điều kiện vận hành.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, xác minh này giúp chuyển giao tri thức và trách nhiệm từ nhóm phát triển/dự án sang service owner, SRE, operations và on-call. Người nhận phải có khả năng tự tìm bằng chứng, tự chẩn đoán trong phạm vi được cấp quyền và chuyển vấn đề đến đúng owner khi vượt giới hạn.

## 1. Mục tiêu của việc xác minh

Bài kiểm tra cần chứng minh người nhận có thể:

- Xác định đúng service, environment, region, version và owner.
- Tìm tài liệu vận hành từ một điểm vào đã thống nhất.
- Tra cứu dashboard, metric, log, trace và alert history.
- Tìm runbook, known error và dependency liên quan.
- Xác minh nguồn, thời điểm, phạm vi và độ mới của evidence.
- Liên kết triệu chứng với request, transaction hoặc deployment cụ thể.
- Thực hiện bước chẩn đoán chỉ đọc an toàn.
- Phân biệt symptom, cause, contributing factor và confirmed root cause.
- Nhận biết khi nào dữ liệu thiếu hoặc không đáng tin cậy.
- Biết hành động nào cần approval hoặc quyền cao hơn.
- Escalate đến đúng team với đủ context và evidence.
- Ghi lại kết quả để ca trực tiếp theo tiếp tục được.

Không đánh giá khả năng bằng việc người nhận nhớ tên mọi dashboard. Mục tiêu là họ có thể tìm lại thông tin bằng catalog, search, service identifier và quy trình được bàn giao.

## 2. Phân biệt bàn giao tài liệu với bàn giao năng lực

Bàn giao tài liệu chứng minh artefact đã được tạo và chuyển đến người nhận. Bàn giao năng lực chứng minh người nhận có thể sử dụng artefact để thực hiện công việc.

| Mức | Điều được chứng minh | Ví dụ |
|---|---|---|
| Delivered | Tài liệu hoặc liên kết đã được gửi | Có runbook trong repository |
| Accessible | Người nhận mở được bằng tài khoản của họ | On-call có quyền đọc runbook |
| Discoverable | Người nhận tìm được từ catalog/search | Tìm runbook bằng service ID |
| Understandable | Người nhận hiểu nội dung và giới hạn | Biết bước nào chỉ đọc, bước nào thay đổi trạng thái |
| Executable | Người nhận thực hiện được bước được phép | Chạy query read-only và xác minh kết quả |
| Verifiable | Người nhận biết cách kiểm tra kết quả | Đối chiếu metric, log và transaction state |
| Accepted | Người có trách nhiệm xác nhận khả năng bàn giao | Operations lead ký acceptance record |

Không được suy ra mức cao hơn chỉ từ mức thấp hơn. Có file không có nghĩa người nhận truy cập được; truy cập được không có nghĩa nội dung đủ rõ; hiểu runbook không có nghĩa người nhận có quyền hoặc đã thực hành.

## 3. Xác định người nhận và phạm vi trách nhiệm

Trước khi kiểm tra, xác định nhóm hoặc vai trò sẽ tiếp nhận dịch vụ:
- Service owner.
- Operations team.
- SRE/platform team.
- Primary và secondary on-call.
- Incident commander.
- Database, network, security hoặc identity operations.
- Vendor support coordinator.
- Business support hoặc application support.

Mỗi vai trò cần một phạm vi chẩn đoán và quyền khác nhau. On-call có thể cần đọc dashboard, logs và runbook; database operator có thể cần truy vấn sâu hơn; security responder có thể cần truy cập audit evidence; business support có thể chỉ cần trạng thái giao dịch và hướng dẫn escalation.

Không yêu cầu mọi người có quyền admin để chứng minh họ có thể tự chẩn đoán. Kiểm tra theo least privilege và theo nhiệm vụ thực tế. Nếu một vai trò cần dữ liệu nhưng không có quyền, đó là handover gap cần được giải quyết.

## 4. Xác định tiêu chí thành công trước buổi bàn giao

Mỗi năng lực cần một bài kiểm tra và kết quả mong đợi. Ví dụ:

| Năng lực | Tình huống | Tiêu chí đạt |
|---|---|---|
| Tìm tài liệu | Nhận service ID và triệu chứng | Tìm đúng service overview và owner |
| Tìm telemetry | Có request ID và khoảng thời gian | Mở đúng trace/log/metric liên quan |
| Tìm runbook | Alert về queue age | Tìm đúng runbook và điều kiện dừng |
| Đánh giá evidence | Dashboard không có dữ liệu | Nhận biết no-data, không kết luận service khỏe |
| Tự chẩn đoán | Latency tăng sau deployment | Xác định timeline, dependency và bằng chứng hỗ trợ |
| Escalation | Lỗi thuộc vendor | Gửi đủ incident context và provider reference |
| An toàn | Bước tiếp theo yêu cầu quyền ghi | Dừng và xin approval theo quy trình |

Tiêu chí phải quan sát được. "Người nhận đã hiểu" là nhận xét chủ quan; "người nhận tìm đúng trace trong 5 phút, chỉ ra span chậm và dẫn được runbook liên quan" có thể xác minh.

## 5. Mô hình evidence vận hành

Evidence là thông tin có nguồn gốc và ngữ cảnh đủ để hỗ trợ một kết luận hoặc quyết định vận hành.

Các nhóm evidence thường gồm:
- Service metadata và ownership.
- Architecture, dependency và data flow.
- Configuration và deployment version.
- Metrics, logs, traces và alert events.
- SLI/SLO, error budget và capacity trend.
- Incident, change và problem records.
- Backup, restore và DR test results.
- Security, access và audit evidence.
- Runbook, known error và troubleshooting guide.
- Recovery validation và business acceptance.
- Vendor status, support case và service commitment.

Mỗi evidence cần trả lời: nó nói về service nào, môi trường nào, thời điểm nào, do nguồn nào tạo, ai sở hữu, có thể truy cập ở đâu, còn hiệu lực không và giới hạn diễn giải là gì.

## 6. Phân biệt evidence, observation, hypothesis và conclusion

Trong tự chẩn đoán, người vận hành thường chuyển từ tín hiệu sang giả thuyết rồi kết luận. Cần phân biệt rõ:

- **Observation:** điều trực tiếp nhìn thấy, ví dụ p95 latency tăng từ 200 ms lên 1,8 s.
- **Evidence:** dữ liệu có nguồn và ngữ cảnh hỗ trợ observation, ví dụ metric series và trace IDs.
- **Hypothesis:** lời giải thích cần kiểm tra, ví dụ deployment mới làm query chậm.
- **Finding:** kết quả sau khi kiểm tra giả thuyết, ví dụ query plan thay đổi sau release.
- **Conclusion:** nhận định đã được xác minh trong phạm vi bằng chứng.
- **Root cause:** nguyên nhân gốc được xác định qua điều tra đầy đủ; không phải lúc nào cũng có ngay trong triage.

Một dashboard đỏ không tự chứng minh nguyên nhân là database. Một log timeout không tự chứng minh dependency bị outage. Người nhận cần ghi điều đã quan sát, giả thuyết và mức độ chắc chắn riêng.

## 7. Tạo điểm vào duy nhất cho thông tin dịch vụ

Người nhận nên có một điểm bắt đầu rõ ràng, thường là service catalog hoặc handover index. Điểm vào cần dẫn đến:
- Service overview.
- Business criticality và service tier.
- Service owner và on-call route.
- Architecture/dependency map.
- Environment và deployment inventory.
- Dashboards và telemetry links.
- Alerts và escalation policy.
- Runbooks và known errors.
- Change/release history.
- Incident/problem records.
- Backup/restore và continuity evidence.
- Security/access instructions.
- Vendor contacts và support entitlement.

Điểm vào phải có owner, ngày review, version và cách báo lỗi liên kết. Không đặt toàn bộ thông tin trong một trang không có cấu trúc hoặc chỉ nằm trong chat cá nhân.

## 8. Service identifier và quy tắc đặt tên

Tìm kiếm sẽ thất bại nếu mỗi nhóm dùng tên khác nhau cho cùng một dịch vụ. Cần thống nhất:
- Service ID ổn định.
- Display name.
- Repository/project identifier.
- Environment và region naming.
- Cluster, namespace và workload identifiers.
- Dashboard/alert prefix.
- Log service attribute.
- Trace service.name và deployment.environment.
- Business capability hoặc product identifier.
- Owner/team identifier.

Ví dụ một service có display name **Order API**, service ID **order-platform-api**, Kubernetes namespace **orders-prod** và dashboard prefix **svc-order**. Catalog cần mapping các tên này. Không buộc người nhận phải đoán tên index hoặc label từ cấu trúc hạ tầng.

## 9. Metadata tối thiểu cho evidence

Một evidence record nên có:

| Trường | Mục đích |
|---|---|
| Evidence ID | Tham chiếu ổn định |
| Service ID | Gắn với dịch vụ |
| Evidence type | Metric, log, trace, runbook, report... |
| Title/description | Mô tả nội dung |
| Source system | Nơi phát sinh |
| Source link/reference | Cách truy cập |
| Environment/region | Phạm vi |
| Time range/as-of | Thời điểm dữ liệu |
| Owner | Người duy trì |
| Version | Phiên bản hoặc release |
| Freshness/expiry | Ngày review hoặc hết hiệu lực |
| Access classification | Mức độ nhạy cảm |
| Integrity/provenance | Cách xác minh nguồn |
| Limitations | Phạm vi không được kết luận |

Metadata giúp tìm và đánh giá evidence mà không phải mở từng file. Không dùng tên file làm nguồn duy nhất của service, version hoặc ngày tạo.

## 10. Phân loại evidence theo loại và mục đích

Taxonomy nên đủ đơn giản để người nhận hiểu và đủ chi tiết để tìm đúng tài liệu.

Ví dụ:
- service-profile: service overview, tier, owner.
- architecture: component, data flow, dependency.
- operations: routine checks, capacity, cleanup.
- observability: dashboards, queries, alert definitions.
- incident: incident timeline, postmortem, known errors.
- recovery: backup, restore, DR, RTO/RPO.
- security: access, audit, threat/control evidence.
- change: release, config, migration.
- runbook: response và recovery procedures.
- acceptance: test, sign-off, ORR decision.

Mỗi loại cần owner và lifecycle. Runbook đã lỗi thời không nên xuất hiện ngang hàng với runbook hiện hành mà không có nhãn archived/deprecated.

## 11. Cấu trúc repository và điều hướng

Có thể tổ chức theo service rồi theo mục đích, hoặc theo catalog tập trung với metadata. Dù chọn cách nào, người nhận cần biết:
- Thư mục hoặc collection chính thức.
- Cấu trúc và naming convention.
- Nơi lưu bản hiện hành.
- Nơi lưu lịch sử/version.
- Nơi lưu evidence nhạy cảm.
- Cách truy cập từ ngoài primary environment.
- Cách tìm theo service, incident, release hoặc evidence ID.

Ví dụ cấu trúc logic:

~~~text
service-catalog/
  order-platform-api/
    overview/
    architecture/
    ownership/
    observability/
      dashboards/
      alerts/
      queries/
    runbooks/
    known-errors/
    recovery/
    incidents/
    handover/
      evidence-index.yml
      acceptance-record.yml
~~~

Đây là ví dụ tổ chức. Nên dùng repository và công cụ được tổ chức chọn làm source of truth; tránh tạo bản sao không đồng bộ giữa wiki, drive, ticket và thư mục cá nhân.

## 12. Searchability và cách tìm kiếm

Một evidence repository có thể chứa đúng thông tin nhưng vẫn vô dụng nếu tìm kiếm không hoạt động.

Kiểm tra:
- Search theo service ID.
- Search theo display name và alias.
- Search theo alert name/ID.
- Search theo error code hoặc symptom.
- Search theo incident/change ID.
- Search theo component/dependency.
- Search theo environment và region.
- Search theo owner/team.
- Search theo evidence type.
- Search theo time range hoặc release version.

Từ khóa nên có synonym và alias phổ biến. Ví dụ "DB connection exhausted", "connection pool saturation" và tên alert tương ứng có thể cùng trỏ đến một diagnostic page. Search result cần hiển thị owner, version, status và ngày review để tránh chọn nhầm tài liệu cũ.

## 13. Kiểm tra link và quyền truy cập bằng tài khoản người nhận

Người bàn giao có thể mở được tài liệu do có quyền rộng, trong khi người nhận không thể. Vì vậy phải kiểm tra bằng identity của vai trò tiếp nhận.

Thực hiện:
- Đăng nhập bằng account hoặc role của người nhận.
- Mở service catalog.
- Truy cập từng dashboard và runbook trọng yếu.
- Mở incident/change evidence theo quyền.
- Kiểm tra truy cập khi ở recovery region hoặc qua VPN/zero-trust path.
- Xác minh quyền read/export/query cần thiết.
- Kiểm tra link redirect, SSO và group membership.
- Xác nhận không cần token hoặc credential cá nhân của người bàn giao.

Không chia sẻ tài khoản chung để vượt qua access gap. Nếu người nhận thiếu quyền, ghi access request, approver, scope và thời hạn. Không cấp quyền admin chỉ để làm cho buổi handover pass.

## 14. Least privilege nhưng đủ khả năng chẩn đoán

Tự chẩn đoán thường cần quyền đọc nhiều hệ thống nhưng không nhất thiết cần quyền thay đổi production.

Có thể tách:
- Read service catalog.
- Read dashboard/metrics.
- Query logs/traces.
- Read deployment/change history.
- Read runbook và incident record.
- Read-only database views hoặc approved diagnostic query.
- Acknowledge alert.
- Execute low-risk action theo runbook.
- Request elevated/break-glass access.
- Approve hoặc execute destructive change.

Mỗi quyền cần role, scope, owner, approval và review date. Nếu một diagnostic task cần quyền cao, runbook phải chỉ rõ lý do và cách xin quyền; không ghi password hoặc token vào tài liệu.

## 15. Freshness và lifecycle của evidence

Evidence có thể đúng tại thời điểm tạo nhưng trở nên sai sau khi service thay đổi.

Theo dõi:
- Last reviewed.
- Last verified.
- Valid for release/version.
- Owner.
- Review cadence.
- Expiry date nếu có.
- Trigger revalidation.
- Archived/deprecated status.

Trigger cập nhật có thể gồm:
- Service release hoặc schema change.
- Dashboard/metric rename.
- Log pipeline/index migration.
- Dependency hoặc vendor change.
- Team/ownership change.
- New region/cluster.
- Incident làm thay đổi runbook.
- Access policy change.
- SLO hoặc service tier change.

Một link vẫn mở được không chứng minh nội dung còn mới. Người nhận cần xem được ngày review và biết cách báo evidence lỗi thời.

## 16. Provenance và tính toàn vẹn của bằng chứng

Để evidence có thể dùng trong điều tra và quyết định, cần biết nguồn phát sinh và lịch sử thay đổi.

Các thông tin nên có:
- Source system và source object ID.
- Actor/service identity tạo evidence.
- Timestamp và timezone.
- Environment, region và release.
- Query hoặc filter được dùng.
- Export time.
- Version/checksum khi phù hợp.
- Access/change audit.
- Redaction hoặc transformation đã thực hiện.

Một screenshot có thể hữu ích để minh họa nhưng thường không đủ làm bằng chứng duy nhất. Ưu tiên link đến source system, query có thể chạy lại hoặc report có provenance. Hash giúp phát hiện thay đổi so với giá trị tin cậy, nhưng không chứng minh nội dung gốc chính xác hoặc đầy đủ.

## 17. Data freshness và time range

Khi chẩn đoán, cần biết dữ liệu đã được cập nhật đến đâu. Dashboard có thể trễ ingestion, log có thể bị sampling, trace có thể bị drop và alert có thể đang mute.

Kiểm tra:
- Event time và ingestion time.
- Last successful scrape/ingest.
- Data delay.
- Retention window.
- Sampling rate.
- Missing-data interval.
- Clock synchronization.
- Query time range.
- Dashboard refresh interval.
- Alert evaluation window.

Không kết luận "không có lỗi" khi log chưa được ingest hoặc query không bao phủ thời điểm sự cố. Người nhận phải biết phân biệt zero events với no data.

## 18. Service overview dùng cho tự chẩn đoán

Service overview nên trả lời nhanh:
- Dịch vụ làm gì và phục vụ ai?
- Business criticality và service tier là gì?
- Owner và on-call hiện tại là ai?
- Các thành phần chính ở đâu?
- Dependency quan trọng là gì?
- SLI/SLO và error budget ở đâu?
- Dashboard chính là gì?
- Alert P1/P2 nào cần biết?
- Runbook đầu tiên là gì?
- Known limitation và degraded mode là gì?
- Release hiện tại và change gần nhất là gì?
- Recovery strategy và RTO/RPO ở đâu?

Tài liệu overview nên ngắn đủ để điều hướng. Chi tiết triển khai nằm ở architecture record, runbook và evidence liên quan.

## 19. Dashboard navigation

Không chỉ bàn giao một URL dashboard. Hướng dẫn người nhận:
- Dashboard nào là landing page.
- Panel nào thể hiện request rate, error rate và latency.
- Panel nào theo dependency.
- Panel nào theo region/cluster/version.
- Cách lọc environment và service.
- Cách chuyển từ metric sang trace/log.
- Panel nào là leading indicator và lagging indicator.
- Ngưỡng nào là alert threshold.
- Metric nào có thể thiếu hoặc bị sampling.
- Ai sở hữu dashboard và cách báo lỗi.

Một dashboard có quá nhiều panel không có thứ tự sẽ làm chậm triage. Nên có đường đi từ service health đến symptom, sau đó xuống component và request cụ thể.

## 20. Metrics cần tìm khi bắt đầu chẩn đoán

Các nhóm metric phổ biến:
- Traffic: request rate, throughput, queue ingress.
- Errors: error rate, status code, failed transaction.
- Latency: p50, p95, p99 và timeout.
- Saturation: CPU, memory, disk, IOPS, connection pool.
- Dependency: database, cache, broker, DNS, identity, vendor.
- Queue: depth, oldest age, consumer lag, retry và DLQ.
- Capacity: used/free, growth, headroom, quota.
- Recovery: backup freshness, replication lag, restore status.
- Business: order success, payment success, transaction completion.
- Control health: telemetry heartbeat, alert delivery, agent status.

Metric cần có unit, label và aggregation rõ. Không so sánh p95 của một region với average toàn hệ thống hoặc dùng count không chuẩn hóa làm tỷ lệ lỗi.

## 21. Log search và query context

Hướng dẫn log search cần chỉ rõ:
- Log source/index/dataset.
- Service/environment labels.
- Time range và timezone.
- Correlation/request/transaction ID.
- Severity và error code.
- Query syntax hoặc saved search.
- Redaction và field nhạy cảm.
- Retention và sampling limitation.
- Link đến runbook/known error.

Ví dụ query minh họa:

~~~text
service_id = "order-platform-api"
environment = "production"
timestamp >= "2026-12-01T08:00:00Z"
timestamp <  "2026-12-01T08:15:00Z"
correlation_id = "req-7f31a2"
level in ("ERROR", "WARN")
~~~

Cú pháp thực tế phụ thuộc log platform. Bàn giao phải kèm query đã xác minh hoặc hướng dẫn mapping field, không giả định mọi hệ thống dùng cùng ngôn ngữ truy vấn.

## 22. Trace navigation và correlation

Trace giúp theo dõi một request qua nhiều service. Người nhận cần biết:
- Trace ID và span ID nằm ở đâu.
- Cách tìm trace từ request ID.
- Cách tìm log từ trace context.
- Service name và deployment version.
- Parent/child span.
- Dependency call và retry.
- Span status và duration.
- Sampling policy.
- Missing span hoặc context propagation gap.

Một trace không có span của dependency có thể do sampling, instrumentation hoặc propagation lỗi. Không kết luận dependency không được gọi chỉ vì trace không hiển thị span.

Correlation ID cần được truyền qua API, message, worker và external callback khi kiến trúc hỗ trợ. Nếu một hệ thống tạo ID mới, phải có mapping hoặc causation reference để nối chuỗi.

## 23. Alert context và runbook linkage

Alert hữu ích cần cung cấp:
- Alert ID/name và severity.
- Service/environment/region.
- Metric/query và threshold.
- Start time và evaluation window.
- Current value và baseline.
- Dashboard link.
- Runbook link.
- Owner/on-call route.
- Related dependency.
- Suppression/maintenance status.
- Stop condition và escalation rule.

Người nhận cần thực hành mở alert, đi đến dashboard và runbook, hiểu trigger và biết hành động nào chỉ được thực hiện sau approval. Alert không có runbook hoặc owner là một handover gap.

## 24. Runbook có thể sử dụng được

Một runbook cần:
- Trigger và symptom.
- Scope và impact.
- Preconditions.
- Required role/permission.
- Read-only diagnostic steps.
- Expected observation.
- Decision point.
- Safe remediation steps.
- Stop/abort condition.
- Rollback/recovery.
- Validation after action.
- Escalation path.
- Evidence to capture.
- Owner/version/last reviewed.

Phân biệt bước đọc dữ liệu với bước thay đổi production. Gắn nhãn rõ **READ-ONLY**, **APPROVAL REQUIRED** hoặc **CHANGE/INCIDENT AUTHORITY REQUIRED** theo policy. Không để người nhận phải suy đoán một lệnh có tác động phá hủy hay không.

## 25. Known errors và troubleshooting knowledge base

Known error record nên gồm:
- Symptom/error signature.
- Affected version/environment.
- First observed/last confirmed.
- Trigger và conditions.
- Known cause hoặc hypothesis.
- Diagnostic evidence.
- Workaround đã xác minh.
- Workaround limitation.
- Permanent fix/status.
- Owner và review date.
- Related incident/change.
- Escalation criteria.

Không biến mọi giả thuyết thành known error. Gắn nhãn confirmed, suspected hoặc under investigation. Workaround phải có phạm vi và expiry; người nhận cần biết nó có thể làm giảm chức năng hoặc tạo rủi ro gì.

## 26. Tự chẩn đoán theo trình tự có kiểm soát

Một quy trình triage cơ bản:

1. Xác định service, environment, region và thời điểm.
2. Xác nhận symptom từ nguồn độc lập nếu có.
3. Kiểm tra alert, SLI/SLO và dashboard landing page.
4. Xác định blast radius và user/business impact.
5. So sánh với deployment/change gần nhất.
6. Kiểm tra dependency và capacity.
7. Dùng correlation ID để tìm trace/log liên quan.
8. So sánh dữ liệu với baseline và time window.
9. Đối chiếu known error và runbook.
10. Ghi observation, evidence và hypothesis.
11. Thực hiện bước read-only được phép.
12. Dừng khi cần quyền thay đổi hoặc evidence chưa đủ.
13. Escalate đúng owner với context.
14. Theo dõi kết quả và cập nhật incident record.

Không bắt đầu bằng restart hoặc xóa cache nếu chưa xác định impact và chưa có approval. Chẩn đoán cần bảo toàn evidence để tránh làm mất dấu nguyên nhân.

## 27. Từ symptom đến evidence

Có thể dùng symptom-to-evidence map:

| Symptom | Evidence đầu tiên | Hướng kiểm tra tiếp |
|---|---|---|
| Request latency tăng | Latency/error dashboard | Trace theo route/version, dependency span |
| 5xx tăng | Error rate và alert history | Application logs, deployment diff |
| Database timeout | Connection pool và DB metrics | Slow query, lock, network, DB health |
| Queue backlog tăng | Depth, oldest age, ingress/egress | Consumer logs, downstream capacity |
| Login thất bại | Auth metrics và IdP status | Token claims, clock, certificate, policy |
| Data mismatch | Transaction ID và reconciliation | Ledger, event sequence, replication |
| Disk gần đầy | Used/free, growth và inode | File inventory, DB log, retention |
| Alert không đến | Alert delivery history | Routing, integration, on-call schedule |
| Không có telemetry | Last ingest/heartbeat | Agent, exporter, pipeline, access |

Map chỉ định hướng tìm evidence; nó không khẳng định nguyên nhân. Cần kiểm tra theo service architecture và runbook hiện hành.

## 28. Đọc tín hiệu theo baseline và bối cảnh

Một metric chỉ có ý nghĩa khi biết:
- Mức bình thường theo giờ/ngày.
- Business cycle và peak period.
- Release hoặc config change.
- Traffic mix và tenant.
- Region/zone.
- Sự kiện bảo trì.
- Sampling và aggregation.
- Các ngưỡng SLO/alert.

CPU 80% có thể bình thường trong batch window nhưng bất thường với API tương tác. Queue depth tăng có thể là expected backlog trước batch, nhưng oldest age vượt SLA là vấn đề. Người nhận phải học cách so sánh theo cùng điều kiện thay vì áp dụng một ngưỡng cho mọi thời điểm.

## 29. Kiểm tra dependency và ownership

Khi service symptom có thể do dependency:
- Tìm dependency map.
- Xác định upstream/downstream.
- Kiểm tra owner và on-call.
- Xem dashboard/health của dependency.
- Kiểm tra network/DNS/TLS path.
- Xem timeout, retry và circuit breaker.
- Đánh giá shared failure domain.
- Kiểm tra status page/vendor reference.
- Xác định service nào có quyền thay đổi.

Không chuyển incident sang team khác chỉ vì một metric của dependency tăng. Cần cung cấp evidence và xác định impact trên caller. Shared dependency có thể ảnh hưởng nhiều service; incident commander điều phối ownership khi blast radius rộng.

## 30. Tự chẩn đoán capacity và backlog

Người nhận cần biết tìm:
- Used/free/reserved capacity.
- Growth rate và runway.
- Inode và quota.
- DB data/log/temp.
- Replication lag.
- Queue depth và oldest age.
- Consumer throughput.
- Retry/DLQ.
- Cache memory/eviction.
- Connection/thread/worker saturation.

Không thực hiện cleanup, purge, scale hoặc tăng concurrency chỉ vì thấy resource cao. Trước tiên đánh giá growth, impact, dependency, retention và runbook. Những hành động có side effect cần approval phù hợp.

## 31. Tự chẩn đoán data và recovery evidence

Khi nghi ngờ dữ liệu sai hoặc phục hồi chưa đầy đủ, tìm:
- Backup catalog và last successful backup.
- Restore/DR exercise report.
- RTO/RPO target và actual result.
- Replication lag và last consistent point.
- Transaction/ledger reconciliation.
- Event offsets và consumer checkpoints.
- Restore validation report.
- Data owner và recovery runbook.

Phân biệt backup age, replication lag và actual data loss. Không kết luận "dữ liệu an toàn" chỉ từ backup job success. Nếu không có bằng chứng về consistency, đánh dấu inconclusive và escalate data owner.

## 32. Tự chẩn đoán security và access

Người nhận có thể cần kiểm tra:
- IAM role và group.
- Access denied events.
- Secret/certificate expiry.
- Network policy và firewall.
- Audit log.
- EDR/agent health.
- Privileged access session.
- Break-glass record.
- Control drift/exception.
- Security incident status.

Chỉ sử dụng quyền được cấp. Không thử lấy secret, bypass policy hoặc thay đổi access để xác minh nếu chưa có authorization. Nếu cần elevated access, dùng quy trình JIT/break-glass và ghi audit.

## 33. Diagnostic query và công cụ chỉ đọc

Tài liệu nên cung cấp các query hoặc command đã được kiểm tra:
- Saved query cho metric/log.
- SQL read-only view.
- CLI inspect/status command.
- Cloud resource describe/list.
- Kubernetes get/describe/logs.
- Broker consumer/lag inspection.
- Certificate/endpoint check.
- Trace lookup.

Với mỗi công cụ, ghi:
- Mục đích.
- Required role.
- Environment/target.
- Read-only hay mutating.
- Input và output mong đợi.
- Giới hạn và nguy cơ.
- Cách xác minh kết quả.
- Link đến runbook.

Không đưa command có tác động thay đổi vào mục diagnostic mà không cảnh báo. Tránh lệnh có wildcard hoặc default context có thể trỏ nhầm production.

## 34. An toàn khi tự chẩn đoán

Người nhận cần biết các ranh giới:
- Không restart, failover, purge, replay hoặc scale production khi chưa có quyền.
- Không xóa log hoặc evidence.
- Không chạy query nặng ngoài giới hạn.
- Không truy cập dữ liệu cá nhân không cần thiết.
- Không chia sẻ secret qua chat/ticket.
- Không thay đổi alert threshold để giảm noise khi chưa review.
- Không tắt monitoring để hoàn tất remediation.
- Không chạy test transaction gây side effect thật.
- Không copy dữ liệu production sang máy cá nhân.
- Không thực hiện thao tác vượt scope của runbook.

Nếu có nguy cơ an toàn, bảo toàn trạng thái, ghi lại symptom và escalation. Mục tiêu của self-diagnosis là đưa ra nhận định có bằng chứng, không phải tự sửa mọi thứ.

## 35. Khi nào phải dừng và escalation

Dừng tự chẩn đoán hoặc chuyển cấp khi:
- Có dấu hiệu security compromise hoặc data exfiltration.
- Data integrity hoặc transaction state không rõ.
- Critical dependency mất khả năng phục hồi.
- Hành động tiếp theo cần quyền ghi/admin.
- Có nguy cơ mất dữ liệu hoặc phá hủy evidence.
- Blast radius vượt service boundary.
- SLO/error budget hoặc customer impact vượt ngưỡng incident.
- Runbook không còn phù hợp với version hiện tại.
- Telemetry thiếu hoặc không đáng tin cậy.
- Cần vendor action hoặc authority ngoài nhóm.
- Thời gian chẩn đoán vượt target.

Escalation cần đúng severity, owner, incident commander và kênh. Không chờ đến khi có root cause mới báo incident. Khi impact lớn, thông báo sớm với những gì đã biết và ghi rõ phần chưa xác minh.

## 36. Gói context khi escalation

Một handoff tốt cho team tiếp theo cần:
- Incident/ticket ID.
- Service ID, environment, region và version.
- Symptom và thời điểm bắt đầu.
- User/business impact và blast radius.
- Alert IDs và dashboard links.
- Time range và timezone.
- Correlation/trace/request IDs.
- Log/query references.
- Changes gần nhất.
- Dependency đã kiểm tra.
- Known errors/runbook đã dùng.
- Observation và hypothesis.
- Những bước đã thực hiện.
- Kết quả và side effect.
- Những điều chưa biết.
- Quyền hoặc hành động cần hỗ trợ.
- Owner hiện tại và next update time.

Không gửi secret, token, dữ liệu khách hàng hoặc dump không được phép. Dùng secured reference và redaction theo policy.

## 37. Handover giữa các ca trực

Shift handover cần chuyển cả trạng thái và đường tìm evidence:
- Incident đang mở.
- Impact và severity.
- Current hypothesis và confidence.
- Timeline và actions.
- Dashboard/query đang theo dõi.
- Alert đang mute hoặc maintenance window.
- Pending approval.
- Dependency/vendor contact.
- Risk/mitigation.
- Next action và owner.
- Trigger escalation.
- Evidence mới nhất và thời điểm.

Người nhận ca cần xác nhận họ mở được link, hiểu trạng thái và biết việc tiếp theo. Chỉ ghi "đã bàn giao" mà không xác nhận acceptance có thể làm mất continuity giữa ca.

## 38. Knowledge transfer và walkthrough

Buổi walkthrough nên tập trung vào tác vụ người nhận sẽ thực hiện:
1. Tìm service từ catalog.
2. Xác định owner và on-call.
3. Mở dashboard landing page.
4. Tìm alert và runbook.
5. Từ request ID tìm trace/log.
6. Kiểm tra dependency và deployment timeline.
7. Đọc known error.
8. Thực hiện diagnostic query chỉ đọc.
9. Ghi finding và evidence.
10. Tạo escalation package.

Người bàn giao trình diễn một lần, sau đó người nhận tự thực hiện lại. Đặt câu hỏi và để người nhận giải thích vì sao chọn evidence, không chỉ yêu cầu họ làm theo từng click.

## 39. Kiểm tra khả năng tìm kiếm độc lập

Dùng bài tập không đưa sẵn link:
- Cung cấp service ID và triệu chứng.
- Yêu cầu người nhận tìm service overview.
- Tìm owner và escalation route.
- Tìm dashboard có metric liên quan.
- Tìm runbook và known issue.
- Tìm một incident hoặc change record gần nhất.
- Tìm evidence phục hồi hoặc capacity.
- Giải thích source, time range và freshness.

Ghi thời gian, số lần cần trợ giúp, đường tìm kiếm và link được tìm thấy. Nếu người nhận chỉ làm được khi người bàn giao gửi trực tiếp URL, khả năng discoverability chưa được chứng minh.

## 40. Bài tập tự chẩn đoán có hướng dẫn

Chọn một scenario đại diện:
- API latency tăng sau deployment.
- Database connection pool gần bão hòa.
- Queue oldest age vượt SLA.
- Authentication failure ở recovery region.
- Backup freshness hoặc replication lag bất thường.
- Không có log mới sau agent restart.

Người nhận phải:
- Nêu symptom và impact.
- Tìm evidence liên quan.
- Đưa ra ít nhất một hypothesis.
- Chỉ ra bằng chứng ủng hộ và phản bác.
- Xác định bước read-only tiếp theo.
- Nêu giới hạn và khi nào escalation.
- Ghi kết quả vào incident note.

Không yêu cầu người nhận tạo incident production thật hoặc chạy thao tác thay đổi để hoàn thành bài tập. Dùng dữ liệu lịch sử, test environment hoặc simulation có kiểm soát.

## 41. Bài tập không có sẵn câu trả lời

Để tránh học thuộc, người hướng dẫn có thể cung cấp một triệu chứng khác với walkthrough:
- Tên service và environment.
- Một alert hoặc request ID.
- Time window.
- Một dấu hiệu nhiễu hoặc telemetry gap.
- Một dependency liên quan.

Đánh giá cách người nhận tìm nguồn, kiểm tra freshness, chọn time range và diễn giải. Không chấm điểm chỉ dựa trên việc đoán đúng root cause; chấm cả chất lượng quy trình, an toàn và khả năng nêu uncertainty.

## 42. Xác minh quyền truy cập trong tình huống thực tế

Tạo access matrix cho từng vai trò:

| Evidence/tool | On-call | Service owner | Security responder | Business support |
|---|---|---|---|---|
| Service overview | Read | Read/write owner | Read | Read |
| Dashboard | Read | Read | Read | Summary |
| Logs/traces | Query theo policy | Query | Query security scope | Không mặc định |
| Runbook | Read | Maintain | Read liên quan | Hướng dẫn được chọn |
| Incident record | Read/append | Read/append | Read theo incident | Summary theo quyền |
| Secret store | Không mặc định | Theo nhiệm vụ | Theo nhiệm vụ | Không |
| Production change | Theo approval | Theo authority | Theo incident authority | Không |

Đây là ví dụ, không thay thế access policy nội bộ. Xác minh quyền bằng account của người nhận và ghi lại các quyền thiếu hoặc thừa.

## 43. Kiểm tra tính sẵn sàng của công cụ khi primary region lỗi

Người nhận phải tìm evidence trong tình huống chính hệ thống bị gián đoạn:
- Catalog có thể truy cập từ failure domain độc lập.
- Runbook có bản offline hoặc alternate access phù hợp.
- Dashboard/log platform không phụ thuộc hoàn toàn primary region.
- SSO/identity có recovery path.
- Break-glass access có quy trình.
- Evidence store có thể truy cập và ghi nhận.
- Contact directory và incident bridge có kênh ngoài băng.
- Query và test harness có thể chạy từ recovery region.

Nếu tất cả tài liệu và monitoring chỉ nằm trong region đang lỗi, đó là continuity gap. Cần xác định bản sao, quyền truy cập và cách cập nhật để tránh runbook offline bị lỗi thời.

## 44. Bảo vệ evidence nhạy cảm

Evidence có thể chứa:
- Personal data.
- Customer identifiers.
- IP addresses và network topology.
- Token/session metadata.
- Security findings.
- Configuration.
- Database query result.
- Vendor contract/support detail.

Phân loại và áp dụng:
- Role-based access.
- Least privilege.
- Encryption.
- Redaction/masking.
- Retention và legal hold.
- Audit access/export.
- Secure sharing.
- No-secret policy.
- Evidence deletion/expiry theo quy định.

Người nhận cần biết evidence nào được phép chia sẻ trong ticket hoặc chat và evidence nào chỉ được mở qua kho bảo mật. Không đặt link công khai hoặc đưa toàn bộ log vào tài liệu handover.

## 45. Duy trì index và tránh tài liệu lỗi thời

Một evidence index cần có owner và quy trình cập nhật:
- Khi release, cập nhật version và deployment reference.
- Khi metric đổi tên, sửa dashboard/runbook link.
- Khi alert thay đổi, cập nhật alert catalog.
- Khi owner thay đổi, cập nhật routing.
- Khi dependency đổi, cập nhật architecture map.
- Khi incident phát hiện gap, cập nhật known error.
- Khi access policy đổi, kiểm tra quyền người nhận.
- Khi tài liệu hết hiệu lực, archive và redirect đến bản mới.

Đặt link check hoặc review cadence phù hợp. Tự động hóa có thể phát hiện 404 và ownerless records, nhưng cần người xác minh nội dung, không chỉ trạng thái HTTP.

## 46. Đo mức độ dễ tìm và khả năng tự chẩn đoán

Các chỉ số có thể gồm:
- Time to find service overview.
- Time to find relevant runbook.
- Time to locate trace/log from request ID.
- Search success rate.
- Broken/stale link rate.
- Evidence records có owner.
- Evidence records trong hạn review.
- Access success rate theo role.
- Diagnostic exercise completion rate.
- Number of hints required.
- Time to identify correct escalation owner.
- Handover acceptance gaps.
- Repeat questions sau bàn giao.
- Tỷ lệ incident có context/evidence đầy đủ.

Không dùng số lần click thấp làm mục tiêu duy nhất. Người nhận cần tìm đúng và hiểu đúng evidence, không chỉ mở được trang nhanh.

## 47. Đánh giá chất lượng evidence và diagnostic result

Có thể dùng rubric:

| Tiêu chí | Đạt khi |
|---|---|
| Relevance | Evidence liên quan trực tiếp symptom/service |
| Provenance | Biết nguồn và cách tạo |
| Freshness | Time range và độ trễ phù hợp |
| Completeness | Có đủ trường và phạm vi cần thiết |
| Integrity | Có thể tin cậy, phát hiện sửa đổi nếu cần |
| Accessibility | Vai trò người nhận truy cập được |
| Interpretability | Metric/log/trace có unit và ngữ cảnh |
| Reproducibility | Người khác chạy lại query hoặc tìm lại record |
| Safety | Không yêu cầu quyền hoặc thao tác vượt scope |
| Traceability | Kết luận nối được với evidence và decision |

Một finding nên tham chiếu evidence ID, query, time range và giới hạn. Không kết luận chắc chắn khi evidence chỉ hỗ trợ một phần.

## 48. Mẫu evidence index

Ví dụ YAML minh họa cấu trúc index:

~~~yaml
service_evidence_index:
  service_id: order-platform-api
  display_name: Order Platform API
  owner: order-platform
  environment_scope:
    - production
    - recovery
  reviewed_at: "2026-12-01T08:00:00Z"
  entries:
    - id: EVD-SVC-001
      type: service-overview
      title: Service overview
      source_ref: catalog/order-platform-api
      owner: order-platform
      access_role: operations-read
      version: "12"
      status: current
    - id: EVD-OBS-014
      type: dashboard
      title: Order API golden signals
      source_ref: observability/dashboard/order-api
      owner: sre-platform
      access_role: oncall-observer
      reviewed_at: "2026-11-28"
      status: current
    - id: EVD-RUN-006
      type: runbook
      title: Investigate order API latency
      source_ref: runbooks/order-api/latency
      owner: order-platform
      version: "5"
      reviewed_at: "2026-11-25"
      status: current
    - id: EVD-REC-009
      type: recovery-report
      title: Regional failover validation
      source_ref: evidence/DR-TEST-2026-009
      owner: reliability-engineering
      as_of: "2026-10-15T10:00:00Z"
      status: valid_for_release_12
~~~

Các source_ref là tham chiếu minh họa. Không lưu token, password hoặc nội dung nhạy cảm trong index. Index phải phản ánh quyền truy cập thực tế và trạng thái của source.

## 49. Mẫu diagnostic note

~~~yaml
diagnostic_note:
  id: DIAG-2026-1201-003
  incident_ref: INC-2041
  service_id: order-platform-api
  environment: production
  region: primary
  observer: oncall-role
  started_at: "2026-12-01T08:10:00Z"
  symptom:
    description: p95 latency increased above service threshold
    first_observed_at: "2026-12-01T08:05:00Z"
    impact: checkout requests are slower
  evidence:
    - id: EVD-METRIC-021
      source: order-api-dashboard
      time_range: "08:00-08:15 UTC"
      finding: p95 increased after deployment
    - id: EVD-TRACE-044
      source: trace-platform
      correlation_ref: req-7f31a2
      finding: database span accounts for most request duration
  hypothesis:
    statement: recent query plan change may increase database latency
    confidence: medium
  actions:
    - type: read-only
      description: compare query latency and deployment version
      result: pending
  escalation:
    owner: database-oncall
    reason: database-level investigation required
  limitations:
    - trace sampling may omit some requests
    - root cause not confirmed
~~~

Diagnostic note cần phân biệt finding với hypothesis. Không ghi root cause trước khi xác minh và không đưa dữ liệu nhạy cảm trực tiếp vào note.

## 50. Runbook khi không tìm thấy evidence

1. Xác nhận service ID, environment, region và time range.
2. Tìm từ service catalog bằng ID và alias.
3. Kiểm tra evidence index và trạng thái current/deprecated.
4. Kiểm tra quyền của account người nhận.
5. Xác minh source system có hoạt động và dữ liệu đã được ingest chưa.
6. Tìm bằng alert ID, request ID, trace ID hoặc incident ID.
7. Kiểm tra retention, sampling và query filter.
8. Xác định evidence có thể nằm trong kho hạn chế quyền không.
9. Không suy luận "không có evidence" đồng nghĩa "không có sự kiện".
10. Ghi missing evidence, owner và impact đến chẩn đoán.
11. Escalate đến evidence/source owner.
12. Mở remediation để sửa catalog, instrumentation hoặc access.

Nếu evidence quan trọng không thể tìm thấy trong thời gian incident, đánh dấu readiness gap. Không tạo một dashboard hoặc bản export tùy tiện làm source of truth mới.

## 51. Runbook tự chẩn đoán ban đầu

1. Xác nhận incident context và mức ảnh hưởng.
2. Mở service overview và xác định owner/on-call.
3. Mở dashboard landing page và kiểm tra telemetry freshness.
4. Đọc alert liên quan và runbook được liên kết.
5. So sánh golden signals với baseline/SLO.
6. Kiểm tra release/change timeline.
7. Chọn request/transaction ID đại diện.
8. Tìm trace và log theo correlation.
9. Kiểm tra dependency, capacity và queue.
10. Đọc known error và lịch sử incident.
11. Ghi observation, evidence, hypothesis và confidence.
12. Thực hiện bước read-only được phép.
13. Dừng khi cần quyền thay đổi hoặc có rủi ro dữ liệu/security.
14. Escalate với evidence package.
15. Cập nhật incident record và next update time.

Runbook phải được điều chỉnh theo service và severity. Nếu có dấu hiệu security incident hoặc data corruption, ưu tiên quy trình incident chuyên biệt và bảo toàn evidence.

## 52. Runbook khi người nhận không có quyền truy cập

1. Xác định evidence/tool và thao tác cần thực hiện.
2. Xác định role tối thiểu phù hợp.
3. Kiểm tra group membership/SSO và environment scope.
4. Tạo access request qua workflow chính thức.
5. Gắn service, incident và business justification.
6. Xin approval từ owner đúng thẩm quyền.
7. Dùng quyền tạm/JIT nếu phù hợp.
8. Xác minh quyền bằng account người nhận.
9. Ghi expiry/review date và audit reference.
10. Thu hồi quyền tạm sau khi hết nhu cầu.

Không chia sẻ account của người bàn giao hoặc dùng credential lưu trong tài liệu để vượt qua access gap.

## 53. Runbook khi evidence lỗi thời hoặc mâu thuẫn

1. Xác định version, source và last reviewed.
2. So sánh với release/config hiện tại.
3. Kiểm tra owner và change history.
4. Tìm source of truth được chỉ định.
5. Ghi các điểm mâu thuẫn và impact.
6. Không chọn bản mới nhất theo timestamp nếu chưa xác minh authority.
7. Hỏi owner hoặc người phê duyệt nội dung.
8. Tạo bản cập nhật theo change/review process.
9. Gắn nhãn deprecated cho bản cũ và liên kết đến bản thay thế.
10. Retest đường tìm kiếm bằng account người nhận.

Nếu mâu thuẫn ảnh hưởng thao tác recovery hoặc security, dừng bước thay đổi và escalation trước khi thực hiện.

## 54. Acceptance test cho người nhận bàn giao

Một acceptance test có thể gồm:
- Tìm service overview không được gửi URL trước.
- Tìm owner và on-call.
- Mở dashboard từ catalog.
- Xác định metric và threshold của symptom.
- Tìm log/trace từ một correlation ID.
- Mở runbook phù hợp.
- Nêu rõ precondition và stop condition.
- Thực hiện một diagnostic query read-only.
- Tìm known error hoặc incident tương tự.
- Xác định evidence freshness và limitation.
- Gửi escalation package mẫu.
- Chỉ ra bước nào cần approval.

Ghi người thực hiện, vai trò, ngày, test scenario, thời gian, hint đã dùng, kết quả và gap. Nếu cần nhiều gợi ý, ghi lại để cải thiện tài liệu và search.

## 55. Tiêu chí handover acceptance

Có thể chấp nhận bàn giao khi:
- Người nhận xác định đúng service và ownership.
- Evidence index có nguồn, owner và link hiện hành.
- Các link trọng yếu mở được bằng account người nhận.
- Dashboard, logs, traces và alert context có thể truy cập.
- Runbook và known errors có version, owner và review date.
- Người nhận tìm được evidence từ symptom/ID mà không cần gửi sẵn link.
- Người nhận thực hiện được diagnostic workflow an toàn.
- Người nhận hiểu no-data, sampling, freshness và limitation.
- Quyền thiếu hoặc quyền thừa đã được xử lý.
- Escalation route và support coverage đã được xác minh.
- Bài tập tự chẩn đoán đạt tiêu chí.
- Gap có owner, due date và risk decision.
- Operations lead/service owner chấp nhận bằng record.

Acceptance có thể theo từng vai trò hoặc từng mức dịch vụ. Nếu một vai trò chưa có quyền cần thiết, không đánh dấu năng lực đó là accepted.

## 56. RACI cho bàn giao và khả năng tự chẩn đoán

| Hoạt động | Project/dev team | Service owner | Operations/on-call | Platform/tool owner |
|---|---|---|---|---|
| Tạo evidence và runbook | R | A | C | C |
| Duy trì service catalog | C | A | R/C | C |
| Cấp quyền | C | A | R | R/C |
| Kiểm tra dashboard/query | C | A | R | R/C |
| Walkthrough và exercise | R | A | R | C |
| Xác minh escalation | C | A | R | C |
| Chấp nhận handover | C | A | R | C |
| Sửa instrumentation/tooling | C | A | C | R |
| Review evidence freshness | C | A | R | C |

RACI phải phù hợp với mô hình tổ chức thực tế. A là người chịu trách nhiệm cuối cùng; R là người thực hiện. Không để ownership trống giữa nhóm phát triển và operations.

## 57. Theo dõi sau bàn giao

Trong giai đoạn hypercare/stabilization:
- Theo dõi câu hỏi lặp lại của người nhận.
- Ghi evidence không tìm thấy hoặc link hỏng.
- Theo dõi access request và thời gian xử lý.
- Ghi runbook step mơ hồ hoặc không thực hiện được.
- Theo dõi escalation sai team.
- Ghi incident thiếu correlation/evidence.
- Cập nhật dashboard và alert context.
- Review known error và workaround.
- Thu feedback sau mỗi ca trực.
- Chuyển gap thành action có owner và due date.

Hypercare cần thời hạn và exit criteria. Không giữ nhóm dự án làm điểm phụ thuộc vô thời hạn vì operations chưa có khả năng tự vận hành.

## 58. Những sai lầm thường gặp

**Chỉ gửi link mà không kiểm tra quyền.** Người bàn giao mở được nhưng người nhận bị access denied. Test bằng account của người nhận.

**Dựa vào trí nhớ người phát triển.** Khi người đó nghỉ hoặc hết hợp đồng, knowledge mất. Đưa thông tin vào catalog và runbook có owner.

**Có dashboard nhưng không có hướng dẫn.** Người nhận không biết panel nào quan trọng. Cung cấp landing path, filter và cách đi từ metric sang trace/log.

**Không ghi freshness.** Người nhận dùng report cũ như trạng thái hiện tại. Ghi as-of, version và review date.

**Nhầm no-data với zero.** Pipeline hỏng có thể làm dashboard trống. Kiểm tra ingest heartbeat và missing-data alert.

**Dùng screenshot làm source of truth.** Không thể query lại hoặc xác minh phạm vi. Liên kết đến source system và lưu query/reference.

**Runbook không phân biệt read-only với mutating.** Người nhận có thể gây thay đổi ngoài ý muốn. Gắn nhãn quyền và approval.

**Tự chẩn đoán quá giới hạn.** Người nhận restart hoặc purge trước khi bảo toàn evidence. Định nghĩa stop condition và escalation.

**Tài liệu chỉ có trong primary region.** Khi region lỗi, nhóm không thể tìm recovery instructions. Duy trì đường truy cập độc lập.

**Không có người nhận thực hành.** Buổi walkthrough chỉ là trình diễn. Yêu cầu người nhận tự tìm và giải thích evidence.

**Không cập nhật khi service thay đổi.** Link vẫn tồn tại nhưng metric, owner hoặc command đã sai. Gắn review với release/change.

**Không đo kết quả handover.** Không biết người nhận có thực sự tự vận hành được không. Dùng acceptance test và record.

## 59. Bằng chứng cần có trong ORR

| Evidence | Điều cần chứng minh |
|---|---|
| Service catalog entry | Service ID, owner, tier và điểm vào |
| Evidence index | Evidence type, source, link, owner, version và status |
| Access matrix | Quyền cần thiết theo vai trò |
| Access test record | Người nhận mở được nguồn bằng identity của họ |
| Search test record | Có thể tìm evidence bằng ID, symptom và alias |
| Dashboard guide | Metric, panel, filter và dependency path |
| Log/trace guide | Query, correlation và limitation |
| Alert catalog | Severity, owner, threshold và runbook |
| Runbook/known error catalog | Hướng dẫn hiện hành, owner và review date |
| Diagnostic exercise report | Người nhận thực hiện được triage an toàn |
| Escalation test | Đúng owner, route và context package |
| Evidence freshness report | Link và nội dung được review |
| Security/access review | Least privilege và protected evidence |
| Handover acceptance record | Người nhận và authority xác nhận |
| Gap/remediation register | Access, search, knowledge và tooling gap |
| Hypercare report | Gap phát sinh sau bàn giao và cách đóng |

ORR cần xem bằng chứng từ tài khoản người nhận và service version hiện hành. Một checklist do nhóm bàn giao tự tick mà không có người nhận thực hành chưa đủ chứng minh khả năng tự chẩn đoán.

## 60. Checklist readiness

| Câu hỏi | Điều kiện có thể chấp nhận |
|---|---|
| Người nhận và vai trò đã xác định chưa? | Có nhóm, trách nhiệm và scope |
| Có service catalog làm điểm vào không? | Tìm được service bằng ID |
| Evidence index có owner không? | Có source, version, freshness và status |
| Search có hoạt động không? | Tìm được bằng service ID, alert, symptom |
| Link có mở bằng account người nhận không? | Access test pass |
| Dashboard có hướng dẫn không? | Có landing page, filter và panel map |
| Logs/traces có thể tra cứu không? | Có query và correlation path |
| Freshness/no-data có được phân biệt không? | Có ingestion health và time context |
| Runbook có thể sử dụng không? | Có precondition, permission, stop và escalation |
| Known error có trạng thái rõ không? | Confirmed/suspected và review date |
| Diagnostic query có an toàn không? | Read-only, scope và output mong đợi |
| Dependency owner có thể tìm được không? | Có map và on-call route |
| Evidence nhạy cảm được bảo vệ không? | Least privilege, audit và retention |
| Người nhận đã tự thực hành chưa? | Có exercise record |
| Escalation có đủ context không? | Có package và route được xác minh |
| Recovery access có độc lập không? | Có alternate access khi primary lỗi |
| Handover gap có owner không? | Có due date và risk decision |
| Handover acceptance có được ký không? | Có record của người có thẩm quyền |

## 61. Tiêu chí hoàn tất xác minh khả năng tìm bằng chứng và tự chẩn đoán

Bước đánh giá có thể được xem là hoàn tất khi:

- Người nhận và phạm vi trách nhiệm được xác định theo vai trò.
- Service catalog cung cấp điểm vào ổn định và có owner.
- Evidence index mô tả source, type, scope, version, freshness, access và limitation.
- Naming convention hỗ trợ tìm theo service, environment, component, alert, incident và release.
- Người nhận truy cập được evidence bằng identity và quyền thực tế của họ.
- Dashboard, metric, log, trace và alert có hướng dẫn điều hướng.
- Query và diagnostic command được kiểm tra, có scope và quyền rõ.
- Runbook phân biệt read-only, approval-required và mutating actions.
- Known error và workaround có trạng thái, owner, giới hạn và review date.
- Người nhận xác minh được provenance, time range, freshness, sampling và no-data.
- Diagnostic workflow ghi observation, evidence, hypothesis và confidence riêng.
- Có stop condition, escalation route và context package.
- Người nhận tự tìm evidence mà không cần gửi sẵn link.
- Người nhận hoàn thành bài tập tự chẩn đoán trong phạm vi an toàn.
- Access gap, broken link, stale content và tooling dependency có remediation.
- Recovery access và evidence store có đường truy cập khi primary region lỗi.
- Handover acceptance được ghi nhận bởi service owner/operations authority.
- ORR lưu exercise result, decision, limitation và gap còn lại.

Khi người nhận có thể bắt đầu từ service ID hoặc một triệu chứng, tự tìm đúng bằng chứng, xác minh nguồn và thời điểm, thực hiện các bước đọc an toàn, giải thích điều đã biết và điều chưa biết, rồi chuyển vấn đề đến đúng owner với đầy đủ context, việc bàn giao mới thực sự chuyển giao được năng lực vận hành chứ không chỉ chuyển giao một tập hợp tài liệu.
