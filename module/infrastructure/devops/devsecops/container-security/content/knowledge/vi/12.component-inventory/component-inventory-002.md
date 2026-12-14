# Kiểm kê gói hệ điều hành và thư viện ứng dụng

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Kiểm kê thành phần  
> **Chủ đề:** Kiểm kê gói hệ điều hành và thư viện ứng dụng  
>
> **Tình huống mở đầu:** Một đội phát triển đã khai báo đúng năm thư viện trong `package.json` và Dockerfile chỉ có hai dòng `RUN`. Khi quét image production, scanner lại tìm thấy hàng trăm packages, hai bản `libcrypto` và một native addon khác kiến trúc. Chúng đến từ đâu, làm sao ghi nhận chính xác và bằng chứng nào cho thấy kết quả inventory bao phủ **đúng image đang chạy**?

## 1. Mục tiêu và vai trò của kiểm kê trong DevSecOps

Kiểm kê thành phần (component inventory) là quá trình nhận diện, chuẩn hóa, đối chiếu và duy trì danh sách **gói hệ điều hành**, **thư viện ứng dụng**, **runtime**, **native binaries** và các dependency liên quan trong một artifact cụ thể. Trong bảo mật container, inventory thường được thể hiện dưới dạng **Software Bill of Materials (SBOM)** hoặc báo cáo kỹ thuật tương đương, gắn với image digest và platform.

Sau bài học, người học có thể:

1. Phân biệt **OS package**, **application library**, **runtime**, **build dependency**, **transitive dependency**, **vendored component**, **static/dynamic library** và **container artifact**.
2. Lấy inventory từ hệ sinh thái **Debian/Ubuntu (dpkg/APT)**, **RPM (RHEL/Fedora/UBI/SUSE)** và **Alpine (APK)** mà không nhầm các phiên bản hay architecture.
3. Kiểm kê dependency theo **npm/pnpm/yarn**, **pip/Poetry**, **Maven/Gradle**, **Go modules**, **NuGet**, **Cargo** và native libraries theo phương pháp phù hợp.
4. Hiểu sự khác biệt giữa **dependency manifest/lockfile**, **package database của filesystem image**, **binary analysis** và **SBOM**.
5. Phân biệt **declared**, **resolved**, **installed**, **bundled** và **loaded-at-runtime**: chúng không luôn là cùng tập thành phần.
6. Đọc OCI image index, manifest, layers và nhận diện **final image vs builder stage**, multi-platform children và image config.
7. Sử dụng hoặc phân tích lệnh của Syft, Trivy, Grype, package managers và công cụ ELF inspection trên môi trường lab.
8. Chuẩn hóa package identity: **PURL**, package name/version/namespace, distro release, source package, architecture và **CPE** khi phù hợp.
9. Thiết kế SBOM theo chuẩn **SPDX hoặc CycloneDX** với artifact identity, component relationships và metadata đủ truy vết.
10. Đánh giá inventory coverage, confidence, false positive/negative và hạn chế với image `scratch`, distroless, binary tĩnh và file vendored.
11. Liên kết inventory với quét CVE, license, provenance, base-image updates, release gate, runtime drift và incident response.
12. Thực hành kiểm tra thành phần mà không cài package trên production hoặc dùng container đặc quyền.

Đây là một bài trong module **DEVSECOPS_CONTAINER_SECURITY**, nối thiết kế image và Dockerfile an toàn với vulnerability scanning, SBOM, registry, secrets, Kubernetes Pod policies, runtime monitoring và ứng phó sự cố. **Inventory tốt là tiền đề cho quyết định rủi ro có chứng cứ, không phải giấy chứng nhận image không có lỗ hổng.**

## 2. Kiểm kê “thành phần” chính xác là kiểm kê cái gì?

### 2.1. Phân loại theo nguồn gốc và vai trò

| Nhóm | Ví dụ | Thường xuất hiện ở đâu? | Bằng chứng phù hợp |
|---|---|---|---|
| **OS package** | `libssl3`, `ca-certificates`, `zlib`, `musl` | Rootfs từ distro hoặc package install | dpkg/rpm/apk database, SBOM OS catalog |
| **Language package** | `express`, `requests`, `spring-core`, `lodash` | `node_modules`, site-packages, JARs | Lockfile + installed metadata + SBOM |
| **Runtime** | Node.js, CPython, JVM, .NET runtime | Base image hoặc file runtime tự chép | Image filesystem, version output, package info |
| **Native/shared library** | `libc.so.6`, `libz.so.1`, `libpq.so` | `/lib`, `/usr/lib`, app vendor directory | ELF metadata, linker, package ownership |
| **Vendored library** | Thư viện copy thành source hoặc binary | Source tree, `/app/vendor`, fat JAR | Source analysis/SBOM, build provenance |
| **Statically linked dependency** | Go modules/C static libs embedded | Bên trong một executable | Build info, static/binary analysis, source/build SBOM |
| **Build-only tool** | GCC, make, Go compiler | Builder stage/CI | Build-stage inventory hoặc provenance |
| **Runtime configuration** | CA bundle, timezone data, NSS files | Final filesystem | Image file inventory, OS package ownership |
| **Container metadata** | Base digest, OCI labels, architecture | Manifest/index/config | Registry/OCI inspect |

**Điểm quan trọng:** thành phần có tên/version trên source lockfile chưa chắc còn nằm trong **final runtime image**. Ngược lại, image có thể chứa OS packages hoặc binary được tải qua `RUN` mà source manifest không hề liệt kê.

### 2.2. Direct và transitive dependencies

Một ứng dụng Node khai báo:

```text
app
 ├── express (direct)
 │    └── router, body parser và các packages khác (transitive)
 └── database-client (direct)
      └── TLS/native libs (có thể transitive hoặc OS-level)
```

*Direct dependency* do dự án khai báo trực tiếp. *Transitive dependency* được kéo vào từ dependency khác. Khi quét CVE, một gói transitive vẫn có thể chịu ảnh hưởng thực tế, dù developer không thêm nó vào `package.json` bằng tay.

### 2.3. Declared, resolved, installed, bundled, executed

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| **Declared** | Dependency được yêu cầu trong manifest | `"express": "^4.x"` |
| **Resolved** | Version/locator cụ thể đã được lock/resolver chọn | `package-lock.json`, `poetry.lock` |
| **Installed** | Package thực tế có trong filesystem/build environment | `node_modules`, distro package DB |
| **Bundled** | Code/binary được đóng gói vào output, có thể không còn metadata package riêng | Webpack bundle, fat JAR, static binary |
| **Loaded/executed** | Thành phần thực được load/use bởi process ở runtime | Shared library, plugin, endpoint-specific module |

Một inventory theo lockfile có thể **thừa** build/dev packages so với runtime, còn một inventory chỉ đọc package DB có thể **thiếu** code được bundle hoặc copy thủ công. Không có một phép đo đơn giản nào luôn bao phủ đầy đủ cả năm trạng thái.

## 3. Tại sao việc này quan trọng với security và vận hành?

### 3.1. Không biết thành phần thì khó xử lý CVE

Giả sử một CVE mới xuất hiện ở thư viện `libfoo`. Nếu team chỉ biết image tag `:prod`, họ không thể trả lời nhanh:

- Image nào có `libfoo`?
- Version và distro release nào?
- Chứa shared library file hay chỉ một bản build static?
- Dịch vụ/namespace/tenant nào đang chạy artifact đó?
- Nó có ở AMD64, ARM64 hay cả hai?
- Có bản vá vendor backport không?
- Những workload nào cần rollout?
- SBOM/scan được tạo lúc nào và từ **digest nào**?

Inventory theo artifact identity giúp liên kết từng phần của câu hỏi, giảm thời gian tìm kiếm và tránh xử lý sai phạm vi.

### 3.2. Kiểm kê còn phục vụ những mục tiêu khác

- **Supply-chain provenance:** biết các nguồn phần mềm được đưa vào image.
- **License/compliance:** phát hiện license nghĩa vụ tương ứng với thành phần đã phân phối.
- **Image minimization:** phát hiện package manager/compiler/debug tools không cần trong final runtime.
- **Patch planning:** đối chiếu các phiên bản cần rebuild và cập nhật base image.
- **Incident response:** truy vết thư viện/binary đáng ngờ đã có trong artifact nào.
- **Inventory drift:** phát hiện image đang chạy không phải image đã scan/approve.
- **Platform consistency:** đảm bảo image index có SBOM/scan đủ các child architectures.
- **Dependency ownership:** team nào quản lý base, runtime, transitive package hoặc vendored binary.

### 3.3. Ví dụ luồng truy vết

```mermaid
flowchart LR
    SOURCE["Source + lockfiles"] --> BUILD["Builder + base images"]
    BUILD --> OCI["Final OCI image digest"]
    OCI --> OS["OS packages"]
    OCI --> APP["Application libraries"]
    OCI --> BIN["Native/static/vendored binaries"]
    OS --> SBOM["SBOM theo digest/platform"]
    APP --> SBOM
    BIN --> SBOM
    SBOM --> CVE["CVE / license / policy matching"]
    OCI --> DEP["Deploy/Pod runtime image identity"]
    CVE --> DEC["Risk triage và update plan"]
    DEP --> DEC
```

Dòng chính: **inventory phải gắn với final artifact được triển khai**, không chỉ với tên repository hay commit source.

## 4. Phạm vi inventory: đừng hỏi “đã scan image chưa?” quá sớm

### 4.1. Định nghĩa artifact scope

Trước khi chạy công cụ, ghi rõ:

```text
Service / owner:
Source commit / build job:
Registry + repository:
Tag được dùng để tra cứu:
Top-level OCI manifest/index digest:
Runtime platform (os/arch/variant):
Child manifest digest nếu là multi-platform:
Base image digest:
Final image config ID:
Deployment environment + namespace:
Tool version + observation time UTC:
Inventory source: registry image / local image / source / filesystem:
```

Nếu không có digest và platform, inventory có nguy cơ bị gắn nhầm sang một image khác khi tag di chuyển.

### 4.2. Bốn tập thành phần cần phân biệt

1. **Builder-stage dependencies:** compiler, package managers, SDK; có thể không nằm trong final image nhưng ảnh hưởng build supply chain.
2. **Final-runtime dependencies:** OS packages, shared libraries, runtime, app binaries thực được ship.
3. **Source dependency graph:** manifest/lockfile; phục vụ tái tạo build và giải thích transitive dependencies.
4. **Runtime-loaded/observed components:** những gì thực sự được process load, plugin tải động hoặc gắn qua volume.

Một inventory “chỉ final image” phù hợp cho nhiều quyết định container vulnerability assessment, nhưng **không đủ** nếu mục tiêu là điều tra sự cố build toolchain hoặc dependency poisoning trong builder.

### 4.3. Mẫu scope và coverage

| Nguồn | Có trong scope? | Tại sao |
|---|---|---|
| OCI final image rootfs | Có | Artifact chạy production |
| Top-level index + mỗi runnable child | Có nếu multi-platform | Platform-specific packages |
| `npm`/`pip`/`Maven` lockfile | Có | Dependency provenance và graph |
| OS package database trong final rootfs | Có nếu tồn tại | Distro package inventory |
| Builder stage | Theo risk policy | Toolchain/build dependencies |
| K8s Secret volumes | Không như software packages | Sensitive runtime data, không đưa values vào SBOM |
| External volumes/plugins tải động | Phải ghi riêng nếu liên quan | Có thể thay đổi runtime inventory |
| Host kernel/container runtime | Inventory khác | Image không chứa host kernel |
| Cluster CNI/CSI/device plugin | Inventory hạ tầng | Có thể ảnh hưởng workload, nhưng không phải OS package trong image |

### 4.4. Khi nào nên đánh dấu UNKNOWN?

- Không lấy được image digest.
- Scanner không hỗ trợ architecture/package format.
- Image thiếu package metadata nhưng vẫn có binaries.
- Phần mềm được bundler đưa vào output mà không có component metadata.
- Tool chỉ kiểm tra một platform của index.
- Package được tải động ở startup không có trong image.
- Registry inaccessible, SBOM bị lỗi schema hoặc không đủ provenance.

**UNKNOWN là trạng thái thiếu chứng cứ, không phải PASS.** Nếu không thể xác định coverage, release gate phải có quy tắc manual review/exception minh bạch.

## 5. OCI image và các lớp filesystem: thành phần đi vào artifact thế nào?

### 5.1. Từ image reference đến content

```mermaid
flowchart TD
    T["repository:tag"] --> I["OCI image index hoặc direct manifest"]
    I -->|"linux/amd64"| M1["Image manifest amd64"]
    I -->|"linux/arm64"| M2["Image manifest arm64"]
    M1 --> C1["Config: OS, arch, env, history, rootfs DiffIDs"]
    M1 --> L1["Layer blobs: rootfs/packages/app files"]
    M2 --> C2["Config ARM64"]
    M2 --> L2["Layers ARM64"]
    L1 --> F["Merged final filesystem"]
    F --> D["dpkg / rpm / apk databases"]
    F --> A["node_modules, site-packages, JARs, binaries"]
```

OCI manifest descriptors định danh config/layers bằng digest. **Image index digest** là hash của index object, khác **child manifest digest**; Docker image ID thường gắn với image config. Một top-level digest có thể tham chiếu các child images có thành phần khác nhau.

### 5.2. Layer xóa file không đồng nghĩa xóa bytes layer cũ

