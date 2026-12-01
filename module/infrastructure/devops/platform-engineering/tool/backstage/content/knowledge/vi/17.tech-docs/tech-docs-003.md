# Tổ chức mkdocs.yml, Markdown, hình ảnh và điều hướng

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** TechDocs  
> **Mục tiêu:** Tổ chức nguồn tài liệu TechDocs theo mô hình docs like code bằng MkDocs. Bài học hướng dẫn bố trí `mkdocs.yml`, thư mục Markdown, hình ảnh và sơ đồ; xây dựng điều hướng ổn định; liên kết các trang và tài nguyên; cấu hình extension cần thiết; kiểm tra tài liệu trước khi build và hiển thị trong Backstage.

## 1. TechDocs và mô hình docs like code

TechDocs chuyển tài liệu Markdown nằm cùng repository với phần mềm thành một website tài liệu có thể xem từ trang entity trong Backstage Software Catalog. Nhóm phát triển quản lý nội dung bằng Git, review thay đổi qua pull request và phát hành tài liệu theo vòng đời của component.

Một bộ nguồn TechDocs cơ bản gồm ba phần:

- `catalog-info.yaml`: khai báo entity và annotation trỏ tới nguồn tài liệu.
- `mkdocs.yml`: cấu hình site, thư mục tài liệu, plugin và điều hướng.
- `docs/`: chứa Markdown, hình ảnh, sơ đồ và các tài nguyên được trang tài liệu tham chiếu.

Ví dụ tối thiểu:

~~~text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    └── index.md
~~~

`docs/index.md` là trang đầu vào tối thiểu. Khi tài liệu lớn dần, hãy chia nội dung theo nhiệm vụ người đọc cần hoàn thành: bắt đầu, kiến trúc, phát triển, vận hành và tham chiếu. Cấu trúc thư mục và `nav` trong `mkdocs.yml` phải phản ánh cùng một cách tổ chức.

Trong DEVOPS_BACKSTAGE, cách tổ chức này giúp nhóm platform cung cấp một chuẩn tài liệu nhất quán cho các service được tạo từ Software Templates, đồng thời để owner của từng component duy trì tài liệu cùng mã nguồn.

## 2. Đặt mkdocs.yml và trỏ TechDocs tới đúng thư mục

Theo cách dùng phổ biến, `mkdocs.yml` nằm cùng cấp với `catalog-info.yaml`, còn thư mục Markdown mặc định là `docs`.

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý giao dịch thanh toán
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

Với `backstage.io/techdocs-ref: dir:.`, TechDocs lấy thư mục chứa `catalog-info.yaml` làm nguồn. Trong thư mục đó, `mkdocs.yml` là file cấu hình và `docs/` là thư mục nội dung theo mặc định.

Nếu muốn đặt tài liệu trong một thư mục con để giữ root repository gọn hơn, có thể đặt `mkdocs.yml` và `docs/` trong thư mục đó rồi cập nhật annotation:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:./documentation/
~~~

Ví dụ cấu trúc:

~~~text
payments-api/
├── catalog-info.yaml
├── src/
└── documentation/
    ├── mkdocs.yml
    └── docs/
        └── index.md
~~~

Khi dùng `url:` thay cho `dir:`, TechDocs tải nguồn từ URL SCM theo định dạng provider. Chỉ nên dùng cách này khi tài liệu thực sự được quản lý ở vị trí tách biệt với descriptor. Với URL trỏ tới một thư mục con trong repository, giữ dấu `/` ở cuối để việc phân giải đường dẫn tương đối nhất quán.

Đừng nhầm `backstage.io/techdocs-ref` với `docs_dir`: annotation xác định nguồn mà TechDocs tải về; `docs_dir` trong MkDocs xác định thư mục chứa Markdown bên trong nguồn đó.

## 3. Tổ chức cấu trúc thư mục docs

Một cấu trúc phù hợp cho service có thể như sau:

~~~text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
├── src/
├── README.md
└── docs/
    ├── index.md
    ├── getting-started/
    │   ├── index.md
    │   ├── local-development.md
    │   └── configuration.md
    ├── architecture/
    │   ├── index.md
    │   ├── system-context.md
    │   └── data-flow.md
    ├── development/
    │   ├── coding-guidelines.md
    │   ├── testing.md
    │   └── release-process.md
    ├── operations/
    │   ├── deployment.md
    │   ├── monitoring.md
    │   └── runbook.md
    ├── reference/
    │   ├── api.md
    │   ├── environment-variables.md
    │   └── troubleshooting.md
    └── assets/
        ├── images/
        │   ├── system-context.svg
        │   └── deployment-flow.png
        └── stylesheets/
            └── extra.css
