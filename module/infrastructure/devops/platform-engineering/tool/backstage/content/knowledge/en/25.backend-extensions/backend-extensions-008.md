# Quản lý cấu hình, kiểm thử và tương thích của nội dung mở rộng

## 1. Mục tiêu bài học

Backend extension cho phép tổ chức bổ sung hành vi cho một backend plugin mà không phải sửa mã nguồn của plugin gốc. Trong New Backend System, cơ chế mở rộng chủ yếu được thể hiện qua **backend module** và **extension point**. Plugin công bố những điểm có thể tùy biến; module được cài cùng plugin đích, đăng ký implementation hoặc thành phần bổ sung, rồi plugin sử dụng chúng trong quá trình khởi tạo.

Khi mở rộng một plugin, việc đăng ký thành công mới chỉ là bước đầu. Module cần có cấu hình rõ ràng, được kiểm thử trong đúng backend context và duy trì tương thích với phiên bản plugin mà nó mở rộng. Một extension point là public API giữa plugin và module; thay đổi interface, ID, thứ tự khởi tạo hoặc service dependency có thể làm module bên ngoài ngừng hoạt động.

Bài học thuộc chương **Mở rộng backend** của module **DEVOPS_BACKSTAGE**. Module xây dựng Developer Portal với Software Catalog, metadata sở hữu, Software Templates và TechDocs; backend extension giúp bổ sung entity provider, processor, Scaffolder action và tích hợp DevOps mà không làm phình plugin lõi. Sau bài này, bạn có thể:

- Phân biệt cấu hình tĩnh, plugin options, service dependency và extension point.
- Thiết kế extension point có interface nhỏ, ID ổn định và khả năng tiến hóa.
- Đăng ký extension point trong backend plugin và cung cấp implementation từ module.
- Hiểu lifecycle: module khởi tạo trước plugin đích.
- Đọc cấu hình bằng RootConfig service và khai báo config schema trong package.
- Giới hạn secret và cấu hình theo môi trường.
- Kiểm tra cấu hình bằng Backstage CLI.
- Kiểm thử plugin/module bằng backend test harness, mock services và HTTP assertions.
- Kiểm thử HTTP dependency bên ngoài và database migration.
- Quản lý version, peer dependencies, deprecation và breaking changes.
- Chẩn đoán lỗi khởi tạo, xung đột ID, cấu hình sai và không tương thích.
- Xây dựng quy trình release an toàn cho plugin và module.

## 2. Mô hình mở rộng backend

### 2.1. Plugin, module và extension point

**Backend plugin** cung cấp chức năng nền tảng và sở hữu lifecycle, service scope, API cùng dữ liệu của nó. **Backend module** bổ sung tính năng hoặc thay đổi hành vi của một plugin đích thông qua các extension point mà plugin công bố.

Extension point là một reference có interface được định nghĩa bằng TypeScript. Plugin đăng ký implementation của extension point trong callback `register`; module khai báo extension point như một dependency rồi gọi các phương thức mà interface cung cấp.

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| Backend plugin | Cung cấp API và hành vi lõi | Catalog backend |
| Extension point | Công bố contract cho module mở rộng | Catalog processing extension point |
| Backend module | Đăng ký thành phần bổ sung | Module thêm Catalog processor |
| Backend service | Cung cấp chức năng dùng chung qua dependency injection | Logger, rootConfig, database |
| Backend instance | Lắp ghép plugin, module và service để triển khai | packages/backend |

Một module phải được cài trong cùng backend instance với plugin mà nó mở rộng và chỉ mở rộng một plugin đích. Module có thể phụ thuộc vào nhiều extension point của plugin đó và các service mà plugin sử dụng. Các plugin backend độc lập với nhau và giao tiếp với nhau qua network API; extension point là cơ chế mở rộng bên trong ranh giới của plugin đích.

### 2.2. Luồng khởi tạo

Khi backend khởi động, module đích được khởi tạo trước plugin mà nó mở rộng. Backend chờ các hàm init của module hoàn tất để extension point nhận đủ provider, processor hoặc action trước khi plugin thực hiện phần khởi tạo của nó.

```mermaid
sequenceDiagram
    participant B as Backend instance
    participant M as Backend module
    participant E as Extension point
    participant P as Target plugin
    B->>M: Khởi tạo module
    M->>E: Đăng ký provider / processor / action
    E-->>M: Hoàn tất đăng ký
    M-->>B: init resolved
    B->>P: Khởi tạo plugin đích
    P->>E: Đọc các extension đã đăng ký
    E-->>P: Danh sách extension
    P-->>B: Hoàn tất khởi tạo
```

Khi init của module đã resolve, module không thể tiếp tục gọi extension point để đăng ký thêm extension. Vì vậy, hãy hoàn tất việc đăng ký trong giai đoạn khởi tạo. Nếu extension cần kết nối mạng hoặc mở database, hãy thiết kế lifecycle rõ ràng và xử lý lỗi để backend biết module nào gặp vấn đề.

