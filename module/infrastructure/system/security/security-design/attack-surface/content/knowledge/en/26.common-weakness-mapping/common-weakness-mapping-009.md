# Software integrity failure: kiểm kê và bảo vệ tính toàn vẹn phần mềm

**Software integrity failure** xảy ra khi tổ chức không thể bảo đảm phần mềm, thành phần phụ thuộc, cấu hình triển khai hoặc bản cập nhật đang chạy đúng là nội dung đã được tạo, kiểm tra và phê duyệt. Sự cố có thể bắt nguồn từ source repository, build runner, dependency, package registry, artifact store, signing key, release pipeline, deployment controller, update mechanism hoặc môi trường runtime.

Trong quản lý bề mặt tấn công, software integrity không chỉ là kiểm tra checksum của một file. Cần bảo vệ toàn bộ chuỗi từ source đến build, đóng gói, ký, phân phối, triển khai và thực thi. Một artifact có chữ ký hợp lệ vẫn có thể không an toàn nếu signing key bị lạm dụng, source bị sửa trước khi build, dependency bị thay thế hoặc quy trình phê duyệt không đáng tin cậy. Ngược lại, một binary có hash đúng vẫn không chứng minh nó đến từ source và build process được tổ chức chấp nhận.

Bài học này hướng dẫn kiểm kê trust chain của phần mềm, nhận diện các điểm có thể làm thay đổi artifact ngoài ý muốn, xác minh provenance, thiết kế kiểm soát phòng ngừa và phát hiện, kiểm thử có phạm vi và quản lý remediation.

## 1. Software integrity trong bề mặt tấn công

Software integrity là mức độ tin cậy rằng code, dependency, artifact, firmware, configuration và update được sử dụng đúng phiên bản, đúng nguồn, không bị thay đổi trái phép và đáp ứng policy phát hành.

Một luồng phát hành điển hình:

~~~text
Source repository
  -> review and approval
  -> build environment
  -> dependency resolution
  -> compilation and packaging
  -> test and security checks
  -> artifact signing and provenance
  -> registry or distribution
  -> deployment or update
  -> runtime verification
~~~

Mỗi bước là một trust boundary. Nếu một bước bị kiểm soát, attacker có thể tác động đến output hoặc làm sai bằng chứng của bước tiếp theo.

Các đối tượng cần bảo vệ:

- Source code, build script, workflow và configuration.
- Dependency trực tiếp, dependency bắc cầu, plugin và compiler/toolchain.
- Build runner, container image và môi trường đóng gói.
- Binary, container image, package, firmware và mobile application.
- Artifact registry, package repository, mirror và CDN.
- Signing key, certificate, attestation và provenance statement.
- Deployment manifest, IaC, Helm chart và update metadata.
- Runtime image, loaded module, executable và policy.
- Backup, rollback package và recovery image.

### 1.1. Integrity khác với confidentiality và availability

| Thuộc tính | Câu hỏi chính | Ví dụ failure |
|---|---|---|
| Confidentiality | Ai có thể đọc? | Source hoặc signing key bị lộ |
| Integrity | Nội dung có bị thay đổi trái phép? | Artifact bị thay thế trước deploy |
| Availability | Dịch vụ có sẵn sàng? | Registry hoặc update service bị gián đoạn |
| Authenticity | Nội dung đến từ ai? | Package giả mạo publisher |
| Provenance | Nội dung được tạo bằng quy trình nào? | Artifact không có build record đáng tin |

Các thuộc tính liên quan nhưng không thay thế nhau. Mã hóa registry không chứng minh artifact đúng nguồn; chữ ký không bảo đảm code không có lỗi; checksum không xác minh ai tạo file; và build thành công không chứng minh build environment sạch.

### 1.2. Failure có thể xảy ra ở đâu?

Software integrity failure có thể đến từ:

- Source branch hoặc tag bị thay đổi ngoài quy trình.
- Pull request được merge mà thiếu review cần thiết.
- Build runner bị xâm nhập hoặc tái sử dụng workspace không sạch.
- Dependency bị typosquat, dependency confusion hoặc thay thế.
- Package registry/mirror trả về artifact khác dự kiến.
- Build script tải binary động không pin phiên bản.
- Signing key bị lộ hoặc signing service bị lạm dụng.
- Artifact được ghi đè sau khi ký.
- Deployment lấy tag mutable thay vì digest bất biến.
- Update client không xác minh chữ ký hoặc version.
- Rollback cài lại package cũ có lỗ hổng đã biết.
- Runtime cho phép module hoặc plugin không được phê duyệt.

## 2. Mô hình trust chain của phần mềm

Mỗi giai đoạn cần một chủ thể chịu trách nhiệm, một đầu vào xác định, một output có thể nhận diện và bằng chứng cho thấy các kiểm soát đã chạy.

~~~mermaid
flowchart LR
    A[Source and review] --> B[Trusted build environment]
    B --> C[Dependency and toolchain]
    C --> D[Build and package]
    D --> E[Test and security checks]
    E --> F[Sign and attest]
    F --> G[Artifact registry]
    G --> H[Deploy or update]
    H --> I[Runtime verification]
    J[Policy and identity] --> A
    J --> B
    J --> F
    J --> H
    K[Independent audit] --- B
    K --- F
    K --- H
    K --- I
~~~

Các trust boundary quan trọng:

- Developer workstation đến source repository.
- Pull request đến protected branch.
- Repository đến CI runner.
- Runner đến dependency registry và external service.
- Build output đến test/signing service.
- Signing service đến artifact registry.
- Registry đến deployment controller.
- Deployment controller đến production workload.
- Update server đến client/firmware.
- Runtime loader đến executable, library và plugin.

Một đường trust chỉ được coi là bảo vệ khi kiểm soát thực sự được enforce ở boundary đó và có evidence độc lập.

