# Tạo action bằng API Scaffolder theo phiên bản đang dùng

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích custom action là gì và nó tham gia vào Scaffolder task như thế nào.
- Xác định phiên bản Backstage và backend system trước khi chọn API tạo action.
- Dùng createTemplateAction với Zod input/output schema để định nghĩa action.
- Viết handler nhận context, đọc input, ghi output và xử lý lỗi.
- Đăng ký action vào Scaffolder bằng backend module và extension point.
- Phân biệt cách đăng ký action ở backend mới với mẫu legacy đã bị loại bỏ trong các phiên bản mới.
- Viết TemplateExample, kiểm thử handler và sử dụng action trong Software Template.
- Áp dụng kiểm tra dữ liệu, bảo vệ workspace, quản lý credential và thiết kế action có thể chạy lặp an toàn.

## 1. Custom action trong Scaffolder

Scaffolder cung cấp các action dựng sẵn để lấy skeleton, tạo repository, đăng ký Component, thao tác với GitHub/GitLab và thực hiện các bước phổ biến khác. Khi quy trình nội bộ cần gọi hệ thống riêng, tạo tài nguyên theo chuẩn công ty hoặc thực hiện một tác vụ chưa có action phù hợp, nhóm nền tảng có thể viết **custom action**.

Custom action là một đơn vị thực thi phía backend được gọi từ một step trong Software Template. Nó nhận input đã khai báo schema, thực hiện một công việc và có thể trả output cho những step tiếp theo.

Ví dụ với DEVOPS_BACKSTAGE, nhóm Platform Engineering có thể tạo action để:

- Kiểm tra tên namespace Kubernetes theo quy ước của tổ chức.
- Đăng ký service vào hệ thống CMDB nội bộ.
- Tạo yêu cầu cấp môi trường từ API của nền tảng.
- Sinh file cấu hình chuẩn vào workspace của Scaffolder.
- Gắn metadata ownership hoặc tạo bản ghi onboarding trong một hệ thống nội bộ.

Custom action chạy trong backend Scaffolder, không chạy trực tiếp trong trình duyệt. Vì vậy, nó có thể sử dụng core services và credential phía backend; mọi input từ template vẫn phải được xem là dữ liệu cần kiểm tra.

```mermaid
flowchart TD
    A[Software Template] --> B[Step khai báo action ID]
    B --> C[Scaffolder tìm action đã đăng ký]
    C --> D[Validate input theo schema]
    D --> E[Handler nhận context]
    E --> F[Thực hiện logic / gọi API / ghi workspace]
    F --> G[ctx.output]
    G --> H[Step tiếp theo hoặc output Template]
    E --> I[Log và lỗi của task]
```

### 1.1. Phân biệt action, step và task

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Custom action | Định nghĩa logic tái sử dụng ở backend. | acme:namespace:validate |
| Step | Một lần gọi action trong template, kèm input cụ thể. | Kiểm tra namespace trước khi publish. |
| Task | Một lần thực thi toàn bộ template. | Khởi tạo service orders-api. |
| Action ID | Tên duy nhất dùng để template tham chiếu action. | acme:file:create |
| Action context | Dữ liệu và dịch vụ mà handler nhận khi chạy. | ctx.input, ctx.logger, ctx.workspacePath |

Một action có thể được dùng bởi nhiều template và nhiều step. Step xác định input cụ thể cho một lần gọi; task theo dõi vòng đời thực thi của template.

### 1.2. Custom action không phải HTTP endpoint riêng

Khi tạo custom action, bạn không cần tự viết một REST route để template gọi trực tiếp. Scaffolder quản lý việc tìm action, validate input, gọi handler, lưu trạng thái step và công bố output. Template chỉ tham chiếu action ID trong trường action.

Backstage có endpoint và giao diện để liệt kê action đã đăng ký, nhưng đó là bề mặt quản trị/tài liệu của Scaffolder. Action handler vẫn được thực thi trong task runner của backend.

## 2. Xác định API phù hợp với phiên bản Backstage

Backstage đã thay đổi đáng kể cách tạo và đăng ký custom action. Không nên sao chép nguyên một ví dụ cũ từ blog hoặc repository khác mà chưa kiểm tra các package trong ứng dụng.

### 2.1. Kiểm tra phiên bản package

Trước khi viết code, mở packages/backend/package.json và kiểm tra dependency của:

- @backstage/plugin-scaffolder-backend
- @backstage/plugin-scaffolder-node
- @backstage/backend-plugin-api

Đối chiếu các phiên bản này với changelog Backstage đang dùng. Các package Backstage thường được nâng cấp theo release line; không tự ghép một package Scaffolder mới với các package node/backend cũ.

Có hai câu hỏi cần trả lời:

1. Ứng dụng đã dùng **New Backend System** hay còn dùng backend legacy?
2. Export của scaffolderActionsExtensionPoint trong phiên bản plugin-scaffolder-node nằm ở main entry point hay /alpha?

