# Sử dụng biểu thức template và bộ lọc theo cú pháp Scaffolder

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** để tạo trải nghiệm tự phục vụ cho lập trình viên. Software Templates cho phép người dùng nhập thông tin qua form, sau đó Scaffolder chạy các action để lấy skeleton, thay thế biến, tạo repository, khởi tạo tài nguyên và đăng ký Component vào Catalog.

Để nối dữ liệu giữa form, các bước action và file được sinh ra, Scaffolder cung cấp cú pháp biểu thức template cùng bộ lọc. Biểu thức giúp đọc giá trị, kết hợp đầu ra của các step và quyết định khi nào một step được chạy. Bộ lọc giúp chuyển đổi dữ liệu, chẳng hạn phân tích repository URL hoặc entity reference.

Bài học tập trung vào:

- Cú pháp `${{ ... }}` và các context dữ liệu trong template.
- Cách truyền `parameters` vào action và file skeleton.
- Truy cập đầu ra của step trước, dùng `if` và `each`.
- Phân biệt điều kiện hiển thị form với điều kiện thực thi action.
- Sử dụng các filter có sẵn: `parseRepoUrl`, `parseEntityRef`, `pick` và `projectSlug`.
- Đăng ký custom filter và global function trong Scaffolder backend.
- Bảo toàn kiểu dữ liệu, xử lý secret và kiểm thử biểu thức.

## 2. Scaffolder template vận hành như thế nào?

Một template thường có ba phần chính:

1. **`spec.parameters`:** định nghĩa form và dữ liệu đầu vào của người dùng.
2. **`spec.steps`:** danh sách action chạy theo thứ tự; mỗi action nhận input được tạo từ parameters, output của step trước hoặc các context khác.
3. **`spec.output`:** liên kết và nội dung hiển thị sau khi task hoàn tất.

~~~mermaid
flowchart TD
  Form["spec.parameters<br/>Form inputs"]
  Context["Template context<br/>parameters / secrets / values"]
  Steps["spec.steps<br/>Action sequence"]
  Fetch["fetch:template<br/>Render skeleton files"]
  Publish["publish action<br/>Create repository"]
  Register["catalog:register<br/>Register entity"]
  Output["spec.output<br/>Links and summary"]
  Form --> Context --> Steps
  Steps --> Fetch --> Publish --> Register --> Output
~~~

Biểu thức template là lớp kết nối dữ liệu giữa các phần này. Ví dụ, người dùng nhập tên dịch vụ trong form; Scaffolder dùng `${{ parameters.name }}` để truyền tên vào `fetch:template`; action render file `catalog-info.yaml` bằng `${{ values.name }}`; sau khi publish, step tiếp theo đọc URL repository từ `${{ steps.publish.output.remoteUrl }}`.

## 3. Nền tảng cú pháp: Nunjitsu và biểu thức Scaffolder

Scaffolder dùng **Nunjitsu**, một template engine an toàn hỗ trợ một tập con có chọn lọc của cú pháp Nunjucks. Có thể tham khảo tài liệu Nunjucks để hiểu cách biểu đạt, nhưng không nên mặc định mọi tính năng của Nunjucks đều dùng được trong Backstage.

Hai dạng cú pháp thường gặp:

| Cú pháp | Mục đích | Ví dụ |
| --- | --- | --- |
| `${{ expression }}` | Đánh giá biểu thức và chèn kết quả vào cấu hình/action input | `${{ parameters.name }}` |
| `{% ... %}` | Điều khiển việc render nội dung file template | `{% if values.enableDatabase %} ... {% endif %}` |

### 3.1. Biểu thức `${{ ... }}`

Biểu thức thường được dùng trong YAML của template:

~~~yaml
steps:
  - id: fetchBase
    name: Fetch service skeleton
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
        owner: ${{ parameters.owner }}
~~~

Trong ví dụ:

- `parameters.name` đọc giá trị người dùng nhập ở form.
- `parameters.owner` đọc entity reference của nhóm sở hữu.
- Kết quả được đưa vào object `values` của action `fetch:template`.

Biểu thức có thể truy cập thuộc tính lồng nhau:

~~~yaml
input:
  serviceName: ${{ parameters.service.name }}
  teamName: ${{ parameters.team.name }}
~~~