Ví dụ Dockerfile:

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y gcc
RUN apt-get purge -y gcc
```

Layer sau có thể làm merged filesystem không còn package GCC, nhưng bytes từ layer trước có thể vẫn tồn tại trong image archive. Nếu mục tiêu là giảm final image size và không ship compiler, thiết kế **multi-stage** đúng cách thay vì cài rồi xóa ở layer tiếp theo.

Inventory từ merged filesystem phản ánh **trạng thái final rootfs**; layer-aware scan/historical review có thể phát hiện các file từng có trong layers. Cần ghi rõ phương pháp để tránh so sánh sai.

### 5.3. OCI image config còn là bằng chứng khác

Ngoài packages, nên ghi:

- OS/architecture và child manifest reference.
- Default `USER`, `ENTRYPOINT`, `CMD` và `WORKDIR`.
- `ENV`, labels, creation info (không in credentials trong report).
- Base/provenance labels khi có.
- Entrypoint binaries hoặc symlinks có mặt trong runtime.
- Đường mount/volumes nếu có.

Không coi một trường metadata như `org.opencontainers.image.source` là bằng chứng provenance đã xác minh; bất cứ người có quyền build image có thể đặt label.

## 6. Nhận diện họ hệ điều hành trước khi dùng package manager

### 6.1. Đọc `/etc/os-release`

Trên máy hoặc container lab có file:

```bash
cat /etc/os-release
```

Thường có các trường:

```text
ID=debian
VERSION_ID="12"
PRETTY_NAME="Debian GNU/Linux 12 (bookworm)"
```

Đây là **đầu ra minh họa**, không mặc định mọi child image có Debian 12. Trường `ID`, `ID_LIKE`, `VERSION_ID` giúp nhận diện distro; với distroless/`scratch` có thể thiếu hoặc tối giản.

### 6.2. Không suy diễn package manager chỉ từ tên tag

| Distro/rootfs | Package manager/database thường gặp | Ghi chú |
|---|---|---|
| Debian/Ubuntu | `dpkg` database, APT frontend | dpkg packages có package architecture/epoch/revision |
| RHEL/Fedora/Rocky/UBI | RPM database, `rpm`/dnf/yum | RPM Name-Epoch-Version-Release-Arch |
| Alpine Linux | APK installed DB, `apk` | musl thường là libc, tên arch khác OCI |
| Distroless | Có thể có metadata package hoặc không | Không có shell/pkg manager không chứng minh thiếu packages |
| `scratch` | Không có distro package manager mặc định | Ứng dụng được copy vào vẫn có native/static dependencies |
| Windows container image | Windows packages/components theo hệ sinh thái riêng | Lệnh Linux không áp dụng; host compatibility quan trọng |

Không nên chạy `apt` trong Alpine hoặc `apk` trong UBI vì command có thể không tồn tại. Một image dùng base Debian nhưng xóa package database gây mất inventory ở tầng distro; cần kết hợp builder/provenance/binary analysis.

### 6.3. Package database không phải filesystem đầy đủ

Database có thể cho biết gói nào được cài bởi package manager, nhưng:

- Binary `curl` copy trực tiếp vào `/usr/local/bin` có thể không được quản lý bởi dpkg/rpm/apk.
- File `.so` vendor riêng nằm ngoài package manager.
- Một package database bị xóa hoặc bị thay đổi có thể không phản ánh rootfs thật.
- Một gói có metadata cài đặt nhưng một số file bị xóa/ghi đè.
- Container base image có thể dùng image build pipeline không dựa trên distro package manager.

**Cần kết hợp inventory OS package database với file/native/ứng dụng inventory.**

## 7. Debian và Ubuntu: đọc package database bằng `dpkg-query`

### 7.1. Những lệnh chỉ đọc

Khi đang ở container hoặc host **lab** Debian/Ubuntu:

```bash
cat /etc/os-release
dpkg-query --version
dpkg-query -W
dpkg -l
```

Để trích thông tin hẹp và có thể xử lý tự động:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Architecture}\n'
```

Đoạn trên minh họa cột **binary package name, Debian version và architecture**. `dpkg-query` đọc installed package database; không quét binary/vendor file ngoài dpkg.

### 7.2. Version Debian và package identity

Một phiên bản gói có thể được biểu diễn dạng:

```text
[epoch:]upstream_version[-debian_revision]
```

Ví dụ mô hình:

```text
1:3.0.2-1~deb12u5
```

Các trường cần diễn giải:

- **Epoch** có thể ảnh hưởng thứ tự so sánh phiên bản.
- **Upstream version** không nhất thiết là phiên bản toàn bộ binary patch level.
- **Debian revision** phản ánh cách distro đóng gói/backport.
- **Architecture** là binary package architecture, ví dụ `amd64` hoặc `arm64`.
- Tên **source package** có thể khác tên **binary package**.

Không kết luận “package vẫn ở upstream version cũ thì chắc chưa vá CVE”. Debian/Ubuntu thường backport security fixes; cần đối chiếu vendor advisory và package revision.

### 7.3. Package ownership của file

Nếu có package database/CLI ở image lab:

```bash
dpkg -S /usr/lib/x86_64-linux-gnu/libz.so.1
```

Đây là đường dẫn **minh họa AMD64**; có thể không tồn tại hoặc thuộc package khác trên distro/arch thực. Kiểm tra file trước khi chạy, và nhớ đường dẫn thư viện phụ thuộc multiarch tuple.

Đọc metadata:

```bash
dpkg-query -s zlib1g
```

Nếu package chưa cài hoặc tên khác, command lỗi hợp lệ. Trên distroless final image có thể không có `dpkg-query` executable, nhưng database còn được lưu và công cụ ngoài container có thể phân tích nó.

### 7.4. Apt list khác runtime inventory thế nào?

`apt list --installed` đọc thông tin package cài đặt nhưng phụ thuộc APT metadata/CLI availability. **APT package lists** từ `/var/lib/apt/lists` là index repository để resolve packages; nó **không tương đương** database chính xác về gói đã cài. Dọn APT cache/lists để giảm size không tự làm mất dpkg database.

**Evidence tốt:** package name/version/architecture, distro ID/version, source package nếu xác định được và image digest/platform.

## 8. Hệ RPM: RHEL/Fedora/UBI/SUSE và NEVRA

### 8.1. Những lệnh đọc RPM database

Trong môi trường RPM-based được phép:

```bash
cat /etc/os-release
rpm --version
rpm -qa
rpm -qa --qf '%{NAME}\t%{EPOCH}:%{VERSION}-%{RELEASE}\t%{ARCH}\n'
```

Một số package có Epoch không được đặt; output có thể hiển thị giá trị đặc biệt như `(none)` tùy RPM version/format. Phải normalize theo semantics của RPM, không nối chuỗi vô điều kiện rồi đánh giá version sai.

### 8.2. NEVRA là gì?

**N**ame, **E**poch, **V**ersion, **R**elease, **A**rchitecture là cách định danh package quan trọng:

```text
name-epoch:version-release.arch
```

Ví dụ minh họa:

```text
openssl-libs-1:3.0.7-30.el9.x86_64
```

Không dùng một ví dụ version để suy package hiện tại của distro. RPM release suffix thường mang distro/vendor patch status; CVE matching cần đúng distribution and advisory feed.

### 8.3. Tìm gói sở hữu một file

```bash
rpm -qf /usr/lib64/libz.so.1
rpm -qi zlib
```

Các đường dẫn/tên chỉ minh họa; với ARM64, SUSE hay distro khác, chúng có thể khác. `rpm -qf` chỉ biết ownership từ database; nếu file được copy trực tiếp hoặc database bị loại khỏi image, kết quả có thể là “not owned”.

### 8.4. RPM image khác source package manifest

- RPM database mô tả binary packages được cài, không toàn bộ source dependencies.
- Package build lại bởi vendor có release khác upstream.
- Một binary C/C++ có thể link tới thư viện không nằm trong `rpm -qa` nếu được vendored.
- Một `RUN dnf install` trong builder stage chưa chắc tương ứng final runtime.
- Base image UBI tối giản có thể không có `rpm` CLI dù filesystem vẫn chứa RPM metadata.

**Không cài `rpm` vào final production image chỉ để inventory**; ưu tiên scanner trên image layers từ bên ngoài.

## 9. Alpine Linux: đọc APK package database

### 9.1. Câu lệnh read-only

Trên Alpine Linux **lab**:

```sh
cat /etc/os-release
apk --version
apk info
apk info -vv
```

`apk info` cho biết packages; `apk info -vv` thường kèm version cho installed packages. Để phân tích dữ liệu gốc, Alpine lưu installed package metadata trong:

```text
/lib/apk/db/installed
```

Một image không còn `apk` CLI vẫn có thể giữ database và được scanner phân tích. Ngược lại, nếu file bị xóa, phải dùng cách inventory khác.

### 9.2. Musl khác glibc

Alpine thường dùng **musl libc**, trong khi nhiều base Debian/RHEL dùng **glibc**. Điều này ảnh hưởng:

- Binary dynamic linkage và loader.
- Python wheels `musllinux` vs `manylinux`.
- Native Node addons/compiled libraries.
- Package names và vendor advisory matching.
- Compatibility khi copy binary từ builder Debian sang Alpine final image.

Hai images đều `linux/amd64` không có nghĩa mọi binary được copy sang đều chạy. Inventory nên lưu distro/libc family, architecture và native dependencies, không chỉ tên `libssl`.

### 9.3. APK architecture names

| OCI/runtime platform | Tên APK thường thấy | Ghi chú |
|---|---|---|
| `linux/amd64` | `x86_64` | Tên CPU khác `amd64` |
| `linux/arm64` | `aarch64` | 64-bit ARM |
| `linux/arm/v7` | `armv7` | ARM 32-bit variant |
| `linux/386` | `x86` | Tùy distro/repository support |

Dùng bảng ánh xạ có kiểm chứng thay vì so string architecture một cách máy móc.

### 9.4. Những thứ APK không tự nhìn thấy

Một Dockerfile có:

```dockerfile
FROM alpine:3.21
COPY --from=builder /out/server /usr/local/bin/server
```

...có thể copy executable Go chứa nhiều libraries được link tĩnh. `apk info` có thể chỉ hiện vài OS packages, nhưng **không thể kết luận ứng dụng không có dependency**.

## 10. Distroless, `scratch` và những image không có package database

### 10.1. “Không có package manager” khác “không có packages”

Các image tối giản có thể thiếu:

- `/bin/sh`, `bash`, `apt`, `apk`, `rpm`.
- Package metadata như dpkg status hoặc RPM DB.
- Tools `ldd`, `readelf`, `file` để chẩn đoán.
- Filesystem paths quen thuộc của distro đầy đủ.

Nhưng chúng vẫn có thể chứa:

- Runtime binary/JVM/Node/CPython.
- CA certificates, libc, timezone data.
- Application binary chứa static dependencies.
- Native shared libraries copy từ builder.
- Vendored JAR/wheels/npm bundles.
- Custom binaries không có metadata package.

**Không chạy `docker run image sh -c '...'` với distroless/`scratch`** rồi kết luận image hỏng vì thiếu shell. Inventory phải được thực hiện **ngoài image hoặc từ build provenance**.

### 10.2. Cách kết hợp bằng chứng

| Kỹ thuật | Phát hiện tốt | Giới hạn |
|---|---|---|
| Registry/image scanner đọc filesystem | File/package metadata còn tồn tại | Metadata bị loại, binary khó nhận diện |
| Build-stage inventory | Toolchain và declared dependencies | Không luôn cho biết cái gì đi vào final image |
| Binary/ELF analysis | Linked libraries, architecture, file signatures | Không tự khôi phục mọi source library/version |
| Language build info | Go modules, .NET/JAR metadata tùy artifact | Compiler có thể strip/obfuscate metadata |
| Dependency lockfiles | Version resolution của source | Chưa chắc mọi dependency nằm trong final output |
| File/digest inventory | Tệp nào có trong image và checksum | Không luôn biết package origin/version |
| Provenance/attestation | Builder identity, source/input declarations | Phải verify trusted signer và subject |

**Mục tiêu là tăng confidence** bằng nhiều nguồn, đồng thời đánh dấu phần thiếu thành `UNKNOWN` thay vì tuyên bố “zero OS packages” nếu chỉ là “không tìm thấy database”.

### 10.3. Một ca dễ gây hiểu nhầm

Một `scratch` image chỉ có một executable Go `/app/server`. Tool đọc dpkg/rpm/apk báo “0 packages”. Kết luận đúng:

> Không tìm thấy installed OS package database; cần đọc Go build information và source/build SBOM để xác định modules và native libraries đã link vào executable.

Kết luận sai:

> Image không có package nào, vì vậy không có dependency và không thể có CVE.

## 11. Native shared libraries và ABI: tên file không phải toàn bộ danh tính

### 11.1. Các loại linkage

| Kiểu | Ví dụ | Vấn đề inventory |
|---|---|---|
| Dynamic linking | `libssl.so`, `libc.so` | Dò file thực và package ownership |
| Static linking | Go/C binary với .a libraries | Code library có thể nằm trong executable, thiếu file/package riêng |
| Runtime dynamic load | `dlopen` plugins, JNI, Python extension | Không phải mọi dependency xuất hiện trong `NEEDED` của main binary |
| Interpreted/library bundle | Python wheel, Node package, JAR | Đọc language metadata/lockfiles |
| Native addon | `*.node`, `*.so` | Architecture/ABI phải phù hợp runtime |
| Executable từ curl/untar | Copy trực tiếp vào `/usr/local/bin` | Không nằm trong OS package database |

### 11.2. Công cụ đọc binary trên host kiểm thử

Trên Linux lab có executable và tools:

```bash
file /usr/local/bin/server
readelf -h /usr/local/bin/server
readelf -d /usr/local/bin/server
```

Các lệnh chỉ đọc files. Nếu binary là Go static hoặc thiếu dynamic section, `readelf -d` có thể báo không có dynamic section; đó không có nghĩa binary không chứa bên thứ ba.

`ldd` có thể hữu ích trong một số môi trường, nhưng đối với **untrusted executable**, hạn chế chạy các công cụ có thể thực thi hoặc nạp code của file; ưu tiên `readelf`/`objdump` trên môi trường phân tích an toàn. Không chạy `ldd` trên binary không tin cậy theo cách có thể gây thực thi không mong muốn.

### 11.3. SONAME và package version

Một file tên `libcrypto.so.3` thường chỉ giúp xác định ABI/SONAME, **không đủ** để kết luận package vendor version chính xác hoặc patch status. Có thể có:

- Symlink tới file version thực.
- Vendor backports với version string khác.
- Library do app copy từ builder, khác OS package.
- Nhiều versions trong `/app/lib` và `/usr/lib`.
- Dynamic loader chọn library path khác qua `RPATH`, `RUNPATH` hoặc environment.

**Để quét CVE chính xác**, cần kết hợp actual file hash, package owner/distro release, library build metadata và runtime load path nếu liên quan.

## 12. Node.js: `package.json`, lockfile, `node_modules` và bundle

### 12.1. Những nguồn thông tin khác nhau

Ứng dụng Node thường có:

- `package.json`: direct dependencies, devDependencies, optional/peer dependencies và scripts.
- `package-lock.json` hoặc `npm-shrinkwrap.json`: resolved package graph theo npm.
- `yarn.lock` / `pnpm-lock.yaml`: lock data theo package manager tương ứng.
- `node_modules`: packages thực được cài vào môi trường đó, gồm nested/hoisted/symlink modules tùy package manager.
- Build output `dist`/`build`: có thể được bundle/minify, khiến package metadata riêng biến mất.
- Native modules `*.node`: binary theo OS/architecture/Node ABI.

Không mặc định `package-lock.json` thể hiện chính xác final image nếu Dockerfile cài `npm ci --omit=dev`, dùng bundler hoặc copy artifacts từ stage khác.

### 12.2. Lệnh đọc trong project lab có npm

```bash
node --version
npm --version
npm ls --all --json
```

