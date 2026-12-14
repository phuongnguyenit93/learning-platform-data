# Image đa nền tảng và kiểm tra chính sách theo hệ điều hành

Một registry có thể chứa **một thẻ image nhưng nhiều bản triển khai khác nhau**. Khi Deployment dùng `registry.example.test/payments/api:2.4`, node Linux amd64 có thể pull một image manifest khác node Linux arm64; node Windows có thể chọn một image Windows khác nếu image index có entry tương ứng. Cùng một tag không đồng nghĩa các node chạy cùng filesystem, cùng thư viện, cùng OS, cùng cấu hình user hoặc cùng tập CVE. Một pipeline chỉ scan `linux/amd64` rồi thông báo “image đã đạt security gate” có thể bỏ sót biến thể `linux/arm64` hoặc `windows/amd64` chưa được rà soát.

Bài học **“Image đa nền tảng và kiểm tra chính sách theo hệ điều hành”** thuộc chương **Môi trường đặc thù** của module `DEVSECOPS_CONTAINER_SECURITY`. Module hướng tới bảo mật container xuyên suốt build, phân phối và runtime: image design, vulnerability scanning, SBOM, registry, Linux privilege, secrets, Kubernetes Pod policies, monitoring và incident response. Trong môi trường đa OS/architecture, những kiểm soát này phải được **đánh giá cho từng biến thể có thể chạy**, không chỉ áp một baseline Linux lên cả Windows hoặc chỉ tin nhãn tag đa nền tảng.

> **Nguyên tắc chính:** xét image theo chuỗi `source → build target → image index → child manifest → cấu hình image → node/kubelet/runtime → chính sách OS → bằng chứng runtime`. Muốn tuyên bố “đủ an toàn để phát hành”, cần biết **tập platform được phép, đủ child digests, SBOM/scan của từng biến thể, chính sách tương thích OS, attestation và cách scheduler chọn node**.

Các ví dụ image `registry.example.test`, digest, thông số Windows build và kết quả kiểm tra đều là **giả định để học**. Không sử dụng thông tin đăng nhập registry thật, không đẩy image tới production, không khởi chạy Pod privileged/HostProcess hoặc sửa cấu hình node. Lệnh/lab được thực hiện **chỉ trên máy hoặc cluster sandbox được cấp quyền**. Những khác biệt Kubernetes/Windows, OCI annotations và công cụ scanning phải được xác minh theo phiên bản thực trước khi dùng trong CI production.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích `os/architecture/variant`, `os.version`, `os.features` và phân biệt OCI image index với child image manifest, image config và tag.
2. Phân biệt **index digest** với **digest của từng platform manifest**; nhận ra một tag có thể tham chiếu nhiều root filesystems/cấu hình khác nhau.
3. Biết vì sao container không tự mang kernel, và tại sao Linux/Windows, amd64/arm64, Windows host/base image cần ràng buộc tương thích.
4. Kiểm image đa nền tảng bằng `docker buildx imagetools inspect`/`--raw` hoặc công cụ registry tương đương mà không cần pull/run image.
5. Thiết kế build matrix đa nền tảng an toàn, pin base images, tránh lỗi sử dụng `BUILDPLATFORM`/`TARGETPLATFORM`, cross-compilation và QEMU/emulation.
6. Tạo quy trình **platform-specific SBOM, CVE scanning, signature/provenance, exceptions** và chặn phát hành khi một platform chưa đạt.
7. So sánh Linux seccomp/SELinux/AppArmor/capabilities với Windows ACL, `runAsUserName`, gMSA, HostProcess và bảo vệ Secrets trên node Windows.
8. Định nghĩa Pod `spec.os.name`, `nodeSelector`, Windows build label và chính sách admission phù hợp: OS field **không** tự điều phối scheduling.
9. Đánh giá Pod Security Standards và policy-as-code có phân nhánh Windows/Linux, không yêu cầu trường Linux không hỗ trợ trên Windows.
10. Xác minh **đúng child digest đang chạy** trên từng node OS/architecture, ghi evidence và thiết kế rollback khi rollout không tương thích.
11. Thực hiện các lab read-only/offline an toàn, điều tra lỗi multi-arch và hoàn thành checklist release/production.

## 1. Bài toán bảo mật của image đa nền tảng

### 1.1. Một tag có thể chỉ tới một “bộ chọn” image

Image đơn nền tảng có thể tham chiếu trực tiếp một image manifest. Image đa nền tảng thường có một **OCI image index** hoặc **Docker manifest list**, là đối tượng mô tả nhiều manifest con. Runtime/registry client chọn manifest con phù hợp OS/kiến trúc/variant của node và cấu hình pull.

~~~mermaid
flowchart TD
  TAG["registry.example.test/team/api:2.4"]
  INDEX["OCI index digest sha256:INDEX"]
  A["child sha256:AMD64 • linux/amd64"]
  B["child sha256:ARM64 • linux/arm64"]
  C["child sha256:WIN • windows/amd64 + os.version"]
  N1["Linux amd64 node"]
  N2["Linux arm64 node"]
  N3["Windows amd64 node"]
  TAG --> INDEX
  INDEX --> A --> N1
  INDEX --> B --> N2
  INDEX --> C --> N3
~~~

Các digest trên sơ đồ là **ký hiệu**, không phải giá trị hash. Một index cũng có thể chứa các descriptor liên quan attestations/referrers hoặc nested indexes; một entry `unknown/unknown` của công cụ inspection **không đương nhiên là image có thể chạy**.

### 1.2. Vì sao kiểm một platform là chưa đủ?

| Khía cạnh | Linux amd64 | Linux arm64 | Windows amd64 |
| --- | --- | --- | --- |
| Binary/ABI | ELF x86-64, glibc/musl tùy image | ELF AArch64, library/native modules riêng | PE/Win32, Windows base libraries |
| Base image | Alpine, Debian, Ubuntu, distroless... | Có thể dùng distro tương tự nhưng child digest khác | Nano Server, Server Core, Windows Server image... |
| OS vulnerability scope | Linux userland packages + kernel/node considerations | Package/architecture khác; kernel/node riêng | Windows base image + Windows host patch/build alignment |
| Runtime controls | UID/GID, capabilities, seccomp, LSM | Tương tự Linux nhưng host/kernel/arch khác | ContainerUser/Administrator, ACL, Windows-specific options |
| Scheduling | Linux x86-64 node | Linux ARM64 node | Windows-compatible node/build |
| Failure examples | Vulnerable amd64-only binary | Thiếu native ARM artifact, `exec format error` | `hcsshim`/OS version incompatibility, missing Windows base match |

Container dùng **kernel của host**, không tự khởi động một kernel hoàn chỉnh như VM. Linux image thông thường không chạy trực tiếp bằng Windows container runtime trên Windows node và ngược lại; Docker Desktop có VM hỗ trợ các chế độ khác nhau, không phải bằng chứng kubelet Windows có thể chạy Linux image trên Windows node.

### 1.3. Ba câu hỏi quyết định phạm vi review

1. **Được công bố:** index chứa những platform descriptors nào và tag/digest nào được ký?
2. **Được phép:** tổ chức hỗ trợ/cho phép những OS, architecture, Windows build, runtime và node pools nào?
3. **Thực sự chạy:** mỗi Pod/node đã chọn child manifest digest nào, kubelet/container runtime và policy nào áp dụng?

Nếu thiếu một trong ba, đánh giá “image đã scan” chưa đủ để kết luận toàn bộ artifact an toàn.

## 2. Thuật ngữ OCI image index và manifest list

### 2.1. Bốn lớp cần phân biệt

| Lớp | Thể hiện | Vai trò bảo mật |
| --- | --- | --- |
| **Tag** | `team/api:2.4` | Tên tham chiếu có thể thay đổi; không phải bằng chứng bất biến |
| **Image index / manifest list** | `sha256:<INDEX_DIGEST>` | Danh mục descriptors cho các platform; digest của index |
| **Child image manifest** | `sha256:<CHILD_DIGEST>` | Tham chiếu config và layers của một image biến thể |
| **Image config + layers** | Config architecture/OS, entrypoint, user và filesystem layers | Cho biết runtime defaults/package/binary actual của biến thể |

**Digest của index khác digest của child.** Pin `repository@sha256:<INDEX_DIGEST>` giữ nguyên tập descriptors/bản phát hành; node vẫn giải quyết entry tương thích và chạy child digest của platform đó. Pin child digest chỉ tới đúng một biến thể, có thể giảm portability khi workload được schedule lên architecture/OS khác.

### 2.2. Media types thường gặp

- OCI index: `application/vnd.oci.image.index.v1+json`.
- OCI image manifest: `application/vnd.oci.image.manifest.v1+json`.
- Docker manifest list: `application/vnd.docker.distribution.manifest.list.v2+json`.
- Docker image manifest v2: `application/vnd.docker.distribution.manifest.v2+json`.

Registry/client có thể chuyển đổi biểu diễn hoặc xử lý media types khác tùy API negotiation; digest phụ thuộc **bytes của đối tượng**, nên khi promotion phải kiểm digest thực thay vì suy từ cùng tên tag.

### 2.3. Trường `platform` của index descriptor

Theo OCI image index spec:

- `os`: hệ điều hành mục tiêu, ví dụ `linux` hoặc `windows`.
- `architecture`: CPU architecture, ví dụ `amd64`, `arm64`, `arm`, `ppc64le`.
- `variant`: biến thể kiến trúc tùy chọn, ví dụ `arm/v7`, `arm64/v8`.
- `os.version`: version OS mục tiêu tùy chọn, đặc biệt quan trọng khi Windows host/image compatibility cần match.
- `os.features`: các OS capabilities bắt buộc được biểu diễn theo image spec.

`platform` của descriptor có thể vắng mặt ở artifact/index không phải platform-specific; đừng coi mọi descriptor không có platform là một image an toàn được miễn kiểm. Với runnable child manifest, so sánh descriptor platform với config bên trong để phát hiện sai lệch.

### 2.4. JSON minh họa cấu trúc index

~~~json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      "size": 2048,
      "platform": {"os": "linux", "architecture": "amd64"}
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
      "size": 2050,
      "platform": {"os": "linux", "architecture": "arm64", "variant": "v8"}
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
      "size": 3050,
      "platform": {
        "os": "windows",
        "architecture": "amd64",
        "os.version": "10.0.20348.0"
      }
    }
  ]
}
~~~

**Chỉ là fixture học tập**: ba chuỗi digest `aaaa...`/`bbbb...`/`cccc...` không tham chiếu registry image thật; `size` cũng giả định. Windows `os.version` trong ví dụ **không** chứng minh mức patch/build tương thích production: hãy dùng base image và host thực tế theo tài liệu Microsoft/Kubernetes tương ứng.

### 2.5. Index digest không phải bằng chứng quét tất cả children

Một chữ ký thành công trên index digest có thể chứng minh index bytes được bên ký phê duyệt, **nhưng không tự chứng minh từng child image không có CVE hay có SBOM**. Ngược lại, quét/ ký một child amd64 không có nghĩa child arm64/Windows đã qua gate. Cần giữ mapping:

~~~text
Release tag -> immutable index digest
  -> expected platform tuple
  -> child manifest digest
  -> image config + layers digest
  -> SBOM/provenance/signature/scanning evidence
  -> policy decision for that platform
~~~

## 3. Tương thích platform và OS là precondition của an toàn

### 3.1. OS và architecture không hoán đổi tự động

Một binary build cho `amd64` thông thường không thực thi trực tiếp trên `arm64`; có thể dùng emulation trong builder/runtime khi được cấu hình, nhưng **không giả định** mọi production node có QEMU. Một Windows base image không tương thích với Linux kernel/node. Image index là **metadata chọn biến thể**, không phải cơ chế chuyển đổi binary trong lúc pull.

### 3.2. Architecture, variant và ABI

Ở Linux, container có thể chứa binary được compile tĩnh hoặc liên kết động; rủi ro theo platform gồm:

- Native extension chỉ được build cho `amd64` nhưng đóng gói vào `arm64`.
- Binary được cross-compile nhưng dùng sai `GOARCH`/`CGO_ENABLED` hoặc sai libc ABI.
- CPU feature baseline `amd64/v3` hay ARM variant vượt quá node thực, gây `Illegal instruction`.
- Các dependencies có package/version khác theo architecture, làm SBOM/CVE khác nhau.
- Build cache/cross-stage `COPY` vô tình chép binary của build host thay vì target.

Metadata `architecture=arm64` không chứng minh layer chứa binary arm64: kiểm binary provenance/ABI và test startup trên node/runner thật nếu hệ thống quan trọng.

### 3.3. Windows có thêm ràng buộc phiên bản kernel/image

Windows containers có các quy tắc tương thích base image và host kernel nghiêm ngặt; Kubernetes Windows thường chạy container theo **process isolation**, không hỗ trợ Hyper-V isolation cho Windows Pods theo upstream docs. Khi dùng nhiều Windows Server releases, cần kiểm **`os.version`, base image tag/build, node OS build và compatibility matrix**. Trên Kubernetes, label `node.kubernetes.io/windows-build` hỗ trợ match build (ví dụ `10.0.20348` cho Windows Server 2022), nhưng patch-level/hotfix compatibility cần xem tài liệu từng release.

### 3.4. “Windows container” không đồng nghĩa “HostProcess”

Windows HostProcess Pods dành cho tác vụ quản trị host có đặc quyền rất mạnh và trust boundary khác Windows application Pods thông thường. Nó không phải lựa chọn mặc định để “chữa” lỗi image Windows không chạy. Không tạo HostProcess demo trên shared cluster. Bài học chỉ trình bày cơ chế và policy kiểm soát, không cấp quyền thực thi host.

### 3.5. Tập platform được phép là chính sách, không phải mọi platform khả dụng

Ví dụ tổ chức có:

~~~yaml
# PSEUDOCONFIG cho CI policy, không phải Kubernetes API object.
release: payments-api
allowedPlatforms:
  - os: linux
    architecture: amd64
  - os: linux
    architecture: arm64
deniedPlatforms:
  - os: windows
  - os: linux
    architecture: "386"
rules:
  requireIndexDigestPinning: true
  requirePerPlatformScan: true
  requirePerPlatformSBOM: true
  requireApprovedBaseImages: true
  rejectUnreviewedRunnableVariants: true
~~~

Nếu một index phát hành có thêm `windows/amd64` không được phê duyệt, pipeline cần fail hoặc yêu cầu exception, dù biến thể Linux được scan đầy đủ. **Không tự mở whitelist** vì một tag chứa platform mới.

## 4. Threat model cho multi-platform release

### 4.1. Những đối tượng cần bảo vệ

Tài sản gồm source/build scripts, builders, base image digests, dependency mirrors, registry credentials, image index/child manifests, SBOMs, provenance attestations, signing keys/OIDC identities, admission policies, image caches và runtime nodes. Attackers có thể tìm cách thay child digest, làm thiếu scan evidence, lạm dụng compiler flags hoặc biến một architecture ít được test thành đường vào hệ thống.

### 4.2. Ma trận điểm yếu theo lớp

