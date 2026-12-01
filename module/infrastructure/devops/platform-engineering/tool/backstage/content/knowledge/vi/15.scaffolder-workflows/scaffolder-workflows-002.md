# Lấy bộ khung bằng fetch:template và thay thế tham số

## Mục tiêu học tập

Sau bài học thuộc chương **Quy trình Scaffolder**, bạn có thể:

1. Giải thích vai trò của action `fetch:template` trong một Software Template.
2. Tổ chức thư mục bộ khung (skeleton) và đặt nguồn template đúng vị trí.
3. Khai báo tham số bằng JSON Schema trong `spec.parameters`.
4. Truyền dữ liệu từ biểu mẫu vào `fetch:template` thông qua `values`.
5. Thay thế biến trong nội dung file, tên file và tên thư mục bằng Nunjitsu.
6. Giữ nguyên các file có cú pháp trùng với biểu thức Scaffolder, chẳng hạn GitHub Actions.
7. Kiểm thử kết quả render, xử lý lỗi thường gặp và bảo vệ đầu vào khi tạo mã nguồn.

Trong mô-đun **DEVOPS_BACKSTAGE**, Software Templates giúp lập trình viên tạo service theo một bộ quy ước dùng chung. Thay vì sao chép repository cũ rồi sửa từng chỗ, nhóm Platform duy trì một skeleton và cho phép người dùng cung cấp những giá trị cần thay đổi. Action `fetch:template` lấy skeleton, thay thế tham số vào nội dung và đường dẫn, rồi đưa kết quả vào workspace của Scaffolder để các action tiếp theo có thể publish repository và đăng ký Component vào Catalog.

## 1. fetch:template nằm ở đâu trong quy trình Scaffolder?

Một Software Template là entity `kind: Template` trong Software Catalog. Nó mô tả biểu mẫu đầu vào, danh sách action và kết quả hiển thị sau khi chạy. Khi người dùng chọn template ở trang `/create`, Scaffolder hiển thị các trường trong `spec.parameters`. Sau khi người dùng xác nhận, backend chạy các bước trong `spec.steps` theo thứ tự.

`fetch:template` thường là bước đầu tiên tạo bộ mã nguồn:

```mermaid
sequenceDiagram
  actor Dev as Developer
  participant UI as Scaffolder UI
  participant Backend as Scaffolder Backend
  participant Fetch as fetch:template
  participant Workspace as Task Workspace
  participant Publish as Publish Action
  participant Catalog as Catalog

  Dev->>UI: Chọn Software Template
  UI->>UI: Hiển thị parameters form
  Dev->>UI: Nhập tên, mô tả, owner, repo
  UI->>Backend: Tạo task với parameters
  Backend->>Fetch: Gọi action và truyền values
  Fetch->>Fetch: Lấy skeleton và render
  Fetch->>Workspace: Ghi file/thư mục đã render
  Backend->>Publish: Publish workspace lên SCM
  Publish-->>Backend: Repository URL và nội dung repo
  Backend->>Catalog: Đăng ký catalog-info.yaml
  Catalog-->>UI: Entity được tạo và có thể mở trong Catalog
  UI-->>Dev: Hiển thị kết quả và liên kết
```

`fetch:template` thực hiện ba việc:

- Đọc bộ khung từ một đường dẫn tương đối hoặc URL tuyệt đối.
- Thay thế biến trong tên file, tên thư mục và nội dung file.
- Ghi kết quả vào workspace của task, hoặc vào thư mục con được chỉ định bằng `targetPath`.

Action này chưa tự tạo Git repository, chưa push mã nguồn và chưa đăng ký entity. Những việc đó thường do các action riêng như `publish:github`, `publish:gitlab` và `catalog:register` thực hiện sau đó.

## 2. Phân biệt template.yaml và thư mục skeleton

Một template thường có cấu trúc:

```text
node-service/
├── template.yaml
└── template/
    ├── catalog-info.yaml
    ├── package.json
    ├── README.md
    ├── tsconfig.json
    ├── src/
    │   └── index.ts
    └── .github/
        └── workflows/
            └── ci.yml
```

Hai phần có trách nhiệm khác nhau:

| Phần | Vai trò |
| --- | --- |
| `template.yaml` | Khai báo metadata của Template, biểu mẫu `parameters`, danh sách `steps` và `output` |
| `template/` | Chứa file và thư mục sẽ được sao chép, render để tạo project mới |

