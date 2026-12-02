# Tổ chức steps, action, input và output của template

## 1. Cấu trúc của một Software Template

Software Template của Backstage mô tả cách tạo một đơn vị phần mềm theo quy trình có thể lặp lại. Template thường gồm metadata để người dùng tìm thấy và hiểu mục đích, form để thu thập thông tin, danh sách step để thực thi công việc và output để hiển thị kết quả sau khi hoàn thành.

Trong module **DEVOPS_BACKSTAGE**, Software Templates giúp developer tự tạo service, website, thư viện hoặc tác vụ dữ liệu theo chuẩn của tổ chức. Một template có thể sinh source code, điền metadata owner, publish repository lên GitHub/GitLab/Azure DevOps, đăng ký Component vào Software Catalog và trả về liên kết tới repository cùng trang entity. Cấu trúc `steps`, `action`, `input` và `output` là phần điều phối chính của quy trình đó.

Template descriptor thường là file `template.yaml` với `apiVersion: scaffolder.backstage.io/v1beta3` và `kind: Template`:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: node-service
  title: Node.js Service
  description: Tạo service Node.js theo chuẩn Platform Team
spec:
  owner: group:default/platform-team
  type: service
  parameters: []
  steps: []
  output: {}
```

Các trường trong ví dụ:

| Trường | Vai trò |
| --- | --- |
| `metadata` | Tên, tiêu đề, mô tả, tags và thông tin để người dùng tìm template |
| `spec.owner` | User/Group chịu trách nhiệm duy trì template |
| `spec.type` | Loại Component mà template tạo ra, ví dụ `service`, `website`, `library` |
| `spec.parameters` | JSON Schema mô tả form đầu vào cho người chạy template |
| `spec.steps` | Danh sách action được Scaffolder backend thực thi theo thứ tự |
| `spec.output` | Liên kết và nội dung được hiển thị sau khi task hoàn tất |

Template cũng là một entity trong Software Catalog với `kind: Template`. Vì vậy, template cần được đăng ký vào Catalog thông qua location/provider phù hợp trước khi xuất hiện trong trang `/create`.

## 2. Phân biệt parameters, step input và output

Ba khái niệm này liên kết với nhau nhưng có nhiệm vụ khác nhau:

| Khái niệm | Được khai báo ở đâu? | Dữ liệu đến từ đâu? | Dùng để làm gì? |
| --- | --- | --- | --- |
| **Parameters** | `spec.parameters` | Form do người dùng nhập/chọn | Thu thập dữ liệu để tạo Component hoặc cấu hình quy trình |
| **Step input** | `spec.steps[].input` | Parameters, output của step trước, user context, secrets hoặc giá trị cố định | Truyền đối số cho action cụ thể |
| **Step output** | Do action tạo trong lúc chạy | Kết quả action, được ghi qua `ctx.output` hoặc built-in action | Cấp dữ liệu cho step sau và template output |
| **Template output** | `spec.output` | Biểu thức tham chiếu parameters/step outputs | Hiển thị link và nội dung tổng kết cho người dùng |

Ví dụ luồng dữ liệu:

```mermaid
flowchart TD
    A[spec.parameters<br/>Form người dùng] --> B[Template expressions]
    B --> C[spec.steps[].input]
    C --> D[Action handler]
    D --> E[Step output]
    E --> F[Step tiếp theo]
    E --> G[spec.output.links / text]
    G --> H[Trang kết quả Scaffolder]
