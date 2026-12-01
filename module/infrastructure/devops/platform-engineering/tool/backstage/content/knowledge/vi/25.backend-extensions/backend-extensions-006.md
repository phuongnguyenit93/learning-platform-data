# Thiết kế extension point có giao diện ổn định

## Mục tiêu học tập

Sau bài học thuộc chương **Mở rộng backend**, bạn có thể:

1. Giải thích extension point giải quyết nhu cầu mở rộng backend plugin như thế nào.
2. Phân biệt cấu hình tĩnh, extension point và service trong Backstage backend system.
3. Thiết kế interface công khai nhỏ, rõ trách nhiệm và ít phụ thuộc implementation.
4. Đặt extension point trong package node library để module tích hợp mà không phụ thuộc trực tiếp backend plugin.
5. Đăng ký extension point trong plugin và triển khai backend module sử dụng nó.
6. Chọn mô hình nhiều extension bổ sung hoặc một extension thay thế hành vi mặc định.
7. Quản lý thứ tự khởi tạo, lỗi khởi động và khả năng tương thích của public API.
8. Kiểm thử contract và lập kế hoạch nâng cấp extension point mà không gây breaking change ngoài dự kiến.

Trong mô-đun **DEVOPS_BACKSTAGE**, backend plugin cung cấp chức năng nền cho Software Catalog, TechDocs, Scaffolder, tích hợp CI/CD và các công cụ DevOps. Một số tổ chức cần thay đổi cách plugin thực hiện một phần nghiệp vụ, ví dụ bổ sung nguồn release, chọn nhà cung cấp Kubernetes, thêm Catalog processor hoặc đăng ký Scaffolder action. Extension point cho phép plugin công bố một contract có kiểm soát để backend module tích hợp thêm hành vi. Chất lượng của contract quyết định khả năng mở rộng và mức độ ổn định của plugin qua nhiều phiên bản.

## 1. Extension point là gì?

Extension point là một interface do backend plugin công bố để backend module có thể đăng ký hành vi mở rộng. Plugin quyết định những điểm nào có thể tùy chỉnh và những phương thức nào được phép gọi. Module cung cấp implementation theo contract đó.

Ví dụ:

- Catalog backend công bố extension point để module đăng ký Entity Provider hoặc Processor.
- Scaffolder backend công bố extension point để module đăng ký custom action.
- Kubernetes backend có thể công bố extension point để module cung cấp Cluster Supplier.
- Release backend nội bộ có thể công bố extension point để module thêm provider đọc release từ GitHub, GitLab hoặc hệ thống CI/CD riêng.

Extension point có một reference object tương tự service reference, nhưng có khác biệt quan trọng: plugin sở hữu và đăng ký implementation của extension point; extension point không có factory service riêng. Chỉ module mở rộng đúng plugin mới có thể dùng extension point của plugin đó.

```mermaid
flowchart TB
  subgraph PKG["Release plugin packages"]
    NODE["release-node<br/>Public contract + extension point"]
    PLUGIN["release-backend<br/>Registers extension point"]
  end
  subgraph MODS["Backend modules"]
    M1["GitHub release module"]
    M2["GitLab release module"]
  end
  EP["ReleaseProvidersExtensionPoint"]
  SERVICE["Release service"]
  API["Release HTTP API"]
  NODE --> PLUGIN
  NODE --> M1
  NODE --> M2
  PLUGIN --> EP
  M1 -->|"addProvider"| EP
  M2 -->|"addProvider"| EP
  EP --> SERVICE
  SERVICE --> API
```

Extension point không phải API để hai plugin gọi trực tiếp nhau. Nó là contract mở rộng giữa plugin mục tiêu và các module được cài cùng backend instance. Nếu hai plugin độc lập cần trao đổi dữ liệu, hãy dùng API/service contract phù hợp với kiến trúc backend, thay vì cố dùng extension point làm kênh giao tiếp liên plugin.

## 2. Khi nào dùng cấu hình, service hoặc extension point?

Không phải mọi tùy chỉnh đều cần extension point. Hãy chọn cơ chế đơn giản nhất đáp ứng nhu cầu.

