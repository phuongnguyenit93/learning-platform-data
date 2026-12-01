# Thiết lập nguồn tin cậy cho template, plugin và thành phần tích hợp

## 1. Tại sao Internal Developer Platform cần một ranh giới tin cậy rõ ràng?

Trong một **Internal Developer Platform (IDP)**, developer có thể chọn template để tạo service, bật plugin để bổ sung năng lực cho portal hoặc kết nối với hệ thống CI/CD, Git, observability, secret management và cloud. Những thao tác này thường diễn ra rất nhanh: chọn một mục trong catalog, điền vài trường và bấm **Create** hoặc **Install**.

Tốc độ ấy cũng làm tăng rủi ro. Một template bị thay đổi có thể sinh ra workflow chạy lệnh ngoài ý muốn. Plugin có thể đọc token hoặc thay đổi quyền của các service khác. Một thành phần tích hợp có thể đăng ký webhook vào endpoint giả, yêu cầu scope quá rộng hoặc đưa một bản cập nhật độc hại vào chuỗi triển khai.

Giả sử đội platform quản lý template `service-node-standard`. Developer chọn template này để tạo `orders-api`. Nếu template chứa một `post-create hook` tải script từ URL chưa được kiểm soát, **quyền tạo service** của developer có thể trở thành **quyền thực thi mã từ nguồn ngoài** trên runner có quyền tạo repository, sửa CI hoặc cấp secret. Một logo "Approved" trong catalog không bảo đảm nội dung template hiện đang dùng vẫn là phiên bản đã được đánh giá.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như **một sản phẩm nội bộ**: developer tự tạo service, cấp tài nguyên và triển khai qua các *golden paths*, sử dụng service catalog, template, self-service API, chính sách bảo vệ, vận hành nền tảng và chỉ số trải nghiệm phát triển. **An toàn chuỗi cung ứng** vì vậy không phải chỉ là quét lỗ hổng container image. Nó bắt đầu từ việc xác định **nguồn nào được tin, tin điều gì, trong phạm vi nào và phải kiểm chứng bằng bằng chứng nào** trước khi platform cho một thành phần tham gia hành trình tự phục vụ.

**Thông điệp cốt lõi:** không tin một template, plugin hay integration chỉ vì nó hiển thị trong portal, mang tên quen thuộc hoặc có chữ ký bất kỳ. Cần xác minh **danh tính nhà phát hành, tính toàn vẹn nội dung, nguồn gốc tạo ra, phạm vi quyền và trạng thái chính sách hiện hành**. Một thành phần có thể hợp lệ về chữ ký nhưng vẫn chứa lỗi hoặc có hành vi quá quyền.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Xác định **trust boundary**, đối tượng cần bảo vệ và các đường mã/dữ liệu đi qua template, plugin, integration.
2. Thiết kế **trusted source catalog**, publisher identity, owner, quy trình review và mức tin cậy phù hợp.
3. Hiểu cách dùng **digest, signature, provenance/attestation, SBOM và dependency policy** mà không nhầm chúng với bảo đảm an toàn tuyệt đối.
4. Kiểm soát template hooks, plugin sandbox/permissions và quyền của integration bên thứ ba.
5. Định nghĩa luồng **intake → verify → approve → publish → consume → monitor → revoke** cho IDP.
6. Thiết kế UX và API có thể giải thích vì sao một thành phần được phép, bị chặn hoặc cần phê duyệt.
7. Kiểm thử và đo rủi ro chuỗi cung ứng mà vẫn giữ trải nghiệm self-service hữu ích.

## 2. Định nghĩa "nguồn tin cậy" trước khi xây danh sách cho phép

**Trusted source** không chỉ là một hostname, một repository hoặc một email người phát hành. Nó là **một tập hợp điều kiện tin cậy có phạm vi**:

- **Ai** có quyền xuất bản? Danh tính tổ chức, team, workload phát hành và chủ sở hữu.
- **Cái gì** được xuất bản? Loại artifact, tên package, capability, release channel, phiên bản.
- **Từ đâu** được tạo? Source repository, commit, build workflow và môi trường build.
- **Nội dung nào** được tiêu thụ? Digest của artifact cụ thể, file manifest, dependency graph.
- **Được phép làm gì** sau khi cài? Quyền đọc/ghi, network egress, secret access, API scopes.
- **Được áp dụng ở đâu**? Dev/staging/production, team, tenant, khu vực dữ liệu.
- **Được tin đến khi nào**? Chứng chỉ/khóa, trạng thái publisher, phiên bản và thời hạn phê duyệt.
- **Bằng chứng kiểm tra** là gì? Signature, provenance, policy checks, review và audit.

Một nguồn có thể được phép phát hành **template dùng cho dev**, nhưng chưa được phép cung cấp **plugin chạy trên control plane production**. Một vendor có thể đủ tin cậy để gửi dữ liệu telemetry nhưng không được quyền cấp phát resource.

### Bốn khái niệm dễ nhầm

| Khái niệm | Câu hỏi giải quyết | Không tự chứng minh |
| --- | --- | --- |
| **Nguồn (source)** | Tải artifact từ registry/repo/endpoint nào? | Nguồn không thể bị thay đổi |
| **Danh tính publisher (identity)** | Ai đã ký/phát hành và danh tính có nằm trong allow policy không? | Nội dung đã được review và an toàn |
| **Tính toàn vẹn (integrity)** | Byte hiện tại có khớp nội dung đã được định danh/ký? | Nội dung phù hợp policy hoặc không độc hại |
| **Bằng chứng nguồn gốc (provenance)** | Artifact được tạo từ source/build process nào theo bản khai được xác minh? | Build và source không có lỗi hoặc hành vi xấu |

**Một chữ ký kiểm tra thành công chỉ xác nhận điều cụ thể mà cơ chế ký và chính sách xác minh cam kết.** Nếu khóa ký bị lộ, người phát hành hợp lệ bị chiếm quyền hoặc pipeline phát hành thực thi mã chưa review, chữ ký vẫn có thể hợp lệ.

## 3. Nhận diện ba nhóm thành phần và các quyền mà chúng có thể mang theo

| Thành phần | Được tiêu thụ thế nào? | Vị trí có thể gây rủi ro | Điều cần tin |
| --- | --- | --- | --- |
| **Template / golden path** | Sinh repo, file cấu hình, CI, IaC, tài nguyên ban đầu | Scaffolder runner, repo mới, pipeline và cloud provisioning | Nguồn, version, hooks, outputs, dependency |
| **Plugin / extension** | Mở rộng portal, backend, workflow hoặc catalog | Process IDP, browser, backend worker, database, permission model | Package integrity, publisher, runtime permissions và cô lập |
| **Integration / connector** | Kết nối Git, CI, cloud, metrics, secrets, ticketing | Token, webhook, API scopes, dữ liệu trao đổi hai chiều | Endpoint, tenant, scopes, callback, data handling và rotation |

Không phải plugin nào cũng chạy trong cùng môi trường. Một frontend plugin đọc dữ liệu trình duyệt khác với backend plugin có access token và quyền gọi control plane. Một template tạo README gần như chỉ thao tác file tĩnh khác với template có hook chạy shell command và gọi cloud API.

### Phân nhóm theo quyền, không chỉ theo tên

| Mức tác động ví dụ | Thành phần | Kiểm soát gợi ý |
| --- | --- | --- |
| **Thấp** | Template tài liệu tĩnh, không hook | Xác minh nguồn/digest, review cơ bản |
| **Trung bình** | Template tạo repo/CI theo chuẩn hoặc plugin chỉ đọc metadata | Chữ ký, provenance, dependency scan, scopes |
| **Cao** | Plugin backend gọi provisioning API, template chạy code, integration có quyền sửa repo | Review độc lập, sandbox, least privilege, test thực thi |
| **Rất cao** | Extension quản lý secret, IAM hoặc deploy production nhiều team | Chỉ nguồn đặc biệt, tách runner, approval, audit, emergency disable |

Bảng này là **khung đánh giá tham khảo**. Rủi ro thực phụ thuộc quyền, dữ liệu, môi trường và đường thực thi; không nên gắn một mức cố định cho cả loại thành phần.

## 4. Vẽ trust boundary trước khi viết policy

Một yêu cầu tạo service đi qua nhiều ranh giới: người dùng, portal, API, catalog, artifact store, build runner, Git provider, CI và infrastructure.

~~~mermaid
flowchart LR
    Dev["Developer / CI"] --> Portal["Portal / API"]
    Portal --> Catalog["Catalog metadata"]
    Catalog --> Resolver["Source & version resolver"]
    Resolver --> Verify["Signature + provenance + policy verification"]
    Registry["OCI registry / source repository"] --> Verify
    Verify --> Gate{"Trusted for this scope?"}
    Gate -- "No" --> Block["BLOCK + explanation"]
    Gate -- "Review" --> Approval["Approval / exception"]
    Gate -- "Yes" --> Runner["Isolated scaffolder / plugin runtime"]
    Approval --> Runner
    Runner --> Outputs["Generated repo / deployment / integration"]
    Outputs --> Runtime["Runtime and downstream dependencies"]
    Runner --> Audit["Audit + evidence"]
~~~

**Ranh giới quan trọng:** metadata catalog là **thông tin khám phá**, không phải bằng chứng cho phép chạy mã. Artifact vẫn cần được xác minh tại điểm tải/tiêu thụ. Frontend "Approved" là biểu diễn của quyết định backend, không thay thế bộ kiểm tra.

### Các tài sản cần bảo vệ

- Quyền phát hành template và plugin vào catalog chính thức.
- Token CI, workload identity, khóa ký, secret manager và OIDC trust configuration.
- Source code và repository mới được scaffolder sinh ra.
- Quyền trên Git provider, registry, cloud subscription, Kubernetes và IDP API.
- Metadata nhạy cảm: tên service, dependency, environment, dữ liệu tenant/team.
- Audit trail, policy bundle, attestation và kết quả kiểm định.
- Kết quả provisioning/deployment production cùng data plane mà chúng ảnh hưởng.

### Các bên hoặc điểm có thể bị khai thác

Một adversary có thể chiếm repo, xuất bản package giả tên gần giống, cài mã vào dependency bắc cầu, chiếm build worker, đổi tag trỏ về digest khác, đánh cắp token connector hoặc lợi dụng quyền plugin quá rộng. Mục tiêu là **chặn đường leo thang quyền và phát tán qua golden paths**.

## 5. Threat model cụ thể cho IDP supply chain

