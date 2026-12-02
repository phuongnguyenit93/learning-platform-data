# Tạo tài liệu trong môi trường phát triển và đọc qua TechDocs Reader

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích cách TechDocs áp dụng mô hình docs-like-code trong Backstage.
- Tạo cấu trúc tài liệu tối thiểu bằng Markdown, `mkdocs.yml` và `docs/index.md`.
- Khai báo `backstage.io/techdocs-ref` để liên kết tài liệu với Catalog entity.
- Dùng `@techdocs/cli` để preview tài liệu trong môi trường phát triển.
- Phân biệt vai trò của documentation engine, TechDocs backend, publisher và TechDocs Reader.
- Mở tài liệu của Component từ trang entity trong Backstage.
- Phân biệt cách build local phục vụ phát triển với cách build/publish qua CI/CD.
- Chẩn đoán các lỗi phổ biến khi tài liệu không xuất hiện hoặc Reader không tải được nội dung.

## 1. TechDocs đưa tài liệu kỹ thuật vào developer portal

Trong một dự án phần mềm, tài liệu thường nằm rải rác ở wiki, ổ đĩa cá nhân, trang nội bộ hoặc trong repository. Khi mã nguồn thay đổi, tài liệu ở nơi khác dễ bị quên cập nhật. Lập trình viên phải tự tìm đúng trang, kiểm tra phiên bản và xác định tài liệu có thuộc service đang làm việc hay không.

**TechDocs** giải quyết vấn đề này bằng mô hình **docs-like-code**: tài liệu được viết bằng Markdown và lưu cùng repository của phần mềm. Nhóm phát triển review thay đổi tài liệu bằng Git, pull request và quy trình CI/CD giống như khi review mã nguồn. Backstage tạo website tài liệu từ các file đó và hiển thị ngay trong trang Catalog entity.

Với module **DEVOPS_BACKSTAGE**, TechDocs kết nối ba phần của trải nghiệm developer portal:

- **Software Catalog** xác định Component, owner và vị trí nguồn tài liệu.
- **Repository** lưu Markdown, cấu hình MkDocs và lịch sử thay đổi.
- **TechDocs Reader** hiển thị website tài liệu trong giao diện Backstage.

Lập trình viên có thể mở một Component trong Catalog, chọn tab TechDocs và đọc tài liệu gắn với service đó. Họ không cần nhớ một URL wiki riêng hoặc tìm tài liệu trong một hệ thống không liên kết với metadata ownership.

## 2. Các thành phần của một TechDocs site

Với cấu hình MkDocs mặc định, một Component cần ba thành phần cơ bản:

| Thành phần | Vai trò |
| --- | --- |
| `mkdocs.yml` | Khai báo tên site, cấu trúc navigation và cấu hình MkDocs |
| `docs/` | Thư mục chứa các trang Markdown và tài nguyên của tài liệu |
| `docs/index.md` | Trang bắt đầu của site |

Một repository tối thiểu có dạng:

~~~text
orders-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   ├── index.md
│   ├── getting-started.md
│   ├── architecture.md
│   └── operations/
│       └── troubleshooting.md
├── src/
└── ...
~~~

Tên thư mục `docs` là quy ước phổ biến, không phải bắt buộc. Có thể đổi thư mục tài liệu bằng cấu hình `docs_dir` trong `mkdocs.yml`. Dù dùng cấu trúc nào, các đường dẫn trong navigation phải khớp với vị trí file thực tế.

Tài liệu nên nằm gần mã nguồn mà nó mô tả. Ví dụ:

- Hướng dẫn bắt đầu và chạy service.
- Sơ đồ kiến trúc, dependency và luồng dữ liệu.
- API contract và ví dụ tích hợp.
- Quy trình deploy, rollback, backup và vận hành.
- Cách xử lý lỗi và liên hệ owner.

## 3. Khai báo cấu hình MkDocs

Tạo file `mkdocs.yml` ở root của repository:

~~~yaml
site_name: Orders API
site_description: Tài liệu phát triển và vận hành Orders API

nav:
  - Tổng quan: index.md
  - Bắt đầu: getting-started.md
  - Kiến trúc: architecture.md
  - Vận hành:
      - Xử lý sự cố: operations/troubleshooting.md

plugins:
  - techdocs-core
~~~

Các trường cần hiểu:

- `site_name`: tên website tài liệu.
- `site_description`: mô tả ngắn về site.
- `nav`: cây điều hướng hiển thị trong Reader.
- `plugins`: các plugin MkDocs được dùng khi build.
- `techdocs-core`: plugin tích hợp các tính năng và cấu hình phù hợp với TechDocs.

Trong một số cấu hình Backstage, TechDocs tự động thêm plugin `techdocs-core` khi thiếu. Khai báo tường minh trong repository giúp người đọc hiểu site được chuẩn bị cho TechDocs và giúp cấu hình dễ dự đoán hơn.

### 3.1. Tạo trang bắt đầu

Tạo file `docs/index.md`:

~~~markdown
# Orders API

Orders API tiếp nhận và quản lý vòng đời đơn hàng.

## Nội dung tài liệu

- [Bắt đầu phát triển](getting-started.md)
- [Kiến trúc hệ thống](architecture.md)
- [Xử lý sự cố](operations/troubleshooting.md)

## Owner

Nhóm Payments Platform chịu trách nhiệm phát triển và vận hành service.
~~~

Tạo thêm file `docs/getting-started.md`:

~~~markdown
# Bắt đầu phát triển

## Yêu cầu

- Node.js theo phiên bản dự án quy định
- Quyền truy cập repository
- Các biến môi trường dành cho môi trường phát triển

## Chạy service

1. Cài dependencies.
2. Chuẩn bị cấu hình local.
3. Chạy lệnh phát triển của dự án.
4. Gọi health endpoint để xác nhận service hoạt động.

## Kiểm thử

Chạy unit test và integration test theo hướng dẫn trong repository.
~~~

Navigation trong `mkdocs.yml` và liên kết Markdown cần trỏ tới đúng file. MkDocs sẽ báo lỗi nếu một trang được khai báo trong navigation nhưng không tồn tại.

### 3.2. Tổ chức tài liệu theo nhu cầu người đọc

Một cấu trúc tài liệu dễ dùng thường bắt đầu bằng những câu hỏi mà người đọc cần giải quyết:

| Nhóm nội dung | Câu hỏi của người đọc |
| --- | --- |
| Overview | Service này làm gì? Ai sở hữu? |
| Getting started | Tôi cần gì để chạy service? |
| Architecture | Các thành phần giao tiếp với nhau ra sao? |
| Development | Tôi thay đổi và kiểm thử mã nguồn thế nào? |
| Deployment | Làm sao đưa phiên bản mới lên môi trường? |
| Operations | Làm sao theo dõi, xử lý lỗi và khôi phục? |

Không nên biến `index.md` thành một danh sách link dài mà không có mô tả. Trang đầu cần cho người đọc biết service giải quyết vấn đề gì, bắt đầu ở đâu và tìm trợ giúp từ nhóm nào.

## 4. Liên kết TechDocs với Software Catalog entity

TechDocs cần biết tài liệu thuộc về entity nào và lấy source files ở đâu. Với Component có `catalog-info.yaml` ở root của repository, thêm annotation:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: Service quản lý vòng đời đơn hàng
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-platform
~~~

`backstage.io/techdocs-ref` là annotation xác định vị trí nguồn tài liệu mà TechDocs dùng để tải về và tạo site.

Với giá trị `dir:.`, nguồn tài liệu nằm trong cùng repository với file Catalog descriptor, bắt đầu từ thư mục hiện tại. Đây là cách đơn giản cho docs-like-code vì mã nguồn, metadata và tài liệu cùng được version control.

Một số dạng tham chiếu nguồn khác có thể dùng URL hoặc location phù hợp với source provider. Khi repository nằm trên SCM riêng tư, Catalog và TechDocs backend cần được cấu hình integration/credential đủ quyền đọc repository.

### 4.1. Annotation khác với Catalog location

Hai cấu hình này giải quyết hai việc khác nhau:

- Catalog location giúp Backstage tìm và ingest entity descriptor như `catalog-info.yaml`.
- `backstage.io/techdocs-ref` giúp TechDocs tìm source files để build tài liệu cho entity đó.

Một Component có thể xuất hiện trong Catalog nhưng chưa có TechDocs site nếu annotation thiếu, sai hoặc source không truy cập được.

### 4.2. Kiểm tra entity reference và owner