| Lớp | Tình huống | Hậu quả | Biện pháp |
| --- | --- | --- | --- |
| Build matrix | Chỉ amd64 chạy tests | ARM64 binary sai/không được harden | Test mỗi supported platform |
| Base image | Windows child dùng tag base cũ | CVE hoặc image không tương thích host | Pin/check approved base digest theo OS/build |
| OCI index | Tag bị thay bằng index có child mới | Chạy artifact chưa kiểm | Pin root digest, verify platform set và promotion |
| Attestation | Chỉ index có chữ ký, SBOM child Windows thiếu | Lỗ hổng không được phát hiện | Evidence closure theo từng runnable child |
| Scanner | Scanner Linux-only phân tích Windows child | False negative, sai CVE mapping | Scanner hỗ trợ OS/packages tương ứng |
| Registry | Quyền push index/child rộng | Artifact substitution | Least privilege, immutability, provenance |
| Scheduler | Windows Pod lên Linux node | Pull/start fail | NodeSelector/taints, spec.os.name, runtime checks |
| Admission | Policy ép Linux seccomp lên Windows | Block hợp lệ hoặc bypass giả | OS-specific validation |
| Runtime | Windows HostProcess bị bật nhầm | Tăng đặc quyền lên host | Explicit deny và break-glass isolation |
| Patching | Windows node được cập nhật, image chưa | Startup failure/compat gap | Matrix host/build/image + canary |

### 4.3. Tại sao “image size nhỏ” không đủ?

Một image `scratch`/distroless có ít packages nhưng vẫn chứa app binary/CA/data files và phụ thuộc host kernel/OS. Một image arm64 có ít package hơn amd64 không tự an toàn hơn. Scan coverage, integrity, memory safety, permissions, configuration và runtime policies mới quyết định rủi ro.

## 5. Quy trình build đa kiến trúc: tính đúng và tính toàn vẹn

### 5.1. Các cách build thường gặp

Docker Buildx/BuildKit hỗ trợ build cho nhiều platform qua `--platform`, với ba chiến lược chính:

| Chiến lược | Cách làm | Rủi ro/phụ thuộc |
| --- | --- | --- |
| **Native builders** | Builder amd64 và arm64 chạy trên phần cứng tương ứng | Cần quản lý đồng nhất toolchain, trust/patch/builders |
| **Cross-compilation** | Compiler chạy trên build platform, tạo binary cho target OS/arch | Sai cờ CGO/ABI, native dependencies, không test runtime |
| **QEMU emulation** | Chạy target architecture user-space nhờ binfmt/QEMU | Hiệu năng thấp hơn, hành vi khác native, phải tin binary emulator |

Không cài QEMU/binfmt bằng container `--privileged` trên production node hoặc shared runner chỉ để hoàn thành lab. Nếu sandbox đã có builder hỗ trợ, có thể thử; production nên ưu tiên isolated trusted builders và native runtime smoke tests. Buildx WCOW/Windows container workflows có điều kiện riêng; **đừng giả định một Linux builder có thể tạo Windows image chỉ bằng cách đổi `--platform=windows/amd64`**.

### 5.2. Kiểm tra builder trước khi build

~~~sh
# Chỉ đọc builder metadata, không thay cấu hình node.
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

`--bootstrap` có thể khởi động BuildKit instance theo driver; chỉ dùng trên máy sandbox được phép, vì không phải lệnh hoàn toàn không tác động. Danh sách platforms hỗ trợ của builder **không** chứng minh mọi workload test trên native host đã PASS.

### 5.3. Dockerfile Go đa kiến trúc theo target

Ví dụ cho app **Linux** biên dịch Go tĩnh, không cần CGO; không phải một Windows binary:

~~~dockerfile
# syntax=docker/dockerfile:1
# APPROVED_GO_BUILDER: base image/digest được CI phê duyệt và pin thật.
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src
ARG TARGETOS
ARG TARGETARCH
ARG TARGETVARIANT
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -buildvcs=true -ldflags="-s -w" -o /out/app ./cmd/app

# scratch chỉ phù hợp ứng dụng build tĩnh, không cần runtime files khác.
FROM scratch
COPY --from=build /out/app /app
USER 65532:65532
ENTRYPOINT ["/app"]
~~~

Đây là **mẫu để đọc và chỉnh cho dự án**, không phải copy/paste nguyên trạng: `go.mod`/`go.sum` và `./cmd/app` phải tồn tại; phải pin/kiểm chứng builder digest, base image provenance, CA bundles, time zone/data files, SBOM và ký image. `golang:1.24-alpine` chỉ minh họa toolchain/tag, **không được coi là bản mới nhất hay được duyệt**. `TARGETVARIANT` được khai nhưng compiler Go có thể cần ánh xạ phụ như `GOARM`/`GOAMD64` đúng theo target; đối chiếu từng architecture và CPU baseline.

### 5.4. Phân biệt `BUILDPLATFORM` và `TARGETPLATFORM`

- `BUILDPLATFORM`: môi trường builder đang chạy, ví dụ `linux/amd64`.
- `TARGETPLATFORM`: platform image mục tiêu mà BuildKit yêu cầu, ví dụ `linux/arm64`.
- `TARGETOS`/`TARGETARCH`/`TARGETVARIANT`: các phần target tiện cho compiler/toolchains.

Khi `FROM --platform=$BUILDPLATFORM` cho stage build Go, compiler chạy native trên builder và tạo binary theo target. **Final image stage** phải phù hợp target; nếu copy nhầm binary host arch, image có thể được gắn metadata arm64 nhưng binary lại amd64. Kiểm binary đầu ra và chạy smoke test trên node arm64 thật hoặc trusted emulator trong CI sandbox.

### 5.5. Build Linux/amd64 + Linux/arm64

~~~sh
# Minh họa lệnh build; cần Dockerfile/project thật và registry sandbox.
# KHÔNG đẩy lên registry production hoặc dùng credentials thật.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.test/lab/payments-api:review-001 \
  --provenance=true \
  --sbom=true \
  --push \
  .
~~~

Chỉ chạy nếu được cấp **registry sandbox riêng**; ví dụ tên không tồn tại ngoài môi trường học. Việc xuất multi-platform image qua `--push` cần builder/registry hỗ trợ index và publish privileges. Buildx `--load` vào Docker Engine cổ điển có giới hạn với multi-platform images; không kết luận lỗi image nếu builder không thể load index vào local store.

### 5.6. Không dùng tag mutable làm identity của release

Sau build, ghi **index digest**, không chỉ tag:

~~~text
Release: payments-api 2.4.0
Source revision: <GIT_COMMIT_ID>
Index digest: sha256:<INDEX_DIGEST>
linux/amd64 child: sha256:<AMD64_DIGEST>
linux/arm64 child: sha256:<ARM64_DIGEST>
Build recipe/toolchain: <APPROVED_REVISIONS>
Build attestation: <EVIDENCE_URI>
SBOM and vulnerability decisions: per-platform evidence links
~~~

Khi chuyển staging → production, cần kiểm image bytes/digest sau copy; registry copy/tool hỗ trợ OCI index/attestations khác nhau. Một tag giống nhau ở hai registry không chứng minh index hay signatures giống nhau.

### 5.7. Windows image được build/kiểm theo pipeline riêng

Windows base images yêu cầu Windows container tooling/host/build compatibility phù hợp. Một số pipeline dùng Windows native builders rồi hợp nhất manifests ở registry; phải có safeguards để kiểm **child Windows digest, Windows base build, test node version, software inventory/patch** trước khi thêm vào index. Không hợp nhất một Windows child chưa scan vào index đã được approve chỉ để có “đủ 3 platform”.

## 6. Kiểm tra index và từng child manifest bằng công cụ read-only

### 6.1. `imagetools inspect` dùng registry API

~~~sh
# Có thể phải xác thực để đọc private registry: dùng tài khoản read-only.
docker buildx imagetools inspect \
  registry.example.test/team/payments-api@sha256:<INDEX_DIGEST>
~~~

Công cụ có thể hiển thị media type, root digest và danh sách `Platform: linux/amd64`, `linux/arm64`, `windows/amd64`. Đây là **metadata**, không phải chứng nhận image không có CVE. Với private registry, không chia sẻ access tokens hoặc login output.

### 6.2. Lấy raw index JSON mà không pull layers

~~~sh
docker buildx imagetools inspect --raw \
  registry.example.test/team/payments-api@sha256:<INDEX_DIGEST>
~~~

Kết quả cho phép kiểm `manifests[].digest`, `mediaType`, `platform`, `os.version`. Nếu output là **single image manifest** chứ không có array `manifests`, image không phải multi-platform index theo đường kiểm đó. Nếu index chứa nested index hoặc artifact descriptor không có `platform`, quy trình kiểm phải phân loại đúng mediaType và tham chiếu, không tự coi là runnable OS entry.

### 6.3. Phân biệt registry index với local image inspect

`docker image inspect` đọc metadata image đã nằm trong local engine/store và có thể phản ánh **một biến thể đã pull**, không phải mọi entry từ remote index. Với câu hỏi “tag này ở registry chứa gì?”, ưu tiên `imagetools inspect`, `skopeo inspect --raw docker://...` hoặc `crane manifest` tùy công cụ được duyệt.

### 6.4. So sánh root digest và child digests

Ví dụ kết quả hợp lệ về mặt thiết kế:

~~~text
index digest           sha256:<INDEX>
  linux/amd64          sha256:<LINUX_AMD64>
  linux/arm64          sha256:<LINUX_ARM64>
  windows/amd64        sha256:<WINDOWS_AMD64>
required platforms:    linux/amd64, linux/arm64
allowed optional:      none
decision:              FAIL (unapproved windows/amd64 runnable child)
~~~

Nếu policy của tổ chức nói chỉ cho phép hai platform Linux, có thêm child Windows không làm image “đa năng hơn và tự được phép”: **đó là sự thay đổi surface area cần review**.

### 6.5. Descriptor và config bất nhất

Một publisher có thể vô tình hoặc cố ý khai descriptor `platform.os=linux, architecture=arm64` nhưng image config/binary thực không khớp. Bước kiểm bổ sung:

1. Resolve từng manifest digest.
2. Đọc config descriptor và config JSON để kiểm `os`/`architecture`/`variant`.
3. So sánh với index descriptor platform.
4. Kiểm artifact/build attestation liên kết đúng child digest.
5. Thực thi startup validation trên test runner/node tương ứng khi an toàn.

Mismatch phải **fail closed**, không chạy thử production để “xem có khởi động không”.

## 7. Linux-specific hardening và các biến thể kiến trúc

### 7.1. Linux security controls áp cho cả amd64 và arm64 nhưng hiệu quả cần xác minh

Các controls thường gặp:

- Chạy `runAsNonRoot` với UID/GID thích hợp, drop `ALL` capabilities khi app không cần.
- `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true` cùng writable volumes tối thiểu.
- `seccompProfile: RuntimeDefault` hoặc profile được approved; Linux Security Modules như SELinux/AppArmor theo distro/node.
- Node hardening: kernel patches, container runtime, user namespaces nếu có, cgroups/PID limits và runtime monitoring.
- Không mount host socket, privileged containers hoặc hostPath không cần thiết.

**Không suy hiệu quả như nhau trên mọi node:** syscall sets, seccomp profile coverage, LSM availability, kernel build và container runtime patch có thể khác giữa node pools amd64/arm64. Kiểm effective runtime security context và node-level evidence.

### 7.2. Linux Pod template tối thiểu (phần rút gọn)

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-linux-demo
  namespace: container-security-lab
spec:
  os:
    name: linux
  nodeSelector:
    kubernetes.io/os: linux
    kubernetes.io/arch: amd64
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    runAsGroup: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.test/lab/api@sha256:<INDEX_DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 50m
          memory: 64Mi
        limits:
          memory: 256Mi
~~~

`image` là placeholder, không deploy nguyên trạng. `spec.os.name` mô tả OS, còn `nodeSelector` bảo đảm scheduler chọn node Linux amd64 theo label; nếu muốn arm64, thay `kubernetes.io/arch` và xác nhận index chứa child arm64 được approved. Những trường resource limits/probes/writable volumes cần sửa theo ứng dụng thật.

### 7.3. Architecture khác nhau nhưng RBAC không tự khác

Một ServiceAccount dùng chung cho cùng Deployment trên amd64 và arm64 có thể nhận **cùng Kubernetes RBAC rights**. Tuy nhiên binary/libraries khác nhau tạo attack surface khác nhau. Nếu một node pool ít tin cậy hơn hoặc có workload nhạy cảm, cân nhắc tách Deployments/SA và chính sách node affinity riêng theo threat model.

### 7.4. Kiểm seccomp/LSM theo node

Linux seccomp profile là syscall filter, không phải công cụ quét CVE; SELinux/AppArmor là LSM controls của kernel/node. Kiểm rằng runtime thực áp profile mong muốn; tránh lạm dụng `Unconfined`/privileged khi một app ARM gặp lỗi syscall. Nếu cần profile bổ sung, tạo exception có owner/test coverage và expiry.

## 8. Windows container security: áp đúng chính sách của Windows

### 8.1. Windows không hỗ trợ mọi Linux Pod security field

Windows containers trên Kubernetes không dùng trực tiếp Linux `capabilities`, `seccompProfile`, SELinux, AppArmor, POSIX UID/GID, `fsGroup` hay `readOnlyRootFilesystem` theo cùng cách. `privileged: true` không có Windows analogue thông thường; Windows **HostProcess** là loại Pod có rủi ro host-level riêng. Một policy đơn giản “mọi Pod phải drop ALL capabilities và seccomp RuntimeDefault” sẽ từ chối Windows Pod hợp lệ, hoặc bị operator tắt hoàn toàn để né policy.

### 8.2. Các biện pháp Windows nên xem

| Kiểm soát | Windows Pod/node | Ý nghĩa |
| --- | --- | --- |
| User process | `windowsOptions.runAsUserName: ContainerUser` khi app hỗ trợ | Tránh ContainerAdministrator nếu không cần |
| Windows base images | Nano Server hoặc Server Core đã approved | Chọn đúng app API support, patch/build |
| Host/build alignment | `os.version` + Windows node build labels | Tránh runtime compatibility failure |
| Secret volumes | NTFS ACLs, encryption-at-rest (ví dụ BitLocker) | Bảo vệ Secret data trên đĩa Windows node |
| HostProcess | Deny theo mặc định, allowlist/break-glass | Ngăn workload tự có host-level privileges |
| gMSA | CredentialSpec policy/AD identity nếu thực sự cần | Danh tính domain và giới hạn secret exposure |
| Node monitoring | Defender/EDR, OS patching, Windows event logs | Phát hiện runtime và drift |
| Network isolation | Windows-compatible CNI/NetworkPolicy implementation | Hiệu quả tùy CNI/node version; test |

Theo Kubernetes security docs, Secrets trên Windows node có thể được ghi dưới dạng cleartext trên local storage; vì vậy cần ACL và disk encryption phù hợp, khác với giả định Linux Secrets được lưu trên tmpfs. Không chỉ “base image có ACL” là đủ bảo vệ host disk.

### 8.3. ContainerUser và ContainerAdministrator

Windows image có những defaults khác:

- Nano Server thường dùng `ContainerUser` theo tài liệu Kubernetes.
- Server Core thường mặc định `ContainerAdministrator`.

Chọn `ContainerUser` hoặc một tài khoản ứng dụng không đặc quyền nếu app cho phép; xác minh filesystem ACL và Windows service dependencies. Không set `runAsUser: 10001` của Linux lên Windows Pod; dùng `securityContext.windowsOptions.runAsUserName`. Những binaries/PowerShell commands có thể yêu cầu rights khác, không tự nâng lên Administrator để chữa failure mà chưa điều tra.

### 8.4. Mẫu Windows Pod (không deploy trực tiếp)

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-windows-demo
  namespace: container-security-lab
