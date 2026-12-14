# Kịch bản image độc hại và chiếm quyền tài khoản registry

> **Bối cảnh mô-đun:** **DEVSECOPS_CONTAINER_SECURITY** xây dựng tư duy bảo mật container từ lúc thiết kế và build image, quét lỗ hổng, tạo SBOM, phân phối qua registry cho đến khi chạy workload. Bài học thuộc chương **Mô hình đe dọa** tập trung vào hai rủi ro chuỗi cung ứng: **image chứa hành vi độc hại được đưa vào hệ thống** và **danh tính có quyền đối với registry bị chiếm dụng**. Những rủi ro này liên quan trực tiếp đến kiểm soát đặc quyền Linux, secret, Pod/Kubernetes policy, giám sát runtime và ứng phó sự cố.

Một image có thể hoàn toàn hợp lệ về mặt định dạng OCI, được lưu trong registry riêng và không có CVE nghiêm trọng nhưng vẫn chứa đoạn mã đánh cắp thông tin hoặc thực hiện thao tác trái phép. Một tài khoản registry có thể sử dụng mật khẩu mạnh nhưng vẫn bị lạm dụng nếu token CI/CD lộ, quyền push được cấp quá rộng hoặc workflow phát hành bị chiếm quyền. **Độ tin cậy của image phụ thuộc vào chuỗi danh tính, quyền và bằng chứng từ source đến lúc triển khai**, không phụ thuộc riêng vào nơi image được lưu.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định tài sản cần bảo vệ, tác nhân, điểm vào, ranh giới tin cậy và mục tiêu của kẻ tấn công trong chuỗi cung ứng container.
2. Diễn giải các kịch bản image độc hại từ base image, dependency, build pipeline, registry và quy trình triển khai; phân biệt **hành vi độc hại** với **lỗ hổng vô tình**.
3. Mô hình hóa cách chiếm quyền tài khoản hoặc token registry dẫn đến thay đổi tag, phân phối artifact giả, phá hoại hoặc đánh cắp dữ liệu và ảnh hưởng dây chuyền đến Kubernetes.
4. Đặt kiểm soát ở nhiều ranh giới: danh tính CI, quyền push/pull, digest pinning, chữ ký và provenance, admission policy, sandbox runtime và log kiểm toán.
5. Lập kế hoạch phát hiện, cô lập, khôi phục và bảo toàn chứng cứ khi phát hiện dấu hiệu image bị thay thế hoặc registry bị truy cập trái phép.

## 2. Môi trường giả định và phạm vi mô hình đe dọa

Giả sử nhóm vận hành ứng dụng `orders-api` theo quy trình:

- Developer sửa code trong Git, tạo pull request và hợp nhất vào nhánh phát hành.
- CI/CD đọc source, lấy base image và dependency, build image, tạo SBOM, quét lỗ hổng và đẩy artifact lên registry `registry.example.org`.
- Công cụ triển khai cập nhật Deployment trong Kubernetes. Node kéo image về và khởi chạy Pod với service account, secret và quyền mạng đã cấp.
- Hệ thống thu thập audit log từ Git/CI/registry/cluster và telemetry từ runtime.

Registry có các repository `team/orders-api` và `team/base`. Vai trò giả định gồm developer, release job, registry administrator, cluster deployer và read-only workload puller. Đây là **hệ thống minh họa**, không phải cấu hình của một nhà cung cấp cụ thể.

~~~mermaid
flowchart LR
    Dev["Developer / Git"] -->|PR / commit| CI["CI build runner"]
    Base["Base image + packages"] --> CI
    CI -->|"Push image, SBOM, attestations"| Reg[("Container registry")]
    CI -->|"Release metadata"| GitOps["GitOps / CD"]
    GitOps -->|"Image reference"| K8s["Kubernetes API + admission"]
    Reg -->|"Pull by digest"| Node["Worker node / runtime"]
    K8s --> Node
    Node --> Pod["orders-api Pod"]
    Pod -->|"API token / secrets"| Secrets["Kubernetes + external services"]
    IdP["Identity provider / CI credentials"] --> CI
    IdP --> Reg
    Reg -. "Audit events" .-> Mon["Security monitoring"]
    CI -. "Build evidence" .-> Mon
    K8s -. "Audit events" .-> Mon
    Pod -. "Runtime signals" .-> Mon
~~~

### 2.1. Tài sản và hậu quả cần bảo vệ

| Tài sản | Giá trị cần bảo vệ | Hậu quả nếu bị xâm phạm |
|---|---|---|
| Source, dependency lockfile, build recipe | Tính toàn vẹn của nội dung sẽ được build | Mã độc được tích hợp ngay trước hoặc trong build |
| Build runner, credential và signing identity | Khả năng tạo artifact/attestation được hệ thống tin | Artifact giả có vẻ được phát hành hợp lệ |
| Image manifest, layer, digest và tag | Tính toàn vẹn và khả năng truy vết bản phát hành | Workload nhận nội dung khác kỳ vọng |
| Registry account, token, repository và policy | Quyền đọc/ghi/xóa và khả năng phân phối image | Image bị thay thế/xóa; artifact riêng tư bị tải về trái phép |
| SBOM, provenance, chữ ký/attestation | Khả năng kiểm chứng thành phần và nguồn gốc | Quyết định tin cậy dựa vào bằng chứng giả hoặc thiếu |
| Deployment, service account, secret, node | Tính toàn vẹn workload và bí mật vận hành | Đánh cắp secret, thao tác API trái phép, lan sang dịch vụ khác |
| Audit log, sự kiện CI và registry | Phát hiện và điều tra sau sự cố | Không xác định được phạm vi và thời điểm bị chiếm quyền |

### 2.2. Tác nhân và năng lực giả định

- **Người ngoài:** Có thể đăng public image/package, gửi pull request hoặc tìm cách lừa người dùng lộ thông tin xác thực; ban đầu **không** có quyền với registry nội bộ.
- **Kẻ nắm credential bị lộ:** Sở hữu token hoặc phiên đăng nhập đã bị rò rỉ; phạm vi hành động **bị giới hạn bởi quyền thực tế của credential đó**.
- **Người nội bộ hoặc tài khoản đã được cấp quyền quá mức:** Có quyền build, push, sửa tag, xóa artifact hoặc thay đổi policy tương ứng.
- **Nguồn cung ứng bị xâm phạm:** Base image, thư viện, build plugin, runner hoặc hệ thống ký có thể tạo ra artifact độc hại dù developer không cố ý.