### 2.3. Khi nào dùng cấu hình và khi nào dùng extension point?

Không phải mọi tùy chỉnh đều cần một backend module.

| Nhu cầu | Cơ chế phù hợp |
| --- | --- |
| Đổi endpoint theo môi trường | Static configuration |
| Thay timeout hoặc số lần retry | Static configuration |
| Bật/tắt một tính năng đơn giản | Configuration hoặc plugin option |
| Thêm một processor, provider hoặc action mới | Extension point và backend module |
| Thay implementation mặc định bằng một implementation khác | Extension point kiểu setter/override |
| Thay service dùng chung của nhiều plugin | Custom service implementation |
| Gọi một plugin backend khác | Network API qua Discovery/Auth, không dùng extension point |

Static configuration phù hợp với giá trị thay đổi theo môi trường triển khai. Extension point phù hợp khi cần thêm hành vi có cấu trúc, có code và có lifecycle. Plugin options phù hợp khi backend integrator truyền giá trị lúc đăng ký feature bằng code; không nên dùng chúng thay cho cấu hình vận hành cần thay đổi giữa staging và production.

## 3. Thiết kế extension point có thể duy trì lâu dài

### 3.1. Định nghĩa interface và reference

Ví dụ plugin Service Health cho phép module đăng ký các provider đọc trạng thái dịch vụ:

```ts
import { createExtensionPoint } from '@backstage/backend-plugin-api';

export interface HealthProvider {
  id: string;
  getStatus(entityRef: string): Promise<{
    status: 'healthy' | 'degraded' | 'unknown';
    checkedAt: string;
  }>;
}

export interface HealthProvidersExtensionPoint {
  addProvider(provider: HealthProvider): void;
}

export const healthProvidersExtensionPoint =
  createExtensionPoint<HealthProvidersExtensionPoint>({
    id: 'service-health.providers',
  });
```

Interface chỉ công bố những gì module cần làm. Plugin không nên đưa database handle, private class hoặc toàn bộ implementation nội bộ vào extension point. Hãy ưu tiên contract nhỏ, dữ liệu có kiểu rõ và phương thức đủ để thực hiện một mục tiêu cụ thể.

### 3.2. Đăng ký extension point trong plugin

Plugin cung cấp implementation của extension point trong register. Một cấu trúc Map giúp phát hiện ID trùng và giữ danh sách provider cho giai đoạn init:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import {
  healthProvidersExtensionPoint,
  type HealthProvider,
} from '@internal/plugin-service-health-node';
import { Router } from 'express';

export const serviceHealthPlugin = createBackendPlugin({
  pluginId: 'service-health',
  register(env) {
    const providers = new Map<string, HealthProvider>();

    env.registerExtensionPoint(healthProvidersExtensionPoint, {
      addProvider(provider) {
        if (providers.has(provider.id)) {
          throw new Error(
            'Health provider ' + provider.id + ' is already registered',
          );
        }

        providers.set(provider.id, provider);
      },
    });

    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        logger: coreServices.logger,
      },
      async init({ httpRouter, logger }) {
        const router = Router();

        router.get('/providers', (_req, res) => {
          res.json([...providers.keys()]);
        });

        httpRouter.use(router);
        logger.info(
          'Registered ' + providers.size + ' health provider(s)',
        );
      },
    });
  },
});

export default serviceHealthPlugin;
```

Trong package thực tế, type và extension point nên được export từ node library package để module có thể import contract mà không phụ thuộc trực tiếp vào plugin backend implementation. Ví dụ package @internal/plugin-service-health-node chứa interface và reference; package @internal/plugin-service-health-backend chứa plugin.

### 3.3. Viết module sử dụng extension point

Module khai báo plugin đích và module ID. Trong deps, nó nhận extension point cùng service cần thiết:

```ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import {
  healthProvidersExtensionPoint,
  type HealthProvider,
} from '@internal/plugin-service-health-node';

const prometheusProvider: HealthProvider = {
  id: 'prometheus',
  async getStatus(entityRef) {
    // Gọi Prometheus adapter và chuẩn hóa kết quả.
    return {
      status: 'healthy',
      checkedAt: new Date().toISOString(),
    };
  },
};

export const prometheusHealthModule = createBackendModule({
  pluginId: 'service-health',
  moduleId: 'prometheus-provider',
  register(env) {
    env.registerInit({
      deps: {
        healthProviders: healthProvidersExtensionPoint,
        logger: coreServices.logger,
      },
      async init({ healthProviders, logger }) {
        healthProviders.addProvider(prometheusProvider);
        logger.info('Prometheus health provider registered');
      },
    });
  },
});

