# Supply chain boundary — Ranh giới tin cậy trong chuỗi cung ứng phần mềm

## 1. Mục tiêu và bối cảnh

Một ứng dụng không chỉ chạy mã do nhóm phát triển tự viết. Nó thường phụ thuộc vào thư viện mã nguồn mở, SDK thương mại, container base image, trình biên dịch, package manager, CI/CD actions, plugin, công cụ tạo mã, hạ tầng build và hệ thống phân phối. Mỗi thành phần có thể được **phát triển, phát hành hoặc vận hành bởi một chủ thể khác**. Khi ứng dụng tải, build hoặc chạy thành phần đó, nó đang đưa dữ liệu hoặc mã vượt qua một **supply chain boundary** — ranh giới tin cậy của chuỗi cung ứng phần mềm.

Bài học thuộc chương **Dependency trust**, module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Mục tiêu của module là vận dụng nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**, đồng thời xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

Sau bài học, người học có thể:

- Chỉ ra ranh giới tin cậy giữa **nguồn mã, nhà cung cấp dependency, registry, máy build, artifact, môi trường triển khai và runtime**.
- Phân biệt **danh tính nhà phát hành, tính toàn vẹn artifact, nguồn gốc build (provenance), mức tin cậy của quy trình và độ an toàn của nội dung**.
- Nhận diện những tấn công như dependency confusion, typosquatting, chiếm quyền tài khoản maintainer, đầu độc build pipeline, thay artifact và khai thác dependency gián tiếp.
- Thiết kế chính sách lựa chọn, xác minh, cấp quyền và cập nhật dependency theo từng trust boundary.
- Xây dựng kiểm thử, bằng chứng audit, xử lý sự cố và quyết định fail securely khi cơ chế xác minh supply chain lỗi.

**Tình huống mở đầu:** Một tổ chức có package nội bộ `@acme/payment-utils`. Máy CI vô tình cho phép giải quyết dependency từ registry công khai nếu không tìm thấy package trong kho nội bộ. Kẻ tấn công tạo package cùng tên hoặc tận dụng cách package manager ưu tiên nguồn và phát hành mã độc. Khi CI cài dependency, mã độc có thể được thực thi bởi install script với quyền của runner. **Mã chưa từng đi qua review của tổ chức nhưng đã tiến vào môi trường build đáng tin.**

Sự cố minh họa này cho thấy: **trust boundary không nằm ở dòng `import` duy nhất**; nó còn nằm ở cách một tên package được ánh xạ sang nguồn, cách artifact được tạo và xác minh, và quyền mà mã phụ thuộc nhận được khi chạy.

## 2. Supply chain boundary là gì?

**Software supply chain** bao gồm các bên tham gia và công đoạn cần thiết để đưa mã từ nguồn đến hệ thống đang chạy: viết, review, lấy dependency, build, test, đóng gói, ký/xuất bản, phân phối, triển khai, vận hành, cập nhật và gỡ bỏ.

**Trust boundary** là điểm một thành phần chuyển sang sử dụng dữ liệu, lệnh hoặc artifact từ một miền mà nó **không thể giả định có cùng mức kiểm soát và độ tin cậy**. Bên ngoài có thể là Internet, registry của đối tác, máy trạm nhà phát triển, một runner CI dùng chung, thậm chí một bộ phận khác cùng tổ chức.

Ví dụ, các bước sau không có cùng mức tin cậy:

1. **Nhóm phát triển → source repository:** commit có thể do người hoặc bot tạo; quyền merge và cơ chế review tạo ra một ranh giới.
2. **Repository → CI runner:** workflow và script là mã sẽ được thực thi; pull request bên ngoài là đầu vào không tin cậy dù nằm trên cùng nền tảng git.
3. **Package registry → build process:** tarball, binary và install hook từ nhà cung cấp bước vào môi trường có thể chứa credential.
4. **Build process → artifact registry:** một file có cùng tên/tag chưa chắc là cùng nội dung hoặc được tạo bởi đúng workflow.
5. **Artifact registry → deploy/runtime:** artifact được tải vào production; bản thân khả năng tải được không chứng minh quyền được triển khai.
6. **Runtime → dịch vụ hoặc plugin phụ thuộc:** SDK/plugin có thể gọi mạng, đọc file, xử lý bí mật và phát sinh tác động ngoài hệ thống.

### 2.1. Các câu hỏi phân tích ranh giới

Đối với mỗi mũi tên trong sơ đồ hệ thống, cần hỏi:

- **Ai có thể thay đổi đầu vào?** Maintainer, registry admin, người mở PR, build operator, service account hay bên thứ ba?
- **Điều gì được đưa qua?** Source code, manifest, lockfile, binary, script, image, metadata, artifact signature, token hoặc cấu hình?
- **Đầu nhận sẽ làm gì?** Chỉ lưu dữ liệu, parse, cài package, chạy script, liên kết vào binary, nạp plugin hay cấp quyền triển khai?
- **Đang dựa vào chứng cứ nào?** Hash/digest, chữ ký, identity, attestation, review, cấu hình registry, policy và audit?
- **Nếu chứng cứ sai hoặc không có thì sao?** Chặn, cách ly, giảm quyền, cảnh báo, hay âm thầm dùng bản khác?

Điều quan trọng là **mức quyền sau khi vượt ranh giới**: một dependency được tải về chỉ để parse dữ liệu có tác động khác với một CI action được cấp token có quyền phát hành production.

### 2.2. Quan hệ giữa nguồn, artifact và quyền