### 2.1. Source of truth

Xác định source of truth cho source, dependency lockfile, build definition, release manifest, artifact digest, signing identity và deployment configuration. Tránh để nhiều hệ thống cùng có quyền ghi mà không có quy tắc precedence.

Một tag Git có thể bị force-push; registry tag có thể trỏ sang digest khác; release page có thể hiển thị version nhưng deployment lại dùng image tag mutable. Cần xác định ID bất biến hoặc revision có thể xác minh cho mỗi output.

### 2.2. Build identity và runtime identity

Build job và runtime workload có mục đích khác nhau. Build identity có thể đọc source, dependency và signing request; runtime identity có thể truy cập dữ liệu hoặc dịch vụ nghiệp vụ. Không dùng một credential rộng cho cả hai giai đoạn.

Tách:

- Identity đọc source.
- Identity tải dependency.
- Identity build và publish artifact.
- Identity ký artifact hoặc tạo attestation.
- Identity deploy vào từng environment.
- Identity chạy workload sau triển khai.

## 3. Kiểm kê software supply chain

Inventory phải bao gồm cả thành phần do tổ chức phát triển và thành phần bên thứ ba. Một service nhỏ có thể phụ thuộc vào hàng trăm package bắc cầu, nhiều action CI, base image, compiler, build plugin và package mirror.

| Nhóm | Trường cần ghi nhận | Câu hỏi |
|---|---|---|
| Source | Repository, owner, branch, tag, commit | Code đến từ đâu? |
| Review | Reviewer, approval, protection rule | Ai cho phép thay đổi? |
| Build | Runner, image, toolchain, workflow | Code được build ở đâu? |
| Dependency | Name, version, source, digest | Thành phần nào được nạp? |
| Artifact | Package, image, binary, firmware, digest | Output bất biến nào được tạo? |
| Signing | Key, certificate, identity, policy | Ai xác nhận output? |
| Provenance | Builder, source revision, parameters | Có thể tái dựng nguồn gốc không? |
| Registry | Repository, access policy, immutability | Artifact được lưu và phân phối ra sao? |
| Deployment | Manifest, digest, environment, approver | Bản nào được cài? |
| Runtime | Loaded version, signature, attestation | Bản đang chạy có khớp không? |
| Recovery | Previous version, rollback package | Khôi phục có thể đưa lại bản lỗi thời không? |

Nguồn phát hiện gồm source control, CI/CD, package manager, SBOM, artifact registry, container registry, signing service, release system, endpoint inventory, cloud workload inventory, mobile distribution, firmware update platform và runtime telemetry.

### 3.1. Software bill of materials

SBOM mô tả thành phần phần mềm trong một artifact hoặc release. Nó hỗ trợ xác định dependency, version, supplier và quan hệ giữa package.

SBOM cần gắn với artifact digest và build/release identity. Một SBOM chung cho cả repository có thể không phản ánh dependency thực tế trong binary cuối cùng. Cần xác định format, completeness, generated time, tool/version và cách cập nhật khi artifact thay đổi.

SBOM không tự chứng minh dependency an toàn hoặc artifact không bị thay đổi. Dùng nó kết hợp với provenance, vulnerability data, policy và runtime inventory.

### 3.2. Dependency trực tiếp và bắc cầu

Ghi nhận cả dependency do developer khai báo và dependency được kéo vào gián tiếp. Package có thể được phân phối qua registry public, private registry, mirror, vendored source hoặc binary download.

Đối với mỗi dependency, xác định:

- Tên package và ecosystem.
- Version chính xác và immutable digest nếu có.
- Registry/source được phép.
- Lockfile và quy tắc update.
- Publisher hoặc namespace.
- License và owner nội bộ.
- Dependency bắc cầu.
- Quy trình xử lý package bị yanked, compromised hoặc abandoned.

## 4. Source repository và quy trình thay đổi

Repository là điểm đầu của trust chain. Nếu attacker có thể sửa source, workflow hoặc policy, các bước build/sign phía sau có thể tạo artifact hợp lệ về mặt kỹ thuật nhưng mang nội dung không được tổ chức phê duyệt.

Kiểm soát repository:

- Bật branch protection cho branch phát hành.
- Yêu cầu review độc lập và approval phù hợp.
- Bảo vệ CODEOWNERS cho workflow, build script và security policy.
- Hạn chế force push, delete branch/tag và bypass protection.
- Bắt buộc signed commit/tag khi policy yêu cầu.
- Audit quyền admin, bot token và deploy key.
- Tách quyền repository admin khỏi release approval.
- Review thay đổi submodule, Git LFS và external source.
- Quản lý secret scanning và credential revocation.
- Lưu lịch sử thay đổi không thể sửa bởi contributor thông thường.

### 4.1. Pull request và untrusted contribution

Pull request từ fork hoặc contributor chưa được tin cậy có thể chạy code trong CI. Nếu job nhận secret, write token hoặc network access rộng, code thử nghiệm có thể tác động đến registry, cache, deployment hoặc signing service.

Tách workflow kiểm thử không đặc quyền khỏi release workflow. Không cấp secret production cho job chạy trên code chưa được review. Giới hạn token permission, runner egress và quyền ghi cache/artifact. Review mọi thay đổi workflow vì workflow có thể thay đổi chính điều kiện bảo vệ.

### 4.2. Tag, release và branch identity

Tên tag hoặc version string không phải bằng chứng bất biến. Gắn release với commit hash, artifact digest và provenance. Hạn chế sửa tag sau phát hành; nếu cần thay release, tạo revision mới và lưu quan hệ supersede rõ ràng.

### 4.3. Repository ownership

Mỗi repository cần owner, backup owner và quy trình transfer. Repository không còn owner có thể chứa token, pipeline cũ hoặc quyền deploy còn hiệu lực. Đưa repository archived/decommission vào kiểm tra credential, webhook, runner và registry access.

