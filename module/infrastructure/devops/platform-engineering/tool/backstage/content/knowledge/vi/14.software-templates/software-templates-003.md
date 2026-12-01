# Cấu trúc template.yaml theo API version được hỗ trợ

## 1. Mục tiêu và bối cảnh

Software Templates của Backstage (Scaffolder) mô tả cách tạo một phần mềm mới theo quy trình chuẩn của tổ chức. Một template định nghĩa metadata để Catalog hiển thị, biểu mẫu thu thập đầu vào, chuỗi action chạy ở backend và kết quả trả về cho người dùng. Các action thường lấy skeleton, thay biến, tạo repository trên SCM rồi đăng ký Component mới vào Software Catalog.

Bài học thuộc chương **Software Templates** của module `DEVOPS_BACKSTAGE`. Trọng tâm là cấu trúc descriptor `template.yaml` và API version mà Scaffolder hỗ trợ, để người viết template biết trường nào bắt buộc, dữ liệu đầu vào được khai báo ra sao và các bước thực thi liên kết với nhau như thế nào.

Sau bài học, bạn có thể:

1. Chọn đúng `apiVersion` cho Software Template.
2. Phân biệt template descriptor với `catalog-info.yaml` của Component được tạo ra.
3. Giải thích vai trò của `metadata` và `spec`.
4. Khai báo `parameters` bằng JSON Schema và các field extension.
5. Mô tả `steps`, action, input, điều kiện và dữ liệu output giữa các bước.
6. Sử dụng đúng cú pháp biểu thức của Scaffolder v1beta3.
7. Khai báo output, secrets và quyền truy cập cho các bước phù hợp.
8. Đăng ký, kiểm tra và di trú template cũ.

## 2. Chọn API version chính xác

### 2.1. API version được hỗ trợ cho Software Templates

Với Scaffolder hiện hành, descriptor của Software Template sử dụng:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
```

Hai giá trị này xác định loại entity và phiên bản schema mà Scaffolder dùng để đọc nội dung còn lại. Hãy giữ nguyên cả prefix `scaffolder.backstage.io` lẫn version `v1beta3`.

Không nhầm với `apiVersion` của một Component trong `catalog-info.yaml`. Component thông thường dùng `backstage.io/v1alpha1`; đó là một loại entity khác, có schema và mục đích khác.

### 2.2. Vì sao có ví dụ cũ dùng backstage.io/v1beta2?

Các template cũ từng dùng:

```yaml
apiVersion: backstage.io/v1beta2
kind: Template
```

Định dạng này xuất hiện trong tài liệu Catalog đời trước, nên có thể vẫn gặp ở repository hoặc bài viết cũ. Scaffolder đã loại bỏ hỗ trợ template `backstage.io/v1beta2`; các template cần được di trú sang `scaffolder.backstage.io/v1beta3`. Đổi riêng chuỗi version là chưa đủ nếu phần thân còn dùng cú pháp và cấu trúc cũ.

| Nội dung | Template cũ | Template Scaffolder hiện hành |
| --- | --- | --- |
| API version | `backstage.io/v1beta2` | `scaffolder.backstage.io/v1beta3` |
| Kind | `Template` | `Template` |
| Biểu thức trong descriptor | Cú pháp Handlebars cũ như `{{ parameters.name }}` | Biểu thức `${{ parameters.name }}` |
| Template file/skeleton | Phụ thuộc cách xử lý cũ | `fetch:template` dùng Nunjucks, ví dụ `{{ values.name }}` trong file skeleton |
| Trạng thái | Định dạng lịch sử, đã bỏ hỗ trợ trong Scaffolder | Định dạng được tài liệu và schema Scaffolder hiện hành sử dụng |

Lưu ý: `{{ values.name }}` trong file skeleton là cú pháp Nunjucks để render nội dung file được tạo. Nó khác biểu thức `${{ parameters.name }}` dùng trong descriptor để truyền dữ liệu từ form vào action.

### 2.3. Không chọn version chỉ dựa trên tài liệu Catalog

Một số trang Descriptor Format cũ vẫn mô tả `Template` với `backstage.io/v1beta2`. Khi viết hoặc nâng cấp Software Template, hãy dùng tài liệu Software Templates/Scaffolder và schema `Template.v1beta3` làm căn cứ. Catalog vẫn lưu Template như một entity, nhưng Scaffolder quy định API version và cấu trúc template mà nó xử lý.

## 3. Khung tổng thể của template.yaml

Một descriptor v1beta3 có dạng:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: nodejs-service
  title: Node.js Service
  description: Tạo dịch vụ Node.js theo chuẩn nền tảng
  tags:
    - nodejs
    - service
spec:
  owner: group:platform
  type: service
  parameters:
    - title: Thông tin dịch vụ
      type: object
      required:
        - name
      properties:
        name:
          title: Tên dịch vụ
          type: string
  steps:
    - id: fetchBase
      name: Tạo mã nguồn ban đầu
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
  output:
    text:
      - title: Hoàn tất
        content: Dịch vụ ${{ parameters.name }} đã được tạo.
```