`npm ls` khảo sát dependency tree theo npm và local install; có thể báo lỗi khi package thiếu, peer conflicts hoặc optional package không được cài. **Không coi exit code khác 0 là bằng chứng image chứa malware**; phải đọc report và trạng thái actual install.

Với npm lockfile:

```bash
# Lệnh hiển thị file từ workspace lab, không phải scan production.
head -n 30 package-lock.json
```

Không khuyến nghị in lockfile private vào báo cáo công khai; nó có thể chứa tên private packages hoặc internal URLs.

### 12.3. Phân biệt build và production dependencies

Ví dụ Dockerfile:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
COPY --from=build /src/dist ./dist
COPY --from=build /src/package.json ./
CMD ["node", "dist/server.js"]
```

Đây là **phác thảo**, không bảo đảm chạy được nếu app cần runtime `node_modules` ngoài bundle. Inventory từ `package-lock.json` là một nguồn, nhưng **final image** có thể chỉ chứa bundled JS. Nếu bundle vẫn chứa code từ thư viện có CVE, một scanner chỉ dựa vào `node_modules` có thể **bỏ sót dependency**.

### 12.4. Native Node addons

Một package có thể tải prebuilt binary từ registry/CDN hoặc build `node-gyp` tại build. Binary AMD64 không tương thích mặc định ARM64, và image theo hai platforms có thể nhận native packages khác nhau.

Kiểm kê phải ghi:

- Package name/version và dependency graph.
- Binary/native addon file và architecture.
- NPM registry source/lock integrity khi có.
- Final runtime image digest/platform.
- Bundler and build pipeline version khi code được đóng gói.
- License/known CVEs và provenance phù hợp.

## 13. Python: `pip`, `dist-info`, wheels và environment

### 13.1. Những nơi dependency xuất hiện

Ứng dụng Python thường có:

- `requirements.txt`, `constraints.txt` hoặc `pyproject.toml`.
- `poetry.lock`, `uv.lock` hoặc lockfile khác tùy toolchain.
- Cấu trúc `site-packages` chứa `*.dist-info` metadata.
- Virtual environments hoặc system Python cùng tồn tại trong một image.
- Native extensions `*.so` trong wheels cho Linux architectures.
- Thư viện dùng `ctypes`/`cffi` được load từ OS packages hoặc files vendor.

Lệnh `pip freeze` không thay thế inventory final image. Nó phản ánh environment của interpreter đang chạy `pip`; nếu image có hai Python installations hoặc `venv`, kết quả có thể khác đáng kể.

### 13.2. Lệnh inventory trong environment được phép

```bash
python --version
python -m pip --version
python -m pip list --format=json
python -m pip freeze
```

Với các phiên bản pip hỗ trợ:

```bash
python -m pip inspect
```

`pip inspect` có thể xuất metadata đã cài và direct_url data; kiểm tra version/schema theo pip thực tế. Các lệnh chủ yếu đọc environment nhưng không chạy tùy tiện từ image chưa tin cậy trên host nhạy cảm.

### 13.3. Distribution name khác import name

Ví dụ một Python distribution cài qua pip có tên khác module được `import`. Việc tìm chữ `import requests` trong source có thể cho biết usage ở một file, nhưng:

- Không liệt kê tất cả transitive dependencies.
- Không thấy imports dynamic/plugins.
- Không cho biết exact installed version.
- Có thể thiếu dependencies chỉ dùng ở optional code path.
- Không phân biệt package OS có cùng tên.

**Ưu tiên metadata installed distributions + lockfile + binary filesystem inventory.** Source import analysis chỉ là tín hiệu bổ sung.

### 13.4. Wheels và native dependencies

Wheels có platform/ABI tags; ví dụ `manylinux` và `musllinux` có mục tiêu compatibility khác nhau. Nếu ARM64 không có wheel phù hợp, pip có thể build package từ source, kéo compiler/toolchain và native libs không tồn tại ở AMD64 build.

Một package Python có thể mang:

- Binary wheel khác bytes theo platform.
- Shared library được vendored trong wheel.
- Dependencies chỉ áp dụng khi `sys_platform` hoặc `platform_machine` khớp.
- Version selection dựa trên Python interpreter version.
- License/CVE profile khác giữa builds.

Một SBOM của Python source environment trên developer laptop **không tự bao phủ final ARM64 image**.

## 14. Java/JVM: Maven, Gradle, JAR, WAR và native code

### 14.1. Dependency graph trước đóng gói

Maven có thể hiển thị graph theo declared/resolved scopes:

```bash
# Chỉ chạy với project tin cậy và cache/registry được phép.
mvn dependency:tree
```

Gradle có thể hiển thị cấu hình runtime:

```bash
# Chỉ chạy trong project Gradle đã review; có thể thực thi build scripts/plugins.
./gradlew dependencies --configuration runtimeClasspath
```

**Cảnh báo:** Maven/Gradle commands có thể thực thi plugin/build logic hoặc tải artifacts từ network. Không chạy repository không tin cậy ngoài môi trường sandbox/CI cô lập. Những command này là bằng chứng **dependency resolution** của build/project, không mặc định là inventory của final runtime container.

### 14.2. Fat JAR và Spring Boot

Một `app.jar` kiểu Spring Boot có thể chứa:

```text
BOOT-INF/
  classes/
  lib/
    spring-core-*.jar
    jackson-databind-*.jar
    ...
```

Nếu môi trường có JDK tools:

```bash
jar tf app.jar
```

Lệnh này đọc archive được phép trên lab. Nhưng một shaded/repackaged JAR có thể gộp classes và đổi tên packages, khiến tên/vị trí JAR ban đầu không còn. Có thể cần SBOM từ build system, archive/JAR metadata analysis hoặc bytecode/class fingerprinting để tăng coverage.

### 14.3. Runtime còn là một dependency

Final Java container có thể chứa:

- JVM/JRE runtime và OS packages.
- JARs của ứng dụng.
- JNI/native libraries hoặc APM agents.
- CA certificates/crypto providers.
- Native library được tải theo architecture.

Ngay cả khi Java bytecode portable, native JRE và JNI không giống bytes giữa AMD64 và ARM64. SBOM của source Maven project chưa bao phủ **JRE base image**.

### 14.4. Scope Maven/Gradle phải được ghi rõ

Các scope/configurations như compile, runtime, test, provided, optional có ý nghĩa khác nhau. Khi lập inventory:

1. Chọn đúng artifact `jar/war` đã ship.
2. Đọc dependencies được bundle nếu có.
3. Đọc runtime classpath nếu deploy ở dạng exploded files.
4. Phân biệt test-only libraries.
5. Kết hợp JRE/OS package inventory.
6. Gắn bằng chứng tới image digest/platform.

## 15. Go: module graph và dependencies được nhúng trong binary

### 15.1. `go.mod`/`go.sum` không phải installed package DB

`go.mod` khai báo module requirements và Go toolchain settings; `go.sum` lưu checksums cho một tập module content đã được tải/xác minh. Nó không nói rằng **mọi module xuất hiện trong file** đều được link vào executable cuối cùng.

### 15.2. Thông tin build đã nhúng

Với executable Go đã được nhận diện và trên môi trường có Go toolchain:

```bash
go version -m /path/to/server
```

Kết quả có thể cho biết main module, dependency module versions và build settings nếu build info có sẵn/được giữ. Với binary bị strip/obfuscate, build setting đặc biệt hoặc file không phải Go executable, coverage có thể thiếu.

### 15.3. `go list` từ source là một bằng chứng khác

```bash
# Chỉ trong source repository/workspace tin cậy:
go list -m all
```

Lệnh có thể cần module download theo môi trường/cache và có thể không phản ánh chính xác binary đã phát hành nếu compile args, replacements, vendor mode, build tags hoặc commit khác. Không chạy mã build không đáng tin trên host production chỉ vì muốn inventory.

### 15.4. Static linking và CVE

Ứng dụng Go `CGO_ENABLED=0` thường có thể tạo executable ít phụ thuộc dynamic libs ngoài OS runtime. Một scanner dựa trên dpkg/apk DB có thể chỉ thấy base package, nhưng Go modules vẫn nằm trong binary.

Để đánh giá:

- Đọc Go build info nếu có.
- Gắn source commit và build provenance.
- Xác định module graph của **release build**, không chỉ checkout mới nhất.
- Scan binary/module SBOM bằng tool có hỗ trợ.
- Đánh giá CGO/native files riêng nếu `CGO_ENABLED=1`.
- Kiểm tra Go compiler/runtime version vì CVE có thể thuộc toolchain/runtime.

**Không gọi image “zero dependencies” chỉ vì package manager database báo rỗng.**

## 16. Rust/C/C++ và native toolchain

### 16.1. Rust và Cargo

Nguồn thông tin:

- `Cargo.toml` mô tả manifest.
- `Cargo.lock` cố định resolved dependencies theo workspace.
- `cargo metadata` cho biết graph/targets tùy options.
- Binary cuối có thể chứa thư viện link tĩnh/động.

Trên project lab có cache và Cargo:

```bash
cargo metadata --locked --offline --format-version 1
```

`--offline` hạn chế network resolution; nếu cache chưa đủ, lệnh có thể lỗi, **không nên bỏ offline trên builder không được phép egress chỉ để tạo report**. Cargo build scripts có thể chạy code khi build, nên cần sandbox nếu repo không đáng tin.

### 16.2. C/C++

Các thành phần có thể đến từ:

- System packages của distro.
- Conan/vcpkg/other package managers.
- Vendored source được biên dịch cùng app.
- Static libraries `.a`.
- Shared libraries `.so` với SONAME.
- Runtime-loaded plugins.
- Compiler runtime, libstdc++, libc, OpenSSL.

Không có một universal lockfile cho mọi dự án C/C++. Build provenance, package manager metadata, binary analysis và file hashes đóng vai trò đặc biệt quan trọng.

### 16.3. Đọc dependency ở cấp ELF

```bash
readelf -h /usr/local/bin/server
readelf -d /usr/local/bin/server
objdump -p /usr/local/bin/server
```

Nếu tools có sẵn trên host phân tích và binary là ELF phù hợp, `readelf -d`/`objdump -p` có thể liệt kê `NEEDED`/RPATH/RUNPATH. Điều này cho biết dependencies cấp loader cho binary, **không bao phủ** mọi `dlopen` plugin hoặc code static.

### 16.4. Vì sao compiler flags quan trọng?

Một thư viện có thể được build với `-march=native` hoặc target instruction set quá mới. Image vẫn được gắn `linux/amd64` nhưng có thể gây `illegal instruction` trên node x86-64 cũ hơn.

Inventory/security review nên lưu:

- Target architecture/ABI.
- Distro/libc version.
- Compiler/toolchain version và target flags nếu có.
- Native library files/owners.
- Build/source artifact metadata.
- Expected runtime node pool.

Chủ đề này liên quan trực tiếp **image multi-architecture**: cùng top-level index digest có thể chọn binary với dependencies khác nhau.

## 17. .NET, NuGet và những hệ sinh thái khác

### 17.1. .NET/NuGet

Ứng dụng .NET có thể có:

- `*.csproj` hoặc project reference graph.
- `packages.lock.json` khi lockfile được bật.
- `project.assets.json` chứa resolved restore state.
- NuGet package cache và installed assets.
- .NET runtime/ASP.NET runtime trong base image.
- Native runtime dependencies và published app artifacts.

Ví dụ trong project lab có .NET SDK tương thích:

```bash
dotnet --info
dotnet list package --include-transitive
```

Cú pháp CLI có thể đổi theo .NET SDK version (một số bản hỗ trợ cách gọi `dotnet package list`). Không chạy restore/build untrusted project trên host nhạy cảm; project files/targets có thể kích hoạt logic khi đánh giá.

### 17.2. PHP, Ruby và các ecosystem khác

- **PHP/Composer:** `composer.json`, `composer.lock`, `vendor`, PHP extensions/native libraries.
- **Ruby/Bundler:** `Gemfile`, `Gemfile.lock`, installed gems, native extensions.
- **R:** package libraries và dependency metadata theo renv hoặc tool tương ứng.
- **Python/JavaScript đóng gói serverless:** bundler/zip có thể chứa modules khác rootfs OCI.
- **Frontend SPA:** bundled assets vẫn có thể chứa OSS code, nhưng server runtime image không nhất thiết chứa source package metadata.

Phương pháp chung: **source graph + installed/bundled artifact + system/runtime dependencies + platform identity**.

### 17.3. Cảnh báo về quét “một thư mục”

Một image có thể chứa `/app`, `/usr/local/lib` và `/opt/vendor` với packages ở nhiều nơi. Scan mỗi `/app/node_modules` không bao phủ:

- Base OS libraries.
- Global npm/python packages.
- Java archives ở `/opt`.
- Plugins được tải sang directories khác.
- Binary static có Go modules.
- Shared library copy trực tiếp.
- Runtime packages.

Vì thế SBOM final-image scan nên có phạm vi **toàn image rootfs**, kết hợp source/build evidence theo nhu cầu.

## 18. Dependency graph: quan hệ quan trọng không kém tên gói

### 18.1. Liên hệ giữa thành phần

Một SBOM chi tiết có thể cần thể hiện:

```text
Application image digest I
  ├── contains: Node runtime N
  ├── contains: Debian packages A, B, C
  ├── contains: app bundle X
  └── generated-from: builder/source S
        └── depends-on: direct library D
              ├── depends-on: transitive E
              └── depends-on: transitive F