Khi tài liệu được gắn với Component, hãy kiểm tra:

- `metadata.name` đúng với entity cần đăng ký.
- Namespace và kind của entity đúng với tham chiếu được dùng trong hệ thống.
- `spec.owner` trỏ tới User hoặc Group đã có trong Catalog.
- `backstage.io/techdocs-ref` trỏ tới repository/path thực tế.
- Repository chứa `mkdocs.yml` và thư mục tài liệu.

Owner giúp người đọc biết ai chịu trách nhiệm cập nhật nội dung khi service đổi API, kiến trúc hoặc quy trình vận hành.

## 5. Phát triển tài liệu tại máy local

Khi đang viết Markdown, cần xem kết quả navigation, theme, code block, hình ảnh và liên kết trước khi mở pull request. TechDocs CLI cung cấp lệnh `serve` để preview site trong môi trường gần với Backstage.

Tại root của repository, chạy:

~~~bash
npx @techdocs/cli serve
~~~

Lệnh này khởi động:

- Documentation engine preview server, mặc định ở cổng `8000`.
- Một Backstage preview app, mặc định ở cổng `3000`.

Backstage preview app dùng TechDocs API cục bộ để lấy nội dung từ preview server của engine. Vì vậy, bạn có thể kiểm tra cách tài liệu được hiển thị trong giao diện kiểu Backstage Reader thay vì chỉ nhìn HTML do MkDocs phục vụ trực tiếp.

Preview app này cung cấp môi trường gần với Backstage để kiểm tra nội dung. Giao diện và hành vi có thể khác với portal thực tế của tổ chức, đặc biệt nếu ứng dụng đã tùy biến theme, route hoặc TechDocs addons.

### 5.1. Docker và chế độ chạy local

Mặc định, `techdocs-cli serve` dùng Docker và image TechDocs để bảo đảm MkDocs cùng plugin cần thiết có sẵn. Máy phát triển cần Docker hoạt động và có thể tải image.

Nếu đã cài documentation engine và dependencies phù hợp trong môi trường local, có thể chạy:

~~~bash
npx @techdocs/cli serve --no-docker
~~~

Khi dùng `--no-docker`, CLI chạy engine trong môi trường hiện tại. Bạn phải tự cài phiên bản MkDocs, `mkdocs-techdocs-core` và các plugin cần thiết tương thích với cấu hình dự án.

Nếu muốn chỉ chạy server preview của MkDocs mà không có Backstage preview app, CLI còn có `serve:raw`. Lệnh này hữu ích để kiểm tra riêng engine, nhưng để xác minh trải nghiệm TechDocs Reader thì nên dùng `serve`.

### 5.2. Vòng lặp chỉnh sửa và preview

Quy trình phát triển thường ngày:

1. Mở repository service.
2. Sửa file trong `docs/` hoặc `mkdocs.yml`.
3. Giữ `techdocs-cli serve` đang chạy.
4. Mở Backstage preview ở `http://localhost:3000`.
5. Kiểm tra navigation, nội dung, hình ảnh, code block và liên kết.
6. Sửa nội dung rồi tải lại trang để xem thay đổi.
7. Khi hoàn tất, chạy build kiểm tra trước khi commit.

Nếu thay đổi không được cập nhật, kiểm tra log của CLI và engine. Với preview dùng Docker, CLI sử dụng image hiện có trên máy và không tự động pull image mới trong mỗi lần chạy. Nếu image cũ gây lỗi reload hoặc thiếu dependency, cập nhật image theo quy trình quản lý Docker của nhóm.

## 6. Đọc tài liệu qua TechDocs Reader

TechDocs Reader là lớp giao diện đọc tài liệu trong Backstage. Nó không phải là công cụ viết Markdown và cũng không phải documentation engine.

Với ứng dụng mới được tạo bằng template mặc định `@backstage/create-app`, TechDocs thường đã được cài đặt và kết nối ở cả frontend lẫn backend. Nếu đang dùng ứng dụng cũ hoặc đã tùy biến, hãy xác nhận plugin frontend `@backstage/plugin-techdocs`, backend `@backstage/plugin-techdocs-backend` và trang entity có phần hiển thị TechDocs phù hợp với frontend system của ứng dụng.