~~~

Mỗi nhóm thư mục nên có một trang `index.md` làm trang giới thiệu và dẫn tới các chủ đề con. Ví dụ `architecture/index.md` giải thích kiến trúc tổng thể, sau đó liên kết tới sơ đồ context và luồng dữ liệu.

Một số quy ước hữu ích:

- Dùng tên file chữ thường, không dấu, các từ ngăn cách bằng dấu gạch ngang.
- Đặt nội dung gần chủ đề mà nó mô tả.
- Tách runbook vận hành khỏi hướng dẫn phát triển.
- Đặt ảnh và CSS trong thư mục tài nguyên riêng.
- Không đưa HTML build output vào `docs/`.
- Không để hai file có cùng tên nhưng khác chữ hoa/thường vì hệ thống build Linux phân biệt chữ hoa/thường.

`README.md` ở root repository vẫn có thể phục vụ người đọc Git. Với TechDocs, nên duy trì `docs/index.md` riêng. Cơ chế legacy tự sao chép README thành index có tồn tại trong cấu hình TechDocs, nhưng tài liệu hiện hành không khuyến nghị dựa vào cơ chế đó.

## 4. Các trường quan trọng trong mkdocs.yml

MkDocs yêu cầu `site_name`; các trường khác được thêm theo nhu cầu. Một cấu hình cơ bản có thể gồm:

~~~yaml
site_name: Payments API
site_description: Tài liệu phát triển và vận hành Payments API

docs_dir: docs
site_dir: site

nav:
  - Home: index.md
  - Bắt đầu:
      - Tổng quan: getting-started/index.md
      - Chạy local: getting-started/local-development.md
      - Cấu hình: getting-started/configuration.md
  - Kiến trúc:
      - Tổng quan: architecture/index.md
      - System context: architecture/system-context.md
      - Data flow: architecture/data-flow.md
  - Phát triển:
      - Coding guidelines: development/coding-guidelines.md
      - Kiểm thử: development/testing.md
      - Release: development/release-process.md
  - Vận hành:
      - Deployment: operations/deployment.md
      - Monitoring: operations/monitoring.md
      - Runbook: operations/runbook.md
  - Tham chiếu:
      - API: reference/api.md
      - Environment variables: reference/environment-variables.md
      - Troubleshooting: reference/troubleshooting.md

plugins:
  - techdocs-core

markdown_extensions:
  - admonition
  - pymdownx.details
  - pymdownx.superfences
  - pymdownx.tabbed

extra_css:
  - assets/stylesheets/extra.css
~~~

| Trường | Vai trò |
| --- | --- |
| `site_name` | Tên website tài liệu; là trường bắt buộc của MkDocs |
| `site_description` | Mô tả ngắn về tài liệu |
| `docs_dir` | Thư mục chứa Markdown; mặc định là `docs` |
| `site_dir` | Thư mục build HTML; mặc định là `site` |
| `nav` | Cấu trúc điều hướng và thứ tự trang |
| `plugins` | Plugin của MkDocs, trong TechDocs thường có `techdocs-core` |
| `markdown_extensions` | Mở rộng cú pháp Markdown |
| `extra_css` | CSS bổ sung, đường dẫn tính từ `docs_dir` |
| `extra_javascript` | JavaScript bổ sung, đường dẫn tính từ `docs_dir` |

Các đường dẫn cấu hình theo thư mục được MkDocs phân giải tương đối với vị trí file cấu hình hoặc `docs_dir` tùy trường. Hãy kiểm tra quy tắc của từng trường thay vì giả định mọi path đều tính từ root repository.

### 4.1. Plugin techdocs-core

Trong cấu hình TechDocs mặc định, `techdocs-core` được tự động thêm vào `mkdocs.yml` nếu chưa có. Có thể khai báo tường minh để người đọc thấy rõ cấu hình của site:

~~~yaml
plugins:
  - techdocs-core
~~~

Không cần thêm plugin trùng lặp. Nếu cấu hình ứng dụng đặt `techdocs.generator.mkdocs.omitTechdocsCorePlugin: true`, TechDocs sẽ không tự chèn plugin; khi đó phải kiểm tra lại cấu hình build và các tính năng mà tài liệu sử dụng.