| Cơ chế | Dùng khi | Ví dụ |
| --- | --- | --- |
| Static configuration | Người vận hành chọn giá trị hoặc hành vi trong số các lựa chọn đã biết | Chọn provider github hay gitlab, đặt endpoint, timeout |
| Service | Nhiều plugin cần dùng chung một khả năng runtime có implementation được inject | Logger, database, discovery, catalog client |
| Extension point | Plugin cần cho phép module bổ sung implementation bằng code | Thêm nhiều Scaffolder action, Catalog processor, release provider |
| Backend module | Đóng gói phần mở rộng có thể cài/gỡ độc lập | Module thêm GitHub release provider cho Release plugin |

Tài liệu Backstage khuyến nghị ưu tiên static configuration khi có thể. Cấu hình phù hợp khi plugin chỉ cần lựa chọn giữa những implementation đã được plugin hỗ trợ. Extension point phù hợp khi integrator cần cung cấp implementation tùy chỉnh bằng code mà plugin không thể biết trước.

Ví dụ, nếu Release plugin chỉ cần chọn một trong hai provider đã tích hợp sẵn, có thể cấu hình:

```yaml
release:
  provider: github
  github:
    organization: acme
    timeout: 10s
```

Nếu tổ chức muốn viết provider riêng cho hệ thống release nội bộ, extension point sẽ phù hợp hơn vì plugin cần nhận một object implementation từ module.

## 3. Những nguyên tắc thiết kế contract ổn định

Extension point là public API. Khi module bên ngoài đã phụ thuộc vào interface, thay đổi method hoặc type có thể làm hỏng nhiều package cùng lúc. Hãy thiết kế contract với những nguyên tắc sau.

### Một interface, một trách nhiệm rõ ràng

Đặt tên theo khả năng mà plugin cho phép mở rộng, không theo class implementation nội bộ. Ví dụ **ReleaseProvidersExtensionPoint** diễn đạt đúng mục tiêu; **ReleaseBackendInternals** không nói rõ module được phép làm gì.

Nên công bố nhiều extension point nhỏ khi các nhóm tùy chỉnh có vòng đời khác nhau, thay vì một interface lớn chứa nhiều method không liên quan. Ví dụ có thể tách:

- `release.providers`: đăng ký nguồn release.
- `release.enrichers`: bổ sung metadata cho release.
- `release.retention`: tùy chỉnh chính sách giữ lịch sử.

Không tạo extension point chỉ để bọc một method nội bộ mà không có nhu cầu mở rộng thực tế. Mỗi public contract đều tạo trách nhiệm tương thích lâu dài.

### Chỉ công bố kiểu dữ liệu cần thiết

Contract nên sử dụng interface và DTO ổn định. Tránh export Knex client, database table model, Express router, class nội bộ hoặc dependency container của plugin. Những chi tiết đó buộc module hiểu implementation và làm plugin khó thay đổi.

Ví dụ contract phù hợp:

```ts
export interface ReleaseSummary {
  version: string;
  environment: string;
  deployedAt: string;
  status: 'succeeded' | 'failed' | 'running';
}

export interface ReleaseProvider {
  readonly id: string;
  initialize?(): Promise<void>;
  getLatestRelease(
    entityRef: string,
  ): Promise<ReleaseSummary | undefined>;
}
```

`ReleaseSummary` là DTO mà plugin có thể duy trì qua nhiều implementation. `ReleaseProvider` mô tả đúng hành vi mà module cần cung cấp. Module không cần biết provider dùng REST, GraphQL, database hay SDK nào.

Trong ví dụ này, `initialize` là hook tùy chọn để provider mở kết nối hoặc kiểm tra cấu hình lúc backend khởi động. Plugin phải gọi hook này nếu provider cần khởi tạo và chỉ phục vụ request sau khi bước đó hoàn tất; `getLatestRelease` được gọi khi có truy vấn. Nếu provider giữ tài nguyên, contract cũng cần quy định cách plugin đóng chúng khi shutdown.

### Dùng options object khi contract có thể mở rộng

Nếu một method cần nhiều tham số, ưu tiên options object thay vì danh sách positional arguments:

Đây là biến thể thay thế chữ ký method ở ví dụ trước; không khai báo hai interface trùng tên trong cùng một package.

