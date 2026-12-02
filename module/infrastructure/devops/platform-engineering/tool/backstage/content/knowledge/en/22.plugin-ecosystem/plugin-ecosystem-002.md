# Kiểm tra hệ thống frontend và backend mà plugin hỗ trợ

## Mục tiêu học tập

Sau bài học thuộc chương **Hệ sinh thái plugin**, bạn có thể:

1. Phân biệt frontend plugin, backend plugin, plugin full-stack và module mở rộng.
2. Xác định plugin hỗ trợ frontend system cũ, frontend system mới, backend system cũ hay backend system mới.
3. Đọc `package.json`, `backstage.json`, peer dependencies, exports và changelog để đánh giá khả năng tương thích.
4. Kiểm tra phiên bản Backstage mà plugin đã được thử nghiệm.
5. Hiểu vai trò của `createFrontendPlugin`, `createBackendPlugin`, `createBackendModule` và các compatibility wrapper.
6. Phân biệt tương thích với Backstage framework và tương thích với hệ thống bên ngoài mà plugin tích hợp.
7. Lập ma trận kiểm thử trước khi đưa plugin vào portal production.

Trong mô-đun **DEVOPS_BACKSTAGE**, hệ sinh thái plugin giúp portal kết nối Software Catalog, TechDocs, CI/CD, Kubernetes, quan sát hệ thống, bảo mật và các dịch vụ nội bộ. Một plugin có thể cung cấp giao diện, API backend hoặc cả hai. Khi chọn plugin, đội Platform cần biết chính xác nó hỗ trợ hệ thống frontend và backend nào, tương thích với release Backstage nào, và có những thành phần nào phải cài thêm.

Điểm quan trọng là khả năng tương thích frontend và backend là hai trục độc lập. Một plugin có thể chạy được trên frontend system mới nhưng backend vẫn cần compatibility wrapper; plugin khác có backend đã chuyển sang hệ thống mới nhưng giao diện vẫn chỉ hỗ trợ frontend cũ. Vì vậy, không thể kết luận plugin tương thích toàn bộ chỉ từ tên package hoặc một dòng phiên bản trong README.

## 1. Plugin Backstage gồm những phần nào?

Backstage chia ứng dụng thành frontend app, backend service và các plugin bổ sung. Frontend hiển thị trang, navigation, card và thành phần tương tác. Backend thực hiện nghiệp vụ, truy cập dữ liệu, xác thực với dịch vụ bên ngoài và cung cấp API. Plugin có thể chỉ nằm ở một phía hoặc bao gồm cả hai.

```mermaid
flowchart TB
  APP["Backstage application"]
  subgraph FE["Frontend"]
    FECORE["Frontend app / extension tree"]
    FEP["Frontend plugin"]
    FEUI["Pages, routes, cards, APIs"]
    FECORE --> FEP --> FEUI
  end
  subgraph BE["Backend"]
    BEAPP["Backend instance"]
    BEP["Backend plugin"]
    BEM["Backend module"]
    API["HTTP API / services"]
    BEAPP --> BEP --> API
    BEAPP --> BEM
    BEM -->|"extension point"| BEP
  end
  EXT["External system<br/>Git, CI/CD, Kubernetes, cloud"]
  APP --> FECORE
  APP --> BEAPP
  API <--> EXT
  FEUI -->|"HTTP request"| API
```

Một plugin logic có thể được phát hành thành nhiều package:

| Package suffix | Vai trò | Thường được cài ở đâu? |
| --- | --- | --- |
| `plugin-<id>` | Mã frontend chính | `packages/app` |
| `plugin-<id>-backend` | Backend plugin chính | `packages/backend` |
| `plugin-<id>-react` | Component, hook và tiện ích dùng chung cho frontend | Là dependency của frontend plugins |
| `plugin-<id>-node` | Tiện ích dùng chung cho backend plugins/modules | Là dependency của backend packages |
| `plugin-<id>-common` | Model, type và tiện ích dùng được ở cả frontend/backend | Là dependency dùng chung |
| `plugin-<id>-module-<name>` | Module mở rộng frontend plugin | `packages/app` |
| `plugin-<id>-backend-module-<name>` | Module mở rộng backend plugin | `packages/backend` |

Không phải plugin nào cũng có đủ các package trên. Ví dụ một plugin chỉ hiển thị dữ liệu tĩnh có thể không cần backend; một module bổ sung Catalog Entity Provider có thể chỉ có backend module mà không có trang UI riêng.

