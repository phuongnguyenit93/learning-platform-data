# Artifact repository

Artifact repository là hệ thống lưu trữ, quản lý và phân phối các đầu ra phần mềm như package, thư viện, binary, container image, chart, plugin, firmware hoặc gói triển khai. Repository có thể là dịch vụ tự quản lý, nền tảng cloud managed, registry tích hợp trong hệ thống Git hoặc proxy cache kết nối tới kho công khai. Trong quy trình phát triển, đây là điểm giao nhau giữa mã nguồn, build pipeline, nhóm phát triển, hệ thống kiểm thử và môi trường triển khai.

Artifact repository là một phần quan trọng của development và CI/CD attack surface vì artifact được lưu tại đây có thể được cài đặt hoặc triển khai với quyền lớn. Nếu attacker ghi được package vào namespace nội bộ, thay thế image đã phát hành, chiếm credential của pipeline hoặc đầu độc proxy cache, mã độc có thể đi từ một lần build tới nhiều ứng dụng và môi trường. Ngược lại, quyền đọc quá rộng có thể làm lộ package nội bộ, source map, debug symbols, metadata hoặc binary chứa thông tin nhạy cảm.

Cần xem repository là một trust boundary của software supply chain. Kiểm soát không chỉ nằm ở username/password hay URL registry mà còn gồm ownership của namespace, quyền publish/consume/delete, tính bất biến của version, xác minh chữ ký và provenance, SBOM, kiểm tra lỗ hổng, quản lý upstream, retention, replication, audit và quy trình thu hồi artifact. Một package đã được scan vẫn có thể bị thay thế sau đó nếu tag hoặc version mutable; một chữ ký hợp lệ cũng không tự chứng minh mã nguồn an toàn nếu pipeline hoặc signing identity đã bị compromise.

Bài học này hướng dẫn cách kiểm kê artifact repository, phân loại repository và namespace, bảo vệ quyền publish/pull/admin, ngăn dependency confusion và typosquatting, kiểm soát proxy cache và upstream, xác minh digest/signature/provenance, quản lý SBOM và vulnerability scan, bảo vệ CI/CD identity, thiết lập immutable release và promotion, đồng thời giám sát và kiểm thử trong phạm vi được phê duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của artifact repository trong software supply chain và attack surface.
- Phân biệt package registry, binary repository, OCI/container registry, chart repository và generic artifact store.
- Lập inventory repository, namespace, package, image, owner, endpoint và upstream.
- Thiết kế authentication/authorization riêng cho publisher, consumer, operator và administrator.
- Hạn chế quyền publish, overwrite, delete, promote và quản trị.
- Ngăn dependency confusion, typosquatting và package substitution.
- Thiết lập immutable version, digest pinning và release promotion có kiểm soát.
- Xác minh artifact signature, provenance, SBOM và nguồn build.
- Kết hợp malware/vulnerability scanning với policy gate và quarantine.
- Bảo vệ CI/CD credential, workload identity, cache, replication và retention.
- Thiết kế audit, alert, incident response và controlled tests cho repository.

## 1. Artifact repository trong software supply chain

Artifact repository lưu trữ đầu ra của quá trình build hoặc package và cung cấp chúng cho consumer. Producer có thể là developer workstation, CI runner, release pipeline hoặc hệ thống build tập trung. Consumer có thể là pipeline kiểm thử, deploy controller, cluster, package manager, developer workstation hoặc khách hàng.

Luồng tham chiếu:

~~~mermaid
flowchart LR
    S[Source repository] --> B[Build pipeline]
    B --> T[Test and scan]
    T --> A[Artifact repository]
    A --> P[Promotion / release]
    P --> D[Deployment environments]
    U[Approved upstream registries] --> C[Proxy cache]
    C --> A
    I[Identity and access policy] --> B
    I --> A
    V[Signature / provenance / SBOM] --> A
    O[Audit and monitoring] <-->|Events| A
~~~

Repository có thể lưu artifact nội bộ, proxy cache package bên ngoài hoặc kết hợp cả hai. Một artifact có thể được copy hoặc promote giữa development, staging và production repository. Mỗi lần copy, re-tag hoặc repackage đều cần giữ được liên hệ với digest, nguồn build và bằng chứng kiểm tra ban đầu.

### 1.1. Các loại repository phổ biến

| Loại | Ví dụ | Rủi ro cần kiểm soát |
|---|---|---|
| Language package registry | npm, PyPI, Maven, NuGet, RubyGems | Package substitution, dependency confusion, install script |
| Binary repository | JAR, ZIP, DLL, executable, firmware | Artifact overwrite, malware, provenance không rõ |
| OCI/container registry | Container image, OCI artifact | Mutable tag, image poisoning, base image risk |
| Helm/chart repository | Helm chart, OCI chart | Template thay đổi, image reference không an toàn |
| Generic artifact store | Build output, archive, release bundle | Access control và metadata không đồng nhất |
| Plugin/extension registry | IDE plugin, CI action, integration plugin | Code thực thi với quyền của host |
| Model/ML artifact store | Model weights, tokenizer, runtime bundle | Model substitution, unsafe deserialization, data provenance |

Một nền tảng có thể cung cấp nhiều loại repository dưới cùng một domain. Cần kiểm kê theo từng repository/namespace và protocol thay vì coi toàn bộ hệ thống là một kho duy nhất.

### 1.2. Repository là trust boundary

Repository quyết định package nào được phân phối tới build và deployment. Quyền publish hoặc promote có thể tác động tới nhiều downstream consumer. Vì vậy, cần tách rõ:

- Ai được tạo repository và namespace?
- Ai được publish artifact mới?
- Ai được overwrite hoặc delete version?
- Ai được promote artifact sang release channel?
- Ai được đọc package nội bộ?
- Ai được cấu hình upstream/proxy?
- Ai được thay đổi retention, replication hoặc signing policy?
- Consumer xác minh artifact bằng digest, signature và provenance nào?

## 2. Artifact inventory và ownership

Inventory là cơ sở để biết artifact nào được tin cậy, ai chịu trách nhiệm và consumer nào phụ thuộc vào nó.

Các trường nên ghi nhận:

| Nhóm | Trường |
|---|---|
| Repository | ID, name, type, URL, region, environment |
| Ownership | Business owner, maintainer, platform owner, escalation |
| Namespace | Organization, project, scope, group, package prefix |
| Artifact | Name, version, digest, media type, size |
| Source | Source repository, commit, branch/tag, build ID |
| Build | Builder identity, pipeline, runner image, toolchain |
| Provenance | Attestation, signer, signature verification status |
| SBOM | Format, version, subject digest, generation source |
| Security | Scan status, policy result, exception, quarantine |
| Access | Publisher, consumer, admin, token/service identity |
| Upstream | Proxy source, allowed registry, cache policy |
| Lifecycle | Created, promoted, deprecated, revoked, retained |
| Deployment | Environments and workloads consuming artifact |
| Audit | Publish, overwrite, delete, promote, permission changes |

Không lưu password, access token hoặc private key vào inventory. Chỉ lưu principal reference, secret reference, key ID, signature identity và liên kết tới bằng chứng có quyền truy cập phù hợp.

### 2.1. Xác định artifact ngoài inventory

Artifact có thể được tải trực tiếp từ Internet, registry cá nhân, Git release, object storage hoặc một proxy chưa được quản lý. Đối chiếu:

- Repository catalog và API.
- Build/deploy configuration.
- Lockfile và dependency manifest.
- Container image reference trong manifest.
- CI runner cache và package cache.
- Kubernetes workload image inventory.
- IaC và release pipeline.
- DNS, firewall, proxy và egress log.
- Developer workstation configuration.
- Cloud account/project và object storage.

Không xóa repository hoặc package không có owner trước khi xác minh consumer, retention, backup và release dependency. Một artifact cũ có thể vẫn được dùng trong hệ thống chưa nâng cấp.

### 2.2. Ownership của namespace

Namespace, group hoặc package scope phải có owner rõ ràng. Tránh namespace dùng chung không có quy tắc cấp phát tên. Với package nội bộ, dùng scope hoặc prefix được tổ chức kiểm soát và cấu hình package manager ưu tiên nguồn nội bộ đúng cách. Ownership cần được rà soát khi team đổi tên, giải thể hoặc chuyển giao service.

## 3. Repository endpoint và network exposure

Repository có thể cung cấp nhiều endpoint: package download, upload/publish, OCI registry API, token service, web UI, admin API, metadata, replication và storage backend. Không phải endpoint nào cũng cần truy cập từ cùng một mạng.

### 3.1. Phân loại endpoint

- Consumer endpoint: tải package/image.
- Publisher endpoint: upload hoặc push artifact.
- Authentication/token endpoint: cấp hoặc xác minh credential.
- Web UI/search API: tra cứu metadata và package.
- Administration API: tạo repository, sửa ACL, retention và upstream.
- Replication endpoint: đồng bộ artifact giữa region hoặc site.
- Storage endpoint: object/blob backend.
- Webhook/event endpoint: thông báo publish, scan hoặc promotion.

### 3.2. Network segmentation

- Ưu tiên private endpoint hoặc private network cho repository nội bộ.
- Giới hạn upload/publish tới CI runner hoặc publisher identity được phê duyệt.
- Tách consumer/download path khỏi administration plane khi nền tảng hỗ trợ.
- Giới hạn egress từ build runner tới registry/upstream được phép.
- Kiểm soát DNS, proxy, firewall, VPC/VNet và peering.
- Không mở storage backend trực tiếp nếu consumer chỉ cần repository API.
- Bảo vệ webhook receiver và xác minh chữ ký sự kiện.
- Theo dõi endpoint public, IP, port và certificate changes.

Private network giảm khả năng tiếp cận từ bên ngoài nhưng không thay authentication. Workload nội bộ bị compromise vẫn có thể truy cập repository nếu identity và ACL cho phép.

### 3.3. TLS và certificate

Dùng HTTPS/TLS cho upload, download, token exchange và replication. Client phải xác minh certificate chain và hostname. Với publisher hoặc replication service có mức đặc quyền cao, cân nhắc mTLS hoặc workload identity. Không tắt certificate validation để xử lý lỗi kết nối. Theo dõi certificate expiry, CA rotation và TLS termination ở proxy.

## 4. Authentication và identity

Mỗi actor cần identity riêng theo chức năng. Không dùng một admin token cho developer, CI pipeline, deployment controller và automation.

Các principal thường gặp:

- Developer: đọc package nội bộ và publish theo phạm vi được cấp.
- CI publisher: publish build output vào repository development.
- Release promoter: promote digest đã được xác minh.
- Deployment consumer: pull artifact được phép.
- Repository operator: quản lý cấu hình, quota và retention.
- Security scanner: đọc artifact và ghi kết quả scan.
- Replication service: đồng bộ artifact theo policy.
- Break-glass administrator: xử lý sự cố theo quy trình đặc biệt.

### 4.1. Workload identity

Ưu tiên OIDC federation hoặc workload identity cho CI/CD nếu nền tảng hỗ trợ. Token nên ngắn hạn, ràng buộc với repository, project, branch/tag hoặc workflow đã xác minh. Tránh access key dài hạn trong pipeline khi có cơ chế cấp credential động.

Ràng buộc identity có thể bao gồm:

- Repository/project nguồn.
- Organization/workspace.
- Branch hoặc protected tag.
- Workflow identity và environment.
- Audience của token.
- Repository/namespace đích.
- Thời hạn và quyền cụ thể.

Không chỉ dựa vào tên workflow hoặc biến môi trường do job có thể tự sửa. Xác minh claim từ identity provider và policy của repository.

### 4.2. Credential lifecycle

- Tách credential theo pipeline, environment và repository.
- Lưu secret trong secret manager hoặc CI secret store.
- Không ghi token trong URL, command output hoặc build log.
- Mask secret và hạn chế debug logging.
- Rotate và revoke khi runner, developer hoặc integration bị compromise.
- Kiểm tra token expiry và quyền còn hiệu lực.
- Xác định owner và quy trình thu hồi credential cũ.
- Không dùng lại password developer cho automation.

### 4.3. MFA và privileged identity

Admin và publisher có quyền cao cần strong authentication, MFA hoặc SSO theo khả năng nền tảng. Dùng just-in-time privilege cho thay đổi ACL, upstream, retention và delete. Break-glass account cần được bảo vệ riêng, giám sát và review sau mỗi lần sử dụng.

## 5. Authorization và phân tách quyền