```ts
export interface ReleaseQueryOptions {
  entityRef: string;
  environment?: string;
  includePrerelease?: boolean;
}

export interface ReleaseProvider {
  readonly id: string;
  initialize?(): Promise<void>;
  getLatestRelease(
    options: ReleaseQueryOptions,
  ): Promise<ReleaseSummary | undefined>;
}
```

Options object giúp bổ sung thuộc tính tùy chọn về sau dễ hơn. Dù vậy, không nên thêm một trường mới rồi âm thầm thay đổi ý nghĩa của trường cũ. Ghi rõ default, nullability, đơn vị thời gian, thứ tự ưu tiên và cách xử lý giá trị không hợp lệ.

### Quy định rõ hành vi khi lỗi

Contract cần mô tả:

- Method có thể trả `undefined` khi không tìm thấy dữ liệu hay phải ném lỗi.
- Lỗi xác thực, lỗi mạng và lỗi dữ liệu được phân biệt như thế nào.
- Provider có được gọi đồng thời không.
- Plugin có timeout hoặc retry hay để provider tự xử lý.
- Kết quả có được cache không và cache key dựa trên dữ liệu nào.
- Nhiều request có thể gọi provider đồng thời hay không và implementation cần bảo đảm reentrant/concurrency-safe ở mức nào.

Không bắt module phụ thuộc vào message lỗi nội bộ hoặc tên class private. Dùng error type/code công khai nếu caller cần xử lý theo loại lỗi.

### Đặt giới hạn và ownership rõ ràng

Contract nên nêu ai chịu trách nhiệm:

- Validate ID và loại bỏ duplicate registration.
- Đóng kết nối hoặc giải phóng tài nguyên của provider.
- Timeout, retry và cancellation.
- Logging và metric.
- Quyền truy cập dữ liệu.
- Thứ tự ưu tiên nếu có nhiều implementation.

Nếu plugin quản lý vòng đời provider, module chỉ đăng ký implementation; plugin chịu trách nhiệm gọi và đóng provider theo contract đã công bố. Không để cả hai phía cùng giả định bên kia sẽ đóng tài nguyên.

## 4. Đặt extension point trong node library package

Plugin extension point nên được export từ node library package, ví dụ `@backstage/plugin-catalog-node`. Điều này cho phép module phụ thuộc vào contract mà không cần phụ thuộc trực tiếp backend plugin package. Cách tổ chức này giảm nguy cơ kéo trùng plugin package và giúp public API được phát triển độc lập với implementation.

Ví dụ cấu trúc:

```text
plugins/
├── release-backend/
│   └── src/
│       └── plugin.ts
├── release-node/
│   └── src/
│       ├── index.ts
│       ├── types.ts
│       └── extensionPoints.ts
└── release-backend-module-github/
    └── src/
        └── module.ts
```

`release-node` chứa contract công khai. Backend plugin và module cùng import package node này. Module không cần import `release-backend` để lấy type hoặc extension point.

### Định nghĩa extension point

File `release-node/src/extensionPoints.ts`:

```ts
import { createExtensionPoint } from '@backstage/backend-plugin-api';
import type { ReleaseProvider } from './types';

export interface ReleaseProvidersExtensionPoint {
  addProvider(provider: ReleaseProvider): void;
}

export const releaseProvidersExtensionPoint =
  createExtensionPoint<ReleaseProvidersExtensionPoint>({
    id: 'release.providers',
  });
```

File `release-node/src/types.ts`:

```ts
export interface ReleaseSummary {
  version: string;
  environment: string;
  deployedAt: string;
  status: 'succeeded' | 'failed' | 'running';
}

export interface ReleaseProvider {
  readonly id: string;
  initialize?(): Promise<void>;
  getLatestRelease(
    entityRef: string,
  ): Promise<ReleaseSummary | undefined>;
}
```

Export public API qua entry point:

```ts
export {
  releaseProvidersExtensionPoint,
  type ReleaseProvidersExtensionPoint,
} from './extensionPoints';

export type {
  ReleaseProvider,
  ReleaseSummary,
} from './types';
```

Tên extension point ID cần ổn định, duy nhất trong phạm vi plugin và phản ánh chức năng, ví dụ `release.providers`. Tránh đặt ID theo tên module đầu tiên vì nhiều module khác nhau có thể cùng sử dụng contract.