Đây là các giả định để thiết kế phòng thủ, **không khẳng định có một vụ xâm nhập thực tế**. Mức độ rủi ro thay đổi theo registry, cơ chế xác thực, thiết kế pipeline và quyền runtime.

### 2.3. Ranh giới tin cậy

| Ranh giới | Câu hỏi mà hệ thống phải trả lời |
|---|---|
| Internet → source/package/base image | Ai có thể tạo nội dung đầu vào? Nguồn, version và digest được xác minh thế nào? |
| Source → build runner | Commit nào được phép phát hành? Ai có thể chỉnh workflow và script build? Runner có bị lẫn state hay secret giữa job? |
| Build runner → registry | Danh tính nào được push tới repository nào? Có quyền overwrite tag/xóa image không? Artifact được ký khi nào và bởi ai? |
| Registry → CD/Kubernetes | Cluster có thực thi **đúng digest** đã được kiểm tra/phê duyệt không? Ai có quyền sửa image reference? |
| Kubernetes → Pod → nội bộ | Workload được phép đọc secret, gọi API và kết nối tới hệ thống nào? Nếu mã độc chạy, blast radius là bao nhiêu? |
| Hệ thống → audit/monitoring | Có log độc lập với danh tính bị chiếm không? Có đủ bằng chứng để truy vết thay đổi artifact và danh tính? |

**Phạm vi trực tiếp của bài:** Hai kiểu sự cố dẫn đến image độc hại được phân phối hoặc chạy. Các kịch bản như chiếm quyền Kubernetes API, ransomware trên node hay đột nhập Git là **đường vào/khâu lan truyền** trong mô hình; mỗi hệ thống cần threat model riêng nếu phân tích sâu.

## 3. Phương pháp lập mô hình đe dọa cho chuỗi cung ứng image

Một threat model hữu ích mô tả **ai thực hiện hành động nào, qua ranh giới nào, để tác động đến tài sản nào**, rồi gắn biện pháp kiểm soát có thể kiểm chứng. Có thể dùng STRIDE làm khung hỏi:

| Nhóm STRIDE | Biểu hiện trong bài toán registry/image |
|---|---|
| **S — Spoofing** (giả mạo) | Dùng credential CI, registry token hoặc signing identity không thuộc người gọi |
| **T — Tampering** (sửa đổi) | Thay tag sang digest khác, chỉnh build workflow, cài mã độc vào dependency |
| **R — Repudiation** (phủ nhận) | Không đủ audit để xác định actor đã push, re-tag hoặc thay policy |
| **I — Information disclosure** (lộ dữ liệu) | Pull trái phép image private, đọc secret trong layer hoặc đánh cắp dữ liệu runtime |
| **D — Denial of service** (gián đoạn) | Xóa image/tag, chặn pull, làm repository không còn artifact phát hành hợp lệ |
| **E — Elevation of privilege** (leo thang quyền) | Token chỉ cần push một repo nhưng được cấp quản trị nhiều repo; mã trong Pod tận dụng RBAC hoặc mount quá rộng |

Để phân tích một kịch bản, hãy đi qua các câu hỏi:

1. **Tiền điều kiện:** Kẻ tấn công cần quyền push, sửa workflow, đổi tag hay chỉ cần publish public dependency?
2. **Đường tấn công:** Có những bước nào từ đầu vào tới hành vi runtime? Bước nào bắt buộc, bước nào chỉ là một khả năng?
3. **Điểm kiểm soát:** Ai kiểm chứng source, artifact, signer, provenance và digest? Các bước kiểm chứng có thật sự chặn release?
4. **Tín hiệu:** Có log nào chứng minh trạng thái trước/sau và xác định danh tính thực hiện hành động?
5. **Ảnh hưởng còn lại:** Nếu một lớp phòng thủ bị vượt qua, lớp nào giới hạn quyền của workload để giảm hậu quả?

Ví dụ câu phát biểu đe dọa tốt:

> Một token release có quyền push repository `team/orders-api` bị lộ. Kẻ tấn công dùng token này thay đổi digest gắn với tag `prod`. Nếu CD chỉ triển khai theo tag và không kiểm tra chữ ký/digest, một lần khởi tạo Pod mới có thể kéo artifact không được phép và chạy dưới service account có quyền gọi API nội bộ.

Câu này chỉ rõ **tác nhân, tiền điều kiện, ranh giới, tác động và nơi đặt kiểm soát**. Câu “registry không an toàn” quá chung để kiểm chứng.

## 4. Kịch bản 1 — Image độc hại vào pipeline qua thành phần phụ thuộc

### 4.1. Đường tấn công khái niệm

Giả sử một dependency hoặc base image mà dự án tin tưởng bị thay đổi bởi nguồn không đáng tin, hoặc một maintainer có quyền publish bị chiếm tài khoản. Pipeline vẫn build thành công và push image dưới tên chính thức.

~~~mermaid
flowchart LR
    X["Nguồn dependency/base bị xâm phạm"] --> A["CI tải bản chứa payload"]
    A --> B["Image build thành công"]
    B --> C["Scanner không nhận diện mã độc"]
    C --> D["Registry nhận artifact"]
    D --> E["CD triển khai"]
    E --> F["Payload chạy trong Pod"]
    F --> G["Lạm dụng secret / mạng / API theo quyền hiện có"]
~~~

Đây là **mô hình hành vi** dùng để tìm vị trí đặt kiểm soát, không phải hướng dẫn tạo payload.

Một image độc hại có thể thực hiện công việc ứng dụng bình thường và đồng thời có logic không được phê duyệt, ví dụ gửi biến môi trường tới đích lạ, tải executable khác khi khởi động hoặc định kỳ truy cập nội bộ. CVE scanner phát hiện **lỗ hổng được lập danh mục**, không nhất thiết phát hiện ý đồ độc hại. Image có SBOM cũng không bảo đảm mọi thành phần hoặc mọi hành vi đều an toàn.

### 4.2. Các biến thể cần cân nhắc

