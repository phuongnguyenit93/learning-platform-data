# Gọi API ngoài với timeout, xử lý lỗi và quyền tối thiểu

## 1. Vì sao Custom Action cần gọi API ngoài?

Software Templates của Backstage thường điều phối nhiều công việc để tạo một service hoàn chỉnh: sinh source code, publish repository, đăng ký Catalog, tạo project trên cloud, cấp namespace, tạo dashboard hoặc gửi yêu cầu tới hệ thống nội bộ. Các built-in actions đáp ứng nhiều tình huống phổ biến, nhưng một tổ chức thường có API platform riêng để quản lý môi trường, quota, service registry, deployment request hoặc quy trình phê duyệt.

Khi không có action phù hợp, có thể viết **custom Scaffolder action** bằng `createTemplateAction` và gọi API ngoài từ backend. Action chạy trong môi trường server của Backstage, có thể sử dụng credential backend và truy cập network nội bộ. Vì vậy, một action cần được thiết kế như một integration backend có kiểm soát: xác định endpoint cố định, timeout, cancellation, xử lý HTTP/network errors, validate response, giới hạn retry và cấp credential tối thiểu.

Trong module **DEVOPS_BACKSTAGE**, custom actions mở rộng Software Templates để tích hợp với hệ thống DevOps của tổ chức. Ví dụ, template tạo service có thể gọi Platform API để yêu cầu môi trường staging, sau đó publish repository và đăng ký Component vào Software Catalog. Action phải trả kết quả có cấu trúc để các step sau dùng được, đồng thời không để token hoặc dữ liệu nhạy cảm xuất hiện trong task logs, output hay repository.

## 2. Vòng đời của một custom action

Một custom action được tạo bằng `createTemplateAction`, khai báo ID, mô tả, schema input/output và handler. Scaffolder backend gọi handler khi step tương ứng được thực thi.

| Thành phần | Trách nhiệm |
| --- | --- |
| `id` | Định danh action duy nhất, nên có namespace như `acme:platform:provisionEnvironment` |
| `description` | Giải thích công việc của action; hiển thị trong `/create/actions` |
| `schema.input` | Validate dữ liệu action nhận từ template |
| `schema.output` | Khai báo dữ liệu action trả qua `ctx.output` |
| `handler(ctx)` | Thực thi nghiệp vụ, gọi API ngoài và xử lý kết quả |
| `ctx.logger` | Ghi log vận hành không chứa secret hoặc payload nhạy cảm |
| `ctx.signal` | `AbortSignal` để dừng công việc khi task bị hủy hoặc timeout do action đặt ra |
| `ctx.task.id`, `ctx.step` | Thông tin task/step, hữu ích cho correlation và idempotency key |
| `ctx.checkpoint` | Hỗ trợ action idempotent khi Scaffolder task recovery được sử dụng |

Ví dụ cấu trúc tối thiểu:

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

export const createProvisionAction = () =>
  createTemplateAction({
    id: 'acme:platform:provisionEnvironment',
    description: 'Yêu cầu Platform API tạo môi trường',
    schema: {
      input: {
        serviceName: z => z.string().regex(/^[a-z0-9]+(-[a-z0-9]+)*$/),
        environment: z => z.enum(['development', 'staging']),
      },
      output: {
        requestId: z => z.string(),
      },
    },
    async handler(ctx) {
      // Gọi API, validate response và ghi output tại đây.
    },
  });
```

Schema dùng Zod factory theo API `createTemplateAction` hiện hành. `ctx.input` đã được kiểm tra theo schema trước khi handler chạy. Output chỉ nên chứa giá trị cần thiết cho các step sau, ví dụ request ID hoặc URL trạng thái không nhạy cảm.

## 3. Chọn endpoint cố định và tránh SSRF

Custom action chạy ở backend, vì vậy URL do template/user nhập có thể khiến server gọi tới host nội bộ, cloud metadata endpoint hoặc dịch vụ mà người dùng không thể truy cập trực tiếp. Đây là rủi ro **Server-Side Request Forgery (SSRF)**.

Ví dụ không an toàn:

```yaml
steps:
  - id: callApi
    action: acme:http:request
    input:
      url: ${{ parameters.url }}