Repository thường hỗ trợ quyền theo repository, namespace, package hoặc hành động. Thiết kế quyền cần theo least privilege.

### 5.1. Quyền theo hành động

Tách quyền:

- Read/list/download.
- Publish/upload.
- Overwrite/replace.
- Delete/yank/unpublish.
- Promote/copy/re-tag.
- Manage metadata/signature/attestation.
- Configure proxy/upstream.
- Manage users/ACL.
- Administer repository/storage.
- Read audit log và scan report.

Một consumer chỉ cần pull không nên có quyền publish. CI publisher không nên có quyền xóa release. Scanner cần đọc artifact và ghi kết quả scan nhưng không cần thay ACL hoặc đổi upstream.

### 5.2. Ma trận quyền tham chiếu

| Principal | Read | Publish | Promote | Delete | Admin |
|---|---:|---:|---:|---:|---:|
| Developer | Theo project | Dev namespace | Không mặc định | Không | Không |
| CI publisher | Có | Build namespace | Không mặc định | Không | Không |
| Release promoter | Có | Release namespace theo workflow | Có | Không | Không |
| Deployment identity | Có, artifact allowlist | Không | Không | Không | Không |
| Security scanner | Có | Scan metadata only | Không | Không | Không |
| Repository operator | Theo nhiệm vụ | Không mặc định | Theo quy trình | Có kiểm soát | Có giới hạn |
| Break-glass admin | Theo sự cố | Theo phê duyệt | Theo phê duyệt | Theo phê duyệt | Privileged/audited |

Tên permission thực tế khác nhau theo sản phẩm. Cần map quyền của provider vào hành động tương đương, bao gồm quyền kế thừa từ organization, project, group và token scope.

### 5.3. Wildcard và inherited permission

Rà soát wildcard như read/write mọi repository, quyền admin toàn organization hoặc token có scope rộng. Kiểm tra quyền kế thừa từ group và default permission của repository mới. Mọi namespace mới cần bắt đầu từ policy an toàn, không mặc định public hoặc writable cho toàn bộ developer.

## 6. Package namespace và dependency confusion

Dependency confusion xảy ra khi package manager tải nhầm package từ nguồn công khai thay vì package nội bộ có cùng tên hoặc scope. Attacker có thể đăng package tên tương tự hoặc tên nội bộ chưa được đăng ký lên public registry. Typosquatting sử dụng tên gần giống package phổ biến để đánh lừa developer hoặc pipeline.

### 6.1. Nguyên nhân

- Package nội bộ dùng tên không có namespace riêng.
- Package manager tìm nhiều registry mà không có source priority rõ ràng.
- Lockfile không pin nguồn hoặc integrity.
- Pipeline có quyền truy cập public registry rộng.
- Namespace nội bộ chưa được claim hoặc bảo vệ.
- Developer cài package gần giống tên dự định.
- Build script tự tải dependency từ URL không được quản lý.

### 6.2. Biện pháp phòng ngừa

- Dùng namespace/scope nội bộ có ownership rõ.
- Claim và bảo vệ tên package quan trọng ở registry phù hợp.
- Cấu hình registry source theo scope, project hoặc repository.
- Ưu tiên repository proxy được quản lý.
- Dùng lockfile và integrity hash.
- Review package name/version mới và thay đổi dependency.
- Chặn package chưa được phê duyệt trong pipeline quan trọng.
- Theo dõi package name mới, maintainer change và release bất thường.
- Không dựa vào thứ tự registry ngầm định của package manager.

### 6.3. Lockfile và source pinning

Lockfile giúp cố định version và thường ghi integrity/source metadata, nhưng semantics khác nhau giữa package manager. Kiểm tra lockfile có bị bỏ qua, regenerate ngoài pipeline hoặc thay đổi không được review. Pin dependency theo version và integrity; với container/base image, ưu tiên digest thay tag mutable.

## 7. Proxy repository và upstream control

Proxy repository cache package từ upstream để giảm tải và kiểm soát nguồn. Proxy cũng là điểm trust quan trọng: nếu upstream không tin cậy hoặc proxy cache bị đầu độc, nhiều consumer có thể nhận artifact độc hại.

### 7.1. Upstream allowlist

- Chỉ cấu hình registry/upstream được phê duyệt.
- Hạn chế direct egress từ developer và CI tới public registry nếu policy yêu cầu.
- Tách proxy repository theo ecosystem và trust level.
- Xác minh TLS và hostname upstream.
- Kiểm tra redirect và endpoint thay đổi.
- Audit ai có thể thêm/sửa upstream.
- Theo dõi cache miss, package mới và metadata thay đổi.
- Không cho consumer chọn arbitrary upstream URL.

### 7.2. Cache poisoning và package substitution

Cache poisoning có thể xảy ra khi proxy lưu package hoặc metadata độc hại từ nguồn không tin cậy, khi cache key/namespace không được phân biệt đúng, hoặc khi attacker thay đổi upstream response. Cần kiểm soát checksum/integrity, nguồn, version và metadata; không chỉ tin vì package đã nằm trong cache nội bộ.

### 7.3. Cache policy

Định nghĩa TTL, negative cache, metadata refresh và behavior khi upstream unavailable. Một version đã được xác minh nên được lưu với digest và evidence; nếu upstream trả nội dung khác cho cùng version, cần phát hiện và quarantine. Tránh tự động thay thế artifact đã được release.

## 8. Immutability và version lifecycle

Một version release cần trỏ tới nội dung bất biến. Nếu cùng package/version hoặc image tag có thể bị ghi đè, consumer có thể nhận nội dung khác ở lần build/deploy sau.

### 8.1. Immutable release

- Cấm overwrite version đã release.
- Cấm re-publish cùng coordinate với nội dung khác.
- Bật immutable tag hoặc retention lock nếu nền tảng hỗ trợ.
- Dùng digest/content hash làm định danh nội dung.
- Tách snapshot/dev version khỏi release version.
- Yêu cầu approval cho delete/yank.
- Giữ lịch sử promotion và actor.
- Phát hiện digest thay đổi cho coordinate đã phát hành.

### 8.2. Version và tag

SemVer hoặc version naming giúp quản lý compatibility nhưng không bảo đảm nội dung bất biến. Container tag như `latest`, `stable` hoặc `prod` có thể trỏ tới image khác theo thời gian. Production deployment nên pin image digest, ví dụ `registry.example/app@sha256:<digest>`, và ghi lại digest đã được phê duyệt.

