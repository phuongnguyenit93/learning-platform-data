# Tách sinh tài liệu trong CI khỏi phục vụ tài liệu trong Backstage

## 1. Mục tiêu của kiến trúc tách biệt

Trong TechDocs, **sinh tài liệu (generate/build)** và **phục vụ tài liệu (serve/read)** là hai trách nhiệm khác nhau. Generate chuyển Markdown cùng cấu hình MkDocs thành một static site. Serve lấy static site đã được tạo và hiển thị trong Backstage khi người dùng mở trang Docs của một Catalog entity.

Ở cấu hình cơ bản, `techdocs-backend` có thể tự lấy source, chạy generator, publish output rồi trả tài liệu cho người dùng. Cách này thuận tiện khi phát triển hoặc thử nghiệm. Khi portal có nhiều service, tài liệu lớn và nhiều instance backend, việc build ngay trong luồng request làm tăng tải, thời gian chờ và độ phức tạp khi mở rộng.

Kiến trúc được Backstage khuyến nghị cho production tách phần build sang CI/CD của repository. CI kiểm tra source, generate static site và publish lên cloud storage. Backstage chuyển sang `builder: external`; `techdocs-backend` chỉ đọc site từ storage và trả về TechDocs Reader. Nhờ đó, tải build được phân phối theo repository/CI runner, còn portal tập trung phục vụ nội dung đã sẵn sàng.

Trong module **DEVOPS_BACKSTAGE**, cách tổ chức này giúp Software Catalog tiếp tục là điểm điều hướng tới tài liệu, trong khi mỗi nhóm sở hữu repository và pipeline publish của mình. Platform Team quản lý chuẩn storage, quyền truy cập và cấu hình TechDocs dùng chung.

## 2. So sánh Basic và Recommended deployment

| Tiêu chí | Basic (`builder: local`) | Recommended (`builder: external`) |
| --- | --- | --- |
| Nơi generate | `techdocs-backend` khi người dùng mở Docs | CI/CD của repository hoặc hệ thống build ngoài |
| Nơi publish | Backend publish sau khi generate | CI publish sau khi generate |
| Nơi lưu mặc định | Filesystem của backend nếu dùng local publisher | External storage như S3, GCS hoặc Azure Blob Storage |
| Trách nhiệm backend | Prepare, generate, publish và đọc | Đọc site đã publish và phục vụ Reader |
| Thời gian mở tài liệu lần đầu | Có thể phải chờ source fetch và build | Thường chỉ cần đọc static files đã có |
| Mở rộng nhiều backend instance | Local filesystem gây khó chia sẻ và persistence | Storage dùng chung cho các instance |
| Phù hợp | Local development, demo và thử nghiệm | Production và portal có nhiều entity |

`builder: external` không phải một generator khác. Đây là lựa chọn build strategy báo cho TechDocs backend rằng một quy trình ngoài đã chịu trách nhiệm tạo và publish site. Nếu cấu hình external nhưng CI chưa publish, Backstage sẽ không tự build thay thế khi người dùng mở Docs.

Ví dụ cấu hình Basic thường dùng khi phát triển:

```yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
  publisher:
    type: 'local'
```

Ví dụ cấu hình Recommended dùng khi CI/CD đã publish site lên S3:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET_NAME}
      region: ${AWS_REGION}
