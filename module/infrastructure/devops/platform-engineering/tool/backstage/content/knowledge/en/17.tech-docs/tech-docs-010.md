# Xác định chủ sở hữu và quy trình cập nhật tài liệu theo thay đổi phần mềm

## 1. Mục tiêu và bối cảnh

TechDocs đưa tài liệu kỹ thuật vào cùng trải nghiệm khám phá phần mềm của Backstage. Tuy nhiên, việc tạo được một trang tài liệu chưa bảo đảm trang đó có người chịu trách nhiệm, còn đúng với phiên bản phần mềm đang chạy hoặc được cập nhật khi API, cấu hình và quy trình vận hành thay đổi.

Một dịch vụ có thể được nhiều nhóm cùng phát triển, nhưng cần có một đầu mối chịu trách nhiệm cuối cùng về tài liệu của dịch vụ. Khi thay đổi phần mềm được đề xuất, nhóm cần xác định tài liệu nào bị ảnh hưởng, ai phải cập nhật, ai duyệt và cách kiểm tra bản tài liệu mới được build/publish thành công.

Bài học thuộc chương **TechDocs** của module `DEVOPS_BACKSTAGE`, tập trung vào quản trị vòng đời tài liệu theo mô hình docs-like-code:

- Xác định owner bằng Software Catalog và quy ước trách nhiệm của nhóm.
- Liên kết tài liệu với đúng entity và repository bằng annotation TechDocs.
- Cập nhật tài liệu cùng thay đổi phần mềm qua pull request.
- Kiểm tra, build và publish tài liệu trong CI/CD.
- Theo dõi độ mới, review định kỳ và xử lý tài liệu khi phần mềm thay đổi hoặc ngừng hoạt động.

Sau bài học, bạn có thể:

1. Phân biệt owner của phần mềm với người viết/reviewer tài liệu.
2. Dùng `spec.owner`, `backstage.io/techdocs-ref`, `backstage.io/techdocs-entity` và `backstage.io/techdocs-entity-path` đúng mục đích.
3. Tổ chức `docs/`, `mkdocs.yml` và `catalog-info.yaml` trong repository.
4. Thiết kế quy trình cập nhật tài liệu gắn với pull request và thay đổi code.
5. Tạo pipeline kiểm tra, generate và publish TechDocs.
6. Xác nhận bản tài liệu được publish tương ứng với commit đã merge.
7. Quản lý review định kỳ, ownership transfer và tài liệu của service đã deprecated.

## 2. Quyền sở hữu tài liệu trong Software Catalog

### 2.1. Owner là đầu mối chịu trách nhiệm cuối cùng

Trong Catalog, `spec.owner` là entity reference của một User hoặc Group chịu trách nhiệm cuối cùng đối với Component. Backstage mô tả owner là entity có trách nhiệm và thẩm quyền phát triển, duy trì component, đồng thời là đầu mối liên hệ khi có sự cố hoặc yêu cầu tính năng.

Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: API xử lý thanh toán
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-platform
  system: payment-platform
