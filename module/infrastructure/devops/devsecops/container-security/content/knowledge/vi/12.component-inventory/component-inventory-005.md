# Gắn SBOM với đúng digest và kiến trúc image

> **Chương:** Kiểm kê thành phần  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Bối cảnh:** Bảo mật container trải suốt build, phân phối và runtime: image được thiết kế an toàn, quét lỗ hổng, lập SBOM, bảo vệ registry, giới hạn đặc quyền, quản lý secrets, áp chính sách Pod/Kubernetes và giám sát sự cố. Một SBOM chỉ hữu ích khi người kiểm tra chứng minh được nó mô tả **đúng image đã phát hành và đúng kiến trúc chạy thực tế**.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **tag**, **image index/manifest list digest**, **manifest digest theo platform**, **image config digest** và **hash của file SBOM**; giải thích vì sao các digest này không hoán đổi được.
2. Đọc OCI image index để xác định manifest ứng với `linux/amd64`, `linux/arm64` và các biến thể như `linux/arm/v7`; loại trừ descriptor attestation `unknown/unknown` khỏi danh sách image có thể chạy.
3. Tạo SBOM định dạng SPDX/CycloneDX bằng Syft từ **tham chiếu image khóa bằng digest**, ghi nhận platform, công cụ và thời điểm quét; kiểm tra ánh xạ SBOM ↔ platform manifest ↔ image index.
4. Thiết kế cách gắn/kiểm chứng SBOM với subject bằng OCI artifact/referrer hoặc signed attestation, tránh nhầm metadata tự khai báo với bằng chứng mật mã.
5. Kiểm tra image theo digest trên registry, đối chiếu với Kubernetes/runtime và dựng cổng CI/CD từ chối thiếu SBOM, sai digest, sai platform hoặc không xác minh được nguồn SBOM.

**Phạm vi:** Bài học tập trung vào *định danh và liên kết* bản kiểm kê thành phần. SBOM bản thân không chứng minh image an toàn, không tự quét mọi lỗ hổng và không thay thế kiểm tra nguồn gốc, chữ ký, policies hay bảo vệ secrets.

## 1. Vấn đề: “Có SBOM rồi” chưa trả lời được cho image nào

Một pipeline build đẩy `registry.example.invalid/team/api:2.4.0`. Đội bảo mật nhận file `api-sbom.json` và chạy công cụ đối chiếu CVE. Tuy nhiên, các câu hỏi quan trọng vẫn chưa có đáp án:

- SBOM được tạo từ mã nguồn trước khi build, từ image ở local daemon hay từ image **đã đẩy lên registry**?
- File này mô tả `linux/amd64` hay `linux/arm64`? Có thể dùng chung khi hai image cài package khác nhau không?
- Tag `:2.4.0` còn trỏ tới cùng image lúc scan không?
- Digest trong báo cáo là digest của **index đa kiến trúc**, manifest của một kiến trúc, config JSON hay chính file SBOM?
- Khi Kubernetes chạy trên node ARM64, bằng chứng nào chứng minh scanner đã kiểm tra thành phần ARM64?

**Nguyên tắc:** Định danh chính xác *đối tượng được quét* trước, sau đó mới gắn kết quả SBOM vào đối tượng đó. Đối với image đa kiến trúc, cần hiểu cả **root index** và **manifest theo platform**.

## 2. Mô hình OCI image: tag, index, manifest, config và SBOM

Một image nhiều kiến trúc thường được đẩy dưới cùng một tag. Registry lưu một **index** (Docker gọi là *manifest list* trong định dạng tương ứng). Index chứa các descriptor dẫn đến manifest của từng platform; mỗi manifest dẫn đến image config và các layer.

~~~mermaid
flowchart TB
    TAG["team/api:2.4.0<br/>tag có thể đổi đích"] --> IDX["Image index<br/>sha256:INDEX"]
    IDX -->|"linux/amd64"| A["Manifest amd64<br/>sha256:AMD"]
    IDX -->|"linux/arm64"| B["Manifest arm64<br/>sha256:ARM"]
    IDX -.->|"attestation descriptor"| X["Manifest dữ liệu<br/>unknown/unknown"]
    A --> AC["Config amd64<br/>sha256:CONFIG_A"]
    A --> AL["Layers amd64"]
    B --> BC["Config arm64<br/>sha256:CONFIG_B"]
    B --> BL["Layers arm64"]
    SA["SBOM amd64"] -. "subject = sha256:AMD" .-> A
    SB["SBOM arm64"] -. "subject = sha256:ARM" .-> B
~~~

Trong sơ đồ, `sha256:INDEX`, `sha256:AMD` và `sha256:ARM` là **ký hiệu minh họa**, không phải digest sử dụng được. Trong bài lab, lệnh Docker sẽ lấy các digest thật của image công khai.

| Định danh | Đối tượng được băm/định danh | Sử dụng đúng | Lỗi phổ biến |
| --- | --- | --- | --- |
| **Tag** như `team/api:2.4.0` | Tên tham chiếu đến một manifest hoặc index tại thời điểm truy vấn | Tìm bản phát hành thân thiện với người dùng; khóa tag bằng policy nếu cần | Coi tag luôn bất biến, scan lúc sáng rồi deploy lúc chiều mà không đối chiếu digest |
| **Index digest** `sha256:INDEX` | Nội dung JSON image index/manifest list | Pin tập manifest mà registry phân phối theo platform; chủ thể hợp lý cho SBOM tổng hợp có định nghĩa coverage | Dùng index digest làm bằng chứng duy nhất rằng đã quét mọi kiến trúc |
| **Platform manifest digest** `sha256:AMD` | JSON manifest chứa config/layer descriptor cho đúng platform | Gắn SBOM của root filesystem/package theo từng kiến trúc | Dùng SBOM amd64 cho arm64 hoặc nhầm manifest của `unknown/unknown` |
| **Config digest / image ID** | JSON cấu hình image: OS/arch, Env, Cmd, rootfs diffIDs… | Phân tích cấu hình, lịch sử image; đối chiếu phụ trợ | Gắn SBOM vào `docker image inspect .Id` rồi gọi nó là registry manifest digest |
| **SBOM file hash** | Byte của một file SPDX/CycloneDX | Kiểm tra file SBOM có bị thay đổi sau khi tạo | Coi file hash chứng minh tự động rằng SBOM thuộc image digest được ghi trên file |
| **Artifact/attestation digest** | Bản thân artifact chữ ký hoặc attestation lưu trong registry | Xác minh tính toàn vẹn và danh tính người lập SBOM, subject đã được ký | Nhầm digest của SBOM artifact với digest image mà SBOM mô tả |

