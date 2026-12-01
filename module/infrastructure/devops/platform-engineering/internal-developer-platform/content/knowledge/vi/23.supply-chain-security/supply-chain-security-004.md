# Xác minh nội dung và quyền thực thi trước khi đưa thành phần vào nền tảng

## 1. Một plugin đã ký hợp lệ vẫn có thể có quyền quá lớn

Một nhóm muốn cài plugin `incident-helper` để developer xem log của service ngay trong **Internal Developer Platform (IDP)**. Plugin được phân phối từ registry nội bộ, có digest, chữ ký hợp lệ và provenance từ một pipeline được phê duyệt. Nhưng manifest của bản cập nhật yêu cầu thêm quyền `secrets.read-all`, khả năng gọi API đổi quyền IAM và kết nối ra một endpoint Internet chưa được đánh giá.

Đây không còn là câu hỏi đơn giản "artifact có xuất xứ đáng tin hay không". Cần kiểm tra thêm: **mã thực sự chứa gì, sẽ chạy ở đâu, có thể tiếp cận dữ liệu và tác động đến hệ thống nào, quyền mới có cần thiết không, và ai được phê duyệt quyền đó?**

Một chữ ký xác minh **tính toàn vẹn và danh tính người ký theo chính sách**; nó không tự chứng minh mã đúng nghiệp vụ, không có lỗ hổng hoặc cần những quyền đã khai báo. Ngược lại, review quyền rất kỹ cũng vô ích nếu runner tải một artifact khác sau thời điểm đánh giá.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như **một sản phẩm nội bộ** giúp lập trình viên tự tạo service, cấp tài nguyên và triển khai qua các *golden paths*, gắn với service catalog, template, self-service API, guardrail, hoạt động vận hành và chỉ số trải nghiệm developer. Vì vậy, trước khi một **template, plugin hoặc integration** được đưa vào nền tảng, ta cần **cổng xác minh trước thực thi (pre-execution admission)** đánh giá đồng thời:

1. **Nguồn gốc và nội dung:** đúng artifact, đúng phiên bản/digest, từ publisher/build được cho phép, mã và cấu hình được kiểm tra tương xứng rủi ro.
2. **Quyền và phạm vi thực thi:** actor nào chạy, có quyền truy cập tài nguyên/dữ liệu/network nào, quyền ấy có được thực thi bằng kỹ thuật hay chỉ khai báo.
3. **Ngữ cảnh triển khai:** service, team, tenant, environment, phiên bản platform, dữ liệu và mức ảnh hưởng.
4. **Quyết định có thể kiểm toán:** pass, block, cần review hoặc chưa đủ bằng chứng, với reason codes, thời gian và điều kiện hiệu lực.

**Luận điểm trung tâm:** *trusted publisher* không đồng nghĩa *trusted behavior*, và *approved installation* không đồng nghĩa *unrestricted execution*. Mỗi ranh giới cần bằng chứng, chính sách và cơ chế cưỡng chế tương ứng.

### Kết quả học tập

Sau bài này, bạn có thể:

- Phân loại nội dung và quyền thực thi của template, plugin, integration và workflow action.
- Định nghĩa gói dữ liệu cần có trước một quyết định cho phép cài/chạy.
- Xác minh immutable artifact và phân tích nội dung, dependency, hook, cấu hình, hành vi trong sandbox.
- Thiết kế permission manifest và tính **quyền hiệu lực (effective permissions)** từ quyền yêu cầu, chính sách, actor, environment và thời hạn.
- Phát hiện **privilege escalation, confused deputy, secret exposure, supply-chain substitution, SSRF và TOCTOU**.
- Thiết kế admission workflow, policy, UI/API/CLI/Git checks, phê duyệt và thu hồi an toàn.
- Viết test case, xây metric và vận hành kiểm soát như một capability của IDP.

## 2. Ba câu hỏi phải tách riêng: có đúng, có an toàn, có được phép?

Một số quy trình chỉ có nút `Verify signature`. Đó là một lớp quan trọng nhưng chưa đủ.

| Trục quyết định | Câu hỏi | Bằng chứng/biện pháp thường dùng |
| --- | --- | --- |
| **Identity + integrity** | Đây có đúng artifact do publisher được cho phép phát hành không? | Digest, signature, provenance, trust roots, source/build identity |
| **Content + behavior risk** | Nội dung, dependency, hook, cấu hình và hành vi có phù hợp risk profile không? | SAST/SCA/IaC/secret scans, manual review, permission diff, sandbox tests |
| **Execution authorization** | Thành phần này được làm gì, với dữ liệu/đối tượng nào, ở môi trường nào và đến khi nào? | Least-privilege policy, scoped identity, broker, sandbox/network enforcement, approval |

Một artifact có thể:

- **Đúng chữ ký nhưng bị chặn** vì yêu cầu đọc secret toàn platform.
- **Có mã trông hợp lệ nhưng bị chặn** vì publisher hoặc digest không thể xác minh.
- **Đạt kiểm tra nội dung ở staging nhưng cần review production** vì môi trường có dữ liệu nhạy cảm.
- **Được cài nhưng không được kích hoạt** vì runtime sandbox chưa bảo đảm giới hạn network.
- **Được phép chạy hôm qua nhưng phải tạm dừng hôm nay** khi signer bị revoke hoặc permission policy thay đổi.

**Không được gộp tất cả thành một boolean `trusted=true`.** Quyết định cần mô tả **điều gì được xác minh, điều gì chưa biết, phạm vi được chấp thuận và các giới hạn runtime**.

## 3. Đối tượng "đưa vào nền tảng" bao gồm những gì?

Nội dung có thể tham gia IDP bằng nhiều con đường hơn một màn hình cài plugin.

| Loại | Ví dụ | Nội dung cần kiểm tra | Quyền thực thi có thể phát sinh |
| --- | --- | --- | --- |
| **Service template** | Sinh REST service, repo và CI workflow | Skeleton, action/hook, IaC, dependency, output | Tạo repository, gọi cloud API, khởi chạy script |
| **Plugin frontend** | Catalog widget, log viewer | JavaScript bundle, dependencies, iframe/message handlers | Đọc context trình duyệt, gọi backend, tạo request |
| **Plugin backend** | Scaffolder action, processor | Package, entrypoint, worker code, dependencies | Catalog write, secrets, database, network, cloud APIs |
| **Workflow action** | Build/publish/deploy step | Source/binary/container/action pin | Quyền CI token, artifact registry, cluster |
| **Integration/connector** | Git provider, observability, ticketing | Adapter, cấu hình endpoint, webhook handlers | OAuth scopes, dữ liệu gửi/nhận, thao tác repo |
| **Policy/config bundle** | Admission policies, templates | Quy tắc, import, phiên bản và biến | Nới/thu hẹp quyền và cổng bảo vệ |
| **IaC module/chart** | Database, namespace, network | Plan, scripts/providers, manifests | Tạo/xóa cloud resources và IAM |
| **Runtime extension** | Sidecar, operator/controller | Image, CRDs, deployment config | Cluster read/write, admission/webhook, secrets |

**Thứ cần review không chỉ là tệp được upload.** Một template có thể sinh CI workflow chạy sau này; plugin có thể tải module động; integration có thể được cấp OAuth token khi người dùng nhấn Connect. Phải xem **toàn bộ đường thực thi được cho phép** và các phụ thuộc mà thành phần có thể kéo theo.

## 4. Xác định trust boundary và những nơi quyền bị nâng

Một self-service request có thể đi qua catalog, resolver, scanner, policy engine, runner, plugin host, external API và runtime. Mỗi lớp có quyền khác nhau.

~~~mermaid
flowchart TD
    User["Developer / CI actor"] --> API["IDP API / portal"]
    API --> Catalog["Catalog metadata: discovery only"]
    API --> Resolve["Resolve immutable artifact digest"]
    Resolve --> Verify["Verify signer, provenance, content evidence"]
    Catalog --> Verify
    Verify --> Policy["Context + permission policy"]
    Policy --> Gate{"Admission decision"}
    Gate -- "BLOCK / UNKNOWN" --> Stop["No activation; actionable reason"]
    Gate -- "REVIEW" --> Review["Scoped independent approval"]
    Gate -- "ALLOW" --> Grant["Issue scoped runtime grant"]
    Review --> Grant
    Grant --> Sandbox["Isolated runner / plugin boundary"]
    Sandbox --> Broker["Authorized capability APIs"]
    Broker --> Targets["Git / cloud / catalog / secrets / observability"]
    Sandbox --> Audit["Execution events + resource effects"]
    Policy --> Audit
~~~

### Năm ranh giới đáng kiểm tra

1. **Catalog → artifact bytes:** catalog entry là metadata, không tự chứng minh byte được tải là bản được review.
2. **Artifact → executable runtime:** nội dung được kiểm tra phải đúng nội dung được chạy, không thay tag hoặc lấy module động khác.
3. **User identity → platform authority:** plugin không tự kế thừa toàn bộ quyền của IDP host hoặc tài khoản admin.
4. **Platform → bên thứ ba:** OAuth scopes, webhook, network destinations, dữ liệu và tenant được quản lý.
5. **Approval → execution:** quyền, policy, source revision và plan có thể đổi trước khi runner thực thi.

Việc xác định trust boundary trước giúp trả lời câu hỏi: **quyền nào có thể bị lợi dụng nếu một thành phần đã được ký hợp lệ vẫn cố tình làm điều xấu?**

## 5. Thu thập "admission package" để đánh giá có thể lặp lại

Trước khi kiểm tra và phê duyệt, hệ thống cần một bộ input đủ để mô tả **artifact, người đề nghị và phạm vi chạy**.

| Trường | Mục đích |
| --- | --- |
| `artifactKind`, `artifactId`, `artifactDigest` | Chỉ ra đối tượng cụ thể và loại rủi ro |
| `publisherId` và trust source | Xác minh danh tính phát hành cho đúng scope |
| `sourceRevision`, `buildWorkflow` | Truy vết code và pipeline |
| `sbomRef`, `provenanceRef`, `signatureRef` | Liên kết bằng chứng có thể kiểm chứng |
| `permissionsRequested` | Xác định hành động, resource scope, secret/network/data access |
| `entrypoints` và `executionMode` | Biết chạy hook, same-process, container hay remote service |
| `dependencies`, `dynamicLoaders` | Có tải code khác lúc cài/chạy không |
| `serviceRef`, `owner`, `environment` | Quyết định policy/approval theo context |
| `plannedEffects` | Repositories, network/IAM, resource CREATE/UPDATE/DELETE |
| `currentInstalledDigest` | So sánh permission/content diff khi upgrade |
| `reviewRefs`, `exceptionRefs` | Bằng chứng phê duyệt, scope và expiry |
| `policyVersion`, `evaluatedAt` | Truy lại vì sao được cho phép |
| `operationId` | Trạng thái và audit xuyên các bước |

### Mẫu dữ liệu minh họa

~~~yaml
apiVersion: idp.example.internal/v1
kind: ComponentAdmissionRequest
metadata:
  requestId: req-6150
spec:
  component:
    kind: backend-plugin
    id: observability-linker
    version: "1.4.0"
    sourceId: internal-idp-plugins
    digest: "sha256:REPLACE_WITH_REAL_DIGEST"
  target:
    platformInstance: idp-primary
    environment: production
    team: team-commerce
  execution:
    mode: isolated-worker
    entrypoint: "handler.main"
  requestedPermissions:
    - action: catalog.services.read
      resources: ["team-commerce/*"]
    - action: observability.links.create
      resources: ["team-commerce/*"]
  evidence:
    provenanceRef: "evidence://provenance/plugin-140"
    sbomRef: "evidence://sbom/plugin-140"
    signatureRef: "evidence://signature/plugin-140"
~~~

