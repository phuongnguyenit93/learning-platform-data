# Khởi tạo backend plugin và đăng ký vào backend instance

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** để tạo một cổng thông tin tự phục vụ. Khi portal cần tích hợp hệ thống CI/CD, SCM, Kubernetes hoặc một API nội bộ, đội Platform có thể đóng gói phần xử lý phía server thành một **backend plugin**.

Backend plugin cung cấp API và logic chạy phía server. Nó có thể đọc cấu hình, ghi log, truy cập database, xác thực request, gọi dịch vụ khác và đăng ký các HTTP route. Sau khi tạo plugin, cần thêm nó vào một **backend instance** để Backstage khởi tạo và phục vụ endpoint.

Bài học tập trung vào backend system hiện hành của Backstage. Người học sẽ thực hành:

1. Phân biệt backend instance, plugin, module và core service.
2. Tạo package backend plugin bằng Backstage CLI.
3. Khởi tạo plugin bằng `createBackendPlugin`.
4. Khai báo dependency và nhận service qua dependency injection.
5. Tạo HTTP router và đăng ký endpoint.
6. Thêm plugin vào backend bằng `backend.add`.
7. Đọc cấu hình, xử lý authentication và bảo vệ API.
8. Mở rộng plugin bằng module và extension point.
9. Kiểm thử endpoint, service và tương tác với hệ thống bên ngoài.
10. Hiểu cách duy trì plugin legacy trong giai đoạn migration.

## 2. Backend instance và backend plugin là hai thành phần khác nhau

**Backend instance** là đơn vị được đóng gói và triển khai. Nó kết nối các plugin, module và service factory cần thiết để tạo thành một backend hoạt động. Bản thân instance không chứa chức năng nghiệp vụ cụ thể.

**Backend plugin** cung cấp một nhóm chức năng độc lập. Ví dụ:

- Catalog backend quản lý Software Catalog API và quá trình xử lý entity.
- Scaffolder backend chạy tác vụ tạo repository và khởi tạo service.
- Kubernetes backend truy vấn Kubernetes API để hiển thị workload.
- Plugin nội bộ Release Insights cung cấp API đọc trạng thái phát hành từ hệ thống CI/CD.

Một backend instance có thể chứa nhiều plugin. Khi cần mở rộng hoặc cô lập tài nguyên, tổ chức cũng có thể triển khai nhiều backend instance riêng, ví dụ một backend cho Catalog và một backend cho Scaffolder.

~~~mermaid
flowchart TB
  Instance["Backend instance<br/>đơn vị triển khai"]
  Catalog["Catalog backend plugin"]
  Scaffolder["Scaffolder backend plugin"]
  Kubernetes["Kubernetes backend plugin"]
  Internal["Release Insights plugin"]
  Services["Core services<br/>logger / config / database / HTTP"]
  Instance --> Catalog
  Instance --> Scaffolder
  Instance --> Kubernetes
  Instance --> Internal
  Catalog --> Services
  Scaffolder --> Services
  Kubernetes --> Services
  Internal --> Services
~~~

Các plugin được thiết kế độc lập và giao tiếp với nhau qua HTTP/API. Không import trực tiếp implementation nội bộ của plugin khác để gọi logic nghiệp vụ. Nếu hai plugin cần chia sẻ chức năng, hãy thiết kế một API/service phù hợp hoặc dùng module để mở rộng plugin đích qua extension point.

## 3. Plugin, module và service

| Thành phần | Vai trò | Khi nào dùng |
| --- | --- | --- |
| **Backend instance** | Kết nối và khởi động các backend feature | Tạo ứng dụng backend để triển khai |
| **Backend plugin** | Cung cấp chức năng và API độc lập | Xây một tích hợp hoặc năng lực server-side |
| **Backend module** | Bổ sung hoặc thay đổi hành vi của một plugin qua extension point | Thêm processor, provider, action hoặc adapter vào plugin có sẵn |
| **Core service** | Cung cấp tiện ích dùng chung như logger, config, database, HTTP router | Plugin cần hạ tầng nền tảng |
| **Custom service** | Đóng gói một interface và implementation có thể được inject | Nhiều plugin cần dùng một capability nội bộ hoặc cần thay implementation |
| **Extension point** | Hợp đồng để module đăng ký chức năng với plugin đích | Plugin muốn cho phép mở rộng có kiểm soát |