```

## 3. Kiến trúc và trách nhiệm từng thành phần

Trong Recommended deployment, mỗi thành phần có ranh giới rõ ràng:

| Thành phần | Trách nhiệm | Có generate? | Có serve cho người dùng? |
| --- | --- | --- | --- |
| Git repository | Lưu Markdown, `mkdocs.yml`, `catalog-info.yaml` và asset | Không | Không |
| CI/CD runner | Checkout source, kiểm tra, chạy TechDocs CLI và publish | Có | Không |
| TechDocs CLI / generator | Tạo static site theo engine đã chọn | Có | Chỉ preview local khi dùng lệnh serve |
| Cloud storage | Lưu static site theo entity | Không | Không nên expose trực tiếp cho Reader trong mô hình khuyến nghị |
| `techdocs-backend` | Đọc static files từ publisher/storage, áp dụng xử lý cần thiết và trả API | Không khi external builder | Có, thông qua backend API |
| TechDocs frontend/Reader | Gọi backend và hiển thị tài liệu trong Backstage | Không | Hiển thị trong giao diện |
| Software Catalog | Cung cấp entity identity và metadata/source reference | Không | Là điểm vào trang entity và Docs |

```mermaid
flowchart LR
    subgraph REPO[Repository]
      SRC[docs/ + mkdocs.yml]
      ENT[catalog-info.yaml]
    end
    subgraph CI[CI/CD]
      CHECKOUT[Checkout + validate]
      GEN[TechDocs CLI generate]
      PUB[TechDocs CLI publish]
    end
    STORE[(Cloud storage)]
    subgraph PORTAL[Backstage]
      CAT[Software Catalog]
      UI[TechDocs Reader]
      BE[techdocs-backend<br/>builder: external]
    end
    SRC --> CHECKOUT
    ENT --> CAT
    CHECKOUT --> GEN --> PUB --> STORE
    CAT --> UI
    UI --> BE
    BE --> STORE
    STORE --> BE --> UI
```

CI và Backstage không cần dùng chung một runtime hoặc một filesystem. Hợp đồng giữa chúng là **entity reference + publisher/storage location + định dạng output TechDocs**.

## 4. Luồng request khi người dùng mở TechDocs

Khi developer mở tab Docs của `component:default/payments-api`, frontend TechDocs Reader gửi request tới `techdocs-backend`, bao gồm entity identity và đường dẫn trang hiện tại. Backend dùng publisher đã cấu hình để lấy các file cần thiết từ storage rồi trả nội dung cho Reader.

Luồng đọc:

1. Catalog cung cấp entity reference và trang entity.
2. Người dùng chọn Docs; TechDocs Reader xác định entity và đường dẫn tài liệu.
3. Reader gọi `techdocs-backend` API.
4. Backend truy vấn publisher/storage theo entity path và file path.
5. Backend trả HTML, CSS, hình ảnh, JSON và metadata cần thiết.
6. Reader áp dụng các transformer của TechDocs rồi hiển thị trang trong Backstage.

Trong quá trình phục vụ, TechDocs loại bỏ JavaScript khỏi static HTML trước khi đưa nội dung vào Backstage vì lý do bảo mật. Vì vậy, không thiết kế tài liệu phụ thuộc vào custom JavaScript tùy ý được publish trong site.

Điểm cần nhớ: `techdocs-backend` vẫn là lớp phục vụ nội dung và kết nối storage. Chuyển sang external builder không có nghĩa frontend tự đọc bucket hoặc backend bị loại bỏ.

## 5. Entity source reference và định danh site

Mỗi Catalog entity có annotation cho biết nguồn tài liệu:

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

`dir:.` cho biết `mkdocs.yml` và nội dung tài liệu nằm cùng thư mục với `catalog-info.yaml`. Khi CI checkout repository, source directory phải trỏ tới thư mục chứa `mkdocs.yml` đó.

Đối với entity có namespace `default`, kind `Component`, name `payments-api`, tham số publish là:

```text
default/Component/payments-api
```

Thứ tự entity triplet là `namespace/kind/name`, không phải `kind/namespace/name`. Giá trị này phải khớp entity Catalog mà người dùng mở. Với monorepo, mỗi entity có thể có source directory và entity reference riêng.

Annotation `backstage.io/techdocs-ref` và tham số `--entity` phục vụ hai mục đích khác nhau: annotation định vị source trong Catalog; `--entity` định danh nơi site được publish. Cần đồng bộ hai hợp đồng qua repository và CI.

## 6. Vì sao nên build trong CI/CD?

Tách build khỏi request đọc tài liệu đem lại các lợi ích vận hành:

- **Không chặn request người dùng bằng build:** lần đầu mở Docs không phải clone repository và chạy MkDocs.
- **Phân phối tải:** mỗi repository build trên runner riêng; có thể tăng runner theo số lượng thay đổi tài liệu.
- **Kiểm tra trước khi phát hành:** CI có thể lint, validate links và fail trước khi site mới được publish.
- **Tách quyền:** CI có quyền ghi storage; Backstage backend chỉ cần quyền đọc.
- **Tính bền vững:** static site nằm trong storage dùng chung, không phụ thuộc filesystem của một pod.
- **Triển khai nhiều instance:** mọi backend instance đọc cùng một site đã publish.
- **Truy vết:** có thể gắn build với commit SHA, pipeline run và entity reference.

Đổi lại, tổ chức phải vận hành pipeline, cloud storage, credential, cleanup và cơ chế bảo đảm mọi entity có tài liệu đều được publish. External builder không tự chạy pipeline; mỗi repository cần workflow phù hợp.

## 7. Chuẩn bị source trong CI

Pipeline cần checkout đúng branch/commit của repository chứa tài liệu. Cấu trúc thông thường:

```text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   ├── index.md
│   ├── architecture.md
│   └── operations.md
└── src/
    └── ...
