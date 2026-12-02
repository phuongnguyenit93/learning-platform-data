# Kiểm tra nguồn image, phiên bản, lỗ hổng và tính toàn vẹn

Container image là artifact được triển khai lên node và trở thành nền tảng thực thi của workload. Một image có thể chứa ứng dụng, thư viện, package hệ điều hành, script khởi động và công cụ phụ trợ. Nếu image đến từ nguồn không đáng tin cậy, chứa lỗ hổng nghiêm trọng hoặc bị thay đổi ngoài quy trình phát hành, mọi Pod sử dụng image đó đều có thể chịu rủi ro.

Kiểm tra image an toàn cần trả lời bốn câu hỏi: **image được tạo từ đâu**, **đang triển khai đúng phiên bản nào**, **bên trong có thành phần dễ bị khai thác không**, và **artifact có còn nguyên vẹn, đúng nguồn đã được phê duyệt không**. Không một bước scan đơn lẻ nào trả lời được tất cả. Cần kết hợp quản lý registry, định danh bằng digest, provenance, SBOM, quét lỗ hổng, chữ ký số, policy lúc triển khai và theo dõi liên tục sau khi chạy.

## Chuỗi cung ứng của một container image

Image đi qua nhiều thành phần trước khi container khởi động:

1. Source code, dependency và Dockerfile được lấy từ repository.
2. CI runner hoặc builder tải base image và dependency.
3. Build tạo các layer, image manifest và metadata.
4. Image được đẩy lên registry và có thể được scan, ký, gắn SBOM hoặc provenance.
5. Manifest Kubernetes tham chiếu image tag hoặc digest.
6. Kubelet/container runtime trên node xác thực registry, tải image và khởi chạy container.
7. Image tiếp tục tồn tại trong cache node, registry mirror và artifact store theo chính sách lưu giữ.

```mermaid
flowchart LR
    A[Source và dependency] --> B[CI builder]
    B --> C[Container image]
    C --> D[SBOM và vulnerability scan]
    D --> E[Provenance và chữ ký]
    E --> F[Approved registry]
    F --> G[Deployment tham chiếu digest]
    G --> H[Admission policy xác minh]
    H --> I[Kubelet và container runtime]
    I --> J[Workload chạy trên node]
    F --> K[Rescan và audit liên tục]
    J --> K
```

Mỗi bước có thể trở thành điểm tấn công: dependency bị chiếm quyền, base image bị thay thế, CI runner bị xâm nhập, token registry bị lộ, tag bị ghi đè hoặc policy xác minh bị cấu hình sai. Vì vậy, bảo vệ image là một quy trình supply chain từ build đến runtime, không chỉ là kiểm tra CVE trước khi push.

## Phân biệt registry, repository, tag và digest

Một image reference thường có dạng:

```text
registry.example.com/team/catalog-api:2.4.1
```

- **Registry:** nơi lưu trữ và phân phối image, ví dụ registry riêng của tổ chức hoặc registry của nhà cung cấp cloud.
- **Repository:** nhóm image theo ứng dụng hoặc dự án, ví dụ `team/catalog-api`.
- **Tag:** nhãn dễ đọc như `2.4.1`, `release-2026-12` hoặc `latest`.
- **Digest:** định danh nội dung bằng hash, thường có dạng `sha256:<hex>`, trỏ đến manifest hoặc image index cụ thể.

Tag là tên tham chiếu có thể được di chuyển sang nội dung khác. Digest định danh nội dung cụ thể; nếu nội dung manifest thay đổi thì digest cũng thay đổi. Vì vậy, hai manifest có cùng tag tại hai thời điểm không nhất thiết là cùng một image.

Ví dụ một tag được gắn với digest:

```text
registry.example.com/team/catalog-api:2.4.1
  -> sha256:8a4f...d21c
```