Một module chỉ mở rộng một plugin đích và phải được cài trong cùng backend instance với plugin đó. Module tương tác với plugin thông qua extension point được plugin công bố; nó không gọi trực tiếp private implementation của plugin.

## 4. Tạo backend plugin package

Backstage khuyến nghị phát triển plugin trong một Backstage monorepo. Ngay cả khi chỉ xây một plugin, workspace chuẩn giúp quản lý package, dependency, test và build thống nhất.

Từ thư mục gốc của Backstage project, chạy:

~~~sh
yarn new
~~~

Chọn template `backend-plugin`, sau đó nhập thông tin plugin. CLI tạo package ở dạng:

~~~text
plugins/
└── release-insights-backend/
    ├── package.json
    ├── README.md
    ├── src/
    │   ├── plugin.ts
    │   └── index.ts
    └── dev/
        └── index.ts
~~~

Tên package thường có dạng:

~~~text
@internal/plugin-release-insights-backend
~~~

Một số quy ước:

- Plugin ID nên ngắn, viết thường và dùng kebab-case, ví dụ `release-insights`.
- Plugin ID không chứa hậu tố `-backend`.
- Plugin ID trong `createBackendPlugin` phải khớp ID của package sau khi bỏ scope và hậu tố package.
- Mỗi package backend plugin nên export plugin factory mặc định từ entry point.
- Không đặt tên plugin trùng với ID của plugin khác trong cùng backend.

CLI scaffold package và các file ban đầu. Hãy đọc cấu trúc được tạo trong workspace thật trước khi bổ sung dependency hoặc thay đổi template.

## 5. Khởi tạo plugin bằng createBackendPlugin

Backend system mới sử dụng `createBackendPlugin` để định nghĩa plugin. Plugin có ID và hàm `register`. Trong `register`, plugin khai báo các bước khởi tạo và dependency mà nó cần.

Ví dụ tối giản:

~~~ts
// src/plugin.ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const releaseInsightsPlugin = createBackendPlugin({
  pluginId: 'release-insights',
  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
      },
      async init({ logger }) {
        logger.info('Release Insights backend is starting');
      },
    });
  },
});
~~~

Export plugin factory mặc định:

~~~ts
// src/index.ts
export { releaseInsightsPlugin as default } from './plugin';
~~~

Khi được cài vào backend, plugin sẽ được khởi tạo trong quá trình gọi `backend.start()`. Tạo factory không tự chạy plugin và cũng không mở endpoint cho tới khi plugin được đăng ký trong backend instance.

## 6. Dependency injection và core services

Trong hệ thống cũ, backend thường tự tạo một `PluginEnvironment` rồi truyền thủ công logger, config, database, discovery và các dependency khác vào từng plugin. Backend system mới dùng **dependency injection**: plugin khai báo service reference mà nó cần trong `deps`; framework khởi tạo service và chuyển instance vào hàm `init`.

Ví dụ các core service thường gặp:

| Core service | Mục đích |
| --- | --- |
| `coreServices.logger` | Ghi log theo plugin |
| `coreServices.rootConfig` | Đọc cấu hình Backstage |
| `coreServices.httpRouter` | Đăng ký HTTP route của plugin |
| `coreServices.database` | Truy cập database dành cho plugin |
| `coreServices.cache` | Lưu dữ liệu cache |
| `coreServices.discovery` | Tìm base URL của backend plugin khác |
| `coreServices.auth` | Xác minh token và tạo token gọi dịch vụ |
| `coreServices.httpAuth` | Lấy credentials đã xác minh từ HTTP request |
| `coreServices.userInfo` | Đọc user entity reference và ownership refs |
| `coreServices.scheduler` | Đăng ký scheduled task |

Chỉ khai báo dependency mà plugin thực sự dùng. Điều này giúp thể hiện rõ ràng quan hệ phụ thuộc, cho phép framework kiểm tra thứ tự khởi tạo và giúp test thay service bằng mock.

### 6.1. Plugin-scoped và root-scoped service

Service reference có scope. Service có scope `plugin` thường được tạo riêng cho từng plugin; service có scope `root` được chia sẻ trong một backend instance. Ví dụ logger và HTTP router thường có ngữ cảnh plugin, trong khi một số service nền tảng được chia sẻ ở cấp backend.

