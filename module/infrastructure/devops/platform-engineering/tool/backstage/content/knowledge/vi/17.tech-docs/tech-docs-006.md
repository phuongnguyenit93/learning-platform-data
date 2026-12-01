# Sử dụng techdocs-cli hoặc image sinh tài liệu tương thích

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích luồng tạo và phục vụ tài liệu của TechDocs trong Backstage.
2. Chuẩn bị cấu trúc tài liệu với `catalog-info.yaml`, `mkdocs.yml` và thư mục `docs/`.
3. Dùng `techdocs-cli serve` để xem trước tài liệu trong giao diện gần với Backstage.
4. Dùng `techdocs-cli generate` để tạo site tĩnh, chọn engine và thư mục đầu ra.
5. Chọn Docker image generator tương thích, hoặc cài engine cùng plugin trên môi trường chạy CLI.
6. Xây dựng custom generator image có phiên bản cố định để dùng chung trong máy phát triển và CI/CD.
7. Dùng MkDocs hoặc Zensical đúng với cấu hình engine của entity.
8. Publish site đã build lên storage và cấu hình TechDocs backend để phục vụ tài liệu.
9. Kiểm tra tính tương thích, quyền truy cập, plugin, output metadata và xử lý lỗi thường gặp.

> **Ngữ cảnh DEVOPS_BACKSTAGE:** Portal kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời tích hợp công cụ DevOps, quản lý danh tính và triển khai an toàn. TechDocs giúp mỗi Component có tài liệu gắn với entity trong Catalog. Dùng CLI hoặc generator image nhất quán giúp nhóm Platform Engineering xem trước, build và publish tài liệu theo cùng một quy trình có thể lặp lại.

## 1. TechDocs tạo tài liệu như thế nào?

TechDocs biến tài liệu Markdown và cấu hình của một repository thành một website tĩnh. Backstage liên kết website đó với entity trong Software Catalog, sau đó hiển thị nội dung trong tab TechDocs của entity.

Một dự án thông thường có cấu trúc:

```text
payment-api/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    ├── index.md
    ├── architecture.md
    ├── operations/
    │   └── runbook.md
    └── assets/
        └── architecture.png
```

Vai trò của từng phần:

| Thành phần | Vai trò |
| --- | --- |
| `catalog-info.yaml` | Đăng ký Component và chỉ ra nguồn tài liệu TechDocs |
| `mkdocs.yml` | Cấu hình site, navigation, theme và plugin của MkDocs |
| `docs/` | Chứa Markdown, hình ảnh và tài nguyên tài liệu |
| `site/` | Thư mục output tĩnh sau khi generate |
| `techdocs_metadata.json` | Metadata do TechDocs tạo, bao gồm content hash/etag để hỗ trợ nhận biết thay đổi |

Luồng tổng quát:

```mermaid
flowchart TD
    SRC[Repository: catalog-info.yaml, mkdocs.yml, docs/] --> PREP[Prepare source]
    PREP --> ENGINE[MkDocs hoặc Zensical]
    ENGINE --> SITE[Static site + techdocs_metadata.json]
    SITE --> PUB[Publish to storage]
    PUB --> STORE[Local / S3 / GCS / Azure]
    STORE --> BACK[TechDocs backend]
    BACK --> READER[TechDocs Reader trong Backstage]
    CAT[Software Catalog entity] --> READER
```

Có ba giai đoạn riêng:

1. **Prepare:** lấy source tài liệu từ repository hoặc thư mục được khai báo trong Catalog.
2. **Generate và publish:** chạy documentation engine để tạo site tĩnh rồi lưu site vào publisher.
3. **Read:** TechDocs backend đọc site đã lưu và trả nội dung cho frontend Reader.

`techdocs-cli` hỗ trợ các tác vụ phát triển cục bộ và quy trình CI/CD: preview, generate/build, publish và migrate. CLI sử dụng logic từ `@backstage/plugin-techdocs-node` để tạo output phù hợp với TechDocs. [TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/).

## 2. Chuẩn bị nguồn tài liệu và entity Catalog

### 2.1. Khai báo TechDocs reference

Ví dụ `catalog-info.yaml` cho Component:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: Backend service xử lý thanh toán
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
```

`backstage.io/techdocs-ref: dir:.` có nghĩa là source TechDocs nằm cùng thư mục với `catalog-info.yaml`. Đây là lựa chọn được Backstage khuyến nghị cho mô hình docs-like-code: tài liệu, cấu hình MkDocs và mã nguồn được quản lý cùng repository.

Nếu `mkdocs.yml` và `docs/` nằm trong thư mục con, hãy chỉ rõ thư mục đó, ví dụ `dir:./documentation`. Nếu tài liệu được lưu ở repository khác, có thể dùng URL reference theo định dạng mà source integration hỗ trợ.

Đừng nhầm hai annotation:

- `backstage.io/techdocs-ref` xác định nơi lấy source tài liệu.
- `backstage.io/techdocs-engine` chọn documentation engine. Nếu không khai báo, TechDocs dùng engine mặc định là MkDocs.

### 2.2. Cấu hình MkDocs tối thiểu

Ví dụ `mkdocs.yml`:

```yaml
site_name: Payment API
nav:
  - Tổng quan: index.md
  - Kiến trúc: architecture.md
  - Vận hành:
      - Runbook: operations/runbook.md