Không xóa tag hoặc version đang được deployment/rollback sử dụng khi chưa đánh giá tác động. Deletion có thể làm hỏng reproducibility và recovery.

### 8.3. Promotion thay vì rebuild

Tốt nhất build artifact một lần, scan và ký, sau đó promote cùng digest giữa các repository/environment. Rebuild ở mỗi môi trường có thể tạo binary khác dù source commit giống nhau. Nếu bắt buộc rebuild, cần xác minh provenance và equivalence theo policy.

## 9. Artifact integrity, checksum và digest

Digest là định danh nội dung dựa trên hash. Consumer có thể dùng digest để xác định đúng bytes đã được kiểm tra hoặc phê duyệt. Digest không tự chứng minh nguồn gốc hoặc tính an toàn; nó cần được ràng buộc với provenance/signature đáng tin cậy.

Cần:

- Tính hoặc xác minh digest khi upload/download.
- Lưu digest trong release record.
- Dùng digest cho deployment pinning.
- So sánh digest trước/sau replication và promotion.
- Không dùng tên file hoặc tag làm bằng chứng integrity.
- Xử lý collision theo thuật toán hash hiện đại được hỗ trợ.
- Giữ manifest/index digest và platform-specific image digest khi cần.
- Audit thay đổi metadata gắn với digest.

Với OCI image multi-architecture, index digest có thể tham chiếu nhiều manifest theo platform. Ghi rõ digest được pin và policy xác minh signature áp dụng cho index, child manifest hay cả hai.

## 10. Signature và artifact verification

Artifact signing giúp consumer xác minh artifact được ký bởi identity được tin cậy và nội dung không thay đổi sau khi ký. Signature cần được xác minh trước khi promote hoặc deploy.

### 10.1. Signing identity

- Dùng signing identity riêng cho release workflow.
- Bảo vệ private key trong KMS/HSM hoặc signing service khi phù hợp.
- Ưu tiên keyless signing với OIDC workload identity nếu nền tảng hỗ trợ.
- Ràng buộc signer với repository, workflow, ref và environment.
- Theo dõi certificate validity, issuer và identity claim.
- Rotate/revoke key hoặc trust policy khi compromise.
- Không để developer tùy ý ký artifact production bằng key release.

### 10.2. Verification policy

Consumer cần xác minh:

- Signature hợp lệ với artifact digest.
- Signer identity đúng organization/repository/workflow.
- Issuer và certificate chain được tin cậy.
- Artifact subject/digest khớp nội dung được deploy.
- Provenance/attestation đáp ứng policy.
- Signature không bị revoke hoặc policy deny.
- Artifact không bị thay đổi sau signing.

Không chấp nhận bất kỳ signature hợp lệ nào. Một attacker có thể ký bằng key hoặc identity không được phép. Policy phải kiểm tra identity và điều kiện build cụ thể.

### 10.3. Cosign/Sigstore tham chiếu

Với OCI image, một quy trình có thể dùng Cosign/Sigstore để ký và xác minh image digest. Lệnh minh họa:

~~~bash
cosign sign --key <kms-or-managed-key-reference> registry.example.com/team/app@sha256:<digest>
cosign verify --key cosign.pub registry.example.com/team/app@sha256:<digest>
~~~

Đây là ví dụ về luồng ký/xác minh; trong production cần quản lý key/trust root, identity, transparency log và verification policy. Không đưa private key hoặc token trực tiếp vào command line hoặc log.

## 11. Build provenance và attestation

Provenance mô tả artifact được tạo ra như thế nào: source, builder, build process, parameters, dependencies và thời điểm. Attestation là bằng chứng được ký hoặc bảo vệ để consumer có thể kiểm tra claims này.

### 11.1. Provenance cần có

- Artifact subject và digest.
- Source repository và immutable commit.
- Build definition/workflow identity.
- Builder image/toolchain và version.
- Build parameters và environment đã giảm nhạy cảm.
- Dependency resolution và lockfile reference.
- Build invocation ID và timestamp.
- Test/scan evidence theo policy.
- Signer identity và verification reference.

Không đưa secret, token hoặc sensitive build environment vào attestation. Provenance chỉ đáng tin nếu builder identity và pipeline được bảo vệ; attacker kiểm soát builder có thể tạo attestation hợp lệ cho artifact độc hại.

### 11.2. SLSA và in-toto

SLSA cung cấp framework về build integrity và provenance levels; in-toto mô tả supply chain steps và attestations. Chúng giúp chuẩn hóa evidence nhưng không thay thế threat modeling hoặc policy. Cần xác định level/statement thực sự được pipeline tạo và verify, không chỉ ghi nhãn “SLSA compliant”.

### 11.3. Verify at deploy time

Deployment policy nên kiểm tra provenance ngay trước khi triển khai, kể cả khi artifact đã được scan trước đó. Artifact có thể được copy, tag lại hoặc thay thế; verify theo digest và signer identity để tránh time-of-check/time-of-use gap.

## 12. SBOM và dependency transparency

SBOM liệt kê component/dependency có trong artifact. Nó hỗ trợ vulnerability management, license review và incident response. SBOM có thể được tạo theo SPDX hoặc CycloneDX.

Cần:

- Gắn SBOM với đúng artifact digest.
- Ghi tool/version và thời điểm tạo.
- Bảo vệ SBOM integrity và provenance.
- Cập nhật SBOM khi artifact được rebuild.
- Phân biệt direct/transitive dependency.
- Theo dõi package/version/license và source.
- Không công bố SBOM nội bộ ra public nếu có thể tiết lộ thành phần nhạy cảm.
- Dùng SBOM trong vulnerability matching và incident impact analysis.

SBOM không bảo đảm artifact không có lỗ hổng. Nó có thể thiếu component, metadata sai hoặc không phản ánh runtime. Kết hợp với scan, provenance và runtime inventory.

## 13. Vulnerability scanning và malware detection

Artifact cần được kiểm tra trước khi release và theo dõi sau khi đã publish. Vulnerability database thay đổi theo thời gian; một artifact an toàn ở thời điểm phát hành có thể trở nên vulnerable khi có CVE mới.

### 13.1. Các lớp kiểm tra

