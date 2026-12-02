# Bổ sung custom action có kiểm thử và kiểm soát tác dụng phụ

## 1. Mục tiêu bài thực hành

Backstage Software Templates giúp lập trình viên tự phục vụ các tác vụ như tạo repository, đăng ký component, khởi tạo pipeline hoặc yêu cầu triển khai. Khi action có tác dụng phụ bên ngoài, ví dụ tạo một deployment request hay cấp tài nguyên, action phải kiểm tra đầu vào, giới hạn quyền, xử lý retry an toàn và để lại dấu vết kiểm toán.

Bài thực hành này hướng dẫn bổ sung một custom action cho Backstage Scaffolder để tạo yêu cầu triển khai. Người học thiết kế input/output contract, kiểm tra dữ liệu, tách phần gọi hệ thống ngoài qua client, hỗ trợ dry-run, idempotency và checkpoint, viết unit test với client giả lập, rồi đăng ký action trong Scaffolder backend.

Sau bài học, người học có thể:

- Phân biệt custom Scaffolder action với frontend plugin hoặc backend plugin route.
- Thiết kế schema input/output có kiểu dữ liệu, giới hạn và mô tả rõ ràng.
- Tách logic nghiệp vụ khỏi phần gọi API bên ngoài để kiểm thử được.
- Ngăn action tạo side effect ngoài ý muốn bằng dry-run, allowlist và approval gate.
- Thiết kế idempotency để retry không tạo nhiều yêu cầu giống nhau.
- Dùng checkpoint phù hợp với phiên bản Scaffolder đang triển khai.
- Quản lý credential phía backend, không đưa secret qua template input hoặc log.
- Kiểm thử success, validation, dry-run, duplicate, timeout và lỗi hệ thống ngoài.
- Đăng ký action qua backend module và xác minh action xuất hiện trong Scaffolder.

## 2. Bối cảnh: action tạo deployment request

Một đội Platform Engineering có Backstage portal dùng Software Catalog để quản lý component và Software Templates để tự phục vụ. Lập trình viên muốn tạo yêu cầu triển khai một phiên bản service tới development, staging hoặc production.

Action mới có ID:

```text
deployment:create-request
```

Action nhận component reference, version, environment, change ticket, idempotency key và cờ dry-run. Nó gọi Deployment Request API nội bộ thông qua một client được cấu hình ở backend. API nội bộ chịu trách nhiệm xác minh quyền, change ticket, chính sách môi trường và trạng thái yêu cầu.

| Thuộc tính | Quy ước của bài lab |
| --- | --- |
| Action ID | `deployment:create-request` |
| Input chính | componentRef, version, environment, changeTicket |
| Chế độ mặc định | dryRun = true |
| Môi trường | development, staging, production |
| Side effect | Tạo một deployment request trong hệ thống nội bộ |
| Chống lặp | idempotencyKey ổn định cho cùng một ý định |
| Credential | Backend service identity / credential provider |
| Audit | Task ID, component, version, environment, change ticket, kết quả |

Trong bài này, API nội bộ được thay bằng một interface và fake client khi chạy test. Không có deployment thật nào được thực hiện.

## 3. Chọn đúng điểm mở rộng của Backstage

Backstage có nhiều điểm mở rộng với vai trò khác nhau:

- **Frontend plugin:** bổ sung trang, card, tab hoặc trải nghiệm UI trong portal.
- **Backend plugin:** cung cấp API, service hoặc tích hợp phía server.
- **Scaffolder custom action:** bổ sung một bước có thể gọi từ Software Template để thực hiện một tác vụ cụ thể.
- **Software Template:** ghép các action thành một quy trình tự phục vụ có input, bước xử lý và output.

Bài này xây dựng custom action cho Scaffolder. Action chạy ở backend trong quá trình thực thi task; nó không phải một nút UI tùy ý gọi trực tiếp từ trình duyệt.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A[Developer chọn Software Template] --> B[Scaffolder nhận input]
    B --> C[Schema validation]
    C --> D[Permission và policy gate]
    D --> E[Custom action]
    E --> F{dryRun?}
    F -->|Có| G[Trả kế hoạch, không gọi API ghi]
    F -->|Không| H[Checkpoint và idempotency key]
    H --> I[Deployment Request API]
    I --> J[Audit và kết quả]
    G --> J
    J --> K[Task output và link tới request]
