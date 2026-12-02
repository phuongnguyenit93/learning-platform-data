# Sử dụng điều kiện, vòng lặp và kết quả bước trước

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả cách Scaffolder thực thi các step theo thứ tự và liên kết dữ liệu giữa chúng.
- Dùng biểu thức template để truyền parameters, secrets và output.
- Dùng `if` để quyết định step nào được chạy.
- Dùng `each` để lặp một action trên danh sách và xử lý output dạng mảng.
- Phân biệt `when` của form parameters với `if` của workflow steps.
- Dùng `failure()` và `always()` cho cleanup, audit và xử lý sau lỗi.
- Công bố kết quả có điều kiện qua `spec.output`.
- Thiết kế workflow có validation, idempotency và khả năng phục hồi.

## 1. Workflow Scaffolder là chuỗi bước có dữ liệu liên kết

Một Software Template thường làm nhiều việc để tạo ra kết quả hoàn chỉnh: lấy skeleton, render file, tạo repository, cấu hình webhook, đăng ký entity vào Catalog và có thể triển khai môi trường thử nghiệm. Các bước này có quan hệ phụ thuộc. Ví dụ, bước đăng ký Catalog cần URL repository do bước publish trả về; bước tạo webhook cần repository đã tồn tại.

Scaffolder mô tả chuỗi công việc trong `spec.steps`. Mỗi step gọi một action đã đăng ký ở backend, truyền input vào action và có thể nhận output để dùng ở các step sau.

| Cơ chế | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| `if` | Step này có được chạy không? | Chỉ deploy khi người dùng bật tùy chọn |
| `each` | Cần chạy action này bao nhiêu lần? | Tạo nhiều webhook từ danh sách |
| `steps.<id>.output` | Step trước đã tạo ra dữ liệu gì? | Lấy repository URL để đăng ký Catalog |

Các cơ chế này được kết hợp bằng biểu thức `${{ ... }}`. Chúng giúp workflow thích ứng với input, tránh lặp cấu hình và truyền kết quả giữa các action.

~~~mermaid
flowchart TD
    P[Parameters] --> F[Fetch skeleton]
    F --> R[Render files]
    R --> PUB[Publish repository]
    PUB --> REG[Register Catalog entity]
    PUB --> WH[Create webhooks with each]
    P --> COND{enableDeployment?}
    COND -->|Yes| DEP[Deploy service]
    COND -->|No| SKIP[Skip deployment]
    REG --> DONE[Template output]
    WH --> DONE
    DEP --> DONE
    SKIP --> DONE
~~~

Các step trong `spec.steps` được thực thi theo thứ tự khai báo. Một step chỉ có thể dùng output của step đã chạy trước nó. Nếu một step thất bại, các step thông thường phía sau sẽ bị bỏ qua; status-check functions ở phần sau là ngoại lệ có chủ đích.

## 2. Biểu thức template và các context

Scaffolder dùng cú pháp `${{ ... }}` để lấy dữ liệu và kết nối các phần của template. Biểu thức được đánh giá khi thực thi workflow; một số biểu thức trong `spec.parameters` được dùng khi frontend dựng form.

| Context | Nội dung | Ví dụ |
| --- | --- | --- |
| `parameters` | Giá trị người dùng nhập trong form | `${{ parameters.name }}` |
| `steps` | Output từ những step đã thực thi | `${{ steps.publish.output.remoteUrl }}` |
| `secrets` | Secret được cung cấp cho task | `${{ secrets.registryToken }}` |
| `environment.parameters` | Giá trị mặc định của môi trường Scaffolder | `${{ environment.parameters.region }}` |
| `environment.secrets` | Secret cấu hình tập trung ở backend | `${{ environment.secrets.GITHUB_TOKEN }}` |
| `each` | Giá trị của lượt lặp hiện tại | `${{ each.value }}` |

Ví dụ lấy input và truyền vào action:

~~~yaml
steps:
  - id: renderService
    name: Render service skeleton
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
        owner: ${{ parameters.owner }}
        description: ${{ parameters.description }}
~~~

Các giá trị từ form được tham chiếu qua `parameters`. Action nhận chúng trong `input`; với `fetch:template`, object `values` được đưa vào quá trình render skeleton.

### 2.1. Giữ nguyên kiểu dữ liệu