Khung này có bốn phần:

- `apiVersion` và `kind` xác định schema entity.
- `metadata` mô tả template để hiển thị và tìm kiếm trong Catalog.
- `spec` khai báo loại template, biểu mẫu, các action và kết quả.
- `steps` là chuỗi công việc mà Scaffolder backend thực thi.

Schema v1beta3 yêu cầu entity có `spec`; trong `spec`, hai trường bắt buộc là `type` và `steps`. `metadata.name` là tên định danh entity theo quy tắc chung của Catalog. `owner`, `parameters` và `output` có thể tùy chọn theo schema, nhưng thường được khai báo để template có người chịu trách nhiệm, có form đầu vào và có kết quả rõ ràng.

## 4. Phân tích metadata và spec

### 4.1. apiVersion và kind

| Trường | Giá trị | Ý nghĩa |
| --- | --- | --- |
| `apiVersion` | `scaffolder.backstage.io/v1beta3` | Schema của Software Template |
| `kind` | `Template` | Đánh dấu entity là một template dùng bởi Scaffolder |

Không đổi `kind` thành `Component`. Template là định nghĩa quy trình tạo phần mềm; Component là entity phần mềm được sinh ra sau khi quy trình chạy thành công và được đăng ký vào Catalog.

### 4.2. metadata

`metadata` chứa thông tin nhận diện và hiển thị:

| Trường | Bắt buộc | Mục đích |
| --- | --- | --- |
| `name` | Có theo entity metadata | Tên định danh duy nhất trong namespace |
| `namespace` | Không | Namespace của template; mặc định theo quy tắc Catalog |
| `title` | Không nhưng nên có | Tên thân thiện hiển thị trong trang Create |
| `description` | Không nhưng nên có | Mô tả template tạo ra gì và dùng khi nào |
| `tags` | Không | Từ khóa tìm kiếm/lọc template |
| `annotations` | Không | Metadata bổ sung theo quy ước của tổ chức |

Ví dụ:

```yaml
metadata:
  name: java-spring-service
  title: Java Spring Boot Service
  description: Tạo dịch vụ Spring Boot có CI và TechDocs cơ bản
  tags:
    - java
    - spring-boot
    - backend
```

`metadata.name` nên ổn định, viết theo quy tắc tên entity của Catalog và không phụ thuộc vào nội dung người dùng nhập khi chạy template. `title` và `description` giúp developer chọn đúng golden path.

### 4.3. spec.type

`spec.type` là trường bắt buộc, mô tả loại phần mềm mà template tạo ra, ví dụ `service`, `website` hoặc `library`. Giá trị này nên khớp với taxonomy `spec.type` của Component do template sinh ra để Catalog và các plugin có thể phân loại nhất quán.

Ví dụ:

```yaml
spec:
  type: service
```

`spec.type` mô tả loại đầu ra của template; nó không phải `kind` của entity Template.

### 4.4. spec.owner và spec.lifecycle

`spec.owner` là entity reference của User hoặc Group chịu trách nhiệm phát triển, duy trì template. Schema v1beta3 cho phép bỏ trống, nhưng với template dùng trong tổ chức nên khai báo một owner có thật trong Catalog:

```yaml
spec:
  owner: group:platform-engineering
  lifecycle: production
```

