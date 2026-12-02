# Thiết kế biểu mẫu parameters bằng JSON Schema

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của `spec.parameters` trong Software Template và cách Scaffolder chuyển dữ liệu biểu mẫu thành template parameters.
2. Thiết kế form theo JSON Schema với `properties`, `required`, kiểu dữ liệu, giá trị mặc định và quy tắc validation.
3. Chọn widget phù hợp bằng `ui:widget`, `ui:options` và `ui:field`.
4. Chia biểu mẫu thành nhiều bước, dùng điều kiện `when` để hiển thị các trường theo lựa chọn của người dùng.
5. Sử dụng field extension như `OwnerPicker`, `RepoUrlPicker` và `Secret` đúng mục đích.
6. Truyền dữ liệu từ `parameters` và `secrets` vào action, đồng thời bảo vệ thông tin nhạy cảm.
7. Kiểm thử form với dữ liệu hợp lệ, dữ liệu sai và các nhánh điều kiện.

> **Ngữ cảnh DEVOPS_BACKSTAGE:** Module xây dựng developer portal với Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời tích hợp công cụ DevOps, quản lý danh tính và triển khai an toàn. Biểu mẫu parameters là giao diện để developer khai báo thông tin service mới. Một form tốt giúp thu thập đúng tên, owner, loại service, repository và tùy chọn triển khai, đồng thời giữ metadata nhất quán cho Catalog và các hệ thống DevOps.

## 1. Parameters là phần đầu vào của Software Template

Software Template mô tả một quy trình tạo tài nguyên. Trong file `template.yaml`, `spec.parameters` khai báo dữ liệu người dùng cần cung cấp trước khi Scaffolder chạy các action trong `spec.steps`.

Một form parameters có thể chứa một bước duy nhất hoặc nhiều bước trong wizard. Mỗi bước là một JSON Schema mô tả object dữ liệu đầu vào, kết hợp thêm các thuộc tính `ui:*` để điều khiển cách hiển thị.

```mermaid
flowchart TD
    T[Software Template] --> P[spec.parameters]
    P --> SCHEMA[JSON Schema]
    SCHEMA --> UI[Scaffolder form UI]
    UI --> USER[Developer nhập dữ liệu]
    USER --> VALID[Validate required / type / constraints]
    VALID --> REVIEW[Review inputs]
    REVIEW --> PARAMS[parameters object]
    PARAMS --> STEPS[spec.steps actions]
    STEPS --> OUTPUT[Repository / Catalog entity / resources]
```

Có thể phân biệt ba lớp:

| Lớp | Khai báo ở đâu | Trách nhiệm |
| --- | --- | --- |
| Form data | `spec.parameters` | Thu thập và kiểm tra dữ liệu người dùng |
| UI schema | Các thuộc tính `ui:*` trong JSON Schema | Chọn widget, gợi ý và cách trình bày |
| Workflow | `spec.steps` | Dùng dữ liệu đã nhập để thực hiện action |

Ví dụ, form thu thập `componentName` và `owner`; action `fetch:template` dùng các giá trị này để tạo file cấu hình; action publish tạo repository; action Catalog đăng ký entity mới.

**Parameters không phải danh sách action.** Chúng định nghĩa dữ liệu đầu vào. Những thao tác tạo file, gọi Git, tạo resource hoặc đăng ký Catalog được khai báo riêng trong `spec.steps`.

## 2. Cấu trúc cơ bản của JSON Schema form

Một template có thể khai báo một form đơn giản như sau:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service
  title: Create a service
  description: Tạo service mới theo chuẩn nền tảng
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Thông tin service
      description: Khai báo metadata cơ bản của service
      type: object
      required:
        - componentName
        - owner
      properties:
        componentName:
          title: Tên service
          type: string
          description: Tên duy nhất, dùng kebab-case
        owner:
          title: Nhóm sở hữu
          type: string
```

Các thuộc tính quan trọng:

- `title`: tên bước hoặc nhãn của trường.
- `description`: hướng dẫn ngắn cho người nhập.
- `type`: kiểu dữ liệu theo JSON Schema.
- `properties`: danh sách trường của object.
- `required`: các trường bắt buộc trong object hiện tại.
- `default`: giá trị ban đầu được điền vào form.
- `enum`: tập giá trị được phép chọn.
- `ui:*`: cấu hình giao diện được Backstage/RJSF sử dụng.

`default` chỉ điền sẵn giá trị ban đầu; nó không làm trường trở thành bắt buộc. Muốn bắt buộc người dùng cung cấp giá trị, hãy khai báo key trong `required` của object chứa property đó.

### 2.1. Một bước hoặc nhiều bước

Một form đơn giản có thể dùng một phần tử trong mảng `parameters`. Khi form dài hoặc có nhiều nhóm thông tin, hãy chia thành các bước riêng:

```yaml
parameters:
  - title: Thông tin service
    description: Tên, mô tả và owner
    type: object
    required:
      - componentName
    properties:
      componentName:
        type: string
      description:
        type: string

  - title: Repository
    description: Chọn nơi lưu source code
    type: object
    required:
      - repoUrl
    properties:
      repoUrl:
        type: string

  - title: Tùy chọn triển khai
    type: object
    properties:
      enableDeployment:
        type: boolean
        default: false
