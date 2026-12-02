# Xử lý TechDocs không build, không publish hoặc trả nội dung cũ

Trong module `DEVOPS_BACKSTAGE`, TechDocs biến tài liệu nằm cùng repository với mã nguồn thành trang tài liệu gắn với Software Catalog entity. Developer có thể mở runbook, kiến trúc, hướng dẫn vận hành và tài liệu onboarding ngay từ trang service. Luồng này có nhiều thành phần: Catalog xác định entity và nguồn tài liệu; MkDocs cùng `techdocs-core` tạo site; CI hoặc TechDocs backend thực hiện build; publisher lưu artifact; TechDocs backend phục vụ file; frontend hiển thị nội dung.

Khi trang TechDocs trống, build thất bại hoặc vẫn hiển thị nội dung cũ, cần xác định lỗi xuất hiện ở bước nào. Build thành công ở máy developer không chứng minh artifact đã được publish; upload thành công không chứng minh backend đang đọc đúng bucket/prefix; Catalog entity đúng không chứng minh `backstage.io/techdocs-ref` trỏ đến đúng thư mục. Bài này cung cấp quy trình chẩn đoán từ source đến browser, cách kiểm tra từng lớp và cách khôi phục an toàn mà không làm lộ credential.

## 1. Mục tiêu chẩn đoán

Sau bài học, bạn có thể:

- Phân biệt lỗi source/catalog, MkDocs generation, publish, storage, backend serving và browser/cache.
- Xác minh entity ref và `backstage.io/techdocs-ref` trỏ đúng tài liệu.
- Build TechDocs cục bộ bằng cùng phiên bản dependency với CI.
- Đọc log để tìm lỗi MkDocs, plugin, Python package, Docker hoặc thiếu file.
- Kiểm tra publisher và quyền ghi/đọc object storage.
- Xác minh artifact mới được publish đúng entity, branch và commit.
- Điều tra trang hiển thị nội dung cũ, asset 404 hoặc navigation sai.
- Thiết kế CI publish có provenance, thứ tự chạy và quyền tối thiểu.
- Phục hồi theo từng lớp và xác nhận người dùng thực sự thấy phiên bản mới.

## 2. Hiểu luồng TechDocs trước khi điều tra

```mermaid
flowchart TD
    A[Git repository<br/>docs + mkdocs.yml] --> B[Catalog entity]
    B --> C[techdocs-ref / entityRef]
    A --> D[MkDocs + techdocs-core]
    C --> D
    D --> E[Generated site artifact]
    E --> F[Publisher<br/>local / object storage]
    F --> G[TechDocs backend]
    G --> H[TechDocs frontend]
    H --> I[Browser / CDN cache]
```

Các bước chính:

1. Repository chứa Markdown, ảnh, `mkdocs.yml` và dependency của TechDocs.
2. Software Catalog tạo entity, ví dụ `default/component/payments-api`.
3. Annotation `backstage.io/techdocs-ref` chỉ vị trí source docs của entity.
4. MkDocs đọc source và plugin `techdocs-core` để tạo static site.
5. Publisher lưu site theo entity identity vào nơi lưu trữ được cấu hình.
6. TechDocs backend đọc artifact và cung cấp nội dung cho frontend.
7. Browser hoặc CDN có thể cache một số response/static asset.

Lỗi ở một bước không nhất thiết làm các bước khác thất bại. Vì vậy, hãy kiểm tra theo thứ tự source → entity → build → publish → storage → backend → browser.

### 2.1. Phân biệt local builder và external builder

TechDocs thường có hai cách tổ chức build:

| Cách | Nơi build | Khi phù hợp | Rủi ro cần kiểm tra |
|---|---|---|---|
| Local builder | TechDocs backend tạo tài liệu theo yêu cầu hoặc theo cơ chế backend của phiên bản đang dùng | Development, thử nghiệm hoặc portal nhỏ | Backend cần runtime/build dependency; nhiều replica cần storage/cache dùng chung và capacity phù hợp |
| External builder | CI/CD tạo site rồi publish vào storage; backend chủ yếu phục vụ artifact | Production, build có kiểm soát và có provenance | Pipeline phải publish đúng entity/commit; backend và CI phải dùng cùng publisher/storage contract |

Không nhầm `techdocs.builder` với `techdocs.generator.runIn`. `builder` chọn cách TechDocs tổ chức việc build (local hay external); `generator.runIn` điều khiển nơi chạy MkDocs generator trong cấu hình có generator tương ứng (ví dụ Docker hoặc local). Tên trường và hỗ trợ cụ thể phụ thuộc phiên bản Backstage/TechDocs đang cài.

