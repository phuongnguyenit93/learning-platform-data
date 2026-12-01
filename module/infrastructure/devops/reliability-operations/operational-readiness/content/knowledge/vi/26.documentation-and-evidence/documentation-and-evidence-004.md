# Lưu phiên bản, thời điểm và môi trường tạo bằng chứng

Một bằng chứng chỉ có ý nghĩa khi người xem biết nó mô tả điều gì, được tạo ra từ hệ thống nào, vào thời điểm nào, trong môi trường nào và thuộc phiên bản dịch vụ nào. Ảnh chụp dashboard không có timestamp, kết quả kiểm thử không gắn với build, cấu hình không có version hoặc log không chỉ rõ region có thể khiến nhóm hiểu sai trạng thái production. Khi cần điều tra sự cố, so sánh trước/sau release hoặc chứng minh readiness trong Operational Readiness Review (ORR), những thiếu sót này làm bằng chứng khó xác minh và không thể tái lập.

Quản lý phiên bản, thời điểm và môi trường tạo bằng chứng là quá trình gắn metadata và nguồn gốc (provenance) cho từng artifact, lưu lại trạng thái hệ thống liên quan tại lúc thu thập, bảo vệ tính toàn vẹn và duy trì liên kết giữa bằng chứng với service, release, test, control và quyết định. Mục tiêu là để người khác có thể trả lời: bằng chứng được tạo khi nào, bởi ai hoặc hệ thống nào, từ môi trường nào, dùng phiên bản gì, phản ánh khoảng thời gian nào, đã qua xử lý gì và có còn phù hợp với quyết định hiện tại không.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, hồ sơ và bằng chứng hỗ trợ đánh giá ownership, SLI/SLO, capacity, alert, runbook, incident response và khả năng bàn giao production. SERVICE_NAME mô tả việc đánh giá mức sẵn sàng vận hành trước production; SERVICE_NAME_DESCRIBE nhấn mạnh ORR dựa trên bằng chứng để quyết định triển khai và bàn giao an toàn. Vì vậy, bằng chứng cần truy xuất được về đúng dịch vụ và thời điểm, đủ mới cho mục tiêu đánh giá, đồng thời được bảo vệ theo yêu cầu bảo mật và quyền riêng tư.

## Vì sao provenance của bằng chứng quan trọng?

Provenance mô tả nguồn gốc và lịch sử hình thành của một artifact. Với bằng chứng vận hành, provenance giúp phân biệt kết quả hiện tại với kết quả cũ, cấu hình production với staging, dữ liệu quan sát với dữ liệu mô phỏng và bản gốc với bản đã redact.

Ví dụ:

- Một báo cáo load test chỉ có giá trị cho release đã thử, dataset và workload đã dùng. Nếu không biết build hoặc môi trường, không thể kết luận release hiện tại đạt capacity.
- Một ảnh chụp IAM policy được lấy trước khi thay đổi role không chứng minh quyền production hiện nay.
- Một dashboard availability không có cửa sổ thời gian, timezone và bộ lọc có thể bị hiểu nhầm là trạng thái toàn hệ thống.
- Một restore report không ghi backup ID, recovery point, database version và môi trường đích không đủ để chứng minh RTO/RPO.
- Một incident timeline không phân biệt thời điểm sự kiện và thời điểm ghi nhận có thể làm sai thứ tự hành động.
- Một runbook test được thực hiện trên staging không chứng minh người trực có quyền và công cụ tương tự trên production.

Không có provenance, người đánh giá phải tin vào lời mô tả của người tạo artifact. Có provenance, người đánh giá có thể kiểm tra nguồn, phạm vi, tính toàn vẹn và giới hạn của kết luận.

### Bốn câu hỏi cốt lõi

1. **What:** artifact là gì, chứng minh control hoặc kết quả nào?
2. **When:** sự kiện xảy ra khi nào, bằng chứng được tạo/thu thập khi nào và có khoảng thời gian nào?
3. **Where:** bằng chứng đến từ service, environment, account, region, cluster hoặc tenant nào?
4. **Which version:** release, source commit, image, configuration, schema, policy, test suite và tool version nào được sử dụng?

Ngoài ra cần biết **who/how**: ai hoặc hệ thống nào tạo, ai thu thập, phương pháp gì, có xử lý/redaction không và ai xác nhận. Bốn câu hỏi trên là nền tảng để tổ chức metadata nhất quán.

## Phân loại bằng chứng và đơn vị quản lý

Không phải bằng chứng nào cũng là một file. Có thể là log event, query result, report, dashboard snapshot, configuration export, test run, approval record, ticket, recording, manifest hoặc tập hợp artifact được liên kết với nhau.

| Loại bằng chứng | Ví dụ | Metadata quan trọng |
|---|---|---|
| Configuration | IAM policy, alert rule, autoscaling, network rule, retention config | Environment, resource ID, config version, export time, actor |
| Runtime observation | Metric, log, trace, dashboard snapshot, health check | Event time/window, ingestion time, service/region, query/filter |
| Test result | Functional, load, failover, restore, security test | Test suite/version, build, dataset, environment, run ID, result |
| Deployment/release | Release record, artifact digest, migration, feature flag | Commit, build ID, image digest, deploy time, target environment |
| Operational record | Access review, incident, handover, change, backup verification | Record ID, owner, timestamps, status, approval and history |
| Governance | Policy, RACI, risk acceptance, ORR decision | Document version, effective date, approver, scope |
| Supplier evidence | DPA reference, support plan, audit report, vendor case | Vendor/product, account scope, report period, contract version |
| Recovery evidence | Backup catalog, restore report, failover exercise, reconciliation | Backup ID, recovery point, target environment, RTO/RPO, validation |
| Security evidence | Scan report, audit event, penetration test, access log | Tool/version, scope, finding time, remediation and retest |
| Documentation | Runbook, architecture, dependency map, service catalog | Document version, owner, reviewed date, applicable release |

### Evidence item và evidence package