**Đây là schema tưởng tượng, không phải manifest có thể áp dụng trực tiếp.** Digest và URIs là placeholder. Triển khai thật cần thống nhất định danh resource, quyền xem evidence, hợp đồng wildcard và xác thực identity từ hệ thống tin cậy, không từ lời tự khai.

## 6. Khóa đúng nội dung trước khi kiểm tra

Một lỗi nghiêm trọng là kiểm tra `plugin:stable` rồi đến giờ cài lại resolve `stable` thành digest khác.

### Chu trình nên có

1. **Resolve** tên/tag/version thành immutable content digest.
2. **Fetch** đúng artifact dưới dạng có thể xác thực.
3. **Verify** digest byte thực, signature và provenance theo trust policy.
4. **Inspect** source/binary/package/dependencies cho **digest đó**.
5. **Assess** permission manifest và content/behavior cùng digest.
6. **Record** decision, digest, policy version, evidence IDs và thời hạn.
7. **Execute** bằng pinned digest, verify lại tại điểm tải/chạy.
8. **Revalidate** policy/quyền/revocation phù hợp, đặc biệt sau approval kéo dài.

**Digest chỉ xác nhận tính toàn vẹn nội dung.** Để biết artifact được phép, phải xác minh publisher identity, build origin và mức rủi ro theo context. Để biết mã đang chạy có phù hợp, phải có runtime controls.

### Không lấy "signed" làm ngoại lệ cho content scan

Signature có thể hợp lệ ngay cả khi release chứa dependency có CVE, script thực thi lệnh ngoài dự kiến hoặc code cố ý đòi quyền rộng. Đánh giá integrity và content phải độc lập.

## 7. Kiểm tra archive/package trước khi giải nén hoặc nạp module

Nhiều template/plugin được phát hành ở dạng ZIP, tar, OCI artifact hoặc package archive. Chính **bước đọc và giải nén** cũng là bề mặt tấn công.

### Các câu hỏi an toàn khi xử lý package

- Có giới hạn kích thước nén/giải nén, số file và độ sâu thư mục không?
- Có ngăn **path traversal** khi archive chứa tên file thoát khỏi thư mục đích không?
- Symlink/hardlink có thể trỏ tới file đặc quyền bên ngoài sandbox không?
- Có kiểm soát absolute path, thiết bị đặc biệt, file permissions và executable bits?
- Có cấm tự động chạy `preinstall`/`postinstall` scripts ngoài hợp đồng không?
- Có xác định rõ entrypoint và module load paths?
- Có kiểm tra checksum sau lưu trữ/cache/di chuyển không?
- Có quét các gói/binary lồng bên trong và các file thực sự chạy không?
- Nội dung có chứa token/private key hoặc build secrets không?
- Metadata như name/version/publisher có bị tin trực tiếp để quyết định quyền không?

### Path traversal là rủi ro thực của template package

Một archive có entry `../../runner-config/credentials`, nếu được extract thiếu kiểm soát, có thể ghi file ngoài thư mục dự kiến. Không chỉ validate chuỗi `".."` đơn giản: cần kiểm tra **đường dẫn đích chuẩn hóa cuối cùng**, symlink traversal và cách filesystem hoạt động. Dùng thư viện extract an toàn, thư mục tạm cô lập, giới hạn tài nguyên và không chạy archive dưới quyền admin nếu không cần.

### Static source không có nghĩa vô hại

Một template chỉ sinh file có thể đưa vào repo một workflow CI với `permissions: write-all`; khi pipeline chạy ở lần commit sau, nó có quyền lớn. Review **nội dung sinh ra và nơi nó sẽ thực thi**, không chỉ hook tức thời.

## 8. Phân tích nội dung theo bề mặt: source, dependency, config và executable code

Không có một scanner duy nhất xác minh toàn bộ nội dung. Một bộ kiểm tra nhiều lớp nên được chọn theo loại thành phần.

| Lớp | Kiểm tra gợi ý | Rủi ro cần tránh |
| --- | --- | --- |
| Source | SAST, code review, patterns nguy hiểm | Injection, file/network access sai |
| Credentials | Secret scanning, build-output scan | Token/private key bị lộ |
| Dependencies | SCA, lockfile, package source | CVE, dependency confusion, install scripts |
| IaC/CI | Policy-as-code, action/workflow permission lint | IAM, network, deploy quyền quá rộng |
| Container/package | Final artifact scan, SBOM | OS packages, binary, transitive deps |
| Provenance | Source/build identity, subject digest | Build từ nguồn/runner không được phép |
| Plugin API calls | Capability usage mapping, API access review | Gọi API ngoài permission declaration |
| Frontend | CSP/origin, injected scripts, sensitive DOM/API | Session/data exposure |
| Integration | Endpoint/OAuth scope, webhook semantics | SSRF, over-scoping, replay |
| Runtime behavior | Sandbox tests, egress/file/API observation | Hidden side effects và delayed execution |

### Phân biệt scanner finding và policy decision

- Scanner báo **tín hiệu** cùng confidence, rule và subject.
- Reviewer/policy engine xét **rủi ro theo ngữ cảnh**.
- Admission quyết định **có được cài/chạy trong scope này không**.
- Runtime broker **cưỡng chế quyền thực**, kể cả khi scanner không phát hiện vấn đề.

SAST có false positives và false negatives; quét sạch không bảo đảm mã không độc hại. Ngược lại, finding không phải lúc nào cũng đủ để kết luận exploit được. Cần quy trình triage có evidence, không chỉ đếm cảnh báo.

## 9. Nội dung tải động và dependencies phát sinh khi chạy

Plugin có thể đã được ký và quét, nhưng trong `init()` lại gọi remote endpoint để tải module mới; template hook có thể dùng `curl`, package manager hoặc dynamic import ngoài nguồn đã cho phép.

### Rủi ro

- Artifact runtime khác artifact được review.
- Remote module thay đổi theo thời gian mà không đổi version plugin.
- Package install scripts có thể chạy trong runner trước khi công cụ quét hoàn tất.
- Update script tải từ CDN có thể bị thay hoặc trỏ nhầm.
- Dynamic code có thể dùng chính quyền của plugin host.

### Phương án kiểm soát

1. Liệt kê **dynamic dependencies** và lý do cần.
2. Tải từ **nguồn được phép** với immutable reference/digest và integrity check.
3. Nếu phải resolve lúc runtime, yêu cầu verifier policy trên **mỗi gói được nạp**.
4. Giới hạn network egress và runtime code loading theo sandbox policy.
5. Tách bước fetch/verify khỏi bước execute; kiểm tra byte ngay trước nạp.
6. Lưu dependency/module digest vào execution record.
7. Với code không thể xác minh, chặn hoặc đưa vào sandbox thẩm định có phạm vi hạn chế.
8. Không coi giao thức HTTPS là bằng chứng source/publisher an toàn.

**Anti-pattern:** "Template của team platform đã ký nên mọi script nó tải từ Internet cũng trusted." Quan hệ tin cậy không lan truyền tự động qua mọi dependency.

## 10. Template: xem từng action là một yêu cầu quyền

Một service template có thể khai báo các bước như tạo repo, cài dependency, sinh CI, cấp DB và chạy post-create hook. Quy trình xác minh nên mô tả **action-level permissions** thay vì chỉ "template có được chạy hay không".

### Mẫu đánh giá hành động

| Action | Quyền cần thiết | Side effect | Guardrail |
| --- | --- | --- | --- |
| Render file skeleton | Đọc bundle, ghi thư mục tạm | File mới | Safe paths, escaping, size limits |
| Create repository | Gọi Git provider trên scope team | Repository mới | Owner, namespace, idempotency |
| Register service | Catalog create/update trên service mới | Metadata | Canonical ID, authorization |
| Provision database | IDP capability API trong environment | Cloud resource, chi phí | Plan, quota, policy, approval |
| Push initial commit | Git write trên repo mới | Source history | Scoped token, audit |
| Enable CI | Thiết lập workflow | Khả năng dùng runner/token | CI permission policy |
| Post-create hook | Thực thi code tùy ý nếu không hạn chế | Không giới hạn nếu runner quá quyền | Allowlisted action, sandbox, egress |
| Send notification | Tạo ticket/webhook | Dữ liệu rời platform | Data handling, destination allowlist |

### Hạn chế ambient authority

Runner không nên có một token admin có thể tạo repo mọi tổ chức, đọc secret toàn bộ và sửa production; sau đó chỉ "hy vọng" template dùng đúng action đã khai báo. Nên dùng **capability-scoped credentials** hoặc broker kiểm soát từng lời gọi, theo operation, target và thời hạn.

### Cố gắng giảm arbitrary shell

Thay vì nhận `command: <string>` do template/field tùy ý cung cấp, IDP có thể cung cấp các actions được định nghĩa bằng schema như `createRepository`, `registerService`, `requestDatabase`. Nếu cần chạy script, phải có sandbox, provenance của script, giới hạn tài nguyên và đường review phù hợp.

## 11. Kiểm tra template output, không chỉ template bundle

Template phát hành hợp lệ nhưng có thể sinh ra repository với image tag mutable, workflow action không pin, token quá rộng hoặc IaC network policy sai.

### Pipeline thử template

1. Chọn **test fixtures** cho những profile/environment được hỗ trợ.
2. Render template trong sandbox bằng input hợp lệ và input biên.
3. Kiểm tra file paths, placeholder rendering và bí mật không bị nhúng.
4. Chạy source lint/SAST/SCA/CI/IaC policy trên repo sinh ra.
5. Đánh giá quyền của CI job, dependency registry và cloud manifests.
6. Kiểm tra output có khả năng build/test và đáp ứng service catalog contract.
7. Xem **side effects** của scaffolder (repo/API/resource được tạo) trên môi trường thử.
8. Lưu template digest, test inputs đã lọc, generated commit và results.
9. Khi template version thay đổi, dùng regression tests so sánh output.
10. Sau khi template được dùng thật, giữ lineage **template digest → generated service**.

**Không nhầm SBOM của template bundle với SBOM của image mà service mới build sau này.** Mỗi artifact mới có byte và bằng chứng riêng.

### Injection qua giá trị do developer nhập

Tên service, description, environment variable và option strings có thể đi vào shell, YAML, template expressions hoặc URL. Validate schema, encode/escape theo ngữ cảnh và dùng SDK gọi API có cấu trúc. Không ghép chuỗi lệnh shell với input không tin cậy.

## 12. Plugin frontend và backend cần hai cách nhìn quyền khác nhau

### Frontend plugin

Một plugin chạy trong browser có thể:

- Gọi API bằng danh tính phiên người dùng.
- Đọc những phần DOM/context nếu chia sẻ origin.
- Nhúng iframe, tạo message handlers và dùng browser storage.
- Tải external JavaScript, CSS, ảnh hoặc gọi network.

Cần xét **origin isolation, CSP, dữ liệu truyền qua postMessage, token handling** và quyền của backend API. Một iframe sandbox có thể giảm bề mặt nhưng không tự bảo đảm cô lập nếu cấu hình origin/capabilities không phù hợp.

### Backend plugin

Một backend plugin có thể:

- Chạy cùng process với core IDP và dùng các singleton services.
- Đăng ký HTTP routes, processors, catalog ingestion hoặc scaffolder actions.
- Nhận token tới Git, cloud, Kubernetes, secret manager và observability.
- Gửi network requests hoặc xử lý job nền dù developer không đang dùng portal.

Nếu plugin chạy **cùng process và có quyền truy cập trực tiếp bộ nhớ/credential của host**, manifest yêu cầu quyền chỉ là chính sách xã hội, không phải ranh giới thực thi đáng tin. Đối với mã có độ tin cậy thấp hơn core, cân nhắc **isolated service/process/container**, token scoped và API broker; cần đánh giá khả năng plugin thoát sandbox.

### Không dùng một "mức trusted" chung

