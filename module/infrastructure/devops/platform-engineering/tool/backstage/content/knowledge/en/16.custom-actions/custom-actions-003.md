# Khai báo schema đầu vào, đầu ra và mô tả action

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của custom action trong Scaffolder và phân biệt action contract với form parameters của Software Template.
2. Khai báo `schema.input` bằng Zod để mô tả kiểu dữ liệu, trường bắt buộc, trường tùy chọn và validation.
3. Khai báo `schema.output` để công bố các giá trị action trả về cho những step tiếp theo.
4. Viết `description` và `examples` giúp người tạo template hiểu đúng cách sử dụng action.
5. Triển khai `handler(ctx)`, đọc `ctx.input`, ghi log và phát hành output bằng `ctx.output`.
6. Đăng ký custom action trong Scaffolder backend module và đưa module vào backend.
7. Kiểm thử schema, handler, output, dry run và các quy tắc permission cần thiết.

> **Ngữ cảnh DEVOPS_BACKSTAGE:** Developer portal kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời tích hợp công cụ DevOps, quản lý danh tính và triển khai an toàn. Custom action là điểm mở rộng để template thực hiện những thao tác đặc thù của tổ chức, chẳng hạn tạo metadata service, yêu cầu môi trường triển khai, đăng ký một hệ thống nội bộ hoặc gọi API nền tảng. Schema rõ ràng giúp các nhóm dùng lại action mà không phải đoán cấu trúc input/output.

## 1. Custom action là hợp đồng giữa template và backend

Software Template mô tả các bước của một quy trình. Mỗi phần tử trong `spec.steps` gọi một action bằng ID và truyền dữ liệu qua `input`:

```yaml
steps:
  - id: writeCatalog
    name: Tạo Catalog descriptor
    action: devops:service:write-catalog
    input:
      componentName: payment-api
      ownerRef: group:default/payments
      lifecycle: production
```

Action có trách nhiệm nhận dữ liệu, kiểm tra và thực hiện công việc. Nó có thể tạo file trong workspace, gọi API bên ngoài, tạo resource hoặc trả về thông tin cho step tiếp theo.

Một custom action được tạo bằng `createTemplateAction`. Cấu hình action mô tả:

| Thành phần | Vai trò |
| --- | --- |
| `id` | Tên duy nhất mà template dùng trong `action` |
| `description` | Mô tả ngắn mục đích của action |
| `schema.input` | Hợp đồng dữ liệu đầu vào |
| `schema.output` | Hợp đồng dữ liệu đầu ra |
| `examples` | Các ví dụ template sử dụng action |
| `handler` | Logic thực thi action |
| `supportsDryRun` | Cho biết action có hỗ trợ mô phỏng hay không |

`schema.input` và `schema.output` là hợp đồng ở backend. Chúng giúp action có kiểu dữ liệu rõ ràng, kiểm tra dữ liệu và cung cấp metadata cho hệ thống Scaffolder. Template có thể dùng output của một step bằng biểu thức `${{ steps.<stepId>.output.<field> }}`.

## 2. Phân biệt template parameters và action schema

Hai lớp schema thường bị nhầm lẫn:

| Nội dung | Template parameters | Custom action schema |
| --- | --- | --- |
| Khai báo ở đâu | `spec.parameters` của Template | `schema.input` và `schema.output` trong TypeScript |
| Mục đích | Thu thập dữ liệu từ người dùng qua form | Quy định dữ liệu action nhận và trả |
| Công nghệ | JSON Schema và UI schema | Zod trong API hiện hành |
| Ai sử dụng | Scaffolder frontend và template workflow | Scaffolder backend, action handler và action documentation |
| Ví dụ | `componentName`, `owner`, `repoUrl` | `componentName`, `ownerRef`, `entityRef`, `catalogInfoPath` |

Ví dụ, form có thể thu thập tên service và owner bằng `spec.parameters`. Một action sau đó nhận hai giá trị này qua `schema.input`, ghi file `catalog-info.yaml` và trả về `entityRef` trong `schema.output`.

Template parameters không thay thế action schema. Ngược lại, action schema không tự tạo form nhập liệu cho người dùng. Cần định nghĩa cả hai lớp và bảo đảm dữ liệu được ánh xạ đúng.

### 2.1. Zod schema trong API hiện hành

