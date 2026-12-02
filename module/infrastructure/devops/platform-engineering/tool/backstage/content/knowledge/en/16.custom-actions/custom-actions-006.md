# Thiết kế hành vi lặp lại ổn định và chống tạo tài nguyên trùng

## 1. Mục tiêu bài học

Custom Scaffolder Action thường gọi API bên ngoài để tạo repository, project cloud, namespace Kubernetes, database, DNS record hoặc pipeline. Một workflow có thể bị chạy lại khi worker khởi động lại, task được recovery, người dùng chọn Start Over hoặc request từ hệ thống ngoài được gửi lặp. Nếu action luôn thực hiện lệnh create mà không kiểm tra kết quả trước đó, một lần thao tác logic có thể tạo nhiều tài nguyên, tính phí nhiều lần hoặc để lại trạng thái không nhất quán.

Một action có hành vi **idempotent** khi thực hiện lại cùng một yêu cầu không làm phát sinh thêm hiệu ứng ngoài dự kiến. Với cùng một khóa thao tác và cùng dữ liệu đầu vào, các lần gọi lặp nên trả về cùng tài nguyên hoặc cùng kết quả logic. Muốn đạt điều đó, cần thiết kế định danh tài nguyên ổn định, phối hợp checkpoint của Scaffolder với cơ chế chống trùng ở hệ thống đích, xử lý đồng thời và kiểm thử cả trường hợp timeout sau khi API đã tạo tài nguyên.

Bài học thuộc chương **Custom actions** của module **DEVOPS_BACKSTAGE**. Module xây dựng cổng thông tin lập trình viên với Software Catalog, metadata sở hữu, Software Templates và TechDocs; custom action vì vậy thường là điểm nối từ workflow tự phục vụ sang Git provider, cloud, cluster và các hệ thống vận hành. Sau bài này, bạn có thể:

- Giải thích idempotency và các tình huống khiến Scaffolder action bị chạy lại.
- Phân biệt task recovery, retry trong cùng task và Start Over tạo task mới.
- Thiết kế idempotency key ổn định theo nghiệp vụ và phạm vi tài nguyên.
- Dùng ctx.checkpoint để lưu kết quả thành công trong phạm vi một task.
- Kết hợp checkpoint với idempotency key ở API hoặc database bên ngoài.
- Xử lý xung đột tên, request đồng thời, timeout và phản hồi không rõ trạng thái.
- Thiết kế create-or-get, upsert và quy tắc nhận diện tài nguyên đã tồn tại.
- Viết custom action có input/output schema rõ ràng và kết quả nhất quán.
- Thiết kế cleanup/compensation an toàn khi workflow thất bại.
- Kiểm thử việc chạy lặp, recovery và nhiều task cùng yêu cầu một tài nguyên.

## 2. Vì sao custom action cần idempotency?

### 2.1. Một workflow có thể được gọi lại

Giả sử template tạo service thực hiện các bước:

1. Tạo project cloud.
2. Tạo namespace Kubernetes.
3. Tạo repository.
4. Đăng ký Component vào Catalog.
5. Cấu hình pipeline.

Nếu worker dừng sau khi project cloud được tạo nhưng trước khi Scaffolder ghi nhận step hoàn tất, action có thể được thực thi lại khi task recovery. Nếu lần gọi thứ hai tạo một project khác, workflow sẽ để lại tài nguyên trùng.

Các tình huống phổ biến:

| Tình huống | Vì sao action có thể chạy lại? | Rủi ro |
| --- | --- | --- |
| Worker restart hoặc crash | Task recovery tiếp tục từ step chưa được ghi nhận hoàn tất | API create được gọi lần nữa |
| Timeout mạng | Provider đã xử lý request nhưng response không về được backend | Backend tưởng request thất bại và retry |
| Retry thủ công | Người vận hành hoặc hệ thống thử lại thao tác | Tạo thêm tài nguyên |
| Start Over | Scaffolder tạo task mới với parameter cũ | Checkpoint cũ không áp dụng cho task mới |
| Hai người chạy template cùng lúc | Hai request cùng tạo một service hoặc project | Race condition, tên trùng |
| Webhook hoặc client gửi request lặp | Một sự kiện được giao nhiều lần | Xử lý cùng nghiệp vụ nhiều lần |

### 2.2. Idempotency không đồng nghĩa với chỉ chạy một lần

Trong hệ thống phân tán, backend không thể luôn biết API bên ngoài đã thực hiện thao tác hay chưa khi kết nối bị đứt. Ví dụ, cloud provider đã tạo project nhưng response bị mất; lần retry không thể chỉ dựa vào lỗi mạng để kết luận thao tác chưa xảy ra.

Mục tiêu thực tế là **cho phép request được gửi nhiều lần nhưng chỉ tạo một hiệu ứng nghiệp vụ**. Action có thể được thực thi nhiều lần; các lần thực thi phải nhận ra cùng một thao tác, truy vấn lại kết quả cũ hoặc yêu cầu hệ thống đích deduplicate.

Không nên hứa “exactly once” chỉ vì đã thêm một lần kiểm tra trước khi gọi API. Giữa database của Backstage và hệ thống bên ngoài thường không có một transaction phân tán chung. Thiết kế đáng tin cậy thường kết hợp retry có kiểm soát, idempotency key, unique constraint và reconciliation.