Trong `template.yaml`, bước fetch thường tham chiếu tới thư mục skeleton bằng đường dẫn tương đối:

```yaml
steps:
  - id: fetchBase
    name: Lấy bộ khung
    action: fetch:template
    input:
      url: ./template
```

Đường dẫn `./template` được phân giải tương đối theo vị trí nguồn của Software Template. Nếu Template được đọc từ một repository Git, skeleton thường nằm cạnh file `template.yaml` trong cùng repository. Action cũng hỗ trợ URL tuyệt đối tới thư mục nguồn mà UrlReader và SCM integration của Backstage có thể đọc.

Không đặt toàn bộ file ứng dụng vào `template.yaml`. Giữ định nghĩa workflow trong file này và để source code trong thư mục skeleton giúp nhóm dễ review, kiểm thử và tái sử dụng.

## 3. Khai báo tham số cho biểu mẫu

`spec.parameters` được xây dựng dựa trên JSON Schema. Mỗi nhóm tham số có thể xuất hiện thành một bước trong wizard. Các thuộc tính như `required`, `type`, `default`, `enum`, `pattern`, `minLength` và `maxLength` giúp kiểm tra dữ liệu trước khi chạy action.

Ví dụ khai báo tên service:

```yaml
parameters:
  - title: Thông tin service
    required:
      - componentName
      - description
      - owner
    properties:
      componentName:
        title: Tên component
        type: string
        description: Tên duy nhất dùng trong Catalog và repository
        minLength: 3
        maxLength: 40
        pattern: '^[a-z][a-z0-9-]*$'
      description:
        title: Mô tả
        type: string
        minLength: 10
        maxLength: 160
      owner:
        title: Nhóm sở hữu
        type: string
        ui:field: OwnerPicker
        ui:options:
          catalogFilter:
            kind: Group
```

Trong ví dụ:

- `componentName` là chuỗi bắt buộc, giới hạn độ dài và chỉ nhận chữ thường, chữ số, dấu gạch ngang; ký tự đầu tiên phải là chữ.
- `description` có giới hạn độ dài để giảm nguy cơ sinh metadata không hợp lệ.
- `owner` dùng field extension `OwnerPicker` để chọn Group từ Catalog thay vì yêu cầu người dùng tự gõ một entity reference.

Có thể chia biểu mẫu thành nhiều trang để người dùng nhập thông tin service, chọn repository và cấu hình tùy chọn. Ví dụ chọn repository bằng `RepoUrlPicker`:

```yaml
  - title: Vị trí repository
    required:
      - repoUrl
    properties:
      repoUrl:
        title: GitHub repository
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
```

`allowedHosts` giới hạn host mà picker cho phép. Có thể dùng `allowedOwners` và `allowedRepos` để giới hạn namespace hoặc repository cụ thể. Những giới hạn này giúp biểu mẫu dễ dùng và giảm khả năng publish nhầm nơi.

### Các kiểu dữ liệu thường dùng

| Kiểu | Ví dụ sử dụng | Cách truyền vào skeleton |
| --- | --- | --- |
| `string` | Tên service, mô tả, owner | `values.componentName` |
| `boolean` | Bật Dockerfile, bật health endpoint | `values.enableHealth` |
| `number` | Số replica, port, timeout | `values.port` |
| `array` | Danh sách tag, môi trường triển khai | `values.environments` |
| `object` | Cấu hình nhiều thuộc tính liên quan | `values.database` |

Giá trị `default` giúp người dùng có lựa chọn ban đầu; `enum` tạo danh sách lựa chọn; `uniqueItems` ngăn phần tử trùng trong array. Dùng JSON Schema để kiểm tra đầu vào trước khi template chạy thay vì chỉ dựa vào placeholder trong file.

## 4. Truyền parameters vào fetch:template bằng values

Đây là điểm quan trọng nhất khi thay thế tham số:

- Trong file `template.yaml`, dữ liệu người dùng nhập được đọc qua `parameters`.
- Trong file thuộc skeleton, dữ liệu được đọc qua `values`.
- `fetch:template` không tự động đưa toàn bộ parameters vào skeleton. Cần ánh xạ rõ ràng qua input `values`.

Ví dụ:

```yaml
steps:
  - id: fetchBase
    name: Lấy bộ khung
    action: fetch:template
    input:
      url: ./template
      values:
        componentName: ${{ parameters.componentName }}
        description: ${{ parameters.description }}
        owner: ${{ parameters.owner }}
```

