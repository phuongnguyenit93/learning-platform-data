# Image nhiều kiến trúc và khác biệt thành phần theo nền tảng

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Thiết kế image  
> **Chủ đề:** Image nhiều kiến trúc và khác biệt thành phần theo nền tảng  
>
> **Câu hỏi trọng tâm:** Cùng một tên `registry.example.com/team/api:v2.4.0` được chạy trên node x86-64 và ARM64. Vì sao **chỉ một tag hoặc một image index digest** vẫn có thể dẫn đến hai bộ binary, thư viện, package và kết quả quét CVE khác nhau? Cần build, kiểm thử, ký và kiểm chứng ra sao để cả hai nền tảng đều đáng tin cậy?

## 1. Mục tiêu học tập và phạm vi DevSecOps

Container image là artifact được xây dựng, phân phối qua registry và được runtime chọn để khởi chạy ứng dụng. Khi hệ thống có nhiều loại CPU/OS, một tên image có thể đại diện cho **tập các image cụ thể theo nền tảng**. Đây là tính năng thuận tiện cho vận hành nhưng đồng thời mở rộng bề mặt kiểm thử, quản trị dependency, SBOM, provenance và security policy.

Sau bài này, người học có thể:

1. Phân biệt `linux/amd64`, `linux/arm64`, `linux/arm/v7`, `windows/amd64` và ý nghĩa của **OS, architecture, variant, OS version**.
2. Giải thích vai trò của **OCI image index/manifest list**, **image manifest**, config và layer blobs.
3. Phân biệt **top-level index digest** với **child manifest digest**, Docker image ID/config digest và tag.
4. Mô tả cách Docker/container runtime chọn child image theo platform của daemon/node và ảnh hưởng của `--platform`.
5. So sánh build **native**, **emulation/QEMU** và **cross-compilation** trong Docker Buildx.
6. Viết Dockerfile multi-stage dùng `BUILDPLATFORM`, `TARGETOS`, `TARGETARCH` và `TARGETVARIANT` một cách đúng ngữ cảnh.
7. Nhận diện khác biệt binary ABI, thư viện C, driver/runtime, CPU feature, OS package và dependencies theo kiến trúc.
8. Xây dựng **SBOM và vulnerability scan theo từng child manifest/platform**, không chỉ xem kết quả index hoặc một architecture.
9. Gắn chữ ký, provenance/attestation, artifact identity và release gate với **đúng object digest và platform**.
10. Xử lý lỗi `no matching manifest`, `exec format error`, thiếu package, emulation không được hỗ trợ và mismatch khi rollout Kubernetes.
11. Thiết kế quy trình build/scan/test/promote/deploy/rollback cho node pool hỗn hợp.
12. Thực hiện các lab đọc registry, kiểm tra nền tảng và rà soát CI/manifest với hành động an toàn.

**Liên hệ module:** kiến thức này bổ sung trực tiếp cho thiết kế image nhỏ và tin cậy, scanning/SBOM, bảo vệ registry, Linux capabilities/host hardening, secrets, Pod/Kubernetes policies, runtime telemetry và incident response. Một image được pin digest vẫn cần kiểm tra **nội dung cho từng nền tảng được triển khai**.

## 2. “Platform” nghĩa là gì trong hệ sinh thái image?

### 2.1. Bộ định danh OS/architecture/variant

Các thành phần cốt lõi của platform trong OCI image descriptor thường là:

- **`os`:** hệ điều hành đích, ví dụ `linux` hoặc `windows`.
- **`architecture`:** kiến trúc CPU theo tên quy ước OCI/Go, ví dụ `amd64`, `arm64`, `arm`.
- **`variant`:** biến thể kiến trúc khi cần, thường thấy `v6`, `v7` với ARM 32-bit.
- **`os.version`/`os.features`** và các trường bổ sung trong một số nền tảng: có thể quan trọng cho compatibility, đặc biệt với Windows containers.

Cách viết phổ biến:

```text
<os>/<architecture>[/<variant>]

linux/amd64
linux/arm64
linux/arm/v7
linux/ppc64le
linux/s390x
windows/amd64
```

Không phải image nào cũng được phát hành cho mọi platform; danh sách trong image index mới là dữ liệu cần quan sát. Không khẳng định một tag có ARM64 chỉ vì nó đã có AMD64.

### 2.2. Tên kiến trúc ở Linux và Docker có thể khác nhau

| Linux/tool output thường gặp | OCI/Docker architecture | Ý nghĩa |
|---|---|---|
| `x86_64` từ `uname -m` | `amd64` | Kiến trúc 64-bit x86 |
| `aarch64` từ `uname -m` | `arm64` | Kiến trúc ARM 64-bit |
| `armv7l` trong một số môi trường | `arm/v7` | ARM 32-bit variant v7, cần kiểm tra thực |
| `i686` / `i386` | `386` | x86 32-bit, cần xét runtime support |

Không nên trực tiếp dùng string `uname -m` để tạo tên platform nếu chưa có lớp ánh xạ. Đặc biệt, kiểm tra **daemon host**, không chỉ terminal chạy Docker CLI: một CLI `amd64` có thể điều khiển ARM64 daemon từ xa.

### 2.3. Kiến trúc không đồng nghĩa tập lệnh CPU chi tiết

Hai CPU cùng nhận `linux/amd64` có thể khác nhau về **AVX, SSE, AES, x86-64 microarchitecture level**; hai ARM64 CPUs có thể khác instruction extensions. Docker/OCI platform label cơ bản **không tự mã hóa tất cả CPU features**.

Ví dụ:

- Một binary Go được build với `GOAMD64=v3` có thể đòi tập instruction không có trên một số node chỉ đáp ứng baseline amd64.
- Một native library biên dịch với `-march=native` trên build machine có thể không chạy trên CPU cũ hơn dù image đều ghi `linux/amd64`.
- Một image phụ thuộc GPU kernel/user-space driver không chỉ cần `linux/amd64` mà còn cần điều kiện thiết bị và driver trên host.

**Phép kiểm thử thực tế:** xây dựng với mức CPU feature tối thiểu được hỗ trợ bởi node pool, hoặc lên lịch workload vào node có CPU features phù hợp bằng các quy tắc được quản lý và kiểm chứng.

## 3. Image index, image manifest và layer là những đối tượng khác nhau

### 3.1. Top-level index là danh sách lựa chọn, không phải một filesystem

OCI image index (hoặc Docker manifest list) chứa **descriptors** của các child manifests và metadata chọn platform. Nó không tự chứa một root filesystem chạy được. Runtime sẽ chọn một image manifest phù hợp, sau đó lấy config và layers để tạo filesystem/container.

```mermaid
flowchart TD
    REF["Repository:tag hoặc repository@sha256:index"] --> IDX["OCI image index, digest I"]
    IDX -->|"linux/amd64"| X86["Image manifest amd64, digest M1"]
    IDX -->|"linux/arm64"| ARM["Image manifest arm64, digest M2"]
    X86 --> CFG1["Image config: entrypoint, env, user, rootfs"]
    X86 --> L1["Layers: binary x86-64, OS packages, app files"]
    ARM --> CFG2["Image config: entrypoint, env, user, rootfs"]
    ARM --> L2["Layers: binary ARM64, OS packages, app files"]
```

Một image single-platform có thể được tham chiếu trực tiếp tới manifest mà không cần image index. Index cũng có thể chứa descriptors cho metadata/attestations ngoài các platform chạy được.

### 3.2. Nội dung mỗi cấp

| Cấp | Chứa gì? | Điều người học cần nhớ |
|---|---|---|
| **Tag** | Tên tham chiếu tới manifest/index hiện tại trong registry | Có thể đổi mapping |
| **Index / manifest list** | Danh sách descriptors, digest, media type, platform và annotations | Một digest index có thể dẫn tới nhiều child khác nhau |
| **Image manifest** | Descriptor config + danh sách layer blobs | Thường gắn với một platform |
| **Image config** | OS, architecture, environment, entrypoint, user, rootfs diff IDs và metadata | Có digest riêng, thường là nguồn Docker image ID |
| **Layer blob** | Nội dung filesystem dưới dạng tar/compressed blob | Có digest riêng, có thể khác giữa kiến trúc |
| **Attestations / SBOM artifacts** | Chứng cứ nguồn gốc, dependency, scan hoặc signature theo cơ chế lưu | Phải biết chúng trỏ tới index hay child digest |

### 3.3. Digest của index khác digest của child

Giả sử registry trả:

```text
team/api:v2.4.0
    index:   sha256:INDEX
       ├── linux/amd64: sha256:AMD64-MANIFEST
       └── linux/arm64: sha256:ARM64-MANIFEST
```

Các chuỗi phía sau `sha256:` chỉ là **ký hiệu minh họa**, không phải digest hợp lệ. Trong thực tế, digest SHA-256 là 64 chữ số hexadecimal.

**Pin `team/api@sha256:<INDEX>`** nghĩa là pin bytes của index và vì thế ràng buộc các child descriptors mà index chứa. Node amd64 vẫn chọn manifest amd64; node arm64 vẫn chọn manifest arm64. Hai node **không có cùng binary** chỉ vì top-level digest giống nhau.

Pin `@sha256:<AMD64-MANIFEST>` chỉ cố định manifest amd64; trên ARM64 node nó có thể không phù hợp hoặc gây lỗi nếu không có cơ chế emulation tương thích.

### 3.4. Vì sao cùng nguồn có hai digest khác nhau?

Ngoài machine code, image config/layers còn có thể khác về:

- Package architecture (`amd64` vs `arm64`) và dependency resolution.
- Library versions, native addons, wheel/JAR with JNI, `.so` files.
- Compiler target/flags và ABI.
- Base-image child được chọn khi `FROM` trỏ tới một index.
- Image metadata/labels/timestamps, layer compression và index descriptors.
- Attestations hoặc representation do builder/registry xuất ra.

Không nên kết luận **digest khác là compromise**; trước hết xem đúng object và build context. Ngược lại, cùng top-level index digest **không tự đảm bảo** hai child có cùng CVE profile.

## 4. Cách runtime chọn platform khi pull và chạy

### 4.1. Quy trình độ phân giải

Khi client yêu cầu `registry.example.invalid/team/api:v2.4.0`:

1. Registry resolve tag sang top-level object (manifest hoặc index).
2. Nếu là index, runtime xem descriptors và chọn platform phù hợp với môi trường/container launch request.
3. Runtime lấy child manifest, config và layer blobs liên quan.
4. Registry/client có thể dùng cache theo content digest nếu đã có.
5. Runtime tạo filesystem và process trên kernel của node, trong giới hạn hỗ trợ OS/ABI.
6. Nếu không có child platform phù hợp, pull/start có thể thất bại.

```mermaid
flowchart TD
    A["Image reference từ CLI/Kubernetes"] --> B["Resolve tag/digest ở registry"]
    B --> C{"Top-level là image index?"}
    C -->|"Không"| D["Dùng direct image manifest"]
    C -->|"Có"| E["Tìm child platform phù hợp"]
    E --> F{"Có manifest phù hợp?"}
    F -->|"Không"| X["No matching manifest / unsupported platform"]
    F -->|"Có"| D
    D --> G["Pull config và layers theo digest"]
    G --> H["Kiểm tra compatibility và thực thi process"]
    H --> I{"Binary và ABI chạy được?"}
    I -->|"Không"| J["exec format error / loader error / illegal instruction"]
    I -->|"Có"| K["Container khởi chạy"]
```

