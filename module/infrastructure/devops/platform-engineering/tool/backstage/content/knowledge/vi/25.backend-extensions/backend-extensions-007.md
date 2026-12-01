# Lựa chọn core service dùng sẵn hoặc service riêng theo nhu cầu

> **Chương: Mở rộng backend.** Trong **DEVOPS_BACKSTAGE**, backend plugin cần các năng lực nền như logging, cấu hình, database, authentication, HTTP routing và lập lịch tác vụ. Backstage cung cấp core services để các plugin dùng chung những năng lực này. Khi nghiệp vụ cần một contract riêng, có thể tạo custom service và đăng ký implementation qua dependency injection. Bài này hướng dẫn chọn đúng mức mở rộng, phân biệt custom service với plugin/module extension point, và thiết kế service có thể kiểm thử, thay thế, vận hành an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện core services và chọn service phù hợp với nhu cầu.
2. Phân biệt core service, custom service, plugin, module và extension point.
3. Biết khi nào chỉ cần static configuration hoặc helper class nội bộ.
4. Khai báo service contract bằng TypeScript interface.
5. Tạo ServiceRef bằng createServiceRef và implementation bằng createServiceFactory.
6. Inject service vào backend plugin qua deps và init.
7. Chọn plugin scope hoặc root scope đúng với vòng đời và phạm vi sử dụng.
8. Override core service khi cần thay đổi hành vi toàn backend.
9. Dùng extension point và backend module để mở rộng một plugin cụ thể.
10. Giữ ranh giới giữa các plugin và tránh phụ thuộc trực tiếp vào implementation nội bộ.
11. Kiểm thử plugin và service bằng @backstage/backend-test-utils.
12. Quản lý cấu hình, credentials, lỗi, startup và nâng cấp service.

## 2. Backend service là gì?

Backend service là một contract mà plugin hoặc module yêu cầu để sử dụng một năng lực. Contract mô tả các phương thức mà consumer được phép gọi; implementation thực tế được backend cung cấp khi khởi động.

Backend system dùng dependency injection. Mỗi backend instance đóng vai trò container, quản lý service references, service factories và các dependency giữa chúng.

### 2.1 Ba thành phần của một service

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Service interface | Định nghĩa hành vi consumer được dùng | `DeploymentService.getByEntity()` |
| Service reference | Định danh contract để khai báo dependency | `deploymentServiceRef` |
| Service factory | Tạo implementation và inject dependency | `deploymentServiceFactory` |

Plugin khai báo dependency qua service reference. Khi backend khởi động, framework tìm factory tương ứng, khởi tạo dependency trước rồi truyền implementation vào hàm init.

```mermaid
flowchart TD
  APP["Backend instance / DI container"] --> FACTORY["Service factory"]
  FACTORY --> IMPL["Service implementation"]
  REF["ServiceRef + interface"] --> PLUGIN["Backend plugin"]
  IMPL --> PLUGIN
  CORE["Core services"] --> FACTORY
  CONFIG["Configuration"] --> FACTORY
  PLUGIN --> ROUTE["HTTP route / job / business operation"]
```

### 2.2 Service không đồng nghĩa với mọi class có hậu tố Service

Một class nội bộ có thể được gọi là service theo cách đặt tên của ứng dụng, nhưng chưa chắc cần đăng ký vào Backstage dependency injection.

Chỉ tạo ServiceRef khi có nhu cầu rõ ràng về contract và cách cung cấp implementation, chẳng hạn:

- Nhiều thành phần cần phụ thuộc vào cùng một API nghiệp vụ.
- Muốn thay implementation mà không sửa consumer.
- Muốn inject dependency có thể mock trong test.
- Muốn cho integrator cài factory riêng hoặc override implementation.
- Muốn chia rõ interface công khai và implementation cụ thể.

Nếu một class chỉ phục vụ một route hoặc một plugin và không cần thay thế, có thể giữ nó là class nội bộ rồi inject dependency qua constructor thông thường.

## 3. Core services có sẵn trong Backstage

Core services cung cấp các năng lực dùng chung cho backend plugins và modules. Với backend được tạo bằng createBackend từ @backstage/backend-defaults, các core service cần thiết được đăng ký sẵn. Tham chiếu của chúng được export trong namespace coreServices từ @backstage/backend-plugin-api.

Ví dụ import:

```ts
import { coreServices } from '@backstage/backend-plugin-api';
```

### 3.1 Nhóm cấu hình, logging và vận hành

| Core service | Vai trò | Khi nào dùng |
|---|---|---|
| `rootConfig` | Truy cập cấu hình tĩnh của backend | Đọc URL provider, timeout, feature settings |
| `logger` | Logger gắn ngữ cảnh plugin | Ghi log từ route, service và worker |
| `rootLogger` | Logger cấp backend | Hạ tầng dùng ở root scope |
| `lifecycle` | Hook startup/shutdown của plugin | Đóng client, flush buffer, dọn tài nguyên |
| `rootLifecycle` | Hook vòng đời cấp backend | Tác vụ khởi động hoặc dừng ở root scope |
| `rootHealth` | Health endpoints cho backend | Báo trạng thái health tổng thể |
| `pluginMetadata` | Metadata của plugin hiện tại | Gắn plugin ID vào logic hoặc telemetry |
| `rootInstanceMetadata` | Metadata của backend instance | Phân biệt instance trong môi trường nhiều backend |

`logger` thường là lựa chọn phù hợp cho plugin. Nó giúp log mang theo plugin context. Chỉ dùng `rootLogger` khi một service root-scoped cần logger ở cùng scope.

### 3.2 Nhóm dữ liệu và tác vụ nền

