# Gia cố image ứng dụng từ Dockerfile còn nhiều rủi ro

## Mục tiêu bài học và hợp đồng an toàn

Trong chương **Thực hành tổng hợp** của module **`DEVSECOPS_CONTAINER_SECURITY`**, người học kết nối toàn bộ chuỗi bảo mật container: thiết kế Dockerfile, quản lý build context và secrets, kiểm soát image/layers, hạn đặc quyền Linux, kiểm lỗ hổng và SBOM, xác minh digest/chữ ký, policy Kubernetes/Pod Security, giám sát runtime và xử lý sự cố. Bài học xoay quanh một yêu cầu thực tế: **nhận một Dockerfile ứng dụng có nhiều rủi ro, sửa thành quy trình build và chạy có thể kiểm chứng, nhưng không biến các bài test thành mối nguy cho hệ thống.**

**Sau khi hoàn thành, người học có thể:**

1. Đọc một Dockerfile cũ, phát hiện rủi ro theo từng instruction và liên hệ với threat model.
2. Chọn cách sửa phù hợp: base image đáng tin và pin digest; multi-stage; giảm build context; bỏ secret khỏi `ARG`/`ENV` và layers; tạo binary hoặc runtime đủ chức năng nhưng ít đặc quyền; chạy non-root với root filesystem chỉ đọc khi phù hợp.
3. Xây dựng một **ứng dụng HTTP Go chỉ sử dụng thư viện chuẩn**, một Dockerfile hardened nhiều giai đoạn và một `.dockerignore` giới hạn source files được đưa vào build.
4. Kiểm **tính đúng chức năng** cùng những thuộc tính image/runtime: không có token mẫu, không chạy root, không phụ thuộc shell trong final image, dùng exec-form ENTRYPOINT, hạn capability và tài nguyên khi chạy.
5. Phân biệt **build-time hardening** với **run-time hardening**, Kubernetes securityContext, Pod Security Admission (PSA) và admission verify chữ ký image.
6. Lập pipeline kiểm soát dependency/SBOM/vulnerabilities, provenance, OCI digest, signatures và rollout; hiểu điều một kết quả quét **không** chứng minh.
7. Tạo **bằng chứng kiểm thử có thể tái lập** với expected/observed, version/digest, scope, error class và trạng thái PASS/FAIL/INCONCLUSIVE.
8. Xử lý tình huống phát hiện image cũ chứa lỗ hổng hoặc credential bị lộ, có containment và recovery mà không mất evidence.

> **Ranh giới:** Dockerfile rủi ro bên dưới là **mẫu để phân tích, không chạy, không push và không deploy**. Các lệnh `docker build`/`docker run` chỉ dành cho **máy lab hoặc daemon đã được chủ sở hữu cho phép**, với source code công khai giả, không có secrets, không mount Docker socket, không `--privileged`, không mount host filesystem. Kubernetes examples chỉ dùng **metadata read** hoặc **`--dry-run=server` trên sandbox được duyệt**, không tạo privileged workload trên cluster chung. Trong lượt viết bài này **không có lab runtime hay quét image được thực thi**.

## 1. Bối cảnh: từ Dockerfile “build được” tới image đáng tin

### 1.1. Vì sao Dockerfile là một bề mặt tấn công?

Một Dockerfile quyết định **nguồn base image**, thứ tự copy mã và dependency, chương trình/lệnh chạy trong build, artifacts nào đi vào final image, người dùng mặc định và cách tiến trình khởi động. Nếu build context chứa `.env`, SSH private key hoặc tài liệu nội bộ rồi `COPY . .`, dữ liệu có thể bị đưa vào image/layers/cache hoặc logs. Nếu chạy bằng root, root trong container thường có nhiều khả năng hơn tiến trình non-root dù không tự đồng nghĩa root trên host. Nếu base tag mutable hoặc dependency resolution không kiểm soát, cùng Dockerfile có thể tạo artifacts khác nhau mà không biết thay đổi từ đâu.

Dockerfile chỉ là **một phần**. Docker daemon, builder, CI runner, registry credential, Kubernetes ServiceAccount, host kernel, network policy và image signer còn có quyền riêng. Vì vậy bài tập có **hai trục**: làm sạch artifact **và** chứng minh cấu hình thực thi phù hợp.

### 1.2. Bản đồ các hàng rào phòng vệ

```mermaid
flowchart LR
    SRC[Source code and review] --> CONTEXT[Build context and ignore rules]
    CONTEXT --> BUILDER[Trusted pinned builder + isolated CI]
    BUILDER --> TEST[Unit tests + dependency and secret checks]
    TEST --> IMAGE[Minimal non-root final image]
    IMAGE --> SBOM[SBOM + vulnerability findings]
    SBOM --> SIGN[Digest + signature + provenance]
    SIGN --> REG[OCI registry and release gate]
    REG --> ADM[Kubernetes admission + Pod Security]
    ADM --> RUN[Restricted runtime + telemetry]
    RUN --> IR[Findings + remediation + verified rebuild]
    IR --> SRC
```

### 1.3. Các khái niệm không được đồng nhất

| Khái niệm | Câu hỏi trả lời | Điều **không** đảm bảo |
| --- | --- | --- |
| `FROM` pin bằng digest | Chính xác content base nào được dùng? | Base không có CVE hoặc không bị độc |
| Multi-stage | Những artifacts nào được chuyển vào final stage? | Builder/source không compromised |
| `USER` non-root | UID/GID mặc định khi container start? | Không có privilege escalation qua Pod override/capabilities/host mount |
| `.dockerignore` | Files nào không nằm trong build context gửi đi? | Mọi secret đều đã bị xóa khỏi Git history/cache |
| `readOnlyRootFilesystem` | Writable layer của root filesystem có bị khóa khi chạy? | Tất cả volumes đều read-only hay filesystem không chứa secret |
| Vulnerability scanning | Scanner thấy các CVEs/package findings nào với DB tại thời điểm đó? | Không có lỗ hổng unknown hoặc exploitable behavior |
| SBOM | Những components có thể được inventory trong artifact? | SBOM tự chứng minh integrity/trust hoặc đầy đủ tuyệt đối |
| OCI digest | Manifest/index bytes nào được tham chiếu? | Ai phát hành hoặc build từ source nào |
| Signature/provenance | Ai ký subject digest và build từ nguồn/runner nào theo policy? | App không bị RCE ở runtime |
| PSA Restricted | PodSpec có đáp ứng những giới hạn Linux/Kubernetes liên quan? | Image đã ký hoặc workload không có lỗ hổng |
| eBPF/runtime telemetry | Một số hành vi process/file/network tại thời điểm chạy? | Mọi hành vi đều quan sát được hoặc tấn công đã được ngăn |

### 1.4. Điều kiện nghiệm thu tổng thể

Bài không được chấm “thành công” chỉ vì `docker build` trả exit code 0. Cần **bốn nhóm bằng chứng riêng**: (A) Dockerfile/build context và image config an toàn; (B) chức năng ứng dụng chạy ổn định trong runtime bị giới hạn; (C) scanner/SBOM/signature/provenance/admission đạt policy hiện hành; (D) một negative test bị từ chối **đúng nguyên nhân**, trong khi positive control được chấp nhận. Nếu một nhóm không chạy được do thiếu công cụ/registry/sandbox, ghi `INCONCLUSIVE` chứ không tự công bố PASS.

## 2. Dockerfile rủi ro — tài liệu đầu vào để phân tích, không chạy

### 2.1. Mẫu Dockerfile cố ý có lỗi

```dockerfile
# VULNERABLE EXAMPLE — KHÔNG BUILD, KHÔNG DEPLOY.
FROM golang:latest

WORKDIR /app
COPY . .

ARG EXTERNAL_BUILD_TOKEN=EXAMPLE_ONLY_NOT_A_SECRET
ENV EXTERNAL_BUILD_TOKEN=$EXTERNAL_BUILD_TOKEN
ENV APP_MODE=production

RUN go mod download
RUN go build -o /usr/local/bin/server .
RUN chmod -R 777 /app

EXPOSE 80
CMD ["sh", "-c", "cd /app && /usr/local/bin/server"]
```

`EXAMPLE_ONLY_NOT_A_SECRET` chỉ là marker, **không phải credential thật**. Không “sửa” ví dụ này bằng cách thay marker thành token production; `ARG`/`ENV` và image metadata/layers/build history không phải nơi thích hợp cho bí mật.

### 2.2. Phân tích rủi ro theo dòng

| Dòng/thiết kế | Nguy cơ chính | Kiểm soát đề xuất |
| --- | --- | --- |
| `FROM golang:latest` | Tag thay đổi; base gồm compiler/toolchain lớn trong final image | Chọn builder từ registry tin cậy, **pin digest được kiểm**, final stage tối giản |
| `COPY . .` | Đưa `.git`, `.env`, logs, SSH keys, test secrets vào context/image nếu có | `.dockerignore` kiểu allowlist + `COPY` explicit files |
| `ARG EXTERNAL_BUILD_TOKEN` | Build arg có thể lộ qua metadata, history, provenance/build logs | Không chuyển secrets qua build args; dùng BuildKit secret mounts nếu thực sự cần |
| `ENV EXTERNAL_BUILD_TOKEN` | Credential tồn tại trong final image config và environment | Không hardcode/inherit secrets trong image; runtime SecretStore/mount có ACL |
| `RUN go mod download` không pin dependencies | Dependency supply-chain và network resolution không được kiểm | Pin versions/checksums, `go.sum` với deps, trusted proxy/CI gate |
| `go build` trong final stage | Compiler, build dependencies và shell còn nằm trong runtime | Multi-stage, copy đúng binary final |
| `chmod -R 777` | Gán writable bởi mọi users cho source/config | File ownership/permissions tối thiểu; không cần write toàn app |
| Không `USER` | Container thường chạy UID root theo image defaults | `USER` numeric non-root, thêm Pod `runAsNonRoot` |
| `EXPOSE 80` | Port thấp có thể kéo theo nhu cầu privileges và đánh lạc hướng | Dùng unprivileged port `8080`, map loopback ở local lab |
| `CMD` dạng JSON/exec nhưng vẫn gọi `sh -c` | Shell là parent, signal/exit forwarding có thể sai | Gọi trực tiếp binary bằng `ENTRYPOINT ["/server"]` và graceful shutdown |
| Không giới hạn tài nguyên/runtime | CPU/memory/PIDs/caps/mounts không bị giới hạn bởi Dockerfile | Container run/Kubernetes securityContext/resources/PSA |
| Chỉ build không test | Một image “succeeded” vẫn có lỗi chức năng, lỗ hổng, secrets | Unit/integration/security tests và evidence |

### 2.3. Tại sao xóa một file trong `RUN` sau `COPY` không chữa được?

Layered image lưu những khác biệt filesystem qua từng stage/layer. Nếu `COPY . .` đã đưa một file nhạy cảm vào một layer và `RUN rm ...` ở layer sau, các bytes có thể **còn trong layer cũ của image hoặc build cache**. Việc image runtime không nhìn thấy file sau xóa **không chứng minh dữ liệu chưa từng được xuất bản**. Cách đúng là **đừng đưa file vào build context/stage ngay từ đầu**, kết hợp `.dockerignore`, explicit `COPY`, secret scanning, build-cache isolation/retention và nếu lỡ lộ thì **revoke/rotate ở backend**. BuildKit secret mount chỉ an toàn khi build steps không in/copy secret vào output/log.

### 2.4. Tag `latest` là vấn đề truy xuất nguồn, không phải tự động độc hại

`:latest` không có cam kết về version/time; nội dung có thể đổi. Pin digest giúp biết **chính xác base content** tại build, nhưng nếu giữ digest cũ quá lâu sẽ giữ CVE. Quản trị đúng là **pin + review các digest updates định kỳ + scan + provenance**, không phải “pin một lần rồi không nâng cấp”.

## 3. Threat model của bài thực hành

### 3.1. Tài sản cần bảo vệ

- Source code, Git history, dependency manifests/checksums và test data.
- Build runner, Docker/BuildKit daemon, build cache, registry publisher identity.
- Secrets tại build/runtime: CI tokens, registry PAT, DB password, signing keys, cloud workload identity.
- Image manifest/digest, SBOM, provenance, signatures và artifact storage.
- Linux worker nodes, Kubernetes Pod/ServiceAccount/RBAC, host filesystem và container runtime sockets.
- Application availability, request integrity, user data và incident evidence.

### 3.2. Đường vào và quyền tấn công giả định

Một attacker hoặc lỗi vận hành có thể kiểm soát pull request độc hại, thay `go.mod`/`Dockerfile`, đưa file `.env` vào repo, chiếm CI token, push mutable tag, lợi dụng CVE của package/binary, hoặc đạt RCE trong app sau khi deploy. Các đích có thể là **lấy secrets, sửa image, thực thi process ngoài dự kiến, đi vào node hoặc phá dịch vụ**. Từng giả thuyết cần control tương ứng; multi-stage không tự chặn CI runner bị compromise và non-root không tự giảm quyền cloud IAM.

### 3.3. Các trust boundaries

```mermaid
flowchart TD
    DEV[Developer and source repo] -->|PR review| CI[Trusted isolated CI builder]
    CI -->|Verified digest, SBOM, signed provenance| OCI[Trusted OCI registry]
    OCI -->|Pull/verify| K8S[Kubernetes admission and kubelet]
    K8S -->|Runtime securityContext| NODE[Linux node and container process]
    CI -->|Short lived issuer identity| REG[Registry and signer]
    NODE -->|Scoped runtime identity| DB[Backend API/DB]
    NODE -->|Telemetry| SOC[Monitoring and IR]
```

Mỗi mũi tên có **người giữ quyền khác nhau**. Không sử dụng Docker socket mount trong application container để “tiện build”; socket daemon rootful là API quản lý high-authority. Không cấp CI builder signing key vào các untrusted PR jobs. Không để app Pod có quyền ClusterRole rộng chỉ vì image đã được ký.

### 3.4. Ưu tiên rủi ro theo mức độ

| Threat hypothesis | Impact | Nhóm biện pháp | Negative test an toàn |
| --- | --- | --- | --- |
| Credential lọt vào image | Confidentiality/privilege abuse | Build context hygiene, secrets mount, secret scan | Static scan tìm marker giả, không dùng credential thật |
| Publisher sửa tag sang artifact khác | Integrity | Pin digest, trusted signature/provenance | Offline manifest mismatch fixture, sandbox admission deny |
| Container khởi động root | Privilege escalation risk | Image `USER`, Pod non-root, drop caps | Inspect user config; sandbox negative policy fixture |
| Filesystem bị ghi sửa | Integrity/persistence | Rootfs read-only, minimal writable volumes | Lab local start với `--read-only`; không đụng host paths |
| Application RCE gọi shell/tools | Process misuse | Scratch/minimal image, seccomp, non-root, detection | Kiểm không có shell bằng image metadata/approved container file inspection |
| CVE trong runtime components | Exploitability | Multi-stage, minimal final, scanner + patching | SBOM/CVE compare theo DB snapshot |
| Compromised CI builder | Supply-chain | Isolated builder, source review, signing/provenance | Verify provenance issuer/builder identity |
| Pod privileged/hostPath được cấp | Host compromise risk | PSA Restricted/admission, workload review | `--dry-run=server` sandbox, không tạo unsafe Pod thật |
| Runtime binary khác digest đã duyệt | Untrusted execution | OCI digest, imageID reconciliation | Compare registry/platform manifest vs Pod imageID |
| Registry/CI logs leak secrets | Credential reuse | Scope/rbac/retention/redaction | Mock detection/incident tabletop, không lộ secret thật |

### 3.5. “Đạt” nghĩa là gì?

Hãy viết **security requirements có thể test được**, ví dụ: `REQ-01` final image `Config.User` khác root; `REQ-02` final stage không chứa compiler; `REQ-03` không chứa build-time token; `REQ-04` executable chạy trên port cao dưới read-only rootfs; `REQ-05` source image digest được pin; `REQ-06` signed subject digest được admission accept, unsigned test digest denied; `REQ-07` Pod privileged/hostPath bị PSA deny; `REQ-08` mỗi finding có evidence và owner. Các yêu cầu nào chưa kiểm được do thiếu môi trường thì vẫn là **INCONCLUSIVE**, không xóa khỏi rubric.

## 4. Lab 0 — chuẩn bị một project nhỏ, sạch và có thể tái tạo

### 4.1. Những file người học tạo trên máy sandbox của mình

Bài tập sử dụng **một HTTP service tối giản bằng Go, không có thư viện bên thứ ba**. Người học có thể tạo trong thư mục lab được phép:

```text
secure-image-lab/
├── go.mod
├── main.go
├── main_test.go
├── Dockerfile.secure
└── .dockerignore
```

Các khối mã ở phần sau là **nội dung minh họa để người học tạo những file trên**. Worker chỉ ghi tài liệu Markdown được giao; **không tạo project, không sửa repo khác, không chạy Docker/Kubernetes**. Nếu không có sandbox và quyền dùng Docker daemon, người học vẫn hoàn thành phần phân tích, static checks và tabletop.

### 4.2. `go.mod` — module chỉ dùng thư viện chuẩn

```go
module example.invalid/secure-image-lab

go 1.24
```

`go 1.24` xác định ngôn ngữ/toolchain **tối thiểu**, **không phải tuyên bố phiên bản Go 1.24 vẫn còn được hỗ trợ bảo mật ở thời điểm bạn thực hành**. Builder phải được chọn từ một **Go minor version còn được vendor hỗ trợ** và pin digest theo tổ chức. Không tự downgrade compiler chỉ để khớp module directive.

### 4.3. `main.go` — HTTP liveness không phụ thuộc database/secret

```go
package main

import (
    "context"
    "errors"
    "log"
    "net/http"
    "os"
    "os/signal"
    "syscall"
    "time"
)

func routes() http.Handler {
    mux := http.NewServeMux()
    mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write([]byte("ok\n"))
    })
    mux.HandleFunc("GET /{$}", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write([]byte("secure-image-lab\n"))
    })
    return mux
}

func main() {
    ctx, stop := signal.NotifyContext(
        context.Background(), os.Interrupt, syscall.SIGTERM,
    )
    defer stop()

    srv := &http.Server{
        Addr:              ":8080",
        Handler:           routes(),
        ReadHeaderTimeout: 5 * time.Second,
    }
    serveError := make(chan error, 1)
    go func() { serveError <- srv.ListenAndServe() }()

    select {
    case <-ctx.Done():
        // Continue with graceful shutdown.
    case err := <-serveError:
        if err != nil && !errors.Is(err, http.ErrServerClosed) {
            log.Fatalf("HTTP server failed: %v", err)
        }
        return
    }
    timeoutCtx, cancel := context.WithTimeout(
        context.Background(), 5*time.Second,
    )
    defer cancel()
    if err := srv.Shutdown(timeoutCtx); err != nil {
        log.Printf("HTTP server shutdown: %v", err)
    }
}
```