Mỗi loại lỗi chỉ là **một triệu chứng**; cùng lỗi có thể có nhiều nguyên nhân, cần log và evidence để xác nhận.

### 4.2. Hành vi Docker CLI và flag `--platform`

Khi chạy:

```bash
docker run --rm --platform linux/amd64 alpine:3.21 uname -m
```

bạn đang **yêu cầu** platform amd64. Nếu host thực là ARM64, lệnh có thể:

- Chạy qua emulation nếu nền tảng đã có cơ chế hỗ trợ và đăng ký tương ứng;
- Thất bại vì không có emulation phù hợp;
- Thất bại vì manifest hoặc binary không tương thích.

**Flag `--platform` không tự cài QEMU, không làm CPU vật lý biến thành kiến trúc khác và không sửa thiếu system calls/ABI.** Không dùng lệnh này để cưỡng ép chạy trên production khi chưa đánh giá performance và threat model.

### 4.3. Cache và image ID

Một host đã pull một child image có thể dùng cache của child đó. Docker image ID thường gắn với **config digest** của một image local; `RepoDigests` phản ánh các repository digest references được lưu. Đừng coi `docker image inspect .Id` là **OCI index digest**.

Khi điều tra một Pod hoặc container, cần ghi:

- Reference trong spec/config (tag hoặc digest).
- Top-level digest từ registry đã xác minh.
- Child digest/platform thực được chọn.
- Runtime-reported image ID và loại đối tượng mà nó đại diện.
- Node architecture, kernel và runtime version.

**Một trường `sha256` đơn lẻ không đủ** nếu không ghi loại digest.

## 5. Các kiểu xây dựng image nhiều kiến trúc

### 5.1. Ba phương án phổ biến

| Phương án | Thực thi build steps ở đâu? | Ưu điểm | Đánh đổi/rủi ro |
|---|---|---|---|
| **Native builds** | Node/build worker chạy đúng architecture | Tương thích/hiệu năng cao cho toolchain native | Cần quản lý nhiều builders/nodes và artifact aggregation |
| **Emulated builds** | Build cho architecture khác qua QEMU/binfmt hoặc cơ chế tương đương | Thuận tiện thử nghiệm một máy | Có thể chậm, không hỗ trợ mọi syscall/feature, khác hành vi CPU thật |
| **Cross-compilation** | Compiler chạy kiến trúc build nhưng sinh binary kiến trúc đích | Nhanh với toolchains hỗ trợ, ít cần emulation | Native dependencies, CGO/JNI/system libraries phải giải quyết đúng ABI/target |

Các phương án có thể **phối hợp**: compile Go cross-target trên một builder, rồi chạy integration tests **native** trên CI runners của từng kiến trúc.

### 5.2. Native builds

Sử dụng builder instances/workers trên `amd64` và `arm64` để chạy đúng build stages, test commands và package managers trên nền tảng đó.

Điểm mạnh:

- Không cần giả lập CPU cho phần lớn build steps.
- Test được behavior thật của thư viện và loader trên architecture tương ứng.
- Có thể đo performance thực tế.

Yêu cầu an ninh:

- Quản lý danh tính build workers, không trộn production node với untrusted builds.
- Đồng bộ toolchain/version/policy giữa workers.
- Ghi provenance cho **mỗi platform artifact**.
- Kiểm soát cách tập hợp manifests thành index và sign đúng digest sau khi push.
- Bảo vệ cache, registry tokens và build secrets theo từng worker.

### 5.3. QEMU và binfmt_misc

Trên một builder `amd64`, QEMU user-mode/binfmt có thể cho một số binary ARM64 chạy ở dạng emulation. Docker Buildx có thể sử dụng môi trường đã thiết lập emulation phù hợp.

**Không nên suy ra:**

- QEMU luôn có sẵn.
- Mọi CPU instruction/kernel feature được mô phỏng đúng.
- Performance đủ cho production runtime.
- Kết quả integration tests dưới emulation thay thế được kiểm thử trên ARM64 thật.
- Cấu hình binfmt có thể tự sửa không cần quyền host.

Đăng ký binfmt và các thay đổi kernel/runtime cho builder thường cần quyền quản trị host; bài thực hành này **không yêu cầu** cài đặt binfmt hoặc chạy container privileged để bật emulation.

### 5.4. Cross-compilation

Cross-compilation phù hợp với một số ngôn ngữ/toolchains, ví dụ chương trình Go thuần (`CGO_ENABLED=0`), Rust với target và linker được cấu hình đúng hoặc C/C++ với cross-toolchain.

Nhưng cần chú ý:

- Compiler target đúng architecture/ABI.
- Native packages/libs của **target**, không lẫn libs host build architecture.
- CPU feature baseline phù hợp node pool.
- OS/syscall behavior và runtime library compatibility.
- Kiểm thử runtime thực tế ít nhất trên representative nodes của mỗi platform.

Cross-compilation có thể build thành công một binary **không chạy được** nếu target linker/loader hoặc native dependency không phù hợp.

## 6. Docker Buildx: các khái niệm phải hiểu trước khi viết Dockerfile

### 6.1. `--platform` khi build

Docker Buildx hỗ trợ cú pháp ví dụ:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.invalid/team/api:build-1042 \
  --push \
  .
```

Đây là **ví dụ quy trình CI cho registry được phép**, không chạy nguyên văn vì hostname chỉ minh họa. Multi-platform build có thể yêu cầu builder driver hỗ trợ multi-platform outputs và khả năng thực thi native/emulated/cross-compiled stages. Tùy image store và Buildx driver, lưu kết quả multi-platform **vào local Docker Engine** không phải lúc nào cũng được hỗ trợ; thường xuất qua registry hoặc image store có chức năng tương ứng.

### 6.2. Các biến tự động của BuildKit

Các tên thường dùng:

| Build argument | Ý nghĩa |
|---|---|
| `BUILDPLATFORM` | OS/architecture[/variant] của nền tảng builder thực thi build stage |
| `TARGETPLATFORM` | OS/architecture[/variant] của output được yêu cầu |
| `TARGETOS` | OS của platform đích |
| `TARGETARCH` | Architecture của platform đích |
| `TARGETVARIANT` | Variant của platform đích nếu có |
| `BUILDOS`, `BUILDARCH` | OS và architecture của build platform |

BuildKit cung cấp các **automatic platform ARGs** trong global scope. Nếu muốn dùng chúng bên trong `RUN` trong một build stage, thường phải **khai báo lại `ARG TARGETOS TARGETARCH...` trong stage đó**.

Một stage có `FROM --platform=$BUILDPLATFORM` được chạy theo build platform, dù artifact tạo ra dành cho `TARGETPLATFORM`. Dùng đúng khi cross-compile; dùng sai có thể chép binary sai kiến trúc sang final image.

### 6.3. `FROM` tự chọn child của base image

Khi viết:

```dockerfile
FROM alpine:3.21
```

BuildKit sẽ chọn manifest nền tảng phù hợp với platform của stage. Nếu tag `alpine:3.21` trỏ tới index amd64/arm64, **hai build targets có thể dùng hai bộ base layers khác nhau**.

Để bảo vệ reproducibility, có thể pin **base index digest**, sau đó ghi nhận child manifest thực dùng cho mỗi platform. Pin một child amd64 vào stage bắt buộc arm64 có thể tạo lỗi hoặc misbuild.

### 6.4. Tách build stage khỏi runtime stage

Một pattern cross-build:

```text
Build stage:
  chạy trên BUILDPLATFORM
  compiler nhận TARGETOS/TARGETARCH/TARGETVARIANT
  tạo binary đúng TARGETPLATFORM

Runtime stage:
  root filesystem và loader phù hợp TARGETPLATFORM
  copy binary target từ build stage
  chạy functional tests trên node đại diện cho platform đó
```

Đừng nhầm `BUILDPLATFORM` và `TARGETPLATFORM`: chúng bằng nhau trong native build nhưng **không nhất thiết bằng nhau** trong cross-build.

## 7. Dockerfile ví dụ: Go service cross-compile cho amd64 và arm64

### 7.1. Ví dụ mang tính học thuật, self-contained

Giả sử source có một file `main.go` chứa HTTP server, không dùng CGO/native dependencies.

```go
package main

import (
    "fmt"
    "net/http"
    "runtime"
)

func main() {
    http.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
        fmt.Fprintf(w, "hello platform=%s/%s\n", runtime.GOOS, runtime.GOARCH)
    })
    if err := http.ListenAndServe(":8080", nil); err != nil {
        panic(err)
    }
}
```

Dockerfile ví dụ:

```dockerfile
# syntax=docker/dockerfile:1

# Dùng Go build stage trên kiến trúc builder.
FROM --platform=$BUILDPLATFORM golang:1.24 AS build
WORKDIR /src

ARG TARGETOS
ARG TARGETARCH
ARG TARGETVARIANT

COPY main.go .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server ./main.go

