# Trả liên kết repository, entity và kết quả cho người dùng

## 1. Mục tiêu bài học

Một Software Template hoàn thành khi các action tạo được kết quả mong muốn và người dùng biết phải tiếp tục ở đâu. Sau khi tạo service, lập trình viên thường cần mở repository mới, kiểm tra Component trong Software Catalog, xem tài liệu hướng dẫn hoặc lấy thông tin về môi trường đã được khởi tạo. Nếu workflow chỉ báo thành công mà không trả các liên kết và thông tin này, người dùng phải tự tìm repository, tự tra Catalog hoặc hỏi nhóm platform.

Scaffolder cho phép mỗi action xuất dữ liệu qua step output. Template có thể dùng output đó trong những step tiếp theo và tổng hợp chúng trong khối `spec.output`. Giao diện Scaffolder hiển thị liên kết và nội dung sau khi task hoàn tất. Ví dụ, action `publish:github` trả URL repository; action `catalog:register` trả entity reference của Component được đăng ký. Template kết hợp hai kết quả này để tạo trang hoàn tất có liên kết tới repository và Catalog.

Bài học thuộc chương **Quy trình Scaffolder** của module **DEVOPS_BACKSTAGE**. Module kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; vì vậy phần kết quả cần giúp người dùng điều hướng từ thao tác tạo service tới các tài nguyên đã tạo. Sau bài này, bạn có thể:

- Phân biệt output của action, output của step và output cuối cùng của template.
- Truyền output giữa các step bằng biểu thức `steps`.
- Trả liên kết repository bằng URL do action publish cung cấp.
- Trả liên kết tới entity Catalog bằng `entityRef`.
- Hiển thị thông tin bổ sung bằng `output.text`.
- Dùng điều kiện để chỉ hiển thị liên kết khi kết quả tương ứng tồn tại.
- Tạo output từ custom action và kiểm tra output contract.
- Xử lý trường hợp workflow thất bại, output thiếu hoặc đăng ký Catalog chưa hoàn tất.
- Thiết kế trang hoàn tất dễ dùng và an toàn với dữ liệu nhạy cảm.

## 2. Ba lớp output trong Scaffolder

### 2.1. Action output

Một Scaffolder action thực hiện một công việc cụ thể và có thể xuất dữ liệu cho workflow:

- `fetch:template` tải skeleton, render biến và ghi kết quả vào workspace.
- `publish:github` publish workspace lên GitHub và trả các URL của repository.
- `catalog:register` đăng ký descriptor vào Software Catalog và trả entity reference.
- Custom action có thể trả URL dashboard, mã deployment hoặc thông tin tài nguyên đã tạo.

Với custom action, backend gọi `ctx.output(name, value)` để xuất dữ liệu. Action cung cấp kết quả có cấu trúc cho workflow; template quyết định phần nào cần hiển thị cho người dùng.

### 2.2. Step output

Mỗi step có `id`. Output của action trong step có thể được đọc ở những step phía sau qua `steps`.

Ví dụ:

```yaml
steps:
  - id: publish
    name: Tạo repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: register
    name: Đăng ký Catalog
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps['publish'].output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
```

Step `register` dùng output `repoContentsUrl` từ step `publish`. Cú pháp `steps['publish'].output.repoContentsUrl` có ba phần:

- `steps`: tập hợp các step đã thực thi.
- `['publish']`: step ID cần tham chiếu.
- `output.repoContentsUrl`: giá trị action đã xuất.

Dùng dấu ngoặc vuông khi step ID chứa dấu gạch nối hoặc ký tự khiến dot notation khó đọc. Đặt ID ngắn, ổn định và dùng camelCase cũng giúp biểu thức dễ bảo trì.

### 2.3. Template output

Khối `spec.output` tổng hợp kết quả mà người dùng cần thấy sau khi workflow hoàn tất. Hai loại output thường dùng là:

- `links`: danh sách liên kết URL hoặc liên kết entity trong Catalog.
- `text`: nội dung Markdown để giải thích kết quả hoặc hiển thị thông tin bổ sung.

Template output tham chiếu step output, nhưng không cần hiển thị tất cả dữ liệu mà action đã trả. Chỉ đưa ra kết quả hữu ích cho người dùng cuối.

### 2.4. Luồng dữ liệu

