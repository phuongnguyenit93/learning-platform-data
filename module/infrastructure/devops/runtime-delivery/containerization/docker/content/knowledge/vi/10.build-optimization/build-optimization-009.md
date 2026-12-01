# Ghim nguồn đầu vào và nhận diện yếu tố khiến bản dựng khó tái lập

## 1. Vì sao cùng Dockerfile vẫn có thể cho ra các image khác nhau?

Dockerfile mô tả các bước tạo image, nhưng **Dockerfile không phải toàn bộ đầu vào của một bản dựng**. Kết quả còn phụ thuộc image nền, mã nguồn và metadata của build context, package được tải, compiler/runtime, hệ điều hành và kiến trúc máy, lệnh build, biến môi trường, thời điểm thực hiện, dữ liệu bên ngoài và cấu hình Docker builder.

Ví dụ, một nhóm build image cho API bằng:

```dockerfile
FROM python:3.13-slim
RUN pip install requests
COPY . /app
CMD ["python", "/app/app.py"]
```

Hai lần build cách nhau một tháng có thể lấy **hai bản image nền khác nhau** từ tag `python:3.13-slim`, cài **hai phiên bản dependency khác nhau** vì `requests` không được khóa, hoặc sao chép **những file phát sinh khác nhau** từ context. Một lần build thành công không chứng minh lần build tiếp theo sẽ tạo artifact giống hệt.

**Ghim nguồn đầu vào (input pinning)** là ghi nhận và khóa danh tính nội dung/phiên bản của những thành phần mà builder sử dụng, thay vì để các tham chiếu động tự đổi theo thời gian. Đây là nền tảng để điều tra, rollback, phát hiện lệch môi trường và bảo vệ chuỗi cung ứng phần mềm.

```mermaid
flowchart TD
    S["Mã nguồn và build context"] --> B["Docker Build / BuildKit"]
    I["Base image: tag hoặc digest"] --> B
    D["Dependency: lockfile, checksum, registry"] --> B
    T["Toolchain + platform + build args"] --> B
    X["Network / clock / env / nguồn bên ngoài"] --> B
    B --> O["Image: layers + config + manifest"]
    O --> R["Kiểm chứng nội dung, metadata, provenance"]
```

Trong một hệ thống DevOps, mục tiêu không phải chỉ là “build nhanh”. **Một bản dựng tốt phải vừa đủ nhanh, vừa đáng tin cậy, có thể giải thích nguồn gốc và tái tạo khi cần**. BuildKit cache giúp giảm chi phí tính toán, nhưng cache không tự khóa nguồn bên ngoài và không thay thế việc kiểm chứng kết quả.

## 2. Phân biệt tái chạy, tái lập chức năng và tái lập ở mức byte

Từ “reproducible” dễ gây hiểu nhầm. Trước khi tối ưu, cần thống nhất tiêu chí:

| Cấp độ | Câu hỏi kiểm tra | Ví dụ | Giới hạn |
|---|---|---|---|
| **Build lại thành công** | Cùng quy trình có build ra một image dùng được không? | Chạy lại `docker build .` và server khởi động. | Image vẫn có thể khác dependency hoặc nội dung. |
| **Tái lập chức năng** | Ứng dụng có cùng tính năng, API và hành vi mong đợi không? | Hai image qua cùng bộ test và phản hồi tương đương. | Có thể khác byte, metadata hoặc chứa package khác. |
| **Tái lập nội dung** | Các file/binary quan trọng trong image có cùng nội dung không? | Hash binary và danh sách dependency khớp. | Image ID/digest vẫn có thể khác do timestamp hoặc metadata. |
| **Tái lập bit-for-bit** | Với đầu vào và môi trường được kiểm soát, artifact cuối có cùng byte/digest không? | Hai image config/manifest/layers giống nhau theo tiêu chí đã định. | Cần xử lý clock, thứ tự file, công cụ đóng gói, metadata và attestation. |

Với Docker, còn phải xác định **đang so sánh cái gì**:

- **Image ID** cục bộ thường là digest của nội dung cấu hình image; thay đổi metadata cấu hình có thể làm ID đổi.
- **Filesystem diff IDs** thể hiện các layer chưa nén; giống diff IDs không nhất thiết đồng nghĩa manifest ở registry giống nhau.
- **Manifest digest** và **image index digest** ở registry thể hiện nội dung các đối tượng phân phối; cùng tag có thể trỏ đến index đa nền tảng.
- **Runtime behavior** có thể khác dù image giống digest, nếu container nhận biến môi trường, secret, mạng, volume và cấu hình tài nguyên khác nhau.

Không nên coi “hai lệnh `docker run` cho output giống nhau” là bằng chứng image bit-for-bit giống nhau; ngược lại, hai image có digest khác nhau chưa chắc chức năng khác nhau. Tiêu chí kiểm thử phải phù hợp nhu cầu phát hành, kiểm toán và rollback.

## 3. Lập bản đồ các đầu vào cần ghim

