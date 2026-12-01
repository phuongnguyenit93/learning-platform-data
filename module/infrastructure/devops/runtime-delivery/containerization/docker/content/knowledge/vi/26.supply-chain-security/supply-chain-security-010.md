# Điều kiện cho phép image đi vào môi trường quan trọng

Một nhóm vận hành ứng dụng Java đã có image `registry.example.com/team/payment-api:2.7.0` và định triển khai ngay lên production vì image đã build thành công và chạy được trong máy lập trình. Nhưng repository đang dùng tag có thể cập nhật, CI chưa ghi nhận source commit tương ứng digest, scan lỗ hổng mới nhất phát hiện một gói bị cảnh báo nghiêm trọng, còn cấu hình Compose cấp quyền đọc Docker socket để tiện quản trị. **Có nên cho image đi vào môi trường xử lý giao dịch quan trọng?** Không chỉ vì build thành công hoặc container chạy được: cần **điều kiện phê duyệt rõ ràng và bằng chứng cụ thể** trước khi mở cổng triển khai.

Một chính sách tiếp nhận image (image admission policy) trả lời bốn câu hỏi:

1. **Đúng nguồn và đúng artifact chưa?** Registry/namespace, publisher, source commit, builder, chữ ký, provenance và digest có khớp danh tính được tin cậy?
2. **Chất lượng và rủi ro của artifact có đạt ngưỡng không?** SBOM, CVE, malware/secret scanning, license, thời hạn hỗ trợ và mức bao phủ đa kiến trúc.
3. **Có vận hành được trong giới hạn bảo mật và yêu cầu dịch vụ không?** Non-root, capabilities tối thiểu, secrets ngoài image, mount/network/port, healthcheck, giới hạn tài nguyên, logging và rollback.
4. **Ai quyết định, có lưu bằng chứng và có kiểm tra lại không?** Trách nhiệm chủ sở hữu, quy tắc bắt buộc, ngoại lệ có thời hạn, audit trail, hậu kiểm khi xuất hiện CVE hoặc publisher compromise.

Bài nằm trong chương **An toàn chuỗi cung ứng** của module Docker, liên hệ với Docker Engine, image/layer, Dockerfile, BuildKit, registry, Compose, giới hạn tài nguyên, bảo mật runtime và vận hành. Mục tiêu là xây dựng **bộ tiêu chí cho phép một image đi vào môi trường quan trọng** như production, hệ thống dữ liệu nhạy cảm, payment service hoặc hạ tầng quản trị. Đây là **khung thực hành có thể điều chỉnh theo threat model và quy định tổ chức**, không phải một bộ chứng nhận mặc định cho mọi lĩnh vực.

> **Nguyên tắc xuyên suốt:** Image được phép triển khai **không phải vì có một “điểm an toàn” cao**, mà vì **tất cả điều kiện bắt buộc đã đạt**, những rủi ro còn lại đã được chủ sở hữu phù hợp chấp nhận và **artifact được phê duyệt là đúng digest sẽ được chạy**.

## 1. Hiểu đúng “môi trường quan trọng” và “được phép đi vào”

### 1.1. Phân loại theo tác động, không theo tên môi trường

Môi trường quan trọng là nơi thất bại bảo mật hoặc gián đoạn vận hành gây hậu quả lớn, ví dụ:

- API thanh toán hoặc hệ thống lưu/đọc thông tin khách hàng nhạy cảm.
- Database, broker, cache chứa thông tin kinh doanh hoặc giữ dữ liệu bền vững.
- CI/CD controller, registry, secret manager, Docker host quản trị nhiều workload.
- Service có quyền truy cập hệ thống tài chính, định danh hoặc khóa mã hóa.
- Hệ thống yêu cầu uptime, audit, residency, tuân thủ hoặc quy trình thay đổi nghiêm ngặt.

Một môi trường được gọi `staging` vẫn có thể **rất quan trọng** nếu chứa dữ liệu production, secret production hoặc có mạng thông tới hạ tầng nhạy cảm. Ngược lại, một ứng dụng public ít dữ liệu có thể có yêu cầu thấp hơn nhưng vẫn cần tiêu chí tối thiểu.

### 1.2. Phân biệt kiểm duyệt image với kiểm duyệt deployment

**Image admission** xem xét artifact được đưa vào chuỗi cung ứng: nguồn, identity, tính toàn vẹn, thành phần, bản vá, license, provenance. **Deployment approval** còn xem cấu hình chạy image ở một môi trường cụ thể:

| Đối tượng | Câu hỏi kiểm tra | Ví dụ bằng chứng |
|---|---|---|
| **Image artifact** | Có đúng publisher, commit, digest, package đã quét? | Signed digest, provenance, SBOM, scan report |
| **Deployment config** | Có chạy với quyền tối thiểu, port/mount/secrets phù hợp? | Compose model, IaC review, admission policy report |
| **Dữ liệu** | Migration và volume/database có tương thích, có backup? | Migration plan, restore test |
| **Vận hành** | Có health/readiness, rollback, logging, resource limits? | Test result, SLO, rollout/runbook |
| **Quản trị** | Ai phê duyệt và bằng chứng còn hiệu lực? | Ticket/change record, owner, expiry |

Một image đã được phê duyệt **không tự làm mọi cấu hình triển khai trở nên an toàn**. Ví dụ một image Java sạch vẫn có thể gây rủi ro nếu chạy `privileged: true`, mount `/var/run/docker.sock` hoặc cấp database admin password qua biến môi trường không được quản lý.

### 1.3. Các trạng thái quyết định

- **APPROVED:** mọi gate bắt buộc đạt, kiểm tra đúng artifact/platform, các rủi ro còn lại nằm trong ngưỡng policy.
- **HOLD:** thiếu bằng chứng, scan chưa hoàn tất, version cần xác minh hoặc chờ quyết định rủi ro. **Không triển khai vào môi trường mục tiêu** trong thời gian chờ.
- **REJECTED:** vi phạm tiêu chí không thể chấp nhận, ví dụ publisher giả mạo, không khớp digest, thiếu chữ ký bắt buộc hoặc yêu cầu runtime đặc quyền bị cấm.
- **EXCEPTION-APPROVED:** một tiêu chí được miễn **theo quy trình chính thức**, có phạm vi, thời hạn, owner, biện pháp bù trừ và kế hoạch khắc phục; không đồng nghĩa xóa bỏ gate khác.

Không nên dùng nhãn “tạm thời cho chạy rồi xem sau” thay cho quyết định có bằng chứng.

## 2. Mô hình từ đề xuất image đến trạng thái được phép chạy

~~~mermaid
flowchart TD
    REQ["Đề xuất image cho môi trường quan trọng"] --> CONTEXT["Phân loại dữ liệu, tác động và threat model"]
    CONTEXT --> ID{"Registry + publisher hợp lệ?"}
    ID -->|"Không"| REJECT["REJECT / dừng quy trình"]
    ID -->|"Thiếu bằng chứng"| HOLD["HOLD / yêu cầu làm rõ"]
    ID -->|"Có"| ART["Resolve digest và platform"]
    ART --> INTEGRITY{"Signature + provenance đạt policy?"}
    INTEGRITY -->|"Không"| REJECT
    INTEGRITY -->|"Chưa kiểm tra"| HOLD
    INTEGRITY -->|"Có"| SCAN["SBOM, CVE, secret, license, EOL"]
    SCAN --> POLICY{"Ngưỡng và ngoại lệ hợp lệ?"}
    POLICY -->|"Không"| REJECT
    POLICY -->|"Thiếu"| HOLD
    POLICY -->|"Có"| RUNTIME["Kiểm tra Compose, privileges, mounts, secrets"]
    RUNTIME --> TEST["Test chức năng, health, tải, shutdown, rollback"]
    TEST --> APPROVAL{"Owner/risk approval + evidence đầy đủ?"}
    APPROVAL -->|"Có"| APPROVED["APPROVED theo đúng digest và môi trường"]
    APPROVAL -->|"Không"| HOLD
    APPROVED --> DEPLOY["Promotion / deploy có kiểm soát"]
    DEPLOY --> MONITOR["Inventory + monitoring + revalidation"]
    MONITOR -->|"CVE / compromise / EOL"| CONTEXT
~~~

Các gate **không có tính giao hoán vô điều kiện**: nếu identity không đáng tin, scan “sạch” không tự hợp thức hóa image. Nếu image được ký và source đúng nhưng runtime policy bị vi phạm, vẫn chưa được phép triển khai.

**Cổng kiểm duyệt phải chặn thật**, không chỉ gửi cảnh báo nhưng pipeline vẫn chạy `docker compose up`. Khi không có bằng chứng bắt buộc, nguyên tắc an toàn là **fail closed**: HOLD/REJECT tùy loại lỗi, không “mặc định cho phép”.

## 3. Gate 0 — Xác định phạm vi và mức nghiêm ngặt

Trước khi đánh giá một image, hãy biết nó sẽ chạy ở đâu và làm gì.

### 3.1. Những thông tin phải có từ yêu cầu triển khai