Chỉ dùng đường dẫn thực sự tồn tại trong context. Nếu tham chiếu tới field không được khai báo hoặc không có giá trị, biểu thức có thể trả về undefined hoặc gây lỗi ở bước xử lý tiếp theo.

### 3.2. Biểu thức trong file skeleton

Action `fetch:template` render các file trong thư mục skeleton. Các giá trị được truyền qua `input.values` có thể dùng dưới context `values`:

~~~yaml
# skeleton/catalog-info.yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  title: ${{ values.title }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
~~~

Nếu template không truyền `title` vào `values`, file render có thể thiếu giá trị hoặc nhận dữ liệu không như mong muốn. Hãy kiểm tra đồng bộ tên biến giữa `input.values` và file skeleton.

### 3.3. Các context dữ liệu phổ biến

| Context | Dữ liệu chứa | Ví dụ |
| --- | --- | --- |
| `parameters` | Giá trị người dùng nhập từ các form step | `parameters.name` |
| `secrets` | Giá trị được đánh dấu là secret | `secrets.registryToken` |
| `steps` | Output của các step đã chạy | `steps.publish.output.remoteUrl` |
| `each` | Giá trị của vòng lặp trong step có `each` | `each.value` |
| `values` | Giá trị được truyền vào action render file template | `values.name` trong skeleton |

`values` là context của file được render bởi action phù hợp, không phải context thay thế cho `parameters` trong mọi phần của template. Tương tự, `steps` chỉ có dữ liệu sau khi step tương ứng thực thi và tạo output.

## 4. Truyền dữ liệu từ form vào action

`spec.parameters` dùng JSON Schema để định nghĩa dữ liệu và giao diện form. Ví dụ:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service
  title: Create a service
  description: Tạo service mới theo chuẩn Platform Engineering
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Service details
      required:
        - name
        - owner
      properties:
        name:
          title: Service name
          type: string
          pattern: '^[a-z][a-z0-9-]*$'
          description: Tên service dạng chữ thường và dấu gạch nối
        owner:
          title: Owner
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group
        enableDatabase:
          title: Include a database
          type: boolean
          default: false
    - title: Repository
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
            allowedOwners:
              - acme-services
  steps:
    - id: fetchBase
      name: Fetch skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          owner: ${{ parameters.owner }}
          enableDatabase: ${{ parameters.enableDatabase }}
~~~

Form có hai bước nhập liệu. Scaffolder gộp các giá trị thành context `parameters` để dùng trong các action.

### Lưu ý về tên và kiểu dữ liệu

- Tên field trong `parameters` phân biệt với nhãn hiển thị `title`.
- Field dạng boolean phải được truyền dưới dạng boolean nếu action cần boolean.
- Field dạng array/object nên giữ nguyên kiểu khi truyền vào action.
- Dùng `required`, `pattern`, `enum`, `minLength` hoặc validation phù hợp để giới hạn dữ liệu đầu vào.
- `ui:field` và `ui:options` tùy biến giao diện picker; chúng không thay thế validation hoặc kiểm tra quyền ở backend.

## 5. Biểu thức điều kiện và điều khiển luồng

Scaffolder có hai khái niệm điều kiện cần phân biệt:

- `when` trong `spec.parameters` quyết định một bước form có hiển thị cho người dùng hay không.
- `if` trong `spec.steps` quyết định action có được thực thi hay không.

### 5.1. Điều kiện `when` cho form

Ví dụ người dùng chọn nền tảng triển khai, sau đó form hiển thị cấu hình tương ứng:

~~~yaml
parameters:
  - title: Choose deployment target
    required:
      - deploymentTarget
    properties:
      deploymentTarget:
        type: string
        enum:
          - kubernetes
          - serverless
  - title: Kubernetes settings
    when: ${{ parameters.deploymentTarget === 'kubernetes' }}
    required:
      - namespace
    properties:
      namespace:
        type: string
        default: development
  - title: Serverless settings
    when: ${{ parameters.deploymentTarget === 'serverless' }}
    required:
      - region
    properties:
      region:
        type: string
        enum:
          - ap-southeast-1
          - ap-southeast-2
~~~

Chỉ form step phù hợp với lựa chọn trước đó được hiển thị. Giá trị của bước ẩn được loại khỏi dữ liệu gửi tới các action, dù giá trị đã nhập trước đó có thể được giữ lại nếu người dùng quay lại thay đổi lựa chọn.