### 4.2. Thư mục output

`site_dir` mặc định là `site`. Đây là HTML đã render, không phải nguồn tài liệu. Thông thường chỉ commit `docs/`, `mkdocs.yml` và các tài nguyên nguồn; bỏ thư mục output khỏi Git:

~~~gitignore
site/
~~~

TechDocs có cơ chế publisher riêng để lưu website đã tạo. Không nhầm thư mục output cục bộ của MkDocs với vị trí lưu trữ cuối cùng của TechDocs.

## 5. Thiết kế nav rõ ràng và ổn định

`nav` xác định các mục hiển thị trong menu và thứ tự của chúng. Các đường dẫn trong `nav` luôn tính từ `docs_dir`, không tính từ thư mục của file Markdown hiện tại.

Ví dụ:

~~~yaml
nav:
  - Home: index.md
  - Getting Started:
      - Overview: getting-started/index.md
      - Local setup: getting-started/local-development.md
  - Operations:
      - Deployment: operations/deployment.md
      - Runbook: operations/runbook.md
~~~

Trong cấu hình này, `getting-started/index.md` tương ứng với file `docs/getting-started/index.md` khi `docs_dir` là `docs`.

MkDocs có thể tự tạo navigation bằng cách tìm toàn bộ Markdown trong `docs_dir` nếu không khai báo `nav`. Navigation tự động được sắp xếp theo tên file; cách này tiện cho tài liệu nhỏ nhưng thường không phù hợp với portal có nhiều chủ đề vì thứ tự có thể thay đổi khi thêm file.

Với tài liệu production, nên khai báo `nav` tường minh để:

- Đặt trang quan trọng lên đầu.
- Nhóm nội dung theo công việc của developer.
- Giữ thứ tự ổn định khi thêm file.
- Kiểm soát trang nào xuất hiện trong menu.
- Giúp reviewer nhận biết thay đổi điều hướng trong pull request.

### 5.1. Trang không nằm trong nav

Một file Markdown có thể tồn tại trong `docs/` nhưng không xuất hiện trong menu. Ví dụ trang glossary hoặc tài liệu chỉ được mở qua liên kết.

MkDocs có thể cảnh báo các file không được đưa vào `nav`. Tùy phiên bản MkDocs, có thể khai báo `not_in_nav` cho những file được chủ ý giữ ngoài menu. Kiểm tra phiên bản engine trước khi dùng tùy chọn này; không bỏ qua cảnh báo nếu thực ra file đã bị quên khỏi navigation.

Nếu trang không cần được build hoặc publish, hãy dùng cơ chế exclude phù hợp thay vì chỉ bỏ nó khỏi menu. Ẩn một trang khỏi nav không đồng nghĩa với việc bảo vệ nội dung bằng authorization.

## 6. Liên kết giữa các trang Markdown

MkDocs hỗ trợ liên kết Markdown thông thường. Hãy dùng đường dẫn tương đối từ file đang viết tới file đích.

Ví dụ từ `docs/index.md` tới trang bắt đầu:

~~~markdown
Xem hướng dẫn [chạy service trên máy local](getting-started/local-development.md).
~~~

Từ `docs/getting-started/local-development.md` tới trang kiến trúc:

~~~markdown
Tham khảo [tổng quan kiến trúc](../architecture/index.md).
~~~

Quy tắc:

- Link tới trang khác dùng đường dẫn tương đối từ file Markdown hiện tại.
- Link tới heading có thể thêm fragment, ví dụ `../architecture/index.md#system-context`.
- Kiểm tra chính tả, chữ hoa/thường và phần mở rộng `.md`.
- Không dùng đường dẫn tuyệt đối bắt đầu bằng `/` nếu chưa bật và kiểm tra cấu hình absolute links tương ứng.
- Không trỏ link nội bộ tới HTML build output trong `site/`.

MkDocs chuyển link tới Markdown thành link HTML phù hợp với cấu trúc site khi build. Link tuyệt đối không được tự điều chỉnh trong nhiều cấu hình và có thể chạy ở máy local nhưng hỏng khi publish. Đường dẫn tương đối là lựa chọn dễ di chuyển giữa local preview, Backstage và storage.

## 7. Tổ chức Markdown để người đọc dễ tìm thông tin

Một trang nên giải quyết một mục tiêu cụ thể. Ví dụ:

- `getting-started/local-development.md`: cài công cụ, cấu hình môi trường và chạy service.
- `architecture/data-flow.md`: mô tả luồng request và dependency.
- `operations/deployment.md`: quy trình release và triển khai.
- `operations/runbook.md`: triệu chứng, chẩn đoán và phục hồi.
- `reference/environment-variables.md`: bảng biến môi trường.

Mẫu bố cục cho một trang hướng dẫn:

~~~markdown
# Chạy Payments API trên máy local

## Mục tiêu

Sau hướng dẫn này, developer có thể chạy service và gọi health endpoint.

## Điều kiện cần

- JDK theo phiên bản dự án.
- Quyền truy cập package registry.
- Cấu hình môi trường local.

## Các bước

1. Lấy source code.
2. Tạo file cấu hình local.
3. Khởi động service.
4. Kiểm tra health endpoint.

## Xác minh

Gọi health endpoint và xác nhận trạng thái service là UP.

## Xử lý lỗi

| Triệu chứng | Cách kiểm tra |
| --- | --- |
| Không kết nối database | Kiểm tra URL và credential local |
| Thiếu dependency | Kiểm tra quyền package registry |
~~~

Một số quy ước biên soạn:

- Mỗi trang có một tiêu đề cấp một rõ ràng.
- Heading cấp hai và cấp ba theo thứ bậc; không nhảy cấp chỉ để thay đổi kích thước chữ.
- Dùng code fence và chỉ định ngôn ngữ để tô màu cú pháp.
- Giải thích kết quả mong đợi sau lệnh quan trọng.
- Dùng bảng cho tham số, biến môi trường và ma trận lỗi.
- Đặt cảnh báo trước thao tác có thể gây mất dữ liệu hoặc ảnh hưởng production.
- Tách hướng dẫn dài thành các trang nhỏ và liên kết chúng qua `nav`.

## 8. Dùng admonition, tab và code block

`techdocs-core` cung cấp các tính năng Markdown thường dùng cho tài liệu kỹ thuật. Admonition giúp làm nổi bật ghi chú, cảnh báo hoặc thông tin quan trọng:

~~~markdown
!!! note "Ghi chú"
    Chạy service bằng cấu hình local trước khi kết nối môi trường dùng chung.

!!! warning "Cẩn thận"
    Không commit file chứa password hoặc API token.

!!! tip "Mẹo"
    Dùng profile local để tách cấu hình phát triển khỏi production.
~~~

Có thể dùng details để tạo phần nội dung mở rộng:

~~~markdown
??? info "Giải thích thêm"
    Phần này mô tả vì sao service cần một dependency cụ thể.
~~~

Code block nên chỉ rõ ngôn ngữ:

~~~bash
./gradlew bootRun
~~~

Các tính năng tabs hoặc superfences phụ thuộc Markdown extension và cấu hình engine. Trước khi sử dụng cú pháp không phổ biến, kiểm tra `techdocs-core`, phiên bản build image và extension được TechDocs cho phép.

## 9. Lưu hình ảnh và tài nguyên tĩnh

Nên lưu hình ảnh trong repository để tài liệu có thể build lặp lại mà không phụ thuộc vào một URL bên ngoài. Ví dụ:

~~~text
docs/
├── index.md
├── architecture/
│   ├── index.md
│   └── data-flow.md
└── assets/
    └── images/
        ├── system-context.svg
        ├── deployment-flow.png
        └── local-setup.webp
~~~

Dùng cú pháp Markdown:

~~~markdown
![Sơ đồ context của Payments API](../assets/images/system-context.svg)
~~~

Đường dẫn ảnh được tính từ file Markdown chứa tham chiếu. Vì `data-flow.md` nằm trong `docs/architecture/`, đường dẫn `../assets/images/system-context.svg` đi lên một cấp rồi vào `assets/images/`.

Bảng gợi ý chọn định dạng:

| Định dạng | Trường hợp phù hợp |
| --- | --- |
| SVG | Sơ đồ vector, icon và hình minh họa cần phóng to |
| PNG | Screenshot giao diện, terminal hoặc ảnh cần giữ nét |
| JPEG | Ảnh chụp có nhiều màu và không cần nền trong suốt |
| WebP | Ảnh raster cần giảm dung lượng khi pipeline và trình duyệt hỗ trợ |

### 9.1. Viết alt text và tối ưu ảnh

