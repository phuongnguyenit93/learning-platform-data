# Vai trò của tài liệu như mã nguồn trong Backstage

## 1. Docs-as-code là gì?

**Docs-as-code** (tài liệu được quản lý như mã nguồn) là cách viết và duy trì tài liệu kỹ thuật ngay trong repository của phần mềm. Nội dung thường được viết bằng Markdown, lưu cùng source code, thay đổi qua Git, review bằng pull request và phát hành qua pipeline tự động.

Thay vì để tài liệu nằm rời rạc trong một wiki không gắn với vòng đời service, docs-as-code đưa tài liệu vào cùng quy trình phát triển: người thay đổi API cập nhật tài liệu API; nhóm thay đổi cách triển khai cập nhật runbook; template tạo service mới sinh sẵn cấu trúc tài liệu; CI kiểm tra và xuất bản tài liệu sau khi thay đổi được merge.

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành một developer portal tự phục vụ. Docs-as-code cung cấp quy trình quản lý nội dung; **TechDocs** biến Markdown thành site tài liệu có thể đọc từ trang entity của Catalog. Nhờ vậy, developer tìm được tài liệu đúng service và biết nhóm nào chịu trách nhiệm duy trì nó.

## 2. Vì sao tài liệu nên sống cùng mã nguồn?

Tài liệu kỹ thuật thường lỗi thời khi được cập nhật trong một hệ thống tách rời code. Docs-as-code giảm khoảng cách đó bằng cách đặt thay đổi nội dung vào cùng một pull request với thay đổi kỹ thuật.

| Vấn đề khi tài liệu tách rời | Docs-as-code giải quyết như thế nào |
| --- | --- |
| API thay đổi nhưng tài liệu không đổi | Pull request có thể cập nhật API contract và hướng dẫn sử dụng cùng lúc |
| Không rõ ai chịu trách nhiệm | Repository có CODEOWNERS, review rules và Catalog owner |
| Khó biết lịch sử thay đổi | Git lưu commit, diff, review và người phê duyệt |
| Không có kiểm tra trước khi publish | CI có thể lint Markdown, kiểm tra link và build site |
| Tài liệu không gắn với service | TechDocs liên kết site với Catalog entity qua annotation |
| Mỗi service trình bày tài liệu một kiểu | Software Templates tạo sẵn cấu trúc và quy ước chung |
| Người dùng phải tìm trong nhiều wiki | Trang entity của Backstage hiển thị tài liệu ngay cạnh metadata và ownership |

Docs-as-code không có nghĩa mọi tài liệu trong tổ chức đều phải đặt cạnh source code. Tài liệu onboarding chung, kiến trúc cấp doanh nghiệp hoặc chính sách dùng chung có thể thuộc một repository riêng. Điều quan trọng là vẫn có source of truth, owner, review process và liên kết tới đối tượng mà tài liệu mô tả.

## 3. TechDocs là gì và vai trò trong Backstage

TechDocs là giải pháp docs-as-code tích hợp trong Backstage. Kỹ sư viết nội dung bằng Markdown và cấu hình MkDocs; TechDocs tạo static documentation site để người dùng đọc ngay trong Backstage.

TechDocs cung cấp các khả năng chính:

- Tìm và đọc tài liệu kỹ thuật từ trang entity trong Software Catalog.
- Tạo site tài liệu cho Component hoặc một entity tài liệu độc lập.
- Dùng MkDocs và plugin `techdocs-core` để tạo navigation, search và giao diện đọc.
- Tạo site trong backend hoặc trong CI/CD tùy kiến trúc build.
- Lưu static output trên filesystem hoặc cloud object storage được hỗ trợ.
- Mở rộng trải nghiệm bằng TechDocs Addons và các extension phù hợp.

TechDocs không phải nơi chỉnh sửa Markdown trực tiếp. Người viết sửa source trong repository, review qua Git và chạy build/publish; Backstage hiển thị kết quả đã được tạo. Cách này giúp tài liệu có lịch sử và quy trình kiểm soát tương tự source code.

## 4. Các thành phần của một bộ tài liệu TechDocs