Plugin không nên tự tạo một logger, database connection hoặc config loader riêng nếu core service đã cung cấp capability tương ứng. Dùng service chuẩn giúp plugin hoạt động nhất quán và dễ thay implementation khi cần.

### 6.2. Đọc cấu hình

Khai báo `coreServices.rootConfig` để đọc cấu hình:

~~~ts
deps: {
  config: coreServices.rootConfig,
  logger: coreServices.logger,
},
async init({ config, logger }) {
  const endpoint = config.getString('release-insights.endpoint');
  const timeoutMs = config.getOptionalNumber(
    'releaseInsights.timeoutMs',
  ) ?? 5000;

  logger.info('Release Insights endpoint configured: ' + endpoint);
  logger.debug('Request timeout: ' + timeoutMs);
}
~~~

Ví dụ cấu hình:

~~~yaml
release-insights:
  endpoint: https://releases.example.internal
  timeoutMs: 5000
~~~

Đặt cấu hình dưới một key riêng khớp với plugin ID hoặc quy ước package. Nếu plugin được phát hành để nhiều tổ chức sử dụng, hãy định nghĩa config schema cho các key cần thiết, mô tả kiểu dữ liệu và xác định key nào bắt buộc. Không ghi secret vào log; credential nên được cấp qua secret manager hoặc cơ chế cấu hình bảo mật của môi trường.

## 7. Tạo HTTP router và đăng ký endpoint

Một backend plugin thường cung cấp REST API. Dùng HTTP router service để đăng ký Express router:

~~~ts
// src/plugin.ts
import { Router } from 'express';
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const releaseInsightsPlugin = createBackendPlugin({
  pluginId: 'release-insights',
  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
        httpRouter: coreServices.httpRouter,
        config: coreServices.rootConfig,
      },
      async init({ logger, httpRouter, config }) {
        const router = Router();

        router.get('/health', (_req, res) => {
          res.status(200).json({ status: 'ok' });
        });

        router.get('/releases', async (_req, res) => {
          try {
            const endpoint = config.getString('release-insights.endpoint');

            // Tại đây gọi client nội bộ để lấy release data.
            // Ví dụ trả về một payload minh họa.
            const result = {
              source: endpoint,
              items: [],
            };

            res.status(200).json(result);
          } catch (error) {
            logger.error('Failed to load release data', error as Error);
            res.status(500).json({ error: 'Unable to load release data' });
          }
        });

        httpRouter.use(router);
      },
    });
  },
});
~~~

Với plugin ID `release-insights`, HTTP router service tự gắn prefix:

~~~text
/api/release-insights
~~~

Vì vậy hai route trong ví dụ có URL:

~~~text
GET /api/release-insights/health
GET /api/release-insights/releases
~~~

Không tự gắn lại prefix `/api/release-insights` vào Express router; làm vậy sẽ tạo đường dẫn lặp. Route nên mô tả phần path nằm sau prefix của plugin.

### 7.1. Tách router và nghiệp vụ

Trong plugin lớn hơn, không nên đặt toàn bộ logic trong `plugin.ts`. Có thể tách thành:

~~~text
src/
├── plugin.ts
├── index.ts
├── service/
│   ├── ReleaseClient.ts
│   └── ReleaseService.ts
└── router/
    └── createRouter.ts
~~~

Router chịu trách nhiệm nhận request, validate input, gọi service và tạo response. Service thực hiện nghiệp vụ và gọi hệ thống bên ngoài. API client chịu trách nhiệm giao tiếp HTTP, timeout, authentication và chuyển đổi response.

Thiết kế này giúp unit test nghiệp vụ mà không cần khởi động toàn bộ backend, đồng thời test router riêng qua HTTP.

## 8. Authentication và bảo vệ endpoint

Backend HTTP router của Backstage yêu cầu request đã được xác thực theo mặc định. Policy mặc định chấp nhận service credential và user credential, không chấp nhận limited access token. Framework xử lý việc xác minh trước khi request đến handler.

Vì vậy:

- Không tự parse Bearer token trong từng route nếu không có yêu cầu đặc biệt.
- Không log token, cookie hoặc authorization header.
- Không mở endpoint công khai chỉ để curl thử trong môi trường production.
- Không nhầm authentication với authorization: token hợp lệ chưa có nghĩa user được phép đọc mọi dữ liệu.

