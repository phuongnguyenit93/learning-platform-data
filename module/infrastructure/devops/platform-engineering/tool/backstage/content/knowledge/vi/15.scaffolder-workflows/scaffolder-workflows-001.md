# Tiếp nhận đầu vào, xem lại thông tin và khởi tạo task

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Mô tả luồng người dùng chạy một Software Template từ trang Create đến khi Scaffolder tạo task.
- Giải thích vai trò của parameters, JSON Schema, validation và các bước nhập liệu trong wizard.
- Thiết kế biểu mẫu nhiều bước, hướng dẫn người dùng và trường nhập liệu phù hợp.
- Phân biệt dữ liệu thông thường với secret và chuyển secret vào action đúng cách.
- Giải thích trang Review, thời điểm xác nhận tạo task và dữ liệu được gửi tới backend.
- Theo dõi task, đọc log, hủy, retry hoặc bắt đầu lại một lần chạy.
- Kiểm soát quyền tạo task, xem task, hủy task và thực thi action cho portal **DEVOPS_BACKSTAGE**.

## 1. Scaffolder workflow bắt đầu từ đâu?

Software Template mô tả đầu vào và chuỗi action để tạo một sản phẩm phần mềm. Người dùng không cần tự gọi từng action hoặc biết cách các plugin backend phối hợp. Họ chọn một template trong trang **Create**, nhập thông tin theo wizard, xem lại dữ liệu rồi xác nhận chạy. Scaffolder backend tiếp nhận yêu cầu, tạo một task riêng và thực thi các step của template.

Luồng cơ bản:

```mermaid
flowchart TD
    A[Trang Create] --> B[Chọn Software Template]
    B --> C[Đọc spec.parameters]
    C --> D[Nhập dữ liệu theo từng bước]
    D --> E[Validate schema và field]
    E --> F{Dữ liệu hợp lệ?}
    F -->|Không| D
    F -->|Có| G[Trang Review]
    G --> H{Người dùng xác nhận Create?}
    H -->|Quay lại| D
    H -->|Xác nhận| I[POST tạo Scaffolder task]
    I --> J[Task được xếp hàng]
    J --> K[Backend chạy các step/action]
    K --> L{Kết quả}
    L -->|Thành công| M[Success và output links]
    L -->|Thất bại| N[Failure và step logs]
    L -->|Bị hủy| O[Cancelled]
```

Mỗi lần người dùng xác nhận chạy template tạo ra một **task riêng**, có ID duy nhất. Task là bản ghi thực thi của một lần chạy cụ thể; template là định nghĩa có thể được nhiều người dùng chạy nhiều lần.

### 1.1. Phân biệt template, form và task

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Template entity | Định nghĩa quy trình tạo phần mềm. | Spring Boot Service template. |
| Parameters form | Thu thập dữ liệu đầu vào từ người dùng. | Tên service, owner, repository, Java version. |
| Review page | Cho người dùng kiểm tra dữ liệu trước khi chạy. | Hiển thị tên service và repository dự kiến. |
| Scaffolder task | Một lần thực thi template ở backend. | Task ID tạo repository orders-api. |
| Step/action | Một công việc trong task. | Fetch skeleton, publish GitHub, register Catalog. |
| Output | Kết quả và liên kết được template công bố. | Repository URL và Component Catalog URL. |

Parameters không tự tạo task. Việc nhập xong form cũng chưa thực hiện publish repository. Task chỉ được tạo khi người dùng xác nhận chạy, hoặc khi một client gọi API tạo task với credential và quyền phù hợp.

## 2. Chọn template và tiếp nhận đầu vào

### 2.1. Chọn template trong Create

Các template đã được Catalog ingest xuất hiện ở trang Create, thường tại đường dẫn /create. Card template cho biết tên, mô tả, owner và thông tin phân loại. Khi người dùng chọn một card, frontend đọc schema đầu vào của template để dựng wizard.

Mỗi template có thể có một hoặc nhiều parameter step. Một step có title, description, danh sách required và properties. Các property là trường dữ liệu được mô tả bằng JSON Schema, có thể bổ sung tùy chọn giao diện qua uiSchema properties như ui:field và ui:options.

### 2.2. Parameters là hợp đồng đầu vào

Ví dụ khai báo hai bước:

```yaml
spec:
  parameters:
    - title: Thông tin service
      description: Khai báo tên và nhóm chịu trách nhiệm cho service.
      required:
        - name
        - owner
      properties:
        name:
          title: Tên service
          type: string
          description: Dùng chữ thường và dấu gạch ngang, ví dụ orders-api.
          minLength: 3
          maxLength: 40
          pattern: '^[a-z][a-z0-9-]+$'
        owner:
          title: Nhóm sở hữu service
          type: string
          description: Chọn Group chịu trách nhiệm vận hành service.
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group

    - title: Repository
      description: Chọn nơi tạo source code.
      required:
        - repoUrl
      properties:
        repoUrl:
          title: GitHub repository
          type: string
          description: Chọn organization và tên repository mới.
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
```

Trong ví dụ:

- name là chuỗi bắt buộc, phải có từ 3 đến 40 ký tự và khớp pattern.
- owner dùng OwnerPicker để chọn Group trong Catalog, giảm lỗi nhập entity reference thủ công.
- repoUrl dùng RepoUrlPicker, giới hạn host được chọn là github.com.
- title và description cung cấp nhãn và hướng dẫn trực tiếp trên form.

JSON Schema định nghĩa kiểu dữ liệu, trường bắt buộc và các ràng buộc. ui:field thay giao diện nhập liệu mặc định bằng custom field extension. ui:options cấu hình hành vi của field đó.

### 2.3. Validation diễn ra trước khi tạo task

Các ràng buộc phổ biến:

| Thuộc tính | Công dụng | Ví dụ |
| --- | --- | --- |
| type | Kiểu dữ liệu | string, number, boolean, array, object |
| required | Trường bắt buộc | required: [name, owner] |
| minLength / maxLength | Giới hạn độ dài chuỗi | Tên service tối đa 40 ký tự |
| pattern | Biểu thức chính quy | Tên chỉ gồm chữ thường, số và dấu gạch ngang |
| enum | Danh sách lựa chọn | Java 17 hoặc Java 21 |
| minimum / maximum | Giới hạn số | replicas từ 1 đến 10 |
| default | Giá trị khởi tạo | environment: development |
| format | Định dạng dữ liệu | email, uri, date-time tùy schema |

Frontend hiển thị lỗi để người dùng sửa ngay tại trường liên quan. Backend cũng xác thực dữ liệu khi tiếp nhận task; không được coi validation ở trình duyệt là ranh giới bảo mật. Client có thể gửi request trực tiếp qua API, vì vậy mọi dữ liệu quan trọng phải được kiểm tra ở backend/action và hệ thống đích.

Không đặt default cho giá trị có tác động lớn nếu người dùng cần quyết định rõ ràng. Ví dụ, mặc định deploy vào production hoặc tự chọn quyền admin có thể tạo ra hành động ngoài ý muốn.

### 2.4. Chia form thành nhiều bước

Nên chia form theo trình tự người dùng cần ra quyết định:

1. Thông tin cơ bản và owner.
2. Repository và nơi lưu source code.
3. Runtime, môi trường hoặc tùy chọn triển khai.

Mỗi step nên chỉ hỏi một nhóm thông tin liên quan. Description của step giải thích mục tiêu; description của property giải thích định dạng và ví dụ. Các bước có thể điều kiện hóa bằng trường when dựa trên dữ liệu ở bước trước.

Ví dụ chọn cloud provider trước, sau đó chỉ hiển thị cấu hình tương ứng:

```yaml
parameters:
  - title: Chọn cloud
    required:
      - cloudProvider
    properties:
      cloudProvider:
        title: Cloud provider
        type: string
        enum:
          - AWS
          - GCP
          - Azure

  - title: Cấu hình AWS
    when: ${{ parameters.cloudProvider === 'AWS' }}
    required:
      - awsRegion
    properties:
      awsRegion:
        title: AWS region
        type: string

  - title: Cấu hình GCP
    when: ${{ parameters.cloudProvider === 'GCP' }}
    required:
      - gcpProjectId
    properties:
      gcpProjectId:
        title: GCP project ID
        type: string
```

Frontend wizard và backend validation cùng đánh giá điều kiện when. Khi step bị ẩn, dữ liệu của step đó không được gửi trong tập parameters cuối cùng. Hãy bảo đảm trường điều kiện được xác thực ở một step trước đó, không để người dùng bỏ qua bước kiểm tra bằng cách gửi request tùy chỉnh.

## 3. Nhập liệu động và custom field

### 3.1. Picker giúp giảm lỗi đầu vào

Các field extension thường dùng:

- OwnerPicker: chọn User hoặc Group trong Software Catalog.
- RepoUrlPicker: chọn SCM host, organization/project và repository.
- EntityPicker: chọn entity hiện có trong Catalog.
- EntityNamePicker: hỗ trợ nhập tên entity theo quy tắc.
- Secret: nhập dữ liệu nhạy cảm theo cơ chế secret của Scaffolder.