Các phiên bản Backstage hiện hành dùng Zod để khai báo input/output của `createTemplateAction`. Ví dụ import type:

```ts
import { type z } from 'zod/v3';
```

Schema được khai báo bằng callback nhận Zod instance:

```ts
schema: {
  input: {
    componentName: z =>
      z.string({ description: 'Tên Component trong Catalog' }),
  },
}
```

Backstage chuyển đổi Zod schema sang JSON Schema để dùng trong hệ thống. Cách này giữ được kiểu dữ liệu TypeScript và giúp metadata của action được công bố nhất quán.

Một số dự án Backstage cũ có thể còn dùng định dạng JSON Schema trực tiếp hoặc API Zod cũ. Hãy đối chiếu phiên bản `@backstage/plugin-scaffolder-node` trong dự án trước khi sao chép ví dụ. API Zod hiện hành và định dạng cũ không nên trộn trong cùng một định nghĩa action.

## 3. Khai báo schema đầu vào

`schema.input` mô tả những giá trị mà handler có thể đọc qua `ctx.input`. Mỗi field cần có tên ổn định, kiểu dữ liệu và mô tả ngắn.

Ví dụ:

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { type z } from 'zod/v3';

export const createValidateServiceAction = () =>
  createTemplateAction({
    id: 'devops:service:validate',
    description: 'Kiểm tra metadata đầu vào của một service mới.',
    schema: {
      input: {
        componentName: z =>
          z
            .string({
              description: 'Tên Component theo quy ước kebab-case.',
            })
            .min(3)
            .max(40)
            .regex(/^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/),

        ownerRef: z =>
          z.string({
            description: 'Entity reference của Group sở hữu, ví dụ group:default/payments.',
          }),

        lifecycle: z =>
          z.enum(['experimental', 'production', 'deprecated']),

        tags: z =>
          z
            .array(z.string())
            .optional(),
      },
      output: {
        componentName: z => z.string(),
        ownerRef: z => z.string(),
        lifecycle: z => z.enum(['experimental', 'production', 'deprecated']),
        tagCount: z => z.number().int(),
      },
    },
    async handler(ctx) {
      const { componentName, ownerRef, lifecycle, tags } = ctx.input;

      ctx.logger.info(
        'Validated service metadata for ' + componentName,
      );

      ctx.output('componentName', componentName);
      ctx.output('ownerRef', ownerRef);
      ctx.output('lifecycle', lifecycle);
      ctx.output('tagCount', tags?.length ?? 0);
    },
  });