## 5. Build environment và runner integrity

Build runner thực thi source, script, compiler, plugin và dependency. Nếu runner bị kiểm soát, attacker có thể thay output, lấy secret, giả mạo test result hoặc tạo provenance sai.

Kiểm kê:

- Hosted/self-hosted runner và image.
- Operating system, kernel và patch level.
- Build container, VM template và bootstrap script.
- Toolchain/compiler/linker/package manager.
- Network egress, proxy và DNS.
- Secret injection và token permission.
- Cache, workspace và artifact staging.
- Runner registration token và control plane.
- Build service account và signing request permission.
- Cleanup, snapshot và log retention.

Kiểm soát:

- Ưu tiên ephemeral runner cho build nhạy cảm.
- Tạo runner từ image đã kiểm tra và có digest.
- Làm sạch workspace, cache và credential sau job.
- Tách runner theo trust level và environment.
- Hạn chế network egress đến dependency registry và service được duyệt.
- Không chạy untrusted code trên runner có secret production.
- Pin toolchain và build image.
- Patch runner và giám sát drift.
- Không để runner tự cấp thêm runner hoặc thay policy quản trị.
- Lưu build log và attestation ở hệ thống độc lập.

### 5.1. Cache poisoning

Build cache có thể chứa object hoặc package được tái sử dụng giữa job. Nếu untrusted job có quyền ghi cache mà trusted release job sử dụng, output có thể bị thay đổi mà không chạy lại toàn bộ build step.

Tách cache theo repository, branch, trust level và toolchain. Kiểm tra key, access policy và nội dung cache; không dùng cache từ untrusted context cho release artifact nếu chưa xác minh.

### 5.2. Build isolation

Không để build process có quyền quản trị host hoặc truy cập secret ngoài nhu cầu. Dùng sandbox/container/VM phù hợp, filesystem tạm, network policy và giới hạn CPU/memory. Nếu build cần signing, gửi artifact digest đến signing service độc lập để service đánh giá policy trước khi ký.

## 6. Dependency và package integrity

Dependency có thể bị thay thế hoặc phân phối sai thông qua registry, namespace, mirror, version range, lockfile hoặc quá trình resolve. Rủi ro gồm typosquatting, dependency confusion, compromised maintainer, malicious update và package bị chiếm quyền publish.

Kiểm soát:

- Dùng private namespace rõ ràng cho package nội bộ.
- Khóa version và digest theo ecosystem.
- Cấu hình registry allowlist và source priority.
- Tránh fallback âm thầm từ private sang public registry.
- Review dependency mới và dependency có quyền chạy script.
- Pin action, plugin, base image và build tool.
- Verify checksum/signature khi ecosystem hỗ trợ.
- Theo dõi package owner, maintainer và trạng thái release.
- Quét dependency trực tiếp và bắc cầu.
- Có quy trình quarantine package bị nghi ngờ.

### 6.1. Version range và lockfile

Version range linh hoạt có thể kéo version mới trong lần build sau mà source không thay đổi. Dùng lockfile được commit và xác minh CI không tự thay đổi lockfile ngoài workflow update. Review diff dependency như thay đổi source code.

### 6.2. Dependency confusion

Nếu tên package nội bộ cũng có thể được resolve từ public registry, build có thể lấy nhầm package từ nguồn không được phép. Dùng namespace nội bộ, registry priority rõ, scope package và policy chặn nguồn ngoài. Không dựa vào package name đơn lẻ để xác định publisher.

### 6.3. Package lifecycle script

Package manager có thể thực thi script khi cài hoặc build. Hạn chế script không cần thiết; review package có install hook; chạy trong sandbox; và không cung cấp secret hoặc credential production trong giai đoạn resolve dependency.

## 7. Compiler, toolchain và build reproducibility

Compiler, linker, SDK, plugin và build tool là một phần của trusted computing base. Nếu toolchain bị thay thế, cùng source có thể tạo output khác nhau.

Kiểm kê:

- Compiler và version.
- SDK, linker, runtime và build plugin.
- Base image và operating system package.
- Build flags, environment variable và locale.
- Source generator, codegen và schema compiler.
- Toolchain download source và digest.
- Build script và environment bootstrap.
- Reproducibility requirement theo loại artifact.

Kiểm soát:

- Pin toolchain và xác minh source.
- Lưu version, digest và build parameters trong provenance.
- Dùng image/toolchain đã được phê duyệt.
- Hạn chế dynamic download trong build script.
- So sánh output khi cần reproducible build.
- Review thay đổi compiler, linker và build flag.
- Tách toolchain update khỏi feature release.
- Có quy trình xử lý toolchain bị compromise.

### 7.1. Reproducible build

Reproducible build là khả năng tạo output tương đương từ cùng source, dependency và build parameters trong môi trường được kiểm soát. Nó giúp phát hiện khác biệt không giải thích được giữa builder hoặc artifact.

Không phải mọi dự án đều có thể reproducible hoàn toàn. Ghi rõ điều kiện, nguồn không deterministic, timestamp hoặc build metadata. Nếu output khác nhau, điều tra nguyên nhân trước khi phát hành.

### 7.2. Build hermetic

Hermetic build giới hạn đầu vào để kết quả không phụ thuộc vào tài nguyên ngoài khai báo. Pin dependency, toolchain, environment và network source; ghi lại build parameter. Giảm việc build script tải file mới nhất từ URL không cố định.

## 8. Artifact integrity và immutability

Artifact là output được phân phối hoặc triển khai: binary, package, container image, firmware, mobile app, chart hoặc release bundle. Cần có định danh bất biến và quy trình ngăn ghi đè.

Kiểm soát:

- Tạo digest cho artifact và manifest.
- Dùng immutable tag hoặc content-addressed storage.
- Hạn chế overwrite/delete ở registry.
- Tách publish permission khỏi deploy permission.
- Lưu artifact trong registry được xác thực.
- Bảo vệ replication và mirror.
- Verify digest trước khi deploy.
- Ghi nhận artifact lineage và release metadata.
- Quản lý retention và legal hold cho evidence.
- Không triển khai artifact chỉ dựa vào tên hoặc tag mutable.

### 8.1. Digest và checksum

Hash xác định nội dung byte theo thuật toán đã chọn. So sánh digest có thể phát hiện thay đổi nếu digest kỳ vọng đến từ nguồn đáng tin. Nếu attacker có thể sửa cả artifact và file checksum, checksum đơn lẻ không giúp xác minh nguồn gốc.

Lưu digest trong signed manifest hoặc provenance được xác minh độc lập. Xác định thuật toán, canonical representation và phạm vi byte được hash.

### 8.2. Mutable tag

Container tag như latest hoặc production có thể được trỏ sang digest khác. Deployment nên tham chiếu digest bất biến; nếu dùng tag, controller phải resolve, ghi lại digest và enforce policy trước khi chạy.

### 8.3. Artifact replication

Registry mirror, CDN và cache có thể phân phối artifact. Xác minh digest sau replication; giới hạn quyền publish/delete; audit replication rule; và bảo vệ origin. Không cho cache hoặc mirror trở thành nơi tin cậy cao hơn nguồn gốc.

## 9. Code signing và key management

Code signing giúp xác nhận artifact được ký bởi identity sở hữu key và nội dung chưa thay đổi sau khi ký, theo semantics của hệ thống chữ ký. Nó không chứng minh code không có lỗi hoặc người ký có thẩm quyền phát hành artifact đó.

Thiết kế signing policy:

- Key owner và purpose rõ ràng.
- Tách key cho dev, test, staging và production.
- Ưu tiên hardware-backed key hoặc managed signing service.
- Không đặt private key trong source repository hoặc runner filesystem.
- Giới hạn signer identity và artifact scope.
- Yêu cầu provenance/build policy trước khi ký.
- Dual approval cho release có impact cao khi phù hợp.
- Audit mọi signing request và key administration.
- Rotation, revocation và compromise procedure.
- Verify chữ ký ở registry, deployer hoặc client trước khi sử dụng.

### 9.1. Tách signing authority

Build runner có thể yêu cầu ký nhưng không nên tự quản lý private key production. Signing service cần xác minh identity, repository, build workflow, branch, approval và artifact digest. Nếu policy không đạt, từ chối ký và ghi audit.

### 9.2. Certificate và trust store

Client cần biết certificate chain và trust anchor nào được chấp nhận. Kiểm tra certificate expiry, revocation, key usage, algorithm, hostname/publisher identity và rotation. Không dùng trust store rộng không cần thiết hoặc tắt verification khi có lỗi.

### 9.3. Key compromise

Khi nghi ngờ signing key bị lộ:

1. Ngừng signing bằng key liên quan.
2. Xác định thời điểm và phạm vi compromise.
3. Thu thập log signing request, build provenance và artifact digest.
4. Xác định artifact đã ký trong cửa sổ rủi ro.
5. Revoke certificate/key theo quy trình.
6. Tạo key mới và phân phối trust update an toàn.
7. Rebuild/re-sign artifact đã xác minh.
8. Kiểm tra client/runtime có từ chối key cũ không.
9. Lưu evidence và cập nhật trust policy.

## 10. Provenance và attestation

Provenance mô tả artifact được tạo từ source, builder, dependency và parameters nào. Attestation là bằng chứng có cấu trúc, thường được ký, để consumer kiểm tra claim về build hoặc kiểm thử.

Một provenance hữu ích nên ghi:

- Artifact digest.
- Source repository và commit/revision.
- Build workflow và builder identity.
- Build timestamp và invocation ID.
- Toolchain và dependency reference.
- Build parameters và environment.
- Test/security scan result reference.
- Signer identity và policy version.
- Subject và output artifact.
- Links đến evidence hoặc immutable record.

Consumer nên xác minh provenance theo policy thay vì chỉ kiểm tra attestation có tồn tại. Ví dụ, chấp nhận artifact chỉ khi builder nằm trong allowlist, source revision thuộc protected branch, workflow đã được phê duyệt và artifact digest khớp.

### 10.1. Provenance không đáng tin nếu builder không đáng tin

Attestation ký bởi builder bị compromise có thể mô tả sai sự thật. Cần bảo vệ builder identity, build environment, signing service và log. Với release quan trọng, cân nhắc independent rebuild hoặc verification từ môi trường riêng.

### 10.2. SBOM và provenance kết hợp

SBOM trả lời artifact gồm những thành phần nào; provenance trả lời artifact được tạo ra như thế nào. Gắn cả hai với cùng digest để consumer biết danh sách thành phần tương ứng đúng output đang triển khai.

## 11. Artifact registry và package distribution

Registry là nơi lưu và phân phối artifact. Rủi ro có thể đến từ quyền publish rộng, overwrite, token dài hạn, replication sai hoặc package source bị thay thế.

Kiểm soát:

- Repository/project riêng theo trust level và environment.
- Publish permission giới hạn theo pipeline identity.
- Deploy permission chỉ đọc artifact đã được phê duyệt.
- Immutable release và retention lock khi phù hợp.
- MFA/SSO cho quản trị registry.
- Audit push, pull, delete, overwrite và policy change.
- Quét malware, vulnerability và policy violation.
- Verify digest sau upload/download.
- Hạn chế anonymous access và public exposure.
- Kiểm tra registry mirror, proxy và cache.
- Có quy trình quarantine và yanking package.

### 11.1. Namespace và package ownership

Bảo vệ namespace nội bộ khỏi bị chiếm hoặc tái sử dụng. Xác định owner, publisher identity và quyền transfer package. Package không còn owner cần được archive hoặc quản lý ownership chính thức.

