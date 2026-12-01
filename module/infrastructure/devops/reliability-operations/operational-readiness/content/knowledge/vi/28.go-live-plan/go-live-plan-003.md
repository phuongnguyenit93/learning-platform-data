# Kiểm tra điều kiện đầu vào về artifact, cấu hình, dữ liệu và quyền

Trước khi đưa một dịch vụ vào production, đội triển khai cần chứng minh đúng artifact sẽ được phát hành, cấu hình phù hợp với môi trường đích, dữ liệu đã sẵn sàng và các danh tính có đủ quyền cần thiết. Đây là những điều kiện đầu vào của go-live. Nếu một thành phần sai, thiếu hoặc chưa được xác minh, quá trình triển khai có thể tạo ra lỗi khó phát hiện: phát hành nhầm image, dùng endpoint staging, migration dữ liệu không tương thích, workload không lấy được secret hoặc tài khoản triển khai có quyền quá rộng.

Go-live readiness không chỉ là kiểm tra pipeline màu xanh. Pipeline có thể build thành công nhưng artifact chưa được xác minh nguồn gốc; config có thể parse được nhưng trỏ nhầm database; dữ liệu có thể tồn tại nhưng chưa được migrate hoặc đối soát; người triển khai có thể đăng nhập nhưng thiếu quyền cần thiết hoặc đang dùng quyền admin không được phê duyệt. Mỗi điều kiện phải gắn với một tiêu chí chấp nhận, nguồn bằng chứng, người chịu trách nhiệm và hành động khi không đạt.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, kế hoạch đưa vào vận hành kết nối ownership, SLI/SLO, capacity, alerting, runbook, incident response, security và continuity thành một quyết định triển khai có kiểm soát. Kiểm tra artifact, cấu hình, dữ liệu và quyền là bước preflight quan trọng để bảo đảm dịch vụ có thể khởi động, phục vụ đúng luồng nghiệp vụ và được vận hành an toàn. Operational Readiness Review (ORR) cần xác nhận các điều kiện này bằng evidence phù hợp với đúng phiên bản, đúng environment và đúng phạm vi go-live.

## 1. Mục tiêu của go-live preflight

Preflight là tập hợp kiểm tra trước khi bắt đầu một lần triển khai hoặc chuyển traffic. Nó xác nhận các đầu vào của release phù hợp với kế hoạch, có thể truy vết và được phê duyệt.

### 1.1. Bốn nhóm điều kiện đầu vào

| Nhóm | Câu hỏi chính | Ví dụ bằng chứng |
|---|---|---|
| Artifact | Có đúng bản build được review, kiểm thử và phê duyệt không? | Artifact digest, build record, signature, provenance, test report |
| Configuration | Cấu hình có đúng environment, endpoint, flag và giới hạn không? | Config diff, schema validation, policy check, deployment manifest |
| Data | Dữ liệu, schema, migration, backup và consistency đã sẵn sàng chưa? | Migration plan, backup evidence, reconciliation, data quality report |
| Access | Người và workload có đúng danh tính, quyền và đường truy cập không? | IAM/RBAC review, access test, approval, audit record |

### 1.2. Điều kiện đầu vào khác với kết quả triển khai

Preflight xác nhận các đầu vào và khả năng bắt đầu an toàn. Sau khi triển khai vẫn cần kiểm tra rollout, health, synthetic journey, SLI/SLO và business outcome.

Ví dụ:

- Artifact digest đúng không chứng minh ứng dụng chạy khỏe.
- Config hợp lệ về schema không chứng minh endpoint có thể kết nối.
- Migration hoàn tất không chứng minh dữ liệu nghiệp vụ đúng.
- Quyền được cấp đúng không chứng minh người trực có thể truy cập công cụ khi incident.

Do đó, go-live plan phải có cả entry criteria trước triển khai và verification criteria sau triển khai.

### 1.3. Xác định phạm vi release

Trước khi kiểm tra, ghi:

- Service, component và business journey được phát hành.
- Release ID, change ID và thời gian triển khai.
- Environment, account, cluster, region và tenant.
- Artifact và config version dự kiến.
- Data stores, schema và migration liên quan.
- Người thực hiện, approver, Service Owner và on-call.
- Traffic scope, canary percentage và blast radius.
- Rollback/recovery plan và điều kiện dừng.

Nếu không xác định được chính xác resource hoặc phạm vi, chưa được coi preflight hoàn tất.

## 2. Quản lý danh tính và tính toàn vẹn của artifact

Artifact là đầu ra có thể triển khai như container image, binary, package, chart, static bundle hoặc database migration package. Điều quan trọng là biết artifact đến từ đâu, được tạo bằng quy trình nào, có bị thay đổi hay không và có đúng artifact đã được kiểm thử không.

### 2.1. Xác định artifact chính xác

Release manifest nên ghi:

- Tên service/component.
- Artifact type và repository/registry.
- Version hoặc immutable digest.
- Build ID và source commit.
- Branch/tag được phát hành.
- Build pipeline và toolchain version.
- Thời điểm tạo và người hoặc workload identity tạo.
- Platform/architecture tương thích.
- Dependency và base image liên quan.