| Core service | Vai trò | Khi nào dùng |
|---|---|---|
| `database` | Truy cập database theo abstraction của Backstage | Lưu dữ liệu plugin, chạy query và migration |
| `cache` | Key-value cache | Cache dữ liệu provider hoặc kết quả tính toán |
| `scheduler` | Lập lịch tác vụ nền phân tán | Đồng bộ Catalog, refresh trạng thái, polling provider |

Dùng `database` để lấy database client theo cách Backstage quản lý, thay vì tự mở connection riêng cho mỗi plugin. Dùng `cache` cho dữ liệu có thể tái tạo và có TTL phù hợp. Với tác vụ nền chạy định kỳ, ưu tiên scheduler thay vì tự tạo `setInterval` trong plugin.

### 3.3 Nhóm HTTP, authentication và identity

| Core service | Vai trò | Khi nào dùng |
|---|---|---|
| `httpRouter` | Đăng ký route của plugin | Tạo REST API cho plugin |
| `rootHttpRouter` | Đăng ký route cho root-scoped services | Endpoint cấp backend, không thuộc riêng một plugin |
| `httpAuth` | Xác thực credentials từ HTTP request | Lấy principal và credentials đáng tin cậy |
| `auth` | Authentication và token credentials | Tạo/kiểm tra token theo auth flow của Backstage |
| `userInfo` | Lấy thông tin user đã xác thực | Đọc user entity ref và identity metadata |
| `discovery` | Tìm base URL của backend plugin khác | Gọi API plugin qua network |

Không tự parse JWT hoặc lấy danh tính bằng cách tin một trường trong request body. Dùng `httpAuth`, `auth` và `userInfo` theo đúng use case. Khi gọi backend plugin khác, dùng `discovery` để tìm endpoint thay vì hardcode URL.

### 3.4 Nhóm authorization và truy cập tài nguyên

| Core service | Vai trò | Khi nào dùng |
|---|---|---|
| `permissions` | Tích hợp Permission Framework | Kiểm tra quyền của caller |
| `permissionsRegistry` | Đăng ký permissions, resource types và rules | Công bố permission do plugin hỗ trợ |
| `auditor` | Ghi audit event | Theo dõi hành động nhạy cảm hoặc thay đổi trạng thái |

Nếu plugin tạo API có side effect, dùng permission framework để kiểm tra quyền trước khi thực hiện hành động. Audit service phù hợp để ghi lại actor, operation và kết quả mà không ghi secret.

### 3.5 Nhóm tích hợp nội dung và service khác

| Core service | Vai trò | Khi nào dùng |
|---|---|---|
| `urlReader` | Đọc nội dung từ nguồn bên ngoài theo integration | Đọc file hoặc metadata từ SCM/source location |
| `tokenManager` | Service token authentication cũ | Không chọn cho thiết kế mới; dùng `auth` |
| `identity` | User authentication API cũ | Không chọn cho thiết kế mới; dùng `auth` và `userInfo` |

Tài liệu Core Services hiện đánh dấu `identity` và `tokenManager` là deprecated. Hãy dùng Auth Service cho authentication và quản lý credentials theo hướng dẫn hiện hành.

### 3.6 API đang ở trạng thái alpha

Một số core services được tài liệu hiện hành đánh dấu Alpha, ví dụ:

- `metrics`: plugin-scoped metrics instrumentation.
- `tracing`: plugin-scoped trace span emission.
- `actions` và `actionsRegistry`: action registry/runtime APIs.

Chỉ dùng các API này khi chấp nhận được mức độ thay đổi của alpha API. Kiểm tra tài liệu và package version đang cài trước khi đưa vào một contract nội bộ lâu dài.

## 4. Quy trình quyết định: dùng core service hay tạo service riêng?

Hãy bắt đầu bằng cách xác định nhu cầu thuộc loại nào.

### 4.1 Ma trận lựa chọn

| Nhu cầu | Lựa chọn nên xem xét trước | Ví dụ |
|---|---|---|
| Logging, config, database, cache, scheduler, auth | Core service | Dùng `coreServices.logger` hoặc `coreServices.database` |
| Chỉ đổi URL, timeout hoặc feature setting | Static configuration | `app-config.yaml` |
| Thêm provider/action/processor vào một plugin hiện có | Extension point + backend module | Thêm Catalog entity provider |
| Một nghiệp vụ riêng cần interface và implementation có thể thay thế | Custom service | `DeploymentService` |
| Cung cấp API độc lập cho consumer hoặc ranh giới triển khai riêng | Backend plugin | Plugin quản lý deployment |
| Logic nhỏ chỉ dùng trong một route | Class/helper nội bộ | Hàm chuyển đổi status |

### 4.2 Cây quyết định

```mermaid
flowchart TD
  START["Có nhu cầu backend mới"] --> CORE{"Core service đã đáp ứng chưa?"}
  CORE -->|"Có"| USECORE["Inject coreServices"]
  CORE -->|"Chỉ cần đổi cấu hình"| CONFIG["Dùng static configuration"]
  CORE -->|"Không"| EXIST{"Đang mở rộng plugin có sẵn?"}
  EXIST -->|"Có"| EXT{"Plugin có extension point?"}
  EXT -->|"Có"| MODULE["Tạo backend module"]
  EXT -->|"Không"| CUSTOMIZE["Đề xuất API extension point hoặc custom plugin"]
  EXIST -->|"Không"| SHARED{"Cần contract nghiệp vụ được inject/thay thế?"}
  SHARED -->|"Có"| SERVICE["Tạo ServiceRef + ServiceFactory"]
  SHARED -->|"Không"| LOCAL["Dùng class/helper nội bộ"]
  SERVICE --> API{"Cần API độc lập hoặc boundary riêng?"}
  API -->|"Có"| PLUGIN["Tạo backend plugin và giao tiếp qua HTTP"]
  API -->|"Không"| DONE["Dùng service trong plugin"]
```