Picker giúp form sử dụng dữ liệu đã được quản lý trong Backstage. Tuy nhiên, backend action vẫn phải kiểm tra giá trị nhận được và quyền của caller tại hệ thống đích.

### 3.2. Giá trị người dùng đăng nhập

Template có thể dùng các thông tin user đã đăng nhập làm gợi ý đầu vào, ví dụ tên hiển thị hoặc email. Những giá trị này hữu ích để điền sẵn form, nhưng không nên dùng chúng làm bằng chứng quyền truy cập. Backend phải lấy identity từ credential đã xác thực thay vì tin một field do browser gửi.

Nếu owner được mặc định là user đang đăng nhập, hãy kiểm tra resolver và Catalog identity đã được cấu hình đúng; đồng thời cho phép người dùng chọn Group nếu Component cần thuộc quyền sở hữu của cả nhóm.

### 3.3. Không tin dữ liệu đầu vào chỉ vì form có picker

Một client có thể gọi API mà không dùng giao diện Create. Vì vậy:

- Xác minh entity reference và repository URL ở backend/action.
- Chỉ cho phép host SCM nằm trong danh sách integration đã cấu hình.
- Kiểm tra caller có quyền tạo repository, project, cloud resource hoặc namespace.
- Không dùng tên service làm đường dẫn filesystem hay câu lệnh shell nếu chưa validate/escape.
- Không để parameter điều khiển URL hoặc action có thể truy cập tài nguyên nội bộ tùy ý.

## 4. Thu thập và bảo vệ secrets

### 4.1. Dùng Secret field cho dữ liệu nhạy cảm

Nếu template thực sự cần người dùng cung cấp token hoặc password, dùng field Secret:

```yaml
parameters:
  - title: Thông tin xác thực
    description: Nhập token triển khai được cấp cho service.
    required:
      - deployToken
    properties:
      deployToken:
        title: Deployment token
        type: string
        ui:field: Secret
```

Giá trị Secret được che trong bước Review và không được cung cấp như parameter thông thường qua REST endpoint. Trong template, đọc giá trị bằng secrets thay vì parameters:

```yaml
steps:
  - id: deploy
    name: Triển khai service
    action: platform:deploy
    input:
      token: ${{ secrets.deployToken }}
```

Secret phải được chuyển thẳng tới action cần dùng. Không ghi token vào output, metadata Component, file skeleton, URL hoặc log. Không dùng debug:log để in toàn bộ input của action.

Scaffolder tự động che secret trong log và chỉ cung cấp secret cho backend actions, không đưa giá trị thô về frontend. Custom action vẫn phải tránh ghi secret vào output, exception message hoặc log do chính action tạo ra.

### 4.2. Phân biệt parameters và secrets

| Dữ liệu | Cách tham chiếu trong template | Ví dụ |
| --- | --- | --- |
| Dữ liệu biểu mẫu thông thường | parameters | Tên service, owner, environment |
| Dữ liệu bí mật từ Secret field | secrets | Access token, password |
| Output của step trước | steps | Repository URL, entity reference |
| Dữ liệu trong mỗi lần lặp | each | Giá trị của phần tử đang xử lý |

Secret không nên được truyền qua parameters vì giá trị có thể được trả về ở các endpoint hoặc hiển thị trong Review theo cách của dữ liệu thông thường.

### 4.3. Secrets schema cho task tạo qua API

Nếu task được tạo bằng API hoặc CI/CD, không có giao diện Secret field để xác thực đầu vào. Có thể khai báo schema cho secrets trong template để yêu cầu secret bắt buộc:

```yaml
spec:
  secrets:
    schema:
      required:
        - NPM_TOKEN
      properties:
        NPM_TOKEN:
          type: string
          description: Token được cấp quyền publish package.
```

Action dùng secret bằng secrets context:

```yaml
steps:
  - id: publish
    action: npm:publish
    input:
      packageName: ${{ parameters.packageName }}
      token: ${{ secrets.NPM_TOKEN }}
```

Khi task được tạo mà thiếu secret bắt buộc, backend trả lỗi validation thay vì chạy các step thiếu credential. Cần cấu hình secret injection trong client/server phù hợp; không đưa giá trị thật vào source code hoặc tài liệu.

## 5. Trang Review — điểm xác nhận trước khi chạy

### 5.1. Review hiển thị điều gì?

Sau khi các parameter step hợp lệ, wizard chuyển tới trang Review. Trang này tóm tắt dữ liệu người dùng đã nhập để họ kiểm tra trước khi gửi yêu cầu tạo task.

Người dùng nên kiểm tra:

- Tên Component và mô tả.
- Owner hoặc Group chịu trách nhiệm.
- Repository host, organization và repository name.
- Runtime, môi trường và các tùy chọn triển khai.
- Những lựa chọn có tác động như public/private repository hoặc production deployment.

Nếu thông tin chưa đúng, người dùng có thể quay lại step tương ứng để chỉnh sửa. Review không phải nơi thay đổi template hoặc thực thi action; đây là bước xác nhận dữ liệu đầu vào cuối cùng.

### 5.2. Secret được che trong Review

Các trường dùng Secret field được tự động che trong Review. Người dùng có thể xác nhận rằng đã cung cấp credential nhưng không cần hiển thị giá trị thô.

Không đưa secret vào description, default value hoặc field thông thường với mục đích che bằng CSS. Hãy dùng cơ chế Secret của Scaffolder và chỉ truyền giá trị qua secrets context.

### 5.3. Tùy chỉnh nhãn nút

Template có thể thay nhãn các nút Back, Review và Create bằng spec.presentation.buttonLabels. Ví dụ, nếu workflow cập nhật cấu hình hiện có, có thể đổi Create thành Update:

```yaml
spec:
  presentation:
    buttonLabels:
      backButtonText: Quay lại
      reviewButtonText: Kiểm tra
      createButtonText: Cập nhật
```

Đổi nhãn chỉ thay đổi nội dung giao diện. Nó không thay đổi logic action, không thêm bước xác nhận khác và không biến một thao tác nguy hiểm thành an toàn. Nếu workflow tạo repository hoặc triển khai, nhãn phải mô tả đúng hành động thực tế.

## 6. Khởi tạo Scaffolder task

### 6.1. Người dùng xác nhận Create

Khi người dùng nhấn Create trên trang Review, frontend gửi dữ liệu tới Scaffolder backend. Backend kiểm tra template, parameter values, secrets, credential và quyền cần thiết; nếu hợp lệ, backend tạo một task và trả về định danh task.

Mỗi lần chạy có task ID riêng. Task ghi nhận:

- Template được dùng.
- Người tạo và thời điểm tạo.
- Parameter values cần cho lần chạy.
- Trạng thái tổng thể.
- Danh sách step và trạng thái thực thi.
- Output và các event/log liên quan.

Task ID giúp frontend mở trang tiến trình, tải log, truy vấn trạng thái và thực hiện thao tác cancel/retry theo quyền được cấp.

### 6.2. Dry-run khác với task thực thi

Template Editor có thể chạy dry-run để kiểm tra form, biểu thức, file được render và log của action. API v2 cung cấp POST /api/scaffolder/v2/dry-run. Quyền templateDryRunPermission kiểm soát việc gửi inline dry-run; request trực tiếp còn cần taskCreatePermission và mỗi action được chạy vẫn chịu actionExecutePermission. Dry-run không tương đương với việc người dùng nhấn Create để tạo task thật. Kết quả dry-run hữu ích để phát hiện lỗi trước khi công bố template, nhưng cần kiểm tra action có hỗ trợ chế độ dry-run và không tạo tác động thật ngoài ý muốn.

### 6.3. Task API

Scaffolder backend cung cấp API v2. Base path mặc định thường là /api/scaffolder:

| Method | Endpoint | Mục đích |
| --- | --- | --- |
| POST | /api/scaffolder/v2/tasks | Tạo task từ template và parameter values. |
| GET | /api/scaffolder/v2/tasks | Liệt kê task, có thể lọc theo người tạo/trạng thái. |
| GET | /api/scaffolder/v2/tasks/:taskId | Đọc chi tiết một task. |
| GET | /api/scaffolder/v2/tasks/:taskId/eventstream | Nhận event/log theo luồng. |
| GET | /api/scaffolder/v2/tasks/:taskId/events | Đọc snapshot event/log. |
| POST | /api/scaffolder/v2/tasks/:taskId/cancel | Gửi yêu cầu hủy task đang chạy. |
| POST | /api/scaffolder/v2/tasks/:taskId/retry | Chạy lại task từ điểm lỗi nếu được hỗ trợ. |

Các endpoint API yêu cầu bearer credential hợp lệ và permission policy tương ứng. Base path có thể thay đổi nếu backend được triển khai dưới một URL khác; hãy kiểm tra backend.baseUrl và API docs của phiên bản đang dùng.

Ví dụ kiểm tra task list:

```bash
curl -i \
  -H "Authorization: Bearer <BACKSTAGE_TOKEN>" \
  "http://localhost:7007/api/scaffolder/v2/tasks?limit=20&offset=0"
```

