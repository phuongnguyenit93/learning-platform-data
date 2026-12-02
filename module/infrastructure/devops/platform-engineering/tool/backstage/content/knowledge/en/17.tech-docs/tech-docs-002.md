# Kết nối entity với tài liệu bằng techdocs-ref

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** để tạo trải nghiệm tự phục vụ cho lập trình viên. Software Catalog mô tả Component, API, Resource, System, Domain, User và Group; TechDocs cung cấp tài liệu kỹ thuật gắn với các entity đó.

Annotation `backstage.io/techdocs-ref` cho TechDocs biết nơi lấy source documentation của một entity. Khi khai báo đúng, developer có thể mở tài liệu ngay từ trang Catalog của Component, đọc hướng dẫn phát triển, kiến trúc, API, vận hành và runbook mà không phải tự tìm file trong repository.

Bài học tập trung vào:

- Hiểu vai trò của `backstage.io/techdocs-ref` trong entity descriptor.
- Chọn đúng giá trị `dir:` hoặc `url:` theo vị trí tài liệu.
- Tổ chức repository, `mkdocs.yml` và thư mục tài liệu.
- Cấu hình TechDocs builder, generator và publisher.
- Kết nối TechDocs với monorepo, tài liệu độc lập và Software Templates.
- Phân biệt `techdocs-ref` với các annotation tham chiếu tài liệu của entity khác.
- Kiểm tra, bảo mật và xử lý lỗi khi TechDocs không hiển thị.

## 2. TechDocs kết nối với Software Catalog như thế nào?

TechDocs không tự đoán tài liệu nào thuộc về Component. Catalog entity cần khai báo annotation trong `metadata.annotations`. Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  title: Payments API
  description: API xử lý giao dịch thanh toán
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
~~~

Giá trị `dir:.` cho biết source documentation nằm trong cùng thư mục với file `catalog-info.yaml`. TechDocs dùng reference này để tìm `mkdocs.yml` và các file tài liệu, sau đó build hoặc đọc site đã được publish tùy cấu hình.

Luồng tổng quát:

~~~mermaid
flowchart TD
  Entity["Catalog entity<br/>catalog-info.yaml"]
  Ref["backstage.io/techdocs-ref"]
  Prepare["Prepare source<br/>đọc repository / thư mục"]
  MkDocs["mkdocs.yml + docs/"]
  Build{"TechDocs builder"}
  Local["Local builder<br/>TechDocs backend build"]
  CI["External builder<br/>CI/CD build + publish"]
  Storage["TechDocs publisher storage"]
  Reader["TechDocs reader trong Backstage"]
  Entity --> Ref --> Prepare --> MkDocs --> Build
  Build -->|local| Local --> Storage
  Build -->|external| CI --> Storage
  Storage --> Reader
~~~

Annotation chỉ xác định source reference. Để tài liệu xuất hiện, ứng dụng vẫn cần cài và cấu hình TechDocs frontend/backend, có cấu hình build/publish phù hợp và có tài liệu hợp lệ.

## 3. Cấu trúc repository được khuyến nghị

TechDocs theo triết lý **Docs Like Code**: tài liệu được viết, review, version và phát hành cùng source code của phần mềm. Với phần lớn Component, nên đặt `catalog-info.yaml`, `mkdocs.yml` và thư mục tài liệu ở cùng một thư mục:

~~~text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   ├── index.md
│   ├── architecture.md
│   ├── development.md
│   └── operations/
│       ├── deployment.md
│       └── runbook.md
├── src/
└── tests/
~~~

Với cấu trúc này:

- `catalog-info.yaml` định nghĩa entity và annotation TechDocs.
- `mkdocs.yml` định nghĩa site name, navigation, theme và plugin.
- `docs/` chứa Markdown được chuyển thành website tài liệu.
- `src/` và `tests/` chứa source code và kiểm thử của Component.