# Final stage có base image theo target platform.
FROM --platform=$TARGETPLATFORM alpine:3.21
COPY --from=build /out/server /usr/local/bin/server

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/server"]
```

**Quan trọng:** ví dụ dùng version tags để người học dễ thử. Release production nên **pin base image index/manifest digests đã được duyệt** và cập nhật qua quy trình CVE. Việc build trên `amd64` cho `arm64` **chỉ có nghĩa compiler tạo binary arm64**, chưa xác nhận binary đó đã chạy và đáp ứng policy trên ARM64 node.

### 7.2. Những điều ví dụ cố ý không giải quyết

- Chưa có TLS/auth/authorization của HTTP service; đây là lab logic platform, **không được public internet**.
- Chưa pin Go compiler/base Alpine; production phải ghi danh tính dependency.
- Chưa quản lý SBOM, CVE scan, signing và provenance.
- Chưa có read-only rootfs/seccomp/CPU/memory limits trong runtime manifest.
- Chưa chứng minh CGO có thể tắt cho mọi ứng dụng Go.
- Chưa đặt cross-target CPU microarchitecture level/`TARGETVARIANT`, ví dụ đơn giản chưa xử lý mọi variants.

### 7.3. Kiểm tra sau build

Phép thử cần xác minh:

1. `file`/ELF metadata hoặc công cụ tương đương báo binary kiến trúc phù hợp.
2. Image config của child manifest có `os`/`architecture` đúng.
3. Container thực sự chạy trên **native amd64/arm64 nodes**; không chỉ Buildx báo success.
4. Endpoint trả đúng `runtime.GOOS/runtime.GOARCH`; binary chạy đúng functionality.
5. Run as non-root, seccomp/capabilities/filesystem/network policies được áp.
6. SBOM/scan/provenance được tạo cho từng artifact/platform.

**Cảnh báo:** một chương trình Go thuần có thể cross-compile thành công nhưng không bảo đảm nhu cầu CGO, hệ điều hành khác hay native plugin đều tương thích.

## 8. Những khác biệt trong base image và package manager

### 8.1. “Cùng tag” không có nghĩa cùng danh sách package bytes

Ví dụ các child manifests của `debian:bookworm` hoặc `alpine:3.21` có thể dùng:

- Cùng package name/version ở level nguồn, nhưng package **binary build khác** theo architecture.
- Package versions/availability khác do repository support/backport.
- Dependency graph khác vì một số packages chỉ tồn tại trên một kiến trúc.
- Native libraries khác nhau về ELF machine code.
- Kernel ABI/interface assumptions khác ở runtime.

Nếu `FROM` chọn child base tương ứng, các layer blobs/binary packages của amd64 và arm64 **không giống bytes** chỉ vì cùng tên distro/tag.

### 8.2. Package ecosystem cũng có nhiều architecture names

| Hệ sinh thái | Thường có naming nào? | Điểm cần đối chiếu |
|---|---|---|
| Debian/Ubuntu packages | `amd64`, `arm64`, `armhf`... | Package architectures và apt repository availability |
| Alpine APK | `x86_64`, `aarch64`, `armv7`... | Không dùng máy móc tên OCI cho `apk` |
| RPM distributions | `x86_64`, `aarch64`... | RPM architecture, repo, glibc/driver |
| Go | `GOARCH=amd64`, `GOARCH=arm64` | Compiler build target và CPU levels |
| Python wheels | Tags có platform/ABI, ví dụ `manylinux_*_aarch64` | Có wheel phù hợp hay phải build từ source? |
| Node native addons | N-API ABI, native `.node` binaries theo OS/arch | Package install/binding có đúng target? |
| Java JNI/native libs | `.so`/`.dll` theo platform | “Ứng dụng Java” vẫn có native dependencies |

Khi Dockerfile dùng `RUN apk add ...` hoặc `RUN apt-get install ...` trong mỗi platform stage, package manager hoạt động theo **nền tảng của stage** (trực tiếp hoặc emulated), không đơn giản lấy packages của build host.

### 8.3. Vấn đề glibc, musl và loader

Dù cùng `linux/amd64` hoặc `linux/arm64`, binary còn phụ thuộc vào:

- C library ABI: **glibc** vs **musl**.
- Dynamic loader path, ví dụ ELF interpreter.
- Shared library versions và symbol compatibility.
- CPU instruction extensions.
- Kernel syscall support và seccomp policy.
- ABI expectations của framework/native plugins.

Ví dụ một binary dynamically linked cho glibc có thể không chạy trong runtime image Alpine dùng musl, dù **architecture label hoàn toàn đúng**.

Đừng vội kết luận `exec format error` luôn do CPU architecture. Một số lỗi execution khác có thể do loader không tồn tại, file không executable, shebang/shell thiếu hoặc binary không đúng OS/ABI; phải phân tích log và file metadata.

## 9. Thành phần ứng dụng khác nhau theo nền tảng

### 9.1. Python: wheels và C extensions

Một package Python có thể:

- Cung cấp **pure-Python wheel** dùng được cho nhiều platforms.
- Có wheel native riêng cho `x86_64`/`aarch64` và glibc/musl.
- Không có wheel ở một platform, khiến `pip` build native extension từ source.
- Kéo theo system packages/compilers khác ở ARM64.

Các khác biệt đó có thể thay:

- Thời gian và độ tin cậy của build.
- Danh sách packages và shared libraries trong SBOM.
- Vulnerability footprint.
- Surface của compiler/download/build scripts.
- Kích thước image và runtime behavior.

**Kiểm soát:** pin dependency bằng lockfile/hashes khi thích hợp, kiểm tra wheel tags, scan output cuối từng platform và test chức năng native extensions trên node đích.

### 9.2. Node.js: native addons

Một package Node có thể dùng JavaScript thuần hoặc binary modules (*.node*) biên dịch riêng theo architecture/ABI. Một build stage không đặt đúng platform có thể copy addon `amd64` vào final `arm64` image.

Hậu quả hay gặp: module load error, wrong ELF class, thiếu shared libraries hoặc crash trong runtime. Kiểm thử `npm install` thành công trên builder chưa đủ; phải chạy app trên target platform.

### 9.3. JVM và các ngôn ngữ có bytecode

Java bytecode có tính portable, nhưng:

- JVM runtime binary vẫn phải đúng OS/architecture.
- JNI bindings và native libraries có thể khác.
- TLS/crypto providers, font libraries, database drivers và instrumentation agents có thể chứa native code.
- Base JRE image có package/CVE profile khác theo platform.

“Code Java chạy mọi nơi” không loại bỏ nhu cầu **SBOM và runtime test theo architecture**.

### 9.4. C/C++ và Rust

Những hệ sinh thái này có thể cần:

- Cross-compiler và sysroot theo ABI.
- Runtime linker/libraries phù hợp.
- Target-specific assembly, SIMD/NEON hoặc CPU intrinsics.
- `pkg-config`/library search path theo target.
- Static vs dynamic linking decision có security implications riêng.

**Nội dung image nên được đánh giá theo artifact thật**, không chỉ theo ngôn ngữ source code.

## 10. Khi nào một image “đa nền tảng” thực sự không an toàn?

### 10.1. Một kiến trúc được kiểm tra, kiến trúc kia không

Một pipeline có thể:

1. Build amd64 và arm64.
2. Chỉ chạy unit/integration tests trên amd64.
3. Chỉ tạo SBOM và scan amd64.
4. Gắn `:release` vào image index có cả hai child.
5. Cho Kubernetes scheduler đưa Pod tới node ARM64.

Image tag/index đã “đa kiến trúc” nhưng **phạm vi kiểm thử an ninh chỉ là amd64**. Nếu ARM64 child chứa khác biệt dependency hoặc lỗi compile, chúng không được phát hiện trước production.

### 10.2. Ba lớp xác nhận độc lập

| Câu hỏi | Bằng chứng đúng |
|---|---|
| **Có build đủ nền tảng?** | Index descriptors liệt kê các child platform được kỳ vọng |
| **Có chạy đúng trên node thật?** | Native runtime/integration tests cho từng platform và phiên bản kernel |
| **Có đạt security policy trên từng child?** | SBOM, vulnerability scan, signature/provenance và admission evidence theo digests/platforms |

Không lấy “Buildx push thành công” làm bằng chứng thay thế các lớp khác.

### 10.3. Đánh đổi nên được ghi lại

Nếu một platform chưa có đủ support (ví dụ ARM64 phụ thuộc native driver không hỗ trợ), lựa chọn an toàn hơn có thể là:

- **Chưa publish child manifest** cho architecture đó;
- Giới hạn Kubernetes scheduling sang node pool đã được test;
- Đặt kiến trúc unsupported vào trạng thái **blocked** trong release gate;
- Có backlog và owner để bổ sung support, thay vì ép emulation hoặc disable security policy.

Cần tránh “fake” manifest platform metadata khi binary thực tế không phù hợp: các lỗi chạy thường nặng hơn và khó điều tra.

## 11. SBOM phải gắn với đúng image digest và platform

### 11.1. “Một tag, một SBOM” có thể là một giả định sai

**Software Bill of Materials (SBOM)** mô tả thành phần phần mềm và mối quan hệ trong artifact. Đối với image nhiều kiến trúc:

- Child amd64 có thể chứa package `libfoo` bản build amd64.
- Child arm64 có thể dùng một phiên bản khác của `libfoo`, hoặc không có package đó.
- Native dependency của Python/Node/Java có thể kéo theo các packages riêng từng platform.
- Các package có cùng tên/version vẫn là binary bytes khác; advisory và khả năng khai thác có thể khác.

Nếu scanner chỉ lấy rootfs của child amd64, kết quả không tự bao phủ child arm64. Một SBOM “gắn tag” thiếu digest và platform có thể không biết nó mô tả **artifact nào** sau khi tag thay đổi.

### 11.2. Mô hình gắn SBOM

```mermaid
flowchart TD
    IDX["Release index digest I"] --> M1["Child amd64 digest M1"]
    IDX --> M2["Child arm64 digest M2"]
    M1 --> SB1["SBOM amd64, subject M1"]
    M2 --> SB2["SBOM arm64, subject M2"]
    M1 --> V1["Scan amd64 theo DB version/time"]
    M2 --> V2["Scan arm64 theo DB version/time"]
    SB1 --> G["Release gate: đủ coverage, correct identity"]
    SB2 --> G
    V1 --> G
    V2 --> G