```

Một lỗi thiết kế thường gặp là coi `parameters` và `input` là một cấu trúc duy nhất. Parameters định nghĩa dữ liệu người dùng được phép cung cấp; `input` là hợp đồng đầu vào của từng action. Một parameter có thể được truyền vào nhiều action với tên field khác nhau, còn một action có thể nhận dữ liệu từ parameter, output của step khác hoặc secret.

## 3. `spec.parameters`: định nghĩa form đầu vào

`parameters` là JSON Schema được frontend Scaffolder dùng để tạo form và validate dữ liệu trước khi tạo task. Có thể chia thành nhiều form page bằng cách khai báo một mảng các object, mỗi object có `title`, `required` và `properties`.

Ví dụ:

```yaml
spec:
  parameters:
    - title: Thông tin service
      required:
        - name
        - description
        - owner
      properties:
        name:
          title: Tên service
          type: string
          pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
          description: Tên định danh dùng cho repository và Catalog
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
```

Trong ví dụ này, frontend hiển thị hai bước form: thông tin service và vị trí repository. `OwnerPicker` giúp chọn Group từ Catalog; `RepoUrlPicker` giúp chọn host/owner/repository theo SCM integration đã cấu hình.

Các thuộc tính JSON Schema như `type`, `required`, `default`, `enum`, `pattern`, `minLength`, `maximum` giúp xác thực dữ liệu. `ui:field` và `ui:options` điều khiển custom field component và cách hiển thị form. Những giá trị UI này không thay thế validation ở backend hoặc authorization.

### Chia form theo nhóm thông tin

Nên chia parameters thành các trang có ý nghĩa với người dùng, ví dụ:

- Thông tin Component: tên, mô tả, owner, System, lifecycle.
- Cấu hình runtime: ngôn ngữ, framework, database, deployment target.
- Repository: host, organization/project, repository name và visibility.

Không nên hỏi người dùng những giá trị mà platform đã có thể suy ra an toàn, ví dụ domain mặc định hoặc registry nội bộ. Có thể đặt default hoặc đưa chúng vào `scaffolder.defaultEnvironment` nếu đó là cấu hình dùng chung.

## 4. `spec.steps`: danh sách công việc được thực thi tuần tự

`steps` là một mảng các step. Scaffolder backend chạy các step theo thứ tự khai báo; mỗi step gọi một action đã được đăng ký. Step thường có các trường:

| Trường | Bắt buộc? | Ý nghĩa |
| --- | --- | --- |
| `id` | Không bắt buộc trong mọi schema, nhưng nên có | Định danh ổn định để tham chiếu output của step |
| `name` | Không bắt buộc | Tên hiển thị trong giao diện tiến trình |
| `action` | Có | ID của action được đăng ký trong backend |
| `input` | Tùy action | Đối tượng đối số truyền vào action handler |
| `if` | Không | Điều kiện để chạy hoặc bỏ qua step |
| `each` | Không | Lặp cùng một step theo từng phần tử của array/object |

Một pipeline phổ biến:

1. Lấy skeleton/template files vào workspace.
2. Thay thế biến trong file và tên file.
3. Kiểm tra hoặc tạo metadata cần thiết.
4. Publish source code lên SCM.
5. Đăng ký `catalog-info.yaml` vào Catalog.
6. Trả link repository và entity cho người dùng.

Thứ tự rất quan trọng. Ví dụ, step đăng ký Catalog cần URL repository do step publish tạo ra, nên nó phải chạy sau publish.

## 5. `id`, `name` và `action` khác nhau thế nào?

Ví dụ:

```yaml
steps:
  - id: fetchSkeleton
    name: Lấy bộ khung service
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
```

- `id: fetchSkeleton` là định danh nội bộ của step. Các biểu thức ở step sau dùng nó để đọc output, ví dụ `steps.fetchSkeleton.output.someValue`.
- `name: Lấy bộ khung service` là nhãn hiển thị trong giao diện chạy task, giúp người dùng hiểu tiến trình.
- `action: fetch:template` là ID action đã được backend đăng ký. Nếu action không tồn tại, task sẽ lỗi khi thực thi.

`id` của step nên duy nhất trong template và dễ đọc. Với custom action, nên dùng ID có namespace theo convention như `acme:repository:validateOwner` để tránh xung đột với built-in actions.

**Lưu ý về cách đặt tên:** nên dùng `camelCase` cho step `id` vì biểu thức tham chiếu output thường dùng dấu chấm, ví dụ `steps.publishRepo.output.remoteUrl`. Nếu step ID có dấu gạch ngang, dùng bracket notation như `steps['publish-repo'].output.remoteUrl`. Với custom action, dùng namespace và động từ rõ ràng theo convention `provider:entity:verb`, ví dụ `acme:repository:validateOwner`; ưu tiên `camelCase` thay cho `kebab-case` ở phần tên thao tác. Hai ID này khác nhau: `id` định danh step trong template, còn `action` chọn handler được đăng ký ở backend.

## 6. `action`: gọi một hành động đã đăng ký

`action` xác định logic thực thi của step. Backstage Scaffolder cung cấp một số built-in actions và các action module cho provider/extension khác.

| Action | Công việc tiêu biểu |
| --- | --- |
| `fetch:template` | Tải skeleton, thay thế biến và tạo nội dung trong workspace |
| `fetch:plain` | Tải nội dung mà không chạy templating |
| `catalog:register` | Đăng ký entity descriptor vào Software Catalog |
| `publish:github` | Publish workspace thành repository trên GitHub |
| `publish:gitlab` | Publish workspace lên GitLab |
| `publish:azure` | Publish lên Azure DevOps khi action module tương ứng được cài |
| `publish:bitbucketCloud` / action Bitbucket tương ứng | Publish lên Bitbucket theo module và phiên bản đã cài |
| Custom action | Thực hiện nghiệp vụ nội bộ như validate owner, tạo namespace hoặc gọi API platform |

Không phải mọi action đều có sẵn trong mọi backend. Các action publish theo provider cần action module tương ứng được cài và đăng ký. Có thể xem danh sách action thực tế của instance tại route `/create/actions`.

Ví dụ đăng ký GitHub action module trong new backend system:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-github'));

backend.start();
```

