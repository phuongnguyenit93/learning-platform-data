# Đăng ký action qua backend module và kiểm thử độc lập

## 1. Vì sao cần custom action?

Trong module **DEVOPS_BACKSTAGE**, Software Templates cung cấp golden paths để lập trình viên tạo service, API, website hoặc thư viện theo chuẩn của tổ chức. Scaffolder đã có các action dựng sẵn như fetch skeleton, publish repository và đăng ký entity vào Software Catalog. Khi quy trình nội bộ cần thao tác đặc thù, đội Platform có thể mở rộng bằng **custom action**.

Ví dụ các hành động riêng của doanh nghiệp:

- Kiểm tra service name có tuân thủ quy ước đặt tên và chưa bị sử dụng.
- Tạo project hoặc namespace trong hệ thống nội bộ.
- Cấp một mã ứng dụng từ hệ thống quản lý tài sản.
- Đăng ký service vào CMDB hoặc hệ thống quản lý chi phí.
- Tạo cấu hình deployment theo policy của Platform Engineering.
- Gửi yêu cầu phê duyệt hoặc ghi nhận thay đổi vào hệ thống audit.

Một custom action là đơn vị thực thi có ID, mô tả, input/output schema và handler. Template gọi action bằng ID và truyền input; handler thực hiện công việc rồi có thể trả output cho các step tiếp theo.

Bài học tập trung vào:

- Thiết kế action bằng `createTemplateAction`.
- Khai báo schema input/output và handler context.
- Đăng ký action qua Scaffolder backend module.
- Nạp module vào backend và xác minh action đã sẵn sàng.
- Kiểm thử handler độc lập bằng `createMockActionContext`.
- Mock workspace, config, cache và API ngoài.
- Kiểm tra dry-run, lỗi, retry, idempotency và bảo mật.

## 2. Custom action nằm ở đâu trong kiến trúc Scaffolder?

Một Template khai báo các step. Mỗi step tham chiếu một action đã được đăng ký trong Scaffolder backend.

~~~mermaid
flowchart TD
    T["Software Template<br/>spec.steps"] --> S["Scaffolder Task"]
    S --> W["Task Worker"]
    W --> R["Action Registry"]
    R --> A["Custom Action Handler"]
    A --> C["Input / Output Schema"]
    A --> X["Workspace / Config / Cache"]
    A --> E["Git / CMDB / Cloud / API nội bộ"]
    A --> L["Task logs và outputs"]
    L --> N["Step tiếp theo"]
~~~

Các thành phần:

| Thành phần | Trách nhiệm |
| --- | --- |
| Template | Khai báo form, parameters, thứ tự step và action ID |
| Scaffolder Backend | Validate template, tạo task và điều phối worker |
| Action Registry | Lưu các action đã đăng ký, tra cứu theo ID |
| Custom Action | Định nghĩa schema và handler thực hiện một công việc |
| Backend Module | Đóng gói action và đăng ký nó vào Scaffolder |
| Action Context | Cung cấp input, workspace, logger, output và checkpoint |
| External Service | Hệ thống ngoài mà action cần tương tác |

Backend module mở rộng plugin Scaffolder qua extension point. Module không tự tạo một Scaffolder riêng; nó bổ sung action vào Scaffolder backend đã được cài đặt trong cùng backend instance.

## 3. Khi nào nên viết custom action?

Trước khi viết action, kiểm tra action dựng sẵn và các action module cộng đồng/chính thức. Backstage có nhiều module cho GitHub, GitLab, Azure DevOps, Bitbucket, Gerrit, Gitea, Sentry và các tích hợp khác. Nếu action hiện có đã đáp ứng nhu cầu, nên tái sử dụng để giảm mã và chi phí bảo trì.

| Nhu cầu | Lựa chọn gợi ý |
| --- | --- |
| Lấy skeleton và render template variables | Action dựng sẵn như `fetch:template` |
| Publish repository lên GitHub | Action từ GitHub Scaffolder module |
| Đăng ký entity vào Catalog | `catalog:register` |
| Gọi API nội bộ theo quy tắc doanh nghiệp | Custom action |
| Kiểm tra dữ liệu hoặc tính toán thuần | Custom action nhỏ, không side effect |
| Tạo project trên nền tảng nội bộ | Custom action với API client được inject |
| Tạo một chuỗi workflow dài, có trạng thái riêng | Cân nhắc dịch vụ/workflow riêng thay vì gom mọi logic vào một action |