Plugin chỉ đọc service metadata khác hoàn toàn plugin quản lý secrets hoặc triển khai production. Mức kiểm tra và mô hình isolation nên tỷ lệ với **effective privilege và dữ liệu truy cập**, không chỉ label "plugin".

## 13. Permission manifest: hợp đồng yêu cầu quyền có cấu trúc

Một permission manifest tốt mô tả **action, resource, điều kiện, dữ liệu, network, execution mode và lifecycle**.

~~~yaml
# Schema ví dụ để thảo luận, KHÔNG phải chuẩn có thể chạy.
apiVersion: idp.example.internal/v1
kind: ComponentPermissions
component:
  id: observability-linker
  version: "1.4.0"
requested:
  actions:
    - name: catalog.services.read
      resourceSelector:
        team: team-commerce
    - name: operations.read
      resourceSelector:
        environments: [dev, staging]
    - name: observability.links.create
      resourceSelector:
        teams: [team-commerce]
  data:
    classifications: [internal]
    allowedPurposes: [diagnostics]
    exportAllowed: false
  secrets:
    directRead: false
  network:
    outboundHosts:
      - observability-api.example.internal
    inboundWebhooks: false
  execution:
    mode: isolated-worker
    maxRunSeconds: 30
    maxConcurrentRuns: 5
  lifecycle:
    validFor: one-operation
    requireReauthorizationOnPrivilegeChange: true
~~~

**Tên quyền, selectors, resource ID và policy đều là minh họa**. Một hệ thống thật phải định nghĩa:

- Cách so khớp `resourceSelector`, wildcard và inheritance.
- Permission nào có tác dụng tại API/gateway, permission nào thuộc container/network.
- Quyền có áp dụng theo người gọi (**on behalf of user**) hay theo service identity.
- Cách kiểm tra cross-tenant và ownership.
- Hành vi khi data classification/owner đổi.
- Scope/time-to-live và cách revoke.
- Cách nâng phiên bản manifest và kiểm tra compatibility.

### Khai báo chưa phải thực thi

Một plugin tự công bố `secrets.directRead: false` không chứng minh nó không thể đọc secret nếu host cung cấp token admin. **Permission enforcement phải ở điểm truy cập tài nguyên thật**: capability API, authorization service, secret broker, network policy và runtime identity.

## 14. Quyền hiệu lực là giao của nhiều giới hạn

Giả sử plugin xin đọc catalog mọi service; platform chỉ cho team commerce, người dùng chỉ được xem staging và operation chỉ cần một service. Effective permission nên hẹp hơn từng yêu cầu đơn lẻ.

Có thể mô hình hóa ở mức khái niệm:

\[
P_{\mathrm{effective}} =
P_{\mathrm{requested}}
\cap P_{\mathrm{componentPolicy}}
\cap P_{\mathrm{actor}}
\cap P_{\mathrm{target}}
\cap P_{\mathrm{environment}}
\cap P_{\mathrm{runtime}}
\]

Đây là **mô hình tư duy**, không phải biểu thức có thể áp trực tiếp cho mọi hệ thống IAM. Các điều kiện như thời gian, purpose, resource relationships hoặc deny rules cần được xét rõ và có thể không thể biểu diễn chỉ bằng giao các tập đơn giản.

### Quy trình tính quyền

1. Xác thực người gọi hoặc workload identity.
2. Xác minh artifact/manifest identity và quyền yêu cầu.
3. Tìm owner/tenant/service/resource/environment từ nguồn backend tin cậy.
4. Áp dụng **explicit deny** và policy môi trường.
5. Xác định action tối thiểu cần cho operation.
6. Ràng buộc resource IDs, scope và expiry vào execution grant.
7. Cấp token ngắn hạn hoặc sử dụng broker, không gửi super-admin token.
8. Kiểm tra lại quyền tại **mỗi thao tác nhạy cảm** và khi context thay đổi.
9. Ghi audit actor, component digest, action, target và kết quả.
10. Thu hồi grant khi operation kết thúc/hủy hoặc policy revoke.

**Không được suy rằng người sử dụng plugin có quyền rộng thì plugin cũng được phép thực hiện mọi hành động của người đó.** Plugin chỉ được làm những gì cả người dùng **và** chính sách component cho phép, theo mục đích đã công bố.

## 15. Confused deputy: khi platform làm thay việc không được phép

*Confused deputy* xảy ra khi một component có quyền cao bị lợi dụng để thực hiện hành động cho caller không có quyền tương ứng.

### Ví dụ

Một backend plugin có quyền `git.repositories.write-all`. Endpoint của nó nhận `repositoryId` từ query string và gọi Git provider bằng token admin. Developer chỉ có quyền với `team-commerce/orders-api` nhưng gửi ID của một repository khác; plugin có thể sửa dữ liệu ngoài phạm vi.

### Kiểm soát

- Không tin target/resourceRef chỉ vì nó có trong request.
- Authorization phải xét **caller + component + action + resource + environment**.
- Sử dụng broker với token bị giới hạn theo resource; không dùng admin token rộng.
- Nếu plugin chạy thay user, **ràng buộc delegated identity** và scope rõ.
- Cấm một plugin tự gọi privileged backend route khác ngoài contract.
- Không cho client tự khai `actingAs=platform-admin` hoặc thay tenant trong header không xác thực.
- Có integration tests cho cross-tenant/owner và IDOR.
- Ghi audit danh tính caller và thành phần thực thi, tránh mọi hành động hiện như "system".

### Đường kiểm tra

Một câu hỏi review hữu ích: **"Nếu tác giả plugin chủ động thay một dòng code để truy cập service của team khác, cơ chế kỹ thuật nào ngăn được?"** Nếu câu trả lời chỉ là "chúng tôi đã review source", boundary chưa đủ mạnh.

## 16. So sánh quyền khi nâng cấp: không auto-grant theo chữ ký cũ

Phiên bản `1.3.0` chỉ đọc service metadata. Bản `1.4.0` thêm `operations.write`, `secrets.read` hoặc outbound host mới. Publisher và chữ ký có thể vẫn hợp lệ, nhưng **risk profile thay đổi**.

### Permission delta cần hiện rõ

| Nhóm | Đang được cấp | Bản mới yêu cầu | Kết quả nên làm |
| --- | --- | --- | --- |
| Catalog | Read team-commerce | Read team-commerce | Giữ, kiểm tra tương thích |
| Operations | Read staging | Read + write staging | Review nhu cầu ghi |
| Secrets | None | Read secrets scoped to services | Review rủi ro cao, ưu tiên broker |
| Network | Internal observability API | Thêm external host | Review data egress |
| Runtime | Isolated worker | Same-process plugin | Review lại trust boundary |
| Tenancy | Team commerce | All teams | BLOCK/REVIEW theo policy |

**Không chỉ diff chuỗi manifest.** Quyền có thể mở rộng do thay đổi semantics của wildcard, policy inheritance hoặc runtime mode dù manifest trông gần giống.

### Hợp đồng upgrade

1. Verify digest/signature/provenance mới.
2. Chạy kiểm tra nội dung/behavior cho bản mới.
3. Tính **effective permissions trước/sau** trên context thực.
4. Nêu **privilege delta, data flow và blast radius**.
5. Bắt review nếu vượt ngưỡng.
6. Không cấp quyền mới khi bản upgrade chỉ được "approve code" nhưng chưa approve privileges.
7. Canary/rollback về bản còn được policy tin cậy.
8. Giữ lịch sử và token rotation khi quyền bị thay đổi.

**Publisher hợp lệ không được toàn quyền nâng privilege của code đã cài.**

## 17. Integration: quyền không chỉ nằm ở manifest plugin

Một connector tới Git provider, ticketing hoặc observability có thêm ranh giới bên thứ ba:

- OAuth client/application identity và tenant/installation.
- Consent scopes: read vs write, repository/project selection, organization-wide quyền.
- Refresh tokens hoặc installation credentials và lifetime.
- Webhook subscriptions, signing secrets và callback endpoints.
- Outbound network/API destinations và dữ liệu bị gửi.
- Rate limits, retries và idempotency của các thao tác bên ngoài.
- Quyền xem/sửa configuration của connector trong IDP.
- Ngắt kết nối/offboarding, revoke và xóa data theo chính sách.

### Ví dụ: plugin đăng comment PR

Một integration chỉ cần thêm comment trạng thái preview vào repository `orders-api`. Không cần mặc định cấp quyền **admin mọi repository**, đọc secret hoặc sửa branch protection. Nếu nhà cung cấp không hỗ trợ scope rất hẹp, cần đánh giá **rủi ro còn lại**, cơ chế isolation, approval hoặc chọn tích hợp khác.

### Xác minh endpoint trước khi trao token

Không cho developer nhập bất kỳ URL nào để backend IDP có quyền cao tự gọi. Cần kiểm soát scheme/host, redirects, DNS và network policy theo threat model để giảm SSRF, egress trái phép và credential leakage. Không thể chỉ kiểm tra URL bắt đầu bằng `https://` rồi coi an toàn.

## 18. Webhook, callback và các quyền được cấp gián tiếp

Integration có thể nhận event `APPROVED` từ provider và dùng nó để kích hoạt deploy. Đây là một đường **external input → privileged action**, nên cần xác minh đa lớp.

~~~mermaid
sequenceDiagram
    participant Ext as External Provider
    participant GW as Webhook Gateway
    participant Policy as IDP Authorization
    participant WF as Workflow
    Ext->>GW: Event + signature + id
    GW->>GW: Verify sender, integrity, freshness
    GW->>Policy: Check tenant, resource, reviewer, revision
    Policy-->>GW: ALLOW / DENY / REVIEW
    GW->>WF: Enqueue idempotent operation on ALLOW
    WF-->>GW: Operation ID
    GW-->>Ext: Delivery acknowledgment
~~~

### Bằng chứng cần có

- Event đúng loại và đúng integration installation.
- Chữ ký/HMAC/mTLS hoặc cơ chế xác thực provider hỗ trợ, không tin header tự khai.
- Timestamp, nonce hoặc event ID chống replay và xử lý giao trùng.
- Repository/tenant/service/resource thuộc phạm vi connector.
- Reviewer/actor có quyền phê duyệt **chính revision/plan đang xử lý**.
- Backend revalidate policy trước apply; event không tự tạo quyền.
- Audit và error codes khi thiếu thông tin.

Ngay cả event được ký hợp lệ cũng có thể đến từ **tenant khác** hoặc liên quan một PR đã đổi code. Xác minh integrity chỉ là điều kiện đầu.

## 19. Kiểm soát data access: quyền đọc cũng có thể rất nguy hiểm

Một plugin "read-only" vẫn có thể đọc dữ liệu nhạy cảm rồi gửi ra ngoài. Vì vậy risk tier không thể dựa hoàn toàn vào **read vs write**.

### Mô hình xem quyền dữ liệu

| Khía cạnh | Câu hỏi |
| --- | --- |
| **Classification** | Public, internal, confidential, restricted theo policy nội bộ? |
| **Purpose** | Cần dữ liệu để hiển thị diagnostic hay để training/export? |
| **Scope** | Một service, một team, một environment hay toàn bộ platform? |
| **Fields** | Cần metadata/timestamp hay raw logs chứa payload/secret? |
| **Destination** | Lưu ở IDP hay gửi sang vendor/tenant khác? |
| **Retention** | Dữ liệu được giữ bao lâu và có thể xóa không? |
| **Consent/approval** | Ai có quyền chấp thuận luồng dữ liệu? |
| **Audit** | Có thể tra ai đã truy cập, export hoặc thay scope không? |

### Cấp đường dẫn thay vì raw secret

Plugin tạo link đến observability không cần tự đọc token của mọi service. Có thể gọi **observability link broker** trả một deep link giới hạn service/time window/quyền người xem. Với database connection, dùng **secret reference hoặc workload identity** thay vì đưa plaintext credential vào plugin.

