# Bảo vệ artifact trung gian cùng nhật ký build

Trong mô-đun **DEVSECOPS_CONTAINER_SECURITY**, bảo mật container được xem xét xuyên suốt vòng đời **build → phân phối → chạy workload**: thiết kế image, quét lỗ hổng, tạo SBOM, bảo vệ registry, giới hạn đặc quyền Linux, quản lý secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Ở chương **Bảo mật build**, có một điểm thường bị đánh giá thấp: một image cuối cùng sạch không có nghĩa là **artifact trung gian** và **nhật ký build** đã an toàn.

Quá trình build có thể sinh ra mã nhị phân chưa phát hành, gói cài đặt, source map, báo cáo kiểm thử, dữ liệu chẩn đoán, file cấu hình tạm, layer/cache của image và log từ công cụ CI. Một số dữ liệu trong đó chứa thông tin nội bộ, đường dẫn hệ thống, cấu trúc dependency, kết quả kiểm tra bảo mật hoặc thậm chí thông tin xác thực bị ghi nhầm. Chúng thường được lưu tại **builder, runner CI, kho lưu artifact, registry cache và hệ thống log**, với thời hạn và quyền truy cập khác nhau.

Mục tiêu bài học là thiết kế quy trình **chỉ giữ và phát hành những gì cần thiết**, đồng thời làm cho kết quả build có thể kiểm chứng và truy vết mà không để lộ dữ liệu nhạy cảm.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân loại artifact trung gian, artifact phát hành, cache và nhật ký build theo mức độ nhạy cảm.
2. Mô tả các đường rò rỉ từ workspace CI, multi-stage build, BuildKit cache, artifact upload và log.
3. Thiết kế Dockerfile chỉ đưa output cần thiết sang image cuối, đồng thời hiểu giới hạn của multi-stage build.
4. Áp dụng nguyên tắc giới hạn quyền, phạm vi chia sẻ và thời gian lưu trữ cho artifact/log.
5. Thiết lập quy trình build/log an toàn trong CI; kiểm tra nội dung image và thực hiện một lab xác minh bằng dữ liệu giả.
6. Biết cách xử lý khi phát hiện token hoặc dữ liệu nhạy cảm đã xuất hiện trong log hay artifact.

## 1. Artifact trung gian và nhật ký build là gì?

**Artifact** là dữ liệu được tạo ra hoặc xử lý trong quá trình build. Cần tách hai khái niệm:

- **Artifact trung gian:** chỉ phục vụ biên dịch, kiểm thử, phân tích hoặc đóng gói; thường không cần phân phối tới môi trường chạy.
- **Artifact phát hành:** output được chọn và kiểm chứng để phát hành như binary, image OCI, manifest, SBOM hoặc attestation phù hợp với chính sách.

Không phải mọi artifact đều là file nằm trong thư mục `dist/`. Các layer của stage build, cache của compiler/package manager, snapshot của hệ thống CI và file đính kèm trong các job cũng có thể giữ lại dữ liệu.

| Vị trí / loại dữ liệu | Ví dụ | Đường lộ thường gặp | Hướng bảo vệ |
| --- | --- | --- | --- |
| Workspace runner CI | `.env`, file cấu hình, binary tạm, test fixture | Upload nhầm cả thư mục, runner dùng lại, backup không kiểm soát | Dùng runner cô lập; allowlist file upload; tránh tạo secret file |
| Stage trung gian của Dockerfile | mã nguồn, compiler, report debug, dependency | `COPY --from` quá rộng, cache của builder, build output debug | Copy đúng output; hạn chế giữ stage/cache; kiểm tra image cuối |
| Layer/cache build | kết quả `RUN`, filesystem snapshot, dữ liệu cache compiler | Chia sẻ builder/cache registry sai quyền; ghi credential xuống layer | Không ghi credential; cache được phân quyền và có vòng đời |
| Artifact CI | log test, coverage, core dump, source map, gói nén | Artifact được tải về bởi người không cần quyền; link công khai hoặc tồn tại quá lâu | Phân loại; lọc nội dung; mã hóa/lưu giữ có hạn |
| Build log và job log | stdout/stderr, lệnh shell, lỗi registry, đường dẫn | `set -x`, verbose HTTP, in biến môi trường, log tập trung | Không in secrets; quyền đọc, masking, retention, quét trước lưu |
| Metadata phát hành | image labels, SBOM, provenance, manifest | Chứa đường dẫn, URL nội bộ, tên package riêng tư | Kiểm tra trường metadata và giới hạn quyền phân phối |

**Ví dụ thực tế:** Pipeline Go dùng token tải module riêng tư, biên dịch server, chạy kiểm thử và đẩy image. Nếu `go env` hoặc một script debug in credential ra stdout, dù image cuối không có token thì log CI vẫn có thể giữ token đó. Nếu bước upload chạy với `path: .`, file `.env` và báo cáo nội bộ trong workspace có thể bị đóng gói thành artifact CI. Cả hai đều là sự cố bảo mật của giai đoạn build.