~~~

Schema validation là lớp kiểm tra dữ liệu đầu vào. Nó không thay thế authorization. Việc một người có thể nhìn thấy template hoặc nhập một component reference không chứng minh người đó được quyền triển khai component đó tới production.

## 4. Thiết kế contract trước khi viết code

Một action dễ bảo trì cần xác định trước input, output, side effect và lỗi có thể xảy ra.

### 4.1. Input contract

| Field | Kiểu | Quy tắc |
| --- | --- | --- |
| componentRef | string | Entity reference hợp lệ, giới hạn độ dài |
| version | string | Version hoặc release identifier theo quy ước của tổ chức |
| environment | enum | Chỉ development, staging, production |
| changeTicket | string | Mã change request theo định dạng được tổ chức chấp nhận |
| dryRun | boolean | Mặc định true, không tạo side effect khi bật |
| idempotencyKey | UUID | Ổn định trong các lần retry của cùng một ý định |

Không nhận các input tùy ý như URL endpoint, shell command, tên service account hoặc access token. Những giá trị này làm tăng nguy cơ SSRF, command injection hoặc privilege escalation.

### 4.2. Output contract

| Field | Ý nghĩa |
| --- | --- |
| requestId | ID yêu cầu triển khai được hệ thống nội bộ trả về |
| status | planned, created hoặc existing |
| requestUrl | Link tới yêu cầu nếu hệ thống cung cấp |
| dryRun | Cho biết action chỉ mô phỏng hay đã gửi yêu cầu thật |

Output nên chứa định danh và trạng thái đủ để người dùng tiếp tục công việc. Không trả access token, response body chứa dữ liệu nhạy cảm hoặc thông tin nội bộ không cần thiết.

### 4.3. Side-effect contract

Trước khi code, viết rõ:

1. Hành động nào được phép thay đổi hệ thống ngoài?
2. Điều kiện nào phải đúng trước khi thay đổi?
3. Ai chịu trách nhiệm xác minh quyền?
4. Cùng một input chạy lại có tạo bản ghi trùng không?
5. Điều gì xảy ra khi request timeout nhưng server đã ghi thành công?
6. Có thể hủy hoặc bù trừ tác động đã tạo không?
7. Những thông tin nào phải được ghi vào audit log?

Đối với action tạo deployment request, side effect chỉ là tạo request. Việc phê duyệt và triển khai thực tế thuộc các hệ thống và quy trình riêng.

## 5. Tạo custom action bằng TypeScript

Ví dụ dưới đây dùng API `createTemplateAction` từ `@backstage/plugin-scaffolder-node`. Cú pháp schema có thể khác giữa các thế hệ Backstage; hãy đối chiếu package version đang cài trong workspace trước khi áp dụng.

### 5.1. Định nghĩa interface cho hệ thống ngoài

Tách API client khỏi action để test không cần gọi hệ thống thật:

~~~typescript
export type DeploymentEnvironment =
  | 'development'
  | 'staging'
  | 'production';

export type CreateRequestResult = {
  id: string;
  status: 'created' | 'existing';
  url?: string;
};

export type CreateDeploymentRequestInput = {
  componentRef: string;
  version: string;
  environment: DeploymentEnvironment;
  changeTicket: string;
  idempotencyKey: string;
};

export interface DeploymentRequestClient {
  create(
    input: CreateDeploymentRequestInput,
  ): Promise<CreateRequestResult>;
}
~~~

Interface chỉ mô tả hợp đồng. Implementation thật có thể dùng HTTP client, service discovery hoặc SDK nội bộ. Credential được cấu hình ở backend và cấp theo nguyên tắc quyền tối thiểu.

### 5.2. Viết action factory

Tạo file `src/actions/createDeploymentRequest.ts`:

~~~typescript
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import {
  DeploymentRequestClient,
  DeploymentEnvironment,
} from './types';

type Options = {
  client: DeploymentRequestClient;
};

const allowedEnvironments: DeploymentEnvironment[] = [
  'development',
  'staging',
  'production',
];

