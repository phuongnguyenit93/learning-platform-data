# Mở rộng Scaffolder actions hoặc Search collators qua module

## 1. Mục tiêu của backend module

Backstage Backend System cung cấp plugin để đóng gói chức năng và module để bổ sung chức năng cho một plugin đã có. Module thường được dùng khi tổ chức muốn thêm một khả năng chuyên biệt mà không phải fork hoặc sửa mã nguồn plugin gốc.

Hai trường hợp phổ biến trong developer portal:

- **Scaffolder backend module:** đăng ký custom actions để Software Templates có thể thực hiện các thao tác riêng của tổ chức, ví dụ tạo manifest chuẩn, đăng ký service với hệ thống nội bộ hoặc khởi tạo cấu hình triển khai.
- **Search backend module:** đăng ký custom collator để thu thập dữ liệu từ một nguồn mới, chuyển thành search documents và đưa vào Backstage Search index, ví dụ runbooks, deployment records hoặc knowledge articles.

Trong module **DEVOPS_BACKSTAGE**, hai extension point này giúp nền tảng tự phục vụ và tìm kiếm được mở rộng theo nhu cầu vận hành. Bài học trình bày cả hai hướng, từ scaffold package, viết implementation, đăng ký module, cấu hình, bảo mật đến kiểm thử.

## 2. Plugin, module và extension point

Trong New Backend System, ba khái niệm có vai trò riêng:

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| Backend plugin | Cung cấp một chức năng độc lập và công bố extension points | Scaffolder, Search, Catalog |
| Backend module | Bổ sung một khả năng cho đúng một plugin thông qua extension point | Module đăng ký action cho Scaffolder |
| Extension point | Hợp đồng mà plugin công bố để module có thể thêm hoặc cấu hình thành phần | `scaffolderActionsExtensionPoint` |

Module có thể dùng core services như config, logger, scheduler và database thông qua dependency injection. Module chỉ mở rộng một plugin đích; nó phải được triển khai cùng plugin đó trong cùng backend instance và giao tiếp với plugin thông qua extension points đã công bố.

Một module không phải plugin backend độc lập có router riêng. Nó là phần mở rộng được plugin chủ quản tiếp nhận khi backend khởi tạo. Module cũng không nên import trực tiếp implementation nội bộ của plugin đích; hãy phụ thuộc vào package công khai chứa extension point.

## 3. Chọn Scaffolder action hay Search collator?

Hai extension point giải quyết hai bài toán khác nhau:

| Tiêu chí | Scaffolder custom action | Search custom collator |
| --- | --- | --- |
| Mục đích | Thực hiện một bước trong template task | Đưa dữ liệu nguồn vào Search index |
| Thời điểm chạy | Khi người dùng chạy Software Template | Theo lịch indexing hoặc khi index được kích hoạt |
| Đầu vào | Input đã khai báo trong action schema | Config, credentials và dữ liệu từ nguồn |
| Đầu ra | Files, outputs hoặc side effects của task | Một stream các Search documents |
| Extension point | `scaffolderActionsExtensionPoint` | `searchIndexRegistryExtensionPoint` |
| Interface chính | `createTemplateAction` | `DocumentCollatorFactory` |
| Ví dụ | Tạo deployment descriptor | Index runbooks từ hệ thống vận hành |

Chọn Scaffolder action khi cần thực hiện công việc có chủ đích trong một workflow. Chọn Search collator khi cần biến dữ liệu từ hệ thống khác thành nội dung có thể tìm kiếm. Một module có thể chứa nhiều action cùng nhóm hoặc một collator cho một nguồn dữ liệu, nhưng nên giữ mỗi module có trách nhiệm rõ ràng.

## 4. Backend module được khởi tạo như thế nào?

Khi backend khởi động, plugin đăng ký extension point và module đăng ký phần mở rộng vào extension point đó. Các module mở rộng plugin được khởi tạo trước plugin chủ quản, vì vậy plugin có thể thu thập các phần mở rộng đã đăng ký khi chạy bước init của chính nó.

~~~mermaid
flowchart TD
    B[createBackend] --> P[Load backend plugins]
    B --> M[Load backend modules]
    M --> EP[Resolve target extension point]
    EP --> REG[Register custom action or collator]
    P --> INIT[Initialize target plugin]
    REG --> INIT
    INIT --> RUN[Scaffolder task engine / Search index registry]
~~~

Đối với Scaffolder, module thêm action vào registry; Scaffolder sử dụng các action đã đăng ký để thực thi steps. Đối với Search, module thêm collator cùng schedule vào index registry; Search backend gọi collator để xây dựng index.

## 5. Tạo Scaffolder backend module bằng CLI

Từ thư mục root của Backstage app, chạy:

~~~bash
yarn backstage-cli new
~~~