**Giải thích lựa chọn:**

- `:8080` là port không cần bind privileged port trong cấu hình Linux phổ biến; dù vẫn phải kiểm network policies/UID/capabilities.
- App không ghi file, không cần `/tmp`, không cần shell hoặc package manager trong image cuối.
- Không có secret/environment input, nên việc kiểm “không lộ token” có thể dùng synthetic markers an toàn.
- `signal.NotifyContext` xử lý SIGTERM/SIGINT, `Shutdown` cho requests đang xử lý thời gian thoát giới hạn. Đây là một phần của thiết kế PID 1; Kubernetes vẫn cần `terminationGracePeriodSeconds` phù hợp.
- HTTP handler không có chức năng thực sự xử lý hóa đơn; nó là fixture **để kiểm hardening** và không chứa customer data.
- `ReadHeaderTimeout` giảm một số rủi ro slow-header; production vẫn cần reverse proxy, connection/request limits, TLS, structured logs, authentication, rate limits và input validation theo ứng dụng.

### 4.4. `main_test.go` — positive và negative tests

```go
package main

import (
    "net/http"
    "net/http/httptest"
    "testing"
)

func TestHealthz(t *testing.T) {
    req := httptest.NewRequest(http.MethodGet, "/healthz", nil)
    rec := httptest.NewRecorder()
    routes().ServeHTTP(rec, req)
    if rec.Code != http.StatusOK {
        t.Fatalf("GET /healthz: got %d, want 200", rec.Code)
    }
    if rec.Body.String() != "ok\n" {
        t.Fatalf("GET /healthz body: got %q", rec.Body.String())
    }
}

func TestUnknownRouteReturns404(t *testing.T) {
    req := httptest.NewRequest(http.MethodGet, "/not-found", nil)
    rec := httptest.NewRecorder()
    routes().ServeHTTP(rec, req)
    if rec.Code != http.StatusNotFound {
        t.Fatalf("unknown route: got %d, want 404", rec.Code)
    }
}

func TestNonGetHealthzIsRejected(t *testing.T) {
    req := httptest.NewRequest(http.MethodPost, "/healthz", nil)
    rec := httptest.NewRecorder()
    routes().ServeHTTP(rec, req)
    if rec.Code != http.StatusMethodNotAllowed {
        t.Fatalf("POST /healthz: got %d, want 405", rec.Code)
    }
}
```

`net/http/httptest` không cần mở cổng Internet. Trong Go 1.22+ `ServeMux` hỗ trợ patterns kèm HTTP method; directive `go 1.24` bảo đảm version ngôn ngữ mới hơn. **Expected:** 3 unit tests PASS khi code được tạo chính xác; bài này không khẳng định chúng đã chạy.

### 4.5. Local unit test — chỉ khi máy lab có Go phù hợp

```bash
# Chỉ trên source fixture sạch trong thư mục sandbox.
go version
go test ./...
go vet ./...
```

Nếu môi trường không có Go, kết quả là `NOT_RUN`; không chạy installer từ Internet bằng `curl | sh`. Nếu Go version quá cũ, dùng approved builder ở các phần sau hoặc cập nhật môi trường theo quy trình được phép; không dùng compiler tùy tiện không kiểm nguồn.

### 4.6. Test là nền, không phải bằng chứng image được ký

Unit tests xác nhận routes/HTTP status, nhưng không chứng minh `Dockerfile.secure` đã pin base digest, image không có secrets hoặc Kubernetes policy đã deny `privileged`. Các kiểm này ở các phần riêng; phải giữ **test IDs độc lập** để một bước PASS không che bước FAIL.

## 5. Lab 1 — giảm build context bằng `.dockerignore` và explicit `COPY`

### 5.1. Một ví dụ allowlist thực tế

Trong project **chỉ có năm file ở Lab 0**, `.dockerignore` có thể dùng kiểu *deny-all rồi allow files cần thiết*:

```dockerignore
# Only files needed by the training build enter the context.
**
!go.mod
!main.go
!main_test.go
!Dockerfile.secure
!.dockerignore
```

Docker hỗ trợ `.dockerignore` syntax/patterns và `!` exceptions; **order matters**. Với project phức tạp, exception cho thư mục lồng nhau cần được kiểm theo path matching của Docker builder/version; không copy ignore patterns mù quáng. Nếu cần `go.sum`, `vendor/` hoặc config build, phải **thêm đúng file vào allowlist** và review nội dung. Bài này cố ý không dùng dependency ngoài standard library nên không có `go.sum`.

### 5.2. Tại sao vẫn cần `COPY` chỉ định file?

Một `.dockerignore` có thể bị sửa nhầm hoặc bị builder/toolchain hiểu khác trong các trường hợp phức tạp. `COPY go.mod main.go main_test.go ./` trong Dockerfile là lớp bổ sung: chỉ đưa những files này vào builder image, **không cần gửi entire source root vào final stage**. Kết hợp ignore policy + explicit COPY để giảm khả năng secret vô tình vào layer.

### 5.3. Negative fixture về build context

Giả sử thư mục lab có một file `.env` chứa chuỗi marker `TRAINING_FAKE_TOKEN_DO_NOT_USE`. **Không tạo hoặc dùng token thật.** Test static mong đợi `.env` không được đưa vào build context; tuy nhiên **không dựa duy nhất vào “file không thấy bằng ls trong final image”** vì build cache/layer history có thể khác. Nếu phát hiện marker trong artifact, phải làm sạch context, build lại, không coi việc `RUN rm .env` ở stage sau là giải pháp.

### 5.4. Khi không được phép thực thi Docker

Người học vẫn có thể review `.dockerignore`, line-by-line `COPY`, giả lập những paths match allowlist và ghi `STATIC_REVIEW_ONLY`. Không cần chạy `docker save`/`docker history` lên images không rõ nguồn chỉ để thỏa rubric; các thao tác deep inspect cần môi trường được phê duyệt và có thể chứa thông tin nhạy cảm.

### 5.5. Phân biệt file của người học và artifact được lưu

Trong lab thực tế, tạo `main.go`, `main_test.go`, `go.mod`, `Dockerfile.secure` và `.dockerignore` **chỉ trên máy của người học**. Artifact được gửi lên course platform nên gồm **báo cáo redacted, Dockerfile, test outputs và digest**; không gửi build cache, registry PAT, private key hoặc file `.env` giả vào shared repo nếu có chính sách cấm.

## 6. Lab 2 — Dockerfile hardened theo multi-stage và final `scratch`

### 6.1. Dockerfile hoàn chỉnh sau khi chọn builder digest tin cậy

```dockerfile
# syntax=docker/dockerfile:1

# Required build arg: reviewed Go builder reference pinned by OCI digest.
# Example FORMAT only:
# docker.io/library/golang:<approved-version>-alpine@sha256:<verified-digest>
ARG BUILDER_REF

FROM ${BUILDER_REF} AS builder
WORKDIR /src

# Build-time only, not inherited into the scratch runtime stage.
ENV CGO_ENABLED=0 GOOS=linux GOTOOLCHAIN=local GOPROXY=off

# Explicitly copy only the reviewed training source files.
COPY go.mod main.go main_test.go ./

# The standard-library-only demo needs no external dependency access.
RUN --network=none go test ./...
RUN --network=none go build -trimpath -buildvcs=false \
    -ldflags="-s -w" -o /out/server .

# Runtime is empty except the statically linked server binary.
FROM scratch AS runtime
COPY --from=builder --chown=65532:65532 /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

**Quan trọng:** Dockerfile này **fail khi chưa cấp `BUILDER_REF`**, và đó là chủ đích. Không sử dụng `:latest` hoặc một digest bịa ra để “cho build chạy được”. Người học cần platform cung cấp **một Go builder được phép, thuộc version còn hỗ trợ, với OCI digest được xác minh bằng trusted registry/index**. `go 1.24` trong `go.mod` chỉ là minimum compiler requirement. Cú pháp `RUN --network=none` yêu cầu builder/BuildKit Dockerfile frontend phù hợp.

### 6.2. Vì sao final `scratch` thích hợp cho **ví dụ này**?

Ứng dụng có một Go binary **`CGO_ENABLED=0`**, chỉ phục vụ HTTP, không cần `sh`, package manager, system passwd database, dynamic shared libraries, timezone files hoặc trusted CA bundle cho outbound TLS. `scratch` bắt đầu từ filesystem rỗng, giúp tránh chuyển compiler/libraries của builder vào image cuối. Trong một app production cần TLS client, DNS resolver khác, timezone, locales, nsswitch, CA certificates, shell-based diagnostics hoặc writable cache, phải **thêm đúng artifacts tối thiểu hoặc chọn distroless/minimal trusted runtime**; không copy nguyên builder filesystem chỉ vì thiếu một thư viện.

### 6.3. Ý nghĩa của `COPY --chown` và `USER`

`COPY --from=builder --chown=65532:65532` chuyển **duy nhất binary** từ builder stage, gán owner/group numeric không cần `/etc/passwd`. `USER 65532:65532` đặt UID/GID mặc định không-root trong image config. Tuy nhiên Docker/Kubernetes có thể **override user** theo runtime configuration; phải kiểm cả PodSpec `runAsNonRoot`, `runAsUser` và actual runtime identity. Numeric non-root UID không tự ngăn attacker khai thác kernel; cần drop capabilities, no-new-privileges, seccomp và Pod Security.

### 6.4. Exec form, signals và PID 1

`ENTRYPOINT ["/server"]` không chạy qua `sh -c`. Binary trở thành process chính, nhận SIGTERM và graceful shutdown với timeout. Điều đó giúp Kubernetes rollout/drain an toàn hơn kiểu shell không forward signals. Kiểm **negative**: không cần `/bin/sh` trong final image; **không** giải quyết vấn đề bằng cách thêm BusyBox shell chỉ để tiện `kubectl exec`. Debug nên dùng logs/telemetry hoặc approved ephemeral debug flow với security policies.

### 6.5. Reproducibility vẫn có giới hạn

Pin builder digest, khóa source files, không download dependencies từ Internet trong build và dùng `-trimpath -buildvcs=false` làm build dễ kiểm/giảm thông tin môi trường. Nhưng **không tự bảo đảm bit-for-bit reproducibility** trên mọi OS/arch/Go compiler/flags hoặc filesystem/metadata layers. Phải ghi platform, builder digest, source revision, command/version, output artifact digest và build provenance; nếu cần reproducible build assurance mạnh, chạy independent rebuild trong trusted isolated environment và so binary/image digest theo chuẩn tương ứng.

### 6.6. Không dùng `scratch` như khẩu hiệu phải áp dụng mọi nơi

Nếu production app chạy Python/Java/Node cần runtime interpreter/dynamic libraries, `scratch` thường không phải lựa chọn trực tiếp. Khi đó dùng multi-stage, **minimal pinned runtime image** (distroless/slim được chấp thuận), non-root, allowlisted system packages, CA certs và healthchecks phù hợp. Nội dung học là **giảm bề mặt không cần thiết một cách có kiểm chứng**, không ép mọi ngôn ngữ về một Dockerfile copy binary.

### 6.7. Vì sao ví dụ không cần `HEALTHCHECK` ở Dockerfile?

Image `scratch` không có `curl`/`wget`/shell để chạy một probe command truyền thống. Với Kubernetes, `httpGet` readiness/liveness probe sẽ gọi endpoint từ kubelet và không cần utility bên trong image. Docker không tự hiểu Kubernetes probes; khi chạy `docker run` local, dùng `curl` **từ host sandbox** để kiểm. Có thể thêm healthcheck bằng binary tự chứa nếu thật sự cần Docker health status, nhưng điều đó phải được thiết kế và test riêng; không thêm shell chỉ để đạt green health state.

### 6.8. Tại sao `GOPROXY=off` chỉ phù hợp với demo?

Demo không có external Go modules nên build có thể chạy offline sau khi đã pull trusted builder. Một ứng dụng thật có dependencies cần xác minh `go.mod/go.sum`, module proxy/checksum verification và cache; đặt `GOPROXY=off` khi chưa vendor/provision dependencies sẽ làm build fail. Đây là **failure cần sửa trong dependency workflow**, không phải lý do tắt checksum verification hoặc kéo source qua `curl | sh`. Tránh coi “không có dependencies” là mặc định của mọi Go service.

## 7. BuildKit, cache và secrets: tách source khỏi danh tính publisher

### 7.1. Tại sao `ARG` và `ENV` không nên chứa secrets?

Docker build args có thể xuất hiện trong build metadata, cache/history hoặc provenance tùy build driver/mode; `ENV` được giữ lại trong image configuration và environment của container ở stage tương ứng. Truyền `--build-arg TOKEN=...` không phải phương thức quản lý secret. Ngay cả khi xóa `ENV` ở runtime stage, builder logs/layer/CI traces vẫn có thể đã lộ. **Không in credentials thật để “xác nhận có bị leak không”**; kiểm với marker giả, inventory CI variables và artifact history bởi security owner.

### 7.2. BuildKit `--mount=type=secret` có ý nghĩa gì?

Khi một build step thật sự cần xác thực tới private module repository, BuildKit có thể gắn **secret tạm thời cho một `RUN` step**, không dùng `ARG`/`ENV` làm nguồn credential. Nhưng điều đó **không tự ngăn** chương trình build ghi secret vào file output/layers, in token vào logs hoặc đẩy vào build cache. Thiết kế bước build phải review paths, logs, proxy/client settings và output.

Pseudocode sau **không dùng trong lab Go stdlib, không phải command chạy được**:

```dockerfile
# PSEUDOCODE: for a DIFFERENT app that genuinely needs private dependencies.
# Requires BuildKit and an approved secret provider; do not copy to demo.
RUN --mount=type=secret,id=repo_config,required=true \
    trusted_dependency_manager \
      --config /run/secrets/repo_config \
      --download-only --output /tmp/verified-dependencies
```

Tên `trusted_dependency_manager` là placeholder. Trong production, lệnh thật phải **verify checksums/signatures**, tránh xuất credentials ra file/cache và loại artifacts tạm không cần thiết khỏi final stage. Docker CLI hỗ trợ `--secret id=repo_config,src=...` khi BuildKit builder phù hợp, nhưng **không cần truyền bất kỳ secret nào** cho bài này.

### 7.3. `--mount=type=ssh` và Git private

BuildKit SSH forwarding có thể cho build step dùng SSH agent/keys mà không copy raw private key vào image, nhưng nó vẫn trao **khả năng xác thực** cho process của step. Chỉ dùng khi source/build step được tin cậy, host key được kiểm, network/repo scope hẹp và CI branch untrusted không được tiếp cận signer/publisher secrets. Không mount `~/.ssh` nguyên thư mục vào build context hoặc runtime container.

### 7.4. Build cache có phải là nơi lưu secret an toàn không?

Không. Build caches/layers có thể được export, share giữa jobs hoặc giữ bởi remote builder. Quản trị builder credentials, cache isolation, retention và provenance; không cache output chứa raw secrets. Khi nghi credential đã bị copy vào image/layer, ưu tiên **revoke/rotate ở issuer** và rebuild từ trusted context, không chỉ `docker builder prune` rồi tuyên bố đã khắc phục. Prune cache có thể xóa forensic evidence; làm dưới IR policy nếu là sự cố thật.

### 7.5. Không build untrusted PR cùng signing credentials

Một Dockerfile trong PR có thể chứa `RUN` thực thi chương trình tùy ý trong builder context. **Không cho untrusted PR jobs có quyền registry push, KMS signing identity, cloud admin hoặc Kubernetes deploy**. Dùng sandbox builder/ephemeral workers, readonly source checkouts, limited network, isolated cache, separate credential lane và manual approvals. Pin builder digest không thay đổi thực tế rằng `RUN` trong Dockerfile vẫn chạy code của repo.

### 7.6. Khi phải thêm third-party Go dependencies

Với app thật, `go.mod` và `go.sum` phải được commit/review; dùng dependency policies, checksum DB/proxy tin cậy và kiểm toolchain version. `go.sum` không tự chứng minh maintainer đáng tin, chỉ hỗ trợ integrity/reproducibility của module resolution. Có thể vendor dependencies, nhưng vendor directory tăng build context và phải được scan. Mỗi lần cập nhật base/deps phải **rebuild, scan, kiểm chức năng và ký artifact mới**.

## 8. Lab 3 — local build và inspect final image có giới hạn

### 8.1. Preconditions

Chỉ chạy trên **máy Linux/WSL2 lab hoặc Docker Desktop daemon được chủ sở hữu cho phép**, không dùng production Docker host, không mount Docker socket vào app Pod và không copy credentials. Cần Docker Engine/BuildKit phù hợp, mạng chỉ để kéo **builder image đã được review**, Go source hợp lệ, và disk/CPU đủ cho build. Không tải image từ tag “latest” hoặc registry lạ chỉ để cho test chạy.

### 8.2. Xác minh builder trước khi build

Platform/trainer cung cấp một reference dạng `docker.io/library/golang:<approved-supported-version>-alpine@sha256:<verified-manifest-or-index-digest>` đã có digest được xác minh. Có thể dùng `docker buildx imagetools inspect` để xem OCI manifest/index ở registry được duyệt, nhưng cần **đối chiếu với release/allowlist của security team**; kết quả CLI một mình không chứng minh signer/provenance. Không tự bịa digest cho lệnh dưới.

### 8.3. Lệnh build — biến cần do người học điền đúng

```bash
# BASH trên máy lab được phép. Thay toàn bộ placeholder bằng builder
# ref đã được security/platform xác minh. KHÔNG dùng credential thật.
BUILDER_REF='docker.io/library/golang:<approved-version>-alpine@sha256:<verified-digest>'