```

Mỗi phần tử trong mảng là một bước hiển thị trong wizard. Các bước có thể có `title`, `description`, `required` và `properties` riêng. Tên thuộc tính cần nhất quán giữa các bước và khi tham chiếu trong workflow.

### 2.2. Đặt tên key cho parameters

Tên key là tên biến dùng trong template expression, ví dụ `${{ parameters.componentName }}`. Vì vậy:

- Dùng camelCase nhất quán: `componentName`, `repositoryUrl`, `enableDeployment`.
- Tránh dùng nhãn hiển thị làm key nếu nhãn có dấu cách hoặc thay đổi theo ngôn ngữ.
- Chọn tên biểu đạt ý nghĩa dữ liệu, không đặt tên chung chung như `value1` hoặc `input2`.
- Không dùng cùng một key cho hai ý nghĩa khác nhau ở các bước.

`spec.owner` trong metadata Template là nhóm chịu trách nhiệm duy trì template. Trường `parameters.owner` là owner do người dùng chọn cho Component mới; hai trường có vai trò khác nhau.

## 3. Chọn kiểu dữ liệu cho từng trường

JSON Schema xác định kiểu dữ liệu mà form sẽ tạo ra. Chọn kiểu đúng giúp giảm lỗi khi truyền dữ liệu vào action.

### 3.1. String

Dùng `type: string` cho tên, mô tả, URL hoặc mã định danh:

```yaml
componentName:
  title: Tên service
  type: string
  description: Tên duy nhất của service
```

Có thể bổ sung ràng buộc:

```yaml
componentName:
  title: Tên service
  type: string
  minLength: 3
  maxLength: 40
  pattern: '^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$'
  ui:autofocus: true
  ui:help: Chỉ dùng chữ thường, số và dấu gạch ngang
```

Trong ví dụ:

- `minLength` và `maxLength` giới hạn độ dài.
- `pattern` yêu cầu chuỗi khớp biểu thức chính quy.
- `ui:autofocus` đưa con trỏ vào trường khi form mở.
- `ui:help` hiển thị gợi ý bên dưới trường.

Nếu muốn nhập mô tả nhiều dòng, dùng `ui:widget: textarea` và `ui:options.rows`.

### 3.2. Enum: chọn một giá trị có sẵn

Dùng `enum` khi chỉ có một tập giá trị được chấp nhận:

```yaml
serviceType:
  title: Loại service
  type: string
  enum:
    - service
    - website
    - library
  enumNames:
    - Backend service
    - Website
    - Shared library
  default: service
```

`enum` là giá trị thực được lưu vào parameters; `enumNames` là nhãn thân thiện hiển thị trong form. Hai danh sách cần có thứ tự và số phần tử tương ứng.

Giá trị thực nên ổn định và phù hợp với metadata Catalog hoặc action phía sau. Không dùng nhãn hiển thị thay cho giá trị chuẩn nếu action cần một mã cố định.

### 3.3. Number và integer

Dùng `number` hoặc `integer` cho số lượng, port, replica hoặc timeout:

```yaml
replicas:
  title: Số replica
  type: integer
  minimum: 1
  maximum: 10
  default: 2

requestTimeout:
  title: Request timeout (giây)
  type: number
  minimum: 1
  maximum: 120
  default: 30
```

Ràng buộc số giúp ngăn các giá trị ngoài phạm vi. Giới hạn trong form cần phù hợp với giới hạn thực tế của hạ tầng và action.

### 3.4. Boolean

Dùng `boolean` cho lựa chọn bật/tắt:

```yaml
enableDeployment:
  title: Tạo cấu hình triển khai?
  type: boolean
  default: false
```

Mặc định, boolean thường hiển thị checkbox. Nếu muốn lựa chọn Yes/No dạng radio, có thể dùng:

```yaml
enableMonitoring:
  title: Bật monitoring?
  type: boolean
  ui:widget: radio
```

Boolean trả về `true` hoặc `false`. Hãy dùng giá trị boolean thực trong điều kiện và action, tránh chuyển thành chuỗi `"true"` hoặc `"false"` nếu không cần.

### 3.5. Array

Dùng `array` khi người dùng có thể chọn nhiều giá trị:

```yaml
environments:
  title: Môi trường triển khai
  type: array
  minItems: 1
  maxItems: 3
  uniqueItems: true
  items:
    type: string
    enum:
      - development
      - staging
      - production
  ui:widget: checkboxes