### 4.3 Các câu hỏi cần trả lời trước khi viết code

- Năng lực này đã có trong `coreServices` chưa?
- Đây là cấu hình, hành vi mở rộng của plugin, hay nghiệp vụ mới?
- Consumer là một route trong cùng plugin, một module, hay nhiều plugin?
- Có cần thay implementation theo môi trường hoặc tổ chức không?
- Service có cần state hoặc database riêng không?
- Có cần API contract để consumer ở backend khác gọi không?
- Có cần scale, deploy hoặc phân quyền độc lập không?
- Ai sở hữu interface, versioning và hỗ trợ khi lỗi?

Câu trả lời quyết định nên dùng core service, config, extension point, custom service, helper nội bộ hay backend plugin.

## 5. Khi nào dùng core service?

Dùng core service khi nhu cầu trùng với một năng lực nền tảng đã được Backstage cung cấp.

Ví dụ trong DEVOPS_BACKSTAGE:

- Plugin Catalog đọc cấu hình provider bằng `rootConfig`.
- Backend route ghi log bằng `logger`.
- Plugin deployment dùng `database` để lưu metadata deployment.
- Plugin CI dùng `cache` để cache kết quả truy vấn build.
- Worker đồng bộ trạng thái dùng `scheduler`.
- Route cần xác thực user dùng `httpAuth`.
- Policy enforcement dùng `permissions`.
- Plugin đọc source file dùng `urlReader`.
- Plugin gọi API backend khác dùng `discovery`.

### 5.1 Inject core service trong backend plugin

Ví dụ plugin chỉ cần logger và cấu hình:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
        config: coreServices.rootConfig,
      },
      async init({ logger, config }) {
        const providerUrl = config.getString('deployment.baseUrl');

        logger.info('Deployment plugin initialized', {
          providerUrl,
        });
      },
    });
  },
});
```

Đây là ví dụ minh họa dependency injection. Trong production, chỉ log thông tin cấu hình không nhạy cảm; không ghi token hoặc secret ra log.

### 5.2 Dùng core service đúng scope

Một số service có cặp plugin/root scope:

- `logger` là plugin-scoped, còn `rootLogger` là root-scoped.
- `lifecycle` là plugin-scoped, còn `rootLifecycle` là root-scoped.

Ưu tiên service plugin-scoped cho code thuộc plugin. Service root-scoped dành cho chức năng backend-wide thực sự cần khởi tạo một lần và không phụ thuộc plugin context.

### 5.3 Đừng tự xây lại năng lực framework đã có

Một số ví dụ thường gặp:

- Tạo logger riêng bằng thư viện logging khác trong khi plugin chỉ cần `logger`.
- Tự tạo timer trong mỗi replica để chạy job định kỳ thay vì dùng `scheduler`.
- Tự mở database pool riêng thay vì dùng `database`.
- Hardcode URL của plugin khác thay vì dùng `discovery`.
- Tự đọc token header thay vì dùng `httpAuth` và `auth`.
- Tự xây cache in-memory trong từng instance thay vì dùng `cache`.

Các cách làm này thường gây trùng chức năng, khó kiểm thử hoặc tạo khác biệt giữa các backend replicas.

## 6. Khi nào chỉ cần static configuration?

Nếu integrator chỉ cần thay đổi giá trị hoặc bật/tắt hành vi đã được plugin hỗ trợ, static configuration thường là lựa chọn đơn giản nhất.

Ví dụ:

```yaml
deployment:
  baseUrl: https://deploy.internal.example
  requestTimeoutMs: 5000
  enabled: true
```

Plugin đọc cấu hình qua `coreServices.rootConfig`:

```ts
const baseUrl = config.getString('deployment.baseUrl');
const timeoutMs = config.getNumber('deployment.requestTimeoutMs');
const enabled = config.getOptionalBoolean('deployment.enabled') ?? false;
```

Tên key và kiểu đọc phải khớp schema của plugin. Nếu cấu hình có credential, dùng secret/environment substitution theo quy ước triển khai của Backstage và không đưa giá trị bí mật vào frontend configuration.

Dùng configuration khi cần thay giá trị. Nếu cần thêm logic mới, provider mới hoặc thuật toán tùy chỉnh, hãy xem extension point hoặc custom service.

## 7. Khi nào tạo custom service?

Tạo custom service khi có một contract nghiệp vụ riêng cần được inject, thay implementation hoặc dùng ở nhiều điểm trong backend.

Ví dụ `DeploymentService` có thể:

- Chuẩn hóa trạng thái deployment từ nhiều provider.
- Lấy deployment theo entity ref.
- Trigger deployment theo môi trường được phép.
- Ẩn khác biệt API giữa Argo CD và một deployment provider nội bộ.
- Cung cấp implementation giả lập trong test.

Custom service không cần được tạo chỉ vì một route có vài dòng logic. Nó có giá trị khi contract ổn định hơn implementation và có consumer thực sự.

### 7.1 Thiết kế service interface

Ví dụ package `plugins/deployment-node/src/types.ts`:

```ts
export type DeploymentEnvironment = 'development' | 'staging' | 'production';

export interface DeploymentSummary {
  id: string;
  entityRef: string;
  environment: DeploymentEnvironment;
  status: 'pending' | 'running' | 'succeeded' | 'failed';
  updatedAt: string;
}

export interface DeploymentService {
  getByEntity(options: {
    entityRef: string;
    environment?: DeploymentEnvironment;
  }): Promise<DeploymentSummary[]>;

