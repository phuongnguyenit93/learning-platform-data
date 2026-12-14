# Lưu trữ, phân quyền và cập nhật SBOM theo phiên bản

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chương:** Kiểm kê thành phần  
> **Trọng tâm:** Quản trị SBOM (Software Bill of Materials) của image container qua toàn bộ vòng đời phát hành: lưu ở đâu, ai được đọc/ghi, gắn với phiên bản nào, khi nào tạo bản mới và cách kiểm chứng trên Kubernetes.

## 1. Mục tiêu học tập và bài toán thực tế

Sau bài học, bạn có thể:

1. Giải thích vì sao SBOM là **hiện vật phát hành có vòng đời**, không chỉ là tệp JSON tạo một lần rồi quên.
2. Thiết kế cấu trúc lưu trữ SBOM theo **image digest, nền tảng kiến trúc, build/release** và mức độ nhạy cảm.
3. Thiết lập nguyên tắc phân quyền cho người xem, công cụ quét, hệ thống phát hành, kiểm toán và đối tác.
4. Xác định thời điểm **phát sinh SBOM mới**, khi nào chỉ cần cập nhật kết quả quét lỗ hổng hoặc VEX và cách giữ lịch sử.
5. Thực hiện lab tạo hai SBOM CycloneDX, lập bản ghi gắn với image digest, đối chiếu thay đổi và kiểm tra tính toàn vẹn.
6. Liên hệ SBOM đã lưu với image thực tế được triển khai trên Docker/Kubernetes và lập checklist kiểm chứng phát hành.

**Tình huống:** Nhóm phát hành `payment-api:1.7.0` và lưu `sbom.json` trên thư mục chia sẻ. Hai tuần sau, image được rebuild để cập nhật base image nhưng vẫn sử dụng tag `1.7.0`. Tệp `sbom.json` bị ghi đè bằng bản mới, trong khi một số Pod Kubernetes vẫn đang chạy image digest cũ. Khi xuất hiện cảnh báo liên quan đến một thư viện, nhóm không thể trả lời chính xác:

- Bản image nào đang chạy trên từng cụm, có những gói nào?
- SBOM nào tương ứng với từng digest, nền tảng `linux/amd64` hay `linux/arm64`?
- Ai đã sửa SBOM và bản trước đây có còn nguyên vẹn để điều tra không?
- Đối tác có được xem toàn bộ SBOM, bao gồm tên package nội bộ và URL repository riêng tư, hay không?

Giải pháp cần cả **định danh bất biến, lưu trữ, phân quyền, lịch sử và kiểm chứng**. Đây là một phần quan trọng trong bảo mật chuỗi cung ứng container, bổ sung cho quét lỗ hổng, ký image, bảo vệ registry, quản lý secrets và giám sát runtime.

## 2. SBOM là gì và thực tế phải quản lý những phiên bản nào?

SBOM mô tả các thành phần phần mềm cấu thành một sản phẩm, chẳng hạn package hệ điều hành, thư viện ứng dụng, phiên bản, định danh package và mối quan hệ phụ thuộc. Hai hệ sinh thái định dạng phổ biến là **CycloneDX** và **SPDX**.

Một SBOM hữu ích thường cung cấp:

| Nhóm thông tin | Ví dụ | Vì sao quan trọng |
|---|---|---|
| Định danh sản phẩm | Image repository, image digest, build ID, source revision | Liên kết SBOM với artifact cụ thể |
| Thành phần | `openssl`, `musl`, thư viện Java/Node/Python | Trả lời “có thành phần này không?” |
| Phiên bản và định danh | Version, PURL, CPE khi có | Đối chiếu dữ liệu lỗ hổng và giấy phép |
| Quan hệ phụ thuộc | Ứng dụng → thư viện → thư viện con | Phân tích đường ảnh hưởng |
| Metadata tạo SBOM | Công cụ, phiên bản công cụ, thời điểm, phương pháp | Đánh giá nguồn gốc và độ đầy đủ |
| Provenance liên quan | Commit, pipeline, builder, subject digest, chữ ký/attestation | Chống gán nhầm hoặc thay thế SBOM |

**SBOM không đồng nghĩa báo cáo CVE.** SBOM trả lời **“image được cấu tạo từ gì?”**. Scanner lỗ hổng trả lời **“theo nguồn dữ liệu tại thời điểm quét, thành phần nào có phát hiện?”**. VEX (Vulnerability Exploitability eXchange) ghi nhận đánh giá khả năng ảnh hưởng/khai thác của lỗ hổng trong bối cảnh sản phẩm. Một CVE mới xuất hiện hôm nay thường yêu cầu **quét lại** SBOM cũ, chứ không tự động làm thành phần thực tế của image cũ thay đổi.

### 2.1. Bốn loại “phiên bản” dễ bị nhầm

| Loại phiên bản | Ý nghĩa | Ví dụ |
|---|---|---|
| **Phiên bản sản phẩm / image tag** | Nhãn do nhóm phát hành đặt; có thể bị thay đổi | `payment-api:1.7.0`, `:stable` |
| **Image digest** | Định danh theo nội dung của manifest/image; dùng để xác định artifact | `registry.example.invalid/team/payment-api@sha256:<digest>` |
| **Phiên bản thành phần** | Version của từng package được liệt kê trong SBOM | `openssl 3.x` |
| **Phiên bản tài liệu / chuẩn SBOM** | Revision của tài liệu SBOM và version của schema/format | CycloneDX `specVersion`, revision tài liệu được quản lý riêng |

Thêm một chiều quan trọng là **phiên bản pipeline/công cụ sinh SBOM**. Cùng một image digest, hai lần sinh bằng công cụ khác nhau hoặc với tùy chọn phân tích khác nhau có thể cho nội dung SBOM khác nhau. Đây là **revision của bản ghi kiểm kê**, không có nghĩa image đã thay đổi.

### 2.2. Tag có thể thay đổi; digest là khóa liên kết chính

Giả sử ban đầu:

```text
registry.example.invalid/team/payment-api:1.7.0
    └── sha256:AAAA... (build ngày 01)
         └── SBOM-A
```

Sau khi rebuild:

```text
registry.example.invalid/team/payment-api:1.7.0
    └── sha256:BBBB... (build ngày 15)
         └── SBOM-B
```

Nếu chỉ lưu `sbom-1.7.0.json` và ghi đè, SBOM-A biến mất trong khi máy chưa nâng cấp vẫn có thể chạy digest A. **Quy ước an toàn:** mỗi artifact bất biến phải có SBOM gắn bằng **digest**, còn tag chỉ là metadata tra cứu.