```

- `items` mô tả kiểu dữ liệu của từng phần tử.
- `minItems` và `maxItems` giới hạn số lựa chọn.
- `uniqueItems` không cho phép phần tử trùng.
- `ui:widget: checkboxes` hiển thị các lựa chọn thành checkbox.

Nếu thứ tự phần tử không có ý nghĩa, có thể tắt thao tác sắp xếp bằng `ui:options.orderable: false`. Nếu thứ tự có ý nghĩa, giữ khả năng sắp xếp.

### 3.6. Object lồng nhau

Dùng `object` khi một nhóm trường cùng mô tả một cấu hình:

```yaml
database:
  title: Cấu hình database
  type: object
  required:
    - engine
    - name
  properties:
    engine:
      title: Database engine
      type: string
      enum:
        - postgres
        - mysql
    name:
      title: Database name
      type: string
      minLength: 3
    createBackup:
      title: Tạo backup tự động
      type: boolean
      default: true
```

`required` ở bên trong `database` chỉ bắt buộc các trường con của object đó. Nó không thay thế `required` ở cấp form step.

### 3.7. Array chứa object

Nếu người dùng cần nhập nhiều cấu hình có cấu trúc, hãy dùng array với `items.type: object`:

```yaml
ports:
  title: Các cổng service
  type: array
  minItems: 1
  ui:options:
    addable: true
    orderable: true
    removable: true
  items:
    type: object
    required:
      - name
      - port
    properties:
      name:
        title: Tên cổng
        type: string
      port:
        title: Port
        type: integer
        minimum: 1
        maximum: 65535
      protocol:
        title: Protocol
        type: string
        enum:
          - TCP
          - UDP
        default: TCP
```

Cách này phù hợp với danh sách port, environment variable, endpoint hoặc cấu hình nhiều dependency. Hãy giới hạn số phần tử nếu có thể để form không trở nên quá dài.

## 4. Tách JSON Schema và UI Schema

Backstage dùng `react-jsonschema-form` (RJSF) để hiển thị form. Mỗi parameter step là JSON Schema có thể kết hợp với các thuộc tính giao diện `ui:*`. Backstage hợp nhất các thuộc tính này vào uiSchema khi render form.

Có thể phân biệt:

| Nhóm | Ví dụ | Tác động |
| --- | --- | --- |
| JSON Schema | `type`, `required`, `enum`, `pattern` | Xác định dữ liệu và validation |
| UI Schema | `ui:widget`, `ui:field`, `ui:options` | Điều khiển cách hiển thị và tương tác |
| Template expression | `${{ parameters.name }}` | Đưa giá trị form vào workflow |

Các UI option không thay thế validation. Ví dụ, hiển thị dropdown bằng `ui:widget` không có nghĩa backend sẽ tự hiểu hoặc xác minh mọi giá trị; `enum` vẫn là nơi khai báo tập giá trị được phép.

### 4.1. Một số UI option thường dùng

| Thuộc tính | Mục đích | Ví dụ |
| --- | --- | --- |
| `ui:autofocus` | Tự động focus trường | `true` |
| `ui:help` | Hiển thị gợi ý | `Nhập tên service` |
| `ui:placeholder` | Gợi ý trong input rỗng | `my-service` |
| `ui:widget` | Chọn widget | `textarea`, `radio`, `checkboxes` |
| `ui:options.rows` | Số dòng textarea | `5` |
| `ui:options.orderable` | Cho phép sắp xếp phần tử array | `false` |
| `ui:emptyValue` | Giá trị thay thế khi input rỗng | `''` |
| `ui:autocomplete` | Gợi ý autocomplete cho trình duyệt | `given-name` |

Ví dụ textarea:

```yaml
description:
  title: Mô tả service
  type: string
  ui:widget: textarea
  ui:options:
    rows: 5
  ui:placeholder: Mô tả ngắn về trách nhiệm của service
  ui:help: Nội dung này sẽ hiển thị trong Software Catalog
```

Giữ form dễ đọc bằng cách cung cấp mô tả ngắn, placeholder có ví dụ và chỉ dùng widget đặc biệt khi nó làm rõ dữ liệu cần nhập.

## 5. Dùng field extension có sẵn của Backstage

JSON Schema phù hợp với trường dữ liệu thông thường. Với dữ liệu liên kết tới Catalog hoặc SCM, nên dùng field extension dựng sẵn thay vì yêu cầu người dùng gõ một chuỗi tự do.

### 5.1. OwnerPicker

`OwnerPicker` giúp người dùng chọn User hoặc Group trong Catalog:

```yaml
owner:
  title: Nhóm sở hữu
  type: string
  description: Nhóm chịu trách nhiệm vận hành service
  ui:field: OwnerPicker
  ui:options:
    allowArbitraryValues: false
    catalogFilter:
      - kind: Group
    defaultNamespace: default