Trong danh sách loại package, chọn `scaffolder-backend-module`, sau đó nhập tên module, ví dụ `acme-actions`. CLI tạo package trong workspace plugins với cấu trúc gần như sau:

~~~text
plugins/
  scaffolder-backend-module-acme-actions/
    package.json
    src/
      actions/
        createDeploymentDescriptor/
          createDeploymentDescriptor.ts
          createDeploymentDescriptor.test.ts
      module.ts
      index.ts
~~~

Tên thư mục và file cụ thể có thể khác theo template CLI của phiên bản Backstage đang dùng. Giữ module ID ổn định và có ý nghĩa; module ID phải duy nhất trong plugin `scaffolder`.

## 6. Thiết kế custom action

Một custom action được tạo bằng `createTemplateAction` từ package `@backstage/plugin-scaffolder-node`. Mỗi action cần có:

- ID duy nhất, nên namespace theo tổ chức và domain.
- Description để người viết template hiểu mục đích.
- Input schema và output schema bằng Zod.
- Handler chứa logic thực thi.
- Ví dụ template nếu muốn tài liệu hóa cách sử dụng trong `/create/actions`.

Backstage khuyến nghị tên action theo dạng `provider:entity:verb`, ví dụ `github:repo:create` hoặc `acme:deployment:descriptor:create`. Dùng camelCase trong tên step và output để template expression dễ đọc và tránh dấu gạch ngang bị hiểu thành phép trừ.

## 7. Ví dụ custom action tạo deployment descriptor

Ví dụ sau tạo file JSON mô tả deployment trong workspace của Scaffolder task. Action không gọi hệ thống production và không tự triển khai workload; nó chỉ tạo artifact để template có thể tiếp tục publish lên SCM.

~~~ts
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import fs from 'fs-extra';

export const createDeploymentDescriptorAction = () =>
  createTemplateAction({
    id: 'acme:deployment:descriptor:create',
    description: 'Create a deployment descriptor for a service',
    schema: {
      input: {
        name: z =>
          z.string().regex(/^[a-z0-9]([-a-z0-9]*[a-z0-9])?$/),
        namespace: z =>
          z.string().regex(/^[a-z0-9]([-a-z0-9]*[a-z0-9])?$/),
        image: z => z.string().min(1),
      },
      output: {
        filePath: z => z.string(),
      },
    },
    async handler(ctx) {
      const relativePath = 'deploy/deployment.json';
      const fullPath = resolveSafeChildPath(
        ctx.workspacePath,
        relativePath,
      );

      const descriptor = {
        apiVersion: 'platform.example.io/v1',
        kind: 'DeploymentDescriptor',
        metadata: {
          name: ctx.input.name,
          namespace: ctx.input.namespace,
        },
        spec: {
          image: ctx.input.image,
        },
      };

      await fs.outputFile(
        fullPath,
        JSON.stringify(descriptor, null, 2) + '\n',
      );

      ctx.output('filePath', relativePath);
    },
  });
~~~

Trong package thật, import Zod type/schema helper theo đúng phiên bản được dùng bởi Backstage CLI template. Ví dụ trên rút gọn phần khai báo để tập trung vào input/output và handler. Nếu action nhận file path từ người dùng, luôn dùng `resolveSafeChildPath` để giới hạn đường dẫn bên trong workspace; không nối chuỗi path trực tiếp.

`ctx.workspacePath` là thư mục làm việc của task. `ctx.input` chứa dữ liệu đã được validate theo schema; `ctx.output` công bố giá trị để các bước sau tham chiếu. `ctx.logger` có thể dùng để ghi log tiến trình nhưng không ghi secret hoặc nội dung nhạy cảm.

## 8. Đăng ký action qua Scaffolder extension point

Scaffolder công bố `scaffolderActionsExtensionPoint` từ package `@backstage/plugin-scaffolder-node`. Backend module phụ thuộc extension point này và thêm một hoặc nhiều action bằng `addActions`.

~~~ts
import {
  createBackendModule,
} from '@backstage/backend-plugin-api';
import {
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node';
import { createDeploymentDescriptorAction } from './actions/createDeploymentDescriptor/createDeploymentDescriptor';

export const scaffolderAcmeActionsModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'acme-actions',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
      },
      async init({ scaffolder }) {
        scaffolder.addActions(
          createDeploymentDescriptorAction(),
        );
      },
    });
  },
});
~~~

`pluginId: 'scaffolder'` xác định plugin được mở rộng; `moduleId: 'acme-actions'` định danh module trong plugin đó. Extension point hiện hành có phương thức `addActions(...actions)`; kiểm tra type definitions của package đang pin nếu API thay đổi giữa các release.

Export module từ `src/index.ts`:

~~~ts
export {
  scaffolderAcmeActionsModule as default,
} from './module';
~~~

## 9. Cài Scaffolder module vào backend

Đảm bảo Scaffolder backend đã được đăng ký. Trong `packages/backend/src/index.ts`:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@internal/plugin-scaffolder-backend-module-acme-actions'),
);

backend.start();
~~~

Package name `@internal/plugin-scaffolder-backend-module-acme-actions` là ví dụ theo convention của workspace; dùng đúng tên trong `package.json` của module đã tạo. Nếu CLI đã thêm module vào backend entrypoint, kiểm tra để tránh đăng ký trùng.

Module phải nằm cùng backend deployment với Scaffolder backend. Nếu tổ chức tách Scaffolder sang backend riêng, module cũng phải được cài trong deployment đó.

## 10. Dùng custom action trong Software Template

Khi action đã được đăng ký, template gọi action bằng ID:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: payments-service
  title: Payments service
spec:
  owner: group:default/platform-team
  type: service
  parameters:
    - title: Deployment settings
      required:
        - name
        - namespace
        - image
      properties:
        name:
          type: string
          title: Service name
        namespace:
          type: string
          title: Kubernetes namespace
        image:
          type: string
          title: Container image
  steps:
    - id: createDescriptor
      name: Create deployment descriptor
      action: acme:deployment:descriptor:create
      input:
        name: ${{ parameters.name }}
        namespace: ${{ parameters.namespace }}
        image: ${{ parameters.image }}
    - id: reportDescriptor
      name: Report generated file
      action: debug:log
      input:
        message: Generated ${{ steps.createDescriptor.output.filePath }}
~~~

Template cần được đăng ký trong Software Catalog để xuất hiện trong trang `/create`. Sau khi backend khởi động, kiểm tra `/create/actions` để xác nhận custom action đã được Scaffolder nhận diện và schema hiển thị đúng.

## 11. Truyền core services và secrets vào custom action

Nếu action cần config, cache, logger hoặc service khác, hãy inject service vào backend module rồi truyền dependency vào factory tạo action. Không đọc biến môi trường tùy tiện trong handler nếu Backstage config/secret management đã là nguồn cấu hình chuẩn.

~~~ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import {
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node';
import { createRegistryAction } from './actions/createRegistryAction';

export const registryActionsModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'registry-actions',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
        config: coreServices.rootConfig,
        logger: coreServices.logger,
      },
      async init({ scaffolder, config, logger }) {
        scaffolder.addActions(
          createRegistryAction({ config, logger }),
        );
      },
    });
  },
});
~~~

Credential nên được cung cấp qua secret manager hoặc biến môi trường được tham chiếu trong backend config. Không đưa secret vào action input schema nếu người dùng template không cần nhập; không ghi secret vào workspace, output, log hoặc task summary. Scaffolder hỗ trợ `defaultEnvironment.secrets` để cấp secret cho action trong lúc thực thi; secret không xuất hiện trong form frontend.

## 12. Idempotency và task recovery trong custom action

Một action có side effect như tạo project, repository hoặc resource cloud cần tính đến task restart và retry. Nếu task chạy lại sau khi backend restart, handler có thể được gọi lại. Dùng API checkpoint của context khi thao tác có thể được thực hiện an toàn theo task recovery:

~~~ts
const result = await ctx.checkpoint?.({
  key: 'create.deployment.project.v1',
  fn: async () => {
    return await deploymentProvider.createProject({
      name: ctx.input.name,
    });
  },
});

if (result) {
  ctx.output('projectId', result.projectId);
}
~~~

Checkpoint lưu kết quả thành công trong phạm vi task; khi task được resume, callback đã hoàn thành có thể được bỏ qua và trả lại kết quả đã lưu. Key phải duy nhất trong task và nên đổi version khi kiểu dữ liệu trả về thay đổi. Checkpoint không thay thế idempotency ở upstream: nếu upstream tạo resource nhưng request timeout trước khi kết quả được lưu, vẫn cần idempotency key hoặc thao tác lookup/reconcile.

## 13. Phân quyền cho Scaffolder actions

Việc action xuất hiện trong `/create/actions` không có nghĩa mọi user đều nên được phép thực thi. Backstage Scaffolder tích hợp Permission Framework, trong đó `actionExecutePermission` có thể được dùng để giới hạn action ID và một số giá trị input.

Các nguyên tắc:

- Chỉ cho phép nhóm được ủy quyền chạy action có side effect hoặc dùng credential quyền rộng.
- Hạn chế project, namespace, repository, cloud account và environment mà action được phép tác động.
- Áp dụng permission policy cho action execution; ẩn template hoặc step trên UI không thay thế kiểm tra quyền ở backend.
- Phân biệt quyền tạo task, đọc task, đọc log và hủy task.
- Kiểm tra nguồn template và quyền sửa template; template YAML có thể gọi các action mà backend đã đăng ký.