| Thuộc tính | Ví dụ cần ghi | Vì sao quyết định điều kiện? |
|---|---|---|
| Service & business owner | `payment-api`, nhóm chịu trách nhiệm | Ai xác nhận nhu cầu và chịu rủi ro? |
| Environment | Production thanh toán | Chọn policy nghiêm ngặt |
| Dữ liệu | PII/giao dịch, secret production | Xác định tác động rò rỉ |
| Kết nối mạng | Database, gateway, outbound tới đối tác | Xác định egress/inbound policy |
| Docker host/runtime | Linux Engine, Docker Desktop VM, nền tảng vận hành | Kiểm tra architecture, kernel và policy |
| Platform | `linux/amd64`, `linux/arm64` | Đánh giá đúng manifest/layers |
| Image candidate | Registry, namespace, repository, tag/digest | Xác định artifact mục tiêu |
| Quyền runtime dự kiến | UID, capabilities, devices, mounts | Đánh giá khả năng thoát khỏi phạm vi app |
| SLA/RTO/RPO | Mức sẵn sàng và phục hồi | Yêu cầu health, backup, rollback |
| Quy định tổ chức | License, retention, cryptographic policy | Thêm những gate bắt buộc tương ứng |

**Không suy điều kiện bảo mật chỉ từ tên image.** Image database, web, sidecar, build agent và host monitoring agent có thể cần quyền hoặc network khác nhau. Tuy nhiên, một yêu cầu quyền cao vẫn cần được giải trình, **không được tự coi là mặc định** vì image thuộc nhóm hạ tầng.

### 3.2. Profile chính sách ví dụ

Một tổ chức có thể định nghĩa:

- **Baseline:** mọi image phải có registry/repository được phép, version/digest xác định, quét và test tối thiểu.
- **Production:** thêm xác thực publisher, artifact provenance, CVE/EOL gates, runtime hardening, người phê duyệt và rollback.
- **Critical/restricted:** thêm signer allowlist chặt, builder provenance đạt mức policy, SBOM đầy đủ theo yêu cầu, attestation bắt buộc, kiểm thử bảo mật chuyên sâu, thay đổi qua change management, giám sát liên tục.

Không có một danh sách chứng chỉ/tiêu chuẩn phổ quát tự động làm image đủ điều kiện cho mọi workload. Phải bám **rủi ro, luật/chính sách của tổ chức và khả năng kiểm chứng thực tế**.

## 4. Gate 1 — Nguồn image và danh tính nhà xuất bản

### 4.1. Chọn đúng registry/namespace/repository

Tham chiếu đầy đủ thường có dạng:

~~~text
registry.example.com/team/payment-api:2.7.0
registry.example.com/team/payment-api@sha256:<real-64-hex-digest>
~~~

Phần `<real-64-hex-digest>` là **placeholder mô tả**; không được dùng nguyên văn để pull/deploy.

Cần xác minh:

1. **Registry hostname** có trong allowlist hoặc được phê duyệt ngoại lệ.
2. **Namespace/repository** được publisher chính thức công bố (đối chiếu website/release docs và registry).
3. **Quyền push** thuộc tổ chức/pipeline được kiểm soát, không dùng token cá nhân không quản lý.
4. **Image source** tương ứng phần mềm/team được yêu cầu.
5. **Mirror nội bộ** có dữ liệu về nguồn gốc, digest và quy trình nhập artifact đã kiểm duyệt.

Không dùng logo, lượt pull hoặc repository name chứa chữ `official` làm bằng chứng đủ.

### 4.2. Docker Official Images và Verified Publisher: tín hiệu, không phải bảo đảm

- **Docker Official Images** là chương trình image được Docker Hub quản lý theo quy trình riêng; một số repository thuộc namespace `library`. Cần xem **repository thực** và vòng đời tag cụ thể.
- **Docker Verified Publisher** liên quan việc xác minh danh tính của tổ chức theo chương trình Docker Hub; không có nghĩa mọi artifact đã được audit và không có CVE.
- **Community images** không tự là xấu nhưng cần bằng chứng ownership/build/maintenance tương xứng với rủi ro.
- Registry khác Docker Hub có cơ chế identity khác, không mặc định chia sẻ badge hoặc mức độ kiểm duyệt.

Với môi trường quan trọng, điều kiện là **publisher identity được tổ chức chấp nhận**, chứ không phải “có badge nên miễn toàn bộ gate sau”.

### 4.3. Một số red flag khiến HOLD hoặc REJECT

| Dấu hiệu | Hành động hợp lý |
|---|---|
| Namespace gần giống chính thức, liên kết upstream không khớp | REJECT/HOLD để xác minh typosquatting |
| Publisher không có security contact/source/release info | HOLD hoặc từ chối tùy policy |
| README đề nghị chạy `--privileged`/mount Docker socket không có lý do | Đánh giá nguy cơ nghiêm trọng; thường REJECT cho API thường |
| Image chạy script tải code từ URL lạ lúc startup | HOLD, kiểm tra source/behavior, cân nhắc tự build |
| Đề xuất tag `latest` nhưng không xác định digest | HOLD cho đến khi pin artifact |
| Registry nội bộ nhận push từ nhiều tài khoản không kiểm soát | HOLD; siết IAM/promotion trước |
| Một release bị publisher thu hồi hoặc signing key bị compromise | REJECT/QUARANTINE digest liên quan theo incident policy |

Thiếu evidence không đồng nghĩa có mã độc, nhưng vẫn là **lý do chưa đủ điều kiện vào production**.

## 5. Gate 2 — Định danh chính xác artifact bằng digest và platform

### 5.1. Tag và digest giải quyết hai câu hỏi khác nhau

- **Tag** như `2.7.0` hoặc `stable` là tên tham chiếu; có thể được cập nhật nếu publisher/registry cho phép.
- **Digest** dạng `sha256:...` ràng buộc nội dung OCI manifest/index.
- **Image ID** trong `docker image inspect .Id` thường là hash của image configuration object, **không tự đồng nhất** với registry manifest/index digest.

Một artifact có thể được phát hành dưới nhiều tag. Một tag có thể bị trỏ sang digest khác. Production nên ghi **exact registry/repository@digest** được phê duyệt.

### 5.2. Đa kiến trúc: đúng digest ở cấp nào?

~~~mermaid
flowchart TD
    TAG["Tag: team/payment-api:2.7.0"] --> IDX["OCI index / manifest list"]
    IDX --> AMD["linux/amd64 manifest"]
    IDX --> ARM["linux/arm64 manifest"]
    AMD --> L1["Config + layers amd64"]
    ARM --> L2["Config + layers arm64"]
    IDX -.-> EVIDENCE["Signature / provenance / SBOM<br/>phải khớp đúng subject theo policy"]
~~~

Nếu một release chạy trên cả `amd64` và `arm64`:

- Xác định index digest và manifest cụ thể theo platform.
- Kiểm tra rằng quá trình build/phát hành bao phủ **cả hai platform**, không chỉ một.
- Scan những package/layers tương ứng, vì dependencies/binary có thể khác.
- Xác minh chữ ký/attestation gắn đúng digest được dùng làm subject theo policy.
- Lưu platform trong deployment inventory để xử lý sự cố.

Không coi kết quả scan từ `amd64` là bằng chứng hoàn chỉnh cho `arm64`.

### 5.3. Không copy một digest từ nguồn không đáng tin rồi tuyên bố an toàn

Pin digest giúp ngăn drift của tag **sau khi** bạn đã chọn đúng artifact; nó không giải quyết:

- Source/CI bị compromise trước lúc build.
- Publisher giả mạo đưa ra digest của image độc hại.
- Người vận hành copy digest từ một website giả.
- Image chứa CVE hoặc logic độc hại ngay tại digest đã pin.

Do đó, **digest là khóa nối các bằng chứng và deployment**, không phải chứng chỉ nguồn gốc.

### 5.4. Lệnh đọc metadata không chạy ứng dụng

Với image đã xác định nguồn và được phép **kiểm tra metadata**:

~~~bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
~~~

Lệnh `imagetools inspect` truy vấn thông tin manifest/index; **không chạy entrypoint của image**. Nó có thể yêu cầu Buildx/plugin, truy cập mạng, registry credentials theo môi trường.

Chỉ khi policy cho phép tải artifact xuống máy lab:

~~~bash
docker pull docker.io/library/alpine:3.21
docker image inspect docker.io/library/alpine:3.21 \
  --format 'id={{.Id}} repoDigests={{json .RepoDigests}}'
~~~

**Không pull image chưa được phê duyệt trên host quan trọng chỉ để xem thử.** Pull chưa chạy app nhưng vẫn sử dụng client/network/disk và không phải hành động “không có rủi ro”.

## 6. Gate 3 — Chữ ký số và trust anchor được xác định từ trước

### 6.1. Chữ ký bảo vệ điều gì?

Một image có thể có signature hoặc attestation được ký bằng công cụ như Sigstore Cosign hay Notation/Notary Project, tùy hệ thống. Điều kiện đúng phải là:

1. Bản ký gắn **đúng subject digest** của artifact được triển khai.
2. Chữ ký được xác minh bằng **public key hoặc keyless identity được policy tin cậy từ trước**.
3. Nếu dùng keyless, kiểm tra **certificate identity** và **OIDC issuer** đúng pipeline/tổ chức.
4. Khi policy yêu cầu, xác minh transparency log/certificate validity và các kiểm soát liên quan theo phiên bản verifier.
5. Signing key/identity không bị thu hồi hoặc có thông báo compromise chưa xử lý.
6. Việc verify **phải fail closed** nếu thiếu chữ ký/không khớp identity/không lấy được evidence bắt buộc.

Không chấp nhận bất kỳ key nào do cùng registry/untrusted README cung cấp. Nếu attacker kiểm soát image và nơi phân phối “trusted public key”, họ có thể ký artifact bằng khóa của chính mình.

### 6.2. Mẫu lệnh xác minh bằng public key

~~~bash
# MẪU — thay IMAGE_REF và đường dẫn khóa bằng giá trị đã xác thực.
IMAGE_REF='registry.example.com/team/payment-api@sha256:REPLACE_WITH_VALID_DIGEST'
cosign verify --key ./trusted-publisher.pub "$IMAGE_REF"
~~~

**Không chạy nguyên văn.** Cần digest 64 ký tự hex thật, public key được quản lý/truyền qua kênh xác thực và công cụ Cosign tương thích policy. Kiểm chứng cú pháp theo bản Cosign tổ chức cài.

### 6.3. Mẫu keyless identity

~~~bash
# MẪU — identity/issuer phải khớp allowlist cố định trước release.
cosign verify \
  --certificate-identity "EXPECTED_CI_WORKFLOW_IDENTITY" \
  --certificate-oidc-issuer "EXPECTED_OIDC_ISSUER" \
  "$IMAGE_REF"
~~~

**Không dùng wildcard quá rộng** như “bất kỳ workflow nào trong mọi repo của tổ chức đều được ký production”. Chính sách nên ràng buộc source repo, workflow/path/ref hoặc những trường identity thực sự có trong chứng thư, theo khả năng của công cụ.

### 6.4. Những kết luận sai cần tránh

| Kết quả | Có thể kết luận | Không thể kết luận |
|---|---|---|
| Hash/digest khớp | Nội dung manifest được định danh đúng | Publisher đúng hoặc mã vô hại |
| Chữ ký verify bằng key đã duyệt | Bên sở hữu key tương ứng đã ký subject | Source/CI không bị xâm nhập |
| Keyless identity khớp policy | Identity từ certificate/issuer đạt kiểm tra | CI job không bị khai thác |
| Có chữ ký nhưng không biết key | Có một quan hệ ký nào đó | Artifact đáng tin theo tổ chức |
| Verify chữ ký thành công | Gate về signature đạt | CVE/secret/license/runtime gates cũng đạt |

## 7. Gate 4 — Provenance và bảo vệ quy trình build

### 7.1. Vì sao image do publisher thật ký vẫn cần provenance?

Publisher có thể bị chiếm quyền CI runner, token deploy, dependency hoặc build script. Chữ ký của một release hợp lệ **không tự chứng minh quá trình tạo artifact được kiểm soát**. Provenance cần cho thấy:

- Source repository và commit đúng release đã phê duyệt.
- Build definition/workflow được quản trị, không chạy một script cá nhân tùy ý.
- Builder identity đáng tin theo chính sách tổ chức.
- Build inputs và dependencies có thể truy vết.
- Artifact subject **khớp digest** sẽ deploy.
- Attestation có nguồn xác thực và có thể verify.
- Những thay đổi cần review không thể bỏ qua kiểm soát CI/CD.

### 7.2. Vai trò của SLSA và BuildKit

**SLSA** là khung giúp đánh giá tính toàn vẹn chuỗi build và mức độ bảo đảm của provenance. **BuildKit/Buildx** hỗ trợ build hiện đại và những cơ chế attestation/provenance theo cấu hình và khả năng của builder. Tuy nhiên:

- Dùng BuildKit **không tự chứng minh** đạt một mức SLSA cụ thể.
- Image có một file provenance JSON **không tự chứng minh** nguồn dữ liệu đó đáng tin.
- Provenance có thể bị tạo bởi builder khác nếu pipeline không khóa nguồn.
- Mức chứng cứ cần thiết phải được tổ chức mô tả và verifier enforce.

### 7.3. Bảng đối chiếu provenance

| Trường bằng chứng | Giá trị phải khớp với | Nguy cơ nếu bỏ qua |
|---|---|---|
| Source repository | Repo được phép | Build từ fork mạo danh |
| Commit/ref | Release đã review | Chạy mã khác bản test |
| Builder ID | Pipeline/builder được phép | Artifact build trên máy cá nhân |
| Workflow definition | Job có approvals/secrets control | Thay workflow để bỏ security gate |
| Build inputs | Base image/digest và dependency lock | Dependency drift |
| Subject digest | Manifest/index thực sắp deploy | Attestation thuộc image khác |
| Attestation signature | Trust anchor xác thực | Attestation giả |
| Timestamp/validity | Thời hạn/incident policy | Chấp nhận evidence hết hiệu lực |

Đối với dự án Java, hãy liên hệ provenance của image với **commit ứng dụng, dependency lock/verification, JDK/base image digest và pipeline** đã được test, thay vì chỉ ghi “dùng Java 21”.

### 7.4. Build secret không được trở thành layer

Khi Dockerfile/build cần token tải dependency, ưu tiên BuildKit secret mount thay vì `ARG PASSWORD` hoặc `ENV TOKEN`. Sau build, cần kiểm tra không có secret được ghi vào:

- Final image layers/metadata/history.
- Log build, test output, provenance/attestation ngoài chủ đích.
- Source code hoặc file được `COPY`.
- Sample configuration và healthcheck output.

Một image “đúng nguồn” vẫn có thể phải **REJECT** nếu chứa private key/password thật.

## 8. Gate 5 — SBOM, lỗ hổng và thời gian hỗ trợ

### 8.1. SBOM cần cho biết thành phần nào đang được triển khai

**SBOM (Software Bill of Materials)** mô tả các thành phần phần mềm và version/nguồn tương ứng; những định dạng phổ biến gồm **SPDX** và **CycloneDX**. Với image Java, chú ý cả:

- Linux distro packages và các gói hệ thống.
- JVM/JRE/JDK runtime và CA certificates.
- Maven/Gradle dependencies và transitive dependencies.
- Binary native, crypto libraries, shell/package manager nếu có.
- Base image, multi-stage output và các bản phân phối theo kiến trúc.

**Điều kiện admission:** có SBOM đúng **artifact/digest** và đủ độ bao phủ theo policy, có thể truy vết khi xuất hiện advisory. Với critical, nên có nguồn SBOM đáng tin/attestation và quy trình kiểm tra chất lượng SBOM.

SBOM chỉ là **inventory**, không tự chứng minh tất cả thành phần đã được phát hiện hoặc không có mã độc.

### 8.2. Quét lỗ hổng phải áp dụng đúng subject và thời điểm

Vulnerability scanner dùng dữ liệu advisory để đánh giá các package. Cần kiểm tra:

1. **Scan đúng digest và platform**, không chỉ một tag từng trỏ sang digest khác.
2. **Thời điểm** scan và độ mới của cơ sở dữ liệu CVE.
3. **Nguồn advisory của vendor/OS** và trường hợp đã backport bản vá.
4. **Tính khai thác được** trong bối cảnh cụ thể: reachable, network exposure, user, quyền runtime.
5. **Fix availability** và thời hạn khắc phục theo severity.
6. **Vulnerability exceptions** có risk acceptance, owner, hạn dùng và biện pháp bù trừ.
7. **EOL** của runtime/distro: không còn patch có thể là một lý do chặn quan trọng.

### 8.3. Ngưỡng mẫu — minh họa, không phải chuẩn toàn ngành

| Gate | Ví dụ yêu cầu nội bộ cho môi trường critical | Hành động khi không đạt |
|---|---|---|
| Critical CVE có đường khai thác rõ, đã có fix | Không chấp nhận nếu không có ngoại lệ được duyệt ở cấp phù hợp | REJECT/HOLD |
| High CVE | Khắc phục theo SLA và phân tích exposure | HOLD hoặc ngoại lệ có deadline |
| OS/JDK hết hỗ trợ | Không deploy bản EOL ngoài kế hoạch chuyển đổi đã duyệt | REJECT/HOLD |
| Không có SBOM nhưng policy bắt buộc | Phải tạo/đối chiếu SBOM với digest | HOLD |
| Scan quá cũ so với ngưỡng nội bộ | Quét lại tại thời điểm promotion | HOLD |
| Scanner lỗi hoặc không đọc được manifest | Không coi là kết quả “0 CVE” | HOLD |

**Ví dụ policy phải được chính tổ chức phê duyệt**; không tự đặt một SLA rồi trình bày như nghĩa vụ pháp lý. Một tổ chức có thể yêu cầu chặn tuyệt đối vài loại rủi ro; nơi khác cho phép ngoại lệ được kiểm soát.