Ví dụ tạo task thường nhận template reference cùng values và secrets. Client tích hợp nên dùng schema/API client đúng phiên bản thay vì tự đoán cấu trúc payload. Khi API trả HTTP 201, hãy lưu task ID để tiếp tục theo dõi.

### 6.3. Task không phải một request đồng bộ dài

Request tạo task thường kết thúc khi backend chấp nhận và tạo task. Các action thực thi ở background; frontend dùng task ID để theo dõi. Vì vậy:

- HTTP 201 có nghĩa task đã được tạo, không có nghĩa repository đã tạo xong.
- Task có thể ở trạng thái open trước khi worker bắt đầu xử lý.
- Người dùng cần chờ task completed và kiểm tra output trước khi coi workflow thành công.
- Nếu browser đóng, task vẫn có thể tiếp tục ở backend tùy cấu hình và tình trạng worker.

## 7. Theo dõi tiến trình và đọc kết quả

### 7.1. Task status

Các trạng thái thường gặp:

| Trạng thái | Ý nghĩa |
| --- | --- |
| open | Task đã được tạo và đang chờ xử lý. |
| processing | Worker đang thực thi task. |
| completed | Task đã hoàn tất thành công. |
| failed | Một step hoặc quá trình thực thi thất bại. |
| cancelled | Task đã bị hủy. |
| skipped | Thường là trạng thái của step bị bỏ qua, ví dụ do điều kiện if không thỏa mãn. |

Task có thể thay đổi trạng thái trong quá trình thực thi. Không nên chỉ dựa vào một lần đọc trạng thái khi task đang chạy; hãy theo dõi event stream hoặc truy vấn lại task.

### 7.2. Xem log theo từng step

Trang tiến trình hiển thị các step theo thứ tự trong template. Khi một step thất bại, người dùng có thể mở step đó để xem log và xác định:

- Action nào đã chạy.
- Input nào không hợp lệ hoặc thiếu.
- Backend integration nào không kết nối được.
- Credential hoặc quyền ở SCM/cloud có bị từ chối không.
- Step trước có tạo output cần thiết cho step sau không.

Log là công cụ chẩn đoán, không phải nơi lưu bí mật. Custom action cần tránh in token, password, private key hoặc toàn bộ object input chứa secret.

### 7.3. Success và output links

Khi task hoàn tất, frontend chuyển sang trang success. Template có thể công bố các output link trong spec.output:

```yaml
output:
  links:
    - title: Mở repository
      url: ${{ steps.publish.output.remoteUrl }}
    - title: Mở Component trong Catalog
      icon: catalog
      entityRef: ${{ steps.register.output.entityRef }}
```

Output giúp người dùng chuyển tới repository vừa tạo hoặc trang Catalog của Component. Task completed chỉ cho biết chuỗi action kết thúc thành công theo kết quả của các action; nhóm ứng dụng vẫn cần kiểm tra repository, CI pipeline, catalog registration và cấu hình runtime theo yêu cầu dự án.

## 8. Hủy, retry và bắt đầu lại

### 8.1. Cancel — dừng task đang chạy

Người dùng có thể nhấn Cancel trong giao diện khi task đang chạy. Scaffolder gửi tín hiệu abort tới task; các step tiếp theo sẽ không được thực thi. Step hiện tại chỉ dừng ngay nếu action đó hỗ trợ cancellation.

Điều này có nghĩa một action đang gọi API bên ngoài hoặc đang chạy lệnh không hỗ trợ abort có thể cần thời gian để kết thúc. Hủy task không bảo đảm tự động hoàn tác những thay đổi đã được thực hiện trước đó, ví dụ repository đã tạo hoặc resource cloud đã được provision.

Nếu workflow cần rollback, hãy thiết kế action bù trừ riêng hoặc quy trình cleanup rõ ràng; không giả định Cancel sẽ xóa mọi tài nguyên đã tạo.

### 8.2. Retry — tiếp tục từ điểm lỗi

Retry dùng để chạy lại task thất bại từ điểm mà quá trình đã dừng theo khả năng của task backend. Nó hữu ích khi nguyên nhân lỗi đã được khắc phục, ví dụ credential SCM hết hạn đã được cập nhật hoặc dịch vụ ngoài tạm thời không khả dụng.

Trước khi retry:

1. Mở log của step lỗi.
2. Xác định nguyên nhân và sửa cấu hình/credential cần thiết.
3. Kiểm tra action trước đó có tạo tài nguyên một phần hay không.
4. Xác nhận action có thể chạy lặp mà không tạo dữ liệu trùng hoặc ghi đè ngoài ý muốn.
5. Retry và theo dõi task mới/tiến trình tiếp tục theo hành vi của phiên bản backend.