### Digest khác nhau vì đối tượng khác nhau

Giả sử index có digest `I` và chứa hai manifest `M_amd64`, `M_arm64`. Tại runtime, node AMD64 sẽ chọn manifest phù hợp, node ARM64 chọn manifest khác. Thường có:

~~~text
registry.example.invalid/team/api:2.4.0
  -> sha256:<INDEX_DIGEST>             # tham chiếu root
      -> linux/amd64 sha256:<AMD64_MANIFEST_DIGEST>
      -> linux/arm64 sha256:<ARM64_MANIFEST_DIGEST>
~~~

Ba giá trị trên **đều có vai trò**, nhưng không bằng nhau. Một image đơn kiến trúc có thể được tag trỏ trực tiếp tới manifest, không có index trung gian. Hãy kiểm tra media type trước khi giả định luôn có `.manifests[]`.

### Sự khác nhau giữa `linux/arm` và `linux/arm64`

Platform thường được biểu diễn `os/architecture[/variant]`. Ví dụ:

- `linux/amd64`: x86-64.
- `linux/arm64` hoặc `linux/arm64/v8`: ARM 64-bit; việc descriptor ghi variant tùy nguồn image.
- `linux/arm/v7`: ARM 32-bit, **khác** ARM64.
- `windows/amd64`: cùng kiến trúc CPU với Linux AMD64 nhưng hệ điều hành khác; không thể tái sử dụng SBOM chỉ dựa vào `architecture`.

Đối với image Windows, version OS và thuộc tính platform có thể quan trọng; đối với ARM, variant cũng quan trọng. Khi index chứa nhiều descriptor khớp sơ bộ một kiến trúc, policy nên yêu cầu xác định đủ `os/arch/variant` và fail nếu lựa chọn không duy nhất.

## 3. SBOM cần được gắn vào *subject* có thể kiểm tra

SBOM là danh sách thành phần phần mềm, version, package URL (purl), license và quan hệ phụ thuộc theo mức độ công cụ thu thập được. Hai định dạng phổ biến:

- **SPDX**: mô hình tài liệu và quan hệ giữa package/file/dependency; xuất dưới dạng JSON hoặc các biểu diễn khác.
- **CycloneDX**: danh sách component và dependency, metadata, công cụ tạo và các trường mở rộng theo phiên bản định dạng.

Cả hai có thể hữu ích cho kiểm kê, quét CVE, kiểm soát license và điều tra sự cố. Nhưng **một file JSON hợp lệ về schema chưa tự chứng minh được nó được tạo từ image đang deploy**.

Đề xuất lưu *subject contract* đi cùng SBOM:

| Trường cần lưu | Ví dụ / ý nghĩa |
| --- | --- |
| Repository | `registry.example.invalid/team/api`; không chỉ lưu tag |
| Root index ref | `repository@sha256:INDEX`, nếu image có index |
| Subject manifest ref | `repository@sha256:AMD64_MANIFEST` cho SBOM AMD64 |
| Platform | `os=linux, architecture=amd64, variant=(rỗng)` |
| SBOM format | `SPDX-2.3 JSON` hoặc CycloneDX version cụ thể |
| Tài liệu SBOM | Vị trí lưu, SHA-256 của chính file, tool/version/config quét |
| Build identity | Commit, pipeline/job ID, builder, thời điểm, policy |
| Attestation/signature | Subject digest được ký, danh tính bên tạo, cách xác minh |

**Tối thiểu:** Từ một image digest và platform đang chạy, tổ chức phải tìm được đúng SBOM; ngược lại, từ một SBOM phải truy được image digest, platform và bằng chứng người phát hành đã kiểm soát khâu tạo tài liệu.

### Liên kết khai báo và liên kết có chứng thực

Có ba mức độ bằng chứng khác nhau:

1. **Tên file chứa digest**, ví dụ `api-amd64-sha256-abc.spdx.json`: dễ phân loại, nhưng có thể đặt sai hoặc bị thay thế.
2. **File ánh xạ SBOM ↔ digest/platform** lưu kèm hash: kiểm tra được tính nhất quán giữa các trường, nhưng ai có quyền ghi file vẫn có thể sửa đồng thời cả mapping và SBOM.
3. **OCI artifact/referrer hoặc in-toto attestation đã ký** gắn một *subject* là digest của image/manifest: có thể xác minh thông điệp và danh tính người ký theo policy; đây là lựa chọn mạnh hơn trong chuỗi cung ứng.

Không đánh đồng bước 2 với bước 3. Chữ ký **không** khẳng định danh sách package hoàn chỉnh hoặc image không có CVE; nó giúp xác thực *ai đã tuyên bố điều gì về artifact nào*, nếu chuỗi tin cậy và chính sách verify đúng.

## 4. Các kiểu “gắn nhầm SBOM” thường gặp

