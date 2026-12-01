# Xác minh nội dung và quyền thực thi trước khi đưa thành phần vào nền tảng

## 1. Vì sao cần kiểm tra trước khi chấp nhận một thành phần?

Internal Developer Platform (IDP) thường cho phép các nhóm đưa nhiều loại thành phần vào quy trình phát triển: project template, plugin, CI action, build tool, container image, Helm chart, Terraform module, operator, script tự động hóa và extension cho portal. Những thành phần này có thể chứa mã được thực thi, cấu hình có quyền truy cập tài nguyên hoặc chỉ dẫn khiến hệ thống thực hiện hành động thay mặt người dùng.

Một template có thể thêm pipeline với quyền đọc secret; một plugin có thể chạy script trong integration worker; một container image có thể chứa binary không rõ nguồn; một Terraform module có thể tạo IAM role rộng hơn nhu cầu; một action trong CI có thể đọc token của job và gửi ra endpoint bên ngoài. Vì vậy, chỉ kiểm tra tên, phiên bản hoặc việc tải thành phần thành công chưa đủ để quyết định có cho phép nó tham gia nền tảng hay không.

Trước khi đưa thành phần vào catalog hoặc cho phép thực thi, IDP cần xác minh hai khía cạnh gắn liền nhau:

- **Nội dung (content):** thành phần đến từ đâu, có đúng artifact được công bố không, chứa những gì, được tạo ra như thế nào và có đáp ứng yêu cầu bảo mật/pháp lý không.
- **Quyền thực thi (execution permissions):** thành phần sẽ chạy ở đâu, dưới danh tính nào, có thể đọc/ghi tài nguyên nào, truy cập mạng nào và có thể tác động tới ai.

Một artifact có chữ ký hợp lệ vẫn có thể yêu cầu quyền quá rộng. Ngược lại, một script có quyền giới hạn vẫn không nên được chạy nếu nguồn và nội dung không đáng tin. IDP cần đánh giá cả tính toàn vẹn của artifact lẫn phạm vi tác động khi nó được thực thi.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, quy trình admission phải tạo ra quyết định có thể giải thích: thành phần được chấp nhận, bị từ chối, được cách ly để đánh giá thêm hay được chấp nhận có điều kiện. Quyết định cần gắn với digest, nguồn, phiên bản policy và môi trường sử dụng.

## 2. Xác định thành phần và ranh giới tin cậy

Trước tiên, cần phân loại thành phần vì mỗi loại có cách kiểm tra và khả năng tác động khác nhau.

| Loại thành phần | Ví dụ | Khả năng tác động |
|---|---|---|
| Template | Service scaffold, repository template, project generator | Sinh source, pipeline, cấu hình và dependency |
| Plugin/extension | Portal plugin, Backstage-like extension, IDE integration | Chạy code, đọc metadata, gọi API hoặc hiển thị dữ liệu |
| CI action/build task | Pipeline action, build plugin, custom runner step | Đọc source, token, artifact và secret trong job |
| Container image | Base image, application image, sidecar | Chạy process với filesystem, network và runtime identity |
| IaC module | Terraform module, Pulumi package, Helm chart | Tạo/sửa IAM, network, compute, storage và policy |
| Operator/controller | Kubernetes operator, deployment controller | Reconcile resource và gọi Kubernetes/cloud API |
| Script/automation | Bootstrap script, migration tool, maintenance job | Thực thi lệnh và thay đổi trạng thái hệ thống |
| Binary/CLI | Scanner, deployment CLI, internal utility | Chạy với quyền của user hoặc runner |

Một thành phần có thể bao gồm nhiều loại khác nhau. Template có thể tham chiếu container image, pipeline action và IaC module. Admission cần đánh giá dependency tree và các artifact được kéo theo, không chỉ file đầu vào đầu tiên.

### 2.1. Phân biệt publisher, source và runtime owner

Ba vai trò này có thể khác nhau:

- **Publisher:** tổ chức hoặc cá nhân phát hành thành phần.
- **Source owner:** nhóm quản lý source code và quy trình build.
- **Runtime owner:** nhóm chịu trách nhiệm khi thành phần được triển khai hoặc chạy trong IDP.

Một vendor có thể publish binary, platform team có thể đóng gói thành image nội bộ và service team là runtime owner. Cần giữ liên kết giữa các vai trò để biết ai có thể xác nhận nội dung, ai quản lý build và ai chịu trách nhiệm khi thành phần gây sự cố.

### 2.2. Ranh giới tin cậy không đồng nghĩa với vị trí mạng

Thành phần nằm trong registry nội bộ chưa chắc an toàn; registry nội bộ có thể lưu artifact được mirror từ nguồn ngoài hoặc artifact được upload bởi người dùng. Thành phần chạy trong cluster nội bộ vẫn có thể là mã không tin cậy. Trust cần dựa trên identity, provenance, policy và kiểm soát thực thi, không chỉ dựa vào hostname hoặc vị trí mạng.