```

Nếu action gửi request tới URL bất kỳ mà không kiểm tra, người dùng có thể thử truy cập `localhost`, private network, metadata endpoint hoặc dịch vụ quản trị nội bộ.

Thiết kế an toàn hơn:

- Đặt `baseUrl` trong backend configuration do administrator quản lý.
- Template chỉ truyền các dữ liệu nghiệp vụ như `serviceName`, `environment`, `owner`; không truyền URL tùy ý.
- Ghép path cố định trong action bằng `new URL('/api/v1/environments', baseUrl)`.
- Chỉ cho phép HTTPS trong production.
- Dùng `redirect: 'error'` nếu API không cần redirect; nếu cần redirect, validate từng đích đến theo allowlist.
- Áp dụng network egress policy để backend chỉ truy cập các host cần thiết.
- Nếu thật sự phải nhận URL động, parse URL, kiểm tra scheme/hostname/port/path, resolve DNS và chặn loopback, link-local, private IP cùng các endpoint metadata; cần tính đến DNS rebinding và redirect chain.

Không coi validation ở frontend là ranh giới bảo mật. Backend action phải tự kiểm tra mọi input có ảnh hưởng tới host, path, project, resource hoặc quyền thao tác.

## 4. Cấu hình API endpoint và credential ở backend

Đối với API thuộc trách nhiệm của Platform Team, nên dùng service credential riêng cho Backstage backend. Ví dụ cấu hình root:

```yaml
platformApi:
  baseUrl: https://platform-api.internal.example
  token: ${PLATFORM_API_TOKEN}
```

`PLATFORM_API_TOKEN` được inject qua secret manager hoặc biến môi trường của runtime. Không commit token thật vào repository và không đưa nó vào frontend configuration.

Trong backend module, có thể inject `coreServices.rootConfig` để đọc cấu hình và truyền dependency vào action factory:

```ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from '@backstage/plugin-scaffolder-node/alpha';

export const platformScaffolderModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'acme-platform-actions',
  register(env) {
    env.registerInit({
      deps: {
        config: coreServices.rootConfig,
        scaffolder: scaffolderActionsExtensionPoint,
      },
      async init({ config, scaffolder }) {
        const baseUrl = config.getString('platformApi.baseUrl');
        const token = config.getString('platformApi.token');

        scaffolder.addActions(
          createProvisionEnvironmentAction({ baseUrl, token }),
        );
      },
    });
  },
});
```

Sau đó đăng ký module trong backend entrypoint:

```ts
backend.add(platformScaffolderModule);
```

Đây là ví dụ new backend system. Dự án legacy backend đăng ký custom actions theo cấu trúc khác. Hãy dùng module API tương ứng với phiên bản Backstage đang được pin.

### Khi nào nên dùng user credential?

Nếu thao tác phải tuân theo quyền riêng của người đang chạy template ở hệ thống đích, hãy xem xét delegated user token. Nếu action tạo tài nguyên thuộc trách nhiệm của portal hoặc chạy nền theo quyền Platform Team, dùng service identity riêng. Không dùng token quản trị chung cho mọi user chỉ để đơn giản hóa tích hợp.

| Mô hình | Danh tính ở API đích | Trường hợp phù hợp |
| --- | --- | --- |
| Backend service credential | Backstage workload/service account | Tác vụ nền do Platform Team sở hữu |
| Delegated user token | Người đang chạy template | API đích cần enforce quyền riêng của từng user |
| User-provided secret | Danh tính gắn với token người dùng nhập | Hệ thống chưa có auth integration nhưng cần credential cho một lần chạy |

## 5. Đặt timeout và hỗ trợ task cancellation

Request API không được phép chờ vô hạn. Nếu upstream treo hoặc network bị gián đoạn, task có thể giữ worker, workspace và tài nguyên trong thời gian dài. Mỗi action cần timeout rõ ràng theo loại công việc.

Backstage cung cấp `ctx.signal` (`AbortSignal`) trong Action Context. Custom action nên truyền signal này vào `fetch` hoặc HTTP client để task cancellation dừng request đang chạy. Có thể kết hợp task signal với timeout của action.

Ví dụ helper dùng `AbortController`:

```ts
function createRequestSignal(taskSignal: AbortSignal | undefined, timeoutMs: number) {
  const controller = new AbortController();
  let timedOut = false;

  const timeout = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  const abortFromTask = () => controller.abort(taskSignal?.reason);

  if (taskSignal?.aborted) {
    abortFromTask();
  } else {
    taskSignal?.addEventListener('abort', abortFromTask, { once: true });
  }

  return {
    signal: controller.signal,
    timedOut: () => timedOut,
    dispose: () => {
      clearTimeout(timeout);
      taskSignal?.removeEventListener('abort', abortFromTask);
    },
  };
}
```

Sử dụng trong handler:

```ts
const request = createRequestSignal(ctx.signal, 8_000);