Khi toàn bộ giá trị YAML là một biểu thức `${{ ... }}`, Scaffolder giữ kiểu dữ liệu của kết quả. Boolean vẫn là boolean, array vẫn là array và object vẫn là object:

~~~yaml
input:
  enabled: ${{ parameters.enableMetrics }}
  replicas: ${{ parameters.replicas }}
  tags: ${{ parameters.tags }}
~~~

Nếu ghép biểu thức với văn bản khác, kết quả sẽ là chuỗi:

~~~yaml
input:
  imageTag: 'service-v${{ parameters.version }}'
~~~

Điểm này quan trọng với action nhận boolean, number, array hoặc object. Nếu action mong boolean nhưng template truyền chuỗi `"true"`, validation có thể thất bại hoặc logic bên trong action có thể hoạt động sai.

### 2.2. Output của action và output của template

Hai khái niệm có tên gần giống nhau:

- `steps.publish.output.remoteUrl` là dữ liệu nội bộ từ action publish, dùng trong những step tiếp theo.
- `spec.output.links` hoặc `spec.output.text` là thông tin được hiển thị trên trang kết quả sau khi task hoàn tất.

Action output phục vụ việc nối workflow. Template output phục vụ người dùng và là nơi đưa ra link tới repository, entity hoặc nội dung hướng dẫn.

## 3. Lấy kết quả từ step trước

Mỗi step có `id` duy nhất. Output của action được tham chiếu bằng cấu trúc:

`${{ steps.<stepId>.output.<property> }}`

Ví dụ, action publish trả về `remoteUrl` và `repoContentsUrl`; step register dùng `repoContentsUrl` để đăng ký Catalog entity:

~~~yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: ${{ parameters.description }}

  - id: register
    name: Register in Catalog
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
~~~

Không cần người dùng sao chép URL từ step này sang step khác. Backend nhận output của action publish và chuyển thẳng vào input của action register.

### 3.1. Chọn đúng output property

Output property phụ thuộc vào action cụ thể. Không phải action nào cũng trả về cùng một cấu trúc. Khi viết template:

1. Kiểm tra input/output schema của action.
2. Chọn đúng step ID và property được action công bố.
3. Kiểm tra giá trị output có thể vắng mặt trong trường hợp nào.
4. Chỉ tham chiếu output sau khi step tạo ra nó đã chạy.

Ví dụ một action nội bộ có thể trả về:

~~~yaml
steps:
  - id: reserveNamespace
    action: acme:reserveNamespace
    input:
      name: ${{ parameters.name }}

  - id: createWorkload
    action: acme:createWorkload
    input:
      namespaceId: ${{ steps.reserveNamespace.output.namespaceId }}
      namespaceUrl: ${{ steps.reserveNamespace.output.url }}
~~~

Ở đây, `createWorkload` phụ thuộc vào kết quả `reserveNamespace`. Nếu bước đặt chỗ thất bại, bước tạo workload sẽ không chạy theo luồng mặc định.

### 3.2. Đặt tên step để tham chiếu ổn định

Nên dùng camelCase cho step ID và action ID được tham chiếu trong biểu thức. Tên có dấu gạch ngang có thể bị biểu thức hiểu như phép trừ:

~~~yaml
steps:
  - id: publishRepo
    action: publish:github
~~~

Tham chiếu thông thường:

~~~yaml
repoUrl: ${{ steps.publishRepo.output.remoteUrl }}
~~~

Nếu phải dùng step ID có dấu gạch ngang, hãy dùng bracket notation:

~~~yaml
repoUrl: ${{ steps['publish-repo'].output.remoteUrl }}
~~~

### 3.3. Step có điều kiện và output có thể không tồn tại

Nếu một step bị bỏ qua bởi `if`, output của step đó không được tạo như khi action thực thi thành công. Những step sau không nên mặc định rằng output luôn tồn tại.

Ví dụ không an toàn:

~~~yaml
steps:
  - id: deploy
    if: ${{ parameters.enableDeployment }}
    action: acme:deployService
    input:
      name: ${{ parameters.name }}

  - id: notifyDeployment
    action: acme:notifyDeployment
    input:
      url: ${{ steps.deploy.output.url }}
~~~

Nếu `enableDeployment` là false, `deploy` bị bỏ qua nhưng `notifyDeployment` vẫn được lên lịch theo điều kiện mặc định. Hãy đặt cùng điều kiện cho step phụ thuộc:

~~~yaml
steps:
  - id: deploy
    if: ${{ parameters.enableDeployment }}
    action: acme:deployService
    input:
      name: ${{ parameters.name }}

  - id: notifyDeployment
    if: ${{ parameters.enableDeployment }}
    action: acme:notifyDeployment
    input:
      url: ${{ steps.deploy.output.url }}
~~~

Điều kiện của step phụ thuộc nên phản ánh cùng nhánh logic. Đừng dùng chuỗi rỗng giả làm output hợp lệ nếu action cần URL hoặc resource ID thật.

## 4. Dùng if để điều khiển thực thi step

Thuộc tính `if` của một step nhận biểu thức. Nếu biểu thức không truthy, step bị bỏ qua.

Ví dụ chỉ chạy deployment khi người dùng bật tùy chọn:

~~~yaml
spec:
  parameters:
    - title: Deployment
      properties:
        enableDeployment:
          title: Triển khai staging sau khi tạo repository
          type: boolean
          default: false

  steps:
    - id: deployStaging
      name: Deploy to staging
      if: ${{ parameters.enableDeployment }}
      action: acme:deployService
      input:
        componentName: ${{ parameters.name }}
        environment: staging
~~~

Nếu `enableDeployment` là false, step `deployStaging` được đánh dấu skipped và workflow tiếp tục với các step sau. Nếu true, backend gọi action.

### 4.1. Điều kiện dựa trên nhiều giá trị

Có thể dùng biểu thức boolean để kết hợp nhiều tiêu chí:

~~~yaml
steps:
  - id: deployProduction
    name: Deploy production
    if: ${{ parameters.environment === 'production' && parameters.approved }}
    action: acme:deployService
    input:
      componentName: ${{ parameters.name }}
      environment: ${{ parameters.environment }}
~~~

Ví dụ này chỉ minh họa điều kiện logic. Một giá trị `approved` do người dùng tự nhập không thể thay thế quy trình phê duyệt đáng tin cậy. Với production, trạng thái approval cần đến từ hệ thống hoặc policy có thẩm quyền, và action vẫn phải kiểm tra quyền thực tế trước khi tạo side effect.

### 4.2. if không thay thế validation và authorization

`if` quyết định một step có chạy trong workflow hay không. Nó không xác thực rằng:

- Người dùng có quyền gọi action.
- Tài nguyên đích thuộc đúng tổ chức.
- Repository chưa tồn tại hoặc user có quyền ghi.
- Môi trường production đã được phê duyệt.

Các điều kiện bảo mật cần được kiểm tra ở backend action, Permission Framework và hệ thống đích. Không nên đặt toàn bộ kiểm soát production trong một biểu thức template có thể bị thay đổi bởi người chỉnh sửa template.

## 5. Phân biệt when và if

Hai thuộc tính cùng dùng biểu thức nhưng điều khiển hai thời điểm khác nhau:

| Thuộc tính | Vị trí | Tác động |
| --- | --- | --- |
| `when` | Một phần tử trong `spec.parameters` | Ẩn/hiện toàn bộ bước form dựa trên câu trả lời trước đó |
| `if` | Một phần tử trong `spec.steps` | Chạy hoặc bỏ qua action step ở backend |

Ví dụ, người dùng chọn cloud provider trước, sau đó form mới hiển thị phần cấu hình tương ứng:

~~~yaml
spec:
  parameters:
    - title: Cloud provider
      required:
        - provider
      properties:
        provider:
          type: string
          enum: [aws, gcp]

    - title: AWS settings
      when: ${{ parameters.provider === 'aws' }}
      properties:
        awsRegion:
          type: string
          title: AWS Region

    - title: GCP settings
      when: ${{ parameters.provider === 'gcp' }}
      properties:
        gcpProject:
          type: string
          title: GCP Project

  steps:
    - id: createCloudResource
      name: Create cloud resource
      if: ${{ parameters.provider === 'aws' }}
      action: acme:createAwsResource
      input:
        region: ${{ parameters.awsRegion }}
~~~

`when` không gọi action. Nó điều khiển wizard và validation của parameter step. `if` không ẩn form; nó điều khiển việc backend thực thi step.