| Khái niệm | Trả lời câu hỏi | Không tự chứng minh |
| --- | --- | --- |
| Package name/version | “Thành phần nào được yêu cầu?” | Nội dung bytes, nguồn build, mức an toàn |
| Registry URL | “Đã tải từ dịch vụ nào?” | Tài khoản phát hành không bị chiếm, package không độc hại |
| Hash/digest | “Bytes có trùng giá trị tham chiếu đã chọn?” | Ai tạo giá trị tham chiếu, mã không có lỗ hổng |
| Digital signature | “Ai kiểm soát khóa/danh tính ký và bytes nào được ký?” | Quy trình build đáng tin hoặc mã an toàn |
| Provenance/attestation | “Artifact được tạo như thế nào, từ nguồn/workflow nào, theo lời khai có thể kiểm chứng?” | Mã nguồn không độc hại; mọi dependency đều an toàn |
| SBOM | “Artifact có những thành phần nào theo bản kê?” | Bản kê đầy đủ, không có mã độc, quyền sử dụng dữ liệu hợp lệ |
| Authorization policy | “Nguồn/build/phiên bản nào được tổ chức cho phép dùng ở phạm vi nào?” | Artifact tự động an toàn trong mọi cấu hình/runtime |

Một kiểm soát riêng lẻ không đủ. Ví dụ **checksum** phát hiện gói đã thay đổi so với giá trị đã ghim, nhưng nếu cả gói và checksum ban đầu đều do nguồn đã bị chiếm quyền phát hành thì checksum vẫn có thể khớp. Cần **phòng vệ chiều sâu** kết hợp pinning, kiểm chứng nguồn gốc, review, giới hạn quyền và phát hiện bất thường.

## 3. Bản đồ ranh giới trong quá trình phát hành

Hãy xét một hệ thống triển khai container lên cluster:

```mermaid
flowchart LR
    DEV["Nhà phát triển / PR"] -->|Code, manifest| REPO["Source repository"]
    PUB["Registry công khai"] -->|Package, image| BUILD["CI build runner"]
    PRIV["Registry nội bộ"] -->|Package đã duyệt| BUILD
    REPO -->|Commit + workflow| BUILD
    BUILD -->|Artifact + attestation| ART["Artifact registry"]
    ART -->|Digest + chữ ký| GATE["Deployment policy gate"]
    GATE -->|Artifact được phép| PROD["Production runtime"]
    PROD -->|Telemetry giới hạn| OBS["Observability"]
    SEC["Identity / secrets service"] -.->|Credential đúng scope| BUILD
    SEC -.->|Credential đúng scope| GATE
```

Các boundary chính:

| Ranh giới | Ai thường kiểm soát phía nguồn? | Quyết định bắt buộc trước khi tin |
| --- | --- | --- |
| Contributor → protected branch | Contributor, bot, maintainer | Review, branch protection, kiểm thử, xác thực người merge |
| Registry → dependency resolver | Publisher/registry operator | Nguồn được phép, tên chính xác, phiên bản/digest, trạng thái phê duyệt |
| Dependency → runner | Tác giả package, build script | Có cho chạy script không, quyền file/mạng/secrets, sandbox/ephemeral runner |
| Runner → artifact | CI workflow, runner, toolchain | Artifact được tạo từ commit/workflow nào, provenance và integrity có tin cậy không |
| Artifact registry → deploy | Publisher, registry, automation | Digest, chữ ký, policy của môi trường và cấp phép deploy |
| Artifact → runtime | Người đóng gói, plugin, library | Runtime sandbox, network policy, quyền tài nguyên, secrets và cập nhật |
| Telemetry/export → bên ngoài | Collector, SaaS/vendor | Có rò bí mật, mã nguồn riêng hoặc dữ liệu khách hàng không |

Không được xem **cùng một mạng nội bộ hoặc một tài khoản cloud** là bằng chứng hai thành phần có cùng mức tin cậy. Runner có thể chạy mã từ PR lạ, registry có thể chứa gói của nhiều đội, và cluster có thể lưu trữ cả workload ít tin cậy.

## 4. Threat modeling đối với dependency

### 4.1. Những đường tấn công phổ biến

| Mối đe dọa | Kịch bản | Tác động | Hàng rào kiểm soát |
| --- | --- | --- | --- |
| **Dependency confusion** | Package nội bộ trùng tên với package công khai; resolver chọn nguồn ngoài | Mã độc tiến vào build | Registry mapping theo scope, chặn fallback không mong muốn, mirror/allowlist |
| **Typosquatting** | Developer gõ tên package gần giống thư viện thật | Cài mã do attacker xuất bản | Review dependency mới, policy tên/nhà phát hành, registry kiểm soát |
| **Maintainer/account compromise** | Credential của maintainer bị đánh cắp, bản phát hành mới cài backdoor | Mã độc có chữ ký/nguồn phát hành hợp lệ | Tách quyền phát hành, MFA, provenance và review thay đổi, giới hạn cập nhật tự động |
| **Malicious install hook** | `preinstall`/`postinstall` chạy lệnh khi cài | Đọc secrets, truy cập mạng, sửa artifact | Tắt scripts nếu có thể, sandbox, egress deny, không cấp production secrets cho build |
| **Build pipeline compromise** | Workflow từ PR không tin cậy được chạy với token có quyền ghi | Thay release, đánh cắp token | Giới hạn token/job, PR isolation, approval, ephemeral runner |
| **Artifact substitution** | Tag image bị trỏ lại sang digest khác | Deploy binary ngoài review | Deploy theo digest, xác minh chữ ký/provenance và policy |
| **Transitive dependency attack** | Thư viện trực tiếp an toàn kéo thêm gói cấp 2/3 độc hại | Mã độc âm thầm xuất hiện | Khóa graph dependency, inventory/SBOM, review diff của lockfile |
| **Toolchain compromise** | Compiler, action hoặc base image bị thay | Artifact phát hành bị chèn mã | Pin toolchain, tách môi trường build, attestation, quyền tối thiểu |
| **Outdated vulnerable dependency** | Phiên bản cũ chứa lỗ hổng có thể khai thác | Chiếm quyền runtime, rò dữ liệu | Inventory, đánh giá khả năng khai thác, cập nhật có kiểm thử |
| **Untrusted plugin/model extension** | Plugin tải code hoặc tài nguyên từ bên ngoài lúc chạy | Thực thi ngoài kiểm soát build | Allowlist plugin, verification, sandbox, runtime egress policy |

