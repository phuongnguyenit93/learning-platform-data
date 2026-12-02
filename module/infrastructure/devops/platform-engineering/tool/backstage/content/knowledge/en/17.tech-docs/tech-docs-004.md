# Hiểu các bước chuẩn bị nguồn, sinh tài liệu và xuất bản

## 1. Quy trình TechDocs gồm những bước nào?

Để một trang tài liệu xuất hiện trong Backstage, cần thực hiện ba bước chính: **chuẩn bị nguồn (prepare), sinh site tài liệu (generate) và xuất bản site (publish)**. Mỗi bước có đầu vào, đầu ra và trách nhiệm riêng.

Trong module **DEVOPS_BACKSTAGE**, TechDocs kết nối tài liệu trong repository với Software Catalog và trang entity. Developer viết Markdown cùng cấu hình MkDocs trong source repository; pipeline lấy đúng source, tạo static site và publish lên storage; `techdocs-backend` đọc site đã publish để TechDocs Reader hiển thị cho người dùng.

| Bước | Đầu vào | Công việc | Đầu ra |
| --- | --- | --- | --- |
| **Prepare** | Entity Catalog, `backstage.io/techdocs-ref`, repository hoặc source directory | Xác định nguồn, checkout/đọc file và chuẩn bị workspace | Source tree có `mkdocs.yml` và tài liệu |
| **Generate** | Source tree, MkDocs config, engine và plugin được phép | Chạy MkDocs/Zensical để tạo static site | HTML, assets, search data và metadata trong thư mục output |
| **Publish** | Thư mục output, entity reference, storage credentials | Upload site tới publisher tương ứng | Static site được lưu dưới namespace/kind/name của entity |

```mermaid
flowchart LR
    A[Catalog entity + techdocs-ref] --> B[Prepare source]
    B --> C[Repository / docs workspace]
    C --> D[Generate: MkDocs / Zensical]
    D --> E[Static site output]
    E --> F[Publish]
    F --> G[(S3 / GCS / Azure Blob)]
    G --> H[techdocs-backend]
    H --> I[TechDocs Reader]
```

Trong kiến trúc CI/CD được khuyến nghị, pipeline của repository thực hiện prepare, generate và publish. Backstage backend chủ yếu đọc static site từ storage. Ở cấu hình local/basic, backend có thể tự prepare, generate và publish khi người dùng mở trang tài liệu.

## 2. Chuẩn bị entity và nguồn tài liệu

Trước khi chạy pipeline, cần biết tài liệu thuộc entity nào và source nằm ở đâu. Catalog entity thường khai báo annotation:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý thanh toán
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

`backstage.io/techdocs-ref` chỉ định vị trí nguồn TechDocs. `dir:.` có nghĩa source tài liệu nằm trong thư mục chứa descriptor `catalog-info.yaml`. Nếu tài liệu nằm trong thư mục con, có thể trỏ tới `dir:./documentation`.

Với source được lưu trên SCM, annotation có thể trỏ tới repository URL theo dạng `url:<URL>` mà TechDocs source reader hỗ trợ. Cần bảo đảm host nằm trong SCM integrations và credential có quyền đọc repository private.

Annotation không thay thế `mkdocs.yml` hoặc nội dung Markdown. Nó chỉ giúp TechDocs xác định nơi lấy source. Nếu source không có cấu hình MkDocs hoặc file tài liệu cần thiết, bước generate sẽ thất bại.

## 3. Phân biệt source directory, repository URL và entity reference

Ba giá trị thường xuất hiện trong pipeline nhưng có ý nghĩa khác nhau:

| Giá trị | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Source directory | `.` hoặc `./docs-project` | Thư mục trên runner chứa `mkdocs.yml` và docs source để generate |
| TechDocs source reference | `dir:.` hoặc `url:https://github.com/acme/payments-api` | Annotation cho biết source tài liệu nằm ở đâu |
| Entity reference cho publish | `default/Component/payments-api` | Định danh Catalog entity để xác định nơi lưu site trong publisher |

