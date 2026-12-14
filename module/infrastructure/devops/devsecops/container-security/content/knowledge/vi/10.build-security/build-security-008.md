# Tính tái lập của bản build và đầu vào được cố định

> **Chương:** Bảo mật build  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Ngữ cảnh:** Bảo mật container trong suốt vòng đời build, phân phối và chạy workload. Bài này tập trung vào kiểm soát đầu vào build, giảm thay đổi không dự kiến của image và tạo bằng chứng để đối chiếu artifact trước khi phát hành lên registry. Các lớp image scanning, SBOM, bảo vệ registry, secrets, chính sách Pod/Kubernetes và giám sát runtime được dùng phối hợp ở những giai đoạn tiếp theo.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích *repeatable*, *reproducible*, *hermetic* và phân biệt **cùng hành vi**, **cùng nội dung file** với **cùng digest image**.
2. Liệt kê đầy đủ đầu vào tác động đến kết quả Docker/BuildKit build và chỉ ra rủi ro của tag, package version, Git branch hoặc URL có thể thay đổi.
3. Áp dụng pin theo digest/commit, lockfile có checksum, snapshot repository, cố định platform/toolchain và chính sách cập nhật có kiểm soát.
4. Nhận diện nguồn bất định: thời gian, random, thứ tự file, locale, UID/GID, đường dẫn, metadata của layer, mạng, cache và kiến trúc CPU.
5. Tự thực hành tạo bản build không tái lập, thay bằng đầu vào có thể kiểm chứng, đối chiếu nội dung đầu ra và lập checklist release.
6. Hiểu giới hạn bảo mật: một bản build tái lập vẫn có thể chứa mã độc; digest/lockfile giúp nhận diện thay đổi nhưng không thay thế xác thực nguồn, quét lỗ hổng, provenance và cô lập builder.

## 1. Vì sao tính tái lập là một đặc tính bảo mật?

Giả sử cùng một commit Git `f31a...` được build hôm nay và ngày mai. Hôm nay image hoạt động; ngày mai có thêm thư viện bị nhiễm độc vì bước `RUN apk add` hoặc `RUN npm install` tải phiên bản mới. Không ai sửa mã ứng dụng, nhưng artifact phát hành đã khác. Nếu không lưu dấu đầu vào, đội vận hành khó chứng minh *thứ gì thay đổi, thay đổi từ đâu, vì sao lại thay đổi*.

**Tính tái lập của bản build** là khả năng tạo ra đầu ra được xác định từ một tập đầu vào đã được mô tả đầy đủ. Trong DevSecOps, mục tiêu thực tế không chỉ là "build chạy lại thành công" mà còn là kiểm tra xem artifact có đúng là kết quả dự kiến của source, dependencies và quy trình đã phê duyệt hay không.

Có thể hình dung:

`ARTIFACT = Build(SOURCE, BASE, DEPENDENCIES, TOOLCHAIN, PLATFORM, BUILD_CONFIG, ENVIRONMENT, NONDETERMINISM)`

Nếu bất cứ biến nào có thể thay đổi ngoài dự kiến, quan hệ giữa commit và image bị suy yếu. Cache có thể che giấu sự thay đổi trong một lần build rồi để lộ ở lần build tiếp theo.

### 1.1. Ba mức mục tiêu cần phân biệt

| Mức kiểm chứng | Câu hỏi | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Lặp lại thành công / repeatable** | Cùng pipeline có build lại thành công và chạy đúng bài test không? | Cả hai lần đều trả HTTP 200 | Kết quả có thể dùng dependency khác; chưa chứng minh cùng artifact |
| **Nội dung đầu ra tái lập** | File cần phát hành có cùng checksum không? | `sha256sum /app/server` giống nhau ở hai build độc lập | File giống nhau không chứng minh metadata/layer/image giống nhau |
| **Image tái lập theo byte/digest** | Artifact OCI đã chuẩn hóa có cùng digest không? | Cùng digest manifest/layer/config theo cùng định dạng, platform và exporter | Yêu cầu kiểm soát metadata, timestamp, build tool và tùy chọn xuất artifact |

**Hermetic build** là build chỉ phụ thuộc vào các đầu vào đã khai báo/kiểm soát, hạn chế truy cập ngoài (đặc biệt mạng và filesystem không khai báo). Hermetic là một *biện pháp hỗ trợ* để đạt tính tái lập; nó không bảo đảm hai đầu ra giống nhau nếu bản thân công cụ còn dùng random hoặc timestamp không chuẩn hóa.

**Deterministic build** nghĩa là cùng một tập đầu vào và môi trường liên quan thì phép build cho cùng đầu ra. *Reproducible build* đòi hỏi có thể thực hiện lại điều đó trong điều kiện được mô tả, lý tưởng trên runner/builder độc lập. Nên dùng ba mức trong bảng làm tiêu chí chấp nhận rõ ràng, thay vì ghi chung chung "reproducible".

### 1.2. Tái lập có ích thế nào cho an ninh chuỗi cung ứng?

- **Phát hiện thay đổi ngoài kiểm soát:** hai builder nhận cùng đầu vào được xác minh nhưng tạo artifact khác nhau là tín hiệu cần điều tra.
- **Truy vết sự cố:** có thể tìm ra base image, package hoặc công cụ nào đã xuất hiện trong bản build chịu ảnh hưởng.
- **Khả năng kiểm toán:** từ commit và manifest phụ thuộc, nhóm khác có thể thử rebuild độc lập và so sánh.
- **Giảm rủi ro cập nhật ngầm:** việc nâng base image/dependency trở thành thay đổi có review, scan và phê duyệt rõ ràng.
- **Kiểm tra tính toàn vẹn của việc phân phối:** digest, chữ ký và provenance có thể kết nối artifact tới pipeline và nguồn đã phê duyệt.