Ưu tiên tham chiếu artifact bằng digest bất biến thay vì tag có thể bị ghi đè. Một tag như latest hoặc stable không đủ để chứng minh chính xác bytes sẽ được triển khai.

### 2.2. Truy vết source đến artifact

Chuỗi provenance nên liên kết:

~~~text
Source commit
    -> Reviewed change / pull request
    -> Build pipeline and builder identity
    -> Build inputs and dependency versions
    -> Artifact digest
    -> Test and scan results
    -> Signature / provenance attestation
    -> Release approval
    -> Deployment record
~~~

Nếu artifact được copy giữa registry hoặc repository, cần xác minh digest trước và sau khi copy. Không build lại một artifact khác với lý do “cùng source commit” nếu release plan yêu cầu đúng artifact đã kiểm thử; toolchain, dependency hoặc build environment có thể làm output khác.

### 2.3. Kiểm tra chữ ký và provenance

Với artifact có hỗ trợ ký số hoặc attestation, xác minh:

- Chữ ký hợp lệ và chain tin cậy.
- Signer identity được phép phát hành.
- Digest trong chữ ký trùng với artifact triển khai.
- Provenance tham chiếu đúng source commit và build.
- Builder/workflow nằm trong allowlist.
- Attestation chưa bị thu hồi hoặc vi phạm policy.
- Artifact không đến từ repository không được phê duyệt.

Chữ ký hợp lệ chứng minh artifact được ký bởi identity tương ứng và chưa bị thay đổi kể từ lúc ký theo cơ chế đó. Nó không tự chứng minh source an toàn hoặc test đầy đủ; cần kết hợp review, scan và test evidence.

### 2.4. Kiểm tra dependency và phần mềm bên thứ ba

Kiểm tra:

- Lockfile hoặc dependency manifest được quản lý.
- Phiên bản thư viện và base image.
- SBOM hoặc danh sách thành phần khi policy yêu cầu.
- Vulnerability scan và license review.
- Runtime compatibility và deprecation.
- Package provenance và nguồn tải.
- Exception cho lỗ hổng chưa khắc phục.

Một vulnerability exception cần owner, rationale, scope, compensating control và expiry. Không dùng kết quả scan cũ cho artifact digest mới nếu scan policy yêu cầu kiểm tra lại.

### 2.5. Kiểm tra artifact có thể triển khai

Ngoài provenance, xác nhận:

- Artifact có sẵn trong registry mà production truy cập được.
- Image/package hỗ trợ kiến trúc và runtime của môi trường đích.
- Image pull identity có quyền đọc repository.
- Artifact size và startup behavior phù hợp.
- Entry point, health probe và port được khai báo đúng.
- Artifact đã qua test phù hợp với release risk.
- Migration bundle và application version tương thích.

Không dùng credential cá nhân để chứng minh production workload có thể pull image. Kiểm tra bằng identity mà workload hoặc deployment system thực sự sử dụng.

## 3. Kiểm tra cấu hình trước khi triển khai

Cấu hình quyết định ứng dụng kết nối đến đâu, có hành vi nào được bật và sử dụng tài nguyên như thế nào. Cấu hình hợp lệ về cú pháp vẫn có thể sai về ngữ nghĩa hoặc sai environment.

### 3.1. Lập inventory cấu hình

Phân loại:

- Environment-specific values: endpoint, region, namespace, account.
- Service discovery: DNS name, port, routing và upstream.
- Database/cache/queue: connection, pool, timeout và topic.
- Security: authentication mode, authorization policy, TLS và secret reference.
- Feature flags: enabled state, targeting và rollout percentage.
- Resource limits: CPU, memory, connection, concurrency và quota.
- Retry/timeout/circuit breaker.
- Logging, metrics, tracing và sampling.
- Retention, data residency và privacy settings.

Mỗi cấu hình cần có owner, nguồn quản lý, version và cách thay đổi.

### 3.2. Kiểm tra environment binding

Xác nhận các giá trị trỏ đúng:

| Thành phần | Điều cần xác minh |
|---|---|
| Cloud account/project | Đúng tổ chức và account production |
| Region/zone | Đúng vị trí được phê duyệt |
| Cluster/namespace | Đúng cluster và namespace đích |
| Database | Đúng hostname, database/schema và role |
| Queue/topic | Đúng broker, topic và consumer group |
| Cache | Đúng endpoint, TLS và namespace/key prefix |
| External API | Đúng base URL, tenant và API version |
| DNS | Đúng public/private zone và resolver path |
| Observability | Đúng project, environment label và alert route |

Không để endpoint staging hoặc sandbox tồn tại trong production config trừ khi có chủ đích, được phê duyệt và có thể giải thích.

### 3.3. Schema và semantic validation

Kiểm tra cấu hình theo hai lớp:

- **Schema validation:** kiểu dữ liệu, trường bắt buộc, enum, range và format.
- **Semantic validation:** các giá trị có hợp lý trong context không, dependency có tồn tại không, feature flag có tương thích không và các giá trị có mâu thuẫn không.

Ví dụ, timeout 30 giây có thể đúng schema nhưng vượt deadline của upstream request; replica count 20 có thể hợp lệ nhưng vượt quota; TLS enabled có thể đúng nhưng trust bundle không chứa CA cần thiết.