`--source-dir` là đường dẫn filesystem của runner, không phải URL Git. `--entity` không phải repository URL; nó xác định site thuộc entity nào. Thứ tự trong `--entity` là **namespace/kind/name**, ví dụ `default/Component/payments-api`.

Các giá trị entity trong lệnh publish có phân biệt chữ hoa/chữ thường. Nếu entity không khai báo namespace trong Catalog descriptor, dùng `default`. Không đảo thứ tự thành `Component/default/payments-api`.

## 4. Chuẩn bị cấu trúc repository

Một repository tối thiểu có thể được tổ chức như sau:

```text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   ├── index.md
│   ├── architecture.md
│   ├── development.md
│   └── operations/
│       ├── deployment.md
│       └── troubleshooting.md
└── src/
    └── ...
```

`mkdocs.yml` nằm trong source directory mà pipeline truyền cho `techdocs-cli generate`. `docs/` là thư mục nội dung mặc định của MkDocs, trừ khi `docs_dir` được đổi trong cấu hình. `catalog-info.yaml` chứa entity reference và annotation `backstage.io/techdocs-ref`.

Ví dụ MkDocs config:

```yaml
site_name: Payments API
site_description: Hướng dẫn phát triển và vận hành Payments API

nav:
  - Tổng quan: index.md
  - Kiến trúc: architecture.md
  - Phát triển: development.md
  - Vận hành:
      - Triển khai: operations/deployment.md
      - Khắc phục sự cố: operations/troubleshooting.md

plugins:
  - techdocs-core
```

Trước khi generate, kiểm tra tất cả đường dẫn trong `nav` đều tồn tại tương ứng trong `docs_dir`. File Markdown không được tham chiếu có thể vẫn được xử lý tùy cấu hình MkDocs, nhưng sẽ không xuất hiện ở vị trí menu mong muốn.

## 5. Bước Prepare trong TechDocs backend

Trong luồng backend local, TechDocs **Preparer** lấy source dựa trên `backstage.io/techdocs-ref` và chuẩn bị file cho generator. Có hai loại preparer chính:

| Preparer | Cách hoạt động | Đặc điểm |
| --- | --- | --- |
| Common Git Preparer | Thực hiện `git clone` repository | Hoạt động với repository URL Git có thể clone; phụ thuộc Git và quyền truy cập network/credential |
| URL Reader | Dùng API của SCM provider để tải file source | Thường nhanh hơn, tránh clone toàn bộ Git history và được khuyến nghị khi provider được hỗ trợ |

Preparer chịu trách nhiệm lấy source; nó không render Markdown thành HTML. Nếu dùng URL Reader, cần cấu hình SCM integration và credential đọc repository. Nếu dùng Git preparer, backend cần truy cập Git host và có cách xác thực phù hợp với repository private.

Trong kiến trúc external CI/CD, bước checkout thường do CI runner thực hiện bằng `actions/checkout`, `git clone` hoặc bước tương đương. Khi đó, pipeline đã chuẩn bị source directory và gọi TechDocs CLI trực tiếp; không cần gọi lại preparer của `techdocs-backend`.

## 6. Bước Prepare trong CI/CD

CI thường bắt đầu bằng việc checkout đúng repository và branch/commit cần build. Ví dụ GitHub Actions:

```yaml
steps:
  - name: Checkout documentation source
    uses: actions/checkout@v4
    with:
      fetch-depth: 1

  - name: Verify source files
    run: |
      test -f catalog-info.yaml
      test -f mkdocs.yml
      test -f docs/index.md
```

`fetch-depth: 1` đủ cho nhiều pipeline chỉ cần build nội dung tại commit hiện tại. Nếu workflow cần Git history, tags hoặc version metadata, điều chỉnh checkout depth theo nhu cầu.

Nếu documentation ở repository riêng, checkout repository đó vào một thư mục xác định và truyền thư mục này cho `--source-dir`. Đảm bảo descriptor và entity reference được lấy từ đúng nguồn. Với monorepo có nhiều component, mỗi site cần source directory và entity reference tương ứng; không publish cùng một output vào nhiều entity nếu nội dung không thuộc cùng entity.