**Evidence item** là một artifact riêng lẻ có định danh và metadata. **Evidence package** là tập hợp item được nhóm theo một mục tiêu hoặc một lần đánh giá, ví dụ ORR cho release 2026.12.4, restore exercise của orders-db hoặc incident INC-2048.

Package nên có manifest liệt kê:

- Mục tiêu và phạm vi đánh giá.
- Service, component, environment và release.
- Danh sách evidence item, ID, loại và vị trí lưu.
- Nguồn, thời điểm, phiên bản và người tạo/thu thập.
- Hash hoặc cơ chế xác minh integrity nếu áp dụng.
- Liên kết đến requirement/control, test, finding và decision.
- Redaction, access classification và retention.
- Giới hạn hoặc dữ liệu còn thiếu.

Không gộp các artifact khác nguồn thành một PDF rồi bỏ metadata gốc. Nếu cần tạo report tổng hợp, giữ reference đến từng artifact nguồn và manifest của package.

## Thiết kế định danh và metadata chuẩn

Mỗi evidence item cần một ID ổn định để được tham chiếu trong ticket, ORR, audit và incident. Không dùng tên file hoặc URL tạm thời làm định danh duy nhất vì chúng có thể thay đổi.

### Các trường metadata nên có

| Nhóm | Trường | Mục đích |
|---|---|---|
| Identity | evidence_id, title, type, description | Nhận diện và hiểu artifact |
| Scope | service, component, environment, account, region, tenant | Xác định phạm vi áp dụng |
| Version | release, commit, build_id, artifact_digest, config_version, schema_version | Gắn bằng chứng với phiên bản |
| Time | event_time, captured_at, ingested_at, period_start, period_end, timezone | Phân biệt thời điểm và cửa sổ quan sát |
| Provenance | source_system, source_reference, method, tool_version, query_or_filter | Giải thích cách artifact được tạo |
| Actor | created_by, collected_by, reviewed_by, approved_by | Trách nhiệm và xác nhận |
| Integrity | hash_algorithm, hash, signature_reference, immutable_record_id | Phát hiện thay đổi |
| Classification | data_classification, contains_personal_data, redaction_status | Bảo vệ dữ liệu |
| Lifecycle | retention_until, review_due, status, supersedes | Quản lý vòng đời |
| Traceability | requirement_ids, control_ids, test_run_id, incident_id, decision_id | Liên kết với mục tiêu và kết luận |
| Limitations | known_deviations, coverage_gaps, confidence | Nêu giới hạn của bằng chứng |

Không phải artifact nào cũng cần mọi trường. Metadata profile nên phụ thuộc loại evidence nhưng các trường cốt lõi như ID, scope, captured time, source, version, owner và classification cần được chuẩn hóa.

### Định danh ổn định

ID có thể là UUID hoặc mã theo quy ước tổ chức, ví dụ EV-ORR-2026-00421. ID cần duy nhất trong phạm vi catalog và không chứa thông tin nhạy cảm. Nếu một artifact được thay thế, tạo item mới hoặc version mới theo policy và liên kết supersedes; không âm thầm ghi đè bằng chứng đã được dùng để phê duyệt.

Tên file có thể dễ đọc, ví dụ:

    EV-ORR-2026-00421_orders-api_prod_access-review_2026-12-01.json

Tên file chỉ là hỗ trợ tìm kiếm. Metadata trong catalog/manifest mới là nguồn định danh và phạm vi chính thức.

### Metadata không được biến thành secret store

Không đưa password, token, private key, session cookie, secret value, dữ liệu cá nhân đầy đủ hoặc thông tin khách hàng không cần thiết vào metadata. Dùng reference đến hệ thống được kiểm soát. Nếu account ID, tenant ID hoặc resource identifier nhạy cảm, áp dụng phân quyền và redaction phù hợp.

## Quản lý phiên bản tài liệu và artifact

Phiên bản giúp xác định artifact nào đã được dùng tại thời điểm quyết định. Cần phân biệt version của tài liệu, version của hệ thống tạo bằng chứng và version của chính artifact.

### Ba lớp phiên bản

1. **Source/system version:** phiên bản phần mềm, policy, query, tool, schema hoặc cấu hình nguồn.
2. **Artifact version:** lần tạo hoặc cập nhật của report, snapshot, export, runbook hoặc evidence package.
3. **Assessment/release version:** release hoặc lần ORR mà artifact được dùng để hỗ trợ quyết định.

Ví dụ, một load-test report có thể là artifact v2, được tạo bởi test suite v4.8.1, chạy trên build orders-api với image digest đã xác định, dùng workload profile peak-v3, và được dùng trong ORR của release 2026.12.4. Không thể chỉ ghi report-v2 rồi coi như đủ provenance.

### Versioning cho tài liệu vận hành

Runbook, architecture, dependency map, service ownership và policy cần có:

- Document ID và version.
- Owner và reviewer.
- Created/updated time và effective date nếu có.
- Service/component/environment áp dụng.
- Change summary hoặc revision reference.
- Review cadence hoặc trigger review.
- Link đến version trước và record phê duyệt.
- Trạng thái: draft, approved, deprecated hoặc superseded.

Khi runbook thay đổi, giữ lịch sử version để người điều tra biết hướng dẫn nào có hiệu lực tại thời điểm incident. Nếu một version cũ không còn an toàn, đánh dấu deprecated và chuyển hướng rõ ràng; không để hai bản latest cùng tồn tại.

### Versioning cho test result

Test result phải gắn với:

- Test code/suite version và test configuration.
- Application build, source commit và artifact digest.
- Dataset ID/version/seed và data profile.
- Workload profile, parameters và generator version.
- Environment manifest và dependency mode.
- Tool version, runner/agent version và relevant flags.
- Run ID, thời điểm, duration và outcome.
- Retry/rerun history nếu có.

Nếu chạy lại test sau khi sửa lỗi, tạo run mới và liên kết với run trước. Không ghi đè kết quả thất bại bằng kết quả thành công; cả hai là lịch sử cần thiết để hiểu thay đổi.