```

Trong ví dụ, action nhận ba trường bắt buộc và một trường tùy chọn. Zod định nghĩa kiểu dữ liệu và một số quy tắc kiểm tra ngay ở ranh giới action.

### 3.1. Kiểu dữ liệu thường dùng

| Kiểu | Zod | Trường hợp sử dụng |
| --- | --- | --- |
| String | `z.string()` | Tên, URL, entity reference |
| Number | `z.number()` | Timeout, quota, số lượng |
| Integer | `z.number().int()` | Replica, port, số lần retry |
| Boolean | `z.boolean()` | Bật/tắt tùy chọn |
| Enum | `z.enum([...])` | Lifecycle, môi trường, trạng thái |
| Array | `z.array(z.string())` | Danh sách tag hoặc môi trường |
| Object | `z.object({...})` | Cấu hình có nhiều trường con |

Có thể kết hợp các validator:

```ts
schema: {
  input: {
    serviceName: z =>
      z.string().min(3).max(40).regex(/^[a-z0-9-]+$/),

    replicas: z =>
      z.number().int().min(1).max(10).default(2),

    environment: z =>
      z.enum(['development', 'staging', 'production']),

    description: z =>
      z.string().max(200).optional(),

    labels: z =>
      z.array(z.string()).max(20).optional(),
  },
}
```

### 3.2. Required, optional và default

- Trường không có `optional()` hoặc `default()` thường là trường bắt buộc trong input object.
- `optional()` cho phép trường không được truyền.
- `default(value)` cung cấp giá trị mặc định khi dữ liệu đầu vào là `undefined`.
- `nullable()` cho phép giá trị `null`; điều này khác với bỏ qua trường.

Không dùng `default` để che giấu một trường bắt buộc về mặt nghiệp vụ. Nếu action không thể hoạt động khi thiếu owner hoặc môi trường, hãy để schema yêu cầu field đó và trả lỗi có thể hiểu được.

### 3.3. Validation cấu trúc và validation nghiệp vụ

Zod phù hợp để kiểm tra cấu trúc tĩnh như:

- Chuỗi không rỗng, độ dài và pattern.
- Số nguyên nằm trong khoảng.
- Giá trị thuộc một enum.
- Object có đủ field.
- Array không vượt quá số phần tử cho phép.

Những điều kiện cần tra cứu hệ thống ngoài phải được kiểm tra trong handler hoặc service mà handler gọi, ví dụ:

- Group owner có thực sự tồn tại trong Catalog không?
- Service name đã được dùng trong namespace đó chưa?
- Người chạy template có quyền tạo môi trường production không?
- Repository có thuộc organization được tổ chức phê duyệt không?

Schema hợp lệ chỉ chứng minh dữ liệu có hình dạng phù hợp. Nó không tự chứng minh người dùng được phép thực hiện hành động hoặc tài nguyên bên ngoài tồn tại.

## 4. Khai báo schema đầu ra

`schema.output` mô tả những giá trị mà action phát hành bằng `ctx.output`. Đây là hợp đồng để các step tiếp theo tham chiếu.

Ví dụ:

```ts
schema: {
  input: {
    componentName: z =>
      z.string({ description: 'Tên Component cần đăng ký.' }),
  },
  output: {
    entityRef: z =>
      z.string({ description: 'Entity reference của Component vừa tạo.' }),

    catalogInfoPath: z =>
      z.string({ description: 'Đường dẫn descriptor trong workspace.' }),
  },
},
```

Trong handler:

```ts
ctx.output('entityRef', 'component:default/payment-api');
ctx.output('catalogInfoPath', 'catalog-info.yaml');
```

Tên field truyền vào `ctx.output` phải khớp với key đã khai báo trong `schema.output`. Giá trị thực tế phải phù hợp với kiểu được mô tả.

### 4.1. Dùng output trong step tiếp theo

Nếu step có ID `writeCatalog`, template có thể đọc output bằng:

```yaml
steps:
  - id: writeCatalog
    action: devops:service:write-catalog
    input:
      componentName: payment-api
      ownerRef: group:default/payments
      lifecycle: production

  - id: logResult
    action: debug:log
    input:
      message: ${{ steps.writeCatalog.output.entityRef }}
```

Output schema giúp người viết template biết action có thể trả về những gì. Hãy giữ output ổn định và có tên rõ nghĩa; template không nên phụ thuộc vào một giá trị ngầm mà action không công bố.

Nếu action không cần trả dữ liệu cho step tiếp theo, có thể bỏ `schema.output` và không gọi `ctx.output`. Nếu có output, hãy khai báo đầy đủ những field mà template cần sử dụng.

## 5. Mô tả action và ví dụ sử dụng

### 5.1. Action-level description

Thuộc tính `description` mô tả mục đích tổng quát của action:

```ts
createTemplateAction({
  id: 'devops:service:write-catalog',
  description:
    'Ghi Catalog descriptor cho Component vào workspace của Scaffolder.',
  // schema và handler
});
```

Mô tả action xuất hiện trong danh sách action ở `/create/actions`. Hãy viết một câu ngắn trả lời ba ý:

- Action làm gì?
- Nó tác động tới hệ thống hoặc tài nguyên nào?
- Người viết template nên dùng action trong tình huống nào?

Tránh mô tả chung chung như “Run custom logic” hoặc “Handle service”. Mô tả nên đủ cụ thể để người khác chọn đúng action.

### 5.2. Field-level descriptions

Mô tả của từng field giúp người viết template hiểu input/output:

```ts
schema: {
  input: {
    ownerRef: z =>
      z.string({
        description:
          'Entity reference của Group chịu trách nhiệm, ví dụ group:default/platform-engineering.',
      }),
  },
  output: {
    entityRef: z =>
      z.string({
        description:
          'Entity reference chuẩn của Component được tạo trong Catalog.',
      }),
  },
}
```

Nên mô tả format, đơn vị hoặc ví dụ nếu field có quy ước riêng. Ví dụ, `timeoutSeconds` rõ nghĩa hơn `timeout` vì thể hiện đơn vị.

### 5.3. Template examples

Thuộc tính `examples` cung cấp các ví dụ template sử dụng action. Ví dụ được hiển thị trong trang `/create/actions` để developer có thể tham khảo.

```ts
import yaml from 'yaml';