## 5. Đăng ký extension point trong backend plugin

Plugin phải đăng ký implementation cho extension point trong callback `register` bằng `env.registerExtensionPoint`. Plugin thường lưu các implementation được module thêm vào một collection, sau đó sử dụng collection trong `init`.

Ví dụ:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import {
  releaseProvidersExtensionPoint,
  type ReleaseProvider,
} from '@internal/plugin-release-node';
import { ReleaseService } from './services/ReleaseService';

export const releasePlugin = createBackendPlugin({
  pluginId: 'release',
  register(env) {
    const providers = new Map<string, ReleaseProvider>();

    env.registerExtensionPoint(
      releaseProvidersExtensionPoint,
      {
        addProvider(provider) {
          if (providers.has(provider.id)) {
            throw new Error(
              'Release provider ID already registered: ' + provider.id,
            );
          }
          providers.set(provider.id, provider);
        },
      },
    );

    env.registerInit({
      deps: {
        logger: coreServices.logger,
      },
      async init({ logger }) {
        const releaseService = new ReleaseService(
          [...providers.values()],
          logger,
        );

        // Đăng ký releaseService với router hoặc service nội bộ của plugin.
      },
    });
  },
});

export default releasePlugin;
```

Một số điểm quan trọng:

1. Extension point được đăng ký trong `register`, trước khi plugin khởi tạo.
2. `addProvider` validate duplicate ID ngay lúc module đăng ký.
3. Plugin đọc danh sách provider trong `init`, sau khi module đã đăng ký xong.
4. Plugin chỉ làm việc với interface `ReleaseProvider`, không cần biết class cụ thể của module.
5. `ReleaseService` là implementation nội bộ; không export class này như một phần của extension contract nếu module không cần dùng.

Trong ví dụ này, plugin quản lý Map và chịu trách nhiệm sử dụng provider. Nếu provider cần khởi tạo bất đồng bộ, contract phải chỉ rõ bước khởi tạo và plugin cần đợi hoàn tất trước khi phục vụ request.

## 6. Viết backend module sử dụng extension point

Module khai báo plugin đích bằng `pluginId`, có `moduleId` riêng và khai báo extension point trong dependency của `registerInit`.

Ví dụ module cung cấp release từ GitHub:

```ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import {
  releaseProvidersExtensionPoint,
} from '@internal/plugin-release-node';
import { GitHubReleaseProvider } from './GitHubReleaseProvider';

export default createBackendModule({
  pluginId: 'release',
  moduleId: 'github-release-provider',
  register(env) {
    env.registerInit({
      deps: {
        release: releaseProvidersExtensionPoint,
        config: coreServices.rootConfig,
        logger: coreServices.logger,
      },
      async init({ release, config, logger }) {
        const provider = new GitHubReleaseProvider({
          config,
          logger,
        });

        release.addProvider(provider);
      },
    });
  },
});
```

Module này:

- Chỉ mở rộng plugin `release`.
- Import extension point và type từ node library package.
- Tạo implementation `GitHubReleaseProvider`.
- Đăng ký provider qua `release.addProvider`.
- Không truy cập Map hoặc class nội bộ của Release plugin.

Trong backend app, cài plugin và module cạnh nhau:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@internal/plugin-release-backend'));
backend.add(import('@internal/plugin-release-backend-module-github'));

backend.start();
```

Module phải được cài trong cùng backend instance với plugin mục tiêu. Một module chỉ mở rộng một plugin; module có thể dùng nhiều extension point do plugin đó công bố. Module không phải cơ chế để một package mở rộng tùy ý nhiều backend plugin khác nhau.

## 7. Thứ tự khởi tạo và giới hạn vòng đời

Backend system khởi tạo tất cả module của một plugin trước khi gọi `init` của plugin đó. Các promise mà module trả về trong `init` phải hoàn tất trước khi plugin bắt đầu `init`. Vì vậy, plugin có thể đọc collection được module đăng ký khi bắt đầu `init`.

Thứ tự tổng quát:

```mermaid
sequenceDiagram
  participant Backend
  participant Plugin as Release plugin
  participant Module as GitHub module
  Backend->>Plugin: register()
  Plugin->>Plugin: registerExtensionPoint()
  Backend->>Module: register()
  Backend->>Module: init()
  Module->>Plugin: release.addProvider(provider)
  Module-->>Backend: init promise resolved
  Backend->>Plugin: init()
  Plugin->>Plugin: Read providers and build service
  Plugin-->>Backend: init promise resolved
```

Sau khi `init` của module đã hoàn tất, module không thể tiếp tục gọi extension point để thay đổi cấu hình khởi tạo. Đây là lý do `addProvider` thường dùng để đăng ký implementation trong startup phase, không phải để cập nhật provider động theo từng HTTP request.

Nếu cần thay đổi implementation khi backend đang chạy, hãy thiết kế runtime service/API riêng với semantics rõ ràng, concurrency control và lifecycle. Đừng giữ extension point như một registry tùy tiện cho phép thay đổi vô hạn sau startup.

### Phân biệt registration với runtime invocation

Extension point thường nhận implementation trong giai đoạn khởi tạo. Plugin sau đó gọi method của provider khi có request:

- Startup: module đăng ký provider.
- Plugin init: plugin xác nhận danh sách provider và tạo service.
- Runtime: service gọi `getLatestRelease(entityRef)`.
- Shutdown: plugin giải phóng tài nguyên nếu contract có quy định provider cần cleanup.

Tách hai giai đoạn này giúp contract dễ kiểm thử và tránh module tự sửa cấu trúc plugin trong lúc request đang chạy.

## 8. Chọn mô hình nhiều module bổ sung hay một module thay thế

Backstage extension point thường phù hợp với hai mô hình.

### Mô hình append-only: nhiều module có thể bổ sung

Ví dụ Scaffolder cho phép nhiều module đăng ký action. Extension point có method `addAction(action)`. Plugin lưu actions trong Map và từ chối ID trùng.

Ưu điểm:

- Có thể cài nhiều module độc lập.
- Gỡ một module thì các implementation của module đó không còn được đăng ký ở lần khởi động tiếp theo.
- Không cần API `removeAction` chỉ để dọn registry trong runtime.
- Plugin có thể validate uniqueness ngay lúc startup.

Đây là mô hình phù hợp cho provider, processor, action, validator hoặc handler có thể tồn tại song song.

### Mô hình singleton: một module thay thế hành vi mặc định

Nếu plugin chỉ nên có một task runner, scheduler hoặc policy implementation, dùng setter như `setTaskRunner`. Plugin từ chối nếu có nhiều module cùng đăng ký:

```ts
export interface TaskRunnerExtensionPoint {
  setTaskRunner(taskRunner: TaskRunner): void;
}

let taskRunner: TaskRunner | undefined;

const implementation: TaskRunnerExtensionPoint = {
  setTaskRunner(next) {
    if (taskRunner) {
      throw new Error('Task runner may only be configured once');
    }
    taskRunner = next;
  },
};
```

Mô hình này rõ ràng hơn việc âm thầm chọn implementation cuối cùng hoặc phụ thuộc thứ tự module. Nếu không có module nào cài, plugin có thể dùng implementation mặc định.

### Chọn mô hình theo nghiệp vụ

| Câu hỏi | Mô hình phù hợp |
| --- | --- |
| Có thể cài nhiều provider cùng lúc không? | Append-only |
| Mỗi module bổ sung một handler có ID riêng? | Append-only |
| Chỉ cho phép một implementation thay thế mặc định? | Singleton setter |
| Có cần ưu tiên hoặc fallback giữa nhiều provider? | Append-only, kèm quy tắc priority rõ ràng |
| Có cần remove/replace trong runtime? | Cần runtime management API riêng, không chỉ extension point startup |

## 9. Factory-based extension point và lỗi khởi động

Ở cách đăng ký đơn giản, plugin cung cấp một implementation chung cho extension point. Trong một số tình huống, plugin muốn gắn lỗi startup với đúng module cung cấp implementation, thay vì chỉ báo plugin mục tiêu không khởi động được.

Backstage hỗ trợ factory-based registration. Factory nhận `ExtensionPointFactoryContext` và tạo implementation riêng cho từng module. Context cung cấp `reportModuleStartupFailure` để plugin báo lỗi thuộc module cụ thể.