Nếu registry cho phép ghi đè tag, người có quyền push có thể gắn `2.4.1` sang digest khác. Một Pod mới dùng tag đó có thể nhận nội dung khác với Pod đã chạy trước đó. Điều này làm khó việc tái lập môi trường, điều tra sự cố và rollback.

### Pin image bằng digest

Trong môi trường production, nên triển khai bằng digest đã được kiểm tra và phê duyệt:

```yaml
containers:
  - name: api
    image: registry.example.com/team/catalog-api@sha256:8a4f0123456789abcdef0123456789abcdef0123456789abcdef0123456789d21c
    imagePullPolicy: IfNotPresent
```

Digest trong ví dụ là giá trị minh họa. Pipeline cần ghi nhận digest thật sau khi push và truyền chính digest đó sang manifest hoặc deployment artifact. Không tự tính digest từ tag bằng cách đoán; lấy digest do registry/build tool trả về.

Pin digest giúp đảm bảo các Pod tham chiếu cùng một nội dung image, nhưng không chứng minh image an toàn. Một image độc hại hoặc có lỗ hổng vẫn có digest ổn định. Cần xác minh chữ ký, provenance và kết quả scan cho đúng digest được triển khai.

### Tag bất biến và quy tắc đặt phiên bản

Tag theo semantic version như `2.4.1` giúp con người nhận diện release. Tag theo commit hoặc build number giúp truy vết pipeline. Tổ chức nên bật immutable tag hoặc policy cấm ghi đè tag release nếu registry hỗ trợ.

Không nên dùng `latest` cho production vì tag này không mô tả một phiên bản cụ thể và dễ thay đổi. Có thể dùng tag thân thiện cho môi trường thử nghiệm, nhưng artifact cuối cùng nên được khóa bằng digest.

## Hiểu `imagePullPolicy` trong Kubernetes

`imagePullPolicy` quyết định kubelet yêu cầu container runtime kiểm tra/tải image như thế nào:

| Giá trị | Hành vi |
|---|---|
| `Always` | Mỗi lần container được khởi chạy, runtime liên hệ registry để phân giải tham chiếu image; nếu nội dung tương ứng đã có cache, các layer đã tồn tại có thể được tái sử dụng. |
| `IfNotPresent` | Chỉ pull khi image chưa có trên node. |
| `Never` | Không pull; image phải có sẵn trên node, nếu không container không khởi chạy được. |

Kubernetes mặc định giá trị khi trường bị bỏ qua: tag `:latest` hoặc không chỉ định tag thường dẫn đến `Always`; tag khác `latest` thường dẫn đến `IfNotPresent`; tham chiếu bằng digest thường dẫn đến `IfNotPresent`. Giá trị mặc định được xác định khi object được tạo và không tự thay đổi chỉ vì sau đó image reference được chỉnh sửa. Nếu muốn hành vi khác, hãy khai báo rõ `imagePullPolicy`.

`Always` không phải cơ chế xác minh chữ ký hoặc tính an toàn. Nó yêu cầu phân giải image reference từ registry mỗi lần khởi chạy; nếu tag đã bị ghi đè, Pod mới vẫn có thể nhận image mới ngoài ý muốn. Digest cố định và xác minh trust là biện pháp quan trọng hơn để đảm bảo đúng artifact.

## Chọn nguồn image đáng tin cậy

Nên giới hạn workload production vào registry và repository đã được phê duyệt. Nguồn image có thể gồm:

- Registry nội bộ do tổ chức quản lý.
- Registry riêng của cloud provider với IAM/workload identity.
- Registry công cộng nhưng chỉ cho phép namespace/repository và phiên bản đã được kiểm duyệt.
- Mirror nội bộ đồng bộ image đã được xác minh từ upstream.

Các kiểm soát nên có:

- TLS hợp lệ khi client kết nối registry; không tắt xác minh certificate để khắc phục lỗi tạm thời.
- Quyền push giới hạn cho pipeline và maintainer được ủy quyền.
- Quyền pull chỉ cấp cho node/workload cần thiết.
- Tách quyền publish release khỏi quyền sửa manifest production.
- Immutable tag hoặc quy trình khóa tag release.
- Audit log cho thao tác push, delete, đổi quyền và tạo token.
- Retention đủ dài cho điều tra và rollback; có chính sách quarantine image bị thu hồi.
- Kiểm soát image nguồn ngoài và quy trình cập nhật mirror.

Không dùng credential registry cá nhân hoặc quyền admin rộng cho mọi node. Với Kubernetes, `imagePullSecrets` tham chiếu Secret cùng namespace với Pod; có thể gắn vào ServiceAccount để các Pod sử dụng mặc định theo cấu hình. Credential phải có quyền pull tối thiểu, được xoay vòng và không xuất ra log.

Ví dụ tham chiếu pull secret:

```yaml
spec:
  imagePullSecrets:
    - name: registry-readonly
  containers:
    - name: api
      image: registry.example.com/team/catalog-api@sha256:8a4f0123456789abcdef0123456789abcdef0123456789abcdef0123456789d21c
```

`imagePullSecrets` giải quyết xác thực khi pull; nó không xác minh publisher hoặc chữ ký của image. Với cloud registry hỗ trợ node identity, có thể dùng cơ chế xác thực của nền tảng để tránh lưu credential tĩnh trong namespace.

## Provenance: xác minh image được tạo như thế nào

Provenance là thông tin mô tả nguồn gốc và quá trình tạo artifact. Một attestation provenance tốt có thể ghi nhận:

- Repository và revision/commit nguồn.
- Builder hoặc CI workflow đã tạo image.
- Thời điểm và tham số build quan trọng.
- Base image và dependency/materials được sử dụng.
- Kết quả build và artifact digest đầu ra.
- Danh tính workflow hoặc builder đã ký attestation.

Provenance giúp trả lời “image này được tạo từ source nào, bởi pipeline nào và với những đầu vào nào?”. Nó hỗ trợ phát hiện image được build từ fork không tin cậy, pipeline ngoài tổ chức hoặc revision chưa được review.

Provenance chỉ có giá trị khi người nhận xác minh được chữ ký và trust policy của builder. Một file JSON tự khai báo `source=main` không chứng minh điều đó nếu không có attestation được ký bởi danh tính builder đáng tin cậy. Cần kiểm tra issuer, workflow identity, repository, branch, commit và digest được ràng buộc.

### Phân biệt provenance và SBOM

| Artifact | Trả lời câu hỏi | Nội dung chính |
|---|---|---|
| Provenance | Image được tạo từ đâu và bằng quy trình nào? | Source, builder, workflow, materials, tham số build và output digest. |
| SBOM | Image chứa những thành phần phần mềm nào? | Package, thư viện, phiên bản, quan hệ dependency và thông tin định danh. |
| Vulnerability report | Thành phần nào có lỗ hổng đã biết? | CVE/advisory, phiên bản bị ảnh hưởng, mức độ và trạng thái phát hiện. |
| Signature | Ai hoặc quy trình nào xác nhận artifact này? | Chữ ký gắn với digest và danh tính/key dùng để ký. |

Các artifact bổ sung cho nhau. SBOM không chứng minh image được build an toàn; provenance không liệt kê đầy đủ CVE; chữ ký không chứng minh image không có lỗ hổng.

## SBOM: lập danh mục thành phần bên trong image

Software Bill of Materials (SBOM) là danh mục thành phần phần mềm trong một artifact. Hai định dạng phổ biến là SPDX và CycloneDX. SBOM có thể ghi package name, version, supplier, checksum, quan hệ dependency, license và thông tin định danh như Package URL (purl) hoặc CPE.

SBOM giúp:

- Tìm image nào chứa thư viện hoặc package đang bị ảnh hưởng bởi CVE mới.
- Truy vết dependency trực tiếp và dependency bắc cầu.
- Đánh giá ảnh hưởng khi một package bị thu hồi hoặc có advisory mới.
- Hỗ trợ license review và inventory phần mềm.
- So sánh thành phần giữa hai phiên bản image.