  trigger(options: {
    entityRef: string;
    environment: DeploymentEnvironment;
    requestedBy: string;
  }): Promise<{ operationId: string }>;
}
```

Interface nên gọn, thể hiện nghiệp vụ mà consumer cần, không phơi bày HTTP client, database table hoặc kiểu dữ liệu riêng của provider.

Các phương thức async với options object giúp dễ mở rộng parameter và có thể trả result object rõ ràng.

### 7.2 Tạo service reference

Tạo `plugins/deployment-node/src/serviceRef.ts`:

```ts
import { createServiceRef } from '@backstage/backend-plugin-api';
import type { DeploymentService } from './types';

export const deploymentServiceRef = createServiceRef<DeploymentService>({
  id: 'deployment.service',
});
```

Service ID phải duy nhất trong backend instance. Quy ước thông dụng là `'<pluginId>.<serviceName>'`.

Mặc định, service ref có scope `plugin`. Điều đó có nghĩa mỗi plugin consumer có implementation instance riêng, được tạo từ factory tương ứng. Không mặc định rằng nhiều plugin sẽ cùng nhận một singleton service instance.

### 7.3 Tạo implementation

Ví dụ `plugins/deployment-backend/src/service/DefaultDeploymentService.ts`:

```ts
import type {
  DeploymentEnvironment,
  DeploymentService,
  DeploymentSummary,
} from '@internal/plugin-deployment-node';

export interface DeploymentApiClient {
  listByEntity(options: {
    entityRef: string;
    environment?: DeploymentEnvironment;
  }): Promise<DeploymentSummary[]>;

  trigger(options: {
    entityRef: string;
    environment: DeploymentEnvironment;
    requestedBy: string;
  }): Promise<{ operationId: string }>;
}

export class DefaultDeploymentService implements DeploymentService {
  constructor(private readonly client: DeploymentApiClient) {}

  getByEntity(options: {
    entityRef: string;
    environment?: DeploymentEnvironment;
  }) {
    return this.client.listByEntity(options);
  }

  trigger(options: {
    entityRef: string;
    environment: DeploymentEnvironment;
    requestedBy: string;
  }) {
    return this.client.trigger(options);
  }
}
```

`DeploymentApiClient` đại diện cho adapter kết nối provider. Implementation của service chỉ điều phối nghiệp vụ và gọi adapter; chi tiết HTTP, retry, serialization và authentication được giữ trong client riêng.

### 7.4 Tạo service factory

Factory chịu trách nhiệm tạo implementation và inject các dependency cần thiết:

```ts
import {
  coreServices,
  createServiceFactory,
} from '@backstage/backend-plugin-api';

import { deploymentServiceRef } from '@internal/plugin-deployment-node';
import { DefaultDeploymentService } from './DefaultDeploymentService';
import { DeploymentApiClientImpl } from './DeploymentApiClientImpl';

export const deploymentServiceFactory = createServiceFactory({
  service: deploymentServiceRef,
  deps: {
    config: coreServices.rootConfig,
    logger: coreServices.logger,
  },
  factory({ config, logger }) {
    const client = new DeploymentApiClientImpl({
      baseUrl: config.getString('deployment.baseUrl'),
      logger,
    });

    return new DefaultDeploymentService(client);
  },
});
```

`service` chỉ ra contract factory cung cấp. `deps` liệt kê các service khác mà factory cần. `factory` nhận các dependency đã được resolve và trả implementation tương thích với interface.

Trong một backend instance, mỗi service ref chỉ có một factory implementation được chọn. Nếu integrator đăng ký factory riêng, factory đó có thể thay implementation mặc định; vì vậy cần thống nhất factory ownership và tránh đăng ký nhiều factory cạnh tranh cho cùng một service.

Nếu việc khởi tạo client cần kết nối hoặc đọc metadata bất đồng bộ, `factory` có thể khai báo `async` và trả về Promise.

### 7.5 Inject custom service vào plugin

Trong backend plugin:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

import { deploymentServiceRef } from '@internal/plugin-deployment-node';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
        deploymentService: deploymentServiceRef,
      },
      async init({ logger, deploymentService }) {
        logger.info('Deployment plugin initialized');

        // Route handler và background task dùng deploymentService.
        // Business logic được đặt trong service implementation.
      },
    });
  },
});
```

Plugin chỉ phụ thuộc vào `DeploymentService` interface. Nó không cần biết implementation đang dùng Argo CD, API nội bộ hay fake service trong test.

### 7.6 Đăng ký factory và plugin vào backend

Trong `packages/backend/src/index.ts`:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(deploymentServiceFactory);
backend.add(deploymentPlugin);

