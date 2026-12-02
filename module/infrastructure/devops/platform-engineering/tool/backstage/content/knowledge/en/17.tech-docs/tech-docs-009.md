# Kiểm tra liên kết, tài nguyên tĩnh và metadata tài liệu

## Mục tiêu học tập

Sau bài học thuộc chương **TechDocs** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Kiểm tra cấu trúc nguồn tài liệu, cấu hình MkDocs và annotation kết nối TechDocs với Catalog entity.
2. Phát hiện liên kết nội bộ sai đường dẫn, anchor không tồn tại, trang không nằm trong navigation và liên kết tuyệt đối dễ hỏng.
3. Quản lý ảnh, sơ đồ, PDF, file tải xuống và các tài nguyên tĩnh khác trong tài liệu.
4. Phân biệt metadata của Software Catalog, metadata trong mkdocs.yml, front matter của từng trang và metadata được sinh ra khi build.
5. Dùng techdocs-cli để preview, generate và publish tài liệu.
6. Tổ chức kiểm tra link, asset, metadata và entity reference trong CI/CD.
7. Xử lý trang bị đổi tên, đường dẫn tài liệu nằm trong thư mục con, tài liệu dùng chung và lỗi hiển thị trên TechDocs Reader.

## 1. Vì sao phải kiểm tra cả liên kết, tài nguyên và metadata?

Trong DEVOPS_BACKSTAGE, TechDocs đưa tài liệu kỹ thuật đến gần Component, API, System và Resource trong Software Catalog. Developer có thể mở hướng dẫn triển khai, runbook, sơ đồ kiến trúc hoặc quy trình xử lý sự cố ngay từ trang entity.

Một tài liệu có thể build thành công nhưng vẫn không hữu ích nếu:

- Link đến trang hướng dẫn khác trả về 404.
- Link tới một heading không còn tồn tại sau khi đổi tiêu đề.
- Ảnh hoặc PDF không được đưa vào thư mục nguồn.
- Một trang tồn tại nhưng không xuất hiện trong navigation.
- Entity trỏ nhầm repository hoặc thư mục tài liệu.
- Tài liệu được publish dưới entity reference khác với entity mà người dùng đang mở.
- Tên site, tiêu đề trang, owner hoặc repository link không nhất quán.

Vì vậy, chất lượng TechDocs cần được xác minh ở ba lớp:

| Lớp | Nội dung kiểm tra | Câu hỏi chính |
| --- | --- | --- |
| Liên kết | Markdown links, anchors, navigation, URL bên ngoài | Người đọc có đến đúng trang hoặc tài nguyên không? |
| Tài nguyên tĩnh | Ảnh, SVG, PDF, file mẫu, file tải xuống | File có được đóng gói và phục vụ đúng đường dẫn không? |
| Metadata | Catalog annotations, MkDocs config, page metadata, build metadata | Site được tạo từ đúng nguồn và gắn với đúng entity không? |

Một quy trình kiểm tra tốt cần xem cả source repository và site đã được generate. Chỉ nhìn file Markdown không thể chứng minh URL sau khi build đã được rewrite đúng hoặc asset thực sự có mặt trong output.

## 2. Cấu trúc nguồn TechDocs cần được xác minh

Một cấu trúc phổ biến đặt tài liệu cùng repository với Component:

~~~text
payments-api/
  catalog-info.yaml
  mkdocs.yml
  docs/
    index.md
    architecture/
      overview.md
      data-flow.md
    operations/
      deployment.md
      incident-response.md
    images/
      architecture.svg
      deployment-flow.png
    downloads/
      api-contract.pdf
      sample-config.yaml
~~~

Các file có vai trò khác nhau:

- catalog-info.yaml mô tả entity trong Software Catalog và chỉ ra nguồn TechDocs.
- mkdocs.yml cấu hình tên site, navigation, thư mục tài liệu và plugin.
- docs/ chứa các trang Markdown cùng tài nguyên tĩnh.
- docs/index.md là trang vào mặc định trong ví dụ này.
- Các thư mục con giúp tổ chức tài liệu và giữ đường dẫn tương đối dễ hiểu.

MkDocs mặc định dùng thư mục docs làm docs_dir. Có thể đổi tên thư mục này trong mkdocs.yml; khi đó navigation và các đường dẫn phải được kiểm tra theo cấu hình mới.

### 2.1. Kiểm tra entry point

Tối thiểu cần có trang đầu vào mà MkDocs có thể render. Thông thường đó là docs/index.md. Một số cấu hình cũng có thể dùng README.md làm trang index theo quy tắc của MkDocs.

Không chỉ kiểm tra file có tồn tại. Hãy xác minh:

- File được viết bằng Markdown mà engine hỗ trợ.
- Nội dung có tiêu đề và mô tả đủ để người đọc nhận biết.
- Trang có liên kết tới những chủ đề quan trọng.
- Tên file và đường dẫn khớp với navigation.
- Trang không bị loại khỏi build bởi cấu hình exclude_docs hoặc quy tắc tương ứng.

### 2.2. Symlink phải nằm trong source tree

TechDocs kiểm tra symbolic link trong toàn bộ cây nguồn. Symlink phải resolve tới file hoặc thư mục nằm bên trong source tree được tải về; nếu trỏ ra ngoài cây đó, TechDocs từ chối build.

Điều này cũng áp dụng cho symlink nằm ngoài docs_dir vì một số MkDocs extension có thể đọc file ở nơi khác trong repository. Trước khi đưa symlink vào tài liệu, hãy kiểm tra đích thực tế của nó trong CI environment, đặc biệt trên Windows và Linux vì cách xử lý path và chữ hoa/chữ thường có thể khác nhau.

## 3. Metadata kết nối Catalog entity với TechDocs

TechDocs cần biết tài liệu thuộc entity nào và source files nằm ở đâu. Phần kết nối chính được khai báo trong annotation của catalog-info.yaml.

Ví dụ Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: default
  title: Payments API
  description: API xử lý giao dịch thanh toán
  tags:
    - backend
    - payments
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