## 3. Quy trình intake và admission cho thành phần mới

Một quy trình admission rõ ràng giúp mọi loại thành phần được kiểm tra theo mức rủi ro tương ứng.

Các bước cơ bản:

1. **Register:** người yêu cầu khai báo thành phần, mục đích, owner, source và môi trường dự kiến.
2. **Resolve:** hệ thống tải metadata và dependency từ nguồn được phép, khóa phiên bản và digest.
3. **Verify origin:** xác minh publisher, repository, registry, chữ ký và provenance nếu có.
4. **Inspect content:** quét malware, vulnerability, license, secret, cấu hình nguy hiểm và dependency.
5. **Assess permissions:** phân tích quyền cần thiết và so sánh với policy theo loại workload.
6. **Test isolation:** chạy kiểm tra trong sandbox hoặc môi trường không có quyền production.
7. **Review:** owner, platform/security reviewer phê duyệt theo mức rủi ro.
8. **Admit or reject:** lưu quyết định và đưa artifact đã xác minh vào catalog/registry được phép.
9. **Enforce at use time:** kiểm tra lại digest, attestation, policy và environment khi build/deploy/run.
10. **Monitor and revoke:** theo dõi thay đổi, phát hiện rủi ro mới và thu hồi quyền khi cần.

```mermaid
flowchart TD
    A[Register component and owner] --> B[Resolve source, version and digest]
    B --> C[Verify publisher, signature and provenance]
    C --> D[Inspect content, dependencies and license]
    D --> E[Assess requested execution permissions]
    E --> F[Sandbox and test]
    F --> G{Admission policy}
    G -->|Reject| H[Record reason and block]
    G -->|Quarantine| I[Restricted review environment]
    G -->|Approve| J[Publish verified artifact and attestation]
    I --> G
    J --> K[Re-verify at build/deploy/runtime]
    K --> L[Monitor, review and revoke when needed]
```

Admission là một quyết định có thời điểm và phạm vi. Thành phần được chấp nhận cho development không tự động được phép chạy trong production hoặc trong privileged runner.

## 4. Xác minh nguồn và danh tính publisher

Nguồn tải là một phần của bằng chứng. Cần xác định artifact được lấy từ repository, package registry hoặc release channel nào; publisher có đúng là bên được tin cậy không; và artifact có bị thay thế giữa lúc review với lúc thực thi không.

Các kiểm tra nên có:

- Repository hoặc registry nằm trong danh sách nguồn được phép.
- Namespace/package name đúng, tránh dependency confusion và typosquatting.
- Publisher identity được xác minh bằng cơ chế của hệ sinh thái.
- Repository owner và branch/tag protection đáp ứng policy.
- Release được gắn với commit hoặc source revision cụ thể.
- Artifact digest được ghi nhận sau khi resolve.
- Redirect hoặc mirror không đưa quá trình tải sang nguồn ngoài phạm vi.
- Metadata về license, maintainer và support status có thể truy vết.

Không nên tin một artifact chỉ vì tên package giống tên dự án nổi tiếng. Với package ecosystem có namespace, cần kiểm tra cả namespace và publisher. Với artifact nội bộ, cần xác định ai có quyền publish và quy trình review trước khi artifact được đưa vào trusted registry.

## 5. Digest, checksum và tính bất biến của artifact

Digest là định danh nội dung dựa trên hàm băm mật mã. Nó giúp xác định chính xác artifact đã được kiểm tra và artifact đang được tải hoặc thực thi có cùng nội dung hay không.

Ví dụ, container image có thể được tham chiếu bằng digest:

```text
registry.example/platform/base-runtime@sha256:0123456789abcdef...
```

Tag như `stable`, `latest` hoặc `v2` có thể được di chuyển sang nội dung khác. Tag hữu ích cho discovery, nhưng quyết định admission và deployment cần gắn với digest bất biến. Khi tag được cập nhật, pipeline phải resolve digest mới và thực hiện kiểm tra lại.

Checksum chỉ chứng minh nội dung khớp với giá trị checksum được đối chiếu. Nếu checksum và artifact cùng đến từ một nguồn bị compromise, attacker có thể thay cả hai. Vì vậy, digest cần được liên kết với chữ ký hoặc provenance từ một trust root được xác minh độc lập.

## 6. Chữ ký số và trust root

Chữ ký số giúp xác minh artifact hoặc attestation được ký bởi identity sở hữu private key tương ứng và nội dung chưa bị thay đổi sau khi ký. Quy trình xác minh cần kiểm tra cả chữ ký lẫn danh tính signer và policy tin cậy.

Các câu hỏi cần trả lời:

- Ai được phép ký loại artifact này?
- Khóa hoặc identity ký được quản lý và bảo vệ như thế nào?
- Chứng thư còn hiệu lực và có nằm trong trust chain được chấp nhận không?
- Chữ ký có bao phủ đúng digest của artifact không?
- Artifact có được ký trong build workflow được phép không?
- Có bằng chứng key compromise hoặc revoke không?
- Policy có yêu cầu transparency log hoặc timestamp không?

