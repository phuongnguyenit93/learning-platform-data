# Vai trò của Software Templates trong quy trình tự phục vụ

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích Software Templates (Scaffolder) giúp biến quy trình khởi tạo phần mềm thành trải nghiệm tự phục vụ như thế nào.
- Phân biệt Template entity trong Software Catalog với Scaffolder frontend, backend và các action.
- Mô tả vòng đời từ khám phá template, nhập tham số, review, thực thi task đến publish repository và đăng ký Component.
- Đọc cấu trúc template.yaml: metadata, spec.parameters, spec.steps và spec.output.
- Thiết kế form theo JSON Schema, field picker, validation và bước nhập có điều kiện.
- Kết hợp built-in actions, SCM integrations, secrets và custom actions.
- Kiểm soát quyền, theo dõi task, xử lý lỗi, kiểm thử và quản trị template trong môi trường doanh nghiệp.

## 1. Vì sao developer portal cần Software Templates?

Khi một nhóm phát triển tạo service mới, họ thường phải lặp lại nhiều công việc: tạo repository, dựng cấu trúc source code, thêm pipeline, thiết lập kiểm thử, cấu hình container, viết metadata Catalog, tạo tài liệu, khai báo owner và đăng ký hệ thống triển khai. Nếu mỗi nhóm tự làm theo cách riêng, chất lượng và mức độ tuân thủ sẽ khác nhau; nếu phải nhờ nhóm nền tảng thực hiện từng yêu cầu, thời gian chờ tăng và nhóm nền tảng trở thành nút thắt.

**Software Templates** đưa quy trình khởi tạo đã được chuẩn hóa vào Backstage để lập trình viên tự thực hiện qua một biểu mẫu và một lần chạy có thể theo dõi. Thay vì đọc một tài liệu dài rồi tự ghép nhiều bước, người dùng chọn một mẫu phù hợp, cung cấp thông tin cần thiết và nhận kết quả như repository, pull request hoặc entity đã được đăng ký vào Catalog.

Trong module **DEVOPS_BACKSTAGE**, Software Templates là một phần quan trọng của trải nghiệm tự phục vụ cùng Software Catalog, metadata ownership và TechDocs. Một template tốt giúp nhóm nền tảng đóng gói cách làm đã được kiểm chứng thành quy trình có thể tái sử dụng, còn nhóm phát triển vẫn chủ động khởi tạo phần mềm theo nhu cầu.

Các lợi ích chính:

| Giá trị | Ý nghĩa trong quy trình |
| --- | --- |
| **Giảm thời gian khởi tạo** | Tạo repository và cấu trúc dự án theo một quy trình có sẵn |
| **Chuẩn hóa** | Mọi service mới có sẵn metadata, kiểm thử, pipeline và tài liệu cơ bản |
| **Tự phục vụ** | Lập trình viên có thể tạo tài nguyên mà không cần yêu cầu thủ công cho từng bước |
| **Giảm sai sót** | Form kiểm tra dữ liệu đầu vào và action thực hiện các bước theo thứ tự |
| **Governance by default** | Owner, lifecycle, repository policy, security defaults và TechDocs có thể được đưa vào skeleton |
| **Khả năng truy vết** | Mỗi lần chạy là một task có trạng thái và log |

Template không tự động làm cho một quy trình trở nên đúng. Nhóm nền tảng vẫn phải thiết kế skeleton, chọn action đáng tin cậy, kiểm soát credential, duy trì template và kiểm tra kết quả sau khi tạo.

## 2. Software Templates gồm những thành phần nào?

Software Templates thường được gọi là **Scaffolder**. Cần phân biệt bốn thành phần:

| Thành phần | Vai trò |
| --- | --- |
| **Template entity** | Bản mô tả quy trình, được lưu trong Software Catalog với kind Template |
| **Scaffolder frontend** | Hiển thị danh sách template, form nhập liệu, trang review, trạng thái chạy và kết quả |
| **Scaffolder backend** | Tạo task, quản lý workspace, thực thi các action và lưu trạng thái/log |
| **Scaffolder action** | Một thao tác có tên và input/output schema, ví dụ fetch source, publish Git hoặc đăng ký Catalog entity |

Một template không phải là một script shell đơn lẻ. Nó là một hợp đồng khai báo gồm metadata, input schema và chuỗi action. Backend chạy các action đã được cài đặt/đăng ký trong ứng dụng.

~~~mermaid
flowchart TD
    Dev[Developer] --> UI[Scaffolder UI /create]
    UI --> Cat[(Software Catalog)]
    Cat --> T[Template entity]
    UI -->|Parameters + secrets| API[Scaffolder Backend]
    API --> Task[Task / Workspace]
    Task --> A1[Fetch template files]
    A1 --> A2[Render variables]
    A2 --> A3[Publish to SCM]
    A3 --> A4[Register in Catalog]
    A4 --> Out[Task output / links]
    Out --> Repo[Git repository]
    Out --> Entity[Component in Catalog]
~~~

Catalog lưu và phân phối định nghĩa template. Scaffolder backend thực thi định nghĩa đó. Việc một Template entity xuất hiện trong Catalog không có nghĩa task của nó đã chạy; và task chạy thành công cũng không tự đảm bảo mọi tài nguyên bên ngoài đã được cấu hình đúng nếu action chỉ hoàn thành một phần công việc.

