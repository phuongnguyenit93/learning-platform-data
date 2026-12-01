# Cung cấp hành động quay lại phiên bản với thông tin rủi ro và giới hạn

Một bản phát hành mới của <code>booking-api</code> vừa được đưa vào production. Sau vài phút, tỷ lệ đặt chỗ thất bại tăng mạnh. Developer mở Internal Developer Platform (IDP) và chọn **Rollback**. Hệ thống cần trả lời ngay: quay lại artifact digest nào? Cấu hình production nào đi cùng artifact đó? Database đã chạy migration chưa? Bản cũ còn tương thích với schema hiện tại không? Secret đã rotate hay bị revoke? Có message/event đã phát ra ngoài không thể thu hồi không? Nếu rollback chỉ thay image nhưng giữ nguyên một cấu hình lỗi, liệu sự cố có chấm dứt? Nếu rollback ứng dụng cũ gây mất dữ liệu mới thì ai chịu trách nhiệm?

**Rollback không đơn giản là deploy lại tag trước đó.** Đó là một deployment operation mới nhằm đưa một workload về một revision đã biết, với điều kiện tương thích, dữ liệu, quyền, cấu hình và runtime được kiểm tra. Có những thay đổi có thể đảo ngược nhanh; có những thay đổi chỉ có thể khắc phục bằng forward-fix hoặc restore dữ liệu; và có những side effects bên ngoài không thể “quay ngược thời gian”.

Trong một **Internal Developer Platform**, hành động quay lại phiên bản cần được cung cấp như một năng lực self-service có guardrail: developer nhìn thấy bản known-good, phạm vi rollback, rủi ro, giới hạn, điều kiện cần kiểm tra, người phê duyệt và kết quả quan sát. Platform không được hứa rollback an toàn khi chưa có bằng chứng.

Bài thuộc chương **Phân phối phần mềm** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Module hướng tới việc thiết kế IDP như **một sản phẩm nội bộ** giúp developer tự tạo service, cấp tài nguyên và triển khai qua các lộ trình chuẩn; kết hợp service catalog, template, self-service API, guardrail, vận hành nền tảng và đo trải nghiệm nhà phát triển. Bài này tập trung vào **cung cấp hành động quay lại phiên bản với thông tin rủi ro và giới hạn**, để việc phục hồi production có thể kiểm soát và giải thích được.

Các resource <code>idp.example/v1</code>, endpoint, policy và dữ liệu ví dụ dưới đây là mô hình kiến trúc minh họa, không phải API chính thức của GitOps controller, CI/CD engine, Kubernetes hay cloud provider cụ thể.

> **Nguyên tắc:** Một rollback chỉ được đề xuất khi biết **đang quay về artifact/config/data state nào**, kiểm tra tương thích với trạng thái hiện tại và có quyền phù hợp. Khi không thể chứng minh an toàn, hệ thống phải nói rõ giới hạn và đưa ra hướng forward-fix/restore có trách nhiệm thay vì tạo một nút “undo” giả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt rollback, roll forward, revert source change, restore backup và redeploy artifact.
2. Xác định đơn vị rollback là **deployment revision** gồm artifact, config, target và các phụ thuộc liên quan.
3. Chọn known-good revision dựa trên digest, configuration revision, policy, approval và health evidence.
4. Đánh giá khả năng tương thích của ứng dụng cũ với database schema, dữ liệu, event/message contract, secrets và infrastructure hiện tại.
5. Phân loại thay đổi reversible, conditionally reversible và irreversible.
6. Thiết kế risk/compatibility gates trước khi thực hiện rollback.
7. Cung cấp rollback qua GitOps hoặc Deployment API mà vẫn giữ một nguồn desired state có thẩm quyền.
8. Thiết kế API, state machine, authorization, approval, audit và idempotency cho rollback operation.
9. Thực hiện rollback có kiểm soát theo canary, traffic shifting và multi-region.
10. Xác minh kết quả sau rollback bằng observed digest/config, health, SLO và data integrity.
11. Biết khi nào nên rollback, roll forward, pause, disable feature hoặc restore dữ liệu.
12. Viết runbook, contract tests và metrics để cải thiện recovery time mà không tạo rủi ro mới.

## 2. Tình huống xuyên suốt: booking-api gặp lỗi sau phát hành

<code>booking-api</code> thuộc <code>team-rentals</code>. Phiên bản trước chạy artifact D1 với configuration P18. Một release mới đưa D2 và P19 vào production. Sau canary, error rate tăng và database connection failures xuất hiện.

| Thành phần | Known-good trước release | Revision mới |
| --- | --- | --- |
| Application artifact | Digest D1 | Digest D2 |
| Source/build | Commit C1 / Build B1 | Commit C2 / Build B2 |
| Runtime config | P18 | P19 |
| Database schema | S7 | Migration M8 đã chạy |
| Secret binding | Secret version V4 | Secret version V5 |
| Feature flags | F10 | F11 |
| Release policy | Policy v4 | Policy v5 |
| Runtime observation | O41, healthy | O42, degraded |
| Traffic | 100% D1 | Canary 10% D2, 90% D1 |

Giả sử rollback D2→D1 có thể khôi phục code, nhưng migration M8 đã thêm trường bắt buộc mà D1 không biết. Nếu D1 truy vấn schema theo giả định cũ, rollback có thể gây lỗi khác hoặc mất khả năng ghi. Nếu P19 chứa cấu hình connection pool sai, quay image về D1 nhưng giữ P19 cũng không khắc phục.

### 2.1. Những câu hỏi trước khi bấm Rollback

- D1 có phải artifact digest đã chạy tốt và còn trong registry không?
- P18 có tương thích với database schema S8 hiện tại không?
- Migration M8 có backward-compatible hay có destructive step?
- V5 có còn hợp lệ và D1 có được phép dùng secret đó không?
- Feature flag F11 có thể tắt độc lập không?
- Message/event nào đã được phát ra từ D2?
- Canary có thể dừng mở rộng trước khi thay đổi lan rộng không?
- Có cần approval của incident commander/service owner không?
- Rollback có thể thực hiện từng region/canary trước không?
- Sau thao tác, runtime và business SLO sẽ được xác minh thế nào?

### 2.2. Không phải mọi sự cố đều cần rollback

Nếu lỗi do P19 nhưng D2 tốt, có thể revert config về P18 sau khi kiểm tra compatibility. Nếu lỗi nằm ở feature mới có thể tắt bằng feature flag, có thể giảm impact mà không đổi image. Nếu schema đã thay đổi không tương thích, roll forward có thể an toàn hơn. Nếu dữ liệu bị hỏng, restore/repair dữ liệu là quy trình riêng.

## 3. Phân biệt rollback với các hành động phục hồi khác

| Hành động | Mục tiêu | Thay đổi chính | Rủi ro cần xem xét |
| --- | --- | --- | --- |
| **Rollback deployment** | Chạy lại revision trước | Artifact/config/rollout target | Compatibility với data/runtime hiện tại |
| **Roll forward** | Phát hành bản sửa mới | Artifact mới và/hoặc config mới | Có thể cần build/test/release gates |
| **Revert source change** | Tạo commit đảo thay đổi code | Source repository | Không tự đổi runtime nếu chưa build/deploy |
| **Restore backup** | Phục hồi dữ liệu/trạng thái lưu trữ | Database/object/storage | Data loss, RPO/RTO, consistency |
| **Disable feature** | Giảm impact của một capability | Feature flag/config/routing | Flag có thể không tắt side effects đã xảy ra |
| **Traffic shift** | Chuyển traffic về revision khác | Routing/weights | Revision đích phải còn khỏe và tương thích |
| **Redeploy same artifact** | Khôi phục runtime từ cùng digest | Deployment operation | Config/infra có thể vẫn sai |
| **Recreate infrastructure** | Khôi phục resource/platform | IaC/runtime resources | Stateful data và identity dependencies |

### 3.1. Rollback không nhất thiết revert Git

Nếu GitOps desired state đang ở G2 với D2/P19, rollback có thể tạo commit G3 tham chiếu D1/P18. Không sửa lịch sử G2 hoặc reset branch để giả như release chưa từng xảy ra.

### 3.2. Revert source chưa phải rollback runtime

Tạo commit revert C3 chỉ thay source. CI vẫn cần build artifact D3, verify và release. Trong incident cần phục hồi nhanh, nếu D1 còn an toàn thì redeploy digest D1 có thể nhanh hơn chờ build; nhưng chỉ khi policy và compatibility cho phép.

### 3.3. Restore dữ liệu là một quyết định khác

Khôi phục database backup có thể loại bỏ các giao dịch hợp lệ phát sinh sau thời điểm backup. Nó cần quyết định business/data owner, xác định RPO và cách reconcile side effects. Không gắn nút “Rollback app” với thao tác restore dữ liệu tự động.

## 4. Đơn vị rollback: một deployment revision có đầy đủ ngữ cảnh

Một phiên bản triển khai không chỉ là version string. Có thể mô hình:

~~~yaml
apiVersion: idp.example/v1
kind: DeploymentRevision
metadata:
  id: booking-production-revision-41
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  artifact:
    artifactRef: artifact:org-rental/booking-api-build-381
    digest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    sourceCommit: "1a2b3c4d5e6f7081928374655647382910abcdef"
  configuration:
    revisionRef: config-revision:org-rental/booking-production-18
    gitRevision: "a7b53f0ad492c4e687fb4ec0eb8b66f2ce5324b6"
  dependencies:
    databaseSchemaRef: schema:org-rental/booking-s7
    featureFlagRevisionRef: feature-flags:org-rental/booking-prod-10
    secretBindingRevisionRef: secret-binding:org-rental/booking-prod-v4
  release:
    releaseRef: release:org-rental/booking-prod-41
    policyRevisionRef: policy:org-rental/release-prod-v4
