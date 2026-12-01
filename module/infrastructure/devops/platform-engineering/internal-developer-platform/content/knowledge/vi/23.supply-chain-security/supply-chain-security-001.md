# Thiết lập nguồn tin cậy cho template, plugin và thành phần tích hợp

Internal Developer Platform (IDP) giúp developer khởi tạo service từ template, cài đặt plugin, kết nối công cụ và sử dụng các thành phần tích hợp như CI/CD, source control, secret manager, cloud provider, registry và observability. Mỗi thành phần được đưa vào nền tảng đều có thể ảnh hưởng tới mã nguồn, dữ liệu, credential và quyền vận hành của nhiều team. Một template độc hại có thể sinh ra pipeline lấy cắp token; một plugin có quyền quá rộng có thể đọc repository hoặc secret; một integration endpoint giả mạo có thể nhận webhook hoặc dữ liệu nhạy cảm.

Vì vậy, IDP cần một mô hình trust rõ ràng cho những gì được đưa vào catalog và được phép chạy. Nguồn tải xuống đáng tin không tự động chứng minh nội dung an toàn; chữ ký hợp lệ chỉ chứng minh artifact khớp với khóa ký; provenance cho biết artifact được tạo từ nguồn và quy trình nào; còn policy runtime quyết định thành phần được phép làm gì trong môi trường cụ thể. Các lớp này cần kết hợp để giảm nguy cơ giả mạo, thay thế package, chiếm quyền publisher và lạm dụng quyền tích hợp.

Bài viết trình bày cách thiết lập trust roots, xác minh publisher và artifact, quản lý template/plugin/integration, áp dụng chữ ký và provenance, kiểm soát dependency, giới hạn quyền runtime, giám sát liên tục và xử lý khi nguồn tin cậy bị xâm phạm. Mục tiêu là để developer có thể khám phá và sử dụng thành phần nền tảng qua một quy trình nhất quán, trong khi platform team kiểm soát được nguồn gốc, tính toàn vẹn, quyền hạn và vòng đời của từng thành phần.

## Trust model cho hệ sinh thái IDP

Trust model mô tả ai được phép cung cấp thành phần, cách xác minh thành phần đó và những điều kiện cần đạt trước khi nó được sử dụng. Không nên gom mọi thứ vào một nhãn `trusted` duy nhất vì các câu hỏi về danh tính publisher, tính toàn vẹn artifact, quy trình build và quyền runtime là những vấn đề khác nhau.

### Bốn câu hỏi cần trả lời

1. **Who published it?** Publisher là ai, danh tính được xác minh bằng cách nào và có chịu trách nhiệm cho thành phần không?
2. **What exactly is it?** Artifact/version/digest nào được cung cấp; nội dung có bị thay đổi sau khi review hoặc phát hành không?
3. **How was it produced?** Nguồn, dependency, builder, workflow và approval nào tạo ra artifact?
4. **What may it do?** Thành phần được phép đọc/ghi tài nguyên, gọi API, sử dụng credential hoặc thực thi code trong phạm vi nào?

Một nguồn có thể xác thực publisher tốt nhưng build pipeline của publisher bị chiếm quyền. Một artifact có chữ ký hợp lệ nhưng chứa dependency độc hại. Một plugin được kiểm tra source nhưng runtime lại được cấp quyền đọc mọi secret. Vì vậy, trust phải được đánh giá theo nhiều lớp và theo đúng context sử dụng.

### Các lớp trust

| Lớp | Điều cần xác minh | Ví dụ kiểm soát |
| --- | --- | --- |
| Publisher identity | Tổ chức/cá nhân phát hành có đúng danh tính và được phê duyệt không? | Verified publisher, ownership review, MFA, signing identity |
| Source integrity | Source repository và revision có đúng nguồn đã duyệt không? | Protected branch, signed commit/tag, immutable revision |
| Artifact integrity | Artifact tải về có đúng artifact đã phát hành không? | Digest, signature verification, immutable registry |
| Build provenance | Artifact được build từ source/builder/workflow nào? | Signed provenance attestation, isolated build |
| Dependency integrity | Dependency có đúng phiên bản và nguồn không? | Lockfile, checksum, trusted registry, SBOM |
| Policy compliance | Thành phần có đáp ứng yêu cầu bảo mật/lifecycle không? | Vulnerability/license scan, policy-as-code |
| Runtime authorization | Thành phần được phép làm gì khi chạy? | Least privilege, sandbox, scoped token, egress policy |
| Operational trust | Thành phần có được cập nhật, giám sát và thu hồi khi cần không? | Owner, support path, expiry, incident process |

### Trust là quyết định có phạm vi và thời hạn

Một plugin có thể được phê duyệt cho môi trường development nhưng không được chạy trong production. Một template có thể được dùng cho project nội bộ nhưng chưa được phép sinh workload xử lý dữ liệu nhạy cảm. Một publisher có thể được tin cậy cho một namespace package nhất định, không phải mọi package cùng tên.

