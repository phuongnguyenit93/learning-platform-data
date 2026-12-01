# Chẩn đoán template không hiển thị, action chưa đăng ký hoặc task thất bại

## 1. Mục tiêu và phạm vi

Backstage Software Templates giúp đội Platform Engineering cung cấp quy trình tự phục vụ để tạo service, repository, pipeline, tài liệu hoặc yêu cầu triển khai. Một template chỉ hữu ích khi lập trình viên tìm thấy nó trong portal, Scaffolder nhận diện được mọi action và task hoàn thành với kết quả có thể kiểm chứng.

Bài này hướng dẫn chẩn đoán ba nhóm lỗi thường gặp:

1. **Template không hiển thị:** entity Template chưa được Catalog ingest, bị lỗi xử lý, bị lọc khỏi giao diện hoặc người dùng không có quyền xem.
2. **Custom action chưa đăng ký:** template tham chiếu action ID mà Scaffolder backend chưa nạp, action module khởi tạo lỗi hoặc contract không tương thích.
3. **Scaffolder task thất bại:** input validation, permission, credential, network, API ngoài, timeout hoặc side effect một phần làm task dừng giữa chừng.

Sau bài học, người học có thể:

- Lần theo đường đi từ file template đến Catalog entity và trang Create trong portal.
- Kiểm tra catalog location, entity processing status và lỗi ingestion.
- Phân biệt lỗi frontend visibility với lỗi backend Scaffolder.
- Xác minh custom action ID, backend module registration và schema.
- Đọc task/step logs để xác định bước lỗi đầu tiên.
- Chẩn đoán permission, identity, network, credential và external API.
- Xử lý partial side effect, retry, idempotency và task recovery an toàn.
- Viết incident record có timeline, evidence, root cause và biện pháp ngăn tái diễn.

Phạm vi của bài là Backstage Software Catalog, Software Templates và Scaffolder. Các ví dụ cần được điều chỉnh theo phiên bản Backstage, backend system và permission policy của workspace đang vận hành.

## 2. Luồng hoạt động cần hiểu trước khi điều tra

Template không đi thẳng từ file YAML vào form của người dùng. Nó đi qua nhiều thành phần:

~~~mermaid
flowchart TD
    A[Template YAML in Git or URL] --> B[Catalog Location]
    B --> C[Catalog Provider / Processor]
    C --> D[Catalog Entity: kind Template]
    D --> E[Scaffolder frontend queries templates]
    E --> F[User opens template form]
    F --> G[Scaffolder backend creates task]
    G --> H[Task steps and action registry]
    H --> I[Custom action / built-in action]
    I --> J[External API or SCM / CI system]
    J --> K[Task output and result]
~~~

Các lớp có thể lỗi độc lập:

| Lớp | Thành phần | Dấu hiệu thường thấy |
| --- | --- | --- |
| Source | Git repository, URL, file template | URL sai, file không tồn tại, YAML lỗi |
| Catalog ingestion | Location, provider, processor | Entity không được tạo hoặc processing error |
| Catalog visibility | Entity filter, permission, owner | Template có trong Catalog nhưng người dùng không thấy |
| Scaffolder frontend | Plugin page, route, API connection | Trang Create lỗi hoặc không tải danh sách |
| Scaffolder backend | Plugin/module, action registry | Action ID không được nhận diện |
| Task execution | Task runner, action handler | Task dừng ở một step |
| External dependency | SCM, CI, deployment API, secret provider | Timeout, 401/403, 429, 5xx |

Không bắt đầu bằng việc sửa template khi chưa xác định lớp nào đang lỗi. Hãy tìm bằng chứng gần nhất với triệu chứng trước.

## 3. Thu thập thông tin ban đầu

Trước khi thay đổi cấu hình, ghi:

- Thời điểm bắt đầu và múi giờ.
- Backstage version/build và deployment revision.
- URL portal, route và người dùng/nhóm bị ảnh hưởng.
- Template entity reference nếu biết.
- Source repository, branch, path hoặc catalog location.
- Task ID nếu task đã được tạo.
- Action ID và step ID bị lỗi.
- Environment, namespace/cluster hoặc external system liên quan.
- Request/correlation ID từ frontend, backend hoặc hệ thống ngoài.
- Thay đổi gần nhất: template, catalog location, backend module, permission policy, credential hoặc network.

Không yêu cầu người dùng gửi access token, cookie, mật khẩu, private key hoặc toàn bộ secret-bearing configuration. Nếu cần chia sẻ log, redacted trước.

### 3.1. Phân loại phạm vi ảnh hưởng