## 7. Kiểm tra nguồn trước khi generate

Một số lỗi có thể phát hiện trước khi chạy generator:

- `catalog-info.yaml` tồn tại và khai báo đúng `kind`, `metadata.name`, `metadata.namespace`.
- `backstage.io/techdocs-ref` trỏ đúng thư mục/repository.
- `mkdocs.yml` nằm trong source directory.
- `docs_dir` và mọi file trong `nav` đúng đường dẫn.
- Hình ảnh, file download và relative links trỏ tới tài nguyên tồn tại.
- Không có secret trong Markdown, YAML hoặc asset.
- Plugin/extension MkDocs được TechDocs cho phép hoặc đã được review và allowlist.
- Source tree không chứa symlink trỏ ra ngoài repository tree.

TechDocs có thể loại bỏ plugin hoặc extension không nằm trong allowlist khi build. Chỉ mở rộng `dangerouslyAllowAdditionalPlugins` hoặc `dangerouslyAllowAdditionalExtensions` cho thành phần đã được kiểm tra; plugin MkDocs có thể thực thi code hoặc gọi network trong lúc build.

## 8. Bước Generate: chuyển Markdown thành static site

Generator nhận source tree và chạy documentation engine. MkDocs là engine mặc định; TechDocs cũng hỗ trợ Zensical qua module tương ứng. Generator tạo HTML, CSS, JavaScript được phép, hình ảnh, search data và metadata để TechDocs Reader hiển thị.

TechDocs CLI có lệnh:

```bash
techdocs-cli generate
```

Các tùy chọn quan trọng:

| Option | Ý nghĩa | Mặc định |
| --- | --- | --- |
| `--source-dir` | Thư mục chứa `mkdocs.yml` và docs source | `.` |
| `--output-dir` | Thư mục chứa site đã generate | `./site/` |
| `--no-docker` | Chạy engine/plugin trong môi trường hiện tại thay vì Docker | Tắt |
| `--docker-image` | Image generator tùy chỉnh | Image theo engine |
| `--engine` | Chọn engine, ghi đè annotation engine của entity | Theo annotation, sau đó MkDocs |

Ví dụ:

```bash
techdocs-cli generate \
  --source-dir . \
  --output-dir ./site
```

Mặc định CLI dùng Docker và TechDocs container để bảo đảm các dependency của generator được cài đúng. Nếu dùng `--no-docker`, runner phải tự cài đúng MkDocs/Zensical và các plugin cần thiết. Không thêm `--no-docker` chỉ để tránh Docker nếu môi trường runner chưa được chuẩn bị.

## 9. Chọn documentation engine

TechDocs CLI chọn engine theo thứ tự:

1. Tham số `--engine` nếu được truyền.
2. Annotation `backstage.io/techdocs-engine` trong `catalog-info.yaml`.
3. Engine mặc định là `mkdocs`.

Ví dụ entity chọn MkDocs:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
    backstage.io/techdocs-engine: mkdocs
```

Nếu tổ chức dùng Zensical và đã đăng ký generator tương ứng:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
    backstage.io/techdocs-engine: zensical
```

Engine phải được cài và đăng ký trong môi trường build/backend. Nếu entity hoặc cấu hình mặc định chọn engine không có generator tương ứng, build sẽ thất bại. TechDocs ghi engine đã dùng trong `techdocs_metadata.json` của site.

## 10. Xác minh kết quả Generate

Sau khi lệnh generate thành công, kiểm tra thư mục output:

```text
site/
├── index.html
├── architecture/
│   └── index.html
├── development/
│   └── index.html
├── operations/
│   └── deployment/
│       └── index.html
├── assets/
├── search/
└── techdocs_metadata.json
```

Đây là cấu trúc minh họa; tên thư mục và file phụ thuộc navigation, engine và plugin. `techdocs_metadata.json` lưu thông tin site và metadata phục vụ TechDocs, bao gồm content hash/etag được CLI tạo để so sánh nội dung khi publish.