**Dữ liệu bên thứ ba không tự động trở thành đáng tin chỉ vì vendor được phê duyệt làm nhà cung cấp.** Phải kiểm tra phạm vi truyền dữ liệu và quyền hiệu lực.

## 20. Sandbox kiểm thử: quan sát hành vi trước khi cho chạy thật

**Behavioral verification** có thể chạy artifact trong môi trường kiểm soát để quan sát lệnh, network, filesystem, API calls, dependency fetch và resource effects.

### Một sandbox hữu ích nên có

- Filesystem/namespace tạm, không mount source/secret production.
- Process/container isolation phù hợp loại mã.
- Workload identity riêng với quyền tối thiểu và thời hạn ngắn.
- Network egress mặc định giới hạn; mock API endpoints cho các dịch vụ nhạy cảm.
- CPU/memory/timeout/process count quotas.
- Ghi lại command/API/network/file events cần cho policy.
- Input fixtures và những tình huống lỗi/khởi động lại.
- Cleanup kiểm chứng được; không để resource/credential tồn dư.
- Khả năng chạy cùng digest đã verify, tránh scan một bản chạy bản khác.
- Phân quyền đọc telemetry sandbox và lọc dữ liệu nhạy cảm.

### Kiểm tra theo hành vi kỳ vọng

| Tác vụ được công bố | Test trong sandbox | Dấu hiệu đáng nghi |
| --- | --- | --- |
| Tạo link logs | Cho context service giả | Thử đọc secret manager, kết nối host lạ |
| Sinh repo | Tạo repository mock | Ghi file ngoài workspace, tải script chưa pin |
| Đồng bộ ticket | Mock ticket API | Export toàn bộ catalog hoặc tenant khác |
| Build template | Chạy fixture staging | Thay CI quyền ghi production, ghép shell |
| Cấp DB profile dev | Mock provisioning API | Yêu cầu admin IAM/network public ngoài plan |

**Sandbox không chứng minh mã vô hại.** Logic độc hại có thể chờ điều kiện chỉ xảy ra production, kiểm tra môi trường test hoặc kích hoạt sau một thời gian. Do đó sandbox bổ sung cho source review, provenance, runtime isolation và authorization, không thay thế chúng.

## 21. Sandbox có giới hạn: tách độ tin cậy của OS khỏi quyền ứng dụng

Container cô lập process/filesystem theo cấu hình nhưng không tự là security boundary tuyệt đối cho code độc hại. Iframe hạn chế một số browser capabilities nhưng không thay backend auth. VM/microVM có thể cho isolation mạnh hơn với chi phí cao hơn, tùy threat model.

| Chọn mô hình | Phù hợp khi | Cần chú ý |
| --- | --- | --- |
| **Same-process** | Code được quản lý như core, tin cậy cao | Có thể chia sẻ memory/credentials/permissions |
| **Isolated process/container** | Plugin tác vụ thông thường, có API boundary | Token scope, host mounts, kernel/isolation, egress |
| **Ephemeral job runner** | Scaffolder hooks, build/test tasks | Cleanup, input tampering, job identity |
| **VM/microVM sandbox** | Chạy mã có mức tin cậy thấp hơn trong phạm vi cho phép | Cost, boot time, host integration |
| **Remote service** | Vendor plugin/integration có API boundary | Network/auth/data egress và SLA |
| **Browser iframe/origin isolation** | Extension UI được tách origin | PostMessage, CSP, storage và session boundary |

**Chọn sandbox theo rủi ro, rồi chứng minh hiệu lực.** Không dùng `sandboxed=true` trong manifest như một "hộ chiếu" mà thiếu kiểm tra cấu hình thật.

### Nguyên tắc đặc biệt cho runner có đặc quyền

Nếu runner được phép tạo repo và cloud resource, hãy tách **render/validate code không tin cậy** khỏi **thao tác privileged API**. Bước privileged chỉ nhận kết quả có cấu trúc đã được kiểm tra/ủy quyền, không chạy shell tùy ý của template với admin token.

## 22. Policy gate phải kết hợp kết quả nội dung với quyền hiệu lực

Một số hệ thống lưu `scanPassed: true` và `approved: true`, rồi suy ra plugin có thể chạy trong mọi môi trường. Điều này bỏ qua khác biệt giữa **content check, identity trust, runtime permissions và context**.

Một admission policy nên xét:

~~~text
decision = evaluate(
    artifact_identity_and_integrity,
    source_and_build_provenance,
    content_and_dependency_findings,
    permission_request_and_effective_scopes,
    execution_mode_and_runtime_controls,
    actor_target_environment_and_data_class,
    existing_installation_and_permission_delta,
    approvals_and_exceptions,
    current_revocation_and_policy_version
)
~~~

Đây là **pseudocode khái niệm**, không phải hàm của một sản phẩm cụ thể.

### Năm kết luận hữu ích

| Decision | Ý nghĩa | Hành động |
| --- | --- | --- |
| `ALLOW` | Đủ bằng chứng cho **scope và version cụ thể** | Có thể chuẩn bị execution grant; còn runtime checks |
| `DENY` | Vi phạm một điều kiện bắt buộc | Không cài/chạy, trả rule và remediation |
| `REVIEW_REQUIRED` | Rủi ro cần thẩm định có thẩm quyền | Chờ approval, không kích hoạt |
| `UNKNOWN` | Evidence không đầy đủ hoặc chưa có kết luận | Không gán PASS; hướng bổ sung/xác minh |
| `VERIFICATION_UNAVAILABLE` | Tool/trust service lỗi hoặc quá hạn | Retry/fail-safe theo mức rủi ro; audit |

**ALLOW không có nghĩa "được làm mọi thứ".** Decision nên trả **granted scopes, constraints, expiry và rule version**; backend tiếp tục kiểm tra tại điểm sử dụng.

### Tránh "fail open" vô tình

Nếu scanner, provenance verifier hoặc permission broker mất kết nối khi yêu cầu cài **backend plugin có quyền production**, đừng chuyển trạng thái timeout thành ALLOW. Có thể cho user xem status cũ, gửi review hoặc tiếp tục những hành động đọc không nhạy cảm, nhưng phải phân biệt **không xác minh được** với **đã xác nhận không an toàn**.

## 23. Risk tier quyết định độ sâu kiểm tra, không dựa vào nhãn thành phần

Mức rủi ro được tính từ **nội dung, quyền, dữ liệu, môi trường và blast radius**.

| Tình huống | Tín hiệu rủi ro | Kiểm soát phù hợp |
| --- | --- | --- |
| Template README tĩnh | Không hook, không quyền privileged | Pin digest, kiểm tra nội dung/license cơ bản |
| Template tạo repo CI | Có thể phát tán workflows và dependencies | Scan output, review CI permission, provenance |
| Plugin frontend đọc catalog | Chạy browser, có context của người dùng | CSP/origin, backend auth, package verification |
| Backend plugin tạo link log | Đọc operation metadata và kết nối observability | Scope team, sandbox, network broker |
| Integration cập nhật repository | Quyền ghi code/PR | OAuth scope, repo binding, approval |
| Plugin đọc secret | Có thể tiết lộ credential | Cân nhắc từ chối direct read, broker và review đặc biệt |
| Controller tạo IAM production | Thay quyền trên diện rộng | Isolation mạnh, approval, audit, fail-safe |
| Template cleanup production resource | Có thể xóa dữ liệu | Plan/diff, backup/retention policy, review |

### Những tín hiệu không nên bị đánh giá thấp

- **Read-only** vẫn có thể là data exfiltration.
- **Internal publisher** vẫn có thể bị compromise.
- **Dev environment** vẫn có token/metadata thật hoặc kết nối production nếu network không cô lập.
- **Limited time** không tự giảm khả năng gây hại ngay lập tức.
- **Đã scan không có CVE** không loại bỏ logic bất thường.
- **Container isolation** không có ý nghĩa nếu mount secret hoặc host socket quyền cao.

Độ sâu review cần **tương xứng với effective authority**. Không nên có một bảng "all templates = low risk" áp dụng mọi hook và side effect.

## 24. Quy trình phê duyệt: từ proposal đến activation

Một cách triển khai rõ ràng là định nghĩa vòng đời cài/thực thi tách khỏi vòng đời release artifact.

~~~mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> RESOLVING
    RESOLVING --> VERIFYING
    VERIFYING --> BLOCKED: evidence/policy violation
    VERIFYING --> REVIEW_REQUIRED: high risk or change
    VERIFYING --> APPROVED: all required checks pass
    REVIEW_REQUIRED --> APPROVED: scoped authorization
    REVIEW_REQUIRED --> REJECTED: review denied
    APPROVED --> INSTALLING: revalidate and grant
    INSTALLING --> INSTALLED: deployment completed
    INSTALLED --> ACTIVATING: runtime checks
    ACTIVATING --> ACTIVE: health and policy satisfied
    ACTIVATING --> FAILED: execution problem
    ACTIVE --> SUSPENDED: risk or policy change
    SUSPENDED --> ACTIVE: verified remediation
    SUSPENDED --> REVOKED: confirmed compromise
    BLOCKED --> [*]
    REJECTED --> [*]
    FAILED --> [*]
    REVOKED --> [*]
~~~

### Các mốc có ngữ nghĩa riêng

- `PROPOSED`: mới có ý định, không có quyền mới được cấp.
- `VERIFYING`: kiểm tra byte, signer, provenance, content, effective permissions.
- `APPROVED`: đủ điều kiện cho **digest và scope được duyệt**, chưa chắc đã cài.
- `INSTALLED`: package đã được triển khai, chưa chứng minh hoạt động/health.
- `ACTIVE`: runtime đạt hợp đồng khởi chạy và policy hiện hành.
- `SUSPENDED`: hạn chế kích hoạt/thao tác theo sự cố hoặc policy, chưa nhất thiết xóa binary.
- `REVOKED`: không còn được phép dùng mới; phiên bản đã chạy cần containment riêng.

**Không gắn "success" cho mọi mốc.** Approval thành công không đồng nghĩa runtime đã active; cài đặt thành công không có nghĩa plugin đang không gây rủi ro.

## 25. Approval phải nói rõ cái gì, ở đâu, trong bao lâu

Một nút "Approve" chung chung làm reviewer dễ cấp quyền vượt ý định.

### Hồ sơ review nên có

| Trường | Nội dung cần đọc |
| --- | --- |
| **Artifact identity** | ID, version, immutable digest, publisher |
| **Evidence** | Scan, provenance, signature và các phát hiện chưa rõ |
| **Permissions requested** | Actions, resource selectors, secrets, network, data |
| **Effective permissions** | Quyền sau khi áp dụng policy/actor/environment |
| **Permission delta** | Khác với phiên bản đang chạy |
| **Environment/team** | Phạm vi cài và người sử dụng |
| **Planned effects** | Tài nguyên tạo/sửa/xóa, data flows, chi phí nếu có |
| **Runtime controls** | Isolation, token expiry, quotas, network |
| **Owner/support** | Đội chịu trách nhiệm cập nhật, tắt và xử lý lỗi |
| **Approval scope** | Digest, environment, permission set, expiry |
| **Alternatives** | Có thể giảm quyền hoặc dùng broker/hook an toàn hơn không? |

### Gợi ý quy tắc

- **Approval không chuyển sang digest mới** khi update nội dung.
- **Approval không mở rộng từ staging sang production** nếu chưa có policy cho phép.
- **Approval không cấp quyền mới** khi manifest tăng scope.
- Với changes nhạy cảm, cần review độc lập và separation of duties phù hợp.
- Nếu một người đóng nhiều vai trò do quy mô nhóm nhỏ, tăng kiểm soát kỹ thuật/audit tương ứng.
- Lưu reason/evidence và quy trình thu hồi approval khi nguồn hoặc policy đổi.