| Quan sát | Phạm vi có khả năng |
| --- | --- |
| Một template không hiển thị, template khác vẫn dùng được | Source, YAML hoặc Catalog entity của template đó |
| Tất cả template không hiển thị | Catalog query, Scaffolder frontend, permission hoặc backend API |
| Template hiển thị nhưng chỉ một action ID lỗi | Action registration hoặc template/action contract |
| Mọi task đều không tạo được | Scaffolder backend, task storage, permission hoặc infrastructure |
| Task chỉ lỗi ở một external system | Credential, network hoặc API dependency |
| Chỉ một nhóm người dùng bị ảnh hưởng | Identity resolver, group membership hoặc permission policy |

Đây là hướng khoanh vùng ban đầu, không phải kết luận nguyên nhân.

## 4. Template không hiển thị: kiểm tra source và Catalog ingestion

### 4.1. Xác minh file template

Mở đúng file trong repository hoặc location được đăng ký. Kiểm tra:

- File YAML có parse được không?
- Có đúng `apiVersion` và `kind: Template` không?
- Có `metadata.name`, `spec.type` và `spec.owner` không?
- Các trường `parameters`, `steps`, `output` có đúng cấu trúc không?
- Action ID trong từng step có tồn tại trong backend registry không?
- Các biểu thức template có tham chiếu đúng tên parameter/step/output không?
- Có ký tự tab, indentation sai hoặc duplicate YAML key không?

Ví dụ phần đầu của một Software Template:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-node-service
  title: Tạo Node.js service
  description: Khởi tạo service theo chuẩn Platform Engineering
  tags:
    - nodejs
    - service
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Thông tin service
      required:
        - name
      properties:
        name:
          title: Tên service
          type: string
          minLength: 3
          maxLength: 40
  steps:
    - id: log-input
      name: Kiểm tra input
      action: debug:log
      input:
        message: 'Đang tạo service ${{ parameters.name }}'
~~~

Đây là ví dụ cấu trúc tối giản. Một template production cần thêm validation, policy, action thực tế, output và tài liệu vận hành.

### 4.2. Xác minh catalog location

Catalog phải biết nơi chứa entity. Kiểm tra location đã đăng ký có trỏ tới đúng file hoặc repository path không:

- URL đúng host, repository, branch và path.
- Credential đọc repository còn hiệu lực nếu source private.
- Location type phù hợp với nguồn.
- Provider/refresh schedule có hoạt động.
- Catalog backend có thể truy cập source từ network của nó.
- File không bị đổi tên hoặc di chuyển mà location vẫn trỏ đường dẫn cũ.

Nếu location được quản lý bằng cấu hình hoặc API, kiểm tra trong Catalog UI/API theo quyền được cấp. Không tự đăng ký trùng location nhiều lần để thử vận may; điều đó có thể tạo duplicate entity hoặc làm việc điều tra phức tạp hơn.

### 4.3. Kiểm tra entity trong Catalog

Tìm entity theo kind/name/namespace. Template thường được lưu như entity có `kind: Template`. Kiểm tra:

- Entity có xuất hiện không?
- Entity reference có đúng dạng `template:default/create-node-service` không?
- Owner và namespace có đúng không?
- Entity có processing errors hoặc status condition không?
- Metadata annotations/source location có chỉ về file đang kiểm tra không?
- Entity được refresh gần nhất khi nào?

Nếu Catalog entity không tồn tại, điều tra ingestion trước. Nếu entity tồn tại nhưng không xuất hiện trong Create page, chuyển sang kiểm tra frontend query, filters và permission.

### 4.4. Phân biệt Catalog entity và Scaffolder form

Template xuất hiện trong Catalog không bảo đảm người dùng nhìn thấy form hoặc có thể chạy task. Có thể xảy ra:

- Catalog ingest thành công nhưng Scaffolder frontend không được mount đúng route.
- Scaffolder frontend gọi API sai base URL hoặc bị reverse proxy chặn.
- Template bị lọc theo type/tag hoặc permission.
- User không có quyền đọc entity hoặc khởi tạo task.
- Frontend và backend không tương thích phiên bản.

Ghi nhận chính xác template có xuất hiện trong Catalog entity list hay không, rồi so sánh với Create page.

## 5. Template có trong Catalog nhưng không hiển thị trong portal

### 5.1. Kiểm tra Scaffolder frontend

Xác minh:

1. Scaffolder plugin đã được cài trong frontend app.
2. Scaffolder page được mount vào route dự kiến.
3. Navigation/menu link trỏ đúng route.
4. Frontend không có lỗi JavaScript khi mở Create page.
5. Request tới Backstage API không trả 401, 403, 404, 5xx hoặc CORS error.
6. Frontend và backend dùng base URL/reverse proxy nhất quán.

