# Đối chiếu kiến trúc, cấu hình và artifact với hệ thống sắp phát hành

Một release có thể có source code đã review, pipeline xanh và tài liệu kiến trúc đầy đủ nhưng vẫn không phản ánh đúng hệ thống sắp chạy trong production. Image được build có thể khác image đã test; manifest có thể trỏ tới tag thay đổi được; cấu hình production có thể lệch khỏi cấu hình đã review; một dependency hoặc network rule có thể không xuất hiện trong sơ đồ; hoặc database migration chưa tương thích với phiên bản ứng dụng đang triển khai. Những khác biệt này khiến bằng chứng release không còn đại diện cho hệ thống thực tế.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, đối chiếu kiến trúc, cấu hình và artifact là bước xác minh rằng thứ đã được thiết kế, review, build và kiểm thử chính là thứ sẽ được triển khai. Nhóm cần liên kết source revision, build, artifact digest, cấu hình, hạ tầng, dependency, migration và deployment target trong một release record có thể truy vết. Operational Readiness Review (ORR) sử dụng bằng chứng này để đánh giá tính nhất quán, phát hiện drift, xác nhận các điều kiện vận hành và đưa ra quyết định go/no-go.

Mục tiêu không phải tạo thêm tài liệu cho đủ hồ sơ. Mục tiêu là trả lời bằng chứng cứ: release candidate này gồm những gì, sẽ chạy ở đâu, phụ thuộc vào thành phần nào, được cấu hình ra sao, có khác với baseline đã phê duyệt không và ai đã xác nhận các khác biệt đó.

## 1. Đối chiếu là gì và vì sao cần thực hiện?

Đối chiếu (reconciliation) là việc so sánh nhiều nguồn mô tả cùng một hệ thống để xác định chúng có thống nhất hay không. Với một release, các nguồn thường gồm:

- Kiến trúc đã được review và các quyết định kiến trúc (ADR).
- Service catalog, dependency inventory và topology.
- Infrastructure as Code (IaC), deployment manifest và policy.
- Cấu hình theo môi trường và feature flag.
- Source revision, build record và release manifest.
- Artifact thực tế: container image, package, binary, chart hoặc bundle.
- SBOM, chữ ký, provenance và security scan.
- Database schema/migration và compatibility matrix.
- Deployment plan, runtime inventory và trạng thái thực tế của cluster/host.
- Change record, test evidence và approval.

Mỗi nguồn trả lời một phần khác nhau. Sơ đồ kiến trúc thể hiện ý định và quan hệ; IaC thể hiện cấu hình hạ tầng được khai báo; release manifest xác định artifact; runtime inventory cho biết thứ đang chạy. Không nguồn nào đơn lẻ chứng minh toàn bộ hệ thống đã khớp.

### Các câu hỏi đối chiếu cốt lõi

- Service và phiên bản nào đang được phát hành?
- Source revision nào tạo ra artifact?
- Artifact digest nào đã được kiểm thử và phê duyệt?
- Deployment manifest có dùng đúng digest đó không?
- Runtime target có đúng cluster, account, region, namespace và tenant không?
- Cấu hình production có khớp với baseline đã review không?
- Secret reference và identity có đúng môi trường không?
- Dependency, port, route, storage và permission có nằm trong kiến trúc đã duyệt không?
- Database migration có tương thích với phiên bản trước và sau release không?
- Có thay đổi thủ công hoặc drift chưa được giải thích không?
- Bằng chứng nào xác nhận release candidate đã được kiểm tra và ai chịu trách nhiệm?

## 2. Phân biệt trạng thái mong muốn, đã khai báo và đang chạy

Một sai lầm phổ biến là coi file cấu hình hoặc sơ đồ là trạng thái thực tế. Cần phân biệt ít nhất ba lớp:

| Lớp | Ý nghĩa | Nguồn ví dụ |
|---|---|---|
| Intended state | Trạng thái kiến trúc và vận hành được phê duyệt | Architecture diagram, ADR, service contract, target topology |
| Declared state | Trạng thái được khai báo để triển khai | IaC, Helm/Kustomize manifest, Terraform plan, config repository |
| Observed state | Trạng thái đang tồn tại hoặc thực sự chạy | Cloud inventory, cluster API, runtime digest, effective config, network policy |

Release readiness cần so sánh cả ba. Nếu intended state yêu cầu workload chạy trong private subnet, declared state tạo private subnet nhưng observed state có endpoint public thì vẫn có drift. Nếu manifest khai báo image digest đúng nhưng pod đang chạy image khác, release evidence chưa đủ.

### Mô hình đối chiếu

~~~mermaid
flowchart TD
    A[Approved architecture and ADR] --> D[Reconciliation]
    B[Declared IaC and deployment config] --> D
    C[Release manifest and artifact evidence] --> D
    E[Observed infrastructure and runtime] --> D
    F[Tests, scans and change approvals] --> D
    D --> G{Consistent and approved?}
    G -->|Yes| H[Release readiness evidence]
    G -->|No| I[Drift or mismatch record]
    I --> J[Fix, approve exception or block]
    J --> D
~~~

Sơ đồ mô tả vòng đối chiếu. Trạng thái observed cần được lấy gần thời điểm release vì inventory và runtime có thể thay đổi sau lần kiểm tra trước.

## 3. Xác định source of truth cho từng loại thông tin