**Một reviewer không thể chấp thuận việc chưa được mô tả.** Nếu execution plan chỉ nói "run script" nhưng không biết network/filesystem/credential effects, nên yêu cầu làm rõ, sandbox hoặc giảm quyền.

## 26. Preview trước thực thi phải diễn đạt privilege và blast radius

Developer cần thấy không chỉ tên plugin/template mà cả **những hậu quả quan trọng** trước khi xác nhận.

### Preview cài backend plugin minh họa

~~~text
Component: observability-linker
Publisher: corp-observability-team
Version: 1.4.0
Digest: sha256:<verified-digest>
Target: IDP production / team-commerce

Nội dung:
  - Provenance/signature: VERIFIED
  - Dependency findings: 1 warning reviewed
  - Runtime type: isolated-worker

Quyền mới:
  + operations.write trên staging
  + outbound connection tới approved-telemetry.example.internal

Không được cấp:
  - secrets.read-all
  - production IAM admin

Đánh giá: REVIEW_REQUIRED
Lý do: new write capability + new external data destination
Hành động: Giảm quyền hoặc yêu cầu review.
Không có plugin nào được kích hoạt ở bước preview.
~~~

Đây là màn hình **minh họa**, không phải kết quả kiểm tra thật.

### Hiển thị theo mức thành thạo

- Developer: câu ngắn "Plugin cần thêm quyền sửa trạng thái operation và gửi dữ liệu tới một dịch vụ mới".
- Operator: action/resource/environment selectors, signed evidence và detailed diff.
- Security reviewer: provenance chain, threat model, data flows và mitigations.
- CLI/CI: JSON chứa `reasonCodes`, `requiredApprovals`, `permissionsDelta`.
- Catalog: version, owner, allowed scope, status và đường support.

**Không giấu quyền đọc secret, network egress hoặc khả năng xóa tài nguyên trong phần Advanced mặc định bị thu gọn** nếu đó là thông tin quyết định có cài hay không.

## 27. ToC/ToU: quyết định hôm qua không tự còn hiệu lực ở lúc chạy

*Time-of-check/time-of-use (TOCTOU)* có thể xảy ra ở hai lớp:

1. **Content TOCTOU:** tag hoặc artifact bytes thay đổi giữa verify và execute.
2. **Permission/policy TOCTOU:** reviewer approve một quyền hạn, nhưng actor/target/policy/permission manifest thay đổi trước lúc cài.

### Phòng ngừa ở thời điểm activate

~~~text
At proposal:
  resolve digest A
  validate content evidence for A
  compute permission set P under policy v7
  approve (A, P, environment, expiry)

At execution:
  fetch A by immutable reference
  verify bytes/evidence for A
  revalidate current actor + target + policy
  compare effective permission set against approved P
  if mismatched: block or re-review
  issue short-lived scope-specific grant
  execute in enforced runtime boundary
~~~

Quy trình là **pseudocode**, chưa phải implementation.

### Tình huống đặc biệt

- Owner của service đổi team: quyền truy cập phải được tính lại.
- Plugin nâng version: digest thay và có thể xuất hiện quyền mới.
- Policy production thắt chặt: approval cũ không tự bypass.
- Provider endpoint đổi sang tenant khác: integration binding phải revalidate.
- Evidence verifier có revocation mới: không tin cache vô thời hạn.
- Runner resume sau queue dài: phải đánh giá lại điều kiện nhạy cảm trước khi dùng token.

**Không dùng một "approved=true" không có scope/time** làm giấy phép chạy vĩnh viễn.

## 28. Cấp quyền lúc chạy bằng broker hoặc identity scope hẹp

Dùng manifest để review nhưng thực thi bằng **admin token dùng chung** sẽ phá mô hình least privilege.

### Luồng có broker minh họa

~~~mermaid
sequenceDiagram
    participant C as Component Runner
    participant B as Permission Broker
    participant P as Policy Engine
    participant R as Resource API
    C->>B: Request operation-scoped authorization
    B->>P: Check component digest, actor, action, target
    P-->>B: Allow constrained scope or deny
    B-->>C: Scoped short-lived grant
    C->>R: Perform permitted action
    R->>R: Enforce resource authorization
    R-->>C: Result / denial
    B->>P: Record grant and expiry
~~~

### Những thuộc tính grant hữu ích

- Component ID và **artifact digest** đã được duyệt.
- Actor/workload identity và tenant/team.
- Allowed actions/resource selectors.
- Audience của dịch vụ đích.
- TTL/expiry và cơ chế revoke.
- Operation/request ID để đối soát.
- Điều kiện bổ sung: environment, data class, purpose, approval.
- Audit của cấp/tiêu thụ quyền.
- Chống reuse sang service khác hoặc sau khi operation kết thúc.

Nếu underlying API không hỗ trợ scoped identity, có thể dùng **mediating service** thực thi authorization trước khi gọi upstream; nhưng phải kiểm tra broker không trở thành confused deputy mới.

## 29. Enforce tại nhiều điểm, đừng để có đường vòng yếu nhất

Cổng "Install plugin" trên portal không có ý nghĩa nếu developer có thể gọi API hoặc mở PR để nạp trực tiếp artifact không được kiểm chứng.

| Điểm chạm | Kiểm soát cần có |
| --- | --- |
| **Catalog publication** | Publisher/owner, artifact digest và review metadata |
| **Portal preflight** | Preview content/permission risk, thông báo rõ |
| **Platform API** | Identity, policy, content verification và operation tracking |
| **CI/PR checks** | Manifest, dependency, permission diff và evidence |
| **Artifact registry** | Immutable references, namespace ownership và signing |
| **Runner admission** | Reverify digest, context và runtime grant |
| **Plugin host** | Isolation, component API access, permission broker |
| **GitOps/admission** | Chặn artifact/policy không hợp lệ trước reconcile |
| **Integration gateway** | Tenant, OAuth scopes, endpoint và webhook trust |
| **Runtime monitor** | Detect policy violations, privilege misuse, revocation |

**Cùng một policy không nhất thiết chạy cùng một binary ở mọi nơi**, nhưng các kết luận phải cùng ngữ nghĩa. Thao tác từ API/CLI/GitOps không được làm mềm guardrail của portal.

## 30. API-first: preflight và admission là khả năng của nền tảng

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, self-service API cần cho phép automation kiểm tra trước khi cài/chạy, không buộc phải click portal.

### Các endpoint logic có thể có

| Mục đích | API minh họa | Ghi chú |
| --- | --- | --- |
| Discovery | `GET /v1/components` | Lọc theo quyền và trạng thái |
| Component version | `GET /v1/components/{id}/releases` | Digest/owner/permissions/evidence |
| Preflight assessment | `POST /v1/component-assessments` | Có thể xử lý bất đồng bộ |
| Xem assessment | `GET /v1/component-assessments/{id}` | Checks, decision, reason codes |
| Đề nghị review | `POST /v1/component-assessments/{id}/review-requests` | Phân quyền và idempotency |
| Install/enable | `POST /v1/component-installations` | Bắt buộc admission tại backend |
| Operation status | `GET /v1/operations/{id}` | INSTALLING/ACTIVE/FAILED, history |
| Thu hồi/disable | `POST /v1/component-installations/{id}:disable` | Theo policy và audit |

**Đây là các endpoint thiết kế giả định**, không phải API có sẵn. Trên hệ thống thật, cần công bố schema, semantics, auth và tương thích.

### Request assessment minh họa

~~~http
POST /v1/component-assessments
Authorization: Bearer <authorized-workload-token>
Idempotency-Key: plugin-observability-v140-prod
Content-Type: application/json

{
  "component": {
    "kind": "backend-plugin",
    "id": "observability-linker",
    "artifactDigest": "sha256:REPLACE_WITH_REAL_DIGEST"
  },
  "target": {
    "environment": "production",
    "platformInstance": "idp-primary"
  }
}
~~~

### Response mang tính giải thích

~~~json
{
  "assessmentId": "assessment-6150",
  "state": "REVIEW_REQUIRED",
  "artifactDigest": "sha256:REPLACE_WITH_REAL_DIGEST",
  "policy": {"id": "idp-component-admission", "version": "7"},
  "checks": [
    {"code": "SIGNATURE_IDENTITY", "result": "PASS"},
    {"code": "CONTENT_POLICY", "result": "PASS"},
    {"code": "NEW_PERMISSION_SCOPE", "result": "REVIEW_REQUIRED"}
  ],
  "permissionsDelta": {
    "added": ["operations.write:team-commerce/staging"],
    "removed": []
  },
  "requiredApprovals": ["platform-security-review"],
  "nextActions": [
    {"type": "REDUCE_SCOPE", "label": "Giảm quyền yêu cầu"},
    {"type": "REQUEST_REVIEW", "label": "Đề nghị thẩm định"}
  ],
  "installationActivated": false
}
~~~

**Tất cả dữ liệu chỉ là ví dụ**, không phải bằng chứng kiểm định thật. Không được client tự ghi `checks.PASS` rồi dùng làm cơ sở cài; backend phải xác minh và lưu decision.

## 31. Idempotency và async operations cho cài đặt/cấp quyền

Kiểm tra SCA, sandbox hoặc review có thể mất thời gian. Một API đúng cần phân biệt **yêu cầu đã nhận** với **quyền đã được cấp**.

### Trạng thái API đúng ngữ nghĩa

- HTTP `202 Accepted`: đã ghi nhận tác vụ xử lý, chưa duyệt/cài.
- `VERIFYING`: đang thu thập evidence.
- `WAITING_REVIEW`: cần quyết định có thẩm quyền.
- `APPROVED`: có phép cho digest/scope cụ thể.
- `INSTALLING`: đang triển khai thành phần, chưa active.
- `ACTIVE`: runtime/health và policy đạt điều kiện.
- `BLOCKED/REVOKED`: không được thực thi theo scope.
- `FAILED`: workflow lỗi; có thể cần cleanup hoặc restart theo chính sách.

### Retry không được tạo installation/grant trùng

Nếu client timeout sau khi gửi request, nó phải có thể truy lại theo **operationId hoặc idempotency key**, không submit cùng intent thành nhiều installations và token grants. Retry cùng key và payload trong thời hạn phải trả về cùng request/operation theo contract; cùng key nhưng payload khác cần conflict.

Đối với thao tác **enable/disable hoặc grant/revoke**, cần thiết kế idempotency và concurrency từ backend. Disable hai lần không được tạo trạng thái bất thường; enable bản mới phải recheck policy và actual installation state.

## 32. CI/GitOps: manifest thay đổi quyền phải thành diff dễ review

Plugin/integration thường được cài qua manifest lưu trong Git. Một PR thay đổi image digest hoặc permission scope nên được đánh giá như **change request có rủi ro**.

### PR check minh họa

~~~text
Check: idp-component-admission / REVIEW_REQUIRED
Component: observability-linker
Target: IDP production
Current digest: sha256:<old-verified-digest>
Proposed digest: sha256:<new-verified-digest>

Content verification:
  Publisher identity: PASS
  Provenance subject: PASS
  Required dependency checks: PASS

Permission change:
  + operations.write (team-commerce/staging)
  + outbound host approved-telemetry.example.internal

Required:
  - Explain need for write access
  - Confirm data exported to new host
  - Security reviewer approval

No component was activated by this PR check.
Assessment: assessment-6150
~~~

Đây là output giả định; các digest chưa phải chuỗi hợp lệ.

### Phân biệt PR merge và plugin ACTIVE

PR merge thành công chỉ có nghĩa desired config đã được chấp thuận theo Git process. Runtime còn phải resolve exact digest, reverify, cài, cấp grant có hạn, khởi động và kiểm tra health. Nếu admission chặn, system phải phản hồi **deployed version cũ** và **version mới chưa ACTIVE**, không báo thành công giả.