export default prometheusHealthModule;
```

Module import extension point từ node package của plugin đích, không import trực tiếp plugin backend package. Cách này tránh dependency không cần thiết và nguy cơ cài trùng plugin package. Module export instance làm default export để backend có thể nạp package bằng dynamic import.

Cài và đăng ký plugin cùng module trong backend:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@internal/plugin-service-health-backend'));
backend.add(import('@internal/plugin-service-health-backend-module-prometheus'));

backend.start();
```

Nếu module không được thêm vào backend, extension point sẽ không nhận provider. Nếu module được thêm nhưng plugin đích không có trong cùng backend instance, module không có target để mở rộng.

### 3.4. Kiểm tra xung đột và quy tắc đăng ký

Plugin cần xác định hành vi khi hai module đăng ký cùng một ID. Có thể từ chối ID trùng như ví dụ trên, hoặc định nghĩa một quy tắc ưu tiên rõ ràng nếu nghiệp vụ thực sự cần. Không âm thầm ghi đè provider vì điều đó khiến kết quả phụ thuộc thứ tự cài module.

Với extension point chỉ cho phép một implementation, dùng phương thức dạng set... và báo lỗi nếu có module thứ hai đăng ký. Với extension point dạng danh sách, dùng add... và kiểm tra tính duy nhất của ID. Chọn semantics ngay từ đầu để module author biết điều gì được phép.

## 4. Quản lý service dependency và lifecycle

### 4.1. Khai báo dependency tường minh

Backend System dùng dependency injection. Plugin hoặc module chỉ nhận service đã khai báo trong deps. Các service phổ biến gồm:

- coreServices.logger: log có ngữ cảnh plugin.
- coreServices.rootConfig: đọc cấu hình Backstage.
- coreServices.database: truy cập database theo scope.
- coreServices.httpRouter: đăng ký HTTP handlers.
- coreServices.scheduler: tạo scheduled task.
- coreServices.auth và coreServices.httpAuth: xử lý credentials.
- coreServices.discovery: tìm địa chỉ plugin khác.

Không tạo global singleton để lấy service. Khai báo dependency giúp framework quản lý lifecycle, test có thể thay service bằng mock và backend integrator có thể cung cấp implementation khác.

### 4.2. Service scope của module

Module có thể dùng service riêng của nó và service được scope theo plugin đích. Những service plugin-scoped mà module nhận là cùng instance mà plugin đích sẽ nhận sau đó. Điều này quan trọng với logger, router, database và các service có state theo plugin.

Module không có service implementation riêng chỉ vì nó có moduleId. Nếu cần state riêng của module, hãy quản lý state trong implementation của module hoặc dùng storage có namespace riêng.

### 4.3. Module chỉ đăng ký extension trong init

Tất cả module mở rộng plugin phải hoàn thành init trước khi plugin đích bắt đầu init. Không dùng timer, background callback hoặc task bất đồng bộ chạy sau init để đăng ký extension point. Khi cần công việc nền, module có thể đăng ký scheduler task trong init; task sẽ thực hiện nghiệp vụ sau startup nhưng không thay đổi danh sách extension point.

### 4.4. Quy tắc cho HTTP handler của module

Module có thể đăng ký HTTP handler bằng service router của plugin đích. Để tránh xung đột với route của plugin hoặc module khác, dùng namespace riêng theo quy ước:

```text
/api/<plugin-id>/modules/<module-id>/v1/<resource>
```

Ví dụ:

```text
/api/service-health/modules/prometheus-provider/v1/health
```

Đường dẫn cụ thể còn phụ thuộc cách plugin gắn router. Giữ prefix module riêng, version API và tránh đăng ký route chung như /config hoặc /health nếu plugin đích đã sở hữu route đó.

### 4.5. Database migration và tên bảng

Module có thể cần bảng riêng hoặc migration riêng. Module chạy trên cùng logical database instance của plugin đích, do đó cần tránh va chạm schema. Dùng tên bảng có prefix package/module, ví dụ:

```text
plugin_service_health_prometheus_provider__checks
plugin_service_health_prometheus_provider__snapshots
```

Migration cần có thứ tự, có thể chạy lặp an toàn theo cơ chế migration framework và có chiến lược rollback/forward-fix. Không dựa vào thứ tự cài package để giả định migration tự chạy trước khi module dùng bảng.

## 5. Quản lý cấu hình của plugin và module

### 5.1. Chọn static configuration cho giá trị theo môi trường

Cấu hình tĩnh phù hợp với endpoint, timeout, feature toggle, lịch chạy hoặc thông số cần khác nhau giữa development, staging và production. Không nên tạo config key cho mọi tùy chọn code-level; những lựa chọn mang tính lập trình có thể phù hợp hơn với TypeScript API hoặc plugin options.

Ví dụ app-config.yaml:

```yaml
serviceHealth:
  baseUrl: https://metrics.internal.example
  timeoutSeconds: 5
  refreshIntervalSeconds: 60
  token: $SERVICE_HEALTH_TOKEN
```

Đặt key theo camelCase, dùng một namespace có ý nghĩa và ưu tiên object hơn array khi muốn override từng giá trị qua nhiều file cấu hình. Không tạo nhiều top-level key không cần thiết.

### 5.2. Đọc cấu hình bằng RootConfig service

Plugin khai báo coreServices.rootConfig trong deps, sau đó đọc đúng namespace:

```ts
env.registerInit({
  deps: {
    config: coreServices.rootConfig,
    logger: coreServices.logger,
  },
  async init({ config, logger }) {
    const serviceConfig = config.getConfig('serviceHealth');
    const baseUrl = serviceConfig.getString('baseUrl');
    const timeoutSeconds =
      serviceConfig.getOptionalNumber('timeoutSeconds') ?? 5;

    logger.info(
      'Service Health configured with timeout ' + timeoutSeconds + 's',
    );

    // Tạo client dùng baseUrl và timeoutSeconds.
  },
});
```

Dùng getString, getNumber, getBoolean, getConfig cho trường bắt buộc và các phương thức getOptional... cho trường tùy chọn. Không dùng giá trị mặc định để che việc thiếu cấu hình bắt buộc như endpoint hoặc credential.

Module cũng có thể nhận coreServices.rootConfig để bật/tắt extension liên quan. Nếu module có nhiều tính năng không liên quan nhau, nên tách thành nhiều module package thay vì một module lớn với nhiều nhánh config khó hiểu.

### 5.3. Khai báo config schema trong package

Mỗi package có thể đóng góp config schema vào schema tổng của Backstage. Schema được khai báo qua field configSchema trong package.json; file schema phải được đưa vào trường files để được đóng gói khi publish.

Ví dụ package.json:

```json
{
  "files": [
    "dist",
    "config.d.ts"
  ],
  "configSchema": "config.d.ts"
}
```

Ví dụ config.d.ts:

```ts
export interface Config {
  serviceHealth: {
    baseUrl: string;
    timeoutSeconds?: number;
    refreshIntervalSeconds?: number;

    /**
     * Credential dùng ở backend, không được đưa ra frontend.
     * @visibility secret
     */
    token?: string;
  };
}
```

TypeScript schema dùng một Config interface. Có thể khai báo JSON Schema trong file .json hoặc TypeScript .d.ts. Các schema từ package và dependency được hợp nhất để kiểm tra cấu hình của ứng dụng.

### 5.4. Visibility và secret

Các mức visibility trong config schema gồm:

| Giá trị | Ý nghĩa |
| --- | --- |
| frontend | Có thể đọc từ frontend và backend |
| backend | Chỉ backend, là mặc định |
| secret | Chỉ backend và được xử lý thận trọng hơn trong một số ngữ cảnh như logging |

Dùng @visibility secret cho credential và @deepVisibility secret cho object chứa nhiều trường nhạy cảm. Visibility không phải secret manager. Credential production vẫn nên được lưu ở secret store hoặc environment variable của runtime, giới hạn quyền truy cập và luân chuyển theo quy trình.

Không đưa token, private key hoặc mật khẩu vào cấu hình frontend. Không log toàn bộ object config khi debug.

### 5.5. Kiểm tra cấu hình

Dùng Backstage CLI để xác thực cấu hình theo schema đã hợp nhất:

```bash
yarn backstage-cli config:check --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
```

Nếu CI không có secret production và cần giữ nguyên placeholder environment variable, có thể dùng --lax theo nhu cầu pipeline. Dùng config:print --frontend để kiểm tra phần cấu hình nào được hiển thị cho frontend:

```bash
yarn backstage-cli config:print --frontend \
  --config app-config.yaml
```

Cấu hình sai schema nên được phát hiện trong CI trước khi deploy. Không đợi backend khởi động production mới phát hiện thiếu field hoặc sai kiểu dữ liệu.

## 6. Kiểm thử plugin và module

### 6.1. Các lớp kiểm thử

| Lớp kiểm thử | Mục tiêu | Công cụ phù hợp |
| --- | --- | --- |
| Unit test | Kiểm tra logic provider, processor, validator | Jest/Vitest theo repo và mock dependency |
| Extension point test | Kiểm tra module đăng ký đúng extension | Backend test harness |
| Plugin integration test | Kiểm tra API, router, auth và service wiring | startTestBackend + Supertest |
| Config test | Kiểm tra schema và giá trị cấu hình | backstage-cli config:check |
| External HTTP test | Kiểm tra request/response tới hệ thống ngoài | MSW |
| Database test | Kiểm tra migration và query trên engine hỗ trợ | TestDatabases |
| Service factory test | Kiểm tra service custom trong context có kiểm soát | ServiceFactoryTester |