Một action nên có phạm vi hẹp, tên thể hiện đúng một hành động và input/output contract rõ ràng. Không nên tạo một action tổng quát nhận một đoạn shell script tùy ý rồi thực thi với quyền backend.

## 4. Tạo Scaffolder backend module

Backstage CLI có thể sinh sẵn cấu trúc module và test boilerplate:

~~~bash
yarn backstage-cli new
~~~

Trong danh sách loại package, chọn **scaffolder-backend-module**. Sau đó đặt tên package theo convention nội bộ, ví dụ:

~~~text
plugin-scaffolder-backend-module-acme
~~~

CLI tạo cấu trúc package để chứa action, module đăng ký và các file test. Tùy phiên bản CLI, tên file có thể khác; thông thường package có dạng:

~~~text
plugins/
  scaffolder-backend-module-acme/
    src/
      actions/
        writeMetadata/
          index.ts
          writeMetadata.ts
          writeMetadata.test.ts
      module.ts
      index.ts
    package.json
~~~

Nếu workspace đã có package module riêng, có thể tạo action trong package đó. Điều quan trọng là package phải được backend cài đặt và module phải được nạp cùng plugin Scaffolder.

## 5. Định nghĩa action bằng createTemplateAction

Action được tạo bằng `createTemplateAction` từ `@backstage/plugin-scaffolder-node`. Một định nghĩa thường có:

| Thuộc tính | Mục đích |
| --- | --- |
| `id` | ID duy nhất mà Template dùng để gọi action |
| `description` | Mô tả ngắn, hiển thị trong danh sách action |
| `schema.input` | Schema validate dữ liệu đầu vào |
| `schema.output` | Schema mô tả output được gửi bằng `ctx.output` |
| `examples` | Ví dụ Template step sử dụng action |
| `supportsDryRun` | Cho biết action có thể chạy trong chế độ dry-run |
| `handler(ctx)` | Logic thực thi action |

### 5.1. Quy ước đặt ID

Nên namespace action bằng tên tổ chức hoặc domain và dùng cấu trúc gần với:

~~~text
provider:entity:verb
acme:repository:validate
acme:catalog:checkOwner
acme:project:create
~~~

ID phải duy nhất trong Scaffolder backend. Tránh dùng tên chung như `create` hoặc `validate` vì dễ xung đột với action dựng sẵn hoặc action của package khác. Dùng camelCase cho tên step và tên output trong template để biểu thức truy cập dễ đọc.

### 5.2. Input schema và output schema

Schema giúp Scaffolder biết action cần trường nào, kiểu dữ liệu gì và output nào có thể được dùng ở step sau. Backstage hiện hỗ trợ khai báo schema bằng Zod; ví dụ dưới đây dùng type helper từ `zod/v3`:

~~~ts
import { type z } from 'zod/v3';

schema: {
  input: {
    filename: z => z.string().min(1),
    contents: z => z.string(),
  },
  output: {
    filePath: z => z.string(),
  },
}
~~~

Input nên có validation phù hợp với nghiệp vụ: string không rỗng, enum, giới hạn độ dài, default, format URL hoặc cấu trúc object. Output nên giữ contract ổn định vì template khác có thể tham chiếu qua `steps.<stepId>.output.<name>`.

Schema không thay thế validation ở hệ thống đích. Ví dụ input có repository URL hợp lệ về cú pháp vẫn cần kiểm tra host/organization được phép trước khi publish.

## 6. Ví dụ action: ghi file metadata trong workspace

Action mẫu `acme:file:writeMetadata` tạo một file trong workspace của task và trả về đường dẫn tương đối. Đây là ví dụ hữu ích để học input/output, logger và bảo vệ đường dẫn.

~~~ts
// src/actions/writeMetadata/writeMetadata.ts
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { mkdir, writeFile } from 'node:fs/promises';
import { dirname, relative } from 'node:path';
import { type z } from 'zod/v3';

