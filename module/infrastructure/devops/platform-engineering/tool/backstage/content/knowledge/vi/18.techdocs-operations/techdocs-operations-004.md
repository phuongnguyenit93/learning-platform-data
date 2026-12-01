# Xuất bản tài liệu theo định danh entity nhất quán

> **Chương: Vận hành TechDocs.** Trong **DEVOPS_BACKSTAGE**, tài liệu kỹ thuật phải xuất hiện đúng trên trang Catalog của service, API hoặc resource tương ứng. TechDocs dùng bộ ba kind, namespace và name của entity để định vị site đã publish. Nếu Catalog descriptor, CI variables và đường dẫn lưu trữ dùng các giá trị khác nhau, pipeline có thể build thành công nhưng người dùng vẫn thấy trang TechDocs trống hoặc mở nhầm tài liệu. Bài này trình bày cách duy trì một định danh thống nhất từ Catalog đến source repository, CI/CD và publisher storage.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích entity identity của Backstage và phân biệt nó với title, owner hoặc repository URL.
2. Khai báo annotation backstage.io/techdocs-ref đúng với vị trí source tài liệu.
3. Chuẩn bị catalog-info.yaml, mkdocs.yml và thư mục Markdown cho một TechDocs site.
4. Phân biệt Basic deployment và Recommended deployment của TechDocs.
5. Cấu hình TechDocs backend đọc tài liệu đã được CI build và publish.
6. Dùng techdocs-cli generate và techdocs-cli publish với entity triplet chính xác.
7. Thiết kế pipeline cho repository đơn và monorepo có nhiều entity.
8. Hiểu quy tắc phân biệt hoa thường của --entity và chuẩn hóa đường dẫn storage.
9. Xử lý rename entity, thay đổi namespace và di chuyển documentation source.
10. Kiểm chứng nội dung được publish đúng entity và xử lý lỗi phổ biến.

## 2. Định danh entity là khóa của TechDocs site

TechDocs gắn một site với entity trong Software Catalog. Entity identity được xác định bởi ba trường:

- kind: loại entity, ví dụ Component, API, Resource.
- metadata.namespace: namespace chứa entity; nếu không khai báo thì mặc định là default.
- metadata.name: tên kỹ thuật duy nhất trong namespace và kind.

Ví dụ descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  namespace: default
  name: payments-service
  title: Payments Service
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Entity reference trong Catalog thường được viết theo dạng:

```text
component:default/payments-service
```

Trong khi techdocs-cli publish --entity nhận entity triplet theo thứ tự khác:

```text
default/Component/payments-service
```

Hai cách viết biểu diễn cùng một entity:

| Trường | Giá trị trong descriptor | Entity reference | CLI --entity |
|---|---|---|---|
| Kind | Component | component | Component |
| Namespace | default | default | default |
| Name | payments-service | payments-service | payments-service |

Không lấy metadata.title, spec.owner, tên repository hoặc site_name để thay thế entity identity. title chỉ là tên trình bày; owner có thể đổi; repository có thể được chuyển; còn triplet phải khớp entity đang được Catalog quản lý.

### 2.1 Một entity có một đường dẫn TechDocs riêng

Publisher lưu site theo cấu trúc entity triplet:

```text
<namespace>/<kind>/<name>/<generated-site-files>
```

Ví dụ site của Payments Service có thể được lưu dưới prefix:

```text
default/component/payments-service/
```

Các entity khác nhau có prefix riêng:

| Entity | Storage prefix theo chuẩn hiện đại |
|---|---|
| component:default/payments-service | default/component/payments-service/ |
| component:default/orders-service | default/component/orders-service/ |
| api:default/payments-api | default/api/payments-api/ |
| component:platform/payments-service | platform/component/payments-service/ |

Như vậy, hai entity có cùng metadata.name nhưng khác namespace hoặc kind vẫn có site riêng. Ngược lại, nếu hai pipeline publish cùng triplet, chúng đang ghi vào cùng một site và có thể ghi đè nội dung của nhau.

