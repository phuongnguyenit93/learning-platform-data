# Đánh giá chạy lại, hủy task và tài nguyên ngoài đã được tạo

> **Chương: Quy trình Scaffolder.** Trong **DEVOPS_BACKSTAGE**, một Software Template có thể tạo repository, cấp project trên cloud, triển khai workload hoặc đăng ký entity vào Catalog. Khi task thất bại, bị hủy hoặc cần chạy lại, trạng thái task và trạng thái hệ thống bên ngoài có thể khác nhau. Bài này hướng dẫn đọc trạng thái, chọn đúng cách retry, thiết kế hủy có kiểm soát và thu hồi tài nguyên do task tạo ra mà không xóa nhầm tài nguyên đã tồn tại hoặc đang được dùng chung.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Retry, Start Over, Cancel và Task Recovery.
2. Đánh giá task state, step logs, outputs và tài nguyên thực tế trước khi chạy lại.
3. Giải thích vì sao hủy Scaffolder task không tự động rollback repository, cloud resource hoặc deployment.
4. Dùng status check functions để cleanup sau lỗi và ghi audit.
5. Viết custom action có hỗ trợ AbortSignal để phản hồi yêu cầu hủy.
6. Thiết kế idempotency key, ownership marker và checkpoint để tránh tạo trùng tài nguyên.
7. Cấu hình task recovery và workspace persistence theo phiên bản Backstage.
8. Phân quyền đọc, hủy và retry task; kiểm tra task ownership.
9. Theo dõi audit event và xử lý trường hợp cleanup thất bại.
10. Xây dựng reconciliation để tìm và xử lý tài nguyên mồ côi.

## 2. Vì sao trạng thái task không đồng nghĩa trạng thái tài nguyên?

Scaffolder điều phối một chuỗi action. Mỗi action có thể gọi hệ thống khác qua API, SCM integration, cloud SDK hoặc Kubernetes client. Task status phản ánh tiến trình thực thi của Scaffolder; nó không phải giao dịch phân tán bao trùm mọi hệ thống ngoài.

Ví dụ workflow:

1. Tạo repository GitHub.
2. Tạo project trên cloud.
3. Deploy workload lên Kubernetes.
4. Đăng ký Component vào Catalog.

Nếu bước 3 thất bại, task có thể ở trạng thái failed, trong khi repository và cloud project đã tồn tại. Nếu người dùng hủy trong lúc bước 2 đang gọi API, cloud có thể đã tạo project nhưng response chưa về tới action. Scaffolder không thể tự suy ra và xóa an toàn tài nguyên đó.

### 2.1 Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Điều nó không đảm bảo |
|---|---|---|
| Task failure | Một step lỗi và task kết thúc thất bại | Không có nghĩa mọi side effect đã được hoàn tác |
| Task cancellation | Gửi tín hiệu yêu cầu task dừng | Không đảm bảo hệ thống ngoài đã hủy thao tác đang chạy |
| Retry | Yêu cầu thực thi lại task thất bại theo task broker | Không đảm bảo action tạo tài nguyên an toàn khi chạy nhiều lần |
| Start Over | Tạo execution mới với input được điền sẵn từ lần trước | Không tự xóa tài nguyên của task cũ |
| Task recovery | Phục hồi task khi worker/backend restart hoặc crash | Không tự phát hiện mọi tài nguyên mồ côi bên ngoài |
| Compensation / cleanup | Thực hiện thao tác bù trừ để thu hồi hoặc sửa side effect | Không phải rollback nguyên tử của tất cả hệ thống |

### 2.2 Mô hình task và tài nguyên

```mermaid
flowchart TD
  START["Tạo Scaffolder task"] --> REPO["Tạo repository"]
  REPO --> CLOUD["Tạo cloud project"]
  CLOUD --> DEPLOY["Deploy workload"]
  DEPLOY --> CATALOG["Đăng ký Catalog entity"]
  DEPLOY -->|Lỗi| FAILED["Task failed"]
  CLOUD -->|Người dùng hủy| CANCEL["Task cancellation"]
  FAILED --> REVIEW["Đọc log, outputs và task state"]
  CANCEL --> REVIEW
  REVIEW --> CHECK["Kiểm tra trạng thái SCM / Cloud / Kubernetes"]
  CHECK --> DECIDE{"Chọn hướng xử lý"}
  DECIDE -->|Có thể chạy lại an toàn| RETRY["Retry hoặc Start Over"]
  DECIDE -->|Tài nguyên tạm cần thu hồi| CLEAN["Cleanup / compensation"]
  DECIDE -->|Tài nguyên cần giữ| KEEP["Giữ lại và ghi nhận"]
  CLEAN --> VERIFY["Xác minh cleanup"]
  RETRY --> VERIFY
  KEEP --> VERIFY
```

Trước khi bấm Retry hoặc Start Over, cần biết step nào đã hoàn tất, action nào có thể đã tạo side effect và tài nguyên nào thuộc lần chạy đó.