```

Ví dụ bước checkout và kiểm tra file:

```yaml
steps:
  - name: Checkout source
    uses: actions/checkout@v4
    with:
      fetch-depth: 1

  - name: Validate TechDocs source
    run: |
      test -f catalog-info.yaml
      test -f mkdocs.yml
      test -f docs/index.md
```

Nếu `backstage.io/techdocs-ref` trỏ tới `dir:./documentation`, hãy truyền `./documentation` làm source directory. Nếu tài liệu nằm trong repository khác, checkout repository đó vào workspace và dùng đúng path. Không generate từ root monorepo khi `mkdocs.yml` thực tế nằm trong thư mục con.

## 8. Generate static site bằng TechDocs CLI

CI cài TechDocs CLI và các dependency của documentation engine. Ví dụ với MkDocs:

```bash
npm install --global @techdocs/cli
python -m pip install 'mkdocs-techdocs-core==1.*'

techdocs-cli generate \
  --source-dir . \
  --output-dir ./site
```

Theo mặc định, TechDocs CLI dùng Docker và TechDocs container để cung cấp môi trường generator. Có thể dùng `--no-docker` nếu runner đã cài đúng MkDocs, `mkdocs-techdocs-core` và mọi plugin cần thiết. Khi chọn `--no-docker`, CI phải quản lý version Python/package rõ ràng để kết quả build có thể tái tạo.

`generate` tạo site static cùng `techdocs_metadata.json`. Metadata này chứa thông tin như content hash/etag để CLI so sánh nội dung ở bước publish. Hãy giữ nguyên output của bước generate để publish; không copy site từ một build khác hoặc sửa thủ công metadata.

## 9. Publish site lên storage

Sau khi generate thành công, CI dùng `techdocs-cli publish` để upload output. Ví dụ AWS S3:

```bash
techdocs-cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --entity default/Component/payments-api \
  --directory ./site \
  --skip-if-unchanged
```

Ý nghĩa các tham số:

| Option | Mục đích |
| --- | --- |
| `--publisher-type` | Chọn `awsS3`, `googleGcs` hoặc `azureBlobStorage` theo publisher backend |
| `--storage-name` | Bucket/container nơi lưu site |
| `--entity` | Entity reference dạng `namespace/kind/name` |
| `--directory` | Thư mục output đã generate, ví dụ `./site` |
| `--skip-if-unchanged` | Bỏ upload khi etag của site mới giống site đã publish |

`--publisher-type` và storage name phải tương thích với `techdocs.publisher` trong Backstage `app-config.yaml`. Site được lưu theo entity path trong storage; publish nhầm entity reference khiến backend tìm không thấy tài liệu ở vị trí mà Reader yêu cầu.

## 10. Cấu hình Backstage ở chế độ external

Trong `app-config.yaml` của Backstage:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET_NAME}
      region: ${AWS_REGION}
```

Khi `builder` là `external`, backend không cố gắng generate và publish khi người dùng mở TechDocs. Nó đọc site đã có từ publisher. Với GCS hoặc Azure Blob Storage, thay `publisher.type` và cấu hình provider tương ứng.

Đây là cấu hình cốt lõi, chưa phải toàn bộ cấu hình credential. Runtime Backstage cần AWS role/identity có quyền đọc bucket; CI cần role/identity có quyền ghi. Không đặt chung một admin access key trong cả hai môi trường chỉ để tiện cấu hình.