### Versioning cho cấu hình

Cấu hình production thay đổi theo thời gian. Evidence về cấu hình cần chỉ rõ version hoặc snapshot ID, resource scope, thời điểm export và nguồn. Với Infrastructure as Code, liên kết commit/tag và deployment record. Với cấu hình thay đổi qua console hoặc API, lưu audit event/config export để xác định ai thay đổi và khi nào.

Không chỉ ghi Git commit nếu cấu hình thực tế có thể drift so với repository. Cần evidence từ trạng thái runtime hoặc cloud control plane để chứng minh config đã được áp dụng.

## Quản lý thời gian và timestamp

Thời gian là yếu tố quan trọng trong SLI/SLO, incident, release, backup, restore, access review và audit. Một timestamp không có timezone hoặc không rõ nó mô tả sự kiện hay thời điểm thu thập có thể dẫn đến kết luận sai.

### Phân biệt các loại thời gian

| Trường thời gian | Ý nghĩa | Ví dụ |
|---|---|---|
| event_time / occurred_at | Khi sự kiện thực tế xảy ra hoặc nguồn ghi nhận sự kiện | Alert firing lúc 10:14 UTC |
| captured_at | Khi artifact/snapshot được tạo hoặc dữ liệu được export | Dashboard snapshot lúc 10:20 UTC |
| ingested_at | Khi evidence platform nhận artifact | File được upload lúc 10:23 UTC |
| period_start / period_end | Khoảng thời gian mà metric/report tổng hợp | SLI window 09:00–10:00 UTC |
| effective_at | Khi policy/config/version bắt đầu có hiệu lực | Policy version 3 có hiệu lực ngày 01-12 |
| reviewed_at | Khi reviewer kiểm tra evidence | Review lúc 11:00 UTC |
| approved_at | Khi người có thẩm quyền phê duyệt | ORR decision lúc 12:15 UTC |
| expires_at / retention_until | Khi quyền, evidence hoặc approval hết hiệu lực | JIT access hết hạn lúc 13:00 UTC |

Không dùng một trường timestamp chung cho mọi ý nghĩa. Nếu nguồn chỉ cung cấp một timestamp, ghi tên trường nguồn và giải thích nó biểu thị thời điểm nào.

### Chuẩn hóa timezone

Nên lưu timestamp máy theo ISO 8601 với UTC, ví dụ 2026-12-01T10:14:32Z. Nếu nguồn dùng timezone địa phương, giữ timezone hoặc offset gốc trong metadata và chuẩn hóa một trường UTC để sắp xếp, đối chiếu.

Ví dụ:

- 2026-12-01T17:14:32+07:00
- 2026-12-01T10:14:32Z

Hai giá trị trên biểu thị cùng một thời điểm. Chỉ ghi 17:14 hoặc UTC+7 mà không có ngày và ngữ cảnh là không đủ cho audit.

Với lịch chạy hoặc thời điểm tương lai, dùng timezone định danh như Asia/Ho_Chi_Minh thay vì offset cố định nếu lịch cần xử lý daylight saving ở các khu vực khác. UTC phù hợp cho event timestamp; timezone địa phương vẫn cần thiết để người vận hành hiểu lịch trực và thời hạn theo hợp đồng.

### Clock synchronization và clock drift

Các host, container, database, CI runner và logging platform cần đồng bộ thời gian bằng NTP hoặc cơ chế chuẩn của nền tảng. Nếu clock drift lớn, thứ tự sự kiện giữa các hệ thống có thể sai.

Khi thu thập evidence, ghi:

- Nguồn thời gian của hệ thống nếu cần cho điều tra.
- Mức sai lệch đã biết hoặc trạng thái đồng bộ.
- Timestamp gốc và timestamp đã chuẩn hóa.
- Correlation ID, trace ID hoặc sequence number để hỗ trợ thứ tự nhân quả.
- Cách xử lý event đến trễ hoặc ingest bất đồng bộ.

Không tự điều chỉnh timestamp gốc để làm timeline trông liên tục. Nếu cần chuẩn hóa, giữ trường gốc và ghi phép biến đổi. Với incident timeline, phân biệt occurred_at và recorded_at; với telemetry, phân biệt event time và ingestion time.

### Cửa sổ quan sát phải được ghi rõ

Metric hoặc report tổng hợp phải nêu period start/end, timezone, resolution/step, filters, aggregation và missing-data treatment. Một dashboard hiển thị 99.9% availability không có window và query definition chưa đủ để kiểm tra SLO.

Ghi rõ:

- Cửa sổ đánh giá (ví dụ 30 ngày hoặc 7 ngày).
- Service, endpoint, region, tenant hoặc cohort.
- SLI query hoặc metric definition/version.
- Exclusion/maintenance window nếu có.
- Sampling, aggregation và resolution.
- Missing/late telemetry có được tính là lỗi hay loại khỏi mẫu.
- Thời điểm snapshot được tạo.

## Gắn bằng chứng với môi trường tạo ra nó

Evidence cần phân biệt production, preproduction, staging, development, sandbox, test tenant và môi trường phục hồi. Nhãn prod-like không đủ nếu không mô tả các đặc tính cụ thể.

### Environment identity

Mỗi artifact cần nhận diện môi trường bằng một hoặc nhiều trường:

- Environment ID và environment type.
- Organization/account/project/subscription.
- Region, zone, cluster, namespace hoặc resource group.
- Service/component và version.
- Tenant/cohort nếu liên quan.
- Network boundary hoặc deployment target.
- Dependency mode: production, sandbox, mock hoặc simulator.
- Data classification và dataset reference.

Không dựa vào tên host hoặc label tự do nếu chúng có thể trùng giữa các môi trường. Ưu tiên ID từ service catalog, cloud account, cluster hoặc deployment system.

### Environment manifest

Environment manifest mô tả trạng thái môi trường tại thời điểm test/thu thập. Nó giúp người xem biết report được tạo trong điều kiện nào.

Các trường thường gồm:

- Environment ID, owner, purpose và thời điểm capture.
- Release/build/image digest.
- Runtime, OS/base image, database/broker version.
- Topology, node count, region/zone và capacity.
- Network, DNS, TLS và identity policy.
- Config version hoặc snapshot reference.
- Dataset ID/version và data classification.
- Dependency mode và vendor sandbox/contract version.
- Quota, rate limit và scaling policy.
- Observability, alert rule và runbook version.
- Deviation so với production.

Không đưa secret value vào manifest. Dùng reference/version của secret manager và chỉ ghi thông tin đủ để xác định cấu hình được dùng.

### Ghi nhận khác biệt so với production

Một môi trường test có thể nhỏ hơn, dùng sandbox hoặc thiếu một failure domain. Ghi deviation với:

- Thành phần và thuộc tính khác nhau.
- Giá trị production đã biết và giá trị test.
- Lý do khác biệt.
- Mục tiêu kiểm chứng bị ảnh hưởng.
- Kết quả có thể lạc quan hoặc bi quan hơn production.
- Test bổ sung hoặc biện pháp bù trừ.
- Owner, ngày review và giới hạn kết luận.

Nếu test trên single-zone, không kết luận đã chứng minh multi-zone failover. Nếu dùng sandbox provider, không kết luận đã chứng minh production quota hoặc latency. Nếu database nhỏ hơn nhiều, ghi giới hạn cho capacity và restore duration.

## Ghi nhận phiên bản phần mềm và chuỗi cung ứng build

Bằng chứng về release cần liên kết từ source đến artifact và deployment target. Chỉ ghi version string do người dùng nhập có thể không đủ để xác minh artifact thực tế.

### Thông tin release/build

- Repository và source commit (immutable commit hash).
- Branch/tag hoặc release reference.
- Build pipeline/run ID và thời điểm.
- Build toolchain/runtime version.
- Dependency lockfile hoặc SBOM reference nếu có.
- Artifact name, version và cryptographic digest.
- Container image digest, không chỉ image tag có thể bị di chuyển.
- Signing/attestation reference nếu tổ chức sử dụng.
- Deployment record, target environment và rollout time.
- Feature flag/config version.
- Migration/schema version.
- Rollback artifact/version và compatibility constraint.

### Commit, tag và artifact digest

Commit hash giúp xác định source tree; tag/release name giúp người dùng đọc; artifact digest giúp xác định chính xác binary/image đã chạy. Tag như latest hoặc stable có thể trỏ đến artifact khác theo thời gian, vì vậy evidence nên ghi digest bất biến.

Nếu build không reproducible, provenance vẫn cần chỉ rõ pipeline, input, toolchain và artifact đã tạo. Không tuyên bố binary được build lại sẽ giống hệt nếu chưa có quy trình reproducible build và bằng chứng tương ứng.

### Build provenance và attestation

Build provenance có thể ghi:

- Source repository/commit.
- Builder identity và pipeline.
- Build invocation/parameters.
- Dependencies và base image.
- Artifact digest.
- Signing identity và attestation reference.
- Thời điểm build và kết quả policy check.

Attestation hoặc chữ ký giúp xác minh nguồn và tính toàn vẹn theo trust model đã thiết lập. Chữ ký hợp lệ không tự chứng minh code an toàn hoặc test đầy đủ; cần kiểm tra signer trust, scope và policy.

## Liên kết bằng chứng với release, control và quyết định

Evidence nên có traceability hai chiều. Từ requirement/control có thể tìm được evidence hỗ trợ; từ evidence có thể biết nó được dùng cho release, ORR, incident hoặc quyết định nào.

Chuỗi liên kết tham khảo:

    Requirement -> Control objective -> Implementation -> Test/Observation -> Evidence item -> Review finding -> Decision

Ví dụ, control objective yêu cầu production access được giới hạn và review định kỳ. Evidence package có thể chứa IAM export tại thời điểm capture, access review record, JIT grant/revoke sample và audit event. Mỗi item cần chỉ ra account/environment, thời điểm, policy/config version và reviewer.

### Traceability matrix

| Đối tượng | ID/version cần liên kết | Evidence cần có |
|---|---|---|
| Requirement | Requirement ID, source/version | Applicability decision và source reference |
| Control | Control ID, implementation/config version | Config export, test và operational record |
| Service | Service ID, owner, component | Service catalog và dependency scope |
| Release | Release ID, commit, build, digest | Pipeline, deployment và validation |
| Environment | Environment ID, manifest version | Topology/config snapshot và deviations |
| Test | Test suite/version, run ID | Result, parameters, dataset và logs |
| Incident | Incident ID, timeline version | Event, action, decision và recovery evidence |
| Finding | Finding ID, severity, owner | Remediation, retest và closure evidence |
| Decision | Decision ID, approver, timestamp | Rationale, evidence references và conditions |

Không tạo link chỉ để có một trường URL. Reference phải mở được cho người có quyền, ổn định theo retention và chỉ đúng version được dùng.

## Tính toàn vẹn, xác thực và lịch sử thay đổi

Evidence cần được bảo vệ khỏi sửa đổi ngoài ý muốn hoặc thao túng. Tùy loại artifact và mức độ quan trọng, có thể dùng hash, digital signature, immutable storage, audit log hoặc approval workflow.

### Hash và checksum

Hash cryptographic như SHA-256 có thể giúp phát hiện file đã thay đổi kể từ khi hash được tạo. Ghi algorithm và digest cùng artifact ID. Khi tải/di chuyển file, tính lại hash và so sánh.

Hash không chứng minh ai tạo file hoặc nội dung đúng. Nếu attacker có thể thay cả file lẫn hash manifest, kiểm tra hash đơn lẻ không đủ. Cần bảo vệ manifest, dùng chữ ký/attestation hoặc lưu hash trong hệ thống có audit và quyền tách biệt.

### Chữ ký và approval

Với evidence quan trọng, có thể yêu cầu người tạo hoặc hệ thống ký artifact/manifest. Approval record cần có approver identity, role, timestamp, decision, scope và version được duyệt. Nếu artifact thay đổi sau approval, trạng thái approval cần được xem xét lại.