export const createDeploymentRequestAction = ({ client }: Options) =>
  createTemplateAction({
    id: 'deployment:create-request',
    description:
      'Tạo deployment request sau khi kiểm tra input và chính sách môi trường.',
    schema: {
      input: {
        componentRef: z =>
          z.string().trim().min(1).max(255)
            .describe('Entity reference của component trong Software Catalog'),
        version: z =>
          z.string().trim().min(1).max(128)
            .regex(/^[A-Za-z0-9][A-Za-z0-9._+-]*$/)
            .describe('Version hoặc release identifier bất biến'),
        environment: z =>
          z.enum(['development', 'staging', 'production'])
            .describe('Môi trường đích'),
        changeTicket: z =>
          z.string().trim().regex(/^CHG-[0-9]{4,}$/)
            .describe('Mã change ticket đã được ghi nhận'),
        dryRun: z =>
          z.boolean().default(true)
            .describe('Chỉ mô phỏng, không tạo deployment request'),
        idempotencyKey: z =>
          z.string().uuid()
            .describe('UUID ổn định cho cùng một ý định yêu cầu'),
      },
      output: {
        requestId: z => z.string(),
        status: z => z.enum(['planned', 'created', 'existing']),
        requestUrl: z => z.string().url().optional(),
        dryRun: z => z.boolean(),
      },
    },
    async handler(ctx) {
      const input = ctx.input;

      // Guard nghiệp vụ: không dựa vào input để chứng minh quyền.
      if (!allowedEnvironments.includes(input.environment)) {
        throw new Error('Environment không được hỗ trợ.');
      }

      if (input.dryRun) {
        ctx.logger.info(
          'Dry-run deployment request',
          {
            componentRef: input.componentRef,
            version: input.version,
            environment: input.environment,
            changeTicket: input.changeTicket,
          },
        );
        ctx.output('requestId', 'DRY-RUN');
        ctx.output('status', 'planned');
        ctx.output('dryRun', true);
        return;
      }

      // Checkpoint giảm khả năng lặp side effect khi task được khôi phục.
      // API đích vẫn phải thực thi idempotency bằng idempotencyKey.
      const result = await ctx.checkpoint({
        key: `deployment-request-${input.idempotencyKey}`,
        fn: async () =>
          client.create({
            componentRef: input.componentRef,
            version: input.version,
            environment: input.environment,
            changeTicket: input.changeTicket,
            idempotencyKey: input.idempotencyKey,
          }),
      });

      ctx.output('requestId', result.id);
      ctx.output('status', result.status);
      ctx.output('dryRun', false);
      if (result.url) {
        ctx.output('requestUrl', result.url);
      }
    },
  });
~~~

Trong code trên, schema là lớp validation đầu tiên. `allowedEnvironments` là guard bổ sung để làm rõ ý định của action; danh sách này không phải authorization policy. API đích vẫn cần kiểm tra người yêu cầu, component ownership, change ticket và quyền triển khai môi trường.

Nếu phiên bản `@backstage/plugin-scaffolder-node` đang dùng chưa hỗ trợ `ctx.checkpoint`, không tự bỏ qua cơ chế chống lặp. Hãy dùng cơ chế idempotency bền vững ở API đích và triển khai resume/retry theo khả năng của phiên bản đó. Không copy ví dụ checkpoint vào phiên bản không có API tương ứng.

### 5.3. Vì sao dùng factory và dependency injection?

Action factory nhận `DeploymentRequestClient` từ bên ngoài thay vì tự khởi tạo HTTP client toàn cục. Cách này giúp:

- Unit test truyền fake client để xác minh request.
- Backend module cấu hình base URL và credential theo môi trường.
- Có thể thay implementation mà không đổi contract của action.
- Giới hạn nơi nắm credential và cấu hình kết nối.
- Tránh gọi mạng trong lúc import module hoặc khởi tạo test.

## 6. Kiểm soát tác dụng phụ

Custom action có thể tạo tài nguyên hoặc thay đổi trạng thái bên ngoài. Cần nhiều lớp kiểm soát thay vì chỉ dựa vào một câu lệnh confirm trong template.

### 6.1. Dry-run phải thật sự không ghi

Dry-run nên:

- Validate schema và quy tắc nghiệp vụ.
- Hiển thị component, version, environment và change ticket dự kiến.
- Kiểm tra quyền đọc hoặc precondition nếu API hỗ trợ chế độ read-only.
- Trả output có status `planned`.
- Không gọi endpoint tạo request, không tạo branch, không cấp credential, không gửi notification gây hiểu nhầm.

