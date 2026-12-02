# Phân biệt backend plugin, backend module và service factory

## 1. Mục tiêu và bối cảnh

Backstage Backend System được xây dựng theo kiến trúc mô-đun. Một backend instance có thể cài đặt nhiều plugin, module và service factory. Ba thành phần này cùng tham gia quá trình khởi động, nhưng đảm nhiệm những việc khác nhau:

- **Backend plugin** cung cấp chức năng backend chính, ví dụ Software Catalog, Scaffolder hoặc API nội bộ của tổ chức.
- **Backend module** mở rộng hoặc tùy biến một plugin có sẵn thông qua extension point mà plugin đó công bố.
- **Service factory** tạo implementation cho một service interface và đưa implementation đó vào dependency injection container của backend.

Nếu chọn sai thành phần, kiến trúc có thể trở nên khó bảo trì. Ví dụ, tạo plugin mới chỉ để thêm một Catalog processor sẽ làm phát sinh ranh giới plugin không cần thiết. Ngược lại, dùng module để triển khai một domain API độc lập sẽ khiến chức năng bị gắn chặt vào plugin khác. Dùng service factory để đăng ký một route HTTP mới cũng nhầm lẫn giữa dependency dùng chung và chức năng nghiệp vụ.

Bài học thuộc chương **Mở rộng backend** của module DEVOPS_BACKSTAGE, tập trung vào cách phân biệt ba thành phần và cách chúng phối hợp trong Backend System mới. Sau bài học, bạn có thể:

1. Mô tả vai trò của backend instance, plugin, module, service và service factory.
2. Xác định khi nào nên tạo plugin mới, khi nào nên mở rộng plugin bằng module.
3. Thiết kế service interface và `ServiceRef` cho dependency có thể thay thế.
4. Viết khung `createBackendPlugin`, `createBackendModule` và `createServiceFactory`.
5. Đăng ký feature vào backend instance và hiểu thứ tự khởi tạo.
6. Tránh các lỗi thường gặp về extension point, dependency graph, scope và plugin isolation.

## 2. Bức tranh tổng thể của Backend System

### 2.1. Backend instance là nơi lắp ráp

Backend instance là đơn vị khởi tạo và triển khai backend. Nó không tự chứa chức năng nghiệp vụ của Catalog hay Scaffolder; nhiệm vụ chính là lắp ráp các feature được cài đặt, cung cấp core services và quản lý vòng đời khởi động.

Ví dụ tối giản:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend'));

backend.start();
```

`createBackend()` tạo backend instance với các implementation mặc định cho core services. `backend.add()` đăng ký feature sẽ chạy trong instance đó. `backend.start()` bắt đầu quá trình khởi tạo và kiểm tra dependency/conflict.

Một backend instance có thể chứa nhiều plugin và module. Tổ chức cũng có thể tách thành nhiều backend deployment để scale hoặc cô lập tính năng. Ranh giới triển khai nằm ở backend instance; không phải cứ cài thêm một plugin là phải tạo một deployment mới.

### 2.2. Ba thành phần nằm ở các lớp khác nhau

```mermaid
flowchart TD
    B["Backend instance / DI container"]
    B --> P["Backend plugin"]
    B --> M["Backend module"]
    B --> F["Service factory"]
    M -->|"Mở rộng plugin qua extension point"| P
    F -->|"Cung cấp implementation cho ServiceRef"| P
    F -->|"Cung cấp implementation cho ServiceRef"| M
    P -->|"Đăng ký init, route, processor hoặc chức năng"| X["Backend runtime"]