plugins:
  - techdocs-core

theme:
  name: material
```

`techdocs-core` cung cấp các extension và plugin cần thiết cho trải nghiệm TechDocs. Với cấu hình mặc định, TechDocs tự thêm plugin này trong quá trình generate; khai báo tường minh trong ví dụ giúp người đọc nhận biết dependency của site.

Trang bắt đầu nên nằm ở `docs/index.md`:

```markdown
# Payment API

Payment API tiếp nhận yêu cầu thanh toán và tích hợp với các dịch vụ xử lý giao dịch.

## Tài liệu

- [Kiến trúc](architecture.md)
- [Runbook](operations/runbook.md)
```

Tên trong `nav` phải khớp đường dẫn và phân biệt chữ hoa/chữ thường theo hệ thống file của môi trường build. Kiểm tra liên kết tương đối của hình ảnh và các file đính kèm trước khi publish.

### 2.3. Chọn documentation engine

MkDocs là engine mặc định và phổ biến trong TechDocs. TechDocs hiện cũng hỗ trợ Zensical thông qua module backend riêng.

| Engine | Khi dùng | Generator image mặc định |
| --- | --- | --- |
| MkDocs | Dự án TechDocs thông thường, cần hệ sinh thái plugin MkDocs | `spotify/techdocs` |
| Zensical | Tổ chức muốn thử engine mới từ nhóm phát triển Material for MkDocs | `ghcr.io/backstage/techdocs-zensical` |

Zensical hiện được tài liệu Backstage đánh dấu là experimental; MkDocs vẫn là engine mặc định. Zensical dùng cùng cấu trúc `mkdocs.yml` và `docs/`, nhưng không chạy plugin `techdocs-core` như MkDocs. TechDocs chuyển đổi một số cấu hình và extension phù hợp trong quá trình build. [Zensical Engine](https://backstage.io/docs/features/techdocs/engines-zensical/).

Có thể chọn engine qua annotation của entity:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
    backstage.io/techdocs-engine: mkdocs
```

Hoặc:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
    backstage.io/techdocs-engine: zensical
