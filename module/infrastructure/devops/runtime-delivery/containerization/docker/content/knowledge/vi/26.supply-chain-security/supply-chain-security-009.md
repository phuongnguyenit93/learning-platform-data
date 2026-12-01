# Tái dựng image khi nền tảng hoặc phụ thuộc cần vá

## 1. Vấn đề: image đã build thành công không có nghĩa tiếp tục an toàn

Một image Docker có thể vượt qua unit test và quét bảo mật ở thời điểm phát hành, nhưng vài tuần sau xuất hiện lỗ hổng mới trong **base image, gói hệ điều hành, thư viện ngôn ngữ, công cụ runtime hoặc một phụ thuộc bắc cầu**. Dù source code của ứng dụng không đổi, image đã phát hành vẫn có thể chứa những thành phần cần được cập nhật.

Ví dụ: ứng dụng Python đang chạy bằng image tự xây từ `python:3.13-slim-bookworm`. Một bản vá bảo mật được nhà phân phối Debian hoặc dự án Python phát hành. Việc **restart container** đang chạy không tự thay filesystem hoặc binary được lấy từ image cũ. Nếu build lại mà BuildKit vẫn dùng layer cache hoặc Dockerfile pin một base digest cũ, artifact mới cũng có thể **chưa chứa bản vá**.

Vấn đề của bài học là hiểu và thực hiện vòng đời:

**Phát hiện → xác định thành phần bị ảnh hưởng → chọn bản vá → tái dựng image → kiểm chứng artifact → phát hành digest mới → thay container đang chạy → giám sát/rollback.**

Bài thuộc chương **An toàn chuỗi cung ứng** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, tập trung vào Docker Engine, image/container, Dockerfile, BuildKit, Compose, mạng/volume, kiểm soát tài nguyên và vận hành khi cần cập nhật bảo mật.

Sau bài học, bạn có thể:

1. Giải thích vì sao image bất biến phải được **tái dựng/phát hành** khi nền tảng hoặc thư viện cần vá, thay vì chỉ restart container.
2. Phân loại lỗi ở **base image, OS packages, language dependencies, build tools và ứng dụng**.
3. Hiểu sự khác nhau giữa **tag thay đổi**, **digest bất biến**, image ID nội bộ, manifest đa nền tảng và container đang chạy.
4. Hiểu vì sao `docker pull`, `docker compose pull`, `docker compose build` và `docker compose up` giải quyết **những khâu khác nhau**.
5. Sử dụng `--pull`, `--no-cache` và cơ chế vô hiệu hóa cache có chủ đích; không coi việc build thành công là chứng cứ bản vá đã hiện diện.
6. Cập nhật lockfile/phụ thuộc, dùng SBOM, vulnerability scanning, chính sách độ nghiêm trọng và advisory của nhà cung cấp để xác minh bản vá.
7. Thiết kế CI/CD có image digest, kiểm thử, quét, provenance/signature phù hợp, promotion và khả năng rollback.
8. Tái dựng và chạy một ứng dụng lab Python + Compose, kiểm tra image ID được triển khai mà không dùng image production.
9. Phân biệt **cần vá ngay** với **phải đánh giá tính khai thác và khả năng tương thích**; không nâng phiên bản bừa bãi.
10. Xử lý sự cố khi build cache cũ, registry tag chưa đổi, lockfile không đổi, container chưa recreate hoặc scanner vẫn báo CVE.

## 2. Bản vá cần đi qua những lớp nào?

### 2.1 Chuỗi cung ứng image nhiều lớp

Một container không chỉ chứa mã ứng dụng. Nó có thể gồm:

- Hệ điều hành/distribution base, thư viện nền và CA certificates.
- Runtime hoặc compiler như Node.js, Python, Java, .NET, Go.
- Các gói hệ điều hành cài thêm bằng `apt`, `apk` hoặc package manager khác.
- Các thư viện trực tiếp trong `package.json`, `requirements.txt`, `pom.xml`, `go.mod`.
- Phụ thuộc bắc cầu do các thư viện trực tiếp kéo theo.
- Binary tự tải từ Internet trong `RUN curl ...`, build tools và plugins.
- Artifacts copy từ các build stages khác.
- Cấu hình và chương trình của chính ứng dụng.

```mermaid
flowchart TB
    SOURCE["Source + dependency manifests + lockfiles"] --> BUILD["BuildKit / Dockerfile"]
    BASE["Base image / OS packages / language runtime"] --> BUILD
    TOOL["Build tools và third-party artifacts"] --> BUILD
    BUILD --> IMAGE["Image mới: layers + config + manifest"]
    IMAGE --> SBOM["SBOM + vulnerability scan"]
    IMAGE --> REG["Registry: release tag và digest"]
    REG --> DEPLOY["Compose/Engine deploy và recreate container"]
    DEPLOY --> VERIFY["Kiểm chứng runtime, metrics, logs và inventory"]
```

Nếu một thư viện OpenSSL do distribution cung cấp được vá, source Python của bạn **có thể không cần sửa** nhưng image chứa thư viện đó vẫn phải được xây lại từ gói đã vá. Ngược lại, nếu lỗ hổng nằm trong một package của ứng dụng được pin bởi lockfile, chỉ cập nhật base image sẽ **không sửa** package đó.

### 2.2 Ma trận nguồn lỗ hổng

| Vị trí bị ảnh hưởng | Ví dụ nguyên nhân | Thao tác cần xem xét | Cách kiểm chứng |
| --- | --- | --- | --- |
| **Base image** | Runtime hoặc OS base có advisory | Chọn base tag/digest có bản vá, build lại | Base digest, image scan, OS/runtime versions |
| **OS package cài thêm** | `apt-get install` lấy package cũ hoặc layer đã cache | Cập nhật nguồn gói, rebuild bước install | Package inventory + distro security advisory |
| **Thư viện trực tiếp** | Package được pin ở phiên bản bị ảnh hưởng | Cập nhật manifest + lockfile, test | Dependency tree, package versions, scanner |
| **Phụ thuộc bắc cầu** | Package con bị ảnh hưởng | Update parent/override phù hợp và regenerate lock | Lockfile + transitive dependency scan |
| **Build tool** | Compiler, plugin hay downloader có CVE | Update tool/build image và review artifact | Tool version, build trace, provenance |
| **Mã ứng dụng** | Lỗi trong code nghiệp vụ | Sửa source, thêm regression tests | Tests, code review, security tests |
| **Artifact tải thủ công** | Binary được download theo URL mutable | Xác minh checksum/signature, chọn artifact đã vá | Verified release digest/signature |
| **Platform-specific layer** | CVE ảnh hưởng riêng `amd64` hoặc `arm64` | Tái dựng và quét từng architecture được phát hành | Per-platform manifest/image/SBOM |

**Không có một lệnh Docker duy nhất tự vá đúng mọi lớp.** Cần tìm chính xác *thành phần bị ảnh hưởng* và *phiên bản thực sự nằm trong artifact đang triển khai*.

## 3. Bốn đối tượng không được đánh đồng: source, image, tag và container

### 3.1 Source code không thay đổi nhưng image có thể phải đổi

Một commit Git chỉ mô tả source và manifest. Với Dockerfile dạng:

```dockerfile
FROM python:3.13-slim-bookworm
COPY app.py /app/app.py
CMD ["python", "/app/app.py"]
```

nội dung image còn phụ thuộc vào **digest mà tag `python:3.13-slim-bookworm` trỏ tới** tại thời điểm build và hành vi builder/cache. Nếu upstream base được cập nhật, cùng Dockerfile có thể tạo image khác ở hai thời điểm.

Ngược lại, nếu BuildKit không lấy base mới hoặc Dockerfile đã pin digest cũ, source không đổi và image vẫn có thể cũ. Vì thế **một build run thành công không đồng nghĩa đã nhận bản vá mới**.

### 3.2 Tag là tên tham chiếu; digest là định danh nội dung

Ví dụ:

```text
example/app:1.2.3
example/app:security-2026-11
example/app@sha256:<digest-đã-xác-minh>
```

- **Tag** là tên dễ đọc để tham chiếu image; về nguyên tắc registry tag có thể được cập nhật sang manifest khác, trừ khi registry có chính sách immutable tags.
- **Digest** xác định nội dung của một object trong mô hình OCI/Docker registry. Digest thay đổi khi nội dung artifact tương ứng đổi.
- **Image ID** mà Docker Engine local hiển thị thường là digest của image config, **không được coi luôn bằng registry manifest digest**.
- Với multi-platform image, một **index/manifest list digest** có thể tham chiếu các **platform-specific manifest digests** khác nhau.

Không lấy timestamp, tag `latest` hay tên release làm bằng chứng duy nhất cho bản vá. Lưu đúng **digest của artifact đã quét, thử nghiệm và phê duyệt**.