Nếu dùng custom build strategy, hành vi có thể khác với default strategy. Với cấu hình thông thường, `local` có nghĩa backend tự build; `external` có nghĩa build do quy trình ngoài đảm nhiệm.

## 11. Publisher là hợp đồng giữa CI và Backstage

CI và backend phải thống nhất publisher type, storage name và entity path. Publisher hỗ trợ các backend storage phổ biến:

| Publisher | Cấu hình backend | Tham số CLI |
| --- | --- | --- |
| AWS S3 | `type: awsS3`, `awsS3.bucketName` | `--publisher-type awsS3 --storage-name <bucket>` |
| Google Cloud Storage | `type: googleGcs`, `googleGcs.bucketName` | `--publisher-type googleGcs --storage-name <bucket>` |
| Azure Blob Storage | `type: azureBlobStorage`, `azureBlobStorage.containerName` | `--publisher-type azureBlobStorage --storage-name <container>` |
| Local filesystem | `type: local` | Không dùng làm mô hình cloud CI/production đa instance nếu backend cần chia sẻ site |

Storage phải được tạo trước và cấu hình đúng region/container. CI không tự tạo bucket chỉ bằng `techdocs-cli publish`. Publisher backend cần biết nơi đọc site; CLI cần biết cùng nơi để ghi site.

## 12. Tách quyền ghi của CI và quyền đọc của Backend

Đây là một ranh giới bảo mật quan trọng của kiến trúc recommended:

| Identity | Hệ thống sử dụng | Quyền tối thiểu |
| --- | --- | --- |
| CI publisher role | GitHub Actions/Jenkins/CircleCI hoặc runner khác | Ghi/cập nhật object trong bucket hoặc prefix TechDocs được giao |
| Backstage reader role | `techdocs-backend` runtime | Đọc object và metadata site đã publish |
| Storage administrator | IaC/platform operations | Tạo bucket, encryption, lifecycle, access policy và audit |

Với AWS, có thể dùng OIDC từ GitHub Actions để assume role ngắn hạn. Backend chạy trên EKS/ECS hoặc môi trường AWS có thể dùng workload role tương ứng. Với GCP/Azure, ưu tiên Workload Identity Federation hoặc managed identity theo môi trường.

Không cấp quyền xóa toàn bucket cho CI nếu chỉ cần ghi site của một tập entity. Nếu pipeline cần dọn site cũ, tách quyền cleanup và giới hạn prefix/role riêng. Không mở bucket public chỉ để frontend truy cập; mô hình khuyến nghị để `techdocs-backend` đọc storage và phục vụ Reader.

## 13. Cấu hình AWS S3 và IAM ở mức nguyên tắc

Ví dụ cấu hình publisher:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET_NAME}
      region: ${AWS_REGION}
```

Nên tạo hai role khác nhau:

- `TechDocsPublisherRole`: CI được ghi object vào bucket/prefix dành cho TechDocs; nếu dùng `--skip-if-unchanged`, CLI cũng cần đọc metadata/etag cần thiết để so sánh theo publisher implementation.
- `BackstageTechDocsReaderRole`: backend được đọc object từ bucket/prefix, không cần quyền ghi.

Quyền IAM cụ thể phụ thuộc publisher implementation, bucket policy, encryption/KMS và tính năng được bật. Nếu bucket dùng SSE-KMS, role đọc/ghi có thể cần quyền KMS tương ứng. Hãy kiểm tra log access denied và tài liệu Cloud Storage chính thức để cấp đúng action; không copy policy `s3:*` hoặc `Resource: *` vào production.

## 14. Tích hợp CI/CD cho nhiều repository

Mỗi repository chứa tài liệu nên có workflow publish riêng hoặc dùng một reusable workflow của Platform Team. Workflow cần biết entity reference tương ứng.

Ví dụ GitHub Actions với AWS OIDC:

```yaml
name: Publish TechDocs

on:
  push:
    branches: [main]
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
      - 'catalog-info.yaml'

permissions:
  contents: read
  id-token: write