### 6.1. Chữ ký không thay thế kiểm tra nội dung

Chữ ký hợp lệ chứng minh nguồn gốc theo trust policy và tính toàn vẹn; nó không chứng minh artifact không có malware, vulnerability hoặc hành vi nguy hiểm. Một publisher đáng tin vẫn có thể phát hành lỗi hoặc bị compromise. Do đó, signature verification cần đi cùng content scanning, provenance review và permission assessment.

### 6.2. Quản lý trust root và khóa ký

Trust root phải có owner, quy trình tạo/rotate/revoke và kiểm soát truy cập. Private signing key không nên được mount vào mọi build job. Ưu tiên signing service hoặc workload identity có quyền ký theo pipeline đã được xác minh.

Khi khóa ký bị compromise, cần xác định artifact được ký trong khoảng thời gian ảnh hưởng, thu hồi trust, đánh giá lại chữ ký và rebuild/re-sign theo quy trình. Không nên tự động tin mọi artifact cũ chỉ vì chữ ký từng hợp lệ.

## 7. Provenance và bằng chứng quy trình build

Provenance mô tả cách artifact được tạo: source revision, builder identity, build process, parameters và các dependency liên quan. Nó giúp người nhận xác định artifact có được tạo từ source và pipeline được phép hay không.

Một provenance record có thể bao gồm:

- Subject artifact và digest.
- Source repository và commit revision.
- Builder identity và workflow reference.
- Build environment/toolchain version.
- Dependencies và materials được sử dụng.
- Tham số build có ảnh hưởng tới output.
- Thời điểm và kết quả build.
- Chữ ký/attestation identity.

Các framework như SLSA và in-toto cung cấp mô hình và định dạng để mô tả mức đảm bảo của build/provenance và chuỗi bước. Khi áp dụng, tổ chức cần xác định yêu cầu cụ thể theo risk; không chỉ thêm nhãn “SLSA” vào artifact mà không có bằng chứng tương ứng.

### 7.1. Reproducible build

Reproducible build giúp một bên khác tái tạo artifact từ source và môi trường build đã khai báo để so sánh kết quả. Điều này tăng khả năng phát hiện build không nhất quán hoặc artifact bị thay đổi. Tuy nhiên, không phải mọi hệ sinh thái đều hỗ trợ reproducibility hoàn toàn; cần công bố giới hạn và xác minh phần nào có thể tái tạo.

### 7.2. Build identity và source protection

Build runner có thể đọc source, dependency và secret. Provenance chỉ có giá trị nếu builder identity được bảo vệ và pipeline không cho code không tin cậy sửa bước ký hoặc tự khai provenance. Cần tách job build/test với job ký/publish, dùng protected workflow và hạn chế token.

## 8. SBOM và phân tích dependency

Software Bill of Materials (SBOM) mô tả thành phần có trong artifact. Nó hỗ trợ phát hiện dependency, license và vulnerability, đồng thời giúp xác định phạm vi ảnh hưởng khi có advisory mới.

Khi admission, cần xem:

- SBOM có gắn đúng artifact digest không?
- SBOM được tạo từ artifact thực tế hay chỉ từ manifest nguồn?
- Có dependency bắc cầu, binary hoặc package hệ điều hành không?
- Component có định danh ổn định như Package URL (purl) không?
- Metadata version, supplier và relationship có đủ không?
- SBOM có chữ ký/attestation hoặc nguồn phát hành đáng tin không?
- Có sự khác biệt giữa SBOM và nội dung artifact được quét không?

SBOM không phải chứng nhận an toàn. Nó là inventory để các công cụ và người vận hành đánh giá nội dung. Cần kết hợp scanner, policy về license, vulnerability và nguồn component.

## 9. Kiểm tra nội dung và hành vi nguy hiểm

Content inspection cần tùy theo loại artifact. Một container image, template và IaC module có rủi ro khác nhau.

Các nhóm kiểm tra có thể gồm:

- Malware và file thực thi không mong đợi.
- Vulnerability trong package, OS layer và runtime.
- Secret, token, private key hoặc credential bị nhúng.
- License và nghĩa vụ phân phối.
- Script cài đặt, lifecycle hook và command được thực thi.
- Cấu hình mở network, privileged mode hoặc host access.
- Dependency từ registry không được phép.
- Binary không có source/provenance phù hợp.
- Obfuscated code, dynamic download hoặc tự cập nhật không kiểm soát.
- Template chứa pipeline có quyền vượt quá mục đích.

Một scanner không thể chứng minh thành phần hoàn toàn an toàn. Kết quả cần được kết hợp với review source, behavior analysis, sandbox test và policy. Nếu công cụ không thể kiểm tra một loại nội dung, cần ghi rõ phạm vi chưa được xác minh.

## 10. Xác minh template và project generator