Alt text mô tả ý nghĩa của ảnh cho người dùng dùng screen reader và cho trường hợp ảnh không tải được.

Tốt:

~~~markdown
![Luồng request từ API Gateway qua Payments API tới database](../assets/images/payment-request-flow.svg)
~~~

Chưa tốt:

~~~markdown
![image1](../assets/images/image1.png)
~~~

Trước khi commit ảnh:

- Cắt bỏ phần giao diện không liên quan.
- Che token, email cá nhân, dữ liệu khách hàng và thông tin production nhạy cảm.
- Giảm kích thước file và độ phân giải nếu ảnh quá lớn.
- Dùng tên file mô tả nội dung.
- Kiểm tra ảnh có được Git theo dõi và có trong source archive mà TechDocs tải về.
- Ghi nhận nguồn và giấy phép nếu ảnh không do nhóm tự tạo.

Không dựa vào ảnh đặt trên máy cá nhân hoặc URL yêu cầu đăng nhập. Khi TechDocs build trên CI hoặc backend, tài nguyên đó có thể không truy cập được.

### 9.2. Ảnh trong monorepo và thư mục con

Nếu mỗi entity có tài liệu riêng trong monorepo, giữ ảnh trong cùng cây nguồn của entity. Không tham chiếu ảnh bằng đường dẫn trỏ ra ngoài thư mục source được TechDocs tải về.

TechDocs yêu cầu symbolic link trong source tree phải resolve bên trong cây đó. Điều này cũng áp dụng ngoài `docs_dir`, vì extension của MkDocs có thể đọc file từ nơi khác trong repository. Dùng file thật trong source tree thay cho symlink trỏ ra ngoài.

## 10. Sơ đồ kiến trúc và Mermaid, PlantUML

Sơ đồ giúp người đọc hiểu dependency, luồng dữ liệu và quy trình triển khai. Có thể lưu sơ đồ đã render dưới dạng SVG/PNG hoặc lưu mã nguồn diagram để dễ review.

Ví dụ Mermaid:

~~~mermaid
flowchart LR
  Client["Developer / Client"]
  Gateway["API Gateway"]
  Service["Payments API"]
  Database[("Payments DB")]

  Client --> Gateway
  Gateway --> Service
  Service --> Database
~~~

Không nên giả định mọi code fence `mermaid` đều được render tự động trong TechDocs. Các cách triển khai phổ biến gồm:

- Dùng TechDocs Addon Mermaid để render trong trình duyệt.
- Dùng Kroki để render sơ đồ trong quá trình build.
- Dùng `markdown-inline-mermaid` cùng Mermaid CLI trong custom build image.

`markdown-inline-mermaid` không thuộc danh sách extension mặc định được TechDocs cho phép. Nếu sử dụng, phải cài extension và dependency cần thiết trong build image, khai báo extension trong `mkdocs.yml` và cho phép rõ ràng qua cấu hình `dangerouslyAllowAdditionalExtensions` hoặc tùy chọn CLI tương ứng.

PlantUML có hướng dẫn hỗ trợ trong TechDocs. Sơ đồ có thể nhúng trực tiếp trong Markdown hoặc tham chiếu file `.puml`/`.pu`. Khi dùng `!include`, bảo đảm file được tham chiếu nằm trong source tree được tải về và build image có đủ dependency.

### 10.1. Chọn cách lưu sơ đồ

| Cách lưu | Ưu điểm | Điểm cần kiểm tra |
| --- | --- | --- |
| SVG/PNG đã render | Dễ hiển thị, ít phụ thuộc plugin lúc build | Khó review thay đổi nếu chỉ commit ảnh |
| Mermaid/PlantUML source | Diff trong Git rõ, dễ cập nhật | Cần engine/addon và cấu hình phù hợp |
| Kroki service | Hỗ trợ nhiều ngôn ngữ sơ đồ | Phải quản lý endpoint và dữ liệu gửi ra ngoài |

Nếu sơ đồ chứa thông tin nhạy cảm như topology mạng nội bộ, endpoint, tên cluster hoặc luồng bảo mật, không gửi nội dung tới dịch vụ render công khai. Dùng renderer được tổ chức kiểm soát hoặc commit ảnh đã render theo quy trình phù hợp.

## 11. CSS, theme và tài nguyên giao diện

MkDocs cho phép thêm CSS hoặc JavaScript qua cấu hình. Ví dụ:

~~~yaml
extra_css:
  - assets/stylesheets/extra.css