backend.start();
```

Đăng ký factory cung cấp implementation trước khi backend khởi động. Nếu không có factory nào cung cấp service ref và cũng không có default factory, backend không thể resolve dependency đó.

Trong code thực tế, import factory và plugin từ package nội bộ đã build hoặc workspace package tương ứng. Ví dụ trên tập trung vào quan hệ đăng ký.

## 8. Chọn plugin scope hay root scope

Backstage service có hai scope: `plugin` và `root`.

| Scope | Vòng đời | Dependency có thể dùng | Khi phù hợp |
|---|---|---|---|
| `plugin` | Một instance theo plugin context; module của plugin đích dùng service của plugin đó | Root và plugin-scoped services | Service nghiệp vụ hoặc adapter theo plugin |
| `root` | Một instance cho toàn backend instance; luôn được khởi tạo | Chỉ root-scoped services | Năng lực hạ tầng thực sự dùng chung ở backend root |

### 8.1 Plugin scope là mặc định

Ví dụ service ref không khai báo `scope`:

```ts
export const deploymentServiceRef = createServiceRef<DeploymentService>({
  id: 'deployment.service',
});
```

Đây là plugin-scoped service. Nó phù hợp khi implementation phụ thuộc plugin context, cấu hình riêng, logger riêng hoặc credentials của plugin.

### 8.2 Root scope chỉ dành cho backend-wide concern

Nếu thật sự cần một instance dùng chung:

```ts
export const rootDeploymentRegistryRef = createServiceRef<DeploymentRegistry>({
  id: 'deployment.rootRegistry',
  scope: 'root',
});
```

Root service chỉ có thể phụ thuộc vào root-scoped services. Nó được khởi tạo ngay cả khi không có plugin nào yêu cầu. Vì vậy, không nên đặt mọi custom service ở root chỉ để “dùng chung”.

Root-scoped service có thể vô tình trở thành nơi chia sẻ mutable business state giữa các plugin. Backstage khuyến nghị giữ plugin isolation; không dùng root scope để các plugin giao tiếp trực tiếp hoặc chia sẻ state nghiệp vụ trong production.

### 8.3 Service factory có root context

Một plugin-scoped factory có thể dùng `createRootContext` cho facility cần chia sẻ khi khởi tạo các instance, ví dụ connection pool hoặc một client factory dùng chung.

Root context chỉ nhận root-scoped dependencies. Nó không phải cơ chế để chia sẻ trạng thái nghiệp vụ giữa các plugin.

Chỉ áp dụng pattern này khi có lý do đo được về tài nguyên hoặc khởi tạo; nếu không, factory đơn giản sẽ dễ hiểu và vận hành hơn.

## 9. Custom service hay backend plugin?

Hai lựa chọn này phục vụ hai ranh giới khác nhau.

| Tiêu chí | Custom service | Backend plugin |
|---|---|---|
| Vai trò | Cung cấp contract nghiệp vụ/infrastructure cho code backend | Cung cấp một capability/API độc lập |
| Consumer | Plugin hoặc module khai báo ServiceRef dependency | Client gọi API qua network |
| Giao tiếp | Dependency injection trong backend instance | HTTP/network |
| Có route riêng? | Không bắt buộc | Thường có API route hoặc feature endpoint |
| Có thể deploy riêng? | Không độc lập với backend instance chứa factory | Có thể đặt trong backend instance riêng |
| Phù hợp | Reuse logic, adapter hoặc abstraction | Tính năng độc lập, ranh giới security/scaling riêng |

Ví dụ:

- `DeploymentService` dùng trong các route và job của deployment plugin: custom service nội bộ là hợp lý.
- `Deployment backend` cung cấp API mà frontend hoặc backend khác cần gọi: tạo backend plugin.
- Plugin A cần đọc trạng thái của plugin B: gọi API của plugin B qua network, dùng discovery để tìm URL. Không import implementation nội bộ của plugin B rồi gọi trực tiếp.

Backend plugins được thiết kế để hoạt động độc lập và giao tiếp với nhau qua network. Một service không nên trở thành đường vòng để phá ranh giới đó.

## 10. Khi nào dùng extension point và backend module?

Nếu mục tiêu là mở rộng một plugin đã tồn tại, hãy kiểm tra extension point trước khi tạo custom service.

### 10.1 Static config, extension point và service khác nhau

| Cách mở rộng | Dùng khi | Ví dụ |
|---|---|---|
| Static configuration | Thay đổi giá trị hoặc bật/tắt behavior có sẵn | Đặt provider URL |
| Extension point + module | Thêm hành vi vào plugin cụ thể | Thêm Catalog entity provider |
| Custom service | Cần contract có implementation được inject | Deployment lookup service |
| Backend plugin | Cần capability/API độc lập | Deployment API |

Extension point được plugin cung cấp và chỉ module mở rộng plugin đó mới có thể dùng. Nó không có service factory như `ServiceRef`.

### 10.2 Ví dụ extension point cho provider

Plugin có thể công bố extension point để module đăng ký provider:

```ts
import { createExtensionPoint } from '@backstage/backend-plugin-api';

export interface DeploymentProvider {
  getId(): string;
  listDeployments(): Promise<DeploymentSummary[]>;
}

export interface DeploymentProvidersExtensionPoint {
  addProvider(provider: DeploymentProvider): void;
}

export const deploymentProvidersExtensionPoint =
  createExtensionPoint<DeploymentProvidersExtensionPoint>({
    id: 'deployment.providers',
  });
```

Plugin đăng ký implementation của extension point trong `register`:

Đoạn dưới đây minh họa phần đăng ký thay thế trong plugin ở ví dụ này; trong dự án, giữ một plugin instance và gộp extension point vào cùng `register` callback.

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    const providers: DeploymentProvider[] = [];

    env.registerExtensionPoint(
      deploymentProvidersExtensionPoint,
      {
        addProvider(provider) {
          providers.push(provider);
        },
      },
    );

    env.registerInit({
      deps: { logger: coreServices.logger },
      async init({ logger }) {
        logger.info('Installed deployment providers', {
          count: providers.length,
        });

        // Khởi tạo consumer từ danh sách providers đã đăng ký.
      },
    });
  },
});
```

Module có thể thêm provider bằng extension point này:

```ts
import { createBackendModule } from '@backstage/backend-plugin-api';
import { deploymentProvidersExtensionPoint } from '@internal/plugin-deployment-node';

export const githubDeploymentModule = createBackendModule({
  pluginId: 'deployment',
  moduleId: 'github-provider',
  register(env) {
    env.registerInit({
      deps: {
        deployment: deploymentProvidersExtensionPoint,
      },
      async init({ deployment }) {
        deployment.addProvider(new GitHubDeploymentProvider());
      },
    });
  },
});
```

Đây là ví dụ minh họa extension point do plugin tự định nghĩa. Provider class và lifecycle thực tế cần được triển khai theo contract của hệ thống.

### 10.3 Quy tắc của backend module

- Module luôn được cài trong cùng backend instance với plugin mà nó mở rộng.
- Một module chỉ mở rộng một plugin.
- Module giao tiếp với plugin qua extension points mà plugin công bố.
- Module có thể inject core services và các service mà plugin đích cung cấp.
- Module được khởi tạo trước plugin đích để plugin có thể sử dụng các extension đã đăng ký.