Không dùng ảnh chụp chữ ký hoặc tên người trong nội dung file làm bằng chứng duy nhất về phê duyệt. Ưu tiên workflow có audit trail, identity xác thực và liên kết tới exact artifact version.

### Immutable/WORM storage

Kho lưu immutable hoặc WORM có thể giảm khả năng sửa/xóa trong retention period. Cần cấu hình retention, legal hold, quyền quản trị, replication và quy trình break-glass. Immutable storage không tự giải quyết việc artifact sai ngay từ lúc tạo; cần review nguồn và nội dung.

### Audit trail

Lưu lại các hành động:

- Tạo, upload, download, export và view nếu cần.
- Sửa metadata, thay version, redact hoặc supersede.
- Chia sẻ, đổi quyền, thu hồi quyền.
- Approve, reject, revoke approval.
- Retention hold, archive, delete hoặc legal hold.
- Tính lại hash, verify signature và integrity check.

Audit trail cần actor, action, timestamp, target ID, kết quả và nguồn truy cập. Giới hạn quyền quản trị để một người không thể âm thầm thay artifact và xóa dấu vết của chính mình.

## Chain of custody và quy trình thu thập

Chain of custody ghi lại ai đã tạo, thu thập, chuyển giao, xử lý, lưu trữ và truy cập bằng chứng. Đặc biệt quan trọng với incident/security evidence, audit, tranh chấp và dữ liệu cần chứng minh không bị thay đổi.

### Quy trình thu thập tham khảo

1. Xác định mục tiêu, phạm vi và evidence ID.
2. Chỉ định collector và reviewer.
3. Ghi nguồn, resource/environment và thời điểm.
4. Thu thập qua phương pháp/tool đã được phê duyệt.
5. Giữ bản gốc nếu cần và tạo bản làm việc riêng.
6. Tính hash/signature theo policy.
7. Ghi mọi thao tác transform, normalize, redact hoặc convert.
8. Upload vào kho đúng classification và access group.
9. Xác minh file sau upload bằng hash hoặc integrity check.
10. Cập nhật manifest và liên kết với control/test/incident.
11. Review completeness, scope và freshness.
12. Lưu audit record và retention metadata.

### Bản gốc và bản đã xử lý

Nếu cần redact hoặc chuyển định dạng, giữ reference đến bản gốc theo policy và tạo artifact dẫn xuất có ID riêng. Ghi:

- derived_from hoặc source evidence ID.
- Người/công cụ thực hiện.
- Thời điểm và version của tool.
- Trường/phần đã loại bỏ hoặc biến đổi.
- Lý do và approval nếu cần.
- Hash của bản gốc và bản dẫn xuất.

Không chỉnh sửa bản gốc để che dữ liệu nhạy cảm rồi vẫn gọi đó là raw evidence. Không xóa metadata nguồn khi chuyển CSV thành PDF hoặc screenshot thành report.

### Evidence được tạo tự động

CI/CD, monitoring, cloud audit và test platform có thể tạo evidence tự động. Cần xác định service identity, pipeline/job ID, tool version, timestamp source, output location và integrity control. Automation không loại bỏ nhu cầu review: pipeline có thể chạy nhầm environment, dùng dữ liệu sai hoặc upload artifact không đầy đủ.

## Freshness, hiệu lực và review cadence

Evidence có thể chính xác tại thời điểm tạo nhưng không còn đại diện cho trạng thái hiện tại. Freshness phụ thuộc loại control, tốc độ thay đổi, rủi ro và mục tiêu quyết định.

### Các yếu tố ảnh hưởng freshness

- Tần suất release và thay đổi cấu hình.
- Mức độ biến động của access, vendor, dependency và topology.
- SLO reporting window và telemetry delay.
- Chu kỳ backup/restore, access review hoặc vulnerability scan.
- Thời hạn hiệu lực hợp đồng, chứng nhận hoặc policy.
- Sự kiện incident, finding hoặc thay đổi risk.
- Mức độ nhạy cảm và tác động nếu evidence lỗi thời.

Không áp dụng một tuổi tối đa chung cho mọi evidence. Một access review có thể cần thực hiện theo chu kỳ được policy quy định; một deployment snapshot có thể chỉ liên quan đến một release; một vendor audit report có thời kỳ bao phủ riêng; một dashboard SLI cần window và freshness của telemetry.

### Trạng thái evidence

Có thể quản lý trạng thái:

- CURRENT: còn phù hợp với scope và thời điểm đánh giá.
- STALE: đã quá review window hoặc có thay đổi khiến cần thu thập lại.
- SUPERSEDED: đã có version mới thay thế.
- EXPIRED: hết thời hạn hiệu lực được quy định.
- REVOKED: bị rút lại do sai nguồn, sai scope hoặc integrity issue.
- UNDER_REVIEW: đang xác minh tính phù hợp.
- ARCHIVED: được lưu để tham chiếu lịch sử, không dùng làm bằng chứng hiện tại.

Trạng thái cần được xác định theo policy và loại evidence. CURRENT không đồng nghĩa control đạt; nó chỉ nói artifact còn phù hợp để được đánh giá. Reviewer vẫn phải xem nội dung và kết quả.

### Trigger thu thập lại

Thu thập hoặc review lại khi:

- Có release, rollback, hotfix hoặc migration.
- Config, IAM, network, secret, alert hoặc SLO thay đổi.
- Service chuyển region, account, cluster hoặc vendor.
- Dataset/workload/environment của test thay đổi.
- Incident hoặc audit finding cho thấy evidence trước đó không chính xác.
- Runbook/architecture/dependency map được cập nhật.
- Contract, support plan, policy hoặc chứng nhận thay đổi.
- Evidence bị lỗi hash, signature hoặc access.
- Review window đến hạn.

Evidence cũ vẫn có giá trị lịch sử. Không xóa nó chỉ vì đã có bản mới; đánh dấu superseded và liên kết với version thay thế.

