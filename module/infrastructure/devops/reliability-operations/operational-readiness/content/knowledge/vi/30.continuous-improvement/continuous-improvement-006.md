# Tự động hóa thu thập bằng chứng từ pipeline và hệ thống vận hành

Operational Readiness Review (ORR) cần bằng chứng để xác nhận một dịch vụ có thể được triển khai và vận hành an toàn. Bằng chứng thường nằm rải rác trong CI/CD pipeline, Git, artifact registry, cloud inventory, Kubernetes, monitoring, paging, incident management, IAM, backup platform và change management. Nếu mỗi lần ORR nhóm phải chụp màn hình, tải log và chép số liệu thủ công, hồ sơ nhanh chóng lỗi thời, thiếu nhất quán và tốn nhiều thời gian để đối chiếu.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, tự động hóa thu thập bằng chứng giúp lấy dữ liệu từ các hệ thống nguồn, chuẩn hóa metadata, kiểm tra tính đầy đủ và độ mới, liên kết bằng chứng với service/release/control, sau đó tạo evidence pack có thể truy vết. Mục tiêu là giảm thao tác lặp lại và phát hiện sớm khoảng trống readiness. Tự động hóa không tự đưa ra mọi quyết định risk hoặc thay thế người có thẩm quyền; nó cung cấp dữ liệu đáng tin cậy để con người đánh giá.

## Bằng chứng vận hành và vai trò của tự động hóa

Evidence là dữ liệu hoặc record hỗ trợ một claim cụ thể về service. Ví dụ:

- Claim: release đã dùng artifact được phê duyệt. Evidence: release record có digest trùng với artifact registry và deployment runtime.
- Claim: alert đến đúng người trực. Evidence: test page có delivery, recipient và ACK timestamp.
- Claim: backup có thể phục hồi. Evidence: restore test record, thời gian thực hiện và integrity validation.
- Claim: service đáp ứng SLO. Evidence: SLI time series trong cửa sổ đã định nghĩa, kèm SLO target và nguồn đo.
- Claim: quyền production được kiểm soát. Evidence: IAM policy, access review và audit event.

Một tài liệu mô tả quy trình có thể chứng minh quy trình đã được viết. Nó không chứng minh quy trình đã được thực hiện thành công. Tương tự, trạng thái xanh của pipeline chỉ chứng minh các bước mà pipeline thực sự chạy và kiểm tra; không tự chứng minh người dùng hoàn tất được nghiệp vụ hoặc operations có thể xử lý incident.

### Phân biệt evidence tự động và quyết định của con người

| Nội dung | Có thể tự động thu thập/kiểm tra | Cần đánh giá hoặc phê duyệt |
|---|---|---|
| Build, test, artifact digest | Pipeline result, test report, registry metadata | Mức test đủ đại diện cho rủi ro hay chưa |
| Deployment | Release ID, target, rollout result, runtime version | Có chấp nhận rollout partial hoặc exception không |
| SLI/SLO | Metric, target, error budget và observation window | Residual risk và mức ổn định có chấp nhận được không |
| Alerting | Rule, route, test page, delivery/ACK event | Alert có actionable và đúng severity không |
| Backup/restore | Backup job, restore test và integrity report | Mục tiêu phục hồi có phù hợp business impact không |
| IAM | Policy, principal, role và audit event | Quyền có hợp lý theo least privilege không |
| Incident/action | Ticket state, severity, owner và due date | Có đủ mitigation để go-live không |
| Ownership | Service catalog, roster và team record | Nhóm nhận có chấp nhận trách nhiệm không |

Hệ thống có thể tự tổng hợp “đủ dữ liệu”, nhưng kết luận go/no-go và risk acceptance phải tuân theo decision authority của tổ chức.

## Thiết kế kiến trúc thu thập bằng chứng

Một kiến trúc evidence automation nên tách nguồn dữ liệu, lớp thu thập, chuẩn hóa, kiểm tra, lưu trữ và trình bày. Cách tách này giúp thay một connector mà không phải thay toàn bộ quy trình ORR.

~~~mermaid
flowchart LR
    A[CI/CD pipeline] --> C[Collectors / adapters]
    B[Operational systems] --> C
    C --> D[Normalize and enrich]
    D --> E[Validate schema, scope and freshness]
    E --> F[Evidence store]
    F --> G[Evidence catalog / index]
    G --> H[ORR evidence pack]
    G --> I[Readiness dashboard]
    E --> J[Collection errors / exceptions]
    J --> K[Owner and remediation workflow]
    H --> L[Human review and decision]
    I --> L
~~~

### Các thành phần chính

1. **Source systems:** hệ thống tạo ra dữ liệu gốc, chẳng hạn pipeline, registry, runtime, monitoring hoặc incident tool.
2. **Collectors/adapters:** lấy record qua API, event, webhook, query hoặc export được kiểm soát.
3. **Normalizer:** chuyển dữ liệu về schema chung, chuẩn hóa timestamp, ID, trạng thái và đơn vị đo.
4. **Enrichment:** gắn service ID, component, environment, release, control ID, owner và change ID.
5. **Validator:** kiểm tra schema, scope, provenance, freshness, completeness và integrity.
6. **Evidence store:** lưu artifact hoặc snapshot cùng metadata, quyền truy cập và retention.
7. **Catalog/index:** lập chỉ mục theo service, release, control, thời gian và trạng thái.
8. **Evidence pack/report:** tổng hợp dữ liệu cho ORR và hiển thị missing/stale/failed evidence.
9. **Workflow:** tạo finding/action cho nguồn lỗi, evidence thiếu hoặc control chưa đạt.