### Nhận diện loại plugin qua package

Ví dụ:

- `@backstage/plugin-catalog` là package frontend của Catalog.
- `@backstage/plugin-catalog-backend` là backend plugin.
- `@backstage/plugin-catalog-backend-module-github` là module bổ sung khả năng lấy entity từ GitHub cho Catalog backend.
- `@backstage/plugin-catalog-react` chứa các thành phần React dùng chung cho những phần giao diện liên quan Catalog.

Tên package là dấu hiệu ban đầu, không phải bằng chứng cuối cùng. Hãy kiểm tra `package.json`, README và tài liệu cài đặt để biết package có thực sự là frontend plugin, backend plugin hay module.

## 2. Hai trục tương thích cần kiểm tra

Backstage có hệ thống frontend cũ và hệ thống frontend mới; backend cũng có hệ thống cũ và hệ thống mới. Khi đánh giá plugin, cần ghi kết quả riêng cho từng trục.

### Frontend system

| Frontend system | Dấu hiệu trong code | Cách tích hợp thường gặp |
| --- | --- | --- |
| Legacy frontend system | `createPlugin` từ `@backstage/core-plugin-api`, `createRoutableExtension`, `RouteRef`, `FlatRoutes` | Import component/plugin và khai báo route trong app |
| New frontend system | `createFrontendPlugin` từ `@backstage/frontend-plugin-api`, extension blueprints, `PageBlueprint` | Cài feature qua feature discovery hoặc `features` trong `createApp` |

Frontend system mới biểu diễn page, route, API và các phần giao diện dưới dạng extensions. Plugin mới tạo bằng `createFrontendPlugin`; plugin legacy thường dùng `createPlugin` và các extension kiểu cũ.

Với plugin được phát hành để nhiều Backstage app cùng sử dụng, tài liệu migration khuyến nghị giữ entry point legacy trong khi bổ sung hỗ trợ frontend system mới, thường qua subpath `/alpha` trong giai đoạn chuyển đổi. Plugin chỉ dùng nội bộ cho một app có thể chọn migrate toàn bộ nếu không cần duy trì tương thích với app khác.

### Backend system

| Backend system | Dấu hiệu trong code | Cách tích hợp thường gặp |
| --- | --- | --- |
| Legacy backend system | `createPlugin`, `createRouter`, `PluginEnvironment`, router factory | Backend tự import router và wiring dependencies |
| New backend system | `createBackendPlugin`, `createBackendModule`, core services, extension points | Dùng `createBackend()` rồi `backend.add(import(...))` |

Backend system mới có kiến trúc plugin, module và service. Backend plugin cung cấp chức năng nền; backend module mở rộng plugin thông qua extension point. Module phải chạy cùng backend instance với plugin mà nó mở rộng.

### Ma trận tương thích

| Frontend của app | Backend của app | Plugin được kiểm tra | Cách xử lý |
| --- | --- | --- | --- |
| Legacy | Legacy | Plugin legacy ở cả hai phía | Tích hợp theo README của plugin |
| New | New | Plugin hỗ trợ cả hai hệ thống mới | Cài frontend feature và backend plugin/module theo tài liệu hiện hành |
| New | New | Frontend legacy, backend mới | Dùng frontend conversion utility nếu phù hợp; backend cài trực tiếp |
| New | New | Frontend mới, backend legacy | Dùng `legacyPlugin` bridge nếu plugin chưa migrate backend; lên kế hoạch chuyển đổi |
| Legacy | New | Frontend legacy, backend mới | Frontend cài theo legacy route; backend cài trực tiếp nếu đã hỗ trợ new backend |
| New | Legacy | Frontend mới, backend legacy | Cài frontend feature mới; dùng `legacyPlugin` bridge cho backend nếu cần |

Ma trận này mô tả hướng kiểm tra, không khẳng định mọi tổ hợp đều được plugin cụ thể hỗ trợ. Kết quả cuối cùng phụ thuộc package, export, dependency và hướng dẫn của từng plugin.

## 3. Kiểm tra plugin hỗ trợ frontend system nào

### Kiểm tra cách plugin được khai báo

Với legacy frontend plugin, thường thấy:

```ts
import { createPlugin, createRoutableExtension } from '@backstage/core-plugin-api';

export const releasePlugin = createPlugin({
  id: 'release',
  routes: {
    root: rootRouteRef,
  },
});

export const ReleasePage = releasePlugin.provide(
  createRoutableExtension({
    name: 'ReleasePage',
    component: () => import('./components/ReleasePage').then(m => m.ReleasePage),
    mountPoint: rootRouteRef,
  }),
);
```