## 3. Template là một entity trong Software Catalog

Template được lưu trong Catalog với kind **Template**. Tệp mô tả thường có tên **template.yaml** và dùng API version **scaffolder.backstage.io/v1beta3**.

Ví dụ cấu trúc tối thiểu:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: node-service
  title: Node.js Service
  description: Tạo service Node.js theo tiêu chuẩn của tổ chức
  tags:
    - nodejs
    - service
spec:
  owner: group:default/platform-team
  type: service
  parameters: []
  steps: []
~~~

Các trường quan trọng:

- **metadata.name:** định danh Template entity trong Catalog.
- **metadata.title:** tên dễ đọc hiển thị cho người dùng.
- **metadata.description:** giải thích template tạo ra gì và khi nào nên dùng.
- **metadata.tags:** hỗ trợ tìm kiếm/phân loại template.
- **spec.owner:** nhóm chịu trách nhiệm duy trì template.
- **spec.type:** loại template, ví dụ service, website hoặc loại do tổ chức quy ước.
- **spec.parameters:** các bước form và schema của dữ liệu đầu vào.
- **spec.steps:** các action backend được thực thi.
- **spec.output:** liên kết và thông tin hiển thị sau khi task hoàn tất.

**spec.owner** rất quan trọng trong vận hành. Khi một template lỗi do skeleton cũ, action không còn tồn tại hoặc quy tắc publish thay đổi, người dùng cần biết nhóm nào chịu trách nhiệm cập nhật.

### 3.1. Đưa template vào Catalog

Có thể lưu template trong một repository tập trung và đăng ký template.yaml qua Catalog location:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/platform-templates/blob/main/templates/node-service/template.yaml
      rules:
        - allow: [Template]
~~~

Rule **allow: [Template]** cho phép Catalog nhận entity Template từ location này. Nếu rule của tổ chức không cho phép kind Template, file vẫn có thể tồn tại trong Git nhưng không xuất hiện trong danh sách template của Scaffolder.

Một số cách đưa template vào Catalog:

- Static location trong app-config.yaml.
- Đăng ký location qua Catalog Import.
- Discovery provider hoặc integration chuyên dụng để tìm template theo quy ước của tổ chức.

Sau khi thêm hoặc sửa template ở location, Catalog cần refresh location để nạp phiên bản mới. Nếu UI vẫn hiển thị form cũ, hãy kiểm tra trạng thái refresh và processing của location.

### 3.2. Tách template definition và skeleton

Một cấu trúc repository thường gặp:

~~~text
platform-templates/
└── templates/
    └── node-service/
        ├── template.yaml
        └── skeleton/
            ├── catalog-info.yaml
            ├── package.json
            ├── src/
            │   └── index.ts
            ├── tests/
            ├── Dockerfile
            ├── .github/
            │   └── workflows/
            │       └── ci.yaml
            └── mkdocs.yml
~~~

**template.yaml** mô tả form và hành động; **skeleton/** chứa các file sẽ được sao chép/render để tạo dự án. Tách hai phần giúp nhóm nền tảng cập nhật form và code mẫu có chủ đích, đồng thời review thay đổi trong Git.

## 4. Quy trình tự phục vụ từ góc nhìn người dùng

Trải nghiệm cơ bản ở **/create** thường gồm các bước:

1. **Discover:** người dùng mở danh sách template, tìm theo tên/tag/loại và đọc mô tả.
2. **Choose:** chọn template phù hợp với loại service hoặc use case.
3. **Fill in:** nhập các tham số theo wizard, ví dụ tên service, owner, mô tả, repository, ngôn ngữ hoặc môi trường.
4. **Review:** kiểm tra lại thông tin trước khi chạy.
5. **Create:** frontend gửi yêu cầu tạo task tới Scaffolder backend.
6. **Execute:** backend chạy các action theo thứ tự và hiển thị tiến độ/log.
7. **Result:** trang hoàn tất cung cấp link tới repository, entity Catalog hoặc tài nguyên được tạo.
8. **Operate:** nhóm phát triển tiếp tục làm việc trên repository và các công cụ DevOps đã được thiết lập.

~~~mermaid
flowchart LR
    A[Chọn template] --> B[Nhập parameters]
    B --> C[Review]
    C --> D{Xác nhận?}
    D -->|Quay lại| B
    D -->|Create| E[Tạo task]
    E --> F[Chạy các actions]
    F --> G{Task status}
    G -->|Completed| H[Repository + Catalog links]
    G -->|Failed| I[Xem log / sửa / chạy lại]
    G -->|Cancelled| J[Kiểm tra side effects đã hoàn thành]
~~~

Review page giúp phát hiện sai tên repository, owner hoặc cấu hình trước khi có side effect. Tuy nhiên, review không thay thế validation ở backend: request có thể được gửi trực tiếp qua API, nên backend vẫn phải xác thực input và quyền.

## 5. spec.parameters: thiết kế form có kiểm tra

**spec.parameters** mô tả các trường người dùng nhập. Mỗi phần tử trong mảng là một bước của wizard và dùng JSON Schema để xác định kiểu dữ liệu, trường bắt buộc, enum, giới hạn và cấu trúc lồng nhau.

Ví dụ:

~~~yaml
spec:
  parameters:
    - title: Thông tin service
      description: Khai báo danh tính và trách nhiệm của service
      required:
        - name
        - owner
      properties:
        name:
          title: Tên service
          type: string
          minLength: 3
          maxLength: 40
          pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
          description: Tên duy nhất, dùng chữ thường và dấu gạch ngang
        description:
          title: Mô tả
          type: string
          maxLength: 200
        owner:
          title: Nhóm sở hữu
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group
    - title: Công nghệ và repository
      required:
        - language
        - repoUrl
      properties:
        language:
          title: Ngôn ngữ
          type: string
          enum:
            - TypeScript
            - Java
            - Go
        repoUrl:
          title: Repository
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
~~~

Ở đây, người dùng không phải tự gõ entity reference cho owner hoặc đoán định dạng repository URL. **OwnerPicker** cho phép chọn Group từ Catalog; **RepoUrlPicker** giúp chọn SCM host và repository location được hỗ trợ.

### 5.1. Một bước form hay nhiều bước?

Có thể khai báo một object lớn trong một form hoặc nhiều phần tử trong parameters để chia wizard thành các bước.

Nên tách form khi:

- Có các nhóm thông tin khác nhau như service metadata, repository và deployment.
- Người dùng cần hiểu mục đích từng phần trước khi nhập.
- Một số trường chỉ cần xuất hiện khi chọn một tùy chọn cụ thể.
- Form quá dài và khó review.

Không nên chia quá nhiều bước nhỏ khiến người dùng phải liên tục bấm Next/Back. Mỗi bước nên có một mục đích rõ ràng.

### 5.2. Dùng ui:field và ui:options

JSON Schema mô tả dữ liệu; các thuộc tính **ui:*** điều khiển cách form hiển thị.

| Field extension | Công dụng |
| --- | --- |
| **OwnerPicker** | Chọn User hoặc Group từ Catalog |
| **RepoUrlPicker** | Chọn host, owner/project và repository |
| **RepoBranchPicker** | Chọn branch từ repository |
| **EntityPicker** | Chọn entity theo kind/filter |
| **Secret** | Nhập giá trị nhạy cảm dưới dạng secret field |

Field extension có thể được giới hạn bằng ui:options. Ví dụ RepoUrlPicker có thể dùng allowedHosts, allowedOwners và allowedRepos để giới hạn đích publish. Các host được cho phép cần tương ứng với SCM integrations đã cấu hình trong ứng dụng.

### 5.3. Hiển thị bước nhập có điều kiện

Khi người dùng chọn cloud provider, form có thể hiển thị phần cấu hình riêng cho provider đó:

~~~yaml
spec:
  parameters:
    - title: Chọn nền tảng
      required:
        - cloudProvider
      properties:
        cloudProvider:
          type: string
          enum: [AWS, GCP, Azure]

    - title: Cấu hình AWS
      when: ${{ parameters.cloudProvider === 'AWS' }}
      properties:
        awsRegion:
          type: string
          title: AWS Region

    - title: Cấu hình GCP
      when: ${{ parameters.cloudProvider === 'GCP' }}
      properties:
        gcpProjectId:
          type: string
          title: GCP Project ID

    - title: Cấu hình Azure
      when: ${{ parameters.cloudProvider === 'Azure' }}
      properties:
        azureSubscriptionId:
          type: string
          title: Azure Subscription ID
~~~

**when** điều khiển việc hiển thị và validation của các parameter steps. Nó khác với **if** trong spec.steps: when quyết định người dùng nhìn thấy bước form nào; if quyết định backend có thực thi một action step hay không.

Các trường dùng trong when cần được kiểm tra ở bước không điều kiện trước đó. Nếu trường quyết định nhánh chưa được validation, người dùng có thể bỏ qua một bước cấu hình mà backend cần.

### 5.4. Validation và trải nghiệm form

JSON Schema hỗ trợ các ràng buộc như:

- **required:** bắt buộc nhập.
- **type:** kiểu string, number, boolean, array hoặc object.
- **enum:** danh sách giá trị được phép.
- **minLength, maxLength, pattern:** giới hạn chuỗi.
- **minimum, maximum:** giới hạn số.
- **items:** schema cho từng phần tử mảng.

Validation giúp giảm lỗi do người dùng nhập, nhưng action vẫn cần kiểm tra điều kiện nghiệp vụ trước khi gọi hệ thống ngoài. Ví dụ, pattern có thể bảo đảm tên repository đúng cú pháp, nhưng không chứng minh repository đó chưa tồn tại hoặc người dùng có quyền tạo nó.

## 6. spec.steps: biến input thành một quy trình thực thi

**spec.steps** là danh sách action chạy theo thứ tự trong Scaffolder backend. Mỗi step thường có:

- **id:** định danh step duy nhất trong template.
- **name:** tên hiển thị cho người dùng.
- **action:** ID của action đã đăng ký trong backend.
- **input:** dữ liệu truyền vào action.
- **if:** điều kiện bỏ qua hoặc thực hiện step.
- **each:** lặp một step trên danh sách phần tử.

Ví dụ:

~~~yaml
spec:
  steps:
    - id: fetchBase
      name: Lấy skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          description: ${{ parameters.description }}
          owner: ${{ parameters.owner }}

    - id: publish
      name: Tạo repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        description: ${{ parameters.description }}

    - id: register
      name: Đăng ký Catalog
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml
~~~