spec:
  os:
    name: windows
  nodeSelector:
    kubernetes.io/os: windows
    kubernetes.io/arch: amd64
    node.kubernetes.io/windows-build: "10.0.20348"
  automountServiceAccountToken: false
  containers:
    - name: api
      image: registry.example.test/lab/api-win@sha256:<WINDOWS_INDEX_DIGEST>
      securityContext:
        windowsOptions:
          runAsUserName: "ContainerUser"
      resources:
        requests:
          cpu: 100m
          memory: 256Mi
        limits:
          memory: 1Gi
~~~

Đây là schema/thiết kế để review, không phải workload runnable: image là placeholder và node build `10.0.20348` chỉ minh họa Windows Server 2022. Phải dùng Windows image base/build tương thích với node thật, resource sizing và Windows runtime support. Nếu Windows nodes bị taint, cần tolerations matching đã được platform approval; không khai toleration rộng cho mọi taints.

### 8.5. Các trường Linux **không** đặt trong Windows Pod

Với `spec.os.name: windows`, Kubernetes không cho phép một số trường Linux-only, gồm `hostPID`, `hostIPC`, `seLinuxOptions`, `seccompProfile`, `fsGroup`, `sysctls`, `runAsUser`, `runAsGroup`, `supplementalGroups`, container `capabilities`, `readOnlyRootFilesystem`, `privileged`, `procMount` và những field liên quan theo phiên bản. Không chỉ dựa schema rút gọn của bài: xem danh sách tương thích field theo tài liệu Kubernetes release đang dùng.

### 8.6. HostProcess là exception nhạy cảm

HostProcess container là workload Windows có khả năng truy cập host resources và thường phục vụ node/network administration. **Không dùng HostProcess để chạy application thông thường**. Admission policy nên reject `windowsOptions.hostProcess: true` cho namespaces apps; nếu platform agent thật cần, chỉ cho namespace/SA/image digest được duyệt, audit và node pool giới hạn. Lab trong bài này **không bật HostProcess**.

### 8.7. gMSA không phải Linux ServiceAccount và không thay RBAC

Group Managed Service Accounts hỗ trợ Windows containers dùng danh tính Active Directory theo CredentialSpec và các webhook/policies liên quan. Kubernetes `serviceAccountName` phục vụ API identity, còn gMSA cho domain identity. Bảo vệ quyền dùng CredentialSpec, domain access, secrets, key rotation và admission. Không dùng gMSA như lý do cấp quyền `cluster-admin`.

## 9. Kubernetes scheduling: `spec.os.name` không phải bộ chọn node

### 9.1. Ba lớp thông tin cần thống nhất

| Nguồn | Ví dụ | Ai sử dụng? |
| --- | --- | --- |
| Image index descriptor | `os=windows, architecture=amd64, os.version=...` | Registry client/container runtime |
| Pod `spec.os.name` | `windows` hoặc `linux` | Kubernetes API validation/policy và thông tin Pod OS |
| Pod scheduling constraints | `nodeSelector: kubernetes.io/os: windows` + build label | Scheduler quyết định node candidates |

Theo Kubernetes Windows user guide, **`spec.os.name` không được scheduler dùng để chọn node**. Do đó phải có `nodeSelector`/node affinity và có thể cần taints/tolerations. Một Pod `spec.os.name=windows` nhưng thiếu scheduling rule có thể vào node Linux rồi `ImagePullBackOff`/`ContainerCreating`/runtime startup fail; đó là sự cố tương thích, không phải image security gate được thông qua.

### 9.2. Labels node hữu ích

~~~sh
# Read-only nếu được phép truy cập thông tin node trong cluster sandbox.
kubectl get nodes \
  -L kubernetes.io/os,kubernetes.io/arch,node.kubernetes.io/windows-build

kubectl get nodes -l kubernetes.io/os=windows
kubectl get nodes -l kubernetes.io/os=linux,kubernetes.io/arch=arm64
~~~

Windows node labels `node.kubernetes.io/windows-build` thường cho biết major.minor.build cần match Windows image; không coi patch revisions/KB levels như một simple string matching problem. Kiểm support matrix của Windows Server release, kubelet, containerd và CNI.

### 9.3. Taints/tolerations không thay OS selection

Windows nodes có thể được taint ví dụ `os=windows:NoSchedule`. Một Windows Pod cần **toleration tương ứng** và `nodeSelector` đủ chặt để không vào Linux nodes; nhưng toleration chỉ cho phép scheduler xem node có taint, nó **không ép Pod chỉ chạy trên Windows**. Không cấp catch-all tolerations cho application Pod vì sẽ mở đường tới node pools không được phê duyệt.

~~~yaml
# Chỉ là fragment nếu node thực sự có taint os=windows:NoSchedule
nodeSelector:
  kubernetes.io/os: windows
  node.kubernetes.io/windows-build: "10.0.20348"
tolerations:
  - key: os
    operator: Equal
    value: windows
    effect: NoSchedule
~~~

### 9.4. Pod OS trong Deployment template

Với Deployment:

~~~text
spec.template.spec.os.name
spec.template.spec.nodeSelector["kubernetes.io/os"]
spec.template.spec.nodeSelector["kubernetes.io/arch"]
spec.template.spec.nodeSelector["node.kubernetes.io/windows-build"]
~~~

CI policy phải inspect `spec.template.spec` của Deployment/StatefulSet/DaemonSet/Job/CronJob theo đúng path template (CronJob có thêm `jobTemplate.spec.template`). Chỉ kiểm Pod trực tiếp là chưa đủ vì controllers tạo Pods sau đó.

### 9.5. Mixed-OS clusters cần DaemonSet/agents theo OS

Một agent Linux có privileged mounts/seccomp không thể áp nguyên cho Windows nodes. Monitoring, logging, security agents, CNI/CSI plugins và admission helpers có thể cần images/manifests OS-specific. Node taints có thể ngăn agent trên Windows, dẫn tới **blind spot** nếu metrics/audit chỉ thu từ Linux. Kiểm coverage của monitoring cho mọi allowed node pool.

## 10. Pod Security Standards và policy phân nhánh theo OS

### 10.1. Vì sao một baseline Linux duy nhất gây sai?

Trong Kubernetes Pod Security Standards (PSS), một số Restricted checks áp cho Linux-specific fields như `seccompProfile`, capabilities và `allowPrivilegeEscalation` tùy version. Từ Kubernetes v1.25, các điều kiện Linux-only trong PSS xét `spec.os.name != windows` cho ba nhóm controls này. Tổ chức cần pin/check version policy, không phỏng đoán behavior trên cluster cũ.

Không “sửa” bằng cách tắt toàn bộ Pod Security Admission cho namespace Windows: vẫn có những kiểm soát chung và Windows-specific protections cần duy trì.

### 10.2. Ma trận yêu cầu chính sách hợp lý

| Kiểm tra | Linux Pod | Windows Pod | Validation |
| --- | --- | --- | --- |
| OS identity | `spec.os.name: linux` | `spec.os.name: windows` | Pod spec |
| Node match | `kubernetes.io/os=linux`, arch đúng | `kubernetes.io/os=windows`, build đúng | Scheduling/effective node |
| Non-root | UID khác 0, non-root image | `ContainerUser` khi khả thi, `runAsNonRoot` theo version/policy | SecurityContext + runtime user |
| Capabilities | Drop ALL nếu không cần | Linux capabilities không hỗ trợ | OS conditional |
| Seccomp | `RuntimeDefault`/approved profile | Không dùng Linux seccomp field | OS conditional |
| SELinux/AppArmor | Nếu distro/runtime hỗ trợ | Không áp Linux LSM | Node evidence |
| Root filesystem | Read-only khi phù hợp | Không yêu cầu Linux `readOnlyRootFilesystem` | OS conditional |
| Privilege | Deny privileged + host access | Deny HostProcess mặc định | Separate controls |
| Secrets trên node | Linux tmpfs semantics theo platform | ACL + disk encryption Windows | Storage/node checks |
| Registry policy | Digest, signature, SBOM, scan | Tương tự nhưng scanner/OS base khác | Per-platform evidence |
| Runtime monitoring | Linux eBPF/audit/agent | Windows event/EDR/security agent | Coverage check |

Những yêu cầu chung như no unnecessary API token, image allowlist, pinned digests, resource limits, approved registries và disallow host access vẫn hữu ích, nhưng cách triển khai có thể khác theo OS.

### 10.3. Cẩn trọng với Pod OS field bị khai không đúng

Nếu policy chỉ nhìn `spec.os.name=windows` rồi bỏ qua seccomp/capabilities checks, kẻ tạo Pod có thể thử khai OS sai để lợi dụng validation gap. API server/runtime có thể từ chối các kết hợp không tương thích, nhưng tổ chức cần bảo vệ thêm:

1. Kiểm `spec.os.name` khớp scheduling constraints.
2. Kiểm image index/child descriptor OS theo artifact evidence đáng tin.
3. Kiểm runtime node labels và actual child digest.
4. Deny cấu hình OS không được phép hoặc thiếu required fields.
5. Test mọi đường Pod/controller/admission để tránh bypass.

Không giả định OPA/Gatekeeper/Kyverno CEL admission có thể tự truy vấn registry để kiểm OS của image: thường cần dữ liệu từ image-policy service, signatures/attestations hoặc trusted artifact catalog.

### 10.4. Dùng Pod Security Admission đúng version/mode

Namespace có thể khai `pod-security.kubernetes.io/enforce`, `audit` và `warn` cùng mức `baseline` hoặc `restricted` và version policy, tùy cluster. `warn`/`audit` không tương đương `enforce`. Khi áp cho mixed OS, phải kiểm phiên bản PSS và khả năng Pod spec có `os.name` đúng. Một namespace có exception vì Windows không đồng nghĩa cho phép privileged Linux Pods trong đó.

### 10.5. Policy xử lý HostProcess như một trục riêng

Windows HostProcess liên quan `securityContext.windowsOptions.hostProcess`, có preconditions và host network/privilege semantics đặc biệt. Một validator cần chặn HostProcess ở application namespaces và kiểm runtime/Pod controls liên quan, không chỉ xét container `privileged: true` (Linux field). Với platform agents hợp pháp, dùng namespaces/node pools đặc biệt, workload identity tối thiểu và image digest/provenance được duyệt.

## 11. Quét lỗ hổng theo từng biến thể OS/architecture

### 11.1. “Scan index” có thể chỉ là bước điều phối

Một scanner nhận `image@sha256:<INDEX_DIGEST>` có thể:

- Quét tất cả runnable child manifests.
- Chỉ chọn platform của máy scanner.
- Không hỗ trợ Windows packages hoặc một số architecture.
- Bỏ qua attestation-only descriptors đúng cách.
- Thất bại khi có platform chưa hỗ trợ.

Vì vậy phải kiểm scanner **scope/coverage report**; không chấp nhận dòng “scan succeeded” thiếu danh sách child digests thực sự được phân tích.

### 11.2. Vì sao CVE results khác theo OS?

| Child | Package inventory | Nguồn CVE/OS advisory |
| --- | --- | --- |
| Linux amd64 Debian-based | `dpkg` packages, OpenSSL, native addons | Debian security advisories + upstream |
| Linux arm64 Debian-based | Có thể khác binary/native package versions | Debian advisories áp cho arch/package thực |
| Linux amd64 Alpine-based | `apk`/musl và packages khác Debian | Alpine advisories + upstream |
| Windows Server Core | Windows OS components/base image, .NET/Win32 app libs | Microsoft advisories và scanner hỗ trợ Windows |

Không dùng severity mapping từ distro này cho distro khác một cách cơ học. Với Windows, kiểm cả **container base patch provenance và node host patch state**; container image scan không thay host OS vulnerability management.

### 11.3. SBOM là **per-child inventory** khi dependencies khác nhau

~~~text
Release index digest: sha256:<ROOT>
linux/amd64 child: sha256:<A>
  SBOM: artifact://sbom/<A>.spdx.json
  Scan: artifact://scan/<A>.json
  Scan database timestamp: <UTC>
linux/arm64 child: sha256:<B>
  SBOM: artifact://sbom/<B>.spdx.json
  Scan: artifact://scan/<B>.json
  Scan database timestamp: <UTC>
windows/amd64 child: sha256:<C>
  SBOM: NOT AVAILABLE
  Scan: NOT EXECUTED
  Decision: FAIL / NOT RELEASED
~~~

Nếu Windows không thuộc allowed platforms, index xuất hiện Windows vẫn cần **chặn hoặc quản lý exception**. Nếu Windows thuộc allowed platforms, thiếu SBOM/scan là **UNKNOWN hoặc FAIL theo gate**, không chuyển thành PASS.

### 11.4. SBOM nằm ở đâu?

BuildKit có thể tạo SBOM attestation và đính kèm dưới dạng OCI artifacts liên quan image/index. `docker buildx imagetools inspect` hỗ trợ các template SBOM theo platform trong một số phiên bản. Ví dụ minh họa:

~~~sh
# Đọc SBOM metadata của platform từ registry; tool/version phải hỗ trợ.
docker buildx imagetools inspect \
  registry.example.test/lab/api@sha256:<INDEX_DIGEST> \
  --format '{{json (index .SBOM "linux/amd64").SPDX}}'
~~~

Không suy rằng mọi release có `.SBOM` tự động: builder phải thực sự xuất SBOM attestation và registry/exporter hỗ trợ. Nếu evidence không tồn tại, ghi `MISSING`, không tạo SBOM rỗng để qua gate.

### 11.5. Scanner phải tách supported và unsupported

Đầu ra hợp lý cho mỗi child:

- `PASS`: scanner được hỗ trợ, package discovery tốt, findings dưới ngưỡng policy, evidence còn mới.
- `FAIL`: critical/high finding không được exception, hoặc policy violation (prohibited package/base).
- `UNKNOWN`: scanner không hỗ trợ Windows/architecture, SBOM lỗi, missing advisory data, timeout hoặc kết quả quá cũ.

Trong production, `UNKNOWN` **không tự tương đương PASS**. Có thể có ngoại lệ ngắn hạn do owner/security approver chấp thuận và compensating controls; không thay bằng “scan green” giả.

### 11.6. Tránh xóa thông tin variant khi tổng hợp findings

Một dashboard gộp mọi CVE thành một danh sách duy nhất có thể thiếu dữ liệu critical:

- CVE chỉ xuất hiện ở `linux/arm64`.
- CVE ở Windows base nhưng không có ở Linux.
- Finding “not affected” cho một architecture nhưng vulnerable ở architecture khác.
- Scanner khác version/databases giữa builders.

Giữ khóa `index digest + child digest + OS/architecture/variant + SBOM identity + scanner version/database time`. Báo cáo tổng quan có thể tóm tắt nhưng phải drill down tới từng variant.

## 12. Signature, attestations và chính sách chuỗi cung ứng theo platform

### 12.1. Ba câu hỏi riêng biệt

1. **Index có được ký/phê duyệt?** Chữ ký trên root index digest.
2. **Mỗi child có từ build đáng tin?** Provenance liên kết source, builder, materials và child digest.
3. **Mỗi child đạt yêu cầu bảo mật?** SBOM/scan/license/policy result đầy đủ cho OS/arch.

Đây là ba assertions khác nhau. Một signature chỉ bảo đảm một signer/identity đã ký artifact digest với trust policy phù hợp; **không tự chứng minh CVE-free, test PASS hoặc provenance đúng**.

### 12.2. Pin digest đúng cấp

Khi Kubernetes manifest tham chiếu `image: repo@sha256:<INDEX_DIGEST>`, index bất biến theo digest, nhưng node chọn child theo platform. Admission có thể verify root digest/signature; tuy nhiên cần gate rằng **mọi runnable child** trong index đúng allowlist và đạt platform-specific evidence.