```

Owner thường nên là một Group đại diện cho đội chịu trách nhiệm lâu dài, thay vì một cá nhân có thể chuyển nhóm hoặc rời tổ chức. Các cá nhân vẫn có thể là tác giả, maintainer hoặc reviewer trong quy trình Git.

`spec.owner` tạo quan hệ `ownedBy` từ Component tới Group/User và quan hệ ngược `ownerOf`. Người dùng có thể dùng Catalog để tìm nhóm chịu trách nhiệm, nhưng trường này chủ yếu phục vụ ownership và khám phá. Nó **không tự động cấp quyền truy cập hoặc authorization** trong runtime system.

### 2.2. Phân biệt owner, author và reviewer

Một quy trình tài liệu rõ ràng cần tách các vai trò:

| Vai trò | Trách nhiệm |
| --- | --- |
| Software owner (`spec.owner`) | Chịu trách nhiệm cuối cùng về tính đúng, đủ và khả năng bảo trì của tài liệu dịch vụ |
| Documentation maintainer | Điều phối cấu trúc tài liệu, navigation, style và các lần review |
| Author | Cập nhật nội dung theo thay đổi cụ thể |
| Reviewer/approver | Kiểm tra nội dung, tính chính xác kỹ thuật và khả năng vận hành trước khi merge |
| Platform/TechDocs maintainer | Duy trì engine, pipeline mẫu, storage, quyền publish và hướng dẫn chung |

Một người có thể kiêm nhiều vai trò. Với dịch vụ quan trọng, nên có ít nhất một reviewer khác tác giả để giảm rủi ro tài liệu sai hoặc thiếu góc nhìn vận hành.

### 2.3. Phân công theo loại tài liệu

Không phải mọi trang đều cần cùng một reviewer. Có thể thống nhất ma trận:

| Nhóm tài liệu | Owner nội dung chính | Reviewer bổ sung |
| --- | --- | --- |
| Tổng quan kiến trúc, domain và dependency | Service owner/tech lead | Architect hoặc owner của hệ thống phụ thuộc |
| API contract, event và schema | API owner | Consumer/producer team |
| Cài đặt, cấu hình và triển khai | Service maintainer | Platform/DevOps |
| Runbook, alert và xử lý sự cố | On-call/service owner | SRE hoặc operations |
| Security, secret và quyền truy cập | Security champion/service owner | Security team khi thay đổi có rủi ro |
| Hướng dẫn phát triển và kiểm thử | Maintainer của codebase | Developer khác trong nhóm |

Ma trận này là quy ước vận hành của tổ chức, không phải trường metadata được TechDocs tự suy ra. Có thể thể hiện reviewer trong `CODEOWNERS`, branch protection hoặc quy tắc pull request của Git provider.

### 2.4. Khi owner thay đổi

Khi chuyển quyền sở hữu service:

1. Xác nhận Group mới có người và năng lực duy trì phần mềm.
2. Cập nhật `spec.owner` trong `catalog-info.yaml`.
3. Chuyển maintainer/reviewer của thư mục docs và file cấu hình CI.
4. Cập nhật `CODEOWNERS`, lịch review và liên hệ on-call nếu có.
5. Chạy lại pipeline để xác nhận tài liệu vẫn build và publish.
6. Ghi nhận ngày chuyển giao cùng những tài liệu cần review lại.

Không để owner trỏ tới Group đã bị xóa hoặc không còn chịu trách nhiệm. Nếu Catalog không tìm thấy owner reference, người xem sẽ khó xác định ai phải xử lý nội dung lỗi thời.

## 3. Liên kết entity với nguồn TechDocs

### 3.1. Cấu trúc tối thiểu trong repository

Với tài liệu nằm cùng repository của service, cấu trúc phổ biến:

```text
payment-api/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    ├── index.md
    ├── architecture.md
    ├── api.md
    ├── configuration.md
    └── operations/
        ├── deployment.md
        └── incident-response.md
```

- `catalog-info.yaml` khai báo entity và owner.
- `mkdocs.yml` định nghĩa tên site, navigation và plugin.
- `docs/` chứa Markdown và hình ảnh.
- `docs/index.md` là entry point tối thiểu của site.

Thư mục `docs` có thể đổi tên qua cấu hình MkDocs `docs_dir`; các ví dụ trong bài dùng tên mặc định để dễ thống nhất.

### 3.2. backstage.io/techdocs-ref

Annotation `backstage.io/techdocs-ref` cho TechDocs biết nơi lấy source để build tài liệu. Với tài liệu đặt cùng repository và cùng thư mục với `catalog-info.yaml`, giá trị thường dùng là:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
```

`dir:.` biểu thị thư mục hiện tại của descriptor. Khi source docs nằm ở một vị trí khác, annotation có thể dùng location reference URL phù hợp với SCM integration, ví dụ `url:https://github.com/acme/platform-docs/tree/main/payment-api`.

Nên giữ source docs cùng repository của service khi nội dung mô tả API, cấu hình, triển khai và vận hành của chính service đó. Cách này giúp thay đổi code và tài liệu được review, merge và version cùng nhau.

### 3.3. backstage.io/techdocs-entity và techdocs-entity-path

Trong một số tổ chức, nhiều Component cùng thuộc một monorepo hoặc chia sẻ một bộ tài liệu. Khi đó, một entity có thể tham chiếu TechDocs được sở hữu bởi entity khác:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-entity: component:default/platform-handbook
```

`backstage.io/techdocs-entity` trỏ tới entity sở hữu site TechDocs bên ngoài. Cách này cho phép nhiều entity dùng chung một nguồn tài liệu mà không cần nhân bản nội dung hoặc build cùng tài liệu nhiều lần.

Entity sở hữu site cũng cần được đăng ký trong Catalog và có owner chịu trách nhiệm:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: platform-handbook
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: documentation
  lifecycle: production
  owner: group:default/platform-engineering
```

Trong ví dụ này, Platform Engineering chịu trách nhiệm cuối cùng về bộ tài liệu dùng chung. Các Component tham chiếu site bằng entity reference của platform-handbook; việc tham chiếu không làm thay đổi owner của chính Component đó.

