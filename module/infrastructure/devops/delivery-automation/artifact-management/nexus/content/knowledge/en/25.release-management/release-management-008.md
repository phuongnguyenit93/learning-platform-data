# Tránh sửa nội dung release để xử lý lỗi của một lần triển khai

## 1. Tách release khỏi lần triển khai

Một artifact đã được phát hành phải giữ nguyên identity và bytes để mọi môi trường có thể xác minh rằng chúng đang dùng cùng một bản. Khi một lần triển khai gặp lỗi, sửa trực tiếp JAR, package, archive hoặc container image đang gắn với version đã phát hành sẽ khiến cùng một version đại diện cho nhiều nội dung khác nhau.

Điều đó làm mất khả năng truy vết: không thể chắc chắn môi trường staging, production, customer hoặc bản rollback đang chạy cùng một artifact. Checksum, SBOM, chữ ký, scan report và release approval cũ cũng có thể không còn mô tả đúng bytes mới.

Bài học thuộc chương **Quản lý phát hành** trong module vận hành Sonatype Nexus Repository. Mục tiêu là tổ chức release immutable và xử lý lỗi triển khai bằng cách thay đổi deployment state, cấu hình hoặc phát hành một version mới có kiểm soát.

Sau bài này, bạn có thể:

1. Phân biệt release artifact, release metadata và deployment configuration.
2. Giải thích vì sao không redeploy/overwrite cùng một release identity.
3. Cấu hình deployment policy phù hợp cho hosted repository.
4. Tổ chức release candidate, tag, staging và promotion.
5. Rollback deployment về version/digest đã biết tốt.
6. Phân biệt rollback với forward-fix và phát hành hotfix.
7. Kiểm tra cấu hình môi trường, secret, traffic và database migration khi triển khai lỗi.
8. Ngăn CI/CD vô tình thay đổi artifact đã phát hành.
9. Lưu bằng chứng release, deployment, approval và rollback.
10. Xử lý conflict khi cùng tọa độ/version/path đã chứa bytes khác.

> **Nguyên tắc:** Một release identity phải trỏ tới một bộ bytes đã xác minh. Khi deployment lỗi, thay đổi cấu hình triển khai hoặc quay lại release đã biết tốt; nếu cần sửa phần mềm, build, kiểm thử và phát hành artifact mới với version/digest mới.

## 2. Release artifact và deployment là hai đối tượng khác nhau

**Release artifact** là sản phẩm build được lưu trong Nexus: Maven component, npm package, Docker image, Raw archive hoặc package format khác. Nó có version/coordinates, assets, checksum/digest và provenance.

**Deployment** là hành động đưa release artifact vào một môi trường cụ thể với cấu hình/runtime riêng. Một deployment có thể thất bại vì:
- Cấu hình endpoint hoặc feature flag sai.
- Secret/environment variable thiếu hoặc hết hạn.
- Network policy, DNS, TLS hoặc firewall không cho phép kết nối.
- Resource limit, autoscaling hoặc readiness/liveness probe sai.
- Dependency/runtime ở môi trường đích không tương thích.
- Database migration hoặc schema chưa ở trạng thái mong đợi.
- Traffic routing, ingress hoặc load balancer chuyển sai.
- Artifact thực sự có defect cần được sửa trong source.

Không phải mọi lỗi deployment đều cần thay artifact. Ví dụ, nếu một release hợp lệ bị lỗi do biến môi trường sai, thay file JAR chỉ tạo thêm biến số và phá traceability.

### 2.1. Ma trận phân loại lỗi

| Dấu hiệu | Lớp có thể lỗi | Hành động ưu tiên |
|---|---|---|
| Image/container không pull được | Repository auth, network, registry routing | Sửa credential/route và thử lại cùng digest |
| App không kết nối database | Config, secret, network, TLS | Sửa cấu hình và kiểm tra kết nối |
| Readiness probe fail | Runtime config, port, startup time hoặc code | Thu log và xác định nguyên nhân |
| Service chạy nhưng lỗi sau release | Code/config/data compatibility | Rollback hoặc forward-fix theo blast radius |
| Artifact hash khác manifest | Integrity hoặc publication | Dừng deploy, giữ bằng chứng và điều tra |
| Version đã có nhưng file khác | Redeploy/overwrite hoặc identity conflict | Không ghi đè; quarantine và xác minh |
| Migration không tương thích bản cũ | Database state | Theo migration/rollback plan riêng |
| Chỉ một vùng/cluster lỗi | Environment, routing hoặc capacity | Cô lập vùng và so sánh config/runtime |

