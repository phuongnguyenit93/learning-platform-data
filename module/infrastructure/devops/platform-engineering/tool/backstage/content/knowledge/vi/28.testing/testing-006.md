# Kiểm thử custom action với workspace và API ngoài được kiểm soát

## Mục tiêu học tập

Sau bài học thuộc chương **Kiểm thử** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Phân biệt unit test cho handler, test cho API client, integration test cho Scaffolder backend và dry-run test cho template.
2. Tạo workspace cô lập bằng createMockDirectory và truyền workspacePath vào createMockActionContext.
3. Gọi handler của custom action với context có input, logger, output, signal và workspace được kiểm soát.
4. Xác minh file được tạo đúng vị trí, nội dung đúng và không ghi ra ngoài workspace.
5. Mock API bên ngoài qua dependency injection để test thành công, lỗi HTTP, response không hợp lệ và cancellation mà không gọi mạng thật.
6. Kiểm tra input schema, output, lỗi nghiệp vụ, dry run và hành vi khi API từ chối yêu cầu.
7. Tách unit test cho action khỏi test HTTP adapter và integration test cho backend module.
8. Kiểm tra custom action đã được đăng ký trong Scaffolder backend và có thể được template gọi.
9. Bảo vệ credential, endpoint, workspace và dữ liệu nhạy cảm trong test lẫn production.
10. Xây dựng bộ kiểm thử lặp lại được cho các custom action phục vụ Software Templates trong DEVOPS_BACKSTAGE.

## 1. Vì sao custom action cần workspace và API giả lập?

Software Templates giúp developer tạo repository, cấu hình service và khởi tạo tài nguyên theo quy trình chuẩn. Khi action được mở rộng, handler có thể đồng thời:

- Đọc template files từ workspace.
- Sinh manifest, cấu hình hoặc báo cáo.
- Gọi API nội bộ để kiểm tra policy hoặc tạo tài nguyên.
- Ghi kết quả vào workspace.
- Trả output để các step tiếp theo sử dụng.

Một unit test gọi API thật hoặc ghi file vào thư mục làm việc của developer sẽ khó lặp lại và có thể gây side effect. Ví dụ:

- Test vô tình tạo project trên hệ thống thật.
- Test phụ thuộc vào token còn hiệu lực.
- API staging bị rate limit khiến test thất bại ngẫu nhiên.
- File cũ trong workspace làm kết quả không còn xác định.
- Một test ghi đè file của test khác.
- API timeout khiến toàn bộ test suite bị chậm.

Vì vậy, cần cô lập hai biên chính:

1. **Workspace:** dùng thư mục tạm do test quản lý, kiểm tra file qua nội dung thư mục đó.
2. **API ngoài:** inject một client có thể thay thế bằng mock, điều khiển response và lỗi theo từng test.

Trong ví dụ của bài học, DEVOPS_BACKSTAGE có custom action tên acme:service:checkPolicy. Action kiểm tra service với một Policy API nội bộ, sau đó ghi kết quả đã được duyệt vào workspace. Unit test sẽ không kết nối tới Policy API thật.

## 2. Các lớp kiểm thử của custom action

Một custom action có nhiều thành phần cần kiểm tra. Không nên gộp tất cả vào một test gọi backend production.

~~~mermaid
flowchart TD
    INPUT["Template input"] --> SCHEMA["Input schema"]
    SCHEMA --> HANDLER["Custom action handler"]
    HANDLER --> WS["Workspace filesystem"]
    HANDLER --> CLIENT["Policy API client"]
    CLIENT --> HTTP["HTTP adapter"]
    HTTP --> EXT["External Policy API"]
    HANDLER --> OUTPUT["ctx.output"]
    MOD["Backend module registration"] --> REG["Scaffolder action registry"]
    REG --> HANDLER
~~~

| Lớp | Mục tiêu | Công cụ phù hợp |
| --- | --- | --- |
| Input/schema | Kiểm tra kiểu, trường bắt buộc và giới hạn | Zod schema, test schema hoặc task-level integration |
| Action handler | Kiểm tra nghiệp vụ, file, output và lỗi | createMockActionContext |
| Workspace | Kiểm tra file được tạo/xóa đúng phạm vi | createMockDirectory |
| API client | Kiểm tra request, headers, response và lỗi HTTP | Jest mock cho fetch |
| Backend module | Kiểm tra action được đăng ký và backend khởi động | startTestBackend hoặc backend test |
| Template | Kiểm tra wiring, expressions và dry-run | Template Editor, Scaffolder dry-run |
| Production flow | Kiểm tra quyền, credential và hệ thống thật | Staging integration test có kiểm soát |

### 2.1. Unit test cho handler

Gọi trực tiếp action.handler với context giả lập. Test này nhanh và phù hợp với phần lớn logic nghiệp vụ.

### 2.2. Test API adapter

Kiểm tra cách client tạo HTTP request và xử lý response. Không cần chạy toàn bộ Scaffolder.

### 2.3. Integration test cho backend module

Xác minh module được nạp cùng Scaffolder backend và action được đăng ký. Unit test handler không chứng minh module đã được cài vào backend.

### 2.4. Dry-run test

Kiểm tra action có thể mô phỏng kết quả mà không tạo tài nguyên thật hoặc gọi API có side effect.

### 2.5. Staging test

Chỉ thực hiện các thao tác có side effect trên môi trường thử nghiệm với credential và dữ liệu được giới hạn. Đây không phải test mặc định của mỗi lần chạy unit test.

## 3. Cấu trúc ví dụ

Giả sử module custom action của DEVOPS_BACKSTAGE có cấu trúc:

~~~text
plugins/
  scaffolder-backend-module-acme-policy/
    src/
      actions/
        servicePolicy.ts
        servicePolicy.test.ts
      services/
        policyClient.ts
        policyClient.test.ts
      module.ts
      index.ts
~~~

Các phần có trách nhiệm riêng:

- servicePolicy.ts định nghĩa action, validate input, gọi client và ghi file.
- policyClient.ts đóng gói HTTP request tới Policy API.
- servicePolicy.test.ts kiểm thử handler với workspace và API client giả.
- policyClient.test.ts kiểm thử HTTP adapter bằng fetch mock.
- module.ts đăng ký action vào Scaffolder backend.
- index.ts export backend module.

Có thể scaffold package bằng Backstage CLI:

~~~bash
yarn backstage-cli new
~~~

Chọn scaffolder-backend-module rồi đặt tên module. CLI tạo boilerplate để đăng ký custom action. Hãy giữ các file scaffold cần thiết và thêm action/client theo cấu trúc của workspace.