Trong Browser DevTools:

- **Console:** tìm lỗi render, import, route hoặc API client.
- **Network:** lọc request tới catalog/scaffolder API, xem status và response.
- **Application:** kiểm tra session state theo chính sách, không copy cookie ra ngoài.

Nếu mọi template đều biến mất sau một lần frontend release, ưu tiên kiểm tra plugin registration, route và API connectivity.

### 5.2. Kiểm tra filters

Create page có thể tổ chức template theo `spec.type`, tag, owner hoặc logic tùy biến. Kiểm tra:

- Người dùng đang xem đúng tab/category không?
- Template có `spec.type` và tags như UI mong đợi không?
- Filter có phân biệt chữ hoa/chữ thường hoặc giá trị cũ không?
- Template bị ẩn bởi custom frontend filter hay permission?
- Có cache phía frontend/API làm danh sách cũ không?

Không đổi `spec.type` ngẫu nhiên để làm template xuất hiện. Xác định filter đang dùng rồi sửa metadata theo taxonomy đã thống nhất.

### 5.3. Kiểm tra permission và identity

Backstage permission framework có thể giới hạn quyền đọc template, xem parameter/step hoặc tạo task. Tên permission và policy integration thay đổi theo phiên bản, vì vậy kiểm tra permission definitions và policy implementation đang dùng trong dự án.

Kiểm tra:

- User có được resolve thành Backstage identity không?
- Identity có user entity tương ứng trong Catalog không?
- Group membership đã được ingest và cập nhật chưa?
- Ownership metadata có đúng entity reference không?
- Permission policy có rule theo owner, group, environment hoặc template không?
- Backend có dùng đúng identity/delegation context khi đánh giá quyền không?

`spec.owner` là metadata sở hữu hỗ trợ quản trị và policy. Nó không tự cấp quyền truy cập. Không giải quyết lỗi permission bằng cách gán tất cả template cho một group admin.

## 6. Catalog ingestion errors thường gặp

| Dấu hiệu | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Location fetch failed | URL sai, DNS/TLS, credential hoặc network | Kiểm tra source URL và quyền đọc từ Catalog backend |
| YAML parse error | Indentation, kiểu dữ liệu hoặc duplicate key | Validate YAML và sửa file nguồn |
| Entity validation error | Thiếu field hoặc sai schema | So sánh entity với schema/version tương ứng |
| Entity không được refresh | Provider/refresh interval hoặc event không chạy | Kiểm tra provider logs và refresh mechanism |
| Duplicate entity | Nhiều location khai báo cùng entity reference | Xác định source of truth và loại location trùng theo quy trình |
| Owner unresolved | Group/user entity chưa tồn tại hoặc sai reference | Sửa entity reference hoặc ingestion của Group/User |
| Annotation/source stale | Location trỏ tới branch/path cũ | Cập nhật location và xác minh entity source |

Khi sửa source, theo dõi một chu kỳ refresh hoàn tất rồi xác nhận entity status. Không coi việc file YAML đã merge là bằng chứng Catalog đã ingest thành công.

## 7. Custom action chưa đăng ký: xác định đúng backend

Template có thể parse và hiển thị bình thường nhưng task thất bại ngay khi Scaffolder không tìm thấy action ID. Ví dụ:

```text
Action with ID 'deployment:create-request' is not registered
```

### 7.1. So sánh action ID trong template và code

Trong template:

~~~yaml
steps:
  - id: create-request
    name: Tạo deployment request
    action: deployment:create-request
    input:
      componentRef: ${{ parameters.componentRef }}
      environment: ${{ parameters.environment }}
~~~

Trong custom action:

~~~typescript
createTemplateAction({
  id: 'deployment:create-request',
  description: 'Tạo deployment request',
  schema: {
    input: {
      componentRef: z => z.string(),
      environment: z => z.enum(['development', 'staging', 'production']),
    },
  },
  async handler(ctx) {
    // Validate and perform the action.
  },
});
~~~

ID phải khớp chính xác, kể cả namespace và dấu gạch. `step.id` là định danh của bước trong template; `action` là ID đăng ký trong Scaffolder. Hai giá trị này có mục đích khác nhau.

### 7.2. Xác minh module được đăng ký

Với backend system mới, custom action thường được thêm qua module của plugin Scaffolder và extension point. Ví dụ khái quát:

~~~typescript
import { createBackendModule } from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from
  '@backstage/plugin-scaffolder-node/alpha';