Trust decision nên gắn với:

- component ID và immutable version/digest;
- publisher identity và nguồn phát hành;
- mục đích sử dụng và environment;
- permission/capability được yêu cầu;
- evidence được kiểm tra và policy version;
- approver, owner và thời điểm phê duyệt;
- thời hạn hoặc điều kiện review lại;
- trạng thái revoke/quarantine nếu có sự cố.

Không nên coi một lần approve là vĩnh viễn. Publisher có thể đổi owner, signing key có thể bị lộ, dependency có thể xuất hiện lỗ hổng và plugin có thể phát hành phiên bản mới với quyền khác.

## Thiết lập trust roots và danh mục nguồn được phép

Trust root là cơ sở mà hệ thống dùng để xác minh danh tính hoặc chữ ký: CA certificate, public key, identity issuer, registry namespace hoặc publisher account được tổ chức quản lý. Trust root cần có owner, quy trình bootstrap, rotation, revocation và audit.

### Phân loại nguồn cung cấp

| Loại nguồn | Ví dụ | Kiểm soát cần có |
| --- | --- | --- |
| Internal source | Git organization, template repository, internal plugin registry | Ownership nội bộ, protected branch, review và release identity |
| Approved vendor | Plugin hoặc integration do vendor cung cấp | Vendor due diligence, publisher verification, contract và support contact |
| Public ecosystem | Package registry, plugin marketplace, public template | Allowlist, namespace verification, signature/provenance và scan |
| Community contribution | Template hoặc plugin do cộng đồng gửi | Quarantine, review độc lập, sandbox test và approval trước publish |
| User-provided source | URL hoặc repository do team tự cấu hình | Policy theo environment, source pinning và owner chịu trách nhiệm |

Không nên cho phép mọi project tải trực tiếp từ Internet trong lúc build hoặc runtime nếu không có kiểm soát. Một internal proxy/registry có thể cache và kiểm tra package, nhưng proxy chỉ là điểm kiểm soát phân phối; nó không biến mọi nội dung được proxy thành an toàn.

### Registry và namespace policy

Đặt quy tắc rõ cho namespace và tên package để giảm dependency confusion và typosquatting:

- dành trước namespace cho package nội bộ;
- xác định registry ưu tiên cho từng ecosystem;
- không fallback âm thầm từ internal package sang public registry;
- yêu cầu owner cho namespace quan trọng;
- dùng immutable version/digest cho release được promote;
- ghi lại source registry và publisher trong metadata;
- hạn chế publish package có tên gần giống package nhạy cảm;
- kiểm tra package mới xuất hiện trong dependency graph.

Ví dụ, nếu `@company/platform-sdk` là package nội bộ, build phải resolve từ registry nội bộ đã cấu hình. Nếu registry nội bộ không khả dụng, pipeline nên fail hoặc dùng cache đã xác minh theo policy; không tự động tải package cùng tên từ public registry.

### Quản lý trust root

Mỗi trust root cần có inventory:

- ID, loại và thuật toán;
- public certificate/key hoặc issuer reference;
- owner và mục đích;
- phạm vi package/registry/environment;
- ngày bắt đầu và hết hạn;
- cách rotate và overlap key;
- trạng thái revoked/suspended;
- vị trí audit và dependency sử dụng.

Private signing key cần được giữ trong KMS/HSM hoặc signing service có access control, audit và policy. Không đưa private key vào repository, template, CI variable dạng plain text hoặc developer workstation dùng chung. Quyền yêu cầu ký cần tách khỏi quyền quản trị trust root.

## Xác minh publisher và nguồn template

Template là điểm khởi đầu của nhiều service. Nó có thể tạo code, Dockerfile, workflow, IaC, policy và dependency mặc định. Vì vậy, tin cậy template cần xác minh cả nguồn, revision, người review và artifact/template package đã publish.

### Danh tính publisher

Publisher record nên chứa:

- organization/team và accountable owner;
- repository canonical URL và namespace;
- contact/security reporting channel;
- signing identity hoặc trusted CI identity;
- reviewer/approver cho release;
- lịch sử phiên bản và advisory;
- trạng thái verified, suspended hoặc revoked.

Tên hiển thị hoặc avatar trên catalog không đủ để xác thực publisher. Cần liên kết danh tính với tổ chức qua quy trình có thẩm quyền, chẳng hạn xác nhận domain/repository ownership và quyền phát hành.

### Kiểm soát repository template

- bảo vệ branch chính và yêu cầu review độc lập;
- giới hạn ai có thể sửa workflow build/release;
- yêu cầu signed tag hoặc release do trusted automation tạo;
- không cho fork không tin cậy dùng credential release;
- kiểm tra CODEOWNERS và thay đổi permission-sensitive;
- quét secret, dependency và IaC trước khi publish;
- giữ release artifact immutable và có digest;
- ghi source commit, template version và build run ID.