## 3. Phân loại triệu chứng ban đầu

| Triệu chứng | Lớp cần kiểm tra đầu tiên | Bằng chứng cần lấy |
|---|---|---|
| Entity không có tab/đường dẫn TechDocs | Catalog entity và frontend route | Entity kind/namespace/name, annotation, plugin route |
| Trang báo không tìm thấy tài liệu | `techdocs-ref`, build artifact và publisher | EntityRef, source path, storage lookup, backend response |
| Build thất bại | MkDocs/Python/plugin/source | Exit code, stack trace, dependency versions, missing files |
| Build thành công nhưng không có trang mới | Publish/CI artifact | Commit được build, entity được publish, upload result |
| Publish lỗi AccessDenied/403 | Publisher identity/IAM | Principal, bucket/container, object prefix, KMS permission |
| Publish thành công nhưng portal vẫn 404 | Backend storage config/identity | Backend đọc đúng bucket/prefix/region và entityRef chưa |
| Portal vẫn hiển thị nội dung cũ | CI ordering, entityRef, cache/CDN | Commit marker, artifact timestamp, response headers, publish order |
| Trang chính có nhưng ảnh/CSS lỗi | Relative links/base path/static assets | Browser network requests, generated site paths |
| Navigation/sidebar sai | `mkdocs.yml`, nav và source tree | MkDocs build output, nav entries, case-sensitive paths |

Ghi nhận thời điểm, entityRef, repository, branch, commit SHA, build ID, publisher type, storage location và URL trang lỗi trước khi thay đổi cấu hình.

## 4. Kiểm tra Catalog entity và nguồn tài liệu

### 4.1. Xác minh entity identity

Entity TechDocs được xác định bằng entity reference gồm namespace, kind và name. Ví dụ:

```text
default/component/payments-api
```

Tên repository hoặc tên Deployment không tự động quyết định entityRef. Kiểm tra entity đang được Catalog ingest có đúng `kind`, `metadata.namespace` và `metadata.name` không. Nếu entity thực tế là `payments-api-prod` nhưng pipeline publish dưới `payments-api`, artifact có thể được lưu ở một identity khác và trang entity sẽ không tìm thấy.

### 4.2. Kiểm tra `catalog-info.yaml`

Ví dụ entity Component có tài liệu nằm trong root repository:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý thanh toán
  annotations:
    backstage.io/techdocs-ref: dir: .
    github.com/project-slug: acme/payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
```

`dir: .` có nghĩa source directory được chỉ định tương đối với location/repository được Catalog xử lý theo cấu hình của Backstage. Nếu `mkdocs.yml` và tài liệu nằm trong thư mục con, hãy trỏ annotation tới đúng thư mục chứa cấu hình/source TechDocs theo layout repository. Không tự đổi annotation sang URL khác trước khi xác minh Catalog location.

Kiểm tra:

- Catalog entity đang dùng đúng repository và branch/location.
- Annotation `backstage.io/techdocs-ref` có mặt và đúng đường dẫn.
- `mkdocs.yml` nằm tại nơi TechDocs generator mong đợi.
- CI publish dùng đúng entityRef tương ứng với Catalog.
- Không có hai entity trùng identity nhưng dùng nguồn docs khác nhau.

### 4.3. Entity refresh không phải là build

Refresh Catalog có thể cập nhật metadata/annotation từ source location. Nó không nhất thiết chạy lại MkDocs hoặc publish artifact. Nếu annotation vừa thay đổi, hãy xác nhận entity đã ingest giá trị mới, sau đó kích hoạt build/publish theo pipeline. Đừng lặp refresh nhiều lần để xử lý lỗi do CI chưa publish.

## 5. Kiểm tra cấu trúc tài liệu và MkDocs

Một repository đơn giản có thể có cấu trúc:

```text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
├── requirements.txt
└── docs/
    ├── index.md
    ├── architecture.md
    ├── operations/
    │   └── runbook.md
    └── assets/
        └── architecture.png
```

Ví dụ `mkdocs.yml`:

```yaml
site_name: Payments API
site_description: Kiến trúc và vận hành Payments API
docs_dir: docs
nav:
  - Tổng quan: index.md
  - Kiến trúc: architecture.md
  - Vận hành:
      - Runbook: operations/runbook.md
plugins:
  - techdocs-core