```

*Package list* đơn thuần giúp tìm kiếm, nhưng **dependency relationships** cho biết:

- Vì sao component được đưa vào.
- Component bị ảnh hưởng bởi direct/transitive path nào.
- Xóa direct dependency có thể loại transitive package nào.
- Một thư viện xuất hiện hai versions trong runtime có chủ ý hay do bloat.
- Build stage có đưa toolchain dependency vào final artifact không.

### 18.2. Direct và transitive không phải bảo mật cao/thấp

Một transitive package có lỗ hổng reachable từ ứng dụng có thể nguy hiểm hơn direct package không dùng tới. Không hạ ưu tiên chỉ vì nó “transitive”. Ngược lại, package có trong source lockfile nhưng không nằm trong final runtime image cần phân loại **source/build-only** để tránh remediation sai.

### 18.3. Duplicate components

Một image có thể chứa:

```text
/usr/lib/libfoo.so.1        (OS package)
/app/vendor/libfoo.so.1     (vendor copy)
/app/plugins/libfoo.so.2    (plugin)
```

Đừng gộp chúng thành một package name rồi bỏ qua version/path/source khác. Một scanner có thể nhận diện một package nhiều nơi; report nên giữ các **component instances/locations** khi cần để xử lý và xác định library thực được load.

### 18.4. Phân biệt installed và reachable

Inventory không chứng minh package có thể bị khai thác. Các câu hỏi tiếp theo gồm:

- Component nằm trong final image hay chỉ builder?
- Binary thực được process load không?
- Code vulnerable path có được gọi không?
- Endpoint/input có bị external untrusted actor điều khiển không?
- Runtime caps/LSM/namespace/network restrictions ra sao?
- Vendor backport fix đã có chưa?

**CVE triage** dùng inventory làm đầu vào nhưng cần exploitability/context; không tự gắn `CRITICAL` chỉ vì package tồn tại.

## 19. Package identity: PURL, CPE và phiên bản theo distro

### 19.1. Vì sao package name không đủ?

Tên `openssl` có thể xuất hiện trong:

- Debian OS package.
- RPM source/binary package.
- Alpine APK package.
- Rust crate cùng tên khác.
- Python/Node package trùng chuỗi tên nhưng khác hệ sinh thái.
- Vendor binary hoặc file source copy thủ công.

Nếu matching chỉ dựa trên string `openssl 3.0.x`, có thể gắn CVE sai distro/product hoặc bỏ sót bản vá backport.

### 19.2. PURL (Package URL)

**Package URL** định danh packages theo ecosystem, namespace, name, version và qualifiers/subpath khi phù hợp. Ví dụ dạng minh họa:

```text
pkg:npm/lodash@4.17.21
pkg:pypi/requests@2.32.3
pkg:maven/org.apache.commons/commons-lang3@3.14.0
pkg:golang/github.com/example/lib@v1.2.3
pkg:deb/debian/curl@7.88.1-10%2Bdeb12u7?arch=amd64&distro=debian-12
```

Các version ví dụ **không phải inventory của image thật**; định dạng/qualifier normalization phải theo PURL spec và tool đang dùng. Một số libraries chỉ có PURL nguồn, không có distro package identity riêng.

### 19.3. CPE (Common Platform Enumeration)

CPE thường được một số vulnerability databases dùng để gắn tên sản phẩm/vendor/version, nhưng mapping package → CPE có thể gây false positives nếu:

- Sản phẩm upstream khác distro binary package.
- Distro có bản vá backport.
- Package name trùng sản phẩm khác.
- OS release/version không được tính đến.
- Components vendored dùng mã nguồn patched/forked.

**Không coi CPE là tuyệt đối chính xác**, và không coi PURL tự giải quyết mọi matching issues. Xác nhận vendor advisory/package version release khi triage.

### 19.4. Distro identity và source package

Một record OS package tối thiểu nên có:

| Trường | Ví dụ giá trị | Mục đích |
|---|---|---|
| Ecosystem | `deb` / `rpm` / `apk` | Quy tắc version/matching |
| Distro | `debian` | Advisory source |
| Distro release | `12/bookworm` | Patch stream |
| Binary package name | `libssl3` | Gói đã cài |
| Source package | `openssl` nếu xác định được | Vendor advisory correlation |
| Version + epoch/release | Exact installed string | So đúng patch status |
| Architecture | `amd64` | Platform-specific package |
| Install path/owner | Dpkg file ownership nếu có | Evidence |
| PURL/CPE | Canonical identifier nếu tool xác định | Matching |
| Image child digest | `sha256:<digest>` | Artifact subject |

Chỉ ghi trường thực có evidence; không tự bịa source package khi package DB không cho biết.

### 19.5. Vendor backports

Hệ điều hành enterprise thường giữ upstream version số cũ nhưng đưa security patch vào package release riêng. Khi scanner báo CVE:

1. Xác nhận distro và release thực.
2. Ghi exact binary/source package version.
3. Đối chiếu vendor security advisory và fix status.
4. Kiểm tra scanner DB mapping và detection mode.
5. Ghi risk decision/exception nếu scan chưa cập nhật.
6. Re-scan artifact mới sau upgrade khi có fix.

Không sửa trực tiếp package version string trong SBOM để “xóa CVE”; SBOM phải phản ánh thực tế.

## 20. SBOM: cấu trúc bản kê thành phần cho artifact

### 20.1. SBOM không chỉ là danh sách tên packages

Một SBOM hữu ích có thể chứa:

- **Document metadata:** tool, version, timestamp, document identifier.
- **Subject:** image artifact/repository/digest/platform.
- **Components:** name, version, package type, PURL/CPE, supplier/publisher, hashes.
- **Relationships:** depends-on, contains, generated-from, package/file associations.
- **Evidence:** file locations, source references, confidence/analysis.
- **Licenses:** khi đã xác định, kèm method và obligations.
- **External references:** provenance, source repo, advisories.
- **Signatures/attestations:** nếu hệ thống phân phối/verify hỗ trợ.

Dữ liệu thực tế phụ thuộc chuẩn và tool. Không bắt buộc mọi trường được nhét vào một định dạng duy nhất nếu schema không có thuộc tính đó; có thể dùng relationships, extensions hoặc linked attestations hợp lệ.

### 20.2. SPDX và CycloneDX

| Đặc tính | SPDX | CycloneDX |
|---|---|---|
| Trọng tâm | Software package, licensing, provenance/relationships theo schema | Component/dependency inventory và BOM/assurance ecosystem |
| JSON/XML/tag-value... | Tùy phiên bản spec | JSON/XML, một số CBOR/Protocol Buffers tùy phiên bản |
| Relationships | Có | Có |
| PURL/CPE/hash fields | Có các cách biểu diễn hợp lệ | Có các cách biểu diễn hợp lệ |
| License handling | Hỗ trợ license expressions/identifiers | Hỗ trợ license metadata |
| Dùng để gắn image digest | Qua metadata/refs/attestations theo tool | Qua metadata/refs/attestations theo tool |

Chọn version spec do các hệ thống trong pipeline hỗ trợ; schema validation phải theo **đúng version**, không chỉ vì file có tên `sbom.json` mà coi là hợp lệ.

### 20.3. SBOM subject phải đúng đối tượng

Ví dụ:

```text
Release:
  registry.example.invalid/team/api@sha256:<INDEX_DIGEST>

Runtime children:
  linux/amd64 -> sha256:<AMD64_MANIFEST_DIGEST>
  linux/arm64 -> sha256:<ARM64_MANIFEST_DIGEST>

SBOM outputs:
  sbom-amd64.json -> subject AMD64_MANIFEST_DIGEST
  sbom-arm64.json -> subject ARM64_MANIFEST_DIGEST
  optional aggregate -> linked to INDEX_DIGEST
```

Đây là placeholders, không dùng làm image reference runnable. Nếu scanner chỉ lấy local AMD64 image, SBOM đó **không tự bao phủ ARM64**.

### 20.4. SBOM khác vulnerability report

- SBOM là bản kê thành phần và quan hệ, có thể tạo trước khi CVE được công bố.
- Vulnerability report là một lần đối chiếu inventory với advisory database/tool rules tại thời điểm nhất định.
- Một SBOM có thể được re-scan nhiều lần khi CVE DB đổi, **không nhất thiết rebuild ngay chỉ để biết CVE mới**.
- Remediation cần rebuild/patch image nếu package thực sự cần thay; scan lại không làm image an toàn hơn.
- Chữ ký/provenance xác nhận artifact/publisher/CI identity theo trust policy; **không thay** component inventory hoặc CVE triage.

## 21. Dùng Syft để thu thập inventory image

### 21.1. Vai trò của Syft

**Syft** là công cụ catalog packages và sinh SBOM cho các nguồn được hỗ trợ, bao gồm container images, filesystem directories và archives. Nó có thể nhận diện OS packages và application packages từ nhiều ecosystem bằng cách đọc filesystem, package metadata và một số binary formats.

Hành vi/capability phụ thuộc version, analyzer configuration và cách cung cấp artifact. Không mặc định Syft luôn tìm được mọi vendored/static dependency.

### 21.2. Những lệnh minh họa trong lab

Với image lab hoặc image công khai được phép quét:

```bash
syft version
syft alpine:3.21
syft alpine:3.21 -o syft-json
syft alpine:3.21 -o spdx-json
syft alpine:3.21 -o cyclonedx-json
```

**Chỉ chạy trong môi trường lab**: Syft có thể đọc Docker daemon, tải image từ registry hoặc dùng local cache; xác nhận source image và quyền trước khi thực thi. Nếu muốn báo cáo stable, nên thay tag bằng **digest thực** đã lấy từ registry sau khi verify.

### 21.3. Xuất file SBOM

```bash
# Ghi output trong workspace lab có quyền lưu trữ phù hợp.
syft alpine:3.21 -o cyclonedx-json > sbom-alpine-lab.json
```

File SBOM có thể chứa tên packages, paths, image labels và nguồn internal; không đăng nguyên file private lên kênh công cộng. Với production, lưu SBOM như artifact có retention/ACL và liên kết subject digest.

### 21.4. Những điều phải xác minh trong output

- Distro ID/release đã nhận diện đúng?
- OS packages có version/architecture thực?
- App packages có ecosystem/PURL đúng?
- Tool chỉ scan một platform hay toàn index?
- Có components trùng package name nhưng khác location/version?
- Có file vendored binaries hoặc static Go modules bị bỏ sót?
- Document metadata có tool version/timestamp?
- SBOM gắn tới digest nào? Có proof nó đúng image đã push/deploy?
- Analyzer errors, skipped files hoặc unsupported formats có được báo không?

**Không lấy số lượng packages làm tiêu chí chất lượng duy nhất.** Một scanner báo 200 components không tự tốt hơn scanner báo 180 nếu 20 components còn lại là false positives.

## 22. Trivy, Grype và công cụ package inventory khác nhau ở đâu?

### 22.1. Syft, Trivy và Grype

| Công cụ/phương pháp | Công dụng chính | Điểm cần chú ý |
|---|---|---|
| `dpkg-query` / `rpm -qa` / `apk info` | Liệt kê packages từ manager DB | Chỉ package manager scope của filesystem đang chạy |
| `npm ls` / `pip list` / `mvn dependency:tree` | Xem language dependency graph/environment | Có thể khác final image |
| **Syft** | Catalog packages và tạo SBOM | Coverage tùy analyzers/source |
| **Trivy** | Vulnerability scanning và một số SBOM/secret/misconfig modes | Phải cấu hình mode và xác minh DB |
| **Grype** | Vulnerability matching cho image/SBOM/artifacts | Không thay all-source inventory |
| **Binary analysis tools** | Kiểm ELF/linkage/build metadata | Không chắc tìm exact source package/version |
| **Runtime telemetry** | Quan sát binaries/libs thực chạy/load | Không tự bao phủ paths không được thực thi |

### 22.2. Lệnh tham khảo

Với image lab đã được phép:

```bash
trivy version
trivy image alpine:3.21

grype version
grype alpine:3.21
```

Nếu có Syft SBOM ở file lab và Grype version hỗ trợ:

```bash
grype sbom:sbom-alpine-lab.json
```

`grype sbom:...` là ví dụ truy xuất nguồn dữ liệu SBOM; kiểm tra CLI version/source syntax trước khi đưa vào pipeline. Các scanner có thể tải vulnerability DB và liên hệ registry; không thực thi trên môi trường bị cấm egress.

### 22.3. Số lượng packages/CVE khác nhau có thể là bình thường

Hai công cụ có thể khác:

- Package catalogers/analyzers.
- Distro release inference.
- Advisory source và NVD/vendor/OSV matching.
- Handling of source/binary package mapping.
- Version comparison (epoch/vendor patch revisions).
- Application language ecosystem coverage.
- Package de-duplication và locations.
- Default filters (fixed/unfixed, severity, ignored components).

**Không đồng nhất “khác kết quả” với tool lỗi hoặc bị tấn công.** Phân tích tập bằng chứng và method; ghi tool versions/DB timestamps.

### 22.4. Kiểm tra coverage trước khi tự động FAIL/PASS

Một release gate cần đánh giá cả:

- Có quét đúng digest/platform không?
- Scanner chạy thành công và DB cập nhật đúng policy không?
- OS package metadata có khả dụng không?
- Unsupported ecosystems có được phát hiện/đánh dấu không?
- SBOM schema valid và external refs đúng không?
- Có package không nhận diện dẫn đến manual review không?
- Unknown findings có threshold/waiver/owner không?

Một tool trả exit code 0 trong mode không quét vulnerability **không phải CVE PASS**. Một tool có lỗi mạng nhưng script CI bỏ qua exit code cũng không được tính là scan thành công.

## 23. Multi-platform image: inventory phải theo từng child manifest

### 23.1. Một index có thể chứa nhiều tập packages khác nhau

Ví dụ mô hình:

```text
Index digest I
   ├── linux/amd64 -> Manifest M1
   │                    ├── base packages amd64
   │                    └── app binary x86_64 + native libs
   └── linux/arm64 -> Manifest M2
                        ├── base packages arm64
                        └── app binary aarch64 + native libs
```

M1 và M2 thường có **config, layer blobs, package architecture và native binaries khác nhau**. Cùng top-level digest I chỉ cố định **tập child descriptors**, không làm nội dung M1/M2 giống nhau.

### 23.2. Quan sát registry index

Nếu Buildx plugin có sẵn và registry public truy cập được:

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Lưu:

1. Top-level `Digest` và `MediaType`.
2. Child manifests với `os/architecture/variant`.
3. Child manifest digests.
4. Annotations/attestation descriptors khi có.
5. Registry observation timestamp UTC.

Một số build pipelines có metadata/attestation entries hiển thị `unknown/unknown`; **không coi chúng là runnable CPU platforms** chỉ vì nằm trong index.

### 23.3. Tập cần quét khi cluster có nhiều CPU

| Node pool | Platform | Artifact thực được runtime chọn | Inventory/scan |
|---|---|---|---|
| API nodes A | `linux/amd64` | M1 | SBOM + CVE + native test của M1 |
| API nodes B | `linux/arm64` | M2 | SBOM + CVE + native test của M2 |
| Attestation metadata | Không runnable | Descriptor phụ trợ | Verify metadata/subject, không scan như OS image |

Nếu chỉ có M1 SBOM nhưng workloads chạy trên ARM64, release đang thiếu bằng chứng đối với M2. Có thể **chặn rollout ARM64** cho tới khi coverage đầy đủ.

### 23.4. Platform qualifiers quan trọng

Một package tên `libcrypto` có thể là:

- Debian AMD64 binary package.
- Debian ARM64 binary package.
- Alpine APK package tương ứng.
- Vendor copy chứa symbol khác.
- App-linked copy với build flags khác.

Tình trạng CVE/advisory có thể khác. Không dùng bản inventory một platform rồi đổi nhãn architecture như thể nó đã được scan.

## 24. Multi-stage build: inventory builder khác final runtime

### 24.1. Ví dụ hai nhóm thành phần

```dockerfile
# CHỈ MINH HỌA — production cần pin và cập nhật base digests.
FROM --platform=$BUILDPLATFORM golang:1.24 AS builder
WORKDIR /src
ARG TARGETOS
ARG TARGETARCH
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/server ./cmd/server