Sau khi action nhận dữ liệu, file trong skeleton có thể dùng `values.componentName`, `values.description` và `values.owner`.

Không dùng `parameters.componentName` trong file source code của skeleton. Biến `parameters` thuộc ngữ cảnh đánh giá của Template YAML; `values` là dữ liệu mà action render nhận được.

### Bảo toàn kiểu dữ liệu

Một biểu thức đơn lẻ như `${{ parameters.enableHealth }}` giữ kiểu dữ liệu gốc. Nếu người dùng chọn `false`, action nhận boolean `false`. Nếu biểu thức được ghép với chuỗi khác, kết quả sẽ trở thành chuỗi.

```yaml
values:
  enableHealth: ${{ parameters.enableHealth }}
  environments: ${{ parameters.environments }}
  versionLabel: v${{ parameters.version }}
```

Trong ví dụ:

- `enableHealth` giữ kiểu boolean.
- `environments` giữ kiểu array.
- `versionLabel` là chuỗi vì được ghép thêm tiền tố `v`.

Không đặt dấu nháy quanh biểu thức boolean hoặc array nếu action cần nhận đúng kiểu. Với số phiên bản cần giữ định dạng như `1.10`, truyền dưới dạng string từ schema; nếu xử lý qua block template, giá trị số có thể mất số 0 cuối.

## 5. Thay thế biến trong nội dung file

Giả sử skeleton có file `catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.componentName }}
  description: ${{ values.description | dump }}
  tags:
    - nodejs
    - scaffolder
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
```

Khi người dùng nhập:

| Tham số | Giá trị |
| --- | --- |
| `componentName` | `invoice-api` |
| `description` | `API quản lý hóa đơn nội bộ` |
| `owner` | `group:default/team-billing` |

File sau khi render có thể trở thành:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  description: "API quản lý hóa đơn nội bộ"
  tags:
    - nodejs
    - scaffolder
spec:
  type: service
  lifecycle: experimental
  owner: group:default/team-billing
```

Filter `dump` chuyển giá trị thành dạng biểu diễn an toàn cho dữ liệu có cấu trúc như YAML/JSON. Điều này hữu ích khi giá trị có dấu hai chấm, dấu nháy hoặc ký tự đặc biệt. Không nội suy chuỗi tự do vào YAML/JSON mà không kiểm tra cách escape.

### Thay thế trong source code

File `src/index.ts` có thể dùng biến tương tự:

```ts
export const serviceMetadata = {
  name: '${{ values.componentName }}',
  owner: '${{ values.owner }}',
};

export function health() {
  return 'ok';
}
```

Ví dụ này an toàn với `componentName` đã được giới hạn bằng pattern và `owner` được chọn từ OwnerPicker. Nếu nội suy chuỗi tự do vào source code, cần serialize/escape theo đúng ngôn ngữ đích và kiểm thử với dấu nháy, dấu xuống dòng, dấu gạch chéo và Unicode.

### Thay thế trong README

```markdown
# ${{ values.componentName }}

${{ values.description }}

Owner: ${{ values.owner }}

## Development

Run the service locally with the documented development command.
```

Mọi file được xử lý như template có thể dùng các biến và block Nunjitsu. Hãy giữ các biến đầu vào ở mức tối thiểu, đặt tên nhất quán và tránh lặp lại cùng một chuỗi literal ở nhiều nơi.

## 6. Thay thế tên file và tên thư mục

`fetch:template` render cả đường dẫn file/thư mục. Vì vậy, skeleton có thể dùng tên component làm một phần của cấu trúc:

```text
template/
└── src/
    └── ${{ values.componentName }}/
        └── index.ts