### 8.4. Không đồng nhất severity với rủi ro thực

- Một package vulnerable có thể không được gọi tới, nhưng vẫn cần cân nhắc tương lai và khả năng khai thác khác.
- Một lỗi không có CVE có thể vẫn là lỗi logic ứng dụng nghiêm trọng.
- Distro vendor có thể **backport fix** nên version string không trực quan.
- Scan “0 Critical” không khẳng định image không có vulnerability.
- Scanner không thể xác nhận không có malware trong mọi trường hợp.

**Security review nên dựa trên nhiều nguồn và quy trình triage**, không chỉ số đếm CVE trên dashboard.

## 9. Gate 6 — Secret, malware, license và cấu hình nguy hiểm trong image

### 9.1. Secret scanning

Trước khi cho phép image, cần đánh giá nguy cơ image chứa:

- Private key, certificate key hoặc credentials của service account.
- `.env`/`application-prod.yml` có password/token.
- SSH keys, cloud credentials, Docker registry token.
- Artifact test hoặc build cache chứa secret.
- Config khai báo endpoint nhạy cảm kèm credential.
- Log/build output được copy vào image.

Các công cụ secret scanner có false positive/false negative. Một kết quả pass **không thay thiết kế BuildKit secret mount và runtime secrets**. Khi phát hiện secret thật, phải **rotate/thu hồi** thay vì chỉ xóa một file rồi build lại; các image/registry/cache cũ có thể còn chứa dữ liệu đó.

### 9.2. Malware scanning và hành vi đáng ngờ

Image nguồn lạ có thể chứa chương trình độc hại không khớp cơ sở dữ liệu CVE. Tùy policy:

- Kiểm tra binary/scripts lạ, startup downloads và outbound destinations.
- Đánh giá nguồn dependency, typosquatting và integrity.
- Phân tích image trong sandbox **cô lập** bằng công cụ được phê duyệt nếu cần, **không chạy ở host quan trọng**.
- Xem lý do image cần `--privileged`, host PID/network hoặc mount Docker socket.
- Theo dõi sự khác biệt giữa documented behavior và observed behavior trong môi trường test.

Không coi “đã quét antivirus một lần” là bằng chứng không có backdoor.

### 9.3. License và policy pháp lý

Một image có thể dùng gói/phần mềm với license không phù hợp cách phân phối thương mại hoặc chính sách tổ chức. Gate cần có:

- Danh mục license/dependency từ SBOM.
- Đánh giá license không rõ, hạn chế sử dụng và nghĩa vụ cung cấp notice/source khi liên quan.
- Cơ chế phát hiện license drift khi cập nhật image.
- Sự tham gia của bộ phận pháp lý khi có điều kiện sử dụng phức tạp.

Security approval và legal approval là **hai yêu cầu khác nhau**; một image an toàn kỹ thuật vẫn có thể chưa được phép dùng về mặt license.

### 9.4. Image metadata và startup script

Kiểm tra:

~~~bash
# Chỉ với image đã được phép tải về máy kiểm tra.
docker image inspect IMAGE_REF \
  --format 'user={{.Config.User}}'
docker image inspect IMAGE_REF \
  --format 'entrypoint={{json .Config.Entrypoint}} cmd={{json .Config.Cmd}}'
docker image inspect IMAGE_REF \
  --format 'labels={{json .Config.Labels}}'
~~~

Những trường trên **không phải bằng chứng mật mã**. Labels như `org.opencontainers.image.source` do người build tự khai báo; đối chiếu provenance và nguồn độc lập. `USER` empty/root có thể là điểm cần hardening, nhưng phải đánh giá toàn bộ runtime image.

## 10. Gate 7 — Kiểm tra cấu hình runtime mà image sẽ được cấp

Một image chỉ được “đi vào” môi trường quan trọng khi **kế hoạch chạy nó** không vượt quyền hoặc phá dữ liệu. Đừng chỉ duyệt file layer rồi bỏ qua Compose.

### 10.1. Nguyên tắc không tin image mặc định được cấp mọi quyền

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?APP_IMAGE must be approved}"
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=32m
    pids_limit: 128
    mem_limit: 512m
    stop_grace_period: 30s
~~~

Đây là **mẫu hardening**, không bảo đảm runnable cho mọi image. Phải kiểm tra app có thể chạy với UID được chọn, không cần ghi lên rootfs, dùng đúng temp dirs và có đủ CPU/RAM/PIDs. Nếu app thật cần một capability, phải chứng minh và cấp đúng quyền tối thiểu thay vì thêm `ALL`.

### 10.2. Những cấu hình cần chặn hoặc review riêng

| Cấu hình | Rủi ro | Chính sách thường hợp lý |
|---|---|---|
| `privileged: true` | Nới rộng devices/capabilities/security restrictions | Mặc định chặn ở service thông thường |
| `cap_add: [ALL]` hoặc `SYS_ADMIN` | Quyền kernel rất rộng | Chặn hoặc ngoại lệ đặc biệt |
| Mount `/var/run/docker.sock` | Có thể điều khiển Docker daemon | Chặn cho web/API thường |
| Host filesystem bind mount ghi được | Có thể sửa dữ liệu/config trên host | Cho phép tối thiểu path/quyền |
| `network_mode: host` | Giảm cách ly network namespace | Chỉ khi có lý do kỹ thuật và review |
| `pid: host`/`ipc: host` | Chia sẻ namespace nhạy cảm | Chặn theo baseline, xét ngoại lệ |
| Root user, rootfs writable | Tăng phạm vi tác động nếu app compromise | Cần non-root/read-only khi khả thi |
| Port host mở `0.0.0.0` | Phơi dịch vụ lên mọi IPv4 interface liên quan | Chỉ sau đánh giá ingress/firewall |
| Không có resource limits | Rủi ro tiêu thụ CPU/memory/PIDs | Đặt giới hạn phù hợp workload |
| Secret trong `environment` | Có thể lộ qua inspect/log | Dùng secret manager/file phù hợp |
| Không có health/readiness | Không biết lúc nào app sẵn sàng | Thiết kế probe và rollout checks |

**Bỏ Linux capabilities không tự vô hiệu hóa quyền truy cập Docker socket** nếu socket vẫn được mount. Cần đánh giá toàn bộ quyền Docker API, file, mạng và secret.

### 10.3. Hạn chế network và lưu lượng

- Chỉ publish port cần thiết; tách inbound và outbound.
- Với proxy/ingress, dùng network riêng và policy tương ứng.
- Cấm truy cập metadata service, registry credentials hoặc internal control plane không cần thiết.
- Khi app cần IPv4/IPv6, kiểm tra cả hai họ địa chỉ để không bỏ sót đường kết nối.
- Bật TLS và xác thực khi liên lạc với dependency; không hard-code hoặc bỏ kiểm chứng certificate chỉ để “cho chạy”.
- Ghi nhận image có hành vi tải code từ Internet khi khởi động; đây là rủi ro dependency drift và egress.

### 10.4. Runtime security không thể sửa mọi lỗi supply chain

Một image bị cấy backdoor có thể dùng những quyền vốn hợp lệ của ứng dụng để đánh cắp data/secrets. **Sandboxing giảm hậu quả nhưng không khiến image có nguồn gốc sai trở thành hợp lệ.** Ngược lại, image sạch nhưng chạy privileged cũng chưa đạt điều kiện.

## 11. Gate 8 — Test và khả năng vận hành trước promotion

### 11.1. Bắt buộc qua môi trường kiểm thử có kiểm soát

Trước khi production nhận image:

1. Unit/integration tests xác nhận chức năng chính.
2. Smoke test trên **chính image/digest sẽ deploy** với cấu hình test tương ứng.
3. Kiểm tra startup, liveness/readiness và dependency connection.
4. Kiểm tra graceful shutdown: `SIGTERM`, stop timeout, in-flight requests.
5. Load/performance test cho CPU/memory, Java heap/native memory nếu có.
6. Kiểm tra logging stdout/stderr, redaction, metrics và alert.
7. Kiểm tra filesystem/volume permissions với non-root và read-only.
8. Đánh giá database migration và khả năng rollback binary/schema.
9. Kiểm tra network/TLS/config và secrets được cấp ở runtime.
10. Ghi pass/fail và liên kết test run với đúng artifact digest.

**Nếu test trên image A nhưng deploy image B**, dù hai tag có tên giống nhau thì evidence không tương ứng. Duy trì link **test artifact digest → approved deployment digest**.

### 11.2. Healthcheck không phải security gate

`HEALTHCHECK` trả healthy cho biết probe đạt điều kiện tại thời điểm chạy; nó **không xác thực publisher, signature, provenance, SBOM hay license**. Một image độc hại vẫn có thể trả HTTP 200.

Với Docker Engine/Compose thuần, `docker compose up` **không có cơ chế admission toàn diện tự động** kiểm những chứng cứ này. Các gate phải được **CI/CD, registry policies, admission controller của nền tảng (nếu có) hoặc công cụ policy-as-code thực thi** trước khi Compose tạo container.