| Điểm đưa vào | Điều kiện thuận lợi | Dấu hiệu điều tra | Biện pháp hạn chế |
|---|---|---|---|
| Base image | Dùng tag có thể thay đổi; nguồn không được kiểm chứng | Digest nền thay đổi không gắn với quyết định nâng version | Pin base bằng digest; quy trình cập nhật và kiểm tra nguồn |
| Dependency | Không khóa version, tải từ registry không tin cậy | Lockfile/dependency graph thay đổi bất thường; package publish bởi actor lạ | Lockfile/hash, allowlist nguồn, review và SBOM |
| Build script/plugin | Quyền sửa workflow được cấp rộng | Build chạy thêm job/script không được review; provenance khác kỳ vọng | Branch protection, tách reviewer, runner tạm thời, hạn chế secret |
| Image layer | Copy toàn bộ context hoặc đưa file ngoài ý muốn vào image | File/entrypoint khác so với review; scanner phát hiện secret hoặc binary lạ | Build context tối thiểu, multi-stage, kiểm tra image cuối |
| Runtime bootstrap | Cho phép container tải code mới khi khởi động | Kết nối outbound/tiến trình mới không phù hợp baseline | Giới hạn egress, readonly rootfs, non-root, runtime monitoring |

Chặn riêng “CVE CRITICAL” sẽ không ngăn toàn bộ kịch bản. Cần đo tính toàn vẹn của **đầu vào và quy trình build**, không chỉ tính dễ tổn thương của thư viện.

### 4.3. Chữ ký và provenance có đủ chưa?

- **Chữ ký image** gắn artifact (thường theo digest) với một khóa/danh tính. Nó chứng minh quan hệ mật mã với danh tính được tin, **không chứng minh phần mềm không độc hại**.
- **Provenance/attestation** có thể mô tả nguồn, workflow và môi trường build. Giá trị của nó phụ thuộc độ tin cậy của builder, quy trình phát hành và **việc verifier so khớp đúng các trường kỳ vọng**.
- Nếu pipeline đã bị xâm phạm nhưng vẫn được phép ký, image độc hại có thể có chữ ký hợp lệ của chính tổ chức. Lúc đó phải điều tra **nguồn build và phạm vi signing identity**, không chỉ trạng thái “signature verified”.
- SBOM hỗ trợ nhìn thấy thành phần và rà soát CVE, nhưng không phải cơ chế phát hiện hoàn chỉnh cho malicious logic.

Vì vậy nên kết hợp review source, kiểm soát dependency, builder identity, artifact provenance, chữ ký, admission và quyền runtime.

## 5. Kịch bản 2 — Chiếm quyền tài khoản registry rồi thay image phát hành

### 5.1. Điểm bắt đầu có thể xảy ra

Một danh tính có quyền registry có thể bị chiếm theo nhiều đường: lừa đăng nhập, reuse credential, token rò trong CI log, secret bị commit, runner bị xâm phạm hoặc quyền chia sẻ chưa bị thu hồi khi nhân sự thay đổi. **2FA bảo vệ bước đăng nhập của người dùng** nhưng không thay thế hạn chế và bảo vệ **access token đã phát hành**.

Các kiểu quyền cần phân biệt:

- **Pull/read**: tải image, metadata và artifact được cấp quyền. Nếu kho private chứa mã nhạy cảm hoặc secret bị nhúng sai, đây có thể là sự cố lộ thông tin.
- **Push/write**: đưa image/tag/artifact mới lên repository cho phép; có thể can thiệp đường phát hành nếu hệ thống deploy tin những tên đó.
- **Delete/administration**: xóa artifact, đổi quyền truy cập, tạo/xóa token hoặc thay cấu hình registry tùy nhà cung cấp.

Chiếm một token **read-only** không tự cho phép đẩy image. Phạm vi tác động chỉ có thể được khẳng định sau khi kiểm tra **scope, resource, expiration, audience và sự kiện thực tế** của credential bị lộ.

### 5.2. Chuỗi tấn công và điểm chặn

~~~mermaid
flowchart TD
    A["Credential registry bị lộ/chiếm"] --> B{"Quyền hiệu lực?"}
    B -->|"Read-only"| C["Pull image private / metadata"]
    B -->|"Push vào repo phát hành"| D["Đẩy artifact hoặc gắn lại tag"]
    B -->|"Admin/delete"| E["Sửa policy / xóa artifact"]
    D --> F{"CD kiểm chứng digest + signer + nguồn build?"}
    F -->|"Không hoặc sai cấu hình"| G["Workload có thể nhận image không được duyệt"]
    F -->|"Có, enforce đúng"| H["Chặn image không đạt chính sách"]
    G --> I{"Quyền runtime hạn chế?"}
    I -->|"Yếu"| J["Ảnh hưởng tới secret / API / mạng có thể mở rộng"]
    I -->|"Mạnh"| K["Giới hạn mức tác động, vẫn cần điều tra"]
~~~

Một tag như `orders-api:prod` là **tham chiếu có thể trỏ sang digest mới**. Nếu actor có quyền thay tag và có Pod mới được tạo với tham chiếu tag, Pod có thể chạy nội dung khác lần trước. Hành vi cụ thể còn tùy `imagePullPolicy`, cache và cách CD tạo Pod. Kubernetes khuyến nghị dùng **digest** để cố định nội dung image; `imagePullPolicy: Always` không biến tag thành bất biến và không phải xác minh chữ ký. Khi đã pin digest chính xác, việc ai đó di chuyển tag **không tự thay đổi byte** mà Pod sẽ chọn theo digest đó.

### 5.3. Một tình huống theo dòng thời gian

| Mốc minh họa | Sự kiện | Điều quan sát được | Giải thích thận trọng |
|---|---|---|---|
| T0 | CI phát hành digest `sha256:A...` được phê duyệt | Build log, attestation, tag/digest mapping | Cần lưu bằng chứng artifact **đã được duyệt** |
| T1 | Registry ghi nhận hoạt động từ danh tính release ở thời điểm bất thường | Audit event, nguồn IP/identity/session nếu có | Bất thường là tín hiệu, **chưa tự chứng minh chiếm quyền** |
| T2 | Tag `prod` trỏ sang digest `sha256:B...` | Registry event hoặc ảnh chụp tag resolution | Cần đối chiếu release change/ticket và người ký |
| T3 | Một số Pod mới dùng digest B | Pod spec/status, image ID, admission log | Phạm vi ảnh hưởng phụ thuộc node, policy và thời gian triển khai |
| T4 | Runtime có outbound chưa từng thấy | Network log, DNS, process events | Cần kiểm chứng đích, process, mục đích; không suy đoán tự động là exfiltration |
| T5 | Nhóm an ninh xác nhận thay đổi không được phê duyệt | Kết hợp chứng cứ từ CI, registry, GitOps và runtime | Kích hoạt ứng phó sự cố và truy tìm mọi nơi digest B được chạy |