const examples = [
  {
    description: 'Tạo descriptor cho một backend service.',
    example: yaml.stringify({
      steps: [
        {
          id: 'writeCatalog',
          name: 'Write Catalog descriptor',
          action: 'devops:service:write-catalog',
          input: {
            componentName: 'payment-api',
            ownerRef: 'group:default/payments',
            lifecycle: 'production',
          },
        },
      ],
    }),
  },
];
```

Sau đó truyền `examples` vào `createTemplateAction`:

```ts
return createTemplateAction({
  id: 'devops:service:write-catalog',
  description: 'Ghi Catalog descriptor cho một Component.',
  examples,
  schema: {
    // input và output
  },
  async handler(ctx) {
    // action logic
  },
});
```

Nên cung cấp các ví dụ đại diện cho cách dùng phổ biến, trường tùy chọn và các tổ hợp input hợp lệ. Ví dụ phải chạy được với action đã đăng ký; không đưa input giả định hoặc field chưa có trong schema.

## 6. Viết handler và phát hành output

Handler là nơi thực thi logic của action. Context hiện hành cung cấp một số thông tin thường dùng:

| Context | Mục đích |
| --- | --- |
| `ctx.input` | Input đã được kiểm tra theo schema |
| `ctx.output` | Ghi giá trị output theo schema |
| `ctx.logger` | Ghi log trong quá trình thực thi |
| `ctx.workspacePath` | Đường dẫn workspace của task |
| `ctx.baseUrl` | Vị trí nguồn template |
| `ctx.metadata` | Metadata của template, có tên template |
| `ctx.checkpoint` | Hỗ trợ bỏ qua công việc đã hoàn thành khi task recovery |
| `createTemporaryDirectory` | Tạo thư mục tạm cho dữ liệu trung gian |

Ví dụ action ghi descriptor vào workspace:

```ts
import { resolveSafeChildPath } from '@backstage/backend-plugin-api';
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import fs from 'fs-extra';
import yaml from 'yaml';
import { type z } from 'zod/v3';

export const createServiceCatalogAction = () =>
  createTemplateAction({
    id: 'devops:service:write-catalog',
    description: 'Ghi Catalog descriptor cho một Component vào workspace.',
    schema: {
      input: {
        componentName: z =>
          z
            .string({ description: 'Tên Component theo kebab-case.' })
            .min(3)
            .max(40)
            .regex(/^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/),

        ownerRef: z =>
          z.string({
            description: 'Entity reference của Group sở hữu.',
          }),

        lifecycle: z =>
          z.enum(['experimental', 'production', 'deprecated']),
      },
      output: {
        entityRef: z =>
          z.string({ description: 'Entity reference của Component.' }),

        catalogInfoPath: z =>
          z.string({ description: 'Đường dẫn descriptor đã ghi.' }),
      },
    },
    async handler(ctx) {
      const { componentName, ownerRef, lifecycle } = ctx.input;
      const catalogInfoPath = 'catalog-info.yaml';

      const descriptor = {
        apiVersion: 'backstage.io/v1alpha1',
        kind: 'Component',
        metadata: {
          name: componentName,
        },
        spec: {
          type: 'service',
          lifecycle,
          owner: ownerRef,
        },
      };

      const outputPath = resolveSafeChildPath(
        ctx.workspacePath,
        catalogInfoPath,
      );

      await fs.outputFile(outputPath, yaml.stringify(descriptor), 'utf8');

      const entityRef = 'component:default/' + componentName;

      ctx.output('entityRef', entityRef);
      ctx.output('catalogInfoPath', catalogInfoPath);

      ctx.logger.info('Wrote Catalog descriptor for ' + entityRef);
    },
  });