### 11.3. Không tự tuyên bố zero downtime

Với một service Compose một replica, thay image có thể stop/recreate container và tạo downtime. Critical environment cần kế hoạch rollout thực tế:

- Duy trì v1 khi v2 chưa ready nếu kiến trúc hỗ trợ.
- Blue-green/rolling/canary với proxy/router nhận biết readiness.
- Connection draining và stop grace phù hợp.
- Backup dữ liệu, migration tương thích, rollback rõ ràng.
- Capacity đủ cho hai phiên bản chạy đồng thời nếu muốn tránh gián đoạn.

**Chấp thuận image** không tự là **chấp thuận cách rollout**; cả hai phải đạt theo chính sách môi trường.

## 12. Gate 9 — Bằng chứng, chữ ký phê duyệt và separation of duties

### 12.1. Tạo “hồ sơ admission” có thể kiểm tra lại

Một record cho production nên có tối thiểu:

~~~yaml
review_id: IMG-REVIEW-2026-EXAMPLE
service: payment-api
environment: production
risk_class: critical
owner_team: platform-payments
image:
  registry: registry.example.com
  repository: team/payment-api
  tag_for_humans: 2.7.0
  digest: sha256:REPLACE_WITH_ACTUAL_DIGEST
  platforms:
    - linux/amd64
source:
  repository: https://example.com/approved-source
  commit: REPLACE_WITH_REVIEWED_COMMIT
evidence:
  publisher_identity: VERIFIED_BY_POLICY
  signer_identity: VERIFIED_BY_POLICY
  provenance: VERIFIED_FOR_DIGEST
  sbom: AVAILABLE_FOR_DIGEST
  vulnerability_scan: PASS_WITH_RECORDED_DATE
  secret_scan: PASS
  license_review: PASS
  runtime_config_review: PASS
  tests: PASS_FOR_DIGEST
decision: HOLD
reviewed_by: SECURITY_AND_PLATFORM_REVIEWERS
reviewed_at: REPLACE_WITH_TIMESTAMP
expires_at: REPLACE_WITH_EXPIRY
~~~

**Đây là mẫu record, không phải evidence thật**. Giá trị `VERIFIED_BY_POLICY`/`PASS` ở đây chỉ minh họa các trường cần lưu; CI **không được tin một YAML tự khai báo PASS** nếu không truy xuất báo cáo/attestation có nguồn xác thực. `decision: HOLD` cho đến khi tất cả link và quyết định có thật.

### 12.2. Không đặt tất cả quyền vào một tài khoản

Rủi ro tăng khi cùng một tài khoản có thể:

- Sửa source, bypass review và thay workflow build.
- Push image vào registry production.
- Tạo hoặc thay signing key.
- Thay policy và tự đánh dấu gate đạt.
- Deploy mà không cần kiểm tra độc lập.
- Xóa audit logs hoặc thu hồi artifact bất lợi.

Với môi trường quan trọng, nên có **separation of duties** theo khả năng tổ chức: developers tạo đề xuất, CI build với quyền hạn chế, security/platform policy được quản lý độc lập, release approver xác nhận, deployment identity chỉ pull/deploy artifact đã được duyệt.

### 12.3. Audit trail cần đủ để tái dựng quyết định

Một người kiểm tra sau vài tháng phải trả lời được:

- Tại thời điểm deploy, **digest nào** được duyệt?
- Ai phê duyệt, theo policy **phiên bản nào** và với những ngoại lệ gì?
- Signature/provenance đã verify theo identity nào?
- Scan/SBOM bao phủ platform và thời điểm nào?
- Test nào chạy trên đúng artifact?
- Workload được chạy với Compose/network/secrets policy phiên bản nào?
- Sau deploy có CVE/compromise nào làm quyết định mất hiệu lực?
- Nếu rollback, **bản cũ** có còn đủ điều kiện an toàn không?

Log và chứng cứ nên được bảo vệ khỏi sửa/xóa trái phép theo chính sách retention. **Không nhúng credential thật vào approval record**.

## 13. Policy-as-code: từ lời khuyên thành điều kiện chặn thật

### 13.1. Quy trình hai tầng

~~~mermaid
flowchart LR
    SOURCE["Commit / request deploy"] --> CI["CI: build + test + generate evidence"]
    CI --> VERIFY["Verify digest, signer, provenance"]
    VERIFY --> SCAN["SBOM / CVE / license / secrets"]
    SCAN --> POLICY["Policy engine: các hard gate"]
    POLICY -->|"FAIL"| STOP["BLOCK/HOLD, không promotion"]
    POLICY -->|"PASS"| APPROVE["Approval record + signed release"]
    APPROVE --> PROMOTE["Promote cùng digest"]
    PROMOTE --> DEPLOY["CD: deploy theo digest"]
    DEPLOY --> MONITOR["Runtime monitoring + revalidation"]
~~~

**Lưu ý thứ tự:** Không phải cứ chạy scanner là “đã enforce security”. CI phải làm bước **check result và dừng pipeline** khi không đạt, đồng thời kiểm tra nguồn result đã được xác thực. Người có quyền deploy không được lén đổi reference/digest sau bước duyệt.

### 13.2. Ví dụ policy có điều kiện bắt buộc

~~~yaml
# Policy *minh họa*, không phải schema native Docker Compose
policy_name: critical-image-admission
version: "1.0"
allowed_registries:
  - registry.example.com
require:
  - exact_digest_sha256
  - approved_publisher
  - valid_signature_and_expected_signer
  - trusted_build_provenance_matching_subject
  - sbom_matching_subject_and_platform
  - fresh_vulnerability_scan
  - no_unapproved_blocking_findings
  - secret_scan_and_legal_review
  - runtime_hardening_review
  - test_evidence_for_exact_digest
  - release_approval_and_rollback_plan
on_missing_evidence: HOLD
on_forbidden_configuration: REJECT
~~~

**Cảnh báo:** file này là **pseudocode policy** để thiết kế rule; Docker Compose không hiểu `require: valid_signature_and_expected_signer`. Để enforce, phải chuyển quy tắc thành CI scripts/policy engine phù hợp (ví dụ OPA/Rego, Kyverno/Kubernetes, registry policy và custom checks) theo hệ thống thực tế.

### 13.3. Một phép check định dạng có ích nhưng chưa đủ

Trong Bash với biến `APP_IMAGE` đã được CI cấp từ release record:

~~~bash
# Chỉ kiểm tra cú pháp hậu tố digest; KHÔNG xác thực image an toàn.
if ! printf '%s\n' "$APP_IMAGE" | \
  grep -Eq '@sha256:[0-9a-f]{64}$'; then
  printf '%s\n' "REJECT: image must be pinned by sha256 digest" >&2
  exit 1
fi
~~~

Đoạn lệnh trên **không tự xác minh registry allowlist, publisher, chữ ký, provenance, SBOM hoặc CVE**. Ngoài ra cần chống trường hợp một reference hợp lệ về cấu trúc nhưng trỏ tới repository ngoài allowlist. Mọi check phải được nối với trusted evidence và exit status của pipeline; không đặt `|| true` sau verifier.

### 13.4. Gate phải đánh đúng digest **sau tất cả thao tác biến đổi**

Nếu pipeline rebuild/rebase/mirror image, digest có thể thay đổi hoặc artifact đích khác. Khi đó:

1. Verify nguồn đầu vào theo policy.
2. Thực hiện biến đổi trong pipeline được tin cậy.
3. Ghi digest/artifact sau biến đổi.
4. Tạo/xác minh SBOM, scan, provenance/signature thích hợp cho **artifact cuối**.
5. Phê duyệt **digest cuối** được đem deploy.

Không tái sử dụng “PASS” của image gốc cho một image đã thay layer rồi tuyên bố đó vẫn là cùng artifact.

## 14. Promotion không rebuild: giữ nguyên artifact đã kiểm tra

### 14.1. Tại sao không build lại riêng cho production?

Một anti-pattern:

~~~text
CI test: build image candidate:2.7.0
Staging: build lại từ nhánh release
Production: build thêm lần nữa với ARG ENVIRONMENT=prod
~~~

Ba lần build có thể dùng base image/dependency khác nhau và tạo **ba digest khác nhau**. Dù source commit không đổi, artifact được test **không còn chắc chắn là artifact production**.

Quy trình tốt hơn:

~~~text
Source commit cố định
    → CI build một artifact được kiểm soát
    → test/scan/verify đúng digest
    → promotion cùng digest (hoặc re-verify digest đích khi mirror)
    → deploy digest được phê duyệt + runtime config riêng
~~~

Không hard-code password, URL production hoặc feature flag production vào Dockerfile chỉ để phân biệt môi trường. Runtime config nên được cấp qua Compose environment/configs/secrets với quản lý quyền.

### 14.2. Pin artifact trong Compose

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Provide an approved image reference}"
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    stop_grace_period: 30s
~~~