## 4. Thiết kế custom action có thể kiểm thử

Một action dễ kiểm thử thường nhận dependency qua constructor/factory thay vì tự tạo client bên trong handler.

Ví dụ:

~~~ts
export interface PolicyClient {
  checkService(input: {
    serviceName: string;
    environment: 'development' | 'staging' | 'production';
    signal?: AbortSignal;
  }): Promise<PolicyDecision>;
}

export type PolicyDecision = {
  approved: boolean;
  policyId: string;
  reason?: string;
};

export const createServicePolicyAction = (options: {
  policyClient: PolicyClient;
}) => {
  // Trả về createTemplateAction(...)
};
~~~

Điểm quan trọng là action phụ thuộc vào interface PolicyClient. Khi chạy production, module inject HTTP client thật. Khi chạy test, test inject object có method Jest mock.

Không tạo HTTP client hoặc gọi fetch trực tiếp từ bên trong handler nếu điều đó khiến test không thể thay thế dependency.

### 4.1. Action ID và schema

Backstage khuyến nghị action ID có namespace và tên theo dạng provider:entity:verb. Ưu tiên camelCase trong tên action để tránh lỗi khi template expression tham chiếu step output.

Ví dụ action ID:

~~~text
acme:service:checkPolicy
~~~

Input của action:

| Field | Kiểu | Quy tắc |
| --- | --- | --- |
| serviceName | string | Chỉ chữ thường, số và dấu gạch nối; không rỗng |
| environment | enum | development, staging hoặc production |

Output:

| Field | Kiểu | Ý nghĩa |
| --- | --- | --- |
| reportPath | string | Đường dẫn tương đối tới báo cáo trong workspace |
| policyId | string | Mã kết quả kiểm tra từ Policy API |

### 4.2. Giữ endpoint và token ngoài template input

Template chỉ nên gửi serviceName và environment. Không cho người dùng truyền tùy ý API base URL hoặc bearer token.

Nếu template được phép nhập endpoint tùy ý, action có thể trở thành SSRF proxy, khiến backend truy cập localhost, metadata service hoặc host nội bộ. Endpoint phải đến từ backend configuration được operator kiểm soát.

Token cũng phải được đọc từ secret/environment config phía backend. Không đưa token vào template parameters, output, log hoặc file workspace.

## 5. Policy API client có thể inject

Tách HTTP adapter khỏi action. Ví dụ file policyClient.ts:

~~~ts
import { z } from 'zod/v3';

const policyDecisionSchema = z.object({
  approved: z.boolean(),
  policyId: z.string().min(1),
  reason: z.string().optional(),
});

export type PolicyDecision = z.infer<typeof policyDecisionSchema>;

export interface PolicyClient {
  checkService(input: {
    serviceName: string;
    environment: 'development' | 'staging' | 'production';
    signal?: AbortSignal;
  }): Promise<PolicyDecision>;
}

export function createPolicyClient(options: {
  baseUrl: string;
  token: string;
  fetchApi?: typeof fetch;
}): PolicyClient {
  const fetchApi = options.fetchApi ?? fetch;
  const endpoint = new URL('/v1/service-policy/check', options.baseUrl);

  return {
    async checkService({ serviceName, environment, signal }) {
      const response = await fetchApi(endpoint, {
        method: 'POST',
        headers: {
          'content-type': 'application/json',
          authorization: 'Bearer ' + options.token,
        },
        body: JSON.stringify({ serviceName, environment }),
        signal,
      });

      if (!response.ok) {
        throw new Error('Policy API returned HTTP ' + response.status);
      }

      const payload: unknown = await response.json();
      return policyDecisionSchema.parse(payload);
    },
  };
}
~~~

Client nhận fetchApi như dependency tùy chọn. Production dùng fetch mặc định; test truyền mock fetch để kiểm soát response.

### 5.1. Tại sao validate response?

Không nên tin rằng API luôn trả đúng cấu trúc. Có thể endpoint thay đổi, proxy trả HTML error page hoặc service trả JSON không hợp lệ.

Zod schema kiểm tra:

- approved là boolean.
- policyId là chuỗi không rỗng.
- reason là chuỗi tùy chọn.

Nếu response không đúng hợp đồng, client ném lỗi và action không ghi báo cáo thành công.

### 5.2. Truyền AbortSignal

Action context có signal. Client chuyển signal đó cho fetch để request có thể được hủy khi Scaffolder task bị cancel hoặc cần dừng.

Đặt timeout cho HTTP request theo client/policy của tổ chức. AbortSignal giúp truyền cancellation; nó không thay thế timeout và giới hạn tài nguyên ở mọi dependency khác.

## 6. Viết custom action

Ví dụ file servicePolicy.ts:

~~~ts
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import fs from 'fs-extra';
import { type z } from 'zod/v3';
import type { PolicyClient } from '../services/policyClient';

const reportPath = 'reports/service-policy.json';
const serviceNamePattern = /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/;

export const isValidServiceName = (value: string): boolean =>
  serviceNamePattern.test(value);

export const createServicePolicyAction = (options: {
  policyClient: PolicyClient;
}) =>
  createTemplateAction({
    id: 'acme:service:checkPolicy',
    description: 'Checks a service against the internal policy API.',
    supportsDryRun: true,
    schema: {
      input: {
        serviceName: (z) =>
          z
            .string()
            .min(1)
            .max(63)
            .regex(serviceNamePattern, 'Use a lowercase service slug'),
        environment: (z) =>
          z.enum(['development', 'staging', 'production']),
      },
      output: {
        reportPath: (z) => z.string(),
        policyId: (z) => z.string(),
      },
    },
    async handler(ctx) {
      const { serviceName, environment } = ctx.input;

      // Defense in depth for direct handler calls and future refactors.
      if (!isValidServiceName(serviceName)) {
        throw new Error('Invalid service name');
      }

      if (ctx.isDryRun) {
        ctx.logger.info('Dry run: no API request or workspace write performed');
        ctx.output('reportPath', reportPath);
        ctx.output('policyId', 'dry-run');
        return;
      }

      const decision = await options.policyClient.checkService({
        serviceName,
        environment,
        signal: ctx.signal,
      });

      if (!decision.approved) {
        throw new Error(
          'Service policy rejected: ' + (decision.reason ?? 'No reason supplied'),
        );
      }

      const report = {
        serviceName,
        environment,
        approved: decision.approved,
        policyId: decision.policyId,
        checkedAt: new Date().toISOString(),
      };

      const targetPath = resolveSafeChildPath(ctx.workspacePath, reportPath);
      await fs.outputJson(targetPath, report, { spaces: 2 });

      ctx.output('reportPath', reportPath);
      ctx.output('policyId', decision.policyId);
    },
  });