Đối với image đa kiến trúc, cần phân biệt:

- **OCI image index / manifest list digest:** đại diện tập manifest cho nhiều platform.
- **Manifest digest riêng từng platform:** tham chiếu image cụ thể như `linux/amd64` hoặc `linux/arm64`.
- **Phạm vi quét:** scan một platform không chứng minh SBOM đã bao phủ toàn bộ các platform trong index.

Nếu tạo một SBOM tổng hợp cho đa kiến trúc, phải mô tả rõ các nền tảng và manifest được bao phủ. Tránh gán một SBOM của `amd64` cho mọi workload `arm64`.

## 3. Mô hình bản ghi SBOM có thể truy vết

Không nhất thiết mọi trường dưới đây đều nằm trong chính nội dung CycloneDX/SPDX. Một số có thể nằm ở **release manifest, provenance hoặc chỉ mục kiểm kê**. Điều quan trọng là hệ thống có thể liên kết chúng nhất quán.

| Trường trong chỉ mục | Ví dụ | Ý nghĩa |
|---|---|---|
| `product` | `payment-api` | Tên sản phẩm |
| `environment` | `production` | Môi trường phân phối |
| `imageReference` | `registry.example.invalid/team/payment-api@sha256:...` | Artifact được phân tích |
| `imageDigest` | `sha256:...` | Khóa truy vấn chính |
| `platform` | `linux/amd64` | Nền tảng được quét |
| `sourceRevision` | Commit Git cụ thể | Nguồn code |
| `buildId` | ID của pipeline | Lần build |
| `sbomFormat` | `CycloneDX JSON` | Định dạng |
| `schemaVersion` | Version của CycloneDX/SPDX thực tế | Cách diễn giải dữ liệu |
| `generator` | `Syft + phiên bản công cụ` | Công cụ tạo |
| `generatedAt` | Dấu thời gian UTC | Thời điểm quan sát |
| `sbomRevision` | `1`, `2` | Lần công bố/sửa SBOM cho cùng subject |
| `sbomSha256` | SHA-256 của file SBOM | Kiểm tra toàn vẹn bytes |
| `attestationRef` | Định danh chứng cứ chữ ký/attestation | Truy nguồn và xác thực |
| `accessClass` | `internal` hoặc `public-redacted` | Quyền đọc |
| `retentionClass` | `release-retain` | Vòng đời lưu |
| `status` | `active`, `superseded`, `quarantined` | Trạng thái tài liệu |

**Ví dụ JSON chỉ mục minh họa, không phải SBOM CycloneDX/SPDX chuẩn:**

```json
{
  "product": "payment-api",
  "release": "1.7.0",
  "imageReference": "registry.example.invalid/team/payment-api@sha256:<resolved-digest>",
  "imageDigest": "sha256:<resolved-digest>",
  "platform": "linux/amd64",
  "sourceRevision": "<git-commit-sha>",
  "buildId": "release-572",
  "sbomFormat": "CycloneDX JSON",
  "schemaVersion": "<version-of-generated-document>",
  "sbomRevision": 1,
  "generatedAt": "<UTC-timestamp>",
  "sbomSha256": "<sha256-of-sbom-file>",
  "sbomPath": "sbom.cdx.json",
  "accessClass": "internal",
  "status": "active"
}
```

Dùng giá trị thật đã kiểm chứng khi phát hành; các chuỗi trong dấu góc chỉ là placeholder.

### 3.1. Nguyên tắc bất biến và sửa sai

- SBOM đã phát hành cùng digest nên được **lưu bất biến** cùng checksum/chữ ký.
- Nếu phát hiện thiếu package do lỗi scanner hoặc muốn bổ sung quan hệ phụ thuộc, xuất **revision mới** cho cùng image digest; lưu bản cũ với trạng thái `superseded` và lý do thay đổi.
- Không được chỉnh file SBOM đã ký rồi giữ nguyên chữ ký cũ. Bất kỳ thay đổi bytes nào đều cần cập nhật hash và chữ ký/chứng cứ tương ứng.
- Không ghi đè lịch sử SBOM chỉ để “hiện bảng thành phần mới nhất”: nên cung cấp truy vấn **latest accepted revision** nhưng vẫn giữ đường truy cập lịch sử.
- Cần phân biệt trạng thái `superseded` (đã có revision tốt hơn) với `revoked/quarantined` (dữ liệu không đáng tin, không được dùng làm chứng cứ chấp nhận).

## 4. Lưu SBOM ở đâu? Ba mô hình thực tế

### 4.1. Lưu cạnh release trên hệ thống artifact/object storage

Ví dụ cây thư mục **minh họa**, sử dụng digest đầy đủ ở môi trường thực:

```text
sbom-archive/
  payment-api/
    sha256-<image-digest-A>/
      linux-amd64/
        sbom-r1.cdx.json
        manifest-r1.json
        sbom-r1.signature
        sbom-r2.cdx.json
        manifest-r2.json
    sha256-<image-digest-B>/
      linux-amd64/
        sbom-r1.cdx.json
        manifest-r1.json
```

Ưu điểm: dễ áp retention, versioning, checksum, quản lý cấp quyền, lưu trữ lâu dài; phù hợp hồ sơ kiểm toán và offline backup.

Rủi ro: dễ tách SBOM khỏi image nếu chỉ dùng tên tag; phải quản lý đường dẫn và chỉ mục nhất quán. Nếu object storage hỗ trợ versioning và WORM/object lock, dùng tính năng này theo chính sách để bảo vệ bản đã chốt. **Mã hóa at rest không thay thế RBAC và tính toàn vẹn.**

### 4.2. Gắn SBOM vào OCI registry theo image digest

SBOM có thể được lưu như OCI artifact và liên kết với subject là **digest của image** bằng OCI referrers (khi registry/CLI hỗ trợ). Lợi ích:

- Người nhận image có thể tìm artifact SBOM tương ứng mà không đoán tên file.
- Có thể lưu cùng ecosystem registry với signature, attestation hoặc tài liệu bổ trợ.
- Tổ chức có thể quản lý distribution và audit đồng bộ theo image artifact.

Giới hạn cần kiểm tra:

- Không phải registry, proxy, mirror hoặc runtime nào cũng hỗ trợ và sao chép **OCI referrers** theo cùng một cách.
- Một lệnh copy/mirror chỉ mang image manifest chưa chắc đã mang theo SBOM/referrer; phải kiểm chứng riêng.
- SBOM gắn bằng digest không mặc nhiên được ký hoặc đáng tin. Cần **xác minh provenance/chữ ký và chính sách nguồn cấp**.
- ACL áp dụng cho artifact liên quan có thể khác quyền image; phải thử tài khoản chỉ pull để biết họ có thể đọc SBOM hay không.