File `docs/index.md` là trang bắt đầu tối thiểu. Có thể chia tài liệu theo nhiệm vụ để người đọc nhanh chóng tìm thấy hướng dẫn phù hợp:

| Tài liệu | Nội dung nên có |
| --- | --- |
| Overview | Mục đích, phạm vi, owner, dependency và trạng thái |
| Architecture | Sơ đồ, thành phần, luồng dữ liệu và quyết định thiết kế |
| Development | Setup local, build, test, debug và coding convention |
| API | Cách gọi API, authentication, contract và ví dụ |
| Deployment | Quy trình release, cấu hình môi trường và rollback |
| Operations | Dashboard, alert, troubleshooting, incident và runbook |

Không nhất thiết mọi Component phải có tất cả trang. Tạo navigation phản ánh cách developer sử dụng phần mềm và duy trì nội dung cùng code.

## 4. Khai báo `backstage.io/techdocs-ref`

Annotation có hai dạng reference thường gặp:

- `dir:` — source tài liệu nằm trong một thư mục được tải về cùng location chứa entity descriptor.
- `url:` — source tài liệu được đọc từ một URL của hệ thống quản lý mã nguồn được hỗ trợ.

### 4.1. `dir:.` — tài liệu ở cùng thư mục với descriptor

Đây là cách được khuyến nghị trong hầu hết trường hợp:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

TechDocs tìm `mkdocs.yml` cùng cấp với `catalog-info.yaml`; nội dung tài liệu thường nằm trong `docs/` theo cấu hình MkDocs.

### 4.2. `dir:./sub-folder` — tài liệu nằm trong thư mục con

Nếu repository muốn giữ root gọn hoặc có nhiều phần mềm trong một monorepo, có thể đặt tài liệu trong thư mục con:

~~~text
platform/
├── catalog-info.yaml
└── service-docs/
    ├── mkdocs.yml
    └── docs/
        └── index.md
~~~

Annotation:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:./service-docs
~~~

Thư mục được chỉ định phải chứa file cấu hình MkDocs và nguồn docs theo cấu hình của site. Đường dẫn tương đối được tính từ vị trí của entity descriptor/location theo cơ chế URL Reader của Catalog và TechDocs; hãy xác minh bằng cấu trúc repository thực tế.

### 4.3. `url:` — tài liệu nằm ở repository hoặc location khác

Nếu tài liệu không nằm cùng nơi với `catalog-info.yaml`, dùng URL reference. Cấu trúc URL phụ thuộc nhà cung cấp SCM:

| SCM | Ví dụ URL reference |
| --- | --- |
| GitHub | `url:https://github.com/acme/platform-docs/tree/main/payments/` |
| GitLab | `url:https://gitlab.example.com/acme/platform-docs` |
| Bitbucket | `url:https://bitbucket.example.com/PLAT/platform-docs/src/main/payments/` |
| Azure DevOps | `url:https://dev.azure.com/acme/Commerce/_git/platform-docs` |

Ví dụ trong descriptor:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: url:https://github.com/acme/platform-docs/tree/main/payments/
~~~

Với subdirectory trong repository, giữ dấu `/` ở cuối URL để các đường dẫn tương đối được phân giải nhất quán. Cấu trúc URL thực tế cần khớp host và định dạng mà URL Reader/provider hỗ trợ.

### 4.4. Chọn reference phù hợp

| Tình huống | Reference nên dùng |
| --- | --- |
| Docs cùng root với `catalog-info.yaml` | `dir:.` |
| Docs nằm trong subdirectory cạnh descriptor | `dir:./sub-folder` |
| Docs được quản lý ở repository khác | `url:<SCM source URL>` |
| Một Component trong monorepo có thư mục docs riêng | `dir:./path/to/component-docs` nếu descriptor và URL Reader cùng location hỗ trợ đường dẫn đó |
| Site tài liệu độc lập không gắn với source code Component | Tạo entity documentation riêng và khai báo reference cho entity đó |