## 33. Bảo vệ secret và credential trong preflight lẫn runtime

Quyền truy cập secret là một trong những điểm làm tăng rủi ro mạnh nhất khi đưa plugin/integration mới vào IDP.

### Quy tắc phòng ngừa

1. Không đưa signing keys, cloud admin token hoặc secret runtime vào bước scan **không tin cậy**.
2. Không chạy untrusted PR/plugin content trong cùng job có token phát hành/deploy production.
3. Dùng **short-lived workload identity**, hạn chế audience, scope và operation.
4. Truy cập secret qua broker hoặc reference có kiểm soát thay vì đưa credential thô.
5. Không in secret trong scanner results, PR comments, logs hoặc support ticket.
6. Chỉ đưa ra quyền secret cụ thể được policy cho phép; deny `secrets.read-all` nếu không có trường hợp hợp lệ đã review.
7. Khi component disabled/revoked, thu hồi grants và quay vòng credential có nguy cơ lộ.
8. Khi plugin kết nối vendor, quản lý token rotation và revoke installation tại provider.
9. Coi build hooks, install scripts và backend plugins là nơi có thể tiêu thụ credential, cần kiểm soát như code.
10. Ghi audit truy cập nhạy cảm mà không lưu giá trị bí mật.

**Token không nằm trong source không có nghĩa code không thể dùng nó.** Một workflow CI có thể cấp token mạnh tại runtime; secret scan sạch không giải quyết mô hình quyền sai.

## 34. Data egress và network policy: đừng chỉ quan tâm quyền API

Plugin có thể không gọi API đặc quyền nhưng vẫn gửi metadata hoặc dữ liệu nội bộ tới host ngoài.

### Mục tiêu kiểm soát

- Mặc định deny egress không cần thiết với backend plugins có rủi ro.
- Cho phép hosts/protocols theo **chức năng và owner**, không dùng wildcard Internet nếu không cần.
- Kiểm tra redirect, DNS resolution và SSRF theo threat model.
- Cách ly nguồn dữ liệu nhạy cảm khỏi runtime không có quyền.
- Nếu cần vendor endpoint, quản lý tenant binding và data processing terms theo chính sách tổ chức.
- Giới hạn outbound request rate, payload, timeout và retry khi có ích.
- Đảm bảo audit hoặc telemetry phù hợp, không log dữ liệu nhạy cảm.
- Khi host/destination thay đổi sau upgrade, **đánh giá lại permission diff**.
- Không coi hostname allowlist là biện pháp duy nhất nếu DNS rebinding/redirect có thể vượt giới hạn.
- Với browser plugin, review CSP, CORS, origin và các quyền trình duyệt thực.

### Mẫu từ chối

> Plugin yêu cầu gửi dữ liệu từ IDP production tới một host chưa được phê duyệt. Chưa có kết nối nào được mở. Hãy giảm egress scope hoặc cung cấp mục đích và phạm vi dữ liệu để được thẩm định.

Thông điệp trả lời rõ *điều bị từ chối và cách sửa*, thay vì chỉ "Network denied".

## 35. Exception có phạm vi, thời hạn và đường kết thúc

Có thể có yêu cầu đặc biệt: một integration cần scope rộng vì API vendor không hỗ trợ hẹp hơn, hoặc một plugin chưa có sandbox tương thích. Cho phép trường hợp này phải là **quyết định rủi ro có thời hạn**, không phải checkbox "Trust anyway".

### Hồ sơ exception minh họa

~~~yaml
# Dữ liệu minh họa; không tự cấp quyền khi copy vào hệ thống thật.
exceptionId: SEC-EX-6150
component:
  id: observability-linker
  digest: "sha256:REPLACE_WITH_REAL_DIGEST"
scope:
  environment: staging
  team: team-commerce
  permittedExtraAction: operations.write
reason: "Legacy API cannot expose required read-only function"
mitigations:
  - "Isolated worker; no secret mount"
  - "Only staging resources via broker"
  - "Weekly audit of write operations"
owner: team-platform
approval:
  reviewerRole: authorized-security-reviewer
  decisionRef: review-6150
validUntil: "2026-12-31T00:00:00Z"
status: APPROVED
~~~

Ngoại lệ phải được **xác minh người duyệt, scope, expiry và reason** từ nguồn tin cậy. Nếu digest đổi, production thay staging hoặc quyền tăng thêm, exception không tự mở rộng.

### Không phải thứ gì cũng có thể được miễn

Một artifact có digest mismatch hoặc nguồn hoàn toàn không kiểm chứng có thể bị chặn theo policy mà không có đường bypass. Với yêu cầu cấp quyền admin production, thay vì exception chung, tổ chức có thể chọn cung cấp **API broker** làm giảm quyền thật.

**Một exception hợp lệ không nên khiến reviewer quên kế hoạch giảm quyền hoặc thời điểm hết hạn**.

## 36. Runtime không dừng kiểm tra sau khi cài thành công

Một plugin được duyệt hôm nay có thể trở nên rủi ro sau khi:
- Signer bị revoke hoặc phát hiện compromise.
- Identity của người dùng/service owner thay đổi.
- Service chuyển từ staging sang production.
- Plugin update hoặc tải dynamic module khác.
- Vendor yêu cầu OAuth scopes bổ sung.
- Cấu hình network/tenant/data classification thay đổi.
- Có advisory nghiêm trọng hoặc hành vi vượt policy được phát hiện.

### Kiểm soát liên tục

| Tầng | Hành động |
| --- | --- |
| **Inventory** | Biết installed digest, version, instance, owner và effective scopes |
| **Runtime identity** | Token/grant có hạn, revoke khi điều kiện thay |
| **API authorization** | Mỗi action kiểm tra target, actor, component |
| **Network** | Egress bị giới hạn và quan sát bất thường |
| **Policy re-evaluation** | Khi trust root/advisory/permission policy thay đổi |
| **Upgrade control** | Không nâng silently khi tăng quyền |
| **Emergency disable** | Có thể chặn tiếp hành động với component bị nghi compromise |
| **Audit/incident** | Truy được actions và downstream effects |

**Không phải mọi thay đổi policy đều buộc dừng một plugin đang chạy ngay**; quyết định phụ thuộc mức nguy cơ, bằng chứng và quy trình. Nhưng hệ thống cần **khả năng thực thi việc dừng/giảm quyền**, không chỉ cập nhật badge trong catalog.

## 37. Quản lý lineage và blast radius sau khi cài

Cần lưu **component digest → nơi đã cài → quyền đã cấp → hành động đã thực hiện → resources bị tác động**.

~~~mermaid
flowchart TD
    Source["Publisher / source revision"] --> Artifact["Component digest"]
    Artifact --> Assessment["Admission assessment + policy"]
    Assessment --> Install["Installed instance / environment"]
    Install --> Grants["Effective grants / scopes"]
    Install --> Exec["Operations / execution attempts"]
    Exec --> Effects["Repositories / resources / external API effects"]
    Grants --> Effects
    Install --> Owner["Owner / on-call / support"]
    Incident["Revocation / threat signal"] --> Impact["Impact query"]
    Artifact --> Impact
    Grants --> Impact
    Effects --> Impact
~~~

### Những gì cần tra được khi xảy ra sự cố

- Plugin nào đang chạy trên các IDP instances nào?
- Template digest nào đã sinh các service nào?
- Integration nào có access token và scope trên repository nào?
- Quyền cao được cấp vào thời điểm nào, cho ai và còn hiệu lực không?
- Component đã gọi những API nhạy cảm nào, tác động tới resource nào?
- Bản nào được cập nhật/rollback, có token còn sót không?
- Ai chịu trách nhiệm liên hệ và remediation trong từng team?

**Disable component không đảo ngược mọi side effect.** Nếu code đã gửi dữ liệu hoặc đổi quyền IAM, cần điều tra, rotate credentials và khôi phục resources riêng.

## 38. Thu hồi và ứng phó khi phát hiện component nguy hiểm

Giả sử plugin đang chạy được phát hiện gửi request tới host không được phê duyệt và đọc dữ liệu ngoài phạm vi. Một runbook nên hướng dẫn:

1. **Containment:** đình chỉ activation mới, chặn egress/grants theo quyền incident.
2. **Preserve evidence:** lưu digest, attestation, approval, runtime logs và thời điểm.
3. **Scope impact:** tìm installed instances, resource accesses, tokens, outbound destinations.
4. **Revoke/rotate:** thu hồi credential/broker grants/connector OAuth tokens nếu cần.
5. **Assess data/resources:** kiểm tra exfiltration, cấu hình bị đổi hoặc tài nguyên tạo/xóa.
6. **Remediate:** sửa/rebuild component, tạo digest và evidence mới.
7. **Re-review:** content, permissions, sandbox và policy với reviewer phù hợp.
8. **Controlled rollout:** có canary, health và monitoring.
9. **Verify restoration:** actual running digest, grants và resource state sau thay đổi.
10. **Retrospective:** policy/test nào bỏ sót hành vi, cải thiện golden path và docs.

### Rollback cũng cần admission

Không được tự rollback về một phiên bản bị revoke hoặc có permission policy không còn phù hợp. Bản cũ cần được xác minh theo **current trust policy**. Nếu không có version an toàn để khôi phục, có thể phải giữ component disabled và cung cấp fallback cho developer.

### Lưu ý về ảnh hưởng dữ liệu

Cắt network của plugin chặn hoạt động tiếp diễn nhưng **không thể thu hồi dữ liệu đã gửi ra ngoài**. Cần quy trình xử lý sự cố thông tin phù hợp, không tuyên bố "không còn rủi ro" chỉ vì nút plugin đã biến mất.

## 39. Trách nhiệm của các đội: ai quyết định, ai sửa, ai chịu vận hành?

| Vai trò | Trách nhiệm trọng tâm |
| --- | --- |
| **IDP product owner** | Trải nghiệm cài/upgrade, thời gian tới capability hoạt động, error UX |
| **Component maintainer** | Source/manifest, dependencies, scopes, changelog, fix |
| **Trusted publisher/build owner** | Signing/provenance, immutable release |
| **Catalog owner** | Canonical metadata, status/owner/versions và discoverability |
| **Platform security owner** | Policy, risk tiers, reviewer rules, exceptions/revocation |
| **Runtime/platform owner** | Sandbox isolation, token broker, resource limits và logs |
| **IAM/secret owner** | Workload identity, grant TTL, rotation, delegated authorization |
| **Integration owner** | Vendor tenant, OAuth consent, webhook, data processing |
| **Service owner/consumer** | Mục đích nghiệp vụ, target scope và kiểm tra kết quả |
| **Incident/on-call** | Containment, tracing, remediation và restore |
| **Audit/compliance** | Evidence integrity, retention, traceability theo policy |

### Cần separation of duties ở nơi có quyền cao

Một maintainer không nên có đường duy nhất để tự thay source, tự ký, tự đổi admission policy, tự approve scope production và tự bật plugin quyền cao mà không có kiểm soát khác. Với tổ chức nhỏ, có thể kết hợp trách nhiệm nhưng cần compensating controls như reviewer khác, branch protection, audit và pipeline enforcement.

## 40. Quan sát và audit: lưu quyết định lẫn quyền thực đã dùng

Một assessment record hữu ích cần đủ để **giải thích một quyết định lịch sử**, trong khi runtime audit cần cho thấy **một action cụ thể thực sự dùng grant nào**.

### Assessment record minh họa

~~~json
{
  "assessmentId": "assessment-6150",
  "componentId": "observability-linker",
  "artifactDigest": "sha256:REPLACE_WITH_REAL_DIGEST",
  "environment": "production",
  "policy": {"id": "component-admission", "version": "7"},
  "content": {
    "signature": "VERIFIED",
    "provenance": "VERIFIED",
    "dependencyAssessment": "REVIEWED"
  },
  "permissions": {
    "requested": ["catalog.services.read", "operations.write"],
    "approved": ["catalog.services.read"],
    "denied": ["operations.write"]
  },
  "decision": "REVIEW_REQUIRED",
  "reasonCodes": ["UNAPPROVED_WRITE_PERMISSION"],
  "evaluatedAt": "2026-12-01T08:10:00Z"
}
~~~