Trước khi hành động, xác định lỗi nằm ở artifact, deployment configuration, môi trường, hạ tầng hay dữ liệu. Không thay release bytes khi bằng chứng chỉ ra lỗi nằm ở một trong các lớp còn lại.

## 3. Vì sao cùng version phải bất biến?

Giả sử Maven coordinate là:

~~~text
com.acme.payments:payment-api:4.8.1
~~~

Nếu lần publish đầu chứa JAR có SHA-256 A, nhưng lần sửa nóng ghi đè cùng coordinate với SHA-256 B, thì:
- Developer có thể giữ JAR A trong local cache.
- CI runner khác có thể tải JAR B.
- Một proxy hoặc mirror có thể còn cache metadata/asset cũ.
- SBOM, signature, scan report và release manifest có thể tham chiếu A.
- Production node có thể chạy A trong khi staging chạy B.
- Rollback bằng version 4.8.1 không xác định được bytes nào cần chạy.

Cùng một identity nhưng bytes khác nhau khiến version không còn là định danh đáng tin cậy.

### 3.1. Immutable release identity

Nên liên kết mỗi release với các thông tin:

| Trường | Ví dụ | Vai trò |
|---|---|---|
| Product | payment-api | Sản phẩm |
| Version | 4.8.1 | Release version |
| Source commit | FULL_COMMIT_SHA | Nguồn code |
| Build run | pipeline-84271 | Lần build |
| Repository | maven-releases | Nơi lưu |
| Coordinates/path | groupId/artifactId/version | Artifact identity |
| SHA-256 | HASH_OF_BYTES | Integrity |
| Image digest | sha256:... | Container identity |
| SBOM | evidence URL/ref | Thành phần phần mềm |
| Provenance | attestation reference | Ai/build nào tạo |
| Approval | release ticket/change ID | Quyết định phát hành |

Một version có thể có nhiều deployment, nhưng không nên có nhiều nội dung artifact khác nhau dưới cùng release identity.

## 4. Deployment Policy của hosted repository

Nexus hosted repository có Deployment Policy kiểm soát component được deploy/redeploy như thế nào.

| Policy | Hành vi | Dùng khi |
|---|---|---|
| Disable redeploy | Một component chỉ được deploy một lần; deploy lại cùng identity bị từ chối | Release repository và artifact cần bất biến |
| Allow redeploy | Client có thể ghi đè component đã có | Repository nội bộ có use case mutable rõ ràng |
| Read-only | Không cho deploy | Repository đã đóng băng hoặc chỉ phục vụ consumer |

Tài liệu Sonatype mô tả Disable redeploy là default cho hosted repository. Với release đã phát hành, đây là lựa chọn phù hợp để chặn ghi đè vô tình.

### 4.1. Phân tách repository theo lifecycle

Ví dụ:

~~~text
maven-snapshots
maven-incoming
maven-uat
maven-releases
~~~

| Repository | Mục tiêu | Policy gợi ý |
|---|---|---|
| snapshots | Build đang phát triển | Allow redeploy theo quy ước snapshot |
| incoming | Candidate mới upload | Theo workflow CI; hạn chế consumer |
| uat | Candidate đang kiểm thử | Hạn chế ghi, promotion có kiểm soát |
| releases | Release đã phê duyệt | Disable redeploy; có thể chuyển read-only khi cần |

Không phải mọi repository cần đủ bốn giai đoạn. Chọn topology dựa vào format, entitlement, số nhóm, retention và endpoint consumer.

### 4.2. Khi không thể deploy lại cùng identity