Không dùng URL tới trang TechDocs đã render làm `techdocs-ref`. Reference này trỏ tới **source documentation**, không phải URL của website đã publish.

### 4.5. Repository private và quyền đọc source

Annotation không chứa credential và cũng không cấp quyền đọc repository. Nếu source nằm trong repository private:

- Với local builder, TechDocs backend cần đọc source thông qua SCM integration/URL Reader được cấu hình ở Backstage.
- Với external builder, CI runner cần quyền checkout/đọc repository.
- Với publisher, CI runner cần quyền ghi vào storage; TechDocs backend cần quyền đọc site đã publish.

Ba quyền này có thể thuộc ba principal/runtime khác nhau. Không nhúng PAT, app private key hoặc token vào `techdocs-ref`, URL repository hay `mkdocs.yml`. Dùng SCM integration và secret manager của CI/runtime.

## 5. Tạo `mkdocs.yml` và nội dung docs

Ví dụ cấu hình MkDocs tối thiểu:

~~~yaml
site_name: Payments API
site_description: Tài liệu phát triển và vận hành Payments API
nav:
  - Overview: index.md
  - Architecture: architecture.md
  - Development: development.md
  - Operations:
      - Deployment: operations/deployment.md
      - Runbook: operations/runbook.md
plugins:
  - techdocs-core
~~~

Ví dụ `docs/index.md`:

~~~markdown
# Payments API

Payments API tiếp nhận và xử lý giao dịch thanh toán của nền tảng Commerce.

## Bắt đầu

- Đọc [kiến trúc](architecture.md).
- Làm theo [hướng dẫn phát triển](development.md).
- Xem [runbook](operations/runbook.md) khi vận hành.
~~~

Các lưu ý:

- Đường dẫn trong `nav` tương đối với thư mục tài liệu `docs_dir` của MkDocs.
- `docs_dir` mặc định thường là `docs`; nếu đổi tên, cập nhật `mkdocs.yml`.
- Plugin `techdocs-core` cung cấp cấu hình/extension phù hợp cho TechDocs.
- Có thể dùng theme và Markdown extensions được TechDocs cho phép.
- Khi dùng plugin hoặc extension bổ sung, kiểm tra allowlist/sanitizer và cấu hình generator của TechDocs.

TechDocs có thể tự bổ sung `techdocs-core` nếu thiếu theo cấu hình mặc định, nhưng khai báo rõ ràng trong `mkdocs.yml` giúp repository dễ hiểu và nhất quán.

## 6. Cấu hình TechDocs backend: builder, generator và publisher

Ba cấu hình quan trọng:

| Thành phần | Trách nhiệm | Giá trị thường gặp |
| --- | --- | --- |
| `techdocs.builder` | Quyết định nơi build tài liệu | `local`, `external` |
| `techdocs.generator` | Công cụ/môi trường build | MkDocs, Docker hoặc local runtime |
| `techdocs.publisher` | Nơi lưu site đã build | Local filesystem, GCS, S3, Azure Blob Storage |

Các publisher type được hỗ trợ phổ biến gồm `local`, `googleGcs`, `awsS3` và `azureBlobStorage`. Hãy chọn một storage dùng được từ cả CI runner (khi builder external) và TechDocs backend; quyền đọc/ghi cần được cấp cho đúng runtime.

### 6.1. Basic setup: backend build tài liệu

Ví dụ:

~~~yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
  publisher:
    type: 'local'
~~~

Khi người dùng mở trang TechDocs, backend có thể lấy source theo `techdocs-ref`, chạy generator, publish kết quả và phục vụ trang tài liệu. Cấu hình này thuận tiện để phát triển hoặc thử nghiệm ban đầu.

Nếu Backstage chạy trong container, generator dùng Docker có thể tạo tình huống Docker-in-Docker. Có thể cân nhắc `generator.runIn: local` nếu runtime đã cài đầy đủ MkDocs và dependency tương ứng.

