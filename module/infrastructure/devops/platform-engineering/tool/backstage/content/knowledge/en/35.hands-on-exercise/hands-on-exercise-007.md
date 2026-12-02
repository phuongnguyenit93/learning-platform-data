# Build TechDocs trong CI rồi phục vụ từ kho tài liệu dùng chung

**Chương: Thực hành**

Bài học thuộc dịch vụ DEVOPS_BACKSTAGE. Backstage kết hợp Software Catalog, metadata ownership, Software Templates và TechDocs để tạo một cổng thông tin lập trình viên tự phục vụ. Trong mô hình docs-as-code, tài liệu kỹ thuật được lưu cùng repository của service hoặc component, được review như code và tự động build khi thay đổi. Bài thực hành này triển khai TechDocs theo mô hình **external builder**: CI tạo site tĩnh, publish site vào object storage dùng chung, còn TechDocs backend của Backstage đọc tài liệu từ kho đó để hiển thị trong portal.

Kết quả cần đạt là một luồng có thể lặp lại: developer sửa tài liệu trong Git, pull request kiểm tra nội dung, pipeline trên nhánh được bảo vệ build TechDocs, publish đúng entity vào kho dùng chung, Software Catalog liên kết entity với tài liệu và người dùng mở được trang TechDocs trong Backstage.

Các tên bucket, region, entity, role và version trong ví dụ là giá trị minh họa. Khi thực hành, thay bằng tài nguyên lab và phiên bản package tương thích với bản Backstage đang chạy.

## 1. Mô hình triển khai cần xây dựng

TechDocs cung cấp cách quản lý tài liệu theo docs-as-code. Tài liệu thường nằm trong thư mục docs của repository, MkDocs mô tả cấu trúc site và plugin TechDocs bổ sung các tính năng tích hợp với Backstage.

Có hai cách tạo tài liệu phổ biến:

- **Local builder:** TechDocs backend tạo tài liệu khi có yêu cầu, sau đó lưu kết quả vào publisher.
- **External builder:** CI/CD tạo tài liệu trước và publish vào kho dùng chung; TechDocs backend chỉ đọc và phục vụ tài liệu đã được tạo.

Bài này chọn external builder vì phù hợp với portal dùng chung: build nằm trong pipeline có thể kiểm soát, có log và gate; backend không phải chạy tiến trình build khi người dùng mở trang.

~~~mermaid
flowchart LR
    A["Developer edits docs in Git"] --> B["Pull request checks"]
    B --> C["Protected branch merge"]
    C --> D["CI installs pinned tools"]
    D --> E["TechDocs CLI generates site"]
    E --> F["Validate generated site"]
    F --> G["Publish entity docs"]
    G --> H["Shared object storage"]
    I["Backstage Software Catalog"] --> J["TechDocs entity page"]
    H --> K["TechDocs backend"]
    K --> J
    I --> J
~~~

Các thành phần:

| Thành phần | Vai trò |
|---|---|
| Git repository | Lưu docs, mkdocs.yml và catalog-info.yaml |
| MkDocs | Chuyển Markdown và cấu hình thành website tĩnh |
| TechDocs Core | Cung cấp plugin và tích hợp đặc thù của TechDocs |
| TechDocs CLI | Generate và publish site trong CI |
| CI/CD | Kiểm tra, build, xác thực và publish |
| Object storage | Lưu site đã build cho nhiều replica Backstage cùng truy cập |
| TechDocs backend | Đọc site từ publisher và phục vụ cho frontend |
| Software Catalog | Xác định entity, owner và vị trí nguồn tài liệu |
| TechDocs frontend | Hiển thị tài liệu trong trang entity |

## 2. Chuẩn bị repository docs-as-code

Ví dụ repository của component catalog-api:

~~~text
catalog-api/
├── catalog-info.yaml
├── mkdocs.yml
├── package.json
├── package-lock.json
├── requirements-docs.txt
└── docs/
    ├── index.md
    ├── architecture.md
    ├── api/
    │   └── overview.md
    └── runbooks/
        ├── deployment.md
        └── incident-response.md
~~~

Ý nghĩa:

- catalog-info.yaml khai báo entity cho Software Catalog và annotation trỏ đến tài liệu.
- mkdocs.yml định nghĩa site name, navigation và plugin.
- docs/ chứa nội dung Markdown.
- package.json/package-lock.json khóa phiên bản TechDocs CLI và công cụ Node nếu repository dùng chúng.
- requirements-docs.txt khóa phiên bản Python/MkDocs plugin cần cho quá trình generate khi chạy không dùng Docker.

Có thể đặt tài liệu trong repository riêng hoặc repository service. Điều quan trọng là vị trí source phải được Software Catalog đọc được và CI phải publish dưới đúng entity reference.

## 3. Khai báo entity và TechDocs annotation

Ví dụ catalog-info.yaml:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: catalog-api
  description: API phục vụ danh mục sản phẩm
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/catalog-platform
~~~

Annotation backstage.io/techdocs-ref cho biết vị trí nguồn tài liệu. Giá trị dir:. có nghĩa là thư mục hiện tại của catalog location; TechDocs tìm cấu hình MkDocs và thư mục docs từ vị trí đó. Nếu tài liệu nằm ở một vị trí khác trong repository, hãy trỏ đến đúng thư mục đã chứa cấu hình MkDocs.

Entity reference trong ví dụ là:

~~~text
default/component/catalog-api
~~~

Entity reference này phải thống nhất ở ba nơi:

1. kind, namespace và name trong catalog-info.yaml.
2. Giá trị entity truyền cho lệnh publish.
3. Entity được người dùng mở trong Software Catalog.

Nếu publish dưới một entity reference khác, portal có thể không tìm thấy tài liệu dù object đã tồn tại trong bucket.

## 4. Cấu hình MkDocs và TechDocs Core

Tạo mkdocs.yml ở thư mục gốc repository:

~~~yaml
site_name: Catalog API
site_description: Tài liệu vận hành và phát triển Catalog API
docs_dir: docs

nav:
  - Tổng quan: index.md
  - Kiến trúc: architecture.md
  - API: api/overview.md
  - Runbooks:
      - Triển khai: runbooks/deployment.md
      - Ứng phó sự cố: runbooks/incident-response.md

plugins:
  - techdocs-core
~~~

Plugin techdocs-core cung cấp các extension và hành vi cần thiết để tài liệu tương thích với TechDocs. Nếu bổ sung plugin MkDocs khác, hãy kiểm tra khả năng tương thích với phiên bản TechDocs Core và môi trường build.

Ví dụ docs/index.md:

~~~markdown
# Catalog API

Catalog API cung cấp dữ liệu danh mục cho các ứng dụng nội bộ.

## Thành phần

- API service
- Database
- Cache
- Background indexer

## Tài liệu liên quan

Xem [kiến trúc](architecture.md) và [runbook triển khai](runbooks/deployment.md).
~~~

Các nguyên tắc nên áp dụng:

- Navigation phải dẫn đến file có thật.
- Link tương đối phải hoạt động sau khi MkDocs build.
- Không đưa secret, token, private key hoặc dữ liệu production vào docs.
- Tài liệu vận hành phải có owner và ngày rà soát.
- Dùng pull request để review thay đổi ảnh hưởng tới thao tác production.
- Không dựa vào đường dẫn file cục bộ trên máy developer.

## 5. Khóa công cụ build để kết quả có thể tái tạo

CI cần dùng phiên bản công cụ đã được kiểm soát. Nếu mỗi lần chạy pipeline tự lấy phiên bản mới nhất của CLI hoặc plugin, cùng một commit có thể tạo ra site khác nhau theo thời điểm.

Trong repository:

- Khai báo TechDocs CLI trong devDependencies và commit package-lock.json.
- Khóa phiên bản mkdocs-techdocs-core cùng các dependency Python trong requirements-docs.txt hoặc lock file tương ứng.
- Dùng phiên bản Node và Python được tổ chức hỗ trợ.
- Nếu dùng Docker generator, pin image theo tag bất biến hoặc digest đã được phê duyệt.
- Cập nhật công cụ theo pull request riêng và chạy lại toàn bộ kiểm tra.

File requirements-docs.txt hoặc lock file Python phải ghi phiên bản cụ thể đã được kiểm thử với Backstage/TechDocs của tổ chức. Chọn version trong compatibility matrix của dự án, khóa cả dependency bắc cầu theo quy trình của đội platform và commit file lock. Không dùng dải version mở hoặc cài latest trong pipeline production.

## 6. Kiểm tra tài liệu trước khi publish

Không publish chỉ vì lệnh generate trả exit code 0. CI nên kiểm tra:

- MkDocs config parse được.
- Mọi file trong navigation tồn tại.
- Link nội bộ và ảnh được resolve.
- Không có secret hoặc dữ liệu nhạy cảm.
- Site output có trang chủ và asset cần thiết.
- Entity reference hợp lệ.
- Kết quả build được tạo từ commit hiện tại.

Có thể kiểm tra tối thiểu output:

~~~bash
test -s site/index.html
find site -maxdepth 2 -type f
~~~

Đây là kiểm tra tồn tại file, không thay thế kiểm tra link hoặc nội dung. Nên thêm link checker phù hợp với quy ước URL của MkDocs và một bước secret scanning trước publish.

Nếu repository dùng link tương đối, xác minh đường dẫn sau build thay vì chỉ kiểm tra Markdown source. Một link có thể đúng khi xem file trong IDE nhưng sai khi được chuyển thành site tĩnh.

## 7. Generate TechDocs trong CI

TechDocs CLI có thể generate site bằng Docker hoặc sử dụng môi trường Python cài sẵn. Bài thực hành chọn cách không dùng Docker để CI kiểm soát trực tiếp Python dependency:

~~~bash
npx @techdocs/cli generate --no-docker --source-dir . --output-dir ./site
~~~

Điều kiện:

- CI đã cài dependency Node theo package-lock.json.
- Python và MkDocs dependency đã được cài theo lock file.
- Thư mục source có mkdocs.yml và docs/.
- Working directory là root của repository hoặc thư mục chứa cấu hình MkDocs.

Nếu dùng Docker generator, bỏ tùy chọn --no-docker và chuẩn bị Docker runtime cùng image builder phù hợp. Cách dùng Docker có thể giúp cô lập dependency build; cách không dùng Docker giúp pipeline quản lý Python environment trực tiếp. Chọn một cách nhất quán và pin phiên bản.

Không chạy generate từ thư mục tùy ý rồi publish output cũ. CI nên tạo output directory sạch cho từng run, gắn kết quả với commit SHA và chỉ publish khi toàn bộ validation pass.

## 8. Publish site vào kho object storage dùng chung

Backstage production thường cần một nơi lưu site mà mọi replica TechDocs backend đều có thể đọc. Object storage như Amazon S3, Google Cloud Storage hoặc Azure Blob Storage là các lựa chọn phổ biến.

Ví dụ dùng S3:

~~~bash
npx @techdocs/cli publish --publisher-type awsS3 --storage-name "$TECHDOCS_S3_BUCKET" --entity default/component/catalog-api --directory ./site
~~~

Các tham số:

| Tham số | Ý nghĩa |
|---|---|
| publisher-type | Publisher tương ứng với loại storage |
| storage-name | Tên bucket dùng chung |
| entity | Entity reference dạng namespace/kind/name |
| directory | Thư mục site đã generate |

Lệnh publish phải chạy sau generate và validation. Credential được cấp qua identity của CI, không viết access key vào câu lệnh, file cấu hình hoặc repository.