Nếu Nexus từ chối redeploy vì Disable redeploy:
1. Không bật Allow redeploy chỉ để pipeline rerun.
2. Kiểm tra component/version hiện có.
3. So hash và provenance với release manifest.
4. Nếu artifact đã đúng, đánh dấu publish operation đã hoàn tất.
5. Nếu artifact bị lỗi, phát hành version mới.
6. Nếu artifact hiện có có bytes không xác định, cô lập và mở incident thay vì overwrite.

Nếu cần sửa cấu hình repository policy, thay đổi phải có owner, lý do, phạm vi và audit. Không thay policy production để che một lỗi trong quy trình build.

## 5. Build candidate, tag và release identity

Nexus Staging sử dụng hosted repositories, component tags và REST endpoints để nhóm artifact thành build và move giữa các stage. Tag giúp nhận diện một tập component/assets cùng thuộc một build logic.

Ví dụ tag:

~~~text
payment-api-build-84271
payment-api-rc-4.8.1-2
payment-api-release-4.8.1
~~~

Tên tag cần:
- Theo naming convention thống nhất.
- Duy nhất hoặc có namespace project/build.
- Không chứa secret hoặc thông tin cá nhân.
- Không quá dài.
- Có thể truy ngược CI run và release manifest.

Tag là nhãn để nhóm component; metadata attributes có thể lưu commit, build URL, SBOM, scan report và owner. Không coi tag tự nó là chữ ký hoặc bằng chứng bytes không thay đổi.

### 5.1. Staging workflow

~~~mermaid
flowchart LR
  A["Build"] --> B["incoming hosted"]
  B --> C["Verify identity / checksum / SBOM"]
  C --> D{"Quality gates"}
  D -->|Fail| E["Hold / discard candidate"]
  D -->|Pass| F["uat hosted"]
  F --> G["Integration / approval"]
  G --> H{"Release approval"}
  H -->|Reject| E
  H -->|Approve| I["releases hosted"]
  I --> J["Production consumer group"]
~~~

Một flow thường gồm:
1. CI upload candidate vào hosted incoming repository.
2. Gắn tag chung cho component/assets của build.
3. Kiểm tra version, dependency, checksum, SBOM và policy.
4. Move/promote build tới UAT repository.
5. Integration test và phê duyệt.
6. Move/promote sang release repository.
7. Consumer tải từ production group/endpoint.

Theo tài liệu Sonatype, Staging chỉ có trong các Nexus entitlement có license phù hợp như Pro, Pro+, Enterprise Sonatype Cloud và self-hosted tương ứng. Xác nhận license/version trước khi thiết kế pipeline dựa vào feature này.

### 5.2. Staging move không giống copy

Staging REST APIs move component giữa hosted repositories; mô hình này không tạo một bản duplicate độc lập chỉ vì promote. Tag/build identity được dùng để chọn component cần move.

Điều này có nghĩa:
- Kiểm tra kỹ tag trước khi move hoặc delete.
- Không giả định nguồn vẫn giữ nguyên component sau promotion.
- Reconcile source và destination nếu API timeout.
- Lưu release manifest bên ngoài repository lifecycle để còn evidence sau khi move.
- Kiểm tra API move/delete của đúng version và format.

### 5.3. Giới hạn cần biết

Tài liệu Sonatype hiện liệt kê Staging hỗ trợ các hosted formats như Apt, Docker, Helm, Maven, npm, NuGet, PyPI, Raw và Yum. Tuy nhiên:
- Chỉ move giữa repositories có cùng version policy.
- Không move từ snapshot repository sang release repository.
- Staging move không được hỗ trợ với hosted repository là writable member của Docker group repository.
- Các topology và format khác phải được xác minh bằng API reference/version cụ thể.

Đừng xây release design dựa trên assumption rằng mọi repository có thể move tự do.

## 6. Release gate trước promotion

Không cho component vào production release repository chỉ vì build xanh. Gate nên kiểm tra:

| Gate | Câu hỏi |
|---|---|
| Build | Unit/integration tests đạt? |
| Identity | Version/coordinates/tag khớp release plan? |
| Integrity | Checksum/digest được tính từ bytes build? |
| Completeness | Đủ tất cả assets bắt buộc? |
| Dependency | Không dùng snapshot/unapproved dependency? |
| Security | Scan/policy đạt hoặc có waiver? |
| License | Dependency/license policy được duyệt? |
| Provenance | Source commit và builder identity truy vết được? |
| SBOM | SBOM đúng với artifact được phát hành? |
| Consumer | Download/resolve qua endpoint dùng ở môi trường đích thành công? |
| Approval | Có người có thẩm quyền chấp thuận? |

Nếu gate fail, candidate ở stage hiện tại. Không sửa file đã publish rồi chạy lại promotion; sửa source, build candidate mới và chạy lại toàn bộ gate.

## 7. Khi deployment gặp lỗi: quy trình quyết định

### 7.1. Dừng rollout trước khi thay release

Khi deployment phát hiện lỗi:
1. Dừng rollout/canary mở rộng.
2. Giữ logs, deployment manifest và artifact digest đang chạy.
3. Ghi release/version, environment, region/cluster và thời điểm.
4. Phân loại lỗi thuộc artifact, config, environment, infrastructure hay data.
5. Đánh giá blast radius và quyết định rollback hay forward-fix.

Đừng để controller tiếp tục thay thế instance nếu chưa hiểu lỗi. Với Kubernetes, có thể pause rollout hoặc giữ traffic ở phiên bản ổn định theo deployment strategy.

### 7.2. Decision matrix

| Tình huống | Hướng xử lý |
|---|---|
| Sai environment variable/secret, artifact đúng | Sửa config/secret và redeploy cùng digest |
| Ingress/TLS/network sai | Sửa routing/trust/firewall, giữ artifact |
| Capacity/resource limit không phù hợp | Điều chỉnh resource/autoscaling, rollout có kiểm soát |
| Artifact có defect ảnh hưởng production | Rollback về release digest/version trước đó hoặc forward-fix thành release mới |
| Database migration chưa hoàn tất | Theo migration recovery/compatibility plan; không chỉ rollback binary |
| Artifact checksum không khớp | Dừng deploy, cô lập, điều tra integrity; không tiếp tục |
| Image tag trỏ nhầm digest | Pin digest đúng và điều tra tag mutation |
| Release candidate chưa phê duyệt | Chặn promotion, giữ ở staging |

## 8. Rollback: quay về release đã biết tốt

Rollback là đưa deployment về artifact/version/digest đã được xác minh trước đó. Đây không phải việc chỉnh sửa release hiện tại để trở thành bản cũ.

Ví dụ:

~~~text
Current deployment:
  payment-api:4.8.2
  digest: sha256:BAD_OR_FAILED_DIGEST

Known-good release:
  payment-api:4.8.1
  digest: sha256:KNOWN_GOOD_DIGEST
~~~

Quy trình:
1. Xác định release ổn định gần nhất và digest đã ghi nhận.
2. Xác minh artifact cũ vẫn có trong Nexus và consumer có quyền tải.
3. Đảm bảo cấu hình/runtime tương thích với release cũ.
4. Kiểm tra database/schema compatibility.
5. Deploy lại đúng version/digest cũ.
6. Chạy health check và smoke tests.
7. Chuyển traffic dần theo rollback strategy.
8. Lưu rollback event, nguyên nhân, người phê duyệt và kết quả.

Với Docker, deploy bằng digest thay tag nếu cần pin chính xác:

~~~text
registry.example.org/team-a/payment-api@sha256:KNOWN_GOOD_DIGEST
~~~

Với Maven/npm/Raw, chọn đúng version/path đã phát hành và xác minh checksum trước khi sử dụng.

### 8.1. Rollback không phải lúc nào cũng an toàn

Rollback application binary có thể không đảo ngược:
- Database migration đã xóa/đổi dữ liệu.
- Message/event đã phát ra theo schema mới.
- File đã ghi vào storage theo format mới.
- External API hoặc side effect đã xảy ra.
- User session/cache đã chứa state mới.

