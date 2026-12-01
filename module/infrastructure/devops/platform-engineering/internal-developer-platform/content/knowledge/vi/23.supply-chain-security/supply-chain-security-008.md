# Xử lý artifact hoặc template bị xác định không còn đáng tin cậy

## 1. Khi một artifact đã được phát hành nhưng niềm tin bị thu hồi

Một template tạo service của Internal Developer Platform (IDP) đã được duyệt và publish vào catalog. Template này sinh repository, CI workflow, Dockerfile, manifest Kubernetes và cấu hình cấp database. Nhiều team đã dùng nó để tạo service. Sau đó platform team phát hiện một hook trong template gọi script từ URL có thể bị thay thế; publisher credential cũng có dấu hiệu bị lộ. Một artifact được build từ template đó đã được ký và triển khai production.

Lúc này, chỉ xóa template khỏi catalog là chưa đủ. Các repository đã sinh ra vẫn chứa workflow và script; image đã build có thể còn chạy; cache có thể giữ payload; token đã được cấp có thể còn hiệu lực; một số deployment có thể đã dùng artifact bị ảnh hưởng. Nếu chỉ rebuild từ cùng source, cùng cache hoặc cùng compromised builder, artifact mới vẫn có thể không đáng tin cậy.

Tình huống này đòi hỏi một **trust incident response**: xác định điều gì bị ảnh hưởng, chặn việc tiếp tục sử dụng, thu hồi niềm tin và quyền đã cấp, truy vết mọi consumer, tạo lại artifact từ nguồn sạch, xác minh bằng chứng và phục hồi có kiểm soát.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP là sản phẩm nội bộ giúp developer tự tạo service, cấp tài nguyên và triển khai qua các *golden paths*. Template, plugin, workflow, base image, module IaC và artifact có thể được dùng chung bởi nhiều team. Một thành phần bị compromise vì vậy có thể lan rộng qua catalog, repository, build pipeline, registry và runtime.

**Nguyên tắc trung tâm:** khi artifact hoặc template bị xác định không còn đáng tin cậy, hãy coi đây là sự cố về **chuỗi tin cậy và phạm vi ảnh hưởng**, không chỉ là lỗi của một file. Phải chặn đúng nguồn, giữ bằng chứng, tìm toàn bộ lineage/consumer, thu hồi credential và grant liên quan, tái tạo từ môi trường sạch, rồi xác minh digest mới ở nơi đang chạy.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt artifact đáng ngờ, bị quarantine, bị revoke và đã được xác nhận compromise.
2. Kích hoạt trust incident và phân vai xử lý.
3. Ngăn cài đặt, publish, deploy hoặc thực thi artifact/template có rủi ro.
4. Dùng provenance, digest, SBOM và lineage để tìm mọi consumer.
5. Xử lý repository đã sinh từ template bị compromise.
6. Thu hồi signing keys, publisher credentials, workload tokens và provider grants.
7. Bảo toàn bằng chứng và điều tra build/cache/registry/runtime.
8. Rebuild, verify và rollout artifact thay thế một cách an toàn.
9. Xác định tiêu chí phục hồi, truyền thông và đóng incident.
10. Kiểm thử runbook và đo khả năng containment/recovery.

## 2. Phân biệt artifact đáng ngờ, không còn tin cậy và đã bị compromise

Không phải mọi tín hiệu đều chứng minh một artifact độc hại. Nhưng cũng không nên chờ đủ bằng chứng forensic mới chặn một digest có rủi ro cao.

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **Suspected** | Có tín hiệu bất thường nhưng chưa xác minh | Hạn chế promotion, mở điều tra, thu thập evidence |
| **Quarantined** | Tạm giữ artifact/source để ngăn tiêu thụ và bảo toàn bằng chứng | Block install/deploy, giữ immutable copy và audit |
| **Untrusted** | Không còn đủ căn cứ để chấp nhận artifact theo policy | Deny admission/execute, tìm consumer và thay thế |
| **Revoked** | Trust decision/signing identity/publisher/digest bị thu hồi | Enforce deny ở mọi trust enforcement point |
| **Confirmed compromised** | Có bằng chứng artifact, source, builder hoặc publisher bị kiểm soát trái phép | Incident response, containment, credential rotation, impact analysis |
| **Remediated** | Artifact thay thế đã được xác minh và triển khai đúng scope | Theo dõi residual consumers và đóng risk item khi đủ evidence |

**Quarantine không đồng nghĩa xóa.** Cần giữ artifact, manifest, metadata và logs trong kho điều tra có access control. **Revoked không đồng nghĩa mọi instance đã biến mất.** Runtime có thể vẫn đang chạy process hoặc image đã pull trước đó.

### Các nguồn làm mất niềm tin

- Signing key, publisher account hoặc release token bị compromise.
- Build runner, builder image hoặc CI workflow bị chiếm quyền.
- Template hook, scaffolder action hoặc plugin chứa mã độc.
- Artifact digest không khớp evidence hoặc bị thay thế sau scan.
- Provenance không hợp lệ, không xác định builder hoặc source revision.
- Dependency bị xác nhận là malware hoặc bị takeover.
- Template source bị sửa trái phép hoặc version/tag bị di chuyển.
- Registry/replication/cache bị poisoning.
- Policy hoặc trust root bị thay đổi trái phép.
- Phát hiện runtime behavior không phù hợp với artifact đã duyệt.

## 3. Threat model: sự cố có thể bắt đầu và lan truyền ở đâu?

Một IDP có nhiều điểm phát hành và tiêu thụ. Incident có thể bắt đầu từ template, source repository, dependency, build system, signer, registry hoặc runtime.

| Điểm bắt đầu | Ví dụ | Hệ quả |
| --- | --- | --- |
| Template source | Hook độc hại được thêm vào template | Nhiều repository mới sinh chứa payload |
| Generated repository | Workflow bị chèn command | CI jobs chạy code trái phép |
| Dependency | Package bị takeover | Build hoặc runtime thực thi mã độc |
| Build runner | Worker bị compromise, cache bị sửa | Artifact sai nhưng có thể vẫn được ký |
| Builder/toolchain | Image compiler có backdoor | Nhiều artifact bị tạo từ builder không sạch |
| Signing identity | Private key/token bị lộ | Artifact giả có thể được xác nhận |
| Registry | Tag/digest mapping hoặc metadata bị sửa | Consumer lấy sai artifact |
| Plugin/action | Plugin có quyền rộng bị compromise | Control plane, catalog hoặc provisioning bị tác động |
| IaC module/provider | Module tạo IAM/network trái phép | Hạ tầng và quyền bị thay đổi |
| Deployment/runtime | Artifact đã chạy trước khi phát hiện | Credential/data/resource có thể bị truy cập |

### Phân biệt ba lớp ảnh hưởng

1. **Trust chain:** source, template, dependency, builder, signer, registry và evidence.
2. **Consumption chain:** repository, pipeline, service, plugin installation, runner, deployment và runtime.
3. **Authority chain:** user/workload identity, secrets, OAuth tokens, cloud roles, service accounts và grants.

Một incident chỉ được xử lý đầy đủ khi xem xét cả ba. Artifact có thể đã bị chặn ở registry nhưng authority chain vẫn còn token đã bị đọc trước đó.

## 4. Sơ đồ phản ứng sự cố

~~~mermaid
flowchart TD
    Signal["Advisory / Detection / Report"] --> Declare["Declare trust incident"]
    Declare --> Classify["Classify scope and severity"]
    Classify --> Contain["Block / quarantine / revoke"]
    Contain --> Preserve["Preserve evidence"]
    Preserve --> Trace["Trace source, builder, digest, consumers"]
    Trace --> Authority["Revoke and rotate credentials/grants"]
    Trace --> Impact["Assess repository, artifact, runtime and data impact"]
    Authority --> Clean["Establish clean source and build environment"]
    Impact --> Clean
    Clean --> Rebuild["Rebuild / regenerate / re-sign"]
    Rebuild --> Verify["Verify digest, provenance, SBOM, tests and policy"]
    Verify --> Rollout["Canary and progressive replacement"]
    Rollout --> Observe["Observe runtime and residual consumers"]
    Observe --> Recover["Recover and close with evidence"]
    Observe --> Contain
~~~