~~~

### 6.1. Vì sao dùng resolveSafeChildPath?

Workspace là thư mục làm việc của một lần chạy template. Khi action tạo file, đường dẫn đích phải nằm bên trong workspace đó.

resolveSafeChildPath ngăn path traversal khi đường dẫn có thể chứa thành phần như ../. Trong ví dụ này reportPath là hằng số do action kiểm soát. Nếu sau này cho phép template truyền filename, luôn resolve đường dẫn từ workspace bằng helper an toàn và thêm test cho path traversal.

Không dùng path.join(workspacePath, input.filename) rồi giả định kết quả luôn nằm trong workspace.

### 6.2. Vì sao dry-run không gọi API?

Ví dụ này dùng Policy API read-only, nhưng dry-run được thiết kế hoàn toàn deterministic: không gọi mạng và không ghi file. Điều đó giúp người dùng xem trước luồng mà không phụ thuộc trạng thái của hệ thống ngoài.

Nếu một action cần đọc dữ liệu ngoài để tạo preview, hãy xác định rõ API đó thực sự read-only, có giới hạn và không làm phát sinh side effect. Với action tạo resource, dry-run tuyệt đối không được tạo resource thật.

## 7. Tạo mock workspace bằng createMockDirectory

Backstage cung cấp createMockDirectory từ package @backstage/backend-test-utils. Thư mục mock được tự động dọn sau test suite.

~~~ts
import { createMockDirectory } from '@backstage/backend-test-utils';

describe('custom action', () => {
  const mockDir = createMockDirectory();
  const workspacePath = mockDir.resolve('workspace');

  beforeEach(() => {
    mockDir.setContent({
      [workspacePath]: {},
    });
  });
});
~~~

Một số API hữu ích:

| API | Mục đích |
| --- | --- |
| createMockDirectory() | Tạo thư mục tạm tự dọn sau test suite |
| resolve(...paths) | Tạo path bên trong thư mục mock |
| setContent(content) | Đặt lại toàn bộ nội dung |
| addContent(content) | Thêm hoặc ghi đè một phần nội dung |
| content({ path }) | Đọc nội dung của toàn bộ mock directory hoặc một thư mục con |
| clear() | Xóa nội dung và giữ thư mục gốc |
| remove() | Xóa mock directory |

### 7.1. Không chia sẻ workspace giữa test

Mỗi test cần bắt đầu từ trạng thái sạch. Nếu test A tạo reports/service-policy.json và test B không xóa file đó, test B có thể pass do dữ liệu cũ.

Dùng setContent trong beforeEach hoặc clear rồi tạo lại workspace. Không dùng thư mục repository hiện tại làm workspace test.

### 7.2. Đọc file sau khi action chạy

MockDirectory.content có thể trả nội dung file theo cấu trúc thư mục:

~~~ts
const files = mockDir.content({ path: workspacePath });

expect(files).toMatchObject({
  reports: {
    'service-policy.json': expect.any(String),
  },
});
~~~

Sau đó parse JSON để kiểm tra dữ liệu:

~~~ts
const workspace = mockDir.content({
  path: workspacePath,
}) as {
  reports: {
    'service-policy.json': string;
  };
};

const report = JSON.parse(workspace.reports['service-policy.json']);

expect(report).toMatchObject({
  serviceName: 'payments-api',
  environment: 'staging',
  approved: true,
  policyId: 'POL-42',
});
~~~

## 8. Tạo mock action context

Action handler nhận context do Scaffolder cung cấp. Không nên tự dựng toàn bộ object bằng tay vì context có nhiều field và có thể thay đổi theo phiên bản.

Dùng createMockActionContext từ package @backstage/plugin-scaffolder-node-test-utils:

~~~ts
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';

const context = createMockActionContext({
  input: {
    serviceName: 'payments-api',
    environment: 'staging',
  },
  workspacePath,
});
~~~

Mock context cung cấp những thành phần cần thiết như:

- input.
- workspacePath.
- logger.
- output mock.
- signal và các context field hỗ trợ test.

Khi tạo context bên trong từng test, truyền workspacePath rõ ràng nếu muốn dùng thư mục riêng của test.

### 8.1. Gọi handler trực tiếp

~~~ts
const action = createServicePolicyAction({ policyClient });

await action.handler(context);
~~~

Cách này kiểm tra logic handler trực tiếp. Nó không chạy toàn bộ Scaffolder task engine, không kiểm tra permission policy và không xác minh module registration. Các phần đó cần test riêng.

## 9. Unit test cho action handler

Ví dụ file servicePolicy.test.ts:

~~~ts
import { createMockDirectory } from '@backstage/backend-test-utils';
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import type { PolicyClient, PolicyDecision } from '../services/policyClient';
import { createServicePolicyAction } from './servicePolicy';

describe('acme:service:checkPolicy', () => {
  const mockDir = createMockDirectory();
  const workspacePath = mockDir.resolve('workspace');

  const checkService = jest.fn(
    async (
      _input: Parameters<PolicyClient['checkService']>[0],
    ): Promise<PolicyDecision> => ({
      approved: true,
      policyId: 'POL-42',
    }),
  );

  const policyClient: PolicyClient = { checkService };

  beforeEach(() => {
    mockDir.setContent({
      [workspacePath]: {},
    });

    checkService.mockReset();
    checkService.mockResolvedValue({
      approved: true,
      policyId: 'POL-42',
    });
  });

  it('calls the policy API and writes a report to the workspace', async () => {
    const action = createServicePolicyAction({ policyClient });
    const context = createMockActionContext({
      input: {
        serviceName: 'payments-api',
        environment: 'staging',
      },
      workspacePath,
    });

    await action.handler(context);

    expect(checkService).toHaveBeenCalledWith({
      serviceName: 'payments-api',
      environment: 'staging',
      signal: context.signal,
    });

    const files = mockDir.content({ path: workspacePath }) as {
      reports: {
        'service-policy.json': string;
      };
    };

    const report = JSON.parse(files.reports['service-policy.json']);

    expect(report).toMatchObject({
      serviceName: 'payments-api',
      environment: 'staging',
      approved: true,
      policyId: 'POL-42',
    });

    expect(context.output).toHaveBeenCalledWith(
      'reportPath',
      'reports/service-policy.json',
    );
    expect(context.output).toHaveBeenCalledWith('policyId', 'POL-42');
  });
});
~~~

