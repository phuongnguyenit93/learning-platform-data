# Quản lý cập nhật, bản vá và ngừng dùng thành phần có rủi ro

## 1. Thành phần đã được duyệt hôm qua có thể trở thành rủi ro hôm nay

Một plugin `catalog-enricher` đang chạy trong Internal Developer Platform (IDP) để đồng bộ owner và metadata của service. Phiên bản hiện tại đã được ký, có provenance, SBOM và đã qua admission. Vài ngày sau, nhà cung cấp công bố lỗ hổng nghiêm trọng trong một dependency bắc cầu của plugin. Một advisory khác cho biết phiên bản plugin cũ không còn được hỗ trợ. Cùng lúc, bản vá mới thay đổi cách xử lý API và yêu cầu quyền ghi catalog rộng hơn.

Platform team phải trả lời nhiều câu hỏi cùng lúc: plugin có thực sự bị ảnh hưởng không? Nó đang chạy ở đâu? Có service nào đã nhận output từ plugin? Bản vá nào khắc phục? Bản mới có tương thích không? Có cần tạm dừng plugin ngay không? Nếu rollback, phiên bản cũ có còn an toàn? Khi nào phải ngừng cho cài mới và khi nào phải gỡ khỏi runtime?

Đây là một vòng đời liên tục, không phải một lần scan khi cài đặt. **Quản lý cập nhật, bản vá và ngừng dùng thành phần có rủi ro** đòi hỏi inventory chính xác, đánh giá rủi ro theo bối cảnh, quy trình thay đổi có kiểm soát và khả năng thu hồi khi không còn mức tin cậy chấp nhận được.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được xây dựng như **một sản phẩm nội bộ** giúp developer tự tạo service, cấp tài nguyên và triển khai qua những *golden paths*. Nền tảng có service catalog, template, self-service API, guardrail, vận hành và đo trải nghiệm developer. Các template, plugin, action, base image, provider, module IaC và integration đều có thể ảnh hưởng tới nhiều đội. Vì thế, quản lý vòng đời thành phần là năng lực sản phẩm của IDP: developer cần biết thành phần nào được khuyến nghị, phiên bản nào được hỗ trợ, bản vá nào cần áp dụng và cách chuyển đổi khi một thành phần bị deprecate.

**Nguyên tắc trung tâm:** mọi quyết định cập nhật hoặc ngừng dùng phải gắn với **định danh thành phần và phiên bản bất biến, mức ảnh hưởng thực tế, phạm vi triển khai, chủ sở hữu, thời hạn xử lý và bằng chứng sau thay đổi**. Không thể quản lý rủi ro bằng cách chỉ nhìn tên package hoặc một con số CVSS.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Xây inventory component và lineage từ source/dependency tới artifact, installation và service consumer.
2. Tiếp nhận advisory, CVE, vendor notice, malware signal và thay đổi trust policy.
3. Ưu tiên xử lý theo exploitability, exposure, privilege, data, reachability và business impact.
4. Thiết lập remediation deadline, patch policy và exception có thời hạn.
5. Tự động hóa update PR, rebuild, verify evidence và staged rollout.
6. Quản lý compatibility, migration, rollback và trạng thái unknown.
7. Thiết kế deprecation, end-of-support, disable, revoke và removal.
8. Đo tuổi tồn đọng, remediation latency, coverage và trải nghiệm developer.

## 2. Phạm vi thành phần cần quản lý

"Thành phần" rộng hơn một thư viện trực tiếp trong source code. Trong IDP, một thành phần có thể chạy trong control plane, được đưa vào template, thực thi trong CI, cấp quyền cloud hoặc ảnh hưởng đến artifact được deploy.

| Loại thành phần | Ví dụ | Phạm vi ảnh hưởng |
| --- | --- | --- |
| Direct dependency | Package npm, Maven, PyPI | Ứng dụng hoặc plugin dùng trực tiếp |
| Transitive dependency | Thư viện phụ thuộc bắc cầu | Có thể nằm sâu trong dependency tree |
| Base image | OS/runtime image, build image | Nhiều service và runner |
| Build toolchain | Compiler, package manager, builder | Artifact được tạo ra |
| CI action/task | Reusable workflow, pipeline action | Mọi pipeline sử dụng action |
| IDP plugin | Backend processor, frontend extension | Portal/control plane và dữ liệu catalog |
| Service template | Skeleton, scaffolder action, hook | Repo và workflow được sinh |
| IaC module/provider | Terraform module/provider, Helm chart | Cloud resource và quyền provisioning |
| Integration/connector | Git, ticketing, observability | OAuth scopes, data flow và webhook |
| Runtime component | Sidecar, operator, agent | Cluster/service đang vận hành |
| Policy bundle | Admission rule, OPA/Rego policy | Quyết định cho nhiều workload |
| Artifact/signing tool | Signer, attestor, registry client | Tính tin cậy của release evidence |

### Phân biệt dependency và deployment instance

Một package version có thể xuất hiện trong nhiều nơi:

- Nằm trong dependency tree của plugin.
- Được copy vào bundle đã build.
- Được đóng trong OCI image.
- Có trong runner image nhưng không có trong ứng dụng.
- Được cài trong một IDP instance production.
- Chỉ tồn tại trong template và sẽ được sinh vào service mới.

Một advisory ảnh hưởng package không tự cho biết **có instance đang chạy vulnerable code hay không**. Cần inventory và lineage để nối component với artifact và deployment thực tế.

## 3. Component inventory là nền tảng của mọi quyết định

Khi nhận cảnh báo, câu hỏi đầu tiên là "chúng ta đang dùng nó ở đâu?". Nếu catalog chỉ lưu tên/version hiển thị, platform team có thể bỏ sót package đã vendor, image digest cũ hoặc plugin đã cài ở một environment khác.

### Trường dữ liệu tối thiểu

| Nhóm | Trường nên có |
| --- | --- |
| Identity | Component ID, ecosystem/type, namespace, version |
| Immutable identity | Package digest, OCI digest, source commit hoặc content hash |
| Publisher | Publisher identity, registry/source, signer |
| Ownership | Maintainer/team, support contact, criticality |
| Build lineage | Source revision, build workflow, builder identity |
| Dependencies | Direct/transitive dependency graph, lockfile/SBOM reference |
| Evidence | SBOM, provenance, signature, scan results, VEX |
| Deployment | Artifact digest, installation ID, environment, cluster/tenant |
| Runtime | Loaded version, process/image identity, last observed time |
| Consumer | Plugin/template/service/pipeline nào sử dụng |
| Lifecycle | Supported/deprecated/EOL/revoked/disabled |
| Policy | Risk tier, allowed environments, update channel |
| Operations | Last update, last assessment, exception expiry |

### Mẫu inventory minh họa

~~~yaml
apiVersion: idp.example.internal/v1
kind: ComponentInventoryRecord
metadata:
  componentId: idp-plugin.catalog-enricher
spec:
  ecosystem: internal-plugin
  version: "2.4.1"
  digest: "sha256:REPLACE_WITH_REAL_DIGEST"
  publisher: platform-catalog-team
  owner: team-platform
  sourceRevision: "git:REPLACE_WITH_COMMIT"
  evidence:
    sbomRef: "evidence://sbom/catalog-enricher-241"
    provenanceRef: "evidence://provenance/catalog-enricher-241"
  deployments:
    - instance: idp-primary
      environment: production
      digest: "sha256:REPLACE_WITH_REAL_DIGEST"
      state: active
  lifecycle:
    status: supported
    supportUntil: "2027-06-30"
~~~

Đây là schema giả định. Digest, commit và evidence URI là placeholder. Hệ thống thật cần canonical component ID, nguồn inventory đáng tin và cơ chế cập nhật trạng thái runtime.

### Inventory phải phản ánh thực tế

Catalog entry mô tả điều được khai báo; runtime inventory mô tả điều thực sự đang chạy. Hai nguồn có thể lệch nhau do deployment chưa reconcile, cache, manual change hoặc agent offline. Hãy lưu **last observed time và confidence**, đồng thời phân biệt `desiredVersion` với `observedVersion`.

## 4. SBOM, dependency graph và lineage giúp tìm phạm vi ảnh hưởng

SBOM là đầu vào quan trọng nhưng không tự trả lời toàn bộ câu hỏi remediation. Cần nối nó với digest và nơi triển khai.

### Luồng lineage