Nếu muốn mở trực tiếp một thư mục con trong site của entity sở hữu, dùng thêm `backstage.io/techdocs-entity-path`:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-entity: component:default/platform-handbook
    backstage.io/techdocs-entity-path: /services/payment-api
```

Không khai báo `techdocs-entity` chỉ vì muốn chỉ định owner của tài liệu theo nghĩa tổ chức. Owner chịu trách nhiệm vẫn được khai báo bằng `spec.owner`; `techdocs-entity` là liên kết tới entity đang sở hữu nội dung TechDocs.

### 3.4. Phân biệt các trường liên quan

| Trường | Câu hỏi được trả lời |
| --- | --- |
| `spec.owner` | Nhóm/cá nhân nào chịu trách nhiệm cuối cùng về Component? |
| `backstage.io/techdocs-ref` | TechDocs lấy source tài liệu từ đâu? |
| `backstage.io/techdocs-entity` | Entity nào sở hữu site TechDocs được chia sẻ? |
| `backstage.io/techdocs-entity-path` | Nội dung của Component nằm ở đường dẫn nào trong site dùng chung? |
| `backstage.io/source-location` | Source code của Component nằm ở đâu? |

Các trường này không thay thế cho nhau. `source-location` nói về repository mã nguồn; `techdocs-ref` nói về nơi build tài liệu. Hai nơi có thể giống nhau hoặc khác nhau tùy cách tổ chức repository.

## 4. Tổ chức nội dung và navigation bằng MkDocs

### 4.1. Tạo mkdocs.yml

Ví dụ cấu hình:

```yaml
site_name: Payment API
site_description: Hướng dẫn phát triển, triển khai và vận hành Payment API

nav:
  - Tổng quan: index.md
  - Kiến trúc: architecture.md
  - API: api.md
  - Cấu hình: configuration.md
  - Vận hành:
      - Triển khai: operations/deployment.md
      - Xử lý sự cố: operations/incident-response.md

plugins:
  - techdocs-core
```

`techdocs-core` cung cấp cấu hình plugin cần thiết cho TechDocs. Với một số cấu hình Backstage, backend có thể tự thêm plugin này nếu thiếu; tuy nhiên khai báo tường minh trong repository giúp build local/CI nhất quán và dễ đọc.

### 4.2. Viết index.md theo nhu cầu người đọc

Trang chủ nên trả lời nhanh:

- Service này giải quyết vấn đề gì?
- Ai sở hữu và liên hệ nhóm nào?
- Bắt đầu phát triển hoặc chạy local từ đâu?
- API, dependency và kiến trúc nằm ở trang nào?
- Khi production có sự cố, runbook nào cần mở?

Ví dụ:

```markdown
# Payment API

Payment API tiếp nhận và xử lý yêu cầu thanh toán của hệ thống.

## Owner

- Team: Payments Platform
- Catalog entity: component:default/payment-api

## Bắt đầu

- [Thiết lập môi trường](configuration.md)
- [Tổng quan kiến trúc](architecture.md)
- [API contract](api.md)

## Vận hành