Trước khi publish, kiểm tra:

- `site/index.html` tồn tại và không rỗng.
- Các trang trong navigation đã được tạo.
- Hình ảnh và asset được copy vào output.
- Không có file source nhạy cảm hoặc credential trong output.
- Metadata thể hiện đúng engine và site.
- Preview site bằng local server hoặc `techdocs-cli serve` cho kết quả đúng.

Không sửa trực tiếp file trong `site/` để chữa nội dung. Sửa Markdown hoặc `mkdocs.yml` trong source rồi chạy generate lại; output sẽ bị tạo mới.

## 11. Bước Publish: đưa static site lên storage

Publish upload thư mục output lên publisher mà Backstage backend có thể đọc. CLI hỗ trợ các loại publisher như AWS S3, Google Cloud Storage và Azure Blob Storage.

Cú pháp tổng quát:

```bash
techdocs-cli publish \
  --publisher-type <awsS3|googleGcs|azureBlobStorage> \
  --storage-name <bucket-or-container> \
  --entity <namespace/kind/name> \
  --directory ./site
```

Ví dụ AWS S3:

```bash
techdocs-cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --entity default/Component/payments-api \
  --directory ./site
```

Các tham số bắt buộc:

| Option | Giá trị | Giải thích |
| --- | --- | --- |
| `--publisher-type` | `awsS3`, `googleGcs`, `azureBlobStorage` | Loại publisher; phải khớp `techdocs.publisher.type` ở backend |
| `--storage-name` | Bucket hoặc container | Tên storage đích; với AWS/GCS là bucket, Azure là container |
| `--entity` | `namespace/kind/name` | Entity mà site thuộc về; giá trị phân biệt hoa/thường |
| `--directory` | `./site` | Thư mục output đã generate; mặc định `./site/` |

Storage path được tổ chức theo `namespace/kind/name/<files>`. Ví dụ `default/Component/payments-api`. Nếu publish sai entity reference, TechDocs backend sẽ tìm site ở path khác và người dùng có thể thấy trang không có tài liệu.

Publish không tạo bucket/container cho bạn. Storage phải tồn tại, publisher có credential ghi và backend có quyền đọc nội dung tương ứng.

## 12. Xác thực với storage và phân quyền CI/backend

CI publisher và Backstage reader có hai trách nhiệm khác nhau:

| Thành phần | Quyền cần có |
| --- | --- |
| CI/CD identity | Ghi/cập nhật site cho entity hoặc prefix được giao |
| TechDocs backend identity | Đọc site đã publish từ bucket/container |
| Storage administrator | Tạo bucket/container, lifecycle policy, encryption và access policy |

Ưu tiên workload identity hoặc cơ chế short-lived credentials của cloud provider. Với AWS, có thể dùng OIDC từ CI để assume role; với GCP/Azure, dùng Workload Identity Federation hoặc managed identity theo môi trường. Tránh lưu access key dài hạn trong Git repository hoặc `app-config.yaml`.

Không mở bucket public chỉ để TechDocs hiển thị nội dung. Backend nên đọc storage bằng identity riêng; CI chỉ có quyền ghi prefix cần thiết. Nếu tài liệu nội bộ cần hạn chế người đọc, kiểm soát quyền source repository, storage và Backstage theo mô hình triển khai của tổ chức.

## 13. Bỏ qua upload khi nội dung không đổi

`techdocs-cli generate` tự tính content hash/etag của site và ghi vào `techdocs_metadata.json`. Khi publish với `--skip-if-unchanged`, CLI so sánh etag local với etag đã publish. Nếu giống nhau, upload được bỏ qua để tiết kiệm thời gian và băng thông.

Ví dụ:

```bash
techdocs-cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --entity default/Component/payments-api \
  --directory ./site \
  --skip-if-unchanged
```

Tùy chọn này hữu ích khi pipeline chạy sau mọi thay đổi source nhưng nội dung tài liệu thực tế không đổi, ví dụ một commit chỉ sửa code. Etag phải được tạo từ bước generate tương ứng; không copy `site/` từ build khác rồi giả định metadata vẫn phản ánh đúng nội dung.