Không nhất thiết phải triển khai chín dịch vụ riêng. Một pipeline có thể thực hiện nhiều bước, nhưng ranh giới logic cần rõ để dễ audit, retry và xử lý lỗi.

### Thu thập theo event và theo lịch

Hai cách thường được kết hợp:

- **Event-driven:** lấy evidence khi pipeline hoàn tất, artifact được publish, deployment thay đổi, incident mở/đóng hoặc restore test kết thúc. Cách này tạo dữ liệu gần thời gian thực và liên kết tự nhiên với event ID.
- **Scheduled collection:** định kỳ lấy SLO, access review, backup status, roster, vulnerability state và inventory. Cách này phát hiện dữ liệu hết hạn hoặc thay đổi ngoài pipeline.

Không phải mọi nguồn đều phát event đáng tin cậy. Có thể dùng polling có watermark hoặc cursor để thu phần thay đổi kể từ lần trước. Collector phải lưu checkpoint và hỗ trợ chạy lại mà không tạo evidence trùng lặp.

## Lập danh mục claim, control và evidence

Trước khi viết collector, hãy xác định ORR muốn chứng minh điều gì. Nếu chỉ thu thập mọi log có thể truy cập, evidence store sẽ lớn nhưng reviewer vẫn không biết record nào trả lời câu hỏi readiness.

### Evidence mapping

Với mỗi claim hoặc control, ghi:

- Control/requirement ID.
- Câu hỏi hoặc claim cần chứng minh.
- Service/component/environment/release trong phạm vi.
- Loại evidence được chấp nhận.
- Hệ thống nguồn và record type.
- Cách kiểm tra kết quả.
- Owner của control và owner của nguồn dữ liệu.
- Freshness requirement và observation window.
- Điều kiện pass/fail/inconclusive.
- Reviewer hoặc decision authority.

Ví dụ mapping:

| Claim/control | Nguồn | Evidence | Kiểm tra tự động |
|---|---|---|---|
| Artifact đúng release | CI/CD + registry | Build ID, provenance, digest | Digest trong deployment khớp digest được promote |
| Deployment đúng scope | Deployment controller + runtime | Target list, rollout event, runtime version | Target thực tế đối chiếu change scope |
| SLO đạt | Metrics/SLO platform | SLI time series và SLO definition | Window đủ dữ liệu, target và burn rate đạt |
| Alert route hoạt động | Paging platform | Test event, recipient, ACK | Đúng roster và ACK trong policy |
| Backup có thể phục hồi | Backup/restore platform | Backup record và restore test | Restore thành công, integrity check đạt |
| Access được kiểm soát | IAM/access governance | Policy, role binding, review record | Không có grant ngoài scope hoặc quá hạn |
| Incident có owner | Incident system | Incident record và timeline | Incident mở có commander/owner và next update |
| Runbook đúng phiên bản | Document repository | Document ID, revision, approval | Link còn truy cập và trạng thái effective |

Một control có thể cần nhiều evidence. Ví dụ “service có khả năng phục hồi” cần backup configuration, restore test, RTO/RPO target, integrity check và người có quyền thực hiện. Một backup job thành công chỉ hỗ trợ một phần claim.

### Xác định điều kiện chấp nhận trước

Đừng viết collector rồi mới quyết định thế nào là pass. Xác định trước:

- Trường dữ liệu bắt buộc.
- Phạm vi và số lượng target cần bao phủ.
- Mốc thời gian hoặc cửa sổ quan sát.
- Ngưỡng và phép so sánh.
- Trạng thái được phép.
- Quy tắc xử lý N/A.
- Hành vi khi nguồn không khả dụng.

Nếu điều kiện không thể kiểm tra tự động, đánh dấu manual review và chỉ rõ người xác nhận. Không biến trường “manual” thành pass mặc định.

## Chuẩn hóa schema evidence

Các hệ thống nguồn thường có cách đặt tên và biểu diễn trạng thái khác nhau. Schema chung giúp truy vấn, so sánh và tạo evidence pack nhất quán.

### Metadata tối thiểu

Một evidence record nên có:

- **evidence_id:** định danh duy nhất, ổn định.
- **service_id:** canonical ID của service.
- **component_id:** component liên quan nếu có.
- **environment:** staging, production hoặc environment khác.
- **release_id/change_id:** release hoặc change mà evidence hỗ trợ.
- **control_id/claim_id:** yêu cầu readiness liên quan.
- **evidence_type:** loại dữ liệu, ví dụ deployment, slo, alert_test, restore_test.
- **source_system:** hệ thống tạo record gốc.
- **source_record_id:** ID của event, job, test hoặc object trong nguồn.
- **observed_at:** thời điểm trạng thái/sự kiện xảy ra.
- **collected_at:** thời điểm collector lấy dữ liệu.
- **valid_until:** thời hạn freshness nếu áp dụng.
- **scope:** target, region, tenant, cohort hoặc resource ID.
- **result/status:** kết quả đã chuẩn hóa.
- **producer/collector_version:** danh tính và phiên bản thành phần thu thập.
- **provenance:** URI/record reference và cách truy xuất nguồn.
- **integrity:** checksum, signature hoặc immutable version khi cần.
- **classification/retention:** mức phân loại và thời hạn lưu.

Phân biệt `observed_at` và `collected_at`. Một collector chạy hôm nay có thể lấy trạng thái backup từ ngày hôm qua; không ghi ngày hôm nay như thể backup vừa được thực hiện.

### Ví dụ evidence envelope