### 3.4. Diff giữa cấu hình đã kiểm thử và cấu hình production

Review diff theo nhóm:

- Thay đổi endpoint và dependency.
- Thay đổi secret reference hoặc identity.
- Thay đổi timeout/retry/concurrency.
- Thay đổi resource request/limit.
- Thay đổi feature flag và targeting.
- Thay đổi logging/telemetry và alert route.
- Thay đổi data retention hoặc security policy.

Mỗi diff phải có lý do, owner và approval theo mức rủi ro. Không copy toàn bộ config từ staging sang production nếu các giá trị môi trường khác nhau; cũng không sửa production thủ công ngoài nguồn quản lý cấu hình mà không ghi nhận drift.

### 3.5. Secret và credential reference

Kiểm tra:

- Secret reference tồn tại và trỏ đúng secret version.
- Workload identity có quyền đọc đúng secret.
- Secret còn hiệu lực và chưa bị revoke.
- Rotation schedule và expiry được quản lý.
- Certificate chain và hostname phù hợp.
- Secret không bị hardcode trong manifest, image, log hoặc pipeline output.
- Người triển khai không cần đọc plaintext secret nếu chỉ cần cấu hình reference.

Không in secret ra console hoặc ticket để chứng minh giá trị tồn tại. Dùng health check hoặc test xác thực có kiểm soát và lưu kết quả đã làm sạch.

### 3.6. Feature flags và rollout configuration

Trước go-live, xác minh:

- Flag mặc định có an toàn không?
- Targeting theo tenant/region/user có đúng không?
- Canary percentage và ramp-up schedule đã được phê duyệt chưa?
- Có flag kill switch để tắt capability gây lỗi không?
- Flag có tương thích với version cũ và mới không?
- Ai được phép bật/tắt và audit ở đâu?
- Có thời hạn để dọn flag tạm thời không?

Một flag được tạo nhưng không có owner hoặc không có cách tắt có thể trở thành rủi ro vận hành lâu dài.

## 4. Kiểm tra mức sẵn sàng của dữ liệu

Dữ liệu có thể là database records, schema, object, queue, cache, index, reference data hoặc dữ liệu do vendor cung cấp. Go-live cần bảo đảm ứng dụng và dữ liệu tương thích, có thể phục hồi và đáp ứng yêu cầu nghiệp vụ.

### 4.1. Data readiness checklist

Kiểm tra:

- Data owner và classification.
- Schema/version hiện tại và schema/version sau migration.
- Data migration script và execution order.
- Data volume, growth và capacity.
- Completeness, validity, uniqueness và referential integrity.
- Encoding, timezone, locale và precision.
- Retention, archival và deletion policy.
- Backup, restore point và encryption key.
- Replication lag, consistency và recovery point.
- Queue backlog, poison message và dead-letter queue.
- Cache/index warm-up hoặc rebuild requirement.
- Data reconciliation và business acceptance.

### 4.2. Migration compatibility

Migration cần được đánh giá về:

- Có thể chạy một lần hay phải hỗ trợ retry?
- Có idempotent không?
- Có lock hoặc table rewrite gây downtime không?
- Có tương thích với application version cũ trong lúc rollout không?
- Có thể chạy expand-and-contract không?
- Có cần backfill và chạy theo batch không?
- Có checkpoint, progress metric và stop condition không?
- Có rollback được không, hay phải roll-forward?

Với zero/low downtime deployment, thường cần giữ tương thích trong giai đoạn cả version cũ và mới cùng tồn tại. Migration phá vỡ tương thích cần sequencing và cutover rõ ràng.

### 4.3. Expand-and-contract pattern

Ví dụ đổi tên một trường dữ liệu:

1. **Expand:** thêm trường mới, giữ trường cũ.
2. Deploy application có thể đọc cả hai và ghi theo quy tắc tương thích.
3. Backfill dữ liệu sang trường mới theo batch.
4. Reconcile số lượng và nội dung.
5. Chuyển read path sang trường mới.
6. Theo dõi trong thời gian đủ dài.
7. **Contract:** chỉ xóa trường cũ sau khi mọi consumer đã chuyển và rollback window kết thúc.

Không xóa cột hoặc đổi semantics ngay trong lần phát hành đầu nếu application cũ còn cần sử dụng.

### 4.4. Data migration preflight

Trước khi chạy migration production:

- Xác minh đúng database, schema và environment.
- Kiểm tra backup và khả năng restore.
- Kiểm tra quyền migration identity.
- Đánh giá lock, duration, I/O và storage headroom.
- Chạy migration thử trên dataset đại diện.
- Xác nhận script version và checksum.
- Xác định batch size, rate limit và checkpoint.
- Có owner theo dõi và stop/rollback decision.
- Ghi lại expected row count hoặc reconciliation rule.

### 4.5. Backup và recovery

Backup evidence phải phù hợp với trạng thái dữ liệu ngay trước go-live. Kiểm tra:

- Backup gần nhất có hoàn tất và có thể truy cập không?
- Encryption key và restore permission còn hoạt động không?
- Backup có bao gồm database, object và metadata liên quan không?
- Restore test có đại diện về volume và dependency không?
- RTO/RPO có đáp ứng requirement không?
- Có transaction hoặc message đang in-flight cần đối soát không?