Action `publish:github` chỉ hoạt động nếu backend đã có module và SCM integration/credential phù hợp. Việc viết tên action vào YAML không tự cài hoặc đăng ký action đó.

## 7. `input`: truyền dữ liệu vào action

`input` là object được truyền vào handler của action. Các field hợp lệ phụ thuộc schema mà action khai báo. Ví dụ `fetch:template` nhận `url` và `values`; `publish:github` nhận `repoUrl`, description hoặc cấu hình publish; `catalog:register` nhận URL nội dung repository và đường dẫn descriptor.

Ví dụ:

```yaml
steps:
  - id: fetchSkeleton
    name: Tạo source code từ skeleton
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
        description: ${{ parameters.description }}
        owner: ${{ parameters.owner }}

  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: ${{ parameters.description }}
      defaultBranch: main
```

`parameters.name` được lấy từ form. `values` là input riêng của `fetch:template`, được dùng để thay thế placeholder trong skeleton. `repoUrl` là input của action publish, được lấy từ `RepoUrlPicker`.

Không giả định các action có cùng input schema. Nếu truyền một field không được action hỗ trợ hoặc thiếu field bắt buộc, task có thể fail khi validate action input. Kiểm tra tài liệu action hoặc `/create/actions` của instance trước khi viết template.

## 8. Biểu thức `${{ }}` và dữ liệu có thể tham chiếu

Template dùng biểu thức `${{ ... }}` để kết nối các phần dữ liệu. Những context thường dùng:

| Context | Ví dụ | Nguồn |
| --- | --- | --- |
| `parameters` | `${{ parameters.name }}` | Dữ liệu form do người dùng nhập |
| `steps` | `${{ steps.publish.output.remoteUrl }}` | Output từ step đã chạy |
| `user` | `${{ user.entity.metadata.name }}` | Danh tính người dùng chạy task, nếu đã cấu hình sign-in resolver và User entity |
| `secrets` | `${{ secrets.USER_OAUTH_TOKEN }}` | Secret được truyền vào task theo cơ chế Scaffolder |
| `each` | `${{ each.value }}` | Giá trị của vòng lặp step có `each` |

Ví dụ lấy người tạo task để gán Git author:

```yaml
steps:
  - id: publish
    name: Publish source
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      gitAuthorName: ${{ user.entity.metadata.name }}
      gitAuthorEmail: ${{ user.entity.spec.profile.email }}
```

Context `user.entity` chỉ có dữ liệu nếu Backstage sign-in và resolver ánh xạ người dùng tới User entity trong Catalog. Nếu ứng dụng không có thông tin này, không giả định expression sẽ có giá trị.

Template expression được đánh giá bằng Nunjucks-compatible engine của Backstage (Nunjitsu), không phải toàn bộ cú pháp Nunjucks đều được hỗ trợ. Dùng các biểu thức được tài liệu hóa và kiểm tra giá trị/type trong template thay vì viết logic phức tạp ngay trong YAML.

## 9. Truyền output từ step trước sang step sau

Action có thể tạo output để step tiếp theo sử dụng. Ví dụ, `publish:github` trả về `remoteUrl` và `repoContentsUrl`; `catalog:register` nhận `repoContentsUrl` để đăng ký descriptor.

```yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: ${{ parameters.description }}

  - id: register
    name: Register Component
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
```