## 3. Phân biệt Cancel, Retry, Start Over và Task Recovery

### 3.1 Cancel — yêu cầu task đang chạy dừng lại

Khi người dùng bấm Cancel trong giao diện Scaffolder, frontend gửi yêu cầu hủy tới backend. Backend chuyển tín hiệu tới task broker. Tín hiệu abort được chuyển tới step đang thực thi nếu action hỗ trợ cancellation.

Theo tài liệu Backstage:

- Các step tiếp theo sẽ không được chạy.
- Step hiện tại chỉ bị hủy nếu action hỗ trợ xử lý tín hiệu hủy.
- Action không hỗ trợ cancellation có thể tiếp tục tới khi hoàn tất hoặc timeout.
- Việc hủy task không tự xóa repository, cloud resource, deployment hoặc entity đã được tạo ở các step trước.

Đóng tab trình duyệt hoặc mất kết nối xem log không phải quy trình cleanup. Muốn hủy, phải dùng thao tác Cancel/API và xác minh trạng thái task sau đó.

### 3.2 Retry — chạy lại task thất bại

Scaffolder có API retry cho task đủ điều kiện, thường dùng khi task thất bại và nguyên nhân đã được khắc phục. Retry là thao tác trên task hiện có qua task broker; cần xem task state và quyền trước khi gọi.

Khi Task Recovery được bật, task có thể tiếp tục từ step chưa hoàn tất, còn các step hoàn thành và outputs đã lưu được khôi phục. Khi recovery tắt, hành vi cũ có thể chạy lại toàn bộ steps trong task retry. Vì vậy, action vẫn cần idempotent để an toàn khi bị thực thi lại.

Retry không tự sửa lỗi. Trước khi retry, hãy xác minh nguyên nhân lỗi đã được khắc phục, tài nguyên do các step trước tạo ra đang ở trạng thái nào, action có thể nhận diện resource đã tồn tại không, credentials còn hợp lệ không và task có thuộc trạng thái cho phép retry của phiên bản đang dùng không.

Task broker và phiên bản Scaffolder quyết định trạng thái nào đủ điều kiện retry. Hãy xác minh task đã kết thúc và đọc API contract của phiên bản đang dùng; không gửi retry khi task vẫn processing.

### 3.3 Start Over — tạo một task mới

Trong Task List, tùy chọn Start Over tạo một execution mới từ template đã chạy trước đó và điền sẵn các tham số cũ. Người dùng có thể sửa input trước khi chạy.

Start Over hữu ích khi muốn đổi repository name, owner, namespace hoặc cloud region; hoặc muốn chạy một execution mới có task ID mới. Nó không tiếp tục task cũ và cũng không dọn tài nguyên mà task cũ đã tạo. Nếu repository đã tồn tại từ lần chạy trước, lần mới có thể gặp lỗi tên trùng hoặc tạo ra tài nguyên khác.

### 3.4 Task Recovery — phục hồi sau crash/restart

Task Recovery hỗ trợ tự động phục hồi task ở trạng thái processing khi worker/backend restart hoặc crash và heartbeat đã cũ. Đây là cơ chế phục hồi vận hành, không phải nút Retry của người dùng và không phải rollback.

Khi bật recovery, Backstage có thể đưa task processing có heartbeat stale về open, giữ task secrets tới khi task đạt trạng thái kết thúc, bỏ qua các step đã ghi nhận hoàn tất và khôi phục outputs của step. Một action có thể đã thực hiện side effect bên ngoài nhưng chưa được đánh dấu hoàn tất nếu worker dừng giữa lúc action thành công và lúc workspace/state được lưu. Vì vậy action cần idempotent.

### 3.5 Bảng chọn thao tác

| Tình huống | Thao tác phù hợp | Kiểm tra trước |
|---|---|---|
| Muốn dừng workflow đang chạy | Cancel | Step hiện tại có hỗ trợ abort không; side effect đã tạo |
| Task failed do lỗi tạm thời | Retry | Task state, permissions, idempotency và outputs |
| Muốn đổi input hoặc tạo execution độc lập | Start Over | Resource cũ có trùng tên hoặc còn tồn tại không |
| Backend restart trong lúc task đang chạy | Task Recovery | Recovery config, workspace provider và idempotency |
| Task kết thúc nhưng cloud resource còn sót | Cleanup / reconciliation | Ownership marker và chính sách thu hồi |
| Không rõ API bên ngoài đã tạo resource chưa | Reconcile trước | Idempotency key, resource tag và provider state |

## 4. Đánh giá task trước khi chạy lại

Không nên chạy lại chỉ dựa vào dòng thông báo Task failed. Cần xem lịch sử step và trạng thái tài nguyên trong hệ thống đích.

### 4.1 Đọc task và step logs

Trong trang Create, mở Task List, chọn task và xem task ID, template ref, người khởi tạo, thời điểm chạy, task status, step đang lỗi, logs trước/sau step lỗi, outputs đã ghi nhận và thông tin lỗi từ SCM/cloud/Kubernetes/Catalog.