Ví dụ minh họa ORAS (cú pháp theo ORAS CLI hỗ trợ `attach/discover`; chạy trong registry lab đã được phép):

```bash
# Các biến này phải được cấp bằng artifact thật trong lab.
IMAGE_DIGEST_REF="registry.example.invalid/team/payment-api@sha256:<digest>"
SBOM_FILE="sbom.cdx.json"

oras attach \
  --artifact-type application/vnd.cyclonedx+json \
  "$IMAGE_DIGEST_REF" \
  "$SBOM_FILE":application/vnd.cyclonedx+json

oras discover "$IMAGE_DIGEST_REF"
```

**Không chạy nguyên ví dụ với placeholder.** Phải chọn registry thử nghiệm đã hỗ trợ OCI referrers, đăng nhập bằng danh tính được phép ghi artifact và đối chiếu tài liệu phiên bản ORAS đang cài. Kết quả `discover` chỉ cho biết artifact referrer được liên kết; để đạt yêu cầu bảo mật còn phải tải/kiểm chứng nội dung, hash, chữ ký và chính sách phân quyền. Việc attach là thao tác ghi registry, nên cần quyền rõ ràng trước khi thực hiện.

### 4.3. Lưu trong repository Git cùng mã nguồn

Phù hợp với **tài liệu SBOM của source tree** hoặc bản minh họa nhỏ cần review thay đổi. Tuy nhiên:

- Git không phải kho lưu trữ lý tưởng cho hàng nghìn SBOM image lớn hoặc dữ liệu chứa metadata nhạy cảm.
- Nếu gắn SBOM image theo tên file thay vì digest, Git branch/tag có thể không tương ứng đúng artifact thực chạy.
- History giữ cả những nội dung từng lộ; xóa file ở commit mới không xóa toàn bộ bản sao.
- Không cần commit SBOM sinh tự động cho mọi lần build nếu đã có registry/artifact store có khả năng audit tốt.

**Khuyến nghị:** chọn một **nơi lưu chính** (registry artifact hoặc object storage), một chỉ mục truy vấn theo digest/platform và một cơ chế lưu trữ lịch sử được kiểm soát. Có thể kết hợp registry để phân phối và object storage bất biến để lưu trữ dài hạn.

## 5. Phân loại độ nhạy cảm của SBOM trước khi cấp quyền

SBOM không phải danh sách secret, nhưng có thể tiết lộ:

- Tên package, version lỗi thời hoặc private package nội bộ.
- Tên repository, URL dependency, đường dẫn build, metadata tổ chức.
- Quan hệ phụ thuộc mô tả kiến trúc nội bộ.
- License metadata, người tạo, công cụ build, environment.
- Secret vô tình bị công cụ xuất metadata nhúng vào SBOM (đây là lỗi cần khắc phục).

| Nhãn minh họa | Trường hợp | Cách chia sẻ |
|---|---|---|
| **Public** | SBOM của sản phẩm công bố công khai, đã rà metadata | Cấp quyền đọc công khai theo chính sách; vẫn bảo vệ tính toàn vẹn |
| **Partner** | SBOM cho đối tác/khách hàng có phạm vi xác định | Portal hoặc token chỉ đọc theo hợp đồng, có audit |
| **Internal** | Image nội bộ, package riêng, topology hệ thống | Chỉ nhóm phát triển, scanner, SRE, an ninh và kiểm toán được cấp |
| **Restricted** | SBOM tiết lộ cấu trúc nhạy cảm hoặc chưa qua rà soát | Kho có ACL hẹp, mã hóa và kiểm tra trước khi chia sẻ |

Đây là ví dụ để xây chính sách nội bộ, không phải phân loại chuẩn bắt buộc.

**Không dùng cách “che secret bằng Base64 trong SBOM”.** Nếu SBOM chứa token, private key hoặc credential thật: coi là **sự cố lộ secret**, thu hồi credential, sửa nguồn dữ liệu và phát hành revision SBOM đã xử lý. Không chỉ đổi nhãn truy cập sang Restricted rồi tiếp tục dùng.

Với bản SBOM công khai đã được lược bớt metadata, phải nói rõ đó là **bản phân phối đã biến đổi**, giữ liên kết tới subject digest và bản nội bộ đầy đủ; không tuyên bố bản đã lược bỏ đạt độ đầy đủ như bản gốc nếu đã bỏ thành phần.

## 6. Phân quyền: ai được đọc, tạo, duyệt, công bố và xóa?

### 6.1. Ma trận quyền theo vai trò

| Vai trò | Đọc SBOM | Tạo/gửi bản nháp | Công bố bản chốt | Sửa lịch sử/xóa | Ghi chú |
|---|---|---|---|---|---|
| **CI build identity** | Theo dự án | Có, vào vùng staging | Không trực tiếp nếu yêu cầu duyệt | Không | Token ngắn hạn, quyền trong một dự án |
| **Release publisher** | Có | Có | Có, đối với subject đã duyệt | Không | Identity riêng, nhánh/tag bảo vệ, policy gate |
| **Scanner/SCA service** | Có theo phạm vi | Chỉ ghi báo cáo scan riêng | Không | Không | SBOM đầu vào là dữ liệu đọc |
| **Developer** | Theo project | Có thể gửi đề xuất | Theo quy trình review | Không | Không cấp quyền sửa bản bất biến |
| **SRE/Platform** | Đọc artifact đang deploy | Không cần | Không cần | Không | Dùng để điều tra runtime |
| **Security/Auditor** | Theo nhiệm vụ, kể cả lịch sử | Có thể ghi kết luận audit riêng | Thường không | Không | Cần truy vết phiên bản đã bị thay thế |
| **Partner/external** | Theo hợp đồng hoặc public | Không | Không | Không | Bản được cấp quyền và lọc metadata nếu cần |
| **Retention administrator** | Hạn chế theo nhiệm vụ | Không | Không | Theo quy trình đặc biệt | Hành động xóa có audit và phê duyệt |

**Phân tách nhiệm vụ**: job tạo SBOM từ mã chưa tin cậy không nên đồng thời có khả năng xóa bản lịch sử hoặc sửa trạng thái “đã phê duyệt” của chính nó. Một pipeline khác phải xác thực artifact, điều kiện phát hành và provenance trước khi công bố.

### 6.2. Những quyền thường bị bỏ sót

