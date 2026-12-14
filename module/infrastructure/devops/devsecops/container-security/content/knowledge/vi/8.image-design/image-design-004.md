# Image tối giản, distroless và scratch

> **Chương:** Thiết kế image  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY  
> **Trọng tâm:** Thiết kế container image có runtime filesystem nhỏ, ít thành phần không cần thiết, nguồn gốc kiểm chứng được và vẫn bảo đảm tính đúng đắn, khả năng vận hành, cập nhật, phát hiện lỗ hổng.

## Mục tiêu học tập

Sau khi học, người học có thể:

1. Phân biệt **image nhỏ**, **image tối giản**, **distroless** và **`scratch`**, thay vì đồng nhất “ít MB” với “an toàn”.
2. Giải thích attack surface đến từ shell, package manager, runtime libraries, công cụ quản trị, dynamic linker, cấu hình hệ thống và quyền của tiến trình; biết đâu là rủi ro thực, đâu là giả định thiếu căn cứ.
3. Đọc Dockerfile đa giai đoạn (**multi-stage build**), tách build dependencies khỏi runtime và kiểm soát base image, version, digest, nguồn package.
4. Xác định chương trình có cần thư viện động (`glibc`/`musl`), các shared objects, thư viện C qua CGO/FFI, chứng chỉ CA, dữ liệu timezone, `/etc/passwd`, DNS resolver, thư mục ghi hay không.
5. Tạo và kiểm thử một HTTP service Go không dùng C dependencies chạy trên `scratch` hoặc distroless; cấu hình non-root, port cao, filesystem read-only và tín hiệu shutdown phù hợp.
6. Lựa chọn image runtime phù hợp cho Go, Java, Node.js, Python, .NET và các ứng dụng có native extensions thay vì áp dụng `scratch` bằng mọi giá.
7. Áp dụng SBOM, vulnerability scanning, image signing, provenance, digest pinning, cập nhật CVE, policy CI/CD và Kubernetes để bảo vệ chuỗi cung ứng.
8. Thiết kế quy trình debug, quan sát, rollback và xử lý sự cố khi production image không có shell hoặc package manager.

## 1. Bối cảnh: image là một phần của phòng vệ nhiều lớp

Một container image là artifact gồm các lớp filesystem, cấu hình image (entrypoint, environment, user, working directory, v.v.) và nội dung chương trình. Khi triển khai, container runtime tạo tiến trình dựa trên image đó, cung cấp namespaces, cgroups, mounts, network và các chính sách khác. Image **không mang theo một kernel Linux độc lập** trong mô hình Linux container thông thường; kernel vẫn đến từ host.

Một image có thể chứa:

- Chương trình ứng dụng.
- Trình thông dịch hoặc máy ảo ngôn ngữ (`python`, `node`, Java runtime, .NET runtime).
- Runtime libraries (`libc`, thư viện mã hóa, DNS, cơ sở dữ liệu client).
- Shell, package manager, công cụ chẩn đoán (`sh`, `bash`, `curl`, `wget`, `apt`, `apk`).
- File cấu hình, CA certificates, timezone data, resolver configuration.
- Tài khoản/group metadata và permission/ownership trên filesystem.
- Nội dung dư từ quá trình build, cache, tài liệu, test files — thậm chí secret nếu quá trình build sai.

Nếu chỉ cần chạy một HTTP server, việc để compiler, git, package manager, shell và hàng nghìn file không sử dụng trong image production thường làm tăng khối lượng phải quản lý và các điểm có thể bị lạm dụng sau khi ứng dụng bị chiếm.

### 1.1. Mô hình từ nguồn tới runtime

```mermaid
flowchart TD
  SRC["Source code + lockfile + build recipe"]
  B["Builder image: compiler, tools, dependencies"]
  OUT["Artifact: binary / application bundle"]
  R["Runtime image: app + các phụ thuộc bắt buộc"]
  OCI["Registry: digest, signature, SBOM, provenance"]
  D["Container process: non-root, policy, limits"]
  K["Host: kernel, OCI/CRI runtime, node agents"]
  SRC --> B --> OUT --> R --> OCI --> D --> K
```

Sơ đồ mang tính mô hình hóa quy trình, không phải mọi lần gọi system call của app đều đi qua registry hoặc runtime daemon. Khi chạy, tiến trình thường gọi trực tiếp vào kernel host theo quyền được cấp.

**Một image tối giản không tự khắc phục lỗ hổng kernel, runtime hoặc sai cấu hình Pod.** Cần kết hợp scan image/SBOM, ký và xác minh artifact, RBAC/registry, secrets, least privilege, seccomp/LSM, NetworkPolicy, node patching và runtime monitoring.

### 1.2. Vì sao “image nhỏ hơn = bảo mật tốt hơn” là lập luận chưa đủ?

Giảm thành phần không cần thiết **có thể** giảm số thư viện/package cần cập nhật và công cụ sẵn có cho kẻ tấn công. Tuy vậy:

1. Một binary ứng dụng nhỏ nhưng có RCE vẫn nguy hiểm.
2. Một binary liên kết tĩnh có thể nhúng thư viện dễ bị ảnh hưởng mà scanner chỉ dựa trên OS packages không nhận diện hết.
3. Một image không có shell không chặn được attacker chạy code qua interpreter, thư viện hoặc đường RCE khác.
4. Image thiếu CA certificates hoặc timezone có thể làm dịch vụ TLS/thời gian lỗi, ảnh hưởng availability và thậm chí thúc đẩy workaround không an toàn.
5. Một base image có tên “minimal” nhưng lâu không được cập nhật có thể kém an toàn hơn base lớn hơn nhưng được vá và kiểm chứng tốt.
6. Không có package manager khiến hotfix tùy tiện khó hơn, **nhưng** hệ thống vẫn phải có đường rebuild/redeploy cập nhật.

Mục tiêu thiết kế là **tối thiểu hóa thành phần không cần cho chức năng, đồng thời giữ tính tương thích, cập nhật được, quan sát được và có thể khôi phục**.

## 2. Định nghĩa: minimal, distroless và scratch

### 2.1. Image “minimal” là một mục tiêu thiết kế, không phải định dạng OCI riêng

“Minimal image” thường chỉ image giữ **ít thành phần nhất có thể** để chạy workload đã xác định, nhưng không có một tiêu chuẩn toàn cầu quy định image dưới bao nhiêu MB mới là minimal. Có thể bắt đầu từ bản phân phối nhỏ như Alpine hoặc một runtime-only image trên Debian/Ubuntu, rồi loại bỏ gói không cần thiết.

Image minimal **có thể vẫn chứa shell và package manager**, tùy lựa chọn. Ví dụ Alpine thường có BusyBox shell và `apk`; vì thế Alpine nhỏ không đồng nghĩa với distroless.

### 2.2. Distroless: runtime filesystem không mang một bộ hệ điều hành quản trị đầy đủ

**Distroless** mô tả cách đóng gói image tập trung vào ứng dụng và những thành phần cần để **chạy**, thường **không có shell hoặc package manager**. Các dòng image distroless khác nhau có thể phục vụ:

- Binary tĩnh.
- Binary động cần `glibc` và các thư viện hệ thống.
- Java runtime, Node.js runtime, Python runtime hoặc một môi trường ngôn ngữ chuyên biệt (tùy sản phẩm/tập tag được công bố).

Một distroless image vẫn có thể chứa một số file hệ thống, thư viện, certificates và metadata tài khoản. Không được hiểu “distroless” là “không có distro”, “không có OS CVE” hoặc “mọi app đều chạy được”.

Ví dụ hệ sinh thái Google Distroless có các dòng như `static`, `base`, `cc` cùng biến thể `nonroot` trên nền Debian; tag, nền phân phối và phiên bản có thể thay đổi. **Kiểm tra trang chính thức và digest thực tế** khi chọn trong dự án.

### 2.3. `scratch` là image gốc rỗng trong Dockerfile

`FROM scratch` là chỉ thị cho build stage không lấy filesystem từ base image. Nó **không** là tên package Debian/Alpine hay một image runtime có sẵn các tiện ích. Stage final chỉ có **những file bạn chủ động `COPY` hoặc tạo trong quá trình build**.

Ví dụ:

```dockerfile
FROM scratch
COPY --from=builder /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

Đoạn trên là **fragment**, không xây được nếu chưa có stage `builder`. Nó hoạt động chỉ khi `/server` và các dependency runtime đáp ứng điều kiện chạy trong filesystem gần như rỗng.

Một binary liên kết động mà cần `/lib64/ld-linux-x86-64.so.2` hoặc `libc.so.6` sẽ không tự hoạt động trong `scratch` nếu các file tương ứng vắng mặt, dù file executable đã `COPY` đúng vị trí.

### 2.4. Bảng so sánh

| Đặc điểm | Minimal có distro (ví dụ Alpine) | Distroless phù hợp workload | `scratch` |
|---|---|---|---|
| File hệ thống mặc định | Có một phần công cụ/userland của distro | Chỉ những thành phần runtime mà dòng image cung cấp | Hầu như không có file ban đầu |
| Shell | Thường có, ví dụ BusyBox `sh` | Thường **không có** ở biến thể production | Không có trừ khi bạn tự copy |
| Package manager | Có thể có, ví dụ `apk` | Thường không có | Không có |
| Thư viện động | Theo distro, Alpine thường dùng musl | Theo dòng image (có/không glibc và thư viện bổ sung) | Tự cung cấp nếu ứng dụng cần |
| CA certs/timezone | Tùy package được cài | Tùy nhà phát hành/dòng image | Phải chủ động cung cấp nếu cần |
| Image footprint | Thường nhỏ hơn full distro | Thường chỉ mang runtime cần thiết | Chỉ file copy vào + metadata |
| Debug bằng `sh`/`apt` trong container | Có thể thực hiện tùy image và policy | Thường không | Không |
| Có thể chạy non-root | Có | Có; nhiều dòng có variant nonroot | Có, bằng `USER <numeric UID>:<numeric GID>` |
| Tự động an toàn tuyệt đối | Không | Không | Không |
| Phù hợp ứng dụng | Cần userland/tool/library nhỏ | Biết rõ phụ thuộc runtime và có quy trình debug ngoài image | Binary tĩnh, hoặc tập file runtime được đóng gói có chủ đích |

**Đừng chọn image chỉ theo kích thước.** Khi khác backend build, kiến trúc, libc, tar compression hay layer sharing, kích thước hiển thị có thể không phản ánh đúng mức rủi ro hoặc chi phí thực tế.

### 2.5. Khi nào chọn loại nào?

```mermaid
flowchart TD
  A["Ứng dụng đã biết rõ runtime dependencies?"]
  B{"Có thể đóng gói binary Linux tĩnh?"}
  C["Thử scratch hoặc distroless static"]
  D{"Cần libc/runtime/ngôn ngữ động?"}
  E["Chọn distroless phù hợp hoặc runtime-only image"]
  F["Chọn minimal distro được hỗ trợ, loại bỏ phần dư"]
  G["Kiểm chứng TLS, DNS, timezone, user, filesystem, SLO, SBOM"]
  A --> B
  B -->|"Có"| C --> G
  B -->|"Không"| D
  D -->|"Có"| E --> G
  D -->|"Chưa rõ / cần tooling đặc biệt"| F --> G