- Package dependency vulnerability.
- Container OS/package vulnerability.
- Malware, trojan và suspicious binary.
- Secret scanning trong archive hoặc source bundle.
- License/policy compliance.
- Misconfiguration trong image/chart.
- SBOM generation và validation.
- Signature/provenance verification.
- File type, archive structure và size limits.
- Runtime behavior hoặc sandbox analysis khi phù hợp.

### 13.2. Scan policy

Định nghĩa severity threshold, exploitability, reachability, exception owner và expiry. Không chỉ block theo CVSS score mà bỏ qua exploitability/context; cũng không tự động bỏ qua CVE chỉ vì package được đánh dấu low risk. Exception cần có rationale, compensating control, owner và ngày hết hạn.

### 13.3. Quarantine

Artifact có dấu hiệu malware, signature mismatch, provenance invalid hoặc policy failure cần chuyển vào quarantine hoặc ngăn consumer truy cập. Quarantine phải giữ evidence và audit, giới hạn quyền đọc và không cho promotion. Có quy trình false-positive review và release sau khi được xác minh.

Không xóa evidence ngay khi phát hiện. Giữ digest, source, build ID, scan report và access history theo incident policy.

## 14. Dependency lifecycle và package install behavior

Một số package manager thực thi script hoặc plugin trong quá trình install/build. Ví dụ lifecycle script, build plugin, compiler plugin hoặc package hook có thể chạy với quyền của CI runner.

Cần:

- Review package mới và thay đổi maintainer/version.
- Hạn chế install script nếu ecosystem hỗ trợ.
- Chạy build trong sandbox/ephemeral runner.
- Không cấp production secret cho bước resolve/install dependency.
- Giới hạn network egress của build job.
- Pin dependency và verify integrity.
- Cache package đã được xác minh.
- Scan package archive và dependency tree.
- Tách dependency update bot khỏi release credential.
- Kiểm soát plugin/action/extension được sử dụng.

Một dependency có thể chạy code trước khi unit test hoặc security scan hoàn tất. Vì vậy, runner cần được coi là môi trường có thể thực thi code không tin cậy và không được giữ credential vượt nhu cầu.

## 15. CI/CD pipeline và publisher permissions

CI pipeline thường là publisher chính. Nếu pipeline hoặc runner bị compromise, attacker có thể publish artifact độc hại với quyền hợp lệ.

### 15.1. Tách build, sign và publish

- Build job không cần quyền delete/admin repository.
- Scan job chỉ đọc artifact và ghi kết quả scan.
- Signing job chỉ ký digest đã qua policy.
- Release promoter chỉ promote artifact đã ký/scan.
- Deployment identity chỉ pull artifact được phép.
- Tách trust giữa pull request từ fork và protected branch.
- Không chạy untrusted code trong job có release secret.
- Dùng ephemeral runner và xóa workspace sau job.
- Bảo vệ pipeline definition và reusable workflow.

### 15.2. OIDC federation

Nếu CI provider hỗ trợ OIDC, cấp token ngắn hạn tới repository dựa trên claims của workflow. Ràng buộc audience, repository, branch/tag và environment. Không cấp token publisher cho mọi workflow trong organization. Xác minh protected environment approval và branch protection có thực sự được áp dụng.

### 15.3. Build environment

- Pin builder image và toolchain version.
- Hạn chế privileged container và host mount.
- Bảo vệ cache giữa các trust domain.
- Không để untrusted pull request đọc cache chứa artifact/private package ngoài scope.
- Giới hạn network egress và DNS.
- Tắt debug log có thể in secret.
- Theo dõi runner image và dependency changes.
- Ghi build ID, source commit và identity vào provenance.

## 16. Artifact promotion và release channels

Promotion đưa artifact đã được xác minh từ repository/channel này sang channel khác. Không nên rebuild hoặc tải lại từ upstream khi promote.

Quy trình tham chiếu:

1. Build artifact từ commit được xác định.
2. Tạo digest và SBOM.
3. Chạy test, vulnerability scan và policy checks.
4. Tạo provenance/attestation.
5. Ký digest bằng signing identity được phê duyệt.
6. Publish vào development/staging repository.
7. Verify signature, provenance và scan evidence.
8. Promote cùng digest sang release repository.
9. Deployment pin digest và verify policy tại deploy time.
10. Ghi release record, actor, approval và destination.

### 16.1. Release approval

Approval cần gắn với artifact digest và evidence cụ thể. Không chỉ phê duyệt tên package hoặc tag có thể thay đổi. Nếu artifact digest thay đổi, approval trước đó không còn áp dụng.

### 16.2. Rollback

Giữ các version đã được phê duyệt và có thể triển khai lại theo retention policy. Rollback phải dùng digest đã xác minh, không kéo tag `previous` có thể bị thay đổi. Nếu artifact bị revoke vì compromise, rollback cần chọn một digest khác đã được đánh giá.

## 17. Container registry và OCI artifact

Container registry lưu image manifest, layer blob, index và các OCI artifact liên quan như signature, SBOM hoặc attestation. Quyền pull/push thường áp dụng theo repository hoặc namespace.

Cần:

- Pin image bằng digest trong deployment.
- Bảo vệ tag release khỏi overwrite.
- Giới hạn push theo repository.
- Quét base image và application layer.
- Verify signature/provenance trước khi deploy.
- Kiểm tra multi-arch manifest và platform child digest.
- Quản lý retention cho untagged layer và manifest.
- Không public registry nội bộ nếu không có lý do.
- Kiểm tra image pull secret và workload identity.
- Audit push, delete, tag mutation và replication.

Tag như `latest`, `stable` hoặc `prod` là tên tham chiếu có thể thay đổi; digest xác định nội dung cụ thể. Không dựa vào tag đơn lẻ để chứng minh artifact đã được phê duyệt.

### 17.1. Base image

Dùng base image từ nguồn được phê duyệt, pin digest và cập nhật theo quy trình. Một base image phổ biến vẫn có thể chứa package lỗi thời hoặc bị compromise. Ghi lại base image digest trong provenance/SBOM để xác định các image bị ảnh hưởng khi có CVE hoặc incident.

## 18. Repository replication, backup và retention

Replication giúp repository sẵn sàng ở nhiều region/site nhưng có thể nhân bản artifact độc hại hoặc metadata sai. Backup giúp khôi phục repository sau lỗi hoặc xóa nhầm; cần tách quyền và retention phù hợp.