## Bảo vệ dữ liệu và quyền truy cập của kho evidence

Evidence có thể chứa thông tin production nhạy cảm: log, trace, account ID, IP, topology, vulnerability, access record, customer data, incident discussion hoặc vendor diagnostics. Kho lưu cần áp dụng classification, least privilege và retention.

### Phân loại và kiểm soát truy cập

Xác định ai cần:

- Tạo hoặc upload evidence.
- Xem evidence trong ORR.
- Review/approve.
- Export hoặc chia sẻ ra ngoài.
- Quản trị retention và legal hold.
- Xóa hoặc supersede artifact.

Tách quyền contributor, reviewer, approver và repository administrator khi rủi ro yêu cầu. Dùng SSO/MFA, audit và access review. Không cấp quyền rộng cho toàn bộ engineering nếu chỉ một nhóm cần xem incident/security artifact.

### Redaction và minimization

- Loại bỏ secret, credential, session token và private key.
- Mask identifier cá nhân khi không cần nhận diện.
- Giới hạn log/trace theo thời gian và field cần thiết.
- Tránh đưa payload khách hàng vào screenshot.
- Dùng link có kiểm soát thay vì đính kèm file trùng lặp.
- Ghi rõ redaction và giữ bản gốc trong kho hạn chế nếu cần.

### Retention và deletion

Retention cần dựa trên policy, hợp đồng, nghĩa vụ pháp lý và mục tiêu audit. Ghi thời điểm bắt đầu tính retention, ngày hết hạn, legal hold và owner. Khi xóa, ghi audit event và xác minh các bản sao/replica theo khả năng của nền tảng.

Không giữ mọi evidence vô thời hạn “để phòng khi audit”. Lưu quá lâu có thể làm tăng rủi ro dữ liệu và chi phí. Ngược lại, xóa quá sớm có thể phá vỡ khả năng điều tra hoặc đáp ứng nghĩa vụ. Cần người có thẩm quyền xác định retention cho từng loại.

## Lưu trữ, tổ chức và khả năng truy xuất

Kho evidence cần giúp người đánh giá tìm theo service, release, environment, control, incident, thời gian và owner. Cấu trúc folder có ích nhưng không thay thế metadata catalog.

### Cấu trúc tổ chức tham khảo

    evidence/
      services/
        orders-api/
          releases/
            2026.12.4/
              orr/
                manifest.yaml
                environment/
                tests/
                configuration/
                operations/
                decisions/
          incidents/
            INC-2048/
              manifest.yaml
              timeline/
              diagnostics/
              recovery/
          recurring-controls/
            access-review/
            backup-restore/
            vulnerability/

Đây là ví dụ cấu trúc logic. Tổ chức có thể dùng GRC, object storage, document management hoặc incident platform. Cần có quyền truy cập, versioning, backup, search và retention phù hợp.

### Tìm kiếm và index

Index metadata theo:

- Service/component và owner.
- Environment/account/region.
- Release/build/commit/digest.
- Evidence type và control ID.
- Incident/test/run ID.
- Event/capture time và period.
- Status/freshness.
- Classification và access group.

Không index nội dung nhạy cảm vào search service có quyền rộng. Dùng reference hoặc index đã redact. Kiểm tra link không hết hạn trước ORR và lưu evidence trong khoảng retention cần thiết.

### Tránh duplicate và bản sao không rõ nguồn

Một artifact có thể được upload nhiều lần hoặc đổi tên. Dùng evidence ID và hash để phát hiện duplicate; ghi source và canonical reference. Nếu có bản sao phục vụ chia sẻ, ghi copy_of và quyền của bản sao. Không để người đánh giá chọn nhầm một report cũ chỉ vì tên giống nhau.

## Liên kết evidence với thay đổi và thời điểm có hiệu lực

Khi release hoặc cấu hình thay đổi, evidence cần chỉ ra nó áp dụng trước hay sau thay đổi. Điều này đặc biệt quan trọng với approval, access review, alert test và security control.

### Release evidence timeline

Một release package có thể ghi:

- Source commit được chọn.
- Build bắt đầu/kết thúc và artifact digest.
- Test run và environment manifest.
- Approval và change record.
- Deployment start/end, target environment và rollout stage.
- Config/feature flag snapshot trước và sau.
- Smoke/health/SLO validation.
- Rollback hoặc post-deploy observation.

Mỗi thời điểm phải có timezone và reference. Không dùng thời điểm tạo release note làm thời điểm deployment nếu hai sự kiện khác nhau.

### Configuration snapshot

Trước và sau change, lưu snapshot hoặc export của config quan trọng. Ghi:

- Resource ID và scope.
- Config version hoặc API revision.
- Captured time và effective time nếu khác.
- Actor/change ID.
- Source of truth và drift status.
- Sensitive fields đã redact.
- Hash/immutable reference nếu áp dụng.

Snapshot không tự chứng minh config có hiệu lực trên mọi instance. Nếu control plane áp dụng bất đồng bộ, cần evidence runtime hoặc rollout status để xác nhận.

## Mẫu evidence manifest

YAML dưới đây minh họa một evidence item được dùng trong ORR. Đây không phải schema bắt buộc của một công cụ cụ thể; tổ chức có thể ánh xạ vào evidence catalog hoặc GRC.

    evidence:
      id: EV-ORR-2026-00421
      title: orders-api production access review
      type: access-review
      description: Review record and supporting IAM evidence for the release assessment
      scope:
        service: orders-api
        component: production-iam
        environment: production
        account_reference: approved-account-reference
        region: region-a
      version:
        assessment: ORR-2026.12.4
        release: 2026.12.4
        commit: immutable-commit-reference
        config_version: iam-policy-revision
      time:
        event_time: 2026-12-01T09:00:00Z
        captured_at: 2026-12-01T10:15:00Z
        ingested_at: 2026-12-01T10:20:00Z
        period_start: 2026-11-01T00:00:00Z
        period_end: 2026-12-01T00:00:00Z
        timezone: UTC
      provenance:
        source_system: approved-iam-platform
        source_reference: restricted-export-reference
        method: signed-export
        tool_version: exporter-version
      actors:
        created_by: iam-platform
        collected_by: security-reviewer
        reviewed_by: service-owner
        approved_by: security-owner
      integrity:
        hash_algorithm: SHA-256
        hash: digest-reference
        signature_reference: signed-manifest-reference
      classification:
        level: internal-restricted
        contains_personal_data: false
        redaction_status: applied
      traceability:
        requirement_ids:
          - REQ-ACCESS-01
        control_ids:
          - CTRL-IAM-02
        release_id: REL-2026.12.4
        decision_id: ORR-DEC-017
      lifecycle:
        status: current
        retention_until: 2027-12-01
        review_due: 2027-03-01

