# Thiết kế xử lý bù trừ và xác nhận kết quả ở hệ thống đích

## 1. Mục tiêu và bối cảnh

Software Template trong Backstage có thể tạo repository, khởi tạo cấu hình CI/CD, cấp namespace Kubernetes, triển khai workload, đăng ký entity vào Software Catalog và gọi API của các nền tảng nội bộ. Những thao tác này tác động tới nhiều hệ thống độc lập. Một workflow có thể tạo repository thành công nhưng triển khai Kubernetes thất bại; deployment có thể đã được tạo nhưng request trả về timeout; Catalog có thể nhận đăng ký nhưng entity chưa được xử lý xong.

Scaffolder thực thi các action theo thứ tự. Khi một step thất bại, các step tiếp theo mặc định bị bỏ qua và task được đánh dấu thất bại. Những thay đổi đã xảy ra ở Git provider, cloud hoặc Kubernetes không tự động được hoàn tác. Vì vậy, template có side effect cần thiết kế rõ:

- **Hành động tiến (forward action):** tạo hoặc thay đổi tài nguyên ở hệ thống đích.
- **Xác nhận (verification):** đọc lại trạng thái từ hệ thống đích để chứng minh kết quả mong muốn đã thực sự tồn tại.
- **Hành động bù trừ (compensation):** sửa trạng thái hoặc hoàn tác tác động của các bước đã thành công khi workflow không thể hoàn tất.
- **Đối soát (reconciliation):** xử lý những trường hợp kết quả chưa rõ, thao tác bù trừ thất bại hoặc task bị dừng giữa chừng.

Bài học thuộc chương **Quy trình Scaffolder** của module `DEVOPS_BACKSTAGE`. Nội dung sử dụng mô hình Saga để thiết kế workflow nhiều hệ thống, kết hợp `failure()`, `always()`, custom actions, checkpoints và xác nhận trạng thái ở hệ thống đích.

Sau bài học, bạn có thể:

1. Giải thích vì sao Scaffolder không cung cấp transaction phân tán bao trùm Git, Kubernetes, cloud và Catalog.
2. Xây dựng chuỗi forward action và compensation theo thứ tự phụ thuộc.
3. Dùng `failure()` cho các bước bù trừ và `always()` cho hậu xử lý.
4. Thiết kế action idempotent để task recovery hoặc retry không tạo tài nguyên trùng.
5. Phân biệt API chấp nhận request với trạng thái tài nguyên đã sẵn sàng.
6. Xác nhận kết quả bằng cách đọc lại trạng thái từ API có thẩm quyền của hệ thống đích.
7. Xử lý timeout, partial success, cancellation và compensation thất bại.

## 2. Vì sao cần compensation?

### 2.1. Scaffolder chạy các step tuần tự

Template mô tả một danh sách `spec.steps`. Mỗi step gọi một action, truyền input và có thể nhận output để step sau sử dụng. Ví dụ cơ bản:

```yaml
steps:
  - id: fetch
    name: Tạo nội dung ban đầu
    action: fetch:template
    input:
      url: ./skeleton

  - id: publish
    name: Tạo repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: register
    name: Đăng ký Catalog entity
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
```

Nếu `publish` thành công nhưng `register` thất bại, repository vẫn tồn tại trên Git provider. Task thất bại không có nghĩa repository tự biến mất. Tương tự, nếu một step đã tạo namespace hoặc cloud resource rồi step sau lỗi, tài nguyên đó vẫn có thể tồn tại.

Scaffolder có thể dừng chuỗi step, ghi log và cho phép người dùng xem hoặc retry task. Những khả năng này không thay thế quy trình hoàn tác tác động bên ngoài.

### 2.2. Không có một transaction chung cho nhiều hệ thống

Một workflow có thể gọi:

| Hệ thống | Side effect ví dụ | Cách xác nhận |
| --- | --- | --- |
| Git provider | Tạo repository, branch hoặc pull request | Đọc repository qua API và kiểm tra default branch/commit |
| Kubernetes | Tạo namespace, apply Deployment | Đọc object và trạng thái rollout từ Kubernetes API |
| Cloud provider | Tạo database, bucket hoặc IAM binding | Đọc resource ID và trạng thái provisioning từ cloud API |
| Software Catalog | Đăng ký Location hoặc entity | Truy vấn Catalog để xác nhận entity đã được xử lý |
| CI/CD platform | Tạo pipeline hoặc khởi chạy deployment | Đọc pipeline run và trạng thái kết thúc từ API |

Các hệ thống có API, thời gian xử lý và semantics lỗi khác nhau. Một request có thể thành công ở hệ thống A nhưng thất bại ở hệ thống B. Backstage không thể dùng một lệnh rollback duy nhất để đưa mọi hệ thống trở lại trạng thái ban đầu.

### 2.3. Compensation là thao tác nghiệp vụ, không phải nút Undo

Compensation thường là một thao tác mới nhằm đưa hệ thống về trạng thái chấp nhận được. Nó không nhất thiết là nghịch đảo hoàn hảo của thao tác ban đầu:

- Tạo namespace mới có thể được bù trừ bằng xóa namespace nếu namespace được tạo riêng cho task và chưa chứa dữ liệu cần giữ.
- Triển khai phiên bản mới có thể được bù trừ bằng rollback về revision trước.
- Cấp quyền có thể được bù trừ bằng thu hồi quyền vừa cấp.
- Tạo repository có thể được bù trừ bằng archive hoặc delete theo chính sách của tổ chức.
- Gửi email hoặc phát thông báo không thể thu hồi; có thể gửi thông báo đính chính hoặc ghi nhận sự cố.