**Điều quan trọng:** Không thể chỉ nhìn “tag hiện trỏ tới digest B” để biết trước đó B được push như thế nào, bởi ai hay Pod nào từng chạy. Muốn điều tra phải **thu thập dữ liệu lịch sử** và liên kết theo identity, repository, digest, thời điểm và workload.

### 5.4. Biến thể trong cùng họ đe dọa

| Biến thể | Khả năng tác động | Phòng vệ nổi bật |
|---|---|---|
| Token CI có quyền push một repository bị lộ | Đẩy/tag artifact trong phạm vi repository ấy | Token chỉ theo job/repo, thời hạn ngắn, xác minh image trước deploy |
| Tài khoản admin registry bị chiếm | Thay quyền, xóa tag, thay policy hoặc truy cập nhiều kho | MFA/SSO cho người, tách quyền admin, quy trình phê duyệt, audit độc lập |
| Pipeline release bị thay nội dung | Có thể push **và ký** image độc hại bằng danh tính được tin | Bảo vệ workflow/branch, trusted builders, provenance và kiểm tra identity/nguồn |
| Signing key hoặc signing identity bị chiếm | Chữ ký từ danh tính được tin có thể bị lạm dụng | Bảo vệ khóa/identity, giới hạn workflow/branch, rotation và thu hồi tin cậy |
| Registry bị gián đoạn/xóa artifact | Deployment mới lỗi pull, phục hồi chậm | Retention/backup, artifact mirror có kiểm soát, kế hoạch khôi phục |
| Quyền read-only bị lộ | Image riêng tư bị tải về; có thể lộ IP/secret nếu đóng gói sai | Giới hạn pull, inventory artifact, không chứa secret trong image |

## 6. So sánh hai họ kịch bản: “image độc hại” và “registry takeover”

Hai kịch bản có thể xảy ra độc lập hoặc kết hợp:

| Khía cạnh | Image độc hại từ đầu vào/build | Chiếm quyền tài khoản registry |
|---|---|---|
| Tài sản ban đầu bị xâm phạm | Source, package, base image, script hoặc builder | Credential, token, session, role hoặc quyền quản trị |
| Điểm biến đổi dữ liệu | Trong quá trình tạo artifact | Tại kho phân phối hoặc quy tắc truy cập |
| Artifact có thể được ký hợp lệ? | Có, nếu pipeline chính thống build/ký nội dung xấu | Có, nếu attacker đồng thời chiếm signer hoặc pipeline; không tự động chỉ vì có quyền push |
| Quét CVE phát hiện? | Không bảo đảm vì malicious code không nhất thiết là CVE | Không: CVE scanner không phát hiện sự kiện dùng sai token |
| Bằng chứng mạnh | Commit, dependency, build provenance, SBOM/diff, signature | Registry audit, IAM/token scope, mapping tag/digest, event timeline |
| Điểm chặn | Source review, dependency trust, builder integrity, signing/admission | IAM, least privilege, short-lived auth, tag immutability, digest/signature policy |
| Dư chấn khi đã chạy | Runtime secrets, network, API, dữ liệu ứng dụng | Phụ thuộc artifact được phân phối và quyền Pod; ngoài ra có thể mất artifact |

**Quan hệ nhân quả:** Registry takeover là **một trong các con đường** để phân phối image độc hại, nhưng image độc hại cũng có thể được tạo trong pipeline hợp lệ mà không hề có sự kiện truy cập registry trái phép.

## 7. Ma trận rủi ro và ưu tiên theo ngữ cảnh

Thay vì gán xác suất tùy ý, đánh giá định tính theo dữ liệu đã biết: **khả năng tấn công có sẵn** (ví dụ credential tồn tại và quyền rộng), **độ quan sát được**, **khả năng chặn**, **mức ảnh hưởng tối đa hợp lý**. Bảng dưới đây là **ví dụ để thảo luận**, không phải đánh giá một hệ thống thật.

| Threat ID | Giả định và sự kiện | Tác động chính | Mức ưu tiên minh họa | Dữ liệu cần xác minh |
|---|---|---|---|---|
| T-01 | Release PAT dài hạn có push vào mọi repo, lộ trên runner | Thay artifact diện rộng | Cao | Scope, nơi lưu, thời hạn, audit và các repo quan trọng |
| T-02 | Public dependency thay đổi ngoài quy trình duyệt | Mã độc vào image được ký bởi pipeline chuẩn | Cao nếu ứng dụng xử lý secret/dữ liệu quan trọng | Lockfile, provenance, phạm vi fetch, runtime behavior |
| T-03 | Tag `prod` mutable và CD không kiểm soát digest | Sai lệch giữa artifact được duyệt và artifact chạy | Cao nếu khả năng push không được tách biệt | Tag history, admission, image ID của Pod |
| T-04 | Read-only token leak của repo public | Thấp hơn nếu không có dữ liệu riêng | Thấp/trung bình | Repo có thực sự public, quyền thực tế, metadata nhạy cảm |
| T-05 | Registry admin có quyền xóa toàn bộ nhưng không có recovery | Mất khả năng triển khai/khôi phục | Cao | Retention, backup, blast radius, break-glass procedure |

**Cách dùng:** Trong workshop, thay cột “mức ưu tiên minh họa” bằng nhận định dựa trên kiến trúc thật và lý do. Rủi ro thường cao hơn khi một credential có nhiều quyền, runtime chứa secret giá trị lớn hoặc không có audit/khả năng cô lập.

## 8. Thiết kế phòng vệ theo từng ranh giới

### 8.1. Trước build: quản lý đầu vào

- Chỉ cho phép source được review với branch protection, hạn chế người sửa workflow và quyền phê duyệt release.
- Pin base image bằng **digest có nguồn tin cậy**; cập nhật chủ động khi có bản vá thay vì giữ digest vĩnh viễn.
- Quản lý lockfile, tránh tự động lấy dependency từ nguồn không được duyệt; dùng kiểm tra khác biệt dependency/SBOM giữa các release.
- Hạn chế network/secret của build job; runner tạm thời và phân tách workload tin cậy khác mức.
- Kiểm tra các hành vi build không bình thường (bước tải/chạy mã ngoài ý muốn, output file thay đổi, artifact không khớp provenance).

### 8.2. Trong CI/CD: tách quyền phát hành