| Đường tấn công | Ví dụ | Ranh giới bị vượt | Kiểm soát phòng ngừa/giảm thiểu |
| --- | --- | --- | --- |
| **Typosquatting** | `service-n0de-standard` giống tên chuẩn | Chọn nhầm nguồn | Canonical ID, publisher identity, allowlist |
| **Tag mutation** | Tag `stable` bị trỏ sang gói mới | Nội dung thay sau review | Digest pinning + release verification |
| **Repo compromise** | Tài khoản maintainer bị chiếm và sửa hook | Source review → artifact | Branch protection, review, build provenance |
| **Build compromise** | CI runner bị xâm nhập | Source → binary/package | Isolated build, ephemeral credentials, attestation |
| **Dependency confusion** | Package public cùng tên dependency internal | Package resolution | Private namespace/registry policy, lockfile |
| **Malicious template hooks** | `postCreate` lấy script từ URL chưa kiểm soát | Catalog → runner shell | Hook allow policy, sandbox, egress restriction |
| **Plugin privilege escalation** | Plugin đọc secret khác team | Extension → control plane | Capability-scoped permissions, isolation, runtime authorization |
| **Webhook spoof/replay** | Callback giả mạo báo approval | External → workflow | Verify signatures, replay protection, idempotency |
| **OAuth over-scoping** | Connector xin quyền ghi mọi repository | IDP → third party | Least privilege, consent review, tenant binding |
| **Stale vulnerable release** | Plugin cũ có lỗ hổng chưa được xử lý | Installed package → runtime | Inventory, advisories, update/disable |
| **Provenance substitution** | Attestation hợp lệ nhưng cho artifact khác | Evidence → artifact | Bind predicate/subject to exact digest |
| **Policy bypass** | CLI trực tiếp cài plugin bị portal chặn | UX → backend | Enforce policy at API and executor |

Threat model giúp quyết định **kiểm soát nào là bắt buộc** đối với từng capability. Không phải trường hợp nào cũng cần cùng mức review; nhưng bất kỳ đường nào chạy mã có đặc quyền đều cần kiểm tra vượt ngoài nhãn nguồn.

## 6. Xác định vai trò và quyền trong vòng đời tin cậy

Không nên để một người vừa tự xuất bản, tự cấp nhãn trusted, tự phê duyệt và tự cài plugin production quyền cao.

| Vai trò | Trách nhiệm | Điều không nên mặc định có |
| --- | --- | --- |
| **Author** | Viết template/plugin/integration config | Quyền công bố vào trusted catalog production |
| **Maintainer** | Bảo trì source, release, xử lý issue và lỗ hổng | Quyền duyệt mọi ngoại lệ policy |
| **Publisher** | Thực hiện release từ pipeline có danh tính | Quyền sửa chính sách xác minh |
| **Security reviewer** | Đánh giá risk, policy, permission delta | Quyền chạy thay toàn bộ workflow nếu không cần |
| **Platform owner** | Quản lý catalog, runtime, admission, rollback | Tự miễn mọi guardrail |
| **Capability owner** | Định nghĩa input/output, tiêu chí READY, support | Quyền ký bằng khóa của publisher khác |
| **Consumer** | Chọn phiên bản đã được cho phép, thực hiện yêu cầu | Quyền thay đổi trust roots/catalog policy |
| **Auditor/operator** | Điều tra, xem bằng chứng theo quyền | Quyền sửa lịch sử đã lưu |

Ở nhóm nhỏ, có thể một người mang nhiều vai trò nhưng cần **segregation of duties** hợp lý cho thay đổi rủi ro cao: branch protection, reviewer độc lập, CI enforcement và audit.

## 7. Xây Trusted Source Registry: catalog không phải nơi tùy tiện dán URL

Một trusted source registry nên là nguồn sự thật về **publisher, namespace, release source, policy scope và owner**.

### Metadata tối thiểu

| Nhóm metadata | Ví dụ và mục đích |
| --- | --- |
| **Stable source ID** | `corp-platform-templates`, không thay theo display name |
| **Type** | Source repository, OCI registry, package registry, vendor API |
| **Canonical location** | Host, repository/package namespace được cho phép |
| **Owner** | Team chịu trách nhiệm nhận vulnerability/incident |
| **Publisher identity** | OIDC identity, ký bằng key/certificate có quy tắc |
| **Build provenance policy** | Source repository, workflow, builder identity được chấp nhận |
| **Allowed artifact types** | Template/plugin/integration manifest hoặc image |
| **Scope** | Dev/staging/production, team, capability |
| **Trust tier** | Proposed, approved, restricted, suspended |
| **Review metadata** | Người duyệt, điều kiện, ngày xem xét lại, lý do |
| **Revocation metadata** | Blocked digests, publisher revoked, sự cố liên quan |

### Ví dụ entry minh họa

~~~yaml
apiVersion: idp.example.internal/v1
kind: TrustedSource
metadata:
  id: corp-platform-templates
spec:
  kind: ociRegistryNamespace
  location: registry.example.internal/platform/templates
  owner: team-platform
  publisher:
    type: oidc-workload
    issuer: https://issuer.example.internal
    subject: repo:platform/templates:workflow:release
  allowedKinds: [service-template]
  allowedEnvironments: [dev, staging, production]
  build:
    sourceRepository: https://git.example.internal/platform/templates
    workflowRef: .ci/release-template
  policy:
    requireDigest: true
    requireSignature: true
    requireProvenance: true
  review:
    state: approved
    ticketRef: REVIEW-1234
~~~

Tất cả host, schema và trường trong ví dụ là **giả định**, không phải policy engine có thể áp dụng nguyên xi. Quy tắc so khớp OIDC subject phải **chính xác theo identity provider thực tế**, không cắt chuỗi hoặc chỉ so hậu tố tên repo.

### Không nhầm trusted source với allow mọi artifact

Nếu `registry.example.internal/platform/templates` được cho phép, không có nghĩa **mọi tag, mọi digest và mọi publisher trong namespace** đều hợp lệ. Registry và artifact cần được xác minh theo **cùng chính sách danh tính–nội dung–phiên bản**.

## 8. Danh tính publisher: tên hiển thị không phải bằng chứng

Một package có thể tự khai tên tác giả hoặc tổ chức. Trường `publisher: "TrustedPlatform"` trong manifest là **dữ liệu do package cung cấp**, có thể bị giả mạo.

Danh tính đáng tin cần dựa vào **hệ thống xác thực và quản trị bên ngoài nội dung package**:

- Danh tính workload của pipeline phát hành qua OIDC hoặc cơ chế tương đương.
- Khóa ký được quản lý và phân quyền theo publisher, với quy trình rotate/revoke.
- Chứng chỉ ký gắn với danh tính được xác minh theo trust policy.
- Repository/build workflow đã được phê duyệt và bị giới hạn thay đổi.
- Quyền publish vào registry namespace được thực thi ở registry.
- Audit cho việc tạo release, đổi policy và cấp quyền publisher.

### Kiểm tra issuer, subject và audience

Khi dùng chữ ký dựa trên chứng chỉ ngắn hạn/workload identity, verifier cần kiểm tra **chuỗi tin cậy, issuer và identity claims** theo chính sách, không chỉ "chữ ký hợp lệ về toán học". Khi dùng key-pair dài hạn, verifier phải có **trust store** và cơ chế revoke/rotation đáng tin.

**Đừng tự lưu khóa riêng signing trong repository hoặc biến môi trường CI dài hạn.** Nếu có điều kiện, ưu tiên ephemeral workload identity, KMS/HSM hoặc hệ thống ký được quản lý phù hợp. Không có một lựa chọn tốt cho mọi tổ chức; threat model quyết định.

## 9. Tin cậy vào artifact cụ thể: digest và immutable reference

Tên package và tag dễ dùng cho con người, nhưng chưa chắc chỉ định **cùng một tập byte** theo thời gian.

### Phân biệt reference

| Tham chiếu | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| `latest` | Tag thuận tiện, có thể đổi | Không tái lập, khó audit |
| `v2.4.1` | Version có ý nghĩa cho compatibility | Có thể bị retag nếu registry cho phép |
| Git branch | Nhánh thay đổi theo commit | Nội dung có thể khác khi job chạy |
| Git commit ID | Định danh snapshot source | Không tự xác nhận nguồn/kho lưu trữ có đáng tin |
| OCI digest `sha256:...` | Định danh nội dung artifact theo digest | Không tự xác nhận publisher hoặc mức an toàn |
| Signed release manifest | Bằng chứng ký cho tập nội dung/metadata | Cần verify signer, subject và scope |

**Best practice:** pin artifact theo **digest thực** và kiểm tra signature/provenance gắn với chính digest đó. Với Git, pin commit và xác minh nguồn/policy phù hợp; không chỉ lấy tên nhánh `main` ở thời điểm thực thi.

### Chống tình huống kiểm tra một thứ, chạy một thứ khác

Quy trình dễ lỗi:

1. Kiểm tra `template:stable`.
2. Review báo PASS.
3. Tag `stable` đổi giữa check và download.
4. Runner tải artifact mới và chạy.

Thay bằng:

1. Resolve tag thành **immutable digest**.
2. Verify digest + identity/provenance và quyết định policy.
3. Lưu digest trong plan/approval.
4. Runner tải theo digest và **kiểm tra lại byte thực** trước khi sử dụng.
5. Nếu digest thay đổi, tạo lại plan và review cần thiết.

Đây là nguyên tắc **check what you execute**. Cache cũng phải có quy tắc chống nhầm artifact và dùng lại bằng chứng đã hết hạn.

## 10. Chữ ký số: chứng minh gì và không chứng minh gì?

**Cryptographic signature** xác nhận rằng một identity/key đã ký dữ liệu hoặc chứng từ về một nội dung nhất định và nội dung chưa đổi theo cách verifier kiểm tra. Điều này hữu ích để chống thay thế artifact, nhưng có giới hạn.

Một policy xác minh tốt nên trả lời:

- Chữ ký bao phủ **artifact digest** hay chỉ một file/manifest riêng?
- Danh tính ký có nằm trong **allow policy** cho loại artifact/scope này không?
- Khóa/chứng chỉ/trust root có còn hợp lệ, bị thu hồi hoặc được cấp sai không?
- Signature có gắn **đúng release, source, workflow và builder** nếu policy yêu cầu?
- Có chống downgrade/replay/rollback về phiên bản bị chặn không?
- Bằng chứng xác thực có được lưu cùng quyết định để audit không?