Kiểm soát:

- Replicate theo repository/namespace được phê duyệt.
- So sánh digest sau replication.
- Giữ signature, provenance và SBOM gắn với artifact.
- Mã hóa storage và replication traffic.
- Giới hạn quyền replication identity.
- Theo dõi replication lag và failure.
- Có immutable backup hoặc versioned storage nếu hỗ trợ.
- Kiểm soát retention và legal hold.
- Xác minh deletion propagation và artifact revocation.
- Thử restore và xác minh digest/evidence sau restore.

Không coi replica là backup độc lập nếu delete hoặc ransomware có thể lan sang cả hai. Không tự động replicate mọi namespace sang region khác nếu data residency hoặc access boundary khác nhau.

## 19. Metadata, package API và archive handling

Repository API có thể trả metadata, package manifest, download URL, redirect và file listing. Metadata sai có thể dẫn consumer tới artifact khác hoặc lộ thông tin nội bộ.

Cần:

- Xác minh redirect và download host.
- Không đưa credential vào URL query string.
- Kiểm soát metadata edit và package deprecation.
- Giới hạn archive size, file count và compression ratio.
- Kiểm tra path traversal trong archive extraction.
- Không tự động chạy executable/script khi index hoặc scan.
- Kiểm soát MIME/content type và file extension.
- Không tin filename do publisher cung cấp.
- Cách ly file không xác định type.
- Bảo vệ API pagination, search và download quota.

Consumer cần giải nén artifact trong workspace riêng, hạn chế path và không cho archive ghi ra ngoài thư mục đích. Build tool phải xử lý symlink và path normalization an toàn.

## 20. Repository administration và IaC

Control plane của repository có thể thay đổi ACL, upstream, retention, immutability, replication, domain và signing policy. Quyền admin có thể tác động tới toàn bộ software supply chain.

### 20.1. Privileged access

- Tách repository admin khỏi application publisher.
- Dùng SSO/MFA và just-in-time access.
- Hạn chế token có quyền organization-wide.
- Audit ACL, upstream, retention, delete và signing policy changes.
- Bảo vệ break-glass credential.
- Review quyền định kỳ và khi nhân sự thay đổi.
- Không dùng admin credential trong CI.

### 20.2. Configuration as code

Quản lý repository policy, permission, retention và proxy bằng IaC khi nền tảng hỗ trợ. Review thay đổi public access, upstream, token scope, immutable release, replication target và cleanup policy. Pipeline triển khai cấu hình chỉ có quyền trên repository/environment được giao.

### 20.3. Default deny

Repository mới nên mặc định private, không cho anonymous publish, không cho overwrite release và không tự động trust mọi upstream. Quyền mặc định phải được kiểm tra sau khi tạo resource hoặc thay đổi organization policy.

## 21. Artifact consumption và deployment verification

Consumer là nơi artifact trở thành code chạy thực tế. Kiểm soát ở publish time chưa đủ nếu deploy pipeline không xác minh digest, signature và provenance.

Cần:

- Dùng registry/repository endpoint được phê duyệt.
- Pin package version và integrity hash.
- Pin OCI image digest.
- Verify signature và signer identity.
- Verify provenance và source commit.
- Kiểm tra SBOM và scan policy còn hiệu lực.
- Chặn artifact quarantine/revoked.
- Không fallback sang public registry khi private registry unavailable nếu điều đó phá trust policy.
- Ghi artifact digest vào deployment record.
- Reconcile deployed digest với release inventory.

Admission controller hoặc deployment policy có thể enforce image signature và digest. Với package trong application build, lockfile/integrity verification và dependency policy cần được áp dụng ở build time.

## 22. Vulnerability response và artifact revocation

Khi phát hiện CVE nghiêm trọng, malware hoặc compromised signing identity, cần biết artifact nào bị ảnh hưởng và ngăn triển khai mới.

Quy trình:

1. Xác định digest, package/version, source, builder và signer liên quan.
2. Dùng SBOM/provenance để tìm downstream consumer.
3. Đánh dấu artifact revoked/quarantined theo policy.
4. Chặn promotion và deployment mới.
5. Thu hồi token, key hoặc identity bị compromise.
6. Xác định runner, cache và upstream có bị ảnh hưởng không.
7. Rebuild từ source được xác minh trong builder sạch.
8. Scan, ký và phát hành digest mới.
9. Thay artifact trong workload và kiểm tra runtime inventory.
10. Giữ evidence, audit trail và thông báo theo incident process.

Không chỉ xóa tag hoặc package name; consumer có thể đã cache artifact hoặc pin digest. Cần policy revoke/deny theo digest và kiểm tra các bản sao/replica.

## 23. Logging, audit và monitoring

Audit repository cần ghi ai đã publish, download, promote, overwrite, delete, đổi ACL hoặc thay upstream. Không ghi token hoặc nội dung package nhạy cảm.

Sự kiện nên theo dõi:

- Repository/namespace create/delete.
- Package publish và version overwrite attempt.
- Artifact digest và tag mutation.
- Download theo principal và source.
- Permission, token và group changes.
- Upstream/proxy/cache configuration changes.
- Signature/provenance verification failure.
- SBOM và scan status changes.
- Quarantine, revoke, promote và release.
- Replication, backup, restore và retention change.
- Admin login, MFA event và break-glass use.
- CI publisher identity và build provenance reference.

### 23.1. Metrics hữu ích

| Chỉ số | Mục đích |
|---|---|
| Publish rate by principal | Phát hiện publisher bất thường |
| Overwrite/reject attempts | Phát hiện cố thay version đã phát hành |
| Download volume by repository | Phát hiện bulk download hoặc exfiltration |
| New package/version count | Phát hiện package injection |
| Upstream cache miss/new artifact | Theo dõi dependency mới từ public source |
| Signature verification failures | Phát hiện artifact không đáng tin |
| Provenance policy failures | Phát hiện build source/builder sai |
| Vulnerability scan findings | Theo dõi rủi ro artifact |
| Quarantine/revocation count | Theo dõi incident và xử lý |
| Permission/token changes | Phát hiện privilege expansion |
| Replication lag/digest mismatch | Phát hiện lỗi đồng bộ |
| Storage growth/retention pressure | Phát hiện resource exhaustion |
| Anonymous/unauthorized access | Phát hiện exposure sai |