## 2. Lập bản đồ vòng đời dữ liệu build

Đừng chỉ hỏi “image cuối có gì?”. Cần xác định **ai tạo dữ liệu**, **nơi lưu**, **ai đọc được**, **bao lâu mới xóa** và **cơ chế kiểm chứng**.

```mermaid
flowchart LR
    A["Source và dependency"] --> B["Runner / workspace CI"]
    B --> C["BuildKit / build stages"]
    C --> D["Image cuối"]
    C --> E["Builder cache"]
    B --> F["Report / artifact trung gian"]
    C --> F
    B --> G["stdout, stderr, build logs"]
    C --> G
    D --> H["Registry / môi trường deploy"]
    F --> I["CI artifact store"]
    G --> J["CI logs / logging backend"]
    E --> K["Cache local hoặc cache exporter"]
```

Trong sơ đồ, **H, I, J và K là những nơi lưu trữ độc lập**. Xóa file ở container cuối không đồng nghĩa xóa bản sao trong artifact store, log backend hoặc cache. Các vị trí lưu trữ này cũng có thể có ACL, chính sách retention và cơ chế sao lưu riêng.

Một bản kiểm kê tối thiểu nên ghi:

| Câu hỏi | Ví dụ cần trả lời |
| --- | --- |
| Tài sản nào được tạo ra? | `server`, `coverage.out`, `test-results.xml`, image OCI, cache |
| Nhạy cảm ở mức nào? | Public, nội bộ, hạn chế; có chứa secret hoặc dữ liệu cá nhân không? |
| Nơi nào lưu? | Runner, builder, artifact store, registry, object storage, log backend |
| Ai được xem/tải? | Lập trình viên, CI service account, nhóm bảo mật, bên ngoài |
| Cần giữ bao lâu? | Thời gian debug ngắn, thời gian phát hành, hoặc theo chính sách kiểm toán |
| Kiểm tra phát hiện rò rỉ bằng gì? | Secret scanning, kiểm tra danh sách file, image inspect, audit log |

Không gán cùng một thời hạn lưu giữ cho mọi loại dữ liệu. Ví dụ, binary phát hành có thể cần giữ lâu để phục vụ rollback, còn một bản dump lỗi có chứa trạng thái bộ nhớ cần được xét duyệt chặt chẽ và lưu ngắn hơn.

## 3. Mô hình đe dọa và nguyên tắc thiết kế

### Các đối tượng và kịch bản cần xét

1. **Người đọc log hoặc artifact CI:** có quyền truy cập build nhưng không nên thấy secret của môi trường hoặc dự án khác.
2. **Pull request không đáng tin cậy:** mã được sửa trong PR có thể khiến lệnh build, test hoặc post-install script in dữ liệu, truy cập mạng hoặc chép dữ liệu sang output.
3. **Builder hoặc runner dùng chung:** cache và workspace từ nhiều job có thể tồn tại trên cùng máy; cần kiểm soát cô lập, tài khoản và cleanup.
4. **Người có quyền tải cache hoặc artifact:** có thể tải bản sao chứa file nhạy cảm dù không được cấp quyền trực tiếp vào hệ thống chứa secret.
5. **Bên có thể chỉnh sửa artifact:** có thể thay binary hoặc báo cáo nếu kho lưu trữ không có kiểm soát tính toàn vẹn và tính xác thực.

### Sáu nguyên tắc bảo vệ

- **Giảm dữ liệu:** chỉ sinh, copy, upload và lưu những file thật sự cần.
- **Cô lập:** tách job có secret khỏi mã không tin cậy; tách quyền builder/cache theo dự án và mức độ nhạy cảm.
- **Đặc quyền tối thiểu:** tài khoản CI chỉ có quyền đọc dependency hoặc ghi artifact cần thiết; người xem log không tự động được tải mọi artifact.
- **Giới hạn thời gian:** dùng credential ngắn hạn, runner tạm, artifact/log có retention cụ thể và chính sách xóa khi hết hạn.
- **Bảo vệ khi lưu và truyền:** kết nối có xác thực/TLS; mã hóa lưu trữ, kiểm soát ACL và audit truy cập theo nền tảng.
- **Toàn vẹn và truy vết:** ghi nhận version, commit, digest, nguồn build, người/phần mềm phát hành; xác minh checksum/chữ ký khi cần.

**Quy tắc quan trọng:** Không coi “redact sau khi đã ghi log” là giải pháp chính. Nên chặn secret ngay từ nơi phát sinh; bước masking/quét chỉ giúp giảm thiểu nếu sơ suất.

## 4. Bảo vệ artifact ở Dockerfile và BuildKit

### 4.1 Multi-stage build và nguyên tắc copy có chọn lọc