`steps.publish.output.repoContentsUrl` là dữ liệu output của step có ID `publish`. Nó không phải field của `parameters` và cũng không phải một URL được tự tạo từ `repoUrl`; nó được action publish cung cấp sau khi thao tác hoàn tất.

Để tham chiếu an toàn:

- Step producer phải đứng trước step consumer.
- ID phải đúng và duy nhất.
- Tên output phải khớp schema/output thực tế của action.
- Nếu producer có thể bị skip bằng `if`, step consumer cần có điều kiện tương ứng hoặc xử lý trường hợp output không tồn tại.

Nếu step ID chứa dấu gạch ngang, dùng bracket notation, ví dụ `${{ steps['publish-repo'].output.remoteUrl }}`. Tốt nhất dùng ID camelCase để biểu thức dễ đọc.

## 10. `spec.output`: kết quả cuối cùng hiển thị cho người dùng

`spec.output` mô tả những gì người dùng nhìn thấy sau khi task kết thúc. Hai nhóm thường dùng là `links` và `text`:

- `links`: danh sách liên kết tới repository, entity Catalog, dashboard hoặc tài nguyên được tạo.
- `text`: các khối Markdown để hướng dẫn bước tiếp theo hoặc tóm tắt kết quả.

Ví dụ:

```yaml
spec:
  output:
    links:
      - title: Repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Mở trong Catalog
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
    text:
      - title: Bước tiếp theo
        content: |
          Service đã được tạo.

          - Kiểm tra repository và branch mặc định.
          - Hoàn thiện pipeline CI.
          - Đọc hướng dẫn vận hành trong TechDocs.
```

`links` có thể dùng `url` để mở URL ngoài hoặc `entityRef` để điều hướng tới entity Catalog. `title` là nhãn người dùng nhìn thấy; `icon` có thể chỉ định biểu tượng phù hợp. `text.content` hỗ trợ Markdown.

Có thể thêm `if` cho từng output item để chỉ hiển thị link hoặc text khi điều kiện đúng:

```yaml
output:
  links:
    - title: Repository
      url: ${{ steps.publish.output.remoteUrl }}
    - if: ${{ parameters.enableDashboard }}
      title: Service dashboard
      url: ${{ steps.createDashboard.output.dashboardUrl }}
```

Đảm bảo step tạo dashboard thực sự chạy khi `enableDashboard` đúng và output tồn tại. Nếu step bị skip, output link cũng phải được loại bỏ hoặc có giá trị fallback hợp lệ.

## 11. Ví dụ hoàn chỉnh: tạo service, publish và đăng ký Catalog

Ví dụ dưới đây kết hợp parameters, steps, action input, step outputs và template output. Nó minh họa luồng tạo một Node.js service theo chuẩn của developer portal.

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: node-service
  title: Node.js Service
  description: Tạo service Node.js và đăng ký vào Backstage Catalog
  tags:
    - recommended
    - nodejs
spec:
  owner: group:default/platform-team
  type: service

  parameters:
    - title: Thông tin service
      required:
        - name
        - description
        - owner
      properties:
        name:
          title: Tên service
          type: string
          pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
        description:
          title: Mô tả
          type: string
        owner:
          title: Nhóm sở hữu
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
          title: Repository location
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com

  steps:
    - id: fetchSkeleton
      name: Lấy bộ khung Node.js
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          description: ${{ parameters.description }}
          owner: ${{ parameters.owner }}

    - id: publish
      name: Publish repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: ${{ parameters.description }}
        defaultBranch: main

    - id: register
      name: Register Component
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml

  output:
    links:
      - title: Repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Mở trong Catalog
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
    text:
      - title: Hoàn tất
        content: |
          Service `${{ parameters.name }}` đã được tạo và đăng ký vào Catalog.

          Owner: `${{ parameters.owner }}`