Trong ví dụ, nhánh dry-run trả về trước khi gọi `client.create`. Đây là điều kiện có thể kiểm thử bằng cách xác nhận fake client không được gọi.

### 6.2. Authorization không nằm trong input

Không thêm field `isAdmin`, `approved`, `owner` hoặc `allowProduction` rồi tin giá trị do người dùng nhập. Những field này có thể bị sửa trong template hoặc task input.

Phân chia trách nhiệm:

- Backstage permission policy kiểm soát ai được tạo task/template hoặc chạy action theo phạm vi phù hợp.
- API đích xác minh service identity hoặc delegated identity, quyền trên component và môi trường.
- Change management system xác minh ticket, approval và cửa sổ triển khai.
- Catalog ownership là metadata hỗ trợ policy; giá trị `spec.owner` tự nó không thay thế ACL.

Nếu API đích chỉ thấy backend service account, nó cần áp dụng policy cho service account và kiểm tra các bằng chứng phê duyệt đáng tin cậy được truyền qua một kênh đã xác thực. Không nhận user identity do template tự khai báo.

### 6.3. Allowlist và giới hạn phạm vi

- Environment là enum, không nhận URL hoặc tên cluster tùy ý.
- Component reference phải được tra cứu và xác minh tồn tại.
- Chỉ cho phép các loại component hoặc hệ thống nằm trong phạm vi action.
- Version phải theo format và quy tắc release của tổ chức.
- Change ticket phải được xác minh với hệ thống quản lý thay đổi.
- Timeout, kích thước payload và số lần retry phải có giới hạn.

### 6.4. Secret và credential

- Không đặt token trong Software Template YAML hoặc input form.
- Không ghi Authorization header, secret hoặc credential vào log.
- Lưu credential bằng backend configuration/secret provider phù hợp.
- Dùng service identity quyền tối thiểu, xoay vòng và audit.
- Tách credential giữa development, staging và production nếu cần.
- Không trả raw error body từ hệ thống ngoài nếu có thể chứa secret hoặc dữ liệu nội bộ.

### 6.5. Side effect phải có audit

Audit record tối thiểu nên có:

| Trường | Mục đích |
| --- | --- |
| taskId | Truy vết Scaffolder task |
| actionId | Xác định action được chạy |
| componentRef | Component mục tiêu |
| version | Bản phát hành được yêu cầu |
| environment | Môi trường đích |
| changeTicket | Liên kết phê duyệt |
| idempotencyKey | Đối chiếu retry/duplicate |
| requestId | ID ở hệ thống đích |
| result | planned, created, existing hoặc failed |
| timestamp | Thời điểm theo UTC |

Chỉ log metadata cần thiết. Tránh log nội dung request nhạy cảm hoặc toàn bộ output của API.

## 7. Idempotency, retry và checkpoint

Retry là điều bình thường trong hệ thống phân tán. Client có thể timeout sau khi server đã tạo request nhưng trước khi response tới Backstage. Nếu action chạy lại và tạo request mới, một ý định của người dùng sẽ sinh ra hai side effect.

### 7.1. Idempotency key

API đích nên nhận một idempotency key và lưu kết quả theo key đó:

~~~http
POST /deployment-requests
Idempotency-Key: 8d3e5c6a-0d55-4f6a-9e6a-3e4a1d5c7b90
Content-Type: application/json
~~~

Hợp đồng mong muốn:

1. Lần đầu key được nhận: tạo request và lưu kết quả gắn với key.
2. Cùng key và cùng payload: trả lại request đã tạo, không tạo bản ghi mới.
3. Cùng key nhưng payload khác: trả lỗi conflict.
4. Key có thời hạn lưu đủ dài cho retry và task recovery.
5. Idempotency store được cập nhật nguyên tử cùng với side effect hoặc có cơ chế reconciliation.

Không tạo UUID mới mỗi lần retry. Key phải đại diện cho một ý định nghiệp vụ cụ thể và được giữ ổn định trong suốt lần thực thi/recovery.

### 7.2. Checkpoint không phải bảo đảm exactly-once

Checkpoint của Scaffolder có thể giúp tránh chạy lại một đoạn handler đã hoàn tất khi task được khôi phục, tùy phiên bản và cách triển khai. Tuy nhiên vẫn có khoảng lỗi: hệ thống đích đã commit side effect nhưng backend dừng trước khi checkpoint được lưu. Vì vậy:

- Checkpoint giúp phối hợp task recovery.
- Idempotency key tại API đích bảo vệ side effect.
- Reconciliation giúp tìm request đã tạo khi kết quả response bị mất.

Không tuyên bố exactly-once chỉ vì đã dùng checkpoint.

### 7.3. Retry có giới hạn

Retry chỉ phù hợp với lỗi tạm thời như network reset, 429 hoặc 503 theo chính sách API. Không retry vô hạn với lỗi 400, 401, 403 hoặc conflict. Dùng exponential backoff có jitter, tôn trọng Retry-After và deadline của task.

## 8. Kiểm thử custom action

Test phải xác minh cả kết quả mong đợi và việc action **không** thực hiện side effect khi điều kiện không đạt.

### 8.1. Chuẩn bị fake client

Ví dụ dùng Jest và mock action context từ package test utilities tương thích với phiên bản Backstage trong workspace:

~~~typescript
import { createMockActionContext } from
  '@backstage/plugin-scaffolder-node-test-utils';
import { createDeploymentRequestAction } from './createDeploymentRequest';
import { DeploymentRequestClient } from './types';

const validInput = {
  componentRef: 'component:default/payments-api',
  version: '2.4.1',
  environment: 'staging' as const,
  changeTicket: 'CHG-10452',
  dryRun: false,
  idempotencyKey: '8d3e5c6a-0d55-4f6a-9e6a-3e4a1d5c7b90',
};

describe('deployment:create-request', () => {
  let client: jest.Mocked<DeploymentRequestClient>;

  beforeEach(() => {
    client = {
      create: jest.fn().mockResolvedValue({
        id: 'DEP-2048',
        status: 'created',
        url: 'https://deploy.example.test/requests/DEP-2048',
      }),
    };
  });

  it('creates a request and emits a safe output', async () => {
    const action = createDeploymentRequestAction({ client });
    const ctx = createMockActionContext({ input: validInput });

    await action.handler(ctx);

    expect(client.create).toHaveBeenCalledTimes(1);
    expect(client.create).toHaveBeenCalledWith({
      componentRef: validInput.componentRef,
      version: validInput.version,
      environment: 'staging',
      changeTicket: validInput.changeTicket,
      idempotencyKey: validInput.idempotencyKey,
    });
    expect(ctx.output).toHaveBeenCalledWith('requestId', 'DEP-2048');
    expect(ctx.output).toHaveBeenCalledWith('status', 'created');
    expect(ctx.output).toHaveBeenCalledWith('dryRun', false);
  });

  it('does not call the external client in dry-run mode', async () => {
    const action = createDeploymentRequestAction({ client });
    const ctx = createMockActionContext({
      input: { ...validInput, dryRun: true },
    });

    await action.handler(ctx);

    expect(client.create).not.toHaveBeenCalled();
    expect(ctx.output).toHaveBeenCalledWith('requestId', 'DRY-RUN');
    expect(ctx.output).toHaveBeenCalledWith('status', 'planned');
    expect(ctx.output).toHaveBeenCalledWith('dryRun', true);
  });

  it('does not expose a raw credential in output', async () => {
    const action = createDeploymentRequestAction({ client });
    const ctx = createMockActionContext({ input: validInput });

    await action.handler(ctx);

    const outputValues = (ctx.output as jest.Mock).mock.calls;
    expect(JSON.stringify(outputValues)).not.toContain('Bearer ');
  });
});
~~~

Tên helper và kiểu mock có thể thay đổi theo phiên bản package. Giữ các dependency Backstage ở cùng release line và xác minh API test utility trong dự án thực tế.

### 8.2. Bổ sung test cho các tình huống lỗi

| Trường hợp | Cách mô phỏng | Kết quả mong đợi |
| --- | --- | --- |
| Input thiếu componentRef | Bỏ field bắt buộc | Schema từ chối trước handler |
| Version sai format | Gửi ký tự không hợp lệ | Validation fail, client không được gọi |
| Environment không nằm trong enum | Gửi giá trị khác | Validation fail |
| Change ticket sai | Gửi mã không đúng pattern | Validation fail |
| Dry-run | dryRun = true | Không gọi API ghi |
| API trả 403 | Fake client reject Forbidden | Task fail có thông báo an toàn, không retry |
| API trả 429 | Fake client trả rate limit | Retry có giới hạn, tôn trọng Retry-After |
| API timeout sau commit | Fake client timeout, lần sau cùng key | API trả lại cùng request, không tạo duplicate |
| Cùng key khác payload | Reuse key với version khác | API trả conflict |
| API trả 500 | Fake client trả lỗi tạm thời | Retry có backoff hoặc fail theo policy |
| Output URL không hợp lệ | Fake response sai schema | Không đưa URL không an toàn vào output |