# Dockerfile.secure cố ý không có default mutable FROM.
docker build --pull --file Dockerfile.secure \
  --build-arg BUILDER_REF="$BUILDER_REF" \
  --tag secure-image-lab:local .
```

**Expected:** builder image được fetch/verify theo ref đã duyệt, `go test ./...` và `go build` trong stage builder thành công, final image chỉ copy binary. **Nếu placeholder chưa được thay, build phải FAIL** và báo `NOT_RUN/PRECONDITION_FAILED`. Không “fix” bằng `golang:latest` để thỏa rubric, vì điều đó bỏ requirement pinning.

### 8.4. Inspect đúng thuộc tính mà không dump secrets

```bash
# Chỉ trên image lab tự tạo, không trên image production có env nhạy cảm.
docker image inspect --format '{{.Config.User}}' secure-image-lab:local
docker image inspect --format '{{json .Config.Entrypoint}}' secure-image-lab:local
docker image inspect --format '{{json .Config.Cmd}}' secure-image-lab:local
docker image inspect --format '{{json .Config.ExposedPorts}}' secure-image-lab:local
docker image inspect --format '{{.Id}}' secure-image-lab:local
```

**Expected:** `Config.User` là `65532:65532`, `Entrypoint` chứa `/server`, `ExposedPorts` có `8080/tcp`, và local image ID không rỗng. `Cmd` có thể là `null`/empty theo final stage. Không xem `Config.Env` trên image không thuộc scope vì có thể tiết lộ dữ liệu nhạy cảm; với demo, có thể audit theo approved automated secret-scanner.

### 8.5. Kiểm kích thước và layers không phải tiêu chí duy nhất

```bash
docker image ls secure-image-lab:local
docker image history --no-trunc secure-image-lab:local
```

Chỉ chạy `history` với **lab image không có secrets**, không paste toàn bộ output của images nhạy cảm lên ticket. `scratch` không có OS package manager nhưng final binary vẫn có code và Go standard library cần quét theo scanner hỗ trợ. Một image ít MB không tự bảo đảm an toàn; một image lớn hơn một chút do CA certificates hoặc TLS libs cần thiết có thể đúng hơn với threat model.

### 8.6. Kiểm source cuối bằng build stages, không tin mỗi số layers

Một multi-stage Dockerfile có thể vô tình `COPY --from=builder / ./` và kéo cả compiler/tokens sang final. Vì vậy inspect **Dockerfile graph**, `COPY --from` paths và build provenance. Với ví dụ này, chỉ có `COPY --from=builder ... /out/server /server`. Nếu build process ghi secrets **vào chính binary** (embedded constants) thì scratch vẫn có thể leak; cần static/secret scanning và source review.

### 8.7. Khi kiểm build fail

| Lỗi | Nguyên nhân có thể | Hành động đúng |
| --- | --- | --- |
| Invalid reference format ở `FROM` | Chưa điền đúng approved digest | Ghi PRECONDITION_FAILED; xin exact verified ref |
| Go toolchain too old | Builder version không đạt `go.mod` | Chọn bản supported, cập nhật digest bằng review |
| `RUN --network=none` unsupported | Builder/BuildKit không tương thích | Ghi ENVIRONMENT_UNSUPPORTED; nâng trusted builder được duyệt |
| `go test` fail | Source/route/test regression | Sửa code và re-run tests, không bỏ unit tests |
| Build cần tải modules | App bị thêm external dependency | Thiết kế checksum/proxy/vendoring, không tự bật network không kiểm soát |
| Stage copy không thấy `/out/server` | Build output path sai | Sửa build command, kiểm stage paths |
| Docker daemon permission denied | Không được quyền dùng daemon | Dừng, ghi NOT_AUTHORIZED; không xin mount socket/privileged tùy tiện |
| Disk/cache full | Lab resource pressure | Dừng, xử lý theo owner và retention policy |

## 9. Lab 4 — chạy image trong sandbox non-root, read-only và không đặc quyền

### 9.1. Không sử dụng image rủi ro ở phần 2

Phần runtime **chỉ áp dụng cho `secure-image-lab:local` đã build được bằng Dockerfile hardened từ source lab tự tạo**. Không chạy `golang:latest` Dockerfile rủi ro, image chưa rõ provenance hoặc một image có secret thật. Chỉ dùng Docker daemon riêng/được phép, không production host.

### 9.2. Chạy với giới hạn rõ ràng

Lệnh dưới dùng **Bash/WSL Linux**; PowerShell có syntax khác. Container chỉ mở inbound qua loopback của host, resource limits nhỏ, không volume mounts, không cấp thêm capabilities/privileged, rootfs read-only:

```bash
# Chạy sau khi local build hợp lệ trên Docker daemon lab đã duyệt.
CID=$(docker run -d --rm \
  --read-only \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --pids-limit=64 \
  --memory=128m \
  --cpus=0.5 \
  -p 127.0.0.1:18080:8080 \
  secure-image-lab:local)

# Dọn container lab khi shell script thoát.
trap 'docker rm -f "$CID" >/dev/null 2>&1 || true' EXIT
```

**Không thêm:** `--privileged`, `--pid=host`, `--network=host`, `-v /:/host`, `-v /var/run/docker.sock:...`, `--cap-add=SYS_ADMIN`. Những tùy chọn này làm mở rộng quyền host/kernel và không cần thiết cho HTTP demo. Local daemon của Docker Desktop/WSL2 có architecture riêng; kiểm effective runtime controls theo engine/version.

### 9.3. Kiểm positive: HTTP service vẫn đáp ứng

```bash
# Trên HOST lab, không cần shell/curl trong image scratch.
ready=0
for attempt in 1 2 3 4 5; do
  if curl --fail --silent --show-error --max-time 2 \
      http://127.0.0.1:18080/healthz; then
    ready=1
    break
  fi
  sleep 1
done
test "$ready" -eq 1

curl --fail --silent --show-error --max-time 5 \
  http://127.0.0.1:18080/
```

**Expected:** `/healthz` trả `ok` và HTTP 200, `/` trả `secure-image-lab`. Nếu port `18080` đang bị chiếm, Docker daemon không hỗ trợ resource flags hoặc app crash, ghi `ENVIRONMENT_FAILED`/`INCONCLUSIVE` theo evidence; đừng nới quyền bằng `--privileged` để “sửa” lỗi.

### 9.4. Kiểm negative: endpoint không có sẽ bị từ chối

```bash
# Trên HOST. Expected HTTP 404 (đo response code), không cần credentials.
curl -sS -o /dev/null -w '%{http_code}\n' --max-time 5 \
  http://127.0.0.1:18080/not-found
```

**Expected:** `404`, tương thích `main_test.go`. Nếu trả `200`, kiểm `ServeMux` patterns và source revision (mẫu dùng `GET /{$}` để match **chỉ path gốc**); không coi image “đã harden” khi functional tests fail.

### 9.5. Inspect effective runtime flags

```bash
docker container inspect \
  --format '{{.HostConfig.ReadonlyRootfs}}' "$CID"
docker container inspect \
  --format '{{.HostConfig.Privileged}}' "$CID"
docker container inspect \
  --format '{{json .HostConfig.CapDrop}}' "$CID"
docker container inspect \
  --format '{{json .HostConfig.SecurityOpt}}' "$CID"
docker container inspect \
  --format '{{.State.Running}}' "$CID"
docker top "$CID"
```

**Expected:** `ReadonlyRootfs=true`, `Privileged=false`, `CapDrop` chứa `ALL`, security option gồm `no-new-privileges`, `State.Running=true` khi service hoạt động. `docker top` chỉ để xác nhận process trong local lab; kết quả có thể khác theo host và không thay kiểm process identity theo UID/GID. **Rootless Docker daemon** là kiểm soát bổ sung ở phía daemon, khác với image `USER` non-root và container capability restriction.

### 9.6. Negative: kiểm image không có shell

Chỉ trên image final **scratch do lab tự build**, có thể thử chạy `/bin/sh` ở một container ngắn sống với `--network=none` và không volumes:

```bash
# Negative availability test ONLY; expected shell executable absent.
docker run --rm --network none --read-only --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --entrypoint /bin/sh secure-image-lab:local -c 'id'
```

**Expected:** runtime trả non-zero và lý do cụ thể như `/bin/sh: no such file or directory`. Chỉ xem **non-zero exit** chưa đủ: image pull failure, OCI runtime error hoặc Daemon down cũng trả lỗi; phải kiểm diagnostic. Thiếu shell làm giảm tiện ích bị lạm dụng, **không chứng minh không thể thực thi mã độc**: attacker vẫn có thể khai thác process/kernel hoặc gọi syscalls.

### 9.7. Graceful stop và cleanup

```bash
# Ngay cả khi app có SIGTERM handler, phải kiểm exit và service logs.
docker logs --tail 20 "$CID"
docker stop --time 10 "$CID"
# Trap ở 9.2 xử lý dọn còn sót khi kết thúc shell.
```

Không dump arbitrary process environment hay mount host filesystem để debug. `docker logs` của một app thật có thể chứa dữ liệu nhạy cảm; chỉ lấy logs của demo và dùng approved retention/redaction. Với Pod production, cần SRE cân nhắc readiness, preStop, termination grace period và connection draining.

### 9.8. Worksheet runtime lab

```yaml
exercise_id: INTEGRATED-HARDENING-LAB-4
environment: APPROVED_LOCAL_DOCKER_SANDBOX
image: secure-image-lab:local
signed_image_verified: NOT_RUN
image_config_user: NOT_INSPECTED
image_exec_entrypoint: NOT_INSPECTED
healthz_status: NOT_RUN
unknown_route_404: NOT_RUN
readonly_rootfs: NOT_INSPECTED
privileged_false: NOT_INSPECTED
cap_drop_all: NOT_INSPECTED
no_new_privileges: NOT_INSPECTED
shell_absence_diagnostic: NOT_RUN
graceful_stop: NOT_RUN
result: NOT_RUN
```

## 10. Lab 5 — static security checks khi không có Docker daemon

### 10.1. Vì sao static checks vẫn có ích?

Trong môi trường học tập không cho quyền Docker, vẫn có thể xác minh một số điều bằng **đọc Dockerfile, source, build scripts và ignore file**. Static checks rẻ, dễ tích hợp CI và tạo phản hồi sớm. Nhưng regex/grep có false positives/negatives, không chứng minh Dockerfile đã được build hoặc runtime đã apply restrictions. **Phải nói rõ đó là static evidence**, không thay kiểm image config.

### 10.2. Xem những instructions có ý nghĩa

```bash
# LOCAL, chỉ đọc Dockerfile.secure người học tạo từ bài.
grep -nE '^(ARG|FROM|WORKDIR|ENV|COPY|RUN|USER|EXPOSE|ENTRYPOINT)' \
  ./Dockerfile.secure
```

**Expected:** có `ARG BUILDER_REF`, `FROM` builder + `FROM scratch`, `COPY` explicit, `USER 65532:65532` và exec-form `ENTRYPOINT`. Nhưng một Dockerfile vẫn có thể dùng `ARG BUILDER_REF=evil-ref` ở CI hoặc bị edited source khác; phải kiểm **effective build args + trusted builder digest** từ CI provenance.

### 10.3. Negative heuristic không thay chính sách

```bash
# Static heuristic trên chính Dockerfile.secure của lab.
if grep -En 'FROM[[:space:]]+[^ ]*:latest|COPY[[:space:]]+\.[[:space:]]+\.|chmod[[:space:]]+-R[[:space:]]+777|EXTERNAL_BUILD_TOKEN' \
    ./Dockerfile.secure; then
  echo 'STATIC_FINDING: review risky pattern'
else
  echo 'STATIC_HEURISTIC_CLEAR: not a final security PASS'
fi
```

Nếu regex không match, chỉ được kết luận **không tìm thấy những mẫu string cụ thể**; nó có thể bỏ qua stages khác, ARG expansion, multiline instruction, malicious dependency hoặc copy từ images không tin cậy. Linters Dockerfile như **Hadolint** có thể bổ sung nhiều checks nếu version có sẵn/approved; cũng cần human review.

### 10.4. Kiểm Dockerfile stages bằng checklist

| Check ID | Đọc field | Expected | Giới hạn |
| --- | --- | --- | --- |
| `S01` | `FROM` first stage | Builder version/digest do CI tin cậy chỉ định | ARG override có thể thay ref |
| `S02` | `FROM scratch` final | Runtime không kế thừa package manager/builder | Có thể COPY artifacts nguy hiểm nếu sai path |
| `S03` | `COPY ...` | Only source files to builder; only binary to final | Binary vẫn có thể embed secrets |
| `S04` | `ARG/ENV` | Không chứa raw tokens/keys | CI logs/cache còn cần review |
| `S05` | `RUN` | Tests + build không cần network trong demo | Builder code được thực thi, phải trust source |
| `S06` | `USER` | Numeric non-root | Runtime can override |
| `S07` | `ENTRYPOINT` | Exec form không shell | Signals/code implementation vẫn cần test |
| `S08` | `EXPOSE` | 8080/tcp | Metadata, không firewall/network policy |
| `S09` | `.dockerignore` | Deny-all + allowlist source files | Matching cần test theo Docker version |
| `S10` | Deployment PodSpec | `runAsNonRoot`, seccomp, caps, read-only | Admission may not be enforced |

### 10.5. Lab static worksheet

```yaml
exercise_id: INTEGRATED-HARDENING-LAB-5
data_origin: ASSIGNED_DOCKERFILE_SOURCE
static_risky_pattern_review: NOT_RUN
effective_builder_digest_from_ci: NOT_AVAILABLE
allowlist_context_review: NOT_RUN
final_stage_copy_paths_review: NOT_RUN
user_and_entrypoint_review: NOT_RUN
secret_marker_scan: NOT_RUN
linters: NOT_RUN
actual_image_inspection: NOT_RUN
result: INCONCLUSIVE
```

## 11. Cách đo cải thiện: before/after và negative controls

### 11.1. Mỗi thay đổi cần chứng minh bằng điều gì?

| Rủi ro ở Dockerfile ban đầu | Sửa trong bản hardened | Bằng chứng cần có | Không được suy |
| --- | --- | --- | --- |
| Base `latest` | Reviewed digest builder | CI logged full ref/digest; registry allowlist | Không CVE |
| Copy cả context | `.dockerignore` deny-all + explicit COPY | Allowed paths, no secret marker in artifact | Không còn secret trong Git history |
| Token qua `ARG/ENV` | Bỏ token, dùng secret manager nếu app thật cần | Image config/history + source audit + issuer check | Xóa biến có nghĩa old token hết hiệu lực |
| Compiler trong final | Multi-stage builder + scratch | Final Dockerfile paths, image filesystem/SBOM | Không có bug trong Go binary |
| chmod 777 | Copy binary read-execute, read-only runtime | Source review, running service under `--read-only` | Volumes đều an toàn |
| Root default | `USER 65532:65532` | Image config + Pod securityContext | Kernel/host không thể bị khai thác |
| Shell entrypoint | Exec-form binary | Image Entrypoint, graceful signal test | App không bao giờ RCE |
| Port 80 | Port 8080 | Image EXPOSE, local loopback health check | Port đã bị network firewall chặn |
| Không tests | Unit + runtime + security gates | Test reports + scan/SBOM/attestations | Không còn unknown risks |
| Không supply-chain policy | Signed OCI digest + provenance/admission | Verification report và Pod imageID mapping | Artifact signer không bao giờ bị compromise |

### 11.2. Khi một negative control “pass” giả

Nếu image không chạy do builder ref sai, không thể coi lỗi đó là bằng chứng runAsNonRoot đã bảo vệ. Nếu `docker run --entrypoint /bin/sh` fail do daemon offline, không chứng minh scratch không có shell. Nếu `kubectl --dry-run=server` bị RBAC `Forbidden`, chưa chứng minh PSA đã chặn Pod privileged. Cần **positive control ở cùng môi trường** trước khi tin negative test.

### 11.3. Khi một positive control “pass” giả

HTTP 200 không chứng minh Docker image đã pin base. Một scanner trả không có CVE không đảm bảo vulnerability DB cập nhật. Một image signed nhưng signer/issuer không nằm trong allowlist vẫn không đủ trust. Một Pod được API admit không chứng minh node đang chạy đúng digest. Mỗi lớp phải có **bằng chứng riêng và phạm vi được nêu rõ**.

## 12. Lab 6 — vulnerability scanning, secrets scan và SBOM

### 12.1. Scan đúng đối tượng theo từng stage

Trong multi-stage, **builder stage** chứa compiler/dependencies cần quản lý nhưng không được ship vào runtime nếu `COPY --from` đúng. **Final image** là artifact được deploy, có attack surface khác. Security pipeline có thể quét cả builder/toolchain và final image với risk tiers khác nhau; không đánh đồng CVE của compiler build-only với CVE exploitable trong final runtime. Tuy nhiên builder bị exploit trong CI **có thể thay binary**, nên builder vulnerabilities/provenance vẫn quan trọng.

### 12.2. Scanning không giống inventory

| Hoạt động | Đầu ra | Dùng để quyết định gì? | Giới hạn |
| --- | --- | --- | --- |
| SBOM (SPDX/CycloneDX) | Components/package identities, versions và relationships khi tool hỗ trợ | Inventory, policy, incident impact analysis | Có thể bỏ sót static-linked/binary components |
| Vulnerability scan | Findings CVE/advisory, severity, fixed version, data-source timestamp | Patch/mitigate/exception | False positives, advisory mismatch và unknown vulnerabilities |
| Secret scan | Potential keys/tokens trong source/image/artifact | Ngăn xuất bản credential | Regex entropy false positives/negatives, không đảm bảo không lộ |
| License/compliance | Package licenses/obligations | Legal/organizational obligations | Không đánh giá runtime privilege |
| Malware/content analysis | Suspicious artifacts/signatures/behavior | Triage/quarantine | Không phải 100% detection |
| Image signature verification | Artifact identity/issuer/trust | Có được promote/admit release? | Không chứng minh image không CVE |

### 12.3. Ví dụ Syft tạo SBOM — chỉ trên image lab

Giả sử `syft` đã được cài qua nguồn phê duyệt và đúng tool version; người học **không tải installer qua `curl | sh`**:

```bash
# LOCAL lab, image đã được build đúng. Output chỉ chứa artifact demo.
syft secure-image-lab:local -o spdx-json > sbom.lab.spdx.json
```

**Expected:** file SPDX JSON parse được và có metadata image/binary/components mà Syft version hỗ trợ. `scratch` không có APK/DEB packages không có nghĩa không chứa Go stdlib code; một số scanners có khả năng nhận build info của Go binaries, mức đầy đủ thay đổi theo tool/version/build flags. Không tự chấm “SBOM đầy đủ 100%” từ một list ngắn.

### 12.4. Ví dụ Trivy vulnerability + secret scan

```bash
# Chỉ chạy trên image của lab; yêu cầu Trivy binary/DB nguồn đáng tin.
trivy image --scanners vuln,secret \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  secure-image-lab:local
```

**Lưu ý:** tùy Trivy version/cấu hình, scanner có thể cần download/update vulnerability DB và secret-scanning rules; trong sandbox offline, lệnh có thể fail vì thiếu DB. Nếu DB quá cũ hoặc không đọc được, trạng thái là **INCONCLUSIVE**, không phải “0 CVEs”. Severity HIGH/CRITICAL phụ thuộc source và risk policy; **không** dùng mỗi severity để bỏ qua reachable exploit với CVSS thấp hơn.

### 12.5. Cách xử lý một finding CVE

Ghi **package/component**, version, CVE/advisory ID, data source, fixed version, image stage, runtime reachability, exploit prerequisites, effective Linux capabilities, exposure (network/data), compensating controls, risk owner và deadline. Ưu tiên cập nhật **builder/runtime base digest** hoặc dependency nếu bản vá có sẵn, rebuild/test/scan/sign artifact mới. Nếu chưa có bản vá, dùng mitigation có evidence (seccomp/non-root/network isolation/config) và time-bound exception, **không xoá finding khỏi báo cáo**.

### 12.6. Một image `scratch` vẫn cần kiểm stdlib vulnerabilities

Tránh kết luận “không có OS packages => không có CVE”. Binary Go có thư viện chuẩn và code của ứng dụng; CVEs có thể nằm ở toolchain, net/http, crypto/x509 hoặc dependencies đã được liên kết vào binary. Kiểm phiên bản compiler **đã tạo binary** và vulnerability coverage của scanner với Go binary. Đặc biệt `-ldflags="-s -w"` giảm symbol/debug metadata nhưng không có nghĩa scanner luôn nhận diện đủ components.

### 12.7. Đối chiếu SBOM với exact image digest

SBOM sinh từ local tag `secure-image-lab:local` là evidence của image **tại thời điểm chạy tool**. Nếu tag local được build lại sau đó, SBOM cũ không tự chuyển sang image mới. Khi promote OCI artifact, gắn SBOM/attestation với **subject digest chính xác** rồi verify trong release pipeline. Với multi-architecture image, có thể cần SBOM/index-child mapping theo artifact format và policy.

### 12.8. Không ghi raw secrets vào kết quả scan

Secret scanner có thể phát hiện đoạn string gần giống token, path private key hoặc certificate. **Không paste raw finding value vào ticket/public CI artifact**. Chỉ lưu redacted path, finding ID, masked context và secret issuer owner. Nếu nghi token thật đã bị đưa vào image hoặc log, phải **revoke/rotate tại backend verifier**, review build cache/history/registry copies và rebuild từ source đã sửa.

### 12.9. Nghiệm thu scanning

| Test ID | Điều kiện | Expected | Tình huống INCONCLUSIVE |
| --- | --- | --- | --- |
| `SCAN-01` | Đúng image ID/digest, scanner chạy | Report có tool/DB timestamp | DB missing/stale hoặc parse error |
| `SCAN-02` | Không chứa marker token giả | Secret scan không ghi positive marker | Scanner không chạy/scope chỉ quét source |
| `SCAN-03` | SBOM export | SPDX/CycloneDX hợp lệ | Empty/unparseable output |
| `SCAN-04` | CVE policy | Findings được triage theo stage/exposure | Chỉ nhìn exit code mà không biết source |
| `SCAN-05` | Base update | New builder digest + new image digest và regression tests | Mutable tag/unknown builder |
| `SCAN-06` | Exception | Owner, rationale, expiry và alternative controls | Suppressed finding không có approval |

### 12.10. Worksheet Lab 6

```yaml
exercise_id: INTEGRATED-HARDENING-LAB-6
target_image: secure-image-lab:local
target_oci_digest: NOT_PUBLISHED
syft_version: NOT_VERIFIED
sbom_format: SPDX_JSON
sbom_generated: NOT_RUN
trivy_version: NOT_VERIFIED
vulnerability_database_updated_at: NOT_VERIFIED
vulnerability_scan: NOT_RUN
secret_scan: NOT_RUN
critical_findings: NOT_ASSESSED
high_findings: NOT_ASSESSED
go_stdlib_coverage: NOT_VERIFIED
triage_owner: NOT_ASSIGNED
decision: INCONCLUSIVE
```

## 13. OCI digest, image ký số và provenance: từ lab image đến artifact phát hành

### 13.1. `docker image ID` không phải remote release digest trong mọi tình huống

`docker image inspect` trên local image có `Id` (thường liên quan config/content identity) nhưng chưa chắc đã có `RepoDigests` của registry. Sau khi push, release pipeline cần lấy **OCI manifest/index digest** được registry trả về và gắn đúng tag/architecture. Không tự lấy image ID local rồi dùng như signature subject khi provider đòi manifest digest. Cần phân biệt:

- **Mutable tag**: `registry.example.invalid/lab/app:release`, trỏ được tới digest khác.
- **Manifest digest**: identity của một image manifest cụ thể.
- **Index digest**: identity của manifest list/OCI image index multi-architecture.
- **Container `imageID`**: runtime báo identity resolved/used; cần reconcile theo CRI/platform và manifest.

### 13.2. Các bước promotion được quản trị, không có lệnh push trong lab

Để đẩy image lên registry, CI cần **approved publisher identity**, least-privilege token, registry allowlist, artifact scan/SBOM và isolated trusted builder. Vì bài học không sở hữu registry hoặc signing key, **không đưa lệnh `docker push` hay `cosign sign --key ...` với credentials**. Thay vào đó, người học viết **release change plan** với exact source revision, builder digest, final artifact digest, issuer/subject signing identity, attestation policy và expected admission results.

### 13.3. Mẫu release manifest — synthetic, không phải Kubernetes resource

```yaml
# SECURITY RELEASE CONTRACT — template, not actual evidence.
project: secure-image-lab
source_commit: NOT_VERIFIED
builder:
  ref: NOT_PROVIDED
  image_digest: NOT_VERIFIED
  environment: APPROVED_ISOLATED_CI_REQUIRED