| Nguồn đầu vào | Ví dụ không ổn định | Cách kiểm soát | Điều vẫn phải lưu ý |
|---|---|---|---|
| **Base image** | `FROM node:latest`, `FROM python:3.13-slim` | Ghim image bằng digest đã xác minh, khóa platform | Digest giải quyết danh tính nội dung, không giải quyết lỗ hổng mới hoặc quyền truy cập registry. |
| **Mã nguồn** | Build từ working tree đang có thay đổi chưa commit | Ghi commit SHA, kiểm tra trạng thái Git, xác nhận context | File không được Git theo dõi vẫn có thể đi vào context. |
| **Dependency ứng dụng** | `pip install requests`, `npm install` không lock | Lockfile, phiên bản chính xác, checksum và chế độ install cố định | Registry/package có thể biến mất; native module phụ thuộc platform. |
| **Gói hệ điều hành** | `apt-get update && apt-get upgrade -y` | Chọn nguồn/snapshot repository, phiên bản và base image cố định | Repo có thể thay đổi hoặc không còn giữ đúng package. |
| **Git/HTTP artifacts** | `git clone main`, `curl URL | Ghim commit và/hoặc checksum nội dung, lưu artifact ở kho tin cậy | HTTP URL không phải content identity. |
| **Compiler/toolchain** | `go:latest`, cài compiler mặc định từ repository | Ghim runtime/compiler/plugin/build frontend | Compiler vẫn có thể đưa timestamp/path vào binary. |
| **Kiến trúc** | Build không nêu platform trên máy amd64/arm64 | `--platform linux/amd64` hoặc mục tiêu cụ thể | Cross-build có thể cần QEMU và toolchain tương thích. |
| **Thời gian và metadata** | `date`, timestamp lúc đóng gói | Epoch chuẩn hóa, timestamp cố định và tool hỗ trợ | Không phải công cụ nào cũng tôn trọng `SOURCE_DATE_EPOCH`. |
| **Build arguments** | `--build-arg VERSION=latest` | Ghi rõ giá trị trong manifest/CI, kiểm soát provenance | ARG/ENV không phù hợp cho secret. |
| **Builder** | Docker Desktop/BuildKit/frontend phiên bản khác nhau | Ghi phiên bản builder/frontend và cấu hình xuất | Attestations, nén và metadata xuất có thể khác. |
| **Mạng và dịch vụ ngoài** | Build gọi API trả dữ liệu “mới nhất” | Artifact có digest, mirror/snapshot, hạn chế network | Cache có thể che đầu vào động khi thử tại máy local. |

Không thể “ghim mọi thứ” bằng một chỉ thị Dockerfile. Cần một **hợp đồng đầu vào** gồm source commit, Dockerfile và build context, base digest + platform, lockfile, nguồn tải, toolchain, build args, phiên bản builder và cách xuất artifact.

## 4. Ghim base image theo digest thay vì chỉ dựa vào tag

Tag Docker là **tên có thể được gán lại**. `python:3.13-slim` giúp người đọc biết dòng phiên bản dự định dùng, nhưng chủ registry có thể phát hành bản vá mới dưới cùng tag đó. Khi pull sau này, tag có thể trỏ đến nội dung mới.

Digest `sha256` là tham chiếu theo **nội dung đối tượng registry**, nên cùng một digest xác định cùng đối tượng trong điều kiện registry còn cung cấp nó. Cú pháp thường gặp:

```dockerfile
# Dấu REPLACE_WITH_VERIFIED_DIGEST là placeholder; chưa phải Dockerfile chạy được.
FROM python:3.13-slim@sha256:REPLACE_WITH_VERIFIED_DIGEST
```

**Không tự bịa hoặc sao chép một digest không xác minh**. Lấy digest từ registry/manifest do quy trình phát hành tin cậy ghi nhận. Một cách khảo sát:

```bash
docker buildx imagetools inspect python:3.13-slim
docker pull --platform linux/amd64 python:3.13-slim
docker image inspect python:3.13-slim \
  --format 'ID={{.Id}} RepoDigests={{json .RepoDigests}}'
```

`docker buildx imagetools inspect` cho thấy manifest/index của image trên registry và thông tin platform. `docker image inspect` cho biết dữ liệu image cục bộ; `RepoDigests` có thể không có với image chỉ build tại máy.

### 4.1. Ghim cả platform

Một tag có thể trỏ đến **image index đa nền tảng**. Digest index cố định nội dung index, nhưng builder vẫn cần chọn manifest phù hợp với `linux/amd64`, `linux/arm64` hoặc mục tiêu khác.

```bash
docker build --platform linux/amd64 -t demo/api:amd64 .
docker build --platform linux/arm64 -t demo/api:arm64 .
```

Hai kết quả có thể khác nhau hoàn toàn vì binary và package dành cho kiến trúc khác. Muốn so sánh tái lập, phải cố định **cùng một platform** và cùng tham chiếu digest hoặc chọn manifest digest của đúng platform.

Ghim digest **không có nghĩa ngừng cập nhật**. Khi cần bản vá bảo mật, người vận hành đánh giá một digest mới, chạy test và triển khai có kiểm soát. Pinning tạo khả năng dự đoán và rollback, không thay thế quy trình nâng cấp.

### 4.2. Cẩn thận với image chứa nhiều stage

```dockerfile
FROM golang:1.23 AS build
RUN go version