### 11.2. Retention và cleanup

Xóa artifact cũ có thể ảnh hưởng khả năng rollback hoặc điều tra; giữ vô hạn lại làm tăng bề mặt và chi phí. Định nghĩa retention theo loại artifact, release status, legal hold và recovery need. Việc xóa phải có audit và kiểm tra bản sao/mirror.

## 12. Deployment và release integrity

Deployment controller chuyển artifact thành trạng thái đang chạy. Nếu deployer dùng tag mutable, manifest không được review hoặc credential quá rộng, artifact đã ký vẫn có thể bị triển khai sai hoặc bị thay thế.

Kiểm soát:

- Deploy theo artifact digest.
- Verify signature và provenance trước khi deploy.
- Tách quyền publish, approve và deploy.
- Protected environment và approval theo criticality.
- Version hóa manifest, chart, config và IaC.
- Audit rollout, rollback, scale và image change.
- Enforce policy ở admission/deployment controller.
- Xác minh nguồn artifact từ registry được duyệt.
- Kiểm tra image digest thực tế sau deploy.
- Chặn workload không có metadata hoặc evidence bắt buộc.
- Ghi nhận actor, change ticket, revision và target.

### 12.1. Deployment configuration integrity

Artifact có thể đúng nhưng cấu hình chạy sai hoặc bị sửa. ConfigMap, environment variable, init script, sidecar, volume, startup command và feature flag có thể thay đổi behavior.

Bảo vệ cấu hình bằng review, versioning, policy, integrity check và audit. Gắn release với cả artifact digest và configuration revision.

### 12.2. Rollback integrity

Rollback có thể đưa lại artifact cũ bị compromise hoặc chứa lỗ hổng đã xử lý. Chỉ rollback về release đã được xác minh, kiểm tra signature/provenance và trạng thái vulnerability. Ghi nhận lý do, owner, thời gian và kế hoạch nâng lại phiên bản an toàn.

## 13. Software update mechanism

Update mechanism thường chạy với quyền cao và có thể cập nhật nhiều endpoint. Nếu update server, metadata, client hoặc signing key bị kiểm soát, attacker có thể phân phối code độc hại diện rộng.

Kiểm kê:

- Update server và distribution channel.
- Client updater, agent và trust store.
- Metadata/version manifest.
- Signing key/certificate và rotation.
- CDN, mirror và proxy.
- Rollout ring, canary và staged deployment.
- Rollback policy và anti-rollback state.
- Offline update và removable media.
- Firmware bootloader và recovery image.
- Update log và client verification result.

Kiểm soát:

- Ký cả package và metadata quan trọng.
- Verify signature trước khi cài.
- Ràng buộc version, product, platform và channel.
- Dùng anti-rollback hoặc version floor phù hợp.
- Bảo vệ update key và metadata signing key.
- Phân phối trust update qua quy trình xác minh độc lập.
- Canary/staged rollout và health check.
- Hỗ trợ revoke package hoặc metadata bị compromise.
- Ghi lại client version, digest và verification result.
- Không fallback sang HTTP/plaintext hoặc tắt signature khi server lỗi.

### 13.1. Anti-rollback

Anti-rollback ngăn thiết bị hoặc client cài lại phiên bản cũ không còn được chấp nhận. Cơ chế phải xử lý tình huống recovery hợp lệ, firmware lỗi và version counter bị mất. Cần có quy trình recovery được xác thực để tránh khóa thiết bị vĩnh viễn.

### 13.2. Firmware và secure boot

Firmware có thể chạy trước hệ điều hành và có quyền kiểm soát phần cứng. Kiểm tra secure boot chain, bootloader, firmware signing, rollback protection, recovery mode, debug interface và key storage. Bảo vệ cả quy trình update từ nhà sản xuất đến thiết bị.

## 14. Runtime integrity và drift

Sau deploy, artifact có thể bị thay đổi bởi local administrator, malware, plugin loader, package update, volume mount hoặc configuration management. Cần xác minh trạng thái runtime so với trạng thái được phê duyệt.

Kiểm soát:

- Image digest hoặc binary hash baseline.
- Runtime admission và workload attestation khi hỗ trợ.
- File integrity monitoring cho binary/config quan trọng.
- Module/driver/plugin allowlist.
- Secure boot và measured boot.
- Container image policy và read-only filesystem khi phù hợp.
- EDR/runtime detection và process lineage.
- Drift detection so với desired state.
- Alert khi executable, library hoặc config thay đổi ngoài change window.
- Reconciliation và redeploy từ artifact đã xác minh.

### 14.1. Desired state và observed state

Desired state là cấu hình được phê duyệt; observed state là trạng thái thực tế. So sánh hai trạng thái giúp phát hiện drift nhưng cần tránh ghi đè thay đổi hợp lệ trong incident hoặc maintenance. Gắn drift với owner, ticket và thời gian để phân biệt thay đổi được phép với thay đổi không rõ nguồn.

### 14.2. File integrity monitoring

Chọn file và registry key có tác động bảo mật cao, xác định baseline, owner, expected change window và cách xử lý. Không cảnh báo mọi file thay đổi giống nhau; ưu tiên executable, library, security config, boot component và audit policy.

## 15. Runtime loading, plugin và dynamic code

Ứng dụng có thể tải plugin, extension, script, module hoặc code từ nơi khác sau khi triển khai. Nếu cơ chế này không được kiểm soát, integrity của artifact ban đầu không còn đủ để bảo vệ runtime.

Kiểm soát:

- Allowlist publisher và plugin source.
- Verify signature/digest trước khi load.
- Pin version và kiểm tra compatibility.
- Tách quyền plugin khỏi process chính nếu có thể.
- Sandbox và giới hạn file/network access.
- Audit install, update, enable và disable.
- Không load code từ writable directory không tin cậy.
- Kiểm tra dynamic module search path.
- Review plugin permission và dependency.
- Có kill switch và quy trình revoke.