Template thường được xem là file khởi tạo, nhưng nó có thể tạo ra nhiều thành phần có quyền thực thi: workflow CI, dependency, container build, IaC, script bootstrap và cấu hình identity.

Trước khi công bố template, cần kiểm tra:

- Source và maintainer được xác minh.
- File được sinh ra không chứa secret hoặc token.
- Dependency và package source được pin/allowlist phù hợp.
- Pipeline không cấp quyền production mặc định.
- Script setup không chạy lệnh tùy ý từ input chưa validate.
- IaC không tạo IAM wildcard, public endpoint hoặc network rule quá rộng.
- Default về encryption, logging, resource limits và identity đáp ứng baseline.
- Template có version, owner, changelog và deprecation policy.
- Output mẫu được build/test trong môi trường sạch.

Template cần được kiểm tra cả nội dung ban đầu lẫn output sau khi áp dụng biến đầu vào. Một template an toàn có thể sinh cấu hình nguy hiểm nếu người dùng truyền tên project hoặc URL không được validate.

## 11. Xác minh plugin, extension và CI action

Plugin và action thường được thực thi trong process có quyền truy cập token hoặc dữ liệu của host. Cần hiểu rõ API mà chúng gọi, quyền filesystem, network và khả năng đọc environment variables.

### 11.1. Plugin/extension

Kiểm tra:

- Publisher và package identity.
- Source, release artifact, signature và provenance.
- Permission manifest và API scope.
- Dữ liệu portal mà plugin có thể đọc hoặc sửa.
- Network destination và telemetry gửi ra ngoài.
- Cơ chế update, auto-update và rollback.
- Cách cô lập plugin lỗi hoặc bị compromise.

Không cho plugin có quyền truy cập toàn bộ catalog hoặc secret store nếu chức năng chỉ cần đọc metadata của một service. Plugin có thể hiển thị trong portal nhưng backend vẫn phải enforce authorization; không tin kiểm tra quyền chỉ nằm trong client.

### 11.2. CI action và build plugin

CI action có thể chạy với token của job. Trước khi cho phép, cần pin action theo commit SHA hoặc digest khi nền tảng hỗ trợ, xác minh publisher, review source và kiểm tra quyền token. Tránh dùng tag mutable cho action có quyền truy cập repository secret.

Build plugin cũng cần được kiểm tra vì nó có thể chạy trong process build, đọc source và can thiệp artifact. Không chạy plugin từ pull request không tin cậy trong runner có credential publish hoặc deploy production.

## 12. Xác minh container image, Helm chart và IaC module

### 12.1. Container image

- Xác minh registry, publisher, digest, signature và provenance.
- Quét OS package, runtime dependency và binary.
- Kiểm tra user mặc định, entrypoint, capabilities và filesystem.
- Kiểm tra image không yêu cầu privileged mode hoặc host mount nếu không có lý do.
- Kiểm tra base image và build process.
- Chạy image trong sandbox với network và secret bị giới hạn.
- Chỉ promotion digest đã được admission chấp nhận.

### 12.2. Helm chart và Kubernetes manifest

- Render chart với values thực tế để kiểm tra output.
- Phát hiện privileged container, hostPath, hostNetwork và service account quyền cao.
- Kiểm tra RBAC, Secret reference, NetworkPolicy và resource limits.
- Kiểm tra hook, init container và lifecycle command.
- Xác minh image reference dùng digest hoặc policy pinning tương đương.
- Kiểm tra CRD/operator dependency và upgrade behavior.

### 12.3. Terraform/IaC module

- Xác minh source registry, version, checksum và publisher.
- Review resource graph và IAM permission được tạo.
- Kiểm tra public network exposure, encryption và logging baseline.
- Kiểm tra provisioner/local-exec/external data source có thực thi lệnh hoặc tải code không.
- Chạy plan trong environment không có quyền vượt phạm vi.
- Xác minh provider version và lockfile.
- Yêu cầu approval cho thay đổi destructive hoặc privilege escalation.

Không nên chỉ quét source module. Cần phân tích plan hoặc rendered manifest để thấy tài nguyên và quyền thực tế sẽ được tạo.

## 13. Đánh giá quyền thực thi theo capability

Sau khi biết nội dung, cần xác định thành phần cần quyền gì để hoạt động. Quyền không nên được suy ra từ loại artifact hoặc tên plugin; cần mô tả bằng capability cụ thể.

Một permission assessment nên xem:

- **Identity:** thành phần chạy dưới user, service account, workload identity hay pipeline identity nào?
- **Action:** đọc, ghi, tạo, xóa, deploy, ký, gọi API hoặc thực thi lệnh gì?
- **Resource scope:** project, namespace, repository, bucket, database hay tenant nào?
- **Network:** hostname, port, protocol và hướng kết nối nào?
- **Filesystem:** đường dẫn nào được đọc/ghi, có mount host hoặc socket không?
- **Process:** có thể spawn subprocess, chạy shell hoặc tải binary không?
- **Secrets:** có thể đọc secret nào, lấy bằng cơ chế nào và giữ trong memory bao lâu?
- **Runtime privilege:** có root, Linux capabilities, privileged container, host namespace hoặc kernel access không?
- **Data:** có thể đọc hoặc xuất dữ liệu phân loại nào?
- **Lifetime:** quyền tồn tại bao lâu và được thu hồi theo điều kiện nào?