Sử dụng migration tương thích ngược (expand/contract), backup/restore data theo kế hoạch và rollback procedure đã diễn tập. Nếu không thể rollback schema, có thể cần forward-fix thay vì quay về binary cũ.

## 9. Forward-fix và hotfix

Khi defect nằm trong source/artifact và rollback không giải quyết được hoặc có ràng buộc dữ liệu, tạo release mới:

1. Sửa source code.
2. Tăng version hoặc release identifier theo policy.
3. Build từ commit mới.
4. Tạo artifact mới và digest mới.
5. Sinh lại SBOM, provenance và signature.
6. Scan/test và chạy release gate.
7. Publish vào incoming/staging.
8. Promote sau approval.
9. Deploy theo canary/rolling strategy.
10. Giám sát sau phát hành.

Ví dụ:

~~~text
4.8.1  -> release đã biết tốt
4.8.2  -> release lỗi, giữ nguyên artifact
4.8.3  -> hotfix mới, build từ commit mới
~~~

Không publish hotfix bytes dưới version 4.8.2 chỉ vì muốn giữ version string. Nếu ecosystem có cơ chế metadata/alias/manifest riêng, vẫn phải giữ identity thực và digest rõ ràng.

## 10. Sửa deployment configuration mà giữ nguyên artifact

Khi lỗi do môi trường, artifact có thể được deploy lại với cùng digest sau khi sửa cấu hình:

~~~yaml
deployment:
  image: "registry.example.org/team-a/payment-api@sha256:VERIFIED_DIGEST"
  replicas: 4
  environment:
    LOG_LEVEL: "info"
    DB_HOST: "payments-db.internal"
    FEATURE_NEW_CHECKOUT: "false"
~~~

Ví dụ trên minh họa deployment configuration. Không nhúng password/token vào YAML lưu trong source control; secret tham chiếu từ secret manager/platform.

Khi thay config:
- Lưu config version/revision.
- Review thay đổi và người approve.
- Giữ artifact digest không đổi.
- Triển khai lại cùng digest.
- Ghi deployment ID và config checksum/version.
- Theo dõi health metrics và rollback config nếu cần.

Điều này giúp phân biệt rõ “cùng release, config khác” với “release artifact mới”.

## 11. Tách quyền phát hành và quyền triển khai

Không nên để deployment workload có quyền thay đổi nội dung release.

| Identity | Quyền gợi ý |
|---|---|
| Build publisher | Add/edit trong incoming/snapshot hosted repository |
| Release promoter | Move/promote theo workflow và scope được duyệt |
| Production deployer | Read/pull từ release repository/group |
| Incident operator | Read evidence, có quyền block/rollback theo quy trình |
| Repository admin | Cấu hình repository/privilege; không dùng trong pipeline thường |

Production deployer không cần quyền upload/redeploy. Publisher không nhất thiết cần quyền xóa release. Tách identity giúp phát hiện ai đã tạo artifact, ai phê duyệt và ai triển khai.

Nếu deployment pipeline chỉ có read/pull, lỗi rollout sẽ không thể vô tình sửa bytes trong Nexus. Đây là một kiểm soát quan trọng để bảo vệ release immutability.

## 12. Release manifest và deployment record

Giữ hai record riêng nhưng có liên kết.

### 12.1. Release manifest

~~~yaml
release:
  application: "payment-api"
  version: "4.8.1"
  sourceCommit: "FULL_COMMIT_SHA"
  buildRun: "84271"
  nexusRepository: "maven-releases"
  coordinates:
    groupId: "com.acme.payments"
    artifactId: "payment-api"
    version: "4.8.1"
  artifacts:
    - name: "payment-api-4.8.1.jar"
      sha256: "ACTUAL_SHA256"
    - name: "payment-api-4.8.1.pom"
      sha256: "ACTUAL_SHA256"
  sbom: "evidence/payment-api-4.8.1/sbom.json"
  provenance: "evidence/payment-api-4.8.1/attestation.json"
  approval: "CHG-2026-00421"
~~~

### 12.2. Deployment record