## 16. Configuration, policy và data integrity liên quan

Software integrity còn phụ thuộc vào configuration và policy mà phần mềm sử dụng. Một binary nguyên vẹn nhưng config bị sửa có thể mở debug mode, disable authentication, thay endpoint hoặc giảm kiểm soát.

Kiểm kê:

- Runtime config và environment variables.
- Feature flag và remote config.
- Policy bundle, rule engine và admission policy.
- Secret reference và certificate pinning.
- Startup script, init container và sidecar.
- Database migration và stored procedure.
- Service mesh policy và route config.
- Logging, monitoring và security agent config.

Kiểm soát:

- Version hóa config và policy.
- Phân quyền read/write/approve/publish.
- Verify signature hoặc digest cho policy bundle quan trọng.
- Review thay đổi có ảnh hưởng đến security control.
- Dùng immutable revision và rollback.
- Theo dõi effective config trên từng instance.
- Audit độc lập và cảnh báo khi policy bị disable.
- Không để app tự tải config từ endpoint chưa xác minh.

## 17. Database migration và schema change integrity

Migration script có thể thay đổi schema, trigger, stored procedure, role, permission hoặc dữ liệu. Nếu migration bị sửa hoặc chạy bằng identity quá rộng, nó có thể làm thay đổi trạng thái ứng dụng và dữ liệu.

Kiểm soát:

- Version hóa migration trong repository.
- Review script và query có side effect.
- Tách migration identity khỏi runtime identity.
- Giới hạn quyền và transaction phù hợp.
- Kiểm tra checksum/revision đã chạy.
- Audit người khởi tạo, approver và target database.
- Backup/restore plan trước thay đổi có impact lớn.
- Không cho application runtime tùy ý thực thi migration admin.
- Kiểm tra rollback và forward-fix strategy.
- Bảo vệ migration artifact và deployment job.

## 18. Security test và release gate

Test là một phần của trust chain nhưng không nên coi kết quả “pass” như bằng chứng duy nhất. Cần biết test chạy trên commit nào, artifact nào, tool/version nào và ai có quyền thay đổi kết quả.

Các lớp kiểm tra:

- Code review và static analysis.
- Dependency/SCA và license policy.
- Secret scanning.
- Build provenance và artifact signature.
- Unit/integration/system test.
- Dynamic analysis và security test có phạm vi.
- Container/image/firmware scan.
- SBOM generation và policy evaluation.
- Runtime smoke test và deployment verification.
- Manual approval theo release criticality.

Release gate cần xác định:

- Điều kiện bắt buộc và mức độ severity.
- Exception owner, reason và expiry.
- Evidence source và build/release identity.
- Artifact digest được kiểm tra.
- Người có quyền bypass và audit bypass.
- Điều kiện hủy release hoặc revoke artifact.

Không cho pipeline tự thay đổi policy gate để pass chính nó mà không có approval độc lập.

## 19. Detection và response cho integrity failure

Tín hiệu cần theo dõi:

- Protected branch, tag hoặc workflow bị thay đổi bất thường.
- Runner registration, image hoặc toolchain thay đổi.
- Dependency version/source drift ngoài update đã duyệt.
- Build từ commit không thuộc protected branch.
- Artifact digest khác giữa build, registry và deployment.
- Signing request từ identity hoặc runner không mong đợi.
- Certificate/key rotation hoặc revoke bất thường.
- Artifact bị overwrite/delete hoặc registry permission thay đổi.
- Deployment dùng tag mutable hoặc digest chưa được phê duyệt.
- Runtime hash, image hoặc config drift.
- Update client cài version không được chấp nhận.
- Secure boot, signature verification hoặc EDR bị disable.

### 19.1. Correlation theo trust chain

Kết hợp event theo repository, commit, build ID, artifact digest, signer, registry, deployment và runtime instance. Khi một digest xuất hiện ở runtime, phải truy ngược được build và source revision tương ứng.

Nếu artifact digest không khớp provenance hoặc registry event không khớp deployment record, xử lý như integrity incident cho đến khi xác minh được nguyên nhân.

### 19.2. Response workflow

1. Cô lập artifact hoặc release bị nghi ngờ khỏi kênh phân phối.
2. Ngừng deploy hoặc update tiếp theo.
3. Bảo toàn source, build log, runner image, registry audit và signing event.
4. Xác định digest, version, tenant và runtime instance bị ảnh hưởng.
5. Kiểm tra signing key, builder identity và dependency source.
6. Thu hồi key/token hoặc credential liên quan khi cần.
7. Rebuild từ source/revision đã xác minh trong môi trường sạch.
8. Verify signature, provenance và test trước khi phân phối lại.
9. Cập nhật trust store, revoke package hoặc block version.
10. Kiểm tra runtime drift và persistence.
11. Ghi lại root cause, affected release và remediation.
12. Theo dõi consumer đã cập nhật sang artifact hợp lệ.

### 19.3. Không chỉ thay artifact

Nếu build runner, signing key, registry permission hoặc deployment identity vẫn bị compromise, artifact mới có thể tiếp tục bị thay thế. Response phải xử lý nguyên nhân ở trust chain và xác minh mọi bản sao/phân phối liên quan.

## 20. Quản lý exception và emergency release

Có trường hợp cần phát hành khẩn cấp trước khi hoàn tất mọi kiểm tra. Exception phải giới hạn, có owner, reason, scope, expiry, compensating control và hậu kiểm.

Không cho bypass vô thời hạn. Bypass cần audit độc lập; signing/deploy authority phải biết artifact nào được phát hành theo exception. Nếu integrity verification không thể thực hiện, đánh giá tác động và sử dụng quy trình emergency riêng được phê duyệt.