```

Để template hoạt động, backend phải có Scaffolder plugin, GitHub publish action module, GitHub integration/credential và các action tương ứng. Thư mục `./skeleton` phải tồn tại tương đối với nguồn template và có file `catalog-info.yaml` được render với các giá trị đã truyền. `catalog:register` sẽ đăng ký entity từ repository vừa publish; entity có thể mất một khoảng thời gian để Catalog ingest và xuất hiện.

Ví dụ này dùng GitHub. Nếu tổ chức dùng GitLab, Bitbucket hoặc Azure DevOps, cần đổi publish action, module và host picker theo provider được cấu hình.

## 12. `if` và `each`: điều kiện và lặp step

### Điều kiện `if`

`if` cho phép chạy step khi biểu thức đúng. Nếu không có `if`, step được chạy theo luồng bình thường. Ví dụ chỉ tạo database khi người dùng bật lựa chọn:

```yaml
steps:
  - id: createDatabase
    name: Tạo database
    action: acme:database:create
    if: ${{ parameters.enableDatabase }}
    input:
      serviceName: ${{ parameters.name }}
```

Điều kiện được đánh giá theo giá trị truthy/falsy. Các giá trị như `false`, `undefined`, `null`, chuỗi rỗng, `0` hoặc mảng rỗng được xem là false. Hãy dùng boolean parameter nếu mục tiêu là bật/tắt một bước.

### Lặp bằng `each`

`each` cho phép thực thi cùng một step cho mỗi phần tử của array hoặc object. Giá trị hiện tại có thể truy cập qua `each.value`.

```yaml
parameters:
  - title: Các môi trường
    required:
      - environments
    properties:
      environments:
        title: Environments
        type: array
        items:
          type: string
          enum:
            - development
            - staging

steps:
  - id: configureEnvironment
    name: Cấu hình từng môi trường
    each: ${{ parameters.environments }}
    action: acme:environment:configure
    input:
      serviceName: ${{ parameters.name }}
      environment: ${{ each.value }}
```

Nếu `each` nhận danh sách object, có thể truy cập field của phần tử hiện tại:

```yaml
each:
  - name: development
    region: ap-southeast-1
  - name: staging
    region: ap-southeast-2
```

```yaml
input:
  environment: ${{ each.value.name }}
  region: ${{ each.value.region }}
```

Output của step được lặp sẽ được trả về dưới dạng mảng output theo từng lần lặp. Cần thiết kế output consumer hiểu được cấu trúc mảng đó.

## 13. Custom action: định nghĩa input và output của riêng tổ chức

Khi built-in action không đủ cho nghiệp vụ platform, có thể tạo custom Scaffolder action. Action được đăng ký trong backend và khai báo schema để Scaffolder biết input/output hợp lệ.

Ví dụ custom action kiểm tra mã service và trả về mã chuẩn hóa:

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

export const createNormalizeServiceNameAction = () =>
  createTemplateAction({
    id: 'acme:service:normalizeName',
    description: 'Chuẩn hóa tên service theo quy ước của tổ chức',
    schema: {
      input: {
        name: z => z.string({ min: 1 }),
      },
      output: {
        normalizedName: z => z.string(),
      },
    },
    async handler(ctx) {
      const normalizedName = ctx.input.name
        .trim()
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/^-|-$/g, '');

      if (!normalizedName) {
        throw new Error('Tên service không tạo được giá trị hợp lệ');
      }

      ctx.output('normalizedName', normalizedName);
    },
  });
```

Đoạn code minh họa schema Zod theo API `createTemplateAction` hiện hành; trong file thực tế cần import type/helper cần thiết theo package và phiên bản Backstage đã pin. `ctx.input` chứa dữ liệu đã được validate theo schema; `ctx.output(name, value)` ghi output để các step sau tham chiếu.

Template dùng action đó:

```yaml
steps:
  - id: normalizeName
    name: Chuẩn hóa tên
    action: acme:service:normalizeName
    input:
      name: ${{ parameters.name }}

  - id: fetchSkeleton
    name: Lấy skeleton
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ steps.normalizeName.output.normalizedName }}
```

Custom action nên có ID duy nhất, mô tả rõ, schema input/output, lỗi có thể hiểu được và unit test. Không để action nhận path tùy ý rồi ghi file ngoài `ctx.workspacePath`; dùng helper như `resolveSafeChildPath` khi thao tác filesystem để tránh path traversal.

## 14. Xử lý lỗi, cleanup và điều kiện sau thất bại

Theo mặc định, nếu một step thất bại, các step tiếp theo sẽ bị bỏ qua và task được đánh dấu failed. Điều này phù hợp với pipeline thông thường, nhưng có thể để lại tài nguyên dở dang nếu template đã tạo repository, cloud resource hoặc namespace trước khi một step sau thất bại.