```

`catalogFilter` giới hạn danh sách entity có thể chọn. Với ví dụ trên, form chỉ hiển thị Group trong namespace `default`; `allowArbitraryValues: false` yêu cầu người dùng chọn một kết quả hợp lệ thay vì nhập chuỗi tùy ý. Có thể mở rộng filter theo `spec.type` hoặc annotation nếu mô hình tổ chức yêu cầu.

Giá trị trả về là entity reference của owner. Điều này giúp `spec.owner` của Component được tạo đúng định dạng và liên kết tới Catalog entity.

### 5.2. RepoUrlPicker

`RepoUrlPicker` giúp chọn host, owner/project và tên repository:

```yaml
repoUrl:
  title: Repository location
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
    allowedOrganizations:
      - platform-engineering
```

- `allowedHosts` giới hạn SCM host được chọn; host phải có integration tương ứng trong `app-config.yaml`.
- `allowedOrganizations` giới hạn organization trên SCM; `allowedProjects` giới hạn project ở các hệ thống có khái niệm project.
- `allowedOwners` giới hạn owner như user hoặc group trên SCM.
- `allowedRepos` có thể giới hạn tên repository trong một danh sách cố định; không dùng tùy chọn này nếu người dùng cần tự đặt tên repository mới.

Đối với GitHub Enterprise hoặc GitLab, hãy cấu hình đúng host và integration của tổ chức. Không cho phép host tùy ý nếu template chỉ được phép publish tới SCM đã phê duyệt.

### 5.3. Secret field

Khi form cần nhận một secret do người dùng cung cấp, dùng field extension `Secret`:

```yaml
parameters:
  - title: Thông tin xác thực
    type: object
    required:
      - registryToken
    properties:
      registryToken:
        title: Registry token
        type: string
        ui:field: Secret
```

Giá trị này được tham chiếu bằng `${{ secrets.registryToken }}` trong action, không phải `${{ parameters.registryToken }}`. Backstage che giá trị ở bước Review và không cung cấp secret đó như parameter thông thường qua REST endpoint.

Chỉ thu thập secret khi workflow thực sự cần. Không đặt token hoặc password vào trường string thông thường, không khai báo secret trong `default`, placeholder, mô tả hoặc log. Nếu có thể, ưu tiên credential do backend/secret manager quản lý thay vì yêu cầu developer dán token cá nhân.

### 5.4. Custom field extension

Nếu field dựng sẵn không đáp ứng nhu cầu, có thể tạo custom field extension bằng React component, validation function và đăng ký nó vào Scaffolder frontend.

Ví dụ use case:

- Chọn một service từ hệ thống nội bộ không có Catalog provider.
- Kiểm tra mã dự án theo API nội bộ.
- Chọn cluster theo quyền của người dùng.
- Validate entity reference và xác nhận entity tồn tại trong Catalog.

Trong template, custom field được gọi bằng `ui:field` và cấu hình bổ sung bằng `ui:options`. Field extension cần khai báo schema/validation phù hợp và được đăng ký trong frontend app. API tạo extension khác nhau giữa frontend system cũ và mới; tài liệu hiện hành sử dụng `FormFieldBlueprint` trong `@backstage/plugin-scaffolder-react/alpha` cho new frontend system. [Writing Custom Field Extensions](https://backstage.io/docs/features/software-templates/writing-custom-field-extensions/).

## 6. Chia biểu mẫu thành nhiều bước và điều kiện

Một template tạo service thường có nhiều nhóm thông tin. Chia thành wizard giúp người dùng tập trung vào một nhóm trường ở mỗi bước.

Ví dụ:

1. Thông tin Component.
2. Repository và vị trí publish.
3. Cấu hình triển khai.
4. Thông tin bổ sung.

Mỗi bước là một JSON Schema riêng trong mảng `spec.parameters`.

### 6.1. Điều kiện hiển thị bước với when

Có thể dùng `when` để chỉ hiển thị một bước nếu câu trả lời ở bước trước thỏa điều kiện:

```yaml
parameters:
  - title: Tùy chọn triển khai
    type: object
    properties:
      enableDeployment:
        title: Tạo cấu hình triển khai?
        type: boolean
        default: false
      cloudProvider:
        title: Cloud provider
        type: string
        enum:
          - aws
          - gcp

  - title: Cấu hình AWS
    when: ${{ parameters.enableDeployment and parameters.cloudProvider === 'aws' }}
    type: object
    required:
      - awsRegion
    properties:
      awsRegion:
        title: AWS region
        type: string
        enum:
          - ap-southeast-1
          - ap-southeast-2

  - title: Cấu hình GCP
    when: ${{ parameters.enableDeployment and parameters.cloudProvider === 'gcp' }}
    type: object
    required:
      - gcpProjectId
    properties:
      gcpProjectId:
        title: GCP project ID
        type: string
        minLength: 3