```

Ví dụ cho thấy một handler hoàn chỉnh:

1. Đọc input đã được schema kiểm tra.
2. Tạo entity descriptor.
3. Dùng `resolveSafeChildPath` để giới hạn file trong workspace.
4. Ghi descriptor vào file.
5. Phát hành output có tên và kiểu đã khai báo.
6. Ghi log kết quả không chứa dữ liệu nhạy cảm.

Trong hệ thống thực tế, nếu action gọi Catalog hoặc API DevOps, hãy inject service/client cần thiết vào factory của action. Không tạo client tùy tiện trong mỗi lần handler chạy nếu client cần cấu hình, connection pooling hoặc quản lý credential.

## 7. Đăng ký custom action trong backend module

Với backend system mới, cách phổ biến là tạo một `scaffolder-backend-module` và đăng ký action qua `scaffolderActionsExtensionPoint`.

Có thể tạo bộ khung bằng Backstage CLI:

```bash
yarn backstage-cli new
```

Chọn `scaffolder-backend-module`, đặt tên package theo quy ước repository và đặt action trong thư mục `src/actions`.

Ví dụ module đăng ký action:

```ts
import { createBackendModule } from '@backstage/backend-plugin-api';
import { scaffolderActionsExtensionPoint } from '@backstage/plugin-scaffolder-node';
import { createServiceCatalogAction } from './actions/createServiceCatalogAction';

export const scaffolderModule = createBackendModule({
  pluginId: 'scaffolder',
  moduleId: 'devops-service-actions',
  register(env) {
    env.registerInit({
      deps: {
        scaffolder: scaffolderActionsExtensionPoint,
      },
      async init({ scaffolder }) {
        scaffolder.addActions(createServiceCatalogAction());
      },
    });
  },
});
```

Thêm module đã tạo vào backend entry point:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@internal/plugin-scaffolder-backend-module-devops'));

backend.start();
```

Tên package trong `import` phải khớp package thực tế được tạo bởi CLI. Đảm bảo backend đã có Scaffolder plugin và module được khởi tạo trong backend deployment.

**Lưu ý tương thích phiên bản:** Trong một số phiên bản cũ, `scaffolderActionsExtensionPoint` được import từ `@backstage/plugin-scaffolder-node/alpha`. Ở các phiên bản mới hơn, extension point đã chuyển sang export chính. Hãy kiểm tra export của package đang cài; không copy import path từ một phiên bản khác mà chưa đối chiếu.

### 7.1. Inject core services

Nếu action cần config, cache hoặc service khác, hãy nhận dependency ở backend module rồi truyền vào factory:

```ts
import { coreServices } from '@backstage/backend-plugin-api';

env.registerInit({
  deps: {
    scaffolder: scaffolderActionsExtensionPoint,
    config: coreServices.rootConfig,
    cache: coreServices.cache,
  },
  async init({ scaffolder, config, cache }) {
    scaffolder.addActions(
      createServiceAction({ config, cache }),
    );
  },
});
```

Cách này giúp tách logic action khỏi cách tạo dependency. Khi kiểm thử, có thể truyền ConfigReader hoặc cache mock vào factory mà không cần khởi động toàn bộ backend.

## 8. Dry run, idempotency và lỗi thực thi

### 8.1. Hỗ trợ dry run

Nếu action có thể mô phỏng mà không tạo side effect thật, khai báo:

```ts
supportsDryRun: true,
```

Trong handler, kiểm tra `ctx.isDryRun` trước khi thực hiện thao tác ghi hoặc gọi API tạo tài nguyên:

```ts
async handler(ctx) {
  if (ctx.isDryRun) {
    ctx.logger.info('Dry run: would create the deployment request');
    return;
  }

  // Thực hiện thao tác thật sau khi dry-run đã được xử lý.
}
```

Chỉ bật `supportsDryRun` khi handler thực sự ngăn side effect trong chế độ mô phỏng. Đặt flag mà vẫn tạo repository, deploy hoặc gọi API ghi dữ liệu sẽ làm dry run gây tác động ngoài dự kiến.

### 8.2. Idempotency và task recovery

Action gọi API ngoài có thể gặp timeout sau khi hệ thống đích đã tạo tài nguyên. Khi Scaffolder retry, nếu action tạo lại cùng tài nguyên thì có thể phát sinh bản ghi trùng.

Giả sử `deploymentClient` đã được inject vào factory của action. `ctx.checkpoint` có thể lưu kết quả của một đoạn công việc đã chạy thành công để task recovery không thực hiện lại đoạn đó:

```ts
const createDeployment = () =>
  deploymentClient.create({
    componentName: ctx.input.componentName,
    environment: ctx.input.environment,
  });

const result = ctx.checkpoint
  ? await ctx.checkpoint({
      key: 'devops.create-deployment.v1',
      fn: createDeployment,
    })
  : await createDeployment();

ctx.output('deploymentId', result.deploymentId);
```