FROM alpine:3.20
COPY --from=build /out/server /usr/local/bin/server
```

Ở Dockerfile production, cần ghim **cả base image của stage build và stage runtime**. Chỉ ghim stage cuối không đủ: compiler, linker và dependency trong stage đầu vẫn là đầu vào của binary cuối. Đoạn trên minh họa hai `FROM`; nó chưa chạy được vì chưa tạo `/out/server`.

## 5. Ghim dependency và nguồn tải về trong `RUN`

Một base image cố định vẫn có thể cho kết quả khác khi lệnh `RUN` truy cập mạng.

### 5.1. Dependency ứng dụng

Ví dụ không cố định:

```dockerfile
RUN pip install flask
```

Package manager có thể chọn phiên bản mới hoặc một dependency bắc cầu khác tùy thời điểm. Để kiểm soát, dùng lockfile và cơ chế kiểm tra integrity phù hợp hệ sinh thái:

| Hệ sinh thái | Cách tiếp cận | Lưu ý |
|---|---|---|
| Python/pip | `requirements.txt` có phiên bản được khóa; `pip install --require-hashes -r requirements.txt` với hash đầy đủ | Khi dùng hash mode phải khóa và cung cấp hash phù hợp cho toàn bộ requirement cần cài, kể cả dependency bắc cầu. |
| Node.js/npm | Commit `package-lock.json`; dùng `npm ci` | Cố định Node/npm, OS/architecture và xem xét các script postinstall tải thêm artifact. |
| Java/Maven/Gradle | Khóa dependency/version/catalog, metadata/artifact checksum và cơ chế xác minh | Tránh dynamic version như `+`, `LATEST`; kiểm soát plugin và repository. |
| Go | Commit `go.mod`, `go.sum`; ghim Go toolchain, module proxy và nguồn VCS | `go.sum` xác minh nhiều nội dung module nhưng không tự làm binary tái lập nếu compiler/env khác. |
| Rust/Cargo | Commit `Cargo.lock` khi phù hợp với ứng dụng, cố định toolchain và target | Build script, native lib và tính năng build có thể phụ thuộc môi trường. |

Ví dụ Python có khóa và hash (minh họa cú pháp; thay tất cả giá trị bằng hash thực được xác minh):

```text
example-package==1.2.3 \
    --hash=sha256:REPLACE_WITH_VERIFIED_PACKAGE_HASH
```

```dockerfile
COPY requirements.txt /app/requirements.txt
RUN python -m pip install --no-cache-dir --require-hashes \
    -r /app/requirements.txt
```

**Đây là minh họa, không phải dependency sẵn có để cài đặt.** Trong dự án thật hãy tạo lockfile bằng công cụ của hệ sinh thái, kiểm tra toàn bộ dependency và hash, rồi lưu file đó trong version control. Cần xác nhận package được giữ tại nguồn tin cậy hoặc mirror; khóa phiên bản không bảo đảm package sẽ mãi có sẵn.

### 5.2. Package của hệ điều hành

```dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
```

Việc `apt-get update` và `apt-get install` trong cùng một RUN là thực hành đúng để tránh dùng index cũ trong layer/cache, nhưng **không làm package version bất biến**. Repository có thể xuất bản bản mới hoặc loại bản cũ.

Nếu cần tái lập chặt chẽ, hãy dùng snapshot repository/mirror có chính sách lưu trữ cố định và chỉ định phiên bản package đã phê duyệt. Chỉ viết `apt-get install package=version` mà vẫn truy cập repository trôi nổi có thể làm bản dựng **thất bại** khi version không còn khả dụng.

Tương tự, `apk add` hoặc `dnf install` có thể bị ảnh hưởng bởi metadata repository theo thời gian. Chọn cách khóa phù hợp với bản phân phối, bảo mật mirror và chính sách cập nhật.

### 5.3. Git, URL, script tải từ Internet

Các mẫu khó tái lập:

```dockerfile
# Ví dụ KHÔNG nên sử dụng cho bản dựng yêu cầu tái lập.
RUN git clone --depth 1 https://example.invalid/project.git /src
RUN curl -fsSL https://example.invalid/install.sh | sh
```

`git clone` thường lấy HEAD của nhánh mặc định; `curl | sh` vừa lấy script có nội dung có thể thay đổi, vừa chạy nó không qua bước kiểm tra. Thay vào đó:

1. Ghim **commit SHA** của nguồn Git, không chỉ tên nhánh. Có thể kiểm tra chữ ký/nguồn commit theo yêu cầu kiểm soát chuỗi cung ứng.
2. Với artifact HTTP, lưu digest nội dung và xác minh **checksum** trước khi giải nén/thực thi. URL hoặc phiên bản trong tên file chưa phải bằng chứng nội dung.
3. Nếu dùng tính năng BuildKit/Dockerfile frontend như `ADD --checksum` cho HTTP URL, vẫn cần cung cấp checksum thực được xác minh và đảm bảo chính sách nguồn tải.
4. Ưu tiên đưa artifact đáng tin cậy vào registry/artifact store có retention policy; tránh để bản dựng phụ thuộc vào dịch vụ bên ngoài có thể thay đổi hoặc biến mất.

Nếu download thật sự phải lấy dữ liệu động, hãy coi đó là **một đầu vào mới** và lưu lại digest/version của kết quả thay vì tuyên bố image có thể tái lập từ Dockerfile cũ.

## 6. Source và build context cũng là đầu vào

Một Dockerfile dùng `COPY . .` có thể nhận những tệp không nằm trong commit: `.env`, file test output, file tạm do IDE tạo, log hoặc thư mục build cũ. Chúng có thể thay đổi nội dung image hoặc làm cache miss.

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY . .
CMD ["python", "app.py"]
```