Task recovery/retry có thể làm action được gọi lại trong một số tình huống lỗi lưu trạng thái. Vì vậy custom action nên có tính idempotent hoặc kiểm tra trạng thái tài nguyên trước khi tạo lại.

### 8.3. Start Over — tạo một lần chạy mới

Start Over trong Task List tạo một lần thực thi mới từ template cũ và điền sẵn các parameter values của lần trước. Người dùng có thể chỉnh sửa giá trị trước khi chạy lại.

Start Over hữu ích khi:

- Muốn đổi tên repository hoặc owner.
- Muốn thay đổi runtime hoặc môi trường.
- Muốn tạo một service khác từ cùng template.
- Task trước đã hoàn tất nhưng cần chạy quy trình mới.

### 8.4. So sánh ba thao tác

| Thao tác | Mục tiêu | Dữ liệu đầu vào | Kết quả |
| --- | --- | --- | --- |
| Cancel | Dừng task đang chạy | Task ID hiện tại | Task nhận tín hiệu hủy; action hiện tại có thể cần hỗ trợ abort. |
| Retry | Tiếp tục xử lý task lỗi | Task ID đã thất bại | Chạy lại từ điểm lỗi theo khả năng backend. |
| Start Over | Tạo một lần chạy mới | Template và parameter values cũ làm dữ liệu gợi ý | Task mới với ID mới; người dùng có thể sửa form. |

Không dùng Retry như cách thay đổi parameter của lần chạy trước. Nếu cần thay đổi input, dùng Start Over để mở lại form và tạo một task mới.

## 9. Quyền truy cập task và action

Scaffolder tích hợp với Backstage Permission Framework. Tổ chức có thể tách quyền tạo task, đọc task, hủy task và thực thi action.

| Permission | Kiểm soát |
| --- | --- |
| taskCreatePermission | Ai được tạo task/chạy template. |
| taskReadPermission | Ai được xem task và log. |
| taskCancelPermission | Ai được hủy task. |
| actionExecutePermission | Ai được thực thi một action cụ thể. |
| templateParameterReadPermission | Ai được xem các parameter được bảo vệ theo policy. |
| templateStepReadPermission | Ai được xem step được bảo vệ theo policy. |

Có thể dùng điều kiện task owner để giới hạn người dùng chỉ xem và hủy task do chính họ tạo; nhóm vận hành có thể được cấp quyền xem nhiều task hơn. Quyền đọc và quyền hủy là hai quyết định riêng.

Template cũng có thể gắn tag permission vào parameter hoặc step bằng backstage:permissions. Permission policy có thể dùng tag đó để ẩn dữ liệu đầu vào hoặc step nhạy cảm với một số người dùng. Việc gắn tag chưa tự cấp quyền; backend permission policy phải xử lý permission tương ứng.

Không nên cho mọi người dùng xem mọi task nếu log có thể chứa thông tin nội bộ. Cần kiểm tra cả log, output, secret handling và audit events theo cùng chính sách truy cập.

## 10. Ví dụ workflow: khởi tạo Spring Boot service

Ví dụ dưới đây thể hiện luồng đầu vào, review, task và kết quả. Phần metadata chỉ được rút gọn để tập trung vào quy trình thực thi.

### 10.1. Template YAML

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: spring-boot-service
  title: Spring Boot Service
  description: Tạo backend service theo chuẩn nền tảng DEVOPS_BACKSTAGE.
spec:
  owner: group:default/platform-engineering
  type: service

  parameters:
    - title: Thông tin service
      description: Nhập tên service và chọn nhóm vận hành.
      required:
        - name
        - owner
      properties:
        name:
          title: Tên service
          type: string
          description: Ví dụ orders-api.
          minLength: 3
          maxLength: 40
          pattern: '^[a-z][a-z0-9-]+$'
        owner:
          title: Nhóm sở hữu
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              kind: Group

    - title: Repository
      description: Chọn nơi tạo source code.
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
      name: Tạo source code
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
        description: Spring Boot service ${{ parameters.name }}
        defaultBranch: main

    - id: register
      name: Đăng ký Component
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml

  output:
    links:
      - title: Mở repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Mở Component trong Catalog
        icon: catalog
        entityRef: ${{ steps.register.output.entityRef }}