status:
  observed:
    runtimeRevisionRef: runtime:org-rental/booking-prod-observation-41
    health: Healthy
    observedAt: "2026-11-30T17:00:00Z"
~~~

Đây là dữ liệu minh họa. Không phải mọi hệ thống có thể snapshot đầy đủ secret/runtime dependency. Khi không quan sát được một thành phần, phải ghi rõ Unknown/NotCaptured thay vì giả định.

### 4.1. Known-good phải là bằng chứng có thời điểm

Một revision có thể từng healthy tuần trước nhưng hiện không còn an toàn do vulnerability mới, secret revoke hoặc database schema đã tiến lên. Known-good có nghĩa **đã được quan sát tốt trong một bối cảnh cụ thể**, không phải bảo đảm luôn có thể chạy lại.

### 4.2. Lưu lịch sử bất biến

Mỗi deployment revision, release decision và rollback operation cần ID riêng. Không overwrite record cũ để thay D2 thành D1; tạo revision mới và giữ liên kết <code>rollbackOf</code>/<code>supersedes</code>.

### 4.3. Artifact identity là digest

Không chọn target rollback bằng tag <code>previous</code>, <code>stable</code> hoặc <code>production</code> nếu tag có thể thay. Dùng immutable digest, xác minh registry object và signature/provenance hiện còn phù hợp.

## 5. Những thành phần cần quay lại — và những thành phần không nên tự động quay lại

Một deployment có thể gồm nhiều revision độc lập:

| Thành phần | Có thể rollback? | Điều kiện/giới hạn |
| --- | --- | --- |
| Application image | Thường có | Digest tồn tại, policy cho phép, data compatibility |
| Runtime config | Thường có | Revision còn hợp lệ, secrets/dependencies tương thích |
| Feature flag | Thường có | Không đảo side effects đã phát sinh |
| Traffic routing | Có thể | Revision đích healthy/capacity đủ |
| IAM policy | Có thể nhưng nhạy cảm | Không phục hồi quyền đã bị thu hồi vì compromise |
| Secret version | Có điều kiện | Credential còn hợp lệ/chưa revoke; security policy cho phép |
| Database schema | Tùy migration | Có thể không reversible hoặc cần forward migration |
| Database data | Không phải lúc nào | Restore/repair có RPO, consistency và data loss risk |
| Queue/event messages | Thường không thể xóa tác động đã phát | Có thể replay/compensate theo semantics |
| External payment/action | Thường không thể đảo trực tiếp | Cần compensation/refund/reconciliation |
| Infrastructure resource | Tùy resource | Stateful storage, network/IP, identity và quota |
| Policy revision | Có thể nhưng governance riêng | Không hạ guardrail để chạy bản cũ |
| Runtime secret mounts | Phụ thuộc cơ chế reload | Cần quan sát version đã thực sự được nạp |

### 5.1. Rollback phải chỉ rõ phạm vi

Một hành động có thể là:
- **Artifact-only rollback:** giữ config hiện tại, đổi digest.
- **Config-only rollback:** giữ digest hiện tại, đổi config revision.
- **Combined rollback:** đổi cả digest và config về known-good pair.
- **Traffic rollback:** giảm traffic/cutover về revision cũ mà không đổi desired artifacts ngay.
- **Data restore/repair:** quy trình riêng, approval và RPO/RTO riêng.

IDP cần hiển thị phạm vi trước khi thực hiện để developer không hiểu nhầm.

## 6. Phân loại thay đổi theo khả năng đảo ngược

| Class | Đặc điểm | Ví dụ | Hành động phù hợp |
| --- | --- | --- | --- |
| **Reversible** | Có thể khôi phục bằng revision trước mà không mất dữ liệu/contract | Image thay đổi, config timeout an toàn | Rollback có kiểm tra |
| **Conditionally reversible** | Chỉ đảo được nếu các điều kiện vẫn còn | DB expand migration, IAM binding, secret rotation | Compatibility checks/approval |
| **Compensatable** | Side effect đã xảy ra nhưng có hành động bù | Payment/refund, email/event đã gửi | Compensation workflow |
| **Irreversible** | Không thể đảo ngược thực tế | External action đã được thực hiện, data đã bị xóa không backup | Forward-fix/restore/recovery plan |
| **Unknown** | Không đủ evidence để phân loại | Migration script không có metadata | Block automated rollback, require review |

### 6.1. Reversible không có nghĩa không có rủi ro

Đổi image về digest cũ có thể đảo ngược về mặt deployment, nhưng bản cũ có thể chứa vulnerability đã bị revoke hoặc không còn tương thích với data. Cần đánh giá trạng thái hiện tại, không chỉ loại thao tác.

### 6.2. Không suy luận từ tên migration

Tên migration <code>add-column</code> có thể an toàn; tên <code>cleanup</code> có thể xóa dữ liệu. Phải đọc contract/migration metadata và kiểm tra thực tế. Với migration không có metadata, không tự động kết luận reversible.

### 6.3. Reversibility phải được thiết kế trước release

Mỗi change nên khai báo:
- Những thành phần bị thay đổi.
- Backward/forward compatibility.
- Migration/side-effect class.
- Rollback target hoặc forward-fix strategy.
- Data backup/restore requirement.
- Owner và approval.
- Thời gian rollback support window.

Không thể bổ sung khả năng rollback đầy đủ sau khi đã xóa dữ liệu hoặc phát message không idempotent.

## 7. Risk assessment: thông tin rủi ro trước khi cho phép rollback

IDP nên đưa ra **risk summary** có căn cứ, không chỉ một điểm số.

### 7.1. Các chiều rủi ro

1. **Artifact risk:** D1 có vulnerability mới, signature revoked, unsupported architecture hoặc registry unavailable?
2. **Config risk:** P18 có phù hợp với policy, secret refs và runtime dependencies hiện tại?
3. **Data risk:** schema hiện tại có tương thích với code cũ? Có data loss hoặc migration rollback?
4. **Side-effect risk:** message/payment/email/external action nào đã xảy ra?
5. **Security risk:** bản cũ có lỗ hổng đã biết hoặc quyền cũ đã bị thu hồi?
6. **Operational risk:** target capacity, registry mirror, CD controller và rollback path có sẵn?
7. **Blast radius:** một pod, một region, một tenant hay toàn production?
8. **Recovery risk:** rollback có thể làm lỗi kéo dài hoặc tăng thời gian phục hồi?
9. **Evidence confidence:** dữ liệu known-good có đầy đủ và đủ mới?
10. **Business risk:** giao dịch đang xử lý, consistency và impact tới khách hàng?

### 7.2. Risk matrix minh họa

| Risk | Thấp | Trung bình | Cao |
| --- | --- | --- | --- |
| Artifact | Digest còn, verified, không có finding mới | Evidence cần cập nhật | Digest không xác minh hoặc signer compromised |
| Config | Revision tương thích | Một số bindings cần review | Secret/IAM/network không còn hợp lệ |
| Data | Expand-only, backward-compatible | Migration đã chạy, cần kiểm tra | Destructive migration/data corruption |
| Side effects | Không có external writes | Có events cần reconcile | Payment/external actions không thể đảo |
| Runtime | Known-good còn capacity | Target thay đổi | Không còn target/revision phục hồi |
| Security | Policy hiện tại chấp nhận | Bản cũ có finding cần waiver | Hard-deny/compromised artifact |
| Observability | Health/data đầy đủ | Một nguồn stale | Không thể xác nhận outcome |

### 7.3. Risk score chỉ hỗ trợ, không thay hard gates

Có thể dùng score để yêu cầu thêm approval hoặc canary. Nhưng hard-deny như digest mismatch, signer compromised, thiếu authorization hoặc data-loss risk không thể bị che bởi điểm trung bình thấp.

### 7.4. Risk summary cần nêu confidence

Ví dụ:

~~~text
Target rollback: D1 + P18 → production
Artifact: verified, registry object present
Config: revision exists; secret binding V4 not currently validated
Database: schema S8; D1 compatibility UNKNOWN
External effects: 12 booking events published since D2 rollout
Security: D1 has no current critical finding; scan refreshed 10 minutes ago
Runtime capacity: old revision can be restored in one region
Decision: NEEDS_REVIEW
Primary risk: D1 may not be compatible with schema S8
~~~

Đây là dữ liệu minh họa. Nó hữu ích hơn một nhãn “risk medium” vì nói rõ điều gì đã biết, điều gì chưa biết và bước tiếp theo.

## 8. Known-good revision: chọn đúng target phục hồi

Một portal có thể liệt kê deployment revisions trước đó:

| Revision | Artifact | Config | Observed result | Current eligibility |
| --- | --- | --- | --- | --- |
| R41 | D1 | P18 | Healthy, 3/3 replicas | Needs compatibility recheck |
| R42 | D2 | P19 | Degraded, canary 10% | Current |
| R40 | D0 | P17 | Healthy at prior time | Artifact scan stale |
| R39 | D-1 | P16 | Failed rollout | Not recommended |

### 8.1. Không chọn “phiên bản gần nhất” một cách mù quáng

Bản ngay trước có thể đã lỗi, hoặc bản cũ có vulnerability nghiêm trọng. Hệ thống nên gợi ý revision **được quan sát tốt và hiện còn đủ điều kiện**, không chỉ theo thứ tự thời gian.

### 8.2. Known-good record cần những gì?

- Component và environment.
- Artifact digest và registry location.
- Configuration revision và resolved refs.
- Database/schema/migration level đã biết.
- Feature flag/secret binding metadata trong phạm vi được phép.
- Release policy/approval.
- Runtime revision, traffic scope, health evidence và thời điểm.
- Những giới hạn đã biết (unsupported region, architecture, dependency).
- Artifact retention/availability.

### 8.3. Historical success không phải eligibility hiện tại

Một digest D1 có thể từng Ready nhưng bị quarantine sau phát hiện CVE. Một secret V4 có thể bị revoke. Một config P18 có thể tham chiếu endpoint đã xóa. Rollback service phải **re-evaluate** theo policy hiện hành và trạng thái hiện tại.