```

Đây là sơ đồ ra quyết định kỹ thuật, không phải quy định “Go luôn scratch, Python luôn Alpine”. Một ứng dụng Go có CGO hoặc dùng thư viện native có thể cần `glibc`/`musl`; một ứng dụng Python có thể cần C extensions và runtime Python; một service nhỏ vẫn có thể cần chứng chỉ và timezone.

## 3. Attack surface và những gì cần loại khỏi runtime image

### 3.1. Thành phần tồn tại nhưng app không cần

| Nhóm | Ví dụ | Vì sao nên cân nhắc loại bỏ? |
|---|---|---|
| Build toolchain | Compiler, linker, headers, make, git | Không cần khi app đã build; có thể bị lạm dụng và tăng số gói phải vá |
| Package manager | `apt`, `apk`, `dnf` | Production image nên là artifact bất biến, không tự sửa bằng package manager |
| Shell và debugging tools | `bash`, `sh`, `curl`, `wget`, `netcat` | Tăng công cụ sẵn có nếu attacker có code execution; nhưng vắng mặt không loại RCE |
| Build metadata | Source, test data, cache, build temp, docs dư | Có thể chứa đường dẫn, thông tin nội bộ hoặc dữ liệu không cần |
| Credentials | `.npmrc`, SSH keys, cloud tokens, `.docker/config.json` | Có thể làm lộ bí mật từ image layers/history/registry |
| Runtime không dùng | Các gói ngôn ngữ, CLI, database drivers, optional modules | Tăng bề mặt dependency và CVE |
| File cấp quyền rộng | SUID/SGID binary, capabilities không cần | Có thể mở đường leo quyền trong container/host tùy cấu hình |

Không nên loại bỏ một thành phần nếu app **thật sự cần** để duy trì tính đúng đắn. Ví dụ CA certificates là dữ liệu công khai nhưng cần cho TLS trust; xóa chúng có thể khiến ứng dụng mất xác thực server.

### 3.2. Mô hình đe dọa thực tế

Giả sử HTTP API có lỗi RCE và attacker được chạy code với quyền ứng dụng.

1. **Có shell/tooling:** attacker có thể dùng công cụ sẵn có, nhưng hiệu quả khai thác vẫn phụ thuộc quyền filesystem/network, seccomp, capabilities và các lớp khác.
2. **Không có shell:** một số kỹ thuật “post-exploitation bằng shell” khó tiện lợi hơn, nhưng attacker vẫn có thể sử dụng chức năng của interpreter, tải payload theo điều kiện mạng, gọi syscall hoặc khai thác lỗi trong code đã có.
3. **Image chạy UID 0:** rủi ro lạm dụng quyền trong container có thể tăng dù root container không luôn tương đương host root.
4. **Image non-root + read-only rootfs + drop ALL:** giảm phạm vi ghi file và thao tác kernel nhưng không làm lỗi RCE biến mất.
5. **Network egress quá rộng:** attacker có thể gửi dữ liệu ra ngoài bằng các đường network hợp lệ, bất kể có shell hay không.

Tối giản image là **một lớp giảm bề mặt tấn công**. Phải kết hợp bảo mật ứng dụng, secret isolation, identity/RBAC và network policy.

### 3.3. Dữ liệu nhạy cảm trong layer đã xóa vẫn có thể tồn tại

Ví dụ thiết kế xấu:

```dockerfile
# KHÔNG sử dụng: chỉ để minh họa lỗi.
FROM alpine:3.21
COPY secret-token.txt /tmp/secret-token.txt
RUN do-something-with-secret
RUN rm /tmp/secret-token.txt
```

Mặc dù final filesystem không còn `/tmp/secret-token.txt`, **layer trước đó vẫn có thể giữ dữ liệu** trong image history/content store, nếu secret đã được `COPY` vào layer. Việc xóa trong layer sau **không đảo ngược** việc đưa secret vào layer trước.

**Cách đúng:** không đưa secret vào build context/layer; với BuildKit dùng cơ chế secret mounts thích hợp cho build-time credential, và chứng minh secret không tồn tại trong final artifact/logs/provenance. Secret runtime được cấp qua hệ thống quản lý secrets/identity, không hardcode vào Dockerfile.

## 4. Cốt lõi kỹ thuật: ELF, linking và phụ thuộc runtime

### 4.1. Binary tĩnh và binary động

Một binary ELF trên Linux có thể:

- **Liên kết tĩnh (static):** nhiều phần code thư viện được tích hợp vào executable, không đòi hỏi những shared libraries cụ thể ở runtime cho đường thực thi đã build (nhưng còn cần các file dữ liệu và chức năng kernel).
- **Liên kết động (dynamic):** ELF có thể chứa `PT_INTERP` chỉ định dynamic loader, và bảng dependency `DT_NEEDED` cho shared libraries. Khi runtime không tìm thấy loader/library, tiến trình thất bại trước hoặc trong khi chạy.

Ví dụ các lệnh kiểm tra **trên máy builder/lab**, không phải trong image `scratch`:

```bash
# Trên môi trường Linux có binutils/file/ldd theo distro:
file ./server
readelf -l ./server | grep -A1 INTERP || true
readelf -d ./server | grep NEEDED || true
ldd ./server || true
```

**Giới hạn đọc kết quả:**

- Không có `PT_INTERP` và không có `DT_NEEDED` là dấu hiệu phù hợp với static linking, nhưng vẫn cần test executable trên đúng runtime/kiến trúc và các phụ thuộc file dữ liệu.
- `ldd` có thể trả “not a dynamic executable” cho binary tĩnh hoặc có cách hoạt động khác theo distro. **Không chạy `ldd` trên executable không tin cậy**: một số triển khai có thể thực thi code trong quá trình phân tích. Dùng `readelf`/`objdump` trên artifact đáng ngờ là lựa chọn an toàn hơn.
- Một ELF được build cho `aarch64` không chạy trên host `x86_64` nếu thiếu môi trường phù hợp. Kiểm tra `GOOS/GOARCH` hoặc target triple/ABI.
- Với image distroless, không có shell để chạy các lệnh này; kiểm tra ở **builder, CI hoặc môi trường debug được kiểm soát**.

### 4.2. `glibc` so với `musl`

| Nội dung | Hệ sinh thái glibc (ví dụ Debian-based) | Hệ sinh thái musl (ví dụ Alpine-based) |
|---|---|---|
| libc phổ biến | GNU libc | musl libc |
| Dynamic loader/library path | Theo ABI và kiến trúc glibc | Theo ABI và kiến trúc musl |
| Native extension | Có thể phụ thuộc `glibc` và GNU-specific behavior | Có thể cần build cho musl hoặc tương thích riêng |
| Debug lỗi | Cần đối chiếu toolchain, shared libraries và ABI | Cần đối chiếu tương tự, không mặc nhiên thay glibc được |
| Lựa chọn image | Ưu tiên khi binary cần glibc/system libraries tương ứng | Phù hợp khi toolchain và dependency hỗ trợ musl |

Không copy một binary xây với `glibc` sang Alpine rồi giả định chạy được chỉ vì image Alpine nhỏ. Có những giải pháp tương thích, nhưng phải đánh giá theo ứng dụng/ABI. Tương tự không dùng `scratch` cho binary động mà không cung cấp toàn bộ linker/dependency phù hợp.

### 4.3. Go, CGO và static linking

Trong Go, `CGO_ENABLED=0` thường giúp tạo executable chỉ dùng Go runtime và không link C libraries cho ứng dụng thuần Go, khi dependencies cho phép. Nhưng:

- Nếu dependency yêu cầu CGO (ví dụ wrapper native), build có thể thất bại hoặc tính năng khác đi.
- Dùng `GOOS=linux`, `GOARCH=amd64/arm64` phù hợp target.
- Go TLS clients vẫn cần **trusted root certificates** để xác thực server, dù binary thuần Go.
- DNS resolution qua pure Go resolver có khác biệt tiềm tàng so với `glibc`/NSS; test trong môi trường Kubernetes thực.
- `os/user`/user lookup và timezone có thể cần xử lý khi không có `/etc/passwd`, `/etc/group`, `/usr/share/zoneinfo`.

**Không ép CGO=0 bằng mọi giá** nếu làm ứng dụng mất chức năng quan trọng; thay vì thế chọn distroless/runtime base có thư viện cần thiết.

### 4.4. Rust, C/C++, Java, Node.js, Python và .NET

| Ngôn ngữ/hệ sinh thái | Đường triển khai phổ biến | Cảnh báo |
|---|---|---|
| Go thuần Go | Static Linux binary có thể chạy trên `scratch`/distroless static | Cần CA/timezone/file permissions theo chức năng |
| Rust | Binary liên kết tĩnh theo target phù hợp, ví dụ musl trong trường hợp hỗ trợ | Native libs, OpenSSL, allocator và target khác có thể làm phát sinh shared libs |
| C/C++ | Có thể dùng static nhưng phải kiểm tra libc, NSS, licensing, native libs | Không mặc nhiên static đầy đủ; `dlopen`/plugins có thể cần runtime files |
| Java | JRE runtime-only hoặc distroless Java phù hợp | `scratch` không tự có JVM; cần CA, timezone, font/native libs theo app |
| Node.js | Node runtime-only hoặc distroless Node phù hợp | Interpreter và native modules phải đúng OS/libc/arch |
| Python | Python runtime-only/distroless Python phù hợp | Interpreter, wheels/C extensions, stdlib, CA/tz, locale |
| .NET | Runtime-deps/chiseled/distroless variant phù hợp; native AOT khi tương thích | Không phải mọi ứng dụng .NET đều publish AOT/static được |

Với mọi ngôn ngữ, quyết định phải dựa trên **dependency analysis và thực nghiệm**, không chỉ dựa vào lời quảng cáo “image slim”.

## 5. Nguyên tắc thiết kế image production tối giản

### 5.1. Định nghĩa chính xác thứ ứng dụng cần khi chạy

Trước khi viết Dockerfile, lập **runtime dependency inventory**:

| Câu hỏi | Ví dụ kết quả phải xác minh |
|---|---|
| Executable chạy bằng gì? | ELF tĩnh, ELF động, Python/Node/JVM/.NET runtime |
| Kiến trúc và ABI nào? | Linux `amd64`/`arm64`, `glibc` hay `musl` |
| Thư viện/loader nào? | `readelf -l`, `readelf -d` trên builder |
| File dữ liệu runtime? | CA bundle, zoneinfo, locale, fonts, templates, ML models |
| DNS và outbound TLS? | DNS qua cluster resolver, chain CA được tin cậy, proxy được cấu hình |
| Danh tính tiến trình? | UID/GID numeric, `/etc/passwd`/`/etc/group` có thực sự cần không? |
| Thư mục ghi? | Cache, temporary files, uploads, Unix sockets, PID files |
| Tín hiệu? | SIGTERM, graceful shutdown, exit code, PID 1 behavior |
| Startup configuration? | Environment variables, mounted Secret/ConfigMap, CLI flags |
| Debug/forensics? | Metrics, logs stdout/stderr, traces, debugging workflow ngoài image |

Nếu còn “không biết” ở một mục ảnh hưởng tính đúng đắn, **chưa nên chuyển sang `scratch` chỉ vì muốn giảm vài MB**.

### 5.2. Tách build stage và runtime stage

Multi-stage build cho phép:

1. Build code trong môi trường có compiler, package manager, headers, build tools.
2. Chọn artifact cuối đã được kiểm tra.
3. Chỉ `COPY --from=build` file cần thiết vào runtime stage.
4. Chạy runtime stage bằng danh tính không đặc quyền.
5. Quét và ký **artifact runtime đã tạo**, thay vì coi builder là thứ được deploy.

```mermaid
flowchart LR
  S["Source + lockfile"]
  B["Builder: compiler + deps + tooling"]
  T["Test: unit + integration + security"]
  A["Artifact /out/app"]
  R["Runtime: scratch hoặc distroless + app"]
  I["SBOM, scan, signature"]
  P["Registry / Deploy theo digest"]
  S --> B --> T --> A --> R --> I --> P