Một cấu trúc cơ bản trong repository của Component:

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

| Thành phần | Vai trò |
| --- | --- |
| `catalog-info.yaml` | Định nghĩa entity và annotation trỏ tới nguồn TechDocs |
| `mkdocs.yml` | Khai báo tên site, mô tả, navigation, theme và plugin được sử dụng |
| `docs/` | Chứa Markdown và tài nguyên hình ảnh/tệp của tài liệu |
| `docs/index.md` | Trang vào mặc định của documentation site |
| `techdocs-core` | Plugin MkDocs bổ sung các khả năng tích hợp với TechDocs |

Tên thư mục `docs` là quy ước phổ biến, không bắt buộc. Có thể đổi `docs_dir` trong cấu hình MkDocs, nhưng cần bảo đảm các đường dẫn trong `nav` và annotation source phù hợp.

## 5. Kết nối Catalog entity với tài liệu bằng annotation

TechDocs cần biết source documentation nằm ở đâu. Entity descriptor dùng annotation `backstage.io/techdocs-ref` để chỉ định nguồn.

Ví dụ tài liệu nằm cạnh `catalog-info.yaml`:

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
  system: system:default/commerce-platform
```

`dir:.` có nghĩa TechDocs lấy nội dung từ thư mục chứa `catalog-info.yaml`. Vì thế `mkdocs.yml` và thư mục docs thường là sibling của file Catalog descriptor.

Nếu tài liệu ở thư mục con, có thể dùng ví dụ `dir:./documentation`. Nếu source được cung cấp qua URL, có thể dùng dạng `url:<URL>` theo loại reader/provider mà Backstage hỗ trợ. Cần bảo đảm backend có quyền đọc nguồn đó và URL trỏ tới đúng nội dung tài liệu.

Annotation này chỉ chỉ định vị trí source. Nó không tự tạo tài liệu, không đảm bảo build thành công và không cấp quyền đọc repository. Cần có `mkdocs.yml`, nội dung Markdown và quy trình build/publish hợp lệ.

## 6. Cấu hình MkDocs và navigation

`mkdocs.yml` khai báo cách MkDocs dựng site. Ví dụ tối thiểu:

```yaml
site_name: Payments API
site_description: Tài liệu phát triển và vận hành Payments API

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

Navigation quyết định thứ tự và cấu trúc mục lục trong site. Mỗi đường dẫn trong `nav` phải trỏ tới file nằm trong `docs_dir`. Nếu thêm file Markdown nhưng không cập nhật navigation, nội dung có thể không xuất hiện trong menu như mong muốn.

TechDocs hiện tự thêm `techdocs-core` vào cấu hình MkDocs nếu chưa có, trừ khi cấu hình backend tắt hành vi này. Dù vậy, khai báo rõ plugin trong repository giúp người đọc hiểu tài liệu cần môi trường build nào và làm cấu hình dễ kiểm soát hơn.

Không nên thêm plugin MkDocs tùy ý mà chưa xem xét an toàn. Plugin chạy trong quá trình build tài liệu và có thể thực thi code hoặc gọi network. TechDocs kiểm tra allowlist plugin/extension; chỉ mở rộng allowlist cho plugin đã được đánh giá.

## 7. Quy trình docs-as-code qua Git

Một thay đổi tài liệu nên đi qua quy trình gần giống thay đổi source code:

```mermaid
flowchart TD
    A[Developer sửa Markdown] --> B[Commit vào branch]
    B --> C[Pull request]
    C --> D[Review bởi owner / CODEOWNERS]
    D --> E[CI lint và build TechDocs]
    E --> F{Checks pass?}
    F -- Không --> B
    F -- Có --> G[Merge vào branch chính]
    G --> H[CI generate static site]
    H --> I[Publish vào storage]
    I --> J[TechDocs backend đọc site]
    J --> K[Hiển thị trong Backstage]
```

Các bước thường gồm:

1. Developer sửa Markdown, hình ảnh, navigation hoặc ví dụ code trong repository.
2. Mở pull request để review nội dung cùng thay đổi kỹ thuật liên quan.
3. CODEOWNERS hoặc nhóm owner kiểm tra tính chính xác và khả năng vận hành của hướng dẫn.
4. CI kiểm tra Markdown, link, cấu trúc MkDocs và build tài liệu.
5. Sau khi merge, pipeline tạo static site và publish lên storage.
6. TechDocs Reader lấy site từ `techdocs-backend` để hiển thị trong trang entity.

Điểm quan trọng là tài liệu có thể được review cùng code. Ví dụ, một pull request đổi endpoint API nên cập nhật API usage, authentication requirements và ví dụ request/response; reviewer có thể phát hiện tài liệu chưa theo kịp trước khi thay đổi được merge.

## 8. Build local và build external trong TechDocs

TechDocs có hai chiến lược builder chính:

| Cấu hình | Cách hoạt động | Khi phù hợp |
| --- | --- | --- |
| `builder: local` | `techdocs-backend` tạo tài liệu khi người dùng mở site, publish output rồi phục vụ nội dung | Local development, thử nghiệm hoặc cài đặt đơn giản |
| `builder: external` | Backstage chỉ đọc static site đã được tạo và publish bởi quy trình bên ngoài, thường là CI/CD | Production, nhiều repository hoặc môi trường cần build độc lập |

Cấu hình basic để bắt đầu:

```yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
  publisher:
    type: 'local'
```

Trong cấu hình này:

- Backend chịu trách nhiệm chuẩn bị source, chạy generator và publish output.
- `runIn: docker` chạy MkDocs trong TechDocs container.
- `publisher.type: local` lưu site trên filesystem của backend.

Đây là cách dễ thử nghiệm, nhưng build trong request đọc tài liệu có thể tăng tải và độ trễ cho Backstage backend. Với production, tài liệu Backstage khuyến nghị build trên CI/CD và để backend phục vụ nội dung đã publish.

## 9. Kiến trúc production được khuyến nghị

Trong kiến trúc production, mỗi repository có pipeline tạo tài liệu sau khi source được cập nhật. Static output được lưu trong cloud object storage; `techdocs-backend` đọc file từ storage và trả về cho TechDocs Reader.

```mermaid
flowchart LR
    GIT[Git repository<br/>docs + mkdocs.yml] --> CI[CI/CD pipeline]
    CI --> GEN[TechDocs CLI / MkDocs generator]
    GEN --> OUT[Static site<br/>HTML / CSS / images / metadata]
    OUT --> STORE[(S3 / GCS / Azure Blob)]
    UI[Backstage TechDocs Reader] --> BE[techdocs-backend]
    BE --> STORE
    BE --> UI
```

Cấu hình backend chuyển sang external builder:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
```

Ví dụ trên chỉ thể hiện chiến lược builder và loại publisher. Cần cấu hình bucket, region, authentication và storage options theo provider thực tế trong `app-config.yaml`; không dùng nguyên ví dụ rút gọn làm cấu hình production hoàn chỉnh.

Các lợi ích của cách build external:

- Build tài liệu không chiếm CPU/RAM của Backstage backend.
- CI có thể kiểm tra tài liệu trước khi publish.
- Có thể mở rộng worker build độc lập theo số repository.
- Static output được lưu trong storage bền vững, dùng chung giữa nhiều backend instance.
- Backstage tập trung vào việc đọc và phục vụ nội dung.

Đổi lại, cần vận hành pipeline, storage, quyền truy cập và quy trình dọn phiên bản tài liệu. Nếu storage ở xa backend, có thể cần cache để giảm latency.

## 10. Generator và documentation engine

TechDocs tách builder khỏi generator. Builder quyết định **ở đâu** tài liệu được tạo; generator quyết định **công cụ nào** chuyển source thành site.

Các tùy chọn generator phổ biến:

| Cấu hình | Ý nghĩa |
| --- | --- |
| `techdocs.generator.runIn: docker` | Chạy generator trong Docker container |
| `techdocs.generator.runIn: local` | Chạy generator từ môi trường cài đặt local |
| `techdocs.generator.dockerImage` | Chỉ định image generator tùy chỉnh khi chạy bằng Docker |
| `techdocs.generator.defaultEngine` | Chọn engine mặc định nếu entity không khai báo engine |

MkDocs là engine mặc định, tích hợp với `mkdocs-techdocs-core`. Tài liệu Backstage hiện cũng mô tả Zensical engine ở trạng thái experimental, được cài qua module riêng. Entity có thể chọn engine bằng annotation `backstage.io/techdocs-engine`; nếu không có, backend dùng `techdocs.generator.defaultEngine`, rồi fallback về MkDocs.

Ví dụ chọn engine ở entity:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
    backstage.io/techdocs-engine: mkdocs
```