Đây là luồng tổng quát, không nhất thiết là chuỗi tuyến tính. Với signer compromise hoặc active exploitation, containment/revocation có thể diễn ra song song với preservation và impact analysis. Không trì hoãn việc chặn artifact nguy hiểm chỉ để hoàn tất sơ đồ điều tra.

## 5. Khi nào cần khai báo trust incident?

Khai báo incident giúp tạo một đầu mối quyết định, thống nhất phạm vi và tránh nhiều team xử lý mâu thuẫn.

### Trigger cần xem xét

- Có bằng chứng signer/publisher credential bị lộ.
- Artifact digest được triển khai khác digest đã phê duyệt.
- Template/plugin release có mã thực thi trái phép.
- Builder/runner bị compromise hoặc provenance không còn đáng tin.
- Malware được phát hiện trong package/artifact đã phát hành.
- Một trust root hoặc publisher bị revoke.
- Có hoạt động lạ từ workload identity có quyền cao.
- Có khả năng secret, token hoặc dữ liệu nhạy cảm bị exfiltrate.
- Nhiều consumer cùng nhận một payload bất thường.
- Không thể xác minh artifact đang chạy được tạo từ nguồn sạch.

### Mức độ sự cố

| Mức | Ví dụ | Điều phối |
| --- | --- | --- |
| **SEV-1 / Critical** | Signer compromise, active malware, artifact độc hại chạy ở production/shared control plane | Incident commander, security/platform/runtime cùng xử lý ngay |
| **SEV-2 / High** | Template/plugin bị sửa trái phép, nhiều consumer có khả năng bị ảnh hưởng | Incident lead, owner các component/consumer, containment ưu tiên |
| **SEV-3 / Medium** | Artifact nghi ngờ ở staging hoặc scope nhỏ, chưa có evidence runtime | Component owner và security triage, block promotion |
| **Advisory / Watch** | Có tín hiệu nhưng chưa match được artifact/consumer | Triage, inventory và theo dõi; escalation khi evidence đổi |

Mức độ chỉ là ví dụ. Policy nội bộ cần định nghĩa điều kiện, người có quyền khai báo và thời gian phản hồi.

## 6. Vai trò và quyền quyết định trong incident

Không nên để người đang sở hữu component tự quyết định một mình rằng artifact của họ vẫn an toàn, đặc biệt khi chính publisher/build identity bị nghi ngờ.

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident commander | Điều phối, ưu tiên, quyết định scope và cập nhật trạng thái |
| Security lead | Đánh giá compromise, trust revocation, evidence và credential response |
| IDP/platform lead | Block catalog/admission, inventory, plugin/template/runtime |
| Build/release owner | Dừng pipeline, cô lập runner, kiểm tra builder và provenance |
| Registry owner | Quarantine digest, giữ metadata, chặn replication/pull |
| Service owners | Xác định impact, redeploy, rotate application secrets |
| IAM/secret owner | Revoke key/token/grant, rotate và kiểm tra access |
| Runtime/operations | Isolate workload, rollout replacement, health/cleanup |
| Communications owner | Thông tin cho affected teams theo scope đã xác minh |
| Evidence custodian | Bảo toàn artifact/logs/timeline và chain of custody |

### Separation of duties

- Requester/maintainer không tự phê duyệt exception cho chính component.
- Người điều tra không sửa evidence gốc.
- Người build lại không dùng credential/runner đang bị nghi ngờ.
- Người đóng incident cần xác nhận từ security và owner các scope trọng yếu.
- Quyết định emergency được ghi lại dù không thể thực hiện đầy đủ review thông thường.

## 7. Containment: ngăn artifact tiếp tục được tiêu thụ

Containment nhằm dừng việc **cài mới, publish, promote, execute hoặc deploy** artifact bị nghi ngờ. Phải chọn enforcement points theo kiến trúc thực tế.

### Những điểm có thể cần chặn

- Template catalog: ẩn/disable template version và block scaffold mới.
- Plugin manager: block activation/install và dừng loader.
- Artifact registry: quarantine digest, deny pull/promotion và ngăn tag trỏ tới digest.
- CI pipeline: block action/template/builder và dừng jobs đang chạy theo incident policy.
- Deployment admission: từ chối digest/version bị revoke.
- GitOps controller: ngừng reconcile revision bị ảnh hưởng.
- Provisioning broker: từ chối capability/operation phụ thuộc component bị compromise.
- Package proxy/cache: block package/version và ngăn cache republish.
- Runner pool: drain/isolate worker có dấu hiệu bị compromise.
- Catalog/search: hiển thị trạng thái blocked và replacement đã xác minh.

### Containment không chỉ là xóa tag

Tag có thể đã được resolve và pull; image có thể nằm trong node cache; plugin có thể đã load vào process; repository đã sinh vẫn tồn tại. Cần block theo **immutable digest/component identity** và tìm consumer đã nhận artifact.

### Quyết định có thể cần theo risk

- Tạm dừng toàn bộ release channel hay chỉ digest/version cụ thể?
- Dừng build mới hay cả deploy hiện hữu?
- Isolate plugin process hay tắt toàn bộ IDP feature?
- Có cần chặn provider API hoặc credential broker không?
- Có service nào cần giữ hoạt động với mitigation tạm thời?

Ghi rõ scope và rationale. Tránh block rộng hơn cần thiết nếu có thể cô lập chính xác, nhưng không để blast radius chưa kiểm soát chỉ vì sợ gián đoạn.

## 8. Quarantine: giữ bằng chứng nhưng ngăn thực thi

Quarantine là vùng lưu trữ và trạng thái enforcement để điều tra artifact/template đáng ngờ.

### Quarantine record

- Component/artifact ID và immutable digest.
- Version/tag/registry/source location.
- Publisher/signer identity và evidence references.
- Detection/advisory/incident ID.
- Thời điểm phát hiện và người/automation tạo quarantine.
- Lý do, mức độ tin cậy và scope.
- Pull/deploy/install restrictions.
- Original metadata và replication locations.
- Evidence retention/chain-of-custody references.
- Current investigation status và authorized access.

### Quy tắc

- Giữ bản gốc ở dạng immutable hoặc forensic snapshot.
- Không chạy artifact để "xem thử" trên môi trường có credential hoặc network thật.
- Chỉ cho forensic personnel truy cập theo role.
- Ghi mọi lần đọc/export/hash/transfer.
- Không cho garbage collection xóa artifact trước retention.
- Không sửa tag/manifest gốc để biến nó thành artifact khác.
- Nếu cần phân tích động, dùng sandbox riêng với network/identity đã giới hạn.
- Tạo bản sao phân tích có hash và liên kết với evidence gốc.

**Quarantine phải được enforce ở consumer**, không chỉ là nhãn metadata. Một client pull trực tiếp từ registry khác hoặc cache offline có thể bỏ qua trạng thái quarantine của catalog.

## 9. Revocation và deny propagation trên toàn bộ trust chain

Một digest có thể được cache ở nhiều registry, mirror hoặc runner. Một plugin có thể đã được cài ở nhiều IDP instances. Revocation cần lan tới tất cả nơi quyết định chấp nhận artifact.

### Enforcement points

- Catalog/API admission.
- Template scaffolder và generated-repository service.
- Plugin loader/extension host.
- Package/container registry và proxy cache.
- Build system và dependency resolver.
- Release/signature verifier.
- Deployment admission/GitOps controller.
- Runtime agent/allowlist nếu có.
- Provisioning broker/adapter khi component có quyền tạo resource.

### Revocation manifest minh họa

~~~yaml
apiVersion: security.idp.example.internal/v1
kind: TrustRevocation
metadata:
  incidentId: INC-2026-041
spec:
  subject:
    type: artifact-digest
    value: "sha256:REPLACE_WITH_COMPROMISED_DIGEST"
  reason: publisher-credential-compromise
  decision: DENY
  effectiveAt: "2026-12-01T08:00:00Z"
  scope:
    environments: [development, staging, production]
    actions: [install, pull, execute, deploy, promote]
  evidenceRef: "evidence://incident/INC-2026-041"
~~~

Schema chỉ minh họa. Một revocation system thực tế cần xác thực publisher/authority của record, chống replay/tampering, version hóa policy và có audit.

### Đo propagation