### Sai lầm thường gặp

- "Có chữ ký" được hiểu là "an toàn".
- Chấp nhận **bất kỳ certificate** có chữ ký đúng mà không ràng buộc publisher.
- Tin vào `publisherName` tự khai trong artifact.
- Chỉ verify khi publish, không verify ở điểm dùng.
- Không khóa digest hoặc không ràng buộc attestation subject tới digest.
- Cho phép tùy ý bỏ bước xác minh khi registry/network không truy cập được.
- Giữ trust root cũ mãi dù publisher đã bị revoke.

Nếu dùng hệ sinh thái ký/attestation như Sigstore hoặc những cơ chế tương đương, cần cấu hình verifier theo **identity/issuer, bằng chứng thời điểm, trust root và chính sách nội bộ**. Các chi tiết giao thức, lưu trữ transparency log và kiểm tra offline phải được chọn theo triển khai cụ thể; không nên suy từ "sử dụng Sigstore" rằng mọi yêu cầu nguồn tin cậy tự động đạt.

## 11. Provenance: artifact được sinh ra từ đâu và bằng cách nào?

**Build provenance** là bằng chứng về quá trình tạo artifact, ví dụ source commit, builder/workflow, input dependencies và output digest. Các khái niệm từ SLSA và in-toto giúp suy nghĩ về chuỗi bằng chứng, nhưng **chỉ có attestation là chưa đủ** nếu người tạo attestation không đáng tin hoặc không ràng buộc đúng artifact.

### Những trường cần kiểm chứng

| Thuộc tính | Lý do |
| --- | --- |
| **Artifact subject digest** | Bằng chứng thuộc về đúng gói đang cài |
| **Source repo + immutable revision** | Có thể truy vết code đã xây |
| **Build workflow identity** | Chỉ chấp nhận pipeline phát hành được phê duyệt |
| **Builder identity** | Biết môi trường nào tuyên bố tạo artifact |
| **Build parameters/materials** | Phát hiện input ngoài phạm vi, build không tái lập |
| **Signing/attesting identity** | Xác minh nguồn tạo chứng từ |
| **Time/evidence metadata** | Phục vụ replay/expiry/policy theo thiết kế |
| **Policy evaluation result** | Tại thời điểm dùng đã cho phép hay chưa, theo rule nào |

### Ví dụ attestation rút gọn (không phải format chuẩn đầy đủ)

~~~json
{
  "subject": {
    "name": "registry.example.internal/platform/templates/service-node",
    "digest": {"sha256": "illustrative-digest"}
  },
  "predicateType": "https://example.internal/attestations/build/v1",
  "predicate": {
    "sourceRepository": "https://git.example.internal/platform/templates",
    "sourceRevision": "commit-abc123",
    "buildWorkflow": ".ci/release-template",
    "builderIdentity": "platform-template-builder"
  }
}
~~~

Ví dụ chỉ minh họa trường dữ liệu và **không phải một in-toto Statement hay SLSA provenance hoàn chỉnh**. Việc ký, xác minh schema, identity và ràng buộc digest phải do thư viện/công cụ đã được kiểm thử thực hiện.

### Chuỗi bằng chứng không kết thúc ở CI

Pipeline có thể tạo artifact từ source hợp lệ nhưng dùng dependency độc hại hoặc runner bị chiếm. Vì vậy provenance nên được kết hợp với review, dependency governance, build isolation, vulnerability scanning, test và runtime restrictions. **Provenance trả lời nguồn gốc; policy quyết định có nên chấp nhận nguồn gốc ấy trong context này không.**

## 12. SBOM và quản lý dependency: biết mình đang mang gì theo

Template và plugin thường chứa dependency trực tiếp lẫn bắc cầu. Một template tạo repo có thể pin version ban đầu; một plugin backend có package libraries, runtime và image riêng; integration adapter phụ thuộc SDK của vendor.

**Software Bill of Materials (SBOM)** giúp mô tả thành phần trong artifact. Những định dạng phổ biến gồm SPDX và CycloneDX, nhưng việc có file SBOM không tự động bảo đảm nó **đầy đủ, chính xác hoặc không có lỗ hổng**.

### Cần phân biệt hai tập dependency

1. **Dependency của chính template/plugin lúc chạy:** package dùng để render, validate, build, run hooks hoặc backend plugin.
2. **Dependency được template sinh vào service mới:** package, base image, workflow action, IaC module, plugin runtime được đưa vào repository đầu ra.

Nếu chỉ quét template package mà không kiểm tra **repository/CI/image được sinh**, IDP có thể vô tình phát tán dependency lỗi thời đến hàng trăm service.

### Các kiểm soát hữu ích

- Lockfile và dependency resolution từ registry/namespace được kiểm soát.
- Version pinning và chiến lược cập nhật định kỳ, không pin mãi lỗ hổng.
- License/compliance policy theo phạm vi tổ chức.
- Vulnerability scanning cùng mức độ ảnh hưởng tới môi trường thực; không coi mọi CVE đều như nhau.
- SBOM gắn với **artifact digest và phiên bản**, được kiểm tra tính nhất quán.
- Dependency update review, CI regression tests và provenance của artifact sau build.
- Chặn dependency confusion/typosquatting qua registry configuration và namespace ownership.
- Inventory để xác định service nào được tạo từ phiên bản template/plugin nào.

**Không nên biến "không có CVE được công bố" thành "an toàn".** Mã độc, hành vi logic và lỗ hổng chưa được biết vẫn có thể tồn tại.

## 13. Catalog metadata và chứng từ phải có nguồn sở hữu khác nhau

Một catalog entry có thể cho biết template thuộc nhóm Platform, version 2.1, trạng thái Approved. Nhưng metadata có thể bị sửa bởi một tài khoản biên tập catalog; nó không đủ để chứng minh **artifact package đang tải** đúng là bản đã review.

### Tách các loại bằng chứng

| Loại thông tin | Nguồn gốc nên có | Mục đích |
| --- | --- | --- |
| Catalog display name, mô tả | Catalog owner | Khám phá và UX |
| Source/publisher policy | Trusted Source Registry | Quyết định identity được phép |
| Artifact digest | Registry/build output | Định danh byte cụ thể |
| Signature/attestation | Publisher/build/signing system | Chứng minh integrity/provenance theo contract |
| Review/approval | Quy trình kiểm soát thay đổi | Kiểm soát người và rủi ro |
| Vulnerability/SBOM findings | Scan/analysis pipeline | Đánh giá dependency và known issues |
| Runtime permissions | Plugin/integration manifest + policy | Giới hạn capability khi chạy |
| Effective trust decision | Backend verifier/policy engine | Có được tiêu thụ vào context này không? |

Không nên để một trường `approved: true` trong manifest do package tự khai trở thành quyền chạy mã. **Quyết định trust phải được sinh từ bằng chứng được xác thực và policy tin cậy do bên quản trị IDP kiểm soát.**

## 14. Template: kiểm tra cả file sinh ra lẫn hành động lúc scaffolding

Template thường có hai bề mặt:

- **Content:** source code, cấu hình, README, Dockerfile, CI workflow, IaC, deployment manifest.
- **Actions/hooks:** tạo repo, gọi REST API, chạy lệnh shell, cài dependency, thay chính sách, cấp secret hoặc provisioning.

Một template có thể trông như file skeleton vô hại nhưng hook thực hiện hành động có đặc quyền.

### Các đường rủi ro của template

| Thành phần | Rủi ro | Cách kiểm soát |
| --- | --- | --- |
| Static files | Sinh ra policy không an toàn, dependency lỗi thời | Review output, test sinh repo, scan |
| Shell/script hook | Thực thi mã tùy ý trong runner | Allowlist hook, sandbox, egress/credential restrictions |
| Remote download | Tải script hoặc package thay đổi sau review | Pin digest, approved registries, verify |
| Variable interpolation | User input bị chèn vào lệnh/file mà không escape | Schema validation, safe templating, không ghép shell |
| Git workflow templates | Thêm CI action/phụ thuộc thiếu kiểm soát | Pin/review actions và permissions |
| IaC templates | Cấp network/IAM/storage ngoài golden path | Plan + policy-as-code + approval |
| Generated secrets | In credential ra repo/log | Secret reference, workload identity, redaction |
| Post-create tasks | Tạo resource ngoài dự kiến | Preview side effects, audit, rollback/cleanup |

### Đừng chạy shell command từ input biểu mẫu

Một anti-pattern:

~~~text
# Pseudocode nguy hiểm — chỉ minh họa điều phải tránh
run("create-repo --name " + userProvidedServiceName)
~~~

Nếu input được ghép trực tiếp vào shell, ký tự đặc biệt có thể làm lệnh thực thi khác dự kiến. Thiết kế tốt hơn là **validate theo schema**, dùng API/SDK với đối số có cấu trúc, hoặc gọi process với argument array nếu thật sự cần, không qua shell interpolation.

### Kiểm tra kết quả tạo repo

Với mỗi template phát hành, CI có thể sinh một repo mẫu trong môi trường sandbox và xác minh:

- Code compile/test với phiên bản hỗ trợ.
- CI workflow có permissions tối thiểu.
- Image/base dependencies và action references được kiểm soát.
- Secret không nằm trong file sinh ra.
- Policy tests cho Kubernetes/IaC không phát hiện cấu hình bị cấm.
- Service catalog entry và owner được điền hợp lệ.
- Output có operation ID, repo link và đường sửa khi thất bại.

## 15. Template versioning: golden path có thể bị "đầu độc" theo thời gian

Một template từng được phê duyệt có thể lỗi thời, bị thay đổi hoặc nhận dependency mới. Người dùng cần phân biệt:

- **Template family:** `service-node-standard`.
- **Capability/version:** các tham số và kết quả được hỗ trợ.
- **Artifact digest:** nội dung cụ thể đã được xác minh.
- **Review trạng thái:** approved, restricted, deprecated, suspended.
- **Output lineage:** service nào được tạo từ version/digest nào.
- **Upgrade path:** cách đưa service cũ sang golden path mới.

### Ví dụ record lineage

~~~yaml
generatedService:
  serviceId: team-commerce/orders-api
  createdByOperation: op-5012
  template:
    id: service-node-standard
    version: "2.1.3"
    artifactDigest: "sha256:<illustrative>"
    sourceId: corp-platform-templates
    verificationDecisionId: trust-eval-5012
  sourceRevision: commit-abc123
~~~