### 8.1. Chỉ mở public health endpoint khi thật sự cần

Nếu hạ tầng health probe cần gọi endpoint mà không có Backstage token, có thể cho phép unauthenticated access trên đúng route health:

~~~ts
httpRouter.addAuthPolicy({
  path: '/health',
  allow: 'unauthenticated',
});
~~~

Path trong policy được tính tương đối với router của plugin. Chỉ áp dụng policy này cho endpoint không trả dữ liệu nhạy cảm và không cho phép thực hiện nghiệp vụ. Không mở public access cho route releases hoặc các API khác.

### 8.2. Đọc credentials và danh tính người dùng

Khi nghiệp vụ cần biết request được gọi bởi user hay service, inject `coreServices.httpAuth`. Framework đã xác minh credentials; plugin có thể lấy credentials từ request:

~~~ts
const credentials = await httpAuth.credentials(req, {
  allow: ['user'],
});
~~~

Tùy chọn `allow: ['user']` giới hạn route cho user credential. Nếu endpoint chấp nhận cả user và service credential, không đặt giới hạn này. Khi cần thông tin user entity reference hoặc danh sách entity mà user sở hữu, dùng `coreServices.userInfo` cùng credentials đã xác minh.

Chỉ lấy identity khi nghiệp vụ thực sự cần. Đối với nhiều endpoint, để HTTP router enforce authentication mặc định là đủ.

### 8.3. Gọi plugin khác theo danh tính người gọi

Khi plugin gọi một Backstage plugin khác thay mặt người dùng, hãy chuyển tiếp credentials theo mô hình service-to-service auth:

1. Lấy credentials đã xác minh từ request bằng `httpAuth.credentials(req)`.
2. Dùng `auth.getPluginRequestToken` với `onBehalfOf` là credentials đó và `targetPluginId` là plugin đích.
3. Dùng token được cấp để gọi API của plugin đích.

Ví dụ khung:

~~~ts
const credentials = await httpAuth.credentials(req);
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: credentials,
  targetPluginId: 'catalog',
});
~~~

Không tự tạo service token không gắn với người gọi khi request cần tuân theo quyền của user. Việc chuyển tiếp credentials giúp plugin đích thực hiện kiểm tra authorization trong đúng ngữ cảnh.

## 9. Đăng ký plugin vào backend instance

Sau khi package có default export, thêm package làm dependency của backend workspace:

~~~sh
yarn --cwd packages/backend add @internal/plugin-release-insights-backend@^0.1.0
~~~

Sau đó đăng ký plugin trong `packages/backend/src/index.ts`:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-app-backend'));
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@internal/plugin-release-insights-backend'));

backend.start();
~~~

`backend.add` chấp nhận feature reference hoặc dynamic import. Dùng dynamic import theo package entry point là cách phổ biến để cài plugin trong monorepo. Package phải export plugin factory mặc định; nếu không, backend không thể tải feature theo quy ước này.

### 9.1. Điều gì xảy ra khi gọi backend.start()?

Tạo backend instance và gọi `backend.add` chỉ đăng ký feature. Công việc khởi tạo được thực hiện khi gọi `backend.start()`:

1. Backend resolve các plugin, module và service factory.
2. Framework kiểm tra dependency graph và phát hiện xung đột hoặc circular dependency.
3. Các service cần thiết được khởi tạo.
4. Module mở rộng plugin được khởi tạo trước plugin đích.
5. Plugin chạy init handler và đăng ký route hoặc resource.
6. Backend bắt đầu phục vụ request khi quá trình startup hoàn tất.

Startup result chứa trạng thái và thời gian khởi tạo theo plugin/module. Nếu startup thất bại, lỗi có thông tin kết quả để xác định feature nào không khởi động được.

### 9.2. Một backend hay nhiều backend?

Đối với portal nhỏ hoặc giai đoạn đầu, có thể cài các plugin trong một backend instance. Khi cần scale hoặc cô lập quyền và tài nguyên, có thể chia backend theo nhóm chức năng:

- Catalog backend phục vụ entity ingestion và query.
- Scaffolder backend chạy tác vụ tạo repository hoặc deploy.
- Integration backend kết nối hệ thống có credential nhạy cảm.