Các identifier và thời điểm trong mẫu chỉ mang tính minh họa. Không sao chép account reference, digest hoặc approval giả vào hồ sơ thật. event_time, captured_at và ingested_at phải phản ánh ý nghĩa thực tế của nguồn; không điền cùng một giá trị nếu các thời điểm khác nhau.

## Mẫu environment manifest và release provenance

Một evidence package thường cần liên kết item với môi trường và release cụ thể.

    environment:
      id: production-region-a
      type: production
      captured_at: 2026-12-01T10:15:00Z
      owner: commerce-platform
      scope:
        account: approved-account-reference
        region: region-a
        cluster: cluster-reference
      software:
        service: orders-api
        release: 2026.12.4
        commit: immutable-commit-reference
        image_digest: sha256:digest-placeholder
        runtime: approved-runtime-version
        schema: orders-schema-v18
      configuration:
        snapshot_id: config-snapshot-reference
        source_commit: config-repository-commit
        effective_at: 2026-12-01T09:45:00Z
      dependencies:
        database_version: managed-db-version
        broker_version: broker-version
        identity_mode: workload-identity
      observability:
        alert_rules_version: alert-config-v12
        slo_definition_version: slo-v5
      deviations: []

    release_provenance:
      release_id: REL-2026.12.4
      source:
        repository: approved-repository-reference
        commit: immutable-commit-reference
        tag: release-tag
      build:
        pipeline_id: build-run-reference
        builder: trusted-builder-identity
        started_at: 2026-12-01T08:00:00Z
        completed_at: 2026-12-01T08:12:00Z
        toolchain: build-toolchain-version
      artifact:
        name: orders-api
        version: 2026.12.4
        digest: sha256:digest-placeholder
        signature: signature-reference
      deployment:
        change_id: CHG-2026-0412
        environment: production-region-a
        started_at: 2026-12-01T09:40:00Z
        completed_at: 2026-12-01T09:48:00Z
        deployed_digest: sha256:digest-placeholder

Manifest thực tế cần lấy giá trị từ nguồn tự động hoặc được xác minh, tránh nhập tay các version có thể sai. Nếu một dependency không được capture, ghi unknown hoặc nêu gap thay vì tự điền phiên bản suy đoán.

## Ví dụ: chứng minh một release đã được kiểm chứng

Giả sử nhóm chuẩn bị release orders-api và cần ORR xác nhận quyền production, performance, alerting và rollback. Chỉ có bốn báo cáo PDF là chưa đủ nếu không biết chúng thuộc build và môi trường nào.

### Tạo package theo release

Nhóm tạo assessment ID ORR-2026.12.4, liên kết service ID, release ID và change record. Build pipeline cung cấp commit, toolchain, build ID, image digest và signing reference. Deployment system cung cấp environment, region, thời điểm rollout và digest thực tế.

### Gắn test result với environment

Load test report liên kết test suite version, dataset profile, workload profile, environment manifest và run ID. Alert exercise ghi alert rule version, receiver route, timestamp và acknowledgement. Rollback exercise ghi release hiện tại, target version, config/schema compatibility và kết quả smoke test.

### Thu thập và review evidence

Evidence collector tạo ID cho từng item, ghi captured time, source, actor, classification và hash. Reviewer kiểm tra scope, freshness và link. Nếu một dashboard snapshot được tạo trước config change, nó được đánh dấu chỉ áp dụng cho trạng thái trước change; nhóm thu thập lại sau rollout.

### Đưa ra quyết định có phạm vi

ORR có thể kết luận performance test đạt trên topology đã mô tả, alert route đã được kiểm thử và rollback đã thành công với schema hiện tại. Nếu sandbox payment khác production, ghi rõ chưa chứng minh latency/availability của provider thật và đưa canary guardrail vào release plan. Decision record liên kết evidence ID và người phê duyệt.

Khi release tiếp theo thay đổi image digest, schema hoặc alert config, package cũ vẫn giữ giá trị lịch sử nhưng không tự động chứng minh release mới. Cần evidence mới cho các control bị ảnh hưởng.

## Tích hợp vào Operational Readiness Review

ORR cần xác minh evidence có thể truy nguyên đến đúng service, release, environment và thời điểm. Người đánh giá nên kiểm tra:

1. Mỗi evidence item có ID, loại, mô tả và owner không?
2. Source system, source reference và phương pháp thu thập có rõ không?
3. Event time, captured time, ingestion time và period được phân biệt chưa?
4. Timestamp có timezone/UTC và nguồn thời gian đáng tin cậy không?
5. Release, commit, build, artifact digest và config/schema version có được gắn khi liên quan không?
6. Environment identity có account, region, cluster, tenant và dependency mode không?
7. Environment manifest và deviation so với production có được lưu không?
8. Có liên kết hai chiều giữa requirement, control, test, evidence, finding và decision không?
9. Hash/signature/audit trail có phù hợp với mức độ quan trọng không?
10. Bản gốc, bản redact và artifact dẫn xuất có provenance riêng không?
11. Evidence còn current và đúng review window không?
12. Classification, access, retention và deletion được xác định chưa?
13. Link có truy cập được và package có manifest đầy đủ không?
14. Bằng chứng tự động có source identity, pipeline/tool version và validation không?
15. Các giới hạn hoặc unknown có được nêu rõ trong ORR decision không?