### 2.2. Các mốc thay đổi quan trọng

| Phiên bản / kiến trúc | Cách tạo action và đăng ký | Điều cần lưu ý |
| --- | --- | --- |
| Backend legacy ở các phiên bản cũ | Action được truyền trong mảng actions khi khởi tạo Scaffolder router bằng createRouter. | Chữ ký phụ thuộc phiên bản cũ; không dùng mẫu này cho Scaffolder 1.40 trở lên. |
| Backend mới, trước Scaffolder 2.0 | Tạo createTemplateAction và đăng ký qua backend module/extension point. | Ở một số release, extension point được import từ @backstage/plugin-scaffolder-node/alpha. |
| Backstage 1.40 / Scaffolder 2.0 trở lên | Dùng native Zod input/output schema và New Backend System. | Các action format legacy, createRouter và createBuiltinActions đã bị loại bỏ. |
| Backstage 1.44 trở lên | Tiếp tục dùng backend module, import extension point từ @backstage/plugin-scaffolder-node. | scaffolderActionsExtensionPoint được chuyển từ export /alpha sang main export. |

Các mốc này giúp chọn đúng import và cách đăng ký. Với ứng dụng đã dùng phiên bản mới, hãy theo API hiện hành thay vì khôi phục cách cũ chỉ vì một ví dụ legacy có vẻ ngắn hơn.

### 2.3. Không trộn hai thế hệ API

Scaffolder 2.0 loại bỏ các action schema cũ khai báo JSON Schema trực tiếp trong createTemplateAction. API hiện hành dùng Zod để mô tả input và output.

Ví dụ định dạng cũ không còn phù hợp với Scaffolder 2.0:

```ts
// Ví dụ legacy để nhận diện, không dùng cho Scaffolder 2.0+
createTemplateAction({
  id: 'legacy:example',
  schema: {
    input: {
      type: 'object',
      required: ['repoUrl'],
      properties: {
        repoUrl: {
          type: 'string',
        },
      },
    },
  },
});
```

Với API hiện hành, schema được định nghĩa bằng Zod:

```ts
import { type z } from 'zod/v3';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

createTemplateAction({
  id: 'acme:repo:inspect',
  schema: {
    input: {
      repoUrl: z => z.string(),
    },
  },
  async handler(ctx) {
    // ctx.input.repoUrl đã được kiểm tra theo schema.
  },
});
```

Nếu ứng dụng còn ở backend legacy trước 1.40, hãy kiểm tra đúng tài liệu của release đó và lập kế hoạch migration. Không dùng đồng thời createRouter, action JSON Schema cũ và module extension point mới trong cùng một ví dụ.

## 3. Tạo scaffolder backend module

Trong New Backend System, custom action được đóng gói và đăng ký qua một **backend module** mở rộng plugin scaffolder. Module dùng extension point của Scaffolder để thêm action vào registry.

### 3.1. Sinh module bằng Backstage CLI

Từ thư mục gốc Backstage repository, chạy:

```bash
yarn backstage-cli new
```

Trong danh sách loại package, chọn:

```text
scaffolder-backend-module
```

Đặt tên module theo quy ước nội bộ, ví dụ acme-actions. CLI tạo cấu trúc package và các file khởi đầu để triển khai module. Giữ nguyên cấu trúc do CLI sinh và đặt action trong thư mục src/actions.

Một cấu trúc package thường gặp:

```text
plugins/
└── scaffolder-backend-module-acme-actions/
    ├── package.json
    ├── README.md
    └── src/
        ├── index.ts
        ├── module.ts
        └── actions/
            └── createFile.ts
```

Tên package, import alias và file được sinh có thể khác tùy lựa chọn CLI. Hãy dùng đúng đường dẫn thực tế trong repository.

### 3.2. Thêm module vào backend

Backend mới khởi tạo bằng createBackend và đăng ký plugin/module qua backend.add. Ví dụ:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@internal/plugin-scaffolder-backend-module-acme-actions'),
);