concurrency:
  group: techdocs-default-component-payments-api
  cancel-in-progress: false

jobs:
  publish:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ secrets.TECHDOCS_PUBLISH_ROLE_ARN }}
          aws-region: ${{ vars.AWS_REGION }}

      - name: Generate TechDocs
        run: npx @techdocs/cli generate --source-dir . --output-dir ./site

      - name: Publish TechDocs
        env:
          TECHDOCS_S3_BUCKET_NAME: ${{ vars.TECHDOCS_S3_BUCKET_NAME }}
        run: |
          npx @techdocs/cli publish \
            --publisher-type awsS3 \
            --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
            --entity default/Component/payments-api \
            --directory ./site \
            --skip-if-unchanged
```

Đây là workflow minh họa; AWS role cần có trust policy cho repository/branch hoặc environment cụ thể. Nếu dùng `npx` để gọi CLI, hãy pin version package theo quy ước tổ chức thay vì để build production thay đổi bất ngờ theo bản mới nhất. Cần cài MkDocs dependencies nếu dùng `--no-docker`; ví dụ này để CLI dùng Docker mặc định.

`concurrency` theo entity giúp tránh hai workflow cùng publish một site đồng thời. Khi repository có nhiều entity, hãy tạo concurrency key và `--entity` theo từng entity, không dùng cùng một giá trị hardcode.

## 15. Vận hành monorepo và nhiều entity

Trong monorepo, một repository có thể chứa nhiều `catalog-info.yaml` và nhiều site tài liệu. Mỗi entity cần xác định:

- Source directory chứa `mkdocs.yml` và `docs/`.
- Entity reference chính xác trong Catalog.
- Bộ lọc trigger phù hợp với thư mục docs/config tương ứng.
- Storage path riêng cho entity.
- Concurrency group riêng để tránh ghi đè site giữa các workflow.

Ví dụ cấu trúc:

```text
platform-monorepo/
├── services/
│   ├── payments-api/
│   │   ├── catalog-info.yaml
│   │   ├── mkdocs.yml
│   │   └── docs/
│   └── customer-profile/
│       ├── catalog-info.yaml
│       ├── mkdocs.yml
│       └── docs/
└── .github/workflows/
    └── techdocs.yml