```

Nếu entity không có annotation engine, TechDocs dùng `techdocs.generator.defaultEngine` nếu đã cấu hình, nếu không sẽ dùng MkDocs.

## 3. Cài đặt và xem trước bằng techdocs-cli

### 3.1. Chạy CLI không cần cài global

Có thể dùng `npx` để chạy CLI:

```bash
npx @techdocs/cli --help
npx @techdocs/cli --version
```

Hoặc cài global:

```bash
npm install -g @techdocs/cli
techdocs-cli --help
```

Trong CI, nên pin phiên bản CLI trong dependency lockfile hoặc cài một phiên bản cụ thể đã được kiểm thử với Backstage instance. Tránh để môi trường build tự thay đổi khi package mới được phát hành.

### 3.2. Preview trong giao diện gần với Backstage

Tại thư mục có `catalog-info.yaml` và `mkdocs.yml`, chạy:

```bash
npx @techdocs/cli serve
```

Lệnh `serve` khởi động hai server cục bộ:

- Documentation engine preview server, mặc định cổng `8000`.
- Backstage-like preview app, mặc định cổng `3000`.

Mở ứng dụng preview để kiểm tra nội dung, navigation, theme và tài nguyên. Preview app này mô phỏng cách TechDocs Reader tải site qua API; giao diện và hành vi có thể khác portal thực tế của tổ chức.

Mặc định CLI dùng Docker và image generator để bảo đảm các dependency có sẵn. Nếu muốn dùng engine đã cài trực tiếp trên máy, chạy:

```bash
npx @techdocs/cli serve --no-docker
```

Khi dùng `--no-docker`, máy phải có đúng engine và plugin cần thiết. Với MkDocs, cần cài các package tương thích, trong đó có `mkdocs-techdocs-core`.

### 3.3. Preview bằng engine server thuần

Nếu chỉ cần server preview của MkDocs/Zensical mà không cần Backstage-like preview app, dùng:

```bash
npx @techdocs/cli serve:raw
```

`serve:raw` chạy lệnh serve của engine. Lệnh `serve:mkdocs` là alias cũ và đã deprecated; hãy dùng `serve:raw`.

Có thể chỉ định engine:

```bash
npx @techdocs/cli serve --engine mkdocs
npx @techdocs/cli serve --engine zensical
```

Engine được chọn theo thứ tự: tham số `--engine`, annotation `backstage.io/techdocs-engine` trong `catalog-info.yaml`, rồi đến mặc định MkDocs.

### 3.4. Cập nhật image preview

Lệnh `serve` không tự pull image mới mỗi lần chạy. Nếu preview có hành vi cũ, plugin không được nhận diện hoặc thay đổi cấu hình không được phản ánh, hãy kiểm tra image hiện có và pull đúng image generator đã chọn:

```bash
docker pull spotify/techdocs
```

Với Zensical, dùng image Zensical tương ứng. Nếu dùng custom image, pull đúng tag của custom image. Không đổi engine image tùy tiện giữa các lần preview nếu muốn kết quả nhất quán.

## 4. Generate site bằng techdocs-cli

### 4.1. Lệnh generate cơ bản

Từ thư mục chứa cấu hình tài liệu:

```bash
npx @techdocs/cli generate
```

`generate` có alias `build`. Theo mặc định:

- Source directory là thư mục hiện tại.
- Output directory là `./site/`.
- CLI dùng Docker image generator phù hợp với engine.
- Engine được chọn từ `--engine`, annotation Catalog hoặc mặc định MkDocs.
- CLI tạo `techdocs_metadata.json` cùng output site. Nếu không truyền etag, CLI tính SHA-256 content hash của site output.

Có thể chỉ định rõ source và output:

```bash
npx @techdocs/cli generate --source-dir . --output-dir ./site
```

Nếu đã cài engine và plugin tương ứng trực tiếp trong môi trường:

```bash
npx @techdocs/cli generate --no-docker --source-dir . --output-dir ./site
```

Khi dùng `--no-docker`, phải cài đủ dependency cho engine. Với MkDocs, ví dụ cài TechDocs core plugin:

```bash
pip install "mkdocs-techdocs-core==1.*"
```

Trong môi trường production, nên pin phiên bản package cụ thể thay vì để dependency trôi theo thời gian.

### 4.2. Chọn engine và metadata source

Ví dụ ép dùng MkDocs:

```bash
npx @techdocs/cli generate --engine mkdocs
```

Ví dụ ép dùng Zensical:

```bash
npx @techdocs/cli generate --engine zensical
```

Nếu source tài liệu nằm trong một repository hoặc vị trí khác, có thể truyền `--techdocs-ref`. Giá trị này có cùng định dạng với annotation `backstage.io/techdocs-ref` và được dùng để thiết lập `repo_url` trong cấu hình MkDocs khi cần.

Có thể truyền commit SHA hoặc định danh duy nhất làm etag:

```bash
npx @techdocs/cli generate --etag "$GIT_COMMIT_SHA"
```

Nếu không truyền `--etag`, CLI tự tính content hash từ site output. Hash này được dùng cùng `--skip-if-unchanged` trong bước publish.

### 4.3. Kiểm tra output trước khi publish

Sau khi generate thành công, kiểm tra:

- Có `site/index.html`.
- Navigation trỏ tới các trang tồn tại.
- Hình ảnh và tài nguyên tĩnh được copy vào site.
- Không còn link nội bộ bị lỗi.
- Có `site/techdocs_metadata.json`.
- Nội dung không chứa secret, file cấu hình nội bộ hoặc dữ liệu không được phép publish.

Không sửa thủ công nội dung sinh trong `site/`. Hãy sửa Markdown hoặc cấu hình nguồn rồi generate lại để output có thể tái tạo.

## 5. Sử dụng Docker image generator tương thích

### 5.1. Khi nào cần custom image?

Image mặc định của TechDocs đã chứa engine và các dependency thường dùng. Hãy cân nhắc custom image khi dự án cần:

- MkDocs plugin không có trong image mặc định.
- Markdown extension bổ sung.
- Font, binary hoặc công cụ dựng tài liệu riêng.
- Dependency nội bộ được tổ chức đóng gói và kiểm soát.
- Một môi trường build cố định dùng chung giữa local, CI và TechDocs backend.

Custom image phải chứa đúng documentation engine và toàn bộ package cần thiết. Chỉ cài plugin trong `mkdocs.yml` mà không cài plugin vào image sẽ khiến build thất bại.

### 5.2. Tạo image mở rộng từ image TechDocs

Ví dụ Dockerfile mở rộng image MkDocs chính thức:

```dockerfile
FROM spotify/techdocs:<PINNED_TAG>

# Cài plugin đã được tổ chức kiểm duyệt và pin phiên bản.
RUN pip install --no-cache-dir \
    mkdocs-awesome-pages-plugin==<PINNED_VERSION>