Ghi thời điểm phát hành revocation và thời điểm từng enforcement point xác nhận áp dụng. Nếu một node offline hoặc cache chưa đồng bộ, đánh dấu `PENDING/UNKNOWN`, không coi toàn bộ hệ thống đã revoke.

## 10. Xác định phạm vi bằng provenance và immutable digest

Khi một artifact bị nghi ngờ, tên/version thường không đủ. Cần tìm mọi artifact có quan hệ với source, builder, signer hoặc dependency bị ảnh hưởng.

### Truy vấn cần thực hiện

- Digest cụ thể đã publish ở registry nào?
- Digest đó được tạo từ source revision/template version nào?
- Builder image, runner pool và workflow identity nào tạo ra?
- Signing identity nào ký/attest?
- Dependency/SBOM có component nào đáng ngờ?
- Tag/alias nào từng trỏ tới digest?
- Release nào tham chiếu artifact?
- Service/environment/cluster nào đã deploy?
- Repository nào được sinh từ template version?
- Cache, mirror và offline bundle nào còn chứa?
- Artifact nào được tạo trong khoảng thời gian publisher/builder có thể bị compromise?

### Cẩn trọng với timestamp

Thời điểm phát hiện không phải thời điểm compromise bắt đầu. Cần xác định **earliest plausible compromise time** từ key/token logs, audit, runner telemetry, registry events và source history. Tìm artifact được phát hành trong toàn bộ cửa sổ nghi ngờ, không chỉ artifact gần nhất.

### Provenance có thể mất giá trị khi builder bị compromise

Một attestation hợp lệ về mặt chữ ký chỉ chứng minh một identity đã ký nội dung. Nếu signing key hoặc builder bị kiểm soát, attestation đó không còn đủ để chứng minh artifact sạch. Phải đánh giá trust chain và issuer state, không kiểm tra chữ ký một cách máy móc.

## 11. Xây dựng impact graph: từ một template tới mọi consumer

Template thường tạo nhiều repository và workflow; plugin có thể được đóng vào nhiều IDP instance; base image có thể là nền cho hàng trăm image khác.

~~~mermaid
flowchart TD
    T["Template v3 / digest T"] --> R1["Repository A"]
    T --> R2["Repository B"]
    T --> R3["Repository C"]
    R1 --> W1["CI workflow A"]
    R2 --> W2["CI workflow B"]
    R3 --> W3["CI workflow C"]
    W1 --> I1["Image digest A"]
    W2 --> I2["Image digest B"]
    W3 --> I3["Image digest C"]
    I1 --> S1["Service A / production"]
    I2 --> S2["Service B / staging"]
    I3 --> S3["Service C / production"]
    T --> Catalog["IDP template catalog"]
    Catalog --> New["Future scaffold requests"]
~~~

### Các quan hệ cần lưu

- `templateDigest -> generatedRepo/commit`.
- `pluginDigest -> installation/IDP instance`.
- `actionDigest -> workflow/repository/run`.
- `baseImageDigest -> derivedImageDigest`.
- `sourceRevision -> buildRun -> artifactDigest`.
- `artifactDigest -> release -> deployment -> runtimeObservation`.
- `signerIdentity -> signedArtifacts`.
- `builderIdentity/image -> buildRuns/artifacts`.
- `dependencyPURL/version -> SBOM subjects`.
- `credential/grant -> operations and provider side effects`.

Nếu lineage thiếu, dùng thời gian, registry logs, workflow history, source metadata và runtime inventory để dựng lại. Ghi confidence và unknown scope.

## 12. Template bị compromise: repository đã sinh cần xử lý riêng

Một template mới bị disable không sửa các repository đã tạo trước đó. Những repository này có thể đã được tùy biến, merge thêm code hoặc triển khai nhiều phiên bản.

### Phân loại generated consumers

- **Unmodified:** repository gần như còn nguyên generated output.
- **Modified:** developer đã thay đổi template files.
- **Forked/copied:** template code được copy sang repository khác.
- **Workflow-only consumer:** chỉ một số CI/action/config được sinh ra.
- **Inactive/archived:** repository không còn hoạt động nhưng artifact/deployment có thể còn.
- **Unknown lineage:** không biết template version đã dùng.

### Quy trình xử lý

1. Block template version và scaffold endpoint.
2. Tìm repo/commit được sinh từ template digest/version.
3. Xác định files/hooks/workflows bị ảnh hưởng.
4. So sánh generated baseline với repository hiện tại.
5. Phân loại consumer và owner.
6. Tạo patch/migration PR có review cho các repository còn hoạt động.
7. Chạy scan/test trên generated output và final artifact.
8. Kiểm tra pipelines đã chạy template code trong cửa sổ compromise.
9. Revoke credentials/grants có thể bị workflow đọc.
10. Xác minh deployment/runtime đã thay thế artifact chịu ảnh hưởng.

### Không ghi đè code tùy biến

Migration tool nên tạo diff/PR hoặc patch có kiểm soát. Không force-push hoặc thay thế repository consumer một cách mù quáng. Với file CI/security policy, có thể cần emergency enforcement ở server/organization level vì repo owner có thể chưa merge PR kịp.

## 13. Artifact bị compromise: xử lý image, package và release

Một artifact đã publish có thể được pull, cache, mirror, ký hoặc triển khai. Cần quản lý từng loại.

| Artifact | Containment | Remediation |
| --- | --- | --- |
| OCI image | Quarantine digest, block pull/deploy | Rebuild từ clean base/toolchain, rollout digest mới |
| Package/library | Block version/digest ở proxy/registry | Publish fixed release, update lockfile và rebuild |
| Plugin bundle | Disable install/loader, quarantine bundle | Rebuild, permission review, redeploy instances |
| CI action | Block reference/digest, stop affected workflows | Pin action thay thế, review pipeline permissions |
| Template archive | Block scaffold/version | Publish template mới, migrate generated repos |
| IaC module | Deny module version/source, stop plan/apply | Review module diff/state, replace module và reconcile |
| Helm/chart | Block chart digest/version | Rebuild chart, validate manifests/admission |
| Policy bundle | Hold promotion, preserve old/new bundles | Verify rules, canary và controlled enforcement |

### Không xóa dấu vết khỏi registry ngay

Có thể cần artifact gốc để forensic, so sánh hash hoặc xác định payload. Dùng quarantine repository/namespace và deny consumption; áp retention/immutability. Việc purge sau này là quyết định riêng khi evidence được giữ đúng cách.

## 14. Dừng pipeline và cô lập build infrastructure

Nếu builder hoặc workflow bị nghi ngờ, dừng việc tạo thêm artifact từ nguồn đó. Tuy nhiên, cần phân biệt job nào đang chạy code không tin cậy và job nào chỉ thu thập metadata.

### Các bước

- Pause pipeline/template/action có liên quan.
- Hủy hoặc isolate jobs có thể đang thực thi payload độc hại.
- Cordon runner pool/worker bị nghi ngờ; không cấp job mới.
- Revoke workload identity và registry/signing credentials của runner.
- Preserve runner disk/logs/metadata trước khi destroy nếu cần forensic.
- Kiểm tra base image, daemon, shared cache và host mounts.
- Xác định runner có truy cập metadata service, cloud API hoặc secret store không.
- Xoay credentials được runner truy cập trong cửa sổ nghi ngờ.
- Tạo runner pool sạch từ image đã xác minh.
- Kiểm thử clean runner bằng workload test trước khi mở lại build.

**Không tái sử dụng cache hoặc workspace từ runner bị compromise.** Nếu cần phân tích cache, snapshot riêng và không đưa vào build path mới.

## 15. Credential response: revoke và rotate theo phạm vi đã bị phơi nhiễm

Artifact/template độc hại có thể đọc credential trong CI, plugin runtime hoặc provisioning worker. Việc xóa artifact không thu hồi token đã sao chép.

### Credential có thể liên quan

- Package registry publish/read token.
- Signing key, KMS signer role hoặc attestation identity.
- Git app installation token, deploy key, webhook secret.
- CI runner workload identity/OIDC trust.
- Cloud service account, IAM role, Kubernetes service account.
- OAuth refresh/access token của integration.
- Secret manager access policy và database credential.
- Provisioning broker execution grant.
- Artifact registry replication credential.
- Human PAT nếu được lưu trong runner hoặc plugin config.