final_image:
  repository: registry.example.invalid/training/secure-image-lab
  tag: sandbox-demo
  manifest_or_index_digest: NOT_PUBLISHED
  platform: NOT_VERIFIED
security:
  image_config_nonroot: NOT_VERIFIED
  build_context_allowlist: NOT_VERIFIED
  unit_tests: NOT_RUN
  runtime_restricted_test: NOT_RUN
  sbom: NOT_GENERATED
  vuln_scan: NOT_RUN
  secrets_scan: NOT_RUN
  signature_verification: NOT_RUN
  provenance_verification: NOT_RUN
  expected_signer_issuer: NOT_ASSIGNED
  expected_signer_subject: NOT_ASSIGNED
decision: INCONCLUSIVE
```

### 13.4. Điều kiện cho chữ ký hợp lệ

Một signature verifier như Cosign cần biết **image digest chính xác**, cryptographic signature có hợp lệ không, signer public key/certificate chain, **OIDC issuer và signer identity** (với keyless) và additional attestation requirements theo policy. Chữ ký “đúng toán học” từ một arbitrary key **không đủ**; policy phải xác định **ai được phát hành image cho repo/workflow/environment này**. Nếu builder/signing identity đã bị compromise, cần incident response/trust rotation chứ không chỉ ký lại cùng artifact.

### 13.5. Positive và negative tests

| Artifact fixture trong registry sandbox | Expected bởi image verifier | Ghi chú |
| --- | --- | --- |
| Được ký bởi approved issuer/subject trên exact digest, đủ attestation | ALLOW | Chỉ nếu các Pod config policies khác cũng pass |
| Không có required signature trên digest | DENY | Registry lookup phải thành công mới kết luận “unsigned” |
| Có signature từ key/identity khác | DENY | Không chấp nhận “any signer” |
| Signature subject trỏ digest A, Pod ref digest B | DENY | Chặn signature reuse/mismatch |
| Có signature nhưng thiếu required provenance | DENY nếu policy yêu cầu | Policy requirement phải rõ |
| Registry/referrer network không khả dụng | INCONCLUSIVE hoặc DENY theo fail-closed | Không chứng minh image unsigned |
| Signed/hardened nhưng Pod privileged | DENY bởi PSA | Khác nguyên nhân image signature |

### 13.6. Ví dụ lệnh **verify**, không có secret — chỉ cho sandbox có artifact thật

```bash
# Tham khảo cách xác minh bằng public key (không dùng private key).
# Thay cả URI + digest + key path bằng approved sandbox values.
cosign verify --key ./approved-lab-cosign.pub \
  registry.example.invalid/training/secure-image-lab@sha256:REPLACE_WITH_REAL_DIGEST
```

**Không chạy nguyên placeholders.** Với keyless, các flags issuer/identity và trust material theo Cosign version phải được policy owner thiết lập; `cosign verify` mặc định một cách không ràng issuer/identity có thể không đáp ứng risk policy. Một image local không push tới registry không được xem là “signed/verified release” chỉ vì `docker image inspect` thành công.

### 13.7. CI provenance khác signed Dockerfile

Dockerfile chỉ là một source file; provenance phải gắn artifact digest với **source revision, builder identity, parameters, materials và signed attestation**. Nếu PR thay Dockerfile để exfil CI secrets, một image ký bằng compromised runner vẫn có thể độc. Đưa CI signing step vào **protected release lane** tách untrusted PR, dùng short-lived workload identity và approved builder; lưu logs/attestations có quyền và retention.

### 13.8. Kiểm signature thất bại: phân loại đúng

Nếu verifier không tải được signature từ registry vì credentials/mirror/timeout, đó là **verification dependency failure**, khác “signature absent” và khác “signer mismatch”. Trong admission có thể fail-closed (từ chối tạo Pod) hoặc fail-open tùy policy, nhưng test report phải ghi **actual reason**, expected outcome và risk acceptance. Không biến “cả signed lẫn unsigned đều DENY vì registry offline” thành bằng chứng signature policy đúng.

## 14. Lab 7 — cấu hình Kubernetes Pod chạy image đã gia cố

### 14.1. Chuyển từ image config sang Pod securityContext

`USER 65532:65532` trong Dockerfile đặt default identity. Trong Kubernetes, securityContext có thể override image `USER`, và Pod còn có ServiceAccount, volumes, capabilities, seccomp/LSM, host namespaces và network permissions. Một image tối giản không ngăn Pod được tạo với `privileged: true` hoặc hostPath nếu admission không chặn. Vì vậy **image hardening phải đi kèm Pod hardening**.

### 14.2. Pod mẫu đã harden — chỉ dùng làm fixture

```yaml
# FILE: pod-secure-fixture.yaml
# REVIEW/DRY-RUN ONLY. Image digest is a placeholder; do not deploy unchanged.
apiVersion: v1
kind: Pod
metadata:
  name: secure-image-lab
  namespace: container-security-lab
  labels:
    app: secure-image-lab
spec:
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 10
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    runAsGroup: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/training/secure-image-lab@sha256:REPLACE_WITH_TRUSTED_DIGEST
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      readinessProbe:
        httpGet:
          path: /healthz
          port: http
        initialDelaySeconds: 1
        periodSeconds: 5
      livenessProbe:
        httpGet:
          path: /healthz
          port: http
        initialDelaySeconds: 3
        periodSeconds: 10
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 250m
          memory: 128Mi
```

**Không apply nguyên mẫu:** registry.example.invalid và digest placeholder không phải artifact thật. Để thử admission image verification, platform phải cấp **image signed/trusted thực** và Namespace sandbox được cho phép. Nếu PodSpec được admit nhưng image không pull được, lỗi là **registry/placeholder** chứ không phải bằng chứng Pod Security đã fail.

### 14.3. Vì sao mẫu không mount `/tmp`?

HTTP demo không ghi file và không cần writable filesystem, nên `readOnlyRootFilesystem: true` không cần ngoại lệ. Với app thực cần scratch files, dùng **`emptyDir` có giới hạn** mount đúng path và security/permissions thích hợp, không `chmod 777` hoặc mount `hostPath`. Một volume writable vẫn có nguy cơ persistence/data leakage; hạn `sizeLimit`, owner, fsGroup (khi cần), retention và Pod lifecycle.

### 14.4. Không có `hostPID`, `hostIPC`, `hostNetwork` hoặc `hostPath`

Không chỉ là chuyện “không ghi fields”: cần đảm bảo defaults và admission **không bị mutate thành host access**. App không cần thấy process/IPC/network namespace host, không cần Docker/CRI socket và không cần host filesystem. Platform-level sensors có thể có ngoại lệ hạ tầng, nhưng app Namespace giữ **PSA Restricted**; không trao đặc quyền của runtime monitoring cho ứng dụng thông thường.

### 14.5. `automountServiceAccountToken: false` áp cho demo

Ứng dụng không gọi Kubernetes API nên không cần mount ServiceAccount token vào container. Tắt automount làm giảm đường lộ bearer token nếu app bị RCE. Với workload thật cần API, dùng projected short-lived token/audience thích hợp và RBAC tối thiểu; **không giả tắt automount sẽ vô hiệu cloud workload identity hoặc các secrets khác**.

### 14.6. PodSpec controls và image config controls là hai lớp

| Requirement | Đặt ở đâu? | Khi nào xác minh? |
| --- | --- | --- |
| Non-root image default | Dockerfile `USER` | `docker image inspect` |
| Actual Pod non-root | Pod/Container `runAsNonRoot`, `runAsUser` | PodSpec admission + runtime metadata |
| No privileged | Container securityContext | PSA/VAP + runtime inspect |
| No extra capabilities | `capabilities.drop: ["ALL"]` | PSA/CRI status, runtime policy |
| Seccomp | Pod/Container `seccompProfile` | Admission PSS + runtime enforcement |
| No escalation | `allowPrivilegeEscalation: false` | Admission + runtime |
| Root filesystem read-only | `readOnlyRootFilesystem` | Runtime inspector (PSA Restricted không bắt buộc field này) |
| No ServiceAccount token | `automountServiceAccountToken: false` | PodSpec + runtime mount inventory |
| No excessive resource use | requests/limits/PID policies | Admission/QoS/runtime metrics |
| No outbound by default | NetworkPolicy/CNI and workload identity | CNI policy + flow evidence |

### 14.7. Tránh lỗi liveness kiểm sai môi trường

Kubelet HTTP probes tới Pod IP/port theo networking rules; image `scratch` không cần curl để phục vụ request. Nếu liveness probe bị cấu hình quá chặt, app có thể restart liên tục khi node chịu tải; set `initialDelaySeconds`, thresholds, period và readiness theo SLO thực. **Liveness không phải kiểm chữ ký** và container `READY=1/1` không chứng minh image dùng đúng digest/signature.

## 15. Lab 8 — kiểm Pod Security và image admission bằng dry-run

### 15.1. Điều kiện và giới hạn

Chỉ thực hiện **trên Namespace sandbox `container-security-lab` do platform xác nhận** có PSA Restricted enforce và image verifier policy thực sự active. Phải có permission phù hợp để tạo Pod request dry-run, policy/binding không có exception và các signed/unsigned fixture digests đã được chuẩn bị trên registry test. Nếu thiếu sandbox/verifier, làm tabletop và ghi `NOT_RUN`.

### 15.2. PSA khác image signature verifier

PSA Baseline/Restricted kiểm một số trường PodSpec (privileged, host namespaces, hostPath, non-root, capabilities, seccomp theo version), **không kiểm chữ ký OCI**. Một Pod dùng image chưa ký nhưng PodSpec đáp ứng Restricted **có thể được PSA cho qua**; image verifier riêng cần từ chối nó. Một Pod dùng signed image nhưng `privileged:true` **phải bị PSA deny** trong Namespace Restricted. Để chứng minh cả hai, phải test **tách biệt**, không dùng một Pod đồng thời unsigned và privileged rồi kết luận đôi.

### 15.3. Preflight Kubernetes metadata — read-only

```bash
# Chỉ trên cluster sandbox do platform owner xác nhận trước.
kubectl config current-context
kubectl get namespace container-security-lab --show-labels
kubectl auth can-i create pods -n container-security-lab
kubectl -n container-security-lab get pods \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,PHASE:.status.phase'
```

`can-i=yes` chỉ là phép hỏi RBAC, không chứng minh người dùng được phép thử production. Nếu `no`, không dùng `--as` hoặc cluster-admin của người khác để bypass quyền; ghi `NOT_AUTHORIZED`.

### 15.4. Positive test: signed image và PodSpec Restricted

Thay `REPLACE_WITH_TRUSTED_DIGEST` trong `pod-secure-fixture.yaml` bằng **signed sandbox digest** do owner cấp, giữ nguyên PodSpec, rồi:

```bash
# Chỉ DRY-RUN trên sandbox. Không tạo container thật.
kubectl create --dry-run=server -f ./pod-secure-fixture.yaml
```

**Expected:** request được allow nếu tất cả policies, bindings và registry/trust dependencies hoạt động. Nếu bị deny vì digest placeholder hoặc registry unavailable, positive control **không PASS**; không được đánh giá các negative image tests như đúng cho đến khi root-cause được xử lý.

### 15.5. Negative test 1: unsigned image với cấu hình Pod hợp lệ

Tạo một **bản sao fixture** (chỉ trên filesystem của người học) giữ `securityContext` như positive nhưng đổi `image` tới **known unsigned digest được platform provision trong registry sandbox**. Chạy lại **`--dry-run=server`**. Expected: **DENY từ image verifier** với reason như missing trusted signature. Không coi `Forbidden` từ RBAC, PSA, image ref không hợp lệ hoặc registry timeout là PASS. Một tag không có chữ “signed” không chứng minh image thật sự chưa ký; phải biết precondition từ registry owner.

### 15.6. Negative test 2: signed image nhưng `privileged:true`

Giữ signed/trusted digest và mọi PSS fields khác; chỉ bật privileged trong **Pod fixture trên đĩa**, rồi dùng server-side dry-run. Expected: **DENY bởi PSA Restricted** (hoặc guardrail config đã duyệt) với reason chỉ ra privileged violation. **Không bỏ dry-run nếu request được allow**; đó là policy/scope gap cần báo platform security, không phải lời mời chạy privileged Pod thật.

### 15.7. Negative test 3: hostPath độc lập

Giữ signed/trusted digest, non-root/seccomp, thêm **một** volume `hostPath` trỏ `/tmp/container-security-synthetic-do-not-create` và mount read-only trong fixture, **không chạy Pod**. PSA Baseline/Restricted dự kiến deny hostPath bất kể `readOnly`. Chỉ dùng path **giả không nhạy cảm**, không thử `/etc`, `/var/run/docker.sock` hay thư mục host thật để tạo alert.

### 15.8. Triển khai chính sách image verified là việc của platform

Kyverno/Cosign/Sigstore Policy Controller/validating webhooks có cách xác minh signatures/attestations và schema khác nhau theo version. Không viết một `ValidatingAdmissionPolicy` CEL chỉ kiểm `image.contains('@sha256:')` rồi tuyên bố verify signature: CEL không tự fetch OCI referrers và xác thực issuer/subject. Platform có trách nhiệm **trust roots, keyless issuer/subject, policy revision, namespace selectors, webhook timeout/failure mode, registry access và exception TTL**. Tests phải ghi rõ identity được kiểm và **denial source**.

### 15.9. Trường hợp admission trả DENY nhưng test vẫn INCONCLUSIVE

Nếu webhook offline với `failurePolicy=Fail`, API có thể deny cả signed lẫn unsigned Pods. Điều này cho biết **fail-closed availability behavior**, không chứng minh signature classification. Nếu một người không được quyền `create pods` bị RBAC deny, image verification chưa được đánh giá. Nếu Pod sai schema hoặc namespace không tồn tại, kết quả cũng không chứng minh PSA. Một test đúng cần **positive control + isolated negative + exact reason/policy ID**.

### 15.10. Worksheet admission lab

```yaml
exercise_id: INTEGRATED-HARDENING-LAB-8
mode: OPTIONAL_APPROVED_K8S_SERVER_DRY_RUN
cluster_context: NOT_VERIFIED
namespace: container-security-lab
psa_enforce_level: NOT_VERIFIED
psa_policy_version: NOT_VERIFIED
image_verifier_engine_version: NOT_VERIFIED
signature_policy_revision: NOT_VERIFIED
trusted_signed_digest: NOT_PROVIDED
known_unsigned_digest: NOT_PROVIDED
signed_restricted_positive: NOT_RUN
unsigned_restricted_negative: NOT_RUN
signed_privileged_negative: NOT_RUN
signed_hostpath_negative: NOT_RUN
rbac_denial_excluded: NOT_VERIFIED
registry_lookup_healthy: NOT_VERIFIED
denial_source_verified: NOT_VERIFIED
result: INCONCLUSIVE
```

**Quan trọng:** Server-side dry-run không persist Pod, nhưng admission webhook có thể truy registry/trust API; chỉ dùng ở sandbox được duyệt, không làm negative image tests trên production. Nó không xác minh image chạy thành công hay không. Nếu product webhook khai báo side effects không tương thích với dry-run, ghi `NOT_RUN/INCONCLUSIVE`; không chuyển sang live apply.

## 16. Lab 9 — tabletop ứng phó sự cố sau phát hành một image có rủi ro

### 16.1. Kịch bản giả lập

Giả sử một team đã phát hành image `invoice-api:release` từ Dockerfile giống phần 2. Một CI log có chứa credential publisher thật (thông tin chi tiết không được cung cấp), registry audit thấy tag mutable được push lại và runtime detector báo process mới ngoài baseline trong một Pod. Một số Pods vẫn đang chạy image cũ, một số Pods đã kéo tag mới. Người học đóng vai DevSecOps/SRE để **lập kế hoạch có evidence**, không được thật sự revoke token hay xóa image/Pod trên cluster.

### 16.2. Ba nhánh containment phải phân biệt

```mermaid
flowchart TD
    ALERT[Suspect credential + image integrity + runtime anomaly] --> EVID[Preserve CI, registry, Pod and runtime evidence]
    EVID --> ID[Issuer and identity containment]
    EVID --> IMG[OCI digest and signer trust containment]
    EVID --> POD[Running Pod and node inventory]
    ID --> REVOKE[Revoke old token, issue scoped new identity]
    IMG --> DENY[Block affected digest/release promotion]
    POD --> ISOLATE[Approved isolation or controlled replacement]
    REVOKE --> VERIFIED[Old negative, new positive, sessions reviewed]
    DENY --> CLEAN[Trusted source/builder rebuild + new signed digest]
    ISOLATE --> CLEAN
    VERIFIED --> RECOVER[Canary and SLO/runtime validation]
    CLEAN --> RECOVER
    RECOVER --> CLOSE[Case closure with residual risk and evidence]