**Ranh giới quan trọng nhất không nhất thiết là gói đầu tiên.** Một thư viện có vẻ ít rủi ro vẫn có thể phụ thuộc vào hàng chục gói khác, chạy mã tại bước cài đặt hoặc tải binary từ URL ngoài package manager. Vì vậy, kiểm kê một danh sách top-level dependency chưa thể đại diện toàn bộ nguồn tin cậy.

### 4.2. Phân biệt ba loại sai lệch

**Integrity failure:** bytes thực tế khác bytes mà hệ thống đã phê duyệt. Ví dụ tag `release` bị ghi đè.

**Origin/provenance failure:** bytes giống nhau nhưng không xác định hoặc không xác minh được ai/đường nào đã tạo ra chúng. Ví dụ artifact được upload thủ công vào registry, không qua workflow đáng tin.

**Policy/authorization failure:** artifact có checksum và chữ ký hợp lệ nhưng vẫn không được phép vào production. Ví dụ image build từ nhánh thử nghiệm, có component bị cấm hoặc chứa lỗ hổng nghiêm trọng chưa được chấp thuận rủi ro.

Thiết kế cần kiểm tra **cả ba khía cạnh**, không dựa vào thông báo “signature verified” để bỏ qua bước phê duyệt.

## 5. Dependency trust policy: tin ai, cho phép làm gì?

Trước khi cài thư viện mới, tổ chức nên có chính sách được quản lý rõ:

1. **Nguồn được phép:** registry nội bộ, mirror có kiểm soát, namespace/scope và nhóm nhà phát hành được chấp nhận cho từng môi trường.
2. **Định danh và phiên bản:** tên chính xác, phiên bản được hỗ trợ, digest/hash hoặc lockfile có integrity được kiểm tra.
3. **Quy trình chấp nhận:** ai đề xuất, review mã/license/vulnerability, theo dõi owner và lý do sử dụng.
4. **Bề mặt thực thi:** có install scripts, native binary, code generation, động tải plugin, network calls hoặc truy cập secrets không?
5. **Quyền theo môi trường:** thư viện build-time khác thư viện runtime; build runner không nên có quyền production chỉ vì cần tải package.
6. **Cập nhật và ngừng hỗ trợ:** cơ chế phát hiện phiên bản mới, đánh giá thay đổi, rollback an toàn, xử lý package bị thu hồi.

### 5.1. Coi tên package là định danh có phạm vi

`logger-utils` trên registry A **không mặc nhiên là cùng thực thể** với `logger-utils` trên registry B. Khi dependency resolver có nhiều nguồn, phải quy định rõ nguồn nào chịu trách nhiệm cho namespace nào. Package manager, registry proxy và cấu hình môi trường có thể có chính sách ưu tiên khác nhau; không nên dựa vào một giả định chung rằng “kho private luôn được chọn trước”.

Ví dụ phân tách mong muốn:

| Phạm vi package | Nguồn được cho phép | Chính sách khi không tìm thấy |
| --- | --- | --- |
| `@internal/*` | Registry/mirror nội bộ đã xác thực | **Fail closed**: không fallback sang public registry |
| Thư viện công khai đã duyệt | Mirror công khai qua proxy đã được quản lý | Chỉ cho phép package/version đã xét; theo dõi upstream |
| Package thử nghiệm | Sandbox/dev registry riêng | Không được đưa vào đường build release/production |

Tên `@internal/*` chỉ là minh họa. Cấu hình cụ thể phụ thuộc package manager và hệ sinh thái; cần kiểm thử hành vi resolver bằng chính cấu hình dùng trong CI, đặc biệt khi lockfile, cache và môi trường đã tồn tại.

### 5.2. Pinning và lockfile phải được hiểu đúng

**Version pinning** giảm thay đổi ngoài ý muốn ở dependency trực tiếp. **Lockfile** cố định phiên bản của graph phụ thuộc ở mức mà package manager hỗ trợ; **content hash/digest** nhận diện bytes cụ thể. Kiểm tra lockfile trong code review và sử dụng chế độ cài đặt không tự ghi lại lockfile trong CI giúp phát hiện thay đổi graph.

Tuy vậy, pinning **không chứng minh nội dung an toàn**. Pin một bản đã có backdoor sẽ giúp tải nhất quán bản có backdoor. Ngược lại, pin mãi phiên bản cũ có lỗ hổng cũng không an toàn. Phải đi kèm inventory, thông tin rủi ro và quy trình cập nhật.

Với container, **tag** như `app:stable` hoặc `base:latest` là tên có thể thay đổi đích. Digest như `sha256:...` (giá trị minh họa) ràng buộc nội dung. Nên triển khai theo digest đã được phê duyệt; kiểm tra chữ ký và provenance trước khi cho phép artifact chạy.

### 5.3. Ví dụ chính sách phát hành dạng dữ liệu

Đây là **pseudoconfiguration minh họa**, không phải cú pháp của một policy engine cụ thể:

```yaml
artifact_policy:
  production:
    source_repository: "git.example.test/payments/service"
    allowed_branch: "refs/heads/main"
    builder_identity: "ci-release-workflow"
    require_digest: true
    require_verified_signature: true
    require_verified_provenance: true
    allow_unsigned_artifacts: false
    allow_unreviewed_deps: false
    allowed_registries:
      - "registry.internal.example.test"
    require_approval_for_exception: true

dependency_policy:
  internal_scopes:
    - "@internal/*"
  internal_registry: "packages.internal.example.test"
  fallback_to_public_registry_for_internal_scopes: false
  require_lockfile_for_release: true
```