~~~yaml
evidence:
  evidence_id: evd-orders-deploy-2026-1201-001
  service_id: svc-orders-prod
  component_id: cmp-orders-api
  environment: production
  release_id: orders-api-2.8.0
  change_id: CHG-2026-118
  control_id: ORR-DEPLOY-ARTIFACT-01
  evidence_type: deployment
  source:
    system: deployment-platform
    record_id: deploy-run-88421
    uri: internal://deployments/deploy-run-88421
  scope:
    region: ap-southeast-1
    targets:
      - workload/orders-api
  observed_at: "2026-12-01T03:20:00Z"
  collected_at: "2026-12-01T03:20:08Z"
  valid_until: "2026-12-02T03:20:00Z"
  result:
    status: passed
    artifact_digest: sha256:example-digest
    rollout_complete: true
  producer:
    collector: deployment-adapter
    version: "1.4.2"
  integrity:
    algorithm: sha256
    value: example-content-hash
  classification: internal
  retention_days: 365
~~~

Đây là schema minh họa. URI, digest và ID phải là giá trị thật do hệ thống nguồn cung cấp; không tự tạo digest hoặc record ID trong triển khai thực tế. Không đưa secret, token, private key hoặc payload có dữ liệu khách hàng vào envelope.

### Chuẩn hóa trạng thái

Tránh dùng một boolean duy nhất cho mọi kết quả. Có thể dùng:

- **passed:** evidence đầy đủ và tiêu chí được đáp ứng.
- **failed:** evidence xác nhận tiêu chí không đạt.
- **partial:** chỉ một phần scope được xác minh.
- **inconclusive:** dữ liệu không đủ để kết luận.
- **stale:** evidence đã quá freshness window.
- **missing:** chưa thu được evidence bắt buộc.
- **not_applicable:** control không áp dụng, cần lý do và người xác nhận theo policy.
- **accepted_risk:** có decision/risk acceptance hợp lệ, không có nghĩa control đã pass.
- **collection_error:** collector không lấy được dữ liệu hoặc nguồn lỗi.

Collection error không được chuyển thành pass. Missing, stale, partial và inconclusive phải hiển thị rõ trong ORR pack để reviewer biết giới hạn.

## Thu thập bằng chứng từ CI/CD pipeline

Pipeline có thể phát sinh nhiều bằng chứng có giá trị vì nó biết commit, build, test, artifact và deployment liên kết với nhau. Nên phát evidence event ở các checkpoint quan trọng thay vì chỉ lưu một dòng trạng thái cuối.

### Build và source control

Thu thập:

- Repository, commit SHA và branch/tag.
- Pull request/review reference và approval.
- Build ID, pipeline run ID và runner/tool version.
- Build result, test suite, test count và failure summary.
- Dependency lockfile hoặc dependency manifest.
- Static analysis, vulnerability scan và policy result.
- Build provenance, artifact name/version và digest.

Collector cần phân biệt test đã chạy với test được cấu hình nhưng bị skip. Một pipeline pass trong khi integration test bị skip không chứng minh integration đã được xác minh.

### Artifact promotion

Thu thập:

- Artifact registry và immutable digest.
- Signature/provenance hoặc attestation nếu quy trình sử dụng.
- Nguồn build và commit liên kết.
- Promotion record giữa environment.
- Approval hoặc policy decision.
- SBOM và vulnerability result gắn đúng digest.

Tag như `latest` hoặc `stable` có thể thay đổi. Dùng digest hoặc version bất biến để liên kết artifact giữa build, promotion và deployment. Không suy ra artifact production từ tên tag nếu registry cho phép tag bị ghi đè.

### Deployment và migration

Thu thập:

- Change ID, release ID và target scope.
- Deployment start/end, event time và recorded time.
- Artifact digest và configuration revision.
- Target resource/cluster/namespace/region.
- Rollout strategy, batch, canary result và approval gate.
- Migration start/end, schema revision và result.
- Rollback/abort event nếu có.
- Runtime observed version sau rollout.

Đối chiếu desired deployment với runtime. Pipeline có thể báo deploy thành công nhưng một node hoặc pod bị bỏ sót. Evidence phải thể hiện coverage của target list và các target không đạt.

### Pipeline phát evidence như thế nào?

Một mô hình tổng quát:

~~~yaml
stages:
  - build:
      emit:
        - source_revision
        - build_result
        - test_summary
        - artifact_digest
  - security:
      emit:
        - sbom_reference
        - vulnerability_scan
        - policy_result
  - promote:
      emit:
        - promotion_record
        - approval_reference
  - deploy:
      emit:
        - change_id
        - target_scope
        - deployment_events
        - runtime_version
  - verify:
      emit:
        - smoke_test
        - synthetic_transaction
        - post_deploy_sli_window
~~~

Đây là cấu trúc logic, không phải cú pháp pipeline của một vendor. Từng stage nên phát event có correlation ID và metadata chuẩn; collector hoặc evidence service tiếp nhận, kiểm tra và lưu record.

## Thu thập bằng chứng từ hệ thống vận hành

Evidence của production cần phản ánh trạng thái thực tế. Không thể chỉ lấy dữ liệu từ pipeline vì runtime, alert, incident và quyền có thể thay đổi độc lập sau deployment.

### Service catalog và asset inventory

Thu thập:

- Service ID, owner, criticality và support model.
- Component/dependency map và environment.
- Resource ID, region, version và lifecycle state.
- Roster, escalation team và vendor contact reference.
- Review date và trạng thái record.