Các dạng điều kiện được tài liệu Scaffolder hỗ trợ gồm:

- So sánh bằng/khác: `parameters.field === 'value'`, `parameters.field !== 'value'`.
- Kiểm tra truthy: `${{ parameters.enabled }}`.
- Kết hợp điều kiện: `${{ parameters.enabled and parameters.count > 1 }}`.
- Kiểm tra thành viên sau filter: `${{ parameters.provider | lower in ["aws", "gcp"] }}`.
- Dùng boolean trực tiếp: `when: true` hoặc `when: false`.

Không dùng custom templating filter hoặc custom global trong `when` của parameter step; các extension này không có sẵn trong context điều kiện form. Những field được tham chiếu trong `when` cần được kiểm tra ở một bước form không điều kiện trước đó, tránh việc người dùng ẩn bước chứa dữ liệu không hợp lệ.

### 5.2. Điều kiện `if` cho step

`if` trong `spec.steps` bỏ qua action khi biểu thức đánh giá là false:

~~~yaml
steps:
  - id: fetchDatabase
    name: Fetch database files
    if: ${{ parameters.enableDatabase }}
    action: fetch:template
    input:
      url: ./skeleton/database
      targetPath: ./database
      values:
        serviceName: ${{ parameters.name }}
~~~

Action chỉ chạy khi người dùng bật `enableDatabase`. Điều kiện `if` cũng có thể so sánh giá trị:

~~~yaml
- id: deployProduction
  name: Prepare production deployment
  if: ${{ parameters.environment === 'production' }}
  action: debug:log
  input:
    message: Preparing production for ${{ parameters.name }}
~~~

Điều kiện step không phải cơ chế phân quyền. Nếu một action có thể tạo repository, deploy hoặc thay đổi hạ tầng, backend vẫn phải kiểm tra permission và xác thực input.

### 5.3. `each` để chạy lặp một action

`each` chạy cùng một step nhiều lần theo array hoặc object:

~~~yaml
parameters:
  - title: Target environments
    required:
      - environments
    properties:
      environments:
        type: array
        uniqueItems: true
        items:
          type: string
          enum:
            - development
            - staging
            - production
steps:
  - id: prepareEnvironment
    name: Prepare environment
    action: debug:log
    each: ${{ parameters.environments }}
    input:
      message: Preparing ${{ each.value }} for ${{ parameters.name }}
~~~

Trong mỗi lần lặp, `each.value` là phần tử hiện tại. Nếu mỗi phần tử là object, có thể truy cập thuộc tính:

~~~yaml
each:
  - name: development
    replicas: 1
  - name: production
    replicas: 3
input:
  environment: ${{ each.value.name }}
  replicas: ${{ each.value.replicas }}
~~~

Khi step được lặp, output của step được trả về dưới dạng array chứa output của từng lần thực thi. Hãy bảo đảm input `each` thực sự là array/object và schema của parameters giới hạn được phần tử hợp lệ.

### 5.4. `always()` và `failure()`

Thông thường, khi một step thất bại, các step sau sẽ bị bỏ qua. Hai hàm trạng thái cho phép chạy một số bước xử lý sau lỗi:

| Hàm | Ý nghĩa |
| --- | --- |
| `always()` | Chạy step bất kể step trước thành công hay thất bại |
| `failure()` | Chạy step khi có step trước đó thất bại |

Ví dụ ghi audit event sau khi task kết thúc:

~~~yaml
steps:
  - id: createRepository
    name: Create repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
  - id: auditResult
    name: Record task result
    action: debug:log
    if: ${{ always() }}
    input:
      message: Task finished for ${{ parameters.name }}
~~~

Sau khi có lỗi, Scaffolder chỉ cố gắng chạy những step tiếp theo có `if` gọi status check function như `always()` hoặc `failure()`. Nếu dùng cleanup action để xóa tài nguyên đã tạo dở, cần xác định chính xác tài nguyên thuộc task hiện tại và chỉ xóa khi quy trình có thể đảo ngược an toàn.

## 6. Truy cập output của step trước

Mỗi action có thể trả output theo schema riêng. Step sau có thể đọc output thông qua context `steps`:

~~~yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: Service ${{ parameters.name }}
  - id: register
    name: Register in Catalog
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
~~~

Trong ví dụ:

- `publish` là step tạo repository.
- `steps.publish.output.repoContentsUrl` là output được action publish trả về.
- Step `register` dùng URL đó để đăng ký entity vào Catalog.

