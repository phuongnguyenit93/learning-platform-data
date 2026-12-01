# Khai báo dependency tới core services qua registerInit

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của registerInit trong vòng đời backend plugin.
2. Khai báo dependency bằng deps và coreServices từ package @backstage/backend-plugin-api.
3. Nhận service đã được inject trong tham số init.
4. Sử dụng logger, root config, HTTP router, database, cache và các core services thường gặp.
5. Phân biệt service reference, service implementation và plugin-scoped/root-scoped service.
6. Hiểu cách backend giải quyết dependency và xử lý lỗi khi thiếu service.
7. Kiểm thử plugin với startTestBackend và mockServices.
8. Tránh các lỗi phổ biến khi khai báo dependency trong backend system mới.

> **Ngữ cảnh DEVOPS_BACKSTAGE:** Developer portal kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời tích hợp công cụ DevOps, quản lý danh tính và triển khai an toàn. Backend plugin kết nối các năng lực này với hệ thống bên ngoài. Khai báo core service qua registerInit giúp plugin dùng chung logging, configuration, database, HTTP routing và các tiện ích nền tảng theo cách có kiểu dữ liệu, dễ kiểm thử và dễ thay thế implementation.

## 1. Vì sao plugin cần khai báo dependency?

Một backend plugin thường cần một số năng lực nền tảng:

- Ghi log khi khởi động, xử lý request hoặc gặp lỗi.
- Đọc cấu hình theo môi trường.
- Đăng ký HTTP route để frontend hoặc plugin khác gọi.
- Lưu dữ liệu vào database.
- Cache dữ liệu lấy từ hệ thống bên ngoài.
- Lập lịch công việc nền.
- Đọc identity của user và kiểm tra quyền.
- Đọc nội dung từ repository hoặc URL được phép.

Backstage cung cấp các năng lực này qua **backend services**. Plugin yêu cầu service bằng service reference, sau đó backend cung cấp implementation phù hợp khi plugin khởi tạo.

Luồng tổng quát:

```mermaid
flowchart TD
    DEF[createBackendPlugin] --> REG[register callback]
    REG --> DECL[registerInit: khai báo deps]
    DECL --> RESOLVE[Backend resolves ServiceRefs]
    RESOLVE --> INIT[init nhận các service instances]
    INIT --> USE[Plugin dùng logger/config/database/http]
    USE --> RUN[Backend phục vụ request và tác vụ]
```

Điểm cốt lõi: plugin mô tả **cần service nào**; backend chịu trách nhiệm tìm và khởi tạo implementation. Plugin không tự tạo logger, database connection hoặc HTTP server trong hàm register.

## 2. Cấu trúc registerInit

Trong backend system mới, plugin thường được tạo bằng createBackendPlugin. Callback register khai báo bề mặt plugin, bao gồm initialization function thông qua env.registerInit.