Với GCS hoặc Azure Blob Storage, chọn publisher tương ứng được phiên bản TechDocs hỗ trợ và cấu hình bucket/container cùng identity phù hợp. Không trộn cấu hình publisher của nhiều cloud provider trong cùng một ví dụ production.

## 9. Cấu hình Backstage TechDocs backend đọc từ storage

Khi dùng external builder, backend không tạo site theo request của người dùng. Backend đọc site đã publish từ publisher dùng chung.

Ví dụ app-config.yaml cho S3:

~~~yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET}
      region: ${AWS_REGION}
  cache:
    ttl: 3600
    maxAge: 3600
~~~

Các điểm cần lưu ý:

- builder: external xác định site được build bên ngoài Backstage backend.
- publisher.type phải khớp loại storage mà backend cần đọc.
- bucketName và region phải trỏ đến kho mà CI publish vào.
- Biến môi trường phải được cấu hình trong runtime của backend; không commit credential.
- cache ttl/maxAge là ví dụ để minh họa cache. Chọn giá trị theo yêu cầu freshness và cấu hình thực tế của phiên bản Backstage.

Backend cần được cài và đăng ký TechDocs backend plugin theo cấu trúc backend của phiên bản Backstage đang dùng. Frontend cần TechDocs plugin/route và entity page tương ứng. Giữ các package Backstage trong cùng release line để tránh lỗi lệch phiên bản plugin.

## 10. Luồng CI mẫu với GitHub Actions

Workflow sau tách build/validation khỏi publish. Pull request chỉ tạo site để kiểm tra và không có quyền nhận identity cloud; job publish chỉ chạy sau khi merge vào nhánh main được bảo vệ. Site được chuyển giữa hai job qua CI artifact.

~~~yaml
name: Build and publish TechDocs

on:
  pull_request:
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
      - 'catalog-info.yaml'
      - 'package.json'
      - 'package-lock.json'
      - 'requirements-docs.txt'
      - '.github/workflows/techdocs.yml'
  push:
    branches:
      - main
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
      - 'catalog-info.yaml'
      - 'package.json'
      - 'package-lock.json'
      - 'requirements-docs.txt'
      - '.github/workflows/techdocs.yml'

permissions:
  contents: read

concurrency:
  group: techdocs-default-component-catalog-api
  cancel-in-progress: false

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: '22'
          cache: npm

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Install locked Node dependencies
        run: npm ci

      - name: Install locked documentation dependencies
        run: python -m pip install --requirement requirements-docs.txt

      - name: Generate TechDocs site
        run: npx @techdocs/cli generate --no-docker --source-dir . --output-dir ./site

      - name: Validate generated site
        run: |
          test -s site/index.html
          test -d site

      - name: Upload generated site
        uses: actions/upload-artifact@v4
        with:
          name: techdocs-site
          path: site/
          if-no-files-found: error

  publish:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: build
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: '22'
          cache: npm

      - name: Install locked Node dependencies
        run: npm ci

      - name: Download generated site
        uses: actions/download-artifact@v4
        with:
          name: techdocs-site
          path: ./site

      - name: Configure cloud identity using OIDC
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.TECHDOCS_PUBLISH_ROLE_ARN }}
          aws-region: ${{ vars.AWS_REGION }}

      - name: Publish TechDocs
        env:
          TECHDOCS_S3_BUCKET: ${{ vars.TECHDOCS_S3_BUCKET }}
        run: npx @techdocs/cli publish --publisher-type awsS3 --storage-name "$TECHDOCS_S3_BUCKET" --entity default/component/catalog-api --directory ./site
~~~

Các action tag là ví dụ. Với pipeline production, nên pin action theo commit SHA đã được tổ chức duyệt, cập nhật định kỳ và quản lý qua dependency review.