Permission API cho Scaffolder có thể thuộc `/alpha` tùy version. Hãy kiểm tra tài liệu authorization và package versions đang dùng trước khi áp dụng policy production.

## 14. Kiểm thử custom action

Backstage cung cấp `createMockActionContext` từ `@backstage/plugin-scaffolder-node-test-utils`. Có thể gọi trực tiếp handler và kiểm tra file/output mà không cần chạy toàn bộ Backstage app.

~~~ts
import fs from 'fs-extra';
import path from 'node:path';
import { createMockDirectory } from '@backstage/backend-test-utils';
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import { createDeploymentDescriptorAction } from './createDeploymentDescriptor';

describe('createDeploymentDescriptorAction', () => {
  it('writes a descriptor and returns its path', async () => {
    const workspace = createMockDirectory();
    const workspacePath = workspace.resolve('workspace');
    await fs.ensureDir(workspacePath);

    const action = createDeploymentDescriptorAction();
    const ctx = createMockActionContext({
      workspacePath,
      input: {
        name: 'payments-api',
        namespace: 'payments',
        image: 'registry.example.test/payments-api:1.0.0',
      },
    });

    await action.handler(ctx);

    const filePath = path.join(
      workspacePath,
      'deploy',
      'deployment.json',
    );
    const descriptor = await fs.readJson(filePath);

    expect(descriptor.metadata.name).toBe('payments-api');
    expect(descriptor.spec.image).toBe(
      'registry.example.test/payments-api:1.0.0',
    );
    expect(ctx.output).toHaveBeenCalledWith(
      'filePath',
      'deploy/deployment.json',
    );
  });
});
~~~

Kiểm tra thêm input sai, tên namespace không hợp lệ, path traversal nếu action nhận path, lỗi filesystem, upstream 401/403/429/5xx và hành vi checkpoint khi task resume. Với action ghi hệ thống ngoài, mock API client và xác minh request không được gửi khi validation hoặc authorization thất bại.

## 15. Tạo Search collator module bằng CLI

Nếu mục tiêu là đưa một nguồn dữ liệu mới vào Backstage Search, tạo module bằng:

~~~bash
yarn new --select search-collator-module
~~~

Nhập module ID, ví dụ `runbooks`. CLI tạo package `search-backend-module-runbooks` và thường tự thêm dependency vào backend package. Cấu trúc sinh ra gồm:

~~~text
plugins/
  search-backend-module-runbooks/
    config.d.ts
    package.json
    src/
      collator/
        RunbooksCollatorFactory.ts
        RunbooksCollatorFactory.test.ts
      module.ts
      index.ts
~~~

Module này mở rộng plugin `search`, vì vậy nó cần Search backend plugin và Search index registry extension point. Package `@backstage/plugin-search-common` cung cấp interface document; `@backstage/plugin-search-backend-node` cung cấp Search backend extension point và test pipeline.

Nếu template CLI chưa thêm các package này vào module, cài chúng trong workspace của module:

~~~bash
yarn workspace @internal/plugin-search-backend-module-runbooks add @backstage/plugin-search-common @backstage/plugin-search-backend-node
~~~

Đồng thời xác nhận package module đã là dependency của `packages/backend`. Dùng đúng workspace name được khai báo trong `package.json`; tên `@internal/...` ở đây là ví dụ.

## 16. Mô hình Search document

Mỗi item từ nguồn dữ liệu được chuyển thành một Search document. Tối thiểu cần ba field:

| Field | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `title` | Tiêu đề kết quả | Runbook: Restart payments API |
| `text` | Nội dung được lập chỉ mục để tìm kiếm | Hướng dẫn kiểm tra Pod và restart deployment |
| `location` | Đường dẫn người dùng mở khi chọn kết quả | `/docs/runbooks/restart-payments-api` |

`DocumentCollatorFactory.type` định danh loại kết quả của collator, ví dụ `runbooks`. Có thể bổ sung metadata như owner, tags, lifecycle hoặc environment nếu Search document contract và renderer cần. Không đưa secret, token, dữ liệu cá nhân hoặc nội dung mà người dùng không có quyền xem vào index.

`location` phải là route hợp lệ của Backstage hoặc URL được kiểm soát. Không tạo link dựa trên dữ liệu không tin cậy nếu chưa validate; không để collator trả về URL có thể dẫn người dùng tới host tùy ý.

## 17. Cấu hình nguồn dữ liệu cho Search collator

Khai báo endpoint và credential ở backend config:

~~~yaml
runbooks:
  baseUrl: https://ops-api.sandbox.example.test
  token: ${RUNBOOKS_API_TOKEN}