### 3.3 Tại sao pin digest vừa tốt vừa tạo trách nhiệm?

Pin:

```dockerfile
# Ví dụ cú pháp; phải thay digest placeholder bằng digest thật được xác minh.
FROM python:3.13-slim-bookworm@sha256:<verified-digest>
```

giúp tránh việc một tag trôi âm thầm làm build thay đổi. Nhưng **digest bị pin không tự di chuyển khi vendor phát hành bản vá mới**. Để nhận bản vá, cần chủ động xác minh digest mới, sửa Dockerfile, review, build và thử nghiệm.

Đây không phải mâu thuẫn: **reproducibility** và **patch freshness** là hai mục tiêu phải được quản lý cùng nhau. Build có kiểm soát nghĩa là cập nhật có chủ đích, không phải để mọi lần build tự lấy phiên bản mới nhất bất kể tương thích.

### 3.4 Container đang chạy gắn với image ID lúc được tạo

```mermaid
flowchart LR
    OLD["Image digest A"] --> C1["Container hiện tại"]
    PATCH["Rebuild image → digest B"] --> REG["Registry/local image store"]
    REG --> RECREATE["Recreate / rollout container"]
    RECREATE --> C2["Container mới chạy digest B"]
    OLD -.->|"Restart container cũ không thay image"| C1
```

Nếu bạn tag image mới là `example/app:patched` nhưng chưa thay container đang chạy, process vẫn dùng filesystem của image cũ. **Build, push và deploy là ba thao tác khác nhau.**

## 4. Khi nào phải tái dựng image?

### 4.1 Các sự kiện kích hoạt

- Advisory/CVE mới của base OS, runtime hoặc package nằm trong image.
- Image scanner phát hiện dependency bị ảnh hưởng ở artifact đang chạy.
- Upstream base image phát hành bản vá bảo mật đã được nhà phân phối xác nhận.
- Language runtime cũ hết thời gian hỗ trợ bảo mật.
- Lockfile có package đã có fixed version phù hợp.
- Bộ CA certificates, trust store hoặc chính sách TLS cần cập nhật.
- Toolchain/builder đã có bản vá liên quan đến artifact trust.
- Một thành phần cần được rebuild vì chính sách định kỳ, dù source ứng dụng không đổi.
- Incident response yêu cầu thay credential bị lộ và **đảm bảo credential không bị nhúng vào image**.
- Một base distribution hoặc architecture cụ thể không còn được bảo trì.

**Không nên biến mọi lần phát hành patch thành nâng cấp major version không kiểm soát.** Phải xét độ ảnh hưởng, tính khai thác, bản vá sẵn có, khả năng tương thích và phương án phục hồi.

### 4.2 Có phải cứ xuất hiện CVE là cần dừng production ngay?

Không phải mọi CVE đều có cùng mức rủi ro. Cần kết hợp:

1. **Thành phần bị ảnh hưởng có thật trong image hoặc runtime không?**
2. **Phiên bản cài có thuộc khoảng bị ảnh hưởng không?**
3. **Nhà cung cấp/distribution đã có bản sửa hay backport chưa?**
4. **Ứng dụng có thực sự sử dụng code path dễ bị khai thác không?**
5. **Dịch vụ có lộ ra Internet hoặc vùng network tin cậy thấp không?**
6. **Đã có bằng chứng exploit thực tế hay cảnh báo khai thác tích cực chưa?**
7. **Có biện pháp giảm thiểu tạm nào đáng tin trước khi deploy patch không?**
8. **Bản vá có gây thay đổi API/ABI/schema/protocol không?**

CVSS và số lượng CVE giúp ưu tiên, nhưng **không phải tiêu chí duy nhất**. Thông tin khả năng khai thác, tác động nghiệp vụ, độ phơi nhiễm và advisory chính thức có thể làm một CVE ở mức severity thấp hơn trở thành ưu tiên cao.

### 4.3 Khi chưa có bản vá

Nếu chưa có fixed version:

- Xác minh chính xác affected package/path và vendor advisory.
- Xem có thể vô hiệu hóa tính năng hoặc giảm quyền/network exposure không.
- Cân nhắc thay package/base distribution bằng lựa chọn còn hỗ trợ khi khả thi.
- Giới hạn traffic, quyền process/container, egress và thông tin nhạy cảm.
- Tăng monitoring/alerting cho dấu hiệu khai thác.
- Tạo exception có owner, ngày hết hạn và điều kiện xem lại.
- Theo dõi advisory để tái dựng ngay khi có bản sửa phù hợp.

**Không xóa package/đổi major version bừa bãi trên production chỉ để làm sạch báo cáo scanner.**

## 5. Phân loại chính xác nguồn cần vá trước khi rebuild

### 5.1 Base image và gói hệ điều hành

Một base như `python:3.13-slim-bookworm` chứa các packages từ distro và runtime Python. Có hai hướng cập nhật:

- **Base image refresh:** upstream official/trusted image tag đã được xây lại với các bản vá OS/runtime.
- **OS package install/update trong Dockerfile:** layer `apt-get` hoặc `apk` của ứng dụng có thể cần chạy lại để nhận gói mới.

Nếu Dockerfile dùng image pin digest, dù upstream tag mới đã có bản vá, `--pull` cũng không tự thay digest đã pin. Cần chọn digest mới được xác minh.

**Cảnh báo:** phiên bản upstream hiển thị có thể vẫn “cũ” vì distribution đã **backport patch** mà không nâng số phiên bản upstream theo cách scanner mong đợi. Đối chiếu distro security advisory/changelog thay vì mặc định mọi version nhỏ hơn upstream là vulnerable.

### 5.2 Language dependency và lockfile

Với ứng dụng Node.js:

```text
package.json
package-lock.json
```

Với Python có thể là `requirements.txt` có version/hashes, một lockfile do package manager tạo hoặc file dự án tương ứng. Với Java có dependency graph/build tool và cơ chế lock hoặc BOM; với Go là `go.mod`/`go.sum`.

Một image được build lại từ **cùng lockfile vẫn cài phiên bản cũ**, kể cả khi upstream package đã có release vá. Cần update **manifest/lockfile** có kiểm soát, rồi chạy kiểm thử tương thích.

### 5.3 Phụ thuộc bắc cầu

CVE có thể nằm ở package **không xuất hiện trực tiếp** trong `package.json`. Package ấy được kéo bởi thư viện khác. Không nên chỉnh tay lockfile để thay một phiên bản bắc cầu nếu package manager có cơ chế quản lý dependency graph; cần dùng resolver, overrides/dependency constraints khi thích hợp, rồi review toàn bộ thay đổi.

Một dependency update có thể làm thay nhiều transitive packages. Do vậy cần chạy regression tests chứ không chỉ xem `npm ci` thành công.

### 5.4 Build dependency khác runtime dependency

Một compiler, bundler hoặc test framework có thể bị CVE nhưng **không có mặt trong runtime image**, đặc biệt khi dùng multi-stage build. Rủi ro của nó vẫn có thể ảnh hưởng **build pipeline** hoặc artifact được tạo (đầu độc kết quả build), nhưng không tự bằng rủi ro runtime của một thư viện đang nhận request từ Internet.

SBOM/scanner cần phản ánh **đúng stage/ảnh đang đánh giá**, không nhầm “builder dependency có CVE” với “runtime container có CVE”. Đồng thời phải có kiểm soát riêng cho builder trust.

## 6. Mutable tags, digest pinning và tần suất cập nhật

### 6.1 Tag có thể đổi nhưng container không tự theo

```bash
# Thao tác truy vấn/kéo image; không tái tạo container app đang chạy.
docker pull python:3.13-slim-bookworm
```

Sau lệnh trên, local image store có thể có phiên bản mới của base tag. **Container cũ không tự nâng cấp.** Image ứng dụng đã xây từ base cũ cũng không tự đổi. Cần **rebuild image ứng dụng**, rồi tạo lại container sử dụng image mới.

### 6.2 Registry source of truth: tag và digest

Khi dùng Buildx:

```bash
docker buildx imagetools inspect python:3.13-slim-bookworm
```

Lệnh cho thấy thông tin manifest/index trên registry theo quyền truy cập, driver và kết nối Internet. Trong môi trường multi-platform, đọc kỹ manifest digest và platform descriptors.

Không so sánh một **image ID local** với **manifest list digest** rồi kết luận chúng khác nhau nghĩa là image đã bị giả mạo. Phải so đúng đối tượng/digest cấp tương ứng.

### 6.3 Cập nhật base có kiểm soát

Một quy trình phù hợp:

1. Xác định base image và digest đang dùng ở image production.
2. Tìm phiên bản/digest ứng viên có patch theo advisory/nguồn image được tin cậy.
3. Xác minh support lifecycle, distribution, architecture và compatibility.
4. Cập nhật `FROM ...@sha256:...` nếu project pin digest, hoặc policy tag/rebuild nếu dùng tag.
5. Build lại, kiểm tra SBOM và security scan.
6. Test integration/performance trước khi promote.
7. Deploy **digest của artifact đã duyệt**, không phải một tag có thể bị thay ở giữa pipeline.
8. Theo dõi drift, ghi release record và tiếp tục chu kỳ cập nhật.

**Pinning không được trở thành lý do trì hoãn bản vá**; cần có bot hoặc workflow chủ động đề xuất digest mới kèm review.

## 7. BuildKit cache: nhanh hơn nhưng có thể che việc chưa cập nhật

### 7.1 Build cache làm gì?

BuildKit phân tích dependency giữa các steps, source, build parameters và layers. Nếu một step có input và cache key phù hợp, builder có thể **reuse kết quả cũ** thay vì chạy lại.

Điều này rất tốt cho tốc độ, nhưng với các lệnh lấy nội dung từ bên ngoài như:

```dockerfile
FROM debian:bookworm-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl \
 && rm -rf /var/lib/apt/lists/*
```

một step `RUN` có thể được cache nếu các điều kiện cache không thay đổi. **`apt-get update` nằm trong Dockerfile không đảm bảo nó sẽ thực thi ở mọi build.** Nếu bước này được reuse, packages trước đó có thể vẫn là phiên bản cũ.

### 7.2 Các cờ có vai trò khác nhau

| Cờ/lệnh | Tác dụng | Không đảm bảo |
| --- | --- | --- |
| `docker buildx build --pull ...` | Yêu cầu builder thử lấy base image mới hơn khi dùng tag | Không cập nhật digest đã pin, lockfile và mọi cached `RUN` theo mọi trường hợp |
| `docker buildx build --no-cache ...` | Không dùng cache cho các Dockerfile build steps | Không tự cập nhật phiên bản dependency bị pin hoặc digest cũ |
| `docker buildx build --pull --no-cache ...` | Fresh base resolution và thực thi lại steps theo cấu hình | Không tự sửa CVE nếu upstream chưa có fixed version |
| `docker compose build --pull ...` | Yêu cầu pull base cho service build trong ngữ cảnh Compose hỗ trợ | Không deploy container mới |
| `docker compose build --no-cache ...` | Rebuild không dùng layer cache cho service được chọn | Không tự đổi lockfile/`FROM` digest |
| `docker compose up -d ...` | Áp model/runtime và có thể recreate containers | Không phải lệnh quét CVE hoặc chọn bản vá |
| `docker compose pull` | Lấy service image từ registry theo cấu hình | Không tự rebuild image có `build:` từ base mới |

Không đưa `--no-cache` vào mọi build định kỳ mà không cân nhắc thời gian và tải registry. Dùng **cache có kiểm soát** cho build bình thường; khi nghi ngờ cached OS/package layer ngăn cập nhật, dùng rebuild sạch có chủ đích và so sánh kết quả.

### 7.3 Cẩn thận với external dependencies

Nếu `RUN curl https://example.invalid/tool/latest -o tool`, kết quả phụ thuộc vào nội dung remote tại thời điểm thực thi. Cache có thể giữ file cũ; `--no-cache` có thể lấy file mới mà **chưa hề được kiểm chứng**.

Giải pháp tốt hơn:

- Chọn phiên bản artifact cụ thể.
- Kiểm tra hash/signature từ kênh được tin cậy.
- Dùng HTTPS và registry/repository đáng tin.
- Lưu digest/version nguồn vào release metadata.
- Giới hạn egress và build secrets.
- Đánh giá lại nếu upstream artifact bị thay đổi.

**Freshness không thay thế trust.**

### 7.4 Secret mount và cache

BuildKit secret mounts được thiết kế để cấp secret tạm thời; **nội dung secret không nên được coi là input tự động làm thay cache key**. Nếu một build step phụ thuộc vào nội dung remote mà credential cho phép truy cập, thay credential không mặc nhiên làm artifact được download thay đổi hoặc bảo đảm step chạy lại.

Không đặt bí mật vào `ARG` chỉ để ép invalidate cache. Khi cần rebuild step phụ thuộc nguồn remote, dùng lựa chọn cache invalidation phi nhạy cảm được kiểm soát và kiểm tra artifact.

## 8. Cập nhật packages trong Dockerfile và source lockfile

### 8.1 OS packages nên cài có kỷ luật