Với new frontend system, plugin được tạo bằng `createFrontendPlugin` và cung cấp extensions:

```tsx
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';
import { PageBlueprint } from '@backstage/frontend-plugin-api/alpha';

const releasePage = PageBlueprint.make({
  params: {
    path: '/releases',
    loader: () => import('./components/ReleasePage').then(m => <m.ReleasePage />),
  },
});

const releasePlugin = createFrontendPlugin({
  pluginId: 'release',
  extensions: [releasePage],
});

export default releasePlugin;
```

Ví dụ minh họa cách tổ chức plugin; một số blueprint hoặc export có thể thuộc `/alpha` tùy phiên bản. Hãy đối chiếu export path và release stage thực tế của package.

### Kiểm tra package exports

Mở `package.json` của plugin và kiểm tra:

- `exports["."]`: entry point mặc định.
- `exports["./alpha"]`: entry point alpha nếu plugin cung cấp new frontend system hoặc API alpha.
- `typesVersions`: ánh xạ type declarations cho subpath exports.
- `peerDependencies`: các API frontend mà plugin yêu cầu.

Ví dụ cấu trúc exports:

```json
{
  "name": "@acme/plugin-release",
  "exports": {
    ".": "./src/index.ts",
    "./alpha": "./src/alpha.tsx",
    "./package.json": "./package.json"
  }
}
```

Việc có `./alpha` chỉ cho biết package có entry point alpha. Nó không tự chứng minh entry point đó hỗ trợ toàn bộ frontend system mới. Mở file entry point và xác nhận nó export `createFrontendPlugin` hoặc plugin instance theo API mới.

### Kiểm tra bảng hỗ trợ của Community Plugins

Repository `backstage/community-plugins` có bảng compatibility cho new frontend system. Bảng thường có các cột:

| Cột | Ý nghĩa |
| --- | --- |
| `package` | Tên package |
| `role` | Frontend plugin hoặc frontend plugin module |
| `supported` | Plugin đã khai báo hỗ trợ new frontend system |
| `Tested with Backstage version` | Phiên bản Backstage được dùng khi kiểm thử |
| `alpha` | Hỗ trợ new frontend system được export dưới `/alpha` |
| `readme` | Tài liệu cài đặt của package |

Nếu cột `supported` trống, không được tự suy ra plugin tương thích. Đọc README, package export và test của plugin để xác định trạng thái. Bảng được cập nhật tự động từ repository nên có thể thay đổi theo thời gian; hãy kiểm tra lại tại thời điểm triển khai.

### Cài frontend plugin để thử nghiệm

Với legacy frontend app, cài package vào app:

```bash
yarn --cwd packages/app add @backstage-community/plugin-release
```

Sau đó import page/plugin và khai báo route theo README của plugin. Ví dụ:

```tsx
import { ReleasePage } from '@backstage-community/plugin-release';

<FlatRoutes>
  <Route path="/releases" element={<ReleasePage />} />
</FlatRoutes>
```

Với new frontend app, nếu plugin có feature export:

```bash
yarn --cwd packages/app add @backstage-community/plugin-release
```

App có cấu hình feature discovery sau và được build bằng `@backstage/cli` có thể tự khám phá plugin từ dependency của app:

```yaml
app:
  packages: all
```

Nếu cài thủ công:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import releasePlugin from '@backstage-community/plugin-release/alpha';

const app = createApp({
  features: [releasePlugin],
});

export default app.createRoot();
```

Đường dẫn `/alpha` chỉ là ví dụ. Dùng đúng subpath được README và `package.json` của plugin công bố. Nếu plugin chưa hỗ trợ new frontend system, `@backstage/core-compat-api` có `convertLegacyPlugin` và các converter cho extension legacy, chẳng hạn `convertLegacyPageExtension` để chuyển page. Các converter cần danh sách extension được chuyển đổi tường minh; chúng không tự biến toàn bộ hành vi plugin cũ thành extension mới. Nên dùng chúng như cầu nối cho third-party plugin trong giai đoạn chuyển đổi.

## 4. Kiểm tra plugin hỗ trợ backend system nào

### Backend plugin của hệ thống mới

Backend plugin mới thường tạo bằng `createBackendPlugin`:

Backend system mới đã sẵn sàng cho production; nhiều plugin và module trong hệ sinh thái đã được chuyển đổi. Tuy nhiên, từng package vẫn cần được kiểm tra riêng vì không phải plugin nào cũng đã migrate.

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';

export const releaseBackendPlugin = createBackendPlugin({
  pluginId: 'release',
  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
        http: coreServices.httpRouter,
      },
      async init({ logger, http }) {
        const router = Router();
        router.get('/health', (_req, res) => {
          logger.info('Release plugin health check');
          res.json({ status: 'ok' });
        });
        http.use(router);
      },
    });
  },
});

export default releaseBackendPlugin;
```