Không phải mọi loại dữ liệu đều có cùng một nguồn chuẩn. Cần quy định nguồn authoritative và owner cho từng loại.

| Thông tin | Nguồn chuẩn thường dùng | Owner |
|---|---|---|
| Service name, tier và owner | Service catalog | Service owner |
| Kiến trúc và trust boundary | Architecture repository/ADR đã duyệt | Architect/service owner |
| Dependency và interface | Service catalog, contract và dependency inventory | Service/dependency owner |
| Infrastructure definition | IaC repository và reviewed plan | Platform/infrastructure owner |
| Application configuration | Config repository/schema và environment overlay | Application/platform owner |
| Secret value | Secret manager/KMS | Security/platform owner |
| Secret reference/version | Deployment config và secret manager metadata | Service/platform owner |
| Source revision | Version control commit/tag được xác nhận | Development owner |
| Artifact identity | Registry digest và build record | Build/release owner |
| Artifact contents | SBOM, scan report và provenance | Security/release engineering |
| Database schema | Migration repository và schema registry nếu có | Data/database owner |
| Runtime state | Cluster/cloud/runtime inventory | Operations/platform owner |
| Release approval | Change/release record | Change approver |

Nguồn chuẩn cần có version, quyền truy cập và lịch sử thay đổi. Một file được gửi qua chat hoặc đính kèm email không nên trở thành nguồn chuẩn nếu không có kiểm soát phiên bản và owner.

### Khi các nguồn mâu thuẫn

Không tự chọn nguồn thuận tiện nhất. Ghi mismatch, xác định owner của từng nguồn và yêu cầu người có thẩm quyền quyết định nguồn nào được sửa. Ví dụ, nếu ADR mô tả hai replica nhưng IaC chỉ tạo một replica, cần xác định thiết kế đã thay đổi hay IaC thiếu cập nhật.

### Ghi nhận baseline

Mỗi release nên tham chiếu baseline cụ thể:

- Architecture revision/ADR version.
- IaC commit hoặc plan ID.
- Config revision.
- Release manifest version.
- Schema/migration version.
- Security policy version.

Không ghi chung chung "theo kiến trúc mới nhất". Phải chỉ ra revision đã được review.

## 4. Đối chiếu kiến trúc và topology

Kiến trúc mô tả thành phần, ranh giới và quan hệ. Đối chiếu cần xác minh topology thực tế tương ứng với thiết kế được phê duyệt và các thay đổi đã có approval.

### Thành phần cần kiểm tra

- Service, worker, scheduler và background process.
- API gateway, ingress, load balancer và service mesh.
- Database, cache, object storage, search và message broker.
- Identity provider, IAM role, service account và trust relationship.
- Network segment, subnet, route, firewall và security group.
- DNS, certificate, TLS termination và mTLS.
- Region, availability zone, cluster, namespace và node pool.
- External API, SaaS, vendor và partner integration.
- Backup, replication, monitoring và recovery component.

### Các quan hệ cần xác minh

- Ai gọi ai, qua protocol và endpoint nào?
- Luồng dữ liệu có đi qua trust boundary nào?
- Thành phần nào nhận dữ liệu nhạy cảm?
- Dependency có timeout, retry, rate limit và circuit breaker không?
- Có single point of failure hoặc shared failure domain không?
- Có outbound path hoặc inbound exposure mới không?
- Có resource hoặc permission nào rộng hơn thiết kế?
- Có component nào trong runtime nhưng không có owner?

### Sơ đồ phải phản ánh đúng phạm vi

Phân biệt logical architecture, deployment topology, data flow và network/security diagram. Một sơ đồ logical không nhất thiết thể hiện mọi subnet hoặc policy. ORR cần đúng loại sơ đồ cho câu hỏi đang kiểm tra và liên kết giữa chúng.

### Đối chiếu theo môi trường

Production có thể khác staging về region, scale, identity, data classification hoặc network segmentation. Khác biệt có chủ đích phải được ghi thành environment-specific decision và được review. Không yêu cầu mọi môi trường giống hệt nhau nếu điều đó không phù hợp; cần chứng minh các khác biệt không phá vỡ assumption của test và thiết kế.

## 5. Đối chiếu dependency và interface

Một dependency xuất hiện trong code nhưng không có trong inventory là khoảng trống ownership và incident readiness. Một dependency trong sơ đồ nhưng không còn được sử dụng có thể tạo quyền hoặc resource thừa.

Đối chiếu:

- Service catalog với runtime call/connection inventory.
- Dependency manifest/SBOM với thành phần thực tế trong artifact.
- API contract với endpoint và schema được triển khai.
- Event/topic/subscription với consumer và owner.
- Vendor list với outbound endpoint, account và credential reference.
- Timeout/retry/quota assumption với config thực tế.
- Dependency health check và alert với runbook.

### Interface contract

Với API hoặc event, kiểm tra:

- Version và compatibility policy.
- Request/response schema.
- Required/optional field và default.
- Error code và retryability.
- Idempotency và ordering.
- Authentication/authorization.
- Timeout, rate limit và payload limit.
- Deprecation policy.

Một dependency update có thể giữ API name nhưng đổi semantics, quota hoặc error behavior. Ghi version và evidence của compatibility test.

## 6. Đối chiếu Infrastructure as Code với hạ tầng thực tế

