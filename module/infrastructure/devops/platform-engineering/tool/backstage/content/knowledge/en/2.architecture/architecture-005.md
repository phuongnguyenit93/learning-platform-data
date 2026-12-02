# Vai trò của extension points và dependency injection

## 1. Mục tiêu và bối cảnh

Trong module **DEVOPS_BACKSTAGE**, Backstage được dùng để xây dựng cổng thông tin lập trình viên kết nối **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ. Khi muốn tích hợp CI/CD, Kubernetes, công cụ bảo mật hoặc quy trình nội bộ, đội platform thường cần thêm chức năng vào plugin hiện có và tái sử dụng những dịch vụ nền tảng như cấu hình, logging, database, HTTP router. Hai cơ chế kiến trúc giúp giải quyết nhu cầu này là **extension points** và **dependency injection (DI)**.

Bài học thuộc chương **Kiến trúc**, tập trung vào **backend system** của Backstage. Trong Backstage còn có hệ thống mở rộng ở frontend với các khái niệm tương tự nhưng API và vòng đời khác; không nên đồng nhất hai hệ thống chỉ vì cùng sử dụng từ *extension* hoặc *dependency*.

Sau bài học, người đọc có thể:

- Giải thích vai trò của backend plugin, backend module, service, service reference, service factory và extension point.
- Phân biệt **tiêm một năng lực dùng chung** với **mở rộng hành vi của một plugin cụ thể**.
- Mô tả cách Backstage khởi tạo các module trước plugin chủ quản và đưa dependency vào hàm `init`.
- Viết ví dụ TypeScript khai báo service dependency, công bố extension point và dùng module để đăng ký phần mở rộng.
- Nhận diện lỗi thiết kế như phụ thuộc vòng, khai báo sai plugin đích, đăng ký trùng extension và dùng quyền quá rộng.

## 2. Bức tranh kiến trúc: plugin, module và service

Backstage backend là tập hợp các *backend features* được lắp vào một **backend instance**. Instance này được tạo qua `createBackend()`, nạp các plugin, module, service factory và điều phối quá trình khởi tạo.

| Thành phần | Chức năng | Ví dụ |
| --- | --- | --- |
| **Backend instance** | Lắp ghép tính năng và quản lý vòng đời/DI container | Backend ứng dụng nội bộ do `createBackend()` tạo |
| **Backend plugin** | Cung cấp năng lực nghiệp vụ hoặc HTTP API riêng | Catalog, Scaffolder, TechDocs, plugin tích hợp nội bộ |
| **Backend module** | Bổ sung hoặc tùy biến hành vi của một plugin đích | Thêm entity processor vào Catalog, thêm action vào Scaffolder |
| **Service** | Cung cấp năng lực kỹ thuật dùng qua interface | Logger, configuration, database, HTTP router, scheduler |
| **Service reference** | Định danh có kiểu để yêu cầu một service | `coreServices.logger` |
| **Service factory** | Tạo implementation cho service và khai báo dependency của nó | Factory tạo logger gắn ngữ cảnh plugin |
| **Extension point** | Hợp đồng cho module đóng góp vào plugin đang được mở rộng | `catalogProcessingExtensionPoint` |

Một plugin có thể yêu cầu service để làm việc, đồng thời công bố extension point để các module bên ngoài thêm chức năng:

~~~mermaid
flowchart TB
    APP["Backend instance<br/>createBackend()"]
    APP --> CAT["Catalog backend plugin"]
    APP --> MOD["Catalog backend module"]
    APP --> SF["Service factories / DI container"]
    MOD -- "deps: extension point ref" --> EP["Catalog processing extension point"]
    EP -- "implementation đăng ký bởi plugin" --> CAT
    MOD -- "deps: service refs" --> SF
    CAT -- "deps: service refs" --> SF
    SF --> LOGGER["Logger"]
    SF --> CFG["Config"]
    SF --> DB["Database"]
~~~

Trong sơ đồ, mũi tên từ module tới extension point biểu diễn yêu cầu một giao diện để **đăng ký phần mở rộng**, không phải giao tiếp mạng hay gọi trực tiếp vào implementation của Catalog. Backend instance chịu trách nhiệm đưa dependency thích hợp tới mỗi `init`.

