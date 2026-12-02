# Phát hành image nhiều kiến trúc từ máy chạy phù hợp

Một đội phát triển có laptop `arm64`, máy chủ triển khai `amd64` và một nhóm worker tiết kiệm chi phí chạy `arm64`. Cùng một Dockerfile, cùng tag `registry.example.com/team/api:1.2.3`, nhưng triển khai có thể thất bại với `no matching manifest for linux/arm64` hoặc `exec format error`. Trường hợp khó phát hiện hơn: registry hiển thị đủ cả hai platforms, nhưng chỉ bản `amd64` thực sự được kiểm thử; bản `arm64` có lỗi binary, thư viện native hoặc lệnh startup.

Trong chương **Tích hợp CI/CD** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, bài này tập trung vào **phát hành một Docker/OCI image nhiều kiến trúc từ những máy chạy (runners/builders) phù hợp**, thay vì chỉ thêm `--platform linux/amd64,linux/arm64` và coi như hoàn tất. Chúng ta sẽ lựa chọn giữa native runners, giả lập QEMU và cross-compilation; thiết kế Dockerfile/BuildKit; tổ chức pipeline Buildx; publish qua registry bằng immutable digest; ghép manifest index khi build phân tán; và xác minh từng platform trước khi deploy.

**Nguyên tắc:** image multi-platform là **một tham chiếu dùng chung** trỏ đến **những image variants khác nhau**. Mỗi variant phải được build cho đúng OS/CPU/ABI, được kiểm thử ở môi trường phù hợp và có bằng chứng trong release; một kết quả build màu xanh trên runner `amd64` không mặc nhiên chứng minh code chạy đúng trên `arm64`.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt kiến trúc **runner**, **BuildKit builder node**, **Dockerfile build stage** và **target image platform**.
2. Giải thích cấu trúc **OCI image index/manifest list → platform-specific manifests → config/layers**.
3. Chọn đúng phương án build bằng QEMU, native runner/build nodes hoặc cross-compilation, theo workload và yêu cầu kiểm thử.
4. Sử dụng `docker buildx ls`, `docker buildx inspect --bootstrap`, `docker version` và `uname -m` để biết khả năng build thực tế.
5. Viết Dockerfile dùng `BUILDPLATFORM`, `TARGETOS`, `TARGETARCH` để tạo executable đúng platform, tránh lỗi `exec format error` và thiếu dynamic loader.
6. Build/push cùng một index cho `linux/amd64` và `linux/arm64` với một builder khi phù hợp.
7. Thiết kế pipeline có **mỗi platform chạy trên runner tương ứng**; push từng manifest bằng digest rồi ghép index với `docker buildx imagetools create`, không đua nhau push cùng tag.
8. Kiểm tra index trong registry, pull/run từng variant và xác minh ứng dụng phản hồi đúng architecture.
9. Giữ release an toàn bằng immutable digest, least-privilege registry credentials, secret mounts, SBOM/provenance, caching và policy promote/rollback.
10. Chẩn đoán các lỗi runner không có arch, binfmt/QEMU, thiếu manifest, tag race, Buildx image store, registry access và build cache.

## 1. Multi-platform image là gì — và không phải gì?

### 1.1. Một tag, nhiều manifests

Khi `docker pull` hoặc `docker run` truy cập một tham chiếu multi-platform, container runtime chọn biến thể dựa trên target platform (OS, architecture và variant). Registry không gửi một “binary đa kiến trúc” cho mọi máy; nó cung cấp **image index** rồi cho phép chọn **manifest tương ứng với platform**.

~~~mermaid
flowchart TB
    T["registry.example.com/team/api:1.2.3"] --> I["OCI image index / Docker manifest list"]
    I --> A["linux/amd64 manifest\nconfig + layers x86-64"]
    I --> B["linux/arm64 manifest\nconfig + layers AArch64"]
    I -.-> C["attestation/SBOM manifests\nnếu có"]
    N1["x86-64 Linux host"] -->|"pull platform amd64"| A
    N2["ARM64 Linux host"] -->|"pull platform arm64"| B
~~~

Index có **digest riêng**; mỗi platform manifest có **digest riêng**; image config (thường là local image ID) cũng có digest riêng. Ba loại digest này không được đồng nhất.

Ví dụ cấu trúc:

~~~text
tag: team/api:1.2.3
  index digest: sha256:<index-digest>
  ├─ linux/amd64  -> manifest sha256:<amd64-digest>
  └─ linux/arm64  -> manifest sha256:<arm64-digest>
~~~

Các giá trị trong dấu `<...>` là **placeholder mô tả**, không phải hash hợp lệ. Index cũng có thể chứa thêm manifests cho attestations (ví dụ xuất hiện `unknown/unknown` trong một số output), không có nghĩa image thiếu platform.

### 1.2. Kiến trúc CPU là phần của platform, không phải tên tag

| Giá trị | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `linux/amd64` | Linux x86-64 | `amd64` trong OCI không bắt buộc CPU hãng AMD |
| `linux/arm64` | Linux AArch64 | Máy Mac Apple Silicon có CPU arm64 nhưng Docker Linux containers chạy trong Linux VM |
| `linux/arm/v7` | Linux ARM 32-bit variant v7 | Cần binary/runtime hỗ trợ ARM 32-bit, không suy từ arm64 |
| `windows/amd64` | Windows container trên amd64 | Phụ thuộc Windows container base/host compatibility |
| `linux/386` | Linux x86 32-bit | Chỉ thêm khi thực sự có nền tảng đích/kiểm thử |

Không nhầm `linux/arm64` với hệ điều hành macOS `darwin/arm64`. Docker Engine chạy Linux containers sử dụng **Linux image** dù người dùng phát lệnh từ máy macOS/Windows.

### 1.3. Tại sao không nên publish hai lần cùng tag?

Nếu job A build `linux/amd64` rồi push `api:1.2.3`, job B build `linux/arm64` rồi push **cùng tag** `api:1.2.3`, lần push cuối có thể ghi đè tag thành **single-platform manifest** của job cuối cùng. Hai job đều “success”, nhưng registry tag không còn index chứa cả hai.

**Đúng:** mỗi job xuất artifact **không tranh nhau một tag cuối** (theo digest hoặc tag độc lập), chờ tất cả job thành công, sau đó **một job duy nhất** tạo và publish index cuối cùng. Hoặc dùng một Buildx builder hỗ trợ cả hai platforms và phát hành index trong **một build invocation**.

### 1.4. Index tồn tại chưa chứng minh ứng dụng chạy đúng

Một builder có thể tạo image manifest có metadata `arm64`, nhưng executable được copy thủ công lại là x86-64; khi chạy trên arm64 host sẽ báo `exec format error`. Hoặc một binary `linux/arm64` hợp lệ nhưng cần shared library/ELF loader không có trong runtime image.

Vì vậy release multi-platform cần **ba lớp xác minh**:

1. **Metadata:** index có đủ variants OS/arch theo contract.
2. **Artifact:** binary/layers tương thích với từng runtime, package/platform đúng.
3. **Execution:** test chạy thực tế ở từng platform (ưu tiên native), health/behavior đúng.

## 2. Phân biệt runner, builder, build stage và runtime target

### 2.1. Bốn môi trường có thể mang bốn kiến trúc khác nhau

~~~mermaid
flowchart LR
    R["CI runner\nmáy chạy pipeline"] --> B["Buildx builder\nBuildKit daemon + worker nodes"]
    B --> S["Dockerfile stage\nBUILDPLATFORM"]
    S --> O["Image variant\nTARGETPLATFORM"]
    O --> D["Máy triển khai\nruntime platform"]
~~~

Một GitHub Actions job chạy trên runner `ubuntu-latest` (thường là `amd64` đối với lựa chọn x86) có thể kết nối tới remote BuildKit builder dùng node `arm64`. Ngược lại, một builder có node `amd64` có thể tạo **arm64 target** qua QEMU/cross-compiler mà không có native arm64 worker.

**Do đó, `runs-on` không phải bằng chứng duy nhất về kiến trúc của executable cuối.** Phải xác nhận cả builder, target args, final image config, runtime test.

### 2.2. Kiểm kê platform ở runner

Trên Linux runner/host:

~~~bash
uname -m
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

Thường gặp:

~~~text
uname -m: x86_64  -> image platform linux/amd64
uname -m: aarch64 -> image platform linux/arm64
~~~

`uname -m` cho biết kiến trúc của **hệ điều hành nơi chạy lệnh**, có thể khác với remote builder được chọn. `docker info` phản ánh Docker daemon hiện kết nối, không nhất thiết giống host CLI. `docker buildx inspect --bootstrap` cho biết nodes và danh sách platforms Builder báo hỗ trợ; **“supported” không tự đồng nghĩa native** — có thể do QEMU.

Trong Docker Desktop, runtime host thực chất có thể là Linux VM trên macOS/Windows. Trong CI, runner có thể là VM hoặc self-hosted machine; cần xác nhận cách map runner label tới OS/architecture **trong chính môi trường đó**.

### 2.3. Bắt đầu từ ma trận deployment, không bắt đầu từ --platform

Ví dụ contract của một sản phẩm:

| Môi trường | OS/CPU | Mức yêu cầu | Bằng chứng release |
| --- | --- | --- | --- |
| Production API | `linux/amd64` | Bắt buộc | Native smoke/integration test |
| ARM worker pool | `linux/arm64` | Bắt buộc | Native smoke/job processing test |
| 32-bit edge | `linux/arm/v7` | Chưa hỗ trợ | Không publish variant này |
| Windows container | `windows/amd64` | Ngoài phạm vi | Không publish Windows manifest |

**Release contract** nên ghi tối thiểu: OS/architecture/variant, kernel/ABI/libc constraints, base image support, test suite bắt buộc, target runtime (Docker Engine/Swarm/Kubernetes), image tag/digest và owner.

Không thêm `linux/arm/v7` chỉ vì Buildx có thể liệt kê nó. Một platform được publish đồng nghĩa bạn nhận trách nhiệm bảo mật, cập nhật base image và kiểm thử runtime cho variant đó.

### 2.4. Runner phù hợp nghĩa là gì?

Một runner “phù hợp” không chỉ là CPU có cùng kiến trúc. Nó còn phải:

- Có Docker/Buildx/BuildKit phiên bản được pipeline hỗ trợ.
- Có quyền truy cập **build context, dependencies, registry**, certificate authorities và network endpoints.
- Có đủ CPU/RAM/disk/inodes để build, test và cache.
- Chạy toolchain/builder độc lập hoặc trong boundary an toàn đối với mã PR không tin cậy.
- Không đặt registry push token vào job thiếu kiểm soát.
- Có architecture/OS đúng để chạy **các tests không thể giả lập**.
- Có labels/version/capabilities được xác minh, không chỉ tên `arm64-runner`.

**Một runner x86 có QEMU có thể build arm64**, nhưng đó không phải bằng chứng nó đạt điều kiện **native ARM test** nếu sản phẩm yêu cầu test trên phần cứng thật.

## 3. Chọn cách build: QEMU, native nodes hay cross-compilation

| Phương án | Build chạy ở đâu? | Lợi ích | Giới hạn |
| --- | --- | --- | --- |
| **QEMU/binfmt emulation** | Một runner, lệnh của target arch có thể được giả lập | Dễ bắt đầu, không cần hai máy vật lý | Chậm ở compile/compression, syscall/ABI/behavior cần test |
| **Multiple native BuildKit nodes** | Builder có worker amd64 và arm64 thật | Hiệu suất tốt, phù hợp workloads phức tạp | Phải quản trị builder nodes, kết nối và cache |
| **CI matrix với native runners** | Job amd64 trên runner amd64; job arm64 trên runner arm64 | Tests thực thi native, phân tán tải | Cần ghép manifests, artifact handoff, quyền registry |
| **Cross-compilation** | Compiler trên build arch, xuất binary target arch | Nhanh với Go/Rust và chương trình hỗ trợ | CGO/native dependencies/target ABI, tests chưa chạy trên target |
| **Managed multi-node builder** | Dịch vụ build cung cấp native nodes | Bớt vận hành builder farm | Chi phí, quota, data locality và trust boundary |

### 3.1. QEMU: chọn khi phù hợp, không coi là native

Docker Desktop thường hỗ trợ giả lập trong Linux VM. Một số bản BuildKit hiện hành đã tích hợp QEMU user-mode phù hợp; nếu môi trường BuildKit khác không cung cấp, có thể cần `binfmt_misc`/QEMU host registration do administrator quản lý.

**Không chạy lệnh `docker run --privileged ... --install all` trên shared runner/production host theo phản xạ.** Binfmt registration tác động kernel/host và có thể ảnh hưởng các builds khác; ưu tiên runner image/managed build môi trường đã được chuẩn bị và chính sách least privilege.

Những build nặng biên dịch C/C++, nén dữ liệu hay native extensions dưới emulation có thể chậm đáng kể. Hãy đo bằng benchmark thật, không đoán rằng ARM luôn chậm hơn x86 chỉ từ tên CPU.

### 3.2. Native Buildx nodes: một builder, nhiều machines

Giả sử bạn đã có **hai Docker contexts được ủy quyền**:

~~~text
node-amd64  -> Docker Engine/BuildKit trên máy Linux x86-64
node-arm64  -> Docker Engine/BuildKit trên máy Linux AArch64
~~~

Có thể tạo builder đa node:

~~~bash
docker buildx create --name ci-multi --driver docker-container --use node-amd64
docker buildx create --name ci-multi --append node-arm64
docker buildx inspect --builder ci-multi --bootstrap
~~~

Chỉ dùng ví dụ khi hai contexts tồn tại và bạn có quyền tạo builder trên cả hai machines. Với remote Docker, ưu tiên SSH/TLS connection đã bảo vệ; **không mở Docker daemon TCP 2375 không mã hóa ra mạng**. Trên builder đang dùng chung, việc chọn, nâng cấp hoặc xóa nodes cần tuân thủ policy của CI platform.

Sau đó:

~~~bash
docker buildx build \
  --builder ci-multi \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:1.2.3 \
  --push .
~~~

BuildKit có thể phân phối công việc phù hợp cho worker nodes; một lệnh `--push` xuất multi-platform index khi kết quả thành công. **Nhưng vẫn cần test từng variant**; native build không chứng minh entrypoint, certificate chain hoặc integration logic không lỗi.