`spec.lifecycle` mô tả trạng thái vòng đời template, thường dùng các giá trị như `experimental`, `production` hoặc `deprecated`. Đây là metadata giúp người dùng hiểu mức độ sẵn sàng của golden path; không thay thế cơ chế versioning của file hoặc Git repository.

## 5. Khai báo biểu mẫu với spec.parameters

### 5.1. parameters là JSON Schema

`spec.parameters` mô tả dữ liệu người dùng nhập trên giao diện Scaffolder. Mỗi form step là một JSON Schema, có thể khai báo:

- `type` để xác định kiểu dữ liệu.
- `properties` để định nghĩa field.
- `required` để bắt buộc field.
- `default`, `enum`, `pattern`, `minLength` và các ràng buộc JSON Schema khác.
- Các khóa `ui:*` để tùy chỉnh giao diện.

Một form đơn:

```yaml
parameters:
  - title: Thông tin dịch vụ
    description: Nhập thông tin cơ bản của ứng dụng
    type: object
    required:
      - name
      - description
    properties:
      name:
        title: Tên dịch vụ
        type: string
        description: Tên duy nhất, dùng kebab-case
        minLength: 3
        pattern: '^[a-z0-9]+(?:-[a-z0-9]+)*$'
        ui:autofocus: true
      description:
        title: Mô tả
        type: string
        minLength: 10
```

Mảng `parameters` có thể gồm nhiều form step. Giao diện sẽ hiển thị các bước tuần tự, giúp chia biểu mẫu dài thành các phần như thông tin dịch vụ, owner, repository và cấu hình triển khai.

### 5.2. Nhiều form step

```yaml
parameters:
  - title: Thông tin dịch vụ
    type: object
    required:
      - name
    properties:
      name:
        title: Tên dịch vụ
        type: string

  - title: Quyền sở hữu
    type: object
    required:
      - owner
    properties:
      owner:
        title: Nhóm sở hữu
        type: string
        ui:field: OwnerPicker
        ui:options:
          catalogFilter:
            kind: Group

  - title: Repository
    type: object
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Repository đích
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
```

Mỗi phần tử trong mảng là một JSON Schema cho một form step. Field đã nhập được tổng hợp thành object `parameters` để các action sử dụng. Có thể dùng trường `when` trên form step để hiển thị có điều kiện dựa trên câu trả lời của bước trước; các field bị ẩn sẽ không được gửi như dữ liệu đầu vào cuối cùng.

### 5.3. Các field extension thường dùng

| Field extension | Kiểu dữ liệu | Mục đích |
| --- | --- | --- |
| `OwnerPicker` | string | Chọn User hoặc Group từ Catalog |
| `RepoUrlPicker` | string | Chọn host, owner/project và repository |
| `RepoBranchPicker` | string | Chọn branch từ repository; khả năng hỗ trợ phụ thuộc phiên bản và SCM provider |
| `EntityPicker` | string | Chọn entity có sẵn trong Catalog |
| `Secret` | string | Nhập giá trị bí mật, được che trong giao diện |

Ví dụ chọn owner:

```yaml
owner:
  title: Owner
  type: string
  ui:field: OwnerPicker
  ui:options:
    catalogFilter:
      kind: Group
```

Ví dụ chọn repository:

```yaml
repoUrl:
  title: Repository
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
      - gitlab.example.corp
```

Các host trong `allowedHosts` phải tương ứng với SCM integration mà Backstage đã cấu hình. Field extension chỉ tạo trải nghiệm nhập liệu; nó không tự cài credential, cấp quyền ghi repository hoặc cấu hình backend integration.

### 5.4. Bảo vệ dữ liệu nhạy cảm trong form

Không yêu cầu người dùng nhập token rồi truyền nó như một parameter thông thường nếu có thể dùng cơ chế secret phù hợp. Field `Secret` giúp che dữ liệu trong giao diện review:

```yaml
parameters:
  - title: Thông tin xác thực
    required:
      - username
      - password
    properties:
      username:
        title: Username
        type: string
      password:
        title: Password
        type: string
        ui:field: Secret
```

Khi dùng secrets trong template, tham chiếu bằng `${{ secrets.password }}` trong input của action. Không ghi giá trị bí mật vào log, output, file skeleton hoặc repository được tạo.