```

**Giảm file ở final stage không tự xóa build secret trong mọi metadata/registry/log.** Đảm bảo build context, BuildKit secret handling, CI logs và provenance không làm lộ thông tin nhạy cảm.

### 5.3. Ưu tiên reproducibility thay vì tag trôi

| Cách tham chiếu | Đặc tính | Đánh giá |
|---|---|---|
| `FROM ubuntu:latest` | Tag có thể đổi, khó truy vết chính xác bản build | Không phù hợp cho kiểm soát release nghiêm |
| `FROM alpine:3.21` | Có version nhưng tag vẫn có thể nhận patch/digest mới | Tốt hơn `latest` về dòng version; vẫn cần kiểm chứng digest |
| `FROM base@sha256:<digest>` | Khóa artifact tại một thời điểm | Hữu ích cho tái lập và provenance, nhưng phải có quy trình **nâng digest** thường xuyên |
| Registry mirror nội bộ + digest | Kiểm soát nguồn image và thời điểm phê duyệt | Cần đảm bảo mirror không là single point of compromise |

**Đừng pin một digest mãi mãi.** Digest giúp ngăn việc build ngẫu nhiên thay base image, nhưng sẽ giữ nguyên các CVE cũ nếu pipeline không có kế hoạch refresh và retest.

Khi làm đa kiến trúc, digest của **image index/manifest list** khác digest của **manifest một kiến trúc**. Phải xác minh image thực sự được pull trên `linux/amd64`, `linux/arm64` và policy ký/scan tương ứng.

### 5.4. Không cài package khi container khởi động

Ví dụ anti-pattern:

```dockerfile
# KHÔNG DÙNG CHO PRODUCTION.
FROM debian:bookworm
CMD ["sh", "-c", "apt-get update && apt-get install -y curl && ./server"]
```

Vấn đề: runtime cần network/package manager và thường quyền root; hành vi không tái lập, có thể gặp lỗi mirror và làm thay đổi môi trường sau khi image đã scan/ký.

Mẫu đúng là **build đủ dependency từ CI**, ký/scan artifact final và triển khai image bất biến. Nếu cần nâng dependency, tạo image mới và rollout có kiểm soát.

### 5.5. Chạy non-root và giới hạn quyền ghi

Đối với Linux container, nên cân nhắc:

- `USER 65532:65532` hoặc UID/GID chuyên biệt phù hợp app và volume.
- `COPY --chown` đúng owner nếu có file cần ghi; executable read-only không cần root sở hữu để chạy.
- `WORKDIR` có mục đích, không mặc định dùng `/root`.
- App lắng nghe port cao (ví dụ 8080), không cần `CAP_NET_BIND_SERVICE` trong cấu hình thông thường.
- Runtime `--read-only` hoặc Kubernetes `readOnlyRootFilesystem: true`; tạo volume/`tmpfs` ở đường dẫn thực sự cần ghi.
- Không tạo file SUID/SGID hay file capabilities không cần.

Ngay cả khi chọn distroless variant `nonroot`, vẫn kiểm tra **OCI image Config.User** và **runtime securityContext**; tag không thay bằng chứng vận hành.

## 6. Phòng thực hành: từ Go source tới image `scratch` và distroless

### 6.1. Điều kiện lab và giới hạn an toàn

Lab được thiết kế để người học tự làm trên **Linux VM/laptop phát triển được cấp quyền**, có Docker Engine/BuildKit hoặc builder tương thích, một bản Go builder image được phê duyệt và quyền truy cập registry lab. Không thực hiện thử nghiệm trên production node.

**Dữ liệu/giới hạn:**

- Không cần truy cập secret, database hoặc API bên ngoài.
- HTTP server chỉ bind host `127.0.0.1:18080` khi chạy.
- Chọn một tag Go builder và base distroless **được nhà cung cấp còn hỗ trợ**; ví dụ dưới dùng tag mẫu để minh họa, **trước khi triển khai thực tế phải thay bằng digest đã kiểm duyệt và được cập nhật**.
- Không chạy Docker `--privileged`, không mount runtime socket vào container ứng dụng.
- Không gọi image nhỏ là “an toàn” cho tới khi test chức năng, ký/scan, kiểm chứng runtime security.

**Kết quả mong đợi:** Hai image từ **cùng một executable**:

1. `image-lab:scratch`: final filesystem chỉ có binary và CA bundle.
2. `image-lab:distroless`: final image dùng distroless static runtime, không thêm shell/package manager.

Chúng chạy HTTP trên port 8080 bên trong, publish port 18080 trên loopback của host.

### 6.2. Cấu trúc source trong môi trường lab

Trong thư mục lab riêng của học viên (không phải thư mục bài học của hệ thống đào tạo):

```text
minimal-image-lab/
├── go.mod
├── cmd/
│   └── server/
│       └── main.go
├── Dockerfile
└── .dockerignore
```

Không cần external Go module trong ví dụ để giảm dependency và không tải thư viện không liên quan. Đối với ứng dụng thực tế phải có `go.sum`, lockfile, kiểm soát dependency và vulnerability scan theo ngôn ngữ.

### 6.3. Nội dung `go.mod`

```go
module example.com/minimal-image-lab

go 1.24
```

`go 1.24` ở đây là **mức ngôn ngữ tối thiểu của ví dụ**, không phải yêu cầu dùng đúng một bản compiler cũ. Trong lab hãy dùng bản Go toolchain **đang được hỗ trợ và đã được vá** theo chính sách nhà cung cấp.

### 6.4. Nội dung `cmd/server/main.go`

```go
package main

import (
    "context"
    "errors"
    "log"
    "net/http"
    "os/signal"
    "syscall"
    "time"
)

func main() {
    mux := http.NewServeMux()
    mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = w.Write([]byte("ok\n"))
    })
    mux.HandleFunc("GET /", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = w.Write([]byte("image design lab\n"))
    })

    server := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

    ctx, stop := signal.NotifyContext(
        context.Background(), syscall.SIGINT, syscall.SIGTERM,
    )
    defer stop()

    go func() {
        <-ctx.Done()
        shutdownCtx, cancel := context.WithTimeout(
            context.Background(), 10*time.Second,
        )
        defer cancel()
        if err := server.Shutdown(shutdownCtx); err != nil {
            log.Printf("shutdown: %v", err)
        }
    }()

    log.Printf("listening on %s", server.Addr)
    if err := server.ListenAndServe(); err != nil &&
        !errors.Is(err, http.ErrServerClosed) {
        log.Fatal(err)
    }
}
```

Phân tích:

- Chỉ dùng Go standard library, không có external package và không cần C library trong ví dụ.
- `/healthz` trả `200 OK` khi HTTP server hoạt động; không giả vờ kiểm tra DB/queue mà app không có.
- `ReadHeaderTimeout` giảm một số rủi ro chờ header vô thời hạn; đây là **demo**, không thay tất cả HTTP hardening ngoài production.
- Lắng nghe port 8080, không cần chạy UID 0 trong cấu hình Linux thông thường.
- `signal.NotifyContext` và `Shutdown` xử lý SIGTERM/INT để pod/container dừng có kiểm soát. Điều kiện thực tế vẫn phụ thuộc termination grace period và lưu lượng đang xử lý.
- Log đi stdout/stderr, không yêu cầu tạo file log bên trong image.
- App không cần shell, package manager, timezone file hoặc thư mục ghi cho luồng cơ bản.

### 6.5. File `.dockerignore`

```text
.git
.gitignore
.env
*.pem
*.key
*.p12
*.pfx
*.log
node_modules
dist
build
tmp
coverage
```

`.dockerignore` giúp giới hạn build context; **không phải cơ chế bí mật tuyệt đối**. Không nên để secret trong source workspace hay pipeline logs. File allowlist hoặc named build context riêng có thể phù hợp hơn với repository lớn, nhưng phải kiểm tra các file thực sự được đưa tới builder.

Không đưa `go.mod`, `cmd/server/main.go` hoặc Dockerfile ra khỏi context; ví dụ trên vẫn cho phép chúng.

## 7. Dockerfile multi-stage: một builder, hai runtime targets

### 7.1. Dockerfile hoàn chỉnh của lab

```dockerfile
# syntax=docker/dockerfile:1
#
# LAB ONLY: tag bên dưới là ví dụ dễ đọc. Với CI/production,
# thay cả builder và distroless bằng digest được duyệt, còn nhận vá.

FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS build
WORKDIR /src

# Ví dụ không dùng external Go modules.
COPY go.mod ./
COPY cmd/ ./cmd/

# Các build args này được BuildKit cung cấp cho target platform.
ARG TARGETOS
ARG TARGETARCH

# Nếu cần TLS outbound, kiểm tra builder có CA bundle hợp lệ.
RUN test -r /etc/ssl/certs/ca-certificates.crt

RUN mkdir -p /out && \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -buildvcs=false -ldflags="-s -w" \
    -o /out/server ./cmd/server

# Runtime A: không có distro filesystem mặc định.
FROM scratch AS scratch-runtime
COPY --from=build /out/server /server
COPY --from=build /etc/ssl/certs/ca-certificates.crt \
    /etc/ssl/certs/ca-certificates.crt
ENV SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]

# Runtime B: một dòng distroless dành cho binary tĩnh.
FROM gcr.io/distroless/static-debian12:nonroot AS distroless-runtime
COPY --from=build /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

**Tính phù hợp phụ thuộc môi trường:** `golang:1.25-bookworm`, `gcr.io/distroless/static-debian12:nonroot` là **tag ví dụ**, không được mô tả là phiên bản mới nhất hoặc đã vá tại mọi thời điểm. Trước khi dùng cho hệ thống thật, chọn dòng Go/OS/distroless còn hỗ trợ và pin **digest có thật**, xác minh signature/provenance, chạy scan và compatibility tests.

**Phân tích từng thành phần:**

| Dòng | Vai trò | Cảnh báo |
|---|---|---|
| `FROM --platform=$BUILDPLATFORM` | Builder chạy trên kiến trúc host build để cross-compile Go cho target | Cần BuildKit hỗ trợ automatic platform args |
| `ARG TARGETOS`/`TARGETARCH` | Lấy target `linux/amd64`, `linux/arm64`… | Không phải mọi app CGO/native có thể cross-build dễ như Go thuần |
| `CGO_ENABLED=0` | Không build với CGO cho ứng dụng này | Sẽ lỗi hoặc thay tính năng nếu dependency yêu cầu native code |
| `-trimpath`, `-buildvcs=false` | Giảm phụ thuộc đường dẫn máy build/VCS metadata | Không tự bảo đảm reproducible byte-for-byte |
| `-ldflags="-s -w"` | Bỏ symbol/debug info khỏi executable, có thể giảm size | Có thể làm debug/forensics khó hơn; lưu symbol riêng theo pipeline |
| `RUN test -r ...CA...` | Fail build sớm nếu CA source không tồn tại | Chỉ kiểm tra tồn tại; cần trust/provenance, rotation và test TLS |
| `FROM scratch` | Không thừa hưởng filesystem từ một distro base | Thiếu cả linker/CA/user DB/shell/tz nếu không copy |
| `FROM distroless/static...` | Có runtime base chuyên biệt | Phải chọn đúng dòng static vs base/cc/ngôn ngữ |
| `USER 65532:65532` | Yêu cầu chạy non-root bằng numeric UID/GID | Không có `/etc/passwd` vẫn chạy được nếu app/runtime không cần name lookup |
| `ENTRYPOINT ["/server"]` | Exec-form, không qua shell và truyền signal trực tiếp | Sai kiến trúc, loader hoặc permission sẽ khiến container không chạy |

Đối với Go server này, `scratch` có thể chỉ cần executable. Ta vẫn **chủ động thêm CA bundle** vì đây là dữ liệu runtime phổ biến khi mở rộng app để gọi HTTPS; HTTP demo hiện tại **không chứng minh TLS outbound hoạt động**.

### 7.2. Build tách hai targets

Từ thư mục `minimal-image-lab` trong VM lab được phép:

```bash
# Xác minh build platform/engine trong môi trường của người học.
docker version
docker buildx version

# Build cùng source và target Linux theo kiến trúc host hỗ trợ.
docker build --target scratch-runtime \
  --tag image-lab:scratch .

docker build --target distroless-runtime \
  --tag image-lab:distroless .

docker image ls image-lab
```

Với BuildKit/builder phù hợp, có thể truyền `--platform linux/amd64` hoặc `--platform linux/arm64`, nhưng **không cần build đa kiến trúc khi lab chỉ chạy trên một kiến trúc**. `--platform` và `ARG TARGETOS/TARGETARCH` phải khớp nền tảng thực tế, không chỉ đổi tên tag.

Nếu gặp lỗi do không có `buildx`/BuildKit automatic args, hãy sử dụng builder được tổ chức hỗ trợ hoặc điều chỉnh Dockerfile trong VM lab theo tài liệu runtime. Đừng ép một binary `amd64` chạy trên node `arm64` và coi lỗi `exec format error` là lỗi của `scratch`.

### 7.3. Chạy thử bằng Docker theo cách tối thiểu quyền

Chọn **một** image tại một thời điểm để tránh xung đột host port 18080:

```bash
docker run -d \
  --name minimal-image-demo \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --pids-limit=64 \
  --memory=128m \
  -p 127.0.0.1:18080:8080 \
  image-lab:scratch

# Từ host VM lab, không phải bên trong container:
curl --max-time 5 -fsS http://127.0.0.1:18080/healthz
curl --max-time 5 -fsS http://127.0.0.1:18080/
docker logs minimal-image-demo
```

Kỳ vọng nhận `ok` và `image design lab`. Nếu thành công, dọn đúng container trước khi chạy biến thể khác:

```bash
docker stop minimal-image-demo
docker rm minimal-image-demo

docker run -d \
  --name minimal-image-demo \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --pids-limit=64 \
  --memory=128m \
  -p 127.0.0.1:18080:8080 \
  image-lab:distroless

curl --max-time 5 -fsS http://127.0.0.1:18080/healthz
docker logs minimal-image-demo
```