Step đầu render skeleton vào task workspace. Step publish lấy các file đã render trong workspace để tạo repository. Step thứ ba dùng output của step publish để đăng ký Component. Việc nối output giúp template mô tả một quy trình có dữ liệu đi xuyên suốt, không cần người dùng sao chép URL thủ công giữa các màn hình.

### 6.1. Các context biểu thức thường dùng

Scaffolder dùng biểu thức **${{ ... }}** trong template:

| Context | Mục đích | Ví dụ |
| --- | --- | --- |
| **parameters** | Giá trị người dùng nhập | ${{ parameters.name }} |
| **steps** | Output từ action đã chạy | ${{ steps.publish.output.remoteUrl }} |
| **secrets** | Secret được truyền cho task | ${{ secrets.apiToken }} |
| **environment.parameters** | Giá trị mặc định do môi trường cấp | ${{ environment.parameters.region }} |
| **environment.secrets** | Secret cấu hình tập trung ở backend | ${{ environment.secrets.GITHUB_TOKEN }} |
| **each** | Giá trị hiện tại trong step có each | ${{ each.value }} |

Trong action fetch:template, dữ liệu đưa vào values được dùng để render file skeleton. Không phải mọi context đều có mặt ở mọi vị trí; hãy dùng đúng context mà action/template hỗ trợ.

### 6.2. Điều kiện thực thi và lặp step

Ví dụ chỉ chạy bước deploy khi người dùng chọn bật deployment:

~~~yaml
steps:
  - id: deploy
    name: Deploy service
    if: ${{ parameters.enableDeployment }}
    action: acme:deployService
    input:
      componentName: ${{ parameters.name }}
      environment: ${{ parameters.environment }}
~~~

Với each, cùng một action có thể chạy cho nhiều phần tử:

~~~yaml
steps:
  - id: createDocs
    name: Tạo tài liệu cho từng module
    each: ${{ parameters.modules }}
    action: acme:createModuleDocs
    input:
      moduleName: ${{ each.value }}
~~~

Không dùng each để tạo một chuỗi side effect lớn mà không có kiểm soát. Hãy cân nhắc giới hạn số phần tử, khả năng retry và cách xử lý khi một phần tử thất bại.

### 6.3. Đặt tên step/action dễ tham chiếu

ID của step được dùng trong biểu thức output. Khi đặt tên step hoặc custom action được tham chiếu trong biểu thức, nên dùng camelCase. Dấu gạch ngang trong một step ID có thể bị parser hiểu như phép trừ khi dùng cú pháp dấu chấm; nếu cần giữ tên có dấu gạch ngang, dùng bracket notation, ví dụ **steps['my-step'].output.value**.

## 7. Built-in actions và custom actions

Scaffolder backend cung cấp các action cho những công việc phổ biến:

| Nhóm | Action thường gặp | Vai trò |
| --- | --- | --- |
| Fetch | **fetch:template**, **fetch:plain** | Lấy skeleton, render biến hoặc sao chép file |
| Publish SCM | **publish:github**, **publish:gitlab** và action tương ứng provider khác | Tạo repository hoặc publish nội dung |
| Pull/Merge request | Action của SCM module | Mở pull request/merge request theo provider |
| Catalog | **catalog:register** | Đăng ký entity mới vào Software Catalog |
| Debug/utility | **debug:log** và các action tiện ích | Phục vụ kiểm tra hoặc tác vụ hỗ trợ |
| Infrastructure/Cloud | Action từ module tích hợp hoặc plugin nội bộ | Tạo tài nguyên, gọi API cloud/CI/CD |

Một số SCM actions nằm trong các package module riêng như:

- GitHub: **@backstage/plugin-scaffolder-backend-module-github**.
- GitLab: **@backstage/plugin-scaffolder-backend-module-gitlab**.
- Azure DevOps: **@backstage/plugin-scaffolder-backend-module-azure**.
- Bitbucket Cloud và Bitbucket Server: module tương ứng.

Action module phải được cài vào backend và đăng ký khi khởi động. Chỉ viết action publish:github trong YAML chưa đủ nếu backend chưa cài/đăng ký action đó.

Ví dụ đăng ký module GitHub trong New Backend System:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend-module-github'));

backend.start();
~~~

Module GitHub bổ sung các action SCM tương ứng vào Scaffolder backend. Các action của provider khác cần cài và đăng ký module riêng theo hướng dẫn của package.

### 7.1. Khi nào cần custom action?

Tạo custom action khi quy trình cần:

- Gọi API nội bộ chưa có action tương ứng.
- Tạo cấu hình trên nền tảng triển khai hoặc hệ thống quản trị.
- Áp dụng logic chuẩn hóa đặc thù của tổ chức.
- Tích hợp một bước kiểm tra chất lượng hoặc security gate.
- Ghi nhận dữ liệu vào hệ thống khác sau khi repository được publish.

Custom action nên khai báo input/output schema, mô tả rõ side effect và xử lý lỗi có thể hiểu được. Không nên tạo một action tổng quát nhận shell command tùy ý từ template; cách đó biến template thành cơ chế thực thi mã không được kiểm soát.

### 7.2. Action cần có tính idempotent