Ví dụ tối thiểu:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const examplePlugin = createBackendPlugin({
  pluginId: 'example',

  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
      },

      async init({ logger }) {
        logger.info('Example plugin initialized');
      },
    });
  },
});
```

Có bốn phần cần phân biệt:

| Thành phần | Vai trò |
| --- | --- |
| register(env) | Khai báo plugin, service dependencies và extension points |
| env.registerInit(...) | Đăng ký hàm khởi tạo sẽ chạy khi backend khởi động |
| deps | Ánh xạ tên dependency sang một service reference |
| init({ ... }) | Nhận các implementation đã được backend resolve và thực hiện khởi tạo |

registerInit nhận một object có deps và init. Hàm init có thể là async để plugin chờ khởi tạo database client, router hoặc các tài nguyên cần thiết.

### 2.1. Tên trong deps trở thành tên trong init

Ví dụ:

```ts
env.registerInit({
  deps: {
    logger: coreServices.logger,
    config: coreServices.rootConfig,
    http: coreServices.httpRouter,
  },

  async init({ logger, config, http }) {
    logger.info(config.getString('backend.baseUrl'));
    // Dùng http để đăng ký router.
  },
});
```

Trong ví dụ trên:

- logger là tên alias do plugin chọn, giá trị là coreServices.logger.
- config là alias của coreServices.rootConfig.
- http là alias của coreServices.httpRouter.

Tên key trong deps phải khớp với thuộc tính được destructure trong tham số init. TypeScript suy luận kiểu của service từ ServiceRef tương ứng.

Bạn có thể đặt alias dễ hiểu cho plugin. Ví dụ database: coreServices.database sẽ tạo thuộc tính database trong init; không cần đặt tên key giống tên biến export coreServices.

### 2.2. Chỉ khai báo dependency thực sự cần

Một plugin chỉ ghi log thì chỉ cần coreServices.logger. Không cần yêu cầu database, cache hoặc user identity nếu plugin không sử dụng chúng.

Khai báo dependency tối thiểu giúp:

- Làm rõ trách nhiệm của plugin.
- Giảm số service cần mock trong test.
- Giảm coupling với hạ tầng.
- Giúp người đọc biết plugin cần năng lực nào.
- Phát hiện dependency thiếu ngay khi backend resolve graph.

## 3. Service reference và dependency injection

### 3.1. ServiceRef là gì?

ServiceRef là tham chiếu có tên và kiểu dữ liệu tới một service interface. Nó không phải implementation đang chạy.

Ví dụ:

- coreServices.logger là reference tới LoggerService.
- coreServices.database là reference tới DatabaseService.
- coreServices.httpRouter là reference tới HttpRouterService.

Backend dùng reference để tìm service factory cung cấp implementation tương ứng. Sau khi resolve, backend truyền instance đó vào init.

Cách này tạo dependency injection: plugin phụ thuộc vào interface của service thay vì tự khởi tạo một class cụ thể.

### 3.2. Service factory

Một service factory chịu trách nhiệm tạo implementation cho ServiceRef. Backend cài các factory vào backend instance. Với core services, backend mặc định đã cung cấp factory tương ứng.

Nếu một plugin phụ thuộc vào service tự định nghĩa hoặc service bên thứ ba, backend cần cài factory cung cấp service đó. Nếu không có factory nào cung cấp reference, backend không thể resolve dependency và quá trình khởi động sẽ thất bại.

Với backend chuẩn được tạo bằng createBackend từ @backstage/backend-defaults, các core service factories đã được cài mặc định. Bạn chỉ cần khai báo reference trong deps; không cần tự đăng ký factory cho logger, database hoặc HTTP router. Với ServiceRef tự định nghĩa, backend phải cài factory tương ứng bằng backend.add(...).

### 3.3. Core services có sẵn

Các core service được export qua object coreServices từ package @backstage/backend-plugin-api. Một số service thường dùng:

| Service reference | Công dụng |
| --- | --- |
| coreServices.logger | Logger gắn ngữ cảnh plugin |
| coreServices.rootConfig | Đọc cấu hình từ app-config |
| coreServices.httpRouter | Đăng ký HTTP routes của plugin |
| coreServices.database | Lấy Knex client cho database riêng của plugin |
| coreServices.cache | Cache key/value theo namespace plugin |
| coreServices.scheduler | Đăng ký tác vụ chạy theo lịch |
| coreServices.discovery | Tìm base URL của plugin/backend khác |
| coreServices.urlReader | Đọc nội dung từ URL hoặc repository được phép |
| coreServices.httpAuth | Xác thực credentials của HTTP request |
| coreServices.userInfo | Lấy thông tin User và ownership claims |
| coreServices.auth | Tạo và xác minh credentials/service token |
| coreServices.permissions | Tích hợp permission framework |
| coreServices.auditor | Ghi audit event theo quy ước của backend |

Danh sách và API có thể thay đổi theo Backstage release. Hãy đối chiếu tài liệu core services và package version của Backstage instance đang dùng trước khi thêm dependency.

Một số service cũ như identity hoặc tokenManager đã được đánh dấu deprecated trong tài liệu mới; với authentication và service credentials, hãy dùng auth, httpAuth và userInfo theo use case.

## 4. Ví dụ: logger, config và HTTP router

Một plugin backend thường cần log, đọc cấu hình và đăng ký route. Ví dụ sau gom ba dependency vào một registerInit.

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',

  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
        config: coreServices.rootConfig,
        http: coreServices.httpRouter,
      },

      async init({ logger, config, http }) {
        const enabled =
          config.getOptionalBoolean('deployment.enabled') ?? true;

        if (!enabled) {
          logger.info('Deployment plugin is disabled');
          return;
        }

        const router = Router();

        router.get('/status', (_req, res) => {
          res.json({ enabled: true });
        });

        http.use(router);
        logger.info('Deployment plugin initialized');
      },
    });
  },
});
```