Backup job thành công không chứng minh restore thành công. Với thay đổi dữ liệu khó đảo ngược, cần xác minh restore path trước khi bắt đầu.

### 4.6. Queue và event readiness

Với hệ thống bất đồng bộ, kiểm tra:

- Topic/queue và subscription tồn tại.
- Schema registry và event version tương thích.
- Producer/consumer identity có quyền publish/consume.
- Retention, partition, replication và quota.
- Consumer group, offset và checkpoint.
- DLQ và quy trình replay.
- Idempotency và duplicate handling.
- Backlog hiện tại và thời gian drain.

Không replay message production bằng cách bỏ qua idempotency hoặc không có giới hạn tốc độ. Event cũ có thể tạo side effect sau khi version mới được triển khai.

## 5. Kiểm tra danh tính và quyền truy cập

Go-live cần xác minh cả quyền của người thực hiện, deployment automation, workload và người vận hành sau bàn giao. Đăng nhập thành công không đồng nghĩa có quyền đúng hoặc quyền đủ hẹp.

### 5.1. Phân biệt các nhóm identity

| Identity | Mục đích | Kiểm tra chính |
|---|---|---|
| Human operator | Triển khai, giám sát, xử lý sự cố | SSO/MFA, role, approval, audit |
| Deployment identity | CI/CD hoặc release controller | Token, scope, environment restriction, expiry |
| Workload identity | Ứng dụng truy cập database/API/secret | Audience, role, secret access, rotation |
| Migration identity | Thực hiện schema/data migration | Quyền DDL/DML tối thiểu, thời hạn, audit |
| Break-glass identity | Truy cập khẩn cấp khi đường chính lỗi | Custody, approval, scope, alert, revoke |
| Vendor/service account | Integration với hệ thống ngoài | Ownership, secret lifecycle, API scope, quota |

Không dùng một tài khoản admin chung cho tất cả mục đích. Tách identity giúp thu hồi và audit chính xác hơn.

### 5.2. Least privilege và scope

Đánh giá:

- Resource và environment nào identity được phép truy cập?
- Action nào cần thiết: read, deploy, patch, migrate, delete?
- Có quyền vượt sang production account hoặc tenant khác không?
- Quyền có thời hạn hay tồn tại lâu dài?
- Có thể dùng short-lived credential hoặc workload identity không?
- Có approval độc lập cho hành động high-risk không?
- Có audit log ghi actor và resource không?

Quyền được cấp phải vừa đủ cho nhiệm vụ. Quyền rộng để “phòng trường hợp cần” làm tăng blast radius và khó kiểm soát khi credential bị lộ.

### 5.3. Kiểm tra quyền thực tế

Không chỉ đọc policy. Thực hiện kiểm tra positive và negative:

- Positive: identity có thể thực hiện hành động cần thiết trên resource được phép.
- Negative: identity bị từ chối khi truy cập resource hoặc action ngoài scope.

Ví dụ với Kubernetes:

~~~bash
kubectl config current-context
kubectl auth can-i get deployments --namespace=production
kubectl auth can-i patch deployments --namespace=production
kubectl auth can-i delete secrets --namespace=production
~~~

Các câu lệnh trên minh họa kiểm tra quyền theo context hiện tại; chúng không tự cấp quyền hoặc thay thế approval. Kết quả cần khớp với vai trò dự kiến. Nếu một deployment identity không cần delete secrets, negative check cần xác nhận hành động đó bị từ chối.

### 5.4. Kiểm tra quyền đọc secret và dữ liệu

Xác minh:

- Workload đọc đúng secret reference.
- Người vận hành không được xem plaintext secret nếu không cần.
- Migration identity có quyền đúng schema/table.
- Support/vendor account chỉ truy cập dữ liệu được phép.
- Audit ghi nhận truy cập đặc quyền.
- Quyền tạm thời hết hạn hoặc được thu hồi sau go-live.

### 5.5. Break-glass và quyền khẩn cấp

Đảm bảo:

- Có owner và custodian.
- Quy trình kích hoạt không phụ thuộc hoàn toàn vào hệ thống có thể gặp sự cố.
- Có approval hoặc dual control theo policy.
- Có scope và thời hạn.
- Có alert khi sử dụng.
- Có revoke/rotate và post-use review.

Không dùng break-glass làm identity triển khai thường ngày.

## 6. Kiểm tra quyền truy cập của workload và dependency

Một ứng dụng có thể khởi động nhưng thất bại khi gọi dependency vì thiếu IAM permission, DNS, certificate hoặc secret. Cần kiểm tra từ đúng execution identity và network path.

### 6.1. Các dependency cần xác minh

- Database và connection pool.
- Queue, topic và schema registry.
- Cache và object storage.
- Identity/token endpoint.
- Secrets manager, KMS và PKI.
- DNS, service discovery và network egress.
- External vendor API.
- Telemetry ingest, logging và paging.

### 6.2. Kiểm tra theo từng luồng

Với mỗi dependency, ghi:

- Hostname/resource identifier.
- Environment và region.
- Identity được dùng.
- Permission/action cần thiết.
- Network route và TLS requirement.
- Timeout, retry và quota.
- Test method không gây side effect.
- Expected response và owner.