search:
  collators:
    runbooks:
      schedule:
        initialDelay: { seconds: 90 }
        frequency: { minutes: 15 }
        timeout: { minutes: 5 }
~~~

`RUNBOOKS_API_TOKEN` được inject từ secret manager/runtime environment. Không commit token thật vào repository. `baseUrl` phải là endpoint tin cậy do quản trị viên cấu hình; không lấy hostname từ Search query hoặc dữ liệu do người dùng gửi.

Nếu không cấu hình schedule riêng, template collator mặc định thường chạy mỗi 10 phút, có initial delay 3 giây và timeout 15 phút. Tần suất phải phù hợp với tốc độ thay đổi dữ liệu, quota upstream và thời gian xây dựng index.

## 18. Triển khai DocumentCollatorFactory

Collator factory triển khai `DocumentCollatorFactory`, khai báo `type` và cung cấp `getCollator()` trả về Node Readable. Async generator giúp phát từng document, tránh phải tải toàn bộ nguồn dữ liệu vào memory.

~~~ts
import {
  LoggerService,
} from '@backstage/backend-plugin-api';
import { Config } from '@backstage/config';
import {
  DocumentCollatorFactory,
  IndexableDocument,
} from '@backstage/plugin-search-common';
import { Readable } from 'node:stream';

type Runbook = {
  id: string;
  title: string;
  body: string;
  owner?: string;
};

type RunbookPage = {
  items: Runbook[];
  nextCursor?: string;
};

export class RunbooksCollatorFactory
  implements DocumentCollatorFactory
{
  public readonly type = 'runbooks';

  private constructor(
    private readonly baseUrl: string,
    private readonly token: string | undefined,
    private readonly logger: LoggerService,
  ) {}

  static fromConfig(config: Config, logger: LoggerService) {
    const baseUrl = config
      .getString('runbooks.baseUrl')
      .replace(/\/+$/, '');
    const token = config.getOptionalString('runbooks.token');

    return new RunbooksCollatorFactory(baseUrl, token, logger);
  }

  async getCollator(): Promise<Readable> {
    return Readable.from(this.execute());
  }

  private async *execute(): AsyncGenerator<IndexableDocument> {
    this.logger.info('Starting runbooks collation');
    let cursor: string | undefined;

    do {
      const url = new URL(this.baseUrl + '/runbooks');
      if (cursor) {
        url.searchParams.set('cursor', cursor);
      }

      const headers: Record<string, string> = {
        Accept: 'application/json',
      };
      if (this.token) {
        headers.Authorization = 'Bearer ' + this.token;
      }

      const response = await fetch(url, {
        headers,
        signal: AbortSignal.timeout(10_000),
      });

      if (!response.ok) {
        throw new Error(
          'Runbooks API failed with HTTP ' + response.status,
        );
      }

      const page = (await response.json()) as RunbookPage;
      for (const runbook of page.items) {
        yield {
          title: runbook.title,
          text: runbook.body,
          location:
            '/docs/runbooks/' + encodeURIComponent(runbook.id),
        };
      }

      cursor = page.nextCursor;
    } while (cursor);

    this.logger.info('Completed runbooks collation');
  }
}
~~~

Ví dụ giả định API trả về `items` và `nextCursor`; thay bằng response schema thực tế. Trong production, validate JSON ở runtime, xử lý timeout/network error, retry có giới hạn và log status/request ID nhưng không log Authorization header. Kiểm tra Node runtime hỗ trợ `AbortSignal.timeout`; nếu không, dùng `AbortController` và timer có cleanup.

Với nguồn dữ liệu lớn, luôn dùng cursor/page pagination và yield từng record. Đừng gom tất cả records thành một mảng rồi mới tạo Readable. Nếu API hỗ trợ incremental sync hoặc updated-since cursor, cân nhắc để giảm chi phí indexing nhưng vẫn cần chiến lược xóa document đã bị xóa ở nguồn.

## 19. Đăng ký collator qua Search extension point

Search backend công bố `searchIndexRegistryExtensionPoint` từ `@backstage/plugin-search-backend-node/alpha`. Module dùng Scheduler Service để chạy collator theo lịch:

~~~ts
import {
  coreServices,
  createBackendModule,
  readSchedulerServiceTaskScheduleDefinitionFromConfig,
} from '@backstage/backend-plugin-api';
import {
  searchIndexRegistryExtensionPoint,
} from '@backstage/plugin-search-backend-node/alpha';
import { RunbooksCollatorFactory } from './collator/RunbooksCollatorFactory';

const defaultSchedule = {
  initialDelay: { seconds: 3 },
  frequency: { minutes: 10 },
  timeout: { minutes: 15 },
};