Task có thể được retry hoặc phục hồi sau sự cố. Một action có thể đã hoàn tất side effect ở hệ thống ngoài nhưng chưa được ghi nhận là hoàn tất trong task. Khi chạy lại, action có thể được gọi lần nữa.

Vì vậy, custom action nên:

- Dùng idempotency key hoặc định danh tài nguyên ổn định.
- Kiểm tra tài nguyên đã tồn tại trước khi tạo.
- Phân biệt create/update/reconcile.
- Không tạo duplicate repository, namespace hoặc deployment khi retry.
- Ghi lại kết quả đủ để step tiếp theo tiếp tục an toàn.

## 8. Ví dụ end-to-end: tạo một backend service

Giả sử nhóm nền tảng cung cấp template tạo Node.js service với các yêu cầu:

1. Người dùng nhập tên, mô tả và owner.
2. Chọn GitHub repository.
3. Backstage render skeleton.
4. Tạo repository private.
5. Đăng ký catalog-info.yaml vào Catalog.
6. Trả link repository và entity Catalog.

### 8.1. Template definition

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: node-backend-service
  title: Node.js Backend Service
  description: Tạo backend service theo tiêu chuẩn nền tảng
  tags:
    - nodejs
    - backend
    - golden-path
spec:
  owner: group:default/platform-team
  type: service

  parameters:
    - title: Service metadata
      required:
        - name
        - owner
      properties:
        name:
          title: Service name
          type: string
          minLength: 3
          maxLength: 40
          pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
        description:
          title: Description
          type: string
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
      name: Render service skeleton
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
        repoVisibility: private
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
~~~

Ví dụ này cần backend đã đăng ký fetch:template, publish:github và catalog:register; GitHub integration cũng phải được cấu hình với quyền phù hợp. Tên action, input và output cần khớp phiên bản module đã cài.

### 8.2. Skeleton file