Các địa chỉ trên chỉ để minh họa. Trong triển khai thật, **registry policy không thể chỉ tồn tại trong file config dễ bị cùng pipeline sửa đổi**. Cần bảo vệ thay đổi policy bằng review, quyền riêng và thực thi bởi thành phần độc lập với tác nhân đang cố đưa artifact vào production.

## 6. Thiết kế build pipeline an toàn tại trust boundary

CI là một trong những ranh giới nhạy cảm nhất bởi nó **thực thi mã** và thường nắm quyền đọc source, lấy dependency, ghi artifact, ký release hoặc kích hoạt deploy.

### 6.1. Phân vùng theo mức độ tin cậy của mã vào

- **PR từ fork/contributor chưa tin cậy:** build/test trong runner cô lập, không cấp token phát hành hay secrets production; giới hạn quyền ghi và egress.
- **Commit trên nhánh được bảo vệ:** chỉ chạy release sau review, kiểm thử và điều kiện branch protection; danh tính commit và workflow phải kiểm chứng được.
- **Job ký/đẩy artifact:** dùng danh tính ngắn hạn hoặc credential chuyên biệt cho đúng repository/environment, không chia sẻ token với mọi job.
- **Job deploy production:** kiểm tra lại identity, digest, provenance và policy trước khi lấy artifact; có approval gate theo mức rủi ro.

Một cách phân quyền minh họa:

| Job | Quyền tối thiểu | Không nên có |
| --- | --- | --- |
| Lint/test PR | Đọc source và tải package từ nguồn được phép | Cloud production credential, token publish, quyền ghi protected branch |
| Build release | Đọc source đã được review, ghi artifact vào nơi staging | Quyền sửa policy deploy hoặc đọc dữ liệu khách hàng |
| Publish/sign | Quyền xuất bản ở đúng namespace và ký đúng artifact | Quyền quản trị registry toàn cục |
| Deploy | Quyền chọn và triển khai artifact đã duyệt cho một môi trường | Quyền upload bất kỳ artifact và tự phê duyệt ngoại lệ |

**Tách trách nhiệm** giúp giảm thiệt hại nếu một runner hoặc dependency bị chiếm. Đặc quyền tối thiểu áp dụng cho **thời gian sống, phạm vi tài nguyên, môi trường và quyền ghi**, không chỉ cho tên role.

### 6.2. Hạn chế mã chạy khi cài dependency

Một số hệ sinh thái cho phép script chạy trong lúc cài package. Nếu runtime/build không cần tính năng này, dùng chế độ tắt scripts tương ứng với package manager và kiểm thử. Với package bắt buộc có bước native build, chạy trong môi trường cô lập, quyền hạn chế và danh sách network endpoint được kiểm soát.

Không giả định rằng một công cụ **chỉ có nhiệm vụ lấy dependency** là không thực thi mã. Cơ chế cài plugin, custom build step, code generator và wrapper script cũng phải được threat model.

### 6.3. Runner tồn tại ngắn và build ít phụ thuộc trạng thái

Runner dùng chung tồn tại lâu có thể giữ cache, token hoặc artifact từ job trước. Nên ưu tiên runner sạch/ephemeral cho release, giới hạn cache theo scope, kiểm tra integrity trước khi dùng cache và không để PR không tin cậy viết vào cache dành cho release.

**Hermetic/reproducible build** giúp giảm đầu vào không kiểm soát và phát hiện sai khác, nhưng mức độ bảo đảm phụ thuộc cách triển khai. Reproducibility (cùng đầu vào cho cùng output) không tự chứng minh source và toolchain ban đầu không độc hại. Hãy coi đây là lớp chứng cứ bổ sung.

## 7. Từ source sang artifact: checksum, chữ ký và provenance

Một pipeline phát hành cần trả lời **artifact đã được ai tạo, từ nguồn nào, bằng quy trình nào và bản nào đang được triển khai**.

### 7.1. Thứ tự quyết định tại deployment gate

```mermaid
flowchart TD
    X["Yêu cầu triển khai artifact"] --> D{"Digest có khớp artifact được chọn?"}
    D -->|Không| DENY["Từ chối + ghi sự kiện"]
    D -->|Có| S{"Chữ ký và identity signer hợp lệ?"}
    S -->|Không| DENY
    S -->|Có| P{"Provenance xác minh được?"}
    P -->|Không| DENY
    P -->|Có| A{"Nguồn, workflow, branch và policy được cho phép?"}
    A -->|Không| DENY
    A -->|Có| R{"Các điều kiện rủi ro và phê duyệt đạt?"}
    R -->|Không| DENY
    R -->|Có| OK["Cho phép triển khai digest"]
```

Trong quá trình này:

1. **Digest** ràng buộc chính xác bytes được đánh giá và triển khai.
2. **Chữ ký** phải được kiểm tra bằng trust root/danh tính nhà phát hành mà tổ chức cho phép, không chỉ kiểm tra rằng “có chữ ký”.
3. **Provenance** cần ràng buộc với source commit, workflow, builder và artifact subject; xác minh issuer, danh tính và các trường cần thiết theo policy. Bản tự khai không xác minh được không đủ.
4. **Authorization** quyết định nhánh, workflow, repo, môi trường và bộ điều kiện nào được phép tạo artifact chạy production.
5. **Đánh giá rủi ro** xét dependency, lỗ hổng, cấu hình và exception hợp lệ; kiểm tra chữ ký không thay thế bước này.

### 7.2. Chứng cứ và giới hạn của chứng cứ