**Lưu ý:** digest trong ví dụ là placeholder không hợp lệ để triển khai thật. Khi ghi một bản ghi sản xuất, phải lưu giá trị digest được tính/xác minh thực tế, không phải nhãn minh họa.

Lineage giúp trả lời: "Một template bị revoke đã tạo những service nào?", "Dịch vụ nào dùng phiên bản chứa workflow action bị ảnh hưởng?" và "Ai cần migration?". Không tự suy luận rằng thu hồi template sẽ xóa service đã tạo; cần một **kế hoạch đánh giá downstream impact** riêng.

## 16. Plugin: coi phần mở rộng là mã có quyền và vòng đời

Plugin thường trông như tính năng UI, nhưng có thể:

- Chạy JavaScript trong browser với quyền truy cập session/context.
- Chạy backend code chung process với IDP.
- Đăng ký route, task executor, processor hoặc event handler.
- Đọc catalog, sửa metadata, gọi cloud API, tạo repo, truy cập secret broker.
- Chạy job nền ngay cả khi người dùng không mở trang plugin.

Do đó, plugin phải được quản lý như **mã không hoàn toàn tin cậy chạy trong ranh giới quyền của nền tảng**, không chỉ như package giao diện.

### Các mô hình cô lập

| Mô hình | Lợi ích | Giới hạn |
| --- | --- | --- |
| **Plugin cùng process** | Tích hợp sâu, ít overhead | Một plugin lỗi có thể ảnh hưởng process và quyền chung |
| **Plugin chạy process/container riêng** | Có thể giới hạn identity, CPU/memory, filesystem và network | Tăng độ phức tạp vận hành, cần API boundary rõ |
| **Browser sandbox/iframe** | Cách ly một số tài nguyên DOM/JS theo cấu hình | Cần kiểm soát origin, message protocol, CSP và token |
| **Worker/job sandbox** | Phù hợp tác vụ ngắn, có thể cấp quyền theo job | Phải kiểm soát runner escape, side effects và cleanup |
| **Remote plugin service** | Không nạp code bên thứ ba vào core IDP | Cần auth, API versioning, network/data trust |

**Isolation không tuyệt đối.** Container không thay chính sách quyền, iframe không tự chứng minh an toàn dữ liệu và plugin cùng process có thể thừa hưởng quyền của host. Chọn mô hình dựa trên risk và khả năng kỹ thuật, rồi kiểm tra runtime controls.

## 17. Permission manifest cho plugin: yêu cầu quyền phải rõ và kiểm chứng được

Một plugin nên công bố **quyền cần dùng**, còn nền tảng áp dụng least privilege theo capability và scope.

Ví dụ **manifest minh họa**, không phải chuẩn có sẵn:

~~~yaml
apiVersion: idp.example.internal/v1
kind: PluginPackage
metadata:
  id: observability-linker
  version: "1.4.0"
spec:
  sourceRef: plugins/observability-linker@sha256:illustrative
  publisherId: corp-observability-team
  runtime: isolated-backend
  permissions:
    - action: catalog.services.read
      scope: owned-services
    - action: operations.read
      scope: owned-services
    - action: observability.links.create
      scope: approved-data-sources
  network:
    egress:
      - observability-api.example.internal
  secrets:
    directRead: false
  data:
    classifications: [internal]
  execution:
    maxRuntimeSeconds: 30
~~~

Các tên permission/network field đều giả định; hệ thống thật phải định nghĩa **permission taxonomy, scope enforcement và hành vi từ chối**. Một plugin yêu cầu scope `catalog:*` hoặc `secrets.read-all` cần review đặc biệt hoặc bị chặn nếu không có nhu cầu chính đáng.

### Phân biệt khai báo và quyền hiệu lực

Permission manifest là **yêu cầu**, không phải quyền tự động được cấp. Effective permissions phải là **giao** giữa:

1. Quyền plugin xin.
2. Quyền platform policy cho phép.
3. Quyền của môi trường/team cài.
4. Quyền user/workload khi gọi plugin, nếu phù hợp.
5. Các ràng buộc thời gian, mục đích và tài nguyên.

Với backend plugin, không nên đưa một super-admin token dùng chung rồi tin plugin chỉ làm đúng như khai báo. Nền tảng cần enforced capability API, token scoped hoặc cơ chế cô lập thực.

## 18. Plugin dependency và nguồn tải phải được kiểm soát độc lập với quyền

Một plugin có permission scope rất hẹp nhưng vẫn có thể mang mã độc, dependency lỗi hoặc beacon network. Ngược lại, một gói đã ký hợp lệ vẫn có thể xin quyền quá rộng. Do đó cần **hai lớp kiểm soát độc lập**:

- **Supply chain controls:** nguồn, digest, signature, provenance, SBOM, dependency scanning và release policy.
- **Runtime controls:** identity, permissions, egress, filesystem, resource quota, admission, monitoring và revocation.

### Ví dụ thay đổi plugin

Phiên bản `1.3.0` chỉ đọc service metadata. Phiên bản `1.4.0` thêm quyền `operations.write` và egress tới host ngoài tổ chức. Ngay cả khi hai phiên bản được cùng publisher hợp lệ ký, việc nâng cấp **không nên tự động cấp quyền mới**.

Hệ thống có thể yêu cầu:

1. Xác minh artifact mới.
2. So sánh **permission diff**.
3. Đánh giá ảnh hưởng và dữ liệu có thể rời hệ thống.
4. Review/phê duyệt khi mở rộng quyền.
5. Rollout giới hạn, theo dõi và có rollback.
6. Lưu lịch sử ai chấp nhận thay đổi scope.

## 19. Integration: đừng coi endpoint vendor là "đã tin" chỉ vì có token

Thành phần tích hợp có thể gửi và nhận dữ liệu, tạo webhook, đồng bộ metadata hoặc kích hoạt workflow. Một integration đúng nguồn nhưng có **OAuth scopes quá rộng** vẫn có thể làm tổn hại hệ thống.

### Các chiều cần xác minh

| Chiều | Câu hỏi cụ thể |
| --- | --- |
| **Provider identity** | Đang kết nối tới tenant/host và ứng dụng nào? |
| **Authentication** | OAuth, mTLS, workload identity hay API key? Rotation/revoke ra sao? |
| **Authorization scope** | Quyền đọc/ghi với repository, service, secret, project nào? |
| **Data flow** | Dữ liệu nào rời IDP; có PII/metadata nhạy cảm không? |
| **Webhook inbound** | Chữ ký, timestamp/nonce, replay và sender authorization? |
| **Callback/outbound** | Có thể bị SSRF hoặc exfiltration qua URL do user nhập không? |
| **Tenant isolation** | Lọc đúng tổ chức/team/environment, tránh trộn dữ liệu |
| **Failure behavior** | Provider outage ảnh hưởng workflow tới đâu; retry/idempotency thế nào? |
| **Lifecycle** | Token expiry, revocation, vendor offboarding, ownership |
| **Audit** | Ai kết nối, đổi scope, đồng ý consent hoặc ngắt kết nối? |

**Không nên để người dùng nhập một URL bất kỳ rồi IDP backend có quyền cao gửi request tới đó.** Có thể phải chặn private/internal IP targets theo threat model, sử dụng allowlist, kiểm soát redirect/DNS rebinding và egress policy. Chỉ validate cú pháp URL là chưa đủ để giảm SSRF.

### Scope ví dụ

Một integration chỉ cần đăng comment trạng thái preview lên PR không nhất thiết phải có quyền **admin mọi repository**. Có thể dùng Git App hoặc workload identity với quyền giới hạn đúng repository và hành động cần thiết. Quyền thao tác production cần ranh giới riêng.

## 20. Bảo mật webhook và callback của integration

Webhook tạo đường tin cậy từ hệ thống ngoài vào IDP hoặc ngược lại. Nếu backend nhận event "approved" chỉ vì payload có `status: approved`, adversary có thể kích hoạt workflow production không được duyệt.

### Kiểm soát nên có

1. **Xác thực nguồn:** chữ ký/HMAC hoặc mTLS theo hợp đồng với provider.
2. **Đúng phạm vi:** event thuộc tenant/repo/service được liên kết với integration.
3. **Chống replay:** timestamp/nonce/event ID, cửa sổ thời gian phù hợp.
4. **Idempotency:** event giao nhiều lần không chạy action trùng.
5. **Authorization nội bộ:** webhook xác thực vẫn phải qua policy trước action.
6. **Payload validation:** schema, event type, source, size limit và encoding.
7. **Out-of-order handling:** event cũ không ghi đè quyết định mới.
8. **Secret rotation:** hỗ trợ chuyển tiếp khóa và revoke an toàn.
9. **Dead-letter/monitoring:** có đường xử lý delivery lỗi.
10. **Audit correlation:** gắn webhook event ID với operation/change request ID.

### Luồng xác nhận

~~~mermaid
sequenceDiagram
    participant Vendor as External Provider
    participant Gateway as Webhook Gateway
    participant Policy as Identity / Policy
    participant WF as IDP Workflow
    Vendor->>Gateway: Signed event + eventId
    Gateway->>Gateway: Verify signature, freshness, schema
    Gateway->>Policy: Validate tenant, action, actor and scope
    Policy-->>Gateway: Allowed / denied / review
    Gateway->>WF: Enqueue idempotent action if permitted
    WF-->>Gateway: operationId
    Gateway-->>Vendor: Acknowledge according to webhook contract
~~~

Ví dụ không đại diện cho webhook provider cụ thể. Với những provider không hỗ trợ ký event, cần xem xét gateway, IP policy hoặc cơ chế tin cậy tương đương theo mức rủi ro; **đừng giả định header tự khai là bằng chứng**.

## 21. Luồng intake: không cho artifact chưa xác minh đi thẳng tới môi trường chạy

Một quy trình quản lý nguồn tin cậy nên phân tách **đề xuất → xác minh → đánh giá → phát hành → sử dụng**.

### Giai đoạn đề xuất

- Người đề nghị chỉ rõ **lợi ích và capability**.
- Khai báo source ID, publisher, owner, artifact type và scope.
- Xác định quyền cần dùng, dữ liệu truy cập, môi trường và lifecycle.
- Thu thập tài liệu, license, support contact và phương án cập nhật.
- Xếp risk tier để lựa chọn review tương xứng.

### Giai đoạn kiểm tra