Một template được lấy từ repository đã xác minh vẫn cần kiểm tra revision cụ thể. Nếu branch có thể thay đổi, hai lần tạo project từ cùng một template name có thể sinh nội dung khác nhau. Nên pin template version hoặc commit digest và lưu provenance trong project được tạo.

### Template manifest

Một manifest có thể mô tả metadata và yêu cầu trust:

```yaml
apiVersion: platform.example/v1
kind: ProjectTemplate
metadata:
  id: service-go-standard
  version: 2.4.1
  owner: team:developer-platform
  source:
    repository: https://git.example.internal/platform/templates
    revision: 8d91f0a
  artifact:
    digest: sha256:4c2e...a91b
    signature: required
  provenance:
    issuer: https://ci.example.internal
    workflow: template-release
spec:
  supportedLanguages: [go]
  requiredApprovals: 1
  permissions:
    createsRepository: true
    provisionsProduction: false
```

Đây là schema minh họa. Platform cần validate manifest, xác minh digest/signature và so sánh permission khai báo với policy thực thi. Manifest tự khai báo `signature: required` không chứng minh signature hợp lệ.

### Kiểm tra nội dung template

Review template cần chú ý:

- script có chạy lệnh từ URL mutable không;
- workflow có quyền `write-all` hoặc token không cần thiết không;
- Dockerfile có tải binary không pin digest không;
- dependency có trỏ tới package registry không được phép không;
- IaC có mở network/security group quá rộng không;
- secret hoặc credential mặc định có xuất hiện không;
- hook/post-generation script có thực thi code không rõ nguồn không;
- template có tắt test, scan hoặc signature verification không;
- default branch protection và release workflow có an toàn không.

Template nên được chạy thử trong sandbox với fixture giả, network hạn chế và credential không có quyền production. Chỉ đọc source code chưa đủ để hiểu hành vi của generator hoặc post-create hook.

## Quản lý plugin và extension

Plugin có thể mở rộng portal, workflow engine, catalog, IDE hoặc automation. Vì plugin thường chạy code hoặc được cấp quyền gọi API, cần quản lý như một software component có lifecycle và permission manifest.

### Plugin metadata và capability

Catalog plugin nên công bố:

- plugin ID, version, publisher và source;
- artifact digest và signature/provenance;
- chức năng và extension point;
- API/capability cần sử dụng;
- dữ liệu có thể đọc/ghi;
- network destination hoặc external endpoint;
- runtime model: in-process, isolated process, container hoặc remote service;
- supported platform version;
- license, vulnerability status và support lifecycle;
- owner, contact và deprecation policy.

### Permission manifest theo capability

Tránh quyền rộng kiểu `admin` nếu có thể khai báo capability nhỏ:

| Capability | Ý nghĩa | Ví dụ giới hạn |
| --- | --- | --- |
| `catalog:read` | Đọc service metadata | Chỉ project hoặc namespace được cấp |
| `catalog:write` | Cập nhật metadata | Chỉ field và service do plugin quản lý |
| `repository:read` | Đọc source metadata | Repository allowlist |
| `repository:write` | Tạo branch/PR hoặc sửa file | Chỉ repository được user authorize |
| `pipeline:trigger` | Khởi chạy workflow | Chỉ pipeline ID và environment được phép |
| `secret:reference:read` | Đọc metadata reference | Không trả secret value |
| `secret:value:read` | Đọc secret value | Chỉ workload/operation scope hẹp, approval nếu cần |
| `deployment:request` | Yêu cầu deploy | Environment, service và approval gate rõ |
| `network:egress` | Gọi external endpoint | Domain/port allowlist |

Permission cần gắn với user intent và resource scope. Plugin có thể yêu cầu capability khi cài đặt, nhưng user hoặc administrator phải xem được lý do và phê duyệt theo policy. Cần hỗ trợ thu hồi quyền và xem lại grant sau khi plugin được nâng cấp.

### Cô lập runtime

Nếu plugin thực thi code, cần giới hạn blast radius:

- sandbox hoặc process/container isolation;
- filesystem read/write allowlist;
- CPU/memory/time limit;
- network egress restriction;
- không mount host credential hoặc Docker socket tùy tiện;
- secret chỉ cấp qua broker và scope theo operation;
- log/redaction và audit invocation;
- plugin-to-plugin isolation;
- kill switch và disable nhanh khi có incident.

Plugin remote service cũng cần được kiểm soát: endpoint identity, TLS, request signing, token audience, data residency và support ownership. Chạy plugin bên ngoài không loại bỏ rủi ro; nó chuyển một phần trust sang vendor/operator.

### Review thay đổi plugin theo version

Một bản nâng cấp có thể thêm capability hoặc thay đổi cách xử lý dữ liệu. Không tự động kế thừa approval của version trước. Khi version mới yêu cầu quyền mới, platform cần hiển thị diff permission, re-evaluate policy và yêu cầu approval lại nếu cần.