## 3. Dependency injection giải quyết vấn đề gì?

**Dependency injection** là kỹ thuật cung cấp đối tượng phụ thuộc từ bên ngoài, thay vì để thành phần tự tìm hoặc tự tạo tất cả dependency. Backstage dùng service reference làm khóa tra cứu có kiểu và service factory để khởi tạo implementation.

Nếu một plugin tạo trực tiếp logger, database client và HTTP router:

~~~ts
// Minh họa cách ghép phụ thuộc chặt, không phải API Backstage khuyến nghị.
class DeploymentPlugin {
  private readonly logger = new SomeLogger();
  private readonly database = new SomeDatabaseClient();
}
~~~

Plugin sẽ phụ thuộc vào các lớp cụ thể, khó thay thế cấu hình giữa môi trường phát triển và production, và khó giả lập khi kiểm thử. Với DI, plugin chỉ khai báo **mình cần năng lực gì**; backend cung cấp đối tượng đáp ứng interface đó.

### 3.1. Ví dụ: nhận các core services qua `deps`

~~~ts
// plugins/platform-status-backend/src/plugin.ts
import {
  createBackendPlugin,
  coreServices,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';

export const platformStatusPlugin = createBackendPlugin({
  pluginId: 'platform-status',
  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
        httpRouter: coreServices.httpRouter,
        config: coreServices.rootConfig,
      },
      async init({ logger, httpRouter, config }) {
        const router = Router();
        const environment = config.getOptionalString('app.title')
          ?? 'Developer Portal';

        router.get('/status', (_req, res) => {
          res.json({ portal: environment, status: 'ready' });
        });

        httpRouter.use(router);
        logger.info('platform-status plugin initialized');
      },
    });
  },
});
~~~

Ý nghĩa của các dòng quan trọng:

1. `createBackendPlugin` khai báo plugin có `pluginId` cụ thể.
2. Trong `register`, plugin khai báo callback khởi tạo qua `env.registerInit`.
3. `deps` ánh xạ tên tham số cục bộ tới các **service references**: logger, HTTP router, root config.
4. Backstage phân giải các reference và truyền implementation vào tham số `init({ logger, httpRouter, config })`.
5. Plugin dùng các instance đã được cung cấp, không gọi `new` cho hệ thống logging hay router.

Đây là ví dụ cấu trúc backend plugin, giả định đã có package backend phù hợp. Trong ứng dụng thực, endpoint cần được áp dụng chính sách xác thực/phân quyền theo phiên bản Backstage đang sử dụng; một phản hồi `ready` của plugin cũng không thay thế health check của toàn bộ hạ tầng.

### 3.2. Service reference, interface và service factory

Khi core services chưa đáp ứng nhu cầu, đội platform có thể định nghĩa service riêng, chẳng hạn định dạng nhãn hiển thị của portal:

~~~ts
// plugins/portal-labels-node/src/service.ts
import {
  createServiceRef,
} from '@backstage/backend-plugin-api';

export interface PortalLabelService {
  format(rawName: string): string;
}

export const portalLabelServiceRef =
  createServiceRef<PortalLabelService>({
    id: 'portal-labels.formatter',
  });
~~~

Reference vừa định danh service (ID cần duy nhất), vừa gắn kiểu `PortalLabelService`. Nó **không tạo implementation**. Một factory có thể cung cấp implementation cho interface đó:

~~~ts
// plugins/portal-labels-backend/src/serviceFactory.ts
import {
  createServiceFactory,
  coreServices,
} from '@backstage/backend-plugin-api';
import { portalLabelServiceRef } from
  '@internal/plugin-portal-labels-node';

export const portalLabelServiceFactory = createServiceFactory({
  service: portalLabelServiceRef,
  deps: {
    logger: coreServices.logger,
  },
  factory({ logger }) {
    return {
      format(rawName: string): string {
        const result = rawName.trim().replace(/\s+/g, ' ');
        logger.debug('Normalized a portal label');
        return result;
      },
    };
  },
});
~~~