Trước khi viết template, hãy xác định hành động bù trừ an toàn cho từng side effect. Với tài nguyên dùng chung hoặc đã tồn tại trước task, compensation thường phải khôi phục trạng thái trước đó hoặc bỏ qua, không xóa tài nguyên.

## 3. Thiết kế workflow theo mô hình Saga

### 3.1. Các pha của một workflow có side effect

Một workflow tự phục vụ có thể chia thành các pha:

1. **Preflight:** kiểm tra input, quyền, quota, host, tên tài nguyên và điều kiện tiên quyết.
2. **Execute:** thực hiện lần lượt các forward action và ghi lại định danh tài nguyên.
3. **Verify:** đọc trạng thái từ hệ thống đích, chờ trạng thái bất đồng bộ hoàn tất và kiểm tra điều kiện mong đợi.
4. **Finalize:** đăng ký metadata, tạo liên kết Catalog và công bố output đã được xác nhận.
5. **Compensate:** nếu một bước thất bại, thực hiện các thao tác bù trừ theo thứ tự ngược với các phụ thuộc đã tạo.
6. **Audit/Reconcile:** ghi nhận kết quả và tạo đầu mối xử lý thủ công nếu không thể bù trừ hoàn toàn.

Sơ đồ luồng:

```mermaid
flowchart TD
    A["Nhận input từ Software Template"] --> B["Preflight: kiểm tra điều kiện"]
    B --> C["Forward actions: tạo repository / namespace / deployment"]
    C --> D["Verify: đọc lại trạng thái từ hệ thống đích"]
    D --> E{"Đạt trạng thái mong đợi?"}
    E -->|Có| F["Finalize: đăng ký Catalog và công bố kết quả"]
    E -->|Không hoặc timeout| G["Task thất bại"]
    C -->|Một action lỗi| G
    F --> H["Audit: hoàn tất"]
    G --> I["Compensation theo thứ tự ngược"]
    I --> J{"Bù trừ hoàn tất?"}
    J -->|Có| K["Audit: đã rollback"]
    J -->|Không| L["Ghi nhận cần reconciliation"]
    L --> M["Vận hành xử lý phần còn lại"]
```

### 3.2. Ghi nhận trạng thái và quyền sở hữu tài nguyên

Mỗi forward action nên trả về hoặc lưu lại:

- ID ổn định của tài nguyên ở hệ thống đích.
- Tên/namespace/project/repository cần cho bước tiếp theo.
- Revision hoặc version trước và sau thay đổi nếu có.
- Task ID tạo ra thay đổi.
- Tài nguyên được tạo mới hay đã tồn tại trước task.
- Trạng thái xác nhận và thời điểm xác nhận.

Task ID của Scaffolder có thể truy cập trong template bằng `context.task.id` và trong custom action bằng `ctx.task.id` ở các phiên bản hỗ trợ trường này (được bổ sung từ Backstage 1.35.0). Có thể gắn task ID vào label, annotation hoặc idempotency key để xác định tài nguyên thuộc lần chạy nào.

Không chỉ dựa vào tên tài nguyên để quyết định xóa. Một namespace có thể đã tồn tại trước khi task chạy; compensation xóa theo tên mà không kiểm tra quyền sở hữu có thể làm mất tài nguyên của nhóm khác.

### 3.3. Thực hiện compensation theo thứ tự ngược

Nếu workflow tạo repository, sau đó tạo namespace, rồi triển khai workload, các phụ thuộc thường có dạng:

```text
Repository -> Namespace -> Deployment
```

Khi rollback, xử lý theo chiều ngược:

1. Rollback hoặc xóa Deployment.
2. Xóa namespace nếu task đã tạo namespace đó và namespace đủ điều kiện xóa.
3. Archive hoặc xóa repository nếu chính task tạo repository và chính sách cho phép.

Thứ tự ngược giúp tránh xóa một tài nguyên nền trong khi tài nguyên phía trên vẫn còn phụ thuộc. Compensation phải được thiết kế độc lập và idempotent để có thể chạy lại khi một lần rollback bị gián đoạn.

## 4. Dùng failure() và always() trong Software Template

### 4.1. Hành vi mặc định sau khi một step thất bại

Mặc định, khi một step thất bại, các step phía sau bị bỏ qua và task được đánh dấu failed. Một điều kiện boolean thông thường không làm step chạy tiếp sau lỗi.

Scaffolder cung cấp hai status-check function:

| Hàm | Hành vi |
| --- | --- |
| `failure()` | Chạy step khi một step trước đó đã thất bại |
| `always()` | Chạy step bất kể các step trước đó thành công hay thất bại |

Sau khi đã có lỗi, Scaffolder chỉ cố chạy các step tiếp theo có `if` gọi `failure()` hoặc `always()`. Hai hàm phải nằm trong biểu thức template ở trường `if`.

### 4.2. failure() dành cho compensation

Ví dụ tối giản:

```yaml
steps:
  - id: createRepo
    name: Tạo repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: deploy
    name: Triển khai ứng dụng
    action: acme:kubernetes:deployment:apply
    input:
      namespace: ${{ parameters.namespace }}
      name: ${{ parameters.name }}

  - id: cleanupRepo
    name: Bù trừ: xóa repository do task tạo
    action: acme:scm:repository:delete
    if: ${{ failure() }}
    input:
      repoUrl: ${{ parameters.repoUrl }}
      taskId: ${{ context.task.id }}
```

Nếu `deploy` thất bại, `cleanupRepo` được chạy để bù trừ repository đã tạo. Action `acme:scm:repository:delete` trong ví dụ là custom action của tổ chức; nó cần xác minh repository thuộc task hiện tại trước khi xóa và phải xử lý trường hợp repository chưa tồn tại như một no-op an toàn.

