# Bảo vệ image bằng nguồn tin cậy, digest và quy trình kiểm chứng

> **Chương: Bảo mật workload.** Bài học thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, với mục tiêu nắm cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**. Ở bài này, “bảo vệ image” không đơn thuần là đổi `:latest` thành số phiên bản, mà là bảo đảm Kubernetes chỉ chạy **đúng nội dung image được phê duyệt**, lấy từ nguồn phù hợp, có bằng chứng xây dựng/kiểm chứng và có khả năng điều tra, thu hồi, cập nhật an toàn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện các ranh giới tin cậy trong chuỗi **source code → build → registry → deployment → kubelet/container runtime → Pod**.
2. Giải thích khác biệt giữa **registry/repository**, **tag**, **digest SHA-256**, **OCI image manifest** và **multi-platform image index/manifest list**.
3. Phân biệt **bất biến tham chiếu nội dung bằng digest** với **chứng thực nguồn gốc, chữ ký và đánh giá lỗ hổng**; không nhầm hash thành bằng chứng image an toàn.
4. Viết image reference có digest đúng dạng `registry.example.test/team/app@sha256:<64-ký-tự-hex>`, và hiểu vì sao pin tag hoặc `imagePullPolicy: Always` không tương đương pin digest.
5. Thiết kế quy trình chọn nguồn tin cậy, build có kiểm soát, kiểm tra SBOM/vulnerability, xác minh chữ ký và provenance/attestation trước khi triển khai.
6. Hiểu các lựa chọn **key-based/keyless signing**, identity/issuer, transparency log, attestation gắn digest, chính sách tin cậy và trường hợp cần từ chối deploy.
7. Sử dụng Kubernetes `imagePullSecrets`/ServiceAccount hoặc credential provider theo nguyên tắc tối thiểu; phân biệt authentication để **pull image** với ServiceAccount token để **gọi Kubernetes API**.
8. Nhận biết các phương án kiểm soát admission như ValidatingAdmissionPolicy, Gatekeeper, Kyverno hay image-verification webhook; giải thích giới hạn của mỗi giải pháp.
9. Thực hành **kiểm chứng có kiểm soát** bằng CLI đọc metadata registry, đối chiếu digest/signature/SBOM, sử dụng Pod manifest pin digest và kiểm tra image thực tế trên node.
10. Chẩn đoán `ErrImagePull`, `ImagePullBackOff`, `InvalidImageName`, denied admission, kiến trúc không tương thích, lỗi TLS/registry credentials và sai khác image tag/digest.
11. Thiết kế rollback/canary, rotation credential và bằng chứng triển khai có thể kiểm toán mà **không** lộ token, private key, dockerconfigjson hoặc dữ liệu ứng dụng.

## 1. Vấn đề: YAML nhìn giống nhau nhưng image chạy có thể khác

Giả sử Deployment có trường:

```yaml
containers:
  - name: web
    image: registry.example.test/platform/web:1.4.2
```

Tên `1.4.2` giống một phiên bản phát hành, nhưng **tag về mặt registry chỉ là tên tham chiếu có thể được chuyển sang manifest khác**, trừ khi hạ tầng registry áp chính sách bất biến và quản trị đúng. Nếu một người có quyền push ghi đè tag, hai Pod được tạo ở hai thời điểm có thể dùng nội dung khác nhau dù manifest và Helm values **không đổi**.

Tình huống khác: người triển khai dùng tag `:latest` và `imagePullPolicy: Always`, tin rằng “luôn tải bản mới nhất” là an toàn. Thực tế cách này làm tính tái lập kém, phụ thuộc ai kiểm soát tag, có thể kéo image không được review, và không xác minh chữ ký hay provenance.

**Mục tiêu bảo vệ image:** Trả lời được ba câu hỏi độc lập.

1. **Nội dung nào?** Image manifest và các layers chính xác được định danh bằng digest nào?
2. **Ai/công đoạn nào tạo và chứng thực?** Pipeline nào, source/revision nào, signing identity/issuer/key nào được chính sách cho phép?
3. **Có được chạy ở đây, vào thời điểm này không?** Scan/policy exceptions, môi trường dev/prod, rủi ro dependency, admission/registry authorization và phê duyệt của owner có phù hợp không?

```mermaid
flowchart LR
    SRC["Source repository<br/>commit/review"] --> BUILD["Build runner cô lập<br/>dependencies, base image"]
    BUILD --> SCAN["Scan + SBOM + provenance"]
    SCAN --> SIGN["Ký/attest digest<br/>identity được tin"]
    SIGN --> REG["Registry được kiểm soát"]
    REG --> VERIFY["Policy gate<br/>registry/digest/signature"]
    VERIFY --> DEP["GitOps/Deployment<br/>image@sha256:..."]
    DEP --> ADMIT["Admission check"]
    ADMIT --> KUBE["Kubelet pull + runtime"]
    KUBE --> POD["Pod chạy image"]
    AUDIT["Evidence + monitor + revoke"] -.-> BUILD
    AUDIT -.-> VERIFY
    AUDIT -.-> ADMIT
```

**Không có một lớp nào thay thế tất cả lớp khác.** Digest cố định nội dung, nhưng không xác minh ai tạo nội dung; chữ ký xác minh theo quy tắc trust, nhưng người ký đáng tin vẫn có thể ký một image chứa lỗ hổng; registry allowlist không chứng minh artifact chưa từng bị đầu độc trong pipeline.

## 2. Nguồn image tin cậy là gì?

Một image được coi là “đến từ nguồn tin cậy” khi tổ chức xác định **chính sách và bằng chứng** cho toàn chuỗi cung ứng, không chỉ dựa trên tên miền giống tên công ty.

### 2.1 Các thực thể cần phân biệt

| Khái niệm | Ví dụ minh họa | Vai trò |
|---|---|---|
| **Registry** | `registry.example.test` | Dịch vụ lưu/phục vụ manifest, blobs, tags và artifact liên quan; có TLS, authentication, authorization, retention. |
| **Repository** | `platform/web` | Không gian tên image trong registry, thường có ACL riêng. |
| **Tag** | `:1.4.2` hoặc `:stable` | Alias/convenient label có thể trỏ tới digest cụ thể tại một thời điểm. |
| **Digest** | `sha256:...` | Hash của **bytes của đối tượng manifest hoặc index** mà reference trỏ tới, theo thuật toán được khai báo. |
| **OCI manifest** | Manifest cho một image/platform | Tham chiếu config và layer descriptors/digests. |
| **OCI index / Docker manifest list** | Image hỗ trợ amd64/arm64 | Chứa nhiều manifest theo architecture/OS/platform; digest của index khác digest từng image manifest con. |
| **Artifact phụ** | Chữ ký, SBOM, provenance, attestation | Bằng chứng gắn với artifact/digest; cần kiểm chứng theo policy, không chỉ tồn tại trên registry. |
| **Image runtime** | Image đã được runtime trên node dùng | Cần đối chiếu thông tin runtime/imageID và platform, không chỉ tên tag trong PodSpec. |

### 2.2 Nguồn tin cậy cần thỏa tiêu chí nào?

Một danh sách tiêu chí khả thi:

- **Registry được cho phép**, tên miền chính xác, TLS certificate/CA đáng tin, không dùng endpoint giả hay bỏ xác minh TLS.
- **Repository được quản trị** bởi owner cụ thể, quyền push/delete/tag hạn chế, audit publish và chính sách retention.
- **Build pipeline được kiểm soát** (runner, source repo, protected branch/tag, review/approval, dependencies và secrets).
- **Base image được chọn có chủ đích**, cập nhật bản vá, dùng digest đã kiểm chứng; không lấy image tùy ý từ nguồn public rồi deploy production.
- **Digest được xác định và lưu lại** tại thời điểm phát hành, không dựa vào tag đang trỏ ở hiện tại.
- **Chữ ký/attestation được xác minh với trust root/policy đúng**, bao gồm signing identity và issuer hoặc public key đáng tin.
- **SBOM và kết quả vulnerability scan** gắn với artifact cụ thể; có ngưỡng/ngoại lệ được phê duyệt, không chỉ “có file scan”.
- **Admission/GitOps policy** ngăn triển khai image không đáp ứng quy tắc ở môi trường bảo vệ cao.
- **Runtime monitoring và incident response** xác định được image nào đang chạy ở node/namespace nào khi có CVE hoặc digest bị thu hồi.

**Allowlist tên miền là lớp lọc đầu**, không là chứng minh đủ về supply-chain integrity. Một registry riêng có thể vẫn chứa image độc hại nếu tài khoản push, runner build, base image hoặc dependency bị xâm phạm.

### 2.3 Chọn registry public, private hay mirror?

| Lựa chọn | Ưu điểm | Rủi ro/cần xác minh |
|---|---|---|
| Registry public được duyệt | Dễ lấy image/upstream updates. | Namespace squatting, tag thay đổi, rate limit, nguồn publish, chữ ký/SBOM có thể thiếu. |
| Registry private của tổ chức | ACL, audit, retention, mirror/proxy và kiểm soát release tốt hơn. | Quyền push quá rộng, shared credentials, registry outage, replication không đồng nhất. |
| Registry proxy/cache/mirror | Giảm phụ thuộc bên ngoài, tốc độ pull và khả năng kiểm soát artifact. | Mirror có thể làm thay đổi repository reference/signature lookup; phải đối chiếu digest và registry identity theo policy. |
| Air-gapped registry | Hạn chế egress, quản trị artifact vào môi trường biệt lập. | Cần quy trình import + attest/scan + update CVE + rotation đồng bộ, không thể “scan một lần là mãi mãi”. |

Khi chuyển image qua registry khác, **đừng suy rằng chữ ký luôn được tìm tự động tại vị trí mới**. OCI referrers/registry support, artifact copying, digest preservation và policy identity có thể khác nhau tùy công cụ. Cần kiểm tra lại artifact và chữ ký sau migration/mirroring.

## 3. Tag, digest và tính tái lập

### 3.1 Tag là tên, digest tham chiếu nội dung

Hai cách khai báo:

```yaml
# Tham chiếu theo tag — dễ đọc, nhưng tag có thể đổi đích.
image: registry.example.test/platform/web:1.4.2

# Tham chiếu theo digest — placeholder chưa dùng được.
image: registry.example.test/platform/web@sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST
```

Khi dùng digest đúng, Kubernetes/container runtime yêu cầu một manifest/index có digest đã chỉ định. Registry hoặc một tác nhân trung gian **không thể thay bytes manifest rồi vẫn giữ cùng SHA-256 digest hợp lệ** mà không bị phát hiện bởi cơ chế kiểm tra nội dung bình thường.

