# Kiểm thử cùng artifact trên các nền tảng được tuyên bố hỗ trợ

Một ứng dụng container có thể được phát hành cho nhiều nền tảng như linux/amd64, linux/arm64 hoặc các biến thể OS/architecture khác. Để bảo đảm mỗi nền tảng thực sự chạy được, pipeline cần kiểm thử artifact đã phát hành trên các môi trường tương ứng, thay vì chỉ kiểm tra build thành công. Việc build được một binary cho kiến trúc đích không chứng minh binary đó chạy đúng trên host thật; chạy qua emulator cũng không thay thế hoàn toàn kiểm thử native.

Với image đa nền tảng, một release thường được tham chiếu bằng digest của OCI image index. Index trỏ tới các manifest con theo platform. Khi pull cùng một index digest trên amd64 và arm64, runtime chọn manifest phù hợp; vì vậy hai host dùng cùng release digest nhưng nhận image config và layer khác nhau theo kiến trúc. Pipeline cần kiểm thử từng biến thể được công bố, ghi lại index digest, child manifest digest, platform thực tế, kết quả test và host/runtime đã chạy test.

Trong chương **Tính tương thích giữa kiến trúc CPU và hệ điều hành**, người học tìm hiểu cách xác định nền tảng hỗ trợ và kiểm chứng artifact trên từng nền tảng đó. Nội dung thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nơi người học thực hành đóng gói và chạy image, quản lý network, storage, tài nguyên, bảo mật và vòng đời triển khai.

## 1. Mục tiêu của kiểm thử đa nền tảng

Một image có thể build thành công nhưng vẫn lỗi khi chạy trên một nền tảng cụ thể. Nguyên nhân có thể đến từ:

- Binary được build sai kiến trúc CPU.
- Image thiếu manifest cho một platform đã tuyên bố hỗ trợ.
- Runtime image không có dynamic loader hoặc shared library tương thích.
- Khác biệt glibc/musl, ABI, syscall hoặc kernel feature.
- Dependency native chỉ có artifact cho một số kiến trúc.
- Ứng dụng giả định byte order, instruction set hoặc hành vi CPU cụ thể.
- Khác biệt filesystem, network stack, cgroup hoặc runtime configuration của host.
- Image Windows không tương thích phiên bản Windows host/container base.

Mục tiêu kiểm thử là xác nhận artifact được phát hành có thể được pull, khởi chạy, vận hành và đáp ứng yêu cầu trên từng nền tảng đã công bố. Kết quả phải gắn với digest cụ thể để khi phát hành hoặc rollback có thể biết chính xác biến thể nào đã được kiểm chứng.

### 1.1. Phân biệt build, emulation và native test

| Hoạt động | Điều chứng minh | Điều chưa chứng minh |
|---|---|---|
| Cross-build | Toolchain tạo được output cho target platform | Output chạy đúng trên host thật |
| Build native | Builder chạy trên kiến trúc đích và tạo artifact | Ứng dụng hoạt động đúng trong runtime production |
| Test bằng QEMU/emulation | Một số hành vi có thể chạy trong môi trường mô phỏng | Hiệu năng, timing, kernel behavior và mọi instruction giống native |
| Test trên native runner | Artifact chạy trên CPU/OS thật của platform | Không tự chứng minh mọi biến thể host/kernel đều tương thích |
| Production canary | Artifact hoạt động trong một phần môi trường production | Không tự bao phủ mọi region, node type hoặc tải cực đại |

Nên kết hợp kiểm tra manifest, native test, integration test và test trên môi trường triển khai đại diện. QEMU hữu ích để mở rộng khả năng test nhưng cần ghi rõ kết quả là emulated.

### 1.2. “Cùng artifact” nghĩa là gì với image đa nền tảng?

Với image chỉ dành cho một platform, digest manifest thường xác định một image manifest cụ thể. Với image đa nền tảng, digest của OCI image index xác định tập manifest theo platform:

~~~text
registry.example.com/team/orders-api@sha256:INDEX_DIGEST
                         |
                         v
                  OCI image index
                         |
              +----------+----------+
              |                     |
              v                     v
       linux/amd64             linux/arm64
       manifest A              manifest B
          |                       |
       config A                config B
       layers A                layers B
~~~