- **Liệt kê (list)** bucket/repository có thể lộ tên sản phẩm hoặc đường dẫn dù không đọc được nội dung file.
- **Ghi đè (overwrite)** SBOM đã ký nguy hiểm hơn tạo bản nháp mới.
- **Xóa (delete)** và thay retention ảnh hưởng trực tiếp khả năng điều tra và tuân thủ.
- **Sửa ACL/policy** phải giới hạn riêng; kẻ tấn công có thể tự cấp quyền mà không sửa SBOM ngay.
- **Tải xuống số lượng lớn** có thể làm lộ bản đồ dependency nội bộ; cần audit và giới hạn khi cần.
- **Đọc credentials của registry/artifact store** là quyền khác với chỉ đọc SBOM; tránh đưa token ghi cho scanner.

### 6.3. Ví dụ chính sách minh họa để thiết kế RBAC

```yaml
# PSEUDOCODE CHÍNH SÁCH: KHÔNG phải Kubernetes RBAC hoặc IAM áp dụng trực tiếp.
sbomPolicy:
  project: payment-api
  storage: sbom-internal
  roles:
    ci-builder:
      allow: [create-draft]
      deny: [approve, publish, overwrite-release, delete]
    release-publisher:
      allow: [read-draft, publish-approved-revision]
      deny: [overwrite-release, delete]
    vuln-scanner:
      allow: [read-approved-sbom, write-scan-findings]
      deny: [write-sbom, change-acl]
    auditor:
      allow: [read-all-revisions, read-audit-log]
      deny: [publish, delete]
    partner:
      allow: [read-approved-public-export]
      deny: [list-internal, write-sbom]
```

Triển khai thực tế phải ánh xạ các quyền vào IAM của object storage, chính sách registry, RBAC của nền tảng artifact và hệ thống phê duyệt. Đây là **mô hình quyền**, chưa có tác dụng bảo vệ khi chưa được cấu hình trên hạ tầng.

### 6.4. Bảo vệ tính toàn vẹn và nguồn gốc

- Tính `SHA-256` của file để phát hiện bytes thay đổi hoặc truyền hỏng.
- Ký SBOM, ký attestation hoặc chứng thực provenance theo cơ chế tổ chức hỗ trợ.
- Khi xác minh, kiểm tra **ai ký, certificate/identity hoặc key được tin, subject digest, thời hạn/chính sách**, không chỉ “chữ ký hợp lệ về mặt toán học”.
- Giữ log bất biến hoặc chống sửa cho hoạt động create, publish, read nhạy cảm, policy change, delete.
- Có quy trình xử lý khi signing identity/key bị lộ: thu hồi niềm tin, rà hiện vật đã ký và phát hành lại bằng danh tính đáng tin.

**Hash không chứng minh ai là tác giả**; kẻ tấn công có thể thay cả file SBOM lẫn chuỗi hash nếu sửa được cùng nơi. Chữ ký và chính sách tin cậy bổ sung cho checksum, không thay thế phân quyền.

## 7. Chính sách cập nhật SBOM theo phiên bản

### 7.1. Những sự kiện cần sinh SBOM mới

| Sự kiện | Có cần SBOM mới? | Lý do |
|---|---|---|
| Build một image digest mới (dù tag không đổi) | **Có** | Artifact có thể khác |
| Thay base image hoặc cập nhật package | **Có** khi tạo image mới | Cây thành phần có thể đổi |
| Thêm/bớt dependency trong application | **Có** khi build artifact mới | Thay thành phần hoặc quan hệ |
| Tạo image cho platform khác | **Có**, hoặc tạo phạm vi tài liệu bao phủ rõ platform mới | Các package hệ điều hành có thể khác |
| Chỉ đẩy thêm tag trỏ đến **cùng một digest** | Thường **không cần** sinh lại | Nội dung artifact không đổi; cập nhật chỉ mục alias/tag |
| Chỉ xuất hiện CVE/advisory mới | **Không nhất thiết** | Quét lại SBOM hiện có; sinh báo cáo CVE/VEX riêng |
| Chỉ thay policy xử lý lỗ hổng | **Không nhất thiết** | Cập nhật kết luận policy/VEX, giữ bản kiểm kê |
| Phát hiện công cụ sinh SBOM bỏ sót thành phần của digest cũ | **Có revision SBOM mới** | Sửa kiểm kê cho cùng subject, giữ lịch sử và giải thích |
| Đổi phiên bản schema SBOM nhưng image không đổi | Có thể phát hành **representation/revision mới** | Đảm bảo consumer tương thích; không gán nhầm image mới |
| Xóa image cũ theo chính sách lưu trữ | Không tạo SBOM mới | Giữ/hủy SBOM theo retention; cân nhắc điều tra và audit |

**Điểm cần nhớ:** thời điểm cập nhật kết quả lỗ hổng có thể khác thời điểm cập nhật SBOM. Mọi báo cáo scan nên ghi **thời điểm đánh giá, nguồn CVE và image/SBOM revision được sử dụng**.

### 7.2. Trạng thái trong vòng đời một SBOM

```mermaid
flowchart TD
    A["Source + image digest + platform"] --> B["Generate SBOM"]
    B --> C["Validate schema / component coverage / metadata"]
    C --> D{"Release policy pass?"}
    D -- "Không" --> E["Quarantine draft + tạo issue"]
    D -- "Có" --> F["Sign / attest + publish immutable revision"]
    F --> G["Index theo digest / platform / release"]
    G --> H["Reader: scanner, SRE, audit, partner"]
    H --> I{"Image hoặc tài liệu đổi?"}
    I -- "Digest mới" --> A
    I -- "Lỗi inventory cùng digest" --> J["Sinh revision mới, giữ bản cũ"]
    J --> C
    I -- "CVE mới, digest không đổi" --> K["Re-scan / VEX riêng"]
    K --> H
```

### 7.3. Quy tắc đặt tên và lưu lịch sử

Ví dụ:

```text
product: payment-api
release: 1.7.0
digest-A, linux-amd64:
  r1 = tạo lúc phát hành
  r2 = sửa lỗi scanner, có lý do và người phê duyệt
digest-B, linux-amd64:
  r1 = rebuild dùng base image mới
digest-B, linux-arm64:
  r1 = SBOM riêng cho platform khác
```

Khi `r2` thay `r1`, vẫn lưu `r1` để điều tra câu hỏi “đội phát hành đã biết gì tại thời điểm đó?”. Trong cổng tra cứu có thể mặc định hiển thị revision mới nhất **đã được phê duyệt**, đồng thời cho phép auditor mở lịch sử.