import { createDeploymentRequestAction } from './actions/createDeploymentRequest';
import { createDeploymentRequestClient } from './services/deploymentRequestClient';

export const scaffolderDeploymentModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'deployment-request',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
      },
      async init({ scaffolder }) {
        const client = createDeploymentRequestClient();
        scaffolder.addActions(
          createDeploymentRequestAction({ client }),
        );
      },
    });
  },
});
~~~

Module phải được import vào backend entry point:

~~~typescript
backend.add(import('./modules/scaffolder/deployment'));
~~~

Đường dẫn và API extension point phụ thuộc phiên bản Backstage. Với backend system cũ, action có thể được truyền vào Scaffolder router trong quá trình tạo router. Kiểm tra mô hình hiện tại của repository; không trộn legacy router registration và backend module registration.

### 7.3. Kiểm tra backend startup

Tìm log lúc backend khởi động:

- Module có được load không?
- Init function có chạy không?
- Action constructor có ném exception không?
- Config/service dependency có bị thiếu không?
- Có action ID duplicate không?
- Backend có build artifact mới nhất hay vẫn chạy image cũ?

Nếu module import lỗi, backend có thể không khởi động hoặc Scaffolder plugin không hoàn tất initialization. Đừng chỉ sửa template để đổi action ID khi action chưa được nạp.

### 7.4. Kiểm tra package và build

Xác minh:

- `@backstage/plugin-scaffolder-node` tương thích với Backstage release line.
- Package chứa custom action được build và export đúng.
- Backend import đúng file/module entry.
- Không có circular dependency hoặc import path sai.
- Container/image deployment chứa code mới.
- Rolling deployment đã thay đủ backend replicas nếu có nhiều instance.

Nếu chỉ một backend replica chạy code mới, task có thể thành công hoặc thất bại tùy request đi tới replica nào. Đối chiếu image digest và build revision của tất cả replicas.

## 8. Action có đăng ký nhưng template vẫn không chạy được

Nếu lỗi đã chuyển từ “action not registered” sang schema/input error, registry có thể đã hoạt động. Tiếp tục kiểm tra contract:

| Vấn đề | Dấu hiệu | Cách kiểm tra |
| --- | --- | --- |
| Input field thiếu | Required property missing | So sánh template input với action schema |
| Sai kiểu | Expected string/boolean/array | Kiểm tra YAML type và form schema |
| Sai expression | Parameter hoặc step output undefined | Kiểm tra tên parameter, step ID và output key |
| Enum mismatch | Value không nằm trong enum | Đồng bộ allowlist giữa template và action |
| Output không được khai báo | Task hoàn tất nhưng UI không có link | Kiểm tra action `ctx.output` và template output mapping |
| API thay đổi | Client gửi field cũ | Kiểm tra contract và version API |
| Package schema khác phiên bản | TypeScript build/runtime validation error | Đối chiếu package version và API thực tế |

### 8.1. Phân biệt schema của template và schema của action

Template parameter schema định nghĩa form người dùng nhập. Action input schema định nghĩa dữ liệu handler chấp nhận. Template phải truyền đúng dữ liệu sang action:

~~~yaml
parameters:
  - title: Deployment
    required:
      - componentRef
      - environment
    properties:
      componentRef:
        type: string
      environment:
        type: string
        enum:
          - development
          - staging
steps:
  - id: request
    action: deployment:create-request
    input:
      componentRef: ${{ parameters.componentRef }}
      environment: ${{ parameters.environment }}
~~~

Không giả định việc form chấp nhận input đồng nghĩa action cũng chấp nhận. Action phải validate độc lập ở backend vì task input có thể được gửi qua API hoặc template thay đổi sau đó.

## 9. Scaffolder task thất bại: tìm step lỗi đầu tiên

Khi task đã được tạo, lấy Task ID từ URL hoặc task detail page. Trong Scaffolder task view, kiểm tra:

- Task status: processing, completed, failed, cancelled hoặc trạng thái tương ứng phiên bản.
- Step nào bắt đầu, step nào hoàn tất, step nào lỗi.
- Error message và stack trace đã redacted.
- Log trước/sau thời điểm lỗi.
- Output của các step trước đó.
- Task created time, started time và duration.
- Backend pod/replica đã xử lý task.

Tập trung vào step đầu tiên thất bại. Những step sau có thể bị skip vì lỗi trước đó; không kết luận chúng cũng có lỗi độc lập.

### 9.1. Bảng phân loại task failure