Plugin giao tiếp qua HTTP nên có thể được triển khai ở backend instance khác nhau. Khi tách deployment, cần kiểm tra discovery, base URL, service-to-service authentication, network policy, database và monitoring.

## 10. Mở rộng plugin bằng backend module và extension point

Nếu chỉ cần cấu hình endpoint, timeout hoặc feature flag, static config thường là đủ. Nếu muốn cho plugin khác hoặc module bổ sung hành vi có cấu trúc, hãy cung cấp **extension point**.

Ví dụ Catalog cho phép module đăng ký entity provider hoặc processor thông qua extension point. Scaffolder cho phép module thêm custom action. Plugin nội bộ có thể thiết kế extension point để nhận provider hoặc strategy mà không cần sửa code lõi.

### 10.1. Extension point là hợp đồng mở rộng

Extension point gồm một interface và reference được tạo bằng `createExtensionPoint`. Plugin đăng ký implementation bằng `env.registerExtensionPoint`; module inject reference này rồi gọi method đã được plugin công bố.

Nguyên tắc thiết kế:

- Export extension point từ package library/node của plugin, không buộc module import trực tiếp plugin implementation package.
- Đặt ID duy nhất và ổn định cho extension point.
- Giữ interface nhỏ, tập trung vào một capability.
- Kiểm tra duplicate registration và input không hợp lệ.
- Chỉ expose API mà plugin thật sự muốn hỗ trợ lâu dài.

### 10.2. Tạo module

Tạo package bằng:

~~~sh
yarn new
~~~

Chọn template `backend-module`. Package có dạng:

~~~text
plugins/
└── catalog-backend-module-release-provider/
~~~

Module khai báo plugin đích và module ID:

~~~ts
import { createBackendModule } from '@backstage/backend-plugin-api';
import { catalogProcessingExtensionPoint } from '@backstage/plugin-catalog-node';
import { ReleaseEntityProcessor } from './ReleaseEntityProcessor';

export const releaseProviderModule = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'release-provider',
  register(env) {
    env.registerInit({
      deps: {
        catalog: catalogProcessingExtensionPoint,
      },
      async init({ catalog }) {
        catalog.addProcessor(new ReleaseEntityProcessor());
      },
    });
  },
});
~~~

Trong ví dụ này, module mở rộng Catalog và dùng extension point do package `@backstage/plugin-catalog-node` công bố. Module không import trực tiếp `@backstage/plugin-catalog-backend`.

Backend system khởi tạo module trước plugin đích. Nhờ vậy, khi Catalog chạy init, processor đã được module đăng ký và có thể được sử dụng trong quá trình xử lý entity.

Đăng ký cả plugin đích và module trong cùng backend:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@internal/plugin-catalog-backend-module-release-provider'));
~~~

Module chỉ có ý nghĩa khi plugin đích cũng có trong backend instance. Mỗi module chỉ nhắm tới một plugin, nhưng có thể dùng nhiều extension point của chính plugin đó.

## 11. Database và tài nguyên dùng chung

Nếu plugin cần lưu trạng thái, inject `coreServices.database`. Database service cung cấp kết nối database theo ngữ cảnh plugin và hỗ trợ các môi trường database mà Backstage cấu hình.

Một số nguyên tắc:

- Không dùng chung bảng với plugin khác.
- Đặt tên bảng có prefix theo package/plugin để tránh xung đột.
- Viết migration có thể chạy lặp an toàn và có thứ tự rõ ràng.
- Dùng transaction khi một nghiệp vụ cập nhật nhiều bản ghi.
- Không lưu secret thô nếu có thể dùng secret manager hoặc hệ thống credential riêng.
- Đóng resource do plugin tự tạo khi backend shutdown; dùng lifecycle service khi cần gắn cleanup vào vòng đời.

Với module có migration riêng, module dùng cùng logical database của plugin đích. Vì vậy, tên bảng và migration state table cần có prefix riêng, tránh đè lên migration của plugin.

Không cần tạo database riêng cho mọi plugin. Quyết định tách database dựa trên yêu cầu isolation, tải, dữ liệu nhạy cảm và quy trình backup/restore.

## 12. Kiểm thử backend plugin

Backstage cung cấp package `@backstage/backend-test-utils` để chạy plugin trong test harness với mock core services.