~~~mermaid
flowchart TD
    Source["Source repository + lockfiles"] --> Build["Build workflow / builder"]
    Build --> SBOM["SBOM + provenance"]
    Build --> Artifact["Artifact digest"]
    SBOM --> Evidence["Evidence bound to digest"]
    Artifact --> Evidence
    Evidence --> Release["Release record"]
    Release --> Install["Installed component / service"]
    Install --> Runtime["Observed runtime inventory"]
    Advisory["CVE / vendor advisory / malware signal"] --> Match["Component matching"]
    Match --> Impact["Affected artifact + deployment query"]
    Runtime --> Impact
    Impact --> Owner["Owner + remediation operation"]
~~~

### Những điều cần nối

- Package URL/PURL, ecosystem, namespace và version.
- Hash/digest của package hoặc artifact.
- Dependency path và phiên bản lockfile.
- SBOM subject phải khớp artifact đang dùng.
- Image index/manifest digest và platform architecture nếu là OCI.
- Template version tới generated repository/commit.
- Plugin version tới installation ID và IDP instance.
- Base image tới image/service đã build từ nó.
- Build toolchain tới artifacts do builder tạo ra.
- Runtime observed digest tới deployment record.

### Giới hạn của SBOM

- SBOM có thể thiếu package do scanner/parser không nhận diện được.
- Version có thể được khai báo nhưng không nằm trong final artifact.
- Package có thể bị vendored hoặc đổi tên.
- Runtime tải module động sau khi build.
- Image multi-architecture có index và child manifests khác nhau.
- Một package có CVE nhưng code path vulnerable không được sử dụng.
- SBOM cũ không phản ánh artifact mới.

Vì vậy cần ghi **coverage, generation time, tool/version và subject digest**. Khi SBOM thiếu hoặc không khớp, trạng thái là `UNKNOWN`/`INCOMPLETE`, không tự coi là không bị ảnh hưởng.

## 5. Nguồn tín hiệu rủi ro: không chỉ CVE

Thành phần có thể cần cập nhật hoặc ngừng dùng vì nhiều lý do khác nhau.

| Tín hiệu | Ví dụ | Hành động ban đầu |
| --- | --- | --- |
| Security advisory | CVE trong dependency | Match version/range và xác định exposure |
| Exploited vulnerability | Có bằng chứng khai thác thực tế | Ưu tiên containment/remediation |
| Vendor security notice | Lỗ hổng hoặc workaround từ maintainer | Xác minh affected/fixed releases |
| Malware/compromise | Package bị chiếm quyền phát hành | Cô lập, revoke, điều tra lineage |
| Signing key compromise | Signer hoặc trust root bị lộ | Revoke trust, xác định artifacts ký bằng key |
| End of support | Runtime/package hết hỗ trợ | Lập kế hoạch nâng cấp/thay thế |
| Breaking API change | Provider/plugin API bỏ endpoint | Compatibility migration |
| Policy change | Crypto algorithm hoặc license không còn được chấp nhận | Reassess và chuyển đổi |
| Operational defect | Memory leak, data corruption, outage | Upgrade/rollback theo incident |
| Maintainer abandonment | Không có release/security response | Đánh giá fork/thay thế/deprecate |
| Dependency removal | Registry/package bị gỡ | Tìm nguồn thay thế và bảo toàn reproducibility |
| Internal risk discovery | Component có quyền rộng hơn mục đích | Giảm quyền hoặc ngừng dùng |

### Nguồn tín hiệu có thể kết hợp

- Vendor/security advisories và ecosystem databases.
- OS/package distribution security feeds.
- Registry notifications và malware detection.
- Internal SCA/container/IaC scanners.
- SBOM/VEX và vulnerability management platform.
- Runtime telemetry, EDR, admission/runtime detections.
- Maintainer release notes, support policy và deprecation notices.
- Internal incident reports, threat intelligence và trust-root changes.

Không phải mọi nguồn đều có độ tin cậy như nhau. Lưu source, timestamp, confidence và evidence reference để reviewer hiểu quyết định dựa trên điều gì.

## 6. Chuẩn hóa advisory trước khi mở remediation

Một CVE/advisory có thể được phát hiện bởi nhiều công cụ, dùng nhiều tên package và cập nhật qua nhiều revision. Nếu mỗi scanner tạo một ticket riêng, team có thể xử lý trùng hoặc không biết thông tin mới hơn.

### Advisory record nên lưu

- Canonical advisory ID và aliases.
- Component/package identity và affected version ranges.
- Fixed version hoặc mitigation/workaround.
- Severity và scoring source/version.
- Exploit status/evidence, known exploitation flag nếu có.
- Attack vector, prerequisites và impact.
- Publication/modified timestamp.
- Affected ecosystems/platforms.
- Vendor support statement.
- VEX status nếu có và lý do.
- Internal triage state, owner và next review time.

### Quy trình normalize

1. Nhận advisory từ feed/scanner/vendor.
2. Chuẩn hóa package identity/PURL và aliases.
3. Gộp records trùng theo advisory/component identity.
4. Giữ lịch sử thay đổi, không overwrite mất phiên bản cũ.
5. Xác minh affected range/fixed release từ nguồn đáng tin.
6. Liên kết với SBOM, image/package digest và deployment inventory.
7. Đánh giá exposure/reachability và business context.
8. Mở remediation item theo owner/capability.
9. Reassess khi advisory hoặc inventory thay đổi.

**Một advisory record không phải một ticket remediation cho mỗi service một cách máy móc.** Có thể một bản vá nền tảng xử lý nhiều consumers; cũng có thể cùng package version nhưng cách sử dụng khác nhau dẫn tới risk khác.

## 7. Affected, reachable, exploitable và exposed là các trạng thái khác nhau

Không nên đồng nhất "scanner tìm thấy CVE" với "service chắc chắn bị compromise". Cũng không nên dùng "chưa thấy exploit" để bỏ qua một lỗ hổng có blast radius lớn.

| Khái niệm | Câu hỏi |
| --- | --- |
| **Present** | Package/version có tồn tại trong artifact hoặc runtime không? |
| **Affected** | Version/configuration có nằm trong phạm vi bị ảnh hưởng không? |
| **Reachable** | Thành phần vulnerable có thể được gọi trong ứng dụng/runtime không? |
| **Exploitable** | Điều kiện khai thác có thể xảy ra trong context này không? |
| **Exposed** | Attack surface có thể tiếp cận từ attacker/tenant/network nào? |
| **Impacted** | Dữ liệu, tài nguyên, service hoặc trust boundary nào có thể bị ảnh hưởng? |
| **Remediated** | Fixed artifact đã được triển khai và xác minh chưa? |

### Ví dụ

Một package parser có CVE nhưng chỉ được dùng trong một build-time test tool đã bị loại khỏi runtime image. Nó vẫn có thể cần update trong build environment, nhưng mức ưu tiên khác với parser chạy trong API public có quyền đọc dữ liệu nhạy cảm.

Ngược lại, một plugin chỉ chạy nội bộ nhưng có quyền sửa catalog toàn platform có thể có blast radius cao dù endpoint không public. **Reachability không chỉ là network exposure; còn là khả năng gọi qua workflow, event hoặc user action.**

## 8. Ưu tiên remediation theo rủi ro thực tế

CVSS là một tín hiệu severity hữu ích, nhưng không phải thứ tự công việc hoàn chỉnh. Ưu tiên nên kết hợp exploitability, exposure, privilege, data, blast radius và khả năng khắc phục.

### Một mô hình phân loại

| Mức | Ví dụ điều kiện | Hướng xử lý |
| --- | --- | --- |
| **Critical / Emergency** | Đang bị khai thác, compromise signer/package, remote unauthenticated path tới quyền cao | Contain ngay, revoke/disable nếu cần, hotfix |
| **High** | Affected component exposed, privilege/data impact lớn, exploit dễ | Remediate nhanh theo SLA ngắn |
| **Medium** | Có affected component nhưng exposure/reachability hạn chế hoặc cần điều kiện cụ thể | Lên lịch patch và theo dõi |
| **Low** | Tác động thấp, không reachable trong deployment hiện tại, workaround hiệu quả | Đưa vào maintenance cycle, reassess |
| **Unknown** | Thiếu SBOM, digest hoặc version mapping | Tăng khả năng quan sát và điều tra; không giả định safe |

Đây là khung tham khảo, tổ chức phải định nghĩa threshold, SLA và escalation theo threat model.

### Các yếu tố nên chấm xét