- Resolve immutable digest.
- Xác minh chữ ký và danh tính nhà phát hành.
- Kiểm tra provenance/attestation và source/build workflow theo policy.
- Lấy/check SBOM hoặc dependency evidence khi yêu cầu.
- Quét mã/permission/config hoặc chạy test theo loại thành phần.
- Đánh giá rủi ro egress, secret, API scopes, hooks và side effects.
- Ghi kết quả PASS/BLOCK/REVIEW/UNKNOWN có nguyên nhân.

### Giai đoạn công bố

- Đăng **đúng digest/phiên bản** vào catalog được duyệt.
- Gắn owner, review date, policy, môi trường, docs, changelog và đường support.
- Giới hạn ai có thể sửa trust metadata hoặc promote release.
- Bật runtime enforcement ở điểm cài và thực thi.
- Ghi audit actor, artifact, evidence và quyết định.

### Giai đoạn vận hành

- Theo dõi lỗ hổng/revocation/quyền bị thay đổi.
- Cập nhật template/plugin/integration theo quy trình.
- Có emergency disable khi nguồn bị xâm nhập.
- Xác định downstream consumers cần xử lý khi một release bị thu hồi.

**Đừng chỉ quét khi lần đầu đưa vào catalog.** Trust là trạng thái có vòng đời và có thể bị thu hồi.

## 22. Mô hình trạng thái trust cho nguồn và phiên bản

Một source hoặc release nên có trạng thái được định nghĩa rõ.

| Trạng thái | Ý nghĩa | Khả năng tiêu thụ |
| --- | --- | --- |
| `PROPOSED` | Đã có đề xuất nhưng chưa xác minh | Không được cài trực tiếp vào môi trường đặc quyền |
| `VERIFYING` | Đang kiểm tra evidence và policy | Chờ, không coi đã approved |
| `APPROVED` | Đạt điều kiện cho scope cụ thể | Có thể tiêu thụ **nếu revalidate phù hợp** |
| `RESTRICTED` | Chỉ được phép dev/preview hoặc cần review | Không tự mở rộng sang production |
| `DEPRECATED` | Còn hỗ trợ chuyển tiếp, không khuyến nghị dùng mới | Cho phép theo policy, có migration |
| `SUSPENDED` | Tạm dừng vì nghi ngờ/sự cố hoặc thiếu bằng chứng | Chặn cài/upgrade mới theo policy |
| `REVOKED` | Nguồn/release không còn được tin | Chặn sử dụng mới; xử lý đang chạy theo incident policy |

**Một source APPROVED không đồng nghĩa mọi phiên bản APPROVED.** Có thể có trust decision ở **source level** và **artifact release level**, kèm context (capability, actor, environment).

### Transition có audit

~~~mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> VERIFYING
    VERIFYING --> APPROVED: evidence + review pass
    VERIFYING --> RESTRICTED: limited scope
    VERIFYING --> REJECTED: policy fail
    APPROVED --> DEPRECATED: replacement available
    APPROVED --> SUSPENDED: new risk / missing evidence
    RESTRICTED --> APPROVED: additional review
    SUSPENDED --> APPROVED: remediation + re-verification
    SUSPENDED --> REVOKED: confirmed compromise
    DEPRECATED --> REVOKED: unsafe / support ended
    REVOKED --> [*]
    REJECTED --> [*]
~~~

Đây là state machine minh họa. Với sự cố cấp bách, có thể chuyển thẳng từ APPROVED sang REVOKED theo quy trình khẩn cấp được phân quyền.

## 23. Trust policy có thể thực thi: kiểm tra theo ngữ cảnh, không chỉ theo danh sách tên

Một rule như `allowedRepositories: ["platform/*"]` thường quá rộng. Policy cần gắn danh tính publisher, artifact, provenance, quyền và environment.

### Ví dụ policy giả định

~~~yaml
apiVersion: idp.example.internal/v1
kind: SupplyChainTrustPolicy
metadata:
  name: production-plugin-admission
spec:
  match:
    artifactKinds: [backend-plugin]
    environments: [production]
  require:
    immutableDigest: true
    signature:
      issuers:
        - https://issuer.example.internal
      subjects:
        - repo:platform/idp-plugins:workflow:release
    provenance:
      allowedSourceRepositories:
        - https://git.example.internal/platform/idp-plugins
      allowedBuildWorkflows:
        - .ci/release-plugin
      subjectMatchesArtifactDigest: true
    sbom: true
    dependencyAssessment: true
    permissionReview: true
    isolatedRuntime: true
  deny:
    runtimePermissions:
      - secrets.read-all
      - iam.admin-global
    networkEgress:
      - "*"
  onVerificationError: block
  onUnknownEvidence: require-security-review
~~~

**Đây là một DSL tưởng tượng dùng để minh họa ý tưởng**, không phải cấu hình có thể chạy của Kubernetes, OPA hay Sigstore. Wildcard trong danh sách deny cũng chỉ minh họa "không chấp nhận egress không giới hạn"; cần thay bằng quy tắc thật có semantics rõ.

### Kiểm tra tách theo lớp

1. **Identity trust:** publisher được phép cho loại artifact/scope.
2. **Artifact integrity:** byte khớp digest đã verify.
3. **Build trust:** provenance từ pipeline/builder được cho phép.
4. **Content risk:** dependency/hook/permissions phù hợp.
5. **Runtime policy:** isolation, egress, secrets, resource limits.
6. **Context decision:** actor/team/environment, approval và exception còn hiệu lực.
7. **Lifecycle:** digest không bị revoke/suspend, phiên bản chưa bị chặn.

Không biến một boolean `trusted=true` thành thay thế của cả chuỗi. Ghi **reason codes** giúp UI giải thích chính xác tại sao bị từ chối.

## 24. Verification pipeline: cùng artifact, cùng quyết định trên mọi kênh

Nếu portal chặn plugin không có signature nhưng CLI hoặc GitOps reconciler vẫn tải và chạy, trust policy không có giá trị.

### Pseudocode logic xác minh

~~~text
function evaluateArtifact(request, actor, targetEnvironment):
    source = trustedSourceRegistry.lookup(request.sourceId)
    assert source is not null
    assert source.status allows request.artifactKind and targetEnvironment

    artifact = registry.resolveToImmutableDigest(request.reference)
    bytes = registry.fetchByDigest(artifact.digest)
    assert sha256(bytes) == artifact.digest

    signature = verifier.verifySignature(
        artifactDigest = artifact.digest,
        requiredPublisherIdentity = source.publisherPolicy
    )
    assert signature.valid

    provenance = verifier.verifyProvenance(
        artifactDigest = artifact.digest,
        allowedSource = source.allowedRepository,
        allowedBuilder = source.allowedBuildWorkflow
    )
    assert provenance.valid

    assessment = inspectDependenciesAndPermissions(
        artifactDigest = artifact.digest,
        runtimeContext = request.context
    )

    decision = policy.evaluate(
        actor,
        targetEnvironment,
        artifact.digest,
        signature,
        provenance,
        assessment,
        source.status
    )

    recordAudit(decision, evidenceReferences)
    return decision
~~~

Đây là **pseudocode**, không phải code sản xuất. Việc parse digest cần hỗ trợ thuật toán/format và registry semantics thực, xác minh signature/provenance phải thông qua thư viện tin cậy, và **đối chiếu bytes thực** ngay trước khi thực thi. Nếu nguồn dữ liệu không đáng tin, không được tự đặt `valid=true` chỉ để workflow tiến lên.

### Khi nào cần xác minh lại?

- Khi giải quyết phiên bản tag thành digest.
- Trước khi cài/chạy plugin hoặc template hook.
- Khi nâng cấp hoặc thay đổi permission scopes.
- Khi chuyển môi trường dev → production.
- Khi policy/trust root/revocation list thay đổi.
- Khi resume operation dài sau approval hoặc khi cache evidence đã hết hiệu lực.

**Không bắt buộc download artifact nhiều lần nếu có cache content-addressed an toàn**, nhưng cần kiểm soát tính mới của **quyết định trust** và revocation. Digest xác nhận nội dung; approval có thể không còn giá trị sau incident.

## 25. API và operation theo dõi việc cài đặt thành phần

Một API-first IDP nên có đường chính thức cho các thao tác đề nghị, kiểm tra, duyệt, cài và thu hồi; không cần giả lập click portal.

### Ví dụ request xác minh

~~~http
POST /v1/supply-chain/assessments
Authorization: Bearer <workload-token>
Content-Type: application/json

{
  "artifactKind": "backend-plugin",
  "sourceId": "corp-idp-plugins",
  "reference": "registry.example.internal/plugins/observability-linker@sha256:example",
  "target": {
    "environment": "production",
    "platformInstance": "idp-primary"
  }
}
~~~

### Response giả định

~~~json
{
  "assessmentId": "assessment-5521",
  "state": "REQUIRES_REVIEW",
  "artifact": {
    "id": "observability-linker",
    "version": "1.4.0",
    "digest": "sha256:illustrative"
  },
  "checks": [
    {"code": "PUBLISHER_IDENTITY_VERIFIED", "status": "PASS"},
    {"code": "PROVENANCE_VERIFIED", "status": "PASS"},
    {"code": "NEW_PERMISSION_SCOPE", "status": "REVIEW"}
  ],
  "permissionsDelta": ["operations.write"],
  "nextAction": "REQUEST_SECURITY_REVIEW",
  "links": {
    "details": "/assessments/assessment-5521",
    "policy": "/docs/policies/plugin-trust"
  }
}
~~~

Các endpoint, status và digest đều là **dữ liệu minh họa**. Với API thật, digest phải là chuỗi hợp lệ và assessment ID phải liên kết evidence không thể bị hoán đổi.

### Cần phân biệt kết quả

| Trạng thái | Ý nghĩa |
| --- | --- |
| `RECEIVED` | Đã nhận yêu cầu đánh giá, chưa có quyết định trust |
| `VERIFYING` | Đang lấy evidence/check policy |
| `APPROVED` | Được phép cài theo scope/conditions |
| `REQUIRES_REVIEW` | Chưa thể cài cho tới khi reviewer quyết định |
| `BLOCKED` | Không thỏa chính sách; có reason code |
| `INSTALLED` | Bản đã được triển khai; chưa mặc định khỏe |
| `ACTIVE/HEALTHY` | Runtime plugin/integration hoạt động theo tiêu chí |
| `SUSPENDED/REVOKED` | Không còn được phép dùng theo policy |

Một API trả `202 Accepted` cho đánh giá không có nghĩa plugin đã được cài; một operation `SUCCEEDED` của bước "tạo PR cài plugin" cũng không có nghĩa plugin đã chạy khỏe. Cần **operation ID, phase và completion contract**.