# Đảm bảo container chạy đúng documentation engine.
ENTRYPOINT ["mkdocs"]
```

Thay `<PINNED_TAG>` và `<PINNED_VERSION>` bằng phiên bản đã kiểm thử. Build và push image vào registry được tổ chức quản lý:

```bash
docker build -t registry.example.com/platform/techdocs:2026.11.0 .
docker push registry.example.com/platform/techdocs:2026.11.0
```

Khi dùng custom Docker image cho MkDocs, entrypoint cần là lệnh của engine, thông thường là `mkdocs`. Nếu entrypoint của image khác, lệnh preview có thể cần `--docker-entrypoint` để override. Kiểm tra CLI command reference của phiên bản đang dùng trước khi thay đổi entrypoint.

### 5.3. Dùng custom image với CLI

Truyền image qua `--docker-image`:

```bash
npx @techdocs/cli generate \
  --docker-image registry.example.com/platform/techdocs:2026.11.0 \
  --source-dir . \
  --output-dir ./site
```

Nếu image đã được pull thủ công và không muốn CLI pull lại:

```bash
docker pull registry.example.com/platform/techdocs:2026.11.0

npx @techdocs/cli generate \
  --docker-image registry.example.com/platform/techdocs:2026.11.0 \
  --no-pull \
  --source-dir . \
  --output-dir ./site
```

Với lệnh `serve`, có thể truyền `--docker-image` và `--docker-entrypoint`. Dùng image tag cố định để các lần preview/build tạo ra kết quả tương tự nhau.

### 5.4. Dùng custom image trong TechDocs backend

Nếu đang dùng Basic setup với `techdocs.builder: local`, backend có thể chạy generator trong Docker. Ví dụ cấu hình MkDocs:

```yaml
techdocs:
  builder: local
  generator:
    runIn: docker
    dockerImage: registry.example.com/platform/techdocs:2026.11.0
    pullImage: true
```

`techdocs.generator.dockerImage` chỉ áp dụng cho MkDocs khi `runIn: docker`. Có thể tắt pull tự động bằng `pullImage: false` nếu image đã được lấy về bằng cơ chế riêng. Với private registry, cấu hình pull authentication theo hướng dẫn TechDocs và Docker registry; không ghi credential trực tiếp vào file cấu hình được commit.

### 5.5. Image và engine Zensical

Zensical dùng image riêng, không dùng image MkDocs thay thế. Để bật engine này trong Backstage:

1. Cài module backend.
2. Đăng ký module trong backend entry point.
3. Đặt annotation `backstage.io/techdocs-engine: zensical` cho entity, hoặc đặt Zensical làm default engine.
4. Dùng image `ghcr.io/backstage/techdocs-zensical` tương thích.

Ví dụ cài và đăng ký module:

```bash
yarn --cwd packages/backend add @backstage/plugin-techdocs-backend-module-zensical
```

Trong `packages/backend/src/index.ts`:

```ts
backend.add(import('@backstage/plugin-techdocs-backend'));
backend.add(import('@backstage/plugin-techdocs-backend-module-zensical'));
```

Ví dụ:

```yaml
techdocs:
  builder: local
  generator:
    runIn: docker
    zensical:
      dockerImage: ghcr.io/backstage/techdocs-zensical:<PINNED_TAG>
```

Zensical image có cấu hình riêng tại `techdocs.generator.zensical.dockerImage`. `techdocs.generator.dockerImage` là cấu hình image MkDocs và bị bỏ qua khi build Zensical. Hãy pin release tag thay vì dùng `latest`. CLI có thể chọn engine bằng `--engine zensical` hoặc đọc annotation của entity. [Zensical Engine](https://backstage.io/docs/features/techdocs/engines-zensical/).

## 6. Plugin và extension phải tương thích với generator image

### 6.1. Plugin cần được cài ở nơi build chạy

Nếu `mkdocs.yml` khai báo plugin:

```yaml
plugins:
  - techdocs-core
  - awesome-pages
```

thì package `mkdocs-awesome-pages-plugin` phải được cài trong môi trường build:

- Trong custom Docker image nếu CLI dùng Docker.
- Trên máy chạy CLI nếu dùng `--no-docker`.
- Trong môi trường backend nếu TechDocs backend build tại chỗ với `generator.runIn: local`.

Chỉ khai báo plugin trong YAML không cài package tương ứng. Ngược lại, cài package trong image nhưng không khai báo plugin thì MkDocs không tự kích hoạt plugin đó.

### 6.2. TechDocs kiểm tra plugin và Markdown extension

TechDocs kiểm tra cấu hình MkDocs trước khi chạy build. Một số plugin được cho phép mặc định, bao gồm `techdocs-core`, `search`, `redirects` và một số plugin Material. Plugin hoặc extension khác có thể bị loại bỏ nếu chưa nằm trong allowlist.

Nếu cần plugin bổ sung:

- Cài plugin trong generator image.
- Đưa plugin vào allowlist bằng cấu hình `techdocs.generator.mkdocs.dangerouslyAllowAdditionalPlugins` sau khi kiểm duyệt.
- Với CLI, dùng `--defaultPlugin` để thêm và cho phép plugin mặc định cho lần build.
- Với Markdown extension ngoài allowlist, dùng `dangerouslyAllowAdditionalExtensions` sau khi đánh giá.

Ví dụ cấu hình backend:

```yaml
techdocs:
  generator:
    mkdocs:
      dangerouslyAllowAdditionalPlugins:
        - awesome-pages
      dangerouslyAllowAdditionalExtensions:
        - markdown_inline_mermaid