Khi backend mount HTTP router của plugin deployment, route /status được phục vụ dưới prefix /api/deployment. Vì vậy frontend có thể gọi endpoint /api/deployment/status.

### 4.1. Cấu hình plugin

Theo convention, cấu hình của plugin nên nằm dưới key trùng với plugin ID:

```yaml
deployment:
  enabled: true
  refreshIntervalSeconds: 60
```

Plugin đọc giá trị bằng root config service:

```ts
const enabled =
  config.getOptionalBoolean('deployment.enabled') ?? true;

const refreshInterval = config.getOptionalNumber(
  'deployment.refreshIntervalSeconds',
) ?? 60;
```

rootConfig đọc cấu hình tổng thể của Backstage. Plugin chỉ nên đọc các key thuộc phạm vi mà nó cần và nên định nghĩa configuration schema cho các key riêng của mình để Backstage kiểm tra cấu hình lúc khởi động.

Không log token, password hoặc nội dung secret khi đọc config. Nếu một giá trị nhạy cảm được đưa vào cấu hình, chỉ chuyển nó đến client cần dùng và không trả về frontend.

### 4.2. HTTP router và authentication

coreServices.httpRouter cung cấp router riêng cho plugin. Route được mount dưới prefix /api/ theo plugin ID thực tế, ví dụ /api/deployment, và có auth policy mặc định yêu cầu credentials hợp lệ, thường chấp nhận user hoặc service credentials.

Ví dụ, route thông thường không cần mở unauthenticated:

```ts
const router = Router();

router.get('/status', (_req, res) => {
  res.json({ status: 'ok' });
});

http.use(router);
```

Chỉ mở unauthenticated cho route thực sự công khai, ví dụ health endpoint được hạ tầng giám sát gọi mà không có token. Việc thêm auth policy unauthenticated làm thay đổi ranh giới truy cập và cần được review cẩn thận.

## 5. Sử dụng database service