export const createWriteMetadataAction = () =>
  createTemplateAction({
    id: 'acme:file:writeMetadata',
    description: 'Write a metadata file into the task workspace',
    schema: {
      input: {
        filename: z =>
          z.string().min(1).describe('Relative path of the file'),
        contents: z =>
          z.string().describe('UTF-8 content to write'),
      },
      output: {
        filePath: z =>
          z.string().describe('Path written inside the workspace'),
      },
    },
    supportsDryRun: true,
    async handler(ctx) {
      const targetPath = resolveSafeChildPath(
        ctx.workspacePath,
        ctx.input.filename,
      );

      await mkdir(dirname(targetPath), { recursive: true });
      await writeFile(targetPath, ctx.input.contents, 'utf8');

      const filePath = relative(ctx.workspacePath, targetPath);
      ctx.output('filePath', filePath);
      ctx.logger.info('Metadata file written: ' + filePath);
    },
  });
~~~

Giải thích:

1. `id` là định danh duy nhất; Template dùng đúng chuỗi này ở trường `action`.
2. `schema.input` yêu cầu `filename` và `contents`.
3. `schema.output` khai báo `filePath` để step sau có thể sử dụng.
4. `ctx.workspacePath` là thư mục làm việc riêng của task.
5. `resolveSafeChildPath` bảo đảm đường dẫn đích nằm bên trong workspace, tránh input như `../../outside.txt` thoát khỏi thư mục được cấp.
6. `ctx.output` công bố kết quả cho Template.
7. `ctx.logger` ghi tiến độ vào task log.

Action này chỉ ghi trong workspace tạm của task nên có thể hỗ trợ dry-run. Với action gọi Git, cloud hoặc API bên ngoài, cần mô phỏng hoặc bỏ qua side effect khi `ctx.isDryRun` là true.

### 6.1. Dùng action trong Template

Template gọi action qua ID và có thể dùng output ở step tiếp theo:

~~~yaml
steps:
  - id: writeMetadata
    name: Write service metadata
    action: acme:file:writeMetadata
    input:
      filename: catalog-info.yaml
      contents: |
        apiVersion: backstage.io/v1alpha1
        kind: Component
        metadata:
          name: payment-service
        spec:
          type: service
          lifecycle: production
          owner: group:default/team-payments

  - id: report
    name: Report generated path
    action: debug:log
    input:
      message: 'Created file: ${{ steps.writeMetadata.output.filePath }}'
~~~

Step ID `writeMetadata` phải khớp với tên được dùng trong biểu thức output. Nếu đổi tên step, hãy cập nhật mọi expression phụ thuộc.

## 7. Đăng ký action qua backend module

Định nghĩa action chưa khiến nó tự xuất hiện trong Scaffolder. Backend module cần đăng ký action qua `scaffolderActionsExtensionPoint`.

Ví dụ module cho hệ thống backend mới:

~~~ts
// src/module.ts
import { createBackendModule } from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from
  '@backstage/plugin-scaffolder-node/alpha';
import { createWriteMetadataAction } from './actions/writeMetadata/writeMetadata';

export const scaffolderModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'acme-actions',
  register({ registerInit }) {
    registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
      },
      async init({ scaffolder }) {
        scaffolder.addActions(createWriteMetadataAction());
      },
    });
  },
});
~~~

Các trường quan trọng:

- `pluginId: 'scaffolder'` chỉ ra module mở rộng plugin nào.
- `moduleId: 'acme-actions'` là ID riêng của module trong plugin.
- `scaffolderActionsExtensionPoint` là extension point mà Scaffolder cung cấp.
- `scaffolder.addActions(...)` đăng ký một hoặc nhiều action.

Extension point hiện được export từ `@backstage/plugin-scaffolder-node/alpha` trong tài liệu/backend API hiện hành. Vì đây là alpha entry point, cần đối chiếu package version của Backstage đang dùng và cập nhật import theo đúng phiên bản. Không tự import extension point từ package frontend hoặc plugin backend chính.

### 7.1. Export module từ package

~~~ts
// src/index.ts
export { scaffolderModule } from './module';
~~~

Tên export và package name phải thống nhất với package đã sinh. Module chỉ có thể mở rộng plugin Scaffolder nếu plugin đó được cài trong cùng backend instance.

### 7.2. Nạp module vào backend

Trong `packages/backend/src/index.ts`:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@internal/plugin-scaffolder-backend-module-acme'),
);

backend.start();
~~~

`@internal/plugin-scaffolder-backend-module-acme` chỉ là tên package minh họa; thay bằng tên thực tế trong package.json và workspace. Nếu thiếu dòng `backend.add(...)`, module không được nạp và action không được đăng ký.