Dockerfile nhiều stage cho phép dùng toolchain trong stage biên dịch nhưng chỉ đưa kết quả cần thiết vào image chạy. Ví dụ với dự án Go có `go.mod`, `go.sum` và `./cmd/server`:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.26-alpine AS build
WORKDIR /src

COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -buildvcs=false -o /out/server ./cmd/server

FROM gcr.io/distroless/static-debian12:nonroot AS runtime
WORKDIR /
COPY --from=build --chown=65532:65532 /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

Ở đây, image chạy chỉ nhận `/out/server`. Toolchain, mã nguồn, thư mục `/root/.cache` và báo cáo trung gian không được copy một cách chủ động sang runtime stage. `USER 65532:65532` giới hạn quyền tiến trình chạy trong image cuối. Ví dụ dùng binary Go tĩnh (`CGO_ENABLED=0`), giả định cấu trúc dự án phù hợp; trong hệ thống thật nên pin base image bằng digest đã được thẩm định, đồng thời có quy trình cập nhật.

**Không copy cả thư mục build khi không biết nó chứa gì**:

```dockerfile
# Tránh nếu /src có cả source, file cấu hình nội bộ và báo cáo
# COPY --from=build /src /app

# Ưu tiên allowlist output
COPY --from=build /out/server /server
```

Hãy kiểm tra các file `coverage`, `*.map`, `*.log`, `*.test`, `*.pem`, `*.key`, `.env` và cấu hình cloud/registry trước khi cho phép đóng gói. Source map có thể cần thiết để debug nhưng phải được quyết định có chủ đích, chẳng hạn lưu riêng với ACL phù hợp thay vì mặc nhiên phát hành cùng website/image.

### 4.2 Giới hạn dữ liệu trong build context

`.dockerignore` giảm lượng file gửi vào context và nguy cơ Dockerfile `COPY . .` vô tình mang theo dữ liệu riêng tư:

```gitignore
.git
.env
.env.*
**/*.pem
**/*.key
**/id_rsa
**/.npmrc
secrets/
reports/
coverage/
tmp/
node_modules/
*.log
```

Danh sách này là ví dụ; điều chỉnh theo cấu trúc dự án. Nếu bản build thật sự cần một trong các file trên, cần thiết kế cách cấp an toàn, không xóa quy tắc một cách tùy tiện. `.dockerignore` không phải chính sách truy cập của kho mã nguồn: vẫn cần `.gitignore`, review secret scanning và quyền repository.

### 4.3 Không biến secret thành file trong layer

Một lỗi nghiêm trọng là viết secret vào `RUN` rồi xóa ở `RUN` sau:

```dockerfile
# SAI: secret có thể tồn tại trong layer/cache và bị lộ qua log/history
ARG ACCESS_TOKEN
RUN printf '%s' "$ACCESS_TOKEN" > /tmp/token
RUN rm /tmp/token
```

Việc xóa ở layer mới không bảo đảm loại bỏ dữ liệu đã ghi trong layer trước. Với BuildKit, hãy chuyển secret qua mount tạm thời **cho đúng bước cần dùng**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23 AS fetch
COPY scripts/fetch-private.sh /usr/local/bin/fetch-private.sh

RUN --mount=type=secret,id=artifact_token,required=true \
    sh /usr/local/bin/fetch-private.sh /run/secrets/artifact_token
```

Ví dụ build khi biến môi trường `ARTIFACT_TOKEN` đã được secret store/CI cấp an toàn:

```bash
docker buildx build \
  --secret id=artifact_token,env=ARTIFACT_TOKEN \
  -t example/internal-app:dev \
  --load .
```

Script phải đọc token từ file mount mà **không in nội dung, header Authorization hay URL chứa token** ra log hoặc ghi token vào artifact. Secret mount không tự giải quyết hành vi của script chạy bên trong mount; script vẫn có thể sao chép dữ liệu ra output. Khi cần SSH, dùng `RUN --mount=type=ssh` với agent phù hợp thay vì `COPY` private key.

### 4.4 Hiểu đúng ranh giới cache

Cần phân biệt ba nơi:

| Loại cache | Ví dụ | Lưu ý |
| --- | --- | --- |
| **Cache layer/snapshot của builder** | Kết quả filesystem của bước `COPY`, `RUN` | Có thể chứa output nhạy cảm do lệnh cố ý ghi; quản lý quyền builder và cleanup |
| **Cache mount trong lệnh RUN** | `RUN --mount=type=cache,target=/root/.cache/go-build` | Có thể tồn tại trên builder giữa các lần build; không dùng để cất credential |
| **Cache export/import** | `--cache-to type=registry,...`; `--cache-from` | Phạm vi công bố phụ thuộc exporter/mode; phải xem cache như artifact có ACL và retention |

Ví dụ export cache để tăng tốc:

```bash
docker buildx build \
  --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=min \
  --cache-from type=registry,ref=registry.example.com/team/app:buildcache \
  -t registry.example.com/team/app:1.0.0 \
  --push .