- Exploit có đang được khai thác không?
- Attack vector remote/local, authenticated/unauthenticated?
- Component có public entry point hoặc webhook không?
- Component có quyền đọc secret, ghi catalog, deploy hoặc IAM không?
- Dữ liệu nào có thể truy cập?
- Có tenant boundaries hay shared control plane?
- Có mitigation thực sự được enforce không?
- Có fixed version, workaround hoặc safe replacement không?
- Update có breaking change hoặc migration risk không?
- Có nhiều service/runner phụ thuộc cùng component không?

### Không dùng điểm tổng che mất điều kiện bắt buộc

Một component bị xác nhận compromise có thể cần revoke ngay dù tổng score thấp do một công cụ tính. Policy nên có **override conditions** như signer compromise, malware confirmed, active exploitation hoặc credential exfiltration.

## 9. Tính deadline remediation và thời gian xử lý

Một chính sách hữu ích quy định thời gian từ lúc tín hiệu được xác minh tới khi remediation được hoàn tất, theo mức rủi ro.

### Ví dụ SLA minh họa

| Risk tier | Acknowledge/triage | Mitigation target | Fixed deployment target |
| --- | --- | --- | --- |
| Critical | Trong giờ trực/on-call | Ngay khi xác nhận; containment ưu tiên | Theo emergency change path, sớm nhất có thể |
| High | Trong 1 ngày làm việc | 1-2 ngày nếu cần giảm exposure | Trong 7 ngày hoặc theo policy nội bộ |
| Medium | Trong 5 ngày làm việc | Khi có workaround phù hợp | Trong 30 ngày hoặc maintenance window |
| Low | Trong chu kỳ review | Theo kế hoạch | Trong 90 ngày hoặc lifecycle target |
| Unknown | Xác minh ngay theo criticality | Thu thập evidence | Không đóng chỉ vì thiếu dữ liệu |

Các con số chỉ là ví dụ để thiết kế policy; cần điều chỉnh theo ngành, quy định, khả năng release và mức criticality. **Triage, mitigation và fixed deployment là ba mốc khác nhau.**

### Đo thời gian bằng timestamp rõ ràng

- `detectedAt`: hệ thống nhận tín hiệu.
- `validatedAt`: xác minh affected status.
- `acknowledgedAt`: owner nhận xử lý.
- `mitigatedAt`: exposure giảm theo biện pháp được xác minh.
- `fixedReleasedAt`: bản vá đã phát hành.
- `fixedDeployedAt`: fixed digest đã chạy ở target.
- `verifiedAt`: kiểm tra sau triển khai đạt.
- `closedAt`: risk item được đóng với evidence.

Không dừng đồng hồ ở thời điểm tạo PR hoặc merge code. Mục tiêu cuối là **đúng bản đã được khắc phục thực sự chạy ở nơi bị ảnh hưởng**.

## 10. Quyết định: patch, upgrade, mitigate, replace hay disable?

Không phải lúc nào cũng có bản vá một dòng. Một thành phần có thể cần nâng major, thay package, giảm quyền hoặc ngừng dùng.

| Lựa chọn | Khi phù hợp | Điều phải xác minh |
| --- | --- | --- |
| **Patch** | Có fixed release tương thích | Fixed version, digest, regression |
| **Upgrade** | Cần nâng minor/major để được hỗ trợ | Breaking changes, migration, API compatibility |
| **Mitigate** | Chưa có bản vá hoặc không thể deploy ngay | Biện pháp có thật sự loại bỏ exploit path không |
| **Replace** | Component bỏ bảo trì hoặc rủi ro không chấp nhận được | Replacement, data migration, ownership |
| **Fork/maintain** | Có lý do đặc biệt và đủ năng lực | Maintainer, security response, build/release burden |
| **Disable** | Tính năng có thể tạm dừng an toàn | Consumer impact, fallback, residual side effects |
| **Revoke/remove** | Publisher/artifact bị compromise hoặc trust bị thu hồi | Runtime cleanup, token revoke, lineage/incident |

### Decision record

Mỗi lựa chọn nên có owner, rationale, evidence, affected scope, deadline, residual risk và review date. Nếu chọn mitigation thay vì patch, phải ghi rõ **điều kiện nào được ngăn**, kiểm thử chứng minh ra sao và khi nào mitigation hết hiệu lực.

## 11. Phân biệt version, digest và channel khi cập nhật

Một version string như `2.4.1` hữu ích cho con người, nhưng không đủ định danh artifact thực thi. Tag registry có thể bị di chuyển hoặc cùng version được publish lại trái contract.

### Quy tắc nhận diện

- Version biểu diễn release semantics và compatibility.
- Digest định danh bytes cụ thể.
- Publisher/signature/provenance xác định nguồn và quá trình build.
- Channel biểu thị mức ổn định như stable, preview hoặc long-term support.
- Deployment record lưu cả desired version và observed digest.
- Update approval gắn với digest/plan, không chỉ version text.

### SemVer không phải security guarantee

Patch release theo SemVer thường kỳ vọng tương thích, nhưng không chứng minh không có breaking behavior hoặc thay đổi permission. Một bản patch cũng có thể kéo dependency mới. Ngược lại, bản major mới có thể là con đường duy nhất để nhận security fix.

**Security update không được auto-approve chỉ vì tên version trông như patch.** Phải verify release evidence, dependency diff, permission delta và test contract phù hợp.

## 12. Cập nhật dependency trực tiếp và bắc cầu

Một package trực tiếp có thể được nâng bằng manifest; package bắc cầu có thể cần nâng parent dependency, override hoặc chờ maintainer release.

### Cách xử lý

1. Tìm dependency path từ SBOM/lockfile.
2. Xác định package trực tiếp nào kéo dependency vulnerable.
3. Kiểm tra fixed version và compatibility range.
4. Ưu tiên nâng parent dependency được hỗ trợ.
5. Dùng override/resolution tạm thời chỉ khi ecosystem hỗ trợ và tests chứng minh.
6. Pin exact version/integrity theo policy.
7. Regenerate lockfile bằng toolchain được quản lý.
8. Rebuild artifact từ source revision xác định.
9. Tạo SBOM mới và verify vulnerable version không còn trong output.
10. Theo dõi các consumer khác còn dùng package cũ.

### Không chỉ sửa package manifest

Một manifest yêu cầu version mới nhưng lockfile vẫn giữ bản cũ; hoặc final image vẫn copy binary cũ từ cache. Sau patch cần kiểm tra **resolved dependency tree và final artifact**, không chỉ diff source.

### Dependency override có rủi ro

Override transitive dependency có thể phá API assumptions của parent package. Ghi rõ lý do, owner, expiry và kế hoạch loại bỏ override khi parent release đã fixed.

## 13. Cập nhật base image và runtime image

Một base image có thể được dùng bởi hàng trăm service. Patch OS package trong base image không tự cập nhật image đã build trước đó.

### Luồng cập nhật

- Xác định base image digest và các image/service tiêu thụ.
- Kiểm tra vendor release, package changes và support window.
- Build base image mới với toolchain/source đã xác minh.
- Scan package inventory, config và image layers.
- Tạo provenance/SBOM mới gắn final digest.
- Chạy compatibility, startup, health, performance và security tests.
- Publish digest mới vào approved channel.
- Tạo rollout waves theo service criticality.
- Theo dõi observed runtime digest.
- Tìm và xử lý image cũ còn được deploy hoặc lưu trong registry theo retention policy.

### Multi-architecture

OCI index digest có thể trỏ tới nhiều child manifests. Inventory cần xác định runtime platform thực tế (amd64/arm64, v.v.) và scan/evidence cho đúng child image. Không kết luận mọi deployment đã được patch chỉ vì index tag đã cập nhật.

## 14. Cập nhật plugin, template và action của IDP

Một plugin/template thường có nhiều consumer hơn một service đơn lẻ.

### Plugin

- Inventory mọi IDP instance và runtime mode.
- Kiểm tra API compatibility và permission manifest delta.
- Xác minh digest/signature/provenance mới.
- Chạy contract/integration tests với host version được hỗ trợ.
- Cài staging/canary, theo dõi errors và API calls.
- Rollout theo instance/team nếu architecture hỗ trợ.
- Thu hồi token/grant cũ nếu permission giảm hoặc component bị revoke.

### Template

- Tìm các service đã được sinh từ template version cũ.
- Phân biệt **template update** với **migration code đã sinh**.
- Tạo migration guide/PR generator hoặc codemod có review.
- Test generated output trên fixture mới và fixture từ version cũ.
- Không giả định sửa catalog template sẽ sửa repository đã tạo.
- Lưu lineage template digest → generated repository/commit.