extra_javascript:
  - assets/javascripts/extra.js
~~~

Với `docs_dir: docs`, các file trên tương ứng:

~~~text
docs/
└── assets/
    ├── stylesheets/
    │   └── extra.css
    └── javascripts/
        └── extra.js
~~~

Không thêm JavaScript chỉ để trang trí nếu CSS hoặc Markdown chuẩn đã đáp ứng nhu cầu. JavaScript chạy trong trang tài liệu làm tăng bề mặt bảo mật và có thể bị giới hạn bởi sanitizer hoặc frontend của TechDocs.

TechDocs có frontend và theme riêng. Không giả định có thể thay toàn bộ theme Material như một site MkDocs độc lập; kiểm tra các tùy chọn theme được TechDocs hỗ trợ và giao diện kết quả sau khi build. Nếu CSS không có hiệu lực, xem đường dẫn tương đối, log build và giới hạn sanitization trước khi thêm workaround.

## 12. Plugin và Markdown extension trong môi trường TechDocs

MkDocs có hệ sinh thái plugin rộng, nhưng TechDocs không tự động cho phép mọi plugin được khai báo trong `mkdocs.yml`.

Mặc định, TechDocs cho phép một tập plugin giới hạn, bao gồm `techdocs-core`, `search`, `material/search`, `redirects`, `group` và `material/group`. Plugin khác có thể bị loại bỏ và tạo warning khi build.

Nếu thật sự cần plugin bổ sung, cấu hình allowlist ở `app-config.yaml`:

~~~yaml
techdocs:
  generator:
    mkdocs:
      dangerouslyAllowAdditionalPlugins:
        - plugin-da-duoc-audit
~~~

Tương tự, extension Markdown ngoài nhóm mặc định có thể cần `dangerouslyAllowAdditionalExtensions`.

Chỉ cho phép plugin/extension đã được kiểm tra. Plugin MkDocs chạy trong quá trình build và có thể thực hiện request mạng hoặc thực thi code; không nên cho phép mọi plugin chỉ để làm một hiệu ứng hiển thị. Nếu cần plugin, hãy:

1. Xác định chức năng thực sự cần.
2. Kiểm tra nguồn, phiên bản và dependency.
3. Đánh giá hành vi mạng và quyền filesystem.
4. Đưa plugin vào build image có version được pin.
5. Cho phép đúng tên plugin/extension trong cấu hình.
6. Kiểm tra kết quả build và warning.

## 13. Kiểm tra điều hướng, liên kết và tài nguyên trước khi publish

Một site có thể build thành công nhưng vẫn có link hỏng hoặc ảnh thiếu. Hãy kiểm tra cả cấu trúc và nội dung.

Checklist review:

- `mkdocs.yml` nằm trong thư mục mà `techdocs-ref` trỏ tới.
- `docs_dir` trỏ tới thư mục có `index.md`.
- Mọi đường dẫn trong `nav` tồn tại và tính từ `docs_dir`.
- Trang cần đọc được đã được thêm vào nav hoặc có link nội bộ rõ ràng.
- Link Markdown tính từ vị trí file nguồn.
- Anchor trong link tồn tại và khớp heading.
- Ảnh có mặt trong Git và đường dẫn tương đối đúng.
- Tên file và path có cùng chữ hoa/thường.
- Không có symlink trỏ ra ngoài source tree.
- Không có secret hoặc dữ liệu production trong screenshot.
- Plugin và extension đều nằm trong allowlist.
- Warning về page không được đưa vào nav hoặc link không tồn tại đã được xử lý.

MkDocs có các mức validation cho navigation và links; ở phiên bản hỗ trợ, có thể cấu hình warning cho link không tồn tại, anchor sai hoặc file bị bỏ khỏi nav. Dùng chế độ strict trong quá trình kiểm tra nếu build image hỗ trợ, để warning quan trọng làm pipeline thất bại.

## 14. Preview và build tài liệu TechDocs

Nên preview tài liệu trước khi merge. TechDocs CLI có thể chạy server xem trước và tự reload khi nội dung thay đổi:

~~~bash
npx @techdocs/cli serve
~~~

Chạy lệnh trong thư mục chứa `mkdocs.yml` của entity. Kiểm tra:

- Trang chủ hiển thị đúng.
- Navigation đúng thứ tự và cấp lồng nhau.
- Link nội bộ chuyển tới trang đúng.
- Ảnh và sơ đồ được render.
- Code block, admonition và bảng hiển thị đúng.
- Không có lỗi hoặc warning đáng chú ý trong build output.

Có thể dùng lệnh generate của TechDocs CLI để kiểm tra build artifact theo môi trường đã cài đặt:

~~~bash
npx @techdocs/cli generate
~~~

Khi cần so sánh với kết quả trên Backstage, kiểm tra cả TechDocs backend, generator image, publisher và annotation của entity. Preview thành công bằng một môi trường local không bảo đảm build production có cùng plugin hoặc extension; nên giữ phiên bản build image và dependencies đồng nhất.

## 15. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| TechDocs không tìm thấy cấu hình | `techdocs-ref` trỏ sai thư mục | Kiểm tra `dir:` hoặc `url:` và vị trí `mkdocs.yml` |
| Không tìm thấy trang chủ | Thiếu `docs/index.md` hoặc `docs_dir` sai | Tạo index và kiểm tra `docs_dir` |
| Menu không theo thứ tự mong muốn | Không khai báo `nav` | Khai báo navigation tường minh |
| MkDocs báo file không có trong nav | Có Markdown mới nhưng chưa thêm nav | Thêm trang hoặc khai báo chủ ý ngoài nav |
| Link nội bộ mở sai | Dùng path tuyệt đối hoặc tính sai relative path | Dùng link tương đối từ file nguồn |
| Ảnh không hiển thị | Sai path, khác chữ hoa/thường hoặc file chưa commit | Kiểm tra path từ Markdown và Git status |
| Sơ đồ Mermaid hiện nguyên code | Chưa cài addon/extension hoặc chưa được allow | Cấu hình cách render Mermaid và build image |
| Plugin không hoạt động | Plugin bị TechDocs loại khỏi allowlist | Audit rồi cho phép đúng plugin |
| Extension Markdown không chạy | Extension chưa được cài hoặc bị lọc | Kiểm tra build image và allowlist extension |
| CSS không áp dụng | `extra_css` sai path hoặc file không nằm trong `docs_dir` | Kiểm tra đường dẫn tương đối và build output |
| Build lỗi do symlink | Link trỏ ra ngoài source tree | Thay bằng file trong source tree |
| Build local khác production | Khác phiên bản MkDocs, plugin hoặc image | Đồng bộ generator và kiểm tra config thực tế |

## 16. Bài thực hành: tạo bộ tài liệu Payments API có điều hướng và hình ảnh

### Mục tiêu

Tạo bộ TechDocs cho component Payments API, gồm trang bắt đầu, kiến trúc, vận hành, hình ảnh và navigation nhiều cấp.

### Bước 1 — Tạo cấu trúc

~~~text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    ├── index.md
    ├── getting-started/
    │   ├── index.md
    │   └── local-development.md
    ├── architecture/
    │   ├── index.md
    │   └── data-flow.md
    ├── operations/
    │   └── runbook.md
    └── assets/
        └── images/
            └── payment-flow.svg
~~~

### Bước 2 — Cấu hình annotation

Trong `catalog-info.yaml`, khai báo:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

### Bước 3 — Viết mkdocs.yml

~~~yaml
site_name: Payments API
site_description: Tài liệu phát triển và vận hành Payments API

docs_dir: docs
site_dir: site

nav:
  - Home: index.md
  - Bắt đầu:
      - Tổng quan: getting-started/index.md
      - Chạy local: getting-started/local-development.md
  - Kiến trúc:
      - Tổng quan: architecture/index.md
      - Data flow: architecture/data-flow.md
  - Vận hành:
      - Runbook: operations/runbook.md

plugins:
  - techdocs-core

markdown_extensions:
  - admonition
  - pymdownx.details
  - pymdownx.superfences
~~~

### Bước 4 — Viết trang chủ và liên kết

Trong `docs/index.md`:

~~~markdown
# Payments API

Tài liệu dành cho developer và đội vận hành Payments API.

## Bắt đầu

- [Tổng quan](getting-started/index.md)
- [Chạy local](getting-started/local-development.md)

## Kiến trúc

- [Data flow](architecture/data-flow.md)

## Vận hành

- [Runbook](operations/runbook.md)
~~~

### Bước 5 — Thêm hình ảnh

Trong `docs/architecture/data-flow.md`:

~~~markdown
# Luồng xử lý thanh toán