FROM alpine:3.21 AS runtime
COPY --from=builder --chown=10001:10001 /out/server /usr/local/bin/server
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/server"]
```

Builder stage có Go toolchain, compiler và các packages khác. Final stage có Alpine runtime packages, server binary và có thể một số Go modules embedded. **Nếu chỉ scan image builder**, bạn có thể báo CVE của compiler không nằm trong final artifact. **Nếu chỉ scan final rootfs và không đọc Go build info**, bạn có thể bỏ sót source modules được link vào server.

### 24.2. Bằng chứng nào dùng cho quyết định nào?

| Câu hỏi | Artifact cần inventory | Vì sao |
|---|---|---|
| CVE trong production image? | Final runtime digest + platform | Đây là bytes được triển khai |
| Build supply-chain compromise? | Builder image, toolchain, caches và provenance | Có thể chèn code vào output |
| Patch base image? | Base child manifest packages | Chọn đúng dependency cần nâng |
| License của app binary? | Build source module graph + final bundle | Binary có thể chứa code không có file riêng |
| Image minimization? | So builder/final package lists | Phát hiện tools không cần trong runtime |
| Reproducible build? | Source/lockfiles/build args/base digests | Kiểm soát input có thể thay |

### 24.3. Package bị copy từ builder sang final stage

```dockerfile
# Anti-pattern: chép directory rộng khi không biết chứa những gì.
COPY --from=builder /usr/local /usr/local
```

Đường copy rộng có thể kéo theo compiler/runtime files, caches, credentials hoặc libraries ngoài dự kiến. Kiểm kê phải so content output với dependency/asset allowlist. Với distroless/scratch, nên copy **chỉ executable/libraries/assets cần thiết**, theo đúng ABI và quyền file.

### 24.4. Dependency updates và digest pinning

Một `FROM base:version@sha256:<DIGEST>` cho phép khóa base artifact trong release, nhưng không tự cập nhật CVE mới. Có quy trình:

1. Nhận security advisory/base-image release.
2. Tạo PR cập nhật digest.
3. Build lại final image.
4. Re-catalog OS packages/language dependencies.
5. Chạy scan, tests, SBOM diff.
6. Sign/attest release digest mới.
7. Deploy canary, verify runtime image identity.
8. Retain release cũ đủ thời gian rollback.

Không chấp nhận “digest bất biến, vì vậy không bao giờ cần update”.

## 25. Từ inventory tới vulnerability triage và remediation

### 25.1. Bốn câu hỏi trước khi xử lý một CVE

1. **Component identity:** tìm chính xác package name/version, ecosystem, distro release, architecture và source/binary package.
2. **Artifact context:** component có trong final image child nào, file path nào, process có sử dụng không?
3. **Advisory status:** vendor đã patch/backport chưa, có fix version cho distro/platform không?
4. **Exploitability & impact:** code path reachable, network exposure, capabilities, secret access và host/kernel posture có làm tăng rủi ro không?

Inventory tốt giúp trả lời (1) và (2). Scanner/advisory/risk analysis giúp trả lời (3) và (4). **Không tự coi một package được tìm thấy là bằng chứng nó bị khai thác được.**

### 25.2. Ví dụ một finding được ghi đúng bối cảnh

```yaml
finding:
  type: package-vulnerability
  service: checkout-api
  image_repository: registry.example.invalid/team/checkout
  top_level_digest: "sha256:<INDEX_DIGEST>"
  platform: linux/amd64
  child_manifest_digest: "sha256:<CHILD_DIGEST>"
  package:
    ecosystem: deb
    distro: debian
    distro_release: "12"
    binary_name: libssl3
    installed_version: "<ACTUAL_VENDOR_VERSION>"
    source_name: openssl
  advisory: "<VENDOR_ADVISORY_ID>"
  scanner: "<NAME_AND_VERSION>"
  scanned_at_utc: "<TIMESTAMP>"
  status: NEEDS_TRIAGE
  owner: platform-security
```

Đây là **schema minh họa**, không phải SBOM chuẩn; tất cả placeholders phải lấy từ evidence thực. Không ghi severity/fix status theo suy đoán, không ghép package của một distro sang advisory distro khác.

### 25.3. Quy trình xử lý khi package có fix

```mermaid
flowchart TD
    SBOM["Inventory: exact package+image digest"] --> MATCH["Match vendor advisory/CVE"]
    MATCH --> VERIFY{"Đúng package/distro/platform?"}
    VERIFY -->|"Không"| FP["False match / manual review evidence"]
    VERIFY -->|"Đúng"| PATCH{"Có fix/backport?"}
    PATCH -->|"Có"| UPDATE["Cập nhật base/dependency, rebuild image"]
    PATCH -->|"Chưa"| RISK["Đánh giá exposure, compensating controls, expiry"]
    UPDATE --> RETEST["Inventory diff + rescan + tests"]
    RETEST --> RELEASE["Sign/approve/pin digest mới"]
    RISK --> MONITOR["Monitor advisory và risk exception"]
```

Nếu package không có fix, việc xóa scanner report hoặc đổi label SBOM không loại rủi ro. Có thể giảm exposure, thay dependency, isolate workload hoặc block deployment tùy mức độ.

### 25.4. License scanning cũng cần inventory đầy đủ

Giấy phép có thể gắn với:

- Direct/transitive language libraries.
- Native binaries được copy thủ công.
- Static linked components.
- Vendored source bundles.
- OS packages và runtime redistribution rules.

Tool phát hiện license chỉ đọc file `LICENSE` trong final image có thể bỏ sót license của bundled/minified code. Cần source/build SBOM và kiểm tra license obligations theo policy; câu trả lời pháp lý cuối cùng cần review phù hợp, không suy chỉ từ một biểu tượng scanner.

### 25.5. Rủi ro mới dù digest không đổi

Một SBOM tạo cho digest D1 tuần trước vẫn mô tả cùng artifact hôm nay, nhưng **CVE database và threat intelligence có thể thay đổi**. Có thể re-evaluate SBOM/cached package inventory để phát hiện advisory mới mà không phải đợi thay image. Khi cần remediation, rebuild/push digest D2 rồi scan/test/sign/deploy D2.

**Phân biệt:** inventory drift là thành phần artifact thay; **risk drift** là đánh giá rủi ro thay dù artifact đứng yên.

## 26. Tích hợp inventory vào CI/CD release gate

### 26.1. Một flow có truy vết artifact

```mermaid
flowchart LR
    SRC["Commit + lockfiles + Dockerfile"] --> BUILD["Trusted BuildKit/CI build"]
    BUILD --> PUSH["Push final image + capture digest"]
    PUSH --> ENUM["Enumerate OCI index/children"]
    ENUM --> SBOM["Catalog OS/app/native per child"]
    SBOM --> VAL["Validate SBOM schema/coverage"]
    VAL --> VULN["Vulnerability/license policy"]
    VULN --> SIGN["Sign/attest digest and SBOM"]
    SIGN --> PROM["Promote verified artifact"]
    PROM --> DEP["Deploy digest-pinned"]
    DEP --> OBS["Runtime inventory and drift monitoring"]
```

Các bước có thể chạy song song theo hệ thống, nhưng gate phải biết **đúng digest và platform** mà mỗi report thuộc về. Không để build A scan tag mutable rồi deploy tag đó khi đã bị build B gắn lại.

### 26.2. Gate phải kiểm cả độ đầy đủ (completeness)

Ví dụ policy logic:

```text
require build.source_commit is approved
require build.final_image_digest is known
require registry_index.resolved_digest == build.final_image_digest

for each platform in deployment_supported_platforms:
    require registry_index.has_runnable_child(platform)
    child = registry_index.child_manifest_digest(platform)
    require sbom[platform].subject_digest == child
    require sbom[platform].schema_valid
    require sbom[platform].catalog_success
    require sbom[platform].coverage_report is reviewed
    require scan[platform].target_digest == child
    require scan[platform].database_fresh_enough
    require policy_decision[platform] is approved
    require native_runtime_test[platform] passed_if_required

require signature_and_provenance_verified(build.final_image_digest)
require rendered_deployment_uses_exact_digest(build.final_image_digest)
require registry_retention_covers_rollback
```

Đây là **pseudocode**, không phải Rego/Kyverno/CI YAML chạy được. Với tools thực tế, một SBOM có thể dùng subject top-level kèm child references; cần kiểm đúng format/relationships, không so một field string cứng cho mọi chuẩn.

### 26.3. Các trạng thái khác PASS/FAIL

| Trạng thái | Ý nghĩa | Quy tắc |
|---|---|---|
| **PASS** | Có evidence đủ và đạt policy | Cho phép bước tiếp theo |
| **FAIL** | Vi phạm được xác nhận | Chặn hoặc yêu cầu remediation |
| **UNKNOWN** | Tool/source/scope chưa cho câu trả lời | Không biến thành PASS |
| **MISSING** | Không có inventory/scan/child platform report | Chặn nếu thuộc yêu cầu bắt buộc |
| **NOT_APPLICABLE** | Control không áp dụng có rationale | Có review/versioning |
| **MANUAL_REVIEW** | Cần con người xác định vì tool limitation | Có owner và kết luận có thời hạn |
| **ACCEPTED_EXCEPTION** | Rủi ro được chấp thuận có điều kiện | Không sửa thành PASS kỹ thuật |

### 26.4. Bằng chứng phải gắn vào release record

Một record mẫu:

```yaml
release:
  service: checkout-api
  source_commit: "<GIT_COMMIT>"
  ci_run: "<JOB_ID>"
  image_repo: registry.example.invalid/team/checkout
  index_digest: "sha256:<INDEX_DIGEST>"
  targets:
    - platform: linux/amd64
      child_digest: "sha256:<CHILD_AMD64>"
      sbom: "<SBOM_AMD64_REF>"
      vuln_report: "<SCAN_AMD64_REF>"
    - platform: linux/arm64
      child_digest: "sha256:<CHILD_ARM64>"
      sbom: "<SBOM_ARM64_REF>"
      vuln_report: "<SCAN_ARM64_REF>"
  provenance: "<VERIFIED_ATTESTATION>"
  approval: "<CHANGE_ID>"
  created_at_utc: "<TIMESTAMP>"
```

Các trường này giúp liên hệ inventory với incident response. **Không lưu credential/raw secrets** trong release metadata, SBOM hay log.

### 26.5. Re-scan và update cadence

- Quét artifact mới tại build/release.
- Re-evaluate SBOM của artifacts đang chạy khi advisory DB đổi.
- Tạo issue/PR thay base/dependency khi có fix hoặc policy trigger.
- Ghi thành phần nào được thêm/xóa/upgraded trong SBOM diff.
- Có owner cho package không nhận diện hoặc version không xác định.
- Không dùng việc “giữ digest” để trì hoãn patch.
- Tách security findings và license/compliance findings, nhưng liên kết cùng SBOM.

## 27. Đánh giá chất lượng inventory và xây report có ích

### 27.1. Một SBOM report tốt phải có provenance của chính SBOM

| Dimension | Câu hỏi đánh giá | Bằng chứng |
|---|---|---|
| **Identity** | SBOM thuộc image nào? | Registry/repo/digest |
| **Platform** | CPU/OS nào đã scan? | Child manifest digest |
| **Source** | Scan từ registry/local/archive/source? | Scanner source URI, fetch logs |
| **Coverage** | OS/app/native ecosystems nào được phân tích? | Analyzer report |
| **Completeness** | Có file unknown, metadata missing? | Errors/warnings/unknown |
| **Correctness** | Names/versions/architecture chính xác? | Package DB + binary verification |
| **Currency** | Khi nào inventory/scan được tạo? | UTC timestamp, tool/DB versions |
| **Trust** | Ai build/attest/approve? | Signing/provenance verification |
| **Usefulness** | Có đủ owner, policy, remediation? | Release/risk record |

### 27.2. Mẫu báo cáo người học có thể áp dụng

```text
Title: OS and application component inventory

Artifact:
  Registry/repository:
  Tag observed:
  Top-level digest:
  Child digest:
  Platform:
  Source commit/CI job:

Inventory method:
  Tool/version:
  Data source:
  Distro detection:
  Language analyzers:
  Coverage assumptions:
  Tool errors/unknowns:
  Timestamp UTC:

Summary:
  OS packages by ecosystem:
  Language packages by ecosystem:
  Native/shared libraries identified:
  Vendored/static components and confidence:
  Duplicates/conflicts:
  Components with unknown version/origin:

Security follow-up:
  CVE/advisory scan result:
  Vendor backport verification:
  License findings:
  Remediation owner and deadline:
  Risk exceptions with expiry:

Verification:
  Manual spot checks:
  SBOM schema validation:
  Final image digest matches deployment:
  Approval:
```

Không phải mọi giá trị đều phải nằm trong một file; cần **liên kết đáng tin** giữa SBOM, reports, CI metadata và deployment.

### 27.3. Đối chiếu chéo để phát hiện khoảng trống

Một cách kiểm tra quality:

1. OS package count từ scanner so với dpkg/rpm/apk metadata trong cùng rootfs.
2. Package versions từ SBOM so với language lockfile.
3. Final image binary files so với build artifact manifest.
4. Runtime loaded libs so với danh sách declared dynamic dependencies.
5. Top-level index children so với số SBOM/platform records.
6. SBOM digest trong release record so với actual signed artifact.
7. Scanner warning/errors so với trạng thái gate.
8. Package owner/path khi có duplicate or vendored copy.

Nếu thấy khác biệt, mở investigation **không tự xóa report cũ**. Khác biệt có thể đến từ scope mismatch, tool behavior, missing metadata hoặc binary thực bị thay.

## 28. Những tình huống vận hành thường gặp

### 28.1. Case A — “Image Alpine chỉ có 12 OS packages, nghĩa là an toàn?”

Alpine final image có thể chỉ có 12 APK packages nhưng ứng dụng Node chứa 180 npm dependencies, một native addon và binary TLS library được vendored.

**Kết luận:** APK count chỉ nói về OS database. Cần language/native inventory và CVE scan đúng artifact. Image nhỏ làm giảm một số bề mặt nhưng không chứng minh zero risk.

### 28.2. Case B — Linter Dockerfile PASS nhưng scanner phát hiện `libcrypto`

Dockerfile:

```dockerfile
FROM base:version
COPY app.jar /app/app.jar
```

Linter không báo dependency trong base. Image SBOM phát hiện `libcrypto` có thể từ distro base hoặc embedded library. Cần kiểm source package/vendor advisory, version/platform và xem thư viện nào được process sử dụng.

**Bài học:** source review và artifact inventory có phạm vi khác nhau.

### 28.3. Case C — Python lockfile ghi một bản, image chứa hai bản

Image có Python hệ thống và virtual environment, hoặc app copy thêm vendored wheel. `pip freeze` chạy theo interpreter A nhưng app entrypoint dùng interpreter B.

**Cách xử lý:** xác nhận `sys.executable`/site-packages của runtime process, các môi trường Python, file locations và image metadata. Không xóa packages bừa nếu chưa biết consumer.

### 28.4. Case D — Scan AMD64 PASS, ARM64 chưa có SBOM

Một tag trỏ multi-platform index. CI scanner chạy trên AMD64 mặc định, chỉ tạo SBOM M1; workloads ARM64 chạy M2.

**Cách xử lý:** enumerate child manifests, scan/catalogn M2 với tool hỗ trợ và chạy native integration tests. Nếu chưa có evidence, gate phải báo MISSING/UNKNOWN cho ARM64.

### 28.5. Case E — Source package có CVE nhưng distro đã backport

Scanner nguồn upstream báo package version X có lỗ hổng. Vendor distro phát hành revision chứa bản vá mà upstream version chính vẫn giữ.

**Cách xử lý:** kiểm exact distro release, epoch/vendor revision, source/binary relationship và vendor advisory; không gộp mọi gói cùng tên/version upstream thành một kết luận.

### 28.6. Case F — Distroless không có `dpkg-query`

Nhóm chạy `docker exec image dpkg-query -W` và thất bại, rồi báo “0 OS packages”.

**Cách xử lý:** phân tích image filesystem bằng scanner bên ngoài; đọc metadata còn tồn tại; kết hợp build provenance/binary analysis; đánh dấu UNKNOWN khi không có bằng chứng.

### 28.7. Case G — Copy binary từ builder không có source metadata

Build stage tải một executable từ URL và copy vào final image. Không có OS package owner, không có lockfile hay checksum được ghi.

**Cách xử lý:** yêu cầu source/version/digest/signature/provenance và kiểm file hash/binary type. Nếu không xác minh được nguồn, đây là supply-chain gap cần owner/release gate chứ không phải một package an toàn vì scanner không nhận diện.

### 28.8. Case H — Registry tag di chuyển giữa scan và deploy

Pipeline scan `team/api:staging` khi tag trỏ D1. Pipeline khác retag sang D2. GitOps deploy tag, runtime nhận D2.

**Cách xử lý:** capture digest ngay từ build/push; SBOM/scan/sign/promote/deploy **đúng digest đã duyệt**, rồi verify runtime image identity. Tag là nhãn tra cứu, không phải immutable subject của evidence.

## 29. Bài thực hành 1 — Kiểm kê gói Alpine và Debian bằng công cụ hệ điều hành

### 29.1. Mục tiêu và điều kiện an toàn

Mục tiêu là thực hành phân biệt **họ distro, package name/version, architecture và cơ sở dữ liệu gói đã cài**, không phải cài thêm package hoặc quét production.

Có thể làm trên:

- Container lab Alpine/Debian đã tạo sẵn.
- Docker Engine sandbox đã được phép `pull/run` image public.
- Hoặc thực hiện trên giấy nếu không có Docker runtime.

**Trước khi chạy bất kỳ lệnh `docker pull/run`, kiểm tra `docker context show`** để tránh thao tác trên daemon remote production. Không mount Docker socket, host root filesystem, secrets hoặc bật `--privileged`.

### 29.2. Lab A — Alpine inventory

Nếu được phép pull image trên lab:

```bash
docker context show
docker pull docker.io/library/alpine:3.21

docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  docker.io/library/alpine:3.21 \
  sh -c 'cat /etc/os-release; apk info -vv'
```

Đầu ra phụ thuộc digest thực của tag và platform của daemon. **Không in số lượng packages cố định** vì publisher có thể cập nhật tag. `apk info -vv` đọc installed APK database; không mô tả static code của một app được copy ngoài package manager.

### 29.3. Lab B — Debian inventory

Nếu được phép:

```bash
docker pull docker.io/library/debian:bookworm-slim

docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  docker.io/library/debian:bookworm-slim \
  sh -c 'cat /etc/os-release; dpkg-query -W'
```

Muốn lưu đầy đủ version/arch trong một script bên trong Debian lab:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${Architecture}\n'
```

### 29.4. Bảng học viên cần hoàn thành

| Trường | Alpine | Debian |
|---|---|---|
| Registry repository:tag | ... | ... |
| Observed top-level digest nếu có | ... | ... |
| Runtime platform | ... | ... |
| Distro ID/version | ... | ... |
| Package manager DB | APK | dpkg |
| Tên package ví dụ | ... | ... |
| Installed version | ... | ... |
| Architecture mapping | ... | ... |
| Package count do tool ghi | ... | ... |
| Unknown packages ngoài DB | Cần phân tích thêm | Cần phân tích thêm |

### 29.5. Câu hỏi và đáp án

1. **APT package list cache có phải danh sách gói đã cài?** Không; dpkg installed database mới là nguồn chính của packages cài trên Debian-based rootfs.
2. **Tên kiến trúc APK `x86_64` có khác OCI `amd64` không?** Khác cách đặt tên, thường tương ứng platform CPU.
3. **Nếu chạy lệnh trên laptop AMD64 điều khiển ARM64 daemon, inventory của platform nào?** Theo image child mà daemon/runtime chọn, không mặc định là laptop.
4. **Có thể kết luận hai image cùng package count có cùng thành phần?** Không; names/versions/files và vendor builds có thể khác.
5. **Nếu lệnh fail vì image thiếu shell/pkg manager?** Ghi phạm vi không hỗ trợ; chuyển sang scanner bên ngoài, không cài shell vào production chỉ để test.

**Tiêu chí đạt:** nêu được đúng danh tính OS package từ hai ecosystem và giải thích giới hạn của package database.

## 30. Bài thực hành 2 — Đối chiếu RPM NEVRA và file ownership

### 30.1. Mục tiêu

Thực hành đọc package identity đầy đủ của một hệ RPM và không gộp **source version, vendor revision, architecture** vào một chuỗi sai. Nếu không có image RPM lab, người học có thể phân tích dữ liệu mô phỏng bên dưới mà không cần thay đổi hệ thống.

### 30.2. Lệnh chỉ đọc trên hệ RPM lab

```bash
cat /etc/os-release
rpm -qa
rpm -qa --qf '%{NAME}\t%{EPOCH}:%{VERSION}-%{RELEASE}\t%{ARCH}\n'
```

Để tìm gói sở hữu đường dẫn thật có sẵn trong lab:

```bash
# Chỉ ví dụ: kiểm tra đường dẫn tồn tại trước.
rpm -qf /usr/lib64/libz.so.1
```

Một file được copy từ builder hoặc vendor tarball có thể không thuộc RPM package nào; **negative ownership result** không chứng minh file độc hại, mà chỉ là coverage gap.

### 30.3. Bảng giải mã output minh họa

```text
NAME            EPOCH   VERSION  RELEASE   ARCH
libexample      1       3.2.0    8.el9     x86_64
ca-certificates 0       2024.2   2.el9     noarch
```

Các giá trị **giả định** để luyện cách đọc:

- `NAME` là binary package name.
- `EPOCH` ảnh hưởng version ordering.
- `VERSION` thường là upstream/component version.
- `RELEASE` biểu diễn distro packaging/patch level.
- `ARCH` như `x86_64`/`aarch64`/`noarch`.

Không tra CVE bằng mỗi `3.2.0` và kết luận chắc đã có hoặc chưa có fix.

### 30.4. Case phân tích

Một scanner nói “upstream libexample 3.2.0 vulnerable”, nhưng vendor advisory cho bản `3.2.0-8.el9` ghi đã backport patch. Bạn phải:

1. Kiểm exact distro ID/release.
2. Xác minh package installed NEVRA và vendor advisory.
3. Xác nhận scanner detection method và confidence.
4. Ghi exception/correction evidence nếu tool match sai.
5. Quyết định vẫn cần update package hay scanner DB.
6. Không sửa SBOM package version để ép kết quả thành PASS.

**Tiêu chí đạt:** phân biệt vendor patch với upstream version và biết xử lý file không có package owner.

## 31. Bài thực hành 3 — Direct/transitive dependencies của Node.js và Python

### 31.1. Tình huống Node.js

Project có:

```json
{
  "name": "inventory-lab",
  "version": "1.0.0",
  "private": true,
  "dependencies": {
    "express": "4.21.2"
  }
}
```

Đây là **file `package.json` minh họa**, chưa có lockfile; không coi package có mặt trong final image chỉ vì JSON khai báo như vậy.

Trên project lab đã có `node_modules` được quản lý:

```bash
npm --version
npm ls --all --json
```

Nếu có lockfile:

```bash
# Đọc file cấu hình từ workspace tin cậy, không in private registry tokens.
head -n 35 package-lock.json
```

### 31.2. Câu hỏi Node.js

- `express` là direct dependency hay transitive? **Direct** trong ví dụ.
- Packages do Express yêu cầu là gì? **Phải đọc resolved tree thực**; không tự viết một danh sách cố định từ kiến thức cũ.
- `node_modules` có thể chứa devDependencies không? **Có**, tùy cách cài.
- Nếu production image chỉ chứa Webpack bundle mà không có `node_modules`, scan npm folder có đủ không? **Không**; cần bundle/source SBOM.
- Một native addon phải kiểm gì? **Package/version, binary file/ABI/platform và runtime linkage.**

### 31.3. Tình huống Python

Trên Python virtual environment lab có packages đã cài:

```bash
python --version
python -m pip list --format=json
python -m pip freeze
python -m pip inspect
```

Nếu `pip inspect` chưa được hỗ trợ, ghi tool/version limitation; không yêu cầu nâng pip trên production chỉ để chạy lab.

**Bài tập:** tìm một distribution name và installed version, so với import module tương ứng. Ghi interpreter/virtual environment path vì cùng máy có thể có nhiều Python environments.

### 31.4. Bảng so sánh cần lập

| Field | Node.js | Python |
|---|---|---|
| Direct manifest | `package.json` | `pyproject.toml`/requirements |
| Resolved lock | `package-lock.json`/yarn/pnpm | Poetry/uv/other lock |
| Installed metadata | `node_modules`, `package.json` | `site-packages`, `*.dist-info` |
| Native extension | `*.node` | `*.so` |
| Interpreter/runtime | Node.js | CPython/PyPy |
| Final image risk | Bundled/minified code | Virtualenv/copy/compiled wheels |
| Evidence to record | Version, graph, source | Version, interpreter, dist-info |

**Tiêu chí đạt:** biết lấy installed package inventory, không nhầm bản declared với bản shipped, và không gọi một lần `pip freeze` là full container SBOM.

## 32. Bài thực hành 4 — Go binary và thư viện native trong image tối giản

### 32.1. Tình huống

Một final image `scratch` có đúng hai files:

```text
/app/server
/etc/ssl/certs/ca-certificates.crt
```

Binary `/app/server` được build từ Go source. Một scanner dựa vào dpkg/rpm/apk DB trả 0 packages.

### 32.2. Nhiệm vụ

1. Inventory bằng package manager có thể cho ra gì? **Không có package manager DB được cung cấp**, nên không thấy OS installed packages.
2. App có thể chứa dependency không? **Có**, ví dụ Go modules linked trong executable.
3. Làm cách nào tìm Go module build info? Trên lab có Go toolchain và executable được phép, dùng `go version -m /path/to/server`.

4. Nếu binary là static linked executable, `readelf -d` có thể báo gì? Có thể **không có dynamic section**, nhưng vẫn có code thư viện được biên dịch vào.
5. Nên lấy metadata từ đâu nếu binary bị strip? Build provenance, source module graph, compiler output, SBOM tạo khi build và binary analysis bổ sung.
6. Cần scan host kernel không? Có, nhưng đó là **host inventory**, không nằm trong rootfs image.

### 32.3. Quan sát binary read-only

Trên môi trường phân tích Linux an toàn:

```bash
file /path/to/server
readelf -h /path/to/server
readelf -d /path/to/server
go version -m /path/to/server
```

Không chạy file binary không rõ nguồn. Không dùng `ldd` theo cách có thể kích hoạt loader/execution cho untrusted executable. Khi tools không có trên host, đánh dấu `NOT_RUN`, không cài thêm compiler vào final production image.

### 32.4. Báo cáo

```text
Image repository/digest/platform:
File path and hash:
Executable format/architecture:
Dynamic NEEDED entries if any:
Go build info modules, if available:
Source commit/build toolchain:
Package manager DB present?:
Known gaps: static/vendor/obfuscated:
Scanner coverage:
Risk/next action:
```

**Tiêu chí đạt:** hiểu vì sao một image có package count 0 vẫn có thể chứa OSS dependencies và CVE.

## 33. Bài thực hành 5 — Tạo SBOM và đối chiếu với CVE scan

### 33.1. Điều kiện

Làm trên một image công khai được phép hoặc một image lab tự build. Cần Syft và tùy chọn Trivy/Grype được tổ chức cài đặt/phê duyệt, quyền đọc Docker Engine/registry và network policy phù hợp.

Nếu tool/DB không có, làm bài phân tích trên giấy và **không tuyên bố đã chạy scan thực**.

### 33.2. Ghi identity trước

```bash
docker context show
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Ghi top-level digest/platform mapping ở thời điểm lab. Dùng digest thực lấy từ registry làm identity cho report; không dùng placeholder khi chạy.

### 33.3. Generate SBOM trên image lab

```bash
syft --version
syft docker.io/library/alpine:3.21 -o cyclonedx-json > sbom-lab.json
```

Có thể xuất SPDX JSON theo version tool:

```bash
syft docker.io/library/alpine:3.21 -o spdx-json > sbom-lab-spdx.json
```

### 33.4. Vulnerability scan

```bash
trivy --version
trivy image docker.io/library/alpine:3.21