Backend app cài plugin bằng:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
backend.add(import('@acme/plugin-release-backend'));
backend.start();
```

Nếu package export default plugin instance theo chuẩn mới, backend có thể nạp package bằng dynamic import như ví dụ. Một package chỉ có `createRouter` hoặc `PluginEnvironment` theo legacy contract chưa đủ bằng chứng để kết luận đã hỗ trợ new backend system.

### Backend module mở rộng plugin

Backend module dùng để bổ sung hành vi cho một plugin có sẵn, ví dụ thêm Catalog Entity Provider hoặc Scaffolder action. Backend module thường dùng `createBackendModule` và extension point do plugin mục tiêu export:

```ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { catalogProcessingExtensionPoint } from '@backstage/plugin-catalog-node';
import { ReleaseCatalogProcessor } from './ReleaseCatalogProcessor';

export const releaseCatalogModule = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'release-processor',
  register(env) {
    env.registerInit({
      deps: {
        catalog: catalogProcessingExtensionPoint,
        logger: coreServices.logger,
      },
      async init({ catalog, logger }) {
        catalog.addProcessor(new ReleaseCatalogProcessor(logger));
      },
    });
  },
});

export default releaseCatalogModule;
```

Module này mở rộng `catalog` thông qua extension point. Nó phải được cài trong cùng backend instance với Catalog backend. Một module chỉ mở rộng một plugin đích; nó có thể phụ thuộc nhiều extension point thuộc plugin đó và core services.

### Dấu hiệu của backend plugin legacy

Plugin legacy thường có dạng:

```ts
import type { PluginEnvironment } from '@backstage/backend-common';
import { Router } from 'express';

export default async function createPlugin(env: PluginEnvironment) {
  const router = Router();
  router.get('/health', (_req, res) => {
    env.logger.info('Release plugin health check');
    res.json({ status: 'ok' });
  });
  return router;
}
```

Tên hàm và cấu trúc thực tế thay đổi theo plugin. Các dấu hiệu cần kiểm tra là `PluginEnvironment`, `createRouter`, `routerOptions` hoặc dependency wiring được tạo thủ công.

Trong quá trình migrate backend app sang hệ thống mới, `legacyPlugin` từ `@backstage/backend-common` có thể làm cầu nối cho backend plugin cũ:

```ts
import { createBackend } from '@backstage/backend-defaults';
import { legacyPlugin } from '@backstage/backend-common';

const backend = createBackend();

backend.add(
  legacyPlugin('release', import('./plugins/release')),
);