```

Với `componentName = invoice-api`, thư mục kết quả được đặt tên `invoice-api`. Kỹ thuật này hữu ích khi một skeleton chứa nhiều package hoặc module cần tên khác nhau theo lựa chọn người dùng.

Chỉ đưa các giá trị đã được xác thực vào đường dẫn. Không cho phép người dùng truyền trực tiếp đường dẫn tùy ý như `../../other-folder`. Dùng pattern chặt, độ dài giới hạn và lựa chọn cố định khi có thể. `targetPath` cũng nên được khai báo tĩnh trong Template thay vì nhận nguyên văn từ biểu mẫu.

## 7. Dùng điều kiện và filter khi render

Nunjitsu hỗ trợ cú pháp tương thích một phần với Nunjucks. Trong skeleton có thể dùng block `if` để tạo nội dung khác nhau:

```text
{% if values.enableHealth %}
export function health() {
  return { status: 'ok' };
}
{% endif %}
```

Có thể dùng vòng lặp để sinh cấu hình từ một danh sách:

```yaml
environments:
{% for environment in values.environments %}
  - name: ${{ environment }}
{% endfor %}
```

Các biểu thức thường dùng:

| Cú pháp | Mục đích |
| --- | --- |
| `${{ values.name }}` | Lấy một giá trị |
| `{% if values.enabled %} ... {% endif %}` | Render nội dung có điều kiện |
| `{% for item in values.items %} ... {% endfor %}` | Lặp qua danh sách |
| `${{ values.name | lower }}` | Chuyển chuỗi thành chữ thường |
| `${{ values.owner | parseEntityRef | pick('name') }}` | Phân tích entity reference và lấy tên |
| `${{ values.repoUrl | projectSlug }}` | Lấy project slug từ repository URL |
| `${{ values.description | dump }}` | Serialize giá trị theo định dạng an toàn |

Nunjitsu chỉ hỗ trợ một tập con cú pháp Nunjucks và được thiết kế để render an toàn. Không giả định mọi filter, loader, include, import hoặc template inheritance của Nunjucks đều dùng được. Khi cần filter riêng, nhóm Platform có thể đăng ký templating extension trong Scaffolder backend; template phải được kiểm thử với chính môi trường đó.

### Điều kiện ở step và điều kiện trong file là hai nơi khác nhau

Trong Template YAML, thuộc tính `if` của step có thể bỏ qua cả action:

```yaml
steps:
  - id: fetchDocker
    name: Lấy cấu hình Docker tùy chọn
    if: ${{ parameters.includeDocker }}
    action: fetch:template
    input:
      url: ./docker-template
      targetPath: .
      values:
        componentName: ${{ parameters.componentName }}