Package `@internal/plugin-portal-labels-node` trong ví dụ là **tên minh họa** cho thư viện nội bộ cần tạo và cấu hình trong workspace. Nơi tiêu thụ service khai báo `deps: { labels: portalLabelServiceRef }` và dùng `labels.format(...)` trong `init`. Đội tích hợp cài factory vào backend instance, ví dụ `backend.add(portalLabelServiceFactory)`. Nếu một service không có default factory và ứng dụng chưa cài factory phù hợp, quá trình khởi tạo sẽ thất bại khi không thể giải quyết dependency.

Một service factory có thể phụ thuộc vào service khác. Backend sẽ xây dựng đồ thị phụ thuộc, giải quyết từng reference và kiểm tra trường hợp thiếu implementation hoặc **circular dependency**. Bằng cách đổi factory trong ứng dụng, có thể thay cách triển khai service mà giữ nguyên interface được plugin sử dụng.

### 3.3. Phạm vi của service: `plugin` và `root`

Backstage hỗ trợ hai scope chính:

| Scope | Vòng đời/đối tượng phục vụ | Khi dùng |
| --- | --- | --- |
| `plugin` (mặc định) | Mỗi plugin nhận instance riêng theo ngữ cảnh plugin; module mở rộng plugin dùng cùng ngữ cảnh plugin đích | Logger gắn tên plugin, HTTP router, database service có ngữ cảnh |
| `root` | Một implementation dùng chung trong backend instance; được khởi tạo ở cấp backend | Root config, root logger, năng lực nền tảng toàn cục |

Factory của service `root` chỉ được phụ thuộc vào các service `root`; factory của service `plugin` có thể phụ thuộc vào cả hai loại. Ví dụ `coreServices.logger` là logger theo plugin, còn `coreServices.rootLogger` phục vụ cấp root. Không nên chọn root scope chỉ để chia sẻ trạng thái nghiệp vụ giữa các plugin: các plugin cần giữ tính độc lập, và triển khai nhiều instance backend sẽ khiến trạng thái bộ nhớ không đáng tin cậy.

**Kết luận về DI:** service là hợp đồng năng lực dùng chung; service reference là chìa khóa yêu cầu năng lực; service factory tạo implementation; backend instance đóng vai trò *DI container*. Đây là cơ chế để các plugin và module **tiêu thụ khả năng kỹ thuật**, chưa phải cơ chế để module đóng góp hành vi mới vào plugin.

## 4. Extension point giải quyết vấn đề gì?

Giả sử Catalog cần nhận thêm một bộ xử lý metadata đặc thù của công ty, hoặc Scaffolder cần action tạo repository theo quy ước nội bộ. Nếu sửa thẳng mã nguồn plugin có sẵn, việc cập nhật Backstage sẽ trở nên khó bảo trì. **Extension point** cho plugin công bố một hợp đồng mở rộng rõ ràng để module bổ sung chức năng tại các vị trí plugin cho phép.

Điểm khác biệt then chốt:

- **Extension point do plugin (hoặc module chủ quản trong các trường hợp mở rộng nâng cao) đăng ký implementation**, không được tạo bằng service factory.
- **Module chỉ sử dụng extension point thuộc plugin mà nó mở rộng**. Module phải chạy trong cùng backend instance với plugin đích.
- Plugin định nghĩa bề mặt mở rộng, ví dụ `addProcessor`, `addEntityProvider` hoặc `addAction`; module gọi các phương thức đó để đóng góp năng lực.
- Một plugin có thể công bố nhiều extension points, giúp từng hợp đồng nhỏ và dễ quản lý phiên bản.
- Việc đăng ký phần mở rộng diễn ra trong **quá trình khởi tạo**. Sau khi `init` của module đã hoàn tất, module không tiếp tục tương tác với extension point như API thay đổi cấu hình động tùy ý.

Ví dụ thực tế trong Backstage:

| Plugin được mở rộng | Extension point ví dụ | Module có thể đóng góp |
| --- | --- | --- |
| Software Catalog | `catalogProcessingExtensionPoint` | Entity processor, entity provider và các tùy biến xử lý Catalog tùy API cụ thể |
| Scaffolder | `scaffolderActionsExtensionPoint` | Action tùy chỉnh cho Software Templates |
| Plugin nội bộ | `portalLinksExtensionPoint` tự định nghĩa | Liên kết tới dashboard CI, công cụ DevOps hoặc tài liệu theo chính sách tổ chức |