Không chỉ test class của module độc lập. Cần ít nhất một integration test cài cả module và plugin đích trong cùng backend harness để xác minh extension point thực sự được nối đúng.

### 6.2. Dùng startTestBackend và Supertest

Package @backstage/backend-test-utils cung cấp startTestBackend để khởi động backend test harness với mock services. Harness nhận danh sách features, bao gồm plugin và module. Server trả về có thể được gọi bằng Supertest.

Ví dụ kiểm tra module đã đăng ký provider vào plugin:

```ts
import { startTestBackend } from '@backstage/backend-test-utils';
import request from 'supertest';
import { serviceHealthPlugin } from './plugin';
import { prometheusHealthModule } from './module';

describe('service-health backend extensions', () => {
  it('registers the Prometheus provider', async () => {
    const { server } = await startTestBackend({
      features: [
        serviceHealthPlugin,
        prometheusHealthModule,
      ],
    });

    const response = await request(server)
      .get('/api/service-health/providers');

    expect(response.status).toBe(200);
    expect(response.body).toContain('prometheus');
  });
});
```

Test này xác minh cả lifecycle và contract: module được khởi tạo, gọi extension point, plugin đọc provider đã đăng ký và HTTP route trả kết quả. Nếu module không được thêm vào features, provider sẽ không xuất hiện.

### 6.3. Mock service và cấu hình

Dùng mockServices để thay core service trong test. Có thể tạo fake service, mock method bằng Jest mock hoặc cung cấp service factory cho backend harness.

Ví dụ truyền cấu hình giả:

```ts
import {
  mockServices,
  startTestBackend,
} from '@backstage/backend-test-utils';

const fakeConfig = {
  serviceHealth: {
    baseUrl: 'https://metrics.test',
    timeoutSeconds: 2,
  },
};

const mockLogger = mockServices.logger.mock();

const { server } = await startTestBackend({
  features: [
    serviceHealthPlugin,
    prometheusHealthModule,
    mockServices.rootConfig.factory({ data: fakeConfig }),
    mockLogger.factory,
  ],
});
```

Có thể xác minh logger được gọi, cấu hình được đọc đúng và service dependency được sử dụng như mong đợi. Với test chỉ cần hành vi mặc định, dùng factory mock mặc định để giảm lượng setup.

### 6.4. Kiểm thử HTTP tới hệ thống ngoài

Nếu provider gọi Prometheus, GitHub hoặc một dịch vụ HTTP khác, dùng MSW để chặn request thật và trả response giả. Backstage cung cấp registerMswTestHooks để thiết lập và teardown lifecycle của MSW, đồng thời từ chối request không có rule mock.

Kiểm tra:

- URL, method và query parameters đúng.
- Authorization header được gửi theo contract.
- Response hợp lệ được chuyển thành domain model.
- Response 401/403/429/5xx được xử lý đúng.
- Timeout, malformed JSON và network error không làm test treo.
- Test không vô tình gửi request ra môi trường production.

Không chỉ mock method của HTTP client nếu mục tiêu là xác minh request thực tế. Intercept network giúp test cả URL, headers, serialization và error mapping.

### 6.5. Kiểm thử database và migration

Nếu module có migration hoặc query riêng, dùng TestDatabases từ @backstage/backend-test-utils để chạy trên những database engine mà package cam kết hỗ trợ. Tạo một instance TestDatabases cho mỗi test file vì database container có chi phí khởi tạo.

Kiểm tra:

- Migration chạy trên database trống.
- Migration có thể chạy lại theo cơ chế migration framework.
- Index, foreign key và unique constraint đúng.
- Query không phụ thuộc vào thứ tự dữ liệu.
- Tên bảng không va chạm với plugin đích hoặc module khác.
- Nâng cấp schema giữ dữ liệu hiện có.
- Rollback hoặc forward-fix có quy trình rõ ràng.

Test nhanh có thể dùng SQLite nếu đó là chế độ local của test harness; CI nên chạy thêm những engine production thực sự hỗ trợ. Không suy luận tính tương thích PostgreSQL chỉ từ test SQLite.

### 6.6. Kiểm thử service factory

Nếu extension cần custom backend service factory, dùng ServiceFactoryTester để khởi tạo service trong context có mock dependencies. Kiểm tra factory nhận đúng config, logger, database hoặc các service khác và trả implementation hoạt động đúng.

## 7. Quản lý tương thích giữa plugin và module

### 7.1. Extension point là public API

Module bên ngoài phụ thuộc vào extension point như một API contract. Khi plugin thay đổi interface, ID hoặc semantics của phương thức, các module đã phát hành có thể không compile hoặc không còn hoạt động.

Nên:

- Export extension point từ node library package của plugin.
- Giữ interface nhỏ và có kiểu dữ liệu rõ.
- Dùng ID ổn định, có namespace theo plugin và mục đích.
- Tránh expose class nội bộ, database schema hoặc implementation detail.
- Chỉ thêm phương thức cần thiết.
- Kiểm tra ID trùng và input không hợp lệ khi đăng ký.
- Viết integration test sử dụng module thực tế hoặc fixture module.

Nhiều extension point nhỏ với ít method thường dễ tiến hóa hơn một extension point lớn có nhiều chức năng không liên quan.

### 7.2. Thêm field và thay đổi interface

Khi có nhu cầu mới, ưu tiên thay đổi tương thích ngược:

- Thêm method optional hoặc capability mới có default behavior.
- Thêm field optional vào object input.
- Giữ nguyên tên method và ý nghĩa dữ liệu hiện có.
- Không đổi kiểu return từ synchronous sang asynchronous mà không có migration.
- Không biến field optional thành bắt buộc trong một release minor.
- Không thay đổi thứ tự hoặc semantics của callback mà module đang dựa vào.

Nếu interface cần thay đổi không tương thích, không sửa đột ngột extension point đang được sử dụng. Hãy deprecate extension point cũ và tạo extension point mới, ví dụ healthProvidersV2ExtensionPoint, rồi cho plugin hỗ trợ cả hai trong giai đoạn chuyển đổi.

### 7.3. Package boundary và dependency

Một module nên phụ thuộc vào node package chứa extension point, không phụ thuộc trực tiếp vào backend plugin package. Điều này giảm nguy cơ kéo thêm plugin instance hoặc tạo duplicate installation.

Kiểm tra trong package.json:

- peerDependencies: phiên bản Backstage/plugin library mà module kỳ vọng.
- dependencies: runtime dependency thực sự của module.
- exports: entry point public mà consumer được phép import.
- files: các file schema và artifact cần có khi publish.
- Version của plugin node package và module package có tương thích không.

Không dùng deep import vào file nội bộ như plugin-backend/dist/.... Chỉ import symbol từ public export của package.

### 7.4. Quy tắc versioning

| Thay đổi | Hướng xử lý version |
| --- | --- |
| Sửa lỗi không đổi contract | Patch |
| Thêm extension point hoặc capability tương thích | Minor |
| Deprecate API nhưng vẫn hỗ trợ API cũ | Minor, kèm migration note |
| Xóa API cũ hoặc đổi contract không tương thích | Major |
| Nâng peer dependency Backstage | Đánh giá release và compatibility matrix riêng |

Tuân theo version policy của monorepo và release process thực tế. Với package @internal, version có thể được quản lý đồng bộ theo workspace; với package publish cho cộng đồng, cần semver và peer dependency rõ ràng.

### 7.5. Deprecation và migration

Một quy trình đổi extension point nên gồm:

1. Công bố extension point mới và tài liệu migration.
2. Giữ extension point cũ trong thời gian chuyển tiếp.
3. Cho plugin nhận extension từ cả hai contract nếu có thể.
4. Cập nhật module nội bộ và ví dụ tích hợp.
5. Kiểm tra module cộng đồng hoặc consumer đã biết.
6. Ghi cảnh báo deprecation trong release notes.
7. Chỉ xóa extension point cũ ở major release khi đã có lộ trình rõ.

Nếu thay đổi chỉ ảnh hưởng module riêng trong tổ chức, vẫn cần thông báo owner, cập nhật peer dependency và chạy integration tests trước khi nâng version.

### 7.6. Tương thích lifecycle và startup failure

Module được khởi tạo trước plugin đích; nếu module đăng ký provider nhưng provider không thể kết nối tới hệ thống ngoài, cần quyết định đó là lỗi fatal hay chỉ làm module không hoạt động. Extension point dạng factory có thể nhận ExtensionPointFactoryContext và gọi reportModuleStartupFailure để gắn lỗi khởi tạo với module cung cấp extension, thay vì làm plugin đích thất bại toàn bộ.

Dùng cơ chế này khi extension được cô lập hợp lý và plugin vẫn có thể hoạt động mà không có module lỗi. Nếu plugin không thể bảo đảm tính đúng đắn khi thiếu extension bắt buộc, hãy fail startup rõ ràng. Không nuốt lỗi rồi để API trả dữ liệu sai hoặc thiếu mà không có tín hiệu vận hành.

### 7.7. Route và database của module cũng là contract

Nếu module bổ sung HTTP handler, dùng prefix /modules/<module-id>/... để tránh va chạm route với plugin hoặc module khác. Nếu module tạo bảng, prefix tên bảng bằng package/module ID để tránh trùng schema. Khi đổi path hoặc table name, phải có migration tương ứng và thông báo cho consumer nếu API đó được sử dụng bên ngoài.