## 6. Khai báo chuỗi thực thi với spec.steps

### 6.1. Mỗi step gọi một action

`spec.steps` là mảng các action được Scaffolder backend thực thi theo thứ tự. Schema v1beta3 yêu cầu mỗi step có trường `action`. Các trường thường dùng:

| Trường | Vai trò |
| --- | --- |
| `id` | Định danh step để tham chiếu output ở bước sau |
| `name` | Tên hiển thị trong tiến trình chạy |
| `action` | ID của action đã được backend đăng ký |
| `input` | Object tham số truyền vào action |
| `if` | Điều kiện để bỏ qua hoặc chạy step |
| `each` | Lặp cùng một action trên mảng/object đầu vào |
| `backstage:permissions` | Gắn permission tags cho step nếu policy Scaffolder sử dụng |

Ví dụ:

```yaml
steps:
  - id: fetchBase
    name: Lấy skeleton
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}

  - id: publish
    name: Tạo repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: ${{ parameters.description }}
```

`id` nên duy nhất trong template và nên dùng camelCase để tham chiếu output thuận tiện bằng dot notation. Nếu step ID có dấu gạch nối, dùng bracket notation, ví dụ `steps['publish-repo'].output.remoteUrl`, để tránh dấu gạch nối bị diễn giải như phép trừ trong biểu thức.

### 6.2. Action phải tồn tại trong backend

`action` là tên action đã được đăng ký bởi Scaffolder backend hoặc module action tương ứng. Ví dụ:

- `fetch:template`: lấy skeleton và render biến vào file.
- `fetch:plain`: lấy nội dung file mà không render template variables.
- `publish:github`: publish repository lên GitHub.
- `catalog:register`: đăng ký entity mới vào Software Catalog.
- Custom action: action do tổ chức tự triển khai và đăng ký.

Tên action trong YAML phải khớp chính xác với ID được backend đăng ký. Template có thể đúng schema nhưng vẫn thất bại khi chạy nếu action chưa được cài hoặc chưa được đăng ký.

### 6.3. Điều kiện và vòng lặp

`if` cho phép bỏ qua step khi biểu thức trả về giá trị false-like:

```yaml
- id: publishDocs
  name: Publish documentation
  action: publish:github
  if: ${{ parameters.publishDocs }}
  input:
    repoUrl: ${{ parameters.docsRepoUrl }}
```

`each` cho phép chạy một step nhiều lần trên từng phần tử của mảng/object:

```yaml
- id: createConfig
  name: Tạo cấu hình cho từng môi trường
  action: fetch:template
  each: ${{ parameters.environments }}
  input:
    url: ./environment
    targetPath: ./config/${{ each.value }}
    values:
      environment: ${{ each.value }}
```

Giá trị hiện tại của vòng lặp có thể được tham chiếu qua `each.value`. Khi dùng `each`, output của step được trả về dưới dạng mảng theo từng lần lặp.

Nếu một step trước đó thất bại, các step sau mặc định bị bỏ qua. Có thể dùng `${{ failure() }}` cho bước cleanup khi thất bại hoặc `${{ always() }}` cho bước cần chạy bất kể kết quả trước đó; action cleanup phải được thiết kế an toàn khi tài nguyên chưa tồn tại.

### 6.4. Biểu thức và phạm vi biến

Với API v1beta3, dùng biểu thức Nunjucks theo dạng `${{ ... }}` trong descriptor:

| Biến | Phạm vi | Ví dụ |
| --- | --- | --- |
| `parameters` | Dữ liệu người dùng nhập từ form | `${{ parameters.name }}` |
| `secrets` | Bí mật được truyền vào task | `${{ secrets.token }}` |
| `steps` | Output của step đã chạy | `${{ steps['publish'].output.remoteUrl }}` |
| `each` | Giá trị vòng lặp trong step có `each` | `${{ each.value }}` |

Các biểu thức trong `template.yaml` được đánh giá bởi Scaffolder. Khi action `fetch:template` render file trong thư mục skeleton, truyền dữ liệu qua `input.values` và dùng cú pháp Nunjucks `{{ values.name }}` bên trong file được tạo.

Ví dụ descriptor:

```yaml
- id: fetchBase
  action: fetch:template
  input:
    url: ./skeleton
    values:
      name: ${{ parameters.name }}
      owner: ${{ parameters.owner }}
```

Ví dụ file `skeleton/catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: {{ values.name }}
spec:
  type: service
  lifecycle: production
  owner: {{ values.owner }}
```

`parameters.name` là dữ liệu của form trong template descriptor; `values.name` là biến đã được action fetch:template nhận và đưa vào skeleton. Nếu quên ánh xạ trong `input.values`, file skeleton sẽ không có dữ liệu tương ứng.

## 7. Khai báo output cho người dùng

`spec.output` mô tả thông tin hiển thị sau khi task hoàn tất. Output thường liên kết tới repository vừa tạo, entity đã đăng ký hoặc phần hướng dẫn bổ sung.

### 7.1. links

Một link có thể trỏ tới URL bên ngoài hoặc entity trong Catalog:

```yaml
output:
  links:
    - title: Repository
      url: ${{ steps['publish'].output.remoteUrl }}
    - title: Mở trong Catalog
      icon: catalog
      entityRef: ${{ steps['register'].output.entityRef }}
```

Các thuộc tính thường dùng:

- `title`: nhãn hiển thị cho liên kết.
- `url`: URL bên ngoài, thường là repository hoặc dashboard.
- `entityRef`: entity reference trong Catalog.
- `icon`: tên icon dùng để minh họa.
- `if`: điều kiện tùy chọn để chỉ hiển thị link khi biểu thức đúng.

### 7.2. text

`output.text` cho phép hiển thị nội dung Markdown sau khi task chạy:

```yaml
output:
  text:
    - title: Thông tin triển khai
      content: |
        **Dịch vụ:** ${{ parameters.name }}

        Repository đã được tạo và đăng ký trong Software Catalog.
```

Có thể dùng output của step trong cả `links` và `text`. Chỉ tham chiếu step ID đã tồn tại và output field thực sự được action trả về.

## 8. Secrets, presentation và permission tags

### 8.1. spec.secrets.schema

`spec.secrets.schema` mô tả JSON Schema để xác thực các secret được truyền vào khi tạo task, đặc biệt hữu ích khi task được tạo qua API hoặc CI/CD thay vì form UI:

```yaml
spec:
  secrets:
    schema:
      type: object
      required:
        - NPM_TOKEN
      properties:
        NPM_TOKEN:
          type: string
          description: Token dùng để publish package
```

Action có thể nhận secret bằng biểu thức `${{ secrets.NPM_TOKEN }}`. Ngoài ra, Backstage có thể cấu hình secret dùng chung qua `scaffolder.defaultEnvironment.secrets`; khi dùng cơ chế đó, tham chiếu theo namespace `${{ environment.secrets.NPM_TOKEN }}`. Secrets chỉ nên được sử dụng trong backend action, không đưa vào file đầu ra, output hoặc log.

### 8.2. spec.presentation và formDecorators

`spec.presentation` cho phép tùy chỉnh một số nhãn nút trên giao diện Scaffolder:

```yaml
spec:
  presentation:
    buttonLabels:
      backButtonText: Quay lại
      reviewButtonText: Xem lại
      createButtonText: Tạo dịch vụ
```

`spec.formDecorators` là danh sách decorator đã được đăng ký để chạy trước khi form được submit. Mỗi decorator có `id` và có thể có object `input`. Chỉ khai báo khi ứng dụng đã cài và đăng ký decorator tương ứng; schema chấp nhận một ID không có nghĩa runtime đã biết cách thực thi nó.

### 8.3. Permission tags cho parameters và steps

Có thể gắn `backstage:permissions` lên một parameter form step hoặc một step thực thi:

```yaml
parameters:
  - title: Thông tin vận hành
    properties:
      productionNamespace:
        title: Production namespace
        type: string
    backstage:permissions:
      tags:
        - production

steps:
  - id: deployProduction
    name: Triển khai production
    action: deploy:kubernetes
    backstage:permissions:
      tags:
        - production
    input:
      namespace: ${{ parameters.productionNamespace }}
```