Sơ đồ mô tả luồng request từ gateway tới service và database.

![Luồng xử lý thanh toán](../assets/images/payment-flow.svg)
~~~

Kiểm tra `payment-flow.svg` được commit và không chứa thông tin nhạy cảm.

### Bước 6 — Preview và xác minh

1. Chạy `npx @techdocs/cli serve` từ thư mục chứa `mkdocs.yml`.
2. Mở trang chủ và đi qua từng mục nav.
3. Mở trang data flow và xác minh ảnh.
4. Thử sửa một link thành đường dẫn không tồn tại để xác nhận validation phát hiện lỗi.
5. Chạy build trong môi trường gần với generator production.
6. Commit nguồn Markdown, hình ảnh và `mkdocs.yml`; không commit thư mục `site/`.
7. Merge thay đổi và kiểm tra TechDocs từ entity Payments API trong Backstage.

### Ma trận kiểm thử

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| `techdocs-ref: dir:.` đúng vị trí | TechDocs tải được nguồn |
| Có `docs/index.md` | Trang chủ được tạo |
| `nav` trỏ tới file tồn tại | Menu hiển thị đúng |
| Link Markdown tương đối hợp lệ | Điều hướng tới đúng trang |
| Ảnh nằm trong source tree | Ảnh được hiển thị |
| Link hoặc ảnh sai path | Build validation cảnh báo hoặc thất bại theo cấu hình |
| Mermaid chưa có renderer | Code fence không được giả định tự render |
| Plugin ngoài allowlist | Bị loại bỏ cho tới khi được audit và cho phép |
| Symlink trỏ ra ngoài source tree | TechDocs từ chối source |
| Build hoàn tất | Tài liệu xuất hiện ở TechDocs của entity |

## 17. Checklist trước khi phát hành TechDocs

- [ ] `catalog-info.yaml` có `backstage.io/techdocs-ref` đúng vị trí.
- [ ] `mkdocs.yml` nằm trong thư mục nguồn được annotation trỏ tới.
- [ ] `site_name` được khai báo.
- [ ] `docs_dir` trỏ đúng thư mục Markdown.
- [ ] Có `docs/index.md` hoặc index tương ứng trong docs_dir.
- [ ] `nav` có thứ tự và nhóm trang dễ hiểu.
- [ ] Mọi đường dẫn trong `nav` tính từ docs_dir và tồn tại.
- [ ] Link nội bộ dùng đường dẫn tương đối từ trang nguồn.
- [ ] Heading và anchor được kiểm tra.
- [ ] Ảnh được lưu trong repository, có alt text và path hợp lệ.
- [ ] Ảnh đã được tối ưu và loại bỏ thông tin nhạy cảm.
- [ ] Sơ đồ dùng renderer đã được cấu hình và kiểm tra.
- [ ] Plugin và Markdown extension nằm trong allowlist đã audit.
- [ ] `extra_css` và tài nguyên bổ sung có đường dẫn đúng.
- [ ] Không commit HTML build output vào source.
- [ ] Không có symlink trỏ ra ngoài source tree.
- [ ] Preview và build không còn warning quan trọng.
- [ ] Kết quả trên local/CI phù hợp với TechDocs generator production.

## Tài liệu tham khảo

- [Backstage — Creating and Publishing Documentation](https://backstage.io/docs/features/techdocs/creating-and-publishing/): cấu trúc `mkdocs.yml`, `docs/`, `index.md` và annotation `techdocs-ref`.
- [Backstage — TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/): giá trị `dir:`/`url:`, cấu trúc source, PlantUML, Mermaid và plugin bổ sung.
- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/): generator, plugin allowlist, Markdown extension và các tùy chọn MkDocs.
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/): preview và generate tài liệu.
- [MkDocs — Configuration](https://www.mkdocs.org/user-guide/configuration/): `site_name`, `docs_dir`, `site_dir`, `nav`, CSS và validation.
- [MkDocs — Writing Your Docs](https://www.mkdocs.org/user-guide/writing-your-docs/): tổ chức Markdown, navigation và internal links.

> **Lưu ý phiên bản:** TechDocs sử dụng MkDocs và `techdocs-core` theo phiên bản generator image mà môi trường đang chạy. Một số tùy chọn validation, navigation và Markdown extension chỉ có ở phiên bản MkDocs mới hơn. Kiểm tra phiên bản trong build image và tài liệu tương ứng trước khi đưa cấu hình mới vào production.