```

### 10.2. Người dùng trải qua các bước nào?

1. Mở Create và chọn Spring Boot Service.
2. Nhập tên service, chọn Group owner.
3. Chọn GitHub organization và repository name.
4. Kiểm tra validation của tên và các trường bắt buộc.
5. Tới Review, xác nhận tên, owner và repository.
6. Nhấn Create để gửi yêu cầu tới Scaffolder backend.
7. Nhận task ID và theo dõi các step fetchBase, publish và register.
8. Khi task completed, mở repository và Component từ output links.

### 10.3. Điều gì xảy ra ở backend?

- Scaffolder nhận template reference và parameter values.
- Task mới được tạo với ID riêng.
- fetch:template tạo file từ skeleton và render values.
- publish:github tạo repository bằng credential đã cấu hình.
- catalog:register đăng ký Component descriptor vào Software Catalog.
- Output links được lưu cùng kết quả task để frontend hiển thị.

Nếu publish:github thất bại, register sẽ không chạy vì step trước chưa hoàn thành. Người vận hành cần xem log của publish, kiểm tra quyền SCM và quyết định Retry hay Start Over theo tình trạng tài nguyên.

## 11. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Template không mở được wizard | Template chưa được Catalog ingest hoặc schema parameters sai. | Kiểm tra entity Template, backend log và JSON Schema. |
| Form không cho tiếp tục | Thiếu required field hoặc giá trị không khớp type/pattern/enum. | Đọc lỗi dưới field, nhập giá trị hợp lệ và kiểm tra schema. |
| Picker không có kết quả | Catalog không có entity phù hợp hoặc SCM integration chưa cấu hình. | Kiểm tra Catalog entities, catalogFilter, allowedHosts và integration. |
| Review không hiện đúng dữ liệu | Form schema hoặc field extension không trả giá trị như mong đợi. | Kiểm tra parameter names, custom field và values được submit. |
| Secret bị thiếu trong action | Action tham chiếu parameters thay vì secrets hoặc client không gửi secret. | Dùng Secret field, tham chiếu secrets.<name> và kiểm tra secrets schema. |
| Nhấn Create nhưng task không được tạo | Permission taskCreate bị từ chối, backend validation lỗi hoặc request thiếu dữ liệu. | Kiểm tra response API, permission policy và backend log. |
| Task ở trạng thái open quá lâu | Worker chưa nhận task, queue/backend scheduler có vấn đề. | Kiểm tra Scaffolder backend worker, task broker và heartbeat. |
| Task processing nhưng không có log mới | Action đang chờ hệ thống ngoài hoặc không phát event trong thời gian dài. | Kiểm tra log backend/action, timeout và kết nối upstream. |
| Task failed ở publish step | Credential hoặc quyền SCM không đủ, repository trùng tên hoặc provider lỗi. | Đọc log step, kiểm tra SCM integration và repository state trước khi retry. |
| Task bị hủy nhưng tài nguyên vẫn tồn tại | Action đã tạo tài nguyên trước khi nhận abort hoặc không hỗ trợ cancellation. | Kiểm tra hệ thống đích và thực hiện cleanup/rollback theo quy trình. |
| Retry tạo repository trùng | Action không idempotent hoặc lần chạy trước đã tạo tài nguyên nhưng chưa ghi nhận output. | Kiểm tra repository hiện hữu và thiết kế action có thể chạy lặp an toàn. |
| Người dùng không xem được task của đồng nghiệp | taskRead policy giới hạn theo task owner. | Xác minh identity và điều chỉnh permission policy cho vai trò vận hành nếu cần. |
| Người dùng xem được task nhưng không hủy được | taskCancelPermission tách biệt với quyền đọc. | Cấp quyền cancel phù hợp hoặc giới hạn hủy theo owner. |
| Output link bị thiếu | Step output không được tạo hoặc expression tham chiếu sai step ID. | Kiểm tra step output schema, tên ID và output mapping. |

## 12. Bài thực hành: khởi tạo task và theo dõi tiến trình

### Đề bài

DEVOPS_BACKSTAGE cung cấp template tạo service. Người dùng cần nhập tên, owner và repository; sau khi xác nhận, Scaffolder tạo repository, đăng ký Component rồi trả liên kết kết quả.

Hãy mô phỏng một lần chạy và xử lý ba tình huống: thành công, lỗi ở bước publish và người dùng hủy khi task đang chạy.

### Bước 1. Hoàn thiện parameters

- Khai báo một step cho tên service và owner.
- Khai báo một step cho repository.
- Dùng required, pattern và picker để kiểm soát đầu vào.
- Viết description cho từng step và property.

### Bước 2. Kiểm tra Review

- Chọn một tên service hợp lệ.
- Chọn Group có trong Catalog.
- Chọn GitHub host và repository name.
- Xác nhận Review hiển thị đúng các giá trị.
- Kiểm tra không có secret nào bị hiển thị trong dữ liệu thông thường.

### Bước 3. Tạo và theo dõi task

- Nhấn Create.
- Ghi lại task ID được trả về.
- Quan sát task chuyển từ open sang processing rồi completed.
- Mở log của từng step.
- Xác nhận output có repository URL và entity reference.

### Bước 4. Mô phỏng lỗi publish

- Dùng credential sandbox không có quyền tạo repository hoặc một repository name đã tồn tại.
- Tạo task và xác nhận publish step thất bại.
- Đọc log, xác định lỗi và kiểm tra repository có được tạo một phần không.
- Sau khi khắc phục nguyên nhân, chọn Retry nếu phù hợp; nếu cần thay đổi input, dùng Start Over.

### Bước 5. Mô phỏng Cancel

- Chạy một task có action mất thời gian trong môi trường thử nghiệm.
- Nhấn Cancel khi task đang processing.
- Quan sát trạng thái cancelled và kiểm tra step tiếp theo không chạy.
- Kiểm tra hệ thống đích để xác định action hiện tại có tạo tài nguyên trước khi dừng hay không.

### Tiêu chí hoàn thành

- [ ] Mô tả được luồng Create từ chọn template tới Review và task.
- [ ] Khai báo parameters và validation phù hợp.
- [ ] Phân biệt parameters và secrets.
- [ ] Giải thích được task ID và các trạng thái chính.
- [ ] Đọc được log theo step và xác định nguyên nhân lỗi.
- [ ] Phân biệt Cancel, Retry và Start Over.
- [ ] Kiểm tra output links sau khi task hoàn tất.
- [ ] Giải thích được taskCreate, taskRead, taskCancel và actionExecute permissions.

### Câu hỏi tự kiểm tra

**1. Người dùng nhập xong form thì task đã chạy chưa?**

Chưa. Người dùng phải xem Review và xác nhận Create; lúc đó frontend mới gửi yêu cầu tạo task.

**2. Review page dùng để làm gì?**

Để người dùng kiểm tra các parameter values trước khi thực thi. Họ có thể quay lại sửa dữ liệu nếu thấy sai.

**3. Secret field được tham chiếu như parameter thông thường không?**

Không. Giá trị Secret được tham chiếu qua secrets context, được che trong Review và không nên ghi vào log hoặc output.

**4. HTTP 201 khi tạo task có nghĩa workflow đã thành công không?**

Không. HTTP 201 xác nhận task đã được tạo. Các step vẫn đang chạy hoặc chờ worker xử lý.

**5. Cancel có hoàn tác repository đã tạo không?**

Không tự động. Cancel gửi tín hiệu abort; action hiện tại chỉ dừng nếu hỗ trợ cancellation. Tài nguyên đã tạo có thể cần cleanup riêng.

**6. Khi nào dùng Retry và khi nào dùng Start Over?**

Retry phù hợp khi muốn tiếp tục task lỗi từ điểm dừng sau khi khắc phục nguyên nhân. Start Over tạo task mới, dùng lại parameter values cũ để người dùng chỉnh sửa.

**7. Vì sao cần phân biệt taskRead và taskCancel?**

Quyền xem log không đồng nghĩa quyền dừng công việc. Tổ chức có thể cho người dùng xem task của mình và chỉ cho một số vai trò vận hành hủy task.

## Tài liệu tham khảo

- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/): chọn template, nhập dữ liệu, Review, Create, Success, Failure, Task List, Cancel và Start Over.
- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/): parameters, JSON Schema, multi-step forms, secrets, steps, output và presentation.
- [Backstage — Scaffolder Tasks API](https://backstage.io/docs/features/software-templates/api/tasks/): tạo, liệt kê, đọc, hủy, retry và lấy event/log của task.
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/): quyền task, parameter, step và action.
- [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/): cấu hình Scaffolder, task recovery và workspace.
- [Backstage — Audit Events](https://backstage.io/docs/features/software-templates/audit-events/): audit event cho template, action và task.

## Kết luận

Scaffolder workflow nhận dữ liệu qua parameters form, kiểm tra schema, cho người dùng xem lại ở Review rồi mới tạo task để backend thực thi các step. Task có ID và vòng đời riêng, cung cấp log, trạng thái, output cùng các thao tác cancel, retry và start over. Với DEVOPS_BACKSTAGE, thiết kế form rõ ràng, bảo vệ secrets, kiểm soát quyền task/action và theo dõi từng step giúp quy trình tự phục vụ dễ kiểm tra, có thể khắc phục lỗi và vận hành an toàn.