## 21. Remediation và ưu tiên xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý |
|---|---|---|
| Build runner dùng lâu dài và chia sẻ | Runner compromise lan giữa project | Ephemeral runner, isolation, cleanup |
| Dependency không pin | Build thay đổi ngoài review | Lockfile, digest, registry allowlist |
| Signing key nằm trong runner | Key theft hoặc misuse | Managed signing service, hardware-backed key |
| Artifact registry cho overwrite | Artifact bị thay thế sau publish | Immutable release, digest verification |
| Deployment dùng mutable tag | Chạy sai artifact | Pin digest và verify provenance |
| Workflow untrusted nhận secret | Pipeline-to-production compromise | Tách workflow và secret scope |
| Không có provenance | Không truy được nguồn build | Signed attestation và evidence |
| Update client bỏ qua signature | Phân phối code trái phép | Mandatory verification, anti-rollback |
| Runtime không kiểm tra drift | Thay đổi sau deploy không phát hiện | Integrity monitoring và attestation |
| Rollback package không xác minh | Cài lại bản bị compromise | Verify rollback artifact và version policy |

Ưu tiên cao với signing key, build identity, artifact registry, release workflow, update mechanism và runtime trust anchor vì các thành phần này có thể ảnh hưởng đến nhiều sản phẩm cùng lúc.

### 21.1. Chọn điểm kiểm soát theo blast radius

Một kiểm soát tại signing service hoặc deployment admission có thể bảo vệ nhiều repository và workload. Ưu tiên điểm enforce có thể kiểm tra digest/provenance độc lập, sau đó giảm quyền ở source, runner, registry và runtime.

### 21.2. Xác minh sau remediation

Sau khi sửa:

- Build từ commit đã phê duyệt.
- Xác minh dependency và toolchain.
- Tạo SBOM và provenance mới.
- Ký artifact qua signing service.
- Publish vào immutable registry.
- Deploy theo digest.
- Xác minh digest runtime.
- Kiểm tra audit và alert.
- Thử từ chối artifact không có signature/provenance hợp lệ.
- Kiểm tra rollback chỉ dùng release đã xác minh.

## 22. Kiểm thử software integrity có phạm vi

Kiểm thử cần xác định repository, branch, builder, registry, signer, artifact, environment và runtime target. Dùng test key, test identity, package giả và môi trường non-production.

Các bước:

1. Đối chiếu source revision với release record.
2. Xác minh branch protection và approval.
3. Kiểm tra runner image, isolation và cleanup.
4. Kiểm tra dependency lockfile, registry source và digest.
5. Xác minh build parameters và toolchain version.
6. So sánh build output hoặc reproducibility khi hỗ trợ.
7. Xác minh SBOM gắn với đúng artifact digest.
8. Kiểm tra provenance builder, source và workflow.
9. Thử signing request từ identity không được phép trong môi trường test.
10. Thử thay đổi artifact sau signing và xác minh verification thất bại.
11. Kiểm tra registry immutability và quyền overwrite/delete.
12. Xác minh deployer từ chối artifact không đạt policy.
13. Kiểm tra update client từ chối signature/version không hợp lệ.
14. Xác minh runtime digest và file integrity baseline.
15. Kiểm tra rollback và anti-rollback behavior.
16. Mô phỏng revoke signing certificate/key trong test environment.
17. Kiểm tra audit từ source đến runtime có thể correlation.
18. Xác nhận log không chứa private key, token hoặc secret.

Không thử nghiệm với signing key production hoặc phát hành artifact thử nghiệm đến người dùng thật. Dùng key riêng, test registry, test device và rollout cô lập.

### 22.1. Negative test

Một release gate cần chứng minh cả trường hợp từ chối. Dùng artifact sai digest, sai signer, provenance thiếu builder hoặc source revision không được phê duyệt để xác nhận deployer/update client từ chối đúng cách.

### 22.2. Evidence

Lưu commit, build ID, toolchain, dependency lockfile, SBOM, artifact digest, provenance, signing event, registry record, deployment record và runtime verification. Loại bỏ secret khỏi evidence; giữ reference bất biến để có thể kiểm tra lại.

## 23. Attack path thường gặp

| Điểm bắt đầu | Điều kiện yếu | Đường tác động |
|---|---|---|
| Contributor sửa workflow | Workflow có production secret | Build job lấy credential hoặc tạo artifact trái phép |
| Runner bị compromise | Runner tái sử dụng và quyền rộng | Thay output hoặc lấy signing token |
| Package namespace bị chiếm | Dependency resolve từ registry không tin cậy | Malicious package vào build |
| Cache bị đầu độc | Trusted job dùng cache do untrusted job ghi | Build output thay đổi |
| Signing key bị lộ | Key dùng chung, không scope | Ký artifact giả |
| Registry cho overwrite | Publish permission rộng | Artifact bị thay sau review |
| Mutable image tag | Deployer không pin digest | Workload chạy image khác dự kiến |
| Update metadata bị sửa | Client không verify metadata | Phân phối update trái phép |
| Runtime plugin không kiểm tra | Dynamic code load từ nguồn tùy ý | Code ngoài release được thực thi |
| Rollback không kiểm tra | Package cũ không bị chặn | Hạ cấp về bản bị compromise |
| Build provenance giả | Builder/attestation key bị kiểm soát | Consumer tin output sai nguồn |
| Audit bị disable | Operator kiểm soát cả release và logging | Không phát hiện thay đổi chuỗi cung ứng |

## 24. Ví dụ policy cho software integrity

Ví dụ YAML dưới đây minh họa policy phát hành cho một service production. Các trường cần được điều chỉnh theo hệ thống thực tế.