### 8.3. Test quyền ở tầng tích hợp

Unit test của action không đủ để chứng minh permission policy hoạt động. Cần integration test xác minh:

- Người không có quyền không thể khởi chạy template/action production.
- Service API từ chối component mà caller/service identity không được phép quản lý.
- Ticket chưa được phê duyệt không thể tạo production request.
- Template input không thể tự nâng quyền bằng field owner hoặc approved.
- Request bị từ chối không để lại side effect.
- Audit record lưu actor/identity đáng tin cậy theo cơ chế xác thực của hệ thống.

## 9. Đăng ký action vào Scaffolder backend

Với Backstage backend system mới, custom action thường được thêm qua backend module và extension point của Scaffolder. Ví dụ minh họa:

~~~typescript
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import {
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node/alpha';
import { createDeploymentRequestAction } from './actions/createDeploymentRequest';
import { createDeploymentRequestClient } from './services/deploymentRequestClient';

export const scaffolderDeploymentModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'deployment-request',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
        config: coreServices.rootConfig,
      },
      async init({ scaffolder, config }) {
        const client = createDeploymentRequestClient({
          baseUrl: config.getString('deploymentApi.baseUrl'),
          // Credential được lấy từ backend credential provider/secret store.
          // Không đọc token từ template input.
        });

        scaffolder.addActions(
          createDeploymentRequestAction({ client }),
        );
      },
    });
  },
});
~~~

Đăng ký module trong backend entry point:

~~~typescript
backend.add(import('./modules/scaffolder/deployment'));
~~~

Đường dẫn import và extension point có thể khác giữa phiên bản Backstage. Nếu dự án dùng backend system cũ, cách đăng ký action có thể nằm trong cấu hình router của Scaffolder backend. Không trộn hai mô hình đăng ký trong cùng một module.

Sau khi đăng ký, khởi động backend và kiểm tra log khởi tạo. Nếu action ID trùng với action khác hoặc module không được nạp, template sẽ không resolve được action.

## 10. Gọi action từ Software Template

Ví dụ một phần template:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: request-deployment
  title: Yêu cầu triển khai service
  description: Tạo deployment request qua Platform API
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Release details
      required:
        - componentRef
        - version
        - environment
        - changeTicket
        - idempotencyKey
      properties:
        componentRef:
          title: Component
          type: string
        version:
          title: Version
          type: string
        environment:
          title: Environment
          type: string
          enum:
            - development
            - staging
            - production
        changeTicket:
          title: Change ticket
          type: string
        idempotencyKey:
          title: Idempotency key
          type: string
          format: uuid
          description: UUID mới cho yêu cầu mới; giữ nguyên khi retry cùng một yêu cầu
        dryRun:
          title: Dry run
          type: boolean
          default: true
  steps:
    - id: create-request
      name: Create deployment request
      action: deployment:create-request
      input:
        componentRef: ${{ parameters.componentRef }}
        version: ${{ parameters.version }}
        environment: ${{ parameters.environment }}
        changeTicket: ${{ parameters.changeTicket }}
        dryRun: ${{ parameters.dryRun }}
        idempotencyKey: ${{ parameters.idempotencyKey }}
  output:
    text:
      - title: Deployment request
        content: 'Request: ${{ steps["create-request"].output.requestId }}'
~~~

Template trên yêu cầu một UUID cho mỗi ý định triển khai mới. Người khởi chạy tạo key một lần; nếu task cần retry hoặc recovery thì giữ nguyên key và payload. Không tạo key mới chỉ vì request trước timeout, nếu không API đích không thể nhận diện đây là cùng một ý định.

Đối với production, nên tách quy trình có approval gate hoặc policy enforcement rõ ràng. Ẩn lựa chọn production khỏi form không phải là một cơ chế bảo mật.

## 11. Xử lý lỗi và quan sát vận hành