**Giới hạn quan trọng:**

- Digest bảo vệ **tính toàn vẹn bytes được băm**, không tự chỉ ra nguồn gốc hoặc chất lượng.
- Image độc hại cũng có digest ổn định. “Pin digest” không đồng nghĩa “tin cậy image”.
- Registry có thể **xóa hoặc không còn phục vụ** digest; pin digest không bảo đảm tính sẵn sàng.
- Digest có thể là **index** cho nhiều architecture, không phải manifest riêng của amd64/arm64.
- PodSpec muốn cập nhật image phải **thay digest trong desired state**; đó là điều có lợi cho review, nhưng cần quy trình refresh.
- Artifact được mirror có thể thay đổi cách manifest được serialize hoặc media type; cần xác minh digest thật sau copy, đừng giả định mọi thao tác copy bảo toàn bytes.

### 3.2 Tag có thể vừa ở cùng reference với digest

Định dạng OCI/Docker-style có thể thấy:

```text
registry.example.test/platform/web:1.4.2@sha256:<64-hex>
```

Khi cả tag và digest xuất hiện, **digest là tiêu chí định danh nội dung được pull** theo semantics reference hỗ trợ; tag phục vụ người đọc. Nhưng để tránh nhầm trong code review và policy parser, nhiều đội chọn cách khai báo **chỉ có `@sha256:...`** trong production manifest.

Không dùng cú pháp giả `image: tag:sha256:...`; phân biệt dấu `:` ở tag với `@sha256:` ở digest.

### 3.3 Digest của manifest/index và digest của từng layer

Một container image không phải một file duy nhất. OCI thường có cấu trúc:

```mermaid
flowchart TD
    REF["registry/team/web@sha256:INDEX_DIGEST"] --> IDX["OCI image index<br/>digest riêng"]
    IDX --> AMD["linux/amd64 image manifest<br/>digest riêng"]
    IDX --> ARM["linux/arm64 image manifest<br/>digest riêng"]
    AMD --> CFG1["Config descriptor"]
    AMD --> LA1["Layer descriptors"]
    ARM --> CFG2["Config descriptor"]
    ARM --> LA2["Layer descriptors"]
```

**Hệ quả trong cluster nhiều kiến trúc:**

- Một digest của **multi-platform index** có thể được dùng trên node amd64 và arm64; runtime chọn manifest con thích hợp theo platform nếu index hỗ trợ.
- Hai node có thể tải **hai manifest con khác nhau** nhưng cùng thuộc index đã pin; điều đó không phải nhất thiết là image drift.
- `containerStatuses[].imageID` được runtime báo có thể biểu thị manifest digest/platform-specific reference khác với digest index trong `spec.containers[].image`.
- Nếu node không có architecture/OS được index hỗ trợ, Pod có thể không pull hoặc không chạy được; pin digest không tự tạo image cho architecture thiếu.
- Một số công cụ ký/chính sách có thể xác minh **index digest** hoặc **platform manifest digest** theo mô hình phát hành; policy phải quy định rõ artifact subject cần tin.

**Không so sánh chuỗi imageID với PodSpec digest mà bỏ qua khả năng multi-arch**; cần kiểm tra manifest/index và platform thực trước khi kết luận đã chạy sai image.

### 3.4 `imagePullPolicy` không phải cơ chế xác minh tính an toàn

| Chính sách | Hành vi chính | Không cung cấp |
|---|---|---|
| `IfNotPresent` | Tận dụng image đã có trên node khi thích hợp, nếu không sẽ pull. | Chữ ký, scan CVE hoặc bảo đảm tag bất biến. |
| `Always` | Mỗi lần container cần khởi chạy, runtime/kubelet cố resolve image name qua registry (có thể dùng cache layers theo digest). | Chữ ký/provenance và đảm bảo tag không bị thay. |
| `Never` | Không pull image từ registry, chỉ dùng image có sẵn trên node. | Bảo đảm image cached được build/publish đáng tin. |

**Chú ý defaulting:** Khi Pod object được tạo, `imagePullPolicy` thường được default dựa vào cách khai báo image (ví dụ `:latest` hoặc không ghi tag thường đi với `Always`; image khác/digest thường đi với `IfNotPresent`). Việc sửa image field ở Pod template sau này **không mặc nhiên làm API server tự thay giá trị imagePullPolicy đã được default trước đó**; hãy khai báo chủ đích và xem PodSpec thực.

**Sai lầm cần tránh:** `Always` không có nghĩa “luôn tải lại toàn bộ bytes”, cũng không có nghĩa “luôn có bản an toàn nhất”. Nếu tag đổi, node có thể pull manifest mới không qua approval. Muốn tái lập release phải pin digest và có gate phù hợp.

### 3.5 Immutable tag không thay thế digest và signature

Một registry có thể bật **immutable tags** để giảm khả năng push lại tên phiên bản. Đây là biện pháp tốt, nhưng vẫn cần:

- kiểm tra quyền sửa/chính sách registry và khả năng bypass của admin;
- xác minh tag trỏ tới digest nào tại **thời điểm triển khai**;
- ghi digest trong release record và manifests;
- ký digest / attest provenance khi chính sách yêu cầu;
- giữ chính sách retention để artifact không bị xóa trước khi rollback.

Tag bất biến là **quy tắc vận hành ở registry**; digest là **định danh nội dung**; signature/attestation là **bằng chứng về chủ thể và quy trình**. Ba lớp bổ sung cho nhau.

## 4. Mô hình mối đe dọa của container image

| Nguy cơ | Ví dụ | Lớp giảm thiểu |
|---|---|---|
| Tag bị ghi đè | `web:stable` trỏ sang manifest mới chưa review. | Pin digest, immutable tags, protected release. |
| Typosquatting/nguồn không đáng tin | Kéo nhầm image có tên gần giống project thật. | Allowlist registry/repository, provenance và signature verification. |
| CI build bị xâm phạm | Runner chèn file độc hại trước khi ký/push. | Runner cô lập, build provenance, protected workflow, key management, monitoring. |
| Dependency/base image bị đầu độc | Image dựa vào base hoặc package độc hại. | Base image pin digest, dependency policy, SBOM, scan, review. |
| Registry account bị chiếm | Attacker push/tag/delete artifacts. | MFA/least privilege push, short-lived robot creds, audit, immutable/restricted repos. |
| Private registry TLS bị làm giả | Client bị chuyển sang endpoint giả. | TLS/CA verification, kiểm soát DNS/network, không dùng insecure registry. |
| Registry credential bị lộ | Push/pull token trong CI/log/kubeconfig. | Vault/credential provider, rotation, scope riêng, tránh in secret. |
| Artifact cũ chứa CVE | Image đã được ký nhưng dependency có lỗ hổng mới. | Scan định kỳ/rescan + patch release/exception có hạn. |
| Chữ ký của principal sai | Image được ký bởi pipeline repo khác. | Verify identity, issuer, key/trust root, repo/branch/workflow policy. |
| Chỉ kiểm tra ở CI | Workload được áp trực tiếp qua API bằng image khác. | Admission enforcement + audit + GitOps reconciliation. |
| Bỏ qua init/ephemeral containers | Container chính pin digest nhưng init container dùng `latest`. | Kiểm tra mọi image fields và subresources/Pod templates. |
| Multi-architecture khác nhau | Index digest giống, manifest con khác kiến trúc. | Kiểm tra platform/index/signing policy, runtime imageID. |
| Rollback không có artifact | Registry retention xóa digest bản cũ. | Release retention và phương án rollback/restore đã kiểm thử. |

**Không lẫn lộn “image chưa bị chỉnh sửa” với “image không có lỗi”.** Một image đã ký hợp lệ vẫn có thể chứa mã nguồn độc hại nếu pipeline hoặc người ký bị chiếm. Chữ ký là tín hiệu tin cậy cần gắn với quy trình và chính sách, không phải chứng nhận tuyệt đối.

## 5. Quy trình kiểm chứng image theo từng cổng kiểm soát

Một quy trình end-to-end gợi ý:

1. **Chấp thuận source**: repo, branch/tag, PR, owner, licensing, dependency policy và mức bảo vệ nhánh.
2. **Build có kiểm soát**: runner cô lập, pin base image/dependencies, secrets ngắn hạn, tối thiểu network egress khi phù hợp.
3. **Sinh định danh artifact**: push manifest/index và lấy **digest thực do registry xác nhận**.
4. **Kiểm tra chất lượng/bảo mật**: SBOM, scan dependency/OS package, secret scan, static checks và policy ngoại lệ.
5. **Sinh provenance/attestation**: gắn build workflow, source commit, artifact digest, builder identity, materials và thời điểm theo schema được hỗ trợ.
6. **Ký artifact**: ký đúng digest bằng key/trust identity được quản trị, không ký “tên tag” rồi coi tag mãi bất biến.
7. **Xác minh độc lập**: verifier kiểm tra chữ ký, issuer, identity, trust root, transparency log hoặc trust mechanism tương ứng và subject digest.
8. **Phê duyệt release**: ghi digest, scan status, exception risk, target environment và reviewer vào release record.
9. **Cập nhật desired state**: GitOps/Helm manifest pin digest, PR/diff/approval, canary hoặc progressive rollout.
10. **Admission/runtime gate**: kiểm tra image reference, registry policy và signature/attestation nếu công cụ hỗ trợ; từ chối hoặc cảnh báo theo rollout chính sách.
11. **Quan sát và đối chiếu**: theo dõi image thực đã pull, Pod readiness, registry errors và image digests trong cluster.
12. **Thu hồi/thay thế**: khi digest không còn được tin, chặn release mới, cập nhật manifest, rotate credentials/signing keys nếu cần và phối hợp rollback/patch.

```mermaid
flowchart TD
    PR["Protected source + PR approval"] --> BUILD["Build immutable artifact"]
    BUILD --> PUBLISH["Push registry, lấy digest"]
    PUBLISH --> SBOM["SBOM + CVE scan + policy"]
    SBOM --> ATTEST["Provenance/attestation + signature"]
    ATTEST --> VERIFY{"Verify identity, issuer,<br/>subject digest, policy"}
    VERIFY -->|"Không hợp lệ"| STOP["Không promote/deploy<br/>điều tra và ghi evidence"]
    VERIFY -->|"Hợp lệ"| GIT["Commit image@sha256 vào GitOps"]
    GIT --> ADMIT{"Admission / image policy"}
    ADMIT -->|"Deny"| STOP
    ADMIT -->|"Allow"| RUN["Pod pull/chạy + monitor"]
    RUN --> REFRESH["Rescan/patch/rotate/rollback"]
```