Checkpoint key cần ổn định trong phạm vi task. Khi thay đổi cấu trúc hoặc kiểu dữ liệu kết quả checkpoint, hãy đổi key/version để tránh khôi phục dữ liệu cũ không tương thích. Đây là cơ chế hỗ trợ recovery; action vẫn nên dùng idempotency key hoặc cơ chế chống trùng phù hợp ở hệ thống đích.

### 8.3. Xử lý lỗi

Khi handler không thể hoàn thành công việc, hãy ném lỗi với thông tin đủ để người vận hành hiểu bước nào thất bại:

```ts
if (!deploymentId) {
  throw new Error('Deployment service did not return a deployment ID');
}
```

Thông báo lỗi nên:

- Nêu tài nguyên hoặc thao tác bị lỗi.
- Giải thích điều kiện cần sửa nếu có thể.
- Không chứa access token, secret, password hoặc dữ liệu nhạy cảm.
- Giữ nguyên nguyên nhân kỹ thuật cần thiết cho log nội bộ.
- Không bắt lỗi rồi tiếp tục như thể action đã thành công.

Không phát hành output thành công trước khi thao tác quan trọng hoàn tất. Nếu action thất bại sau khi tạo tài nguyên một phần, cần có chiến lược cleanup hoặc recovery phù hợp.

## 9. Bảo mật và permission cho custom action

Custom action thường có quyền gọi hệ thống bên ngoài, tạo repository hoặc triển khai hạ tầng. Vì vậy, schema tốt cần đi cùng authorization và kiểm tra nghiệp vụ.

### 9.1. Input là dữ liệu không đáng tin cậy

Ngay cả khi template UI có validation, client vẫn có thể gọi Scaffolder API trực tiếp. Handler phải kiểm tra lại các điều kiện quan trọng:

- Entity reference có đúng định dạng và tồn tại không?
- Người dùng có quyền trên Group, Component hoặc environment đích không?
- SCM host, repository hoặc cloud project có thuộc phạm vi cho phép không?
- Các giá trị có thể gây path traversal, command injection hoặc SSRF không?
- Tài nguyên đã tồn tại hay đang được quản lý bởi một workflow khác?

Schema kiểm tra hình dạng dữ liệu. Handler và service được inject chịu trách nhiệm kiểm tra quy tắc nghiệp vụ và quyền.

### 9.2. Permission framework

Scaffolder tích hợp với Backstage permission framework. Có thể dùng `actionExecutePermission` và điều kiện `scaffolderActionConditions.hasActionId` để giới hạn ai được chạy một action nhất định.

Ví dụ, tổ chức có thể giới hạn action tạo production deployment cho nhóm Platform Engineering. Hãy thực thi quyết định này ở permission policy phía backend; ẩn action trong frontend hoặc không đưa nó vào template không phải cơ chế authorization.

Ngoài quyền thực thi action, cần kiểm soát quyền tạo task, xem task, đọc parameters/steps và quyền của hệ thống đích. Quyền chạy một action trong Backstage cũng không tự cấp quyền trong Git, CI/CD hoặc cloud.

### 9.3. Quản lý credential và output

- Dùng credential/service được backend quản lý hoặc secret manager.
- Không yêu cầu developer truyền token dài hạn qua input thông thường.
- Không ghi secret vào `ctx.logger`.
- Không phát hành secret qua `ctx.output`.
- Không ghi secret vào file workspace, Catalog metadata hoặc URL output.
- Chỉ truyền các ID, URL không nhạy cảm hoặc trạng thái cần thiết cho step tiếp theo.

Nếu action cần quyền theo người dùng, hãy dùng cơ chế credentials/auth được thiết kế cho Backstage backend và hệ thống đích. Không tin một trường input như `requestedBy` để xác định người gọi.

## 10. Kiểm thử custom action

Backstage cung cấp package `@backstage/plugin-scaffolder-node-test-utils` với helper `createMockActionContext` để kiểm thử handler.

Ví dụ:

```ts
import { createMockDirectory } from '@backstage/backend-test-utils';
import { createMockActionContext } from '@backstage/plugin-scaffolder-node-test-utils';
import { createServiceCatalogAction } from './createServiceCatalogAction';
import { join } from 'path';
import fs from 'fs-extra';

describe('devops:service:write-catalog', () => {
  const action = createServiceCatalogAction();

  it('writes a descriptor and emits its outputs', async () => {
    const workspacePath = createMockDirectory().resolve('workspace');
    const ctx = createMockActionContext({
      input: {
        componentName: 'payment-api',
        ownerRef: 'group:default/payments',
        lifecycle: 'production',
      },
      workspacePath,
    });

    await action.handler(ctx);

    const descriptor = await fs.readFile(
      join(workspacePath, 'catalog-info.yaml'),
      'utf8',
    );
    expect(descriptor).toContain('name: payment-api');

    expect(ctx.output).toHaveBeenCalledWith(
      'entityRef',
      'component:default/payment-api',
    );

    expect(ctx.output).toHaveBeenCalledWith(
      'catalogInfoPath',
      'catalog-info.yaml',
    );
  });
});
```

Nếu action ghi file trong workspace, có thể truyền `workspacePath` riêng vào mock context hoặc dùng `createMockDirectory` từ `@backstage/backend-test-utils` để tạo workspace tạm.

### 10.1. Ma trận kiểm thử

| Nhóm | Trường hợp | Kết quả mong muốn |
| --- | --- | --- |
| Input hợp lệ | Đủ field và đúng kiểu | Handler chạy thành công |
| Required input | Thiếu field bắt buộc | Schema từ chối trước khi xử lý |
| Type validation | Truyền string thay cho number | Schema từ chối |
| Boundary | Giá trị nhỏ hơn min hoặc lớn hơn max | Schema từ chối |
| Business validation | Owner hoặc project không tồn tại | Handler báo lỗi rõ ràng |
| Output | Handler phát hành output | Key và value khớp schema.output |
| Failure | API bên ngoài lỗi | Task thất bại với thông báo phù hợp |
| Dry run | `ctx.isDryRun` là true | Không tạo side effect thật |
| Recovery | Task được retry | Không tạo trùng tài nguyên |
| Permission | User không có quyền chạy action | Backend permission policy từ chối |

Nên kiểm thử cả handler unit test và một luồng Scaffolder integration để xác minh action được đăng ký, schema hiển thị đúng trong `/create/actions` và template có thể đọc output.

## 11. Lỗi thường gặp khi khai báo action

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Action ID không có namespace | Dễ xung đột với action khác hoặc action built-in | Dùng dạng `provider:entity:verb` |
| Description quá chung chung | Người viết template không hiểu action làm gì | Mô tả mục đích, tài nguyên và use case |
| Thiếu input schema | Input không được công bố rõ và khó kiểm tra | Khai báo từng field cùng kiểu và description |
| Nhầm template parameters với action input | Template gửi sai key hoặc sai kiểu | So khớp `spec.parameters` với `schema.input` |
| Handler đọc field chưa khai báo | TypeScript/schema contract không nhất quán | Bổ sung field vào input schema |
| Gọi ctx.output với key không có trong output schema | Output contract không đầy đủ | Khai báo key trong `schema.output` |
| Output schema không phản ánh handler | Step sau nhận dữ liệu thiếu hoặc sai kiểu | Đồng bộ schema và mọi lệnh ctx.output |
| Chỉ kiểm tra input ở frontend | API trực tiếp có thể gửi dữ liệu không hợp lệ | Validate lại ở backend |
| Bật supportsDryRun nhưng vẫn ghi dữ liệu | Dry run tạo side effect thật | Xử lý `ctx.isDryRun` trước thao tác ghi |
| Action retry tạo tài nguyên trùng | Sinh resource/repository trùng | Dùng idempotency key hoặc checkpoint |
| Log token hoặc secret | Rò rỉ credential qua task log | Redact và không log dữ liệu nhạy cảm |
| Quên đăng ký backend module | Template báo action không tồn tại | Thêm module vào backend entry point |

## 12. Bài thực hành: xây dựng action ghi Catalog descriptor

**Bối cảnh:** DEVOPS_BACKSTAGE cần một action dùng chung để các Software Template ghi descriptor Component theo chuẩn metadata của tổ chức. Action nhận tên Component, owner và lifecycle; ghi file `catalog-info.yaml`; trả về entity reference và đường dẫn file.

**Nhiệm vụ:**