## 26. Portal UX: cho thấy nguồn, quyền và bằng chứng nhưng không tạo cảm giác an toàn giả

Một catalog item đáng tin cần giải thích **ai sở hữu, artifact nào, quyền gì và được cho phép tới đâu**.

### Thẻ template/plugin nên có

- Tên capability và mục đích.
- Owner/maintainer và đường support.
- Source/publisher identity được xác minh theo policy.
- Version **và digest** đã được chọn, channel có thể đổi.
- Environment được phép: dev, staging, production.
- Ngày phát hành, ngày review, deprecation/suspension.
- Quyền cần thiết và dữ liệu sẽ truy cập.
- Changelog, SBOM/provenance details hoặc liên kết bằng chứng khi có quyền.
- Cảnh báo dependency/permission changes so với bản đang dùng.
- Hành động rõ: **Sử dụng phiên bản đã được duyệt**, **Yêu cầu review**, hoặc **Bị chặn**.

Không cần buộc mọi developer hiểu định dạng in-toto. Giao diện có thể tóm tắt:

> **Được phép dùng cho staging.** Phiên bản 2.1.3 đã được xác minh từ pipeline phát hành được phê duyệt. Plugin yêu cầu quyền đọc catalog và tạo link observability. Production cần review thêm vì phạm vi network mới.

### Các trạng thái trust cần văn bản rõ

| Trạng thái | Câu trả lời cho developer |
| --- | --- |
| Verified and approved | Được phép dùng **theo scope chỉ định**, không phải đảm bảo không có lỗi |
| Review required | Có thể gửi yêu cầu, **chưa được cài** |
| Unverified publisher | Chưa xác minh danh tính nhà phát hành; không thực thi |
| Digest mismatch | Nội dung không khớp bản đã đánh giá; bị chặn |
| Deprecated | Phiên bản còn được hỗ trợ chuyển tiếp theo policy, có hướng nâng cấp |
| Suspended/revoked | Phiên bản không còn tin cậy; xem hướng thay thế/incident |

**Tránh badge xanh "100% secure"**. Trust là quyết định theo bằng chứng và policy tại thời điểm đó, không phải chứng nhận an toàn tuyệt đối.

## 27. Least privilege tại thời điểm chạy: trust không thay runtime security

Sau khi verify package, template/plugin vẫn phải được chạy với **quyền tối thiểu**.

### Kiểm soát runtime gợi ý

| Thành phần | Kiểm soát |
| --- | --- |
| Scaffolder runner | Identity ngắn hạn, filesystem tạm, network egress policy, giới hạn tài nguyên |
| Template hooks | Danh sách action được hỗ trợ, tham số có cấu trúc, không shell interpolation |
| Backend plugin | Runtime isolation, scoped tokens, per-plugin authorization |
| Frontend plugin | CSP/origin policy, tránh lộ session/token, boundary với core portal |
| Cloud provisioner | Quyền theo capability/target, policy ở API, không dùng admin token chung |
| Integration connector | Token theo tenant/service, scopes rõ, rotation, rate limiting |
| Webhook gateway | Signature verification, replay protection, audit, queue |
| Build runner | Ephemeral identity, controlled materials, provenance and output signing |

### Đừng trao secret vì "plugin đã approved"

Plugin đã được ký hợp lệ có thể cần tạo một report; điều đó không đồng nghĩa nó được đọc database credential. Nên cung cấp **capability API hoặc token scope hẹp** thay vì đọc raw secret. Audit ai/đối tượng nào được cấp quyền, thời hạn và đường thu hồi.

### Supply chain + runtime defense-in-depth

Hai lớp có mục đích khác nhau: **supply chain verification** giảm khả năng mã lạ tham gia hệ thống; **runtime isolation/least privilege** giảm tác động nếu mã đã tin vẫn có lỗi, bị chiếm hoặc bị lợi dụng.

## 28. Cập nhật, deprecation, rollback và thu hồi niềm tin

Nguồn tin cậy cần một vòng đời hoạt động giống phần mềm sản xuất: **phát hành, xem xét, rollout, phát hiện rủi ro, ngừng dùng và phục hồi**.

### Quy tắc cập nhật

1. Release mới phải có digest, signature và provenance riêng.
2. Không tự cấp quyền mới khi plugin update; **permission diff** cần policy review.
3. Có kiểm tra compatibility giữa plugin/IDP API, template/capability version và integration provider.
4. Nên canary/batch rollout với khả năng quan sát hành vi.
5. Lưu bản đã cài theo digest, không chỉ display version.
6. Có đường rollback **tới bản còn được trust policy cho phép**.
7. Nếu bản cũ bị revoke, rollback về bản đó **không phải phương án an toàn**.
8. Đối với template, update không tự sửa mọi service đã sinh; cần migration plan.
9. Đối với integration, token/scope change và revoke có thể ảnh hưởng workflow đang chạy.
10. Có audit ai chấp thuận nâng cấp và thời điểm áp dụng.

### Ví dụ quy trình thu hồi

~~~mermaid
flowchart TD
    Detect["Phát hiện publisher/release nghi bị xâm nhập"] --> Scope["Xác định digests, versions, quyền, consumers"]
    Scope --> Suspend["SUSPEND source/release + block new installs"]
    Suspend --> Contain["Disable runtime / revoke tokens khi cần"]
    Contain --> Assess["Đánh giá downstream repos, services, integrations"]
    Assess --> Remediate["Rotate credentials, replace artifact, patch/migrate"]
    Remediate --> Verify["Re-scan, re-attest, re-approve trusted version"]
    Verify --> Resume["Rollout an toàn và theo dõi"]
    Scope --> Audit["Preserve evidence and incident timeline"]
~~~

**Khả năng thu hồi thực tế phụ thuộc side effects:** vô hiệu plugin không tự xóa dữ liệu đã bị gửi ra ngoài; revoke template không tự quay ngược repository đã sinh. Khi nghi lộ secret, cần rotate và đánh giá các quyền/hoạt động đã xảy ra.

## 29. Trust root, rotation và trường hợp mất kết nối tới verifier

Chính sách nguồn tin cậy phụ thuộc vào **trust roots**: CA/certificate chain, public signing keys, issuer configuration, registry roots, identity policy hoặc transparency/evidence services.

### Cần thiết kế

- Ai có quyền **thêm, đổi, thu hồi trust root**?
- Root material có được quản lý theo version và phân quyền chặt không?
- Có cách rotate mà không làm gián đoạn tất cả deployments không?
- Khi signer cũ bị revoke, bản đã ký trước đó có được tiếp tục tin không, dựa trên bằng chứng thời điểm nào?
- Verifier có chịu được outage hoặc expired cache không?
- Offline verification có bộ trust root được cập nhật và bằng chứng cần thiết không?
- Quyết định có được log đủ để điều tra sau khi policy đổi không?
- Cửa sổ chấp nhận signature/chứng từ có được định nghĩa trong policy không?

### Fail closed hay fail open?

Không có một câu trả lời áp dụng như nhau cho mọi tình huống. Tuy nhiên, **cài mới plugin đặc quyền, chạy template hook production hoặc cấp integration quyền cao** nên chặn khi không thể xác minh những bằng chứng bắt buộc. Với thao tác chỉ đọc trạng thái của thành phần đã chạy, platform có thể vẫn cho user **xem status** ngay cả khi verifier tạm lỗi.

| Tình huống | Hành vi an toàn gợi ý |
| --- | --- |
| Verifier down khi cài plugin production mới | Không cài; báo `TRUST_VERIFICATION_UNAVAILABLE` |
| Evidence cache còn hợp lệ theo policy | Có thể dùng nếu contract cho phép và revocation freshness đạt |
| Signature không khớp digest | Chặn; không cho bypass bằng click |
| Publisher revoked | Chặn release mới, đánh giá runtime đã cài |
| Template dev tĩnh, evidence thiếu | Có thể cho gửi yêu cầu review/thẩm định sandbox; không tự coi trusted |
| Runtime đang hoạt động nhưng trust incident mới | Theo incident policy: cô lập, disable, đánh giá ảnh hưởng |

**Không biến mọi lỗi xác minh thành "không đáng tin" vĩnh viễn.** Phân biệt `DENIED` (đã xác nhận vi phạm) với `UNKNOWN/UNAVAILABLE` (chưa đủ bằng chứng), đồng thời có hành vi fail-safe tương xứng rủi ro.

## 30. CI/CD và GitOps phải thực thi cùng trust policy

Portal không phải con đường duy nhất để dùng template/plugin. Developer có thể dùng CLI, chạy CI theo manifest hoặc gửi PR đổi integration config. Nếu từng kênh dùng rule riêng, adversary sẽ chọn đường yếu nhất.

### Các điểm enforcement

| Điểm | Kiểm soát cần có |
| --- | --- |
| Repository/PR check | Source/publisher config, digest pinning, schema, permission diff |
| Artifact publish pipeline | Build identity, signing, attestations, SBOM và review evidence |
| Registry admission | Namespace ownership, immutable release rules |
| IDP API | Authorization + artifact trust + context policy |
| Scaffolder/task runner | Reverify pinned digest và quyền khi thực thi |
| GitOps reconciler/admission | Chặn artifact/image/config không đạt policy |
| Plugin runtime | Isolate, least privilege, audit và runtime deny |
| Integration gateway | Scopes, endpoint identity, signed webhooks |
| Update controller | Chỉ nâng lên release được duyệt và còn trust |

### Ví dụ PR check có thể hành động

~~~text
Check: idp-supply-chain / BLOCKED
Artifact: plugin/observability-linker 1.4.0
Digest: sha256:<illustrative>
Environment: production

Publisher identity: PASS
Build provenance: PASS
Permission diff: REVIEW REQUIRED
New permission: operations.write
New network egress: external-telemetry.example.org

Next:
- Review why write access is required.
- Reduce requested permissions or open security review.
- No plugin has been installed.
~~~

Không trả một dòng "policy check failed" chung chung. Một bản kiểm tra tốt cho developer biết **bằng chứng nào đạt, điều gì bị chặn và hành động hợp lệ tiếp theo**.

## 31. Audit và lineage: biết ai đang dùng bản nào

Nếu một release bị xác nhận độc hại, platform cần tìm **toàn bộ điểm đã tiêu thụ**. Không có inventory/lineage, một nút Disable trong catalog chỉ ngăn lượt cài mới mà bỏ sót bản đã chạy.

### Những quan hệ cần lưu