IaC mô tả trạng thái mong muốn nhưng resource thực tế có thể bị thay đổi ngoài pipeline. Drift có thể đến từ thao tác khẩn cấp, console change, automation khác, policy update hoặc state file không còn đồng bộ.

### Nguồn drift thường gặp

- Thay security group hoặc firewall trực tiếp trên cloud console.
- Thay replica count, autoscaling hoặc node pool thủ công.
- Tạo bucket/database/resource ngoài IaC.
- Thay DNS, certificate hoặc route.
- Console hotfix sau incident chưa được đưa lại vào repository.
- IaC state bị stale hoặc import thiếu resource.
- Provider default thay đổi sau upgrade.
- Policy/organization guardrail được cập nhật độc lập.

### Quy trình đối chiếu

1. Chốt commit IaC và provider/module version.
2. Tạo plan/diff từ state đã refresh.
3. Thu thập inventory thực tế ở đúng account/project/region.
4. So sánh resource, property, policy và relationship.
5. Phân loại drift: expected, approved temporary, accidental hoặc unknown.
6. Đánh giá blast radius và security impact.
7. Sửa IaC hoặc tạo exception có owner/expiry.
8. Apply theo change process và kiểm tra observed state sau apply.

### Không apply plan mù quáng

Plan có thể đề xuất xóa hoặc thay thế resource do state sai hoặc do drift có chủ đích. Review destructive action, data retention, dependency và maintenance window trước khi apply. Với production, cần approver theo policy.

### Drift record

Mỗi mismatch nên ghi:

- Resource ID và environment.
- Property expected và observed.
- Nguồn phát hiện và thời điểm.
- Người/automation có thể đã tạo thay đổi.
- Tác động bảo mật, khả dụng và dữ liệu.
- Cách khắc phục hoặc lý do giữ khác biệt.
- Owner, approver và expiry nếu là exception.
- Bằng chứng sau khi xử lý.

## 7. Đối chiếu cấu hình theo môi trường

Cấu hình ảnh hưởng trực tiếp đến hành vi runtime. Một image giống nhau nhưng config khác có thể tạo ra hệ thống khác nhau về endpoint, timeout, feature, permission, capacity và data handling.

### Các nhóm cấu hình

- Application properties và environment variables.
- Database connection, pool và migration mode.
- Dependency endpoint, timeout, retry và circuit breaker.
- Queue/topic, consumer concurrency và retention.
- Cache TTL, namespace và invalidation.
- Feature flag và rollout percentage.
- Authentication, authorization và CORS.
- TLS, certificate reference và trust bundle.
- Logging, tracing, metrics và sampling.
- Resource request/limit, autoscaling và quota.
- Network policy, ingress/egress và allowlist.
- Backup, retention, recovery và replication.

### Cấu hình dùng chung và cấu hình riêng môi trường

Tách:

- Default an toàn dùng chung.
- Overlay theo environment/region.
- Secret reference.
- Feature flag có owner.
- Runtime parameter có thể thay đổi.

Không copy nguyên file production sang staging nếu nó chứa endpoint hoặc quyền không phù hợp. Cũng không để mỗi môi trường tự phát triển cấu hình riêng mà không có baseline và lý do.

### Đối chiếu effective configuration

File trong Git có thể không phải cấu hình cuối cùng. Giá trị có thể bị override bởi environment variable, ConfigMap, secret manager, command-line argument, admission policy hoặc platform default.

Vì vậy, cần kiểm tra effective configuration ở runtime theo cách an toàn:

- Lấy tên key và version/reference, không dump secret value.
- Xác minh precedence và nguồn override.
- So sánh với approved config revision.
- Kiểm tra giá trị quan trọng như endpoint, timeout, TLS, auth và resource limit.
- Ghi thời điểm quan sát và workload/version áp dụng.

### Secret không được đưa vào evidence

Không chụp hoặc export giá trị password, token, private key hay connection string có secret. Dùng secret name, version ID, rotation timestamp và metadata reference. Nếu cần xác minh secret đúng, dùng cơ chế kiểm tra tại secret manager hoặc test authentication có kiểm soát.

## 8. Đối chiếu artifact với source và build

Artifact là đơn vị thực tế được triển khai: container image, package, binary, chart, static bundle hoặc deployment archive. Source revision không tự chứng minh artifact đã được build từ source đó.

### Các định danh cần liên kết

- Repository và source commit SHA.
- Branch/tag và trạng thái review.
- Build pipeline ID/run ID.
- Builder identity và build environment.
- Dependency lockfile và toolchain version.
- Artifact name/version.
- Immutable digest/checksum.
- Registry/repository location.
- SBOM và vulnerability scan reference.
- Signature và provenance/attestation.
- Test report gắn với digest.

### Dùng digest thay cho tag có thể thay đổi

Tag như latest, stable hoặc release có thể được trỏ sang nội dung khác. Release manifest nên pin image bằng digest bất biến, ví dụ:

~~~text
registry.example.internal/orders/api@sha256:<digest>
~~~

Giá trị digest trong ví dụ là placeholder. Trong release record thật, dùng digest được registry/build system trả về và xác minh.

### Provenance và chain of custody

Provenance cho biết artifact được tạo từ source nào, bởi builder nào, với quy trình và dependency nào. Tổ chức có thể dùng signed build attestation hoặc cơ chế tương đương để chứng minh artifact không bị thay đổi sau build.