Ví dụ tạo SBOM bằng Syft:

```bash
syft registry.example.com/team/catalog-api@sha256:8a4f0123456789abcdef0123456789abcdef0123456789abcdef0123456789d21c \
  -o spdx-json=sbom.spdx.json
```

SBOM cần gắn với đúng digest của image. Nếu tạo SBOM từ tag có thể bị ghi đè, danh mục có thể không còn khớp với artifact được triển khai. Cần lưu SBOM cùng release metadata hoặc phát hành dưới dạng attestation được ký.

SBOM không tuyệt đối đầy đủ. Package manager, file binary tĩnh, dependency được tải lúc runtime hoặc phần mềm được copy thủ công có thể không được nhận diện. Hãy dùng công cụ phù hợp với loại image và xem SBOM là inventory có độ bao phủ được đo lường, không phải bằng chứng rằng mọi thành phần đã được liệt kê.

## Quét lỗ hổng trong image

Image có thể chứa lỗ hổng ở nhiều lớp:

- Package hệ điều hành như OpenSSL, glibc, curl hoặc busybox.
- Thư viện ngôn ngữ như npm, Maven, pip, Go modules hoặc NuGet.
- Runtime và framework.
- Binary được copy vào image mà không qua package manager.
- Công cụ build hoặc debug vô tình được giữ trong final image.
- Base image đã cũ hoặc không còn được nhà cung cấp hỗ trợ.

Nên scan ở nhiều thời điểm:

1. Khi dependency được thêm hoặc cập nhật trong source.
2. Sau khi build image, trước khi push hoặc trước khi promotion.
3. Khi image được đưa vào registry, để tạo kết quả scan gắn với digest.
4. Định kỳ quét lại image đang được triển khai vì vulnerability database và advisory thay đổi.
5. Khi có CVE mới ảnh hưởng đến package phổ biến, truy vấn SBOM để xác định workload liên quan.

Ví dụ quét image bằng Trivy:

```bash
trivy image \
  --scanners vuln \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  registry.example.com/team/catalog-api@sha256:8a4f0123456789abcdef0123456789abcdef0123456789abcdef0123456789d21c
```

Ví dụ đặt pipeline thất bại nếu phát hiện lỗ hổng ở ngưỡng HIGH hoặc CRITICAL. Trong thực tế, cần pin phiên bản scanner, cập nhật vulnerability database, lưu kết quả theo digest và có cơ chế xử lý ngoại lệ có thời hạn. Không nên bỏ qua toàn bộ scan khi gặp false positive.

### Diễn giải kết quả CVE

Không nên chỉ nhìn số lượng CVE hoặc một điểm CVSS để quyết định có phát hành hay không. Cần xem:

- Package và phiên bản thực tế trong image.
- Phiên bản bị ảnh hưởng và phiên bản đã vá theo advisory.
- CVSS severity và vector khai thác.
- Có exploit công khai hoặc đang bị khai thác ngoài thực tế không.
- Thành phần có được nạp hoặc gọi trong luồng chạy thực tế không.
- Workload có phơi ra Internet, xử lý dữ liệu nhạy cảm hoặc chạy với quyền cao không.
- Có biện pháp giảm thiểu tạm thời như tắt tính năng, chặn route hoặc giới hạn network không.

Một CVE có severity cao trong package không được sử dụng vẫn cần được ghi nhận và đánh giá, nhưng mức ưu tiên xử lý có thể khác với lỗ hổng có exploit đang được khai thác trên đường đi public. Ngược lại, “không thấy package được gọi” không tự động chứng minh an toàn nếu chưa có bằng chứng reachability và cấu hình runtime.

### VEX và ngoại lệ có kiểm soát