### Quy trình

1. Xác định artifact/process có thể đọc credential nào.
2. Xác định thời điểm credential có thể bị truy cập.
3. Revoke/disable token hoặc key theo incident severity.
4. Rotate secret/key và cập nhật consumer hợp lệ.
5. Cập nhật trust policy/issuer/audience nếu workload identity bị lạm dụng.
6. Kiểm tra access logs và provider audit để tìm usage bất thường.
7. Thu hồi grants đang hiệu lực và sessions có thể tiếp tục.
8. Xác minh credential cũ không còn được chấp nhận.
9. Không đưa secret mới vào runner hoặc artifact đang bị nghi ngờ.
10. Ghi credential owner, rotation status và evidence.

### Revoke trước, rotate sau?

Với token bị compromise, ưu tiên revoke/disable để ngăn tiếp tục sử dụng, sau đó cấp credential mới qua kênh sạch. Nếu credential là trust root dùng chung, phối hợp rollout key rotation và trust bundle; tránh vô tình làm mất khả năng xác minh artifact hợp lệ không liên quan.

## 16. Preserve evidence và chain of custody

Incident response cần đủ dữ liệu để xác định nguồn, hành động và ảnh hưởng. Điều tra có thể làm thay đổi timestamp, cache hoặc metadata nếu không bảo toàn trước.

### Evidence cần giữ

- Artifact gốc, digest và registry metadata.
- Template source, version history, commit/signature.
- Build logs, workflow definition, runner image/disk snapshot.
- Provenance, SBOM, signature, attestation và scan results.
- Package/cache/mirror metadata.
- Deployment records, runtime image IDs và process observations.
- IAM/provider audit, token/grant issuance và access logs.
- Catalog changes, plugin installation records và API calls.
- Network/DNS/egress telemetry có liên quan.
- Incident timeline, decisions, approvals và communications.

### Chain-of-custody record

- Evidence ID và mô tả.
- Người/identity thu thập.
- Source system và thời điểm thu thập.
- Hash trước/sau export.
- Storage location, encryption và access group.
- Mọi transfer/read/copy/analysis event.
- Tool/version dùng để phân tích.
- Retention/legal hold nếu có.

Không đưa evidence chứa secret vào ticket công khai hoặc chat rộng. Tách forensic access khỏi developer access; redact khi chia sẻ báo cáo.

## 17. Forensic analysis: tìm điều gì đã xảy ra mà không làm nhiễm môi trường sạch

Phân tích tĩnh thường là bước đầu. Dynamic analysis chỉ nên chạy trong sandbox được chuẩn bị cho incident.

### Câu hỏi điều tra

- Ai publish/modify component và từ identity nào?
- Source commit hoặc template version nào chứa thay đổi?
- Có thay đổi ngoài giờ, bypass review hoặc force push không?
- Builder/runner nào tạo artifact? Toolchain có bị thay đổi?
- Signing key nào ký? Key có dấu hiệu được dùng trái phép?
- Artifact có digest khác với release record?
- Payload thực thi lệnh/network nào?
- Có đọc secret, environment, filesystem hoặc metadata service?
- Có gọi API tạo resource, IAM binding, repository hay deploy?
- Có exfiltrate dữ liệu hoặc token?
- Có persistence trong runner/cache/plugin process?
- Có artifact/consumer nào khác cùng lineage?

### Nguyên tắc phân tích

- Bắt đầu từ evidence read-only và hash.
- Không mở artifact bằng tool tự động có thể execute hooks.
- Parse archive trong sandbox và giới hạn resource.
- Không dùng credential production khi dynamic analysis.
- Không kết nối sandbox vào production network.
- Ghi lại command/tool/input/output của forensic step.
- Tách kết luận đã xác minh khỏi giả thuyết.
- Cập nhật impact graph khi có evidence mới.

## 18. Đánh giá side effects: artifact có thể đã làm nhiều hơn điều nhìn thấy

Một template hook hoặc plugin có thể tạo side effect trước khi artifact bị phát hiện.

### Kiểm tra theo domain

| Domain | Cần tìm |
| --- | --- |
| Git/source | Repository, branch, deploy key, webhook, workflow change |
| Cloud/IAM | Role, policy, access key, service account, trust relationship |
| Kubernetes | Pod, Job, DaemonSet, secret, RBAC, admission change |
| Database | User, grant, schema, query, data export |
| Network/DNS | Public endpoint, firewall, route, DNS record |
| Secrets | Secret read, version access, rotation, binding |
| Registry | Image/package publish, tag move, replication |
| Catalog | Owner/metadata/status change, hidden service |
| CI/CD | Workflow run, artifact, runner change, cache write |
| External integration | OAuth grant, webhook target, ticket/comment/message |

### Side effect ledger

Mỗi finding nên có resource ID, provider/account, actor, timestamp, operation ID, action, expected owner, evidence và disposition. Không xóa resource ngay khi thấy lạ; có thể cần preserve, disable hoặc snapshot trước. Việc cleanup phải theo owner/data-retention policy.

## 19. Rebuild từ clean room: không tái sử dụng trust path bị nghi ngờ

Một artifact thay thế chỉ đáng tin nếu quy trình tạo ra nó không phụ thuộc vào thành phần đang bị nghi ngờ.

### Clean room checklist

- Source revision được xác minh từ repository/history sạch.
- Template source được khôi phục từ signed/verified revision.
- Dependencies được resolve từ registry/lockfile đáng tin và pin digest.
- Builder image/toolchain được xác minh độc lập.
- Runner pool mới, ephemeral, không dùng host/cache bị nghi ngờ.
- Build identity và signing identity mới hoặc đã rotate/verified.
- Secrets chỉ cấp tối thiểu qua clean broker.
- Network egress chỉ tới source/registry/evidence endpoints được phép.
- Không import generated scripts hoặc cache từ compromised workspace.
- Build logs và provenance được tạo trong environment sạch.
- SBOM gắn final digest và phản ánh artifact thực tế.
- Policy checks chạy trên generated output và final artifact.

### Clean source không phải chỉ là checkout lại branch

Nếu branch/tag/release đã bị force-push hoặc publisher bị compromise, phải đối chiếu commit history, protected branch, review approvals và backup/replica đáng tin. Xác định **known-good revision** dựa trên evidence độc lập. Khi không thể xác định, cần tái tạo từ source đã review hoặc thay component.

## 20. Xác minh artifact thay thế trước khi promote

Một build mới không tự trở nên đáng tin chỉ vì nó được tạo sau incident.

### Verification gate

1. Source/template revision là known-good và được review.
2. Builder identity/image nằm trong trusted set.
3. Dependencies được pin và không còn component bị revoke.
4. Build provenance gắn đúng source, builder và invocation.
5. SBOM subject khớp digest của final artifact.
6. Signature hợp lệ và signer chưa bị revoke.
7. Vulnerability/malware scan đạt policy.
8. Generated workflow/template output qua semantic policy.
9. Permission manifest/effective scope không tăng ngoài phê duyệt.
10. Functional, compatibility và security regression tests đạt.
11. Artifact digest được ghi vào release record bất biến.
12. Admission/deployment policy cho phép chính digest đó.

### Không dùng evidence cũ cho artifact mới

Mỗi rebuild tạo digest mới. SBOM, provenance, scan, signature và approval phải tham chiếu đúng digest/subject. Không copy attestation của artifact cũ sang bản mới, kể cả source code giống nhau.

## 21. Rebuild template và migrate generated repositories

Template có thể được sửa, nhưng các consumer đã sinh ra cần một chiến lược chuyển đổi riêng.

### Quy trình phát hành template sạch

1. Xác định known-good source revision.
2. Loại bỏ hook/script bị compromise và mọi dependency không tin cậy.
3. Review template permissions, network access và generated CI workflow.
4. Tạo template digest/version mới.
5. Sinh fixture repositories cho từng lựa chọn/runtime.
6. Parse và scan toàn bộ generated files.
7. Kiểm tra action references, job permissions, secret access và IaC plans.
8. Ký/attest template bundle từ builder/signing path sạch.
9. Publish vào catalog với trạng thái trusted/recommended.
10. Block template cũ ở scaffold API và direct download.