Một curl từ laptop không chứng minh pod production có thể kết nối. Ưu tiên test trong môi trường và identity tương đương với workload, nhưng dùng operation an toàn và dữ liệu thử.

### 6.3. Kiểm tra network và certificate

Xác minh:

- DNS resolution từ workload network.
- Firewall/security group/network policy.
- TLS hostname, chain, expiry và trust store.
- mTLS client certificate nếu có.
- Proxy/egress gateway và allowlist.
- Time synchronization ảnh hưởng certificate/token.

Không tắt TLS validation để làm cho kết nối thành công. Nếu certificate không hợp lệ, xử lý trust chain hoặc certificate theo quy trình.

## 7. Chuẩn bị release manifest và preflight record

Release manifest là bản ghi có cấu trúc về những gì sẽ được triển khai và những điều kiện cần có. Nó giúp reviewer so sánh kế hoạch với thực tế trước và sau go-live.

### 7.1. Trường thông tin đề xuất

| Nhóm | Trường |
|---|---|
| Release | Release ID, change ID, service, owner, planned window |
| Artifact | Repository, digest, source commit, build ID, signature |
| Configuration | Config version, environment, flag state, secret references |
| Data | Schema version, migration ID, backup reference, reconciliation |
| Access | Human approver, deploy identity, workload identity, migration role |
| Scope | Account, region, cluster, namespace, tenant, traffic percentage |
| Dependencies | Database, queue, DNS, vendor API, KMS, observability |
| Safety | Preconditions, stop conditions, rollback/recovery |
| Verification | Smoke test, synthetic, SLI/SLO, business acceptance |
| Evidence | Test reports, approval records, audit references |

### 7.2. Mẫu release manifest

~~~yaml
release:
  id: checkout-2026-12-01-01
  service: checkout
  environment: production
  change_id: CHG-EXAMPLE
  planned_window: "2026-12-01T20:00:00Z"
artifact:
  repository: registry.example.test/checkout
  digest: "sha256:REPLACE_WITH_VERIFIED_DIGEST"
  source_commit: "REPLACE_WITH_COMMIT"
  build_id: "REPLACE_WITH_BUILD_ID"
  signature_verified: true
configuration:
  version: "checkout-prod-config-v18"
  feature_flags:
    new_checkout_flow: false
data:
  schema_version: "v42"
  migration_id: "MIG-042"
  backup_reference: "REPLACE_WITH_BACKUP_ID"
access:
  deploy_identity: "checkout-release-workload"
  migration_identity: "checkout-migration"
  approver_role: "production-change-approver"
scope:
  region: "region-a"
  cluster: "prod-cluster-a"
  namespace: "checkout"
  initial_traffic_percent: 5
~~~

Các giá trị trong mẫu là placeholder. Manifest thật phải lấy từ hệ thống release/configuration có thẩm quyền và được xác minh trước khi sử dụng; không dùng chuỗi mẫu như digest hoặc change ID thật.

## 8. Xây dựng preflight checklist và gate

Checklist biến điều kiện đầu vào thành các bước có thể xác minh. Mỗi dòng cần có expected result, evidence và owner.

### 8.1. Preflight matrix

| Gate | Điều kiện PASS | Evidence | Owner |
|---|---|---|---|
| Artifact identity | Digest khớp release manifest và test report | Registry digest, build/provenance record | Release Engineer |
| Artifact trust | Signature và provenance hợp lệ | Verification output, attestation | Security/Platform |
| Artifact quality | Test và scan đạt policy hoặc exception được duyệt | CI report, vulnerability report | Engineering Owner |
| Config | Schema và semantic validation đạt | Config validation, reviewed diff | Service Owner |
| Environment binding | Endpoint/account/region đúng production | Environment fingerprint | Platform Owner |
| Secrets | Reference, permission và expiry hợp lệ | Secret access test, audit | Security/IAM |
| Data migration | Script/version/sequence đã thử và có stop/recovery | Migration rehearsal | Data Owner |
| Backup | Backup và restore path phù hợp | Backup/restore evidence | Database Owner |
| Data quality | Completeness/consistency đạt tiêu chí | Reconciliation report | Business/Data Owner |
| Human access | Người triển khai và on-call có quyền đúng scope | Access test, approval | IAM/Operations |
| Workload access | Workload identity truy cập đúng dependency | Integration test, audit | Service Owner |
| Change approval | Change và go-live window được phê duyệt | Change record | Change Authority |
| Rollback | Rollback/recovery khả thi và có trigger | Tested runbook | Release/Operations |

### 8.2. PASS, FAIL, BLOCKED và NOT APPLICABLE

- **PASS:** tiêu chí đạt và có evidence đủ phạm vi.
- **FAIL:** kiểm tra đã chạy nhưng không đạt.
- **BLOCKED:** không thể kiểm tra do dependency, access, environment hoặc evidence thiếu.
- **NOT APPLICABLE:** không áp dụng, có rationale và người review xác nhận.

Không coi BLOCKED là PASS. NOT APPLICABLE cần giải thích vì sao control không liên quan đến service hoặc release cụ thể.

### 8.3. Quy tắc go/no-go

