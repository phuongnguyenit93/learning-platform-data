# Cấu hình external builder và nơi lưu trữ dùng chung

## Mục tiêu học tập

Sau bài học thuộc chương **Vận hành TechDocs**, bạn có thể:

1. Phân biệt TechDocs Basic với Recommended deployment.
2. Cấu hình `techdocs.builder: external` để Backstage đọc site đã được tạo bên ngoài.
3. Tổ chức pipeline CI/CD dùng `@techdocs/cli` để generate và publish tài liệu.
4. Chọn nơi lưu trữ dùng chung như AWS S3, Google Cloud Storage hoặc Azure Blob Storage.
5. Tách credential ghi của pipeline khỏi credential đọc của `techdocs-backend`.
6. Đồng bộ entity reference, bucket/container, root path và quyền truy cập giữa CI/CD với Backstage.
7. Vận hành cache, cập nhật, xóa tài liệu cũ và xử lý lỗi thường gặp.

Trong mô-đun **DEVOPS_BACKSTAGE**, TechDocs đưa tài liệu kỹ thuật đến gần Software Catalog để lập trình viên có thể đọc hướng dẫn vận hành, kiến trúc và quy trình của từng service. Khi portal được triển khai với nhiều backend instance hoặc Kubernetes pod, lưu site trên ổ đĩa riêng của từng instance gây khó khăn cho việc mở rộng và duy trì dữ liệu. Bài học này hướng dẫn chuyển quá trình build sang CI/CD và dùng object storage làm nơi lưu trữ dùng chung cho toàn bộ Backstage.

## 1. Vì sao cần external builder và shared storage?

TechDocs tạo website tĩnh từ tài liệu Markdown trong repository. Một site sau khi build thường gồm HTML, CSS, hình ảnh, tài nguyên tĩnh và metadata mà TechDocs Reader cần để hiển thị. Có hai cách tổ chức quá trình build.

| Đặc điểm | Basic setup | Recommended setup |
| --- | --- | --- |
| Nơi build | `techdocs-backend` khi người dùng mở trang hoặc yêu cầu tài liệu | Pipeline CI/CD của repository |
| Builder | `techdocs.builder: local` | `techdocs.builder: external` |
| Nơi lưu mặc định | Filesystem của backend | Object storage dùng chung |
| Vai trò backend | Chuẩn bị nguồn, generate, publish và đọc tài liệu | Đọc site đã publish và phục vụ Reader |
| Quyền ghi storage | Backend cần quyền publish | Pipeline CI/CD cần quyền publish |
| Khả năng mở rộng nhiều pod | Phải chia sẻ/mount filesystem và xử lý tính bền vững | Các instance cùng đọc một storage |
| Thời điểm cập nhật | Khi backend thực hiện build theo request | Khi pipeline chạy sau thay đổi repository |

Trong Basic setup, khi TechDocs Reader yêu cầu trang tài liệu, `techdocs-backend` có thể lấy source, chạy generator, publish site rồi trả nội dung. Cách này thuận tiện để bắt đầu thử nghiệm, nhưng việc build tài liệu làm tăng tải cho backend và gắn thời gian tải trang với thời gian build.

Trong Recommended setup, CI/CD của repository chịu trách nhiệm tạo site. Sau đó pipeline ghi các file tĩnh vào một bucket hoặc container. Backstage chỉ đọc những file đã được publish. Đây là mô hình phù hợp hơn khi có nhiều repository, nhiều pod và nhu cầu cập nhật tài liệu độc lập với vòng đời backend.

```mermaid
flowchart LR
  subgraph Repo["Repository của service"]
    MD["docs/*.md"]
    MK["mkdocs.yml"]
    CI["CI/CD pipeline"]
    MD --> CI
    MK --> CI
    CI --> GEN["techdocs-cli generate"]
    GEN --> SITE["Static site"]
  end
  SITE -->|"publish / write"| STORE[("Shared object storage<br/>S3 / GCS / Azure")]
  subgraph Portal["Backstage deployment"]
    READER["TechDocs Reader"]
    BACKEND["techdocs-backend<br/>builder: external"]
    CACHE["Optional cache"]
    READER --> BACKEND
    BACKEND <--> CACHE
    BACKEND -->|"read / fetch"| STORE
    BACKEND --> READER
  end
  DEV["Developer"] --> READER
```

Hai luồng quyền cần được tách rõ:

- CI/CD có quyền ghi và cập nhật tài liệu trong vùng lưu trữ được giao.
- `techdocs-backend` có quyền đọc để phục vụ tài liệu cho người dùng.