```

Một công cụ có thể tạo **SBOM tổng hợp** cho index hoặc đính các SBOM con làm attestations. Đây là lựa chọn định dạng/tooling; release gate vẫn phải chứng minh rằng **mọi platform thực sự triển khai đều được bao phủ**.

### 11.3. Metadata tối thiểu của một SBOM

| Trường | Tại sao cần? |
|---|---|
| Repository và registry | Biết nguồn artifact |
| Top-level index digest | Kết nối với release |
| Child manifest digest | Gắn SBOM đúng image rootfs/config |
| `os/architecture/variant` | Phân biệt platform |
| Tool + version | Diễn giải kết quả/giới hạn parser |
| Scan/creation timestamp UTC | Biết khi nào evidence được tạo |
| Dependency/package identifiers | PURL, distro package IDs, versions/architecture khi có |
| Source/build provenance reference | Gắn artifact với build job/commit |
| Signature/attestation subject | Xác thực ai tạo/đã duyệt bằng chứng |

**Lưu ý:** trường SBOM thực tế khác nhau giữa SPDX và CycloneDX; đừng tự thêm trường tùy ý rồi gọi là tuân thủ schema. Bảng là dữ liệu cần **liên kết hoặc ánh xạ**, không yêu cầu mọi thuộc tính đều nằm trong một JSON duy nhất.

### 11.4. Kiểm thử coverage thực tế

Giả sử index I gồm hai child. Gate đúng phải phát hiện các trường hợp:

- Có SBOM cho M1, thiếu M2.
- SBOM M2 được tạo từ tag đã trỏ sang **index khác**.
- SBOM M1 dùng platform label `arm64` do metadata sai.
- Scan report nói "PASS" nhưng không ghi database version hoặc digest target.
- SBOM của **base image** bị dùng nhầm thay SBOM của **final application image**.

Chỉ khi mapping `I → {M1, M2}` và evidence đúng subject được xác minh mới có thể tuyên bố coverage theo scope.

## 12. Vulnerability scanning theo kiến trúc

### 12.1. Các kiểu khác biệt bảo mật

| Nguyên nhân | Hệ quả có thể xảy ra |
|---|---|
| Base image child dùng package phiên bản khác | CVE findings khác nhau |
| Native library chỉ có trên amd64 | Một CVE có thể chỉ xuất hiện ở amd64 |
| ARM64 sử dụng build-from-source khi không có binary package | Thêm compiler/toolchain hoặc dependency ngoài dự kiến |
| Một package được distro backport fix khác ở mỗi architecture | Version string không đủ kết luận lỗ hổng |
| Binary dùng CPU feature/driver đặc thù | Attack surface và runtime compatibility khác |
| Scanner không hỗ trợ OS/package database của một child | Blind spot, `UNKNOWN`, không phải `PASS` |
| Image child tối giản thiếu package manager database | Khó suy package inventory; cần bổ sung nguồn SBOM/build provenance |
| Dùng cross-built native plugin sai platform | Có thể không chạy, hoặc fallback sang code khác khi runtime |

### 12.2. Vulnerability severity không chỉ là CVSS

Một CVE có thể được scanner đánh dấu ở một hoặc nhiều child images, nhưng quyết định xử lý phải xét:

- Package/binary thực sự có trong child artifact không?
- Distro vendor đã backport patch chưa?
- Lỗ hổng có reachable từ cách ứng dụng dùng thư viện không?
- Container có capabilities/LSM/seccomp, network và credentials nào?
- Host/kernel/driver có bị ảnh hưởng ngoài image không?
- Platform nào đang được phép deploy?
- Có fix version cho platform đó không, hay cần tạm ngừng hỗ trợ?

**Không dùng** kết quả scanner AMD64 để tuyên bố arm64 “không có CVE”. Ngược lại, một CVE chỉ có trên child ARM64 không nhất thiết làm workload x86 bị ảnh hưởng theo cùng cách.

### 12.3. Ví dụ ma trận scanner (giả định)

| Artifact | Platform | Thành phần giả định | Kết quả kiểm tra | Hành động |
|---|---|---|---|---|
| M1 | `linux/amd64` | `libalpha 1.x` | CVE-A mức cao | Kiểm tra vendor advisory và nâng dependency |
| M2 | `linux/arm64` | `libalpha 1.y` | Không thấy CVE-A | Xác minh DB coverage và package matching |
| M1 | `linux/amd64` | `native-addon-amd64` | Vulnerability-B | Sửa native addon và rebuild amd64 |
| M2 | `linux/arm64` | `native-addon-arm64` | Chưa có scanner support | `UNKNOWN`, mở manual review, không tự PASS |

Các mã CVE-A/B là ký hiệu minh họa. Khi làm thật, report phải ghi **CVE thật, package/source, advisory, tool version, manifest digest và scan timestamp**.

### 12.4. Khi scanner nhận một index digest

Các công cụ scan có thể có hành vi khác nhau:

- Chỉ chọn **platform của host/scanner**.
- Cho phép `--platform` để chỉ định architecture.
- Quét từng child manifest trong index và tổng hợp.
- Đọc image local theo architecture đã được pull.
- Phân tích attestation/SBOM thay vì quét filesystem trực tiếp.

**Quy tắc vận hành:** phải kiểm chứng hành vi của **phiên bản scanner đang dùng**, không suy rằng đưa index digest vào scanner đồng nghĩa nó đã scan toàn bộ platforms.

Một release gate tốt phải có **danh sách expected platform child digests**, đối chiếu từng scan result với digest đó, và fail hoặc yêu cầu phê duyệt khi thiếu coverage.

## 13. Chữ ký image, provenance và attestation trong multi-platform release

### 13.1. Image index ký vào điều gì?

Khi ký **index digest I**, bạn ký tham chiếu tới một object có bytes cố định, bao gồm danh sách child descriptors. Điều này giúp phát hiện **index bị đổi thành object khác** mà không qua policy.

Tuy nhiên, từ việc có chữ ký hợp lệ trên I chưa thể suy ra:

- Tất cả child platforms đã chạy integration tests.
- Các builders cùng trust level hoặc toolchain.
- Chữ ký là của team đã được quyền release.
- Không có CVE/malware trong từng child.
- Artifact sẽ còn trên registry để rollback.

Cần verify **identity/issuer/key và trust policy**, đồng thời áp evidence kiểm thử/quét cho từng platform.

### 13.2. Sign index, child hay cả hai?

| Mục đích | Artifact thường cần ràng buộc | Ghi chú |
|---|---|---|
| Triển khai cùng một release trên nhiều architectures | **Top-level index digest** | Khóa danh sách child references |
| Chứng minh builder cho mỗi platform | Mỗi **child manifest** hoặc attestation mô tả child | Quan trọng khi build trên nhiều runners |
| SBOM/scan per-platform | Child manifest digest | Coverage không chỉ top-level |
| Registry promotion | Source/destination index/child digests | Check transforms/re-serialization |
| Runtime verification | Index approved + resolved child identity | Kiểm tra đúng node architecture |
| Audit/incident response | Cả index/child/commit/build job/signature | Truy vết chính xác bị ảnh hưởng |

Các công cụ ký và attestations khác nhau về chủ thể ký (index vs manifest) và cách lưu (OCI referrers, tags phụ, attestation manifests...). Đừng mặc định ký top-level sẽ tự tạo chữ ký riêng cho mọi child.

### 13.3. Attestation entry có thể bị đọc nhầm là platform chạy được

Một số phiên bản/cấu hình Buildx có thể lưu **provenance/SBOM attestations** bằng những descriptors bổ sung trong image index. Một số công cụ hiển thị `platform: unknown/unknown` hoặc annotations xác định đó là **attestation manifest**, không phải một binary image Linux “thiếu architecture”.

Khi kiểm kê platforms:

1. Đọc media type và annotations của descriptor.
2. Phân biệt **runtime child manifests** với **metadata/attestation entries**.
3. Không tự yêu cầu scan/schedule một entry `unknown/unknown` như một CPU architecture.
4. Không bỏ qua attestation trong quá trình registry mirror nếu release policy dựa vào chúng.
5. Xác minh dữ liệu có đúng subject digest và trusted builder identity.

Một index có nhiều hơn hai descriptors **không nhất thiết** có nhiều hơn hai runtime platforms.

### 13.4. Ví dụ metadata provenance cần giữ

```yaml
release:
  source_commit: "<full-git-commit>"
  build_pipeline: "<approved-workflow-id>"
  index_digest: "sha256:<top-level-index>"
  platform_builds:
    - platform: linux/amd64
      manifest_digest: "sha256:<amd64-child>"
      builder_identity: "<trusted-runner-amd64>"
      test_report: "<amd64-evidence>"
    - platform: linux/arm64
      manifest_digest: "sha256:<arm64-child>"
      builder_identity: "<trusted-runner-arm64>"
      test_report: "<arm64-evidence>"
  sbom_and_scans: "<references by child digest>"
  signature: "<verified signature/attestation references>"
  approval: "<release-gate result>"
```

Đây là **ví dụ schema nội bộ**, không phải chuẩn SPDX, SLSA hay OCI. Các placeholder bắt buộc được thay bằng giá trị thật; đừng lưu credential, signing private key hoặc raw tokens trong release record.

## 14. Thiết kế pipeline build đa kiến trúc có thể kiểm toán

### 14.1. Luồng phát hành đầy đủ

```mermaid
flowchart LR
    SRC["Source commit + pinned dependencies"] --> BUILD["Native / cross / emulated builds"]
    BUILD --> IDX["Push OCI index và child manifests"]
    IDX --> MAP["Đọc top-level và child digests"]
    MAP --> TEST["Native tests trên amd64 và arm64"]
    MAP --> SBOM["SBOM + CVE scans per platform"]
    TEST --> GATE["Release approval gate"]
    SBOM --> GATE
    GATE --> SIGN["Sign index / provenance theo policy"]
    SIGN --> PROMOTE["Promote cùng content identity"]
    PROMOTE --> DEPLOY["Deploy image index digest"]
    DEPLOY --> VERIFY["Verify runtime child và monitor"]
```

Pipeline không nhất thiết chạy theo thứ tự đúng như sơ đồ đối với mọi artifact; chẳng hạn signing/attestation có thể được tạo tại bước build rồi verify lại khi promotion. **Điều không thể thiếu** là mọi bằng chứng phải trỏ đúng digest và platform của release.

### 14.2. Ma trận kiểm thử

| Kiểm thử | `amd64` | `arm64` | Đánh giá |
|---|---|---|---|
| Build child image từ source đã duyệt | Bắt buộc | Bắt buộc | Không có child thì platform chưa được hỗ trợ |
| File/ELF architecture validation | Có | Có | Kiểm tra đúng binary machine type |
| Container start + health | Native | Native | Emulation-only chưa đủ cho production |
| Smoke/contract tests | Có | Có | Endpoint/data format nhất quán |
| Integration với native libraries | Có | Có | JNI/CGO/addons có thể khác |
| SBOM inventory | Subject M1 | Subject M2 | Không reuse báo cáo lẫn platform |
| Vulnerability scan | Subject M1 | Subject M2 | Đối chiếu tool/DB coverage |
| Non-root, seccomp, LSM/resource policy | Có | Có | Kernel/driver khác có thể tạo behavior khác |
| Signature/provenance verification | Đúng subject | Đúng subject | Identity và builder policy |
| Performance/capacity | Đo theo SLA | Đo theo SLA | Không giả định cùng throughput |
| Deployment/rollback | Canary | Canary | Kiểm tra image digest và availability |

Nếu node pool chỉ có amd64, pipeline có thể quyết định **chưa hỗ trợ arm64**. Điều không đúng là publish arm64 child vào index trong khi release notes và policy tuyên bố đã kiểm thử mọi platform mà thực tế không có evidence.

### 14.3. Build metadata

Một CI command minh họa, **chỉ dùng registry lab được phép**:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.invalid/team/api:ci-1042 \
  --metadata-file build-metadata.json \
  --push \
  .
```

Sau khi hoàn tất:

```bash
# Chỉ đọc workspace metadata do build tạo.
jq -r '."containerimage.digest"' build-metadata.json
```

Trường metadata output phụ thuộc Buildx version và options. Dùng digest xác nhận từ build/push để truy vấn index ở registry, rồi lưu **child digest/platform mapping**. Tránh pull lại `:ci-1042` vào một thời điểm sau nếu tag có thể bị đổi giữa các jobs.

**Không dùng lệnh `--push` trên registry production** trong bài lab; ví dụ chỉ có ý nghĩa khi có credentials/quyền push hợp lệ, tên repo lab và lifecycle cleanup được kiểm soát.

### 14.4. Chính sách tagging

Một số nhóm dùng:

- `:ci-<run-id>` để liên kết build job.
- `:v2.4.0` để mô tả phát hành.
- `:staging` hoặc `:prod` để hỗ trợ tra cứu thuận tiện.

Tất cả vẫn là **tags có thể thay đổi** nếu registry policy cho phép. Gate nên kiểm tra và truyền **index digest đã được duyệt**, không chỉ tên tag. Registry tag immutability giúp giảm thay đổi ngoài ý muốn nhưng không thay SBOM/signature verification.

## 15. Registry mirror và promotion: bảo toàn index là bắt buộc

### 15.1. Các thành phần cần copy

Một image index có thể phụ thuộc:

- Top-level index object.
- Image manifests của mọi runtime platforms.
- Image configuration blobs.
- Layer blobs của mỗi child.
- Signatures/provenance/SBOM artifacts hoặc referrers theo cách lưu của hệ sinh thái.
- Registry metadata/annotations cần thiết cho policy.

Một công cụ mirror chỉ pull/push **child của architecture mặc định** có thể vô tình biến image đa kiến trúc thành image một kiến trúc. Điều này thường chỉ lộ ra khi Pod được schedule sang ARM64 node.

### 15.2. Digest giữ nguyên khi nào?

Digest được tính trên **bytes object**:

- Nếu copy bảo toàn đúng bytes manifest/index/blobs tương ứng, digest của object đó **có thể giữ nguyên**.
- Nếu công cụ chuyển media type, đổi JSON serialization, nén lại layers, thay annotations/attestation descriptors hoặc rebuild index, digest **có thể thay đổi**.
- Tên repository/registry mới tự nó **không đủ** để kết luận digest đổi hay không.

Vì vậy cần ghi mapping source→destination có evidence, không giả định cả “luôn giữ nguyên” lẫn “luôn thay”.

### 15.3. Test hậu promotion

```text
Source:
  registry-A/repo:release → index I-A
  children: linux/amd64 M-A1, linux/arm64 M-A2

Destination:
  registry-B/repo:release → index I-B
  children: linux/amd64 M-B1, linux/arm64 M-B2

Verify:
  platforms present?
  index/child object bytes and digests preserved or transformed?
  runtime binaries/packages expected?
  signatures/attestations available and trusted?
  pull auth and retention correct?
```

Nếu I-A khác I-B, đây là **một finding cần giải thích**, không tự động là breach. Nhưng deployment phải pin **digest đích đã được xác minh**, không giữ một digest nguồn không tồn tại ở registry đích.

### 15.4. Quản lý retention

Cần bảo đảm registry retention và garbage collection không xóa:

- Index digest đang chạy production.
- Các child manifests/blobs tương ứng.
- Artifact của release rollback còn trong thời hạn.
- SBOM, provenance và signature/referrers dùng để verify.
- Metadata phục vụ điều tra sự cố.

Một digest có tính bất biến không đồng nghĩa nội dung luôn tồn tại trên registry. **Khả năng phục hồi và nguồn tin cậy** cần kiểm chứng riêng.

## 16. Kubernetes: image index và node architecture

### 16.1. Scheduler chọn node; runtime chọn child manifest

Kubernetes scheduler thường quyết định **Pod chạy trên node nào** dựa vào resources, constraints, affinity, taints/tolerations, topology... Nó không nên được giả định tự phân tích toàn bộ image index để chắc chắn image có child phù hợp trước khi bind Pod.

Sau khi Pod tới node, **kubelet và container runtime** thực hiện image resolution/pull theo platform của node. Nếu image không có child manifest phù hợp, có thể xảy ra lỗi pull/start dù Deployment YAML đã được API server chấp nhận.

### 16.2. Node labels có thể dùng để kiểm soát nền tảng

Kubernetes có các label node chuẩn thường dùng:

```text
kubernetes.io/os: linux
kubernetes.io/arch: amd64
kubernetes.io/arch: arm64
```

Một Pod/Deployment có thể dùng `nodeSelector` hoặc node affinity để chọn loại node phù hợp:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-arm64
  namespace: lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api-arm64
  template:
    metadata:
      labels:
        app: api-arm64
    spec:
      nodeSelector:
        kubernetes.io/os: linux
        kubernetes.io/arch: arm64
      containers:
        - name: api
          image: registry.example.invalid/team/api@sha256:<INDEX_DIGEST>
          ports:
            - containerPort: 8080
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
```

**Đây là template**, không phải manifest deploy được: thay digest thật, tạo namespace lab và đảm bảo node arm64 có đủ policy/resource. `nodeSelector` không tự xác nhận child arm64 tồn tại, không xác thực signature, không chạy scan và không đảm bảo ứng dụng tương thích.

### 16.3. Khi không cần nodeSelector

Nếu image index có **cả amd64/arm64**, tất cả các platform đã qua tests/security gates và app có thể chạy trên cả hai loại node, có thể không cần ép node architecture. Kubernetes sẽ schedule theo khả năng của cluster và runtime chọn child.

Tuy nhiên cần kiểm tra:

- Mỗi child thực sự tồn tại và được registry cho phép pull.
- Cùng release contract: API, schema, migrations, runtime config.
- Khác biệt performance/resource usage theo CPU architecture.
- Native device requirements, đặc biệt accelerator/GPU.
- Pod security policies và runtime profiles có tương thích trên các node pools không.

### 16.4. Mixed-architecture Deployment và Service

Một Kubernetes Service có thể đưa traffic tới Pods chạy trên node amd64 lẫn arm64. Dù image index có cùng top-level digest, **ứng dụng phải có behavior tương đương** cho giao thức/API mà Service phục vụ.

Rủi ro cần test:

- Serialization/endianness assumptions, integer widths, native struct layouts.
- Cryptographic library versions và tính tương thích TLS.
- Native codecs/JNI/plugins.
- Performance/latency biến động theo hardware.
- Filesystem/device/kernel feature differences.
- Data migrations và backward compatibility giữa các replicas.

**Image index giải quyết phân phối artifact theo platform; nó không tự giải quyết compatibility ở tầng ứng dụng.**

## 17. Kubernetes imagePullPolicy, pin digest và rollout

### 17.1. Tag mutable vẫn có thể gây drift

Nếu Deployment chỉ ghi `image: api:release`, hai node có thể resolve tag vào hai thời điểm khác nhau; `IfNotPresent` có thể dùng image đã cache, `Always` có thể resolve lại tag khi container được khởi tạo. Một tag được cập nhật có thể dẫn tới **khác index digest**, tức không chỉ phiên bản mà cả danh sách child manifests có thể khác.

Pin:

```text
registry.example.invalid/team/api@sha256:<INDEX_DIGEST>
```

giúp cố định top-level index object. Nhưng runtime vẫn chọn **child riêng từng platform** theo index đó.

### 17.2. `imagePullPolicy` không thay platform validation

| Policy | Ý nghĩa cơ bản | Giới hạn |
|---|---|---|
| `Always` | Kubelet yêu cầu runtime resolve/pull khi khởi tạo container; cache blobs có thể được dùng | Không làm tag immutable hoặc tạo child missing |
| `IfNotPresent` | Dùng image local nếu có theo runtime, pull nếu chưa có | Node cache khác nhau nếu tag mutable |
| `Never` | Chỉ dùng local image, không pull từ registry | Cần preload đúng architecture/digest |

Một deployment bằng digest có thể sử dụng `IfNotPresent` mà vẫn yêu cầu đúng object digest. Nếu child chưa có trên node và registry mất/không có quyền, vẫn thất bại.

### 17.3. Khi thay digest release

- Cập nhật **PodTemplate image reference** với index digest đã duyệt.
- Kubernetes controller rollout Pods mới theo strategy.
- Kubelet/runtime trên mỗi node chọn child manifest phù hợp.
- Canary/health tests kiểm tra cả node pools.
- Monitor `ImagePullBackOff`, `CrashLoopBackOff`, readiness và application behavior.
- Ghi runtime image identity theo **node/platform**.

Registry tag thay đổi **không tự restart** container đang chạy; `imagePullPolicy: Always` cũng không phải auto-update engine.

### 17.4. Quan sát cluster read-only

Nếu có quyền đọc namespace lab:

```bash
kubectl get nodes -L kubernetes.io/arch,kubernetes.io/os

kubectl get deployment api -n lab \
  -o jsonpath='{.spec.template.spec.containers[*].image}'

kubectl get pods -n lab -l app=api -o wide
```

Khi điều tra một Pod cụ thể:

```bash
kubectl get pod api-example -n lab \
  -o jsonpath='{.status.containerStatuses[*].imageID}'
```

`imageID` do runtime báo, có thể có format khác theo containerd/CRI-O và **không nhất thiết** là top-level index digest. Cần đối chiếu node architecture, child digest và registry evidence.

Không dùng lệnh rollout/restart hoặc thay nodeSelector trên production chỉ để thực hành.

## 18. Khi image không hỗ trợ architecture của node

### 18.1. Hai họ lỗi khác nhau

**Không có manifest phù hợp:** registry/index không có child cho OS/architecture được yêu cầu. Runtime có thể báo:

```text
no matching manifest for linux/arm64 in the manifest list entries
```

**Có manifest nhưng binary sai/không tương thích:** index khai báo arm64 nhưng image chứa entrypoint amd64 hoặc loader/library sai. Container có thể tải được nhưng không khởi chạy, với triệu chứng như:

```text
exec /usr/local/bin/server: exec format error
```

Thông điệp trên là **minh họa**; lỗi thực phụ thuộc runtime, OS, loader, filesystem và emulation.

### 18.2. Bảng chẩn đoán

| Triệu chứng | Giả thuyết cần kiểm tra | Bằng chứng |
|---|---|---|
| `no matching manifest` | Thiếu child platform, sai OS/arch/variant | `imagetools inspect`, node labels |
| `exec format error` | Binary/loader/entrypoint không đúng architecture hoặc format | ELF metadata, child manifest, logs |
| `illegal instruction` | CPU feature vượt khả năng node | Compiler flags, CPU features, native test |
| `No such file or directory` khi file tồn tại | Thiếu dynamic loader hoặc interpreter, sai shebang | `file`, `readelf`, image filesystem |
| Package manager lỗi trên arm64 | Repo không có binary package/ABI variant | Distro package metadata, build logs |
| Native addon module load error | Addon built trên build architecture, copied sai | `file`/module metadata, target sysroot |
| Tests chỉ fail ARM64 | Endianness/FFI/driver/kernel assumptions hoặc data race | Native logs, test matrix |
| Image pull auth error | Credentials/registry permission, không phải architecture | Kubelet events, registry auth/audit |
| App chạy nhưng rất chậm | Emulation/performance/dependency fallback | Native/emulation identity, CPU and latency metrics |

Đừng giải mọi lỗi bằng `--platform linux/amd64` trên ARM64 node: nếu dùng emulation, production performance/compatibility chưa được bảo đảm, và image có thể vẫn không hỗ trợ.

### 18.3. Cây quyết định

```mermaid
flowchart TD
    A["Pod/image không chạy trên một node pool"] --> B["Xác nhận OS/arch/variant thực của node"]
    B --> C["Đọc top-level index và child descriptors từ registry"]
    C --> D{"Có child phù hợp?"}
    D -->|"Không"| E["Bổ sung build platform hoặc giới hạn scheduling"]
    D -->|"Có"| F["Đọc entrypoint binary/ABI/loader và runtime logs"]
    F --> G{"Binary thực sự tương thích?"}
    G -->|"Không"| H["Sửa cross-build/native libs và kiểm thử lại"]
    G -->|"Có"| I["Kiểm tra policy, driver, secrets, network, performance"]
    E --> J["Chạy CI matrix + scan + promotion lại"]
    H --> J
    I --> J