- **Source → Publisher → Release → Digest → Evidence**.
- **Release → Installed plugin instances/environments**.
- **Template digest → Generated repositories/services**.
- **Integration config version → Connected tenants/scopes/tokens**.
- **Operation → Actor/approval/policy decision → Resource effects**.
- **Release → Dependencies/SBOM → Vulnerability/advisory findings**.
- **Revocation → Affected consumers → Remediation state**.

### Audit record minh họa

~~~json
{
  "event": "idp.supply_chain.artifact_admitted",
  "assessmentId": "assessment-5521",
  "actorType": "workload",
  "artifactKind": "service-template",
  "artifactId": "service-node-standard",
  "artifactVersion": "2.1.3",
  "artifactDigest": "sha256:illustrative",
  "sourceId": "corp-platform-templates",
  "policyVersion": "trust-policy-7",
  "decision": "APPROVED",
  "scope": {
    "environment": "staging",
    "team": "team-commerce"
  },
  "operationId": "op-5012"
}
~~~

Số liệu là giả định. Audit thực cần gắn **bằng chứng xác minh**, provenance/certificate references, timestamp đáng tin và policy version; tránh lưu token, private key hoặc nội dung nhạy cảm ngoài mục đích.

**Audit không chỉ để điều tra:** lineage còn hỗ trợ deprecation, migration, ownership và thông báo chính xác cho các đội bị ảnh hưởng.

## 32. Bài tập tình huống A: template hợp lệ nhưng hook tải script ngoài

Một template `service-python-standard` do team platform phát hành, có source repository đã review và artifact được ký đúng. Trong một update, một maintainer thêm hook:

~~~yaml
# Ví dụ mô tả hành vi rủi ro, không phải cú pháp thực của scaffolder
steps:
  - id: initialize-repository
    action: run-command
    input:
      command: "fetch-and-execute remote setup script"
      source: "https://unreviewed.example.org/setup.sh"
~~~

### Phân tích

- **Publisher** có thể hợp lệ; signature có thể PASS.
- **Nội dung hook** đưa một dependency mới vào lúc chạy, **không được pin tới digest** và nằm ngoài build provenance của template.
- **Runner** có thể đang giữ token tạo repo hoặc sửa CI, làm tăng blast radius.
- **Đã review source template** không đồng nghĩa script từ URL bên ngoài đã được review.
- **Không nên** cho rằng URL HTTPS bảo đảm nội dung an toàn; TLS chỉ giải quyết một lớp kết nối.

### Thiết kế khắc phục

1. Chặn action "fetch and execute" không nằm trong allow policy.
2. Nếu tác vụ thật sự cần script, phân phối như artifact nội bộ **có digest, signature và provenance**.
3. Chạy hook trong isolated runner với quyền tối thiểu và egress hạn chế.
4. Mô tả side effects của hook trong plan trước khi developer tạo service.
5. Test scaffold trên input mẫu, kiểm tra output và dependency.
6. Review release mới nếu thay đổi permissions/egress.
7. Lưu template digest đã chạy vào lineage của service mới.

**Câu hỏi:** nếu hook được tạo từ package đã ký nhưng package tự động kéo phụ thuộc `latest`, những rủi ro nào vẫn còn? Hãy nghĩ về transitive dependencies và điểm resolve nội dung trong runtime.

## 33. Bài tập tình huống B: plugin giả tên quen thuộc yêu cầu quyền rộng

Developer muốn cài plugin hỗ trợ xem logs. Catalog tìm thấy hai mục:

| Thuộc tính | Plugin A | Plugin B |
| --- | --- | --- |
| Tên | `observability-linker` | `observabiIity-linker` (ký tự gần giống) |
| Publisher | `corp-observability-team` | `community-helper` |
| Source | Approved internal registry | Public package registry |
| Permissions | Catalog read + create links | Catalog write + secrets read + unrestricted egress |
| Evidence | Digest/signature/provenance hợp lệ cho scope | Có package signature nhưng publisher không nằm trong trust policy |
| Runtime | Isolated backend | Same-process extension chưa review |

### Nhận xét

Plugin B có thể **có chữ ký hợp lệ** nhưng không được quyền cài vào IDP. Tên gần giống và chữ ký từ publisher khác không phải bằng chứng của cùng thành phần.

### Kết quả mong đợi

- Catalog dùng **canonical plugin ID + publisher identity**, không chỉ display name.
- Search result hiển thị source và trạng thái trust theo scope.
- Backend chặn B khi chưa được review/approved, kể cả người dùng gọi API trực tiếp.
- Permission diff phải rõ trước khi cài.
- Nếu người dùng có nhu cầu hợp lệ, gửi yêu cầu thẩm định và sandbox test có phân quyền.
- Plugin được cài với scoped permissions; không tự nhận token admin.
- Audit lưu ai quyết định, package digest và phiên bản.

**Câu hỏi:** nếu Plugin A phát hành version mới xin thêm `secrets.read`, việc cùng nhà xuất bản có đủ để tự chấp thuận hay không? Vì sao?

## 34. Bài tập tình huống C: integration nhận webhook giả

Một integration Git provider được cấu hình để ghi nhận phê duyệt production. Đội platform nhận webhook có nội dung:

~~~json
{
  "eventType": "pull_request.review",
  "repository": "team-commerce/orders-api",
  "pullRequest": 42,
  "decision": "APPROVED",
  "actor": "release-owner"
}
~~~

Nếu IDP tin payload này chỉ vì nó có tên actor đúng, một request giả có thể làm workflow vượt review.

### Thiết kế đúng

1. Xác thực webhook signature và binding tới installation/tenant đã kết nối.
2. Kiểm tra event ID, timestamp/replay theo contract provider.
3. Xác nhận repository, PR, commit/revision và reviewer authorization theo policy.
4. Nếu approval liên quan đúng manifest/plan, đối chiếu **version/hash** được duyệt.
5. Tái kiểm tra quyền và policy/quota trước apply khi cần.
6. Enqueue operation idempotent, không thực thi action hai lần khi webhook retry.
7. Audit decision và link PR/operation.
8. Khi không xác minh được, giữ `WAITING_APPROVAL` hoặc `UNKNOWN` theo contract, **không chuyển APPROVED**.

Một webhook được ký hợp lệ vẫn có thể thuộc **installation khác** hoặc diễn tả một PR không còn khớp bản đang định triển khai. Xác minh nguồn mới là điều kiện đầu, không phải toàn bộ authorization.

## 35. Ma trận kiểm thử an toàn chuỗi cung ứng

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Artifact đúng digest, publisher/provenance đúng scope | Assessment có thể PASS sau policy/content checks |
| Artifact có signature nhưng signer lạ | BLOCKED, nêu mã lỗi danh tính |
| Source approved nhưng tag bị đổi digest | Tạo lại plan/verification, không chạy byte chưa review |
| Attestation subject không khớp artifact digest | BLOCKED, không dùng bằng chứng của bản khác |
| SBOM thiếu khi policy production yêu cầu | BLOCKED/REVIEW theo policy, không coi đạt |
| Template chứa hook tải script không pin | Chặn hoặc yêu cầu thay nguồn/giới hạn thực thi |
| Template input chứa ký tự đặc biệt | Không dẫn đến shell command injection |
| Plugin yêu cầu quyền mới trong update | Permission diff và approval khi cần |
| Plugin ký đúng nhưng xin `iam.admin-global` | Không tự cấp quyền, bị rule chặn |
| Plugin runtime cố đọc secret ngoài scope | Runtime authorization từ chối và audit |
| Integration nhập callback URL nội bộ bị cấm | Chặn đường SSRF theo policy |
| Webhook không có signature hợp lệ | Không tạo thao tác privileged |
| Webhook giao trùng/sai thứ tự | Không apply trùng hoặc ghi đè state mới |
| Source/release bị revoke | Chặn cài mới; inventory bản đã chạy cần đánh giá |
| Verifier tạm lỗi khi cài plugin production | Không fail open; user có hướng retry/review |
| CI gọi API trực tiếp | Cùng trust policy như portal |
| PR trust check PASS nhưng artifact đổi trước run | Runner verify lại đúng digest hoặc chặn |
| Plugin bị gỡ nhưng token còn | Quy trình uninstall/offboarding revoke token và quyền |
| Source bị xóa khỏi catalog | Lịch sử install/lineage/audit vẫn truy vết trong thời hạn lưu |
| Rollback về version bị revoke | Không cho theo policy hiện hành |
| Key/certificate rotation | Có đường cập nhật trust roots và kiểm thử không gián đoạn trái phép |
| Người dùng thiếu quyền xem evidence chi tiết | UI hiện giải thích phù hợp, không lộ source/private metadata |
| Template được dùng tạo service production | Lưu lineage template/version/digest vào service |
| Plugin signed có dependency lỗi nghiêm trọng | Chữ ký không bypass dependency/risk policy |
| Integration token bị thu hồi | Connection ở trạng thái rõ, không âm thầm dùng credential cũ |

### Given–When–Then

**Given** một template có trusted publisher nhưng **artifact digest khác** digest đã được review, **when** developer tạo service, **then** backend chặn thực thi hook, nêu mã mismatch và yêu cầu lập lại verification trước khi tiếp tục.

**Given** một plugin backend xin thêm quyền đọc secret trong version mới, **when** đội platform bấm Upgrade, **then** portal hiển thị permission delta và backend chỉ nâng cấp sau quyết định policy/review phù hợp.

**Given** webhook approval được gửi lại lần hai với cùng event ID, **when** gateway xử lý, **then** workflow không tạo thêm operation apply và lịch sử ghi nhận/loại bỏ duplicate theo policy.

**Given** signer bị revoke sau khi plugin đã cài, **when** hệ thống đồng bộ trust policy, **then** IDP ngăn triển khai mới và có quy trình kiểm kê/cô lập bản đã cài theo mức ảnh hưởng; không âm thầm khẳng định đã sửa hết.

**Given** CLI và portal cùng yêu cầu dùng artifact chưa được xác minh, **when** gửi lên Platform API, **then** cả hai nhận cùng quyết định backend và error code, không có đường vượt guardrail.

## 36. Đo độ hiệu quả mà không đánh đổi trải nghiệm nhà phát triển

Nếu chính sách trust quá mơ hồ hoặc mỗi yêu cầu đều phải chờ review thủ công, developer có thể bỏ IDP và tự triển khai ngoài nền tảng. Cần đo cả **hiệu quả bảo vệ** lẫn **ma sát trải nghiệm**.