Một quy trình dự đoán tốt hơn:

- Ghi lại **commit SHA** hoặc digest source archive; xác minh trạng thái working tree khi build.
- Quy định chính xác **build context** và tệp `.dockerignore`, không coi `.gitignore` là bộ lọc của Docker.
- Dùng `COPY` với phạm vi hẹp: chỉ chuyển những file thật sự cần, ví dụ `COPY app.py /app/app.py`.
- Với generated source/assets, xác định bước tạo, input và công cụ sinh file; không sử dụng file sinh “tình cờ” trên máy developer.
- Khi có Dockerfile dành riêng cho nhiều môi trường, kiểm tra file ignore theo Dockerfile và cách Compose/CI chọn context.

```dockerignore
.git
.venv
**/__pycache__
**/*.pyc
*.log
.env
**/.env
dist
build
```

**Không đưa secret thật vào context chỉ vì nghĩ đã có `.dockerignore`**. File ignore giúp giảm đầu vào được cung cấp cho builder, nhưng không thay secret management; secret đã nằm trong layer cũ không biến mất khi thêm ignore vào lần build sau.

### 6.1. Git commit không thay thế bản kê đầu vào

`git rev-parse HEAD` cho biết commit hiện tại, nhưng:

- Working tree có thể chứa sửa đổi chưa commit.
- Lệnh build có thể dùng generated file nằm ngoài Git.
- Các submodule hoặc nguồn VCS ngoài có thể đang ở trạng thái khác.
- Build script có thể tải lại package, plugin hoặc artifact qua mạng.

Một commit SHA là **một đầu vào quan trọng**, nhưng chưa đủ để ghi nhận toàn bộ build. Khi debug, cần lưu Dockerfile thực tế, build args, lockfiles, context, nguồn artifact và platform.

## 7. Thời gian, randomness, thứ tự và metadata là nguồn không xác định

Ngay cả khi khóa base image và dependency, **byte của đầu ra** vẫn có thể khác do những yếu tố trong môi trường build:

| Yếu tố | Ví dụ | Tác động có thể xảy ra | Cách giảm biến động |
|---|---|---|---|
| Đồng hồ | `RUN date > /app/build-time.txt` | File thay đổi mỗi lần build | Bỏ timestamp không cần thiết hoặc dùng mốc thời gian cố định |
| Randomness | `RUN head -c 16 /dev/urandom > id.bin` | Byte đầu ra khác nhau | Không sinh ID/secret ngẫu nhiên vào image; chuyển sang runtime nếu phù hợp |
| Thứ tự xử lý file | Tạo archive từ `find`, duyệt map/hash | Thứ tự file và archive khác | Sort đầu vào và chuẩn hóa quy trình đóng gói |
| File mtime/owner/mode | `COPY` từ môi trường khác; công cụ `tar` | Layer/archive có metadata khác | Chuẩn hóa metadata theo khả năng toolchain |
| Timezone/locale | Lệnh tạo chuỗi ngày/giờ, sắp xếp nội dung | Kết quả khác theo `TZ`/locale | Cấu hình nhất quán, ví dụ UTC/locale cố định |
| Đường dẫn build | Compiler embed source path vào binary | Binary khác dù source giống | Thiết lập cờ build trim path/normalize debug symbols |
| Build concurrency | Archiver/build script không có thứ tự ổn định | Kết quả thay theo lịch chạy | Dùng chế độ deterministic và sắp xếp đầu vào |
| Image config | Created timestamp, labels, annotations | Image ID/digest khác dù filesystem giống | Chuẩn hóa metadata, epoch nếu tool hỗ trợ |
| Công cụ đóng gói/nén | Compression level, exporter, metadata | Registry blob/manifest digest khác | Cố định builder/export config và so sánh đúng lớp artifact |

`SOURCE_DATE_EPOCH` là quy ước phổ biến để cung cấp **mốc thời gian cố định** cho những công cụ hỗ trợ reproducible builds. BuildKit và một số toolchain có hỗ trợ tích hợp, nhưng chỉ đặt biến này **không bảo đảm mọi compiler, asset pipeline hoặc script sẽ tự dùng nó**.