Plugin có nhu cầu lưu trữ nên dùng coreServices.database thay vì tự tạo kết nối database riêng.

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
        database: coreServices.database,
      },

      async init({ logger, database }) {
        const knex = await database.getClient();

        const model = new DeploymentStore(knex);

        logger.info('Deployment database client initialized');

        // Đăng ký router hoặc service nội bộ sử dụng model.
      },
    });
  },
});
```

database.getClient() trả về Knex client mà plugin dùng để thực hiện truy vấn. Backstage quản lý kết nối và cấu hình database theo plugin; cấu hình chung nằm dưới backend.database trong app-config.

Mỗi plugin có database logic riêng theo plugin ID. Cách tổ chức này giúp dữ liệu của các plugin được tách biệt và cho phép operator quản lý cấu hình kết nối tập trung.

Lưu ý: database service không tự quản lý schema migration cho plugin. Plugin cần chọn và triển khai cơ chế migration của mình, ví dụ Knex migrations, đồng thời có kế hoạch backup và nâng cấp schema tương thích.

## 6. Một số core services khác

### 6.1. Cache service

Cache service cung cấp key/value store theo namespace của plugin:

```ts
env.registerInit({
  deps: {
    cache: coreServices.cache,
    logger: coreServices.logger,
  },

  async init({ cache, logger }) {
    await cache.set('deployment:last-refresh', '2026-11-30', {
      ttl: 60_000,
    });

    const lastRefresh = await cache.get('deployment:last-refresh');
    logger.info('Last refresh loaded', { lastRefresh });
  },
});
```

TTL trong ví dụ được tính bằng milliseconds. Cache phù hợp với dữ liệu có thể tái tạo, kết quả truy vấn tạm thời hoặc dữ liệu cần giảm tải hệ thống bên ngoài. Không dùng cache làm nơi lưu dữ liệu bền vững duy nhất.

### 6.2. Scheduler service

Nếu plugin cần công việc nền, có thể khai báo scheduler service và đăng ký task trong init. Ví dụ khái quát:

```ts
env.registerInit({
  deps: {
    scheduler: coreServices.scheduler,
    logger: coreServices.logger,
  },

  async init({ scheduler, logger }) {
    await scheduler.scheduleTask({
      id: 'deployment-refresh',
      frequency: { minutes: 5 },
      timeout: { minutes: 2 },
      fn: async () => {
        logger.info('Refreshing deployment metadata');
      },
    });
  },
});
```

Ví dụ chỉ minh họa dependency và vị trí đăng ký task. Trong plugin thực tế, hãy dùng API scheduler phù hợp với Backstage release, xác định task ID ổn định, retry, timeout và hành vi khi có nhiều backend replica. Không tạo một timer riêng trong từng process nếu công việc cần phối hợp trên nhiều replica.

### 6.3. Discovery service

coreServices.discovery dùng để tìm URL của plugin backend khác. Khi plugin cần gọi API của Catalog hoặc Scaffolder, hãy dùng service discovery thay vì hard-code base URL trong code.

### 6.4. URL reader service

coreServices.urlReader đọc nội dung từ URL/repository theo cấu hình reader provider của Backstage. Nó hữu ích cho plugin cần truy xuất tài liệu hoặc metadata từ Git provider. Cần tôn trọng allowlist, credential và network restrictions của URL reader.

### 6.5. HTTP auth và user info

coreServices.httpAuth xác thực credentials của request. coreServices.userInfo có thể đổi user credentials thành User entity reference và ownership claims.

Ví dụ:

```ts
env.registerInit({
  deps: {
    http: coreServices.httpRouter,
    httpAuth: coreServices.httpAuth,
    userInfo: coreServices.userInfo,
  },

  async init({ http, httpAuth, userInfo }) {
    const router = Router();

    router.get('/me', async (req, res) => {
      const credentials = await httpAuth.credentials(req, {
        allow: ['user'],
      });

      const user = await userInfo.getUserInfo(credentials);

      res.json({
        userEntityRef: user.userEntityRef,
        ownershipEntityRefs: user.ownershipEntityRefs,
      });
    });

    http.use(router);
  },
});
```

allow: ['user'] yêu cầu request có user credentials. Nếu endpoint chấp nhận service credentials hoặc các loại principal khác, hãy thiết kế policy phù hợp và không giả định mọi request đều đại diện cho một người dùng.

Việc lấy identity không tự động cấp quyền đọc hoặc ghi dữ liệu. Plugin vẫn phải thực hiện authorization cho resource/action theo Permission Framework và quyền ở hệ thống đích.

## 7. Service scope và lifecycle

### 7.1. Plugin-scoped và root-scoped

Backend services có thể có scope:

| Scope | Ý nghĩa |
| --- | --- |
| plugin | Instance riêng cho mỗi plugin |
| root | Instance dùng chung trong một backend instance |

Nhiều core service có plugin-scoped instance. Ví dụ coreServices.logger cung cấp logger có ngữ cảnh plugin, giúp log line gắn plugin ID. coreServices.rootLogger là logger cấp backend; trong plugin thông thường, nên dùng coreServices.logger.

coreServices.rootConfig là service cấp root vì cấu hình là dữ liệu chung của backend. Một số service có cặp root/plugin-scoped để hỗ trợ việc tạo implementation dùng chung và instance theo plugin.

Service scope cũng ảnh hưởng dependency graph: root-scoped service chỉ có thể phụ thuộc vào root-scoped services; plugin-scoped service có thể phụ thuộc vào cả root-scoped và plugin-scoped services. Với plugin thông thường, hãy ưu tiên service plugin-scoped khi có lựa chọn phù hợp.

### 7.2. Backend giải quyết dependency

Khi backend khởi động:

1. Backend đã thu thập plugin, module và service factory được đăng ký.
2. Mỗi plugin khai báo ServiceRef trong deps.
3. Backend tìm factory cung cấp từng reference.
4. Backend tạo các service theo dependency graph và scope.
5. Backend truyền các instance đã resolve vào init.
6. Plugin thực hiện khởi tạo, đăng ký router hoặc task cần thiết.

Nếu dependency không có provider hoặc dependency graph có vòng lặp không hợp lệ, backend không thể khởi tạo thành công. Hãy xem lỗi startup để xác định service reference nào chưa được cung cấp.

### 7.3. register và init không phải cùng một giai đoạn

register dùng để khai báo plugin và dependency. Không gọi service instance trong register, vì các instance chỉ được backend cung cấp trong init.

init chạy khi backend khởi động và có thể thực hiện công việc async. Nếu plugin cần tài nguyên được chuẩn bị trước khi phục vụ request, hãy khởi tạo trong init và để promise hoàn tất trước khi backend chuyển sang phục vụ.

Với backend module, module có thể mở rộng plugin thông qua extension point. Các module của plugin được khởi tạo trước plugin đích để plugin có thể nhận cấu hình mở rộng đã đăng ký. Đây là cơ chế khác với việc plugin trực tiếp phụ thuộc một core service.

Trong module, deps có thể kết hợp core service references và extension points mà plugin đích export. Backend plugin khác không được import implementation nội bộ để gọi trực tiếp; các plugin giao tiếp với nhau qua HTTP API. Khi cần mở rộng một plugin, hãy dùng backend module và extension point được công bố cho mục đích đó.

## 8. Kiểm thử registerInit và service injection

Backstage cung cấp package @backstage/backend-test-utils. startTestBackend khởi động một backend harness có các mock core services; test có thể override service cần kiểm soát.

Ví dụ kiểm thử config và HTTP route:

```ts
import { mockServices, startTestBackend } from '@backstage/backend-test-utils';
import request from 'supertest';
import { deploymentPlugin } from './plugin';