Annotation backstage.io/techdocs-ref cho TechDocs biết vị trí tải source files để generate tài liệu. Trong cấu trúc trên, giá trị dir:. nghĩa là mkdocs.yml và thư mục tài liệu nằm cùng cấp với catalog-info.yaml.

### 3.1. Các dạng techdocs-ref

| Giá trị | Ý nghĩa | Cấu trúc phù hợp |
| --- | --- | --- |
| dir:. | Tài liệu nằm trong cùng thư mục với catalog-info.yaml | catalog-info.yaml, mkdocs.yml và docs/ cùng cấp |
| dir:./documentation | mkdocs.yml và docs/ nằm trong thư mục documentation | Repository có thư mục tài liệu riêng |
| url:<location> | Nguồn tài liệu nằm tại một location URL riêng | Tài liệu tách khỏi repository của entity |

Ví dụ tài liệu nằm trong thư mục con:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:./documentation
~~~

Cây thư mục tương ứng:

~~~text
payments-api/
  catalog-info.yaml
  src/
  documentation/
    mkdocs.yml
    docs/
      index.md
~~~

Trong trường hợp nguồn tài liệu nằm ở repository hoặc location khác, có thể dùng dạng url: theo location reference mà URL Reader của Backstage hỗ trợ. Cú pháp URL cụ thể phụ thuộc provider, ví dụ GitHub, GitLab, Bitbucket hoặc Azure DevOps. Khi trỏ tới một thư mục con qua URL, giữ dấu / cuối đường dẫn để việc phân giải relative path nhất quán.

Không nên dùng URL tới trang HTML đã render của TechDocs làm techdocs-ref. Annotation này phải trỏ tới source repository/location để TechDocs tải file nguồn và generate site.

### 3.2. Entity reference và vị trí publish

TechDocs site được lưu theo entity triplet:

~~~text
namespace/kind/name
~~~

Ví dụ:

~~~text
default/Component/payments-api
~~~

Khi dùng lệnh publish, giá trị --entity phải khớp namespace, kind và name của entity trong Catalog. Nếu entity không khai báo namespace, namespace mặc định là default. Các giá trị dùng để lưu trữ có tính phân biệt chữ hoa/chữ thường; hãy dùng đúng giá trị từ catalog-info.yaml.

Một lỗi thường gặp là build tài liệu cho default/Component/payments-api nhưng publish nhầm sang default/Component/payment-api hoặc namespace khác. Lệnh publish có thể hoàn tất nhưng trang TechDocs người dùng mở vẫn không thấy site tương ứng.

### 3.3. Tài liệu dùng chung giữa nhiều entity

Nếu nhiều Component dùng chung tài liệu của một entity cha, có thể khai báo annotation:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-entity: system:default/payments-platform
~~~

Khi đó entity hiện tại tham chiếu tới entity sở hữu TechDocs. Để mở sâu vào một trang cụ thể của tài liệu dùng chung, có thể dùng thêm:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-entity: system:default/payments-platform
    backstage.io/techdocs-entity-path: /runbooks/on-call/
~~~

Đây là cách tránh sao chép cùng một bộ tài liệu cho nhiều Component. Hãy kiểm tra entity reference có tồn tại và đúng namespace/kind/name. Nếu path được chỉ định không tồn tại trong site của entity đích, deep link sẽ dẫn tới trang không mong muốn hoặc lỗi điều hướng.

### 3.4. Chọn documentation engine

Annotation backstage.io/techdocs-engine cho phép chọn engine theo entity, nếu engine đó đã được đăng ký trong TechDocs backend.

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
    backstage.io/techdocs-engine: mkdocs
~~~

MkDocs là engine mặc định. TechDocs hiện cũng có module Zensical ở trạng thái experimental. Nếu chọn engine không được cài hoặc không được đăng ký, quá trình generate sẽ thất bại. Nếu không cần chọn engine riêng, có thể bỏ annotation và dùng techdocs.generator.defaultEngine của app-config.yaml.

Engine được dùng để generate phải nhất quán giữa môi trường local, CI và backend. Nếu CI generate bằng Zensical nhưng Backstage backend không có engine tương ứng, hoặc metadata site được tạo bởi engine khác với cấu hình backend, quá trình phục vụ tài liệu có thể gặp lỗi.

## 4. Phân biệt các lớp metadata tài liệu

Có nhiều loại metadata cùng xuất hiện trong một TechDocs site. Không nên đặt tất cả thông tin vào Catalog annotation hoặc nhầm tên site với tên entity.

| Nơi khai báo | Ví dụ | Vai trò |
| --- | --- | --- |
| catalog-info.yaml metadata | name, namespace, title, description, tags | Định danh và mô tả entity trong Catalog |
| catalog-info.yaml spec | owner, type, lifecycle | Quan hệ sở hữu và phân loại phần mềm |
| Catalog annotation | backstage.io/techdocs-ref | Xác định nguồn tài liệu |
| Catalog annotation | backstage.io/techdocs-entity | Tham chiếu entity sở hữu tài liệu |
| Catalog annotation | backstage.io/techdocs-engine | Chọn engine đã đăng ký |
| mkdocs.yml | site_name, site_description, nav | Cấu hình site và navigation |
| mkdocs.yml | repo_url, edit_uri | Liên kết tới repository và vị trí chỉnh sửa |
| Markdown front matter | title, summary, authors, date | Metadata của từng trang |
| techdocs_metadata.json | site_name, engine, etag | Metadata do bước generate tạo ra |

### 4.1. Metadata của Catalog entity

Các trường metadata.title và metadata.description mô tả entity trên Catalog. Chúng giúp người dùng nhận diện Component và hiểu mục đích của nó.

spec.owner, spec.type và spec.lifecycle phục vụ mô hình Software Catalog. Ví dụ Component có owner là group:default/payments và lifecycle production. Những giá trị này không tự động trở thành site_name hoặc tiêu đề của từng trang Markdown.

### 4.2. Metadata của MkDocs site

Ví dụ mkdocs.yml:

~~~yaml
site_name: Payments API Documentation
site_description: Hướng dẫn phát triển, vận hành và xử lý sự cố Payments API
docs_dir: docs

repo_url: https://github.com/acme/payments-api
edit_uri: edit/main/docs/