```

Các thiết lập có chữ `dangerouslyAllow` cần được dùng thận trọng. MkDocs plugin chạy trong quá trình generate và có thể thực hiện request mạng hoặc thực thi code; Markdown extension cũng có thể đọc file hoặc thực thi logic. Chỉ cho phép package đã được kiểm duyệt, pin phiên bản và kiểm soát quyền của môi trường build.

### 6.3. Mermaid và sơ đồ

Mermaid không tự động được hỗ trợ chỉ vì site dùng TechDocs. Có thể chọn giải pháp render tại build time như Kroki hoặc Markdown extension, hoặc dùng TechDocs frontend addon để render trong trình duyệt.

Nếu dùng plugin/extension ngoài image mặc định, cần cài dependency và kiểm tra allowlist như phần trên. Nếu sơ đồ chứa thông tin nội bộ, không gửi nội dung tới một rendering service công khai nếu chưa được tổ chức cho phép. [TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/).

## 7. Publish site đã generate lên storage

### 7.1. Publish tới AWS S3

Sau khi `generate` tạo thư mục `site/`, chạy:

```bash
npx @techdocs/cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET" \
  --entity default/Component/payment-api \
  --directory ./site
```

Các tham số:

- `--publisher-type`: loại publisher, ví dụ `awsS3`, `googleGcs` hoặc `azureBlobStorage`.
- `--storage-name`: tên bucket hoặc container.
- `--entity`: entity triplet theo thứ tự `namespace/kind/name`.
- `--directory`: thư mục site đã generate, mặc định `./site/`.

`--entity` phải khớp entity trong Catalog. Nếu descriptor không khai báo namespace, dùng namespace `default`. Hãy lấy đúng kind/name từ entity; tham số này có phân biệt chữ hoa/chữ thường theo CLI.

### 7.2. Bỏ qua upload khi nội dung không đổi

CLI generate tự tính content hash nếu không truyền etag. Khi publish, thêm:

```bash
npx @techdocs/cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET" \
  --entity default/Component/payment-api \
  --directory ./site \
  --skip-if-unchanged
```

CLI so sánh etag trong `techdocs_metadata.json` với bản đã lưu. Nếu nội dung không thay đổi, bước upload có thể được bỏ qua để tiết kiệm thời gian và băng thông.

### 7.3. Publisher Google Cloud Storage và Azure Blob Storage

Với GCS:

```bash
npx @techdocs/cli publish \
  --publisher-type googleGcs \
  --storage-name "$TECHDOCS_GCS_BUCKET" \
  --entity default/Component/payment-api \
  --directory ./site
```

Với Azure Blob Storage:

```bash
npx @techdocs/cli publish \
  --publisher-type azureBlobStorage \
  --storage-name "$TECHDOCS_AZURE_CONTAINER" \
  --entity default/Component/payment-api \
  --directory ./site
```

CLI cần credential của cloud provider trong môi trường chạy publish. Ưu tiên workload identity/OIDC hoặc cơ chế credential ngắn hạn của CI; chỉ cấp quyền ghi vào bucket/container TechDocs cần dùng.

## 8. Cấu hình TechDocs backend để đọc tài liệu

### 8.1. Basic setup cho thử nghiệm

Cấu hình đơn giản:

```yaml
techdocs:
  builder: local
  generator:
    runIn: docker
  publisher:
    type: local
```

Với `builder: local`, khi người dùng mở trang TechDocs, backend có thể tải source, generate site, publish vào local storage và phục vụ nội dung. Đây là cách nhanh để thử nghiệm hoặc phát triển portal.

### 8.2. Recommended setup cho CI/CD

Trong môi trường production, Backstage khuyến nghị build tài liệu bên ngoài trong CI/CD và lưu site ở external storage. Backend chỉ đọc site đã được publish.

Ví dụ cấu hình S3:

```yaml
techdocs:
  builder: external
  publisher:
    type: awsS3
    awsS3:
      bucketName: techdocs-storage
      region: ap-southeast-1