**Không khẳng định quy trình này tự động có sẵn trong mọi Kubernetes distribution.** CI, scanner, signer, policy engine và admission phải được cài/cấu hình theo nền tảng. Không áp admission deny cluster-wide ngay khi chưa kiểm thử các system workloads, init containers và registry mirrors.

## 6. Xác minh chữ ký: key-based và keyless khác nhau thế nào?

### 6.1 Chữ ký bảo đảm điều gì?

Chữ ký artifact thường giúp chứng minh:

- Có ai đó/identity phù hợp đã ký **subject digest cụ thể**.
- Nội dung/đối tượng được ký không bị thay đổi so với digest đã xác minh.
- Với keyless và mô hình tin cậy phù hợp, certificate có thể liên kết một **identity/workflow** với public key tạm thời của phiên ký.
- Bằng chứng có thể được kiểm tra lại theo policy, trust roots, certificate validity, transparency log và thời điểm ký.

**Chữ ký không tự chứng minh:** mã không có backdoor, SBOM đầy đủ, scanner không sai, base image không lỗi, môi trường build không bị chiếm hoặc image phù hợp production.

### 6.2 Key-based signing

Một cơ chế phổ biến ký artifact bằng private key do tổ chức quản lý. Verifier sử dụng public key/chain tin cậy.

```bash
# VÍ DỤ CLI minh họa: image phải là reference đã có digest thật.
# --key phải trỏ tới public key đã được quản trị/phê duyệt.
cosign verify \
  --key /trusted/keys/release-signing.pub \
  "registry.example.test/platform/web@sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST"
```

**Không chạy lệnh với placeholder rồi coi là một kiểm chứng thật.** Một kết quả verify thành công chứng minh phù hợp **public key được chỉ định**, nhưng ai quản lý public key, key rotation, key compromise và quyền ký mới là câu hỏi của trust policy.

Key có thể được giữ trong KMS/HSM/vault hoặc cơ chế ký được phê duyệt. Không lưu private signing key trong repository, image layer, Dockerfile hoặc biến CI không được bảo vệ.

### 6.3 Keyless signing và identity/issuer

Trong mô hình keyless với Sigstore/cosign tương thích, verifier nên kiểm tra **cả certificate identity và OIDC issuer** phù hợp với quy trình release:

```bash
# VÍ DỤ minh họa, phải thay bằng values do platform định nghĩa.
cosign verify \
  --certificate-identity="https://github.com/EXAMPLE_ORG/EXAMPLE_REPO/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer="https://token.actions.githubusercontent.com" \
  "registry.example.test/platform/web@sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST"
```

Chỉ định issuer/identity là điều kiện thiết yếu để tránh kết luận “bất kỳ ai có thể ký” đều đáng tin. Tổ chức cũng phải hiểu trust roots/Fulcio/Rekor hoặc cơ chế transparency log/fulfillment tương ứng, tùy phiên bản cosign và cách triển khai.

**Lưu ý biến thể:** Cú pháp cosign và cách xác minh transparency/bundle có thể thay đổi theo phiên bản công cụ và cấu hình registry. Luôn kiểm tra tài liệu CLI tương ứng và chính sách supply-chain hiện hành trước khi đưa vào CI.

### 6.4 Ba mức xác minh khác nhau

| Kiểm tra | Ví dụ | Kết luận hợp lý |
|---|---|---|
| **Digest match** | Registry trả manifest đúng `sha256:...`. | Artifact đúng bytes tham chiếu. |
| **Signature cryptographic verification** | Cosign verify theo public key hoặc keyless identity. | Artifact được ký theo trust settings kiểm tra; chưa đủ kết luận nội dung sạch. |
| **Attestation/policy verification** | Provenance builder/repo/revision + SBOM/vulnerability policy. | Artifact có bằng chứng phù hợp yêu cầu cấp phát và mức rủi ro được chấp nhận. |

Một lệnh verify chữ ký không thay toàn bộ policy engine. Ví dụ chữ ký hợp lệ nhưng source repository ngoài danh sách phê duyệt vẫn phải từ chối theo chính sách.

### 6.5 Provenance/attestation và câu chuyện “ai build?”

Provenance thường mô tả những yếu tố như:

- **subject**: artifact digest được xác nhận;
- **builder identity** và build workflow;
- **source repository/commit**;
- **materials/dependencies** được sử dụng (nếu schema có);
- **build invocation/environment** được mô tả theo cấp bảo đảm;
- **thời điểm phát hành** và định danh CI job;
- chữ ký/identity chứng minh nguồn phát hành attestation.

Các định dạng thường gặp là **in-toto attestations/SLSA provenance** và SBOM định dạng SPDX/CycloneDX. Tuy nhiên, cấu trúc payload khác nhau theo công cụ/schema/version: **không chỉ grep chuỗi source repo rồi coi là verified provenance**. Verifier phải kiểm tra chữ ký/subject/trust trước, sau đó policy mới giải thích nội dung attestation.

### 6.6 SBOM và vulnerability scan

SBOM (*Software Bill of Materials*) thường ghi danh sách dependency/OS packages và metadata liên quan, hỗ trợ:

- tìm package có CVE mới;
- truy vết image đang dùng thư viện/OS layer bị ảnh hưởng;
- kiểm soát license/dependency;
- lập kế hoạch rebuild khi base image cũ.

Nhưng:

1. SBOM có thể **không đầy đủ** hoặc bị khai báo sai.
2. Scanner có thể bỏ sót lỗ hổng, hoặc báo false positive.
3. CVE severity không tự đại diện khả năng khai thác trong workload thực.
4. CVE database cập nhật theo thời gian, nên scan image “sạch” hôm nay không bảo đảm tuần sau sạch.
5. SBOM được tải từ nguồn bất kỳ **không** có giá trị như một attestation đáng tin nếu chưa verify gắn với digest và signer.
6. Exception phải có owner, lý do, thời hạn, biện pháp giảm thiểu và kế hoạch xử lý.

**Quan trọng:** Không đòi “0 CVE ở mọi image” nếu điều đó khiến team che scan, dùng scanner sai hoặc không thể vá. Hãy áp chính sách theo severity/exploitability/asset exposure với risk acceptance được kiểm soát và evidence đúng artifact.

## 7. Kiểm soát ở Kubernetes: PodSpec, ServiceAccount và pull credentials

### 7.1 Image được khai báo ở nhiều vị trí

Đối tượng Pod có thể bao gồm:

- `spec.containers[].image`;
- `spec.initContainers[].image`;
- `spec.ephemeralContainers[].image` (nếu sử dụng ephemeral debug containers qua API/subresource phù hợp).

Với controller, các trường này nằm trong **Pod template**:

- Deployment/ReplicaSet/DaemonSet/StatefulSet: `spec.template.spec...`;
- Job: `spec.template.spec...`;
- CronJob: `spec.jobTemplate.spec.template.spec...`.

Một policy chỉ nhìn `Deployment.spec.template.spec.containers` có thể bỏ sót Pod được tạo trực tiếp, Job, initContainers hoặc ephemeralContainers. Một policy chỉ kiểm tra **Pod CREATE** có thể ngăn Pod không đạt yêu cầu được chạy, nhưng việc người dùng tạo **Deployment object** ban đầu có thể vẫn thành công rồi controller liên tục bị admission từ chối khi tạo Pod. Quy trình cần xem cả desired state ở Git và kết quả admission/runtime.

### 7.2 Manifest Deployment pin digest (có placeholder)

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: verified-web
  namespace: image-security-lab
  labels:
    app.kubernetes.io/name: verified-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: verified-web
  template:
    metadata:
      labels:
        app: verified-web
    spec:
      serviceAccountName: verified-web
      automountServiceAccountToken: false
      # Bỏ imagePullSecrets nếu cluster dùng credential provider
      # hoặc registry anonymous pull được đội platform phê duyệt.
      imagePullSecrets:
        - name: approved-registry-pull
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          # THAY bằng digest SHA-256 của image được phép chạy.
          image: registry.example.test/platform/web@sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 300m
              memory: 256Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: verified-web
  namespace: image-security-lab
automountServiceAccountToken: false
```

**Đây là manifest minh họa chưa triển khai được ngay.** Cần thay registry/repository/digest, xác nhận image thật chạy non-root, dùng cổng 8080 và có `/ready`; Secret `approved-registry-pull` phải được platform cấp **trong cùng namespace** hoặc bỏ `imagePullSecrets` nếu có phương thức pull khác. Không tạo Secret chứa credential giả rồi tưởng kubelet sẽ pull được.

**Điểm cần phân biệt:** `automountServiceAccountToken: false` giảm khả năng Pod nhận token Kubernetes API server, **không đồng nghĩa** kubelet không thể dùng `imagePullSecrets` để xác thực với registry. Hai credential phục vụ **hai mục tiêu khác nhau**.

### 7.3 `imagePullSecrets` là gì?

Kubelet cần đủ thông tin để pull image private registry. Cấu hình Pod:

```yaml
spec:
  imagePullSecrets:
    - name: approved-registry-pull
```

Secret thường mang loại `kubernetes.io/dockerconfigjson` được tạo/quản lý theo phương pháp bảo mật phù hợp. Nó phải nằm trong namespace của Pod, tồn tại và chứa registry credentials hợp lệ.

Có thể gắn pull secret ở ServiceAccount để các Pod dùng ServiceAccount đó được áp imagePullSecrets theo admission/defaulting phù hợp:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: approved-image-puller
  namespace: image-security-lab
imagePullSecrets:
  - name: approved-registry-pull
automountServiceAccountToken: false
```

**Không nên nhầm hai loại credential:**

| Thông tin xác thực | Dùng bởi | Mục đích |
|---|---|---|
| `imagePullSecrets` / kubelet credential provider | Kubelet/container runtime trong pull path | Xác thực với **container registry**. |
| Projected ServiceAccount token trong Pod | Ứng dụng nếu thực sự gọi Kubernetes API hoặc cơ chế federation | Xác thực với **Kubernetes API/đích audience phù hợp**. |
| CI registry push credential | CI runner/publisher | Push/tag/sign artifact vào repository được phép. |
| Signing key / keyless CI identity | Signer/attestor | Phát hành bằng chứng về digest, không phải quyền pull image. |

Gắn ServiceAccount có quyền `get secrets` cho container **không phải cách chuẩn để kubelet pull một image private**. Và pull secret không tự cấp ứng dụng quyền đọc Kubernetes Secrets API.

### 7.4 Bảo vệ pull credentials