Trước go-live, xác định:

- Gate nào là mandatory.
- Gate nào có thể chấp nhận ngoại lệ.
- Ai có thẩm quyền chấp nhận residual risk.
- Rủi ro nào là blocker không được waiver.
- Guardrail nếu triển khai có điều kiện.
- Thời hạn và trigger review của exception.

Một tổng điểm checklist cao không bù được một gate bắt buộc về dữ liệu, bảo mật hoặc quyền chưa đạt.

## 9. Quy trình preflight theo thứ tự

Thứ tự có thể thay đổi theo kiến trúc, nhưng nên kiểm tra những đầu vào có khả năng chặn các bước sau trước khi thực hiện thao tác production.

### Bước 1 — Xác nhận release và change

Kiểm tra release ID, change ID, service, owner, thời gian, scope, approval và communication plan.

### Bước 2 — Xác minh artifact

So sánh digest, source commit, build ID, signature, provenance và test report với release manifest.

### Bước 3 — Xác minh cấu hình

Kiểm tra config version, environment binding, schema, semantic rules, feature flags và secret references.

### Bước 4 — Xác minh dữ liệu

Kiểm tra schema compatibility, migration, backup, data quality, queue và reconciliation plan.

### Bước 5 — Xác minh quyền

Kiểm tra human, deploy, workload và migration identities; thực hiện positive/negative authorization test.

### Bước 6 — Xác minh dependency

Kiểm tra DNS, network, TLS, database, queue, vendor, KMS, observability và quota.

### Bước 7 — Xác minh recovery

Xác nhận rollback, restore, stop condition, owner và emergency contact.

### Bước 8 — Tổng hợp evidence

Liên kết kết quả từng gate với test run, approval, config version và người xác nhận.

### Bước 9 — Go/no-go review

Service Owner, Operations và approver xem gate, blocker, exception và residual risk.

### Bước 10 — Khóa release input

Sau khi preflight pass, đóng băng hoặc version hóa artifact/config/data plan. Nếu có thay đổi sau sign-off, chạy impact analysis và preflight lại phần bị ảnh hưởng.

## 10. Quản lý thay đổi sau khi preflight

Một preflight pass có thể mất hiệu lực nếu artifact, config, data hoặc permission thay đổi trước thời điểm triển khai.

### 10.1. Trigger cần kiểm tra lại

- Artifact digest hoặc source commit thay đổi.
- Build được tạo lại hoặc ký lại.
- Config/secret reference/feature flag thay đổi.
- Migration script hoặc schema version thay đổi.
- Backup mới không hoàn tất hoặc restore path thay đổi.
- Role, token, credential hoặc approval thay đổi.
- Deployment target, region, cluster hoặc namespace thay đổi.
- Vendor quota, endpoint hoặc certificate thay đổi.
- Change window bị dời và điều kiện môi trường khác đi.

### 10.2. Không dùng approval cho một bộ đầu vào khác

Approval phải gắn với release manifest hoặc version cụ thể. Nếu digest thay đổi, config diff đổi hoặc migration script được sửa, phải đánh giá lại phần liên quan và lấy approval mới khi policy yêu cầu.

### 10.3. Freeze window và change control

Trong thời gian từ preflight đến go-live:

- Hạn chế thay đổi ngoài release scope.
- Ghi nhận emergency change.
- Theo dõi drift ở các dependency quan trọng.
- Xác nhận artifact/config vẫn đúng tại thời điểm triển khai.
- Có quyền dừng nếu điều kiện môi trường thay đổi.

Không dùng freeze như lý do bỏ qua security patch khẩn cấp. Emergency change cần quy trình riêng và impact assessment.

## 11. Runbook xử lý preflight không đạt

Khi một gate fail hoặc blocked, người điều phối cần biết dừng ở đâu, ai xử lý và điều kiện nào cho phép tiếp tục.

### 11.1. Artifact không khớp

1. Dừng release.
2. So sánh digest giữa manifest, registry và test report.
3. Xác định artifact nào đã được kiểm thử và phê duyệt.
4. Không tự thay tag hoặc build lại ngoài pipeline.
5. Tạo release record mới hoặc cập nhật manifest theo quy trình.
6. Chạy lại scan/test/signature verification phù hợp.

### 11.2. Config không hợp lệ

1. Dừng triển khai.
2. Xác định config source và version.
3. Kiểm tra environment binding, semantic validation và secret reference.
4. Sửa trong nguồn quản lý cấu hình.
5. Review diff và chạy validation lại.
6. Xác nhận không có manual drift ngoài hệ thống quản lý.

### 11.3. Data/migration không sẵn sàng

1. Không bắt đầu migration hoặc traffic shift.
2. Xác minh backup, schema và data state.
3. Đánh giá lock, duration, capacity và consistency.
4. Gọi Data Owner/DBA và Service Owner.
5. Chọn sửa migration, tăng capacity, backfill hoặc đổi rollout sequence.
6. Chỉ tiếp tục sau rehearsal và approval phù hợp.

### 11.4. Permission thiếu hoặc quá rộng

1. Dừng thao tác phụ thuộc quyền đó.
2. Xác minh identity và resource scope.
3. Tạo yêu cầu cấp quyền theo role đã định.
4. Thực hiện positive và negative test.
5. Xác nhận audit và expiry của quyền tạm thời.
6. Thu hồi quyền dư hoặc credential cũ.