- [Triển khai](operations/deployment.md)
- [Xử lý sự cố](operations/incident-response.md)
```

### 4.3. Giữ navigation phản ánh luồng công việc

Navigation nên tổ chức theo nhiệm vụ người đọc: phát triển, tích hợp, triển khai, vận hành và bảo mật. Tránh tạo menu quá sâu hoặc để các file quan trọng chỉ có thể tìm thấy qua search.

Khi thêm, đổi tên hoặc xóa trang:

- Cập nhật `nav` trong `mkdocs.yml`.
- Sửa mọi liên kết nội bộ trỏ tới trang cũ.
- Kiểm tra hình ảnh, file tải xuống và snippet.
- Xác nhận trang chủ vẫn dẫn tới các hướng dẫn thường dùng.

## 5. Quy trình cập nhật tài liệu gắn với thay đổi phần mềm

### 5.1. Đưa tài liệu vào cùng pull request

Khi thay đổi code làm thay đổi cách người khác phát triển, tích hợp hoặc vận hành service, cập nhật tài liệu trong cùng pull request là cách dễ review nhất. Reviewer nhìn được code và mô tả tương ứng tại cùng một revision.

Một pull request thay đổi endpoint API nên đồng thời cập nhật:

- API reference hoặc OpenAPI definition.
- Ví dụ request/response.
- Authentication, error code và rate limit nếu thay đổi.
- Hướng dẫn consumer migration nếu có breaking change.
- Runbook/alert nếu cách vận hành hoặc chẩn đoán đã đổi.

Không cần thêm một trang mới cho mọi commit. Mục tiêu là tài liệu phản ánh hành vi, contract và quy trình mà người dùng thực sự cần biết.

### 5.2. Ma trận thay đổi và tài liệu phải xem xét

| Thay đổi phần mềm | Tài liệu cần rà soát |
| --- | --- |
| API endpoint, request/response, event schema | API reference, ví dụ tích hợp, migration guide |
| Cấu hình, biến môi trường, secret | Configuration, installation, security |
| Database schema hoặc data migration | Data model, migration, backup/restore, troubleshooting |
| Dependency, service topology, network | Architecture, dependency map, deployment |
| Container image, manifest, Helm values | Build, release, deployment, rollback |
| Alert, metric, log hoặc SLO | Monitoring, alert runbook, incident response |
| Authentication, authorization, role | Security, access setup, operational runbook |
| Thay đổi hành vi hoặc business rule | Overview, user guide, API behavior, examples |
| Deprecation hoặc removal | Deprecation notice, migration path, release notes |

Ma trận này có thể được dùng làm checklist trong pull request template. Nếu thay đổi không ảnh hưởng tài liệu, tác giả nên ghi lý do ngắn gọn để reviewer hiểu vì sao không cần cập nhật.

### 5.3. Quy trình pull request

Một quy trình chuẩn:

1. Tác giả xác định thay đổi có ảnh hưởng tài liệu nào.
2. Tác giả cập nhật Markdown, hình ảnh, `mkdocs.yml` và metadata cần thiết.
3. CI chạy lint, link check và TechDocs build.
4. Reviewer code kiểm tra hành vi phần mềm.
5. Owner hoặc documentation reviewer kiểm tra nội dung, ví dụ và hướng dẫn vận hành.
6. Pull request chỉ được merge khi các check bắt buộc đạt.
7. Khi commit được merge vào branch phát hành, pipeline publish TechDocs.
8. Owner kiểm tra trang đã publish trên Backstage và xác nhận liên kết, navigation, ảnh cùng nội dung quan trọng.

Với thay đổi khẩn cấp, có thể cập nhật runbook ngay sau khi khắc phục sự cố, nhưng cần tạo follow-up để đưa nội dung về repository và quy trình review chuẩn.

### 5.4. Dùng CODEOWNERS hoặc cơ chế review tương đương

Ví dụ `CODEOWNERS`:

```text
/docs/                         @acme/payments-platform
/docs/operations/              @acme/sre
/docs/security/                @acme/security-champions
/mkdocs.yml                    @acme/payments-platform
/catalog-info.yaml             @acme/platform-engineering
```

Đây là cú pháp minh họa cho GitHub; với GitLab, Bitbucket hoặc hệ thống khác, cấu hình approval tương ứng. Đảm bảo owner của tài liệu có thể được yêu cầu review, không chỉ một tài khoản cá nhân đã rời nhóm.

## 6. Tự động kiểm tra, build và publish TechDocs

### 6.1. Phân biệt build và publish

Quy trình CI/CD thường có các bước:

1. Checkout commit nguồn.
2. Cài `@techdocs/cli`, MkDocs và plugin phụ thuộc.
3. Validate cấu trúc và liên kết.
4. Generate static site bằng TechDocs CLI.
5. Publish site lên storage.
6. Backstage `techdocs-backend` đọc static files từ storage để TechDocs Reader hiển thị.

Trong production, kiến trúc được Backstage khuyến nghị là build docs trong CI/CD và publish vào cloud storage như S3, GCS hoặc Azure Blob Storage. `techdocs-backend` chỉ cần quyền đọc storage; CI/CD cần quyền ghi để publish.

### 6.2. Cấu hình builder và publisher

Với production build bên ngoài:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET}
```

Ví dụ trên minh họa AWS S3; cấu trúc credential và publisher chi tiết cần theo provider đang dùng. Khi `builder` là `external`, `techdocs-backend` chỉ fetch tài liệu đã được CI build/publish, không build lại khi người dùng mở trang.

Chế độ `local` phù hợp cho trải nghiệm out-of-the-box hoặc môi trường phát triển. Với hệ thống production nhiều replica, storage ngoài giúp site tồn tại độc lập với filesystem của từng pod và tránh mỗi backend instance có bản docs khác nhau.

### 6.3. Pipeline generate và publish

Các lệnh cốt lõi:

```bash
# Preview tài liệu trong môi trường giống Backstage
npx @techdocs/cli serve

# Generate site từ repository hiện tại
npx @techdocs/cli generate --no-docker --source-dir . --output-dir ./site

# Publish site cho Catalog entity
npx @techdocs/cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET" \
  --entity default/Component/payment-api \
  --directory ./site \
  --skip-if-unchanged
```

`generate` tạo static site và content hash để nhận diện nội dung. `publish --skip-if-unchanged` có thể bỏ qua upload nếu output không đổi. Entity triplet phải khớp namespace/kind/name của entity Catalog; không lấy tên hiển thị hoặc URL repository thay thế.

### 6.4. Trigger CI theo thay đổi

Pipeline có thể chạy khi:

- `docs/**` thay đổi.
- `mkdocs.yml` thay đổi.
- `catalog-info.yaml` thay đổi.
- File nguồn có ảnh hưởng tới contract hoặc quy trình mà docs mô tả thay đổi.

Nếu pipeline chỉ trigger theo `docs/**`, thay đổi API hoặc cấu hình có thể bị bỏ sót dù cần cập nhật tài liệu. Một lựa chọn an toàn là chạy TechDocs validation/build trên mọi pull request vào branch chính; publish chỉ chạy sau khi merge hoặc release.

Ví dụ GitHub Actions rút gọn:

```yaml
name: Validate and publish TechDocs

on:
  pull_request:
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
      - 'catalog-info.yaml'
      - 'src/**'
      - 'openapi/**'
      - 'config/**'
      - 'deploy/**'
      - 'helm/**'
      - '.github/workflows/**'
  push:
    branches: [main]

jobs:
  techdocs:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-node@v4
        with:
          node-version: 22

      - uses: actions/setup-python@v5
        with:
          python-version: '3.x'

      - name: Install TechDocs tools
        run: |
          npm install --global @techdocs/cli
          python -m pip install 'mkdocs-techdocs-core==1.*'

      - name: Build documentation
        run: techdocs-cli generate --no-docker --verbose

      - name: Publish documentation
        if: ${{ github.event_name == 'push' }}
        env:
          TECHDOCS_S3_BUCKET: ${{ secrets.TECHDOCS_S3_BUCKET }}
          AWS_ACCESS_KEY_ID: ${{ secrets.AWS_ACCESS_KEY_ID }}
          AWS_SECRET_ACCESS_KEY: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          AWS_REGION: ${{ secrets.AWS_REGION }}
        run: |
          techdocs-cli publish \
            --publisher-type awsS3 \
            --storage-name "$TECHDOCS_S3_BUCKET" \
            --entity default/Component/payment-api \
            --directory ./site \
            --skip-if-unchanged
```

Đây là mẫu minh họa; hãy pin phiên bản Node/Python/CLI phù hợp với toolchain đã kiểm thử trong tổ chức. Với repository dùng monorepo, chỉ định `--source-dir` tới đúng thư mục component và cấu hình entity path phù hợp. Không đưa credential publish vào job chạy cho pull request từ fork hoặc untrusted branch.

Mẫu trên minh họa cách cấp credential qua CI secrets để dễ hiểu luồng publish. Với GitHub Actions production, nên ưu tiên OIDC/workload identity để đổi identity của workflow thành credential ngắn hạn qua IAM role; giới hạn trust policy theo repository, branch hoặc environment được phê duyệt. Với CI provider khác, dùng secret manager và token ngắn hạn theo khả năng của nền tảng, tránh access key dài hạn.

### 6.5. Tách quyền build và quyền publish

CI/CD publisher cần quyền ghi vào prefix/bucket TechDocs; `techdocs-backend` chỉ cần quyền đọc. Nếu dùng storage dùng chung:

- Giới hạn CI credential vào bucket/prefix cần publish.
- Hạn chế quyền xóa nếu pipeline chỉ cần upload/update.
- Không cho frontend truy cập trực tiếp bucket private.
- Để `techdocs-backend` làm điểm đọc tài liệu qua cơ chế xác thực của Backstage.
- Xoay vòng credential và tránh in token vào log.

## 7. Quản lý chất lượng và độ mới của tài liệu

### 7.1. CI kiểm tra được gì?

CI có thể xác nhận:

- MkDocs parse được mkdocs.yml.
- Các trang được liệt kê trong nav tồn tại.
- Markdown và asset được build.
- Plugin/extension cần thiết đã cài.
- Liên kết nội bộ có thể được kiểm tra bằng công cụ link checker.
- TechDocs CLI generate được output hợp lệ.
- Publish hoàn tất và đúng entity triplet.