Ví dụ một lệnh cố tình không tái lập:

```dockerfile
RUN date -u +%Y-%m-%dT%H:%M:%SZ > /app/build-time.txt
```

Cùng Dockerfile và source, mỗi lần thực thi bước này có thể ghi timestamp khác. Nếu build dùng cache, timestamp cũ có thể được giữ lại, khiến hai build trên cùng máy trông giống nhau **nhưng sự giống nhau do cache chứ không phải tính quyết định của bước RUN**.

Không nên chèn một build timestamp thay đổi vào filesystem hoặc OCI label của image khi mục tiêu là bit-for-bit, trừ khi bạn coi timestamp đó là **đầu vào cố định đã được ghi nhận**.

## 8. Thực hành: ghim base image và so sánh hai bản dựng

Ví dụ này sử dụng **Python thư viện chuẩn**, không cài dependency từ PyPI để dễ tách riêng ảnh hưởng của base image và context. Cần Docker Engine, Docker CLI và khả năng lấy image Python từ registry. Không dùng secret trong file thực hành.

### 8.1. Cấu trúc dự án

Tạo thư mục `pinning-demo`:

```text
pinning-demo/
├── Dockerfile
├── .dockerignore
├── app.py
└── message.txt
```

Nội dung `message.txt`:

```text
Hello from a pinned-input Docker build
```

Nội dung `app.py`:

```python
from pathlib import Path

message = Path("/app/message.txt").read_text(encoding="utf-8").strip()
print(message)
```

Nội dung `.dockerignore`:

```dockerignore
.git
.venv
**/__pycache__
**/*.pyc
.env
**/.env
*.log
```

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
# Mặc định dùng tag để ví dụ chạy ngay; CI nên ghi đè bằng digest đã duyệt.
ARG BASE_IMAGE=python:3.13-slim
FROM ${BASE_IMAGE}

WORKDIR /app
COPY --chown=10001:10001 app.py message.txt /app/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
USER 10001:10001
CMD ["python", "/app/app.py"]
```

`ARG BASE_IMAGE` nằm trước `FROM` để cho phép builder chọn base image. `COPY` chỉ lấy hai file cần thiết thay vì toàn bộ thư mục. Chỉ thị `USER` giảm quyền của ứng dụng khi runtime; nó không phải biện pháp khóa dependency.

### 8.2. Build bản đầu để xác minh dự án

Từ thư mục `pinning-demo`:

```bash
docker build --progress=plain -t demo/pinning:baseline .
docker run --rm demo/pinning:baseline
docker image inspect demo/pinning:baseline \
  --format 'ID={{.Id}} RootFS={{json .RootFS.Layers}}'
```

Kết quả stdout dự kiến:

```text
Hello from a pinned-input Docker build
```

**Bản baseline này chưa ghim base digest**; tag `python:3.13-slim` vẫn có thể trỏ đến nội dung mới khi build ở thời điểm khác. Đây chỉ là bước xác nhận Dockerfile và chương trình hoạt động.

### 8.3. Lấy digest rồi build với platform cố định

Xem manifest/index:

```bash
docker buildx imagetools inspect python:3.13-slim
```

Lấy **digest thực đã được xác minh** phù hợp với quy trình phát hành và ghi lại tham chiếu base. Nếu chọn digest của image index, cần thêm `--platform` để cố định biến thể được chọn. Nếu chọn manifest digest riêng cho platform, cần xác minh manifest tương ứng đúng kiến trúc mong muốn.

Đoạn lệnh sau là **mẫu cần thay placeholder**, không chạy nguyên văn:

```bash
docker build --progress=plain --platform linux/amd64 \
  --build-arg BASE_IMAGE=python:3.13-slim@sha256:REPLACE_WITH_VERIFIED_DIGEST \
  -t demo/pinning:pinned .
```

Khi digest hợp lệ, builder sẽ sử dụng base image được chỉ định theo nội dung, không chỉ dò bản mới nhất của tag. Nếu image được chọn có platform không tương thích hoặc registry không còn phục vụ object, build sẽ báo lỗi; pinning **ưu tiên tính xác định**, không bảo đảm mọi nguồn luôn khả dụng.

### 8.4. So sánh hai lần build độc lập

Sau khi đã xác định tham chiếu digest, thực hiện hai build (ở đây mỗi lệnh cần thay placeholder):

```bash
docker build --no-cache --progress=plain --platform linux/amd64 \
  --build-arg BASE_IMAGE=python:3.13-slim@sha256:REPLACE_WITH_VERIFIED_DIGEST \
  -t demo/pinning:run-a .

docker build --no-cache --progress=plain --platform linux/amd64 \
  --build-arg BASE_IMAGE=python:3.13-slim@sha256:REPLACE_WITH_VERIFIED_DIGEST \
  -t demo/pinning:run-b .

docker image inspect demo/pinning:run-a \
  --format 'ImageID={{.Id}} RootFS={{json .RootFS.Layers}}'