Không chọn engine chỉ vì cấu hình có tên engine. Generator tương ứng phải được cài và đăng ký; nếu không, build sẽ thất bại. Khi dùng engine experimental, hãy kiểm tra mức độ hỗ trợ và tương thích trước khi áp dụng cho toàn tổ chức.

## 11. Publisher và lưu trữ static site

Publisher quyết định nơi lưu output đã generate và nơi TechDocs backend đọc lại. Các publisher phổ biến được hỗ trợ gồm:

| Publisher type | Nơi lưu |
| --- | --- |
| `local` | Filesystem của Backstage/TechDocs backend |
| `awsS3` | Amazon S3 bucket |
| `googleGcs` | Google Cloud Storage bucket |
| `azureBlobStorage` | Azure Blob Storage |

Với local publisher, output thường nằm trong thư mục static của TechDocs backend hoặc path do `techdocs.publisher.local.publishDirectory` chỉ định. Local storage phù hợp cho thử nghiệm hoặc một backend đơn giản; khi chạy nhiều instance, cần storage dùng chung hoặc publisher external phù hợp để các instance đọc cùng dữ liệu.

Với cloud storage, cần cấu hình bucket/container và credential. Ưu tiên workload identity/role hoặc credential ngắn hạn của nền tảng cloud khi có thể; tránh lưu access key dài hạn trong source repository. TechDocs backend nên có quyền đọc site, CI publisher có quyền ghi site, và không nên mở bucket public chỉ để Backstage hiển thị tài liệu.

## 12. CI/CD tạo và publish TechDocs

Trong kiến trúc external, pipeline thường thực hiện ba công việc: checkout source, generate site và publish output.

Ví dụ các lệnh tổng quát:

```bash
# Cài CLI và engine/plugin tương ứng trong CI image
npm install --global @techdocs/cli
pip install 'mkdocs-techdocs-core==1.*'

# Generate static site từ repository hiện tại
techdocs-cli generate --no-docker --source-dir . --output-dir ./site

# Publish output lên storage đã cấu hình
techdocs-cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --entity default/Component/payments-api \
  --directory ./site \
  --skip-if-unchanged
```

Đây là ví dụ cho S3; publisher type, storage name và credential environment variables phải khớp storage provider. Cần xem `techdocs-cli` reference của phiên bản đang dùng để xác nhận các option được hỗ trợ. `generate` tạo output static và content hash; `--skip-if-unchanged` giúp bỏ qua upload nếu nội dung không đổi.

Một workflow GitHub Actions có thể chạy khi tài liệu hoặc cấu hình MkDocs thay đổi:

```yaml
name: Publish TechDocs

on:
  push:
    branches: [main]
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
      - 'catalog-info.yaml'

jobs:
  publish:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@v4

      - name: Install TechDocs tools
        run: |
          npm install --global @techdocs/cli
          pip install 'mkdocs-techdocs-core==1.*'

      - name: Generate documentation
        run: techdocs-cli generate --no-docker --source-dir . --output-dir ./site

      - name: Authenticate to cloud storage
        run: echo 'Configure the cloud provider workload identity here'

      - name: Publish documentation
        run: |
          techdocs-cli publish \
            --publisher-type awsS3 \
            --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
            --entity default/Component/payments-api \
            --directory ./site \
            --skip-if-unchanged
```

Workflow trên là khung minh họa. Bước authentication cần được thay bằng action/OIDC flow phù hợp với cloud account và bucket thực tế; không dùng `echo` thay cho xác thực thật. Với nhiều repository, nên lấy entity reference từ metadata/pipeline input có kiểm soát thay vì hardcode cùng một entity cho mọi workflow.

