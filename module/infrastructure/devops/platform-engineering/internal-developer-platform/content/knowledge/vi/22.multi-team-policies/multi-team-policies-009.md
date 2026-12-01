# Đối chiếu bằng chứng tuân thủ với trạng thái thực tế

## 1. Vì sao IDP phải đối chiếu bằng chứng với trạng thái thực tế?

**Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những **lộ trình chuẩn (golden paths)**. Nền tảng thường có policy engine, service catalog, workflow controllers, IaC pipelines, Kubernetes, cloud accounts, secrets managers, databases và observability systems. Các thành phần này tạo ra nhiều loại dữ liệu về cấu hình, quyền, deployment và vận hành.

Một policy có thể yêu cầu production database phải bật encryption, chỉ dùng approved region, có backup và được gắn owner. IaC plan có thể khai báo các điều kiện đó; API response có thể nói provisioning thành công; catalog có thể hiển thị trạng thái compliant. Nhưng resource thực tế có thể đã bị sửa thủ công, provider có thể áp dụng cấu hình khác, controller có thể chưa reconcile xong, hoặc bằng chứng thu thập đã quá cũ.

Vì vậy, **policy declaration, deployment intent, evidence và observed runtime state là những lớp thông tin khác nhau**. Một IDP đáng tin cậy phải đối chiếu chúng theo thời gian, nguồn và phạm vi cụ thể.

Ví dụ:

- IaC khai báo database có encryption, nhưng provider inventory quan sát encryption đang tắt.
- Kubernetes manifest có NetworkPolicy, nhưng policy bị xóa trực tiếp sau deployment.
- Service catalog nói owner là checkout-backend, nhưng cloud tag và alert routing vẫn trỏ tới team cũ.
- CI security scan pass trên image digest A, nhưng production đang chạy digest B.
- Backup job báo success, nhưng restore test không chứng minh dữ liệu có thể phục hồi.
- Evidence collector mất kết nối, dashboard vẫn giữ trạng thái PASS từ lần kiểm tra hôm qua.
- Một exception đã hết hạn nhưng compliance dashboard vẫn dùng approval cũ để đánh dấu resource compliant.

Bài **“Đối chiếu bằng chứng tuân thủ với trạng thái thực tế”** thuộc chương **Chính sách đa nhóm** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Bài học tập trung vào mô hình evidence, desired/observed state, freshness, integrity, continuous evaluation, drift detection và remediation. Mục tiêu là giúp tổ chức biết control nào đang được đáp ứng, dựa trên bằng chứng nào, ở thời điểm nào và ai chịu trách nhiệm xử lý khi có sai lệch.

Sau bài học, người đọc có thể:

1. Phân biệt policy intent, configuration, attestation, evidence và runtime observation.
2. Thiết kế evidence record gắn với control, resource, tenant, source, timestamp và provenance.
3. Đối chiếu desired state với observed state qua nhiều provider và workload.
4. Phân loại PASS, FAIL, UNKNOWN, STALE, NOT_APPLICABLE và EXCEPTION_ACTIVE.
5. Đánh giá freshness, completeness, integrity và confidence của bằng chứng.
6. Xây dựng continuous compliance bằng event-driven checks và periodic reconciliation.
7. Quản lý drift, exceptions, remediation và evidence retention.
8. Thiết kế API, dashboard, audit, SLO và test cho governance đa nhóm.

> **Nguyên tắc:** Một control chỉ được đánh giá PASS khi có bằng chứng phù hợp, đủ mới, đúng đối tượng và có thể xác minh nguồn. Thiếu bằng chứng không đồng nghĩa đã chứng minh tuân thủ.

## 2. Phân biệt policy, desired state, observed state và evidence

Những khái niệm này thường bị gộp vào một trường status, dẫn đến dashboard dễ gây hiểu nhầm.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Policy | Quy tắc cần đáp ứng | Production DB phải bật encryption |
| Desired state | Cấu hình mong muốn đã được chấp thuận | IaC khai báo encryption=true |
| Applied state | Cấu hình mà deployment/controller đã yêu cầu áp dụng | Provider update operation hoàn tất |
| Observed state | Trạng thái được đọc trực tiếp từ hệ thống thực | Provider API trả encryptionEnabled=false |
| Evidence | Dữ liệu chứng minh một assertion | API response, signed attestation, scan result |
| Evaluation | Kết quả đối chiếu evidence với control | FAIL vì observed encryption=false |
| Finding | Sai lệch hoặc thiếu bằng chứng cần xử lý | Database encryption drift |
| Remediation | Hành động khắc phục có kiểm soát | Bật encryption sau change approval |

### 2.1. Desired không phải observed

IaC plan là ý định trước khi apply. Apply success là bằng chứng operation đã hoàn tất theo provider response, nhưng chưa chắc chứng minh resource cuối cùng đang ở trạng thái mong muốn. Cần đọc lại resource hoặc dùng provider event/attestation có semantics đủ mạnh.

### 2.2. Observed không phải lúc nào cũng là sự thật đầy đủ

Provider API có thể trả một phần thuộc tính, cache có thể stale, telemetry có sampling, và collector có thể không có quyền đọc field cần thiết. Vì vậy observed state phải kèm source, time, coverage và limitations.

### 2.3. Evidence không tự tạo ra compliance

Một log line nói “backup success” chỉ chứng minh một event đã được ghi nhận. Nó không chứng minh backup còn giữ, có thể restore, đúng database, đúng retention hoặc nằm trong region được phép. Control cần định nghĩa chính xác assertion nào được xem là đủ.

### 2.4. Một status tổng hợp không được che chi tiết

Service có thể có 20 controls: 18 PASS, 1 FAIL, 1 UNKNOWN. Hiển thị một badge COMPLIANT sẽ che mất rủi ro. Dashboard cần giữ kết quả theo control và chỉ tính aggregate theo quy tắc minh bạch.

## 3. Evidence model: control, subject, assertion và source

Evidence model nên có cấu trúc đủ để trả lời ai, cái gì, ở đâu, khi nào, dựa trên dữ liệu nào và quyết định ra sao.

### 3.1. Các thành phần

| Thành phần | Mô tả | Ví dụ |
| --- | --- | --- |
| Control | Yêu cầu được đánh giá | db.encryption.required |
| Subject | Đối tượng chịu control | Resource logical ID của PostgreSQL |
| Scope | Organization/tenant/team/environment | checkout/staging |
| Assertion | Mệnh đề có thể kiểm tra | encryptionEnabled=true |
| Evidence source | Hệ thống cung cấp dữ liệu | Cloud provider API |
| Evidence artifact | Bản ghi hoặc tài liệu cụ thể | Response snapshot, signed report |
| Observation time | Thời điểm nguồn quan sát | observedAt |
| Collection time | Thời điểm collector lấy dữ liệu | collectedAt |
| Evaluator | Logic và version đánh giá | policy-bundle v17 |
| Decision | Kết quả đối chiếu | PASS/FAIL/UNKNOWN |
| Finding | Việc cần xử lý | Encryption drift |
| Remediation | Action hoặc workflow sửa sai | Re-enable encryption |

### 3.2. Một control có thể cần nhiều evidence

Ví dụ control “database có backup và có thể phục hồi” có thể yêu cầu:
- Backup configuration đang bật.
- Backup job thành công trong window quy định.
- Recovery point nằm trong retention.
- Restore test gần nhất thành công.
- Evidence thuộc đúng database/resource.
- Backup storage nằm trong approved region.
- Restore test không dùng dữ liệu sai hoặc môi trường không tương đương.

Chỉ một trường backupEnabled=true không đủ chứng minh toàn bộ control.

### 3.3. Evidence phải gắn đúng subject

Evidence của staging database không chứng minh production database compliant. Evidence của image digest A không chứng minh deployment đang chạy digest B an toàn. Resource ID, tenant ID, environment, region và immutable identifiers cần được bind vào evidence.

### 3.4. Control có thể có nhiều assertions