```

`mode=min` thường xuất những layer cần cho image kết quả, giảm phạm vi so với `mode=max` (có thể xuất thêm layer trung gian). **Đây không phải cam kết không rò rỉ:** nếu layer được xuất có dữ liệu nhạy cảm thì chúng vẫn có thể bị lộ. Không tự động bật `mode=max` hoặc chia sẻ cache giữa nhiều nhóm khi chưa xét quyền truy cập, dữ liệu trong stage và vòng đời của cache. Một số cache mount có cách lưu khác cache layer và không nhất thiết được exporter đưa lên registry; vẫn phải bảo vệ builder nơi chúng tồn tại.

## 5. Bảo vệ nhật ký build tại nguồn

Log cần đủ thông tin để chẩn đoán lỗi nhưng không được trở thành nơi lưu trữ credential. Những giá trị có thể vô tình xuất hiện gồm token/API key, SSH private key, cookie, header HTTP, signed URL, biến môi trường, nội dung file cấu hình, đường dẫn nội bộ, danh tính người dùng và kết quả quét bảo mật.

### 5.1 Câu lệnh và hành vi dễ gây rò rỉ

| Không nên làm trong job có secret | Vì sao nguy hiểm | Cách thay thế |
| --- | --- | --- |
| `set -x` hoặc `bash -x` quanh lệnh có credential | Shell trace in lệnh sau khi mở rộng biến | Chỉ dùng `set -eu`, tắt trace khi thao tác nhạy cảm |
| `env`, `printenv`, `cat .env` để debug | In nguyên văn môi trường/file secret | Kiểm tra sự tồn tại bằng `test -n` / `test -s`; không in giá trị |
| `curl -v`, in header HTTP | Có thể lộ Authorization hoặc signed URL | Bật log tóm tắt không chứa header/payload; rà soát lỗi từ client |
| `echo "token=..."`, token literal trên dòng lệnh | Lộ ra stdout, script trace, history hoặc metadata | Dùng secret mount/stdin/file descriptor theo công cụ |
| Upload `*.log`, `reports/**` không kiểm tra | Log/report có thể mang credential hoặc dữ liệu cá nhân | Allowlist file đã lọc, phân loại trước khi upload |
| Dựa hoàn toàn vào CI masking | Masking có thể bỏ sót token đã biến đổi/encode/cắt khúc | Chặn in secret, kiểm tra output, giới hạn người xem |

**Ví dụ shell an toàn ở mức cơ bản** (không bật trace, chỉ xác nhận file có tồn tại):

```sh
set -eu
if [ ! -s /run/secrets/artifact_token ]; then
  printf '%s\n' 'Build credential is unavailable' >&2
  exit 1
fi

# Script tự chịu trách nhiệm giữ kín credential trong request và stdout/stderr.
./scripts/fetch-private.sh /run/secrets/artifact_token
printf '%s\n' 'Private artifact fetch completed'
```

Nếu cần log nguyên nhân thất bại, nên in **mã lỗi, tên bước và ID tương quan không nhạy cảm**. Tránh ghi response body của API hoặc toàn bộ HTTP request khi chưa đánh giá nội dung. `--progress=plain` của BuildKit chỉ hiển thị log build chi tiết hơn; nó không tự in secret mount, nhưng sẽ hiển thị mọi thứ mà lệnh bên trong chủ động ghi ra stdout/stderr.

### 5.2 Quy tắc lưu trữ và truy cập log

- Hạn chế quyền đọc log theo dự án/nhóm. Người chỉ có quyền chạy job không nhất thiết cần quyền xem mọi log lịch sử.
- Đặt retention theo phân loại dữ liệu và nhu cầu điều tra; log từ build có credential hoặc dữ liệu nhạy cảm cần chính sách nghiêm hơn.
- Mã hóa đường truyền tới log backend, kiểm soát quyền lưu trữ và ghi audit truy cập khi nền tảng hỗ trợ.
- Không ghi bí mật vào nhãn job, tên artifact, build argument, branch name hay metadata dùng để tìm kiếm công khai.
- Quét dấu hiệu secret trong log và artifact ở môi trường tin cậy; khi có match, chỉ báo vị trí/loại phát hiện đã che dữ liệu, tránh in chính token vào log của bước quét.
- Nếu gửi log sang SIEM hay hệ thống quan sát tập trung, áp dụng quy tắc scrub trước khi lưu và đánh giá ai có quyền truy vấn.

**Log và quyền truy vết là hai yêu cầu có thể dung hòa:** lưu `run ID`, commit, builder ID (nếu phù hợp), digest artifact, trạng thái và thời điểm; không cần lưu nguyên văn credential để có bằng chứng một build đã chạy.

## 6. Thiết kế artifact upload trong CI

Khi dùng CI, bước upload thường là nơi dữ liệu từ workspace chuyển sang kho lưu trữ có tuổi thọ và quyền truy cập khác với runner.

### 6.1 Allowlist đường dẫn thay vì upload cả workspace

Trong một dự án Go, giả sử pipeline chỉ cần công bố binary `server` và file checksum. Ví dụ GitHub Actions sau minh họa lựa chọn file rõ ràng, xác minh checksum và retention ngắn:

```yaml
name: Build curated release artifact
on:
  push:
    branches: [main]

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-go@v5
        with:
          go-version-file: go.mod

      - name: Build release binary
        shell: bash
        run: |
          set -euo pipefail
          mkdir -p release
          CGO_ENABLED=0 go build -trimpath -o release/server ./cmd/server
          (cd release && sha256sum server > SHA256SUMS)

      - name: Verify selected files
        shell: bash
        run: |
          set -euo pipefail
          (cd release && sha256sum -c SHA256SUMS)
          test -s release/server

      - name: Upload only approved outputs
        uses: actions/upload-artifact@v4
        with:
          name: server-${{ github.run_id }}
          path: |
            release/server
            release/SHA256SUMS
          if-no-files-found: error
          retention-days: 3
```

Đây là ví dụ cho dự án Go có `./cmd/server`; lệnh build không tải dependency từ nguồn riêng tư nếu chưa cấu hình xác thực phù hợp. `retention-days: 3` chỉ là con số minh họa và còn bị giới hạn bởi chính sách của tổ chức/repository. Trong môi trường quản trị chặt, pin action bằng commit SHA đã thẩm định. Nếu cần giữ quyền thực thi file Unix khi download artifact, cân nhắc đóng gói vào `tar` trước khi upload vì một số cơ chế lưu artifact không giữ nguyên mode của file.

Tránh cấu hình đại loại:

```yaml
# KHÔNG khuyến nghị: upload không kiểm soát cả workspace
- uses: actions/upload-artifact@v4
  with:
    name: debug-everything
    path: .
```

Phải xem quyền download artifact của hệ thống CI, kể cả hành vi khi build chạy từ branch/PR, action bên thứ ba và khả năng chia sẻ link. Không chạy bước có quyền truy cập secret nhạy cảm trên code thay đổi từ nguồn chưa được tin cậy.

### 6.2 Quản lý tính toàn vẹn và nguồn gốc

Checksum giúp phát hiện thay đổi khi so sánh với **giá trị tham chiếu đáng tin cậy**:

```bash
cd release
sha256sum server > SHA256SUMS
sha256sum -c SHA256SUMS
```

Nếu kẻ tấn công sửa được **cả binary lẫn SHA256SUMS**, checksum riêng lẻ không chứng minh được ai tạo artifact. Với chuỗi cung ứng có yêu cầu cao, cần ký artifact/image hoặc phát hành attestation về nguồn gốc build, lưu digest trong hệ thống có quyền cập nhật được kiểm soát và xác minh ở bước deploy. SBOM/provenance mang lại khả năng kiểm toán, nhưng chính metadata có thể chứa danh sách package riêng tư, URL, đường dẫn hoặc thông tin hạ tầng cần phân loại.

Đối với image OCI, ưu tiên phát hành và tham chiếu bằng **digest** thay vì chỉ dựa vào tag có thể thay đổi. Tính xác thực, nguồn gốc và nội dung không nhạy cảm là các điều kiện độc lập: ký một artifact có chứa secret không làm secret trở nên an toàn.

### 6.3 Chính sách vòng đời của artifact

| Nhóm | Chính sách gợi ý | Điểm xác minh |
| --- | --- | --- |
| Binary/image phát hành | Kho lưu có ACL, bảo vệ sửa/xóa, provenance/digest; giữ theo yêu cầu rollback | Digest khớp bản deploy, được phát hành từ pipeline được phép |
| Báo cáo test/coverage | Chỉ upload phần thực sự phục vụ review, hạn chế người xem và thời hạn | Không chứa nội dung request, credentials hoặc dữ liệu cá nhân không cần thiết |
| Core dump, trace, source map nội bộ | Lưu vùng hạn chế nếu thật sự cần; thời hạn ngắn, audit download | Quét thông tin nhạy cảm trước khi cấp quyền truy cập |
| Cache builder/package | Cô lập theo dự án/độ tin cậy; quy trình dọn cache và chống cache poisoning | Không chứa token được ghi thành file; kiểm soát cache export |
| Build/job logs | Đủ dữ kiện điều tra nhưng đã lọc; quyền đọc và retention phù hợp | Không có token trong stdout/stderr, không có secret ở tên trường |

Không mặc định rằng cơ chế auto-expire của CI xóa ngay mọi bản sao: log, cache registry, backup và hệ thống xuất báo cáo có thể có chính sách khác. Nếu yêu cầu xóa có thời hạn, phải kiểm tra riêng từng nơi lưu.

## 7. Thực hành: chỉ phát hành output được chọn và kiểm tra log

Lab này dùng **dữ liệu giả**, không cần tài khoản registry riêng tư. Môi trường: Docker có Buildx/BuildKit và shell Bash/Linux hoặc WSL; cần truy cập được base image Alpine lần đầu. Thực hiện trong một thư mục thử nghiệm riêng. Mục tiêu là:

1. Tạo một file nội bộ trong build stage nhưng không đưa vào image chạy.
2. Cấp một secret giả bằng BuildKit mount, không ghi nó vào log/layer.
3. Kiểm tra file và secret không tồn tại trong runtime stage; quét log build bằng mẫu giả.

### Bước 1 — Tạo Dockerfile thử nghiệm

```bash
mkdir -p artifact-log-lab
cd artifact-log-lab
cat > Dockerfile <<'EOF'
# syntax=docker/dockerfile:1
FROM alpine:3.23 AS build

RUN --mount=type=secret,id=demo,required=true \
    test -s /run/secrets/demo \
    && mkdir -p /export /work \
    && printf '%s\n' 'release-ok' > /export/result.txt \
    && printf '%s\n' 'internal-only-qa' > /work/diagnostics.txt

FROM alpine:3.23 AS runtime
COPY --from=build /export/result.txt /app/result.txt
USER 65534:65534
CMD ["cat", "/app/result.txt"]
EOF
```

Tạo dữ liệu giả và cấu hình giới hạn build context:

```bash
printf '%s\n' 'LAB_FAKE_CREDENTIAL_NOT_REAL' > demo-token.txt
chmod 600 demo-token.txt

cat > .dockerignore <<'EOF'
demo-token.txt
lab-build.log
.git
*.env
EOF
```

`demo-token.txt` không được gửi trong context nhờ `.dockerignore` nhưng được truyền có chủ đích qua `--secret src=...`. Secret chỉ xuất hiện trong `RUN` đầu tiên của stage build và mã Dockerfile không in giá trị đó. File `/work/diagnostics.txt` có nội dung nội bộ vô hại để minh họa artifact trung gian có thể tồn tại trong build stage/cache.

### Bước 2 — Build và kiểm tra không rò vào log

```bash
if ! docker buildx build \
  --no-cache \
  --secret id=demo,src=./demo-token.txt \
  --progress=plain \
  --load -t artifact-log-lab:local . > lab-build.log 2>&1; then
  printf '%s\n' 'FAIL: Docker build failed; inspect local lab log' >&2
  exit 1
fi

if grep -q 'LAB_FAKE_CREDENTIAL_NOT_REAL' lab-build.log; then
  printf '%s\n' 'FAIL: marker found in build log' >&2
  exit 1
else
  printf '%s\n' 'PASS: no fake credential marker in build log'
fi
```

Vì lab dùng token **giả** nên có thể quét log bằng cách này. **Không** lưu toàn bộ log có nguy cơ chứa credential thật vào thư mục workspace rồi upload lên CI. Trong môi trường thật, công cụ quét nên chạy trong vùng tin cậy và chỉ báo kết quả đã che nội dung. Nếu build thất bại, xem các dòng lỗi cần thiết của `lab-build.log` mà không in giá trị nhạy cảm; chỉ đánh dấu PASS khi lệnh build có exit code thành công.

### Bước 3 — Kiểm tra image cuối

```bash
docker run --rm artifact-log-lab:local

docker run --rm artifact-log-lab:local sh -c \
  'test ! -e /work/diagnostics.txt &&
   test ! -e /run/secrets/demo &&
   grep -qx release-ok /app/result.txt'

docker image inspect artifact-log-lab:local --format '{{json .Config.Env}}'
docker history --no-trunc artifact-log-lab:local
```

**Kết quả mong đợi:** container in `release-ok`; kiểm tra tồn tại trả exit code 0; hai file `/work/diagnostics.txt` và `/run/secrets/demo` không có trong filesystem container cuối. Image config/history không mang giá trị secret giả.

Lưu ý giới hạn của kiểm chứng: `docker history` của image cuối và việc kiểm tra filesystem runtime **không chứng minh** builder cache, registry cache, CI artifact store hoặc log backend đã sạch. Stage trung gian có thể vẫn tồn tại trong cache của builder, và file do script ghi vào layer có thể nằm ở đó. Bài lab chủ yếu xác nhận ranh giới output và việc không chủ động in mẫu giả.

### Bước 4 — Thử lỗi có kiểm soát

Build lại nhưng cố tình **không cấp** secret:

```bash
docker buildx build --no-cache --load -t artifact-log-lab:missing .
```

Build cần thất bại tại `RUN --mount=type=secret,id=demo,required=true`. Đây là cơ chế *fail closed* tránh âm thầm chạy thiếu input xác thực. Thử tưởng tượng bổ sung `COPY --from=build /work /work` vào runtime stage: file `/work/diagnostics.txt` sẽ xuất hiện và kiểm tra không tồn tại ở bước 3 phải phát hiện được sự thay đổi đó.

Sau lab, xóa `demo-token.txt` và `lab-build.log` của **thư mục thử nghiệm** theo quy trình dọn dẹp cục bộ; không đẩy chúng vào repository. Với builder dùng chung, việc dọn cache cần theo chính sách của đội quản trị, không tự ý xóa cache của dự án/người khác.

## 8. Kiểm tra bổ sung cho pipeline thực tế

Lab chứng minh một trường hợp cụ thể. Với ứng dụng thật, nên đặt các bước kiểm tra trước khi publish artifact/image:

| Kiểm tra | Thao tác | Điều kiện đạt |
| --- | --- | --- |
| Inventory output | Liệt kê file trong `dist/`, `release/`, `reports/` trước upload | Chỉ còn file được duyệt; không có file ẩn, backup hoặc dump không cần thiết |
| Secret scan | Quét binary, image filesystem, artifact, log đã gom tại vùng tin cậy | Không có phát hiện rò rỉ chưa xử lý; không in match nguyên văn vào log |
| Dockerfile review | Xem `COPY`, `ADD`, `ARG`, `ENV`, `RUN`, `--secret` | Không dùng build arg chứa secret; copy từ stage có chọn lọc |
| Cache review | Xem cấu hình builder, `cache-to`, `cache-from` và quyền registry | Không phát tán cache trung gian nhạy cảm ngoài nhóm tin cậy |
| CI permissions | Xem token, trigger PR, quyền runner và người được tải artifact/log | Ít quyền; không cấp secret cho workflow/mã không đáng tin |
| Artifact integrity | Hash output, gắn commit/build ID, ký/xác minh theo yêu cầu | Bản đưa sang deploy được xác minh từ nguồn tin cậy |
| Retention | Kiểm tra thời gian lưu artifact, log, builder/registry cache và backup | Phù hợp chính sách và có chủ sở hữu quản lý |

Đừng chỉ dùng tìm kiếm chuỗi thông thường rồi kết luận “không có secret”: credential có thể bị mã hóa base64, bị chia nhỏ, xuất hiện dưới dạng URL ký sẵn hoặc nằm trong binary. Dùng các công cụ chuyên dụng (phát hiện mẫu và entropy) kết hợp review kết quả, vẫn giới hạn việc xuất hiện của giá trị tìm thấy trong log.

### Một cổng kiểm soát gợi ý trước publish

```mermaid
flowchart TD
    A["Build / test"] --> B["Kiểm kê output"]
    B --> C{"Có file không được phép?"}
    C -- "Có" --> X["Fail và xử lý"]
    C -- "Không" --> D["Quét secret và đánh giá metadata"]
    D --> E{"Có phát hiện chưa xử lý?"}
    E -- "Có" --> X
    E -- "Không" --> F["Xác minh digest / provenance"]
    F --> G{"Chính sách quyền và retention đạt?"}
    G -- "Không" --> X
    G -- "Có" --> H["Publish artifact / image"]
```

Thông thường nên chạy những kiểm tra này trước khi đẩy lên kho có người dùng rộng hơn. Với hệ thống không thể kiểm tra toàn bộ byte trước publish, cần nêu giới hạn, thu hẹp quyền truy cập và có cơ chế thu hồi nhanh.

## 9. Xử lý sự cố nếu log hoặc artifact đã lộ dữ liệu

Giả sử một pipeline in nhầm token truy cập registry vào log và còn tải lên một file debug có chứa token. Cách xử lý không dừng ở việc xóa một dòng log:

1. **Cô lập nguồn lộ:** dừng hoặc sửa job/script tạo output, tắt quyền chia sẻ của artifact/link liên quan và giới hạn quyền xem log theo chức năng hệ thống.
2. **Vô hiệu hóa credential:** thu hồi/xoay token ngay theo mức độ rủi ro; nếu là khóa có quyền rộng, phối hợp với chủ sở hữu hệ thống để cấp lại quyền tối thiểu.
3. **Xác định phạm vi lưu trữ:** kiểm tra log job, log tập trung, artifact CI, image/layer, cache builder, cache registry, backup và các bản tải xuống đã được ghi nhận. Xóa ở một nơi không bảo đảm bản sao khác đã biến mất.
4. **Đánh giá truy cập và hành vi lạm dụng:** xem audit log, lần tải artifact, lệnh dùng credential và hoạt động registry trong khoảng thời gian liên quan.
5. **Làm sạch và tái phát hành:** sửa script/Dockerfile, build mới trong môi trường tin cậy, kiểm chứng output/log, thu hồi artifact bị ảnh hưởng và thay references đã phát hành khi phù hợp.
6. **Ghi nhận và phòng ngừa:** lập timeline, mô tả dữ liệu bị ảnh hưởng, bổ sung rule kiểm tra và quyền truy cập, cập nhật runbook; tuân theo quy trình thông báo của tổ chức nếu có dữ liệu nhạy cảm.

Khi thu thập bằng chứng phục vụ điều tra, đừng nhân bản token nguyên văn vào ticket, chat, ảnh chụp hay báo cáo. Dùng định danh đã che, hash hoặc fingerprint không tiết lộ nội dung và kho bằng chứng được cấp quyền.

## 10. Những hiểu lầm thường gặp

| Nhận định | Giải thích đúng |
| --- | --- |
| “Dùng multi-stage là tất cả artifact trung gian đã biến mất.” | Image cuối có thể tối giản, nhưng cache builder, workspace và CI artifact store có vòng đời riêng. |
| “Secret mount nghĩa là bất kỳ script nào cũng không thể làm lộ secret.” | Mount giảm khả năng tự ghi vào layer; script vẫn có thể in, gửi hoặc chép secret vào file. |
| “Xóa file ở `RUN` tiếp theo sẽ xóa khỏi mọi layer.” | Layer trước có thể còn lưu nội dung; dữ liệu phải được ngăn ghi ngay từ đầu. |
| “Log đã được mask nên chắc chắn an toàn.” | Masking có thể bỏ sót token bị biến đổi, URL ký, header hoặc bản sao trên log backend. |
| “Checksum chứng minh artifact do CI chính thức tạo.” | Checksum chỉ có giá trị khi điểm tham chiếu đáng tin; nguồn gốc cần cơ chế ký/attestation thích hợp. |
| “Chỉ cần cấu hình retention cho upload artifact.” | Job log, runner disk, cache, registry và backup cần xem xét độc lập. |
| “SBOM và provenance luôn có thể công khai.” | Metadata có thể bộc lộ package, URL và cấu trúc nội bộ; phải phân loại theo nội dung. |

## 11. Checklist áp dụng cho dự án DevSecOps

- [ ] Đã kiểm kê output của build và nơi lưu: runner, builder cache, CI artifact store, registry, log backend, backup.
- [ ] Đã phân loại artifact/log theo độ nhạy cảm và ghi rõ chủ sở hữu, ACL, retention.
- [ ] Dockerfile sử dụng multi-stage phù hợp, `COPY --from` theo allowlist; chỉ phát hành file cần thiết.
- [ ] `.dockerignore` chặn secret, file cấu hình cục bộ, report/dump không cần trong context.
- [ ] Build-time secrets được cấp tạm qua cơ chế phù hợp; không ghi vào `ARG`/`ENV`/layer, không in stdout/stderr.
- [ ] Không bật shell trace hay verbose HTTP khi thao tác có credential; log lỗi không lộ giá trị nhạy cảm.
- [ ] CI upload đúng danh sách file đã duyệt, kiểm tra nội dung trước upload; không mặc định đẩy toàn workspace.
- [ ] Builder/cache có quyền truy cập phù hợp; cache export/import đã đánh giá, nhất là layer trung gian.
- [ ] Artifact/image được gắn digest, build ID/commit và xác minh nguồn gốc theo yêu cầu; metadata được rà soát.
- [ ] Không cấp secret cho build từ mã không đáng tin; runner và CI service account chỉ giữ đặc quyền cần thiết.
- [ ] Secret scanning và kiểm chứng artifact được đưa vào pipeline; không in match nguyên văn ra log.
- [ ] Có quy trình thu hồi secret, thu hẹp quyền truy cập log/artifact và xác định bản sao khi xảy ra sự cố.

## Câu hỏi tự kiểm tra

1. Vì sao output đã bị xóa ở stage cuối vẫn có thể xuất hiện trong builder cache?
2. Sự khác nhau giữa `cache mount`, `cache layer` và `artifact CI` là gì?
3. Khi nào cần lưu source map hoặc report debug, và ai nên được quyền tải chúng?
4. Nếu không thấy token trong `docker history`, còn những nơi nào phải kiểm tra?
5. Trong tình huống token lộ trên log CI, vì sao cần thu hồi token ngay cả khi đã xóa log?
6. Làm thế nào thiết kế một cổng kiểm soát chỉ cho phát hành artifact đã kiểm tra và có nguồn gốc xác thực?

**Gợi ý trọng tâm:** bảo vệ artifact trung gian và nhật ký build là **kiểm soát toàn bộ đường đi của dữ liệu**, không chỉ làm cho image cuối nhỏ. Khi đầu ra được lựa chọn có chủ đích, secrets không bị ghi lại, cache/log được quản lý theo quyền và thời hạn, cùng kiểm chứng digest/provenance phù hợp, quá trình build tạo ra bằng chứng đáng tin cậy để tiếp tục quét, tạo SBOM, bảo vệ registry và triển khai workload an toàn.