1. Tạo package bằng Backstage CLI với loại `scaffolder-backend-module`.
2. Đặt action ID `devops:service:write-catalog`.
3. Viết action-level description nêu rõ tác dụng của action.
4. Khai báo input schema cho `componentName`, `ownerRef`, `lifecycle` và `tags`.
5. Thêm validation cho tên Component theo kebab-case, lifecycle theo enum và tags theo array.
6. Khai báo output schema cho `entityRef` và `catalogInfoPath`.
7. Viết handler tạo descriptor và ghi vào workspace bằng safe child path.
8. Gọi `ctx.output` cho tất cả output được khai báo.
9. Thêm một TemplateExample có input hợp lệ và đăng ký example vào action.
10. Tạo backend module đăng ký action bằng `scaffolderActionsExtensionPoint`.
11. Viết unit test với `createMockActionContext`, kiểm tra file và output.
12. Thử input thiếu field, tên sai pattern, lifecycle không hợp lệ, lỗi ghi file và permission bị từ chối.
13. Thêm dry-run nếu action cần hỗ trợ mô phỏng và chứng minh không có side effect.
14. Dùng action trong một Software Template và tham chiếu `steps.writeCatalog.output.entityRef`.

Mẫu ghi chép:

```markdown
# Custom action contract

- Action ID: ...
- Description: ...
- Backend module: ...

Input schema:
| Field | Type | Required | Validation | Description |
| --- | --- | --- | --- | --- |
| componentName | string | yes | kebab-case / length | ... |
| ownerRef | string | yes | entity reference | ... |
| lifecycle | enum | yes | allowed values | ... |
| tags | string[] | no | max items | ... |

Output schema:
| Field | Type | Meaning |
| --- | --- | --- |
| entityRef | string | ... |
| catalogInfoPath | string | ... |

Handler:
- Side effect: ...
- Output calls: ...
- Error behavior: ...
- Dry-run behavior: ...

Security and operations:
- Permission rule: ...
- Credentials: ...
- Idempotency: ...
- Logs: ...

Tests:
- Valid input: ...
- Invalid input: ...
- Output contract: ...
- Failure and recovery: ...
```

### Tiêu chí tự đánh giá

- Action ID duy nhất và theo quy ước namespace.
- Description nêu đúng mục đích và cách dùng.
- Input schema mô tả đủ kiểu, required, optional và validation.
- Output schema khớp với các lệnh `ctx.output`.
- Handler không tin input và không để lộ secret.
- Action được đăng ký đúng backend module.
- Có examples và unit test.
- Permission, dry run và idempotency được xử lý theo side effect thực tế.

## 13. Kết nối với các năng lực DEVOPS_BACKSTAGE

Custom actions giúp nối Software Templates với quy trình vận hành nội bộ:

- **Software Catalog:** ghi descriptor, chuẩn hóa metadata và đăng ký entity.
- **Ownership:** xác thực owner reference và áp dụng quy tắc tổ chức.
- **Repository và CI/CD:** tạo repository, cấu hình pipeline hoặc yêu cầu release.
- **Hạ tầng:** tạo môi trường, cấp resource hoặc gửi yêu cầu triển khai.
- **TechDocs:** chuẩn bị metadata và file tài liệu trong skeleton.
- **Bảo mật:** áp dụng permission, credential management, dry run và audit cho các thao tác có side effect.

Schema input/output là hợp đồng công khai giữa action và các template sử dụng nó. Khi hợp đồng được đặt tên rõ, mô tả đầy đủ, kiểm tra đúng kiểu và có ví dụ chạy được, Platform Engineering có thể xây một bộ action dùng lại cho nhiều golden path mà vẫn giữ được khả năng bảo trì và kiểm soát.

## Tài liệu tham khảo

Tài liệu chính thức của Backstage:

- [Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/): `createTemplateAction`, Zod input/output schema, description, examples, handler context, core services và checkpoint.
- [Writing Tests For Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/): `createMockActionContext`, workspace và mock core services.
- [Authorizing Scaffolder tasks, parameters, steps, and actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/): permission cho action, parameters, steps và task.
- [Dry Run Testing](https://backstage.io/docs/features/software-templates/dry-run-testing/): `supportsDryRun`, `ctx.isDryRun` và kiểm thử dry run.
- [New Backend System](https://backstage.io/docs/plugins/new-backend-system/): backend modules và extension points.
- [Backstage v1.37 release notes](https://backstage.io/docs/releases/v1.37.0/): native Zod schemas cho `createTemplateAction`.