Không cần cấp quyền publish cho từng Backstage pod khi pipeline đã đảm nhận việc publish. Tách quyền như vậy giúp giảm ảnh hưởng nếu một backend instance bị xâm nhập và làm rõ thành phần nào chịu trách nhiệm cập nhật nội dung.

## 2. Các thành phần trong luồng external build

| Thành phần | Trách nhiệm |
| --- | --- |
| Source repository | Lưu `catalog-info.yaml`, `mkdocs.yml`, thư mục `docs/`, ảnh và tài nguyên tài liệu |
| TechDocs Preparer | Lấy source từ SCM; có thể dùng URL Reader hoặc Git clone tùy cách build |
| Documentation engine | Tạo site tĩnh; mặc định là MkDocs, có thể cấu hình engine khác được hỗ trợ |
| `@techdocs/cli` | Công cụ chạy local, generate site và publish từ CI/CD |
| Object storage | Lưu site đã generate để nhiều pipeline/backend instance cùng truy cập |
| `techdocs-backend` | Đọc site từ storage và trả file cho TechDocs Reader |
| TechDocs Reader | Hiển thị tài liệu trong giao diện Backstage |

Với external builder, quá trình generate diễn ra trong CI/CD. `techdocs-backend` không tự tải Markdown và build lại mỗi khi người dùng mở tài liệu. Pipeline phải đảm bảo site đã được publish thành công trước khi người dùng mong đợi phiên bản mới xuất hiện trong portal.

### Entity reference là khóa định danh của site

Mỗi site được gắn với một entity trong Catalog. Lệnh publish dùng entity triplet theo thứ tự:

`<namespace>/<kind>/<name>`

Ví dụ: `default/Component/invoice-api`.

Các giá trị này phải khớp với entity trong `catalog-info.yaml`. Nếu namespace không được khai báo, dùng `default`. Đặc biệt, giá trị truyền cho `techdocs-cli publish --entity` có phân biệt chữ hoa/chữ thường. Không dùng tên repository thay cho entity name nếu hai giá trị khác nhau.

Đường dẫn object trong storage được tổ chức theo entity triplet:

```text
<bucket-or-container>/
└── default/
    └── Component/
        └── invoice-api/
            ├── index.html
            ├── search/
            ├── assets/
            └── techdocs_metadata.json
```

Đây là cách biểu diễn khái niệm của site prefix; các file thực tế phụ thuộc engine, plugin và nội dung tài liệu. Khi publish, CLI sử dụng entity reference để chọn đúng vị trí lưu. Backend cũng dùng entity reference đó để đọc site tương ứng.

## 3. Chuẩn bị entity và cấu trúc tài liệu nguồn

Trước khi chuyển sang external builder, kiểm tra repository có cấu trúc tài liệu hợp lệ. Cấu trúc được khuyến nghị là đặt `catalog-info.yaml` và `mkdocs.yml` cùng cấp, sau đó lưu nội dung trong `docs/`.

```text
invoice-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   ├── index.md
│   ├── architecture.md
│   ├── operations/
│   │   └── runbook.md
│   └── assets/
│       └── architecture.png
└── .github/
    └── workflows/
        └── techdocs.yml
```

Ví dụ `catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  description: API quản lý hóa đơn
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
```

Annotation `backstage.io/techdocs-ref: dir:.` thể hiện source tài liệu nằm cùng vị trí với descriptor. Đây là lựa chọn nên dùng trong phần lớn repository theo triết lý docs-like-code.

Nếu `mkdocs.yml` và `docs/` nằm trong thư mục con, dùng annotation tương ứng, ví dụ `backstage.io/techdocs-ref: dir:./documentation/`.

Nếu tài liệu nằm ở repository hoặc vị trí khác với `catalog-info.yaml`, có thể dùng `url:` trỏ tới vị trí được SCM integration hỗ trợ. Hãy kiểm tra URL theo đúng provider và branch/path. Không khai báo `dir:.` nếu `mkdocs.yml` không thực sự nằm tại thư mục được tham chiếu.

Ví dụ `mkdocs.yml` tối thiểu:

```yaml
site_name: Invoice API
nav:
  - Tổng quan: index.md
  - Kiến trúc: architecture.md
  - Vận hành:
      - Runbook: operations/runbook.md
plugins:
  - techdocs-core
```

Đảm bảo `docs/index.md` tồn tại. TechDocs cần cấu hình MkDocs và tài nguyên nguồn đầy đủ để build. Nếu dùng plugin hoặc extension bổ sung, kiểm tra plugin đó tương thích với TechDocs và được cài trong môi trường CI.