Đặt baseline theo repository và release cadence. Một đợt release lớn có thể tăng publish/download hợp lệ; correlate với build ID, change record và actor trước khi kết luận bất thường.

## 24. Ví dụ: private container registry và release pipeline

Một team phát triển dịch vụ `orders-api`. CI build image từ protected branch, tạo SBOM và provenance, chạy scan, ký digest rồi publish vào development repository. Release promoter verify evidence và promote cùng digest sang production registry. Kubernetes chỉ pull digest đã được phê duyệt.

| Thành phần | Quyền | Kiểm soát |
|---|---|---|
| Build job | Build, publish dev image | OIDC token ngắn hạn, không delete/admin |
| Scanner | Pull image, ghi scan result | Read-only artifact access |
| Signer | Ký digest đã qua policy | Identity riêng, key/KMS được bảo vệ |
| Release promoter | Promote digest | Protected environment approval |
| Production registry | Lưu release image | Immutable tag/version, private access |
| Deployment identity | Pull image đã duyệt | Read-only, repository allowlist |
| Repository admin | Cấu hình ACL/retention | MFA, JIT và audit |

Quy trình tham chiếu:

1. CI checkout commit bất biến từ protected branch.
2. Build trong ephemeral runner với toolchain đã pin.
3. Tạo image digest và SBOM.
4. Chạy test, vulnerability scan và policy checks.
5. Tạo provenance gắn với source commit, builder và artifact digest.
6. Signing job ký digest bằng identity được phê duyệt.
7. Publish vào development registry và verify lại digest.
8. Release promoter kiểm tra signature, provenance, SBOM và scan evidence.
9. Promote cùng digest sang production registry, không rebuild.
10. Deployment manifest pin digest; admission policy xác minh signature/provenance trước khi cho phép chạy.
11. Audit record liên kết commit, build ID, digest, approval và deployment.

Nếu một developer cố publish image khác dưới release tag, repository immutability và quyền publisher cần từ chối. Nếu tag bị thay ở upstream hoặc cache, deployment digest verification vẫn phải phát hiện nội dung không khớp.

## 25. Mẫu hồ sơ kiểm soát artifact repository

YAML sau minh họa inventory cho một repository OCI nội bộ. Các giá trị cần thay bằng cấu hình thực tế.

~~~yaml
artifact_repository:
  id: production-container-registry
  owner: platform-engineering
  environment: production
  repository:
    type: oci
    namespace: commerce
    endpoint_ref: private-registry-endpoint
    public_access: forbidden
    immutable_release: required
    upstreams:
      - approved-base-image-proxy
  access:
    developer: read_dev_publish_dev
    ci_publisher: publish_build_namespace_only
    release_promoter: promote_verified_digest
    deployment_identity: pull_release_only
    scanner: read_artifact_write_scan_metadata
    administrator: privileged_and_audited
  artifact:
    coordinate: orders-api
    version_policy: immutable
    deployment_reference: digest_pinned
    digest_algorithm: sha256
    signature: required
    signer_identity: protected_release_workflow
    provenance: required
    sbom: required
  security:
    vulnerability_scan: required
    malware_scan: policy_defined
    quarantine_on_policy_failure: true
    revoked_digest_block: required
    secret_in_artifact: forbidden
  network:
    private_connectivity: required
    publisher_allowlist: explicit
    consumer_allowlist: explicit
    tls: required
  lifecycle:
    retention: policy_defined
    delete_release: approval_required
    replication: approved_regions_only
    backup: immutable_or_versioned
  audit:
    publish_download_promote_delete: true
    acl_and_upstream_changes: true
    signature_and_scan_events: true
    log_credentials: false
  review:
    last_verified: "2026-11-28"
    test_suite: artifact-repository-security
~~~

Các trường như `immutable_release`, `signer_identity`, `quarantine_on_policy_failure` và `revoked_digest_block` là metadata kiểm soát tham chiếu, không phải schema chung của mọi repository product. Cần ánh xạ sang ACL, retention lock, signing service, admission policy và CI/CD gate tương ứng.

## 26. Kiểm thử artifact repository trong phạm vi được duyệt

Kiểm thử chỉ dùng repository, package, identity và artifact tổng hợp được cấp. Không publish package thử nghiệm lên public registry, không thay tag production, không xóa release hoặc thử credential trên repository ngoài scope.

### 26.1. Inventory và network

- Liệt kê repository, namespace, endpoint, upstream và replication.
- Xác minh public/private exposure theo policy.
- Kiểm tra publisher, consumer, admin và storage endpoint.
- Xác minh TLS hostname/certificate và redirect.
- Kiểm tra egress từ CI runner tới upstream được phê duyệt.
- Đối chiếu DNS, firewall, private endpoint và proxy.

### 26.2. Authentication và authorization

- Developer chỉ đọc/publish trong namespace được cấp.
- CI publisher không thể delete, overwrite release hoặc đổi ACL.
- Deployment identity chỉ pull artifact đã được allowlist.
- Scanner không thể publish artifact hoặc quản trị repository.
- Token sai/hết hạn bị từ chối.
- Anonymous publish/download bị chặn theo policy.
- Cross-project/namespace access bị từ chối ngoài quyền.
- Admin operation yêu cầu privileged identity và audit.

### 26.3. Integrity, immutability và provenance

- Thử publish lại cùng version với digest khác trong repository test.
- Xác minh immutable release từ chối overwrite.
- So sánh digest trước/sau upload, copy và replication.
- Verify signature với signer được phép.
- Signature của identity không được phép phải bị từ chối.
- Provenance phải khớp source commit, builder và artifact subject.
- SBOM phải gắn với đúng digest.
- Deployment policy phải chặn artifact revoked/quarantined.
- Thử thay tag trong test và xác minh digest pinning phát hiện khác biệt.

### 26.4. Dependency và upstream

- Xác minh package scope nội bộ resolve từ registry đúng.
- Kiểm tra lockfile và integrity hash.
- Thử package name tương tự trong môi trường test để đánh giá dependency confusion.
- Xác minh upstream ngoài allowlist bị chặn.
- Kiểm tra proxy cache không thay nội dung của version đã xác minh.
- Audit thay đổi upstream và cache policy.
- Kiểm tra package mới cần review trước khi được dùng trong release.

### 26.5. Scanning, quarantine và lifecycle