Các trường được dùng trong `when` nên được xác thực ở một parameter step không điều kiện trước đó. Nếu không, người dùng có thể bỏ qua một step chứa trường mà điều kiện phụ thuộc vào nó. Khi `when` false, giá trị của step ẩn được loại khỏi parameters cuối cùng gửi vào `spec.steps`; nếu người dùng đổi lựa chọn trước đó để hiện lại step, các giá trị đã nhập có thể được khôi phục trong form.

## 6. Dùng each để lặp một action trên danh sách

Khi cùng một action cần thực hiện cho nhiều đối tượng, `each` giúp tránh viết lặp nhiều step. Giá trị `each` phải resolve thành array hoặc object; phần tử hiện tại được truy cập qua `each.value`.

Ví dụ người dùng chọn nhiều kênh thông báo:

~~~yaml
spec:
  parameters:
    - title: Notification channels
      required:
        - channels
      properties:
        channels:
          title: Kênh cần cấu hình
          type: array
          minItems: 1
          items:
            type: string
            enum: [slack, email, teams]

  steps:
    - id: configureNotifications
      name: Configure notification channel
      each: ${{ parameters.channels }}
      action: acme:configureNotification
      input:
        componentName: ${{ parameters.name }}
        channel: ${{ each.value }}
~~~

Nếu người dùng chọn `slack`, `email` và `teams`, cùng action `acme:configureNotification` được gọi cho từng phần tử.

### 6.1. Lặp trên danh sách object

`each` cũng có thể lặp qua array gồm object. Khi đó `each.value` là object hiện tại:

~~~yaml
spec:
  parameters:
    - title: Webhook targets
      properties:
        webhooks:
          type: array
          items:
            type: object
            required: [name, url]
            properties:
              name:
                type: string
              url:
                type: string

  steps:
    - id: createWebhooks
      name: Create webhook
      each: ${{ parameters.webhooks }}
      action: acme:createWebhook
      input:
        name: ${{ each.value.name }}
        url: ${{ each.value.url }}
~~~

Mỗi lượt lặp lấy `name` và `url` từ object hiện tại. JSON Schema nên kiểm tra cấu trúc từng phần tử trước khi task chạy.

### 6.2. Lặp trên object

`each` có thể nhận object; giá trị hiện tại vẫn được cung cấp qua `each.value`. Nếu workflow cần tên khóa để xác định đích, hãy chuyển dữ liệu thành cấu trúc array có trường `name` và `value` rõ ràng trước khi lặp, hoặc dùng custom action nhận toàn bộ object và xử lý theo hợp đồng đã định nghĩa.

Đừng dựa vào thứ tự khóa của object để quyết định thứ tự triển khai. Nếu thứ tự có ý nghĩa, dùng array và sắp xếp/validate dữ liệu trước.

### 6.3. Output của step được lặp

Khi dùng `each`, output của step lặp được trả về dưới dạng một array chứa output của từng lượt lặp. Điều này cho phép step sau tổng hợp hoặc sử dụng kết quả:

~~~yaml
steps:
  - id: createEnvironments
    name: Create environment
    each: ${{ parameters.environments }}
    action: acme:createEnvironment
    input:
      name: ${{ each.value }}

  - id: summarize
    name: Summarize created environments
    action: acme:summarizeEnvironments
    input:
      results: ${{ steps.createEnvironments.output }}
~~~

`results` là mảng output của các lượt lặp. Cấu trúc từng phần tử phụ thuộc output schema của `acme:createEnvironment`. Hãy giữ output gọn và có kiểu rõ ràng để action tổng hợp dễ kiểm tra.

### 6.4. Giới hạn vòng lặp và side effects

Mỗi phần tử có thể gọi API bên ngoài, tạo tài nguyên hoặc tiêu thụ quota. Trước khi cho phép danh sách lớn:

- Giới hạn `maxItems` trong JSON Schema.
- Xác thực từng phần tử trước khi chạy.
- Xác định cách xử lý khi một lượt lặp thất bại.
- Thiết kế action idempotent để không tạo duplicate khi retry.
- Tránh đưa token hoặc dữ liệu nhạy cảm vào phần tử được log.

Không nên xem `each` là cơ chế chạy song song. Hãy thiết kế dựa trên thứ tự và hợp đồng của step, không dựa vào giả định các lượt lặp đồng thời.

## 7. Kết hợp if, each và output của step trước

Một workflow thực tế có thể:

1. Render skeleton một lần.
2. Publish repository.
3. Đăng ký Catalog entity bằng URL do publish trả về.
4. Tạo nhiều webhook bằng danh sách do người dùng cung cấp.
5. Chỉ deploy nếu người dùng chọn staging.
6. Đưa link kết quả vào trang output.

Ví dụ:

~~~yaml
spec:
  parameters:
    - title: Service
      required: [name, repoUrl, owner]
      properties:
        name:
          type: string
        owner:
          type: string
        repoUrl:
          type: string
        enableStaging:
          type: boolean
          default: false
        webhookTargets:
          type: array
          maxItems: 5
          items:
            type: object
            required: [name, url]
            properties:
              name:
                type: string
              url:
                type: string

  steps:
    - id: fetchBase
      name: Render skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          owner: ${{ parameters.owner }}

    - id: publish
      name: Publish repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}

    - id: register
      name: Register Component
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml

    - id: createWebhooks
      name: Create webhook targets
      each: ${{ parameters.webhookTargets }}
      action: acme:createWebhook
      input:
        repositoryUrl: ${{ steps.publish.output.remoteUrl }}
        name: ${{ each.value.name }}
        url: ${{ each.value.url }}

    - id: deployStaging
      name: Deploy to staging
      if: ${{ parameters.enableStaging }}
      action: acme:deployService
      input:
        repositoryUrl: ${{ steps.publish.output.remoteUrl }}
        environment: staging

  output:
    links:
      - title: Repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Open in Catalog
        entityRef: ${{ steps.register.output.entityRef }}
      - if: ${{ parameters.enableStaging }}
        title: Staging deployment
        url: ${{ steps.deployStaging.output.url }}
~~~

Ví dụ cần có các action `acme:createWebhook` và `acme:deployService` được đăng ký trong backend. Nếu `webhookTargets` là mảng rỗng, step lặp không tạo webhook. Nếu staging tắt, deploy step bị bỏ qua và link staging cũng không xuất hiện trong output.

Đối với một template production, các action tạo webhook và deploy cần kiểm tra quyền, xác thực URL/đích đến và áp dụng credential phù hợp. Việc một giá trị được truyền từ form hoặc step trước không khiến nó trở nên đáng tin cậy.

## 8. Xử lý lỗi bằng failure() và always()

Theo mặc định, khi một step thất bại, các step thông thường phía sau bị bỏ qua và task kết thúc với trạng thái failed. Điều này có thể để lại tài nguyên bên ngoài đã được tạo ở các bước trước.

Scaffolder cung cấp hai status-check functions cho trường `if`:

| Hàm | Ý nghĩa |
| --- | --- |
| `failure()` | Chạy step chỉ khi một step trước đó đã thất bại |
| `always()` | Chạy step bất kể các step trước thành công hay thất bại |

Chúng phải được gọi bên trong biểu thức, ví dụ `if: ${{ failure() }}`.

### 8.1. Cleanup khi workflow thất bại

Ví dụ, workflow tạo một preview environment. Nếu bước kiểm thử hoặc triển khai tiếp theo thất bại, cần xóa preview environment tạm:

~~~yaml
steps:
  - id: createPreview
    name: Create preview environment
    action: acme:createPreview
    input:
      component: ${{ parameters.name }}

  - id: runSmokeTests
    name: Run smoke tests
    action: acme:runSmokeTests
    input:
      previewUrl: ${{ steps.createPreview.output.url }}

  - id: cleanupPreview
    name: Clean up preview after failure
    action: acme:deletePreview
    if: ${{ failure() }}
    input:
      previewId: ${{ steps.createPreview.output.previewId }}
~~~

Nếu `runSmokeTests` thất bại, `cleanupPreview` được chạy. Nếu workflow thành công, cleanup step bị bỏ qua và preview environment có thể tiếp tục được sử dụng.

Action cleanup cần an toàn khi tài nguyên đã bị xóa hoặc chưa được tạo đầy đủ. Nên dùng resource ID do step tạo tài nguyên trả về; nếu bước tạo tài nguyên có thể thất bại trước khi trả output, action cleanup phải xử lý trường hợp thiếu ID.

### 8.2. Ghi audit hoặc thông báo sau mọi kết quả

Có thể dùng `always()` để ghi nhận kết quả bất kể workflow thành công hay thất bại:

~~~yaml
steps:
  - id: writeAudit
    name: Record scaffolder outcome
    action: acme:writeAuditEvent
    if: ${{ always() }}
    input:
      templateName: ${{ parameters.name }}
      repositoryUrl: ${{ steps.publish.output.remoteUrl }}
~~~

Trong thực tế, action audit phải xử lý output có thể vắng mặt, vì publish có thể chưa chạy hoặc đã thất bại. Một cách an toàn là truyền các định danh đầu vào ổn định và để action audit nhận thông tin trạng thái task qua API/context mà nó hỗ trợ, thay vì giả định mọi step output đều tồn tại.

### 8.3. Sau lỗi, step nào còn được chạy?

Sau khi một step thất bại, Scaffolder chỉ cố gắng chạy các step phía sau có `if` sử dụng `always()` hoặc `failure()`. Một biểu thức truthy thông thường như `if: ${{ true }}` không đủ để chạy sau lỗi trước đó.

Điều này giúp workflow có thể khai báo cleanup và audit có chủ đích, đồng thời ngăn các bước tạo tài nguyên mới tiếp tục chạy sau khi luồng đã hỏng.

### 8.4. Cleanup không phải rollback giao dịch

Các action Scaffolder gọi nhiều hệ thống khác nhau, không có một transaction chung bao trùm Git provider, cloud provider và Catalog. Cleanup là một **compensating action** do template author thiết kế:

- Chỉ xóa tài nguyên tạm hoặc tài nguyên được tạo trong chính workflow.
- Không xóa repository hoặc resource có thể đã được người khác sử dụng.
- Kiểm tra ownership/identifier trước khi xóa.
- Làm cho cleanup idempotent.
- Ghi log kết quả cleanup để người vận hành biết có tài nguyên nào cần xử lý thủ công.

Nếu publish repository thành công nhưng Catalog register thất bại, xóa repository có thể không phải lựa chọn đúng. Có thể giữ repository và retry bước register bằng một quy trình riêng. Chọn chiến lược dựa trên giá trị của tài nguyên và khả năng phục hồi.

## 9. Dùng spec.output để công bố kết quả

Khi task hoàn tất, `spec.output` có thể hiển thị link hoặc nội dung văn bản trên trang kết quả. Nó không phải output nội bộ cho step tiếp theo.

Ví dụ:

~~~yaml
output:
  links:
    - title: Repository
      url: ${{ steps.publish.output.remoteUrl }}
    - title: Open in Catalog
      entityRef: ${{ steps.register.output.entityRef }}
  text:
    - title: Next steps
      content: |
        Service đã được tạo. Hãy mở repository để hoàn thiện README
        và kiểm tra pipeline đầu tiên.
~~~

Có thể thêm `if` cho từng output item:

~~~yaml
output:
  links:
    - title: Repository
      url: ${{ steps.publish.output.remoteUrl }}
    - if: ${{ parameters.enableStaging }}
      title: Staging deployment
      url: ${{ steps.deployStaging.output.url }}
  text:
    - title: Summary
      content: |
        Component: ${{ parameters.name }}
    - if: ${{ parameters.enableStaging }}
      title: Deployment
      content: Staging environment is ready.
~~~

Khi `enableStaging` là false, các item có điều kiện không được đưa vào output. Cách này giúp trang kết quả chỉ hiển thị link tới tài nguyên thực sự được tạo.

Không đưa secret, access token hoặc URL có chứa credential vào output. Output hiển thị cho người dùng và có thể được lưu cùng task metadata.

## 10. Quy tắc thiết kế workflow có thể phục hồi

Điều kiện, vòng lặp và output giúp workflow linh hoạt; nhưng mỗi nhánh càng có nhiều side effect thì càng cần thiết kế phục hồi.

### 10.1. Tách bước kiểm tra khỏi bước tạo tài nguyên

Một workflow nên kiểm tra input và quyền trước khi tạo repository, namespace hoặc deployment. Nếu có thể, dùng các bước validation/read-only trước side effect:

1. Kiểm tra tên và format.
2. Kiểm tra đích SCM/cloud và quyền credential.
3. Xác nhận resource chưa tồn tại hoặc đã có quy tắc reconcile.
4. Tạo resource.
5. Ghi lại output và tiếp tục.

Không nên dựa vào `if` để kiểm tra một điều kiện có thể bị thay đổi từ client mà không xác thực lại ở action/backend.