Ví dụ rút gọn:

```ts
import type { ExtensionPointFactoryContext } from '@backstage/backend-plugin-api';

type ProviderEntry = {
  provider: ReleaseProvider;
  context: ExtensionPointFactoryContext;
};

const providers: ProviderEntry[] = [];

env.registerExtensionPoint({
  extensionPoint: releaseProvidersExtensionPoint,
  factory: context => ({
    addProvider(provider) {
      providers.push({ provider, context });
    },
  }),
});
```

Khi plugin khởi tạo provider:

```ts
for (const { provider, context } of providers) {
  try {
    await provider.initialize?.();
  } catch (error) {
    context.reportModuleStartupFailure({
      error: new Error('Failed to connect release provider: ' + provider.id),
    });
  }
}
```

Trong implementation thực tế, hãy giữ nguyên nguyên nhân gốc của lỗi khi wrap error, ví dụ dùng `ForwardedError` từ `@backstage/errors`. Factory-based registration hữu ích khi từng module cần được nhận diện riêng trong log/trạng thái startup. Nếu không cần phân biệt nguồn lỗi, cách đăng ký trực tiếp đơn giản hơn.

Không bắt mọi extension point phải dùng factory. Chỉ dùng khi việc quy lỗi và cách cô lập startup failure mang lại giá trị vận hành cụ thể.

## 10. Quản lý phiên bản và thay đổi contract

Extension point là public API và phải có chiến lược versioning. Một khi module bên ngoài đã triển khai interface, thay đổi bắt buộc có thể làm build hoặc runtime của module bị lỗi.

### Những thay đổi thường có thể bổ sung an toàn

Tùy cách contract được định nghĩa và cách caller sử dụng, các thay đổi sau thường ít rủi ro hơn:

- Thêm một extension point mới độc lập.
- Thêm một trường optional vào options object, có default hợp lý.
- Thêm một DTO response mới mà caller cũ không cần sử dụng.
- Thêm method mới vào một interface phụ không bắt buộc với implementation cũ.

Tuy nhiên, ngay cả thay đổi additive cũng cần kiểm tra TypeScript structural typing, runtime validation và cách caller destructure object. Không coi mọi thay đổi “thêm vào” đều tự động tương thích.

### Những thay đổi có nguy cơ breaking

- Đổi tên hoặc xóa method.
- Thay đổi tham số bắt buộc hoặc kiểu trả về.
- Thay đổi semantics của method mà không đổi tên.
- Đổi ID extension point đã được module sử dụng.
- Thêm method bắt buộc vào interface mà module bên ngoài phải implement.
- Đổi thứ tự hoặc quy tắc lựa chọn provider.
- Thay đổi vòng đời, thời điểm gọi hoặc trách nhiệm cleanup.

### Chiến lược khi cần thay đổi breaking

Backstage khuyến nghị deprecate extension point cũ và tạo extension point mới với tên/ID khác. Có thể dùng version suffix như `releaseProvidersV2ExtensionPoint`.

Quy trình đề xuất:

1. Giữ extension point V1 và đánh dấu deprecated trong public API.
2. Tạo V2 với contract mới, không thay đổi semantics của V1.
3. Cho plugin hỗ trợ V1 và V2 trong một giai đoạn chuyển tiếp nếu có thể.
4. Cập nhật module nội bộ và hướng dẫn module bên ngoài chuyển sang V2.
5. Ghi migration guide, changelog và mốc dự kiến loại bỏ V1.
6. Chỉ loại bỏ V1 trong release có breaking change theo chính sách versioning.

Không sửa âm thầm interface V1 rồi kỳ vọng các module sẽ tự cập nhật.

## 11. Public API package và tài liệu contract

Để extension point có thể được dùng an toàn bởi module độc lập, cần quản lý public exports như một API package.

Khuyến nghị:

- Export extension point và type công khai từ node library package.
- Dùng release stage public/alpha phù hợp với độ ổn định của API.
- Không export implementation class, internal registry hoặc database model nếu module không cần.
- Dùng API reports của Backstage để theo dõi thay đổi public API nếu package có cấu hình này.
- Ghi rõ mục đích extension point, lifecycle, duplicate behavior, error behavior và ví dụ module.
- Giữ dependency của node package nhẹ; không kéo toàn bộ backend plugin vào module.
- Đồng bộ version package node library với plugin package theo release policy của workspace.