Kiểm tra:

- Build đến từ pipeline được tin cậy.
- Source revision đã được review và không có thay đổi ngoài quy trình.
- Dependency được resolve từ nguồn được phép.
- Artifact digest khớp giữa build, registry, test và deploy.
- Signature/attestation hợp lệ và issuer được tin cậy.
- Artifact không bị ghi đè sau khi phê duyệt.

### SBOM và dependency scan

SBOM mô tả thành phần trong artifact. Đối chiếu SBOM với dependency manifest và scan report để phát hiện package ngoài dự kiến, version khác hoặc thư viện dễ bị ảnh hưởng. SBOM cần gắn với digest cụ thể; SBOM của một build khác không đại diện cho artifact sắp phát hành.

## 9. Đối chiếu deployment manifest và runtime

Deployment manifest là ý định triển khai; runtime inventory cho biết workload thực tế đã nhận artifact và cấu hình nào.

Kiểm tra:

- Namespace, cluster, account, region và environment.
- Workload name, replica count và rollout strategy.
- Image digest và package version.
- ConfigMap/config revision và secret reference/version.
- Resource request/limit và autoscaling.
- Service, ingress, route và network policy.
- Service account, IAM role và permission.
- Volume, storage class và mount.
- Health/readiness/liveness probe.
- Pod/instance đang chạy, pending hoặc crash loop.
- Rollout status và instance còn version cũ.

### Mixed version trong rollout

Trong rolling deployment, nhiều phiên bản có thể cùng chạy tạm thời. Cần xác định:

- Khoảng thời gian mixed version được phép.
- API/event/schema có tương thích ngược không.
- Job hoặc worker nào phải được nâng cấp theo thứ tự.
- Khi nào rollout được coi là hoàn tất.
- Cách phát hiện instance bị kẹt ở phiên bản cũ.

Không đánh dấu release hoàn tất chỉ vì deployment controller báo success nếu runtime còn instance cũ ngoài chính sách.

### Post-deploy verification

Sau triển khai, thu thập runtime digest, config revision và trạng thái rollout. So sánh với release manifest. Nếu platform tự inject sidecar hoặc mutate resource, xác định mutation được phép và nguồn policy để không coi mọi khác biệt là drift bất thường.

## 10. Kiểm tra compatibility giữa application, schema và dependency

Release có thể gồm nhiều thành phần được triển khai theo thứ tự khác nhau. Tính tương thích cần được xác minh cho cả trạng thái trước, trong và sau rollout.

### Database migration

- Migration có đúng thứ tự và version không?
- Có destructive change không?
- Phiên bản application cũ có chạy được với schema mới trong rolling window không?
- Có backfill hoặc index build dài không?
- Có lock hoặc downtime risk không?
- Rollback có khả thi hay cần roll-forward?
- Có backup/restore point trước migration không?

### API và event schema

- Consumer cũ có hiểu payload mới không?
- Producer mới có phát field mà consumer cũ không xử lý được không?
- Có thay đổi ordering, retry hoặc idempotency không?
- Version compatibility và deprecation có được ghi nhận?
- Có contract test cho consumer/provider không?

### Runtime và platform

- JDK/runtime version tương thích với base image và platform không?
- Kernel, architecture, libc hoặc native library có phù hợp?
- Helm chart/operator/CRD có đúng version?
- Admission policy hoặc service mesh có thay đổi behavior?
- TLS/cipher/certificate chain có tương thích?

### Dependency version

Ghi version thực tế của managed service, SDK, driver, broker protocol và API. Không giả định dependency tự động tương thích vì endpoint không đổi.

## 11. Release manifest: một bản mô tả thống nhất

Release manifest tập hợp những thành phần cần thiết để tái tạo và kiểm tra release. Nó nên được tạo tự động từ pipeline hoặc nguồn có kiểm soát, sau đó được review theo policy.

Các trường hữu ích:

- Release ID và service.
- Source commit và build ID.
- Artifact digest và registry.
- SBOM, signature và provenance reference.
- Config revision và secret reference/version.
- IaC revision/plan ID.
- Deployment manifest/chart version.
- Database migration/schema version.
- Dependency/API version.
- Target environment/region.
- Test evidence và security scan.
- Change record và approvals.
- Rollout strategy và rollback reference.

### Không nhúng secret vào manifest

Manifest là bằng chứng và có thể được lưu lâu dài. Chỉ chứa tên secret, version ID hoặc reference có kiểm soát quyền. Không chứa giá trị secret, private key, token hoặc dữ liệu production.

### Manifest phải khớp artifact đã test

Nếu performance/security test chạy trên digest A nhưng release manifest trỏ digest B, kết quả test không chứng minh B đạt. Cần build lại và chạy test phù hợp hoặc chứng minh hai digest là cùng artifact bằng cơ chế tin cậy.

## 12. Đối chiếu bảo mật và policy

Đối chiếu không chỉ tìm khác biệt cấu hình mà còn xác minh khác biệt có vi phạm policy hay không.

Kiểm tra:

- Image/package vulnerability và license policy.
- Signature, provenance và trusted registry.
- SBOM completeness và dependency source.
- IAM role, service account và least privilege.
- Network exposure, ingress/egress và security group.
- TLS, encryption at rest và key reference.
- Secret scan và secret rotation status.
- Audit logging, retention và access.
- Runtime security policy/admission control.
- Data residency, classification và privacy setting.