### 2.3. Các lớp bảo vệ

```mermaid
flowchart TD
    T["Scaffolder task / retry / recovery"]
    A["Custom action"]
    C["Checkpoint trong task"]
    K["Idempotency key ổn định"]
    D["Kho dedup hoặc API provider"]
    R["Tìm tài nguyên đã tồn tại"]
    X["Tạo hoặc cập nhật một lần"]
    O["Trả cùng kết quả logic"]

    T --> A --> C
    C -->|"Đã có kết quả thành công"| O
    C -->|"Chưa có kết quả"| K
    K --> D
    D -->|"Đã xử lý key"| R --> O
    D -->|"Key mới"| X --> D
    X --> O
```

Mỗi lớp giải quyết một phạm vi khác nhau:

- Checkpoint giúp Scaffolder không gọi lại callback đã hoàn tất trong cùng task.
- Idempotency key ở hệ thống đích chống trùng giữa các task hoặc client khác nhau.
- Reconciliation kiểm tra trạng thái tài nguyên thật khi kết quả của request chưa rõ.
- Unique constraint/lock ngăn hai request đồng thời cùng tạo một tài nguyên.

## 3. Hiểu task recovery và checkpoint của Scaffolder

### 3.1. Task recovery có thể thực thi lại action

Scaffolder có cơ chế task recovery để khôi phục task khi worker restart hoặc crash. Khi recovery được bật, task đang xử lý nhưng heartbeat đã cũ có thể được đưa trở lại hàng đợi và tiếp tục từ step chưa hoàn tất. Những step đã được ghi nhận hoàn tất được bỏ qua và step output đã lưu được khôi phục.

Tuy nhiên, có một cửa sổ lỗi quan trọng: action có thể đã hoàn tất side effect bên ngoài, nhưng task engine chưa kịp lưu trạng thái step là completed. Khi đó action vẫn có thể chạy lại. Vì vậy, tài liệu Backstage khuyến nghị action dùng trong task recovery phải idempotent hoặc sử dụng checkpoint.

Ví dụ cấu hình bật recovery:

```yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout:
      seconds: 30
```

Task recovery là tính năng cần được cấu hình có chủ đích. Nếu workflow thao tác trên workspace file và cần khôi phục cả file sau restart, phải cài và cấu hình workspace provider riêng; chỉ bật task recovery không tự động lưu workspace filesystem.

### 3.2. Checkpoint lưu kết quả theo task

Context của custom action có phương thức checkpoint để thực hiện callback và lưu kết quả thành công. Nếu cùng checkpoint key đã hoàn tất trong lần chạy trước của task, Scaffolder bỏ qua callback và trả lại kết quả đã lưu.

Mẫu API hiện hành:

```ts
const result = await ctx.checkpoint?.({
  key: 'acme.project.create.v1',
  fn: async () => {
    return await projectClient.createProject({
      name: ctx.input.projectName,
    });
  },
});
```

Ý nghĩa:

- key là định danh checkpoint trong phạm vi task Scaffolder.
- fn chứa thao tác cần được ghi nhận kết quả.
- Khi checkpoint thành công, giá trị trả về của fn được lưu.
- Khi task recovery chạy lại và checkpoint đã có kết quả thành công, fn được bỏ qua và giá trị cũ được trả về.

Checkpoint không phải một database khóa duy nhất cho toàn tổ chức. Nó không tự deduplicate hai task khác nhau cùng tạo project. Vì vậy vẫn cần idempotency key bên ngoài nếu muốn chống trùng giữa nhiều lần chạy template độc lập.

### 3.3. Chọn checkpoint key ổn định và duy nhất trong task

Checkpoint key cần:

- Ổn định qua các lần recovery của cùng một task.
- Khác nhau giữa các thao tác độc lập trong cùng task.
- Có version khi cấu trúc kết quả hoặc ý nghĩa callback thay đổi.
- Không chứa secret hoặc token.
- Không tạo ngẫu nhiên ở mỗi lần thực thi.

Ví dụ, một template có hai bước tạo project staging và production bằng cùng một action. Hai invocation phải có key riêng:

```yaml
steps:
  - id: createStaging
    name: Tạo project staging
    action: acme:project:create
    input:
      operationKey: create-staging-project
      projectName: payments-staging

  - id: createProduction
    name: Tạo project production
    action: acme:project:create
    input:
      operationKey: create-production-project
      projectName: payments-production
```

Nếu cả hai invocation dùng cùng checkpoint key, lần gọi thứ hai có thể nhận kết quả của checkpoint đầu tiên trong cùng task. Hãy truyền một operation key ổn định theo từng step hoặc thiết kế action riêng cho các thao tác khác nhau.

Khi đổi kiểu dữ liệu checkpoint trả về, hãy đổi version của key, ví dụ acme.project.create.v1 thành acme.project.create.v2. Nếu giữ key cũ nhưng thay return shape, task recovery có thể trả dữ liệu checkpoint cũ không tương thích với code mới.

### 3.4. Checkpoint không thay thế idempotency của provider

Checkpoint chỉ giúp bỏ qua callback khi kết quả checkpoint đã được lưu. Vẫn có thể xảy ra tình huống:

1. Callback gọi provider và provider tạo tài nguyên thành công.
2. Process bị dừng trước khi checkpoint kịp lưu kết quả.
3. Task recovery gọi lại callback.
4. Provider nhận một request create mới.

Trong tình huống đó, checkpoint chưa có kết quả để trả lại. Cách bảo vệ cuối cùng phải nằm ở API provider, database hoặc logic reconciliation của custom action.

## 4. Thiết kế idempotency key theo nghiệp vụ

### 4.1. Không dùng task ID làm business idempotency key

Task ID nhận diện một lần chạy Scaffolder. Khi người dùng chọn Start Over, task mới có ID mới dù parameter có thể giống task trước. Vì vậy:

- Task ID phù hợp để truy vết execution.
- Checkpoint key phù hợp để deduplicate trong một task.
- Business idempotency key phù hợp để nhận diện cùng một yêu cầu tạo tài nguyên qua nhiều task.

Ví dụ, service payments-api thuộc Group payments trong môi trường staging có thể có business key dựa trên tổ hợp:

```text
tenant=acme
operation=service-provision
owner=group:default/payments
service=payments-api
environment=staging
version=v1
```

Từ các trường đã chuẩn hóa, backend tạo một key ổn định. Cùng service, owner, environment và operation sẽ cho cùng key dù người dùng chạy template lại ở task khác.

### 4.2. Chuẩn hóa input trước khi tạo key

Các giá trị cần được chuẩn hóa theo quy tắc nghiệp vụ trước khi hash:

- Chuyển tên service về quy tắc chữ thường đã thống nhất.
- Chuẩn hóa entity reference theo dạng đầy đủ, ví dụ group:default/payments.
- Chuẩn hóa environment theo enum.
- Sắp xếp key của object và phần tử array nếu thứ tự không mang ý nghĩa.
- Phân biệt rõ trường không có, null và chuỗi rỗng.
- Không đưa secret vào key hoặc request hash.

Ví dụ minh họa:

```ts
import { createHash } from 'node:crypto';

type ProvisionRequest = {
  tenant: string;
  owner: string;
  serviceName: string;
  environment: 'development' | 'staging' | 'production';
};

export function createProvisionKey(input: ProvisionRequest): string {
  const canonical = [
    input.tenant.trim().toLowerCase(),
    input.owner.trim().toLowerCase(),
    input.serviceName.trim().toLowerCase(),
    input.environment,
  ].join('|');

  return createHash('sha256')
    .update('service-provision:v1|' + canonical)
    .digest('hex');
}
```

Prefix service-provision:v1 phân biệt loại thao tác và version của key. Cùng tên tài nguyên nhưng khác tenant, owner hoặc environment phải được xem là yêu cầu khác nếu mô hình nghiệp vụ yêu cầu tách biệt.

### 4.3. Cùng key nhưng payload khác phải có quy tắc rõ

Idempotency key xác định một thao tác logic. Khi một key đã được dùng với payload khác, backend không nên âm thầm trả tài nguyên cũ như thể mọi thứ tương đương.

Nên lưu request hash cùng key:

- Cùng key, cùng request hash, trạng thái thành công: trả lại kết quả đã lưu.
- Cùng key, cùng request hash, đang xử lý: trả trạng thái in-progress hoặc chờ kết quả theo thiết kế.
- Cùng key, request hash khác: trả conflict để caller quyết định có phải thao tác update hay không.
- Key mới: bắt đầu thao tác.

Nếu người dùng muốn đổi cấu hình tài nguyên đã tạo, hãy định nghĩa operation update hoặc version/generation mới thay vì tái sử dụng key create với payload không tương thích.

### 4.4. Key phải được scope đúng

Một idempotency key toàn cục nhưng không có tenant/provider/project scope có thể làm hai tổ chức vô tình dùng chung kết quả. Phạm vi key nên bao gồm các định danh cần thiết:

| Thành phần | Lý do |
| --- | --- |
| Tenant hoặc organization | Tách biệt khách hàng/đơn vị |
| Provider/account/project | Cùng tên tài nguyên ở hai cloud account không phải một tài nguyên |
| Operation | Tách create, update, delete hoặc publish |
| Business resource identity | Nhận diện service/project cần xử lý |
| Schema/version | Kiểm soát thay đổi semantics |

Không dùng token, password, private key hoặc dữ liệu nhạy cảm để tạo key.

## 5. Bảo vệ thao tác tạo ở hệ thống đích

### 5.1. Ưu tiên idempotency key do provider hỗ trợ

Nếu API bên ngoài hỗ trợ header hoặc field idempotency key, hãy gửi key ổn định trong mọi lần retry. Provider sẽ nhận ra request lặp và trả lại kết quả của thao tác trước theo hợp đồng của API.

Ví dụ khái quát:

```ts
const result = await cloudClient.createProject(
  {
    displayName: input.projectName,
    region: input.region,
  },
  {
    idempotencyKey: businessKey,
  },
);
```

Tên option trong ví dụ là minh họa; phải dùng đúng header/field và thời gian lưu key do provider quy định. Một số API chỉ lưu key trong khoảng thời gian nhất định hoặc chỉ hỗ trợ cho một số endpoint.

### 5.2. Create-or-get theo định danh ổn định