Hai host pull cùng index digest nhưng chọn child manifest khác nhau. Đây vẫn là cùng một release đa nền tảng đã được phát hành, nhưng không phải cùng một bộ byte layer. Vì vậy, hồ sơ test cần ghi index digest và child manifest digest mà runtime đã chọn.

Không rebuild image riêng trong từng job test nếu mục tiêu là kiểm tra cùng artifact. Build một lần, push, lấy digest, sau đó mọi test job pull đúng digest đó.

## 2. Khai báo ma trận nền tảng hỗ trợ

Trước khi build, xác định rõ platform mà sản phẩm cam kết hỗ trợ. Với Linux container, platform thường có dạng:

~~~text
linux/amd64
linux/arm64
linux/arm/v7
~~~

Một số image có thể khai báo variant hoặc các thuộc tính platform khác. Không suy luận hỗ trợ chỉ từ kiến trúc CPU của runner. Cần xác định cả OS, architecture, variant, libc, runtime và yêu cầu kernel nếu chúng ảnh hưởng ứng dụng.

Ví dụ ma trận:

| Platform công bố | Runner kiểm thử | Runtime/host cần chú ý |
|---|---|---|
| linux/amd64 | Linux x86_64 native runner | Kernel, container runtime, cgroup và libc của image |
| linux/arm64 | Linux ARM64 native runner | ARM64 CPU, kernel và dependency native |
| linux/arm/v7 | ARMv7 native device/runner | Variant CPU, ABI và dependency 32-bit |
| windows/amd64 | Windows container host phù hợp | Windows build/version và process/isolation mode |

Đây là ví dụ; chỉ liệt kê platform mà đội phát triển có khả năng build, test và hỗ trợ vận hành. Nếu không có runner native cho một platform, ghi rõ giới hạn và loại bằng chứng hiện có.

### 2.1. Không tuyên bố platform chỉ vì Buildx chấp nhận flag

Lệnh buildx với danh sách platform có thể tạo manifest đa nền tảng nếu builder và Dockerfile hỗ trợ. Việc lệnh hoàn tất không chứng minh mọi dependency native có sẵn hoặc ứng dụng chạy đúng.

Kiểm tra:

- Base image có manifest cho từng platform không.
- Package repository có package tương ứng không.
- Compiler và linker tạo đúng target architecture không.
- Binary và shared library trong image cuối có cùng ABI tương thích không.
- Runtime host hỗ trợ syscall và kernel feature mà ứng dụng cần không.
- Các extension/plugin được đóng gói có binary cho mọi target không.

Nếu một platform chưa có dependency hoặc chưa có native test, không nên quảng bá nó như một platform đã được xác minh đầy đủ.

## 3. Build một lần và phát hành image index

Dùng Buildx để build và push image đa nền tảng:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/orders-api:1.4.2 \
  --push \
  .
~~~

Sau khi push, lấy digest từ kết quả build hoặc truy vấn registry. Lưu digest đầy đủ của image index làm định danh release. Không dùng tag mutable trong các test job sau đó.

### 3.1. Xem các platform trong image

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api:1.4.2
~~~

Lệnh hiển thị digest và các platform được công bố. Sau khi có digest, truy vấn trực tiếp:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api@sha256:INDEX_DIGEST
~~~

Kiểm tra danh sách manifest con, architecture, OS và variant. Nếu một platform bị thiếu, build/push release chưa đáp ứng ma trận hỗ trợ.

### 3.2. Không test bằng tag có thể thay đổi

Tag 1.4.2 có thể bị ghi đè nếu registry policy cho phép. Test job cần nhận digest được pipeline build tạo ra:

~~~text
IMAGE=registry.example.com/team/orders-api@sha256:INDEX_DIGEST
~~~

Lưu giá trị này như output bất biến của build job hoặc release artifact. Test job không nên tự resolve tag lần nữa vì tag có thể đã đổi giữa build và test.

### 3.3. Ghi metadata nguồn và build

Gắn OCI labels như source revision và version giúp truy vết:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --label org.opencontainers.image.revision=GIT_COMMIT \
  --label org.opencontainers.image.version=1.4.2 \
  --tag registry.example.com/team/orders-api:1.4.2 \
  --push \
  .
~~~

Labels là metadata tự khai báo, không thay thế provenance hoặc chữ ký. Lưu commit, pipeline run ID, builder version, base image digest, build parameters không nhạy cảm và output digest cùng nhau.

## 4. Kiểm tra manifest và image thực tế theo platform