```

Với `builder: external`, TechDocs backend không generate/publish khi người dùng mở trang; nó đọc các file tĩnh đã được pipeline publish. Cấu hình bucket và credential của backend phải cho phép đọc site tương ứng.

Có thể dùng GCS hoặc Azure Blob Storage theo publisher type tương ứng. Không nhầm credential publish trong CI với credential đọc của Backstage backend: mỗi môi trường chỉ nên có quyền tối thiểu cần thiết.

### 8.3. So sánh hai mô hình

| Tiêu chí | Basic: builder local | Recommended: builder external |
| --- | --- | --- |
| Nơi build | TechDocs backend khi cần | CI/CD của repository |
| Nơi publish | Local storage hoặc publisher cấu hình | External storage |
| Vai trò backend | Prepare, generate, publish và đọc | Đọc site đã publish |
| Phù hợp | Local development, demo, thử nghiệm | Production, nhiều entity và pipeline riêng |
| Ưu điểm | Ít thành phần, bắt đầu nhanh | Tách tải build khỏi portal, dễ kiểm soát và mở rộng |
| Điều cần quản lý | Docker/dependency và tài nguyên backend | CI credentials, storage và build workflow |

Chuyển từ Basic sang Recommended cần chuẩn bị storage, triển khai CI publish cho các repository và sau đó đổi `techdocs.builder` sang `external`. Không đổi backend sang external trước khi pipeline đã publish site; nếu không, Reader sẽ không tìm thấy tài liệu. [TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/).

## 9. Tự động hóa generate và publish trong CI/CD

### 9.1. Quy trình pipeline

Một workflow phổ biến:

1. Checkout repository chứa `catalog-info.yaml`, `mkdocs.yml` và `docs/`.
2. Cài/pin TechDocs CLI hoặc chọn generator Docker image đã được kiểm duyệt.
3. Generate site.
4. Kiểm tra output và metadata.
5. Publish lên storage theo entity triplet.
6. Backstage TechDocs Reader đọc site mới.

Nên trigger pipeline khi tài liệu hoặc cấu hình build thay đổi, ví dụ `docs/**`, `mkdocs.yml`, `catalog-info.yaml` hoặc Dockerfile generator.

### 9.2. Ví dụ lệnh dùng trong CI

Ví dụ script shell tổng quát cho runner có Docker:

```bash
set -euo pipefail

export TECHDOCS_ENTITY="default/Component/payment-api"

npx @techdocs/cli generate \
  --source-dir . \
  --output-dir ./site

test -f ./site/index.html
test -f ./site/techdocs_metadata.json

npx @techdocs/cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET" \
  --entity "$TECHDOCS_ENTITY" \
  --directory ./site \
  --skip-if-unchanged
```

CLI mặc định dùng Docker generator image. Nếu runner không có Docker, cần cài engine và plugin vào môi trường runner rồi thêm `--no-docker` khi generate.

Ví dụ workflow GitHub Actions rút gọn:

```yaml
name: Publish TechDocs

on:
  push:
    branches:
      - main
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
      - 'catalog-info.yaml'
      - '.github/workflows/techdocs.yml'

permissions:
  contents: read
  id-token: write

jobs:
  publish:
    runs-on: ubuntu-latest
    env:
      TECHDOCS_S3_BUCKET: ${{ vars.TECHDOCS_S3_BUCKET }}
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-node@v4
        with:
          node-version: 22

      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ secrets.TECHDOCS_PUBLISH_ROLE_ARN }}
          aws-region: ap-southeast-1

      - name: Generate TechDocs
        run: npx @techdocs/cli generate --source-dir . --output-dir ./site

      - name: Publish TechDocs
        run: |
          npx @techdocs/cli publish \
            --publisher-type awsS3 \
            --storage-name "$TECHDOCS_S3_BUCKET" \
            --entity default/Component/payment-api \
            --directory ./site \
            --skip-if-unchanged
```

Đây là mẫu minh họa: cần tạo repository/organization variable `TECHDOCS_S3_BUCKET` và cấu hình trust relationship của AWS role cho GitHub Actions OIDC. ARN của role được cấp qua secret `TECHDOCS_PUBLISH_ROLE_ARN`. Hãy pin version của action, CLI và generator image theo chính sách supply-chain của tổ chức. Nếu CI sử dụng custom image, truyền `--docker-image` trong bước generate.

### 9.3. Dùng custom image trong pipeline

Nếu pipeline cần plugin nội bộ, truyền cùng image đã được nhóm Platform Engineering phát hành:

```bash
npx @techdocs/cli generate \
  --docker-image registry.example.com/platform/techdocs:2026.11.0 \
  --source-dir . \
  --output-dir ./site
```

Hãy bảo đảm image tag trong CI và cấu hình local preview trỏ tới cùng một build đã kiểm thử. Nếu image nằm trong private registry, runner phải đăng nhập/pull image trước khi generate.

## 10. Bảo mật và độ tin cậy của generator

Generator xử lý nội dung repository và plugin của MkDocs. Xem quy trình build tài liệu như một job thực thi code có kiểm soát.

- **Pin image:** dùng tag cố định hoặc digest đã kiểm duyệt; không dùng `latest` trong pipeline production.
- **Pin dependency:** khóa version CLI, engine, plugin và Python package để giảm thay đổi ngoài dự kiến.
- **Kiểm duyệt plugin:** chỉ cho phép plugin/extension đã được đánh giá; plugin có thể gọi mạng hoặc thực thi code.
- **Giới hạn quyền CI:** chỉ cấp quyền ghi vào storage TechDocs cần thiết; không cấp quyền deploy production nếu job chỉ publish docs.
- **Không đưa secret vào build:** tài liệu hoặc plugin có thể đọc biến môi trường; chỉ cung cấp credential cần cho publish ở bước riêng.
- **Bảo vệ storage:** giới hạn quyền đọc/ghi theo chính sách dữ liệu; tài liệu nội bộ không nên vô tình được lưu trong bucket public.
- **Kiểm soát nguồn:** chỉ build từ branch, tag hoặc commit được tin cậy; kiểm tra pull request trước khi chạy job có credential.
- **Kiểm soát mạng:** giới hạn endpoint mà generator có thể truy cập nếu build chạy với nội dung không tin cậy.

TechDocs có allowlist cho plugin và Markdown extension. Chỉ mở rộng allowlist sau khi kiểm tra package, version và các option mà tác giả tài liệu có thể truyền vào. Việc dùng custom image không tự bỏ qua các bước validation của TechDocs.

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| CLI báo không tìm thấy cấu hình MkDocs | Sai source directory hoặc file cấu hình không nằm ở đó | Chạy từ thư mục dự án hoặc truyền `--source-dir` đúng |
| Preview không phản ánh thay đổi | Docker image cũ hoặc serve server chưa reload | Kiểm tra image và pull lại image generator đã chọn |
| Không tìm thấy Docker daemon | Docker chưa chạy hoặc runner không có Docker | Khởi động Docker hoặc cài engine/plugin rồi dùng `--no-docker` |
| Plugin báo không tồn tại | Plugin chưa cài trong local env hoặc image | Cài package vào đúng môi trường build |
| Plugin bị loại bỏ khỏi mkdocs.yml | Plugin không nằm trong allowlist TechDocs | Kiểm tra log; chỉ thêm plugin đã kiểm duyệt vào allowlist |
| Markdown extension không render | Extension chưa được cài hoặc chưa được cho phép | Cài extension vào image và cấu hình allowlist phù hợp |
| Generate thành công nhưng Backstage không thấy docs | Chưa publish, sai storage hoặc entity triplet | Kiểm tra bước publish, bucket, namespace/kind/name và đường dẫn |
| Publish bị AccessDenied | Credential thiếu quyền hoặc sai bucket | Kiểm tra IAM/OIDC role và quyền ghi đúng prefix |
| Entity mở ra trang TechDocs rỗng | `techdocs-ref` sai hoặc backend chưa có site | Kiểm tra annotation `backstage.io/techdocs-ref`, Catalog entity và storage |
| Không thấy index page | Thiếu `docs/index.md` hoặc navigation sai | Thêm index và sửa `nav` trong mkdocs.yml |
| Engine khác với mong muốn | Annotation hoặc CLI override engine | Kiểm tra `--engine`, `backstage.io/techdocs-engine` và `defaultEngine` |
| Publish không upload dù pipeline chạy | Etag không đổi và dùng `--skip-if-unchanged` | Xác nhận nội dung output thực sự thay đổi; kiểm tra metadata hash |
| Zensical build lỗi khi dùng image MkDocs | Chọn sai engine image | Cài Zensical module và dùng Zensical image riêng |
| Docs có hình nhưng Backstage không hiển thị | Đường dẫn asset sai hoặc asset không nằm trong source | Dùng đường dẫn tương đối đúng và kiểm tra file trong output site |

Khi xử lý lỗi, lần theo thứ tự: **Catalog entity → techdocs-ref → source repository → engine/image → generate output → publish/storage → TechDocs backend → Reader**. Điều này giúp xác định lỗi nằm ở khâu chuẩn bị, tạo site, lưu trữ hay phục vụ.

## 12. Bài thực hành: build và publish TechDocs cho Payment API

**Bối cảnh:** Nhóm Payments có repository chứa service `payment-api`. Nhóm muốn developer xem tài liệu kiến trúc và runbook trong Backstage. Pipeline CI sẽ dùng một generator image có phiên bản cố định và publish site lên AWS S3.

**Nhiệm vụ:**

1. Tạo cấu trúc repository gồm `catalog-info.yaml`, `mkdocs.yml` và `docs/index.md`.
2. Khai báo `backstage.io/techdocs-ref: dir:.` cho Component.
3. Viết navigation tới trang kiến trúc và runbook.
4. Chạy `npx @techdocs/cli serve` và kiểm tra site trong preview app.
5. Tạo custom MkDocs image có plugin cần thiết, pin version và push vào registry.
6. Chạy `techdocs-cli generate` với custom image và output directory `./site`.
7. Kiểm tra `site/index.html`, asset và `site/techdocs_metadata.json`.
8. Publish site lên S3 với entity `default/Component/payment-api`.
9. Cấu hình TechDocs backend dùng `builder: external` và publisher S3 tương ứng.
10. Tạo CI workflow trigger khi `docs/**`, `mkdocs.yml` hoặc `catalog-info.yaml` thay đổi.
11. Kiểm tra tài liệu xuất hiện ở tab TechDocs của `payment-api`.
12. Thử thay đổi Markdown nhưng giữ nguyên nội dung build để xác nhận hành vi `--skip-if-unchanged`.
13. Thử lỗi thiếu plugin, sai entity triplet, thiếu quyền S3 và ghi lại cách xử lý.

Mẫu ghi chép:

```markdown
# TechDocs build and publish

- Catalog entity: ...
- TechDocs ref: ...
- Documentation engine: ...
- CLI version: ...
- Generator image: ...
- Image tag/digest: ...

Local preview:
- Command: ...
- Preview URL: ...
- Result: ...

Generate:
- Source directory: ...
- Output directory: ...
- Plugin list: ...
- techdocs_metadata.json: ...

Publish:
- Publisher type: ...
- Storage name: ...
- Entity triplet: ...
- CI identity/role: ...
- Skip if unchanged: ...

Backstage:
- builder: ...
- publisher: ...
- Reader result: ...

Troubleshooting:
- Build error: ...
- Publish error: ...
- Catalog/Reader error: ...
```

### Tiêu chí tự đánh giá

- Entity có `techdocs-ref` trỏ tới đúng source.
- CLI preview và generate dùng đúng engine.
- Custom image chứa engine/plugin tương thích và version được pin.
- Output có site tĩnh cùng `techdocs_metadata.json`.
- Publish dùng đúng entity triplet và storage.
- Backend được cấu hình đúng Basic hoặc Recommended mode.
- CI credential có quyền tối thiểu và không lộ trong log.
- Tài liệu hiển thị được trong TechDocs Reader.

## 13. Kết nối với các năng lực DEVOPS_BACKSTAGE

TechDocs CLI và generator image là một phần trong chuỗi tự phục vụ của developer portal:

- **Software Catalog:** liên kết site tài liệu với Component bằng entity reference và `techdocs-ref`.
- **Software Templates:** sinh sẵn `catalog-info.yaml`, `mkdocs.yml`, `docs/index.md` và CI workflow khi tạo service mới.
- **Metadata sở hữu:** owner của Component giúp developer tìm nhóm chịu trách nhiệm khi đọc runbook hoặc tài liệu kiến trúc.
- **CI/CD:** tự động build/publish docs khi tài liệu thay đổi.
- **Plugin DevOps:** nối tài liệu với repository, pipeline, deployment và dashboard.
- **Vận hành nền tảng:** quản lý generator image, plugin allowlist, storage, quyền truy cập và độ tin cậy của pipeline.

Một quy trình TechDocs tốt giữ source tài liệu cạnh mã nguồn, build bằng môi trường đã pin và publish site tĩnh qua CI/CD. Khi generator và pipeline được chuẩn hóa, các nhóm có thể duy trì tài liệu service như một phần của quy trình phát triển phần mềm.

## Tài liệu tham khảo

Tài liệu chính thức của Backstage:

- [TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/): `serve`, `serve:raw`, `generate`, Docker image, engine selection, publish và CLI options.
- [Getting Started with TechDocs](https://backstage.io/docs/features/techdocs/getting-started/): cấu hình builder, generator và publisher cho Basic setup.
- [TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/): `builder`, `generator.runIn`, Docker image, plugin allowlist và publisher storage.
- [Configuring CI/CD to Generate and Publish TechDocs](https://backstage.io/docs/features/techdocs/configuring-ci-cd/): pipeline build, content hash, publish và `--skip-if-unchanged`.
- [TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/): Basic và Recommended deployment setup.
- [TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/): migration, TechDocs reference và hỗ trợ sơ đồ.
- [Zensical Engine](https://backstage.io/docs/features/techdocs/engines-zensical/): cài module, chọn engine và image generator Zensical.