Đối chiếu catalog với cloud/Kubernetes inventory để phát hiện resource ngoài catalog hoặc service không còn owner. Không tự ghi đè owner dựa trên tag runtime nếu service catalog là nguồn chuẩn; tạo drift finding để owner xác minh.

### Monitoring và SLO

Thu thập:

- SLI definition, SLO target và measurement window.
- Time series, aggregation và query reference.
- Error budget/burn rate.
- Dashboard ID và alert rule revision.
- Metric coverage, missing data và scrape/ingestion health.
- Synthetic check và business transaction result.

Lưu query, window, timezone, unit và label scope. Một giá trị availability 99.9% không có ý nghĩa nếu không biết nó được tính cho service nào, trong khoảng nào, theo request hay minute, và có loại trừ traffic nào.

### Alerting và on-call

Thu thập:

- Alert policy ID, severity, enabled state và revision.
- Routing rule, escalation policy và roster version.
- Test event ID, delivery status, recipient và ACK timestamp.
- Runbook link và link dashboard.
- Silence/maintenance window cùng expiry.

Một cấu hình route tồn tại không chứng minh notification đã được giao. Cần test page hoặc evidence delivery/ACK phù hợp. Không thu nội dung nhạy cảm của alert nếu metadata đủ để xác minh.

### Incident và problem management

Thu thập:

- Incident ID, severity, service/component và status.
- Opened/acknowledged/mitigated/resolved timestamps.
- Incident commander và current owner.
- Impact, affected region/cohort và customer impact summary.
- Postmortem/action references.
- Recurrence hoặc liên kết với release.

Không tự kết luận “không có incident” chỉ vì collector không truy vấn được incident API. Phải phân biệt nguồn trả về zero records với nguồn không khả dụng hoặc query bị giới hạn quyền.

### Backup, restore và continuity

Thu thập:

- Backup policy, schedule, retention và encryption state.
- Backup job result, recovery point và timestamp.
- Restore test ID, dataset/profile, environment và measured duration.
- Integrity validation và application-level verification.
- RTO/RPO target và observed result.
- DR/failover exercise result và action item.

Backup job thành công không đồng nghĩa dữ liệu có thể phục hồi. Tự động thu backup metadata, nhưng restore evidence phải đến từ lần restore/test thực sự và có integrity check.

### IAM, security và change

Thu thập:

- Principal, role, resource scope và grant duration.
- Access review và approval.
- Audit event cho quyền nhạy cảm.
- Vulnerability finding, severity, remediation status và exception expiry.
- Change approval, approver, maintenance window và outcome.
- Security control status và policy revision.

Chỉ thu những trường cần thiết để chứng minh control. Không sao chép credential, token, private key hoặc toàn bộ audit payload nhạy cảm vào evidence store.

## Correlation: liên kết pipeline với runtime

Một evidence pack chỉ hữu ích khi reviewer có thể nối được commit, artifact, deployment, runtime và hành vi người dùng.

Các ID nên được truyền xuyên suốt:

- Service ID và component ID.
- Commit SHA và build ID.
- Artifact digest.
- Release ID và change ID.
- Deployment run ID và target resource ID.
- Experiment/test ID.
- Incident ID và action ID.

### Ví dụ chuỗi truy vết

~~~mermaid
flowchart LR
    A[Commit SHA] --> B[Build run]
    B --> C[Artifact digest]
    C --> D[Promotion approval]
    D --> E[Release / change]
    E --> F[Deployment event]
    F --> G[Runtime version]
    G --> H[Post-deploy SLI]
    H --> I[Alert / incident / action]
~~~

Nếu pipeline và runtime dùng tên release khác nhau, cần mapping chính thức hoặc correlation ID. Không ghép record chỉ dựa vào timestamp gần nhau hoặc tên tag dễ trùng.

### Kiểm tra tính nhất quán

Ví dụ:

- Digest được build phải khớp digest được promote.
- Digest được promote phải khớp digest đang chạy trong target scope.
- Release phải liên kết với change được phê duyệt.
- Runtime scope phải bao phủ target trong change.
- Post-deploy SLI window phải bắt đầu sau cutover theo định nghĩa.
- Incident liên quan release phải tham chiếu release/change hoặc được gắn correlation qua quy tắc có thể giải thích.

Nếu một liên kết thiếu, đánh dấu partial/inconclusive và tạo finding. Không tự đoán mapping.

## Kiểm tra freshness, completeness và coverage

Evidence có thể hợp lệ tại thời điểm thu nhưng đã cũ khi ORR diễn ra. Mỗi loại evidence cần freshness policy riêng.

### Freshness

Ví dụ yêu cầu freshness:

| Evidence | Freshness có thể áp dụng |
|---|---|
| Deployment/runtime version | Thu sau deployment và trước ORR decision |
| SLI/SLO | Cửa sổ gần nhất đủ đại diện theo service |
| On-call roster | Snapshot hiện hành và xác minh trong thời gian gần |
| Access review | Theo chu kỳ policy; kiểm tra lại khi ownership đổi |
| Backup status | Theo lịch backup và recovery objective |
| Restore test | Trong chu kỳ phù hợp với criticality và thay đổi dữ liệu |
| Vulnerability state | Quét hoặc đối chiếu advisory gần thời điểm review |
| Runbook approval | Phiên bản effective và chưa hết review date |

Không đặt một TTL chung cho mọi evidence. Metric runtime có thể cần dữ liệu vài giờ gần nhất; architecture approval có thể có vòng đời dài hơn nếu không thay đổi.

### Completeness

Kiểm tra:

- Tất cả control bắt buộc có evidence hoặc disposition hợp lệ.
- Tất cả component/region/tenant trong scope được bao phủ.
- Không bỏ qua target failed hoặc unknown.
- Evidence có source, timestamp, version và owner.
- Các link có thể truy cập với quyền của reviewer.
- Các test bị skip hoặc N/A có lý do.
- Partial rollout được phản ánh đúng phạm vi.

### Coverage

Coverage có thể đo theo:

- Tỷ lệ control có evidence hợp lệ.
- Tỷ lệ component/environment có record.
- Tỷ lệ target runtime khớp deployment scope.
- Tỷ lệ alert critical có test route.
- Tỷ lệ dependency critical có owner và health signal.
- Tỷ lệ backup workload có restore evidence theo policy.

Coverage cao không đảm bảo chất lượng. Một evidence sai hoặc không đại diện có thể làm coverage trông đẹp nhưng không chứng minh claim. Kết hợp coverage với freshness, validity và verification.

## Xử lý lỗi thu thập và dữ liệu không đầy đủ

Evidence automation là một hệ thống vận hành khác và cũng có thể gặp lỗi. Cần thiết kế để lỗi collector không bị hiểu nhầm thành trạng thái service tốt.

### Các failure mode

- API source timeout hoặc unavailable.
- Token hết hạn hoặc quyền collector bị thu hồi.
- Rate limit và pagination không được xử lý.
- Webhook bị mất, gửi trùng hoặc đến sai thứ tự.
- Schema nguồn thay đổi.
- Timestamp lệch hoặc timezone không rõ.
- Collector lấy dữ liệu sai environment/service.
- Record bị thiếu field hoặc không có source ID.
- Artifact link hết hạn hoặc access bị chặn.
- Checkpoint bị mất khiến dữ liệu bị lặp hoặc bỏ sót.
- Evidence store không ghi được hoặc checksum không khớp.

### Quy tắc xử lý

1. Phân biệt `zero result` với `collection error`.
2. Retry có exponential backoff và jitter cho lỗi tạm thời.
3. Dùng idempotency key để tránh ghi trùng.
4. Lưu cursor/checkpoint sau khi xác nhận dữ liệu đã được lưu bền vững.
5. Hỗ trợ pagination và giới hạn truy vấn theo scope/time window.
6. Đưa event lỗi không thể xử lý vào dead-letter queue hoặc quarantine.
7. Cảnh báo owner khi source stale hoặc collector không chạy.
8. Ghi schema version và kiểm tra contract trước khi ingest.
9. Không tự chuyển missing/error thành pass.
10. Cho phép replay có kiểm soát và giữ audit trail.

### Khi nguồn không khả dụng trước ORR

Evidence pack phải hiển thị:

- Source nào không truy cập được.
- Lần thu thành công cuối cùng.
- Phạm vi dữ liệu có thể bị ảnh hưởng.
- Control nào chưa thể kết luận.
- Owner và thời gian dự kiến xử lý.
- Có fallback evidence nào được policy chấp nhận không.

Nếu nguồn chứa bằng chứng critical không khả dụng, ORR có thể cần defer hoặc ghi decision có điều kiện theo authority. Không lấy snapshot cũ làm bằng chứng hiện tại nếu freshness đã hết hạn.

## Bảo mật và quản trị collector

Collector thường cần đọc dữ liệu từ nhiều hệ thống. Nếu cấp quyền quá rộng hoặc lưu credential không an toàn, evidence automation trở thành đường truy cập mới vào production.

### Least privilege

- Dùng service identity riêng cho từng adapter hoặc nhóm nguồn có cùng trust boundary.
- Chỉ cấp read scope và API permission cần thiết.
- Giới hạn theo service, project, environment hoặc resource tag khi công cụ hỗ trợ.
- Dùng short-lived credential hoặc workload identity nếu có.
- Tách quyền đọc evidence khỏi quyền phê duyệt readiness.
- Không cho collector thay đổi production resource.
- Review và rotate quyền theo policy.

### Secret và dữ liệu nhạy cảm

- Lấy secret từ secret manager, không hardcode trong pipeline hoặc repo.
- Không ghi token/secret vào logs, exception message hoặc evidence payload.
- Redact PII, customer payload và nội dung incident nhạy cảm khi không cần.
- Lưu evidence theo classification và retention.
- Mã hóa khi truyền và khi lưu theo policy.
- Kiểm soát download/export và audit truy cập.

### Integrity và provenance

Để reviewer biết evidence đến từ đâu:

- Ghi source system, source record ID và collector identity.
- Lưu observed_at và collected_at riêng.
- Ghi collector version và schema version.
- Dùng immutable object version hoặc checksum khi phù hợp.
- Với attestation/signature, xác minh identity và trust chain theo policy.
- Giữ bản gốc hoặc link có thể truy xuất đến nguồn.
- Ghi mọi transform/enrichment có thể ảnh hưởng ý nghĩa dữ liệu.

Checksum chỉ phát hiện nội dung thay đổi so với giá trị tham chiếu; nó không tự chứng minh nguồn ban đầu là đúng. Provenance và access control vẫn cần thiết.

## Tạo ORR evidence pack tự động

Evidence pack nên được tạo theo service, release và thời điểm review. Nó cần có mục lục, trạng thái từng claim, link đến evidence gốc, phần thiếu và các quyết định/ngoại lệ còn mở.

### Cấu trúc gợi ý