### 4.3. always() dành cho audit và hậu xử lý

Dùng `always()` cho những công việc cần thực hiện dù task thành công hay thất bại:

```yaml
- id: audit
  name: Ghi nhận kết quả workflow
  action: acme:workflow:audit
  if: ${{ always() }}
  input:
    taskId: ${{ context.task.id }}
    template: create-service
    repository: ${{ parameters.repoUrl }}
```

Audit action nên ghi task ID, template, người khởi tạo nếu có, tài nguyên liên quan, kết quả từng compensation và correlation ID. Không ghi token, private key, secret hoặc payload nhạy cảm vào log.

Không dùng `always()` cho hành động xóa/rollback thông thường, vì chúng cũng chạy khi workflow thành công. Hãy dành `failure()` cho compensation và `always()` cho audit, thông báo hoặc ghi nhận trạng thái cuối.

### 4.4. Cancellation không đồng nghĩa với failure

Khi người dùng hủy task, Scaffolder gửi abort signal tới task và không chạy các step tiếp theo. Step hiện tại chỉ dừng nếu action đó hỗ trợ hủy. Vì vậy, không giả định rằng các step `failure()` sẽ luôn chạy khi task bị cancel.

Với action có thời gian chạy dài hoặc tạo tài nguyên bên ngoài, cần:

- Thiết kế action để xử lý cancellation và dọn phần tài nguyên nó vừa tạo nếu có thể.
- Gửi task ID/idempotency key tới hệ thống đích để có thể truy vết.
- Có cơ chế reconciliation bên ngoài Scaffolder cho những thao tác bị dừng giữa chừng.
- Không dựa vào `always()` như một khối `finally` có thể bảo đảm chạy sau mọi kiểu shutdown hoặc process crash.

## 5. Nguyên tắc thiết kế compensation an toàn

### 5.1. Chỉ bù trừ tài nguyên do workflow sở hữu

Trước khi xóa hoặc rollback, action phải xác định tài nguyên có thực sự được task hiện tại tạo hoặc thay đổi hay không. Một số cách đánh dấu:

- Gắn label/annotation như `backstage.io/scaffolder-task-id` với giá trị task ID.
- Lưu bản ghi operation trong một ledger nội bộ gồm task ID, resource ID, owner và trạng thái.
- Dùng idempotency key được hệ thống đích hỗ trợ.
- Lưu revision trước khi thay đổi để có thể khôi phục chính xác.

Nếu tài nguyên đã tồn tại trước task, không xóa nó chỉ vì step sau thất bại. Action có thể trả trạng thái `alreadyExists` và bỏ qua thao tác tạo; khi đó compensation chỉ khôi phục phần mà workflow thực sự thay đổi.

### 5.2. Compensation phải idempotent

Compensation có thể được chạy lại do task retry, thao tác vận hành lặp lại hoặc lỗi mạng khiến kết quả lần chạy trước chưa rõ. Hãy thiết kế để:

- Xóa một resource đã xóa trả về kết quả thành công/no-op nếu chính sách cho phép.
- Rollback về revision đã áp dụng không làm thay đổi thêm nếu resource đã ở revision đó.
- Thu hồi một quyền đã thu hồi không tạo lỗi nghiệp vụ mới.
- Unregister một location không tồn tại không xóa nhầm location khác.
- Chỉ thao tác trên tài nguyên có task ID hoặc operation ID khớp.

Không nuốt mọi exception rồi báo rollback thành công. Nếu không thể xác minh trạng thái cuối, action cần ghi rõ lỗi và để workflow hoặc quy trình reconciliation biết rằng còn việc phải xử lý.

### 5.3. Bù trừ theo thứ tự ngược và tách từng hành động

Mỗi forward action nên có compensation tương ứng, hoặc có giải thích vì sao không thể bù trừ. Không gom mọi thao tác xóa vào một action lớn khó kiểm tra. Các bước riêng giúp:

- Nhìn thấy step nào rollback thành công/thất bại trong task log.
- Tiếp tục cleanup các tài nguyên khác khi một compensation gặp lỗi.
- Retry đúng compensation còn thiếu.
- Giữ thứ tự phụ thuộc rõ ràng.

Khi một compensation thất bại, các step cleanup tiếp theo vẫn nên được thiết kế để chạy nếu còn an toàn. Các step có `failure()` tiếp tục được xét sau lỗi; do đó, một cleanup action thất bại không nhất thiết ngăn các cleanup action sau chạy.

### 5.4. Dùng input ổn định cho bước cleanup

Step `failure()` có thể chạy dù step tạo tài nguyên chưa từng chạy hoặc đã thất bại trước khi trả output. Vì vậy, không nên phụ thuộc duy nhất vào `steps.create.output.resourceId` cho mọi cleanup. Ưu tiên:

- Tên resource/namespace/repository đã được xác định từ parameter.
- Task ID hoặc idempotency key có thể tái tạo.
- Một ledger bên ngoài có thể tra cứu theo task ID.
- Action cleanup có thể kiểm tra tài nguyên tồn tại và quyền sở hữu trước khi thực hiện.

Nếu cần dùng output của step trước, action phải xử lý trường hợp output chưa có và trả về no-op an toàn thay vì xóa nhầm hoặc làm hỏng toàn bộ chuỗi compensation.

## 6. Idempotency, checkpoint và Task Recovery

### 6.1. Vì sao một action có thể chạy nhiều lần?

Scaffolder hỗ trợ Task Recovery để khôi phục task đang xử lý khi worker restart hoặc crash. Khi bật recovery:

- Task có heartbeat cũ có thể được đưa về trạng thái có thể tiếp tục.
- Các step đã hoàn tất được bỏ qua.
- Output của step đã hoàn tất được khôi phục cho step sau.
- Step chưa được ghi nhận hoàn tất có thể được thực thi lại.