- Ưu tiên **read-only pull permission** đúng registry/repository, tách khỏi quyền push/delete.
- Dùng token ngắn hạn hoặc credential provider tích hợp cloud/registry nếu hạ tầng hỗ trợ.
- Tránh chia một robot admin token cho toàn cluster; khoanh vùng theo namespace/node pool/workload khi có thể.
- Rotation credential có kế hoạch; cache trên node và token đang dùng có thể ảnh hưởng thời điểm phát hiện lỗi.
- Không đưa `.dockerconfigjson` vào Git, Helm values plaintext, ticket hoặc log.
- Base64 trong Kubernetes Secret **không phải encryption**, cần encryption-at-rest/KMS và RBAC phù hợp.
- Chỉ cấp quyền đọc Secret cho thành phần thực sự cần, không cho mọi Pod `list secrets` vì mục tiêu pull.
- Theo dõi `401/403` từ registry, pull failures và quyền push/pull trong audit hệ thống.
- Nếu dùng credential provider plugin trên node, bảo vệ cấu hình/kubelet/metadata service theo runbook của platform.

### 7.5 TLS và registry insecure

Khi pull từ registry, runtime cần đường kết nối mạng và chuỗi tin cậy TLS phù hợp. **Không** khuyến nghị sửa lỗi x509 bằng việc cấu hình insecure registry hoặc bỏ TLS verification toàn cluster chỉ để pull một image.

Thay vào đó kiểm tra:

1. Tên registry trong manifest và DNS có đúng không?
2. Certificate SAN/CA và trust của node/container runtime đã đúng chưa?
3. Proxy/firewall/mTLS/registry gateway có thay đổi đường TLS không?
4. Secret hoặc credential provider có hợp lệ không?
5. Registry có cho phép đọc **manifest digest cụ thể** và media type không?
6. Admission/policy có chặn image trước khi kubelet được pull không?

## 8. Chính sách admission: từ kiểm tra cú pháp đến xác minh chữ ký

Có nhiều cách thực thi policy, cần hiểu **thứ gì được chứng minh**.

### 8.1 Các tầng kiểm soát

| Tầng | Ví dụ | Giới hạn |
|---|---|---|
| CI lint / static scan | Kiểm tra manifest chỉ dùng registry và `@sha256`. | Không ngăn user bypass CI gọi thẳng Kubernetes API. |
| GitOps policy/review | PR chỉ promote digest đã scan/ký. | Live drift hoặc client có quyền apply trực tiếp có thể bypass nếu admission không bảo vệ. |
| ValidatingAdmissionPolicy (CEL) | Kiểm tra Pod image reference theo pattern/allowlist bằng dữ liệu API. | Không tự lấy/chứng thực cosign signature hoặc đọc registry qua mạng. |
| Gatekeeper/OPA/Kyverno policies | Kiểm soát registry, digest và (tùy engine/extension) xác minh image theo trust rules. | Cần cài, cấu hình, network/cache/trust roots; hành vi tùy phiên bản. |
| Image verification admission webhook | Truy vấn artifact/attestation, kiểm tra chữ ký và policy trước khi cho Pod. | Availability của webhook, TLS, timeout, fail-open/fail-closed, caching và race conditions cần thiết kế. |
| Kubelet/container runtime pull | Lấy manifest/blobs đã khai báo, kiểm tra checksum theo implementation. | Không mặc định chạy organizational supply-chain policy. |
| Runtime observability | ImageID, namespace/workload, behavior, CVE exposure. | Phát hiện/hậu kiểm không thay admission chặn trước khi chạy. |

**Không quảng cáo một regex kiểm tra `@sha256:` là “signature verification”.** Nó chỉ chứng minh format reference phù hợp. Cần policy engine/verifier thực để xác minh **cryptographic signature/provenance**.

### 8.2 Ví dụ chính sách CEL ở mức khái niệm

Với cluster hỗ trợ API phù hợp, ValidatingAdmissionPolicy có thể yêu cầu trường image của Pod dùng registry được duyệt và digest SHA-256:

```yaml
# VÍ DỤ ĐÀO TẠO — không áp cluster-wide nếu chưa review.
# Chỉ kiểm tra HÌNH THỨC tên image, KHÔNG verify chữ ký.
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: example-image-reference-policy
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: >-
        object.spec.containers.all(c,
          c.image.startsWith('registry.example.test/') &&
          c.image.matches('^.+@sha256:[0-9a-f]{64}$'))
        &&
        (!has(object.spec.initContainers) ||
          object.spec.initContainers.all(c,
            c.image.startsWith('registry.example.test/') &&
            c.image.matches('^.+@sha256:[0-9a-f]{64}$')))
        &&
        (!has(object.spec.ephemeralContainers) ||
          object.spec.ephemeralContainers.all(c,
            c.image.startsWith('registry.example.test/') &&
            c.image.matches('^.+@sha256:[0-9a-f]{64}$')))
      message: "Image reference must come from approved registry and include sha256 digest."
```

**Cảnh báo về giới hạn mẫu:**

- Policy chỉ minh họa **format/registry prefix** ở Pod. Nó không gọi registry, không kiểm tra chữ ký/attestation, không chứng minh digest tồn tại hay image không có CVE.
- Không áp tự do trên `kube-system` hoặc toàn cluster; Pod của hệ thống, init/debug containers và bootstrap có thể bị chặn. Binding/admission scope phải được thiết kế, kiểm thử và phê duyệt.
- Phải tạo **ValidatingAdmissionPolicyBinding** phù hợp thì policy mới có tác động lên request; `Warn/Audit/Deny` và `matchResources.namespaceSelector` cần được cân nhắc trước chuyển sang enforce.
- Một số policy engine/phiên bản CEL có giới hạn về cách xử lý optional fields, update/subresource và resource matching. Đọc schema của version thực, kiểm chứng bằng server dry-run trên **Pod hợp lệ và không hợp lệ trong namespace test** trước khi đưa vào production.
- Biểu thức là mẫu chặn image không đúng đường dẫn, không parse hoàn chỉnh mọi dạng registry DNS/canonical name/port. Trust policy production nên có parser chuẩn, allowlist chính xác và chống namespace tricks.
- Nếu Pod image được mutate bởi webhook sau khi một policy kiểm tra hoặc xảy ra các admission interactions khác, cần xét **thứ tự/mutation và trạng thái object cuối cùng** của platform; không coi một check đơn giản là tamper-proof.

Để tránh tự phá cluster, bài lab phía sau **không áp** policy mẫu này lên API server.

### 8.3 Signature verification bằng admission controller

Một policy xác minh chữ ký thật thường phải có khả năng:

1. Parse canonical image reference và xác định digest.
2. Tìm signature/attestation artifact tương ứng theo OCI mechanism/registry layout.
3. Verify cryptographic signature và trust root.
4. Đánh giá signer identity/OIDC issuer, repository/workflow/source branch.
5. Kiểm tra subject digest, provenance/SBOM/scan policy và exceptions.
6. Quyết định `Deny`, `Warn/Audit` hoặc cho phép theo môi trường.
7. Ghi lý do và bằng chứng đủ để kiểm toán, **không lộ secrets**.
8. Cache có thời hạn/phương án fallback khi registry/PKI/transparency log unavailable.

**Fail-open vs fail-closed:** nếu webhook không liên lạc được, fail-closed tăng tính bảo vệ khỏi image chưa kiểm chứng nhưng có thể chặn cả Pod được tạo trong sự cố; fail-open tăng tính khả dụng nhưng giảm enforcement. Quyết định phải dựa vào threat model, workloads hệ thống, SLO và điều kiện khôi phục, không đặt mặc định bừa bãi.

### 8.4 Không nhầm signature policy với Pod Security Admission

Pod Security Admission (*restricted/baseline/privileged*) kiểm soát các thuộc tính bảo mật Pod như privilege escalation, capabilities, host access, seccomp... Nó **không tự xác minh image signature hoặc registry provenance**.

Vì vậy một workload có `runAsNonRoot: true`, `readOnlyRootFilesystem: true` vẫn có thể pull image từ nguồn không đáng tin nếu thiếu lớp supply-chain control. Ngược lại, image có chữ ký hợp lệ vẫn có thể cần Pod Security, NetworkPolicy, RBAC và Secret protection.

## 9. Lab thực hành: xem metadata → kiểm chứng → triển khai image đã pin

> **Phạm vi:** chỉ trong cluster lab đã được cấp quyền; không gọi Docker CLI với quyền admin nếu không cần, không push/ghi đè tag production, không chạy scan tạo tải lớn lên registry công cộng, không tải credential vào ticket. **Không có sẵn digest/signature/trust root thật trong đề bài**, vì vậy manifest dùng placeholder và chỉ có thể apply sau khi người học thay bằng artifact **đã được nền tảng phê duyệt**. Nếu không có registry/tooling/credential được cấp, dừng sau các bước đọc và phân tích — không giả lập kết quả verify thành công.

### 9.1 Bước 1 — Đúng cluster, namespace và registry policy

Các lệnh chỉ đọc:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl get namespace image-security-lab
kubectl auth can-i create deployments.apps -n image-security-lab
kubectl auth can-i create serviceaccounts -n image-security-lab
kubectl auth can-i get pods -n image-security-lab
kubectl get nodes -L kubernetes.io/arch,kubernetes.io/os
```

Chỉ tạo namespace trên **cluster lab được phê duyệt** và khi namespace chưa có:

```bash
# LỆNH GHI trên cluster lab:
kubectl create namespace image-security-lab
```

Hãy xác nhận trước:

- registry và repository được phê duyệt;
- image phiên bản/commit nào sẽ được lab;
- image là một Pod mẫu tương thích securityContext, cổng, readiness;
- client có được dùng `crane`, `skopeo`, `cosign`/scanner tương ứng không;
- public key hoặc keyless identity/issuer nào được policy tin;
- ai chịu trách nhiệm registry pull secret hoặc credential provider;
- có được phép tạo deployment/pull image trong namespace này không.

**Không bắt đầu bằng cách lấy một image public ngẫu nhiên rồi gắn nhãn “trusted”.**

### 9.2 Bước 2 — Xác định digest thực từ registry

Giả sử đội platform đã cấp image tag của release ở registry được duyệt:

```bash
# VÍ DỤ: crane là CLI phụ, chỉ dùng nếu đã được cài/phê duyệt.
# Thay tag/repository bằng artifact thật đã được platform duyệt.
crane digest registry.example.test/platform/web:1.4.2
```

Kết quả thực thường có dạng:

```text
sha256:<64 hexadecimal characters>
```

**Lưu ý:** lệnh trên cho biết digest mà tag **đang trỏ tới** theo registry/credentials/platform được truy cập. Nó **không chứng minh** signer hay source. Nếu tag có thể mutable, sau này lệnh có thể trả digest khác. Ghi lại mốc thời gian, registry/repository/tag/digest cho release record và đối chiếu với artifact CI đã ký.

Công cụ thay thế nếu có sẵn (phải kiểm tra version/registry auth trước):

```bash
# Ví dụ chỉ đọc thông tin manifest raw qua skopeo:
skopeo inspect --raw docker://registry.example.test/platform/web:1.4.2