Dữ liệu chỉ minh họa; không có component digest hay evidence thật.

### Runtime event minh họa

~~~json
{
  "event": "idp.component.permission_check",
  "componentId": "observability-linker",
  "operationId": "op-6150",
  "actorType": "workload",
  "action": "operations.write",
  "target": "team-commerce/staging/orders-api",
  "grantId": "grant-6150",
  "decision": "DENY",
  "reasonCode": "SCOPE_NOT_GRANTED",
  "timestamp": "2026-12-01T08:14:00Z"
}
~~~

Không đưa secret, bearer token hoặc payload dữ liệu nhạy cảm vào audit. Cần retention, read access, data minimization và bảo vệ integrity để audit không biến thành nguồn rò rỉ mới.

## 41. Thông báo lỗi có thể hành động: không chỉ "Unauthorized"

Đối với developer, blocker tốt cần mô tả **vấn đề, phạm vi, bằng chứng và bước tiếp**.

| Mã lỗi ví dụ | Diễn giải | Hướng xử lý |
| --- | --- | --- |
| `ARTIFACT_DIGEST_MISMATCH` | Byte tải về khác digest được duyệt | Dừng, kiểm tra nguồn/publisher, tạo assessment mới |
| `PUBLISHER_NOT_ALLOWED` | Danh tính ký không thuộc policy cho scope | Dùng nguồn đã duyệt hoặc mở quy trình source review |
| `CONTENT_EVIDENCE_MISSING` | Thiếu scan/provenance bắt buộc | Phát hành evidence đúng digest |
| `DYNAMIC_CODE_UNVERIFIED` | Thành phần nạp mã khác chưa được kiểm tra | Pin/verify dependency hoặc bỏ loader |
| `PERMISSION_SCOPE_TOO_BROAD` | Xin quyền vượt chức năng cho phép | Giảm scope/đổi sang broker |
| `PERMISSION_DELTA_REVIEW_REQUIRED` | Upgrade tăng quyền | Xem diff và xin review theo rule |
| `UNTRUSTED_EGRESS_DESTINATION` | Host hoặc luồng dữ liệu chưa được phép | Sửa allowlist/giải trình data flow |
| `RUNTIME_ISOLATION_UNAVAILABLE` | Không có sandbox theo profile yêu cầu | Đổi execution mode hoặc tạm giữ |
| `APPROVAL_EXPIRED` | Quyền đã duyệt hết hiệu lực | Tạo lại assessment/review |
| `POLICY_CHANGED_REVALIDATION_REQUIRED` | Policy/target thay sau approval | Refresh preview và review lại |
| `SECURITY_VERIFIER_UNAVAILABLE` | Không thể xác minh, chưa kết luận về nội dung | Retry theo guidance hoặc nhờ đội platform |
| `COMPONENT_REVOKED` | Artifact/source không còn được phép | Chọn bản thay thế và theo incident guidance |

### Đừng lộ thông tin bị hạn chế trong lỗi

Nếu người dùng không có quyền xem secret hoặc service của team khác, error không nên tiết lộ tên hoặc nội dung nhạy cảm. Có thể trả message cấp cao và đường support hợp lệ, trong khi chi tiết được giữ cho reviewer/operator có quyền.

## 42. Tình huống thực hành A: plugin "read-only" đòi secret và egress

**Bối cảnh:** plugin `logs-companion` có nhiệm vụ đưa link tới log của service. Bản `2.0` được ký từ pipeline nội bộ và SCA PASS, nhưng yêu cầu:

~~~yaml
# Chỉ minh họa yêu cầu đáng nghi, KHÔNG phải manifest thực.
component: logs-companion
version: "2.0"
permissions:
  - catalog.services.read
  - secrets.read-all
  - cloud.iam.write
network:
  egress:
    - "*"
runtime: same-process
~~~

### Phân tích

- **Nguồn:** signature/provenance hợp lệ không đủ chứng minh mã cần quyền rộng.
- **Nội dung:** cần review source, dynamic imports và dependency behavior.
- **Quyền:** ba quyền vượt xa tác vụ "tạo link logs", đặc biệt secret/IAM.
- **Runtime:** same-process có thể thừa hưởng ambient authority của IDP host.
- **Egress:** wildcard làm tăng nguy cơ gửi dữ liệu ra ngoài.
- **Quyết định:** BLOCK hoặc REVIEW_REQUIRED tùy policy; không tự cấp quyền chỉ vì publisher trusted.

### Thiết kế lại

1. Định nghĩa `observability.links.create` giới hạn service/environment.
2. Broker tạo link theo người xem; plugin không giữ raw observability token.
3. Chạy plugin trong isolated worker với identity scope hẹp.
4. Giới hạn egress tới endpoint nội bộ đã phê duyệt hoặc dùng API broker.
5. Rebuild/re-sign release mới, cập nhật permission manifest.
6. Chạy regression và negative tests cho quyền ngoài scope.
7. Preview permission delta, rồi chỉ activate sau policy approval hợp lệ.

### Câu hỏi

- Vì sao SCA PASS không bác bỏ nghi ngờ về quyền?
- Phải làm gì nếu backend host chưa hỗ trợ isolation?
- Ngay cả plugin chỉ `catalog.read-all` cũng có thể rủi ro trong tình huống nào?
- Làm sao xác minh quyền đã được enforced, không chỉ khai báo?

## 43. Tình huống thực hành B: template hook tải script và tạo CI workflow quá quyền

**Bối cảnh:** developer dùng template `service-python-standard`. Bundle từ publisher được duyệt; nhưng post-create hook có hành vi tải và thực thi script theo tag `latest`. Repository sinh ra có CI job chạy untrusted PR với token ghi repository.

### Phân tích hai đường quyền

**Đường thứ nhất: ngay lúc scaffold.** Runner có thể giữ token tạo repo, đăng ký catalog và provision resources. Remote script không pin sẽ chạy trong ranh giới này.

**Đường thứ hai: sau khi scaffold.** CI workflow mới sinh ra có thể cấp quyền rộng khi PR/code chạy. Kiểm tra bundle mà bỏ qua output là thiếu.

### Cách thiết kế lại

1. Loại hoặc thay remote script bằng action được quản lý, có immutable digest và provenance.
2. Giới hạn network/filesystem/credentials của sandbox.
3. Tách render code không tin cậy khỏi privileged repository creation.
4. Validate input để không có path/command injection.
5. Sinh repo thử cho những profile hỗ trợ; scan/lint CI permission/IaC/secret config.
6. Hạn chế CI PR jobs read-only, tách release/sign/deploy identity.
7. Ghi lineage template digest → scaffold operation → repository commit.
8. Khi phát hiện template version cũ có lỗi, tìm những service đã sinh để remediation.

**Không chỉ sửa template trong catalog.** Các repository đã tạo từ bản lỗi có thể tiếp tục chạy workflow nguy hiểm và cần sửa riêng.

## 44. Tình huống thực hành C: integration Git chỉ cần comment nhưng xin quyền admin

**Bối cảnh:** integration `preview-pr-commenter` muốn cập nhật URL preview lên PR. Vendor OAuth yêu cầu `repo:admin` hoặc tương đương trên mọi repository; integration cũng đăng ký webhook và lưu refresh token.

### Phân tích

- Mục đích chức năng là **đọc PR và ghi comment**, không phải quản lý repository.
- Provider có thể có scope coarse-grained; cần xem khả năng cài dưới dạng app theo repository hoặc dùng Git provider API được broker hóa.
- Refresh token cần encryption, rotation/revocation và owner.
- Webhook phải có authentication, tenant binding, replay protection và schema validation.
- Comment URL có thể tiết lộ preview environment; cần quyền truy cập và TTL rõ.
- Outbound data flow phải giới hạn những trường cần đăng.

### Quyết định theo rủi ro

1. Ưu tiên installation/app permissions giới hạn đúng repository và action.
2. Nếu vendor không hỗ trợ quyền cần thiết, đánh giá phương án khác hoặc review rủi ro được ghi lại.
3. Không dùng một admin token chung cho toàn platform để tiết kiệm thời gian cấu hình.
4. Tách OAuth consent/approval khỏi việc verify binary connector.
5. Có support/offboarding để revoke webhook và credentials khi ngắt kết nối.
6. Kiểm thử token bị thu hồi và webhook giao trùng.

### Câu hỏi

Một integration có code sạch và artifact được ký đúng có thể vẫn bị từ chối chỉ vì OAuth scope không? **Có**, vì **execution authority** là một trục đánh giá độc lập.

## 45. Tình huống thực hành D: bản nâng cấp plugin thay quyền mà không đổi tên

**Bối cảnh:** `catalog-enricher` bản `1.7` chỉ đọc metadata. Bản `1.8` thêm tác vụ tự động cập nhật owner của mọi service từ một SaaS bên ngoài và giữ nguyên tên hiển thị.

### Nếu chỉ kiểm tra version

Một nút "Update" không hiển thị permission diff sẽ khiến người dùng tưởng chỉ có bản vá bảo mật.

### Dữ liệu phải so sánh

| Trục | Bản 1.7 | Bản 1.8 | Đánh giá |
| --- | --- | --- | --- |
| Publisher identity | Internal trusted | Cùng identity | Vẫn cần verify digest mới |
| Content | Digest A | Digest B | Scan/verify cho B |
| Catalog permissions | Read | Read + owner write | Tăng privilege |
| External data flow | Không có | SaaS API read | Tenant/egress/data review |
| Runtime | Isolated process | Isolated process | Kiểm tra config vẫn có hiệu lực |
| Side effects | Query only | Update owner metadata | Có thể tác động phân quyền dịch vụ |

**Permission delta có thể là breaking/security-significant change** dù semantic version chỉ tăng minor và chữ ký hợp lệ. Yêu cầu review, canary và chuẩn bị rollback tới bản còn tin cậy, cùng audit những owner thay đổi.

## 46. Kiểm thử negative cases: chứng minh hệ thống từ chối đúng

Một gate có ích phải được kiểm thử cả với **đường không được phép**, không chỉ demo cài thành công.

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Signature hợp lệ nhưng signer không thuộc allowlist | BLOCK theo identity policy |
| Tag đổi digest sau assessment | Runner chặn nếu byte khác bản được duyệt |
| Component digest mới nhưng dùng approval cũ | Re-assessment hoặc review theo policy |
| Manifest xin `secrets.read-all` không có lý do | BLOCK/REVIEW, không tự grant |
| Plugin khai read-only nhưng gọi write API | API broker từ chối, audit |
| Developer dùng serviceRef của team khác | Authorization backend chặn |
| Plugin gọi endpoint ngoài egress allowlist | Network policy từ chối và ghi telemetry |
| Dynamic script URL chưa pin | Không chạy hoặc bắt verify riêng |
| Archive chứa path traversal/symlink escape | Extract an toàn từ chối |
| Template input chứa ký tự shell nguy hiểm | Validation/structured API ngăn command injection |
| Frontend plugin gửi message từ origin lạ | Origin/message validation chặn |
| Plugin same-process xin quyền rộng | Risk policy yêu cầu isolation/deny |
| CI job PR có signing token | CI policy phát hiện thiếu separation |
| Sandbox runner có secret mount ngoài scope | Security test thất bại; không promote |
| Provider webhook sai signature | Không tạo privileged operation |
| Webhook giao trùng | Không chạy action nhiều lần |
| OAuth consent gắn nhầm tenant | Không kích hoạt connector |
| Upgrade plugin mở rộng permission | Preview diff và approval mới |
| Approval staging dùng để enable production | Từ chối sai scope |
| Approval hết hạn trong lúc queue | Revalidate trước execution |
| Policy thay đổi sau preview | Plan/permission recomputation |
| Verifier outage | Không tự ALLOW, báo UNAVAILABLE |
| Runtime grant hết hạn | Không thực hiện tiếp action nhạy cảm |
| Token bị revoke sau disable | Plugin không tiếp tục gọi API |
| Artifact bị revoke nhưng vẫn cài trên host | Inventory và containment workflow |
| Rollback tới digest bị revoked | Policy chặn |
| Support ticket có raw secret | Redaction và scope kiểm tra |
| User không có quyền xem evidence chi tiết | Trả summary phù hợp, không lộ dữ liệu |
| Retry install sau response timeout | Idempotent, không nhân grant/instance |
| CI/CLI gọi trực tiếp endpoint | Cùng policy như portal |