Có một cửa sổ lỗi quan trọng: action có thể đã tạo tài nguyên ở hệ thống đích nhưng tiến trình dừng trước khi Scaffolder ghi nhận step hoàn tất. Khi task chạy lại, action đó có thể được gọi lần nữa. Nếu mỗi lần gọi đều tạo một tài nguyên mới, retry sẽ sinh bản sao.

### 6.2. Dùng idempotency key ở hệ thống đích

Với API hỗ trợ idempotency key, hãy gửi một khóa ổn định cho cùng một thao tác:

```text
scaffolder:<task-id>:namespace.create:v1
```

Hệ thống đích nên trả lại cùng operation/resource khi nhận lại key đó, thay vì tạo thêm resource. Nếu API không hỗ trợ idempotency key, có thể dùng tên xác định, label task ID và thao tác read-before-create:

1. Tìm resource theo tên/operation ID.
2. Nếu resource tồn tại và được đánh dấu thuộc task hiện tại, trả lại ID hiện có.
3. Nếu resource tồn tại nhưng thuộc owner/task khác, dừng với lỗi xung đột.
4. Nếu chưa tồn tại, tạo resource và gắn marker sở hữu.
5. Đọc lại resource để xác nhận.

Read-before-create cần kết hợp ràng buộc uniqueness hoặc idempotency phía hệ thống đích để xử lý race condition giữa hai request đồng thời.

### 6.3. Dùng ctx.checkpoint trong custom action

Custom action có thể dùng `ctx.checkpoint` để Scaffolder lưu kết quả của một thao tác đã hoàn tất. Khi task recovery chạy lại và checkpoint đó đã thành công, callback được bỏ qua và kết quả đã lưu được trả lại.

Ví dụ rút gọn cho action tạo namespace:

```typescript
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

export const createNamespaceAction = (client: KubernetesClient) =>
  createTemplateAction({
    id: 'acme:kubernetes:namespace:create',
    schema: {
      input: {
        name: z => z.string(),
        taskId: z => z.string(),
      },
      output: {
        namespaceUid: z => z.string(),
        createdByTask: z => z.boolean(),
      },
    },
    async handler(ctx) {
      const createOrFind = async () => {
        const existing = await client.getNamespace(ctx.input.name);

        if (existing) {
          const ownerTask = existing.labels?.['backstage.io/scaffolder-task-id'];
          if (ownerTask !== ctx.input.taskId) {
            throw new Error('Namespace already exists and is not owned by this task');
          }
          return { uid: existing.uid, createdByTask: true };
        }

        const created = await client.createNamespace({
          name: ctx.input.name,
          labels: {
            'backstage.io/scaffolder-task-id': ctx.input.taskId,
          },
          idempotencyKey:
            'scaffolder:' + ctx.input.taskId + ':namespace.create:v1',
        });

        return { uid: created.uid, createdByTask: true };
      };

      const result = ctx.checkpoint
        ? await ctx.checkpoint({
            key: 'namespace.create.v1',
            fn: createOrFind,
          })
        : await createOrFind();

      ctx.output('namespaceUid', result.uid);
      ctx.output('createdByTask', result.createdByTask);
      ctx.logger.info('Namespace creation confirmed', {
        namespace: ctx.input.name,
        taskId: ctx.input.taskId,
      });
    },
  });
```

`KubernetesClient`, `z` và các kiểu trả về trong ví dụ là phần phụ thuộc do module thực tế cung cấp; cần thay bằng client/schema tương ứng. Điểm quan trọng là checkpoint lưu kết quả, còn idempotency key và marker ở hệ thống đích bảo vệ cửa sổ lỗi giữa side effect và lúc checkpoint được ghi nhận.

Checkpoint key phải duy nhất trong phạm vi task. Khi thay đổi kiểu dữ liệu trả về hoặc semantics của checkpoint, hãy đổi version của key, ví dụ từ `namespace.create.v1` sang `namespace.create.v2`.

### 6.4. Cấu hình Task Recovery

Có thể bật recovery trong `app-config.yaml`:

```yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout:
      seconds: 30
```

Task Recovery không tự động bảo đảm workspace file được lưu qua lần restart. Nếu workflow cần file trong `ctx.workspacePath` tồn tại sau khi worker dừng, phải cài và cấu hình workspace provider phù hợp. Tài liệu Backstage hiện có provider database và GCS; provider database có giới hạn dung lượng và được khuyến nghị chủ yếu cho development.

Ngay cả khi không bật Task Recovery, người dùng vẫn có thể chạy lại template hoặc thao tác tạo tương tự. Vì vậy, idempotency vẫn cần được thiết kế ở custom action và hệ thống đích, không chỉ dựa vào checkpoint.

## 7. Xác nhận kết quả ở hệ thống đích

### 7.1. Phân biệt request được chấp nhận với tài nguyên đã sẵn sàng

Một API trả `200`, `201` hoặc `202` chỉ nói lên điều mà API contract quy định:

- `201 Created` thường cho biết resource đã được tạo, nhưng chưa chứng minh workload đã healthy.
- `202 Accepted` thường cho biết hệ thống đã nhận operation bất đồng bộ, chưa chứng minh operation hoàn tất.
- Một action kết thúc không lỗi có thể chỉ xác nhận request được gửi thành công.

Ví dụ, Kubernetes API chấp nhận Deployment manifest không có nghĩa Pod đã Ready. Cloud API trả operation ID không có nghĩa database đã có thể nhận kết nối. Catalog nhận Location không có nghĩa entity đã xuất hiện ở trạng thái được xử lý thành công.