CI không thể tự chứng minh mọi câu hướng dẫn là đúng với hành vi thực tế. Ví dụ lệnh deployment vẫn có thể build thành công dù flag đã lỗi thời hoặc runbook chỉ sai tên dashboard. Những điểm này cần reviewer kỹ thuật và kiểm tra thực hành.

### 7.2. Xác định chu kỳ review

Đề xuất lịch review theo mức độ thay đổi:

| Loại tài liệu | Chu kỳ gợi ý | Sự kiện buộc review sớm |
| --- | --- | --- |
| API contract và integration guide | Mỗi thay đổi API; rà soát theo release | Breaking change, schema change |
| Deployment và configuration | Mỗi thay đổi pipeline/manifest/config | Thay cluster, secret, network, runtime |
| Runbook và incident response | Sau mỗi incident liên quan; review định kỳ hàng quý | Alert, SLO, dependency hoặc on-call thay đổi |
| Architecture và dependency | Khi topology thay đổi; rà soát nửa năm | Thêm/bỏ service, database, queue hoặc trust boundary |
| Onboarding/development guide | Rà soát nửa năm | Toolchain, build/test command hoặc local setup thay đổi |

Chu kỳ trên là chính sách tham khảo của tổ chức, không phải tính năng lịch tự động được TechDocs cung cấp.

### 7.3. Ghi nhận ngày review và tình trạng tài liệu

Có thể thêm phần metadata ở đầu trang hoặc một trang docs/maintenance.md:

```markdown
## Documentation maintenance

- Content owner: Payments Platform
- Reviewers: Payments Platform, SRE
- Last reviewed: 2026-11-15
- Review cadence: quarterly
- Source revision: cập nhật theo commit của repository
```

Thông tin này là quy ước nội dung do nhóm duy trì. TechDocs không tự xác nhận Last reviewed có đúng hay không. Nếu muốn dashboard freshness tự động, tổ chức cần xây dựng automation/metadata convention riêng và đối chiếu với Git history hoặc Catalog.

### 7.4. Tránh tài liệu lỗi thời

Các dấu hiệu cần kiểm tra:

- Lệnh CLI không còn tồn tại hoặc tham số đã đổi.
- Ảnh chụp giao diện không còn giống hệ thống hiện tại.
- URL dashboard, service endpoint hoặc owner group đã đổi.
- Ví dụ cấu hình chứa secret giả lập không an toàn hoặc tên môi trường cũ.
- Runbook nhắc tới alert, metric hoặc cluster đã bị xóa.
- API docs không còn khớp schema đang publish.

Đối với runbook quan trọng, nên thực hành theo lịch hoặc trong game day. Một trang build thành công nhưng không ai có thể làm theo vẫn là tài liệu chất lượng thấp.

### 7.5. Gắn tài liệu với phiên bản phần mềm

Với mô hình docs-like-code, build TechDocs từ cùng commit/tag với code giúp người đọc truy nguyên nội dung về revision đã phát hành. Trong pipeline, nên lưu commit SHA, release tag hoặc build ID trong metadata/artifact của CI để phục vụ audit.

Site TechDocs thông thường cho một entity phản ánh lần publish gần nhất của entity đó. Nếu tổ chức cần người dùng đọc tài liệu của nhiều release cũ, hãy thiết kế chiến lược version rõ ràng, chẳng hạn:

- Duy trì tài liệu versioned trong repository và navigation có liên kết tới từng release.
- Tạo entity/site riêng cho tài liệu phiên bản dài hạn.
- Dùng hệ thống documentation versioning phù hợp với engine và đã được kiểm thử với TechDocs.

Không giả định rằng chỉ tạo Git tag là Backstage tự động hiển thị bộ chọn phiên bản tài liệu. Cần kiểm tra cách publish, storage path và liên kết giữa từng release trước khi công bố quy trình versioned docs.

## 8. Vòng đời tài liệu khi service thay đổi hoặc ngừng hoạt động

### 8.1. Thay đổi lớn và breaking change

Khi API hoặc hành vi service thay đổi không tương thích:

1. Ghi rõ phiên bản/commit áp dụng thay đổi.
2. Cập nhật API reference và migration guide.
3. Nêu thời hạn hỗ trợ phiên bản cũ nếu có.
4. Cập nhật ví dụ tích hợp và runbook.
5. Thêm liên kết từ tài liệu cũ tới hướng dẫn mới.
6. Publish TechDocs sau khi thay đổi được merge/release.