# Hoặc xem metadata đa kiến trúc qua docker buildx:
docker buildx imagetools inspect registry.example.test/platform/web:1.4.2
```

Không đăng payload manifest đầy đủ lên ticket công khai nếu có metadata nội bộ. Với private registry, ưu tiên credential helper/cloud identity được duyệt; không truyền password qua lệnh có thể lưu trong shell history.

### 9.3 Bước 3 — Đối chiếu platform và digest

Cần xác định digest thuộc:

- **image index/manifest list** đa kiến trúc, hay
- một **platform-specific manifest**.

Dùng công cụ đọc OCI metadata được phép và đối chiếu:

| Thông tin | Kiểm tra |
|---|---|
| `digest` | Có đúng 64 hex và cùng repository đã phê duyệt không? |
| Media type | Là OCI index/Docker manifest list hay image manifest? |
| `os/architecture` | Có phù hợp node pool `linux/amd64`, `linux/arm64`... không? |
| Labels/revision | Nếu có, chỉ là metadata; cần verify provenance độc lập. |
| Base/dependencies | Có SBOM/scan match artifact không? |
| Registry availability | Manifest/index/layers còn được phục vụ và được phép pull không? |

**Không lấy một digest từ `amd64` manifest rồi giả định có thể chạy trên `arm64`.** Có thể chọn index digest đã verify nếu policy cho phép và các platform được hỗ trợ.

### 9.4 Bước 4 — Kiểm tra signature và provenance

Chọn **một** trong các phương thức được nền tảng cấu hình, không dùng một public key bất kỳ tải từ URL không xác minh.

Ví dụ key-based:

```bash
cosign verify \
  --key /trusted/keys/release-signing.pub \
  "registry.example.test/platform/web@sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST"
```

Ví dụ keyless:

```bash
cosign verify \
  --certificate-identity="https://github.com/EXAMPLE_ORG/EXAMPLE_REPO/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer="https://token.actions.githubusercontent.com" \
  "registry.example.test/platform/web@sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST"
```

**Kết quả cần ghi:** success/fail, công cụ/version, trust policy reference, identity/issuer được kiểm tra, digest subject, thời điểm và link release CI. Không lưu output có thể chứa metadata nội bộ lên kênh công khai.

**Provenance và SBOM phải được xác minh riêng** nếu policy yêu cầu. Không kết luận “đã verify SLSA provenance” chỉ từ lệnh `cosign verify` chữ ký image. Có thể dùng công cụ verify attestation tương ứng phiên bản cosign và schema được tổ chức hỗ trợ; phải xác nhận attestation subject digest, ký đúng identity và nội dung policy, không tự suy bằng tên tệp `sbom.json`.

### 9.5 Bước 5 — Vulnerability scan theo chính sách

Nếu scanner được phê duyệt, có thể dùng image digest đã xác minh:

```bash
# Ví dụ với Trivy nếu platform đã cài và cho phép.
# Tùy chính sách, scanner có thể tải DB/image và tốn tài nguyên.
trivy image registry.example.test/platform/web@sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST
```

Đọc:

- scanner/version/DB timestamp;
- artifact digest và platform được scan;
- severity, exploitability và reachability/context;
- package/base layer bị ảnh hưởng;
- có fix version/mitigation hay không;
- exception đã được approver duyệt, TTL và ticket;
- SBOM/provenance correspondence.

**Không trích xuất token private registry để “chạy scan nhanh” trong máy không được tin.** Nếu cluster offline/air-gapped, cần quy trình đồng bộ dữ liệu CVE đã được duyệt và ghi nhận độ mới của DB.

### 9.6 Bước 6 — Tạo manifest Deployment và ServiceAccount đã pin

Lưu YAML từ mục 7.2 thành `verified-web.yaml` và thay **tất cả placeholder** theo artifact thực:

- `registry.example.test/platform/web` → registry/repository được duyệt;
- `REPLACE_WITH_VERIFIED_64_HEX_DIGEST` → digest thực từ registry, đã verify;
- `approved-registry-pull` → Secret có sẵn đúng namespace, hoặc bỏ imagePullSecrets khi dùng phương thức khác;
- `/ready` và port `8080` → endpoint/cổng app thật;
- securityContext và resource requests → cấu hình image thật có thể chạy.

Chỉ thực hiện khi release artifact đã có evidence đầy đủ và không gây chi phí ngoài ngân sách.

```bash
# Trước khi ghi lên API:
kubectl apply --dry-run=server -f verified-web.yaml
kubectl diff -f verified-web.yaml

# LỆNH GHI, chỉ ở cluster/namespace lab đã được phép.
kubectl apply -f verified-web.yaml
```

**Ghi chú bảo mật:** server dry-run kiểm tra schema/admission tại thời điểm đó, **không bảo đảm** registry sẽ pull được, runtime sẽ mount đúng hoặc chữ ký thực đã verify nếu cluster không có admission verifier.

### 9.7 Bước 7 — Xem Pod có chạy đúng image/digest hay không

```bash
kubectl get deployment verified-web -n image-security-lab
kubectl rollout status deployment/verified-web \
  -n image-security-lab --timeout=180s

kubectl get pods -n image-security-lab \
  -l app=verified-web -o wide
kubectl describe deployment verified-web -n image-security-lab
kubectl get events -n image-security-lab \
  --sort-by=.metadata.creationTimestamp
```

Chọn **một tên Pod thật** từ kết quả rồi đọc:

```bash
# Thay <real-pod-name> bằng Pod đã quan sát.
kubectl get pod <real-pod-name> -n image-security-lab \
  -o jsonpath='{.spec.containers[*].image}{"\n"}'

kubectl get pod <real-pod-name> -n image-security-lab \
  -o jsonpath='{.status.containerStatuses[*].imageID}{"\n"}'

kubectl describe pod <real-pod-name> -n image-security-lab
```

Ý nghĩa:

- `spec.containers[].image` là **desired image reference** (đã pin digest).
- `status.containerStatuses[].imageID` là **định danh do runtime báo** cho image thực tế; format khác theo runtime/driver và có thể là platform-specific manifest.
- Pod vẫn cần image pull, volume/network, liveness/readiness và app logic để đạt Ready.
- ImageID hữu ích khi điều tra drift, nhưng **không** chứng minh chữ ký/provenance đã verify. Cần đối chiếu với manifest/index và CI evidence.

**Không cung cấp ví dụ imageID giả rồi coi đó là kết quả lab.** Nếu image không tương thích architecture hoặc policy deny, ghi rõ failed validation và lý do.

### 9.8 Bước 8 — Dọn tài nguyên lab, không dọn registry

Nếu và chỉ nếu các tài nguyên là của lab:

```bash
# LỆNH GHI trong namespace lab:
kubectl delete deployment verified-web -n image-security-lab \
  --ignore-not-found
kubectl delete serviceaccount verified-web -n image-security-lab \
  --ignore-not-found
```

Không xóa Secret pull do platform cấp, registry repository, tags/digests, ClusterRole, admission policies hoặc namespace dùng chung. Nếu GitOps quản lý Deployment, dọn manifest nguồn trước để không bị controller tạo lại.

## 10. Chẩn đoán lỗi image: lỗi ở tầng nào?

Hình thức biểu hiện có thể giống nhau nhưng nguyên nhân khác nhau:

| Dấu hiệu | Tầng/nguyên nhân hay gặp | Bước kiểm tra |
|---|---|---|
| `InvalidImageName` | Reference sai cú pháp, placeholder chưa thay hoặc digest không đủ 64 hex. | PodSpec, admission message, image reference parser. |
| `ErrImagePull` / `ImagePullBackOff` | Registry không truy cập được, unauthorized, digest missing, DNS/TLS hoặc architecture. | `kubectl describe pod` Events; registry logs/credentials/network. |
| `pull access denied` / `401/403` registry | Secret/token pull thiếu, expired hoặc repository ACL sai. | imagePullSecrets, SA, registry auth scopes, credential provider. |
| `manifest unknown` / `not found` | Tag hoặc digest không tồn tại/đã bị xóa/không được mirror đúng. | Đối chiếu digest và retention trong registry. |
| `x509: certificate signed by unknown authority` | Node/runtime không tin CA registry hoặc endpoint TLS sai. | Trusted CA, SAN, proxy, DNS; không bật insecure registry. |
| `no matching manifest for ... platform` | Image không hỗ trợ OS/arch node. | OCI index platforms, node labels, image architecture. |
| Admission webhook/policy deny | Image nằm ngoài allowlist, không có digest, signature/provenance sai. | Admission reason, policy source, signer identity/issuer và artifact. |
| `cosign verify` thất bại | Chữ ký không có, key/issuer/identity sai, artifact mirror không giữ referrers, network/trust root lỗi. | Đúng digest, key/cert identity, registry artifact layout và verifier version. |
| Pod Running nhưng dùng tag khác kỳ vọng | Tag mutable, default pull policy/cache, rollout chưa xảy ra. | PodSpec vs imageID, ReplicaSet rollout, registry tag history. |
| Deployment healthy nhưng Pod image chưa cập nhật | Desired digest không đổi, rollout không kích hoạt, GitOps sync chậm hoặc Pod cũ. | Deployment template hash, rollout history, Pod creation times. |
| Scan thấy CVE mới | Scanner DB cập nhật, base/package risk đã phát sinh. | SBOM/image digest, risk triage, rebuild/rollout. |
| Signed image nhưng app vẫn nguy hiểm | Chữ ký chỉ chứng minh signer, không nội dung an toàn. | Provenance, scan, source/runner review, runtime controls. |
| Multi-arch digest khác imageID | Index vs per-platform manifest digest. | Xem OCI index/manifest con và node OS/arch. |
| Pod không đạt Ready sau pull | App/probes/resources/network/permissions khác image identity. | Container logs, events, readiness, securityContext, không “sửa” digest bừa. |

### 10.1 Runbook kiểm tra theo thứ tự

```bash
# 1. Cluster và workload:
kubectl config current-context
kubectl get deployment verified-web -n image-security-lab -o yaml
kubectl get pods -n image-security-lab -o wide

# 2. Chi tiết Pod, image pull và admission:
kubectl describe pod <real-pod-name> -n image-security-lab
kubectl get events -n image-security-lab \
  --sort-by=.metadata.creationTimestamp