grype version
grype sbom:sbom-lab.json
```

**Lưu ý:** mỗi công cụ có khả năng nhận image bằng platform default khác nhau. Nếu SBOM/scan đầu vào không chỉ rõ target digest/platform, phải ghi nhận limitation thay vì gắn mặc định vào toàn bộ OCI index.

### 33.5. Checklist output

| Nội dung | Giá trị thực tế |
|---|---|
| Artifact repo/index digest | ... |
| Child platform và manifest digest | ... |
| SBOM format/spec version | ... |
| Syft version | ... |
| Distro ID/release được phát hiện | ... |
| OS package count | ... |
| App package count | ... |
| Packages không có version/source | ... |
| Trivy/Grype version/DB version | ... |
| CVE findings/unknown | ... |
| Scan subject và timestamp UTC | ... |
| Một finding cần vendor advisory verification | ... |
| Scope và reliability conclusion | ... |

### 33.6. Câu hỏi

- Hai scanners báo số CVE khác nhau có chứng minh một tool bị hack không? **Không**; cần so source, DB và matching.
- SBOM có package nhưng scanner không có CVE có chắc package an toàn không? **Không**.
- Scanner báo package DB missing có phải PASS? **Không**, là coverage gap/UNKNOWN.
- File SBOM không có digest có thể dùng làm release gate production không? **Không đủ** nếu không liên kết subject đáng tin.
- Re-scan SBOM khi DB đổi có làm image digest đổi không? **Không**, nếu chỉ quét lại artifact cũ.

**Tiêu chí đạt:** tạo được SBOM hợp lệ hoặc mô tả rõ thiếu tool, ghi artifact identity và phân biệt inventory với vulnerability report.

## 34. Bài thực hành 6 — Inventory image nhiều kiến trúc

### 34.1. Đề bài

Một image release có top-level OCI index digest I và:

```text
I → M1 (linux/amd64)
I → M2 (linux/arm64)
```

Pipeline tạo SBOM của M1 nhưng chưa có SBOM của M2. Kubernetes cluster có cả AMD64 và ARM64 nodes.

### 34.2. Thu thập registry metadata

Nếu có Buildx:

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Tìm `MediaType`, top-level `Digest`, `Manifests` và child platform/digest. Đừng coi một attestation descriptor `unknown/unknown` là một runtime architecture.

### 34.3. Bảng đánh giá

| Artifact | Runtime platform | Inventory | CVE scan | Gate |
|---|---|---|---|---|
| I | OCI index | Có thể có metadata/aggregate | Không thay child scans | Review |
| M1 | `linux/amd64` | SBOM M1 có | Scan M1 có | PASS nếu policy đạt |
| M2 | `linux/arm64` | **Thiếu** | Chưa xác nhận | **BLOCK/MISSING** |

### 34.4. Câu hỏi

1. Cùng index digest có nghĩa M1/M2 có cùng package bytes không? **Không**.
2. Có thể copy báo cáo SBOM M1, sửa trường `arch=arm64` và gọi là SBOM M2 không? **Không**.
3. Nếu chỉ ARM64 workload bị CVE và no AMD64 vulnerability, triage thế nào? **Theo child manifest và node deployment scope**.
4. Nếu M2 package manager metadata bị xóa, nên làm gì? **Binary/source/build inventory bổ sung, ghi UNKNOWN**.
5. Nếu ARM64 chưa được test, cách vận hành an toàn là gì? **Chặn schedule ARM64 hoặc phát hành chỉ platform đã duyệt**.
6. Nếu mirror index qua registry đích tạo digest mới, xử lý sao? **Verify manifest/child graphs, ghi mapping và cập nhật release reference**.

**Tiêu chí đạt:** không dùng kết quả scan một child để duyệt toàn index.

## 35. Bài thực hành 7 — Phân tích finding CVE và vendor backport

### 35.1. Dữ liệu mô phỏng

Một báo cáo giả định ghi:

```text
Image: checkout@sha256:<DIGEST>
Platform: linux/amd64
Distro: Debian 12
Binary package: libexample1
Installed version: 2.7.0-1+deb12u5
Source package: libexample
Scanner: ToolX vY / DB date T
Advisory: CVE-EXAMPLE (placeholder, không phải CVE thật)
Result: HIGH (requires validation)
```

### 35.2. Nhiệm vụ

Cần lập trình tự:

1. Xác thực image digest/platform và source package mapping.
2. Kiểm version semantics của Debian; không bỏ distro suffix.
3. Tìm **vendor advisory** (trong bài tabletop, mô tả nguồn cần dùng).
4. Nếu vendor nói bản revision đã patch, yêu cầu evidence xác minh.
5. Nếu bản đang chạy chưa patch, nâng base/dependency và rebuild.
6. Nếu không có fix, đánh giá reachable code/exposure và compensating controls.
7. Re-catalog/re-scan final image digest mới; không thay data trong SBOM cũ.
8. Ghi owner, deadline, exception/expiry nếu có.

### 35.3. Ba kết quả tình huống

| Advisory thực | Quyết định |
|---|---|
| Vendor xác nhận revision này đã fix | False positive hoặc DB mismatch; ghi evidence, không tự sửa installed version |
| Vendor xác nhận chưa fix, có bản mới | Rebuild image và verify package mới |
| Vendor chưa có fix, package có thể reachable | Risk management, containment và re-evaluation |

Một phiên bản package chỉ là chuỗi; vendor advisory và actual binary evidence quyết định patch status. Không chỉ dựa vào upstream “3.0 vs 3.1”.

**Tiêu chí đạt:** giải thích được tại sao vendor backports khiến matching dựa trên upstream version đơn giản dễ sai.

## 36. Bài thực hành 8 — Xây dựng release gate inventory cho một dịch vụ

### 36.1. Tình huống

`billing-api` được xây theo multi-stage Dockerfile, multi-platform index cho AMD64/ARM64. CI hiện:

```text
Build → push :staging
Scan :staging từ runner AMD64
Release production manifest dùng :staging
Không lưu SBOM, tool version hoặc child manifests
```

Kết quả có thể sai vì mutable tag, thiếu ARM64 evidence và mất khả năng audit.

### 36.2. Thiết kế gate mới

```text
Before build:
  approved Dockerfile and base references
  source manifests/lockfiles validated
  no secrets embedded in source/context
  trusted builder identity

After push:
  record top-level release digest I
  inspect OCI index and enumerate runnable platforms
  record M1 for amd64, M2 for arm64

For each child M:
  catalog OS packages
  catalog application packages and native libraries
  attach SBOM with correct subject/platform
  validate SBOM format and catalog coverage
  run CVE/license scan with DB timestamp
  inspect missing/unknown components
  require tests on corresponding native platform

Approve:
  verify signed provenance and artifact identity
  document exceptions/owners/expiry
  promote exact digest (or verified destination mapping)
  deploy by digest and verify runtime image identity
  retain index/children/SBOM for rollback and re-scan