Không âm thầm thay nội dung của một hướng dẫn cũ nếu người dùng vẫn cần nó để vận hành phiên bản đang chạy. Hãy phân biệt hướng dẫn cho release hiện tại và hướng dẫn migration.

### 8.2. Deprecated và retired

Khi Component chuyển sang deprecated:

- Cập nhật spec.lifecycle trong Catalog.
- Ghi cảnh báo trên trang TechDocs với ngày deprecation và mốc kết thúc hỗ trợ.
- Nêu service thay thế và đường dẫn migration.
- Giữ runbook cần thiết trong thời gian còn vận hành phiên bản cũ.
- Chuyển spec.owner nếu trách nhiệm đã được bàn giao.

Khi service đã retired:

- Xác nhận không còn consumer hoặc workload cần tài liệu.
- Lưu trữ tài liệu theo chính sách audit/retention.
- Gỡ liên kết hoặc entity khỏi trải nghiệm active khi phù hợp.
- Giữ một trang tombstone ngắn nêu trạng thái retired, ngày kết thúc và service thay thế nếu người dùng vẫn có thể tìm tới.

Không xóa repository hoặc bucket docs ngay khi xóa Component khỏi Catalog nếu tổ chức vẫn có nghĩa vụ lưu trữ hoặc cần điều tra sự cố lịch sử.

### 8.3. Tài liệu dùng chung trong monorepo

Khi một site TechDocs phục vụ nhiều Component:

- Chọn một entity làm owner của site và gán spec.owner cho entity đó.
- Dùng backstage.io/techdocs-entity để các Component khác tham chiếu site chung.
- Dùng backstage.io/techdocs-entity-path khi cần mở đúng thư mục tài liệu của Component.
- Xác định owner của từng phần nội dung trong CODEOWNERS hoặc quy trình review.
- Trigger build khi bất kỳ phần source nào của site chung thay đổi.

Một site dùng chung giảm số lần build và tránh trùng lặp nội dung, nhưng cần quy định ai duyệt thay đổi vì một pull request có thể ảnh hưởng nhiều Component.

## 9. Bảo mật và kiểm soát nguồn tài liệu

TechDocs tạo static site từ nội dung và plugin MkDocs. Do đó:

- Không đưa token, private key, password, connection string hoặc dữ liệu production nhạy cảm vào Markdown, ví dụ hay ảnh chụp màn hình.
- Dùng secret giả lập và dữ liệu đã ẩn danh trong ví dụ.
- Kiểm tra file đính kèm, ảnh và output log trước khi publish.
- Chỉ cho CI/CD ghi vào storage prefix cần thiết; techdocs-backend dùng quyền đọc.
- Không mở public bucket nếu tài liệu chứa thông tin nội bộ.
- Kiểm tra plugin/extension MkDocs trước khi cho phép dùng trong build.

TechDocs có cơ chế kiểm tra danh sách plugin và Markdown extension được phép. Plugin tùy chỉnh có thể chạy code hoặc tạo outbound request trong lúc build; chỉ mở rộng allowlist khi đã audit plugin và cấu hình của nó. Không thêm plugin lạ chỉ để sửa nhanh một lỗi render.

Quyền đọc TechDocs và quyền xem source repository cũng là hai phạm vi khác nhau. Nếu tài liệu chứa thông tin cần bảo mật, cần thiết kế access control ở Backstage/storage và repository phù hợp; không xem spec.owner như một ACL.