### CI action/reusable workflow

- Pin action theo immutable commit/digest nếu nền tảng hỗ trợ.
- Kiểm tra effective job permissions, secrets và runner context.
- Update consumers theo inventory.
- Verify workflow execution sau rollout; merge PR không đồng nghĩa tất cả pipelines đã chạy bản mới.

## 15. Cập nhật IaC module, provider và policy bundle

IaC/provider có thể tạo tài nguyên hoặc quyền. Patch chúng cần xem **plan và side effect**, không chỉ package diff.

### Terraform/provider/module

- Pin provider/module version và source.
- Kiểm tra changelog, security fixes và migration notes.
- Isolate state/workspace theo tenant/environment.
- Chạy fmt/validate/static policy và plan.
- Review resource replacement, IAM changes, network exposure và destructive actions.
- Gắn approval với plan file/hash và state version.
- Apply trong privileged executor riêng.
- Verify actual resource state và drift sau apply.

### Policy bundle

Policy update có thể chặn một release hoặc mở rộng quyền nếu rule sai. Cần:

- Version hóa, review và sign policy bundle.
- Unit tests cho allow/deny/boundary cases.
- Shadow evaluation hoặc dry-run trước enforcement khi phù hợp.
- Canary theo resource class/environment.
- Theo dõi false deny/false allow signals.
- Có rollback policy version nhưng không khôi phục rule đã biết nguy hiểm nếu incident yêu cầu block.
- Ghi policy version trong admission/operation records.

## 16. Automated update: tạo PR tự động nhưng không tự động cấp quyền

Bot có thể theo dõi dependency và mở PR khi có bản mới. Tự động hóa giúp giảm thời gian phát hiện, nhưng không nên biến mọi update thành deployment production không review.

### Pipeline gợi ý

~~~mermaid
flowchart TD
    Feed["Advisory / registry / update feed"] --> Match["Match inventory + dependency graph"]
    Match --> Triage["Risk + ownership + deadline"]
    Triage --> Bot["Update proposal / PR"]
    Bot --> CI["Build / test / SCA / policy"]
    CI --> Evidence["New digest + SBOM + provenance"]
    Evidence --> Review["Review / approval by risk tier"]
    Review --> Stage["Staging / canary rollout"]
    Stage --> Verify["Observed digest + health + policy"]
    Verify --> Prod["Progressive production rollout"]
    Verify --> Hold["Hold / rollback / remediation"]
~~~

### Bot được phép làm gì?

- Tạo PR nâng dependency/version.
- Cập nhật lockfile bằng toolchain được pin.
- Đính kèm advisory, dependency diff và test result.
- Liên kết affected consumers và remediation deadline.
- Chạy CI và tạo evidence mới.
- Yêu cầu reviewer khi permission, API hoặc risk tier thay đổi.

### Bot không tự quyết định điều gì?

- Không tự nới permission để test pass.
- Không bỏ required checks hoặc approval.
- Không sửa policy để bypass blocker.
- Không thay source/digest sau khi evidence được tạo.
- Không deploy production nếu policy yêu cầu human approval.
- Không đóng risk item chỉ vì PR merge.

## 17. Update channel và policy theo mức ổn định

Một số component cần update nhanh; một số cần thời gian kiểm thử dài hơn. Channel giúp quản lý kỳ vọng, nhưng không phải lý do trì hoãn một lỗ hổng nghiêm trọng.

| Channel | Mục đích | Chính sách gợi ý |
| --- | --- | --- |
| Preview/experimental | Thử API hoặc component mới | Không dùng cho production; owner rõ |
| Early adopter | Nhóm consumer tự nguyện | Canary và feedback sớm |
| Stable | Mặc định cho service/team | Compatibility và security checks bắt buộc |
| Long-term support | Component có support window dài | Patch security được backport theo policy |
| Deprecated | Không khuyến nghị consumer mới | Migration deadline và thay thế |
| Blocked/revoked | Không được cài/chạy theo trust policy | Disable/revoke và incident workflow |

### Security override

Nếu một component stable có active exploitation hoặc signer compromise, channel stable không bảo vệ nó khỏi emergency block. Risk policy phải có quyền **đẩy update/disable vượt qua cadence thông thường**, với audit và incident handling.

## 18. Compatibility contract trước khi rollout

Một bản cập nhật có thể khắc phục CVE nhưng làm hỏng plugin API, template variables, database schema hoặc generated workflow.

### Compatibility dimensions

- IDP host/plugin API version.
- Runtime/language version.
- Dependency peer constraints.
- Template schema và generated file contract.
- Service catalog entity schema.
- API/CLI request/response schema.
- Provider/IaC state compatibility.
- Database migration/rollback semantics.
- Permission manifest/effective scopes.
- OS/architecture/base image.
- CI runner/toolchain.
- Integration OAuth/webhook behavior.

### Test matrix

| Test | Câu hỏi |
| --- | --- |
| Unit/contract | API và domain behavior có còn đúng? |
| Integration | Plugin kết nối đúng host/provider không? |
| Generated-output | Template sinh repo/workflow hợp lệ không? |
| Migration | Existing data/state có chuyển được không? |
| Permission regression | Scope có tăng ngoài dự kiến không? |
| Security regression | CVE/exploit path đã được loại bỏ chưa? |
| Performance | Latency/memory/throughput có suy giảm? |
| Failure/recovery | Retry, rollback và partial failure hoạt động? |
| Compatibility | Consumer version đang hỗ trợ có tiếp tục chạy? |
| Observability | Logs/metrics/health signal có còn chính xác? |

**Test pass không thay thế policy approval.** Ngược lại, approval không thay kiểm thử behavior.

## 19. Database/schema migration và cập nhật không thể rollback đơn giản

Một bản cập nhật có thể thay đổi database schema theo hướng không tương thích ngược. Nếu rollout plugin mới rồi rollback binary cũ, binary cũ có thể không đọc được schema mới.

### Expand-contract pattern

1. **Expand:** thêm field/table/index tương thích với phiên bản cũ.
2. Deploy code mới có thể đọc cả schema cũ và mới.
3. **Migrate:** backfill/transform data theo batch có kiểm soát.
4. Verify completeness và integrity.
5. Chuyển consumer sang schema mới.
6. **Contract:** chỉ xóa legacy field sau khi không còn consumer cũ.
7. Giữ backup/restore strategy đã thử nghiệm.

### Trước khi chạy migration

- Xác định data owner và maintenance window.
- Plan lock/impact/space/time.
- Backup/restore verification.
- Idempotency và resume behavior.
- Stop conditions và rollback/forward-fix strategy.
- Approval theo mức criticality.
- Audit migration version và affected records.

Với migration destructive, rollback có thể không phải `downgrade`. Có thể cần **forward fix hoặc restore từ backup**, và phải thông báo rõ cho owner.

## 20. Staged rollout và canary

Một bản update được test trong CI vẫn có thể lỗi khi chạy trên dữ liệu, tải hoặc cấu hình thật. Progressive rollout giảm blast radius.

### Các wave gợi ý

- **Lab/test:** fixture và synthetic workloads.
- **Internal staging:** platform team dùng trước.
- **Canary:** một instance/service/tenant đại diện.
- **Early adopter:** nhóm consumer đã đồng ý.
- **Broad rollout:** mở rộng theo waves.
- **Completion:** xác minh toàn bộ target inventory đã chuyển hoặc có exception.

### Guardrails

- Chọn canary có traffic/configuration đại diện.
- Định nghĩa health metrics trước rollout.
- Theo dõi error rate, latency, crash/restart, permission denials và provider failures.
- Dừng tự động khi threshold vi phạm.
- Không tăng wave nếu inventory/observed digest chưa rõ.
- Kiểm tra side effects và data migration.
- Giữ rollback/forward-fix path và owner trực.
- Ghi rollout decision, timestamps và digest ở mỗi wave.

**Canary thành công ở một plugin instance không chứng minh mọi tenant/environment tương thích.** Chọn wave theo risk profile và consumer diversity.

## 21. Rollback phải xét cả compatibility lẫn security status

Rollback thường là phản ứng đầu tiên khi canary lỗi. Nhưng phiên bản trước có thể chính là phiên bản chứa lỗ hổng đang cần khắc phục. Một rollback kỹ thuật thành công có thể **khôi phục rủi ro bảo mật**.

### Trước khi rollback