Task List giúp xem các execution trước đây. Audit events của Scaffolder cũng có thể ghi nhận create, list, get, cancel, retry, stream logs, events, dry-run, stale-cancel và execute.

### 4.2 Lập bảng tài nguyên theo từng step

| Step | Side effect | Thông tin cần kiểm tra |
|---|---|---|
| publishRepo | Tạo Git repository | Repository URL, owner, visibility, commit đầu tiên |
| createProject | Tạo cloud project | Project ID, account/subscription, labels |
| deployWorkload | Tạo deployment/service | Cluster, namespace, workload UID, rollout status |
| registerCatalog | Đăng ký entity | Entity ref, location, processing status |

Không chỉ dựa vào outputs của task. Nếu action gọi provider thành công nhưng bị crash trước khi output được lưu, task output có thể chưa có resource ID dù resource ngoài đã tồn tại. Hãy tra cứu hệ thống đích bằng tên ổn định, idempotency key hoặc ownership marker.

### 4.3 Phân loại tài nguyên

| Nhóm | Ví dụ | Hướng xử lý |
|---|---|---|
| Tạo mới bởi task hiện tại | Project có task ID trong label | Có thể tiếp tục hoặc cleanup theo policy |
| Đã tồn tại trước task | Repository do team tạo từ trước | Không xóa như side effect của task |
| Tạo bởi task cũ | Repository còn lại sau lần chạy thất bại | Kiểm tra owner và mục đích trước khi reuse/cleanup |
| Tài nguyên dùng chung | Namespace, cluster, shared database | Không xóa toàn bộ; chỉ thu hồi phần thuộc workflow |
| Không xác định được chủ sở hữu | Resource không có tag/ledger | Dừng cleanup tự động, chuyển sang điều tra |

### 4.4 Checklist quyết định Retry

- [ ] Đã đọc log của step lỗi và xác định nguyên nhân.
- [ ] Task đang ở trạng thái kết thúc phù hợp để retry.
- [ ] Đã kiểm tra repository/project/deployment thực tế.
- [ ] Đã xác định resource nào được tạo bởi task và resource nào có từ trước.
- [ ] Các action có thể chạy lại mà không tạo duplicate hoặc ghi đè dữ liệu ngoài ý muốn.
- [ ] Secrets và credentials vẫn hợp lệ.
- [ ] Permission policy cho phép người dùng đọc và retry task.
- [ ] Có kế hoạch cleanup nếu step tiếp theo tiếp tục thất bại.

Nếu không xác định được trạng thái tài nguyên, hãy reconcile trước rồi mới retry.
## 5. Hủy task và xử lý tín hiệu Abort

### 5.1 Cancel không phải rollback

Cancel gửi tín hiệu dừng. Nó không thể đảo ngược một API call đã được provider chấp nhận, một Git commit đã push hoặc một deployment đã rollout.

Ví dụ:

1. Action gọi API tạo cloud project.
2. Cloud provider nhận request và tạo project.
3. Backend Scaffolder nhận tín hiệu Cancel trước khi action nhận response.
4. Task dừng, nhưng cloud project vẫn có thể tồn tại.

Kết quả là task bị hủy trong khi resource đã được tạo. Vì vậy action cần idempotency key và quy trình tìm resource theo marker, kể cả khi action không nhận được ID trả về.

### 5.2 AbortSignal trong custom action

ActionContext của Scaffolder có thuộc tính tùy chọn signal kiểu AbortSignal. Custom action phải chủ động truyền signal tới API/client hỗ trợ abort hoặc kiểm tra trạng thái signal trong quá trình chạy.

Ví dụ minh họa một custom action tạo project. cloudProvider là client giả định của hệ thống cloud, không phải API có sẵn của Backstage:

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { z } from 'zod';