Concurrency group giúp tránh hai workflow cùng publish một entity đồng thời. Nếu nhiều repository cùng publish một entity, cần quy định một nguồn sở hữu hoặc cơ chế điều phối dùng chung; concurrency chỉ có tác dụng trong phạm vi hệ thống CI áp dụng nó.

Workflow cần được điều chỉnh theo phiên bản Node/Python và cách đóng gói CLI của repository. Đặc biệt, package CLI phải được pin trong lock file để lệnh npx không tải một phiên bản bất kỳ trong mỗi lần chạy.

## 11. Phân quyền CI và Backstage backend

Không dùng chung một credential có quyền đọc/ghi toàn bucket cho cả pipeline và Backstage.

Nên tách ít nhất hai identity:

| Identity | Quyền cần có |
|---|---|
| CI publisher role | Ghi site vào prefix/entity được phép publish; chỉ có quyền bucket cần thiết cho publisher |
| Backstage backend role | Đọc object và liệt kê prefix cần thiết để phục vụ TechDocs |
| Developer | Thay đổi docs qua Git review; không mặc định có quyền ghi trực tiếp bucket |
| Storage administrator | Quản lý bucket policy, lifecycle, encryption và audit |

Với GitHub Actions, ưu tiên OIDC federation để CI nhận temporary credentials từ cloud provider. Trust policy nên giới hạn repository, branch hoặc environment được phép assume role. Không cấp role publish cho pull request từ fork hoặc workflow không tin cậy.

Đối với backend chạy trên Kubernetes, ưu tiên workload identity/IRSA hoặc cơ chế identity tương đương của cloud thay vì lưu access key dài hạn trong Secret. Nếu nền tảng bắt buộc dùng secret, quản lý qua secret manager, rotation và quyền truy cập tối thiểu.

## 12. Bảo vệ bucket và dữ liệu tài liệu

TechDocs có thể chứa sơ đồ kiến trúc, endpoint nội bộ, quy trình vận hành hoặc thông tin chưa công khai. Bucket không nên được mở public chỉ để portal hiển thị được tài liệu.

Checklist storage:

- Block public access.
- Chỉ cho phép TLS.
- Encryption at rest; dùng KMS key nếu policy yêu cầu.
- Bucket versioning hoặc backup phù hợp.
- Lifecycle cho version cũ và dữ liệu tạm.
- Audit object read/write/delete.
- Tách bucket hoặc prefix giữa development, staging và production.
- CI chỉ ghi đúng phạm vi entity được giao.
- Backend chỉ đọc dữ liệu cần phục vụ.
- Không đưa secret, private key, token hoặc dữ liệu cá nhân vào docs.

Nếu dùng CDN hoặc static hosting, cần thiết kế access control phù hợp với mô hình xác thực Backstage. Không tạo đường dẫn public bypass portal nếu tài liệu có phân loại nội bộ.

## 13. Cách TechDocs tìm và hiển thị tài liệu

Khi người dùng mở entity trong Software Catalog:

1. Frontend đọc metadata entity, bao gồm TechDocs annotation.
2. TechDocs plugin gọi TechDocs backend cho entity reference.
3. Backend xác định site tương ứng trong publisher.
4. Backend đọc nội dung đã publish và trả về cho frontend.
5. Frontend render navigation, Markdown đã chuyển thành trang và asset.

Entity phải tồn tại trong Catalog và có annotation đúng. CI publish phải dùng đúng entity reference. Backend phải truy cập được bucket. Nếu một trong các mắt xích này sai, người dùng có thể thấy trang TechDocs trống hoặc lỗi tải tài liệu dù pipeline đã thành công.

Đường dẫn object storage là chi tiết triển khai của publisher. Không hardcode đường dẫn object vào frontend; để TechDocs backend quản lý cách đọc site theo entity.

## 14. Cache và độ mới của tài liệu

Sau khi publish bản mới, người dùng có thể chưa thấy ngay do cache ở backend, CDN hoặc browser.

Cần phân biệt:

- **Source revision:** commit chứa nội dung tài liệu.
- **Build revision:** lần generate site.
- **Publish time:** thời điểm object được ghi vào storage.
- **Backend cache:** bản dữ liệu backend đang giữ.
- **Browser/CDN cache:** asset hoặc response còn được cache phía trước.

Khuyến nghị:

- Hiển thị commit SHA hoặc build timestamp trong pipeline log.
- Theo dõi thời gian từ merge đến khi portal hiển thị bản mới.
- Đặt cache TTL theo yêu cầu freshness và tải backend.
- Khi xử lý tài liệu cũ, xác định cache layer trước khi publish lại.
- Tránh xóa toàn bộ cache dùng chung nếu chỉ một entity gặp lỗi.
- Có cách xác minh trực tiếp object đã được publish mà không mở quyền public.

Cache TTL không phải cam kết chính xác về thời gian cập nhật trên mọi phiên bản Backstage; kiểm thử trên cấu hình thực tế của portal.

## 15. Tránh publish đồng thời và trạng thái site không nhất quán

Nhiều pipeline cùng publish một entity có thể ghi đè site theo thứ tự hoàn tất thay vì thứ tự commit. Ví dụ build của commit cũ chạy lâu hơn và publish sau commit mới, làm portal quay về tài liệu cũ.

Biện pháp:

- Chỉ định một pipeline owner cho mỗi entity.
- Serialize publish bằng concurrency group hoặc lock dùng chung.
- Trước publish, kiểm tra commit/release có còn là revision được phép phát hành.
- Không cho pipeline từ branch feature publish vào production bucket.
- Ghi commit SHA, entity reference và build ID vào log.
- Dùng bucket versioning/backup để hỗ trợ phục hồi object khi publish sai.
- Kiểm tra toàn bộ site đã generate xong trước khi bắt đầu publish.

Publisher object storage có thể ghi nhiều file riêng lẻ; không giả định toàn bộ site được thay thế như một transaction nguyên tử. Nếu yêu cầu không được thấy site hỗn hợp trong lúc cập nhật, cần kiểm thử hành vi publisher/cache của phiên bản đang dùng và thiết kế cơ chế promotion phù hợp.

## 16. Rollback tài liệu khi publish sai

Rollback TechDocs khác rollback application deployment. Nội dung tài liệu thường được phục hồi bằng cách build và publish lại revision đã biết tốt.

Quy trình:

1. Xác định entity reference và commit đang được portal hiển thị.
2. Tìm commit cuối cùng có tài liệu đúng.
3. Revert commit lỗi hoặc checkout revision đã được phê duyệt trong workflow recovery.
4. Chạy lại generate và validation.
5. Publish lại đúng entity vào bucket.
6. Xác minh backend đọc được site mới.
7. Kiểm tra cache và trang entity.
8. Ghi lại build ID, commit và thời điểm phục hồi.

Nếu bucket versioning được bật, object version có thể hỗ trợ điều tra hoặc phục hồi; tuy nhiên, không tự restore thủ công một số object riêng lẻ nếu chưa hiểu cấu trúc site. Cách an toàn thông thường là build và publish lại một site hoàn chỉnh từ source revision đã biết tốt.

## 17. Quan sát pipeline và vận hành TechDocs

Nên theo dõi:

| Nhóm | Chỉ số hoặc bằng chứng |
|---|---|
| CI | Build duration, success/failure, queue time, commit SHA |
| Generate | MkDocs warning/error, broken link, output size |
| Publish | Upload duration, object count, permission error |
| Catalog | Entity có annotation hợp lệ, source location cập nhật |
| Backend | Request latency, storage read error, cache hit/miss |
| Frontend | Entity page load, missing page/asset, console error |
| Freshness | Thời gian từ merge đến khi portal hiển thị bản mới |
| Security | IAM denial, bucket access audit, secret scan finding |