```

Sơ đồ mô tả quan hệ khái niệm. Service factory có thể cung cấp service cho plugin hoặc module; module được gắn với một plugin đích và dùng extension point/service của plugin đó. Backend instance giải quyết các dependency và điều phối startup.

### 2.3. Bảng phân biệt nhanh

| Thành phần | Trách nhiệm | API tạo | Cách kết nối |
| --- | --- | --- | --- |
| Backend plugin | Cung cấp chức năng backend chính | `createBackendPlugin` | Đăng ký vào backend instance |
| Backend module | Bổ sung hành vi cho plugin đích | `createBackendModule` | Dùng extension point của plugin và cùng backend instance |
| Service factory | Cung cấp implementation cho service interface | `createServiceFactory` | Đăng ký provider cho `ServiceRef` trong backend instance |

Plugin tạo ra capability. Module thay đổi hoặc bổ sung capability bên trong plugin. Service factory cung cấp dependency để plugin/module sử dụng.

## 3. Backend plugin

### 3.1. Plugin cung cấp chức năng độc lập

Backend plugin là đơn vị cung cấp chức năng chính của backend. Ví dụ:

- `catalog`: lưu trữ, truy vấn và xử lý Software Catalog entities.
- `scaffolder`: chạy Software Template tasks và custom actions.
- `search`: cung cấp khả năng tìm kiếm.
- Plugin nội bộ như `release-insights`: cung cấp API và quy trình đọc thông tin release.

Plugin có `pluginId` duy nhất và callback `register`. Plugin khai báo service dependencies, extension points mà nó cung cấp và các bước khởi tạo qua `env.registerInit`.

Theo nguyên tắc cô lập của Backend System, plugin không gọi trực tiếp code nội bộ của plugin khác để giao tiếp nghiệp vụ. Nếu hai plugin cần trao đổi dữ liệu nghiệp vụ, chúng nên dùng API qua network. Các service dùng chung như logger, config hoặc database abstraction là dependency hạ tầng do Backend System cung cấp.

### 3.2. Tạo plugin bằng createBackendPlugin

Ví dụ plugin `release-insights` dùng logger core service khi khởi động:

```ts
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
        logger.info('Release Insights backend initialized');
      },
    });
  },
});
```

Plugin được export từ package backend và có thể cài vào backend instance:

```ts
import { createBackend } from '@backstage/backend-defaults';
import releaseInsightsPlugin from '@internal/plugin-release-insights-backend';

const backend = createBackend();
backend.add(releaseInsightsPlugin);
backend.start();
```

Trong ví dụ thực tế, plugin có thể phụ thuộc thêm `coreServices.httpRouter`, `coreServices.database`, `coreServices.rootConfig`, `coreServices.scheduler` hoặc service do package khác cung cấp. Chỉ khai báo dependency mà plugin thực sự sử dụng.

### 3.3. Plugin đăng ký extension point

Plugin có thể cung cấp extension point để module bổ sung chức năng. Ví dụ Scaffolder có thể công bố extension point cho các module đăng ký custom actions. Catalog công bố extension point cho processing extensions.

Extension point là API mà plugin chủ động mở ra để cho phép tùy biến. Plugin quyết định interface nào được hỗ trợ và thời điểm sử dụng các extension đã đăng ký.

Một plugin có thể công bố nhiều extension points. Nên thiết kế các interface nhỏ, có trách nhiệm rõ ràng và có thể duy trì qua nhiều phiên bản.

### 3.4. Cấu hình hay extension point?

Ưu tiên static configuration khi chỉ cần thay đổi giá trị như URL, timeout, tên môi trường hoặc feature flag. Dùng extension point khi cần chèn implementation hoặc logic mới, ví dụ thêm processor, provider, action hay policy evaluator.

Không cần tạo module chỉ để đổi một giá trị cấu hình đã được plugin hỗ trợ.

### 3.5. Plugin cần tuân thủ isolation và scalability

- Không lưu trạng thái nghiệp vụ chỉ trong memory nếu plugin có thể chạy nhiều replicas.
- Lưu state bền vững trong database hoặc external service.
- Không import trực tiếp implementation nội bộ của plugin khác để gọi nghiệp vụ.
- Nếu muốn plugin khác tích hợp, công bố API client/contract trong node library package và giao tiếp qua API runtime phù hợp.
- Không giả định plugin luôn chạy cùng process với plugin khác; kiến trúc cho phép tách chúng thành các backend deployments khác nhau.

## 4. Backend module

### 4.1. Module mở rộng một plugin đích

Backend module bổ sung tính năng hoặc thay đổi hành vi của một plugin đã tồn tại. Module:

- Có `pluginId` xác định plugin mà nó mở rộng.
- Có `moduleId` duy nhất trong phạm vi plugin đó.
- Dùng extension point do plugin đích công bố.
- Có thể phụ thuộc vào service của plugin đích và core services.
- Phải được cài trong cùng backend instance với plugin đích.

Module không tự tạo ranh giới plugin độc lập. Nó là phần mở rộng được cài kèm plugin mà nó nhắm tới.

Khi module phụ thuộc vào plugin-scoped service của plugin đích, module nhận đúng instance service mà plugin đích sẽ nhận sau đó. Module không có bộ plugin-scoped service riêng; đây là một phần của quan hệ mở rộng plugin.

Ví dụ:

- Thêm Catalog processor để đọc annotation nội bộ.
- Thêm Catalog entity provider cho hệ thống CMDB.
- Thêm Scaffolder action để tạo repository theo chuẩn tổ chức.
- Thêm auth provider hoặc integration handler vào plugin có extension point tương ứng.

### 4.2. Tạo module bằng createBackendModule

Ví dụ module thêm một processor vào Software Catalog:

```ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { catalogProcessingExtensionPoint } from '@backstage/plugin-catalog-node';
import { MyCustomProcessor } from './MyCustomProcessor';