describe('deploymentPlugin', () => {
  it('serves status using injected configuration', async () => {
    const { server } = await startTestBackend({
      features: [
        deploymentPlugin(),
        mockServices.rootConfig.factory({
          data: {
            deployment: {
              enabled: true,
            },
          },
        }),
      ],
    });

    const response = await request(server).get(
      '/api/deployment/status',
    );

    expect(response.status).toBe(200);
    expect(response.body).toEqual({ enabled: true });
  });
});
```

Test này kiểm tra nhiều điều trong cùng một luồng:

- Plugin được đăng ký vào test backend.
- rootConfig mock cung cấp dữ liệu test.
- registerInit nhận config dependency đã được resolve.
- HTTP router đăng ký route đúng prefix.
- Endpoint trả về response như mong đợi.

Có thể dùng mockServices.logger.mock() để xác nhận log call hoặc mockServices.database.factory(...) để cấp Knex instance kiểm thử. Với HTTP call tới hệ thống bên ngoài, nên intercept request bằng MSW để test không gửi traffic thật ra ngoài.

## 9. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| TypeScript báo property không tồn tại trong init | Tên destructure không khớp key trong deps | Đồng bộ alias giữa deps và tham số init |
| Backend báo không resolve được service | ServiceRef không có factory provider | Kiểm tra core service hoặc cài custom service factory |
| Plugin không đọc được config | Dùng sai key hoặc sai config path | Kiểm tra plugin ID và key trong app-config |
| Route không xuất hiện | Chưa inject HTTP router hoặc chưa gọi http.use | Kiểm tra coreServices.httpRouter và router mounting |
| Route trả 401 | Request không có credentials hợp lệ | Kiểm tra auth policy và token của request |
| Database không kết nối | Backend database config hoặc credentials sai | Kiểm tra backend.database và môi trường triển khai |
| Migration không chạy | Nghĩ rằng database service tự migrate schema | Thêm migration logic vào plugin |
| Task nền chạy nhiều lần | Mỗi replica tự tạo timer riêng | Dùng scheduler service và task ID ổn định |
| Test không dùng config giả | Quên override rootConfig factory trong test | Dùng mockServices.rootConfig.factory |
| Plugin khởi động quá sớm hoặc lỗi init | Async initialization bị bỏ qua hoặc throw | Await công việc cần thiết và kiểm tra log startup |

## 10. Bài thực hành: plugin Deployment dùng nhiều core services

**Bối cảnh:** DEVOPS_BACKSTAGE cần một backend plugin nội bộ để cung cấp trạng thái deployment cho frontend. Plugin đọc cấu hình, ghi log, expose HTTP API và lưu lần refresh gần nhất vào cache.

**Nhiệm vụ:**

1. Tạo plugin backend có pluginId: deployment.
2. Trong register, gọi env.registerInit.
3. Khai báo logger, config, httpRouter và cache trong deps.
4. Trong init, kiểm tra deployment.enabled từ root config.
5. Nếu plugin bị disable, ghi log và kết thúc init.
6. Nếu enabled, đăng ký route /status qua HTTP router service.
7. Ghi timestamp refresh gần nhất vào cache với TTL.
8. Thêm database dependency nếu muốn lưu lịch sử deployment bền vững.
9. Kiểm thử route bằng startTestBackend và mockServices.rootConfig.factory.
10. Kiểm tra request không có credentials và request có credentials.
11. Thử cấu hình thiếu key và xác định default behavior.
12. Ghi lại các dependency và lý do mỗi dependency cần thiết.

Mẫu ghi chép:

```markdown
# Deployment Plugin Core Service Dependencies