| Loại lỗi | Ví dụ | Kiểm tra tiếp theo |
| --- | --- | --- |
| Validation | Required input, regex, enum | Input form và action schema |
| Authorization | 401/403 | Identity, permission policy, delegated credentials |
| Catalog lookup | Component not found | Entity reference, namespace, Catalog API |
| SCM | Repository create/branch protection failed | SCM integration, token scope, organization policy |
| Network | DNS, TLS, timeout | Backend egress, proxy, CA, firewall |
| Rate limit | 429 | Retry-After, quota, concurrency |
| External API | 5xx, contract change | Dependency health, request ID, API version |
| Task infrastructure | Worker crash, storage/database unavailable | Scaffolder backend, task persistence, queue |
| Partial side effect | Repository/request created but later step failed | Reconciliation, idempotency, compensation |

## 10. Kiểm tra permission và identity

### 10.1. User identity

Kiểm tra identity resolver đã ánh xạ user đăng nhập thành Backstage user entity chưa. Xác minh:

- User entity reference.
- Group membership và ownership metadata.
- Identity token/context được backend sử dụng.
- Permission policy có rule cho template, task hoặc action không.
- Group changes đã được Catalog ingest chưa.

Không dùng email hoặc username do template nhập để tự xác định quyền. Dùng identity context đáng tin cậy từ Backstage auth/permission framework.

### 10.2. Permission của template và permission của side effect

Có ít nhất hai quyết định khác nhau:

1. Người dùng có được quyền xem/chạy template hoặc tạo Scaffolder task không?
2. Backend/action/API đích có được phép tạo repository, deployment request hoặc thay đổi tài nguyên cụ thể không?

Quyền chạy template không tự cấp quyền production. API đích phải kiểm tra scope, ownership, approval và service identity. Nếu action thay mặt user, cần một cơ chế delegation đáng tin cậy thay vì nhận user ID từ form.

### 10.3. Cách khoanh vùng lỗi 403

- Nếu template không hiển thị: kiểm tra entity read/filter permission.
- Nếu form mở nhưng không tạo được task: kiểm tra task create permission.
- Nếu task chạy nhưng action bị 403: kiểm tra action/API permission và credential scope.
- Nếu action thành công nhưng bước đăng ký Catalog bị 403: kiểm tra quyền ghi Catalog/location.

Không mở rộng quyền admin toàn cục để khắc phục một 403 chưa được phân loại.

## 11. Kiểm tra external API, credential và network

### 11.1. Credential

Kiểm tra credential tồn tại trong backend secret provider hoặc integration config, còn hiệu lực và có đúng scope. Không đặt token trong template parameter, output hoặc log.

Các lỗi thường gặp:

- Token hết hạn hoặc bị revoke.
- Token không có quyền repository write, branch hoặc deployment request.
- Credential cấu hình ở frontend thay vì backend.
- Secret reference sai tên hoặc environment.
- Service account đã đổi nhưng role binding chưa cập nhật.

Phân biệt 401 (xác thực thất bại) và 403 (đã xác thực nhưng không đủ quyền) theo phản hồi thực tế của hệ thống ngoài; một số API có thể dùng status khác.

### 11.2. Network và TLS

Từ backend runtime, kiểm tra DNS, route, proxy, firewall, TLS certificate chain và hostname. Laptop của lập trình viên truy cập được API không chứng minh Kubernetes pod của Backstage truy cập được.

Nếu có thể, dùng health endpoint/read-only request của dependency và request ID để đối chiếu. Không chạy lệnh ghi thử vào production API để kiểm tra connectivity.

### 11.3. Rate limit và timeout

429 cần xem quota, concurrency và Retry-After. Timeout cần xác định server có thể đã commit side effect hay chưa. Không retry POST một cách mù quáng nếu API không hỗ trợ idempotency.

## 12. Partial side effects: task fail không có nghĩa mọi thứ đã được hoàn tác

Một template có thể chạy nhiều step:

1. Tạo repository.
2. Push source files.
3. Đăng ký Catalog entity.
4. Tạo CI pipeline.
5. Gửi deployment request.

Nếu step 5 thất bại, repository và pipeline có thể đã tồn tại. Task status failed không tự xóa các tài nguyên đó.

### 12.1. Lập side-effect ledger

| Step | Side effect | Trạng thái cần xác minh | Cách reconcile |
| --- | --- | --- | --- |
| create-repo | Tạo repository | Đã tồn tại/chưa tồn tại | Tìm theo repo URL và task ID |
| push-files | Ghi commit | Commit SHA | So sánh branch và commit |
| register-catalog | Tạo location/entity | Entity reference | Tra cứu Catalog |
| create-pipeline | Tạo workflow/project | External resource ID | Tra cứu CI system |
| create-deploy-request | Tạo request | Request ID/status | Tra cứu bằng idempotency key |