Một control bundle có thể gồm nhiều assertions với quan hệ AND/OR. Ví dụ:
- AND: encryption bật và key thuộc approved key ring.
- OR: backup được provider-native hoặc approved external system thực hiện.
- Threshold: restore test thành công trong 30 ngày.
- Temporal: không có public ingress trong mọi observation hợp lệ của cửa sổ kiểm tra.

Policy author phải định nghĩa semantics thay vì để evaluator tự suy diễn.

## 4. Phân loại evidence theo nguồn và mức độ tin cậy

Các nguồn evidence có đặc tính và giới hạn khác nhau.

| Nguồn | Evidence thường cung cấp | Giới hạn cần hiểu |
| --- | --- | --- |
| IaC source/plan | Desired config, planned diff | Chưa chứng minh apply hoặc runtime |
| CI pipeline | Build/test/scan result | Phải bind commit, artifact digest và pipeline identity |
| Deployment controller | Applied revision, rollout status | Có thể chưa phản ánh provider-side drift |
| Cloud provider API | Config và resource state | API field coverage, cache/freshness, permission |
| Kubernetes API | Object spec/status | Không chứng minh mọi node/network dataplane đã hội tụ |
| Runtime telemetry | Behavior, traffic, health | Sampling, missing data, cardinality |
| Security scanner | Vulnerability/config findings | Scan scope, signature, database version |
| Identity provider | Principal/group state | Cache và propagation delay |
| Backup/restore system | Backup jobs và restore results | Phải kiểm tra resource, recovery point và retention |
| Audit log | Actor/action/time | Không nhất thiết chứng minh outcome cuối cùng |
| Signed attestation | Claim do identity xác nhận | Phải verify signer, subject, predicate và trust policy |
| Human approval | Quyết định có thẩm quyền | Không thay bằng chứng trạng thái thực |

### 4.1. Evidence từ source code và pipeline

Source manifest có thể chứng minh một cấu hình được yêu cầu trong commit cụ thể. Cần lưu commit SHA, repository, branch/protection context, pipeline run ID, artifact digest và signer identity. Không chỉ lưu tên pipeline hoặc link không ổn định.

### 4.2. Evidence từ provider

Provider response cần có account/project, region, external resource ID, API version, observedAt và collector identity. Nếu API chỉ trả desired config chứ không trả effective state, control phải thể hiện giới hạn đó.

### 4.3. Evidence từ runtime

Runtime evidence có thể là network flow, pod security context, encryption handshake, policy enforcement events hoặc workload health. Cần nêu sampling interval, aggregation window, dropped events và blind spots.

### 4.4. Human approval là decision evidence

Approval chứng minh một authority đã quyết định cho phép hành động trong phạm vi nhất định. Nó không chứng minh resource đã được cấu hình đúng, exception còn hiệu lực hoặc compensating controls đang hoạt động.

## 5. Evidence record và provenance

Một evidence record nên là một object có schema, nguồn, thời điểm và integrity metadata.

### 5.1. JSON minh họa

~~~json
{
  "evidenceId": "ev-8821",
  "controlId": "db.encryption.required",
  "subject": {
    "tenantId": "tnt-checkout",
    "resourceLogicalId": "tnt-checkout/checkout-api/prod/postgres",
    "providerExternalId": "db-91",
    "environment": "production"
  },
  "assertion": {
    "name": "encryptionEnabled",
    "operator": "equals",
    "expected": true,
    "observed": true
  },
  "source": {
    "system": "cloud-provider-api",
    "account": "prod-account-01",
    "region": "ap-southeast-1",
    "apiVersion": "v3"
  },
  "observedAt": "2026-12-01T08:30:00Z",
  "collectedAt": "2026-12-01T08:30:04Z",
  "collector": "compliance-observer",
  "schemaVersion": "v1",
  "integrity": {
    "digest": "sha256:example-digest",
    "signatureRef": "sig-ev-8821"
  }
}
~~~

Giá trị trên chỉ là dữ liệu minh họa. Production schema cần định nghĩa canonical serialization, digest algorithm, signature trust, evidence retention và access control.

### 5.2. Các trường nên có

- Evidence ID duy nhất.
- Control ID và control version.
- Subject/resource identity.
- Tenant/organization/environment scope.
- Assertion name, expected và observed values.
- Source system, account, region, API version.
- observedAt và collectedAt.
- Collector identity và permission scope.
- Schema version và evaluator compatibility.
- Evidence digest/signature hoặc immutable storage reference.
- Freshness/validity window.
- Collection errors, coverage và limitations.
- Correlation ID, operation ID hoặc deployment revision.

### 5.3. Provenance theo field

Một resource snapshot có thể lấy encryption từ provider API, owner từ service catalog, classification từ data catalog và runtime network state từ flow telemetry. Mỗi assertion cần provenance riêng; không gán một source chung cho toàn bộ snapshot.

### 5.4. Tách evidence artifact khỏi evaluation result

Evidence artifact là dữ liệu thu thập được. Evaluation result là quyết định của evaluator ở một thời điểm với policy version cụ thể. Khi policy thay đổi, có thể đánh giá lại cùng evidence nếu evidence còn phù hợp; không sửa evidence gốc để làm thay đổi kết quả lịch sử.

## 6. Freshness: bằng chứng mới đến đâu thì còn giá trị?

Evidence có thể đúng tại thời điểm thu thập nhưng không còn đúng hiện tại. Encryption state có thể đổi, owner có thể chuyển, firewall rule có thể bị sửa và certificate có thể hết hạn.

### 6.1. Các khái niệm thời gian

- observedAt: thời điểm source quan sát trạng thái.
- collectedAt: thời điểm collector lấy dữ liệu.
- evaluatedAt: thời điểm policy evaluator ra quyết định.
- validUntil: thời điểm evidence không còn đủ mới cho control.
- receivedAt: thời điểm evidence được đưa vào registry.
- lastSuccessfulObservation: lần gần nhất source trả dữ liệu hợp lệ.

Không dùng collectedAt thay observedAt. Một collector có thể lấy lại snapshot cũ từ cache.

### 6.2. Freshness window theo control

| Control | Ví dụ freshness window | Lý do |
| --- | --- | --- |
| Owner/team binding | Vài phút đến một giờ | Membership/transfer có thể đổi |
| Production encryption | Vài phút hoặc event-driven | Thay đổi có rủi ro cao |
| Runtime network exposure | Liên tục hoặc vài phút | Exposure có thể đổi nhanh |
| Vulnerability scan | Theo release hoặc hàng ngày | Scanner DB thay đổi |
| Backup job | Theo lịch backup | Phải chứng minh trong window |
| Restore test | Theo policy, ví dụ 30 ngày | Chứng minh khả năng phục hồi định kỳ |
| Cost allocation | Theo billing export cycle | Provider billing thường trễ |
| Certificate expiry | Theo giờ hoặc event-driven | Gần hạn cần cảnh báo sớm |

Đây là ví dụ. Control owner phải xác định freshness dựa trên tốc độ thay đổi, impact và khả năng quan sát.

### 6.3. Freshness không giống tuổi của file

Evidence mới upload có thể chứa snapshot cũ. Kiểm tra source observation time, source version và collection method. Nếu source không cung cấp timestamp đáng tin, ghi rõ giới hạn và dùng conservative validity.

### 6.4. Stale không có nghĩa FAIL

Evidence quá cũ nên chuyển STALE hoặc UNKNOWN theo control semantics. Không khẳng định resource đang sai nếu chưa quan sát được; cũng không giữ PASS vô hạn dựa trên bằng chứng cũ.

## 7. Desired state và observed state: mô hình đối chiếu

Một resource cần ít nhất ba góc nhìn:
- Desired: cấu hình/policy đã được chấp thuận.
- Applied: operation/controller đã yêu cầu áp dụng gì.
- Observed: provider/runtime hiện đang cho thấy gì.

### 7.1. State matrix