Nếu provider không có idempotency key, action có thể dùng một resource ID xác định hoặc tên duy nhất theo nghiệp vụ:

1. Chuẩn hóa tên và scope tài nguyên.
2. Tìm tài nguyên theo ID hoặc tên đã xác định.
3. Nếu tồn tại, xác minh marker sở hữu và cấu hình.
4. Nếu phù hợp, trả lại tài nguyên đó.
5. Nếu chưa tồn tại, tạo tài nguyên bằng định danh ổn định.
6. Nếu create trả conflict do request đồng thời, đọc lại tài nguyên và xác minh.
7. Nếu tài nguyên thuộc một chủ thể khác hoặc cấu hình không tương thích, trả lỗi conflict.

Ví dụ:

```ts
async function createOrGetNamespace(input: {
  cluster: string;
  namespace: string;
  owner: string;
}) {
  const existing = await kubernetes.getNamespace(
    input.cluster,
    input.namespace,
  );

  if (existing) {
    const owner = existing.metadata?.labels?.['platform.example.com/owner'];

    if (owner !== input.owner) {
      throw new Error('Namespace đã tồn tại và thuộc owner khác');
    }

    return { namespace: existing.metadata?.name, created: false };
  }

  try {
    const created = await kubernetes.createNamespace({
      cluster: input.cluster,
      name: input.namespace,
      labels: {
        'platform.example.com/owner': input.owner,
      },
    });

    return { namespace: created.metadata?.name, created: true };
  } catch (error) {
    if (!isAlreadyExists(error)) {
      throw error;
    }

    const raced = await kubernetes.getNamespace(
      input.cluster,
      input.namespace,
    );

    if (!raced) {
      throw error;
    }

    const owner = raced.metadata?.labels?.['platform.example.com/owner'];

    if (owner !== input.owner) {
      throw new Error('Namespace vừa được tạo bởi owner khác');
    }

    return { namespace: raced.metadata?.name, created: false };
  }
}
```

Ví dụ này minh họa create-or-get. Việc đọc trước khi tạo một mình không loại bỏ race condition: hai request có thể cùng thấy “chưa tồn tại”. Vì vậy phải xử lý lỗi AlreadyExists/Conflict hoặc dùng unique constraint/lock ở nơi lưu trạng thái.

### 5.3. Không tự nhận tài nguyên chỉ vì tên trùng

Một tài nguyên có cùng tên có thể đã được một team khác tạo ra. Trước khi dùng lại, kiểm tra các marker đáng tin cậy như:

- Tenant/account/project scope.
- Owner entity reference.
- Annotation/label do platform quản lý.
- External resource ID đã lưu trong Catalog hoặc database.
- Request hash hoặc operation record.

Nếu tài nguyên có sẵn nhưng không chứng minh được nó thuộc thao tác hiện tại, hãy trả conflict và yêu cầu xử lý thủ công. Không ghi đè cấu hình hoặc xóa tài nguyên chỉ dựa trên việc tên trùng.

## 6. Kết hợp checkpoint với idempotency key bên ngoài

### 6.1. Ví dụ custom action tạo project

Ví dụ sau sử dụng checkpoint trong task và business idempotency key ở client/provider. projectClient.createOrGetByIdempotencyKey đại diện cho adapter mà nhóm platform triển khai để thực hiện dedup ở hệ thống đích hoặc trong database của mình.

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

type ProjectResult = {
  projectId: string;
  projectUrl: string;
  created: boolean;
};

export const createProjectAction = (deps: {
  projectClient: {
    createOrGetByIdempotencyKey(input: {
      idempotencyKey: string;
      projectName: string;
      owner: string;
      environment: string;
    }): Promise<ProjectResult>;
  };
}) =>
  createTemplateAction({
    id: 'acme:project:create',
    description: 'Tạo hoặc lấy project theo idempotency key',
    schema: {
      input: {
        operationKey: z => z.string().min(1),
        projectName: z => z.string().min(3).max(50),
        owner: z => z.string().min(1),
        environment: z =>
          z.enum(['development', 'staging', 'production']),
      },
      output: {
        projectId: z => z.string(),
        projectUrl: z => z.string().url(),
        created: z => z.boolean(),
      },
    },
    async handler(ctx) {
      const businessKey = createProvisionKey({
        tenant: 'acme',
        owner: ctx.input.owner,
        serviceName: ctx.input.projectName,
        environment: ctx.input.environment as
          | 'development'
          | 'staging'
          | 'production',
      });

      const createOrGet = () =>
        deps.projectClient.createOrGetByIdempotencyKey({
          idempotencyKey: businessKey,
          projectName: ctx.input.projectName,
          owner: ctx.input.owner,
          environment: ctx.input.environment,
        });

      const result = ctx.checkpoint
        ? await ctx.checkpoint({
            key: 'acme.project.create.v1.' + ctx.input.operationKey,
            fn: createOrGet,
          })
        : await createOrGet();

      ctx.output('projectId', result.projectId);
      ctx.output('projectUrl', result.projectUrl);
      ctx.output('created', result.created);

      ctx.logger.info(
        'Project provision operation completed',
        {
          operation: 'project.create',
          environment: ctx.input.environment,
          created: result.created,
        },
      );
    },
  });