Với plugin có quyền cao, dùng staged rollout: sandbox, internal tenant, nhóm pilot rồi mới mở rộng. Có thể pin version cho tenant critical và chỉ tự động update các plugin có compatibility/policy rõ.

## Xác minh thành phần tích hợp và endpoint

Integration nối IDP với source control, CI/CD, cloud, ticketing, chat, identity, registry hoặc observability. Trust cần bao phủ cả software connector lẫn hệ thống đích và đường truyền dữ liệu.

### Xác thực endpoint

- chỉ dùng endpoint HTTPS với certificate chain hợp lệ;
- xác minh hostname/SAN và issuer theo trust policy;
- dùng mTLS khi cần xác thực hai chiều giữa service;
- pin trust anchor hoặc certificate theo policy phù hợp, có quy trình rotation;
- không tắt TLS verification để xử lý lỗi kết nối;
- giới hạn egress tới domain/port cần thiết;
- xác minh webhook signature và timestamp để chống giả mạo/replay;
- dùng audience và scope đúng cho token gửi tới endpoint.

Không hard-code IP hoặc certificate fingerprint mà không có quy trình cập nhật. Pinning quá cứng có thể làm integration ngừng hoạt động khi certificate rotate; không pin gì cả cũng có thể mở rộng trust ngoài dự kiến. Chọn trust model phù hợp và test rotation.

### OAuth và service identity

Integration nên dùng identity riêng, có owner và permission tối thiểu. Không dùng personal access token của một nhân viên làm credential lâu dài cho connector.

Các nguyên tắc:

- ưu tiên OAuth authorization code hoặc workload/client credential flow phù hợp với loại actor;
- scope chỉ gồm API cần thiết;
- access token có audience đúng resource server;
- refresh token được bảo vệ trong secret manager và có rotation/revocation;
- client secret không xuất hiện trong log hoặc config repository;
- phân tách identity theo environment và integration instance;
- audit ai cấp quyền, ai revoke và connector nào sử dụng.

Với user-delegated integration, phải thể hiện plugin hành động thay mặt user và lưu actor/delegation context. Với machine-to-machine integration, dùng service principal/workload identity riêng và không giả mạo user identity.

### Webhook trust

Webhook receiver cần:

- xác minh HMAC/signature bằng secret được quản lý an toàn hoặc asymmetric signature;
- kiểm tra timestamp và replay window;
- deduplicate event ID;
- giới hạn payload size và schema;
- xác minh source/tenant binding;
- không thực thi command trực tiếp từ payload;
- lưu raw payload theo retention/access policy;
- ghi correlation ID và kết quả xử lý.

IP allowlist có thể là một lớp bổ sung nhưng không thay thế signature verification. IP có thể thay đổi hoặc bị chia sẻ; chữ ký và event identity xác minh nội dung đến từ nguồn có key phù hợp.

## Chữ ký artifact và kiểm tra digest

Chữ ký số giúp xác minh artifact được ký bởi một key/identity được tin cậy và nội dung không bị thay đổi kể từ khi ký. Digest giúp định danh chính xác bytes của artifact. Hai yếu tố này cần được kiểm tra ở thời điểm publish và consume.

### Digest và signature

Một quy trình cơ bản:

1. Build artifact từ source revision đã xác định.
2. Tính digest bằng thuật toán được tổ chức chấp nhận.
3. Ký digest hoặc artifact bằng signing identity được quản lý.
4. Publish artifact cùng signature và metadata.
5. Consumer tải artifact và tính lại digest.
6. Xác minh signature theo trust root và kiểm tra signer identity.
7. So sánh artifact digest với release record/provenance.
8. Chỉ promote nếu tất cả policy bắt buộc đạt.

Tag như `latest`, `stable` hoặc `v2` có thể bị thay đổi nếu registry không enforce immutability. Với production deployment, nên tham chiếu digest hoặc version bất biến và lưu digest thực tế đã chạy.

### Chữ ký không chứng minh nội dung lành tính

Một artifact có chữ ký hợp lệ vẫn có thể chứa lỗ hổng hoặc code độc hại nếu publisher/build process bị chiếm quyền. Signature trả lời “artifact này có được ký bởi identity tương ứng và có bị thay đổi không?”, không trả lời “artifact có an toàn trong mọi ngữ cảnh không?”. Cần kết hợp provenance, source review, vulnerability scan, policy và runtime isolation.

### Quản lý signing key

- giữ private key trong KMS/HSM hoặc signing service;
- hạn chế principal được yêu cầu ký;
- tách quyền build, approve và sign khi mức rủi ro yêu cầu;
- dùng short-lived signing identity/federation nếu có thể;
- ghi audit mỗi lần ký;
- rotate key và quản lý overlap;
- duy trì revocation/denylist khi key bị lộ;
- xác định cách xử lý artifact đã ký bằng key bị compromise.