## 14. Pipeline CI/CD end-to-end

Ví dụ GitHub Actions cho một repository chứa docs và Component `payments-api`:

```yaml
name: Generate and publish TechDocs

on:
  push:
    branches:
      - main
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
      - 'catalog-info.yaml'

jobs:
  techdocs:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Prepare source
        uses: actions/checkout@v4
        with:
          fetch-depth: 1

      - name: Install TechDocs CLI
        run: npm install --global @techdocs/cli

      - name: Generate documentation
        run: techdocs-cli generate --source-dir . --output-dir ./site

      - name: Configure cloud identity
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ secrets.TECHDOCS_PUBLISH_ROLE_ARN }}
          aws-region: ${{ vars.AWS_REGION }}

      - name: Publish documentation
        env:
          TECHDOCS_S3_BUCKET_NAME: ${{ vars.TECHDOCS_S3_BUCKET_NAME }}
        run: |
          techdocs-cli publish \
            --publisher-type awsS3 \
            --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
            --entity default/Component/payments-api \
            --directory ./site \
            --skip-if-unchanged
```

Đây là khung tham khảo cho AWS. Cần cấu hình OIDC trust giữa GitHub Actions và AWS role, quyền ghi đúng bucket/prefix, region và repository secrets/variables tương ứng. Với GCS hoặc Azure Blob Storage, thay bước xác thực và `--publisher-type` theo provider.

Nếu repository chứa nhiều entity hoặc monorepo, tạo một job/site cho từng entity với source directory và `--entity` riêng. Không để hai pipeline đồng thời publish khác nội dung vào cùng entity/prefix nếu chưa có cơ chế concurrency hoặc serialization.

## 15. Cấu hình TechDocs backend để đọc site đã publish

Khi CI/CD chịu trách nhiệm generate/publish, backend nên dùng external builder:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET_NAME}
      region: ${AWS_REGION}
```

Ví dụ thể hiện nguyên tắc cấu hình; các credential/auth options cụ thể phụ thuộc AWS SDK và môi trường runtime. Backend cần quyền đọc bucket, còn CI role cần quyền ghi. Publisher type và storage name trong CLI phải khớp bucket mà backend cấu hình.

Với `builder: external`, TechDocs backend không generate tài liệu khi người dùng mở trang; nó đọc static site đã publish. Nếu pipeline chưa chạy hoặc publish sai entity, backend không thể tự tạo output thay thế.

## 16. Local/basic flow để phát triển

Khi mới thử TechDocs, có thể để backend tự tạo tài liệu:

```yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
  publisher:
    type: 'local'