## 4. Cấu hình Backstage dùng external builder

Trong `app-config.yaml` của Backstage, đặt `techdocs.builder` thành `external` và khai báo publisher tương ứng với nơi CI/CD publish site.

Ví dụ dùng AWS S3:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: 'company-techdocs'
      region: ${TECHDOCS_AWS_REGION}
      bucketRootPath: '/documentation'
```

Trong cấu hình này:

- `builder: external` yêu cầu backend đọc site đã được tạo ở bên ngoài.
- `publisher.type` chọn implementation để đọc file từ storage.
- `bucketName` là bucket dùng chung cho các site TechDocs.
- `region` xác định AWS region của bucket.
- `bucketRootPath` là prefix gốc tùy chọn để gom các site vào một thư mục logic.

Nếu dùng `bucketRootPath`, pipeline publish cũng phải dùng cùng root path. Nếu một bên publish vào `/documentation` còn backend đọc ở root bucket, TechDocs sẽ báo không tìm thấy tài liệu dù object đã tồn tại.

Khi builder là external, cấu hình generator của Backstage không quyết định cách CI build site. Pipeline tự chọn môi trường chạy engine: có thể dùng TechDocs container hoặc cài engine và plugin trực tiếp trên runner. Tùy chọn `techdocs.generator.runIn` chỉ có ý nghĩa khi backend thực hiện local build.

### Cấu hình cho Google Cloud Storage

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'googleGcs'
    googleGcs:
      bucketName: 'company-techdocs'
      projectId: 'platform-project'
      bucketRootPath: '/documentation'
```

Google Cloud client có thể sử dụng Application Default Credentials từ môi trường chạy Backstage, ví dụ Workload Identity hoặc `GOOGLE_APPLICATION_CREDENTIALS`. Nếu credential nằm trong file, mount file vào backend và tham chiếu bằng cấu hình `$file`; tránh commit service account key vào repository.

### Cấu hình cho Azure Blob Storage

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'azureBlobStorage'
    azureBlobStorage:
      containerName: 'company-techdocs'
      credentials:
        accountName: ${TECHDOCS_AZURE_STORAGE_ACCOUNT}
```

Azure có thể dùng workload identity/service principal theo cấu hình môi trường. Nếu dùng connection string hoặc account key để thử nghiệm, lấy giá trị từ secret injection và không lưu trực tiếp trong Git. Với external publisher, backend chỉ cần quyền đọc blob/container để phục vụ tài liệu.

### So sánh các publisher

| Publisher | `publisher.type` | Tên storage | Xác thực thường dùng |
| --- | --- | --- | --- |
| Local filesystem | `local` | Publish directory | Filesystem permission |
| Google Cloud Storage | `googleGcs` | Bucket name | Application Default Credentials / service account |
| AWS S3 | `awsS3` | Bucket name | IAM role, workload identity hoặc AWS credential provider |
| Azure Blob Storage | `azureBlobStorage` | Container name | Managed identity, service principal hoặc credential phù hợp |

Local filesystem hữu ích cho phát triển đơn instance. Trong môi trường nhiều pod, local publisher chỉ phù hợp nếu có shared persistent filesystem được mount và vận hành nhất quán trên tất cả instance. Object storage thường đơn giản hơn để scale, backup, lifecycle và cấp quyền.

## 5. Tách quyền đọc và ghi storage

Nơi lưu trữ dùng chung là ranh giới bảo mật quan trọng. Không nên cấp cùng một credential có toàn quyền cho Backstage backend và mọi pipeline.

| Thành phần | Quyền cần thiết | Mục đích |
| --- | --- | --- |
| CI/CD publisher | List, create/upload và xóa object cũ trong prefix được giao | Publish phiên bản tài liệu mới và dọn file lỗi thời |
| `techdocs-backend` | List/read object | Tìm và phục vụ file cho TechDocs Reader |
| Developer đọc tài liệu | Quyền truy cập Backstage theo chính sách portal | Đọc tài liệu qua backend |
| Administrator storage | Quản lý bucket/container và IAM | Cấu hình, backup, retention và sự cố storage |

### AWS S3

Với AWS S3, quyền tối thiểu thường được tách như sau:

| Hoạt động | IAM action tiêu biểu |
| --- | --- |
| Backend đọc bucket metadata/list | `s3:ListBucket` |
| Backend đọc site | `s3:GetObject` |
| CI upload site | `s3:PutObject` |
| CI dọn object cũ khi publish lại | `s3:DeleteObject`, `s3:DeleteObjectVersion` |

Phạm vi resource nên giới hạn ở bucket và prefix TechDocs. CI publisher cần quyền ghi/xóa để cập nhật site; backend reader chỉ cần đọc. Nếu bucket bật versioning hoặc chính sách retention, kiểm tra cách xóa object/version phù hợp với chính sách đó.

Ví dụ cấu hình IAM chỉ mang tính minh họa; điều chỉnh ARN và prefix theo bucket thực tế:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListTechDocsBucket",
      "Effect": "Allow",
      "Action": ["s3:ListBucket"],
      "Resource": ["arn:aws:s3:::company-techdocs"]
    },
    {
      "Sid": "ReadTechDocsObjects",
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": ["arn:aws:s3:::company-techdocs/documentation/*"]
    }
  ]
}
```