backend.start();
```

Scaffolder backend cần được cài trong cùng backend deployment với module mở rộng nó. Nếu module chưa được add, action code có thể compile nhưng Scaffolder không biết action ID đó.

### 3.3. Import extension point theo phiên bản

Với phiên bản đã đưa extension point ra main export (Backstage 1.44 trở lên):

```ts
import {
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node';
```

Với các phiên bản trước mốc chuyển export, nếu release đang cài công bố extension point ở alpha:

```ts
import {
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node/alpha';
```

Không đoán đường dẫn import từ phiên bản Backstage tổng thể nếu package thực tế đã được override. Hãy mở TypeScript declaration hoặc kiểm tra export của đúng phiên bản package đang cài.

## 4. Viết custom action bằng createTemplateAction

### 4.1. Cấu trúc action

API hiện hành dùng createTemplateAction từ @backstage/plugin-scaffolder-node:

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { type z } from 'zod/v3';

export const createExampleAction = () =>
  createTemplateAction({
    id: 'acme:example:run',
    description: 'Thực hiện một tác vụ mẫu cho DEVOPS_BACKSTAGE.',
    schema: {
      input: {
        name: z => z.string({ description: 'Tên tài nguyên cần xử lý' }),
      },
      output: {
        resourceName: z => z.string({ description: 'Tên tài nguyên đã xử lý' }),
      },
    },
    async handler(ctx) {
      // Logic thực thi của action.
      ctx.output('resourceName', ctx.input.name);
    },
  });
```

Các phần chính:

- id: ID duy nhất, được dùng trong steps[].action.
- description: giải thích action làm gì; thông tin này xuất hiện trong danh sách action.
- schema.input: định nghĩa và kiểm tra các trường mà template truyền vào.
- schema.output: mô tả dữ liệu mà action công bố qua ctx.output.
- handler: hàm thực hiện tác vụ ở backend.

### 4.2. Đặt action ID có namespace

ID nên có namespace để tránh trùng với action dựng sẵn hoặc action của module khác. Một quy ước dễ đọc là:

```text
<organization>:<domain>:<verb>
```

Ví dụ:

| Action ID | Mục đích |
| --- | --- |
| acme:namespace:validate | Kiểm tra namespace Kubernetes. |
| acme:service:register | Đăng ký service vào hệ thống nội bộ. |
| acme:file:create | Tạo file trong workspace. |
| acme:environment:request | Gửi yêu cầu cấp môi trường. |

Ưu tiên dùng dấu hai chấm để phân tách namespace và dùng camelCase cho từ ghép bên trong action ID. Đồng thời, đặt step ID theo camelCase khi template cần tham chiếu output bằng cú pháp chấm. Step ID có dấu gạch ngang có thể bị bộ phân tích biểu thức hiểu là phép trừ trong biểu thức như steps.my-step.output.value; với ID legacy, dùng bracket notation như steps['my-step'].output.value.

### 4.3. Khai báo input schema bằng Zod

Input schema vừa mô tả hợp đồng cho template author vừa kiểm tra dữ liệu trước khi handler chạy. Ví dụ:

```ts
schema: {
  input: {
    serviceName: z =>
      z.string({
        description: 'Tên service theo quy ước DNS label',
      }).regex(
        /^[a-z][a-z0-9-]{1,38}[a-z0-9]$/,
        'Tên service phải dùng chữ thường, số và dấu gạch ngang',
      ),
    replicas: z =>
      z.number({
        description: 'Số replica mong muốn',
      }).int().min(1).max(10).default(2),
    dryRun: z =>
      z.boolean({
        description: 'Chỉ kiểm tra, không tạo tài nguyên thật',
      }).optional(),
  },
},
```

Các kiểm tra quan trọng:

- Dùng đúng kiểu string/number/boolean/object/array theo dữ liệu action cần.
- Dùng min/max, regex, enum hoặc validation khác để giới hạn giá trị.
- Chỉ đặt default khi giá trị mặc định có ý nghĩa an toàn.
- Đánh dấu optional khi action thật sự hỗ trợ thiếu trường đó.
- Viết description rõ ràng để action dễ được sử dụng từ template.

Không dựa vào việc frontend form đã validate. Action cũng có thể được gọi từ task API hoặc một client tự tạo request; schema ở backend là ranh giới kiểm tra bắt buộc.

### 4.4. Khai báo output schema

Khi action trả dữ liệu để step sau dùng, khai báo schema output:

```ts
schema: {
  input: {
    serviceName: z => z.string(),
  },
  output: {
    resourceId: z => z.string({
      description: 'ID tài nguyên được hệ thống cấp',
    }),
    resourceUrl: z => z.string().url({
      description: 'URL mở tài nguyên',
    }),
  },
},
```

Trong handler, gọi ctx.output cho từng output đã khai báo:

```ts
ctx.output('resourceId', result.id);
ctx.output('resourceUrl', result.url);
```

Template có thể tham chiếu output qua ID của step:

```yaml
steps:
  - id: createEnvironment
    action: acme:environment:request
    input:
      serviceName: orders-api

  - id: report
    action: debug:log
    input:
      message: ${{ steps.createEnvironment.output.resourceUrl }}
```

Output cần là dữ liệu đủ để step tiếp theo dùng. Không trả secret, access token, private key hoặc thông tin nội bộ không cần thiết qua output.

## 5. Context trong action handler

Scaffolder truyền một context object vào handler. Các trường thường dùng:

| Context | Ý nghĩa | Trường hợp sử dụng |
| --- | --- | --- |
| ctx.input | Input đã được xác thực theo schema. | Đọc tên service, nội dung file, cấu hình. |
| ctx.workspacePath | Đường dẫn workspace của task. | Đọc/ghi file scaffold. |
| ctx.baseUrl | URL cơ sở của vị trí template. | Resolve tài nguyên tương đối khi cần. |
| ctx.logger | Logger của action. | Ghi tiến trình và thông tin chẩn đoán. |
| ctx.output | Hàm công bố output. | Trả resource ID hoặc URL. |
| ctx.checkpoint | Hỗ trợ lưu kết quả để action có thể phục hồi an toàn. | Tránh tạo lại tài nguyên khi task recovery. |
| ctx.createTemporaryDirectory | Tạo thư mục tạm cho action. | Lưu file tạm ngoài workspace chính. |
| ctx.metadata | Metadata về template, bao gồm tên template. | Gắn ngữ cảnh template vào log hoặc audit. |

Không tự tạo một context giả trong production. Khi viết unit test, dùng helper test của Scaffolder để tạo mock context phù hợp.

## 6. Ví dụ thực hành: tạo file trong workspace

Ví dụ này tạo action acme:file:create, nhận tên file và nội dung, kiểm tra tên file rồi ghi vào workspace của task. Nó minh họa cách dùng Zod, context, path safety và output.

### 6.1. File src/actions/createFile.ts

```ts
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import fs from 'fs-extra';
import { type z } from 'zod/v3';

export const createFileAction = () =>
  createTemplateAction({
    id: 'acme:file:create',
    description: 'Tạo một file Markdown trong workspace của Scaffolder task.',
    schema: {
      input: {
        fileName: z =>
          z.string({
            description: 'Tên file Markdown cần tạo, ví dụ service-notes.md',
          }).regex(
            /^[a-zA-Z0-9][a-zA-Z0-9._-]*\.md$/,
            'Tên file phải kết thúc bằng .md và không chứa đường dẫn',
          ),
        contents: z =>
          z.string({
            description: 'Nội dung Markdown cần ghi vào file',
          }).max(100000),
      },
      output: {
        fileName: z =>
          z.string({
            description: 'Tên file đã được tạo trong workspace',
          }),
      },
    },
    async handler(ctx) {
      const filePath = resolveSafeChildPath(
        ctx.workspacePath,
        ctx.input.fileName,
      );

      await fs.outputFile(filePath, ctx.input.contents, 'utf8');

      ctx.output('fileName', ctx.input.fileName);
      ctx.logger.info('Created workspace file: ' + ctx.input.fileName);
    },
  });
```

Vì sao ví dụ này dùng hai lớp kiểm soát đường dẫn?

1. Zod regex chỉ cho phép tên file dạng đơn giản kết thúc bằng .md, không nhận dấu phân cách thư mục.
2. resolveSafeChildPath bảo đảm đường dẫn đích nằm trong workspace thay vì cho phép input thoát ra ngoài thư mục task.

Không dùng path.join đơn thuần với input do người dùng kiểm soát rồi ghi file tùy ý. Nếu action cần hỗ trợ thư mục con, hãy validate từng thành phần và tiếp tục resolve đường dẫn an toàn.

### 6.2. Đăng ký action trong module

Với Backstage 1.44 trở lên, file src/module.ts có thể đăng ký action như sau:

```ts
import { createBackendModule } from '@backstage/backend-plugin-api';
import {
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node';
import { createFileAction } from './actions/createFile';

export const acmeScaffolderActionsModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'acme-actions',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
      },
      async init({ scaffolder }) {
        scaffolder.addActions(createFileAction());
      },
    });
  },
});
```

Đảm bảo entry point của package xuất module làm default feature để backend có thể nạp bằng dynamic import:

```ts
export { acmeScaffolderActionsModule as default } from './module';
```

Nếu ứng dụng đang ở release mà extension point còn nằm trong alpha export, thay import thành:

```ts
import {
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node/alpha';
```

Chỉ thay đường dẫn import theo release; cấu trúc module vẫn dùng createBackendModule và addActions.

### 6.3. Thêm module vào backend

Trong packages/backend/src/index.ts:

```ts
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(
  import('@internal/plugin-scaffolder-backend-module-acme-actions'),
);
```

Backend mới đã quản lý các action dựng sẵn của Scaffolder. Module custom chỉ cần đăng ký action bổ sung; không tự gọi createBuiltinActions hoặc tự tạo router thứ hai.

### 6.4. Dùng action trong template

Trong template.yaml:

```yaml
steps:
  - id: createNotes
    name: Tạo ghi chú service
    action: acme:file:create
    input:
      fileName: service-notes.md
      contents: |
        # Service notes

        Service: ${{ parameters.name }}
        Owner: ${{ parameters.owner }}

output:
  text:
    - title: File được tạo
      content: ${{ steps.createNotes.output.fileName }}
```

Tên trong action phải trùng chính xác với id trong code. Các expression output dùng ID của step createNotes, không dùng action ID.

## 7. Đăng ký core services cho action

Một số action cần đọc cấu hình, dùng cache hoặc gọi service dùng chung. Không nên tạo client, đọc environment variable hoặc hard-code URL/credential ở nhiều nơi. Có thể inject core service qua dependency của module rồi truyền dependency vào factory action.

Ví dụ action cần Config và Cache:

```ts
import {
  type CacheService,
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { type Config } from '@backstage/config';
import {
  scaffolderActionsExtensionPoint,
} from '@backstage/plugin-scaffolder-node';
import { createServiceLookupAction } from './actions/serviceLookup';

export const acmeScaffolderActionsModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'acme-actions',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
        config: coreServices.rootConfig,
        cache: coreServices.cache,
      },
      async init({ scaffolder, config, cache }) {
        scaffolder.addActions(
          createServiceLookupAction({ config, cache }),
        );
      },
    });
  },
});
```

Factory action nhận dependency và đóng chúng trong closure:

```ts
import { type CacheService } from '@backstage/backend-plugin-api';
import { type Config } from '@backstage/config';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { type z } from 'zod/v3';

type ServiceLookupDeps = {
  config: Config;
  cache: CacheService;
};

export const createServiceLookupAction = ({
  config,
  cache,
}: ServiceLookupDeps) =>
  createTemplateAction({
    id: 'acme:service:lookup',
    schema: {
      input: {
        serviceName: z => z.string(),
      },
    },
    async handler(ctx) {
      const registryUrl = config.getString('acme.registry.url');
      // Dùng registryUrl và cache để tra cứu service.
      ctx.logger.info('Looking up ' + ctx.input.serviceName);
    },
  });
```

Đoạn code chỉ minh họa cách truyền dependency; phần tra cứu thực tế cần client, timeout, kiểm tra response và xử lý lỗi phù hợp. Import kiểu Config và CacheService từ package tương ứng trong repository.

Không đưa API key vào YAML template hoặc source code. Dùng secret/config store của backend và cấp quyền tối thiểu cho service account mà action sử dụng.

## 8. TemplateExample và tài liệu action

Một custom action nên có ví dụ sử dụng để template author hiểu cách khai báo input. Backstage cho phép đính kèm TemplateExample vào action; các ví dụ này xuất hiện trong trang action documentation của Scaffolder, thường ở /create/actions.

Ví dụ:

```ts
import { type TemplateExample } from '@backstage/plugin-scaffolder-node';
import yaml from 'yaml';

export const examples: TemplateExample[] = [
  {
    description: 'Tạo file Markdown chứa ghi chú service.',
    example: yaml.stringify({
      steps: [
        {
          id: 'createNotes',
          name: 'Create service notes',
          action: 'acme:file:create',
          input: {
            fileName: 'service-notes.md',
            contents: '# Service notes',
          },
        },
      ],
    }),
  },
];
```

Truyền examples vào action:

```ts
return createTemplateAction({
  id: 'acme:file:create',
  description: 'Tạo một file Markdown trong workspace của task.',
  examples,
  schema: {
    input: {
      fileName: z => z.string(),
      contents: z => z.string(),
    },
  },
  async handler(ctx) {
    // Thực hiện tác vụ.
  },
});
```

Ví dụ nên khớp schema thực tế và có thể copy vào template. Nếu action có nhiều chế độ sử dụng, cung cấp nhiều TemplateExample với mô tả ngắn về mục đích của từng cách gọi.

## 9. Thiết kế handler an toàn và đáng tin cậy

Custom action chạy ở backend và có thể có quyền gọi hệ thống ngoài. Vì vậy, chất lượng action không chỉ nằm ở việc code chạy được; nó phải kiểm soát input, side effect, credential và khả năng phục hồi.

### 9.1. Validate ở nhiều lớp

- Zod schema kiểm tra kiểu dữ liệu và ràng buộc đầu vào.
- Handler kiểm tra các quy tắc nghiệp vụ phụ thuộc hệ thống thực tế.
- API đích vẫn phải xác minh credential và quyền thực hiện thao tác.
- Nếu nhận URL hoặc host, chỉ cho phép các destination đã được tin cậy để tránh SSRF.
- Nếu nhận tên file hoặc resource name, chuẩn hóa và giới hạn ký tự trước khi sử dụng.

Schema không thể xác minh mọi điều kiện bên ngoài. Ví dụ, một tên namespace đúng regex vẫn có thể đã tồn tại hoặc nằm ngoài cluster mà người dùng được phép sử dụng.

### 9.2. Xử lý lỗi có ngữ cảnh

Khi action thất bại, Scaffolder ghi nhận lỗi ở step hiện tại và task có thể chuyển sang failed. Thông báo lỗi nên cho biết bước nào thất bại và người vận hành cần kiểm tra điều gì, nhưng không được chứa credential.

Ví dụ:

```ts
if (!response.ok) {
  ctx.logger.error(
    'Registry request failed with HTTP ' + response.status,
  );
  throw new Error(
    'Không thể đăng ký service. Kiểm tra quyền registry và thử lại.',
  );
}
```

Không đưa response body không tin cậy, token hoặc header nhạy cảm vào exception message. Nếu lỗi có thể khắc phục, nêu nguyên nhân đủ cụ thể để người vận hành biết cần kiểm tra credential, quyền, cấu hình hay trạng thái tài nguyên.

### 9.3. Không ghi secret vào log hoặc output

Không log:

- Access token, refresh token, password hoặc private key.
- Toàn bộ object input nếu có thể chứa secret.
- Header Authorization hoặc cookie.
- Response body có thông tin cá nhân hay credential.

Chỉ log ID tài nguyên, trạng thái, thời lượng và thông tin chẩn đoán đã loại bỏ bí mật. Output của action chỉ nên chứa giá trị template thực sự cần dùng, ví dụ resource ID hoặc URL công khai.

### 9.4. Idempotency và task recovery

Một task có thể được phục hồi sau khi worker/backend restart hoặc được retry theo cấu hình. Nếu action tạo repository, namespace hoặc tài nguyên cloud, chạy lại cùng thao tác có thể tạo tài nguyên trùng hoặc ghi đè dữ liệu.

Thiết kế action sao cho cùng một input không tạo side effect lặp ngoài ý muốn:

- Kiểm tra tài nguyên đã tồn tại trước khi tạo.
- Dùng một idempotency key nếu API đích hỗ trợ.
- Lưu lại kết quả thành công bằng ctx.checkpoint khi phù hợp.
- Nếu hành động không thể chạy lặp an toàn, phát hiện trạng thái đã hoàn tất và trả kết quả tương ứng.

Ví dụ dùng checkpoint:

```ts
const createResource = async () => {
  return externalApi.createResource({
    name: ctx.input.resourceName,
  });
};

const result = ctx.checkpoint
  ? await ctx.checkpoint({
      key: 'acme.createResource.v1',
      fn: createResource,
    })
  : await createResource();

ctx.output('resourceId', result.id);
```

Checkpoint có key duy nhất trong phạm vi task. Nếu thay đổi cấu trúc dữ liệu trả về của checkpoint, đổi key hoặc version của key để task recovery không đọc lại dữ liệu cũ với shape không tương thích.

### 9.5. Timeout, retry và giới hạn tài nguyên

Khi action gọi API ngoài:

- Đặt timeout hữu hạn cho request.
- Chỉ retry lỗi tạm thời như 429 hoặc một số lỗi 5xx.
- Tôn trọng Retry-After nếu upstream cung cấp.
- Dùng exponential backoff và giới hạn số lần thử.
- Không retry lỗi xác thực hoặc lỗi validation như thể đó là lỗi mạng.
- Giới hạn kích thước dữ liệu đọc/ghi và thời gian xử lý.

Một action không có timeout có thể giữ worker lâu, khiến task queue bị nghẽn và làm giảm khả năng phục vụ của Scaffolder.

### 9.6. Cẩn trọng khi chạy lệnh hoặc xử lý file

Nếu action cần gọi chương trình bên ngoài:

- Không nối chuỗi input vào shell command.
- Dùng API process có tham số tách biệt thay vì tạo câu lệnh shell động.
- Validate executable, argument và working directory.
- Giới hạn quyền của process và môi trường chạy.
- Không truyền secret qua command line nếu công cụ có thể đọc từ secure environment hoặc stdin.

Với thao tác file, luôn giới hạn đường dẫn trong workspace hoặc thư mục tạm do action quản lý. Không cho template ghi vào thư mục cấu hình hoặc filesystem tùy ý của backend host.

## 10. Kiểm thử custom action

Action cần được kiểm thử độc lập trước khi đưa vào backend dùng chung. Kiểm thử tập trung vào schema, handler, output, lỗi và side effect.

### 10.1. Mock context

Backstage cung cấp createMockActionContext trong package @backstage/plugin-scaffolder-node-test-utils. Ví dụ:

```ts
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import fs from 'fs-extra';
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { createFileAction } from './createFile';

describe('acme:file:create', () => {
  it('creates a Markdown file in the task workspace', async () => {
    const action = createFileAction();
    const ctx = createMockActionContext({
      input: {
        fileName: 'service-notes.md',
        contents: '# Orders API',
      },
    });

    await action.handler(ctx);

    const filePath = resolveSafeChildPath(
      ctx.workspacePath,
      'service-notes.md',
    );

    await expect(fs.readFile(filePath, 'utf8')).resolves.toBe(
      '# Orders API',
    );
    expect(ctx.output).toHaveBeenCalledWith(
      'fileName',
      'service-notes.md',
    );
  });
});
```

Helper tạo mock context và workspace test để handler chạy trong điều kiện gần với Scaffolder. Nếu cần workspace riêng, truyền workspacePath do test tạo vào helper.

### 10.2. Kiểm tra trường hợp lỗi

Nên có test cho:

- File name không hợp lệ bị schema từ chối.
- Nội dung vượt quá giới hạn bị từ chối.
- Workspace không ghi được file.
- API ngoài trả 401/403, 404, 409, 429 hoặc 5xx.
- Timeout hoặc lỗi mạng.
- Output được tạo đúng khi thành công.
- Secret không xuất hiện trong logger, output hoặc exception.

Không chỉ kiểm thử happy path. Các lỗi ở action thường làm task thất bại và có thể để lại tài nguyên một phần.

### 10.3. Kiểm thử TemplateExample

Nếu action công bố examples, hãy xác nhận từng example:

- Dùng action ID đúng.
- Có đủ input bắt buộc.
- Giá trị mẫu khớp schema.
- Có mô tả đúng mục tiêu.
- Không chứa token hoặc dữ liệu thật của tổ chức.

## 11. Đăng ký và xác minh action

Sau khi module được add vào backend và backend khởi động:

1. Mở trang action documentation tại /create/actions.
2. Tìm action ID vừa đăng ký.
3. Kiểm tra description, input/output schema và examples.
4. Dùng một template thử nghiệm để gọi action.
5. Chạy task trong môi trường development hoặc sandbox.
6. Kiểm tra log, output và workspace result.

Nếu action không xuất hiện:

- Kiểm tra module đã được import trong backend entry point chưa.
- Kiểm tra pluginId của module có phải scaffolder không.
- Kiểm tra module đã đăng ký scaffolderActionsExtensionPoint chưa.
- Kiểm tra action ID có trùng với action khác không.
- Kiểm tra backend startup log và lỗi module initialization.
- Kiểm tra import path của extension point đúng phiên bản.

## 12. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Template báo action không tồn tại | Module chưa được add hoặc action chưa đăng ký. | Kiểm tra backend entry point, module ID, plugin ID và extension point. |
| TypeScript không tìm thấy extension point ở main export | Package thuộc release chưa chuyển export khỏi alpha. | Kiểm tra version và import từ /alpha nếu release đó yêu cầu. |
| TypeScript không tìm thấy export /alpha | Phiên bản đã chuyển extension point sang main export. | Import từ @backstage/plugin-scaffolder-node. |
| Action code dùng JSON Schema nhưng compile lỗi | Đang dùng Scaffolder 2.0+ đã loại action schema legacy. | Chuyển schema.input và schema.output sang Zod. |
| Không tìm thấy createRouter hoặc createBuiltinActions | Dùng ví dụ legacy trên Scaffolder 1.40+. | Chuyển sang New Backend System và đăng ký bằng backend module. |
| Action xuất hiện nhưng template báo input invalid | Tên field hoặc kiểu dữ liệu không khớp schema. | So sánh template step input với Zod schema. |
| Step sau không đọc được output | Chưa khai báo output schema hoặc chưa gọi ctx.output. | Khai báo output và công bố giá trị trong handler. |
| Output expression trả undefined | Sai step ID, action ID hoặc tên output. | Dùng steps.<stepId>.output.<field> và kiểm tra log task. |
| Action ghi file ngoài workspace | Dùng input path không an toàn hoặc chỉ dùng path.join. | Validate file name và dùng resolveSafeChildPath. |
| Retry tạo tài nguyên trùng | Action không idempotent hoặc thiếu checkpoint. | Kiểm tra trạng thái tài nguyên, thêm idempotency key/checkpoint. |
| Task treo ở step custom action | Request upstream không timeout hoặc action chờ vô hạn. | Đặt timeout, giới hạn retry và log thời gian gọi. |
| Secret xuất hiện trong log | Handler log toàn bộ input hoặc response. | Loại bỏ secret khỏi log và chỉ ghi metadata đã lọc. |
| Không thấy examples trong action documentation | Chưa truyền examples vào createTemplateAction. | Khai báo TemplateExample và gắn vào action. |

## 13. Bài thực hành: xây dựng action tạo file chuẩn nền tảng

### Đề bài

DEVOPS_BACKSTAGE muốn cung cấp action acme:file:create để các template có thể tạo file ghi chú vận hành trong workspace. Action cần nhận tên file và nội dung, từ chối tên file không hợp lệ, ghi file an toàn và trả tên file đã tạo.

### Bước 1. Kiểm tra phiên bản

- Đọc phiên bản Scaffolder backend và scaffolder node package.
- Xác định backend dùng New Backend System.
- Xác định extension point được import từ main export hay alpha export.
- Xác nhận dự án dùng Zod action schema.

### Bước 2. Viết action

- Dùng createTemplateAction.
- Đặt ID acme:file:create.
- Khai báo fileName và contents trong input schema.
- Giới hạn tên file chỉ là file Markdown, không cho phép đường dẫn tùy ý.
- Dùng resolveSafeChildPath để tạo đường dẫn trong workspace.
- Khai báo output fileName và gọi ctx.output.

### Bước 3. Đăng ký module

- Tạo backend module mở rộng plugin scaffolder.
- Inject scaffolderActionsExtensionPoint.
- Gọi scaffolder.addActions(createFileAction()).
- Add module vào backend entry point.

### Bước 4. Gọi action từ template

Viết một template thử nghiệm có step gọi acme:file:create với file name và nội dung mẫu. Dùng output của action trong output text hoặc step tiếp theo để xác nhận handler trả đúng dữ liệu.

### Bước 5. Kiểm thử và xác minh

- Unit test tạo file trong workspace.
- Unit test tên file không hợp lệ.
- Kiểm tra output được gọi với đúng file name.
- Khởi động backend development và kiểm tra /create/actions.
- Chạy template thử nghiệm và xác nhận task completed.
- Kiểm tra file nằm trong workspace và không có file nào được ghi ra ngoài.

### Tiêu chí hoàn thành

- [ ] Xác định đúng API theo phiên bản Backstage đang cài.
- [ ] Action dùng Zod input/output schema phù hợp.
- [ ] Action ID có namespace và không dùng dấu gạch ngang gây lỗi expression.
- [ ] Handler đọc input từ context và ghi output đúng schema.
- [ ] File được ghi trong workspace bằng đường dẫn an toàn.
- [ ] Action được đăng ký qua backend module/extension point đúng phiên bản.
- [ ] Template gọi đúng action ID và nhận được output.
- [ ] Có unit test cho happy path và input lỗi.
- [ ] Không ghi secret hoặc dữ liệu nhạy cảm vào log/output.

### Câu hỏi tự kiểm tra

**1. Custom action chạy ở frontend hay backend?**

Custom action chạy trong Scaffolder backend task runner. Frontend chỉ thu thập input, hiển thị trạng thái và kết quả.

**2. Vì sao cần kiểm tra phiên bản trước khi import extension point?**

Vì scaffolderActionsExtensionPoint đã được chuyển từ export alpha sang main export ở các release mới. Import sai đường dẫn khiến module không compile.

**3. Từ Scaffolder 2.0, schema action dùng định dạng nào?**

Dùng Zod input/output schema. Action JSON Schema legacy và các API backend cũ đã bị loại bỏ.

**4. Vì sao action cần namespace trong ID?**

Để tránh trùng tên với action dựng sẵn hoặc action của package khác, đồng thời giúp template author nhận diện nguồn cung cấp action.

**5. Khi nào dùng ctx.output?**

Khi action cần trả dữ liệu cho template, ví dụ resource ID, URL hoặc tên file đã tạo. Trường output phải được khai báo trong schema.output.

**6. resolveSafeChildPath giải quyết vấn đề gì?**

Nó bảo đảm đường dẫn đích nằm bên trong thư mục gốc được chỉ định, giúp ngăn input path thoát khỏi workspace. Vẫn cần validate tên file theo yêu cầu nghiệp vụ.

**7. Vì sao action tạo tài nguyên cần idempotency?**

Task có thể được retry hoặc phục hồi. Nếu action không kiểm tra trạng thái hoặc không dùng checkpoint, chạy lại có thể tạo tài nguyên trùng hoặc gây side effect ngoài ý muốn.

## Tài liệu tham khảo

- [Backstage — Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/): CLI scaffolder module, createTemplateAction, Zod schema, context, examples, core services và checkpoints.
- [Backstage — New Backend System](https://backstage.io/docs/plugins/new-backend-system/): backend plugin, module, dependency injection và extension point.
- [Backstage — Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/): cách module sử dụng extension point của plugin.
- [Backstage — Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/): createMockActionContext và kiểm thử custom action.
- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/): cách template gọi action, step input và output.
- [Backstage — Release 1.40.0](https://backstage.io/docs/releases/v1.40.0/): thay đổi Scaffolder 2.0, loại bỏ legacy action formats và API createRouter.
- [Backstage — Release 1.44.0](https://backstage.io/docs/releases/v1.44.0/): chuyển scaffolderActionsExtensionPoint từ alpha export sang main export.

## Kết luận

Custom action mở rộng Scaffolder bằng logic backend có thể tái sử dụng trong nhiều template. Cách triển khai hiện hành dùng createTemplateAction với Zod schema, handler context và output schema; New Backend System đăng ký action qua backend module và Scaffolder extension point. Vì API đã thay đổi qua các release, DEVOPS_BACKSTAGE cần kiểm tra phiên bản package trước khi chọn import, đồng thời thiết kế action với validation, path safety, credential handling, idempotency và unit test để các workflow tự phục vụ vận hành ổn định.