export const searchRunbooksModule = createBackendModule({
  pluginId: 'search',
  moduleId: 'runbooks-collator',
  register({ registerInit }) {
    registerInit({
      deps: {
        config: coreServices.rootConfig,
        logger: coreServices.logger,
        scheduler: coreServices.scheduler,
        indexRegistry: searchIndexRegistryExtensionPoint,
      },
      async init({ config, logger, scheduler, indexRegistry }) {
        const scheduleConfig = config
          .getOptionalConfig('search.collators.runbooks')
          ?.getOptionalConfig('schedule');

        const schedule = scheduleConfig
          ? readSchedulerServiceTaskScheduleDefinitionFromConfig(
              scheduleConfig,
            )
          : defaultSchedule;

        indexRegistry.addCollator({
          schedule: scheduler.createScheduledTaskRunner(schedule),
          factory: RunbooksCollatorFactory.fromConfig(config, logger),
        });
      },
    });
  },
});
~~~

`pluginId: 'search'` xác định plugin đích; `moduleId` định danh collator module. `searchIndexRegistryExtensionPoint` hiện được import từ `/alpha`, vì vậy cần pin các package Backstage tương thích và kiểm tra API khi nâng cấp. Không thay bằng extension point tự tạo hoặc import từ package không công bố API đó.

Export module:

~~~ts
export { searchRunbooksModule as default } from './module';
~~~

## 20. Cài Search collator module vào backend

Search backend và custom module phải cùng được cài vào backend instance:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-search-backend'));
backend.add(
  import('@internal/plugin-search-backend-module-runbooks'),
);

backend.start();
~~~

Nếu Search backend chưa được cài, module không thể resolve extension point. Nếu CLI đã thêm package module vào `packages/backend/src/index.ts`, chỉ xác minh cấu hình thay vì thêm một dòng import trùng lặp.

## 21. Kiểm thử Search collator bằng TestPipeline

Search cung cấp `TestPipeline` từ `@backstage/plugin-search-backend-node` để chạy collator như một pipeline test và kiểm tra các documents được tạo.

~~~ts
import { mockServices } from '@backstage/backend-test-utils';
import { TestPipeline } from '@backstage/plugin-search-backend-node';
import { RunbooksCollatorFactory } from './RunbooksCollatorFactory';

describe('RunbooksCollatorFactory', () => {
  it('creates searchable documents from runbooks', async () => {
    const factory = RunbooksCollatorFactory.fromConfig(
      mockServices.rootConfig({
        data: {
          runbooks: {
            baseUrl: 'https://ops-api.sandbox.example.test',
            token: 'test-token',
          },
        },
      }),
      mockServices.logger.mock(),
    );

    const collator = await factory.getCollator();
    const { error, documents } = await TestPipeline
      .fromCollator(collator)
      .execute();

    expect(error).toBeUndefined();
    expect(documents).toEqual(
      expect.arrayContaining([
        expect.objectContaining({
          title: 'Restart payments API',
          text: 'Check deployment and restart the workload',
          location: '/docs/runbooks/payments-restart',
        }),
      ]),
    );
  });
});
~~~

Test cần mock HTTP upstream thay vì gọi API thật. Kiểm tra type của factory, số lượng documents, title/text/location, pagination, duplicate IDs, dữ liệu thiếu, HTTP error, timeout và hành vi khi một page lỗi. Đảm bảo test restore mock fetch/handlers sau mỗi case.

## 22. Theo dõi lịch indexing và chất lượng Search

Collator chạy theo Scheduler Service. Khi vận hành, cần theo dõi:

- Lần chạy gần nhất và thời gian chạy.
- Số documents được phát ra và số documents lỗi.
- Thời gian phản hồi của upstream API.
- Số page/cursor và số lần retry.
- Lỗi authentication, rate limit, timeout và schema mismatch.
- Thời điểm dữ liệu Search index được cập nhật gần nhất.

Schedule quá dày làm tăng tải nguồn dữ liệu và index engine; schedule quá thưa khiến Search results stale. Chọn frequency theo SLA freshness, lượng dữ liệu và khả năng của Search engine. Timeout của scheduled task không tự hủy mọi HTTP request trong collator; mỗi outbound request vẫn cần deadline/cancellation riêng.

Nếu collator thất bại giữa chừng, kiểm tra trạng thái scheduler và log backend. Không giả định một lần index thất bại sẽ tự động giữ được toàn bộ kết quả mới nhất; xác minh hành vi indexer/search engine của phiên bản đang triển khai.

## 23. Bảo mật cho Scaffolder actions và Search collators

Scaffolder action có thể ghi file, tạo repository, cấp cloud resource hoặc gọi API quản trị. Search collator có thể sao chép nội dung từ hệ thống nguồn vào một index tập trung. Cần đánh giá cả hai theo quyền và dữ liệu.

**Đối với Scaffolder actions:**