Test này xác minh cả hai biên:

- PolicyClient nhận đúng serviceName, environment và signal.
- Action tạo file trong workspace được test kiểm soát.
- Nội dung báo cáo khớp kết quả API.
- Output được trả về cho step tiếp theo.

### 9.1. Kiểm tra API từ chối policy

~~~ts
it('fails when the policy API rejects the service', async () => {
  checkService.mockResolvedValueOnce({
    approved: false,
    policyId: 'POL-43',
    reason: 'Service has no owner',
  });

  const action = createServicePolicyAction({ policyClient });
  const context = createMockActionContext({
    input: {
      serviceName: 'payments-api',
      environment: 'production',
    },
    workspacePath,
  });

  await expect(action.handler(context)).rejects.toThrow(
    'Service policy rejected: Service has no owner',
  );

  expect(mockDir.content({ path: workspacePath })).toEqual({});
  expect(context.output).not.toHaveBeenCalled();
});
~~~

Khi policy từ chối, action không được tạo báo cáo approved và không được trả output thành công.

### 9.2. Kiểm tra API bị lỗi

~~~ts
it('does not write a report when the API fails', async () => {
  checkService.mockRejectedValueOnce(
    new Error('Policy API returned HTTP 503'),
  );

  const action = createServicePolicyAction({ policyClient });
  const context = createMockActionContext({
    input: {
      serviceName: 'payments-api',
      environment: 'staging',
    },
    workspacePath,
  });

  await expect(action.handler(context)).rejects.toThrow(
    'Policy API returned HTTP 503',
  );

  expect(mockDir.content({ path: workspacePath })).toEqual({});
});
~~~

Không biến lỗi API thành kết quả approved mặc định. Nếu dependency ngoài không phản hồi, action phải thất bại rõ ràng để task được đánh dấu failed và operator có thể điều tra.

### 9.3. Kiểm tra dry-run

~~~ts
it('does not call the API or write files during dry run', async () => {
  const action = createServicePolicyAction({ policyClient });
  const context = {
    ...createMockActionContext({
      input: {
        serviceName: 'payments-api',
        environment: 'staging',
      },
      workspacePath,
    }),
    isDryRun: true,
  };

  await action.handler(context);

  expect(checkService).not.toHaveBeenCalled();
  expect(mockDir.content({ path: workspacePath })).toEqual({});
  expect(context.output).toHaveBeenCalledWith('policyId', 'dry-run');
});
~~~

Action khai báo supportsDryRun: true và kiểm tra ctx.isDryRun trước khi gọi API. Test cần xác nhận cả network dependency lẫn workspace đều không bị tác động.

### 9.4. Kiểm tra input sai

Action schema được Scaffolder task engine dùng để validate input khi chạy template. Khi gọi handler trực tiếp trong unit test, không nên giả định toàn bộ schema validation đã được thực thi.

Vì vậy có hai cách kiểm tra:

1. Test rule thuần như serviceNamePattern bằng unit test riêng.
2. Chạy template/action qua Scaffolder integration hoặc dry-run để xác minh input schema thực sự được áp dụng.

Ví dụ test rule:

~~~ts
import { isValidServiceName } from './servicePolicy';

describe('service name validation', () => {
  it.each([
    '',
    'Payments API',
    '../payments',
    'payments_api',
    'PAYMENTS',
  ])('rejects invalid service name: %s', serviceName => {
    expect(isValidServiceName(serviceName)).toBe(false);
  });

  it('accepts a lowercase slug', () => {
    expect(isValidServiceName('payments-api')).toBe(true);
  });
});
~~~

Nếu pattern là private constant trong module, export một validator thuần hoặc đặt validation trong file riêng để test. Không export implementation detail chỉ để test nếu có thể kiểm tra hành vi qua public API.

## 10. Test HTTP adapter bằng fetch mock

Unit test handler chỉ xác minh action gọi PolicyClient. Nó chưa xác minh PolicyClient tạo request đúng URL, method, headers và body.

Tách test cho createPolicyClient.

~~~ts
import { createPolicyClient } from './policyClient';

describe('createPolicyClient', () => {
  it('sends the expected request and parses the response', async () => {
    const fetchApi = jest.fn(
      async (
        _input: Parameters<typeof fetch>[0],
        _init?: Parameters<typeof fetch>[1],
      ) =>
        new Response(
          JSON.stringify({
            approved: true,
            policyId: 'POL-42',
          }),
          {
            status: 200,
            headers: { 'content-type': 'application/json' },
          },
        ),
    );

    const client = createPolicyClient({
      baseUrl: 'https://policy.example.internal',
      token: 'test-token',
      fetchApi,
    });

    const controller = new AbortController();

    const result = await client.checkService({
      serviceName: 'payments-api',
      environment: 'staging',
      signal: controller.signal,
    });

    expect(result).toEqual({
      approved: true,
      policyId: 'POL-42',
    });

    expect(fetchApi).toHaveBeenCalledWith(
      new URL(
        '/v1/service-policy/check',
        'https://policy.example.internal',
      ),
      expect.objectContaining({
        method: 'POST',
        headers: expect.objectContaining({
          authorization: 'Bearer test-token',
        }),
        body: JSON.stringify({
          serviceName: 'payments-api',
          environment: 'staging',
        }),
        signal: controller.signal,
      }),
    );
  });
});
~~~

Không có HTTP request thật nào được gửi. Mock fetch trả Response có cấu trúc xác định và cho phép kiểm tra request options.

### 10.1. Kiểm tra HTTP error

~~~ts
it('throws when the policy API returns 503', async () => {
  const fetchApi = jest.fn(
    async (
      _input: Parameters<typeof fetch>[0],
      _init?: Parameters<typeof fetch>[1],
    ) => new Response('unavailable', { status: 503 }),
  );

  const client = createPolicyClient({
    baseUrl: 'https://policy.example.internal',
    token: 'test-token',
    fetchApi,
  });

  await expect(
    client.checkService({
      serviceName: 'payments-api',
      environment: 'staging',
    }),
  ).rejects.toThrow('Policy API returned HTTP 503');
});
~~~

### 10.2. Kiểm tra response không hợp lệ