- Tách job **build/test** và job **release/push**; chỉ job được phê duyệt nhận quyền push.
- Dùng identity gắn với workflow và thời hạn ngắn khi nền tảng hỗ trợ (ví dụ OIDC federation). Nếu dùng token dài hạn, cấp theo repo và thao tác tối thiểu, có hạn và rotation.
- Không cấp quyền admin registry cho runner hoặc developer nếu họ chỉ cần push/pull.
- Không lưu token trong source, Dockerfile `ARG`/`ENV`, image layer hay log; sử dụng secret manager và cơ chế phát hành credential phù hợp.
- Bảo vệ signing key/identity khỏi người có thể sửa workflow hoặc job; ràng buộc phạm vi ký theo repo/ref/workflow khi có thể.

### 8.3. Tại registry: tính toàn vẹn và khả năng điều tra

- Phân quyền **pull**, **push**, **delete**, **manage policy** theo repository/team; quản lý tài khoản dịch vụ tách biệt tài khoản con người.
- Bật xác thực mạnh/SSO cho người quản trị; định kỳ rà token không dùng, session bất thường, tài khoản nghỉ việc và quyền thừa.
- Nếu registry hỗ trợ, bật **tag immutability** cho các tag phát hành, retention và cơ chế bảo vệ xóa; kiểm tra hành vi của từng sản phẩm.
- Lưu digest, subject của chữ ký, build provenance, SBOM và mapping từ version/release sang digest theo cách có thể kiểm toán.
- Bật audit cho push, tag mutation, delete, token create/revoke, quyền truy cập và thay đổi policy; chuyển log ra hệ thống có quyền quản trị độc lập.
- Bảo vệ artifact sau phát hành và kiểm tra bản sao/backup, đặc biệt với hệ thống cần khả năng khôi phục khi registry bị gián đoạn.

### 8.4. Tại CD và admission: xác minh nội dung *trước* khi chạy

Một bộ policy tốt có thể yêu cầu:

1. Image phải đến từ registry/repository được phép.
2. Pod phải dùng **digest** hợp lệ; digest nằm trong tập artifact đã được release phê duyệt.
3. Chữ ký phải hợp lệ **và** người ký đúng danh tính/trust root kỳ vọng; với keyless phải kiểm tra thêm issuer và subject/workflow.
4. Attestation phải khớp build source, builder, commit/ref và quy trình phát hành đã duyệt; trường nào không kiểm chứng được thì ghi rõ phạm vi tin cậy.
5. Policy ở chế độ **enforce** trong namespace quan trọng; áp dụng cả Pod tạo trực tiếp lẫn Pod từ Deployment/Job/CronJob theo thiết kế của admission.

Việc chạy `cosign verify` trên laptop chỉ tạo **bằng chứng kiểm tra tại thời điểm đó**. Nếu muốn ngăn cluster kéo image không đạt chính sách, cần có cơ chế thực thi tại admission/deployment và quản lý cách xử lý khi verifier hoặc registry không sẵn sàng.

### 8.5. Tại runtime: giả định vẫn có thể lọt image độc hại

- Dùng UID không đặc quyền, `allowPrivilegeEscalation: false`, bỏ Linux capabilities không cần, `seccompProfile: RuntimeDefault` và hạn chế mount; tránh `privileged`/host socket.
- Chỉ mount secret ứng dụng cần và cấp RBAC tối thiểu; với Pod không gọi Kubernetes API, cân nhắc `automountServiceAccountToken: false`.
- Hạn chế ingress/egress theo nhu cầu, kết hợp DNS/network telemetry; xác nhận CNI thực thi NetworkPolicy.
- Bật giám sát process, syscall, file, DNS và network theo tính năng công cụ/node; điều tra bất thường dựa trên baseline và ngữ cảnh.
- Lưu ý: readonly filesystem, seccomp hay network policy **giảm blast radius**, không bảo đảm ngăn mọi mã độc.

### 8.6. Kiểm soát theo phòng vệ nhiều lớp

| Lớp | Ngăn chặn | Phát hiện | Khi kiểm soát thất bại |
|---|---|---|---|
| Source/dependency | Review, lock/pin, nguồn tin cậy | Diff, SCA, SBOM | Xác định commit/package đầu vào |
| Build/CI | Workflow protection, isolated runner, short-lived identity | Build log, provenance, log token issuance | Dừng release, thu hồi credential |
| Registry | Least privilege, immutable release tag, retention | Push/tag/delete/access audit | Khóa phiên/token, khoanh vùng digest |
| Deploy/admission | Pin digest, allowlist, signature/provenance policy | Admission failure/success, diff GitOps | Ngăn rollout tiếp theo và cô lập workload |
| Runtime | SecurityContext, RBAC, NetworkPolicy, secrets discipline | Process/network/API audit | Cô lập Pod, rotate secrets, điều tra dữ liệu |

## 9. Ví dụ kiểm chứng an toàn: tag, digest, chữ ký và Pod

Các ví dụ sau **chỉ để kiểm tra/phòng vệ** và sử dụng placeholder. Thay bằng địa chỉ, digest và danh tính thực đã được xác minh của môi trường thực hành; không dùng tài khoản sản xuất cho bài lab.

### 9.1. Tag chỉ là tên, digest mới cố định nội dung

~~~text
registry.example.org/team/orders-api:prod         # Tag có thể thay đổi đích
registry.example.org/team/orders-api@sha256:...   # Digest tham chiếu nội dung xác định
~~~

Với quyền đọc registry được cấp hợp lệ, có thể **quan sát** thông tin manifest hoặc tag:

~~~bash
# Cần cài Docker Buildx; chỉ đọc metadata của image
docker buildx imagetools inspect registry.example.org/team/orders-api:prod
~~~

Lưu digest quan sát được cùng thời điểm, release ticket và digest trong Pod. Với image đa nền tảng, cần phân biệt **digest của image index/manifest list** và digest platform-specific mà runtime chọn; quy tắc kiểm chứng phải theo đúng artifact và kiến trúc thực thi.

### 9.2. Kiểm chứng image được ký bằng keyless identity

Ví dụ ý tưởng với Sigstore Cosign; mẫu danh tính bên dưới **không phải tài khoản đang tồn tại**:

~~~bash
cosign verify \
  --certificate-identity "https://github.com/example-org/orders-api/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer "https://token.actions.githubusercontent.com" \
  "registry.example.org/team/orders-api@sha256:<digest-that>"
~~~

Lệnh giúp minh họa yêu cầu **đúng subject và issuer** khi xác minh keyless. Trong dự án thật cần xác định subject/issuer theo workflow ký thực tế và phiên bản công cụ; sau đó kiểm tra thêm policy provenance, bản phát hành được duyệt và trạng thái thu hồi/quản trị danh tính. “Signature valid” chưa đủ nếu attacker được phép sử dụng signing identity chính thống.