Plugin nên export extension point qua node library package để module không cần phụ thuộc trực tiếp vào package plugin runtime.

## 11. Override core service khi nào?

Core service mặc định đã đáp ứng nhu cầu phổ biến. Override chỉ nên thực hiện khi hành vi cần thay đổi trên phạm vi backend và contract hiện tại vẫn phù hợp.

Ví dụ, Backstage cho phép thay đổi cách tạo Root Config Service bằng factory có sẵn:

```ts
import { createBackend } from '@backstage/backend-defaults';
import { rootConfigServiceFactory } from '@backstage/backend-app-api';

const backend = createBackend();

backend.add(
  rootConfigServiceFactory({
    remote: { reloadIntervalSeconds: 60 },
  }),
);
```

Cách này tùy biến việc tải remote configuration mà không phải tự viết lại toàn bộ service.

### 11.1 Khi cần implementation riêng

Có thể đăng ký custom factory cho một core service bằng `createServiceFactory`. Factory phải thực hiện đúng interface và giữ các semantics mà consumer kỳ vọng.

Trước khi override, kiểm tra:

- Thay đổi có cần áp dụng cho toàn backend không?
- Có factory có sẵn hỗ trợ options phù hợp không?
- Có ảnh hưởng plugin khác hoặc module khác không?
- Có giữ behavior về lifecycle, error handling và scope không?
- Có cần compatibility test với toàn bộ backend không?

`PluginMetadataService` là service framework cung cấp và không thể override.

### 11.2 Tránh override để giải quyết một nhu cầu cục bộ

Nếu chỉ deployment plugin cần một behavior riêng, hãy tạo custom service hoặc adapter riêng cho plugin đó. Không thay `coreServices.logger`, `coreServices.database` hoặc `coreServices.auth` trên toàn backend chỉ để phục vụ một use case cục bộ.

## 12. Default factory cho service được export

Nếu package của bạn công bố một service để plugin khác có thể sử dụng, có thể định nghĩa `defaultFactory` trong `createServiceRef`. Khi consumer dùng service mà không đăng ký factory riêng, backend sẽ dùng implementation mặc định.

Ví dụ rút gọn:

```ts
import {
  createServiceFactory,
  createServiceRef,
} from '@backstage/backend-plugin-api';

export const reportServiceRef = createServiceRef<ReportService>({
  id: 'reports.service',
  defaultFactory: async service =>
    createServiceFactory({
      service,
      deps: {},
      factory: () => new DefaultReportService(),
    }),
});
```

Trong callback `defaultFactory`, dùng tham số `service` được truyền vào để tạo factory. Không tham chiếu trực tiếp `reportServiceRef` bên trong callback vì có thể tạo circular reference.

Default factory hữu ích với service public mà consumer cần dùng ngay. Tuy nhiên, tài liệu Backstage cảnh báo dependency version ranges có thể khiến một service package được cài thành nhiều bản, dẫn đến nhiều implementation instance. Nếu service yêu cầu singleton tuyệt đối hoặc shared root context duy nhất, cân nhắc bắt consumer đăng ký factory tường minh thay vì cung cấp default factory.

## 13. Dependency graph và lỗi startup

Backend system khởi tạo service theo dependency graph. Nếu factory phụ thuộc service chưa được đăng ký, backend không thể khởi tạo consumer.

Circular dependencies giữa các service factories cũng không được hỗ trợ.

Ví dụ quan hệ hợp lệ:

```mermaid
flowchart TD
  CONFIG["coreServices.rootConfig"] --> CLIENT["DeploymentApiClient"]
  LOGGER["coreServices.logger"] --> CLIENT
  CLIENT --> SERVICE["DeploymentServiceFactory"]
  SERVICE --> PLUGIN["Deployment Plugin"]
```

Quan hệ không hợp lệ thường xuất hiện khi:

- Service A phụ thuộc Service B.
- Service B lại phụ thuộc Service A.
- Plugin A inject service chưa có factory.
- Factory yêu cầu plugin-scoped service trong khi chính factory đang ở root scope.
- Module phụ thuộc extension point của plugin khác.

Khi backend khởi động thất bại, đọc lỗi dependency resolution trước khi điều chỉnh business logic. Đừng chữa lỗi bằng cách tạo thêm factory trùng ID hoặc đăng ký nhiều implementation cho cùng một singleton service.

## 14. Bảo mật và cấu hình service

Custom service thường là nơi gọi provider, database hoặc API nội bộ. Cần thiết kế rõ ranh giới dữ liệu và credentials.

### 14.1 Không đưa secret vào service interface

Interface nên nhận business input như `entityRef`, `environment` hoặc `operationId`. Credential nên được inject qua auth/client abstraction, không truyền token tùy ý từ frontend.

Không log API token, OAuth secret, private key, Authorization header, raw configuration chứa secret hoặc response provider có thông tin nhạy cảm.

### 14.2 Dùng quyền tối thiểu

- Mỗi provider integration nên dùng service account phù hợp.
- Tách credentials theo môi trường nếu quyền khác nhau.
- Chỉ cấp quyền đọc hoặc thao tác mà service thực sự cần.
- Có cơ chế rotate và revoke.
- Không dùng shared admin token cho mọi plugin nếu có thể giới hạn quyền.

### 14.3 Giữ tenant và plugin context

Nếu service đọc dữ liệu theo tenant, namespace hoặc entity owner, validate scope ở backend. Không tin tenant ID hoặc owner ref do client gửi nếu chưa đối chiếu với resource và caller identity.

Nếu service được dùng từ nhiều plugin, contract phải nêu rõ caller context, resource scope và permission responsibility. Đừng dựa vào việc mọi consumer đều có cùng quyền.