Khi người dùng mở một TechDocs site, Reader gửi request tới plugin `techdocs-backend` với định danh entity và đường dẫn trang hiện tại. Backend lấy các file site đã được generate từ publisher/storage rồi trả về để Reader hiển thị trong Backstage.

~~~mermaid
flowchart LR
    Repo[Git repository] --> Src[Markdown + mkdocs.yml]
    Src --> Engine[MkDocs / TechDocs engine]
    Engine --> Static[HTML + CSS + images + metadata]
    Static --> Store[(TechDocs publisher)]
    Reader[TechDocs Reader] --> Backend[techdocs-backend]
    Backend --> Store
    Backend --> Reader
    Reader --> User[Developer reads docs]
    Catalog[Software Catalog entity] --> Reader
~~~

Các bước đọc trong Backstage:

1. Mở **Catalog**.
2. Tìm Component, ví dụ `orders-api`.
3. Mở trang entity của Component.
4. Chọn tab hoặc khu vực **TechDocs**.
5. Dùng navigation để mở trang bắt đầu, kiến trúc, hướng dẫn phát triển hoặc vận hành.

Reader nhận diện site thông qua entity. Người đọc có thể đi từ thông tin Component, owner và quan hệ trong Catalog tới tài liệu liên quan.

### 6.1. Reader hiển thị site đã generate

TechDocs engine tạo các file tĩnh như HTML, CSS, JSON và hình ảnh. TechDocs còn cần file metadata như `techdocs_metadata.json` để hiển thị site đúng cách. Vì thế, nên dùng `techdocs-cli` hoặc TechDocs container để tạo output theo định dạng TechDocs mong đợi.

Reader lấy file qua backend, sau đó áp dụng các transformer để điều chỉnh HTML trước khi render. TechDocs loại bỏ JavaScript khỏi HTML được đưa vào Backstage vì lý do bảo mật. Không nên dựa vào JavaScript tùy ý trong tài liệu để tạo chức năng tương tác.

### 6.2. Khi nào Reader không thấy tài liệu?

Nếu entity page không có tab TechDocs hoặc Reader báo lỗi, hãy kiểm tra lần lượt:

- Component đã được đăng ký trong Catalog chưa?
- Annotation `backstage.io/techdocs-ref` có đúng không?
- Source repository có thể được backend truy cập không?
- `mkdocs.yml` có nằm ở vị trí mà CLI/backend mong đợi không?
- `docs/index.md` có tồn tại không?
- Site đã được generate và publish chưa?
- Backend đang đọc đúng publisher/storage chưa?

Việc mở được Markdown trong Git không chứng minh rằng TechDocs site đã được generate hoặc Reader có thể tải được site.

## 7. Cấu hình TechDocs trong môi trường phát triển

TechDocs có ba nhóm cấu hình chính:

| Cấu hình | Vai trò |
| --- | --- |
| `builder` | Chọn nơi tạo tài liệu: TechDocs backend hay pipeline bên ngoài |
| `generator` | Chọn documentation engine và cách chạy engine |
| `publisher` | Chọn nơi lưu các file site đã generate |

Một cấu hình cơ bản thường gặp trong `app-config.yaml`:

~~~yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
  publisher:
    type: 'local'
~~~

Ý nghĩa:

- `builder: local`: TechDocs backend tạo site, publish vào storage và phục vụ Reader.
- `generator.runIn: docker`: backend chạy generator trong Docker image TechDocs.
- `publisher.type: local`: site được lưu trên filesystem của Backstage server.

Cấu hình này tiện để bắt đầu phát triển hoặc thử nghiệm. Với `builder: local` và `publisher: local`, lần đầu Reader yêu cầu tài liệu, backend có thể thực hiện quá trình generate và lưu site vào thư mục local được cấu hình.

### 7.1. Chạy generator local thay cho Docker

Trong một số môi trường phát triển hoặc containerized deployment, chạy Docker bên trong container Backstage có thể không phù hợp. Có thể cấu hình generator chạy trực tiếp trong môi trường:

~~~yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'local'
  publisher:
    type: 'local'
~~~

Khi đó môi trường phải cài các dependencies tương thích, bao gồm MkDocs và `mkdocs-techdocs-core`. Nếu tài liệu dùng plugin hoặc công cụ bổ sung, chúng cũng phải có trong môi trường build.