```

Trong ví dụ:

- Người dùng tắt deployment thì không cần nhập thông tin cloud.
- Chọn AWS thì chỉ hiển thị bước AWS.
- Chọn GCP thì chỉ hiển thị bước GCP.

`when` được đánh giá ở frontend wizard và trong backend validation. Điều kiện có thể so sánh giá trị, kiểm tra truthiness, phủ định hoặc kết hợp biểu thức được hỗ trợ. Trường được dùng trong `when` nên được xác thực ở bước trước không có điều kiện; tránh để người dùng bỏ qua một bước quan trọng bằng cách làm cho trường điều kiện không hợp lệ hoặc không được validate.

Khi một bước bị ẩn, dữ liệu đã nhập trước đó được giữ trong wizard nhưng không được đưa vào parameters cuối cùng. Nếu người dùng thay đổi câu trả lời khiến bước hiện lại, dữ liệu cũ có thể được khôi phục.

### 6.2. Phân biệt when và if

Hai thuộc tính có vai trò khác nhau:

| Thuộc tính | Nơi khai báo | Tác động |
| --- | --- | --- |
| `when` | Một phần tử trong `spec.parameters` | Hiển thị/ẩn form step |
| `if` | Một action trong `spec.steps` | Quyết định action có chạy hay không |

Ví dụ:

```yaml
steps:
  - id: deploy
    name: Deploy service
    if: ${{ parameters.enableDeployment }}
    action: company:deploy-service
    input:
      componentName: ${{ parameters.componentName }}
```

Ẩn một form step không tự động bỏ qua action. Nếu action chỉ được chạy khi người dùng bật deployment, cần có điều kiện `if` tương ứng trong `spec.steps`.

## 7. Kết nối parameters với các action

Sau khi người dùng hoàn thành form và xác nhận ở Review, các giá trị thường được truy cập bằng template expression:

```text
${{ parameters.componentName }}
${{ parameters.owner }}
${{ parameters.repoUrl }}
```

Ví dụ dùng parameters để tạo file từ skeleton:

```yaml
steps:
  - id: fetchBase
    name: Generate service files
    action: fetch:template
    input:
      url: ./skeleton
      values:
        componentName: ${{ parameters.componentName }}
        description: ${{ parameters.description }}
        owner: ${{ parameters.owner }}
        serviceType: ${{ parameters.serviceType }}
        lifecycle: ${{ parameters.lifecycle }}
```

Các file trong skeleton có thể dùng những giá trị này để sinh `catalog-info.yaml`, README, cấu hình CI và các file manifest khác.

Ví dụ metadata Component được tạo ra trong skeleton:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.componentName }}
  description: ${{ values.description }}
spec:
  type: ${{ values.serviceType }}
  lifecycle: ${{ values.lifecycle }}
  owner: ${{ values.owner }}
```

Trong skeleton của `fetch:template`, các biến được truyền qua `values` có thể được tham chiếu bằng `${{ values.* }}`. Cần phân biệt ngữ cảnh `parameters` trong template workflow và `values` trong file skeleton.

## 8. Ví dụ hoàn chỉnh: form tạo service cho DEVOPS_BACKSTAGE

Mẫu dưới đây minh họa một template tạo service. Nó thu thập metadata, owner, loại service, repository và tùy chọn triển khai; sau đó truyền dữ liệu vào các action.

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-platform-service
  title: Tạo Platform Service
  description: Tạo repository và metadata cho service mới
  tags:
    - recommended
    - platform