Action nên phân loại lỗi để người dùng biết cần sửa input, xin quyền hay thử lại sau:

| Lỗi | Xử lý |
| --- | --- |
| Validation error | Trả thông báo field cụ thể, không gọi API |
| 401/403 | Dừng, báo quyền hoặc credential; không retry mù |
| 404 component | Xác minh entity reference và Catalog |
| 409 idempotency conflict | Dừng và yêu cầu điều tra key/payload |
| 429 rate limit | Retry có giới hạn theo Retry-After |
| 5xx/network timeout | Retry có backoff nếu thao tác idempotent |
| Approval pending | Trả trạng thái chờ; không giả vờ request đã triển khai |
| Output parsing error | Không công bố link hoặc ID chưa được xác minh |

Log có cấu trúc nên bao gồm task ID, action ID, component reference, environment, idempotency key (hoặc fingerprint được phép), request ID và duration. Tránh ghi secret, token, nội dung request nhạy cảm hoặc dữ liệu người dùng không cần thiết.

Metric vận hành có thể theo dõi:

- Số lần action chạy theo kết quả.
- Tỷ lệ dry-run so với request thật.
- Tỷ lệ validation/authorization failure.
- Tỷ lệ retry, timeout, 429 và 5xx.
- Thời gian gọi API nội bộ.
- Số lần duplicate được API nhận diện.
- Số request chờ approval và thời gian chờ.

## 12. Quy trình thực hành trong môi trường local

### Bước 1 — Kiểm tra phiên bản và cấu trúc dự án

Trong workspace Backstage đã được cấp:

1. Xác nhận phiên bản Backstage và các package Scaffolder.
2. Xác định backend system mới hay cũ.
3. Kiểm tra cách dự án đang đăng ký action/module.
4. Kiểm tra test runner và package test utilities tương thích.
5. Tạo branch hoặc workspace thử nghiệm theo quy trình nhóm.

Không nâng cấp toàn bộ Backstage chỉ để làm theo ví dụ. Điều chỉnh code theo API của phiên bản đang dùng.

### Bước 2 — Xây dựng contract và client interface

1. Chốt input/output schema.
2. Chốt environment allowlist và format change ticket.
3. Định nghĩa `DeploymentRequestClient`.
4. Định nghĩa hành vi idempotency và lỗi conflict ở API đích.
5. Chốt metadata audit và output được phép trả về.

### Bước 3 — Viết action

1. Dùng `createTemplateAction` với ID duy nhất.
2. Validate input bằng schema.
3. Thực hiện guard nghiệp vụ.
4. Trả sớm khi dry-run.
5. Với side effect thật, dùng checkpoint nếu phiên bản hỗ trợ và gửi idempotency key tới API.
6. Ghi log metadata tối thiểu.
7. Chỉ output request ID, status và link đã xác minh.

### Bước 4 — Viết test

1. Test schema hợp lệ/không hợp lệ.
2. Test dry-run không gọi client.
3. Test thành công tạo request.
4. Test 403/404/409/429/5xx/timeout.
5. Test retry cùng idempotency key không tạo duplicate.
6. Test output không chứa secret.
7. Test permission policy ở integration layer.

### Bước 5 — Đăng ký và thử trong Scaffolder

1. Đăng ký action trong backend module.
2. Khởi động backend trong local development.
3. Tạo template lab gọi action.
4. Chạy task với dry-run trước.
5. Kiểm tra log, output và không có request nào được tạo ở API đích.
6. Dùng fake API hoặc sandbox API để thử chế độ tạo request.

### Bước 6 — Kiểm tra recovery và dọn lab

1. Giả lập backend restart trong lúc task chạy.
2. Chạy lại với cùng idempotency key.
3. Xác minh API chỉ có một request.
4. Xác minh checkpoint/task recovery theo phiên bản đang dùng.
5. Thu hồi credential sandbox nếu được cấp riêng.
6. Xóa template test và dữ liệu lab theo quy trình.

## 13. Bài tập tình huống

### Tình huống A — Timeout sau khi API đã tạo request

API nội bộ đã tạo request DEP-2048 nhưng response bị mất do network timeout. Scaffolder task retry.

**Câu hỏi:** Làm sao tránh tạo DEP-2049 cho cùng một ý định? Hệ thống cần lưu và kiểm tra thông tin gì?