```

File `requirements.txt` cần khai báo `mkdocs-techdocs-core` và các plugin/theme mà tài liệu thực sự sử dụng. Hãy pin version đã kiểm thử trong repository thay vì để môi trường local và CI tự cài các version mới nhất khác nhau.

### 5.1. Lỗi cấu trúc thường gặp

- Thiếu `mkdocs.yml` hoặc file đặt sai thư mục.
- `docs_dir` trỏ tới thư mục không tồn tại.
- `nav` trỏ tới file bị đổi tên hoặc sai chữ hoa/thường.
- Markdown include/import trỏ tới file ngoài build context.
- Ảnh hoặc file download dùng đường dẫn tuyệt đối không phù hợp site base path.
- Plugin được khai báo trong `mkdocs.yml` nhưng chưa cài trong `requirements.txt`.
- Phiên bản MkDocs/Python/plugin không tương thích.
- `techdocs-core` bị thiếu khỏi danh sách plugin.
- Tài liệu có cú pháp YAML/Markdown lỗi hoặc cấu hình plugin sai.

Trên Linux container, tên file phân biệt chữ hoa/thường. `Runbook.md` và `runbook.md` có thể hoạt động trên máy developer Windows nhưng fail trong CI Linux.

## 6. Reproduce lỗi build tại local hoặc CI runner

### 6.1. Kiểm tra công cụ và dependency

Trong repository docs, ghi lại version:

```bash
python --version
python -m pip --version
node --version
npx @techdocs/cli --version
```

Nếu dự án dùng Python virtual environment:

```bash
python -m venv .venv
# Linux/macOS
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Không cài package vào Python global trên runner dùng chung nếu pipeline có thể cô lập dependency. So sánh version Python, MkDocs, `mkdocs-techdocs-core`, theme và plugin giữa local với CI.

### 6.2. Chạy MkDocs strict để lộ warning

```bash
mkdocs build --strict --clean
```

`--strict` biến warning thành lỗi để phát hiện link/nav/plugin issue sớm; `--clean` xóa output cũ trước khi build. Nếu strict build fail, đọc warning đầu tiên và sửa source/config. Không tắt strict chỉ để pipeline xanh nếu warning phản ánh link hỏng hoặc tài liệu bị bỏ qua.

### 6.3. Dùng TechDocs CLI để mô phỏng generator

TechDocs CLI có thể tạo site bằng môi trường gần với TechDocs workflow. Ví dụ với CLI đã được pin trong dự án:

```bash
npx @techdocs/cli generate \
  --no-docker \
  --source-dir . \
  --output-dir ./site
```

Tùy version, CLI có thể hỗ trợ hoặc yêu cầu Docker; xem `npx @techdocs/cli generate --help` và dùng đúng chế độ mà CI đang chạy. Nếu production build bằng Docker, kiểm tra Docker daemon, image pull, filesystem mount và quyền truy cập source directory. Nếu CI build local Python, đảm bảo dependency được cài giống môi trường production pipeline.

Sau build, xác minh output có `index.html`, các trang được khai báo trong nav, asset và metadata do TechDocs generator tạo. Một thư mục `site/` cũ còn sót lại không chứng minh lần build mới thành công; dùng clean workspace hoặc xóa output trước khi chạy.

### 6.4. Phân tích log build

Đọc từ lỗi đầu tiên theo thứ tự:

1. Checkout/source path: đúng commit, đúng subdirectory và có đủ file chưa?
2. Python/MkDocs bootstrap: cài dependency thành công không?
3. Plugin loading: có import error hoặc version conflict không?
4. Config parsing: `mkdocs.yml` hợp lệ và key/plugin đúng không?
5. Nav/link resolution: file có tồn tại với đúng case không?
6. Page generation: macro/include/plugin có lỗi runtime không?
7. Output: site có được tạo mới và chứa trang mong đợi không?

Lưu exit code, log và commit SHA. Không chỉ lưu đoạn log cuối cùng vì traceback thường nêu nguyên nhân ở phía trên.

## 7. Kiểm tra cấu hình TechDocs backend

### 7.1. Ví dụ cấu hình external builder với object storage

Trong production, một mô hình phổ biến là CI build và publish; backend đọc artifact từ object storage. Ví dụ cấu hình khái niệm với S3:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_BUCKET}
      region: ${AWS_REGION}