Backstage hỗ trợ status-check functions trong điều kiện step, ví dụ `failure()` và `always()`:

```yaml
steps:
  - id: publish
    name: Tạo repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: deploy
    name: Deploy service
    action: acme:deploy:service
    input:
      serviceName: ${{ parameters.name }}

  - id: cleanup
    name: Dọn tài nguyên nếu task thất bại
    action: acme:environment:cleanup
    if: ${{ failure() }}
    input:
      serviceName: ${{ parameters.name }}

  - id: audit
    name: Ghi audit event
    action: acme:audit:record
    if: ${{ always() }}
    input:
      templateName: node-service
```

Cleanup action cần được thiết kế idempotent và chỉ xóa tài nguyên do task hiện tại tạo ra. Không dùng `always()` để thực hiện hành động ghi/xóa nguy hiểm mà không có kiểm soát. Nếu cleanup cần output của step đã fail hoặc bị skip, phải xử lý giá trị không tồn tại.

Khi người dùng cancel task, Scaffolder gửi abort signal; step hiện tại chỉ dừng ngay nếu action hỗ trợ cancellation. Custom action gọi API dài hạn nên hỗ trợ signal/cancellation theo API của phiên bản để tránh tạo tài nguyên sau khi task đã bị hủy.

## 15. Bảo mật input, secrets và quyền chạy action

Template có thể nhận dữ liệu người dùng và thực hiện thao tác có quyền cao. Vì vậy, cần phân biệt dữ liệu thường với secret:

- `parameters` dùng cho thông tin người dùng được phép xem lại trong form/task, như tên service, mô tả, owner hoặc repository.
- `secrets` dùng cho credential được cấp qua cơ chế secret của Scaffolder, không hiển thị như parameter thông thường.
- Backend integration credential dùng cho tác vụ nền cần được quản lý trong secret manager và cấp quyền tối thiểu.

Ví dụ yêu cầu OAuth token từ người dùng qua `RepoUrlPicker`:

```yaml
parameters:
  - title: Repository
    required:
      - repoUrl
    properties:
      repoUrl:
        title: Repository
        type: string
        ui:field: RepoUrlPicker
        ui:options:
          allowedHosts:
            - github.com
          requestUserCredentials:
            secretsKey: USER_OAUTH_TOKEN
            additionalScopes:
              github:
                - workflow

steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      token: ${{ secrets.USER_OAUTH_TOKEN }}
```

Luồng này yêu cầu auth provider và `ScmAuthApi` được cấu hình để xin credential người dùng. Nếu bật `scaffolder.requireScmUserCredentials`, các SCM mutation actions được hỗ trợ có thể yêu cầu token do người dùng cung cấp thay vì chỉ dùng integration credential backend. Hãy kiểm tra cấu hình và action được hỗ trợ trong phiên bản triển khai.

Ngoài secret handling, cần kiểm soát permission cho template, parameter, step và action. Backstage có permission resources cho Scaffolder; policy có thể giới hạn ai được xem template, đọc parameter hoặc thực thi action. Không chỉ ẩn template trên frontend: backend phải enforce permission tương ứng.

Không ghi token vào log, `metadata`, template output hoặc link. Không truyền secret vào `fetch:template` để render thẳng vào file được commit. Credential chỉ nên được dùng trong action cần nó và không xuất hiện trong repository tạo ra.

## 16. Tổ chức template để dễ đọc và bảo trì

Một template tốt có thể được đọc như một workflow rõ ràng. Một số nguyên tắc:

1. **Một step, một trách nhiệm:** tránh gom fetch, validate, publish và register vào một custom action lớn khó quan sát.
2. **ID có ý nghĩa:** `fetchSkeleton`, `publish`, `registerCatalog` dễ hiểu hơn `step1`, `step2`.
3. **Tên hiển thị hướng hành động:** `Tạo source code`, `Publish repository`, `Đăng ký Component` giúp người dùng hiểu tiến trình.
4. **Input tối thiểu:** chỉ truyền field mà action cần; không lặp lại dữ liệu không cần thiết.
5. **Output có hợp đồng:** custom action khai báo schema output và tài liệu hóa field để template khác sử dụng ổn định.
6. **Tách provider-specific steps:** nếu hỗ trợ nhiều SCM, dùng template riêng hoặc cấu trúc có điều kiện rõ ràng thay vì một step có input không tương thích nhiều provider.
7. **Không hardcode môi trường nhạy cảm:** region, registry, namespace mặc định có thể được quản lý bằng config/environment phù hợp; secret không đặt trong template.
8. **Output có ích:** trả repository, Catalog entity và hướng dẫn bước tiếp theo, không trả dump toàn bộ context/task.
9. **Có cleanup khi tạo tài nguyên:** thiết kế hành động rollback có giới hạn và idempotent.
10. **Tài liệu hóa action:** dùng mô tả, schema và examples để người tạo template hiểu input/output.