### 7.4. Retention và xóa có kiểm soát

Thiết kế retention dựa trên thời gian hỗ trợ phiên bản, yêu cầu hợp đồng, kiểm toán, điều tra sự cố và khả năng tiếp tục tồn tại của image ở môi trường đối tác. Ví dụ chính sách nội bộ:

- SBOM của phiên bản production đang hỗ trợ: giữ online và bất biến.
- SBOM của bản phát hành đã ngừng hỗ trợ: chuyển kho lưu trữ lịch sử với quyền đọc hẹp; giữ theo chính sách chính thức.
- Draft thất bại: retention ngắn hơn, nhưng log phát hành và dấu vết vi phạm chính sách được lưu theo nhu cầu điều tra.
- Xóa sau retention: cần danh sách đối tượng chính xác, quyền riêng cho tác vụ xóa, audit và kiểm tra backup/mirror.

Không áp dụng “30 ngày cho mọi SBOM” chỉ vì CI artifact mặc định hết hạn. Nếu một image đã phát hành còn chạy lâu hơn, mất SBOM sẽ làm yếu khả năng điều tra CVE lịch sử.

## 8. Thiết kế pipeline CI/CD tạo và công bố SBOM

### 8.1. Chuỗi công việc đề xuất

1. Checkout source đã kiểm duyệt; chuẩn hóa lockfile, phiên bản dependency và base image.
2. Build image, đẩy vào registry ở phạm vi staging hoặc release theo quy định.
3. Lấy **digest thực tế** do registry/builder cung cấp; đối chiếu nền tảng được build.
4. Sinh SBOM từ artifact đã build (thường quét image từ registry hoặc OCI layout); không dùng mỗi source SBOM để tuyên bố toàn bộ package bên trong image.
5. Validate schema và độ đầy đủ theo chính sách, kiểm tra metadata nhạy cảm và các trường PURL/version.
6. Tạo bản ghi gắn `digest + platform + source revision + build ID + generator + hash`.
7. Ký/chứng thực khi phù hợp; cho release publisher riêng xác thực điều kiện publish.
8. Công bố revision bất biến vào registry OCI artifact/object storage; cập nhật chỉ mục.
9. Quét lỗ hổng từ SBOM đã công bố, tạo findings/VEX riêng; kiểm tra policy release.
10. Triển khai workload theo digest; giám sát trạng thái, áp retention và kiểm toán.

**Phân vùng quyền:** PR chưa tin cậy có thể tạo SBOM tạm phục vụ kiểm thử nhưng không được công bố bản chính thức hoặc ghi đè artifact phát hành. Token chỉ đọc cho scanner, token ghi phạm vi hẹp và thời hạn ngắn cho publisher.

### 8.2. Pseudocode cấu hình pipeline

```yaml
# PSEUDOCODE PIPELINE: tên step và cú pháp phụ thuộc hệ CI thực tế.
release:
  trigger: protected-tag
  identity: short-lived-release-publisher
  steps:
    - checkout_verified_source
    - build_image
    - push_image_and_capture_digest
    - generate_sbom_for_each_target_platform
    - validate_schema_and_policy
    - redact_or_reject_unexpected_secret_metadata
    - create_subject_binding_manifest
    - sign_sbom_or_attest_provenance
    - publish_immutable_sbom_revision
    - verify_registry_referrer_and_access_policy
    - scan_sbom_for_vulnerabilities
    - deploy_using_approved_image_digest
    - verify_running_digest_and_inventory_lookup
```

Bước quét/kiểm tra lỗ hổng có thể cần diễn ra **trước khi cho phép phát hành hoặc triển khai** theo policy thực tế; một pipeline nên dùng trạng thái staging, chỉ công bố/ký nhãn đã phê duyệt khi toàn bộ release gate cần thiết đã đạt. Pseudocode mô tả trách nhiệm, không tự cung cấp các kiểm soát đó.

### 8.3. Kiểm tra phát hành bắt buộc

| Điều kiện | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| Image có subject digest xác định | Registry manifest/CI build output | Digest khớp image được phát hành |
| Phạm vi platform rõ ràng | Manifest/index và metadata SBOM | Không nhầm amd64/arm64 |
| SBOM hợp lệ về schema | Validator CycloneDX/SPDX thích hợp | Consumer đọc được |
| Có các thành phần quan trọng | Kiểm tra hệ điều hành, application package theo loại image | Không vô tình rỗng hoặc thiếu toàn bộ ecosystem |
| Không lộ credential | Secret scan và review metadata | Không có secret thật trong SBOM |
| Có kiểm soát quyền | Test principal reader/writer riêng | Reader không được sửa hoặc xóa |
| Có bằng chứng toàn vẹn | SHA-256, chữ ký/attestation theo policy | Xác minh pass đối với digest đã chốt |
| Không ghi đè release cũ | Thử publish revision trùng tên/khóa | Từ chối overwrite theo thiết kế |
| Có truy vấn lịch sử | Tra cứu digest cũ, revision cũ | SBOM cũ vẫn mở được |
| K8s tham chiếu image đúng | ImageID/digest Pod | SBOM truy vấn ra đúng artifact đang chạy |

## 9. SBOM trên Kubernetes: tra cứu theo image thực tế đang chạy

Kubernetes Deployment có thể khai báo tag `payment-api:stable` nhưng runtime đã kéo một digest cụ thể. Nếu tag được cập nhật, các Pod không nhất thiết đồng loạt tự đổi image ngay. Vì vậy:

1. Thu thập danh sách image được cấu hình trong Pod specs.
2. Lấy `imageID` từ trạng thái container (và thông tin image digest/registry phù hợp).
3. Đối chiếu digest với chỉ mục SBOM đã lưu.
4. Đọc SBOM của **platform image thực tế**; với index đa kiến trúc cần phân giải manifest theo node/platform.
5. Mở rộng kiểm kê tới init containers, ephemeral containers (khi có), Job/CronJob/DaemonSet và những workload tạm thời.

Ví dụ **chỉ đọc** trên cluster lab hoặc được phép:

```bash
# Yêu cầu kubectl và jq, có quyền list pods trên các namespace.
kubectl get pods -A -o json |
  jq -r '
    .items[] as $pod
    | (
        $pod.status.containerStatuses[]?,
        $pod.status.initContainerStatuses[]?,
        $pod.status.ephemeralContainerStatuses[]?
      )
    | [
        $pod.metadata.namespace,
        $pod.metadata.name,
        .name,
        .imageID
      ] | @tsv
  '
```