Sau khi hoàn tất:

```bash
docker stop minimal-image-demo
docker rm minimal-image-demo
```

**Không** dùng `docker system prune -a --volumes` để dọn bài học trên host có workload khác. Không publish host port trên `0.0.0.0` hoặc IP công khai vì server demo không có auth/TLS.

### 7.4. Tại sao ví dụ dùng port 8080 và UID 65532?

Trên các hệ thống Linux thông thường, port cao không yêu cầu cấp capability bind port thấp. UID `65532` được dùng nhiều trong image non-root, nhưng **không phải định danh bắt buộc hay “đặc biệt an toàn”**; tổ chức có thể chọn UID/GID khác theo chính sách.

Quan trọng là image, filesystem ownership, volumes và `securityContext.runAsUser` **khớp nhau**, không mặc định UID trong image là user root.

### 7.5. Không dùng shell làm healthcheck

Hai runtime targets không có `sh` theo thiết kế. Vì vậy:

```dockerfile
# MẪU SAI VỚI SCRATCH/DISTROLESS:
HEALTHCHECK CMD sh -c 'curl -f http://localhost:8080/healthz'
```

Nó sẽ thất bại vì thiếu shell/`curl`, dù app hoạt động. Tốt hơn là dùng health endpoint và **Kubernetes HTTP readiness/liveness probes**, hoặc healthcheck dạng exec dùng chính binary được thiết kế để hỗ trợ một subcommand kiểm tra; không thêm shell vào production image chỉ để chạy healthcheck.

### 7.6. Kiểm chứng image size nhưng không coi là chỉ số bảo mật

```bash
docker image ls image-lab
docker image inspect image-lab:scratch \
  --format '{{.Os}}/{{.Architecture}} {{.Size}} {{.Config.User}}'
docker image inspect image-lab:distroless \
  --format '{{.Os}}/{{.Architecture}} {{.Size}} {{.Config.User}}'
docker history --no-trunc image-lab:scratch
```

`Size` trong image inspect phản ánh các layer data theo định dạng Docker, không tương đương RAM lúc chạy hoặc mức rủi ro. `docker history` giúp thấy lệnh layer metadata, **không chứng minh chắc chắn image chưa từng có secret**. Phải có kiểm tra build context/layers/provenance và chương trình thực sự.

## 8. Kiểm tra binary có thực sự phù hợp `scratch`

### 8.1. Kiểm tra bên trong stage builder

Để kiểm tra binary mà **không phụ thuộc vào shell có hay không trong final image**, người học có thể làm việc trong builder stage hoặc đưa `/out/server` đến một môi trường phân tích được phê duyệt.

Lệnh minh họa trên một Linux VM có compiler/`file`/`readelf` và artifact được tin cậy:

```bash
file ./server
readelf -h ./server
readelf -l ./server | grep INTERP || true
readelf -d ./server | grep NEEDED || true
```

Trong Dockerfile lab, artifact đang nằm trong `/out/server` của stage `build`. Cần dùng một quy trình **xuất artifact được cho phép** để kiểm tra bên ngoài, hoặc thêm một bước phân tích **chỉ vào builder stage trong lab**:

```dockerfile
# DÒNG GỢI Ý ĐỂ THÊM TẠM VÀO BUILDER STAGE Ở LAB,
# KHÔNG tự động có trong Dockerfile ví dụ phần 7:
# RUN test -x /out/server && file /out/server
```

Nếu builder không có `file`/`readelf`, nên chạy scanner/analyzer từ job CI chuyên dụng trên artifact, không cài binutils vào final `scratch` chỉ để kiểm tra.

### 8.2. Phân biệt ba kiểu lỗi khởi động

| Lỗi/triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| `exec /server: no such file or directory` dù `COPY` đã có | Thiếu ELF interpreter/dynamic loader hoặc đường executable sai | `readelf -l`, tồn tại file, `PT_INTERP`, target filesystem |
| `exec format error` | Sai OS/architecture/ABI, hoặc executable không hợp lệ | ELF header, `docker image inspect`, target platform |
| `permission denied` | Không có execute bit, quyền mount, LSM, `noexec` hoặc policy khác | File mode, ownership, runtime/security logs |

Thông báo `No such file or directory` **không phải lúc nào có nghĩa file `/server` thiếu**. Kernel có thể không tìm thấy **interpreter** được ELF yêu cầu. Đây là lỗi thường gặp khi copy một binary động vào `scratch`.

### 8.3. Liên kết tĩnh không xóa mọi phụ thuộc runtime

Một chương trình tĩnh vẫn có thể cần:

- CA certificate trust store để xác thực HTTPS.
- Resolver configuration để tìm DNS (`/etc/resolv.conf` thường được runtime mount/inject).
- Hostname mapping (`/etc/hosts`) và hostname (`/etc/hostname`), thường do runtime tạo, không đến từ base image.
- Timezone/locale nếu code phụ thuộc tên vùng thay vì UTC và thời gian offset cố định.
- User/group database nếu code gọi chức năng tìm tên user/group qua runtime.
- File cấu hình, templates, fonts, localization data, model files.
- Writable path cho caches, Unix sockets, temporary files hoặc crash dumps.

**“Static” chỉ nói về cách liên kết thư viện**, không phải danh sách tất cả thứ ứng dụng có thể cần để chạy đúng.

### 8.4. Vì sao không nên copy toàn bộ `/lib` từ builder?

Một workaround xấu:

```dockerfile
# CHỈ MINH HỌA ANTI-PATTERN:
FROM scratch
COPY --from=builder /lib /lib
COPY --from=builder /usr/lib /usr/lib
COPY --from=builder /out/server /server
```

Kết quả có thể lại đưa vào final nhiều file không cần, phát sinh dependency/CVE, đường dẫn ABI không đồng nhất và làm mất mục tiêu tối giản.

Nếu app thật sự cần dynamic libraries, thường nên:

1. Chọn **distroless base/cc hoặc runtime-only base** cùng ABI và các thư viện được hỗ trợ.
2. Chỉ copy một tập thư viện đã được phân tích **nếu có trách nhiệm quản lý toàn bộ transitive dependencies**, loader và file data.
3. Quét SBOM của **final image** và đối chiếu dependency runtime thực.
4. Test trên đúng kiến trúc/host mục tiêu.

Không coi việc copy vài `.so` ngẫu nhiên tới khi hết lỗi là phương pháp build production đáng tin cậy.

## 9. CA certificates, TLS và DNS trên image tối giản

### 9.1. CA bundle có nhiệm vụ gì?

CA root certificates cho phép TLS client kiểm tra chứng chỉ server theo chuỗi tin cậy. Nếu image không có trust store cần thiết:

- HTTPS tới registry nội bộ, API, database proxy hoặc public endpoint có thể thất bại.
- Một ứng dụng có thể báo `x509: certificate signed by unknown authority` hoặc lỗi trust khác.
- Team có thể bị cám dỗ đặt `InsecureSkipVerify=true` hay tắt certificate validation — **đây là giải pháp nguy hiểm**.

**Cách xử lý:** Đóng gói trust store được tổ chức phê duyệt và test TLS, không tắt xác minh chứng chỉ. Nếu công ty dùng private CA, dùng cơ chế cấp và cập nhật CA riêng; không đưa private key vào image.

### 9.2. Trust store của builder có tự đúng cho runtime không?

**Không mặc định.** Trong Dockerfile `scratch` của lab, ta đã chủ động copy file CA bundle từ builder tới:

```text
/etc/ssl/certs/ca-certificates.crt
```

và đặt:

```dockerfile
ENV SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
```

Điều này giúp các ứng dụng/libraries hỗ trợ đường trust store đó tìm được chứng chỉ. Tuy nhiên:

- Builder được chọn phải có CA bundle hợp lệ, cập nhật và đến từ nguồn đáng tin.
- Không phải mọi thư viện/ngôn ngữ đều dùng `SSL_CERT_FILE`; JVM/Node/Python có quy tắc riêng.
- Đường dẫn/cơ chế tin cậy có thể khác giữa Linux distro và runtime.
- Image có trust store không đồng nghĩa mọi hostname, certificate chain và thời gian hệ thống đều đúng.
- Cần thử một **HTTPS endpoint hợp lệ của lab** với đúng code path của ứng dụng; HTTP server demo đơn giản chỉ kiểm tra HTTP inbound.

Nếu gặp lỗi chứng chỉ, kiểm tra hostname, chain, đồng hồ, private CA và proxy trước khi kết luận chỉ cần thêm một certificate vào image.

### 9.3. Không đưa private CA key vào image

Chứng chỉ **public root CA** và **private key** là hai loại dữ liệu khác nhau. Image có thể cần chứng chỉ tin cậy công khai, nhưng không được nhúng **khóa riêng ký CA**, client certificates kèm private key hoặc registry tokens chỉ để “giúp TLS chạy”.

Nếu service cần mTLS client credential, cấu hình cấp secret/runtime identity phù hợp và mount chỉ vào container cần dùng; lên kế hoạch rotate mà không phải đưa key vào mọi image layer.

### 9.4. DNS trên `scratch` hoạt động ra sao?

Docker/Kubernetes thường tạo hoặc mount các file như `/etc/resolv.conf`, `/etc/hosts` và `/etc/hostname` vào container. Vì vậy, dù image `scratch` không chứa các file đó trong layer gốc, chúng **có thể xuất hiện lúc runtime**.

Nhưng:

- Runtime DNS config khác nhau giữa Docker bridge, rootless networking và Kubernetes.
- Resolver thuần Go (`netgo`) có một số khác biệt so với hệ `glibc`/NSS, đặc biệt với những tình huống custom NSS modules.
- NetworkPolicy, proxy, `ndots`, search domains, IPv4/IPv6 và hệ thống DNS nội bộ có thể gây lỗi không liên quan đến `scratch`.
- Không dùng shell `nslookup` bên trong final image để chứng minh DNS; thử code path ứng dụng và quan sát bằng công cụ ngoài image.

### 9.5. Kiểm thử TLS/DNS có giá trị hơn việc “file tồn tại”

| Ca thử | Kỳ vọng | Bằng chứng |
|---|---|---|
| Resolve hostname được cho phép | Ứng dụng lấy địa chỉ đúng trong môi trường đích | App log/trace và test client hợp lệ |
| HTTPS tới endpoint hợp lệ | TLS handshake và hostname verification thành công | Integration test, không `--insecure` |
| Endpoint có certificate không được tin | Ứng dụng từ chối đúng | Negative test trên lab server được kiểm soát |
| Thay/rotate CA nội bộ | Workload theo được quy trình cập nhật CA | Test release/rollout, secret/config ownership |
| DNS unavailable/timeout | Ứng dụng retry/fail có kiểm soát | Error budget, timeout logs, SLO |

Tránh dùng URL production hoặc dữ liệu thật để dựng negative TLS test. Khi đổi CA bundle, cần **đánh giá lại trust store** và quy trình thu hồi/cập nhật, không pin lâu một CA bundle lỗi thời.

## 10. Timezone, locale, user database và thư mục tạm

### 10.1. Timezone và UTC

Đối với service backend, lưu và trao đổi thời gian ở **UTC** thường giảm nhiều lỗi chuyển đổi; nhưng một ứng dụng vẫn có thể cần:

- Zoneinfo database để chuyển sang `Asia/Ho_Chi_Minh` hoặc một vùng tên khác.
- Locale/formatting để hiển thị và parsing theo khu vực.
- Các hàm thư viện đọc `/etc/localtime`, `/usr/share/zoneinfo` hoặc dữ liệu nhúng.

Trên `scratch`, dữ liệu timezone **không xuất hiện tự động**; có thể cần copy từ builder hoặc (trong Go) dùng package `time/tzdata` nếu phù hợp với yêu cầu. Quyết định dựa trên ứng dụng, không cần copy toàn bộ timezone DB cho service chỉ dùng UTC.

Một test có ích là thực thi nghiệp vụ tại thời điểm đổi DST ở những timezone có DST, không chỉ test ngày thường. Không được suy “đặt `TZ=Asia/Ho_Chi_Minh` là đủ” nếu binary/runtime cần timezone database mà image không có.

### 10.2. `/etc/passwd` và `/etc/group`