Trên từng runner native, pull cùng index digest:

~~~bash
docker pull --platform linux/amd64 registry.example.com/team/orders-api@sha256:INDEX_DIGEST
~~~

Trên runner ARM64:

~~~bash
docker pull --platform linux/arm64 registry.example.com/team/orders-api@sha256:INDEX_DIGEST
~~~

Docker chọn manifest con phù hợp với platform được chỉ định, nếu index có entry tương ứng. Nếu manifest không tồn tại hoặc không tương thích, pull có thể thất bại.

### 4.1. Kiểm tra platform trên runner

~~~bash
docker info --format 'os={{.OSType}} arch={{.Architecture}}'
uname -s
uname -m
~~~

docker info mô tả daemon; uname mô tả kernel của môi trường đang chạy lệnh. Trong runner có containerized job hoặc remote Docker daemon, hai môi trường có thể không giống nhau. Cần ghi identity của Docker context/daemon và host runner.

### 4.2. Kiểm tra image config

~~~bash
docker image inspect --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}} variant={{.Variant}} repo_digests={{json .RepoDigests}}' registry.example.com/team/orders-api@sha256:INDEX_DIGEST
~~~

Output cho biết image ID/config digest và platform của image cục bộ được chọn. RepoDigests có thể chứa digest của manifest được pull hoặc tham chiếu registry tùy cách Docker lưu metadata và phiên bản. Giữ nguyên output, không suy ra index digest và child manifest digest là cùng một giá trị.

### 4.3. Xác minh digest của child manifest

docker buildx imagetools inspect hiển thị digest của index và các manifest con. Có thể dùng công cụ OCI/registry phù hợp để truy vấn manifest cho đúng platform. Ghi:

- Index digest dùng trong deployment.
- Platform được yêu cầu trên runner.
- Child manifest digest được chọn.
- Image config digest/Image ID từ Docker Engine.
- OS, architecture và variant thực tế.

Đây là chuỗi bằng chứng giúp nối release đa nền tảng với image mà host đã chạy.

## 5. Test trên native runner

Native runner là máy có CPU architecture và OS thực tế của platform cần xác minh. Nếu sản phẩm tuyên bố hỗ trợ linux/arm64, ít nhất một job kiểm thử cần chạy trên Linux ARM64 native environment có container runtime tương thích.

Một matrix CI có thể gồm:

~~~yaml
strategy:
  fail-fast: false
  matrix:
    include:
      - platform: linux/amd64
        runner: ubuntu-x64
      - platform: linux/arm64
        runner: ubuntu-arm64
~~~

Tên runner chỉ là ví dụ; thay bằng label runner thật của nền tảng CI. Không giả định ubuntu-latest có thể chạy native mọi kiến trúc.

### 5.1. Pull cùng digest trong từng job

Mỗi job nhận cùng biến IMAGE chứa index digest:

~~~bash
docker pull --platform "$TARGET_PLATFORM" "$IMAGE"
~~~

Sau đó ghi lại image config digest, platform và manifest con. Không chạy docker build trong test job nếu cần bảo đảm mọi platform kiểm thử cùng một release artifact.

### 5.2. Chạy smoke test

~~~bash
docker run --rm \
  --platform "$TARGET_PLATFORM" \
  "$IMAGE" \
  --version
~~~

Ví dụ này giả định ứng dụng hỗ trợ đối số --version. Thay bằng lệnh kiểm tra thực tế của ứng dụng. Nếu image dùng ENTRYPOINT cố định và không hỗ trợ override theo cách trên, chạy container theo cấu hình mặc định và kiểm tra endpoint health.

### 5.3. Kiểm tra ứng dụng khởi động và dừng

Kiểm tra:

- Container khởi động với user và command dự kiến.
- Ứng dụng mở đúng port và bind đúng interface.
- Health/readiness đạt yêu cầu trong thời gian giới hạn.
- SIGTERM được xử lý và ứng dụng shutdown có kiểm soát.
- Exit code phản ánh kết quả.
- Không có restart loop hoặc lỗi loader/library.

Ví dụ:

~~~bash
docker run -d --name platform-smoke "$IMAGE"
docker inspect platform-smoke
docker logs --timestamps platform-smoke
docker stop --time 30 platform-smoke
docker inspect -f '{{.State.ExitCode}}' platform-smoke
docker rm platform-smoke
~~~