Không chia sẻ tài khoản hoặc cấp admin toàn cục để vượt qua gate.

## 12. Ví dụ end-to-end: preflight cho release checkout

Ví dụ sau minh họa cách kiểm tra một release trước khi đưa traffic vào production. Các tên và con số chỉ mang tính minh họa.

### 12.1. Bối cảnh

- Service: checkout.
- Release: phiên bản mới hỗ trợ luồng thanh toán mới.
- Scope: một region, canary 5% traffic.
- Dependency: database, queue, payment API, identity, secrets manager.
- Migration: thêm bảng trạng thái giao dịch và index.
- Rollback: quay lại application version trước; migration phải giữ backward compatibility.

### 12.2. Artifact gate

- Release manifest trỏ đến immutable image digest.
- Digest trùng với artifact đã chạy integration và security test.
- Provenance chỉ đúng source commit và builder identity.
- Signature verification thành công.
- Vulnerability exception nếu có đã có owner và expiry.

Nếu pipeline build lại image sau khi test, cần xác minh digest mới; không dùng kết quả scan của digest cũ.

### 12.3. Configuration gate

- Database endpoint trỏ production region.
- Payment API dùng tenant production được phê duyệt.
- Timeout và retry nằm trong deadline nghiệp vụ.
- Feature flag mặc định off và canary targeting đúng.
- Secret reference trỏ version hợp lệ.
- Workload identity có quyền đọc secret và gọi dependency.
- Telemetry label và alert route đúng service/environment.

### 12.4. Data gate

- Backup mới nhất đã hoàn tất và restore evidence còn phù hợp.
- Migration rehearsal đạt trên dataset đại diện.
- Schema mới tương thích với application version cũ trong rollout.
- Index build không vượt maintenance/latency budget.
- Reconciliation rule xác định được giao dịch có trạng thái không rõ.
- Queue consumer hỗ trợ event version mới và cũ trong giai đoạn chuyển tiếp.

### 12.5. Access gate

- Release identity chỉ deploy vào cluster/namespace checkout.
- Migration identity chỉ có quyền cần thiết trên schema mục tiêu.
- Workload identity truy cập payment credential và database.
- On-call có quyền đọc dashboard, log và runbook.
- Negative test xác nhận release identity không thể truy cập namespace khác hoặc đọc secret không liên quan.

### 12.6. Go/no-go

Chỉ bắt đầu canary khi mọi mandatory gate PASS, change được duyệt, rollback và stop criteria sẵn sàng, người chịu trách nhiệm có mặt. Nếu migration hoặc permission test BLOCKED, giữ release ở trạng thái NO-GO cho đến khi có evidence hoặc ngoại lệ đúng thẩm quyền.

### 12.7. Sau khi canary bắt đầu

- Theo dõi availability, latency và payment success rate.
- Kiểm tra queue age và duplicate transaction.
- Xác minh synthetic checkout.
- Tăng traffic theo bước đã phê duyệt.
- Dừng ramp-up khi vượt guardrail.
- Ghi evidence theo từng stage và người xác nhận.

Preflight không thay thế post-deploy verification. Kết quả sau canary có thể buộc đội dừng rollout dù mọi đầu vào trước đó đều hợp lệ.

## 13. Bảo vệ dữ liệu và thông tin trong release evidence

Release manifest và preflight report có thể chứa endpoint nội bộ, account ID, role name, data volume hoặc thông tin bảo mật. Cần bảo vệ:

- Không lưu password, token, private key hoặc secret plaintext.
- Che dữ liệu cá nhân và payload giao dịch.
- Dùng secret reference và immutable artifact digest.
- Phân quyền xem/sửa release evidence.
- Ghi audit cho approval và thay đổi manifest.
- Lưu evidence theo retention policy.
- Giữ version và liên kết change ID.
- Không đưa thông tin nhạy cảm vào log pipeline hoặc screenshot.

Evidence phải đủ để review nhưng không tạo thêm rủi ro lộ thông tin.

## 14. Bằng chứng trong Operational Readiness Review

ORR cần xác minh các đầu vào go-live được kiểm tra trên đúng scope và có thể truy vết đến release. Review nên kiểm tra cả nội dung, owner, kết quả và điều kiện thay đổi sau sign-off.

| Hạng mục | Bằng chứng cần xem | Câu hỏi readiness |
|---|---|---|
| Release scope | Release/change ID, service, environment, region, traffic scope | Có biết chính xác thứ gì sẽ được phát hành không? |
| Artifact identity | Digest, source commit, build ID, repository | Artifact triển khai có đúng artifact đã kiểm thử không? |
| Artifact trust | Signature, provenance, SBOM/scan, exception | Nguồn gốc và thành phần có được xác minh không? |
| Configuration | Version, diff, schema/semantic validation | Config có đúng environment và dependency không? |
| Secrets | Secret reference, identity permission, expiry | Workload có lấy được secret an toàn không? |
| Data readiness | Schema, migration rehearsal, data quality, reconciliation | Dữ liệu có tương thích và đủ điều kiện chuyển đổi không? |
| Backup/recovery | Backup record, restore test, RTO/RPO | Có thể phục hồi nếu migration hoặc release lỗi không? |
| Human access | SSO/MFA, role, approval, on-call access | Người triển khai và vận hành có đúng quyền không? |
| Workload access | IAM/RBAC, service identity, dependency test | Ứng dụng có quyền tối thiểu và truy cập dependency được không? |
| Change control | Approval, window, freeze/exception | Có người chịu trách nhiệm và quyền quyết định không? |
| Rollback/stop | Runbook, trigger, tested procedure | Có thể dừng hoặc quay lui khi guardrail vi phạm không? |
| Evidence traceability | Test ID, timestamp, fingerprint, owner | Kết quả có gắn đúng artifact/config/data và version không? |