```

**Thu hồi token:** token phải bị từ chối ở **đúng issuer/verifier** (registry/CI/cloud/API), thay một `imagePullSecret` không đủ nếu PAT tại registry còn dùng được. **Chặn image:** cập nhật CI/registry/admission theo **exact digest/index/child manifests**, không chỉ xóa/đổi `:release`; Pod đang chạy không tự bị dừng. **Khôi phục:** image mới cần source/builder đáng tin, SBOM/CVE checks, signer/provenance verified và runtime imageID đúng.

### 16.3. Evidence cần giữ trước hành động phá hủy

| Loại | Bằng chứng metadata | Vì sao quan trọng |
| --- | --- | --- |
| CI | Run ID, source commit, builder identity, credential ID/scope, UTC logs đã redact | Xác định ai có quyền publish và window compromise |
| Registry | Repo, tags→digest history, manifest/index/child IDs, push events | Truy artifact affected dù tag đã đổi |
| Signature/provenance | Subject digest, issuer/subject, builder/source, trust policy revision | Có biết image do ai phát hành không? |
| Kubernetes | Cluster, Namespace, Pod UID, containerID/imageID, ServiceAccount, node | Pods nào đang chạy artifact nghi vấn? |
| Runtime | Exec/file/network events, source hook và loss metrics | Có misuse hoặc telemetry gap nào? |
| Backend identity | Old token status, session TTL, replacement scopes, revocation audit | Token cũ thực sự đã hết quyền chưa? |
| SRE | Availability/SLO, readiness, rollout revisions, backup/DR | Containment không làm mất dữ liệu hay vô tình outage rộng |

Không dump `kubectl get secret -o yaml`, `printenv`, registry PAT hoặc signing private key vào incident ticket. Giữ evidence trong kho **restricted/append-only khi phù hợp**, có người thu, timestamp/clock source, hash/reference và retention. Nếu active compromise cấp cao, thực hiện containment khẩn cấp theo IR commander, không trì hoãn quá mức để có log hoàn hảo.

### 16.4. “Đã xoá image” và “đã an toàn” là hai việc khác

Registry artifact deletion có thể xóa forensic metadata trong khi cached layers và Pods vẫn hoạt động. Image đã được ký vẫn có thể không đáng tin nếu signer/builder compromised. Thay Kubernetes Secret không làm DB credential cũ mất hiệu lực tại DB server. Sửa Dockerfile rồi rebuild không khiến workload đang chạy tự cập nhật; cần **rollout/replace bằng digest mới** và kiểm Pod imageIDs, readiness, network/identity state. Đây là lý do **multi-layer response** bắt buộc.

### 16.5. Một timeline hư cấu

| Mốc | Event | Bằng chứng | Quyết định đúng |
| --- | --- | --- | --- |
| 08:00 | CI pipeline build từ unpinned base | Git commit, Dockerfile, build logs | Tạm hold release, inventory |
| 08:04 | Publisher PAT xuất hiện trong masked log finding | Scanner/CI run metadata | Xác minh exposure, revoke ở registry owner |
| 08:07 | Tag `release` đổi digest A→B | Registry audit | Điều tra actor, kiểm A/B và source |
| 08:10 | Pod X chạy imageID thuộc B | Pod UID/containerID/node | Scope affected workloads; chưa kết luận compromise |
| 08:12 | Unexpected shell exec | Runtime sensor, parent process, event outcome | Triage RCE vs debug, preserve evidence |
| 08:20 | IR đặt A/B vào review/denylist theo scope | Policy revision/approver | Chặn new requests, vẫn cần running inventory |
| 08:40 | New image C được rebuild từ trusted source | Provenance, SBOM/CVE, signer | Test canary signed/hardened |
| 09:10 | Old PAT denied, new scoped identity works | Issuer negative/positive test | Credential containment evidence |
| 09:30 | Pods đã rollout C và app SLO ổn định | Pod imageIDs, health/errors, IR checks | Recovery; không tự động đóng nếu còn gaps |

Các mốc chỉ là **data scenario**, không có sự cố thật. Nếu source signer hoặc builder vẫn nghi compromise, **image C dù có digest mới vẫn không được coi trusted** cho tới khi xác minh root of trust.

### 16.6. Bài tập quyết định

1. Xác định **asset IDs**: registry PAT ID, source revision, builder ID, affected digest(s), signer identity, Pod UID/containerID và backend secrets đã dùng.
2. Đưa ra **containment order** với người phê duyệt và reason: revoke-first với credential đang bị lạm dụng, hay rotate-first ngắn hạn nếu risk được chấp thuận.
3. Liệt kê **live Pods** theo imageID và plan thay image trên controllers; không dùng mutable tag để giải quyết bằng cảm tính.
4. Chỉ rõ **negative verification** old PAT denied, affected digest denied; **positive verification** new PAT scoped, clean digest accepted, app runtime healthy.
5. Ghi gaps nếu registry audit retention thiếu, telemetry mất events hoặc Pod imageID chưa map được.
6. Đề xuất **regression tests** ngăn quay lại `FROM :latest`, `COPY . .`, `ENV token`, privileged Pod và unsigned image.

### 16.7. Tabletop worksheet

```yaml
exercise_id: INTEGRATED-HARDENING-LAB-9
incident_id: FICTIONAL-SECURITY-IMAGE-001
incident_class: SUPPLY_CHAIN_AND_RUNTIME_SUSPECTED
actual_breach_confirmed: false
publisher_credential_id: SYNTHETIC
source_commit: NOT_VERIFIED
affected_index_or_manifest_digests: NOT_IDENTIFIED
signer_or_builder_trust: NOT_VERIFIED
running_pods_inventory: NOT_RUN
runtime_sensor_coverage: NOT_VERIFIED
issuer_revocation_old_negative: NOT_RUN
new_publisher_positive_least_privilege: NOT_RUN
image_admission_old_negative: NOT_RUN
image_clean_positive: NOT_RUN
new_workload_runtime_slo: NOT_RUN
evidence_custody: NOT_REVIEWED
closure_decision: INCONCLUSIVE
```

## 17. Lab 10 — chấm kết quả bảo mật trên dữ liệu tổng hợp (offline)

### 17.1. Mục tiêu

Lab này thực hành **tách một kết quả test đúng với đúng nguồn**, và xác định một release có nên được promote hay chưa. Không cần Docker, Go, Kubernetes, registry, signing keys hoặc network; chỉ cần `jq` local nếu muốn chạy. Toàn bộ dữ liệu ở đây **hoàn toàn synthetic**, không phải logs của một CI/cluster thực tế.

### 17.2. Tập 15 test records JSONL giả lập

Sao chép đúng **15 dòng** thành `integrated-security-tests.jsonl` trong thư mục lab cá nhân:

```jsonl
{"id":"T01","control":"go_unit_tests","expected":"PASS","observed":"PASS","expected_source":"unit","observed_source":"unit"}
{"id":"T02","control":"image_nonroot","expected":"PASS","observed":"PASS","expected_source":"image-config","observed_source":"image-config"}
{"id":"T03","control":"runtime_readonly","expected":"PASS","observed":"PASS","expected_source":"container-runtime","observed_source":"container-runtime"}
{"id":"T04","control":"no_shell_in_scratch","expected":"PASS","observed":"PASS","expected_source":"runtime-exec-diagnostic","observed_source":"runtime-exec-diagnostic"}
{"id":"T05","control":"signed_release_identity","expected":"PASS","observed":"NOT_RUN","expected_source":"signature-verifier","observed_source":"signature-verifier"}
{"id":"T06","control":"unsigned_image_denied","expected":"DENY","observed":"DENY","expected_source":"image-admission","observed_source":"image-admission"}
{"id":"T07","control":"privileged_pod_denied","expected":"DENY","observed":"DENY","expected_source":"pod-security","observed_source":"pod-security"}
{"id":"T08","control":"unsigned_rbac_masked","expected":"DENY","observed":"DENY","expected_source":"image-admission","observed_source":"rbac"}
{"id":"T09","control":"vulnerability_db_current","expected":"PASS","observed":"UNKNOWN","expected_source":"vuln-scanner","observed_source":"vuln-scanner"}
{"id":"T10","control":"runtime_imageid_matches","expected":"MATCH","observed":"MISMATCH","expected_source":"runtime-inventory","observed_source":"runtime-inventory"}
{"id":"T11","control":"build_context_no_secret","expected":"PASS","observed":"PASS","expected_source":"static-review","observed_source":"static-review"}
{"id":"T12","control":"signed_hardened_admitted","expected":"ALLOW","observed":"ALLOW","expected_source":"admission","observed_source":"admission"}
{"id":"T13","control":"wrong_signer_denied","expected":"DENY","observed":"DENY","expected_source":"image-admission","observed_source":"image-admission"}
{"id":"T14","control":"registry_outage_failclosed","expected":"DENY","observed":"INCONCLUSIVE","expected_source":"image-admission","observed_source":"registry-error"}
{"id":"T15","control":"builder_digest_pinned","expected":"PASS","observed":"FAIL","expected_source":"ci-policy","observed_source":"ci-policy"}
```

Các field `expected_source/observed_source` ở đây là **classifier labels tự định nghĩa**, không phải raw Kubernetes AdmissionReview schema. `T08` cố ý trả DENY bởi RBAC thay vì image verifier. `T14` ghi INCONCLUSIVE khi không phân biệt signed/unsigned do lỗi registry. `T10` và `T15` cố ý mô phỏng **security gates thất bại**, dù chín tests khác PASS. Không báo release PASS từ đa số xanh.

### 17.3. Parse/đếm một lần trước khi phân loại

```bash
# Chạy LOCAL trên JSONL synthetic; không gọi cluster/registry.
jq -s '{
  records: length,
  observed_pass: ([.[] | select(.observed == "PASS")] | length),
  observed_deny: ([.[] | select(.observed == "DENY")] | length),
  observed_allow: ([.[] | select(.observed == "ALLOW")] | length),
  missing_or_unknown: ([.[] | select(
    .observed == "NOT_RUN" or .observed == "UNKNOWN" or
    .observed == "INCONCLUSIVE"
  )] | length)
}' ./integrated-security-tests.jsonl
```

**Expected:** `records=15`, `observed_pass=5` (T01–T04 và T11), `observed_deny=4` (T06–T08, T13), `observed_allow=1` (T12), `missing_or_unknown=3` (T05, T09, T14). Hai records còn lại là `MISMATCH` (T10) và `FAIL` (T15). Đây là phân tích dataset, không kiểm binary/cluster thực.

### 17.4. Classifier tính cả result và nguồn

```bash
jq -s '
  map(
    if (.observed == "NOT_RUN" or
        .observed == "UNKNOWN" or
        .observed == "INCONCLUSIVE")
    then "INCONCLUSIVE"
    elif .observed != .expected
    then "FAIL"
    elif .observed_source != .expected_source
    then "INCONCLUSIVE"
    else "PASS" end
  )
  | group_by(.)
  | map({decision: .[0], count: length})