Cảnh báo khi một entity không có lần publish thành công trong thời gian kỳ vọng, khi storage trả AccessDenied hoặc khi portal có lỗi đọc tài liệu tăng đột biến.

Không chỉ giám sát pipeline màu xanh. Một pipeline có thể publish thành công vào sai bucket hoặc sai entity. Cần đối chiếu source commit, entity reference, bucket và portal page.

## 18. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Generate không tìm thấy mkdocs.yml | Sai source-dir hoặc file đặt sai vị trí | Kiểm tra working directory và cấu trúc repo |
| Plugin techdocs-core không tồn tại | Python dependency chưa cài hoặc sai environment | Kiểm tra pip environment và lock file |
| MkDocs báo navigation file không tồn tại | Sai path hoặc tên file khác chữ hoa/thường | Đối chiếu nav với docs/ |
| Generate thành công nhưng site thiếu trang | File không được đưa vào nav hoặc docs_dir sai | Kiểm tra mkdocs.yml và output |
| Publish AccessDenied | CI role thiếu quyền hoặc trust policy sai | Kiểm tra OIDC subject, role và bucket policy |
| Publish nhầm entity | Entity reference không khớp Catalog | Đối chiếu namespace/kind/name |
| Backstage không hiển thị docs | Annotation, backend plugin hoặc publisher config sai | Kiểm tra entity metadata và backend log |
| Chỉ một số asset bị 404 | Publish chưa đủ, path sai hoặc cache cũ | Kiểm tra object key và network request |
| Portal hiển thị nội dung cũ | Cache hoặc workflow cũ publish sau | Đối chiếu commit/build ID và cache layer |
| Local chạy được, CI thất bại | Khác phiên bản Node/Python hoặc dependency | So sánh lock file và môi trường CI |
| Hai lần publish ghi đè nhau | Workflow chạy song song cùng entity | Serialize publish và kiểm tra revision |

Khi debug, giữ lại log build/publish nhưng loại bỏ credential, token và nội dung request nhạy cảm.

## 19. Bài thực hành end-to-end

Thực hiện trong repository lab và bucket test. Không sử dụng bucket production hoặc cấp quyền public.

### Phần A – Chuẩn bị source

1. Tạo repository component có catalog-info.yaml, mkdocs.yml và docs/.
2. Thêm annotation backstage.io/techdocs-ref: dir:.
3. Khai báo navigation và plugin techdocs-core.
4. Thêm ít nhất ba trang: tổng quan, kiến trúc và runbook.
5. Khóa phiên bản CLI và dependency build trong lock file.

Kết quả mong đợi: repository có đủ source để generate site và entity reference thống nhất.

### Phần B – Build local

1. Cài Node/Python dependency đã khóa.
2. Chạy TechDocs CLI generate.
3. Kiểm tra site/index.html.
4. Kiểm tra navigation, ảnh và link nội bộ.
5. Sửa warning/error trước khi publish.

Kết quả mong đợi: thư mục site chứa HTML và asset được tạo từ source hiện tại.

### Phần C – Publish vào shared storage

1. Tạo bucket riêng cho lab, tắt public access.
2. Tạo CI identity có quyền ghi đúng phạm vi.
3. Cấp quyền đọc cho Backstage backend.
4. Chạy TechDocs CLI publish với entity reference đã xác minh.
5. Kiểm tra object đã xuất hiện trong prefix tương ứng.

Kết quả mong đợi: site đã build nằm trong storage dùng chung và không cần chia sẻ file từ máy developer.

### Phần D – Cấu hình và kiểm tra Backstage

1. Cấu hình TechDocs builder external.
2. Cấu hình publisher trỏ đến cùng bucket và region.
3. Đăng ký TechDocs backend/frontend plugin phù hợp với phiên bản Backstage.
4. Đăng ký entity vào Software Catalog.
5. Mở trang entity và chọn TechDocs.
6. Xác minh nội dung, navigation và asset được tải thành công.