```

Trong skeleton, block `{% if values.includeDocker %}` chỉ điều khiển phần nội dung được render trong file. Dùng điều kiện ở step khi cần bỏ qua toàn bộ action hoặc một nguồn skeleton tùy chọn; dùng block trong file khi chỉ cần thay đổi một phần nội dung.

## 8. Xử lý cú pháp trùng với GitHub Actions

Một số file trong skeleton có cú pháp riêng trùng với cú pháp Scaffolder. Ví dụ GitHub Actions dùng `${{ github.sha }}`, `${{ secrets.GITHUB_TOKEN }}` hoặc `${{ matrix.node }}`. Nếu `fetch:template` cố render file workflow như một template, các biểu thức này có thể bị hiểu nhầm là biến của Scaffolder.

### Giữ nguyên nội dung bằng copyWithoutTemplating

```yaml
steps:
  - id: fetchBase
    action: fetch:template
    input:
      url: ./template
      values:
        componentName: ${{ parameters.componentName }}
      copyWithoutTemplating:
        - .github/workflows/*.yml
        - .github/workflows/*.yaml
```

Các file khớp glob sẽ được sao chép mà không render nội dung, nhưng đường dẫn của chúng vẫn được render. Đây là lựa chọn phù hợp khi muốn giữ nguyên biểu thức GitHub Actions.

### Chỉ render file có extension được chọn

Input `templateFileExtension` có thể giới hạn việc render nội dung vào một extension cụ thể; đặt `true` sẽ dùng extension mặc định `.njk`. Cách này hữu ích khi muốn chủ động đánh dấu file nào là template. Kiểm tra tên file đầu ra trong dry run để bảo đảm cấu trúc sau render đúng như dự kiến.

`copyWithoutTemplating` và `templateFileExtension` giải quyết hai nhu cầu khác nhau. Chọn một quy ước thống nhất trong skeleton để người duy trì biết file nào được render.

Không dùng `copyWithoutRender` trong template mới. Tùy chọn cũ này đã được thay bằng `copyWithoutTemplating` và bị loại bỏ từ Backstage 1.40.

## 9. Các tùy chọn quan trọng của fetch:template

| Input | Công dụng | Khi nào dùng |
| --- | --- | --- |
| `url` | Đường dẫn tương đối hoặc URL tuyệt đối tới thư mục skeleton | Bắt buộc |
| `values` | Dữ liệu truyền cho template engine | Khi skeleton cần thay thế tham số |
| `targetPath` | Thư mục đích trong workspace; mặc định là root workspace | Khi muốn đặt skeleton vào thư mục con |
| `copyWithoutTemplating` | Glob các file/thư mục cần giữ nguyên nội dung | File chứa cú pháp riêng như GitHub Actions |
| `templateFileExtension` | Giới hạn file được render theo extension | Khi skeleton có quy ước file template riêng |
| `replace` | Cho phép thay file đã tồn tại ở target path thay vì bỏ qua file trùng | Khi nhiều bước ghi vào cùng workspace và cần ghi đè có chủ đích |
| `trimBlocks` | Bỏ newline đầu tiên sau block template | Khi cần kiểm soát khoảng trắng |
| `lstripBlocks` | Loại bỏ khoảng trắng đầu dòng trước block | Khi block điều kiện/vòng lặp làm lệch indent |
| `cookiecutterCompat` | Bật tương thích với một số template Cookiecutter cũ | Khi di chuyển template legacy |
| `token` | Token tùy chọn dùng để xác thực khi đọc nguồn | Khi nguồn yêu cầu credential theo cấu hình |

### targetPath và workspace

Mặc định, file được ghi vào root workspace của task. Nếu đặt `targetPath: ./service`, kết quả được đặt trong thư mục `service` bên trong workspace. Những step sau có thể dùng chung workspace này.

```yaml
steps:
  - id: fetchBase
    action: fetch:template
    input:
      url: ./template
      targetPath: ./generated
      values:
        componentName: ${{ parameters.componentName }}
```

Khi publish, hãy xác nhận action publish lấy đúng thư mục đã sinh. Đừng đặt target path tùy tiện nếu bước publish giả định file nằm ở root.

### replace và nhiều bước fetch

Nếu hai step cùng ghi một đường dẫn, hãy kiểm tra xung đột file. Mặc định, file đã tồn tại có thể được giữ nguyên thay vì ghi đè. Chỉ bật `replace: true` khi chủ đích là thay file đích:

```yaml
- id: fetchOverrides
  action: fetch:template
  input:
    url: ./overrides
    targetPath: .
    replace: true
    values:
      componentName: ${{ parameters.componentName }}
```

Ghi đè có thể làm mất nội dung đã được step trước tạo ra. Hãy kiểm tra thứ tự step, target path và file trùng trong dry run.

## 10. Ví dụ end-to-end cho Node.js service

Ví dụ sau kết hợp form, fetch skeleton, publish GitHub và đăng ký Catalog. Đây là một Template minh họa; các action publish cần module SCM tương ứng và integration credential được cấu hình trong Backstage.

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: node-service
  title: Node.js Service
  description: Tạo service Node.js theo chuẩn Platform Engineering
  tags:
    - nodejs
    - service
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Thông tin service
      required:
        - componentName
        - description
        - owner
      properties:
        componentName:
          title: Component name
          type: string
          minLength: 3
          maxLength: 40
          pattern: '^[a-z][a-z0-9-]*$'
        description:
          title: Description
          type: string
          minLength: 10
          maxLength: 160
        owner:
          title: Owner
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group
    - title: Repository
      required:
        - repoUrl
      properties:
        repoUrl:
          title: GitHub repository
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
  steps:
    - id: fetchBase
      name: Fetch Base
      action: fetch:template
      input:
        url: ./template
        values:
          componentName: ${{ parameters.componentName }}
          description: ${{ parameters.description }}
          owner: ${{ parameters.owner }}
        copyWithoutTemplating:
          - .github/workflows/*.yml
    - id: publish
      name: Publish to GitHub
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: ${{ parameters.description }}
        defaultBranch: main
    - id: register
      name: Register in Catalog
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml
  output:
    links:
      - title: Repository
        url: ${{ steps['publish'].output.remoteUrl }}
      - title: Open in Catalog
        icon: catalog
        entityRef: ${{ steps['register'].output.entityRef }}
```

Trong thư mục `template/`, các file cần thay thế có thể dùng những biến đã ánh xạ:

```text
template/
├── catalog-info.yaml
├── package.json
├── README.md
├── src/
│   └── index.ts
└── .github/
    └── workflows/
        └── ci.yml
```

Ví dụ `catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.componentName }}
  description: ${{ values.description | dump }}
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
```

Trong một ứng dụng thực tế, annotation repository nên được tạo từ giá trị repository đã phân tích hoặc output của bước publish. Không suy ra GitHub project slug từ component name nếu quy ước repository của tổ chức cho phép owner hoặc repository name khác nhau.

Ví dụ `package.json`:

```json
{
  "name": "${{ values.componentName }}",
  "version": "0.1.0",
  "private": true,
  "scripts": {
    "start": "node src/index.js",
    "test": "node --test"
  }
}
```

Ví dụ `.github/workflows/ci.yml` có biểu thức GitHub Actions:

```yaml
name: CI
on:
  push:
    branches: [main]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Show commit
        run: echo "Commit ${{ github.sha }}"
```

Do file workflow nằm trong `copyWithoutTemplating`, biểu thức `${{ github.sha }}` được giữ nguyên cho GitHub Actions. Sau khi fetch, step publish tạo repository và step register dùng output repository để đăng ký file `catalog-info.yaml` vào Catalog.

## 11. Bảo vệ dữ liệu đầu vào và bí mật

Các giá trị trong biểu mẫu có thể được người dùng kiểm soát. Khi chúng được ghi vào source code hoặc cấu hình, cần xử lý như dữ liệu không đáng tin cậy.

1. **Validate tên và đường dẫn:** dùng `pattern`, `minLength`, `maxLength`, enum hoặc picker; không nhận đường dẫn tùy ý cho `url` và `targetPath`.
2. **Escape theo định dạng đích:** dùng serialization phù hợp cho YAML/JSON; không nối chuỗi tự do vào cấu trúc có dấu nháy hoặc ký tự điều khiển.
3. **Không đưa secret vào values:** mọi giá trị trong `values` có thể được render vào file và sau đó publish lên SCM.
4. **Dùng secret context cho credential:** secret field được khai báo qua cơ chế Secret hoặc secret schema và được truyền cho action bằng `secrets.*`; không đưa secret vào source file.
5. **Giới hạn nguồn skeleton:** chỉ lấy skeleton từ repository/path được tin cậy và có review.
6. **Kiểm soát quyền SCM:** cấp credential tối thiểu cho đọc skeleton và publish; khi yêu cầu user-provided credentials, kiểm tra cấu hình Scaffolder tương ứng.
7. **Kiểm tra output trước publish:** bảo đảm không có token, password, private key hoặc dữ liệu nội bộ bị render vào file.

Ví dụ secret không được truyền qua `values`:

```yaml
parameters:
  - title: Credential
    required:
      - apiToken
    properties:
      apiToken:
        title: API token
        type: string
        ui:field: Secret
steps:
  - id: callService
    action: example:configure
    input:
      token: ${{ secrets.apiToken }}
```

`example:configure` là action minh họa do tổ chức đăng ký; thay bằng action backend thực tế đã cài và kiểm tra.

Secret chỉ nên được chuyển đến action cần sử dụng nó ở backend. Không đặt secret vào `catalog-info.yaml`, README, package manifest hoặc bất kỳ file nào sẽ publish.

## 12. Kiểm thử kết quả render

Template cần được kiểm tra trước khi cung cấp cho developer. Backstage có Template Editor để tải thư mục template, xem biểu mẫu, chạy dry run và quan sát file kết quả cùng log từng action. Trang mặc định thường là `/create/edit`.

Quy trình kiểm thử:

1. Mở Template Editor và nạp thư mục chứa `template.yaml` cùng skeleton.
2. Kiểm tra các trang biểu mẫu, required field, default, pattern và picker.
3. Chạy với một bộ tham số hợp lệ.
4. Mở kết quả dry run, kiểm tra cây file và nội dung đã render.
5. Kiểm tra tên file/thư mục có chứa giá trị đúng.
6. Kiểm tra file workflow có giữ nguyên biểu thức GitHub Actions.
7. Chạy với giá trị biên: tên tối đa, description có dấu hai chấm, dấu nháy, Unicode và giá trị boolean `false`.
8. Chạy với dữ liệu không hợp lệ để xác nhận schema chặn trước khi tạo task.
9. Kiểm tra không có placeholder Scaffolder chưa được thay thế, ngoại trừ cú pháp được cố ý giữ lại.
10. Chỉ sau khi render đúng mới kiểm tra publish và Catalog registration.

### Ma trận kiểm thử gợi ý

| ID | Đầu vào/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| FT-01 | Tên service hợp lệ `invoice-api` | Tên được thay vào file và đường dẫn |
| FT-02 | Tên bắt đầu bằng số hoặc chứa dấu cách | Form validation từ chối |
| FT-03 | Description chứa dấu hai chấm và dấu nháy | YAML đầu ra vẫn parse được |
| FT-04 | Owner chọn Group có thật | `catalog-info.yaml` có owner reference đúng |
| FT-05 | Boolean là `false` | Block điều kiện không render phần bật tính năng |
| FT-06 | Array có nhiều môi trường | Vòng lặp tạo đủ các phần tử |
| FT-07 | GitHub workflow chứa `${{ github.sha }}` | Biểu thức được giữ nguyên |
| FT-08 | Hai step ghi trùng file | Kết quả đúng theo quy tắc replace/skip đã chọn |
| FT-09 | Skeleton có file rỗng hoặc thiếu | Dry run thể hiện lỗi hoặc file thiếu để sửa |
| FT-10 | Input chứa chuỗi giống đường dẫn traversal | Schema từ chối hoặc không thể ghi ra ngoài workspace |
| FT-11 | Secret được nhập | Secret không xuất hiện trong file sinh ra hoặc log |
| FT-12 | Nguồn skeleton không truy cập được | Task báo lỗi fetch, không publish output dở dang |

## 13. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| File vẫn còn `${{ values.name }}` | Chưa truyền key tương ứng vào `values` hoặc sai tên biến | Đối chiếu mapping giữa Template YAML và skeleton |
| Dùng `parameters.name` trong skeleton nhưng không được thay | Sai context | Dùng `values.name` trong file được fetch |
| File YAML sau render không hợp lệ | Chuỗi có dấu nháy, dấu hai chấm hoặc xuống dòng chưa được serialize | Dùng filter phù hợp như `dump` và kiểm tra YAML output |
| GitHub workflow bị lỗi expression | `fetch:template` đã xử lý cú pháp GitHub Actions | Dùng `copyWithoutTemplating` hoặc quy ước extension |
| Tên file/thư mục không được thay | Giá trị path không đúng cú pháp hoặc path không nằm trong skeleton | Kiểm tra path thực tế và dry-run output |
| File cũ không được ghi đè | File đã tồn tại ở targetPath và `replace` chưa bật | Sửa thứ tự step hoặc bật replace có chủ đích |
| Không đọc được skeleton remote | SCM integration, token, host hoặc quyền đọc chưa đúng | Kiểm tra UrlReader và credential SCM |
| Biểu mẫu không chấp nhận giá trị | JSON Schema required/pattern/enum không khớp | Kiểm tra schema và dữ liệu thực tế |
| Action báo thiếu `values` | Template không ánh xạ tham số cần thiết | Bổ sung key trong input values |
| Template Cookiecutter cũ render sai | Template dùng cú pháp hoặc biến tương thích Cookiecutter | Chỉ bật cookiecutterCompat khi đang migration và kiểm thử lại |

Khi debug, nên kiểm tra lần lượt biểu mẫu, input của action, nguồn skeleton, nội dung render và workspace. Đừng bắt đầu bằng cách sửa file đã publish nếu lỗi xuất phát từ mapping hoặc skeleton nguồn.

## 14. Quy trình phát triển và bảo trì skeleton

Một quy trình duy trì hiệu quả có thể gồm:

1. Xác định golden path: loại service, ngôn ngữ, cấu trúc repository và công cụ bắt buộc.
2. Tách giá trị tùy biến khỏi phần chuẩn: tên, owner, mô tả, runtime option.
3. Khai báo schema và validation cho mọi giá trị người dùng có thể nhập.
4. Viết skeleton với biến nhất quán và quy ước file được render/giữ nguyên.
5. Dùng Template Editor để dry run với bộ dữ liệu đại diện và dữ liệu biên.
6. Review file sinh ra như review source code bình thường.
7. Publish vào repository quản lý template và đăng ký Template entity trong Catalog.
8. Theo dõi task failure, thời gian chạy, chất lượng repository được tạo và phản hồi developer.
9. Phiên bản hóa thay đổi có ảnh hưởng tới repository mới được sinh ra.
10. Cập nhật template theo cùng quy trình review, kiểm thử và phát hành của Platform Engineering.

Skeleton là hợp đồng tạo mã nguồn giữa nhóm Platform và các nhóm phát triển. Nếu đổi tên biến hoặc cấu trúc file, hãy đánh giá ảnh hưởng tới những Template YAML đang dùng skeleton đó.

## 15. Bài thực hành

**Bối cảnh:** nhóm Platform Engineering muốn cung cấp Template tạo Node.js service. Developer nhập tên service, mô tả, owner và repository đích. Scaffolder phải tạo mã nguồn, Catalog descriptor và README theo dữ liệu nhập.

**Yêu cầu:**

1. Tạo thư mục Template với `template.yaml` và thư mục `template/` chứa `catalog-info.yaml`, `package.json`, `README.md`, source code và workflow CI.
2. Khai báo JSON Schema cho `componentName`, `description`, `owner` và `repoUrl`.
3. Thêm validation cho tên service bằng pattern và giới hạn độ dài.
4. Dùng `OwnerPicker` và `RepoUrlPicker` cho các giá trị phù hợp.
5. Viết step `fetch:template` với `url: ./template` và ánh xạ tất cả dữ liệu cần thiết qua `values`.
6. Thay thế tham số trong nội dung `catalog-info.yaml`, `package.json` và `README.md`.
7. Bổ sung ít nhất một ví dụ render tên thư mục theo `values.componentName`.
8. Bảo vệ workflow GitHub Actions bằng `copyWithoutTemplating`.
9. Chạy Template Editor dry run và xác minh cây file, nội dung, YAML/JSON và placeholder.
10. Thêm bước publish và catalog register; kiểm tra output link repository và entity.

**Tiêu chí hoàn thành:** form validate đầu vào; skeleton được fetch đúng; giá trị parameters được truyền qua values; file và directory names được render; cú pháp GitHub Actions được giữ nguyên; không có secret bị ghi vào source; output có thể publish và đăng ký Catalog.

## 16. Câu hỏi tự kiểm tra

1. `fetch:template` thực hiện những công việc nào và không thực hiện công việc nào?
2. Vì sao Template YAML dùng `parameters.*` còn file skeleton dùng `values.*`?
3. Tham số từ biểu mẫu được truyền vào skeleton bằng input nào?
4. Một biểu thức đơn lẻ có giữ kiểu boolean hoặc array không?
5. `targetPath` ảnh hưởng tới vị trí file trong workspace ra sao?
6. Khi nào nên dùng `copyWithoutTemplating`?
7. Vì sao biểu thức GitHub Actions có thể bị Scaffolder xử lý nhầm?
8. Vì sao không đưa secret vào `values`?
9. `replace` ảnh hưởng thế nào khi nhiều step ghi cùng một workspace?
10. Template Editor dry run giúp kiểm tra những gì trước khi publish?

**Gợi ý:** fetch action lấy skeleton, render đường dẫn/nội dung và ghi workspace; nó không publish hoặc register; parameters thuộc Template YAML còn values thuộc skeleton; values là cầu nối; biểu thức đơn giữ kiểu; targetPath là thư mục đích; copyWithoutTemplating bảo toàn nội dung; GitHub Actions dùng cùng delimiter; values có thể bị ghi ra repository; replace cho phép ghi đè file đích; dry run hiển thị cây file và log action.

## Tài liệu tham khảo

- [Backstage – Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/) — parameters, steps, values, output và cú pháp templating.
- [Backstage – Adding your own Templates](https://backstage.io/docs/next/features/software-templates/adding-templates/) — cấu trúc Template entity, template.yaml và thư mục skeleton.
- [Backstage – Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/) — các action fetch, publish và register.
- [Backstage – fetch:template API](https://backstage.io/api/next/functions/_backstage_plugin-scaffolder-backend.index.createFetchTemplateAction.html) — input url, values, targetPath, copyWithoutTemplating, replace và các tùy chọn render.
- [Backstage – Templating Extensions](https://backstage.io/docs/features/software-templates/templating-extensions/) — filter và global có sẵn, cách mở rộng Nunjitsu.
- [Nunjitsu Compatibility](https://github.com/Rugvip/nunjitsu/blob/main/docs/compatibility.md) — cú pháp được hỗ trợ và giới hạn tương thích Nunjucks.
- [Backstage – Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/) — SCM integration, secrets và cấu hình Scaffolder.
- [Backstage v1.40 Release Notes](https://backstage.io/docs/releases/v1.40.0/) — loại bỏ tùy chọn copyWithoutRender và thay bằng copyWithoutTemplating.

Ví dụ trong bài dùng cú pháp Template v1beta3 và action fetch:template hiện hành. Package, action, field extension và API có thể thay đổi theo release Backstage; hãy đối chiếu tài liệu đúng phiên bản trước khi đưa skeleton vào sử dụng.