```

Đoạn code giả định createProvisionKey và adapter projectClient đã được triển khai, đồng thời import schema helper z theo cách được cung cấp trong phiên bản createTemplateAction đang dùng. Trong code thực tế, kiểm tra thêm quyền, scope cloud account, request hash, timeout và xử lý lỗi từ provider.

operationKey phải khác nhau giữa các invocation độc lập trong cùng task, ví dụ create-staging-project và create-production-project. Business key được tạo từ danh tính tài nguyên nên vẫn ổn định qua task mới nếu người dùng chạy lại cùng yêu cầu logic.

### 6.2. Template truyền operation key ổn định

```yaml
steps:
  - id: createStaging
    name: Tạo project staging
    action: acme:project:create
    input:
      operationKey: create-staging-project
      projectName: payments-staging

  - id: createProduction
    name: Tạo project production
    action: acme:project:create
    input:
      operationKey: create-production-project
      projectName: payments-production
```

Không tạo operationKey ngẫu nhiên trong handler mỗi lần chạy. Nếu key thay đổi qua recovery, checkpoint sẽ không nhận ra thao tác cũ. Không dùng chung key giữa hai step khác nhau trong cùng task.

### 6.3. Xử lý trường hợp không có checkpoint

Trong một số phiên bản hoặc context kiểm thử, ctx.checkpoint có thể không khả dụng. Có thể kiểm tra tồn tại để chạy callback trực tiếp khi không có checkpoint. Tuy nhiên, nhánh fallback vẫn phải gọi API create-or-get có idempotency key; không được bỏ qua lớp dedup bên ngoài.

## 7. Chống request đồng thời và lưu trạng thái thao tác

### 7.1. Vì sao GET rồi CREATE vẫn chưa đủ?

Hai worker có thể cùng thực hiện:

1. Request A kiểm tra resource chưa tồn tại.
2. Request B kiểm tra resource chưa tồn tại.
3. A tạo resource thành công.
4. B cũng gửi lệnh tạo resource.

Đây là race condition. Cần cơ chế nguyên tử ở nơi có quyền quyết định duy nhất:

- Provider hỗ trợ idempotency key.
- Unique constraint trong database.
- Lock theo resource key.
- API create có điều kiện hoặc compare-and-set.
- Xử lý conflict rồi đọc lại resource.

### 7.2. Bảng lưu idempotency record

Nếu hệ thống đích không có cơ chế dedup phù hợp, có thể triển khai một bảng nghiệp vụ ở backend:

```sql
CREATE TABLE action_idempotency (
  scope             TEXT NOT NULL,
  idempotency_key   TEXT NOT NULL,
  request_hash      TEXT NOT NULL,
  state             TEXT NOT NULL,
  resource_id       TEXT,
  response_json     JSONB,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (scope, idempotency_key)
);
```

Một flow transaction có thể:

1. Thử insert record ở trạng thái IN_PROGRESS.
2. Nếu insert thành công, request hiện tại sở hữu thao tác.
3. Nếu unique conflict, đọc record hiện có.
4. So sánh request hash.
5. Nếu SUCCEEDED, trả response đã lưu.
6. Nếu IN_PROGRESS, chờ, trả trạng thái đang xử lý hoặc cho client poll.
7. Nếu FAILED_RETRYABLE, dùng lease/lock để một worker được retry.
8. Khi tạo tài nguyên thành công, lưu resource ID và response cùng trạng thái SUCCEEDED.

Không giữ database transaction mở trong thời gian gọi API cloud dài. Có thể dùng lease, fencing token hoặc trạng thái processing có timeout để tránh một worker chết giữ lock vô thời hạn.

### 7.3. Vòng đời của một idempotency record

```mermaid
stateDiagram-v2
    [*] --> IN_PROGRESS: Claim key mới
    IN_PROGRESS --> SUCCEEDED: Lưu resource ID và response
    IN_PROGRESS --> FAILED_RETRYABLE: Lỗi tạm thời
    IN_PROGRESS --> FAILED_FINAL: Input hoặc policy không hợp lệ
    FAILED_RETRYABLE --> IN_PROGRESS: Retry lấy lease
    SUCCEEDED --> SUCCEEDED: Request lặp, trả kết quả cũ
    FAILED_FINAL --> FAILED_FINAL: Request lặp, giữ lỗi