Docker và OCI runtimes thường có thể chạy tiến trình theo **numeric UID/GID** ngay cả khi image `scratch` thiếu `/etc/passwd`. Tuy vậy:

- Phần mềm dùng `getpwnam` hoặc tìm home directory qua tên user có thể thất bại.
- Một số CLI/runtime muốn hiện tên user thay vì số.
- Một số hệ thống ghi log/audit dựa trên numeric UID vẫn hoạt động; dữ liệu tên chỉ là metadata.

Nếu ứng dụng cần user DB tối thiểu, hãy tạo file chính xác trong builder và copy vào final, ví dụ:

```text
/etc/passwd (nội dung minh họa):
appuser:x:65532:65532:Application:/nonexistent:/sbin/nologin

/etc/group (nội dung minh họa):
appgroup:x:65532:
```

**Không** copy `/etc/passwd`/`/etc/shadow` của máy host hoặc builder một cách máy móc. File mẫu trên chỉ có nghĩa sau khi được viết hợp lệ, owner/permissions được review và không chứa credential.

### 10.3. Read-only root filesystem và `/tmp`

Một container `scratch` có thể không có thư mục `/tmp` ngay cả khi application library muốn tạo temporary file. Nếu chạy `readOnlyRootFilesystem: true` hoặc Docker `--read-only`, mọi vị trí ghi cần được cấp riêng.

Ví dụ Docker lab dùng một thư mục tmpfs có giới hạn:

```bash
# Ví dụ cho app cần temp files:
docker run --rm \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m \
  --network=none \
  image-lab:scratch
```

**Lưu ý:** HTTP server từ lab sẽ vẫn listen trên network namespace của container; với `--network=none`, lệnh minh họa chỉ test rằng tiến trình có thể khởi động, không test HTTP từ host. Với một app **tạo executable trong `/tmp`**, tùy chọn `noexec` có thể gây lỗi; đánh giá tính cần thiết trước khi nới quyền.

Trên Kubernetes, có thể mount `emptyDir` dạng memory vào `/tmp`, đặt `sizeLimit` và cgroup memory limit tương ứng. Cần xác minh hành vi eviction/memory pressure theo cluster; `emptyDir.medium: Memory` tính vào memory usage của workload theo cách Kubernetes/cgroups quản lý.

### 10.4. Khi nào nên để image có thư mục ghi?

| Nhu cầu | Thiết kế ưu tiên | Không nên làm |
|---|---|---|
| Log ứng dụng | stdout/stderr, log pipeline | Ghi log vào layer root filesystem vô hạn |
| Temp cache | tmpfs hoặc ephemeral volume có size limit | Mở toàn bộ rootfs writable khi chỉ cần `/tmp` |
| Uploaded files | Object storage hoặc volume chuyên biệt | Giữ dữ liệu quan trọng trong writable container layer |
| DB state | Stateful volume/PVC và backup | Đặt DB trên scratch rootfs hoặc `emptyDir` không bảo toàn |
| Unix socket | Directory writable riêng có owner đúng | Chạy root chỉ vì không tạo được socket ở `/run` |

Đừng copy một thư mục trống để “cho phép ghi” rồi quên rằng khi bật `readOnlyRootFilesystem`, nó vẫn không writable nếu không có mount phù hợp.

## 11. Debugging khi image không có shell

### 11.1. Vắng shell là hành vi thiết kế, không phải lỗi build

Thử:

```bash
# Lệnh này thường thất bại ở scratch/distroless runtime:
docker exec -it minimal-image-demo /bin/sh
```

Kết quả `/bin/sh: no such file or directory` không có nghĩa container HTTP lỗi; image được thiết kế không chứa shell. Đừng thêm `bash`/`curl`/package manager vào final image chỉ để sửa thói quen vận hành.

### 11.2. Bốn hướng debug ưu tiên

| Hướng | Khi nào dùng | Cần lưu ý |
|---|---|---|
| **Logs/metrics/traces** | Chẩn đoán phần lớn lỗi application | Không in secret/PII; có correlation ID, structured errors |
| **Quan sát từ runtime/host** | Xem exit code, status, image digest, PID, OOM/cgroup | Quyền quan sát node phải được kiểm soát |
| **Debug image riêng** | Tái hiện lỗi trên cùng binary và dependency cùng ABI | Image debug không thay thế production artifact; khác biệt môi trường phải ghi |
| **Ephemeral debug container/Kubernetes debugging** | Điều tra trong Pod/node được phê duyệt | Quyền `exec`/ephemeralContainers, network/process namespace, mount và audit cần quản trị |

Khuyến nghị đầu tiên là **thiết kế ứng dụng có khả năng quan sát tốt**: health endpoints, readiness/liveness, structured logs, tracing, metrics, error messages rõ ràng. Một binary không có shell vẫn có thể có observability đầy đủ.

### 11.3. Kiểm tra bằng `docker inspect`/`docker logs`

```bash
docker ps -a --filter name=minimal-image-demo
docker logs minimal-image-demo
docker inspect minimal-image-demo \
  --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}'
docker image inspect image-lab:scratch \
  --format '{{.Config.User}} {{json .Config.Entrypoint}}'
```

Lệnh `docker inspect` đọc cấu hình/trạng thái Docker; **đừng coi config là chứng cứ đầy đủ về hiệu lực seccomp, capabilities, kernel/CVE**. Cần quan sát runtime thực và policy khi cần.

### 11.4. Debug image chứa công cụ nhưng không phát hành nó làm production

Có thể tạo một **debug target** có shell và các công cụ thật sự cần, dùng trong VM staging:

```dockerfile
# Fragment minh họa trong cùng Dockerfile có stage build:
FROM debian:bookworm-slim AS debug-runtime
COPY --from=build /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

**Không xem fragment là một image debug hoàn chỉnh**: Debian slim không tự có `curl`/`strace`/`readelf`. Nếu cần, cài công cụ trong stage debug từ repository được duyệt với version/digest pin và kiểm soát quyền. Debug target có thể khác filesystem/CA/libc so với production, nên kết luận phải xét sự khác biệt.

Không push debug image chứa tooling và quyền rộng vào production registry hoặc đổi Deployment production sang debug target khi chưa được phê duyệt.

### 11.5. Kubernetes ephemeral containers: điểm cần hiểu

Với Kubernetes, `kubectl debug` có thể thêm ephemeral container để quan sát **Pod có quyền debug được phê duyệt**, nhưng:

- Ephemeral container có image của riêng nó; **không tự chép shell vào container distroless**.
- Khả năng nhìn thấy process namespace của container đích phụ thuộc cấu hình Pod và runtime (ví dụ target/process namespace sharing).
- Không mặc nhiên truy cập filesystem/Secret của container đích chỉ vì ở cùng Pod; phải xem mounts và khả năng debug phù hợp.
- Admission/RBAC, security context và Pod Security policies vẫn cần được áp dụng.
- Thao tác live debugging có thể ảnh hưởng dịch vụ hoặc lộ dữ liệu; nên tái hiện trên staging hoặc clone workload khi có thể.

**Không dùng debug container privileged/hostPID/hostPath tùy tiện để vượt giới hạn từ distroless.** Hãy định nghĩa sẵn một runbook quan sát có quyền tối thiểu, lưu audit và dọn container đúng cách.

## 12. SBOM, vulnerability scanning và image provenance

### 12.1. Vì sao ít OS packages không đồng nghĩa không có CVE?

Image `scratch` có thể gần như không chứa package manager database. Một scanner chỉ dò Debian/Alpine packages sẽ nhìn thấy rất ít thành phần, nhưng **ứng dụng vẫn có dependency**:

- Go standard library và phiên bản Go toolchain đã tạo binary.
- Thư viện Go được link vào executable, nếu có.
- Runtime libraries được copy vào image.
- CA bundle, dữ liệu và ứng dụng độc lập với package manager.
- Linux kernel và container runtime trên host, vốn **không được scan đầy đủ chỉ bằng image scan**.

**Không được kết luận “0 CVEs = an toàn” chỉ vì scanner chưa phát hiện package.** Cần chọn scanner có khả năng phân tích binary/app packages hoặc SBOM từ thời điểm build, đối chiếu release/advisory và kiểm tra mức bao phủ.

### 12.2. SBOM nên đại diện cho final artifact

**SBOM (Software Bill of Materials)** liệt kê các component/version và quan hệ phụ thuộc của một artifact. Hai mô hình thường gặp:

| Nguồn SBOM | Ưu điểm | Giới hạn |
|---|---|---|
| SBOM sinh từ source/build resolution | Biết dependency được resolve theo lockfile/build tool | Có thể liệt kê thành phần không tồn tại trong final image; cần scope |
| SBOM quét final container image | Phản ánh nhiều file/package tồn tại thật trong image | Có thể không suy ra đầy đủ thư viện nhúng trong static binary |
| SBOM kết hợp build + final scan | Cung cấp nguồn và độ bao phủ tốt hơn | Cần deduplicate, provenance và xác minh consistency |

Đối với binary Go tĩnh, nên kết hợp metadata build và tool hiểu Go modules/binary, không chỉ tìm file `/var/lib/dpkg/status`. Với ứng dụng Python/Node/Java cần thêm dependency lockfile, application packages và native extensions.

### 12.3. Ví dụ thao tác quan sát với công cụ đã được cấp

Nếu phòng lab đã được administrator cài `syft`/`grype` hoặc `trivy` từ nguồn được phê duyệt, có thể chạy một trong những cách tương ứng:

```bash
# Ví dụ khi có Syft:
syft image-lab:scratch -o spdx-json > sbom-scratch.spdx.json
syft image-lab:distroless -o spdx-json > sbom-distroless.spdx.json

# Ví dụ khi có Trivy:
trivy image image-lab:scratch
trivy image image-lab:distroless
```

**Không bắt buộc phải cài cả các công cụ này.** Output, kiểu tên image local, tùy chọn scan và khả năng nhận diện phụ thuộc vào tool/version. Nếu chạy qua CI, lưu output đúng vị trí được phép và bảo vệ metadata nội bộ. Các file SBOM được tạo trong **phòng lab của học viên**, không phải các file bài học của hệ thống.

Giải thích kết quả:

1. Xem công cụ đã nhận diện binary, module và base filesystem đúng chưa.
2. Xác định advisory nào áp dụng cho **đúng version và distribution**.
3. Phân biệt CVE không áp dụng, patched/backported và thật sự vulnerable.
4. Kiểm tra mức độ phơi nhiễm và đường thực thi (reachability), nhưng không suy “không reachable” chỉ từ tên package.
5. Nếu scanner không hiểu executable, báo **coverage gap** và bổ sung nguồn SBOM/build metadata.

### 12.4. Image signing và xác minh digest

Một pipeline có thể ký image bằng cơ chế được tổ chức hỗ trợ (ví dụ Sigstore/cosign) rồi yêu cầu admission xác minh signature và identity. Nhưng:

- **Chữ ký chứng minh nguồn xác nhận artifact**, không chứng minh ứng dụng không có CVE hay logic bug.
- **Digest** xác định nội dung artifact, không bảo đảm nội dung đó an toàn.
- **Scan pass** tại ngày build không có nghĩa artifact tiếp tục không bị ảnh hưởng khi advisory mới xuất hiện.
- **Provenance** ghi cách artifact được tạo, nguồn và môi trường; cần xác minh claims bằng policy.

Một chính sách phát hành phải liên kết **source commit → build invocation → dependency versions → final digest → SBOM/scan → signature → deployment manifest**.

### 12.5. Thời điểm và nơi chạy scan

```mermaid
flowchart TD
  SRC["Commit + lockfile + approved base digests"]
  BUILD["Multi-stage build"]
  ART["Final runtime image by digest"]
  SBOM["Generate/validate SBOM"]
  SCAN["CVE + policy + secrets + misconfig scans"]
  SIGN["Sign image + attest provenance"]
  REG["Trusted registry"]
  DEPLOY["Admission validate digest/signature/policy"]
  RUN["Runtime + continuous rescan"]
  SRC --> BUILD --> ART --> SBOM --> SCAN --> SIGN --> REG --> DEPLOY --> RUN