### 14.4 Xử lý lỗi provider

Service cần chuẩn hóa lỗi provider thành kết quả hoặc exception có ý nghĩa với consumer:

- Timeout và network unavailable.
- Authentication/authorization failure từ provider.
- Resource not found.
- Rate limit.
- Conflict hoặc trạng thái không hợp lệ.
- Provider response không đúng schema.

Không trả raw upstream error có thể lộ URL nội bộ, header hoặc token. Ghi correlation ID để truy vết giữa Backstage và provider.

## 15. Kiểm thử custom service và plugin

Backstage cung cấp `@backstage/backend-test-utils` để kiểm thử backend plugins, modules và service factories.

### 15.1 Dùng mock core services

`mockServices` cung cấp factory và mock cho nhiều core services. Có thể truyền mock vào `startTestBackend` để kiểm tra plugin thực sự sử dụng dependency như mong muốn.

Ví dụ:

```ts
import {
  mockServices,
  startTestBackend,
} from '@backstage/backend-test-utils';
import { createServiceFactory } from '@backstage/backend-plugin-api';
import { deploymentServiceRef } from '@internal/plugin-deployment-node';
import { deploymentPlugin } from './plugin';

const testDeploymentServiceFactory = createServiceFactory({
  service: deploymentServiceRef,
  deps: {},
  factory: () => ({
    getByEntity: async () => [],
    trigger: async () => ({ operationId: 'test-operation' }),
  }),
});

it('starts with test configuration', async () => {
  const { server } = await startTestBackend({
    features: [
      deploymentPlugin(),
      testDeploymentServiceFactory,
      mockServices.rootConfig.factory({
        data: {
          deployment: {
            baseUrl: 'http://deployment.test',
          },
        },
      }),
      mockServices.logger.factory(),
    ],
  });

  expect(server).toBeDefined();
});
```

Ví dụ giả định plugin đăng ký route health tương ứng. Trong test thực tế, dùng route và payload của plugin đang xây dựng.

### 15.2 Test service implementation độc lập

Với `DeploymentService`, kiểm tra:

- Chuẩn hóa status từ provider.
- Entity ref không hợp lệ.
- Provider timeout hoặc rate limit.
- Trigger thành công và thất bại.
- Idempotency khi request được gửi lại.
- Không ghi secret vào log.
- Không trả raw provider response ra API.

### 15.3 Test dependency injection

Kiểm tra plugin khởi động khi có factory, báo lỗi rõ ràng khi thiếu factory bắt buộc, factory nhận đúng config/logger/client, override factory thay implementation như mong muốn, không có circular dependency, service scope tạo instance đúng phạm vi và module được khởi tạo trước plugin đích.

### 15.4 Mock HTTP integration bằng MSW

Nếu service gọi HTTP provider, có thể dùng MSW để intercept request thật của client và trả response giả. Cách này kiểm tra URL, method, headers, payload và error mapping mà không gọi nhầm hệ thống production.

## 16. Vận hành và nâng cấp service

Service contract là API mà consumer phụ thuộc. Khi thay đổi interface, cần xem xét tác động đến mọi plugin và module đang dùng service đó.

### 16.1 Versioning contract

- Ưu tiên options object thay vì thêm nhiều positional parameters.
- Trả result object có kiểu rõ ràng.
- Giữ interface nhỏ và tập trung.
- Thêm method mới theo cách tương thích khi có thể.
- Khi cần breaking change, có thể tạo contract/ref mới và migration path.
- Export interface và service ref từ package node/library phù hợp.

### 16.2 Quản lý tài nguyên

Service có thể sở hữu HTTP client, connection pool hoặc background resource. Dùng lifecycle hooks phù hợp để đóng tài nguyên khi plugin/backend shutdown.

Không tạo một client hoặc timer mới cho mỗi request nếu có thể tái sử dụng an toàn theo scope. Đồng thời, không lưu mutable business state trong process memory nếu backend có nhiều replica.

### 16.3 Theo dõi service

Ghi log có cấu trúc, correlation ID, provider name và operation. Theo dõi latency, error rate, timeout, provider rate limits, database pool saturation, cache hit/miss và background job failures.

Metrics/tracing APIs có trạng thái alpha trong tài liệu hiện hành; kiểm tra version và readiness trước khi dùng làm nền tảng telemetry lâu dài.

## 17. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Backend không resolve service | Chưa đăng ký factory và không có default factory | Đăng ký factory trong backend instance |
| Service dependency không khởi tạo | Dependency chưa được cung cấp | Kiểm tra `deps` và factory tương ứng |
| Backend báo circular dependency | Service A và B phụ thuộc lẫn nhau | Tách contract hoặc đảo chiều dependency |
| Consumer nhận instance khác dự kiến | Service ref plugin-scoped tạo instance riêng | Kiểm tra scope và số consumer |
| State bị chia sẻ ngoài dự kiến | Dùng root scope hoặc root context sai mục đích | Giữ plugin scope và không chia sẻ business state |
| Custom service bị dùng thay cho plugin API | Dùng DI để gọi trực tiếp implementation plugin khác | Expose API và gọi qua network/discovery |
| Module không được khởi tạo | Module target sai plugin hoặc plugin đích không có mặt | Cài module cùng backend instance với plugin đích |
| Extension point không resolve | Plugin chưa đăng ký extension point hoặc ID không khớp | Kiểm tra contract và `registerExtensionPoint` |
| Config key không có giá trị | Sai path hoặc thiếu config schema/value | Đối chiếu key và `rootConfig` |
| Test gọi ra provider thật | HTTP request chưa được mock | Dùng MSW và reject request không có handler |
| Override core service ảnh hưởng plugin khác | Thay implementation ở phạm vi toàn backend | Chỉ override khi thay đổi là cross-cutting |
| Service factory tạo nhiều instance | Default factory và package versions khác nhau | Đánh giá singleton assumption và factory registration |
| Plugin shutdown không đóng client | Thiếu lifecycle cleanup | Đăng ký shutdown hook và đóng tài nguyên |
| Core service deprecated | Dùng API cũ như `identity` hoặc `tokenManager` | Chuyển sang `auth` và `userInfo` phù hợp |