~~~ts
it('rejects a response that does not match the policy schema', async () => {
  const fetchApi = jest.fn(
    async (
      _input: Parameters<typeof fetch>[0],
      _init?: Parameters<typeof fetch>[1],
    ) =>
      new Response(
        JSON.stringify({
          approved: 'yes',
          policyId: 42,
        }),
        {
          status: 200,
          headers: { 'content-type': 'application/json' },
        },
      ),
  );

  const client = createPolicyClient({
    baseUrl: 'https://policy.example.internal',
    token: 'test-token',
    fetchApi,
  });

  await expect(
    client.checkService({
      serviceName: 'payments-api',
      environment: 'staging',
    }),
  ).rejects.toThrow();
});
~~~

### 10.3. Kiểm tra cancellation

Test API client cần xác minh AbortSignal được truyền tiếp tới fetch. Nếu request đã bị hủy, action không nên tiếp tục ghi báo cáo thành công.

~~~ts
it('forwards an aborted signal to fetch', async () => {
  const controller = new AbortController();
  controller.abort();

  const fetchApi = jest.fn(
    async (
      _input: Parameters<typeof fetch>[0],
      init?: Parameters<typeof fetch>[1],
    ) => {
      if (init?.signal?.aborted) {
        throw new DOMException('The operation was aborted', 'AbortError');
      }

      return new Response(
        JSON.stringify({ approved: true, policyId: 'POL-42' }),
        { status: 200 },
      );
    },
  );

  const client = createPolicyClient({
    baseUrl: 'https://policy.example.internal',
    token: 'test-token',
    fetchApi,
  });

  await expect(
    client.checkService({
      serviceName: 'payments-api',
      environment: 'staging',
      signal: controller.signal,
    }),
  ).rejects.toMatchObject({ name: 'AbortError' });
});
~~~

Trong một số runtime hoặc test environment, DOMException có thể được cung cấp bởi Node Web APIs. Nếu môi trường test không có sẵn, dùng error có name là AbortError để mô phỏng cancellation.

## 11. Mock API bằng dependency injection hay HTTP interception?

Có hai mức test khác nhau:

| Cách | Test điều gì? | Khi nên dùng |
| --- | --- | --- |
| Inject PolicyClient mock | Nghiệp vụ action, input và output | Unit test handler; chạy nhanh và ít phụ thuộc |
| Inject fetch mock | URL, method, headers, body, response parser | Unit test HTTP adapter |
| MSW hoặc HTTP interception | Request đi qua HTTP stack và được bắt tại boundary mạng | Integration test client với request thật trong process |
| API staging thật | Contract và quyền tích hợp trên môi trường thực | Staging test có giới hạn, chạy có chủ đích |

Không cần dùng MSW hoặc Nock cho mọi unit test. Nếu action đã nhận PolicyClient qua constructor, mock client là đủ để kiểm tra logic của action.

Nếu muốn kiểm tra URL, headers và serialization, inject fetch mock vào HTTP adapter. Nếu cần xác minh hành vi qua HTTP layer, dùng MSW hoặc một test server cục bộ thay vì gọi endpoint production.

### 11.1. Quy tắc khi dùng MSW

- Khai báo handler cho đúng host/path và method.
- Không dùng wildcard rộng có thể vô tình bắt nhầm request.
- Đặt server ở chế độ fail khi request không được khai báo.
- Reset handler giữa các test.
- Không cho test fallback sang mạng thật.
- Dùng fixture không chứa dữ liệu production hoặc secret.

## 12. Kiểm tra workspace an toàn

Workspace có thể chứa source template và file do action tạo. Các test cần xác minh:

- File được ghi đúng relative path.
- Nội dung đúng schema.
- Không ghi file ra thư mục repository hoặc OS temp ngoài ý muốn.
- Không ghi đè file không thuộc action.
- Path traversal bị chặn nếu filename đến từ input.
- File tạm được xóa hoặc không bị đưa vào output khi không cần.

### 12.1. Test file path traversal

Nếu action có input filename, cần test các giá trị:

~~~text
../../outside.txt
../secrets/token.txt
/absolute/path.txt
nested/../../outside.txt
~~~

Kỳ vọng action từ chối đường dẫn nằm ngoài workspace. Dùng resolveSafeChildPath từ @backstage/backend-plugin-api để resolve đường dẫn an toàn.

Trong ví dụ Policy action, reportPath là hằng số nội bộ nên người dùng template không điều khiển được path. Nếu mở rộng action để nhận filename, thêm validation và test traversal riêng trước khi cho phép.

### 12.2. Không dùng shared temp directory

Không dùng một thư mục cố định bên ngoài test suite cho tất cả test. Hai test chạy song song có thể ghi đè dữ liệu của nhau.

createMockDirectory tạo thư mục cô lập và tự dọn sau test suite. Nếu test cần temporary directory qua API của action context, sử dụng createTemporaryDirectory do context cung cấp.

## 13. Kiểm thử action có side effect và task recovery

Ví dụ Policy API chỉ đọc trạng thái nên không tạo resource bên ngoài. Nhưng nhiều custom action có thể tạo:

- Cloud project.
- Repository.
- Webhook.
- Database.
- Deployment.
- Service account.

Khi Scaffolder task được khôi phục hoặc chạy lại, side effect có thể bị lặp. Action cần idempotency.

### 13.1. Dùng checkpoint

Scaffolder action context hỗ trợ checkpoint để bỏ qua callback đã hoàn thành thành công trong lần chạy trước:

~~~ts
const result = await ctx.checkpoint?.({
  key: 'create.project.v1',
  fn: async () => {
    return await externalApi.createProject({
      name: ctx.input.projectName,
    });
  },
});
~~~

Checkpoint key phải duy nhất trong phạm vi task. Khi thay đổi cấu trúc hoặc kiểu dữ liệu trả về, hãy đổi version của key.

Checkpoint giúp task recovery tránh gọi lại callback đã thành công. Nó không thay thế idempotency ở API ngoài trong mọi trường hợp, đặc biệt khi request đã được remote service xử lý nhưng backend mất kết nối trước khi lưu checkpoint.

### 13.2. Dùng idempotency key

Nếu external API hỗ trợ, gửi idempotency key gắn với task/step. Ví dụ:

~~~ts
const idempotencyKey = ctx.task.id + ':' + ctx.step?.id;
~~~

API nguồn có thể dùng key đó để nhận diện request lặp và trả lại kết quả cũ thay vì tạo resource mới.

### 13.3. Test retry và recovery

- Callback thành công lần đầu thì lần phục hồi không tạo resource lần hai.
- API trả lỗi trước khi tạo resource thì lần retry có thể chạy lại.
- API tạo resource nhưng response bị mất thì idempotency key giúp tránh trùng.
- Checkpoint key được giữ ổn định giữa các phiên bản tương thích.
- Khi đổi kiểu dữ liệu checkpoint, version key được thay đổi.