```

Image tối giản có thể **làm số component giảm**, nhưng việc quản lý vulnerability còn đòi hỏi:

- Refresh builder/runtime base khi nhà cung cấp phát hành patch.
- Rebuild ngay cả khi source code không đổi.
- Re-scan các digest đang lưu/đang deploy khi có CVE mới.
- Theo dõi runtime/node kernel và CRI/OCI CVE riêng.
- Rollout theo khả năng tương thích, có canary và rollback.

## 13. Kubernetes: deploy distroless/scratch theo nguyên tắc ít quyền

### 13.1. Manifest Deployment minh họa

Đây là một ví dụ **để học và review**, không deploy nguyên trạng: image digest chỉ là placeholder, namespace `security-lab` phải được tạo trước và policy/volume/probe thực tế cần kiểm chứng.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: minimal-image-api
  namespace: security-lab
  labels:
    app: minimal-image-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: minimal-image-api
  template:
    metadata:
      labels:
        app: minimal-image-api
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/lab/minimal-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "500m"
              memory: "128Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          readinessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
            timeoutSeconds: 2
          startupProbe:
            httpGet:
              path: /healthz
              port: http
            failureThreshold: 12
            periodSeconds: 5
```

**Vì sao manifest phù hợp image không có shell?**

- HTTP probes đến ứng dụng qua network, **không gọi `sh -c`**.
- App chạy port 8080, UID/GID numeric không cần `/etc/passwd`.
- `seccompProfile: RuntimeDefault` bảo vệ syscall theo runtime policy của node (không thay kernel isolation).
- Drop `ALL` capabilities và `allowPrivilegeEscalation: false` giảm quyền bổ sung.
- Root filesystem read-only hợp lệ với ví dụ Go không cần ghi tệp.
- Service account token không được mount tự động vì app không gọi Kubernetes API.
- Resources được giới hạn theo lab; phải hiệu chỉnh theo profiling production.

**Chú ý:** `IfNotPresent` dùng cùng **digest đã xác minh** chứ không phải cách né policy cập nhật. Một digest đã pin có thể chứa CVE mới; pipeline phải xây image digest mới và rollout.

### 13.2. Khi application cần file writable

Ví dụ fragment cho ứng dụng có nhu cầu thư mục tạm:

```yaml
# Đoạn bổ sung trong Pod spec/container; không phải manifest độc lập.
spec:
  volumes:
    - name: runtime-tmp
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
  containers:
    - name: api
      volumeMounts:
        - name: runtime-tmp
          mountPath: /tmp
```

Khi ghép vào Deployment thật, phải **bổ sung vào container hiện có**, không tạo duplicate container `api` hoặc `spec`. Với volume memory, quota/memory pressure phải được cân nhắc. Nếu chứa dữ liệu quan trọng, dùng PVC/object storage và chính sách backup thay vì `emptyDir`.

### 13.3. PSS, Admission và image provenance

Kubernetes Pod Security Standards có các mức `Privileged`, `Baseline`, `Restricted`. Với Linux workload ở môi trường hỗ trợ, `Restricted` thường yêu cầu non-root, không privileged, drop capabilities và seccomp phù hợp cùng những kiểm soát khác.

Tuy vậy, **PSS Restricted không xác minh image là distroless, đã được ký hay đã scan**. Khi cần enforce nguồn image, digest, chữ ký, SBOM hoặc allowlist registry phải có admission/supply-chain policy riêng.

Không dùng tên tag `nonroot` hay `distroless` như một policy bảo mật tự xác thực. Người có quyền push image có thể đặt tag tùy ý; chỉ tin các thuộc tính đã kiểm tra từ artifact và policy được áp dụng.

### 13.4. Kiểm tra workload thực sự đang chạy

```bash
# Đọc-only, yêu cầu RBAC phù hợp:
kubectl get pods -n security-lab -o wide
kubectl get deployment minimal-image-api -n security-lab -o yaml
kubectl describe pod POD_NAME -n security-lab
kubectl logs POD_NAME -n security-lab -c api
kubectl get pod POD_NAME -n security-lab -o yaml
```

Đối chiếu:

1. `spec.containers[].image` đã pin digest nào?
2. `status.containerStatuses[].imageID` có khớp artifact kỳ vọng không?
3. `securityContext` áp đúng ở Pod và container chưa?
4. HTTP probes thành công, không có CrashLoopBackOff, OOMKilled hoặc `exec format error`?
5. Có Secret/ConfigMap/PVC bắt buộc mà image mới thiếu permission?
6. Pod đã được schedule đến node có kernel/runtime/arch phù hợp?

`kubectl get pod` chỉ phản ánh khai báo và status từ Kubernetes API; khi đánh giá bảo mật cao, còn cần node/runtime/admission evidence và thực nghiệm đúng code path.

### 13.5. Chiến lược rollout và rollback

Khi thay image base từ full distro sang distroless:

- Xác minh cùng app version và dependency set trước khi so sánh.
- Chạy staging tests trên đúng image digest, kernel/runtime/architecture dự kiến.
- Canary một phần replica, so latency, memory, lỗi TLS/DNS, log/trace, readiness và SLO.
- Kiểm soát PDB, replicas và traffic drain khi thay Pod.
- Rollback về **digest đã xác minh trước đó** nếu có regression, nhưng đánh giá rủi ro CVE nếu digest cũ dễ bị ảnh hưởng.
- Giữ khả năng xây lại image từ source/provenance; không khắc phục trực tiếp bằng `apt install` bên trong Pod.

## 14. CI/CD gates: từ Dockerfile đến artifact được triển khai

### 14.1. Các kiểm tra nên tự động hóa

| Gate | Kiểm tra | Tác dụng |
|---|---|---|
| Dockerfile lint | Multi-stage, `USER`, exec-form `ENTRYPOINT`, hạn chế `latest` | Ngăn lỗi cấu hình lặp lại |
| Base provenance | Image builder/runtime đến từ nguồn phê duyệt, pin digest | Bảo vệ supply chain |
| Dependency build | Lockfile/checksum, build network policy, không secret trong layers | Giảm dependency drift |
| Artifact checks | Architecture/ELF linker/dependencies, entrypoint exists/exec | Ngăn lỗi startup `scratch` |
| SBOM | Sinh SBOM từ build và final image, kiểm tra độ bao phủ | Theo dõi components |
| CVE scan | OS/app/language components với advisory phù hợp | Phát hiện lỗ hổng và chính sách exception |
| Secret scan | Dockerfile, context, history, layers/metadata | Ngăn đưa credentials vào image |
| Security runtime tests | Non-root, caps, no-new-privileges, read-only rootfs | Xác minh least privilege |
| Functional tests | HTTP, TLS/DNS, timezone, signal shutdown, filesystem | Ngăn regression do thiếu file runtime |
| Sign/attest | Signature, provenance theo final digest | Xác nhận nguồn artifact |
| Deployment admission | Signature, digest, registry, PSS, RuntimeDefault | Ngăn manifest/artifact trái chính sách |
| Continuous review | Re-scan digest đang chạy, rebuild theo CVE | Khắc phục rủi ro phát sinh sau release |

### 14.2. Một pipeline tham chiếu

```mermaid
flowchart LR
  A["Source + lockfile + review"]
  B["Builder pinned by digest"]
  C["Unit/functional tests"]
  D["Final runtime image"]
  E["ELF + permissions + SBOM + CVE"]
  F["Sign + provenance"]
  G["Registry artifact by digest"]
  H["Admission + canary"]
  I["Runtime monitoring + rescan"]
  A --> B --> C --> D --> E --> F --> G --> H --> I
```

Trên thực tế, một số kiểm tra có thể chạy song song và provenance có thể được sinh trong quá trình build. Sơ đồ chỉ mô tả **thứ tự kiểm soát hợp lý**, không quy định cứng một công cụ.

### 14.3. Các tiêu chí fail release

Một release candidate nên bị chặn hoặc yêu cầu ngoại lệ có kiểm soát khi:

- Final image chạy UID 0 ngoài policy mà không có lý do được duyệt.
- Entrypoint chỉ hoạt động khi dùng `/bin/sh` nhưng runtime là `scratch`/distroless không có shell.
- Binary sai ABI/arch hoặc thiếu dynamic loader.
- TLS cần xác thực nhưng trust store thiếu; team đề xuất tắt verify.
- Dependency có CVE vượt ngưỡng risk policy không có patch/exception được duyệt.
- Không sinh được SBOM đáng tin hoặc scanner có coverage gap nghiêm trọng mà không có kiểm soát bổ sung.
- Image không có provenance/signature hợp lệ theo policy.
- Build context/layers chứa credential hoặc khóa bí mật.
- App cần ghi `/tmp` nhưng image bị read-only và không có volume phù hợp.
- Healthcheck dựa `sh`/`curl` không tồn tại; readiness/liveness fail.

### 14.4. Phân biệt kích thước và chi phí tải image

Một image báo kích thước nhỏ hơn không bảo đảm:

- Startup nhanh hơn trong mọi node (network bandwidth, image cache, registry latency).
- Ít memory runtime hơn (heap/GC/JVM tuning là yếu tố độc lập).
- Ít CVE hơn nếu scanner không thấy dependency nhúng.
- Ít thời gian build hơn (multi-stage compile vẫn tốn CPU/network).
- Ít rủi ro hơn nếu binary chứa nhiều thư viện tĩnh vulnerable.

Đo **image bytes, time to pull, cold start, memory, CPU, latency và patch response time** thay vì chỉ tối ưu MB.

## 15. Troubleshooting: kiểm tra đúng nguyên nhân khi image không chạy

### 15.1. Ma trận lỗi thường gặp

| Triệu chứng | Nhóm nguyên nhân khả dĩ | Kiểm tra và khắc phục an toàn |
|---|---|---|
| `exec /server: no such file or directory` | Path sai hoặc thiếu dynamic loader của binary động | Kiểm tra `COPY` và `readelf -l` ở builder; không thêm cả `/lib` bừa bãi |
| `exec format error` | Sai target platform/architecture, binary không phải Linux ELF hợp lệ | `readelf -h`, `docker image inspect`, target build args |
| `permission denied` tại entrypoint | File mode, owner, `noexec` mount, LSM | Xem permission trong builder và runtime, không đổi sang root ngay |
| App vào CrashLoopBackOff nhưng không có shell | Entry point/crash, missing data, config, resources, signal | `kubectl describe`, `logs --previous`, runtime events |
| TLS `unknown authority` | Thiếu CA bundle, private CA, sai chain/hostname | Xác minh CA/hostname/clock, không tắt TLS verify |
| DNS không resolve | Resolver policy, DNS config, `netgo`/NSS, NetworkPolicy | Test từ app code, logs và node/CNI config |
| Giờ/timezone sai | Thiếu zoneinfo hoặc parsing/UTC assumptions | Thêm tzdata theo nhu cầu hoặc dùng UTC/embedded tzdata |
| `user: unknown` hoặc lookup lỗi | Không có `/etc/passwd`/`/etc/group` hoặc app dựa tên user | Chạy numeric ID; thêm user DB tối thiểu khi thật sự cần |
| `mkdir /tmp: read-only file system` | Root filesystem read-only, thiếu tmpfs/volume | Cấp mount ghi riêng với size/permissions phù hợp |
| Native module `.so` không tải | Sai glibc/musl ABI, shared library/vị trí loader | Chọn distroless/runtime base phù hợp, scan transitive deps |
| Container không bind port thấp | RunAsNonRoot và capability/port policy | Dùng port 8080, Service/Ingress xử lý 80/443 |
| Healthcheck `sh: not found` | Shell-form exec probe hoặc curl không tồn tại | Dùng HTTP probes hoặc app health subcommand |
| Scanner báo ít CVE bất thường | Static binary hoặc thiếu package DB khiến scanner không thấy | Sinh SBOM từ build và final image; kiểm tra coverage |
| Scanner báo CVE trên package base | Advisory, distro backport, fixed version mapping | Xem distro security tracker và package release chính xác |
| Image chạy local nhưng lỗi trên ARM node | Sai kiến trúc, runtime/OS hoặc multiarch digest | Kiểm tra manifest index, `architecture`, thực nghiệm node mục tiêu |
| Debug container không thấy app process | Process namespace chưa chia sẻ, runtime không hỗ trợ target | Dùng runbook Kubernetes debug; không mở hostPID vô cớ |
| `readOnlyRootFilesystem` không hoạt động như mong đợi | Mounted volumes vẫn writable theo policy | Kiểm tra từng mount; read-only rootfs không tự làm mọi volume read-only |

### 15.2. Cây chẩn đoán tuần tự