### 12.1. Test HTTP endpoint bằng startTestBackend

Ví dụ:

~~~ts
import { mockServices, startTestBackend } from '@backstage/backend-test-utils';
import request from 'supertest';
import { releaseInsightsPlugin } from './plugin';

describe('releaseInsightsPlugin', () => {
  it('serves release data endpoint', async () => {
    const fakeConfig = {
      'release-insights': {
        endpoint: 'https://releases.example.test',
      },
    };

    const { server } = await startTestBackend({
      features: [
        releaseInsightsPlugin(),
        mockServices.rootConfig.factory({ data: fakeConfig }),
      ],
    });

    const response = await request(server)
      .get('/api/release-insights/releases');

    expect(response.status).toBe(200);
    expect(response.body.items).toEqual([]);
  });
});
~~~

Đây là khung minh họa dùng test backend harness và các mock service mặc định. Nếu plugin giới hạn endpoint cho một loại credential cụ thể, hãy cấu hình mock auth service hoặc fixture tương ứng và kiểm tra cả trường hợp không có quyền.

### 12.2. Mock core services

`mockServices` cung cấp factory/mock cho nhiều core service như logger, root config, URL reader, database, auth, discovery và scheduler. Dùng mock để:

- Cấp cấu hình kiểm thử.
- Xác minh plugin ghi log ở tình huống cần thiết.
- Kiểm tra plugin gọi URL reader hoặc discovery đúng tham số.
- Mô phỏng lỗi database hoặc service.
- Thay dependency bên ngoài bằng implementation có kiểm soát.

### 12.3. Kiểm thử HTTP client với MSW

Nếu plugin gọi API bên ngoài, nên dùng `msw` để chặn HTTP request thật và trả response giả lập. Cách này kiểm tra client, URL, header, auth và xử lý lỗi mà không phụ thuộc dịch vụ production.

Không để test gửi request thật ra Internet hoặc hệ thống nội bộ. Cấu hình test hooks để request không khớp mock rule bị từ chối.

### 12.4. Kiểm thử database

`TestDatabases` trong backend test utils hỗ trợ chạy test với database thật qua Testcontainers. Có thể kiểm tra migration, query và transaction trên các database mà plugin tuyên bố hỗ trợ. Local test có thể dùng SQLite để chạy nhanh; CI có thể kiểm tra thêm PostgreSQL/MySQL nếu đó là các database được hỗ trợ.

### 12.5. Những trường hợp cần có test

- Endpoint thành công và response schema.
- Request thiếu hoặc sai input.
- User/service credentials không hợp lệ hoặc không đủ quyền.
- Upstream timeout, 4xx, 5xx và rate limit.
- Config bắt buộc bị thiếu hoặc sai kiểu.
- Database migration và transaction rollback.
- Duplicate registration hoặc dependency startup failure.
- Shutdown cleanup nếu plugin tạo resource nền.

## 13. Chạy plugin trong môi trường phát triển

Backend plugin template hiện đại có thể có development backend riêng trong thư mục `dev`. Ví dụ:

~~~ts
// dev/index.ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
backend.add(import('../src'));
backend.start();
~~~

Development backend là một backend instance nhỏ để chạy plugin độc lập trong lúc phát triển. Nó có thể dùng default service factories; nếu cần dữ liệu giả, đăng ký mock service factory phù hợp.

Từ thư mục package plugin, chạy lệnh start được template tạo sẵn:

~~~sh
yarn start
~~~

Kiểm tra endpoint theo plugin ID và route đã đăng ký, ví dụ:

~~~sh
curl http://localhost:7007/api/release-insights/health
~~~

Nếu route yêu cầu authentication, cần gửi credentials hợp lệ. Chỉ endpoint được chủ động mở bằng auth policy mới có thể gọi mà không cần token.

## 14. Migration từ backend system cũ

Backstage khuyến nghị các plugin và deployment chuyển sang backend system mới. Tuy nhiên, có thể chia migration thành hai phần:

1. **Migrate backend instance:** thay cách wiring plugin và dependency trong `packages/backend`.
2. **Migrate từng plugin:** chuyển plugin từ router/options và `PluginEnvironment` cũ sang `createBackendPlugin`, core services và extension points.