### Phân biệt policy violation và approved deviation

Một khác biệt có thể được phê duyệt do yêu cầu đặc thù, nhưng approval phải có scope, lý do, risk owner, compensating control và expiry/review date. Không biến exception thành baseline mặc định.

### Kiểm tra cấu hình nhạy cảm

Không in toàn bộ environment variable hoặc manifest chứa secret ra CI log. Dùng policy check để xác minh key/value theo allowlist hoặc metadata; redact evidence trước khi chia sẻ.

## 13. Phân loại mismatch và xử lý drift

Không phải mọi khác biệt đều là lỗi. Cần phân loại để xử lý đúng.

| Loại mismatch | Ví dụ | Hành động |
|---|---|---|
| Approved difference | Production có replica/capacity lớn hơn staging theo design | Liên kết approval và xác minh đúng scope |
| Expected runtime mutation | Platform inject sidecar hoặc default label | Xác nhận mutation policy và observed state |
| Temporary emergency change | Firewall rule được mở trong incident | Ghi expiry, owner và kế hoạch chuẩn hóa |
| Unintended drift | Security group mở rộng ngoài IaC | Đánh giá impact, khắc phục và audit |
| Artifact mismatch | Runtime digest khác release manifest | Dừng rollout hoặc xác minh provenance trước khi tiếp tục |
| Config mismatch | Timeout/endpoint khác baseline | Xác định nguồn override và sửa/approve |
| Architecture mismatch | Dependency mới không có trong diagram/inventory | Cập nhật design sau review hoặc loại bỏ thay đổi |
| Evidence gap | Thiếu scan/test report gắn với digest | Bổ sung bằng chứng hoặc block release |

### Quy trình xử lý mismatch

1. Ghi nhận mismatch với expected và observed value.
2. Xác định nguồn và thời điểm phát hiện.
3. Đánh giá security, availability, data và compliance impact.
4. Chỉ định accountable owner.
5. Quyết định sửa, giữ có chủ đích hay chặn release.
6. Nếu giữ khác biệt, tạo exception có approver và expiry.
7. Cập nhật nguồn chuẩn nếu thiết kế đã thay đổi.
8. Kiểm tra lại observed state và lưu bằng chứng đóng.

### Khi nào phải block?

Các mismatch thường là blocker:

- Artifact digest không khớp artifact đã test/phê duyệt.
- Runtime chạy image hoặc package không rõ nguồn.
- Secret/identity/permission sai môi trường hoặc vượt quyền.
- Public exposure hoặc network path ngoài thiết kế chưa được duyệt.
- Schema migration có nguy cơ mất dữ liệu hoặc không tương thích.
- Thiếu bằng chứng security bắt buộc.
- Drift ảnh hưởng backup, replication, monitoring hoặc recovery.
- Không xác định được owner hoặc nguồn chuẩn của thành phần critical.

Người có thẩm quyền có thể chấp nhận một số rủi ro theo policy, nhưng không được bỏ qua mismatch mà không ghi lại.

## 14. Quy trình đối chiếu trước release

### Bước 1: Chốt release candidate

- Chọn source revision và build.
- Tạo release ID.
- Freeze các thay đổi không thuộc release.
- Pin artifact digest.
- Chốt config, IaC, manifest và schema revision.

### Bước 2: Thu thập baseline đã duyệt

- Architecture/ADR revision.
- Dependency inventory.
- IaC baseline và plan.
- Config schema/overlay.
- Security policy và compliance requirement.
- Compatibility matrix.

### Bước 3: Thu thập trạng thái declared và observed

- Render manifest theo đúng target environment.
- Lấy IaC plan và inventory thực tế.
- Lấy runtime workload/digest.
- Xác minh effective config metadata.
- Kiểm tra secret reference và identity.
- Lấy database schema/migration state.

### Bước 4: So sánh

- Kiến trúc với topology và dependency thực tế.
- IaC với cloud/cluster resource.
- Config baseline với effective config.
- Release manifest với registry và runtime digest.
- SBOM với dependency manifest.
- Schema migration với application compatibility.
- Security policy với observed permission/exposure.

### Bước 5: Phân loại và xử lý mismatch

- Sửa source/manifest/config/IaC nếu sai.
- Review lại architecture nếu thiết kế đã thay đổi.
- Tạo exception nếu khác biệt được chấp nhận.
- Block release nếu mismatch nghiêm trọng hoặc chưa có evidence.

### Bước 6: Xác minh lại sau sửa

- Rebuild nếu source hoặc dependency thay đổi.
- Tạo digest mới và cập nhật manifest.
- Chạy lại test/scan bị ảnh hưởng.
- Render IaC plan/config mới.
- Xác minh observed state.

### Bước 7: Đóng gói release evidence

- Gắn mọi report vào release ID và artifact digest.
- Ghi owner, reviewer, approver và timestamp.
- Lưu mismatch/exception và trạng thái.
- Đưa go/no-go recommendation cho ORR.

## 15. Kiểm tra sau deploy và đối chiếu liên tục

Đối chiếu không kết thúc khi release được phê duyệt. Sau deploy, observed state cần được so sánh với manifest và baseline để phát hiện lỗi rollout hoặc drift mới.