export const createProjectAction = createTemplateAction({
  id: 'acme:cloud:createProject',
  schema: {
    input: z =>
      z.object({
        name: z.string().min(1),
      }),
  },
  async handler(ctx) {
    const taskId = ctx.task.id;
    const stepId = ctx.step?.id ?? 'createProject';
    const idempotencyKey =
      'scaffolder:' + taskId + ':' + stepId + ':v1';

    if (ctx.signal?.aborted) {
      throw ctx.signal.reason ?? new Error('Task cancelled');
    }

    const project = await cloudProvider.ensureProject({
      name: ctx.input.name,
      idempotencyKey,
      ownerTaskId: taskId,
      signal: ctx.signal,
    });

    ctx.output('projectId', project.id);
  },
});
```

Trong ví dụ, ctx.task.id xác định task đang thực thi, ctx.step?.id phân biệt từng step, idempotency key giúp provider nhận diện yêu cầu lặp, ownerTaskId là marker để tìm resource và signal được chuyển tới SDK nếu SDK hỗ trợ cancellation.

Nếu SDK không nhận AbortSignal, action cần tự kiểm tra ctx.signal?.aborted ở các ranh giới an toàn giữa các thao tác. Không giả định mọi thư viện HTTP hoặc cloud client tự động dừng khi task bị hủy.

### 5.3 Xử lý request bị hủy nhưng resource đã được tạo

Một request tạo resource có thể thành công ở provider nhưng client bị ngắt trước khi nhận response. Action không nên coi lỗi network/cancellation là bằng chứng chắc chắn resource chưa tồn tại. Khi kết quả request không rõ, hãy tra cứu theo idempotency key trước khi retry.

Cách xử lý:

1. Tạo resource với idempotency key hoặc tên xác định.
2. Gắn ownership marker chứa task ID/operation ID.
3. Nếu request lỗi hoặc bị abort, tra cứu resource bằng idempotency key.
4. Nếu tìm thấy resource, xác minh owner marker trước khi reuse hoặc cleanup.
5. Nếu không thể xác định chắc chắn resource thuộc task, ghi nhận trạng thái unknown và chuyển sang reconciliation.

Pseudo-code cho nhánh xử lý:

```ts
try {
  const resource = await cloudProvider.createProject({
    name,
    idempotencyKey,
    ownerTaskId: ctx.task.id,
    signal: ctx.signal,
  });

  ctx.output('projectId', resource.id);
} catch (error) {
  const partial = await cloudProvider
    .findByIdempotencyKey(idempotencyKey)
    .catch(() => undefined);

  if (ctx.signal?.aborted) {
    if (partial && partial.ownerTaskId === ctx.task.id) {
      await cloudProvider.deleteProjectIfEmpty(partial.id);
    }
  }

  throw error;
}
```

Các phương thức findByIdempotencyKey và deleteProjectIfEmpty là ví dụ của client tích hợp do tổ chức triển khai. Chỉ cleanup khi xác minh được ownership và điều kiện xóa an toàn. Nếu resource đã có dữ liệu hoặc được dùng chung, chuyển sang quy trình xử lý thủ công.

### 5.4 Không phụ thuộc vào cleanup step sau khi Cancel

Khi người dùng hủy task, các step tiếp theo sẽ không được chạy. Vì vậy, một step cleanup nằm sau step deploy không thể được xem là cơ chế cleanup đáng tin cậy cho cancellation.

Để xử lý hủy, action đang chạy phải hỗ trợ abort và giải phóng phần tài nguyên tạm mà nó kiểm soát; resource đã tạo ở step trước phải có ownership marker; cần job reconciliation độc lập để tìm resource mồ côi nếu process bị kill hoặc cleanup không hoàn tất.

## 6. Cleanup và compensation khi workflow thất bại

### 6.1 failure() và always() khác nhau

Theo mặc định, khi một step thất bại, các step tiếp theo bị bỏ qua và task được đánh dấu failed. Status check functions cho phép một số step chạy sau lỗi:

| Hàm | Khi nào chạy | Dùng cho |
|---|---|---|
| failure() | Khi có step trước đó thất bại | Cleanup/compensation cho workflow lỗi |
| always() | Dù các step trước thành công hay thất bại | Audit event, ghi kết quả, finalization không phá hủy |

Sau một step lỗi, Scaffolder chỉ thực thi các step sau có điều kiện gọi status check function. Không dùng điều kiện thông thường chỉ trả về true để mong step chạy sau lỗi.

failure() xử lý nhánh lỗi step. Không dựa vào nó để cleanup khi người dùng bấm Cancel, vì cancellation dừng các step tiếp theo và cần xử lý qua abort-aware action hoặc reconciliation.

### 6.2 Ví dụ workflow có cleanup và audit

Ví dụ dưới đây tạo một project tạm, deploy thử và cleanup project do task sở hữu nếu một step thất bại:

```yaml
steps:
  - id: createProject
    name: Tạo project tạm
    action: acme:cloud:createProject
    input:
      name: ${{ parameters.projectName }}

  - id: deploy
    name: Deploy thử nghiệm
    action: acme:cloud:deploy
    input:
      projectId: ${{ steps.createProject.output.projectId }}

  - id: cleanupOnFailure
    name: Thu hồi project do task tạo
    action: acme:cloud:cleanupTaskResources
    if: ${{ failure() }}

  - id: audit
    name: Ghi audit kết quả
    action: debug:log
    if: ${{ always() }}
    input:
      message: 'Scaffolder workflow đã kết thúc'