Không nên đổi `runIn` sang `local` rồi kỳ vọng Backstage tự cài các package còn thiếu. Hãy quản lý phiên bản Python, MkDocs và plugin trong môi trường phát triển/build.

## 8. Phân biệt local preview, local builder và external builder

Ba khái niệm dễ bị nhầm:

| Cách chạy | Mục đích | Nơi tạo site |
| --- | --- | --- |
| `techdocs-cli serve` | Preview trong lúc viết tài liệu | Máy phát triển |
| `techdocs.builder: local` | Backstage tự generate khi cần phục vụ entity | TechDocs backend |
| `techdocs.builder: external` | Backstage đọc site do pipeline bên ngoài generate và publish | CI/CD pipeline |

`techdocs-cli serve` là công cụ preview. Nó không có nghĩa Backstage production đã chuyển sang builder local hay external.

### 8.1. Local builder phù hợp khi nào?

Local builder phù hợp cho:

- Thử nghiệm TechDocs trong Backstage mới cài.
- Phát triển module hoặc kiểm tra cấu hình ban đầu.
- Môi trường nhỏ với số lượng tài liệu và tải thấp.
- Tìm lỗi giữa source Markdown, MkDocs và Reader.

Đây là cách đơn giản để có trải nghiệm end-to-end mà chưa cần thiết lập storage và pipeline riêng.

### 8.2. External builder phù hợp khi nào?

Với môi trường production, Backstage khuyến nghị generate tài liệu trong CI/CD gắn với repository. Pipeline tạo site tĩnh rồi publish lên storage như AWS S3, Google Cloud Storage hoặc Azure Blob Storage. TechDocs backend đọc site từ storage và trả cho Reader.

Ưu điểm:

- Build tài liệu gắn với commit và pull request cụ thể.
- Lỗi tài liệu có thể chặn pipeline trước khi phát hành.
- Backend Backstage không phải chạy generator cho mọi request đọc tài liệu.
- Storage ngoài có thể dùng chung cho nhiều instance Backstage.
- Có thể mở rộng độc lập giữa build và serving.

Trong cấu hình external, TechDocs Reader về cơ bản là trải nghiệm đọc site đã được tạo và lưu ở publisher. Việc sửa Markdown trong Git không làm site production thay đổi ngay; pipeline cần generate và publish phiên bản mới.

## 9. Build và publish tài liệu trong CI/CD

TechDocs CLI có hai lệnh chính cho pipeline:

- `generate`: tạo site tĩnh từ source.
- `publish`: đưa site đã tạo lên storage publisher.

Ví dụ pipeline chạy trong môi trường CI Linux:

~~~bash
# Cài TechDocs CLI và dependencies của MkDocs
npm install -g @techdocs/cli
python -m pip install "mkdocs-techdocs-core==1.*"

# Tạo site từ source trong repository
techdocs-cli generate --no-docker --verbose

# Publish site lên AWS S3
techdocs-cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --entity default/Component/orders-api \
  --skip-if-unchanged
~~~

Trong ví dụ:

- `TECHDOCS_S3_BUCKET_NAME` là biến môi trường do CI cung cấp.
- `--entity` có định dạng `namespace/kind/name` của Catalog entity.
- `--skip-if-unchanged` cho phép bỏ qua upload nếu nội dung được generate không thay đổi so với phiên bản đã publish.

Lệnh `generate` tự tính content hash để nhận diện nội dung site. Khi dùng `--skip-if-unchanged` ở bước publish, CLI có thể so sánh etag và bỏ qua upload không cần thiết.

### 9.1. Quyền đọc và quyền ghi storage

Với kiến trúc external:

- CI/CD cần quyền **write** để publish site.
- TechDocs backend cần quyền **read** để lấy site và phục vụ Reader.
- Người dùng Backstage truy cập tài liệu thông qua backend theo cấu hình của hệ thống.

Không nên cấp quyền ghi storage cho TechDocs backend nếu nó chỉ cần đọc. Hãy giữ bucket/container riêng tư và giới hạn credential theo đúng nhiệm vụ của từng thành phần.

### 9.2. Gắn build với thay đổi tài liệu

Pipeline có thể chạy khi thay đổi:

- File trong thư mục `docs/`.
- `mkdocs.yml`.
- `catalog-info.yaml` nếu annotation hoặc entity reference thay đổi.
- Các file nguồn khác được MkDocs include trong quá trình build.