```

### 36.3. Status matrix

| Gate | AMD64 | ARM64 | Kết quả tổng |
|---|---|---|---|
| Final child digest recorded | M1 | M2 | PASS nếu cả hai |
| OS package inventory | Có | Có/UNKNOWN | Chặn nếu policy yêu cầu đầy đủ |
| App dependency inventory | Có | Thiếu | MISSING |
| Native lib inspection | Có | Chưa kiểm | MANUAL_REVIEW |
| SBOM schema valid | PASS | Chưa có | MISSING |
| Vulnerability scan fresh | PASS | Không có | MISSING |
| Provenance/signature verify | PASS | Tùy subject | Review |
| Deployment pinned digest | Chưa | Chưa | FAIL |
| Rollback retention | UNKNOWN | UNKNOWN | UNKNOWN |

### 36.4. Yêu cầu người học

- Đề xuất tiêu chí **FAIL/UNKNOWN/MISSING** thay vì gộp vào PASS.
- Viết acceptance condition cho release chỉ AMD64 nếu sản phẩm chưa hỗ trợ ARM64.
- Ghi cách CI tránh scan D1 nhưng deploy tag trỏ D2.
- Nêu cách lấy SBOM phù hợp cho static/vendor libs.
- Đề xuất alert khi package có CVE mới sau release.
- Chỉ ra vì sao một Dockerfile lint pass không thay inventory.
- Thiết kế retention mapping từ image index tới child digests/SBOM.
- Gắn quyền quản lý owner cho findings không rõ nguồn.

**Tiêu chí đạt:** mọi quyết định được ràng buộc với **đúng artifact digest, platform, inventory source và security evidence**, không dựa duy nhất vào tên tag hay số lượng findings.

## 37. Các ngộ nhận thường gặp khi kiểm kê container image

| Nhận định sai hoặc thiếu | Cách hiểu đúng |
|---|---|
| “`Dockerfile FROM` và `RUN` đã liệt kê hết packages.” | Base image và transitive dependencies có thể chứa rất nhiều thành phần ngoài Dockerfile. |
| “`package.json` là SBOM của final image.” | Nó chủ yếu khai báo direct dependencies; final image có OS, runtime, transitive, native/bundled code. |
| “Lockfile cho biết chắc chắn những gì nằm trong final image.” | Lockfile cho resolved graph; installed/bundled/shipped artifacts có thể khác. |
| “Số package từ dpkg/apk chính là tổng dependency count.” | Package DB không nhận diện mọi binary vendored/static và application library. |
| “`scratch` có zero packages nên zero dependencies.” | Có thể chứa executable Go/C/C++ với nhiều thư viện link tĩnh. |
| “Image distroless không có shell thì scanner không quét được.” | Scanner có thể đọc filesystem/image blobs bên ngoài container; coverage tùy metadata. |
| “Xóa package manager CLI tức xóa hết packages và CVE.” | Packages/binary files vẫn có thể tồn tại. |
| “`apt list` hay `apk info` luôn đầy đủ hơn SBOM.” | Mỗi công cụ có scope; SBOM có thể kết hợp nhiều ecosystems. |
| “Package cache của APT là installed package database.” | `/var/lib/apt/lists` không phải dpkg installed status database. |
| “RPM version chỉ gồm upstream version.” | Cần epoch, release và arch; vendor patch level có thể quan trọng. |
| “Một CVE của upstream version chắc có trên mọi distro package.” | Vendor backports/revisions và distro advisory có thể đổi fix status. |
| “Tên `openssl` đủ để xác định đúng sản phẩm/CVE.” | Cần ecosystem, distro, package role, version, source và architecture. |
| “PURL thay thế hoàn toàn CPE và vendor advisories.” | PURL hữu ích cho package identity; CVE matching có nhiều nguồn/giới hạn. |
| “CPE mapping không thể false-positive.” | Có thể trùng tên/upstream khác distro, khiến matching sai. |
| “SONAME `libcrypto.so.3` là version patch chính xác.” | SONAME chủ yếu đại diện ABI, không đủ xác định vendor release. |
| “`readelf NEEDED` liệt kê tất cả dependencies.” | Không thấy code static, plugins loaded qua `dlopen` và dependencies của source graph. |
| “`ldd` an toàn với mọi untrusted binary.” | Một số đường thực thi có thể rủi ro; ưu tiên phân tích tĩnh an toàn. |
| “Một `go.sum` line tức module đó được dùng trong final executable.” | Không nhất thiết; cần build info/provenance và thực tế linked code. |
| “`pip freeze` trên laptop là inventory production.” | Phản ánh đúng interpreter/environment đang chạy, có thể khác image. |
| “Một JAR application không có thư viện ngoài.” | Fat JAR/JNI có thể bundle nhiều libraries; JRE và OS packages vẫn có. |
| “Build stage và final runtime stage có cùng package list.” | Multi-stage copy chọn lọc; hai artifacts khác nhau. |
| “Xóa GCC ở layer sau khiến bytes layer cũ biến mất.” | Layered image có thể còn blobs chứa bytes cũ. |
| “Image nhỏ hơn luôn có ít CVE hơn.” | Không suy ra chỉ từ size; cần inventory/scan và context. |
| “SBOM là vulnerability report.” | SBOM là bản kê; CVE report đối chiếu inventory với advisory DB tại thời điểm scan. |
| “Một SBOM tự chứng minh artifact sạch malware.” | Không; cần threat modeling, provenance, tests và security assessment. |
| “Một công cụ báo 200 packages là luôn đúng hơn công cụ báo 180.” | Có thể khác coverage/false positives/duplicates. |
| “Scanner không nhận diện package thì coi package an toàn.” | Đó là UNKNOWN/coverage gap. |
| “Scan image theo tag ở CI là đủ cho deployment nhiều ngày sau.” | Tag mutable; phải ràng buộc evidence với exact digest. |
| “Docker image ID luôn là registry index digest.” | Image ID thường gắn config; registry image reference thường chỉ manifest/index digest. |
| “Một index digest nghĩa mỗi kiến trúc chứa cùng bytes.” | Child manifests có binary/packages khác theo platform. |
| “Scan AMD64 tức scan mọi architecture trong index.” | Phụ thuộc scanner behavior; cần xác nhận per-platform coverage. |
| “Attestation descriptor `unknown/unknown` là CPU mới.” | Có thể là metadata/provenance, không phải runnable image. |
| “Có signature nghĩa component versions chính xác.” | Signature xác nhận subject/identity theo trust policy, không tự sửa inventory sai. |
| “CVE mới làm image digest đổi.” | Advisory database đổi, artifact không nhất thiết đổi. |
| “Không còn CVE HIGH nên image có thể chạy privileged.” | Image CVE scan không thay runtime least privilege/host hardening. |
| “Kernel CVE chắc có trong image SBOM.” | Host kernel/runtime phải được inventory và patch riêng. |
| “Chỉ cần quét lần đầu; digest không đổi thì rủi ro không đổi.” | CVE/advisories và exploit intelligence thay đổi theo thời gian. |
| “File SBOM `.json` nào cũng tuân thủ SPDX/CycloneDX.” | Cần validate schema/version. |
| “Copy image sang registry khác luôn giữ digest.” | Nếu transform bytes/media type, digest có thể đổi; cần verify. |
| “Copy image sang registry khác luôn đổi digest.” | Content-preserving copy có thể giữ digest. |
| “Đã lưu SBOM tức có thể rollback image.” | Còn cần registry artifact/child blobs/attestations, configs và compatibility. |

## 38. Checklist vận hành và review chất lượng

### 38.1. Scope và image identity

- [ ] Đã xác định service owner, source commit và build job.
- [ ] Đã xác nhận registry/repository và top-level manifest/index digest.
- [ ] Đã phân biệt tag mutable với immutable content reference.
- [ ] Đã ghi OS/architecture/variant và child digest mỗi deployment platform.
- [ ] Đã nhận diện image final runtime, không nhầm builder stage.
- [ ] Đã ghi base image digest và child platform dependency.
- [ ] Đã kiểm tra image config metadata và không in secrets.
- [ ] Đã biết source inventory là registry, local daemon, archive hay source tree.
- [ ] Đã ghi tool version, scan/analyzer mode và timestamp UTC.

### 38.2. OS package inventory

- [ ] Đã nhận diện distro ID, ID_LIKE và VERSION_ID khi có.
- [ ] Đã xác định package manager DB: dpkg/RPM/APK hoặc absence.
- [ ] Có exact binary package names và versions.
- [ ] Có epochs/vendor revision/architecture khi áp dụng.
- [ ] Có source package/vendor advisory mapping nếu xác định được.
- [ ] Không nhầm APT cache với installed packages.
- [ ] Không suy rằng thiếu package manager CLI nghĩa zero packages.
- [ ] Có manual review khi package DB thiếu hoặc không đáng tin.
- [ ] Đã đối chiếu file ownership của native libs khi cần.

### 38.3. Application dependencies và native files

- [ ] Đã kiểm source manifests và lockfiles.
- [ ] Đã phân biệt direct và transitive dependencies.
- [ ] Đã kiểm installed dependencies trong final image rootfs.
- [ ] Đã xem bundler/fat JAR/repacked artifact khi dùng.
- [ ] Đã kiểm Python virtualenv/interpreter path.
- [ ] Đã kiểm Node.js native addons, wheels/JNI/FFI khi có.
- [ ] Đã đánh giá Go static modules hoặc Rust/C/C++ linkage.
- [ ] Đã tìm vendored binaries/libraries không thuộc distro packages.
- [ ] Đã ghi những libraries chỉ thấy qua build/source và confidence.
- [ ] Đã không đưa production secrets vào inventory outputs.

### 38.4. SBOM và vulnerability policy

- [ ] SBOM thuộc đúng final artifact digest và platform.
- [ ] SPDX/CycloneDX schema version phù hợp pipeline.
- [ ] Package names, versions, PURL/CPE được chuẩn hóa đúng ecosystem.
- [ ] Duplicates/collisions được phân tích theo location/source.
- [ ] Unknown components không bị tính là PASS.
- [ ] Distro vendor backports được xét khi triage CVE.
- [ ] Scanner và vulnerability DB versions/timestamps được lưu.
- [ ] Có evidence per-platform trong multi-platform index.
- [ ] License coverage và obligations được review phù hợp.
- [ ] SBOM/scan/provenance gắn cùng release identity.
- [ ] Có ràng buộc chữ ký/trusted CI khi policy yêu cầu.
- [ ] Có kế hoạch re-scan khi advisory DB đổi, kể cả khi digest chưa đổi.

### 38.5. Production delivery và incident response

- [ ] Dockerfile base digest được pin/update có kiểm soát.
- [ ] Build pipeline có inventory cho final image, không chỉ source.
- [ ] Pod/Deployment reference được pin đúng artifact đã duyệt.
- [ ] Runtime image ID được quan sát theo node/platform.
- [ ] Có giám sát package/security drift theo artifact versions.
- [ ] Container runtime vẫn được hạn quyền, seccomp và network policies.
- [ ] CVE của host kernel/container runtime có owner riêng.
- [ ] Registry retention giữ đủ active/rollback digests và blobs.
- [ ] Có asset mapping image digest → services/namespaces/nodes.
- [ ] Có change review và owner/deadline cho remediation/exception.
- [ ] Có runbook truy vết component/CVE/source compromise.
- [ ] Có đánh giá riêng trường hợp inventory coverage không đầy đủ.

## 39. Câu hỏi ôn tập kèm đáp án ngắn

1. **Component inventory là gì?** Quá trình nhận diện/chuẩn hóa thành phần phần mềm và quan hệ trong một artifact, với evidence/source rõ.
2. **Vì sao Dockerfile không đủ làm inventory?** Base images, transitive dependencies và runtime/bundled binaries không nhất thiết được nêu trực tiếp.
3. **Direct dependency là gì?** Thư viện được project khai báo trực tiếp.
4. **Transitive dependency là gì?** Thư viện được kéo vào qua một dependency khác.
5. **Declared và installed có giống nhau?** Không, resolver/build/runtime có thể thay.
6. **Bản kê từ `npm ls` trên builder có chứng minh final image mang toàn bộ packages không?** Không.
7. **Package manager của Debian/Ubuntu là gì?** dpkg database và APT frontend.
8. **Package manager database của Alpine nằm thường ở đâu?** `/lib/apk/db/installed`.
9. **RPM NEVRA đại diện gì?** Name, Epoch, Version, Release, Architecture.
10. **Vì sao cần distro release khi matching CVE?** Vendor backport/fix streams khác upstream.
11. **APT cache lists có phải installed DB không?** Không.
12. **`apk` architecture `aarch64` thường tương ứng OCI architecture nào?** `arm64`.
13. **Image `scratch` có thể có dependency không?** Có, nhất là static/vendored code trong executable.
14. **Nếu không có `dpkg-query` trong distroless thì làm gì?** Scan filesystem từ bên ngoài và dùng build/binary evidence.
15. **`readelf -d` giúp phát hiện gì?** Dynamic metadata như `NEEDED` libraries khi binary có.
16. **`readelf -d` có tìm tất cả static modules không?** Không.
17. **Vì sao cần thận trọng với `ldd` trên binary lạ?** Có rủi ro liên quan thực thi/loader; ưu tiên static analysis tool.
18. **`go version -m` cho biết gì?** Go build/module information nếu binary có metadata tương ứng.
19. **`go.sum` có chứng minh module linked vào final app không?** Không.
20. **`pip freeze` có phạm vi nào?** Environment của Python interpreter đang dùng.
21. **Vì sao `package-lock.json` khác image SBOM?** Lockfile giải quyết dependency graph, SBOM image còn có OS/runtime/native/bundled components.
22. **Fat JAR có thể che dependency names không?** Có, nhất là khi shaded/repackaged.
23. **Native addon Node/Python có thể khác theo ARM64/AMD64?** Có, do binary ABI/platform.
24. **PURL dùng để làm gì?** Chuẩn hóa danh tính package theo ecosystem/namespace/name/version/qualifiers.
25. **CPE có thể cho false positive không?** Có, đặc biệt mapping upstream vs distro/vendor packages.
26. **Một component name đủ để quyết định CVE?** Không; cần version, distro release, origin và architecture.
27. **SBOM khác vulnerability report chỗ nào?** SBOM mô tả components; report đối chiếu với advisory DB.
28. **SPDX và CycloneDX là gì?** Hai hệ chuẩn mô tả SBOM và related metadata.
29. **Có SBOM thì image chắc không có malware?** Không.
30. **Hai scanners báo package count khác nhau có nghĩa tool nào sai?** Cần phân tích scope/analyzer/evidence, không thể kết luận từ count.
31. **Syft hỗ trợ mục tiêu gì?** Catalog components và tạo SBOM cho artifacts được hỗ trợ.
32. **Trivy/Grype chủ yếu bổ sung gì?** Vulnerability matching/policy evidence cho images/SBOM.
33. **Scanner báo không nhận diện file vendor thì status gì?** UNKNOWN/MANUAL_REVIEW theo policy.
34. **Một top-level index digest có thể có nhiều child manifests?** Có.
35. **Có thể dùng SBOM AMD64 để xác nhận ARM64 không?** Không mặc định.
36. **Docker image ID luôn bằng manifest digest?** Không, thường config vs registry manifest/index.
37. **Nếu một package đã patch theo Debian advisory nhưng upstream version cũ, xử lý sao?** Đối chiếu vendor revision/advisory và scanner detection.
38. **Gói chỉ có trong builder stage có tự ảnh hưởng runtime CVE inventory?** Không mặc định, nhưng vẫn là build supply-chain dependency.
39. **`RUN rm gcc` sau một layer cài gcc có xóa bytes layer trước không?** Không tự động.
40. **Vì sao snapshot/lockfiles quan trọng?** Giúp tái tạo/giải thích dependency resolution và base changes.
41. **Một image có digest cố định còn cần re-scan không?** Có, advisory database có thể đổi.
42. **Có CVE mới thì image digest tự đổi không?** Không.
43. **Package có trong image nghĩa vuln code chắc reachable?** Không; cần exploitability và deployment context.
44. **Có thể giảm rủi ro bằng cách chỉ thay tên package trong SBOM?** Không, phải xử lý artifact/phần mềm thật.
45. **`:latest` có bảo đảm image version mới nhất không?** Không, là mutable tag.
46. **Nếu scan D1 và deploy tag trỏ D2, report D1 có đủ không?** Không.
47. **Nếu scanner database lỗi tải, có nên coi PASS không?** Không, UNKNOWN/blocked.
48. **Một SBOM không ghi artifact digest có dùng production gate chắc chắn không?** Không đủ nếu không có linked subject đáng tin.
49. **Khi mirror image sang registry khác digest có thể thay không?** Có nếu bytes/representation bị transform.
50. **Rollback chỉ cần SBOM hay cần image blobs?** Cần artifact/index/children/blobs còn khả dụng và compatibility.
51. **Dùng image scanner có thay quyền Pod securityContext không?** Không; inventory không thay runtime hardening.
52. **Host kernel CVE có nằm mặc định trong image SBOM không?** Không.
53. **Các bước cơ bản khi có CVE nghiêm trọng?** Xác định component/digest/platform, verify advisory, triage impact, rebuild/patch hoặc áp control, retest/redeploy.
54. **Vì sao gắn owner vào package findings?** Để có trách nhiệm cập nhật, review exception và theo dõi SLA.
55. **Đâu là thông điệp trung tâm?** Kiểm kê đúng **artifact cuối, đúng platform, đúng nguồn và đủ coverage**, rồi dùng evidence để quản lý rủi ro.

## 40. Nguồn tham khảo và tổng kết

Các nguồn chính thức để kiểm chứng công cụ và schema theo **phiên bản đang sử dụng**. Khi làm production, cần đối chiếu docs thực tế của distro/runtime/scanner và tránh sao chép các phiên bản package trong bài như thể chúng còn hiện hành:

- [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifest, index, config và layer descriptors.
- [OCI Image Index Specification](https://github.com/opencontainers/image-spec/blob/main/image-index.md) — platform mapping của multi-architecture images.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry content-addressed objects và digest references.
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — builder vs final runtime content.
- [Docker — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/) — AMD64/ARM64, builder/emulation/cross compile.
- [Docker Buildx — imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/) — đọc image index và child manifests.
- [Docker — Image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — config, ID, RepoDigests.
- [Debian — dpkg-query manual](https://manpages.debian.org/stable/dpkg/dpkg-query.1.en.html) — package status, versions, architecture.
- [Debian — Debian Policy, versioning](https://www.debian.org/doc/debian-policy/ch-controlfields.html#version) — epoch, upstream version và revision.
- [RPM — Query format](https://rpm.org/docs/latest/manual/queryformat.html) — RPM database/query format, NEVRA-related metadata.
- [Alpine Linux — APK Package Manager](https://wiki.alpinelinux.org/wiki/Alpine_Package_Keeper) — APK installed packages và versioning.
- [Node.js — npm ls CLI](https://docs.npmjs.com/cli/commands/npm-ls/) — installed dependency tree.
- [Python — pip list](https://pip.pypa.io/en/stable/cli/pip_list/) — installed distributions trong environment.
- [Python — pip inspect](https://pip.pypa.io/en/stable/cli/pip_inspect/) — Python environment metadata.
- [Maven Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html) — Maven dependency tree.
- [Gradle — Inspecting dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html) — runtime dependency graph.
- [Go — Modules reference](https://go.dev/ref/mod) — module graph, sums và version selection.
- [Go — go version -m](https://pkg.go.dev/cmd/go#hdr-Print_Go_version) — embedded Go binary build info.
- [Cargo — Cargo metadata](https://doc.rust-lang.org/cargo/commands/cargo-metadata.html) — Rust package graph metadata.
- [Package URL Specification](https://github.com/package-url/purl-spec) — PURL identifiers.
- [CPE Naming Specification](https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nistir7695.pdf) — product naming (cần thận trọng khi match ecosystem).
- [SPDX Specification](https://spdx.dev/specifications/) — SBOM metadata, packages và relationships.
- [CycloneDX Specification](https://cyclonedx.org/specification/overview/) — BOM components/dependency inventory.
- [Anchore Syft](https://github.com/anchore/syft) — package inventory và SBOM generation.
- [Anchore Grype](https://github.com/anchore/grype) — vulnerability analysis từ image/SBOM.
- [Trivy Documentation](https://trivy.dev/latest/docs/) — image vulnerability/SBOM scanning theo modes.
- [NIST National Vulnerability Database](https://nvd.nist.gov/) — CVE reference data, không thay distro vendor advisories.
- [OSV.dev](https://osv.dev/) — vulnerability database cho OSS ecosystems.
- [SLSA Framework](https://slsa.dev/) — build provenance và supply-chain assurance.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — bảo mật container xuyên build/runtime.

### 40.1. Mô hình tư duy cần giữ

```text
SOURCE: dependency manifests + lockfiles + compiler/builder inputs
   ↓
BUILD: base image digest + OS packages + transitive dependencies
   ↓
FINAL OCI IMAGE: manifest/index digest + rootfs + binary/config
   ↓
INVENTORY: OS packages + language packages + native/static/vendor libs
   ↓
SBOM: identifiers, versions, relationships, location and platform
   ↓
ASSESS: CVE/vendor patch status + license + policy coverage
   ↓
PROMOTE: test/scan/attest/sign đúng artifact digest
   ↓
RUNTIME: observe deployed digest, drift, patch needs và IR scope
```

### 40.2. Ba nguyên tắc cốt lõi

**Thứ nhất, kiểm kê cái đang được triển khai.** Dependency source graph, builder toolchain và final image rootfs đều quan trọng nhưng không thay thế lẫn nhau. Bản kê phục vụ vulnerability assessment production phải gắn với final image digest/platform đã được duyệt.

**Thứ hai, không biến sự thiếu dữ liệu thành kết quả an toàn.** Một distroless image không có dpkg DB, một Go binary tĩnh không có linked `.so`, hoặc một scanner chỉ nhận diện AMD64 **không đồng nghĩa** không tồn tại dependency/CVE khác. Cần nhiều nguồn evidence và trạng thái UNKNOWN/MANUAL_REVIEW rõ ràng.

**Thứ ba, inventory là một quá trình liên tục.** Khi dependency thay đổi hoặc có CVE/advisory mới, phải đối chiếu SBOM/digest đang chạy, cập nhật base hoặc app đúng cách, rebuild, scan, test, verify provenance và theo dõi rollout.

**Kết luận:** kiểm kê gói hệ điều hành và thư viện ứng dụng không chỉ là chạy `dpkg-query`, `rpm -qa` hay `apk info` rồi lưu một danh sách. Công việc đầy đủ là **xác định đúng artifact → tìm và chuẩn hóa OS packages, application libraries, native/static/vendor components → ghi source/coverage và platform → tạo SBOM có truy vết → đối chiếu CVE/license theo vendor context → ràng buộc CI/CD/deployment theo digest → tiếp tục giám sát, cập nhật và ứng phó sự cố**. Đây là nền tảng để DEVSECOPS_CONTAINER_SECURITY chuyển từ “đoán image chứa gì” sang quản trị chuỗi cung ứng container bằng bằng chứng có thể kiểm toán.