Plugin:
- Plugin ID:
- Backend package:
- Backstage release:

Dependencies:
- logger:
- rootConfig:
- httpRouter:
- cache:
- database (if needed):

Initialization:
- Config key:
- Default behavior:
- Registered routes:
- Background tasks:

Testing:
- Test backend:
- Mock services:
- HTTP request:
- Expected response:
- Authentication behavior:

Operational notes:
- Database migration:
- Cache TTL:
- Scheduler behavior:
- Startup failure handling:
```

### Tiêu chí tự đánh giá

- Khai báo đúng deps bằng ServiceRef từ coreServices.
- Tên alias trong deps khớp với thuộc tính trong init.
- Không sử dụng service instance trong register.
- Đọc config theo plugin ID và có default rõ ràng.
- HTTP route được đăng ký qua coreServices.httpRouter.
- Database và cache chỉ được thêm khi use case cần.
- Hiểu backend tự resolve service dependencies khi khởi động.
- Kiểm thử được injection bằng startTestBackend và mock services.

## 11. Kết nối với các năng lực DEVOPS_BACKSTAGE

Khai báo dependency core services là nền tảng để các backend plugin của developer portal hoạt động nhất quán:

- **Software Catalog:** plugin có thể đọc metadata, xử lý entity và công bố API riêng.
- **Software Templates:** backend action có thể dùng logger, config, database và permission service.
- **TechDocs:** plugin tích hợp repository hoặc tài liệu có thể dùng URL reader và cache.
- **API Catalog:** backend service có thể expose route để truy xuất API metadata.
- **Identity và Permission:** plugin dùng HTTP auth, user info và permission service để xác thực, phân quyền.
- **CI/CD và cloud integrations:** plugin dùng scheduler, database, cache, discovery và auth để kết nối hệ thống vận hành.
- **Platform operations:** core services giúp thống nhất logging, cấu hình, database connection, health và lifecycle.

Khi plugin khai báo rõ dependency trong registerInit, backend có thể quản lý vòng đời và implementation của các dịch vụ dùng chung. Cấu trúc này giúp plugin dễ kiểm thử, dễ thay thế service trong môi trường test và dễ vận hành trong DEVOPS_BACKSTAGE.

## Tài liệu tham khảo

Tài liệu chính thức của Backstage:

- [Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/): createBackendPlugin, registerInit, deps và init.
- [Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/): cấu trúc plugin, khai báo dependency và sử dụng service.
- [Backend Services](https://backstage.io/docs/backend-system/architecture/services/): ServiceRef, service factory, dependency injection và service scope.
- [Core Services](https://backstage.io/docs/backend-system/core-services/): danh mục core services và hướng dẫn sử dụng.
- [Root Config Service](https://backstage.io/docs/backend-system/core-services/root-config/): đọc cấu hình app-config qua coreServices.rootConfig.
- [HTTP Router Service](https://backstage.io/docs/backend-system/core-services/http-router/): đăng ký HTTP route và auth policy.
- [Database Service](https://backstage.io/docs/backend-system/core-services/database/): truy cập database và connection pool.
- [Cache Service](https://backstage.io/docs/backend-system/core-services/cache/): cache theo namespace plugin.
- [Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/): startTestBackend, mockServices và kiểm thử HTTP/API.