### 2.2 Namespace mặc định cần được xử lý nhất quán

Nếu descriptor không khai báo metadata.namespace, Catalog dùng namespace default. CI phải dùng default trong --entity, không để biến namespace rỗng tạo thành path sai.

Nên khai báo namespace tường minh trong descriptor và dùng cùng giá trị trong pipeline để người đọc dễ đối chiếu. Nếu tổ chức có nhiều namespace, không được giả định mọi entity đều thuộc default.

## 3. Liên kết entity với tài liệu nguồn bằng techdocs-ref

Annotation backstage.io/techdocs-ref chỉ ra vị trí source mà TechDocs dùng để chuẩn bị tài liệu. Đây là mối liên kết từ entity Catalog đến mkdocs.yml và thư mục Markdown.

Phân biệt hai giá trị thường bị nhầm:

| Giá trị | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| `backstage.io/techdocs-ref` | Lấy source tài liệu từ đâu? | `dir:.` hoặc `url:https://github.com/acme/docs/tree/main/` |
| CLI `--entity` | Site này thuộc entity Catalog nào? | `default/Component/payments-service` |
| `site_name` trong MkDocs | Site hiển thị tiêu đề gì? | `Payments Service` |

Thay đổi source URL không tự đổi entity identity. Thay đổi `--entity` sẽ publish site vào storage prefix của entity khác.

### 3.1 Source cùng repository với entity

Đây là cấu hình được khuyến nghị trong hầu hết trường hợp:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
```

dir:. có nghĩa source documentation nằm cùng vị trí với file catalog-info.yaml; mkdocs.yml là file sibling và các thư mục source nằm bên dưới directory đó.

Cấu trúc repository:

```text
payments-service/
├── catalog-info.yaml
├── mkdocs.yml
├── src/
├── deploy/
└── docs/
    ├── index.md
    ├── architecture.md
    └── operations/
        └── runbook.md
```

Giữ docs gần code giúp thay đổi API, kiến trúc và vận hành được review cùng pull request của service.

### 3.2 Source nằm trong thư mục con

Nếu muốn giữ root repository gọn hơn, có thể đặt mkdocs.yml và docs trong thư mục con:

```text
payments-service/
├── catalog-info.yaml
└── documentation/
    ├── mkdocs.yml
    └── docs/
        ├── index.md
        └── runbook.md
```

Annotation:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:./documentation
```

Thư mục được chỉ định phải chứa mkdocs.yml; cấu hình docs_dir trong MkDocs xác định vị trí nội dung Markdown tương ứng.

### 3.3 Source ở repository khác

Một số tổ chức lưu docs ở repository riêng. Khi đó dùng URL reader reference với prefix url:.

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: url:https://github.com/acme/platform-docs/tree/main/payments/
```

URL chính xác phụ thuộc source provider. Ví dụ:

- GitHub: URL repository/tree/branch.
- GitLab: URL project hoặc branch.
- Bitbucket: URL project/repository/source/branch.
- Azure DevOps: URL organization/project/repository.

Khi URL trỏ vào subdirectory, thêm dấu / ở cuối đường dẫn để relative path resolution hoạt động ổn định. Đảm bảo mkdocs.yml và thư mục docs tồn tại tại vị trí đó.

URL reader tải archive từ source hosting provider thay vì clone toàn bộ Git history, nên thường giảm lượng dữ liệu phải tải.

### 3.4 techdocs-ref khi dùng external builder

Ngay cả khi techdocs.builder được đặt thành external, entity descriptor vẫn cần annotation backstage.io/techdocs-ref để Backstage nhận biết entity đã bật TechDocs.

Trong mô hình external build, CI là nơi sử dụng source repository để generate và publish site. TechDocs backend chỉ đọc site đã publish từ storage; annotation không còn là chỉ dẫn để backend tự tải source và build theo request.

### 3.5 Dùng techdocs-entity để trỏ sang entity tài liệu riêng

Nếu một Component dùng chung tài liệu được quản lý bởi một documentation entity riêng, có thể dùng annotation backstage.io/techdocs-entity để điều hướng trang TechDocs của Component tới entity chứa tài liệu.

Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
  annotations:
    backstage.io/techdocs-entity: component:default/payments-platform-docs
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Entity tài liệu đích phải tồn tại trong Catalog và có site được publish theo triplet riêng của nó. Dùng cách này có chủ đích khi nhiều entity thực sự chia sẻ một bộ docs; nếu mỗi service có tài liệu riêng, hãy publish trực tiếp theo identity của service.

## 4. Chuẩn bị MkDocs project

TechDocs dùng documentation engine để biến Markdown thành site tĩnh. MkDocs là engine mặc định; các engine khác cần được cài và cấu hình theo phiên bản Backstage.

### 4.1 mkdocs.yml

Ví dụ cấu hình tối thiểu:

```yaml
site_name: Payments Service
site_description: Tài liệu kiến trúc và vận hành Payments Service