Do đó, hãy xác định **trạng thái đích cần đạt** trước khi viết action. Ví dụ:

| Tác vụ | Điều kiện xác nhận |
| --- | --- |
| Tạo repository | Repository có thể đọc được, đúng owner/name, branch mặc định tồn tại và commit khởi tạo đã được ghi |
| Triển khai Kubernetes | Deployment quan sát được đúng namespace/name, generation đã cập nhật và số replica sẵn sàng đạt yêu cầu |
| Tạo database | Resource có trạng thái ready/available và kiểm tra kết nối thành công |
| Tạo pipeline | Run tồn tại, đã kết thúc và kết quả là success |
| Đăng ký Catalog | Entity reference truy vấn được và trạng thái processing không có lỗi cần xử lý |

### 7.2. Đọc lại từ API có thẩm quyền

Action xác nhận nên truy vấn hệ thống đích sau khi action tạo/cập nhật kết thúc. Không dùng riêng:

- Log “request sent”.
- Output do action tạo tài nguyên tự khai báo mà chưa đọc lại.
- Một URL được ghép từ parameter.
- Task status `completed`.

Hãy lấy ID, generation, revision hoặc trạng thái thực tế từ API đích. Với hệ thống eventual consistency, có thể cần chờ một khoảng thời gian trước khi dữ liệu đọc lại phản ánh thay đổi mới.

### 7.3. Poll có giới hạn và phân loại lỗi

Với operation bất đồng bộ, verification action nên:

1. Gửi hoặc nhận operation ID từ bước tạo.
2. Poll endpoint trạng thái bằng operation ID.
3. Dùng deadline/timeout tổng thể.
4. Tăng khoảng nghỉ giữa các lần poll (backoff) và tôn trọng rate limit.
5. Dừng sớm nếu trạng thái là terminal failure.
6. Chỉ trả thành công khi các điều kiện mong đợi đều đúng.
7. Khi timeout, báo rõ kết quả là chưa xác nhận; không tự kết luận rằng hệ thống đích chưa tạo resource.

Pseudo-code:

```typescript
const deadline = Date.now() + timeoutMs;
let delayMs = 1000;

while (Date.now() < deadline) {
  const observed = await targetApi.getDeployment(namespace, name);

  if (observed.status?.failedReason) {
    throw new Error(
      'Deployment reached a terminal failure: ' +
      observed.status.failedReason,
    );
  }

  if (
    observed.status?.observedGeneration >= observed.metadata.generation &&
    observed.status?.readyReplicas >= expectedReplicas
  ) {
    ctx.output('deploymentUid', observed.metadata.uid);
    ctx.output('readyReplicas', observed.status.readyReplicas);
    ctx.output('verifiedGeneration', observed.status.observedGeneration);
    return;
  }

  await sleep(delayMs);
  delayMs = Math.min(delayMs * 2, 10000);
}

throw new Error('Timed out before the target deployment became ready');
```

Đây là pseudo-code minh họa; cấu trúc status thực tế phụ thuộc API/client của hệ thống đích. Trong custom action production, cần giới hạn số lần gọi, xử lý HTTP 429/5xx, phân biệt lỗi xác thực với lỗi terminal và dùng cơ chế chờ có thể hủy khi phù hợp.

### 7.4. Timeout có thể là kết quả chưa rõ

Nếu request tạo resource bị timeout, có hai khả năng:

- Hệ thống chưa nhận hoặc chưa thực hiện thao tác.
- Hệ thống đã thực hiện thao tác nhưng response bị mất trên đường về.

Đừng lập tức gửi lại lệnh tạo hoặc xóa theo suy đoán. Hãy truy vấn bằng idempotency key, operation ID, tên xác định hoặc task label. Nếu tìm thấy resource thuộc task hiện tại, tiếp tục từ trạng thái đã tồn tại. Nếu không thể xác định, ghi nhận trạng thái `unknown` để reconciliation xử lý.

### 7.5. Chỉ công bố output sau khi xác nhận

`ctx.output` nên chứa dữ liệu lấy từ hệ thống đích sau bước verification, ví dụ:

- Resource ID/UID.
- URL thực tế của repository hoặc dashboard.
- Revision/generation đã quan sát.
- Số replica Ready hoặc trạng thái operation.
- Entity reference đã đọc được từ Catalog.

Phần `spec.output` của template có thể tạo liên kết tới repository hoặc Catalog entity bằng output của step publish/register. Để tránh hiển thị một kết quả chưa sẵn sàng như thành công, hãy đặt bước verify trước khi tạo output cuối hoặc chỉ tạo output sau khi verification action trả thành công.

## 8. Ví dụ workflow nhiều hệ thống có compensation

### 8.1. Kịch bản

Một template tạo dịch vụ mới theo thứ tự:

1. Kiểm tra trước điều kiện và quyền.
2. Tạo repository trên SCM.
3. Tạo namespace Kubernetes.
4. Triển khai workload.
5. Đọc lại Deployment cho đến khi đủ replica Ready.
6. Đăng ký entity vào Software Catalog.
7. Đọc lại Catalog để xác nhận entity đã xuất hiện.

Các action có tiền tố `acme:` dưới đây là custom action minh họa, cần được triển khai và đăng ký trong Scaffolder backend. Chúng phải lưu task ID/operation ID và xác định rõ tài nguyên nào do task tạo.

### 8.2. Template YAML

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service-with-rollback
  title: Tạo service có xác nhận và xử lý bù trừ
  description: Tạo repository, deploy Kubernetes và đăng ký Catalog.