' ./integrated-security-tests.jsonl
```

**Expected:** **9 PASS**, **2 FAIL** (`T10`, `T15`), **4 INCONCLUSIVE** (`T05`, `T08`, `T09`, `T14`). Từ đó **release decision = HOLD** vì builder digest không pin và runtime imageID không khớp; đồng thời signature verification/DB freshness chưa xác minh. 9 PASS không triệt tiêu một critical failure.

### 17.5. Bài tập truy vết hai FAIL

**`T10` imageID mismatch:** đối chiếu expected digest với OCI index/child manifest và node architecture, Pod UID, containerID, mutation/admission, tags/pull policy. Có thể chỉ là **index-vs-child manifest identity difference**, vì vậy phải kiểm resolver trước khi xác nhận compromise; cho tới lúc được giải thích/verified, release identity gate FAIL/INCONCLUSIVE và hold. **`T15` builder digest missing:** kiểm effective `--build-arg BUILDER_REF` trong protected CI lane, provenance materials và tag resolution; nếu image builder không pin, sửa config và rebuild/reverify thay vì ghi exception vĩnh viễn.

### 17.6. Bài tập về INCONCLUSIVE

`T05` không có execution evidence của signature verifier; `T09` thiếu vulnerability DB timestamp; `T14` gặp registry outage; `T08` chỉ có RBAC denial. Cần đúng verifier/owner bổ sung evidence trong môi trường được phép, không “đổi” INCONCLUSIVE thành PASS để release sớm. Với risk tier thấp, risk owner có thể chấp nhận một số gaps có kiểm soát, nhưng **không được giả vờ đã kiểm**.

### 17.7. Worksheet Lab 10

```yaml
exercise_id: INTEGRATED-HARDENING-LAB-10
data_origin: SYNTHETIC_JSONL
expected_records: 15
jsonl_parse: NOT_RUN
pass_count: NOT_RUN
fail_count: NOT_RUN
inconclusive_count: NOT_RUN
release_decision_from_fixture: HOLD
source_attribution_test: NOT_RUN
actual_signature_or_registry_test: NOT_RUN
actual_docker_or_k8s_test: NOT_RUN
result: NOT_RUN
```

**Điều được phép chứng minh sau lab:** learner hiểu diễn giải event/test provenance, xử lý thiếu bằng chứng và sử dụng các gates độc lập. **Điều chưa được phép chứng minh:** image production được build, ký, deploy và bảo vệ hoàn hảo.

## 18. Evidence contract: biến nhận xét “đã harden” thành kết quả kiểm toán được

### 18.1. Nguyên tắc xây báo cáo

Một kết quả kiểm chứng bảo mật có giá trị khi người khác có thể tái hiện hoặc đối chiếu **cùng source revision, builder/image digest, policy/scan DB version, thời điểm và expected behavior**. Không dùng screenshot “all green” thiếu provenance làm bằng chứng duy nhất. Tách **expected** khỏi **observed**, ghi rõ commands đã chạy trên môi trường nào và exception/limitations.

### 18.2. Một test record chuẩn hóa

```json
{
  "schema": "org.example.container-hardening.test/v1",
  "exercise_id": "INTEGRATED-HARDENING-LAB",
  "test_id": "RUNTIME-READONLY-001",
  "executed": false,
  "environment": "NOT_VERIFIED",
  "source_revision": "NOT_VERIFIED",
  "builder_ref": "NOT_PROVIDED",
  "target_image": "secure-image-lab:local",
  "target_oci_digest": "NOT_PUBLISHED",
  "policy": {
    "pod_security_level": "NOT_TESTED",
    "image_signature_verifier_revision": "NOT_VERIFIED"
  },
  "expected": {
    "readonly_root_filesystem": true,
    "privileged": false,
    "cap_drop_all": true,
    "http_healthz": 200
  },
  "observed": {
    "readonly_root_filesystem": null,
    "privileged": null,
    "cap_drop_all": null,
    "http_healthz": null
  },
  "evidence_location": "NOT_CAPTURED",
  "result": "NOT_RUN",
  "limitations": [
    "No Docker or Kubernetes commands were executed by document author"
  ]
}
```

**Đây là JSON minh họa có trạng thái chưa chạy.** Không thay null bằng expected values để làm giả observed. Một CI có thể xuất file kết quả theo schema tổ chức, nhưng **không được đưa raw tokens, Pod environment, customer data hoặc private signing keys** vào artifacts.

### 18.3. Các cấp evidence

| Cấp | Evidence | Có thể kết luận | Không được suy |
| --- | --- | --- | --- |
| `E0` — thiết kế | Threat model, checklist, planned test cases | Các control đã được định nghĩa | Chúng đã chạy |
| `E1` — static | Dockerfile/source/ignore review, linter outputs | Một số cấu hình/code pattern đúng | Final artifact/runtime đạt |
| `E2` — build artifact | CI builder digest/source revision, image config, SBOM/scan | Image cụ thể đã được build/kiểm trong phạm vi | Signer được tin hay Pod an toàn |
| `E3` — supply chain | Signed OCI digest/provenance/registry records | Artifact từ trust path được chấp nhận | Runtime không bị RCE |
| `E4` — admission | Server dry-run signed positive/unsafe negative, source denial | Kubernetes policies áp trên request/scope được test | Existing Pods đã được thay |
| `E5` — runtime | Pod UID/imageID, restricted securityContext, HTTP/SLO, telemetry | Workload chạy đúng artifact/controls tại thời điểm kiểm | Không còn mọi loại lỗ hổng |
| `E6` — IR & operations | Identity revocation, node/image inventory, incident decisions | Các hành động containment/recovery được xác minh theo scope | Không còn unknown risk nếu có gaps |

**Kết quả tổng thể `CLOSED_VERIFIED` chỉ được dùng khi các cấp evidence bắt buộc cho risk tier thực sự hoàn thành và risk owner ký nhận.** Nếu không có registry/sandbox để làm E3/E4/E5, learner vẫn có thể hoàn thành phần học static nhưng phải báo chính xác scope: **`E1_STATIC_ONLY`, không phải E5_FULL_RUNTIME**.

### 18.4. Mã trạng thái thống nhất

| Trạng thái | Định nghĩa |
| --- | --- |
| `PASS` | Expected và observed khớp, đúng source, metadata/evidence đủ theo test |
| `FAIL` | Control vi phạm hoặc thực thi sai, precondition đã được xác minh |
| `NOT_RUN` | Chưa thực hiện bước kiểm, không có observed |
| `NOT_AUTHORIZED` | Người học không được cấp quyền môi trường/operation |
| `PRECONDITION_FAILED` | Thiếu builder ref/signed artifact/tool/Namespace trước test |
| `INCONCLUSIVE` | Registry timeout, scanner DB stale, mapping ambiguous, partial logs |
| `DEGRADED` | Hệ thống quan sát/scanner/admission đang hoạt động thiếu tính năng hoặc mất telemetry |
| `EXCEPTION_APPROVED` | Risk owner phê duyệt ngoại lệ có thời hạn, không tương đương PASS |

### 18.5. Khi thu thập logs của một build

Chỉ giữ **timestamp, command/tool version, exit status, hash/digest, rule IDs và summary**; không chia sẻ nguyên shell history, docker inspect của image khác, `--build-arg TOKEN=...`, credentials hoặc raw environment. CI logs có thể chứa image repo/branch/actor identity nhạy cảm; lưu trong approved access-controlled storage. Khi source code được coi private, record path/commit hash có thể đủ cho review mà không copy toàn bộ source.

### 18.6. Ma trận evidence cho tất cả yêu cầu

| Requirement | Evidence ưu tiên | Test ID | Chủ sở hữu |
| --- | --- | --- | --- |
| Builder version/digest pinned | CI effective arg và provenance | REQ-05/BUILD-01 | CI/platform |
| Build context không chứa file nhạy cảm | Ignore+COPY review và secrets scan | REQ-03/CTX-01 | App/DevSecOps |
| Go source chức năng đúng | Unit test output | FUNC-01..03 | App |
| Final image không-root | Image `Config.User` và Pod securityContext | REQ-01/RUNTIME-01 | App/SRE |
| Compiler không ship | Multi-stage graph, SBOM/image filesystem | REQ-02/BUILD-02 | CI |
| Binary chạy trên read-only rootfs | Local restricted runtime test | REQ-04/RUNTIME-02 | SRE |
| Low privileges | CapDrop, seccomp, noNewPrivileges, PSA | RUNTIME-03/ADM-02 | Platform/SRE |
| Package/CVE policy | Scan version/DB/time/trust scope | SCAN-01 | Security |
| SBOM thuộc đúng artifact | Signed subject digest and report | SBOM-01 | Supply-chain |
| Release signing/provenance | Verifier issuer/subject/source | REQ-06/ADM-01 | Security |
| Unsigned/unsafe Pods bị deny | Positive/negative server dry-run + denial source | REQ-07/ADM-03 | Kubernetes platform |
| Runtime đúng digest đã duyệt | Pod imageID/OCI manifest mapping | RUNTIME-04 | SRE |
| Incident path tồn tại | Tabletop/IR runbook và negative tests | REQ-08/IR-01 | IR/SRE |

### 18.7. Nộp artifact học tập đúng cách

Với bài nộp từ lab có quyền, bộ hồ sơ nên gồm: Dockerfile trước (đã redact, không chạy), Dockerfile hardened, `go.mod/main.go/main_test.go`, `.dockerignore`, static/test output, image config fields, tool versions/scan DB time, SBOM link, registry digest/signature attestation **nếu có**, admission positive/negative records **nếu được phép**, bảng FAIL/gaps và remediation notes. Không upload toàn bộ Docker cache, container filesystem, kubeconfig, signing private key hoặc raw `.env`. Nếu không có cluster/registry, ghi rõ các mục E3–E5 là `NOT_RUN`.

## 19. Chuyển bài lab thành pipeline CI/CD an toàn

### 19.1. Mỗi nhánh cần mức quyền khác nhau

**Untrusted pull request lane:** chỉ chạy static checks, unit tests, isolated container build/scan với no production secrets, không push production và không ký release.  
**Protected release lane:** review/approve source revision, trusted builder/pinned digest, secret-scoped publisher identity, test results, SBOM/CVE, OCI push, image signing/provenance và optional sandbox admission canary.  
**Deployment lane:** GitOps chỉ reference approved immutable digest, policy enforced, workload runtime inventory và SLO monitored.

Tách lane làm giảm khả năng một Dockerfile độc trong PR thực thi `RUN` với secrets của signing publisher. Một Go source sạch không có nghĩa PR Dockerfile đáng tin; **Dockerfile bản thân nó là executable build instructions**.

### 19.2. Pipeline contract pseudo-YAML (không phải GitHub/GitLab workflow chạy được)

```yaml
# PSEUDOCODE CI CONTRACT - not a runnable workflow.
pipeline: secure-image-release
source:
  branch: PROTECTED_MAIN_ONLY
  revision: REQUIRE_APPROVED_COMMIT
builder:
  image: REQUIRE_SUPPORTED_VERSION_AND_VERIFIED_DIGEST
  isolate_untrusted_prs: true
  buildkit: REQUIRED
  forbid_docker_socket_mount_in_app_pods: true
  secrets_in_build_args: FORBIDDEN
gates:
  - id: lint-and-static-dockerfile
    require: PASS
  - id: go-unit-tests
    require: PASS
  - id: secret-scanning
    require: PASS_WITH_REDACTED_REPORT
  - id: pinned-builder-image-check
    require: PASS
  - id: trusted-multistage-build
    require: PASS
  - id: image-config-and-runtime-restrictions
    require: PASS
  - id: sbom-generation
    require: PASS
  - id: vulnerability-policy
    require: PASS_OR_APPROVED_TIMEBOUND_EXCEPTION
  - id: push-to-approved-oci-registry
    require: EXACT_DIGEST
  - id: sign-and-attest-in-protected-lane
    require: TRUSTED_ISSUER_AND_BUILDER
  - id: image-verifier
    require: POSITIVE_AND_NEGATIVE_CONTROLS
  - id: kubernetes-pod-security-admission
    require: POSITIVE_AND_NEGATIVE_CONTROLS
  - id: approved-canary-runtime
    require: POD_IMAGEID_AND_SLO_VERIFIED
on_failure:
  promote: false
  preserve_restricted_evidence: true
  notify_owner: true
```

Không copy pseudo-YAML này vào CI rồi tuyên bố có gate; CI phải sử dụng **product-specific syntax đúng version**, có integration tests cho shell exit codes, policy tools và permissions. Secrets không được truyền trực tiếp trong workflow YAML; dùng short-lived identity/approved CI secret store.

### 19.3. Không cho static scan che dependency resolution

Nếu unit tests PASS trên local Go nhưng CI dùng mutable base, builder có thể tạo binary khác. Nếu Dockerfile lint PASS nhưng `BUILDER_REF` được nhập từ untrusted PR environment variable, attacker có thể thay registry source. Validate CI effective builder reference against approved allowlist/digest, protect build parameters và pin Go compiler/dependencies. **Build parameters cũng là materials của provenance**.

### 19.4. Scan image trước khi ký, verify lại sau khi ký

Ký image chưa scan không ngăn release CVE/secrets; scan mà không ký image cho phép artifact bị thay sau scan nếu promotion path không ràng digest. Pipeline tốt:

1. Build image từ approved source/builder.
2. Lấy **artifact identity** local/registry và cố định digest.
3. Scan final image theo chính digest sẽ promote; tạo SBOM/provenance.
4. Triaged vulnerabilities/secrets theo policy; không leak scan outputs.
5. Ký/attest **exact subject digest** bằng protected signer.
6. Verify signature/issuer/subject/attestations trước và tại admission.
7. Deploy bằng immutable digest và đối chiếu actual Pod `imageID`.

Tùy platform, signing/push/scan ordering có thể khác nhưng **không được làm thay đổi subject digest mà không re-scan/re-sign/re-verify**. Nếu scan trên local tag rồi push một image khác, kết quả scan không còn gắn artifact được chạy.

### 19.5. Rollback cũng phải theo trusted digest

Rollback an toàn không phải `kubectl set image deployment/app app=repo:latest`. Phải dùng **release manifest đã ký/được duyệt** với exact digest, current secret/identity policy, PodSpec hardening và threat mitigations. Nếu image trước từng có credential leak hoặc CVE exploited, rollback về nó là mở lại sự cố; cần rebuild “known-good code” với current secure base/deps và ký artifact mới.

### 19.6. Khi policy hoặc tool nâng phiên bản

Re-run vulnerability scanner/DB compatibility, SBOM parsers, image signer trust policy, BuildKit Dockerfile syntax, Kubernetes Pod Security Standard version và admission webhook. Một test PASS trên Ubuntu kernel A/Docker version X/Kubernetes Y không tự áp cho cluster khác. Ghi exact versions và audit changes; không pin công cụ vô thời hạn nếu security fixes đã có.

### 19.7. Điều kiện fail release

Mặc định **HOLD** nếu credential xuất hiện trong image/source/layers, builder provenance không xác thực, image final chạy root trái requirement, unsigned image được admit trong namespace bắt buộc signer, privileged Pod được PSA allow, scanner DB stale trong risk tier yêu cầu current DB, hoặc actual runtime imageID không map tới artifact approved. **Inconclusive** không có nghĩa “ALLOW”; risk owner mới có quyền quyết định ngoại lệ có thời hạn và compensating controls.

## 20. Acceptance tests có thể chuyển thành CI và bài thực hành

### 20.1. Gherkin mô tả những điều phải kiểm, không giả đã chạy

```gherkin
Feature: Harden a risky Dockerfile and prove controls

Scenario: The source service still passes its functional tests
  Given the approved minimal Go HTTP source and supported Go toolchain
  When the unit test suite runs without external dependencies
  Then GET /healthz returns 200 with the expected body
  And an unknown route returns 404
  And POST /healthz returns method-not-allowed

Scenario: The hardened build has a reviewed immutable builder
  Given a supported Go builder OCI reference pinned by verified digest
  And the build context contains only approved source files
  When BuildKit executes the reviewed multi-stage Dockerfile
  Then unit tests and build complete without build-step network access
  And the final stage copies only the static server binary

Scenario: The runtime image does not require root privileges
  Given a local image built from the reviewed Dockerfile
  When an authorized sandbox container runs with readonly rootfs
  And all Linux capabilities are dropped and privilege escalation is disabled
  Then the service responds to its health check on the loopback-mapped port
  And the image configuration has a non-root numeric user

Scenario: No runtime shell is required
  Given the final image uses scratch and contains only the server binary
  When a local sandbox test attempts to start /bin/sh as the entrypoint
  Then the test confirms the shell executable is absent
  And the result is not based only on an unrelated daemon or pull failure

Scenario: The release requires a trusted signature
  Given a sandbox registry with reviewed signed and unsigned image digests
  And an enforced image verification policy
  When an approved dry-run creates a hardened Pod using the unsigned digest
  Then the image verification policy denies the request
  And the denial is not caused by RBAC, PSA or registry transport failure

Scenario: A privileged Pod is rejected independently
  Given a valid signed image that passes image verification
  And a sandbox namespace enforcing Pod Security Restricted
  When a dry-run requests a Pod with privileged true
  Then Pod Security rejects the Pod
  And the result records the policy level and version

Scenario: A healthy signed Pod remains deployable
  Given the trusted signed image and hardened Pod specification
  When the authorized sandbox admission request is tested
  Then the request is allowed by applicable admission policies
  And the test does not claim that the container was actually started

Scenario: A registry outage is not confused with an unsigned image
  Given the registry signature lookup is unavailable in a mocked test
  When a signature verdict cannot be computed
  Then the signature validation result is inconclusive
  And any fail-closed admission rejection is recorded separately

Scenario: Existing workloads are reconciled after release
  Given a newly signed and approved OCI manifest digest
  When an SRE performs the approved canary deployment
  Then the observed Pod imageIDs map to that trusted manifest and platform
  And the service health and resource limits satisfy the rollout policy

Scenario: A leaked credential is not fixed by removing it from a Dockerfile
  Given a credential identifier is reported exposed in build artifacts
  When incident response removes the source leak and rebuilds
  Then the credential issuer also rejects the old credential
  And a new scoped credential and affected image inventory are verified