# 3. Trường image mong muốn và runtime imageID:
kubectl get pod <real-pod-name> -n image-security-lab \
  -o jsonpath='{.spec.containers[*].image}{"\n"}'
kubectl get pod <real-pod-name> -n image-security-lab \
  -o jsonpath='{.status.containerStatuses[*].imageID}{"\n"}'

# 4. SA/pull credential references (KHÔNG đọc Secret payload):
kubectl get serviceaccount verified-web -n image-security-lab
kubectl get pod <real-pod-name> -n image-security-lab \
  -o jsonpath='{.spec.imagePullSecrets[*].name}{"\n"}'
```

Khi kubelet trả `ImagePullBackOff`, nguyên nhân cụ thể thường có trong **Events**, không thể suy từ nhãn trạng thái một mình. Nếu admission chặn Pod ngay khi tạo, **có thể không có Pod object** để describe; cần xem error từ `kubectl apply` hoặc Events trên ReplicaSet/Deployment controller.

### 10.2 Phân biệt lỗi admission và lỗi pull

**Lỗi admission:** Kubernetes API không chấp nhận tạo/sửa Pod do policy vi phạm. Image chưa nhất thiết tới bước kubelet pull. Ví dụ: policy yêu cầu digest, nhưng Pod khai báo tag.

**Lỗi pull:** Pod đã tồn tại và được scheduler đặt vào node, nhưng kubelet/runtime không lấy được image. Ví dụ: digest không còn trên registry hoặc credential hết hạn.

**Lỗi runtime/startup:** image đã được pull, container không chạy hoặc readiness fail vì entrypoint, architecture, securityContext, filesystem, network hoặc phụ thuộc ứng dụng. Đừng tự đổi image sang tag `latest` để chữa nếu không có release approval.

### 10.3 Registry credential và ImagePullBackOff

Khi registry private trả Unauthorized:

1. Xác định Pod dùng đúng namespace/ServiceAccount.
2. Kiểm tra `spec.imagePullSecrets` tham chiếu Secret thật hay cơ chế credential provider khác.
3. Kiểm tra Secret type và metadata **mà không in `.dockerconfigjson`**.
4. Kiểm tra credential chỉ có pull scope cần thiết và không hết hạn.
5. Kiểm tra repository name/registry host/port, CA và TLS.
6. Kiểm tra network từ node (không phải chỉ từ Pod), proxy/egress policy.
7. Kiểm tra image manifest digest vẫn tồn tại.
8. Sau sửa, dùng quy trình rollout/retry được phép; không xóa loạt Pod production để “ép pull”.

**Quan trọng:** Pull diễn ra ở kubelet/node nên **NetworkPolicy egress của Pod ứng dụng không nhất thiết là nơi chặn đường node→registry**. Điều tra đúng network path của cluster/node runtime.

### 10.4 Thế nào là “image thực đang chạy”?

Các trường có thể giúp:

| Đầu vào | Ý nghĩa |
|---|---|
| Deployment/Pod template `image` | Desired reference tại thời điểm template được tạo. |
| Pod `spec.containers[].image` | Reference kubelet được yêu cầu dùng. |
| Pod `status.containerStatuses[].imageID` | Runtime-reported identity của image container đang dùng khi có trạng thái. |
| Registry digest của tag | Manifest/index tag trỏ tới **tại thời điểm truy vấn**, có thể khác lúc Pod khởi chạy. |
| Artifact CI provenance | Bằng chứng build/subject digest, phải verify signature/attestation. |
| Admission audit | Chính sách đã quyết định gì khi Pod được tạo hoặc sửa, nếu có cấu hình log. |
| Runtime/cloud registry audit | Pull/push/delete của repository/digest, tùy provider. |

Nếu Pod imageID khác digest index, kiểm tra multi-platform hierarchy trước. Nếu PodSpec tag không đổi nhưng imageID khác giữa Pod cũ/mới, điều tra tag mutability và rollout/pull policy.

## 11. Canary, rollout, rollback và cập nhật lỗ hổng

### 11.1 Promote digest, không promote một tag đang trôi

Một chuỗi thay đổi có thể là:

```text
Source commit A
  -> build artifact digest D1
  -> scan/sign/attest D1
  -> staging chạy D1, smoke test PASS
  -> production PR đổi từ D0 sang D1
  -> canary / progressive rollout D1
  -> quan sát SLO + readiness + security signals
  -> giữ D1 hoặc rollback về D0 (nếu D0 còn được chấp nhận)
```

**Không cập nhật source of truth bằng tag rồi hy vọng lúc runtime tag vẫn trỏ D1.** Manifest nên chứa digest đã duyệt.

### 11.2 Rollback phải có artifact và policy tương thích

Khi sự cố ứng dụng xuất hiện:

- GitOps revert digest sang **D0** đã biết.
- Đảm bảo registry vẫn còn D0 và các layers tương ứng.
- Kiểm tra D0 vẫn đáp ứng policy: có thể một digest cũ vừa bị đánh dấu có CVE nghiêm trọng, không nên rollback mù.
- Xác minh manifests, PodSpec, imageID, readiness và traffic sau rollout.
- Không nhầm rollback image với rollback **database schema, PV data, external API hay Secrets**; nhiều thay đổi stateful cần recovery riêng.

**Pin digest giúp rollback có tính tái lập hơn**, nhưng không làm registry bất tử hoặc đảm bảo migration dữ liệu đảo ngược được.

### 11.3 Rebuild khi base image có CVE

Khi phát hiện CVE mới:

1. Liệt kê workload chạy digests liên quan qua release inventory/Pod imageID.
2. Đối chiếu SBOM và phạm vi package thật.
3. Đánh giá severity, exploitability, exposure và biện pháp tạm.
4. Cập nhật base/dependency; **build ra digest mới**.
5. Scan, ký và attest digest mới.
6. Canary/staging test; PR đổi digest trong GitOps.
7. Rollout theo kế hoạch; xác nhận workload không còn dùng digest cũ.
8. Retain/thu hồi artifact theo chính sách, lưu audit và exceptions.

**Không chỉnh nội dung bên dưới cùng digest SHA-256** để “vá nóng” image. Khi bytes thay đổi, digest phải thay. Đó là điều giúp kiểm toán biết phiên bản nào đã chạy.

### 11.4 Thu hồi image hoặc signing identity bị xâm phạm

Nếu nghi pipeline/signing key/registry bị chiếm:

- **Dừng promote mới** từ nguồn bị ảnh hưởng.
- Kiểm kê artifact digests và workloads đang chạy.
- Thu hồi/rotate key/token tại nguồn phát hành; kiểm tra trust roots/registry ACL.
- Cập nhật admission/image policy deny/revocation theo khả năng của engine.
- Rebuild/re-sign từ pipeline đáng tin được khôi phục, không chỉ ký lại artifact bị nghi ngờ.
- Rollout artifact thay thế sau review; lưu evidence và impact.
- Đánh giá traffic/data exposure vì Pod cũ có thể đã thực thi code độc hại.

**Lưu ý:** registry digest denylist/admission chặn **Pod mới**, nhưng không tự tắt các container **đang chạy**. Cần phối hợp incident response, rollout và workload isolation có kiểm soát.

## 12. Kiểm toán và bằng chứng của một image release

### 12.1 Bản ghi thay đổi không lộ bí mật

```yaml
# MẪU EVIDENCE — không phải cấu hình Kubernetes để apply.
changeId: CHG-IMAGE-EXAMPLE
environment: lab
clusterRef: training-cluster
namespace: image-security-lab
workloadRef: deployment/verified-web
image:
  registry: registry.example.test
  repository: platform/web
  tagAtBuildTime: "1.4.2"
  digest: "sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST"
  manifestKind: "OCI_INDEX_OR_IMAGE_MANIFEST"
  platformsReviewed:
    - linux/amd64
source:
  repositoryRef: "APPROVED_SOURCE_REPO_REFERENCE"
  commit: "APPROVED_SOURCE_COMMIT_ID"
build:
  workflowRef: "APPROVED_BUILD_WORKFLOW"
  provenanceRef: "VERIFIED_ATTESTATION_REFERENCE"
security:
  signerPolicyRef: "APPROVED_SIGNER_IDENTITY_AND_ISSUER"
  signatureVerified: "TO_BE_RECORDED_AFTER_REAL_VERIFY"
  sbomRef: "VERIFIED_SBOM_REFERENCE"
  vulnerabilityScanRef: "SCAN_RESULT_REFERENCE_AND_DB_TIMESTAMP"
  exceptionRef: "NONE_OR_APPROVED_EXCEPTION"
release:
  approvalRef: "APPROVAL_RECORD"
  gitCommitRef: "GITOPS_COMMIT"
  canaryResult: "ACTUAL_CANARY_RESULT"
  deployedImageIdRef: "RUNTIME_IMAGEID_EVIDENCE"
  rollbackDigest: "PREVIOUS_APPROVED_DIGEST"
  reviewerRef: "SECURITY_AND_PLATFORM_REVIEWER"