**Cách đọc:** mỗi dòng cho biết namespace, Pod, container và `imageID` runtime báo cáo. Một số runtime thêm prefix như `docker-pullable://` hoặc `containerd://`; không giả định chuỗi luôn đúng định dạng `repo@sha256:...`. Đối chiếu với registry manifest, image tag/RepoDigest và platform khi cần. Nếu container chưa được tạo, `imageID` có thể trống.

**Mô hình inventory minh họa:**

```text
namespace   pod                   container    imageID/digest
payments    payment-api-abc       app          sha256:<digest-A>
payments    payment-api-def       app          sha256:<digest-B>
logging     collector-xyz         agent        sha256:<digest-C>
```

Nếu digest-A và digest-B thuộc hai lần rebuild khác nhau nhưng cùng tag, chỉ mục phải trả về **hai SBOM khác nhau**. Khi có CVE mới, scanner có thể dùng chính các SBOM này để xác định nhóm Pod bị ảnh hưởng mà không phải đoán theo tên tag.

### 9.1. Phân biệt thời điểm quét và thời điểm chạy

- **Build-time/image SBOM:** thành phần được đóng gói trong image.
- **Runtime inventory:** image đang chạy, package/config bổ sung qua volume, tiện ích cài động và tài nguyên môi trường (nếu có) có thể cần quan sát riêng.

Một image SBOM không bảo đảm phản ánh file hoặc package được cài thêm sau khi container khởi động. Với chính sách không cho sửa filesystem runtime và dùng immutable deployment, độ lệch có thể giảm, nhưng vẫn nên ghi rõ phạm vi SBOM.

## 10. Thực hành A — Sinh SBOM cho hai phiên bản image và lưu có truy vết

**Mục tiêu:** tạo hai bản CycloneDX cho image Alpine khác phiên bản, ghi lại digest, platform, checksum và thấy sự khác biệt trong inventory. Bài lab chạy ở Linux/WSL hoặc macOS có shell tương thích Bash.

**Điều kiện:** Docker, `Syft` và `jq` đã được cài từ nguồn tin cậy, có `sha256sum` và quyền pull image công khai. Lab cần mạng để tải image; không cần registry riêng, không cần token production. Công cụ Syft phát hành theo phiên bản; khi CLI trên máy khác cú pháp, kiểm tra `syft --help` của **phiên bản đang cài**. Mọi lệnh chỉ tạo file trong thư mục lab tạm.

### 10.1. Chuẩn bị và pull hai phiên bản

```bash
set -euo pipefail
umask 077

lab_dir="$(mktemp -d)"
echo "Thu muc lab: $lab_dir"

docker pull --platform linux/amd64 alpine:3.23
docker pull --platform linux/amd64 alpine:3.24

syft version
jq --version
```

Việc pull theo tag để học sự khác nhau là đủ cho lab, nhưng tag có thể thay đổi theo thời gian. Ta sẽ **ghi lại RepoDigest thực tế** để biết image nào đã được kiểm kê. Trong hệ thống phát hành, nên dùng tham chiếu digest được xác minh và lưu riêng manifest digest cho từng platform.

### 10.2. Tạo SBOM CycloneDX và manifest lưu trữ

```bash
for ver in 3.23 3.24; do
  image_tag="alpine:$ver"
  prefix="$lab_dir/alpine-$ver"
  image_ref="$(docker image inspect "$image_tag" \
    --format '{{index .RepoDigests 0}}')"

  syft "docker:$image_tag" \
    -o "cyclonedx-json=$prefix.cdx.json"

  jq -e '
    .bomFormat == "CycloneDX"
    and (.components | type == "array")
  ' "$prefix.cdx.json" >/dev/null

  sbom_sha="$(sha256sum "$prefix.cdx.json" | awk '{print $1}')"

  jq -n \
    --arg image "$image_ref" \
    --arg platform "linux/amd64" \
    --arg sbom "alpine-$ver.cdx.json" \
    --arg sha256 "$sbom_sha" \
    --arg created "$(date -u +'%Y-%m-%dT%H:%M:%SZ')" \
    '{
      imageReference: $image,
      platform: $platform,
      sbomFormat: "CycloneDX JSON",
      sbomRevision: 1,
      sbomPath: $sbom,
      sbomSha256: $sha256,
      generatedAt: $created
    }' > "$prefix.manifest.json"

  echo "Da tao SBOM va manifest cho $image_ref"
done
```

Các file vừa sinh **không phải secret**, nhưng có thể chứa thông tin cấu trúc dependency. Lab dùng image public; production phải phân loại quyền truy cập theo quy định.

**Điểm kỹ thuật:** `RepoDigests` ở Docker có thể không có đối với image chỉ build local hoặc image chưa gắn registry. Khi `index .RepoDigests 0` thất bại, hãy lấy digest từ kết quả push/registry manifest đã được xác minh. Ngoài ra, digest ở RepoDigests có thể trỏ tới index đa platform; manifest lab đã ghi `linux/amd64` là phạm vi quét thực hiện. Không tự suy ra nó là digest manifest platform nếu chưa xác nhận.

### 10.3. Đọc thành phần và so sánh giữa hai bản

```bash
for ver in 3.23 3.24; do
  jq -r '
    .components[]?
    | [.type, .name, (.version // "?"), (.purl // "-")]
    | @tsv
  ' "$lab_dir/alpine-$ver.cdx.json" \
    | sort -u > "$lab_dir/alpine-$ver.components.tsv"
done

echo "Khac biet thanh phan (dau < la ban cu, > la ban moi):"
diff -u \
  "$lab_dir/alpine-3.23.components.tsv" \
  "$lab_dir/alpine-3.24.components.tsv" || true

echo "Kiem tra manifest:"
jq . "$lab_dir/alpine-3.24.manifest.json"
```

**Dự kiến:** xuất hiện danh sách package và có thể có phiên bản hoặc tập thành phần khác nhau giữa hai base images. Số lượng/danh sách cụ thể phụ thuộc các image thực tế được pull và phiên bản Syft. Nếu không xuất hiện khác biệt, cần đối chiếu digest và phạm vi scan trước khi kết luận hai image giống nhau.

### 10.4. Kiểm chứng checksum

```bash
for ver in 3.23 3.24; do
  prefix="$lab_dir/alpine-$ver"
  actual="$(sha256sum "$prefix.cdx.json" | awk '{print $1}')"
  expected="$(jq -r '.sbomSha256' "$prefix.manifest.json")"

  if [ "$actual" = "$expected" ]; then
    echo "PASS checksum SBOM alpine:$ver"
  else
    echo "FAIL checksum SBOM alpine:$ver"
    exit 1
  fi
done
```