docker image inspect demo/pinning:run-b \
  --format 'ImageID={{.Id}} RootFS={{json .RootFS.Layers}}'

docker run --rm demo/pinning:run-a
docker run --rm demo/pinning:run-b
```

Khi so sánh:

1. Hai lệnh `docker run` cho cùng nội dung chỉ chứng minh **đầu ra chức năng của thử nghiệm** giống nhau.
2. Nếu `ImageID` và `RootFS.Layers` giống nhau, đó là bằng chứng mạnh hơn cho một mức tái lập nội dung/cấu hình trong điều kiện thử.
3. Nếu ID khác, hãy kiểm tra build args, base digest, platform, file trong context, timestamp, toolchain và metadata trước khi kết luận chức năng bị thay đổi.
4. `--no-cache` làm giảm khả năng bước build được lấy nguyên từ cache, nhưng **không khóa network hay nguồn dữ liệu động**. Cần thử trên builder khác hoặc clean environment khi yêu cầu chứng cứ nghiêm ngặt.

Để khẳng định tính tái lập tại registry, còn phải kiểm soát cơ chế export, manifest/index, nén layer và metadata/attestation, rồi so sánh **đúng digest của loại artifact đang phát hành**. Không suy luận registry digest chỉ từ output của `docker image inspect`.

## 9. Cache BuildKit giúp nhanh nhưng không khóa nội dung bên ngoài

BuildKit thường dùng cache theo đầu vào và cấu trúc DAG của các bước build. Một số kết quả có thể tái sử dụng khi source, Dockerfile instruction và các đầu vào liên quan không đổi.

Ví dụ:

```dockerfile
COPY requirements.txt /app/requirements.txt
RUN pip install -r /app/requirements.txt
COPY app.py /app/app.py
```

Sắp xếp dependency trước source giúp thay đổi `app.py` không nhất thiết phải cài package lại. Tuy nhiên, nếu requirements không khóa đầy đủ phiên bản, một lần **cache hit** có thể che việc dependency mới đã xuất hiện trên registry. Một bản build sạch sau đó lại chọn dependency khác.

| Hiện tượng | Điều không nên suy luận | Cách kiểm tra |
|---|---|---|
| Bước `RUN` hiện `CACHED` | “Nguồn package hiện tại không đổi” | Đọc lockfile/hash, nguồn repository và thử clean build |
| `docker build --no-cache` ra image khác | “Cache làm sai image” | Kiểm tra đầu vào động, thời gian, random, toolchain |
| Build trên máy A nhanh, máy B chậm | “Image A và B phải khác nhau” | Phân biệt chi phí thực thi và byte kết quả |
| Cache mount có file mới | “Nội dung cache chắc chắn nằm trong final image” | Kiểm tra filesystem layer thực tế; cache mount có vòng đời riêng |
| Hai bước history giống `CREATED BY` | “Layer chắc chắn giống byte” | Đối chiếu RootFS diff IDs và artifact thực tế |

**Cache là tối ưu hiệu năng, không phải chính sách khóa đầu vào.** Đặc biệt, các bước `RUN curl ...`, `RUN git clone ...`, `RUN apt-get update ...` có thể cho kết quả thay đổi theo thời gian dù Dockerfile không đổi.

### 9.1. Cache mount, secret mount và mạng

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip --version
```

Cache mount có thể tăng tốc các thao tác tải/biên dịch package, nhưng dữ liệu của mount **không mặc nhiên là lớp filesystem trong image cuối**. Nó vẫn ảnh hưởng hiệu năng và đôi khi ảnh hưởng hành vi của lệnh dùng cache nếu công cụ không kiểm chứng integrity phù hợp.

Với build cần truy cập bí mật, dùng BuildKit `RUN --mount=type=secret` hoặc SSH mount phù hợp. **Không đặt secret trong `ARG`/`ENV` hoặc copy vào layer**. Việc secret được cung cấp qua mount không tự làm content có thể tái lập; nếu secret cấp quyền truy cập một repository động, repository đó vẫn cần được ghim.

Khi thao tác đã có đầy đủ artifact nội bộ và không cần mạng, cấu hình môi trường build hạn chế network có thể giúp phát hiện phụ thuộc ngầm. Chỉ thực hiện chế độ offline/network-restricted nếu Dockerfile và builder có thể đáp ứng; nhiều công đoạn cần truy cập registry trước đó để lấy base image hoặc dependency.

## 10. Multi-stage, multi-platform và artifact đầu ra

Một Dockerfile nhiều stage có thể đưa compiler ra khỏi final image:

```dockerfile
FROM golang:1.23 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/server .

FROM alpine:3.20
COPY --from=build /out/server /usr/local/bin/server
USER 10001:10001
CMD ["/usr/local/bin/server"]
```

Đây là khung minh họa, chưa phải ứng dụng chạy độc lập nếu thiếu Go source. Để tái lập, phải ghim base **của cả hai stage**, module và toolchain Go, nguồn package, platform và các yếu tố build khác. Cờ `-trimpath` giúp giảm rò rỉ đường dẫn file trong binary nhưng không giải quyết mọi nguồn nondeterminism.