```

Đây là phần cấu hình rút gọn; cấu trúc đầy đủ phụ thuộc phiên bản Backstage và publisher package. Dùng workload identity/role của backend để đọc object và identity riêng của CI để publish. Không commit access key vào `app-config.yaml`.

Với development local, có thể dùng publisher `local` theo cấu hình và đường dẫn hỗ trợ bởi phiên bản đang cài. Local publisher phù hợp thử nghiệm; nếu backend chạy nhiều replica hoặc nhiều node, filesystem local của từng instance có thể không được chia sẻ và gây tình trạng instance A có docs nhưng instance B trả 404.

### 7.2. Đối chiếu builder với pipeline

| Cấu hình backend | Pipeline cần làm gì? | Dấu hiệu cấu hình lệch |
|---|---|---|
| `builder: local` | Backend có môi trường generator và quyền đọc source/build | CI publish không được dùng hoặc artifact external không nằm nơi backend mong đợi |
| `builder: external` | CI build và publish artifact trước khi người dùng truy cập | Trang 404 nếu pipeline chỉ build nhưng chưa publish |

Nếu chuyển từ local sang external builder, cần triển khai pipeline publish và cấu hình publisher trước khi đổi backend. Nếu chỉ thay `builder` mà chưa có external artifact, TechDocs không tự tạo tài liệu.

### 7.3. Kiểm tra backend runtime

Kiểm tra log của TechDocs backend khi mở entity docs:

- Backend đang dùng publisher type nào?
- Bucket/container, region/endpoint và prefix có đúng môi trường không?
- EntityRef backend nhận được có đúng `default/component/payments-api` không?
- Backend có thể đọc object và metadata cần thiết không?
- Credential/role có hết hạn hoặc bị policy deny không?
- Có lỗi TLS, DNS, timeout, proxy hoặc network egress không?
- Các replica backend có cùng cấu hình và cùng quyền truy cập không?

Không gửi token, secret hoặc signed URL vào ticket/log công khai. Khi chia sẻ log, che thông tin xác thực và dữ liệu nhạy cảm.

## 8. Build thành công nhưng publish thất bại

Build và publish là hai kết quả độc lập. CI cần ghi nhận riêng:

| Stage | Bằng chứng thành công |
|---|---|
| Checkout | Commit SHA và source path đúng |
| Generate | MkDocs/TechDocs CLI exit code 0; site artifact mới được tạo |
| Validate | `index.html`, nav pages, assets và metadata tồn tại |
| Publish | Publisher trả thành công; object storage nhận artifact đúng entity |
| Verify | Backend đọc được artifact mới và portal hiển thị đúng commit |

### 8.1. Các lỗi publish phổ biến

- CI identity thiếu quyền `PutObject`/upload hoặc quyền tương đương.
- Bucket/container hoặc region sai.
- Endpoint S3-compatible yêu cầu path-style hoặc cấu hình TLS riêng.
- KMS encryption yêu cầu quyền encrypt/data key mà CI chưa có.
- Network egress/firewall chặn runner đến storage.
- Publisher type trong CLI khác backend publisher.
- `entity`/namespace/kind/name trong lệnh publish không khớp Catalog.
- Artifact directory trỏ nhầm hoặc rỗng.
- Publish bị race: job cũ hoàn tất sau job mới và ghi đè artifact mới.

### 8.2. Quyền tối thiểu cho publisher và backend

Tách hai danh tính:

| Identity | Quyền cần thiết |
|---|---|
| CI publisher | Ghi/replace object trong prefix TechDocs được phép; đọc metadata cần thiết nếu publisher yêu cầu |
| TechDocs backend | Đọc/list object trong phạm vi docs được phục vụ |
| Cleanup job (nếu có) | Xóa object cũ trong prefix được phê duyệt; tách khỏi quyền publish thông thường nếu có thể |

Với S3, policy thường cần quyền ghi object cho CI và quyền đọc object cho backend; `ListBucket`, multipart upload hoặc KMS permissions tùy publisher implementation. Giới hạn resource/prefix cụ thể. Không cấp `s3:*` trên toàn bucket/account để xử lý một lỗi AccessDenied.

Kiểm tra identity thật của process CI/backend, không chỉ identity của developer chạy lệnh local. Với Kubernetes workload, ưu tiên IAM Roles for Service Accounts/workload identity hoặc cơ chế tương đương thay vì access key tĩnh.

### 8.3. Kiểm tra lệnh publish theo đúng CLI version

TechDocs CLI có lệnh publish với các tham số publisher, storage và entity; tên/thứ tự tham số có thể khác theo phiên bản. Trước khi sửa pipeline, kiểm tra:

```bash
npx @techdocs/cli publish --help
```

Đảm bảo lệnh publish sử dụng:

- Publisher type giống backend (`awsS3`, `googleGcs`, `azureBlobStorage` hoặc loại đang cấu hình).
- Storage/bucket/container đúng môi trường.
- EntityRef chính xác, ví dụ `default/component/payments-api`.
- Thư mục output của chính lần build vừa chạy.
- Credential được inject an toàn trong job.

Không copy một lệnh publish từ dự án khác mà chưa kiểm tra CLI version và publisher config tại repository hiện tại.

## 9. Ví dụ pipeline CI cho TechDocs

Ví dụ GitHub Actions dưới đây minh họa các gate generate/validate và gọi script publish đã được repository chuẩn hóa. Script publish cần gọi TechDocs CLI version đã pin với đúng publisher/entity arguments; phần credential lấy từ OIDC/workload role hoặc secret store, không hardcode trong workflow.

```yaml
name: Publish TechDocs