1. **Service context:** service ID, owner, criticality, release, environment và scope.
2. **Readiness controls:** danh sách control, trạng thái và evidence mapping.
3. **Build/release:** source revision, test, artifact digest, approval và deployment.
4. **Runtime:** inventory, configuration, health, capacity và dependency.
5. **Reliability:** SLI/SLO, error budget, trend và observation window.
6. **Monitoring/on-call:** alert, route, test page, roster, runbook và escalation.
7. **Recovery:** backup, restore, RTO/RPO, failover và exercise.
8. **Security/access:** vulnerability, IAM, audit và exception.
9. **Incident/operations:** incident, known issue, action và support model.
10. **Risks/decisions:** residual risk, risk acceptance, approver và expiry.
11. **Evidence quality:** freshness, completeness, source health và limitation.
12. **Review outcome:** pass/fail/inconclusive, human comments và decision reference.

### Ví dụ trạng thái tổng hợp

| Control | Evidence | Freshness | Coverage | Kết quả |
|---|---|---|---|---|
| Artifact provenance | Build + registry + deployment digest | Current | 100% target | Pass |
| SLO readiness | SLI window và approved target | Current | Full production scope | Pass |
| Alert delivery | Test page và ACK | Current | Primary/secondary | Pass |
| Restore readiness | Restore test và integrity report | Stale | Critical database | Inconclusive |
| IAM review | Role/grant snapshot | Current | Production principals | Partial |

Trong ví dụ, không được hiển thị toàn bộ service là “ready” chỉ vì bốn trong năm control pass. Restore readiness còn inconclusive và IAM coverage partial; reviewer phải xem hard gate, risk và authority trước khi kết luận.

### Evidence pack là snapshot có thời điểm

Mỗi pack cần:

- Pack ID và generated_at.
- Service/release/change scope.
- Evidence schema/report version.
- Danh sách source và collection watermark.
- Record IDs, checksums hoặc immutable references.
- Missing/stale/error summary.
- Người tạo hoặc automation identity.
- Reviewer và decision reference khi được phê duyệt.

Khi source thay đổi sau khi pack được tạo, tạo snapshot mới hoặc revision; không âm thầm sửa pack đã dùng làm căn cứ cho quyết định trước đó.

## Ví dụ end-to-end: tự động thu evidence cho orders-api

Giả sử orders-api dùng Git, CI pipeline, container registry, Kubernetes, metrics platform, paging service, incident system và backup platform. ORR cần xác nhận release mới có thể được vận hành.

### Khi pipeline chạy

1. Pull request được merge; collector ghi commit SHA, reviewer approval và pipeline run ID.
2. Build hoàn tất; test summary, scan result, SBOM reference và image digest được phát.
3. Artifact được promote; promotion record liên kết digest với release ID.
4. Change được phê duyệt; deployment bắt đầu theo canary.
5. Deployment controller ghi target, batch, start/end và digest đang rollout.
6. Runtime collector xác minh digest và version trên tất cả target.
7. Smoke test và synthetic order flow tạo evidence sau cutover.

### Trong hypercare/operations

- Metrics collector lấy SLI/SLO theo observation window.
- Paging adapter lấy alert policy và test page delivery/ACK.
- Catalog adapter xác nhận service owner, criticality và roster reference.
- Incident adapter lấy incident mở, severity và current owner.
- Backup adapter lấy backup status và restore-test record.
- IAM adapter lấy role grants và access review status.
- Document adapter xác nhận runbook revision, approval và link.

### Khi tạo evidence pack

Evidence service ghép dữ liệu theo service ID, release ID và change ID. Nếu digest runtime không khớp digest được promote, tạo failed control. Nếu restore test đã quá freshness window, đánh dấu stale. Nếu incident API timeout, đánh dấu collection_error thay vì “không có incident”. Reviewer nhìn thấy nguồn, thời điểm và owner của từng gap.

### Xử lý một finding

Giả sử alert policy đã tồn tại nhưng không có test page record cho secondary on-call. Collector đánh dấu control là missing evidence. Operations owner nhận action để chạy test page có kiểm soát, sau đó adapter thu delivery và ACK event. Khi evidence hợp lệ được ingest, trạng thái control được tính lại; reviewer xác nhận kết quả và decision record liên kết đến evidence mới.

## Mẫu manifest cấu hình evidence collection

Một manifest có thể mô tả control cần thu, nguồn, chu kỳ và freshness:

~~~yaml
evidence_collection:
  service_id: svc-orders-prod
  owner: orders-service-owner
  schema_version: "1.0"
  controls:
    - control_id: ORR-RELEASE-001
      claim: deployed_artifact_matches_approved_release
      sources:
        - system: ci-platform
          record_type: build
        - system: artifact-registry
          record_type: artifact_digest
        - system: deployment-platform
          record_type: rollout
        - system: kubernetes-api
          record_type: runtime_image
      collection:
        mode: event_and_reconcile
        freshness_minutes: 60
      validation:
        required_fields:
          - source_record_id
          - observed_at
          - release_id
          - artifact_digest
        rules:
          - compare_approved_and_runtime_digest
          - verify_target_coverage

    - control_id: ORR-ALERT-002
      claim: critical_alert_reaches_oncall
      sources:
        - system: paging-platform
          record_type: alert_policy
        - system: paging-platform
          record_type: test_delivery
      collection:
        mode: scheduled
        freshness_hours: 24
      validation:
        required_fields:
          - policy_id
          - recipient
          - delivered_at
          - acknowledged_at
        rules:
          - recipient_matches_current_roster
          - acknowledgement_within_policy

    - control_id: ORR-RECOVERY-003
      claim: critical_data_can_be_restored
      sources:
        - system: backup-platform
          record_type: restore_test
      collection:
        mode: event_and_scheduled
        freshness_days: 90
      validation:
        required_fields:
          - restore_test_id
          - started_at
          - completed_at
          - integrity_result
        rules:
          - restore_within_approved_rto
          - data_integrity_passed