### Migration consumer

- Tạo baseline diff giữa template cũ và template sạch.
- Giữ code tùy biến của consumer.
- Patch các file bị ảnh hưởng: workflow, script, dependency, manifest và config.
- Tạo PR theo repository owner; không force-push.
- Với security-critical workflow, enforce policy ở organization/repository level trong lúc chờ merge.
- Chạy build và security checks từ clean runner.
- Ghi template digest mới và generated commit vào lineage.
- Xác minh deployment artifact mới đã chạy.

Một template version mới chỉ ngăn phát sinh consumer mới. **Nó không tự sửa repository hoặc artifact đã tạo từ version cũ.**

## 22. Thay thế plugin/action và kiểm soát permission

Plugin/action có thể thực thi trong control plane hoặc pipeline với quyền rộng. Reinstall bản mới mà giữ nguyên grant cũ có thể duy trì đường xâm nhập.

### Checklist thay thế

- Xác minh source, publisher, digest và provenance.
- So sánh API contract và permission manifest.
- Kiểm tra effective permissions của runtime/workflow.
- Tách read-only và write capability nếu có thể.
- Tạo installation identity mới theo scope cần thiết.
- Không kế thừa token/cache/config của installation bị compromise.
- Kiểm tra callback/webhook endpoint và OAuth redirect.
- Chạy contract, isolation và negative tests.
- Canary trên staging/tenant giới hạn.
- Revoke installation cũ, tokens và grants sau khi chuyển.
- Xác minh process/plugin loader không còn load bundle cũ.
- Lưu mapping installation cũ → replacement.

### Nếu không có replacement tương thích

Có thể tạm disable feature, chuyển thao tác sang manual approval hoặc dùng một capability khác. Không giữ plugin compromised hoạt động chỉ vì consumer đang phụ thuộc; cần đánh giá business continuity và residual risk ở cấp incident.

## 23. Runtime containment và thay thế deployment đang chạy

Artifact bị revoke có thể đã được pull vào node hoặc load vào process. Chặn registry pull không đảm bảo runtime dừng sử dụng.

### Các hành động runtime

- Xác định deployment/pod/process đang chạy digest bị ảnh hưởng.
- Isolate workload/network nếu có nguy cơ active exploitation.
- Disable plugin/extension loader hoặc feature path.
- Revoke service account, token và secret bindings có thể bị lộ.
- Snapshot/preserve evidence theo incident plan.
- Chọn replacement digest đã qua verification gate.
- Rollout theo wave và health criteria.
- Kiểm tra image ID thực tế trên node, không chỉ tag trong manifest.
- Restart process nếu component đã load vào memory.
- Xóa/cordon node cache hoặc runner image theo policy.
- Reconcile GitOps desired state và actual state.
- Xác minh không còn workload/replica/region offline dùng digest cũ.

### Không nhầm rollout request với runtime replacement

Một deployment controller báo success chưa chứng minh mọi replica đã thay. Theo dõi observed image digest, pod/container restart, plugin loaded version và node cache. Nếu agent offline, giữ trạng thái unknown.

## 24. Registry, mirror và cache cleanup

Một artifact có thể tồn tại ở registry chính, mirror vùng, package proxy, runner cache, node cache và offline bundle.

### Inventory nơi lưu

- Primary OCI/package registry.
- Replication/mirror theo region.
- Dependency proxy/cache.
- CI cache và build layer cache.
- Runner base image/VM snapshot.
- Kubernetes node image cache.
- Artifact bundle trong release storage.
- Developer local cache hoặc offline distribution.
- Backup/archive có retention.

### Thứ tự xử lý

1. Block digest/version tại admission và registry policy.
2. Dừng replication/promotion.
3. Giữ forensic copy bất biến trong quarantine.
4. Invalidate cache theo component/digest và trust tier.
5. Xác minh mirror đã nhận deny record.
6. Rebuild/re-publish replacement digest.
7. Chỉ purge bản không cần giữ sau khi evidence retention được xác nhận.
8. Scan lại cache/registry sau cleanup.
9. Theo dõi pull attempts của digest bị revoke.
10. Ghi cleanup completion theo từng location.

**Cache invalidation không thể thay revocation.** Một client offline hoặc node cache cũ vẫn có thể chạy artifact đã pull. Runtime admission/attestation policy cần kiểm tra digest ở thời điểm deploy/start khi kiến trúc hỗ trợ.

## 25. IaC và provisioning side effects: dừng apply, giữ state và đối soát provider

Template hoặc module bị compromise có thể đã tạo tài nguyên, cấp IAM, sửa network hoặc thay đổi state. Dừng pipeline là cần thiết nhưng không đủ để khôi phục hạ tầng.

### Hành động tức thời

- Pause plan/apply jobs dùng module hoặc provider bị nghi ngờ.
- Block module version/source ở registry và policy engine.
- Preserve IaC source, provider lockfile, plan artifacts, state snapshots và logs.
- Xác định runner/workload identity đã thực hiện provider calls.
- Revoke grant/role nghi bị lộ; kiểm tra provider audit.
- Tìm resource được tạo/sửa trong cửa sổ compromise.
- Không xóa state hoặc resource trước khi xác định ownership/data impact.
- Tạo clean module/provider path và review lại plan.

### State và plan

- State có thể chứa secret, resource IDs và dependency graph; bảo vệ như dữ liệu nhạy cảm.
- Không import state từ runner/cache bị compromise nếu chưa xác minh integrity.
- Giữ state version/lock metadata để điều tra.
- Plan cũ không còn được apply sau khi source, policy, provider hoặc trust state thay đổi.
- Re-plan từ clean workspace với provider/module đã pin.
- Review create/update/delete/replace, IAM/network exposure và resource drift.
- Approval gắn với plan hash, state version và exact target.
- Apply qua privileged executor sạch với grant ngắn hạn.
- Verify observed provider state và owner sau apply.

**Không chạy destroy hàng loạt để "làm sạch".** Một module độc hại có thể đã tạo resource hợp lệ xen lẫn resource độc hại; cần impact ledger và decision riêng cho từng nhóm.

## 26. Bảo vệ dữ liệu và xử lý secret có thể đã bị truy cập

Artifact/template compromise có thể dẫn tới đọc dữ liệu hoặc secret trước khi incident được khai báo. Việc thay image không thu hồi dữ liệu đã bị sao chép.

### Đánh giá data impact

- Component có quyền đọc catalog, source, artifact hoặc production data nào?
- Có quyền truy cập database, object storage, logs hoặc backup không?
- Secret manager path/version nào được workload đọc?
- Có dấu hiệu bulk read, export, unusual query hoặc egress không?
- Data classification và tenant nào bị ảnh hưởng?
- Có thể xác định record/object cụ thể đã truy cập không?
- Có retention/legal/privacy notification requirement không?

### Credential và data response

- Revoke access grants và rotate credential bị phơi nhiễm.
- Rotate database password/certificate hoặc chuyển sang workload identity.
- Revoke OAuth refresh tokens và webhook secrets.
- Kiểm tra key usage, secret version access và provider audit.
- Xác minh credential cũ không còn hiệu lực.
- Nếu data exposure có khả năng xảy ra, phối hợp privacy/legal theo policy nội bộ.
- Không ghi secret/data payload vào incident ticket.
- Lưu evidence về scope đã điều tra và giới hạn quan sát.

### Rotate theo dependency order

Một service có thể dùng secret cũ trong connection pool hoặc process cache. Khi rotate, xác định thứ tự cập nhật consumer, reload/restart và revoke bản cũ. Không đánh dấu hoàn tất chỉ vì secret manager đã tạo version mới.

## 27. Trust roots và signer compromise

Nếu signing key hoặc publisher identity bị compromise, cần xem xét mọi artifact được ký trong khoảng thời gian có thể bị ảnh hưởng. Không thể chỉ revoke artifact đã được scanner phát hiện.

### Phạm vi cần truy vết

- Key ID/certificate/issuer và thời gian key có thể bị lộ.
- Artifact, package, image, template và policy bundle đã ký.
- Attestation/provenance được tạo bởi signer hoặc builder identity liên quan.
- Registry, mirror và release records đã nhận evidence.
- Deployment đã consume artifact đó.
- Trust bundle/verification cache đang lưu public key hoặc certificate cũ.