Nếu pin `repo@sha256:<LINUX_AMD64_CHILD_DIGEST>`, deployment trên arm64 có thể fail vì digest đó không chứa arm64 variant. Không dùng cách pin child digest cho workload đa kiến trúc trừ khi Deployment được giới hạn đúng OS/arch và đó là ý đồ vận hành.

### 12.3. Provenance cần ánh xạ tới child digest

~~~text
subject.digest: sha256:<CHILD_DIGEST> hoặc sha256:<INDEX_DIGEST>
builder.id: approved-build-service
source.repository: approved Git repository
source.revision: reviewed commit
materials: approved pinned base image digests
target.platform: linux/amd64 | linux/arm64 | windows/amd64
build.recipe: approved Dockerfile/pipeline
build.timestamp: UTC
verification: signature + issuer/identity + policy result
~~~

Phải biết **subject của mỗi attestation** là index hay child; không suy child coverage khi subject chỉ index mà nội dung không liệt kê/đối chiếu per-platform materials. SLSA/in-toto/Cosign/BuildKit có schemas khác nhau; cần policy adapter có version.

### 12.4. “Ký index là đủ” chỉ đúng cho một câu hỏi

Ký root index digest có thể bảo vệ **tính toàn vẹn tập descriptors**. Nó không nói chắc các binaries bên trong mỗi child đã được build bằng recipe an toàn, các base image đã được kiểm hoặc Windows scanner có hỗ trợ. Cần bổ sung producer identity/provenance, SBOM/scanning evidence và actual runtime selection.

### 12.5. Attestation descriptors và `unknown/unknown`

Một số công cụ cho thấy descriptors dạng `unknown/unknown` khi index có platform-neutral artifact/attestation manifests. Không mặc định chúng là runnable Windows/Linux images để bắt build một OS không tồn tại, cũng không mặc định bỏ qua tất cả unknown:

1. Phân loại mediaType/artifactType và annotations.
2. Xác định descriptor có thực sự là runnable child image không.
3. Nếu là attestation/SBOM, verify relationship và content integrity.
4. Nếu là image không thể xác định OS/arch, **fail closed**/đánh dấu unsupported.
5. Không để attacker khai `unknown/unknown` để né policy scanner.

### 12.6. Registry promotion và trust boundaries

Một pipeline có thể ký image trước khi đẩy vào staging; promotion sang production phải giữ đúng digest và referrer evidence, hoặc re-sign/re-attest với policy rõ. Cache/proxy và registry sync có thể mất SBOM referrers hoặc thay manifest media type. Test `inspect → verify → scan → deploy` sau promotion bằng production registry reference, không chỉ tin staging metadata.

## 13. Thiết kế image-policy gate cho mọi OS/arch

### 13.1. Hai ma trận đầu vào

**Tập được phép (Policy matrix):**

| Workload | Platform allowed | Node pool | Required evidence |
| --- | --- | --- | --- |
| payments-api | linux/amd64 | Linux amd64 approved | Index signature, amd64 SBOM/scan, non-root |
| payments-api | linux/arm64 | Linux arm64 approved | Index signature, arm64 SBOM/scan, non-root |
| batch-win | windows/amd64 + approved build | Windows Server pool theo artifact | Windows SBOM/scan, build compatibility, ContainerUser |
| experimental | unknown | Không có | Deny mặc định |

**Tập thực tế (Observed index and child matrix):**

| Platform descriptor | Child digest | SBOM | Scan | Platform smoke test | Decision |
| --- | --- | --- | --- | --- | --- |
| linux/amd64 | `sha256:<A>` | PASS | PASS | PASS | PASS |
| linux/arm64 | `sha256:<B>` | PASS | PASS | PASS | PASS |
| windows/amd64 | `sha256:<C>` | MISSING | UNKNOWN | NOT RUN | FAIL nếu unapproved/required |

### 13.2. Chính sách cần rõ với platform thừa và thiếu

Có hai lớp bắt buộc:

1. **Coverage:** mọi required platform được release hỗ trợ phải có đúng runnable child, evidence đủ và test pass.
2. **Exclusivity:** mọi runnable child được publish phải thuộc approved platforms; một entry thừa `linux/386`/Windows không được lặng lẽ bỏ qua.

Một image có tất cả required Linux variants **nhưng chứa thêm biến thể không approved** vẫn không qua release gate theo policy chặt. Ngược lại, một index chỉ chứa `linux/amd64` không qua nếu production có arm64 node và workload được quảng bá multi-platform.

### 13.3. Policy check nên tách static và dynamic

- **Static:** parse OCI index JSON, descriptor tuple, digest syntax, platform allowlist, uniqueness, annotation/manifest hierarchy.
- **Evidence:** verify signatures/attestations, per-child SBOM/scan, approved sources/base images.
- **Runtime:** test trên đúng OS/arch/node build, security context và application behavior.
- **Deployment:** verify scheduling, selected digest, effective admission, node patch state, runtime monitoring.

Static OPA/CEL policy không thể tự chứng minh runner đã test ARM native hoặc scanner Windows đã phát hiện hết package; cần evidence external và gate được kết nối bằng digest.

### 13.4. Pseudocode release gate (không phải AdmissionPolicy runnable)

~~~text
input:
  indexDigest, indexJSON, requiredPlatforms, allowedPlatforms
  approvedBuilderIdentities, signedAttestations, SBOMs, scanReports

assert indexDigest equals sha256(content bytes)
assert index is approved media type and registry reference immutable

children = classify descriptors by mediaType and platform
for each descriptor:
  if runnable:
    assert platform tuple valid and explicitly allowed
    assert unique platform resolution per supported node constraint
    assert descriptor digest matches fetched child manifest
    assert child config os/architecture/variant compatible
    assert builder/provenance signature and materials approved
    assert SBOM bound to exact child digest and platform
    assert supported scanner report exists and is current
    assert no unapproved vulnerability/license/base-image violation
    assert platform-specific smoke test PASS
  else:
    assert artifact type known and relationship verified

assert set(requiredPlatforms) is subset of set(passedRunnablePlatforms)
assert no unapproved runnable platform remains
emit PASS / FAIL / UNKNOWN plus evidence for each platform
~~~

### 13.5. Vì sao fail-open nguy hiểm?

Nếu một scanner trả lỗi “Windows unsupported” nhưng pipeline đánh màu xanh vì không có CVE findings, tổ chức tạo lỗ hổng policy. Không có findings **khác** không có capability để scan. Tương tự, thiếu attestation hoặc unknown manifest type không phải lý do bỏ qua. Hãy kiểm coverage trước khi đánh severity.

## 14. Policy-as-code theo OS: kiểm cái gì ở đâu?

### 14.1. Pipeline policy khác admission policy

**Release CI** có thể kiểm raw index JSON, từng child manifest, signatures, SBOM và vulnerability reports bằng registry credentials chỉ đọc. **Admission controller** thường nhìn Pod/Deployment Kubernetes object; nó không nhất thiết có khả năng tải và phân tích registry index tại thời điểm admission. **Runtime enforcement** chạy trên node, nơi metadata như kernel/host build/CRI và actual child digest đã biết. Đừng tuyên bố một biểu thức CEL nhìn `image: repo:tag` đã xác minh mọi OS variant.

### 14.2. Mẫu policy test trên dữ liệu đã chuẩn hóa

Một pre-check có thể lấy **input do verified registry inspector tạo**:

~~~json
{
  "release": "payments-api-2.4.0",
  "indexDigest": "sha256:<INDEX_DIGEST>",
  "requiredPlatforms": ["linux/amd64", "linux/arm64"],
  "allowedPlatforms": ["linux/amd64", "linux/arm64"],
  "runnableChildren": [
    {"platform": "linux/amd64", "digest": "sha256:<A>", "scan": "PASS", "sbom": "PASS"},
    {"platform": "linux/arm64", "digest": "sha256:<B>", "scan": "PASS", "sbom": "PASS"}
  ]
}
~~~

Đây là input **giả định** cho một policy engine, không phải source of truth tự nó. Người tạo input phải có cách chứng minh digest/scan/SBOM đã được ký và gắn đúng children. Không cho attacker tự nộp file khai `scan: PASS` rồi coi đó là bằng chứng.

### 14.3. Ví dụ Rego v1 kiểm coverage (dạy policy logic, không phải gate hoàn chỉnh)

~~~rego
package platform_guard

import rego.v1

allowed := {p | some p in input.allowedPlatforms}
required := {p | some p in input.requiredPlatforms}
actual := {c.platform | some c in input.runnableChildren}

deny contains msg if {
    some p in actual
    not p in allowed
    msg := sprintf("unapproved platform: %s", [p])
}

deny contains msg if {
    some p in required
    not p in actual
    msg := sprintf("required platform missing: %s", [p])
}

deny contains msg if {
    some c in input.runnableChildren
    c.scan != "PASS"
    msg := sprintf("scan evidence not PASS: %s", [c.platform])
}

deny contains msg if {
    some c in input.runnableChildren
    c.sbom != "PASS"
    msg := sprintf("SBOM evidence not PASS: %s", [c.platform])
}
~~~

Hàm policy này **chỉ** minh họa kiểm tập platform và các status đã có; nó chưa verify signature, subject digest, duplicate descriptors, metadata conflicts, Windows build compatibility hoặc exception expiry. Tùy OPA version có thể cần chỉnh syntax; test trên runner sandbox, không áp thẳng vào admission production. Đặc biệt nếu input rỗng hoặc malformed, phải thêm schema validation/fail closed.

### 14.4. Ví dụ logic validation ở Kubernetes Pod admission

~~~text
if Pod.spec.os.name == "linux":
    require nodeSelector["kubernetes.io/os"] == "linux"
    require linux security profile + capabilities policy
elif Pod.spec.os.name == "windows":
    require nodeSelector["kubernetes.io/os"] == "windows"
    require architecture/build constraints per approved Windows base
    forbid HostProcess except approved platform agents
    forbid incompatible Linux-specific securityContext fields
else:
    reject unknown/undeclared OS for this namespace

always:
    verify image reference points to approved immutable digest
    require artifact admission result by digest and allowed platform set
    require serviceAccountName/automount, registry allowlist, resources
    check controller templates as well as direct Pod creation
~~~

**Lưu ý:** đây là pseudo-policy, không phải CEL/Kyverno/Gatekeeper YAML chạy được. Trong thực tế API admission có thể được gọi cả khi Deployment tạo và khi Pod do controller tạo; design phải kiểm đúng admission operations, webhook failurePolicy, selectors và cache race. Không giả định scheduler enforce `spec.os.name`.

### 14.5. Kiểm Windows HostProcess ngoài điều kiện OS

Nếu policy chỉ nói “Windows không cần Linux seccomp”, nó chưa đủ. Cần explicit deny HostProcess theo mặc định, kiểm Windows containers chạy `ContainerUser` nếu app hỗ trợ, kiểm base image approval/Windows build, Secret storage ACL/BitLocker, gMSA restrictions và node pool taints. Với Linux, tiếp tục enforce seccomp/LSM/capabilities, tránh miễn mọi controls khi Pod khai Windows mà image lại Linux.

### 14.6. Phân biệt kiểm khai báo với kiểm hiệu quả

Một YAML có `readOnlyRootFilesystem: true` không chứng minh app không có writable hostPath; một Windows Pod có `runAsUserName: ContainerUser` không chứng minh ACL và gMSA permissions an toàn. Dùng runtime evidence, node configs, admissions và application behavior để tránh **paper compliance**.

## 15. Kiểm tra biến thể thực tế khi Pod chạy

### 15.1. Khi nào dùng `imageID`?

Kubernetes Pod status có thể ghi `status.containerStatuses[].imageID`. Tùy CRI/runtime/registry, `imageID` có thể đại diện digest hoặc định dạng tham chiếu khác; **không tự kết luận nó luôn là child manifest digest**. Cần đối chiếu nguồn registry, node architecture, selected manifest và runtime image metadata nếu cần forensic-grade evidence.

### 15.2. Lệnh read-only sau rollout

~~~sh
# Cluster sandbox: namespace, tên pod và label là ví dụ.
kubectl -n container-security-lab get pods -l app=payments-api \
  -o wide

kubectl -n container-security-lab get pods -l app=payments-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.nodeName}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'

kubectl get nodes \
  -L kubernetes.io/os,kubernetes.io/arch,node.kubernetes.io/windows-build
~~~

Không ghi toàn bộ Pod env/Secret mounts. Nếu không có quyền liệt kê nodes, dùng Platform/SRE cung cấp node metadata evidence được phê duyệt.

### 15.3. Bộ câu hỏi đối chiếu

1. Pod được schedule lên node OS/arch/build nào?
2. Pod `spec.os.name` và `nodeSelector` có khớp node labels thực tế?
3. Image reference là tag mutable hay index digest bất biến?
4. Với index digest đã phê duyệt, child digest tương ứng node platform là gì?
5. Runtime có thật pull child digest đã scan và ký không?
6. SecurityContext/Pod Security Admission có áp controls đúng OS không?
7. Runtime user, mounts và Secret exposure có khác kiến trúc không?
8. Có logging/EDR/monitoring cùng độ phủ trên Linux và Windows nodes không?

### 15.4. Nếu status chỉ thể hiện index digest

Khi `imageID` không chỉ ra child digest, có thể cần platform team kiểm metadata CRI trên node bằng approved tools (ví dụ `crictl inspecti` hoặc registry digest resolution) theo quyền đọc phù hợp. Không cấp SSH/root lên node cho mọi học viên chỉ để kiểm một hash. Ghi `CHILD_DIGEST_UNVERIFIED` với owner nếu chưa có evidence, không tuyên bố runtime variant verified.

### 15.5. Node patch status là phạm vi khác image scan

Với Linux, kernel và container runtime vulnerabilities cần node/host patch management; image scan tập trung user-space packages/app artifacts. Với Windows, base image/host build alignment và patch coverage đặc biệt quan trọng. Chẳng hạn cả Windows image scan và Host OS patching đều PASS, nhưng base Windows LTSC release không tương thích node vẫn dẫn tới runtime failure. Ghi cả ba: **image security, node security, compatibility**.

## 16. Test matrix và release gate theo OS

### 16.1. Không chỉ chạy unit test trên build host

Một test matrix tối thiểu cho môi trường có hai Linux architectures và một Windows node pool:

| Hạng mục | linux/amd64 | linux/arm64 | windows/amd64 |
| --- | --- | --- | --- |
| Build pinned source/base | PASS required | PASS required | PASS nếu supported |
| Verify index/child mapping | Required | Required | Required |
| Binary/ABI smoke | Native/approved emulator | Native/approved emulator | Windows compatible runner |
| SBOM package inventory | Linux scanner | Linux scanner ARM coverage | Windows-aware scanner |
| CVE policy | Distro + app | Distro + app | Windows base + app + host patch |
| Signature/provenance | Index + child mapping | Index + child mapping | Index + child mapping |
| Pod security validation | Restricted Linux | Restricted Linux | Windows-safe policy |
| Node OS/arch selector | Linux amd64 | Linux arm64 | Windows build matched |
| Runtime startup + health | Required | Required | Required |
| Secrets/identity protection | Kubernetes SA controls | Kubernetes SA controls | SA + ACL/BitLocker/gMSA if needed |
| Runtime monitoring | Linux agent | ARM-compatible agent | Windows-compatible agent |
| Rollback | Tested digest | Tested digest | Matched Windows base digest/build |

Một `PASS` trên emulated arm64 build không thay native arm64 smoke test nếu ứng dụng dùng CPU-specific code/syscalls/crypto acceleration. Một image Windows build trên Windows Server 2022 không tự an toàn/chạy được trên mọi Windows Server versions.