| Chỉ số | Cách đo | Câu hỏi |
| --- | --- | --- |
| **Verified consumption rate** | % lượt cài/thực thi có evidence đạt policy | Có đường bypass không? |
| **Unpinned artifact rate** | % artifact còn dùng mutable tag/branch | Có nguy cơ kiểm tra một bản chạy bản khác không? |
| **Provenance coverage** | % release có provenance gắn đúng digest | Có truy vết được build không? |
| **SBOM/dependency coverage** | % loại artifact bắt buộc có inventory | Có biết thành phần bên trong không? |
| **Permission escalation review** | % update tăng quyền được review | Scope changes có đi qua guardrail? |
| **Time to trustworthy availability** | Từ release được đề xuất tới approved cho scope | Quy trình có hiệu quả? |
| **False block / appeal rate** | Các chặn không đúng hoặc policy quá cứng | Có gây ngắt hành trình không? |
| **Unsafe admission incidents** | Lượt dùng artifact không đủ evidence/được revoke | Enforcement có lỗ hổng? |
| **Revocation propagation time** | Từ phát hiện tới block/new install và kiểm kê | Có xử lý kịp sự cố? |
| **Affected consumer coverage** | % service/plugin instance định vị được khi revoke | Lineage có đầy đủ? |
| **Template-generated risk density** | Lỗi policy/dependency trên repo được sinh theo version | Golden path có phát tán lỗi không? |
| **Developer recovery time** | Thời gian user sửa trust block bằng hướng dẫn hợp lệ | UX có cho hành động tiếp theo không? |
| **Bypass attempts** | Số thao tác cố gắng bypass qua CLI/API/Git | Có điểm enforcement thiếu thống nhất? |

Không dùng chỉ số "càng nhiều block càng an toàn". Số block lớn có thể phản ánh **tài liệu thiếu, policy không rõ hoặc catalog đưa lựa chọn không thể dùng**. Phân loại theo lý do, severity, environment và capability.

### Telemetry event minh họa

~~~json
{
  "event": "idp.supply_chain.assessment.completed",
  "artifactKind": "service-template",
  "artifactId": "service-node-standard",
  "environment": "staging",
  "policyVersion": "trust-policy-7",
  "decision": "APPROVED",
  "checks": ["PUBLISHER", "DIGEST", "PROVENANCE", "PERMISSIONS"],
  "sourceId": "corp-platform-templates",
  "durationMs": 850
}
~~~

Không ghi private keys, access tokens hoặc payload nhạy cảm vào telemetry. Liên kết event với assessment/operation ID và lưu evidence theo retention/authorization thích hợp.

## 37. Lộ trình triển khai thực tế cho đội platform

### Giai đoạn 1 — Kiểm kê và đặt ranh giới

- Liệt kê template, plugin, integration đang dùng và owner.
- Xác định những nơi thực thi code, tải package, giữ token và phát hành bản mới.
- Phân nhóm rủi ro theo quyền và môi trường.
- Đặt **canonical artifact IDs**, publisher identities và trust sources.
- Chọn một hành trình thí điểm, chẳng hạn template tạo service từ catalog.

### Giai đoạn 2 — Bảo vệ điểm tiêu thụ trọng yếu

- Pin digest/artifact immutable.
- Xác minh publisher identity/signature ở điểm tải/chạy.
- Tách trust registry khỏi catalog metadata.
- Thiết lập workflow review và rule chặn khi evidence bắt buộc thiếu.
- Giới hạn runner permissions và network egress.

### Giai đoạn 3 — Provenance, dependency và lifecycle

- Ký/attest release từ pipeline có identity được quản lý.
- Gắn provenance/SBOM vào đúng digest.
- Kiểm thử template output, plugin dependency và integration scopes.
- Lưu lineage từ artifact đến generated service/installed instance.
- Tạo quy trình deprecation, vulnerability response và revocation.

### Giai đoạn 4 — UX và đa kênh

- Portal hiển thị source/owner/version/trust scope/permission diff.
- API/CLI/Git checks dùng cùng backend trust decision.
- Có error codes và remediation links thay vì một nhãn "not trusted".
- Approval/exception có owner, thời hạn, audit và xem lại.
- Có trang inventory, assessment history và đường hỗ trợ.

### Giai đoạn 5 — Vận hành và kiểm thử sự cố

- Drill thu hồi một plugin giả lập; định vị các instance bị ảnh hưởng.
- Test compromised publisher, tampered digest, verifier outage và rollback bị cấm.
- Theo dõi revocation propagation, false blocks, time to approval và developer recovery.
- Cải tiến policy theo rủi ro thực, không bỏ kiểm tra chỉ để giảm số click.

**Mục tiêu không phải làm mọi thứ cùng lúc**, mà là bịt những đường chạy mã có đặc quyền trước, rồi mở rộng bảo vệ sang toàn bộ chuỗi xây–phát hành–tiêu thụ–vận hành.

## 38. Phân công trách nhiệm và cơ chế thay đổi chính sách

| Chủ thể | Trách nhiệm |
| --- | --- |
| **IDP product owner** | Kết quả developer, trải nghiệm chọn và dùng thành phần trusted |
| **Platform security owner** | Trust model, policy tiers, incident/revocation |
| **Source/publisher owner** | Repository, release pipeline, ký, provenance, dependency updates |
| **Catalog owner** | Metadata, discoverability, version/status và ownership |
| **Plugin runtime owner** | Isolation, API permissions, lifecycle, monitoring |
| **Integration owner** | Vendor scopes, token, webhook, privacy/data flow |
| **CI/CD/build owner** | Build identity, runner protection, artifact provenance |
| **Service owner/consumer** | Chọn version được phép, theo dõi migration và tác động |
| **Audit/compliance** | Bằng chứng quyết định, retention, kiểm soát thay đổi |
| **On-call/incident response** | Thu hồi/cô lập, điều tra và phục hồi khi compromise |

### Thay đổi trust policy cũng là supply-chain-sensitive change

Nếu một maintainer có thể tự sửa policy từ `requireSignature: true` thành `false` rồi ngay lập tức publish plugin, các biện pháp khác có thể bị vô hiệu. Chính sách, trust roots, exception và bypass roles cần **review, version, audit và bảo vệ pipeline** như những tài sản cấp cao.

Một exception hợp lệ nên có **phạm vi hẹp, thời hạn, lý do, approver và kế hoạch loại bỏ**. Không nên có "Allow untrusted" vĩnh viễn trong portal.

## 39. Checklist thiết kế nguồn tin cậy

- [ ] Có threat model và phân loại rủi ro cho template, plugin, integration theo quyền/thao tác.
- [ ] Phân biệt source, publisher identity, integrity, provenance và runtime permissions.
- [ ] Registry có canonical source IDs, owner, location, publisher, scope, trạng thái và review metadata.
- [ ] Catalog metadata không được tự cấp quyền tin cậy cho package.
- [ ] Artifact được pin theo digest/immutable reference; không tin `latest` sau review.
- [ ] Signature verification ràng buộc đúng artifact digest và publisher identity được phép.
- [ ] Provenance gắn đúng digest, source commit, builder/workflow đã được đánh giá.
- [ ] Build/signing identity có lifecycle, rotate/revoke và quản trị trust roots.
- [ ] SBOM/dependency assessment có phạm vi rõ; không coi "có SBOM" là an toàn.
- [ ] Template scan cả generated repo/CI/IaC và các hook có side effect.
- [ ] Template input không bị ghép thẳng vào shell command.
- [ ] Remote script/dependency được pin/xác minh hoặc chặn theo policy.
- [ ] Plugin manifest có permission scopes, network egress, data access và runtime isolation.
- [ ] Plugin update tăng quyền không tự được phê duyệt chỉ vì publisher hợp lệ.
- [ ] Integration có tenant binding, OAuth/API scopes tối thiểu, token rotation và offboarding.
- [ ] Webhook/callback có authentication, replay/deduplication và policy verification.
- [ ] Runner và plugin không giữ quyền admin/secret rộng nếu không có nhu cầu chính đáng.
- [ ] Intake có verify/review/publish decision dựa trên context và artifact cụ thể.
- [ ] Portal/CLI/API/GitOps dùng chung verifier/policy ở backend và điểm thực thi.
- [ ] Digest được kiểm tra lại khi tải/chạy, tránh TOCTOU và tag mutation.
- [ ] Có hành vi rõ khi verifier outage, evidence thiếu, key revoked hoặc source suspended.
- [ ] Có inventory/lineage từ release tới plugin instances và services được sinh.
- [ ] Có deprecation, revocation, credential rotation, rollback/migration và incident runbook.
- [ ] Không rollback về phiên bản bị revoke hoặc che giấu downstream side effects.
- [ ] UI hiển thị source/owner/version/scope/permission diff và lý do block/review.
- [ ] Có các ca test typosquatting, forged signature, wrong digest, dependency confusion, webhook replay, SSRF.
- [ ] Audit lưu quyết định policy và evidence references, không ghi token/secret.
- [ ] Policy và trust roots được review/version/audit; exception có scope, expiry và owner.
- [ ] Theo dõi trust coverage, unsafe admissions, thời gian revocation và time to developer outcome.

## 40. Kết luận

Một **Internal Developer Platform** muốn mở rộng tự phục vụ không thể dựa vào niềm tin mơ hồ rằng "mọi template trong catalog đều an toàn" hoặc "plugin đã ký thì chắc chắn đáng tin". Cần có **nguồn phát hành được quản trị**, **bằng chứng nguồn gốc và tính toàn vẹn**, **chính sách chấp nhận theo phạm vi**, **quyền thực thi tối thiểu** và **khả năng cập nhật/thu hồi nhanh**.

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, các golden paths, service templates, plugins và integrations là những thành phần có thể ảnh hưởng hàng loạt service, repository và môi trường production. Khi platform xác minh **đúng ai phát hành, đúng nội dung nào, từ build nào, được phép chạy ở đâu và với quyền gì**, developer có thể khám phá và sử dụng capability một cách tự tin hơn mà không phải tự thẩm định mọi dependency từ đầu.

Một hệ thống nguồn tin cậy tốt **không cản trở tự phục vụ**; nó biến kiểm soát bảo mật thành một phần có thể dự đoán, giải thích và kiểm toán của trải nghiệm sản phẩm nội bộ, đồng thời giữ được đường phản hồi, hỗ trợ và phục hồi khi chuỗi cung ứng thay đổi hoặc gặp sự cố.