Với bản dựng đa kiến trúc:

```bash
docker buildx build --platform linux/amd64,linux/arm64 \
  -t example.invalid/team/server:1 .
```

Đây chỉ là ví dụ cú pháp, không phải lệnh push. Để phân phối multi-platform image cần builder/exporter/registry hỗ trợ; hình thức lưu local, manifest và provenance có thể khác theo thiết lập. Cần kiểm tra từng platform, chọn digest index hoặc manifest theo chính sách và ghi nhận toolchain thích hợp.

Một thay đổi ở cấu hình export, annotation, provenance/attestation hoặc timestamp có thể khiến **registry artifact digest** khác ngay cả khi ứng dụng vẫn có cùng binary. Do đó bước kiểm chứng nên tách so sánh **binary**, **filesystem layer**, **image config** và **manifest/index**.

## 11. Lập bản kê đầu vào cho CI/CD và truy xuất nguồn gốc

Một pipeline có thể lưu bản kê của bản dựng để người khác giải thích được “image này được tạo từ đâu?”. Ví dụ cấu trúc **minh họa**, các giá trị phải được điền từ bản dựng thực:

```yaml
build:
  source_commit: "REPLACE_WITH_COMMIT_SHA"
  source_clean: true
  dockerfile: "Dockerfile"
  context: "."
  platform: "linux/amd64"
  base_image: "python:3.13-slim@sha256:REPLACE_WITH_VERIFIED_DIGEST"
  dependency_lock: "requirements.txt"
  builder_version: "REPLACE_WITH_BUILDX_AND_BUILDKIT_VERSION"
  source_date_epoch: "REPLACE_WITH_FIXED_EPOCH_IF_USED"
  artifact_digest: "sha256:REPLACE_WITH_RESULT_DIGEST"
```

Đây **không phải một schema chuẩn bắt buộc**; có thể dùng metadata của CI, SBOM, build provenance/SLSA attestation hoặc các hệ thống ký/kiểm chứng khác. Giá trị phải phản ánh sự thật:

- `source_clean: true` chỉ đúng sau khi kiểm tra working tree/context thực.
- `dependency_lock` phải có nội dung đã versioned/kiểm tra, không chỉ một tên file.
- `artifact_digest` phải lấy từ artifact thực đã xuất, không tự suy ra từ tag.
- Các build arguments, nguồn Git phụ, artifact tải qua mạng, secret IDs và registry nguồn cũng cần ghi nhận **định danh phù hợp**, không lưu giá trị secret.

Một quy trình release gọn có thể là:

1. Chọn source commit/tag đã được review và khóa build context.
2. Lấy base digest từ danh sách được phê duyệt và cố định platform.
3. Kiểm tra lockfile, hash và tính sẵn có của artifact/mirror.
4. Chạy build với toolchain/builder đã ghi nhận; không đưa biến động không cần thiết vào layer.
5. Chạy test, scan image, tạo SBOM/provenance và ký khi chính sách yêu cầu.
6. Lưu digest của artifact xuất bản, promote cùng digest giữa các môi trường thay vì build lại bằng tag động.
7. Định kỳ rà soát cập nhật bảo mật: pinning phải đi cùng quy trình thay digest được kiểm duyệt.

**Không nhầm “cùng tag” với “cùng image”**: `myapp:prod` có thể được cập nhật, còn `myapp@sha256:...` chỉ rõ nội dung registry được tham chiếu. Rollback an toàn cần lưu digest/version được triển khai và dữ liệu thay đổi cần phục hồi, không chỉ tên tag.

## 12. Các tình huống khó tái lập và cách điều tra

| Triệu chứng | Nguồn biến động đáng nghi | Cách kiểm tra |
|---|---|---|
| Cùng Dockerfile nhưng build hôm nay kéo base khác | Tag base đã trỏ đến digest mới | Xem `docker buildx imagetools inspect`, base digest và pull policy |
| Bản build sạch có dependency khác bản dùng cache | Package chưa khóa hoặc registry thay đổi | Kiểm tra lockfile/hash, build log, package index và mirror |
| Image trên máy amd64 và arm64 khác ID | Platform/toolchain khác | Ghi `--platform`, manifest/index digest và target CPU |
| Binary khác dù source commit giống | Compiler flags, timestamp, đường dẫn hoặc dependency ngoài Git | Đối chiếu toolchain, `SOURCE_DATE_EPOCH`, hash binary, build args |
| Build CI khác máy developer | Build context, file ignore, env và builder khác | So sánh `-f`, thư mục context, lockfiles, platform, builder |
| Image lớn hoặc thay đổi vì file thừa | `COPY . .` mang log/cache/generated data | Rà `.dockerignore`, file đầu vào và history |
| Build lại với `--no-cache` ra dữ liệu mới | `RUN` tải nội dung động, clock hoặc random | Xem lệnh tải mạng, đầu vào tạo file và timestamp |
| `apt-get install package=version` đột nhiên lỗi | Version bị gỡ khỏi repository hiện tại | Dùng snapshot/mirror có retention, xác minh nguồn |
| History giống nhưng digest image khác | History không phản ánh mọi byte layer/config/export | Đối chiếu RootFS diff IDs, config và manifest |
| Local image ID giống nhưng registry digest khác | Export/compression/manifest/attestations khác | Kiểm tra registry artifact và cấu hình exporter |
| Pin digest gây lỗi pull | Registry không còn cung cấp object, quyền hoặc platform không phù hợp | Kiểm tra access, retention và manifest đích |
| Hai container phản hồi khác dù cùng image | Env, secrets, volume, network hoặc external services lúc chạy khác | So sánh cấu hình runtime, không chỉ Dockerfile |