```mermaid
flowchart TD
    P["parameters<br/>name, owner, repoUrl"]
    F["fetch:template"]
    W["Workspace<br/>source code + catalog-info.yaml"]
    U["publish:github"]
    R["remoteUrl<br/>repoContentsUrl"]
    C["catalog:register"]
    E["entityRef<br/>catalogInfoUrl"]
    O["spec.output<br/>links + text"]
    UI["Trang kết quả Scaffolder"]

    P --> F --> W --> U --> R --> C --> E
    R --> O
    E --> O
    O --> UI
```

Mỗi action xuất dữ liệu cho bước tiếp theo hoặc cho template output. Giao diện kết quả là nơi người dùng nhận các liên kết đã được workflow tổng hợp.

## 3. Trả liên kết repository

### 3.1. Output từ action publish

Các action publish của Scaffolder thường cung cấp URL của repository và URL gốc của nội dung repository. Với GitHub, workflow thường sử dụng:

| Output | Mục đích |
| --- | --- |
| `remoteUrl` | URL để mở repository trên giao diện Git provider |
| `repoContentsUrl` | URL tới nội dung repository, phù hợp làm đầu vào cho action đăng ký Catalog |

Tên và cấu trúc output phụ thuộc action/provider đã cài. Hãy kiểm tra schema và examples của action trong phiên bản đang dùng hoặc mở route `/create/actions` của Backstage instance để xem các action đã đăng ký.

Ví dụ:

```yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: ${{ parameters.description }}
      defaultBranch: main
```

Sau khi action thành công, các step sau có thể tham chiếu `steps['publish'].output.remoteUrl` và `steps['publish'].output.repoContentsUrl`.

### 3.2. Hiển thị liên kết repository

Trong khối output của template:

```yaml
output:
  links:
    - title: Repository
      url: ${{ steps['publish'].output.remoteUrl }}
```

Sau khi task thành công, trang kết quả hiển thị liên kết **Repository**. Người dùng có thể mở repository để xem mã nguồn, branch và lịch sử commit.

Dùng URL action trả về thay vì tự ghép URL từ tên organization và repository. Cách này tránh giả định về host, URL format, project path hoặc provider đang sử dụng.

### 3.3. Repository URL khác repository contents URL

Hai URL phục vụ hai mục đích:

- `remoteUrl` dành cho người dùng mở trang repository.
- `repoContentsUrl` dành cho action cần truy cập nội dung repository, ví dụ `catalog:register`.

Không dùng `repoContentsUrl` làm liên kết repository nếu URL đó là đường dẫn nội dung/branch. Cũng không truyền `remoteUrl` vào input yêu cầu root URL của repository contents nếu action không hỗ trợ kiểu URL đó.

### 3.4. Nhiều SCM provider

Một tổ chức có thể dùng GitHub, GitLab, Bitbucket hoặc Azure DevOps. Mỗi action publish có thể trả output khác nhau hoặc cách biểu diễn URL khác nhau. Hãy:

1. Chọn action publish đúng provider.
2. Kiểm tra action đã được đăng ký ở backend.
3. Xem input/output contract tại `/create/actions` hoặc tài liệu action module.
4. Dùng output chính thức để tạo liên kết.
5. Kiểm tra URL thực tế sau khi chạy thử.

Không mặc định mọi action publish đều trả cùng tên output. Nếu template hỗ trợ nhiều provider, có thể dùng từng nhánh workflow riêng hoặc chuẩn hóa output qua custom action.

## 4. Trả liên kết entity trong Software Catalog

### 4.1. Đăng ký descriptor sau khi publish

Một repository thường chứa `catalog-info.yaml` mô tả Component. Sau khi publish repository, action `catalog:register` có thể đăng ký vị trí của descriptor với Software Catalog.

Ví dụ:

```yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: register
    name: Register in Catalog
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps['publish'].output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
```

`repoContentsUrl` chỉ vị trí gốc của repository; `catalogInfoPath` chỉ đường dẫn tương đối tới descriptor. Nếu file nằm trong thư mục con, hãy chỉ rõ path phù hợp, ví dụ `/service/catalog-info.yaml`.

Action `catalog:register` trả `entityRef` khi có thể xác định entity được đăng ký, đồng thời trả `catalogInfoUrl`. Entity reference có dạng:

```text
component:default/payments-api
```