```

Workflow có thể xác định entity thay đổi từ path hoặc dùng reusable workflow nhận `source-dir` và `entity-ref`. Không publish output của `services/payments-api` vào entity `customer-profile` chỉ vì chúng cùng repository.

## 16. Cache, latency và tính nhất quán

Với external storage, mỗi lần Reader tải nội dung có thể phát sinh request từ backend tới cloud storage. Nếu bucket ở xa backend hoặc site chứa nhiều asset, thời gian tải có thể tăng. Backstage cho phép cấu hình `techdocs-backend` sử dụng cache store được hỗ trợ để cache response và giảm số lần đọc storage.

Khi thiết kế cache:

- Đo latency thực tế trước khi bật cache hoặc thay TTL.
- Xác định thời gian tối đa người dùng chấp nhận thấy bản tài liệu cũ sau publish.
- Kiểm tra cache invalidation/expiry khi pipeline publish phiên bản mới.
- Theo dõi hit ratio, lỗi storage, kích thước response và thời gian tải trang.
- Không cache vô thời hạn nếu tài liệu cần cập nhật nhanh hoặc có quyền truy cập khác nhau.

Storage path theo entity thường được cập nhật khi pipeline publish site mới. Nếu một workflow cũ hoàn tất sau workflow mới, nó có thể ghi nội dung cũ lên cùng entity path. Dùng concurrency/serialization và chỉ publish từ branch/commit được phê duyệt để tránh stale build ghi đè.

## 17. Di chuyển từ Basic sang Recommended

Không chuyển `builder` sang external trước khi site đã được generate và publish từ CI. Một lộ trình an toàn:

1. Kiểm tra mọi entity cần TechDocs có source reference, MkDocs config và tài liệu hợp lệ.
2. Chọn cloud storage và tạo bucket/container.
3. Cấu hình Backstage publisher để đọc storage mới; kiểm tra credential đọc.
4. Tạo CI workflow cho một entity thử nghiệm; generate và publish site.
5. Mở entity trong Backstage và xác nhận Reader đọc được site từ storage.
6. Mở rộng workflow cho các repository/entity còn lại.
7. Xác minh mọi site đã publish, không còn entity quan trọng chỉ tồn tại trong local filesystem.
8. Đổi `techdocs.builder` từ `local` sang `external`.
9. Restart/rollout Backstage backend và kiểm tra các trang Docs.
10. Theo dõi lỗi storage, latency, cache và pipeline trong giai đoạn chuyển đổi.
11. Sau khi ổn định, thu hồi quyền ghi storage không cần thiết khỏi backend.

Nếu cần rollback, có thể tạm chuyển `builder` về local trong khi điều tra external storage, nhưng phải biết local builder có thể tạo site theo source hiện tại và dùng publisher đang cấu hình. Không dùng rollback để che giấu pipeline CI đang thất bại kéo dài.

## 18. Troubleshooting theo ranh giới CI và Backstage

| Hiện tượng | Lớp cần kiểm tra | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- | --- |
| CI không chạy khi docs đổi | Trigger workflow | Path filter thiếu `docs/**`, `mkdocs.yml` hoặc descriptor | Bổ sung path/branch trigger |
| Generate không tìm thấy config | Prepare/source directory | `--source-dir` trỏ sai nơi có `mkdocs.yml` | Kiểm tra checkout path và `techdocs-ref` |
| Build fail ở MkDocs plugin | Generator | Plugin thiếu dependency hoặc không được allowlist | Pin/cài plugin đã duyệt và xem build log |
| Publish báo access denied | CI identity | Role thiếu quyền ghi hoặc KMS | Kiểm tra OIDC trust, bucket policy và KMS |
| Publish thành công nhưng Docs không hiện | Entity/storage contract | Sai `--entity`, bucket hoặc publisher type | So khớp namespace/kind/name và backend config |
| Backend trả 404 | Reader/backend | Site chưa được publish hoặc path không tồn tại | Kiểm tra object path trong storage |
| Backend trả 403 | Backend identity | Role backend thiếu quyền đọc | Cấp read access đúng bucket/prefix |
| Trang vẫn là bản cũ | Pipeline/cache | Workflow chưa publish hoặc cache chưa hết hạn | Xem commit SHA, etag, publish log và cache TTL |
| Một entity ghi đè site của entity khác | Pipeline mapping | Entity reference hardcode sai | Dùng entity mapping theo repository/monorepo path |
| Nhiều workflow ghi đè lẫn nhau | Concurrency | Cùng publish một entity đồng thời | Dùng concurrency key theo entity và branch |
| Local chạy được nhưng CI fail | Environment parity | Khác version Python/MkDocs/plugin hoặc Docker | Pin dependencies, dùng cùng generator image |
| Backstage backend chậm khi đọc docs | Storage/network | Bucket xa hoặc nhiều asset | Đo latency và cấu hình cache phù hợp |

Thứ tự điều tra nên là **CI trigger → checkout/source directory → generate output → publish identity/path → storage object → backend publisher/read identity → Reader/cache**. Không thay đổi frontend route khi storage chưa có site đúng entity.

## 19. Bài thực hành

Thiết lập kiến trúc tách generate khỏi serve cho Component `payments-api`:

1. Xác minh `catalog-info.yaml` có `backstage.io/techdocs-ref: dir:.` và entity reference `default/Component/payments-api`.
2. Kiểm tra `mkdocs.yml`, `docs/index.md` và navigation.
3. Tạo S3 bucket thử nghiệm cho TechDocs.
4. Tạo CI role có quyền publish site vào bucket/prefix cần thiết; cấu hình OIDC nếu dùng GitHub Actions.
5. Tạo Backstage runtime role chỉ có quyền đọc site.
6. Thêm workflow checkout source, generate bằng TechDocs CLI và publish với đúng entity reference.
7. Chạy workflow và xác minh static files cùng `techdocs_metadata.json` xuất hiện trong storage path.
8. Cấu hình Backstage `techdocs.builder: external` và `publisher.type: awsS3` cùng bucket/region.
9. Mở trang Docs của Component trong Backstage và xác minh nội dung được đọc qua `techdocs-backend`.
10. Thu hồi quyền ghi khỏi backend role và xác nhận Reader vẫn hoạt động.
11. Thay đổi một file Markdown, chạy pipeline lại và xác minh bản mới xuất hiện.
12. Chạy hai workflow thử nghiệm cho cùng entity để kiểm tra concurrency và stale build protection.
13. Tạm làm sai `--entity` hoặc bucket để quan sát lỗi, sau đó khôi phục cấu hình đúng.

Bảng ghi nhận:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| Source contract | Annotation và entity reference khớp | ... |
| CI generation | Pipeline tạo static site thành công | ... |
| CI publish | Site được ghi đúng bucket và entity path | ... |
| CI identity | Chỉ có quyền ghi cần thiết | ... |
| Backend config | `builder: external`, publisher đúng storage | ... |
| Backend identity | Chỉ có quyền đọc | ... |
| Reader | Trang Docs hiển thị qua Backstage backend | ... |
| Update flow | Commit docs mới được publish và đọc được | ... |
| Concurrency | Workflow không ghi đè site mới bằng build cũ | ... |
| Cache/latency | Đã đo và có cách xử lý phù hợp | ... |

## 20. Checklist production

Trước khi vận hành TechDocs theo Recommended deployment, hãy xác nhận:

- [ ] Mỗi entity có `backstage.io/techdocs-ref` hợp lệ và source directory được xác định rõ.
- [ ] CI/CD của repository chịu trách nhiệm prepare, generate và publish site.
- [ ] Pipeline được kích hoạt khi tài liệu, MkDocs config hoặc metadata liên quan thay đổi.
- [ ] Generator/CLI và dependency MkDocs được pin version hoặc dùng image đã kiểm soát.
- [ ] CI xác minh source, navigation, link, plugin và static output trước publish.
- [ ] `techdocs-cli generate` tạo output hợp lệ và `techdocs_metadata.json`.
- [ ] `techdocs-cli publish` dùng đúng publisher type, storage name, entity reference và output directory.
- [ ] Backstage đặt `techdocs.builder: external` sau khi CI publish thành công.
- [ ] `techdocs.publisher` của backend khớp storage mà CI sử dụng.
- [ ] CI identity có quyền ghi tối thiểu; backend identity chỉ có quyền đọc.
- [ ] Storage không public ngoài chủ đích; `techdocs-backend` là lớp đọc và phục vụ Reader.
- [ ] Có OIDC/workload identity hoặc credential ngắn hạn khi provider hỗ trợ.
- [ ] Pipeline có concurrency control theo entity và chỉ publish source branch/commit hợp lệ.
- [ ] Có chiến lược cache dựa trên số liệu latency và yêu cầu freshness.
- [ ] Có log commit SHA, pipeline run, entity reference và kết quả publish để truy vết.
- [ ] Đã kiểm thử lỗi CI, access denied, sai entity path, cache cũ và backend read failure.
- [ ] Có quy trình rollback, xóa site cũ và thu hồi credential khi cần.

Người học hoàn thành chủ đề **Vận hành TechDocs — Tách sinh tài liệu trong CI khỏi phục vụ tài liệu trong Backstage** khi có thể giải thích Basic/Recommended architecture, tạo pipeline CI generate/publish static site, cấu hình external builder và cloud publisher cho Backstage, tách quyền ghi của CI khỏi quyền đọc của backend, và kiểm chứng luồng Reader lấy tài liệu qua `techdocs-backend`. Đây là nền tảng để **DEVOPS_BACKSTAGE** phục vụ tài liệu ổn định, có thể mở rộng và có ranh giới bảo mật rõ ràng khi portal chạy production.

## Tài liệu tham khảo

- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — Configuring CI/CD to Generate and Publish TechDocs](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [Backstage — Using Cloud Storage for TechDocs](https://backstage.io/docs/features/techdocs/using-cloud-storage/)
- [Backstage — TechDocs Concepts](https://backstage.io/docs/features/techdocs/concepts/)
- [Backstage — How to Migrate from Basic to Recommended](https://backstage.io/docs/next/features/techdocs/how-to-guides/)