Nếu key bị lộ, cần xác định khoảng thời gian và artifact được ký trong thời gian đó, không chỉ rotate key rồi coi mọi release cũ vẫn tin cậy.

## Provenance, attestation và SBOM

Provenance mô tả artifact được tạo ra như thế nào: source repository/revision, builder, workflow, parameters và thời điểm. Attestation là tuyên bố có cấu trúc được ký bởi một identity về thuộc tính của artifact. SBOM liệt kê component/dependency trong artifact theo format và scope đã định nghĩa.

### Provenance cần thể hiện điều gì?

- subject artifact và digest;
- source repository và immutable revision;
- builder identity và build environment;
- workflow definition/revision;
- dependency resolution input;
- build parameters có liên quan;
- thời điểm và run ID;
- signer/issuer identity;
- kết quả policy/test nếu được attested.

Một provenance claim chỉ đáng tin khi issuer được xác thực, attestation được ký, nội dung được kiểm tra theo schema và build system có mức bảo vệ phù hợp. Một file JSON tự tạo trong repository không phải provenance đáng tin chỉ vì nó có trường `builder`.

### SBOM và dependency visibility

SBOM giúp nhận diện package/component khi có vulnerability advisory hoặc license issue. Cần lưu:

- SBOM gắn với artifact digest;
- tool và format/version đã tạo;
- thời điểm tạo và build provenance;
- direct/transitive dependency nếu công cụ hỗ trợ;
- package URL/version và supplier metadata;
- kết quả policy scan hoặc exception liên quan.

SBOM không chứng minh dependency an toàn; nó giúp biết thành phần nào có mặt để đánh giá. Nếu SBOM không đầy đủ hoặc chỉ mô tả source chứ không mô tả artifact cuối, cần thể hiện limitation.

### SLSA và mức độ bảo đảm build

SLSA là một framework để tăng mức bảo đảm cho software artifact và build provenance. Tổ chức có thể đặt target theo rủi ro: build trên hosted/isolated infrastructure, source revision được xác định, build process được kiểm soát, provenance được sinh và ký, artifact được kiểm tra trước promotion. Không nên dùng một nhãn SLSA hoặc “compliant” nếu chưa đáp ứng yêu cầu cụ thể của phiên bản/framework được viện dẫn.

### Policy promotion

Một release policy có thể yêu cầu:

- digest có signature hợp lệ;
- signer nằm trong trusted identity set;
- provenance trỏ tới protected repository/revision;
- build workflow nằm trong allowlist;
- SBOM có mặt và scan đã chạy;
- vulnerability vượt ngưỡng không còn finding chưa xử lý;
- license policy đạt hoặc exception được phê duyệt;
- artifact không bị quarantine/revoked;
- runtime target đáp ứng policy tương ứng.

Policy nên trả reason code cụ thể để publisher sửa được vấn đề. Không nên chỉ trả `untrusted artifact` mà không cho biết signature, provenance hay scan check nào thất bại.

## Kiểm soát dependency và package resolution

Template và plugin thường kéo theo dependency trực tiếp và bắc cầu. Rủi ro có thể đến từ dependency bị chiếm quyền, package cùng tên từ registry khác, version mutable hoặc maintainer account bị takeover.

### Dependency pinning

- dùng lockfile được commit và review;
- pin version chính xác cho production build;
- xác minh checksum/digest nếu ecosystem hỗ trợ;
- giới hạn registry theo namespace;
- không dùng wildcard hoặc floating tag cho artifact quan trọng;
- cập nhật dependency qua pull request có scan/test;
- lưu dependency graph và SBOM gắn với artifact;
- có quy trình exception cho package không thể pin theo version.

Pinning giảm thay đổi bất ngờ nhưng không làm package an toàn. Một version bị pin vẫn có thể chứa lỗ hổng; cần vulnerability monitoring và update cadence.

### Dependency confusion và typosquatting

Dependency confusion xảy ra khi package manager resolve nhầm package cùng tên từ registry không đúng. Typosquatting dùng tên gần giống package phổ biến để đánh lừa người dùng hoặc pipeline.

Kiểm soát:

- reserve namespace nội bộ;
- cấu hình registry precedence rõ;
- không fallback public cho package private;
- verify publisher và package namespace;
- cảnh báo tên package mới gần giống package nội bộ;
- review dependency URL, Git reference và package source;
- dùng proxy registry với policy và cache kiểm soát.

### Dependency update workflow

Bot update dependency cần tạo PR có version diff, changelog/advisory, test result và source registry. Bot không nên tự merge package có permission hoặc runtime impact cao mà không có review. Với critical vulnerability, có thể dùng expedited workflow nhưng vẫn giữ evidence và approval phù hợp.

## Trust policy xuyên suốt lifecycle

