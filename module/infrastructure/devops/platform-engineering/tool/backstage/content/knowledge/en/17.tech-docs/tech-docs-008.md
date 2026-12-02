# Thiết lập liên kết chỉnh sửa hoặc phản hồi về nguồn

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích cách TechDocs tạo liên kết đến repository và file Markdown nguồn.
- Cấu hình repo_url và edit_uri trong mkdocs.yml.
- Chọn đúng branch, thư mục tài liệu và đường dẫn file cho GitHub hoặc GitLab.
- Thiết lập liên kết chỉnh sửa và liên kết phản hồi cho GitHub/GitLab tự host.
- Phân biệt liên kết nguồn tài liệu TechDocs với liên kết chỉnh sửa metadata của Software Catalog.
- Ẩn feedback link khi portal không muốn hiển thị chức năng này.
- Kiểm tra liên kết từ trang TechDocs của portal DEVOPS_BACKSTAGE.

## 1. Vì sao TechDocs cần liên kết về nguồn?

TechDocs theo triết lý docs like code: tài liệu được viết bằng Markdown, lưu cùng repository của phần mềm và được build thành website để đọc trong Backstage. Khi đọc một trang tài liệu, lập trình viên thường cần hai hành động tiếp theo:

- Edit this page: mở đúng file Markdown trong repository để sửa nội dung, tạo commit hoặc pull request theo quy trình của nhà cung cấp Git.
- Leave feedback: mở trang tạo issue của repository, điền sẵn tiêu đề và liên kết tới trang TechDocs đang xem để người đọc báo lỗi hoặc đề xuất cải tiến.

Hai liên kết này rút ngắn đường đi từ lúc phát hiện tài liệu sai đến nơi có thể sửa hoặc báo cáo. Chúng cũng giúp tài liệu có một nguồn chuẩn được quản lý bằng Git, review và lịch sử thay đổi.

```mermaid
flowchart TD
    A[Người dùng đọc trang TechDocs] --> B{Cần làm gì?}
    B -->|Sửa nội dung| C[Edit this page]
    B -->|Báo lỗi / đề xuất| D[Leave feedback]
    C --> E[Repository và file Markdown nguồn]
    E --> F[Commit hoặc Pull Request]
    D --> G[GitHub Issues hoặc GitLab Issues]
    F --> H[CI build TechDocs]
    G --> I[Nhóm owner tiếp nhận phản hồi]
    H --> J[TechDocs cập nhật trong Backstage]
```

TechDocs không tự lưu nội dung người dùng chỉnh sửa trong kho generated HTML. Nút chỉnh sửa phải dẫn tới file nguồn trong repository. Nút phản hồi dẫn tới issue tracker của nhà cung cấp Git được TechDocs nhận diện.

## 2. Hai cấu hình cốt lõi trong mkdocs.yml

TechDocs dùng MkDocs để build tài liệu. Hai thuộc tính dự án của MkDocs xác định repository và đường dẫn chỉnh sửa:

- repo_url: URL repository chứa source code và tài liệu.
- edit_uri: đường dẫn từ repository URL đến thư mục docs, bao gồm branch và đường dẫn thư mục tài liệu.

Ví dụ cấu hình cho một repository GitHub:

```yaml
site_name: Orders API
repo_url: https://github.com/acme/orders-api/
edit_uri: edit/main/docs/
```

Với cấu hình trên, file docs/getting-started.md sẽ có liên kết chỉnh sửa dạng:

```text
https://github.com/acme/orders-api/edit/main/docs/getting-started.md
```

MkDocs ghép repo_url + edit_uri + đường dẫn file trong docs_dir. Vì vậy, cần kiểm tra chính xác branch, thư mục docs và tên file thực tế trong repository.

### 2.1. repo_url

repo_url là URL gốc của repository. MkDocs sử dụng nó để tạo liên kết tới source repository trong theme; TechDocs cũng dùng thông tin host để xác định nhà cung cấp Git cho feedback link.

Ví dụ:

```yaml
repo_url: https://github.com/acme/platform-service/
```

Nên dùng URL repository chính thức, không dùng URL của trang TechDocs đã build, URL raw file hoặc URL của thư mục generated HTML.

### 2.2. edit_uri

edit_uri xác định đường dẫn chỉnh sửa tương đối với repo_url. Giá trị này phải phù hợp với cấu trúc URL của nhà cung cấp Git:

| Nhà cung cấp | Ví dụ edit_uri | URL chỉnh sửa file |
| --- | --- | --- |
| GitHub | edit/main/docs/ | .../edit/main/docs/guide.md |
| GitLab | -/edit/main/docs/ | .../-/edit/main/docs/guide.md |
| Bitbucket | src/main/docs/ | .../src/main/docs/guide.md |

TechDocs hỗ trợ chức năng edit/feedback tích hợp cho GitHub và GitLab. MkDocs có thể tạo repository/edit link cho nhiều host khác, nhưng không nên suy luận rằng feedback issue link của TechDocs sẽ hoạt động với mọi nhà cung cấp.

MkDocs tự suy ra một số giá trị edit_uri mặc định cho GitHub, GitLab và Bitbucket khi chỉ có repo_url. Tuy nhiên, nên khai báo rõ edit_uri trong repository để chỉ đúng branch đang dùng và thư mục docs thực tế, thay vì phụ thuộc mặc định như master hoặc default.

### 2.3. edit_uri rỗng để tắt edit link

Nếu không muốn hiển thị liên kết chỉnh sửa, có thể đặt:

```yaml
repo_url: https://github.com/acme/orders-api/
edit_uri: ''
```

MkDocs dùng chuỗi rỗng để tắt việc tự tạo edit URI. TechDocs FAQ yêu cầu có cả repo_url và edit_uri để bật các nút edit/feedback tích hợp. Vì vậy, nếu bỏ edit URI, hãy kiểm tra lại cả feedback link trên phiên bản TechDocs đang triển khai.

## 3. Cấu hình cho GitHub

Giả sử repository có cấu trúc:

```text
orders-api/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    ├── index.md
    ├── getting-started.md
    └── operations/
        └── deploy.md
```

File mkdocs.yml:

```yaml
site_name: Orders API
repo_url: https://github.com/acme/orders-api/
edit_uri: edit/main/docs/
```

Ví dụ đường dẫn được tạo:

| File nguồn | URL edit |
| --- | --- |
| docs/index.md | https://github.com/acme/orders-api/edit/main/docs/index.md |
| docs/getting-started.md | https://github.com/acme/orders-api/edit/main/docs/getting-started.md |
| docs/operations/deploy.md | https://github.com/acme/orders-api/edit/main/docs/operations/deploy.md |

Với repository GitHub public, người đọc có thể xem source. Để sửa và commit, người dùng cần đăng nhập và có quyền phù hợp hoặc tạo fork/pull request theo chính sách của repository.

## 4. Cấu hình cho GitLab

GitLab sử dụng thành phần -/ trong URL edit. Ví dụ:

```yaml
site_name: Orders API
repo_url: https://gitlab.com/acme/orders-api/
edit_uri: '-/edit/main/docs/'
```

Đường dẫn file docs/operations/deploy.md sẽ là:

```text
https://gitlab.com/acme/orders-api/-/edit/main/docs/operations/deploy.md
```

Đối với GitLab, cần xác nhận instance bật issue tracker nếu muốn dùng feedback link. Quyền sửa file phụ thuộc quyền project và trạng thái đăng nhập của người dùng.

## 5. Feedback link được tạo như thế nào?

TechDocs có thể hiển thị nút **Leave feedback** bên cạnh liên kết chỉnh sửa. Theo tài liệu chính thức, tính năng này được hỗ trợ cho tài liệu có source repository trên **GitHub hoặc GitLab**.

Khi người dùng chọn feedback, TechDocs mở trang tạo issue của repository với tiêu đề và liên kết tới trang tài liệu đang xem được điền sẵn. Người dùng có thể bổ sung mô tả lỗi, bước tái hiện hoặc đề xuất rồi gửi issue.

Không có thuộc tính MkDocs chuẩn riêng tên feedback_uri để đặt URL issue tùy ý. TechDocs nhận diện nhà cung cấp từ host trong repo_url và dùng edit_uri cùng ngữ cảnh trang nguồn để hỗ trợ các nút tích hợp.

### 5.1. Điều kiện để feedback link xuất hiện

Kiểm tra lần lượt:

1. mkdocs.yml có repo_url trỏ tới repository nguồn.
2. mkdocs.yml có edit_uri trỏ đúng branch và thư mục docs.
3. Host được TechDocs nhận diện là GitHub hoặc GitLab.
4. Nếu dùng host tự quản trị không có chữ github hoặc gitlab trong tên, cấu hình integrations trong app-config.yaml.
5. Repository có issue tracker được bật và người dùng có quyền tạo issue.