Không viết test chỉ xác minh callback được gọi một lần trong một process. Cần kiểm tra hành vi khi task được chạy lại hoặc recovery.

## 14. Kiểm tra action hỗ trợ dry run

Dry run cho phép template editor mô phỏng kết quả mà không thực hiện side effect. Custom action cần khai báo:

~~~ts
supportsDryRun: true,
~~~

Trong handler:

~~~ts
if (ctx.isDryRun) {
  ctx.logger.info('Dry run complete');
  ctx.output('reportPath', 'reports/service-policy.json');
  return;
}
~~~

### 14.1. Test dry run cần xác minh gì?

- Không gọi API có side effect.
- Không tạo repository/project/webhook.
- Không ghi file ngoài phạm vi dry-run được cho phép.
- Không xuất secret hoặc credential.
- Output mô phỏng đủ để step tiếp theo có thể được kiểm tra.
- Log ghi rõ đây là dry run.

### 14.2. Dry run không thay thế unit test

Dry run chạy template qua một phần Scaffolder task pipeline và hữu ích để xác minh wiring/expressions. Nó không thay thế các test riêng cho API client, lỗi HTTP, workspace path và business logic.

## 15. Kiểm thử Template sử dụng custom action

Sau khi handler đã có unit test, kiểm tra một template sử dụng action:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: service-policy-check
  title: Check service policy
  description: Validate a service before generating its report
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Service information
      required:
        - serviceName
        - environment
      properties:
        serviceName:
          title: Service name
          type: string
          pattern: '^[a-z0-9][a-z0-9-]{0,61}[a-z0-9]$'
        environment:
          title: Environment
          type: string
          enum:
            - development
            - staging
            - production
  steps:
    - id: policyCheck
      name: Check service policy
      action: acme:service:checkPolicy
      input:
        serviceName: ${{ parameters.serviceName }}
        environment: ${{ parameters.environment }}
  output:
    text:
      - title: Policy report
        content: Report written to ${{ steps.policyCheck.output.reportPath }}
~~~

Template có hai lớp kiểm tra:

- Form schema giúp frontend hướng dẫn người dùng nhập đúng dữ liệu.
- Action schema xác thực input ở backend khi task thực thi.

Không chỉ dựa vào form validation vì request có thể được gửi trực tiếp tới backend API. Backend action phải tự có schema và kiểm tra các điều kiện quan trọng.

### 15.1. Test expression và output

Xác minh:

- Action ID khớp chính xác với ID đã đăng ký.
- Step ID duy nhất.
- Template expressions đọc đúng parameter.
- Output field có tên đúng schema.
- Step tiếp theo đọc được output của action.
- Tên action dùng camelCase ở phần verb, tránh dấu gạch nối gây lỗi expression.
- Template có owner và metadata hợp lệ.

## 16. Đăng ký custom action trong backend module

Action unit test có thể pass dù module chưa được cài vào backend. Cần kiểm tra extension point registration.

Ví dụ module.ts:

~~~ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from '@backstage/plugin-scaffolder-node/alpha';
import { createServicePolicyAction } from './actions/servicePolicy';
import { createPolicyClient } from './services/policyClient';

export const scaffolderModuleAcmePolicy = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'acme-policy',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
        config: coreServices.rootConfig,
      },
      async init({ scaffolder, config }) {
        const policyClient = createPolicyClient({
          baseUrl: config.getString('acme.policy.baseUrl'),
          token: config.getString('acme.policy.token'),
        });

        scaffolder.addActions(
          createServicePolicyAction({ policyClient }),
        );
      },
    });
  },
});
~~~

Backend config ví dụ:

~~~yaml
acme:
  policy:
    baseUrl: https://policy.example.internal
    token: ${ACME_POLICY_TOKEN}
~~~

Trong production, token phải được cấp qua secret manager hoặc environment injection. Không commit giá trị secret vào repository.

### 16.1. Cài module cùng Scaffolder backend

Trong packages/backend/src/index.ts:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('./plugins/scaffolder-backend-module-acme-policy'),
);

backend.start();
~~~

Module mở rộng plugin scaffolder và phải được cài trong cùng backend instance với plugin đó. Nếu chỉ cài package mà không thêm module vào backend, action sẽ không được đăng ký.

### 16.2. Kiểm tra action đã đăng ký

Sau khi backend khởi động:

1. Mở trang /create/actions.
2. Tìm action acme:service:checkPolicy.
3. Xác minh description và input/output schema hiển thị đúng.
4. Chạy template thử nghiệm ở staging hoặc dry-run.
5. Kiểm tra log startup nếu action không xuất hiện.

Không đưa token hoặc endpoint nội bộ nhạy cảm vào description hay TemplateExample.

## 17. Integration test cho backend module

Unit test handler không kiểm tra extension point. Integration test nên xác minh:

- Scaffolder backend khởi động cùng module custom.
- Module đăng ký action qua scaffolderActionsExtensionPoint.
- Action ID không bị trùng.
- Cấu hình được đọc từ root config.
- PolicyClient được tạo với base URL/token test.
- Backend không cần gọi Policy API thật khi chỉ kiểm tra registration.

Có thể dùng startTestBackend từ @backstage/backend-test-utils để dựng backend test với plugin và module cần thiết. Dùng cấu hình test và mock dependency phù hợp.

Nếu muốn xác minh endpoint action list hoặc chạy một template end-to-end, sử dụng test backend đã đăng ký plugin/module và gọi API tương ứng của phiên bản Scaffolder đang cài. Đừng hardcode route từ một phiên bản cũ nếu backend đang dùng API khác.

### 17.1. Integration test không nên làm gì?

- Không kết nối production SCM.
- Không tạo repository hoặc cloud resource thật.
- Không dùng service token production.
- Không dùng Catalog production.
- Không gọi endpoint nội bộ ngoài allowlist.
- Không dùng database dùng chung của developer.

Dùng mock server hoặc test container riêng nếu integration test cần database hoặc HTTP server thật.