Trong pipeline thực tế, đặt timeout và cleanup bằng trap hoặc cơ chế CI always() để container không tồn tại sau khi job thất bại. Lệnh trên là khung minh họa; cần cấu hình port, environment và volume phù hợp ứng dụng.

## 6. Kiểm thử chức năng và integration trên từng platform

Smoke test chỉ chứng minh ứng dụng có thể khởi động và vượt qua một kiểm tra ngắn. Bộ test cho mỗi platform nên bao gồm:

- Unit/integration test của ứng dụng trong container.
- Kiểm tra kết nối database, cache, message broker và dịch vụ ngoài.
- Kiểm tra TLS, CA certificate và DNS.
- Đọc/ghi file vào filesystem và volume.
- Kiểm tra permission, UID/GID và user không đặc quyền.
- Kiểm tra network mode và port binding cần thiết.
- Kiểm tra signal, child process và graceful shutdown.
- Kiểm tra resource limits và hành vi khi thiếu CPU/memory.
- Kiểm tra health/readiness và log.
- Kiểm tra hành vi dưới tải đại diện nếu platform có đặc tính hiệu năng khác.

Test suite cần chạy trên image đã pull từ digest, không chạy trực tiếp binary trong workspace của runner rồi suy ra container image tương thích.

### 6.1. Test dependency native

Các dependency như OpenSSL, database driver, image codec, compression library, browser engine hoặc extension C/C++ có thể khác theo platform. Kiểm tra:

- Package thực sự có trong image.
- Dynamic loader và shared library được tìm thấy.
- Plugin hoặc native extension được build đúng architecture.
- Version và ABI tương thích.
- Không có fallback âm thầm sang implementation không được hỗ trợ.

### 6.2. Test filesystem và quyền

Filesystem behavior có thể khác theo host, storage driver và OS. Kiểm tra:

- Case sensitivity của path nếu ứng dụng phụ thuộc.
- File permission, ownership và UID/GID.
- Symlink và hard link theo nhu cầu.
- Atomic rename và locking.
- Read-only root filesystem nếu sản phẩm yêu cầu.
- Volume và bind mount trên runtime đích.

Không chỉ test filesystem của image layer. Production thường mount volume hoặc bind mount và có thể thay đổi quyền/behavior.

### 6.3. Test network và TLS

Kiểm tra DNS resolution, outbound connection, port binding, IPv4/IPv6 nếu được hỗ trợ, proxy environment, TLS handshake và CA bundle. Nếu platform có chính sách network hoặc kernel khác, chạy integration test trong môi trường đại diện.

Không đóng gói private key hoặc production secret vào test image. Dùng test credential có scope tối thiểu và được cấp từ secret manager của CI.

## 7. QEMU và emulation: dùng đúng mục đích

QEMU user-mode emulation và binfmt_misc có thể cho phép chạy executable khác architecture trên host. Buildx thường dùng emulation cho một số build stage khi builder không có native worker tương ứng.

Emulation hữu ích khi:

- Chạy smoke test nhanh cho target platform chưa có runner.
- Kiểm tra binary có khởi động cơ bản hay không.
- Thực hiện một số bước build cross-platform.
- Mở rộng kiểm tra sớm trước khi native runner sẵn sàng.

Nhưng emulation có giới hạn:

- Hiệu năng và timing khác native.
- Một số syscall, instruction hoặc kernel interaction có thể không phản ánh host thật.
- Test concurrency, memory pressure và I/O có thể cho kết quả khác.
- Một số phần mềm phát hiện môi trường ảo hóa hoặc phụ thuộc instruction đặc thù.
- QEMU không mô phỏng đầy đủ phiên bản kernel và driver của mọi host.

Vì vậy, đánh dấu rõ test là emulated hoặc native. Nếu sản phẩm tuyên bố hỗ trợ platform production quan trọng, phải có native evidence theo chính sách phát hành.

### 7.1. Phân biệt target build và runtime host

Lệnh build:

~~~bash
docker buildx build --platform linux/arm64 -t orders-api:arm64 .
~~~

chỉ yêu cầu tạo artifact target ARM64. Nếu builder đang chạy trên amd64, việc build có thể dùng cross-compiler hoặc QEMU cho build stage. Nó không chứng minh image đã chạy trên ARM64 host.

### 7.2. Ghi nhận môi trường emulation

Nếu dùng emulation, ghi:

- QEMU version hoặc image/tool version.
- binfmt handler nếu liên quan.
- Host architecture.
- Target platform.
- BuildKit version và builder driver.
- Test suite và phần nào bị giới hạn.

Không gộp kết quả QEMU và native vào cùng một nhãn pass mà không phân biệt.

## 8. Khác biệt OS và kernel

OCI platform mô tả OS và architecture của image, nhưng container dùng kernel của host theo mô hình container runtime. Với Linux container, image filesystem không mang theo một kernel Linux riêng. Vì vậy, cùng image có thể chịu ảnh hưởng của kernel version, syscall, cgroup, security module và runtime configuration trên host.

### 8.1. Linux kernel compatibility

Kiểm tra các yêu cầu:

- Kernel version tối thiểu của ứng dụng hoặc runtime.
- Syscall cần thiết và feature flags.
- cgroup v1/v2 và controller được bật.
- Namespaces, seccomp, AppArmor hoặc SELinux policy.
- Filesystem/storage driver và mount options.
- CPU features và instruction set.

Nếu ứng dụng cần một syscall hoặc kernel feature mới, image build thành công không bảo đảm host cũ có thể chạy.

### 8.2. Windows containers

Windows container có yêu cầu tương thích giữa image base version và Windows host. Process isolation và Hyper-V isolation có đặc điểm khác nhau; không nên áp dụng giả định Linux container rằng mọi host kernel tương thích với mọi image.

Nếu tuyên bố hỗ trợ Windows containers:

- Ghi Windows base image version/build.
- Ghi host Windows version/build đã test.
- Xác định process isolation hay Hyper-V isolation.
- Kiểm tra runtime và container mode.
- Test trên host Windows tương ứng với môi trường khách hàng.

Không coi windows/amd64 là mô tả đủ chi tiết cho mọi compatibility requirement của Windows container.

## 9. Kiểm thử resource và hiệu năng theo platform

Các platform có thể khác CPU frequency, core count, memory bandwidth, storage và network. Không so sánh số liệu hiệu năng giữa hai kiến trúc nếu chưa chuẩn hóa môi trường.

Nên đo:

- Thời gian khởi động và readiness.
- CPU utilization và throttling.
- Memory working set, peak memory và OOM behavior.
- Throughput và latency p50/p95/p99.
- Disk I/O, fsync và volume behavior.
- Network throughput và connection handling.
- Garbage collection hoặc runtime pause nếu ứng dụng có.
- Hiệu quả khi chạy dưới resource limit production.

Thiết lập baseline riêng cho mỗi platform. Mục tiêu tương thích có thể yêu cầu cùng kết quả chức năng nhưng ngưỡng hiệu năng khác nhau theo phần cứng.

### 9.1. Kiểm tra CPU feature

Một binary có thể được build với instruction set mới hơn khả năng của một số CPU trong cùng architecture family. Nếu build tối ưu cho host builder cụ thể, artifact có thể lỗi illegal instruction trên CPU cũ hơn.

Build theo baseline CPU được hỗ trợ, hoặc phát hành các variant có yêu cầu CPU rõ ràng. Test trên ít nhất một CPU đại diện cho mức thấp nhất trong ma trận hỗ trợ.

### 9.2. Memory và cgroup

Kiểm tra container dưới memory limit và CPU quota tương tự production. Kernel/cgroup version có thể ảnh hưởng cách runtime báo cáo và áp dụng resource. Kiểm tra cả memory limit, OOM event, CPU throttling và process count nếu ứng dụng nhạy với chúng.

## 10. CI matrix kiểm thử cùng digest

Một pipeline nên tách build job khỏi test matrix:

~~~text
                 Build once
                     |
                     v
              Push multi-platform
                     |
                     v
               Resolve index digest
                     |
          +----------+----------+
          |                     |
          v                     v
    Native amd64 job       Native arm64 job
    pull same digest       pull same digest
    test child manifest    test child manifest
          |                     |
          +----------+----------+
                     |
                     v
             Aggregate evidence
                     |
                     v
             Release/promotion gate
~~~

### 10.1. Build job

Build một lần:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/orders-api:commit-123 \
  --push \
  --metadata-file build-metadata.json \
  .
~~~

Lấy index digest từ metadata hoặc registry, kiểm tra manifest index và publish output IMAGE_REF cho các job test. File metadata có thể chứa thông tin build; bảo vệ theo policy.