Trust không kết thúc ở thời điểm component được cài đặt. Template/plugin/integration cần được kiểm tra khi onboard, khi update, khi chạy và khi có advisory/incident.

### Lifecycle gate

| Giai đoạn | Kiểm tra | Kết quả |
| --- | --- | --- |
| Discover | Publisher, source, ownership, category | Component đủ metadata để đánh giá |
| Intake | License, permission, data flow, network, support | Chấp nhận review hoặc reject |
| Verify | Signature, digest, provenance, SBOM, scan | Evidence được xác minh |
| Approve | Risk, environment, scope, approver | Trust decision có phạm vi |
| Publish | Immutable version, release metadata, catalog entry | Component có thể được discover |
| Install/consume | Version/digest, permission grant, policy | Consumer chỉ dùng artifact được phép |
| Monitor | Vulnerability, key status, owner, usage, behavior | Trust được đánh giá lại |
| Update | Diff version, permission, provenance và policy | Re-approval khi có thay đổi rủi ro |
| Revoke/retire | Disable, quarantine, rotate, migrate consumer | Thành phần không còn được sử dụng |

### Admission decision

Một policy engine có thể đưa ra quyết định:

- `ALLOW`: tất cả yêu cầu bắt buộc đạt trong scope;
- `ALLOW_WITH_CONDITIONS`: được phép với giới hạn hoặc thời hạn;
- `REVIEW_REQUIRED`: cần human approval hoặc evidence bổ sung;
- `DENY`: không đạt policy;
- `QUARANTINE`: tạm ngăn phân phối/chạy để điều tra.

Không nên coi `REVIEW_REQUIRED` là `ALLOW` trong pipeline tự động. Quarantine cần ngăn cả cài đặt mới và promotion; với component đã được cài, cần xác định có cần disable hoặc isolate runtime hay không.

### Policy-as-code minh họa

```text
deny if component.publisher.status != "VERIFIED"
deny if component.artifact.digest is missing
deny if not verify_signature(component.artifact)
deny if not verify_provenance(component.provenance)
deny if component.source.registry not in approved_registries
deny if component.permissions exceed approved_capabilities
deny if component.vulnerability_status == "QUARANTINED"
require_approval if component.permissions includes "secret:value:read"
require_approval if component.environment == "production"
allow if all_required_evidence_is_current
```

Đây là logic minh họa, không phải cú pháp của policy engine cụ thể. Policy cần có version, test fixture, owner và quy trình exception. `verify_signature` và `verify_provenance` phải kiểm tra cryptographic evidence thực tế, không chỉ kiểm tra field tồn tại.

## Quản lý thay đổi, update và revoke trust

Component đáng tin hôm nay có thể trở nên không đáng tin ngày mai. Publisher có thể bị chiếm quyền, signing key bị lộ, dependency xuất hiện CVE hoặc plugin phát hành version mới có behavior khác.

### Trigger đánh giá lại

- publisher đổi ownership hoặc domain;
- signing key/certificate hết hạn, rotate hoặc bị compromise;
- artifact digest thay đổi dưới cùng version/tag;
- provenance thiếu, sai hoặc issuer bị revoke;
- vulnerability advisory mới ảnh hưởng dependency;
- plugin thêm permission hoặc endpoint mới;
- template thay đổi script, workflow hoặc IaC;
- integration endpoint đổi host/certificate/scope;
- component không còn owner/support;
- hành vi runtime khác baseline hoặc có dấu hiệu exfiltration.

### Quy trình quarantine/revoke

1. Xác định component ID, version/digest, publisher và consumer bị ảnh hưởng.
2. Đánh giá mức độ khẩn cấp, quyền đã cấp và dữ liệu có thể truy cập.
3. Đặt trạng thái `QUARANTINED` hoặc `REVOKED` trong registry/catalog/policy service.
4. Chặn cài đặt mới và promotion; disable plugin/integration nếu cần.
5. Thu hồi token, signing key hoặc certificate liên quan.
6. Xác định project/workload đang sử dụng component qua inventory/provenance.
7. Thông báo owner và cung cấp version thay thế hoặc mitigation.
8. Scan lại artifact/cache và đánh giá có cần rebuild/redeploy không.
9. Lưu incident evidence, timeline, quyết định và exception.
10. Chỉ khôi phục trust sau khi root cause được xử lý và evidence được xác minh lại.

Không chỉ xóa component khỏi catalog vì consumer đã cài có thể vẫn giữ binary hoặc process đang chạy. Revoke cần bao phủ registry, deployment pipeline, runtime grant, credential và consumer inventory.

### Signing key compromise

Khi private signing key bị lộ:

- revoke key/identity và cập nhật trust root;
- xác định thời gian bắt đầu compromise nếu có thể;
- tìm toàn bộ artifact được ký trong cửa sổ ảnh hưởng;
- phân biệt artifact ký trước/sau thời điểm nghi ngờ;
- quarantine và re-sign/rebuild từ source đã xác minh;
- kiểm tra build identity và workflow có bị chiếm quyền không;
- cập nhật verifier/allowlist để từ chối key bị revoke;
- thông báo consumer và theo dõi rollout artifact thay thế.