**Giới hạn quan trọng:** nếu hai builder đều dùng *cùng dependency độc hại đã bị pin*, chúng có thể tạo ra cùng một image độc hại. Tái lập giúp xác minh tính nhất quán; **không** tự chứng minh mã an toàn hoặc người cung cấp là đáng tin.

## 2. Sơ đồ các đầu vào cần cố định

~~~mermaid
flowchart TD
    G["Git commit + submodule<br/>cây nguồn sạch"] --> B["Build có kiểm soát"]
    D["Dockerfile + build context<br/>ignore/named contexts"] --> B
    I["Base image theo digest<br/>registry và platform"] --> B
    P["Package lock + checksum<br/>repo/snapshot"] --> B
    T["Toolchain + BuildKit frontend<br/>phiên bản và cấu hình"] --> B
    E["SOURCE_DATE_EPOCH<br/>locale, timezone, UID/GID"] --> B
    X["Network, secrets, cache<br/>quyền và chính sách"] --> B
    B --> O["OCI image / artifact"]
    O --> H["Digest / SBOM / provenance"]
    H --> R["Registry và release gate"]
~~~

Từng mũi tên là một nơi có khả năng tạo ra sai khác hoặc bị thay đổi bởi tác nhân khác. Với image container, đầu vào không chỉ là `Dockerfile`. Cần ghi nhận đồng thời bối cảnh source, lệnh build, builder thực thi và các dữ liệu tải từ bên ngoài.

| Đầu vào | Tham chiếu dễ biến đổi | Cách cố định/ghi nhận | Lưu ý an ninh |
| --- | --- | --- | --- |
| Mã nguồn | Branch `main`, Git tag di chuyển, working tree chưa commit | Commit SHA đầy đủ, cây Git sạch; submodule commit; source archive checksum | Review commit và nguồn Git; hash không xác thực danh tính tác giả |
| Build context | Chạy build từ `.` nhưng có file tạo tạm, file secret, `COPY . .` | Context tối thiểu, `.dockerignore`, danh sách `COPY` cụ thể | File ngoài ý muốn có thể lọt vào layer hoặc làm thay đổi digest |
| Base image | `FROM alpine:3.21` | `FROM alpine:3.21@sha256:<digest>`; ghi platform | Digest pin nội dung nhưng vẫn cần xác thực nguồn/khả năng bảo trì |
| Package ứng dụng | `npm install` không lock, `pip install foo>=1` | Lockfile, phiên bản cụ thể, checksum/integrity và install mode tôn trọng lock | Package registry là một trust boundary riêng |
| Gói hệ điều hành | `apt-get update` trên repo hiện tại, `apk add` theo nhánh hiện hành | Snapshot repository, mirror được quản lý, artifact checksum | Chỉ pin tên/phiên bản không đủ nếu gói cũ đã biến mất khỏi repo |
| Toolchain | Compiler `latest`, runner tự nâng Buildx/frontend | Toolchain container theo digest; ghi BuildKit/frontend/compiler version | Plugin, code generator hoặc script cài đặt cũng là code thực thi |
| Kiến trúc và hệ thống | Builder hôm nay AMD64, hôm sau ARM64 | `--platform`, kernel/CPU/cross-compile policy khi cần | Cùng tag đa kiến trúc có thể chọn image con khác |
| Thời gian/metadata | `date`, mtime, zip/tar entry order, UID/GID, locale | `SOURCE_DATE_EPOCH`, sort, timezone/locale cố định, chuẩn hóa metadata | Không đồng nhất cả khi logic ứng dụng không đổi |
| External URL/Git | `curl URL`, `git clone branch` | SHA-256 checksum, commit SHA, snapshot/vendoring, nguồn được phê duyệt | TLS bảo vệ đường truyền nhưng không khóa nội dung URL |
| Build args, env, secret | Dữ liệu từ CI hoặc người chạy build | Manifest tham số không bí mật, secret mount có phạm vi, kiểm soát quyền | Không ghi secret vào manifest công khai, logs hoặc `ARG` |
| Build cache, exporter | Cache chung, cache ref có thể ghi đè, exporter khác cấu hình | Cache riêng theo miền tin cậy, `--no-cache` khi kiểm chứng độc lập, ghi exporter | Cache hit không phải bằng chứng đầu vào cố định |

## 3. Cố định source và build context

### 3.1. Commit cố định khác với branch cố định

`git checkout main` phụ thuộc trạng thái nhánh tại thời điểm chạy. `git checkout <full-commit-sha>` xác định nội dung commit cụ thể (ngoại trừ phụ thuộc nằm ngoài Git). Với CI nhận mã từ Git, cần ghi nhận commit thực tế của checkout và tránh lấy thêm dữ liệu từ branch trôi nổi trong bước build.

~~~bash
# Chạy trong repo của ứng dụng cần build.
git rev-parse HEAD
git status --porcelain
git submodule status --recursive

# Nếu cần lấy source ngoài, chỉ dùng commit đã duyệt.
git clone https://git.example.org/team/library.git library
git -C library checkout <FULL_APPROVED_COMMIT_SHA>
~~~

`git status --porcelain` nên không cho thấy file sửa/không theo dõi ảnh hưởng đến build trong chế độ release. Đặc biệt, source đã được tạo trong bước trước của pipeline cần được khai báo là input có checksum thay vì âm thầm đưa vào context.

**Với submodule:** commit của repo cha tham chiếu gitlink, nhưng pipeline phải thực sự checkout đúng commit submodule; `git submodule update --init --recursive` và việc soát `git submodule status --recursive` giúp kiểm tra. Không tự coi nhánh mặc định của submodule là cùng một đầu vào.