- Phiên bản đích có bị advisory hiện tại ảnh hưởng không?
- Digest có còn được phép theo trust/revocation policy không?
- Có signing key, dependency hoặc publisher nào bị compromise không?
- Schema/data migration có tương thích ngược không?
- Quyền đã cấp ở bản mới có cần thu hồi khi quay lại bản cũ?
- Có feature flag/mitigation nào cần giữ?
- Có thể forward-fix thay vì rollback không?
- Có cần tạm disable component và dùng fallback?

### Decision matrix

| Tình huống | Hướng xử lý |
| --- | --- |
| Bản mới có regression, bản cũ còn an toàn | Rollback có kiểm soát, ghi digest và scope |
| Bản mới có regression, bản cũ vẫn vulnerable | Disable/mitigate, forward-fix hoặc hotfix |
| Bản cũ bị revoke/compromise | Không rollback về bản đó |
| Migration không tương thích ngược | Forward fix hoặc restore đã thử nghiệm |
| Outcome chưa rõ | Hold rollout, điều tra; không tự đoán |
| Chỉ một consumer lỗi | Rollback wave/canary nếu scope tách được |

### Rollback là một deployment mới

Phải pin digest cũ, revalidate policy hiện hành, kiểm tra permission scope và ghi operation/audit. Không dùng tag mutable hoặc một lệnh rollback không có target rõ. Nếu bản cũ bị block, hệ thống cần chặn cả rollback path.

## 22. Deprecation, end-of-support và end-of-life không đồng nghĩa

Một component có thể được đánh dấu deprecated trước khi ngừng hỗ trợ hoặc bị cấm chạy. Cần định nghĩa trạng thái rõ để developer và automation hiểu phải làm gì.

| Trạng thái | Ý nghĩa | Hành vi IDP gợi ý |
| --- | --- | --- |
| **Supported** | Được duy trì và có security updates | Có thể dùng theo policy |
| **Maintenance-only** | Chủ yếu nhận bug/security fixes | Không khuyến khích tính năng mới |
| **Deprecated** | Không khuyến nghị cho consumer mới | Cảnh báo, ẩn khỏi default catalog, đề xuất thay thế |
| **End-of-support (EOS)** | Maintainer/platform không còn cam kết hỗ trợ | Deadline migration, exception có kiểm soát |
| **End-of-life (EOL)** | Vòng đời kết thúc | Không cài mới; lên kế hoạch disable/remove |
| **Blocked** | Policy cấm cài hoặc kích hoạt | Admission deny |
| **Revoked** | Trust bị thu hồi do compromise hoặc lý do nghiêm trọng | Disable/revoke grants, incident response |
| **Removed** | Không còn trong catalog/runtime sau cleanup | Giữ historical record và audit |

**Deprecated không tự động có nghĩa phải gỡ ngay.** Nhưng nó phải kích hoạt thông tin, owner, kế hoạch chuyển đổi và thời hạn. Với component bị compromise, không cần đợi chu kỳ deprecation thông thường.

## 23. Vòng đời deprecation có thời hạn và người chịu trách nhiệm

Một thông báo "sẽ ngừng hỗ trợ" mà không có ngày, owner và hướng chuyển đổi không giúp consumer hành động.

### Deprecation notice nên có

- Component ID và version/channel bị ảnh hưởng.
- Ngày thông báo và ngày ngừng cho consumer mới.
- Ngày end-of-support và end-of-life.
- Lý do: security, compatibility, maintainer status, cost hoặc product direction.
- Consumer/inventory scope.
- Replacement được khuyến nghị và compatibility mapping.
- Migration guide, tool/codemod nếu có.
- Support contact và escalation path.
- Điều kiện exception, expiry và người duyệt.
- Hành vi khi quá deadline: block new install, disable, revoke hay remove.

### Lifecycle timeline minh họa

~~~mermaid
flowchart LR
    Supported["SUPPORTED"] --> Notice["DEPRECATION ANNOUNCED"]
    Notice --> Freeze["NO NEW CONSUMERS"]
    Freeze --> Migration["MIGRATION WINDOW"]
    Migration --> EOS["END OF SUPPORT"]
    EOS --> EOL["END OF LIFE"]
    EOL --> Block["BLOCK / DISABLE"]
    Block --> Remove["REMOVE FROM RUNTIME"]
    Remove --> Archive["ARCHIVE INVENTORY + AUDIT"]
~~~

Mốc thời gian phải được cấu hình theo risk/criticality và khả năng migration. Với security emergency, luồng có thể chuyển thẳng từ supported sang blocked/revoked.

## 24. Migration plan cho consumer hiện hữu

Ngừng dùng một plugin/template không chỉ là xóa entry trong catalog. Consumer có thể phụ thuộc API, schema, workflow, permission hoặc dữ liệu do component tạo.

### Các bước migration

1. Query inventory để liệt kê consumer, environment và owner.
2. Phân loại consumer active, dormant, unknown và unmanaged.
3. Chọn replacement hoặc xác định chức năng cần thiết kế lại.
4. So sánh API/schema/permission/data contract.
5. Tạo migration guide và test fixtures.
6. Phát hành compatibility adapter nếu cần và có thời hạn.
7. Tạo PR/codemod cho repository được quản lý.
8. Chuyển consumer theo waves; kiểm tra health/behavior.
9. Xác minh không còn runtime load hoặc permission grant từ component cũ.
10. Disable/remove và archive evidence.

### Migration template khác migration service

- **Template:** update template catalog và tạo PR migration cho repo đã sinh.
- **Plugin:** thay installation/runtime, API bindings và permissions.
- **CI action:** update workflow references ở mọi repository.
- **Base image:** rebuild image consumer; không chỉ cập nhật base tag.
- **IaC module:** chuyển state/config và kiểm tra provider resource drift.
- **Integration:** chuyển OAuth/webhook, data mapping và token ownership.

Một consumer có thể không được phát hiện nếu inventory không có lineage. Hãy xem **unknown/unmanaged consumers** là một trạng thái cần điều tra, không coi là zero.

## 25. Ngừng cài mới, disable, revoke và remove là các hành động khác nhau

Một thao tác ngừng dùng có nhiều cấp độ. Chọn đúng cấp để giảm rủi ro mà không phá dữ liệu hoặc mất dấu vết.

| Hành động | Tác dụng | Điều chưa tự giải quyết |
| --- | --- | --- |
| **Hide/deprecate** | Không khuyến nghị hoặc không hiện trong default catalog | API/direct install có thể vẫn hoạt động |
| **Block new install** | Admission từ chối consumer mới | Instance đang chạy vẫn còn |
| **Disable activation** | Ngừng gọi/khởi chạy component | Process/token/side effects có thể tồn tại |
| **Revoke grants** | Thu hồi quyền truy cập được cấp | Binary vẫn có thể nằm trên host |
| **Quarantine** | Cô lập runtime/network/traffic | Cần điều tra và xử lý resource đã tác động |
| **Remove/uninstall** | Gỡ component khỏi runtime/package | Không đảo ngược dữ liệu hoặc side effects |
| **Revoke publisher/artifact trust** | Không chấp nhận artifact/signature theo trust policy | Cần tìm tất cả artifact đã dùng trust đó |

### Thứ tự có thể cần trong incident

1. Block install/upgrade từ source bị nghi ngờ.
2. Tạm dừng activation hoặc isolate runtime.
3. Revoke token/grant/OAuth credentials liên quan.
4. Tìm installation và resource effects qua lineage.
5. Preserve evidence.
6. Remove/rebuild theo runbook.
7. Xác minh không còn runtime process, grants hoặc consumer mới.

Không phải incident nào cũng cần uninstall ngay. Nếu gỡ component làm mất dữ liệu hoặc phá đường điều tra, có thể cần quarantine và preserve evidence trước.

## 26. Revocation: thu hồi niềm tin và quyền đang có hiệu lực

Revocation có thể áp dụng cho signer, publisher, artifact digest, plugin installation, OAuth token, workload identity hoặc permission grant.

### Phân biệt các phạm vi

- **Signer revocation:** không tin chữ ký từ key/identity bị compromise sau thời điểm/điều kiện xác định.
- **Artifact revocation:** chặn digest cụ thể hoặc release range.
- **Publisher suspension:** tạm không nhận release mới từ publisher.
- **Component block:** chặn component/version trong IDP policy.
- **Installation disable:** dừng instance cụ thể.
- **Credential revoke:** thu hồi token/key/session.
- **Grant revoke:** ngăn operation/action tiếp theo trong scope.