Tags là metadata để Permission Policy của Scaffolder quyết định ai được xem parameter hoặc chạy step. Chỉ thêm tag chưa tạo ra chính sách bảo mật; backend phải bật Permission Framework và có policy xử lý các permission tương ứng. Không dùng tag thay cho kiểm tra quyền bên trong custom action hoặc hệ thống đích.

## 9. Ví dụ hoàn chỉnh: tạo và đăng ký Node.js service

Một template thực tế thường đi cùng thư mục skeleton:

```text
nodejs-service/
├── template.yaml
└── skeleton/
    ├── package.json
    ├── src/
    │   └── index.ts
    └── catalog-info.yaml
```

Nội dung `template.yaml`:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: nodejs-service
  title: Node.js Service
  description: Tạo dịch vụ Node.js theo chuẩn Platform Engineering
  tags:
    - nodejs
    - backend
    - recommended
spec:
  owner: group:platform-engineering
  type: service
  lifecycle: production

  parameters:
    - title: Thông tin dịch vụ
      description: Khai báo thông tin cơ bản của Component
      type: object
      required:
        - name
        - description
        - owner
      properties:
        name:
          title: Tên dịch vụ
          type: string
          minLength: 3
          pattern: '^[a-z0-9]+(?:-[a-z0-9]+)*$'
        description:
          title: Mô tả
          type: string
          minLength: 10
        owner:
          title: Nhóm sở hữu
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group

    - title: Repository
      type: object
      required:
        - repoUrl
      properties:
        repoUrl:
          title: Repository đích
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com

  steps:
    - id: fetchBase
      name: Tạo mã nguồn từ skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          description: ${{ parameters.description }}
          owner: ${{ parameters.owner }}

    - id: publish
      name: Tạo GitHub repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: ${{ parameters.description }}
        defaultBranch: main

    - id: register
      name: Đăng ký Component vào Catalog
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps['publish'].output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml

  output:
    links:
      - title: Mở repository
        url: ${{ steps['publish'].output.remoteUrl }}
      - title: Mở Component trong Catalog
        icon: catalog
        entityRef: ${{ steps['register'].output.entityRef }}
    text:
      - title: Hoàn tất
        content: |
          Đã tạo dịch vụ **${{ parameters.name }}**.
          Owner: **${{ parameters.owner }}**
```

Ví dụ file `skeleton/catalog-info.yaml` được render bởi `fetch:template`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: {{ values.name }}
  description: {{ values.description }}
spec:
  type: service
  lifecycle: production
  owner: {{ values.owner }}
```

Luồng thực thi của ví dụ:

1. Người dùng nhập tên, mô tả, owner và repository.
2. `fetch:template` lấy nội dung thư mục `skeleton`, thay các biến `values` và tạo workspace.
3. `publish:github` tạo repository và trả về các output như `remoteUrl`, `repoContentsUrl`.
4. `catalog:register` dùng URL nội dung repository để đăng ký `catalog-info.yaml`.
5. `spec.output` hiển thị link repository và Component trong Catalog.

Các action publish yêu cầu SCM integration và credential phù hợp trong backend. `RepoUrlPicker.allowedHosts` phải khớp host được hỗ trợ. Nếu tên action hoặc input khác với action/module đang cài, cần điều chỉnh theo schema của action đó.

## 10. Đưa template vào Software Catalog

Tạo file `template.yaml` chưa đủ để template xuất hiện trên trang Create. Catalog phải ingest file đó như một entity `Template`.

### 10.1. Đăng ký qua catalog.locations

Ví dụ đăng ký template trong Git repository:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/platform-templates/blob/main/nodejs-service/template.yaml
      rules:
        - allow: [Template]
```

Hoặc đăng ký file local nằm trong backend package:

```yaml
catalog:
  locations:
    - type: file
      target: template.yaml
      rules:
        - allow: [Template]