Với Catalog hay Scaffolder, tên API và package phải được đối chiếu với phiên bản đang cài. Phần sau dùng một plugin nội bộ đơn giản để diễn giải quan hệ giữa extension point và DI một cách tường minh.

## 5. Ví dụ xuyên suốt: plugin liên kết công cụ DevOps

Đội platform muốn một plugin backend `platform-links` công bố danh sách công cụ DevOps dùng trên portal. Những nhóm khác có thể đóng góp liên kết mới mà không sửa trực tiếp plugin. Ví dụ chia làm ba phần: khai báo **extension point contract**, triển khai **plugin cung cấp extension point**, rồi viết **module sử dụng extension point**.

### 5.1. Định nghĩa extension point tại thư viện `-node`

~~~ts
// plugins/platform-links-node/src/extensionPoints.ts
import { createExtensionPoint } from '@backstage/backend-plugin-api';

export interface PortalLink {
  id: string;
  title: string;
  url: string;
}

export interface PortalLinksExtensionPoint {
  addLink(link: PortalLink): void;
}

export const portalLinksExtensionPoint =
  createExtensionPoint<PortalLinksExtensionPoint>({
    id: 'platform-links.links',
  });
~~~

`createExtensionPoint<T>` định nghĩa **extension point reference có kiểu**, với `id` duy nhất. Khác `createServiceRef<T>`, hàm này không đi kèm factory. Thư viện `-node` tách hợp đồng khỏi package triển khai plugin để module có thể import interface/reference mà không buộc phải phụ thuộc trực tiếp vào backend plugin.

### 5.2. Plugin đăng ký implementation của extension point