Trước khi rerun task, xác định side effect nào đã hoàn tất, side effect nào đang ở trạng thái không rõ và side effect nào có thể retry.

### 12.2. Idempotency

Mỗi side effect cần một key ổn định cho cùng một ý định. API đích nên:

- Trả lại kết quả cũ khi cùng key và cùng payload.
- Từ chối conflict khi cùng key nhưng payload khác.
- Lưu kết quả đủ lâu cho task retry/recovery.
- Xử lý đồng thời bằng unique constraint hoặc cơ chế nguyên tử.

Không tạo key mới chỉ vì task timeout. Nếu backend không biết API đã commit chưa, hãy query/reconcile theo key trước khi gửi request mới.

### 12.3. Checkpoint và compensation

Checkpoint có thể giúp Scaffolder tránh chạy lại phần handler đã hoàn tất khi task được khôi phục, tùy phiên bản. Nó không thay thế idempotency tại hệ thống ngoài.

Nếu side effect không thể xóa an toàn, dùng compensation hoặc forward recovery. Ví dụ repository đã tạo thì có thể giữ repository, ghi nhận task thất bại và cho phép chạy lại phần pipeline registration. Không tự động xóa resource có dữ liệu người dùng chỉ vì task status failed.

## 13. Quy trình triage theo triệu chứng

### Nhánh A — Không thấy template

1. Tìm Template entity trong Catalog.
2. Nếu không có, kiểm tra location, source URL, YAML và ingestion errors.
3. Nếu có, xác minh entity reference, namespace, owner và processing status.
4. Mở Create page, kiểm tra frontend route và Network request.
5. Kiểm tra filters theo type/tag và permission/identity.
6. Refresh Catalog theo cơ chế được cấp và xác minh entity cập nhật.
7. Ghi lại source revision và kết quả hiển thị.

### Nhánh B — Action chưa đăng ký

1. Lấy action ID từ step lỗi.
2. Tìm action ID trong code custom action.
3. So sánh exact ID và input schema.
4. Kiểm tra backend module/router registration.
5. Kiểm tra module import và backend startup logs.
6. Xác minh package build, image digest và mọi backend replicas.
7. Restart/rollout backend theo release procedure nếu cần.
8. Tạo task lab mới và xác nhận action registry hoạt động.

### Nhánh C — Task thất bại

1. Lấy Task ID và step đầu tiên lỗi.
2. Ghi timestamp, backend replica và request/correlation ID.
3. Phân loại validation, permission, infrastructure hay external API.
4. Kiểm tra logs và response status đã redacted.
5. Xác định side effect trước lỗi.
6. Reconcile theo external resource ID/idempotency key.
7. Chọn retry, resume, compensation hoặc manual recovery.
8. Chạy lại bằng task/test data mới sau khi nguyên nhân đã được xử lý.

## 14. Lệnh và điểm kiểm tra vận hành

Các lệnh dưới đây chỉ là ví dụ cho môi trường Kubernetes. Thay namespace, deployment name và context theo hệ thống được cấp; ưu tiên quyền read-only khi điều tra.

~~~bash
# Xác nhận cluster context và namespace
kubectl config current-context
kubectl get namespace backstage

# Kiểm tra Scaffolder backend pods
kubectl get pods -n backstage -l app=backstage-backend -o wide

# Kiểm tra deployment, image và rollout
kubectl get deployment -n backstage backstage-backend -o wide
kubectl describe deployment -n backstage backstage-backend
kubectl rollout status deployment/backstage-backend -n backstage

# Xem logs gần đây của backend
kubectl logs -n backstage deployment/backstage-backend --since=30m

# Xem events liên quan namespace
kubectl get events -n backstage --sort-by=.metadata.creationTimestamp
~~~

Label và resource name thay đổi theo cách triển khai. Nếu selector không khớp, khám phá Pod/Deployment bằng quyền read-only và xác minh owner reference; không đoán tên resource rồi chạy lệnh thay đổi.

Không bật debug log toàn bộ payload trong production. Nếu cần tăng log level, dùng thời hạn, phạm vi và quy trình phê duyệt phù hợp; redaction phải được giữ nguyên.

## 15. Quan sát và correlation

Để nối template, task, action và external system, nên truyền các định danh:

- Catalog entity reference.
- Template entity reference và source revision.
- Scaffolder task ID.
- Step ID và action ID.
- Backend pod/replica và deployment revision.
- External request ID.
- Idempotency key hoặc fingerprint.
- Trace/correlation ID.