Với template lớn, có thể tách `parameters.yaml` hoặc `action.yaml` thành file riêng và dùng placeholder `$yaml` để tái sử dụng nội dung từ URL remote được hỗ trợ. Tính năng này có giới hạn về nguồn remote và việc kiểm thử create/edit; chỉ dùng khi cấu trúc chia sẻ thực sự giúp bảo trì tốt hơn.

## 17. Kiểm tra và debug template

Khi template không chạy như mong đợi, hãy kiểm tra theo từng lớp:

| Lớp | Điều cần xác minh | Dấu hiệu lỗi |
| --- | --- | --- |
| Template registration | Template entity đã được Catalog ingest và refresh chưa? | Không thấy template trong `/create` |
| Parameters | JSON Schema, required, picker và default có hợp lệ? | Form không render hoặc không submit được |
| Action registration | Action ID có trong backend không? | `Action not found` hoặc không có action trong `/create/actions` |
| Action input | Input có khớp schema action? | Task fail khi validate input |
| Expressions | `parameters`, `steps`, `secrets`, `user` có tồn tại và đúng tên? | Giá trị undefined hoặc expression lỗi |
| Step order | Step consumer có chạy sau producer? | Output không tồn tại |
| Step output | Action đã gọi `ctx.output` hoặc trả output đúng? | `steps.id.output.field` rỗng |
| Template output | Link/text có tham chiếu output hợp lệ? | Trang kết quả thiếu link hoặc link sai |
| Credential/permission | Token và quyền SCM/cloud có đủ? | `401`, `403` hoặc action bị từ chối |

Các công cụ kiểm tra hữu ích:

- `/create/actions`: xem các action đã được backend đăng ký, schema và ví dụ.
- `/create`: chạy template và xem tiến trình từng step.
- Task details: xem log của step lỗi và input/output mà giao diện cho phép hiển thị.
- Catalog Locations: refresh location chứa Template nếu vừa thay đổi descriptor.
- Config check và backend logs: xác minh action module, integration và credential được nạp.

Không log secret hoặc toàn bộ environment để debug. Có thể log ID task, tên step, trạng thái, mã lỗi đã lọc và thông tin không nhạy cảm.

## 18. Kiểm thử action và workflow

Custom action nên có unit test cho input hợp lệ, input không hợp lệ, lỗi từ external API, output và cancellation nếu action hỗ trợ. Template hoàn chỉnh cần được chạy thử trong sandbox để xác nhận chuỗi step.

Ví dụ kiểm thử logic chuẩn hóa tên (minh họa):

```ts
function normalizeServiceName(value: string): string {
  const normalizedName = value
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');

  if (!normalizedName) {
    throw new Error('Tên service không tạo được giá trị hợp lệ');
  }

  return normalizedName;
}

describe('normalize service name', () => {
  it('converts the input to a lowercase kebab-case name', () => {
    const result = normalizeServiceName('Payments API');
    expect(result).toBe('payments-api');
  });

  it('rejects a value that normalizes to an empty name', () => {
    expect(() => normalizeServiceName('---')).toThrow();
  });
});
```

Đối với template, nên có ít nhất các tình huống:

- Người dùng nhập đầy đủ parameters và workflow hoàn tất.
- Parameter không hợp lệ bị form/schema từ chối.
- Một step thất bại và các step sau được skip theo mặc định.
- Conditional step được chạy và được skip đúng điều kiện.
- Output từ publish được truyền chính xác sang register.
- Template output chứa link repository và entity đúng.
- Permission policy từ chối user không đủ quyền.
- Credential hết hạn hoặc thiếu scope được báo lỗi rõ mà không lộ secret.

Nếu action tạo tài nguyên thật, dùng organization/project sandbox và có cleanup trước khi chạy test lặp lại.