## 13. Thêm TechDocs vào Software Templates

Software Template nên sinh sẵn tài liệu để mỗi service mới có điểm bắt đầu nhất quán. Skeleton có thể chứa:

```text
template-skeleton/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    ├── index.md
    ├── architecture.md
    ├── development.md
    └── operations.md
```

Descriptor được render từ template:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: ${{ values.description }}
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
```

Template cũng có thể tạo `mkdocs.yml` với `site_name`, `site_description` và navigation mặc định. Khi repository được publish và Component được đăng ký vào Catalog, TechDocs có thể lấy source theo annotation.

Để tài liệu thực sự xuất hiện trong Backstage, instance cần TechDocs frontend/backend và một chiến lược builder/publisher phù hợp. Template chỉ tạo source files; nó không tự đảm bảo CI publish hoặc storage đã sẵn sàng.

## 14. Hiển thị tài liệu trong trang entity

Khi entity có annotation `backstage.io/techdocs-ref` và site đã được build/publish, TechDocs plugin hiển thị nội dung gắn với entity đó. Người dùng có thể mở tab Docs hoặc route TechDocs từ trang Component tùy cách frontend app được cấu hình.

Lợi ích của việc gắn tài liệu với entity:

- Người dùng tìm tài liệu từ đúng Component thay vì nhớ URL wiki.
- Ownership trong Catalog giúp xác định nhóm chịu trách nhiệm sửa nội dung.
- Repository, runbook và tài liệu nằm cạnh nhau trên developer portal.
- Software Templates có thể tạo tài liệu và navigation theo chuẩn ngay khi khởi tạo service.
- Search có thể lập chỉ mục nội dung TechDocs theo cấu hình Search của Backstage.

Một entity có annotation nhưng chưa có site published có thể hiển thị trạng thái chưa có tài liệu hoặc lỗi tải. Hãy kiểm tra build/publish và storage trước khi sửa frontend route.

## 15. Quyền sở hữu, review và chất lượng tài liệu

Docs-as-code chỉ hiệu quả khi có trách nhiệm duy trì rõ ràng. Nên xác định owner cho từng loại tài liệu:

| Nội dung | Owner gợi ý | Review cần có |
| --- | --- | --- |
| Getting started/development | Nhóm sở hữu Component | Developer trong nhóm |
| Architecture/design decisions | Service owner/architect | Reviewer hiểu hệ thống và dependency |
| API usage/contract | API owner | Consumer hoặc API reviewer |
| Deployment/runbook | Nhóm vận hành/service owner | Người trực vận hành hoặc SRE |
| Security procedures | Security owner | Security reviewer |
| Shared platform standards | Platform Team | Các nhóm chịu ảnh hưởng |

Có thể dùng `CODEOWNERS` để yêu cầu review theo thư mục docs, branch protection để bắt buộc CI checks và PR template để hỏi liệu thay đổi code có cần cập nhật tài liệu hay không.

Một checklist review nội dung nên hỏi:

- Hướng dẫn có còn đúng với phiên bản code/config hiện tại không?
- Các command có thể copy/paste và chạy trong môi trường đã mô tả không?
- Có nói rõ prerequisite, quyền cần có và cách xác minh kết quả không?
- Link nội bộ/external có còn hoạt động không?
- Có chứa token, password, private key hoặc dữ liệu nhạy cảm không?
- Owner và thời điểm kiểm tra gần nhất có rõ không?

Không nên xem việc build Markdown thành công là bằng chứng tài liệu đúng. CI kiểm tra cấu trúc và liên kết; reviewer chịu trách nhiệm xác minh nội dung và tính vận hành.

## 16. Bảo mật trong TechDocs pipeline

TechDocs build nội dung từ repository, có thể chạy MkDocs plugin và extension. Cần coi tài liệu và cấu hình build là input có ảnh hưởng tới backend/CI.

- Không đặt secret trong Markdown, `mkdocs.yml`, `catalog-info.yaml` hoặc hình ảnh được commit.
- Không đưa credential SCM/storage vào output site hoặc log.
- Chỉ cho phép MkDocs plugin/extension đã được đánh giá; plugin build có thể thực thi code hoặc gọi network.
- Giữ `techdocs.generator.mkdocs.dangerouslyAllowAdditionalPlugins` và các tùy chọn `dangerouslyAllow*` ở mức tối thiểu; chỉ mở rộng allowlist sau khi review plugin và cấu hình.
- Dùng CI runner cô lập với quyền tối thiểu; không cấp quyền production rộng cho pipeline chỉ cần publish docs.
- Hạn chế quyền ghi bucket cho CI identity và quyền đọc bucket cho TechDocs backend; không mở public storage nếu không cần.
- Bảo đảm symlink trong source tree không trỏ ra ngoài repository tree; TechDocs từ chối build khi symlink vượt khỏi cây nguồn.
- Dùng TLS và kiểm soát network access khi backend đọc repository hoặc cloud storage.
- Nếu tài liệu có nội dung nội bộ nhạy cảm, cần kiểm soát truy cập cả source repository lẫn storage và Backstage; không mặc định TechDocs tự cung cấp ACL riêng cho từng file.

Backstage TechDocs Reader loại bỏ JavaScript khỏi static output trước khi hiển thị vì lý do bảo mật. Do đó, không thiết kế tài liệu dựa trên custom JavaScript tùy ý trong trang được publish.

## 17. Preview, troubleshooting và vận hành

Có thể preview tài liệu trong local development bằng TechDocs CLI:

```bash
cd /path/to/repository
npx @techdocs/cli serve
```

CLI hỗ trợ preview với live reload để kiểm tra Markdown và navigation trong lúc viết. Với lỗi build/publish, hãy kiểm tra theo lớp:

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không thấy Docs trên entity | Thiếu annotation hoặc TechDocs frontend chưa được cấu hình | Kiểm tra `backstage.io/techdocs-ref` và plugin |
| Build không tìm thấy source | `dir:` hoặc URL reader trỏ sai | Xác minh annotation và quyền đọc SCM |
| Không tìm thấy `mkdocs.yml` | File ở sai thư mục so với `techdocs-ref` | Đặt cạnh descriptor hoặc sửa source path |
| Navigation bị thiếu trang | `nav` không tham chiếu file hoặc đường dẫn sai | Kiểm tra `mkdocs.yml` và `docs_dir` |
| Plugin bị loại khỏi build | Plugin không nằm trong allowlist | Dùng plugin được hỗ trợ hoặc review để mở rộng allowlist |
| Build fail do symlink | Symlink trỏ ra ngoài source tree | Sửa symlink để target nằm trong repository |
| CI publish thành công nhưng Backstage không đọc được | Publisher/backend dùng bucket hoặc entity reference khác nhau | Kiểm tra `--entity`, storage name, region và publisher config |
| Backend không tìm thấy site | Chưa publish hoặc publisher path không khớp | Kiểm tra output site và storage object path |
| Tài liệu cũ sau merge | Pipeline không chạy theo path filter hoặc publish nhầm entity | Kiểm tra workflow trigger, branch và entity identity |
| Tải trang chậm | Storage xa backend hoặc thiếu cache | Kiểm tra latency và cấu hình cache phù hợp |

Thứ tự điều tra hiệu quả là: **source repository → annotation → MkDocs config → generator/build log → publisher/storage → TechDocs backend → frontend entity page**. Nhờ đó có thể xác định lỗi thuộc nội dung, build, publish hay hiển thị.

## 18. Bài thực hành

Tích hợp TechDocs cho một Component `payments-api` trong môi trường Backstage thử nghiệm:

1. Thêm `docs/index.md`, `docs/architecture.md` và `docs/operations.md` vào repository.
2. Tạo `mkdocs.yml` với `site_name`, navigation và `techdocs-core`.
3. Thêm annotation `backstage.io/techdocs-ref: dir:.` vào `catalog-info.yaml`.
4. Xác nhận `spec.owner` trỏ tới Group đã tồn tại trong Catalog.
5. Chạy `npx @techdocs/cli serve` để preview nội dung và navigation.
6. Kiểm tra link, hình ảnh, code blocks và nội dung không chứa secret.
7. Thử basic configuration với `builder: local` trong môi trường development.
8. Thiết lập CI chạy `techdocs-cli generate` và publish vào storage thử nghiệm.
9. Chuyển backend sang `builder: external` và xác minh TechDocs Reader tải được site đã publish.
10. Thêm cấu trúc docs vào Software Template để Component mới có tài liệu mặc định.
11. Mở trang entity trong Backstage, kiểm tra tab Docs và owner link.
12. Thử tạo lỗi có kiểm soát (sai nav hoặc thiếu file), quan sát CI/build error rồi khôi phục.

Bảng ghi nhận kết quả:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| Source | `docs/`, `mkdocs.yml`, `catalog-info.yaml` đúng vị trí | ... |
| Catalog annotation | `backstage.io/techdocs-ref` trỏ đúng source | ... |
| MkDocs | Navigation và `techdocs-core` hợp lệ | ... |
| Local preview | CLI serve hiển thị đúng nội dung | ... |
| CI generation | Pipeline build thành công | ... |
| Publisher | Static site được ghi vào storage đúng entity | ... |
| External builder | Backend đọc được site đã publish | ... |
| Entity page | Tab Docs hiển thị nội dung đúng | ... |
| Governance | Owner/review/checks được xác định | ... |

## 19. Checklist và tiêu chí hoàn thành

Trước khi đưa TechDocs vào sử dụng cho một Component, hãy xác nhận:

- [ ] Tài liệu được quản lý trong repository có source of truth và owner rõ ràng.
- [ ] Thay đổi tài liệu đi qua Git review/pull request như thay đổi code.
- [ ] Repository có `mkdocs.yml` và thư mục docs với `index.md`.
- [ ] Navigation trỏ tới các file tồn tại và cấu trúc site dễ tìm.
- [ ] `techdocs-core` được cài/được thêm theo cấu hình generator.
- [ ] Catalog entity có annotation `backstage.io/techdocs-ref` đúng.
- [ ] Owner metadata trỏ tới User/Group hợp lệ.
- [ ] Builder strategy được chọn phù hợp: local cho thử nghiệm, external/CI cho production.
- [ ] Generator/engine được cài và tương thích với cấu hình MkDocs.
- [ ] Publisher storage được cấu hình và backend/CI có đúng quyền.
- [ ] CI build/publish đúng entity reference và có trigger khi docs thay đổi.
- [ ] Plugin/extension MkDocs được review; không mở allowlist tùy tiện.
- [ ] Không có secret trong source, log hoặc static output.
- [ ] Symlink không vượt ra ngoài source tree.
- [ ] TechDocs Reader hiển thị tài liệu từ trang entity và nội dung có thể tìm/đọc được.
- [ ] Có quy trình review, cập nhật, preview và xử lý tài liệu lỗi thời.

Người học hoàn thành chủ đề **TechDocs — Vai trò của tài liệu như mã nguồn trong Backstage** khi có thể giải thích docs-as-code, cấu trúc `docs/` và `mkdocs.yml`, liên kết entity bằng `backstage.io/techdocs-ref`, phân biệt local/external builder, thiết lập CI publish static site và đưa tài liệu lên trang entity. Đây là nền tảng để **DEVOPS_BACKSTAGE** biến tài liệu kỹ thuật thành một phần có owner, có review và có thể khám phá trong vòng đời phát triển phần mềm.

## Tài liệu tham khảo

- [Backstage — TechDocs Overview](https://backstage.io/docs/features/techdocs/)
- [Backstage — Getting Started with TechDocs](https://backstage.io/docs/features/techdocs/getting-started/)
- [Backstage — Creating and Publishing Documentation](https://backstage.io/docs/features/techdocs/creating-and-publishing/)
- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — Configuring CI/CD to Generate and Publish TechDocs](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Backstage — Documentation Engines](https://backstage.io/docs/features/techdocs/engines/)
- [MkDocs — Configuration](https://www.mkdocs.org/user-guide/configuration/)