## 8. Vận hành và chẩn đoán lỗi

### 8.1. Logging và observability

Mỗi module nên log thông tin đủ để nhận diện module và hành động đang thực hiện. Theo dõi:

- Plugin ID và module ID.
- Số extension đã đăng ký.
- Thời gian khởi tạo và thời gian kết nối provider.
- Lỗi cấu hình, lỗi authentication hoặc upstream.
- Trạng thái scheduled task nếu module dùng scheduler.
- Database migration version và kết quả.
- API error rate nếu module đăng ký route riêng.

Không log token, password, private key hoặc toàn bộ config object. Dùng structured log và correlation/request ID khi có.

### 8.2. Các triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Module không có tác dụng | Chưa được thêm vào backend instance | Kiểm tra backend.add(import(...)) và package entry point |
| Plugin không thấy provider/action | Extension point chưa được đăng ký hoặc module chưa init | Kiểm tra registerExtensionPoint, deps và module init |
| Module không tìm thấy extension point | Import sai node package hoặc sai public export | Kiểm tra package dependency và exports |
| Backend startup báo duplicate ID | Hai module đăng ký cùng provider/action ID | Đặt ID duy nhất hoặc xử lý collision rõ ràng |
| Plugin init trước khi module đăng ký xong | Module init không resolve đúng hoặc lifecycle bị hiểu sai | Hoàn tất đăng ký trong module init; không đăng ký sau startup |
| Config key bị từ chối | Thiếu schema hoặc sai kiểu dữ liệu | Kiểm tra configSchema và chạy config:check |
| Config production thiếu field | File config không được truyền vào CLI hoặc secret chưa inject | Kiểm tra tất cả --config và environment variables |
| Module không kết nối external service | Endpoint, credential, TLS hoặc network sai | Kiểm tra config và mock/real connectivity |
| HTTP handler bị 404 | Sai plugin prefix hoặc module route chưa được mount | Kiểm tra path và router service |
| HTTP handler xung đột | Nhiều module dùng route giống nhau | Dùng prefix riêng theo module ID |
| Migration lỗi khi deploy | Tên bảng trùng hoặc migration không tương thích | Kiểm tra namespace, migration order và DB engine |
| Module build lỗi sau upgrade | Extension point đổi type hoặc peer dependency lệch | Kiểm tra release notes, node package version và contract |
| Plugin chết do module lỗi | Startup error chưa được phân loại | Dùng module startup failure reporting hoặc fail rõ ràng theo mức bắt buộc |
| Test pass với SQLite nhưng lỗi production | SQL hoặc migration phụ thuộc engine | Chạy TestDatabases trên engine thực tế hỗ trợ |

### 8.3. Checklist trước release

- Plugin và module được cài trong cùng backend instance.
- pluginId và moduleId đúng, duy nhất.
- Extension point được export từ public node package.
- Module không import trực tiếp backend implementation của plugin đích.
- Tất cả extension được đăng ký trước khi module init hoàn tất.
- Config schema được publish cùng package.
- Secret không bị lộ trong frontend hoặc log.
- config:check chạy trên tất cả config file cần triển khai.
- Unit và integration tests kiểm tra extension registration.
- External HTTP được mock bằng MSW.
- Database migration được test trên engine hỗ trợ.
- Peer dependency và version compatibility đã được xác minh.
- Deprecation và migration note được cập nhật.
- Logs, metrics và startup failure có thể chẩn đoán.

## 9. Bài thực hành: mở rộng Service Health bằng Prometheus provider

### Bối cảnh

Developer Portal cần tổng hợp trạng thái của service từ Prometheus. Plugin service-health sở hữu API và UI; một backend module riêng tích hợp Prometheus để lấy dữ liệu. Nhóm Platform muốn có thể bật module theo môi trường, kiểm thử module độc lập và nâng cấp plugin mà không làm hỏng extension contract.

### Các bước thực hiện

1. Tạo node library package chứa HealthProvider và healthProvidersExtensionPoint.
2. Export extension point từ public entry point của node package.
3. Trong backend plugin, gọi registerExtensionPoint và lưu provider theo ID.
4. Trong plugin init, đọc danh sách provider đã đăng ký và cung cấp API để liệt kê hoặc truy vấn.
5. Tạo module prometheus-provider với createBackendModule.
6. Khai báo pluginId là service-health và moduleId là prometheus-provider.
7. Inject extension point và logger qua deps.
8. Đăng ký provider Prometheus trong module init.
9. Khai báo config schema cho endpoint, timeout và secret token.
10. Đọc config bằng coreServices.rootConfig; không log token.
11. Thêm module vào cùng backend instance với plugin service-health.
12. Viết unit test cho provider với HTTP client mock.
13. Viết integration test dùng startTestBackend và Supertest để xác minh provider xuất hiện.
14. Dùng MSW để kiểm tra request tới Prometheus và các response lỗi.
15. Nếu module có migration, chạy test database trên engine production hỗ trợ.
16. Chạy backstage-cli config:check với config local và production.
17. Thử đăng ký hai provider cùng ID để xác minh collision được phát hiện.
18. Thử module không có credential để xác minh startup failure hoặc trạng thái disabled theo thiết kế.
19. Thay đổi một field optional trong extension contract và kiểm tra module cũ vẫn chạy.
20. Ghi version, peer dependency và hướng dẫn migration trước khi phát hành.