| Desired | Applied | Observed | Diễn giải |
| --- | --- | --- | --- |
| Compliant | Compliant | Compliant | Có thể PASS nếu evidence đủ mới |
| Compliant | Pending | Unknown | Đang rollout, chưa kết luận |
| Compliant | Compliant | Non-compliant | Drift hoặc provider behavior sai |
| Non-compliant | Non-compliant | Non-compliant | Intent và actual đều vi phạm |
| Compliant | Unknown | Compliant | Observed có thể đúng, nhưng cần hiểu nguồn applied |
| Unknown | Compliant | Compliant | Thiếu desired baseline, chưa đánh giá đầy đủ |
| Compliant | Failed | Compliant | Có thể resource cũ vẫn tốt; operation cần điều tra |
| Compliant | Compliant | Stale | Cần thu thập lại |

### 7.2. Không so sánh khác semantics

Desired field encryption=true có thể biểu diễn cấu hình yêu cầu encryption at rest; observed field providerEncryptionEnabled=true có thể chỉ phản ánh một lớp storage. Phải xác định hai field cùng ý nghĩa, cùng resource và cùng phạm vi trước khi so sánh.

### 7.3. Desired state phải versioned

Lưu policy version, IaC revision, template version và deployment revision. Khi desired state đổi, không đánh giá observed state theo baseline cũ một cách âm thầm.

### 7.4. Partial convergence

Controller có thể cập nhật nhiều bước: tạo key, gắn key, bật encryption, verify. Trong thời gian chuyển tiếp, state có thể PARTIALLY_APPLIED. Control cần grace period có giới hạn và không cho phép kéo dài vô thời hạn.

## 8. Evaluation outcomes: PASS, FAIL, UNKNOWN và các trạng thái khác

Một hệ thống compliance không nên chỉ có boolean.

| Outcome | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| PASS | Evidence đủ mới và assertion đáp ứng control | Provider xác nhận encryption bật |
| FAIL | Evidence hợp lệ chứng minh assertion không đáp ứng | Public ingress đang mở trái policy |
| UNKNOWN | Không đủ thông tin để kết luận | Provider API không truy cập được |
| STALE | Evidence đã vượt freshness window | Snapshot encryption từ hôm qua |
| NOT_APPLICABLE | Control không áp dụng theo scope đã xác minh | Backup control không áp dụng cho stateless service |
| EXCEPTION_ACTIVE | Control được miễn theo exception hợp lệ | Quota exception đang trong hạn |
| PENDING | Đang chờ operation hoặc evidence | Deployment chưa rollout xong |
| ERROR | Evaluator/collector gặp lỗi kỹ thuật | Schema parse failure |
| CONFLICT | Các nguồn authority mâu thuẫn | Registry và provider owner khác nhau |

### 8.1. FAIL cần bằng chứng dương tính

Ví dụ provider API trả encryption=false là bằng chứng FAIL nếu API field có semantics phù hợp. Provider API timeout không phải bằng chứng encryption=false; đó là UNKNOWN/ERROR.

### 8.2. UNKNOWN cần có owner và deadline

UNKNOWN kéo dài cũng là rủi ro. Dashboard nên chỉ rõ thiếu source nào, lần thành công gần nhất, người xử lý và thời hạn khôi phục quan sát.

### 8.3. NOT_APPLICABLE phải có lý do

Không cho service tự gắn notApplicable=true. Evaluator phải chứng minh scope exclusion dựa trên resource type/architecture metadata authoritative và policy rule.

### 8.4. Aggregate status phải minh bạch

Ví dụ aggregate có thể là:
- NON_COMPLIANT nếu có critical FAIL.
- NEEDS_ATTENTION nếu có STALE/UNKNOWN quan trọng.
- COMPLIANT nếu mọi required controls PASS hoặc có exception hợp lệ theo policy.
- NOT_ASSESSED nếu chưa đủ control coverage.

Không che UNKNOWN bằng cách tính trung bình phần trăm PASS.

## 9. Continuous compliance: event-driven và periodic evaluation

Một lần scan trước deployment không thể bảo đảm resource vẫn compliant sau vài ngày. Cần kết hợp event-driven evaluation và periodic reconciliation.

### 9.1. Event-driven triggers

- Resource created/updated/deleted.
- Policy bundle changed.
- Ownership transfer.
- Provider configuration event.
- Kubernetes admission/update.
- Deployment revision changed.
- IAM/group membership changed.
- Exception approved/revoked/expired.
- Backup/restore event.
- Vulnerability scan published.
- Runtime exposure alert.

Event-driven checks giảm detection latency, nhưng có thể miss event hoặc nhận duplicate/out-of-order events.

### 9.2. Periodic reconciliation

Chạy scan định kỳ để:
- Tìm resource bị thay đổi ngoài event pipeline.
- Kiểm tra event bị mất.
- Refresh evidence hết freshness.
- Re-evaluate khi policy thay đổi.
- Reconcile provider inventory với registry.
- Xác nhận remediation đã thực sự hoàn tất.

### 9.3. Kết hợp hai cơ chế

Event-driven evaluation phát hiện nhanh; periodic scan phát hiện khoảng trống. Không xem webhook là nguồn tuyệt đối vì provider event có thể trễ, duplicate hoặc mất.

### 9.4. Điều phối tải collector

Evidence collection cũng tiêu thụ provider API, database connections và telemetry capacity. Dùng per-tenant concurrency/rate limits, jitter, pagination, incremental scans và priority cho critical resources. Không để compliance scanner trở thành noisy neighbor.

~~~mermaid
sequenceDiagram
    participant Source as Provider / Runtime
    participant Collector as Evidence Collector
    participant Store as Evidence Registry
    participant Eval as Policy Evaluator
    participant Owner as Resource Owner
    Source->>Collector: Observed state and source version
    Collector->>Store: Publish signed, scoped evidence
    Store->>Eval: Evidence + provenance + freshness
    Eval->>Eval: Evaluate control version
    alt Control passes
        Eval->>Store: Record PASS with validUntil
    else Drift or missing evidence
        Eval->>Owner: Open finding with reason and evidence refs
        Owner->>Source: Approved remediation
        Source->>Collector: New observed state
        Collector->>Store: Publish post-change evidence
        Store->>Eval: Re-evaluate
    end
~~~

## 10. Evidence pipeline và kiến trúc tham khảo

~~~mermaid
flowchart TD
    Sources["IaC / CI / Cloud / Kubernetes / Runtime / Identity"] --> Collectors["Scoped evidence collectors"]
    Collectors --> Normalize["Normalize and validate evidence"]
    Normalize --> Store["Immutable evidence store"]
    Store --> Evaluator["Versioned policy evaluator"]
    Policy["Policy registry and control definitions"] --> Evaluator
    Registry["Service/resource registry"] --> Evaluator
    Evaluator --> Results["Control evaluations and findings"]
    Results --> Dashboard["Tenant and platform dashboards"]
    Results --> Workflow["Remediation / exception workflow"]
    Workflow --> Changes["Approved changes and operations"]
    Changes --> Sources
    Results --> Audit["Audit and reporting"]
    Scheduler["Event triggers + periodic scheduler"] --> Collectors
~~~

Kiến trúc có thể triển khai thành nhiều service hoặc một control plane. Các trách nhiệm cần tách rõ:
- Collector lấy evidence bằng identity có scope.
- Normalizer kiểm tra schema, subject và provenance.
- Evidence store giữ bản ghi và integrity.
- Policy evaluator áp đúng version/control.
- Finding service theo dõi lifecycle.
- Workflow service thực hiện remediation/exception.
- Dashboard hiển thị trạng thái và freshness.

### 10.1. Evidence collector không quyết định policy

Collector nên thu thập và mô tả facts. Evaluator áp control logic. Điều này giúp cùng một evidence được đánh giá lại khi policy version đổi và tránh collector tự gán PASS.

### 10.2. Registry là nguồn identity

Evaluator cần nối provider external ID với logical resource, tenant, service và environment. Không chỉ match theo display name hoặc tag không được xác minh.

### 10.3. Evidence store và result store khác nhau