### 7.3. Phân biệt backend module với backend plugin

| Thành phần | Khi dùng |
| --- | --- |
| Backend plugin | Tạo một backend capability/API độc lập với route, service và lifecycle riêng |
| Backend module | Mở rộng plugin hiện có qua extension point, ví dụ thêm Scaffolder action |
| Custom action | Một thao tác cụ thể được gọi trong step của Template |

Với action dùng riêng cho Scaffolder, backend module là cách tích hợp phù hợp. Không cần tạo HTTP route riêng chỉ để Template gọi một đoạn logic nội bộ.

## 8. Inject core services vào action

Nếu action cần Config, Cache, Logger hoặc service khác, nên inject dependency qua module và factory function. Tránh đọc process environment hoặc khởi tạo singleton tùy tiện bên trong handler.

Ví dụ action cần cấu hình URL dịch vụ:

~~~ts
// src/actions/checkService/checkService.ts
import type { Config } from '@backstage/config';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { type z } from 'zod/v3';

export const createCheckServiceAction = ({
  config,
}: {
  config: Config;
}) =>
  createTemplateAction({
    id: 'acme:service:check',
    description: 'Check service metadata against the platform API',
    schema: {
      input: {
        serviceName: z => z.string().min(1),
      },
      output: {
        accepted: z => z.boolean(),
      },
    },
    async handler(ctx) {
      const apiBaseUrl = config.getString('acme.platform.baseUrl');
      ctx.logger.info('Checking service: ' + ctx.input.serviceName);

      const result = await checkServiceName({
        apiBaseUrl,
        serviceName: ctx.input.serviceName,
      });

      ctx.output('accepted', result.accepted);
    },
  });
~~~

Hàm `checkServiceName` đại diện cho client nghiệp vụ cần được triển khai và kiểm thử riêng. Trong thực tế, nên inject API client/service thay vì để action tự xử lý toàn bộ HTTP, retry, auth và mapping response.

Module nhận Config Core Service rồi truyền vào factory:

~~~ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from
  '@backstage/plugin-scaffolder-node/alpha';
import { createCheckServiceAction } from './actions/checkService/checkService';

export const checkServiceModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'check-service',
  register({ registerInit }) {
    registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
        config: coreServices.rootConfig,
      },
      async init({ scaffolder, config }) {
        scaffolder.addActions(
          createCheckServiceAction({ config }),
        );
      },
    });
  },
});
~~~

## 9. TemplateExample và tài liệu action

Custom action có thể cung cấp `examples` để người dùng xem cách gọi tại trang `/create/actions`. Ví dụ giúp người viết Template không phải đoán input schema.

~~~ts
import type { TemplateExample } from '@backstage/plugin-scaffolder-node';
import yaml from 'yaml';

export const examples: TemplateExample[] = [
  {
    description: 'Write a catalog descriptor into the workspace',
    example: yaml.stringify({
      steps: [
        {
          id: 'writeMetadata',
          name: 'Write service metadata',
          action: 'acme:file:writeMetadata',
          input: {
            filename: 'catalog-info.yaml',
            contents: 'kind: Component',
          },
        },
      ],
    }),
  },
];
~~~

Sau đó gắn vào action:

~~~ts
return createTemplateAction({
  id: 'acme:file:writeMetadata',
  description: 'Write a metadata file into the task workspace',
  examples,
  schema: {
    // input/output schemas
  },
  async handler(ctx) {
    // action implementation
  },
});
~~~

Ví dụ phải phản ánh đúng schema và behavior thực tế. Khi đổi tên input hoặc output, hãy cập nhật examples cùng test để tránh tài liệu trong `/create/actions` trở nên lỗi thời.

## 10. Kiểm thử action độc lập

Không cần chạy toàn bộ Backstage backend để kiểm thử logic handler. Package `@backstage/plugin-scaffolder-node-test-utils` cung cấp `createMockActionContext` để tạo context giả lập với input, workspace, logger và output spy.

### 10.1. Test thành công

~~~ts
import { createMockDirectory } from '@backstage/backend-test-utils';
import { createMockActionContext } from
  '@backstage/plugin-scaffolder-node-test-utils';