Metric hữu ích:

| Metric | Điều cần phát hiện |
| --- | --- |
| Template entity count / processing errors | Catalog ingestion giảm hoặc lỗi tăng |
| Task create success/failure | Scaffolder không tạo được task |
| Task duration theo action | External dependency chậm hoặc task treo |
| Failure rate theo step/action ID | Một custom action có regression |
| 401/403/429/5xx từ integration | Credential, permission, quota hoặc dependency |
| Retry/duplicate count | API không ổn định hoặc idempotency sai |
| Backend restart/ready replicas | Module init hoặc runtime instability |

Alert nên chỉ ra template/task/action và request ID khi có thể. Không chỉ gửi một thông báo chung “Scaffolder failed”.

## 16. Ví dụ incident: template hiển thị nhưng task fail ở bước tạo repository

**Triệu chứng:** Developer mở được template Create Service, form hợp lệ, task được tạo. Step `publish` thất bại với HTTP 403 từ SCM API.

Điều tra:

1. Catalog entity tồn tại và frontend form hoạt động, nên không phải lỗi template ingestion.
2. Task log xác định step đầu tiên lỗi là `publish`.
3. Backend logs cho thấy request tới SCM API trả 403.
4. Credential backend vẫn hợp lệ nhưng thiếu quyền tạo repository trong organization đích.
5. Các bước trước chỉ render file trong workspace tạm; repository chưa được tạo.
6. Owner cấp đúng scope cho integration service identity theo quy trình.
7. Task lab mới chạy thành công; kiểm tra repository ID và Catalog registration.

Root cause là permission scope của integration credential không đủ. Không cần thay schema template hoặc mở quyền admin toàn organization.

## 17. Ví dụ incident: task fail sau khi side effect đã xảy ra

**Triệu chứng:** Custom action gọi Deployment Request API. Backend timeout; task hiển thị failed. Người dùng bấm chạy lại và tạo request thứ hai.

Điều tra:

1. Lấy task ID, action ID, timestamp và request ID nếu có.
2. Tra cứu API đích bằng idempotency key của task đầu.
3. Xác minh request đầu đã được commit dù response bị mất.
4. So sánh payload của task thứ hai với request đầu.
5. Nếu request thứ hai là duplicate, dừng tạo mới và liên kết hai task với request hiện có.
6. Cập nhật action dùng idempotency key bền vững và reconcile trước retry.
7. Thêm test timeout-after-commit để tái hiện lỗi.

Không xóa deployment request đầu chỉ để task trông như đã hoàn tác. Xác minh trạng thái request và dùng quy trình cancel/compensation nếu nghiệp vụ cho phép.

## 18. Runbook phục hồi

### Khi template không hiển thị

1. Xác định template reference và source location.
2. Kiểm tra YAML parse và Catalog processing errors.
3. Kiểm tra Catalog entity, owner và namespace.
4. Kiểm tra Scaffolder route/API và frontend console/network.
5. Kiểm tra filters và permission.
6. Sửa source/permission theo đúng owner, chờ refresh.
7. Xác minh template xuất hiện với nhóm người dùng bị ảnh hưởng.

### Khi action chưa đăng ký

1. Ghi action ID và task error.
2. Kiểm tra code ID và template reference.
3. Kiểm tra backend module registration và startup logs.
4. Kiểm tra package/build/image revision.
5. Sửa module, test và deploy theo release procedure.
6. Xác minh tất cả backend replicas đã chạy revision mới.
7. Chạy task lab mới.

### Khi task thất bại

1. Dừng rerun nếu chưa biết side effect.
2. Thu thập task logs và step status.
3. Phân loại validation/auth/network/API/infrastructure.
4. Reconcile các tài nguyên đã tạo.
5. Chọn retry cùng idempotency key, resume, compensation hoặc manual recovery.
6. Xác minh external state và Catalog state.
7. Chạy test task mới và thông báo kết quả.

## 19. Bài thực hành: xử lý ba lỗi liên tiếp

Thực hiện trong môi trường Backstage lab hoặc test deployment, dùng repository và credential giả lập.

### Phần A — Template không hiển thị

1. Tạo template YAML có một lỗi cấu trúc hoặc location path sai trong branch lab.
2. Quan sát Catalog processing status.
3. Ghi entity reference, location và lỗi.
4. Sửa YAML/location và chờ refresh.
5. Xác nhận template xuất hiện trong Create page.

**Deliverable:** bảng symptom/evidence/root cause/fix.