Evidence store giữ artifact gốc và provenance; result store giữ evaluation, finding và current status. Có thể tái tạo result từ evidence còn hợp lệ và policy version tương ứng.

## 11. Thu thập evidence an toàn và có giới hạn

### 11.1. Least privilege cho collector

Mỗi collector chỉ đọc đúng account, project, namespace, resource type và fields cần thiết. Không cấp quyền admin global chỉ để scan compliance.

### 11.2. Phân vùng tenant

Collector có thể chạy bằng central identity nhưng phải filter/authorize ở backend và ghi tenant context được xác minh. Không cho một tenant đọc raw evidence của tenant khác qua API hoặc dashboard.

### 11.3. Rate limit và pagination

- Giới hạn provider API calls theo account/region/service.
- Dùng pagination và checkpoint.
- Có incremental cursor nếu source hỗ trợ.
- Dùng jitter để tránh tất cả collectors chạy cùng lúc.
- Có retry budget và backoff.
- Ưu tiên critical controls khi provider quota thiếu.

### 11.4. Collection failures

Ghi lỗi source, retryability, permission scope, lastSuccessfulObservation và nextAttemptAt. Không chuyển failure thành empty result. Empty result có thể mang nghĩa “không có resource” hoặc “collector không đọc được”; hai trường hợp phải phân biệt.

### 11.5. Snapshot consistency

Nếu lấy nhiều API calls trong vài phút, resource có thể đổi giữa các lần đọc. Snapshot nên ghi collection window, source versions và partial consistency. Với control critical, có thể cần read-after-write hoặc recheck cuối trước khi ra quyết định.

## 12. Evidence integrity, authenticity và chain of custody

Evidence có giá trị khi có thể chứng minh không bị sửa, đến từ nguồn đáng tin và gắn với đúng subject.

### 12.1. Integrity controls

- Canonical serialization trước khi digest.
- Hash/digest cho artifact.
- Signature hoặc trusted storage controls.
- Immutable/append-only retention khi cần.
- Collector identity và key rotation.
- Access logs cho read/export.
- Schema validation.
- Tamper detection và backup.

### 12.2. Verify signed attestations

Một attestation cần kiểm tra:
- Signer identity và trust root.
- Signature validity và key status.
- Subject digest/resource identity.
- Predicate type và semantics.
- IssuedAt/expiry.
- Build/deploy context.
- Policy trust rules.

Một file JSON có trường signed=true không phải signed attestation. Phải verify chữ ký và trust chain.

### 12.3. Chain of custody

Lưu ai/collector nào thu thập, qua pipeline nào, normalize ra sao, artifact được lưu ở đâu, ai truy cập và evaluator nào dùng nó. Khi evidence được export cho audit, cần biết bản export tương ứng với artifact/version nào.

### 12.4. Integrity không đảm bảo correctness

Hash chứng minh artifact không đổi kể từ lúc hash, không chứng minh source đúng, collector không bị compromise hoặc assertion có semantics đúng. Cần trust source, independent verification và control design.

## 13. Mapping controls với evidence

Control catalog nên định nghĩa evidence contract cụ thể.

| Control | Required evidence | Evaluation rule | Freshness ví dụ |
| --- | --- | --- | --- |
| Production DB encryption | Provider config + key reference | Enabled và approved key | 5 phút |
| Private networking | Provider endpoint config + network policy | Không có public path trái policy | 5 phút |
| Approved region | Provider observed region | Region nằm allowlist | Khi create và định kỳ |
| Owner metadata | Registry binding + provider tags | Owner active, tags match | 1 giờ |
| Vulnerability baseline | Signed scan + image digest | Không có critical finding chưa xử lý | Theo release/24 giờ |
| Backup | Config + job result + restore test | Backup recent, restore test trong window | Theo lịch |
| Secret rotation | Secret version/rotation evidence | Version và age trong policy | 1 giờ |
| Audit logging | Provider audit config + ingestion health | Enabled và events đến sink | 5 phút |
| Runtime policy | Admission/agent/flow evidence | Required enforcement active | Liên tục/5 phút |
| Certificate validity | Certificate chain and expiry | Valid, trusted, đủ thời gian còn lại | 5 phút |

Các freshness windows là ví dụ. Control owner cần xác định dựa trên risk và nguồn evidence. Một control có thể cần nhiều nguồn độc lập để đạt assurance phù hợp.

### 13.1. Evidence contract phải có negative cases

Ví dụ encryption control cần xác định:
- Field absent.
- API permission denied.
- Resource not found.
- Provider returns stale snapshot.
- Key reference unknown.
- Encryption enabled nhưng key bị disabled.
- Resource đang ở transition.
- Evidence subject không khớp.

Không chỉ viết điều kiện PASS.

### 13.2. Control ownership

Mỗi control cần owner, reviewer, severity, scope, evaluation version, evidence requirements, freshness, exception eligibility và remediation guidance. Không để policy rule không có người chịu trách nhiệm.

## 14. Drift detection: phát hiện desired và observed lệch nhau

Drift là khác biệt giữa trạng thái mong muốn đã được chấp thuận và trạng thái thực tế. Không phải mọi khác biệt đều vi phạm; một số thay đổi được provider chuẩn hóa hoặc do controller reconcile.

### 14.1. Phân loại drift

- Configuration drift: encryption, network, retention hoặc replica count khác desired.
- Ownership drift: owner/team/tenant tags khác registry.
- Version drift: image digest hoặc deployment revision khác approved artifact.
- Permission drift: IAM role/grant thay đổi.
- Runtime drift: workload có process/behavior khác baseline.
- Inventory drift: resource tồn tại nhưng không có registry binding hoặc ngược lại.
- Evidence drift: evidence source/version không còn phản ánh current state.
- Policy drift: resource chưa được đánh giá theo control version mới.

### 14.2. Drift severity

| Severity | Ví dụ | Phản ứng |
| --- | --- | --- |
| Critical | Public access trái policy, encryption off cho restricted data | Alert/containment theo runbook |
| High | Owner binding sai, privileged permission ngoài scope | Triage khẩn và hạn chế action |
| Medium | Backup retention lệch hoặc tag cost thiếu | Remediation trong SLA |
| Low | Description/docs URL stale | Owner task |

Severity cần gắn với impact, exposure và data classification, không chỉ loại field.

### 14.3. Drift không được sửa bằng last-write-wins

Nếu GitOps, cloud console và controller cùng thay một field, cần xác định source authority và ownership. Không để reconciliation loop ghi đè qua lại. Một field nên có một writer authoritative hoặc một conflict resolution protocol rõ.

### 14.4. Tách drift với transient convergence

Sau apply, observed state có thể chưa kịp hội tụ. Có thể có bounded grace period và retry, nhưng phải có deadline. Khi quá hạn vẫn không đạt, tạo finding. Grace period không được che critical exposure.

## 15. Remediation: từ finding tới trạng thái đã xác minh

Một finding chỉ đóng khi có evidence mới chứng minh control đã đạt hoặc có disposition hợp lệ.

### 15.1. Finding lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> TRIAGED
    TRIAGED --> REMEDIATION_PLANNED
    REMEDIATION_PLANNED --> IN_PROGRESS
    IN_PROGRESS --> VERIFYING
    VERIFYING --> RESOLVED: Fresh evidence passes
    VERIFYING --> OPEN: Still failing
    OPEN --> EXCEPTIONED: Valid exception approved
    EXCEPTIONED --> OPEN: Exception expires or revoked
    TRIAGED --> ACCEPTED_RISK: Authorized risk acceptance
    ACCEPTED_RISK --> OPEN: Review date reached or conditions change
    RESOLVED --> CLOSED
~~~

Tên state có thể khác, nhưng cần tách remediation đã chạy khỏi remediation đã được xác minh.

### 15.2. Remediation workflow