### Revocation record cần có

- Subject (key, publisher, digest, component, installation, grant).
- Reason/evidence và incident/advisory reference.
- Effective time và scope.
- Policy decision và actor có thẩm quyền.
- Affected artifacts/installations/consumers.
- Required actions và completion evidence.
- Reinstatement conditions nếu có.
- Historical audit không bị xóa khi trạng thái thay đổi.

**Revocation phải được thực thi ở các điểm tiêu thụ trust**, gồm registry admission, plugin loader, runner, deployment gate và broker. Chỉ cập nhật badge trong catalog không chặn runtime.

## 27. Emergency patch và incident change path

Khi có active exploitation hoặc component bị compromise, quy trình change thông thường có thể quá chậm. Cần emergency path được thiết kế trước, có audit và giới hạn.

### Quy trình khẩn cấp

1. Incident commander xác nhận tín hiệu và xác định mức containment cần thiết.
2. Block new installs/releases từ component/source có rủi ro.
3. Query inventory/lineage để tìm toàn bộ consumer.
4. Chọn containment: disable feature, isolate network, revoke grants hoặc remove.
5. Xác minh fixed version/workaround từ nguồn đáng tin.
6. Build/rebuild artifact mới từ source/lockfile/toolchain được xác minh.
7. Tạo SBOM, provenance, signature và scan evidence mới.
8. Chạy minimum security/regression checks theo emergency policy.
9. Rollout canary/critical targets với owner trực; nếu phải bypass một test thông thường, ghi rõ rationale và compensating controls.
10. Theo dõi health, exploit signal và observed digest.
11. Mở rộng rollout khi điều kiện đạt.
12. Reconcile mọi exception và thực hiện post-incident review.

### Không bỏ qua identity và digest

Khẩn cấp không có nghĩa chạy một binary tải từ link trong chat hoặc một tag không pin. Nếu không có fixed release đáng tin, **containment có thể là biện pháp chính** cho tới khi tạo được artifact có thể xác minh.

## 28. Mitigation tạm thời phải có bằng chứng và ngày hết hạn

Mitigation hữu ích khi chưa có bản vá, nhưng dễ trở thành cấu hình tồn tại mãi.

### Ví dụ mitigation

- Tắt một endpoint hoặc feature vulnerable.
- Giới hạn network exposure/egress.
- Tắt plugin hook có thể kích hoạt code path.
- Giảm permission từ write xuống read hoặc chuyển sang broker.
- Chặn một input type/format.
- Pin dependency transitive ở fixed build nếu tương thích.
- Tạm chuyển traffic sang implementation khác.

### Hồ sơ mitigation

- Vulnerability/advisory và affected component.
- Exploit path cụ thể cần chặn.
- Cấu hình/feature flag/network rule được thay đổi.
- Cách xác minh biện pháp đang enforce.
- Regression/negative test chứng minh đường tấn công bị chặn.
- Owner và environment/consumer scope.
- Start time, expiry và next review.
- Điều kiện để gỡ mitigation.
- Residual risk và escalation nếu hết hạn.

Mitigation không phải "đã fix". Risk item chỉ chuyển sang remediated khi fixed artifact được triển khai và xác minh; nếu chấp nhận residual risk, giữ trạng thái exception/mitigated riêng.

## 29. Exception có scope hẹp, owner và expiry

Có consumer chưa thể nâng vì API vendor không tương thích hoặc migration cần maintenance window. Exception có thể hợp lý, nhưng phải quản lý như một quyết định rủi ro.

### Exception record minh họa

~~~yaml
exceptionId: SEC-EX-7207
component:
  id: idp-plugin.catalog-enricher
  digest: "sha256:REPLACE_WITH_REAL_DIGEST"
advisory: "CVE-EXAMPLE-2026"
scope:
  environment: staging
  installations: ["idp-staging"]
reason: "Consumer migration requires a tested host API upgrade"
mitigations:
  - "Plugin feature disabled for untrusted catalog sources"
  - "Egress restricted to approved internal API"
owner: team-platform
approval:
  reviewerRole: authorized-security-reviewer
  decisionRef: review-7207
validUntil: "2026-12-15T00:00:00Z"
status: APPROVED
~~~

Đây là ví dụ giả định, không phải exception thật.

### Quy tắc exception

- Gắn với exact component digest/version, advisory và consumer scope.
- Không dùng wildcard toàn tổ chức nếu chỉ một installation cần.
- Có rationale, mitigations, residual risk và owner.
- Approval từ vai trò được ủy quyền; requester không tự duyệt.
- Có expiry và reminder/escalation trước hạn.
- Reassess khi advisory, exploit status, policy hoặc inventory thay đổi.
- Không áp dụng exception cho signer/artifact đã bị revoke nếu policy cấm.
- Không tự gia hạn chỉ vì migration chưa xong.
- Khi hết hạn, block/mitigate theo policy hoặc yêu cầu review mới.

## 30. Evidence sau remediation: chứng minh bản vá thực sự đã tới runtime

Một PR merge hoặc image publish chỉ là bước giữa. Cần bằng chứng cho thấy **đúng digest đã được triển khai và quan sát ở đúng target**.

### Evidence bundle nên có

- Advisory và triage decision.
- Affected component/dependency path.
- Source revision và lockfile mới.
- Build workflow identity và provenance.
- SBOM mới gắn final artifact digest.
- Scan result và VEX/assessment có rationale.
- Signature và publisher verification.
- Test/compatibility results.
- Plan/approval/rollout records.
- Desired version/digest và observed runtime digest.
- Health/functional verification.
- Exception/mitigation status nếu còn.
- Timestamp và owner sign-off theo policy.

### Không đóng bằng trạng thái của một hệ thống duy nhất

- PR merged: source đã đổi.
- Artifact published: binary mới đã có.
- Deployment requested: rollout được yêu cầu.
- Deployment succeeded: controller báo thành công.
- Runtime observed: inventory xác nhận digest mới.
- Verified: security/health check xác nhận trạng thái mong đợi.

Chỉ khi completion criteria của risk policy đạt, mới đóng remediation. Nếu một số consumer offline hoặc chưa quan sát được, giữ trạng thái partial/unknown và tiếp tục xử lý.

## 31. Ownership và RACI cho lifecycle

Một cảnh báo không có owner sẽ nằm trong backlog. Một owner không có quyền hoặc ngân sách cũng không thể hoàn thành remediation.

| Vai trò | Trách nhiệm |
| --- | --- |
| Component maintainer | Phát hành bản vá, changelog, compatibility và support |
| Publisher/build owner | Source/build integrity, provenance, signing và release |
| IDP platform owner | Inventory, catalog state, rollout và consumer experience |
| Security/vulnerability owner | Advisory triage, risk policy, deadlines và exceptions |
| Service owner | Đánh giá impact, test và deploy consumer changes |
| Runtime/operations | Canary, health, rollback, disable và cleanup |
| IAM/secret owner | Revoke/rotate credential và grants |
| Integration/vendor owner | OAuth/webhook migration, provider notices và offboarding |
| Incident commander | Emergency decision, scope và communications |
| Audit/compliance | Evidence retention, traceability và policy conformance |

### Quy tắc ownership

- Mỗi component phải có một maintainer/team chịu trách nhiệm.
- Mỗi deployment/service có owner nhận remediation.
- Shared dependency/base image có platform owner điều phối nhiều consumers.
- Nếu owner không còn tồn tại, catalog phải chuyển trạng thái orphan và escalation.
- Handover ownership phải cập nhật support contact, approval role và inventory.

## 32. Developer experience: thông báo cập nhật phải có thể hành động

IDP không nên chỉ hiển thị "version outdated". Developer cần biết tại sao phải update, deadline nào áp dụng và thao tác gì được hỗ trợ.

### Nội dung thông báo

- Component/service/version/digest đang dùng.
- Bản được khuyến nghị và fixed version/digest khi đã xác minh.
- Mức rủi ro và lý do ảnh hưởng.
- Deadline/maintenance window.
- Compatibility/migration note.
- PR hoặc migration action có thể chạy.
- Owner/support channel.
- Trạng thái rollout và evidence.
- Exception/mitigation path khi thực sự cần.

### Các trải nghiệm self-service