Hai việc này không nhất thiết phải hoàn thành cùng lúc.

### 14.1. Dùng legacyPlugin như cầu nối tạm thời

Trong quá trình chuyển backend instance, plugin cũ có thể được gắn qua helper:

~~~ts
import { createBackend } from '@backstage/backend-defaults';
import { legacyPlugin } from '@backstage/backend-common';

const backend = createBackend();
backend.add(legacyPlugin('todo', import('./plugins/todo')));
backend.start();
~~~

`legacyPlugin` giúp adapter các dependency cũ và đăng ký router vào backend system mới. Đây là giải pháp chuyển tiếp, không phải kiến trúc đích cho plugin mới.

### 14.2. Chuyển plugin cũ sang createBackendPlugin

Khi migrate plugin:

1. Xác định dependency đang nhận qua `PluginEnvironment`.
2. Ánh xạ từng dependency sang core service hoặc custom service reference.
3. Chuyển logic khởi tạo vào `register` và `env.registerInit`.
4. Đăng ký route qua `coreServices.httpRouter`.
5. Chuyển auth/token handling sang `auth`, `httpAuth` và `userInfo` khi phù hợp.
6. Tách extension point nếu module cần mở rộng plugin.
7. Cập nhật test và dev backend.
8. Deprecate legacy exports sau khi adopter có thời gian chuyển đổi.

`@backstage/backend-common` đã bị deprecated trong quá trình chuyển sang backend system mới. Với plugin mới, không bắt đầu bằng legacy `createPlugin`, `PluginEnvironment` hoặc tự wiring dependency thủ công.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Backend khởi động nhưng plugin không có route | Plugin chưa được thêm vào backend hoặc package không export default plugin | Kiểm tra dependency, entry point và `backend.add` |
| Lỗi không tìm thấy plugin package | Package chưa được cài vào workspace backend hoặc tên package sai | Kiểm tra package.json và cài dependency |
| Plugin ID bị xung đột | Hai plugin dùng cùng ID | Đặt ID duy nhất, khớp package naming convention |
| Dependency không được inject | Thiếu service reference trong `deps` hoặc import sai reference | Khai báo dependency trong registerInit |
| Startup báo circular dependency | Các feature phụ thuộc vòng lặp | Tách trách nhiệm hoặc thay quan hệ bằng HTTP/API |
| Route trả 401 | Request thiếu credentials hợp lệ | Dùng Backstage auth flow và kiểm tra token |
| Route trả 403 | User/service không có quyền nghiệp vụ | Kiểm tra authorization và permission policy |
| Health probe trả 401 | Route health vẫn dùng auth mặc định | Chỉ mở auth policy cho health path nếu policy cho phép |
| Config key không tìm thấy | app-config thiếu key hoặc key path sai | Kiểm tra config schema và plugin config prefix |
| API ngoài timeout | Network, DNS hoặc timeout client | Kiểm tra kết nối, timeout và retry policy |
| Test endpoint không khởi động | Thiếu mock service hoặc feature dependency | Bổ sung mockServices factory |
| Test vô tình gọi API thật | HTTP request chưa được intercept | Dùng MSW và từ chối request không có mock |
| Module không chạy | Plugin đích không được cài hoặc moduleId/extension point sai | Cài module cùng backend với plugin và kiểm tra contract |
| Migration table bị xung đột | Tên bảng/migration state table không được namespace | Dùng prefix riêng cho package/plugin |

### Quy trình chẩn đoán

1. Xác nhận package tồn tại trong workspace và dependency đã được cài.
2. Kiểm tra default export của plugin package.
3. Kiểm tra plugin đã được đăng ký bằng `backend.add`.
4. Đọc backend startup result để xác định feature nào lỗi.
5. Kiểm tra dependency injection và config.
6. Gọi đúng URL có prefix `/api/<pluginId>`.
7. Kiểm tra auth policy, credentials và authorization.
8. Xem log plugin và lỗi từ hệ thống ngoài.
9. Tái hiện bằng `startTestBackend` trước khi điều tra môi trường production.

## 16. Bài tập thực hành

**Tình huống:** DEVOPS_BACKSTAGE cần một backend plugin tên `release-insights` để đọc thông tin release từ API CI/CD nội bộ và hiển thị danh sách deployment theo service.

**Yêu cầu:**