Một module nên phụ thuộc vào node library package của plugin đích, ví dụ `@backstage/plugin-catalog-node`, thay vì import extension point từ `@backstage/plugin-catalog-backend`. Điều này tránh module có dependency trực tiếp vào implementation package và giảm nguy cơ cài trùng plugin.

## 12. Kiểm thử extension point và module

Contract cần được kiểm thử ở ba lớp:

| Lớp test | Mục tiêu |
| --- | --- |
| Type/API test | Module có thể import public contract và implement interface |
| Plugin unit test | Plugin đăng ký extension point, validate duplicate và dùng implementation đúng |
| Integration test | Backend cài plugin cùng module, startup đúng thứ tự và request dùng provider đã đăng ký |

Các tình huống nên kiểm thử:

- Không cài module nào: plugin dùng default hoặc trả trạng thái “chưa cấu hình” theo thiết kế.
- Cài một module: provider được gọi và kết quả đúng.
- Cài nhiều module: tất cả provider được đăng ký hoặc singleton guard từ chối module thứ hai.
- Hai module đăng ký trùng ID: startup thất bại với thông báo rõ.
- Module init lỗi: lỗi được báo đúng module, đặc biệt khi dùng factory-based extension point.
- Provider trả `undefined`, timeout hoặc lỗi upstream: plugin xử lý theo contract.
- Module và plugin package lệch version: build/test phát hiện incompatibility.
- Plugin shutdown: tài nguyên provider được giải phóng đúng nếu contract yêu cầu.

Backstage có backend test utilities trong `@backstage/backend-test-utils` để tạo backend test, mock services và kiểm thử HTTP endpoints. Có thể dùng chúng để cài plugin và module trong cùng backend test instance thay vì chỉ gọi method của provider trực tiếp.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Module báo không tìm thấy extension point | Sai pluginId, import nhầm node package hoặc plugin mục tiêu chưa được cài | Kiểm tra pluginId, package export và backend registration |
| Module không được gọi | Module không được thêm vào backend hoặc không cùng backend instance | Kiểm tra backend.add và deployment topology |
| Extension point không có implementation | Plugin chưa gọi env.registerExtensionPoint | Kiểm tra callback register của plugin |
| Plugin init không thấy provider | Module chưa đăng ký xong hoặc init không await công việc cần thiết | Kiểm tra module init promise và thứ tự startup |
| Duplicate provider ID | Hai module đăng ký cùng ID | Đổi ID hoặc định nghĩa rõ ownership |
| Module import backend plugin trực tiếp | Package dependency sai tầng | Chuyển contract sang node library package |
| TypeScript báo interface mismatch | Public contract thay đổi hoặc package version lệch | Kiểm tra API report, changelog và version |
| Startup plugin thất bại dù một module lỗi | Lỗi module bị quy về plugin hoặc không dùng factory context | Cân nhắc factory-based extension point và report module startup failure |
| Module tiếp tục gọi extension point sau startup | Nhầm registration API với runtime API | Chuyển phần thay đổi động sang service/API riêng |
| Thêm method mới làm module cũ không build | Thay đổi interface bắt buộc là breaking | Dùng optional method hoặc tạo V2 contract |

## 14. Checklist thiết kế extension point

- [ ] Đã xác nhận nhu cầu không thể giải quyết đơn giản bằng static configuration.
- [ ] Extension point chỉ mở rộng một trách nhiệm rõ ràng.
- [ ] Interface và DTO không lộ implementation nội bộ.
- [ ] Extension point được export từ node library package.
- [ ] ID có namespace theo plugin và ổn định.
- [ ] Quy định rõ append-only hay singleton setter.
- [ ] Có xử lý duplicate ID và xung đột registration.
- [ ] Contract mô tả lifecycle, error, timeout, concurrency và cleanup.
- [ ] Plugin đăng ký extension point trong register.
- [ ] Module dùng đúng pluginId, moduleId và cùng backend instance.
- [ ] Module import node library, không import trực tiếp backend plugin package.
- [ ] Plugin đọc registry sau khi module init hoàn tất.
- [ ] Có factory-based failure reporting nếu cần quy lỗi theo module.
- [ ] Có API report/changelog và chiến lược deprecation/V2.
- [ ] Có unit test, type test và integration test cho các trường hợp registration.