Một pipeline tài liệu tốt nên:

1. Checkout đúng commit.
2. Cài engine và plugin đã pin phiên bản.
3. Generate site.
4. Dừng pipeline nếu build có lỗi hoặc warning quan trọng.
5. Publish site đúng entity.
6. Lưu log và commit/build identifier để điều tra khi cần.

## 10. Kiểm tra chất lượng tài liệu trước khi đưa vào Reader

Trước khi merge pull request, nên kiểm tra cả nội dung và cách render:

| Hạng mục | Điều cần xác nhận |
| --- | --- |
| Entry point | `docs/index.md` tồn tại và có nội dung định hướng |
| Navigation | Mọi đường dẫn trong `mkdocs.yml` đều tồn tại |
| Markdown links | Liên kết nội bộ trỏ tới trang đúng |
| Images | File ảnh có trong repository và đường dẫn hợp lệ |
| Code blocks | Ngôn ngữ khai báo đúng, ví dụ có thể đọc và chạy |
| Entity metadata | Annotation TechDocs trỏ đúng source |
| Ownership | Component có owner phù hợp |
| Build | TechDocs CLI generate thành công |
| Reader | Site hiển thị đúng trong Backstage preview |
| Secrets | Không có token, mật khẩu hoặc thông tin nhạy cảm trong tài liệu |

Tài liệu kỹ thuật thường chứa lệnh terminal, URL nội bộ, sơ đồ kiến trúc và thông tin vận hành. Hãy review nội dung như review mã nguồn: kiểm tra độ chính xác, mức độ cần thiết và đối tượng có quyền đọc.

## 11. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| CLI báo không tìm thấy `mkdocs.yml` | Chạy lệnh ngoài root repository hoặc file cấu hình chưa được tạo | Chuyển tới root chứa `mkdocs.yml` |
| Build báo thiếu `docs/index.md` | Chưa tạo trang entry point hoặc `docs_dir` trỏ sai | Tạo index hoặc sửa cấu hình docs directory |
| Navigation báo không tìm thấy trang | Tên file hoặc đường dẫn trong `nav` sai | So khớp đường dẫn với cấu trúc thư mục |
| Entity không có TechDocs tab | Entity chưa có annotation hoặc frontend chưa được cấu hình TechDocs | Kiểm tra entity và cài đặt frontend |
| Reader báo không tìm thấy site | Chưa generate/publish hoặc sai entity reference | Kiểm tra task/pipeline, storage và `--entity` |
| Reader không tải được source riêng tư | Backend thiếu SCM integration hoặc credential đọc repository | Kiểm tra quyền đọc repository |
| CLI preview không chạy | Docker chưa hoạt động hoặc image không có | Khởi động Docker hoặc dùng `--no-docker` với dependencies đã cài |
| Thay đổi Markdown không xuất hiện | Preview server chưa reload hoặc đang dùng image cũ | Kiểm tra log, khởi động lại preview và cập nhật image khi cần |
| Site production vẫn là phiên bản cũ | Pipeline chưa publish phiên bản mới | Kiểm tra trigger, generate và publish job |
| Plugin MkDocs bị loại khỏi build | Plugin chưa nằm trong danh sách được phép của TechDocs | Dùng plugin được hỗ trợ hoặc cấu hình allowlist có kiểm soát |
| Ảnh hoặc link hỏng trong Reader | Đường dẫn tương đối không đúng với vị trí trang/site | Kiểm tra URL sau khi build và navigation |
| Symlink làm build thất bại | Link tượng trưng trỏ ra ngoài source tree | Đảm bảo symlink resolve bên trong repository source |

Không nên sửa lỗi Reader bằng cách chỉ thay đổi giao diện. Hãy xác định lỗi xảy ra ở source, engine, publisher, backend hay frontend trước khi thay đổi cấu hình.

## 12. Quy trình thực hành end-to-end

Thực hiện bài tập với một Component có tên `orders-api`:

1. Tạo hoặc mở repository của Component.
2. Xác nhận `catalog-info.yaml` có `backstage.io/techdocs-ref: dir:.`.
3. Tạo `mkdocs.yml` ở root repository.
4. Tạo thư mục `docs/` và file `docs/index.md`.
5. Thêm ít nhất hai trang, ví dụ `getting-started.md` và `architecture.md`.
6. Cập nhật `nav` trong `mkdocs.yml`.
7. Chạy `npx @techdocs/cli serve` ở root repository.
8. Mở Backstage preview tại `http://localhost:3000`.
9. Kiểm tra Reader hiển thị nội dung và navigation đúng.
10. Sửa một đoạn Markdown, kiểm tra preview reload.
11. Chạy generate để xác nhận site có thể build.
12. Commit thay đổi và mở pull request theo quy trình của nhóm.
13. Sau khi merge, xác nhận pipeline production đã publish site và mở lại Component trong Backstage.

Kết quả mong đợi: Component có nguồn tài liệu rõ ràng, site được generate thành công và người dùng đọc được tài liệu qua TechDocs Reader.

## 13. Bài tập thực hành

### Bài tập A — Tạo TechDocs site tối thiểu

Một repository đã có Component trong Catalog nhưng chưa có tài liệu.

Yêu cầu:

1. Tạo `mkdocs.yml` với `site_name` và `nav`.
2. Tạo `docs/index.md`.
3. Thêm annotation `backstage.io/techdocs-ref: dir:.`.
4. Giải thích vai trò của từng file trong cấu trúc.

### Bài tập B — Preview trong môi trường phát triển

Bạn đã tạo tài liệu nhưng muốn kiểm tra trong giao diện giống Backstage trước khi mở pull request.

Yêu cầu:

1. Chạy `npx @techdocs/cli serve`.
2. Mô tả hai server được khởi động và cổng mặc định.
3. Giải thích khi nào dùng `--no-docker`.
4. Phân biệt `serve` và `serve:raw`.

### Bài tập C — Tìm nguyên nhân Reader không hiển thị

Component xuất hiện trong Catalog nhưng tab TechDocs báo không tìm thấy site.

Yêu cầu:

1. Kiểm tra annotation và đường dẫn source.
2. Kiểm tra `mkdocs.yml` và `docs/index.md`.
3. Xác định site đã được generate và publish chưa.
4. Kiểm tra backend có quyền đọc source/storage không.
5. Vẽ luồng request từ Reader tới `techdocs-backend`.

### Bài tập D — Chọn local hay external builder

Một nhóm có 15 service và muốn đưa TechDocs vào môi trường production chạy nhiều Backstage replicas.

Yêu cầu:

1. Phân tích nhược điểm khi dùng local filesystem publisher.
2. Đề xuất CI/CD generate và publish site lên object storage.
3. Phân biệt quyền storage của CI và TechDocs backend.
4. Giải thích vì sao Reader vẫn có thể giữ nguyên khi chuyển từ local sang external builder.

### Bài tập E — Thiết kế pull request cho tài liệu

Một thay đổi API làm các ví dụ trong tài liệu không còn đúng.

Yêu cầu:

1. Xác định những trang cần cập nhật.
2. Đề xuất checklist review Markdown, navigation và hình ảnh.
3. Thiết kế pipeline kiểm tra build trước khi merge.
4. Xác định cách kiểm tra nội dung mới xuất hiện trong TechDocs Reader sau khi publish.

## 14. Ghi nhớ

TechDocs dùng mô hình docs-like-code: tài liệu Markdown được lưu cùng repository, `mkdocs.yml` định nghĩa site/navigation và `backstage.io/techdocs-ref` liên kết source với Catalog entity. `techdocs-cli serve` hỗ trợ preview trong môi trường phát triển; TechDocs engine tạo site tĩnh; publisher lưu site; TechDocs Reader đọc site qua `techdocs-backend` và hiển thị trong Backstage.

Hãy dùng local preview để phát hiện lỗi sớm khi viết tài liệu. Khi đưa vào production, nên build và publish trong CI/CD, dùng storage phù hợp và giới hạn credential theo quyền cần thiết. Khi đó tài liệu trở thành một phần có thể review, version hóa và truy cập trực tiếp từ developer portal.

## Tài liệu chính thức để đối chiếu

- [TechDocs Overview](https://backstage.io/docs/features/techdocs/)
- [Creating and Publishing Documentation](https://backstage.io/docs/features/techdocs/creating-and-publishing/)
- [TechDocs Getting Started](https://backstage.io/docs/features/techdocs/getting-started/)
- [TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Configuring CI/CD to Generate and Publish TechDocs Sites](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