~~~yaml
deployment:
  id: "prod-vn-2026-1130-01"
  application: "payment-api"
  environment: "production"
  releaseVersion: "4.8.1"
  artifactDigest: "ACTUAL_DIGEST"
  configRevision: "payments-prod-119"
  deployedAt: "2026-11-30T10:35:00+07:00"
  deployedBy: "release-deployer"
  result: "healthy"
~~~

Deployment record còn cần:
- Cluster/region/namespace hoặc host group.
- Replica count/traffic weight.
- Health check và smoke test result.
- Change/approval ID.
- Rollback target.
- Incident reference nếu deployment thất bại.

Release manifest mô tả artifact được phát hành. Deployment record mô tả artifact đó được triển khai ở đâu và với cấu hình nào.

## 13. Tagging, metadata và truy vết vòng đời

Nexus tagging cho phép nhóm component và lưu metadata bổ sung. Một tag có thể đại diện build hoặc release candidate; attributes có thể lưu:
- Source commit.
- CI build/run ID.
- Build URL.
- SBOM và scan report URL.
- Approval/change ticket.
- Release owner.
- Created timestamp hoặc provenance reference.

Ví dụ:

~~~json
{
  "sourceCommit": "FULL_COMMIT_SHA",
  "buildRun": "84271",
  "releaseVersion": "4.8.1",
  "approval": "CHG-2026-00421",
  "sbom": "https://evidence.example.org/payment-api/4.8.1/sbom.json"
}
~~~

Dùng tag naming convention ngắn và tránh trùng. Tag/metadata không phải content permission; không dùng metadata để thay thế RBAC hoặc Content Selector. Bảo vệ quyền sửa/xóa tag và lưu release manifest ở hệ thống evidence có retention phù hợp.

## 14. Cleanup mà không xóa release đang được dùng

Nexus Cleanup Policies kiểm soát dung lượng bằng cách xóa component phù hợp tiêu chí. Với release lifecycle, áp dụng retention khác nhau:

| Repository/stage | Retention gợi ý |
|---|---|
| Snapshot/dev | Ngắn, dọn build cũ thường xuyên |
| Incoming/failed candidate | Giữ đủ lâu để điều tra và phục hồi, rồi cleanup |
| UAT | Giữ candidate đang kiểm thử và release gần đây |
| Production releases | Theo chính sách support, rollback và audit |
| Proxy cache | Theo cache policy và khả năng tải lại upstream |
| Evidence/SBOM/signature | Theo retention compliance/security |

Không đặt cleanup policy production chỉ dựa vào tuổi component. Xác định:
- Release nào còn đang deploy ở bất kỳ môi trường nào.
- Release nào cần để rollback.
- Release nào đang được customer/partner dùng.
- Release nào thuộc hold/legal/audit.
- Artifact nào còn được tham chiếu trong manifest hoặc deployment record.

Dùng lifecycle inventory để tránh xóa release mà deployment vẫn cần. Test cleanup ở repository lab, kiểm tra preview/criteria và ghi rõ excluded artifacts.

### 14.1. Tag cleanup

Nexus có task dọn tag cũ/không dùng. Trước khi xóa:
- Xác nhận tag không còn được promotion pipeline hoặc audit query dùng.
- Export/giữ release metadata cần thiết.
- Không xóa tag duy nhất chứa mapping tới CI run nếu chưa có bản lưu khác.
- Dùng naming convention giúp nhận diện build/tag cũ.

Cleanup tag không đồng nghĩa xóa component; hai lifecycle phải được quản lý riêng.