Không nên tin lại artifact chỉ vì digest không đổi; key compromise ảnh hưởng tới độ tin cậy của chữ ký, dù bytes vẫn nguyên vẹn.

## Kiểm thử trust controls

Trust control cần được kiểm thử như code và workflow. Test nên bao gồm cả happy path và các tình huống giả mạo, thay thế, hết hạn, permission escalation và partial failure.

### Test matrix

| Tình huống | Cách kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Publisher chưa verify | Đưa package từ publisher mới vào intake | `REVIEW_REQUIRED` hoặc `DENY` |
| Digest bị thay đổi | Sửa bytes sau khi ký | Signature/digest verification fail |
| Signature không hợp lệ | Dùng key không nằm trong trust root | Reject artifact |
| Signing key revoked | Verify artifact ký bằng key đã revoke | Không promote theo policy |
| Provenance sai source | Attestation trỏ repository/revision không được phép | Reject hoặc quarantine |
| Build workflow không trusted | Artifact được build từ unprotected workflow | Không đạt promotion gate |
| Dependency confusion | Private package không có ở internal registry nhưng xuất hiện public package cùng tên | Không fallback public |
| Plugin xin quyền mới | Version mới thêm `secret:value:read` | Permission diff và re-approval |
| Plugin gọi endpoint ngoài allowlist | Runtime sandbox thực hiện egress | Connection bị chặn và audit |
| Webhook replay | Gửi lại event cũ trong replay window | Deduplicate/reject |
| TLS certificate không hợp lệ | Dùng cert hết hạn hoặc hostname mismatch | Integration fail closed và báo lỗi rõ |
| SBOM thiếu | Publish artifact không có SBOM theo policy | Quarantine hoặc block promotion |
| Vulnerability mới | Đưa advisory vào scanner feed | Tìm consumer và đánh giá lại trust |
| Publisher bị suspend | Thử install version đã publish | Không cho cài mới; consumer được cảnh báo |
| Registry unavailable | Mô phỏng outage | Dùng cache đã xác minh theo policy hoặc fail; không fallback không kiểm soát |

### Test policy và exception

- policy unit test cho từng rule;
- negative test để xác nhận deny đúng;
- test exception có owner, scope và expiry;
- test policy version rollback;
- test permission diff khi plugin update;
- test revocation propagation tới registry và runtime;
- test audit completeness và không log secret;
- test false positive workflow không tạo bypass rộng.

### Test end-to-end

Một bài test end-to-end có thể tạo project từ template đã ký, build artifact trong trusted CI, sinh provenance/SBOM, publish vào registry, verify digest/signature, đánh giá policy rồi deploy bằng workload identity. Sau đó test thay artifact bằng digest khác hoặc revoke signer để xác nhận promotion bị chặn.

## Ví dụ end-to-end: onboard template và plugin cho ledger-api

Platform team muốn công bố template Go và plugin tích hợp service catalog cho team phát triển `ledger-api`.

1. **Publisher registration:** team `developer-platform` được xác minh ownership repository và signing identity.
2. **Template review:** branch protection, CODEOWNERS, workflow, Dockerfile, dependency, IaC và post-generation script được review.
3. **Build:** trusted CI build template package từ immutable commit; runner ephemeral và không nhận production credential.
4. **Evidence:** pipeline tạo digest, signature, provenance và SBOM; evidence gắn với release version.
5. **Admission:** policy xác minh signer, source revision, registry, scan result và permission manifest.
6. **Publish:** template version `2.4.1` được đưa vào internal catalog dưới trạng thái approved.
7. **Plugin intake:** plugin publisher khai báo capability `catalog:read` và `catalog:write` trong phạm vi project được authorize.
8. **Sandbox:** plugin được chạy trong tenant test, giới hạn egress, CPU/memory và secret access.
9. **Permission approval:** platform owner review capability và phê duyệt scope; plugin không nhận quyền đọc secret value.
10. **Consumer install:** team tạo `ledger-api` từ template version đã pin và cài plugin qua catalog; project record lưu source/digest/provenance.
11. **Continuous monitor:** scanner phát hiện vulnerability mới trong dependency của plugin; catalog chuyển version liên quan sang `REVIEW_REQUIRED` hoặc `QUARANTINED` theo severity.
12. **Response:** platform team xác định consumer, chặn install mới, cung cấp version đã vá và theo dõi update.

Nhờ lưu template/plugin version và digest trong project metadata, platform team có thể tìm các service bị ảnh hưởng mà không cần đoán từ tên repository. Developer biết phiên bản nào được dùng và vì sao một update bị yêu cầu.