Khi nhận được attestation “build thành công từ commit X”, vẫn cần xem: ai có thể sửa workflow, nguồn dependency trong build là gì, runner có bị người khác viết vào không, có bước tải binary không được kiểm soát không và attestation có thực sự được tạo bởi builder được tin cậy không.

SLSA (Supply-chain Levels for Software Artifacts) cung cấp một khuôn khổ liên quan đến **cải thiện bảo đảm của chuỗi cung ứng**, đặc biệt với provenance và môi trường build. Dùng phiên bản đặc tả đang áp dụng để đặt mục tiêu, nhưng **không coi một nhãn mức độ như bằng chứng rằng package không có lỗ hổng**.

SBOM (Software Bill of Materials) giúp lập danh mục thành phần để theo dõi tác động khi có lỗ hổng hoặc thông báo thu hồi. Cần biết **SBOM được tạo ở đâu, ứng với digest nào, có bao phủ dependency gián tiếp và package được thêm ở runtime không**. SBOM sai, cũ hoặc thiếu thành phần có thể dẫn đến cảm giác an toàn giả.

## 8. Runtime là một boundary khác

Ngay cả khi binary đã được build và ký đúng, mã phụ thuộc vẫn chạy trong môi trường có dữ liệu và quyền thực. Một dependency có thể lỗi logic, bị khai thác qua input hoặc thực hiện hành vi vượt chức năng được mong đợi.

Áp dụng **least privilege** ở runtime:

- Chạy dưới identity riêng, không cấp quyền root/admin khi không cần.
- Dùng file-system và thư mục ghi có phạm vi, tránh mount toàn bộ source, host filesystem hoặc secrets.
- Giới hạn network egress: SDK không cần gọi Internet thì không nên được kết nối tùy ý.
- Phân vùng tenant và service theo workload identity, network policy và quyền truy vấn dữ liệu.
- Tách plugin/extension có rủi ro cao khỏi tiến trình chứa bí mật khi có thể; dùng sandbox và IPC với hợp đồng chặt.
- Duy trì khả năng thay, vô hiệu hóa hoặc cách ly dependency rủi ro mà không phải mở rộng quyền hệ thống.

**Ví dụ:** một thư viện xử lý ảnh được xem là dependency “hợp lệ” nhưng nhận ảnh do người dùng tải lên. Nó vẫn là bề mặt tấn công parser. Việc library xuất hiện trong SBOM và image có chữ ký không thay thế việc giới hạn kích thước ảnh, quyền tiến trình, tài nguyên CPU/bộ nhớ và bảo vệ khỏi file độc hại.

### 8.1. Phân biệt dependency trong build và tại runtime

| Loại dependency | Khi nào có thể thực thi | Dữ liệu/quyền có nguy cơ | Kiểm soát ưu tiên |
| --- | --- | --- | --- |
| Build plugin, code generator | Lúc build | Source, token CI, artifact output | Runner cô lập, pin, secrets giới hạn, review script |
| Compiler/toolchain | Lúc build | Toàn bộ code được biên dịch, binary kết quả | Pin toolchain, provenance, build trust |
| Runtime library | Khi xử lý request/event | Dữ liệu người dùng, database, secret runtime | Input validation, sandbox, RBAC, egress |
| Container base image | Trước và trong runtime | Thư viện hệ thống, entrypoint, đặc quyền hệ điều hành | Digest, scanning, hardening, cập nhật |
| Remote SDK/service | Khi gọi API | Dữ liệu chia sẻ cho vendor, token gọi API | Egress contract, dữ liệu tối thiểu, credential scope |

Không gộp một nhãn `trusted dependency` cho tất cả các ngữ cảnh; **mức tin cậy phụ thuộc công việc và quyền được cấp**.

## 9. Quy trình quản trị dependency từ thêm mới đến gỡ bỏ

### 9.1. Onboarding một dependency mới

Một checklist thực tế:

1. **Nêu nhu cầu và owner:** tại sao cần package, chức năng nào dùng, có giải pháp ít phụ thuộc hơn không?
2. **Xác minh nguồn:** tên, registry, publisher/namespace, repository, quyền phát hành, lịch sử thay đổi và dấu hiệu mạo danh.
3. **Xác định graph:** dependency trực tiếp và gián tiếp, install script/native extension và bản phân phối trên các nền tảng.
4. **Đánh giá rủi ro:** thông báo lỗ hổng liên quan, mức được bảo trì, license và chu kỳ hỗ trợ; cân nhắc độ tin cậy của maintainer và quy trình phát hành.
5. **Áp dụng kiểm soát:** pin/lockfile/hash, mirror, allowlist nguồn, phân quyền CI/runtime, egress và chứng cứ build thích hợp.
6. **Review và thử nghiệm:** kiểm tra thay đổi code/lockfile, test functionality và security; xác minh không xuất hiện script hoặc binary ngoài dự kiến.
7. **Theo dõi sau phát hành:** owner chịu trách nhiệm CVE/advisory, bản cập nhật, thay đổi maintainer, deprecation và tình trạng ngoại lệ.

Một thư viện phụ thuộc nhỏ nhưng cần quyền chạy script vào lúc cài và kết nối Internet có thể có rủi ro khác đáng kể so với thư viện thuần túy không thực thi code trước build.

### 9.2. Cập nhật dependency có kiểm soát

Không nên đặt chính sách “cập nhật tất cả lên `latest` rồi tự động deploy production” cho mọi package. Nhưng cũng không nên pin mãi phiên bản cũ:

- Công cụ tự động có thể **đề xuất** version update và tạo PR kèm diff manifest, lockfile, SBOM và phát hiện rủi ro.
- Review phạm vi thay đổi, install scripts, publisher, artifact digest, transitive graph; ưu tiên bản vá cần thiết theo mức phơi bày và khả năng khai thác.
- Test regression và bảo mật; qua canary để theo dõi sự cố trước khi mở rộng.
- Khi patch chưa khả dụng, đánh giá biện pháp giảm rủi ro như tắt tính năng, chặn input/egress, cô lập workload; có owner và thời hạn xử lý.