### 3.3. Cross-compile: compile cho target, test trên target

Go hỗ trợ cross-compilation khi cấu hình `GOOS`/`GOARCH` đúng. Trong Dockerfile, `FROM --platform=$BUILDPLATFORM` giữ toolchain ở kiến trúc chạy builder, còn `ARG TARGETOS`/`ARG TARGETARCH` giúp compiler xuất binary cho kiến trúc đích.

Lưu ý với `CGO_ENABLED=1` hoặc các ngôn ngữ có native modules: thường cần C cross-compiler, target sysroot, shared libraries, ABI và tương thích libc. Một binary Go build với `CGO_ENABLED=0` đơn giản hơn; không thể suy ra mọi phần mềm Go đều không phụ thuộc thư viện native.

**Kiểm thử cross-compile rất quan trọng:** nếu `RUN go test ./...` chạy trong stage cố định `--platform=$BUILDPLATFORM`, tests này thực thi trên **build arch**, không phải target arch. Muốn công bố “đã test arm64”, phải chạy executable/test suite trên native arm64 runner (hoặc nói rõ mức độ giả lập).

### 3.4. Khi nào kết hợp nhiều phương án?

- **Nhỏ, ít native dependencies:** một runner + QEMU và buildx --push có thể đủ cho lab/dev.
- **Ứng dụng Go/Rust có cross-compiler tin cậy:** cross-compile nhanh, sau đó test variants trên native runners.
- **C/C++/Python native extensions nặng:** ưu tiên native x86 + ARM builders/runners để tránh emulation chậm và sai lệch.
- **CI quy mô lớn:** runner matrix native, push per-platform manifests theo digest, merge index một lần.
- **Không có native ARM CI:** có thể dùng QEMU làm smoke test tạm thời nhưng phải ghi giới hạn/chấp nhận rủi ro; không quảng cáo là native-tested.

## 4. Buildx, builder driver và đường xuất image

### 4.1. Builder không phải Docker image store

`docker buildx` điều khiển BuildKit, có thể dùng:

- Driver `docker`: BuildKit tích hợp với Docker Engine, khả năng multi-platform phụ thuộc Engine image store/cấu hình.
- Driver `docker-container`: BuildKit chạy trong một container riêng và hỗ trợ builder linh hoạt; kết quả build **không tự load vào Engine image store**.
- Driver `remote`/`kubernetes`/managed cloud: builder có thể nằm ở một hạ tầng khác với CI runner.

Một số phiên bản Docker Engine/ Docker Desktop dùng **containerd image store** hỗ trợ manifest list; **classic image store** không hỗ trợ load local multi-platform index theo cách tương tự. Vì vậy câu lệnh build và exporter quan trọng hơn việc tag đã xuất hiện từ trước.

### 4.2. Phân biệt --push, --load và --output

| Cách xuất | Kết quả chính | Phù hợp |
| --- | --- | --- |
| `--push` | Publish image/manifest(s) lên registry | **Release nhiều kiến trúc** |
| `--load` | Nạp kết quả vào Docker local image store | Test **một platform** trên Engine, hoặc nhiều nếu store hỗ trợ |
| `--output type=oci,dest=...` | OCI layout tar artifact | Lưu/chuyển artifact có kiểm soát |
| `--output type=local,dest=...` | Xuất files kết quả stage | Build binary, không tự là image registry release |
| Không có output rõ khi builder không tự load | Kết quả có thể ở build cache | Dễ nhầm “build xong” với “image đã phát hành” |

Đối với `docker-container` builder và classic image store, cố `--load` cả `linux/amd64,linux/arm64` có thể báo lỗi không hỗ trợ multi-platform local load. **Đừng bỏ qua lỗi rồi tuyên bố có multi-platform image**; dùng `--push` và kiểm tra registry index, hoặc cấu hình containerd image store khi cần test local.

### 4.3. Hai câu hỏi về một câu lệnh build

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:1.2.3 \
  --push .
~~~

Nếu thành công, câu lệnh nhằm tạo/push **hai platform manifests và một index**. Tuy nhiên vẫn phải hỏi:

1. **Ở đâu** mỗi stage được thực thi? Native node, QEMU hay cross-compiler?
2. **Đã test gì** đối với từng final variant? Có chạy trên target native node không?

Từ việc có hai platforms trong flag không thể kết luận app sẽ chạy được trên hai kiến trúc hay có hiệu suất chấp nhận được.

## 5. Lab nguồn Go nhỏ: biết chính xác variant đang chạy

Lab này sử dụng một HTTP server viết bằng **Go standard library**, không cần database, tài khoản cloud hoặc third-party packages. Endpoint `/platform` trả lại `runtime.GOOS/runtime.GOARCH` **của binary thực sự đang chạy**, còn `/healthz` phục vụ smoke test.

Vì mục tiêu tập trung **CI runner/Buildx**, ví dụ dùng Go để cross-compile dễ quan sát. Với Python/Node/Java hoặc C/C++, vẫn áp dụng cấu trúc image index tương tự, nhưng native extensions, wheel/JNI, libc và package-manager behavior cần xác minh riêng.

### 5.1. Cấu trúc thư mục thực hành

~~~text
multiarch-release-lab/
├── go.mod
├── main.go
├── Dockerfile
└── .dockerignore
~~~

Đây là thư mục **người học tự tạo** khi thực hành, không phải file được tạo thêm trong module nội dung hiện tại. Chỉ chạy Docker commands trên Engine/runners được cấp phép; `registry.example.com` trong các phần sau là tên **giả định** cần thay bằng registry mà bạn sở hữu.

### 5.2. go.mod

~~~go
module example.com/multiarch-release-lab

go 1.27
~~~

Go `1.27` là phiên bản release minh họa có thật vào năm 2026; trong production nên chọn bản patch mới nhất còn được hỗ trợ và pin base image theo digest/release policy. Module này **không có dependencies bên ngoài**, nên không cần `go.sum` ở bài lab.

### 5.3. main.go — in platform thực tế và graceful stop

~~~go
package main

import (
    "context"
    "errors"
    "fmt"
    "log"
    "net/http"
    "os/signal"
    "runtime"
    "syscall"
    "time"
)

func main() {
    mux := http.NewServeMux()
    mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain")
        _, _ = w.Write([]byte("ok\n"))
    })
    mux.HandleFunc("/platform", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain")
        _, _ = fmt.Fprintf(w, "%s/%s\n", runtime.GOOS, runtime.GOARCH)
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
            context.Background(), 5*time.Second,
        )
        defer cancel()
        if err := server.Shutdown(shutdownCtx); err != nil {
            log.Printf("graceful shutdown failed: %v", err)
        }
    }()

    log.Printf("starting on %s/%s", runtime.GOOS, runtime.GOARCH)
    err := server.ListenAndServe()
    if err != nil && !errors.Is(err, http.ErrServerClosed) {
        log.Fatal(err)
    }
}
~~~

Mã chỉ phục vụ bài lab qua HTTP không có authentication, **không phải template API public production**. Chưa có TLS, tracing, request rate limits hoặc application business logic; dùng bind loopback ở host khi test để tránh mở API demo ra Internet.

### 5.4. Dockerfile — biên dịch theo target, stage builder chạy trên build platform

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.27-alpine AS build

WORKDIR /src
ARG TARGETOS
ARG TARGETARCH
COPY go.mod ./
COPY main.go ./
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/server .

FROM scratch
COPY --from=build /out/server /server
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/server"]
~~~

**Điểm kỹ thuật quyết định:**

- `FROM --platform=$BUILDPLATFORM` làm compiler chạy trên build node, tránh vô tình yêu cầu giả lập toolchain target trong stage.
- `ARG TARGETOS` và `ARG TARGETARCH` đưa các biến **do BuildKit cấp tự động** vào scope của stage, để lệnh `RUN` dùng được.
- `GOOS=$TARGETOS GOARCH=$TARGETARCH` yêu cầu Go compiler xuất binary target, thay vì mặc định theo arch của runner.
- `CGO_ENABLED=0` giúp tạo Go executable không phụ thuộc C toolchain/runtime của target trong lab này.
- Final `FROM scratch` không có shell, `curl`, CA bundle hoặc libc. Lab chỉ HTTP, nên phù hợp; ứng dụng thực cần TLS client/CA trust, timezone/cert files và debug/observability phải tính riêng.
- `USER 10001:10001` tránh chạy root, nhưng không chứng minh image hoàn toàn an toàn.

**Bẫy:** nếu bỏ `GOOS`/`GOARCH` và copy binary từ stage `--platform=$BUILDPLATFORM` sang final image của target khác, bạn có thể publish một manifest arm64 chứa **binary amd64**. Metadata đúng không tự sửa binary.

### 5.5. .dockerignore

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
*.log
build/
dist/
reports/
~~~

Giới hạn build context giúp giảm rủi ro vô tình gửi credentials/artifacts không cần lên remote builder. `.dockerignore` chỉ là một lớp kiểm soát; không bao giờ cho secret vào Dockerfile `ARG`/`ENV` hoặc commit vào source.

### 5.6. Kiểm tra một platform tại đúng runner

Trên **Linux amd64 runner** hoặc Docker Engine lab có khả năng chạy `linux/amd64`:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --load \
  --tag multiarch-lab:amd64 .

docker image inspect --format '{{.Os}}/{{.Architecture}}' multiarch-lab:amd64
docker run -d --rm --name multiarch-lab-amd64 \
  --platform linux/amd64 \
  -p 127.0.0.1:18088:8080 multiarch-lab:amd64
curl --max-time 5 http://127.0.0.1:18088/healthz
curl --max-time 5 http://127.0.0.1:18088/platform
docker stop multiarch-lab-amd64
~~~

Kỳ vọng khi chạy thành công trên amd64:

~~~text
/healthz  -> ok
/platform -> linux/amd64
~~~

Trên **Linux arm64 runner**, tương tự với target arm64 (dùng cổng lab còn trống):

~~~bash
docker buildx build \
  --platform linux/arm64 \
  --load \
  --tag multiarch-lab:arm64 .

docker image inspect --format '{{.Os}}/{{.Architecture}}' multiarch-lab:arm64
docker run -d --rm --name multiarch-lab-arm64 \
  --platform linux/arm64 \
  -p 127.0.0.1:18089:8080 multiarch-lab:arm64
curl --max-time 5 http://127.0.0.1:18089/healthz
curl --max-time 5 http://127.0.0.1:18089/platform
docker stop multiarch-lab-arm64
~~~

Kỳ vọng `/platform` là `linux/arm64`. Các ví dụ **chưa được chạy trong phiên tạo bài học**; người học cần xác nhận runner thực, Docker daemon, cổng còn trống và build hoạt động.

**Đừng chạy lệnh `docker stop` với tên lab của người khác:** chọn tên riêng nếu đã trùng. `--rm` chỉ xóa container khi dừng, không xóa image/volumes của dự án khác.

### 5.7. Chứng minh test thật thay vì chỉ kiểm tra architecture label

Endpoint `/platform` giúp xác nhận Go binary báo đúng runtime arch, nhưng **không chứng minh toàn bộ nghiệp vụ đúng**. Một release nhiều kiến trúc nên chạy:

1. Unit tests trên từng native runner.
2. Startup/signal handling/smoke test của **image cuối**, không chỉ builder stage.
3. Integration tests cho những phần dùng native libs, DNS, TLS, filesystem permissions, serialization và CPU-specific features.
4. Load/latency/memory tests theo yêu cầu với các CPU classes khác nhau.
5. Image/SBOM/CVE scan trên **từng platform manifest**.

Nếu test chỉ chạy Go source bằng `go test` trên x86 builder nhưng không chạy image ARM, hồ sơ release phải ghi **cross-compiled, ARM not yet runtime-tested**, thay vì đánh dấu “ARM pass”.

## 6. Phương án phát hành A: một runner với Buildx và QEMU

Đây là điểm khởi đầu đơn giản khi dự án nhỏ hoặc chưa có arm64 runner native. Một CI job chạy trên Linux `amd64`, thiết lập QEMU nếu cần, tạo Buildx builder và push hai platform variants cùng một tag/index.

### 6.1. Thao tác CLI sau khi đã có quyền registry

Giả sử đã có Dockerfile lab phần 5, đúng Docker context và registry riêng:

~~~bash
docker buildx create \
  --name multiarch-publish-lab \
  --driver docker-container \
  --bootstrap \
  --use
docker buildx inspect --builder multiarch-publish-lab --bootstrap

docker buildx build \
  --builder multiarch-publish-lab \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/multiarch-lab:1.0.0 \
  --provenance=mode=min \
  --sbom=true \
  --push .
~~~

**Chỉ là lệnh mẫu:** `registry.example.com` không phải registry được cấu hình thực. Muốn chạy, người học phải thay bằng registry họ sở hữu, chuẩn bị quyền push và giữ tài khoản/token ngoài shell history. Trên máy build không có QEMU/cross-compiler phù hợp, một số stages có thể thất bại hoặc chậm bất thường.

Lệnh tạo builder với tên riêng; nếu builder đó đã tồn tại thuộc người khác, **không xóa** để chạy lại. Dùng tên khác hoặc builder CI đã được cấp.

### 6.2. Đọc registry index, không chỉ xem build logs

~~~bash
docker buildx imagetools inspect \
  registry.example.com/team/multiarch-lab:1.0.0
~~~

Trong kết quả cần xác minh có cả:

~~~text
linux/amd64
linux/arm64
~~~

với các descriptors platform tương ứng. Mỗi variant có manifest digest; tag trỏ tới image index. Nếu có attestations, inspect có thể hiện manifests `unknown/unknown`; đừng nhầm chúng thành biến thể runtime không xác định rồi bỏ cả release.

### 6.3. Vì sao docker images có thể không thấy kết quả?

Với `docker-container` Buildx driver, `--push` đẩy artifact đến registry, **không mặc nhiên nạp multi-platform image vào local Docker Engine**. Vì vậy:

~~~bash
docker image ls
~~~

không thấy tag mới cũng không chứng minh build/push thất bại. Kiểm tra registry qua `imagetools inspect` rồi pull platform cần test.