### Post-deploy checks

- Runtime digest khớp manifest.
- Config revision/effective config khớp approved version.
- Replica count, resource limit và topology đạt.
- Dependency connection và endpoint đúng.
- Schema migration hoàn tất.
- Health/readiness probe và synthetic transaction đạt.
- SLI/SLO, latency, error và saturation trong ngưỡng.
- Alert, dashboard, tracing và log hoạt động.
- Backup/replication và recovery control không bị ảnh hưởng.
- Không còn pod/instance chạy phiên bản cũ ngoài rollout policy.

### Continuous drift detection

Có thể chạy kiểm tra theo lịch hoặc theo event:

- Cloud configuration drift.
- Kubernetes manifest/runtime drift.
- IAM policy và permission drift.
- DNS/network/certificate drift.
- Secret reference/version drift.
- Artifact/image drift.
- Feature flag và runtime parameter drift.

Drift detection cần có suppression/exception hợp lệ, owner và alert route. Không gửi page cho mọi thay đổi metadata vô hại; phân loại theo impact và policy.

## 16. Ownership, review và phê duyệt

Đối chiếu cần nhiều vai trò nhưng phải có người chịu trách nhiệm cuối cho từng phần.

| Vai trò | Trách nhiệm |
|---|---|
| Service owner | Xác nhận release scope, hành vi service và readiness tổng thể |
| Architect/technical lead | Xác nhận kiến trúc, ADR, dependency và interface |
| Release/build owner | Xác nhận source, pipeline, artifact digest và provenance |
| Platform/infrastructure owner | Xác nhận IaC, topology, network, runtime và observed state |
| Application/config owner | Xác nhận config revision, feature flag và effective values |
| Database/data owner | Xác nhận schema, migration, backup và data compatibility |
| Security owner | Xác nhận SBOM, scan, signature, IAM, secret và policy |
| Operations/on-call | Xác nhận dashboard, alert, runbook và post-deploy checks |
| Change approver | Phê duyệt release/change theo thẩm quyền |
| Risk/business owner | Chấp nhận residual risk và tác động nghiệp vụ |

### Nguyên tắc review

- Người tạo thay đổi không tự phê duyệt toàn bộ thay đổi critical nếu policy yêu cầu separation of duties.
- Reviewer cần truy cập được evidence gốc, không chỉ summary.
- Approval phải gắn với revision/digest cụ thể.
- Nếu artifact hoặc config đổi sau approval, đánh giá lại phạm vi approval.
- Exception phải có expiry và owner.

## 17. Quản lý bằng chứng và khả năng truy vết

Evidence cần được lưu theo release ID, có quyền truy cập và retention phù hợp. Người review phải có thể đi từ một quyết định tới nguồn bằng chứng và ngược lại.

### Evidence index

Một index nên chứa:

- Release ID và service.
- Source commit, build ID và artifact digest.
- Architecture/ADR revision.
- IaC commit/plan và drift report.
- Config revision và secret metadata reference.
- SBOM, scan, signature và provenance.
- Schema/migration version và compatibility report.
- Test run ID và test report.
- Deployment record và runtime inventory.
- Mismatch/exception register.
- Approval và go/no-go record.

### Integrity và retention

- Lưu report ở hệ thống được kiểm soát quyền.
- Bảo vệ log/evidence khỏi sửa đổi không được phép.
- Ghi timestamp và người tạo.
- Giữ hash/checksum nếu cần xác minh file.
- Không lưu secret hoặc PII không cần thiết.
- Retention theo policy, hợp đồng và nghĩa vụ pháp lý.
- Liên kết evidence thay vì sao chép dữ liệu nhạy cảm qua nhiều nơi.

### Evidence freshness

Evidence có thể hết giá trị khi source, config, artifact hoặc target thay đổi. Ghi thời điểm thu thập và điều kiện invalidation. Ví dụ, runtime inventory trước một hotfix không chứng minh trạng thái sau hotfix.

## 18. Mẫu release manifest

Mẫu dưới đây mô tả các định danh cần liên kết. Các giá trị trong ngoặc vuông là placeholder.

~~~yaml
release_manifest:
  release_id: "REL-2026-042"
  service: "order-api"
  target:
    environment: "production"
    region: "[region]"
    cluster: "[cluster reference]"
    namespace: "[namespace]"
  source:
    repository: "[repository reference]"
    commit_sha: "[immutable commit]"
    reviewed_change: "[pull request/change reference]"
  build:
    pipeline_id: "[build run ID]"
    builder_identity: "[trusted builder]"
    toolchain: "[runtime/build tool versions]"
  artifact:
    name: "order-api"
    version: "[release version]"
    registry: "[registry reference]"
    digest: "sha256:[artifact digest]"
    signature: "[signature/attestation reference]"
    provenance: "[provenance reference]"
    sbom: "[sbom reference]"
  configuration:
    revision: "[config commit]"
    environment_overlay: "[overlay reference]"
    secret_references:
      - name: "orders-db-credential"
        version: "[secret version reference]"
  infrastructure:
    iac_revision: "[iac commit]"
    plan_id: "[reviewed plan]"
    deployment_manifest: "[manifest/chart version]"
  data:
    schema_version: "[schema version]"
    migrations: "[migration set reference]"
  evidence:
    test_run: "[test run ID]"
    security_scan: "[scan report]"
    drift_report: "[reconciliation report]"
  change:
    record: "[change ID]"
    approver: "[approver reference]"
    status: "pending"