```

## 19. Runtime security policy vẫn cần cho mỗi nền tảng

### 19.1. Cùng Pod securityContext nhưng khác kernel/driver behavior

Các policy như:

- `runAsNonRoot`/`runAsUser`.
- `allowPrivilegeEscalation: false`.
- `seccompProfile: RuntimeDefault`.
- `capabilities.drop: ["ALL"]`.
- `readOnlyRootFilesystem`.
- AppArmor/SELinux profiles, network policies.
- Resource limits và Pod Security Admission.

...vẫn cần áp đúng cho mỗi workload. Tuy nhiên, **kernel versions, OCI runtime, libc, syscall usage và device drivers** có thể khác giữa node pools. Một process ARM64 có thể dùng syscall/driver path khác, tạo policy denials không xuất hiện khi test AMD64.

Không xem "securityContext giống nhau" là chứng cứ ứng dụng đã vượt được **mọi runtime security checks** trên cả hai architectures.

### 19.2. Device và GPU khác biệt theo platform

Một image index có cả amd64 và arm64 chưa đủ cho GPU workloads. Cần kiểm tra:

- GPU/accelerator device có hiện diện tại node?
- Vendor driver/toolkit hỗ trợ OS/architecture/kernel tương ứng?
- Container native libraries hợp binary ABI và driver?
- Device plugin/permissions, cgroup/LSM/seccomp được cấu hình?
- Workload được schedule đúng node pool có device resource?
- CPU fallback có được chấp nhận hay sẽ làm thay đổi security/performance?
- Data isolation và multi-tenant risk đã được duyệt?

**Kiểm soát supply chain phải bao gồm native drivers/toolkit**, không chỉ source Go/Python của ứng dụng.

### 19.3. Host kernel CVE không nằm trong mọi image scan

Một image multi-platform thường chứa **userspace dependencies**, không đóng gói kernel Linux của node. Do đó:

- Scan M1/M2 giúp đánh giá phần mềm trong từng image artifact.
- Host kernel/container runtime vulnerabilities cần **host/node inventory và patch management** riêng.
- LSM/seccomp/capabilities/Pod policy giảm một số attack paths, nhưng không thay cập nhật kernel.
- Sự khác biệt giữa node kernels có thể làm cùng một image child chạy khác nhau về quyền hoặc syscall support.

## 20. Artifact reproducibility và cache theo nền tảng

### 20.1. Cache layers không phải evidence an ninh

BuildKit có thể chia sẻ cache giữa stages và platforms khi các bước thực sự tương đương; các bước target-specific thường tạo output khác nhau. Build cache giúp tốc độ nhưng không chứng minh:

- Artifact đã được quét.
- Dependencies không bị thay.
- Code được build đúng source commit.
- Builder đã được xác thực.
- Metadata/chữ ký phù hợp release.

Nếu cache có thể bị viết bởi untrusted jobs, đó là **một phần supply-chain threat model**: cần tách trust domain và kiểm soát cache import/export.

### 20.2. Một cache hit chưa bảo đảm image hoàn toàn reproducible

Hai lần build cùng Dockerfile có thể có digest khác vì:

- Tag base image dịch chuyển giữa hai lần.
- Package repository hoặc lockfile không khóa đủ dependency.
- Timestamps, build metadata, filesystem metadata.
- Buildx/BuildKit frontend/toolchain hoặc image exporter version.
- Compiler flags và target CPU feature khác.
- Platform-specific dependency availability.
- Layer compression/media-type transformations.
- Provenance/SBOM attestation settings làm thay đổi index metadata.

Cần phân biệt **khác biệt hợp lệ về representation** với **khác biệt không được dự kiến về source/dependency**.

### 20.3. Lập bảng input/output per-platform

| Loại | M1 / amd64 | M2 / arm64 |
|---|---|---|
| Source commit | Cùng commit đã duyệt | Cùng commit đã duyệt |
| Dockerfile digest | D-FILE | D-FILE |
| Builder identity | Builder X | Builder Y hoặc X |
| Toolchain version | Ghi thực tế | Ghi thực tế |
| Base child manifest | B1 | B2 |
| Native dependency packages | SBOM1 | SBOM2 |
| Compiler architecture flags | `GOARCH=amd64` | `GOARCH=arm64` |
| Output child digest | M1 | M2 |
| Test/scan/attest | Evidence M1 | Evidence M2 |
| Index descriptor | `linux/amd64 → M1` | `linux/arm64 → M2` |

Đây là bảng ví dụ, không mặc định hai lượt build đều dùng cùng Dockerfile hoặc toolchain. **Ghi input thực tế** giúp giải thích vì sao cùng source nhưng digests khác và hỗ trợ truy tìm artifact bị ảnh hưởng khi có CVE.

## 21. Bài thực hành 1 — Đọc OCI image index và child manifests

### 21.1. Điều kiện an toàn

Cần Docker CLI có Buildx plugin và quyền **đọc registry public**. Bài lab không yêu cầu push, thay daemon, cài QEMU hoặc dùng quyền root. Nếu không có network/Buildx, người học có thể trả lời bằng sơ đồ OCI ở mục 3 và ghi giới hạn `UNKNOWN`.

Chọn tag ví dụ `docker.io/library/alpine:3.21`. Tag có thể được cập nhật; **digest thực phải lấy tại thời điểm lab**.

### 21.2. Truy vấn registry

```bash
docker version
docker buildx version
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Ghi các thông tin:

1. `Name` và `MediaType` của top-level object.
2. `Digest` của top-level index hoặc manifest.
3. Descriptors cho `linux/amd64` và `linux/arm64` có tồn tại không?
4. `Digest` của từng child manifest tương ứng.
5. Có entries metadata/attestations hoặc `unknown/unknown` không?
6. Ghi timestamp UTC của lần truy vấn.

Có thể đọc manifest JSON thô nếu Buildx hỗ trợ:

```bash
docker buildx imagetools inspect --raw docker.io/library/alpine:3.21
```

Kết quả có thể rất dài; không chia sẻ raw metadata private có thể chứa tên nội bộ hoặc đường dẫn registry nhạy cảm.

### 21.3. Mẫu bảng báo cáo

| Đối tượng | Platform/media type | Digest thực | Vai trò |
|---|---|---|---|
| Top-level | Index hoặc manifest | ... | Resolve từ tag |
| Child M1 | `linux/amd64` | ... | Binary/layers AMD64 |
| Child M2 | `linux/arm64` | ... | Binary/layers ARM64 |
| Entry khác nếu có | Metadata/attestation | ... | Không tự coi là runnable container |

### 21.4. Câu hỏi

- Top-level digest và AMD64 child digest có nhất thiết bằng nhau? **Không nếu top-level là index**, vì hai object khác nhau.
- Entry `unknown/unknown` có luôn là lỗi publishing? **Không**; có thể là attestation descriptor, cần kiểm tra media type/annotations.
- Muốn phát hành chính image này sau một tháng, giữ mỗi tag `3.21` đã đủ? **Không**; cần digest, platform mapping và retention.
- Nếu ARM64 child không tồn tại, có nên gắn metadata giả ARM64 vào AMD64 binary? **Không**, vì binary không được chuyển kiến trúc.

**Tiêu chí đạt:** vẽ được một index có hai runtime children và phân biệt metadata descriptors.

## 22. Bài thực hành 2 — Nhận diện nền tảng của client, daemon và image

### 22.1. Tại sao cần ba góc nhìn?

Một laptop `amd64` có thể dùng context SSH tới **ARM64 daemon**. Một image AMD64 trên ARM64 host có thể cần emulation. Đừng dùng architecture của terminal đang gõ Docker CLI để kết luận luôn platform mà daemon sẽ chọn.

### 22.2. Thu thập read-only

Trên Linux workstation/host lab có Docker:

```bash
uname -m
docker context show
docker version
docker info --format 'Server={{.Name}} Architecture={{.Architecture}} OSType={{.OSType}}'
```

Nếu image không có sẵn local nhưng lab được phép pull:

```bash
docker pull alpine:3.21
docker image inspect alpine:3.21 \
  --format 'LocalOS={{.Os}} Arch={{.Architecture}} Variant={{.Variant}} ImageID={{.Id}}'
```

`docker pull` thay cache trên **daemon host**, không nhất thiết trên workstation. `.Variant` có thể rỗng; cách image store biểu diễn multi-platform images phụ thuộc version.

### 22.3. Bảng kết quả

| Thuộc tính | Cách lấy | Kết quả |
|---|---|---|
| CLI host architecture | `uname -m` | ... |
| Docker context | `docker context show` | ... |
| Daemon host architecture | `docker info` | ... |
| Image OS/arch local | `docker image inspect` | ... |
| Top-level registry index digest | `imagetools inspect` | ... |
| Expected deployment platforms | Cluster inventory/requirements | ... |

### 22.4. Diễn giải

- `uname -m=x86_64` ở laptop, `docker info Architecture=aarch64/arm64` ở server: ai quyết định platform mặc định? Cần xem **daemon/runtime và platform override**, không chỉ laptop.
- Local cache chỉ có AMD64: có chứng minh registry không có ARM64 child? **Không**.
- `ImageID` và top-level index digest khác nhau: có phải tampering? **Không mặc định**; config vs index là hai object types.
- Nếu Docker context đang là production, bạn có nên pull image demo không? **Không**; dừng ở thao tác quan sát hoặc chuyển sang lab theo quy trình.

**Tiêu chí đạt:** phân biệt client host, daemon host và child image platform.

## 23. Bài thực hành 3 — Review lỗi Dockerfile cross-build

### 23.1. Dockerfile có lỗi logic

```dockerfile
# CHỈ REVIEW — không cần build.
FROM --platform=$BUILDPLATFORM golang:1.24 AS builder
WORKDIR /src
COPY main.go .
RUN go build -o /out/server ./main.go

FROM alpine:3.21
COPY --from=builder /out/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
```

Pipeline muốn xuất cả AMD64 và ARM64:

```bash
# KHÔNG chạy nguyên văn: registry ví dụ không có thật.
docker buildx build --platform linux/amd64,linux/arm64 --push \
  -t registry.example.invalid/team/server:review .
```

### 23.2. Phân tích lỗi

- Builder stage chạy theo `BUILDPLATFORM`.
- `go build` không dùng `TARGETOS/TARGETARCH` → sinh binary theo build platform trong phần lớn trường hợp.
- Runtime stage `FROM alpine` có thể được chọn ARM64 khi build target ARM64.
- AMD64 binary bị copy vào ARM64 image dù manifest metadata báo ARM64.
- Kết quả có thể gây `exec format error` trên ARM64 node.
- CI chỉ kiểm tra Buildx build success có thể bỏ sót runtime failure.

### 23.3. Sửa đúng cho Go thuần, không phụ thuộc CGO

```dockerfile
FROM --platform=$BUILDPLATFORM golang:1.24 AS builder
WORKDIR /src
ARG TARGETOS
ARG TARGETARCH
COPY main.go .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/server ./main.go

FROM alpine:3.21
COPY --from=builder /out/server /usr/local/bin/server
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/server"]
```

Với CGO/C/C++ hoặc native addon, cần cross-toolchain/sysroot phù hợp hoặc native builder và kiểm thử trên target. Bản sửa này **không chứng minh** image đã được scan, ký hoặc an toàn.

### 23.4. Câu hỏi mở rộng

1. Nếu builder ARM64 và target AMD64, biến nào cần đi vào compiler?
2. Nếu C++ sử dụng `-march=native` trên một CPU mới, deployment đến CPU cũ cùng `amd64` có thể gặp gì?
3. Nếu Python wheel AMD64 bị copy vào ARM64 final image, metadata platform có tự sửa ABI không?
4. Vì sao cần native tests dù build cross-compile đã thành công?
5. Nếu Docker Engine image store không hỗ trợ local multi-platform output, nên chọn exporter/builder phù hợp thế nào thay vì ép push production?

## 24. Bài thực hành 4 — Ma trận SBOM/CVE coverage

### 24.1. Đầu vào mô phỏng

Release index I trỏ tới M1/amd64 và M2/arm64. CI trả:

| Record | Target | Kết quả |
|---|---|---|
| Test-A | M1/amd64 | PASS |
| Test-B | M2/arm64 | PASS |
| SBOM-A | M1/amd64 | Đã tạo |
| SBOM-B | M2/arm64 | **Thiếu** |
| Scan-A | M1/amd64 | PASS theo policy |
| Scan-B | Tag `:latest` không ghi digest | PASS nhưng chưa rõ subject |
| Signature-I | Index I | Chữ ký hợp lệ |
| Provenance-A | M1 | Trusted builder |
| Provenance-B | M2 | **Thiếu** |

### 24.2. Yêu cầu

Điền ma trận:

| Platform/manifest | Native test | SBOM | Scan đúng digest | Provenance | Gate |
|---|---|---|---|---|---|
| AMD64/M1 | PASS | Có | PASS | Có | Có thể đủ nếu các policies khác đạt |
| ARM64/M2 | PASS | Thiếu | Chưa xác nhận | Thiếu | **BLOCK** |

Không được coi chữ ký index I tự tạo SBOM hay provenance cho M2. Khi tool báo "scan PASS" mà thiếu subject, phải kiểm tra **digest, platform và scanner version** trước khi chấp nhận.

### 24.3. Câu hỏi

- Nếu scanner không hỗ trợ native package format của M2, trạng thái là PASS hay UNKNOWN? **UNKNOWN**, cần gap/remediation.
- Nếu một CVE chỉ có trên M1, nên kiểm tra gì trước khi quyết định rollout? **Phạm vi node AMD64, khả năng khai thác, vendor advisory, compensating controls và policy**.
- Release index đã pin có đủ không khi M2 chưa có SBOM? **Không** nếu policy yêu cầu per-platform coverage.
- Nếu M2 chưa được hỗ trợ an toàn, có nên xóa child descriptor ARM64 khỏi index mà không thay release digest? **Không thể**: thay index bytes làm thay index digest.