### 6.2. Recommended setup: CI/CD build và publish

Trong môi trường production, cách triển khai được khuyến nghị là build tài liệu trong CI/CD của repository rồi publish site lên external storage. Backstage đọc site đã publish và đóng vai trò phục vụ/hiển thị.

Ví dụ cấu hình backend:

~~~yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: backstage-techdocs
      region: ap-southeast-1
~~~

Ví dụ chỉ minh họa cấu trúc publisher; cấu hình credential, bucket, encryption, endpoint và quyền IAM cần theo môi trường AWS của tổ chức. Với GCS hoặc Azure Blob Storage, dùng publisher tương ứng theo tài liệu.

Trong mô hình external:

- CI/CD chuẩn bị source, chạy TechDocs CLI/generator và publish site.
- TechDocs backend không tự build tài liệu khi người dùng mở trang.
- `backstage.io/techdocs-ref` vẫn nên có trong descriptor để thể hiện entity có TechDocs và giữ thông tin source cho các luồng build phù hợp.
- Với external builder mặc định, backend không dùng giá trị annotation này để tải source và build tại thời điểm người dùng mở trang; CI/CD chịu trách nhiệm chuẩn bị source, build và publish.
- Nếu pipeline chưa publish site, trang TechDocs có thể không tìm thấy tài liệu trong storage.

### 6.3. So sánh Basic và Recommended

| Tiêu chí | Basic/local builder | Recommended/external builder |
| --- | --- | --- |
| Nơi build | TechDocs backend | CI/CD của repository |
| Thời điểm build | Khi backend xử lý yêu cầu/refresh theo cơ chế TechDocs | Theo pipeline, commit hoặc trigger |
| Tài nguyên build | Tải lên Backstage backend/runtime | Phân tán theo CI runner |
| Storage | Có thể local trong thử nghiệm | Thường external storage dùng chung |
| Khả năng mở rộng | Phù hợp quy mô nhỏ/dev | Phù hợp production và nhiều repository |
| Trách nhiệm cập nhật | Backend thực hiện build | Repository owner duy trì pipeline |

Không chuyển sang `builder: external` trước khi pipeline của các repository đã publish site và backend được cấu hình đọc đúng storage.

## 7. Tích hợp TechDocs vào Software Template

Một Software Template tốt nên sinh sẵn cấu trúc TechDocs để Component mới có tài liệu ngay từ ngày đầu.

Skeleton:

~~~text
skeleton/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    └── index.md
~~~

`catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.component_id }}
  title: ${{ values.title }}
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
~~~

`mkdocs.yml`:

~~~yaml
site_name: ${{ values.title }}
site_description: Tài liệu kỹ thuật của ${{ values.component_id }}
nav:
  - Overview: index.md
  - Development: development.md
  - Operations: operations.md
plugins:
  - techdocs-core
~~~

`docs/index.md`:

~~~markdown
# ${{ values.title }}

Tài liệu cho Component ${{ values.component_id }}.

## Bắt đầu

Mô tả mục đích, cách chạy local và nơi tìm hỗ trợ.
~~~

Template nên truyền các giá trị nhất quán vào skeleton và validate các field như component ID, title và owner. Sau khi publish repository và đăng ký entity, TechDocs có thể tìm source dựa trên `dir:.`.

Nếu tổ chức dùng external builder, template cũng cần tạo hoặc tham chiếu pipeline publish TechDocs. Chỉ tạo `mkdocs.yml` và annotation chưa đủ để có site trong external storage.

## 8. Tài liệu độc lập và dùng chung tài liệu của entity cha

### 8.1. Standalone documentation entity

Không phải mọi bộ tài liệu đều thuộc về một Component có source code riêng. Ví dụ onboarding guide, platform standards hoặc hướng dẫn quy trình chung có thể được mô hình hóa thành một entity documentation:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: platform-onboarding
  namespace: default
  title: Platform Onboarding
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: documentation
  lifecycle: production
  owner: group:default/platform-engineering
~~~

Repository của tài liệu vẫn cần `mkdocs.yml` và thư mục docs. Đăng ký entity vào Catalog để người dùng có thể tìm tài liệu như một thành phần độc lập.

### 8.2. Dùng TechDocs của entity khác

Một entity con có thể trỏ tới tài liệu TechDocs của entity cha thông qua annotation `backstage.io/techdocs-entity`. Ví dụ, một số Component trong System muốn dùng chung tài liệu kiến trúc do System quản lý:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce-platform
  namespace: commerce
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  owner: group:commerce/platform-team
~~~

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  annotations:
    backstage.io/techdocs-entity: system:commerce/commerce-platform
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
  system: system:commerce/commerce-platform
~~~

Ở đây `techdocs-entity` chỉ tới entity sở hữu site TechDocs. Nó khác với `techdocs-ref`, vốn chỉ nguồn tài liệu để build cho chính entity. Dùng cách này khi muốn nhiều entity chia sẻ một bộ tài liệu có owner và vòng đời rõ ràng.

### 8.3. Deep link tới một trang trong TechDocs

Annotation `backstage.io/techdocs-entity-path` có thể dùng cùng `techdocs-entity` để mở sâu vào một đường dẫn tài liệu cụ thể của entity được tham chiếu. Điều này hữu ích khi Component con muốn đưa người dùng tới đúng phần tài liệu liên quan trong site của System cha.

Ví dụ:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-entity: system:commerce/commerce-platform
    backstage.io/techdocs-entity-path: /payments/overview
~~~

Đường dẫn phải khớp cấu trúc site đã publish. Kiểm tra hành vi deep link với phiên bản TechDocs frontend đang dùng.

## 9. Liên kết repository và nút chỉnh sửa tài liệu

TechDocs có thể hiển thị liên kết để người dùng mở source hoặc đề xuất chỉnh sửa tài liệu, tùy SCM provider và cấu hình. Trong `mkdocs.yml`, có thể khai báo:

~~~yaml
repo_url: https://github.com/acme/payments-api
edit_uri: edit/main/docs/
~~~

`repo_url` chỉ tới repository; `edit_uri` chỉ đường dẫn chỉnh sửa tương ứng với cấu trúc SCM và branch. Hãy xác minh URL edit thực tế với provider, branch protection và quyền của người dùng.

Với host SCM không thuộc các provider được nhận diện tự động, có thể cần cấu hình integration tương ứng trong `app-config.yaml`. Không đưa token hoặc credential vào `repo_url`/ `edit_uri`.

## 10. Bảo mật và kiểm soát nội dung TechDocs

TechDocs render tài liệu thành nội dung web. Source Markdown và cấu hình MkDocs cần được review như code:

- Không commit password, token, private key hoặc dữ liệu production nhạy cảm vào docs.
- Kiểm soát ai có quyền đọc repository và TechDocs storage.
- Review plugin MkDocs/extension bổ sung trước khi đưa vào generator.
- Chỉ cho phép iframe từ host đáng tin cậy bằng cấu hình sanitizer khi thực sự cần.
- Không nới lỏng HTML sanitizer hoặc allowed URI protocol chỉ để làm một trang render được.
- Không để tài liệu chứa URL quản trị hoặc thao tác nhạy cảm mà không mô tả quyền cần có.
- Tách nội dung public/internal/restricted theo khả năng phân quyền của nguồn và kiến trúc Backstage; không giả định việc ẩn tab là cơ chế bảo vệ dữ liệu.

TechDocs dùng cơ chế sanitize HTML để giảm nguy cơ XSS. Nếu cho phép iframe, custom elements hoặc URI protocol bổ sung, hãy giới hạn allowlist theo host/tag/attribute cần thiết và đánh giá nguồn nội dung.

Ví dụ chỉ cho phép iframe từ một host được tổ chức phê duyệt:

~~~yaml
techdocs:
  sanitizer:
    allowedIframeHosts:
      - diagrams.example.com
~~~

TechDocs dùng DOMPurify để sanitize HTML trước khi hiển thị. Không mở rộng `allowedIframeHosts`, custom element hoặc URI protocol thành wildcard; chỉ thêm host/protocol thật sự cần cho tài liệu.

## 11. Kiểm tra và chẩn đoán TechDocs

### Checklist theo thứ tự

1. Entity đã được Catalog ingest và có đúng kind/namespace/name chưa?
2. Annotation `backstage.io/techdocs-ref` có nằm trong `metadata.annotations` không?
3. Giá trị `dir:`/`url:` có trỏ tới thư mục chứa `mkdocs.yml` không?
4. Source location có thể truy cập từ backend/CI runner không?
5. Có file `mkdocs.yml` và ít nhất một trang Markdown không?
6. Navigation path và `docs_dir` có đúng không?
7. Generator có cài engine/plugin cần thiết không?
8. Builder đang là `local` hay `external`; pipeline đã publish chưa?
9. Publisher có quyền ghi/đọc storage và entity path đúng không?
10. Frontend TechDocs reader có được cài và cấu hình không?

### Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không có tab Docs | Thiếu annotation, TechDocs frontend chưa cài hoặc entity chưa refresh | Kiểm tra entity metadata và frontend plugin |
| Không tìm thấy source | Sai `dir:`/`url:`, path hoặc quyền SCM | Kiểm tra vị trí descriptor, host, branch và SCM integration |
| Không tìm thấy `mkdocs.yml` | Reference trỏ nhầm thư mục | Đặt reference tới thư mục chứa cấu hình MkDocs |
| Build thất bại | MkDocs YAML, Markdown, plugin hoặc extension lỗi | Xem generator log và kiểm tra cấu hình |
| Link trong navigation trả 404 | Sai đường dẫn hoặc file không tồn tại | Đối chiếu `nav` với file trong `docs_dir` |
| Trang trắng với external builder | CI chưa publish hoặc publisher/storage sai | Kiểm tra pipeline, bucket/object path và quyền |
| Local builder không chạy trong container | Generator cần Docker nhưng runtime không hỗ trợ | Cấu hình local generator hoặc cung cấp Docker runtime phù hợp |
| Tài liệu không cập nhật | Site chưa được build/publish lại hoặc cache chưa refresh | Kiểm tra commit, pipeline và storage metadata |
| Entity con không dùng docs của entity cha | `techdocs-entity` sai reference hoặc entity cha không có site | Kiểm tra entity ref, namespace và TechDocs site của entity cha |
| Edit link sai | `repo_url` hoặc `edit_uri` không khớp SCM/branch | Cập nhật MkDocs config và xác minh link |

### Tạo và publish bằng TechDocs CLI

Trong pipeline, TechDocs CLI có thể được dùng để tạo và publish site theo hướng dẫn triển khai của tổ chức. Một luồng khái niệm:

~~~sh
techdocs-cli generate --no-docker --source-dir . --output-dir ./site
techdocs-cli publish --publisher-type awsS3 --storage-name backstage-techdocs --entity commerce/Component/payments-api --directory ./site
~~~

Đây là ví dụ minh họa; flags và publisher credentials phải được xác minh theo phiên bản `@techdocs/cli` và publisher đang dùng. Giá trị `--entity` theo thứ tự `namespace/kind/name`, phân biệt chữ hoa/thường; với ví dụ này là `commerce/Component/payments-api`. Pipeline cần cung cấp SCM context, storage credentials và entity reference chính xác. Không ghi secret trực tiếp vào command line nếu CI log có thể lưu lại; ưu tiên secret store và cơ chế credential của runner.

## 12. Bài tập thực hành

**Tình huống:** Nhóm Commerce có repository `payments-api`. Họ muốn tài liệu được quản lý cùng source code, hiển thị trong trang Component và được build trong CI/CD.

**Yêu cầu:**

1. Tạo `catalog-info.yaml` cho Component và khai báo `backstage.io/techdocs-ref: dir:.`.
2. Tạo `mkdocs.yml` với navigation Overview, Architecture, Development và Operations.
3. Tạo `docs/index.md` cùng các trang được tham chiếu trong navigation.
4. Xác minh cấu trúc repository có `catalog-info.yaml`, `mkdocs.yml` và `docs/` cùng cấp.
5. Cấu hình TechDocs backend ở chế độ external và publisher storage phù hợp.
6. Tạo CI workflow chạy TechDocs CLI và publish site theo entity reference.
7. Xác minh TechDocs reader mở được trang của `component:commerce/payments-api`.
8. Thử một thay đổi Markdown, chạy pipeline và kiểm tra nội dung mới xuất hiện.
9. Tạo một entity tài liệu độc lập cho Platform Onboarding hoặc cho Component dùng chung docs của System cha.
10. Kiểm tra quyền SCM/storage và bảo đảm không có secret trong tài liệu hoặc log.

**Tiêu chí hoàn thành:** Catalog entity có annotation hợp lệ; TechDocs tìm được source; MkDocs build thành công; pipeline publish site vào storage; trang TechDocs hiển thị đúng nội dung và cập nhật sau commit mới.

## 13. Checklist trước production

- [ ] Mỗi entity cần TechDocs có `backstage.io/techdocs-ref` hợp lệ.
- [ ] `dir:` trỏ tới đúng thư mục chứa `mkdocs.yml`; `url:` dùng định dạng SCM được hỗ trợ.
- [ ] `mkdocs.yml` và `docs/` được quản lý cùng repository hoặc location có owner rõ.
- [ ] Navigation không tham chiếu file không tồn tại.
- [ ] TechDocs frontend và backend đã được cài/cấu hình.
- [ ] Builder mode phù hợp với cách build của tổ chức.
- [ ] External builder có CI/CD publish pipeline cho từng repository.
- [ ] Publisher storage có quyền đọc/ghi, backup và retention phù hợp.
- [ ] Entity reference trong publish command đúng namespace/kind/name.
- [ ] Template mới sinh sẵn TechDocs skeleton nếu cần.
- [ ] Entity dùng chung docs có `techdocs-entity` và deep link phù hợp.
- [ ] `repo_url`/`edit_uri` đúng branch và SCM provider.
- [ ] Nội dung không chứa secret hoặc dữ liệu nhạy cảm.
- [ ] Sanitizer/iframe/extension allowlist được giới hạn.
- [ ] Có kiểm tra build, publish và cập nhật tài liệu trong CI.

## 14. Ghi nhớ

`backstage.io/techdocs-ref` là cầu nối giữa Catalog entity và **source documentation**. Dùng `dir:.` khi tài liệu nằm cùng thư mục với `catalog-info.yaml`; dùng `dir:./sub-folder` cho thư mục con; dùng `url:` khi source nằm ở repository/location khác theo định dạng SCM được hỗ trợ. Thư mục nguồn cần `mkdocs.yml` và nội dung Markdown. TechDocs có thể build trong backend với local builder hoặc build/publish từ CI/CD với external builder. Khi nắm rõ source reference, generator, publisher và entity relation, DEVOPS_BACKSTAGE có thể đưa tài liệu kỹ thuật tới đúng Component, System và người sở hữu.

## Tài liệu tham khảo

- [Backstage — Creating and Publishing Documentation](https://backstage.io/docs/features/techdocs/creating-and-publishing/)
- [Backstage — TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/)
- [Backstage — TechDocs Getting Started](https://backstage.io/docs/features/techdocs/getting-started/)
- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [Backstage — TechDocs FAQ](https://backstage.io/docs/features/techdocs/faqs/)