Đầu ra có thể là URL, entity reference, branch, commit hoặc dữ liệu khác. Luôn kiểm tra input/output schema của action đang dùng; không tự đoán tên property.

### Tên step và action có dấu gạch nối

Biểu thức có thể hiểu dấu gạch nối trong đường dẫn kiểu dấu chấm như phép trừ. Vì vậy nên đặt step ID và custom action ID theo camelCase:

~~~yaml
- id: publishRepository
  action: publish:github
~~~

Nếu step ID có dấu gạch nối, dùng bracket notation:

~~~yaml
remoteUrl: ${{ steps['publish-repository'].output.remoteUrl }}
~~~

Ưu tiên ID ổn định, dễ đọc và không chứa ký tự khiến biểu thức khó phân tích.

## 7. Bộ lọc (filters) trong Scaffolder

Filter nhận một giá trị đầu vào và trả về giá trị đã biến đổi. Cú pháp dùng ký tự pipe:

~~~yaml
message: ${{ parameters.owner | parseEntityRef | pick('name') }}
~~~

Có thể nối nhiều filter; kết quả của filter trước trở thành đầu vào của filter tiếp theo.

### 7.1. `parseRepoUrl`

`parseRepoUrl` phân tích repository URL thành các phần như host, owner, repo và thông tin tương ứng của SCM provider.

Ví dụ:

~~~yaml
steps:
  - id: inspectRepository
    name: Inspect repository selection
    action: debug:log
    input:
      message: ${{ parameters.repoUrl | parseRepoUrl }}
~~~

Với giá trị đầu vào dạng `github.com?repo=orders-api&owner=acme-services`, filter trả về object RepoSpec để các bước khác có thể sử dụng. Cấu trúc chi tiết phụ thuộc SCM integration và provider.

Có thể lấy một thuộc tính của kết quả bằng `pick`:

~~~yaml
input:
  repositoryOwner: ${{ parameters.repoUrl | parseRepoUrl | pick('owner') }}
  repositoryName: ${{ parameters.repoUrl | parseRepoUrl | pick('repo') }}
~~~

Filter này phù hợp khi cần truyền owner/repository riêng vào action hoặc tạo giá trị cho skeleton. URL đầu vào nên đến từ RepoUrlPicker hoặc được validate theo host/owner allowlist.

### 7.2. `parseEntityRef`

`parseEntityRef` phân tích entity reference thành các phần `kind`, `namespace` và `name`.

~~~yaml
steps:
  - id: inspectOwner
    name: Inspect owner reference
    action: debug:log
    input:
      message: ${{ parameters.owner | parseEntityRef }}
~~~

Nếu người dùng nhập reference ngắn chưa có kind hoặc namespace, có thể truyền context mặc định:

~~~yaml
input:
  ownerName: ${{ parameters.owner | parseEntityRef({ defaultKind: 'group', defaultNamespace: 'default' }) | pick('name') }}
~~~

Kết quả là object biểu diễn entity reference. Hãy dùng giá trị mặc định phù hợp với quy ước Catalog của tổ chức; không tự giả định mọi owner đều là Group nếu template cho phép User.

### 7.3. `pick`

`pick` chọn một thuộc tính cụ thể từ object:

~~~yaml
input:
  ownerName: ${{ parameters.owner | parseEntityRef | pick('name') }}
  ownerNamespace: ${{ parameters.owner | parseEntityRef | pick('namespace') }}
~~~

Filter này hữu ích khi một action chỉ cần một phần của object, hoặc khi cần đưa một trường vào file skeleton. Nếu object không có property được chọn, hãy xử lý trường hợp thiếu dữ liệu thay vì dựa vào giá trị ngầm.

### 7.4. `projectSlug`

`projectSlug` tạo project slug từ repository URL, thường có dạng `owner/repo`:

~~~yaml
steps:
  - id: createProjectMetadata
    name: Create project metadata
    action: debug:log
    input:
      message: ${{ parameters.repoUrl | projectSlug }}
~~~

Ví dụ đầu vào `github.com?repo=orders-api&owner=acme-services` cho slug `acme-services/orders-api`. Có thể dùng slug làm metadata hoặc truyền sang action tích hợp khác.

### 7.5. Kết hợp nhiều filter

Ví dụ lấy tên owner từ entity reference:

~~~yaml
ownerName: ${{ parameters.owner | parseEntityRef({ defaultKind: 'group', defaultNamespace: 'default' }) | pick('name') }}
~~~

Ví dụ lấy repository owner từ URL:

~~~yaml
repositoryOwner: ${{ parameters.repoUrl | parseRepoUrl | pick('owner') }}
~~~

Filter giúp biểu thức ngắn gọn và tái sử dụng được. Tuy nhiên, không nên xếp quá nhiều phép biến đổi trong một dòng nếu khó debug. Có thể tách thành output của step hoặc dùng custom filter có tên rõ nghĩa.

## 8. Kiểu dữ liệu của biểu thức

Kiểu dữ liệu mà action nhận phụ thuộc cách viết biểu thức:

- Một biểu thức `${{ ... }}` đứng độc lập giữ kiểu dữ liệu kết quả.
- Một chuỗi có ghép văn bản và biểu thức thường trở thành string.
- Block `{% ... %}` trả về kiểu dữ liệu theo kết quả render; nếu render thành chuỗi thông thường, kết quả là string.

Ví dụ:

~~~yaml
input:
  enabled: ${{ parameters.enableDatabase }}
  tags: ${{ parameters.tags }}
  versionLabel: v${{ parameters.version }}
~~~

Nếu `enableDatabase` là boolean, action nhận boolean. `tags` có thể vẫn là array. `versionLabel` là string vì có tiền tố chữ `v`.

Đừng bọc mọi biểu thức trong dấu nháy một cách máy móc. Nếu action mong đợi boolean/array/object, hãy truyền biểu thức độc lập để giữ kiểu. Ngược lại, nếu cần chuỗi, hãy xác định rõ việc chuyển đổi.

### Lỗi định dạng số

Một block render có thể làm mất định dạng số. Ví dụ phiên bản `1.10` có thể bị chuyển thành số `1.1` nếu đi qua block đánh giá kiểu number. Khi dữ liệu là version hoặc mã có số 0 ở cuối, hãy giữ nó dưới dạng string và truyền qua biểu thức `${{ ... }}`.

## 9. Render file skeleton với `values` và control tags

Action `fetch:template` dùng dữ liệu `input.values` để render các file trong thư mục skeleton.

Template YAML:

~~~yaml
steps:
  - id: fetchBase
    name: Render service skeleton
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
        title: ${{ parameters.name }}
        owner: ${{ parameters.owner }}
        enableDatabase: ${{ parameters.enableDatabase }}
~~~