~~~

Manifest này chỉ là ví dụ. Freshness 60 phút, 24 giờ hoặc 90 ngày không phải policy chung; phải thay bằng chu kỳ được phê duyệt cho từng service/control. Cú pháp rule phải được triển khai trong validator và version hóa. Không cho phép manifest tự mở rộng quyền truy cập nguồn.

## Quy trình triển khai evidence automation

~~~mermaid
flowchart TD
    A[Liệt kê ORR claims và controls] --> B[Chỉ định source of record và owner]
    B --> C[Thiết kế schema và evidence contract]
    C --> D[Xây adapter theo least privilege]
    D --> E[Thu thử và đối chiếu record gốc]
    E --> F[Validate scope, provenance, freshness]
    F --> G{Evidence đáng tin cậy?}
    G -- Không --> H[Quarantine, finding và sửa adapter]
    H --> E
    G -- Có --> I[Lưu evidence và lập index]
    I --> J[Tạo evidence pack]
    J --> K[Human review và decision]
    K --> L[Theo dõi gap, action và source drift]
    L --> B
~~~

### Các bước thực hiện

1. **Chọn một service và một nhóm control:** ưu tiên release/artifact, SLO, alert hoặc backup có nguồn rõ.
2. **Xác định source of record:** chỉ định hệ thống có thẩm quyền cho từng thuộc tính, data owner và system owner.
3. **Thiết kế evidence contract:** schema, ID, timestamp, freshness, result và provenance.
4. **Tạo adapter read-only:** scope theo service/environment, có timeout, pagination, retry và audit.
5. **Đối chiếu dữ liệu:** so sánh output collector với record gốc và xác minh mapping.
6. **Thêm validation:** kiểm tra completeness, target coverage, digest, timestamp và freshness.
7. **Lưu trữ và lập index:** dùng immutable reference hoặc versioning theo policy.
8. **Tạo report:** hiển thị pass, fail, missing, stale, partial và collection error.
9. **Tích hợp workflow:** tạo finding/action có owner khi evidence thiếu hoặc control không đạt.
10. **Vận hành collector:** monitor health, source API, lag, failure rate, schema change và access.
11. **Mở rộng:** thêm control/source sau khi adapter đầu tiên có độ tin cậy và owner rõ.

Không tự động hóa mọi nguồn cùng lúc. Bắt đầu với các claim có giá trị cao, có source rõ và có cách xác minh độc lập.

## Vận hành collector như một dịch vụ production

Evidence collector cần được giám sát và có owner như các integration quan trọng khác.

Theo dõi:

- Collector job success/failure và execution duration.
- Source API latency, error rate, rate-limit và availability.
- Event ingestion lag và scheduled collection delay.
- Số record missing, duplicate, rejected hoặc quarantined.
- Schema validation failure theo source/version.
- Evidence freshness và control coverage.
- Evidence store availability, write latency và retention usage.
- Credential expiry, access denial và policy drift.
- Replay backlog và dead-letter queue age.

Đặt alert cho collector bị dừng, source không cập nhật, evidence store lỗi hoặc coverage giảm bất thường. Alert cần owner và runbook; một evidence service không được phép âm thầm ngừng thu thập rồi tiếp tục xuất report như bình thường.

### Idempotency và replay

Dùng khóa idempotency dựa trên source system, source record ID, record version hoặc event ID. Nếu webhook được gửi lại, collector không tạo bản evidence mới giả như một sự kiện khác. Nếu source record được cập nhật, lưu revision hoặc superseding relationship thay vì ghi đè mất lịch sử.

Replay phải:

- Có phạm vi thời gian và service cụ thể.
- Không làm thay đổi trạng thái production.
- Giữ source event ID và observed_at ban đầu.
- Ghi collected_at mới.
- Có giới hạn tốc độ và audit.
- Không tạo duplicate hoặc làm sai freshness.

## Quản trị thay đổi schema và tích hợp

API hoặc event schema của nguồn có thể thay đổi. Adapter phải có version và contract test để phát hiện thay đổi trước khi dữ liệu sai đi vào ORR.

Khi schema nguồn thay đổi:

- Ghi source schema version.
- Kiểm tra field bắt buộc và semantics.
- Không âm thầm ánh xạ field mới sang field cũ nếu ý nghĩa khác.
- Giữ tương thích với evidence lịch sử.
- Tạo finding khi adapter không hiểu version mới.
- Có owner và kế hoạch cập nhật.

Khi thay hệ thống nguồn, mapping từ source cũ sang source mới cần được phê duyệt. Không để một control có hai nguồn chuẩn cùng lúc nếu chưa định nghĩa precedence và thời điểm chuyển đổi.

## Chỉ số đánh giá hiệu quả

Đo lường nên phản ánh chất lượng evidence và giá trị vận hành, không chỉ số lượng record thu thập.