export const catalogCustomProcessorModule = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'custom-processor',

  register(env) {
    env.registerInit({
      deps: {
        catalog: catalogProcessingExtensionPoint,
        logger: coreServices.logger,
      },
      async init({ catalog, logger }) {
        catalog.addProcessor(new MyCustomProcessor(logger));
      },
    });
  },
});
```

`catalogProcessingExtensionPoint` được import từ package `@backstage/plugin-catalog-node`, là package thư viện công bố extension point. Module không cần import trực tiếp implementation package `@backstage/plugin-catalog-backend`.

Trong ví dụ, `MyCustomProcessor` là class do tổ chức viết và phải triển khai interface Catalog processor tương ứng với version Backstage đang dùng. Module nhận extension point và logger trong `deps`, rồi đăng ký processor trong `init`.

### 4.3. Cài module cùng plugin đích

Đăng ký cả Catalog plugin và module vào cùng backend instance:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@internal/plugin-catalog-backend-module-custom-processor'));

backend.start();
```

Module không thể mở rộng Catalog nếu Catalog plugin không được cài trong backend instance đó. Nếu Catalog được triển khai ở backend instance khác, module phải được cài cùng instance đang chạy Catalog.

### 4.4. Thứ tự khởi tạo

Các module mở rộng một plugin được khởi tạo trước plugin đó. Backend đợi các `init` của module hoàn tất để plugin có thể sử dụng đầy đủ các extension đã đăng ký.

Điều này có hai hệ quả:

1. Module phải đăng ký extension point trong thời gian `init` của nó.
2. Khi `init` của module đã hoàn tất, module không thể tiếp tục thêm extension vào plugin theo cách trì hoãn tùy ý.

```mermaid
sequenceDiagram
    participant B as Backend instance
    participant M as Backend module
    participant P as Target plugin
    B->>M: Resolve dependencies và init
    M->>P: Đăng ký extension qua ExtensionPoint
    M-->>B: Init hoàn tất
    B->>P: Init plugin
    P->>P: Sử dụng các extension đã đăng ký
```

### 4.5. Module có thể mở rộng nhiều extension point

Một module có thể phụ thuộc nhiều extension points của cùng plugin đích. Ví dụ một module Catalog có thể đăng ký processor và entity provider nếu hai phần đó cùng phục vụ một integration.

Tuy nhiên, nên tách thành các module/package riêng khi chức năng không liên quan hoặc cần cài đặt độc lập. Mỗi module package thường nên export một module instance; module đó có thể mở rộng nhiều extension points liên quan.

### 4.6. Extension point là public API

Extension point là hợp đồng giữa plugin và module. Plugin cần thiết kế interface nhỏ, tên rõ ràng và cân nhắc khả năng tương thích:

- Chỉ công bố các hook thực sự cần thiết.
- Dùng interface/options object để có thể mở rộng tham số.
- Tránh yêu cầu module phụ thuộc vào private implementation.
- Khi cần breaking change, cân nhắc tạo extension point version mới và deprecate phiên bản cũ.
- Ghi rõ thứ tự thực thi nếu nhiều module cùng đăng ký extension.

Module chỉ có thể sử dụng extension point mà plugin đích công bố. Nếu plugin không có extension point phù hợp, không thể ép module truy cập nội bộ plugin; hãy đề xuất API mở rộng hoặc cân nhắc thiết kế lại ranh giới.

## 5. Service và service factory

### 5.1. Service là interface được inject

Backend services cung cấp chức năng dùng chung cho plugin và module. Một service được mô tả bằng interface TypeScript và một `ServiceRef` để khai báo dependency.

Ví dụ service cung cấp khả năng đọc release metadata:

```ts
import { createServiceRef } from '@backstage/backend-plugin-api';

export interface ReleaseMetadataService {
  getLatestRelease(
    serviceName: string,
  ): Promise<{ version: string } | undefined>;
}

export const releaseMetadataServiceRef =
  createServiceRef<ReleaseMetadataService>({
    id: 'release-insights.release-metadata',
  });
```

`ServiceRef` là định danh cho interface; nó không phải implementation. Plugin/module khai báo dependency bằng reference này và Backend System sẽ tìm service factory phù hợp để tạo instance.

ID của service cần duy nhất trong backend, thông thường theo dạng `<pluginId>.<serviceName>`.

### 5.2. createServiceFactory cung cấp implementation

Service factory xác định:

- `service`: service reference mà factory sẽ implement.
- `deps`: những service khác cần để tạo implementation.
- `factory`: hàm nhận các dependency đã được resolve và trả về object triển khai interface.

Ví dụ implementation mặc định:

```ts
import {
  coreServices,
  createServiceFactory,
} from '@backstage/backend-plugin-api';
import { releaseMetadataServiceRef } from './ReleaseMetadataService';

export const releaseMetadataServiceFactory = createServiceFactory({
  service: releaseMetadataServiceRef,
  deps: {
    logger: coreServices.logger,
  },
  factory({ logger }) {
    return {
      async getLatestRelease(serviceName) {
        logger.info('Looking up latest release for ' + serviceName);

        // Thay bằng repository/API client thực tế.
        return undefined;
      },
    };
  },
});
```

Factory cũng có thể là async nếu cần khởi tạo connection hoặc đọc tài nguyên trước khi trả implementation. Không tạo dependency vòng giữa các service factories; Backend System phát hiện dependency cycle và từ chối khởi động backend.

### 5.3. Plugin sử dụng service qua ServiceRef

Plugin không cần biết service được implement bởi class nào hoặc package nào. Nó chỉ khai báo interface reference:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { releaseMetadataServiceRef } from './ReleaseMetadataService';

export const releaseInsightsPlugin = createBackendPlugin({
  pluginId: 'release-insights',

  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
        releaseMetadata: releaseMetadataServiceRef,
      },
      async init({ logger, releaseMetadata }) {
        const release = await releaseMetadata.getLatestRelease('payment-api');

        logger.info(
          release
            ? 'Latest payment-api release: ' + release.version
            : 'No payment-api release found',
        );
      },
    });
  },
});
```

Backend instance đăng ký factory và plugin:

```ts
import { createBackend } from '@backstage/backend-defaults';
import { releaseMetadataServiceFactory } from './releaseMetadataServiceFactory';
import { releaseInsightsPlugin } from './plugin';

const backend = createBackend();

backend.add(releaseMetadataServiceFactory);
backend.add(releaseInsightsPlugin);