~~~ts
// plugins/platform-links-backend/src/plugin.ts
import {
  createBackendPlugin,
  coreServices,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';
import {
  portalLinksExtensionPoint,
  type PortalLink,
} from '@internal/plugin-platform-links-node';

export const platformLinksPlugin = createBackendPlugin({
  pluginId: 'platform-links',
  register(env) {
    const links = new Map<string, PortalLink>();

    env.registerExtensionPoint(portalLinksExtensionPoint, {
      addLink(link) {
        if (links.has(link.id)) {
          throw new Error('Duplicate portal link: ' + link.id);
        }
        links.set(link.id, link);
      },
    });

    env.registerInit({
      deps: {
        logger: coreServices.logger,
        httpRouter: coreServices.httpRouter,
      },
      async init({ logger, httpRouter }) {
        const router = Router();
        router.get('/links', (_req, res) => {
          res.json(Array.from(links.values()));
        });
        httpRouter.use(router);
        logger.info('Registered ' + links.size + ' portal links');
      },
    });
  },
});
~~~

Ở ví dụ này, **plugin sở hữu dữ liệu `links` và logic kiểm tra trùng ID**. `env.registerExtensionPoint` cho các module quyền gọi `addLink`; `env.registerInit` lại dùng DI để nhận logger và HTTP router. Plugin không cần import trực tiếp module nào sẽ đóng góp liên kết. Danh sách link chỉ là dữ liệu cấu hình, phù hợp để thu thập khi khởi tạo; nếu cần quản lý dữ liệu động hoặc chạy trên nhiều replica, phải thiết kế nguồn dữ liệu bền vững phù hợp thay vì coi `Map` trong bộ nhớ là kho lưu trữ chung.

Endpoint `GET /links` là ví dụ học thuật. Khi triển khai thực, cần xem xét định dạng URL hợp lệ, dữ liệu trả về, chính sách đăng nhập/phân quyền và cách Backstage áp dụng authentication tại HTTP router ở phiên bản tương ứng.

### 5.3. Module sử dụng extension point và service cùng lúc

~~~ts
// plugins/platform-links-backend-module-devops/src/module.ts
import {
  createBackendModule,
  coreServices,
} from '@backstage/backend-plugin-api';
import { portalLinksExtensionPoint } from
  '@internal/plugin-platform-links-node';

export const platformLinksModuleDevops = createBackendModule({
  pluginId: 'platform-links',
  moduleId: 'devops',
  register(env) {
    env.registerInit({
      deps: {
        links: portalLinksExtensionPoint,
        logger: coreServices.logger,
      },
      async init({ links, logger }) {
        links.addLink({
          id: 'ci',
          title: 'CI Dashboard',
          url: 'https://ci.example.com',
        });
        links.addLink({
          id: 'observability',
          title: 'Observability',
          url: 'https://metrics.example.com',
        });
        logger.info('Installed DevOps links');
      },
    });
  },
});
~~~

Điểm cần quan sát:

- `pluginId: 'platform-links'` xác định module mở rộng plugin nào. `moduleId: 'devops'` phân biệt module với những module khác của cùng plugin.
- `links: portalLinksExtensionPoint` là **extension point dependency**, dùng để **đăng ký đóng góp** qua `addLink`.
- `logger: coreServices.logger` là **service dependency**, dùng để **tiêu thụ tiện ích chung** qua `logger.info`.
- Cả hai được khai báo trong `deps` và được Backstage đưa vào hàm `init`, nhưng chúng có nguồn cung cấp và mục đích khác nhau.
- Module không cần khởi tạo `platformLinksPlugin` bằng tay, không truy cập `Map` nội bộ và không quyết định cách plugin hiển thị liên kết.

Các package `@internal/...` và URL ví dụ ở trên chỉ phục vụ minh họa. Khi làm thật, phải tạo package tương ứng, xuất `index.ts`, khai báo dependency trong workspace và sử dụng domain nội bộ thích hợp. Ví dụ được giới hạn vào backend; việc render liên kết trên trang web cần frontend/plugin tương ứng gọi API hoặc sử dụng một cơ chế đưa dữ liệu ra giao diện phù hợp.

### 5.4. Cài plugin và module vào backend instance

~~~ts
// packages/backend/src/index.ts (minh họa phần lắp ghép)
import { createBackend } from '@backstage/backend-defaults';
import platformLinksPlugin from '@internal/plugin-platform-links-backend';
import platformLinksModuleDevops from
  '@internal/plugin-platform-links-backend-module-devops';

const backend = createBackend();
backend.add(platformLinksPlugin);
backend.add(platformLinksModuleDevops);
backend.start();
~~~

Ví dụ giả định các package có default export tương ứng, chẳng hạn `export { platformLinksPlugin as default } from './plugin'`. Một backend có thể dùng `backend.add(import('package-name'))` khi package xuất default theo quy ước. Việc thêm module **không tự cài** plugin đích; plugin và module phải cùng tồn tại trong backend instance.

## 6. Thứ tự khởi tạo quyết định vì sao extension point hoạt động

Backstage phân biệt hai giai đoạn đáng chú ý: **register** (đăng ký các tính năng, extension point và callback khởi tạo) và **init** (giải dependency, thực hiện công việc khởi tạo). Giai đoạn register chuẩn bị hợp đồng; giai đoạn init mới thực hiện đóng góp.

~~~mermaid
sequenceDiagram
    participant B as Backend instance
    participant P as platform-links plugin
    participant M as devops module
    participant D as DI container
    B->>P: register(env)
    P->>B: registerExtensionPoint + registerInit
    B->>M: register(env)
    M->>B: registerInit
    Note over B,M: Sơ đồ mô tả phụ thuộc, không khẳng định thứ tự register giữa mọi feature
    B->>D: Resolve service refs và extension point refs
    D-->>M: links extension point + logger
    B->>M: init()
    M->>P: addLink(ci), addLink(observability)
    M-->>B: Module init hoàn tất
    D-->>P: logger + httpRouter
    B->>P: init()
    P->>P: Đọc links đã được đăng ký
    P-->>B: Plugin init hoàn tất
~~~

**Bảo đảm quan trọng:** mọi module mở rộng một plugin được khởi tạo xong (gồm cả Promise từ `init`) **trước** `init` của plugin đích. Vì thế plugin có thể đọc toàn bộ các action, processor hoặc liên kết mà module đã đăng ký tại thời điểm plugin bắt đầu khởi tạo. Không nên suy ra có một thứ tự cố định giữa nhiều module ngang hàng nếu không có ràng buộc phụ thuộc được hệ thống hỗ trợ.

Nếu module cố gọi `links.addLink` từ timer hoặc request xảy ra **sau** khi `init` đã hoàn tất, hành vi đó không phù hợp với hợp đồng extension point của backend system. Nhu cầu cập nhật động nên chuyển sang API/service hoặc một kho dữ liệu và workflow runtime được thiết kế riêng.

## 7. Extension point khác gì service và DI?

Vì extension point cũng được đặt trong `deps`, người mới dễ tưởng đây chỉ là một service với tên khác. Bảng sau tách hai hợp đồng theo góc nhìn kiến trúc:

| Tiêu chí | Service + dependency injection | Extension point |
| --- | --- | --- |
| Mục đích | Cho thành phần **sử dụng một năng lực** | Cho module **đóng góp/tùy biến hành vi** của plugin |
| Reference | `createServiceRef<T>()` | `createExtensionPoint<T>()` |
| Nguồn implementation | Service factory, có thể có default factory | Plugin/module chủ quản đăng ký qua `registerExtensionPoint` |
| Cơ chế cấp phát | DI container phân giải reference và tạo service instance theo scope | Backstage cấp implementation extension point đã được chủ quản đăng ký cho module liên quan |
| Phạm vi | `plugin` hoặc `root`; các plugin/module phù hợp có thể sử dụng | Module mở rộng đúng plugin đích trong cùng backend instance |
| Thời điểm sử dụng | Trong hoạt động của plugin/module theo lifecycle của service | Đăng ký phần mở rộng trong `init`, trước `init` của plugin đích |
| Ví dụ | `coreServices.logger`, `coreServices.database` | `catalogProcessingExtensionPoint`, `scaffolderActionsExtensionPoint` |
| Thay implementation | Đăng ký hoặc tùy biến service factory phù hợp | Chủ quản thay/tiến hóa implementation và hợp đồng extension point; module đóng góp qua API đó |

**Hai khái niệm phối hợp, không loại trừ nhau:** module thường cần DI để có logger/config và cần extension point để đăng ký processor/action. Plugin chủ quản cũng dùng DI để lấy router/database khi vận hành danh sách đóng góp từ các module.

### Một quy tắc lựa chọn thực dụng

- Nếu nhiều tính năng cần **gọi một thao tác kỹ thuật dùng chung** như định dạng metadata, đọc config hoặc gửi sự kiện, hãy cân nhắc **service interface + service factory**.
- Nếu muốn một plugin **cho phép nhóm khác thêm handler/action/provider/processor** vào điểm hook được kiểm soát, hãy thiết kế **extension point** và **module**.
- Nếu chỉ cần giá trị tĩnh, có thể dùng **configuration** thay vì tạo API mở rộng mới.
- Nếu hai plugin độc lập cần tương tác ở runtime, hãy cân nhắc **HTTP/API client, sự kiện hoặc cơ chế liên lạc được hỗ trợ**, không giả định extension point cho phép gọi xuyên plugin.

## 8. Ứng dụng vào Catalog, Scaffolder, TechDocs và tích hợp DevOps

### 8.1. Catalog: bổ sung cách xử lý thực thể

Ví dụ ngắn dưới đây dùng `catalogProcessingExtensionPoint` thực tế của Backstage:

~~~ts
import {
  createBackendModule,
  coreServices,
} from '@backstage/backend-plugin-api';
import { catalogProcessingExtensionPoint } from
  '@backstage/plugin-catalog-node';
import { CompanyEntityProcessor } from './CompanyEntityProcessor';

export const catalogModuleCompany = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'company-metadata',
  register(env) {
    env.registerInit({
      deps: {
        catalog: catalogProcessingExtensionPoint,
        logger: coreServices.logger,
      },
      async init({ catalog, logger }) {
        catalog.addProcessor(new CompanyEntityProcessor(logger));
      },
    });
  },
});
~~~