import { mkdir, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { createWriteMetadataAction } from './writeMetadata';

describe('acme:file:writeMetadata', () => {
  const action = createWriteMetadataAction();

  it('writes a file and reports its relative path', async () => {
    const directory = createMockDirectory();
    const workspacePath = directory.resolve('workspace');
    await mkdir(workspacePath, { recursive: true });
    const ctx = createMockActionContext({
      input: {
        filename: 'metadata/catalog-info.yaml',
        contents: 'kind: Component\n',
      },
      workspacePath,
    });

    await action.handler(ctx);

    const contents = await readFile(
      join(workspacePath, 'metadata/catalog-info.yaml'),
      'utf8',
    );
    expect(contents).toBe('kind: Component\n');
    expect(ctx.output).toHaveBeenCalledWith(
      'filePath',
      join('metadata', 'catalog-info.yaml'),
    );
  });
});
~~~

Test xác minh file được tạo, nội dung đúng và action công bố output đúng. Khi gọi `createMockActionContext` trong từng test, truyền `workspacePath` rõ ràng để test không phụ thuộc workspace mặc định.

### 10.2. Test path traversal

~~~ts
it('rejects a path outside the workspace', async () => {
  const directory = createMockDirectory();
  const workspacePath = directory.resolve('workspace');
  await mkdir(workspacePath, { recursive: true });
  const ctx = createMockActionContext({
    input: {
      filename: '../outside.yaml',
      contents: 'kind: Component\n',
    },
    workspacePath,
  });

  await expect(action.handler(ctx)).rejects.toThrow();
});
~~~

Backend action vẫn phải bảo vệ workspace vì Template YAML có thể được đăng ký bởi người khác hoặc được gọi qua API.

### 10.3. Handler test và schema validation test

Khi gọi trực tiếp `action.handler(ctx)`, test kiểm tra logic handler với context đã tạo. Đây không phải kiểm tra đầy đủ đường đi validation của Scaffolder. Schema được Scaffolder dùng khi thực thi task.

Để kiểm tra schema end-to-end, đăng ký action vào backend, tạo Template step dùng action, gửi input đúng schema rồi gửi input sai kiểu/thiếu required field để xác minh Scaffolder từ chối trước khi handler chạy.

## 11. Mock API ngoài và core services

Action thường cần gọi API bên ngoài. Hãy tách client khỏi handler để test logic mà không cần mạng hoặc credential thật.

~~~ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { type z } from 'zod/v3';

type ServiceRegistryClient = {
  registerService(input: {
    name: string;
    owner: string;
  }): Promise<{ id: string; url: string }>;
};

export const createRegisterServiceAction = ({
  client,
}: {
  client: ServiceRegistryClient;
}) =>
  createTemplateAction({
    id: 'acme:service:register',
    description: 'Register a service in the internal registry',
    schema: {
      input: {
        name: z => z.string().min(1),
        owner: z => z.string().min(1),
      },
      output: {
        serviceId: z => z.string(),
        serviceUrl: z => z.string().url(),
      },
    },
    async handler(ctx) {
      const result = await client.registerService({
        name: ctx.input.name,
        owner: ctx.input.owner,
      });
      ctx.output('serviceId', result.id);
      ctx.output('serviceUrl', result.url);
    },
  });
~~~

Trong test, truyền client giả:

~~~ts
const client = {
  registerService: jest.fn().mockResolvedValue({
    id: 'svc-123',
    url: 'https://registry.acme.example/services/svc-123',
  }),
};
const action = createRegisterServiceAction({ client });
const ctx = createMockActionContext({
  input: {
    name: 'payment-service',
    owner: 'group:default/team-payments',
  },
});

await action.handler(ctx);
expect(client.registerService).toHaveBeenCalledWith({
  name: 'payment-service',
  owner: 'group:default/team-payments',
});
expect(ctx.output).toHaveBeenCalledWith('serviceId', 'svc-123');
~~~

Test này không gọi registry thật. Có thể dùng mock client để kiểm tra lỗi validation, timeout, thiếu quyền, resource đã tồn tại hoặc response thiếu field. Nếu action dùng Config Core Service, tạo `ConfigReader` trong test rồi truyền vào factory. Nếu dùng Cache Core Service, mock `get`, `set` và `delete`.

## 12. Dry-run và kiểm thử không side effect

Scaffolder hỗ trợ dry-run để mô phỏng Template/action mà không tạo thay đổi thật ở hệ thống ngoài. Action cần khai báo:

~~~ts
supportsDryRun: true,
~~~

và kiểm tra context:

~~~ts
async handler(ctx) {
  if (ctx.isDryRun) {
    ctx.logger.info('Dry-run: external project creation was skipped');
    ctx.output('projectId', 'dry-run-project');
    return;
  }
  const project = await externalApi.createProject(ctx.input.name);
  ctx.output('projectId', project.id);
}
~~~

Khi dry-run, action có thể validate input và mô phỏng output nhưng không được tạo repository, project, webhook, namespace, gửi email production hoặc gọi API có side effect. Với action chỉ ghi file trong workspace task tạm, có thể cho phép handler chạy để preview artifact.

Test dry-run:

~~~ts
it('does not create an external project during dry run', async () => {
  const client = { createProject: jest.fn() };
  const action = createProjectAction({ client });
  const ctx = createMockActionContext({
    input: { name: 'payment-service' },
  });

  await action.handler({ ...ctx, isDryRun: true });
  expect(client.createProject).not.toHaveBeenCalled();
  expect(ctx.output).toHaveBeenCalledWith(
    'projectId',
    'dry-run-project',
  );
});
~~~

Test này minh họa hành vi dry-run; type context và mock cần điều chỉnh theo phiên bản Scaffolder đang dùng.

## 13. Idempotency, retry và checkpoint

Một task có thể được retry hoặc recovery sau khi worker dừng. Nếu action tạo project bên ngoài nhưng worker crash trước khi lưu output, lần chạy lại có thể tạo project trùng.

Action có side effect nên kiểm tra resource đã tồn tại, dùng idempotency key nếu API ngoài hỗ trợ, ghi lại external operation ID và không xóa resource mà action không chứng minh được quyền sở hữu.

~~~ts
const result = await ctx.checkpoint?.({
  key: 'registerService.v1',
  fn: async () => {
    return client.registerService({
      name: ctx.input.name,
      owner: ctx.input.owner,
    });
  },
});

if (!result) {
  throw new Error('Service registration did not return a result');
}
ctx.output('serviceId', result.id);
~~~

Checkpoint được lưu trong phạm vi task. Nếu key đã hoàn thành, callback có thể được bỏ qua và kết quả đã lưu được trả lại. Khi thay đổi cấu trúc hoặc kiểu dữ liệu kết quả, đổi key, ví dụ `registerService.v2`. Nếu worker crash sau khi hệ thống ngoài tạo resource nhưng trước khi checkpoint lưu kết quả, action vẫn cần tìm lại resource bằng idempotency key hoặc external correlation ID.

## 14. Xử lý lỗi, log và cancellation

### 14.1. Truyền lỗi về Scaffolder

Nếu handler bắt lỗi nhưng không ném lại, Scaffolder có thể coi action hoàn thành thành công:

~~~ts
try {
  await client.registerService(input);
} catch (error) {
  ctx.logger.error('Service registration failed');
  throw new Error('Unable to register service in the platform registry');
}
~~~

Thông báo task log nên đủ rõ để người dùng biết việc gì thất bại. Backend log có thể giữ thêm chi tiết kỹ thuật phù hợp, nhưng không log token, password hoặc raw secret.

### 14.2. Log có cấu trúc và hữu ích

Nên log hành động, resource ID/slug không nhạy cảm, kết quả và external request ID nếu không nhạy cảm. Không log access token, refresh token, API key, mật khẩu, toàn bộ HTTP headers hoặc request body có thể chứa secret, nội dung private key hay URL có query string chứa token.

### 14.3. Hỗ trợ cancellation

Với action chạy lâu hoặc gọi API hỗ trợ abort, hãy sử dụng cancellation signal được cung cấp trong action context theo API của phiên bản đang dùng. Nếu thư viện ngoài không hỗ trợ hủy, đặt timeout và kiểm tra trạng thái resource sau khi request kết thúc. Cancel task không tự rollback side effect đã hoàn tất; action cần có cleanup/compensation riêng nếu nghiệp vụ yêu cầu.

## 15. Bảo mật custom action

Custom action chạy trong backend và có thể được cấp quyền truy cập hệ thống ngoài. Một action lỗi có thể tạo repository sai organization, cấp quyền quá rộng hoặc làm lộ secret.

1. **Giới hạn quyền:** dùng credential có scope nhỏ nhất; tách quyền read và write nếu có thể.
2. **Validate input ở backend:** không tin dữ liệu do Template hoặc người dùng gửi lên.
3. **Bảo vệ workspace:** dùng `resolveSafeChildPath` cho đường dẫn do input kiểm soát.
4. **Tránh command injection:** không ghép input vào shell command; nếu buộc phải gọi process, truyền arguments riêng và validate chặt.
5. **Chống SSRF:** kiểm tra scheme/host theo allowlist trước khi action truy cập URL do người dùng cung cấp.
6. **Không log secret:** masking không thay thế thiết kế log an toàn.
7. **Giữ credential phía server:** không đưa token vào output hoặc generated repository.
8. **Authorization:** giới hạn ai được chạy Template/action bằng Scaffolder Permission Framework và kiểm tra quyền ở hệ thống đích.
9. **Idempotency:** thiết kế retry không tạo tài nguyên trùng hoặc xóa nhầm tài nguyên.
10. **Audit:** log actor, task ID, action ID và external resource ID ở mức phù hợp.

Không nên cho phép action nhận tên command tùy ý, script tùy ý hoặc URL không kiểm soát rồi thực thi bằng quyền của backend. Nếu cần chạy command cố định, hãy whitelist command, validate arguments và giới hạn môi trường thực thi.

## 16. Kiểm tra action đã được đăng ký

Sau khi thêm module vào backend:

1. Khởi động backend và kiểm tra log khởi tạo.
2. Xác nhận không có lỗi module import, duplicate action ID hoặc extension point mismatch.
3. Mở trang `/create/actions` để xem danh sách action đã đăng ký.
4. Tìm đúng action ID, mô tả và ví dụ.
5. Tạo Template test gọi action.
6. Chạy với input hợp lệ và xác minh output.
7. Chạy với input sai để kiểm tra validation.
8. Chạy dry-run và xác minh không có side effect ngoài.

Nếu action không xuất hiện, kiểm tra backend module đã được thêm vào `backend.add(...)` chưa, package module đã được cài/build đúng chưa, `pluginId` có phải `scaffolder`, `moduleId` có duy nhất, extension point có tương thích package version và action ID có bị trùng không.

## 17. Chiến lược kiểm thử theo tầng

| Tầng kiểm thử | Mục tiêu | Cách làm |
| --- | --- | --- |
| Unit test action | Kiểm tra handler, input/output, log và error | `createMockActionContext`, mock client |
| File-system test | Kiểm tra workspace và path safety | `createMockDirectory`, đọc file thực tế |
| Schema test | Kiểm tra input contract | Chạy task/dry-run qua Scaffolder |
| Dry-run test | Không tạo side effect ngoài | `supportsDryRun` và `ctx.isDryRun` |
| Module smoke test | Xác minh extension point đăng ký action | Khởi động backend và kiểm tra action list |
| Template integration test | Kiểm tra expression và step output | Chạy Template thử nghiệm |
| External API contract test | Kiểm tra mapping request/response và lỗi | Mock server hoặc sandbox |
| Recovery test | Kiểm tra retry/checkpoint/idempotency | Mô phỏng worker restart và retry |
| Security test | Path traversal, SSRF, permission và secret leakage | Input độc hại, principal khác nhau, log assertions |

Unit test nhanh và ổn định nên chạy thường xuyên. Integration test với Git provider/cloud cần môi trường sandbox và credential riêng; không dùng production credential trong CI.

## 18. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Action không xuất hiện trong `/create/actions` | Module chưa nạp hoặc extension point sai | Kiểm tra `backend.add`, pluginId và moduleId |
| Lỗi duplicate action ID | Hai module đăng ký cùng ID | Đổi namespace/ID và kiểm tra action registry |
| Template báo action không tồn tại | ID trong Template khác ID đăng ký | So sánh chính xác trường `action` và `id` |
| Input bị undefined | Schema/template input không khớp | Kiểm tra parameters, action schema và mapping |
| Output step sau không có | Handler không gọi `ctx.output` hoặc tên sai | Kiểm tra output schema và expression |
| Test không tạo workspace | Thiếu `workspacePath` hoặc thư mục chưa tồn tại | Tạo workspace bằng `createMockDirectory` và mkdir |
| Test handler qua nhưng task vẫn lỗi | Schema, registration hoặc template expression sai | Chạy integration/dry-run qua backend |
| File ghi ra ngoài workspace | Không dùng safe path resolver | Dùng `resolveSafeChildPath` và test path traversal |
| Dry-run vẫn tạo resource thật | Không kiểm tra `ctx.isDryRun` | Return trước API có side effect |
| Retry tạo resource trùng | Action không idempotent | Dùng idempotency key/checkpoint và tra cứu resource |
| Config không có trong test | Factory không nhận mock Config | Dùng `ConfigReader` và inject vào action |
| API ngoài timeout | Thiếu timeout/retry/backoff | Đặt timeout, xử lý lỗi tạm thời và giới hạn retry |
| Log vô tình lộ secret | Ghi raw input/header/error | Làm sạch log và không serialize credential |
| Module lỗi import alpha API | Package version không khớp | Đối chiếu phiên bản và extension point export |

## 19. Checklist trước khi phát hành action

### Thiết kế

- [ ] Action có một trách nhiệm rõ ràng.
- [ ] ID có namespace và không trùng.
- [ ] Description và examples phản ánh đúng hành vi.
- [ ] Input/output schema được khai báo.
- [ ] Output contract ổn định cho Template consumer.
- [ ] Core services và API client được inject qua factory.

### Đăng ký

- [ ] Action được thêm qua `scaffolderActionsExtensionPoint`.
- [ ] Module dùng `pluginId: 'scaffolder'` và moduleId duy nhất.
- [ ] Package export module đúng.
- [ ] Backend nạp module.
- [ ] Action xuất hiện trong `/create/actions`.

### Kiểm thử

- [ ] Unit test thành công.
- [ ] Test input biên và lỗi nghiệp vụ.
- [ ] Test path traversal/URL validation nếu có.
- [ ] Test output và logger.
- [ ] Test dry-run không có side effect.
- [ ] Test retry/idempotency nếu action tạo resource.
- [ ] Smoke test module registration.
- [ ] Integration test Template trong staging.

### Bảo mật và vận hành

- [ ] Credential có scope tối thiểu.
- [ ] Secret không xuất hiện trong log/output.
- [ ] Input được validate ở backend.
- [ ] API ngoài có timeout và xử lý lỗi.
- [ ] Side effect có cơ chế kiểm tra/rollback phù hợp.
- [ ] Permission và audit được cấu hình.
- [ ] Có owner chịu trách nhiệm bảo trì action.

## 20. Bài thực hành định hướng

Hãy xây action `acme:service:register` cho DEVOPS_BACKSTAGE để đăng ký service mới vào một Service Registry nội bộ.

1. Tạo package Scaffolder backend module bằng Backstage CLI.
2. Định nghĩa action bằng `createTemplateAction` với input `name`, `owner` và output `serviceId`, `serviceUrl`.
3. Tách Service Registry client thành dependency riêng và inject vào action factory.
4. Validate service name, EntityRef của owner và URL endpoint.
5. Viết handler gọi API, log tiến độ và công bố output.
6. Xử lý trường hợp service đã tồn tại theo hướng idempotent.
7. Đăng ký action qua `scaffolderActionsExtensionPoint` trong backend module.
8. Nạp module vào backend và kiểm tra action tại `/create/actions`.
9. Viết unit test với `createMockActionContext` và mock client.
10. Test thành công, lỗi validation, API timeout và service đã tồn tại.
11. Bật dry-run và xác minh API tạo service không được gọi.
12. Thêm TemplateExample và Template step sử dụng action.
13. Chạy Template trong staging, kiểm tra task logs và output.
14. Kiểm tra permission, credential scope, audit và secret leakage.

**Kết quả mong đợi:** người học có thể định nghĩa custom action có schema rõ ràng, đăng ký action qua backend module, kiểm tra action xuất hiện trong Scaffolder, kiểm thử handler độc lập và chứng minh action an toàn khi chạy trong workflow DEVOPS_BACKSTAGE.

## Tài liệu tham khảo

- [Backstage – Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage – Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/)
- [Backstage – Dry Run Testing](https://backstage.io/docs/features/software-templates/dry-run-testing/)
- [Backstage – Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/)
- [Backstage – Migrating to the New Backend System](https://backstage.io/docs/backend-system/building-backends/migrating/)
- [Backstage – Built-in Scaffolder Actions](https://backstage.io/docs/features/software-templates/builtin-actions/)
- [Backstage – Software Templates](https://backstage.io/docs/features/software-templates/)