- Catalog hiển thị trạng thái supported/deprecated/EOL/blocked.
- Dependency dashboard nhóm findings theo owner và service.
- Nút tạo update PR với diff và test results.
- Migration guide/codemod cho template/API changes.
- Operation status theo từng environment.
- Reason code khi update bị block do compatibility hoặc policy.
- Cảnh báo khi exception sắp hết hạn.
- Hướng dẫn disable/revoke có xác nhận và quyền phù hợp.

**Thông báo tốt giảm công việc điều phối cho developer.** Nó không tự động mở rộng quyền hoặc che giấu những bước cần review.

## 33. Metrics cho patching, update và deprecation

Không nên chỉ đo số CVE đã đóng. Cần đo độ chính xác inventory, thời gian tới fixed deployment và số consumer còn tồn tại.

| Metric | Định nghĩa gợi ý | Ý nghĩa |
| --- | --- | --- |
| Inventory coverage | % runtime/artifact có component identity/digest và owner | Có biết mình đang chạy gì? |
| SBOM coverage/freshness | % artifact có SBOM đúng digest và còn phù hợp | Có đủ dữ liệu match advisory? |
| Time to triage | validated advisory tới risk/owner decision | Phát hiện và phân loại nhanh không? |
| Time to mitigate | advisory xác minh tới exposure giảm | Có containment kịp không? |
| Time to fixed deployment | advisory tới observed fixed digest | Bản vá đã tới nơi chưa? |
| SLA compliance | % remediation hoàn tất trong deadline theo risk tier | Backlog có được quản lý? |
| Vulnerable runtime count | Số instance đang chạy affected digest | Phạm vi còn lại |
| Aged vulnerability backlog | Findings quá deadline theo owner/risk | Nợ rủi ro tích tụ |
| Patch adoption rate | % consumers dùng fixed supported release | Update lan tới consumer không? |
| Rollout failure rate | % update waves dừng/rollback | Compatibility/reliability |
| Rollback-to-vulnerable events | Số lần quay về digest bị ảnh hưởng | Security regression |
| Exception age/expiry | Tuổi và tỷ lệ exception hết hạn | Temporary risk có thành permanent? |
| Deprecated consumer count | Consumers còn dùng component deprecated/EOL | Migration tiến triển ra sao? |
| Revocation propagation lag | Từ revoke tới mọi enforcement point | Thu hồi có kịp? |
| Orphan component count | Component không owner/support | Ai sẽ xử lý cảnh báo? |
| Developer remediation effort | Thời gian/steps để update consumer | Golden path có giảm toil? |

### Đọc metric có ngữ cảnh

- Số vulnerability tăng có thể do inventory tốt hơn, không hẳn posture xấu hơn.
- Time-to-close ngắn nếu đóng ticket ở lúc merge nhưng runtime chưa update là metric sai.
- Patch adoption cao nhưng dùng digest không verify vẫn chưa đủ.
- Nhiều exception có thể phản ánh compatibility debt hoặc SLA không thực tế.
- Tỷ lệ rollback cao có thể do test thiếu, canary không đại diện hoặc update quality kém.
- Không dùng metric để đổ lỗi cá nhân; dùng để cải thiện capability, ownership và workflow.

## 34. Runbook xử lý advisory mới

### Khi nhận advisory

1. Tạo/cập nhật canonical advisory record.
2. Match PURL/package identity và affected range.
3. Tìm SBOM, digest, image, plugin và runtime consumers.
4. Xác minh fixed version, workaround và vendor statements.
5. Đánh giá active exploitation, exposure, privilege và data impact.
6. Chọn risk tier, owner và deadline.
7. Mở remediation operation/PR hoặc incident.
8. Theo dõi mitigation và fixed deployment.
9. Re-scan/reconcile inventory.
10. Đóng khi evidence đủ; giữ unknown/partial nếu còn consumer chưa xác minh.

### Khi phát hiện compromise

1. Block publisher/artifact/install path liên quan.
2. Isolate runtime/disable activation theo incident decision.
3. Revoke signer/trust/credentials/grants cần thiết.
4. Tìm tất cả artifact/installation được tạo từ trust chain đó.
5. Preserve evidence và audit.
6. Xác định resource/data side effects.
7. Rebuild từ source/toolchain sạch hoặc thay component.
8. Rollout fixed replacement và verify.
9. Xử lý consumer/template đã sinh và token còn tồn tại.
10. Post-incident review và bổ sung tests/policy.

## 35. Tình huống A: CVE trong dependency bắc cầu của plugin production

**Bối cảnh:** plugin `catalog-enricher` chạy trong production IDP. Scanner báo một dependency parser có CVE. Plugin nhận catalog metadata từ nhiều repository, có quyền ghi entity và chạy trong worker.

### Điều tra

- SBOM subject có khớp plugin digest đang chạy?
- Dependency là direct hay transitive? Version thực tế nào?
- Code path parse dữ liệu có được gọi từ input bên ngoài không?
- Plugin có chạy trong mọi tenant hay chỉ một scope?
- Có fixed release và compatibility note?
- Có thể disable parser feature hoặc restrict source tạm thời không?

### Hướng xử lý

1. Xác minh advisory và affected range.
2. Query tất cả installation/digest/consumer.
3. Ưu tiên theo input exposure và quyền ghi catalog.
4. Tạo update PR nâng parent dependency/lockfile.
5. Rebuild plugin, scan final bundle và tạo SBOM mới.
6. Chạy malformed-input regression, contract và permission tests.
7. Canary trên staging với dữ liệu đại diện.
8. Rollout production theo wave.
9. Xác minh observed digest và lỗi parser.
10. Đóng advisory chỉ khi không còn affected runtime hoặc exception được phê duyệt.

Nếu chưa có fixed release, có thể giới hạn input source hoặc disable parser feature, nhưng phải chứng minh mitigation chặn exploit path và có expiry.

## 36. Tình huống B: Base image đã EOL nhưng nhiều service còn sử dụng

**Bối cảnh:** base image runtime của platform hết hỗ trợ. Một số service vẫn dùng digest cũ vì phụ thuộc native library và build toolchain cũ.

### Vấn đề

- Tag base image mới không thay image đã deploy.
- Một số service không có owner hoạt động.
- Native dependencies có thể không tương thích với OS mới.
- Không thể patch OS package cũ mãi nếu vendor ngừng phát hành security fixes.

### Kế hoạch

1. Inventory digest base image và tất cả derived images.
2. Nhóm consumer theo runtime/native dependency.
3. Công bố EOS/EOL timeline và owner.
4. Tạo base image thay thế, test toolchain/native ABI.
5. Tạo PR migration cho service có source quản lý.
6. Với orphan service, escalation và quyết định archive/disable/transfer ownership.
7. Rollout theo wave, kiểm tra startup/health/performance.
8. Xác minh runtime digest mới.
9. Block new build từ base image EOL và xử lý cache/registry references theo retention.
10. Chỉ remove base image cũ sau khi consumer/inventory đã được xử lý.

## 37. Tình huống C: Bản vá mới sửa CVE nhưng yêu cầu quyền rộng hơn

**Bối cảnh:** plugin `deployment-inspector` phiên bản mới sửa một CVE nhưng manifest thêm `cluster.resources.write` và chuyển runtime từ isolated worker sang same-process.

### Đánh giá

- Fixed code có thể an toàn hơn về CVE nhưng privilege delta làm blast radius tăng.
- Runtime mode thay đổi trust boundary.
- Cần xác định chức năng mới có thực sự cần write permission.
- Không thể dùng approval cũ cho permission/runtime mới.

### Hướng xử lý

1. Verify digest/provenance và security fix.
2. Review source/dependency diff.
3. Tính effective permission delta.
4. Yêu cầu maintainer giải trình; ưu tiên tách read-only capability khỏi write action.
5. Giữ isolated runtime nếu chức năng không cần same-process.
6. Chạy security/compatibility tests và canary.
7. Nếu không thể giảm scope, review/approval riêng theo risk tier.
8. Nếu policy không cho phép, block upgrade và áp dụng mitigation khác.
9. Không giữ component vulnerable vô thời hạn; escalate để có giải pháp thay thế.

## 38. Tình huống D: Component bị revoke sau khi đã cài

**Bối cảnh:** registry thông báo publisher của một action đã bị compromise. Một số pipeline đã sử dụng action đó trong release workflow.

### Phản ứng