## Đo lường hiệu quả trust program

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Publisher | Tỷ lệ component có publisher verified và owner active | Mức độ rõ nguồn cung |
| Integrity | Tỷ lệ release có digest/signature hợp lệ | Độ bao phủ xác minh artifact |
| Provenance | Tỷ lệ artifact có provenance đạt policy | Khả năng truy nguồn build |
| SBOM | Tỷ lệ artifact có SBOM gắn digest | Khả năng nhận diện dependency |
| Policy | Admission deny/review/quarantine rate | Hiệu quả và độ chính xác của gate |
| Permission | Plugin grant vượt baseline hoặc cần exception | Mức độ rủi ro quyền runtime |
| Freshness | Tuổi của evidence, scan và publisher review | Trust evidence còn mới không |
| Vulnerability | Time to identify affected consumers và time to remediate | Tốc độ xử lý advisory |
| Revocation | Time to block install/promotion/runtime use | Hiệu quả thu hồi trust |
| Developer experience | Time to discover/install approved component | Guardrail có thuận tiện không |
| Governance | Exception age, ownerless component và overdue review | Nợ trust và lifecycle |

Không nên tối ưu bằng cách tăng tỷ lệ allow hoặc giảm số review. Một policy có nhiều deny đúng có thể đang ngăn rủi ro thực tế. Cần xem thêm false positive, thời gian xử lý, mức bao phủ evidence và incident sau khi component được cho phép.

## Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Tin mọi package từ registry phổ biến | Package độc hại vẫn có thể được publish ở nguồn đó | Publisher, namespace, signature và policy verification |
| Chỉ kiểm tra HTTPS | Không xác minh publisher hoặc artifact integrity | Digest, signature, provenance và source identity |
| Coi chữ ký hợp lệ là artifact an toàn | Build pipeline/publisher có thể bị compromise | Kết hợp source review, provenance, scan và runtime control |
| Dùng branch/tag mutable làm template version | Cùng tên version sinh nội dung khác nhau | Pin immutable revision/digest |
| Plugin có quyền admin mặc định | Blast radius lớn nếu plugin bị compromise | Capability permission và sandbox |
| Dùng PAT cá nhân cho integration | Connector phụ thuộc vòng đời nhân viên | Service identity/workload identity riêng |
| Fallback sang public registry | Dependency confusion | Namespace reservation và registry precedence |
| Chỉ scan lúc publish | Vulnerability mới không được phát hiện | Continuous monitoring và re-evaluation |
| Approval plugin version cũ áp dụng cho mọi version | Version mới có thể thêm permission hoặc behavior | Permission diff và re-approval |
| Quarantine chỉ xóa catalog entry | Binary/runtime vẫn có thể đang hoạt động | Consumer inventory, disable, revoke và remediation |
| Không quản lý signing key rotation | Artifact không thể verify hoặc key compromise kéo dài | Key lifecycle, overlap và revocation |
| SBOM không gắn artifact digest | Không biết SBOM mô tả binary nào | Bind SBOM/provenance với immutable digest |
| Không có owner cho component | Không ai xử lý advisory hoặc support | Owner bắt buộc và lifecycle review |
| Exception vô thời hạn | Policy bypass trở thành mặc định | Scope, approver, compensating control và expiry |

## Checklist thiết lập nguồn tin cậy

Trước khi đưa template, plugin hoặc integration vào catalog, platform team nên xác nhận:

- publisher identity và accountable owner được xác minh;
- source repository/registry/namespace nằm trong policy;
- version và artifact được định danh bằng revision/digest bất biến;
- branch, release và signing workflow được bảo vệ;
- signature được verify bằng trust root hiện hành;
- provenance trỏ tới source, builder và workflow được phép;
- SBOM được tạo và gắn với artifact digest;
- dependency được pin và resolve từ registry có kiểm soát;
- vulnerability/license policy được đánh giá;
- permission manifest nêu capability, scope và data flow;
- plugin/integration runtime có isolation và egress control phù hợp;
- OAuth/service identity dùng scope tối thiểu và có owner;
- webhook/TLS endpoint được xác minh và có replay protection;
- update version mới được review lại khi permission hoặc behavior thay đổi;
- trust decision có scope, approver, policy version và thời hạn;
- registry hỗ trợ immutable release, quarantine và revoke;
- consumer inventory lưu component version/digest/provenance;
- incident process bao gồm publisher/key compromise, consumer discovery và remediation;
- dashboard theo dõi evidence coverage, vulnerability, exception và revocation time.

Thiết lập nguồn tin cậy cho template, plugin và thành phần tích hợp giúp IDP kiểm soát được chuỗi từ publisher tới runtime. Khi danh tính nguồn, digest, chữ ký, provenance, dependency và quyền thực thi được xác minh theo policy có phạm vi, developer có thể sử dụng thành phần đã được phê duyệt với thông tin rõ ràng, còn platform team có thể truy vết consumer, đánh giá lại trust và thu hồi nhanh khi evidence thay đổi.