### Phần B — Action chưa đăng ký

1. Thêm một step tham chiếu action ID chưa được đăng ký.
2. Chạy task trong lab và lưu lỗi.
3. So sánh action ID trong template với custom action code.
4. Đăng ký action qua backend module tương thích.
5. Xác minh backend init và chạy task lại.

**Deliverable:** registration diff, startup evidence và task success record.

### Phần C — Task thất bại sau side effect

1. Dùng fake API tạo một resource rồi giả lập timeout trước response.
2. Xác minh task failed nhưng resource đã tồn tại.
3. Retry với cùng idempotency key.
4. Chứng minh API trả lại resource cũ thay vì tạo duplicate.
5. Ghi audit record và reconciliation result.

**Deliverable:** task timeline, side-effect ledger và test result.

## 20. Mẫu incident record

~~~markdown
# Backstage Scaffolder incident

## Overview
- Incident ID:
- Start/end time (UTC):
- Backstage version and deployment revision:
- Affected users/groups:
- Template entity reference:
- Task ID:
- Action ID / step ID:

## Symptom and impact
- What the user saw:
- Scope:
- Business impact:

## Evidence
- Catalog location/entity status:
- Frontend console/network:
- Backend startup/task logs:
- Permission decision:
- External request ID/status:
- Side effects already completed:

## Timeline
| UTC | Event | Source | Actor | Evidence |
| --- | --- | --- | --- | --- |

## Root cause
- Confirmed mechanism:
- Contributing factors:
- Counter-evidence:

## Recovery
- Source/config/code change:
- Reconciliation/compensation:
- Verification:

## Corrective actions
| Action | Owner | Due date | Verification | Status |
| --- | --- | --- | --- | --- |
~~~

Giữ raw evidence trong hệ thống được phân quyền và dẫn link/reference trong record. Không chép secret hoặc dữ liệu nhạy cảm vào postmortem.

## 21. Ngăn lỗi tái diễn

### 21.1. Với template

- Validate YAML trong CI.
- Kiểm tra template entity được ingest ở môi trường staging.
- Có owner và source location rõ ràng.
- Test expression, parameter và action ID.
- Kiểm tra permission với user/group đại diện.

### 21.2. Với custom action

- Unit test input schema và handler.
- Integration test module registration.
- Kiểm tra duplicate action ID và dependency version.
- Test success, dry-run, 401/403, 429, 5xx và timeout.
- Dùng idempotency cho side effect.
- Redact log và không xuất secret.

### 21.3. Với task execution

- Theo dõi task failure theo action/step.
- Lưu task ID, request ID và correlation ID.
- Có runbook cho partial side effect.
- Không retry tự động các thao tác không idempotent.
- Test backend restart và task recovery.
- Theo dõi external API quota, latency và error rate.

## 22. Checklist chẩn đoán

### Template visibility

- [ ] File YAML tồn tại và parse được.
- [ ] Entity có kind Template và metadata/spec hợp lệ.
- [ ] Catalog location đúng URL/path/branch.
- [ ] Catalog backend đọc được source.
- [ ] Entity tồn tại, refresh và không có processing error.
- [ ] Scaffolder frontend route và API hoạt động.
- [ ] Filter type/tag và permission đã kiểm tra.
- [ ] Identity/group membership đúng.

### Action registration

- [ ] Action ID trong template khớp chính xác action code.
- [ ] Action được thêm vào đúng Scaffolder backend.
- [ ] Backend module/router được import và init thành công.
- [ ] Package/API version tương thích.
- [ ] Tất cả backend replicas chạy đúng build revision.
- [ ] Input/output schema khớp template.

### Task failure

- [ ] Có Task ID và xác định step lỗi đầu tiên.
- [ ] Có timestamp, backend replica và request/correlation ID.
- [ ] Validation, permission, network và API được phân loại.
- [ ] Credential scope và expiry được kiểm tra an toàn.
- [ ] Side effect trước lỗi đã được reconcile.
- [ ] Retry dùng cùng idempotency key khi cùng ý định.
- [ ] Compensation không xóa dữ liệu/resource ngoài ý muốn.
- [ ] Task mới hoàn tất và external state được xác minh.

**Ghi nhớ:** Template không hiển thị thường cần điều tra từ source và Catalog trước khi sửa frontend. Action chưa đăng ký cần kiểm tra ID, backend module và startup. Task thất bại cần tìm step lỗi đầu tiên rồi xác định side effect đã xảy ra. Chỉ retry sau khi hiểu trạng thái bên ngoài và bảo đảm thao tác an toàn.