### Rotation và trust bundle

1. Revoke key/identity theo incident authority.
2. Xác minh verifier đã nhận revocation.
3. Tạo key/identity mới trong clean control plane.
4. Cập nhật HSM/KMS policy, workload identity và signer authorization.
5. Tạo trust bundle version mới và phân phối tới verifier.
6. Re-sign chỉ artifact được rebuild/verify từ source sạch.
7. Không re-sign artifact cũ chỉ để làm chữ ký mới hợp lệ.
8. Test positive và negative verification với key mới/cũ.
9. Ghi mapping signer cũ → signer mới và affected artifact set.
10. Theo dõi verifier offline/cache chưa cập nhật.

**Chữ ký mới không làm sạch bytes cũ.** Phải xác minh artifact content và build lineage trước khi ký lại.

## 28. Thông báo cho developer và các bên liên quan

Thông báo quá sớm với kết luận chưa xác minh có thể gây hoang mang; thông báo quá muộn khiến consumer tiếp tục deploy artifact nguy hiểm. Dùng trạng thái và phạm vi rõ ràng.

### Nội dung thông báo ban đầu

- Incident ID và mức độ hiện tại.
- Component/template/artifact identity và digest/version đã biết.
- Trạng thái: suspected, quarantined, untrusted, revoked hoặc confirmed.
- Hành động platform đã thực hiện.
- Team/service/environment có thể bị ảnh hưởng.
- Việc developer cần tạm dừng hoặc thực hiện.
- Replacement/mitigation nếu đã được xác minh.
- Deadline/next update và support contact.
- Điều gì vẫn chưa rõ và cách cập nhật khi có evidence mới.

### Không thông báo như thể toàn bộ scope đã xác minh

Phân biệt affected, potentially affected và unknown. Không nêu tên consumer chưa có bằng chứng; không gửi payload độc hại hoặc secret trong thông báo. Nếu cần yêu cầu rotate credential, hướng dẫn qua kênh chính thức và không yêu cầu developer gửi token vào ticket.

### Các nhóm nhận thông tin

- Component maintainers và service owners.
- Platform/security/operations.
- Incident leadership và management theo severity.
- IAM/secret owners.
- Compliance/privacy/legal khi data impact yêu cầu.
- Vendor/provider nếu cần hỗ trợ hoặc revoke ở upstream.
- Developer community qua status page/catalog banner khi phù hợp.

## 29. Duy trì golden path trong thời gian incident

Một sự cố supply-chain không nên khiến developer phải tự tìm lệnh thay thế không được kiểm soát. IDP cần có fallback an toàn và thông báo trạng thái.

### Fallback options

- Ẩn template bị revoke và đề xuất template sạch đã verify.
- Tạm dừng scaffold mới nhưng vẫn cho đọc catalog và operation status.
- Chuyển capability có rủi ro sang approval/manual workflow.
- Dùng runner pool sạch cho build không liên quan.
- Dùng base image/channel đã xác minh.
- Giữ deploy của artifact không liên quan nếu policy và evidence cho phép.
- Cung cấp migration PR hoặc codemod đã review.
- Hiển thị blocked reason, affected scope và expected next step.

### Không tạo đường tắt không được bảo vệ

Đừng hướng developer copy script từ chat, tải artifact từ link tạm hoặc bỏ admission policy. Nếu emergency workaround cần thiết, phải có owner, scope, expiry, audit và cách quay lại golden path.

## 30. Tiêu chí phục hồi và mở lại dịch vụ

Containment thành công chưa có nghĩa incident đã phục hồi. Cần xác minh trust chain, runtime và authority chain.

### Recovery gate

- Source/template known-good được xác minh.
- Builder/runner pool sạch và identity đã được xác minh.
- Signer/publisher credentials đã rotate/revoke đúng scope.
- Artifact replacement có digest bất biến, provenance/SBOM/signature mới.
- Registry/mirror/cache đã áp deny với digest bị revoke.
- Template catalog và plugin loader không còn cấp artifact cũ.
- Consumer inventory đã được truy vấn; unknown scope được ghi nhận.
- Generated repositories có remediation path và owner.
- Runtime observed digest được xác minh ở mọi target online.
- Secret/grants có khả năng bị lộ đã revoke/rotate.
- IaC/provider side effects được đối soát.
- Health, functional và security regression checks đạt.
- Incident commander/security/platform owner phê duyệt mở lại theo policy.

### Reopen theo từng capability

Có thể mở lại build sạch trước, rồi scaffold template, plugin installation, release signing và production deployment theo từng lớp. Không cần bật toàn bộ hệ thống cùng lúc. Mỗi capability cần có **specific recovery gate** và evidence.

## 31. Rollback hay forward-fix khi artifact cũ cũng không đáng tin?

Rollback thường khôi phục nhanh behavior nhưng có thể quay lại artifact bị compromise. Với trust incident, rollback phải kiểm tra target digest và trust status.

| Điều kiện | Hướng xử lý |
| --- | --- |
| Bản trước known-good, tương thích và chưa bị revoke | Rollback có kiểm soát tới exact digest |
| Bản trước nằm trong cửa sổ compromise | Không rollback; forward-fix hoặc disable |
| Chỉ template mới bị lỗi, runtime artifact cũ sạch | Có thể giữ runtime, block scaffold và migrate repo |
| Signer bị compromise | Không tin artifact chỉ dựa trên chữ ký cũ; xác minh/rebuild |
| Database migration không đảo ngược | Forward-fix hoặc restore theo plan đã thử |
| Runtime compromise chưa rõ | Isolate/disable và điều tra trước khi mở lại |
| Replacement chưa sẵn sàng | Mitigate, reduce exposure và giữ block |

### Rollback record

- Source/digest đích và lý do.
- Trust status của artifact đích.
- Compatibility/data migration status.
- Permission/credential delta.
- Scope, owner và approval.
- Health/security verification sau rollback.
- Residual risk và next action.

Không dùng mutable tag hoặc "previous version" chung chung. Rollback là một thay đổi production cần audit và admission như deployment khác.

## 32. Incident closure: đóng theo evidence, không theo cảm giác

Incident có thể đóng containment nhưng vẫn còn remediation dài hạn. Nên tách trạng thái incident khỏi trạng thái từng consumer.

### Trạng thái gợi ý

- **Open:** đang xác minh và containment.
- **Contained:** không còn đường tiêu thụ mới đã biết; scope vẫn có thể unknown.
- **Investigating:** impact/credential/side effects đang được xác định.
- **Remediating:** replacement và consumer migration đang chạy.
- **Monitoring:** runtime đã thay thế nhưng theo dõi residual/late consumers.
- **Closed:** completion criteria đạt và residual risks được chấp nhận/ghi nhận.
- **Reopened:** có evidence mới hoặc phát hiện consumer chưa xử lý.

### Điều kiện đóng

- Root cause và compromise window được ghi lại.
- Affected/potential/unknown scope được mô tả.
- Revocation đã lan tới enforcement points hoặc ngoại lệ offline được quản lý.
- Credential rotation/revocation hoàn tất theo scope.
- Artifact/template replacement được verify.
- Runtime/consumer remediation có evidence hoặc owner/deadline rõ cho phần còn lại.
- Side effects được reconcile hoặc chuyển sang remediation case có owner.
- Evidence retention và access control đã thiết lập.
- Communications đã cập nhật.
- Follow-up actions có owner, due date và priority.
- Security/platform/service owners đồng ý theo closure policy.

Nếu một số consumer chưa thể quan sát, không tuyên bố zero impact. Có thể đóng incident điều phối khi risk residual được chuyển sang tracked remediation với owner và expiry, nếu policy cho phép.

## 33. Post-incident review và cải thiện hệ thống

Mục tiêu post-incident review là giảm khả năng tái diễn và giảm thời gian phát hiện/containment, không tìm người để đổ lỗi.

### Các câu hỏi

- Vì sao artifact/template được chấp nhận và phát hành?
- Guardrail nào không có hoặc bị bypass?
- Inventory/lineage có tìm được consumers nhanh không?
- Revocation propagation mất bao lâu?
- Credential nào bị expose và vì sao scope quá rộng?
- Build runner/cache có được cô lập đúng?
- Evidence nào thiếu hoặc khó truy xuất?
- Developer có biết phải làm gì trong incident?
- Golden path fallback có hoạt động?
- Recovery gate có rõ và thực tế?
- Có rollback về artifact không còn đáng tin không?
- Test/runbook nào cần thêm?