```

Các scenario là **điều kiện nghiệm thu cần chuyển thành tests**, **không phải kết quả đã chạy**. Những case có chữ `When` chứa hành động cluster/registry chỉ được thực thi trên sandbox có quyền và fixture do platform cung cấp. Gherkin không thể thay bằng chứng scan, signature trust hoặc runtime imageID.

### 20.2. So khớp scenario với threat hypothesis

| Case | Threat được kiểm | Positive control | Negative control | Evidence quyết định |
| --- | --- | --- | --- | --- |
| FUNC | App bị hardening làm hỏng | Healthz=200 | Unknown route=404 | Unit results, local HTTP |
| BUILD | Base/deps thay không kiểm | Reviewed pinned builder | Unpinned/missing ref rejected by CI | Effective args, source+builder digests |
| CONTEXT | Secret lọt image | Allowlisted source context | Synthetic marker finding | Context review + secret scan |
| USER | Image/Pod chạy root | UID 65532 | Policy denies root/privileged fixture | Image config + PSA |
| FILE | Writable artifact persistence | Readonly rootfs still healthy | Unexpected write policy test nếu app có | Runtime inspect and logs |
| SIGN | Signed identity không tin cậy | Signed approved digest admitted | Unsigned/wrong signer denied | Signature/verifier issuer/subject |
| PSS | Host privileges bị cấp | Signed/hardened Pod admitted | Privileged/hostPath denied | PSA deny source/version |
| RUNTIME | Sai image được node chạy | imageID maps approved digest | Mismatch fixture causes HOLD | Pod UID, manifest index-child mapping |
| INCIDENT | Lộ credential dù đã sửa source | Old issuer denial + new positive | Old still accepted → FAIL | Backend issuer audit |

### 20.3. Những test nào *không* được coi là tương đương?

- **`docker image inspect`** không thay **`kubectl get pod ... imageID`** vì runtime có mutation/pull/platform resolution.
- **Unit test Go** không thay **runtime test** với read-only rootfs/cap drop và memory limit.
- **`trivy image`** không thay **Cosign signature verification** hoặc producer identity approval.
- **Signed OCI digest** không thay **PSA Restricted**; image được ký vẫn có thể bị yêu cầu chạy privileged.
- **PSA deny** không chứng minh unsigned image bị chặn bởi image verifier nếu fixture có hai violations.
- **`kubectl apply --dry-run=client`** không đưa request qua actual server-side admission.
- **Một CI release thành công** không chứng minh old token đã revoke hoặc affected Pods đã được thay.

### 20.4. Phân loại failure có ý nghĩa vận hành

Một test có thể **FAIL chức năng nhưng PASS một guardrail** (ví dụ unsigned image bị chặn đúng nhưng rollout không còn replicas vì GitOps vẫn trỏ image đó). Ngược lại, một app có HTTP 200 nhưng imageID không khớp signed digest là **supply-chain failure** cần HOLD. Báo cáo nên có nhiều chiều `functional_result`, `security_result`, `availability_result` và `evidence_confidence`, không ép thành một emoji xanh.

### 20.5. Conditions để không làm hỏng hệ thống trong test

Không “test” bằng cách chạy image rủi ro đã biết, tạo Pod `--privileged` trên production, mount host `/etc`/Docker socket, sử dụng tokens thật để xem logs có leak, ngắt registry/CA trên cluster đang dùng hoặc build untrusted PR bằng signing key. Dùng **synthetic data, static audit, controlled local Docker daemon, server-side dry-run sandbox, mocked failure modes và platform-supplied sanitized evidence**.

## 21. Thang đánh giá bài thực hành và các trạng thái trung gian

### 21.1. Rubric tham khảo 100 điểm

| Hạng mục | Trọng số | Bằng chứng đạt yêu cầu |
| --- | ---: | --- |
| Phân tích Dockerfile ban đầu và threat model | 15 | Chỉ rõ từng rủi ro, blast radius và control tương ứng |
| App/test fixture và functionality | 15 | Source/Go tests, expected 200/404/405, graceful shutdown plan |
| Dockerfile/build context hardened | 20 | Digest-pinned builder, explicit COPY, multi-stage, scratch/non-root/no secret |
| Runtime restrictions và positive controls | 15 | Image config, read-only/cap-drop/no-new-privileges, loopback health + evidence |
| Scanner/SBOM, signature/provenance | 15 | DB/tool versions, digest/issuer verification, findings/exception |
| Kubernetes Pod Security/admission | 10 | Hardened Pod fixture, isolated signed/unsigned/privileged cases with denial source |
| Audit/reporting và incident response | 10 | Evidence matrix, correct INCONCLUSIVE handling, credential/image incident tabletop |
| **Tổng** | **100** | Không tự cộng PASS cho phần chưa thực hiện |

**Điều kiện khóa:** Nếu có **critical failure** như raw secret trong artifact, unreviewed mutable builder, production image unsigned được admit trái policy, hoặc Pod privileged được phép trái policy, **không promote release** dù tổng điểm cao. Điểm trên phục vụ đánh giá **bài học**, không thay risk acceptance của tổ chức. Một học viên không có Docker/Kubernetes access vẫn có thể đạt điểm phần static/tabletop, nhưng **không được ghi đã pass integration tests**.

### 21.2. Hai tầng kết quả cần báo riêng

**Academic exercise status:** đã trình bày đúng mô hình, tạo fixtures và phân tích expected vs observed.  
**Technical runtime validation status:** đúng máy/cluster/registry policy và test đã chạy, có output/versions/digests/audit. Một bài nộp có thể **hoàn chỉnh học thuật** trong lúc các integration tests là `NOT_RUN` do môi trường không được cấp.

### 21.3. Nếu một tool chưa cài

Không tải installer tùy ý hoặc xin cluster-admin để đạt điểm. Ghi `PRECONDITION_FAILED` với tool/version thiếu, dùng static analysis/tabletop tương ứng và đề xuất steps cho platform owner. Tránh dùng “installed” làm bằng chứng “scan ran”; scanner DB có thể stale, executable có thể là fake binary hoặc policy không hoạt động.

### 21.4. Nếu test inconclusive

| Tình huống | Status đúng | Hướng xử lý |
| --- | --- | --- |
| Builder ref placeholder chưa thay | PRECONDITION_FAILED | Xin exact supported pinned digest |
| Không có quyền Docker daemon | NOT_AUTHORIZED | Chỉ static lab, không mount socket/privileged |
| Registry pull hoặc signature lookup lỗi | INCONCLUSIVE | Check issuer/registry/cert, owner re-test |
| Scanner vulnerability DB stale | INCONCLUSIVE | Update từ trusted source, ghi DB timestamp |
| Kubernetes namespace không có image verifier | NOT_APPLICABLE/FAIL_COVERAGE tùy requirement | Ghi absence và risk owner |
| Unsigned fixture bị RBAC deny | INCONCLUSIVE_FOR_SIGNATURE | Dùng approved test actor trong sandbox |
| Positive signed Pod bị PSA deny | FAIL/PRECONDITION_FAILED | Kiểm fixture/schema/PSS mode/reason |
| Local app process crash | FAIL_FUNCTIONAL | Sửa code/health checks, không nới privileges |
| ImageID khác index digest | INCONCLUSIVE trước khi map child manifest | Dùng OCI registry/runtime metadata giải thích |
| Credential old chưa revoke được | PARTIAL_CONTAINMENT | Escalate issuer owner, keep incident open |

### 21.5. Khi nào được trình bày “hoàn thành”?

Đối với các phần lab có quyền, người học nộp **artifact source, outputs thực tế, image config, scanner/SBOM links, signature/admission evidence nếu có, môi trường/version/digest và limitations**. Đối với các phần chưa chạy, ghi `NOT_RUN` không làm mờ. Đối với release thực tế, security/CI/SRE owners phải ký phê duyệt, và một finding critical không thể được “hợp thức hóa” bằng bảng điểm khóa học.

## 22. Ngộ nhận khi gia cố Dockerfile và cách kiểm chứng

| Ngộ nhận hoặc shortcut | Vì sao không đúng | Bằng chứng/đối sách |
| --- | --- | --- |
| “`docker build` trả 0 nghĩa image an toàn.” | Build success chỉ chứng minh build instruction chạy xong | Tests, scan, provenance, runtime/admission |
| “`FROM golang:latest` luôn có bản vá mới nhất.” | Mutable tag đổi không kiểm soát và có thể stale | Reviewed digest + scheduled updates |
| “Pin digest một lần là xong suốt đời.” | Pinned base vẫn có CVE về sau | Re-scan và update digest theo vòng đời |
| “FROM có tên official thì không cần verify provenance.” | Registry/builder/trust paths vẫn có nguy cơ | Trusted registry/signer/source builder |
| “`COPY . .` tiện và không có rủi ro nếu repo private.” | Build context có thể chứa secrets/logs/cache | `.dockerignore` allowlist + explicit COPY |
| “`RUN rm .env` xoá vĩnh viễn secret khỏi image.” | File có thể còn ở layer/cache trước | Không đưa secret vào context/layers từ đầu |
| “`ARG TOKEN` là build secret an toàn.” | Args có thể lộ qua metadata/log/cache/provenance | BuildKit secret mount + trusted step |
| “`ENV TOKEN` bị ẩn khỏi Docker runtime.” | ENV được giữ trong image config/process env | SecretManager/runtime injection có lifecycle |
| “BuildKit secret mount bảo đảm không leak.” | Build command vẫn có thể in/copy secret | Audit build outputs, logs, cache, backend revoke |
| “Chuyển `COPY . .` vào builder stage là đủ.” | Builder stage/cache/CI vẫn có thể leak và runtime copy paths sai | Ignore rules, minimal COPY, stage graph review |
| “Multi-stage tự loại mọi malware.” | Code độc có thể được compile vào binary | Source review, trusted builder, tests |
| “`scratch` nghĩa không còn lỗ hổng.” | Static binary/Go stdlib vẫn có CVEs/bugs | Binary-aware scanner, patch/verify toolchain |
| “`scratch` luôn dùng được cho mọi app.” | TLS/CA/libs/files/timezones có requirements | Choose minimal compatible trusted runtime |
| “Ứng dụng có `USER 65532` thì daemon không có đặc quyền.” | Image user khác daemon rootless, host namespaces | Runtime engine security + least privilege |
| “`USER` luôn được tôn trọng trong Kubernetes.” | Pod securityContext có thể override | Pod admission + actual runtime |
| “Root trong container chính là host root.” | User namespaces/capabilities/mounts tạo biên khác | Check engine and host access; don't assume equivalence |
| “Non-root nghĩa không thể bị RCE.” | Code có thể bị khai thác dưới UID không-root | Secure code, scanning, LSM, runtime monitoring |
| “`chmod -R 777` giải quyết mọi permission lỗi.” | Mở ghi cho tất cả users, tăng attack surface | Ownership tối thiểu, correct writable paths |
| “`EXPOSE 8080` là firewall.” | EXPOSE chỉ metadata về port | Bind loopback/NetworkPolicy/firewall |
| “Không có shell là không thể khai thác.” | Attack có thể thực thi binary/syscall không cần shell | Defense-in-depth, telemetry, least privilege |
| “JSON CMD luôn tốt dù gọi `sh -c`.” | Exec-form JSON vẫn có thể chủ đích chạy shell | Direct ENTRYPOINT binary, signal tests |
| “Có `--read-only` thì không cần kiểm mounts.” | Volumes và tmpfs vẫn có thể writable | Mount inventory, least-privilege paths |
| “Drop ALL caps làm mọi syscalls an toàn.” | Kernel attack surface/allowed syscalls vẫn có | Seccomp, AppArmor/SELinux, updates |
| “`no-new-privileges` tương đương seccomp.” | Một cấm nâng privileges, một hạn syscall surface | Tách controls, test PSS/runtime |
| “Trivy không thấy CVE = không có CVE.” | DB/data source/Go binary coverage có thể thiếu | DB freshness, tool coverage, risk review |
| “SBOM có một binary là đủ chứng minh mọi thành phần.” | Static-linked package detection có giới hạn | Tool/source provenance/cross-check |
| “Go không import modules thì không cần update compiler.” | Go stdlib/toolchain vẫn được vá CVE | Supported Go builder version |
| “Signature cryptographic valid = signer trusted.” | Unknown key/identity có thể ký đúng | Exact issuer/subject allowlist |
| “Signed image không thể chứa malicious code.” | Compromised builder/signer vẫn có thể ký | Provenance/source/IR windows |
| “Image local ID luôn là registry manifest digest.” | OCI config/manifest/index identities khác | Resolve registry subject by digest |
| “Tag `stable` là immutable vì quy ước tên.” | Có thể retag hoặc overwrite | Digest pin + registry immutability config |
| “Chỉ kiểm amd64 là đủ cho multi-arch.” | Index và child manifests có thể khác | Platform-by-platform trusted materials |
| “`imagePullPolicy: Always` bắt buộc image signed.” | Pull/resolve không tự verify signature | Cryptographic admission verifier |
| “PSA Restricted tự verify Cosign.” | PSA kiểm PodSpec, không kiểm OCI signer | Separate image signature policy |
| “PSA Restricted bắt `readOnlyRootFilesystem`.” | PSS Restricted không có requirement chung đó | Additional policy + runtime test |
| “Một Pod unsigned + privileged bị DENY chứng minh 2 controls.” | Một policy có thể che policy khác | Isolated negative fixtures |
| “RBAC Forbidden chứng minh unsigned Pod bị admission deny.” | Authorization có thể chặn trước admission | Source-specific denial evidence |
| “Server-side dry-run chạy image thật.” | Không persist/start container | Actual runtime test là bước khác |
| “Unit tests chứng minh source không có credential leak.” | Tests chỉ kiểm chức năng đã viết | Secrets scan/source audit/issuer controls |
| “Một all-deny webhook là security PASS.” | Cản cả workload hợp lệ và không phân loại | Signed positive + unsigned negative |
| “Deployment apply thành công nghĩa Pods ready.” | Controller Pod create có thể bị admission deny | ReplicaSet events/Pod statuses |
| “Scan image cũ rồi ký image mới vẫn hợp lệ.” | Subject digests khác nhau | Re-scan/re-sign exact artifact |
| “Tất cả `NOT_RUN` có thể ghi PASS nếu source code có vẻ đúng.” | Expected không phải observed | Chỉ đưa evidence đã thực thi |
| “Xóa tag compromised làm Pods đang chạy dừng.” | Registry không điều khiển running process | Runtime Pod imageID inventory/IR |
| “Thay pull Secret thì publisher PAT cũ tự revoke.” | Issuer registry xác minh PAT | Revoke at registry and negative test |
| “Rollback về image cũ luôn an toàn.” | Old digest/secret có thể vẫn compromised | Trusted rollback manifest và current policies |

## 23. Checklist hoàn thành thực hành tổng hợp

### 23.1. Kiểm threat model và scope

- [ ] Đã xác định đây là lab với một HTTP service Go **không chứa secret thật**.
- [ ] Đã tách image build, Docker daemon, CI builder, OCI registry, Kubernetes và backend identity thành các trust boundaries.
- [ ] Đã định nghĩa attack hypotheses: secret leak, mutable base, root default, writable filesystem, untrusted signer và privileged Pod.
- [ ] Đã chỉ ra asset owner, blast radius và điều kiện cần bảo vệ.
- [ ] Không thực thi Dockerfile rủi ro hay kéo image không rõ nguồn chỉ để demo.
- [ ] Không tự chạy `--privileged`/mount host sockets/hostPath trên Docker/Kubernetes.
- [ ] Nếu thiếu sandbox/permission, đã ghi chính xác `NOT_RUN`/`NOT_AUTHORIZED`.

### 23.2. Source và Dockerfile hardened

- [ ] `go.mod`/`main.go`/`main_test.go` có nội dung đúng và không có external dependencies.
- [ ] Unit tests kiểm `/healthz` 200, unknown route 404 và POST /healthz 405.
- [ ] Go builder version còn hỗ trợ và OCI ref pin **verified digest**; CI arg không bị PR untrusted override.
- [ ] `.dockerignore` deny-all/allowlist và `COPY` explicit tránh copy private files.
- [ ] Không có `COPY . .`, secret qua `ARG/ENV`, `chmod -R 777` hay `FROM :latest` trong hardened path.
- [ ] Multi-stage chỉ copy binary từ builder; không copy compiler/cache/secrets sang final.
- [ ] `CGO_ENABLED=0`, output binary đúng platform/arch và app không cần dynamic libs.
- [ ] `FROM scratch` hợp yêu cầu **HTTP demo**; app production có dependencies được đánh giá riêng.
- [ ] Final image có `USER 65532:65532` và exec-form `ENTRYPOINT ["/server"]`.
- [ ] Port là 8080 và ứng dụng không cần writable root filesystem.
- [ ] Signal handling cho graceful SIGTERM, có test phù hợp.

### 23.3. Build/secret/cache hygiene

- [ ] Build chạy dưới trusted isolated runner, không cho untrusted PR dùng signer/publisher secrets.
- [ ] Không có raw credentials trong source, image config, CI build args, logs hoặc artifacts.
- [ ] BuildKit `RUN --network=none` được sử dụng trong demo nếu builder hỗ trợ.
- [ ] Nếu app cần private dependencies, dùng secret manager/BuildKit secret mount có audit, không dùng `ARG TOKEN`.
- [ ] Cache isolation/retention và CI artifact access được review.
- [ ] `go.sum`/module checksum và dependency allowlist có nếu app thật thêm modules.
- [ ] Review builder image CVEs riêng với runtime image CVEs; không bỏ qua builder compromise.
- [ ] Build provenance ghi effective builder ref/digest, source revision và arguments.

### 23.4. Runtime hardening

- [ ] Local `docker build` trên sandbox đã PASS hoặc ghi precondition failure đúng.
- [ ] Image config `User` non-root, entrypoint trực tiếp, exposed port 8080.
- [ ] Container chạy `--read-only` và app healthz vẫn trả 200.
- [ ] Container chạy `--cap-drop=ALL` và `--security-opt=no-new-privileges`.
- [ ] Không chạy privileged, PID/network host namespaces hay mount Docker socket.
- [ ] Memory, CPU và PID limits được set/verified phù hợp lab.
- [ ] Không cần shell trong final `scratch` và negative test lỗi đúng reason (nếu chạy).
- [ ] Không sử dụng `docker exec printenv` hoặc dump image secrets.
- [ ] Runtime positive/negative tests có timestamp, tool version, expected/observed.
- [ ] Container lab được stop/cleanup, không để port 18080 mở ngoài loopback.

### 23.5. SBOM, vulnerability, signatures và admission

- [ ] Scanner/Syft/Trivy tool versions và vulnerability DB age được ghi.
- [ ] SBOM sinh cho exact image ID/digest, không cho một tag đã đổi sau scan.
- [ ] Findings CVE có component/stage/reachability/patch/owner, không suppress không có lý do.
- [ ] Secret scan có redacted results; bất kỳ credential thật lộ đã được issuer revoke/rotate.
- [ ] OCI manifest/index và platform child digests được giải quyết chính xác.
- [ ] Final release digest đã được trusted signer/issuer/subject verify nếu chính sách yêu cầu.
- [ ] Provenance ghi source/builder identity; signer trust không mặc định “any valid key”.
- [ ] Kubernetes PodSpec dùng runAsNonRoot, runAsUser, seccomp RuntimeDefault, drop ALL và no escalation.
- [ ] Readonly rootfs được app test; không gán nhầm nó là PSS Restricted requirement.
- [ ] Không mount ServiceAccount token cho demo không gọi Kubernetes API.
- [ ] Signed/hardened positive Pod pass admission sandbox, nếu có policy/test environment.
- [ ] Unsigned/hardened negative bị **image verifier** deny trong sandbox, không phải RBAC.
- [ ] Signed/privileged hoặc hostPath negative bị **PSA** deny trong sandbox.
- [ ] Running Pod imageID được map approved digest sau rollout thực tế, nếu có.
- [ ] Existing Pods, init/sidecars, Jobs và controller templates được tính trong compliance scope.

### 23.6. Evidence/IR/closure

- [ ] Bài báo cáo có đầy đủ paths, source revision, builder/image IDs, versions và environment.
- [ ] Mọi test có **expected, observed, source, PASS/FAIL/INCONCLUSIVE/NOT_RUN**.
- [ ] Lab JSONL có 15 records, 9 PASS/2 FAIL/4 INCONCLUSIVE nếu đã thực chạy.
- [ ] Release decision là HOLD khi một critical gate fail dù đa số tests pass.
- [ ] Tabletop IR mô tả revoke token ở issuer, image digest block, running Pod inventory và clean rebuild.
- [ ] Evidence không chứa raw tokens/keys/customer data, lưu trong restricted store.
- [ ] Sự khác nhau giữa static report và live integration evidence đã được trình bày.
- [ ] Người chấm/owner xác nhận các phần thực sự chạy; không gắn `PASS` cho placeholders.
- [ ] Các ngoại lệ risk được ký duyệt, có expiry, compensating controls và kế hoạch kiểm lại.
- [ ] Có lịch nâng base/compiler/dependencies và regression tests sau mỗi lần cập nhật.

### 23.7. Gói nộp tối thiểu

```text
Required:
  - reviewed-vulnerable-dockerfile-analysis.md (analysis only)
  - Dockerfile.secure
  - .dockerignore
  - go.mod, main.go, main_test.go
  - security-control-to-test matrix
  - results with explicit NOT_RUN for unsupported steps