1. Tạo package bằng `yarn new` với template backend-plugin.
2. Đặt package name và plugin ID theo quy ước.
3. Tạo plugin bằng `createBackendPlugin`.
4. Inject logger, rootConfig và httpRouter.
5. Đọc endpoint và timeout từ app-config.
6. Tạo GET route `/releases` và trả JSON theo response contract.
7. Bảo vệ route bằng authentication mặc định.
8. Nếu cần health probe công khai, chỉ mở riêng route `/health`.
9. Thêm plugin vào `packages/backend/src/index.ts` bằng `backend.add(import(...))`.
10. Kiểm tra URL `/api/release-insights/releases`.
11. Viết test bằng `startTestBackend`, `mockServices` và `supertest`.
12. Mock API CI/CD bằng MSW; kiểm tra timeout, 401, 403 và 5xx.
13. Thêm module Catalog để bổ sung release metadata nếu có extension point phù hợp.
14. Viết README mô tả config, API, auth, test và cách chạy local.

**Tiêu chí hoàn thành:** Plugin được khởi tạo trong backend instance; endpoint hoạt động với credentials hợp lệ; config được inject đúng; lỗi upstream không làm lộ secret; test không gọi hệ thống thật; module mở rộng plugin qua extension point và không phụ thuộc private implementation.

## 17. Checklist trước production

- [ ] Plugin có package name và plugin ID duy nhất.
- [ ] Plugin được tạo bằng `createBackendPlugin`.
- [ ] Entry point export default plugin factory.
- [ ] Chỉ inject core service cần thiết.
- [ ] Config có schema, giá trị bắt buộc và default hợp lý.
- [ ] HTTP route được đăng ký qua `coreServices.httpRouter`.
- [ ] Route không lặp prefix `/api/<pluginId>`.
- [ ] Authentication mặc định được giữ cho API nghiệp vụ.
- [ ] Authorization được kiểm tra khi endpoint truy cập dữ liệu theo user/team.
- [ ] Public health endpoint, nếu có, chỉ mở đúng path và không trả dữ liệu nhạy cảm.
- [ ] Token và secret không xuất hiện trong log hoặc response.
- [ ] Outbound HTTP client có timeout và xử lý lỗi.
- [ ] Database table/migration có prefix riêng.
- [ ] Module được cài cùng plugin đích và dùng extension point công khai.
- [ ] Test dùng startTestBackend, mockServices và supertest.
- [ ] Remote HTTP được mock bằng MSW.
- [ ] Có kiểm tra startup result, log, health và shutdown behavior.
- [ ] Có hướng dẫn deploy, config, monitoring và rollback.

## 18. Ghi nhớ

Backend instance là đơn vị triển khai; backend plugin cung cấp chức năng server-side; module mở rộng một plugin qua extension point; core services cung cấp logger, config, database, HTTP router và authentication. Để tạo plugin mới, scaffold package bằng Backstage CLI, định nghĩa `createBackendPlugin`, khai báo dependency trong `registerInit`, đăng ký route qua `coreServices.httpRouter` và export plugin factory mặc định. Thêm package vào backend instance bằng `backend.add(import(...))` rồi gọi `backend.start()` để framework resolve dependency và khởi tạo feature. Giữ authentication mặc định, kiểm thử bằng backend test harness và dùng legacy adapter chỉ như cầu nối khi migrate plugin cũ. Đây là nền tảng để DEVOPS_BACKSTAGE phát triển tích hợp nội bộ có cấu trúc, dễ kiểm thử và dễ vận hành.

## Tài liệu tham khảo

- [Backstage — Backend System](https://backstage.io/docs/backend-system/)
- [Backstage — Backend Instances](https://backstage.io/docs/backend-system/architecture/backends/)
- [Backstage — Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/)
- [Backstage — Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/)
- [Backstage — HTTP Router Service](https://backstage.io/docs/backend-system/core-services/http-router/)
- [Backstage — HTTP Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
- [Backstage — Root Config Service](https://backstage.io/docs/backend-system/core-services/root-config/)
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — Migrating your Backend to the New Backend System](https://backstage.io/docs/backend-system/building-backends/migrating/)
- [Backstage — Migrating your Backend Plugin to the New Backend System](https://backstage.io/docs/backend-system/building-plugins-and-modules/migrating/)