## 18. Kiểm thử lỗi và tình huống biên

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Input hợp lệ | Action gọi client và tạo report |
| Service name rỗng | Schema/validator từ chối |
| Service name chứa path hoặc ký tự không cho phép | Bị từ chối |
| Environment không nằm trong enum | Bị từ chối |
| API trả approved=false | Action thất bại, không tạo report |
| API trả 401/403 | Action thất bại, không lộ token |
| API trả 404 | Action xử lý theo contract, không coi là approved |
| API trả 429 | Lỗi được nhận diện; retry có giới hạn nếu được thiết kế |
| API trả 5xx | Action thất bại và không tạo report |
| API trả JSON sai schema | Client từ chối response |
| API timeout | Task thất bại theo timeout policy |
| Task bị cancel | Signal được truyền và request dừng |
| Workspace không ghi được | Action thất bại rõ ràng |
| Workspace path không hợp lệ | Không ghi ra ngoài workspace |
| Dry run | Không có API side effect và không ghi file |
| API từ chối policy | Không có output thành công |
| Action được gọi hai lần | Không tạo side effect trùng nếu action có side effect |
| Backend module chưa đăng ký | Integration test phát hiện action không có trong registry |

## 19. Bảo mật khi kiểm thử custom action

Custom action chạy trong backend Scaffolder và có thể sử dụng credential được cấu hình ở backend. Test cần bảo đảm ranh giới tin cậy không bị phá vỡ.

### 19.1. Không dùng secret production

- Dùng token giả như test-token.
- Không lấy secret production từ shell environment để chạy unit test.
- Không snapshot log chứa header Authorization.
- Không ghi token vào fixture, workspace hoặc output.
- Xóa/rotate credential test nếu đã bị commit nhầm.

### 19.2. Giới hạn external endpoint

- Base URL lấy từ backend config.
- Không nhận URL tùy ý từ template input.
- Chỉ cho phép host được operator cấu hình.
- Dùng HTTPS trong production.
- Đặt request timeout và giới hạn response.
- Validate JSON response.
- Không follow redirect sang host ngoài allowlist nếu policy không cho phép.
- Không log toàn bộ response nếu có dữ liệu nhạy cảm.

### 19.3. Workspace là dữ liệu đầu vào không đáng tin

Workspace có thể chứa file do người dùng cung cấp thông qua template source. Không thực thi file trong workspace chỉ vì action đã đọc được nó.

- Dùng resolveSafeChildPath cho đường dẫn ghi.
- Không thực thi shell command từ input chưa được validate.
- Không đọc file bí mật ngoài workspace.
- Không ghi credential vào report.
- Giới hạn kích thước file và dữ liệu đầu vào.
- Tránh path traversal và symlink escape.

### 19.4. Quyền của người chạy template

Action có thể thực hiện thao tác bằng service credential ở backend. Nếu action tạo resource hoặc thay đổi hệ thống ngoài, hãy xác định người dùng được phép chạy action đó.

Dùng Scaffolder permission framework để kiểm soát task/action khi phù hợp. Không chỉ ẩn template khỏi frontend hoặc kiểm tra role trong form; backend phải thực thi authorization.

## 20. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không import được createMockActionContext | Thiếu test utility package trong workspace test | Thêm @backstage/plugin-scaffolder-node-test-utils vào đúng workspace |
| createMockActionContext dùng sai thư mục | Không truyền workspacePath khi tạo context riêng | Truyền workspacePath từ createMockDirectory |
| File không xuất hiện trong mockDir.content | Action chưa gọi outputFile hoặc path khác dự kiến | Kiểm tra resolveSafeChildPath và reportPath |
| Test đọc file cũ | Workspace không được reset giữa test | Dùng setContent hoặc clear trong beforeEach |
| Action handler không có input đúng | Test truyền input sai hoặc không theo schema | Kiểm tra context input và test schema riêng |
| Test không bắt được schema error | Gọi handler trực tiếp bỏ qua task-engine validation | Dùng schema unit test hoặc Scaffolder integration/dry-run |
| API mock không được gọi | Handler đi vào dry-run hoặc lỗi trước bước gọi client | Kiểm tra isDryRun và input validation |
| Test vô tình gọi mạng thật | Action tự gọi global fetch thay vì inject client | Inject PolicyClient hoặc fetchApi và cấm network ngoài |
| Mock response không được parse | Thiếu content-type hoặc JSON shape sai | Dùng Response fixture đúng schema |
| Test 503 không fail | Client không kiểm tra response.ok | Kiểm tra HTTP status trước response.json |
| Test cancellation treo | Fetch mock bỏ qua AbortSignal | Cho mock kiểm tra signal và reject AbortError |
| File ghi ra ngoài workspace | Dùng path.join với input path không an toàn | Dùng resolveSafeChildPath và test traversal |
| Output không xuất hiện trong template | Sai output schema hoặc tên field | So khớp schema.output và ctx.output |
| Action không hiện ở /create/actions | Module chưa được đăng ký hoặc plugin chưa cài | Kiểm tra backend index và extension point |
| Action ID trùng | Module khác đã đăng ký cùng ID | Dùng namespace riêng và ID duy nhất |
| Token bị lộ trong log | Log request options hoặc config | Redact header và không log secret |
| Dry-run vẫn tạo resource | Handler không kiểm tra ctx.isDryRun | Thêm supportsDryRun và nhánh dry-run |
| Retry tạo resource trùng | Action không idempotent | Dùng checkpoint và idempotency key |
| Test pass nhưng production lỗi | Chưa test backend registration, config hoặc permission | Thêm integration/staging test phù hợp |

## 21. Quy trình kiểm thử đề xuất cho DEVOPS_BACKSTAGE

Khi phát triển một custom action mới:

1. Xác định input/output và side effect.
2. Tách client API thành dependency có thể inject.
3. Xác định file nào action được phép đọc/ghi trong workspace.
4. Dùng resolveSafeChildPath cho mọi đường dẫn ghi từ input.
5. Viết unit test cho validator và mapping.
6. Tạo mock workspace bằng createMockDirectory.
7. Tạo context bằng createMockActionContext.
8. Mock PolicyClient cho success, reject và network error.
9. Assert file output, nội dung và ctx.output.
10. Test dry-run và AbortSignal.
11. Test HTTP adapter với fetch mock.
12. Test malformed response, HTTP status và timeout.
13. Test path traversal nếu có filename từ input.
14. Test checkpoint/idempotency nếu action tạo resource.
15. Đăng ký module vào Scaffolder backend.
16. Chạy integration test với test backend.
17. Xác minh action xuất hiện trong /create/actions.
18. Chạy template dry-run và kiểm tra step expressions.
19. Chạy staging test với endpoint và credential dành riêng cho staging.
20. Thêm monitoring/audit cho action có side effect trước khi production.

## 22. Checklist production

### Action và workspace