- **Evidence coverage:** tỷ lệ control bắt buộc có evidence hợp lệ.
- **Freshness compliance:** tỷ lệ evidence nằm trong freshness window.
- **Target coverage:** tỷ lệ component/resource trong scope được đối chiếu.
- **Collection reliability:** tỷ lệ lần thu thành công theo source.
- **Ingestion lag:** thời gian từ observed event đến khi evidence sẵn sàng.
- **Schema rejection rate:** tỷ lệ record bị từ chối hoặc quarantine.
- **Traceability:** tỷ lệ evidence có source ID, timestamp và canonical service/release ID.
- **Manual effort:** thời gian nhóm chuẩn bị evidence pack trước và sau tự động hóa.
- **Review turnaround:** thời gian từ khi evidence đầy đủ đến khi ORR có thể đưa ra quyết định.
- **False assurance:** số lần evidence pass nhưng kiểm tra sau đó phát hiện claim không đúng.
- **Action closure:** tỷ lệ gap do automation phát hiện được xử lý và xác minh đúng hạn.

Không đặt mục tiêu coverage 100% bằng cách đánh dấu N/A hoặc bỏ control khó. Theo dõi riêng missing, stale, partial, collection_error và accepted_risk để báo cáo phản ánh đúng trạng thái.

## Những sai lầm thường gặp

- **Thu thập mọi thứ không có control mapping:** nhiều log nhưng reviewer không biết chúng chứng minh điều gì.
- **Coi pipeline xanh là readiness:** bỏ qua runtime, business flow và operations.
- **Chỉ dùng một nguồn:** desired state hoặc deployment event không phản ánh runtime đầy đủ.
- **Không dùng immutable ID/digest:** ghép nhầm artifact, release hoặc target.
- **Gộp observed_at với collected_at:** dữ liệu cũ bị hiểu là mới.
- **Không có freshness policy:** evidence quá hạn vẫn được dùng.
- **Collection error bị hiểu thành zero record:** che giấu source outage hoặc quyền thiếu.
- **Retry không idempotent:** tạo duplicate evidence và kết quả sai.
- **Không xử lý pagination/cursor:** bỏ sót record trong nguồn lớn.
- **Cấp quyền collector quá rộng:** tạo đường truy cập nguy hiểm vào production.
- **Lưu secret hoặc PII trong evidence pack:** tăng rủi ro rò rỉ.
- **Không kiểm tra schema version:** source thay đổi khiến dữ liệu bị ánh xạ sai.
- **Tự động pass N/A hoặc missing:** che giấu control chưa được xác minh.
- **Không vận hành chính collector:** report tiếp tục hiển thị dù adapter đã ngừng chạy.
- **Không giữ lịch sử:** mất khả năng giải thích quyết định ORR trước đây.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên xác minh:

- Có mapping giữa ORR claim/control và evidence type cần thu.
- Mỗi source có system owner, data owner và quyền truy cập được phê duyệt.
- Evidence schema có service/release/control ID, source record ID, observed_at và collected_at.
- Collector có version, audit identity, least privilege và secret handling đúng policy.
- Pipeline evidence liên kết commit, build, test, artifact digest, approval và deployment.
- Runtime evidence xác minh target coverage và version thực tế.
- SLI/SLO có definition, target, window, unit và dữ liệu đủ đại diện.
- Alert evidence có policy, route, recipient, delivery và ACK.
- Backup/restore evidence có restore test và integrity validation phù hợp.
- Incident, IAM, vulnerability, change và ownership evidence lấy từ đúng nguồn chuẩn.
- Freshness, completeness, coverage và provenance được kiểm tra.
- Missing/stale/partial/inconclusive/collection_error không bị tự động coi là pass.
- Có retry, idempotency, pagination, checkpoint, replay và dead-letter handling.
- Source/schema change có contract validation và quy trình cập nhật adapter.
- Evidence store có access control, integrity, retention và khả năng truy xuất.
- ORR pack là snapshot có ID, generated_at, scope và danh sách source.
- Gap tự động tạo finding/action có owner, due date và verification.
- Collector có dashboard, alert, runbook và owner vận hành.
- Quyết định go/no-go và risk acceptance vẫn do đúng authority phê duyệt.

Nếu collector không chứng minh được dữ liệu đến từ nguồn nào, không bao phủ đúng target hoặc không phân biệt lỗi thu thập với trạng thái không có record, evidence automation chưa đủ tin cậy để hỗ trợ quyết định production. ORR cần ghi rõ control bị ảnh hưởng và điều kiện phải khắc phục.

## Duy trì evidence automation sau go-live

Service owner chịu trách nhiệm về claim và readiness criteria của service; control owner xác định bằng chứng được chấp nhận; source system owner duy trì API, event và chất lượng dữ liệu; integration/evidence platform owner vận hành collector, schema và evidence store; security/IAM kiểm soát identity và quyền; SRE/operations theo dõi freshness, source health và action; ORR authority sử dụng evidence để ra quyết định theo governance.

Sau mỗi thay đổi pipeline, registry, runtime, monitoring, paging, incident, IAM hoặc backup platform, kiểm tra adapter và mapping có còn đúng không. Định kỳ review freshness policy, schema, access, retention và control coverage. Khi service đổi owner, release process hoặc architecture, cập nhật manifest và evidence pack scope. Khi collector lỗi, thông báo rõ control nào không thể kết luận; không phát hành báo cáo readiness giả định mọi thứ đều đạt.

Tự động hóa thu thập bằng chứng từ pipeline và hệ thống vận hành giúp giảm thao tác thủ công, tăng khả năng truy vết và phát hiện sớm khoảng trống readiness. Khi claim được ánh xạ tới source có thẩm quyền, evidence có schema/provenance/freshness rõ, collector được vận hành an toàn và các trạng thái thiếu hoặc lỗi được hiển thị trung thực, ORR có thể dựa trên dữ liệu nhất quán để quyết định và tiếp tục theo dõi dịch vụ sau go-live.