Mẫu Debian-based:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates \
 && rm -rf /var/lib/apt/lists/*
```

Thực hành tốt:

- Kết hợp `apt-get update` và `apt-get install` trong **một `RUN`** để tránh dùng package index cũ từ một layer riêng.
- Không cài thêm tool hệ thống nếu ứng dụng không cần.
- Chọn distribution/repository còn được hỗ trợ.
- Khi khẩn cấp, rebuild với base và package lists cập nhật.
- Kiểm tra distro advisory để biết fixed version, đặc biệt với security backports.
- Kiểm tra runtime không chạy root nếu không cần.

`apt-get upgrade` trong Dockerfile **không phải chiến lược vá dài hạn duy nhất**: nó có thể làm build thay đổi khó dự đoán nếu không có snapshot/pinning và không thay việc cập nhật base/runtime có kiểm soát. Tùy chính sách, có thể chọn rebuilt base được bảo trì hoặc cập nhật gói có lựa chọn rõ.

### 8.2 Node.js: thay lockfile rồi build với `npm ci`

Ví dụ Dockerfile ứng dụng Node.js minh họa **giai đoạn cài production dependencies**:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-bookworm-slim AS prod-deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

FROM node:24-bookworm-slim
WORKDIR /app
ENV NODE_ENV=production
COPY --from=prod-deps /app/node_modules ./node_modules
COPY --chown=node:node package.json ./package.json
COPY --chown=node:node src ./src
USER node
CMD ["node", "src/server.js"]
```

Đây là template: source phải có `package.json`, `package-lock.json` và `src/server.js` hợp lệ. Nó không phải ứng dụng lab chính.

**Quy trình khi có CVE ở npm dependency**:

1. Kiểm tra package bị ảnh hưởng và fixed version từ advisory, package tree/SBOM.
2. Cập nhật manifest và lockfile bằng package manager, review thay đổi.
3. Chạy `npm ci` để xác nhận lockfile có thể cài lại một cách nhất quán.
4. Chạy tests/typechecks/build.
5. Build lại image với artifact và base đã phê duyệt.
6. Quét image mới và kiểm tra phiên bản package thực tế.
7. Triển khai đúng image digest đã kiểm thử.

`npm ci` **không tự chọn phiên bản mới hơn đã được vá** nếu lockfile vẫn pin bản cũ. `npm audit` có thể cung cấp thông tin, nhưng kết quả cần đối chiếu với advisory và tình huống sản phẩm; không dùng `npm audit fix --force` không review chỉ để làm sạch số CVE.

### 8.3 Python, Go và Java có yêu cầu tương tự

- **Python:** update dependency constraints/lockfile; có thể dùng file requirements với hashes (`pip install --require-hashes ...` khi tất cả deps có hashes hợp lệ), xây lại wheels/venv rồi scan image.
- **Go:** cập nhật `go.mod`/`go.sum` qua module tools, kiểm tra version module bắc cầu, recompile binary với toolchain đã vá; binary tĩnh có thể chứa các thư viện compile vào executable.
- **Java:** update dependency versions/BOM/build plugins và JDK/JRE image; test compatibility rồi xây lại JAR/native image. Chỉ update JRE chưa chắc sửa lỗ hổng thư viện trong application JAR.
- **.NET:** update NuGet dependencies/lock và .NET runtime/SDK images; build/test/scan lại.

**Điểm chung:** thay đổi nguồn/lockfile được review và artifact thực sự cài/biên dịch từ phiên bản đã vá.

### 8.4 Chống “dependency drift” giữa build và deploy

Có thể khác biệt giữa:

- Manifest khai báo trong repository.
- Lockfile đã commit.
- Packages thật trong image.
- SBOM scanner sinh ra.
- Thư viện tải động vào runtime (nếu ứng dụng làm vậy).

Không coi một `package.json` nhìn đúng là đủ. Cần đối chiếu **artifact đã build**. Việc container tự tải code/packages khi khởi động cũng nên được kiểm soát; nếu làm điều đó, image digest không còn mô tả đầy đủ những thành phần runtime đang được dùng.

## 9. Rebuild bảo mật khác với “bấm build lại”

### 9.1 Định nghĩa kết quả cần đạt

Một **security rebuild hợp lệ** cần có bằng chứng:

- Đã biết **image/digest cũ** và thành phần/phiên bản bị ảnh hưởng.
- Đã chọn base/package/dependency version có patch hoặc mitigation được chấp nhận.
- Image mới được build bởi builder/runner tin cậy từ source đã kiểm thử.
- Artifact mới có danh sách packages được dùng để kiểm tra CVE.
- Bản vá được chứng minh ở **đúng component**: version, distro fix status, package metadata hoặc advisory.
- CI tests, policy gates, scan và kiểm tra tương thích đạt.
- Release record gắn image digest đã phê duyệt.
- Đã recreate/rollout containers dùng artifact mới.
- Inventory runtime chứng minh không còn những instances bắt buộc phải thay chạy image cũ.
- Có phương án rollback/fix-forward và giám sát.

**Nếu một bước chưa xảy ra, “build success” chỉ là một kết quả trung gian.**

### 9.2 Cần build mới kể cả khi code không đổi

Với base tag đã có patch, đôi khi chỉ thay base digest và build lại là đủ. Với image chứa package OS cài từ repository, build cần chạy lại step install khi version chưa được cập nhật. Với dependency của ứng dụng, cần sửa lockfile.

Sau đó image digest mới có thể khác dù code Git không đổi. Đây là lý do phải theo dõi cả **source revision** và **dependency/base provenance**, thay vì chỉ dựa vào commit hash.

### 9.3 Khi image mới có cùng digest

Không khẳng định mọi build lại sẽ sinh ra digest khác. Nếu tất cả inputs giống nhau và build reproducible, hai lần build có thể tạo cùng nội dung/digest.

Điều đó **có thể đúng** nếu không có thành phần nào thay đổi. Nhưng nếu mục tiêu là vá CVE và image digest vẫn như cũ, phải kiểm tra xem:

- Upstream base/package đã có bản vá chưa?
- Dockerfile có pin digest cũ không?
- Lockfile đã thay chưa?
- Builder có dùng cache cũ không?
- Package bị ảnh hưởng có thật trong artifact không?
- Build đang chạy đúng platform không?
- Scanner có báo một CVE đã được distro backport hoặc false positive không?

Không cố thay digest bằng cách thêm timestamp nếu artifact thực chất chưa nhận patch. **Thay đổi định danh không phải bản vá.**

## 10. Quét CVE, SBOM, provenance và chữ ký: mỗi thứ chứng minh khác nhau

### 10.1 Quét image là đầu vào quyết định, không phải chân lý tuyệt đối

Vulnerability scanner đối chiếu packages trong image với dữ liệu advisory. Một báo cáo có thể:

- Chỉ ra package thực sự bị ảnh hưởng.
- Bỏ sót package đóng gói bất thường hoặc static binary.
- Gắn nhầm CVE khi distro đã backport patch.
- Có độ trễ so với advisory vendor.
- Báo một phụ thuộc không nằm trên đường runtime đang khai thác.
- Không phát hiện logic flaw hoặc malicious dependency không có CVE.

Do đó, scan phải đi cùng **vendor advisory, SBOM inventory và risk assessment**. Khi scanner khác kết quả, đừng tắt scan; hãy điều tra package identity, version normalization và dữ liệu nguồn.

### 10.2 SBOM trả lời câu hỏi “có những thành phần nào?”

**Software Bill of Materials (SBOM)** là inventory các components/dependencies và quan hệ có thể được ghi nhận trong một artifact.

Nó giúp:

- Xác định image nào chứa package bị ảnh hưởng khi có CVE mới.
- So sánh thành phần **trước/sau rebuild**.
- Hỗ trợ audit và vulnerability management.
- Đưa input cho scanner/VEX hoặc công cụ phân tích tương thích.

SBOM **không tự chứng minh** artifact an toàn hay được build từ source đã được tin cậy. Chất lượng SBOM phụ thuộc vào cách thu thập; một phần library động hoặc binary lạ có thể cần điều tra riêng.

### 10.3 Provenance trả lời câu hỏi “artifact được build bằng gì?”

Build provenance/attestation có thể ghi:

- Builder identity và cách build được khai báo.
- Source reference/commit.
- Build parameters và dependency inputs theo mode được hỗ trợ.
- Mối liên hệ giữa artifact và quá trình tạo nó.

**Lưu ý về bảo mật:** không đưa secrets vào `ARG`/parameters rồi tin rằng attestation sẽ tự redact. Provenance là **bằng chứng nguồn gốc**, không phải bộ lọc secret.

### 10.4 Chữ ký và policy xác minh artifact

Ký image/digest giúp xác nhận artifact được chứng thực bởi một identity/key được tin cậy theo policy. Nhưng chữ ký không đồng nghĩa CVE-free: **image bị lỗi vẫn có thể được ký hợp lệ**.

Để dùng trong deploy gate, có thể yêu cầu:

1. Registry và repository được phép.
2. Digest đúng artifact đã duyệt.
3. Signer identity/signature hợp lệ.
4. Provenance phù hợp pipeline được tin cậy.
5. Scan/SBOM/exception status thỏa chính sách tại thời điểm triển khai.
6. Thử nghiệm ứng dụng đạt.

Cơ chế cụ thể (cosign, notation hoặc công cụ tương tự) cần được cấu hình theo môi trường và chính sách; không mặc định Docker Compose tự xác minh chữ ký trước `up`.

### 10.5 Buildx SBOM/provenance tham khảo

Với builder/registry hỗ trợ attestation và quyền đã được cấp, ví dụ **khái niệm**:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --sbom=true \
  --provenance=true \
  -t registry.example.invalid/team/app:patched-release \
  --push \
  .
```

Lệnh trên **không phải bài lab để chạy nguyên xi**: registry domain là placeholder, cần login, multi-platform builder và nguồn code hợp lệ. Một số image stores/build drivers có khả năng lưu/hiển thị attestations khác nhau; cần xác minh artifact được đẩy lên registry thực sự có metadata mong muốn.

**Không ghép một SBOM từ source tùy ý với digest của một image khác rồi coi đó là bằng chứng.**

## 11. Tái dựng và quét theo kiến trúc CPU

### 11.1 Multi-platform manifest không phải một binary duy nhất

Khi phát hành image hỗ trợ:

```text
linux/amd64
linux/arm64
```

registry có thể lưu một index/manifest list trỏ tới **hai platform-specific images**. Một bản vá trên amd64 không tự chứng minh arm64 cũng có fixed packages.

Ví dụ Buildx:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.invalid/team/app:release-patched \
  --push .
```

Đây là mẫu cho pipeline đã cấu hình builder phù hợp, **không thực thi trong lab**.

### 11.2 Điểm cần kiểm tra

- Mỗi platform có base digest tương ứng, có thể khác package versions.
- Bản vá distro/runtime có sẵn cho mọi architecture được hỗ trợ chưa?
- Binary tự compile có đúng `GOARCH`/target architecture và toolchain không?
- Dependency tải riêng từng architecture có checksum/signature được xác minh không?
- Scanner/SBOM có đánh giá artifact đúng platform hay chỉ manifest tổng?
- CI có chạy smoke tests trên kiến trúc phù hợp hoặc dùng emulator có giới hạn không?

Một scanner báo image index sạch nhưng không phân tích đủ platform-specific layers có thể làm bạn hiểu nhầm mức độ bảo vệ. Gắn kết **digest cấp index và digest từng platform** vào inventory khi cần assurance cao.

### 11.3 Không quên rebuild các variants của một sản phẩm

Nếu tổ chức phát hành các variants như `alpine`, `debian-slim`, `debug`, `fips` hoặc `arm64`, một CVE trong shared dependency có thể yêu cầu rebuild **nhiều tags/artifacts**. Chỉ cập nhật `:latest` không thay thế các bản vẫn đang dùng ở staging/production/khách hàng.

## 12. Quy trình CI/CD khi một bản vá được phát hành

### 12.1 Pipeline theo các cổng kiểm soát

```mermaid
flowchart TD
    ALERT["Advisory / scanner alert / vendor patch"] --> INVENTORY["Tìm image, package, digest, environment bị ảnh hưởng"]
    INVENTORY --> DECIDE["Chọn fixed version / mitigation + mức ưu tiên"]
    DECIDE --> CHANGE["Update FROM digest / package lockfiles / build inputs"]
    CHANGE --> BUILD["Trusted BuildKit rebuild"]
    BUILD --> CHECK{"Scan + tests + policy PASS?"}
    CHECK -->|"Không"| HALT["Không promote; điều tra / exception có kiểm soát"]
    CHECK -->|"Có"| SIGN["Ghi SBOM, provenance, signature theo policy"]
    SIGN --> PUSH["Đẩy digest mới lên registry"]
    PUSH --> ROLL["Rollout có kiểm soát"]
    ROLL --> VALID["Kiểm tra running image ID/digest + app metrics"]
    VALID --> CLOSE["Đóng remediation ticket và cập nhật inventory"]
```

### 12.2 Gợi ý phân chia trách nhiệm

| Bước | Người/nhóm chịu trách nhiệm | Bằng chứng cần có |
| --- | --- | --- |
| Phát hiện và triage | Security/Platform/Owner | CVE/advisory, affected package, severity/exposure |
| Chọn bản vá | Application + Platform | Fixed version, compatibility/risk note |
| Update Dockerfile/lock | Developer/reviewer | Pull request, source diff, tests |
| Rebuild | CI trusted runner | Build logs an toàn, source revision, base digest |
| Scan và test | Security gate/QA | Scan report, SBOM, automated tests |
| Release promotion | Release owner | Image digest, signer, approval |
| Deploy | Operations/Platform | Change record, target environment, rollout outcome |
| Verify | Service owner/SRE | Runtime inventory, health, metrics, rollback readiness |
| Closure | Security/Owner | Bằng chứng remediate/exception, follow-up |

**Trách nhiệm phân tách** giúp tránh chuyện một người chỉ sửa tag rồi tự đánh dấu CVE đã được xử lý mà không kiểm tra runtime.

### 12.3 Điều gì nên được lưu trong release record?

Một bản ghi tối thiểu:

```text
release_id: patched-2026-11-example
service: orders-api
source_revision: <git-commit-đã-xác-minh>
base_image: <base-ref-và-digest-đã-xác-minh>
app_image_digest: sha256:<registry-manifest-digest>
platforms: linux/amd64, linux/arm64
patched_components: <package/fixed-version>
tests: PASS
vulnerability_policy: PASS / reviewed exception
sbom_ref: <artifact-được-gắn-đúng-digest>
provenance_ref: <attestation-được-xác-minh>
deployment_status: VERIFIED
rollback_digest: sha256:<digest-trước-đó>
```

Toàn bộ trường trong khối trên là **placeholder quy trình**, không phải chứng cứ đã có bản vá nào ở một hệ thống cụ thể.

### 12.4 Các điều kiện phải chặn deploy

- Không rõ image nào đang chạy hoặc không biết DB/host mục tiêu.
- Không xác định được fixed version cho component quan trọng.
- Bản vá không được phản ánh trong SBOM/package inventory.
- Scan còn lỗ hổng vượt policy mà không có exception được duyệt.
- Test tương thích/schema/data migration thất bại.
- Image mới không có digest/signature/provenance theo policy bắt buộc.
- Một platform được phát hành nhưng chưa build/scan/test.
- Không có phương án rollback hoặc khả năng khôi phục dữ liệu khi thay đổi tác động schema.

Không “tạm tắt hết scan” chỉ để phát hành nhanh trong sự cố khẩn cấp. Nếu cần ngoại lệ, phải có chủ sở hữu, mức rủi ro, thời hạn và biện pháp bù trừ được phê duyệt.

## 13. Thực hành A: dựng lại image Python khi base cần làm mới

**Mục tiêu:** tạo image ứng dụng từ base tag, ghi nhận identity trước và sau rebuild; hiểu sự khác nhau giữa `--pull`/`--no-cache` và thao tác recreate container. Bài thực hành **không cần CVE thật**, không đòi secret hoặc registry production.

**Điều kiện:** Docker Engine chạy Linux containers, Docker Compose plugin và BuildKit/Buildx hoạt động, có thể pull `python:3.13-slim-bookworm`, môi trường cho phép build/test, cổng host `18089` đang trống. Chạy trên Docker Engine **lab riêng** hoặc có quyền sử dụng được phê duyệt. Các lệnh shell dạng POSIX; môi trường Windows/PowerShell cần điều chỉnh cú pháp quoting và substitution.

### 13.1 Cấu trúc dự án

```text
rebuild-patch-lab-009/
├── Dockerfile
├── app.py
├── compose.yaml
└── .dockerignore
```

Project cố định tên `rebuild-patch-lab-009`. Trước khi chạy, bảo đảm tên này chưa được dùng trên Engine và không xung đột tài nguyên của người khác. **Không chạy trên Compose project production.**

### 13.2 Mã HTTP Python dùng standard library

Tạo `app.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import platform


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            status = 200
            body = b"ok\n"
        elif self.path == "/":
            status = 200
            info = (
                "revision=" + os.getenv("APP_REVISION", "lab")
                + " python=" + platform.python_version() + "\n"
            )
            body = info.encode("utf-8")
        else:
            status = 404
            body = b"not found\n"

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Đây là **server minh họa**, không có authentication/TLS/rate limiting và không phù hợp làm production HTTP server. Dùng standard library để tách rõ câu chuyện **base image patch** khỏi chuyện cập nhật external Python packages.

### 13.3 Dockerfile

Tạo `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm

WORKDIR /srv/app
COPY --chown=65532:65532 app.py /srv/app/app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 65532:65532
EXPOSE 8080
CMD ["python", "/srv/app/app.py"]
```

Giải thích:

- `FROM` dùng **base tag minh họa**, chưa pin digest; lab nhằm quan sát refresh khi base tag có thể thay.
- Không có `apt-get` hay thư viện Python ngoài; nếu base upstream đã được vá, rebuild với `--pull` có thể nhận bản vá.
- `COPY --chown` và `USER 65532` chạy process không phải root.
- `EXPOSE 8080` chỉ là metadata, **không publish cổng host**.
- Không có password/token trong Dockerfile.

**Production:** dùng base digest hoặc cơ chế update được phê duyệt, scan và đối chiếu support lifecycle. Không coi một tag cụ thể là “luôn đã vá” ở mọi thời điểm.

### 13.4 Compose file

Tạo `compose.yaml`:

```yaml
name: rebuild-patch-lab-009

services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: rebuild-patch-lab-009:local
    environment:
      APP_REVISION: lab
    ports:
      - "127.0.0.1:18089:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 4
      start_period: 5s
    restart: "no"
```

Chỉ có một service, không gắn volume dữ liệu và không chứa secret. Cổng host **chỉ bind loopback**; không phục vụ ra Internet. Với Docker context từ xa, loopback ở **host daemon**, không phải laptop có CLI; lab giả định Engine local.

### 13.5 .dockerignore

```dockerignore
.git
.venv/
__pycache__/
*.pyc
.env
.env.*
secrets/
backups/
*.pem
*.key
```

Dù lab không chứa credentials, thói quen loại bỏ các file không cần khỏi build context giúp tránh một rủi ro chuỗi cung ứng phổ biến. `.dockerignore` không thay quyền filesystem/secret manager.

### 13.6 Preflight

```bash
docker context show
docker version
docker compose version
docker buildx version
docker compose config --quiet
docker compose config --services
```

Xác minh Engine/project đúng. `config --quiet` chỉ kiểm tra model, không chạy container hoặc chứng minh image đã có bản vá.

### 13.7 Build và chạy lần đầu

```bash
docker compose build api
docker compose up -d api
docker compose ps
curl -i http://127.0.0.1:18089/health
curl -i http://127.0.0.1:18089/
```

Nếu image kéo/build thành công và app khởi động, `/health` trả HTTP 200 với body `ok`, trang `/` hiển thị app revision và Python version.

Ghi lại **image ID** local:

```bash
docker image inspect \
  --format '{{.Id}}' \
  rebuild-patch-lab-009:local
```

Lệnh cho biết local image ID, **không phải lúc nào cũng là registry manifest digest**. Ghi vào sổ thí nghiệm thay vì đổi tên artifact để tạo khác biệt giả.

### 13.8 Rebuild với fresh base và bước không cache

Trong lab:

```bash
docker compose build --pull --no-cache api
docker image inspect \
  --format '{{.Id}}' \
  rebuild-patch-lab-009:local
```

Ý nghĩa:

- `--pull` yêu cầu lấy base mới nếu có trên registry theo cơ chế builder.
- `--no-cache` tránh reuse build step cached result.
- Lệnh này **chỉ thay image local được gắn tag**, chưa tự thay container đang chạy.
- Nếu base upstream và source không đổi, image ID có thể **vẫn giống hoặc khác do metadata/tính tái lập build**; không xem ID khác là bằng chứng patch.
- Nếu source có digest pin cũ hoặc không có bản vá ở upstream, rebuild sạch không tự chữa CVE.

Để hiểu tính khả dụng của bản vá, cần **kiểm tra package/runtime versions và advisory**, không chỉ so image ID. Trong môi trường không có Internet, `--pull` có thể thất bại; đừng vượt policy bằng cách trỏ ngẫu nhiên sang registry không được phép.

### 13.9 Recreate container để áp image mới

```bash
docker compose up -d --force-recreate api
docker compose ps
curl -i http://127.0.0.1:18089/health
```

`--force-recreate` dùng để đảm bảo container được tạo lại trong lab ngay cả khi image/config có vẻ không đổi. Với production, rollout cần có chiến lược giữ availability, readiness, connection draining và backup nếu có state.

Kiểm tra **container runtime đang trỏ tới image ID nào**:

```bash
docker inspect \
  --format '{{.Image}}' \
  "$(docker compose ps -q api)"
```

Đối chiếu với local image ID đã ghi ở bước trước:

```bash
docker image inspect \
  --format '{{.Id}}' \
  rebuild-patch-lab-009:local
```

Hai giá trị này so được ở cấp **local image ID**. Nếu khác, container có thể vẫn dùng image khác/cũ, hoặc CLI đang trỏ context khác. Đừng so chúng trực tiếp với manifest index digest của registry.

### 13.10 Thử sự khác nhau giữa restart và recreate

Nếu chỉ:

```bash
docker compose restart api
```

thì Docker **restart container hiện có**, không lấy lại base image hay build image mới. Đây là lý do “restart để vá CVE trong filesystem layer” không đủ.

Khi có một image mới, một thao tác deploy/recreate mới cần thay container. Không nhầm `docker compose pull` với `up` hoặc `restart`.

### 13.11 Dọn lab

```bash
docker compose down
```

Lệnh dừng/gỡ container/network theo project; image build local vẫn có thể còn. Nếu không còn container dùng và đã xác minh đúng image lab:

```bash
docker image rm rebuild-patch-lab-009:local
```

Không chạy `docker system prune -a` hoặc xóa images/volumes của các dự án khác chỉ để dọn lab. Bài này không khai báo named volumes.

## 14. Thực hành B: cập nhật một dependency bị ảnh hưởng

**Mục tiêu:** hiểu vì sao chỉ chạy `--pull --no-cache` vẫn không đủ nếu CVE nằm trong thư viện được pin ở lockfile.

### 14.1 Tình huống ứng dụng Node.js

Giả sử `package-lock.json` khóa một dependency ở version bị ảnh hưởng. Dockerfile có:

```dockerfile
FROM node:24-bookworm-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src ./src
USER node
CMD ["node", "src/server.js"]
```

Cần có app `src/server.js` hợp lệ; đây là **mẫu nghiên cứu**, không phải lab chạy độc lập như phần 13.

Ngay cả khi làm:

```bash
docker buildx build --pull --no-cache -t example/node-app:test --load .
```

`npm ci` vẫn cố dùng dependency versions từ lockfile. Nếu lockfile chưa thay, rebuild có thể **tái tạo đúng package bị ảnh hưởng**.

### 14.2 Quy trình update dependency có kiểm soát

Trong nhánh phát triển đã được phép:

1. Xác nhận advisory và package bị ảnh hưởng, bao gồm transitive dependencies.
2. Xác định fixed version phù hợp semantic version/compatibility.
3. Dùng package manager cập nhật dependency với phiên bản được duyệt.
4. Commit đồng thời manifest và lockfile đã thay.
5. Chạy `npm ci` từ lockfile mới trong môi trường sạch.
6. Chạy unit/integration tests, API compatibility và smoke tests.
7. Build lại image từ lockfile mới, scan artifact.
8. Promote đúng image digest và rollout với quan sát.

**Không có một version package cụ thể được khuyến nghị trong bài**, vì CVE, advisory và fixed versions phụ thuộc vào thời điểm và project thực tế. Không nâng mọi package lên phiên bản cao nhất chỉ để thấy dependency scanner ít cảnh báo.

### 14.3 Kiểm tra dependency tree mà không lộ secrets

Ví dụ công cụ Node:

```bash
npm ci
npm ls --all
npm audit --omit=dev
```

Đây là các lệnh tham khảo trong một repo Node hợp lệ, không phải bước bắt buộc của lab Python. `npm ls --all` có thể trả exit code khác 0 khi dependency tree có vấn đề; `npm audit` có thể cần mạng và dữ liệu advisory phù hợp. Không in `.npmrc` chứa registry token lên log.

**Không dùng `npm audit fix --force` trong production branch mà chưa review/test**, vì nó có thể kéo thay đổi major và tạo lỗi tương thích.

### 14.4 Ghi bằng chứng sau update

Một báo cáo có thể ghi:

```text
affected_component: <package>
old_version: <installed-version>
fixed_version: <approved-version>
source_manifest_updated: yes
lockfile_updated: yes
image_digest_changed: checked
artifact_scan: PASS / exception-with-owner
unit_tests: PASS
integration_tests: PASS
rollout_verified: yes
```

Đây là template, không phải kết quả đã thực thi. Nếu scan vẫn báo CVE, quay lại xác minh package thực tế và distro/vendor advisory.

## 15. Triển khai image vá mà không phá vỡ ứng dụng

### 15.1 Release bằng digest thay vì tag mutable

Một cách quản lý phù hợp:

```yaml
services:
  api:
    # Digest ở đây là placeholder, cần thay bằng manifest digest thật.
    image: registry.example.invalid/team/orders-api@sha256:<approved-digest>
```

Docker Compose có thể tham chiếu image bằng digest. Khi release bản vá:

1. Thay digest được tham chiếu trong tệp triển khai hoặc hệ thống cấu hình.
2. Kiểm tra quyền registry và image thực tồn tại trên các platforms cần thiết.
3. Xác minh signature/provenance/scan theo policy.
4. Gọi Compose deploy phù hợp để tạo containers sử dụng artifact mới.
5. Đợi health/readiness rồi kiểm tra đường request quan trọng.
6. Ghi container/image inventory sau rollout.

**Không phải mọi tệp Compose có thể dùng placeholder như trên**; cần điền digest đã xác minh trước khi thực thi.

### 15.2 `docker compose pull` chưa đủ

Với service dùng `image:` từ registry:

```bash
docker compose pull api
docker compose up -d api
```

Trong môi trường cho phép, chuỗi này có thể cập nhật image local và áp model để container dùng image mới, nhưng **điều kiện recreate và pull policy** phụ thuộc trạng thái/config và phiên bản Compose. Để bảo đảm chọn đúng artifact, dùng digest/version cụ thể và kiểm tra image ID thực tế sau deploy.

Với service có `build:`, `docker compose pull` **không thay thế việc rebuild Dockerfile** từ base/package đã vá. Cần chạy `docker compose build --pull ...` hoặc xây artifact qua CI rồi dùng `image:` từ registry.

### 15.3 `docker compose restart` không triển khai image mới

```bash
docker compose restart api
```

Lệnh chỉ restart containers theo phạm vi được chọn, **không build, không thay image ID**, không thay toàn bộ environment/mount config mới. Dùng nó sau `docker pull` mà không recreate không giải quyết lỗ hổng trong image đã dùng.

### 15.4 Rủi ro trạng thái và dữ liệu

Một image mới có thể thay:

- Runtime ABI và thư viện hệ điều hành.
- TLS defaults/certificate authorities.
- Language runtime behavior.
- Application dependency APIs.
- DB client/protocol handling.
- File ownership và volume mount permissions.
- Healthcheck output hoặc signal handling.

Bản vá bảo mật vẫn phải được test như một release. Với database, **không xóa volume** để triển khai image mới. Nếu schema migration cần thiết, thực hiện job migration có kiểm soát, bảo đảm tương thích app cũ/mới và có backup/rollback plan.

### 15.5 Rollout và rollback có kiểm soát

Một quy trình production có thể gồm:

- Deploy lên staging với dữ liệu giả/đã bảo vệ.
- Smoke/integration/performance tests và kiểm tra bảo mật.
- Canary hoặc blue/green khi kiến trúc cho phép.
- Theo dõi lỗi HTTP, latency, CPU/RAM/PIDs và kết nối downstream.
- Giữ digest bản cũ trong release registry cho rollback **nếu policy cho phép và rủi ro chấp nhận được**.
- Không rollback trở lại image có lỗ hổng đang bị khai thác chỉ vì bản mới có một lỗi nhẹ mà không đánh giá rủi ro; cân nhắc fix-forward hoặc mitigation.

Compose standalone không tự cung cấp HA đa node hay canary traffic routing. Cần hạ tầng/điều phối và quy trình tương ứng nếu yêu cầu zero-downtime.

## 16. Khi nào nên dùng rebuild định kỳ và khi nào khẩn cấp?

### 16.1 Hai nhịp vận hành bổ sung cho nhau

**Rebuild định kỳ** giúp hấp thụ những cập nhật security/quality đã được phân phối theo kế hoạch, dù ứng dụng không có code changes. Có thể triển khai cùng dependency update bot, image scanning và lịch review.

**Rebuild khẩn cấp** xảy ra khi có lỗ hổng nghiêm trọng liên quan đến thành phần đang chạy, exploit khả thi hoặc yêu cầu tuân thủ gấp. Nó cần quy trình rút gọn có phê duyệt nhưng **không bỏ qua xác minh artifact và runtime**.

### 16.2 Ưu tiên theo mức phơi nhiễm

Ví dụ:

| Trường hợp | Cách ưu tiên |
| --- | --- |
| RCE trong runtime package của API public, có exploit thực tế | Điều tra và ưu tiên giảm thiểu/vá khẩn cấp |
| CVE chỉ trong build tool được chạy trên trusted CI | Đánh giá ảnh hưởng tới build pipeline/supply chain và kế hoạch update |
| Package đã được distro backport patch | Xác minh vendor advisory, tránh kết luận sai từ upstream version |
| Thư viện nằm trong final image nhưng không có code path sử dụng | Vẫn đánh giá exposure và policy; có thể cần giảm thiểu hoặc cleanup |
| Dependency dev không có trong final image nhưng có trong build | Cần đánh giá builder trust thay vì chỉ runtime exposure |
| Base distribution hết hỗ trợ | Lập migration base/runtime rõ ràng, không trông chờ security patch tiếp |
| Không có bản vá từ upstream | Mitigation, exception được kiểm soát, theo dõi advisory |

**Tái dựng định kỳ không thay việc theo dõi CVE liên tục**, còn hotfix không thay chiến lược cập nhật dài hạn.

### 16.3 Chỉ số đội vận hành nên theo dõi

- Số image deployments đang dùng digest bị ảnh hưởng.
- **Thời gian từ advisory đến triage**, từ patch available đến build/deploy.
- Tỷ lệ images chạy trên base ngoài support.
- Tuổi của base/runtime/dependency versions theo policy.
- Số policy exceptions, owner và thời hạn.
- Tỷ lệ release có SBOM/provenance/signature theo yêu cầu.
- Số trường hợp scan PASS nhưng runtime chưa dùng image mới.
- Tỷ lệ rollback/hotfix regression và mức bao phủ tests.
- Trạng thái các platforms/variants còn cần vá.

Mục tiêu là **giảm thời gian phơi nhiễm và tăng độ tin cậy**, không chạy nhiều lệnh rebuild chỉ để làm đẹp dashboard.

## 17. Runbook sự cố: CVE xuất hiện trong image đang chạy

### 17.1 Chuẩn bị trước khi nhận alert

Đội vận hành nên lưu inventory:

- Environment, service, owner, criticality.
- Registry URL và image digest đang deploy.
- Image platforms và các variants.
- Base OS/runtime và image creation/build provenance.
- SBOM/dependency inventory.
- Build source revision, Dockerfile/lockfile.
- Người có quyền release, backup/rollback và các yếu tố phụ thuộc.

Không có inventory, rất dễ sửa một tag trong source nhưng bỏ sót production image đang chạy từ digest khác.

### 17.2 Triage trong 8 bước

1. **Xác nhận alert:** CVE/advisory, affected/fixed versions và thành phần.
2. **Định vị:** artifact digests và environments nào thật sự chứa component đó?
3. **Phân loại exposure:** public/private, runtime/build-time, platform, exploit evidence, blast radius.
4. **Chọn mitigation tạm:** nếu cần, WAF/network control, disable feature, deny risky traffic, quyền tối thiểu; phải test tác động.
5. **Chọn patch artifact:** base digest, OS package hoặc lockfile version đã được phê duyệt.
6. **Build và kiểm tra:** CI trusted runner, SBOM/scanner, tests và provenance.
7. **Deploy:** đúng digest, rollout có kiểm soát, xác minh instances không còn dùng artifact cũ.
8. **Kết thúc:** audit, metrics, bằng chứng bản vá, update inventory và bài học phòng ngừa.

### 17.3 Không chữa cháy bằng cách chạy `apt upgrade` trong container đang chạy

Một số người có thể vào container rồi chạy:

```bash
# Không phải cách phát hành bản vá container nên dựa vào.
docker exec -it <container-id> sh
# rồi chạy package-manager upgrade thủ công
```

Cách này làm thay đổi **writable layer của một container cụ thể**, không cập nhật image artifact, không kiểm soát các replicas khác và có thể mất khi container bị recreate. Nó gây configuration drift và khó audit/rollback.

**Tái dựng image từ nguồn được kiểm soát, scan/test và deploy artifact mới** mới là cách sửa đúng theo mô hình immutable infrastructure. Chỉ thao tác khẩn cấp trong container nếu đã có runbook và phân tích rủi ro, không coi đó là kết quả vá chính thức.

## 18. Sự cố thường gặp khi tái dựng image

| Hiện tượng | Nguyên nhân thường gặp | Hướng chẩn đoán/khắc phục |
| --- | --- | --- |
| Build thành công nhưng scanner vẫn báo CVE base | `FROM` pin digest cũ, upstream chưa vá, scanner lag/backport | So base digest, distro advisory, updated base candidate |
| `--pull` không thay base | Digest đã pin hoặc registry tag chưa đổi | Cập nhật digest theo policy, không đổ lỗi cho cache ngay |
| `--no-cache` vẫn giữ package vulnerable | Package bị pin ở lockfile/requirements | Update manifest + lockfile, verify package installed |
| Bản vá OS chưa có dù base tag mới | Distro chưa phát hành gói fixed cho architecture | Đối chiếu distro advisory, mitigation/exception |
| Scanner bảo CVE đã fix nhưng version string “cũ” | Distro backport giữ upstream version | Kiểm tra package release/build, vendor security status |
| `docker pull` xong app vẫn vulnerable | Chỉ cập nhật image local, chưa rebuild/apply | Rebuild app và recreate container, verify image ID |
| `docker compose pull` xong app vẫn chạy bản cũ | Service có `build:` hoặc chưa `up` | Xác định nguồn image, build/pull đúng loại và recreate |
| `docker compose restart` không nhận patch | Restart không đổi image filesystem | Áp image digest mới bằng rollout/recreate |
| Image tag mới nhưng digest không đổi | Artifact thực không thay hoặc tag chỉ đổi tên | Xác định package/version/vulnerability fixed, không tin tên tag |
| Digest mới nhưng package version vẫn vulnerable | Chỉ đổi metadata hoặc dependency update sai chỗ | Xem SBOM và installed package trong final image |
| Node dependency vẫn cũ sau rebuild | `npm ci` dùng lockfile cũ | Cập nhật package-lock với review, test rồi build |
| Python package vẫn cũ | Requirements/lock bị pin | Update constraints/hashes/lock, verify installed versions |
| Go binary vẫn báo CVE dù base đã đổi | Library compile vào binary/toolchain cũ | Rebuild binary bằng fixed module/toolchain và scan |
| Multi-platform chỉ có amd64 được vá | Build/scan không bao phủ arm64 | Kiểm tra từng manifest/platform; build lại variants |
| CI scanner PASS nhưng production alert không hết | Deploy chưa thay image IDs hoặc alert inventory stale | Kiểm tra runtime digest/IDs và inventory update |
| Scan reports từ hai công cụ khác nhau | Data sources/package identity khác | So evidence, distro advisory, scanner version |
| Build cache có kết quả cũ | External inputs không nằm trong cache key | Rebuild có chủ đích, kiểm tra remote artifact trust |
| Dùng `RUN curl latest` lấy artifact nguy hiểm | Mutable URL, không checksum | Pin version/digest, verify signature/hash |
| Rebuild tăng lỗi HTTP sau release | Runtime/API incompatibility | Smoke/regression tests, canary, fix-forward/rollback có đánh giá |
| Container startup fail vì UID/volume | Base image/user/paths thay đổi | Kiểm tra ownership, mounts, non-root compatibility |
| Image mới không pull được | Registry auth, repository policy, kiến trúc sai | Kiểm tra digest/manifest/platform, quyền và network |
| Cùng tag nhưng nodes chạy image khác nhau | Tag mutable và cache local khác nhau | Deploy bằng digest và xác minh per-instance |
| Scan image dev sạch nhưng production vẫn bị ảnh hưởng | Scan nhầm image/stage/platform | Đối chiếu đúng digest production |
| CI thiếu SBOM/attestation khi push | Builder/registry không hỗ trợ hoặc metadata không được lưu | Kiểm tra buildx driver, registry artifacts, pipeline |
| Có secret trong provenance/log | Dùng token qua build ARG hoặc in config | Rotate, chuyển sang secret mounts, bảo vệ logs/artifacts |
| `docker system prune` xóa dữ liệu không liên quan | Dùng lệnh dọn toàn Engine để “buộc lấy bản mới” | Không prune bừa; chọn build flags và đúng project |
| Rollback app nhưng database đã migrate | DB state không đảo ngược theo image | Expand-contract, DB migration plan, backup/fix-forward |

### 18.1 Quy trình debug từ nhẹ tới sâu

1. **Đúng Engine/context?** `docker context show`.
2. **Đúng project/service/image?** `docker compose config --services`, `docker compose ps -a`.
3. **Đúng base digest?** Kiểm tra `FROM` và registry digest theo cách được cho phép.
4. **Đúng lockfile?** Xem dependency update được commit và cài trong build không.
5. **Build có thực sự chạy lại step cần patch?** Xem BuildKit logs và lựa chọn cache.
6. **Final image đã chứa fixed package?** Đối chiếu SBOM/scanner/vendor advisory.
7. **Artifact nào được push/promote?** Ghi registry manifest digest.
8. **Container đang chạy artifact nào?** So image ID/digest của deployment thực.
9. **Ứng dụng khỏe sau deploy?** Healthcheck, logs, metrics, smoke tests.
10. **Inventory/security alert đã đồng bộ?** Ghi lại bằng chứng và xử lý false positive theo policy.

Không gửi raw `docker inspect` chứa environment secrets hoặc logs nhạy cảm lên kênh công khai chỉ để debug một CVE.

## 19. Checklist tái dựng image an toàn

### Trước khi build

- [ ] Đã xác định CVE/advisory, affected/fixed packages và mức độ phơi nhiễm.
- [ ] Biết image digest thực đang chạy ở từng môi trường/platform.
- [ ] Đã chọn fixed base digest hoặc dependency versions được review.
- [ ] Manifest/lockfiles đã được cập nhật theo đúng package manager.
- [ ] Distro backports và scanner false positives được điều tra khi cần.
- [ ] Dockerfile không tải binary mutable không checksum/signature.
- [ ] Không có secret trong `ARG`, `ENV`, source, build context hoặc logs.
- [ ] CI builder và dependency sources được tin cậy.
- [ ] Dự kiến những cached steps nào cần invalidate.
- [ ] Có compatibility tests và rollback plan nếu runtime/OS thay đổi.

### Sau build và trước release

- [ ] Build chạy thành công trên các target platforms.
- [ ] Base/package versions trong final image đã được kiểm tra.
- [ ] SBOM gắn đúng image digest/version.
- [ ] Vulnerability scan thỏa policy hoặc có exception được duyệt.
- [ ] Unit/integration tests, startup và readiness checks đạt.
- [ ] Provenance/signature có mặt và được xác minh theo policy nếu bắt buộc.
- [ ] Image digest được lưu trong release record.
- [ ] Không để provenance/cache/logs lộ token build.
- [ ] Không chỉ đổi tag/timestamp để tạo cảm giác đã vá.
- [ ] Không dùng artifact khác với image đã test để deploy.

### Trong rollout và sau deploy

- [ ] Đúng Docker context, Compose project và môi trường đích.
- [ ] Đã recreate/rollout containers để dùng image mới.
- [ ] Kiểm tra runtime image ID/manifest digest theo đúng cấp so sánh.
- [ ] Tất cả service replicas/variants bắt buộc đã được cập nhật.
- [ ] Không xóa database/volumes để “cài bản vá”.
- [ ] Healthcheck/smoke tests và metrics không báo regression.
- [ ] Có giám sát error rate, latency, CPU/RAM/PIDs và logs.
- [ ] Không rollback về một image có lỗ hổng không chấp nhận được nếu thiếu đánh giá rủi ro.
- [ ] Security inventory/ticket cập nhật bằng chứng fix.
- [ ] Lịch đánh giá bản vá tiếp theo và owner đã rõ.

## 20. Câu hỏi tự kiểm tra

1. **Vì sao source code không đổi nhưng Docker image vẫn cần rebuild?** Base/runtime/OS packages hoặc dependencies có thể cần bản vá.
2. **Restart container có tự lấy base image mới không?** Không; container cũ vẫn dùng image ID lúc được tạo.
3. **`docker pull` có tự rebuild image ứng dụng được dựng từ base đó không?** Không.
4. **Tag và digest khác nhau như thế nào?** Tag là reference có thể được cập nhật, digest định danh nội dung artifact theo cấp manifest/config liên quan.
5. **Image ID local có luôn bằng registry multi-platform index digest không?** Không.
6. **Pin `FROM@sha256` có tự nhận bản vá mới không?** Không; cần chọn và cập nhật digest được duyệt.
7. **`--pull` có tác dụng gì trong rebuild?** Yêu cầu cập nhật base resolution khi dùng tag theo cơ chế builder.
8. **`--no-cache` có tự update lockfile không?** Không.
9. **Vì sao `apt-get update` trong Dockerfile có thể chưa chạy?** Build layer có thể được reuse từ cache.
10. **Cách nhận bản vá OS package đúng?** Chọn nguồn/base đã vá, thực thi lại bước install khi cần, đối chiếu distro advisory và quét artifact.
11. **Nếu scanner thấy package upstream version cũ, luôn là lỗ hổng chưa fix?** Không; distro có thể backport security patch.
12. **`npm ci` có tự chọn fixed dependency mới khi package-lock vẫn cũ không?** Không.
13. **Vì sao phải xét phụ thuộc bắc cầu?** CVE có thể nằm ở package chỉ được kéo bởi thư viện khác.
14. **Builder-stage CVE có phải luôn là runtime CVE?** Không; nhưng vẫn có thể tạo rủi ro cho build pipeline/supply chain.
15. **SBOM trả lời câu hỏi gì?** Artifact có những components/dependencies nào theo khả năng inventory.
16. **SBOM có chứng minh image không có CVE không?** Không.
17. **Provenance có thể chứng minh điều gì?** Thông tin về builder/source/parameters theo attestation, không phải an toàn tuyệt đối.
18. **Image signature có chứng minh image đã vá CVE không?** Không; nó hỗ trợ xác minh artifact/signer, cần scan/test riêng.
19. **Vì sao cần quét từng architecture?** Multi-platform index có thể trỏ tới layers và packages khác nhau theo kiến trúc.
20. **Có nên dùng `npm audit fix --force` không review trên nhánh production?** Không; có thể kéo major changes và gây regression.
21. **Vì sao không dùng `RUN curl latest` để cập nhật tool?** Nguồn mutable khó kiểm chứng; cần version, checksum/signature.
22. **Khi scanner báo CVE mà vendor nói đã backport, nên làm gì?** Đối chiếu package release/advisory và document kết luận theo policy.
23. **Nếu image digest mới nhưng container vẫn dùng ID cũ, bản vá đã được triển khai chưa?** Chưa ở container đó.
24. **Lệnh `docker compose restart` có thay image không?** Không.
25. **`docker compose pull` có thay `compose build` để vá base của image tự build không?** Không.
26. **Có nên chạy `apt upgrade` trong container production để vá chính thức?** Không theo mô hình immutable images; cần rebuild/deploy image mới.
27. **Vì sao cần giữ image digest cũ cho rollback nhưng vẫn cân nhắc CVE?** Rollback phục hồi chức năng nhưng có thể tái mở lỗ hổng; phải đánh giá rủi ro.
28. **Khi nào hotfix cần được ưu tiên?** Khi exposure/exploitability/tác động nghiệp vụ và advisory cho thấy rủi ro cao.
29. **Không có fixed version thì nên làm gì?** Mitigation, exception có owner/thời hạn và tiếp tục theo dõi.
30. **Vì sao một build thành công không đủ để đóng remediation ticket?** Chưa chứng minh package đã vá hoặc runtime đã chạy image mới.
31. **Nếu Go binary chứa library vulnerable, đổi base có đủ không?** Không nhất thiết; có thể cần update module/toolchain và recompile.
32. **Nếu CVE chỉ có trên linux/arm64, có cần quét đúng platform không?** Có, vì per-platform artifacts có thể khác nhau.
33. **`--no-cache` có nên bật ở tất cả build mãi mãi không?** Không mặc định; chọn chính sách cache và invalidate đúng lúc, cân bằng tốc độ và bằng chứng patch.
34. **Vì sao cần kiểm tra application compatibility sau vá base?** Runtime/ABI/TLS/CA/permission thay đổi có thể làm app hỏng.
35. **Ba bằng chứng cuối cùng quan trọng là gì?** Artifact chứa fixed component, image digest đã được kiểm thử, và các containers thực sự chạy artifact đó.

**Ghi nhớ:** **Vá một Docker image không phải là restart container hay thay tên tag.** Khi base platform, OS package, runtime hoặc dependency cần cập nhật, hãy **xác định component và fixed version → sửa base digest/lockfile → rebuild với cache có kiểm soát → xác minh SBOM/scan/tests → phát hành artifact digest được duyệt → recreate/rollout containers → kiểm tra runtime inventory**. Kết hợp thông tin advisory, distro backports, multi-platform coverage, provenance/signatures và kế hoạch rollback. Đừng bỏ qua bước cuối: **bản vá chỉ thực sự có hiệu lực với workload khi những container phục vụ đang chạy image có thành phần đã được sửa**.