Môi trường deploy cấp biến `APP_IMAGE` chứa **full registry/repository@sha256:<real digest>` đã duyệt. `:?` giúp fail nếu thiếu/rỗng; **không tự kiểm signature hoặc phê duyệt**.

Kiểm tra cấu hình mà chưa tạo container:

~~~bash
# Trong CI/CD với APP_IMAGE thật từ nguồn đã phê duyệt.
docker compose config --quiet
docker compose config --images
~~~

`config --images` chỉ hiển thị model; nó không bảo đảm digest thuộc signer tin cậy. Nếu file Compose còn mở rộng thêm `-f compose.prod.yaml`, env files hoặc profiles, **phải dùng đúng toàn bộ tập tùy chọn trong bước validate và deploy**.

### 14.3. Vòng đời container không phải vòng đời image

- `docker compose pull` tải image về nhưng **không tự đổi container đang chạy**.
- `docker compose build` xây image nhưng **không tự recreate container**.
- `docker compose up` có thể recreate khi image/config thay đổi.
- `docker compose restart` không áp dụng image mới và các runtime environment values mới theo cách recreate.

Do đó, quá trình approval cần kiểm **image mới** và cả **deployment thực sự dùng digest mới**, thông qua metadata container/Compose và logs/metrics sau rollout.

## 15. Lab A — Thiết lập hồ sơ đánh giá cho hai ứng viên (không pull/run)

**Mục tiêu:** đưa ra quyết định bằng **bằng chứng, không bằng cảm giác**. Lab này chỉ làm trên giấy hoặc file note riêng của người học, không yêu cầu tải image từ Internet và **không tạo/sửa file repository của module**.

### 15.1. Dữ kiện giả định

Ứng viên A:

~~~yaml
id: candidate-A
registry: registry.example.com
publisher: approved-platform-team
source_commit: known-and-reviewed
digest: recorded-for-linux-amd64-and-arm64
signature: verified-with-preapproved-identity
provenance: matches-source-commit-and-builder
sbom: available-for-both-platforms
cve_scan: passing-policy-with-current-database
secret_scan: pass
runtime_privileges: nonroot-and-minimal
tests: passing-for-exact-digest
license: approved
rollback: documented
~~~

Ứng viên B:

~~~yaml
id: candidate-B
registry: unknown-registry.example.invalid
publisher: unverified-brand-like-name
source_commit: unknown
tag: latest
digest: not-recorded
signature: missing
provenance: unknown
sbom: missing
cve_scan: old-and-incomplete
runtime_privileges: privileged-and-docker-socket
tests: only-manual-startup
rollback: unknown
~~~

Đây là **dữ kiện mô phỏng**, không phải kết quả kiểm tra một artifact có thật.

### 15.2. Bảng điền quyết định

| Gate | A | B | Hành động nếu không đạt |
|---|---|---|---|
| Registry/publisher được phép | Đạt theo dữ kiện | Không đạt/thiếu | HOLD/REJECT |
| Digest và platform | Đạt theo dữ kiện | Không đạt | HOLD |
| Signature/provenance | Đạt theo dữ kiện | Thiếu | HOLD/REJECT theo policy |
| SBOM/CVE/secret/license | Đạt theo dữ kiện | Thiếu/cũ | HOLD |
| Runtime hardening | Đạt theo dữ kiện | Quyền quá rộng | REJECT cho API thông thường |
| Test/rollback | Đạt theo dữ kiện | Thiếu | HOLD |

**Kết luận mẫu:** A **có thể APPROVED** nếu các evidence link thật đều được kiểm tra và không hết hạn; B **không đủ điều kiện** và phải HOLD/REJECT tùy gate. Lab mô phỏng **không tự phê duyệt** bất cứ image thực nào.

### 15.3. Câu hỏi tình huống

Giả sử A có đầy đủ chứng cứ nhưng image `linux/arm64` vừa có CVE chưa được scan lại. Bạn có được dùng A trên ARM production vì x86 pass không? **Không**, nếu policy yêu cầu bao phủ platform; cần re-scan/review đúng platform hoặc chặn deploy cho platform chưa đủ bằng chứng.

## 16. Lab B — Quan sát image reference, index và cấu hình mà không thực thi

**Yêu cầu:** Docker CLI và Docker Buildx/Compose plugin có mặt, mạng/registry metadata access nếu cần. Chỉ sử dụng repository được môi trường học cho phép; không làm trên Docker host production có thông tin quan trọng.

### 16.1. Kiểm tra metadata public image phổ biến

~~~bash
docker context show
docker buildx version
docker buildx imagetools inspect docker.io/library/alpine:3.21
~~~

Kết quả thường có manifest/index digest và danh sách platform nếu registry truy cập được. **Đừng tự điền digest hoặc coi tag `3.21` là phiên bản đang được khuyến nghị cho production**; mục tiêu là học cách đọc metadata.

### 16.2. Đối chiếu source với nơi phát hành

Dùng website/docs chính thức của dự án, trang image registry và định nghĩa Docker Official Images để kiểm tra:

- Registry/namespace/repository có đúng không?
- Tag còn được dự án support ở thời điểm dùng không?
- Chương trình Official/Verified có áp dụng cho repository thực không?
- Image có multi-arch không? Mỗi platform có digest nào?
- Có source/release link và cadence cập nhật đáng tin không?
- Có công bố cách tạo/verify SBOM/chữ ký/attestation không?

**Không cần chạy container để trả lời những câu hỏi nguồn gốc này.**

### 16.3. Nếu được phép pull vào máy lab

~~~bash
docker pull docker.io/library/alpine:3.21
docker image inspect docker.io/library/alpine:3.21 \
  --format 'id={{.Id}} user={{.Config.User}}'
docker image inspect docker.io/library/alpine:3.21 \
  --format 'repoDigests={{json .RepoDigests}}'
~~~

`docker pull` không chạy ENTRYPOINT, nhưng vẫn có network/disk/client risk và có thể cần credentials. Với image không rõ nguồn, dùng quy trình review trước; tuyệt đối không sử dụng host production làm sandbox.

### 16.4. Quan sát metadata không thay signature verification

Output `imagetools inspect` hoặc image labels cho biết artifact khai báo gì, **không tự chứng minh publisher có danh tính được phê duyệt**. Nếu policy cần signature/provenance, bước verify phải chạy bằng trust anchor được thiết lập độc lập.

## 17. Lab C — Diễn tập quy trình fail-closed trước khi deploy

Lab này dùng một hồ sơ mô phỏng để kiểm tra **logic ra quyết định** mà không tạo container.

### 17.1. Policy demo

~~~yaml
# PSEUDOCODE, không phải Compose syntax
critical_environment: true
must_have:
  - approved_registry_and_publisher
  - exact_digest_and_platform
  - signer_identity_verified
  - provenance_subject_matches_digest
  - sbom_and_current_cve_scan
  - no_unapproved_blocking_finding
  - no_embedded_secret
  - license_approved
  - runtime_hardening_passed
  - business_smoke_test_passed
  - authorized_release_approval
if_required_evidence_missing: HOLD
if_untrusted_signer_or_forbidden_privilege: REJECT
on_all_pass: APPROVED
~~~

### 17.2. Thay từng chứng cứ để thấy kết quả

| Thử nghiệm | Thay đổi so với hồ sơ A | Kết quả hợp lý |
|---|---|---|
| 1 | Không thay đổi, mọi bằng chứng thật đạt | APPROVED |
| 2 | Signature vẫn verify nhưng từ key chưa được phép | REJECT/HOLD theo hard gate về identity |
| 3 | Scan là `PASS` nhưng với tag cũ, không phải digest hiện tại | HOLD |
| 4 | CVE Critical mới ảnh hưởng đúng digest, chưa triage | HOLD/REJECT theo ngưỡng |
| 5 | Image không-root nhưng Compose mount Docker socket | REJECT theo baseline workload web |
| 6 | Chưa có kết quả restore test bắt buộc | HOLD |
| 7 | Repo đã đổi ownership sau approval | Thu hồi/tạm dừng approval để revalidate |
| 8 | Incident response đã thu hồi signer | Không tiếp tục promotion, điều tra phạm vi |

Nếu gate bắt buộc có trạng thái **UNKNOWN**, **không được tự quy đổi thành PASS**.

### 17.3. Cách biến bài lab thành CI thực

Các bước kiểm tra phải trả exit code khi fail, ví dụ:

~~~text
stage 1: resolve full image reference and digest
stage 2: verify registry/publisher allowlist
stage 3: verify signature and signer identity
stage 4: verify provenance subject/source/builder
stage 5: inspect SBOM and vulnerabilities per platform
stage 6: scan secrets/licenses and evaluate EOL
stage 7: evaluate Compose runtime permissions and secrets
stage 8: test exact image digest in controlled environment
stage 9: record independent approval, then promote exact digest
stage 10: deploy and verify actual container image reference
~~~

Đây là **checklist pipeline**, không phải script hoàn chỉnh có thể chạy chỉ bằng cách copy. Ở môi trường thật, cần chọn registry, scanner, verifier, policy engine và nguồn attestation có khả năng enforce.

## 18. Ngoại lệ, bản vá khẩn cấp và quy tắc chấp nhận rủi ro

### 18.1. Không phải mọi lỗ hổng đều có bản vá ngay lập tức

Một CVE mới có thể chưa có fixed version, hoặc image của vendor cập nhật chậm hơn khung thời gian xử lý incident. Không nên lách gate bằng cách:

- Sửa kết quả scanner thành `PASS` trong YAML.
- Tắt job scan/verification.
- Thêm `continue-on-error` cho tất cả security checks.
- Đổi tên tag để né rule.
- Dùng `latest` thay digest để khỏi ghi dấu vết.
- Chạy `--privileged` vì bản vá tạm cần chỉnh một file.

### 18.2. Hồ sơ ngoại lệ đủ điều kiện

Một ngoại lệ nên ghi:

| Thuộc tính | Yêu cầu |
|---|---|
| Gate nào được miễn | Ví dụ một CVE cụ thể, không phải “mọi CVE” |
| Digest/platform/service/env | Phạm vi chính xác, không áp dụng tràn sang release khác |
| Mức độ rủi ro và lý do | Tác động, khả năng khai thác, vì sao chưa có fix |
| Biện pháp bù trừ | Giới hạn network, tắt feature, WAF/rate limit, không cấp quyền thừa |
| Owner phê duyệt | Người/nhóm có thẩm quyền theo chính sách |
| Ngày hết hạn | Rõ ràng, không “tạm thời vô thời hạn” |
| Kế hoạch khắc phục | Ai làm, mốc nào, trigger kiểm tra lại |
| Giám sát | Alert/log/metric và dấu hiệu phải thu hồi ngoại lệ |
| Không được miễn | Những điều kiện tuyệt đối như digest mismatch hoặc publisher không tin cậy, nếu policy quy định |

**Ngoại lệ chỉ có hiệu lực trong phạm vi được chấp thuận.** Một ngoại lệ cho `payment-api` trên `amd64` không tự hợp thức hóa image khác hoặc deployment `arm64`.

### 18.3. Emergency hotfix vẫn cần chain of custody

Với khẩn cấp, tổ chức có thể rút ngắn một số bước phê duyệt thủ công nhưng **không nên bỏ việc định danh artifact, xác thực source/signer, bảo vệ secrets và ghi audit trail**. Có thể:

- Dùng emergency approver đã định trước.
- Tự động hóa kiểm tra để giảm thời gian chờ.
- Chặn những gate tuyệt đối không được miễn.
- Ghi incident ID, lý do và deadline hậu kiểm.
- So sánh rủi ro **không vá** với rủi ro **triển khai artifact chưa đủ evidence** theo quy trình phê duyệt.

Không sửa policy ngay trong lúc incident để làm nó bỏ chặn một digest rồi quên khôi phục.

## 19. Hậu kiểm liên tục: approval không có hiệu lực vĩnh viễn

### 19.1. Điều gì làm một approval phải xét lại?

- Xuất hiện CVE mới ảnh hưởng package trong image.
- OS/JRE/base image chạm mốc EOL hoặc ngừng nhận security updates.
- Signing key/issuer/CI builder bị compromise hoặc thu hồi.
- Source repository đổi chủ, publisher bị takeover, tag drift bất thường.
- Image bị phát hiện chứa credential, malware hoặc hành vi khác contract.
- Cấu hình runtime/Compose thay đổi (cấp `privileged`, host mount, egress mới).
- Bắt đầu triển khai lên platform chưa được scan/test.
- Hết hạn của ngoại lệ, scan result hoặc approval record theo policy.
- Có incident vận hành/data breach cần điều tra artifact đang chạy.

### 19.2. Inventory theo digest để trả lời nhanh

Lưu tối thiểu:

~~~text
service | environment | host/cluster | repository@digest
platform | source-commit | signer-identity | approved-at
scan-evidence | SBOM-reference | exception-id | owner
deployed-at | current-health | next-review
~~~

Inventory nên có khả năng trả lời “Những instance nào đang chạy digest X?” mà không phải SSH thủ công từng host. Dùng labels/registry record/CI/CD inventory hoặc công cụ quản lý tương ứng, nhưng đừng coi một tag mutable là khóa định danh duy nhất.

### 19.3. Tự động hóa revalidation

Một hệ thống kiểm soát tốt có thể định kỳ đánh giá lại các digest đang chạy khi có:

- Vulnerability advisory mới.
- Bản vá cho distro/runtime.
- Chữ ký/publisher trust update.
- Kết quả monitoring nghi ngờ.
- Thay đổi policy bảo mật hoặc regulatory requirements.

**Không tự động chạy một image chưa được duyệt chỉ để “quan sát hành vi”** trong môi trường quan trọng. Nếu cần sandbox analysis, dùng hạ tầng cô lập có chính sách rõ ràng.

## 20. Incident response và rollback khi image bị chặn/thu hồi

### 20.1. Khi phát hiện vấn đề sau deploy

1. Xác định đúng **digest/platform** và những service đang sử dụng.
2. Ngừng promotion/rollout mới và xem chính sách cách ly artifact.
3. Bảo toàn evidence: logs, provenance, SBOM, CI audit, registry events, approval history.
4. Đánh giá token/secrets/volumes/network image có thể truy cập; rotate credential nếu có khả năng lộ.
5. Quyết định cô lập workload, giảm egress hoặc chuyển traffic, tùy mức độ khẩn cấp.
6. Tạo hoặc chọn artifact **đã qua gate** để patch/rollback.
7. Kiểm tra database schema/volume dữ liệu có tương thích với bản rollback không.
8. Triển khai có kiểm soát, xác minh image thực, health, request errors và dữ liệu.
9. Cập nhật danh sách digest bị cấm và nguyên nhân để ngăn tái sử dụng.
10. Hậu kiểm sự cố và điều chỉnh policy/pipeline.

### 20.2. Rollback không miễn kiểm duyệt

Một digest v1 từng được duyệt có thể **không còn an toàn** tại thời điểm rollback vì CVE mới hoặc signing key bị thu hồi. Do vậy quy trình rollback critical nên:

- Giữ một hoặc nhiều artifact được bảo quản đúng quyền/retention.
- Có thể revalidate bản rollback trước khi khôi phục.
- Ghi lại config, secrets, database compatibility và network policy.
- Kiểm tra recovery/restore theo RTO/RPO.
- Có phương án khẩn cấp nếu không có bản vừa tương thích vừa đạt security gate.

Đừng chọn `latest` hoặc image community ngẫu nhiên để thay thế khi một digest bị chặn.

### 20.3. Vì sao không xóa toàn bộ image/volume lúc phát hiện sự cố?

Lệnh dọn hệ thống thiếu phạm vi có thể mất **dữ liệu người dùng, artifact rollback và bằng chứng điều tra**. Incident response phải tách điều tra/bảo toàn evidence với việc cleanup sau khi đã có phê duyệt.

## 21. Checklist quyết định vào môi trường quan trọng

### 21.1. Identity và artifact

- [ ] Registry/namespace/repository được phê duyệt, owner/publisher xác thực từ nguồn chính thức.
- [ ] Source commit, release tag và **exact digest** đã ghi nhận.
- [ ] Đã xác định index/manifest digest và platform sẽ deploy.
- [ ] Signer key/identity/issuer khớp policy, chữ ký verify đúng subject.
- [ ] Provenance source/builder/workflow/subject đạt gate, attestation có nguồn xác thực.
- [ ] Không dùng kết quả của tag/platform khác để phê duyệt digest hiện tại.

### 21.2. Security, lifecycle và pháp lý

- [ ] SBOM hợp lệ theo scope chính sách, có thể truy vết dependencies.
- [ ] Scan CVE đúng digest/platform và đủ mới; blocking findings đã xử lý.
- [ ] OS/JDK/runtime còn được hỗ trợ hoặc có ngoại lệ hợp lệ.
- [ ] Không có credential thật trong layer/build logs/metadata.
- [ ] Malware/behavior review phù hợp mức rủi ro.
- [ ] License review và chính sách sử dụng đáp ứng yêu cầu.

### 21.3. Deployment và vận hành

- [ ] Compose/runtime policy không cấp `privileged`, `SYS_ADMIN`, Docker socket hoặc host mounts khi không có nhu cầu.
- [ ] Non-root, capabilities tối thiểu, no-new-privileges, read-only/mounts khi phù hợp.
- [ ] Secrets ngoài image, network ingress/egress và TLS được kiểm soát.
- [ ] CPU/memory/PIDs limits, logging, metrics, health/readiness và graceful shutdown được kiểm tra.
- [ ] Test/smoke đúng digest; migration/volume backup và rollback được đánh giá.
- [ ] Pipeline chặn deploy nếu thiếu bằng chứng hoặc gate FAIL.

### 21.4. Quyết định và hậu kiểm

- [ ] Owner, approver, policy version, evidence links và timestamp được lưu.
- [ ] Ngoại lệ có phạm vi/expiry/biện pháp bù trừ, không vượt hard gate tuyệt đối.
- [ ] Deploy đúng digest đã phê duyệt, xác minh container sau rollout.
- [ ] Inventory theo digest/platform/service phục vụ incident response.
- [ ] Có cơ chế revalidation khi CVE, signer/publisher hoặc policy thay đổi.

**Quy tắc ra quyết định:** nếu một gate **bắt buộc** chưa được chứng minh đạt, trạng thái là **HOLD hoặc REJECT** theo chính sách; một điểm số tổng hay cảm nhận “image phổ biến” không thể thay thế.

## 22. Bài tập tổng hợp và tự đánh giá

**Tình huống:** team vận hành ứng dụng Spring Boot trên Docker Compose. Image v2 đã build bằng BuildKit và smoke test thành công ở máy developer. Nhà phát hành là nhóm nội bộ nhưng CI sử dụng token cá nhân để push registry production. Compose tham chiếu `team/api:latest`; image có SBOM nhưng chỉ cho `amd64`, trong khi production có `arm64`. Báo cáo CVE tuần trước còn một High chưa triage. Signature được tạo bởi một khóa mới nhưng chưa đưa vào trust anchor của tổ chức. Dockerfile không chứa password, nhưng cấu hình runtime mount Docker socket để tiện kiểm tra trạng thái container. Release cần lên production trong tuần và business owner hỏi “Có thể approve luôn không?”.

### 22.1. Những thiếu sót cần nhận ra

| Dấu hiệu | Tầng ảnh hưởng | Vì sao phải xử lý? |
|---|---|---|
| CI push bằng token cá nhân | Identity/IAM | Không rõ quyền phát hành, rotation và audit |
| Dùng tag `latest` | Artifact identity | Release có thể drift |
| SBOM chỉ có `amd64` | Coverage | Không đủ evidence cho ARM |
| High CVE chưa triage | Vulnerability policy | Không thể tự coi là pass |
| Khóa ký chưa trong trust store | Signature gate | “Có chữ ký” chưa nghĩa “được tin cậy” |
| Docker socket mount | Runtime security | Có khả năng kiểm soát daemon, vượt nhu cầu API thường |
| Chỉ smoke ở máy developer | Test provenance | Không chắc đúng digest/config môi trường |
| Không có release approval record | Governance | Không đủ audit/rollback traceability |

### 22.2. Bài tập thực hành

| Bước | Minh chứng cần thu | Câu hỏi |
|---|---|---|
| 1 | Phân loại tác động dữ liệu/service | Vì sao đây là môi trường critical? |
| 2 | Xác minh publisher, repo, IAM push | Token cá nhân vi phạm kiểm soát nào? |
| 3 | Resolve digest/index/platform | Vì sao tag mutable không đủ? |
| 4 | Verify signature theo trust anchor | Vì sao ký bằng khóa bất kỳ không được? |
| 5 | Kiểm tra provenance commit/builder/workflow | Điều gì liên hệ source với image thật? |
| 6 | SBOM/scan cho `amd64` và `arm64` | Vì sao cần kiểm từng biến thể? |
| 7 | Triage High CVE và EOL | Khi nào phải chặn hoặc xin ngoại lệ? |
| 8 | Review Compose mounts/capabilities | Vì sao mount Docker socket là red flag? |
| 9 | Test trên digest chuẩn bị deploy | Smoke developer có đủ không? |
| 10 | Ghi HOLD/REJECT/APPROVED có bằng chứng | Ai có thẩm quyền phê duyệt? |
| 11 | Thiết kế promotion không rebuild | Làm sao giữ đúng artifact được test? |
| 12 | Lập rollback/revalidation | Approval thay đổi thế nào khi có CVE mới? |

### 22.3. Câu hỏi kiểm tra nhanh

- **Image chạy được ở development có đủ để vào production không?** Không; cần nguồn, integrity, security, deployment và approval evidence.
- **Image có digest thì đã biết publisher thật chưa?** Chưa; digest chỉ định danh nội dung.
- **Ký bằng một key mới bất kỳ có đạt policy không?** Không; key/identity phải được trust trước theo quy trình.
- **Có provenance JSON là chắc chắn build đáng tin chưa?** Không; phải verify signer, builder/source/workflow và subject.
- **SBOM bao phủ `amd64` có chứng minh image `arm64` sạch không?** Không; platform có thể khác thành phần.
- **Scan “0 Critical” có đồng nghĩa không còn lỗ hổng không?** Không; còn thời điểm, false negatives và rủi ro chưa có CVE.
- **Lỗi scan tool có thể coi là PASS để không chậm release không?** Không; thiếu evidence phải HOLD nếu gate bắt buộc.
- **Image official/verified có được miễn kiểm CVE không?** Không; badge không thay kiểm soát artifact.
- **Registry nội bộ có làm mọi image tự được phép không?** Không; cần trusted publisher và pipeline ingest.
- **Có thể giữ tag `latest` sau khi test không?** Không nên cho critical; pin đúng digest được phê duyệt.
- **Cấu hình Compose mount Docker socket có thể bị từ chối dù image đã ký không?** Có; runtime policy là gate riêng.
- **Dùng `docker compose config` có kiểm signature tự động không?** Không; chỉ resolve Compose model.
- **Rebuild image ở production từ cùng source có chắc cùng digest với staging không?** Không; base/dependency/toolchain/metadata có thể khác.
- **Có thể dùng ngoại lệ vô thời hạn cho một CVE High không?** Không nên; cần owner, expiry, remediation và risk approval.
- **Có phải mọi ngoại lệ đều được miễn cả identity/digest mismatch không?** Không; một số hard gate có thể tuyệt đối theo policy.
- **Rollback về image cũ có luôn an toàn không?** Không; image cũ có thể có CVE mới hoặc không tương thích schema.
- **Một approval có hiệu lực vĩnh viễn không?** Không; phải revalidate theo sự kiện và lịch policy.
- **Kết quả nào phù hợp khi thiếu SBOM, chưa verify signer hoặc scan chưa hoàn tất?** HOLD/REJECT theo hard gate; không tự APPROVED.
- **Mục tiêu cuối cùng của admission là gì?** Đảm bảo **artifact cụ thể**, được xác thực và đáp ứng rủi ro của **môi trường mục tiêu**, chỉ được deploy khi có bằng chứng/approval và cơ chế hậu kiểm.

**Kết luận:** **Cho phép Docker image đi vào môi trường quan trọng là một quyết định kiểm soát rủi ro dựa trên nhiều gate bắt buộc**, không phải kết quả của một lệnh build, một badge nhà xuất bản hay một lần quét CVE. Cần biết ai phát hành, image được tạo từ source và CI nào, digest/platform nào đã được kiểm chứng, có chữ ký/provenance/SBOM phù hợp không, rủi ro bảo mật có được xử lý và cấu hình runtime có giới hạn quyền hay không. Sau khi APPROVED, phải promotion đúng artifact, giữ bằng chứng, xác minh container đã chạy đúng digest và **liên tục xét lại** khi có lỗ hổng, incident hoặc thay đổi nguồn tin cậy.

## Tài liệu tham khảo chính thức và tiêu chuẩn nền tảng

- [Docker Docs — Docker Scout](https://docs.docker.com/scout/): quan sát SBOM, CVE, image security và chính sách theo tính năng công cụ.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance/SBOM attestation khi build bằng BuildKit/Buildx phù hợp.
- [Docker Docs — Build best practices](https://docs.docker.com/build/building/best-practices/): pin base image, build lặp lại và bảo mật Dockerfile.
- [Docker Docs — Docker Compose file services](https://docs.docker.com/reference/compose-file/services/): image reference, privileges, mounts, security options.
- [Docker Docs — Docker Compose config](https://docs.docker.com/reference/cli/docker/compose/config/): render model cuối và image references trước deploy.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifest/index và các đối tượng có digest.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): trao đổi/định danh artifact qua registry.
- [Sigstore Cosign — Verify signatures](https://docs.sigstore.dev/cosign/verifying/verify/): xác minh chữ ký với key/certificate identity theo policy.
- [Notary Project / Notation](https://notaryproject.dev/docs/): lựa chọn công cụ và mô hình trust cho OCI artifacts.
- [SLSA](https://slsa.dev/): khung bảo vệ build integrity và provenance.
- [SPDX](https://spdx.dev/) và [CycloneDX](https://cyclonedx.org/): định dạng SBOM.
- [NIST SP 800-218 — Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final): thực hành SDLC an toàn và bảo vệ thành phần phần mềm.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): nguy cơ và biện pháp bảo vệ container.

Một policy thực tế cần được hiệu chỉnh theo Docker Engine/Compose/Buildx, registry, phương thức ký, runtime, pháp luật và mức rủi ro của tổ chức. Tên cờ CLI, hỗ trợ signature/attestation, advisory data và năng lực policy engine có thể thay đổi theo phiên bản. **Đừng dùng một YAML mẫu hoặc chuỗi `PASS` tự khai báo làm chứng cứ**: chỉ ra quyết định khi verifier và người có thẩm quyền đã đối chiếu **đúng digest, platform, publisher, builder, environment và thời điểm**.