1. Tạo finding với control, subject, evidence và severity.
2. Resolve owner từ authoritative registry.
3. Xác định impact và affected tenants/resources.
4. Chọn auto-remediation hoặc manual workflow theo risk.
5. Tạo change/operation có approval nếu cần.
6. Thực thi bằng scoped identity.
7. Thu thập evidence mới sau thay đổi.
8. Re-evaluate control.
9. Chỉ đóng finding khi kết quả và evidence đạt.
10. Lưu audit và outcome.

### 15.3. Auto-remediation cần guardrails

Có thể tự thêm required label hoặc khôi phục một policy setting an toàn. Nhưng bật encryption, rotate key, đổi network route hoặc xóa public endpoint có thể gây downtime. Cần:
- Risk classification.
- Precondition checks.
- Dry-run/diff.
- Approval hoặc maintenance window.
- Idempotency.
- Rollback/compensation.
- Post-change verification.
- Stop condition nếu observed state bất ngờ.

### 15.4. Không đóng finding khi chỉ có operation success

Operation thành công là evidence về workflow, không nhất thiết là evidence control đã pass. Thu thập lại observed state từ nguồn phù hợp và dùng freshness window của control.

## 16. Exceptions và risk acceptance trong compliance evaluation

Exception cho phép một control được miễn trong phạm vi/time đã duyệt. Risk acceptance ghi nhận quyết định chấp nhận rủi ro. Hai khái niệm liên quan nhưng không đồng nghĩa.

### 16.1. Exception record phải bind với control

Cần:
- Control ID/version.
- Subject/resource/tenant scope.
- Requested và approved values.
- Reason/evidence.
- Requester và approver authority.
- EffectiveFrom và expiresAt.
- Compensating controls.
- Usage limits.
- Review/renewal conditions.

### 16.2. Exception không làm observed state biến thành PASS

Ví dụ public endpoint vẫn đang mở. Exception có thể khiến evaluation kết quả EXCEPTION_ACTIVE hoặc PASS_WITH_EXCEPTION theo policy reporting, nhưng raw observed assertion vẫn phải là public=true. Không ghi đè evidence để làm như public access không tồn tại.

### 16.3. Expiry và revoke

Khi exception hết hạn hoặc bị revoke:
- Re-evaluate control.
- Mở lại finding nếu observed state vẫn vi phạm.
- Chặn future operations sử dụng exception.
- Xác định remediation và resource lifecycle.
- Giữ lịch sử decision và evidence cũ.

### 16.4. Risk acceptance không xóa finding

Có thể có trạng thái ACCEPTED_RISK với approver, scope, rationale và review date. Báo cáo phải thể hiện đây là rủi ro được chấp nhận, không phải control đã tuân thủ.

## 17. Multi-team governance: ai sở hữu control, evidence và remediation?

Một control có thể liên quan nhiều nhóm:
- Platform team sở hữu collector hoặc shared cluster.
- Product team sở hữu service và runtime config.
- Security team sở hữu control definition.
- Data owner xác nhận classification.
- Finance sở hữu cost mapping.
- Cloud team sở hữu provider account.
- Audit/compliance team tiêu thụ evidence và báo cáo.

### 17.1. Phân biệt các vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| Control owner | Định nghĩa control, severity và evidence contract |
| Evidence source owner | Bảo đảm source data và API semantics |
| Collector operator | Thu thập evidence với least privilege |
| Resource owner | Xử lý finding cho resource |
| Policy evaluator owner | Bảo đảm evaluation logic/version |
| Exception approver | Duyệt trong authority |
| Auditor | Kiểm tra evidence/audit trong scope |
| Platform governance | Giải quyết ownership conflict và shared control gaps |

### 17.2. Finding phải route theo ownership hiện hành

Không route chỉ dựa trên provider tag nếu tag có thể stale. Resolve resource logical ID sang service catalog/team directory. Nếu owner unknown/conflict, route tới governance/platform stewardship và đánh dấu ownership issue.

### 17.3. Shared controls

Một control như cluster audit logging có thể thuộc platform team, nhưng mỗi tenant cần evidence cho namespace/workload-specific controls. Không nhân bản finding platform-wide thành hàng nghìn tenant findings nếu nguyên nhân là một shared control; link shared finding và affected subjects.

### 17.4. Không để team tự đánh giá PASS cho control mình sở hữu mà không có evidence

Self-service remediation được khuyến khích, nhưng evaluation phải dùng evidence contract và authority độc lập. Owner có thể cung cấp evidence hoặc đề xuất disposition; evaluator quyết định theo policy.

## 18. API và data contract cho evidence registry

Evidence registry cần API để collectors publish, evaluators query và users xem kết quả trong scope được cấp.

### 18.1. Publish evidence

~~~http
POST /v1/evidence HTTP/1.1
Authorization: Bearer <collector-identity>
Content-Type: application/json
Idempotency-Key: provider-db-91-encryption-20261201T0830

{
  "controlId": "db.encryption.required",
  "subjectRef": "resource/tnt-checkout/db-91",
  "source": "cloud-provider-api",
  "observedAt": "2026-12-01T08:30:00Z",
  "assertion": {
    "name": "encryptionEnabled",
    "value": true
  },
  "schemaVersion": "v1",
  "artifactRef": "evidence-store://ev-8821"
}
~~~

Registry phải xác thực collector identity, source scope, subject binding, schema, idempotency và artifact integrity. Không tin control/tenant/resource references nếu collector không có quyền publish cho chúng.

### 18.2. Evaluation response

~~~json
{
  "evaluationId": "eval-710",
  "controlId": "db.encryption.required",
  "subjectRef": "resource/tnt-checkout/db-91",
  "outcome": "PASS",
  "evaluatedAt": "2026-12-01T08:31:00Z",
  "evidenceRefs": ["ev-8821"],
  "policyVersion": "org-controls@v17",
  "validUntil": "2026-12-01T08:36:00Z"
}
~~~

Đây là response minh họa. Outcome phải có decision reason và evidence references; dashboard cần biết evaluation đã hết validUntil hay chưa.

### 18.3. Authorization cho read/export

- Tenant chỉ đọc evidence/evaluations thuộc scope được grant.
- Auditor có read scope riêng và audit log.
- Collector chỉ publish trong source/subject scope.
- Evaluator chỉ đọc fields cần thiết.
- Raw evidence có thể nhạy cảm hơn summary.
- Export phải ghi actor, filters, time range và artifact references.

### 18.4. API versioning

Evidence schema và control schema có version độc lập. Collector có thể publish evidence v1 trong khi evaluator hỗ trợ v1/v2. Cần compatibility matrix và deprecation window; không đổi nghĩa field mà không đổi version.

## 19. Evidence retention, privacy và data minimization

Evidence có thể chứa resource identifiers, IPs, vulnerabilities, IAM principals, network flows hoặc customer context. Lưu giữ cần có mục đích và access control.

### 19.1. Retention theo evidence type

- Config snapshots: giữ theo audit/operational requirement.
- Security scan reports: theo release, vulnerability lifecycle và compliance.
- Runtime telemetry: theo retention policy và sampling.
- Approval/audit events: theo governance/legal retention.
- Backup/restore evidence: theo data protection policy.
- Temporary debug artifacts: TTL ngắn, tự cleanup.

Không dùng một retention period cho mọi loại evidence.

### 19.2. Lưu reference thay vì sao chép dữ liệu nhạy cảm

Nếu source đã có secure artifact store, evidence registry có thể lưu immutable reference, digest và access metadata. Người xem cần permission tới source artifact. Reference không được bypass ACL của source.

### 19.3. Redaction và minimization

- Loại bỏ secrets/tokens trước khi lưu.
- Mask customer data không cần cho control.
- Hạn chế raw command output.
- Giữ assertion và metadata cần thiết.
- Log ai truy cập evidence nhạy cảm.
- Có quy trình legal hold/deletion theo policy.

### 19.4. Không xóa evidence lịch sử để làm sạch dashboard

Có thể hết retention và xóa theo quy trình, nhưng phải giữ audit event về retention/deletion. Không xóa evidence FAIL sau remediation; giữ lịch sử và liên kết evaluation mới.