```

Custom action acme:cloud:cleanupTaskResources cần dùng task ID hiện tại (ctx.task.id) để tìm resource có ownership marker phù hợp. Action phải kiểm tra resource có phải resource tạm do task tạo không trước khi xóa.

Ví dụ này chỉ cleanup khi workflow đi vào nhánh failure. Nếu workflow bị Cancel, step cleanup không phải bảo đảm. Nếu cleanup step cũng thất bại, task log phải ghi rõ resource nào còn tồn tại và cần xử lý tiếp.

### 6.3 Cleanup là compensation, không phải transaction rollback

Một workflow có thể gọi nhiều provider với trạng thái commit riêng. Không có transaction chung để rollback GitHub, cloud, Kubernetes và Catalog cùng lúc.

| Side effect | Compensation có thể dùng | Điều kiện an toàn |
|---|---|---|
| Tạo repository mới | Archive/delete repository | Repository do task tạo, chưa có dữ liệu cần giữ |
| Tạo cloud project | Delete project hoặc mark for deletion | Không có resource phụ thuộc hoặc dữ liệu cần giữ |
| Tạo namespace | Xóa workload/namespace tạm | Namespace thuộc riêng task, không chứa workload khác |
| Deploy workload | Rollback revision hoặc scale về 0 | Biết revision trước và có chính sách rollback |
| Đăng ký Catalog location | Xóa location do task thêm | Location được task tạo và không dùng chung |
| Tạo secret | Revoke/delete secret version | Không có consumer đang hoạt động |

Có trường hợp compensation là cập nhật trạng thái hoặc tạo ticket để operator xử lý, không phải xóa. Ví dụ project đã nhận dữ liệu thật thì delete không còn an toàn.

### 6.4 Không để cleanup che mất lỗi gốc

Cleanup có thể thất bại do API outage, quyền bị thu hồi hoặc resource đã đổi trạng thái. Khi đó giữ lại lỗi gốc, ghi riêng lỗi cleanup/resource ID/bước tiếp theo, không log secrets và không đánh dấu cleanup thành công chỉ vì API delete trả HTTP 202 nếu provider xử lý bất đồng bộ.

## 7. Idempotency: nền tảng cho Retry và Recovery

Một action idempotent có thể được gọi nhiều lần mà không tạo side effect trùng lặp. Trong Scaffolder, đây là yêu cầu quan trọng khi người dùng retry, task recovery chạy lại step hoặc worker gặp lỗi ở thời điểm không rõ action đã hoàn tất tới đâu.

### 7.1 Các chiến lược idempotency

**Idempotency key từ task và step**

Dùng cặp task ID/step ID để nhận diện một thao tác tạo resource:

```text
scaffolder:<taskId>:<stepId>:<operationVersion>
```

Provider cần lưu key hoặc hỗ trợ idempotency key để trả lại cùng kết quả khi request được gửi lại.

**Tên resource xác định**

Ví dụ tên repository hoặc cloud project được tạo từ tham số chuẩn hóa. Trước khi tạo, tra cứu resource có tên đó:

- Nếu chưa tồn tại: tạo và gắn owner marker.
- Nếu tồn tại và marker trùng task/operation: có thể tiếp tục theo policy.
- Nếu tồn tại nhưng marker thuộc người khác: dừng và báo xung đột.
- Nếu tồn tại từ trước và được xác nhận là resource dùng chung: chỉ cập nhật phần được phép, không tự xóa.

**Ownership marker**

Gắn metadata/label/tag để biết resource do workflow nào tạo. Ví dụ:

```yaml
labels:
  mycompany.com/scaffolder-task-id: "task-123"
  mycompany.com/scaffolder-template: "node-service"
  mycompany.com/managed-by: backstage
```

Tên key và giới hạn label phụ thuộc provider. Với Git repository, có thể ghi marker vào repository metadata, file ownership hoặc external resource ledger.

**Checkpoint trong custom action**

Backstage cung cấp ctx.checkpoint để ghi nhận kết quả của thao tác thành công. Khi task recovery chạy lại và checkpoint đã hoàn tất, callback có thể được bỏ qua và giá trị đã lưu được trả về:

```ts
const project = await ctx.checkpoint({
  key: 'create-project-' + (ctx.step?.id ?? 'project') + '.v1',
  fn: async () =>
    cloudProvider.ensureProject({
      name: ctx.input.name,
      idempotencyKey:
        'scaffolder:' + ctx.task.id + ':' + (ctx.step?.id ?? 'project') + ':v1',
      ownerTaskId: ctx.task.id,
      signal: ctx.signal,
    }),
});

ctx.output('projectId', project.id);
```

Checkpoint key có phạm vi trong task, vì vậy cần dùng key riêng cho mỗi thao tác/step. Khi thay đổi kiểu dữ liệu trả về, đổi version/key, ví dụ từ v1 sang v2, để không dùng lại checkpoint có schema cũ.

Checkpoint hỗ trợ task recovery. Nó không thay thế idempotency ở hệ thống ngoài: provider vẫn cần nhận diện request lặp, nhất là trường hợp external side effect thành công nhưng worker dừng trước khi checkpoint được lưu.

### 7.2 Retry và Start Over có phạm vi idempotency khác nhau

- Retry/recovery trong cùng task có thể dùng task ID và checkpoint đã lưu.
- Start Over tạo task mới, do đó task ID mới và checkpoint scope mới.
- Nếu cần tránh duplicate giữa hai lần Start Over, dùng business key hoặc idempotency key độc lập với task ID, đồng thời kiểm tra ownership trước khi reuse.

Ví dụ hai lần Start Over cùng tạo payments-service phải được xử lý theo chính sách repository: reuse có xác minh, báo conflict hoặc tạo tên khác. Không nên xóa repository lần trước chỉ để lần mới chạy được.
## 8. Cấu hình Task Recovery

Task Recovery là tính năng ổn định trong các phiên bản Backstage mới; cấu hình hiện hành dùng scaffolder.taskRecovery. Recovery tắt theo mặc định, vì vậy cần bật rõ ràng sau khi rà soát tính idempotent của các action.

Ví dụ bật recovery và cấu hình timeout:

```yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout:
      seconds: 30