Ngược lại, `--load` với classic image store thường chỉ phù hợp single-platform local tests. **Đừng chuyển sang `--load` rồi xóa `--push`** nếu mục tiêu là CI release image multi-platform cho các deployment nodes.

### 6.4. Ví dụ GitHub Actions phát hành bằng một amd64 runner

File workflow minh họa ` .github/workflows/publish-one-runner.yml ` (tạo **trong repository thực hành**, không phải file mới của module hiện tại):

~~~yaml
name: publish-multiarch-single-runner

on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read
  packages: write

concurrency:
  group: image-publish-${{ github.ref }}
  cancel-in-progress: false

env:
  # Thay bằng đường dẫn GHCR thuộc repo/org có quyền publish của bạn.
  IMAGE: ghcr.io/example-org/multiarch-lab

jobs:
  publish:
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-24.04
    steps:
      - name: Checkout trusted source
        uses: actions/checkout@v7
        with:
          persist-credentials: false

      - name: Set up QEMU for non-native build steps
        uses: docker/setup-qemu-action@v4

      - name: Set up Buildx
        uses: docker/setup-buildx-action@v4

      - name: Login to GitHub Container Registry
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and push multi-platform index
        id: build
        uses: docker/build-push-action@v7
        with:
          context: .
          platforms: linux/amd64,linux/arm64
          push: true
          tags: ${{ env.IMAGE }}:${{ github.sha }}
          provenance: mode=min
          sbom: true
          cache-from: type=gha,scope=multiarch-lab
          cache-to: type=gha,scope=multiarch-lab,mode=max

      - name: Verify both architectures exist in the registry index
        env:
          REF: ${{ env.IMAGE }}:${{ github.sha }}
        shell: bash
        run: |
          set -euo pipefail
          docker buildx imagetools inspect "$REF"
          docker buildx imagetools inspect --raw "$REF" |
            jq -e '
              any(.manifests[]?; .platform.os == "linux" and .platform.architecture == "amd64")
              and
              any(.manifests[]?; .platform.os == "linux" and .platform.architecture == "arm64")
            '

      - name: Record published image digest
        env:
          DIGEST: ${{ steps.build.outputs.digest }}
        shell: bash
        run: |
          test -n "$DIGEST"
          printf 'Published: %s@%s\n' "$IMAGE" "$DIGEST" >> "$GITHUB_STEP_SUMMARY"
~~~

**Yêu cầu để workflow có thể chạy:** repository phải chứa Dockerfile/Go files của lab; `ghcr.io/example-org/multiarch-lab` phải được thay bằng đường dẫn thực có quyền; package permissions của GHCR phải cho phép workflow ghi; runner cần Docker daemon/Buildx; registry network và cache backend hoạt động. Các major versions minh họa phản ánh tài liệu tham khảo vào cuối năm 2026; **production nên pin actions bằng commit SHA đã duyệt**, đồng thời có quy trình cập nhật các phiên bản/action runtime.

**Ý nghĩa các bước:**

1. `on: push` trên branch chính và `workflow_dispatch` không tự chạy vì pull request; điều kiện `if: github.ref == 'refs/heads/main'` còn ngăn manual dispatch từ branch khác dùng quyền publish. Bảo vệ branch/quyền workflow vẫn cần thiết.
2. GHCR dùng `GITHUB_TOKEN` với quyền `packages: write`; quyền thật còn phụ thuộc repository/package settings.
3. QEMU được chuẩn bị trước Buildx để builder phát hiện non-native execution khi cần.
4. Build-Push Action gửi cùng một build request cho hai platforms rồi push index.
5. `imagetools inspect --raw` và `jq` kiểm tra **sự tồn tại của cả hai variants**; vẫn chưa phải test runtime ARM.
6. Digest của release được lưu trong job summary để phục vụ promotion/deployment/audit.

**Giới hạn:** pipeline trên kiểm tra image index, không thực hiện đầy đủ **native arm64 runtime test**. Nó thích hợp minh họa chiến lược QEMU; khi yêu cầu chất lượng cao, thêm jobs test từng architecture hoặc dùng phương án B.

### 6.5. Vì sao không publish latest từ mọi workflow?

Tag `latest`/`main` có thể bị thay đổi bởi nhiều runs khác nhau. Nếu job cũ chạy chậm rồi push sau job mới, registry tag có thể quay về artifact cũ dù source branch đã tiến.

Trong workflow mẫu, tag được định danh bằng `github.sha` (commit), giúp tránh **hai commits khác nhau** đua nhau ghi một mutable release tag. Nếu tổ chức vẫn muốn `latest` hoặc `stable`, hãy **promote sau validation** bằng job được serialize, với approval và xác minh digest nguồn, không để từng platform job ghi tag đó.

## 7. Phương án B: matrix nhiều native runners và ghép image index

Khi workloads build chậm dưới QEMU hoặc cần test runtime thực trên ARM, hãy chạy **mỗi architecture trên một runner native**. Mỗi job chịu trách nhiệm tạo **một platform manifest**, upload **digest của manifest** làm metadata sang job ghép. Chỉ sau khi cả hai jobs thành công mới publish final tag.

~~~mermaid
flowchart TD
    SRC["Một source commit + Dockerfile"] --> A["linux/amd64 runner\nnative build + smoke test"]
    SRC --> B["linux/arm64 runner\nnative build + smoke test"]
    A --> A1["Push amd64 manifest by digest"]
    B --> B1["Push arm64 manifest by digest"]
    A1 --> C["Merge job\nchờ đủ 2 digests"]
    B1 --> C
    C --> D["imagetools create\nOCI image index"]
    D --> E["Registry tag chỉ được tạo một lần"]
    E --> F["Inspect variants + image digest"]
    F --> G["Promotion/deploy theo index digest"]
~~~

### 7.1. Chọn runner mapping dựa trên OS/architecture thật

GitHub-hosted runners hiện có labels như sau (availability/quota phụ thuộc loại repo và tài khoản):

| Platform bắt buộc | Runner minh họa | Kiểm tra ngay trong job |
| --- | --- | --- |
| `linux/amd64` | `ubuntu-24.04` | `uname -m` phải là `x86_64` |
| `linux/arm64` | `ubuntu-24.04-arm` | `uname -m` phải là `aarch64` |

Đối với self-hosted runners, labels có thể là `[self-hosted, linux, X64]` và `[self-hosted, linux, ARM64]`, nhưng **do tổ chức tự cấu hình**, nên phải xác minh máy thật, Docker daemon và builder. Không tự nhận runner `ubuntu-latest` là ARM vì code của bạn có `GOARCH=arm64`.

Nếu không có quyền truy cập runner ARM, pipeline phải **fail rõ**, chuyển sang QEMU có đánh dấu hạn chế hoặc dùng managed native builder được duyệt. **Không tự gắn nhãn ARM64 cho máy x86** để làm matrix chạy xanh.

### 7.2. Tại sao push-by-digest?

Hai jobs chạy đồng thời:

~~~text
Job A publishes: ghcr.io/example-org/app@sha256:<amd64-manifest-digest>
Job B publishes: ghcr.io/example-org/app@sha256:<arm64-manifest-digest>
~~~

Hai source manifests đã nằm trong **cùng registry/repository** nhưng **không ghi chung `:release` tag**. Merge job sau đó tham chiếu cả hai by digest để tạo:

~~~text
ghcr.io/example-org/app:<commit-sha>  -> OCI index
    ├── linux/amd64 manifest
    └── linux/arm64 manifest
~~~

Điều này tránh race, đồng thời giúp job merge xác minh **đủ artifacts**. Không nên build riêng hai image tags rồi liên tục `docker push` cùng tag; bản cuối có thể là single-platform.

### 7.3. Quy tắc cho artifacts truyền giữa các jobs

Một job GitHub Actions **không chia sẻ Docker image store hoặc filesystem** của job khác. Vì vậy:

- Per-platform job phải **push manifest vào registry** hoặc upload artifact có format phù hợp.
- Merge job nhận **digest đã được kiểm chứng** qua job artifacts/outputs.
- Không truyền tên local image tag với giả định Docker daemon của merge job có image đó.
- Digest artifact phải gắn với **đúng workflow run/commit** và được lấy từ trusted build steps.
- Nếu thiếu một digest, **fail release**, không lặng lẽ publish index thiếu arm64.

Phần tiếp theo đưa ra ví dụ workflow đầy đủ cho đường chạy này.

## 8. Workflow GitHub Actions: hai native runners → một image index

Ví dụ dưới đây dành cho repository chứa bốn file lab ở phần 5. Nó tạo hai jobs matrix trên **Linux x86-64 và Linux ARM64** tương ứng, test image đã load ở từng native runner, rồi push mỗi platform **không dùng final tag**. Job `merge` đợi thành công cả hai, lấy digest files, tạo index và lưu **index digest**.

**Yêu cầu cấu hình trước khi chạy:** thay `ghcr.io/example-org/multiarch-lab` bằng GHCR repository thuộc tổ chức/account có quyền push; cấu hình `GITHUB_TOKEN`/`packages:write`; đảm bảo repo được cấp runner `ubuntu-24.04-arm`; nguồn code trusted trên branch `main`. Thí dụ này **không tự chạy** trong phiên tạo bài học. Nếu repository không có quyền native ARM hosted runner, đổi sang self-hosted ARM runner đã kiểm tra hoặc sử dụng managed native builder.

### 8.1. Workflow hoàn chỉnh để nghiên cứu

Tạo ` .github/workflows/publish-native-matrix.yml ` trong **repository thực hành**:

~~~yaml
name: publish-multiarch-native-matrix

on:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read
  packages: write

concurrency:
  group: native-release-${{ github.ref }}
  cancel-in-progress: false

env:
  # Thay bằng đường dẫn GHCR có quyền push của repository.
  IMAGE: ghcr.io/example-org/multiarch-lab