Đây là policy đọc dành cho backend. Tạo policy riêng cho CI publisher có thêm `PutObject` và các quyền xóa object cần thiết. Không gắn policy writer vào service account của portal.

### Google Cloud Storage

Tạo bucket riêng cho TechDocs. Dùng service account hoặc workload identity cho pipeline publish; dùng identity chỉ đọc cho Backstage backend. Có thể dùng role có sẵn hoặc custom role, nhưng cần đảm bảo quyền đọc object và quyền ghi/xóa object đúng theo từng bên.

### Azure Blob Storage

Với Azure Blob Storage, backend external reader có thể dùng role `Storage Blob Data Reader`. CI publisher cần quyền ghi và xóa blob, thường thông qua `Storage Blob Data Owner` hoặc role custom tương đương. Ưu tiên Managed Identity hoặc Workload Identity Federation khi nền tảng hỗ trợ.

### Nguyên tắc credential

- Không dùng cùng một access key cho CI và Backstage backend.
- Ưu tiên IAM role, workload identity hoặc federation thay cho access key dài hạn.
- Lưu credential trong secret manager của cloud hoặc CI provider.
- Giới hạn quyền theo bucket/container và prefix của môi trường.
- Luân chuyển credential và thu hồi quyền khi pipeline hoặc service account không còn sử dụng.
- Không log credential, request header hoặc file cấu hình đã resolve secret.

## 6. Cấu hình CI/CD generate và publish site

Mỗi repository chứa tài liệu nên có một workflow được kích hoạt khi các file liên quan thay đổi. Pipeline gồm bốn bước:

1. Checkout repository.
2. Cài @techdocs/cli, documentation engine và các plugin cần thiết.
3. Generate static site.
4. Publish site vào storage bằng entity reference chính xác.

Lệnh cơ bản:

```bash
npx @techdocs/cli generate --no-docker --source-dir . --output-dir ./site
npx @techdocs/cli publish --publisher-type awsS3 --storage-name company-techdocs --entity default/Component/invoice-api --directory ./site --awsBucketRootPath /documentation --skip-if-unchanged
```

Tùy chọn --no-docker yêu cầu CI runner đã cài engine và các dependency cần thiết. Nếu không dùng tùy chọn này, TechDocs CLI sử dụng container phù hợp để build tài liệu. Chọn một cách nhất quán và pin phiên bản CLI, MkDocs cùng plugin để kết quả build có thể tái lập.

### Ví dụ GitHub Actions với AWS

Workflow dưới đây minh họa publish sau khi có thay đổi trong tài liệu hoặc cấu hình TechDocs. Có thể dùng GitHub OIDC để assume role thay cho access key tĩnh nếu AWS account và trust policy đã được cấu hình.

```yaml
name: Publish TechDocs
on:
  push:
    branches: [main]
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
      TECHDOCS_BUCKET: company-techdocs
      TECHDOCS_ENTITY: default/Component/invoice-api
      AWS_REGION: ap-southeast-1
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::123456789012:role/techdocs-publisher
          aws-region: ${{ env.AWS_REGION }}
      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: '22'
      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Install TechDocs tools
        run: |
          npm install --global @techdocs/cli
          python -m pip install 'mkdocs-techdocs-core==1.*'
      - name: Generate documentation
        run: techdocs-cli generate --no-docker --source-dir . --output-dir ./site
      - name: Publish documentation
        run: techdocs-cli publish --publisher-type awsS3 --storage-name "$TECHDOCS_BUCKET" --entity "$TECHDOCS_ENTITY" --directory ./site --awsBucketRootPath /documentation --skip-if-unchanged
```