Nếu tổ chức sử dụng ký bằng khóa thay vì keyless, cần dùng public key từ **nguồn tin cậy do tổ chức quản lý**. Không tải public key không được xác minh từ cùng nguồn vừa bị nghi xâm nhập rồi coi việc xác minh là độc lập.

### 9.3. Ví dụ Pod giới hạn hậu quả khi một image bị nhiễm mã độc

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.org/team/orders-api@sha256:<digest-duoc-duyet>
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            privileged: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
~~~

Manifest minh họa yêu cầu giảm đặc quyền, **không phải bản triển khai hoàn chỉnh**. Cần thay placeholder digest, bảo đảm image chạy được với UID 10001 và root filesystem chỉ đọc; nếu app cần ghi, cấp volume riêng với quyền tối thiểu. Ngoài ra cần thiết kế NetworkPolicy, secret access, registry pull identity và **admission kiểm tra chữ ký/provenance** độc lập. Digest pinning tự nó chưa chứng minh image an toàn.

### 9.4. Đọc thông tin Pod để khoanh vùng (chỉ đọc)

~~~bash
kubectl get pods -A -o wide
kubectl get deployment orders-api -n demo -o yaml
kubectl get pod -n demo -l app=orders-api -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.containers[*].image}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
~~~

Đối chiếu **image reference** trong spec với **imageID** do runtime báo, phiên bản release đã phê duyệt và event registry. Một vài runtime trả `imageID` ở định dạng khác, nên đừng so sánh chuỗi máy móc mà không chuẩn hóa digest/manifest. Để truy vết Pod đã bị xóa, cần log/hệ thống inventory lưu trạng thái lịch sử; `kubectl get` chỉ cho biết phần hiện còn trong API server.

## 10. Phát hiện và điều tra: bằng chứng đi theo dấu vết nào?

| Nguồn dữ liệu | Sự kiện cần thu | Tại sao cần | Giới hạn cần nhớ |
|---|---|---|---|
| Identity provider | Đăng nhập, MFA, phiên, token issuance, bất thường về thiết bị/vị trí | Liên kết danh tính với thời điểm nghi vấn | Token không phải lúc nào cũng gắn với một người/địa chỉ IP duy nhất |
| CI/CD | Commit, actor, workflow/ref, runner, secret usage, build logs, attestations | Biết **artifact đã được tạo như thế nào** | Một pipeline bị xâm phạm có thể vẫn báo build thành công |
| Registry audit | Push, tag update, delete, permission/token changes, repository/digest | Biết **artifact được phân phối và thay đổi bởi ai** | Không phải mọi registry đều ghi đủ loại sự kiện hoặc giữ log lâu |
| GitOps/deployment | Commit manifest, sync operation, admission decision, rollout history | Biết **ý định triển khai** và thay đổi đã được chấp nhận | Không chứng minh đầy đủ nội dung process đang chạy |
| Kubernetes/node | Pod spec, image ID, service account, events, audit, container runtime logs | Khoanh vùng **workload nào đã chạy digest nghi vấn** | Pod ngắn hạn đã bị xóa có thể không còn dấu |
| Runtime/network | Exec/process, filesystem, syscall, DNS, egress, API request | Quan sát **hành vi sau khi chạy** | Thiếu telemetry/độ trễ có thể tạo khoảng trống quan sát |

### 10.1. Tín hiệu có thể thiết lập cảnh báo

- Push/tag mutation vào repository phát hành ngoài release window hoặc không gắn với CI identity được duyệt.
- Registry token mới được tạo, tăng quyền, sử dụng từ môi trường không dự kiến, hoặc có hoạt động push ngay trước khi có rollout bất thường.
- Một tag release được dùng với **hai digest khác nhau** trong khoảng thời gian không có change ticket.
- Admission từ chối do thiếu chữ ký, sai signer, sai provenance hoặc image không nằm trong allowlist.
- Pod có image digest không xuất hiện trong danh mục release hợp lệ, nhất là khi service account có quyền nhạy cảm.
- Container xuất hiện outbound endpoint, executable/process hoặc thao tác filesystem/API bất thường so với baseline.
- Registry xóa hàng loạt artifact, thay đổi retention/quyền hoặc đột ngột tăng hoạt động pull image private.

Mỗi tín hiệu cần đối chiếu **thay đổi hợp lệ**, lịch bảo trì, CI migration và policy exception. Một lần push ngoài giờ không tự chứng minh xâm nhập; nhiều tín hiệu tương quan mới làm tăng độ tin cậy.

### 10.2. Những câu hỏi điều tra không được bỏ qua

1. Image nghi vấn được xác định bởi **digest nào**, trên kiến trúc nào? Những tag nào từng trỏ tới digest đó?
2. Ai hoặc danh tính máy nào có quyền push, ký, thay policy? Quyền này xuất hiện từ khi nào?
3. Có bằng chứng CI đã build digest đó từ commit được duyệt không? Signer identity và provenance có khớp workflow mong đợi không?
4. Các namespace, workload, node và khoảng thời gian nào từng chạy digest đó? Replica đã bị xóa/cập nhật có được ghi nhận trong log không?
5. Pod đó có quyền đọc secret, gọi Kubernetes API, truy cập datastore, nội bộ hoặc Internet tới mức nào?
6. Credential nào đã nằm trong runner, image, Pod hoặc file cấu hình trong khoảng thời gian nghi vấn?
7. Có bằng chứng truyền dữ liệu ra ngoài không? Nếu không có bằng chứng, mức độ chắc chắn về **không có exfiltration** là bao nhiêu?
8. Những bằng chứng nào cần giữ nguyên để phân tích, và ai có quyền truy cập chúng?

## 11. Quy trình ứng phó sự cố: giả định registry token hoặc image đã bị xâm phạm

Quy trình cụ thể phụ thuộc playbook tổ chức và mức nghiêm trọng; dưới đây là khung ra quyết định dùng trong diễn tập.

### Giai đoạn A — Xác minh và giới hạn phạm vi