Phiên bản được đề nghị cập nhật nên được đánh giá như **đầu vào mới ở boundary**, kể cả khi tên package không đổi. Kẻ tấn công có thể chiếm quyền phát hành chính một package vốn rất đáng tin.

### 9.3. Thu hồi hoặc ngừng dùng dependency

Khi package bị rút khỏi registry, chứng cứ build không hợp lệ, tài khoản publisher bị chiếm hoặc phát hiện backdoor, cần:

- Chặn phiên bản/digest bị ảnh hưởng ở resolver, build và deployment policy; cảnh báo owner.
- Tìm tất cả artifact và workload đang dùng thành phần đó qua inventory/SBOM có liên kết digest.
- Xác định phạm vi exposure và credential có thể bị mã độc truy cập; thu hồi, xoay khóa hoặc cô lập theo đánh giá sự cố.
- Thay thế, rollback tới **artifact đã được xác minh an toàn**, rebuild từ nguồn được phép và theo dõi dấu hiệu xâm nhập.
- Lưu bằng chứng incident và cập nhật allowlist, policy, test để ngăn tái diễn.

**Rollback không mặc định là an toàn.** Bản cũ có thể chứa lỗ hổng khác, đã mất hỗ trợ hoặc cần schema migration. Phải xác minh bất biến bảo mật, tương thích dữ liệu và phạm vi ảnh hưởng trước khi rollback.

## 10. Fail securely khi nguồn phụ thuộc hoặc hệ thống xác minh lỗi

Đặt chính sách trước khi gặp sự cố: điều gì xảy ra nếu registry không truy cập được, attestation thiếu, signature không kiểm chứng được, cache cũ bị lỗi, scanner timeout hoặc hệ thống policy tạm ngưng?

| Sự cố | Hành vi an toàn mặc định | Phương án vận hành đã chuẩn bị |
| --- | --- | --- |
| Registry nội bộ không trả lời | Không fallback tự động sang public cho scope nội bộ | Dùng cache/mirror có chứng cứ integrity và đã được policy phê duyệt |
| Digest không khớp | Dừng cài/triển khai artifact đó | Tìm bản đã phê duyệt, giữ bằng chứng thay đổi |
| Signature hoặc provenance không hợp lệ | Từ chối deployment nhạy cảm | Điều tra trust root/identity, tái phát hành bằng pipeline đúng |
| Vulnerability scan timeout | Không tự coi kết quả là “an toàn” | Chính sách risk-based rõ ràng; giữ trạng thái chờ hoặc dùng artifact đã kiểm chứng |
| Dependency bị thu hồi sau deploy | Không tự tiếp tục rollout bản mới | Cô lập/chặn bản rủi ro, rà soát artifact đang chạy |
| CI runner hoặc signing identity bị nghi chiếm | Dừng publish từ identity đó | Thu hồi credential, điều tra log, cấp identity mới theo kiểm soát |

**Tính sẵn sàng** là yêu cầu quan trọng nhưng không phải lý do để tắt mọi kiểm tra. Có thể duy trì mirror nội bộ, artifact cache đã xác minh, policy snapshot có hạn, kênh phát hành dự phòng và quy trình khẩn cấp. Cần thiết kế chúng **trước sự cố** và kiểm thử chúng.

Trong trường hợp khẩn cấp, cơ chế **break-glass** (nếu được tổ chức cho phép) phải có người phê duyệt có thẩm quyền, phạm vi và thời hạn ngắn, audit độc lập, giới hạn artifact/môi trường và rà soát hậu kiểm. Không biến `SKIP_SIGNATURE_CHECK=true` thành đường thường trực để deploy tùy ý.

## 11. Mô phỏng quyết định nhận artifact tại deployment

Pseudocode dưới đây minh họa các kiểm tra bắt buộc. Đây **không phải API của một sản phẩm cụ thể**:

```python
def evaluate_release(candidate, target_environment, verified_context):
    # Không tin mọi trường do client hoặc người upload tự khai.
    if target_environment not in APPROVED_ENVIRONMENTS:
        return deny("unknown_environment")

    if not is_allowed_registry(candidate.registry, target_environment):
        return deny("registry_not_allowed")

    blob = fetch_by_digest(candidate.registry, candidate.digest)
    if blob is None or sha256(blob) != candidate.digest:
        return deny("digest_missing_or_mismatch")

    sig = verify_signature(
        artifact=blob,
        approved_trust_roots=TRUST_ROOTS[target_environment],
    )
    if not sig.valid or not signer_allowed(sig.identity, target_environment):
        return deny("signature_or_signer_denied")

    provenance = verify_provenance(
        artifact_digest=candidate.digest,
        approved_attestors=ATTESTORS[target_environment],
    )
    if not provenance.valid:
        return deny("unverified_provenance")

    if not approved_source_and_workflow(
        provenance.source_repo,
        provenance.commit,
        provenance.builder_identity,
        provenance.workflow_ref,
        target_environment,
    ):
        return deny("unapproved_build_origin")

    risk = security_policy.evaluate(
        artifact_digest=candidate.digest,
        dependency_inventory=load_verified_inventory(candidate.digest),
        target_environment=target_environment,
        verified_context=verified_context,
    )
    if not risk.allowed:
        return deny("security_policy_denied")

    return allow(
        artifact_digest=candidate.digest,
        environment=target_environment,
        policy_version=security_policy.current_version,
    )
```