Các tên bucket, entity, region và role ARN trong ví dụ là giá trị minh họa. Hãy thay bằng thông tin môi trường thật. Trust policy của role cần giới hạn repository, organization, branch hoặc GitHub Environment được phép publish.

Nếu dùng access key thay vì OIDC, đặt key trong GitHub Actions Secrets và expose dưới dạng environment variables chỉ trong job publish. Không ghi key vào YAML hoặc output của step.

### Vì sao dùng --skip-if-unchanged?

Lệnh techdocs-cli generate tạo content hash/etag trong techdocs_metadata.json. Khi publish với --skip-if-unchanged, CLI so sánh etag với phiên bản đã lưu và bỏ qua upload nếu nội dung không đổi. Điều này giảm thời gian và băng thông trong pipeline.

Tùy chọn này không thay thế trigger đúng. Nếu workflow không chạy khi mkdocs.yml, ảnh hoặc file Markdown thay đổi, site sẽ không được cập nhật. Hãy đưa mọi file ảnh hưởng đến build vào path filter của workflow.

### Chọn trigger phù hợp

| Thay đổi | Có nên chạy pipeline? |
| --- | --- |
| File trong docs/** | Có |
| mkdocs.yml | Có |
| Ảnh, sơ đồ, file tải về được tài liệu tham chiếu | Có |
| Dependency hoặc plugin build tài liệu | Có |
| catalog-info.yaml thay đổi entity name/namespace hoặc TechDocs reference | Có |
| Thay đổi code không liên quan tài liệu | Tùy chính sách; có thể bỏ qua để tiết kiệm CI |

Nếu entity reference thay đổi, cần lập kế hoạch chuyển site sang prefix mới và xử lý site cũ. Chỉ đổi giá trị --entity trong workflow mà không kiểm tra storage path có thể làm trang tài liệu mới không tìm thấy site đã publish.

## 7. Căn chỉnh entity, publisher và storage path

Một site chỉ hiển thị khi pipeline và Backstage cùng trỏ tới một vị trí. Hãy kiểm tra bốn giá trị:

| Giá trị | Nơi khai báo | Ví dụ |
| --- | --- | --- |
| Entity triplet | catalog-info.yaml và --entity | default/Component/invoice-api |
| Publisher type | Backend techdocs.publisher.type và CLI --publisher-type | awsS3 |
| Storage name | Backend bucket/container config và CLI --storage-name | company-techdocs |
| Root path/prefix | Backend bucketRootPath và CLI root path option | /documentation |

Các giá trị phải khớp giữa hai bên. Kiểm tra cả chữ hoa/chữ thường của kind và namespace/name. Nếu pipeline publish vào prefix khác, Backstage có thể trả 404 dù object đã tồn tại trong bucket.

### Quy trình xác minh thủ công

1. Mở catalog-info.yaml, ghi lại metadata.name, metadata.namespace và kind.
2. Chuyển các giá trị đó thành chuỗi namespace/kind/name.
3. Kiểm tra publisher type của Backstage backend.
4. Kiểm tra bucket/container và root path trong backend config.
5. Đọc lệnh publish của CI để xác nhận các tham số giống nhau.
6. Kiểm tra storage object có prefix entity tương ứng.
7. Kiểm tra object index.html và techdocs_metadata.json đã được publish.
8. Mở TechDocs page trong Backstage và xác nhận backend đọc đúng site.

## 8. Vận hành nhiều Backstage instance

Khi chạy nhiều pod, tất cả instance phục vụ TechDocs cần dùng chung một cấu hình publisher và một vùng dữ liệu. Không để mỗi pod dùng thư mục local độc lập.

### Mô hình nhiều pod

```mermaid
flowchart TB
  CI1["CI: invoice-api"] --> STORE[("Shared TechDocs bucket")]
  CI2["CI: payment-api"] --> STORE
  CI3["CI: customer-api"] --> STORE
  STORE --> B1["Backstage pod 1<br/>reader"]
  STORE --> B2["Backstage pod 2<br/>reader"]
  STORE --> B3["Backstage pod 3<br/>reader"]
  LB["Load balancer"] --> B1
  LB --> B2
  LB --> B3
  USERS["Developers"] --> LB
```

Shared storage đem lại các lợi ích:

- Pod có thể restart hoặc được thay thế mà không mất site tài liệu.
- Mọi backend instance đọc cùng một phiên bản đã publish.
- Tăng/giảm số pod không cần đồng bộ thư mục local.
- Có thể quản lý lifecycle, backup, retention và xóa site tập trung.
- Pipeline của từng repository publish độc lập, không cần truy cập filesystem của Backstage.

Nếu vẫn chọn local publisher trong môi trường production, cần có shared persistent volume được mount đồng nhất trên mọi instance, quyền đọc/ghi chính xác và chiến lược backup. Chỉ mount một volume cục bộ vào một pod sẽ không tạo thành shared storage cho toàn bộ deployment.

## 9. Cache và hiệu năng khi đọc storage

Trong Recommended setup, techdocs-backend phải lấy file từ object storage khi người dùng mở trang. Khoảng cách mạng, latency của provider, kích thước ảnh và số lượng request có thể làm thời gian tải tăng.

Backstage hỗ trợ cấu hình cache store cho backend. Nếu storage ở region khác hoặc có nhiều request lặp lại, cache có thể giảm số lần đọc object storage và cải thiện thời gian phản hồi.

Khi thiết kế cache:

1. Chọn TTL phù hợp với tần suất publish tài liệu.
2. Đảm bảo các backend instance dùng cache store tương thích khi chạy phân tán.
3. Theo dõi hit/miss, latency và lỗi đọc storage.
4. Kiểm tra thời điểm cache hết hạn sau một lần publish mới.
5. Tránh TTL quá dài nếu nhóm cần tài liệu mới xuất hiện ngay sau merge.

--skip-if-unchanged giảm số lần ghi storage khi nội dung không đổi; cache ở backend giảm số lần đọc. Đây là hai tối ưu ở hai chặng khác nhau của luồng dữ liệu.

Không nên giải quyết stale content bằng cách xóa toàn bộ bucket. Trước tiên xác định object prefix, etag, cache TTL và entity triplet. Xóa toàn bộ storage có thể làm mất tài liệu của những service khác.

## 10. Bảo mật nội dung và quyền truy cập

Tài liệu nội bộ có thể chứa kiến trúc, runbook, URL dashboard và hướng dẫn vận hành. Vì vậy, bucket/container không nên được mở public chỉ để TechDocs Reader tải được file.

Kiến trúc được khuyến nghị là:

- Giữ bucket/container private.
- Chỉ cấp quyền đọc cho techdocs-backend.
- Chỉ cấp quyền publish cho CI/CD identity đã được xác thực.
- Cho người dùng truy cập thông qua Backstage và cơ chế authentication/authorization của portal.
- Giới hạn quyền CI theo repository, branch, environment và storage prefix.

Nếu cho TechDocs Reader đọc trực tiếp từ storage, cần tự giải quyết access control cho từng nhóm người dùng, cách cấp URL và nguy cơ public tài liệu. Không bật public access chỉ để tránh lỗi credential của backend.

### Kiểm soát plugin trong quá trình build

Pipeline build tài liệu có thể cài MkDocs plugins hoặc extension Python. Plugin chạy trong môi trường build và có thể thực hiện request mạng hoặc thực thi code. Vì vậy:

- Chỉ cho phép plugin đã được review và pin version.
- Không chạy build với credential production rộng quyền.
- Dùng runner cô lập, giới hạn network egress khi phù hợp.
- Không cho PR từ fork nhận secret publish.
- Tách job kiểm tra/build thử khỏi job publish production.
- Chỉ publish từ branch hoặc environment đã được bảo vệ.

External builder tách tải build khỏi Backstage backend; điều đó không tự động làm cho pipeline an toàn. CI runner và các plugin được cài vẫn cần được quản lý như một phần của supply chain.

## 11. Chuyển từ Basic sang Recommended

Không nên đổi builder sang external trước khi pipeline đã publish site và backend đọc được storage. Nếu đổi quá sớm, Backstage sẽ ngừng tự build tài liệu trong khi object storage chưa có site tương ứng.

Quy trình chuyển đổi:

1. Kiểm kê entity đang có TechDocs và xác định entity triplet của từng site.
2. Tạo bucket/container chuyên dụng và chọn region gần backend.
3. Cấu hình IAM/role riêng cho CI publisher và Backstage reader.
4. Cấu hình techdocs.publisher trong Backstage, có thể vẫn giữ builder local trong giai đoạn chuẩn bị.
5. Thêm CI workflow generate/publish cho từng repository.
6. Chạy pipeline và xác minh object đã xuất hiện đúng prefix.
7. Kiểm tra TechDocs page đọc được site từ storage.
8. Khi các repository quan trọng đã publish ổn định, chuyển techdocs.builder sang external.
9. Theo dõi lỗi 404, quyền đọc, latency và số lần build/publish.
10. Sau khi xác nhận ổn định, loại bỏ quyền ghi storage không còn cần ở Backstage backend.

Nếu có nhiều repository, triển khai theo từng nhóm hoặc môi trường. Giữ khả năng quay lại cấu hình cũ trong thời gian chuyển đổi, nhưng tránh để hai luồng build cùng ghi đè một entity site mà không có quy tắc rõ ràng.

## 12. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| TechDocs báo không tìm thấy site | Pipeline chưa publish hoặc entity triplet sai | Kiểm tra entity triplet, bucket prefix và object index.html |
| Pipeline publish thành công nhưng Backstage trả 404 | Backend đọc sai bucket/container hoặc root path | So sánh publisher type, storage name và bucketRootPath |
| Access denied khi publish | CI thiếu quyền upload/list/delete | Kiểm tra IAM role, token và prefix policy |
| Backstage không đọc được site | Backend thiếu quyền GetObject/read blob | Kiểm tra read-only identity và bucket policy |
| Chỉ một số entity lỗi | Namespace, kind hoặc name không khớp | Đối chiếu Catalog entity với entity triplet |
| Site cũ vẫn xuất hiện | Pipeline chưa chạy, etag không đổi hoặc cache còn hiệu lực | Kiểm tra trigger, publish output, etag và cache TTL |
| Một pod đọc được, pod khác lỗi | Cấu hình hoặc credential không đồng nhất giữa pod | So sánh config, identity và network của các instance |
| Build lỗi trong CI | Thiếu mkdocs.yml, dependency hoặc plugin | Chạy techdocs-cli serve hoặc generate tại repository |
| Tài liệu bị thiếu một số file | File không nằm trong source archive hoặc bị export-ignore | Kiểm tra archive, Git attributes và techdocs-ref |
| Link ảnh hoặc trang con bị hỏng | Đường dẫn tương đối hoặc cấu trúc site không đúng | Kiểm tra nav, assets và kết quả trong site directory |
| Publish xóa nhầm nội dung | Nhiều pipeline dùng chung prefix hoặc entity ref trùng | Kiểm tra storage prefix và mapping entity |

### Kiểm tra build ở local

Clone repository và chạy:

```bash
npx @techdocs/cli serve
```

Lệnh này giúp xem site trong môi trường gần với TechDocs/Backstage. Nếu cần chỉ kiểm tra engine, có thể dùng techdocs-cli serve:raw. Khi build không thành công, đọc lỗi của MkDocs trước khi kiểm tra storage; storage chỉ tham gia ở bước publish và read.

### Kiểm tra nội dung archive

Trong một số trường hợp, URL Reader lấy source thông qua archive do SCM provider cung cấp. Nếu file tài liệu bị đánh dấu export-ignore trong .gitattributes, archive có thể không chứa file đó. TechDocs có thể build một site thiếu nội dung hoặc không tìm thấy mkdocs.yml. Kiểm tra source archive và annotation backstage.io/techdocs-ref.

### Kiểm tra metadata và entity path

Lệnh publish yêu cầu entity dạng namespace/kind/name. Nếu entity không khai báo namespace, dùng default. Không tự đổi chữ hoa/thường của kind hoặc name khi publish. Đối chiếu đúng triplet và root path trước khi xóa hoặc publish lại site.

## 13. Checklist vận hành production

- [ ] techdocs.builder được đặt là external sau khi pipeline publish hoạt động ổn định.
- [ ] Backstage backend và CI/CD dùng cùng publisher type.
- [ ] Bucket/container là vùng lưu trữ dùng chung, không phụ thuộc filesystem riêng của một pod.
- [ ] Entity triplet trong CI khớp với Catalog entity.
- [ ] Root path trong CLI và backend config giống nhau.
- [ ] Bucket/container không public.
- [ ] CI publisher có quyền ghi và dọn object cũ trong prefix được giao.
- [ ] Backstage backend chỉ có quyền đọc object.
- [ ] Credential được inject từ secret manager hoặc workload identity.
- [ ] Workflow chạy khi tài liệu, mkdocs.yml hoặc metadata liên quan thay đổi.
- [ ] Engine, CLI và plugin dependencies được pin version.
- [ ] Có kiểm tra build trước khi publish.
- [ ] Có cache/monitoring phù hợp với latency của storage.
- [ ] Có backup, retention và quy trình xóa site theo entity.
- [ ] Không để fork/untrusted pull request truy cập credential publish.
- [ ] Có cảnh báo cho build failure, publish failure, read error và 404 tăng bất thường.

## 14. Bài thực hành

**Bối cảnh:** portal Backstage chạy ba pod trên Kubernetes. Mỗi pod hiện đang lưu TechDocs trên filesystem riêng. Khi pod restart, một số site không còn đọc được. Nhóm Platform muốn chuyển sang external builder và một bucket dùng chung.

**Yêu cầu:**

1. Tạo bucket/container riêng cho TechDocs.
2. Chọn publisher type và cấu hình techdocs.builder: external.
3. Tạo hai identity riêng: CI publisher có quyền ghi; Backstage backend có quyền đọc.
4. Cập nhật catalog-info.yaml với backstage.io/techdocs-ref: dir:.
5. Tạo workflow CI checkout, cài TechDocs CLI/engine, generate site và publish theo entity triplet.
6. Kiểm tra prefix object trong storage và xác nhận index.html, techdocs_metadata.json tồn tại.
7. Mở TechDocs page qua Backstage và xác nhận site được đọc từ shared storage.
8. Triển khai cấu hình cho cả ba pod và xác nhận mỗi pod đều đọc được cùng site.
9. Thay đổi một file Markdown, chạy pipeline lại và xác minh nội dung cập nhật.
10. Thử user/identity không có quyền đọc storage và xác nhận bucket vẫn private.
11. Bật --skip-if-unchanged, chạy pipeline khi nội dung không đổi và kiểm tra upload được bỏ qua.

**Tiêu chí hoàn thành:** ba pod phục vụ cùng một site; CI publish được; backend chỉ đọc; entity path và root path khớp; bucket không public; thay đổi tài liệu được phản ánh sau pipeline; không có credential trong repository hoặc logs.

## 15. Câu hỏi tự kiểm tra

1. builder: external thay đổi trách nhiệm của techdocs-backend như thế nào?
2. Vì sao local filesystem không phù hợp khi mỗi Backstage pod có volume riêng?
3. CI publisher và Backstage reader cần những quyền khác nhau nào?
4. techdocs-cli publish --entity nhận giá trị theo thứ tự nào?
5. bucketRootPath phải đồng bộ với tùy chọn nào trong CLI?
6. --skip-if-unchanged sử dụng metadata nào để quyết định bỏ qua upload?
7. Vì sao không nên mở public bucket để phục vụ TechDocs?
8. Những thay đổi repository nào cần kích hoạt pipeline publish?
9. Khi pipeline publish thành công nhưng Backstage trả 404, nên kiểm tra gì trước?
10. Vì sao plugin MkDocs cần được review và pin version trong CI?

**Gợi ý:** external builder đọc site đã publish; object storage giúp nhiều pod chia sẻ dữ liệu; CI có quyền ghi/xóa còn backend chỉ đọc; entity là namespace/kind/name; root path phải khớp giữa CLI và backend; etag/content hash hỗ trợ skip upload; giữ bucket private và để backend làm lớp đọc; trigger theo tài liệu/config; kiểm tra entity triplet, publisher và prefix; plugin build có thể chạy code trong runner.

## Tài liệu tham khảo

- [Backstage – TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/) — Basic và Recommended deployment, lý do dùng shared storage và phân quyền reader/publisher.
- [Backstage – TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/) — builder, publisher, bucket, credentials và root path.
- [Backstage – Configuring CI/CD to Generate and Publish TechDocs](https://backstage.io/docs/features/techdocs/configuring-ci-cd/) — pipeline prepare, generate và publish.
- [Backstage – Using Cloud Storage for TechDocs](https://backstage.io/docs/features/techdocs/using-cloud-storage/) — cấu hình GCS, AWS S3 và Azure Blob Storage.
- [Backstage – TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/) — lệnh generate, publish, entity path và skip-if-unchanged.
- [Backstage – TechDocs Concepts](https://backstage.io/docs/features/techdocs/concepts/) — Preparer, Generator, Publisher và Build Strategy.
- [Backstage – TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/) — chuyển từ Basic sang Recommended và cấu hình techdocs-ref.
- [Backstage – TechDocs Troubleshooting](https://backstage.io/docs/features/techdocs/troubleshooting/) — lỗi source, archive, MkDocs và preview.

Ví dụ trong bài minh họa cấu hình external builder với MkDocs và các object storage phổ biến. Tên tùy chọn, credential provider, CLI flags và quyền IAM có thể thay đổi theo phiên bản Backstage hoặc cloud provider; hãy đối chiếu tài liệu đúng release và chính sách bảo mật của môi trường trước khi triển khai.