| Tình huống | Điều sai xảy ra | Cách phát hiện/khắc phục |
| --- | --- | --- |
| Tạo SBOM từ `:latest`, deploy tag sau vài giờ | Tag đã trỏ sang digest khác | Pin digest ngay sau build/push; generate và deploy từ chính digest được phê duyệt |
| Dùng `syft repo:tag` mặc định trên máy AMD64 | Tool có thể chọn image AMD64, trong khi workload chạy ARM64 | Chọn manifest digest theo platform hoặc đặt platform tường minh; kiểm tra index |
| Dùng hash từ `docker image inspect .Id` để so với OCI manifest digest | Config digest bị nhận nhầm thành manifest digest | Lấy digest từ registry/index qua `imagetools inspect`; so đúng loại đối tượng |
| Quét chỉ một platform rồi đính SBOM vào root index mà tuyên bố “đã quét hết” | Thiếu package/phiên bản riêng của platform khác | Gắn per-platform SBOM hoặc SBOM tổng hợp có chứng minh coverage của mọi leaf manifest |
| Tính index entries bằng cách đếm tất cả `.manifests[]` | Descriptor attestation `unknown/unknown` bị tính là runnable platform | Lọc `platform.os/architecture`, kiểm tra annotation `vnd.docker.reference.type` |
| Có 2 manifest ARM cùng arch nhưng khác variant | Script chọn kết quả đầu tiên tùy thứ tự | So khớp `os/arch/variant` và từ chối nếu không duy nhất |
| SBOM lấy từ source tree thay vì image cuối | Package OS và dependency trong base image không có mặt; builder có thể thay artifact | Tạo SBOM từ image đã phát hành; SBOM source chỉ là bổ sung |
| Image được rebuild cùng commit/tag | Dockerfile, base image, timestamps hoặc dependency khiến digest thay | Mỗi digest mới là artifact mới; regenerate/reverify SBOM theo đúng artifact |
| Registry không giữ artifact attestation hoặc bị GC | Link SBOM mất dù image còn | Kiểm tra chức năng referrers, retention, quyền đọc, theo dõi hậu phát hành |
| Chỉ so số lượng package giữa hai SBOM | Hai platform có số lượng bằng nhau nhưng nội dung khác | So package/version/purl và subject digest; không dùng count làm chứng cứ nhận dạng |

## 5. Quy trình chuẩn để phát hành SBOM của image đa kiến trúc

~~~mermaid
flowchart LR
  SRC["Commit đã review"] --> BUILD["Buildx build & push<br/>linux/amd64, linux/arm64"]
  BUILD --> IDX["Khóa index digest<br/>I"]
  IDX --> M1["Resolve manifest<br/>M_amd64"]
  IDX --> M2["Resolve manifest<br/>M_arm64"]
  M1 --> S1["Scan chính M_amd64<br/>SBOM-A"]
  M2 --> S2["Scan chính M_arm64<br/>SBOM-B"]
  S1 --> A1["Gắn/attest<br/>subject=M_amd64"]
  S2 --> A2["Gắn/attest<br/>subject=M_arm64"]
  A1 --> GATE["Verify subject, signer,<br/>platform, coverage"]
  A2 --> GATE
  IDX --> GATE
  GATE --> DEPLOY["Deploy theo I<br/>và kiểm tra platform runtime"]
~~~

### Năm ràng buộc vận hành

1. **Khóa root sớm:** Sau khi push thành công, lấy **digest thật từ registry**, lưu repository + digest; mọi bước downstream tham chiếu `repo@sha256:...`. Tag chỉ dùng để tìm bản phát hành.
2. **Duyệt index:** Đọc các descriptor runnable theo `os/arch/variant`; với mỗi platform bắt buộc phải có **một manifest digest xác định**. Attestation descriptor không được coi là runtime image.
3. **Quét theo manifest:** Tạo SBOM từ image registry tham chiếu đúng leaf manifest digest, không dựa vào default platform của máy quét.
4. **Gắn subject và verify:** Tài liệu SBOM và chứng thực phải trỏ tới manifest digest tương ứng. Nếu dùng root-level SBOM, policy phải nêu rõ nó tổng hợp những manifest nào, nguồn dữ liệu và cách kiểm tra completeness.
5. **Gắn với runtime:** Theo dõi các platform được triển khai thực tế, đối chiếu index digest đã phê duyệt và manifest tương ứng; áp dụng lại khi rollout thay image, architecture hoặc registry.

## 6. Lab A — lấy đúng image digest và hai platform manifest

**Mục tiêu:** Từ một tag image nhiều kiến trúc trong registry, cố định root index digest, trích đúng hai manifest `linux/amd64` và `linux/arm64` và bỏ qua descriptor attestation. Lab **không ghi** vào registry và không cần xây image.

**Yêu cầu:** Bash (Linux/macOS/WSL/Git Bash), Docker CLI có Buildx, quyền truy cập registry công khai và `jq`. Ví dụ dùng `docker.io/library/alpine:3.21`; tag có thể thay đổi theo thời gian nhưng việc **pin lại digest ở đầu lab** giữ nguyên đối tượng trong các bước sau. Các lệnh chạy trong một **thư mục thực hành riêng**, không áp dụng vào repo chứa secrets.

### Bước 1. Ghi lại index digest của đúng tag tại thời điểm làm bài

~~~bash
set -euo pipefail
mkdir -p sbom-platform-lab
cd sbom-platform-lab

REPO="docker.io/library/alpine"
TAG="$REPO:3.21"

# Docker trả về Digest của đối tượng root đang được tag trỏ tới.
docker buildx imagetools inspect "$TAG"
INDEX_DIGEST="$(
  docker buildx imagetools inspect "$TAG" |
  awk '$1 == "Digest:" {print $2; exit}'
)"