## 15. Troubleshooting các lỗi release/deployment

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Publish cùng version bị từ chối | Disable redeploy | Kiểm tra artifact hiện có; dùng version mới nếu bytes cần sửa |
| Release cùng version nhưng hash khác | Identity conflict hoặc overwrite trước đó | Dừng, giữ evidence và xác minh provenance |
| UAT pass nhưng production fail | Config/environment/data drift | So config, secret, route và runtime |
| Rollback tải không được artifact cũ | Cleanup/repository/group access | Kiểm tra retention, group membership và read permission |
| Docker tag trỏ digest mới | Tag mutable hoặc bị push lại | Pin digest, đối chiếu release manifest |
| Promotion không tìm thấy tag | Tag naming/scope sai hoặc component thiếu tag | Query tag/build metadata trước move |
| Promotion lỗi version policy | Snapshot/release policy không tương thích | Thiết kế stage cùng version policy |
| Docker staging move lỗi | Repository là writable member của Docker group | Điều chỉnh topology theo giới hạn Staging |
| Rollback binary nhưng app vẫn lỗi | Database/data migration không tương thích | Theo migration recovery plan hoặc forward-fix |
| Hotfix bị nhầm với release cũ | Dùng lại version/path | Tăng version/identity và sinh manifest mới |
| Cleanup xóa rollback target | Retention thiếu inventory | Khôi phục backup hoặc cập nhật retention và kiểm thử |
| Deployment dùng artifact không xác định | Deploy bằng mutable tag/version không pin digest | Pin immutable identity và reconcile |

### 15.1. Quy trình điều tra

1. Ghi release version, artifact coordinates/path/digest và deployment ID.
2. Xác minh bytes trong Nexus với release manifest.
3. Xác định endpoint consumer đã tải artifact.
4. Thu logs, health checks, config revision và environment diff.
5. Kiểm tra database migration, external dependency và traffic routing.
6. Quyết định config correction, rollback hay forward-fix.
7. Với rollback, xác minh artifact cũ còn tồn tại và digest khớp.
8. Với forward-fix, phát hành version mới qua đầy đủ gate.
9. Cập nhật deployment record, incident và release metadata.
10. Review retention/permissions để đảm bảo không ai overwrite hoặc cleanup nhầm.

## 16. Bài thực hành: xử lý lỗi deployment mà không sửa release

### Bài A — Hosted repository không cho redeploy

1. Tạo một release artifact lab version 1.0.0.
2. Cấu hình Disable redeploy.
3. Upload artifact và ghi SHA-256.
4. Thử upload lại cùng identity với bytes khác.
5. Xác nhận Nexus từ chối redeploy.
6. Phát hành version 1.0.1 cho bản sửa.
7. So sánh manifest/digest hai version.

**Kết quả:** version 1.0.0 giữ nguyên bytes; sửa lỗi tạo release 1.0.1.

### Bài B — Rollback deployment

1. Publish release 1.0.0 và 1.0.1 vào lab.
2. Deploy 1.0.0 và lưu digest/config revision.
3. Deploy 1.0.1 rồi mô phỏng lỗi.
4. Dừng rollout.
5. Redeploy 1.0.0 bằng cùng digest.
6. Chạy smoke test/health check.
7. Ghi rollback event và nguyên nhân.

**Kết quả:** rollback chỉ đổi deployment target; Nexus artifacts không bị sửa.

### Bài C — Sửa lỗi cấu hình

1. Deploy artifact đúng digest với DB endpoint sai.
2. Xác nhận lỗi kết nối.
3. Sửa config trong secret/config store.
4. Redeploy cùng digest.
5. Chứng minh artifact checksum không đổi.
6. Ghi config revision mới.

**Kết quả:** một release có thể được triển khai lại với cấu hình đã sửa mà không cần thay bytes.

### Bài D — Staging và promotion

1. Upload candidate vào incoming hosted.
2. Gắn build tag có run ID.
3. Kiểm tra checksum, SBOM và policy.
4. Move/promote sang UAT.
5. Chạy test và approval.
6. Move/promote sang releases.
7. Kiểm tra consumer group resolve đúng.
8. Thử query tag và deployment record.

**Kết quả:** release được chuyển stage có traceability và chỉ consumer production mới thấy bản đã duyệt.

### Bài E — Database migration và rollback

1. Xây dựng migration tương thích ngược trong lab.
2. Deploy release mới với migration expand.
3. Mô phỏng lỗi application.
4. Đánh giá có thể rollback binary mà không rollback schema không.
5. Nếu không, thực hiện forward-fix hoặc recovery plan đã định.
6. Ghi rõ data state và release identity.