nav:
  - Tổng quan: index.md
  - Kiến trúc: architecture.md
  - Vận hành:
      - Runbook: operations/runbook.md

plugins:
  - techdocs-core
```

techdocs-core là plugin tích hợp các tính năng và extension Markdown mà TechDocs hỗ trợ. Trong cấu hình mặc định, TechDocs có thể tự bổ sung plugin này nếu thiếu; việc tự động bổ sung có thể được tắt trong backend config.

### 4.2 Nội dung Markdown

Tối thiểu phải có trang đầu vào docs/index.md:

```markdown
# Payments Service

Payments Service xử lý giao dịch thanh toán và tích hợp với
các hệ thống đối tác.

## Tài liệu

- [Kiến trúc](architecture.md)
- [Runbook](operations/runbook.md)
```

Nếu thêm trang mới, cập nhật nav trong mkdocs.yml để chúng xuất hiện trong điều hướng.

### 4.3 Kiểm tra source tree

- Đảm bảo mkdocs.yml nằm trong directory được techdocs-ref trỏ tới.
- Đảm bảo docs_dir trỏ tới đúng thư mục Markdown.
- Đảm bảo có index.md.
- Kiểm tra mọi liên kết tương đối trong nav.
- Symbolic link trong source tree phải resolve bên trong source tree; TechDocs từ chối build nếu link thoát khỏi tree.
- Không đưa token, password, private key, connection string hoặc secret vào docs.

## 5. Chọn cách build và publish

TechDocs hỗ trợ hai mô hình triển khai chính.

### 5.1 Basic deployment

Trong mô hình Basic:

- techdocs.builder: local: TechDocs backend tải source, generate site, publish vào storage và trả nội dung.
- techdocs.generator.runIn: docker: generator chạy trong techdocs-container.
- techdocs.publisher.type: local: file generated được lưu trên filesystem của Backstage backend.

Cấu hình phát triển cơ bản:

```yaml
techdocs:
  builder: local
  generator:
    runIn: docker
  publisher:
    type: local
```

Cách này thuận tiện khi bắt đầu hoặc thử nghiệm một Backstage instance. Với production, build trong mỗi request của người đọc có thể làm tăng tải backend và thời gian chờ.

### 5.2 Recommended deployment

Trong mô hình Recommended:

1. CI/CD của repository checkout source.
2. CI chạy techdocs-cli generate.
3. CI publish static site lên object storage.
4. Backstage TechDocs backend đọc file từ storage và phục vụ TechDocs Reader.

Cấu hình backend chuyển sang external builder:

```yaml
techdocs:
  builder: external
  publisher:
    type: awsS3
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET}
      region: ${AWS_REGION}