Ở đây `CompanyEntityProcessor` là lớp minh họa **phải được tự triển khai theo hợp đồng EntityProcessor** của Catalog. Khi module được cài vào backend cùng Catalog plugin, nó đăng ký processor với Catalog trước lúc Catalog hoàn tất khởi tạo. Module có thể đưa quy tắc metadata nội bộ vào pipeline xử lý entity, nhưng bản thân processor phải được xây dựng và kiểm thử để không làm mất thông tin sở hữu hoặc tạo quan hệ sai.

### 8.2. Scaffolder: thêm action cho Software Templates

Một module Scaffolder có thể dùng `scaffolderActionsExtensionPoint` để thêm action như `company:ci:createPipeline`. Software Template sau đó tham chiếu ID action trong `steps[].action`. Bên trong action có thể sử dụng service được DI, chẳng hạn logger, config, URL reader hoặc các API client được đăng ký phù hợp.

Điểm phân biệt là **extension point đăng ký action**; khi người dùng chạy template, **Scaffolder thực thi action** theo logic workflow và quyền được cấp. Không nên nhầm lifecycle đăng ký action khi khởi động với lifecycle chạy action nhiều lần theo yêu cầu người dùng.

### 8.3. TechDocs, plugin nội bộ và identity

Các plugin liên quan TechDocs, quản lý danh tính hoặc công cụ DevOps có thể có API mở rộng và dịch vụ riêng tùy phiên bản và thiết kế. Đội platform nên ưu tiên điểm mở rộng chính thức được tài liệu hóa thay vì dựa vào chi tiết nội bộ của package. Với nhu cầu như xác thực danh tính, tùy biến authorization hoặc tích hợp công cụ observability, cần tách:

1. **Quy tắc đăng ký tích hợp** tại startup, thường là module/extension point.
2. **Cơ chế lấy secret và cấu hình**, thường qua service hoặc hệ thống quản lý bí mật.
3. **Kiểm tra quyền lúc yêu cầu được thực thi**, tại plugin, API và cả hệ thống đích.

Việc module đăng ký thành công một tích hợp không có nghĩa người dùng của portal tự động có quyền truy cập Jenkins, Kubernetes, cloud hoặc dữ liệu riêng tư.

## 9. Thiết kế API mở rộng dễ bảo trì và an toàn

### 9.1. Giữ extension point nhỏ, nêu rõ quy tắc xung đột

Nên ưu tiên interface tập trung, ví dụ `addProcessor` hay `addAction`, thay vì một extension point gom hàng chục thao tác không liên quan. Plugin chủ quản cần xác định hành vi khi nhiều module đăng ký cùng ID: từ chối trùng, ưu tiên một nguồn, hay cho phép nhiều handler theo thứ tự có kiểm soát. Trong ví dụ `platform-links`, việc trùng `link.id` được chặn ngay tại `addLink`.

Nếu chỉ cho phép **một implementation duy nhất** (ví dụ task runner), API có thể là `setTaskRunner` và báo lỗi khi module thứ hai cố ghi đè. Việc thay đổi hợp đồng extension point là thay đổi API cho các module; nếu không tương thích ngược, cân nhắc công bố phiên bản mới và chuyển đổi từng module.

### 9.2. Giữ dependency rõ ràng

Mỗi dependency trong `deps` nên có lý do sử dụng. Nếu module cần database để lưu cấu hình, hãy dùng service phù hợp qua DI; nếu chỉ cần đóng góp bộ xử lý, tránh tạo database client hay HTTP client ở cấp module khi chưa cần. Hạn chế dùng service `root` cho state nghiệp vụ, nhất là trong môi trường nhiều replica.

### 9.3. Xác thực, phân quyền và bí mật

Extension point có thể cho phép module đăng ký logic chạy với quyền backend. Vì vậy, **code module là code tin cậy của backend deployment** và cần được review, version/pin dependency, kiểm tra nguồn package và kiểm soát quyền mạng/secret. Đồng thời:

- Không cho phép người dùng trực tiếp gửi URL hay tham số tùy ý để backend gọi ra ngoài nếu chưa có validation, chính sách truy cập và chống SSRF phù hợp.
- Không lưu token/credential trong metadata Catalog, Software Template hoặc log; lấy credential từ cơ chế bí mật và cấu hình được quản trị.
- Đảm bảo action nhạy cảm có authorization tại điểm thực thi và quyền tối thiểu ở hệ thống đích, ngay cả khi biểu mẫu frontend đã ẩn thao tác.
- Ghi nhận kết quả và lỗi đăng ký module/action theo cách không lộ thông tin nhạy cảm.

### 9.4. Vòng đời và khả năng chạy nhiều replica