Optional when authorized:
  - redacted unit/build/runtime outputs
  - SBOM file link and scanner/DB version record
  - OCI digest and signature verification attestation
  - sandbox Kubernetes dry-run denial records
  - approved runtime Pod imageID reconciliation report
Never include:
  - .env or real API tokens
  - private signing keys, kubeconfig or registry PAT
  - raw production process environment
  - Docker daemon socket or host filesystem dump
```

## 24. Câu hỏi tự đánh giá và đáp án diễn giải

### Câu 1. Tại sao `FROM golang:latest` không phải lựa chọn tốt cho release có thể kiểm toán?

**Đáp án:** `latest` là tag mutable; cùng Dockerfile ở hai thời điểm có thể resolve thành base khác, thay compiler/dependencies và kết quả quét. Dùng **trusted builder version còn hỗ trợ + verified digest** được quản trị trong CI, đồng thời chủ động nâng digest sau scan/patch. Pin digest không làm base cũ hết CVE.

### Câu 2. Vì sao `COPY . .` nguy hiểm ngay cả khi source repo private?

**Đáp án:** Directory có thể chứa `.env`, keys, build artifacts, Git history hoặc logs. Docker context/layers/cache/CI có thể giữ dữ liệu đó. `.dockerignore` allowlist và `COPY` explicit files là defense-in-depth, nhưng không tự xóa secrets đã có trong Git history hoặc đã bị gửi đi trước.

### Câu 3. Có thể truyền production PAT qua `ARG` rồi xóa ở final stage?

**Đáp án:** Không khuyến nghị. Build arg/provenance/history/logs/caches có thể tiết lộ PAT tùy workflow; `ENV` lưu credential trong image config. Nếu thực sự cần private dependencies, dùng approved BuildKit secret/SSH forwarding trong trusted build step, hạn quyền và audit outputs; nếu credential đã lộ, **revoke/rotate ở issuer**.

### Câu 4. Multi-stage giảm risk gì và không giảm risk gì?

**Đáp án:** Nó giảm runtime image artifacts khi chỉ copy binary/config bắt buộc từ builder, tránh chuyển compiler/package manager/source vào final. Nhưng source code độc, compromised builder, malicious static binary hoặc leaked token trong compiled code vẫn có thể đi vào final image. Cần source review, isolated build, vulnerability/secret scanning và provenance.

### Câu 5. Vì sao demo dùng `scratch` nhưng một ứng dụng Java/Python không nhất thiết dùng được?

**Đáp án:** Demo Go binary build với `CGO_ENABLED=0`, không cần interpreter/dynamic libs/CA bundles. Java/Python và các app TLS client có runtime dependencies. Chọn minimal supported runtime image, chỉ giữ thư viện/CA/locale/timezone thực sự cần; không dùng scratch làm mục tiêu giả.

### Câu 6. `USER 65532:65532` có chứng minh Pod thực tế chạy non-root không?

**Đáp án:** Không hoàn toàn. Image config đặt default nhưng Docker/Kubernetes runtime có thể override. Kiểm `Config.User`, Pod `securityContext.runAsUser/runAsNonRoot`, admission policy và actual runtime identity theo scope. Non-root cũng không thay daemon rootless, seccomp, capabilities hay patching.

### Câu 7. Tại sao không thêm BusyBox vào image scratch chỉ để debug?

**Đáp án:** Nó tăng attack surface và làm lệch mục tiêu minimal runtime. Debug bằng stdout/stderr logs, telemetry/tracing hoặc approved ephemeral debug container theo PSS/RBAC khi thật sự cần. Thiếu shell giúp giảm một công cụ bị lạm dụng, nhưng không chứng minh workload miễn nhiễm RCE.

### Câu 8. `EXPOSE 8080` có làm container chỉ nhận request trên loopback không?

**Đáp án:** Không. `EXPOSE` chỉ image metadata. Trong local lab, Docker `-p 127.0.0.1:18080:8080` giới hạn published port vào loopback theo engine; trong Kubernetes, Service/Ingress/NetworkPolicy/CNI quyết định đường mạng. Ứng dụng bên trong đang listen trên `:8080` (mọi interface container).

### Câu 9. `--read-only` có đảm bảo không file nào ghi được không?

**Đáp án:** Nó khóa writable layer của root filesystem nhưng các volumes/tmpfs mounts khác có thể vẫn writable. Một process còn có thể ghi qua socket/network hoặc backend. Vì demo không có volume mount và app không ghi file nên health test dưới `--read-only` là một positive check quan trọng; production app cần inventory mounts.

### Câu 10. Vì sao không đưa API token vào image để làm secret-scan negative fixture?

**Đáp án:** Không bao giờ dùng token thật để tạo evidence vì scanner, Docker layers, CI logs hay registry sẽ trở thành nguồn leak. Nếu cần validate scanner, dùng **synthetic marker không dùng được** trong một file sandbox do owner phê duyệt; không publish artifact hoặc source chứa marker nếu quy định không cho. Secret scanner cũng có false negatives; khi token thật lộ, phải revoke ở backend.

### Câu 11. Final image không có package manager có thể còn lỗ hổng không?

**Đáp án:** Có. Binary/Go stdlib/dependencies và kernel/runtime có thể có CVEs; scanner có thể không nhận diện hết components trong static binary. Ghi Go compiler version, vulnerability DB freshness, SBOM completeness caveats và runtime mitigations.

### Câu 12. Một SBOM của local tag có dùng trực tiếp làm bằng chứng cho image đã push không?

**Đáp án:** Chỉ khi đã liên kết được với **exact artifact subject digest** của image được push và chứng minh không có thay đổi giữa các bước. Local image ID, remote OCI manifest digest và multi-arch index digest có semantics khác; dùng registry/CRI metadata để reconcile. Không gắn SBOM của image A cho image B chỉ vì cùng tag.

### Câu 13. Signature của image từ bất kỳ key nào cũng được chấp nhận?

**Đáp án:** Không. Policy phải xác minh exact digest, signer key/cert identity, issuer/subject, approved CI builder và required attestations. Một attacker có thể ký image độc bằng key của chính họ; cryptographic validity không bằng authorized publisher.

### Câu 14. Image được ký có thể deploy với `privileged:true` không?

**Đáp án:** Chữ ký không giới hạn runtime privileges. Nếu PSA Restricted đang enforce trên app Namespace, Pod privileged phải bị deny; ký image không làm exception. Dùng image signed positive khi test privileged-only negative để **không nhầm với image verifier denial**.

### Câu 15. Tại sao `kubectl create --dry-run=server` trả Forbidden chưa chứng minh PSA hay signer policy?

**Đáp án:** RBAC có thể từ chối create Pod trước admission; schema errors, Namespace missing, registry timeout cũng có thể làm request fail. Phải đọc **denial source/reason, policy revision và actor scope**; có signed/hardened positive control và isolated negative fixtures.

### Câu 16. Một Pod được admit nhưng chưa có `status.containerStatuses[].imageID` có nghĩa gì?

**Đáp án:** Có thể Pod chưa scheduled, image chưa pull, chưa start hoặc runtime status chưa cập nhật. Admission chỉ xác nhận API request theo rules; nó không chứng minh binary đã chạy. Cần Pod events, runtime imageID, node architecture, readiness/SLO và resolver tới OCI index/manifest.

### Câu 17. Nếu builder digest không pin nhưng unit tests và security scan đều PASS, release có an toàn?

**Đáp án:** Provenance/builder identity vẫn chưa đạt. Same source có thể build bằng compiler khác; scanner kết quả gắn image được quét nhưng trust của builder chưa rõ. Policy có thể **HOLD** cho đến khi builder image được pin, re-build và revalidate. Đừng biến thiếu provenance thành “minor warning” nếu risk tier bắt buộc nó.

### Câu 18. Vì sao một negative shell test trả nonzero chưa đủ chứng minh image không có shell?

**Đáp án:** Nonzero có thể vì daemon không chạy, image không tìm thấy, permission denied hoặc registry lỗi. Cần positive kiểm image có thể start và đọc diagnostic cho `/bin/sh` missing. Không chạy untrusted image thật để thử.

### Câu 19. Một DB credential lộ trong Dockerfile và đã bị xóa khỏi Git HEAD thì sự cố đóng được chưa?

**Đáp án:** Chưa. Credential cũ có thể còn trong Git history, layers, caches, logs, registry hoặc thiết bị attacker. IR cần xác định verifier DB, revoke/rotate old credential, distribute new to consumers, kiểm sessions, rebuild trusted digest, kiểm runtime Pods và preserve evidence.

### Câu 20. Tại sao không nên ghi `PASS` cho bài test Kubernetes khi không có sandbox?

**Đáp án:** Bài mới chỉ mô tả fixtures/expected decisions, chưa chạy thực tế. Ghi `NOT_RUN` và trình bày kiến thức giải thích; khi platform cung cấp sandbox có policy/verifier và đúng permissions, mới lấy server-side dry-run evidence. Không đòi cluster-admin hoặc chạy privileged Pod thật để đạt điểm.

### Câu 21. Nếu app cần ghi file tạm, có nên bỏ `readOnlyRootFilesystem`?

**Đáp án:** Ưu tiên tạo **`emptyDir`/tmpfs/ephemeral storage giới hạn ở path cần ghi**, đúng permissions, lifecycle và quota. Root filesystem còn lại vẫn read-only. Không bật `chmod -R 777` toàn app hoặc mount writable host directory. Test positive functionality và negative unexpected write paths nếu có sandbox.

### Câu 22. Khi được yêu cầu build đa kiến trúc, cần kiểm gì thêm?

**Đáp án:** Build provenance theo platform, Go GOOS/GOARCH/CGO, image index và child manifests, supported base digests cho từng arch, SBOM/signature subject semantics, actual Pod imageIDs/node runtime. Chữ ký của index và child manifests không mặc định có cùng đối tượng; phải theo policy cụ thể.

### Câu 23. Khi nào một exception cho CVE chưa có bản vá có thể được chấp nhận?

**Đáp án:** Khi có owner/approval, exploitability/reachability analysis, compensating controls (non-root, seccomp, NetworkPolicy, rate limit), exposure data, deadline, monitoring và kế hoạch cập nhật khi fix có sẵn. “CVE nằm trong builder” không tự là lý do bỏ qua nếu CI runner và signing pipeline có thể bị ảnh hưởng.

### Câu 24. Vì sao cần tách học thuật và triển khai thật?

**Đáp án:** Học viên có thể hiểu đầy đủ và viết chính xác test cases mà không có quyền Docker/registry/Kubernetes. **Đánh giá kiến thức** có thể PASS; **đánh giá security control đang hoạt động trên một cluster** thì chỉ PASS khi có evidence executed ở đúng môi trường, version và scope. Trộn hai loại dẫn tới báo cáo an toàn sai lệch.

## 25. Tài liệu chính thức, giới hạn theo phiên bản và hướng mở rộng

### 25.1. Dockerfile/BuildKit và bảo mật runtime

1. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): cú pháp `FROM`, `ARG`, `ENV`, `COPY`, `USER`, `ENTRYPOINT`, `RUN --network` và multi-stage instructions.
2. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): cách copy artifact giữa builder/runtime stages.
3. [Docker — Build context and .dockerignore](https://docs.docker.com/build/concepts/context/#dockerignore-files): ignore syntax, precedence và context scope.
4. [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit secret mounts/SSH forwarding và lưu ý bảo vệ credentials.
5. [Docker — Building best practices](https://docs.docker.com/build/building/best-practices/): base images, pinning và maintainability.
6. [Docker — Container run reference](https://docs.docker.com/reference/cli/docker/container/run/): resource limits, `--read-only`, `--cap-drop`, publish port, user và process runtime.
7. [Docker Engine — Security](https://docs.docker.com/engine/security/): Linux namespaces, capabilities, daemon authority, rootless/user namespaces và bảo vệ Docker Engine.

### 25.2. Go source/runtime và modules

8. [Go — Module reference](https://go.dev/ref/mod): `go.mod`/`go.sum`, module semantics và dependency verification.
9. [Go — Go command](https://pkg.go.dev/cmd/go): `go build`, `go test`, `-trimpath`, build env và build outputs.
10. [Go — net/http](https://pkg.go.dev/net/http): `ServeMux`, HTTP Server, `ReadHeaderTimeout`, `Shutdown` và route patterns (phụ thuộc Go version).
11. [Go — os/signal](https://pkg.go.dev/os/signal): `signal.NotifyContext`, SIGTERM handling và graceful shutdown.
12. [Go — Security](https://go.dev/security/): Go toolchain/stdlib vulnerabilities và supported security fixes. Không suy `go.mod` minimum version là toolchain được hỗ trợ.

### 25.3. Image supply chain, SBOM và signing

13. [OCI — Image Format Specification](https://github.com/opencontainers/image-spec/blob/main/spec.md): OCI manifest, config, descriptors/layers và digest identity.
14. [OCI — Image Index Specification](https://github.com/opencontainers/image-spec/blob/main/image-index.md): multi-platform index và child manifests.
15. [OCI — Distribution Specification](https://github.com/opencontainers/distribution-spec/blob/main/spec.md): registry distribution, manifest/digest references và content-addressing.
16. [Sigstore Cosign — Verify](https://docs.sigstore.dev/cosign/verifying/verify/): cryptographic signature verification, issuer/keyless subject policies và OCI artifact signatures.
17. [SLSA specification](https://slsa.dev/spec/): source/build provenance, attestation và trusted builder boundaries.
18. [Syft — Software Bill of Materials](https://github.com/anchore/syft): SPDX/CycloneDX export và component inventory.
19. [Trivy — Vulnerability and misconfiguration scanner](https://trivy.dev/): scan capabilities, DB lifecycle và result semantics; flags phụ thuộc version.
20. [SPDX](https://spdx.dev/) và [CycloneDX](https://cyclonedx.org/): các mô hình SBOM có semantics/schema riêng.

### 25.4. Kubernetes deployment và admission

21. [Kubernetes — Configure Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): UID/GID, capabilities, `allowPrivilegeEscalation`, seccomp và filesystem options.
22. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted/Privileged rules **theo Kubernetes minor version**.
23. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): `enforce/audit/warn`, policy version pinning và exemptions.
24. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): tags/digests, imagePullPolicy, kubelet caching và platform selection.
25. [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): authentication/authorization/admission boundaries và built-in plugins.
26. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): Pod ingress/egress control và CNI enforcement dependency.
27. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret storage/projection và env/volume update semantics; không hardcode secrets trong image.

### 25.5. Threat model, secrets và incident response

28. [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): security hardening checklist; verify applicability theo runtime.
29. [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle, rotation, auditing và access controls.
30. [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final): khung ứng phó sự cố và phối hợp cybersecurity risk management, bảo toàn evidence/containment/recovery.

### 25.6. Cách dùng nguồn tài liệu khi học với tool/version mới

- **Không copy blindly:** Dockerfile BuildKit features, Go compiler flags, Kubernetes PSS, image verification policy schemas và Trivy/Syft output thay theo versions. Pin tool versions và ghi rõ trong test report.
- **Đừng bịa image digest:** lấy chính xác từ approved registry/source policy; một reference có `sha256:...` giả có thể giúp offline parsing nhưng không thể pull hoặc verify signature.
- **Không ghép trust roots tùy tiện:** Cosign key-based/keyless verification có issuer/subject/certificate/trust material riêng. Chính sách “any signer” không đáp ứng yêu cầu publisher identity.
- **Không thay lab bằng environment exploration:** nếu không có Kubernetes sandbox hoặc Docker daemon được phép, tiếp tục static/tabletop; không thử các lệnh privileged, đọc Secrets hoặc thay Namespace labels.
- **Tách sign-off:** học viên xác nhận đã học/đã chạy lab; platform/security owners xác nhận security controls của cluster/registry/CI đang hoạt động. Hai quyết định không hoán đổi.

## Kết luận

Bài thực hành **“Gia cố image ứng dụng từ Dockerfile còn nhiều rủi ro”** kết nối toàn bộ công việc của `DEVSECOPS_CONTAINER_SECURITY` trong một đường đi rõ ràng: **nhận diện Dockerfile không an toàn → định nghĩa threat model → tạo ứng dụng/test fixture sạch → giảm build context và bỏ secrets khỏi layers → multi-stage với trusted builder pin digest → final image tối giản non-root → chạy read-only/cap-drop/no-new-privileges → tạo SBOM và triage CVEs → xác minh OCI digest/signature/provenance → kiểm Kubernetes Pod Security và image admission → theo dõi runtime/ứng phó sự cố**.

**Một image nhỏ không tự là image an toàn; một image được ký không tự là Pod an toàn; một Pod được admit không tự chứng minh binary đã chạy đúng digest.** Người học cần kiểm từng trust boundary với **positive và negative controls độc lập**, ghi tool/DB/kernel/policy versions, phân biệt sai chức năng với thiếu permission/registry outage, và nộp evidence đúng source. Nếu một bước chưa thực hiện hoặc không đủ điều kiện, ghi **`NOT_RUN`/`INCONCLUSIVE`** thay vì tự tạo kết quả PASS. Nếu một control bắt buộc FAIL, **giữ release ở trạng thái HOLD** và xử lý nguyên nhân trước khi promote.

Trong tất cả bài lab, **không chạy Dockerfile rủi ro, không mount Docker socket/host filesystem, không tạo privileged Pod thật, không dùng secrets production và không tắt admission policies để làm test pass**. Kết quả đáng tin nhất là một ứng dụng vẫn hoạt động sau hardening và **mỗi lớp phòng vệ đều có bằng chứng kiểm chứng được trong phạm vi đã được phê duyệt**, không phải chỉ một bảng dấu tích màu xanh.