```

**Không ghi `signatureVerified: true` nếu chưa thực hiện verify thật.** Mẫu này chỉ mô tả các trường cần có. Nên lưu manifest/diff/CI job logs/scan summaries vào hệ thống evidence có RBAC/retention và liên kết bằng ID; không upload raw registry tokens, private keys hoặc application Secrets.

### 12.2 Evidence chứng minh gì?

| Bằng chứng | Chứng minh được | Không tự chứng minh |
|---|---|---|
| PR/commit chứa `image@sha256` | Desired state định danh artifact cụ thể. | Pod đã chạy thành công hay artifact đáng tin. |
| Registry manifest digest | Bytes manifest/index đúng reference. | Signer/source/scan an toàn. |
| Signature verification record | Artifact ký bởi key/identity theo trust policy được kiểm tra. | Image không có CVE/backdoor. |
| Verified provenance | Source/build workflow/materials theo attestation và policy. | Builder không thể bị compromise ngoài mức bảo đảm. |
| SBOM/scan report | Một góc nhìn dependency/CVE tại thời điểm scan. | Không có lỗ hổng chưa công bố hoặc runtime exploit. |
| Admission decision/audit | Policy đã allow/deny tại thời điểm request. | Mọi Pod đang chạy đã được kiểm tra theo policy mới. |
| Pod imageID/ready state | Runtime đã báo image identity và tình trạng khởi chạy. | Signature đã verify nếu không có evidence liên kết. |
| Release inventory/digest map | Workload/cluster nào dự kiến và thực tế dùng artifact. | Tất cả runtime data/process đã an toàn. |

### 12.3 Access review của các bên trong image pipeline

Bảo vệ image còn cần rà soát các danh tính có khả năng thay artifact:

- Ai có quyền push/delete/tag trong registry?
- Ai được sửa Dockerfile và pipeline workflow?
- Ai quản lý signing key/KMS hoặc OIDC identity của signer?
- Ai được tạo/sửa policy admission, override exceptions hoặc disable webhook?
- Ai có quyền tạo Pod/Deployment bằng kubectl ngoài GitOps?
- Ai được chỉnh Helm values/repo manifests production?
- Ai có quyền lấy imagePullSecrets và CI registry credentials?
- Ai phê duyệt ngoại lệ scan/CVE, exception hết hạn khi nào?

Nếu người dùng có quyền tắt policy hoặc đổi trust roots, việc chỉ xem quyền push vào registry là chưa đủ. Đây là điểm nối giữa **RBAC, workload security và supply-chain governance**.

## 13. Các bẫy phổ biến

### 13.1 “Pin digest là đã xác minh nguồn tin cậy”

Sai. Digest chỉ nói “nội dung không đổi so với hash”. Image bị ký bởi kẻ tấn công vẫn có digest. Cần trusted signer, provenance, scan và policy.

### 13.2 “Private registry là mặc định an toàn”

Không. Registry private có thể bị push bởi CI key lộ, credential quá rộng, base image độc hại hoặc account bị chiếm. Kiểm soát ACL, publish policy và signature/provenance.

### 13.3 “Tag semver bất biến theo chuẩn”

Không. Semver là quy ước đặt tên phiên bản; registry có thể cho phép overwrite tag `1.4.2`. Cần enforcement ở registry và/hoặc digest pin.

### 13.4 “imagePullPolicy: Always sẽ ngăn code lạ”

Không. Nó không kiểm tra chữ ký và còn có thể resolve tag bị thay. Với digest pin, `Always` không thay bản chất định danh nội dung.

### 13.5 “SHA-256 digest của index phải bằng imageID mọi node”

Không. Runtime có thể báo digest của manifest con được chọn theo architecture hoặc kiểu định danh khác. Đọc hierarchy OCI index/platform thay vì kết luận drift ngay.

### 13.6 “Cosign verify thành công nghĩa là có thể deploy”

Chưa đủ. Cần identity/issuer đúng, provenance/source đúng, scan policy, môi trường, approval, và khả năng vận hành an toàn.

### 13.7 “SBOM là một chứng chỉ an toàn”

Không. SBOM là danh sách thành phần có thể thiếu và cần đối chiếu digest/chữ ký; nó không tự đánh giá exploitability hay mọi rủi ro runtime.

### 13.8 “Chặn image chứa :latest sẽ đủ”

Chỉ chặn `:latest` vẫn cho phép một tag khác mutable. Muốn tính tái lập nên pin digest. Một policy nghiêm hơn phải xét init/ephemeral containers, Pod templates và admission bypass.

### 13.9 “Có ValidatingAdmissionPolicy thì tự verify Cosign”

Không. CEL policy thuần có thể kiểm tra chuỗi fields và dữ liệu API, **không tự thực hiện registry cryptographic verification**. Cần verifier/engine phù hợp.

### 13.10 “ImagePullSecrets là token của container để gọi Kubernetes API”

Không. Kubelet dùng pull credential để xác thực tới registry; Pod API token là credential khác và có thể tắt automount.

### 13.11 “ImagePullBackOff chắc là vì image bị đánh dấu không an toàn”

Không. Có thể lỗi DNS/TLS/registry ACL/digest không tồn tại/arch hoặc rate limit. Đọc Events và admission response.

### 13.12 “Rollback manifest là khôi phục dữ liệu ứng dụng”

Không. Image rollback không tự khôi phục PV/database schema/Secrets; cần quy trình migration/DR riêng.

### 13.13 “Policy deny digest sẽ giết Pod đang chạy”

Không. Admission thường kiểm tra **khi tạo/sửa request**. Pod đang chạy cần incident response và rollout/eviction có kiểm soát.

### 13.14 “Chạy image đã ký là không cần Pod Security/RBAC”

Không. Một image tin cậy vẫn cần giới hạn privilege, token mounts, network egress, filesystem, seccomp và runtime monitoring.

## 14. Tình huống vận hành

### Tình huống A — Tag bị ghi đè giữa hai lần rollout

Hai Pod cùng khai báo `registry.example.test/web:stable`, imageID khác nhau vì tag được push lại.

**Hỏi:** Có chứng minh được cả hai Pod chạy cùng release không?  
**Phân tích:** Chưa. Cần đối chiếu tag history/digests và chuyển desired state sang digest đã duyệt, có policy chống overwrite.

### Tình huống B — Image có digest hợp lệ nhưng không có chữ ký

CI có digest từ registry nhưng không tìm được signature artifact/identity phù hợp.

**Phân tích:** Digest không đủ chứng minh nguồn. Nếu policy yêu cầu chữ ký, không promote; xem publishing/signing step, artifact mirroring và trust root.

### Tình huống C — Signature hợp lệ, workflow không đúng

Image được ký bởi identity của repository thử nghiệm, không phải protected release workflow.

**Phân tích:** Signature cryptographic có thể hợp lệ nhưng **policy identity/issuer/source** không khớp. Từ chối theo trust policy; không hạ policy để chạy cho kịp deadline.

### Tình huống D — Tag được mirror sang private registry

Digest public và private khác nhau sau khi copy; chữ ký/attestation không xuất hiện ở registry đích.

**Phân tích:** Kiểm tra media type/manifest serialization, digest preservation, OCI referrers/signature copy semantics. Chỉ promote digest mới sau khi xác minh đúng quy trình và bảo toàn chứng cứ.

### Tình huống E — Image index signed, node arm64 gặp lỗi

Manifest index được ký và đã pin, nhưng image chỉ có linux/amd64.

**Phân tích:** Pin index không đảm bảo có manifest cho mọi architecture. Kiểm tra node labels và index platforms; build/sign multi-platform artifact phù hợp.

### Tình huống F — Pod bị ImagePullBackOff sau khi rotate registry token

Pipeline push thành công, nhưng node không pull được private image.

**Phân tích:** Push permission khác pull permission, SA imagePullSecrets/credential provider có thể vẫn dùng token cũ. Kiểm tra registry ACL, Secret reference/rotation và node→registry TLS; không gắn CI push secret trực tiếp vào Pod.

### Tình huống G — Chặn mọi image không có digest bằng policy toàn cluster

Sau khi bật enforce, một số system controllers không thể tạo Pod mới; cluster gặp sự cố.

**Phân tích:** Policy cần staged audit/warn/canary, ngoại lệ hệ thống được phê duyệt, xem init/ephemeral containers, schema và rollback plan. Không áp enforcement cluster-wide khi chưa hiểu blast radius.

### Tình huống H — Có CVE sau khi image đã ký

Image đã ký D1 và deploy một tuần trước, scanner DB mới ghi nhận CVE nghiêm trọng.

**Phân tích:** Ký không làm artifact miễn nhiễm CVE. Truy vết SBOM/digest, risk triage, rebuild digest mới, scan/sign và rollout, có evidence.

### Tình huống I — Admission cho phép nhưng Pod không Ready

Image có digest/signature hợp lệ; Pod `CrashLoopBackOff` vì image chạy non-root không viết được vào đường dẫn log.

**Phân tích:** Supply-chain verification và runtime security khác nhau. Kiểm tra securityContext, writeable volumes, app logs/readiness; không tắt toàn bộ policy nếu có cách sửa image/runtime đúng.

### Tình huống J — Lộ signing private key

Attacker có thể ký digest bất kỳ bằng key được trust, dù pipeline build gốc chưa bị chiếm.

**Phân tích:** Dừng promote, rotate/revoke key trong policy/CI/KMS, kiểm kê artifact bị ảnh hưởng, rebuild từ runner an toàn và hậu kiểm; signer trust cần quản trị vòng đời.

### Tình huống K — Digest bị xóa do registry retention

GitOps rollback từ D2 về D1 nhưng D1 bị retention cleanup, Pod mới không pull được.

**Phân tích:** Digest pin cải thiện tái lập nhưng không bảo đảm availability. Release retention/rollback artifact phải được quản lý với storage quota, có backup/mirror phù hợp.

### Tình huống L — User áp trực tiếp Pod bỏ qua GitOps

CI đã kiểm chứng image nhưng một người có quyền `create pods` triển khai từ registry không duyệt.

**Phân tích:** Gate chỉ ở CI có thể bị bypass. Cần admission enforcement và least-privilege RBAC, monitoring audit, không chỉ PR rules.

### Tình huống M — Pod chính pin digest, init container dùng :latest

Validating policy chỉ xét `containers[]` nên init container không được kiểm tra.

**Phân tích:** Kiểm soát tất cả image fields và Pod templates, cả `initContainers` và `ephemeralContainers`; test invalid manifests ở namespace lab.

### Tình huống N — Registry TLS lỗi, người trực bật insecure registry

Người trực bỏ TLS verification toàn node pool để kéo được image.

**Phân tích:** Cách này giảm integrity/authenticity của kết nối registry cho nhiều workload. Khôi phục xác minh TLS, sửa CA/SAN/DNS/proxy và kiểm tra có artifact giả từng được pull không.

### Tình huống O — Evidence chỉ chứa tag và số CVE

Một báo cáo nói “web:1.4.2, scan 0 Critical”, không ghi digest, scanner version hoặc thời điểm DB.

**Phân tích:** Không thể gắn kết quả với artifact nào nếu tag mutable. Ghi digest/index, platform, scan DB timestamp, signer identity, provenance, approval và runtime deployment evidence.

## 15. Checklist cho production

### 15.1 Trước khi chọn/publish image

1. Xác nhận registry/repository owner, ACL và TLS.
2. Chọn source repo/branch protected và base image theo chính sách.
3. Đảm bảo runner build có định danh và không chia sẻ key dài hạn.
4. Pin dependencies/base image hoặc có cơ chế update kiểm soát.
5. Scan secrets/dependencies/container image và sinh SBOM.
6. Đẩy artifact và ghi digest do registry trả.
7. Sinh provenance/attestation đúng schema và ký digest.
8. Xác minh chữ ký bằng trust root/identity/issuer được duyệt.
9. Đánh giá CVE/exception và đúng target environment.
10. Ghi release record, retention/rollback digests, reviewer.

### 15.2 Trước khi apply Deployment

1. Đọc đúng `kubectl config current-context` và namespace.
2. Review manifest/Helm values/GitOps diff có **digest thật**, không placeholder.
3. Kiểm tra tất cả images: app, init, ephemeral, sidecars, Jobs/CronJobs.
4. Kiểm tra image platforms so với node pools.
5. Xác nhận imagePullSecrets hoặc credential provider phù hợp, không dùng push/admin token.
6. Kiểm tra admission/policy engine hoạt động và có đường phục hồi.
7. Kiểm tra Pod Security, SA automount, RBAC, resources, probes và network policy.
8. Dry-run, staged rollout/canary, quan sát image pull/Pod Ready.
9. So PodSpec vs runtime imageID và evidence CI.
10. Có kế hoạch rollback digest/dữ liệu, capacity và retention.

### 15.3 Khi phát hiện CVE/compromise hoặc cần rollback

1. Xác định artifact digest/source/signing identity bị ảnh hưởng.
2. Liệt kê namespace/Pods/Deployments dùng digest đó.
3. Đánh giá lỗ hổng/khả năng khai thác và ưu tiên remediation.
4. Nếu compromise, containment registry/CI/key và kiểm tra audit.
5. Build lại từ nguồn đáng tin, digest mới, scan/sign/attest.
6. PR promote digest, canary/test, rollout theo SLO.
7. Xác minh Pod đang chạy digests mới và app Ready.
8. Thu hồi/quản lý bản cũ theo retention và rollback safety.
9. Cập nhật allow/deny policy, ngoại lệ, trust roots nếu cần.
10. Lưu bằng chứng, timeline, root cause và hành động phòng ngừa.

## 16. Câu hỏi tự kiểm tra

1. Image registry và image repository khác nhau như thế nào?
2. Tag và digest khác nhau ở tính ổn định/reference?
3. Digest SHA-256 của OCI manifest/index định danh điều gì?
4. Vì sao image có digest đúng chưa chắc có nguồn tin cậy?
5. Vì sao `:1.4.2` không mặc nhiên bất biến?
6. Immutable tag có thay thế signature/provenance không?
7. Ý nghĩa cú pháp `image@sha256:...` là gì?
8. Khi có cả tag và digest trên reference, thành phần nào quyết định nội dung?
9. OCI index khác image manifest đơn platform ở đâu?
10. Vì sao imageID runtime có thể khác digest index trong PodSpec?
11. `imagePullPolicy: Always` có tự verify signature không?
12. `IfNotPresent` có nghĩa image đang cache luôn được coi là đáng tin không?
13. Có cần explicit `imagePullPolicy` khi đổi image tag/digest trong Pod template không?
14. Một nguồn registry private có thể bị xâm phạm theo những cách nào?
15. Vì sao CI cần pin base image và bảo vệ runner?
16. Chữ ký key-based và keyless khác nhau ở trust root nào?
17. Trong keyless cosign verification, vì sao cần xác minh identity và issuer?
18. Chữ ký thành công có bảo đảm không có CVE không?
19. Attestation/provenance cần gắn với digest subject ra sao?
20. SBOM giúp ích gì khi có CVE mới?
21. SBOM có thay vulnerability scan không?
22. Vì sao cần ghi scanner version và DB timestamp?
23. Một CVE exception cần trường nào?
24. `imagePullSecrets` được sử dụng bởi thành phần nào?
25. Registry pull secret có phải Kubernetes API SA token không?
26. Có thể tắt `automountServiceAccountToken` mà vẫn pull registry private không?
27. Vì sao không dùng CI push credentials làm pull secret chung?
28. Khi x509 lỗi registry, có nên bật insecure registry không?
29. Vì sao Pod egress NetworkPolicy không nhất thiết quyết định đường kubelet pull?
30. Những trường image nào cần kiểm tra ngoài `containers[]`?
31. Pod Security Admission có tự verify image signature không?
32. ValidatingAdmissionPolicy CEL có thể tự truy cập registry để xác minh cosign không?
33. Vì sao một regex `@sha256` không đủ làm supply-chain verifier?
34. Một webhook fail-closed có rủi ro availability gì?
35. Khi admission deny Pod, `kubectl describe pod` có luôn tìm được Pod không?
36. `ImagePullBackOff` và admission deny khác nhau ở bước nào?
37. Vì sao một manifest đã pin digest vẫn có thể ImagePullBackOff?
38. Khi tag hiện trỏ digest mới, Pod cũ có tự đổi image không?
39. Khi rollout, nên so PodSpec với trường runtime nào?
40. Với multi-arch, tại sao cần biết architecture của node?
41. Digest pin có bảo đảm registry giữ artifact để rollback không?
42. Vì sao rollback image không tự rollback database schema?
43. Scan image đã ký một tuần trước có cần cập nhật không?
44. Một policy chặn digest có tự kill Pod đang chạy không?
45. CI-only verification có thể bị bypass thế nào?
46. Nếu GitOps reconcile sai image, cần sửa ở đâu?
47. Khi signing key lộ, việc chỉ ký lại image bằng chính key đó có đủ không?
48. Các bằng chứng tối thiểu của release an toàn là gì?
49. Vì sao không lưu `.dockerconfigjson` vào ticket?
50. Trong lab, những bước nào có thể làm chỉ đọc nếu không có quyền triển khai?

**Đáp án tóm tắt:** (1) Registry lưu/phục vụ artifacts; repository là namespace image. (2) Tag là alias có thể thay; digest tham chiếu bytes nội dung. (3) Manifest/index đã hash. (4) Hash không chứng minh ai build/ký hoặc nội dung sạch. (5) Registry có thể cho phép overwrite. (6) Không. (7) Pin manifest/index theo digest. (8) Digest. (9) Index liệt kê nhiều manifest theo platform. (10) Runtime có thể báo platform manifest digest hoặc định dạng khác. (11) Không. (12) Không. (13) Nên đặt rõ và kiểm tra PodSpec defaulting. (14) Lộ credential, compromised CI, quyền push rộng, base image độc hại. (15) Chống dependency/pipeline drift và injection. (16) Key-based dùng public key trust; keyless xác minh identity/cert/OIDC issuer và trust roots. (17) Để không chấp nhận signer không được duyệt. (18) Không. (19) Subject đúng digest được phát hành, verify chữ ký và policy. (20) Truy vết packages/images bị ảnh hưởng. (21) Không hoàn toàn. (22) Kết quả scan phụ thuộc DB/thời điểm. (23) Owner, risk, TTL, mitigation, approval. (24) Kubelet/pull path. (25) Không. (26) Có, nếu imagePullSecrets/credential provider hợp lệ. (27) Quyền push rộng và shared secret dễ lộ. (28) Không; sửa TLS/CA/SAN. (29) Pull từ node runtime trước khi Pod chạy. (30) initContainers/ephemeralContainers/Pod templates. (31) Không. (32) Không tự; cần verifier/engine hỗ trợ. (33) Chỉ kiểm tra cú pháp. (34) Chặn Pod mới khi webhook lỗi. (35) Không, object có thể bị reject. (36) Admission trước tạo Pod; pull sau scheduler/kubelet. (37) Digest bị xóa, không có quyền, TLS/network/architecture. (38) Không tự; Pod spec và lifecycle/rollout quyết định. (39) imageID và trạng thái container, xét index/platform. (40) Để bảo đảm index có manifest đúng OS/arch. (41) Không. (42) Dữ liệu/migration độc lập. (43) Có, CVE DB cập nhật. (44) Không. (45) User apply trực tiếp API nếu RBAC cho. (46) Source GitOps và policy, không chỉ live patch. (47) Không; phải rotate/revoke trust key và điều tra. (48) Digest, source/CI provenance, trusted signature identity/issuer, scan/SBOM, approval, deployed imageID, audit. (49) Chứa registry credentials nhạy cảm, base64 không mã hóa an toàn. (50) Context/API/PodSpec/imageID, registry metadata, signature verification và scan theo quyền/phê duyệt.

## Tài liệu tham khảo chính thức

- [Kubernetes: Images](https://kubernetes.io/docs/concepts/containers/images/) — image name, tag, digest, imagePullPolicy, image pull credential và multi-architecture.
- [Kubernetes: Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/) — imagePullSecrets và cấu hình Secret registry.
- [Kubernetes: Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — ServiceAccount imagePullSecrets và automount.
- [Kubernetes: Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — CEL admission, bindings, validation actions và phạm vi.
- [Kubernetes: Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — vị trí admission trong request và quản trị chính sách.
- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — runtime security posture, độc lập với image signature.
- [Kubernetes: Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — Pod events và các sự cố container runtime/image.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — image manifest, image index, descriptors, digest và platform metadata.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry push/pull, manifests và content addressing.
- [OCI Artifacts and Referrers](https://github.com/opencontainers/distribution-spec/blob/main/spec.md) — cơ chế registry phục vụ artifacts/referrers theo phiên bản.
- [Sigstore Cosign](https://docs.sigstore.dev/cosign/verifying/verify/) — xác minh chữ ký, identity/issuer, key/keyless theo mô hình Sigstore.
- [SLSA Framework](https://slsa.dev/spec/) — provenance, builder/source và chuỗi cung ứng phần mềm.
- [in-toto Attestation Framework](https://in-toto.io/) — attestations liên kết artifacts và bước build.
- [SPDX](https://spdx.dev/) và [CycloneDX](https://cyclonedx.org/) — định dạng SBOM phổ biến.
- [Kubernetes: RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) — quyền tối thiểu, giảm rủi ro bypass và bảo vệ credential.

## Kết luận

**Bảo vệ image cần đồng thời bảo vệ nguồn phát hành, định danh nội dung và quá trình kiểm chứng.** Registry/repository được duyệt và quyền push/pull tối thiểu giảm rủi ro nguồn; **digest SHA-256 pin trong PodSpec/GitOps** bảo đảm Kubernetes tham chiếu chính xác manifest/index thay vì phụ thuộc tag mutable; **signature, attestation/provenance và SBOM/vulnerability policy** mới giúp quyết định artifact có được tin và đủ điều kiện triển khai hay không. `imagePullPolicy: Always` không thay thế pin digest hoặc signature verification; CEL regex kiểm tra `@sha256` không tự verify chữ ký; Pod Security/NetworkPolicy/RBAC vẫn là lớp riêng. Khi triển khai, phải kiểm tra cả image của app/init/ephemeral containers, credential pull riêng với Kubernetes API token, multi-architecture, admission/registry events và runtime imageID. **Canary, rollback về digest đã biết, rescan CVE, rotation signing/pull credentials, GitOps và evidence release** tạo chu trình vận hành có thể giải trình. Không tuyên bố một image “an toàn tuyệt đối” chỉ vì có hash hoặc chữ ký: cần chính sách nguồn tin cậy, xác minh thực tế và phản ứng sự cố liên tục để giữ workload Kubernetes bám sát trạng thái mong muốn một cách an toàn.