## 18. Bài thực hành: chọn core service hay custom service cho Deployment

### Bối cảnh

DEVOPS_BACKSTAGE cần hiển thị deployment status của Component và cho phép service owner trigger staging deployment. Provider bên ngoài là một deployment API nội bộ. Plugin cần đọc cấu hình, ghi log, gọi provider, lưu operation metadata và chạy một tác vụ refresh định kỳ.

### Phần A — Phân loại nhu cầu

| Nhu cầu | Lựa chọn |
|---|---|
| Đọc provider base URL | `coreServices.rootConfig` |
| Ghi log | `coreServices.logger` |
| Lưu operation metadata | `coreServices.database` |
| Cache trạng thái provider | `coreServices.cache` |
| Refresh định kỳ | `coreServices.scheduler` |
| Xác thực request user | `coreServices.httpAuth` |
| Kiểm tra quyền trigger | `coreServices.permissions` |
| Gọi deployment API | Custom `DeploymentApiClient` |
| Chuẩn hóa nghiệp vụ deployment | Custom `DeploymentService` |

### Phần B — Xây dựng custom service

1. Tạo `DeploymentService` interface trong package node.
2. Tạo `deploymentServiceRef`.
3. Viết `DefaultDeploymentService` sử dụng provider client.
4. Tạo `deploymentServiceFactory` inject config và logger.
5. Inject service ref vào deployment backend plugin.
6. Đăng ký factory và plugin trong backend entry point.

### Phần C — Xây dựng route

1. Tạo route đọc deployment theo entity ref.
2. Validate entity ref và environment.
3. Gọi `deploymentService.getByEntity`.
4. Dùng permission framework nếu dữ liệu bị giới hạn theo owner hoặc team.
5. Không trả provider credential hoặc raw response về frontend.

### Phần D — Xây dựng trigger flow

1. Tạo endpoint trigger staging.
2. Xác thực caller bằng `httpAuth`.
3. Kiểm tra `deployment.trigger` permission.
4. Lấy actor từ trusted user context.
5. Gọi `deploymentService.trigger`.
6. Lưu operation ID và trạng thái bằng database service.
7. Trả HTTP 202 và operation ID.
8. Dùng scheduler để refresh trạng thái theo policy vận hành.

### Phần E — Kiểm thử và quyết định mở rộng

1. Mock `rootConfig` và `logger` trong `startTestBackend`.
2. Mock HTTP provider bằng MSW.
3. Test timeout, 401, 403, 404 và rate limit.
4. Test permission DENY không trigger provider.
5. Test service factory và dependency resolution.
6. Nếu cần thêm provider mới cho cùng plugin, đánh giá extension point và module.
7. Nếu một hệ thống khác cần truy cập deployment capability, cân nhắc backend API qua network.

### Tiêu chí hoàn thành

- Nhận diện đúng core services cho config, logging, database, cache, scheduler, auth và permission.
- Biết khi nào static configuration là đủ.
- Phân biệt custom service với backend plugin.
- Định nghĩa service interface và ServiceRef.
- Tạo service factory và inject core dependencies.
- Chọn plugin scope/root scope hợp lý.
- Biết khi nào dùng extension point và module.
- Giữ plugin isolation và gọi API qua network khi cần.
- Kiểm thử bằng mock core services và HTTP stubs.
- Có kế hoạch xử lý secret, lifecycle, lỗi và nâng cấp contract.

### Câu hỏi tự kiểm tra

1. Core service là gì và được truy cập qua object nào?
2. Vì sao nên dùng `coreServices.database` thay vì tự mở database connection?
3. Khi nào static configuration đủ đáp ứng nhu cầu?
4. `ServiceRef` và service factory khác nhau ở vai trò nào?
5. Vì sao service interface nên nhỏ và dùng options object?
6. Service scope `plugin` khác `root` ở đâu?
7. Vì sao root-scoped service chỉ được phụ thuộc root-scoped services?
8. Khi nào nên tạo backend plugin thay vì custom service?
9. Extension point khác service reference ở điểm nào?
10. Vì sao backend module phải cài cùng plugin đích?
11. Vì sao không dùng custom service để gọi trực tiếp implementation của plugin khác?
12. `startTestBackend` và `mockServices` hỗ trợ kiểm thử ra sao?

## 19. Tài liệu tham khảo

- [Backstage — Backend Services](https://backstage.io/docs/backend-system/architecture/services/)
- [Backstage — Core Backend Service APIs](https://backstage.io/docs/backend-system/core-services/)
- [Backstage — Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/)
- [Backstage — Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/)
- [Backstage — Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/)
- [Backstage — Building Backends and Custom Service Implementations](https://backstage.io/docs/backend-system/building-backends/)
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — Core Service APIs](https://backstage.io/api/stable/modules/_backstage_backend-plugin-api.index.coreServices.html)
- [Backstage — createServiceRef API](https://backstage.io/api/stable/functions/_backstage_backend-plugin-api.index.createServiceRef.html)

> **Lưu ý phiên bản:** Core service list, API status và package exports có thể thay đổi theo release. Tài liệu hiện hành đánh dấu `identity` và `tokenManager` deprecated; `metrics`, `tracing` và một số Actions APIs ở trạng thái alpha. Kiểm tra API docs và package version đang dùng trước khi triển khai. Bài này tập trung vào lựa chọn và thiết kế service; chưa thực hiện vòng Content QA chuyên môn.