- Artifact chứa file thử nghiệm bị scanner phát hiện theo policy.
- Policy failure đưa artifact vào quarantine.
- Quarantine ngăn consumer pull/promote ngoài role điều tra.
- False-positive release cần approval và evidence.
- Kiểm tra retention, cleanup và restore.
- Xác minh revoked digest bị chặn ở deployment.
- Kiểm tra replication giữ nguyên digest/signature/attestation.
- Xác minh delete/overwrite/promotion có audit actor.

### 26.6. CI/CD và incident response

- Pull request từ fork không truy cập release credential.
- OIDC token bị ràng buộc đúng repository/workflow/ref.
- Signing job chỉ ký artifact đã qua gate.
- Runner ephemeral không giữ secret hoặc cache cross-trust.
- Kiểm tra log không lộ token/private key.
- Mô phỏng revoke publisher/signing identity trong test.
- Xác định downstream consumer theo digest/SBOM.
- Xác minh quy trình quarantine, rebuild và redeploy.

### 26.7. Điều kiện dừng

Dừng kiểm thử nếu repository hoặc artifact thuộc hệ thống ngoài scope, có package thật không được phép thay đổi, credential bị lộ, artifact thử nghiệm được consumer production sử dụng, hoặc thao tác gây gián đoạn build/deploy. Ghi repository ID, namespace, principal, artifact digest thử nghiệm, thời điểm và kết quả; không ghi credential hoặc nội dung package nhạy cảm. Báo đầu mối theo Rules of Engagement.

## 27. Sai lầm thường gặp

**Dùng tag làm bằng chứng integrity.** Tag có thể được thay đổi. Pin digest và verify signature/provenance.

**Cho CI publisher quyền admin.** Pipeline bị compromise có thể xóa hoặc thay toàn bộ repository. Tách publish, promote và admin.

**Cho phép overwrite version release.** Consumer có thể nhận nội dung khác dưới cùng coordinate. Bật immutability và audit mutation.

**Dùng chung namespace nội bộ với public package.** Package manager có thể resolve nhầm nguồn. Dùng scope nội bộ và source policy rõ ràng.

**Tin package vì nó nằm trong proxy cache.** Cache không chứng minh upstream an toàn. Verify digest, source và policy.

**Chỉ scan khi publish.** Lỗ hổng mới có thể xuất hiện sau release. Rescan theo inventory và vulnerability intelligence.

**Coi signature là bằng chứng code an toàn.** Signature chỉ xác minh identity và integrity theo trust policy. Cần review source, provenance, scan và build pipeline.

**Ký bằng key dùng chung trong CI.** Runner compromise có thể ký artifact giả. Dùng signing identity riêng, key protection và workload identity.

**Không gắn SBOM với digest.** SBOM có thể mô tả artifact khác. Ràng buộc subject digest và verify attestation.

**Rebuild khi promote.** Artifact có thể khác dù source giống nhau. Promote cùng digest sau khi verify.

**Không kiểm soát upstream và egress.** Build có thể tải package từ nguồn bất kỳ. Dùng proxy allowlist và network egress policy.

**Để developer secret vào build job không tin cậy.** Package install script có thể đọc secret. Tách build untrusted và release credential.

**Không bảo vệ cache giữa trust domain.** Pull request không tin cậy có thể đọc hoặc đầu độc cache dùng cho release. Tách cache và quyền.

**Xóa artifact cũ không theo retention policy.** Rollback và incident analysis có thể mất bằng chứng. Quản lý retention và legal hold.

**Coi replica là backup.** Delete hoặc compromise có thể lan sang bản sao. Duy trì backup độc lập và restore test.

**Không chặn artifact đã revoke ở deploy time.** Consumer có thể triển khai từ cache hoặc digest cũ. Enforce deny/revocation trong admission/deployment policy.

## 28. Quy trình rà soát artifact repository

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê package registry, binary repository, OCI registry, chart/plugin store và generic artifact repository.
2. Ghi owner, namespace, endpoint, region, public/private exposure và consumer.
3. Xác định producer, publisher, promoter, scanner, deployment identity và administrator.
4. Rà soát ACL, token scope, workload identity, MFA và quyền kế thừa.
5. Kiểm tra namespace ownership, package scope, dependency source và upstream allowlist.
6. Xác minh proxy cache, TLS, redirect, digest/integrity và immutable version.
7. Đánh giá signature, signer identity, provenance, SBOM và verification policy.
8. Rà soát vulnerability/malware scanning, quarantine, exception và revocation.
9. Kiểm tra CI runner, OIDC claim, signing job, cache và secret exposure.
10. Đối chiếu artifact digest với release record và deployed inventory.
11. Kiểm tra replication, backup, retention, deletion propagation và restore.
12. Rà soát admin API, IaC, audit log, alert và configuration drift.
13. Thực hiện controlled tests với identity và artifact tổng hợp trong scope được duyệt.
14. Ghi phát hiện, bằng chứng, Owner, mức ưu tiên và thời hạn khắc phục.
15. Cập nhật attack surface inventory khi repository, namespace, upstream, publisher hoặc release policy thay đổi.

Mỗi artifact release cần có source commit, builder identity, build ID, digest, signature, provenance, SBOM, scan result, approval và deployment consumer. Mỗi repository cần có owner, endpoint, namespace, ACL, upstream, retention, immutability và audit. Khi các thông tin này được liên kết, tổ chức có thể truy vết artifact từ source tới production và giới hạn tác động khi package, pipeline hoặc registry bị compromise.

## Kết luận

Artifact repository là điểm phân phối có ảnh hưởng rộng trong software supply chain. Bảo vệ nó cần kiểm kê repository, namespace, endpoint và ownership; tách publisher, consumer, promoter, scanner và admin; dùng workload identity cùng quyền tối thiểu; ngăn dependency confusion và upstream poisoning; giữ release immutable và pin digest; xác minh signature, provenance và SBOM; kết hợp vulnerability/malware scanning với quarantine và revocation; đồng thời bảo vệ CI runner, cache, replication, backup và deployment verification. Một artifact chỉ nên được triển khai khi digest và bằng chứng nguồn gốc đáp ứng policy. Khi repository, pipeline và consumer được liên kết bằng inventory và audit, tổ chức có thể phát hiện thay thế artifact và giới hạn lan truyền mã độc qua chuỗi cung ứng.