Vulnerability Exploitability eXchange (VEX) cho phép nhà cung cấp hoặc đội sản phẩm mô tả trạng thái khai thác của một lỗ hổng trong một sản phẩm cụ thể, ví dụ affected, not affected, fixed hoặc under investigation theo định dạng hỗ trợ. VEX giúp bổ sung ngữ cảnh cho scanner, nhưng phải có bằng chứng, phạm vi artifact và người chịu trách nhiệm.

Nếu chưa thể vá ngay, ngoại lệ nên ghi:

- Image digest và package/CVE cụ thể.
- Lý do chưa thể nâng cấp.
- Phạm vi workload và mức phơi nhiễm.
- Biện pháp giảm thiểu đang áp dụng.
- Owner chấp nhận rủi ro và người phê duyệt.
- Ngày hết hạn và điều kiện xem xét lại.

Không tạo ngoại lệ chung kiểu “bỏ qua mọi CVE của package X”. Khi base image hoặc dependency có bản vá, cần rebuild image, scan lại và phát hành digest mới.

## Chữ ký số xác nhận tính toàn vẹn và nguồn phát hành

Image signature ràng buộc một chữ ký mật mã với digest của artifact. Khi triển khai, verifier kiểm tra chữ ký bằng public key hoặc trust identity được cấu hình. Nếu nội dung image thay đổi, digest thay đổi và chữ ký cũ không còn xác nhận artifact mới.

Hai mô hình thường gặp:

- **Key-based signing:** pipeline dùng private key được bảo vệ để ký; verifier dùng public key tương ứng. Private key cần lưu trong KMS/HSM hoặc secret store có kiểm soát, không đặt trong repository hay image.
- **Keyless signing:** pipeline dùng danh tính OIDC ngắn hạn; chứng thư ký được ràng buộc với danh tính workflow và có thể được ghi nhận trong transparency log. Verifier phải kiểm tra đúng certificate identity và OIDC issuer theo policy.

Ví dụ ký image bằng Cosign với key:

```bash
cosign sign --key cosign.key \
  registry.example.com/team/catalog-api@sha256:8a4f0123456789abcdef0123456789abcdef0123456789abcdef0123456789d21c
```

Xác minh chữ ký:

```bash
cosign verify --key cosign.pub \
  registry.example.com/team/catalog-api@sha256:8a4f0123456789abcdef0123456789abcdef0123456789abcdef0123456789d21c
```

Key trong ví dụ chỉ minh họa. Quy trình thực tế cần quản lý private key, rotation, quyền ký và backup trust material. Không dùng cùng một key không giới hạn cho mọi repository hoặc mọi môi trường nếu cần phân tách trust boundary.

Với keyless signing, verifier cần ràng buộc danh tính cụ thể, ví dụ repository và workflow identity được tổ chức cho phép. Chỉ xác minh rằng “chữ ký hợp lệ” mà không kiểm tra ai ký có thể chấp nhận image từ pipeline không đáng tin cậy.

Chữ ký chứng minh artifact được ký bởi danh tính/key tương ứng và nội dung khớp digest. Nó không tự chứng minh source code lành tính, pipeline không bị xâm nhập hay image không có CVE. Cần kết hợp signature với provenance, policy builder và scan.

## Xác minh provenance và attestation

Attestation là tuyên bố có cấu trúc được ký và gắn với artifact digest. Ngoài provenance, có thể có SBOM attestation hoặc kết quả kiểm tra theo policy. Verifier cần kiểm tra:

- Attestation gắn với đúng digest đang triển khai.
- Chữ ký và trust root hợp lệ.
- Danh tính builder/issuer thuộc danh sách tin cậy.
- Repository, commit, branch và workflow đúng nguồn được phép.
- Build parameters và materials phù hợp policy.
- Loại attestation và schema được chấp nhận.
- Thời gian, transparency evidence và trạng thái thu hồi theo chính sách.

Ví dụ lệnh xác minh attestation provenance bằng Cosign với public key:

```bash
cosign verify-attestation \
  --key cosign.pub \
  --type slsaprovenance \
  registry.example.com/team/catalog-api@sha256:8a4f0123456789abcdef0123456789abcdef0123456789abcdef0123456789d21c
```

Tên predicate type và cấu trúc predicate phải khớp định dạng pipeline đã phát hành. Sau khi xác minh chữ ký, vẫn cần đọc và đánh giá các trường trong provenance; một attestation có chữ ký hợp lệ nhưng builder không nằm trong trust policy thì không được chấp nhận.

## Chính sách admission: chặn image không đạt yêu cầu trước khi chạy

Kubernetes không tự động xác minh chữ ký image hoặc scan CVE khi tạo Pod. Admission controller có thể bổ sung bước kiểm tra trước khi API server chấp nhận workload. Các công cụ policy như Kyverno, Sigstore Policy Controller hoặc giải pháp admission của nền tảng có thể kiểm tra registry, digest, chữ ký, attestation và điều kiện khác tùy cấu hình.

Một policy production thường cần quy định:

- Chỉ cho phép registry/repository được phê duyệt.
- Không cho dùng tag mutable hoặc `latest` trong namespace production.
- Yêu cầu image được pin bằng digest.
- Yêu cầu chữ ký hợp lệ từ builder identity được phép.
- Yêu cầu provenance chỉ ra repository/branch/workflow đã duyệt.
- Có SBOM và kết quả scan còn hiệu lực theo ngưỡng severity.
- Chặn image đã bị thu hồi hoặc nằm trong danh sách deny.
- Quy định exception có thời hạn và audit.

Luồng kiểm tra khái quát:

```mermaid
flowchart TD
    A[Pod hoặc workload được submit] --> B[Admission controller]
    B --> C{Registry và digest hợp lệ?}
    C -->|Không| X[Reject request]
    C -->|Có| D[Verify signature]
    D --> E{Signer nằm trong trust policy?}
    E -->|Không| X
    E -->|Có| F[Verify provenance và attestation]
    F --> G{Source/builder đúng policy?}
    G -->|Không| X
    G -->|Có| H[Kiểm tra scan/SBOM và exception]
    H --> I{Đạt policy?}
    I -->|Không| X
    I -->|Có| J[Cho phép API object]
    J --> K[Kubelet pull và chạy image]
```

Admission policy cần áp dụng cho mọi đường tạo Pod, gồm Pod trực tiếp và Pod được tạo bởi Deployment, StatefulSet, Job hoặc controller khác. Cần kiểm thử policy trên môi trường staging, theo dõi audit mode trước khi enforce và bảo đảm policy engine không trở thành điểm lỗi khiến mọi deployment bị chặn ngoài dự kiến.

Không nên chỉ kiểm tra Deployment object nếu policy engine không kiểm tra Pod template hoặc Pod được tạo gián tiếp. Cần xác minh cách công cụ mở rộng admission request và xử lý image references trong từng loại resource.

## Kiểm tra image đang thực sự chạy trên cluster

Manifest cho biết image được yêu cầu; trạng thái Pod và container runtime cho biết image đã được kéo và chạy. Để đối chiếu:

```bash
# Xem image được khai báo trong Pod spec
kubectl get pods -n production \
  -l app=catalog-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .spec.containers[*]}{.image}{" "}{end}{"\n"}{end}'

# Xem image và imageID mà runtime báo cáo
kubectl get pods -n production \
  -l app=catalog-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.image}{"\t"}{.imageID}{" "}{end}{"\n"}{end}'

# Xem trạng thái và event pull image
kubectl describe pod <pod-name> -n production
```

`spec.containers[].image` là reference được khai báo; `status.containerStatuses[].imageID` là định danh image do runtime báo cáo. Cách biểu diễn imageID có thể khác theo container runtime và registry. Khi điều tra, đối chiếu digest đã phê duyệt với digest thực tế, không chỉ so sánh tag.