## 10. Troubleshooting

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Trang TechDocs không xuất hiện trong Component | Thiếu hoặc sai backstage.io/techdocs-ref | Kiểm tra annotation và location reference |
| Build báo không tìm thấy mkdocs.yml | File không nằm ở thư mục mà techdocs-ref trỏ tới | Đặt lại source directory hoặc annotation |
| Build báo thiếu docs/index.md | Chưa có entry point hoặc docs_dir sai | Tạo index.md hoặc cấu hình đúng docs_dir |
| Navigation trỏ tới trang không tồn tại | nav chưa được cập nhật sau khi đổi tên file | Sửa mkdocs.yml và kiểm tra lại link |
| Ảnh không hiển thị | Đường dẫn asset sai chữ hoa/thường hoặc không nằm trong source tree | Dùng đường dẫn tương đối và commit asset |
| CI build thành công nhưng Backstage hiển thị site cũ | Publish sai entity triplet, branch hoặc storage prefix | So sánh namespace/kind/name, commit và publisher config |
| CI publish bị AccessDenied | Credential thiếu quyền ghi hoặc sai bucket | Kiểm tra IAM và bucket/prefix |
| Backstage không đọc được site từ storage | Backend thiếu quyền đọc hoặc cấu hình publisher khác CI | Kiểm tra quyền đọc và cấu hình techdocs.publisher |
| Build local được nhưng CI thất bại | Phiên bản MkDocs/plugin hoặc dependency khác nhau | Pin toolchain và build bằng cùng image/CLI |
| Plugin MkDocs bị bỏ qua | Plugin không nằm trong allowlist TechDocs | Kiểm tra log và audit plugin trước khi cho phép |
| Docs không được cập nhật khi source code đổi | CI trigger chỉ theo docs/** | Mở rộng path trigger hoặc chạy build trên mọi PR |
| Component trỏ tới docs của entity khác | Nhầm techdocs-entity với spec.owner | Kiểm tra entity sở hữu site và owner chịu trách nhiệm |
| Owner không còn tồn tại | Group bị đổi tên/xóa mà Catalog metadata chưa cập nhật | Chuyển spec.owner sang Group hợp lệ |

Khi build lỗi, có thể preview từ root repository:

```bash
npx @techdocs/cli serve
```

Lệnh này giúp kiểm tra MkDocs và trang TechDocs trong môi trường gần với Backstage trước khi điều tra publisher/storage.

## 11. Quy trình vận hành mẫu cho DEVOPS_BACKSTAGE

Giả sử payments-platform sở hữu payment-api và nhóm SRE review runbook. Quy trình cập nhật mỗi release:

1. Developer thay đổi API hoặc cấu hình và đánh dấu tài liệu bị ảnh hưởng trong pull request.
2. Developer cập nhật trang API/configuration tương ứng cùng code.
3. CI chạy link check, TechDocs generate và kiểm tra Catalog descriptor.
4. CODEOWNERS yêu cầu payments-platform review nội dung service và SRE review phần docs/operations/.
5. Khi merge vào main, pipeline publish site cho entity default/Component/payment-api.
6. TechDocs backend đọc site từ bucket private và trả nội dung cho TechDocs Reader.
7. Owner mở trang Component trên Backstage, kiểm tra nội dung mới và xác nhận revision publish.
8. Sau release, nhóm rà soát runbook trong buổi review vận hành; nếu alert hoặc dependency đổi, mở PR cập nhật ngay.

Với monorepo chứa nhiều service, entity sở hữu bộ tài liệu dùng chung có thể là component:default/platform-handbook. Các Component khác tham chiếu bằng backstage.io/techdocs-entity, đồng thời dùng techdocs-entity-path để mở đúng phần tài liệu.

## 12. Bài tập thực hành

Một tổ chức có ba Component: payment-api, payment-worker và billing-web. Cả ba cùng thuộc System payment-platform; payment-api và payment-worker nằm trong một monorepo, còn billing-web có repository riêng.

Hãy thực hiện:

1. Chọn owner Group cho từng Component và giải thích trách nhiệm của owner.
2. Thiết kế cấu trúc docs và mkdocs.yml cho monorepo.
3. Khai báo backstage.io/techdocs-ref cho entity sở hữu site.
4. Dùng backstage.io/techdocs-entity và backstage.io/techdocs-entity-path để payment-worker tham chiếu tài liệu chung.
5. Thiết kế CODEOWNERS cho API, deployment và runbook.
6. Viết checklist pull request khi đổi endpoint API, secret hoặc Kubernetes manifest.
7. Xây dựng CI chạy TechDocs build ở pull request và publish sau merge.
8. Đề xuất chu kỳ review và cách đánh dấu tài liệu lỗi thời.
9. Mô tả cách lưu tài liệu cũ khi payment-worker được retired.

**Tiêu chí hoàn thành:** Catalog chỉ ra được nhóm chịu trách nhiệm; mỗi entity trỏ đúng site/source; thay đổi code có bước đánh giá tài liệu; CI build/publish đúng entity; reviewer phù hợp phê duyệt; tài liệu cũ có quy trình review, version và retirement.

## Tài liệu tham khảo chính thức

- [Backstage – TechDocs Overview](https://backstage.io/docs/features/techdocs/)
- [Backstage – Creating and Publishing Documentation](https://backstage.io/docs/features/techdocs/creating-and-publishing/)
- [Backstage – TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage – Configuring CI/CD to Generate and Publish TechDocs](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Backstage – TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage – TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [Backstage – Troubleshooting TechDocs](https://backstage.io/docs/features/techdocs/troubleshooting/)
- [Backstage – Well-known Catalog Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
- [Backstage – Catalog Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