### Follow-up action

- Gắn owner, priority, due date và measurable outcome.
- Cập nhật template/plugin review và release policy.
- Tăng lineage/inventory coverage.
- Thêm revocation tests và cache/registry enforcement.
- Rút ngắn credential TTL và giảm permission.
- Cải thiện clean-room rebuild và evidence automation.
- Tạo consumer migration tooling.
- Diễn tập lại sau khi fix.

Không đóng follow-up chỉ vì tài liệu/runbook được cập nhật; cần test hoặc evidence chứng minh control hoạt động.

## 34. Tình huống A: template hook bị thay đổi và đã sinh hàng trăm repository

**Bối cảnh:** template tạo service có hook post-create. Một commit trái phép thêm lệnh tải script từ host bên ngoài. Template đã được dùng bởi nhiều team trong hai tuần; một số service đã deploy production.

### Điều tra và containment

- Block template digest/version ở catalog và scaffold API.
- Xác định compromise window từ source audit, publisher credential và registry history.
- Query template lineage để tìm generated repository/commit.
- Tìm pipeline run, artifact digest và deployment consumer của từng repo.
- Pause workflow bị ảnh hưởng và revoke credentials có thể bị hook đọc.
- Giữ template archive, generated samples, logs và provenance trong quarantine.

### Remediation

1. Khôi phục template từ known-good revision hoặc tạo template mới đã review.
2. Loại bỏ hook và kiểm tra mọi generated output.
3. Tạo migration PR cho workflow/script/config đã sinh.
4. Ưu tiên service production và repository có quyền deploy/provision.
5. Rebuild artifact từ clean runner và dependency source đã xác minh.
6. Rollout replacement digest, kiểm tra observed runtime.
7. Xác minh không còn pipeline dùng template cũ.
8. Giữ unknown lineage thành remediation item có owner.

**Bài học:** catalog chỉ là điểm phân phối; mỗi repository đã sinh là một consumer độc lập cần inventory và migration.

## 35. Tình huống B: publisher signing key bị lộ

**Bối cảnh:** signing identity dùng chung cho plugin, template và action. Security phát hiện key được sử dụng từ một workload không thuộc release pipeline. Chưa biết artifact nào là giả.

### Phản ứng

- Khai báo incident mức critical và revoke signer theo authority.
- Block promotion từ publisher/key bị ảnh hưởng.
- Query toàn bộ artifact được ký trong cửa sổ compromise.
- Kiểm tra build identity, provenance và source approvals độc lập.
- Tìm installation, repository, workflow và deployment đã consume.
- Preserve signature, transparency/audit records, registry metadata và key usage logs.
- Tạo key mới trong clean control plane, cập nhật verifier trust bundle.
- Rebuild artifact quan trọng từ source known-good và ký bằng identity mới.
- Không re-sign hàng loạt artifact cũ nếu chưa xác minh content.
- Theo dõi verifier/mirror/offline agents chưa nhận revocation.

### Quyết định khó

Nếu một artifact có chữ ký hợp lệ nhưng builder identity cũng nằm trong phạm vi compromise, chữ ký đó không chứng minh artifact sạch. Cần xác minh source/build lineage và có thể phải rebuild toàn bộ artifact trong cửa sổ ảnh hưởng.

## 36. Tình huống C: plugin đã chạy và có thể đọc secret production

**Bối cảnh:** plugin catalog có lỗ hổng thực thi code trong quá trình xử lý metadata. Plugin được cấp quyền đọc một số secret reference và ghi catalog trên shared control plane.

### Phản ứng

- Disable plugin loader hoặc isolate worker runtime.
- Chặn plugin digest và mọi phiên bản có chung source/build trust path.
- Revoke installation identity, OAuth token và secret access grant.
- Xác định secret path/version mà plugin identity đã đọc.
- Kiểm tra secret manager audit, egress và provider logs.
- Rotate credential theo thứ tự consumer dependency.
- Kiểm tra catalog changes, repository metadata và operation/resource side effects.
- Rebuild plugin từ source sạch, giảm scope quyền và chạy isolation tests.
- Canary ở staging, sau đó rollout theo instance.
- Xác minh process cũ đã dừng và grants cũ không còn hiệu lực.

**Bài học:** xóa plugin package không xóa token đã lấy hoặc side effect đã tạo. Authority chain cần xử lý riêng.

## 37. Tình huống D: artifact bị revoke nhưng một số node vẫn chạy image cũ

**Bối cảnh:** registry đã block digest, deployment manifest đã cập nhật, nhưng một số node bị partition vẫn chạy container từ image cache cũ.

### Hành động

- Đối chiếu desired digest với observed image ID ở từng node.
- Đánh dấu node offline là UNKNOWN, không coi đã thay thế.
- Cordon/isolate node theo risk và business continuity.
- Revoke runtime credentials/grants liên quan.
- Khi node reconnect, enforce admission/revocation check trước khi workload tiếp tục.
- Rebuild/redeploy replacement digest đã verify.
- Xác minh container cũ đã dừng, process/plugin memory không còn.
- Kiểm tra node cache và runner image theo retention/forensic policy.
- Ghi từng node/region vào recovery ledger.

### Bài học

Registry deny chỉ chặn pull mới ở registry đó. Runtime cache, offline node và already-loaded process cần enforcement riêng.

## 38. Acceptance tests cho trust incident lifecycle

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Template digest bị quarantine | Scaffold API và catalog install chặn version đó |
| Artifact digest bị revoke | Registry/admission/deploy gate deny theo exact digest |
| Mutable tag trỏ sang digest khác | Policy resolve digest và phát hiện thay đổi |
| Signer bị revoke | Verifier từ chối trust theo policy; artifact liên quan được truy vết |
| Builder bị nghi compromise | Provenance của builder không được tự coi là đủ; rebuild từ clean builder |
| Template đã sinh repo | Inventory tìm generated consumers và owner |
| Repo đã tùy biến | Migration tạo diff/PR, không force overwrite |
| CI workflow bị ảnh hưởng | Workflow bị block/disable và token scope được đánh giá |
| Plugin đã cài nhiều nơi | Tất cả installation được liệt kê, disable/revoke theo scope |
| Artifact đã chạy production | Runtime inventory tìm observed digest và rollout replacement |
| Node offline | State là UNKNOWN/PENDING, không báo đã remediated |
| Registry mirror chưa sync | Revocation propagation vẫn PENDING |
| Cache chứa digest bị revoke | Cache không được đưa lại vào build/deploy path |
| Runner bị compromise | Runner cô lập; cache/workspace không tái sử dụng |
| Signing key bị lộ | Key revoked, trust bundle mới được phân phối và test |
| Credential có thể bị đọc | Token/grant revoke, secret rotate và access logs được kiểm tra |
| IaC module tạo resource lạ | State được giữ, provider audit và side effects được đối soát |
| Cleanup resource nghi độc hại | Không destroy mù; owner/data/evidence được xem xét |
| Replacement artifact được build | Digest mới có SBOM/provenance/signature/evidence riêng |
| Artifact cũ được re-sign | Policy từ chối nếu chưa xác minh/rebuild content |
| Template mới publish | Generated fixture và semantic policy tests đạt |
| Plugin replacement tăng quyền | Permission delta cần review/approval mới |
| Runtime rollout hoàn tất | Observed digest/process version xác nhận ở từng target |
| Exception còn hiệu lực | Scope, owner, expiry và residual risk được hiển thị |
| Incident đóng | Root cause, scope, credential, runtime và follow-up có evidence |
| Consumer unknown | Không kết luận zero impact; owner/deadline theo dõi |
| Emergency workaround | Có scope, expiry, audit và đường quay lại golden path |

### Given–When–Then

**Given** template version bị xác định có hook độc hại, **when** developer tạo service mới, **then** scaffold API từ chối version đó và gợi ý template replacement đã verify.

**Given** một repository được sinh từ template bị compromise, **when** migration job tìm lineage, **then** repository được gắn owner, affected files và remediation status mà không ghi đè code tùy biến.