### 13.1. Permission manifest

Thành phần có thể khai báo permission manifest để platform review. Manifest cần là yêu cầu, không phải bằng chứng tự cấp quyền. Backend/policy engine phải đối chiếu với owner, resource và environment trước khi cấp.

Ví dụ manifest khái niệm:

```yaml
component:
  name: catalog-sync-plugin
  version: 2.3.0
  digest: sha256:example
execution:
  identity: workload://idp/catalog-sync
  permissions:
    api:
      - resource: service-catalog
        actions: [read]
      - resource: repository-metadata
        actions: [read]
    network:
      egress:
        - host: api.git.example
          port: 443
          protocol: https
    filesystem:
      read: [/app/config]
      write: [/var/lib/catalog-sync]
    secrets:
      references: [secret://idp/git-catalog-token]
    runtime:
      runAsNonRoot: true
      privileged: false
      hostNetwork: false
```

Đây là ví dụ minh họa, không phải schema chuẩn. Permission manifest cần được kiểm tra với quyền thật do runtime cấp. Không cho thành phần tự khai `approved: true` hoặc tự quyết định identity của nó.

## 14. Least privilege và quyền theo môi trường

Một thành phần chỉ nên nhận quyền tối thiểu cần thiết để thực hiện capability được chấp nhận.

Ví dụ, plugin đồng bộ catalog có thể cần đọc repository metadata và ghi một số field vào service catalog. Nó không cần quyền deploy workload, đọc production secret hoặc xóa service. Cloud provisioner có thể cần tạo database trong project cụ thể nhưng không cần quản trị organization IAM.

Quyền nên được giới hạn theo:

- Team/project owner.
- Resource và action cụ thể.
- Environment và region.
- Data classification.
- Thời hạn hoặc operation scope.
- Approval/exception khi có quyền nhạy cảm.

Development có thể cho phép thử nghiệm một số capability trong sandbox; production cần trust level và approval cao hơn. Không tự động chuyển permission đã được cấp ở development sang production.

## 15. Sandbox và cô lập khi kiểm tra thành phần

Sandbox giúp quan sát hành vi của thành phần trong môi trường giới hạn. Nó không chứng minh thành phần an toàn tuyệt đối, nhưng giảm rủi ro khi thực hiện static/dynamic test.

Sandbox cần giới hạn:

- Không có credential production hoặc secret thật.
- Identity dùng một lần hoặc scope nhỏ.
- Network mặc định deny, chỉ mở endpoint phục vụ test.
- Filesystem tạm, không mount host path hoặc Docker socket.
- Process chạy non-root và hạn chế Linux capabilities.
- CPU, memory, disk, process count và thời gian thực thi.
- Không cho truy cập metadata service hoặc control plane ngoài mục tiêu.
- Log và output được thu thập trong vùng riêng, có redaction.
- Cleanup tự động sau thời hạn.

Với thành phần có quyền kernel, driver hoặc privileged operator, sandbox container thông thường có thể không đủ. Cần VM hoặc môi trường cô lập mạnh hơn và review riêng. Không đưa thành phần chưa xác minh vào cluster production chỉ để “xem nó chạy thế nào”.

### 15.1. Static analysis và dynamic behavior

Static analysis có thể phát hiện permission declaration, dependency, lệnh nguy hiểm và cấu hình không an toàn. Dynamic analysis quan sát process, file access, network connection, syscall hoặc hành vi runtime trong sandbox.

Hai phương pháp bổ sung nhau. Dynamic test chỉ quan sát những đường code được thực thi trong kịch bản; hành vi độc hại có thể kích hoạt theo thời gian, environment hoặc input đặc biệt. Static analysis cũng có false positive/false negative. Admission cần ghi rõ mức độ kiểm tra và giới hạn.

## 16. Policy admission: allow, deny, quarantine và conditional approval

Policy engine cần trả quyết định rõ ràng cùng reason code và bằng chứng.

| Quyết định | Khi dùng | Hành động |
|---|---|---|
| Allow | Nguồn, nội dung, provenance và permission đáp ứng policy | Cho phép publish/use trong phạm vi đã duyệt |
| Deny | Artifact không xác minh được, signature sai, malware hoặc quyền bị cấm | Chặn và ghi reason code |
| Quarantine | Thiếu bằng chứng hoặc cần phân tích thêm | Cách ly khỏi catalog/runtime production; chỉ cho phép review trong sandbox |
| Conditional approval | Có thể chấp nhận với điều kiện cụ thể | Giới hạn environment, scope, thời hạn và yêu cầu bổ sung |
| Revoke | Thành phần từng được chấp nhận nhưng trust hoặc policy không còn hợp lệ | Ngừng cấp mới, chặn promotion/run và xử lý consumer hiện tại |