try {
  const response = await fetch(endpoint, {
    method: 'GET',
    headers: { authorization: `Bearer ${token}` },
    signal: request.signal,
    redirect: 'error',
  });
  // Đọc và validate response trước khi kết thúc timeout window.
} catch (error) {
  if (ctx.signal?.aborted) {
    throw new Error('Task đã bị hủy trong khi chờ Platform API');
  }
  if (request.timedOut()) {
    throw new Error('Platform API không phản hồi trong 8 giây');
  }
  throw new Error('Không thể kết nối Platform API');
} finally {
  request.dispose();
}
```

Giữ timeout hoạt động cho tới khi đọc xong response body, không chỉ tới lúc nhận response headers. Nếu action dùng `response.json()`, hãy thực hiện parse trong `try` trước khi gọi `dispose()`.

Timeout nên phản ánh SLA của API. Một lookup đơn giản có thể dùng vài giây; thao tác provision bất đồng bộ nên có timeout ngắn cho request tạo job, sau đó trả request ID để một action khác hoặc quy trình polling theo dõi trạng thái. Không giữ một HTTP request mở trong nhiều phút để chờ một deployment dài.

## 6. Giới hạn kích thước và kiểm tra response

Không tin response chỉ vì HTTP status là `200`. API có thể trả sai content type, JSON không đúng schema, body quá lớn hoặc URL output không an toàn.

Các bước kiểm tra nên có:

1. Kiểm tra `response.ok` và status code.
2. Kiểm tra `Content-Type` nếu mong đợi JSON.
3. Kiểm tra `Content-Length` nếu có và đặt giới hạn body.
4. Parse JSON trong `try/catch`.
5. Validate payload bằng Zod schema riêng cho response.
6. Chỉ trả output fields cần thiết.
7. Không đưa nguyên response body hoặc error body vào log/task output.

Ví dụ:

```ts
import { z } from 'zod';

const provisionResponseSchema = z.object({
  requestId: z.string().min(1),
  statusUrl: z.string().url(),
});

const contentType = response.headers.get('content-type') ?? '';
if (!contentType.toLowerCase().includes('application/json')) {
  throw new Error('Platform API trả về content type không hợp lệ');
}

const contentLength = Number(response.headers.get('content-length') ?? 0);
if (contentLength > 64 * 1024) {
  throw new Error('Platform API response vượt quá giới hạn kích thước');
}