Feedback link là tiện ích điều hướng. Việc tạo issue vẫn chịu quyền truy cập và chính sách của GitHub/GitLab; Backstage không tự cấp quyền ghi vào repository.

### 5.2. Không nhầm edit link với feedback link

| Liên kết | Điểm đến | Mục đích |
| --- | --- | --- |
| Repository link | Trang gốc repository | Xem source code và cấu trúc repository. |
| Edit this page | File Markdown cụ thể ở branch cụ thể | Sửa nội dung tài liệu. |
| Leave feedback | Form tạo issue của repository | Báo lỗi hoặc đề xuất thay đổi. |

Edit link cần trỏ đến đúng file Markdown. Feedback link cần mở issue tracker. Hai liên kết có liên quan nhưng không thay thế nhau.

## 6. GitHub Enterprise và GitLab tự host

TechDocs nhận diện GitHub/GitLab bằng hostname. Nếu hostname chứa chuỗi github hoặc gitlab, hệ thống có thể nhận diện nhà cung cấp trực tiếp. Với host tự host có tên miền tùy chỉnh, ví dụ code.acme.internal hoặc git.acme.internal, cần khai báo integration tương ứng trong app-config.yaml.

Ví dụ GitHub Enterprise và GitLab self-managed:

```yaml
integrations:
  github:
    - host: code.acme.internal
  gitlab:
    - host: git.acme.internal
```

Theo TechDocs FAQ, chỉ cần trường host trong integration entry để TechDocs nhận diện provider cho feedback link. Nếu Backstage đã có integration entry đầy đủ token, API base URL hoặc cấu hình SCM khác, hãy bổ sung host vào entry hiện có thay vì tạo cấu hình trùng lặp.

Ví dụ mkdocs.yml cho GitHub Enterprise:

```yaml
site_name: Orders API
repo_url: https://code.acme.internal/platform/orders-api/
edit_uri: edit/main/docs/
```

Ví dụ mkdocs.yml cho GitLab self-managed:

```yaml
site_name: Orders API
repo_url: https://git.acme.internal/platform/orders-api/
edit_uri: '-/edit/main/docs/'
```

Integration host ở trên phục vụ nhận diện provider trong TechDocs. Nếu repository private và TechDocs backend cần tải source hoặc CI cần push generated docs, các bước đó còn cần credential và quyền truy cập phù hợp. Chỉ khai báo host không thay thế token hoặc cấu hình authentication cho các hoạt động Git.

## 7. Tài liệu nằm trong monorepo hoặc thư mục con

Một số tổ chức lưu nhiều Component trong cùng một repository. Khi đó, đường dẫn docs có thể không nằm ở docs/ tại repository root.

Ví dụ:

```text
platform/
├── services/
│   ├── orders/
│   │   ├── catalog-info.yaml
│   │   ├── mkdocs.yml
│   │   └── docs/
│   │       ├── index.md
│   │       └── operations.md
│   └── payments/
│       ├── catalog-info.yaml
│       ├── mkdocs.yml
│       └── docs/
│           └── index.md
└── shared/
```

Với Orders API, repository URL vẫn là root repository, còn edit URI cần chứa đường dẫn thư mục service:

```yaml
site_name: Orders API
repo_url: https://github.com/acme/platform/
edit_uri: edit/main/services/orders/docs/
```

File services/orders/docs/operations.md sẽ được mở bằng URL:

```text
https://github.com/acme/platform/edit/main/services/orders/docs/operations.md
```