```

Trong cấu hình này, backend dùng preparer lấy source, generator chạy engine và local publisher lưu output trên filesystem. Đây là cách nhanh để thử nghiệm mà chưa cần cloud storage hoặc CI pipeline.

Để preview riêng nội dung khi viết, có thể dùng:

```bash
npx @techdocs/cli serve
```

`serve` cung cấp preview trong môi trường gần với TechDocs; `serve:raw` chạy preview server của engine (ví dụ MkDocs) trực tiếp. Các lệnh này phục vụ phát triển nội dung, không thay thế generate/publish pipeline production.

## 17. Lỗi thường gặp theo từng bước

| Bước | Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- | --- |
| Prepare | Không tìm thấy source | `techdocs-ref` sai hoặc source directory không đúng | Kiểm tra annotation và checkout path |
| Prepare | `git clone`/URL Reader bị từ chối | SCM credential thiếu quyền hoặc host chưa cấu hình | Kiểm tra SCM integration và repository access |
| Prepare | Không thấy `mkdocs.yml` | `--source-dir` trỏ sai thư mục | Trỏ tới thư mục chứa MkDocs config |
| Prepare | Không có entity identity | Descriptor thiếu kind/name/namespace hoặc entity ref sai | Kiểm tra Catalog entity và namespace mặc định |
| Generate | MkDocs báo thiếu file trong nav | Đường dẫn navigation sai hoặc file chưa được commit | Sửa `mkdocs.yml`/docs tree |
| Generate | Plugin bị loại khỏi build | Plugin không nằm trong TechDocs allowlist | Chỉ allowlist plugin đã được audit |
| Generate | Docker image không chạy | Runner thiếu Docker hoặc không pull được image | Kiểm tra Docker daemon, registry và image |
| Generate | Engine không được đăng ký | Chọn engine không có generator tương ứng | Cài/đăng ký engine hoặc chọn MkDocs |
| Generate | Site output rỗng/không có index | Build lỗi hoặc output dir sai | Kiểm tra log generator và `--output-dir` |
| Publish | Access denied | CI identity thiếu quyền ghi | Cấp quyền write đúng bucket/prefix |
| Publish | Upload vào path không mong muốn | `--entity` sai namespace/kind/name | So khớp entity descriptor, nhớ case-sensitive |
| Publish | CLI không nhận publisher | `--publisher-type` không hợp lệ hoặc CLI cũ | Kiểm tra CLI version và publisher support |
| Publish | Upload chậm dù nội dung không đổi | Chưa dùng `--skip-if-unchanged` hoặc etag không khớp | Generate lại và bật skip flag |
| Reader | Backstage không tìm thấy site | Backend bucket/container hoặc entity path khác pipeline | So khớp publisher config và entity reference |
| Reader | Trang hiển thị bản cũ | Pipeline chưa chạy, publish thất bại hoặc cache | Kiểm tra workflow run, storage object và cache |

Thứ tự điều tra nên là **annotation/entity → source checkout/preparer → MkDocs config → generator output → publisher credentials/path → backend storage config → TechDocs Reader**. Cách này giúp xác định đúng giai đoạn bị lỗi thay vì thay đổi nhiều cấu hình cùng lúc.

## 18. Bảo mật và vận hành pipeline

Pipeline TechDocs xử lý nội dung và plugin do repository cung cấp. Hãy áp dụng các nguyên tắc:

- Runner chỉ có quyền đọc source và ghi đúng storage prefix cần thiết.
- Backend chỉ cần quyền đọc site; không dùng chung credential ghi của CI.
- Dùng OIDC/workload identity thay cho access key dài hạn nếu provider hỗ trợ.
- Không in environment, token, Authorization header hoặc response credential vào log.
- Không commit secret vào Markdown, `mkdocs.yml`, `catalog-info.yaml` hoặc static output.
- Audit MkDocs plugins và extensions; không mở allowlist chỉ để làm build hết cảnh báo.
- Kiểm tra URL ngoài, link, hình ảnh và nội dung được đưa vào static site.
- Kiểm soát concurrency để các build cũ không ghi đè site của commit mới hơn.
- Giữ build log và commit SHA để truy vết site được publish từ phiên bản source nào.
- Có quy trình xử lý tài liệu bị thu hồi hoặc repository bị xóa, gồm dọn static site khỏi storage nếu cần.

Nếu tài liệu chứa thông tin nội bộ, quyền đọc cần được quản lý đồng bộ giữa source repository, cloud storage và Backstage. Không giả định bucket private tự động làm mọi người dùng Backstage có quyền phù hợp; cần xác định cách backend phục vụ nội dung và permission model của portal.

## 19. Bài thực hành

Thiết lập pipeline TechDocs cho Component `payments-api`:

1. Kiểm tra `catalog-info.yaml` có `kind: Component`, `metadata.name: payments-api` và annotation `backstage.io/techdocs-ref` đúng.
2. Chuẩn bị `mkdocs.yml` cùng `docs/index.md`, `architecture.md` và `operations.md`.
3. Xác minh navigation và các relative links.
4. Checkout repository trong CI runner; xác nhận source directory chứa MkDocs config.
5. Cài TechDocs CLI và chọn engine phù hợp.
6. Chạy `techdocs-cli generate --source-dir . --output-dir ./site`.
7. Kiểm tra `site/index.html`, assets và `techdocs_metadata.json`.
8. Xác định entity reference dạng `default/Component/payments-api`.
9. Cấu hình publisher storage thử nghiệm và CI workload identity.
10. Chạy `techdocs-cli publish` với đúng publisher type, storage name, entity và directory.
11. Cấu hình Backstage backend `builder: external` và publisher cùng storage.
12. Mở TechDocs Reader của entity, xác minh site được đọc từ storage.
13. Chạy pipeline lần nữa khi không thay đổi docs và kiểm tra `--skip-if-unchanged`.
14. Thử sai entity reference hoặc thiếu file trong navigation để quan sát lỗi đúng giai đoạn; sau đó khôi phục.

Bảng ghi nhận:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| Entity source | Annotation và entity reference chính xác | ... |
| Prepare | Runner lấy đúng repository/branch/directory | ... |
| Generate | Engine tạo static site thành công | ... |
| Output validation | HTML, assets và metadata tồn tại | ... |
| Publish | Site được upload vào đúng entity path | ... |
| Storage access | CI ghi được, backend đọc được | ... |
| External builder | TechDocs Reader hiển thị site đã publish | ... |
| Skip unchanged | Upload được bỏ qua khi etag giống nhau | ... |
| Security | Không có secret trong log hoặc site output | ... |

## 20. Checklist và tiêu chí hoàn thành

Trước khi vận hành TechDocs pipeline, hãy xác nhận:

- [ ] Entity Catalog tồn tại, có kind/name/namespace và annotation `backstage.io/techdocs-ref` đúng.
- [ ] Đã phân biệt source directory, source reference và entity reference dùng khi publish.
- [ ] Repository có `mkdocs.yml`, docs directory và `index.md`.
- [ ] Bước Prepare checkout/đọc đúng source, branch và commit.
- [ ] SCM reader/preparer có quyền đọc source private khi cần.
- [ ] Navigation, relative links, hình ảnh và file tham chiếu hợp lệ.
- [ ] Documentation engine được cài/đăng ký và thống nhất giữa CI với backend.
- [ ] `techdocs-cli generate` dùng đúng `--source-dir`, `--output-dir` và engine.
- [ ] Generator output có HTML, assets và `techdocs_metadata.json` hợp lệ.
- [ ] `--entity` dùng đúng thứ tự namespace/kind/name và đúng chữ hoa/thường.
- [ ] Publisher type/storage name khớp với cấu hình TechDocs backend.
- [ ] CI identity có quyền ghi tối thiểu; backend identity có quyền đọc tối thiểu.
- [ ] Đã bật `--skip-if-unchanged` nếu pipeline có thể publish lặp không đổi nội dung.
- [ ] Backend dùng `builder: external` khi CI/CD chịu trách nhiệm generate/publish.
- [ ] Có log/commit SHA/correlation để truy vết lỗi prepare, generate và publish.
- [ ] Plugin/extension được audit; không có secret trong source, logs hoặc static output.
- [ ] Đã kiểm thử lỗi source, build, credential, storage path và đọc site từ entity page.

Người học hoàn thành chủ đề **TechDocs — Hiểu các bước chuẩn bị nguồn, sinh tài liệu và xuất bản** khi có thể giải thích vai trò của Preparer, Generator và Publisher; chuẩn bị source từ Catalog annotation hoặc CI checkout; chạy `techdocs-cli generate`; kiểm tra output; publish theo đúng entity reference và cấu hình Backstage đọc site đã xuất bản. Đây là quy trình nền tảng để **DEVOPS_BACKSTAGE** cung cấp tài liệu kỹ thuật có thể tái tạo, kiểm soát và khám phá ngay từ Software Catalog.

## Tài liệu tham khảo

- [Backstage — TechDocs Concepts: Preparing, Generating and Publishing](https://backstage.io/docs/features/techdocs/concepts/)
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [Backstage — Configuring CI/CD to Generate and Publish TechDocs](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — TechDocs Documentation Engines](https://backstage.io/docs/features/techdocs/engines/)
- [Backstage — TechDocs Getting Started](https://backstage.io/docs/features/techdocs/getting-started/)