const payload: unknown = await response.json();
const parsed = provisionResponseSchema.safeParse(payload);
if (!parsed.success) {
  throw new Error('Platform API response không đúng schema');
}
```

Kiểm tra `Content-Length` không đủ nếu upstream không gửi header hoặc gửi giá trị sai. Với API có thể trả dữ liệu lớn hoặc không tin cậy, cần đọc stream theo từng chunk và dừng khi vượt giới hạn byte; không tải toàn bộ body vào memory rồi mới kiểm tra.

Nếu response chứa URL, chỉ trả URL thuộc host được phê duyệt. Không để API response tùy ý biến thành link trong portal mà không kiểm tra scheme và hostname.

## 7. Xử lý HTTP status và phân loại lỗi

Không nên gom mọi lỗi thành một thông báo “request failed”. Phân loại status giúp người vận hành xác định cần sửa input, credential, quota hay upstream service.

| Status/loại lỗi | Ý nghĩa thường gặp | Cách xử lý |
| --- | --- | --- |
| `400 Bad Request` | Input sai hoặc thiếu field | Kiểm tra action schema và request payload; không retry |
| `401 Unauthorized` | Token thiếu, sai hoặc hết hạn | Kiểm tra secret source/rotation; không retry bằng cùng token |
| `403 Forbidden` | Token hợp lệ nhưng thiếu quyền | Kiểm tra scope/role ở API đích; không tăng quyền vô điều kiện |
| `404 Not Found` | Endpoint hoặc resource không tồn tại | Kiểm tra base URL, API version và resource ID |
| `409 Conflict` | Resource đã tồn tại hoặc state không tương thích | Tra cứu trạng thái hiện tại hoặc dùng idempotency flow |
| `422 Unprocessable Entity` | Dữ liệu hợp lệ về cú pháp nhưng không đáp ứng nghiệp vụ | Trả lỗi đã làm sạch để người dùng sửa input |
| `429 Too Many Requests` | Rate limit/quota | Tôn trọng `Retry-After`, retry có giới hạn nếu thao tác an toàn |
| `500` | Lỗi nội bộ upstream | Có thể retry có giới hạn với thao tác idempotent |
| `502`, `503`, `504` | Gateway/service unavailable/timeout | Retry có backoff nếu phù hợp, hoặc báo thử lại sau |
| Network error | DNS, TLS, socket hoặc kết nối bị ngắt | Kiểm tra network/CA/proxy; retry có giới hạn khi an toàn |
| Timeout | Request vượt deadline action | Dừng request, log correlation ID và báo timeout rõ ràng |
| Task cancellation | Người dùng hoặc Scaffolder hủy task | Dừng request và không tiếp tục retry |

Không trả nguyên response body có thể chứa stack trace, SQL, URL nội bộ hoặc dữ liệu nhạy cảm. Có thể ánh xạ status thành thông báo ngắn cho người dùng và ghi thêm thông tin đã lọc trong backend log.

## 8. Retry, backoff và idempotency

Retry giúp xử lý lỗi tạm thời, nhưng có thể tạo side effect lặp. Nếu API đã tạo resource nhưng response bị mất, gửi lại POST có thể tạo thêm resource thứ hai.

### Khi nào nên retry?

- Retry `GET` hoặc thao tác idempotent khi gặp lỗi network tạm thời, `429`, `502`, `503`, `504` theo chính sách API.
- Tôn trọng `Retry-After` khi upstream trả header này; giới hạn thời gian chờ tối đa.
- Dùng exponential backoff có jitter, ví dụ 250 ms, 500 ms, 1 s cộng random jitter.
- Giới hạn số lần thử, ví dụ tối đa 2–3 lần; tổng thời gian vẫn phải nằm trong deadline action.
- Không retry `400`, `401`, `403`, `404`, `422` nếu chưa sửa nguyên nhân.
- Không retry thao tác ghi như `POST` nếu API không hỗ trợ idempotency key hoặc cơ chế tra cứu kết quả trước khi gửi lại.
- Không retry khi `ctx.signal` đã bị abort.

### Idempotency key cho thao tác tạo tài nguyên

Nếu API hỗ trợ `Idempotency-Key`, tạo key ổn định theo task và step:

```ts
const idempotencyKey = `${ctx.task.id}:${ctx.step?.id ?? 'provision'}`;