spec:
  owner: group:default/platform-engineering
  type: service

  parameters:
    - title: Thông tin service
      description: Khai báo thông tin hiển thị trong Software Catalog
      type: object
      required:
        - componentName
        - owner
        - serviceType
      properties:
        componentName:
          title: Tên service
          type: string
          minLength: 3
          maxLength: 40
          pattern: '^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$'
          ui:autofocus: true
          ui:help: Dùng chữ thường, số và dấu gạch ngang
        description:
          title: Mô tả
          type: string
          minLength: 10
          maxLength: 200
          ui:widget: textarea
          ui:options:
            rows: 3
        owner:
          title: Nhóm sở hữu
          type: string
          ui:field: OwnerPicker
          ui:options:
            allowArbitraryValues: false
            catalogFilter:
              - kind: Group
            defaultNamespace: default
        serviceType:
          title: Loại service
          type: string
          enum:
            - service
            - website
            - library
          enumNames:
            - Backend service
            - Website
            - Shared library
          default: service
        lifecycle:
          title: Lifecycle
          type: string
          enum:
            - experimental
            - production
          default: experimental

    - title: Repository
      description: Chọn nơi lưu source code
      type: object
      required:
        - repoUrl
      properties:
        repoUrl:
          title: Repository location
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
            allowedOrganizations:
              - platform-engineering

    - title: Tùy chọn triển khai
      type: object
      properties:
        enableDeployment:
          title: Tạo cấu hình triển khai?
          type: boolean
          default: false
        cloudProvider:
          title: Cloud provider
          type: string
          enum:
            - aws
            - gcp
          default: aws

    - title: AWS configuration
      when: ${{ parameters.enableDeployment and parameters.cloudProvider === 'aws' }}
      type: object
      required:
        - awsRegion
      properties:
        awsRegion:
          title: AWS region
          type: string
          enum:
            - ap-southeast-1
            - ap-southeast-2

    - title: GCP configuration
      when: ${{ parameters.enableDeployment and parameters.cloudProvider === 'gcp' }}
      type: object
      required:
        - gcpProjectId
      properties:
        gcpProjectId:
          title: GCP project ID
          type: string
          minLength: 3

  steps:
    - id: fetchBase
      name: Generate service files
      action: fetch:template
      input:
        url: ./skeleton
        values:
          componentName: ${{ parameters.componentName }}
          description: ${{ parameters.description }}
          owner: ${{ parameters.owner }}
          serviceType: ${{ parameters.serviceType }}
          lifecycle: ${{ parameters.lifecycle }}
          enableDeployment: ${{ parameters.enableDeployment }}

    - id: publish
      name: Publish repository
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
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Open in Catalog
        entityRef: ${{ steps.register.output.entityRef }}
```

Đây là ví dụ cấu trúc để học thiết kế form; action và input thực tế cần khớp các action đã cài trong backend. Repository host phải được cấu hình trong SCM integration, và template phải có quyền thực hiện publish/register theo permission policy của tổ chức.

## 9. Quản lý secret trong parameters

Một số template cần token để publish package, truy cập registry hoặc gọi dịch vụ nội bộ. Nếu người dùng phải cung cấp secret, hãy dùng field extension `Secret`:

```yaml
parameters:
  - title: Registry credentials
    type: object
    required:
      - registryToken
    properties:
      registryToken:
        title: Registry token
        type: string
        ui:field: Secret

steps:
  - id: publishPackage
    name: Publish package
    action: company:publish-package
    input:
      token: ${{ secrets.registryToken }}