Tất cả các phép kiểm tra phải được triển khai bằng thuật toán/định dạng và thư viện xác minh phù hợp. Đặc biệt, `sha256(blob) == candidate.digest` ở đây chỉ diễn tả so khớp nội dung; ứng dụng thật phải chuẩn hóa định dạng digest, thuật toán được phép và cách truy xuất artifact. Việc tự lấy `candidate.digest` từ request **chưa chứng minh digest đó đã được phê duyệt**: policy còn phải ràng buộc digest với nguồn, workflow và yêu cầu release hợp lệ.

### 11.1. Không tin thông tin attestation như dữ liệu có quyền

Một file JSON có dòng `"builder": "trusted-ci"` không tự trở thành chứng cứ. Cần kiểm tra chữ ký, issuer, chủ thể phát hành, đối tượng được attestation áp dụng, tính liên kết với bytes thực và chính sách cho builder. Nếu không có xác minh, attacker có thể tự tạo metadata “đã qua security gate”.

## 12. Tình huống thực hành: package nội bộ bị dependency confusion

**Bối cảnh:** Đội phát triển có thư viện `@internal/ledger-client` dùng trong dịch vụ thanh toán. Một nhóm thử nghiệm cấu hình thêm registry công khai vào CI để giảm lỗi tải package. Lockfile của dự án không được kiểm tra trong PR. Runner có thể đọc token ghi artifact và kết nối Internet. Sau đó xuất hiện package cùng tên hoặc tương tự trên registry công khai, có install script tải một file thực thi.

**Yêu cầu đánh giá:**

1. Liệt kê ít nhất ba trust boundary mà mã không được tin có thể vượt qua.
2. Chỉ ra ba nguyên nhân gốc khiến attacker có thể từ package public tiến đến quyền CI.
3. Đưa ra cách chặn sự cố ngay và cách phục hồi pipeline an toàn.
4. Lập bộ test chứng minh tên package nội bộ không bao giờ được resolve từ public.
5. Đánh giá vì sao chỉ cài bản mới rồi “chạy dependency scanner” là chưa đủ.

**Phân tích tham khảo:**

1. **Public registry → dependency resolver**, **package install hook → CI runner**, **runner → artifact registry**. Nếu artifact bị phát hành và deploy, còn có boundary **registry → production**.
2. Resolver có fallback không kiểm soát; thiếu cơ chế pin/lockfile review; runner cho phép script chạy với quyền đọc credential và egress rộng. Ngay cả khi không có lỗi resolver, tên tương tự có thể khiến người phát triển nhập nhầm package.
3. Cô lập runner, vô hiệu token có thể đã lộ, dừng release chứa gói nghi vấn, tìm artifact và workload bị ảnh hưởng. Sửa source mapping, pin/kiểm tra integrity, giới hạn secrets, dùng runner sạch và tái build từ commit được phê duyệt. Không tái dùng cache CI chưa được kiểm tra.
4. Dùng cấu hình CI thực: thử tên `@internal/ledger-client` khi private registry có/không có package, trong trạng thái mirror timeout, với cache rỗng và có cache. Kết quả phải là lấy từ nguồn nội bộ chính xác hoặc **fail closed**; tuyệt đối không tự lấy từ public. Đồng thời test install script không truy cập được production secrets.
5. Scanner chỉ kiểm tra phần rủi ro nó nhận diện được, phụ thuộc vào thông tin lỗ hổng và dữ liệu inventory. Một package độc hại mới có thể không có CVE, và mã có thể đã thực thi trong lúc cài trước khi scan. Cần ngăn và giới hạn thực thi từ đầu, xác minh nguồn, rà soát artifact và điều tra quyền đã lộ.

### 12.1. Một thiết kế đề xuất cho CI sau khắc phục

```mermaid
flowchart TD
  PR["PR thay đổi dependency"] --> CHECK["Review manifest + lockfile + owner"]
  CHECK --> RES["Resolver với scope registry cố định"]
  RES -->|Nguồn không được phép| STOP["Dừng build, ghi lý do"]
  RES -->|Được phép| SANDBOX["Cài đặt trong runner không có secrets production"]
  SANDBOX --> TEST["Test + inventory + kiểm tra policy"]
  TEST -->|Không đạt| STOP
  TEST -->|Đạt| RELEASE["Release từ nhánh được bảo vệ"]
  RELEASE --> SIGN["Build artifact + provenance + chữ ký"]
  SIGN --> DEPLOY["Gate xác minh digest, signer, builder và risk"]
  DEPLOY -->|Không đạt| STOP
  DEPLOY -->|Đạt| PROD["Production"]
```

Mục tiêu không phải loại bỏ mọi dependency từ bên ngoài; mục tiêu là **chỉ cho mã vượt ranh giới sau khi nguồn được xác định, nội dung được ràng buộc với chứng cứ và quyền được giới hạn theo tác vụ**.

## 13. Kiểm thử và bằng chứng trong security review

Một review supply chain nên đòi hỏi **bằng chứng kiểm thử tại các điểm boundary**, thay vì chỉ ảnh chụp dashboard “scan passed”.