backend.start();
```

Đây là compatibility wrapper để backend app mới tiếp tục nạp plugin legacy. Nó không có nghĩa plugin đã được chuyển đổi sang `createBackendPlugin` hoặc hỗ trợ đầy đủ extension points của backend system mới. Với plugin bên thứ ba, kiểm tra tài liệu migration và mức hỗ trợ trước khi quyết định dùng wrapper hay nâng cấp plugin.

### Kiểm tra Community Plugins backend compatibility

Repository Community Plugins có tài liệu compatibility cho Backstage release và trạng thái frontend/backend system. Khi đọc bảng, phân biệt:

- Phiên bản Backstage mà workspace/package khai báo tương thích.
- Trạng thái hỗ trợ new backend system.
- Trạng thái hỗ trợ new frontend system.
- Phiên bản đã được kiểm thử.

Một plugin có backend support không đồng nghĩa frontend package của nó cũng hỗ trợ new frontend system. Kiểm tra riêng từng package và role.

## 5. Kiểm tra phiên bản Backstage và dependency

Khả năng tương thích không chỉ phụ thuộc frontend/backend API. Plugin còn phụ thuộc phiên bản các package core, Node.js, TypeScript và thư viện bên ngoài.

### Backstage release và package version là hai khái niệm

Backstage release là tập hợp các package đã được kiểm tra để hoạt động cùng nhau. Mỗi package vẫn có phiên bản riêng theo semver. Vì vậy:

- Không so sánh trực tiếp số phiên bản package với số phiên bản Backstage release.
- Kiểm tra release line của ứng dụng và phiên bản package plugin.
- Đọc changelog để tìm breaking changes, deprecation và hướng dẫn nâng cấp.
- Không mặc định `^1.x` của một package có nghĩa tương thích với mọi release Backstage.

Backstage có release line `main` và `next`. `next` giúp thử trước thay đổi sắp tới nhưng có ít bảo đảm hơn về breaking changes. Với production, chọn release ổn định và kiểm tra plugin trên đúng release đó.

### Quy tắc version skew cần nhớ

Theo Release & Versioning Policy của Backstage:

1. Các package thuộc từng nhóm App Core phải cùng Backstage release.
2. App Core phải ở cùng hoặc mới hơn Plugin Core và các dependency liên quan.
3. Các package Plugin Core và Library của cùng một plugin phải cùng Backstage release.
4. Frontend plugin và backend plugin tương ứng nên cùng release; khi cập nhật cặp này, backend phải được triển khai trước hoặc cùng lúc với frontend.
5. Plugin Core/Library có thể cũ hơn App Core theo chính sách version skew; không tự ý trộn các package core của những release khác nhau.

### Đọc package.json

Kiểm tra các trường sau:

| Trường | Cần xác minh |
| --- | --- |
| `name` | Đúng package frontend/backend/module |
| `version` | Release package đang cài |
| `peerDependencies` | Phiên bản Backstage API hoặc React/MUI mà plugin yêu cầu |
| `dependencies` | Thư viện runtime mà plugin kéo theo |
| `engines` | Phiên bản Node.js được package hỗ trợ nếu có khai báo |
| `exports` | Entry point mặc định, `/alpha`, `/beta` và các subpath |
| `backstage.role` | Vai trò package nếu package khai báo metadata này |

`peerDependencies` là ràng buộc quan trọng nhưng không phải bằng chứng đầy đủ. Plugin có thể build được nhưng vẫn lỗi runtime do API thay đổi, cấu hình thiếu hoặc backend route không được cài.

### Kiểm tra backstage.json của Community Plugins

Trong Community Plugins, compatibility table theo workspace được tạo từ trường Backstage version trong file `backstage.json` ở thư mục gốc workspace. Bảng này hữu ích để xem workspace đang nhắm tới release Backstage nào. Tuy nhiên, hãy đọc README và test của package cụ thể vì một workspace có thể chứa nhiều package với vai trò khác nhau.

### Các lệnh kiểm tra dependency

Chạy từ root của Backstage monorepo:

```bash
yarn why @backstage/core-plugin-api
yarn why @backstage/frontend-plugin-api
yarn why @backstage/backend-plugin-api
yarn why @backstage/backend-common
```

Các lệnh trên giúp xác định package nào đưa API vào dependency graph và vì sao có nhiều phiên bản. Sau khi cài plugin, chạy:

```bash
yarn install --immutable
yarn tsc
yarn build
yarn test
```

Một số repository không có script `test` chung ở root; khi đó chạy test theo workspace/plugin README. Không dùng việc cài dependency thành công làm tiêu chí duy nhất để xác nhận tương thích.

## 6. Kiểm tra tương thích với hệ thống bên ngoài

Khả năng chạy trên Backstage frontend/backend không đồng nghĩa plugin tương thích với mọi phiên bản dịch vụ bên ngoài. Plugin Kubernetes có thể cần API Kubernetes cụ thể; plugin Git provider có thể yêu cầu GitHub Enterprise hoặc GitLab phiên bản nhất định; plugin CI/CD có thể cần API endpoint và quyền riêng.

Hãy đánh giá riêng các yếu tố:

| Hạng mục | Câu hỏi cần trả lời |
| --- | --- |
| External product/version | Plugin đã được kiểm thử với phiên bản sản phẩm nào? |
| API protocol | REST, GraphQL, webhook hay API phiên bản cụ thể? |
| Authentication | OAuth app, PAT, service account, workload identity hay token riêng? |
| Network | Backend có thể truy cập endpoint qua DNS, proxy, TLS và firewall không? |
| Permissions | Token cần scope/role nào và có tuân theo least privilege không? |
| Rate limit | Plugin xử lý retry, pagination và throttling như thế nào? |
| Configuration | Có schema, ví dụ và danh sách biến môi trường bắt buộc không? |
| Data model | Plugin giả định trường hoặc định dạng nào từ dịch vụ bên ngoài? |

Credential cho dịch vụ bên ngoài thường phải được giữ ở backend. Không đưa token server-side vào cấu hình frontend hoặc bundle JavaScript. Kiểm tra API proxy, CORS, authorization và quyền truy cập của user.

## 7. Quy trình đánh giá một plugin trước khi cài

Thực hiện lần lượt:

1. **Xác định nhu cầu:** plugin cần page, entity card, backend API, provider, action hay module?
2. **Tìm package đúng:** xác định package frontend, backend, module và library liên quan.
3. **Đọc README:** ghi lại lệnh cài, cấu hình, route, annotation và dependency bắt buộc.
4. **Kiểm tra frontend system:** tìm legacy API, `createFrontendPlugin`, entry point `/alpha` và trạng thái feature discovery.
5. **Kiểm tra backend system:** tìm legacy router/`PluginEnvironment`, `createBackendPlugin`, `createBackendModule` và extension point.
6. **Kiểm tra release:** so sánh Backstage version đã test, peer dependencies, changelog và version skew.
7. **Kiểm tra external target:** xác nhận API version, authentication, network, rate limit và quyền.
8. **Cài trong môi trường thử nghiệm:** cài package vào đúng workspace và cấu hình bằng secret test.
9. **Build và test:** chạy type check, build, unit test và test tích hợp theo README.
10. **Smoke test:** mở page, xác nhận route, gọi backend API, kiểm tra entity card và xác thực bằng user có quyền khác nhau.
11. **Ghi nhận kết quả:** lưu phiên bản plugin, release Backstage, frontend/backend support, external system và các giới hạn đã biết.

### Bảng ghi nhận compatibility

| Trục | Trạng thái cần ghi | Bằng chứng |
| --- | --- | --- |
| Frontend legacy | Có / Không / Chưa rõ | README, legacy export, test |
| Frontend mới | Có / Alpha / Chưa có / Chưa rõ | `/alpha`, feature export, compatibility table |
| Backend legacy | Có / Không / Chưa rõ | `createRouter`, `PluginEnvironment`, test |
| Backend mới | Có / Bridge / Chưa có / Chưa rõ | `createBackendPlugin`, module, `legacyPlugin` |
| Backstage release | Phiên bản đã test | `backstage.json`, compatibility table, CI |
| External product | Phiên bản/API đã test | README, changelog, integration tests |
| Node.js/TypeScript | Phiên bản hỗ trợ | `engines`, root app config và CI |
| Security/configuration | Đạt / Cần xử lý | Config schema, token scopes, auth tests |

Nếu chưa tìm thấy bằng chứng cho một trục, ghi `Chưa xác minh` và chạy thử nghiệm. Không chuyển trạng thái đó thành `Có` chỉ vì package được publish trên npm.

## 8. Ví dụ thực hành: đánh giá một plugin full-stack

Giả sử nhóm Platform muốn cài plugin `release-dashboard` để hiển thị release trong entity page và gọi API nội bộ.

### Bước 1: Xác định package

Giả sử nhà phát hành cung cấp:

- `@acme/plugin-release-dashboard`: frontend.
- `@acme/plugin-release-dashboard-backend`: backend.
- `@acme/plugin-release-dashboard-common`: shared types.

Đọc README để xác định package nào cần cài và cấu hình bắt buộc. Không cài mỗi frontend nếu page phụ thuộc endpoint backend chưa được triển khai.

### Bước 2: Kiểm tra frontend

Nếu package chỉ export legacy `ReleaseDashboardCard`, kiểm tra app đang dùng frontend legacy hay new frontend. Nếu app dùng frontend mới, tìm export `/alpha` hoặc conversion guide. Xác minh entity card xuất hiện đúng vị trí và nhận đúng entity context.

### Bước 3: Kiểm tra backend

Nếu backend package export default `createBackendPlugin` instance, có thể nạp trực tiếp trong backend mới. Nếu README chỉ cung cấp router factory, kiểm tra có `legacyPlugin` bridge tương thích hay cần migration.

### Bước 4: Kiểm tra phiên bản

Đối chiếu `peerDependencies` của cả frontend/backend/common package với release app. Đảm bảo frontend và backend package cùng plugin release theo version skew policy. Nếu backend thay đổi API, triển khai backend trước hoặc cùng lúc với frontend.

### Bước 5: Kiểm tra tích hợp

- Cấu hình URL API nội bộ ở backend.
- Inject token qua secret manager.
- Kiểm tra user không có quyền release không xem được thao tác nhạy cảm.
- Kiểm tra timeout, retry và rate limit.
- Mở entity page, xác nhận card tải dữ liệu đúng và backend log không lộ token.

### Bước 6: Ghi kết quả

Ví dụ kết quả sau khi kiểm thử trong môi trường staging:

| Hạng mục | Kết quả ví dụ |
| --- | --- |
| Frontend legacy | Có |
| Frontend mới | Có, export `/alpha` |
| Backend legacy | Có |
| Backend mới | Có, plugin export default theo new backend system |
| Backstage release | Ghi release chính xác đã kiểm thử |
| External API | Đã kiểm thử với API version của staging |
| Security | Token ở backend; permission test đạt |

Đây chỉ là ví dụ định dạng báo cáo. Không áp dụng kết quả minh họa này cho một plugin thật nếu chưa chạy test.

## 9. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Package cài được nhưng plugin không xuất hiện | Feature discovery không bật hoặc export path sai | Kiểm tra `app.packages`, `@backstage/cli`, `exports` và app startup log |
| Import `/alpha` không tìm thấy | Plugin không export subpath đó hoặc version package quá cũ | Kiểm tra `package.json` và phiên bản cài |
| Legacy plugin không cài được vào frontend mới | Chưa có new frontend export | Dùng converter cho third-party plugin hoặc chờ/nâng cấp package |
| Backend mới báo thiếu `createBackendPlugin` | Plugin chỉ có legacy router | Kiểm tra `legacyPlugin` bridge hoặc phiên bản backend plugin mới |
| Module không được nạp | Thiếu plugin mục tiêu hoặc sai `pluginId` | Kiểm tra `backend.add`, module target và extension point |
| Module cài được nhưng extension không hoạt động | Module phụ thuộc extension point không được plugin export | Kiểm tra đúng node package và version |
| TypeScript báo peer dependency mismatch | Core API versions lệch hoặc package cũ | Chạy `yarn why`, xem peerDependencies và version skew |
| Frontend chạy nhưng API 404 | Backend plugin chưa cài, route khác hoặc proxy sai | Kiểm tra backend package, route và app proxy config |
| API trả 401/403 | Credential, auth policy hoặc user permission sai | Kiểm tra token scope, identity và backend authorization |
| Plugin lỗi khi gọi external API | API version, TLS, proxy, DNS hoặc rate limit | Kiểm tra backend logs, network và provider API |
| Build thành công nhưng runtime lỗi | API thay đổi, config thiếu hoặc dependency trùng | Kiểm tra changelog, runtime logs và integration tests |
| Frontend/backend chạy khác release | Version skew giữa hai package | Đối chiếu release và triển khai backend trước/cùng frontend |

## 10. Checklist nghiệm thu production

- [ ] Xác định đúng package frontend, backend, module và shared library.
- [ ] Đã ghi rõ frontend legacy/new system support.
- [ ] Đã ghi rõ backend legacy/new system support.
- [ ] Đã kiểm tra `package.json`, exports và peerDependencies.
- [ ] Đã xác định Backstage release mà plugin được kiểm thử.
- [ ] Đã kiểm tra release skew giữa App Core, Plugin Core và các package cùng plugin.
- [ ] Frontend plugin và backend plugin tương ứng được phát hành tương thích.
- [ ] Đã xác định API/version của hệ thống bên ngoài.
- [ ] Cấu hình, secret và permission được kiểm tra.
- [ ] Đã build và chạy test trong môi trường staging.
- [ ] Đã kiểm thử page, route, API, entity extension và các luồng lỗi.
- [ ] Đã có phương án bridge/migration nếu một phía còn legacy.
- [ ] Có người sở hữu plugin, kế hoạch cập nhật và cách theo dõi changelog.

## 11. Bài thực hành

**Bối cảnh:** nhóm Platform cần lựa chọn một plugin CI/CD của Community Plugins để hiển thị build status trên Component page. Backstage app đang trong giai đoạn chuyển sang frontend system mới và backend system mới.

**Yêu cầu:**

1. Tìm package frontend, backend và các module liên quan của plugin.
2. Kiểm tra README, `package.json`, peerDependencies, exports và changelog.
3. Xác định plugin hỗ trợ frontend legacy, frontend mới, backend legacy và backend mới.
4. Tìm phiên bản Backstage đã được workspace/plugin kiểm thử.
5. Xác định API version và credential cần thiết của CI provider.
6. Cài plugin vào môi trường staging; nếu cần compatibility wrapper, ghi lại lý do và giới hạn.
7. Build frontend/backend và chạy test theo README.
8. Mở Component page, xác nhận build status hiển thị và backend gọi được CI API.
9. Thử user không có quyền truy cập project để xác nhận dữ liệu được bảo vệ.
10. Ghi kết quả vào bảng compatibility và đề xuất điều kiện để đưa plugin lên production.

**Tiêu chí hoàn thành:** có bằng chứng cho từng trục frontend/backend; phiên bản Backstage và external API được xác định; package/dependency build thành công; UI và backend hoạt động trong staging; quyền truy cập và credential được kiểm tra; các giới hạn legacy/alpha được ghi rõ.

## 12. Câu hỏi tự kiểm tra

1. Vì sao phải đánh giá frontend compatibility và backend compatibility độc lập?
2. Package suffix `-backend`, `-react`, `-node` và `-common` cho biết điều gì?
3. `createFrontendPlugin` khác `createPlugin` legacy ở điểm nào?
4. `createBackendPlugin` và `createBackendModule` có vai trò gì?
5. Backend module phải được cài ở đâu so với plugin mà nó mở rộng?
6. Export `/alpha` có chứng minh toàn bộ plugin đã stable không?
7. `convertLegacyPlugin` giải quyết vấn đề gì và giới hạn của nó là gì?
8. `legacyPlugin` bridge khác với việc migrate plugin sang new backend system như thế nào?
9. Vì sao phải kiểm tra Backstage release và peerDependencies cùng lúc?
10. Vì sao backend plugin của một cặp full-stack cần triển khai trước hoặc cùng frontend?

**Gợi ý:** hai trục là độc lập; suffix cho biết vai trò package; frontend mới dùng plugin instance/extensions; backend mới dùng plugin/module và extension points; module cùng backend instance với plugin đích; `/alpha` chỉ biểu thị release stage của export; converter cần chỉ định extension; legacyPlugin là cầu nối; release và peer dependencies xác định version compatibility; frontend/backend cùng plugin cần cùng release.

## Tài liệu tham khảo

- [Backstage – Architecture Overview](https://backstage.io/docs/overview/architecture-overview/) — app, frontend, backend và cấu trúc package plugin.
- [Backstage – Release & Versioning Policy](https://backstage.io/docs/overview/versioning-policy/) — Backstage release, package versioning, version skew và release stages.
- [Backstage – Installing Frontend Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/) — feature discovery, cài package và cài thủ công.
- [Backstage – Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/) — `createFrontendPlugin`, plugin ID, extensions và routes.
- [Backstage – Converting 3rd-party Plugins](https://backstage.io/docs/frontend-system/building-apps/plugin-conversion/) — compatibility utilities cho frontend plugin legacy.
- [Backstage Community Plugins – New Frontend System Support](https://github.com/backstage/community-plugins/blob/main/docs/compatibility/new-frontend-system.md) — trạng thái hỗ trợ frontend system mới, release đã kiểm thử và entry point alpha.
- [Backstage – Backend System](https://backstage.io/docs/backend-system/) — plugin, module, service và khả năng tách backend deployment.
- [Backstage – Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/) — extension points và cách module mở rộng plugin.
- [Backstage – Migrating your Backend](https://backstage.io/docs/backend-system/building-backends/migrating/) — chuyển backend app và dùng `legacyPlugin` trong giai đoạn migrate.
- [Backstage – Migrating Frontend Plugins](https://backstage.io/docs/frontend-system/building-plugins/migrating/) — chuyển plugin frontend sang extension-based system.
- [Backstage Community Plugins – Compatibility](https://github.com/backstage/community-plugins/tree/main/docs/compatibility) — bảng tương thích Backstage release và hệ thống frontend/backend mới.

Tài liệu compatibility của plugin community thay đổi theo từng release và trạng thái repository. Hãy kiểm tra lại README, bảng compatibility, package exports và changelog của đúng phiên bản plugin trước khi triển khai. Bài học này hướng dẫn quy trình đánh giá; kết quả tương thích cuối cùng cần được xác nhận bằng build và integration test trên Backstage app thực tế.