spec:
  owner: group:default/platform-team
  type: service

  parameters:
    - title: Thông tin service
      required:
        - name
        - namespace
        - image
        - repoUrl
      properties:
        name:
          title: Tên service
          type: string
        namespace:
          title: Kubernetes namespace
          type: string
        image:
          title: Container image
          type: string
        repoUrl:
          title: Repository
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com

  steps:
    - id: preflight
      name: Kiểm tra điều kiện tiên quyết
      action: acme:workflow:preflight
      input:
        name: ${{ parameters.name }}
        namespace: ${{ parameters.namespace }}
        repoUrl: ${{ parameters.repoUrl }}

    - id: publishRepo
      name: Tạo repository
      action: acme:scm:repository:create
      input:
        repoUrl: ${{ parameters.repoUrl }}
        taskId: ${{ context.task.id }}
        description: Service ${{ parameters.name }} được tạo từ Backstage

    - id: createNamespace
      name: Tạo namespace
      action: acme:kubernetes:namespace:create
      input:
        name: ${{ parameters.namespace }}
        taskId: ${{ context.task.id }}

    - id: deploy
      name: Triển khai workload
      action: acme:kubernetes:deployment:apply
      input:
        namespace: ${{ parameters.namespace }}
        name: ${{ parameters.name }}
        image: ${{ parameters.image }}
        taskId: ${{ context.task.id }}

    - id: verifyDeployment
      name: Xác nhận Deployment sẵn sàng
      action: acme:kubernetes:deployment:verify
      input:
        namespace: ${{ parameters.namespace }}
        name: ${{ parameters.name }}
        expectedReplicas: 2
        timeoutSeconds: 180

    - id: registerCatalog
      name: Đăng ký Catalog entity
      action: acme:catalog:location:register
      input:
        repoUrl: ${{ parameters.repoUrl }}
        catalogInfoPath: /catalog-info.yaml
        taskId: ${{ context.task.id }}

    - id: verifyCatalog
      name: Xác nhận entity trong Catalog
      action: acme:catalog:entity:verify
      input:
        entityRef: ${{ steps.registerCatalog.output.entityRef }}
        timeoutSeconds: 120

    # Compensation chạy theo thứ tự ngược với các forward action.
    - id: unregisterCatalog
      name: Bù trừ đăng ký Catalog
      action: acme:catalog:location:unregister
      if: ${{ failure() }}
      input:
        repoUrl: ${{ parameters.repoUrl }}
        catalogInfoPath: /catalog-info.yaml
        taskId: ${{ context.task.id }}

    - id: rollbackDeployment
      name: Bù trừ Deployment
      action: acme:kubernetes:deployment:rollback
      if: ${{ failure() }}
      input:
        namespace: ${{ parameters.namespace }}
        name: ${{ parameters.name }}
        taskId: ${{ context.task.id }}

    - id: deleteNamespace
      name: Bù trừ namespace
      action: acme:kubernetes:namespace:delete
      if: ${{ failure() }}
      input:
        name: ${{ parameters.namespace }}
        taskId: ${{ context.task.id }}

    - id: deleteRepository
      name: Bù trừ repository
      action: acme:scm:repository:delete
      if: ${{ failure() }}
      input:
        repoUrl: ${{ parameters.repoUrl }}
        taskId: ${{ context.task.id }}

    - id: auditSuccess
      name: Ghi nhận workflow thành công
      action: acme:workflow:audit
      if: ${{ !failure() }}
      input:
        taskId: ${{ context.task.id }}
        outcome: succeeded

    - id: auditFailure
      name: Ghi nhận workflow thất bại
      action: acme:workflow:audit
      if: ${{ failure() }}
      input:
        taskId: ${{ context.task.id }}
        outcome: failed

  output:
    links:
      - title: Repository
        url: ${{ steps.publishRepo.output.remoteUrl }}
      - title: Catalog entity
        entityRef: ${{ steps.registerCatalog.output.entityRef }}
    text:
      - title: Deployment verification
        content: Deployment đã đạt trạng thái Ready theo kết quả xác nhận của action verify.