```

Với `type: file`, đường dẫn được phân giải theo môi trường backend đang chạy. Khi template nằm trong repository riêng, URL location cần truy cập được từ backend và cần dùng đúng URL mà integration hỗ trợ.

### 10.2. Refresh location sau khi thay đổi

Khi thêm hoặc sửa template, Catalog có thể vẫn đang hiển thị phiên bản đã ingest trước đó. Mở trang Catalog, chuyển sang mục Locations, tìm location chứa file template và chạy refresh. Sau khi processing hoàn tất, mở trang Create để xác nhận template mới hoặc phiên bản mới đã xuất hiện.

Có thể dùng Catalog Import hoặc Discovery provider để quản lý nguồn template theo quy trình của tổ chức. Dù dùng cách nào, Catalog vẫn cần đọc được entity Template đúng API version và rule của location phải cho phép kind Template.

## 11. Di trú template cũ sang v1beta3

### 11.1. Chuyển API version và tách form khỏi action

Khi nâng cấp template lịch sử `backstage.io/v1beta2`:

1. Đổi `apiVersion` thành `scaffolder.backstage.io/v1beta3`.
2. Giữ `kind: Template` và kiểm tra lại `metadata.name`.
3. Chuyển các form schema vào `spec.parameters`.
4. Chuyển các action thực thi thành các phần tử riêng trong `spec.steps`.
5. Bảo đảm mỗi step có `action` và các input đúng với action tương ứng.
6. Cập nhật biểu thức template sang cú pháp v1beta3.
7. Kiểm tra Catalog backend đã cấu hình `ScaffolderEntitiesProcessor` nếu phiên bản Backstage đang dùng yêu cầu processor này để nhận diện entity Template v1beta3.

Trong cấu trúc mới, `parameters` chỉ mô tả form đầu vào; `steps` chứa các hành động backend. Không để action object nằm lẫn trong mảng form parameters theo mẫu cũ.

### 11.2. Chuyển cú pháp biểu thức

Biểu thức trong descriptor v1beta3 dùng dạng `${{ ... }}`:

| Ý nghĩa | Cú pháp legacy thường gặp | Cú pháp v1beta3 |
| --- | --- | --- |
| Lấy giá trị form | `{{ parameters.name }}` | `${{ parameters.name }}` |
| Lấy output step | Cú pháp Handlebars cũ | `${{ steps['publish'].output.remoteUrl }}` |
| Dùng giá trị trong skeleton | Helper Handlebars cũ | Truyền qua `input.values` rồi dùng Nunjucks `{{ values.name }}` |

Scaffolder v1beta3 chuyển sang Nunjucks cho biểu thức template; các helper Handlebars cũ không được bảo đảm hoạt động. Nếu template cũ phụ thuộc helper riêng, hãy thay bằng filter/global Nunjucks được hỗ trợ hoặc triển khai templating extension phù hợp.

### 11.3. Giữ riêng API version của entity đầu ra

Sau khi nâng cấp descriptor, file `skeleton/catalog-info.yaml` vẫn mô tả Component được tạo ra. Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: my-service
spec:
  type: service
  lifecycle: production
  owner: group:platform-engineering
```

Không đổi `catalog-info.yaml` sang `scaffolder.backstage.io/v1beta3`. API version của Template và API version của Component là hai hợp đồng khác nhau.

## 12. Kiểm tra và troubleshooting

### 12.1. Checklist trước khi đăng ký

- [ ] `apiVersion` là `scaffolder.backstage.io/v1beta3`.
- [ ] `kind` là `Template`.
- [ ] `metadata.name` hợp lệ và duy nhất trong namespace.
- [ ] `spec.type` có giá trị.
- [ ] `spec.steps` tồn tại và mỗi step có `action`.
- [ ] Các action ID đã được đăng ký trong backend.
- [ ] Mỗi `input` khớp schema của action.
- [ ] Field trong `required` được khai báo trong `properties`.
- [ ] Các biểu thức tham chiếu đúng `parameters`, `secrets` và step output.
- [ ] `fetch:template` truyền đủ biến qua `input.values` cho skeleton.
- [ ] Host trong RepoUrlPicker có SCM integration tương ứng.
- [ ] Output chỉ tham chiếu step ID và output field có thật.
- [ ] Secret không bị ghi vào log, output hoặc file được publish.
- [ ] Catalog location cho phép `Template`.

### 12.2. Kiểm tra schema và chạy thử

Schema chính thức của Scaffolder v1beta3 định nghĩa `apiVersion`, `kind`, các trường `spec` và cấu trúc `steps`. Có thể dùng JSON Schema này trong editor hỗ trợ YAML để phát hiện lỗi cấu trúc sớm:

- [Backstage Template.v1beta3.schema.json](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-common/src/Template.v1beta3.schema.json)

Sau khi schema hợp lệ:

1. Đăng ký template vào Catalog.
2. Refresh Location và kiểm tra entity Template đã được ingest.
3. Mở trang `/create` và chọn template.
4. Điền form với dữ liệu hợp lệ và kiểm tra màn hình review.
5. Chạy task, theo dõi log từng step và kiểm tra output.
6. Kiểm tra repository, file `catalog-info.yaml` và entity Component cuối cùng.

Schema validation không chứng minh action đã cài, credential có quyền hoặc SCM host có thể truy cập. Cần chạy thử trong môi trường có cấu hình backend tương ứng.

### 12.3. Lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Template không xuất hiện ở trang Create | Catalog chưa ingest location hoặc chưa refresh | Kiểm tra Location và chạy refresh |
| Catalog báo không hỗ trợ API version | Descriptor vẫn dùng `backstage.io/v1beta2` hoặc ghi sai prefix | Di trú sang `scaffolder.backstage.io/v1beta3` |
| Entity Template có nhưng task không chạy | `spec.steps` thiếu hoặc action ID chưa đăng ký | Kiểm tra action và cấu hình Scaffolder backend |
| Form không hiển thị field | JSON Schema sai cấu trúc hoặc thiếu `properties` | Kiểm tra `parameters` theo JSON Schema |
| Không chọn được owner | OwnerPicker không tìm thấy User/Group phù hợp | Kiểm tra entity trong Catalog và `catalogFilter` |
| RepoUrlPicker không có host | Host chưa có trong `allowedHosts` hoặc SCM integration | Đồng bộ cấu hình field và backend integration |
| Action không nhận giá trị form | Sai tên field hoặc tham chiếu sai context | Dùng `${{ parameters.fieldName }}` và kiểm tra `input` |
| File skeleton còn nguyên placeholder | Chưa dùng `fetch:template` hoặc chưa ánh xạ `input.values` | Truyền biến và dùng `{{ values.name }}` trong skeleton |
| Không đọc được output step | Step ID sai hoặc action không trả field đó | Kiểm tra step ID và output thực tế của action |
| Publish repository bị từ chối | Thiếu token, scope hoặc quyền SCM | Kiểm tra integration và quyền credential |
| Component không được đăng ký | Sai `repoContentsUrl` hoặc `catalogInfoPath` | Kiểm tra output của publish action và đường dẫn descriptor |

## 13. Bài tập thực hành

Hãy xây dựng template tạo một dịch vụ backend cho tổ chức:

1. Khai báo API version v1beta3 và metadata cho template.
2. Thiết kế hai form step: thông tin dịch vụ và repository.
3. Dùng OwnerPicker để chọn Group sở hữu.
4. Dùng RepoUrlPicker để giới hạn SCM host.
5. Tạo skeleton có `package.json`, source code và `catalog-info.yaml`.
6. Dùng `fetch:template` để render skeleton.
7. Dùng publish action để tạo repository.
8. Dùng `catalog:register` để đăng ký Component.
9. Tạo output link tới repository và entity Catalog.
10. Đăng ký template qua Catalog location và chạy thử trên trang Create.

**Tiêu chí hoàn thành:** descriptor dùng đúng `scaffolder.backstage.io/v1beta3`, schema hợp lệ, form tạo được dữ liệu đầu vào, steps thực thi theo thứ tự, output liên kết tới tài nguyên đã tạo và Component mới xuất hiện trong Catalog.

## Tài liệu tham khảo chính thức

- [Backstage – Adding your own Templates](https://backstage.io/docs/features/software-templates/adding-templates/)
- [Backstage – Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage – ui:options Examples](https://backstage.io/docs/features/software-templates/ui-options-examples/)
- [Backstage – Template v1beta3 JSON Schema](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-common/src/Template.v1beta3.schema.json)
- [Backstage – Migrating to v1beta3 templates](https://backstage.io/docs/features/software-templates/migrating-from-v1beta2-to-v1beta3/)
- [Backstage – Authorizing scaffolder tasks, parameters, steps, and actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage – Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage – Software Catalog Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