### 10.2. Test job theo matrix

Mỗi job:

1. Chạy trên runner native được gán platform.
2. Đọc cùng IMAGE_REF đã được build job phát hành.
3. Pull với --platform cụ thể.
4. Ghi child manifest digest, image ID và host identity.
5. Chạy smoke, integration, security và resource tests.
6. Lưu log/test report gắn với commit, run ID, index digest và platform.
7. Trả kết quả pass/fail cùng bằng chứng.

Không build lại trong test job. Nếu test job rebuild, nó đang kiểm thử artifact khác và không còn chứng minh release digest đã push.

### 10.3. Aggregate và promotion gate

Release chỉ được promote khi tất cả platform bắt buộc đạt policy. Có thể định nghĩa:

| Platform | Loại runner | Test bắt buộc | Kết quả |
|---|---|---|---|
| linux/amd64 | Native | Smoke, integration, security, resource | PASS/FAIL |
| linux/arm64 | Native | Smoke, integration, security, resource | PASS/FAIL |
| linux/arm/v7 | Native hoặc emulated theo policy | Smoke và test phù hợp | PASS/FAIL/WAIVED |

Không đánh dấu toàn bộ release PASS nếu một platform bắt buộc chưa có kết quả. Nếu có waiver, ghi người phê duyệt, phạm vi, lý do và thời hạn.

## 11. Lưu bằng chứng kiểm thử

Một test result có thể tái kiểm chứng cần gắn với:

- Release ID và source commit.
- OCI index digest.
- Platform được yêu cầu.
- Child manifest digest được chọn.
- Docker image ID/config digest.
- Runner/host identity và architecture thực tế.
- OS/kernel version.
- Docker Engine/containerd/BuildKit version khi liên quan.
- QEMU/emulation status.
- Test suite version và test command.
- Thời gian bắt đầu/kết thúc.
- Test report, log đã sanitize và exit status.
- Kết quả scan, SBOM và policy gate.

Ví dụ hồ sơ:

~~~yaml
release: orders-api-1.4.2
source_revision: FULL_GIT_COMMIT
image:
  reference: registry.example.com/team/orders-api
  index_digest: sha256:FULL_INDEX_DIGEST
platform_test:
  - platform: linux/amd64
    mode: native
    manifest_digest: sha256:AMD64_MANIFEST_DIGEST
    image_id: sha256:AMD64_CONFIG_DIGEST
    runner: linux-x64-runner-01
    result: PASS
    report: reports/amd64.xml
  - platform: linux/arm64
    mode: native
    manifest_digest: sha256:ARM64_MANIFEST_DIGEST
    image_id: sha256:ARM64_CONFIG_DIGEST
    runner: linux-arm64-runner-02
    result: PASS
    report: reports/arm64.xml
~~~

Đây là cấu trúc minh họa; thay mọi giá trị mẫu bằng digest, runner và kết quả thật. Không ghi secret hoặc toàn bộ environment vào report.

### 11.1. Bảo toàn test report

Lưu report XML/JSON, log, exit code và metadata trong artifact store có retention. Tạo checksum cho report nếu cần bảo đảm toàn vẹn. Giữ mapping từ report tới job ID, commit và digest.

### 11.2. Không chỉ lưu chữ PASS

Một dòng PASS không đủ để tái kiểm chứng. Lưu test suite version, command, environment, platform, image digest và runner identity. Nếu test được chạy qua emulator, phải ghi rõ để người xem không nhầm với native.

## 12. Bảo mật khi kiểm thử đa nền tảng

Test job có thể pull image private và truy cập dependency/service test. Hạn chế quyền:

- Dùng registry credential chỉ có quyền pull trong test job.
- Không cấp quyền push release image cho runner test nếu không cần.
- Dùng secret test có scope nhỏ và thời hạn ngắn.
- Không cache credential trong workspace hoặc cache package.
- Sanitize log và report trước khi lưu.
- Chạy image với user và security profile gần production.
- Không bật privileged chỉ để làm test pass nếu workload không yêu cầu.
- Cô lập test environment và dữ liệu giữa các platform job.

Nếu runner native là máy vật lý dùng chung, dọn container, volume và file tạm sau job. Không để một job thay đổi môi trường làm ảnh hưởng job sau.