Với image multi-architecture, một OCI image index có thể trỏ đến manifest riêng cho `linux/amd64`, `linux/arm64` hoặc nền tảng khác. Cùng một index digest có thể dẫn đến manifest nền tảng khác nhau theo node architecture. Cần bảo đảm mọi manifest con đều được build, scan và ký theo policy; kiểm tra cách công cụ ký/xác minh xử lý index và platform-specific manifest.

## Quản lý vòng đời lỗ hổng sau khi image đã triển khai

Image không trở nên an toàn vĩnh viễn sau một lần scan. Vulnerability database có thể cập nhật CVE mới, advisory có thể thay đổi mức độ hoặc phát hiện exploit mới. Một image đang chạy nhiều tháng có thể trở thành rủi ro dù lúc phát hành chưa có CVE tương ứng.

Quy trình quản lý liên tục:

1. Lưu SBOM và digest của mọi image được triển khai.
2. Định kỳ scan lại image trong registry và đối chiếu workload đang chạy.
3. Theo dõi advisory của base image, framework và dependency quan trọng.
4. Xác định Pod, namespace, cluster và môi trường chịu ảnh hưởng từ digest.
5. Ưu tiên vá theo exploitability, exposure, severity và criticality.
6. Rebuild từ base image đã vá, chạy test và tạo digest mới.
7. Ký, phát hành provenance/SBOM mới và promotion qua policy.
8. Rollout theo từng đợt, xác minh digest runtime và theo dõi lỗi.
9. Thu hồi hoặc quarantine digest cũ theo retention và incident policy.

Không sửa trực tiếp container đang chạy để vá package. Thay đổi runtime không được phản ánh vào image artifact, khó tái lập và sẽ mất khi Pod được tạo lại. Hãy rebuild image bất biến và triển khai artifact mới.

## Quy trình build và phát hành image có thể truy vết

Một pipeline tham khảo:

```mermaid
flowchart TD
    A[Review source và dependency] --> B[Build trong runner cô lập]
    B --> C[Push image và lấy digest]
    C --> D[Tạo SBOM theo digest]
    D --> E[Scan CVE và kiểm tra policy]
    E --> F{Đạt ngưỡng phát hành?}
    F -->|Không| G[Fail build hoặc mở exception có hạn]
    F -->|Có| H[Tạo provenance và ký image/attestation]
    H --> I[Promotion theo digest]
    I --> J[Admission verify]
    J --> K[Deploy và xác minh runtime digest]
```

Các nguyên tắc quan trọng:

- Build từ commit đã review và dependency được khóa phiên bản/checksum khi có thể.
- Dùng builder được quản lý, cập nhật và giới hạn quyền truy cập.
- Không đưa secret vào build argument, image layer hoặc log.
- Ưu tiên base image tối giản, được duy trì và có nguồn rõ ràng.
- Ghi nhận digest sau push; dùng cùng digest cho scan, ký và deploy.
- Lưu SBOM, provenance, scan result và release metadata theo digest.
- Tách quyền build, sign và deploy nếu mô hình đe dọa yêu cầu.
- Dùng admission policy để ngăn workload bỏ qua quy trình CI.
- Có retention và quy trình thu hồi artifact bị phát hiện độc hại.

## Điều tra image không đáng tin cậy hoặc bị xâm nhập

Khi phát hiện image sai nguồn, chữ ký không hợp lệ hoặc có lỗ hổng đang bị khai thác:

1. Xác định digest, tag, repository và mọi workload đang tham chiếu image.
2. Dừng promotion và rollout mới; chặn digest trong admission policy hoặc registry theo quy trình.
3. Cô lập workload bị ảnh hưởng nếu có dấu hiệu thực thi mã độc hoặc truy cập trái phép.
4. Bảo toàn log registry, CI, admission, node và audit để điều tra.
5. Xác định nguồn xâm nhập: source, dependency, builder, signing key, registry token hay manifest.
6. Thu hồi credential hoặc signing identity bị lộ; xoay key và rà soát quyền liên quan.
7. Rebuild từ source/base image đã xác minh trong builder sạch; tạo SBOM, scan, provenance và signature mới.
8. Deploy digest mới qua admission policy; xác minh imageID trên từng Pod.
9. Quét các cluster/repository khác để tìm cùng digest hoặc dependency bị ảnh hưởng.
10. Rà soát retention, cache và bản sao image; xử lý quarantine/xóa theo chính sách bằng chứng và lưu trữ.