**Tiêu chí đạt:** mỗi report có **child digest và platform rõ ràng**, không gắn chung một scanner result vào cả index.

## 25. Bài thực hành 5 — Kubernetes node architecture và Pod image ID

### 25.1. Điều kiện

Có quyền read-only tới cluster/namespace lab. Không tạo/sửa Pods, không cần hostPath/privileged hoặc runtime socket.

### 25.2. Thu thập thông tin

```bash
kubectl get nodes -L kubernetes.io/arch,kubernetes.io/os
kubectl get deployments -n lab
kubectl get pods -n lab -o wide

# Chỉ dùng khi có Deployment tương ứng:
kubectl get deployment api -n lab \
  -o jsonpath='{.spec.template.spec.containers[*].image}'
```

Nếu đã xác định Pod cụ thể:

```bash
kubectl get pod api-example -n lab \
  -o jsonpath='{.status.containerStatuses[*].imageID}'
```

Tên resource chỉ là ví dụ; thay bằng tên thực tế trong phạm vi cho phép. Nếu Pod có nhiều containers, lấy đúng status entry theo tên container.

### 25.3. Phân tích

| Câu hỏi | Evidence |
|---|---|
| Pod chạy node nào? | `spec.nodeName` / wide output |
| Node OS/architecture? | Node labels và inventory |
| PodTemplate pin tag hay digest? | `spec.containers[].image` |
| Index có child tương ứng? | Registry imagetools inspect |
| Runtime chọn image nào? | `status.containerStatuses[].imageID` + CRI metadata |
| Có evidence cho child đó? | Native tests, SBOM, scan, signature/provenance |

**Cẩn thận:** `imageID` format thay đổi theo CRI/runtime và có thể không phải top-level index digest; không tự so string rồi kết luận image khác.

### 25.4. Tình huống lỗi

Deployment chỉ có AMD64 child nhưng node pool có ARM64 nodes và không có scheduling constraint. Scheduler có thể đặt Pod lên ARM64; runtime báo no matching manifest. Hai hướng khắc phục:

- Build/test/scan/sign child ARM64 rồi cập nhật index digest.
- Hoặc giới hạn scheduling vào AMD64 nodes đã được duyệt.

Không được gắn nhãn ARM64 vào binary AMD64 để “qua cửa” validator.

## 26. Bài thực hành 6 — Thiết kế release gate và registry promotion

### 26.1. Pipeline chưa an toàn

```text
Build amd64 + arm64 → push :staging
Scan :staging một lần trên CI amd64
Copy :staging sang production registry
Deploy production-repo:staging
```

Điểm yếu:

1. Tag mutable: mỗi job có thể resolve sang index digest khác.
2. Scanner có thể chỉ scan child AMD64.
3. Mirror có thể bỏ child ARM64 hoặc attestation descriptors.
4. Destination digest có thể đổi vì representation transforms.
5. Deploy bằng tag chưa cố định release artifact.
6. Chưa xác minh provenance/signature, registry retention và runtime identity.

### 26.2. Release gate mới — pseudocode

```text
INPUT:
  reviewed source commit, approved build workflows
  expected platform matrix (linux/amd64, linux/arm64)

BUILD:
  produce children M1/M2 and publish index I
  capture top-level and child digests from the push result

VERIFY:
  inspect I and enumerate runnable child platforms
  require child digest for every supported node platform
  require native functional tests for each child
  require SBOM + security scan whose subject matches each child
  require verified signature/provenance and trusted builder identity
  block missing/unknown/mismatched evidence

PROMOTE:
  copy full index graph, layers and required attestations
  inspect destination index I2 and child descriptors
  verify content/identity, explain any digest transformations

DEPLOY:
  pin production-repo@sha256:I2
  canary and verify runtime identities across node pools
  retain I2/children plus prior release for rollback
```

Đây là **policy pseudocode**, không phải lệnh production. Các hệ thống thực cần mapping đúng kiểu OCI objects, signature formats, platforms và scanner behavior.

### 26.3. Câu hỏi kiểm tra

1. Nếu I2 khác I, có phải luôn bị hack? **Không**; review transforms, bytes, signature/provenance và policy.
2. Nếu chỉ một child có CVE mức cao, index còn được duyệt không? **Tùy deployment scope/risk policy**, không tự bỏ qua.
3. Nếu signature index hợp lệ mà provenance M2 thiếu? **Không tự coi M2 đã đủ trust evidence**.
4. Nếu registry dọn child blob trước kỳ rollback? **Digest vẫn có ý nghĩa identity nhưng pull thất bại**.
5. Nếu chưa có ARM64 native tests, có nên gắn label "multi-arch verified"? **Không**.

## 27. Bài thực hành 7 — Chẩn đoán lỗi theo nền tảng

### 27.1. Đầu vào giả định

SRE nhận bốn ticket:

| Ticket | Triệu chứng | Dữ kiện ban đầu |
|---|---|---|
| T1 | `no matching manifest for linux/arm64` | Index chỉ có child amd64 |
| T2 | `exec format error` trên ARM64 | Builder dùng `BUILDPLATFORM`, không cross-compile |
| T3 | `illegal instruction` trên AMD64 node cũ | Binary dùng `GOAMD64=v3` vượt CPU features |
| T4 | Python app thiếu native wheel trên ARM64 | Dependency resolver phải build từ source |

### 27.2. Mẫu điều tra

```text
Ticket:
  Asset/node OS, architecture, CPU features:
  Top-level release index digest:
  Selected child manifest digest:
  Image entrypoint, loader and ABI:
  Compiler target and native dependencies:
  Observed error/time:
  Hypothesis (not yet proof):
  Evidence to confirm:
  Safe remediation:
  Test, scan and release approval:
  Owner and risk:
```

### 27.3. Hướng xử lý

- **T1:** xây dựng/publish child ARM64 có kiểm thử hoặc hạn chế scheduling vào AMD64 pool. Không gắn giả platform descriptor.
- **T2:** sửa compiler target hoặc native libraries; build lại, chạy **native ARM64 tests**.
- **T3:** chọn CPU instruction baseline thấp hơn hoặc giới hạn node pool có features tương thích; có inventory bằng chứng.
- **T4:** kiểm tra wheel tags, package availability và compiler/toolchain; dùng native builder hoặc thay dependency phù hợp; scan dependency output mới.

**Tiêu chí đạt:** có thể giải thích nguyên nhân kỹ thuật, không dùng `--privileged` hay tắt seccomp để “sửa” sai kiến trúc. Khi sửa một child, index/release digest có thể đổi và cần test/scan/sign/promotion lại.

## 28. Threat modeling và ứng phó sự cố multi-platform

### 28.1. Các đường rủi ro supply chain

| Rủi ro | Tình huống | Tác động |
|---|---|---|
| **Build substitution** | Untrusted builder tạo child ARM64 rồi ghép vào index | Một node pool chạy artifact không được duyệt |
| **Scan blind spot** | Scan chỉ AMD64 nhưng phát hành ARM64 | Không phát hiện CVE/dependency rủi ro ở ARM64 |
| **Tag/index tampering** | Attacker thay index của release tag | Các nền tảng có thể nhận image khác |
| **Registry mirror loss** | Copy tool bỏ child/attestation descriptors | Pull thất bại hoặc thiếu evidence nguồn gốc |
| **Toolchain compromise** | Native compiler/dependency mirror của một platform bị chiếm | Backdoor chỉ xuất hiện trên một kiến trúc |
| **CPU/ABI mismatch** | Build theo instruction set hoặc libc không tương thích | Crash/DoS và rollout failure |
| **Privilege workaround** | Mở privileged/host mounts khi container ARM64 lỗi | Tăng rủi ro node/kernel |
| **Artifact GC** | Registry xóa child của release cũ | Không khôi phục/rollback được |

### 28.2. Luồng ứng phó

```mermaid
flowchart TD
    ALERT["Alert lỗi image, CVE hoặc tampering theo platform"] --> ID["Định danh registry, index digest và child manifests"]
    ID --> MAP["Map Pods/nodes tới platform và runtime image ID"]
    MAP --> LOGS["Bảo toàn CI, build, SBOM, signer, registry và admission logs"]
    LOGS --> Q{"Chỉ một child hay toàn bộ trust chain?"}
    Q -->|"Một child"| PART["Giới hạn rollout/scheduling platform đó"]
    Q -->|"Signer, registry, CI bị nghi chiếm"| ALL["Cô lập release, thu hồi quyền theo IR runbook"]
    PART --> FIX["Rebuild đúng target, test/scan/sign mới"]
    ALL --> FIX
    FIX --> D["Deploy index digest được phê duyệt, monitor"]
    D --> R["Retention, root cause và cập nhật policy"]
```

Một lỗi compatibility thuần túy không phải lúc nào cũng là compromise. Tuy vậy, nếu nghi signer/CI runner/registry credential bị lộ, phải mở rộng điều tra tới **mọi artifacts** do principal đó phát hành.

### 28.3. Evidence phục vụ incident

- Registry, repository, tag histories, top-level index digest.
- Child descriptors, platform, media type, attestation annotations.
- Runtime image identity, Pod/node mapping, timestamp UTC.
- Builder identity, source commit, toolchain versions, compiler flags.
- Base image child digests, dependency/SBOM metadata.
- Vulnerability scan report/tool/DB version theo từng child.
- Signing/attestation subject, issuer/identity và policy.
- Registry push/pull/delete logs, deployment approvals và runtime alerts.
- Rollback index/child retention và test recoverability.

Không lưu private keys/registry tokens trong incident report. Nếu node bị nghi compromised, tham chiếu thêm logs từ ngoài node và thực hiện thay node/rotate credentials theo IR runbook.

### 28.4. Bài học từ sự cố giả định

Một index I có hai children M1 và M2. Phát hiện M2 bị chèn thêm binary không có trong mã nguồn. Đừng chỉ xóa tag `:prod`:

1. Xác định Pods trên **ARM64 node pool** đã thực sự chạy M2 hay chưa.
2. Kiểm tra CI job/runner/registry audit gắn M2 với identity nào.
3. Xác minh signature index I và provenance của M2, phát hiện bypass.
4. Ngăn tiếp tục rollout artifact chưa được duyệt.
5. Thu hồi credentials có dấu hiệu bị lộ và rà soát các artifacts khác.
6. Rebuild/release từ nguồn tin cậy, đo scan/SBOM và runtime identity.
7. Kiểm tra host/Pod runtime logs và secrets nếu M2 đã chạy.
8. Sau khi xác minh, cập nhật CI release gate để chặn thiếu provenance/platform evidence.

## 29. Checklist release readiness cho image nhiều kiến trúc

### 29.1. Index và platform

- [ ] Đã xác định supported `os/arch[/variant]` và CPU feature baseline.
- [ ] Đã biết top-level object là image index hay direct manifest.
- [ ] Mỗi platform được hỗ trợ có child manifest digest chính xác.
- [ ] Không gắn metadata platform giả cho binary sai kiến trúc.
- [ ] Attestation/metadata descriptors không bị đếm nhầm là runtime platforms.
- [ ] Base-image index/children được pin hoặc ghi nhận theo policy.
- [ ] Registry promotion giữ đầy đủ child manifests, configs, layers.
- [ ] Chữ ký/attestation và subject relationships vẫn đủ sau mirror.
- [ ] Đã kiểm tra source/destination digests thay vì chỉ tag.
- [ ] Có retention cho active release và rollback release.

### 29.2. Build, kiểm thử và ABI