Tệp skeleton/catalog-info.yaml:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: ${{ values.description }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
~~~

Tệp này được render khi fetch:template chạy. Các giá trị parameters phải được chuyển vào input.values; trong skeleton, dùng context values.

### 8.3. Kết quả người dùng nhận được

Sau khi task hoàn tất:

- Repository đã được tạo trên GitHub.
- Các file skeleton đã được render theo input.
- catalog-info.yaml chứa tên và owner đã chọn.
- Catalog register action trả về entity reference.
- Trang kết quả hiển thị link repository và link mở Component trong Catalog.

Từ đó, người dùng tiếp tục làm việc trong repository mới. Pipeline, TechDocs hoặc plugin CI/CD có thể hoạt động theo cấu hình đã được đưa sẵn vào skeleton.

## 9. Secrets, credential và quyền truy cập

Template có thể cần token để gọi SCM, registry, cloud hoặc hệ thống nội bộ. Không nên đưa secret vào các parameter thông thường hoặc ghi nó vào file được publish.

### 9.1. Secret do người dùng nhập

Có thể dùng field Secret:

~~~yaml
parameters:
  - title: Registry credentials
    required:
      - registryToken
    properties:
      registryToken:
        title: Registry token
        type: string
        ui:field: Secret

steps:
  - id: publishImage
    action: acme:publishImage
    input:
      token: ${{ secrets.registryToken }}
~~~

Secret được tham chiếu qua secrets.*, không phải parameters.*. Secret field giúp tránh hiển thị giá trị dưới dạng văn bản thường trên form; backend action mới là nơi sử dụng credential.

### 9.2. Secret cấu hình tập trung

Với credential dùng chung của service, có thể cấu hình scaffolder.defaultEnvironment:

~~~yaml
scaffolder:
  defaultEnvironment:
    parameters:
      organizationName: acme
      defaultRegistry: registry.acme.example
    secrets:
      GITHUB_TOKEN: ${GITHUB_TOKEN}
      REGISTRY_TOKEN: ${REGISTRY_TOKEN}
~~~

Template đọc:

~~~yaml
steps:
  - id: publish
    action: acme:publishPackage
    input:
      registry: ${{ environment.parameters.defaultRegistry }}
      token: ${{ environment.secrets.REGISTRY_TOKEN }}
~~~

Default parameters được tách khỏi input của người dùng để tránh xung đột tên. Default secrets chỉ có trong lúc action backend thực thi; chúng không xuất hiện trong frontend form. Backstage tự động che secret trong log theo cơ chế hỗ trợ, nhưng action vẫn phải tránh ghi token vào output, file hoặc thông báo lỗi.

### 9.3. Phân biệt service credential và user credential

Một template có thể publish bằng credential của Backstage integration hoặc credential do người dùng đang đăng nhập cung cấp. Lựa chọn này ảnh hưởng tới audit và quyền sở hữu repository.

| Cách dùng | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| **Integration/service credential** | Tác vụ chạy bằng quyền của service hoặc App installation | Nhóm nền tảng quản lý repository theo chính sách tập trung |
| **User-provided SCM credential** | Tác vụ chạy bằng quyền người dùng đã đăng nhập | Tổ chức muốn repository được tạo theo quyền và danh tính cá nhân |

Backstage hỗ trợ cấu hình **scaffolder.requireScmUserCredentials: true** để một số built-in SCM actions yêu cầu token do người dùng cung cấp. Tùy chọn này áp dụng cho các action được hỗ trợ; không tự động bao phủ mọi custom action hoặc mọi SCM reader.

### 9.4. Không nhầm secret với permission

Có token không có nghĩa người dùng được phép chạy mọi template. Permission policy quyết định người dùng có thể tạo task, đọc template/parameter/step hoặc thực thi action nào. SCM/Cloud provider tiếp tục kiểm tra quyền của credential khi action gọi API bên ngoài.

## 10. Bảo vệ template và action bằng Permission Framework

Scaffolder tích hợp với Backstage Permission Framework. Có thể kiểm soát nhiều cấp:

| Permission scope | Điều cần kiểm soát |
| --- | --- |
| Task creation | Ai được phép khởi chạy template |
| Task read/list | Ai được xem task, log và event của task |
| Task cancel/retry | Ai được hủy hoặc chạy lại task |
| Template parameter read | Ai được xem các trường input |
| Template step read | Ai được xem các bước thực thi |
| Action execute | Ai được gọi action cụ thể |
| Template dry run | Ai được gửi inline template để thử nghiệm |

Có thể gắn tag vào parameter hoặc step:

~~~yaml
parameters:
  - title: Thông tin chung
    properties:
      name:
        type: string

  - title: Cấu hình nhạy cảm
    backstage:permissions:
      tags:
        - restricted
    properties:
      productionAccount:
        type: string

steps:
  - id: deployProduction
    name: Deploy production
    action: acme:deployProduction
    backstage:permissions:
      tags:
        - restricted
    input:
      account: ${{ parameters.productionAccount }}
~~~

Policy có thể dùng templateParameterReadPermission và templateStepReadPermission để giới hạn nội dung mang tag restricted; dùng actionExecutePermission để giới hạn action nhạy cảm. Các permission cụ thể và helper condition có thể nằm trong API /alpha, vì vậy cần đối chiếu package version đang dùng.

Không chỉ kiểm soát việc người dùng thấy nút Create. Hãy giới hạn cả:

- Nguồn được phép đưa Template entity vào Catalog.
- Người được xem template và các parameter/step nhạy cảm.
- Người được tạo task, đọc log hoặc cancel/retry task.
- Action nào được thực thi và input nào được phép truyền vào action.
- Credential mà action sử dụng và tài nguyên bên ngoài nó có thể thay đổi.

Template là một dạng workflow có khả năng tạo side effect. Chỉ nên nạp template từ nguồn được review và do nhóm có trách nhiệm sở hữu.

## 11. Theo dõi task, xử lý lỗi và retry

Mỗi lần chạy template tạo một task riêng với ID duy nhất. Frontend hiển thị trạng thái và log của từng step. Người dùng có thể mở Task List để xem các lần chạy trước.

Một task thường đi qua các trạng thái:

- **open:** task đã được tạo và chờ worker xử lý.
- **processing:** worker đang thực thi.
- **completed:** tất cả bước cần thiết hoàn tất.
- **failed:** một bước thất bại và task dừng.
- **cancelled:** task bị hủy.

Task events/logs giúp xác định action nào chạy thành công và action nào gây lỗi. Khi hủy task, Scaffolder gửi abort signal; các bước tiếp theo sẽ không chạy. Step hiện tại chỉ dừng ngay nếu action hỗ trợ hủy.

### 11.1. Cách điều tra một task thất bại

1. Mở task detail và xác định step cuối cùng chạy.
2. Đọc input/output/log của action bị lỗi, che thông tin bí mật.
3. Xác định lỗi đến từ template expression, input validation, backend action hay hệ thống ngoài.
4. Kiểm tra side effect đã xảy ra chưa, ví dụ repository đã được tạo nhưng Catalog register thất bại.
5. Sửa dữ liệu nguồn hoặc template/action rồi chạy lại theo quy trình.

Không nên retry mù quáng khi chưa biết action trước đó đã tạo tài nguyên gì. Nếu publish repository thành công nhưng register entity thất bại, lần chạy lại có thể gặp lỗi repository đã tồn tại.

### 11.2. Start Over và retry

Trang Task List có thể cung cấp hành động Start Over. Nó tạo một task mới với tham số từ lần chạy cũ để người dùng xem lại và chỉnh sửa trước khi chạy. Đây không phải là rollback tự động các side effect đã xảy ra ở task cũ.

Với task recovery, Scaffolder có thể khôi phục task đang chạy sau khi worker restart/crash nếu đã bật cấu hình. Khi bật recovery, các step đã hoàn tất có thể được bỏ qua và task tiếp tục từ step chưa hoàn tất. Vì action có thể chạy lại trong một số tình huống, custom action cần idempotent.

Ví dụ cấu hình:

~~~yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout:
      seconds: 30
~~~

Task recovery và workspace serialization là hai cấu hình liên quan nhưng khác nhau. Nếu task cần giữ filesystem workspace qua lần restart, phải cấu hình workspace provider phù hợp; chỉ bật taskRecovery.enabled không tự động lưu workspace.

## 12. Kiểm thử template trước khi đưa vào sử dụng

Template là quy trình có thể tạo repository, thay đổi cấu hình và gọi hệ thống bên ngoài. Nên kiểm tra form và action trước khi công bố rộng rãi.

### 12.1. Template Editor

Scaffolder có Template Editor tại đường dẫn mặc định **/create/edit**. Công cụ hỗ trợ:

- Nạp thư mục template local để chỉnh sửa và preview.
- Thử form bằng dữ liệu mẫu hoặc template trong Catalog.
- Xem các custom field extension đã cài.
- Chạy dry-run và xem file kết quả cùng log của action.

Các thay đổi trên form editor không tự lưu ngược vào template trong Catalog; cần cập nhật file nguồn sau khi thử nghiệm.

### 12.2. Kiểm tra theo lớp

| Lớp | Kiểm tra |
| --- | --- |
| Metadata | Template entity hợp lệ, có owner và mô tả rõ |
| Parameters | Required, type, enum, pattern, conditional steps và field picker |
| Rendering | File skeleton được render đúng, không còn placeholder ngoài ý muốn |
| Actions | Action ID đã đăng ký, input/output đúng schema |
| SCM | Host, owner, repository visibility và credential hợp lệ |
| Catalog | catalog-info.yaml hợp lệ và register action trả entity ref |
| Permissions | User phù hợp được phép chạy; user không phù hợp bị từ chối |
| Failure path | Lỗi giữa chừng có log rõ và không tạo duplicate khi retry |
| Secrets | Không xuất hiện trong frontend, output, repository hoặc log |

### 12.3. Kiểm thử custom actions

Custom action nên có test cho:

- Input hợp lệ và input sai.
- Credential thiếu/hết hạn hoặc không đủ quyền.
- API ngoài trả lỗi, timeout hoặc rate limit.
- Side effect thành công nhưng bước lưu kết quả thất bại.
- Retry và gọi action nhiều lần.
- Hủy task khi action đang chạy, nếu action hỗ trợ abort signal.
- Output có đúng schema và không chứa secret.

## 13. Quản trị Software Templates trong doanh nghiệp

Khi số lượng template tăng, nhóm nền tảng cần quản lý chúng như sản phẩm nội bộ:

### 13.1. Phân loại template

- **Golden path:** quy trình khuyến nghị cho phần lớn service mới.
- **Specialized path:** template cho workload đặc thù như worker, frontend, data pipeline hoặc event consumer.
- **Migration/update template:** cập nhật cấu hình hoặc chuẩn chung cho repository hiện có.
- **Operational template:** thực hiện một tác vụ vận hành có kiểm soát.

spec.type và tags nên phản ánh đúng mục đích để người dùng tìm thấy mẫu phù hợp.

### 13.2. Ownership và vòng đời

Mỗi template cần có owner rõ ràng, repository nguồn, cách báo lỗi và người chịu trách nhiệm nâng cấp. Khi chuẩn mới thay đổi, nhóm owner cần quyết định template nào được cập nhật, template nào giữ lại để tương thích và template nào ngừng cung cấp.

Không nên để template không còn người duy trì tiếp tục tạo ra service theo chuẩn cũ. Hãy mô tả trạng thái hỗ trợ và hướng dẫn người dùng chuyển sang template thay thế.

### 13.3. Theo dõi hiệu quả

Có thể theo dõi:

- Số lần mỗi template được chạy.
- Tỷ lệ task completed/failed/cancelled.
- Các step thường xuyên thất bại.
- Thời gian từ lúc tạo task đến lúc hoàn tất.
- Số repository/Component được tạo.
- Tỷ lệ service mới có owner, TechDocs, CI và metadata đầy đủ.
- Số lần người dùng cần hỗ trợ thủ công sau khi chạy template.

Scaffolder audit events có thể giúp ghi nhận thao tác lấy template, lấy danh sách action, tạo/list/get/cancel/retry task, stream log và thực thi task. Dữ liệu audit hỗ trợ điều tra và đo lường việc sử dụng; cần tuân theo chính sách lưu trữ và bảo vệ thông tin của tổ chức.

## 14. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| Template không xuất hiện ở /create | Location chưa được đăng ký/refresh hoặc Catalog rule không cho phép Template | Kiểm tra location, rule và processing status |
| Template hiển thị phiên bản cũ | Location chưa refresh sau khi sửa file | Refresh location và kiểm tra entity mới |
| Form không hiển thị field | Sai JSON Schema, properties, required hoặc custom field chưa đăng ký | Kiểm tra template schema và field extension |
| Repo picker không có host | SCM integration chưa khai báo hoặc allowedHosts sai | So khớp integrations.* với ui:options |
| Step không chạy | if false, action ID chưa đăng ký hoặc step trước thất bại | Kiểm tra task event và action registry |
| Không đọc được parameter | Sai context hoặc field bị ẩn bởi when | Kiểm tra parameters, secrets, environment và điều kiện |
| Publish thất bại | Token thiếu quyền, host sai hoặc repository đã tồn tại | Kiểm tra SCM integration/credential và trạng thái repository |
| Catalog register thất bại | URL nội dung hoặc catalogInfoPath sai | Kiểm tra publish output và file metadata |
| Task chạy lại tạo tài nguyên trùng | Action không idempotent | Kiểm tra tài nguyên đã tồn tại và thiết kế retry |
| Secret xuất hiện trong log/file | Action ghi giá trị nhạy cảm ra output hoặc workspace | Sửa action, giảm log và xoay vòng secret nếu đã lộ |
| Người dùng không xem được task | Permission task read/list hạn chế theo owner | Kiểm tra policy và task ownership |

## 15. Quy trình xây dựng một golden path

Có thể dùng trình tự sau khi nhóm nền tảng xây dựng template mới:

1. **Chọn use case:** xác định loại service hoặc tài nguyên mà template sẽ tạo.
2. **Xác định tiêu chuẩn:** thống nhất naming, owner, lifecycle, repository layout, CI, security và TechDocs.
3. **Chuẩn bị skeleton:** tạo các file và cấu hình mẫu có thể tái sử dụng.
4. **Thiết kế parameters:** chỉ hỏi người dùng thông tin thực sự cần quyết định; tự cấp giá trị mặc định cho cấu hình tổ chức.
5. **Thiết kế steps:** chia action theo các bước có thể quan sát, retry và kiểm tra.
6. **Chọn credential:** xác định tác vụ dùng integration/service identity hay user-provided credential.
7. **Đặt permission:** giới hạn ai được dùng template, xem input nhạy cảm và chạy action có side effect.
8. **Dry-run và kiểm thử:** thử form, file render, publish/register, lỗi và retry.
9. **Đăng ký Catalog:** thêm location, kiểm tra owner và mô tả.
10. **Theo dõi sau phát hành:** đo task success/failure, lấy phản hồi và cập nhật template theo chuẩn nền tảng.

Golden path không phải là một template có thật nhiều bước. Nó là quy trình ngắn nhất vẫn tạo ra kết quả an toàn, có thể vận hành và phù hợp với chuẩn chung.

## 16. Bài tập thực hành

### Bài tập A — Phân tích vòng đời tự phục vụ

Một kỹ sư cần tạo orders-api. Portal có template Node.js service.

Yêu cầu:

1. Mô tả các bước người dùng trải qua từ /create đến trang kết quả.
2. Phân biệt công việc của Catalog, Scaffolder frontend và Scaffolder backend.
3. Xác định lúc nào repository được tạo và lúc nào Component xuất hiện trong Catalog.
4. Nếu publish thành công nhưng register thất bại, cần điều tra ở đâu?

### Bài tập B — Thiết kế parameters và steps

Thiết kế template tạo backend service với các input:

- Tên service và mô tả.
- Owner là Group.
- Ngôn ngữ: Java hoặc TypeScript.
- Repository URL.
- Có triển khai staging hay không.

Yêu cầu:

1. Viết spec.parameters với JSON Schema.
2. Dùng OwnerPicker và RepoUrlPicker.
3. Dùng when để chỉ hiển thị cấu hình bổ sung khi chọn Java.
4. Dùng if để bỏ qua step deploy khi người dùng không chọn staging.
5. Viết spec.steps gồm fetch, publish và register.

### Bài tập C — Quản lý secret và credential

Một template cần tạo repository và đẩy image lên registry nội bộ.

Yêu cầu:

1. Phân biệt GitHub integration credential và registry secret.
2. Chọn secret nào do người dùng nhập, secret nào nên cấu hình tập trung.
3. Giải thích cách tham chiếu secrets.* và environment.secrets.*.
4. Nêu các vị trí không được ghi secret.
5. Đề xuất permission để chỉ nhóm Platform được chạy bước publish production.

### Bài tập D — Xử lý task thất bại

Một task đã tạo repository nhưng thất bại ở bước Catalog register. Người dùng chọn Start Over và task mới báo repository đã tồn tại.

Yêu cầu:

1. Giải thích vì sao Start Over tạo một task mới nhưng không rollback repository cũ.
2. Xác định output của bước publish có thể dùng để tiếp tục từ đâu.
3. Đề xuất cách làm action publish/register idempotent.
4. Nêu cách dùng task log để xác định side effect đã xảy ra.

### Bài tập E — Quản trị template

Nhóm nền tảng có 20 template, trong đó 5 template không còn người sở hữu và 3 template thường xuyên thất bại khi publish.

Yêu cầu:

1. Đề xuất metadata và ownership cần có cho mỗi template.
2. Xác định số liệu cần theo dõi.
3. Đề xuất quy trình deprecate hoặc thay thế template.
4. Giải thích vai trò của audit events trong điều tra sự cố và đánh giá mức độ sử dụng.

## 17. Ghi nhớ

Software Templates biến quy trình tạo phần mềm thành một dịch vụ tự phục vụ có thể lặp lại. **Template entity** mô tả quy trình trong Catalog; **parameters** tạo form có kiểm tra; **steps/actions** thực hiện công việc ở backend; **task** ghi nhận tiến trình và kết quả; **output** đưa người dùng tới repository và tài nguyên vừa tạo.

Giá trị của template nằm ở chuẩn hóa và khả năng vận hành lâu dài. Hãy thiết kế golden path với input tối thiểu, action có thể kiểm thử và retry an toàn, credential đúng phạm vi, permission rõ ràng, owner chịu trách nhiệm và task có log để điều tra. Khi được duy trì tốt, Software Templates giúp developer portal trở thành điểm khởi đầu thực sự cho công việc phát triển phần mềm.

## Tài liệu chính thức để đối chiếu

- [Software Templates Overview](https://backstage.io/docs/features/software-templates/)
- [Adding your own Templates](https://backstage.io/docs/features/software-templates/adding-templates/)
- [Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/)
- [Built-in Scaffolder Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/)
- [Scaffolder API](https://backstage.io/docs/features/software-templates/api/scaffolder/)