const response = await fetch(endpoint, {
  method: 'POST',
  headers: {
    authorization: `Bearer ${token}`,
    'content-type': 'application/json',
    'idempotency-key': idempotencyKey,
  },
  body: JSON.stringify(payload),
  signal: request.signal,
  redirect: 'error',
});
```

API đích phải thực sự hỗ trợ semantics của idempotency key và lưu kết quả tương ứng; chỉ gửi header mà server bỏ qua không tạo được bảo đảm. Key dựa trên task/step giúp retry cùng một task dùng lại key, nhưng cần xác nhận giới hạn lưu key và hành vi khi task được chạy lại thành task mới.

### Phối hợp với Scaffolder task recovery

Nếu bật task recovery, step đã hoàn tất có thể được bỏ qua khi task được resume. Với action có side effect, có thể dùng `ctx.checkpoint` để lưu kết quả thành công và không gọi API tạo tài nguyên lần nữa khi recovery chạy lại:

```ts
const result = await ctx.checkpoint?.({
  key: 'provision-environment.v1',
  fn: async () => provisionEnvironment(),
});
```

Checkpoint cần key duy nhất trong phạm vi task và kiểu kết quả ổn định. Khi thay đổi shape kết quả, version key, ví dụ `.v2`. Checkpoint không thay thế idempotency ở API đích; nó chỉ giúp Scaffolder khôi phục kết quả đã lưu trong điều kiện task recovery hỗ trợ.

## 9. Thiết kế quyền tối thiểu cho API ngoài

Credential của custom action thường có thể thực hiện các hành động quan trọng như tạo project, cấp namespace hoặc thay đổi deployment. Không dùng một token quản trị toàn hệ thống nếu action chỉ cần tạo một loại resource.

Áp dụng least privilege:

- Tạo service account/app riêng cho Backstage Platform API integration.
- Chỉ cấp endpoint/method cần thiết, ví dụ `POST /api/v1/environments` và `GET /api/v1/requests/{id}`.
- Giới hạn scope theo project, organization, namespace hoặc environment.
- Không cấp quyền xóa, quản trị user, đọc secret hoặc truy cập production nếu action không cần.
- Tách credential read-only và write nếu các action có trách nhiệm khác nhau.
- Ưu tiên short-lived token/workload identity nếu hệ thống hỗ trợ; nếu dùng API key dài hạn, quản lý TTL, rotation và revoke.
- Giữ base URL, tenant/project ID và policy nhạy cảm trong backend config, không để người dùng tự override.
- Ràng buộc quyền tại API đích; Backstage permission là một lớp bảo vệ bổ sung, không thay thế authorization của upstream.

Ví dụ tách credential:

| Action | Credential | Quyền |
| --- | --- | --- |
| `acme:platform:lookupQuota` | `PLATFORM_READ_TOKEN` | Đọc quota của project được cấu hình |
| `acme:platform:provisionEnvironment` | `PLATFORM_PROVISION_TOKEN` | Tạo environment development/staging |
| `acme:platform:deleteEnvironment` | Credential riêng có phê duyệt | Xóa resource theo workflow được bảo vệ |

Không nhất thiết phải tạo token riêng cho từng action nếu API hỗ trợ một service identity với scope tối thiểu cho một nhóm thao tác. Nhưng tránh cấp quyền rộng chỉ vì thuận tiện.

## 10. Phân quyền ai được chạy custom action

Backstage Permission Framework có `scaffolder.action.execute` (`actionExecutePermission`) để giới hạn action ID và có thể kiểm tra input bằng action conditions. Policy có thể cho phép nhóm Platform chạy `acme:platform:provisionEnvironment`, trong khi developer chỉ được chạy action đọc quota.

Ví dụ policy giới hạn action provision cho thành viên Platform Team (minh họa):

```ts
import { AuthorizeResult, isPermission } from '@backstage/plugin-permission-common';
import { actionExecutePermission } from '@backstage/plugin-scaffolder-common/alpha';
import {
  createScaffolderActionConditionalDecision,
  scaffolderActionConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';

if (isPermission(request.permission, actionExecutePermission)) {
  const isPlatformMember =
    user?.info.ownershipEntityRefs.includes('group:default/platform-team') ?? false;

  if (!isPlatformMember) {
    return { result: AuthorizeResult.DENY };
  }

  return createScaffolderActionConditionalDecision(
    request.permission,
    scaffolderActionConditions.hasActionId({
      actionId: 'acme:platform:provisionEnvironment',
    }),
  );
}

return { result: AuthorizeResult.ALLOW };
```

Đây là phần xử lý bên trong `PermissionPolicy.handle`; policy production cần định nghĩa quyết định cho các permission còn lại, đồng thời dùng helper/import đúng phiên bản Backstage. Có thể kết hợp `hasProperty` để giới hạn input như `environment`, nhưng không coi input do user gửi là thuộc tính đáng tin cậy nếu backend chưa xác minh.

Ngoài action permission, hãy kiểm soát `scaffolder.task.create`, quyền đọc task/log, template/parameter/step permissions và các API của plugin. Một user có thể không được thấy nút trên frontend nhưng vẫn gọi endpoint trực tiếp nếu backend không enforce.

## 11. Ví dụ custom action gọi Platform API có timeout

Ví dụ dưới đây tạo yêu cầu provision một môi trường `development` hoặc `staging`. API base URL và service token được cấu hình ở backend; template chỉ truyền tên service và môi trường.

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { z } from 'zod';

type ProvisionActionOptions = {
  baseUrl: string;
  token: string;
};

const responseSchema = z.object({
  requestId: z.string().min(1),
  statusUrl: z.string().url(),
});

export const createProvisionEnvironmentAction = ({
  baseUrl,
  token,
}: ProvisionActionOptions) => {
  const apiBase = new URL(baseUrl);

  if (apiBase.protocol !== 'https:') {
    throw new Error('Platform API phải sử dụng HTTPS');
  }

  const endpoint = new URL('/api/v1/environments', apiBase);

  return createTemplateAction({
    id: 'acme:platform:provisionEnvironment',
    description: 'Yêu cầu Platform API tạo môi trường development hoặc staging',
    schema: {
      input: {
        serviceName: z => z.string().regex(/^[a-z0-9]+(-[a-z0-9]+)*$/),
        environment: z => z.enum(['development', 'staging']),
      },
      output: {
        requestId: z => z.string(),
        statusUrl: z => z.string().url(),
      },
    },
    async handler(ctx) {
      const request = createRequestSignal(ctx.signal, 8_000);
      const idempotencyKey = `${ctx.task.id}:${ctx.step?.id ?? 'provision'}`;

      try {
        const response = await fetch(endpoint, {
          method: 'POST',
          headers: {
            authorization: `Bearer ${token}`,
            'content-type': 'application/json',
            'idempotency-key': idempotencyKey,
          },
          body: JSON.stringify({
            serviceName: ctx.input.serviceName,
            environment: ctx.input.environment,
          }),
          signal: request.signal,
          redirect: 'error',
        });

        if (!response.ok) {
          await response.body?.cancel();
          if (response.status === 401 || response.status === 403) {
            throw new Error('Platform API từ chối credential hoặc quyền truy cập');
          }
          if (response.status === 409) {
            throw new Error('Yêu cầu provision xung đột với trạng thái hiện tại');
          }
          if (response.status === 429) {
            throw new Error('Platform API đang giới hạn request; hãy thử lại sau');
          }
          if (response.status >= 500) {
            throw new Error('Platform API đang gặp lỗi tạm thời');
          }
          throw new Error(`Platform API từ chối request (HTTP ${response.status})`);
        }

        const contentType = response.headers.get('content-type') ?? '';
        if (!contentType.toLowerCase().includes('application/json')) {
          throw new Error('Platform API trả về content type không hợp lệ');
        }

        const contentLength = Number(response.headers.get('content-length') ?? 0);
        if (contentLength > 64 * 1024) {
          await response.body?.cancel();
          throw new Error('Platform API response vượt quá giới hạn kích thước');
        }

        const payload: unknown = await response.json();
        const parsed = responseSchema.safeParse(payload);
        if (!parsed.success) {
          throw new Error('Platform API response không đúng schema');
        }

        const statusUrl = new URL(parsed.data.statusUrl);
        if (statusUrl.origin !== apiBase.origin) {
          throw new Error('Platform API trả về status URL ngoài host được phép');
        }

        ctx.output('requestId', parsed.data.requestId);
        ctx.output('statusUrl', statusUrl.toString());
        ctx.logger.info('Platform environment request accepted');
      } catch (error) {
        if (ctx.signal?.aborted) {
          throw new Error('Task đã bị hủy khi gọi Platform API');
        }
        if (request.timedOut()) {
          throw new Error('Platform API không phản hồi trong 8 giây');
        }
        if (error instanceof Error && error.message.startsWith('Platform API')) {
          throw error;
        }
        throw new Error('Không thể hoàn tất yêu cầu với Platform API');
      } finally {
        request.dispose();
      }
    },
  });
};
```

Ví dụ trên tập trung vào timeout, cancellation, validation và xử lý lỗi. Trong code production, `createRequestSignal` là helper ở phần 5; `fetch` có thể được inject để test; cần thêm kiểm tra response body theo giới hạn stream nếu API không đáng tin cậy. Endpoint được tạo từ cấu hình cố định, redirect bị từ chối và status URL chỉ được chấp nhận nếu cùng origin.

Đoạn ví dụ chưa tự retry. Với POST tạo resource, chỉ thêm retry sau khi API đích cam kết idempotency key và đã kiểm thử hành vi khi response bị mất. Không retry mù quáng một thao tác ghi.

## 12. Gọi API bất đồng bộ: tạo request rồi theo dõi trạng thái

Các thao tác như tạo cluster, provision database hoặc deploy service có thể mất nhiều phút. Custom action không nên giữ một request HTTP mở suốt thời gian này.

Mô hình phù hợp hơn:

1. `POST /environments` tạo yêu cầu và trả `requestId` cùng `statusUrl`.
2. Custom action validate response, ghi `requestId`/`statusUrl` vào output và kết thúc nhanh.
3. Step tiếp theo hoặc một workflow riêng gọi API trạng thái theo chu kỳ có giới hạn.
4. Khi trạng thái chuyển `ready`, workflow tiếp tục; nếu `failed`, trả lỗi đã làm sạch cùng correlation ID.

Nếu dùng polling trong action, đặt deadline tổng, interval có backoff, giới hạn số lần gọi và hỗ trợ `ctx.signal`. Không dùng vòng lặp vô hạn hoặc sleep dài không thể hủy. Nếu công việc kéo dài, cân nhắc để hệ thống ngoài phát webhook/event và một workflow khác tiếp nhận.

## 13. Xử lý lỗi và logging an toàn

Log cần giúp vận hành tìm được task và request tương ứng, nhưng không được ghi credential hoặc dữ liệu nhạy cảm.

Nên ghi:

- `ctx.task.id`, step ID và action ID.
- API operation đã gọi, ví dụ `provision-environment`.
- HTTP status hoặc mã lỗi đã chuẩn hóa.
- Correlation/request ID do upstream trả về nếu không nhạy cảm.
- Thời gian thực hiện, số lần retry và kết quả cuối.

Không ghi:

- Bearer token, API key, cookie hoặc Authorization header.
- Toàn bộ `ctx.input` nếu có field nhạy cảm.
- Response body chưa được lọc, vì có thể chứa secret hoặc thông tin nội bộ.
- URL có credential trong query string.
- Stack trace upstream nguyên văn cho người dùng cuối.

Thông báo lỗi nên chỉ rõ bước cần xử lý mà không tiết lộ thông tin nội bộ. Ví dụ `Platform API từ chối credential hoặc quyền truy cập` hữu ích hơn việc hiển thị nguyên response body. Log nội bộ có thể chứa correlation ID để đội vận hành tra cứu trong hệ thống upstream.

## 14. Bảo vệ dữ liệu đầu vào và quyền truy cập API

Schema input chỉ xác nhận cấu trúc và định dạng; nó không chứng minh user được phép tạo resource đó. Ví dụ `environment: production` là một giá trị hợp lệ theo schema nhưng có thể bị policy cấm với developer thông thường.

Các lớp kiểm soát cần phối hợp:

- **Schema validation:** tên service, environment, project và enum đúng định dạng.
- **Business validation:** service tồn tại, owner hợp lệ, quota còn đủ, environment cho phép.
- **Backstage authorization:** user được phép chạy template/action hay không.
- **Upstream authorization:** service credential hoặc user token chỉ có scope cần thiết; API đích kiểm tra quyền lần cuối.
- **Network control:** backend chỉ truy cập endpoint được phê duyệt.

Không tin `owner`, `team`, `projectId` hoặc `environment` do form gửi lên nếu chúng quyết định quyền. Hãy tra cứu/đối chiếu với Catalog, identity directory hoặc cấu hình server-side. Nếu action có thể tạo production resource, nên yêu cầu permission riêng, approval hoặc change ticket.

## 15. Unit test và integration test cho custom action

Backstage cung cấp `createMockActionContext` từ `@backstage/plugin-scaffolder-node-test-utils` để kiểm thử handler. Có thể inject `fetch` hoặc API client để không gọi dịch vụ thật trong unit test.

Các trường hợp cần kiểm tra:

| Test case | Kết quả mong đợi |
| --- | --- |
| Input hợp lệ, API trả `200/201` và JSON đúng schema | Output được ghi đúng |
| Input không đúng pattern/enum | Schema từ chối trước khi handler gọi API |
| API trả `400/422` | Lỗi validation, không retry |
| API trả `401/403` | Báo lỗi credential/permission, không log token |
| API trả `409` | Báo conflict, không tạo resource trùng |
| API trả `429` | Xử lý rate limit theo policy/Retry-After |
| API trả `503` | Retry có giới hạn nếu thao tác idempotent |
| Request vượt timeout | Abort request và trả timeout error |
| `ctx.signal` bị abort | Dừng request, không retry |
| Response sai schema/content type | Từ chối payload, không output dữ liệu sai |
| Response quá lớn | Hủy đọc body và trả lỗi giới hạn kích thước |
| Redirect tới host khác | Bị từ chối hoặc đích redirect được validate |
| API thành công nhưng task recovery chạy lại | Idempotency/checkpoint tránh tạo tài nguyên trùng |

Ví dụ khung unit test:

```ts
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';

describe('acme:platform:provisionEnvironment', () => {
  it('returns a validated request ID and status URL', async () => {
    const action = createProvisionEnvironmentAction({
      baseUrl: 'https://platform-api.test',
      token: 'test-token',
    });
    const ctx = createMockActionContext({
      input: {
        serviceName: 'payments-api',
        environment: 'staging',
      },
    });

    // Mock fetch để trả response JSON hợp lệ.
    // Gọi handler và xác nhận ctx.output được gọi đúng.
    await action.handler(ctx);

    expect(ctx.output).toHaveBeenCalledWith('requestId', 'req-123');
  });
});
```

Đoạn test là khung minh họa; cần mock `fetch`/API client và dùng đúng helper signature của phiên bản package đang cài. Không dùng token thật hoặc gọi production API trong unit test.

Integration test nên chạy với sandbox upstream, xác minh quyền token, timeout thực tế, rate limit và idempotency. Cần có test permission policy cho user được phép và user bị từ chối.

## 16. Đăng ký action và quan sát trong Backstage

Sau khi đăng ký custom action qua Scaffolder backend module, kiểm tra action tại:

```text
/create/actions
```

Endpoint này hiển thị action đã được backend đăng ký cùng mô tả/schema theo phiên bản. Có thể dùng template thử nghiệm gọi action:

```yaml
steps:
  - id: provision
    name: Yêu cầu tạo môi trường
    action: acme:platform:provisionEnvironment
    input:
      serviceName: ${{ parameters.name }}
      environment: ${{ parameters.environment }}

output:
  text:
    - title: Yêu cầu đã được tiếp nhận
      content: |
        Request ID: `${{ steps.provision.output.requestId }}`
    links:
      - title: Theo dõi trạng thái
        url: ${{ steps.provision.output.statusUrl }}
```

Template cần có parameters `name` và `environment` tương ứng. Nếu action output là URL, chỉ cho phép host đã xác minh trước khi hiển thị link.

Theo dõi task logs bằng task ID và correlation ID; log cần cho biết timeout, HTTP status và retry count mà không in token hoặc payload nhạy cảm. `/create/actions` giúp xác nhận action registration, còn task page giúp quan sát tiến trình một lần chạy cụ thể.

## 17. Checklist production

Trước khi cho template gọi API ngoài trong production, hãy xác nhận:

- [ ] Action ID có namespace, mô tả rõ và schema input/output đầy đủ.
- [ ] Base URL được quản lý ở backend config, không do người dùng tự nhập.
- [ ] Production chỉ dùng HTTPS và endpoint/host nằm trong allowlist.
- [ ] Redirect bị từ chối hoặc từng đích redirect được kiểm tra.
- [ ] Network egress chặn localhost, private subnet và metadata endpoint không cần thiết.
- [ ] Mỗi request có timeout và truyền `ctx.signal` để hỗ trợ task cancellation.
- [ ] Timeout bao phủ cả việc đọc response body.
- [ ] Response có content type/schema/size validation và output chỉ chứa dữ liệu cần thiết.
- [ ] HTTP status được phân loại; lỗi không lộ response body hoặc stack trace.
- [ ] Retry giới hạn số lần, dùng backoff/jitter, tôn trọng `Retry-After` và chỉ áp dụng cho thao tác an toàn.
- [ ] POST tạo resource dùng idempotency key nếu upstream hỗ trợ; có checkpoint phù hợp khi dùng task recovery.
- [ ] Credential là service identity hoặc delegated user token đúng với yêu cầu nghiệp vụ.
- [ ] Token có scope tối thiểu, TTL/rotation/revoke và không xuất hiện trong log/output/workspace.
- [ ] Backstage permission giới hạn ai được chạy action và upstream API vẫn enforce quyền.
- [ ] Có correlation ID, metrics/logging an toàn và cảnh báo timeout/rate limit/upstream failure.
- [ ] Unit/integration tests bao phủ success, failure, timeout, cancellation, permission và idempotency.
- [ ] Action đã được audit và thử trong sandbox trước khi cấp credential production.

Người học hoàn thành chủ đề **Custom actions — Gọi API ngoài với timeout, xử lý lỗi và quyền tối thiểu** khi có thể viết action dùng `createTemplateAction`, cấu hình endpoint/credential ở backend, truyền `AbortSignal`, validate response, phân loại HTTP errors, thiết kế retry/idempotency và bảo vệ quyền ở cả Backstage lẫn API đích. Đây là nền tảng để **DEVOPS_BACKSTAGE** mở rộng Software Templates tới hệ thống nội bộ mà vẫn giữ task ổn định, có thể vận hành và tuân thủ least privilege.

## Tài liệu tham khảo

- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage — Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/)
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/)
- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/)
- [Backstage — ActionContext API](https://backstage.io/api/next/types/_backstage_plugin-scaffolder-node.index.ActionContext.html)
- [MDN — AbortSignal](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal)
- [Node.js — Fetch and AbortSignal](https://nodejs.org/api/globals.html#class-abortcontroller)