- Block publisher/digest trong registry admission và CI policy.
- Tìm pipeline run, repository và release artifact có lineage từ action.
- Xác định action có quyền đọc secrets hoặc ghi artifact không.
- Revoke tokens/credentials có thể đã lộ.
- Rebuild artifact bằng workflow/action đã xác minh.
- Review signing/provenance của releases bị ảnh hưởng.
- Tìm deployed artifacts và services liên quan.
- Không rollback về artifact được ký từ trust chain bị compromise.
- Disable action ở mọi workflow/runner pool.
- Giữ evidence, incident timeline và owner.
- Thông báo consumer với phạm vi đã xác minh và bước cần làm.

Nếu không thể xác định toàn bộ consumer, ghi rõ coverage gap và tiếp tục truy vết; không kết luận an toàn chỉ vì registry đã block bản mới.

## 39. Acceptance tests cho lifecycle update và deprecation

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Advisory alias trùng từ nhiều feed | Gộp record, giữ source/timestamp/history |
| SBOM không khớp digest runtime | Mark UNKNOWN, không đóng remediation |
| Package version bị affected nhưng chỉ ở build tool | Phân loại scope/build exposure đúng |
| Dependency bắc cầu được fixed ở parent release | Update lockfile/rebuild final artifact |
| Base image tag đổi | Derived images vẫn được tìm và rollout riêng |
| Plugin permission delta tăng | Review mới, approval cũ không tái sử dụng |
| Plugin API không tương thích | Canary dừng và migration được yêu cầu |
| Template mới phát hành | Generated repositories cũ vẫn được inventory |
| CI action bị revoke | Admission/runner chặn và truy pipeline consumers |
| Signer bị compromise | Trust policy revoke và tìm mọi artifact liên quan |
| Active exploitation | Emergency containment vượt cadence thông thường |
| Fixed release chưa có | Mitigation có evidence, owner và expiry |
| Update bot tạo PR | Không tự bypass approval hoặc deploy production |
| PR merge xong | Remediation chưa đóng khi runtime chưa fixed |
| Canary error threshold vượt | Dừng rollout và tạo operation record |
| Rollback về vulnerable digest | Policy chặn hoặc yêu cầu incident exception nếu được phép |
| Schema migration không reversible | Forward-fix/restore plan được review trước rollout |
| Exception hết hạn | Reassess/block/escalate, không tự gia hạn |
| Component deprecated | Catalog cảnh báo và migration path hiện rõ |
| Component EOL | Không cài mới, consumer hiện hữu có deadline |
| Component revoked | Grants/token bị revoke, runtime được isolate/disable |
| Disable plugin | Xác minh process, grants và side effects |
| Remove package | Historical inventory/audit vẫn được giữ |
| Consumer không có owner | Orphan escalation, không âm thầm bỏ qua |
| Runtime agent offline | Mark stale/unknown thay vì coi đã patch |
| Multi-arch image update | Child manifest/runtime platform được xác minh |
| Exception staging dùng cho production | Scope check từ chối |
| Policy update có false deny | Shadow/canary và rollback theo policy |
| Fixed digest đã deploy | Runtime inventory và health evidence xác nhận |
| Một số consumer chưa quan sát | Risk item giữ partial/unknown, không đóng toàn bộ |

### Given–When–Then

**Given** một advisory mới match dependency trong plugin production, **when** inventory query chạy, **then** hệ thống trả về artifact digest, installation, environment, owner và observed time để triage.

**Given** bot mở PR nâng dependency, **when** CI hoàn tất, **then** evidence mới được gắn với final digest; risk item vẫn mở cho tới khi fixed digest được deploy và verify.

**Given** một plugin update tăng permission và đổi runtime mode, **when** upgrade được đề nghị, **then** permission delta và trust-boundary change kích hoạt review/approval theo policy.

**Given** base image đã EOL nhưng một service còn dùng digest cũ, **when** deprecation deadline tới, **then** service owner nhận remediation/exception workflow; image cũ không được coi đã cập nhật chỉ vì tag mới tồn tại.

**Given** signer bị compromise, **when** trust root bị revoke, **then** admission và runtime enforcement chặn artifact liên quan, đồng thời inventory tìm các installation/release chịu ảnh hưởng.

**Given** canary rollback cần quay về bản cũ đang bị advisory ảnh hưởng, **when** rollback request được tạo, **then** policy từ chối hoặc yêu cầu emergency decision có scope và audit rõ ràng.

**Given** một exception hết hạn, **when** workflow re-evaluate lifecycle, **then** component bị block/mitigate hoặc có review mới; không tự tiếp tục bằng exception cũ.

## 40. Checklist quản lý cập nhật và ngừng dùng

- [ ] Có inventory component từ source, SBOM, registry, template, plugin, runner và runtime.
- [ ] Mỗi record có immutable digest, publisher, owner và observed timestamp.
- [ ] Lineage nối dependency/template/base image tới artifact, installation và consumer.
- [ ] SBOM có subject digest, tool/version, generation time và coverage.
- [ ] Advisory được normalize, deduplicate và lưu lịch sử revision.
- [ ] Affected/reachable/exploitable/exposed được phân biệt.
- [ ] Risk tier kết hợp exploitability, exposure, privilege, data và blast radius.
- [ ] Có override cho active exploitation, malware và signer compromise.
- [ ] SLA phân biệt triage, mitigation, fixed release và fixed deployment.
- [ ] Có quyết định patch/upgrade/mitigate/replace/disable/revoke.
- [ ] Update được pin bằng digest và verify publisher/provenance/signature.
- [ ] Dependency lockfile và final artifact được kiểm tra sau rebuild.
- [ ] Base image update tìm derived images và runtime consumers.
- [ ] Plugin/template/action update tìm installation và generated repositories.
- [ ] IaC/provider/policy update có plan, permission diff và approval phù hợp.
- [ ] Bot chỉ tạo proposal/PR; không tự bypass policy.
- [ ] Compatibility, migration và security regression tests chạy trước rollout.
- [ ] Database migration có backup/restore, expand-contract và forward-fix strategy.
- [ ] Canary/waves có health thresholds, stop conditions và owner trực.
- [ ] Rollback kiểm tra security status của target digest.
- [ ] Desired digest và observed runtime digest được đối chiếu.
- [ ] Deprecation/EOS/EOL có timeline, owner, replacement và migration guide.
- [ ] New installs bị block đúng thời điểm theo lifecycle policy.
- [ ] Disable/revoke/remove có semantics khác nhau và được audit.
- [ ] Revocation được enforce ở registry, admission, runtime, runner và broker.
- [ ] Emergency path có containment, rebuild evidence và incident owner.
- [ ] Mitigation có test, owner, expiry và residual risk.
- [ ] Exception có scope hẹp, reviewer, expiry và re-evaluation.
- [ ] Remediation chỉ đóng khi fixed digest đã deploy và verify.
- [ ] Consumer unknown/offline/orphan được giữ trong trạng thái partial/unknown.
- [ ] Inventory và audit giữ lịch sử sau khi component bị remove.
- [ ] Có runbook advisory, compromise, EOL và rollback.
- [ ] Metrics đo inventory coverage, time-to-fixed-deployment, backlog và revocation lag.
- [ ] Developer được cung cấp migration PR, reason codes, deadline và support path.

## 41. Kết luận

**Quản lý cập nhật, bản vá và ngừng dùng thành phần có rủi ro** là vòng đời liên tục của một Internal Developer Platform. Một component có thể được xác minh tốt khi phát hành nhưng trở nên vulnerable do advisory mới, dependency compromise, end-of-support, permission change hoặc trust root bị thu hồi. Vì vậy, IDP cần biết thành phần nào đang được dùng, ở đâu, bởi ai và với digest nào; đồng thời nối advisory với đúng artifact và consumer.

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, remediation phải đi từ triage tới **fixed artifact thực sự được triển khai và quan sát**. Update bot, lockfile, SBOM, provenance, compatibility tests, canary, rollout waves và audit cùng tạo thành quy trình có thể kiểm chứng. Deprecation/EOL cần timeline và migration path; disable/revoke/remove phải có ngữ nghĩa rõ; rollback phải xét cả security status của phiên bản cũ; exception phải có scope, owner và expiry.

Khi inventory và ownership đầy đủ, developer có thể nhận PR cập nhật, biết deadline, chạy migration và theo dõi rollout trong cùng golden path. Platform team có thể containment nhanh khi có compromise, tránh rollback về bản không còn tin cậy và chứng minh remediation bằng observed digest. **Cập nhật có kiểm soát, ngừng hỗ trợ có kế hoạch và thu hồi có thể thực thi** giúp IDP duy trì cả tốc độ tự phục vụ lẫn mức tin cậy của chuỗi cung ứng.