## 19. Bài thực hành

Tạo một Software Template tên `node-service` cho developer portal:

1. Khai báo metadata, owner và `spec.type: service`.
2. Tạo form `parameters` gồm name, description, owner và repoUrl.
3. Dùng `OwnerPicker` để chọn Group và `RepoUrlPicker` để chọn GitHub host/repository.
4. Tạo step `fetchSkeleton` dùng `fetch:template` để render source code và `catalog-info.yaml`.
5. Tạo step `publish` dùng `publish:github` để tạo repository.
6. Tạo step `register` dùng `catalog:register`, truyền `repoContentsUrl` từ output của `publish`.
7. Khai báo `spec.output.links` cho repository và Catalog entity.
8. Thêm `spec.output.text` hướng dẫn người dùng bước tiếp theo.
9. Nếu có bước tạo dashboard hoặc namespace tùy chọn, dùng `if` để điều kiện hóa.
10. Tạo custom action thử nghiệm có input/output schema và tham chiếu output trong step sau.
11. Chạy template trong sandbox, xác minh repository, descriptor và entity Catalog.
12. Thử làm sai một input hoặc action ID để quan sát lỗi, sau đó sửa và chạy lại.

Bảng ghi nhận kết quả:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| Parameters | Form hiển thị đúng, required/validation hoạt động | ... |
| Steps | Các bước chạy đúng thứ tự | ... |
| Actions | Tất cả action IDs đã đăng ký | ... |
| Input mapping | Parameters được truyền đúng vào action | ... |
| Step outputs | Output publish được dùng ở register | ... |
| Template output | Link repository và Catalog entity đúng | ... |
| Error handling | Failure/conditional/cleanup hoạt động | ... |
| Security | Secret không xuất hiện trong source/log/output | ... |

## 20. Checklist và tiêu chí hoàn thành

Trước khi đưa một template vào developer portal, hãy xác nhận:

- [ ] Template có `apiVersion: scaffolder.backstage.io/v1beta3`, `kind: Template` và metadata rõ ràng.
- [ ] `spec.owner` là User/Group chịu trách nhiệm duy trì template.
- [ ] `spec.parameters` chỉ thu thập dữ liệu người dùng cần cung cấp, có schema/required/default phù hợp.
- [ ] Đã phân biệt parameter form với input của từng action.
- [ ] `spec.steps` được chia theo trách nhiệm và khai báo theo đúng thứ tự phụ thuộc.
- [ ] Mỗi step có ID duy nhất, name dễ hiểu và action ID đã được backend đăng ký.
- [ ] Input khớp schema của action; không truyền field thừa hoặc sai kiểu.
- [ ] Step outputs được tạo và tham chiếu bằng đúng step ID/field name.
- [ ] Custom actions khai báo schema input/output và gọi `ctx.output` cho kết quả cần chia sẻ.
- [ ] Action ID custom ưu tiên camelCase để tránh lỗi expression khi tham chiếu.
- [ ] `if`/`each` được dùng có kiểm soát; consumer xử lý trường hợp step bị skip.
- [ ] `spec.output.links` và `text` trả kết quả hữu ích, không chứa secret.
- [ ] SCM action module, integration credential và permission đã được cấu hình đúng.
- [ ] Có cleanup/failure handling cho bước tạo tài nguyên bên ngoài.
- [ ] Có permission policy cho template, parameter, step/action nhạy cảm và backend enforcement.
- [ ] Template đã được chạy thử trong sandbox với happy path, failure path và permission negative test.
- [ ] Đã kiểm tra `/create/actions`, task logs và Catalog entity sau khi publish/register.

Người học hoàn thành chủ đề **Software Templates — Tổ chức steps, action, input và output của template** khi có thể đọc và viết một `template.yaml` v1beta3, thiết kế form parameters, chia workflow thành các step/action rõ ràng, truyền input, dùng output của step trước và trả kết quả cuối qua `spec.output`. Đây là kỹ năng cốt lõi để **DEVOPS_BACKSTAGE** cung cấp quy trình tự phục vụ có thể lặp lại, dễ quan sát, an toàn và nhất quán với Software Catalog.

## Tài liệu tham khảo

- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage — Adding Templates](https://backstage.io/docs/features/software-templates/adding-templates/)
- [Backstage — Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-tasks-parameters-steps-and-actions/)