```

### 8.3. Trách nhiệm của từng custom action

| Action | Trách nhiệm cần có |
| --- | --- |
| `acme:workflow:preflight` | Kiểm tra quyền, quota, tên trùng, kết nối và các điều kiện tiên quyết; chưa tạo side effect |
| `acme:scm:repository:create` | Tạo hoặc tìm repository theo idempotency key; ghi task ID vào ledger/metadata và trả URL/ID |
| `acme:kubernetes:namespace:create` | Tạo namespace, gắn task ID, trả UID và phân biệt resource mới với resource có sẵn |
| `acme:kubernetes:deployment:apply` | Apply manifest, lưu revision/operation ID và task ID |
| `acme:kubernetes:deployment:verify` | Đọc trạng thái Deployment từ Kubernetes API, kiểm tra generation và replica Ready trong thời hạn |
| `acme:catalog:location:register` | Đăng ký location, lưu dấu nguồn đăng ký và task ID để cleanup xác định đúng location |
| `acme:catalog:entity:verify` | Poll Catalog API đến khi entity reference truy vấn được và không có processing error cần xử lý |
| Các action rollback/delete/unregister | Chỉ bù trừ resource do task sở hữu; no-op khi chưa tạo hoặc đã được bù trừ |
| `acme:workflow:audit` | Ghi task ID, outcome, resource IDs, compensation result và correlation ID; không ghi secret |

Các action cleanup được gọi bằng input ổn định từ parameters và task ID, nên vẫn có thể chạy nếu step tạo tài nguyên thất bại trước khi trả output. Chúng phải tự kiểm tra ledger/marker và không xóa resource không thuộc task.

### 8.4. Vì sao cleanup Catalog chạy trước?

Forward flow đăng ký Catalog sau khi Deployment đã được xác nhận. Nếu Catalog registration hoặc bước verify Catalog thất bại, compensation cần bỏ đăng ký Location trước, rồi rollback workload, xóa namespace và cuối cùng xử lý repository. Thứ tự này tránh để Catalog tiếp tục tham chiếu tới một dịch vụ đã bị dọn.

Trong ví dụ, unregister là custom action có ledger để chỉ gỡ Location do task hiện tại tạo. Nếu dùng built-in `catalog:register`, cần thiết kế cơ chế ownership tương đương trước khi viết cleanup; không nên unregister một Location chỉ dựa trên URL nếu URL đó có thể đã được một nhóm khác đăng ký từ trước.

### 8.5. Audit thành công và thất bại

`auditSuccess` dùng điều kiện `!failure()` để chỉ chạy khi chưa có step thất bại. `auditFailure` dùng `failure()` để chạy sau lỗi. Nếu cần một sự kiện chung bất kể kết quả, có thể thêm một step với `if: ${{ always() }}` chỉ ghi nhận task đã đi tới bước hậu xử lý.

Nếu một compensation thất bại, task vẫn cần được xem là thất bại và audit phải ghi rõ resource nào chưa được dọn. Không chuyển task thành thành công chỉ vì các bước cleanup đã chạy.

## 9. Khi compensation không hoàn tất

### 9.1. Phân biệt task thất bại và rollback hoàn tất

Task có trạng thái `failed` chỉ cho biết workflow không hoàn thành bình thường. Nó không chứng minh mọi side effect đã được hoàn tác. Cần theo dõi riêng:

- Kết quả của forward action.
- Kết quả xác nhận ở hệ thống đích.
- Từng compensation đã chạy hay chưa.
- Compensation thành công, thất bại hay không cần thực hiện.
- Tài nguyên nào vẫn còn tồn tại và ai đang sở hữu.

Ví dụ một ledger đơn giản:

| Task | Resource | Forward state | Compensation state |
| --- | --- | --- | --- |
| `task-123` | `repo:payments-api` | created | deleted |
| `task-123` | `namespace:payments-dev` | created | deleted |
| `task-123` | `deployment:payments-api` | apply accepted | rollback failed |

Trong ví dụ này, task vẫn failed và cần reconciliation cho Deployment. Không được ghi nhận “rollback thành công” chỉ vì repository và namespace đã được dọn.

### 9.2. Reconciliation cho phần còn lại

Khi compensation thất bại:

1. Ghi task ID, resource ID, lỗi và thời điểm lỗi vào ledger/audit.
2. Giữ lại đủ thông tin để xác định tài nguyên và chủ sở hữu.
3. Tạo cảnh báo hoặc ticket cho nhóm vận hành nếu tài nguyên còn ảnh hưởng hệ thống.
4. Cho phép chạy lại riêng compensation còn thiếu.
5. Sau khi đọc lại trạng thái hệ thống đích, đánh dấu ledger đã được reconcile.

Không retry vô hạn một thao tác có thể phá hủy dữ liệu. Hãy phân loại lỗi tạm thời (network, rate limit, 5xx) với lỗi cần can thiệp (permission denied, resource ownership conflict, policy block).

### 9.3. Không nhầm task status với target status

Scaffolder Task API và event stream giúp xem trạng thái task, step log, cancel/retry và output. Chúng phản ánh quá trình chạy của Scaffolder. Trạng thái của Kubernetes, cloud, Git provider hoặc Catalog vẫn phải được đọc từ API của hệ thống đó.

Một task `completed` là bằng chứng rằng các step đã chạy xong theo logic của template; chất lượng xác nhận phụ thuộc vào việc template có thật sự đọc lại trạng thái đích hay không. Một task `failed` cũng không cho biết tài nguyên đã được rollback nếu template không có compensation hoặc reconciliation.

## 10. Bảo mật và quyền khi chạy action bù trừ

Compensation thường có quyền xóa repository, namespace, deployment hoặc thu hồi IAM. Vì vậy:

- Dùng credential backend có quyền tối thiểu cần thiết cho từng hệ thống.
- Giới hạn action cleanup vào resource ID/task ID được ghi nhận trong ledger.
- Xác minh owner/marker trước khi delete hoặc unregister.
- Không cho người dùng truyền tùy ý endpoint, cluster hoặc resource selector có thể mở rộng phạm vi xóa.
- Kiểm tra permission trước forward action và cả compensation nếu policy của tổ chức yêu cầu.
- Không ghi token, secret hoặc private key vào `ctx.logger`, task output hay audit payload.
- Tách quyền đọc/verify với quyền tạo/xóa nếu nền tảng hỗ trợ credential riêng.

Nếu dùng `scaffolder.requireScmUserCredentials`, các built-in SCM mutation actions được hỗ trợ sẽ yêu cầu token do người dùng cung cấp. Custom action cần tự xác định cách nhận và xác thực credential; cấu hình này không tự động bảo vệ custom action.

Compensation không nên dựa vào input không đáng tin cậy do client gửi lại. Hãy lấy resource ID và owner từ ledger/target API, đối chiếu với task hiện tại rồi mới thực hiện thao tác phá hủy.

## 11. Kiểm thử workflow và custom action

### 11.1. Unit test cho custom action

Backstage cung cấp `createMockActionContext` trong package `@backstage/plugin-scaffolder-node-test-utils` để tạo context giả lập khi kiểm thử handler. Với action tạo tài nguyên, cần kiểm tra:

- Tạo mới thành công và output đúng resource ID.
- Gọi lại cùng task ID trả về resource cũ, không tạo bản sao.
- Resource tồn tại nhưng thuộc task khác thì action dừng với lỗi xung đột.
- Compensation gặp resource đã xóa thì trả no-op an toàn.
- Compensation không xóa resource không có marker ownership phù hợp.
- API đích trả timeout sau khi side effect có thể đã thành công thì action tìm lại resource trước khi retry.

### 11.2. Kiểm thử workflow theo từng điểm lỗi

Không chỉ kiểm thử happy path. Hãy chủ động làm từng forward action thất bại để xác nhận chuỗi bù trừ:

| Điểm lỗi giả lập | Kết quả cần kiểm tra |
| --- | --- |
| Preflight thất bại | Không có side effect nào được tạo |
| Tạo repository thất bại | Cleanup repository no-op an toàn; không xóa tài nguyên có sẵn |
| Tạo namespace thất bại | Repository được bù trừ; không xóa namespace thuộc task khác |
| Deploy thất bại | Namespace và repository được bù trừ |
| Verify Deployment timeout | Đọc lại trạng thái; nếu task sở hữu resource thì rollback theo chính sách |
| Register Catalog thất bại | Unregister no-op nếu chưa tạo location; cleanup các tài nguyên trước đó |
| Verify Catalog thất bại | Gỡ location do task tạo, rollback deployment, xóa namespace và repository |
| Compensation đầu tiên thất bại | Các compensation sau vẫn được thử nếu an toàn; audit ghi phần còn lại |
| Task recovery/retry | Action không tạo bản sao và output được khôi phục đúng |
| Người dùng cancel task | Action đang chạy xử lý cancellation; reconciliation tìm side effect còn sót |

### 11.3. Kiểm thử xác nhận ở hệ thống đích

Với mỗi verification action, cần có test cho:

- Trạng thái mong đợi đã xuất hiện.
- Trạng thái chưa sẵn sàng nhưng vẫn có thể tiến triển.
- Trạng thái terminal failure.
- Hết timeout.
- API trả lỗi tạm thời/rate limit.
- Resource tồn tại nhưng thuộc task hoặc owner khác.
- API chấp nhận thao tác nhưng resource chưa đạt trạng thái Ready.

Trong integration test, dùng sandbox project/namespace/repository riêng. Không chạy test compensation trên tài nguyên production hoặc tài nguyên dùng chung mà test không sở hữu.

## 12. Troubleshooting

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Task failed nhưng repository vẫn tồn tại | Không có compensation hoặc step cleanup không được thực thi | Kiểm tra `failure()` và action cleanup |
| Cleanup step bị bỏ qua sau lỗi | `if` không gọi status-check function hoặc đặt sai vị trí | Dùng điều kiện `failure()` cho compensation |
| Cleanup chạy cả khi workflow thành công | Dùng `always()` cho hành động rollback | Chuyển sang `failure()` |
| Repository/namespace bị tạo trùng khi retry | Action không idempotent hoặc không có idempotency key | Dùng task ID, checkpoint và read-before-create |
| Task completed nhưng workload chưa Ready | Chỉ kiểm tra API apply trả thành công | Thêm verification action đọc Kubernetes API |
| Verify timeout nhưng resource thực tế đã được tạo | Response/operation bất đồng bộ chưa được quan sát | Query theo operation ID/task label trước khi retry hoặc cleanup |
| Xóa nhầm tài nguyên dùng chung | Cleanup chỉ dựa vào tên resource | Kiểm tra task ownership và ledger trước khi delete |
| Entity Catalog chưa xuất hiện sau register | Catalog processing bất đồng bộ hoặc có lỗi | Poll Catalog API và kiểm tra processing errors |
| Task recovery lặp lại action tạo tài nguyên | Side effect thành công nhưng step chưa được ghi nhận hoàn tất | Dùng `ctx.checkpoint` cùng idempotency ở hệ thống đích |
| Cancellation để lại resource | Action không hỗ trợ abort hoặc task không chạy cleanup step tiếp theo | Thiết kế cancellation handling và reconciliation bên ngoài |
| Compensation thất bại nhưng task bị coi là rollback xong | Action nuốt lỗi hoặc audit không ghi từng kết quả | Trả lỗi rõ ràng, lưu trạng thái compensation và tạo reconciliation |

## 13. Bài tập thực hành

Một Software Template tạo dịch vụ `inventory-api` với các tài nguyên:

- Repository Git.
- Namespace Kubernetes.
- Deployment gồm hai replica.
- Catalog entity có owner và System.

Yêu cầu thiết kế workflow:

1. Liệt kê forward action và trạng thái đích phải xác nhận sau mỗi side effect.
2. Đề xuất compensation tương ứng, xác định trường hợp được phép delete và trường hợp phải restore/skip.
3. Viết thứ tự compensation theo chiều ngược với forward flow.
4. Dùng `failure()` cho cleanup và `always()` cho audit.
5. Thiết kế custom action tạo namespace idempotent bằng task ID và checkpoint.
6. Viết verification action poll Kubernetes API đến khi hai replica Ready hoặc timeout.
7. Mô tả cách xác nhận Catalog entity đã được xử lý và cách gỡ Location nếu workflow thất bại.
8. Thiết kế ledger ghi forward state, compensation state và resource ownership.
9. Liệt kê test case cho timeout sau khi API đã tạo resource, retry task và cancellation.

**Tiêu chí hoàn thành:** workflow không để side effect ngoài dự kiến sau lỗi, compensation chỉ tác động tài nguyên do task sở hữu, retry không tạo bản sao, output chỉ công bố sau khi xác nhận hệ thống đích và trường hợp rollback không hoàn tất được ghi nhận để reconciliation.

## Tài liệu tham khảo chính thức

- [Backstage – Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/)
- [Backstage – Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage – Software Template Configuration and Task Recovery](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage – Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/)
- [Backstage – Scaffolder Task API](https://backstage.io/docs/features/software-templates/api/scaffolder/)
- [Backstage – Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/)