Checksum giúp xác nhận file không bị đổi so với manifest **mà bạn đang tin**. Để bảo vệ chống tấn công sửa cả hai file, manifest và SBOM cần lưu trong kho bất biến và/hoặc được ký bằng danh tính đáng tin.

### 10.5. Dọn dữ liệu lab

```bash
# Chi dung bien lab_dir duoc tao bang mktemp trong bai lab.
test -n "$lab_dir" && test -d "$lab_dir"
echo "Thu muc se duoc don: $lab_dir"
rm -r -- "$lab_dir"
```

Lệnh dọn chỉ xóa thư mục sinh ra trong lab; hai image Alpine có thể còn trong local Docker cache để tránh đụng vào tài nguyên người khác. Không chạy lệnh xóa cache toàn hệ thống trên máy CI chia sẻ.

**Bảng đánh giá lab A:**

| Tiêu chí | PASS khi | Nếu không đạt |
|---|---|---|
| Tạo đủ hai SBOM | Có hai file `.cdx.json` hợp lệ | Kiểm tra Syft, Docker, quyền pull |
| Mỗi bản có image reference | Manifest ghi RepoDigest tương ứng | Lấy digest từ registry khi RepoDigests rỗng |
| Phạm vi platform rõ | Manifest ghi `linux/amd64` | Không gán nhầm scan một platform cho toàn index |
| Có lịch sử tách biệt | Hai file không ghi đè nhau | Đổi khóa lưu từ tag sang digest và revision |
| Có manifest kiểm tra | Mỗi file có SHA-256 và thời điểm | Thêm metadata tối thiểu |
| Kiểm chứng checksum | Cả hai báo `PASS` | Kiểm tra file bị sửa, manifest sai |
| Đối chiếu component | Sinh danh sách package có version/PURL khi sẵn có | Kiểm tra schema và mức bao phủ scanner |

## 11. Thực hành B — Thiết kế phân quyền và thử tình huống giả lập

Giả sử tổ chức có ba dự án: `payment-api`, `order-worker` và `public-web`. Kho SBOM nội bộ phục vụ quét và điều tra, đồng thời cung cấp một số bản đã được duyệt cho đối tác.

### 11.1. Bảng quyền đề xuất

| Principal | `payment-api` | `order-worker` | `public-web` | Quyền đặc biệt |
|---|---|---|---|---|
| `payment-ci` | Tạo draft | Không | Không | Không publish, không xóa |
| `order-ci` | Không | Tạo draft | Không | Không publish, không xóa |
| `release-bot` | Publish revision đã duyệt | Publish revision đã duyệt | Publish revision đã duyệt | Không overwrite lịch sử |
| `security-scanner` | Đọc revision duyệt | Đọc revision duyệt | Đọc revision duyệt | Ghi báo cáo scan riêng |
| `auditor` | Đọc tất cả revision | Đọc tất cả revision | Đọc tất cả revision | Audit logs chỉ đọc |
| `partner-A` | Đọc bản export đã phê duyệt | Không | Đọc bản public nếu cho phép | Không list kho nội bộ |
| `retention-admin` | Theo quy trình và thời hạn | Theo quy trình | Theo quy trình | Quyền xóa riêng, có audit |

### 11.2. Bốn kiểm thử phải làm trên hệ thống thật

1. Đăng nhập với danh tính `payment-ci`, thử tạo **bản nháp mới** cho `payment-api`: dự kiến thành công; thử sửa bản release đã chốt: dự kiến **bị từ chối**.
2. Với `security-scanner`, đọc SBOM đã duyệt thành công nhưng thử công bố một revision: dự kiến **bị từ chối**.
3. Với `partner-A`, tải bản export được cấp quyền: dự kiến thành công; thử liệt kê metadata private của `order-worker`: dự kiến **bị từ chối**.
4. Với `release-bot`, công bố revision mới cho digest đã duyệt: thành công; cố ghi đè tên/object ID của revision cũ: **bị từ chối hoặc tạo version bất biến mới** tùy hệ thống.

Các câu kiểm thử này cần dùng **tài khoản thử nghiệm và kho lab**. Không tự thực hiện thay đổi IAM/registry production chỉ để kiểm tra. Nếu một quyền vượt dự kiến, giữ log audit, sửa chính sách trên môi trường lab rồi kiểm tra lại.

### 11.3. Điều gì xảy ra nếu scanner tìm thấy nội dung giống token trong SBOM?

Quy trình đúng là đánh giá xem có phải token thật, còn hiệu lực và có quyền gì. Nếu đúng: **khóa phân phối SBOM bị ảnh hưởng, thu hồi/rotate token ở issuer, sửa nguồn tạo SBOM, phát hành revision mới và kiểm tra bản đã phát tán**. Chỉ che trường trong giao diện người dùng không bảo vệ bản file đã tải trước đó.

## 12. Thực hành C — Bài tập vận hành theo phiên bản

**Tình huống:** Một bản `payment-api:2.4.0` đã được phát hành cho `linux/amd64` với digest A và SBOM revision 1. Ba ngày sau có CVE mới, nhưng không có thay đổi image. Ngày kế tiếp nhóm rebuild với base image đã vá, đẩy cùng tag `2.4.0` nhưng digest thành B. Một tuần sau phát hiện SBOM của digest B thiếu thư viện Java do cấu hình scanner.

**Yêu cầu:** xác định lúc nào tạo SBOM mới, bản nào cần được giữ và dashboard cần hiển thị gì.

| Sự kiện | Hành động hợp lý | Bản ghi cần bảo tồn |
|---|---|---|
| Phát hành digest A | Sinh SBOM A/r1, ký/công bố theo policy | A/r1, checksum, commit, build ID |
| CVE mới, digest A không đổi | Re-scan A/r1, cập nhật findings/VEX riêng | A/r1 vẫn nguyên, lưu kết quả scan có timestamp |
| Rebuild tạo digest B với cùng tag | Sinh SBOM B/r1 | A/r1 và B/r1, mapping tag theo thời gian |
| Phát hiện SBOM B/r1 thiếu thư viện | Sinh B/r2 sau khi sửa cấu hình scanner | B/r1 superseded, B/r2 accepted, lý do |
| Cụm K8s có Pod chạy cả A và B | Tra cứu theo imageID/digest rồi theo platform | Không gộp hai tập thành phần theo tag |