```

Publisher hỗ trợ các lựa chọn như local filesystem, Google Cloud Storage, AWS S3 và Azure Blob Storage. Cấu hình chi tiết phụ thuộc provider và phiên bản plugin.

Với builder external, backend không tự generate và publish site khi người dùng mở trang. CI/CD phải chịu trách nhiệm publish đầy đủ site trước khi entity được xem là sẵn sàng.

### 5.3 Phân biệt builder, generator và publisher

| Thành phần | Trách nhiệm | Ví dụ |
|---|---|---|
| Builder | Quyết định nơi diễn ra build | local, external |
| Generator | Chạy documentation engine | Docker, local MkDocs |
| Publisher | Lưu site đã generate | local, googleGcs, awsS3, azureBlobStorage |

Không nhầm generator.runIn: local với builder: external. runIn chỉ chọn môi trường chạy engine khi có build; builder quyết định backend có tự build hay chỉ đọc site đã publish.

## 6. Publish bằng TechDocs CLI

TechDocs CLI cung cấp hai bước chính: generate và publish.

### 6.1 Generate

Tại source directory có mkdocs.yml và thư mục docs:

```bash
npx @techdocs/cli generate \
  --no-docker \
  --source-dir . \
  --output-dir ./site
```

- --source-dir: nơi chứa MkDocs project.
- --output-dir: nơi lưu site tĩnh đã generate.
- --no-docker: chạy engine và dependencies trong môi trường CI hiện tại thay vì Docker.

Nếu CI sử dụng Docker, có thể bỏ --no-docker và đảm bảo runner có quyền chạy Docker. Chọn một cách nhất quán với môi trường build đã kiểm thử.

### 6.2 Publish

Ví dụ publish lên AWS S3:

```bash
npx @techdocs/cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET" \
  --entity "$ENTITY_NAMESPACE/$ENTITY_KIND/$ENTITY_NAME" \
  --directory ./site \
  --skip-if-unchanged
```

Ví dụ publish lên GCS:

```bash
npx @techdocs/cli publish \
  --publisher-type googleGcs \
  --storage-name "$TECHDOCS_GCS_BUCKET" \
  --entity "$ENTITY_NAMESPACE/$ENTITY_KIND/$ENTITY_NAME" \
  --directory ./site \
  --skip-if-unchanged
```

--entity là tham số bắt buộc và phải biểu diễn đúng entity sở hữu site. Thứ tự là namespace/kind/name. Nếu namespace không có trong descriptor, dùng default.

--skip-if-unchanged so sánh etag trong techdocs_metadata.json với bản đã publish; nếu nội dung không đổi, CLI bỏ qua upload. Mặc định generate tính content hash của generated site. Có thể truyền --etag nếu tổ chức muốn dùng một định danh đầu vào cụ thể, chẳng hạn commit SHA.

### 6.3 Đồng bộ các biến với Catalog descriptor

Ví dụ workflow cho Payments Service:

```yaml
env:
  ENTITY_NAMESPACE: default
  ENTITY_KIND: Component
  ENTITY_NAME: payments-service
```

Các giá trị này phải xuất phát từ cùng một nguồn dữ liệu với catalog-info.yaml:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  namespace: default
  name: payments-service
```

Trong Software Template, Scaffolder có thể render tên entity vào workflow file từ parameter đã dùng để sinh metadata.name. Không hardcode tên entity riêng trong CI nếu template cho phép người dùng nhập tên service.

Nên kiểm tra trước khi publish:

1. Parse descriptor để lấy kind, namespace và name.
2. Áp dụng namespace default nếu field không tồn tại.
3. So sánh với các biến CI.
4. Dừng pipeline nếu một trong ba giá trị không khớp.
5. Chỉ publish sau khi identity validation thành công.

## 7. Pipeline cho một repository