## 15. Bài thực hành

**Bối cảnh:** nhóm Platform phát triển release-backend. Portal cần hỗ trợ nhiều hệ thống phát hành khác nhau: GitHub Releases, GitLab Releases và một hệ thống release nội bộ. Nhóm muốn cho phép cài module riêng theo từng provider mà không sửa code của Release plugin.

**Yêu cầu:**

1. Tạo package release-node chứa ReleaseSummary, ReleaseProvider và releaseProvidersExtensionPoint.
2. Thiết kế interface provider với ID duy nhất và method lấy release theo entity reference.
3. Tạo extension point theo mô hình append-only.
4. Trong Release plugin, đăng ký extension point và lưu provider bằng Map.
5. Validate duplicate provider ID và xây dựng ReleaseService từ danh sách provider sau module initialization.
6. Tạo module GitHub và module GitLab, mỗi module import contract từ release-node.
7. Cài plugin và hai module trong cùng backend instance.
8. Kiểm thử trường hợp không có provider, một provider, nhiều provider và trùng ID.
9. Mô phỏng provider lỗi khi khởi tạo; cân nhắc factory-based extension point để quy lỗi về đúng module.
10. Viết tài liệu public API, quy tắc lifecycle, lỗi và chiến lược tạo V2 khi contract cần breaking change.

**Tiêu chí hoàn thành:** module chỉ phụ thuộc node library; plugin sở hữu registry; provider được đăng ký trước plugin init; duplicate ID bị từ chối; runtime dùng interface công khai; lỗi provider được báo rõ; test xác nhận thứ tự khởi tạo và khả năng tương thích.

## 16. Câu hỏi tự kiểm tra

1. Extension point khác service reference ở điểm nào?
2. Vì sao extension point của plugin nên được export từ node library package?
3. Khi nào nên dùng static configuration thay cho extension point?
4. Vì sao nên có nhiều extension point nhỏ thay vì một interface lớn?
5. env.registerExtensionPoint được gọi ở giai đoạn nào?
6. Vì sao plugin có thể đọc danh sách extension trong init?
7. Backend module phải được cài ở đâu so với plugin mục tiêu?
8. Khi nào nên dùng append-only và khi nào dùng singleton setter?
9. Factory-based extension point giải quyết vấn đề vận hành nào?
10. Nếu cần breaking change, vì sao nên tạo extension point V2 thay vì sửa interface cũ?

**Gợi ý:** extension point là contract do plugin cung cấp và không có factory service như service reference; node package giúp module không phụ thuộc trực tiếp plugin implementation; cấu hình phù hợp với lựa chọn tĩnh; interface nhỏ dễ duy trì; đăng ký trong callback register; module init hoàn tất trước plugin init; module cùng backend instance và chỉ mở rộng một plugin; append-only cho nhiều implementation, singleton cho một implementation; factory context giúp quy lỗi về module; V2 giữ compatibility cho module cũ.

## Tài liệu tham khảo

- [Backstage – Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/) — định nghĩa, đăng ký, factory-based extension points và nguyên tắc thiết kế contract.
- [Backstage – Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/) — module initialization order, extension point dependency và package boundary.
- [Backstage – Backend System](https://backstage.io/docs/backend-system/) — plugin, module, service và backend instance.
- [Backstage – Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/) — cách tạo plugin/module và sử dụng extension point.
- [Backstage – Migrating your Backend Plugin](https://backstage.io/docs/backend-system/building-plugins-and-modules/migrating/) — ví dụ mở rộng plugin bằng extension point và module.
- [Backstage – Release & Versioning Policy](https://backstage.io/docs/overview/versioning-policy/) — package semver, release stage, deprecation và breaking changes.

Extension point là public API của plugin. Hãy đối chiếu tài liệu đúng release Backstage, công bố rõ release stage của API và kiểm thử module thực tế trước khi đưa contract vào production.