### 10.2. Thiết kế idempotency

Task có thể được retry hoặc phục hồi sau khi worker restart. Một action có thể đã tạo resource nhưng chưa được ghi nhận là completed. Vì vậy, action có side effect nên:

- Dùng ID hoặc idempotency key ổn định.
- Kiểm tra resource đã tồn tại và thuộc đúng workflow/user.
- Xử lý create/update theo cách có thể chạy nhiều lần.
- Trả lại cùng định danh output nếu resource đã được tạo.
- Không tạo bản sao khi task được resume.

### 10.3. Task recovery và step output

Khi task recovery được bật, Scaffolder có thể phục hồi task đang ở trạng thái processing sau worker restart/crash. Các step đã hoàn tất được bỏ qua, task tiếp tục từ step chưa hoàn tất và output trước đó được khôi phục để step sau sử dụng.

Ví dụ cấu hình:

~~~yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout:
      seconds: 30
~~~

Nếu cần serialize workspace để tiếp tục dùng file đã fetch/render sau restart, phải cấu hình thêm workspace provider phù hợp. `taskRecovery.enabled` và workspace serialization là hai khả năng liên quan nhưng tách biệt.

### 10.4. Lặp nhiều lần và giới hạn tài nguyên

Với step dùng `each`, hãy kiểm soát kích thước input và tổng side effect. Ví dụ, một template tạo webhook cho 100 URL không nên chạy chỉ vì form cho phép array không giới hạn.

Đặt `maxItems`, xác thực URL theo allowlist, giới hạn timeout và xử lý rate limit. Nếu một lượt lặp thất bại, task có thể dừng; hãy xác định action có thể chạy lại các phần tử đã hoàn tất hay cần đối soát trước khi retry.

## 11. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Output step trước là undefined | Sai step ID/property hoặc step bị skip | Kiểm tra action output schema và điều kiện của step |
| Biểu thức output trả về `NaN` | Step ID/action ID có dấu gạch ngang nhưng dùng cú pháp dấu chấm | Dùng camelCase hoặc bracket notation |
| Step deploy luôn bị skip | `if` nhận false/giá trị rỗng hoặc kiểu dữ liệu không đúng | Kiểm tra parameters và kiểu boolean |
| Form không hiển thị cấu hình cloud | `when` tham chiếu sai field hoặc điều kiện false | Kiểm tra parameter step trước và biểu thức |
| Field ẩn vẫn xuất hiện trong input action | Dùng sai schema/điều kiện hoặc trường được giữ bởi step hiển thị khác | Kiểm tra `when`, schema và final parameters |
| Step lặp không chạy | `each` không resolve thành array/object | Kiểm tra dữ liệu và JSON Schema |
| Step sau không hiểu output lặp | Mong một object đơn nhưng output thực tế là array | Xử lý array hoặc dùng action tổng hợp |
| Cleanup không chạy sau lỗi | `if` chỉ là biểu thức truthy thông thường | Dùng `failure()` hoặc `always()` |
| Audit step lỗi khi publish chưa chạy | Tham chiếu output có thể vắng mặt | Làm audit action chịu được dữ liệu thiếu |
| Retry tạo tài nguyên trùng | Action không idempotent | Kiểm tra resource hiện có và dùng ID ổn định |
| Output hiển thị link không tồn tại | Link không có điều kiện tương ứng với step tạo resource | Thêm `if` vào output item |
| Task hoàn tất nhưng file workspace mất sau restart | Chỉ bật recovery, chưa cấu hình workspace provider | Cấu hình provider hỗ trợ workspace serialization |

## 12. Quy trình xây dựng một workflow

Khi thiết kế template có điều kiện, vòng lặp và output liên kết, hãy làm theo thứ tự:

1. **Xác định kết quả:** repository, Component, deployment hoặc tài nguyên nào phải được tạo.
2. **Liệt kê input:** tách dữ liệu bắt buộc, tùy chọn, secret và dữ liệu do hệ thống cấp.
3. **Vẽ dependency:** xác định step nào cần output của step nào.
4. **Đặt step ID:** dùng tên ổn định, dễ đọc và dễ tham chiếu.
5. **Thêm điều kiện:** dùng `if` cho action step và `when` cho parameter wizard.
6. **Thêm vòng lặp:** dùng `each` khi cùng action xử lý nhiều phần tử cùng schema.
7. **Thiết kế failure path:** xác định step nào cần cleanup, audit hoặc thông báo.
8. **Công bố output:** chỉ hiển thị link/nội dung khi tài nguyên tương ứng đã tồn tại.
9. **Kiểm tra idempotency:** thử retry và task recovery để tránh side effect trùng.
10. **Kiểm thử nhánh:** chạy với input bật/tắt điều kiện, danh sách rỗng/nhiều phần tử và lỗi ở các step khác nhau.