[[ "$INDEX_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]] ||
  { echo "Khong doc duoc index digest hop le" >&2; exit 1; }

INDEX_REF="$REPO@$INDEX_DIGEST"
printf 'ROOT_INDEX_REF=%s\n' "$INDEX_REF"

# Các bước sau chỉ truy vấn theo digest; tag có đổi cũng không ảnh hưởng.
docker buildx imagetools inspect --raw "$INDEX_REF" > index.json
jq -e '(.manifests | type) == "array"' index.json >/dev/null
~~~

**Kỳ vọng:** `INDEX_REF` có dạng `docker.io/library/alpine@sha256:<64hex>` và `index.json` chứa `manifests[]`. Nếu trả về manifest đơn không có `.manifests[]`, bước kiểm tra sẽ fail: đó là tín hiệu cần chuyển sang luồng image đơn kiến trúc, **không** tự đoán index.

### Bước 2. Quan sát platform và các descriptor phụ

~~~bash
jq -r '
  .manifests[] |
  [
    (.platform.os // "unknown"),
    (.platform.architecture // "unknown"),
    (.platform.variant // "-"),
    .digest,
    (.annotations["vnd.docker.reference.type"] // "-")
  ] | @tsv
' index.json
~~~

**Kỳ vọng:** Ít nhất có `linux amd64` và `linux arm64`. Nếu có dòng `unknown unknown` gắn annotation `attestation-manifest`, đó là metadata build chứ không phải manifest OS/architecture để chạy. Không cộng nó vào mẫu số “tổng platform đã quét”.

### Bước 3. Chọn đúng manifest và từ chối kết quả mơ hồ

~~~bash
pick_manifest() {
  local arch="$1"
  jq -er --arg arch "$arch" '
    [
      .manifests[]
      | select(
          (.platform.os // "") == "linux"
          and (.platform.architecture // "") == $arch
          and (.annotations["vnd.docker.reference.type"] // "") != "attestation-manifest"
        )
      | .digest
    ]
    | if length == 1 then .[0]
      else error("Platform khong ton tai hoac co nhieu manifest phu hop")
      end
  ' index.json
}

AMD64_DIGEST="$(pick_manifest amd64)"
ARM64_DIGEST="$(pick_manifest arm64)"
AMD64_REF="$REPO@$AMD64_DIGEST"
ARM64_REF="$REPO@$ARM64_DIGEST"

printf 'INDEX   %s\nAMD64   %s\nARM64   %s\n' \
  "$INDEX_DIGEST" "$AMD64_DIGEST" "$ARM64_DIGEST"

# Xác nhận mỗi digest trỏ tới manifest chứa layers/config.
docker buildx imagetools inspect --raw "$AMD64_REF" |
  jq -e '(.schemaVersion == 2) and ((.layers | type) == "array")' >/dev/null
docker buildx imagetools inspect --raw "$ARM64_REF" |
  jq -e '(.schemaVersion == 2) and ((.layers | type) == "array")' >/dev/null
~~~

**Kỳ vọng:** Hai biến `AMD64_DIGEST` và `ARM64_DIGEST` đều hợp lệ và **khác nhau** đối với các manifest riêng của Alpine. Việc kiểm tra `.layers` giúp xác nhận tham chiếu tới image manifest thay vì root index; chỉ xem tên SHA-256 chưa biết nó trỏ đến đối tượng nào.

**Giới hạn ví dụ:** Hàm trên chọn mỗi `arch` một manifest trong phạm vi `linux`. Nếu tổ chức có nhiều variant cùng arch, thêm điều kiện variant và chính sách không mơ hồ; không sửa hàm thành `head -1` chỉ để làm job PASS.

## 7. Lab B — tạo SPDX SBOM riêng cho AMD64 và ARM64

**Mục tiêu:** Trên cùng một máy học viên, scan hai artifact khác nhau mà không phụ thuộc kiến trúc CPU của máy học. Cần cài **Syft** theo hướng dẫn chính thức và truy cập được registry. `--from registry` buộc công cụ lấy image từ registry thay vì âm thầm dùng image cùng tên trong Docker daemon local.

~~~bash
# Tiếp tục cùng Bash session Lab A:
syft version

syft --from registry "$AMD64_REF" \
  -o "spdx-json@2.3=sbom-linux-amd64.spdx.json"

syft --from registry "$ARM64_REF" \
  -o "spdx-json@2.3=sbom-linux-arm64.spdx.json"

# Kiểm tra cả hai SBOM đều là SPDX 2.3 và có mảng packages.
jq -e '
  .spdxVersion == "SPDX-2.3"
  and (.packages | type) == "array"
' sbom-linux-amd64.spdx.json >/dev/null

jq -e '
  .spdxVersion == "SPDX-2.3"
  and (.packages | type) == "array"
' sbom-linux-arm64.spdx.json >/dev/null

printf 'amd64 package count: '
jq '.packages | length' sbom-linux-amd64.spdx.json
printf 'arm64 package count: '
jq '.packages | length' sbom-linux-arm64.spdx.json
~~~

**Kết quả mong đợi:** Hai file SPDX JSON hợp lệ theo cấu trúc trên, được tạo trực tiếp từ **hai manifest digest**. Số package có thể bằng hoặc khác; **không** dùng sự khác biệt về count để chứng minh danh tính platform. Quan hệ giữa `AMD64_REF`, `ARM64_REF` và các file phải được giữ lại trong provenance/mapping và có chính sách xác minh.

**Có thể dùng CycloneDX:** Để tạo CycloneDX thay vì SPDX, sử dụng `-o "cyclonedx-json=sbom-linux-amd64.cdx.json"`. Phần kiểm tra cấu trúc thay bằng `jq -e '.bomFormat == "CycloneDX" and (.components | type) == "array"' ...`. Tên file hoặc định dạng khác nhau **không** làm thay đổi nguyên tắc pin subject.

### Bước 2. Tạo hồ sơ ánh xạ có hash của từng SBOM

Trong bài lab, một manifest có thể được lưu kèm file JSON ánh xạ:

~~~bash
AMD64_SBOM_SHA="$(sha256sum sbom-linux-amd64.spdx.json | awk '{print $1}')"
ARM64_SBOM_SHA="$(sha256sum sbom-linux-arm64.spdx.json | awk '{print $1}')"

jq -n \
  --arg repository "$REPO" \
  --arg index "$INDEX_DIGEST" \
  --arg amd64 "$AMD64_DIGEST" \
  --arg arm64 "$ARM64_DIGEST" \
  --arg amd64sbom "$AMD64_SBOM_SHA" \
  --arg arm64sbom "$ARM64_SBOM_SHA" \
  '{
    repository: $repository,
    indexDigest: $index,
    platforms: {
      "linux/amd64": {
        manifestDigest: $amd64,
        sbomFile: "sbom-linux-amd64.spdx.json",
        sbomSha256: $amd64sbom,
        format: "SPDX-2.3"
      },
      "linux/arm64": {
        manifestDigest: $arm64,
        sbomFile: "sbom-linux-arm64.spdx.json",
        sbomSha256: $arm64sbom,
        format: "SPDX-2.3"
      }
    }
  }' > sbom-map.json

jq . sbom-map.json
~~~

**Giải thích:** `sbom-map.json` dùng cho kiểm toán lab: nó ghi danh tính root index, leaf digest và hash file. Nhưng người sửa được `sbom-map.json` có thể viết khai báo sai. Trong pipeline phát hành, cần lưu mapping dưới quyền kiểm soát và/hoặc gắn **chứng thực được ký** tới digest image, không xem file mapping tự thân là bằng chứng mật mã.

### Bước 3. Kiểm chứng mapping so với index

~~~bash
test "$(jq -r '.indexDigest' sbom-map.json)" = "$INDEX_DIGEST"
test "$(jq -r '.platforms["linux/amd64"].manifestDigest' sbom-map.json)" \
  = "$AMD64_DIGEST"
test "$(jq -r '.platforms["linux/arm64"].manifestDigest' sbom-map.json)" \
  = "$ARM64_DIGEST"

test "$(jq -r '.platforms["linux/amd64"].sbomSha256' sbom-map.json)" \
  = "$(sha256sum sbom-linux-amd64.spdx.json | awk '{print $1}')"
test "$(jq -r '.platforms["linux/arm64"].sbomSha256' sbom-map.json)" \
  = "$(sha256sum sbom-linux-arm64.spdx.json | awk '{print $1}')"

echo "PASS: index, manifest mapping va SBOM file hashes khop"
~~~

**Kỳ vọng:** In `PASS`. Đây là **kiểm tra tính nhất quán của hồ sơ lab**: hàm `pick_manifest` đã đọc index từ digest root và SBOM được tạo bằng leaf references tương ứng. Muốn chứng thực nguồn gốc thực sự của SBOM cần cơ chế attestation/signature ở phần tiếp theo.

## 8. Lab C — cố ý gắn nhầm AMD64 vào ARM64 và quan sát CI từ chối

Để chứng minh cổng kiểm tra có tác dụng, tạo một ánh xạ *sai có chủ ý* chỉ từ dữ liệu lab (không sửa image, không upload):

~~~bash
jq --arg bad "$AMD64_DIGEST" \
  '.platforms["linux/arm64"].manifestDigest = $bad' \
  sbom-map.json > sbom-map-invalid.json

if test "$(jq -r '.platforms["linux/arm64"].manifestDigest' \
    sbom-map-invalid.json)" = "$ARM64_DIGEST"; then
  echo "UNEXPECTED_PASS" >&2
  exit 1
else
  echo "REJECTED_AS_EXPECTED: ARM64 bi gan digest AMD64"
fi
~~~

**Kỳ vọng:** `REJECTED_AS_EXPECTED`; giá trị subject trong mapping ARM64 không khớp với descriptor được index xác thực. Đây là lỗi rất dễ gặp nếu một script build dùng lại biến `DIGEST` hoặc copy nhầm SBOM giữa các job song song.

Một validator production nên so trực tiếp **nội dung index đọc lại theo root digest** với từng subject đã được ký trong attestation, không chỉ so với các biến shell hoặc file mapping có thể bị thay cùng lúc.

## 9. Gắn SBOM vào registry: subject, referrers và attestation

Để bên thứ ba tìm được SBOM sau khi image được push, có thể lưu SBOM như một **OCI artifact** liên kết với image bằng thuộc tính *subject*, truy vấn qua **OCI referrers**, hoặc tạo **in-toto/Sigstore attestation** có subject digest đã ký. Cách dùng chính xác phụ thuộc phiên bản tool và registry.

### 9.1. Một thông điệp attestation khái niệm

Ví dụ cấu trúc *minh họa* của in-toto Statement, **không** phải file có thể gửi thẳng cho mọi lệnh CLI:

~~~json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.invalid/team/api",
      "digest": {
        "sha256": "<64-HEX-CHARACTERS-OF-AMD64-MANIFEST>"
      }
    }
  ],
  "predicateType": "https://spdx.dev/Document",
  "predicate": {
    "note": "Illustrative placeholder for a validated SPDX document"
  }
}
~~~

Trong hệ thống thật, trường `subject.digest.sha256` cần là **64 ký tự hex của leaf manifest digest**, không có tiền tố `sha256:` trong giá trị hash. `predicate` phải mang tài liệu SBOM đúng schema đã chọn; block trên cố ý lược bớt và **không** thay thế dữ liệu SPDX.

Luồng quản trị thường là:

1. Lấy `repo@sha256:LEAF` từ index đã pin.
2. Scan chính leaf đó bằng công cụ đã ghi phiên bản/config; tạo SPDX/CycloneDX.
3. Tạo artifact hoặc attestation với **subject=LEAF** và platform từ descriptor gốc. Ký bằng identity CI được phê duyệt, ví dụ Sigstore/cosign theo chính sách tổ chức.
4. Lưu artifact/attestation cạnh image qua OCI referrers hoặc backend tương đương. Bảo đảm registry hỗ trợ việc truy vấn/giữ artifact và áp quyền đọc/retention.
5. Khi kiểm tra, lấy subject từ attestation đã xác thực, kiểm tra chữ ký, certificate/issuer và identity theo policy; so subject với leaf digest trong index, kiểm tra nội dung SBOM và policy coverage.

**Khác biệt cần nhớ:** Gắn một SBOM vào **index digest** có thể có nghĩa “bản tổng hợp cho nhiều platform”; gắn vào **leaf manifest** nghĩa “bản kiểm kê của một image platform cụ thể”. Nếu SBOM index-level được chấp nhận, cần ghi rõ danh sách platform leaf và digest được bao phủ, kèm bằng chứng rằng mọi leaf runnable đều đã được xử lý.

### 9.2. Descriptor `unknown/unknown` thường là gì?

BuildKit có thể lưu attestation dưới dạng manifest descriptor bổ sung ở root index, đặt platform `unknown/unknown` và annotation như:

~~~json
{
  "platform": {"os": "unknown", "architecture": "unknown"},
  "annotations": {
    "vnd.docker.reference.type": "attestation-manifest",
    "vnd.docker.reference.digest": "sha256:<LEAF-MANIFEST-DIGEST>"
  }
}
~~~

Annotation `vnd.docker.reference.digest` giúp liên hệ attestation tới leaf manifest được tham chiếu. Đó là cấu trúc lưu trữ của một kiểu exporter BuildKit, không phải quy tắc rằng **mọi** artifact đều mang cùng annotation. Do vậy, vừa cần parser dành cho loại artifact đang dùng, vừa phải không coi `unknown/unknown` là “kiến trúc cần chạy”.

### 9.3. Xác minh chữ ký liên quan thế nào?

Nếu dùng cosign/OCI referrers, việc kiểm tra tối thiểu cần trả lời:

- Chữ ký hoặc attestation còn nguyên vẹn, có certificate hoặc key khớp **danh tính CI được cho phép** không?
- Subject image digest trong phần được ký là **leaf digest** hay index digest? Điều đó có khớp chính sách từng platform không?
- Loại predicate, schema SBOM và generator có thuộc danh sách cho phép không?
- Có attestation cho **tất cả** manifest runnable trong index đã chốt không?
- Khi registry đổi tag, hệ thống còn truy xuất/verify được theo digest cũ không?

Không xây cổng xác minh bằng lệnh đơn thuần `cosign verify-attestation --type ...` rồi chỉ kiểm exit code nếu chưa kiểm **signer identity và subject**; cách diễn giải output/flags có thể khác theo phiên bản cosign. Kiểm tra cả hai điều kiện là trách nhiệm của policy.

## 10. Đối chiếu SBOM với workload Kubernetes

Khi deploy một root index digest, runtime chọn manifest theo hệ điều hành và kiến trúc node. Nếu image chạy trên hai kiến trúc khác nhau, team cần truy hồi SBOM tương ứng với **kiến trúc được chọn thực tế**.

### Kiểm tra yêu cầu triển khai và kiến trúc node

~~~bash
# Quan sát kiến trúc node; cần quyền đọc cluster phù hợp.
kubectl get nodes -L kubernetes.io/arch

# Quan sát pod/node/image/imageID ở namespace đang kiểm tra.
kubectl get pods -n production -o json |
  jq -r '
    .items[] as $pod
    | ($pod.status.containerStatuses // [])[]
    | [
        $pod.metadata.name,
        ($pod.spec.nodeName // "-"),
        .name,
        .image,
        (.imageID // "-")
      ] | @tsv
  '
~~~

**Cách đọc:** `.image` thường phản ánh tham chiếu image của workload; `.imageID` phản ánh định danh được runtime báo cáo. Định dạng và việc runtime báo **index digest hay leaf manifest digest** có thể khác giữa container runtime/phiên bản. **Không** mặc định cắt chuỗi `imageID` rồi coi luôn là manifest leaf. Phải đối chiếu với index trong registry, platform/node và bằng chứng runtime được hỗ trợ.

Với mục tiêu chống thay tag trong deploy, dùng tham chiếu digest đã phê duyệt:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          # Ví dụ cấu trúc; thay bằng digest root index thực tế.
          image: registry.example.invalid/team/api@sha256:<INDEX_DIGEST>
~~~

Kubernetes không tự hiểu các placeholder `<INDEX_DIGEST>`; trong manifest sản xuất phải thay bằng 64 hex hợp lệ. Việc pin index cho phép node ARM64/AMD64 chọn leaf phù hợp từ cùng một bản phát hành. Admission policy có thể yêu cầu image digest, attestation hợp lệ và SBOM coverage với platform được phép chạy, nhưng phải thiết kế cách truy vấn phù hợp với registry và runtime thực tế.

### Ma trận đối chiếu khi kiểm toán

| Nguồn bằng chứng | Cần thu thập | Điều kiện PASS |
| --- | --- | --- |
| Deployment/Pod spec | Repository + root digest được pin | Root digest thuộc release đã phê duyệt |
| Registry | Index JSON truy vấn theo root digest | Có descriptor hợp lệ cho OS/arch/variant đang chạy |
| Node/runtime | Node architecture, imageID và runtime metadata nếu có | Xác định hoặc kiểm chứng được leaf manifest mà node sử dụng |
| SBOM store/referrer | SBOM và attestation ứng với leaf digest | Subject/format/signer hợp lệ; hash và danh sách package đọc được |
| Policy/quét CVE | Kết quả quét từ SBOM hoặc image thuộc chính leaf đó | Không dùng kết quả của platform khác để tuyên bố đã kiểm tra |

## 11. Tích hợp vào CI/CD: cổng kiểm tra đầy đủ

Một pipeline release đa kiến trúc có thể xây dựng như sau:

~~~mermaid
flowchart TD
    R["Commit & Dockerfile đã review"] --> B["Buildx --platform<br/>--push"]
    B --> L["Resolve root index digest"]
    L --> P["Liệt kê runnable manifests<br/>loại attestation descriptors"]
    P --> W["Sinh SBOM từng leaf digest"]
    W --> A["Gắn ký subject leaf<br/>hoặc policy index coverage"]
    A --> V{"Verify: digest, platform,<br/>schema, signer, coverage?"}
    V -->|FAIL| STOP["Chặn promotion/deploy"]
    V -->|PASS| PROMOTE["Promote cùng digest<br/>không rebuild bằng tag"]
    PROMOTE --> K["Kubernetes policy & runtime check"]
~~~

### Các điều kiện cần fail closed

| Tình huống | Quyết định |
| --- | --- |
| Không đọc được index/manifest theo digest, registry timeout | **FAIL**; không coi thiếu dữ liệu là “không có lỗ hổng” |
| Index chứa platform bắt buộc nhưng không có SBOM cho leaf đó | **FAIL** |
| SBOM AMD64 được dùng cho ARM64 | **FAIL** dù package count giống nhau |
| Digest trong signed subject khác manifest digest từ index | **FAIL** |
| SBOM JSON hỏng, sai schema, thiếu thông tin thành phần theo policy | **FAIL** hoặc yêu cầu kiểm tra chuyên môn |
| Attestation signer không thuộc trust policy, chữ ký sai/hết hiệu lực kiểm chứng | **FAIL** |
| Có descriptor attestation `unknown/unknown` | Không yêu cầu SBOM riêng cho nó như runtime image; phân loại và xác minh dữ liệu attestation theo policy |
| Tag đổi nhưng root digest đã pin vẫn truy xuất được | Tiếp tục đánh giá **theo digest đã pin**; không tự đổi subject |
| SBOM đúng digest nhưng thiếu package do giới hạn scanner | Bổ sung quy tắc chất lượng và công cụ kiểm chứng; đúng digest **chưa** đủ để đảm bảo coverage |

### Ví dụ validation script theo index (khung logic)

Giả sử pipeline đã tạo `index.json` và `sbom-map.json` như lab; cổng đầu tiên kiểm tra mỗi platform bắt buộc có mapping khớp descriptor:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Chạy tại thư mục lab sau Lab A/B; biến root và registry
# phải được lấy từ kết quả build đã pin trong release CI.
for arch in amd64 arm64; do
  leaf="$(jq -er --arg arch "$arch" '
    [
      .manifests[]
      | select(
          (.platform.os // "") == "linux"
          and (.platform.architecture // "") == $arch
          and (.annotations["vnd.docker.reference.type"] // "") != "attestation-manifest"
        )
      | .digest
    ]
    | if length == 1 then .[0]
      else error("missing/ambiguous platform")
      end
  ' index.json)"
  mapped="$(jq -er --arg key "linux/$arch" \
    '.platforms[$key].manifestDigest' sbom-map.json)"

  test "$mapped" = "$leaf" || {
    echo "FAIL: mismatched $arch manifest digest" >&2
    exit 1
  }
done
echo "PASS: leaf digest maps to required platforms"
~~~

**Giới hạn của script:** Nó so mapping với index tại thời điểm chạy; chưa xác minh chữ ký/subject của attestation, chưa đảm bảo report SPDX thật được scan từ digest tương ứng, chưa kiểm toàn bộ platform ngoài danh sách `amd64 arm64` và chưa validate registry runtime. Pipeline production phải thêm các cổng đó. Nếu yêu cầu “mọi platform runnable” thì lặp qua **tập descriptor runnable trong index**, không hardcode đúng hai kiến trúc.

### Tài sản và dữ liệu nên lưu để truy vết

Giữ bản ghi dạng machine-readable gồm repository, root digest, danh sách leaf digests + `os/arch/variant`, SBOM URI/hash/schema, scanner tool/version/config, nguồn build, identity/kết quả xác minh attestation, timestamp, kết quả policy và chính digest đã triển khai. Các trường này phải được sinh từ nguồn kiểm soát và chống chỉnh sửa; không đưa credential của registry hoặc secret của build vào SBOM/log.

## 12. Vận hành: khi SBOM không tìm được hoặc digest lệch

**Tình huống 1 — scan ra SBOM nhưng không thấy trên registry.** Kiểm tra artifact có được publish không, registry có hỗ trợ OCI referrers/attestation layout hiện dùng không, công cụ truy vấn có đúng repository và subject digest không, quyền đọc/retention/GC ra sao. Không tự gắn file SBOM cũ vào digest mới để “lấp chỗ trống”.

**Tình huống 2 — CI có SBOM AMD64, node ARM64 đang chạy.** Tra index root đã deploy, chọn leaf ARM64, scan lại chính leaf đó hoặc tìm attestation tương ứng; nếu thiếu thì chặn promotion theo policy. Không dùng thông tin package AMD64 để giải quyết CVE ARM64.

**Tình huống 3 — tag được push đè.** So thời điểm scan với mapping tag→digest tại registry, rollout đang dùng root nào. Nếu digest mới xuất hiện, yêu cầu SBOM/attestation mới và đánh giá lại toàn bộ platform bắt buộc. SBOM cũ vẫn liên quan đến **digest cũ**, không tự đổi theo tag.

**Tình huống 4 — index có 4 descriptor nhưng chỉ 2 runnable.** Xem `platform`, media type và annotations. Nếu 2 descriptor còn lại là attestation `unknown/unknown`, có thể coverage đạt 2/2 runtime manifests; tuy nhiên vẫn cần verify attestation như dữ liệu bảo mật, không bỏ qua hoàn toàn.

**Tình huống 5 — scan thành công, nhưng SBOM không có package.** Một rootfs tối giản/distroless có thể rất ít hoặc không có package được công cụ nhận diện; cũng có thể do scanner lỗi, loại trừ, thiếu quyền hoặc format không hỗ trợ. Xem logs và config, so nguồn OS/language và tiêu chí coverage của tổ chức; không coi mảng rỗng là bằng chứng không có thành phần.

### Checklist phát hành

| Mục | PASS khi |
| --- | --- |
| Root identity | Đã chốt `repository@sha256:INDEX` hoặc manifest đơn đúng từ registry |
| Runnable manifests | Mọi OS/arch/variant được phép có descriptor cụ thể, không mơ hồ |
| Attestation descriptors | Đã phân biệt đúng khỏi platform runtime |
| SBOM generation | Mỗi leaf bắt buộc được scan theo digest; tool, version, config được ghi nhận |
| Format/schema | SPDX/CycloneDX hợp lệ và đủ trường theo policy |
| Subject | Digest được ghi/ký trong bằng chứng trùng leaf digest cần quét |
| Trust | Chữ ký/danh tính người tạo, registry và lưu trữ artifact vượt qua chính sách |
| Completeness | Tỉ lệ runnable leaf có SBOM hợp lệ = 100% theo phạm vi release |
| CVE/license | Kết quả kiểm tra áp dụng đúng SBOM của leaf tương ứng |
| Deployment | Root digest trên workload là digest đã phê duyệt; kiểm tra platform node |
| Rebuild/retag | Digest đổi → phát hành/verify lại SBOM; không tái dùng SBOM bằng tên tag |

## 13. Bài tập tình huống và tự đánh giá

**Câu 1.** Docker image index có `linux/amd64` = `sha256:A`, `linux/arm64` = `sha256:B`, và một attestation `unknown/unknown`. Team có một SPDX SBOM được scan từ `sha256:A` và gắn vào index. Đã đáp ứng coverage đa kiến trúc chưa?

**Câu 2.** Build pipeline chạy `docker buildx build --platform linux/amd64,linux/arm64 --push -t repo/app:1.0 .`. Nhân viên bảo mật dùng `docker image inspect repo/app:1.0 --format '{{.Id}}'` rồi gắn SBOM vào hash trả về. Có chắc đây là index hoặc manifest digest trên registry không?

**Câu 3.** Hai platform có cùng số package, version trông giống nhau. Có thể chỉ giữ một SBOM không?

**Câu 4.** Vì sao SBOM có trường `name` là `repo/app:1.0` vẫn chưa đủ để một bên thứ ba tin rằng nó thuộc image đang chạy?

**Câu 5.** Kubernetes Pod trên node `linux/arm64` cho biết `imageID` khác root index digest. Đây có phải lỗi bảo mật chắc chắn không?

**Câu 6.** Một signed attestation có subject digest khớp leaf manifest và chữ ký hợp lệ. Điều đó có chứng minh SBOM đã liệt kê mọi binary/package của image không?

### Đáp án gợi ý

1. **Chưa.** SBOM chỉ mô tả AMD64, còn ARM64 chưa có bằng chứng; attestation `unknown/unknown` không phải một runtime platform.
2. **Không.** `.Id` thường là config digest của image local và không thể mặc định dùng làm registry index/leaf manifest digest.
3. **Không thể kết luận.** Số lượng giống nhau không chứng minh cùng file/package; cần kiểm chứng cả hai manifest hoặc có SBOM tổng hợp chứng minh coverage chính xác.
4. Tag có thể thay đổi và tên file tự khai báo có thể giả mạo; phải dùng subject digest và cơ chế integrity/authenticity được kiểm chứng.
5. **Không chắc.** Runtime có thể báo leaf digest/config ID theo cách riêng; cần đối chiếu index/platform/runtime thực tế.
6. **Không.** Chữ ký bảo đảm tuyên bố có nguồn kiểm chứng, còn độ đầy đủ phụ thuộc phương pháp scan, nguồn dữ liệu và chất lượng công cụ.

## 14. Tài liệu tham khảo

- [OCI Image Specification — Image Index](https://github.com/opencontainers/image-spec/blob/main/image-index.md): descriptors, manifest list, các thuộc tính platform.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec/blob/main/spec.md): phân phối và truy vấn image/artifact theo digest.
- [OCI Image Specification — Image Manifest](https://github.com/opencontainers/image-spec/blob/main/manifest.md): config và layers trong leaf manifest.
- [Docker Docs — buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): `--raw`, inspect index/manifest và descriptor theo platform.
- [Docker Docs — Image attestation storage](https://docs.docker.com/build/metadata/attestations/attestation-storage/): cách BuildKit lưu attestations trong index, descriptor `unknown/unknown` và annotation tham chiếu.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance attestations và lưu trữ khi push.
- [Anchore Syft — Supported Scan Targets](https://oss.anchore.com/docs/guides/sbom/scan-targets/): `--from registry`, cách chọn nguồn image và nền tảng.
- [Anchore Syft — Output Formats](https://oss.anchore.com/docs/guides/sbom/formats/): SPDX JSON, CycloneDX JSON, version định dạng.
- [Sigstore cosign](https://docs.sigstore.dev/cosign/): ký, attestation và xác minh danh tính người phát hành.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, image digests và cơ chế pull.

**Điều cần nhớ:** Một SBOM đúng định dạng chỉ trở thành bằng chứng đáng sử dụng khi có thể trả lời chính xác **“SBOM của repo nào, root index nào, leaf manifest digest nào, platform nào, do ai tạo và xác minh bằng gì?”**. Với image đa kiến trúc, hãy pin root digest, liệt kê leaf manifests runnable, tạo hoặc thu thập SBOM cho từng platform, gắn subject/attestation có thể verify và đối chiếu với artifact Kubernetes thực sự triển khai.