**Given** signing key bị revoke, **when** deployment admission kiểm tra artifact ký bởi key đó, **then** artifact không được chấp nhận chỉ dựa trên chữ ký cũ và consumer được đưa vào impact scope.

**Given** một node offline vẫn chạy digest bị revoke, **when** runtime inventory được tổng hợp, **then** node hiển thị UNKNOWN/PENDING và không được tính là đã remediated.

**Given** plugin có thể đã đọc production secret, **when** incident containment bắt đầu, **then** grant/token được revoke và secret rotation được theo dõi độc lập với việc uninstall plugin.

**Given** artifact replacement được build từ clean runner, **when** release gate đánh giá, **then** SBOM/provenance/signature phải gắn đúng digest mới và mọi policy checks phải đạt trước promote.

**Given** rollback request trỏ về digest nằm trong cửa sổ compromise, **when** deployment policy đánh giá, **then** rollback bị chặn hoặc yêu cầu emergency decision có scope/audit.

## 39. Diễn tập trust incident trước khi có sự cố thật

Runbook chỉ hữu ích nếu các nhóm có thể thực hiện trong thời gian mục tiêu. Tabletop và technical exercise nên kiểm tra cả quyết định lẫn enforcement.

### Tabletop exercise

- Giả lập template bị sửa trái phép và publisher credential bị lộ.
- Yêu cầu incident commander khai báo severity và scope.
- Tìm owner, repository, pipeline, artifact và runtime consumers.
- Quyết định block template, pause jobs và revoke credentials.
- Xác định evidence cần giữ trước cleanup.
- Thông báo developer theo trạng thái đã xác minh.
- Chọn fallback golden path và recovery gate.
- Đóng exercise với gaps, owner và due date.

### Technical exercise trong môi trường test

- Publish một test artifact digest riêng và đánh dấu revoked.
- Xác minh registry/admission/deployment gate chặn digest.
- Kiểm tra mirror/cache propagation.
- Tạo fixture repo từ template test rồi chạy migration.
- Revoke test signer và kiểm tra verifier.
- Chạy clean-room rebuild với runner/cache mới.
- Xác minh evidence gắn digest mới.
- Mô phỏng node offline và kiểm tra trạng thái UNKNOWN.
- Xác minh audit và timeline có thể truy vết.

Không sử dụng payload độc hại thật, credential production hoặc artifact của người dùng trong diễn tập. Dùng fixture và test identities có scope rõ.

## 40. Metrics cho containment và recovery

| Metric | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Time to declare | Detection tới incident declaration | Tín hiệu có được nâng cấp đúng lúc? |
| Time to contain | Declaration tới block ở các enforcement points | Artifact còn được tiêu thụ bao lâu? |
| Revocation propagation lag | Revocation phát hành tới từng verifier/registry/node xác nhận | Trust deny lan rộng nhanh không? |
| Impact discovery time | Declaration tới affected consumer inventory | Lineage có đủ không? |
| Consumer coverage | % consumers được xác định owner/digest/state | Còn vùng unknown nào? |
| Credential revocation time | Decision tới token/grant/key bị revoke | Authority chain còn mở bao lâu? |
| Secret rotation completion | % credential trong scope đã rotate và verify | Credential bị đọc có được thay? |
| Clean rebuild time | Containment tới artifact replacement đã verify | Khả năng phục hồi supply chain |
| Runtime replacement coverage | % target có observed digest mới | Deployment thực tế đã sạch chưa? |
| Quarantine bypass attempts | Pull/install/deploy attempts bị deny | Enforcement có đang hoạt động? |
| Residual vulnerable consumers | Số consumer chưa migrate/unknown | Rủi ro còn lại |
| Evidence completeness | % incident evidence fields có dữ liệu | Khả năng điều tra và audit |
| Recovery gate pass rate | % gate đạt trước reopen | Phục hồi có kiểm soát không? |
| Repeat incident rate | Incident lặp cùng root cause | Follow-up có hiệu quả? |
| Developer recovery effort | Thời gian/steps để quay lại golden path | IDP có hỗ trợ consumer tốt? |

Không tối ưu time-to-close bằng cách đóng incident trước khi runtime và credential được xử lý. Tách containment, remediation và closure metrics để thấy rõ tiến độ.

## 41. Checklist xử lý artifact/template không còn đáng tin cậy

- [ ] Có incident ID, severity, incident commander và security lead.
- [ ] Phân biệt suspected, quarantined, untrusted, revoked và confirmed compromised.
- [ ] Xác định exact component/version/digest và trust source.
- [ ] Block install/scaffold/publish/pull/promote/execute/deploy ở enforcement points liên quan.
- [ ] Quarantine immutable copy và bảo toàn metadata/evidence.
- [ ] Tìm compromise window, không chỉ thời điểm phát hiện.
- [ ] Truy vết source, template, dependency, builder, signer, registry và artifact lineage.
- [ ] Xác định repository, pipeline, plugin installation, service và runtime consumers.
- [ ] Đánh dấu unknown/offline consumers thay vì coi không bị ảnh hưởng.
- [ ] Dừng/isolate runner và pipeline bị nghi ngờ.
- [ ] Không tái sử dụng cache/workspace/runner image từ trust path bị compromise.
- [ ] Revoke signer, publisher, OAuth, workload identity, provider grants và tokens liên quan.
- [ ] Rotate secrets theo dependency order và verify credential cũ không còn hiệu lực.
- [ ] Preserve artifact, logs, state, registry events và chain of custody.
- [ ] Kiểm tra provider/IAM/network/database/catalog/CI side effects.
- [ ] Giữ IaC state; không destroy tài nguyên hàng loạt.
- [ ] Xác định known-good source revision và clean builder/toolchain.
- [ ] Rebuild/re-generate trong clean room, không dùng cache/secret cũ.
- [ ] Tạo SBOM/provenance/signature/scan evidence mới gắn exact digest.
- [ ] Review permission delta và semantic policy của generated output.
- [ ] Migrate repository đã sinh bằng diff/PR có review, không force overwrite.
- [ ] Thay plugin/action/template và revoke installation/grants cũ.
- [ ] Thay runtime deployment và xác minh observed digest/process.
- [ ] Chặn mirror/cache/offline path và theo dõi propagation lag.
- [ ] Có fallback golden path và thông báo developer rõ scope/next step.
- [ ] Rollback chỉ tới digest known-good; nếu không, forward-fix/disable.
- [ ] Recovery gate được duyệt trước khi mở lại từng capability.
- [ ] Incident closure dựa trên evidence, residual risk và owner/deadline.
- [ ] Post-incident actions có owner, priority, due date và test xác minh.
- [ ] Tabletop/technical exercise kiểm tra runbook và enforcement định kỳ.

## 42. Kết luận

**Xử lý artifact hoặc template bị xác định không còn đáng tin cậy** là một hoạt động phối hợp giữa security, platform, build/release, registry, IAM và service owners. Chặn một tag hoặc xóa một template chỉ xử lý điểm phân phối; nó không tự thu hồi token, xóa repository đã sinh, dừng process đang chạy hay đảo ngược side effect mà component có thể đã tạo.

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, phản ứng cần theo dõi toàn bộ trust chain, consumption chain và authority chain. IDP phải quarantine/revoke đúng digest, truy vết provenance và lineage, bảo toàn evidence, dừng runner/consumer bị ảnh hưởng, thu hồi credentials/grants, kiểm tra IaC và runtime side effects, rồi rebuild từ clean source/toolchain. Template mới cần migration cho repository đã sinh; artifact mới cần SBOM, provenance, signature và approval riêng; deployment chỉ được coi là phục hồi khi observed digest được xác minh.

Developer cần có thông báo rõ ràng, migration PR và golden path thay thế để tiếp tục công việc an toàn. Platform team cần recovery gate, revocation propagation, incident metrics và diễn tập để chứng minh khả năng phản ứng. **Quarantine để giữ bằng chứng, revoke để ngăn tiếp tục tin cậy, rebuild để tạo nguồn sạch và verify ở runtime để xác nhận phục hồi** là chuỗi hành động giúp IDP xử lý sự cố supply chain mà vẫn duy trì khả năng tự phục vụ có kiểm soát.