### Given–When–Then

**Given** một backend plugin đã ký hợp lệ nhưng yêu cầu secret access toàn IDP, **when** user muốn cài ở production, **then** backend kiểm tra quyền hiệu lực và từ chối/yêu cầu review phù hợp; signature PASS không ghi đè policy quyền.

**Given** một template có post-create hook tải mã từ host chưa được phê duyệt, **when** user bấm tạo service, **then** kiểm tra content/runtime chặn hook trước khi chạy với credential có quyền.

**Given** permission manifest ghi chỉ đọc, **when** plugin cố gọi write API trên service khác team, **then** API thực thi quyền tại backend và ghi audit DENY; không tin manifest như chứng cứ tự ràng buộc.

**Given** version mới cùng publisher nhưng xin thêm network egress và catalog write, **when** chọn Upgrade, **then** hệ thống hiển thị permission diff và không kích hoạt nếu thiếu approval theo policy.

**Given** approval đã hết hạn khi job lấy token, **when** runner chuẩn bị thực thi, **then** backend revalidate, không cấp grant dựa vào approval cũ.

**Given** verifier tạm thời không thể đọc provenance bắt buộc, **when** job install plugin production, **then** trạng thái là `VERIFICATION_UNAVAILABLE` với đường xử lý, không phải `ALLOW`.

**Given** component bị revoke sau khi đã cài, **when** quản trị viên disable, **then** hệ thống thu hồi grants, chặn hành động tiếp theo và cung cấp inventory/incident history; không tuyên bố đã đảo ngược mọi side effects.

## 47. Đo hiệu quả bảo vệ và Developer Experience

Một cơ chế admission quá chậm hoặc khó hiểu có thể khiến developer tự chạy script ngoài IDP, giảm cả bảo mật lẫn tính hữu dụng.

| Chỉ số | Định nghĩa gợi ý | Câu hỏi |
| --- | --- | --- |
| **Pre-execution verification coverage** | % installations/executions có content + permission decision theo policy | Có bypass? |
| **Artifact/decision binding correctness** | % executions dùng đúng digest được duyệt | Có TOCTOU/mismatch? |
| **Least-privilege coverage** | % components có effective scoped grants, không dùng ambient admin token | Quyền có thực sự bị giới hạn? |
| **Unreviewed permission expansion** | Số upgrades tăng quyền không đi qua review bắt buộc | Permission diff có được enforce? |
| **Sandbox policy coverage** | % runtime thuộc risk tier yêu cầu được cô lập đúng | Cô lập có thật hay chỉ khai báo? |
| **Denied out-of-scope actions** | Số/tỷ lệ API/network denied theo cause | Có dấu hiệu misuse hoặc config sai? |
| **Admission decision latency** | p50/p95 từ request đến decision, tách scan/review | Developer chờ ở đâu? |
| **Time to usable component** | Từ request đến runtime ACTIVE theo completion contract | Giá trị thực tới developer nhanh không? |
| **False block/appeal rate** | Case bị chặn sai được xác minh | Policy/tool có gây noise? |
| **Remediation self-service rate** | % blocked requests có thể tự sửa đúng cách | Feedback có hành động được? |
| **Temporary exception age** | Tuổi, tỷ lệ hết hạn và renew của exceptions | Có nợ rủi ro kéo dài? |
| **Grant revocation lag** | Thời gian từ revoke đến khi API từ chối các grants liên quan | Containment có kịp? |
| **Affected consumer discovery** | Thời gian truy component digest tới installed instances/resources | Lineage có đầy đủ? |
| **Policy bypass attempts** | Các thao tác qua CLI/API/Git vượt rule | Có enforcement gap? |
| **Developer confidence** | Khảo sát về độ rõ của quyền và kết quả | IDP có đáng tin, dễ dùng? |

### Diễn giải metric đúng

- Số lần BLOCK tăng không tự chứng minh an toàn hơn.
- Số scanner findings giảm có thể vì scanner đã bị tắt.
- Nhiều permission denies có thể là **policy đang hoạt động**, hoặc cấu hình component sai.
- Review latency thấp nhưng cấp quyền quá rộng không phải thành công.
- `ACTIVE` chỉ nên đến sau **execution/readiness contract**, không phải ngay khi approval được chấp thuận.
- Đánh giá theo capability, risk tier, environment, loại quyền và ranh giới tin cậy; không dùng số liệu để gán nhãn năng lực cá nhân.

## 48. Lộ trình triển khai theo mức trưởng thành

### Giai đoạn 1 — Chọn một đường thực thi có tác động cao

Chọn backend plugin hoặc service template có hook tạo repo/provision resource. Xác định danh tính thực thi, quyền, dữ liệu và những tài nguyên nó có thể chạm tới.

### Giai đoạn 2 — Artifact và content verification

Bắt buộc immutable digest, publisher/provenance, source/dependency/content checks, safe extraction và template output tests. Tạo kết quả máy đọc được, có owner và reason code.

### Giai đoạn 3 — Permission manifest và least privilege

Định nghĩa taxonomy actions/resource scopes, network/data/secret access; thiết kế policy quyết định requested vs effective permission, không chạy code bằng shared admin token.

### Giai đoạn 4 — Sandbox và pre-execution admission

Cách ly runner/plugin theo risk tier, thiết lập API broker, kiểm soát egress, validate approval/expiry và reverify digest tại điểm dùng. Đảm bảo portal, CLI và Git không có đường vượt.

### Giai đoạn 5 — UX, workflow và ownership

Thêm preview quyền, permission diff, review flow, operation states, evidence links và support. Đo thời gian từ request tới ACTIVE lẫn false blocks và self-remediation.

### Giai đoạn 6 — Lifecycle và incident response

Bổ sung inventory, revocation, controlled upgrades, monitoring out-of-scope calls, audit, key/token rotation và runbook phục hồi. Thử nghiệm bài tập khẩn cấp với plugin/connector giả định bị compromise.

**Ưu tiên thực tế:** trước hết loại bỏ những chỗ **mã được cài từ nguồn không xác minh nhưng chạy với quyền admin**. Sau đó mới tối ưu UX và độ sâu coverage trên các thành phần ít rủi ro hơn.

## 49. Checklist trước khi công bố tính năng cài/chạy component

- [ ] Có threat model cho template, plugin, integration và các privileged actions.
- [ ] Tách identity/integrity, content risk và execution authorization thành quyết định rõ.
- [ ] Định danh artifact bằng immutable digest; không dùng tag mutable làm khóa trust.
- [ ] Xác minh signature, provenance, publisher/build identity và subject đúng scope.
- [ ] Package/archive được giải nén an toàn, có giới hạn size/path/symlink.
- [ ] Có quét source/secret/dependency/config/artifact phù hợp từng loại component.
- [ ] Dynamic code/dependency phải pin/verify hoặc bị chặn theo policy.
- [ ] Template hooks có action schema, sandbox, side-effect preview và quota.
- [ ] Template output được kiểm tra về CI/IaC/secret/config và có lineage.
- [ ] Plugin frontend/backend có threat model và isolation khác biệt.
- [ ] Component khai báo actions/resource/data/network/secrets/TTL cần thiết.
- [ ] Effective permissions được tính từ actor, component, target, policy, environment.
- [ ] Backend và resource APIs thực thi quyền; không chỉ tin manifest tự khai.
- [ ] Không cấp ambient admin token cho plugin không có quyền tương ứng.
- [ ] Có phòng chống confused deputy/IDOR và cross-tenant access.
- [ ] Plugin update được so permission delta, runtime mode và data flow.
- [ ] Cấp OAuth scopes và webhook subscriptions theo tenant/repository cần thiết.
- [ ] External endpoint/egress được kiểm soát và giảm SSRF/data exfiltration.
- [ ] Sandbox có filesystem/network/process/resource constraints theo risk tier.
- [ ] Sandbox test dùng fixtures và credentials giả, không mount production secrets.
- [ ] Content/permission/risk policy đưa ra ALLOW/DENY/REVIEW/UNKNOWN có reason codes.
- [ ] Cài plugin quyền cao không fail-open khi verifier unavailable.
- [ ] Approval gắn với digest, permission set, environment, reviewer, expiry.
- [ ] Preflight cho developer thấy quyền mới, data flow, blast radius và điều chưa biết.
- [ ] Trước khi chạy reverify exact artifact và current authorization/approval.
- [ ] Runtime grants ngắn hạn, giới hạn action/resource và có khả năng revoke.
- [ ] Portal/CLI/API/GitOps/admission dùng cùng backend policy decision.
- [ ] API có idempotency, operation status và lỗi có thể hành động.
- [ ] PR check phân biệt source validation với runtime activation, không báo ACTIVE sớm.
- [ ] Không có token/secret/plaintext credential trong logs, telemetry, tickets.
- [ ] Có exception có scope hẹp, expiry, owner, audit và review.
- [ ] Có inventory component digest → installations → grants → resource effects.
- [ ] Disable/revoke xử lý grants và có runbook incident/dữ liệu đã xuất.
- [ ] Rollback không quay về bản bị revoke hoặc vi phạm policy hiện hành.
- [ ] Có test tampered digest, changed permissions, dynamic code, scanner outage và webhook replay.
- [ ] Có negative tests cho API/network/resource access ngoài scope.
- [ ] Đo coverage, false blocks, approval latency, time to ACTIVE và revocation lag.
- [ ] Mỗi thành phần có owner, support route, upgrade policy và lịch xem xét lại.

## 50. Kết luận

**Xác minh nội dung và quyền thực thi trước khi đưa thành phần vào nền tảng** là ranh giới quan trọng của một Internal Developer Platform được vận hành **như sản phẩm nội bộ**. Template, plugin và integration có thể đưa đến developer những golden paths thuận tiện, nhưng cũng có thể biến một click đơn giản thành hành động với quyền tạo repository, đọc secret, đổi IAM hoặc gửi dữ liệu ra ngoài.

Đối với **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, kiểm soát hiệu quả phải đồng thời trả lời: **artifact nào đang được dùng**, **nội dung và dependencies đã được đánh giá tới đâu**, **mã sẽ chạy ở ranh giới nào**, **quyền hiệu lực thực là gì** và **có thể thu hồi/điều tra thế nào khi điều kiện thay đổi**. Các bằng chứng như digest, chữ ký, provenance, SBOM và scan bổ trợ cho permission policy, sandbox, scoped identity, approval và runtime enforcement; không yếu tố nào thay thế hoàn toàn yếu tố khác.

Khi IDP cung cấp **preflight minh bạch, backend admission nhất quán, quyền tối thiểu được thực thi, nâng cấp có review và đường phục hồi rõ ràng**, developer vẫn tự phục vụ nhanh mà không phải tự gánh toàn bộ rủi ro chuỗi cung ứng. Nền tảng trở thành nơi mở rộng năng lực có kiểm soát — **xác minh trước khi chạy, giới hạn trong khi chạy và truy vết được sau khi chạy**.