~~~yaml
software_integrity_policy:
  application: billing-api
  environment: production
  owner_team: billing-platform

  source:
    repository: approved-repository
    protected_branch: main
    required_review_count: 2
    workflow_change_review: required
    force_push: prohibited

  build:
    runner: ephemeral-approved-image
    network_egress: registry-allowlist
    toolchain: pinned
    dependency_lockfile: required
    untrusted_code_secrets: prohibited
    workspace_cleanup: required

  dependencies:
    registry_allowlist:
      - internal-registry
      - approved-public-mirror
    immutable_version: required
    digest_verification: required
    transitive_inventory: required

  artifact:
    immutable_digest: required
    registry_overwrite: prohibited
    sbom: required
    provenance: required

  signing:
    identity: production-release-signer
    key_storage: managed-hardware-backed
    build_policy_verification: required
    signer_scope: approved-artifact-only
    audit: independent

  deployment:
    reference: digest
    verify_signature: required
    verify_provenance: required
    approval: required
    runtime_digest_check: required

  update:
    verify_package_signature: required
    anti_rollback: required
    staged_rollout: required
    invalid_signature_action: reject

  exception:
    owner: required
    reason: required
    expiry: required
    independent_approval: required
~~~

Policy khai báo không tự chứng minh được enforcement. Cần kiểm tra branch protection, runner permission, registry ACL, signing service, admission policy và runtime telemetry.

## 25. Ví dụ provenance và artifact reference

Ví dụ JSON sau minh họa metadata liên kết source revision, builder và artifact digest. Các giá trị chỉ mang tính giả định.

~~~json
{
  "subject": [
    {
      "name": "billing-api",
      "digest": {
        "sha256": "example-artifact-digest"
      }
    }
  ],
  "predicate": {
    "source": {
      "repository": "approved-repository",
      "revision": "commit-example-91bd"
    },
    "builder": {
      "id": "trusted-ephemeral-builder"
    },
    "build": {
      "workflow": "release-production",
      "invocation_id": "build-example-204"
    },
    "materials": [
      {
        "name": "approved-dependency-set",
        "digest": "example-material-digest"
      }
    ]
  }
}
~~~

Trong hệ thống thực tế, digest phải là giá trị được tính từ artifact thật; attestation cần chữ ký và policy xác minh signer. Không chấp nhận provenance chỉ vì JSON có cấu trúc đúng.

## 26. Vòng đời quản lý software integrity

1. **Đăng ký:** xác định repository, artifact, owner và consumer.
2. **Phân loại:** xác định criticality, blast radius và update channel.
3. **Thiết kế:** mô tả trust chain, builder, signer và verifier.
4. **Bảo vệ source:** branch protection, review và access control.
5. **Bảo vệ build:** runner isolation, dependency pinning và toolchain.
6. **Tạo evidence:** SBOM, test result và provenance.
7. **Ký:** signing service kiểm tra policy trước khi ký.
8. **Phân phối:** registry immutable và digest reference.
9. **Triển khai:** verify signature/provenance trước khi chạy.
10. **Giám sát:** runtime integrity, drift và update event.
11. **Ứng phó:** revoke key, quarantine artifact và rebuild sạch khi cần.
12. **Ngừng sử dụng:** thu hồi credential, archive evidence và xử lý release cũ.

Các thay đổi cần review gồm đổi repository owner, workflow, runner, compiler, dependency source, signing key, registry, update client, deployment controller hoặc trust store.

## 27. Checklist kiểm kê Software integrity failure

- [ ] Đã xác định source repository, owner và protected branch.
- [ ] Review, approval và CODEOWNERS được enforce.
- [ ] Workflow/build script có review riêng.
- [ ] Runner được cô lập, cập nhật và làm sạch sau job.
- [ ] Untrusted workflow không nhận production secret.
- [ ] Toolchain/compiler và build image được pin, xác minh.
- [ ] Dependency trực tiếp và bắc cầu được inventory.
- [ ] Registry source và namespace có allowlist.
- [ ] Lockfile và digest được kiểm tra trong CI.
- [ ] Build output có artifact digest bất biến.
- [ ] Registry ngăn overwrite trái phép và ghi audit.
- [ ] SBOM gắn với đúng artifact digest.
- [ ] Provenance xác định source, builder, workflow và parameters.
- [ ] Signing key được bảo vệ và scope theo release.
- [ ] Signing service kiểm tra policy độc lập.
- [ ] Deploy chỉ dùng artifact digest đã xác minh.
- [ ] Deployment approval tách khỏi quyền publish.
- [ ] Update client verify signature và version policy.
- [ ] Rollback package được xác minh trước khi cài.
- [ ] Runtime image/binary/config có kiểm tra integrity.
- [ ] Plugin và dynamic module có allowlist/signature.
- [ ] Audit từ source đến runtime có thể correlation.
- [ ] Có alert cho digest drift, signer change và audit gap.
- [ ] Có quy trình key compromise và artifact quarantine.
- [ ] Có negative test chứng minh artifact sai bị từ chối.
- [ ] Có thể truy ngược runtime instance về source revision và build.

## Kết luận

Software integrity failure có thể xuất hiện ở source, review, runner, dependency, toolchain, artifact, signing, registry, deployment, update hoặc runtime. Bảo vệ một checksum hay một bước ký riêng lẻ không đủ để bảo đảm toàn bộ chuỗi. Cần inventory mọi thành phần và trust boundary; giới hạn quyền source/build/sign/deploy; pin dependency và toolchain; tạo SBOM, provenance và digest bất biến; ký qua dịch vụ được bảo vệ; xác minh trước deploy/update; theo dõi runtime drift; và chuẩn bị quy trình revoke key, quarantine artifact, rebuild và phục hồi. Khi mỗi bước có identity, policy và evidence có thể xác minh độc lập, tổ chức mới có thể chứng minh phần mềm đang chạy bắt nguồn từ quy trình phát hành được phê duyệt.