## 20. Dashboard: hiển thị compliance cùng freshness và coverage

Một dashboard chỉ có phần trăm compliant có thể gây hiểu nhầm. Người dùng cần thấy coverage, freshness, source health và findings.

### 20.1. Các dimension hữu ích

- Organization/product/team/service/environment.
- Control family và severity.
- Resource class/provider/region.
- Outcome và age.
- Evidence freshness.
- Source/collector health.
- Exception status/expiry.
- Finding owner và remediation SLA.
- Policy version/evaluation time.

### 20.2. Mẫu bảng hiển thị

| Resource | Control | Outcome | Evidence age | Owner | Next action |
| --- | --- | --- | --- | --- | --- |
| checkout-prod-db | Encryption | PASS | 2 phút | checkout-backend | Theo dõi |
| checkout-prod-db | Backup restore | STALE | 35 ngày | checkout-backend | Chạy restore test |
| fulfillment-api | Runtime policy | UNKNOWN | Collector lỗi 20 phút | platform-runtime | Khôi phục collector |
| analytics-bucket | Public access | FAIL | 1 phút | analytics-data | Containment/review |

### 20.3. Hiển thị coverage riêng

Ví dụ 95% controls assessed, 90% PASS, 3% FAIL, 2% UNKNOWN, 5% NOT_ASSESSED. Không gộp denominator thay đổi theo thời gian mà không giải thích.

### 20.4. Drill-down tới evidence

Mỗi outcome cần cho phép xem:
- Control definition/version.
- Evidence references.
- Source and observedAt.
- Collector status.
- Evaluation reason.
- Owner/remediation.
- Exception nếu có.
- Audit history.

Không hiển thị raw evidence nhạy cảm cho mọi người chỉ vì họ có quyền xem dashboard summary.

## 21. Security threats trong evidence pipeline

| Threat | Hậu quả | Kiểm soát |
| --- | --- | --- |
| Forged evidence | PASS giả | Authenticated collector, signatures, source binding |
| Replay stale evidence | Trạng thái cũ được dùng lại | observedAt, nonce/version, freshness |
| Wrong subject binding | Evidence resource A dùng cho B | Immutable resource ID, tenant binding |
| Compromised collector | Evidence sai có vẻ hợp lệ | Least privilege, workload identity, independent sources |
| Modified artifact | Mất chain of custody | Digest/signature, immutable storage |
| Evaluator bug | Kết luận sai hàng loạt | Versioning, tests, staged rollout |
| Policy downgrade | Control yếu đi không được duyệt | Policy change governance/audit |
| Cross-tenant read | Lộ security details | Tenant-scoped authorization |
| Evidence deletion | Mất khả năng audit | Retention lock, access logs |
| Clock manipulation | Freshness giả | Trusted time source, clock monitoring |
| Source API partial response | PASS thiếu field | Coverage validation, UNKNOWN |
| Duplicate/out-of-order event | State rollback | Event versioning, idempotency, ordering rules |

### 21.1. Replay và event ordering

Mỗi event cần source sequence/version hoặc idempotency identity nếu có. Event đến trễ không được ghi đè observed state mới hơn một cách mù quáng. Nhưng timestamp client có thể bị giả; dùng source-authoritative sequence hoặc trusted event metadata khi có.

### 21.2. Independent evidence

Với critical controls, cân nhắc hai nguồn độc lập: provider config API và runtime observation. Tuy nhiên hai nguồn có thể cùng phụ thuộc một API hoặc collector; cần đánh giá independence thật, không chỉ đếm số nguồn.

### 21.3. Trust boundary của evaluator

Policy evaluator là thành phần có quyền biến evidence thành compliance decision. Bảo vệ code, config, signing, rollout, access và audit của evaluator; một thay đổi rule có thể ảnh hưởng hàng nghìn resources.

## 22. Fail-safe khi source hoặc collector không khả dụng

Không có một phản ứng duy nhất cho mọi control. Hành vi phụ thuộc risk, last known state, freshness và action đang được yêu cầu.

| Tình huống | Hành vi gợi ý |
| --- | --- |
| Critical control không có evidence mới | UNKNOWN/STALE; chặn action nhạy cảm nếu policy yêu cầu |
| Informational control collector lỗi | Giữ last-known state kèm stale marker |
| Provider API outage | Không diễn giải timeout thành FAIL hoặc PASS |
| Registry identity unavailable | Không thực hiện cross-tenant/destructive action |
| Runtime telemetry gap | UNKNOWN với coverage gap |
| Signed evidence verification lỗi | Reject evidence, không dùng cho PASS |
| Policy evaluator unavailable | Giữ last result có freshness; không cấp action mới cần decision |
| Audit store unavailable | Dừng action high-risk nếu audit là điều kiện bắt buộc |

### 22.1. Fail-closed có chọn lọc

Với data residency, public exposure hoặc destructive action, không xác minh được control có thể phải chặn thao tác mới. Với read-only dashboard, có thể hiển thị last-known result cùng thời điểm và cảnh báo stale.

### 22.2. Last-known-good không phải current PASS

Giữ last-known-good hữu ích cho vận hành, nhưng phải ghi trạng thái riêng như LAST_KNOWN_PASS_STALE. Không để nó được hiểu như PASS hiện tại.

### 22.3. Recovery sau outage

Khi source trở lại:
- Reconcile gap window.
- Thu thập snapshot mới.
- Xử lý out-of-order events.
- Re-evaluate controls bị ảnh hưởng.
- Cập nhật findings.
- Giữ lịch sử outage và unknown window.
- Không xóa dấu vết của khoảng thời gian thiếu evidence.

## 23. Policy change và re-evaluation lịch sử

Control definitions thay đổi khi yêu cầu bảo mật hoặc governance thay đổi. Cần phân biệt evaluation tại thời điểm cũ với evaluation theo policy mới.

### 23.1. Version control

Lưu:
- Control ID/version.
- Policy bundle/version.
- Evaluator version.
- Evidence schema version.
- Evaluation time.
- Subject/resource version.
- Decision reason.

### 23.2. Re-evaluate evidence cũ

Chỉ dùng evidence cũ nếu:
- Evidence vẫn trong freshness window.
- Subject binding còn đúng.
- Assertion semantics tương thích.
- Required fields vẫn có.
- Trust/signature còn hợp lệ.
- Policy cho phép retrospective evaluation.

Nếu control mới yêu cầu runtime evidence mà trước đây chưa thu thập, không thể tái đánh giá lịch sử chỉ từ IaC plan.

### 23.3. Effective date

Policy mới có thể áp từ ngày cụ thể. Cần định nghĩa:
- New resources áp ngay hay sau migration period?
- Existing resources có grace period không?
- In-flight operations theo policy version nào?
- Critical security changes có immediate enforcement không?
- Evidence history được giữ theo policy cũ ra sao?

### 23.4. Không rewrite historical decisions

Lưu evaluation mới như revision/event mới. Không thay kết quả lịch sử để làm như resource đã luôn compliant theo policy mới.

## 24. Compliance SLO và operational metrics

| Metric | Ý nghĩa |
| --- | --- |
| Evidence coverage | Tỷ lệ controls có evidence hợp lệ |
| Evidence freshness | Tỷ lệ evidence còn trong validity window |
| Collection success rate | Collector lấy dữ liệu thành công |
| Source availability | API/source health |
| Evaluation latency | Từ evidence đến decision |
| Drift detection latency | Từ thay đổi tới finding |
| Remediation lead time | Từ finding tới verified resolution |
| Unknown duration | Thời gian control ở UNKNOWN |
| Stale evidence count | Evidence hết freshness |
| False positive/negative rate | Chất lượng evaluator |
| Evidence integrity failures | Signature/digest/source validation errors |
| Reopened findings | Remediation chưa bền vững |
| Exception expiry backlog | Exception sắp hết hạn/chưa xử lý |
| Cross-tenant evidence incidents | Sai scope hoặc rò rỉ dữ liệu |

### 24.1. SLO minh họa