**Kết quả:** phân biệt rollback application với rollback dữ liệu/schema.

### Tiêu chí PASS

| Tiêu chí | PASS khi... |
|---|---|
| Immutability | Cùng release identity không bị ghi đè |
| Deployment policy | Disable redeploy được kiểm chứng |
| Release identity | Version, commit và digest truy vết được |
| Staging | Candidate chỉ qua stage sau gate |
| Promotion | Chỉ build được duyệt mới vào releases |
| Rollback | Quay về digest/version đã biết tốt |
| Config correction | Có thể sửa config mà không thay artifact |
| Forward-fix | Bản sửa có release identity mới |
| Data safety | Database migration có recovery plan |
| Retention | Rollback target không bị cleanup sớm |

## 17. Câu hỏi tự kiểm tra

1. **Vì sao không sửa artifact đã phát hành để xử lý deployment lỗi?** Vì cùng release identity sẽ đại diện cho bytes khác nhau, làm mất traceability và integrity.
2. **Disable redeploy làm gì?** Chặn deploy lại cùng component identity trong hosted repository.
3. **Allow redeploy có phù hợp release repository không?** Thường không; chỉ dùng khi có use case mutable được kiểm soát.
4. **Rollback release nghĩa là gì?** Triển khai lại version/digest đã biết tốt.
5. **Forward-fix nghĩa là gì?** Build và phát hành artifact mới để sửa defect.
6. **Sửa config có cần build artifact mới không?** Không nếu bytes artifact đúng và lỗi thực sự nằm ở config.
7. **Staging dùng building blocks nào?** Hosted repositories, component tags và REST endpoints.
8. **Staging có tạo bản copy mỗi lần promotion không?** Tài liệu mô tả move giữa hosted stages, không duplicate artifact.
9. **Có move snapshot sang release repository được không?** Không; Staging chỉ chuyển giữa repositories cùng version policy.
10. **Mọi Docker hosted đều staging-move được không?** Không nếu là writable member của Docker group theo giới hạn tài liệu.
11. **Tag có phải permission boundary không?** Không; tag là metadata để nhóm/truy vết component.
12. **Vì sao cần pin Docker digest?** Tag có thể thay đổi; digest xác định manifest bytes.
13. **Rollback binary có luôn rollback database không?** Không; schema/data cần migration plan riêng.
14. **Nên cleanup release theo tuổi đơn thuần không?** Không; phải xét deployment, rollback, customer và audit retention.
15. **Ai nên có quyền deploy production?** Deployment identity có read/pull; không cần quyền upload/redeploy release.

## Tài liệu tham khảo chính thức

- [Sonatype – Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Disable redeploy, Allow redeploy và Read-only.
- [Sonatype – Staging](https://help.sonatype.com/en/staging.html): lifecycle, entitlement, formats và giới hạn promotion.
- [Sonatype – Staging Concepts](https://help.sonatype.com/en/staging-concepts.html): hosted stages, tag/build, move và cleanup.
- [Sonatype – Component Lifecycle Best Practices](https://help.sonatype.com/en/component-lifecycle-best-practices.html): staging, tagging, metadata và cleanup tags.
- [Sonatype – Automation](https://help.sonatype.com/en/automation.html): Staging API và Tagging API cho CI/CD.
- [Sonatype – Upgrading Staging](https://help.sonatype.com/en/upgrading-staging.html): build tags, REST move/delete và lifecycle.
- [Sonatype – Nexus Repository Maven Plugin](https://help.sonatype.com/en/nexus-repository-maven-plugin.html): staging deploy/delete theo tag và cảnh báo phạm vi delete.
- [Sonatype – Administration Best Practices](https://help.sonatype.com/en/administration-best-practices.html): cleanup, retention và vận hành repository.

*Version, repository, coordinates, digest, policy và deployment trong ví dụ là minh họa. Staging phụ thuộc entitlement/license và giới hạn format/topology; xác minh version/API của instance trước khi áp dụng. Bài học tập trung vào quản lý release identity và deployment recovery; phải diễn tập rollback cùng database/data migration trước khi sử dụng production.*