Trong trường hợp mkdocs.yml và catalog-info.yaml nằm ở thư mục con, cần bảo đảm TechDocs source annotation trỏ tới đúng vị trí cấu hình. Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-orders
```

Nếu Catalog descriptor ở repository root nhưng TechDocs source ở thư mục con, dùng đường dẫn tương đối phù hợp, chẳng hạn dir:./services/orders. TechDocs How-To khuyến nghị dùng dir:. trong tình huống thông thường khi catalog-info.yaml, mkdocs.yml và thư mục docs cùng nằm trong một thư mục.

Nếu TechDocs dùng external builder, annotation backstage.io/techdocs-ref vẫn cần có trong entity descriptor để Backstage biết entity đã bật TechDocs. Trong cấu hình đó, giá trị annotation không được dùng để build tài liệu; edit_uri vẫn lấy từ mkdocs.yml trong source repository để tạo đường dẫn về file Markdown.

Không nhầm backstage.io/techdocs-ref với edit_uri:

- backstage.io/techdocs-ref cho TechDocs biết nơi đọc tài liệu nguồn để build hoặc xác định TechDocs của entity.
- edit_uri cho MkDocs biết cách tạo đường dẫn từ trang đã build về file Markdown nguồn.

## 8. Phân biệt với backstage.io/edit-url của Software Catalog

Backstage có annotation backstage.io/edit-url, nhưng annotation này phục vụ **Catalog entity metadata**, không phải liên kết chỉnh sửa từng trang TechDocs.

Ví dụ Catalog descriptor được sinh từ file Jsonnet trong monorepo:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  annotations:
    backstage.io/view-url: https://github.com/acme/catalog/blob/main/services/orders.jsonnet
    backstage.io/edit-url: https://github.com/acme/catalog/edit/main/services/orders.jsonnet
spec:
  type: service
  lifecycle: production
  owner: group:default/team-orders
```

Ý nghĩa:

- backstage.io/view-url trỏ tới metadata nguồn chính tắc để xem.
- backstage.io/edit-url trỏ tới file nguồn dùng để quản lý metadata entity.
- repo_url và edit_uri trong mkdocs.yml tạo liên kết repository và file tài liệu.

Nếu Catalog metadata nằm trong Jsonnet, YAML template hoặc một repository riêng, backstage.io/edit-url có thể dẫn tới file đó. Nó không thay thế edit URI cho Markdown của TechDocs.

## 9. Ẩn feedback link trong giao diện TechDocs

Một số portal không muốn cung cấp nút feedback, ví dụ khi issue tracker chưa được mở cho người dùng hoặc tổ chức dùng quy trình phản hồi nội bộ khác.

Với **New Frontend System**, có thể tắt feedback link bằng cấu hình extension trong app-config.yaml:

```yaml
app:
  extensions:
    - page:techdocs/reader:
        config:
          withoutFeedbackLink: true
    - entity-content:techdocs:
        config:
          withoutFeedbackLink: true
```

Hai extension tương ứng với:

- page:techdocs/reader: trang đọc TechDocs độc lập.
- entity-content:techdocs: tab TechDocs trong trang chi tiết entity của Catalog.

Đặt cấu hình cho cả hai vị trí nếu muốn hành vi nhất quán. Tùy chọn withoutFeedbackLink chỉ ẩn feedback link; không thay đổi repo_url, edit_uri hoặc quyền truy cập repository.

Tùy chọn này được bổ sung trong dòng plugin TechDocs 1.19.0. Nếu ứng dụng đang dùng phiên bản plugin cũ hoặc Old Frontend System, hãy kiểm tra API/config của đúng release trước khi áp dụng đoạn cấu hình New Frontend System.

## 10. Quy trình thiết lập cho DEVOPS_BACKSTAGE

Giả sử DEVOPS_BACKSTAGE có một Component tên orders-api, source được lưu trong GitHub repository acme/orders-api, branch chính là main và tài liệu ở thư mục docs.

### Bước 1. Kiểm tra repository nguồn

- Xác định repository chứa catalog-info.yaml và mkdocs.yml.
- Xác định branch chính xác mà người dùng được phép sửa.
- Xác định thư mục MkDocs docs_dir và đường dẫn Markdown bên trong.
- Xác nhận GitHub/GitLab Issues được bật nếu cần feedback.

### Bước 2. Cấu hình MkDocs

```yaml
site_name: Orders API
repo_url: https://github.com/acme/orders-api/
edit_uri: edit/main/docs/
```

### Bước 3. Kiểm tra TechDocs source annotation