- 99% critical resources có evidence mới trong freshness window.
- 95% provider drift critical được phát hiện trong 5 phút nếu source event/API hỗ trợ.
- 99% evidence được bind đúng tenant/resource.
- 100% PASS cho critical controls có evidence reference và evaluator version.
- 100% stale/unknown critical controls hiển thị rõ trong dashboard.
- 95% critical findings được route tới owner hợp lệ trong 2 phút.
- 100% remediation được đóng sau fresh evidence verification.

Đây là mục tiêu tham khảo. SLO phải phản ánh giới hạn thực tế của provider, event delivery, collector và control risk. Không hứa detection latency thấp hơn khả năng source.

### 24.2. Đo chất lượng evaluation

Dùng sampling/manual review, test fixtures và independent verification để đo false PASS/FAIL. Theo dõi evaluator changes và rollback nếu một version làm thay đổi outcome bất thường trên diện rộng.

### 24.3. Tách platform SLO khỏi tenant remediation SLO

Platform chịu trách nhiệm collector, evaluator, routing và evidence availability. Resource owner chịu trách nhiệm remediation trong scope. Báo cáo cần tách hai loại để không đổ lỗi nhầm.

## 25. Kiểm thử evidence và compliance evaluator

### 25.1. Schema, identity và provenance

1. Evidence thiếu subject/resource ID → reject.
2. Tenant trong evidence không khớp resource registry → reject.
3. Collector không có source scope → reject.
4. Unknown control/schema version → reject hoặc quarantine.
5. Signature invalid → evidence không được dùng.
6. observedAt cũ hơn freshness window → STALE.
7. collectedAt mới nhưng observedAt cũ → vẫn STALE.
8. Event duplicate → idempotent.
9. Event out-of-order → không rollback state mới hơn.
10. Source partial response → UNKNOWN, không PASS.

### 25.2. Evaluation semantics

11. Provider field false với evidence hợp lệ → FAIL.
12. Provider API timeout → UNKNOWN/ERROR.
13. Required assertion thiếu → UNKNOWN.
14. Control không áp dụng có authoritative proof → NOT_APPLICABLE.
15. NotApplicable do client tự gửi → reject.
16. Exception active đúng scope → EXCEPTION_ACTIVE.
17. Exception hết hạn → mở lại evaluation/finding.
18. Một sub-control FAIL trong bundle AND → aggregate không PASS.
19. Evidence không đúng environment → reject.
20. Image digest evidence khác running digest → FAIL/UNKNOWN theo control.

### 25.3. Drift và remediation

21. IaC desired compliant nhưng provider observed sai → finding.
22. Controller đang converge trong grace period → PENDING có deadline.
23. Grace period hết mà observed sai → FAIL.
24. Remediation operation success nhưng observed chưa đổi → finding vẫn mở.
25. Provider tag sửa thủ công → reconciliation phát hiện drift.
26. Owner transfer → finding route theo owner mới sau effective date.
27. Collector outage → stale/unknown và recovery scan.
28. Evidence mới PASS → finding resolved, history giữ nguyên.

### 25.4. Security, scale và retention

29. Cross-tenant user không đọc raw evidence.
30. Replay evidence cũ không kéo dài freshness.
31. Tampered artifact digest mismatch.
32. Evaluator policy downgrade không được publish thiếu approval.
33. Bulk scan không vượt provider API budget.
34. Evidence retention expiry có audit deletion event.
35. Raw secret/customer data bị redact trước storage.
36. Export evidence ghi actor, scope và time range.

Test phải kiểm tra decision, evidence references, state transition và provider side effects; chỉ assert API trả 200 không đủ.

## 26. Tình huống thực tế: IaC compliant nhưng database thực tế bị drift

### 26.1. Bối cảnh

Product checkout có production PostgreSQL với control yêu cầu:
- Encryption at rest bật.
- Approved key ring.
- Private networking.
- Backup trong lịch quy định.
- Restore test trong 30 ngày.
- Owner team và cost center hợp lệ.

IaC repository khai báo các điều kiện trên. Pipeline chạy thành công và lưu plan/apply logs. Dashboard ban đầu hiển thị PASS.

Sau đó một operator sửa provider setting trực tiếp trong console để tạm tắt private endpoint trong quá trình troubleshooting. Một event bị mất và periodic collector chưa chạy lại. Dashboard vẫn hiển thị trạng thái PASS từ snapshot cũ.

### 26.2. Điều tra evidence

- IaC commit và plan digest vẫn compliant.
- Apply operation thành công ở thời điểm tạo.
- Provider observed state hiện có public endpoint.
- Provider audit log ghi actor và thời điểm thay đổi.
- Runtime flow evidence xác nhận có traffic từ network ngoài allowlist.
- Last evaluation đã vượt freshness window.
- Service catalog xác định owner là checkout-backend.

### 26.3. Đánh giá đúng

Control private networking chuyển FAIL khi có observed evidence hợp lệ. Các control không có evidence mới chuyển STALE/UNKNOWN theo semantics. Không đổi toàn bộ service sang PASS vì IaC source vẫn đúng; cũng không gán FAIL cho encryption nếu chưa có evidence chứng minh encryption tắt.

### 26.4. Remediation

1. Tạo critical finding gắn resource, control và evidence.
2. Route tới checkout-backend và platform network owner.
3. Xác minh exposure, impact và active connections.
4. Áp containment theo runbook và approval.
5. Khôi phục private endpoint bằng change có kiểm soát.
6. Thu thập provider config và runtime evidence mới.
7. Re-evaluate private networking control.
8. Chỉ đóng finding khi evidence mới PASS và coverage đủ.
9. Giữ audit event về thay đổi thủ công, finding và remediation.
10. Bổ sung event ingestion/reconciliation test để tránh lặp lại.

### 26.5. Bài học

- IaC compliant chỉ chứng minh desired state ở revision cụ thể.
- Apply success không bảo đảm current runtime state.
- Event-driven detection cần periodic reconciliation làm lớp dự phòng.
- Evidence freshness phải xuất hiện trên dashboard.
- Một control FAIL không kéo theo tất cả controls FAIL; mỗi assertion cần evidence riêng.
- Remediation success phải được verify bằng observed state.

## 27. Bài tập thiết kế: evidence governance cho IDP đa nhóm

**Bối cảnh:** Organization Northstar Retail có tenants checkout, fulfillment và analytics. IDP quản lý Kubernetes, PostgreSQL, Kafka, object storage và HTTP APIs. Controls gồm encryption, private networking, data residency, owner metadata, backup/restore, vulnerability baseline, audit logging và runtime exposure.

### 27.1. Nhiệm vụ

1. Xây evidence model cho control, subject, assertion, source và evaluation.
2. Xác định authority/provenance cho mỗi evidence source.
3. Thiết kế freshness window theo control risk.
4. Phân biệt desired, applied và observed state.
5. Định nghĩa PASS/FAIL/UNKNOWN/STALE/NOT_APPLICABLE/EXCEPTION_ACTIVE.
6. Thiết kế event-driven và periodic evaluation.
7. Xây evidence integrity, signature và retention controls.
8. Thiết kế drift finding/remediation lifecycle.
9. Định nghĩa behavior khi provider/collector/evaluator outage.
10. Phân quyền control owner, evidence owner, resource owner và auditor.
11. Thiết kế API publish/query/export.
12. Đặt SLO cho evidence coverage, freshness, detection và remediation.
13. Viết tests cho replay, wrong subject, stale evidence và false PASS.
14. Mô phỏng IaC compliant nhưng runtime drift.
15. Thiết kế báo cáo cho nhiều teams mà không lộ raw evidence cross-tenant.

### 27.2. Gợi ý lời giải