jobs:
  build-platform:
    if: github.ref == 'refs/heads/main'
    strategy:
      fail-fast: true
      matrix:
        include:
          - arch: amd64
            platform: linux/amd64
            runner: ubuntu-24.04
            uname: x86_64
          - arch: arm64
            platform: linux/arm64
            runner: ubuntu-24.04-arm
            uname: aarch64

    runs-on: ${{ matrix.runner }}

    steps:
      - name: Checkout source
        uses: actions/checkout@v7
        with:
          persist-credentials: false

      - name: Verify runner CPU is native for the assigned platform
        env:
          EXPECTED_MACHINE: ${{ matrix.uname }}
        shell: bash
        run: |
          set -euo pipefail
          actual="$(uname -m)"
          echo "Runner machine=$actual"
          test "$actual" = "$EXPECTED_MACHINE"
          docker version

      - name: Set up Buildx
        uses: docker/setup-buildx-action@v4

      - name: Build and smoke-test final image on native runner
        env:
          TARGET: ${{ matrix.platform }}
          ARCH: ${{ matrix.arch }}
        shell: bash
        run: |
          set -euo pipefail
          docker buildx build \
            --platform "$TARGET" \
            --load \
            --tag "multiarch-smoke:$ARCH" .

          docker run -d --rm \
            --name "multiarch-smoke-$ARCH" \
            --platform "$TARGET" \
            -p 127.0.0.1:18088:8080 \
            "multiarch-smoke:$ARCH"

          trap 'docker rm -f "multiarch-smoke-$ARCH" >/dev/null 2>&1 || true' EXIT

          ready=0
          for i in $(seq 1 20); do
            if curl -fsS --max-time 2 http://127.0.0.1:18088/healthz; then
              ready=1
              break
            fi
            sleep 1
          done
          test "$ready" -eq 1

          observed="$(curl -fsS --max-time 5 http://127.0.0.1:18088/platform)"
          echo "Observed runtime platform: $observed"
          test "$observed" = "$TARGET"

      - name: Login to GHCR
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and push one platform by digest
        id: build
        uses: docker/build-push-action@v7
        with:
          context: .
          platforms: ${{ matrix.platform }}
          outputs: type=image,name=${{ env.IMAGE }},push-by-digest=true,name-canonical=true,push=true
          provenance: mode=min
          sbom: true
          cache-from: type=gha,scope=multiarch-${{ matrix.arch }}
          cache-to: type=gha,scope=multiarch-${{ matrix.arch }},mode=max

      - name: Export immutable manifest digest for merge job
        env:
          DIGEST: ${{ steps.build.outputs.digest }}
        shell: bash
        run: |
          set -euo pipefail
          [[ "$DIGEST" =~ ^sha256:[a-f0-9]{64}$ ]]
          mkdir -p "$RUNNER_TEMP/digests"
          touch "$RUNNER_TEMP/digests/${DIGEST#sha256:}"

      - name: Upload digest artifact
        uses: actions/upload-artifact@v4
        with:
          name: digests-${{ matrix.arch }}
          path: ${{ runner.temp }}/digests/*
          if-no-files-found: error
          retention-days: 1

  merge:
    needs: [build-platform]
    runs-on: ubuntu-24.04
    outputs:
      index_digest: ${{ steps.assemble.outputs.index_digest }}

    steps:
      - name: Download platform digest files
        uses: actions/download-artifact@v4
        with:
          pattern: digests-*
          path: ${{ runner.temp }}/digests
          merge-multiple: true

      - name: Set up Buildx
        uses: docker/setup-buildx-action@v4

      - name: Login to GHCR
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Merge native variants and publish one release tag
        id: assemble
        working-directory: ${{ runner.temp }}/digests
        shell: bash
        run: |
          set -euo pipefail
          shopt -s nullglob
          files=( * )
          test "${#files[@]}" -eq 2

          sources=()
          for file in "${files[@]}"; do
            [[ "$file" =~ ^[a-f0-9]{64}$ ]]
            sources+=("$IMAGE@sha256:$file")
          done

          docker buildx imagetools create \
            --metadata-file "$RUNNER_TEMP/index.json" \
            --tag "$IMAGE:$GITHUB_SHA" \
            "${sources[@]}"

          docker buildx imagetools inspect "$IMAGE:$GITHUB_SHA"
          docker buildx imagetools inspect --raw "$IMAGE:$GITHUB_SHA" |
            jq -e '
              any(.manifests[]?; .platform.os == "linux" and .platform.architecture == "amd64")
              and
              any(.manifests[]?; .platform.os == "linux" and .platform.architecture == "arm64")
            '

          index_digest="$(jq -r '."containerimage.descriptor".digest' "$RUNNER_TEMP/index.json")"
          [[ "$index_digest" =~ ^sha256:[a-f0-9]{64}$ ]]
          echo "index_digest=$index_digest" >> "$GITHUB_OUTPUT"
          printf 'Published index: %s@%s\n' "$IMAGE" "$index_digest" >> "$GITHUB_STEP_SUMMARY"

  verify-published:
    needs: [merge]
    strategy:
      fail-fast: true
      matrix:
        include:
          - arch: amd64
            runner: ubuntu-24.04
            platform: linux/amd64
          - arch: arm64
            runner: ubuntu-24.04-arm
            platform: linux/arm64
    runs-on: ${{ matrix.runner }}
    steps:
      - name: Login for pulling the published artifact
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Smoke-test exact published image index on native runner
        env:
          INDEX_DIGEST: ${{ needs.merge.outputs.index_digest }}
          TARGET: ${{ matrix.platform }}
          ARCH: ${{ matrix.arch }}
        shell: bash
        run: |
          set -euo pipefail
          [[ "$INDEX_DIGEST" =~ ^sha256:[a-f0-9]{64}$ ]]
          ref="$IMAGE@$INDEX_DIGEST"
          docker pull --platform "$TARGET" "$ref"
          docker run -d --rm \
            --name "published-test-$ARCH" \
            --platform "$TARGET" \
            -p 127.0.0.1:18088:8080 "$ref"
          trap 'docker rm -f "published-test-$ARCH" >/dev/null 2>&1 || true' EXIT

          ready=0
          for i in $(seq 1 20); do
            if curl -fsS --max-time 2 http://127.0.0.1:18088/healthz; then
              ready=1
              break
            fi
            sleep 1
          done
          test "$ready" -eq 1

          observed="$(curl -fsS --max-time 5 http://127.0.0.1:18088/platform)"
          test "$observed" = "$TARGET"
          echo "Verified released digest $INDEX_DIGEST on $TARGET"
~~~

### 8.2. Giải thích các rào chắn trong workflow

| Rào chắn | Nếu thiếu sẽ gặp nguy cơ gì? |
| --- | --- |
| `runs-on` theo `matrix.runner` | Một job arm64 có thể chạy trên x86 và chỉ cross-compile |
| `uname -m` đối chiếu `matrix.uname` | Label runner sai nhưng job vẫn “success” |
| `buildx --load` cho đúng **một** platform | Khó test final image vì multi-platform local load không được hỗ trợ bởi classic store |
| `docker run` + `/platform` trên runner native | Chỉ kiểm tra manifest metadata, không chạy binary |
| Registry login sau smoke test | Tránh dùng push credential ở những bước test không cần thiết |
| `push-by-digest=true` | Hai jobs cùng ghi một tag và làm mất một variant |
| Digest format validation | Merge nhầm tên file/metadata không phải manifest digest |
| `needs: [build-platform]` | Merge khi chưa đủ hai builds |
| Kiểm tra đúng **2 digest files** | Lỡ publish index thiếu platform |
| `imagetools inspect --raw` | Index tạo xong nhưng arch descriptors không đúng |
| `--metadata-file` | Không ghi được **digest cuối** của index để promote |
| `concurrency` | Hai runs trên cùng branch ghi tag/metadata không có kiểm soát |

### 8.3. Về file digest có tên là 64 ký tự hex

Trong per-platform job:

~~~bash
digest="sha256:0123...abc"  # Chỉ mô tả; không phải digest thực
touch "$RUNNER_TEMP/digests/${DIGEST#sha256:}"
~~~

Đường dẫn file dùng **phần hash**, không có dấu `:` vốn từng gây vấn đề khi dùng artifact paths/names ở một số môi trường. Tệp rỗng vì **tên file đã chứa digest**; merge job lấy tên file để dựng reference `image@sha256:<hash>`.

Trong production, có thể lưu JSON metadata gồm `platform, digest, source commit, build ID` và xác thực chữ ký/hash; ví dụ dùng tên file để giữ ngắn workflow nhưng vẫn gắn cả hai artifacts với **cùng GitHub workflow run** qua `needs`.

### 8.4. Vì sao job merge không build lại image?

`docker buildx imagetools create` là thao tác tạo index/manifest list **từ các source manifests đã tồn tại trong registry**. Nó không thực hiện lại `RUN go build`, không copy layers từ local Docker image store của runner và không cần emulator.

Điều kiện:

1. Source manifests/digests đã được push thành công.
2. Merge job có quyền **đọc** source và **ghi** index vào registry.
3. Các descriptors thực sự chứa đúng platform metadata.
4. Final tag không bị job khác ghi đè ngay sau khi tạo.

Khi một job platform thất bại, `needs` khiến merge job không chạy theo luồng bình thường. **Không** xây fallbacks kiểu “amd64 pass thì publish tạm amd64 dưới tag multiarch” nếu release contract yêu cầu cả hai.

### 8.5. Release digest là index digest, không phải digest của amd64

Trong workflow, `steps.build.outputs.digest` ở mỗi matrix job là **digest của output per-platform**. Sau `imagetools create`, `index.json` chứa **digest của image index cuối**. Nếu deploy multi-platform trên Swarm/Kubernetes:

~~~text
ghcr.io/example-org/multiarch-lab@sha256:<index-digest>
~~~

để runtime chọn đúng variant cho node; **không** dùng digest của `amd64` variant làm reference duy nhất cho toàn bộ heterogeneous cluster.

### 8.6. Tính đồng nhất giữa hai runner

Hai runners có thể khác:

- Base image cache đã cũ/mirror khác, nếu base tag mutable.
- Version BuildKit, Go compiler, OS libc và build flags.
- Timezone, timestamps, locale, `SOURCE_DATE_EPOCH`.
- QEMU registration, binfmt, CPU feature flags.
- External dependencies/registry artifacts có thay đổi giữa jobs.

Vì vậy cả hai phải build **cùng source SHA và cùng dependency policy**. Nên pin base images/digest, dùng lockfiles, lưu toolchain/provenance và có thể làm reproducible-build comparison trên mỗi arch. **Không ép so digest của amd64 và arm64 bằng nhau** — hai manifests thường có layers/binaries khác nhau nên digest phải khác.

### 8.7. Nếu native ARM runner chưa khả dụng

Ba phương án có trách nhiệm:

1. Dùng hosted ARM runner có entitlement theo GitHub runner documentation hoặc self-hosted ARM runner hardened.
2. Dùng nhiều native Buildx nodes/managed builder và vẫn test artifact trên thiết bị ARM thực.
3. Dùng QEMU cho build và test bước đầu, **ghi rõ chưa có native ARM QA** và chặn production nếu contract yêu cầu.

**Không giả mạo một biến thể ARM bằng cách sửa manifest descriptor của image amd64.** OCI index có label arm64 không khiến binary x86 tự chạy trên ARM.

## 9. Xác minh release: kiểm tra registry index và chạy từng variant

### 9.1. Kiểm tra index với imagetools

Sau khi image đã push, từ máy có quyền đọc registry:

~~~bash
docker buildx imagetools inspect \
  ghcr.io/example-org/multiarch-lab:<commit-sha>
~~~

Thay `<commit-sha>` bằng SHA/tag thực và thay image path. Kiểm tra ít nhất:

- Top-level digest và loại media type của image/index.
- Có descriptors `linux/amd64` và `linux/arm64`.
- Mỗi descriptor có digest hợp lệ, không trỏ ngẫu nhiên tới image release khác.
- Có platform `linux/arm/v7` hay `windows/amd64` nào xuất hiện ngoài contract không.
- Có manifest extra cho SBOM/provenance/attestation; **đừng coi unknown/unknown là một runtime CPU mới**.

### 9.2. Kiểm tra máy móc từ raw OCI JSON

Với một registry image index hợp lệ, có thể dùng:

~~~bash
docker buildx imagetools inspect \
  --raw ghcr.io/example-org/multiarch-lab:<commit-sha> |
  jq -e '
    any(.manifests[]?; .platform.os == "linux" and .platform.architecture == "amd64")
    and
    any(.manifests[]?; .platform.os == "linux" and .platform.architecture == "arm64")
  '
~~~

Lệnh `jq -e` trả mã lỗi khi biểu thức trả `false`/`null`, giúp CI gate không chấp nhận index thiếu một target. Nếu output là **single-platform manifest** không có `.manifests`, phép thử trên sẽ thất bại (đúng với contract yêu cầu multi-platform).

**Vẫn thiếu gì?** Hai descriptors có thể tồn tại nhưng image layers/binary vẫn sai, hoặc phiên bản ở một arch chưa được test. Bước inspect là **metadata verification**, không phải runtime verification.

### 9.3. Pull bằng index digest trên đúng native host

Khi đã có **index digest thật** từ job merge:

~~~bash
docker pull \
  --platform linux/amd64 \
  ghcr.io/example-org/multiarch-lab@sha256:<index-digest>
~~~

trên host Linux amd64, và:

~~~bash
docker pull \
  --platform linux/arm64 \
  ghcr.io/example-org/multiarch-lab@sha256:<index-digest>
~~~

trên host Linux arm64. Các giá trị `<index-digest>` là placeholders; dùng output thực của `--metadata-file` hoặc từ registry.

Trên từng host, dùng một port loopback lab và chạy:

~~~bash
docker run -d --rm --name release-smoke \
  -p 127.0.0.1:18088:8080 \
  ghcr.io/example-org/multiarch-lab@sha256:<index-digest>

curl -fsS --max-time 5 http://127.0.0.1:18088/healthz
curl -fsS --max-time 5 http://127.0.0.1:18088/platform
docker stop release-smoke
~~~

Chạy **trên môi trường được cấp quyền**, thay digest thật và bảo đảm cổng/tên chưa bị dùng. Kỳ vọng output tương ứng `linux/amd64` hoặc `linux/arm64`. Nếu `curl` chạy trước khi server listen, cần một vòng retry có timeout trong CI; workflow matrix phần 8 đã minh họa.

### 9.4. Tại sao phải dùng image digest **sau khi merge** cho test?

Nếu test một tag `myapp:arm64-test` rồi deploy `myapp:latest`, giữa hai thời điểm tag có thể đổi. Với cùng source commit, nếu publish được thực hiện hai lần với build args/time/caches khác nhau, binary cuối cũng có thể không hoàn toàn byte-identical.

**Chọn test đúng artifact phát hành:** image index digest là định danh ổn định của release; khi test bằng reference `repository@sha256:<index>`, runtime chọn variant từ cùng index đã publish. CI nên ghi điều này vào release record.

### 9.5. Kiểm thử manifest khác với test behavior

| Lớp | Phép thử | Có thể phát hiện |
| --- | --- | --- |
| Builder capability | `buildx inspect --bootstrap` | Builder chưa hỗ trợ target |
| Build | `buildx build --platform` | Compiler/layer instruction lỗi |
| Registry | `imagetools inspect --raw` | Thiếu arch/index sai |
| Static binary | `file`, `readelf` khi có | ELF machine/loader/ABI sai |
| Native runtime smoke | `docker run` trên runner tương ứng | `exec format error`, startup/port |
| Integration per arch | DB/queue/TLS/file/CPU features | Lỗi chức năng, native deps |
| Deployment canary | Staging từng node type | Scheduling, registry auth, volumes/network |
| Production monitoring | Error budget/latency/alerts | Regression theo traffic thực |

**Không gọi một build green là release green** khi các tests của một target còn pending hoặc chưa có runner chạy native.

## 10. Phát hành theo digest, promotion và rollback

### 10.1. Phân biệt candidate tag và stable tag

Một pipeline vững chắc có ít nhất hai giai đoạn:

~~~mermaid
flowchart LR
    A["Commit SHA"] --> B["Build amd64 + arm64"]
    B --> C["Candidate OCI index\n:commit-sha"]
    C --> D["Index + native runtime + integration tests"]
    D --> E{"Pass tất cả target?"}
    E -->|Không| F["Block promotion + issue"]
    E -->|Có| G["Approval / release policy"]
    G --> H["Promote index digest\n:1.2.3 / :stable"]
    H --> I["Deploy by digest"]
    I --> J["Monitor + rollback policy"]
~~~

Workflow phần 8 tạo tag `:<commit-sha>` **trước** hậu kiểm index để có reference phục vụ kiểm thử. Tag đó là **candidate artifact** cho đến khi job `verify-published` cùng các test/approvals khác hoàn thành; không nên deploy nó tự động ra production chỉ vì job `merge` vừa thành công.

### 10.2. Promotion không cần rebuild variants

Giả sử index digest `sha256:...` đã được kiểm thử, người vận hành có thể tạo thêm version tag trỏ đến **cùng image index** bằng `imagetools create` theo quy trình registry/release:

~~~bash
# Cú pháp minh họa: thay source digest hợp lệ và tag thuộc registry của bạn.
docker buildx imagetools create \
  --tag ghcr.io/example-org/multiarch-lab:1.2.3 \
  ghcr.io/example-org/multiarch-lab@sha256:<validated-index-digest>
~~~

Theo CLI docs, khi nguồn đã là index, thao tác có thể sao chép index tới tag đích, không cần compile lại. Tuy nhiên registry/index annotations/provenance policy cần được xác minh; việc tạo tag mới vẫn cần quyền **ghi** registry. Luôn inspect tag sau promotion và kiểm tra digest kỳ vọng.

**Lưu ý:** nếu dùng tag mutable `stable`, chỉ một pipeline có thẩm quyền nên ghi tag đó, có lock/concurrency group/approval. Với registry hỗ trợ immutable tag policy, version tags nên không bị ghi đè để giảm rollback nhầm.

### 10.3. Deployment trỏ tới index digest

Với heterogeneous Linux cluster:

~~~yaml
services:
  api:
    image: ghcr.io/example-org/multiarch-lab@sha256:<validated-index-digest>
    deploy:
      replicas: 3
~~~

Mẫu trên chỉ minh họa image reference; phải thay digest hợp lệ, network, storage, secrets và policy thực tế. Ở Docker Swarm, worker phù hợp sẽ resolve platform variant từ index; nếu host/node dùng OS/architecture không có trong index, task sẽ thất bại.

Một khi deploy bằng **index digest**, các nodes cùng lấy release snapshot đã được ghi nhận. Đây là lợi ích của digest pinning so với tag có thể đổi trong lúc scale/restart.

### 10.4. Rollback cần giữ cả hai variants cũ

Nếu bản mới gây crash trên ARM nhưng x86 vẫn hoạt động:

- Có thể rollback **toàn bộ index release** để giữ tính nhất quán.
- Hoặc áp dụng canary/node pool rollout theo chính sách được thiết kế, nếu hệ thống chịu được hai version trong thời gian chuyển đổi.
- Không tự thay ARM manifest của một release đang chạy bằng image tùy ý mà bỏ qua release QA.

Rollback theo index digest cũ chỉ hoạt động nếu registry còn giữ index **và cả manifests/layers con**, node có quyền pull, secrets/config và schema dữ liệu vẫn tương thích.

### 10.5. Không dùng image ID local thay index digest

~~~bash
docker image inspect --format '{{.Id}}' IMAGE_REF
docker image inspect --format '{{json .RepoDigests}}' IMAGE_REF
~~~

`Id` của Docker image thường là config digest cho variant local; nó **khác** digest của OCI index. Nếu bạn copy `docker image inspect .Id` vào manifest index deployment, registry resolution có thể không thực hiện đúng.

**Source of truth cho multiarch release là registry index digest**, gắn với commit/build attestation và test results.

### 10.6. Nếu một platform không còn cần hỗ trợ

Không tự bỏ `linux/arm64` khỏi release chỉ vì job ARM hôm nay không có runner. Nếu product contract đang hỗ trợ ARM production, đó là **release blocker**. Muốn deprecate phải có kế hoạch: invent deployed nodes, thông báo, migration, thời hạn dừng support và tiêu chí rollback.

Ngược lại, không tiếp tục publish một `linux/arm/v7` variant đã EOL chỉ vì nó từng tồn tại trong index; cần bỏ theo chính sách có owner, quan sát người dùng và đánh giá rủi ro.

## 11. Bảo mật chuỗi cung ứng trong pipeline multi-platform

### 11.1. Build được cho cả hai arch chưa đủ là release đáng tin cậy

Một multi-platform index có thể bị ảnh hưởng bởi:

- Dockerfile/source từ pull request bị chèn lệnh chạy trên builder.
- Base image tag đổi giữa hai jobs.
- Compromised package registry, Go module proxy, npm/pip registry hoặc cache.
- Registry credentials quá rộng, bị lộ qua logs/build args.
- Runner self-hosted chưa cô lập, phục vụ jobs từ nhiều mức độ tin cậy.
- Một arch bị bỏ qua vulnerability scan hoặc được build từ source/flag khác.
- Tag final được ghi lại ngoài luồng release/approval.

**Cần kiểm soát** source provenance, build identity, artifact digest, package inventory và quyền push ở từng bước, chứ không chỉ kiểm tra index có hai manifests.

### 11.2. Không truyền secrets bằng ARG/ENV trong Dockerfile

Ví dụ **không nên làm**:

~~~dockerfile
ARG REGISTRY_TOKEN
RUN curl -H "Authorization: Bearer $REGISTRY_TOKEN" https://example.com/private-dep
~~~

Build args và command traces/history có thể làm lộ bí mật trong metadata/logs/cache tùy cách sử dụng. Nếu build thực sự cần credential, dùng **BuildKit secret mounts** trong stage:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23 AS fetch
RUN --mount=type=secret,id=dep_token \
    test -s /run/secrets/dep_token && \
    echo "token is present; do not print its contents"
~~~

Đây là **đoạn minh họa việc mount/kiểm tra secret**, không có logic tải dependency thực. Token được BuildKit mount tạm trong đúng `RUN` có khai báo, không tự trở thành `ENV` và không nên copy vào final image.

Khi gọi Buildx trong CI:

~~~bash
# Chỉ chạy với credential được cấp từ secret store trên runner đáng tin cậy.
docker buildx build \
  --secret id=dep_token,env=DEP_TOKEN \
  --platform linux/amd64 \
  --push --tag registry.example.com/team/api:1.2.3 .
~~~

Thay nguồn token và tag bằng giá trị thật trong môi trường được quản lý. **Không echo token** và không cho step không tin cậy chạy tùy ý với `DEP_TOKEN`. Các image variants cần cùng chính sách dependency/secret access.

### 11.3. Tách job PR validation khỏi job release có credential

| Job | Source trust | Quyền registry hợp lý | Hành vi |
| --- | --- | --- | --- |
| Pull request từ fork | Mã có thể không tin cậy | **Không cấp push secrets** | Lint/test/build không publish protected tag |
| Push branch chính đã review | Trusted commit theo policy | Có thể push vào candidate repository | Build/push by digest |
| Merge/promote | Chỉ dùng digests của workflow đã qua gates | Quyền ghi protected tag/index | Tạo index/retag một lần |
| Deploy production | Artifact đã verify + approval | **Read-only** cho pull; deploy identity tách biệt | Pull image by digest, rollout |

**Tuyệt đối tránh** workflow `pull_request_target` kết hợp checkout/execute mã PR không tin cậy và sử dụng registry/secrets có quyền cao. Trên self-hosted runners, mã không tin cậy còn có thể ảnh hưởng runner filesystem/Docker socket; cần isolation, ephemeral runners và policy chặn kết nối tới mạng nội bộ nhạy cảm.

### 11.4. Bảo vệ Docker daemon và QEMU/binfmt host

Docker socket/daemon có quyền mạnh trên host, trong nhiều cấu hình gần tương đương host administrator. Không mount `/var/run/docker.sock` vào workload chỉ để làm CI dễ hơn. Với remote BuildKit/Engine, dùng SSH/TLS certificate-backed auth, không mở TCP unauthenticated public endpoint.

QEMU/binfmt registration tác động host kernel configuration; nếu runner image đã được chuẩn bị, ưu tiên dùng setup được duyệt. Không gọi privileged helper từ mọi PR hoặc trên shared production node.

### 11.5. SBOM và provenance trên từng artifact

Buildx/BuildKit có thể tạo attestations liên quan **SBOM** và **provenance**:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --provenance=mode=min \
  --sbom=true \
  --tag registry.example.com/team/api:1.2.3 \
  --push .
~~~

Những tùy chọn chỉ minh họa; định dạng/khả năng lưu attestations còn phụ thuộc BuildKit/registry exporter/version. **SBOM liệt kê thành phần không đồng nghĩa quét hết CVE**; provenance xác nhận thông tin quá trình build theo cơ chế attestation nhưng **không tự bảo đảm builder không bị compromise**.

Với pipeline matrix, cần kiểm tra SBOM/provenance **thuộc từng platform artifact** và gắn với index digest cuối; không scan `linux/amd64` rồi khai báo cả `linux/arm64` đã được kiểm chứng. Dữ liệu chứng thực có thể làm index có các descriptors không phải runtime platforms, nên phép kiểm tra nên lọc theo `platform.os` và `platform.architecture`.

### 11.6. Ký artifact và policy deploy

Một tổ chức có thể ký image index digest bằng công cụ như Sigstore Cosign, áp admission policy xác minh signature/provenance và chỉ cho deploy từ registry/repository được duyệt.

**Phân biệt rõ:**

- **Digest**: định danh nội dung.
- **Signature**: bằng chứng một identity/key đã ký digest theo scheme tin cậy.
- **SBOM**: inventory các thành phần.
- **Vulnerability scan**: đối chiếu inventory với advisories.
- **Provenance**: thông tin source/builder/build invocation.
- **Native runtime tests**: bằng chứng behavior trên target host.

Không phần nào tự thay thế các phần còn lại. Signing một image lỗi ABI không biến nó thành image chạy được trên ARM.

### 11.7. Giữ trách nhiệm rõ khi rebuild chỉ một platform

Khi chỉ bản arm64 bị lỗi, có thể build/push lại per-platform manifest rồi tạo **index mới có digest mới**, dù variant amd64 không thay đổi. Không ghi đè index digest cũ; immutable digest giúp rollback/reconcile chính xác. Kiểm thử/re-attest **index mới** và ghi lại mối liên hệ với source SHA/release ticket.

Không tái sử dụng tag đã được tổ chức công bố immutable nếu nội dung index thay đổi. Tạo candidate build/release mới rồi promote đúng quy trình.

## 12. Cache, hiệu suất và chi phí runner

### 12.1. Cache của build không đồng nghĩa output image

BuildKit có layer/cache records nhằm bỏ qua công việc ở lần build sau, nhưng **cache không phải OCI index đã publish**. Một pipeline báo cache hit vẫn cần xuất image theo `--push` và verify registry output.

Những thứ ảnh hưởng cache:

- Dockerfile layer order và `COPY` lockfiles sớm.
- Base image digest và toolchain version.
- Build args (trong bài gồm `TARGETARCH`/`TARGETOS`).
- Kiến trúc builder và target.
- External cache backend/namespace, TTL, permissions.
- Package manager cache mount và network availability.

### 12.2. Scope cache theo kiến trúc để tránh ghi đè

Với GitHub Actions `type=gha`:

~~~yaml
cache-from: type=gha,scope=multiarch-amd64
cache-to: type=gha,scope=multiarch-amd64,mode=max
~~~

và job ARM:

~~~yaml
cache-from: type=gha,scope=multiarch-arm64
cache-to: type=gha,scope=multiarch-arm64,mode=max
~~~

Nếu các jobs dùng **cùng scope** và cùng ghi cache, một platform có thể làm cache metadata của platform kia bị thay thế; hiệu quả cache không ổn định. Tách scope cũng giảm race/eviction nhầm, dù những layers platform-independent có thể tái sử dụng ít hơn.

Docker GitHub Actions cache backend hiện cần sử dụng **GitHub Cache service API v2**; các self-hosted runners/Buildx/BuildKit cũ có thể gặp lỗi legacy API shutdown. Khi CI báo lỗi cache exporter, kiểm tra phiên bản builder/cache API và quyền, **đừng bỏ qua một lỗi build thật chỉ vì nghĩ mọi nonzero exit đều là cache miss**.

### 12.3. Cache write permission khác registry push permission

Một token có quyền `packages: write` để push GHCR **không mặc nhiên** được quyền ghi GitHub Actions cache trong mọi event. Cache write có chính sách riêng; pull requests, forks hoặc một số workflow events có thể chỉ có quyền đọc.

Khi cache export là tối ưu hiệu suất chứ không phải điều kiện đúng:

~~~yaml
cache-from: type=gha,scope=multiarch-amd64
cache-to: type=gha,scope=multiarch-amd64,mode=max,ignore-error=true
~~~

`ignore-error=true` có thể khiến cache export failure không làm fail build; **không giải quyết permission**, không đảm bảo cache đã lưu. Nên log/cache metrics cho phép phân biệt “image push thành công nhưng cache không lưu” với “build/push thất bại”.

### 12.4. Registry cache là lựa chọn khác

Ở CI không dùng GitHub Actions backend hoặc cần chia sẻ cache giữa self-hosted builders:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --cache-from type=registry,ref=registry.example.com/team/api:cache-amd64 \
  --cache-to type=registry,ref=registry.example.com/team/api:cache-amd64,mode=max \
  --tag registry.example.com/team/api:test-amd64 \
  --push .
~~~

Cache ref là một **registry artifact riêng**; cần retention/security policy, quyền push/pull và chi phí lưu trữ phù hợp. Không dùng cache tag như release runtime tag hoặc cho phép untrusted jobs ghi cache dùng lại trong protected builds.

### 12.5. RUN --mount=type=cache không tự đi vào GitHub Actions cache

Trong Dockerfile:

~~~dockerfile
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download
~~~

cache mount phục vụ Go module downloads giữa các lần build trên builder; theo Docker docs, cache exporter `type=gha` **không tự động bao gồm nội dung cache mounts theo cách tương tự layer cache**. Nếu cần chuyển cache mounts giữa ephemeral runners, phải dùng workflow/cơ chế riêng được đánh giá về security và integrity; không coi `--cache-to type=gha` là đủ cho mọi cache path.

### 12.6. Hiệu năng QEMU và native phải được đo

| Kiểu build | Hạng mục thường có chi phí lớn | Cách tối ưu |
| --- | --- | --- |
| QEMU | Compiler/native package build/arch-specific `RUN` dưới emulation | Cross-compile hoặc native arm runner |
| Native matrix | Hai runners startup, artifact handoff, duplicate build context | Cache theo arch, test song song |
| Multi-node builder | Quản trị builder nodes, network transfer | Shared cache/affinity và monitoring |
| Cross-compile | C toolchain/sysroot/native dependencies | Pin toolchain và test target ABI |
| Remote/managed builder | Network latency, quota, dữ liệu source cần gửi | Giới hạn build context, cache và credential scope |

Không hứa “native luôn rẻ hơn” nếu chi phí runner ARM/cloud cao và workload rất nhỏ; so sánh **thời gian build p50/p95, cache hit, CPU-minutes, registry egress và thất bại do môi trường** bằng dữ liệu của chính pipeline.

### 12.7. Một cách tăng tốc không được làm giảm độ tin cậy

Chạy `go test`/lint trên amd64 có thể nhanh, nhưng nếu release contract yêu cầu arm64 runtime test, **không cắt job arm64 vì build lâu**. Có thể chạy test stages đồng thời, giữ artifact cache và dùng native runner tối ưu; không bỏ qua tests bắt buộc hoặc tái gắn nhãn một binary x86 thành arm64.

## 13. Troubleshooting multiarch build/push/merge/runtime

### 13.1. Sơ đồ chẩn đoán theo tầng

~~~mermaid
flowchart TD
    A["Multiarch release lỗi"] --> B{"Lỗi ở giai đoạn nào?"}
    B -->|Runner scheduler| C["runs-on / labels / CPU availability / quotas"]
    B -->|BuildKit build| D["Builder driver/platforms/QEMU/toolchain"]
    B -->|Push| E["Registry auth/TLS/permissions/cache exporter"]
    B -->|Merge| F["Digest files/manifest sources/tag race"]
    B -->|Pull/deploy| G["Index missing target/registry access"]
    B -->|Runtime| H["Wrong binary/ELF loader/native libs/app behavior"]
    C --> I["Kiểm tra uname -m / buildx inspect"]
    D --> I
    E --> J["Image ref + manifest digest + logs"]
    F --> J
    G --> J
    H --> K["Test đúng image digest trên native target"]
    I --> L["Sửa đúng tầng, build/push artifact mới"]
    J --> L
    K --> L
    L --> M["Verify cả amd64 và arm64 trước promote"]
~~~

### 13.2. Bảng lỗi → nguyên nhân → phép kiểm tra

| Triệu chứng | Nguyên nhân có thể | Phép kiểm tra/sửa ưu tiên |
| --- | --- | --- |
| Job `ubuntu-24.04-arm` không được schedule | Runner không available, quota/plan/policy | Xem GitHub runner labels/entitlements; dùng native ARM được cấp |
| Runner gắn label arm64 nhưng `uname -m=x86_64` | Self-hosted label sai | Fail fast, sửa runner inventory |
| `buildx inspect` không liệt kê arm64 | Builder không có worker/QEMU/cross support | Xem driver/nodes/platform list, setup phù hợp |
| `exec format error` ở `RUN` | Builder cố chạy target binary mà không có binfmt/native node | Cross-compile đúng hoặc cấp builder native/QEMU |
| Build ARM rất chậm | Build stages đang chạy dưới QEMU | Đo timings, dùng native node/host stage |
| `multiple platforms feature is currently not supported for docker driver` | Builder/image store/driver không hỗ trợ cách xuất | Dùng `docker-container` driver và `--push` |
| `--load` multiarch thất bại | Classic image store hoặc exporter chỉ hỗ trợ single manifest | Test từng platform `--load` hoặc dùng containerd store |
| `no matching manifest for linux/arm64` | Registry index không có arm64 descriptor | `imagetools inspect --raw`, rebuild/publish arm64 |
| Index có arm64 nhưng `exec format error` khi start | Binary trong arm64 variant là amd64 hoặc ABI sai | Inspect binary, sửa TARGETARCH, test native |
| `no such file or directory` dù executable tồn tại | Thiếu ELF loader/script interpreter | Kiểm tra libc/shebang/loader trong final image |
| `pull access denied` từ runner hoặc deployment node | Thiếu registry permission/token | Registry login/least-privilege pull rights |
| `x509: certificate signed by unknown authority` | Runner/node không trust CA registry | Sửa CA/trust của đúng Docker daemon/BuildKit |
| `manifest unknown` sau merge | Source digests bị GC, sai image repo, chưa push | Xem artifact digest source và registry |
| `imagetools create` lỗi | Manifests không hiện diện hoặc không có quyền ghi | Kiểm tra source registry/repository, auth, media types |
| Chỉ còn một arch sau hai job push | Hai platform jobs cùng push một mutable tag | Push per digest rồi merge một lần |
| Merge artifacts còn một file | Một job failed/cancel, upload/download không đủ | Chặn merge, require exactly 2 digests |
| `jq` trả false | Raw JSON thiếu expected `manifests[]` hoặc platform | Kiểm tra index/media type, CI policy |
| `unknown/unknown` trong index | Có thể là SBOM/provenance attestation manifests | Lọc runtime descriptors theo OS/arch |
| Cache API v1 shutdown | Buildx/BuildKit self-hosted cũ | Upgrade toolchain/gha backend v2 |
| `cache-to type=gha` permission denied | Cache service policy/event không cho ghi | Chỉnh policy/skip cache export; không mask build error |
| Registry tag :latest trỏ sang version khác | Concurrent publish jobs, mutable tag | Candidate immutable tag, serialize promotion |
| Release x86 pass nhưng ARM crash | Chỉ test source x86/cross-compile; thiếu native test | Native ARM smoke/integration trên index digest |
| Manifest digest bị lấy nhầm từ `docker image inspect .Id` | Config digest của local variant | Lấy **index digest** từ imagetools/merge metadata |
| Swarm tasks chỉ chạy x86 nodes | ARM image không có hoặc placement chỉ x86 | Kiểm tra node arch, scheduler, image index |
| Docker Desktop chạy khác Linux CI | Mac/Windows host VM, different builder/runtime | Ghi đúng OS/runtime/platform từ Engine |

Những chuỗi lỗi trong bảng là **dạng thường gặp**, không phải một API mã lỗi thống nhất của mọi bản Docker/BuildKit/registry. Đọc đúng logs và trạng thái ở **giai đoạn lỗi** trước khi sửa.

### 13.3. Thử ngay bốn câu lệnh read-only

~~~bash
docker context show
docker buildx ls
docker buildx inspect --bootstrap
docker buildx imagetools inspect IMAGE_REF
~~~

`IMAGE_REF` là tag/digest registry thật. Đối với một CI failure, ghi:

~~~text
Source SHA:
Job ID / runner label:
Runner uname -m:
Buildx builder / driver / nodes:
Target platform:
Dockerfile TARGETOS/TARGETARCH:
Registry image ref:
Output manifest digest:
Final index digest:
Failure stage:
Sanitized error:
~~~

**Đừng đưa auth token, private key hoặc full environment dump vào ticket**. Phân biệt `uname -m` của runner với architecture của remote BuildKit worker, tránh sửa sai máy.

### 13.4. Một image index hợp lệ nhưng vẫn crash trên ARM

Quy trình:

1. Xác minh top-level index có `linux/arm64`.
2. Dùng index digest thật pull trên **native arm64 host**.
3. Kiểm tra `.Os`/`.Architecture` của image đã pull, rồi chạy container và ghi exit/log.
4. Nếu `exec format error`, kiểm tra compiled executable (ELF Machine), Dockerfile `TARGETARCH`, `COPY --from` và platform overrides.
5. Nếu `no such file`, kiểm tra dynamic loader, interpreter/shebang, libc compatibility.
6. Nếu service chạy nhưng hành vi sai, điều tra native libraries/CPU instructions/timeouts, không kết luận manifest lỗi.
7. Build variant mới, ghi digest mới, tái test và ghép index release mới.

Trên image `scratch` không có `sh`, `readelf` hoặc `file`, nên **không thể giả định `docker exec ... sh` sẽ dùng được**. Có thể inspection artifact ở stage builder hoặc công cụ ngoài image, không thêm debug tools vào production final image chỉ để tránh thiết kế đúng.

### 13.5. Khi ARM runner báo lỗi mà QEMU runner pass

Đây là tín hiệu quan trọng: QEMU emulation có thể bỏ qua/khác một số behavior, native runner có filesystem/kernel/libc/CPU features khác, hoặc builder cache/source/toolchain drift.

Hãy:

- So sánh source SHA, Dockerfile digest, base image digest, toolchain versions.
- Kiểm tra ARM runner CPU model, kernel, Docker Engine, cgroup config.
- Chạy lại **đúng index digest** ở cả hai môi trường.
- Xem test nào thật sự chạy dưới ARM so với test chỉ compile chéo.
- Không ghi đè ARM failure bằng một kết quả QEMU green cũ.

### 13.6. Khi multiarch build xanh nhưng CI merge thất bại

Phân loại:

- Không thấy digest file: upload-artifact/download-artifact path/pattern hoặc job không export output.
- Digest file trùng tên: source artifacts không thuộc các platform khác nhau, hoặc cả hai jobs dùng cùng output digest.
- Source manifest bị xóa bởi registry garbage collection/retention quá sớm.
- Các nguồn không nằm trong registry/repository phù hợp cho `imagetools create`.
- Thiếu registry auth ở **merge job** dù build jobs đăng nhập thành công.
- Version Docker Buildx/media type/attestations không tương thích với registry đang dùng.
- Tag đã có immutable policy và không được overwrite.

**Đừng sửa bằng cách build lại cả hai variants trong merge job theo kiến trúc của merge runner.** Sửa truyền digests/registry permissions; nếu cần rebuild, điều phối lại per-platform jobs như một release mới.

## 14. Quy trình release CI/CD có bằng chứng, từ commit đến deployment

### 14.1. Runbook 10 bước

1. **Xác định supported platforms** và mapping deployment nodes; không tự thêm architectures ngoài hợp đồng.
2. **Kiểm tra môi trường build**: runner labels, CPU thật, BuildKit driver, QEMU/native/cross support.
3. **Đóng băng source và dependencies**: commit SHA, Dockerfile, lockfiles, base image policy.
4. **Build/test từng variant**: compile cho đúng TARGETOS/TARGETARCH và native runtime smoke tests.
5. **Quét từng variant**: vulnerabilities/SBOM, secret/config controls, license/provenance theo policy.
6. **Push artifacts theo digest**, không cho hai jobs cùng ghi tag release.
7. **Ghép image index** khi cả hai manifest đã ở registry; ghi exact final index digest.
8. **Pull/test artifact đã publish bằng index digest** trên native x86/ARM runners và staging theo node type.
9. **Promotion sau approval**: tag version/stable một lần, ký/chứng thực nếu cần; deploy theo digest.
10. **Quan sát và lưu record**: replicas, node architectures, logs/health, rollback reference, cảnh báo advisories mới.

### 14.2. Cổng chất lượng tối thiểu

| Gate | Điều kiện pass | Khi fail |
| --- | --- | --- |
| Runner architecture | `uname -m` đúng mapping mỗi target | Block, sửa runner |
| Builder capability | Buildx biết target/platform/build strategy | Block, setup builder |
| Source consistency | Hai jobs dùng cùng source SHA/dependency policy | Block, rebuild đồng bộ |
| Per-arch build | Cả amd64/arm64 build thành công | Block |
| Per-arch smoke | HTTP/app trả platform đúng trên native runners | Block |
| Registry publication | Có manifest digests trong repository có quyền pull | Block |
| Merge completeness | Có đúng hai source artifacts cho yêu cầu hai platforms | Block |
| OCI index metadata | Có amd64 + arm64 descriptors | Block |
| Published runtime | Pull/run bằng **index digest** trên cả hai native runners | Block |
| Supply-chain policy | Scan/provenance/signature/credentials theo quy định | Block hoặc exception được phê duyệt |
| Deploy health | App ready và business functions phù hợp | Rollback/incident triage |

**Không nên cho phép publish `stable` khi native ARM test fail**, dù index metadata và AMD64 smoke test đều pass. Nếu release pipeline chỉ chạy x86 do ngân sách/hạ tầng, phải định nghĩa rõ phạm vi hỗ trợ hoặc có ngoại lệ hợp pháp, không tự tuyên bố đủ hai architectures.

### 14.3. Ghi release evidence thành một bản có thể audit

~~~yaml
release:
  source_commit: "<full-git-sha>"
  image: "ghcr.io/example-org/multiarch-lab"
  candidate_tag: "<full-git-sha>"
  index_digest: "sha256:<real-index-digest>"
  platforms:
    linux/amd64:
      manifest_digest: "sha256:<amd64-manifest-digest>"
      build_runner: "native x86-64 runner id"
      smoke_test: "passed"
    linux/arm64:
      manifest_digest: "sha256:<arm64-manifest-digest>"
      build_runner: "native AArch64 runner id"
      smoke_test: "passed"
  validation:
    index_verified: true
    published_native_runtime_tested: true
    sbom_and_vulnerability_policy: "passed per platform"
    approval: "<review reference>"
  deployment:
    image_reference: "ghcr.io/example-org/multiarch-lab@sha256:<index>"
    status: "pending"
~~~

Đây là **mẫu báo cáo**, không phải file cấu hình của Docker và không được giả định các giá trị `passed` có thật. CI phải điền từ kết quả thật; các placeholders không được copy vào deployment manifest. Bảo vệ thông tin runner/network nội bộ, không nhúng secrets.

### 14.4. Nếu production có cả x86 và ARM

Một rollout tốt cần quan sát **cả hai nhóm nodes**, ví dụ:

~~~text
amd64 nodes -> selected manifest A -> app health + business test
arm64 nodes -> selected manifest B -> app health + business test
~~~

Việc cluster có 5/5 replicas tổng không chứng minh mọi node architectures đã được phủ; có thể scheduler chỉ chạy replicas ở amd64 vì arm64 node unavailable hoặc placement rules. Khi kiến trúc ARM bắt buộc, test/canary phải bao gồm ARM node thực.

### 14.5. Quản lý việc phát hành lại cùng commit

Rebuild cùng Git SHA nhưng thay toolchain/base/BuildKit có thể tạo **index digest mới**. Không dùng “source commit giống nhau” để đánh đồng hai artifacts. Đặt build identity hoặc release attempt riêng, lưu index digest thật và test lại.

Nếu version tag được đặt immutable, không cố overwrite nó để cập nhật một dependency an ninh; dùng version/patch release mới, giữ rollback record và công bố index digest mới.

## 15. Các tình huống thực tế: chọn runner và publish cho đúng

### Ca 1 — Hai jobs đều push thành công nhưng tag chỉ còn arm64

**Tình huống:** job AMD64 chạy `docker buildx build --platform linux/amd64 --tag myapp:1.0 --push`; job ARM chạy `--platform linux/arm64 --tag myapp:1.0 --push` cùng repository.

**Giải thích:** mỗi job ghi một **single-platform manifest vào cùng mutable tag**; job chạy sau có thể ghi đè reference của job trước. Xanh ở hai jobs không chứng minh multi-platform index tồn tại.

**Cách sửa:** push **theo digest** hoặc tags per-arch tạm riêng biệt, đợi đủ artifacts, tạo index cuối qua `imagetools create`. Sau đó inspect và test từng variant.

### Ca 2 — Index có arm64 nhưng entrypoint báo exec format error

**Tình huống:** Dockerfile:

~~~dockerfile
FROM --platform=$BUILDPLATFORM golang:1.27-alpine AS build
WORKDIR /src
COPY . .
RUN go build -o /out/server .

FROM scratch
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
~~~

Builder stage luôn compile binary cho `BUILDPLATFORM`. Khi xuất final `linux/arm64` từ amd64 builder, binary vẫn có thể là x86-64 nếu không dùng `GOOS`/`GOARCH` cho target.

**Cách sửa:** thêm `ARG TARGETOS`, `ARG TARGETARCH` và đặt env compile, hoặc dùng native target build stage. Test **final image** trên native ARM, không chỉ inspect metadata.

### Ca 3 — AMD64 CI chạy Go tests nhưng không thể tuyên bố ARM tests pass

**Tình huống:** `go test ./...` chạy trên runner `ubuntu-24.04`; sau đó cross-build ARM thành công và pipeline ghi `amd64 and arm64 tested`.

**Sai ở đâu?** Tests được **thực thi trên amd64**, chưa chắc đã chạy runtime ARM. Cross-compilation chỉ tạo binary, không tự kiểm tra ABI/native libraries/hành vi target CPU.

**Cách sửa:** chạy smoke/integration trên `ubuntu-24.04-arm` hoặc native ARM runner đã được cấp, lưu logs/test result theo `platform`.

### Ca 4 — QEMU build 35 phút, native ARM build 5 phút

Các con số ở tiêu đề là **giả định minh họa**. Nếu heavy compilation/decompression chạy dưới QEMU, chậm là điều có thể xảy ra.

**Điều tra:** phân tích BuildKit plain logs/timing, xác nhận stage chạy dưới emulation hay toolchain native, cache hit/miss, runner CPU/RAM. **Hướng sửa:** pin builder stage theo `BUILDPLATFORM` và cross-compile khi phù hợp, hoặc dùng ARM native runner/build node.

Không tắt toàn bộ tests để làm pipeline nhanh; đo tối ưu đúng điểm nghẽn.

### Ca 5 — Job arm64 không được schedule

**Tình huống:** workflow dùng `runs-on: ubuntu-24.04-arm` nhưng organization không có quyền hoặc quota runner tương ứng, hoặc runner image tạm unavailable.

**Hướng xử lý:** kiểm tra GitHub-hosted runner availability cho repo/plan, policy của org; chọn self-hosted ARM hardened hoặc managed builder. Nếu tạm fallback sang QEMU, phải **ghi rõ thay đổi mức độ kiểm thử**.

**Không** sửa `runs-on` thành `ubuntu-latest` rồi giữ tên job `native-arm-test`.

### Ca 6 — Builder báo hỗ trợ arm64 nhưng lệnh chạy RUN thất bại

**Tình huống:** `docker buildx inspect` có platform arm64, nhưng khi Dockerfile chạy một ARM binary trên x86 builder báo `exec format error`.

**Nguyên nhân có thể:** QEMU/binfmt registration chưa đúng ở builder host, BuildKit distribution/backend thiếu emulator, hoặc binary không hợp lệ. `Platforms` liệt kê support không bảo đảm mọi runtime instruction đều thành công.

**Sửa:** kiểm tra builder driver/worker, binfmt setup trong môi trường được phê duyệt hoặc chuyển sang native node/cross-compilation; không bật `--privileged` cho mọi CI job theo phản xạ.

### Ca 7 — Docker Buildx push thành công, docker images không thấy tag

**Tình huống:** builder dùng `docker-container` driver và `--push`.

**Đây có thể là hành vi đúng.** Output đã ở registry, không tự nạp local Docker Engine image store. Dùng `docker buildx imagetools inspect` và `docker pull --platform`; không kết luận push thất bại chỉ vì `docker image ls` không hiển thị tag.

### Ca 8 — Merge tạo index nhưng output có unknown/unknown

**Tình huống:** `imagetools inspect` hiển thị `linux/amd64`, `linux/arm64` và thêm các entries `unknown/unknown`.

**Giải thích có thể:** BuildKit/SBOM/provenance attestation manifests được liên kết trong index. Không phải mặc định là “image bị thiếu OS/arch”. Đọc raw manifest descriptors/media types, kiểm tra hai runtime platforms và attestation policy.

**Không** xóa attestations chỉ để màn hình trông “sạch” hơn nếu supply-chain policy đang yêu cầu chúng.

### Ca 9 — GitHub Actions cache export báo legacy API shutdown

**Tình huống:** self-hosted runner còn Buildx/BuildKit cũ sử dụng GitHub Actions cache API v1. Lần build trước hoạt động, nay cache exporter từ chối.

**Sửa:** nâng Buildx/BuildKit/docker builder setup theo yêu cầu API v2 của Docker docs; phân biệt build artifact đã push hay chưa, cân nhắc fail hoặc bỏ qua cache export theo policy. Không coi cache export lỗi là “không có hình ảnh” nếu registry artifact thật đã publish, nhưng release gates vẫn phải quyết định rõ.

### Ca 10 — Registry báo unauthorized chỉ trên ARM runner

**Tình huống:** amd64 job push được, arm64 job không pull private base image hoặc không push output.

**Nguyên nhân:** mỗi job chạy trên runner riêng, không dùng chung Docker login/config. ARM runner có thể không được cấp network, CA, token scopes hoặc secret propagation như amd64.

**Sửa:** cấu hình login/CA/trust riêng ở từng job cần truy cập registry; dùng tokens scoped đúng repository; không copy `~/.docker/config.json` chứa credential thô qua public artifacts.

### Ca 11 — CI merge dùng nhầm digest của lần build trước

**Tình huống:** artifact được download bằng pattern quá rộng, names không gắn đúng workflow run, hoặc re-run một job nhưng lấy nhầm output từ một release khác.

**Hậu quả:** index có hai platforms nhưng variants **không cùng source commit**. Không thể gọi đó là release đã kiểm thử đồng bộ.

**Sửa:** artifact handoff nội bộ đúng workflow/run, ghi digest + source SHA + platform, validate source provenance và chỉ merge khi cả hai thành phần thuộc cùng release attempt.

### Ca 12 — ARM node báo SIGILL dù /platform trả arm64

**Tình huống:** binary arm64 được compile với CPU instructions không có trên một dòng ARM hardware cũ; tag/index metadata đều đúng.

**Giải thích:** `arm64` là platform rộng, không cam kết tất cả CPU optional features. Tương tự `amd64` có CPU baseline và các mức instruction sets.

**Sửa:** xác định CPU minimum baseline trong contract, compiler `GOAMD64`/ARM flags hoặc native library options, test trên đại diện phần cứng tối thiểu. Không coi một ARM runner đời mới đại diện tuyệt đối mọi ARM node production.

### Ca 13 — Build thành công nhưng image arm64 thiếu Python native extension

**Tình huống:** Dockerfile copy `site-packages` hoặc `node_modules` từ một builder amd64 sang ARM runtime stage, kết quả metadata arm64 nhưng package có `*.so` kiến trúc x86-64.

**Sửa:** install/build dependencies đúng target platform, dùng wheel/binary packages của architecture phù hợp hoặc build native node; kiểm tra shared libraries ở final image. Không chỉ đổi `--platform` là đủ.

### Ca 14 — Single amd64 runner cố load cả hai variants

**Tình huống:** Buildx `docker-container` builder, lệnh `--platform linux/amd64,linux/arm64 --load` trên Docker Engine còn classic image store.

**Nguyên nhân:** exporter/local store không hỗ trợ load multi-platform index theo cách đó. **Sửa:** dùng `--push` để publish hoặc `--load` riêng từng single-platform variant cho local tests; nếu tổ chức cần local multiarch store, cân nhắc containerd image store được cấu hình/kiểm thử.

### Ca 15 — Phát hành đúng index nhưng Kubernetes/Swarm chạy toàn x86

**Tình huống:** CI đã publish amd64 và arm64; hệ thống deployment báo mọi replicas healthy, nhưng ARM node pool chưa nhận task nào do placement rules hoặc node không available.

**Kết luận:** release có cả variants, nhưng chưa chứng minh **production ARM runtime** đang hoạt động. Kiểm tra scheduler/node labels, affinity, taints/constraints, container/image IDs và canary trên ARM trước khi tuyên bố chuyển đổi kiến trúc hoàn tất.

### Ca 16 — Tag stable bị pipeline cũ ghi đè

**Tình huống:** Job release A cho commit cũ chạy chậm, release B cho commit mới hoàn tất trước; A cuối cùng push `:stable` sau B.

**Hậu quả:** registry mutable tag quay về release cũ dù dashboard job mới xanh.

**Sửa:** commit-SHA candidate tags, serialize promotion theo branch/environment, kiểm tra source index digest và dùng immutable version tags. Không cho per-platform build jobs cập nhật `stable`.

### Ca 17 — Update base image trong hai runners không đồng thời

**Tình huống:** CI runners build từ tag base có thể đổi theo giờ; image amd64 pull snapshot trước khi base tag cập nhật, ARM build sau nên có bản security patch khác.

**Đánh giá:** artifacts cùng source commit nhưng dependencies/base metadata không đồng nhất. Cần pin base image index digest/lockfile/toolchain và xác nhận target manifests theo từng platform, đặc biệt khi phải chứng minh provenance/compliance.

**Không yêu cầu digest của hai platform layers bằng nhau**: khác kiến trúc có thể có binary và layers khác nhau ngay cả khi cùng base image index.

### Ca 18 — Một platform lỗi security scan, người triển khai chỉ cần x86

**Tình huống:** native ARM scan phát hiện vulnerability policy blocker, x86 pass. Họ đề xuất vẫn gắn tag multiarch để production x86 chạy được.

**Quyết định:** nếu tag/release contract cam kết cả amd64/arm64, **block promotion** cho đến khi ARM được khắc phục hoặc có risk acceptance đúng thẩm quyền và phạm vi. Nếu chỉ phát hành x86, phải đổi phạm vi contract/tag và thông báo, không giả vờ multiarch verified.

## 16. Bài tập thực hành và kiểm tra hiểu đúng

### Bài A — Phân biệt runner, builder và target platform

Một hệ thống có:

~~~text
GitHub runner: ubuntu-24.04  (x86_64)
Buildx selected builder: remote BuildKit worker ARM64
Dockerfile builder stage: FROM --platform=$BUILDPLATFORM
Command: docker buildx build --platform linux/amd64,linux/arm64
Deployment: heterogeneous Linux cluster
~~~

Hãy xác định:

1. Lệnh `uname -m` ở runner phản ánh kiến trúc của ai?
2. `BUILDPLATFORM` trong Dockerfile thuộc môi trường nào?
3. `TARGETARCH` có giá trị gì khi build từng variant?
4. Builder có thể cần cross-compiler/QEMU cho trường hợp nào?
5. Vì sao build xanh chưa chứng minh cả hai variants có runtime test?
6. Dữ liệu nào cần ghi vào release để đối chiếu actual native runner?

### Bài B — Tự xây lab Go hai kiến trúc

Theo phần 5, tạo `go.mod`/`main.go`/Dockerfile/`.dockerignore` trên host lab:

1. Build `linux/amd64` với `--load` trên runner phù hợp.
2. Chạy ở loopback port, kiểm tra `/healthz` và `/platform`.
3. Build `linux/arm64` trên native ARM hoặc QEMU nếu chỉ có x86, **ghi cách test**.
4. Kiểm tra image metadata `Os/Architecture`.
5. Giải thích vì sao `FROM scratch` không có shell/CA bundle và điều đó ảnh hưởng ứng dụng thực thế nào.
6. Cố tình bỏ `GOOS`/`GOARCH` trong **nhánh lab**, build arm64 variant từ x86 builder và dự đoán lỗi; không publish biến thể sai vào protected release tag.
7. Sửa Dockerfile, build lại và test đến khi pass.

**Tiêu chí:** kết quả phải gồm logs/platform thực từ image cuối; không chỉ ghi đã chạy `docker buildx build`.

### Bài C — QEMU hay native?

Cho ba workloads:

| Workload | Đặc điểm | Câu hỏi quyết định |
| --- | --- | --- |
| API Go stdlib 20 MB | CGO disabled, compile nhanh | Cross-build + test ARM hay QEMU đã đủ? |
| C++ media codec | Build nặng, SIMD/native libs | Có nên dùng native ARM CI? |
| Python ML app | Wheels phụ thuộc arch, GPU/runtime constraints | Test trên target host/hardware nào? |

Hãy chọn phương án, nêu **chi phí và giới hạn**, đặt tiêu chí pass cho từng architecture. Không suy ra từ một dòng Dockerfile rằng mọi native dependencies có thể cross-compile dễ dàng.

### Bài D — Chẩn đoán race khi hai jobs push cùng tag

Timeline:

~~~text
08:00  build-amd64 -> push repo/app:1.0.0
08:01  build-arm64 -> push repo/app:1.0.0
08:03  push-amd64 done
08:05  push-arm64 done
08:06  docker buildx imagetools inspect repo/app:1.0.0
       only linux/arm64
~~~

Trả lời:

1. Tại sao cả hai jobs success nhưng release không multiarch?
2. Cách dùng `push-by-digest=true` giúp gì?
3. Merge job cần chờ những dependencies nào?
4. Vì sao merge phải kiểm tra index sau khi tạo?
5. Cần CI policy gì để `stable` không bị workflows khác ghi đè?

### Bài E — Giải thích pipeline native matrix

Đọc workflow phần 8 và chỉ rõ:

- Runner labels cho x86 và ARM; cách kiểm chứng native.
- Vì sao `buildx --load` chỉ dùng **một platform** trong smoke test.
- Vì sao Docker login lặp lại ở từng job.
- Artifact digest được tạo/lưu/truyền thế nào.
- Vì sao `merge` không chạy lại compiler.
- Khác nhau giữa `steps.build.outputs.digest` và `merge.outputs.index_digest`.
- Vì sao `verify-published` phải pull bằng **index digest**.
- Điều gì phải xảy ra nếu thiếu digest artifact ARM hoặc ARM smoke test fail?

### Bài F — CI release và security boundaries

Một tổ chức muốn chạy cùng workflow có `packages:write` và registry password trên mọi pull request từ fork, đồng thời dùng self-hosted ARM runner có Docker socket truy cập trực tiếp mạng nội bộ.

Hãy đánh giá rủi ro và thiết kế:

1. Phân tách PR validation khỏi protected build/push.
2. Điều kiện approval và quyền registry có hạn.
3. Runner isolation/ephemeral hosts, Docker daemon exposure.
4. BuildKit secret mounts và nguyên tắc không đưa secret vào `ARG`.
5. Cache poisoning/registry cache write policy.
6. Cách lưu provenance/SBOM và xác minh signatures trước deploy.

### Bài G — Khi đã có index nhưng ARM không chạy

Giả sử:

~~~text
Index: linux/amd64 present, linux/arm64 present
AMD64 /platform: linux/amd64
ARM64 docker run: exec format error
Dockerfile builder stage: FROM --platform=$BUILDPLATFORM
Go build command: go build -o /out/server .
~~~

Hãy:

1. Chỉ ra giả thuyết chính.
2. Nêu câu lệnh cần thay để cấp `TARGETOS/TARGETARCH` cho compiler.
3. Kiểm tra ELF Machine/runtime architecture bằng những công cụ nào?
4. Vì sao sửa manifest metadata không đủ?
5. Tại sao phải publish **index mới có digest mới** sau khi sửa?

### Bài H — Thiết kế kiểm thử cho production mixed-architecture

Production cluster có 60% replicas amd64, 40% arm64. Hãy thiết kế:

- Matrix native smoke tests **cho cả hai architectures**.
- Integration tests riêng khi ứng dụng xử lý files/native libraries.
- Canary theo từng node type và readiness/scheduler checks.
- Monitoring error rate/latency/memory theo arch.
- Ngưỡng rollback khi chỉ ARM lỗi.
- Registry/image digest inventory và rollback artifacts.
- Khi nào phải block promotion dù x86 pass?

### Bài I — Cache và chi phí

Một pipeline QEMU chạy 40 phút, native matrix dùng hai runners mỗi cái 8 phút nhưng có thêm 3 phút merge/tests (số liệu **giả định**). Hãy giải thích:

1. Nên so sánh wall-clock latency và compute-cost thế nào?
2. Cache hit/miss và registry egress có thay đổi quyết định?
3. Vì sao nên tách `scope` theo platform?
4. Khi `type=gha` cache backend báo API v1 lỗi, bước xử lý đúng là gì?
5. Nếu job không có cache write permission, `ignore-error=true` có nghĩa gì?
6. Khi native runner chưa có quyền truy cập, có được đổi label sang x86 nhưng gọi job đó là ARM-native không?

### Bài J — Lập release manifest và audit evidence

Dựng một bảng report cho:

~~~text
Source commit:      <sha thật>
Image index digest: sha256:<hash thật>
Platforms:          linux/amd64, linux/arm64
AMD64 manifest:     sha256:<hash thật>
ARM64 manifest:     sha256:<hash thật>
Tests:              native amd64 pass / native arm64 pass
SBOM/scan:          theo từng platform
Approval:           người chịu trách nhiệm
Deployment:         by index digest
~~~

Giải thích vì sao source commit SHA **không thay thế** image index digest và vì sao SHA của AMD64 manifest không thể dùng thay cho toàn bộ multiarch index.

### Bài K — Mở rộng sang linux/arm/v7

Sản phẩm muốn thêm một thiết bị edge ARM 32-bit.

1. `linux/arm64` đã cover `linux/arm/v7` chưa?
2. `GOARCH=arm` và `GOARM` liên quan thế nào?
3. Chạy kiểm thử trên thiết bị ARM32 thật hay emulator có rủi ro gì?
4. Base image có cung cấp `linux/arm/v7` không?
5. Nếu không có native runner, mức độ cam kết hỗ trợ nên ghi sao?
6. CI index gate cần đổi để yêu cầu đủ ba platforms như thế nào?

### Bài L — Tính đúng kết quả khi mất platform artifact

Giả sử per-platform jobs:

~~~text
amd64 build + smoke pass + push digest pass
arm64 build pass, smoke failed, push canceled
merge job: two digests required
~~~

Đề xuất kết quả phù hợp cho pipeline, release tag và issue tracker. Có nên xuất `:1.2.3` chỉ chứa amd64? Có nên bắt merge đọc digest từ lần chạy trước? Điều kiện nào có thể cho phép một sản phẩm **cố ý** phát hành single-platform tag riêng với phạm vi hỗ trợ đã công bố?

**Tiêu chí:** không biến một release contract có hai platforms thành “có một platform thì cũng publish” để qua gate.

## 17. Checklist phát hành image nhiều kiến trúc

| Nhóm | Câu hỏi review | Bằng chứng |
| --- | --- | --- |
| Supported platforms | Có danh sách target `OS/arch/variant` rõ? | Release contract/target hosts |
| Node inventory | Production có amd64/arm64, ARM32/Windows gì khác? | Docker/cluster node inventory |
| Runner mapping | Mỗi job build/test chạy trên runner đúng kiến trúc? | `runs-on` và `uname -m` |
| Builder identity | Buildx builder, driver, nodes và platforms có phù hợp? | `docker buildx ls/inspect --bootstrap` |
| Strategy | Native/QEMU/cross-compile đã chọn có chủ đích? | CI design record |
| Cross-compiler | `TARGETOS/TARGETARCH` được dùng đúng trong Dockerfile? | Dockerfile/config review |
| Build stage | `FROM --platform=$BUILDPLATFORM` có tạo binary đúng target? | Go/C toolchain logs, artifact inspection |
| Runtime stage | Final image có runtime loader/libs/shell/certs cần thiết? | Final image smoke/ABI checks |
| Source consistency | Các variants build từ cùng commit/lockfile/base policy? | CI run/commit/provenance |
| Base image | Base có biến thể cho mọi target? | Base OCI index/repository digests |
| Registry | Mọi CI runner và deployment node pull được? | Read-only pull tests/CA |
| Registry permissions | Push token có quyền tối thiểu và hạn sử dụng? | CI secret/registry ACL review |
| PR security | Untrusted code không chạy với protected push secrets? | Workflow triggers/permissions |
| Runner security | Self-hosted runners được cô lập và không expose Docker API? | Runner hardening review |
| Cache | Có scope theo arch, version Cache API phù hợp? | Cache key/BuildKit logs |
| Build test | Cả hai variants build thành công? | Per-platform CI job results |
| Native runtime | Có test trên native x86 và ARM runner? | `/platform`/app logs |
| Per-arch scan | SBOM/vulnerability scan áp cho cả variants? | Reports theo manifest digest |
| Push strategy | Các jobs có tránh push chung một final tag? | `push-by-digest` logs |
| Digest handoff | Hai source digests thuộc cùng run/commit? | Artifact metadata/provenance |
| Merge | Merge job chờ **đủ** per-platform jobs? | `needs`/gate |
| Index metadata | Index có đúng `linux/amd64`, `linux/arm64`? | `imagetools inspect --raw` |
| Index digest | Đã lưu final immutable digest? | `imagetools create --metadata-file` |
| Published runtime test | Hai native runners có pull/test **index digest**? | `verify-published` job logs |
| Attestations | SBOM/provenance/signature có đúng scope? | Artifacts/policy report |
| Promotion | Chỉ promotion sau tất cả tests/approval? | Release gate/audit |
| Tags | Version tags có tránh concurrency/overwrite? | Registry immutability/CI lock |
| Deployment | Deploy trỏ đúng **index digest**, không lấy local image ID? | Deployment manifest |
| Canary | Có kiểm thử thật trên từng node CPU type? | Scheduler/traffic results |
| Observability | Có metrics/log theo architecture? | Dashboard/alerts |
| Rollback | Có giữ index cũ và data/schema compatibility? | Registry retention/rollback test |
| Documentation | Có owner, source SHA, toolchain, digests và exceptions? | Release report |

### 17.1. Bảng chọn nhanh giải pháp theo nhu cầu

| Tình huống | Lựa chọn hợp lý để bắt đầu | Điều tuyệt đối cần xác minh |
| --- | --- | --- |
| PoC đơn giản, một laptop x86 | Buildx + QEMU + `--push` | Index có đủ variants; runtime test ARM còn hạn chế |
| Go stdlib cross-compile được | `BUILDPLATFORM` + `TARGETARCH` | Native ARM smoke dù compiler chạy trên x86 |
| C++/Python native extensions lớn | Native build runners/build nodes | ABI/wheels/shared libs và test trên target |
| CI có hai GitHub-hosted runner types | Matrix `ubuntu-24.04` và `ubuntu-24.04-arm` | Hai jobs publish by digest; merge + native verify |
| CI cần đơn giản hóa distributed build | Managed/reusable Docker builder workflow | Runner mapping, quyền registry, native tests |
| CI trên self-hosted private network | Native multi-node BuildKit builder | Docker daemon auth/TLS, secrets/caches, scheduling |
| Cluster mixed x86/ARM | Index digest deploy, per-arch canary | Mọi node type có variant chạy được |
| Một arch chưa được kiểm thử | Candidate/blocked release | Không promote như multiarch supported |

### 17.2. Bốn lệnh đọc quan trọng nhất

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
docker buildx imagetools inspect IMAGE_REF
docker buildx imagetools inspect --raw IMAGE_REF
~~~

Thêm `uname -m` trên từng runner và `docker pull --platform` trên từng native target để hoàn thành bức tranh. **IMAGE_REF** phải được thay bằng registry reference thực; các lệnh nhìn thông tin không thay cho test ứng dụng.

## 18. Ghi nhớ và tổng kết

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| `--platform linux/amd64,linux/arm64` tự đảm bảo binary đúng trên cả hai | **Sai** | Cần compiler/ABI/runtime verification |
| `uname -m` của CI runner luôn là kiến trúc của remote BuildKit worker | **Sai** | CLI runner và builder có thể khác máy |
| `BUILDPLATFORM` luôn bằng `TARGETPLATFORM` | **Sai** | Cross-compile/emu cho phép khác |
| QEMU hỗ trợ build arm64 nghĩa tests đã chạy trên ARM native | **Sai** | Emulation khác native execution |
| `FROM --platform=$BUILDPLATFORM` cần `TARGETOS/TARGETARCH` khi cross-compile Go | **Đúng** | Compiler mặc định build cho host nếu không set target |
| Hai jobs push cùng `:latest` sẽ tự kết hợp thành index | **Sai** | Có thể thành last-writer single-platform tag |
| Push by digest rồi merge index giúp tránh tag race | **Đúng** | Một job chịu trách nhiệm tạo final tag |
| Index digest giống manifest digest của amd64 | **Sai** | Index và từng child manifest là objects khác nhau |
| `docker image inspect .Id` là digest của multi-platform index | **Sai** | Thường là local config digest |
| Builder `docker-container` `--push` không tự load multiarch local | **Đúng** | Registry exporter và local image store khác nhau |
| Image index có arm64 đồng nghĩa arm64 startup đã pass | **Sai** | Metadata không chứng minh executable/runtime |
| `unknown/unknown` luôn là image architecture hỏng | **Sai** | Có thể là attestation manifests |
| `go test` trên x86 runner tự chứng minh ARM tests pass | **Sai** | Runtime test phải đúng target/mức kiểm chứng |
| Native arm runner vừa build vừa smoke-test giúp tăng độ tin cậy | **Đúng** | Dùng CPU/runtime target thật |
| Chỉ cần pass trước push, không cần pull lại artifact từ registry | **Sai** | Final digest/index cũng cần verify |
| Cache ghActions và registry push có cùng quyền ghi | **Sai** | Backend/cache service có policy riêng |
| SBOM và provenance tự đảm bảo image an toàn | **Sai** | Cần vulnerability analysis và runtime validation |
| Có thể promote `stable` khi ARM job fail nhưng x86 pass, dù contract cần cả hai | **Sai** | Phải block/đổi contract qua phê duyệt |
| Multiarch release dùng tag bất biến và deploy bằng index digest | **Đúng** | Giảm ambiguity, rollback rõ ràng |

**Kết luận:** để **phát hành image nhiều kiến trúc từ máy chạy phù hợp**, hãy bắt đầu bằng **ma trận OS/CPU mà sản phẩm cam kết hỗ trợ**. Sau đó chọn BuildKit/QEMU, native runners hoặc cross-compiler theo workload; buộc Dockerfile tạo binary đúng `TARGETOS/TARGETARCH`; chạy tests trên **native target** khi có yêu cầu; push manifests theo digest để không tranh chấp tag; tạo **một OCI image index**, kiểm tra các platform descriptors; pull và smoke-test **chính index digest đã publish** rồi mới promote/deploy. Đây là sự khác biệt giữa một build “có hai platform flags” và một release multiarch có thể audit, rollback và vận hành đáng tin cậy.

### Tài liệu tham khảo chính thức

- [Docker Build: Multi-platform builds — QEMU, native nodes và cross-compilation](https://docs.docker.com/build/building/multi-platform/)
- [Docker Build: Build variables, BUILDPLATFORM/TARGETOS/TARGETARCH](https://docs.docker.com/build/building/variables/)
- [Docker Build: Multi-platform image với GitHub Actions](https://docs.docker.com/build/ci/github-actions/multi-platform/)
- [Docker Build: Configure multi-node Buildx builders](https://docs.docker.com/build/ci/github-actions/configure-builder/)
- [Docker Build: Buildx build CLI và exporters](https://docs.docker.com/reference/cli/docker/buildx/build/)
- [Docker Build: Buildx inspect](https://docs.docker.com/reference/cli/docker/buildx/inspect/)
- [Docker Build: Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/)
- [Docker Build: Buildx imagetools create + metadata-file](https://docs.docker.com/reference/cli/docker/buildx/imagetools/create/)
- [Docker Build: docker-container driver](https://docs.docker.com/build/builders/drivers/docker-container/)
- [Docker Build: Cache management with GitHub Actions](https://docs.docker.com/build/ci/github-actions/cache/)
- [Docker Build: GitHub Actions cache backend/API](https://docs.docker.com/build/cache/backends/gha/)
- [Docker Build: Registry cache backend](https://docs.docker.com/build/cache/backends/registry/)
- [Docker Build: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker Build: Build attestations, SBOM và provenance](https://docs.docker.com/build/metadata/attestations/)
- [Docker Build: Source/date reproducibility](https://docs.docker.com/build/ci/github-actions/reproducible-builds/)
- [GitHub Docs: GitHub-hosted runner labels và ARM64](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
- [GitHub Docs: Workflow syntax — jobs, strategy.matrix và permissions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [Docker: docker/build-push-action](https://github.com/docker/build-push-action)
- [Docker: docker/setup-buildx-action](https://github.com/docker/setup-buildx-action)
- [Docker: docker/setup-qemu-action](https://github.com/docker/setup-qemu-action)
- [GitHub: actions/upload-artifact](https://github.com/actions/upload-artifact)
- [GitHub: actions/download-artifact](https://github.com/actions/download-artifact)
- [Go: Release history và supported versions](https://go.dev/doc/devel/release)