### 8.4. Nếu không có known-good

Không tạo target từ tag đoán mò hoặc image đang cache trên node. Chọn hành động khác: pause rollout, disable feature, forward-fix, restore từ backup hoặc escalation. Portal cần nói rõ **không có revision đủ evidence để rollback tự động**.

## 9. Compatibility gate trước rollback

Một compatibility check có thể đánh giá các cặp:

| Cặp | Câu hỏi |
| --- | --- |
| Artifact ↔ Database schema | Code cũ có đọc/ghi schema hiện tại được không? |
| Artifact ↔ Event contract | Consumer/producer có hiểu event version hiện tại không? |
| Artifact ↔ Config | Env vars, feature flags và config keys còn tương thích? |
| Artifact ↔ Secrets | Credential/secret version còn hợp lệ, có quyền phù hợp? |
| Artifact ↔ Runtime | Base runtime, CPU architecture, OS/library và admission policy có hỗ trợ? |
| Artifact ↔ Dependencies | API/queue/database versions hiện tại có tương thích? |
| Config ↔ Environment | Network, IAM, quota, endpoints và region còn tồn tại? |
| Data ↔ Application behavior | Dữ liệu đã được chuyển đổi có thể được code cũ đọc an toàn? |
| Rollout ↔ Traffic | Revision cũ còn capacity và route/ingress hợp lệ? |
| Security ↔ Current policy | Artifact/config cũ còn được phép chạy? |

### 9.1. Compatibility matrix nên được chuẩn bị trước

Ví dụ:

~~~text
Application D1 supports:
  database schema S7, S8
  event contract v2, v3
  secret binding contract v4, v5
  runtime profile linux/amd64
  config schema P17-P19

Application D2 supports:
  database schema S8
  event contract v3
  secret binding contract v5
  runtime profile linux/amd64, linux/arm64
  config schema P19-P20
~~~

Đây là ví dụ contract. Nếu rollback D1 sau migration S8, matrix cho biết compatibility có thể tồn tại, nhưng vẫn cần xác minh migration/data semantics.

### 9.2. Compatibility evidence

Có thể dùng:
- Automated schema compatibility checks.
- Contract tests giữa producer/consumer.
- Migration metadata và pre/post checks.
- Artifact metadata ghi supported config/API versions.
- Staging rollback rehearsal.
- Runtime capability discovery.
- Data validation/checksum/consistency checks.

Không dùng một field <code>rollbackSupported=true</code> do developer tự khai làm bằng chứng đầy đủ.

### 9.3. Unknown phải dẫn tới review

Nếu không biết D1 có đọc được S8 hay không, hệ thống không nên auto rollback chỉ vì D1 từng Ready. Đưa ra <code>CompatibilityUnknown</code>, yêu cầu data/service owner đánh giá hoặc chọn forward-fix.

## 10. Database migration: giới hạn quan trọng nhất của rollback

Database schema/data thường có lifecycle độc lập với application artifact. Việc quay image về code cũ không tự đưa database về schema cũ.

### 10.1. Expand → migrate → contract

Một chiến lược thường dùng để giữ backward compatibility:

1. **Expand:** thêm cột/bảng/index mới mà code cũ vẫn chạy được.
2. **Deploy compatible application:** bản mới có thể đọc/ghi theo cách tương thích.
3. **Migrate data:** backfill/dual-write/validate theo kế hoạch.
4. **Switch behavior:** chuyển traffic/feature tới cách dùng mới.
5. **Contract:** xóa field/structure cũ sau khi không còn consumer phụ thuộc.

Rollback application trong giai đoạn expand có thể khả thi; sau contract/destructive cleanup, bản cũ có thể không còn chạy được.

### 10.2. Migration classes

| Class | Ví dụ | Khả năng rollback |
| --- | --- | --- |
| Additive | Add nullable column/table | Thường tương thích nếu code cũ bỏ qua |
| Backfill | Copy/transform dữ liệu | Có thể cần idempotency và validation |
| Dual-write | Ghi cả schema cũ/mới | Cần xác định source of truth và consistency |
| Rename with compatibility layer | Add new name, dual-read, sau đó retire old | Có thể theo từng giai đoạn |
| Destructive drop | Drop column/table | Thường không thể rollback app an toàn nếu không restore/recreate |
| Data rewrite | Transform values in-place | Có thể mất thông tin cũ |
| Index/constraint change | Add/drop index/constraint | Tùy lock, availability và data correctness |

### 10.3. Migration script có thể không reversible

Một script rollback <code>DROP COLUMN</code> không khôi phục dữ liệu đã mất. Một migration up có thể idempotent nhưng migration down không thể phục hồi các giá trị cũ. Tài liệu migration phải nêu rõ điều này.

### 10.4. Restore backup có RPO/RTO

- **RPO:** lượng dữ liệu tối đa có thể mất theo mục tiêu phục hồi.
- **RTO:** thời gian mục tiêu để phục hồi dịch vụ.
- Backup point và consistency.
- Transaction log/point-in-time recovery nếu có.
- Data written sau backup và cách reconcile.
- Owner phê duyệt mất dữ liệu/duplicate records.
- Validation trước khi mở traffic lại.

Không tự động restore production database chỉ vì application rollback không tương thích.

## 11. Events, queues và side effects bên ngoài

Một application có thể đã phát event, gửi email, tạo payment hoặc gọi external API trước khi phát hiện lỗi.

### 11.1. Những thứ không thể “un-send”

- Email/SMS đã gửi.
- Payment đã capture.
- Webhook đã gửi tới partner.
- Event đã được consumer xử lý.
- Booking/record đã được downstream ghi nhận.
- File đã được tải xuống/đồng bộ.
- Notification đã hiển thị cho người dùng.

Rollback code không đảo ngược những hành động này.

### 11.2. Compensation workflow

Với side effect có thể bù, cần nghiệp vụ riêng:
- Refund payment.
- Cancel booking theo business rules.
- Gửi correction event.
- Reconcile duplicate processing.
- Đánh dấu trạng thái cần xử lý thủ công.
- Phối hợp với downstream owner.

Đây là **compensation**, không phải rollback kỹ thuật đơn giản.

### 11.3. Queue consumer và replay

Quay consumer image về D1 không làm message đã xử lý biến mất. Replay có thể tạo duplicate side effects nếu consumer không idempotent. Trước replay:
- Xác định offset/checkpoint.
- Kiểm tra idempotency keys.
- Chọn message range.
- Xác định poison messages.
- Bảo vệ downstream rate/capacity.
- Lưu audit và owner.

### 11.4. Event schema compatibility

Producer mới có thể đã phát event v3; consumer cũ chỉ hiểu v2. Rollback consumer mà không giữ compatibility có thể làm queue backlog hoặc mất event. Cần contract versioning và compatibility policy trước release.

## 12. Secrets, certificates và identity

Secret rotation và credential revocation có thể không đảo ngược theo mong muốn.

### 12.1. Secret đã bị revoke không thể chỉ “quay về version cũ”

Nếu V4 bị revoke do lộ credential, rollback config P18 để dùng lại V4 sẽ mở lại rủi ro. Security revocation là trạng thái có thẩm quyền; deployment rollback không được tự phục hồi credential đã thu hồi.

### 12.2. Certificate/key rotation

Một certificate cũ có thể hết hạn hoặc bị revoke. Client/server compatibility, trust bundle và rollout overlap cần được kiểm tra. Rollback binary cũ có thể không hỗ trợ certificate/key algorithm mới.

### 12.3. Identity policy

IAM permission có thể đã được thu hẹp sau release. Không khôi phục một revision cũ nếu nó đòi quyền admin đã bị thu hồi. Cần re-evaluate workload identity theo policy hiện hành.

### 12.4. Chỉ lưu metadata an toàn

Known-good record có thể giữ secret reference/version ID và thời điểm quan sát, không lưu plaintext secret. Cần biết version nào workload đã thực sự nạp nếu hệ thống hỗ trợ quan sát an toàn.

## 13. Configuration và infrastructure rollback

### 13.1. Config-only rollback

Nếu artifact D2 tốt nhưng config P19 gây lỗi, quay về P18 có thể là hành động ít rủi ro hơn. Tuy nhiên vẫn kiểm tra:
- Config schema có tương thích D2 không?
- Secret refs còn hiệu lực?
- Network/IAM policy có thay đổi độc lập không?
- Feature flags có side effects?
- Dynamic config đã propagate tới tất cả instances chưa?

### 13.2. Infrastructure as Code

Revert IaC commit không đảm bảo cloud resource trở lại nguyên trạng:
- Provider defaults/API versions có thể thay đổi.
- Resource đã bị replace hoặc xóa.
- IP/identity/certificate có thể không giữ nguyên.
- Stateful disks/volumes có data lifecycle riêng.
- External managed services có thể không hỗ trợ downgrade.

Cần plan/diff và review trước khi apply, đặc biệt với destructive operations.

### 13.3. Platform policy không nên rollback cùng ứng dụng

Nếu policy hiện tại đã cấm privileged container, quay về app image cũ không được hạ security policy để nó chạy. Cần sửa app/config hoặc forward-fix để tuân thủ policy hiện hành.

### 13.4. Resource ownership

Một resource có thể do Terraform, GitOps, operator hoặc cloud control plane sở hữu. Rollback phải đi qua writer có thẩm quyền, không patch trực tiếp rồi tạo drift.

## 14. Khi nào rollback, khi nào roll forward?