### 16.2. Release decision phải tách bốn kết quả

~~~text
PLATFORM COVERAGE:
  all required platform children exist?
  no unapproved runnable variants?

ARTIFACT INTEGRITY:
  correct index and child digests?
  verified signature/provenance/evidence?

SECURITY POLICY:
  per-platform SBOM/scans/OS controls PASS?
  exceptions valid by owner and expiry?

RUNTIME COMPATIBILITY:
  per-platform startup/scheduling/host build tests PASS?
  monitoring/rollback available?
~~~

Nếu một mảng chưa có evidence, đánh dấu `UNKNOWN`; không gộp vào PASS bằng kết quả các mảng khác.

### 16.3. Cấp quyền registry cũng là một security gate

Để ngăn child substitution:

- Build pipeline chỉ có push rights vào staging repo.
- Promotion job riêng verify root digest + child map + attestations.
- Production registry tag immutability và audit push/deletion.
- Runtime nodes chỉ có pull permissions, không dùng CI push credentials.
- Secrets quản lý bởi secret manager/short-lived credentials, không bake vào image layers.
- Registry scan/policy events có retention và owner.

### 16.4. Golden image matrix không thay kiểm ứng dụng

Approved bases theo OS/architecture giúp chuẩn hóa patching, nhưng app layer vẫn có CVEs, native libraries và runtime behavior khác. Đừng coi mọi image `FROM approved-base` tự động được phép production nếu chưa quét child final layers và provenance.

## 17. Troubleshooting: phân biệt build, registry, scheduling và policy

| Dấu hiệu | Lớp nghi ngờ | Cách xác minh an toàn | Hướng xử lý |
| --- | --- | --- | --- |
| `no matching manifest for linux/arm64` | Index thiếu ARM child | `imagetools inspect` root index | Build/publish child arm64 đã kiểm; không fake descriptor |
| `exec format error` | Binary/ABI không khớp | So config OS/arch, build flags, native smoke | Rebuild đúng GOARCH/ABI |
| Windows container startup `hcsshim` error | Host/base Windows version mismatch | Windows build label, base image os.version, events | Dùng compatible base/node pool, không HostProcess |
| Pod Windows vào Linux node | Scheduling policy thiếu | `kubectl get pods -o wide`, node labels | `spec.os.name` và `nodeSelector`/taints thích hợp |
| Pod Restricted policy từ chối Windows seccomp | Linux-only fields bị áp sai | Pod spec + PSS version | OS-aware admission và hợp lệ fields |
| Windows Pod bị deny do HostProcess | Windows privilege policy | Inspect windowsOptions.hostProcess | Deny theo thiết kế; chỉ approved agent exception |
| Linux Pod thiếu `seccompProfile` | Linux hardening | Effective YAML/PSS rejection | Set RuntimeDefault; không exempt namespace |
| Scanner “green” nhưng Windows không được scan | Coverage gap | Scanner output, child digest, supported OS matrix | Fail gate, tìm Windows-aware scanner |
| Tag đổi, index digest thay | Registry mutability | Compare approved digest/signatures | Pin/promote immutable digest, investigate |
| SBOM của amd64 được gán arm64 | Evidence binding bug | Match subject child digest+arch | Re-generate/re-associate evidence |
| `unknown/unknown` descriptor | Attestation/artifact hoặc tampered descriptor | MediaType/artifactType/referrers | Phân loại, verify, không skip mù |
| Windows image pull chậm/không lên | Large layers, credential, OS mismatch | Events/registry logs/node resources | Chẩn đoán đúng nguồn, không giảm policy |
| Rollout chỉ lỗi trên ARM nodes | Native deps/CPU features | Map Pod node arch, smoke tests | Target-specific fix, rollback digest |
| `ContainerAdministrator` chạy trái baseline | Windows default/user mismatch | WindowsOptions, image user/ACL | Chuyển ContainerUser khi khả thi |
| Security agent không có trên Windows pool | Coverage/DaemonSet mismatch | DaemonSet nodeSelector, Windows agent | Deploy agent được phê duyệt đúng OS |

### 17.1. Trình tự điều tra không làm lộ credential

~~~text
1. Ghi workload, deployment revision, image reference, cluster + namespace.
2. Xác định index digest ở approved registry.
3. Inspect manifests[].platform và child digests (read-only).
4. Xác định node OS/arch/Windows build dự kiến và thực tế.
5. Kiểm effective Pod spec.os.name + selector/affinity/taints.
6. Kiểm image config OS/arch + Windows compatibility.
7. Kiểm SBOM/scan/provenance coverage child tương ứng.
8. Xem events/status, admission decisions và runtime logs đã redact.
9. Xác định root cause đúng lớp, owner và rollback plan.
10. Retest trên sandbox/canary trước khi promote/redeploy.
~~~

### 17.2. Không chữa bằng bypass

Không dùng `--privileged`, hostPath, vô hiệu seccomp, ép `imagePullPolicy: Never`, bỏ chữ ký/scan gate hoặc đổi selector một cách tùy tiện để “khởi động được”. Điều đó có thể chuyển lỗi tương thích thành lỗ hổng runtime. Thay vì tắt check, ghi evidence rằng image/platform/node tương thích và được phê duyệt.

## 18. Tám kịch bản rủi ro thực tế

### 18.1. Kịch bản A — “Scan amd64 PASS” nhưng arm64 thiếu evidence

**Bối cảnh:** CI build Linux amd64/arm64 index, quét chỉ image được pull trên runner amd64. **Vấn đề:** ARM variant có package riêng, không được inspect. **Hành động:** yêu cầu child digest coverage và scanner ARM support, không promote trước PASS.

### 18.2. Kịch bản B — Thêm Windows child sau khi ký release

**Bối cảnh:** Một job sửa tag để thêm Windows/amd64 child chưa scan sau khi build. **Vấn đề:** index digest thay đổi; chữ ký release cũ không còn phù hợp nếu verify đúng digest. **Hành động:** reject index chưa signed/approved, re-run scan/provenance cho mọi runnable child và promotion gates.

### 18.3. Kịch bản C — Dockerfile copy nhầm binary builder

**Bối cảnh:** Buildx tạo metadata `linux/arm64` nhưng stage COPY binary đã compile trên amd64. **Dấu hiệu:** arm64 Pod `exec format error`. **Hành động:** kiểm TARGETARCH/TARGETOS và build outputs, native arm64 smoke, không cấu hình QEMU trên production node để che lỗi.

### 18.4. Kịch bản D — Policy seccomp Linux bắt Windows Pod

**Bối cảnh:** Admission kiểm mọi Pod phải có seccomp RuntimeDefault và capabilities drop ALL. **Vấn đề:** Windows Pod không hỗ trợ các fields này; đội vận hành tính tắt admission cho namespace. **Hành động:** áp OS-specific policy theo PSS version, giữ HostProcess deny, ContainerUser/ACL/BitLocker và node build matching.

### 18.5. Kịch bản E — Windows node upgrade làm image không còn khởi động

**Bối cảnh:** Nodes chuyển giữa Windows Server builds nhưng image base chưa được cập nhật/kiểm tương thích. **Vấn đề:** process-isolated Windows container có kernel/build compatibility constraints. **Hành động:** canary node/image matrix, sử dụng `node.kubernetes.io/windows-build` theo docs, rollback có plan.

### 18.6. Kịch bản F — Một tag nhưng SBOM tham chiếu sai child

**Bối cảnh:** Security dashboard lưu SBOM theo tag `release:2.4`, không theo digest. Tag được rebuild và arm64 child thay. **Vấn đề:** SBOM cũ không còn ràng buộc content mới. **Hành động:** bind evidence theo index + child digest, scan lại và invalid stale cache.

### 18.7. Kịch bản G — Linux-only DaemonSet bỏ sót Windows nodes

**Bối cảnh:** Cluster đã thêm Windows pool, security agent có Linux selector, Windows event telemetry không có. **Vấn đề:** monitoring blind spot; một Windows image dù scan có thể bị compromise runtime không phát hiện. **Hành động:** Windows agent/EDR phù hợp, audit/event logs và coverage dashboard; không áp Linux eBPF image lên Windows.

### 18.8. Kịch bản H — HostProcess được cấp như một “fix” cho ứng dụng

**Bối cảnh:** Windows app cần quyền ghi file nên developer xin HostProcess. **Vấn đề:** HostProcess mở host-level resources và có blast radius khác thường. **Hành động:** điều tra ACL, user identity, writable mounts, image compatibility; deny HostProcess cho app namespace, chỉ break-glass platform-agent exceptions khi thực sự cần.

### 18.9. Điểm chung của tám kịch bản

Mỗi lỗi phải được xác định thuộc **artifact metadata, build correctness, evidence coverage, OS/runtime compatibility hay runtime privilege**. Không có một công tắc `multi-platform=true` hoặc `policy passed` nào thay thế đủ năm lớp đó.

## 19. Lab A — Đọc image index đa nền tảng mà không chạy container

### 19.1. Mục tiêu

Đọc đúng root index, danh sách runnable children và descriptor platforms; phân biệt index digest với child digest. Lab **chỉ đọc metadata ở registry**, không pull layers, không exec trong image và không cần đặc quyền host. Nếu không có registry access, dùng JSON fixture ở mục 2.4 để thực hành offline.

### 19.2. Điều kiện

- Docker CLI có plugin Buildx tương thích; hoặc công cụ `skopeo`/`crane` được phê duyệt.
- Registry demo/public hoặc private registry chỉ với credentials **pull/read-only**.
- Artifact được team hướng dẫn cung cấp dưới dạng `repo@sha256:<INDEX_DIGEST>`.
- Không dùng tag mutable để kết luận identity; không paste credential vào terminal/shared logs.

### 19.3. Lệnh quan sát

~~~sh
# Thay placeholder bằng index digest thật của image sandbox được phép đọc.
docker buildx imagetools inspect \
  registry.example.test/lab/multiarch-demo@sha256:<INDEX_DIGEST>

docker buildx imagetools inspect --raw \
  registry.example.test/lab/multiarch-demo@sha256:<INDEX_DIGEST>
~~~

Trong môi trường sandbox có `jq`, có thể lọc từ JSON **đã được phép đọc**:

~~~sh
docker buildx imagetools inspect --raw \
  registry.example.test/lab/multiarch-demo@sha256:<INDEX_DIGEST> |
  jq -r '.manifests[]? |
    [.mediaType, (.platform.os // "none"),
     (.platform.architecture // "none"),
     (.platform.variant // ""),
     (.platform["os.version"] // ""),
     .digest] | @tsv'
~~~

Không giả định `jq` luôn được cài. Nếu command ra single manifest, giải thích khác biệt; nếu có attestation-only entries, đánh dấu `NON_RUNNABLE_CANDIDATE` để phân loại bằng mediaType/artifactType.

### 19.4. Phiếu evidence

~~~text
LAB A: OCI IMAGE INDEX
Registry reference (redacted if private):
Observed index digest:
Media type:
Descriptor count:
Runnable child 1: os/arch/variant, os.version, digest:
Runnable child 2: os/arch/variant, os.version, digest:
Additional descriptors: type + purpose / UNKNOWN
Required platform set:
Unapproved or missing platforms:
Content inspection? NO (metadata only)
Secrets exposed? NO
PASS / FAIL / UNKNOWN:
~~~

### 19.5. Câu hỏi và kết quả mong đợi

1. Một tag có thể chọn mấy child manifests? — Có thể nhiều, tùy index.
2. Có thể lấy child digest bằng cách thay phần cuối root digest không? — Không, phải giải quyết index.
3. `unknown/unknown` luôn là malware image? — Không, có thể là attestation metadata; phải phân loại.
4. Image không có entry `linux/arm64` có chạy được trên ARM64 production mặc định không? — Không nên giả định; thường pull/start fail nếu không có cơ chế tương thích đặc thù.
5. Đọc được index có chứng minh scan Windows PASS không? — Không.

**PASS:** bảng mappings đúng, không nhầm root/child digest, chỉ đọc metadata, không tiết lộ token. Nếu registry không truy cập được, phần runtime/remote results ghi `NOT EXECUTED` và hoàn thành bài bằng fixture.

## 20. Lab B — Tạo kiểm tra platform allowlist offline, không kết nối registry

### 20.1. Mục tiêu

Viết kiểm tra tĩnh cho **fixture OCI index** để phát hiện thiếu Linux ARM hoặc có Windows child ngoài policy. Chạy trên máy cá nhân/sandbox với Python standard library, **không đụng Kubernetes cluster**, không truy cập credentials. Lab này **không thay thế image scanner, signature verifier hoặc runtime test**.

### 20.2. Tạo dữ liệu thử

Lưu **chỉ JSON giả** ở mục 2.4 vào file `index.json` trong thư mục lab riêng (không thuộc source code production). Nó có ba runnable entries: `linux/amd64`, `linux/arm64/v8` và `windows/amd64`. Chiến lược phê duyệt của lab chỉ cho `linux/amd64` và `linux/arm64`.

### 20.3. Script kiểm metadata đơn giản

~~~python
#!/usr/bin/env python3
"""Offline OCI index platform allowlist demo; no network, no image execution."""
import json
import re
import sys
from pathlib import Path

REQUIRED = {("linux", "amd64", ""), ("linux", "arm64", "")}
ALLOWED = set(REQUIRED)
IMAGE_MANIFEST_TYPES = {
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
}
DIGEST_RE = re.compile(r"sha256:[0-9a-f]{64}")


def platform_tuple(p):
    os_name = str(p.get("os", "")).lower()
    arch = str(p.get("architecture", "")).lower()
    variant = str(p.get("variant", "")).lower()
    if os_name == "linux" and arch == "arm64" and variant == "v8":
        variant = ""  # lab equivalence only; production must assess CPU requirements
    return os_name, arch, variant


def main(path):
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(doc.get("manifests"), list):
        raise ValueError("not an OCI/Docker image index")
    seen = set()
    problems = []
    for item in doc["manifests"]:
        if item.get("mediaType") not in IMAGE_MANIFEST_TYPES:
            problems.append("unclassified descriptor: " + str(item.get("mediaType")))
            continue
        key = platform_tuple(item.get("platform") or {})
        digest = str(item.get("digest", ""))
        if not DIGEST_RE.fullmatch(digest):
            problems.append("bad digest syntax for " + str(key))
        if key in seen:
            problems.append("duplicate platform: " + str(key))
        seen.add(key)
        if key not in ALLOWED:
            problems.append("unapproved platform: " + str(key))

    for missing in sorted(REQUIRED - seen):
        problems.append("required platform missing: " + str(missing))
    if problems:
        for problem in problems:
            print("FAIL:", problem)
        return 1
    print("PASS: expected runnable platforms present; metadata only")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 check_index.py index.json")
    raise SystemExit(main(sys.argv[1]))
~~~

### 20.4. Thử hai tình huống

~~~sh
# Trong thư mục lab riêng, với index.json là fixture không nhạy cảm.
python3 check_index.py index.json

# Sau đó sửa fixture để loại Windows child, giữ đúng hai Linux entries;
# chạy lại cùng lệnh và ghi kết quả khác biệt.
python3 check_index.py index.json
~~~

Với fixture gốc, **FAIL** vì Windows/amd64 ngoài allowlist. Với fixture chỉ có hai Linux children hợp lệ, **PASS về tập metadata**. Script không kiểm hash của content image (chỉ regex digest), không xử lý nested indexes/artifacts/foreign layers hay xác minh chữ ký. Vì thế output PASS **không** được quảng bá “security scan PASS”; cần external evidence.

### 20.5. Bài tập mở rộng

Không cần viết thêm scripts vào production repo, hãy phân tích:

1. Nếu bỏ ARM child thì script phải báo gì? — Missing required platform.
2. Nếu hai entries có cùng `linux/amd64` nhưng khác digest? — Duplicate platform.
3. Nếu descriptor là attestation-only? — Script fail như unclassified; production resolver cần phân loại mediaType/artifactType an toàn trước khi skip.
4. Nếu digest syntax hợp lệ nhưng child content không match? — Cần registry fetch + cryptographic hashing, script chưa làm được.
5. Nếu `windows/amd64` được phép nhưng OS version không đủ? — Cần compatibility policy và runtime tests riêng.

**PASS:** học viên giải thích được phạm vi chính xác của script, không nới allowlist hoặc tự bỏ qua unknown để đạt màu xanh.

## 21. Lab C — Xem và thử quy trình build Linux đa kiến trúc một cách an toàn

### 21.1. Mục tiêu

Hiểu công cụ Buildx target platforms và hậu quả của `BUILDPLATFORM`/`TARGETPLATFORM` khi cross-compile. Lab **không cài binfmt bằng privileged container** và **không push vào registry chung**.

### 21.2. Prerequisites

- Dự án Go test có `go.mod`/`go.sum`/`./cmd/app` và Dockerfile ở mục 5.3 đã được sửa để pin trusted builder image.
- Docker Buildx được cài trên một sandbox có build permissions; network tới dependency mirror đã approved nếu cần.
- Builder hỗ trợ multi-platform output hoặc có Linux amd64/arm64 native nodes; nếu không, làm manifest/code review thay build.
- Không có credentials thật trong source/Build args, không sử dụng `--privileged`, không mount host Docker socket vào image.

### 21.3. Kiểm thông tin builder

~~~sh
docker buildx version
docker buildx ls
# Trên sandbox được phép, bootstrap có thể khởi động builder.
docker buildx inspect --bootstrap
~~~

Ghi lại Buildx/BuildKit version, builder driver, platforms được hỗ trợ và toolchain image digest. Nếu ARM emulation không có sẵn, **không tự cài** bằng root/privileged trong lab; báo `NOT EXECUTED` cho build ARM.

### 21.4. Lệnh build không đẩy registry

~~~sh
# Sinh file OCI archive trong THƯ MỤC LAB CỦA HỌC VIÊN, không phải module worker.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --output type=oci,dest=./multiarch-lab.oci.tar \
  .
~~~

Khả năng OCI exporter với multi-platform phụ thuộc build driver/version; nếu không hỗ trợ, thay bằng **mỗi platform một output riêng** hoặc dùng registry sandbox riêng có phê duyệt. Khi build thành công, kiểm các nền tảng trong archive bằng công cụ OCI-aware và đối chiếu expected digests. Không khuyến khích `--load` nhiều platform vào classic Docker image store khi không hỗ trợ.

### 21.5. Native smoke tests và ABI checks

Một file OCI archive không chứng minh binary ARM đúng. CI production nên chạy:

- Startup + health check trên Linux amd64 runner.
- Startup + health check trên Linux arm64 runner.
- Test native dependencies, crypto acceleration, static/dynamic linking và CPU feature compatibility.
- Kiểm actual image config OS/arch, entrypoint, UID, filesystem permission.
- Scan/SBOM từng child sau build, đối chiếu source/builders với provenance.

**PASS:** học viên trình bày lý do không thể coi metadata alone là binary correctness, và không cần privileged QEMU installer. Nếu không có ARM runner, đánh dấu native ARM smoke `UNKNOWN`, không giả PASS.

## 22. Lab D — Review manifest Kubernetes Linux/Windows không cần tạo Pod

### 22.1. Mục tiêu

Đánh giá sự tương thích giữa `spec.os.name`, node selectors, Linux securityContext, Windows user options và HostProcess policies. Bài lab **chỉ đọc YAML và thực hiện dry-run** ở mức được phép; không deploy Windows/HostProcess Pod.

### 22.2. Hai manifest để so sánh

Sử dụng Pod Linux ở mục 7.2 và Pod Windows ở mục 8.4. Học viên lập bảng:

| Trường | Linux | Windows | Kết luận |
| --- | --- | --- | --- |
| `spec.os.name` | linux | windows | Bắt buộc khớp mục tiêu |
| `kubernetes.io/os` | linux | windows | Scheduler dùng selector |
| `kubernetes.io/arch` | amd64/arm64 theo target | amd64 theo approved build | So index child |
| Windows build label | Không cần | Có nếu cần match build | Node/image compatible |
| `seccompProfile` | RuntimeDefault | Không khai Linux field | OS-specific |
| `capabilities.drop` | ALL | Không khai Linux field | OS-specific |
| `readOnlyRootFilesystem` | Khi phù hợp | Không khai | Windows unsupported |
| `windowsOptions.runAsUserName` | Không cần | ContainerUser nếu phù hợp | Windows-specific |
| `windowsOptions.hostProcess` | Không áp | Cấm mặc định | Privilege control |
| Registry image digest | Approved index | Approved Windows index/child | Actual child evidence |

### 22.3. Câu hỏi bắt buộc

1. Vì sao `spec.os.name=windows` chưa đủ để scheduler chọn Windows node?
2. Nếu Windows Pod có `seccompProfile: RuntimeDefault`, hướng xử lý đúng là gì?
3. Nếu node pool Windows có taint `os=windows:NoSchedule`, chỉ toleration có ép placement đúng OS không?
4. Nếu image chỉ có Linux/amd64 child nhưng Pod chọn arm64 node, lỗi có thể ở lớp nào?
5. Nếu Windows HostProcess bị deny, có nên tắt policy cả namespace không?
6. Học viên có thể chứng minh ContainerUser có hiệu quả chỉ từ text YAML không?

**Đáp án:** (1) scheduler không dùng OS field, cần selector/affinity. (2) bỏ field Linux unsupported, dùng Windows controls. (3) không; thêm selector thích hợp. (4) image index/child/arch mismatch. (5) không; điều tra access cần thiết, exception chặt khi có lý do. (6) chưa; cần image runtime, ACL/permission evidence.

### 22.4. Dry-run ở sandbox có quyền

~~~sh
# Sau khi thay placeholders bằng manifests có cấu trúc hợp lệ.
# Client dry-run có thể cần API discovery nhưng không tạo Pods.
kubectl apply --dry-run=client -f linux-pod.yaml
kubectl apply --dry-run=client -f windows-pod.yaml
~~~

`--dry-run=client` kiểm được một phần parsing/schema nhưng **không chứng minh admission server-side, node compatibility, scheduler placement hoặc image security**. Server-side dry-run (nếu có quyền dùng và webhook hỗ trợ) cũng không chứng minh runtime. Nếu không có kubeconfig, dùng static manifest review; không tạo credentials cho lab.

### 22.5. Điều kiện PASS

Học viên nêu đúng các trường không tương thích và bộ kiểm soát Windows riêng, không chạy HostProcess, không nới cluster quyền, phân biệt dry-run PASS với runtime PASS.

## 23. Lab E — Tabletop: multi-arch release có lỗ hổng policy

### 23.1. Tình huống giả lập

Một release cho ba node pools có hồ sơ:

~~~text
Release: ledger-api 3.1.0
Approved platforms:
  linux/amd64
  linux/arm64
  windows/amd64 on approved Windows Server build

Registry tag: registry.example.test/ledger/api:3.1.0
Index digest: sha256:<INDEX_1>

Child A: linux/amd64 sha256:<A>
  signature PASS; SBOM PASS; vulnerability scan PASS; smoke PASS
Child B: linux/arm64 sha256:<B>
  signature PASS; SBOM MISSING; scan NOT RUN; smoke PASS
Child C: windows/amd64 sha256:<C>
  signature PASS; SBOM PASS; Windows base scan UNKNOWN
  Windows host build compatibility NOT TESTED

CI summary: GREEN — because amd64 scanner had no critical findings
Registry tag updated later to index sha256:<INDEX_2>
~~~

Các identifiers và outcomes **hoàn toàn giả định**.

### 23.2. Nhiệm vụ theo vai trò

**Build engineer:** tìm lý do index/child mapping đổi, kiểm build target và provenance. **Security engineer:** xác định biến thể nào thiếu scan/SBOM, kiểm policy fail-closed. **Platform engineer:** xác nhận node OS/arch/build, image selection, scheduler constraints. **SRE:** quyết định release/rollback và giữ SLO. **Registry owner:** điều tra tag mutation và quyền push.

### 23.3. Mười câu hỏi cần trả lời

1. Vì sao CI GREEN vẫn phải chặn release?
2. Child A PASS có bù được cho B thiếu SBOM/scan không?
3. Child C signature PASS có chứng minh Windows base CVE-free không?
4. Tag trỏ `INDEX_2` còn dùng kết quả kiểm `INDEX_1` được không?
5. Cần bind SBOM/scan/provenance theo index hay child digest?
6. Cần kiểm Windows host build label và patch status ở bước nào?
7. Nếu một descriptor `unknown/unknown` là attestation, có nên fail tất cả không?
8. Nếu `unknown/unknown` là runnable image bị khai sai, có được skip không?
9. Nếu chỉ Linux workloads đang production, Windows child có thể được phép đứng trong index mà chưa approved không?
10. Muốn mở rollout, những evidence nào còn thiếu?

### 23.4. Định hướng kết luận

**FAIL** release theo chính sách: ARM64 thiếu SBOM/scan, Windows scan chưa có khả năng xác minh/compatibility chưa test, tag đã trỏ index mới. Cần pin digest `INDEX_2` hoặc quay lại signed index đã approved; inventory lại children; verify SBOM/scan/provenance đúng từng child; kiểm OS/arch/build runtimes; promote immutable digest và canary; audit tag mutation/push permissions. Không bịa output scanner Windows hoặc bỏ ARM variant khỏi dashboard để có màu xanh.

### 23.5. Mẫu quyết định

~~~text
INCIDENT / RELEASE GATE EXERCISE
Case ID:
Recorded UTC time:
Registry/tag and approved index digest:
Observed index digest:
Expected platform tuples:
Observed runnable child digests:
Child A SBOM / scan / provenance / runtime test:
Child B SBOM / scan / provenance / runtime test:
Child C SBOM / scan / provenance / runtime test:
Extra/unknown descriptors classification:
Windows host-image build compatibility:
Index promotion/signing status:
Evidence links (no credentials):

Decision: PASS / FAIL / UNKNOWN
Blocked platforms:
Owner/approver:
Remediation:
Rollback target index digest:
Retest:
~~~

### 23.6. Rubric

| Tiêu chí | Điểm |
| --- | ---: |
| Phát hiện thiếu child evidence và không chấp nhận CI GREEN | 3 |
| Phân biệt index digest/tag với child digest | 2 |
| Xử lý đúng Windows build/OS policy | 2 |
| Nhận diện registry mutation + signature validity | 2 |
| Đưa ra release decision và rollback evidence | 1 |
| **Tổng** | **10** |

### 23.7. Nguyên tắc an toàn chung cho năm lab

Không bài nào yêu cầu tạo credential, khai thác container, cài QEMU privileged trên host, bật Windows HostProcess, sửa admission production, scan dữ liệu khách hàng hoặc push image ra public registry. Nếu thiếu công cụ/đặc quyền, ghi `NOT EXECUTED`/`UNKNOWN`, làm phần offline/manifest review và nêu giới hạn bằng chứng.

## 24. Runbook: điều tra release đa nền tảng sai chính sách hoặc runtime mismatch

### 24.1. Khi nào kích hoạt?

- Registry tag/digest thay đổi ngoài pipeline promotion được duyệt.
- Admission phát hiện platform không nằm trong allowlist hoặc missing child attestation.
- Pipeline scanner báo unsupported OS nhưng vẫn xuất kết luận PASS.
- Windows image không khởi động sau node patch/upgrade.
- Pod `exec format error` trên ARM/amd64, hoặc `no matching manifest`.
- Security monitoring trên một node OS/arch thiếu agent.
- Child digest chạy khác child đã scan/ký; asset inventory không giải thích được.
- Một Windows HostProcess Pod mới xuất hiện ngoài break-glass policy.

### 24.2. Bước 1 — Xác định phạm vi và bảo toàn chứng cứ

Ghi UTC timestamp, registry/repository/tag, **index digest**, child digests/platforms, build source/revision, builder identity, SBOM/scan/provenance IDs và node pools. Giữ evidence trong kho có access controls; không dump registry passwords, Kubeconfig, ServiceAccount token hoặc Secrets. Nếu nghi tag bị thay, bảo toàn registry audit logs và xác định jobs/actors có quyền push.

### 24.3. Bước 2 — Phân loại sự cố

| Loại | Ví dụ | Team đầu mối |
| --- | --- | --- |
| Integrity | Index tag đổi, digest khác được ký | Registry/Supply chain/Security |
| Coverage | Arm64/Windows child chưa có SBOM/scan | Build/Security |
| Compatibility | Windows base version khác node build | Windows platform/SRE |
| Scheduling | Windows Pod thiếu selector, bị đưa nhầm OS | Kubernetes platform/SRE |
| Runtime security | Linux seccomp thiếu; Windows HostProcess trái policy | Runtime security |
| Node patch | Host kernel/Windows patch thiếu hoặc bất nhất | Node operations |
| Telemetry | Agent chỉ chạy Linux, bỏ Windows | Detection/Observability |

### 24.4. Bước 3 — Containment có kiểm soát

- **Dừng promotion** digest không qua gate và giữ immutable approved digest.
- Tạm dừng rollout/tách workload khỏi node pool không tương thích nếu có owner approval; không drain toàn cluster tùy tiện.
- Chặn image có unapproved platform child bằng admission/release policy đã được duyệt.
- Không xóa bằng chứng registry, image layers hoặc logs trước incident preservation.
- Với Windows HostProcess trái policy, phối hợp IR/platform để cô lập và đánh giá tác động host, không dùng `kubectl exec` từ tài khoản học viên.
- Nếu tag đã bị chỉnh trái phép, khóa credential/push scope liên quan, audit các image khác theo chính sách sự cố.

### 24.5. Bước 4 — Điều tra bản chạy thực

1. Mapping Pod → node OS/arch/Windows build → image reference.
2. Mapping image reference → root index digest → selected child digest.
3. So sánh child digest với SBOM/scan/signer/provenance.
4. Xác định từ khi nào image hoặc node được thay, ai phê duyệt.
5. Kiểm seccomp/LSM/capabilities trên Linux, Windows user/ACL/HostProcess trên Windows.
6. Kiểm audit/API access, registry events và application activity trong khoảng incident.
7. Phân loại impact: availability, data confidentiality/integrity, compliance và exploitability.

### 24.6. Bước 5 — Khôi phục và xác nhận

- Rebuild hoặc republish **đúng** platform children từ approved source/base/toolchain.
- Tạo SBOM/scan đầy đủ cho mọi runnable child và lấy exception review nếu thật sự cần.
- Verify lại index/signatures/provenance và promotion digest.
- Kiểm Node selectors/taints/Windows build, canary theo **từng OS/arch**, test application SLO.
- Kiểm Linux/Windows security policy và monitoring agent coverage.
- Ghi rollback digest và recovery criteria, không rollback sang tag mutable.
- Chỉ mở gate lại khi mọi required evidence PASS; UNKNOWN có owner/expiry và không ngầm coi đạt.

### 24.7. Điều kiện đóng incident

Incident được đóng khi đã xác định đúng root cause thuộc index/build/policy/runtime/node; affected variants và child digests được inventory; release bất hợp lệ bị chặn; quyền registry và supply-chain evidence được bảo toàn; remediation/canary/rollback PASS; monitoring gaps được xử lý; owner và corrective actions đã xác nhận. Nếu không có Windows runner hoặc image scanner hỗ trợ, ghi **coverage gap và quyết định không release** thay vì tuyên bố Windows an toàn.

## 25. Những ngộ nhận thường gặp về image đa nền tảng

| Ngộ nhận | Điều cần hiểu |
| --- | --- |
| “Một tag chỉ trỏ một image giống nhau ở mọi node.” | Tag có thể trỏ OCI index với nhiều child manifests. |
| “Image index là một binary có thể chạy trên tất cả CPU.” | Index là danh mục; runtime chọn image phù hợp. |
| “Index digest và child digest giống nhau.” | Chúng là hash các đối tượng khác nhau. |
| “Pin index digest khiến mọi node chạy cùng byte layers.” | Mỗi platform node có thể chọn child/layers khác nhau. |
| “Pin child amd64 phù hợp Deployment đa architecture.” | Child amd64 có thể fail trên arm64 nếu không hạn scheduling. |
| “Buildx --platform tự biên dịch binary đúng arch.” | Dockerfile/toolchain phải dùng đúng target vars/ABI. |
| “QEMU luôn có trên production host.” | Emulation cần runtime/binfmt support; không mặc định có. |
| “Builder hỗ trợ arm64 là đã native-test ARM.” | Build success khác native runtime validation. |
| “Image metadata arm64 bảo đảm binary ARM64.” | Binary copy sai stage có thể không match descriptor. |
| “Linux image chạy trực tiếp trên Windows container node.” | Kernel/runtime khác; Docker Desktop VM không thay node compatibility. |
| “Windows/amd64 dùng image của mọi Windows Server build.” | Windows base/host kernel compatibility cần kiểm. |
| “HostProcess dùng để khắc phục Windows image startup lỗi.” | HostProcess tăng quyền host; không phải compatibility fix. |
| “Windows privileged giống Linux privileged.” | Windows dùng HostProcess cho một số tác vụ host; semantics khác. |
| “Windows phải có seccomp RuntimeDefault để đạt Restricted.” | Linux seccomp field không áp Windows; PSS xử lý có điều kiện theo version. |
| “Mọi Pod chỉ cần `spec.os.name` là scheduler chọn đúng OS.” | Scheduler không dùng field đó để chọn node; cần selectors/affinity. |
| “Toleration os=windows ép Pod phải chạy Windows.” | Toleration không phải selector. |
| “Windows ContainerUser có quyền Linux UID 65532.” | Windows user/ACL khác POSIX UID/GID. |
| “Nano Server và Server Core cùng default user.” | Theo docs Nano Server thường ContainerUser; Server Core thường ContainerAdministrator. |
| “Secret trên Windows node luôn nằm trên tmpfs như Linux.” | Windows có rủi ro cleartext at rest; cần ACL/disk encryption. |
| “gMSA chính là Kubernetes ServiceAccount.” | gMSA là domain identity khác K8s API SA. |
| “Lệnh inspect registry chứng minh image không có CVE.” | Inspect chỉ cho metadata; cần scan và evidence. |
| “Scan index thành công chắc chắn quét mọi child.” | Scanner có thể chỉ chọn default/local arch. |
| “Nếu scanner không hỗ trợ Windows, không có CVE nghĩa PASS.” | Unsupported là UNKNOWN/FAIL theo gate, không PASS. |
| “Một SBOM gắn tag đủ cho mọi platform.” | Package inventories khác; bind theo child digest/platform. |
| “SBOM là bằng chứng lỗ hổng đã được khắc phục.” | SBOM là inventory; scan/triage/remediation riêng. |
| “Một scanner dùng cùng CVE mapping cho Debian và Windows.” | OS/package/advisory sources khác nhau. |
| “Image scan đã bao gồm host Linux/Windows patches.” | Container user-space scan không thay node OS patch management. |
| “Ký index chứng minh mọi child CVE-free.” | Signature xác minh artifact integrity/identity, không chứng minh scan coverage. |
| “Ký amd64 child đồng nghĩa đã ký toàn bộ index.” | Signatures/subjects và scope phải được phân biệt. |
| “Index không cần re-evaluate khi thêm child mới.” | Root digest thay đổi và policy platform set phải review lại. |
| “Descriptor unknown/unknown chắc chắn là runnable.” | Có thể là attestation-only artifact; phải phân loại. |
| “Mọi unknown/unknown đều có thể bỏ qua.” | Unknown runnable/descriptors bị lạm dụng có thể bypass policy. |
| “Buildx --sbom tự có evidence ở mọi registry.” | Exporter/registry/tool version và attestation presence cần xác minh. |
| “Tag staging và production giống nhau thì digest giống nhau.” | Tag mutable và registry conversion có thể làm digest khác. |
| “Admission CEL luôn truy vấn được registry để xem platform.” | Admission object-only thường cần image policy service/catalog. |
| “PSS Restricted cho Linux đồng nghĩa Windows đã được harden.” | Cần Windows-specific user/ACL/HostProcess/patch checks. |
| “Một chính sách seccomp toàn cluster tốt nhất.” | Policy phải phân nhánh OS mà vẫn fail closed khi OS mismatch. |
| “No matching manifest là lỗi RBAC.” | Thường là platform/image index mismatch, không phải Kubernetes API quyền. |
| “exec format error nên chữa bằng privileged.” | Sai architecture/ABI/build artifact, không cần nâng quyền. |
| “Sau rollout chỉ nhìn image tag là biết child nào chạy.” | Phải correlate index/child digest với node OS/arch/runtime. |
| “Pod imageID luôn là child digest chính xác.” | Định dạng runtime/CRI có thể khác; cần xác minh. |
| “Bị Windows image mismatch thì đổi scheduler sang Linux node.” | Windows image không chạy trên Linux node; sửa base/node compatibility. |
| “Một DaemonSet Linux bảo vệ đủ node Windows.” | Mixed-OS cluster cần telemetry/security agents theo OS. |
| “Chỉ có Linux amd64 là production thì thêm Windows child tùy ý.” | Unapproved extra runnable platform cần release-policy quyết định. |
| “Một CVE không xuất hiện trên ARM nghĩa ARM chắc chắn safe.” | Cần đảm bảo scanner hỗ trợ ARM và coverage đầy đủ. |
| “UNKNOWN là PASS vì chưa phát hiện lỗi.” | Thiếu bằng chứng là UNKNOWN; gate mặc định chặn. |
| “Dry-run manifest có thể chứng minh Pod sẽ chạy.” | Dry-run không chứng minh image selection, runtime/kernel/Windows build. |
| “Đã có image signed là không cần node/runtime audit.” | Supply chain integrity bổ trợ, không thay runtime monitoring/patching. |

## 26. Bốn mươi lăm câu hỏi ôn tập và gợi ý trả lời

**1. Multi-platform image là gì?**  
Là một tham chiếu image có thể mô tả nhiều child manifests cho các OS/CPU architectures khác nhau, thường thông qua OCI image index/Docker manifest list.

**2. OCI index và child image manifest khác nhau thế nào?**  
Index chứa descriptors tham chiếu tới image manifests; child manifest chứa references đến config và layers của một biến thể.

**3. Tag có bất biến không?**  
Thông thường không, registry tag có thể đổi. Digest pin xác định content object theo hash; cần kiểm trust/promotion.

**4. Vì sao index digest khác child digest?**  
Index và child manifest là các objects khác bytes; hash của mỗi object độc lập.

**5. Khi node arm64 pull một multi-platform index, điều gì xảy ra?**  
Runtime/registry client tìm child phù hợp `linux/arm64` và các constraints; nếu không có, có thể fail khi pull/start.

**6. Một image index có thể chứa Windows và Linux children không?**  
Có thể ở mức manifest index; khả năng triển khai phụ thuộc registry/runtime và node OS compatibility.

**7. OCI `platform` chứa những trường nào quan trọng?**  
`os`, `architecture` và tùy chọn `variant`, `os.version`, `os.features`.

**8. `os.version` hữu ích nhất ở đâu?**  
Ở các nền tảng cần OS version matching, đặc biệt Windows base image với host kernel/build.

**9. `variant` có ý nghĩa gì?**  
Ghi CPU/ISA variant như `arm/v7` hoặc `arm64/v8`; có thể ảnh hưởng compatibility.

**10. Cùng tag có thể có CVEs khác nhau theo platform không?**  
Có, vì base layers/packages/native libs và OS advisories khác nhau.

**11. Buildx hỗ trợ những chiến lược build nào?**  
Native multi-node builders, cross-compilation và emulation (QEMU) nếu môi trường hỗ trợ.

**12. Vì sao không tự cài QEMU bằng privileged trên host sản xuất?**  
Tác động host-level/binfmt và tạo attack surface; nên dùng isolated approved builders.

**13. `BUILDPLATFORM` khác `TARGETPLATFORM` thế nào?**  
BUILDPLATFORM là builder runtime, TARGETPLATFORM là nền tảng output image mục tiêu.

**14. `TARGETOS`, `TARGETARCH` được dùng cho gì?**  
Truyền OS/architecture mục tiêu cho compiler/toolchain, ví dụ Go cross-compile.

**15. Vì sao image metadata đúng arch nhưng binary vẫn sai?**  
Dockerfile có thể COPY binary build host arch hoặc build flags/native dependencies sai.

**16. Lệnh nào xem remote index mà không chạy image?**  
`docker buildx imagetools inspect repo@sha256:<INDEX_DIGEST>` hoặc công cụ OCI/registry read-only tương đương.

**17. `docker image inspect` local có đủ để kiểm mọi platform không?**  
Không; local store có thể chỉ chứa một child đã pull. Dùng registry index inspection.

**18. Khi gặp `unknown/unknown` cần làm gì?**  
Kiểm mediaType/artifactType, phân biệt attestation với runnable child; unknown không tự được bypass.

**19. Vì sao scan một index có thể bỏ sót?**  
Scanner có thể chỉ chọn platform local hoặc không hỗ trợ Windows/ARM variants.

**20. SBOM nên bind với gì?**  
Ít nhất child manifest digest/platform và release index mapping; không chỉ mutable tag.

**21. Windows child nên dùng scanner nào?**  
Scanner được xác nhận hỗ trợ Windows package/base image/advisory semantics; không giả định Linux-only scanner đủ.

**22. Container image scan có thay kernel/node patching không?**  
Không. Host kernel/Windows node/runtime patch là layer riêng.

**23. Ký index chứng minh điều gì?**  
Signer/identity tin cậy đã ký digest index theo policy; không tự chứng minh mọi child scan PASS.

**24. Ký một child có chứng minh toàn index được duyệt không?**  
Không. Phải verify index/root và scope/evidence của tất cả children.

**25. Một child chưa có scan có được coi PASS nếu các child khác sạch không?**  
Không. Mark UNKNOWN/FAIL và chặn theo gate.

**26. Mục tiêu của platform allowlist là gì?**  
Chỉ cho runnable children thuộc OS/architecture/variant/build đã được phê duyệt.

**27. Vì sao phải kiểm cả extra platforms?**  
Entry thừa là attack surface/release scope chưa được review, có thể được node khác chọn.

**28. `spec.os.name` có ép scheduler chọn node tương ứng không?**  
Không. Kubernetes scheduler không dùng field này làm node selector.

**29. Làm sao đặt Windows Pod lên Windows node?**  
`nodeSelector`/node affinity theo `kubernetes.io/os=windows` và Windows build, cộng toleration nếu node bị taint.

**30. Toleration có tác dụng gì?**  
Cho phép Pod chịu một node taint tương ứng; không đảm bảo placement đúng OS khi không có selector.

**31. Windows node build label nào hữu ích?**  
`node.kubernetes.io/windows-build`, cần kiểm với base image/host compatibility.

**32. Vì sao Kubernetes Windows Pods không có seccomp/SELinux?**  
Đó là các Linux-specific kernel security mechanisms; Windows dùng mô hình khác.

**33. Trường nào dùng chọn user Windows container?**  
`securityContext.windowsOptions.runAsUserName`, ví dụ ContainerUser khi app hỗ trợ.

**34. ContainerAdministrator và ContainerUser khác nhau ra sao?**  
ContainerAdministrator có privileges rộng hơn; ContainerUser thích hợp hơn cho ứng dụng không cần admin. Defaults Nano/Server Core có thể khác.

**35. Windows HostProcess nên dùng cho ứng dụng thông thường không?**  
Không. Nó có quyền truy cập host cao, chỉ dùng cho platform agents được duyệt và cô lập.

**36. Làm sao bảo vệ Secret data trên Windows node?**  
File ACLs, disk encryption như BitLocker, node access controls và Secret lifecycle management.

**37. gMSA có phải Kubernetes API ServiceAccount không?**  
Không. gMSA là danh tính Windows/Active Directory, khác Pod SA/RBAC.

**38. PSS phiên bản mới xử lý seccomp với Windows thế nào?**  
Từ v1.25, một số Restricted checks Linux-only áp khi `spec.os.name != windows`; phải xác minh version và admission policy.

**39. Vì sao policy xem OS field thôi là chưa đủ?**  
Cần kiểm field khớp node selector và image child OS; tránh mismatch/bypass.

**40. Phải lưu bằng chứng runtime nào sau rollout?**  
Pod, node OS/arch/build, imageID/CRI mapping, selected child digest nếu xác minh được, security context và tests.

**41. `imageID` trong Pod status có luôn là child manifest digest không?**  
Không bảo đảm; định dạng tùy runtime/CRI và cần correlate với registry/CRI inspection.

**42. `exec format error` gợi ý lỗi gì?**  
Binary architecture/ABI không khớp runtime, có thể do build/copy sai target.

**43. Vì sao Windows image không chạy sau node upgrade?**  
Có thể do Windows base OS/kernel build incompatibility; cần host/image compatibility matrix.

**44. Khi nào phải ghi UNKNOWN?**  
Khi scanner không hỗ trợ platform, thiếu SBOM/test, chưa kiểm child digest, thiếu node evidence hoặc registry unavailable.

**45. Tiêu chí release đa nền tảng an toàn là gì?**  
Mọi platform cần thiết có child đúng, không có biến thể ngoài allowlist, index/child integrity và supply-chain evidence PASS, OS-specific security policy và runtime compatibility được kiểm chứng, rollback có sẵn.

## 27. Checklist production: artifact, OS policy, runtime và evidence

### 27.1. Phạm vi, inventory và ownership

- [ ] Workload/service, owner, release/source revision, CI pipeline và registry được xác nhận.
- [ ] Danh sách node pools thực tế có `kubernetes.io/os`, `kubernetes.io/arch` và Windows build nếu có.
- [ ] Tập required/allowed OS/architecture/variant/build được ghi bằng policy version.
- [ ] Mỗi supported platform có owner, runtime support window và rollback strategy.
- [ ] Những platform ngoài danh sách allowed bị reject, không bị skip chỉ vì không có node hiện tại.
- [ ] Nếu một platform là optional, đã ghi rõ release policy: publish hay không, ai phê duyệt và thời hạn.
- [ ] Image references dùng approved registry/namespace và immutable digest cho production.
- [ ] CI/registry credentials là least privilege, tách push/promotion/pull.
- [ ] Build jobs không có long-lived secrets trong Dockerfile/layers/logs/artifacts.
- [ ] Windows build compatibility được quản lý như một policy dimension, không chỉ label trên tag.

### 27.2. OCI index/manifest completeness

- [ ] Root index digest được ghi và đối chiếu đúng registry sau promotion.
- [ ] Image index mediaType được nhận diện; không nhầm với single manifest.
- [ ] Mọi runnable child descriptors được liệt kê kèm digest và platform fields.
- [ ] `os`/`architecture`/`variant`/`os.version`/`os.features` được kiểm khi liên quan.
- [ ] Không có duplicate/ambiguous runnable descriptors với selection behavior không được phê duyệt.
- [ ] Child manifest digest và image config OS/arch nhất quán với index descriptor.
- [ ] Unknown/nested/attestation-only descriptors được phân loại theo mediaType/artifactType, không skip bừa.
- [ ] Không có runnable platform thừa không thuộc allowlist.
- [ ] Mọi required platform có child trong index đã approved.
- [ ] Có cảnh báo khi root index/child digests thay đổi trên một tag.
- [ ] Registry copy/promotion không làm mất referrers/attestations hoặc đổi digest không được re-approve.
- [ ] Có thể resolve root index digest và từng child digest từ production registry bằng read-only tools.

### 27.3. Build/test matrix

- [ ] Source revision, Dockerfile, build args và builder identity được ghi cho từng platform.
- [ ] Base image digest/toolchain version được pin và phê duyệt theo OS/build.
- [ ] Buildx native/cross/emulation mode được ghi; không coi emulated build là native validation.
- [ ] `BUILDPLATFORM`/`TARGETPLATFORM`/`TARGETOS`/`TARGETARCH` được dùng đúng, không chép binary sai target.
- [ ] Các native modules/CGO/runtime libraries tương thích target ABI.
- [ ] ARM variant/CPU baseline không yêu cầu instruction sets node không hỗ trợ.
- [ ] Linux amd64 smoke test/health checks có evidence.
- [ ] Linux arm64 smoke test/health checks có evidence nếu required.
- [ ] Windows process-isolated container startup đã test với host/build node phù hợp nếu required.
- [ ] Không dùng QEMU/binary emulation installer đặc quyền trên production/shared node ngoài policy.
- [ ] Windows image pipeline dùng builder/runner được duyệt và compatibility matrix theo release.
- [ ] Test failure được phân loại theo platform; không gộp green status chung bỏ qua một variant.

### 27.4. SBOM, CVE, provenance và integrity

- [ ] Root image index signature được verify theo issuer/signer/trust policy.
- [ ] Child digest provenance hoặc root attestation có per-child mapping có thể kiểm.
- [ ] Signed attestation subject digest đúng với artifact thực, không bind theo mutable tag.
- [ ] Có SBOM cho từng required runnable child, theo format và package discovery được duyệt.
- [ ] Scanner ghi supported OS/arch, version, advisory DB timestamp và package coverage.
- [ ] Windows variants dùng scanner có hỗ trợ Windows base/OS advisories.
- [ ] Linux distro advisory mapping dùng đúng distro và architecture.
- [ ] CVE severities/EPSS/exploitability nếu dùng được đánh giá theo platform/risk, không lấy nhầm findings child khác.
- [ ] Không chấp nhận missing SBOM, unsupported scanner hoặc scan timeout như PASS.
- [ ] VEX/exception có subject digest, justification, owner, expiry và review/compensating controls.
- [ ] Base images được patch và image rebuild khi CVE được fix, không chỉ patch host.
- [ ] Host Linux kernel/Windows Server patches được theo dõi riêng container image scan.

### 27.5. Kubernetes OS policy và node hardening

- [ ] Pod và workload templates khai `spec.os.name` theo OS mục tiêu.
- [ ] `nodeSelector`/affinity khớp OS/arch; không dùng OS field như scheduling mechanism.
- [ ] Windows node build label và base image version được đối chiếu theo compatibility docs.
- [ ] Taints/tolerations được cấu hình chặt, không có catch-all tolerations vô cớ.
- [ ] Linux Pods đáp ứng seccomp, capabilities, non-root, LSM và rootfs/mount policy theo node version.
- [ ] Windows Pods không chứa các securityContext Linux-only fields không hỗ trợ.
- [ ] Windows app ưu tiên ContainerUser/least ACL permissions theo use case.
- [ ] HostProcess bị cấm ở application namespaces, exception được audit và hạn chế.
- [ ] Windows Secrets at rest trên node có NTFS ACL và disk encryption theo chính sách.
- [ ] gMSA/credentialSpec chỉ được cấp cho workload cần, với AD permission review.
- [ ] Windows CNI/CSI/NetworkPolicy/monitoring support được xác nhận theo node version/runtime.
- [ ] Pod Security Admission enforce/audit/warn/version và exemptions được kiểm, không mặc định PSS Linux áp cho Windows.
- [ ] Admission enforce consistency giữa Pod OS, node selectors và approved image platform metadata.
- [ ] Admission bảo vệ Workload templates cùng Pod creation path, có fail-closed behavior cho unknown.
- [ ] RBAC/ServiceAccount/secrets management được áp dụng nhất quán cho các OS.

### 27.6. Runtime verification và rollout

- [ ] Pod thực tế chạy trên expected node OS/arch/build, không chỉ desired template.
- [ ] ImageID/CRI mapping được tương quan với selected child digest hoặc ghi rõ chưa xác minh.
- [ ] Runtime health/smoke/liveness/functional tests PASS riêng từng platform.
- [ ] Không có `no matching manifest`/`exec format error`/Windows hcsshim incompatibility trong canary.
- [ ] Windows/Linux security profiles/users có bằng chứng effective runtime, không chỉ YAML.
- [ ] Monitoring/logging/EDR agents cover toàn bộ allowed OS/architecture nodes.
- [ ] Registry, kubelet, image pull và admission errors được theo dõi phân loại đúng lớp.
- [ ] Release notes nêu clearly platform support và Windows minimum compatible build.
- [ ] Rollback target là immutable index digest hoặc đúng OS-specific child/node pool.
- [ ] Canary và rollback đã tập dượt qua node pools đại diện, không làm gián đoạn production vì lab.

### 27.7. Evidence, governance và kiểm tra lại

- [ ] Mọi quyết định PASS/FAIL/UNKNOWN có evidence ID, timestamp, owner và policy version.
- [ ] Không có evidence giả hoặc scan report gắn nhầm digest.
- [ ] Exception có phạm vi platform, mitigation, approver và expiration.
- [ ] CI kiểm root index/child set ở bước publish và sau registry promotion.
- [ ] Review trigger gồm thêm architecture/node pool, Windows node upgrade, base image rebuild, scanner upgrade, signing key change và Kubernetes version upgrade.
- [ ] Audit registry tag/manifest changes và quyền push/delete được bật.
- [ ] Security report phân biệt image scan, host OS patch và runtime compatibility.
- [ ] Không public registry credentials, SBOM nội bộ nhạy cảm, token hoặc thông tin khách hàng trong evidence.
- [ ] Runbook rollback/containment có người chịu trách nhiệm và được kiểm thử.

### 27.8. Mẫu phiếu kiểm chứng image đa nền tảng

~~~text
MULTI-PLATFORM IMAGE SECURITY REVIEW
Review ID / UTC timestamp:
Environment / cluster / owner:
Workload / namespace / application revision:
Registry repository:
Tag (informational, mutable):
Root index digest (immutable):
Index mediaType / signature status / trust identity:
OCI artifact/referrer classification:

POLICY
  Policy name/version:
  Required platform set:
  Allowed platform set:
  Allowed Windows Server releases/build labels:
  Restricted/PSS version and exceptions:

CHILD MATRIX (one row for EVERY runnable child)
  OS / architecture / variant:
  Windows os.version / features if relevant:
  Child manifest digest:
  Image config OS/arch consistency:
  Base image digest and patch:
  Build recipe/revision/builder:
  Provenance subject and verification:
  SBOM ID, schema, digest binding:
  Scanner name/version/DB timestamp:
  Vulnerability policy outcome:
  Runtime smoke test runner + result:
  Node OS/arch/Windows build compatibility:
  OS-specific security controls:
  PASS / FAIL / UNKNOWN:

DEPLOYMENT
  Pod spec.os.name:
  Pod nodeSelector/affinity/taints:
  Actual scheduled node OS/arch/build:
  imageID / selected child verification method:
  ServiceAccount/Secret policy:
  Runtime monitor/EDR coverage:
  Canaries and SLO:

CONTROL / EVIDENCE
  Index and child digest consistency:
  Registry promotion/re-sign/referrer validation:
  Unexpected runnable platform descriptors:
  Admission policy decision:
  Vulnerability/security exceptions and expiry:
  Evidence link/reference (no raw credentials):
  Reviewer / owner / approver:

DECISION: PASS / FAIL / UNKNOWN
Missing evidence and owner:
Remediation/rollback:
Next review trigger:
~~~

Không lưu token hoặc registry password trong phiếu. Với trường không có quyền xác minh hoặc scanner không hỗ trợ, ghi `UNKNOWN` có owner/hạn xử lý; không ghi PASS theo trạng thái pipeline “green” nếu thiếu coverage.

### 27.9. PASS/FAIL/UNKNOWN áp dụng thống nhất

- **PASS:** mọi required child có evidence hợp lệ, không có unapproved runnable entries, index/promotion integrity và OS-specific Kubernetes/runtime compatibility đã kiểm, rollback/monitoring sẵn sàng.
- **FAIL:** unapproved platform, scan/policy violation, signature không hợp lệ, digest mismatch, HostProcess không được phép hoặc incompatibility đã xác nhận.
- **UNKNOWN:** thiếu scanner/support, không xác minh được child running digest, thiếu Windows build evidence, registry không truy cập được hoặc chưa test native runtime. Theo policy chặt, UNKNOWN chặn release đến khi có phê duyệt exception.

## 28. Tài liệu tham khảo chính thức và kiểm chứng theo version

Các liên kết sau là **nguồn tham khảo chính thức**, phù hợp để xác minh những quy tắc OS/platform có thể thay đổi. Khi dùng cho production, mở trang tương ứng cluster/compiler/scanner version thực và lưu evidence version, không suy rằng mọi cụm Kubernetes có cùng OS feature support.

| Nguồn | Nội dung đối chiếu |
| --- | --- |
| [OCI Image Index Specification](https://github.com/opencontainers/image-spec/blob/main/image-index.md) | Index mediaType, descriptors, platform.os/architecture/variant/os.version/os.features, nested indexes |
| [OCI Image Configuration](https://github.com/opencontainers/image-spec/blob/main/config.md) | Image config OS/architecture, entrypoint, user và runtime defaults |
| [Docker Multi-platform Builds](https://docs.docker.com/build/building/multi-platform/) | Buildx targets, emulation, native multi-node builders, cross-compilation |
| [Docker buildx build CLI](https://docs.docker.com/reference/cli/docker/buildx/build/) | Build `--platform`, `--push`, `--load`, output/attestation flags và builder limitations |
| [Docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/) | Inspect index/child digests, raw manifest JSON và per-platform metadata |
| [Docker SBOM Attestations](https://docs.docker.com/build/metadata/attestations/sbom/) | BuildKit SBOM generation, per-platform inspect templates và limitations |
| [Kubernetes Windows Containers](https://kubernetes.io/docs/concepts/windows/intro/) | Supported Windows runtime, `spec.os.name` và Windows-specific API limitations |
| [Kubernetes Windows User Guide](https://kubernetes.io/docs/concepts/windows/user-guide/) | Node selectors, `node.kubernetes.io/windows-build`, taints và OS scheduling |
| [Kubernetes Security for Windows Nodes](https://kubernetes.io/docs/concepts/security/windows-security/) | ContainerUser/Administrator, Secret data ACL/BitLocker, HostProcess và Windows protections |
| [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) | Baseline/Restricted, Linux-only checks và OS field version behavior |
| [Kubernetes Linux Kernel Security Constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/) | Seccomp/LSM/capabilities và Linux node assumptions |
| [Kubernetes HostProcess Pods](https://kubernetes.io/docs/tasks/configure-pod-container/create-hostprocess-pod/) | HostProcess preconditions, host-level trust boundary và use cases |
| [Microsoft Windows Container Version Compatibility](https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/version-compatibility) | Host/image build matching, LTSC versions, Windows isolation modes và patch compatibility |

### 28.1. Những gì cần version-pin trước khi kết luận

- OCI image spec version, client/runtime mediaType support và registry artifact/referrer capabilities.
- Docker Buildx/BuildKit version, build driver, image store/exporter và toolchain.
- Compiler architecture flags, CPU feature baseline và native dependencies.
- Kubernetes API/kubelet version, Windows support matrix và Pod `spec.os.name` behavior.
- Windows Server LTSC/base version/build, node patch level, process isolation compatibility.
- Pod Security Standards version và namespace enforce/audit/warn policies.
- CNI/CSI/CRI security and image-selection support theo OS.
- SBOM/scanner/signature/attestation tool versions và CVE database timestamp.
- Cloud/on-prem node pool architecture mix và platform-specific security agent availability.

### 28.2. Vì sao không chép nguyên manifest Windows từ Internet?

Windows build label, container base image, CNI, HostProcess, securityContext compatibility và Windows Server support có thể khác theo cluster. Manifest mẫu trong bài chỉ dùng để học cấu trúc; triển khai thật cần **approved Windows base digest**, runtime support và explicit owner. Một lệnh Docker `--isolation=hyperv` trên Windows host độc lập không có nghĩa Kubernetes Windows node hỗ trợ Hyper-V isolated Pods; Kubernetes docs cần được ưu tiên cho môi trường cluster.

## 29. Kết luận: đa nền tảng phải đi kèm bằng chứng đa nền tảng

OCI image index giúp phát hành một tham chiếu cho nhiều OS/CPU platforms, nhưng **không biến chúng thành cùng một filesystem hoặc cùng một attack surface**. Root index digest đại diện tập descriptors; mỗi runnable child manifest có digest, config, layers, SBOM, CVE findings, build provenance và runtime requirements riêng. Vì vậy phải kiểm **cả tính đầy đủ và tính độc quyền của tập platform**: không thiếu child cho node pool được hỗ trợ, không thừa runnable child chưa phê duyệt.

Trên Linux, áp least-privilege user, capabilities, seccomp, LSM và kernel/node hardening phù hợp. Trên Windows, xác minh base image–host build compatibility, ContainerUser/ACL, Windows Secrets at rest/BitLocker, gMSA khi cần và deny HostProcess mặc định. `spec.os.name` mô tả loại Pod và có vai trò policy/validation, nhưng **scheduler vẫn cần nodeSelector/affinity/taints/tolerations** phù hợp OS/arch/build. Security policy cần phân nhánh theo OS mà không biến một ngoại lệ Windows thành bypass cho Linux.

Trong CI/CD, việc build thành công `linux/amd64` không chứng minh `linux/arm64` đã test; scanner trả “green” không chứng minh Windows child có coverage; chữ ký index không thay per-child SBOM/CVE/provenance. Hãy pin immutable root digest, verify mọi child digests/evidence, test trên runner/node tương ứng và ghi `PASS`/`FAIL`/`UNKNOWN` trung thực. Sau rollout, đối chiếu actual node với child image/runtime security và giữ rollback theo digest.

Mục tiêu của **DEVSECOPS_CONTAINER_SECURITY** là làm cho image đa nền tảng **có thể kiểm toán và triển khai an toàn trên đúng hệ điều hành**, thay vì dùng một tag hoặc một lần scan để che những khác biệt về kernel, kiến trúc, base image và môi trường runtime.