~~~

## 19. Mẫu mismatch và drift record

~~~yaml
release_mismatch:
  id: "DRIFT-2026-017"
  release_id: "REL-2026-042"
  resource:
    type: "kubernetes-deployment"
    name: "order-api"
    environment: "production"
  comparison:
    source_of_truth: "[approved manifest reference]"
    expected: "registry/order-api@sha256:[approved digest]"
    observed: "registry/order-api@sha256:[runtime digest]"
  classification: "artifact-mismatch"
  impact:
    security: "[assessment]"
    availability: "[assessment]"
    data: "[assessment]"
  decision:
    action: "block-rollout"
    owner: "[accountable owner]"
    approver: "[decision authority]"
    exception_expiry: null
  remediation:
    change_reference: "[change ID]"
    verification_evidence: "[post-fix report]"
    status: "open"
~~~

Không đưa secret value vào mismatch record. Lưu expected/observed value chỉ khi chúng không nhạy cảm; nếu là cấu hình bảo mật, dùng reference đã redaction và nơi lưu evidence có kiểm soát.

## 20. Ví dụ: phát hiện image production khác image đã kiểm thử

Pipeline build order-api từ một commit đã review, tạo image và chạy functional, performance cùng security tests. Report test ghi nhận artifact digest A. Release manifest cũng được tạo với digest A.

Trong bước triển khai production, manifest bị chỉnh sang tag stable. Tag này đã được cập nhật sau test và hiện trỏ tới digest B. Deployment controller báo rollout thành công, nhưng runtime inventory cho thấy pod đang chạy digest B.

**Đối chiếu:** Release owner so sánh source/build record, test report, manifest và runtime digest. Kết quả cho thấy test evidence chỉ áp dụng cho digest A; digest B chưa được kiểm tra. Đây là artifact mismatch, không thể coi rollout thành công là bằng chứng release đạt.

**Xử lý:** Nhóm dừng mở rộng rollout, xác minh nguồn digest B và lý do tag thay đổi. Nếu B là artifact ngoài release candidate, chuyển workload về digest A đã được phê duyệt hoặc tạo release candidate mới từ B, chạy lại test/scan phù hợp và cập nhật manifest. Không sửa report cũ để thay digest.

**Xác minh:** Runtime inventory được đọc lại sau khi triển khai. Tất cả instance trong scope chạy digest được phê duyệt; config revision, migration và deployment status cũng được đối chiếu. Evidence index liên kết build, digest, test report, change và post-deploy verification.

Ví dụ cho thấy image tag không bất biến và deployment success không chứng minh artifact đúng. Digest phải được giữ xuyên suốt build, test, approval và runtime.

## 21. Ví dụ: cấu hình production lệch khỏi baseline đã review

Một release thay đổi timeout và retry policy cho payment provider. Config repository ghi timeout 2 giây, retry tối đa hai lần với backoff. Tuy nhiên, effective runtime configuration ở production cho thấy timeout 10 giây và retry không giới hạn do environment variable được inject từ một secret/config platform cũ.

**Đối chiếu:** Nhóm kiểm tra config revision, deployment manifest, environment variable source và effective runtime metadata. Không export giá trị secret; chỉ xác định key, nguồn override và version.

**Đánh giá:** Timeout dài làm request giữ connection lâu hơn, retry không giới hạn có thể khuếch đại tải khi provider chậm. Đây là mismatch có ảnh hưởng đến performance và resilience.

**Xử lý:** Application/config owner xác định precedence, sửa nguồn override và cập nhật baseline. Change được review; test payment timeout, retry/idempotency và load được chạy lại trên cấu hình tương ứng. Nếu cần giữ cấu hình tạm thời, phải có exception, owner, guardrail và expiry.

**Xác minh:** Effective config được kiểm tra lại ở runtime, không chỉ đọc file Git. Dashboard theo dõi timeout, retry count, connection pool và provider error sau deploy.

## 22. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác minh hệ thống sắp phát hành khớp với kiến trúc, cấu hình và artifact đã được review/test, đồng thời mọi khác biệt đều có owner và quyết định.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Architecture baseline | Diagram, ADR revision và service boundary | Baseline nào đã được phê duyệt? |
| Dependency/topology | Dependency inventory, data flow và runtime topology | Có thành phần hoặc đường kết nối ngoài thiết kế không? |
| IaC | Commit, plan, provider version và drift report | Hạ tầng khai báo có khớp observed state không? |
| Configuration | Config revision, overlay và effective config metadata | Giá trị runtime có đúng baseline không? |
| Secret/identity | Secret reference/version, IAM role và access review | Có secret đúng môi trường và quyền tối thiểu không? |
| Source/build | Commit SHA, review record và pipeline ID | Artifact được tạo từ source đã duyệt không? |
| Artifact | Digest, registry, signature và provenance | Artifact đã test có đúng artifact sắp chạy không? |
| SBOM/security | SBOM gắn digest, scan và policy result | Thành phần và rủi ro bảo mật đã được kiểm tra chưa? |
| Schema/dependency compatibility | Migration set, contract test và compatibility matrix | Các phiên bản có thể cùng tồn tại trong rollout không? |
| Deployment/runtime | Manifest, rollout status và runtime inventory | Runtime có khớp release manifest không? |
| Mismatch/exception | Drift register, owner, approver và expiry | Khác biệt đã được xử lý hoặc chấp nhận đúng thẩm quyền chưa? |
| Post-deploy | Runtime digest/config, health, SLI và alert | Có xác minh trạng thái sau triển khai không? |
| Evidence integrity | Evidence index, access control và timestamps | Có thể truy vết và tin cậy bằng chứng không? |
| Approval | Change record và release decision | Approval gắn với đúng revision/digest không? |