```mermaid
flowchart TD
  A["Container không hoạt động đúng"]
  B{"Có khởi động executable?"}
  C["Kiểm tra path, ELF, loader, arch, permission"]
  D{"App trả HTTP/health?"}
  E["Logs, config, port, probes, resource limits"]
  F{"Chỉ lỗi DNS/TLS/timezone?"}
  G["CA, DNS, NSS, tzdata, environment"]
  H{"Chỉ lỗi ghi file?"}
  I["UID/GID, read-only rootfs, mounts, LSM"]
  J["Theo dõi SLO, CVE/scan/provenance"]
  A --> B
  B -->|"Không"| C
  B -->|"Có"| D
  D -->|"Không"| E
  D -->|"Có"| F
  F -->|"Có"| G
  F -->|"Không"| H
  H -->|"Có"| I
  H -->|"Không"| J
```

**Không sửa mọi lỗi bằng `USER root`, `--privileged`, tắt seccomp, `chmod 777` hoặc copy nguyên distro filesystem**. Hãy xác định dependency cần thiết, quyền hợp lệ hoặc cấu hình deployment sai, rồi sửa tối thiểu và test lại.

### 15.3. Đừng nhầm lỗi chức năng với lỗi an ninh

Ví dụ:

- Một service trả HTTP 200 nhưng sai timezone → lỗi correctness, không chứng minh container bị hack.
- Một binary static có ít package vulnerability findings → chưa chứng minh scanner đã nhận ra mọi module.
- Container bị `SIGTERM` sau rollout → có thể là lifecycle bình thường, không nhất thiết crash.
- `curl` không chạy trong final image → có thể là **thiết kế có chủ đích**, không phải thiếu package cần cho ứng dụng.
- `EPERM` khi mở file → có thể do UID/GID, LSM, read-only filesystem hoặc seccomp; cần phân loại, không mặc định nguyên nhân.

## 16. Tình huống thực tế và phân tích thiết kế

### Tình huống A — Chọn Alpine chỉ vì kích thước

Một team chuyển ứng dụng Python có native extension từ Debian sang Alpine vì image Alpine nhỏ hơn. Lúc build, một số wheels không tương thích `musl`; team cài thêm compiler và thư viện development vào final stage để ép chạy.

**Phân tích:** Image nhỏ ban đầu không còn nhỏ và việc biên dịch native extension có thể kéo theo dependency/ABI khác. Dữ liệu CVE/patch và khả năng support theo distro cũng thay đổi.

**Hướng xử lý:** Xác định extension có wheels hỗ trợ musl hay không; cân nhắc runtime-only Debian/distroless Python phù hợp hoặc build trên target ABI chính xác; loại compiler khỏi final, chạy integration tests và scan final image. Không biến việc “dùng Alpine” thành KPI bảo mật bắt buộc.

### Tình huống B — Copy Go binary vào `scratch` rồi báo file không tồn tại

Build Go app với CGO bật và một dependency C. Dockerfile final `FROM scratch` chỉ copy `/server`, chạy thất bại với lỗi giống “no such file”.

**Phân tích:** Binary có thể chứa `PT_INTERP` cho dynamic loader và `DT_NEEDED` cho libc. File executable tồn tại nhưng loader không có.

**Hướng xử lý:** Phân tích ELF qua `readelf`, xác định có thể build static đúng chức năng không. Nếu không, dùng distroless base/cc hoặc runtime-only image có ABI phù hợp; test đầy đủ đường DB/DNS/TLS. Không copy cả thư mục `/usr/lib` theo kiểu thử-sai.

### Tình huống C — `scratch` chạy HTTP nhưng HTTPS client thất bại

App được test `/healthz` local nhưng lần đầu gọi API HTTPS mới báo lỗi chứng chỉ.

**Phân tích:** HTTP inbound test không dùng trust store. Image `scratch` có thể thiếu CA bundle hoặc private CA tương ứng.

**Hướng xử lý:** Kiểm tra trust store, chain, hostname, proxy, clock, DNS và endpoint; đưa root certificates đáng tin vào image/runtime theo quy trình cập nhật. Thêm HTTPS integration tests và negative certificate test. **Không dùng `InsecureSkipVerify`/`--insecure` để đưa production chạy lại.**

### Tình huống D — Chạy UID 65532 nhưng không có home directory

Ứng dụng đặt cache trong `$HOME/.cache` hoặc tra tên user qua API hệ điều hành. `scratch` không có `/etc/passwd` hay home directory nên crash.

**Phân tích:** Numeric UID chạy được, nhưng app có thêm dependency ngầm là user database/home writable.

**Hướng xử lý:** Cấu hình cache directory riêng qua env, gắn volume/`tmpfs` có ownership phù hợp, hoặc thêm user DB tối thiểu. Tránh dùng root và mount toàn bộ host home làm workaround.

### Tình huống E — Scan báo “0 CVEs” cho static binary

Một đội scan `scratch` image và thấy không có OS package findings, rồi tuyên bố “không còn CVE”.

**Phân tích:** Go toolchain và dependencies có thể nằm **bên trong executable**, không xuất hiện như Debian package. Kernel/runtime trên node cũng là phạm vi riêng.

**Hướng xử lý:** Sinh SBOM từ build dependency metadata và final image, kiểm tra scanner có nhận diện Go modules/binary không, đối chiếu advisory và continuous rescan. Không dùng sự vắng mặt của output scanner làm bằng chứng duy nhất.

### Tình huống F — Không có shell nên on-call không điều tra được

Một service distroless có lỗi network không tái hiện được. On-call yêu cầu đổi image production sang một base đầy công cụ và cấp privileged.

**Phân tích:** Thiếu runbook debug được chuẩn bị trước, không phải bằng chứng distroless là quyết định sai. Việc thêm quyền quá lớn có thể mở rủi ro mới và làm khác môi trường.

**Hướng xử lý:** Structured logs, tracing, metrics, HTTP health, runtime logs/events, debug container riêng trong môi trường được phê duyệt và kiểm tra network từ đúng phạm vi. Chỉ dùng privileged/hostPID khi nhiệm vụ hạ tầng đã đánh giá và phê duyệt, không phải shortcut mặc định.

### Tình huống G — Java service được copy vào `scratch`

Một nhóm có file `app.jar` và tạo image:

```dockerfile
# MẪU SAI NẾU KHÔNG CÓ JAVA RUNTIME:
FROM scratch
COPY app.jar /app.jar
ENTRYPOINT ["java", "-jar", "/app.jar"]
```

**Phân tích:** JVM không tự xuất hiện trong `scratch`; chỉ copy JAR không đủ để chạy bytecode. Với ứng dụng Java còn cần JRE, CA, timezone, fonts/native libs tùy chức năng.

**Hướng xử lý:** Sử dụng runtime-only/distroless Java image phù hợp; có thể tạo custom JRE qua `jlink` theo workload nếu được hỗ trợ. Test class loading, HTTPS, timezone, native image/libs và patch lifecycle. Không đo chất lượng image bằng việc xóa JVM.

### Tình huống H — Secret bị xóa ở layer cuối

CI dùng `COPY . .` và context vô tình chứa `.env.production`; sau đó Dockerfile `RUN rm .env.production`. Image cuối không thấy file qua shell nhưng registry vẫn có layer chứa nội dung.

**Phân tích:** Layer model giữ lịch sử nội dung. Scanner secrets và review build context phải xem **mọi lớp/metadata**.

**Hướng xử lý:** Thu hồi/rotate secret bị lộ, ngăn leak ở build context, dùng `.dockerignore`/allowlist, BuildKit secret mount theo quy trình và xây lại image sạch. Xóa tag hoặc file ở final stage **không đủ** để xử lý exposure của các layer đã phát hành.

### Tình huống I — Version tag được pin nhưng CVE vẫn tồn tại

Một team cố định `gcr.io/distroless/static-debian12:nonroot` trong Dockerfile, nhiều tháng không rebuild. Scanner phát hiện lỗ hổng trong một thư viện hoặc thành phần runtime.

**Phân tích:** Tag tên đẹp không đại diện cho trạng thái patch hiện hành; ngay cả pin digest cũng không tự update.

**Hướng xử lý:** Xác minh advisory, base digest và ảnh hưởng thực tế, chọn bản đã khắc phục, rebuild, rescan, ký digest mới, rollout canary. Có chính sách refresh theo CVE dù source không đổi.

### Tình huống J — Build image đa kiến trúc nhưng triển khai bị `exec format error`

CI build trên `linux/amd64` và push tag duy nhất. Kubernetes schedule Pod tới node `arm64`, runtime tải image không phù hợp hoặc executable lại là `amd64`.

**Phân tích:** Image tag và Go binary target architecture không được kiểm chứng đồng bộ.

**Hướng xử lý:** Dùng buildx/platform build được hỗ trợ, tạo multiarch image index, ký/scan theo digest và kiểm tra image index/per-platform manifests. Test khởi động trên từng kiến trúc thực, không chỉ đọc tag.

## 17. Bài tập và tự đánh giá

### Bài tập 1 — Chọn image theo yêu cầu

Với mỗi workload, đề xuất `scratch`, distroless phù hợp hoặc minimal distro image và giải thích:

| Workload | Dependency gợi ý | Lựa chọn có cơ sở? |
|---|---|---|
| Go HTTP API thuần Go, chỉ dùng stdout và HTTPS client | Có thể build static, cần CA trust | ? |
| Node.js service dùng native addon | Cần Node runtime và native ABI phù hợp | ? |
| Python worker dùng các wheels biên dịch C | Cần Python runtime và native libs | ? |
| Rust tool đã kiểm chứng static trên target musl | Ít runtime libs, có thể cần CA/tz | ? |
| Java web app từ JAR | Cần JRE hoặc native-image theo cách build | ? |
| C++ service có plugin `dlopen` | Dynamic linker và các shared libs | ? |

**Gợi ý:** Không chọn `scratch` cho mọi hàng. Phải chứng minh dependency chain trước; app có thể chọn distroless ngôn ngữ/ABI hoặc runtime-only image nếu static không phù hợp.

### Bài tập 2 — Review Dockerfile anti-pattern

```dockerfile
# MẪU CỐ Ý CÓ VẤN ĐỀ — CHỈ ĐỂ REVIEW:
FROM ubuntu:latest
WORKDIR /app
COPY . .
RUN apt-get update && apt-get install -y gcc git curl
RUN echo "TOKEN=example" > .env && rm .env
EXPOSE 80
CMD sh -c './server'
```

Hãy tìm ít nhất tám vấn đề: tag trôi, context rộng, build tools trong runtime, secret trong layer, shell-form, UID 0, package version không được kiểm soát, port thấp, không có SBOM/digest/provenance, không tách build/runtime và có thể còn nhiều vấn đề khác.

**Yêu cầu:** Viết thiết kế thay thế multi-stage, chỉ copy artifact cần, `USER` non-root, exec-form `ENTRYPOINT`, port 8080, pin base digest và có test.

### Bài tập 3 — Đọc `readelf`

Cho giả định:

```text
ELF interpreter: /lib64/ld-linux-x86-64.so.2
NEEDED: libc.so.6
NEEDED: libcrypto.so.3
```

1. Binary này có thể chạy ngay trong một `scratch` trống không?
2. Vì sao `COPY /server /server` vẫn có thể sinh lỗi “no such file or directory”?
3. Nên phân tích transitive libraries bằng công cụ nào?
4. Khi nào chọn distroless `base`/`cc` thay vì `static`?
5. Vì sao việc copy bừa toàn bộ `/lib` và `/usr/lib` là không tối ưu?

**Gợi ý:** Loader và libraries là dependency runtime; kiểm tra ELF metadata trong builder và chọn runtime ABI phù hợp.

### Bài tập 4 — Phân biệt kiểm thử HTTP và TLS

Một service `scratch` trả `200` cho `/healthz`, nhưng outbound TLS fails.

Hãy lập bảng giả thuyết:

- CA bundle thiếu/chưa cập nhật.
- Private CA không được tin.
- Server hostname không khớp certificate.
- Clock sai hoặc certificate hết hạn.
- DNS/network proxy lỗi.
- Client thư viện dùng trust store khác `SSL_CERT_FILE`.

Gắn với mỗi giả thuyết **một cách kiểm chứng an toàn**, không dùng flag tắt TLS certificate verification.

### Bài tập 5 — Kiểm tra quyền chạy non-root

Với Dockerfile `scratch` trong bài:

1. `USER 65532:65532` có cần `/etc/passwd` để runtime Linux khởi chạy tiến trình không?
2. Khi nào `/etc/passwd`/home directory lại cần?
3. App muốn ghi `/tmp` với rootfs read-only thì làm sao?
4. Capabilities và seccomp có do `FROM scratch` tự động siết chặt hơn không?
5. Làm sao xác minh người dùng/entrypoint từ image metadata và runtime?

**Gợi ý:** Tách **image file contents** khỏi **runtime policy**; numeric UID khác tên user.

### Bài tập 6 — Phân tích SBOM và scanner

Hai image:

- **A:** Minimal Debian image, scanner phát hiện 12 OS packages và không có CVE vượt policy.
- **B:** `scratch` chứa một static executable, scanner phát hiện 0 OS packages và 0 CVE.

Hỏi:

1. Có thể kết luận B an toàn hơn A không?
2. Cần SBOM/build metadata nào để phát hiện thư viện Go/Rust nhúng vào binary?
3. CVE kernel/runtime sẽ được xử lý ở đâu?
4. Cần trường nào để nối SBOM với deployed image digest?
5. Vì sao scan pass tại build không bảo đảm sau sáu tháng không có CVE?

**Gợi ý:** Ít package được nhận diện không bằng ít dependency hoặc ít lỗ hổng thực.

### Bài tập 7 — Lập chiến lược debug distroless

Một container production không có shell, báo lỗi kết nối DB. Hãy đưa ra **sáu bước không yêu cầu mở quyền privileged** để điều tra:

1. Kiểm tra readiness/liveness, status, exit code và restart count.
2. Đọc logs/metrics/traces và tương quan mốc thời gian rollout.
3. Xác nhận network policy/DNS/service auth ở tầng được phép.
4. Xác nhận CA trust/secret/config và UID/volume permissions.
5. Tái hiện trên staging với cùng binary/digest và môi trường tương đồng.
6. Sử dụng debug container hoặc công cụ node theo runbook có RBAC/audit nếu thực sự cần.

**Gợi ý:** Không chuyển image production sang một base đầy công cụ khi chưa xác định nguyên nhân.

### Bài tập 8 — Thiết kế CI quality gates

Thiết kế pipeline release cho hai targets `scratch` và distroless của lab. Viết thứ tự và bằng chứng cho:

- Base digest và source provenance.
- Static/dynamic ELF + target arch.
- Unit/integration tests, signal shutdown.
- App non-root, read-only filesystem, capabilities/seccomp.
- CA/DNS/timezone/volume compatibility.
- SBOM source và final image.
- CVE scanning với coverage assessment.
- Secret/layer/history scanning.
- Signature/provenance and admission.
- Canary và continuous rescan.

**Tiêu chí:** Mỗi gate phải có lý do và bằng chứng PASS/FAIL, không chỉ là tên công cụ.

### Bài tập 9 — Quyết định giữa distroless `static` và `base`

Một service Go có hai phiên bản:

- V1 chỉ dùng standard library và `CGO_ENABLED=0`.
- V2 thêm thư viện sử dụng native `libsqlite3` qua CGO.

Hãy quyết định vì sao `static` hoặc `scratch` có thể phù hợp với V1 nhưng cần đánh giá lại với V2. Nêu cách kiểm tra `readelf`, thư viện transitive, licensing, filesystem access, database file permissions và cách kiểm thử hai build.

### Bài tập 10 — Threat model cho một image nhỏ

Một image chỉ 8 MB, dùng UID 0, mount Docker socket host, chứa registry token và được chạy `--privileged`; một image khác lớn hơn, chạy non-root, không mount secret/host socket, có RuntimeDefault và image signing.

Hãy phân tích vì sao size **không phải yếu tố quyết định duy nhất**. Liệt kê những control cần có theo thứ tự khẩn cấp và phân biệt control ở **image**, **runtime**, **host** và **supply chain**.

## 18. Checklist review image trước khi phát hành

### 18.1. Build và dependency

- [ ] Đã biết ứng dụng chạy bằng ELF tĩnh, ELF động, interpreter/JVM/.NET runtime nào.
- [ ] Nếu dùng `scratch`, đã kiểm tra ELF architecture, `PT_INTERP`, `DT_NEEDED` và các runtime data files.
- [ ] Nếu dùng distroless, đã chọn đúng dòng `static`/`base`/`cc`/ngôn ngữ và ABI.
- [ ] Không dùng Alpine/musl chỉ vì size nếu native dependencies cần glibc và chưa được test.
- [ ] Multi-stage build tách compiler, git, headers, package manager khỏi final runtime.
- [ ] Builder và final base image đến từ nguồn tin cậy; phiên bản/digest được quản lý và cập nhật.
- [ ] Build context có allowlist/`.dockerignore` phù hợp, không chứa secret.
- [ ] Build-time secret được cấp bằng cơ chế bảo vệ, không tồn tại trong history/layer/log.
- [ ] Đã kiểm tra khả năng build lại theo source commit, dependency lock và target platform.

### 18.2. Runtime và chức năng

- [ ] App chạy bằng numeric UID/GID không đặc quyền; không phụ thuộc UID 0 nếu không có lý do.
- [ ] App nghe port phù hợp và không cần capabilities không cần thiết.
- [ ] Exec-form `ENTRYPOINT` chạy đúng binary, không cần `/bin/sh` trong image production.
- [ ] Read-only root filesystem và writable paths/volumes được thiết kế rõ.
- [ ] CA certificate trust store, TLS hostname checking và private CA (nếu có) được test.
- [ ] DNS, IPv4/IPv6, proxy và NetworkPolicy đường cần thiết được thử.
- [ ] Timezone/locale, user database, font/templates/models có đủ khi chức năng cần.
- [ ] SIGTERM/shutdown, exit code, graceful termination và timeouts hoạt động.
- [ ] HTTP/gRPC/readiness/liveness probes không phụ thuộc vào shell/curl vắng mặt.
- [ ] App có structured logs, metrics/tracing và runbook debug không yêu cầu privileged.
- [ ] Resource requests/limits được cấu hình và đo trên môi trường đích.

### 18.3. Bảo mật chuỗi cung ứng

- [ ] SBOM có đủ thông tin của final artifact và dependency build, đặc biệt static modules.
- [ ] Scanner kiểm tra OS/app/runtime components và mức độ bao phủ được đánh giá.
- [ ] CVE được triage theo advisory/package release/reachability/risk; ngoại lệ có owner/expiry.
- [ ] Không có registry token, signing key, cloud credential trong image, layers hoặc config.
- [ ] Final image được ký và liên kết provenance theo digest nếu policy yêu cầu.
- [ ] Registry pull/push permission và deployment admission được kiểm soát.
- [ ] Có lịch refresh base digest và rebuild/rescan khi có CVE mới.
- [ ] Kernel/CRI/OCI runtime trên host cũng có inventory/patch policy, không chỉ scan image.

### 18.4. Rollout và vận hành

- [ ] Đã test đúng kiến trúc/node pool và phiên bản Kubernetes/runtime/LSM hỗ trợ.
- [ ] Có canary, SLO/error budget thresholds và cơ chế rollback về digest được duyệt.
- [ ] Debug image được kiểm soát riêng, không phát hành nhầm vào production.
- [ ] Không dùng `--privileged`, hostPath/socket host, `CAP_SYS_ADMIN` chỉ để “sửa lỗi”.
- [ ] Phân loại lỗi thiếu loader/CA/DNS/user/volume trước khi nới bảo vệ.
- [ ] Có thông tin owner, image digest, SBOM/signature, build commit, ngày duyệt và kết quả kiểm thử.

## 19. Các nguyên tắc ghi nhớ

1. **Minimal không nhất thiết là distroless:** một Alpine image nhỏ vẫn có thể chứa BusyBox shell và `apk`.
2. **Distroless không đồng nghĩa scratch:** distroless có thể chứa thư viện/runtime và dữ liệu hệ thống cần thiết, còn `scratch` bắt đầu gần như rỗng.
3. **Static không đồng nghĩa không có dependency:** binary tĩnh vẫn dùng kernel, CA/DNS/timezone/config và có thể nhúng thư viện có CVE.
4. **Không shell không đồng nghĩa không RCE:** attacker có thể lạm dụng app, interpreter, syscalls, network và quyền được cấp.
5. **Size không thay bảo mật:** cần quan tâm patch cadence, source trust, ABI, SBOM, runtime privilege, credential và testing.
6. **Multi-stage có ích khi final stage thật sự tối giản:** không copy thừa compiler/cache/secret từ builder.
7. **UID numeric có thể chạy không cần `/etc/passwd`**, nhưng ứng dụng lookup tên user/home vẫn cần được xử lý.
8. **TLS phải còn được xác minh:** thiếu CA cần khắc phục đúng, tuyệt đối không chọn tắt certificate validation làm giải pháp production.
9. **Debug phải được thiết kế:** logs/metrics/traces, runtime observation, debug image riêng, ephemeral container có RBAC và audit.
10. **Artifact final phải được chứng minh:** digest, SBOM, scan, signature/provenance, tests và runtime health.
11. **Không pin một digest mãi mãi:** có kế hoạch vá, rebuild, rescan, canary và rollback.
12. **Host là ranh giới độc lập:** container image nhỏ không thay việc cập nhật kernel/runtime hoặc giới hạn Pod.

## 20. Tài liệu tham khảo

- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): xây dựng artifact trong builder và copy sang final stage.
- [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM scratch`, `USER`, `COPY`, `ENTRYPOINT`, `ARG` và build stages.
- [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/): cách quản lý base, dependencies, layer, context và reproducibility.
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): tránh đưa build-time secrets vào image layers hoặc build arguments.
- [GoogleContainerTools — Distroless](https://github.com/GoogleContainerTools/distroless): dòng image distroless, variants, debug tags và hướng dẫn sử dụng.
- [Open Container Initiative — Image Specification](https://github.com/opencontainers/image-spec): format, image config, layers, image manifest/index và digest.
- [Go — cgo documentation](https://pkg.go.dev/cmd/cgo): quan hệ Go với thư viện C và cross-compilation.
- [Go — net package](https://pkg.go.dev/net): cơ chế DNS/resolver và hành vi thư viện mạng.
- [Go — crypto/x509 package](https://pkg.go.dev/crypto/x509): xác thực chứng chỉ, trust roots theo nền tảng.
- [Linux manual — execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html): điều kiện thực thi chương trình và một số lỗi khi loader vắng mặt.
- [SPDX — Specification](https://spdx.dev/specifications/): mô hình dữ liệu SBOM và thông tin nguồn gốc.
- [CycloneDX — Standard](https://cyclonedx.org/): định dạng SBOM và dữ liệu liên quan supply chain.
- [Sigstore — Documentation](https://docs.sigstore.dev/): ký và xác minh artifact theo danh tính/provenance phù hợp.
- [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/): tiêu chí độ tin cậy và nguồn gốc build.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root, read-only filesystem, Linux capabilities, seccomp.
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): health probes không phụ thuộc shell.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline và Restricted theo chính sách.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): quản lý rủi ro image, runtime, host và registry.

Các URL trên là tài liệu tham khảo theo chủ đề. Khi áp dụng trong tổ chức, **đối chiếu nội dung và phiên bản tài liệu tương ứng với Docker/BuildKit, ngôn ngữ, distro, runtime và Kubernetes thực tế**; không giả định mọi tag, phiên bản, đường dẫn hoặc tính năng giống nhau.

## Tổng kết

Thiết kế image tốt không được đo bằng một con số MB. Một image có giá trị bảo mật khi **chỉ giữ các thành phần thực sự cần cho runtime**, không để lại build tools/secret, có danh tính và permission phù hợp, xử lý đúng thư viện/CA/DNS/timezone/filesystem, được tạo từ nguồn có thể kiểm chứng và có khả năng rebuild/vá kịp thời.

**Minimal distro image** thích hợp khi ứng dụng vẫn cần một phần userland; **distroless** phù hợp khi muốn một runtime chuyên biệt không mang shell/package manager dư; **`scratch`** phù hợp khi có thể đóng gói executable và toàn bộ dữ liệu runtime cần thiết một cách có chủ đích. Không một lựa chọn nào tự thay được bảo mật mã nguồn, Kubernetes policy, network/secret isolation, SBOM/CVE management hay cập nhật Linux host.

Trong pipeline DevSecOps, kết quả cần là **image nhỏ ở mức hợp lý, hoạt động đúng, được giám sát, được ký/scan, dễ truy vết và có đường khôi phục** — không phải image nhỏ nhất bằng mọi giá.