- Evidence collector chỉ thu thập facts; evaluator quyết định control outcome.
- Mỗi evidence bind với immutable resource ID, tenant, control version, source và timestamps.
- Provider API/runtime evidence được ưu tiên cho actual state; IaC/CI chứng minh intent/build context.
- Unknown/stale không được coi là PASS hoặc tự động FAIL.
- Event triggers phát hiện nhanh; periodic scan bù event gaps.
- Finding chỉ đóng sau fresh evidence verification.
- Exception giữ nguyên observed assertion và được hiển thị riêng.
- Raw evidence access tách khỏi dashboard summary.
- Evaluator/policy versions và evidence artifacts có audit.
- Critical controls cần independent evidence hoặc recheck trước sensitive action.

## 28. Game day: collector mất kết nối và resource bị thay đổi ngoài IaC

### 28.1. Giả thuyết

“Khi evidence collector bị gián đoạn trong lúc một resource thay đổi ngoài IaC, IDP không giữ PASS vô hạn, không kết luận FAIL khi chưa có dữ liệu, và phát hiện drift sau khi collector phục hồi.”

### 28.2. Chuẩn bị

- Dùng staging resource có test tenant.
- Chọn một control có observed config dễ kiểm tra.
- Bật evidence store, evaluator, event collector và periodic scheduler.
- Có baseline snapshot, audit log và rollback plan.
- Đặt giới hạn provider calls và stop conditions.
- Không dùng restricted/customer data.

### 28.3. Các bước

1. Thu thập evidence baseline và xác nhận PASS.
2. Ngắt collector hoặc làm provider API test endpoint timeout.
3. Chờ vượt freshness window.
4. Xác minh dashboard chuyển STALE/UNKNOWN và hiển thị last successful observation.
5. Thay đổi một cấu hình test ngoài IaC.
6. Khôi phục collector và chạy periodic reconciliation.
7. Thu thập observed state mới và xác minh subject binding.
8. Evaluator tạo FAIL finding nếu assertion không đáp ứng.
9. Chạy remediation được duyệt.
10. Thu thập evidence mới sau remediation.
11. Re-evaluate và chỉ đóng finding khi PASS.
12. Đối chiếu audit, timestamps, policy version và evidence digest.
13. Xác minh event duplicate/out-of-order không làm rollback state.
14. Ghi action items về freshness, alerting và source availability.

### 28.4. Tiêu chí đạt

| Điều cần chứng minh | Bằng chứng |
| --- | --- |
| Freshness enforcement | PASS cũ chuyển STALE/UNKNOWN đúng thời điểm |
| No false FAIL | Source timeout không bị diễn giải thành observed=false |
| Drift detection | Snapshot sau phục hồi phát hiện config thay đổi |
| Subject binding | Evidence thuộc đúng tenant/resource/environment |
| Evaluation traceability | Control/policy/evaluator version và evidence refs |
| Safe remediation | Change có scope, approval và post-check |
| Closure correctness | Finding chỉ đóng sau fresh PASS |
| History integrity | Evidence/evaluation cũ không bị ghi đè |
| Event resilience | Duplicate/out-of-order events không rollback state |
| Tenant privacy | Raw evidence không lộ sang tenant khác |

## 29. Những anti-pattern cần tránh

### 29.1. IaC plan PASS nghĩa là runtime compliant

Plan chỉ mô tả intent. **Đối chiếu với provider/runtime observations**.

### 29.2. Một scan trước deployment là đủ

Resource có thể drift sau đó. **Kết hợp event-driven và periodic reconciliation**.

### 29.3. Collector timeout được hiểu là control FAIL

Không có dữ liệu không chứng minh assertion false. **Dùng UNKNOWN/ERROR và freshness**.

### 29.4. Evidence cũ giữ PASS vô thời hạn

Một trạng thái từng đúng có thể đã đổi. **Áp freshness window theo control**.

### 29.5. Operation success đóng finding

Workflow có thể thành công nhưng provider state chưa đạt. **Read back và re-evaluate**.

### 29.6. Evidence không gắn subject

Có thể dùng nhầm snapshot của staging cho production. **Bind immutable resource/tenant/environment IDs**.

### 29.7. Hash đồng nghĩa evidence đáng tin

Hash không xác nhận source đúng. **Verify signer, trust chain và semantics**.

### 29.8. Aggregate percentage che UNKNOWN

Dashboard xanh dù critical evidence thiếu. **Hiển thị coverage, freshness và outcomes riêng**.

### 29.9. Exception biến FAIL thành PASS giả

Observed state bị ghi đè. **Giữ EXCEPTION_ACTIVE/RISK_ACCEPTED riêng**.

### 29.10. Một collector có quyền admin toàn bộ cloud

Blast radius quá lớn. **Least privilege theo account/resource/field**.

### 29.11. Chỉ event-driven, không periodic scan

Event có thể mất hoặc trễ. **Dùng reconciliation định kỳ**.

### 29.12. Reconciliation last-write-wins

Event cũ ghi đè snapshot mới. **Dùng source version, ordering và conflict handling**.

### 29.13. Auto-remediation không có verification

Có thể gây downtime hoặc sửa sai resource. **Precondition, approval, idempotency và post-check**.

### 29.14. Xóa evidence FAIL sau khi sửa

Mất khả năng audit. **Giữ history và liên kết evaluation mới**.

## 30. Checklist review evidence và compliance

1. Control có owner, scope, severity và version?
2. Assertion có semantics rõ và có thể kiểm tra?
3. Evidence source có authority và documented limitations?
4. Evidence bind đúng tenant/resource/environment/provider account?
5. observedAt và collectedAt có tách biệt?
6. Freshness window có theo control risk?
7. Missing/stale/partial evidence được phân biệt?
8. Desired, applied và observed state có tách?
9. PASS yêu cầu evidence đủ coverage?
10. FAIL dựa trên evidence dương tính hợp lệ?
11. UNKNOWN/ERROR có owner và recovery path?
12. NOT_APPLICABLE có proof authoritative?
13. Exception/risk acceptance hiển thị riêng?
14. Evidence có provenance và schema version?
15. Digest/signature/trust chain có verify?
16. Collector có least privilege và rate limits?
17. Event-driven checks có periodic reconciliation?
18. Event duplicate/out-of-order có semantics?
19. Finding route theo ownership hiện hành?
20. Remediation có precondition, approval và rollback?
21. Finding chỉ đóng sau fresh evidence verification?
22. Evidence retention/privacy có policy?
23. Dashboard hiển thị coverage/freshness/source health?
24. Tenant read/export có authorization?
25. Policy/evaluator versions được audit?
26. Provider/collector outage có fail-safe behavior?
27. SLO phân biệt platform và tenant remediation?
28. Tests có replay, wrong subject, stale và false PASS?
29. Game day chứng minh drift detection và recovery?
30. Historical evidence/evaluation không bị rewrite?

## 31. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, đối chiếu bằng chứng tuân thủ với trạng thái thực tế là yêu cầu cốt lõi để policy có ý nghĩa sau khi resource được tạo. **Policy mô tả điều phải đúng; desired state mô tả cấu hình mong muốn; applied state ghi nhận operation; observed state phản ánh hệ thống thực; evidence chứng minh một assertion tại thời điểm cụ thể; evaluator mới đưa ra control outcome.**

Một quy trình đáng tin cậy là **định nghĩa control/evidence contract → xác định subject và authority → thu thập evidence có provenance → xác minh integrity và freshness → đối chiếu desired/applied/observed → đánh giá PASS/FAIL/UNKNOWN/STALE → tạo finding → remediation có kiểm soát → thu thập evidence mới → re-evaluate và giữ audit history**. Event-driven checks giúp phát hiện nhanh; periodic reconciliation bù event gaps; dashboard phải thể hiện coverage và freshness để người dùng hiểu giới hạn của kết luận.

Mục tiêu là chứng minh trạng thái tuân thủ bằng dữ liệu có thể truy vết, đúng resource, đúng thời điểm và đúng semantics. Khi một control chưa đủ bằng chứng, IDP cần nói rõ điều chưa biết; khi có drift, cần route tới owner và xác minh sau remediation. Cách làm này giúp nhiều nhóm tự phục vụ trên cùng nền tảng mà vẫn giữ được niềm tin vào policy, audit và trạng thái vận hành.