### Tiêu chí sẵn sàng tối thiểu

Trước khi release được phê duyệt, cần chứng minh:

- Có architecture/ADR baseline cụ thể và owner.
- Dependency, trust boundary và topology được đối chiếu với target.
- IaC plan và observed infrastructure không có drift chưa được giải thích.
- Effective configuration khớp baseline; secret chỉ được tham chiếu an toàn.
- Source revision, build ID và artifact digest liên kết được.
- Artifact đã test, scan, ký và phê duyệt là artifact được triển khai.
- SBOM, provenance và security evidence gắn với đúng digest.
- Schema migration và dependency version tương thích với rollout.
- Runtime inventory và post-deploy verification xác nhận đúng artifact/config.
- Mismatch có severity, owner, action và approval/expiry.
- Evidence index có thể truy vết về nguồn gốc.
- Change approval được gắn với release candidate cụ thể.

Nếu không chứng minh được artifact production trùng artifact đã test, hoặc không xác định được effective configuration, chưa đủ cơ sở phát hành. Ghi mismatch và xử lý trước khi tiếp tục.

## 23. Những sai lầm thường gặp

**Coi sơ đồ kiến trúc là trạng thái runtime.** Sơ đồ có thể lỗi thời hoặc chỉ mô tả logical view. Đối chiếu với IaC và observed inventory.

**Chỉ đọc file config trong Git.** Runtime có thể bị override bởi environment, secret platform hoặc admission policy. Kiểm tra effective configuration an toàn.

**Dùng tag thay digest.** Tag có thể trỏ sang nội dung khác sau test. Pin digest bất biến trong release manifest.

**Dùng SBOM của build khác.** SBOM không đại diện cho artifact mới. Gắn SBOM và scan với digest chính xác.

**Coi IaC plan xanh là không có drift.** State có thể stale hoặc resource nằm ngoài scope. Refresh state và đối chiếu cloud/runtime inventory.

**Apply drift tự động không review.** Plan có thể xóa hoặc thay resource quan trọng. Review destructive change và data impact.

**Không kiểm tra mixed-version compatibility.** Rolling deployment có thể chạy nhiều version cùng lúc. Kiểm tra API, event và schema compatibility.

**Bỏ qua secret và identity.** Config đúng endpoint nhưng dùng sai role hoặc secret version vẫn có thể gây outage/security issue. Kiểm tra reference, permission và rotation.

**Coi deployment success là release success.** Controller có thể rollout xong nhưng runtime digest/config sai hoặc SLI không đạt. Thực hiện post-deploy verification.

**Chấp nhận drift không có expiry.** Emergency change có thể trở thành cấu hình vĩnh viễn. Ghi owner, approver và ngày hết hạn.

**Approval không gắn với artifact.** Approval cho release candidate A không tự động áp dụng cho B. Liên kết approval với digest/config revision.

**Lưu evidence có secret.** Report hoặc screenshot có thể làm lộ credential. Redact và dùng reference có kiểm soát.

## 24. Checklist kết thúc đánh giá

Trước khi ORR xác nhận hồ sơ release đã đầy đủ, hãy kiểm tra:

- Architecture/ADR baseline có revision và approval.
- Dependency inventory, data flow và trust boundary khớp target.
- IaC revision/plan được review và drift đã phân loại.
- Observed infrastructure đúng account, region, cluster và network policy.
- Config revision, environment overlay và effective runtime config đã đối chiếu.
- Secret chỉ được tham chiếu bằng metadata, không xuất giá trị.
- Source commit, build ID, builder và artifact digest có liên kết.
- Artifact digest trong test, manifest, registry và runtime thống nhất.
- SBOM, signature, provenance và scan gắn đúng artifact.
- Schema migration, API/event contract và dependency version tương thích.
- Deployment manifest, rollout và mixed-version window được xác định.
- Mismatch/exception có impact, owner, approver và expiry.
- Post-deploy check xác minh runtime, config, SLI và alert.
- Evidence index có timestamp, quyền truy cập và retention.
- Change/release approval áp dụng cho đúng release candidate.
- Mọi blocker đã xử lý hoặc có quyết định go/no-go đúng thẩm quyền.

Đối chiếu kiến trúc, cấu hình và artifact giúp nhóm xác nhận release candidate thực sự phản ánh hệ thống đã được thiết kế, kiểm thử và phê duyệt. Khi source revision, artifact digest, cấu hình hiệu lực, hạ tầng và runtime được liên kết trong cùng một hồ sơ, mismatch có thể được phát hiện trước khi tạo tác động production. Một quyết định phát hành đáng tin cần bằng chứng đúng phiên bản, trạng thái quan sát được, owner rõ ràng và mọi sai khác đều được giải thích hoặc xử lý theo thẩm quyền.