**Gợi ý:** Gửi lại cùng idempotency key; API trả lại DEP-2048 nếu payload giống nhau. Cùng key nhưng payload khác phải conflict. Checkpoint giúp task recovery nhưng không thay idempotency ở API.

### Tình huống B — Người dùng sửa input thành production

Template ban đầu cho staging. Người dùng sửa request thành production và tự thêm field `approved: true`.

**Câu hỏi:** Những lớp nào phải từ chối hoặc yêu cầu phê duyệt? Vì sao không thể tin field approved?

**Gợi ý:** Permission policy, API authorization và change management phải kiểm tra quyền/approval đáng tin cậy. Input do người dùng kiểm soát không phải bằng chứng phê duyệt.

### Tình huống C — Dry-run nhưng vẫn có side effect

Action ghi audit record và gửi notification dù dryRun bật.

**Câu hỏi:** Những tác dụng nào được chấp nhận trong dry-run? Làm sao test để bảo đảm không gọi API ghi?

**Gợi ý:** Có thể ghi log chẩn đoán nội bộ theo policy, nhưng không tạo deployment request hoặc notification được hiểu là request thật. Fake client phải được xác nhận không có lời gọi create.

### Tình huống D — Hai task cùng dùng một idempotency key

Hai task có payload giống nhau chạy đồng thời với cùng key.

**Câu hỏi:** API phải xử lý race condition như thế nào? Nếu payload khác nhau thì sao?

**Gợi ý:** API cần unique constraint hoặc thao tác nguyên tử theo key. Payload giống nhau trả cùng kết quả; payload khác nhau trả conflict. Không chỉ dùng cache trong memory của một backend process.

## 14. Tiêu chí hoàn thành

Bài thực hành đạt khi người học chứng minh được:

- Action có ID, mô tả, schema input/output và contract rõ ràng.
- Validation từ chối dữ liệu sai trước khi gọi hệ thống ngoài.
- Dry-run không tạo side effect.
- Credential không nằm trong template input, output hoặc log.
- Quyền được kiểm tra tại permission layer và API đích.
- Retry không tạo duplicate nhờ idempotency key bền vững.
- Checkpoint được dùng đúng khả năng của phiên bản Backstage và không bị nhầm với exactly-once.
- Unit test bao phủ success, dry-run và lỗi; integration test bao phủ permission.
- Action được đăng ký đúng backend module và template gọi được action.
- Output có request ID/status hữu ích, không tiết lộ dữ liệu nhạy cảm.

## 15. Checklist trước khi đưa custom action vào sử dụng

### Contract và code

- [ ] Action ID duy nhất, có namespace và mô tả rõ.
- [ ] Input/output schema có kiểu, giới hạn và mô tả.
- [ ] Component reference và environment được kiểm tra.
- [ ] Logic nghiệp vụ tách khỏi HTTP client.
- [ ] Không thực thi shell hoặc URL tùy ý từ input.

### Side effect và bảo mật

- [ ] Dry-run mặc định bật và không gọi API ghi.
- [ ] Authorization không dựa trên field do người dùng tự khai báo.
- [ ] API đích kiểm tra quyền, ownership và approval.
- [ ] Credential nằm ở backend secret provider và quyền tối thiểu.
- [ ] Có idempotency key, conflict handling và retry có giới hạn.
- [ ] Checkpoint chỉ dùng khi phiên bản hỗ trợ; không giả định exactly-once.
- [ ] Audit log có task ID, action ID, component, environment và request ID.

### Kiểm thử và vận hành

- [ ] Unit test success, dry-run, validation và error cases.
- [ ] Test retry/timeout và duplicate.
- [ ] Integration test permission/approval.
- [ ] Metric theo dõi duration, error, retry và duplicate.
- [ ] Backend module đăng ký action thành công.
- [ ] Template lab gọi action và output đúng.
- [ ] Có runbook dừng, retry, reconcile và xử lý request đã tạo.

Custom action tốt không chỉ hoàn thành một bước tự động hóa. Nó phải có contract rõ, kiểm soát được ai được làm gì, xử lý retry an toàn và chứng minh được side effect nào đã xảy ra. Khi những điều kiện này được thiết kế ngay từ đầu, Software Templates có thể mở rộng tự phục vụ mà vẫn giữ được khả năng kiểm soát và kiểm toán của Platform Engineering.