File skeleton `catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
{% if values.enableDatabase %}
  dependsOn:
    - resource:default/${{ values.name }}-db
{% endif %}
~~~

Khi `enableDatabase` là true, block `if` render phần dependency. Khi false, block bị bỏ khỏi file kết quả.

Có thể dùng các block điều khiển khác nếu chúng nằm trong tập cú pháp Nunjitsu hỗ trợ. Trước khi dùng một cấu trúc vòng lặp hoặc macro từ tài liệu Nunjucks, hãy kiểm tra compatibility guide của Nunjitsu. Với việc lặp action, ưu tiên `each` của Scaffolder vì nó thể hiện rõ số lần thực thi trong task.

### Phân biệt `if` của Scaffolder và `{% if %}` trong skeleton

| Cú pháp | Nơi dùng | Tác dụng |
| --- | --- | --- |
| `if: ${{ parameters.enableDatabase }}` | `spec.steps[]` | Bỏ qua hoặc thực thi một action |
| `{% if values.enableDatabase %}` | File skeleton được render | Thêm hoặc bỏ một phần nội dung file |
| `when: ${{ parameters.target === 'kubernetes' }}` | `spec.parameters[]` | Hiển thị hoặc ẩn một form step |

Ba cơ chế hoạt động ở các giai đoạn khác nhau. Không dùng nhầm `when` để quyết định chạy action hoặc dùng `if` của step để ẩn field form.

## 10. Secrets trong biểu thức

Một số template cần nhận secret như token registry hoặc credential truy cập hệ thống. Backstage hỗ trợ field `ui:field: Secret` và context `secrets`.

~~~yaml
parameters:
  - title: Registry authentication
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
    action: npm:publish
    input:
      token: ${{ secrets.registryToken }}
~~~

Giá trị Secret không được đọc qua `parameters.registryToken`; phải dùng `secrets.registryToken`. Field Secret được che trong màn hình review và không được cung cấp qua REST parameters theo cách thông thường.

Nếu task được tạo bằng API/CI thay vì UI, có thể khai báo `spec.secrets.schema` để xác thực các secret bắt buộc:

~~~yaml
spec:
  secrets:
    schema:
      required:
        - NPM_TOKEN
      properties:
        NPM_TOKEN:
          type: string
  parameters:
    - title: Package details
      properties:
        packageName:
          type: string
  steps:
    - id: publish
      action: npm:publish
      input:
        packageName: ${{ parameters.packageName }}
        token: ${{ secrets.NPM_TOKEN }}
~~~

Secret vẫn phải được xử lý cẩn thận trong action:

- Không log secret hoặc đưa nó vào output.
- Không chèn secret vào file được commit lên repository.
- Không truyền secret sang step không cần dùng.
- Ưu tiên credential do backend/SCM integration quản lý nếu người dùng không cần cung cấp token riêng.
- Dùng secret manager và rotation theo chính sách tổ chức.

## 11. Tạo custom filter và global function

Khi filter có sẵn không đáp ứng quy ước tổ chức, có thể mở rộng môi trường templating của Scaffolder bằng backend module.

Ví dụ custom filter chuẩn hóa tên service thành slug:

~~~ts
import { createBackendModule } from '@backstage/backend-plugin-api';
import { scaffolderTemplatingExtensionPoint } from '@backstage/plugin-scaffolder-node/alpha';

export const scaffolderTemplatingModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'company-templating',
  register(reg) {
    reg.registerInit({
      deps: {
        templating: scaffolderTemplatingExtensionPoint,
      },
      async init({ templating }) {
        templating.addTemplateFilters({
          toServiceSlug: (value: string) =>
            value
              .trim()
              .toLowerCase()
              .replace(/[^a-z0-9]+/g, '-')
              .replace(/^-|-$/g, ''),
        });
      },
    });
  },
});
~~~

Sau khi module được thêm vào backend, template có thể dùng:

~~~yaml
steps:
  - id: logSlug
    name: Normalize service name
    action: debug:log
    input:
      message: ${{ parameters.displayName | toServiceSlug }}
~~~

Với `displayName` là `Payments API v2`, filter trả về `payments-api-v2`.

Ví dụ trên minh họa API extension point của Scaffolder backend; import từ `@backstage/plugin-scaffolder-node/alpha` là API alpha và có thể thay đổi. Kiểm tra package/version đang dùng trước khi triển khai.

### Đăng ký filter có mô tả và schema

Để filter tự mô tả và có tài liệu tốt hơn, API alpha cung cấp helper `createTemplateFilter`:

~~~ts
import { createTemplateFilter } from '@backstage/plugin-scaffolder-node/alpha';

templating.addTemplateFilters([
  createTemplateFilter({
    id: 'toServiceSlug',
    description: 'Normalize a display name into a service slug',
    filter: (value: string) =>
      value
        .trim()
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/^-|-$/g, ''),
  }),
]);
~~~

Tùy phiên bản, có thể khai báo schema và examples để mô tả kiểu đầu vào, đầu ra và cách sử dụng filter. Custom filter nên thuần, xác định và không tạo side effect; không dùng filter để gọi API bên ngoài hoặc thay thế một Scaffolder action.

### Global function và global value

Nếu cần tính giá trị không phù hợp với mô hình filter, có thể đăng ký global function hoặc global value:

~~~ts
templating.addTemplateGlobals({
  currentTimestamp: () => new Date().toISOString(),
  organizationSlug: 'acme-services',
});
~~~

Template sử dụng:

~~~yaml
input:
  createdAt: ${{ currentTimestamp() }}
  organization: ${{ organizationSlug }}
~~~

Global function phù hợp với giá trị dùng chung, đơn giản và không cần phụ thuộc vào input của filter. Không đưa secret, dữ liệu cá nhân hoặc thông tin cấu hình nhạy cảm vào global value vì template có thể truy cập và render các giá trị đó.

### Khi nào nên viết custom filter?

- Cần chuẩn hóa slug theo một quy ước nội bộ được dùng ở nhiều template.
- Cần chuyển đổi entity reference hoặc SCM metadata theo một quy tắc nhất quán.
- Cần đóng gói phép biến đổi thuần để template dễ đọc.

Không viết custom filter nếu một filter có sẵn đã giải quyết được yêu cầu. Không dùng filter thay cho action khi cần tạo repository, gọi API, ghi dữ liệu hoặc thực hiện side effect.

## 12. Các lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `parameters.name` không có giá trị | Field không được khai báo, sai tên hoặc nằm trong form step bị ẩn | Kiểm tra schema và context parameters |
| File skeleton không thay biến | Chưa truyền `input.values` hoặc action không render file đó | Kiểm tra `fetch:template` và đường dẫn skeleton |
| Boolean bị chuyển thành string | Ghép văn bản với biểu thức hoặc render qua block không phù hợp | Truyền biểu thức độc lập để giữ kiểu |
| `steps.publish.output.remoteUrl` undefined | Step publish chưa chạy, lỗi hoặc action không xuất output đó | Kiểm tra step status và output schema |
| ID step có dấu gạch nối gây lỗi biểu thức | Dấu gạch nối bị phân tích như phép trừ | Dùng camelCase hoặc bracket notation |
| `parseRepoUrl` lỗi | URL không theo định dạng RepoUrlPicker/SCM integration | Kiểm tra host, owner, repo và integration config |
| `parseEntityRef` trả kết quả không mong muốn | Entity reference thiếu kind/namespace hoặc default context sai | Truyền defaultKind/defaultNamespace phù hợp |
| Filter không được nhận diện | Chưa đăng ký extension module hoặc import sai package/version | Kiểm tra backend module và extension point |
| `when` không ẩn form step | Điều kiện tham chiếu field chưa có hoặc cú pháp không hợp lệ | Kiểm tra dữ liệu bước trước và expression |
| Step bị bỏ qua sau lỗi trước đó | Step không dùng status check function | Dùng `failure()` hoặc `always()` nếu cần xử lý sau lỗi |
| Secret bị thiếu | Đọc qua `parameters` thay vì `secrets` hoặc chưa khai báo secret schema | Dùng đúng context và khai báo schema khi cần |
| Output không có link | Step trước không trả property hoặc output condition false | Kiểm tra action output và `spec.output` |

## 13. Kiểm thử và debug biểu thức

Template nên được kiểm tra trong môi trường Backstage thật hoặc môi trường thử nghiệm có Scaffolder tương ứng.

### 13.1. Dùng Template Editor

Template Editor trong giao diện Scaffolder hỗ trợ tải template directory, xem form, thử chỉnh sửa và chạy dry-run với các action có hỗ trợ. Có thể dùng để kiểm tra:

- Form có hiện đúng field và validation không.
- `when` có ẩn/hiện đúng step form không.
- `parameters` có truyền đúng giá trị vào action không.
- Filter trả về dữ liệu như mong đợi không.
- Output của action có đúng tên property không.
- File skeleton được render có hợp lệ không.

### 13.2. Dùng action debug

Trong môi trường phát triển, action `debug:log` có thể giúp quan sát một giá trị:

~~~yaml
steps:
  - id: inspectTemplateData
    name: Inspect template data
    action: debug:log
    input:
      message: ${{ parameters.repoUrl | parseRepoUrl }}
~~~

Không log `secrets` hoặc dữ liệu nhạy cảm. Nếu cần kiểm tra secret, chỉ xác nhận sự hiện diện hoặc trạng thái mà không in giá trị.

### 13.3. Kiểm tra file render

Sau action `fetch:template`, kiểm tra nội dung file sinh ra:

- Biểu thức đã được thay bằng giá trị thật chưa?
- Boolean/array/object có giữ đúng kiểu hoặc định dạng mong muốn không?
- Block điều kiện có để lại YAML thiếu key/indent không?
- Có biến nào còn sót dạng `${{ values.xxx }}` không?
- Có secret hoặc giá trị nhạy cảm nào bị ghi vào file không?

### 13.4. Test dương tính và âm tính

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Tên service hợp lệ | Slug được truyền vào skeleton |
| Tên service chứa ký tự không hợp lệ | Form validation từ chối |
| Bật database | File/cấu hình database được render |
| Tắt database | Phần database không được sinh |
| Chọn GitHub repository hợp lệ | `parseRepoUrl` trả đúng host/owner/repo |
| Owner là Group hợp lệ | `parseEntityRef` trả đúng reference |
| Step publish thành công | Step register nhận được repository contents URL |
| Step publish thất bại | Step sau không chạy trừ khi có status check phù hợp |
| Thiếu secret bắt buộc | Task bị từ chối trước khi action sử dụng secret |
| Repo URL ngoài allowlist | Picker hoặc backend validation từ chối |

Template Editor hỗ trợ kiểm thử nhanh, nhưng vẫn cần CI hoặc test tích hợp cho custom actions, custom filters và các thao tác có side effect.

## 14. Bài tập thực hành

**Tình huống:** Nhóm Platform muốn xây dựng template tạo service mới với các lựa chọn:

- Tên service, owner Group và repository URL.
- Bật/tắt database.
- Chọn các môi trường development, staging và production.
- Tạo repository, publish source và đăng ký Component vào Catalog.
- Sinh TechDocs skeleton và file Catalog descriptor.

**Yêu cầu:**

1. Định nghĩa `spec.parameters` với JSON Schema phù hợp.
2. Dùng `${{ parameters.name }}`, `${{ parameters.owner }}` và `${{ parameters.repoUrl }}` để truyền dữ liệu.
3. Dùng `parseRepoUrl` để tách host, owner và repo.
4. Dùng `parseEntityRef` và `pick` để lấy tên Group owner.
5. Dùng `projectSlug` để tạo project slug.
6. Dùng `if` để chỉ fetch database skeleton khi người dùng bật database.
7. Dùng `each` để chạy một bước chuẩn bị cho từng môi trường.
8. Dùng output của step publish trong step catalog:register.
9. Dùng `spec.output.links` để hiển thị repository và Catalog entity sau khi task hoàn tất.
10. Tạo một custom filter chuẩn hóa tên service và kiểm tra nó trong Template Editor.

**Tiêu chí hoàn thành:** Template tạo được repository và Component; các biến được truyền đúng context; filter trả kết quả đúng; điều kiện và vòng lặp hoạt động; file skeleton hợp lệ; không để lộ secret; lỗi đầu vào được phát hiện trước khi action có side effect.

## 15. Checklist trước khi đưa template vào sử dụng

- [ ] `parameters` có schema, required fields và validation phù hợp.
- [ ] Tên biến nhất quán giữa form, step input và skeleton values.
- [ ] Biểu thức `${{ ... }}` tham chiếu đúng context.
- [ ] Boolean, array và object giữ đúng kiểu khi truyền vào action.
- [ ] `when` chỉ dùng cho hiển thị form step.
- [ ] `if` chỉ dùng cho điều kiện thực thi action.
- [ ] `each` nhận array/object và dùng đúng `each.value`.
- [ ] Step output được đọc theo schema của action.
- [ ] Step ID/custom action ID dùng camelCase hoặc bracket notation phù hợp.
- [ ] Filter được dùng đúng mục đích và có input hợp lệ.
- [ ] Custom filter/global đã được đăng ký ở backend module đúng phiên bản.
- [ ] Secret dùng context `secrets`, không log hoặc render vào source.
- [ ] File skeleton render không còn biểu thức chưa thay thế.
- [ ] Có kiểm thử dương tính, âm tính và dry-run.
- [ ] Action có side effect được kiểm soát bằng permission và validation backend.

## 16. Ghi nhớ

Scaffolder dùng cú pháp **`${{ ... }}`** để nối dữ liệu giữa form, action, output và skeleton. Các context chính gồm `parameters`, `secrets`, `steps`, `each` và `values`. Dùng `when` để điều khiển form, `if` để điều khiển step, `each` để lặp action. Các filter `parseRepoUrl`, `parseEntityRef`, `pick` và `projectSlug` giúp chuyển đổi dữ liệu thường gặp; khi cần quy tắc riêng, có thể đăng ký custom filter hoặc global trong Scaffolder backend. Luôn kiểm tra kiểu dữ liệu, output schema, quyền action và cách xử lý secret trước khi đưa template vào sử dụng.

## Tài liệu tham khảo

- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage — Templating Extensions](https://backstage.io/docs/features/software-templates/templating-extensions/)
- [Backstage — Input Examples](https://backstage.io/docs/features/software-templates/input-examples/)
- [Backstage — Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Nunjitsu — Compatibility guide](https://github.com/Rugvip/nunjitsu/blob/main/docs/compatibility.md)
- [Nunjucks — Templating Documentation](https://mozilla.github.io/nunjucks/templating.html)