Đây là định danh entity trong Catalog, không phải URL HTTP. Frontend dùng entity reference để tạo liên kết tới trang entity phù hợp.

### 4.2. Hiển thị liên kết mở Catalog

Dùng `entityRef` trong template output:

```yaml
output:
  links:
    - title: Open in Catalog
      icon: catalog
      entityRef: ${{ steps['register'].output.entityRef }}
```

Khi task hoàn tất, Scaffolder hiển thị liên kết **Open in Catalog**. Thuộc tính `entityRef` cho phép frontend tạo liên kết Catalog theo route và cấu hình ứng dụng hiện tại.

Không tự tạo URL Catalog bằng cách nối chuỗi tên entity. Entity có thể nằm ở namespace khác hoặc frontend có route binding tùy chỉnh; dùng `entityRef` giữ cho liên kết dựa trên định danh Catalog.

### 4.3. Trả cả descriptor URL

Action đăng ký Catalog cũng cung cấp `catalogInfoUrl`. Có thể hiển thị liên kết tới descriptor để người dùng kiểm tra file metadata:

```yaml
output:
  links:
    - title: Repository
      url: ${{ steps['publish'].output.remoteUrl }}
    - title: Catalog descriptor
      url: ${{ steps['register'].output.catalogInfoUrl }}
    - title: Open in Catalog
      icon: catalog
      entityRef: ${{ steps['register'].output.entityRef }}
```

Descriptor URL hữu ích cho platform engineer khi cần xác minh owner, System, lifecycle, tags hoặc annotation trong file nguồn. Người dùng cuối thường chỉ cần Repository và Open in Catalog; hãy chọn liên kết phù hợp với quy trình thực tế.

### 4.4. Đăng ký Catalog không đồng nghĩa entity đã hoàn tất mọi xử lý

`catalog:register` thêm location/descriptor vào Catalog và có thể trả entity reference từ kết quả xử lý. Catalog vẫn cần ingest và xử lý metadata theo pipeline của nó. Nếu entity chưa xuất hiện ngay:

- Kiểm tra task step đăng ký có thành công không.
- Kiểm tra `catalogInfoUrl` và nội dung descriptor.
- Kiểm tra entity reference trả về.
- Kiểm tra Catalog processing status và lỗi của location/entity.
- Xác nhận owner, System và các reference đích có thể phân giải.

Không hiển thị thông báo “Component đã sẵn sàng production” chỉ vì location đã được đăng ký. Chỉ mô tả trạng thái mà workflow đã xác minh.

## 5. Hiển thị nội dung bổ sung bằng output.text

### 5.1. Khi cần hướng dẫn tiếp theo

Không phải mọi kết quả đều là URL. Template có thể trả nội dung Markdown để hướng dẫn người dùng:

- Nhánh chính đã tạo.
- Bước tiếp theo cần thực hiện.
- Nơi tìm pipeline hoặc dashboard.
- Quy trình review/approval.
- Ghi chú cấu hình được sinh ra.

Ví dụ:

```yaml
output:
  text:
    - title: Bước tiếp theo
      content: |
        Service đã được tạo.

        1. Mở repository để kiểm tra source code.
        2. Mở Component trong Catalog để xác nhận owner.
        3. Tạo pull request cho thay đổi đầu tiên.
```

Nội dung `content` hỗ trợ Markdown. Dùng tiêu đề, danh sách và liên kết có ý nghĩa để người dùng hiểu kết quả mà không cần đọc log task.

### 5.2. Kết hợp output links và text

Một trang hoàn tất hữu ích có thể vừa cung cấp liên kết vừa giải thích trạng thái:

```yaml
output:
  links:
    - title: Repository
      url: ${{ steps['publish'].output.remoteUrl }}
    - title: Open in Catalog
      icon: catalog
      entityRef: ${{ steps['register'].output.entityRef }}
  text:
    - title: Service đã được khởi tạo
      content: |
        Owner: ${{ parameters.owner }}

        Environment: ${{ parameters.environment }}

        Hãy kiểm tra repository và xác nhận metadata của Component.
```

Chỉ hiển thị thông tin không nhạy cảm. Owner và environment có thể hữu ích để xác nhận; client secret, token, credential, private key và nội dung cấu hình bí mật không được đưa vào output text.

### 5.3. Điều kiện hiển thị từng output