nav:
  - Tổng quan: index.md
  - Kiến trúc:
      - Tổng thể: architecture/overview.md
      - Luồng dữ liệu: architecture/data-flow.md
  - Vận hành:
      - Triển khai: operations/deployment.md
      - Xử lý sự cố: operations/incident-response.md

plugins:
  - techdocs-core
~~~

site_name là tên của site tài liệu. site_description mô tả site. nav xác định cấu trúc menu. repo_url và edit_uri giúp tạo liên kết quay về repository hoặc vị trí chỉnh sửa nếu provider và cấu hình TechDocs hỗ trợ.

TechDocs có thể tự thêm plugin techdocs-core vào cấu hình MkDocs nếu plugin chưa được khai báo, tùy cấu hình backend. Dù vậy, khai báo rõ plugin trong repository thường giúp người đọc hiểu site đang dùng tích hợp nào.

### 4.3. Metadata của từng trang Markdown

MkDocs hỗ trợ YAML front matter ở đầu file:

~~~markdown
---
title: Triển khai Payments API
summary: Các bước triển khai service lên môi trường staging và production
authors:
  - Platform Engineering
date: 2026-11-30
---

# Triển khai Payments API

Nội dung hướng dẫn...
~~~

MkDocs xác định title của trang theo thứ tự ưu tiên: title trong nav, title trong front matter, heading cấp 1 đầu tiên, rồi tới tên file. Vì vậy, title khai báo trong nav có thể ghi đè title trong front matter.

Metadata front matter có thể được theme hoặc extension sử dụng. Không giả định mọi trường đều được hiển thị tự động trên giao diện TechDocs; hãy kiểm tra theme và extension của phiên bản đang chạy.

### 4.4. Metadata sinh ra khi build

TechDocs CLI generate tạo file techdocs_metadata.json trong output site. File này có thể chứa site_name, engine và etag/content hash để nhận diện nội dung được generate.

Không sửa file này bằng tay. Khi source hoặc engine thay đổi, hãy chạy lại generate để metadata phản ánh output mới. Nếu CI dùng --etag để gắn commit SHA, hãy bảo đảm giá trị đó tương ứng với source tree đã được build.

## 5. Kiểm tra liên kết nội bộ giữa các trang

MkDocs hỗ trợ liên kết Markdown thông thường và tự chuyển relative link tới trang HTML phù hợp khi generate site.

Ví dụ cấu trúc:

~~~text
docs/
  index.md
  architecture/
    overview.md
    data-flow.md
  operations/
    deployment.md
~~~

Từ index.md, liên kết tới trang kiến trúc:

~~~markdown
[Kiến trúc hệ thống](architecture/overview.md)
~~~

Từ architecture/overview.md, liên kết tới trang triển khai:

~~~markdown
[Xem hướng dẫn triển khai](../operations/deployment.md)
~~~

Dùng relative path tính từ file Markdown hiện tại. Đây là quy ước an toàn vì MkDocs có thể điều chỉnh link khi tạo site và khi site được phục vụ dưới đường dẫn TechDocs của Backstage.

### 5.1. Tránh link nội bộ bắt đầu bằng dấu /

Ví dụ dễ gây lỗi:

~~~markdown
[Triển khai](/operations/deployment.md)
~~~

Theo hành vi mặc định của MkDocs, absolute path không được tự điều chỉnh như relative link và có thể hoạt động ở local nhưng hỏng khi deploy dưới subpath.

Ưu tiên:

~~~markdown
[Triển khai](../operations/deployment.md)
~~~

MkDocs 1.6 có tùy chọn validation.links.absolute_links: relative_to_docs để hiểu link bắt đầu bằng / là tương đối với docs_dir. Chỉ dùng cách này khi engine/version thực tế hỗ trợ và cấu hình TechDocs cho phép. Nếu không cần, relative path vẫn là lựa chọn dễ di chuyển nhất.

### 5.2. Kiểm tra anchor tới heading

Ví dụ:

~~~markdown
[Kiểm tra quyền truy cập](../operations/deployment.md#kiem-tra-quyen-truy-cap)
~~~

MkDocs tạo anchor từ nội dung heading, thường chuyển chữ thường, thay khoảng trắng bằng dấu gạch ngang và chuẩn hóa ký tự không được hỗ trợ. Nếu đổi heading, anchor cũ có thể không còn tồn tại.

Khi đổi tiêu đề trang hoặc heading:

- Tìm các liên kết nội bộ đang trỏ tới anchor cũ.
- Cập nhật link ở các trang cùng site.
- Kiểm tra link từ tài liệu của Component khác.
- Duy trì redirect hoặc permalink nếu URL cũ đã được chia sẻ rộng rãi.

Có thể bật permalink trong toc extension để hiển thị biểu tượng liên kết cạnh heading, giúp người đọc sao chép URL chính xác.

### 5.3. Navigation và link không giống nhau

nav trong mkdocs.yml định nghĩa menu điều hướng toàn site. Một file Markdown không được liệt kê trong nav vẫn có thể được build và truy cập nếu có link trực tiếp, nhưng nó không xuất hiện trong menu và không được đưa vào previous/next navigation.

Vì vậy cần kiểm tra hai việc riêng:

1. Mọi file dự kiến phải được build có tồn tại trong docs_dir.
2. Mọi trang quan trọng phải được đưa vào nav hoặc được liên kết rõ ràng từ trang khác.

Ví dụ:

~~~yaml
nav:
  - Tổng quan: index.md
  - Hướng dẫn:
      - Cài đặt: getting-started.md
      - Cấu hình: configuration.md
  - Vận hành:
      - Backup: operations/backup.md
~~~

Nếu file operations/backup.md bị đổi tên thành backup-and-restore.md mà nav chưa cập nhật, MkDocs có thể cảnh báo đường dẫn không tồn tại. Đây là lỗi cần phát hiện trong CI trước khi publish.

### 5.4. Link trong raw HTML

MkDocs không phân tích hoặc rewrite link bên trong raw HTML như cách nó xử lý Markdown link. Nếu tài liệu cần link nội bộ, hãy ưu tiên cú pháp Markdown chuẩn.

Nếu bắt buộc dùng HTML:

~~~html
<a href="../operations/deployment.md">Hướng dẫn triển khai</a>
~~~

Tác giả phải tự xác minh đường dẫn sau build vì MkDocs không đảm bảo link đó được validate hoặc chuyển đổi. Tránh dùng HTML khi Markdown đáp ứng được yêu cầu.

## 6. Kiểm tra liên kết bên ngoài

Liên kết bên ngoài thường trỏ tới:

- Tài liệu API của nhà cung cấp.
- GitHub/GitLab repository và Pull Request.
- Dashboard monitoring.
- CI/CD pipeline.
- Runbook hoặc hệ thống quản lý sự cố.
- RFC, ADR và tài liệu kiến trúc.

Ví dụ:

~~~markdown
[Tài liệu Kubernetes](https://kubernetes.io/docs/)
[Repository Payments API](https://github.com/acme/payments-api)
[Dashboard staging](https://grafana.example.com/d/payments-staging)
~~~

MkDocs kiểm tra tốt hơn các relative links tới file trong tài liệu. Việc một URL HTTPS bên ngoài còn truy cập được hay không cần một bước kiểm tra riêng trong CI hoặc kiểm tra định kỳ.

### 6.1. Kiểm tra URL bên ngoài trong CI

Có thể dùng một công cụ link checker độc lập để gửi HTTP request và kiểm tra status của URL bên ngoài. Công cụ này không phải tính năng tự động của TechDocs.

Quy trình nên:

- Trích xuất link HTTP/HTTPS từ Markdown.
- Kiểm tra status code và redirect.
- Có timeout để không làm pipeline chờ vô hạn.
- Cho phép allowlist các host nội bộ cần VPN hoặc authentication.
- Loại trừ link có signed token, URL dùng một lần hoặc endpoint không dành cho bot.
- Báo cáo link hỏng kèm file và dòng nguồn.
- Không ghi credential hoặc query token vào log.

Không nên fail pipeline ngay khi một host bên ngoài tạm thời timeout. Có thể retry có giới hạn hoặc đánh dấu kiểm tra không xác định. Link tới tài liệu nội bộ vẫn cần được xác minh trong môi trường có quyền truy cập phù hợp.

### 6.2. Chuẩn hóa scheme và URL

Dùng HTTPS cho dịch vụ bên ngoài khi được hỗ trợ. Kiểm tra:

- URL không bị cắt hoặc chứa khoảng trắng không mã hóa.
- Không có username/password nhúng trong URL.
- Không đưa access token hoặc API key vào query string.
- URL dashboard không phụ thuộc session của một cá nhân.
- Link tới repository dùng hostname chính thức đã cấu hình.
- Link có thể mở từ trình duyệt của developer, không chỉ từ mạng CI.

### 6.3. Redirect và link cũ

Khi một trang được đổi tên hoặc chuyển thư mục, các link từ trang khác hoặc từ bên ngoài có thể tiếp tục trỏ tới URL cũ.

TechDocs hỗ trợ plugin mkdocs-redirects để tạo redirect map cho trang được đổi tên hoặc di chuyển trong cùng site. Plugin có thể thông báo trang cũ không còn được duy trì rồi chuyển người đọc tới trang mới.

Redirect bên ngoài không được hỗ trợ theo cách này. Nếu cấu hình redirect tới một URL ngoài site, người đọc sẽ được đưa về trang index của tài liệu.

Ví dụ redirect map:

~~~yaml
plugins:
  - techdocs-core
  - redirects:
      redirect_maps:
        old-deployment.md: operations/deployment.md
        runbook/incident.md: operations/incident-response.md
~~~

Trước khi dùng plugin, kiểm tra nó được cài trong engine/container của TechDocs và được phép trong cấu hình MkDocs. Nếu không thể cài plugin, có thể giữ một trang chuyển tiếp tại đường dẫn cũ với link tới nội dung mới.

## 7. Quản lý ảnh và tài nguyên tĩnh

MkDocs sao chép các file không phải Markdown trong docs_dir sang site output. Vì vậy, ảnh, PDF, sơ đồ, file mẫu và các tài nguyên khác nên được đặt trong cây tài liệu để chúng được đưa vào output.

Ví dụ:

~~~text
docs/
  index.md
  images/
    architecture.svg
    request-flow.png
  downloads/
    api-contract.pdf
    sample-values.yaml
  diagrams/
    deployment.mmd
~~~

### 7.1. Nhúng ảnh

Ví dụ trong Markdown:

~~~markdown
![Kiến trúc Payments API](images/architecture.svg)

![Luồng xử lý request](images/request-flow.png)
~~~

Đường dẫn tương đối được tính từ file Markdown hiện tại. Nếu file nằm trong docs/architecture/overview.md, link tới docs/images/architecture.svg phải là ../images/architecture.svg.

Dùng alt text mô tả nội dung ảnh để hỗ trợ accessibility và giúp người đọc hiểu khi ảnh không tải được.

### 7.2. Cung cấp file tải xuống

Với PDF, file cấu hình mẫu hoặc tài liệu tham khảo, dùng link tải:

~~~markdown
[Tải API contract](downloads/api-contract.pdf){: download }

[Tải cấu hình mẫu](downloads/sample-values.yaml){: download="sample-values.yaml" }
~~~

TechDocs hỗ trợ thuộc tính download trong cú pháp Markdown extension. Có thể chỉ định tên file tải xuống. Hãy thử trên TechDocs Reader thực tế vì hành vi tải file phụ thuộc browser và cách site được phục vụ.

Không đặt tài liệu nhạy cảm hoặc secret trong docs_dir chỉ vì muốn cung cấp file tải xuống. Mọi tài nguyên được publish cùng site có thể trở thành nội dung mà người có quyền đọc site truy cập được.

### 7.3. Kiểm tra asset trong build output

Sau khi generate, kiểm tra file được copy vào output directory:

~~~text
site/
  index.html
  architecture/
    overview/
      index.html
  assets/
  images/
    architecture.svg
  downloads/
    api-contract.pdf
  techdocs_metadata.json
~~~

Cấu trúc output cụ thể do MkDocs và theme quyết định. Không hardcode mọi file phải nằm dưới cùng một thư mục assets; hãy kiểm tra path thực tế được tham chiếu trong HTML đã generate.

Một checklist asset hữu ích:

- File tồn tại trong docs_dir.
- Link tương đối trỏ đúng từ trang nguồn.
- Tên file khớp chính xác cả chữ hoa/chữ thường.
- File được copy vào output site.
- HTML được generate tham chiếu đúng URL.
- File có kích thước hợp lý và tải được từ TechDocs Reader.
- File không chứa secret hoặc dữ liệu ngoài phạm vi chia sẻ.

### 7.4. Tối ưu ảnh và file lớn

Ảnh có độ phân giải quá lớn làm trang tải chậm. Trước khi commit:

- Resize ảnh theo kích thước hiển thị.
- Ưu tiên SVG cho sơ đồ vector khi phù hợp.
- Nén PNG/JPEG.
- Chia PDF lớn thành tài liệu nhỏ nếu có thể.
- Không commit video hoặc binary lớn nếu có phương án lưu trữ phù hợp hơn.
- Dùng tên file ổn định, chữ thường và dấu gạch ngang.

Nếu asset nằm ở một URL ngoài repository, TechDocs không đóng gói file đó như asset nội bộ. Người đọc sẽ phụ thuộc vào khả năng truy cập host bên ngoài và URL có thể hết hạn hoặc bị chặn.

### 7.5. JavaScript và nội dung động

TechDocs generate các file tĩnh như HTML, CSS và hình ảnh. Theo kiến trúc TechDocs, JavaScript được loại bỏ khỏi site output trước khi phục vụ trong Backstage vì lý do bảo mật.

Do đó, không thiết kế tài liệu dựa vào việc tự nhúng JavaScript tùy chỉnh vào trang Markdown để chạy khi người đọc mở site. Nếu cần nội dung tương tác, hãy dùng TechDocs Addon hoặc extension đã được hỗ trợ và cấu hình đúng theo phiên bản Backstage.

## 8. Kiểm tra cấu hình MkDocs và validation

MkDocs có thể cảnh báo khi navigation trỏ tới file không tồn tại, trang bị bỏ khỏi nav, link nội bộ sai hoặc anchor không tìm thấy.

Với MkDocs 1.6 trở lên, có thể cấu hình mức validation trong mkdocs.yml:

~~~yaml
validation:
  nav:
    omitted_files: warn
    not_found: warn
  links:
    not_found: warn
    anchors: warn
    absolute_links: warn
    unrecognized_links: warn
~~~

Các mục này giúp phát hiện:

- File có trong docs_dir nhưng không có trong nav.
- File được khai báo trong nav nhưng không tồn tại.
- Relative link trỏ tới Markdown file không tồn tại.
- Anchor không tồn tại trong trang đích hoặc trang hiện tại.
- Absolute link dễ hỏng khi deploy.
- Relative link không được MkDocs nhận diện.

Nếu muốn MkDocs 1.6 hiểu link bắt đầu bằng / là tương đối với docs_dir, có thể cấu hình:

~~~yaml
validation:
  links:
    absolute_links: relative_to_docs
    anchors: warn
    not_found: warn
    unrecognized_links: warn
~~~

Chỉ áp dụng khi phiên bản MkDocs trong engine thực tế hỗ trợ. Các giá trị validation và behavior có thể khác giữa các phiên bản cũ.

### 8.1. Strict mode

MkDocs CLI có tùy chọn strict. Khi bật, build sẽ dừng nếu có warning:

~~~bash
mkdocs build --strict
~~~

Đây là bước kiểm tra riêng khi môi trường build đã cài đúng MkDocs và các plugin tương ứng. Với TechDocs, hãy chạy thêm TechDocs CLI generate để kiểm chứng đúng pipeline và plugin mà Backstage sử dụng.

Không nên cho rằng mọi external URL đều được kiểm tra bởi MkDocs strict mode. External link checker cần được tổ chức như một bước CI riêng.

### 8.2. Cấu hình MkDocs có thể bị TechDocs kiểm soát

TechDocs backend áp dụng allowlist đối với cấu hình MkDocs và extension được phép. Một key hoặc plugin hợp lệ trong MkDocs thuần có thể không được chấp nhận trong TechDocs nếu chưa được hỗ trợ/cấu hình.

Trước khi thêm plugin hoặc key mới:

- Kiểm tra plugin có nằm trong techdocs-core hoặc engine hiện tại không.
- Kiểm tra cấu hình có được TechDocs cho phép không.
- Xác minh phiên bản container/engine trong CI và backend.
- Chỉ nới allowlist bằng cấu hình có review nếu thật sự cần.
- Không bật các tùy chọn dangerouslyAllow chỉ để che warning mà chưa hiểu tác động.

## 9. Preview và generate TechDocs site

TechDocs CLI giúp kiểm tra tài liệu trong môi trường gần với Backstage.

### 9.1. Preview local

Chạy từ thư mục chứa catalog-info.yaml và mkdocs.yml:

~~~bash
npx @techdocs/cli serve
~~~

Lệnh serve tạo môi trường preview giống TechDocs Reader hơn so với chỉ mở Markdown bằng editor. Mặc định CLI dùng Docker và techdocs-container để cài dependencies; có thể dùng --no-docker khi môi trường local đã cài đúng engine và plugin.

Kiểm tra:

- Navigation có đủ mục và đúng thứ tự.
- Link nội bộ mở đúng trang.
- Anchor đưa tới đúng heading.
- Ảnh và PDF tải được.
- Các trang có title/metadata phù hợp.
- Liên kết repository và edit page trỏ đúng host/branch.

### 9.2. Generate site

Ví dụ generate:

~~~bash
npx @techdocs/cli generate --source-dir . --output-dir ./site
~~~

Có thể thêm --no-docker nếu đã cài engine/dependencies ở môi trường chạy:

~~~bash
npx @techdocs/cli generate --no-docker --source-dir . --output-dir ./site
~~~

Generate dùng engine được chọn theo thứ tự: tham số --engine, annotation backstage.io/techdocs-engine của entity, sau đó tới MkDocs mặc định. Kết quả chứa site tĩnh và techdocs_metadata.json.

### 9.3. Kiểm tra output

Sau khi generate, xác minh:

- Có trang index được render.
- Mọi trang trong nav có HTML tương ứng.
- Ảnh và file tải xuống có mặt trong output.
- Các relative link đã được rewrite.
- Không còn placeholder hoặc path trỏ tới file không tồn tại.
- techdocs_metadata.json có entity/site/engine metadata như mong đợi.
- Entity triplet được dùng khi publish đúng với Catalog.

Có thể kiểm tra HTML output bằng browser hoặc một static file server. Đừng chỉ mở file HTML bằng file:// nếu site cần base path, search plugin hoặc TechDocs API để hoạt động đúng.

## 10. Publish và kiểm tra TechDocs trên Backstage

Trong kiến trúc khuyến nghị, CI/CD generate site và publish lên object storage như AWS S3, Google Cloud Storage hoặc Azure Blob Storage. TechDocs backend phục vụ nội dung từ storage ở chế độ read-only/external.

Ví dụ publish lên Google Cloud Storage:

~~~bash
npx @techdocs/cli publish \
  --publisher-type googleGcs \
  --storage-name "$TECHDOCS_BUCKET" \
  --entity default/Component/payments-api \
  --directory ./site \
  --skip-if-unchanged
~~~

Với AWS S3 hoặc Azure Blob Storage, thay publisher-type và storage name theo cấu hình. CI runner cần credential phù hợp để ghi vào bucket/container.

--skip-if-unchanged cho phép bỏ qua upload nếu etag của site hiện tại giống phiên bản đã publish. Generate tự tính content hash nếu không truyền etag khác.

### 10.1. CI nên chạy khi nào?

Workflow nên trigger khi source tài liệu thay đổi. Có thể theo dõi:

- docs/**.
- mkdocs.yml.
- catalog-info.yaml.
- File ảnh, sơ đồ, PDF và tài nguyên tĩnh.
- Các script hoặc plugin cấu hình build tài liệu.

Nếu workflow chỉ theo dõi docs/**/*.md, thay đổi mkdocs.yml hoặc ảnh mới có thể không kích hoạt publish.

Với Pull Request, có thể chạy validation và generate nhưng chưa publish site production. Chỉ publish từ branch đã được phê duyệt theo quy trình release của tổ chức.

### 10.2. Ví dụ các bước CI

~~~yaml
steps:
  - name: Checkout source
    uses: actions/checkout@v4

  - name: Generate TechDocs
    run: |
      npx @techdocs/cli generate \
        --no-docker \
        --source-dir . \
        --output-dir ./site

  - name: Verify generated assets
    run: |
      test -f site/techdocs_metadata.json
      test -f site/index.html
      test -f site/images/architecture.svg
~~~

Đây là skeleton minh họa. Cần cài engine và plugin tương ứng trong runner, xác định output path thực tế theo site đã generate và thêm bước link checker bên ngoài nếu tổ chức cần xác minh external URLs.

Publish là bước riêng, chỉ chạy sau khi validation/generate thành công và có quyền ghi storage.

## 11. Redirects, deep links và tài liệu dùng chung

### 11.1. Giữ link cũ sau khi đổi trang

Khi đổi tên hoặc chuyển một trang quan trọng, hãy:

1. Tìm các trang khác đang link tới path cũ.
2. Cập nhật relative links trong cùng repository.
3. Cập nhật nav.
4. Tạo redirect map nếu site có plugin mkdocs-redirects.
5. Kiểm tra link từ các entity khác và các tài liệu được chia sẻ bên ngoài.

Ví dụ:

~~~yaml
plugins:
  - techdocs-core
  - redirects:
      redirect_maps:
        old-api-guide.md: api/reference.md
        old-runbook.md: operations/incident-response.md
~~~

Redirect chỉ giúp chuyển người đọc trong phạm vi TechDocs site. Không dùng redirect map như một URL shortener hoặc proxy tới hệ thống ngoài.

### 11.2. Deep link tới tài liệu của entity khác

Nếu Component con sử dụng TechDocs của System cha, hãy kiểm tra:

- Annotation backstage.io/techdocs-entity trỏ tới đúng entity.
- Entity đích đã có TechDocs site được generate/publish.
- Annotation backstage.io/techdocs-entity-path trỏ tới path có thật nếu được khai báo.
- Entity reference dùng đúng namespace/kind/name.

Khi tài liệu được di chuyển, cập nhật entity-path và các link liên quan. Nếu không, trang Component có thể hiển thị tab TechDocs nhưng mở sai vị trí.

## 12. Kiểm tra metadata và nội dung trước khi merge

Một checklist metadata có thể được đưa vào pull request review:

| Trường | Kiểm tra |
| --- | --- |
| metadata.name | Đúng entity name và không đổi ngoài chủ đích |
| metadata.namespace | Đúng namespace; nếu bỏ trống hiểu là default |
| metadata.title | Tên entity rõ ràng, nhất quán với Catalog |
| metadata.description | Mô tả đúng phạm vi dịch vụ |
| spec.owner | Owner entity hợp lệ trong Catalog |
| backstage.io/techdocs-ref | Trỏ đúng source directory hoặc URL |
| backstage.io/techdocs-entity | Entity đích tồn tại nếu dùng tài liệu chung |
| backstage.io/techdocs-entity-path | Path đích tồn tại nếu deep link |
| backstage.io/techdocs-engine | Engine đã được đăng ký nếu có khai báo |
| site_name | Tên site rõ ràng |
| site_description | Mô tả đúng nội dung site |
| nav | Không thiếu trang quan trọng hoặc trỏ tới file đã xóa |
| repo_url | Repository đúng host/project |
| edit_uri | Branch và docs path đúng |
| page title | Không bị trùng hoặc thiếu ở trang quan trọng |

Không nên tự viết các annotation do Catalog tự quản lý như backstage.io/managed-by-location hoặc backstage.io/orphan. Các annotation đó có ý nghĩa vòng đời Catalog và thường được hệ thống tự thêm.

## 13. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Entity không có tab TechDocs | Thiếu techdocs-ref hoặc techdocs-entity | Kiểm tra annotation trong Catalog entity |
| TechDocs không tải được source | techdocs-ref sai, URL reader không đọc được host hoặc path | Đối chiếu source location và integration |
| Không tìm thấy mkdocs.yml | Annotation trỏ sai thư mục | Kiểm tra dir path và vị trí file |
| Trang chủ trống hoặc lỗi | Thiếu index.md hoặc nav sai | Kiểm tra docs_dir và entry point |
| Trang không xuất hiện trong menu | File chưa được khai báo trong nav | Thêm trang vào nav hoặc link từ trang khác |
| Link nội bộ trả 404 | Relative path sai hoặc file đã đổi tên | Tính lại path từ trang nguồn và cập nhật link |
| Anchor không hoạt động | Heading đổi hoặc anchor viết sai | Kiểm tra ID heading được MkDocs tạo |
| Link tuyệt đối hỏng sau deploy | Dùng path bắt đầu bằng / không được rewrite | Dùng relative path hoặc cấu hình validation phù hợp |
| External link timeout | Host ngoài không truy cập được từ CI | Kiểm tra mạng, allowlist hoặc retry |
| Ảnh không hiển thị | Asset thiếu, sai chữ hoa/chữ thường hoặc path sai | Kiểm tra file nguồn và HTML output |
| PDF không tải được | Link sai hoặc asset không nằm trong docs_dir | Kiểm tra output và download attribute |
| Redirect không hoạt động | Plugin chưa cài hoặc redirect map sai | Kiểm tra engine dependencies và map |
| Tài liệu dùng chung mở sai entity | techdocs-entity sai | Xác minh entity reference |
| Engine không được đăng ký | Annotation hoặc defaultEngine chọn engine chưa cài | Cài module hoặc đổi về engine đã đăng ký |
| Site cũ vẫn hiển thị | CI chưa publish, entity triplet sai hoặc storage chưa cập nhật | Kiểm tra etag, publish log và entity path |
| CI generate được nhưng Backstage không đọc | Storage credentials/path hoặc builder mode không khớp | Kiểm tra publisher config và techdocs.builder |

### 13.1. Entity có annotation nhưng không có tài liệu

Kiểm tra entity đã được Catalog ingest đúng chưa. Sau đó xác minh techdocs-ref, source repository có mkdocs.yml và docs entry point, cùng quyền URL Reader.

Nếu dùng builder external, annotation vẫn nên tồn tại trong descriptor để Backstage biết entity có TechDocs. Trong mô hình external builder, annotation không được dùng để backend tự generate tài liệu; site được tạo và publish từ CI.

### 13.2. Build thành công nhưng link hỏng

Kiểm tra riêng:

- MkDocs warning trong log.
- Link Markdown tương đối.
- Link tới anchor.
- Link nằm trong raw HTML.
- Link tuyệt đối bắt đầu bằng dấu /.
- Link external không truy cập được từ CI.
- URL có redirect hoặc yêu cầu authentication.

Build thành công không phải bằng chứng mọi external link đều hoạt động.

### 13.3. Asset có trong source nhưng không có trong site

Kiểm tra asset có nằm trong docs_dir không. File ở repository root nhưng ngoài docs_dir không tự động được copy vào site chỉ vì Markdown trỏ tới nó.

Nếu dùng MkDocs extension đọc file ngoài docs_dir, kiểm tra thêm đường dẫn và symlink. Mọi symlink phải resolve trong source tree. Sau generate, xác minh file thật có mặt trong output directory.

## 14. Quy trình kiểm tra hoàn chỉnh cho DEVOPS_BACKSTAGE

Một quy trình review tài liệu cho Component Payments API có thể thực hiện như sau:

1. Kiểm tra catalog-info.yaml: entity name, namespace, owner, title, description và techdocs-ref.
2. Kiểm tra mkdocs.yml: site_name, docs_dir, nav, repo_url, edit_uri và engine/plugin.
3. Kiểm tra docs/index.md cùng toàn bộ trang được nav tham chiếu.
4. Quét Markdown links, anchors và file path nội bộ.
5. Kiểm tra ảnh, sơ đồ, PDF và file mẫu có trong docs_dir.
6. Chạy link checker riêng cho external URLs.
7. Chạy techdocs-cli serve để xem site trong môi trường gần Backstage.
8. Chạy techdocs-cli generate trong CI.
9. Kiểm tra output HTML, static assets và techdocs_metadata.json.
10. Publish lên storage theo đúng entity triplet.
11. Mở Component trong Backstage và kiểm tra tab TechDocs, navigation, ảnh, download và các link chính.
12. Ghi nhận lỗi và yêu cầu owner cập nhật trước khi merge/release.

### 14.1. Ma trận kiểm thử tối thiểu

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Link tới trang cùng thư mục | Mở đúng trang |
| Link tới trang ở thư mục cha | Mở đúng trang sau khi build |
| Link tới heading | Cuộn tới đúng anchor |
| Link tới file không tồn tại | CI báo lỗi hoặc warning theo policy |
| Trang có trong docs nhưng thiếu nav | CI cảnh báo hoặc reviewer xác nhận có chủ đích |
| Link external trả 404 | External checker báo đúng URL và file nguồn |
| Ảnh SVG/PNG | Hiển thị trên TechDocs Reader |
| PDF download | Browser tải đúng file |
| Asset có chữ hoa/chữ thường khác nhau | CI phát hiện mismatch trước deploy |
| Entity ref sai | Publish validation thất bại hoặc site không xuất hiện ở entity mong muốn |
| Entity dùng docs của System cha | TechDocs mở đúng entity và path |
| Trang cũ đã chuyển | Redirect hoặc trang chuyển tiếp hoạt động |

## 15. Checklist production

- [ ] catalog-info.yaml định danh đúng entity và owner.
- [ ] backstage.io/techdocs-ref trỏ đúng source location.
- [ ] mkdocs.yml nằm đúng vị trí so với techdocs-ref.
- [ ] docs_dir và index page tồn tại.
- [ ] nav không trỏ tới file không tồn tại.
- [ ] Các trang quan trọng đều có navigation hoặc link dẫn tới.
- [ ] Relative Markdown links dùng đúng path.
- [ ] Anchor được kiểm tra sau khi đổi heading.
- [ ] Raw HTML links được kiểm tra thủ công hoặc bằng checker phù hợp.
- [ ] External URLs được kiểm tra riêng trong CI.
- [ ] Ảnh, SVG, PDF và file mẫu nằm trong docs_dir.
- [ ] Asset path khớp chữ hoa/chữ thường.
- [ ] File tải xuống không chứa dữ liệu nhạy cảm.
- [ ] Symlink không trỏ ra ngoài source tree.
- [ ] JavaScript tùy chỉnh không được giả định sẽ chạy trong TechDocs.
- [ ] site_name và site_description rõ ràng.
- [ ] repo_url và edit_uri trỏ đúng repository/branch/path.
- [ ] Engine được chọn đã được đăng ký trong backend/CI.
- [ ] techdocs-cli generate thành công.
- [ ] techdocs_metadata.json được generate.
- [ ] Publish dùng đúng namespace/kind/name.
- [ ] Backstage Reader hiển thị đúng site và tài nguyên.
- [ ] Redirect map được cập nhật khi trang bị di chuyển.
- [ ] CI chỉ publish production sau khi validation đạt.

## 16. Bài tập thực hành

Team Payments có Component payments-api với repository:

~~~text
payments-api/
  catalog-info.yaml
  mkdocs.yml
  docs/
    index.md
    architecture/
      overview.md
    operations/
      deployment.md
      incident-response.md
    images/
      payment-flow.svg
    downloads/
      api-contract.pdf
~~~

Một thay đổi gần đây đã đổi trang operations/deployment.md thành operations/release.md. Sau thay đổi, trang chủ còn link tới đường dẫn cũ, navigation chưa được cập nhật, ảnh payment-flow.svg không hiển thị và Component trong Catalog mở TechDocs của một entity khác.

Hãy thực hiện:

1. Xác minh metadata.name, namespace, owner và backstage.io/techdocs-ref.
2. Kiểm tra mkdocs.yml, docs_dir và nav.
3. Sửa relative link từ index.md tới operations/release.md.
4. Kiểm tra link anchor tới heading trong trang release.
5. Xác minh đường dẫn ảnh payment-flow.svg và file PDF.
6. Cập nhật navigation để phản ánh cấu trúc mới.
7. Thêm redirect cho đường dẫn deployment cũ nếu plugin hỗ trợ.
8. Kiểm tra entity triplet khi generate/publish.
9. Chạy techdocs-cli serve và generate.
10. Xác minh site output và mở lại tab TechDocs trong Backstage.

**Gợi ý đối chiếu:**

- Với tài liệu cùng repository, ưu tiên backstage.io/techdocs-ref: dir:.
- Relative link từ index.md tới operations/release.md là operations/release.md.
- Link từ trang con cần tính path tương đối theo file nguồn.
- Asset phải nằm trong docs_dir và được copy vào generated site.
- Redirect map chỉ xử lý đường dẫn nội bộ trong TechDocs site.
- Publish dùng namespace/kind/name chính xác của payments-api.
- Kiểm tra backstage.io/techdocs-entity nếu Component đang dùng tài liệu của entity khác.

## 17. Ghi nhớ

- TechDocs dùng Catalog annotation để tìm source, MkDocs để generate site và backend/storage để phục vụ nội dung.
- backstage.io/techdocs-ref xác định vị trí source; dir:. là lựa chọn thường dùng khi tài liệu nằm cạnh catalog-info.yaml.
- catalog-info.yaml, mkdocs.yml, Markdown front matter và techdocs_metadata.json là các lớp metadata khác nhau.
- nav điều khiển menu; file không có trong nav vẫn có thể được generate nhưng không xuất hiện trong navigation.
- Dùng relative Markdown links để MkDocs rewrite path đúng khi deploy.
- MkDocs 1.6 có validation cho nav, missing links, anchors và một số dạng absolute/unrecognized links.
- External link checking cần bước CI riêng; không mặc định TechDocs build sẽ truy cập mọi URL bên ngoài.
- Non-Markdown files trong docs_dir được copy sang site output.
- Download attribute giúp tạo link tải file tĩnh.
- Symlink phải resolve trong source tree; TechDocs từ chối symlink trỏ ra ngoài.
- backstage.io/techdocs-entity và backstage.io/techdocs-entity-path hỗ trợ tài liệu dùng chung và deep link.
- Dùng techdocs-cli serve để preview, generate để tạo site và publish để đưa site lên storage.
- Luôn kiểm tra entity triplet và site output sau publish.

## Tài liệu tham khảo

1. [Backstage — Creating and Publishing Documentation](https://backstage.io/docs/features/techdocs/creating-and-publishing/) — cấu trúc mkdocs.yml, docs directory, index.md, TechDocs source và symlink.
2. [Backstage — TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/) — techdocs-ref, tài liệu dùng chung, deep links, redirects và download links.
3. [Backstage — Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/) — backstage.io/techdocs-ref và backstage.io/techdocs-entity.
4. [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/) — serve, generate, publish, engine, etag và entity triplet.
5. [Backstage — Configuring CI/CD](https://backstage.io/docs/features/techdocs/configuring-ci-cd/) — quy trình generate và publish từ CI/CD.
6. [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/) — file tĩnh được phục vụ, storage và kiến trúc TechDocs.
7. [Backstage — TechDocs Configuration](https://backstage.io/docs/features/techdocs/configuration/) — generator, builder và engine configuration.
8. [MkDocs — Writing Your Docs](https://www.mkdocs.org/user-guide/writing-your-docs/) — relative links, navigation, images, media và page metadata.
9. [MkDocs — Configuration](https://www.mkdocs.org/user-guide/configuration/) — validation cho navigation, links, anchors và absolute paths.
10. [MkDocs — CLI](https://www.mkdocs.org/user-guide/cli/) — strict mode và các tùy chọn build.