```

Quy tắc retry phải xác định rõ lỗi nào có thể thử lại. Lỗi validation, permission hoặc xung đột payload thường là lỗi cuối; lỗi rate limit hoặc kết nối có thể thử lại sau khi kiểm tra trạng thái thao tác.

### 7.4. Thời hạn lưu key

Không xóa idempotency record quá sớm. Thời gian lưu cần dài hơn khoảng retry, recovery, thao tác Start Over và cửa sổ gửi lặp từ client/webhook. Với tài nguyên dài hạn, có thể giữ business mapping lâu dài hoặc lưu trong Catalog/database nghiệp vụ.

Nếu provider chỉ giữ idempotency key trong thời gian ngắn, backend cần có record riêng để xử lý những lần retry xảy ra sau thời hạn đó.

## 8. Tạo mới, cập nhật và nhận tài nguyên có sẵn

### 8.1. Chọn semantics rõ ràng

Một action nên nói rõ nó thực hiện thao tác nào:

| Kiểu hành vi | Khi tài nguyên đã tồn tại | Phù hợp khi |
| --- | --- | --- |
| Create-only | Trả conflict | Tạo tài nguyên mới, không được nhận tài nguyên cũ |
| Create-or-get | Xác minh owner/scope rồi trả tài nguyên hiện có | Retry hoặc yêu cầu tạo lặp cùng tài nguyên |
| Upsert | Cập nhật trạng thái theo desired state | Đồng bộ cấu hình theo khai báo |
| Ensure-present | Tạo nếu thiếu, sửa phần drift được phép | Provisioning theo trạng thái mong muốn |
| Delete-if-owned | Chỉ xóa nếu có marker thuộc thao tác | Cleanup/compensation |

Không dùng từ idempotent để che một action có semantics không rõ. Nếu action create-or-get thì phải xác định thế nào là cùng tài nguyên; nếu upsert thì phải nói rõ trường nào được phép thay đổi.

### 8.2. Phân biệt create với update

Ví dụ, lần đầu tạo namespace payments-staging với 2 replica. Sau đó người dùng đổi cấu hình lên 4 replica:

- Nếu action mang nghĩa create-only, payload mới phải conflict hoặc dùng tên tài nguyên khác.
- Nếu action mang nghĩa ensure-state/upsert, action có thể cập nhật replicas theo desired state.
- Nếu update cần phê duyệt, phải dùng operation và permission riêng.

Không dùng cùng key create để âm thầm thay đổi cấu hình đã tạo. Cân nhắc version/generation của desired state để phân biệt yêu cầu mới với retry của yêu cầu cũ.

### 8.3. Kiểm tra ownership trước khi reuse

Một resource tồn tại với cùng tên không đủ để kết luận đó là kết quả của yêu cầu hiện tại. Hãy kiểm tra owner, tenant, project, cluster và marker do platform quản lý. Nếu không khớp, trả conflict thay vì tự nhận hoặc ghi đè tài nguyên.

## 9. Retry, timeout và xử lý lỗi

### 9.1. Timeout không có nghĩa thao tác thất bại

Khi request tới provider timeout:

- Không lập tức gửi create request mới với key khác.
- Truy vấn trạng thái theo idempotency key hoặc resource ID xác định.
- Nếu provider báo đã tạo, lấy resource và trả kết quả.
- Nếu provider xác nhận chưa tạo, retry với cùng key.
- Nếu không xác định được trạng thái, giữ operation ở trạng thái chờ reconciliation thay vì tạo tài nguyên thứ hai.

### 9.2. Retry có giới hạn

Với lỗi tạm thời như rate limit, lỗi mạng hoặc service unavailable:

- Dùng exponential backoff có jitter.
- Đặt số lần thử và tổng thời gian tối đa.
- Tôn trọng Retry-After nếu provider cung cấp.
- Dùng cùng idempotency key cho tất cả lần thử của cùng thao tác.
- Log số lần thử và mã lỗi, không log credential.

Không retry vô hạn hoặc retry mọi loại lỗi. Lỗi permission, validation và request hash conflict cần được xử lý khác lỗi mạng.

### 9.3. Reconciliation khi kết quả không rõ

Có thể xây dựng một bước reconciliation:

1. Đọc idempotency record.
2. Truy vấn provider theo external resource ID hoặc deterministic name.
3. So sánh owner marker và request hash.
4. Nếu resource đã sẵn sàng, cập nhật record thành SUCCEEDED.
5. Nếu resource chưa tồn tại, cho phép retry có kiểm soát.
6. Nếu resource tồn tại nhưng cấu hình/owner không khớp, chuyển trạng thái conflict để người vận hành xử lý.

Reconciliation giúp phục hồi những tình huống provider đã tạo resource nhưng backend chưa kịp ghi nhận kết quả.

## 10. Cleanup và compensation khi workflow thất bại

### 10.1. Workflow nhiều bước không phải transaction phân tán

Ví dụ, template đã tạo repository và namespace nhưng step publish pipeline thất bại. Scaffolder không thể tự rollback các hệ thống bên ngoài chỉ bằng cách đánh dấu task failed.

Có hai cách xử lý:

- Giữ tài nguyên đã tạo và trả thông tin để người dùng tiếp tục/retry.
- Chạy compensation để thu hồi những tài nguyên được tạo riêng cho thao tác thất bại.

Quyết định phụ thuộc nghiệp vụ. Không phải mọi tài nguyên đã tạo đều nên bị xóa tự động; repository có thể đã chứa commit, namespace có thể đã được team sử dụng.

### 10.2. Dùng failure() hoặc always() cho cleanup step

Scaffolder hỗ trợ status check functions trong if của step. Ví dụ cleanup chỉ chạy khi workflow trước đó thất bại:

```yaml
steps:
  - id: createNamespace
    name: Tạo namespace
    action: acme:kubernetes:ensureNamespace
    input:
      name: payments-staging

  - id: publishPipeline
    name: Tạo pipeline
    action: acme:pipeline:create
    input:
      service: payments-api

  - id: cleanupNamespace
    name: Thu hồi namespace nếu workflow thất bại
    if: ${{ failure() }}
    action: acme:kubernetes:deleteIfOwned
    input:
      name: payments-staging
      owner: group:default/payments