Trong catalog-info.yaml:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
```

Nếu tài liệu ở thư mục con, thay dir:. bằng đường dẫn tương đối phù hợp.

### Bước 4. Kiểm tra cấu hình provider

Với GitHub public hoặc GitHub host có tên miền nhận diện được, thường không cần integration bổ sung chỉ để nhận diện feedback. Với GitHub Enterprise/GitLab self-managed có hostname tùy chỉnh, thêm host vào integration tương ứng trong app-config.yaml.

### Bước 5. Build và kiểm tra

Từ thư mục chứa mkdocs.yml, chạy:

```bash
mkdocs build --strict
```

Nếu dự án build TechDocs bằng CLI, có thể chạy quy trình build mà repository/CI đang sử dụng, ví dụ:

```bash
techdocs-cli generate --no-docker
```

Kiểm tra log build và HTML sinh ra. Sau khi TechDocs được publish và hiển thị trong Backstage:

1. Mở trang TechDocs của Component.
2. Chọn một trang nằm trong thư mục con để kiểm tra đường dẫn file.
3. Chọn **Edit this page**, xác nhận branch, repository và file đúng.
4. Chọn **Leave feedback**, xác nhận issue form mở đúng repository và có link tới trang đang xem.
5. Thử bằng tài khoản có quyền và tài khoản chỉ đọc để xác nhận hành vi đăng nhập/quyền.

Lưu ý: mkdocs build --strict kiểm tra việc build và các cảnh báo MkDocs; nó không xác nhận rằng Git host nhận diện đúng feedback link trong giao diện Backstage. Cần kiểm tra thực tế trên TechDocs reader.

## 11. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không có nút Edit this page | Thiếu repo_url/edit_uri hoặc edit_uri rỗng. | Khai báo URL repository và đường dẫn chỉnh sửa trong mkdocs.yml. |
| Nút Edit mở nhầm branch | edit_uri dùng master/default trong khi repository dùng main hoặc branch khác. | Ghi rõ branch thực tế trong edit_uri. |
| Nút Edit mở 404 | Sai repository URL, docs directory hoặc đường dẫn file. | Ghép thử repo_url + edit_uri + đường dẫn source file. |
| Nút Edit mở file index thay vì trang đang xem | Cấu hình edit URI sai hoặc page path không khớp docs_dir. | Kiểm tra đường dẫn tài liệu và cấu hình MkDocs. |
| Có Edit nhưng không có Leave feedback | Host không được nhận diện là GitHub/GitLab hoặc thiếu repo_url/edit_uri. | Kiểm tra host và cấu hình integrations cho server tự host. |
| Feedback link mở nhầm host | Integration host hoặc repo_url trỏ sai Git server. | Đồng bộ hostname trong repo_url và integrations. |
| Feedback link mở issue tracker không tồn tại | Repository chưa bật Issues hoặc project không cho tạo issue. | Bật issue tracker hoặc dùng quy trình phản hồi khác. |
| Người dùng bấm Edit nhưng bị yêu cầu đăng nhập | Repository private hoặc người dùng chưa có quyền. | Đăng nhập Git host và yêu cầu quyền phù hợp; Backstage không cấp quyền repository. |
| GitHub Enterprise không có feedback | Host tùy chỉnh chưa được khai báo trong integrations.github. | Thêm host chính xác vào integration GitHub. |
| GitLab self-managed không có feedback | Host tùy chỉnh chưa được khai báo trong integrations.gitlab. | Thêm host chính xác vào integration GitLab. |
| Edit link trỏ vào thư mục docs sai trong monorepo | edit_uri thiếu prefix thư mục Component trong repository. | Thêm path monorepo trước docs directory. |
| Đã đổi mkdocs.yml nhưng TechDocs vẫn dùng link cũ | Site chưa được build/publish lại hoặc frontend đang đọc artifact cũ. | Chạy lại CI/build, publish site và kiểm tra cache. |
| Catalog Edit link mở sai file | Dùng backstage.io/edit-url với URL của trang Markdown. | Chỉ dùng annotation đó cho file metadata; dùng repo_url/edit_uri cho TechDocs. |
| Feedback link vẫn hiển thị dù muốn tắt | Chưa cấu hình cả reader page và entity content page hoặc plugin quá cũ. | Đặt withoutFeedbackLink cho hai extension và kiểm tra version. |

## 12. Bài thực hành: cấu hình Edit và Feedback cho Orders API

### Đề bài

DEVOPS_BACKSTAGE có Component orders-api. Tài liệu nguồn nằm trong GitHub repository acme/orders-api, branch main, thư mục docs. Người đọc cần sửa trang và gửi phản hồi ngay từ TechDocs.

### Bước 1. Cấu hình MkDocs

Viết mkdocs.yml với repo_url và edit_uri trỏ đúng repository, branch và docs directory.

### Bước 2. Kiểm tra source annotation

Đảm bảo catalog-info.yaml có backstage.io/techdocs-ref: dir:. nếu cấu hình MkDocs nằm cùng thư mục descriptor.

### Bước 3. Build và publish

Chạy build theo quy trình local hoặc CI của dự án. Publish site để TechDocs backend phục vụ bản tài liệu mới.

### Bước 4. Kiểm thử edit link

Mở trang docs/operations/deploy.md trong TechDocs. Chọn Edit và xác nhận URL trỏ tới:

```text
https://github.com/acme/orders-api/edit/main/docs/operations/deploy.md
```

### Bước 5. Kiểm thử feedback link

Chọn Leave feedback. Xác nhận issue form mở trên repository acme/orders-api, có tiêu đề và liên kết tới trang tài liệu. Gửi thử một issue trong repository sandbox nếu có quyền.

### Bước 6. Mở rộng cho GitHub Enterprise

Đổi repository sang host code.acme.internal. Thêm host tương ứng vào integrations.github trong app-config.yaml rồi build/publish lại và kiểm tra feedback.

### Tiêu chí hoàn thành

- [ ] repo_url trỏ đúng repository nguồn.
- [ ] edit_uri trỏ đúng branch và docs directory.
- [ ] TechDocs source annotation trỏ đúng nơi có mkdocs.yml.
- [ ] Edit this page mở đúng Markdown file.
- [ ] Leave feedback mở đúng issue tracker của GitHub/GitLab.
- [ ] Host tự host được khai báo trong integrations.
- [ ] Người dùng hiểu rằng link không cấp quyền sửa repository.
- [ ] Catalog backstage.io/edit-url được phân biệt với edit link của TechDocs.

### Câu hỏi tự kiểm tra

**1. repo_url có vai trò gì?**

Nó xác định repository chứa source và giúp MkDocs/TechDocs nhận diện nhà cung cấp Git.

**2. edit_uri được ghép như thế nào?**

MkDocs ghép repo_url, edit_uri và đường dẫn file trong docs_dir để tạo URL mở file nguồn.

**3. TechDocs feedback link hỗ trợ nhà cung cấp nào?**

Tích hợp sẵn cho GitHub và GitLab. Với host tự quản trị có hostname tùy chỉnh, cần khai báo host trong integrations.

**4. Có cần cấu hình feedback_uri riêng không?**

Không có cấu hình MkDocs chuẩn feedback_uri. TechDocs dùng repo_url, edit_uri và nhận diện provider để tạo liên kết phản hồi.

**5. backstage.io/edit-url có thay thế edit_uri không?**

Không. backstage.io/edit-url thay đổi liên kết chỉnh sửa metadata trên trang Catalog; edit_uri tạo liên kết tới file tài liệu Markdown trong TechDocs.

**6. Vì sao Edit link có thể mở đúng file nhưng người dùng không sửa được?**

Liên kết chỉ điều hướng tới Git host. Người dùng vẫn cần đăng nhập và có quyền sửa repository hoặc tạo pull request theo chính sách của tổ chức.

## Tài liệu tham khảo

- [Backstage — TechDocs FAQ](https://backstage.io/docs/features/techdocs/faqs/): yêu cầu repo_url/edit_uri, hỗ trợ GitHub/GitLab và cấu hình integrations cho host tự quản trị.
- [Backstage — TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/): cấu hình TechDocs reader và tùy chọn withoutFeedbackLink cho reader/entity page.
- [Backstage — Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/): techdocs-ref, view-url và edit-url trên Catalog entities.
- [MkDocs — Configuration](https://www.mkdocs.org/user-guide/configuration/): repo_url, edit_uri, edit_uri_template và cách ghép URL nguồn.
- [Backstage — TechDocs Getting Started](https://backstage.io/docs/features/techdocs/getting-started/): cấu hình TechDocs và vai trò source annotation.

## Kết luận

Liên kết chỉnh sửa và phản hồi giúp người đọc TechDocs quay về đúng nguồn tài liệu để đóng góp. Trong mkdocs.yml, repo_url xác định repository và edit_uri xác định branch cùng thư mục Markdown; TechDocs dùng các giá trị này để hiển thị Edit và tạo feedback link cho GitHub/GitLab. Với host tự quản trị, cần khai báo integration host để nhận diện provider. DEVOPS_BACKSTAGE cũng cần phân biệt các liên kết này với backstage.io/edit-url của Catalog, kiểm tra quyền ở Git host và xác minh URL thực tế sau mỗi lần build/publish.