- Validate input bằng schema và kiểm tra nghiệp vụ trong handler.
- Giới hạn path trong workspace bằng `resolveSafeChildPath`.
- Giữ credential ở backend/secret manager; không trả secret qua `ctx.output`.
- Áp dụng action permission và giới hạn project, namespace, repository, cloud account.
- Dùng checkpoint/idempotency cho side effect có thể bị lặp khi task recovery.
- Không cho template không tin cậy gọi action có quyền production.

**Đối với Search collators:**

- Chỉ index nội dung người dùng của portal được phép tìm.
- Không index token, secret, private key hoặc thông tin cá nhân không cần thiết.
- Nếu nguồn có ACL theo người dùng/nhóm, phải thiết kế cơ chế authorization tương ứng cho Search; filter UI không phải ranh giới bảo mật.
- Validate source IDs và location; không tạo link tới host tùy ý.
- Dùng credential read-only và giới hạn phạm vi endpoint/project.
- Không ghi token hoặc response nhạy cảm vào log.

## 24. So sánh hai module và các lựa chọn vận hành

| Tiêu chí | Scaffolder module | Search module |
| --- | --- | --- |
| Plugin đích | `scaffolder` | `search` |
| Extension point | `scaffolderActionsExtensionPoint` | `searchIndexRegistryExtensionPoint` |
| Package API | `@backstage/plugin-scaffolder-node` | `@backstage/plugin-search-backend-node/alpha` |
| Implementation | `createTemplateAction` | `DocumentCollatorFactory` |
| Trigger | Người dùng chạy template | Scheduler/indexing |
| Contract | Zod input/output và action context | `type`, stream `IndexableDocument` |
| Kiểm thử chính | `createMockActionContext` | `TestPipeline.fromCollator` |
| Rủi ro nổi bật | Side effect, quyền ghi, task retry | Dữ liệu nhạy cảm, freshness, tải index |

Module phù hợp khi muốn triển khai một phần mở rộng có thể bật/tắt độc lập, quản lý version riêng và dùng lại ở nhiều Backstage app. Nếu chỉ có một logic nhỏ và plugin đã có action/collator tương đương, ưu tiên tái sử dụng extension hiện có thay vì tạo thêm một module trùng chức năng.

## 25. Troubleshooting

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Action không xuất hiện ở `/create/actions` | Module chưa được cài hoặc chưa đăng ký vào Scaffolder | Kiểm tra backend entrypoint, module ID và plugin ID |
| Backend báo không tìm thấy extension point | Thiếu Scaffolder/Search plugin đích hoặc sai package export | Cài plugin đích cùng backend và kiểm tra import path |
| Action ID bị trùng | Hai module đăng ký cùng ID | Namespace action ID và rà soát các module |
| Template báo action không tồn tại | Sai action ID hoặc module chưa được load | So khớp `action:` với `createTemplateAction.id` |
| Input validation thất bại | Template input không khớp Zod schema | Kiểm tra required fields, kiểu và regex |
| File được ghi ra ngoài workspace | Dùng path join không an toàn | Dùng `resolveSafeChildPath` và test traversal |
| Task recovery tạo resource trùng | Handler không idempotent | Dùng checkpoint và idempotency key upstream |
| Action không nhận config/cache | Module chưa inject core service | Thêm service vào `deps` và truyền vào factory |
| Search không có runbook results | Collator chưa đăng ký hoặc index job lỗi | Kiểm tra module, schedule và scheduler logs |
| Search results có type sai | `factory.type` không nhất quán | Dùng type ổn định và đồng bộ renderer/filter |
| Collator không chạy theo lịch | Sai config path hoặc schedule schema | Kiểm tra `search.collators.<id>.schedule` |
| Collator dùng quá nhiều memory | Tải toàn bộ records trước khi yield | Dùng async generator và cursor pagination |
| Collator bị 401/403 | Token sai hoặc thiếu quyền đọc | Kiểm tra secret và source-system RBAC |
| Search index có dữ liệu cũ | Schedule quá thưa hoặc indexing fail | Kiểm tra last run, frequency và upstream errors |
| Module build lỗi sau khi nâng Backstage | Extension point/API version thay đổi | So sánh package versions và type definitions |

Thứ tự điều tra nên là **module package → backend registration → plugin ID/module ID → extension point import → configuration/dependencies → handler/factory → task/scheduler logs → output/index**.

## 26. Bài thực hành Scaffolder action

Tạo action `acme:deployment:descriptor:create` cho template khởi tạo service:

1. Dùng CLI tạo `scaffolder-backend-module`.
2. Viết action với input schema gồm service name, namespace và container image.
3. Tạo file deployment descriptor trong workspace bằng `resolveSafeChildPath`.
4. Khai báo output `filePath` để template sử dụng ở bước tiếp theo.
5. Tạo backend module với `pluginId: 'scaffolder'` và module ID riêng.
6. Inject action qua `scaffolderActionsExtensionPoint.addActions`.
7. Export module và cài vào backend cùng Scaffolder backend.
8. Tạo Software Template gọi action và kiểm tra output.
9. Viết unit test bằng `createMockActionContext`.
10. Thử input sai, path traversal và permission policy.

Tiêu chí hoàn thành: action xuất hiện trong `/create/actions`, template tạo đúng file, output có thể được tham chiếu ở step sau và request không thể ghi ra ngoài workspace.

## 27. Bài thực hành Search collator

Tạo collator `runbooks` để đưa runbooks từ API vận hành vào Search:

1. Dùng CLI tạo `search-collator-module`.
2. Cài `@backstage/plugin-search-common` và `@backstage/plugin-search-backend-node` theo template.
3. Khai báo `runbooks.baseUrl` và token read-only qua secret manager.
4. Viết `RunbooksCollatorFactory` với `type = 'runbooks'`.
5. Đọc API theo cursor pagination và yield `title`, `text`, `location`.
6. Tạo module `pluginId: 'search'`, module ID `runbooks-collator`.
7. Inject root config, logger, scheduler và `searchIndexRegistryExtensionPoint`.
8. Đăng ký collator với schedule 15 phút.
9. Cài Search backend và module vào cùng backend instance.
10. Kiểm thử bằng `TestPipeline.fromCollator`.
11. Tìm kiếm một runbook trong Search UI và xác nhận location mở đúng trang.
12. Kiểm tra ACL, token scope, timeout, rate limit và dữ liệu stale.

Tiêu chí hoàn thành: collator tạo đúng documents, Search index nhận type `runbooks`, schedule hoạt động và không có nội dung vượt quá quyền đọc của portal.

## 28. Checklist và tiêu chí hoàn thành

- [ ] Đã xác định plugin đích và extension point phù hợp.
- [ ] Module có `pluginId` đúng và `moduleId` duy nhất.
- [ ] Module chỉ phụ thuộc vào public extension point của plugin đích.
- [ ] Module được cài cùng plugin đích trong cùng backend instance.
- [ ] Scaffolder action có ID namespaced, schema input/output và description rõ ràng.
- [ ] Action validate input, giới hạn file path và kiểm soát side effects.
- [ ] Action dùng `ctx.output`, `ctx.logger` và checkpoint đúng mục đích.
- [ ] Action permission được áp dụng cho hành động nhạy cảm.
- [ ] Search collator triển khai `DocumentCollatorFactory` và type ổn định.
- [ ] Mỗi Search document có `title`, `text`, `location` hợp lệ.
- [ ] Collator dùng async generator và pagination cho dữ liệu lớn.
- [ ] Config, secret và endpoint được quản lý ở backend.
- [ ] Schedule có initial delay, frequency và timeout phù hợp.
- [ ] API alpha của Search extension point được pin và kiểm tra compatibility.
- [ ] Action test dùng `createMockActionContext`.
- [ ] Collator test dùng `TestPipeline.fromCollator`.
- [ ] Đã kiểm tra lỗi upstream, timeout, rate limit và dữ liệu sai schema.
- [ ] Không index secret hoặc nội dung ngoài phạm vi quyền đọc.
- [ ] Có log, metrics và runbook cho task/scheduler/index failures.
- [ ] Đã kiểm tra module registration trong backend sandbox trước production.

Người học hoàn thành chủ đề **Mở rộng backend — Mở rộng Scaffolder actions hoặc Search collators qua module** khi có thể tạo backend module, đăng ký custom action hoặc collator qua extension point, tích hợp module vào backend, kiểm thử contract và thiết kế quyền/credential phù hợp. Đây là kỹ năng giúp **DEVOPS_BACKSTAGE** mở rộng workflow tự phục vụ và đưa thêm tri thức vận hành vào Search mà vẫn giữ cấu trúc plugin có thể bảo trì.

## Tài liệu tham khảo

- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage — Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/)
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage — Writing Custom Collators](https://backstage.io/docs/features/search/custom-collators/)
- [Backstage — Integrating Search into a Plugin](https://backstage.io/docs/plugins/integrating-search-into-plugins/)
- [Backstage — New Backend System and Modules](https://backstage.io/docs/plugins/new-backend-system/)
- [Backstage — Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/)
- [Backstage — Scheduler Service](https://backstage.io/docs/backend-system/core-services/scheduler/)
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — Scaffolder Actions API](https://backstage.io/api/stable/modules/_backstage_plugin-scaffolder-node.index.html)
- [Backstage — Search Backend API](https://backstage.io/api/stable/modules/_backstage_plugin-search-backend-node.html)