1. Kích hoạt người phụ trách incident, ghi timeline và **phân loại mức tin cậy** của phát hiện (nghi vấn/chưa xác minh/đã xác minh).
2. Lưu snapshot thông tin quan trọng: digest, manifest/index, signature/provenance, tag mapping, metadata token/scope, logs CI/registry, Kubernetes audit và danh sách Pod liên quan.
3. Kiểm tra danh tính/tài khoản bị nghi đang có quyền gì; xác định repository, môi trường và danh tính khác có thể bị lan ảnh hưởng.
4. Nếu nguy cơ đang diễn ra, phối hợp chủ sở hữu để **tạm khóa token/phiên hoặc quyền push nghi vấn**, giữ quyền đọc phục vụ điều tra khi có thể. Không xóa đồng loạt chứng cứ trước khi lưu.

### Giai đoạn B — Cô lập đường phân phối và workload

- Tạm dừng release/rollout từ pipeline hoặc repository bị nghi cho tới khi kiểm soát danh tính và artifact.
- Siết admission theo digest/signer đã xác minh, chặn các digest chưa được duyệt; không chọn biện pháp “bỏ qua kiểm tra chữ ký cho kịp triển khai”.
- Khoanh vùng workload đã chạy digest nghi vấn; quyết định cô lập mạng, scale down hoặc thay bằng bản sạch dựa trên nhu cầu dịch vụ và mức ảnh hưởng. Với workload nguy cơ cao, ưu tiên bảo vệ secret/dữ liệu và ngăn lan truyền.
- Xem xét credential nằm trong **mọi** Pod/runner có thể đã bị lộ, không chỉ credential registry ban đầu.

### Giai đoạn C — Khôi phục chuỗi tin cậy

1. Thu hồi/rotate credential, session, API token và signing key/identity bị ảnh hưởng; sửa IAM, MFA/SSO, secret storage và nguồn rò.
2. Xác định bản build cuối cùng đáng tin bằng **source + provenance + digest**, không chỉ bằng tag “trước đó”. Nếu builder/signing identity bị chiếm, cần **rebuild trong môi trường sạch và xác lập lại trust root**.
3. Phát hành image sạch với digest mới, SBOM và chữ ký/attestation đúng quy trình; xác minh độc lập trước admission.
4. Triển khai có kiểm soát, kiểm tra Pod thực chạy, theo dõi ứng dụng và tín hiệu runtime sau khôi phục.
5. Xác minh integrity của registry và dữ liệu đã phân phối; thực hiện điều tra lộ secret/dữ liệu và các nghĩa vụ thông báo theo quy trình tổ chức nếu cần.

### Giai đoạn D — Học từ sự cố

- Cập nhật threat model, danh mục digest được phép và vòng đời credential; thu hẹp scope token, giới hạn hành vi của runner/workload.
- Bổ sung alert cho các khoảng trống phát hiện thực tế, kiểm tra retention của log và năng lực tái tạo release.
- Diễn tập lại kịch bản với chứng cứ lịch sử để đo khả năng phát hiện, thời gian cô lập và khả năng phục hồi.
- Ghi postmortem dựa trên dữ kiện, quyết định và lỗ hổng kiểm soát; tránh quy trách nhiệm cá nhân thay cho sửa hệ thống.

**Hai điều không được đánh đồng:** (1) thu hồi registry token không xóa image độc hại **đã được tải và chạy**, (2) thay digest trên Deployment không tự chứng minh không còn secret đã lộ hoặc workload cũ/Job/CronJob từng chạy artifact đó.

## 12. Bài thực hành mô hình đe dọa (không thao tác tấn công thật)

Thực hành theo nhóm bằng tài liệu giả lập và dữ liệu tưởng tượng, **không cần chiếm token, push image lạ hay sửa registry thật**.

### Bài A — Tag phát hành đổi digest

**Dữ liệu đề bài:**

~~~text
09:00  CI release #184 đã duyệt: orders-api:prod -> sha256:AAAA...
10:15  Registry audit: tag orders-api:prod -> sha256:BBBB...
10:16  Không tìm thấy release ticket hoặc build job tương ứng.
10:22  Namespace production tạo thêm Pod orders-api-...
10:25  Một Pod báo imageID tham chiếu sha256:BBBB...
10:27  Runtime alert: DNS query tới domain chưa có trong baseline.
~~~

Hãy trả lời:

1. Những điều nào là **fact quan sát được**, những điều nào mới là **giả thuyết**?
2. Tài sản nào có thể đã bị ảnh hưởng? Cần thu thêm log nào để xác minh actor đã thay tag?
3. Điểm chặn nào đáng lẽ ngăn digest B được chạy? Liệt kê ít nhất một kiểm soát ở registry, một ở admission và một ở runtime.
4. Nếu image A đã được ký hợp lệ, điều đó có nói gì về image B không? Nếu B cũng có chữ ký hợp lệ, cần điều tra điều gì tiếp?
5. Những Pod/Job nào cần truy vết ngoài Pod còn đang chạy?

**Gợi ý đáp án:** Sự thay đổi tag và imageID là dấu hiệu cần điều tra; DNS lạ chưa tự chứng minh dữ liệu bị đánh cắp. Cần registry audit, signing identity, CI provenance, GitOps history, trạng thái image của các Pod, quyền service account và network logs. Admission pin/allowlist digest cùng chữ ký được tin có thể chặn đường deploy; hardening runtime giúp giảm tác động nếu image xấu vẫn lọt qua.

### Bài B — Token release có quyền rộng

**Dữ liệu đề bài:** Một token của automation có quyền push/delete vào `team/*`, tồn tại 180 ngày, được chia sẻ bởi ba pipeline, không có mapping rõ tới workflow và xuất hiện trong một đoạn log CI cũ.

Nhóm cần tạo bảng threat statement gồm: actor khả dĩ, tài sản, tiền điều kiện, phạm vi hành động, ranh giới tin cậy, biện pháp khẩn cấp, biện pháp bền vững, bằng chứng kiểm chứng. Ưu tiên câu hỏi: **có thể chặn đường phân phối image giả ngay cả khi token bị chiếm không?**

**Gợi ý đáp án:** Vô hiệu hóa và thay token lộ theo quy trình sự cố, xác định hoạt động trong thời gian token còn hiệu lực, tách quyền từng pipeline, sử dụng identity theo job/thời hạn ngắn khi hỗ trợ, hạn chế quyền delete/admin, yêu cầu digest/identity/provenance ở admission. Nếu không có audit đủ sâu, ghi rõ khoảng trống chứ không khẳng định “chưa bị lạm dụng”.

### Bài C — Chữ ký hợp lệ nhưng image chứa hành vi lạ