on:
  push:
    branches: [main]
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
      - 'requirements.txt'
      - 'catalog-info.yaml'
      - '.github/workflows/techdocs.yml'
  workflow_dispatch:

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
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}

      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - uses: actions/setup-node@v4
        with:
          node-version: '20'

      - name: Install MkDocs dependencies
        run: |
          python -m pip install --upgrade pip
          python -m pip install -r requirements.txt

      - name: Build documentation
        run: |
          mkdocs build --strict --clean

      - name: Validate output
        run: |
          test -s site/index.html
          test -f mkdocs.yml

      - name: Configure publisher identity
        run: ./scripts/configure-techdocs-publisher-identity.sh

      - name: Publish entity docs
        env:
          TECHDOCS_ENTITY: default/component/payments-api
          TECHDOCS_COMMIT: ${{ github.sha }}
        run: ./scripts/publish-techdocs.sh
```

Đây là mẫu pipeline, không phải file có thể áp dụng nguyên trạng: `configure-techdocs-publisher-identity.sh` và `publish-techdocs.sh` phải được tạo theo cloud/provider và TechDocs CLI version của tổ chức. Nếu dùng `mkdocs build` để tạo `site/`, script publish phải publish đúng thư mục `site/`; nếu dùng TechDocs CLI generate, thống nhất output directory giữa các bước. Pin action theo commit SHA theo policy supply-chain của tổ chức thay vì chỉ dựa vào major tag.

### 9.1. Ngăn publish artifact cũ ghi đè artifact mới

Một race có thể xảy ra khi hai job chạy gần nhau:

1. Job A build commit cũ và chạy lâu.
2. Job B build commit mới, publish trước.
3. Job A kết thúc muộn và ghi đè docs mới bằng artifact cũ.

Giảm rủi ro bằng cách:

- Chỉ publish từ branch/release được chỉ định.
- Serialize publish theo entity bằng concurrency group hoặc lock.
- Trước khi publish, kiểm tra commit đang chạy còn là revision được phép phát hành.
- Ghi commit SHA, build ID và timestamp vào release artifact/metadata.
- Không cho job chạy lại từ commit cũ tự động ghi đè docs mới nếu đã có revision mới hơn.
- Giữ log/audit của từng publish để xác định artifact nào đã được upload.

`cancel-in-progress: false` trong ví dụ giữ job đang chạy không bị hủy giữa lúc publish; concurrency behavior của CI provider vẫn cần được hiểu rõ để biết pending job nào được giữ. Với hệ thống có nhiều branch, thiết kế khóa/queue và policy promotion theo branch cụ thể.

## 10. Trang TechDocs trả nội dung cũ

Khi trang vẫn hiển thị nội dung cũ, đừng bắt đầu bằng cách xóa toàn bộ bucket hoặc restart tất cả backend. Xác định artifact mới đã tới storage chưa và backend có đọc đúng entity/prefix không.

### 10.1. Kiểm tra commit thực sự được build

Đối chiếu:

- Commit SHA trong CI checkout.
- Commit SHA/branch trong build log.
- File Markdown có thay đổi trong commit đó không.
- `mkdocs.yml` và docs source có nằm trong build context không.
- EntityRef được publish.
- Timestamp/build ID của publish thành công gần nhất.

Nếu pipeline build từ `main` nhưng thay đổi nằm ở nhánh feature chưa merge, nội dung cũ là kết quả đúng. Nếu pipeline checkout đúng commit nhưng source directory sai, MkDocs có thể build một thư mục khác mà vẫn exit 0.

### 10.2. Kiểm tra đúng entity và storage

Một số lỗi mapping thường gặp:

- Entity Catalog `default/component/payments-api`, nhưng pipeline publish `default/component/payment-api`.
- CI publish namespace `production` trong khi entity ở namespace `default`.
- Frontend mở entity mới nhưng publisher vẫn ghi artifact cho entity đã đổi tên.
- Backend đọc bucket dev trong khi CI publish vào bucket prod (hoặc ngược lại).
- Nhiều Backstage environment dùng chung bucket/prefix và ghi đè lẫn nhau.

Đối chiếu entityRef từ Catalog, tham số publish, publisher config CI và publisher config backend. Không giả định bucket giống nhau chỉ vì hai môi trường có cùng tên plugin.

### 10.3. Phân biệt stale ở storage với cache

| Bằng chứng | Khả năng cao | Bước tiếp theo |
|---|---|---|
| Object storage vẫn có timestamp/ETag cũ | Publish chưa chạy, upload sai prefix hoặc upload thất bại | Kiểm tra publish log và identity |
| Storage có artifact mới nhưng backend trả nội dung cũ | Backend đọc sai prefix/region, cache backend hoặc nhiều replica cấu hình lệch | Kiểm tra backend config/log và cache behavior |
| Backend response mới nhưng browser hiển thị cũ | Browser/CDN/service worker cache hoặc URL asset cũ | Kiểm tra response headers, hard reload và CDN cache policy |
| Trang chính mới nhưng ảnh/CSS cũ hoặc 404 | Relative asset path, base URL hoặc cache key | Kiểm tra Network tab và generated site paths |

### 10.4. Xác minh cache một cách có kiểm soát

1. Mở trang bằng cửa sổ riêng tư hoặc hard reload để loại browser cache cục bộ.
2. Kiểm tra Network tab: URL, status code, response headers, `ETag`, `Last-Modified`, `Cache-Control` và response body.
3. Gọi endpoint qua cùng Backstage backend nhưng bỏ qua browser nếu có cách kiểm tra được phê duyệt.
4. So sánh response của các backend replica nếu portal chạy nhiều instance.
5. Chỉ purge CDN/cache đúng entity/path sau khi chứng minh storage/backend đã có artifact mới.

Không thêm query string ngẫu nhiên hoặc xóa toàn bộ CDN cache như giải pháp mặc định; điều đó có thể che vấn đề publish và tạo tải lớn.

## 11. Lỗi ảnh, link và navigation sau khi publish

Build có thể thành công nhưng trang con hoặc asset vẫn hỏng.

Kiểm tra:

- `nav` trỏ tới file tồn tại trong `docs_dir`.
- Relative link được tính từ trang nguồn và không đi ra ngoài docs root.
- Ảnh được lưu trong repository và đường dẫn giữ đúng case.
- Không tham chiếu file trên máy developer bằng absolute path.
- Plugin/theme không sinh URL phụ thuộc hostname local.
- Base URL/path của reverse proxy không làm sai đường dẫn static assets.
- File tải xuống có được copy vào generated site không.
- Browser không chặn mixed content hoặc request cross-origin.

Ví dụ Markdown dùng relative path:

```markdown
![Sơ đồ kiến trúc](assets/architecture.png)