Không nên dùng `quarantine` như trạng thái không có owner. Mỗi thành phần cách ly cần người xử lý, lý do, thời hạn review và điều kiện thoát.

### 16.1. Policy-as-code và versioning

Admission policy nên được version hóa, review, test và phát hành. Test cần có trường hợp allow và deny: signature hợp lệ/sai, digest mismatch, provenance thiếu, permission vượt scope, image privileged, endpoint egress không được phép và artifact có secret.

Policy decision cần ghi policy ID/version, component digest, source, environment, permission manifest và kết quả scanner. Khi policy thay đổi, cần xác định tác động tới component đã được chấp nhận trước đó.

### 16.2. Fail behavior

Nếu signature verifier, provenance service hoặc policy engine không sẵn sàng, không nên âm thầm cho phép thành phần mới có quyền thực thi cao. Có thể giữ request ở trạng thái pending/retryable. Với thành phần đã được chấp nhận, chính sách tiếp tục chạy có thể khác tùy mức rủi ro và khả năng xác minh; cần được định nghĩa trước thay vì xử lý ngẫu hứng khi outage.

## 17. Enforce khi build, deploy và runtime

Admission một lần lúc đăng ký không đủ vì artifact, policy và quyền có thể thay đổi. Cần kiểm tra ở nhiều điểm trong vòng đời.

| Điểm kiểm tra | Nội dung xác minh | Ví dụ |
|---|---|---|
| Registration/catalog | Owner, source, digest, metadata, permission request | Không đăng ký plugin không có publisher hoặc owner |
| Build/CI | Dependency, signature, provenance, SBOM, secret và policy | Chặn build nếu action không được phép |
| Artifact promotion | Digest, attestation, scan result và environment policy | Chỉ promote image đã ký và có provenance |
| Deployment/admission controller | Image digest, runtime privilege, RBAC, network và resource policy | Chặn privileged pod hoặc image không tin cậy |
| Runtime | Identity, egress, secret access, behavior và drift | Phát hiện plugin gọi endpoint ngoài allowlist |
| Periodic re-evaluation | Advisory mới, certificate revoke, policy change và owner status | Tạm dừng component đã bị thu hồi trust |

Các điểm enforcement phải dùng cùng policy source hoặc có cơ chế đồng bộ/version rõ. Nếu portal cho phép nhưng admission controller từ chối mà không có reason code chung, trải nghiệm người dùng sẽ khó hiểu và việc điều tra cũng phức tạp.

## 18. Quản lý artifact được chấp nhận và verified catalog

Sau khi được chấp nhận, thành phần cần được lưu trong registry/catalog có thể kiểm soát. Catalog record nên chỉ ra artifact nào đã được xác minh và trong phạm vi nào.

Một verified component record có thể chứa:

- Component ID, version và immutable digest.
- Publisher/source identity và repository revision.
- Signature verification result và signer identity.
- Provenance/attestation reference.
- SBOM reference và scan timestamp.
- Permission manifest đã được duyệt.
- Allowed environment và runtime class.
- Policy version, reviewer và approval reference.
- Owner, support contact và review/expiry date.
- Trạng thái allow/quarantine/revoked/deprecated.

Không nên gắn nhãn “verified” vĩnh viễn. Verified nghĩa là bằng chứng đã đạt policy tại thời điểm và phạm vi được ghi. Khi digest thay đổi, signer bị revoke, vulnerability mới xuất hiện hoặc permission manifest đổi, cần đánh giá lại.

## 19. Exception và thành phần chưa đáp ứng đầy đủ policy

Có thể có thành phần legacy chưa hỗ trợ signature/provenance hoặc cần quyền đặc biệt. Exception phải được giới hạn theo thành phần, digest, môi trường và thời hạn.

Exception record cần:

- Component ID, version và digest cụ thể.
- Các kiểm tra chưa đạt và lý do.
- Mục đích nghiệp vụ và consumer bị ảnh hưởng.
- Quyền bổ sung cần thiết và biện pháp giảm thiểu.
- Môi trường được phép sử dụng.
- Owner và approver độc lập theo policy.
- Ngày hết hạn và mốc review.
- Kế hoạch thay thế hoặc bổ sung bằng chứng.

Không nên miễn kiểm tra cho toàn bộ package namespace hoặc mọi phiên bản chỉ vì một release được chấp nhận ngoại lệ. Nếu digest đổi, exception cần được đánh giá lại. Khi hết hạn, hệ thống phải cảnh báo và chặn theo policy đã công bố.

## 20. Thu hồi trust và phản ứng khi phát hiện thành phần nguy hiểm

Một thành phần từng được chấp nhận có thể trở nên không đáng tin do publisher bị compromise, khóa ký bị lộ, artifact bị phát hiện chứa malware hoặc permission behavior thay đổi.

Quy trình phản ứng có thể gồm:

1. Đánh dấu component/digest là revoked hoặc quarantined.
2. Chặn tải mới, build, promotion và execution theo phạm vi.
3. Xác định consumer qua catalog, SBOM, deployment inventory và runtime telemetry.
4. Tạm dừng integration/plugin/runner nếu cần.
5. Thu hồi token, certificate hoặc trust binding mà component có thể đã sử dụng.
6. Xác minh hành động đã thực hiện và dữ liệu đã truy cập.
7. Chuyển consumer sang artifact thay thế đã xác minh.
8. Lưu evidence, thông báo owner và hoàn tất incident review.

Nếu component đang chạy trong production, quyết định dừng ngay hay rollout thay thế cần dựa trên rủi ro thực tế và tác động dịch vụ. Nhưng việc tiếp tục sử dụng phải là quyết định có owner và được ghi nhận, không phải mặc định vì artifact đã từng được duyệt.

## 21. Ví dụ xuyên suốt: đưa plugin đồng bộ service catalog vào IDP

Đội Platform muốn thêm `catalog-sync-plugin` để đồng bộ repository metadata từ Git provider vào service catalog. Plugin cần đọc repository metadata và ghi owner, description cùng liên kết tài liệu vào catalog.

**Bước 1 — Register:** nhóm đề xuất khai báo source repository, publisher, owner, phiên bản `2.3.0`, digest và mục đích sử dụng. Permission manifest yêu cầu read metadata và write một số field catalog.

**Bước 2 — Verify origin:** pipeline xác minh repository owner, protected release tag, artifact digest, signer identity và provenance liên kết với commit được review. Artifact được mirror vào registry nội bộ theo digest.

**Bước 3 — Inspect content:** scanner kiểm tra dependency, vulnerability, license, secret và package bất thường. SBOM được tạo và gắn với digest. Static review xác định plugin không chứa script cài đặt ngoài phạm vi.

**Bước 4 — Assess permission:** reviewer xác nhận plugin không cần quyền đọc secret service, deploy workload hoặc sửa IAM. Token chỉ có quyền đọc repository được cài đặt và ghi metadata trong catalog tenant tương ứng.

**Bước 5 — Sandbox:** plugin chạy trong môi trường thử nghiệm với workload identity riêng, filesystem giới hạn, không có secret production và egress chỉ tới Git API cùng catalog test endpoint. Dynamic test xác nhận không có kết nối ngoài allowlist.

**Bước 6 — Admission:** policy engine cho phép plugin ở môi trường pilot với điều kiện digest cố định, scope giới hạn và audit bật. Approval record gắn với component digest và policy version.

**Bước 7 — Production rollout:** plugin được triển khai theo nhóm nhỏ. Runtime monitoring theo dõi API scope, egress, error rate và dữ liệu đồng bộ. Mọi phiên bản mới phải qua admission lại.

**Bước 8 — Revoke:** nếu signer bị thu hồi hoặc plugin phát sinh egress bất thường, IDP chặn digest, disable integration, thu hồi token và xác định các tenant đã bị ảnh hưởng.

| Hạng mục | Điều kiện được chấp nhận |
|---|---|
| Nguồn | Repository/publisher đã xác minh |
| Nội dung | Digest cố định, scan và SBOM có kết quả |
| Build | Provenance liên kết source commit và builder identity |
| Chữ ký | Signer nằm trong trust policy |
| API permissions | Read metadata và write field được chỉ định |
| Secrets | Không đọc secret ngoài token integration cần thiết |
| Network | Chỉ egress tới Git API và catalog endpoint |
| Runtime | Non-root, filesystem giới hạn, không privileged |
| Scope triển khai | Pilot trước, sau đó production theo approval |
| Audit | Component digest, policy version, approver và runtime activity |

Ví dụ này cho thấy admission phải đánh giá artifact, cách build, quyền và network cùng nhau. Việc plugin chạy thành công trong sandbox không tự động chứng minh nó được phép chạy trong production.

## 22. Trách nhiệm giữa các vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Component publisher | Cung cấp source/release metadata, ký artifact và thông báo thay đổi |
| Component owner | Khai báo mục đích, consumer, permission và kế hoạch hỗ trợ |
| Platform team | Vận hành registry, admission workflow, sandbox và enforcement points |
| Security team | Định nghĩa trust policy, review rủi ro và xử lý compromise |
| Service owner/consumer | Chọn thành phần được hỗ trợ, kiểm tra compatibility và chịu trách nhiệm sử dụng |
| Registry/build operator | Bảo vệ source, builder, signing identity và artifact storage |
| Approver | Quyết định exception hoặc quyền nhạy cảm trong phạm vi được giao |
| Incident responder | Cô lập, revoke trust, xác định consumer và điều phối remediation |

Một tổ chức nhỏ có thể gộp vai trò, nhưng cần giữ độc lập phù hợp giữa người đề xuất thành phần và người phê duyệt quyền nhạy cảm. Mỗi component cần owner có thể liên hệ khi advisory hoặc incident xuất hiện.