**Dữ liệu đề bài:** Workload chạy digest đã ký bằng identity của CI chính thức. Sau deploy, ứng dụng có process con không thuộc baseline và kết nối tới domain mới. Commit chứa bản cập nhật dependency gián tiếp, được merged tự động.

Phân tích ít nhất **hai giả thuyết khác nhau** (thay đổi ứng dụng hợp lệ, dependency độc hại, builder bị xâm phạm...), chỉ định bằng chứng phân biệt và cách hạn chế ảnh hưởng trong khi xác minh. Chữ ký hợp lệ giúp xác minh **identity ký**; nó không miễn trừ điều tra source, builder, dependency và runtime.

## 13. Tiêu chí hoàn thành và sai lầm thường gặp

### Checklist thiết kế và kiểm chứng

- [ ] Có sơ đồ vòng đời từ source/dependency qua build, registry, deploy đến Pod và các ranh giới tin cậy.
- [ ] Danh sách được **mọi danh tính** có quyền push, pull, delete, sign, deploy; token có scope và thời hạn được kiểm toán.
- [ ] Release có ánh xạ **commit → build/provenance → digest → signature → deployment**, có thể tái hiện và tra cứu lịch sử.
- [ ] Có cơ chế kiểm chứng signer/issuer, trusted builder và provenance mong đợi; lỗi verify không âm thầm trở thành PASS.
- [ ] Registry phát hiện và ghi nhận push/tag mutation/xóa artifact, thay IAM và credential bất thường; log được giữ độc lập.
- [ ] Tag release được bảo vệ khi hỗ trợ; production triển khai theo digest đã được duyệt, phù hợp từng platform.
- [ ] Admission kiểm tra nguồn image và bằng chứng cung ứng trong phạm vi bắt buộc; kiểm thử policy bằng artifact hợp lệ/không hợp lệ.
- [ ] Pod áp dụng securityContext, quyền service account, secret, NetworkPolicy và giám sát runtime theo nhu cầu thực tế.
- [ ] Có inventory digest đang chạy và **đã từng chạy**, kể cả Job/CronJob và workload đã xóa theo thời hạn log.
- [ ] Có playbook thu hồi credential, cô lập workload, bảo toàn chứng cứ, khôi phục image sạch và đánh giá lộ dữ liệu.

### Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Private registry chắc chắn chỉ có image an toàn.” | Quyền truy cập không bảo đảm tính toàn vẹn của builder, source, người push hoặc artifact. |
| “Có SBOM và không có CVE nghĩa là không có mã độc.” | SBOM là inventory thành phần; CVE scan không phải phép chứng minh không có malicious behavior. |
| “MFA ngăn mọi kiểu chiếm quyền registry.” | Token bị lộ hoặc workflow được cấp quyền vẫn có thể bị dùng sai tùy cơ chế xác thực. |
| “Image ký hợp lệ thì chắc chắn nên deploy.” | Phải tin đúng signer, identity/issuer, provenance và quy trình cấp quyền ký; signer hợp lệ cũng có thể phát hành artifact sai. |
| “`imagePullPolicy: Always` khóa tag.” | Nó yêu cầu kiểm tra/pull theo policy khi khởi chạy, **không cố định nội dung tag**. Digest mới là tham chiếu bất biến cho nội dung cụ thể. |
| “Pin digest ngăn mọi rủi ro supply chain.” | Nó ngăn tag drift ảnh hưởng artifact đã pin, nhưng image được pin vẫn có thể độc hại. |
| “Đã rotate token là kết thúc sự cố.” | Phải đánh giá artifact, Pod, session, secret và dữ liệu có thể đã bị ảnh hưởng khi token còn hiệu lực. |
| “Không tìm thấy log exfiltration nghĩa là không hề có exfiltration.” | Kết luận phụ thuộc coverage và độ tin cậy của telemetry; phải nêu rõ phần chưa quan sát được. |

## 14. Kết luận

**Image độc hại** là vấn đề **tính toàn vẹn phần mềm**; **chiếm quyền tài khoản registry** là vấn đề **danh tính, quyền và đường phân phối**. Hai sự cố có thể kết hợp: một token push bị lộ có thể thay artifact được triển khai nếu hệ thống tin vào tag và không kiểm chứng nguồn gốc. Ở chiều ngược lại, image độc hại vẫn có thể xuất hiện trong release chính thống nếu dependency hay builder bị xâm phạm.

Một kiến trúc an toàn phải giữ được chuỗi bằng chứng **source → builder → artifact digest → signer/provenance → policy admission → Pod đang chạy**, đồng thời đặt giới hạn quyền cho registry và runtime. Khi phát hiện bất thường, cần đánh giá cả **danh tính bị chiếm**, **artifact đã được phân phối** và **workload đã thực thi**. Đây chính là tư duy mô hình đe dọa cần dùng xuyên suốt DevSecOps container security.

## Tài liệu tham khảo và đối chiếu kỹ thuật

1. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): tag, digest, `imagePullPolicy` và hành vi kéo image.
2. [Docker — Access tokens](https://docs.docker.com/security/access-tokens/): phân biệt PAT/OAT, phạm vi và sử dụng xác thực cho tự động hóa theo tính năng từng gói dịch vụ.
3. [Docker — Secure accounts and organizations](https://docs.docker.com/security/): xác thực, vai trò và quản lý quyền truy cập registry.
4. [Sigstore Cosign](https://github.com/sigstore/cosign): cách ký/kiểm chứng container image theo digest, subject/issuer và lưu ý về danh tính ký.
5. [Sigstore — Policy Controller](https://docs.sigstore.dev/policy-controller/overview/): ví dụ cơ chế admission xác minh chữ ký và attestation; cần kiểm tra phiên bản và phạm vi enforce thực tế.
6. [Kubernetes — Verify Signed Kubernetes Artifacts](https://kubernetes.io/docs/tasks/administer-cluster/verify-signed-artifacts/): ví dụ xác minh signature và provenance đối với artifact Kubernetes.
7. [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/): mô hình tin cậy vào build và provenance.
8. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): các miền kiểm soát bảo mật container.

**Ghi chú thực hành:** Cú pháp CLI, hỗ trợ OIDC, cơ chế token, immutable tag, audit log và admission thay đổi theo nhà cung cấp/phiên bản. Trước khi áp dụng vào hệ thống thật, kiểm chứng hướng dẫn tương ứng với **registry, Kubernetes và công cụ đang sử dụng**, thử policy trong môi trường không sản xuất và lưu bằng chứng về kết quả thực thi.