**Đáp án:** dashboard nên hiển thị tag hiện tại, mọi digest từng phát hành dưới tag đó, revision được duyệt mới nhất cho từng digest/platform, trạng thái revision lịch sử và kết quả quét tại thời điểm đánh giá. Không nên ghi đè A/r1 bằng B/r1 hoặc thay thành phần của B/r1 bằng một bản sửa không có revision.

### 12.1. Câu hỏi phản biện

- Nếu SBOM A/r1 có kết quả quét mới, vì sao không sửa các component của A/r1?
- Nếu người dùng pull một image từ mirror khác, làm cách nào biết SBOM có đi theo?
- Nếu `sbomSha256` khớp nhưng người tải không tin nguồn phát hành, vì sao vẫn chưa đủ?
- Nếu `amd64` có SBOM nhưng `arm64` chưa được quét, có được đánh dấu release “đã bao phủ mọi platform” không?
- Nếu đối tác chỉ được xem SBOM đã lược bỏ metadata, tổ chức có phải giữ bản nội bộ gốc không?

**Gợi ý:** (1) CVE mới là đánh giá ngoài artifact; (2) kiểm tra OCI referrers và nội dung đã copy, không giả định mirror mang theo; (3) hash không chứng minh tác giả/nguồn; (4) không; (5) cần giữ bản gốc có kiểm soát để đảm bảo truy vết và khả năng audit.

## 13. Checklist áp dụng cho sản phẩm container

- [ ] Mọi image phát hành có SBOM tương ứng, lưu theo digest thực tế.
- [ ] SBOM thể hiện rõ phạm vi platform/architecture và cách sinh.
- [ ] Tài liệu có định dạng được consumer hỗ trợ (CycloneDX/SPDX), được validate.
- [ ] Chỉ mục lưu source revision, build ID, generator, timestamp, checksum và revision.
- [ ] Bản phát hành đã chốt không bị ghi đè; bản sửa ghi revision mới, bản cũ vẫn có thể truy vấn.
- [ ] Kho SBOM áp ACL theo project và vai trò; không dùng token publisher cho scanner.
- [ ] Quyền list, overwrite, delete, change policy được kiểm soát riêng.
- [ ] SBOM được phân loại public/internal/restricted theo metadata thực tế; được rà secret trước chia sẻ.
- [ ] Có chữ ký/attestation hoặc cơ chế trust phù hợp; xác minh subject và issuer.
- [ ] Có retention phù hợp vòng đời image, hợp đồng và nhu cầu điều tra.
- [ ] Khi CVE mới xuất hiện, có thể re-scan SBOM cũ mà không làm mất inventory lịch sử.
- [ ] Pipeline sinh SBOM mới khi digest/base/dependency thay đổi; không phụ thuộc duy nhất vào tag.
- [ ] Nếu dùng OCI referrers, registry/mirror được kiểm thử có phân phối SBOM cùng image.
- [ ] Kubernetes inventory tra được imageID và ánh xạ sang SBOM của digest/platform tương ứng.
- [ ] Có audit log và playbook khi SBOM bị sửa trái phép, lộ metadata nhạy cảm hoặc signing key bị lộ.

## 14. Những hiểu nhầm thường gặp

**“Tag không đổi thì không cần cập nhật SBOM.”** Sai khi image bị rebuild và digest thay đổi. Một tag có thể trỏ đến nhiều digest ở những thời điểm khác nhau.

**“SBOM đã được ký thì ai cũng nên tải được.”** Chữ ký giúp xác minh nguồn gốc/tính toàn vẹn; quyền xem vẫn phụ thuộc mức độ nhạy cảm của metadata và chính sách phân phối.

**“Một file SBOM của image đa kiến trúc luôn đủ cho mọi nền tảng.”** Sai nếu công cụ chỉ scan một manifest/platform. Phải xác nhận coverage và liên kết index/manifest đúng.

**“Có CVE mới thì phải chỉnh thành phần SBOM cũ.”** Không nhất thiết. Cần cập nhật vulnerability findings và VEX; chỉ sửa SBOM nếu bản kiểm kê đã sai hoặc thiếu.

**“Lưu SBOM trong registry là nó tự được sao chép đến mọi mirror.”** Phải thử khả năng OCI referrers và quy trình copy. Không thể suy ra từ việc image được pull thành công.

**“Checksum là đủ chống giả mạo.”** Nếu kẻ tấn công sửa được cả SBOM và chỉ mục hash thì checksum mới vẫn khớp. Cần trust policy, chữ ký, quyền sửa và audit.

**“Chỉ cần quét SBOM từ source code.”** Source SBOM thường không nhìn đủ package hệ điều hành/binary trong image, còn image SBOM có thể bỏ sót thành phần chỉ có ở source/build. Cần xác định phạm vi phân tích và kết hợp nhiều nguồn khi cần, tránh tuyên bố sai độ đầy đủ.

## 15. Tài liệu tham khảo

Các tài liệu sau hữu ích khi chọn công cụ/chuẩn cho hệ thống thực tế; kiểm tra tính năng và cú pháp theo phiên bản công cụ đang triển khai.

- [CycloneDX Specification](https://cyclonedx.org/specification/overview/) — Cấu trúc BOM, định dạng và metadata.
- [SPDX Specification](https://spdx.dev/specifications/) — Định dạng trao đổi thông tin thành phần/phần mềm và giấy phép.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Manifest, index, configuration và image layers.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — Tương tác registry, phân phối artifact và referrers.
- [Syft Documentation](https://github.com/anchore/syft) — Sinh SBOM từ image, file system và các nguồn khác.
- [ORAS Documentation](https://oras.land/docs/) — Đẩy/đính kèm/truy vấn OCI artifacts trong registry.
- [SLSA Framework](https://slsa.dev/spec/) — Provenance và bảo đảm chuỗi cung ứng.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — Image references, digest, pull behavior.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Đơn vị triển khai, trạng thái container và image.
- [NTIA — Software Bill of Materials](https://www.ntia.gov/SBOM) — Bối cảnh và thành phần tối thiểu của SBOM.

**Ghi nhớ:** Một SBOM chỉ hữu ích lâu dài khi có thể trả lời chính xác **“SBOM nào mô tả image digest nào, trên nền tảng nào, được tạo và phê duyệt bởi ai, còn nguyên vẹn hay không, ai được xem, và bản lịch sử ở đâu?”**. Thiết kế lưu trữ bất biến, phân quyền tối thiểu và cập nhật theo digest/revision biến SBOM từ tệp đính kèm thành nền tảng kiểm kê thành phần có thể kiểm toán và hỗ trợ ứng phó sự cố.