Extension point thích hợp để lắp ghép **cấu hình/chức năng ở startup**. Một lần đăng ký action hay provider không phải hàng đợi sự kiện runtime. Với state cần tồn tại qua restart và chia sẻ giữa các replica, nên chọn storage/database hoặc dịch vụ phù hợp. Cân nhắc kiểm thử độc lập plugin/module với `@backstage/backend-test-utils` và dùng mocks cho các service dependency khi cần.

## 10. Phân tích lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/xử lý |
| --- | --- | --- |
| Backend không khởi động vì service chưa được cung cấp | Service ref được yêu cầu nhưng thiếu factory/default factory | Kiểm tra `deps`, factory đã được cài vào backend và trùng ID/type theo package |
| Báo vòng phụ thuộc khi bootstrap | Hai hoặc nhiều service factory yêu cầu lẫn nhau | Xem đồ thị `deps`, tách interface/cấu trúc để bỏ chu trình |
| Module không có extension point mong đợi | Sai `pluginId`, sai package/node reference, plugin đích không được cài hoặc plugin không công bố point đó | Đối chiếu plugin đích và module cùng backend instance, kiểm tra extension point export |
| Hai module gây lỗi đăng ký | Trùng ID action, processor hoặc cấu hình singleton theo quy tắc plugin | Xác định module nào đăng ký, chuẩn hóa ID hoặc thay quy tắc xung đột |
| Plugin không thấy đóng góp | Đăng ký sau `init`, module không được cài, hoặc dùng sai hook | Đăng ký trực tiếp trong `init` của module và xác nhận startup thành công |
| Logger hay database có ngữ cảnh ngoài dự kiến | Hiểu nhầm `root` và `plugin` scope | Kiểm tra `createServiceRef` và scope; module dùng scope của plugin mà nó mở rộng |
| Template gọi action nhưng thiếu quyền | Chỉ đăng ký action, chưa thiết lập authorization cho request thực tế | Kiểm tra policy của Backstage, credential backend và quyền công cụ đích |
| Plugin hoạt động local nhưng sai khi chạy nhiều replica | Lưu trạng thái nghiệp vụ trong bộ nhớ của một process | Chuyển state sang cơ chế bền vững/dùng chung và thiết kế xử lý đồng thời |

Khi điều tra startup, nên đọc **thông báo lỗi đầu tiên** về service/extension point chưa giải quyết, plugin ID hoặc registration conflict. Những lỗi xuất hiện sau có thể chỉ là hậu quả của một dependency chưa được khởi tạo.

## 11. Bài thực hành định hướng

Hãy thiết kế một **backend module cho DEVOPS_BACKSTAGE** để bổ sung một action Scaffolder tạo CI pipeline theo chuẩn đội platform, đồng thời dùng logger và configuration service:

1. Xác định plugin đích (`scaffolder`), module ID và extension point phù hợp.
2. Vẽ luồng từ `backend.add(module)` đến khi module đăng ký action, sau đó Scaffolder khởi động.
3. Viết skeleton `createBackendModule` có `deps` gồm extension point và `coreServices.logger`; mô tả các dependency khác mà action cần để gọi CI API.
4. Phân biệt bước **đăng ký action khi startup** với bước **thực thi action khi người dùng chạy Software Template**.
5. Chỉ rõ nơi xử lý input validation, quản lý token, kiểm tra quyền, retry và audit khi CI API lỗi.
6. Mô tả cách kiểm thử: module đăng ký action đúng một lần, conflict ID được xử lý rõ ràng, và action không lộ token trong log/response.

**Kết quả cần đạt:** có thể trả lời “Tại sao module dùng extension point, tại sao vẫn cần DI, ai cung cấp implementation và tại thời điểm nào mỗi dependency được sử dụng?”, đồng thời áp dụng sự phân biệt đó để mở rộng Catalog, Software Templates và các tích hợp DevOps một cách bảo trì được.

## Tài liệu tham khảo

- [Backstage – Backend System](https://backstage.io/docs/backend-system/)
- [Backstage – Backend System Architecture](https://backstage.io/docs/backend-system/architecture/)
- [Backstage – Backend Services](https://backstage.io/docs/backend-system/architecture/services/)
- [Backstage – Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/)
- [Backstage – Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/)
- [Backstage – Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/)
- [Backstage – Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/)