### Checklist go-live input readiness

- [ ] Release ID, change ID, service và deployment scope được xác định.
- [ ] Artifact digest bất biến khớp manifest và test report.
- [ ] Source commit, build ID và builder identity có thể truy vết.
- [ ] Signature/provenance được xác minh theo policy.
- [ ] Dependency scan và exception có owner/expiry.
- [ ] Config schema và semantic validation đạt.
- [ ] Endpoint, account, region, cluster và namespace đúng production.
- [ ] Feature flags, rollout percentage và kill switch được xác nhận.
- [ ] Secret reference, certificate và workload access hợp lệ.
- [ ] Schema/migration đã rehearsal và tương thích với rollout sequence.
- [ ] Backup/restore evidence đáp ứng yêu cầu recovery.
- [ ] Data quality, reconciliation và queue readiness đạt tiêu chí.
- [ ] Human, deployment, workload và migration identity có quyền đúng scope.
- [ ] Negative authorization test xác nhận quyền ngoài scope bị từ chối.
- [ ] DNS, network, TLS và dependency connectivity được kiểm tra từ đúng môi trường.
- [ ] Change approval, go-live window và người chịu trách nhiệm đã xác nhận.
- [ ] Rollback, stop condition và incident contact sẵn sàng.
- [ ] Evidence được lưu, version hóa và liên kết với release.
- [ ] Thay đổi sau sign-off có trigger đánh giá và preflight lại.

Nếu một điều kiện mandatory chưa đạt hoặc không có evidence đủ tin cậy, cần giữ trạng thái NO-GO hoặc giới hạn phạm vi theo quy trình chấp nhận rủi ro của tổ chức. Không dùng một checklist có nhiều ô xanh để bỏ qua artifact sai, dữ liệu không tương thích hoặc quyền truy cập không an toàn.

## 15. Những sai lầm thường gặp

- **Dùng tag thay cho digest:** tag có thể bị ghi đè. Xác minh artifact bất biến.
- **Build lại sau khi test:** output có thể khác artifact đã kiểm thử. Giữ cùng digest xuyên suốt release.
- **Chỉ kiểm tra config syntax:** giá trị có thể đúng kiểu nhưng sai endpoint hoặc quota. Thực hiện semantic validation.
- **Copy config staging sang production:** có thể mang endpoint, credential hoặc flag sai. Review environment binding và diff.
- **Lưu secret trong manifest:** dễ lộ qua source control hoặc log. Dùng secret reference và workload identity.
- **Chỉ kiểm tra đăng nhập:** không xác minh authorization. Thực hiện positive/negative permission test.
- **Dùng quyền admin để triển khai:** tăng blast radius và khó audit. Cấp role hẹp theo nhiệm vụ.
- **Chạy migration không có backup/restore evidence:** khó khôi phục khi dữ liệu sai. Kiểm tra recovery trước thao tác khó đảo ngược.
- **Không kiểm tra backward compatibility:** application cũ có thể lỗi trong lúc rollout. Dùng expand-and-contract và sequencing.
- **Coi backup job thành công là restore proof:** chưa chứng minh RTO/RPO. Thực hiện restore test đại diện.
- **Không kiểm tra queue và event version:** consumer cũ/mới có thể xử lý sai hoặc tạo duplicate. Kiểm tra schema, offset và idempotency.
- **Không kiểm tra workload identity:** laptop truy cập được nhưng pod production không truy cập dependency. Test từ đúng runtime identity.
- **Không khóa release input sau approval:** artifact/config có thể đổi mà không reapprove. Gắn approval với manifest/version cụ thể.
- **Coi BLOCKED là PASS:** không có kết quả không có nghĩa là đạt. Giữ gate mở và xử lý blocker.
- **Không có stop condition:** preflight pass nhưng không biết dừng khi điều kiện đổi. Gắn guardrail, owner và trigger.

Kiểm tra điều kiện đầu vào về artifact, cấu hình, dữ liệu và quyền giúp bảo đảm release được triển khai từ đúng nguồn, với đúng hành vi, dữ liệu tương thích và danh tính có quyền phù hợp. Khi mỗi gate có tiêu chí chấp nhận, evidence, owner và cách xử lý khi không đạt, đội có thể đưa ra quyết định go/no-go rõ ràng và giữ khả năng truy vết sau triển khai. Đây là nền tảng để ORR xác nhận dịch vụ có thể được đưa vào production và bàn giao cho vận hành một cách an toàn.