Xóa tag khỏi registry không nhất thiết xóa image khỏi node cache, mirror hoặc bản sao đã pull. Nếu image đã bị triển khai, cần xác định Pod nào đã chạy nó và đánh giá hoạt động trong thời gian phơi nhiễm. Nếu signing key bị xâm nhập, phải đánh giá lại tất cả artifact được ký bằng key đó trong khoảng thời gian liên quan.

## Các lệnh kiểm tra hữu ích

Một số lệnh thường dùng trong pipeline và vận hành:

```bash
# Inspect metadata và manifest của image
crane manifest registry.example.com/team/catalog-api:2.4.1

# Tạo SBOM theo digest
syft registry.example.com/team/catalog-api@sha256:<digest> \
  -o cyclonedx-json=sbom.cdx.json

# Scan vulnerability
trivy image --scanners vuln --severity HIGH,CRITICAL \
  registry.example.com/team/catalog-api@sha256:<digest>

# Xác minh chữ ký
cosign verify --key cosign.pub \
  registry.example.com/team/catalog-api@sha256:<digest>

# Xác minh provenance attestation
cosign verify-attestation --key cosign.pub \
  --type slsaprovenance \
  registry.example.com/team/catalog-api@sha256:<digest>
```

Các lệnh là ví dụ; cần dùng phiên bản công cụ và loại attestation tương thích với pipeline. Không đưa placeholder `<digest>` vào production. Kết quả scan cần được lưu và gắn với digest để có thể truy vết sau này.

## Checklist trước khi triển khai image vào production

- [ ] Image đến từ registry/repository được phê duyệt.
- [ ] Tag release bất biến hoặc manifest đã pin digest.
- [ ] Digest được ghi nhận và giống nhau giữa scan, signature, provenance và deploy.
- [ ] Base image còn được hỗ trợ và có nguồn tin cậy.
- [ ] SBOM được tạo theo đúng digest và lưu cùng release metadata.
- [ ] Vulnerability scan dùng database cập nhật; CVE vượt ngưỡng đã được xử lý hoặc có exception hợp lệ.
- [ ] Provenance xác nhận đúng repository, commit, builder và workflow.
- [ ] Signature hợp lệ và signer thuộc trust policy.
- [ ] Admission policy kiểm tra mọi Pod/workload path.
- [ ] Registry credential có quyền tối thiểu và không xuất hiện trong image/log.
- [ ] Image multi-architecture đã kiểm tra các platform được sử dụng.
- [ ] Runtime imageID được đối chiếu với digest đã phê duyệt.
- [ ] Có quy trình rescan, vá, thu hồi và rollback artifact.

## Ghi nhớ

Tag dễ đọc nhưng có thể thay đổi; digest định danh nội dung cụ thể và nên được dùng để khóa image production. Provenance mô tả nguồn và quy trình build; SBOM liệt kê thành phần; scanner tìm lỗ hổng đã biết; chữ ký xác nhận artifact khớp với danh tính/key ký. Các bằng chứng này bổ sung cho nhau và phải được ràng buộc với cùng digest.

Kubernetes không tự xác minh chữ ký hoặc CVE của image. Cần kết hợp registry đáng tin cậy, CI build có thể truy vết, SBOM/scan, chữ ký/provenance và admission policy để chặn artifact không đạt yêu cầu trước khi chạy. Sau triển khai, tiếp tục rescan image, đối chiếu runtime imageID và có quy trình thu hồi, rebuild, phát hành lại khi phát hiện rủi ro.