[Runbook triển khai](operations/runbook.md)
```

Trong Network tab, lọc `Img`, `CSS`, `JS` và `Doc` để tìm request 404/403. Kiểm tra generated `site/` trước khi đổ lỗi cho publisher; nếu file không tồn tại trong output, lỗi nằm ở source/build/nav.

## 12. Quan sát và log cần có

Một pipeline TechDocs nên ghi nhận:

| Trường | Ý nghĩa |
|---|---|
| `entity_ref` | Entity mà tài liệu thuộc về |
| `repository` / `source_location` | Nguồn tài liệu |
| `branch` / `commit_sha` | Revision được build |
| `build_id` | Lần chạy pipeline/generator |
| `generator_version` | TechDocs CLI, MkDocs, Python và plugin versions |
| `build_status` / `build_duration` | Kết quả và thời gian generate |
| `publish_status` / `publisher_type` | Kết quả upload và đích lưu trữ |
| `artifact_timestamp` / `etag` | Dấu vết artifact được publish |
| `backend_instance` | Instance phục vụ request |
| `request_id` / `response_status` | Đối chiếu lỗi khi người dùng mở docs |

Không đưa token, secret, signed URL hoặc nội dung nhạy cảm vào metric/log. Tránh dùng `commit_sha`, request ID hoặc entityRef không giới hạn làm metric label nếu gây cardinality cao; các trường này phù hợp hơn trong structured logs/traces.

### 12.1. Alert gợi ý

- Build fail trên branch/release được chỉ định.
- Publish fail hoặc AccessDenied.
- Thời gian từ commit docs đến publish thành công vượt ngưỡng.
- Entity production không có artifact mới sau một số lần publish.
- TechDocs backend trả 5xx/404 tăng đột biến.
- Backend không đọc được storage hoặc credentials sắp hết hạn.
- Publish artifact có commit SHA cũ hơn revision đã promote.

Alert “docs stale” cần biết revision mong đợi. Nếu repository không có thay đổi tài liệu, không nên báo lỗi chỉ vì timestamp artifact cũ.

## 13. Runbook xử lý theo triệu chứng

### A. Entity không hiển thị TechDocs

1. Xác nhận entity đã ingest thành công trong Catalog.
2. Kiểm tra kind/namespace/name và `backstage.io/techdocs-ref`.
3. Xác nhận frontend có TechDocs route/plugin.
4. Kiểm tra Catalog location/repository permissions.
5. Nếu entity đúng, chuyển sang kiểm tra build/publish.

### B. Build thất bại

1. Lấy commit SHA, build ID và full log.
2. Reproduce bằng cùng Python/MkDocs/plugin versions.
3. Kiểm tra `mkdocs.yml`, `docs_dir`, `nav`, plugin và relative path.
4. Chạy `mkdocs build --strict --clean` hoặc TechDocs CLI generate.
5. Sửa source/dependency, chạy lại trên branch kiểm thử.
6. Chỉ publish khi output được tạo mới và validation pass.

### C. Build pass nhưng publish fail

1. Xác nhận output directory và entityRef.
2. Xác nhận publisher type/storage config giữa CLI và backend.
3. Kiểm tra CI principal, IAM/RBAC, bucket/prefix, region, KMS và network.
4. Thử quyền ghi bằng identity của pipeline trong môi trường kiểm thử.
5. Publish lại artifact của đúng commit sau khi policy được sửa.

### D. Publish pass nhưng portal 404

1. Đối chiếu entityRef và storage prefix.
2. Kiểm tra backend đang dùng đúng publisher, bucket/container và region.
3. Kiểm tra backend read permission, network, TLS và log.
4. So sánh các backend replica nếu cấu hình không đồng nhất.
5. Xác minh object/metadata của entity tồn tại theo layout publisher.

### E. Portal hiển thị nội dung cũ

1. Xác nhận CI build đúng commit mới.
2. Xác nhận publish đúng entity và upload thành công sau build.
3. Kiểm tra storage timestamp/ETag hoặc artifact marker.
4. Kiểm tra backend đọc đúng storage và không giữ cache cũ.
5. Kiểm tra browser/CDN cache và response headers.
6. Purge đúng path nếu cần, sau khi storage/backend đã được xác minh.

### F. Rollback

Nếu artifact mới gây lỗi render hoặc navigation:

1. Giữ lại artifact lỗi và build log để điều tra.
2. Re-publish artifact cuối cùng đã được xác minh hoặc revert docs commit qua pipeline chuẩn.
3. Không xóa bucket hoặc prefix chung.
4. Xác nhận backend phục vụ artifact rollback và browser tải đúng nội dung.
5. Ghi lại commit/ETag mới và thông báo owner của entity.

## 14. Bài thực hành: sửa lỗi TechDocs không cập nhật

Giả sử `payments-api` vừa merge thay đổi `docs/operations/runbook.md`, nhưng portal vẫn hiển thị hướng dẫn cũ.

**Bước 1 — Ghi nhận.** Lưu entityRef `default/component/payments-api`, URL trang, thời điểm merge, commit SHA và ảnh chụp nội dung cũ.

**Bước 2 — Kiểm tra Catalog.** Xác nhận entity đang trỏ tới repository `acme/payments-api`, annotation `backstage.io/techdocs-ref: dir: .` và namespace `default`.

**Bước 3 — Kiểm tra CI.** Xác nhận workflow được kích hoạt bởi path `docs/**`; checkout commit vừa merge; `mkdocs.yml` dùng `docs_dir: docs`; build output có nội dung runbook mới.

**Bước 4 — Kiểm tra publish.** Xác nhận publish job dùng entityRef chính xác, publisher type đúng và role có quyền ghi prefix của `payments-api`. Đối chiếu build ID/commit SHA với log upload.

**Bước 5 — Kiểm tra storage/backend.** Xác minh artifact mới tồn tại trong storage mà backend production đang đọc. Nếu CI publish vào bucket staging còn backend production đọc bucket production, sửa environment mapping.

**Bước 6 — Kiểm tra cache.** Nếu backend đọc nội dung mới nhưng browser cũ, kiểm tra `ETag`, `Cache-Control`, CDN và hard reload. Purge đúng entity path nếu policy yêu cầu.

**Bước 7 — Xác nhận khôi phục.** Mở lại trang entity, truy cập runbook và ảnh liên quan, đối chiếu nội dung với commit mới. Ghi release record gồm entityRef, commit, build ID, publisher và thời điểm người dùng nhìn thấy bản mới.

## 15. Những anti-pattern cần tránh

- **Refresh Catalog liên tục để ép build:** Catalog refresh metadata, không thay thế generator/publisher.
- **Chỉ nhìn build xanh:** build không chứng minh publish hoặc serving thành công.
- **Dùng builder external nhưng không có publish pipeline:** backend không có artifact để phục vụ.
- **Local publisher trên backend nhiều replica:** mỗi instance có thể thấy filesystem khác nhau.
- **Dùng chung credential toàn quyền:** tăng blast radius khi CI/backend bị xâm nhập.
- **Bỏ TLS verification:** che lỗi CA và mở nguy cơ MITM.
- **Publish nhầm entityRef:** artifact tồn tại nhưng entity cần xem không tìm thấy.
- **Publish từ branch/commit cũ:** ghi đè nội dung mới.
- **Không serialize publish:** job cũ có thể hoàn tất sau và ghi đè artifact mới.
- **Purge toàn bucket/CDN:** ảnh hưởng docs của entity khác và che nguyên nhân gốc.
- **Đưa token vào frontend/catalog metadata:** làm lộ credential.
- **Chỉ test trên Windows:** bỏ sót case-sensitive path và khác biệt container Linux.

## 16. Checklist nghiệm thu TechDocs

### Source và Catalog

- [ ] EntityRef chính xác và duy nhất.
- [ ] `backstage.io/techdocs-ref` trỏ đúng source directory.
- [ ] `mkdocs.yml`, `docs_dir`, `nav` và asset path hợp lệ.
- [ ] `techdocs-core` cùng plugin/theme được pin và cài đúng.
- [ ] Repository/branch/commit được ghi trong build record.

### Build

- [ ] Build local/CI dùng dependency version đã kiểm soát.
- [ ] `mkdocs build --strict --clean` hoặc TechDocs CLI generate pass.
- [ ] Output directory được tạo mới và có `index.html`/trang/asset cần thiết.
- [ ] Không có warning bị bỏ qua liên quan link, nav hoặc plugin.

### Publish và storage

- [ ] Builder mode phù hợp với CI/backend architecture.
- [ ] Publisher type, bucket/container, region và prefix khớp.
- [ ] CI identity chỉ có quyền ghi cần thiết; backend identity chỉ có quyền đọc cần thiết.
- [ ] Publish dùng đúng entityRef và output của build hiện tại.
- [ ] Concurrent publish không thể ghi artifact cũ đè artifact mới.
- [ ] Artifact metadata/ETag/timestamp có thể truy vết.

### Backend và browser

- [ ] Backend đọc được artifact mới từ đúng storage.
- [ ] Các replica backend có cùng config và network access.
- [ ] Entity page mở đúng docs; link, ảnh, CSS và navigation không 404.
- [ ] Cache/CDN policy phù hợp; không giữ stale content ngoài TTL mong muốn.
- [ ] Có runbook rollback và owner chịu trách nhiệm.

TechDocs chỉ thực sự cập nhật khi toàn bộ đường đi từ source đến browser hoạt động đúng. Hãy xác minh entityRef và source annotation trước, tái hiện build với dependency giống CI, kiểm tra publish bằng identity đúng, xác nhận backend đọc artifact mới rồi mới xử lý cache. Tách rõ build, publish và serving giúp tìm đúng nguyên nhân, tránh cấp quyền quá rộng hoặc xóa storage diện rộng, đồng thời bảo đảm developer nhìn thấy tài liệu đúng với commit đã phát hành.