Một repository thường sở hữu một entity và một TechDocs site. Workflow có thể trigger khi docs/**, mkdocs.yml hoặc catalog-info.yaml thay đổi.

Ví dụ GitHub Actions:

```yaml
name: Publish TechDocs

on:
  push:
    branches: [main]
    paths:
      - "docs/**"
      - "mkdocs.yml"
      - "catalog-info.yaml"
  workflow_dispatch:

permissions:
  contents: read
  id-token: write

jobs:
  publish:
    runs-on: ubuntu-latest
    env:
      TECHDOCS_S3_BUCKET: ${{ vars.TECHDOCS_S3_BUCKET }}
      TECHDOCS_CLI_VERSION: ${{ vars.TECHDOCS_CLI_VERSION }}
      ENTITY_NAMESPACE: default
      ENTITY_KIND: Component
      ENTITY_NAME: payments-service
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.AWS_ROLE_ARN }}
          aws-region: ${{ vars.AWS_REGION }}

      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: "22"

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install TechDocs CLI
        run: npm install --global "@techdocs/cli@$TECHDOCS_CLI_VERSION"

      - name: Install MkDocs dependencies
        run: python -m pip install "mkdocs-techdocs-core==1.*"

      - name: Generate
        run: techdocs-cli generate --no-docker --source-dir . --output-dir ./site

      - name: Publish
        run: >
          techdocs-cli publish
          --publisher-type awsS3
          --storage-name "$TECHDOCS_S3_BUCKET"
          --entity "$ENTITY_NAMESPACE/$ENTITY_KIND/$ENTITY_NAME"
          --directory ./site
          --skip-if-unchanged
```

Đây là ví dụ cấu trúc pipeline; chọn phiên bản Node, Python, TechDocs CLI và MkDocs plugin tương thích với Backstage app và lockfile của tổ chức. Trong production, pin phiên bản thay vì để runner cài một bản mới bất kỳ.

Các giá trị TECHDOCS_S3_BUCKET, TECHDOCS_CLI_VERSION, AWS_ROLE_ARN và AWS_REGION được cấu hình trong CI variables. Ví dụ dùng OIDC để nhận AWS role ngắn hạn; cần cấu hình trust policy của role cho đúng repository/branch và chỉ cấp quyền write vào bucket/prefix cần publish. Không commit credentials dài hạn vào workflow.

## 8. Publish nhiều entity trong monorepo

Một monorepo có thể chứa nhiều entity, mỗi entity có catalog-info.yaml và documentation source riêng.

Ví dụ:

```text
platform-monorepo/
├── payments/
│   ├── catalog-info.yaml
│   ├── mkdocs.yml
│   └── docs/
│       └── index.md
├── orders/
│   ├── catalog-info.yaml
│   ├── mkdocs.yml
│   └── docs/
│       └── index.md
└── shared/
    └── diagrams/
```

Mỗi entity cần:

- Một entity triplet duy nhất trong Catalog.
- Một source directory chứa MkDocs project.
- Một lần generate với --source-dir riêng.
- Một lần publish với --entity riêng.

Ví dụ:

```bash
npx @techdocs/cli generate \
  --no-docker \
  --source-dir ./payments \
  --output-dir ./site/payments

npx @techdocs/cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET" \
  --entity "default/Component/payments-service" \
  --directory ./site/payments

npx @techdocs/cli generate \
  --no-docker \
  --source-dir ./orders \
  --output-dir ./site/orders

npx @techdocs/cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET" \
  --entity "default/Component/orders-service" \
  --directory ./site/orders
```

Không publish site của Payments Service dưới entity triplet của Orders Service. Cũng không dùng chung một output directory rồi publish lần lượt với hai entity nếu chưa tách riêng output của mỗi lần generate.

### 8.1 Một entity không nên có nhiều pipeline ghi đồng thời

Nếu cùng một entity có nhiều workflow cùng publish vào một triplet, workflow hoàn tất sau cùng có thể ghi đè site đã được workflow khác upload.

Để tránh race:

- Chỉ định một pipeline làm publisher chính cho mỗi entity.
- Dùng concurrency group theo entity triplet.
- Nếu docs được tổng hợp từ nhiều nguồn, hợp nhất chúng thành một MkDocs site trước khi publish.
- Ghi nhận commit SHA và pipeline run trong build metadata để truy vết bản đang phục vụ.

### 8.2 Shared documentation

Nếu nhiều service cần một bộ hướng dẫn chung, cân nhắc tạo documentation entity riêng, publish một site theo identity của entity đó và tham chiếu tới entity này từ các trang liên quan. Chỉ dùng redirect annotation khi đó thực sự là một site dùng chung; không sao chép cùng site vào nhiều entity triplet nếu không có lý do vận hành.

## 9. Quy tắc chữ hoa/thường và đường dẫn storage

Đây là điểm thường gây lỗi khi pipeline build thành công nhưng TechDocs Reader không tìm thấy site.

### 9.1 --entity phải khớp descriptor

Tham số CLI nhận entity triplet theo thứ tự namespace/kind/name và phân biệt hoa thường. Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  namespace: default
  name: PaymentsService
```

Triplet truyền vào CLI theo giá trị descriptor:

```bash
--entity "default/Component/PaymentsService"
```

Không tự đổi Component thành component hoặc đổi PaymentsService thành payments-service ở biến CI rồi nghĩ đó là cùng giá trị input. Hãy lấy đúng giá trị entity để tránh nhầm lẫn giữa bước validation và bước publish.

### 9.2 Storage path của phiên bản hiện đại

TechDocs từ phiên bản 0.11.0 đã hỗ trợ truy cập URL không phân biệt hoa thường, phù hợp với cách Catalog xử lý entity ref. TechDocs CLI hiện đại mặc định publish theo triplet chữ thường để tạo đường dẫn ổn định.

Tùy chọn CLI --legacyUseCaseSensitiveTripletPaths khiến CLI publish theo prefix giữ nguyên chữ hoa/thường. Chỉ dùng nó khi backend cũng được cấu hình `techdocs.legacyUseCaseSensitiveTripletPaths: true` để đọc storage theo cách legacy đó. Không bật tùy chọn này cho hệ thống hiện đại nếu không có yêu cầu tương thích cụ thể.

Ví dụ cấu hình legacy trong app-config.yaml:

```yaml
techdocs:
  legacyUseCaseSensitiveTripletPaths: true
```

Giá trị mặc định là false. Khi đã migrate storage sang prefix chữ thường, bỏ chế độ legacy ở cả CLI và backend.

### 9.3 Nâng cấp từ storage legacy

Các hệ thống nâng cấp từ TechDocs cũ có thể đã lưu site theo prefix có chữ hoa/thường. CLI có lệnh migrate để copy nội dung sang triplet chữ thường:

```bash
techdocs-cli migrate \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET" \
  --verbose
```

Sau khi xác minh site mới đọc được và Backstage đã chạy phiên bản tương thích, có thể dọn bản cũ bằng tùy chọn --removeOriginal. Đây là thao tác xóa dữ liệu cũ; cần backup, kiểm tra bucket và xác minh kết quả migration trước khi chạy.

Không dùng migration command như một phần của pipeline publish thường ngày. Với hệ thống đã dùng chuẩn path hiện đại, tiếp tục generate và publish.

## 10. Đổi tên entity hoặc chuyển namespace

kind, namespace và name tạo thành identity của entity. Khi một trong ba trường thay đổi, entity identity thay đổi và TechDocs storage prefix cũng thay đổi.

Ví dụ rename:

```text
Trước: component:default/payments-service
Sau:   component:default/payment-api
```

Kế hoạch chuyển đổi:

1. Xác nhận entity mới trong Catalog và descriptor mới.
2. Cập nhật CI variables hoặc bước parse descriptor.
3. Build lại docs và publish theo triplet mới.
4. Mở TechDocs từ entity mới và xác minh toàn bộ assets, navigation, images.
5. Cập nhật links, references và tài liệu nội bộ trỏ tới entity cũ.
6. Chỉ xóa prefix cũ sau khi đã xác minh không còn consumer hoặc liên kết cần giữ.

Không đổi metadata.title chỉ để di chuyển storage path. Title không phải identity. Nếu chỉ đổi title, site vẫn thuộc cùng entity triplet.

## 11. Kiểm chứng một lần publish thành công

Một lần upload thành công chưa đủ để khẳng định đúng entity đang hiển thị đúng tài liệu. Nên kiểm tra theo chuỗi:

1. **Catalog descriptor:** kind, namespace, name và backstage.io/techdocs-ref hợp lệ.
2. **Source:** mkdocs.yml, docs/index.md, navigation và các asset tồn tại.
3. **Generate:** techdocs-cli generate hoàn tất và có site output cùng techdocs_metadata.json.
4. **Publish:** CLI dùng đúng bucket, publisher type, entity triplet và output directory.
5. **Storage:** object prefix tương ứng triplet có index.html, assets và metadata.
6. **Backstage:** mở đúng entity page, chọn TechDocs và xác minh nội dung.
7. **Freshness:** so sánh commit/etag với pipeline run gần nhất.
8. **Isolation:** mở một entity khác và xác minh site của entity đó không bị thay thế.

Dùng preview CLI trước khi publish:

```bash
npx @techdocs/cli serve
```

Lệnh này chạy preview trong môi trường giống Backstage để kiểm tra navigation, theme và các asset trước khi upload.

## 12. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Entity không có tab TechDocs | Thiếu annotation backstage.io/techdocs-ref hoặc backstage.io/techdocs-entity | Kiểm tra entity descriptor và Catalog refresh |
| Generate không tìm thấy MkDocs config | --source-dir không chứa mkdocs.yml | Trỏ đúng directory source |
| Build thành công nhưng Reader báo không tìm thấy site | --entity không đúng namespace/kind/name | Đối chiếu triplet với descriptor |
| Site xuất hiện dưới entity khác | CI variables bị hardcode hoặc lấy sai parameter | Parse/validate identity trước publish |
| Namespace path thành rỗng | Descriptor không có namespace nhưng CI không dùng default | Áp dụng namespace mặc định |
| URL cũ chỉ hoạt động khi đúng casing | Storage được tạo bằng path legacy | Kiểm tra TechDocs version và kế hoạch migrate |
| Site không cập nhật sau merge | Pipeline không trigger hoặc publish nhầm branch | Kiểm tra branch/path filters và artifact |
| Publish thành công nhưng docs cũ | Builder đang external nhưng CI chưa upload bản mới | Kiểm tra pipeline và bucket object timestamp/etag |
| Hai entity thấy cùng nội dung | Hai pipeline dùng chung --entity hoặc cùng prefix | Tách entity triplet và output directory |
| Monorepo chỉ publish một service | Workflow chỉ generate root hoặc không có matrix | Chạy generate/publish riêng cho từng entity |
| Link ảnh bị hỏng | Relative path hoặc docs_dir sai | Kiểm tra đường dẫn trong MkDocs source |
| Navigation không có trang mới | Chưa cập nhật nav | Bổ sung mục vào mkdocs.yml |
| Build bị từ chối do symbolic link | Symlink trỏ ra ngoài source tree | Đưa target vào source tree hoặc thay link |
| CI không có quyền ghi bucket | Credential/role thiếu quyền hoặc sai bucket | Kiểm tra identity và write permission tối thiểu |
| CLI và backend tạo path khác nhau | Legacy triplet option/config không khớp | Đồng bộ publisher/backend và bỏ legacy mode khi đã migrate |

## 13. Bài thực hành: publish TechDocs cho Payments Service

### Bối cảnh

DEVOPS_BACKSTAGE có Component payments-service, namespace default, kind Component. Source code và docs cùng nằm trong repository. CI cần publish tài liệu lên S3 để Backstage phục vụ theo Recommended deployment.

### Phần A — Chuẩn hóa entity descriptor

Tạo catalog-info.yaml:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  namespace: default
  name: payments-service
  title: Payments Service
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

### Phần B — Tạo documentation source

Tạo mkdocs.yml:

```yaml
site_name: Payments Service
nav:
  - Tổng quan: index.md
  - Kiến trúc: architecture.md
plugins:
  - techdocs-core
```

Tạo thư mục docs/ gồm index.md và architecture.md.

### Phần C — Cấu hình Backstage backend

Cấu hình TechDocs dùng external builder và cùng publisher bucket:

```yaml
techdocs:
  builder: external
  publisher:
    type: awsS3
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET}
      region: ${AWS_REGION}
```

Đảm bảo backend có quyền đọc object storage và CI có quyền ghi đúng bucket/prefix.

### Phần D — Publish từ CI

1. Checkout repository tại branch phát hành.
2. Cài phiên bản TechDocs CLI tương thích với Backstage app.
3. Cài mkdocs-techdocs-core và dependency cần thiết.
4. Generate site từ source directory.
5. Publish với --entity default/Component/payments-service.
6. Xác minh prefix default/component/payments-service/ trong storage.
7. Mở Component trong Backstage và kiểm tra trang TechDocs.

### Phần E — Kiểm thử định danh

| Thay đổi | Kết quả mong đợi |
|---|---|
| Đổi metadata.title | Site vẫn gắn với cùng entity triplet |
| Đổi metadata.name | CI publish theo triplet mới |
| Đổi namespace | Storage prefix đổi theo namespace |
| Bỏ namespace | Pipeline dùng default |
| Đổi ENTITY_KIND thành API | Publish vào prefix API; phải khớp entity kind thực |
| Hai pipeline publish cùng triplet | Pipeline phải được serialize hoặc hợp nhất |
| Hai entity trong monorepo | Mỗi entity có source/output/prefix riêng |

### Tiêu chí hoàn thành

- Entity identity được lấy từ kind, namespace, name.
- Annotation techdocs-ref trỏ tới đúng source directory hoặc repository URL.
- mkdocs.yml và docs/index.md build thành công.
- CI generate và publish đúng entity triplet.
- Backend dùng đúng publisher và builder mode.
- Storage prefix khớp entity đang mở trong Catalog.
- Pipeline xử lý namespace mặc định và casing nhất quán.
- Không có hai publisher cạnh tranh ghi cùng một entity site.
- Đã kiểm chứng trang TechDocs và assets sau publish.

### Câu hỏi tự kiểm tra

1. Vì sao metadata.title không được dùng làm khóa TechDocs?
2. Entity reference component:default/payments-service khác CLI triplet như thế nào?
3. Khi nào dùng dir:., dir:./sub-folder và url:?
4. Vì sao vẫn cần techdocs-ref khi techdocs.builder là external?
5. Basic và Recommended deployment khác nhau ở đâu?
6. Vì sao monorepo cần output directory riêng cho từng entity?
7. --skip-if-unchanged dựa trên thông tin nào?
8. Vì sao --entity phải khớp chính xác descriptor?
9. Storage path lowercase liên quan gì tới legacy case-sensitive triplet?
10. Khi rename entity, cần chuyển site TechDocs như thế nào?

## 14. Tài liệu tham khảo

- [Backstage — TechDocs Overview](https://backstage.io/docs/features/techdocs/)
- [Backstage — Creating and Publishing Documentation](https://backstage.io/docs/features/techdocs/creating-and-publishing/)
- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage — Configuring CI/CD to generate and publish TechDocs sites](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [Backstage — TechDocs How-To Guides](https://backstage.io/docs/next/features/techdocs/how-to-guides/)
- [Backstage — TechDocs FAQ](https://backstage.io/docs/next/features/techdocs/faqs/)
- [MkDocs — Configuration](https://www.mkdocs.org/user-guide/configuration/)

> **Lưu ý phiên bản:** Tên cấu hình publisher, engine, CLI flags và hành vi lưu trữ phụ thuộc phiên bản TechDocs đang triển khai. Ví dụ dùng MkDocs và AWS S3 để minh họa; có thể thay bằng GCS hoặc Azure Blob Storage. Hãy kiểm tra techdocs-cli --help và cấu hình publisher tương ứng trong Backstage app trước khi đưa pipeline vào production. Bài này tập trung vào định danh entity và xuất bản; chưa thực hiện vòng Content QA chuyên môn.