backend.start();
```

Khi khởi tạo plugin, backend resolve `releaseMetadataServiceRef` bằng factory đã đăng ký và inject implementation vào callback `init`.

### 5.4. Service scope: plugin và root

Service reference có hai scope:

| Scope | Vòng đời instance | Khi phù hợp |
| --- | --- | --- |
| `plugin` | Một instance cho từng plugin sử dụng service; module mở rộng plugin nhận instance của plugin đích | Mặc định nên chọn; cần context theo plugin hoặc cô lập state |
| `root` | Một instance dùng chung trong một backend instance | Chức năng hạ tầng thực sự ở cấp backend, không phụ thuộc context của plugin |

Plugin scope là mặc định. Nó giúp service có thể dùng plugin metadata và logger mang nhãn plugin tương ứng.

Root-scoped service chỉ được phụ thuộc vào các root-scoped services. Nó luôn được khởi tạo ngay cả khi không có plugin nào yêu cầu. Vì những ràng buộc đó, root scope ít phổ biến hơn; chỉ dùng khi thật sự cần một implementation ở cấp backend.

Không chọn root scope chỉ để chia sẻ mutable business state giữa các plugin. Các plugin cần trao đổi nghiệp vụ nên giữ ranh giới API/network như kiến trúc plugin isolation.

### 5.5. Default service factory

Một service reference có thể khai báo `defaultFactory`. Khi backend không đăng ký factory tường minh cho service đó, default factory sẽ cung cấp implementation mặc định.

Điều này hữu ích khi package export service dùng bởi plugin khác và muốn người dùng có thể sử dụng service mà không phải tự lắp factory trong backend.

Ví dụ rút gọn:

```ts
import {
  coreServices,
  createServiceFactory,
  createServiceRef,
} from '@backstage/backend-plugin-api';

export interface FeatureFlagService {
  isEnabled(flag: string): Promise<boolean>;
}

export const featureFlagServiceRef = createServiceRef<FeatureFlagService>({
  id: 'release-insights.feature-flags',
  defaultFactory: async service =>
    createServiceFactory({
      service,
      deps: { logger: coreServices.logger },
      factory({ logger }) {
        return {
          async isEnabled(flag) {
            logger.debug('Using default feature flag implementation: ' + flag);
            return false;
          },
        };
      },
    }),
});
```

Tuy nhiên, chỉ cung cấp default factory nếu implementation có thể an toàn khi được tạo ở các dependency graph/package version khác nhau. Nếu service yêu cầu một implementation duy nhất hoặc có shared root context nhạy cảm với duplicate package installation, yêu cầu integrator đăng ký factory tường minh sẽ an toàn hơn.

### 5.6. Override implementation

Service factory là điểm tùy biến implementation. Backend chỉ nên có một factory được chọn cho mỗi service trong một backend instance. Nếu muốn thay implementation mặc định bằng implementation riêng:

1. Giữ nguyên interface và `ServiceRef`.
2. Tạo factory mới implement cùng interface.
3. Đảm bảo backend đăng ký đúng một provider được chọn cho reference đó.
4. Kiểm tra dependency và scope tương thích.
5. Test plugin consumer với implementation thay thế.

Không tạo hai factory cạnh tranh cho cùng một service rồi kỳ vọng backend tự chọn theo thứ tự đăng ký.

## 6. Cách ba thành phần phối hợp

### 6.1. Ví dụ: thêm Catalog processor

Giả sử tổ chức cần đọc annotation `acme.example.com/team-tier` và gắn thông tin vào Catalog entity.

- Catalog backend plugin cung cấp chức năng Catalog và `catalogProcessingExtensionPoint`.
- Custom Catalog module đăng ký `MyCustomProcessor` qua extension point.
- Module có thể dùng `coreServices.logger` hoặc service riêng qua `ServiceRef`.
- Service factory cung cấp implementation cho service mà processor/module cần.

Trong trường hợp này, module là lựa chọn phù hợp vì tính năng chỉ mở rộng pipeline xử lý của Catalog. Không cần tạo một backend plugin mới chỉ để thêm processor.

### 6.2. Ví dụ: tạo hệ thống Release Insights độc lập

Nếu tổ chức cần API riêng để truy vấn release, lưu lịch sử promotion, cung cấp endpoint và có lifecycle/deployment riêng, hãy tạo backend plugin `release-insights`.

Plugin này có thể:

- Đăng ký router và API endpoint.
- Dùng database/core services.
- Công bố service interface nếu cần capability dùng chung.
- Công bố extension point nếu muốn module khác bổ sung provider.

Nếu một package khác cần thay đổi hành vi bên trong `release-insights`, có thể tạo module nhắm tới plugin này, miễn plugin đã công bố extension point thích hợp.

### 6.3. Ví dụ: thay cách truy cập release database

Nếu plugin cần một abstraction `ReleaseMetadataService` nhưng mỗi môi trường dùng một implementation khác nhau, hãy dùng service interface và service factory:

- Local development có thể dùng in-memory/mock implementation.
- Production có thể dùng database-backed implementation.
- Integration test có thể dùng fake implementation.

Plugin consumer giữ nguyên code vì nó chỉ phụ thuộc `releaseMetadataServiceRef`.

## 7. Quy tắc lựa chọn

### 7.1. Cây quyết định

```mermaid
flowchart TD
    A["Cần thêm chức năng backend?"] --> B{"Đây là capability độc lập có API/lifecycle riêng?"}
    B -->|Có| P["Tạo backend plugin"]
    B -->|Không| C{"Cần thay implementation của service interface?"}
    C -->|Có| F["Tạo service factory"]
    C -->|Không| D{"Plugin đích có extension point phù hợp?"}
    D -->|Có| M["Tạo backend module"]
    D -->|Không| E["Đề xuất extension point hoặc thiết kế lại plugin"]