## 13. Bài tập thực hành

### Bài tập A — Truyền output giữa các step

Một template tạo repository GitHub và đăng ký Component vào Catalog.

Yêu cầu:

1. Viết step `publishRepo` dùng `publish:github`.
2. Viết step `registerComponent` dùng output `repoContentsUrl`.
3. Trả link repository và entity reference trong `spec.output`.
4. Giải thích khác nhau giữa `steps.publishRepo.output` và `spec.output.links`.

### Bài tập B — Điều kiện triển khai

Template có parameter boolean `enableStaging`. Khi true, workflow deploy staging; khi false, bỏ qua deploy.

Yêu cầu:

1. Viết parameter có default false.
2. Viết step deploy dùng `if`.
3. Viết step thông báo chỉ chạy khi staging được bật.
4. Chỉ hiển thị link staging trong output khi deployment thực sự được yêu cầu.
5. Giải thích vì sao action vẫn phải kiểm tra authorization ở backend.

### Bài tập C — Lặp trên danh sách webhook

Người dùng nhập tối đa 5 webhook gồm `name` và `url`.

Yêu cầu:

1. Viết JSON Schema cho array object.
2. Dùng `each` để gọi action tạo webhook.
3. Giải thích cấu trúc output của step lặp.
4. Đề xuất cách kiểm tra URL và tránh tạo webhook trùng khi retry.

### Bài tập D — Cleanup khi thất bại

Workflow tạo preview environment, chạy smoke test rồi publish kết quả. Nếu smoke test thất bại, cần xóa preview; dù thành công hay thất bại đều cần ghi audit event.

Yêu cầu:

1. Viết step cleanup dùng `failure()`.
2. Viết step audit dùng `always()`.
3. Xử lý trường hợp output của bước tạo preview không tồn tại.
4. Giải thích vì sao cleanup là compensating action, không phải transaction rollback.

### Bài tập E — Debug một workflow có nhánh

Template có hai parameter step theo `when`, ba action step theo `if` và một action lặp theo `each`. Task bị lỗi ở lượt lặp thứ ba.

Yêu cầu:

1. Xác định các step tiếp theo mặc định sẽ bị bỏ qua.
2. Nêu cách chạy cleanup và audit sau lỗi.
3. Xác định output của step lặp có thể được dùng thế nào khi chỉ một số lượt đã thành công.
4. Đề xuất cách thiết kế action để retry không tạo lại side effect đã hoàn thành.

## 14. Ghi nhớ

`if` điều khiển việc backend có chạy một action step hay không; `each` áp dụng cùng action cho nhiều phần tử; `steps.<id>.output` nối dữ liệu giữa các bước; `when` điều khiển các bước nhập liệu của wizard. `failure()` và `always()` giúp xử lý các công việc sau lỗi, còn `spec.output` công bố kết quả cho người dùng.

Workflow tốt thể hiện rõ dependency, kiểm soát dữ liệu đầu vào, giới hạn side effect và có đường xử lý lỗi. Hãy dùng output của action làm hợp đồng giữa các step, kiểm tra điều kiện ở backend, thiết kế cleanup an toàn và bảo đảm action có thể chạy lại mà không tạo tài nguyên trùng. Đó là nền tảng để các Scaffolder workflow của developer portal vận hành ổn định.

## Tài liệu chính thức để đối chiếu

- [Writing Templates — Steps, Expressions, Conditions and Outputs](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Writing Templates — Next Documentation](https://backstage.io/docs/next/features/software-templates/writing-templates/)
- [Software Templates Overview](https://backstage.io/docs/features/software-templates/)
- [Software Template Configuration — Task Recovery](https://backstage.io/docs/features/software-templates/configuration/)
- [TaskSpecV1beta3 API](https://backstage.io/api/next/interfaces/_backstage_plugin-scaffolder-common.index.TaskSpecV1beta3.html)