### Tiêu chí hoàn thành

- Extension point có interface nhỏ, ID ổn định và public export.
- Plugin đăng ký implementation trước init.
- Module chỉ phụ thuộc node package của plugin đích.
- Module khởi tạo trước plugin và đăng ký provider trong init.
- Config schema xác thực endpoint, timeout và secret.
- Secret chỉ tồn tại ở backend và không xuất hiện trong log.
- Integration test xác minh module được plugin tiếp nhận.
- External HTTP test không gửi traffic thật ra ngoài.
- Database migration được kiểm tra trên engine được hỗ trợ.
- Collision, config error và startup failure có kết quả xác định.
- Có kế hoạch versioning/deprecation cho extension point.
- Có checklist release và hướng dẫn vận hành.

### Câu hỏi tự kiểm tra

1. Backend module khác backend plugin ở điểm nào?
2. Vì sao module phải cài cùng backend instance với plugin đích?
3. Extension point được tạo bằng API nào?
4. Vì sao extension point nên được export từ node library package?
5. Module có thể mở rộng nhiều plugin trong cùng một module không?
6. Vì sao tất cả module phải hoàn tất init trước plugin đích?
7. Khi nào nên dùng static configuration thay cho extension point?
8. configSchema trong package.json có vai trò gì?
9. @visibility secret và @deepVisibility secret khác nhau như thế nào?
10. startTestBackend giúp kiểm tra những hành vi nào?
11. Vì sao cần MSW khi test external HTTP?
12. Vì sao test SQLite chưa đủ để khẳng định migration PostgreSQL hoạt động?
13. Cách xử lý khi hai module đăng ký cùng một ID là gì?
14. Khi extension point có breaking change, nên tạo contract mới như thế nào?
15. Khi nào nên báo module startup failure thay vì làm plugin đích dừng khởi động?

## 10. Nguyên tắc quản lý cấu hình, kiểm thử và tương thích

- Dùng static configuration cho giá trị thay đổi theo môi trường; dùng extension point cho hành vi cần mở rộng bằng code.
- Thiết kế extension point có interface nhỏ, ID ổn định và public export rõ ràng.
- Cài module cùng backend instance với plugin đích và chỉ mở rộng một plugin.
- Hoàn tất đăng ký extension trong module init.
- Khai báo service dependency tường minh qua deps.
- Định nghĩa config schema trong package và kiểm tra bằng Backstage CLI.
- Giữ secret ở backend, dùng secret manager/environment và không log credentials.
- Test plugin cùng module trong startTestBackend, không chỉ test class riêng lẻ.
- Dùng mock services, Supertest, MSW và TestDatabases theo loại dependency.
- Kiểm tra xung đột ID, startup failure, migration và API contract.
- Quản lý peer dependencies, semver và public exports.
- Deprecate extension point cũ trước khi chuyển sang contract mới có breaking change.
- Duy trì route namespace và database namespace riêng cho module.
- Ghi release notes, migration guide và checklist vận hành cho mỗi lần nâng cấp.

## Tài liệu tham khảo

- [Backstage — Backend System](https://backstage.io/docs/backend-system/): kiến trúc plugin, module, service và cách xây dựng backend.
- [Backstage — Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/): thiết kế, đăng ký và quản lý extension point.
- [Backstage — Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/): module lifecycle, dependency và thứ tự khởi tạo.
- [Backstage — Building Backend Plugins and Modules](https://backstage.io/docs/next/backend-system/building-plugins-and-modules/index/): tạo plugin/module, HTTP handler và database access.
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/next/backend-system/building-plugins-and-modules/testing/): backend test harness, mock services, MSW, database tests và service factory tests.
- [Backstage — Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/): config schema, visibility và validation.
- [Backstage — Static Configuration](https://backstage.io/docs/conf/): cách cấu hình và kiểm tra config của Backstage.
- [Backstage — New Backend System](https://backstage.io/docs/plugins/new-backend-system/): backend features, services, modules và extension points.
- [Backstage — mockServices API](https://backstage.io/api/stable/variables/_backstage_backend-test-utils.index.mockServices.html): mock core services trong unit/integration tests.
- [Backstage — Setting up CI](https://backstage.io/docs/getting-started/ci/): xác thực config và build trong CI.