| Điều kiện | Hướng thường cân nhắc | Lý do |
| --- | --- | --- |
| Code regression, known-good tương thích data/config | Rollback artifact | Khôi phục hành vi đã biết |
| Config sai, artifact tốt | Rollback config | Tránh đổi code không cần thiết |
| Feature flag gây lỗi, có thể tắt an toàn | Disable feature | Giảm impact nhanh |
| DB schema destructive, app cũ không tương thích | Roll forward/compatibility fix | Rollback có thể làm lỗi nặng hơn |
| Artifact cũ có CVE/compromised signer | Không rollback artifact cũ | Security policy hiện tại chặn |
| Data corruption đã xảy ra | Data repair/restore + app remediation | Rollback code không sửa dữ liệu |
| External payment/email đã phát | Compensation/reconciliation | Không thể thu hồi side effect |
| Hạ tầng đích đang lỗi | Mitigate infrastructure/traffic | App revision có thể không phải nguyên nhân |
| Evidence không đủ | Pause/incident review | Không có cơ sở cho automated rollback |
| Canary lỗi trước khi mở rộng | Stop/abort canary; giữ traffic bản cũ | Hạn chế blast radius |

### 14.1. Rollback là một lựa chọn trong incident response

Quyết định nên dựa trên:
- Impact tới người dùng.
- Causality confidence.
- Known-good availability.
- Compatibility/data safety.
- Security policy.
- Thời gian phục hồi.
- Blast radius và khả năng dừng rollout.
- Người có thẩm quyền.

### 14.2. Roll forward có thể an toàn hơn

Nếu D1 không đọc được schema S8 nhưng D2 có bug logic, một hotfix D3 tương thích S8 có thể tốt hơn. IDP nên cho thấy lựa chọn và trade-off, không mặc định nút Rollback luôn là đường an toàn nhất.

### 14.3. Pause trước khi quyết định

Khi đang canary, có thể pause traffic expansion hoặc dừng rollout trước. Pause giúp giữ trạng thái hiện tại để điều tra, nhưng không chữa lỗi đang ảnh hưởng canary. Phải hiển thị traffic scope và action cần thiết.

## 15. Quy trình rollback có kiểm soát

~~~mermaid
flowchart TD
    INCIDENT["Incident / rollback request"] --> IMPACT["Assess impact and current revision"]
    IMPACT --> TARGET["Select known-good digest + config"]
    TARGET --> COMPAT["Check data, secrets, dependencies, policy"]
    COMPAT --> SAFE{"Rollback safe and authorized?"}
    SAFE -->|"No / Unknown"| ALT["Pause / forward-fix / restore / expert review"]
    SAFE -->|"Yes"| PLAN["Create rollback plan and decision"]
    PLAN --> APPROVE["Approval / break-glass if required"]
    APPROVE --> DISPATCH["Create new deployment operation"]
    DISPATCH --> TRAFFIC["Canary / traffic shift / progressive rollback"]
    TRAFFIC --> VERIFY["Verify observed revision and SLO"]
    VERIFY --> GOOD{"Recovery criteria met?"}
    GOOD -->|"Yes"| CLOSE["Record outcome and close"]
    GOOD -->|"No"| ESC["Stop, escalate, forward-fix or alternate recovery"]
~~~

### 15.1. Bước 1 — Xác định hiện trạng

Lấy desired/effective/observed artifact, config, runtime revision, rollout state và traffic distribution. Không dựa chỉ vào bản deploy request gần nhất.

### 15.2. Bước 2 — Chọn target known-good

Chọn revision có digest/config/data context được quan sát tốt. Xác minh artifact tồn tại, mirror/pull permissions, signature/provenance và current eligibility.

### 15.3. Bước 3 — Đánh giá rủi ro/tương thích

Kiểm tra database schema, data migration, event contracts, secret versions, IAM, network, runtime architecture, dependencies và security policy. Unknown phải hiển thị.

### 15.4. Bước 4 — Chọn phạm vi và approval

Quyết định rollback artifact-only, config-only, combined, traffic-only hoặc compensation/restore. Xác định target regions/tenants, approver, incident reference và change window.

### 15.5. Bước 5 — Thực thi qua authority hiện có

GitOps: tạo desired change mới/revert commit qua repository có thẩm quyền. Deployment API: gửi typed rollback intent tới backend. Không patch runtime ngoài writer đã chọn.

### 15.6. Bước 6 — Quan sát và xác minh

Kiểm tra digest/config thực tế, rollout completion, traffic, application SLI/SLO, data integrity và downstream. Không coi HTTP 202, Git merge hoặc controller sync là phục hồi hoàn tất.

### 15.7. Bước 7 — Ghi nhận và học hỏi

Lưu reason, risk assessment, approvals, target, operation, observed outcome, side effects và follow-up actions. Cập nhật runbook/compatibility metadata nếu phát hiện giới hạn mới.

## 16. Rollback plan và preflight checks

Một rollback plan nên được tạo trước dispatch:

~~~yaml
apiVersion: idp.example/v1
kind: RollbackPlan
metadata:
  id: booking-prod-rollback-plan-42
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  currentRevisionRef: deployment-revision:org-rental/booking-prod-42
  targetRevisionRef: deployment-revision:org-rental/booking-prod-41
  scope:
    artifact: true
    configuration: true
    traffic: true
    databaseRestore: false
  compatibility:
    databaseSchemaCheck: Passed
    eventContractCheck: Passed
    secretBindingCheck: NeedsReview
    currentSecurityPolicy: Passed
  risks:
    - code: SECRET_VERSION_REVOKED
      severity: High
      status: Open
      message: "Known-good revision references a credential version that is no longer active."
  decision:
    phase: NeedsReview
  rollbackStrategy:
    rolloutProfileRef: rollout-profile:org-rental/production-progressive
status:
  phase: Draft
~~~

Dữ liệu minh họa. Vì secret binding còn NeedsReview và finding High, plan chưa đủ điều kiện dispatch tự động.

### 16.1. Preflight checklist

- Current observed revision đúng target đang gặp sự cố.
- Target digest có trong registry/mirror và được verify.
- Target config revision còn tồn tại.
- Current database schema tương thích.
- Migration/data side effects được đánh giá.
- Secret/certificate/IAM target còn hợp lệ.
- Event/queue/payment compensation có kế hoạch.
- Capacity/traffic routing có thể phục hồi.
- Security policy hiện hành chấp nhận target.
- Approval/incident authorization hợp lệ.
- Rollback operation idempotent và có correlation.
- Monitoring/verification criteria đã sẵn sàng.

### 16.2. Preflight không thể biết hết tương lai

Một check pass không bảo đảm mọi hành vi sẽ tốt; nó giảm các rủi ro có thể kiểm chứng. Rollback vẫn cần quan sát trong quá trình rollout và có stop condition.

## 17. Risk summary hiển thị cho developer và approver

Không nên hiển thị duy nhất <code>Rollback available</code>. Một màn hình hữu ích có thể:

~~~text
Rollback target: booking-api / production
Current: D2 + P19 / revision R42 / degraded
Target:  D1 + P18 / revision R41 / historically healthy

Artifact D1:
  Registry object: present
  Digest/provenance: verified
  Current security policy: eligible

Configuration P18:
  Revision: available
  Secret binding: V4 revoked
  Database compatibility: verified for schema S8

Data / side effects:
  Migration M8: additive
  Published events: 12, replay/compensation not required
  Payment side effects: none observed

Operational:
  Target capacity: available in region A
  Region B: registry mirror pending
  Rollout strategy: canary then progressive
  Expected limitation: region B rollback waits for mirror verification

Decision: BLOCKED until secret binding is replaced
Next action: create compatible config revision P18a
Owner: team-rentals + secret platform
~~~

Đây là ví dụ giả định. Câu trả lời cụ thể giúp người dùng hiểu tại sao một bản từng healthy không thể được khôi phục nguyên trạng.

### 17.1. Rủi ro và giới hạn phải là dữ liệu có cấu trúc

Mỗi finding nên có:
- Stable reason code.
- Severity/impact.
- Evidence/source.
- Confidence: Confirmed, Suspected, Unknown.
- Scope (artifact/config/region/data).
- Owner.
- Remediation/next action.
- Waiver/approval requirement nếu được phép.

### 17.2. Không dùng risk score để che block

Nếu một credential đã bị revoke, summary phải nói rõ. Điểm trung bình “low risk” không được làm người dùng bỏ qua một hard blocker.

## 18. API self-service cho rollback

Một bộ endpoint minh họa:

~~~http
GET  /api/v1/deployments/{deploymentId}/revisions
POST /api/v1/rollback-plans
GET  /api/v1/rollback-plans/{planId}
POST /api/v1/rollback-plans/{planId}:evaluate
POST /api/v1/rollback-operations
GET  /api/v1/rollback-operations/{operationId}
POST /api/v1/rollback-operations/{operationId}:cancel
~~~

### 18.1. Tạo rollback plan

~~~http
POST /api/v1/rollback-plans HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: booking-prod-rollback-r42-to-r41

{
  "componentRef": "component:org-rental/booking-api",
  "environmentRef": "environment:org-rental/production",
  "currentRevisionRef": "deployment-revision:org-rental/booking-prod-42",
  "targetRevisionRef": "deployment-revision:org-rental/booking-prod-41",
  "scope": {
    "artifact": true,
    "configuration": true,
    "traffic": true,
    "databaseRestore": false
  },
  "incidentRef": "incident:org-rental/inc-2026-042"
}
~~~

### 18.2. Evaluate trước dispatch

~~~http
POST /api/v1/rollback-plans/booking-prod-rollback-plan-42:evaluate HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~json
{
  "planRef": "rollback-plan:org-rental/booking-prod-rollback-plan-42",
  "decision": "NeedsReview",
  "checks": [
    {"name": "artifact-availability", "status": "Passed"},
    {"name": "database-compatibility", "status": "Passed"},
    {"name": "secret-binding", "status": "Failed", "reason": "SECRET_VERSION_REVOKED"},
    {"name": "current-security-policy", "status": "Passed"}
  ],
  "nextActions": [
    {
      "action": "CREATE_COMPATIBLE_CONFIG",
      "label": "Tạo configuration revision dùng secret version hợp lệ"
    }
  ]
}
~~~