## 13. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Buildx build pass nhưng ARM64 runtime fail | Chưa test trên native ARM64 hoặc thiếu dependency | Pull cùng digest và test trên ARM64 runner |
| Không tìm thấy manifest cho platform | Index thiếu entry hoặc sai platform string | Kiểm tra imagetools inspect và build target |
| Test job chạy image mới hơn build job | Job pull tag mutable thay vì digest | Truyền digest bất biến giữa các job |
| AMD64 pass nhưng ARM64 fail ở native library | Dependency không có variant hoặc ABI khác | Kiểm tra package, loader và shared library theo platform |
| QEMU pass nhưng thiết bị thật fail | Emulation không phản ánh CPU/kernel/timing thật | Bổ sung native test trên platform hỗ trợ |
| Image index digest giống nhưng image ID khác | Platform manifest/config khác nhau | Lưu index digest và child manifest/image ID riêng |
| Container khởi động nhưng test API fail | Smoke test chưa kiểm tra dependency/behavior | Thêm integration và readiness tests |
| Performance khác nhiều giữa platform | CPU, memory, I/O hoặc compiler target khác | Baseline riêng, chuẩn hóa runner và đo profiling |
| Windows container không chạy trên host | Host/image version hoặc isolation mode không tương thích | Kiểm tra Windows build và container mode |
| Clean runner không pull được image | Registry auth hoặc network dependency | Cấu hình pull-only credential và kiểm tra connectivity |
| Test report không truy được artifact | Thiếu mapping digest/run ID/platform | Gắn metadata release vào mọi report |

## 14. Quy trình kiểm thử artifact theo ma trận hỗ trợ

1. Công bố ma trận OS, architecture, variant và runtime được hỗ trợ.
2. Chọn native runner hoặc thiết bị đại diện cho từng platform.
3. Build image đa nền tảng một lần và push lên registry.
4. Lấy index digest và kiểm tra manifest list.
5. Phát hành cùng digest cho mọi test job.
6. Mỗi runner pull đúng platform từ index digest.
7. Ghi child manifest digest, image ID và host identity.
8. Chạy smoke test, startup/shutdown và health check.
9. Chạy integration test với dependency và storage/network.
10. Chạy security/resource test theo cấu hình production.
11. Dùng QEMU chỉ cho phần test được chấp nhận là emulated.
12. Tổng hợp report theo platform và áp dụng promotion gate.
13. Lưu test evidence gắn với release digest.
14. Chỉ promote release khi tất cả platform bắt buộc đạt policy hoặc có waiver được duyệt.

## 15. Checklist trước khi tuyên bố hỗ trợ platform

- Platform được khai báo rõ OS, architecture và variant.
- Base image và dependency có manifest/package tương ứng.
- Binary, loader, libc và shared library tương thích.
- Image index chứa đúng manifest cho từng platform công bố.
- Test job pull cùng index digest đã phát hành.
- Mỗi platform quan trọng có native runner hoặc waiver được ghi nhận.
- Test không rebuild artifact riêng trong từng job.
- Smoke, integration, filesystem, network, TLS và shutdown được kiểm tra.
- Resource test dùng giới hạn gần production.
- QEMU/emulation được phân biệt rõ với native test.
- Child manifest digest và image ID được ghi cho từng platform.
- Runner identity, OS/kernel và runtime version được lưu.
- Test report gắn với source commit, release ID và digest.
- Security scan/SBOM/provenance áp dụng cho đúng artifact.
- Release gate không bỏ qua platform bắt buộc bị fail hoặc chưa test.
- Có quy trình tái chạy test trên cùng digest để điều tra.

## 16. Nguyên tắc kết luận

Kiểm thử đa nền tảng phải xác minh artifact đã phát hành trên từng platform được công bố. Hãy build và push một image index, lấy digest bất biến, rồi cho các native runner pull cùng digest với platform tương ứng. Mỗi host sẽ chọn manifest con và image config riêng; lưu index digest, child manifest digest, image ID, platform và runner identity để giữ bằng chứng rõ ràng.

Build thành công hoặc test qua QEMU chỉ cung cấp một phần bằng chứng. Cần native test cho các platform production quan trọng, kết hợp smoke, integration, filesystem, network, TLS, resource và shutdown tests. Tính đúng của release được xác nhận khi mọi platform bắt buộc đạt policy trên cùng release digest, có report gắn với môi trường thực tế và có thể tái kiểm chứng sau này.