Mỗi item trong `output.links` và `output.text` có thể dùng `if` để chỉ hiển thị khi điều kiện đúng. Ví dụ, chỉ hiển thị link tài liệu nếu người dùng yêu cầu tạo TechDocs:

```yaml
output:
  links:
    - title: Repository
      url: ${{ steps['publish'].output.remoteUrl }}

    - title: Open in Catalog
      icon: catalog
      entityRef: ${{ steps['register'].output.entityRef }}

    - title: Documentation
      url: ${{ steps['publishDocs'].output.docsUrl }}
      if: ${{ parameters.includeDocs }}
```

Điều kiện cần khớp với các step thực tế và output mà action tạo ra. Nếu step bị bỏ qua, không tham chiếu output của nó ở một item luôn được đánh giá. Đặt `if` trên item tương ứng để loại item khỏi kết quả khi điều kiện không thỏa.

## 6. Workflow mẫu: tạo repository và đăng ký Component

### 6.1. Mục tiêu workflow

Workflow mẫu thực hiện ba việc:

1. Tạo source code từ skeleton.
2. Publish source code lên GitHub.
3. Đăng ký `catalog-info.yaml` vào Software Catalog.

Sau khi thành công, người dùng nhận liên kết repository và liên kết tới Component.

### 6.2. Template minh họa

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service-with-results
  title: Tạo service và mở kết quả
  description: Tạo repository, đăng ký Component và trả các liên kết