```

staleTimeout là khoảng thời gian heartbeat được xem là stale; tài liệu hiện hành đặt mặc định 30 giây. Chọn giá trị phù hợp với thời gian heartbeat, tải worker và hạ tầng triển khai.

### 8.1 Workspace serialization phải cấu hình riêng

Bật task recovery không tự động lưu workspace filesystem. Nếu task dùng files và cần tiếp tục sau restart, cần cài và đăng ký workspace provider.

Ví dụ dùng GCS:

```yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout:
      seconds: 30
    workspaceProvider: gcpBucket
    gcsBucket:
      name: ${SCAFFOLDER_WORKSPACE_BUCKET}
```

Cài module và đăng ký trong backend:

```bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-gcp
```

```ts
backend.add(
  import('@backstage/plugin-scaffolder-backend-module-gcp'),
);
```

Tài liệu Backstage cũng có workspace provider lưu trong database, phù hợp development với giới hạn 50 MB và không được khuyến nghị cho production. Với production, chọn object storage/provider phù hợp, cấu hình quyền truy cập và kiểm tra khả năng phục hồi workspace.

### 8.2 Những điểm cần kiểm tra khi bật recovery

- Tất cả task có thể được recovery; rà soát custom actions có side effect.
- Action phải idempotent hoặc sử dụng checkpoint phù hợp.
- Workspace provider phải được cài, đăng ký và cấu hình đúng.
- Storage phải có backup, retention và quyền truy cập phù hợp.
- Task secrets được giữ tới trạng thái terminal khi recovery bật; bảo vệ database/storage và log như dữ liệu nhạy cảm.
- Đừng dùng task workspace làm nơi lưu duy nhất thông tin ownership của external resource. Dùng metadata ở provider hoặc ledger bền vững.

Các cờ experimental cũ như EXPERIMENTAL_recoverTasks và EXPERIMENTAL_workspaceSerialization được thay bằng taskRecovery config. Hãy theo hướng dẫn migration của phiên bản Backstage đang chạy.

## 9. Phân quyền đọc, hủy và retry task

Scaffolder tích hợp Backstage Permission Framework. Quyền đọc task, hủy task và tạo task là các permission riêng.

| Hành động | Permission chính | Ý nghĩa |
|---|---|---|
| Đọc task và logs/events | scaffolder.task.read | Xem trạng thái và log |
| Hủy task | scaffolder.task.cancel cùng quyền đọc task | Gửi yêu cầu cancel cho task được phép |
| Tạo task mới | scaffolder.task.create | Chạy template |
| Retry task | Quyền đọc task và quyền tạo task | Đọc task cũ và yêu cầu task broker retry |

Trong implementation hiện hành, cancel yêu cầu cả taskCancelPermission và taskReadPermission. Retry yêu cầu taskCreatePermission và kiểm tra taskReadPermission trên task nguồn. Điều này có nghĩa người dùng nhìn thấy task chưa chắc có quyền hủy hoặc retry task đó.

### 9.1 Giới hạn quyền theo task owner

Có thể dùng rule isTaskOwner để chỉ cho phép người tạo task đọc hoặc hủy task của chính họ. Admin có thể được cấp quyền rộng hơn theo policy.

Lưu ý:

- Rule phải được đăng ký trong permission registry.
- Đăng ký rule không tự cấp quyền; policy phải trả condition sử dụng rule đó.
- Quyền đọc và quyền hủy là riêng biệt.
- Nếu cho phép retry, policy cần đánh giá cả quyền đọc task nguồn và quyền tạo task.
- Không mặc định mọi Platform Admin đều được xem secrets hoặc logs có dữ liệu nhạy cảm.

### 9.2 Kiểm thử authorization

| Principal | Hành động | Task | Kết quả mong đợi |
|---|---|---|---|
| Người tạo task | Read | Task của mình | ALLOW |
| Người tạo task | Cancel | Task đang chạy của mình | ALLOW nếu policy cấp |
| Người tạo task | Retry | Task lỗi của mình | ALLOW nếu có read + create |
| Người dùng khác | Read | Task riêng tư của người khác | DENY |
| Người dùng khác | Cancel | Task của người khác | DENY |
| Auditor | Read | Task trong audit scope | ALLOW theo policy |
| Auditor | Cancel | Task đang chạy | DENY mặc định |
| Service principal | Retry | Task của user | Chỉ cho phép nếu policy/service scope chỉ rõ |

## 10. Audit, logging và quản lý tài nguyên ngoài

Scaffolder backend phát audit events cho các thao tác như create, list, get, cancel, retry, stream logs, events, dry-run, stale-cancel và execute. Đây là nguồn bằng chứng để biết ai đã yêu cầu thao tác nào trên task.

### 10.1 Ghi nhận task và resource

Đối với mỗi side effect quan trọng, lưu các thông tin có thể truy vết: Task ID, template entity ref, step ID, initiator, provider/account/project, external resource ID, idempotency key, ownership marker, timestamp và cleanup status.

Với workflow quan trọng, lưu một external resource ledger bền vững trong database/service quản lý. Task outputs và workspace có thể không đủ khi task bị cancel, recovery hoặc workspace hết retention.

### 10.2 Log an toàn

- Ghi task ID, step ID, action ID, provider, resource ID và kết quả.
- Không ghi access token, password, private key, cookie hoặc secret.
- Redact dữ liệu đầu vào nhạy cảm trước khi ghi log.
- Ghi cleanup attempt và cleanup failure riêng biệt.
- Ghi audit actor và initiator nếu khác nhau.
- Giữ log đủ lâu theo yêu cầu vận hành, nhưng không giữ secrets lâu hơn chính sách cho phép.

### 10.3 Quy trình reconciliation

Một job định kỳ có thể tìm resource do Scaffolder tạo nhưng task đã terminal và không có cleanup completion:

1. Đọc ledger hoặc tìm resource theo ownership marker.
2. Lấy task status và task ID liên quan.
3. Xác minh resource vẫn thuộc task và không được chuyển giao cho owner khác.
4. Áp dụng retention policy, ví dụ chỉ cleanup resource preview/test sau một khoảng thời gian.
5. Cleanup hoặc tạo ticket nếu cần phê duyệt.
6. Cập nhật ledger và audit kết quả.

Không xóa resource chỉ vì task status là failed hoặc cancelled. Resource có thể đã được người dùng chấp nhận và tiếp tục sử dụng sau lần chạy đó.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Cancel thành công nhưng repository vẫn tồn tại | Cancel không rollback side effect của step đã hoàn tất | Kiểm tra ownership marker và cleanup policy |
| Bấm Cancel nhưng action vẫn chạy | Custom/built-in action hiện tại không hỗ trợ AbortSignal | Kiểm tra signal, timeout và SDK cancellation |
| Task failed nhưng cloud project đã tạo | Provider tạo resource trước khi action lỗi hoặc response bị mất | Tìm bằng idempotency key/task marker |
| Retry tạo repository/project trùng | Action không idempotent hoặc task recovery tắt khiến steps chạy lại | Dùng ensure/create-if-absent và idempotency key |
| Start Over báo tên repository đã tồn tại | Start Over tạo execution mới, không dọn task cũ | Xác minh resource cũ, reuse có kiểm soát hoặc đổi tên |
| Retry bị từ chối | Task chưa terminal hoặc thiếu permission read/create | Kiểm tra task state và policy |
| Cancel bị 403 | Thiếu cancel/read permission | Kiểm tra permission policy và task ownership |
| Không thấy log của task người khác | Task read permission bị giới hạn | Kiểm tra isTaskOwner và audit scope |
| Recovery tiếp tục nhưng thiếu file | Workspace serialization chưa bật hoặc provider chưa đăng ký | Cấu hình workspaceProvider |
| Recovery chạy action tạo resource lần nữa | Action không idempotent/checkpoint | Sửa action và provider idempotency |
| Cleanup step không chạy sau lỗi | Điều kiện step không dùng status check function | Kiểm tra failure/always expression |
| Cleanup không chạy khi user cancel | Cancellation dừng các step tiếp theo | Xử lý trong abort-aware action và reconciliation |
| Cleanup xóa nhầm tài nguyên cũ | Không kiểm tra ownership marker | Chỉ cleanup resource được chứng minh do task tạo |
| Task log chứa secret | Action tự log input hoặc exception chưa redact | Dùng logger redacting và loại bỏ secret khỏi log |
| Audit không có event mong muốn | Auditor service/config chưa được tích hợp hoặc event bị lỗi | Kiểm tra audit backend và event failure |

## 12. Bài thực hành: phục hồi workflow tạo service an toàn

### Bối cảnh

DEVOPS_BACKSTAGE có template tạo một service mới. Workflow gồm các bước: tạo repository trong GitHub, tạo cloud project, deploy workload lên Kubernetes và đăng ký entity vào Software Catalog. Giả sử repository và cloud project đã được tạo nhưng deployment thất bại.

### Phần A — Đánh giá task lỗi

1. Mở Task List và chọn task thất bại.
2. Ghi lại task ID, template ref, người khởi tạo và step lỗi.
3. Đọc logs của publishRepo, createProject và deployWorkload.
4. Truy vấn GitHub để xác minh repository.
5. Truy vấn cloud provider để xác minh project.
6. Kiểm tra resource marker và ledger nếu có.
7. Xác định deployment có tạo workload dở dang hay không.

### Phần B — Chọn cách chạy lại

1. Nếu lỗi do quota/network đã được khắc phục và actions idempotent, dùng Retry khi task đủ điều kiện.
2. Nếu muốn đổi project name hoặc region, dùng Start Over và xác minh resource cũ trước.
3. Nếu workflow không nên tiếp tục, cleanup resource tạm do task sở hữu.
4. Nếu task bị cancel giữa lúc tạo cloud project, tra cứu bằng idempotency key thay vì giả định project chưa tồn tại.

### Phần C — Bổ sung cleanup và idempotency

1. Gắn task ID và step ID vào metadata resource.
2. Dùng idempotency key cho thao tác create.
3. Dùng checkpoint cho custom action cần phục hồi.
4. Tạo cleanup action chỉ xóa resource có marker thuộc task hiện tại và đủ điều kiện xóa.
5. Dùng status check failure cho cleanup sau lỗi step.
6. Dùng status check always cho audit/finalization không phá hủy.
7. Hỗ trợ signal trong action đang chạy để phản hồi Cancel.
8. Tạo job reconciliation để xử lý resource còn sót sau cancellation hoặc process crash.

### Phần D — Kiểm thử

| Kịch bản | Kết quả mong đợi |
|---|---|
| Retry task sau lỗi deployment | Repository/project không bị tạo trùng |
| Start Over cùng input | Resource cũ được phát hiện; reuse/conflict theo policy |
| Cancel trước khi tạo resource | Không có resource mới |
| Cancel sau khi tạo repository | Task dừng; repository được ghi nhận, không tự xóa ngoài policy |
| Cancel trong lúc cloud create | Action abort nếu SDK hỗ trợ; reconciliation tìm resource theo key |
| Cleanup sau step failure | Chỉ resource tạm do task tạo được thu hồi |
| Cleanup gặp provider outage | Task/audit ghi rõ cleanup pending/failed |
| Backend restart khi task processing | Recovery tiếp tục từ step phù hợp và không tạo duplicate |
| Người khác hủy task | Permission policy từ chối |
| Người tạo retry task | Chỉ được phép khi có task read + create permission |

### Tiêu chí hoàn thành

- Phân biệt được Cancel, Retry, Start Over và Task Recovery.
- Biết cách đọc task state, logs, outputs và kiểm tra resource ngoài.
- Hiểu rằng cancel không tự rollback side effect.
- Custom action phản hồi AbortSignal khi có thể.
- Resource được gắn ownership marker và idempotency key.
- Cleanup step dùng đúng failure; audit/finalization dùng always phù hợp.
- Retry/recovery không tạo duplicate resource.
- Permission policy kiểm soát read/cancel/retry riêng biệt.
- Có ledger hoặc reconciliation cho tài nguyên mồ côi.
- Audit không chứa secrets.

### Câu hỏi tự kiểm tra

1. Vì sao task cancelled vẫn có thể để lại cloud project?
2. Khác nhau giữa Retry API và Start Over trong UI là gì?
3. Khi nào failure hữu ích hơn always?
4. Vì sao cleanup step sau Cancel không phải bảo đảm?
5. signal có vai trò gì trong custom action?
6. Vì sao idempotency key cần gắn với task và step?
7. Checkpoint giải quyết vấn đề gì khi Task Recovery chạy lại?
8. Tại sao Start Over cần business key hoặc kiểm tra resource tồn tại?
9. Cancel và retry task yêu cầu các permission nào?
10. Khi cleanup thất bại, cần lưu thông tin gì để reconciliation xử lý?
11. Vì sao không nên tự động xóa resource chỉ dựa trên task status?
12. Workspace serialization khác task recovery như thế nào?

## 13. Tài liệu tham khảo

- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/)
- [Backstage — Software Template Configuration và Task Recovery](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage — Writing Templates: Status Check Functions](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage — Writing Custom Actions và Checkpoints](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage — Authorizing Scaffolder Tasks](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage — Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/)
- [Backstage — ActionContext API](https://backstage.io/api/next/types/_backstage_plugin-scaffolder-node.index.ActionContext.html)
- [Backstage — Release v1.55.0](https://backstage.io/docs/releases/v1.55.0/)
- [Backstage — Release v1.55.0 Changelog](https://backstage.io/docs/releases/v1.55.0-changelog/)

> **Lưu ý phiên bản:** Task Recovery và workspace provider phụ thuộc phiên bản @backstage/plugin-scaffolder-backend và module tương ứng. signal, checkpoint, retry API, permission exports và Task List UI có thể thay đổi theo phiên bản. Các cloud provider methods trong ví dụ là API giả định của custom integration; cần triển khai theo SDK và ownership model của hệ thống đích. Bài này tập trung vào đánh giá retry/cancel và tài nguyên ngoài; chưa thực hiện vòng Content QA chuyên môn.