### 12.1. Những lệnh quan sát hữu ích

```bash
# Kiểm tra tag/digest và biến thể có sẵn ở registry.
docker buildx imagetools inspect python:3.13-slim

# Xem context/metadata xây image và danh sách layer local.
docker history --no-trunc demo/pinning:baseline
docker image inspect demo/pinning:baseline \
  --format 'ImageID={{.Id}} Created={{.Created}} RootFS={{json .RootFS.Layers}}'

# Xem phiên bản builder và tiến trình build (nếu công cụ có sẵn).
docker buildx version
docker buildx ls
docker build --progress=plain -t demo/pinning:baseline .
```

Đọc `docker history` để nhận diện `RUN`/`COPY` và dấu hiệu build động; dùng `docker image inspect` để xem cấu hình và layer digest; dùng build log để quan sát cache. Cả ba nguồn bổ sung cho nhau, **không nguồn nào riêng lẻ chứng minh được toàn bộ chuỗi cung ứng an toàn hoặc tái lập**.

## 13. Bài tập tự kiểm tra

1. Vì sao `FROM python:3.13-slim` chưa đủ để khóa nội dung base image? Tham chiếu theo digest khác tag ở điểm nào?
2. Nếu base image là một manifest index đa nền tảng, tại sao còn cần cố định `--platform`?
3. Vì sao khóa `requests==X.Y.Z` chưa chắc đủ để tái lập toàn bộ Python environment nếu dependency bắc cầu và wheel chưa được kiểm soát?
4. `apt-get update && apt-get install package=version` có bảo đảm package đó tồn tại mãi trong repository không? Cần điều kiện gì ở nguồn?
5. Vì sao `COPY . .` có thể làm hai bản dựng từ cùng Git commit khác nhau?
6. Trong trường hợp nào `SOURCE_DATE_EPOCH` giúp ích, và vì sao chỉ đặt biến này chưa đủ?
7. Nếu hai lần `docker run` in cùng chuỗi, điều đó chứng minh mức độ tái lập nào? Có chứng minh hai image digest giống nhau không?
8. Vì sao BuildKit báo `CACHED` không phải bằng chứng nguồn package/URL bên ngoài vẫn như cũ?
9. Mọi base image trong multi-stage build có cần được kiểm soát không? Vì sao chỉ pin stage cuối chưa đủ?
10. Có những trường hợp nào image ID local giống nhưng artifact digest xuất registry khác?
11. Nếu pipeline có thể build một image giống về chức năng nhưng không giống byte, bạn sẽ so sánh những lớp thông tin nào để tìm nguyên nhân?
12. Làm cách nào để vừa dùng digest cố định phục vụ rollback, vừa tránh giữ một base image có lỗ hổng quá lâu?

### Gợi ý đối chiếu

- **Câu 1–2:** Tag có thể thay đổi; digest ràng buộc nội dung. Index đa nền tảng vẫn cần chọn biến thể platform cụ thể.
- **Câu 3–4:** Phải khóa dependency bắc cầu/hash và toolchain; repository OS cần snapshot/retention nếu muốn giữ package cũ.
- **Câu 5–6:** Context còn có file local/generated/metadata; epoch chỉ hữu ích khi các công cụ trong pipeline tuân theo nó.
- **Câu 7–8:** Output chức năng giống không chứng minh byte giống; cache chỉ tái sử dụng kết quả đã có, không khóa nguồn động.
- **Câu 9–10:** Build stage ảnh hưởng artifact cuối; config, nén, manifest/index và attestation có thể ảnh hưởng digest xuất bản.
- **Câu 11–12:** So sánh source, binary, layer, image config, manifest cùng builder metadata; cập nhật digest chủ động sau kiểm tra bảo mật.

Ghim đầu vào là quá trình biến một Docker build từ “tập lệnh phụ thuộc môi trường hiện tại” thành một quy trình có thể **giải thích, kiểm chứng và lặp lại trong những điều kiện đã định**. Khi kết hợp base digest, lockfile, kiểm soát build context, toolchain, platform, thời gian và provenance, nhóm vận hành sẽ giảm rủi ro lệch bản dựng, dễ phát hiện thay đổi bất thường và triển khai/rollback Docker image có căn cứ hơn.