```

failure() cho phép step cleanup chạy sau khi một step trước đó thất bại. always() có thể dùng cho thao tác cần chạy bất kể trạng thái trước đó, ví dụ ghi audit hoặc giải phóng lock. Cleanup action cũng phải idempotent vì chính cleanup có thể bị chạy lại.

### 10.3. Chỉ cleanup tài nguyên do workflow sở hữu

Trước khi xóa, action cleanup phải xác minh:

- Resource marker chỉ ra nó được tạo bởi thao tác này hoặc service này.
- Tenant/project/cluster đúng scope.
- Resource chưa được chuyển giao hoặc sử dụng bởi workload khác.
- Policy cho phép xóa.
- Tài nguyên chưa được cleanup trước đó.

Nếu không xác minh được ownership, hãy giữ tài nguyên và trả lỗi cần xử lý thủ công. Một cleanup lặp lại nên trả thành công nếu tài nguyên đã được xóa hoặc không tồn tại trong scope mà action sở hữu.

### 10.4. Lưu kết quả từng side effect

Với workflow nhiều bước, mỗi action nên xuất resource ID và metadata cần thiết. Template có thể truyền các ID này sang compensation step. Tránh suy ra resource ID từ tên hiển thị nếu provider có thể chuẩn hóa hoặc thay đổi tên.

## 11. Logging, bảo mật và quan sát

### 11.1. Log theo thao tác, không log bí mật

Log hữu ích nên bao gồm:

- Operation name và version.
- Business key đã hash hoặc dạng rút gọn không nhạy cảm.
- Resource ID và provider scope nếu được phép.
- Outcome: created, reused, updated, conflict hoặc retry.
- Số lần thử và thời gian thực thi.
- Mã lỗi và correlation ID có thể truy vết.

Không log client secret, access token, refresh token, private key hoặc payload chứa dữ liệu nhạy cảm. Không đưa idempotency key thô vào log nếu nó có thể tiết lộ tenant/resource identity; có thể log hash rút gọn.

### 11.2. Xác thực input và quyền trước side effect

Trước khi gọi provider, custom action cần:

1. Validate input bằng Zod schema.
2. Chuẩn hóa resource identity.
3. Xác định tenant/project/cluster scope từ dữ liệu tin cậy.
4. Kiểm tra permission của người dùng hoặc policy backend theo thiết kế.
5. Kiểm tra credential và quyền của service account.
6. Tính idempotency key và request hash.
7. Thực hiện create-or-get hoặc upsert.
8. Xác minh kết quả và xuất output.

Không coi idempotency là cơ chế authorization. Một request lặp vẫn phải được kiểm tra người gọi có quyền đọc kết quả hoặc yêu cầu thao tác đó hay không.

### 11.3. Tách credential khỏi idempotency state

Không lưu secret trong idempotency record hoặc output. Nếu cần tham chiếu credential, lưu identifier của secret/credential profile và lấy giá trị từ secret manager ở thời điểm thực thi. Kết quả checkpoint cũng không nên chứa token hoặc private data không cần thiết.

## 12. Kiểm thử tính idempotent

### 12.1. Các tình huống cần kiểm tra

| Tình huống | Cách thử | Kết quả mong đợi |
| --- | --- | --- |
| Gọi action hai lần cùng input | Gửi lại cùng business key | Chỉ có một resource, cùng resource ID |
| Recovery sau callback thành công | Giả lập task restart sau side effect | Checkpoint hoặc provider trả kết quả cũ |
| Timeout sau khi provider tạo resource | Giả lập mất response | Reconcile tìm thấy resource, không tạo bản thứ hai |
| Start Over với cùng parameters | Chạy template mới | Business key bên ngoài deduplicate |
| Hai task chạy đồng thời | Gửi hai request cùng key | Một request tạo, request kia nhận kết quả hoặc trạng thái in-progress |
| Cùng key, payload khác | Thay owner hoặc environment | Trả conflict |
| Tài nguyên trùng tên, owner khác | Tạo trước resource của team khác | Không nhận hoặc ghi đè tài nguyên |
| Checkpoint key bị trùng giữa hai step | Gọi cùng action hai lần trong một task | Test phát hiện trả nhầm kết quả checkpoint |
| Cleanup được gọi hai lần | Chạy lại deleteIfOwned | Không xóa nhầm hoặc báo lỗi giả |
| Provider trả rate limit | Giả lập 429/Retry-After | Retry có giới hạn và giữ nguyên key |
| Provider lỗi cuối | Giả lập permission/validation error | Không retry vô ích |
| Output sau retry | So sánh output của hai lần gọi | Resource ID/URL ổn định và schema hợp lệ |

### 12.2. Kiểm thử unit và integration

Unit test nên mock provider client để kiểm tra:

- Cùng key chỉ gọi create một lần.
- Lần thứ hai trả kết quả đã lưu.
- Cùng key với request hash khác trả conflict.
- Checkpoint được gọi với key ổn định.
- Callback checkpoint trả output đúng schema.
- Error retryable và final được phân loại đúng.

Integration test cần một provider sandbox hoặc database test có unique constraint để xác nhận hành vi khi có nhiều request đồng thời. Mock đơn thuần không chứng minh được tính nguyên tử của cơ chế dedup ở hệ thống đích.

### 12.3. Đo lường trong vận hành

Theo dõi các chỉ số:

- Số request tạo mới.
- Số request được deduplicate/reused.
- Số conflict do payload khác.
- Số operation ở trạng thái IN_PROGRESS quá lâu.
- Số lần reconciliation thành công/thất bại.
- Số resource mồ côi sau workflow failure.
- Thời gian xử lý và tỷ lệ retry theo provider.

Tỷ lệ request được deduplicate tăng bất thường có thể chỉ ra client gửi lặp, worker recovery quá thường xuyên hoặc một template bị người dùng khởi chạy nhiều lần.

## 13. Bài thực hành: tạo namespace an toàn khi retry

### Bối cảnh

Nhóm platform cung cấp template tạo namespace cho service. Người dùng có thể chạy lại template khi task thất bại. Hai task độc lập cũng có thể cùng yêu cầu namespace payments-staging. Namespace phải thuộc đúng Group owner và không được tạo trùng.

### Các bước thực hiện

1. Xác định resource identity gồm cluster, namespace và owner entity reference.
2. Viết hàm chuẩn hóa input và tạo business idempotency key ổn định.
3. Xây dựng provider adapter createOrGetNamespace để đọc resource, xác minh owner marker và xử lý AlreadyExists.
4. Nếu có database quản lý operation, lưu idempotency key cùng request hash và trạng thái.
5. Tạo custom action acme:kubernetes:ensureNamespace với Zod input/output schema.
6. Dùng ctx.checkpoint với key riêng cho invocation tạo namespace trong task.
7. Gửi business key sang adapter/provider trong mọi lần retry.
8. Trả namespace, cluster, created và resourceUrl nếu có.
9. Thêm step tiếp theo tạo pipeline; nếu thất bại, chạy cleanup theo chính sách đã thống nhất.
10. Cleanup chỉ xóa namespace nếu owner marker khớp và namespace do workflow này quản lý.
11. Thử chạy template hai lần với cùng parameters ở hai task khác nhau.
12. Thử hai task đồng thời cùng tạo namespace.
13. Giả lập timeout sau khi Kubernetes API đã nhận create request.
14. Giả lập namespace đã tồn tại nhưng thuộc Group khác.
15. Xác nhận không có resource trùng, không xóa nhầm tài nguyên và output trả về ổn định.

### Tiêu chí hoàn thành

- Business idempotency key ổn định và có scope theo cluster/tenant/owner.
- Checkpoint key riêng cho mỗi invocation trong cùng task.
- Provider adapter có create-or-get và xử lý conflict/race condition.
- Cùng key và cùng payload trả cùng resource ID.
- Cùng key nhưng payload khác trả conflict.
- Start Over ở task mới vẫn được deduplicate ở lớp bên ngoài.
- Cleanup có thể chạy lại và chỉ xóa resource thuộc workflow.
- Output schema rõ ràng, không chứa credential.
- Unit test và integration test bao phủ retry, concurrency, timeout và resource có sẵn.

### Câu hỏi tự kiểm tra

1. Vì sao task recovery có thể khiến action đã tạo resource chạy lại?
2. ctx.checkpoint lưu kết quả trong phạm vi nào?
3. Vì sao checkpoint không deduplicate được Start Over ở task mới?
4. Business idempotency key cần chứa những scope nào?
5. Điều gì xảy ra nếu cùng key được gửi với payload khác?
6. Vì sao GET trước CREATE vẫn có race condition?
7. Khi nào nên dùng create-or-get và khi nào nên dùng upsert?
8. Vì sao timeout không đủ để kết luận provider chưa tạo tài nguyên?
9. Cleanup action cần xác minh ownership trước khi xóa như thế nào?
10. Vì sao test mock không đủ chứng minh dedup đồng thời?

## 14. Nguyên tắc thiết kế action chống tạo trùng

- Xem mọi thao tác gọi API bên ngoài là có khả năng được gửi lại.
- Phân biệt task ID, checkpoint key và business idempotency key.
- Giữ checkpoint key ổn định, riêng cho từng invocation trong task và version khi thay đổi output.
- Dùng idempotency key do provider hỗ trợ hoặc lưu dedup state bằng unique constraint/lock.
- Chuẩn hóa resource identity trước khi tính key.
- Cùng key nhưng payload khác phải được xử lý thành conflict hoặc operation update riêng.
- Xử lý timeout bằng reconciliation trước khi gửi create request mới.
- Không nhận hoặc xóa resource chỉ dựa vào tên trùng; xác minh owner và scope.
- Dùng retry có giới hạn, backoff và giữ nguyên key.
- Thiết kế cleanup/compensation idempotent và chỉ tác động tài nguyên thuộc workflow.
- Không đưa secret vào key, checkpoint output, database record hoặc log.
- Kiểm thử recovery, Start Over, concurrency, timeout và partial failure.

## Tài liệu tham khảo

- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/): createTemplateAction, context, ctx.output và checkpoint.
- [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/): task recovery, step recovery và workspace provider.
- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/): step conditions, failure() và always() cho cleanup.
- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/): task retry, Start Over, success, failure và cancellation.
- [Backstage — Scaffolder Node Changelog](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-node/CHANGELOG.md): lịch sử checkpoint và task recovery trong scaffolder-node.