### 3.2. Cố định nội dung context được gửi tới builder

Ví dụ repo ứng dụng Python có `src/` và `requirements.lock`, file `.dockerignore` theo cách allowlist:

~~~dockerignore
# Bắt đầu với context rỗng; chỉ cho phép file mà Dockerfile dùng.
*
!src/
!src/**
!requirements.lock
~~~

Dockerfile:

~~~dockerfile
COPY requirements.lock /work/requirements.lock
COPY src/ /work/src/
~~~

Nhờ vậy file `notes.txt`, `.env` hay file sinh bất chợt dưới root không đi vào context. Tuy nhiên **không thể kết luận toàn bộ build đã tái lập**: Dockerfile vẫn có thể download qua mạng, dùng named context, đọc secret mount hoặc tạo file theo thời gian. Nếu dùng Dockerfile-specific ignore file, phải kiểm tra file có ưu tiên áp dụng cho đúng Dockerfile.

Trước release, nên lưu **source commit**, **đường dẫn context**, **Dockerfile được chọn**, **danh sách named contexts**, **lệnh build thực tế** và **tham số không bí mật**. Đây là một phần manifest đầu vào, không cần tạo file riêng nếu pipeline đã lưu vào hệ thống provenance đáng tin.

## 4. Cố định base image và nguồn package

### 4.1. Tag image không phải cam kết nội dung

Hai lần chạy cùng `FROM python:3.13-slim` vào hai thời điểm có thể nhận các image khác nhau vì nhà phát hành cập nhật cùng tag để vá lỗi. Đây là hành vi bảo trì thường gặp, nhưng khiến release build nhận đầu vào ngầm biến đổi.

Đối chiếu:

~~~dockerfile
# Tham chiếu tag: thuận tiện nhưng nội dung có thể thay đổi.
FROM python:3.13-slim

# Cú pháp pin nội dung cho production (thay placeholder bằng digest thực).
# FROM python:3.13-slim@sha256:<APPROVED_FULL_DIGEST>
~~~

Lấy digest từ registry để review:

~~~bash
docker buildx imagetools inspect python:3.13-slim
~~~

Trong output, kiểm tra `Digest` của manifest/index. **Không chép tùy tiện** một digest vào hướng dẫn hoặc lấy digest từ nguồn không xác thực. Phải xác nhận tên registry/repository, quyền sở hữu nguồn, policy ký image nếu có và digest được phê duyệt. Cú pháp `tag@sha256:...` giúp người đọc hiểu phiên bản; **digest** là phần khóa nội dung được lấy, tag chỉ mang tính mô tả.

**Lưu ý đa kiến trúc:** digest trỏ tới *manifest list/OCI index* có thể bao gồm nhiều image theo platform. Cùng index digest không đồng nghĩa bytes của image `linux/amd64` và `linux/arm64` giống nhau. So sánh tái lập phải xác định **cùng platform**; có thể ghi cả index digest và child manifest digest khi cần kiểm toán chặt.

**Lưu ý cập nhật:** Pin digest quá lâu làm lỡ bản vá CVE. Quy trình đúng là bot/PR đề xuất digest mới, scan & kiểm thử, review, rồi ghi nhận lý do nâng cấp. Tái lập có nghĩa **cập nhật có chủ đích**, không phải đóng băng phụ thuộc vĩnh viễn.

### 4.2. Lockfile cần khóa cả phiên bản lẫn nội dung

| Hệ sinh thái | Thực hành | Sai lầm thường gặp |
| --- | --- | --- |
| npm | Commit `package-lock.json`; dùng `npm ci` trong CI | Dùng `npm install` làm thay lockfile trong build; bỏ qua integrity |
| pnpm/Yarn | Commit lockfile; chế độ frozen/immutable install phù hợp phiên bản tool | Dùng phiên bản package manager khác, hoặc cho tự cập nhật lock |
| Python/pip | Pin exact version với hash và `pip install --require-hashes`; khóa cả transitive dependency | Chỉ ghi `requests>=2`; thiếu hash cho dependency bắc cầu |
| Go | Commit `go.mod` và `go.sum`; ghi phiên bản Go; dùng nguồn module/checksum đáng tin | Nghĩ `go.sum` là danh sách hoàn chỉnh mọi điều kiện môi trường |
| Maven/Gradle | Khoá phiên bản plugin/dependency, dùng dependency verification và repository được duyệt | Dùng version range, snapshot mutable, plugin không pin |
| OS packages | Snapshot repo/mirror theo ngày và checksum, hoặc dùng base đã chứa gói được kiểm soát | `apt-get update` rồi `apt-get install foo` từ repo trôi nổi |

Ví dụ Node.js tối thiểu:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
CMD ["node", "src/index.js"]
~~~

`npm ci` từ chối tình trạng lockfile không khớp manifest và không tự cập nhật lockfile. Dẫu vậy Dockerfile trên vẫn **chưa đủ** để build theo digest vì base image `node:22-alpine` có thể đổi, npm CLI đi theo base, các lifecycle scripts có thể chạy và metadata chưa chuẩn hóa. Để đạt mức release, pin base theo digest và cố định môi trường cần thiết.

Ví dụ Python với các hash *do công cụ quản lý dependency sinh và kiểm chứng*:

~~~text
# requirements.lock (minh họa cấu trúc; không phải lockfile thực để copy chạy)
samplelib==1.2.3 \
    --hash=sha256:<CHECKED_HASH_FOR_THE_DISTRIBUTION>
~~~

~~~bash
python -m pip install \
  --require-hashes \
  -r requirements.lock
~~~

**Điều kiện:** Mọi gói cần cài, bao gồm các dependency bắc cầu, phải có phiên bản và hash hợp lệ; có thể cần nhiều hash cho các wheel/sdist khác nhau. Không tự chế hash. Nếu muốn hạn chế mạng, chuẩn bị wheelhouse/artifact repository đã kiểm chứng từ trước, sau đó dùng `--no-index --find-links` trong bước build.

### 4.3. Package OS và script tải từ mạng

~~~dockerfile
# KHÔNG tái lập đầy đủ nếu repo OS cập nhật giữa các lần chạy.
RUN apt-get update && apt-get install -y --no-install-recommends curl
~~~

Ngay cả `curl=7.x.y-z` cũng chưa đủ nếu repository không giữ lại bản cũ. Có thể dùng repository snapshot/mirror giữ bất biến và xác minh chữ ký index/metadata, hoặc xây một base image được quản lý, pin digest rồi chỉ cập nhật base bằng PR.

Với tarball hoặc binary tải trực tiếp qua HTTPS:

~~~dockerfile
# Minh họa kiểm tra checksum: thay URL và SHA thực đã được phê duyệt.
ARG TOOL_URL=https://downloads.example.org/tool/tool-v1.2.3.tar.gz
ARG TOOL_SHA256=<APPROVED_64_HEX_SHA256>
RUN set -eu; \
    wget -O /tmp/tool.tar.gz "$TOOL_URL"; \
    echo "$TOOL_SHA256  /tmp/tool.tar.gz" | sha256sum -c -; \
    mkdir -p /opt/tool; \
    tar -xzf /tmp/tool.tar.gz -C /opt/tool; \
    rm /tmp/tool.tar.gz
~~~

Đây là **mẫu minh họa**, không chạy cho đến khi thay URL và checksum bằng giá trị thực. Checksum phát hiện bytes bị thay; nó chỉ hữu ích nếu giá trị checksum được lấy qua quy trình tin cậy. `curl ... | sh` không kiểm nội dung trước khi thực thi, nên không phù hợp với mục tiêu này.

## 5. Loại bỏ sự bất định khỏi kết quả build

### 5.1. Nguồn bất định và cách xử lý

| Nguồn | Ví dụ gây sai khác | Cách chuẩn hóa/kiểm soát |
| --- | --- | --- |
| Đồng hồ | `RUN date > build.txt`; mã nhúng thời điểm compile | Chỉ dùng thời gian phát hành cố định, ví dụ `SOURCE_DATE_EPOCH` |
| Số ngẫu nhiên | `uuidgen`, `/dev/urandom` trong mã tạo artifact | Loại bỏ random khỏi artifact; seed cố định khi bài toán cho phép |
| Mtime file | File checkout/copy có timestamp khác | Chuẩn hóa timestamp khi pack/archive/export, không dùng mtime làm dữ liệu |
| Thứ tự file | Shell glob, `find`, tar/zip thứ tự không cố định | Sort danh sách file với locale cố định và pack theo thứ tự chuẩn |
| Locale/timezone | Định dạng ngày, collation, encoding | `TZ=UTC` và `LC_ALL=C`/locale được chuẩn hóa |
| UID/GID, permission | File trong layer có owner khác | `COPY --chown=...`, `--chmod`, chuẩn hóa umask và quyền ghi |
| Đường dẫn | Binary chứa `/home/runner-123/...` | Build trong đường dẫn chuẩn hoặc dùng compiler flags để xóa/remap path |
| Toolchain | Compiler/plugin tự nâng | Pin binary/container theo digest và ghi config |
| Kiến trúc | `uname -m`, native package khác CPU | Định rõ `--platform`, toolchain hỗ trợ multi-arch |
| Parallelism | Thứ tự link/file không ổn định | Chế độ deterministic của compiler/linker, sorting và kiểm chứng |
| OCI config/layer | Created time, archive entry metadata, build info | `SOURCE_DATE_EPOCH`, exporter hỗ trợ chuẩn hóa timestamp/metadata |
| Attestation/provenance | Dữ liệu run ID, thời điểm hoặc đường dẫn khác | So sánh đúng đối tượng: payload, image manifest, attestation riêng |

**`SOURCE_DATE_EPOCH`** là quy ước để công cụ tạo artifact sử dụng thời điểm cố định thay cho đồng hồ hiện tại. Ví dụ, dùng timestamp commit đã được duyệt hoặc một thời điểm release cố định. BuildKit có hỗ trợ các tính năng timestamp liên quan đến biến này, nhưng mức chuẩn hóa phụ thuộc Dockerfile frontend, exporter và phiên bản BuildKit; **không được mặc định mọi timestamp trong file và layer tự biến mất**. Compiler, tar/zip, test generator hoặc tool tự viết phải thực sự hỗ trợ hoặc nhận thời điểm cố định.

Một ví dụ chuẩn hóa metadata ngay ở Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
ARG SOURCE_DATE_EPOCH=1735689600
ENV TZ=UTC
WORKDIR /opt/app
COPY --chown=0:0 --chmod=0444 src/message.txt /opt/app/message.txt
RUN printf 'source_date_epoch=%s\n' "$SOURCE_DATE_EPOCH" > /opt/app/build-info.txt
~~~

Ví dụ chỉ minh họa **nội dung** đã được kiểm soát ở hai file đầu ra. Base ở đây vẫn dùng mutable tag; file nguồn và layer metadata cũng có thể cần chuẩn hóa thêm để có cùng digest image.

### 5.2. Đừng nhầm cache hit với khả năng tái lập

BuildKit có cơ chế cache hiệu quả. Nếu `RUN apt-get update` hoặc `RUN curl ...` đã có cache, một lần build có thể dùng kết quả cũ và trông như ổn định. Một runner mới hoặc build `--no-cache` có thể tải package khác.

Để kiểm chứng **độc lập**, có thể chạy build thứ hai trên builder tạm, không chia sẻ cache từ miền không tin cậy, với cùng input và phiên bản toolchain. Tuy nhiên, `--no-cache` chỉ ép chạy lại bước build; nó **không** tự khóa repository, network, đồng hồ hoặc base image.

Nếu dùng cache xuất chung, không cho PR không tin cậy quyền ghi cache sẽ được build release sử dụng. Kiểm soát cache là biện pháp bảo vệ tính toàn vẹn của môi trường build, dù cơ chế xác minh artifact cuối vẫn cần thiết.

## 6. Thực hành A — tạo và phát hiện build không tái lập

**Mục đích:** hai build từ cùng Dockerfile và context nhưng tạo một file khác nhau vì dùng random. Đây là bài thực hành an toàn; không cần secret thật và không push lên registry.

**Yêu cầu:** Docker Engine/Desktop, Buildx có thể build Linux container, shell Bash (Linux/macOS/WSL/Git Bash), tải được `alpine:3.21`. Chạy trong **thư mục lab riêng**, không chạy trên project hoặc workspace có credential. Các lệnh tạo file lab chỉ là hướng dẫn cho người học, không phải file nguồn của module này.

### Bước A1 — Chuẩn bị context nhỏ

~~~bash
mkdir -p reproducible-build-lab/src
cd reproducible-build-lab
printf 'Noi dung co dinh\n' > src/message.txt

cat > .dockerignore <<'EOF'
*
!src/
!src/**
!Dockerfile.*
EOF

cat > Dockerfile.random <<'EOF'
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN mkdir -p /artifact && head -c 16 /dev/urandom > /artifact/nonce.bin
COPY src/message.txt /artifact/message.txt
EOF
~~~

Chỉ `src/message.txt` và Dockerfile được phép từ context. Nhưng ngay trong `RUN`, builder tạo một số ngẫu nhiên mà nguồn không nằm trong danh sách đầu vào được cố định.

### Bước A2 — Build hai lần, bỏ cache

~~~bash
docker buildx build --no-cache --load --progress=plain \
  -f Dockerfile.random -t reproducible:random-a .

docker buildx build --no-cache --load --progress=plain \
  -f Dockerfile.random -t reproducible:random-b .

docker run --rm --entrypoint sha256sum reproducible:random-a \
  /artifact/nonce.bin /artifact/message.txt

docker run --rm --entrypoint sha256sum reproducible:random-b \
  /artifact/nonce.bin /artifact/message.txt
~~~

**Kỳ vọng:** hash của `message.txt` trùng nhau, còn hash của `nonce.bin` khác nhau với xác suất cực cao. Dù cùng Dockerfile, source, base tag và platform local, build không quyết định bởi tập đầu vào đã khai báo. Nếu `--no-cache` bị bỏ, cache có thể giữ nguyên nonce của lần trước và che giấu sự khác biệt.

**Câu hỏi kiểm tra:** File nonce có nằm trong context hay không? Không. Nó được tạo trong bước `RUN`; việc dùng `.dockerignore` không sửa được nguồn bất định bên trong builder.

## 7. Thực hành B — tạo đầu ra cố định và tự so sánh

**Mục đích:** dùng cùng đầu vào và thời gian cố định để tạo file có checksum bằng nhau. Lab này kiểm chứng **nội dung đầu ra**, chưa yêu cầu bit-for-bit toàn bộ image.

### Bước B1 — Đổi sang Dockerfile với dữ liệu quyết định

~~~bash
cat > Dockerfile.fixed <<'EOF'
# syntax=docker/dockerfile:1
FROM alpine:3.21
ARG SOURCE_DATE_EPOCH
RUN test -n "$SOURCE_DATE_EPOCH" && mkdir -p /artifact && \
    printf 'source_date_epoch=%s\n' "$SOURCE_DATE_EPOCH" > /artifact/build-info.txt
COPY --chown=0:0 --chmod=0444 src/message.txt /artifact/message.txt
EOF

docker buildx build --no-cache --load --progress=plain \
  --build-arg SOURCE_DATE_EPOCH=1735689600 \
  -f Dockerfile.fixed -t reproducible:fixed-a .

docker buildx build --no-cache --load --progress=plain \
  --build-arg SOURCE_DATE_EPOCH=1735689600 \
  -f Dockerfile.fixed -t reproducible:fixed-b .
~~~

`1735689600` là một epoch cố định dùng làm dữ liệu kiểm thử; trong release nên chọn quy ước từ commit/source đã phê duyệt. Tránh dùng `$(date +%s)` vì nó tạo giá trị mới mỗi lần chạy.

### Bước B2 — So sánh bằng checksum và mã thoát

~~~bash
docker run --rm --entrypoint sha256sum reproducible:fixed-a \
  /artifact/build-info.txt /artifact/message.txt > fixed-a.sha256

docker run --rm --entrypoint sha256sum reproducible:fixed-b \
  /artifact/build-info.txt /artifact/message.txt > fixed-b.sha256

diff -u fixed-a.sha256 fixed-b.sha256
test "$?" -eq 0 && echo "PASS: NOI_DUNG_TAI_LAP"
~~~

**Kỳ vọng:** `diff` không in thay đổi và thông báo `PASS: NOI_DUNG_TAI_LAP` xuất hiện. Nếu `diff` phát hiện sai khác, kiểm tra lại `SOURCE_DATE_EPOCH`, nội dung source, Dockerfile, platform và nguồn package.

Lưu ý về ví dụ: `fixed-a.sha256` và `fixed-b.sha256` được tạo trong thư mục lab nhưng bị `.dockerignore` loại. Chúng không làm thay đổi context build tiếp theo.

### Bước B3 — Thử tự phá tính tái lập có kiểm soát

Làm lại build thứ hai nhưng đổi epoch:

~~~bash
docker buildx build --no-cache --load \
  --build-arg SOURCE_DATE_EPOCH=1735776000 \
  -f Dockerfile.fixed -t reproducible:fixed-b .

docker run --rm --entrypoint sha256sum reproducible:fixed-b \
  /artifact/build-info.txt /artifact/message.txt > fixed-b.sha256

diff -u fixed-a.sha256 fixed-b.sha256
~~~

**Kỳ vọng:** `diff` trả mã lỗi khác 0 vì hash `build-info.txt` thay đổi, trong khi `message.txt` giữ nguyên. Kết quả khẳng định thời gian *được đưa thành input rõ ràng* và thay đổi của nó có thể phát hiện.

### Bước B4 — Nâng yêu cầu lên pin và kiểm tra image

Lab trên vẫn để `FROM alpine:3.21` nhằm tập trung vào khác biệt do random/time. Khi dùng trong pipeline thật, hoàn thiện:

1. Dùng `docker buildx imagetools inspect alpine:3.21` để lấy và **duyệt** digest cụ thể, sửa `FROM` thành tham chiếu `alpine:3.21@sha256:<APPROVED_DIGEST>`.
2. Ghi cùng phiên bản Docker/Buildx/BuildKit, Dockerfile frontend và `--platform=linux/amd64` (hoặc platform thực sự được chọn); tránh so sánh native AMD64 với ARM64.
3. Với mục tiêu **digest image giống nhau**, cần kiểm soát cả config created time, layer tar metadata, cách exporter đóng gói, annotations/attestations. Kiểm tra các tính năng chuẩn hóa timestamp mà **phiên bản BuildKit/exporter thực tế hỗ trợ**; không suy luận từ việc file `/artifact/...` có hash giống nhau.
4. Chạy ít nhất hai build độc lập với input đồng nhất, không dùng cache không tin cậy; thu nhận OCI manifest digest bằng cách nhất quán; nếu khác thì so layer/config/metadata trước khi kết luận source sai.
5. Khi image đã chuẩn hóa và kiểm chứng, ghi digest đã duyệt vào release manifest/provenance để bên triển khai kéo theo digest thay vì tag dễ thay đổi.

**Vì sao không chỉ so sánh `docker image inspect --format '{{.Id}}'`?** `.Id` thường là digest của **image config trong image store local**, không nhất thiết là digest của manifest đã push trên registry (đặc biệt với đa kiến trúc và attestation). Cần xác định rõ thứ đang so sánh và dùng cùng exporter/platform.

## 8. Xây quy trình CI/CD có bằng chứng tái lập

Một quy trình tốt phân biệt **đường cập nhật dependencies**, **đường release build** và **đường xác minh độc lập**. Không chạy build từ PR chưa review trên builder có secret phát hành hoặc quyền push registry.

~~~mermaid
flowchart LR
  A["PR thay source/lockfile/digest"] --> B["Review + scan + test"]
  B --> C["Commit/đầu vào đã duyệt"]
  C --> D["Release builder A"]
  C --> E["Verifier builder B"]
  D --> F["Artifact + digest + provenance"]
  E --> G["Rebuild + digest/so sánh"]
  F --> H{"Đạt mức tái lập<br/>đã cam kết?"}
  G --> H
  H -->|Có| I["Ký + push + ghi nhận"]
  H -->|Không| J["Dừng phát hành, điều tra delta"]
~~~

### 8.1. Manifest đầu vào cho một release

Dưới đây là **mẫu dữ liệu minh họa**, cần thay bằng digest/hash và version thực tế từ công cụ đã xác minh. Không sao chép placeholder làm giá trị phát hành.

~~~yaml
release:
  source_commit: "<FULL_APPROVED_COMMIT_SHA>"
  source_dirty: false
  dockerfile: "docker/Release.Dockerfile"
  context: "."
  platform: "linux/amd64"
  base_image: "registry.example.org/team/base@sha256:<APPROVED_DIGEST>"
  lockfiles:
    - path: "package-lock.json"
      sha256: "<LOCKFILE_SHA256>"
  build:
    builder_driver: "docker-container"
    buildkit_version: "<RECORDED_VERSION>"
    dockerfile_frontend: "<RECORDED_REFERENCE_OR_DIGEST>"
    source_date_epoch: 1735689600
  network_policy: "approved-artifact-repositories-only"
  cache_policy: "trusted-release-cache"
  expected_artifacts:
    - "oci-image-manifest"
    - "sbom"
    - "provenance"
~~~

Phần manifest trên **không chứa** credential, token, mật khẩu hoặc private key. Với secrets, chỉ lưu identity của bước được cấp quyền, phạm vi và thời hạn sử dụng (không lưu giá trị). Nếu dữ liệu environment hoặc network có thể thay đổi, phải khai báo rõ hoặc thiết kế build để không phụ thuộc vào chúng.

### 8.2. Cổng kiểm chứng trước push

Một chuỗi kiểm tra thực tế:

1. **Xác nhận nguồn:** commit chính xác, cây source sạch, submodule/named contexts cố định và người review đã phê duyệt sửa Dockerfile/workflow.
2. **Xác nhận phụ thuộc:** base digest đúng với policy; dependency lockfile còn hợp lệ; không dùng branch/`latest`/URL mutable không kiểm checksum.
3. **Xác nhận môi trường:** cùng toolchain, BuildKit/frontend, target platform, build args không bí mật, mốc thời gian và chính sách mạng.
4. **Build độc lập:** build ở ít nhất hai môi trường có trust boundary phù hợp khi mức đảm bảo yêu cầu; dùng đường cache an toàn và kiểm tra lại khi tắt cache.
5. **So sánh đúng mức:** tối thiểu checksum của artifact trọng yếu; nếu yêu cầu image byte-for-byte thì so manifest/config/layer digest sau chuẩn hóa, xác định rõ phạm vi attestation.
6. **Kiểm tra bổ trợ:** scan CVE, secret scan, license/SBOM và provenance; xác minh chữ ký/issuer nếu tổ chức áp dụng.
7. **Phát hành:** push bằng credential giới hạn quyền, ký digest cuối, triển khai theo digest, giữ bằng chứng build và quy trình rollback.

Nếu gate thất bại, không được "sửa" bằng cách đặt lại tag hay ép ghi digest kỳ vọng. Phải tìm nguyên nhân thay đổi và sửa ở input/toolchain/config hoặc điều chỉnh tiêu chí đã cam kết với bằng chứng.

### 8.3. Provenance, SBOM và chữ ký liên quan thế nào?

- **SBOM** liệt kê các thành phần trong artifact đã xây; giúp đánh giá tác động CVE và license. SBOM không chứng minh build dùng đúng source nếu bị tạo bởi quy trình không đáng tin.
- **Provenance attestation** mô tả nguồn, các bước build và danh tính hệ thống đã thực thi theo định dạng/khung tiêu chuẩn tương ứng. Cần kiểm tra người phát hành, nội dung, chữ ký và tính gắn kết với digest artifact.
- **Chữ ký image** gắn sự phê duyệt của danh tính phát hành với digest; chữ ký bảo đảm xác thực/tính toàn vẹn theo mô hình tin cậy đã định, không tự phát hiện mã độc.
- **Reproducible build** bổ sung phép kiểm tra độc lập xem artifact có tương ứng đầu vào đã được khai báo hay không. Với builder bị xâm nhập, bản tự khai provenance có thể sai, vì vậy việc rebuild độc lập và so khớp giúp tăng độ tin cậy.

Trong module DEVSECOPS_CONTAINER_SECURITY, bốn yếu tố này tạo thành chuỗi bằng chứng cho giai đoạn chuyển từ build sang registry và deployment. Không yếu tố nào tự thay thế secrets management, chính sách đặc quyền container hay giám sát runtime.

## 9. Chẩn đoán khi hai lần build có kết quả khác nhau

**Tình huống:** release image hôm qua và image rebuild hôm nay không cùng digest dù ứng dụng ở cùng commit. Không kết luận ngay có tấn công; xử lý theo từng lớp.

| Dấu hiệu | Nguyên nhân cần kiểm tra | Hành động kiểm chứng |
| --- | --- | --- |
| Checksum file ứng dụng khác | Compiler/plugin/dependency thay đổi, timestamp nhúng vào binary | So toolchain, lockfile, source commit; dùng tool so diff binary |
| File giống nhưng image config digest khác | Created time, env/labels, user, entrypoint, build args khác | So `docker image inspect` config và metadata có cấu trúc |
| Config giống, layer digest khác | mtime, UID/GID, tar entry order, quyền file hoặc file thừa | Kiểm nội dung layer và metadata; chuẩn hóa archive |
| Một builder pass, builder khác fail | Platform, network, quyền, môi trường, package mirror khác | Ghi `buildx inspect`, platform, logs và nguồn tải |
| Build có cache giống, bỏ cache thì khác | Fetch mutable hoặc logic phụ thuộc thời gian/network | So URL/registry digest, snapshot repo và `RUN` tải ngoài |
| Dự án không đổi nhưng base đổi | Tag được cập nhật | Kiểm image index/manifest digest cũ và mới; pin digest được duyệt |
| Hash artifact trùng nhưng manifest registry khác | Khác exporter, annotations, attestations hoặc multiarch index | So manifest/config/layer đúng đối tượng; kiểm tra attestation riêng |
| Lockfile như cũ nhưng dependencies khác | Tool install không tôn trọng lock, registry artifact bị thay, thiếu checksum | Dùng strict install, kiểm tra integrity và tool version |

**Quy trình điều tra tối thiểu:**

~~~bash
# Lưu bằng chứng cho build hiện tại ở hệ thống CI/log được quản lý.
docker context show
docker buildx ls
docker buildx inspect

# Quan sát config và history của image local nếu đã load.
docker image inspect reproducible:fixed-a
docker history --no-trunc reproducible:fixed-a
~~~

Đừng gửi toàn bộ log có thể chứa secret vào nơi công khai. Nếu phát hiện package bị thay nội dung, digest không khớp hoặc khả năng builder bị xâm nhập, tạm dừng release, cô lập quyền ghi registry/cache liên quan và áp dụng quy trình ứng phó sự cố. Nếu chỉ khác thời gian build, vẫn cần sửa quá trình chuẩn hóa để có phép kiểm chứng đáng tin.

## 10. Checklist áp dụng cho dự án thực

| Nhóm | Điều kiện hoàn thành | Minh chứng |
| --- | --- | --- |
| Source | Commit rõ ràng; không build từ working tree bẩn; submodule xác định | Commit SHA, trạng thái checkout, CI run |
| Context | Chỉ gửi file cần dùng; không có secrets và file sinh không kiểm soát | `.dockerignore`, Dockerfile, danh sách context |
| Base | Digest đã duyệt; target platform xác định; có chính sách cập nhật | Digest image, PR cập nhật và scan |
| Dependencies | Dùng lockfile/integrity/hash; repository/snapshot đáng tin | Lockfile và kết quả xác minh |
| Build tool | Version frontend/BuildKit/compiler được ghi lại | Builder inspect, toolchain manifest |
| Nondeterminism | Thời gian/random/path/locale/mtime đã kiểm soát phù hợp mức mục tiêu | `SOURCE_DATE_EPOCH`, cấu hình build và test |
| Network | Không tải nguồn tùy ý trong release; endpoint được phê duyệt | Network policy, log tải dependency |
| Cache | Không để PR chưa tin cậy ghi cache release; verifier có thể xây độc lập | CI cache policy, rebuild không cache |
| Secrets | Secret mount/identity tạm, không lộ qua ARG/ENV/layer/log | CI permissions, secret scan |
| Artifact | So sánh đúng đối tượng theo mức kiểm chứng đã công bố | Checksum file, manifest/layer digest, báo cáo diff |
| Release | Ký/phát hành theo digest, lưu provenance/SBOM, rollback được | Registry metadata, signed attestations |

Một nhóm có thể áp dụng **mức nội dung file** trước, sau đó tiến lên **mức image digest** khi toolchain và exporter đã được chuẩn hóa. Mức cam kết phải được ghi rõ; không đánh dấu đạt mức cao hơn chỉ vì build pass hoặc file chính trùng checksum.

## 11. Câu hỏi và tình huống tự đánh giá

**Câu 1.** Hai build cùng commit nhưng một build chạy `npm install` và build kia chạy `npm ci` với `package-lock.json`. Cách nào giảm rủi ro dependency drift? Có nghĩa image chắc chắn cùng digest không?

**Câu 2.** Dockerfile dùng `FROM debian:bookworm-slim@sha256:...` nhưng `RUN apt-get update && apt-get install -y curl`. Điều gì vẫn khiến hai build sau ba tháng khác nhau?

**Câu 3.** Hai file binary có cùng hash nhưng image registry khác digest. Đề xuất ít nhất ba yếu tố cần kiểm tra.

**Câu 4.** Lệnh `docker buildx build --no-cache ...` chạy thành công ở cả hai builder. Như vậy đã chứng minh reproducible build chưa? Vì sao?

**Câu 5.** Một team pin digest base image đã hai năm và nói "bản build có thể tái lập nên không cần nâng image". Đánh giá quan điểm này.

**Câu 6.** CI build trên x86-64, máy xác minh trên ARM64, cả hai đều dùng digest OCI index giống nhau. Có nên so image bytes trực tiếp không? Nêu điều kiện cần bổ sung.

**Câu 7.** PR chưa review có thể sửa Dockerfile, nhưng release pipeline cấp secret qua BuildKit `--secret`. Secret mount đã đủ an toàn chưa?

### Đáp án gợi ý

1. `npm ci` tôn trọng lockfile và fail khi lệch manifest; `npm install` có thể điều chỉnh dependency state. Chưa bảo đảm image digest trùng vì base/toolchain/metadata và lifecycle scripts vẫn ảnh hưởng.
2. OS repo hoặc package index thay đổi, package đã cập nhật/xóa; cần snapshot repository hoặc dùng base đã khóa gói và cập nhật theo quy trình.
3. Kiểm `created` timestamp/config/labels/env; layer mtime/UID/GID/tar order; platform/manifest list; exporter và provenance/attestations.
4. Chưa. `--no-cache` không pin input mạng, random, thời gian hoặc platform; cũng chưa thực hiện đối chiếu artifact.
5. Tái lập và vá lỗi là hai mục tiêu bổ trợ. Digest cần cập nhật có kiểm soát theo lỗ hổng và policy bảo trì; pin mãi giữ cả lỗ hổng cũ.
6. Phải cố định cùng target platform, xác định child manifest của kiến trúc được build và đồng bộ toolchain/exporter; hai image AMD64/ARM64 hợp lệ thường khác bytes.
7. Chưa. Mã `RUN` của Dockerfile vẫn có thể đọc secret được mount và gửi ra ngoài; chỉ cấp credential cho luồng mã/CI đã review và builder đủ cô lập.

## 12. Tài liệu tham khảo

- [Reproducible Builds — Documentation](https://reproducible-builds.org/docs/): nguồn bất định, timestamp, path, build environment và kiểm chứng độc lập.
- [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/): chọn base, pin digest, cache và quản lý dependencies.
- [Docker — Build contexts](https://docs.docker.com/build/concepts/context/): context local/Git, `.dockerignore` và named contexts.
- [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM`, `COPY --chown/--chmod`, `ARG`, `RUN` và BuildKit.
- [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance và sự gắn kết với artifact.
- [Docker — Cache management](https://docs.docker.com/build/cache/): cơ chế cache, nguồn cache và chiến lược sử dụng.
- [SLSA specification](https://slsa.dev/spec/): khái niệm kiểm soát nguồn, builder và provenance trong chuỗi cung ứng phần mềm.
- [pip — Secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/): sử dụng hash-checking mode.
- [npm — npm ci](https://docs.npmjs.com/cli/commands/npm-ci): cài phụ thuộc từ lockfile trong môi trường tự động.

**Kết luận thực hành:** Một build đáng tin bắt đầu bằng việc định danh **chính xác source, context, base digest, dependencies, toolchain, platform và tham số**; tiếp theo loại bỏ hoặc kiểm soát các biến ngẫu nhiên, xác minh lại đầu ra trên builder phù hợp và lưu bằng chứng gắn với digest artifact. Những thao tác đó giúp đội DevSecOps phát hiện thay đổi không mong muốn *trước khi* image được ký, đẩy lên registry và chạy trong Kubernetes.