```

Có ba điểm cần nhớ:

1. Secret field được che ở bước Review và không được truy cập như một parameter thông thường.
2. Action cần đọc secret qua namespace `secrets`, ví dụ `${{ secrets.registryToken }}`.
3. Không ghi secret ra log, output, generated file hoặc Catalog metadata.

Nếu template được gọi qua API/CI thay vì UI, có thể khai báo `spec.secrets.schema` để xác định secret bắt buộc và kiểm tra payload khi tạo task. Secret vẫn chỉ được dùng ở backend action. Không dùng `ui:field: Secret` như một cách thay thế secret manager cho credential dùng chung hoặc dài hạn.

## 10. Validation và chất lượng dữ liệu

JSON Schema giúp phát hiện dữ liệu không phù hợp ngay trong form. Hãy chọn validation dựa trên quy tắc nghiệp vụ:

| Quy tắc | JSON Schema | Ví dụ |
| --- | --- | --- |
| Bắt buộc | `required` | componentName không được bỏ trống |
| Độ dài | `minLength`, `maxLength` | Tên service từ 3 đến 40 ký tự |
| Mẫu chuỗi | `pattern` | Tên service theo kebab-case |
| Danh sách giá trị | `enum` | Chỉ chọn service/website/library |
| Giới hạn số | `minimum`, `maximum` | Replica từ 1 đến 10 |
| Số phần tử | `minItems`, `maxItems` | Ít nhất một environment |
| Không trùng phần tử | `uniqueItems` | Không chọn trùng môi trường |

Có thể định nghĩa thông báo validation tùy chỉnh bằng `errorMessage` theo hỗ trợ của AJV/ajv-errors trong phiên bản Scaffolder đang dùng.

### 10.1. Validation của form không thay thế kiểm tra ở backend

Biểu mẫu cải thiện trải nghiệm nhập liệu, nhưng dữ liệu đầu vào vẫn cần được xem là không đáng tin cậy. Người dùng hoặc client có thể gọi API tạo task trực tiếp mà không thao tác qua UI.

Vì vậy:

- Backend action cần kiểm tra các giá trị quan trọng trước khi tạo tài nguyên.
- Permission framework cần xác minh người dùng có quyền tạo repository hoặc deploy.
- Không coi `OwnerPicker` là cơ chế cấp quyền; nó chỉ giúp chọn entity.
- Không coi `allowedHosts` trong picker là ranh giới bảo mật duy nhất; backend action vẫn phải kiểm tra host và quyền.
- Không để input do người dùng kiểm soát trở thành shell command, URL fetch hoặc đường dẫn file không được kiểm tra.

### 10.2. Khi nào cần custom validation?

Dùng JSON Schema cho quy tắc tĩnh, ví dụ độ dài hoặc regex. Dùng custom field validation khi cần kiểm tra dữ liệu bằng API, ví dụ:

- Entity reference có tồn tại trong Catalog không?
- Repository name đã được sử dụng chưa?
- Cluster được chọn có đang hoạt động không?
- Mã service có nằm trong danh mục được phê duyệt không?

Custom field extension có thể cung cấp validation đồng bộ hoặc bất đồng bộ. Hãy xử lý timeout, lỗi API và thông báo rõ ràng; không biến lỗi kết nối tạm thời thành kết quả hợp lệ.

## 11. Kiểm thử biểu mẫu parameters

Trước khi đưa template vào Catalog, hãy kiểm tra bằng Template Editor và dry-run nếu môi trường hỗ trợ. Backstage cung cấp các trang `/create/edit` để thử chỉnh sửa form và Custom Field Explorer để kiểm tra custom field extension.

Checklist kiểm thử:

- [ ] Mỗi step có title và description rõ ràng.
- [ ] Key parameters có tên ổn định và nhất quán.
- [ ] Trường bắt buộc được khai báo trong đúng object.
- [ ] Default value có kiểu dữ liệu phù hợp.
- [ ] Regex và giới hạn min/max chấp nhận dữ liệu hợp lệ, từ chối dữ liệu sai.
- [ ] Enum hiển thị nhãn dễ hiểu nhưng lưu đúng giá trị chuẩn.
- [ ] OwnerPicker chỉ hiển thị loại entity phù hợp.
- [ ] RepoUrlPicker chỉ cho phép host/owner được tổ chức phê duyệt.
- [ ] Conditional step xuất hiện đúng với từng lựa chọn và ẩn đúng khi không cần.
- [ ] Trường secret được che và action tham chiếu bằng `secrets.*`.
- [ ] Action nhận đúng kiểu dữ liệu, đặc biệt là boolean, number và array.
- [ ] Backend từ chối request thiếu dữ liệu bắt buộc hoặc không có quyền.
- [ ] Output trả về link repository và entity Catalog chính xác.

Nên thử ít nhất ba nhóm dữ liệu:

1. **Happy path:** mọi trường hợp hợp lệ, tạo được repository và đăng ký Catalog.
2. **Invalid input:** thiếu required, sai regex, sai enum, số ngoài giới hạn hoặc owner không hợp lệ.
3. **Conditional path:** bật/tắt deployment, chọn từng cloud provider và xác nhận chỉ trường liên quan được gửi tới action.

## 12. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `required` ở sai cấp object | Trường vẫn có thể bị bỏ trống | Đặt required trong schema của object chứa property |
| Không khai báo `type` cho property | Widget/validation không như mong đợi | Khai báo kiểu JSON Schema rõ ràng |
| Dùng label làm key parameter | Template expression khó bảo trì | Dùng key camelCase ổn định |
| Dùng `enumNames` nhưng số phần tử không khớp `enum` | Nhãn hiển thị không tương ứng giá trị | Giữ hai danh sách cùng thứ tự và độ dài |
| Dùng `ui:widget` thay cho validation | UI đẹp nhưng dữ liệu sai vẫn có thể lọt qua | Khai báo JSON Schema constraints |
| Dùng string cho boolean | Action nhận chuỗi thay vì boolean | Dùng `type: boolean` |
| Chọn owner bằng text tự do | Entity reference sai hoặc không tồn tại | Dùng OwnerPicker và kiểm tra backend |
| Cho phép mọi SCM host | Có thể publish tới host ngoài chính sách | Giới hạn `allowedHosts` và kiểm tra ở backend |
| Dùng Secret như string thường | Secret có thể lộ ở Review/API/log | Dùng `ui:field: Secret`, `secrets.*` và bảo vệ backend |
| Dùng `when` để thay cho action `if` | Bước action vẫn có thể chạy | Đặt `if` ở `spec.steps` khi cần bỏ qua action |
| Dựa hoàn toàn vào validation frontend | API client có thể gửi dữ liệu không hợp lệ | Kiểm tra lại ở backend action và permission policy |

## 13. Bài thực hành: thiết kế form tạo service chuẩn nền tảng

**Bối cảnh:** Nhóm Platform Engineering muốn tạo một Software Template để developer tự khởi tạo service. Form cần thu thập tên, mô tả, owner, loại service, repository và tùy chọn triển khai AWS hoặc GCP.

**Nhiệm vụ:**

1. Tạo Template `create-platform-service` với API version phù hợp.
2. Thiết kế bước đầu vào gồm `componentName`, `description`, `owner`, `serviceType` và `lifecycle`.
3. Dùng JSON Schema để bắt buộc tên và owner, giới hạn tên theo kebab-case và mô tả có độ dài hợp lý.
4. Dùng OwnerPicker để chỉ chọn Group trong namespace phù hợp.
5. Dùng RepoUrlPicker giới hạn Git host và organization được phép.
6. Tạo bước chọn `enableDeployment` và `cloudProvider`.
7. Dùng `when` để chỉ hiển thị AWS region hoặc GCP project ID theo lựa chọn.
8. Truyền dữ liệu từ `parameters.*` vào `fetch:template`, `publish:github` và `catalog:register`.
9. Thêm một trường Secret cho registry token và sử dụng `secrets.*` trong action thử nghiệm.
10. Kiểm thử trường hợp thiếu owner, tên không hợp lệ, repository host không được phép và nhánh deployment bị ẩn.
11. Kiểm tra entity sau khi đăng ký có đúng `metadata.name`, `spec.owner`, `spec.type` và `spec.lifecycle`.

Mẫu ghi chép:

```markdown
# Software Template parameters design