- [ ] Action ID có namespace và không trùng.
- [ ] Input schema có type, required fields, giới hạn và mô tả rõ.
- [ ] Output schema khớp với các giá trị ctx.output.
- [ ] Handler có test success, reject và error.
- [ ] Workspace được mock riêng cho từng test.
- [ ] Test xác minh file path và file contents.
- [ ] Mọi path từ input được resolve an toàn.
- [ ] Không ghi file ra ngoài workspace.
- [ ] Test không dùng thư mục repository của developer.

### External API

- [ ] API client được inject qua dependency.
- [ ] Unit test không gọi mạng thật.
- [ ] HTTP adapter có test request method, URL, headers và body.
- [ ] Có test 401/403/404/429/5xx phù hợp.
- [ ] Response được validate theo schema.
- [ ] Timeout và AbortSignal được xử lý.
- [ ] Có retry/backoff có giới hạn khi cần.
- [ ] Token lấy từ backend secret/config.
- [ ] Endpoint không do template user tùy ý điều khiển.
- [ ] Log không chứa credential hoặc payload nhạy cảm.

### Scaffolder và backend

- [ ] Action được đăng ký qua scaffolderActionsExtensionPoint.
- [ ] Module được cài cùng Scaffolder backend.
- [ ] Action xuất hiện trong /create/actions.
- [ ] Template gọi đúng action ID.
- [ ] Template expressions và output được kiểm tra.
- [ ] Dry-run không tạo side effect.
- [ ] Permission được kiểm tra ở backend.
- [ ] Task recovery có checkpoint/idempotency khi cần.
- [ ] Integration test không dùng credential production.

## 23. Bài tập thực hành cho DEVOPS_BACKSTAGE

Platform Engineering cần custom action kiểm tra service với Policy API trước khi tạo repository hoặc triển khai. Action phải ghi báo cáo JSON vào workspace để step sau sử dụng.

Hãy triển khai và kiểm thử trong package scaffolder-backend-module riêng:

1. Tạo interface PolicyClient với method checkService.
2. Viết createPolicyClient nhận baseUrl, token và fetchApi tùy chọn.
3. Validate response bằng Zod.
4. Viết createServicePolicyAction nhận PolicyClient qua options.
5. Dùng action ID acme:service:checkPolicy.
6. Giới hạn serviceName và environment bằng input schema.
7. Dùng resolveSafeChildPath để ghi reports/service-policy.json.
8. Trả reportPath và policyId qua ctx.output.
9. Hỗ trợ dry-run và không gọi API trong nhánh dry-run.
10. Tạo mock workspace bằng createMockDirectory.
11. Tạo context bằng createMockActionContext với workspacePath.
12. Mock PolicyClient trả approved=true và xác minh file output.
13. Mock approved=false và xác minh không có file.
14. Mock HTTP 503 và malformed JSON.
15. Test AbortSignal được truyền vào fetch.
16. Test path traversal nếu mở rộng action để nhận filename.
17. Đăng ký action qua scaffolderActionsExtensionPoint.
18. Cài module cùng Scaffolder backend.
19. Xác minh action xuất hiện trong /create/actions.
20. Chạy template dry-run và kiểm tra output expression.
21. Tạo staging test với Policy API giả lập hoặc endpoint staging có dữ liệu test.
22. Ghi nhận cách xử lý lỗi và quyền thực thi action.

**Gợi ý đối chiếu:**

- createMockActionContext cung cấp context giả cho action.handler.
- createMockDirectory tạo workspace test và hỗ trợ setContent/content.
- Khi tạo context bên trong từng test, truyền workspacePath rõ ràng.
- Inject client giúp test action không cần network.
- Inject fetchApi giúp test HTTP adapter mà không gọi API thật.
- resolveSafeChildPath bảo vệ workspace boundary.
- ctx.signal hỗ trợ cancellation.
- supportsDryRun và ctx.isDryRun kiểm soát side effect khi preview.
- Checkpoint hỗ trợ task recovery và idempotent action.
- Unit test handler không thay thế integration test cho backend module và task engine.

## 24. Ghi nhớ

- Custom action thường có hai biên cần cô lập: workspace và hệ thống ngoài.
- Dùng createMockDirectory để tạo workspace riêng và dọn tự động.
- Dùng createMockActionContext để gọi handler với context phù hợp.
- Truyền workspacePath khi tạo context riêng trong từng test.
- Tách API client khỏi handler để mock bằng dependency injection.
- Test HTTP adapter riêng với fetch mock hoặc MSW.
- Kiểm tra cả success, reject, HTTP error, malformed response và cancellation.
- Dùng resolveSafeChildPath để không ghi ra ngoài workspace.
- Direct handler test không thực hiện toàn bộ input validation và Scaffolder task lifecycle.
- supportsDryRun phải đi cùng logic không tạo side effect trong ctx.isDryRun.
- Dùng checkpoint/idempotency khi action tạo tài nguyên ngoài.
- Integration test phải xác minh module và action registration.
- Không dùng credential production hoặc endpoint production trong unit test.

## Tài liệu tham khảo

1. [Backstage — Writing Tests For Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/) — createMockActionContext, workspacePath, ConfigReader và mock core services.
2. [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/) — createTemplateAction, schema, handler context, core services và checkpoint.
3. [Backstage — Dry Run Testing](https://backstage.io/docs/features/software-templates/dry-run-testing/) — supportsDryRun, ctx.isDryRun và kiểm thử không tạo side effect.
4. [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/) — task recovery, workspace serialization và yêu cầu idempotent actions.
5. [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/) — permission framework cho task, parameter, step và action.
6. [Backstage — Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/) — module và extension point để đăng ký custom action.
7. [Backstage — Backend Modules](https://backstage.io/docs/backend-system/architecture/modules/) — cách module mở rộng plugin và thứ tự khởi tạo.
8. [Backstage — createMockDirectory API](https://backstage.io/api/stable/functions/_backstage_backend-test-utils.index.createMockDirectory.html) — tạo thư mục test tạm.
9. [Backstage — MockDirectory API](https://backstage.io/api/stable/interfaces/_backstage_backend-test-utils.index.MockDirectory.html) — setContent, content, resolve, clear và remove.
10. [Backstage — createMockActionContext API](https://backstage.io/api/stable/functions/_backstage_plugin-scaffolder-node-test-utils.index.createMockActionContext.html) — tạo context cho unit test Scaffolder action.
11. [Backstage — ActionContext API](https://backstage.io/api/next/types/_backstage_plugin-scaffolder-node.index.ActionContext.html) — workspacePath, signal, isDryRun, checkpoint và task context.
12. [Backstage — Scaffolder Built-in Actions](https://backstage.io/docs/features/software-templates/builtin-actions/) — cách cài action module và đăng ký trong backend.