## 23. Đo chất lượng admission và thực thi

Các chỉ số nên cho biết quy trình có phát hiện được rủi ro, giữ được quyền trong phạm vi và không tạo ma sát không cần thiết hay không.

| Nhóm | Chỉ số gợi ý | Câu hỏi |
|---|---|---|
| Coverage | Tỷ lệ component có owner, digest, SBOM và provenance theo yêu cầu | Có biết chính xác thành phần đang được dùng không? |
| Verification | Signature/provenance verification pass rate, stale attestation count | Artifact có nguồn và bằng chứng đáng tin không? |
| Content risk | Malware/vulnerability/secret finding theo severity | Nội dung có rủi ro nào chưa xử lý? |
| Permission | Số quyền vượt baseline, wildcard scope và privileged execution | Thành phần được cấp quyền rộng tới đâu? |
| Admission | Allow/deny/quarantine rate, time to decision, exception rate | Quy trình có nhất quán và hiệu quả không? |
| Runtime | Egress deny, unexpected process, secret access anomaly | Hành vi thực tế có khớp permission manifest không? |
| Lifecycle | Component revoked còn đang chạy, owner review quá hạn | Có thu hồi được thành phần không còn tin cậy không? |
| Developer experience | Thời gian tích hợp, số lần sửa manifest, false-positive appeal | Guardrails có dễ hiểu và có thể xử lý không? |

Tỷ lệ deny cao không tự động là dấu hiệu tốt. Nó có thể phản ánh policy bảo vệ hiệu quả hoặc policy quá chặt/metadata sai. Cần phân tích reason code, loại component và thời gian xử lý. Tương tự, admission nhanh không có ý nghĩa nếu kiểm tra bị bỏ qua.

## 24. Những sai lầm thường gặp

- **Tin artifact vì nằm trong registry nội bộ:** nguồn có thể chỉ là mirror của package không được xác minh. Hãy kiểm tra publisher, source và digest.
- **Chỉ kiểm tra checksum:** checksum không xác minh ai phát hành. Hãy liên kết digest với signature và provenance đáng tin.
- **Coi chữ ký là chứng nhận an toàn:** chữ ký không phát hiện logic độc hại hoặc quyền quá rộng. Hãy scan nội dung và đánh giá execution permissions.
- **Chỉ quét source mà bỏ qua artifact:** binary hoặc package được thêm trong build có thể bị bỏ sót. Hãy kiểm tra artifact thực tế và SBOM.
- **Đánh giá template như file tĩnh:** template sinh pipeline và IaC có thể tạo quyền nguy hiểm. Hãy render output và kiểm tra side effect.
- **Cho plugin dùng token của người vận hành:** làm tăng blast radius. Hãy dùng workload identity riêng và scope nhỏ.
- **Chỉ kiểm tra permission manifest do publisher khai:** manifest có thể khai thiếu hoặc không khớp runtime. Hãy enforce bằng policy và quan sát hành vi.
- **Chạy thử trong cluster production:** thành phần chưa xác minh có thể tác động tài nguyên thật. Hãy dùng sandbox phù hợp.
- **Mở egress toàn mạng để plugin hoạt động:** tạo đường exfiltration và SSRF. Hãy allowlist endpoint và enforce ở network layer.
- **Duyệt một tag mutable:** tag có thể trỏ tới digest khác sau review. Hãy promote artifact theo digest.
- **Admission một lần rồi tin mãi:** policy, signer và vulnerability có thể thay đổi. Hãy re-evaluate khi build, deploy và runtime.
- **Exception không có digest hoặc expiry:** phạm vi miễn trừ trở nên không rõ. Hãy giới hạn theo artifact cụ thể và thời hạn.
- **Không có quy trình revoke:** component nguy hiểm tiếp tục được dùng sau khi trust bị mất. Hãy liên kết catalog, registry và runtime inventory.

## 25. Kết luận

Trước khi đưa một thành phần vào IDP, cần xác minh nội dung và quyền thực thi như hai phần của cùng một quyết định. Nguồn, publisher, digest, chữ ký, provenance và SBOM giúp xác định artifact đến từ đâu và chứa những gì; content inspection, sandbox và permission assessment giúp hiểu hành vi cùng phạm vi tác động khi chạy.

IDP nên thực hiện admission theo loại thành phần, áp dụng least privilege, giới hạn network và secrets, lưu verified catalog record gắn với digest/policy version, rồi kiểm tra lại ở build, promotion, deployment và runtime. Thành phần thiếu bằng chứng có thể được cách ly; thành phần vượt policy cần bị từ chối hoặc xin exception có phạm vi và thời hạn; thành phần mất trust cần được revoke và truy vết consumer. Khi quyết định admission có bằng chứng, owner và cơ chế thực thi rõ ràng, nền tảng có thể mở rộng hệ sinh thái template, plugin, image và automation mà vẫn kiểm soát được rủi ro chuỗi cung ứng.