- Template name: ...
- Template owner: ...
- Form steps: ...

| Parameter | JSON type | Required | Validation | UI field/widget |
| --- | --- | --- | --- | --- |
| componentName | string | yes | pattern / minLength / maxLength | text |
| description | string | no | minLength / maxLength | textarea |
| owner | string | yes | Catalog entity reference | OwnerPicker |
| serviceType | string | yes | enum | select |
| repoUrl | string | yes | SCM host/owner restrictions | RepoUrlPicker |
| enableDeployment | boolean | no | default false | checkbox |

Conditional steps:
- AWS condition: ...
- GCP condition: ...

Action mapping:
- parameters.componentName -> ...
- parameters.owner -> ...
- parameters.repoUrl -> ...
- secrets.registryToken -> ...

Validation results:
- Valid input: ...
- Invalid input: ...
- Permission check: ...
- Catalog entity result: ...
```

### Tiêu chí tự đánh giá

- Phân biệt được JSON Schema với UI Schema.
- Khai báo đúng type, properties và required.
- Chọn đúng kiểu dữ liệu cho string, number, boolean, array và object.
- Dùng validation phù hợp với quy ước metadata.
- Dùng đúng field extension cho Owner, repository và secret.
- Điều kiện when chỉ điều khiển hiển thị form; if điều khiển action.
- Tham chiếu đúng parameters và secrets trong workflow.
- Có kiểm tra quyền và validation ở backend.

## 14. Kết nối với các năng lực DEVOPS_BACKSTAGE

Một form parameters được thiết kế tốt là đầu vào cho toàn bộ golden path của portal:

- **Software Catalog:** thu thập `metadata.name`, `spec.type`, `spec.owner`, `spec.lifecycle` và thông tin liên kết.
- **Metadata sở hữu:** OwnerPicker giúp chọn Group/User reference chuẩn, giảm sai lệch ownership.
- **Repository và CI/CD:** RepoUrlPicker giúp giới hạn nơi tạo repository; parameters có thể điều khiển pipeline scaffold.
- **TechDocs:** form có thể thu thập lựa chọn tài liệu hoặc tạo sẵn cấu trúc docs trong skeleton.
- **Plugin DevOps:** các lựa chọn môi trường, cluster và cloud provider có thể được truyền vào action hoặc plugin tương ứng.
- **Bảo mật:** Secret field, permission policy và backend validation bảo vệ dữ liệu xác thực và hành động tạo tài nguyên.

Hãy thiết kế form theo nguyên tắc chỉ hỏi những dữ liệu mà developer thực sự biết và cần quyết định. Các giá trị có thể suy ra an toàn từ Catalog, template metadata hoặc cấu hình nền tảng nên được điền tự động. Khi form ngắn gọn, có validation rõ ràng và dùng đúng field picker, developer có thể tạo service theo chuẩn tổ chức mà không phải hiểu toàn bộ chi tiết của pipeline bên dưới.

## Tài liệu tham khảo

Tài liệu chính thức của Backstage:

- [Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/): cấu trúc template, `spec.parameters`, form steps, uiSchema và cách tham chiếu parameters.
- [Input Examples](https://backstage.io/docs/features/software-templates/input-examples/): ví dụ string, array, enum, boolean, object và UI widgets.
- [ui:options Examples](https://backstage.io/docs/features/software-templates/ui-options-examples/): các tùy chọn của field extension dựng sẵn.
- [Writing Custom Field Extensions](https://backstage.io/docs/features/software-templates/writing-custom-field-extensions/): xây dựng React field extension và validation tùy chỉnh.
- [Adding your own Templates](https://backstage.io/docs/features/software-templates/adding-templates/): lưu template và đăng ký template vào Catalog.
- [Authorizing Scaffolder tasks, parameters, steps, and actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/): phân quyền task, parameters, step và action.