- [ ] `BUILDPLATFORM`/`TARGETPLATFORM` và compiler flags được dùng đúng.
- [ ] Có native binaries/libs đúng OS/architecture/ABI.
- [ ] Không dùng CPU feature vượt hỗ trợ node pool nếu không có scheduling control.
- [ ] Trusted builders/cache được quản lý theo trust boundary.
- [ ] Native startup/functional/integration tests chạy cho mỗi production platform.
- [ ] Kiểm thử native addons, wheels, JNI, CGO và driver-dependent code.
- [ ] Có test về TLS/network, filesystem, non-root và seccomp/LSM per-platform.
- [ ] Có capacity/performance data phù hợp node architecture.
- [ ] Có runbook xử lý `no matching manifest`/`exec format error`/`illegal instruction`.

### 29.3. SBOM, CVE và provenance

- [ ] SBOM final image gắn với đúng child digest/platform.
- [ ] Mỗi scan report có subject digest, scanner version/DB và timestamp.
- [ ] Scanner bao phủ distro/packages và architectures cần deploy.
- [ ] Host kernel/runtime vulnerabilities được quản lý riêng với image scanning.
- [ ] Verified signatures/provenance có trusted signer/builder identity.
- [ ] Release gate xử lý `MISSING`/`UNKNOWN` evidence đúng, không gộp vào PASS.
- [ ] Build/promotion không dùng credential vượt quyền hoặc signer key không được bảo vệ.
- [ ] Index/child provenance có truy vết tới source commit và CI job.

### 29.4. Kubernetes và vận hành

- [ ] Node architecture inventory và labels đáng tin, cập nhật.
- [ ] Pod chỉ có thể schedule trên node mà image index hỗ trợ.
- [ ] Dùng nodeSelector/affinity khi release mới hỗ trợ một phần node pools.
- [ ] Render cuối của Helm/GitOps/Deployment có image index digest đã duyệt.
- [ ] `imagePullPolicy` được hiểu đúng: cache/resolve không phải content trust.
- [ ] Runtime image IDs và các node platforms được quan sát trong rollout.
- [ ] Có canary và health checks cho từng platform.
- [ ] Non-root/capabilities/seccomp/secrets/network policies không bị tắt để chữa ABI errors.
- [ ] Image/registry retention bảo đảm recovery thực tế.

## 30. Những ngộ nhận thường gặp

| Nhận định thiếu hoặc sai | Diễn giải đúng |
|---|---|
| “Một tag chỉ có một binary.” | Tag có thể trỏ index chứa nhiều child images. |
| “Một index digest tức mọi node chạy cùng binary bytes.” | Các child manifests có thể khác binary, packages và libraries. |
| “Image ID luôn là index digest.” | Image ID thường là image config digest. |
| “`linux/amd64` chạy được trên mọi CPU x86-64.” | CPU extensions/microarchitecture có thể khác. |
| “`--platform` biến CPU ARM64 thành AMD64.” | Nó chọn/yêu cầu platform; emulation/runtime phải hỗ trợ. |
| “QEMU thay hoàn toàn native testing.” | Emulation không thay native drivers, performance và mọi behavior. |
| “Cross-compile thành công là image chắc chạy.” | Cần kiểm thử loader, ABI và native dependencies. |
| “`FROM` một tag nghĩa hai architectures có cùng layers.” | Base image index chọn child riêng. |
| “Ứng dụng Go/Python/Java không có rủi ro architecture.” | CGO, wheels, JNI, JVM và native libs vẫn khác nhau. |
| “Ba descriptors luôn là ba runtime platforms.” | Có thể gồm attestation/`unknown/unknown` metadata. |
| “Scan index trên AMD64 đồng nghĩa quét ARM64.” | Phụ thuộc scanner behavior và platform selection. |
| “SBOM base image cũng là SBOM final image.” | Final artifacts có thể chứa thêm dependency hoặc binary khác. |
| “Signature index chứng minh mọi child đã test.” | Chữ ký không thay per-platform test/scan evidence. |
| “CVE ở một child chắc ảnh hưởng mọi children giống nhau.” | Package versions và native binary paths có thể khác. |
| “Registry mirror luôn giữ nguyên digest.” | Nếu bytes/representation đổi, digest có thể đổi. |
| “Registry mirror luôn tạo digest mới.” | Copy bảo toàn đúng bytes có thể giữ digest. |
| “Pin index digest tự tạo ARM64 support.” | Index có thể thiếu child ARM64. |
| “Kubernetes scheduler tự verify OCI index support.” | Scheduler và runtime image resolution là các bước khác nhau. |
| “`imagePullPolicy: Always` biến tag thành bất biến.” | Nó không ngăn retag hay đổi index. |
| “Chữa lỗi exec format bằng `--privileged`.” | Privilege không biến binary sai ABI thành hợp lệ và còn gây rủi ro host. |
| “Digest giữ nguyên thì CVE status giữ nguyên.” | Advisories và DB cập nhật theo thời gian. |
| “Digest bất biến nghĩa artifact tồn tại mãi.” | Registry có thể xóa/garbage-collect object. |
| “Test mỗi AMD64 đủ nếu cùng Git commit.” | Toolchains, packages và runtime behavior khác theo platform. |

## 31. Câu hỏi ôn tập có đáp án ngắn

1. **Platform OCI gồm gì?** OS, architecture, variant khi cần; một số nền tảng còn có OS version/features.
2. **`uname -m=x86_64` thường ứng với OCI arch nào?** `amd64`.
3. **OCI image index là gì?** Object chứa descriptors cho manifests/metadata, hỗ trợ lựa chọn image theo platform.
4. **Image manifest khác index ở đâu?** Manifest mô tả config/layers một image; index có thể trỏ nhiều manifests.
5. **Cùng index digest có bảo đảm cùng binary ARM64 và AMD64?** Không.
6. **Vì sao child digests khác?** Object bytes của config/layers/binaries/packages có thể khác.
7. **Image ID có luôn bằng registry manifest digest?** Không.
8. **Tag `v2.4.0` có tự immutable không?** Không, tùy registry policy.
9. **`--platform linux/amd64` trên ARM64 chắc chạy được?** Không; cần runtime/emulation phù hợp.
10. **QEMU có thay native tests không?** Không.
11. **`BUILDPLATFORM` là gì?** Nền tảng builder thực thi build stage.
12. **`TARGETARCH` để làm gì?** Chỉ kiến trúc output cho compiler/build khi toolchain hỗ trợ.
13. **Vì sao builder stage theo BUILDPLATFORM có thể sinh sai binary target?** Vì compiler có thể mặc định build host arch nếu không set target.
14. **`GOAMD64=v3` có thể lỗi trên AMD64 cũ?** Có, nếu CPU thiếu instruction extensions.
15. **Python ARM64 có thể khác AMD64 thế nào?** Wheel availability, native extensions, packages/libs.
16. **Đã publish ARM64 manifest tức app chạy ARM64?** Không; cần native runtime/ABI tests.
17. **Vì sao AMD64 scan không thay ARM64 scan?** Dependency/versions/coverage khác nhau.
18. **SBOM cần gắn vào object nào?** Đúng final child manifest/platform, có mapping index.
19. **Signature index thay SBOM mọi child không?** Không.
20. **`unknown/unknown` trong index luôn là lỗi không?** Không; có thể là metadata/attestation.
21. **Copy qua registry giữ digest khi nào?** Khi bytes object được bảo toàn.
22. **Scheduler Kubernetes có đảm bảo image hỗ trợ node trước khi bind?** Không nên giả định.
23. **Thiếu ARM64 manifest cần làm gì?** Build/test child hoặc constrain scheduling.
24. **`ImagePullBackOff` luôn do architecture?** Không, có thể do auth/network/registry.
25. **`exec format error` luôn do sai CPU?** Không, kiểm tra format/loader/entrypoint/runtime.
26. **Kernel CVE có thể bị quét hoàn toàn bằng SBOM image?** Không mặc định; cần host assessment.
27. **Pin index digest giúp gì?** Khóa bytes index và danh sách child descriptors.
28. **Pin index giải quyết mọi supply-chain risk?** Không; cần signing/provenance/scanning và runtime controls.
29. **Thiếu ARM64 SBOM thì release gate nên làm gì?** Block hoặc explicit exception theo policy, không tự PASS.
30. **Rollback multi-arch release cần giữ gì?** Index, children, configs/layers, evidence và phiên bản compatible.
31. **Vì sao canary theo platform?** Mỗi CPU/ABI/driver có failure mode riêng.
32. **Một release chỉ hỗ trợ AMD64 có cần fake ARM64 index entry?** Không.
33. **Vì sao signature hợp lệ chưa chứng minh không có CVE?** Signature xác nhận artifact/identity, không thay vulnerability management.
34. **Vì sao không dùng `--privileged` để sửa lỗi ABI?** Nó mở host privilege nhưng không sửa machine code.
35. **Điều gì giúp phân tích hai build khác digest?** Commit, base child, toolchain/flags, platform, SBOM, config/layers và timestamp.

## 32. Nguồn tham khảo và kết luận

Nên đối chiếu tài liệu theo **phiên bản OCI spec, Docker/BuildKit/Buildx, Kubernetes, compiler, distro và scanner** đang dùng:

- [OCI Image Index Specification](https://github.com/opencontainers/image-spec/blob/main/image-index.md) — index descriptors và OS/architecture/variant.
- [OCI Image Manifest Specification](https://github.com/opencontainers/image-spec/blob/main/manifest.md) — cấu trúc manifest/config/layers.
- [OCI Image Configuration](https://github.com/opencontainers/image-spec/blob/main/config.md) — OS, arch, entrypoint và rootfs metadata.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — phân phối image objects và content digests.
- [Docker Docs — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/) — native, emulation, cross-compilation.
- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — `FROM --platform` và automatic build platform arguments.
- [Docker Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/) — index/child descriptors và raw output.
- [Docker Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/) — `--platform`, exporters và metadata file.
- [Docker Build attestations](https://docs.docker.com/build/metadata/attestations/) — provenance và SBOM attestations.
- [Docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — local image metadata.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image digest, pull policy.
- [Kubernetes — Node Labels](https://kubernetes.io/docs/reference/node/node-labels/) — `kubernetes.io/arch`, `kubernetes.io/os`.
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — node selection/affinity.
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/) — image pull/start problems.
- [SPDX Specification](https://spdx.dev/specifications/) — SBOM schema/relationships.
- [CycloneDX Specification](https://cyclonedx.org/specification/overview/) — SBOM/dependency data.
- [Sigstore — Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/) — cryptographic verification và identity policy.
- [SLSA Framework](https://slsa.dev/) — build provenance và integrity.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — bảo mật container suốt vòng đời.

**Kết luận:** image nhiều kiến trúc là **một tập artifact được chọn theo nền tảng**, không phải một binary giống nhau chạy trên mọi CPU. **Một tag hoặc index digest có thể dẫn tới nhiều child manifests**, mỗi child có config, layers, native libraries, OS packages, SBOM và vulnerability profile khác nhau. Phát hành an toàn đòi hỏi liên kết **source/build inputs → target platform → child manifest digest → native testing → SBOM/CVE/provenance → index digest → registry promotion → node/runtime identity**. Pin đúng artifact, ký/xác minh nguồn gốc, kiểm thử đủ platform và duy trì rollback/monitoring là điều kiện để tránh sai lầm “AMD64 đã đạt nên ARM64 mặc nhiên đạt” trong DEVSECOPS_CONTAINER_SECURITY.