| Kiểm thử | Đầu vào hoặc điều kiện | Kỳ vọng |
| --- | --- | --- |
| Dependency namespace | Scope nội bộ không tìm thấy package | Resolver từ chối; không dùng registry công khai |
| Package tên gần giống | PR thay package được duyệt bằng tên tương tự | Policy/review phát hiện thay đổi source/name |
| Lockfile drift | Manifest và lockfile không khớp | CI thất bại thay vì tự sửa lockfile trong release |
| Integrity mismatch | Bytes artifact khác digest được chọn | Cài/triển khai bị chặn, có audit |
| Mạo danh signer | Artifact ký bằng identity ngoài allowlist | Deployment gate từ chối dù chữ ký hợp lệ về kỹ thuật |
| Provenance sai nguồn | Artifact build từ fork hoặc workflow không được duyệt | Từ chối production |
| PR từ fork độc hại | PR cố đọc secret/publish artifact | Runner không có secret hoặc quyền publish |
| Script lúc cài | Package thử có install hook kiểm tra network/secret | Sandbox chặn tài nguyên bị cấm hoặc policy không cho script chạy |
| Dependency gián tiếp | Top-level package kéo gói mới ngoài allowlist | Lockfile/SBOM diff và policy phát hiện trước deploy |
| Runtime egress | Plugin thử gọi endpoint ngoài danh sách | Network policy từ chối, log tối thiểu không lộ dữ liệu |
| Scanner/policy outage | Hệ thống kiểm chứng lỗi hoặc timeout | Không bỏ qua xác minh, dùng phương án đã phê duyệt hoặc dừng |
| Rollback | Thử quay về artifact trước khi nâng cấp | Digest vẫn được kiểm tra và bất biến bảo mật vẫn giữ |

Ngoài kết quả PASS/FAIL, cần lưu **commit, policy version, artifact digest, identity của builder/signer, bằng chứng review, test run, thời điểm và người/phần mềm phê duyệt**. Các bản ghi audit phải được phân quyền đọc, bảo vệ tính toàn vẹn và hạn chế chứa token hoặc thông tin nhạy cảm.

### 13.1. Metrics giúp phát hiện yếu tố ngoài ý muốn

- Số dependency chưa có owner, chưa xác định nguồn hoặc chưa được review.
- Số build tải từ registry ngoài allowlist, số package name collision và lỗi kiểm tra integrity.
- Tỉ lệ artifact production có provenance/chữ ký được **xác minh**, không chỉ “được gắn”.
- Tỉ lệ pipeline sử dụng runner không có secrets production khi build PR.
- Thời gian phát hiện và khắc phục dependency có lỗ hổng phù hợp mức rủi ro.
- Số lần dùng break-glass, thời gian còn hiệu lực và số ngoại lệ quá hạn.
- Số artifact/tag hoặc workflow phát hành không khớp với chính sách cho phép.

Các số liệu chỉ có ý nghĩa khi gắn với phạm vi và mục tiêu. “100% image có chữ ký” không chứng minh image không có backdoor; một bản phát hành từ builder bị chiếm cũng có thể được ký đúng.

## 14. Checklist review trước khi triển khai

Đối với kiến trúc có dependency hoặc CI/CD, người review nên hỏi:

1. **Inventory:** Đã liệt kê dependency trực tiếp, gián tiếp, build plugins, container base images, tooling và runtime extensions chưa?
2. **Trust boundary:** Thành phần nào nhận mã/dữ liệu ngoài? Ai kiểm soát nguồn, ai quyết định chạy, ai cấp quyền sau khi nhận?
3. **Source selection:** Registry, namespace và cách xử lý fallback có được quy định rõ và thử bằng cấu hình thật không?
4. **Integrity:** Phiên bản, lockfile, content digest và cơ chế chống sửa artifact/tag đã được kiểm soát chưa?
5. **Provenance:** Có xác minh builder, source commit, workflow và artifact subject bằng trust root phù hợp không?
6. **Least privilege:** PR runner, build, publish/sign, deploy và runtime có identity và quyền riêng biệt không?
7. **Defense in depth:** Nếu package hợp lệ bị chiếm maintainer, những lớp nào còn chặn hoặc giảm thiệt hại?
8. **Secure defaults:** Package thiếu nguồn, signature/provenance lỗi, scanner timeout và registry outage có bị xử lý an toàn không?
9. **Update/incident:** Có owner chịu trách nhiệm cập nhật, điều tra, cách ly và thu hồi component không?
10. **Verification:** Có negative tests chứng minh package ngoài scope, artifact sai nguồn, signer lạ và script độc hại đều bị chặn không?

Đầu ra có thể kiểm tra gồm **bản đồ luồng cung ứng**, chính sách registry/dependency/build/deploy, ma trận quyền theo job, danh sách artifact/digest, quy trình quản lý sự cố và bộ test tích hợp chạy qua các trust boundary.

## 15. Ghi nhớ cốt lõi

**Supply chain boundary** xuất hiện mỗi khi hệ thống đưa mã, metadata hoặc artifact từ một chủ thể hay môi trường ít được kiểm soát hơn vào quá trình build, phát hành hoặc chạy production. Một package có tên quen thuộc, một tag image đã dùng lâu hay một chữ ký hợp lệ **không tự động chứng minh sự an toàn**.

Vận dụng các nguyên tắc thiết kế an toàn như sau:

- **Đặc quyền tối thiểu:** dependency, CI runner, signer, publisher và workload chỉ nhận những quyền cần cho tác vụ.
- **Mặc định an toàn:** từ chối package không rõ nguồn, artifact không khớp digest, provenance thiếu hoặc identity không được phê duyệt.
- **Phòng vệ chiều sâu:** kết hợp source allowlist, pinning, code review, provenance, kiểm tra policy, isolation, scanning, audit và runtime restriction.
- **Giảm bề mặt tấn công:** hạn chế install scripts, nguồn tải, quyền egress, secrets, nhánh release và plugin thực thi động.
- **Fail securely:** mất registry hoặc hỏng bộ xác minh không trở thành lý do chấp nhận mã ngoài policy; cơ chế khẩn cấp phải có điều kiện, thời hạn và audit.

Khi review một dependency mới hay một thay đổi CI, hãy luôn hỏi **“Ai có thể thay bytes này, ai xác minh nguồn gốc, quyền nào được cấp sau khi nhận, và điều gì xảy ra khi kiểm tra thất bại?”**. Đó là cách biến ranh giới chuỗi cung ứng từ một giả định mơ hồ thành quyết định kiến trúc có thể kiểm chứng.