Kết quả mong đợi: người dùng portal đọc được tài liệu đã publish.

### Phần E – Tự động hóa CI

1. Tạo workflow chạy khi docs, mkdocs.yml hoặc catalog-info.yaml thay đổi trên nhánh chính.
2. Chạy validation trong pull request nhưng không cấp quyền publish.
3. Dùng OIDC để cấp temporary credential cho job publish.
4. Generate và validate site.
5. Publish đúng entity.
6. Serialize các workflow có thể ghi cùng entity.
7. Lưu commit SHA và build result.

Kết quả mong đợi: merge một thay đổi tài liệu tạo ra bản TechDocs mới trong shared storage.

### Phần F – Kiểm thử lỗi và rollback

1. Tạo pull request có navigation trỏ đến file không tồn tại; xác minh validation fail và không publish.
2. Tạo một bản docs hợp lệ và publish.
3. Publish một thay đổi sai trong môi trường lab.
4. Revert về commit tốt và chạy lại pipeline.
5. Xác minh portal hiển thị nội dung đúng sau khi cache cập nhật.
6. Kiểm tra log và bucket audit không chứa credential.

Kết quả mong đợi: lỗi được chặn trước publish hoặc có thể phục hồi bằng build/publish từ revision đã biết tốt.

## 20. Checklist trước khi đưa vào sử dụng

| Hạng mục | Điều kiện đạt |
|---|---|
| Repository | Có docs/, mkdocs.yml và catalog-info.yaml |
| Entity | Annotation TechDocs đúng source location |
| Build | CLI/MkDocs/plugin được pin phiên bản |
| Validation | Navigation, link, asset và secret scan đạt |
| CI | Chỉ nhánh/environment tin cậy được publish |
| Identity | CI dùng OIDC/temporary credential |
| Storage | Bucket private, encryption và audit bật |
| Publisher | Entity path và bucket khớp cấu hình backend |
| Backend | External builder và storage publisher được cấu hình |
| Catalog | Entity tồn tại và owner metadata hợp lệ |
| Frontend | TechDocs page mở được và asset tải thành công |
| Concurrency | Không có publish song song cùng entity |
| Recovery | Có source revision tốt và quy trình publish lại |
| Observability | Theo dõi build, publish, read error và freshness |

## 21. Tiêu chí hoàn thành

Bài thực hành đạt yêu cầu khi người học chứng minh được:

- Giải thích được external builder khác local builder ở đâu.
- Tổ chức tài liệu theo docs-as-code trong repository.
- Cấu hình MkDocs và TechDocs Core.
- Khai báo entity và annotation TechDocs đúng.
- Generate site bằng TechDocs CLI trong CI.
- Kiểm tra output trước khi publish.
- Publish site vào object storage dùng chung theo đúng entity reference.
- Cấu hình TechDocs backend đọc từ cùng publisher.
- Tách quyền ghi của CI và quyền đọc của backend.
- Bảo vệ bucket bằng private access, encryption và audit.
- Ngăn pull request không tin cậy sử dụng quyền publish.
- Tránh publish đồng thời và xác định revision đang được phục vụ.
- Xác minh trang TechDocs trong Software Catalog.
- Chẩn đoán lỗi generate, publish, backend, catalog và cache.
- Rollback tài liệu bằng cách build/publish lại revision tốt.
- Có log và bằng chứng về commit, entity, build, publish và freshness.

TechDocs trong mô hình external builder tạo ra một luồng docs-as-code rõ ràng: Git giữ nguồn, CI chịu trách nhiệm generate và publish, object storage cung cấp kho dùng chung, còn TechDocs backend phục vụ nội dung trong Backstage. Khi entity reference, publisher, quyền truy cập và quy trình build được cấu hình nhất quán, các nhóm có thể cập nhật tài liệu tự phục vụ mà không phải chia sẻ artifact thủ công hoặc để từng replica portal tự build lại tài liệu.