```

Nếu chỉ thay URL, timeout hoặc giá trị cấu hình mà plugin đã hỗ trợ, dùng static configuration trước khi tạo thêm module/service.

### 7.2. Ma trận tình huống

| Nhu cầu | Lựa chọn | Lý do |
| --- | --- | --- |
| Tạo API nghiệp vụ mới cho release history | Backend plugin | Capability có endpoint, data model và lifecycle riêng |
| Thêm processor vào Catalog | Backend module | Mở rộng Catalog qua extension point |
| Thêm custom action vào Scaffolder | Backend module | Scaffolder công bố extension point cho action |
| Thay implementation của service interface | Service factory | Cung cấp implementation cho `ServiceRef` |
| Đổi timeout/URL của plugin | Static configuration | Chỉ thay tham số cấu hình |
| Cài plugin và module vào deployment | Backend instance | Backend instance lắp ráp và khởi động feature |

### 7.3. Những nhầm lẫn cần tránh

- **Module không phải plugin con:** module không tạo API boundary độc lập và phải chạy cùng plugin đích.
- **Service factory không phải service:** factory tạo implementation; service là interface/instance được inject.
- **ServiceRef không tự tạo implementation:** cần factory được đăng ký hoặc default factory.
- **Extension point không phải service factory:** extension point do plugin cung cấp để module đăng ký phần mở rộng; service factory cung cấp implementation cho service reference.
- **Backend instance không phải plugin:** nó lắp ráp và điều phối feature.
- **Thêm package không đồng nghĩa thêm deployment:** nhiều feature có thể chạy trong một backend instance.

## 8. Cấu trúc package và naming

Các package thường gặp:

| Package | Vai trò |
| --- | --- |
| `plugin-<pluginId>-backend` | Implementation của backend plugin |
| `plugin-<pluginId>-node` | Extension points, types và utility mà module/consumer cần |
| `plugin-<pluginId>-backend-module-<moduleId>` | Module mở rộng plugin |
| `packages/backend` | Backend instance lắp ráp các feature |

Quy ước naming:

- `pluginId` là ID ổn định của plugin và thường khớp tên package sau khi bỏ `-backend`.
- `moduleId` nhận diện module trong plugin đích.
- Service ID cần globally unique, thường có dạng `<pluginId>.<serviceName>`.
- Extension point ID nên mô tả capability, ví dụ `catalog.processing`.

Module nên phụ thuộc vào package node/library công bố extension point thay vì import trực tiếp backend plugin package. Điều này giảm nguy cơ duplicate plugin package và giữ ranh giới public API.

## 9. Kiểm thử và troubleshooting

### 9.1. Kiểm thử plugin

- Xác minh plugin đăng ký đúng `pluginId`.
- Kiểm tra dependency được inject vào `init`.
- Kiểm tra route hoặc API endpoint hoạt động.
- Mock core services hoặc custom service bằng backend test utilities.
- Kiểm tra plugin không giữ mutable state trong memory nếu chạy nhiều replicas.

### 9.2. Kiểm thử module

- Cài module cùng plugin đích trong test backend.
- Xác minh extension được đăng ký trước plugin init.
- Kiểm tra processor/provider/action được plugin nhận và sử dụng.
- Kiểm tra hành vi khi plugin đích không được cài.
- Kiểm tra lỗi khi extension bị đăng ký trùng hoặc module thiếu dependency.

### 9.3. Kiểm thử service factory

- Xác minh factory implement đúng service interface.
- Kiểm tra mọi dependency trong `deps` có provider.
- Kiểm tra plugin-scoped service được tạo với scope mong muốn.
- Test thay factory bằng fake/mock implementation.
- Kiểm tra dependency cycle và provider conflict.

### 9.4. Troubleshooting

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Backend không khởi động vì missing service | Plugin/module phụ thuộc `ServiceRef` chưa có factory | Đăng ký factory hoặc khai báo `defaultFactory` |
| Backend báo circular dependency | Hai service factories phụ thuộc lẫn nhau | Tách interface hoặc đảo chiều dependency |
| Module không có tác dụng | Module không được add hoặc sai `pluginId` | Cài module cùng backend instance với plugin đích |
| Extension không được plugin nhận | Module dùng sai extension point hoặc đăng ký sau init | Kiểm tra public extension point và đăng ký trong module init |
| Import module kéo theo backend plugin package | Module phụ thuộc sai package | Import extension point từ plugin node package |
| Trùng module ID hoặc plugin ID | Naming/registration conflict | Đảm bảo ID duy nhất trong phạm vi tương ứng |
| Service factory bị xung đột | Nhiều provider cùng implement một service | Chỉ đăng ký một factory được chọn cho `ServiceRef` |
| Root service không truy cập plugin service | Root scope chỉ phụ thuộc root scope | Chuyển service về plugin scope hoặc tách dependency |
| Plugin hoạt động khi chạy đơn instance nhưng lỗi khi scale | Mutable state nằm trong memory | Đưa state sang database/external service |

## 10. Bài tập thực hành

Một tổ chức đang dùng Backstage với Catalog và Scaffolder. Họ cần:

- Thêm processor để đọc metadata nội bộ vào Catalog.
- Thêm action tạo change request vào Scaffolder.
- Xây API `release-insights` để tra cứu lịch sử release.
- Cho phép plugin `release-insights` sử dụng một abstraction đọc release metadata có thể thay bằng implementation khác giữa staging và production.

Hãy thực hiện:

1. Chọn thành phần phù hợp cho từng yêu cầu và giải thích lý do.
2. Viết khung `createBackendModule` cho Catalog processor.
3. Mô tả extension point mà Scaffolder module sử dụng.
4. Viết khung `createBackendPlugin` cho `release-insights`.
5. Khai báo `ReleaseMetadataService` và `releaseMetadataServiceRef`.
6. Viết `createServiceFactory` cho implementation mặc định.
7. Đăng ký plugin, module và service factory vào backend instance.
8. Vẽ dependency graph và giải thích thứ tự init.
9. Đề xuất test cho missing provider, duplicate factory, extension point và plugin isolation.

**Tiêu chí hoàn thành:** phân biệt đúng capability độc lập, phần mở rộng plugin và implementation dependency; module được cài cùng plugin đích; service factory implement đúng `ServiceRef`; backend startup giải quyết được dependency graph; không có circular dependency hoặc vi phạm plugin isolation.

## Tài liệu tham khảo chính thức

- [Backstage – Backend System Overview](https://backstage.io/docs/backend-system/)
- [Backstage – Backend Instances](https://backstage.io/docs/backend-system/architecture/backends/)
- [Backstage – Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/)
- [Backstage – Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/)
- [Backstage – Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/)
- [Backstage – Backend Services and Service Factories](https://backstage.io/docs/backend-system/architecture/services/)
- [Backstage – Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/)