Bằng chứng có thể gồm evidence catalog, manifest, environment snapshot, release provenance, test run report, config export, source audit event, hash/signature verification, approval record, retention policy và ORR decision log. Bằng chứng phải gắn với đúng phiên bản và thời điểm đánh giá.

Nếu report không ghi build hoặc environment, không thể dùng nó để chứng minh trạng thái của release hiện tại khi các yếu tố đó có thể ảnh hưởng kết quả. Nếu timestamp không rõ timezone hoặc cửa sổ quan sát, không thể đối chiếu đáng tin cậy với incident/release timeline. Nếu artifact đã bị thay đổi mà không có history, cần thu thập lại hoặc đánh giá lại tính toàn vẹn trước khi dùng.

## Checklist lưu phiên bản, thời điểm và môi trường

- [ ] Mỗi evidence item có ID ổn định, loại, mô tả và owner.
- [ ] Service, component, environment, account, region và tenant scope được ghi khi liên quan.
- [ ] Source system, source reference, collection method và tool version có thể truy xuất.
- [ ] Event time, captured time, ingested time và period start/end được phân biệt.
- [ ] Timestamp dùng ISO 8601/UTC hoặc có timezone/offset rõ.
- [ ] Clock synchronization và sai lệch thời gian được xem xét khi cần.
- [ ] Release, commit, build ID, artifact digest, schema và config version được gắn.
- [ ] Environment manifest ghi topology, sizing, dependencies, policy và data profile.
- [ ] Deviation so với production có impact, owner và giới hạn kết luận.
- [ ] Test result có test suite/version, run ID, parameters và dataset/workload reference.
- [ ] Evidence package có manifest và liên kết requirement/control/test/decision.
- [ ] Hash/signature/immutable storage được dùng theo mức độ rủi ro.
- [ ] Bản gốc và bản dẫn xuất/redacted có ID, history và source reference riêng.
- [ ] Audit trail ghi create, update, access, share, approve và delete khi cần.
- [ ] Freshness/status và trigger thu thập lại được xác định.
- [ ] Classification, access control, retention, legal hold và deletion có owner.
- [ ] Link và evidence reference được kiểm tra quyền truy cập trước ORR.
- [ ] Unknown, missing metadata và giới hạn của bằng chứng được ghi rõ.
- [ ] Decision record tham chiếu đúng artifact version đã được review.

Mục không áp dụng cần ghi lý do. Mục đạt cần có manifest, source record hoặc integrity check tương ứng. Không đánh dấu đạt chỉ vì file tồn tại trong thư mục; phải xác minh file đúng scope, đúng version, đúng thời điểm và còn nguyên vẹn.

## Những sai lầm thường gặp

- **Chỉ lưu file mà không có metadata:** người xem không biết nguồn và phạm vi. Tạo evidence ID và manifest.
- **Dùng tên file làm version duy nhất:** file có thể bị đổi tên hoặc ghi đè. Lưu version trong catalog và giữ history.
- **Ghi một timestamp chung:** nhầm event time với capture/ingestion time. Tách các trường thời gian.
- **Không ghi timezone:** timeline giữa hệ thống bị lệch. Chuẩn hóa UTC và giữ timezone nguồn.
- **Không đồng bộ clock:** sự kiện có thể xuất hiện sai thứ tự. Dùng NTP và ghi clock drift khi có.
- **Không gắn report với build/digest:** kết quả test không xác định được artifact. Ghi commit, build và immutable digest.
- **Coi tag là digest:** tag có thể trỏ đến image khác. Lưu digest thực tế được deploy.
- **Ghi Git commit nhưng bỏ runtime config:** cấu hình production có thể drift. Thu thập snapshot từ trạng thái đã áp dụng.
- **Gắn nhãn staging là prod-like mà không mô tả:** không biết topology, quota và dependency khác gì. Dùng environment manifest và deviation register.
- **Ghi đè report cũ:** mất lịch sử kết quả và quyết định. Tạo version/run mới và liên kết supersedes.
- **Hash nhưng không bảo vệ manifest:** attacker có thể thay cả file lẫn digest. Dùng signature, access separation và audit.
- **Coi hash chứng minh nguồn gốc:** hash chỉ giúp kiểm tra integrity sau khi tạo. Cần source identity và chain of custody.
- **Redact trực tiếp bản gốc:** không thể biết dữ liệu đã bị biến đổi ra sao. Giữ bản gốc có kiểm soát và tạo bản dẫn xuất.
- **Evidence quá cũ vẫn dùng cho release mới:** trạng thái config hoặc dependency đã thay đổi. Đánh giá freshness theo trigger.
- **Link evidence hết hạn hoặc phụ thuộc tài khoản cá nhân:** reviewer không thể xác minh. Dùng kho chung có quyền và retention.
- **Không ghi data classification:** chia sẻ quá rộng hoặc giữ dữ liệu quá lâu. Gắn classification và access group.
- **Giữ mọi evidence vô thời hạn:** tăng rủi ro và chi phí. Áp dụng retention và legal hold đúng nguồn.
- **Không liên kết evidence với decision:** không biết approver dựa vào artifact nào. Ghi evidence IDs và exact versions trong decision record.
- **Tin automation tuyệt đối:** pipeline có thể thu thập nhầm environment hoặc sai query. Kiểm tra source, parameters và output.

Quản lý phiên bản, thời điểm và môi trường tạo bằng chứng giúp mỗi kết luận readiness có thể được kiểm tra trong đúng bối cảnh. Khi artifact có định danh, provenance, timestamp rõ, release/environment manifest, integrity protection, freshness và liên kết đến control/decision, nhóm vận hành có thể giải thích bằng chứng phản ánh trạng thái nào và giới hạn đến đâu. Đây là nền tảng để ORR đưa ra quyết định triển khai và bàn giao production có thể truy xuất, kiểm chứng và chịu trách nhiệm.