### 18.3. Dispatch rollback

Chỉ sau khi plan đạt điều kiện và approval cần thiết:

~~~http
POST /api/v1/rollback-operations HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: booking-prod-rollback-r42-to-r41-final

{
  "rollbackPlanRef": "rollback-plan:org-rental/booking-prod-rollback-plan-42",
  "expectedCurrentRevision": "deployment-revision:org-rental/booking-prod-42",
  "approvalRef": "approval:org-rental/incident-rollback-42"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/rollback-operations/rollback-op-42

{
  "operationId": "rollback-op-42",
  "phase": "Dispatching",
  "targetRevisionRef": "deployment-revision:org-rental/booking-prod-41"
}
~~~

HTTP 202 chỉ có nghĩa request được nhận. Cần theo dõi dispatch, rollout và runtime verification.

### 18.4. Không cho client tự gửi kết quả

Các field như <code>compatibilityPassed</code>, <code>riskAccepted</code>, <code>databaseSafe</code>, <code>rollbackSucceeded</code> phải do authority tương ứng đánh giá. Client gửi intent và references; backend resolve và ghi decision.

## 19. State machine của rollback operation

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Assessing
    Assessing --> NeedsReview: Risk or compatibility unknown
    Assessing --> Blocked: Hard incompatibility
    Assessing --> AwaitingApproval: Approval required
    Assessing --> ReadyToDispatch: Checks passed
    NeedsReview --> Assessing: Evidence or config updated
    AwaitingApproval --> Assessing: Approval recorded and revalidated
    AwaitingApproval --> Rejected: Approval denied
    ReadyToDispatch --> Dispatching
    Dispatching --> Progressing: Backend acknowledged
    Dispatching --> Unknown: Dispatch result uncertain
    Progressing --> Verifying: Target revision observed
    Verifying --> Succeeded: Recovery criteria met
    Verifying --> Degraded: Partial recovery
    Progressing --> Failed: Execution failed
    Unknown --> Progressing: Reconciled
    Degraded --> Assessing: New recovery action
    Blocked --> [*]
    Rejected --> [*]
    Succeeded --> [*]
    Failed --> [*]
~~~

### 19.1. Các trạng thái quan trọng

- **Requested:** caller yêu cầu rollback.
- **Assessing:** resolve target, compatibility, risk và current policy.
- **NeedsReview:** có điều kiện Unknown/High risk cần người đánh giá.
- **Blocked:** hard constraint không cho phép.
- **AwaitingApproval:** cần authorized approval.
- **ReadyToDispatch:** preflight đã đạt trong scope.
- **Dispatching/Progressing:** backend thực thi.
- **Verifying:** runtime đã chuyển revision nhưng cần kiểm tra health/data.
- **Succeeded:** recovery criteria đạt.
- **Degraded:** một phần phục hồi, còn issue.
- **Unknown:** chưa xác minh được kết quả backend/runtime.
- **Failed:** operation thất bại theo contract.

### 19.2. Không đồng nhất Failed với Blocked

Blocked là policy/compatibility không cho bắt đầu; Failed là operation đã chạy nhưng không đạt. Phân biệt giúp chọn owner và next action.

### 19.3. Cancel không tự đảo trạng thái

Hủy một rollback đang tiến hành có thể để lại rollout một phần. Cần backend capability, state hiện tại và action tiếp theo; nếu không hỗ trợ cancel, trả lỗi capability rõ ràng.

## 20. GitOps rollback: tạo desired revision mới

Nếu GitOps quản lý production, rollback thường là **một commit mới** đưa desired manifest về artifact/config target.

~~~mermaid
sequenceDiagram
    actor Owner as Service Owner
    participant IDP as IDP
    participant POL as Rollback Policy
    participant GIT as GitOps Repository
    participant CD as Reconciler
    participant RUN as Runtime
    Owner->>IDP: Request rollback R42 → R41
    IDP->>POL: Verify target and compatibility
    POL-->>IDP: Allowed + approvalRef
    IDP->>GIT: Create rollback PR/commit for D1 + P18a
    GIT->>GIT: Review/merge under emergency policy
    GIT-->>CD: New desired revision G43
    CD->>RUN: Reconcile D1 + P18a
    RUN-->>CD: Observed digest/config/health
    CD-->>IDP: Sync, rollout and health status
    IDP-->>Owner: Rollback outcome + audit
~~~

### 20.1. Không reset/rewrite Git history

Revert commit hoặc tạo commit mới giữ lại lịch sử release gây lỗi, quyết định rollback và revision phục hồi. Không force-push để xóa evidence của change đã xảy ra.

### 20.2. Kiểm tra diff cuối

PR rollback cần pin digest D1 và config P18a/P18 đã được xác minh. Nếu PR bị sửa sau policy evaluation, phải revalidate trước merge/dispatch.

### 20.3. Emergency GitOps path

Một số tổ chức cho phép break-glass commit trực tiếp trong incident. Phải lưu incident ref, actor, scope, reason và post-incident review; sau đó đồng bộ desired source và ownership. Không patch cluster ngoài Git rồi để controller tự revert.

## 21. Deployment API rollback

Với backend có Deployment API, rollback có thể là:
- Gọi native rollback tới một revision ID.
- Tạo DeploymentIntent mới pin D-old + P-old.
- Gửi traffic shift về previous target.
- Tạo operation mới tham chiếu known-good revision.

### 21.1. Kiểm tra native semantics

API <code>rollback</code> có thể chỉ revert deployment spec, không revert database/config/secret. Cần đọc contract backend và lưu những thành phần mà operation thực sự thay đổi.

### 21.2. Idempotency và optimistic concurrency

Request nên có:
- <code>Idempotency-Key</code> scoped theo caller/tenant/target.
- <code>expectedCurrentRevision</code> để tránh rollback nhầm khi production vừa thay.
- <code>rollbackPlanRef</code> đã evaluate.
- <code>approvalRef</code> nếu cần.
- <code>incidentRef</code> và reason.
- Native operation correlation.

### 21.3. Timeout sau dispatch

Nếu IDP mất kết nối sau khi backend nhận rollback, không gửi request mới mù quáng. Query theo operation/correlation; ghi <code>Unknown</code> cho tới khi reconcile. Không hứa exactly-once nếu native backend không hỗ trợ.

## 22. Progressive rollback và traffic shifting

Không phải rollback nào cũng cần đổi toàn bộ traffic ngay. Có thể triển khai revision cũ ở một phần target, quan sát rồi mở rộng nếu an toàn.

### 22.1. Ví dụ chiến lược

| Chiến lược | Khi dùng | Giới hạn |
| --- | --- | --- |
| Stop rollout | Canary đang mở rộng | Không tự chữa lỗi đang ở canary |
| Traffic shift | Bản cũ vẫn tồn tại và healthy | Phải kiểm tra capacity/routing |
| Rolling rollback | Thay replicas dần | Có thể coexist code versions |
| Blue/green switchback | Môi trường có hai pools | Data/schema compatibility vẫn cần |
| Region-by-region | Nhiều vùng độc lập | Cross-region data/replication |
| Feature disable | Lỗi nằm trong feature | Side effects đã phát không biến mất |

### 22.2. Traffic shifting không đổi desired artifact

Routing có thể tạm chuyển về D1 trong khi desired deployment vẫn D2, tùy architecture. Nếu vậy portal phải phân biệt **traffic target** với **desired workload revision**, và có kế hoạch reconcile sau incident.

### 22.3. Capacity và session state

Bản cũ có thể không còn đủ capacity sau khi đã scale down. Session/cache/state format có thể không tương thích. Trước switchback, kiểm tra resource, connection pool, cache key/schema và traffic routing.

### 22.4. Canary rollback

Khi canary D2 lỗi:
1. Pause traffic expansion.
2. Giảm hoặc loại traffic khỏi D2 theo policy.
3. Xác nhận D1 healthy và capacity đủ.
4. Kiểm tra dữ liệu/events đã ghi từ D2.
5. Shift traffic và observe.
6. Sau đó mới cập nhật desired state để loại D2 khỏi target.
7. Ghi kết quả và nguyên nhân.

## 23. Multi-region và multi-tenant rollback

Một release có thể được triển khai ở nhiều region/tenant với revision và data state khác nhau.

### 23.1. Không rollback toàn bộ chỉ vì một region lỗi

Đánh giá:
- Region bị ảnh hưởng và traffic share.
- Digest/config hiện ở từng region.
- Database replication lag/consistency.
- Regional registry mirror availability.
- Regional secrets/certificates.
- Cross-region routing/failover.
- Data residency và policy.

### 23.2. Regional rollback record

Một operation nên ghi target region, current/target revision, traffic scope và observed result riêng. Không dùng một <code>RollbackSucceeded=True</code> cấp global khi region B vẫn chạy D2.

### 23.3. Tenant-specific rollout

Nếu một số tenants nhận canary, rollback cần giữ mapping tenant→revision. Traffic shift có thể ảnh hưởng tenant khác nếu routing không isolation. Cần authorization và impact summary trước khi thực hiện.

### 23.4. Dependency consistency

Rollback app ở region A nhưng database/shared queue đã tiến revision toàn cục có thể không an toàn. Cần compatibility matrix và coordinated recovery plan.

## 24. Post-rollback verification: phục hồi thật sự nghĩa là gì?

Rollback operation chỉ thành công khi **điều kiện phục hồi đã định nghĩa** được xác nhận, không chỉ khi deployment controller apply target.

### 24.1. Các kiểm tra sau rollback

- Observed artifact digest khớp target.
- Configuration revision và effective policy khớp kế hoạch.
- Replica/instance rollout đạt trạng thái yêu cầu.
- Traffic routing đã chuyển theo scope.
- Application probes/readiness đạt.
- Error rate/latency/throughput trở về mục tiêu.
- Business transactions hoạt động.
- Database integrity và migration consistency được xác nhận.
- Queue lag/retries/dead-letter ổn định.
- External dependency/partner effects được reconcile.
- Không vi phạm security policy mới.
- Observation đủ mới và đúng region/tenant.

### 24.2. Recovery criteria nên được xác định trước

Ví dụ:

~~~yaml
recoveryCriteria:
  targetArtifactObserved: true
  targetConfigObserved: true
  rolloutComplete: true
  minimumHealthyCapacity: production-standard
  applicationHealth:
    required: true
    profileRef: health-profile:org-rental/booking-prod
  dataIntegrityCheck:
    required: true
    verificationRef: data-check:org-rental/booking-42
  observationFreshness:
    maxAgeSeconds: 60
~~~

Đây là ví dụ; giá trị freshness/criteria phải phù hợp với monitoring cadence và service SLO, không dùng một ngưỡng chung cho mọi service.

### 24.3. Healthy không có nghĩa incident đã đóng

Traffic có thể phục hồi nhưng còn data repair, reconciliation hoặc security follow-up. Tách <code>RuntimeRecovered</code>, <code>BusinessRecovered</code> và <code>IncidentClosed</code>.

### 24.4. Unknown sau rollback

Nếu CD API mất kết nối nhưng runtime telemetry vẫn tốt, rollout status có thể Unknown còn application health Healthy. Không tự gộp thành RollbackSucceeded. Cần truy nguồn và cập nhật khi có bằng chứng.

## 25. Error taxonomy và next actions

| Reason code | Ý nghĩa | Next action |
| --- | --- | --- |
| <code>KNOWN_GOOD_NOT_FOUND</code> | Không có target revision phù hợp | Chọn target khác/forward-fix |
| <code>ARTIFACT_NOT_AVAILABLE</code> | Digest không còn trong registry | Kiểm tra retention/replication |
| <code>ARTIFACT_REVOKED</code> | Artifact bị quarantine/revoke | Không rollback artifact này |
| <code>CONFIG_REVISION_MISSING</code> | Config target không còn | Restore/construct compatible config |
| <code>DATABASE_COMPATIBILITY_UNKNOWN</code> | Chưa biết app cũ có chạy với schema mới | Data owner review/test |
| <code>DATABASE_INCOMPATIBLE</code> | Schema/data không tương thích | Forward-fix/restore plan |
| <code>SECRET_VERSION_REVOKED</code> | Credential target không còn hợp lệ | Tạo config dùng secret hợp lệ |
| <code>EVENT_COMPATIBILITY_FAILED</code> | Consumer/producer không tương thích | Contract/compensation plan |
| <code>EXTERNAL_SIDE_EFFECT_UNCOMPENSATED</code> | Có side effect chưa xử lý | Business reconciliation |
| <code>ROLLBACK_NOT_AUTHORIZED</code> | Caller không có quyền | Request authorized owner |
| <code>APPROVAL_REQUIRED</code> | Cần incident/change approval | Xin approval |
| <code>APPROVAL_EXPIRED</code> | Decision hết hạn | Re-evaluate/reapprove |
| <code>POLICY_DENIED</code> | Target vi phạm policy hiện hành | Chọn phương án phù hợp |
| <code>EXPECTED_REVISION_CONFLICT</code> | Current deployment đã thay | Re-read và lập plan mới |
| <code>REGISTRY_PULL_DENIED</code> | Runtime không pull target | Sửa scoped permission |
| <code>ROLLBACK_DISPATCH_UNKNOWN</code> | Không rõ backend đã nhận request chưa | Correlation lookup/reconcile |
| <code>ROLLBACK_PARTIAL</code> | Một phần target đã chuyển | Assess scope, continue/stop |
| <code>ROLLBACK_HEALTH_FAILED</code> | Target không đạt health | Stop/escalate/forward-fix |
| <code>DATA_RESTORE_REQUIRED</code> | Rollback app không đủ | Data recovery process |
| <code>OBSERVATION_STALE</code> | Không có trạng thái hiện tại | Reconcile/query source |

### 25.1. Error envelope minh họa

~~~json
{
  "error": {
    "code": "DATABASE_COMPATIBILITY_UNKNOWN",
    "category": "rollback-safety",
    "message": "Chưa xác minh được artifact cũ có tương thích database schema hiện tại.",
    "retryable": false,
    "currentRevisionRef": "deployment-revision:org-rental/booking-prod-42",
    "targetRevisionRef": "deployment-revision:org-rental/booking-prod-41",
    "evidenceRefs": [
      "migration:org-rental/booking-m8",
      "schema:org-rental/booking-s8"
    ],
    "nextActions": [
      {
        "action": "RUN_COMPATIBILITY_CHECK",
        "label": "Kiểm tra tương thích application với schema hiện tại"
      },
      {
        "action": "REQUEST_DATA_OWNER_REVIEW",
        "label": "Yêu cầu data owner đánh giá migration"
      }
    ],
    "requestId": "req-rollback-42"
  }
}
~~~

### 25.2. Phân biệt lỗi có thể retry

Registry timeout có thể retry với backoff; compatibility fail không thể giải quyết bằng retry. Dispatch Unknown cần query native operation; policy Deny cần thay đổi có thẩm quyền. Error contract nên có <code>retryable</code> và reason/owner/next action.

## 26. Retention: giữ đủ revision để phục hồi

Rollback chỉ khả thi khi artifact/config/evidence còn tồn tại.

### 26.1. Retention theo dependency

Giữ:
- Digest đang chạy.
- Known-good rollback candidates trong recovery window.
- Config revisions và Git commits tương ứng.
- Provenance, signature, SBOM, test evidence.
- Release/approval/exception records.
- Migration metadata và recovery artifacts.
- Backup/snapshot/logs theo data policy.

### 26.2. Garbage collection phải nhận biết rollback holds

Artifact không thể xóa chỉ vì tag không còn trỏ tới nếu đang được deployment hoặc rollback plan tham chiếu. GC cần:
- Active deployment references.
- Known-good holds.
- Pending rollback operations.
- Release/incident/legal retention.
- Registry replication state.
- Policy expiry.

### 26.3. Không giữ mọi thứ vô hạn

Retention có chi phí và privacy/compliance constraints. Định nghĩa thời hạn theo service criticality, RTO, rollback window, audit requirements và data classification. Khi hết hạn, portal phải nói rõ revision không còn phục hồi trực tiếp.

### 26.4. Restoreability drill

Định kỳ thử pull artifact cũ, resolve config revision, restore deployment metadata và verify backup. Một reference còn trong catalog nhưng object đã bị GC không phải recovery capability.

## 27. Authorization, approval và break-glass

Rollback production là hành động nhạy cảm. Quyền nên phân biệt:

| Action | Principal có thể được cấp |
| --- | --- |
| Xem revision/risk summary | Component/environment viewer |
| Tạo rollback plan | Service owner/on-call |
| Chạy compatibility checks | Trusted platform/data adapters |
| Approve production rollback | Incident/change authority theo policy |
| Dispatch rollback | Deployment authority/authorized operator |
| Restore database | Data owner/DB operator theo quy trình riêng |
| Revoke/override security finding | Security authority, chỉ trong scope được phép |
| Close incident | Incident commander/owner |

### 27.1. Không dùng một quyền “rollback admin” cho tất cả

Người được quyền deploy image không nhất thiết được restore database hoặc khôi phục secret đã revoke. Tách action và scope.

### 27.2. Break-glass

Trong incident, có thể cần hành động nhanh:
- Yêu cầu incident ID/reason.
- Giới hạn component/environment/region/artifact/config.
- Thời gian hiệu lực và tự thu hồi.
- Approval/hậu kiểm theo emergency policy.
- Audit mọi command/decision.
- Post-incident review và remediation.
- Không bypass integrity/authorization constraints nếu không có governance đặc biệt.

### 27.3. Không để requester tự duyệt

Separation of duties có thể yêu cầu requester khác approver cho production/data-impacting rollback. Nếu incident nhỏ không có đủ người, emergency policy cần nêu cách hậu kiểm thay vì tự suy ra quyền.

## 28. Audit và khả năng giải trình

Một rollback record cần trả lời:

- Ai yêu cầu và lý do/incident nào?
- Current observed revision nào đang bị thay?
- Target digest/config/data context là gì?
- Known-good evidence nào được dùng?
- Compatibility checks và risk findings nào?
- Policy version và decision là gì?
- Ai approve, trong scope/expiry nào?
- Backend nào thực thi, native operation ID?
- Traffic/region/tenant nào đã thay?
- Runtime/data/SLO có phục hồi không?
- Những side effects nào còn cần compensation?
- Ai đóng incident và follow-up nào còn mở?

Không overwrite release history. Lưu rollback là một **revision/operation mới** với links tới revision hiện tại và target.

## 29. Incident runbooks

### 29.1. Code regression, data compatible

1. Pause rollout/canary expansion.
2. Xác định digest D2 và target D1 đã known-good.
3. Verify D1 còn eligible theo current security policy.
4. Check config, schema, secrets và dependencies.
5. Approve rollback theo incident policy.
6. Dispatch D1+config phù hợp qua GitOps/API authority.
7. Verify observed digest, rollout và SLO.
8. Ghi follow-up root cause và forward-fix.

### 29.2. Config regression, image tốt

1. Xác định trường config P19 thay đổi.
2. Kiểm tra P18 tương thích với D2 hiện tại.
3. Xác minh secret refs/feature flags/identity.
4. Tạo config revision mới hoặc revert về revision tương thích.
5. Apply theo writer có thẩm quyền.
6. Quan sát effective/observed config và business health.

### 29.3. Destructive database migration

1. Dừng mở rộng rollout và đánh giá data impact.
2. Không tự deploy code cũ nếu compatibility Unknown.
3. Gọi data owner/DB operator.
4. Xác định backup/PITR, RPO/RTO và giao dịch phát sinh.
5. Chọn forward migration/compatibility layer hoặc restore theo approval.
6. Kiểm tra data integrity trước khi mở traffic.
7. Ghi rõ data loss/compensation nếu có.

### 29.4. Security revocation

1. Xác minh finding/revocation và phạm vi ảnh hưởng.
2. Chặn rollback về artifact/credential đã bị revoke.
3. Disable feature hoặc isolate workload nếu cần.
4. Tìm known-good khác còn compliant hoặc build hotfix.
5. Thay secret/certificate bằng credential hợp lệ.
6. Ghi incident/security review và evidence mới.

### 29.5. Partial multi-region rollback

1. Lấy revision/traffic/data state của từng region.
2. Xác định region nào đã chuyển và region nào còn D2.
3. Kiểm tra cross-region data replication/compatibility.
4. Chọn continue/stop/compensate theo plan.
5. Không báo global rollback succeeded khi còn region chưa phục hồi.
6. Reconcile desired state và routing theo từng region.

## 30. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Nút Rollback chỉ đổi image tag | Tag mutable, thiếu config/data context | Pin digest + deployment revision |
| Rollback về revision gần nhất | Bản gần nhất có thể lỗi/unsafe | Known-good evidence và current eligibility |
| Cùng code cũ nghĩa data cũ | Schema/data không quay lại | Compatibility và data recovery plan |
| Tự động chạy down migration | Có thể mất dữ liệu | Migration class và owner approval |
| Restore DB cùng rollback app | Data loss/consistency risk | Data restore workflow riêng |
| Quay lại secret đã revoke | Mở lại compromise | Revalidate current identity/secret policy |
| Bỏ qua vulnerability vì cần phục hồi | Security exposure | Alternate compliant target/forward-fix |
| Chỉ rollback image, giữ config lỗi | Incident tiếp diễn | Scope artifact/config/traffic rõ |
| Gọi rollback success khi API 202 | False recovery | Observe runtime + SLO |
| Git reset/force push để xóa release lỗi | Mất audit/history | New revert commit |
| Patch runtime ngoài GitOps | Drift/tug-of-war | Update desired source |
| Không kiểm tra event side effects | Duplicate/refund/message issues | Compensation/reconciliation |
| Replay queue mù | Duplicate business actions | Offset/idempotency/poison-message plan |
| Rollback toàn bộ region do một region lỗi | Blast radius tăng | Scoped regional recovery |
| Bản cũ không đủ capacity | Outage tiếp tục | Capacity check/scale plan |
| Không giữ artifact cũ | Không thể phục hồi | Dependency-aware retention |
| Không kiểm tra known-good security | Deploy lại artifact bị revoke | Current policy reevaluation |
| Một Boolean rollbackSupported | Che giới hạn thực tế | Structured compatibility evidence |
| Không có Unknown state | Tạo false confidence | Explicit Unknown/NeedsReview |
| Rollback operation ghi đè lịch sử release | Mất audit | New immutable operation/revision |
| Requester tự approve | Mất separation of duties | Scoped approval workflow |
| Không đo post-rollback SLO | Dừng khi pod Ready nhưng user vẫn lỗi | Recovery criteria business-aware |

## 31. Bộ contract tests và invariants

| Test case | Kết quả mong đợi |
| --- | --- |
| Target digest không còn trong registry | Blocked, không dùng local cache mù |
| Target signature bị revoke | Blocked theo current policy |
| Known-good config tham chiếu secret đã revoke | NeedsReview/Blocked |
| D1 không tương thích schema hiện tại | Không auto rollback |
| Migration additive và compatibility evidence pass | Có thể tiếp tục gate khác |
| Destructive migration không có restore plan | Block |
| Artifact D1 eligible nhưng P18 không còn policy compliant | Không dùng approval cũ |
| Caller không có rollback permission | Deny |
| Requester tự approve khi SoD cấm | Deny |
| Target revision thay giữa plan và dispatch | Revision conflict |
| Idempotent retry cùng payload | Cùng rollback operation |
| Cùng key payload khác | Conflict |
| Backend dispatch timeout | Unknown + native correlation lookup |
| GitOps rollback | Tạo desired revision mới, không rewrite history |
| API backend chỉ rollback image | Portal nêu rõ config/data không đổi |
| 1/3 regions chưa chuyển | Không global success |
| Canary rollback còn traffic mới | Không báo rollback complete |
| Observed digest khác target | Verification failed/pending |
| Pods Ready nhưng SLO vẫn breach | RuntimeRecovered chưa đủ BusinessRecovered |
| DB restore request từ developer không có quyền | Deny/route data owner |
| Queue replay không idempotent | Require explicit review/compensation plan |
| Feature flag disable | Verify flag propagation và side effects |
| Artifact GC có rollback hold | GC từ chối xóa |
| Known-good historical health quá cũ | Revalidate trước rollback |
| Current security policy đổi | Re-evaluate target |
| Monitoring stale | Outcome Unknown, không success giả |
| Approval expired/revoked | Không dispatch mới |
| Partial rollout failure | State Partial/Degraded, có next action |
| Rollback operation cancel unsupported | Trả capability error, không giả Cancelled |
| Audit thiếu current/target revision | Contract test fail |
| Recovery criteria chưa đạt | Operation không Succeeded |

### 31.1. Những invariant cần giữ

- **Target identity:** rollback luôn pin digest và config revision.
- **Compatibility:** không auto rollback khi data/schema/secret compatibility Unknown.
- **Current policy:** artifact cũ vẫn phải đạt policy hiện tại hoặc exception được quản trị.
- **Single writer:** rollback đi qua authority đã chọn.
- **Audit preservation:** không xóa lịch sử release gây incident.
- **Idempotency:** retry không tạo duplicate operations.
- **Observed truth:** thành công chỉ sau khi runtime revision và recovery criteria được xác nhận.
- **Scope correctness:** region/tenant/traffic được báo đúng.
- **Data safety:** restore/compensation là workflow riêng.
- **Retention:** known-good dependencies được giữ theo recovery policy.

### 31.2. End-to-end rollback rehearsal

Trong staging:
1. Deploy D1/P18 và xác nhận health.
2. Deploy D2/P19 với một thay đổi có thể mô phỏng regression.
3. Thực hiện migration/config changes theo test scenario.
4. Yêu cầu rollback plan và xem risk summary.
5. Chạy compatibility checks, approval và dispatch.
6. Xác nhận observed digest/config/traffic.
7. Kiểm tra data integrity, event idempotency và SLO.
8. Thử trường hợp rollback bị chặn vì secret/schema mismatch.
9. Thử timeout/retry và webhook duplicate.
10. Ghi thời gian phục hồi, các giới hạn và runbook gap.

## 32. Metrics: đo năng lực phục hồi, không chỉ tốc độ rollback

| Metric | Cách đo | Giá trị |
| --- | --- | --- |
| **Time to rollback plan** | Incident/request tới plan có target/risk rõ | Tốc độ chẩn đoán |
| **Preflight completion time** | Bắt đầu checks tới compatibility decision | Chất lượng evidence integration |
| **Rollback decision latency** | Request tới allow/block/approval | Governance efficiency |
| **Rollback dispatch time** | Approved plan tới backend accepted | Execution efficiency |
| **Time to runtime recovery** | Incident tới target revision observed | Phục hồi kỹ thuật |
| **Time to business recovery** | Incident tới SLO/business outcome phục hồi | Phục hồi người dùng |
| **Rollback success rate** | Operation đạt recovery criteria | Độ tin cậy |
| **Rollback blocked by incompatibility** | Số lần preflight chặn unsafe rollback | Giá trị compatibility controls |
| **Forward-fix rate** | Incident được xử lý bằng forward-fix thay rollback | Mức phù hợp chiến lược |
| **Data recovery incidents** | Số lần rollback gây/đòi hỏi data repair | Chất lượng migration planning |
| **Partial rollback rate** | Operation chỉ phục hồi một phần scope | Khả năng multi-region/rollout |
| **Known-good availability** | % service có target còn đủ artifact/config/evidence | Readiness |
| **Stale known-good rate** | % candidate cũ cần revalidation vì thiếu evidence | Retention/governance |
| **Rollback rehearsal coverage** | % critical services đã diễn tập | Recovery preparedness |
| **Post-rollback regression rate** | Sự cố mới sau rollback | Compatibility quality |
| **Developer self-service recovery rate** | % rollback xử lý đúng workflow không cần thao tác tay | IDP product value |

### 32.1. Không tối ưu rollback rate

Rollback nhiều không có nghĩa platform tốt; có thể release quality kém. Rollback ít cũng không tốt nếu service thiếu known-good hoặc không dám phục hồi. Kết hợp release failure, forward-fix, recovery time và incident impact.

### 32.2. Đo runtime recovery và business recovery riêng

Pod Ready sau 2 phút nhưng booking success vẫn lỗi thêm 20 phút. Chỉ số runtime recovery không thể thay thế business recovery. Dashboard incident nên hiển thị cả hai.

### 32.3. Diễn tập có ý nghĩa hơn một field “rollback enabled”

Một service khai <code>rollbackSupported=true</code> nhưng chưa từng thử restore revision có thể không phục hồi được. Đo rehearsal coverage và kết quả thực tế.

## 33. Bài thực hành: đánh giá rollback cho booking-api

**Bối cảnh:** Production đang chạy canary D2/P19; D1/P18 là revision trước đó và từng Healthy. Migration M8 đã chạy trên PostgreSQL, thêm cột nullable và backfill một phần. Một feature flag F11 bật luồng booking mới; secret version V4 của revision cũ đã bị revoke vì credential rotation. D2 có bug ở payment retry, một số payment events đã được gửi tới external provider. Error rate tăng, còn D1 hiện vẫn chạy trên 90% traffic.

### 33.1. Nhiệm vụ A — Chọn phạm vi rollback

1. Xác định nên rollback artifact, config, feature flag, traffic hay kết hợp.
2. Đánh giá D1 có tương thích schema S8 sau M8 không.
3. Xác định V4 có được phép dùng lại không và tạo config revision thay thế thế nào.
4. Liệt kê payment side effects cần reconciliation/compensation.
5. Xác định traffic/capacity để đưa D1 phục vụ an toàn.
6. Chọn điều kiện nào hard block, conditionally reversible hoặc cần review.

### 33.2. Nhiệm vụ B — Thiết kế plan và decision

1. Tạo RollbackPlan pin D1 và config revision mới dùng secret hợp lệ.
2. Định nghĩa compatibility evidence cần có cho schema S8.
3. Đưa ra risk summary với confidence và owner.
4. Chọn approval/incident authority.
5. Nếu D1 không tương thích S8, đề xuất forward-fix/compatibility layer.
6. Xác định target regions/traffic scope và stop conditions.

### 33.3. Nhiệm vụ C — Thực thi và xác minh

1. Mô tả GitOps path hoặc Deployment API path để tạo revision mới.
2. Xử lý timeout sau dispatch mà không tạo duplicate.
3. Theo dõi digest/config/traffic và observed generation.
4. Kiểm tra booking success, payment consistency, queue lag và SLO.
5. Phân biệt RuntimeRecovered với BusinessRecovered.
6. Ghi audit/incident closure và remediation tasks.

### 33.4. Nhiệm vụ D — Kiểm thử và metrics

1. Viết 10 test cho secret revoked, schema mismatch, artifact revoked, partial region và stale observation.
2. Diễn tập compensation/reconciliation payment events.
3. Đề xuất rollback rehearsal cho critical services.
4. Chọn metrics đo time-to-runtime-recovery và time-to-business-recovery.
5. Viết runbook khi rollback bị block do migration không tương thích.

### 33.5. Đáp án định hướng

**Artifact:** D1 từng healthy nhưng phải revalidate security và compatibility. **Secret:** V4 đã revoke, không được phục hồi; tạo config revision mới tham chiếu credential hợp lệ. **Database:** M8 additive và cột nullable có thể tương thích, nhưng phải chạy contract/schema checks và kiểm tra backfill. **Feature:** tắt F11 nếu có thể giảm impact ngay; không coi flag tắt là đảo ngược payment events đã gửi.

**Payments:** dùng provider reconciliation/idempotency keys để xác định các event đã capture/retry; thực hiện compensation theo business workflow, không replay mù. **Traffic:** pause D2 canary, giữ D1 healthy, kiểm tra capacity rồi shift có kiểm soát. **Nếu D1 không tương thích S8:** ưu tiên forward-fix hoặc compatibility layer.

**Success criteria:** observed digest/config đúng, traffic ổn định, booking/payment consistency đạt, SLO phục hồi và side effects được xử lý hoặc có owner/ticket rõ.

## 34. Câu hỏi tự kiểm tra

**Câu 1.** Rollback chỉ là deploy lại image tag trước đó?  
**Đáp án:** Không. Cần digest/config/target và compatibility/data context.

**Câu 2.** Revert source commit có tự đưa production runtime về phiên bản cũ?  
**Đáp án:** Không. Cần build/release/deploy hoặc dùng artifact known-good đã có.

**Câu 3.** Rollback image có đảo database migration?  
**Đáp án:** Không. Migration/data có lifecycle và recovery plan riêng.

**Câu 4.** Một artifact từng Healthy có luôn eligible hôm nay?  
**Đáp án:** Không. Vulnerability, signature revocation, registry/secret/config/policy có thể thay đổi.

**Câu 5.** Có nên rollback về credential đã bị revoke?  
**Đáp án:** Không. Security revocation vẫn có hiệu lực; cần config/credential hợp lệ.

**Câu 6.** Khi migration additive và backward-compatible, rollback app có thể khả thi?  
**Đáp án:** Có thể, sau khi kiểm tra compatibility và dữ liệu thực tế.

**Câu 7.** Nếu schema/data compatibility Unknown, nên auto rollback?  
**Đáp án:** Không. Cần review hoặc chọn forward-fix/restore phù hợp.

**Câu 8.** Payment đã capture có thể bị đảo bằng cách deploy image cũ?  
**Đáp án:** Không. Cần refund/compensation/reconciliation theo business process.

**Câu 9.** Disable feature flag có đảo event đã phát?  
**Đáp án:** Không. Nó ngăn hành vi tương lai trong phạm vi flag, không thu hồi side effects.

**Câu 10.** GitOps rollback nên force-push xóa commit release lỗi?  
**Đáp án:** Không. Tạo revert/new desired revision giữ audit.

**Câu 11.** Deployment API trả 202 nghĩa rollback thành công?  
**Đáp án:** Không. Cần observed target revision và recovery criteria.

**Câu 12.** Rollback toàn bộ regions khi một region lỗi luôn tốt?  
**Đáp án:** Không. Phải đánh giá scope, data replication và blast radius.

**Câu 13.** Known-good revision có cần config không?  
**Đáp án:** Có. Cùng digest với config khác có thể tạo hành vi khác.

**Câu 14.** HPA/traffic/capacity có ảnh hưởng rollback?  
**Đáp án:** Có. Revision cũ có thể không đủ capacity hoặc routing phù hợp.

**Câu 15.** Risk score thấp có thể bỏ qua signer compromised?  
**Đáp án:** Không. Hard security gates không được che bởi điểm tổng.

**Câu 16.** Cancel rollback operation có chắc đảo ngược những gì đã apply?  
**Đáp án:** Không. Cancel và rollback là hành động khác; apply một phần có thể còn tồn tại.

**Câu 17.** Rollback operation có được overwrite deployment history?  
**Đáp án:** Không. Tạo revision/operation mới và liên kết target/current.

**Câu 18.** Pods Ready có nghĩa business recovery hoàn tất?  
**Đáp án:** Không. Cần SLI/SLO, data và business checks.

**Câu 19.** Nếu registry đã GC known-good digest thì catalog link đủ để rollback?  
**Đáp án:** Không. Cần artifact bytes và evidence có thể truy cập.

**Câu 20.** Khi nào forward-fix an toàn hơn rollback?  
**Đáp án:** Khi revision cũ không tương thích data/current policy hoặc side effects khiến rollback tạo rủi ro lớn hơn.

## 35. Checklist cung cấp rollback có trách nhiệm

- [ ] Deployment history dùng immutable revision IDs, artifact digests và config revisions.
- [ ] Known-good records có runtime health/time/scope và evidence.
- [ ] Current security policy được re-evaluate trước rollback.
- [ ] Artifact tồn tại trong registry/mirror và runtime pull được.
- [ ] Config revision và secret refs còn hợp lệ.
- [ ] Database schema/migration compatibility được xác minh.
- [ ] Event/message/payment/external side effects được đánh giá.
- [ ] Reversible/conditionally reversible/compensatable/irreversible được phân loại.
- [ ] Rollback scope artifact/config/traffic/data được hiển thị riêng.
- [ ] Risk summary có severity, confidence, source, owner và next action.
- [ ] Unknown compatibility dẫn tới review, không auto rollback.
- [ ] Rollback plan có current revision, target revision, preflight và recovery criteria.
- [ ] Authorization/approval/SoD theo component, environment và action.
- [ ] Break-glass có incident ID, scope, expiry, audit và hậu kiểm.
- [ ] GitOps rollback tạo desired revision mới, không rewrite history.
- [ ] Deployment API rollback có native operation/correlation/idempotency.
- [ ] Concurrency guard ngăn rollback nhầm khi current revision đã đổi.
- [ ] Progressive/region/tenant rollback hiển thị đúng scope và partial status.
- [ ] Post-rollback verification gồm digest/config/health/data/SLO.
- [ ] Runtime recovery và business recovery được đo riêng.
- [ ] Retention bảo vệ artifact/config/evidence cần cho recovery window.
- [ ] Restore/compensation là workflow riêng với data/business owner.
- [ ] Runbooks và rollback rehearsals được thực hiện cho service critical.
- [ ] Contract tests gồm secret revoke, schema mismatch, stale, partial và backend timeout.
- [ ] Metrics không khuyến khích rollback nhanh nhưng không an toàn.
- [ ] STEP 4/readback không đồng nghĩa đã QA học thuật hoặc diễn tập production.

## 36. Tổng kết

**Cung cấp hành động quay lại phiên bản với thông tin rủi ro và giới hạn** là biến rollback thành một **năng lực phục hồi có kiểm soát**, không phải một nút undo đơn giản. Một rollback đáng tin cậy cần xác định revision hiện tại và known-good target bằng digest/config cụ thể; kiểm tra artifact, policy, database schema, dữ liệu, events, secrets, IAM, dependencies, capacity và traffic; lấy approval theo risk; thực thi qua GitOps/Deployment API có thẩm quyền; rồi xác minh runtime và business recovery.

Điểm quan trọng nhất là **rollback code không tự rollback dữ liệu hay side effects bên ngoài**. Migration có thể không reversible; credential đã revoke không được khôi phục; payment/event đã phát cần compensation; policy mới vẫn áp dụng với artifact cũ. Khi compatibility chưa rõ hoặc target không còn compliant, IDP phải đưa ra giới hạn và hướng forward-fix/restore thay vì tạo false confidence.

Khi service catalog giữ deployment history và ownership, template yêu cầu rollback metadata trước release, self-service API tạo risk-aware plan, guardrail ngăn thao tác không an toàn, platform giữ artifact/config/evidence đủ lâu và runbook được diễn tập, **Internal Developer Platform trở thành sản phẩm nội bộ hỗ trợ phục hồi đáng tin cậy**. Developer có thể hành động nhanh hơn vì biết rõ đang quay về điều gì, điều kiện nào phải đạt và rủi ro nào vẫn còn.