spec:
  owner: group:default/platform
  type: service
  parameters:
    - title: Thông tin service
      required:
        - name
        - owner
        - repoUrl
      properties:
        name:
          title: Tên service
          type: string
          pattern: '^[a-z][a-z0-9-]*$'
        owner:
          title: Nhóm sở hữu
          type: string
          ui:field: OwnerPicker
          ui:options:
            allowedKinds:
              - Group
        repoUrl:
          title: Repository
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
        description:
          title: Mô tả
          type: string
          default: Service được tạo từ Backstage

  steps:
    - id: fetchBase
      name: Sinh source code
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          owner: ${{ parameters.owner }}
          description: ${{ parameters.description }}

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
        repoContentsUrl: ${{ steps['publish'].output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml

  output:
    links:
      - title: Repository
        url: ${{ steps['publish'].output.remoteUrl }}
      - title: Open in Catalog
        icon: catalog
        entityRef: ${{ steps['register'].output.entityRef }}
    text:
      - title: Kết quả
        content: |
          Đã tạo service: ${{ parameters.name }}

          Owner: ${{ parameters.owner }}

          Hãy mở Component trong Catalog để xác nhận metadata và các quan hệ.
```

Template trên giả định skeleton có file `catalog-info.yaml` được render với `metadata.name` và `spec.owner` tương ứng. Nó cũng giả định backend đã cài action module GitHub, cấu hình SCM integration và có quyền publish repository.

### 6.3. Dữ liệu trong skeleton

Ví dụ file `skeleton/catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: ${{ values.description }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
```

`fetch:template` render các giá trị được truyền trong `input.values` vào file skeleton. Vì vậy, dữ liệu được dùng trong descriptor phải lấy từ tham số đã thu thập và được kiểm tra phù hợp. Nếu template tạo file khác tên hoặc đặt descriptor trong thư mục khác, hãy đồng bộ `catalogInfoPath` của action register.

### 6.4. Kết quả hiển thị

Trang kết quả sau khi workflow thành công nên cung cấp:

| Kết quả | Người dùng có thể làm gì? |
| --- | --- |
| Repository | Mở mã nguồn và xem commit |
| Open in Catalog | Mở Component đã đăng ký |
| Kết quả | Xác nhận tên service, owner và bước tiếp theo |

Nếu action publish hoặc register thất bại, task chuyển sang trạng thái lỗi và người dùng cần xem step log. Không coi các link ở output template là bằng chứng thay thế cho trạng thái thực thi của task.

## 7. Tạo output từ custom action

### 7.1. Action xuất kết quả có cấu trúc

Khi tổ chức có action triển khai nội bộ, action có thể trả URL dashboard hoặc mã deployment. Ví dụ:

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { z } from 'zod';

export const createDeploymentAction = () =>
  createTemplateAction({
    id: 'platform:deployService',
    description: 'Triển khai service và trả thông tin deployment',
    schema: {
      input: z => z.object({
        serviceName: z.string(),
        environment: z.enum(['staging', 'production']),
      }),
    },
    async handler(ctx) {
      const result = await deployService({
        name: ctx.input.serviceName,
        environment: ctx.input.environment,
      });

      ctx.output('deploymentId', result.id);
      ctx.output('dashboardUrl', result.dashboardUrl);
      ctx.output('status', result.status);
    },
  });
```

Đây là ví dụ cấu trúc rút gọn; action thực tế cần import hàm triển khai tương ứng, xác thực credential, xử lý lỗi và tuân thủ permission policy. Chỉ gọi `ctx.output` sau khi đã có kết quả cần thiết.

### 7.2. Dùng custom action output trong template

Sau khi action chạy, step tiếp theo hoặc template output có thể đọc các trường:

```yaml
steps:
  - id: deployService
    name: Deploy service
    action: platform:deployService
    input:
      serviceName: ${{ parameters.name }}
      environment: ${{ parameters.environment }}

output:
  links:
    - title: Deployment dashboard
      url: ${{ steps['deployService'].output.dashboardUrl }}
  text:
    - title: Deployment status
      content: |
        Deployment ID: ${{ steps['deployService'].output.deploymentId }}

        Status: ${{ steps['deployService'].output.status }}
```

Tên field phải khớp chính xác với tên truyền vào `ctx.output`. Nếu action đổi output contract, các template tham chiếu action đó cũng cần được cập nhật.

### 7.3. Thiết kế output contract ổn định

Một custom action nên có output contract ngắn, rõ và có kiểu dữ liệu ổn định. Ví dụ:

| Output | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `deploymentId` | string | Định danh lần triển khai |
| `dashboardUrl` | string | URL dashboard |
| `status` | string | Trạng thái đã xác nhận |
| `environment` | string | Môi trường đích |

Tránh trả object lớn hoặc dữ liệu nội bộ mà template không cần. Output có thể được lưu cùng task và hiển thị cho người dùng; chỉ xuất thông tin được phép công bố.

## 8. Điều kiện, output tùy chọn và workflow nhiều nhánh

### 8.1. Chỉ hiển thị link khi step có chạy

Một số template có các step tùy chọn:

```yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: publishDocs
    name: Publish documentation
    if: ${{ parameters.includeDocs }}
    action: publish:documentation
    input:
      sourcePath: ./docs
```

Template output có thể điều kiện hóa link tài liệu theo cùng tham số:

```yaml
output:
  links:
    - title: Repository
      url: ${{ steps['publish'].output.remoteUrl }}

    - title: Documentation
      url: ${{ steps['publishDocs'].output.docsUrl }}
      if: ${{ parameters.includeDocs }}
```

Nếu `includeDocs` là false, step tài liệu không chạy và link tương ứng bị loại khỏi output. Khi dùng nhiều nhánh, hãy kiểm tra điều kiện output trùng với điều kiện step.

### 8.2. Nhiều SCM provider

Nếu template hỗ trợ nhiều SCM provider, mỗi nhánh có thể gọi action publish tương ứng. Có thể chuẩn hóa link cuối cùng qua custom action hoặc chọn output theo tham số. Trong workflow phức tạp, dùng custom action chuẩn hóa kết quả thường dễ bảo trì hơn việc viết biểu thức nhiều nhánh trong output.

### 8.3. Không giả định output tồn tại khi step thất bại

Nếu step publish thất bại, các step sau không thể sử dụng kết quả publish như thể nó đã tồn tại. Tương tự, nếu register không trả entity reference, template không nên tạo link Catalog giả định. Thiết kế workflow theo dependency rõ ràng và dùng điều kiện cho các kết quả thực sự tùy chọn.

## 9. Kết quả, task log và lỗi thực thi

### 9.1. Thành công và thất bại là hai trạng thái khác nhau

Khi tất cả step cần thiết hoàn tất, Scaffolder hiển thị trang thành công và các output đã khai báo. Khi step lỗi, người dùng có thể mở task detail, xem step thất bại và đọc log để tìm nguyên nhân.

| Trạng thái | Thông tin người dùng cần |
| --- | --- |
| Task thành công | Repository, Catalog entity, tài liệu và kết quả triển khai |
| Task đang chạy | Step hiện tại, tiến trình và khả năng cancel |
| Task thất bại | Step lỗi, log, thông báo và hướng khắc phục |
| Task bị hủy | Step đang chạy bị dừng nếu action hỗ trợ abort; các step sau không tiếp tục |

Không cố dùng `output.text` để che một lỗi action. Hãy để task thể hiện trạng thái thất bại và cung cấp hướng dẫn dựa trên log đã được làm sạch.

### 9.2. Output không thay thế task details

Output là bản tóm tắt cho người dùng. Task detail cung cấp thông tin vận hành như trạng thái, step, event và log. Cần giữ cả hai:

- Output giúp người dùng đi tới tài nguyên đã tạo.
- Task detail giúp platform engineer điều tra lỗi.
- Task ID giúp hỗ trợ truy vết một lần thực thi cụ thể.

Không đưa toàn bộ log vào output text. Log có thể lớn, khó đọc và chứa dữ liệu không nên công bố.

### 9.3. Hủy task và side effect

Khi người dùng hủy task, Scaffolder gửi abort signal. Step hiện tại chỉ dừng được nếu action hỗ trợ cancellation; các step sau sẽ không được thực thi. Một action tạo repository hoặc cloud resource cần xử lý abort và có kế hoạch cleanup nếu thao tác dở dang.

Không giả định hủy task tự động xóa repository, database hoặc cloud resource đã được tạo ở step trước. Nếu cần rollback, hãy thiết kế action cleanup hoặc quy trình bù trừ riêng và hiển thị trạng thái chính xác.

### 9.4. Thông báo lỗi có ích

Action nên trả lỗi nêu rõ:

- Công đoạn thất bại.
- Tài nguyên hoặc provider liên quan.
- Nguyên nhân có thể xử lý được.
- Bước tiếp theo cần kiểm tra.

Không đưa access token, client secret, private key hoặc response chứa dữ liệu nhạy cảm vào error message hay task log.

## 10. Kiểm thử output và liên kết

### 10.1. Kiểm tra action contract trước

Trước khi viết output template:

1. Mở `/create/actions` trong Backstage instance.
2. Tìm action publish, register hoặc custom action cần dùng.
3. Kiểm tra input schema, output fields và ví dụ.
4. Xác nhận action module đã được cài và đăng ký ở backend.
5. Chạy thử trong môi trường development.

Không đoán output field dựa vào tên action. Provider và phiên bản có thể khác nhau.

### 10.2. Ma trận kiểm thử kết quả

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Publish repository thành công | `remoteUrl` mở đúng repository |
| Publish trả contents URL | `repoContentsUrl` dùng được cho register |
| Register thành công | `entityRef` trỏ tới entity đúng |
| Catalog descriptor ở thư mục con | `catalogInfoPath` đúng đường dẫn |
| Entity có namespace riêng | Liên kết Catalog mở đúng namespace |
| Không bật tài liệu | Link Documentation không xuất hiện |
| Custom action thành công | Tất cả output contract có giá trị đúng kiểu |
| Step publish thất bại | Task hiển thị lỗi; không có link repository giả |
| Step register thất bại | Task log cho biết lỗi; không hiển thị entity link không hợp lệ |
| Hủy task giữa workflow | Không chạy step sau; side effect đã tạo được xử lý theo thiết kế |
| Output text có thông tin cấu hình | Không chứa secret hoặc dữ liệu nhạy cảm |

### 10.3. Kiểm tra đường dẫn và quyền truy cập

Mở từng liên kết trong một phiên người dùng phù hợp:

- Repository URL có thể yêu cầu quyền truy cập Git provider.
- Catalog entity cần được Catalog ingest và người dùng có quyền xem.
- Dashboard triển khai có thể cần SSO hoặc quyền cloud riêng.
- TechDocs có thể chưa sẵn sàng nếu build/publish tài liệu chạy bất đồng bộ.

Backstage trả liên kết không có nghĩa người dùng tự động được cấp quyền ở hệ thống đích. Cần xác minh cả URL lẫn authorization tại nơi đích.

## 11. Bài thực hành: trả kết quả service sau khi tạo

### Bối cảnh

Nhóm platform cung cấp template tạo `payments-api`. Workflow tạo source code, publish repository, đăng ký Component vào Catalog và triển khai staging. Sau khi hoàn tất, người dùng cần liên kết repository, Component và deployment dashboard.

### Các bước thực hiện

1. Tạo template `create-payments-service` với các parameter `name`, `owner`, `repoUrl` và `environment`.
2. Thêm step `fetchBase` dùng `fetch:template` để render skeleton và `catalog-info.yaml`.
3. Thêm step `publish` dùng `publish:github`; kiểm tra output `remoteUrl` và `repoContentsUrl`.
4. Thêm step `register` dùng `catalog:register`, truyền `repoContentsUrl` và `catalogInfoPath`.
5. Xác nhận output `entityRef` và `catalogInfoUrl` từ step register.
6. Thêm action triển khai staging; action trả `deploymentId`, `dashboardUrl` và `status`.
7. Khai báo `spec.output.links` cho Repository, Open in Catalog và Deployment dashboard.
8. Khai báo `spec.output.text` để hiển thị tên service, owner và hướng dẫn tiếp theo.
9. Thêm điều kiện nếu một liên kết là tùy chọn; bảo đảm điều kiện output khớp điều kiện step.
10. Chạy template trong môi trường development và mở từng liên kết.
11. Thử làm register thất bại bằng descriptor sai; xác nhận task detail có log và không hiển thị Catalog link giả.
12. Thử hủy task trong khi action triển khai chạy; xác nhận abort và xử lý side effect theo thiết kế.
13. Kiểm tra output text và log không chứa secret.
14. Ghi lại output contract của từng action để template có thể được bảo trì khi action module thay đổi.

### Tiêu chí hoàn thành

- Output của publish action được đọc đúng qua `steps`.
- Repository link mở đúng trang Git provider.
- Register action trả entity reference đúng Component.
- Catalog link dùng `entityRef`, không tự ghép URL.
- Deployment action trả dashboard URL và trạng thái có ý nghĩa.
- `output.text` tóm tắt kết quả và hướng dẫn bước tiếp theo.
- Output tùy chọn chỉ xuất hiện khi step tương ứng chạy thành công.
- Task failure/cancel được thể hiện đúng trong task detail.
- Không đưa secret hoặc log nội bộ vào trang kết quả.

### Câu hỏi tự kiểm tra

1. Action output, step output và template output khác nhau như thế nào?
2. `remoteUrl` và `repoContentsUrl` thường được dùng cho mục đích gì?
3. Vì sao nên truyền `repoContentsUrl` vào `catalog:register`?
4. `entityRef` khác URL Catalog như thế nào?
5. `output.text` phù hợp với loại thông tin nào?
6. Làm thế nào để ẩn link tài liệu khi step publish tài liệu không chạy?
7. Vì sao cần kiểm tra output contract ở `/create/actions`?
8. Hủy task có tự động rollback repository hoặc cloud resource không?
9. Vì sao task logs và template output cần được thiết kế riêng?
10. Vì sao link hợp lệ không đồng nghĩa người dùng có quyền truy cập hệ thống đích?

## 12. Nguyên tắc trả kết quả cho người dùng

- Dùng action output làm nguồn dữ liệu cho step tiếp theo và template output.
- Dùng `remoteUrl` cho liên kết repository và `repoContentsUrl` cho bước đăng ký Catalog khi action cung cấp các trường đó.
- Dùng `entityRef` để tạo liên kết mở entity trong Catalog.
- Dùng `output.text` cho hướng dẫn và tóm tắt ngắn gọn.
- Dùng `if` trên output item cho kết quả tùy chọn.
- Kiểm tra output contract tại action đã đăng ký và theo đúng phiên bản.
- Chỉ hiển thị kết quả đã được action xác nhận.
- Dùng task detail và log để điều tra lỗi; không biến output thành bản sao log.
- Thiết kế action có thể hủy và xử lý side effect đã tạo.
- Không hiển thị secret hoặc giả định rằng link tự cấp quyền ở hệ thống đích.

## Tài liệu tham khảo

- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/): step output, `spec.output.links`, `spec.output.text` và điều kiện output.
- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/): luồng chạy template, trang thành công/thất bại, task list và Start Over.
- [Backstage — Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/): action fetch, publish và register cùng action modules.
- [Backstage — Catalog Register Action](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-backend/src/scaffolder/actions/builtin/catalog/register.ts): input và output của `catalog:register`.
- [Backstage — Adding Templates](https://backstage.io/docs/features/software-templates/adding-templates/): đưa template vào Catalog và refresh location.
