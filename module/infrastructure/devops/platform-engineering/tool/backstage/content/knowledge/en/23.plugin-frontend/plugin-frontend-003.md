# Sử dụng frontend plugin, module và extension theo hệ thống đang dùng

## 1. Mục tiêu bài học

Backstage có hai thế hệ frontend system đang được sử dụng trong các ứng dụng thực tế: Legacy Frontend System và New Frontend System. Cả hai đều cho phép tích hợp plugin vào Developer Portal, nhưng cách khai báo plugin, tạo page, ghép nội dung vào Software Catalog, quản lý API và điều hướng khác nhau.

Trong Legacy Frontend System, app thường tự ghép plugin bằng React component, route, sidebar và entity page. Trong New Frontend System, plugin cung cấp các extension; app kết hợp chúng thành một cây extension. Frontend module cho phép bổ sung hoặc thay thế extension của một plugin đã cài mà không phải viết lại toàn bộ plugin. Extension blueprint cung cấp mẫu có kiểu rõ ràng để tạo page, API, entity card, entity content, search result item và nhiều thành phần khác.

Bài học thuộc chương **Plugin frontend** của module **DEVOPS_BACKSTAGE**. Module xây dựng cổng thông tin lập trình viên với Software Catalog, metadata sở hữu, Software Templates và TechDocs; frontend plugin tạo nên trải nghiệm tích hợp giữa các công cụ DevOps. Sau bài này, bạn có thể:

- Nhận diện Legacy Frontend System và New Frontend System trong một Backstage app.
- Phân biệt frontend plugin, frontend module, extension và extension blueprint.
- Cài đặt plugin theo đúng cơ chế của hệ thống đang dùng.
- Tạo page extension bằng PageBlueprint.
- Thêm entity card hoặc entity content vào Software Catalog.
- Dùng frontend module để bổ sung hoặc override extension của plugin khác.
- Kết nối plugin qua route reference và external route binding.
- Tích hợp Utility API, dữ liệu entity, feature flag và điều kiện hiển thị.
- Tùy chỉnh frontend plugin trong Legacy Frontend System bằng route, sidebar và EntityPage.
- Kiểm thử component, extension, route và hành vi tích hợp.
- Chuyển app từ Legacy sang New Frontend System theo từng giai đoạn.

## 2. Xác định frontend system của ứng dụng

### 2.1. Legacy Frontend System

Một app legacy thường khởi tạo bằng createApp từ package @backstage/app-defaults. Danh sách plugin, API factory, route và các thành phần UI được ghép tường minh trong code của app.

Dấu hiệu thường gặp:

- File packages/app/src/App.tsx có createApp, FlatRoutes và các component Route.
- Page plugin được import trực tiếp rồi đặt trong route.
- Sidebar được định nghĩa trong packages/app/src/components/Root/Root.tsx.
- Entity page được ghép bằng EntityLayout, EntityLayout.Route và EntitySwitch.
- API frontend được khai báo qua API factory và API reference theo cơ chế legacy.

Ví dụ cấu trúc:

```tsx
import { createApp } from '@backstage/app-defaults';
import { FlatRoutes, Route } from '@backstage/core-app-api';
import { CatalogIndexPage } from '@backstage/plugin-catalog';

const routes = (
  <FlatRoutes>
    <Route path="/catalog" element={<CatalogIndexPage />} />
  </FlatRoutes>
);

const app = createApp({
  // Khai báo APIs, theme, sign-in page và bindRoutes nếu cần.
});

const AppProvider = app.getProvider();
const AppRouter = app.getRouter();
const Root = app.getRoot();

const App = () => (
  <AppProvider>
    <AppRouter>
      <Root>{routes}</Root>
    </AppRouter>
  </AppProvider>
);

export default App;
```

Đây là ví dụ rút gọn để nhận diện cấu trúc legacy; ứng dụng thực tế thường khai báo thêm APIs, theme, sign-in page, entity page và root component. Khi tích hợp plugin, hãy kiểm tra cách app hiện tại tạo routes và root trước khi sao chép hướng dẫn.

### 2.2. New Frontend System

New Frontend System dùng extension tree để lắp ghép giao diện. App thường được tạo bằng createApp từ package @backstage/frontend-defaults và nhận danh sách features. Một feature có thể là frontend plugin hoặc frontend module.

Dấu hiệu thường gặp:

- packages/app/src/App.tsx import createApp từ @backstage/frontend-defaults.
- App khai báo features hoặc bật feature discovery.
- Plugin export một frontend plugin instance làm default export.
- Page, navigation, API và entity content được cung cấp dưới dạng extension.
- Cấu hình app có thể bật/tắt hoặc thay đổi extension thông qua app.extensions.

Ví dụ app tối giản:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import catalogPlugin from '@backstage/plugin-catalog/alpha';

const app = createApp({
  features: [catalogPlugin],
});

export default app.createRoot();
```

Trong app mới, feature discovery thường được bật bằng:

```yaml
app:
  packages: all
```

Khi đó, các frontend feature tương thích được phát hiện từ dependency của app package. Có thể dùng include hoặc exclude để kiểm soát package được khám phá. Feature discovery cần app được build bằng @backstage/cli. Hãy kiểm tra package export và frontend system support nếu đã cài plugin nhưng feature không xuất hiện.

### 2.3. Cách nhận diện nhanh

| Dấu hiệu | Legacy Frontend System | New Frontend System |
| --- | --- | --- |
| Khởi tạo app | @backstage/app-defaults | @backstage/frontend-defaults |
| Đăng ký plugin | plugins hoặc import component/API thủ công | features và feature discovery |
| Plugin API | createPlugin | createFrontendPlugin |
| Page | createRoutableExtension và Route | PageBlueprint |
| Điều hướng | FlatRoutes, RouteRef, SidebarItem | Page/navigation extension và route reference |
| Entity page | EntityLayout.Route, EntitySwitch | EntityCardBlueprint, EntityContentBlueprint |
| Tùy chỉnh plugin | Props, API factory và code app | Frontend module, extension override và app.extensions |
| Module frontend | Không có API createFrontendModule tương đương | createFrontendModule |

Một app có thể đang ở giai đoạn chuyển tiếp và chứa cả code legacy lẫn New Frontend System. Hãy xác định chính xác plugin/page đang tích hợp thuộc hệ thống nào; không chọn cách triển khai chỉ dựa vào phiên bản Backstage.

## 3. Phân biệt plugin, module, extension và blueprint

### 3.1. Frontend plugin

Frontend plugin đóng gói một nhóm chức năng cho app, ví dụ:

- Một page độc lập như Tech Radar hoặc Search.
- Các page và tab con.
- API frontend hoặc Utility API factory.
- Entity card/content cho Software Catalog.
- Search result renderer.
- Navigation item, action ở page header hoặc theme.

Trong New Frontend System, plugin được tạo bằng createFrontendPlugin từ @backstage/frontend-plugin-api. Mỗi plugin có pluginId duy nhất trong app. Plugin package thường export một plugin instance duy nhất làm default export, ở package root hoặc subpath /alpha tùy trạng thái hỗ trợ.

### 3.2. Frontend extension

Extension là đơn vị cấu thành giao diện trong New Frontend System. Một extension có:

- **ID**: định danh duy nhất trong app, được tạo từ kind, namespace và name.
- **Inputs**: dữ liệu mà extension nhận từ extension con.
- **Outputs**: dữ liệu mà extension cung cấp cho extension cha.
- **Attachment point**: extension cha và input mà extension gắn vào.
- **Factory**: hàm tạo output khi app khởi tạo extension tree.
- **Configuration và điều kiện**: cấu hình cùng điều kiện bật/tắt nếu extension hỗ trợ.

Ví dụ, page extension tạo một page; entity content extension cung cấp nội dung cho entity page; navigation item extension gắn vào input của app navigation. Các extension được app ghép thành một cây rồi framework khởi tạo và render.

```mermaid
flowchart TD
    A["Backstage App"] --> B["App extension tree"]
    B --> C["Plugin: Catalog"]
    B --> D["Plugin: Search"]
    B --> E["Plugin: TechDocs"]
    C --> C1["Catalog page extension"]
    C --> C2["Entity content extension"]
    C --> C3["Entity card extension"]
    D --> D1["Search page extension"]
    D --> D2["Search result item extension"]
    E --> E1["TechDocs page extension"]
```

Extension không phải một React component đơn lẻ. Component React có thể được dùng bên trong extension factory hoặc loader; extension bổ sung hợp đồng và vị trí để app ghép component đó vào đúng nơi.

### 3.3. Extension blueprint

Blueprint là mẫu tạo extension cho một mục đích cụ thể. Thay vì dùng API thấp cấp createExtension trong hầu hết trường hợp, plugin author thường dùng blueprint có sẵn:

| Blueprint | Mục đích | Package thường cung cấp |
| --- | --- | --- |
| PageBlueprint | Tạo page gắn với route của app | @backstage/frontend-plugin-api |
| SubPageBlueprint | Tạo tab/page con bên trong page | @backstage/frontend-plugin-api |
| ApiBlueprint | Đăng ký hoặc override Utility API factory | @backstage/frontend-plugin-api |
| EntityCardBlueprint | Thêm card vào Catalog entity page | @backstage/plugin-catalog-react/alpha |
| EntityContentBlueprint | Thêm tab/content vào Catalog entity page | @backstage/plugin-catalog-react/alpha |
| SearchResultListItemBlueprint | Render một loại Search result | @backstage/plugin-search-react/alpha |
| ThemeBlueprint | Cung cấp theme | @backstage/plugin-app-react/alpha |
| NavContentBlueprint | Thay thế toàn bộ nội dung navigation | @backstage/plugin-app-react/alpha |
| AppRootWrapperBlueprint | Bọc app root bằng provider/component | @backstage/plugin-app-react/alpha |

Mỗi blueprint có phương thức make nhận tham số theo mục đích của blueprint. Ví dụ PageBlueprint.make nhận path, title, icon, route reference và loader. EntityContentBlueprint.make nhận path, title và loader cho nội dung entity.

### 3.4. Frontend module

Frontend module dùng để bổ sung hoặc override extension của một plugin đã tồn tại. Module được tạo bằng createFrontendModule và phải khai báo pluginId của plugin đích.

Module phù hợp khi tổ chức muốn:

- Thêm entity tab vào Catalog mà không sửa package Catalog.
- Thay page Search bằng giao diện tùy chỉnh.
- Thêm hoặc thay navigation extension của một plugin.
- Đóng gói tùy biến nội bộ thành package riêng, có ownership và version riêng.

Nếu plugin đích chưa được cài trong app, module sẽ bị bỏ qua và không có tác dụng. Khi module cung cấp extension trùng ID với extension của plugin, extension từ module được ưu tiên. Vì vậy, cần hiểu extension ID và plugin ID trước khi tạo module.

**Frontend module khác backend module.** Backend module mở rộng backend plugin qua backend extension point; frontend module ghép hoặc thay extension trong app UI. Không dùng package hoặc API của hệ thống này thay cho hệ thống kia.

## 4. Tạo page plugin trong New Frontend System

### 4.1. Tạo plugin package

Có thể tạo package bằng lệnh scaffold:

```bash
yarn new
```

Chọn frontend plugin theo template phù hợp với phiên bản Backstage. Một số scaffold có thể tạo code tương thích Legacy Frontend System; khi đó cần chuyển plugin wiring sang New Frontend System theo tài liệu hiện hành.

Cấu trúc package minh họa:

```text
plugins/service-health/
├── package.json
└── src/
    ├── components/
    │   └── ServiceHealthPage/
    │       └── index.tsx
    ├── routes.ts
    ├── plugin.tsx
    └── index.ts
```

### 4.2. Khai báo route reference

Route reference cho phép plugin khác tạo liên kết đến page mà không phụ thuộc path cụ thể:

```ts
import { createRouteRef } from '@backstage/frontend-plugin-api';

export const rootRouteRef = createRouteRef();
```

Tách route reference ra file riêng giúp tránh import vòng giữa plugin definition và component.

### 4.3. Tạo page extension

Page được tạo bằng PageBlueprint. Loader dùng dynamic import để component được tải khi page cần hiển thị:

```tsx
import {
  createFrontendPlugin,
  PageBlueprint,
} from '@backstage/frontend-plugin-api';
import { rootRouteRef } from './routes';

export const serviceHealthPage = PageBlueprint.make({
  params: {
    routeRef: rootRouteRef,
    path: '/service-health',
    title: 'Service health',
    loader: () =>
      import('./components/ServiceHealthPage').then(
        m => <m.ServiceHealthPage />,
      ),
  },
});

const serviceHealthPlugin = createFrontendPlugin({
  pluginId: 'service-health',
  title: 'Service health',
  extensions: [serviceHealthPage],
  routes: {
    root: rootRouteRef,
  },
});

export default serviceHealthPlugin;
```

Page extension cung cấp route, title và loader. Với cấu hình phù hợp, title/icon của plugin được dùng làm giá trị mặc định cho navigation. Page có thể là màn hình đơn giản hoặc một ứng dụng con với nhiều tab.

### 4.4. Cài page plugin vào app

Thêm package làm dependency của app:

```bash
yarn --cwd packages/app add @internal/plugin-service-health
```

Nếu app đã bật feature discovery với app.packages: all, plugin có thể tự được phát hiện. Nếu cần kiểm soát thứ tự hoặc feature discovery không áp dụng, import plugin vào features:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import serviceHealthPlugin from '@internal/plugin-service-health';

const app = createApp({
  features: [serviceHealthPlugin],
});

export default app.createRoot();
```

Không thêm backend plugin vào features. Danh sách features của frontend app nhận frontend plugin, frontend module và các feature frontend tương thích.

## 5. Thêm entity card hoặc tab vào Software Catalog

### 5.1. Chọn card hay content

Dùng EntityCardBlueprint khi nội dung ngắn, có thể xem ngay trong trang overview, ví dụ trạng thái build gần nhất hoặc số lượng cảnh báo. Dùng EntityContentBlueprint khi cần một tab riêng với nhiều thông tin, ví dụ deployment history, quality report hoặc runtime operations.

| Nhu cầu | Blueprint phù hợp |
| --- | --- |
| Một vài KPI hoặc trạng thái tóm tắt | EntityCardBlueprint |
| Bảng deployment hoặc log chi tiết | EntityContentBlueprint |
| Nội dung riêng cho một entity kind | Blueprint kết hợp predicate/filter phù hợp |
| Thông tin cần xem từ nhiều tab | Entity content và group config |

### 5.2. Tạo entity content extension

Ví dụ một plugin thêm tab Health vào entity page:

```tsx
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';
import { EntityContentBlueprint } from '@backstage/plugin-catalog-react/alpha';

const healthContent = EntityContentBlueprint.make({
  name: 'health',
  params: {
    path: '/health',
    title: 'Health',
    group: 'overview',
    filter: 'kind:component',
    loader: () =>
      import('./components/EntityHealth').then(
        m => <m.EntityHealth />,
      ),
  },
});

// Gộp với serviceHealthPage đã tạo ở phần trước trong cùng plugin package.
const serviceHealthPlugin = createFrontendPlugin({
  pluginId: 'service-health',
  extensions: [serviceHealthPage, healthContent],
});

export default serviceHealthPlugin;
```

Entity content là nội dung bên trong entity page; nó không phải một page độc lập và không tự tạo router adapter thứ hai. Component có thể đọc entity hiện tại qua hook Catalog, ví dụ useEntity từ @backstage/plugin-catalog-react.

Nếu cần nhóm tab, icon hoặc điều kiện hiển thị, hãy xem tham số của blueprint và cấu hình entity page theo đúng phiên bản. Không tự thêm router riêng vào entity content khi page cha đã quản lý routing.

### 5.3. Tạo entity card extension

Một entity card có thể dùng để hiển thị tóm tắt build:

```tsx
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';
import { EntityCardBlueprint } from '@backstage/plugin-catalog-react/alpha';

const buildStatusCard = EntityCardBlueprint.make({
  name: 'build-status',
  params: {
    filter: 'kind:component',
    type: 'peek',
    loader: () =>
      import('./components/BuildStatusCard').then(
        m => <m.BuildStatusCard />,
      ),
  },
});

export default createFrontendPlugin({
  pluginId: 'build-status',
  extensions: [buildStatusCard],
});
```

Tên tham số cụ thể cần đối chiếu API reference của phiên bản Catalog React đang dùng. Component card cần tự xử lý trạng thái loading, empty, error và permission; không giả định mọi entity đều có dữ liệu CI/CD.

### 5.4. Lấy dữ liệu entity

Component entity content có thể đọc entity hiện tại:

```tsx
import { useEntity } from '@backstage/plugin-catalog-react';

export function EntityHealth() {
  const { entity } = useEntity();

  const owner = entity.spec?.owner ?? 'unknown';
  const name = entity.metadata.name;

  return (
    <section>
      <h2>{name}</h2>
      <p>Owner: {owner}</p>
    </section>
  );
}
```

Metadata Catalog giúp component xác định service và liên kết với nguồn dữ liệu ngoài. Nên ưu tiên entity reference hoặc annotation có quy ước rõ thay vì suy ra URL hoặc ID từ tên hiển thị.

## 6. Dùng frontend module để mở rộng hoặc thay thế plugin

### 6.1. Tạo module gắn với plugin đích

Ví dụ tổ chức muốn bổ sung tab Operations cho Catalog bằng một package nội bộ:

```tsx
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { EntityContentBlueprint } from '@backstage/plugin-catalog-react/alpha';

const operationsContent = EntityContentBlueprint.make({
  name: 'operations',
  params: {
    path: '/operations',
    title: 'Operations',
    group: 'deployment',
    filter: 'kind:component',
    loader: () =>
      import('./components/OperationsContent').then(
        m => <m.OperationsContent />,
      ),
  },
});

const catalogOperationsModule = createFrontendModule({
  pluginId: 'catalog',
  extensions: [operationsContent],
});

export default catalogOperationsModule;
```

Module chỉ có tác dụng khi plugin Catalog đã được cài. Có thể cài package module vào app rồi thêm module vào features:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import catalogPlugin from '@backstage/plugin-catalog/alpha';
import catalogOperationsModule from '@internal/catalog-operations';

const app = createApp({
  features: [catalogPlugin, catalogOperationsModule],
});

export default app.createRoot();
```

Nếu Catalog đã được tự động phát hiện, không cần thêm plugin lần thứ hai. Hãy bảo đảm module được cài và được app khám phá/đăng ký như một frontend feature.

### 6.2. Override một extension hiện có

Khi cần thay đổi page hoặc component do plugin cung cấp, có thể dùng extension override hoặc plugin.withOverrides. Ví dụ về mặt ý tưởng:

```tsx
import searchPlugin from '@backstage/plugin-search';

const customizedSearchPlugin = searchPlugin.withOverrides({
  extensions: [
    searchPlugin.getExtension('page:search').override({
      params: {
        loader: () =>
          import('./CustomSearchPage').then(
            m => <m.CustomSearchPage />,
          ),
      },
    }),
  ],
});

export default customizedSearchPlugin;
```

Extension ID trong ví dụ phải được xác minh theo plugin version và app thực tế. Hãy dùng override khi muốn thay đổi một extension cụ thể. Nếu chỉ cần đổi title, path, icon hoặc một option được hỗ trợ, ưu tiên cấu hình extension qua app config trước khi thay thế toàn bộ implementation.

### 6.3. Quy tắc khi override

- Extension override tạo instance mới; không sửa trực tiếp extension gốc.
- Extension trùng ID có thể thay thế extension hiện tại.
- Nếu thay output declaration, phải đáp ứng contract mà extension cha yêu cầu.
- Nếu override factory, có thể gọi factory gốc để giữ lại hành vi hiện có.
- Không override cả page lớn chỉ để thay một result renderer hoặc một tab nhỏ.
- Kiểm tra plugin đích đã được cài trong app.
- Test thứ tự ưu tiên khi nhiều module hoặc override cùng tác động một extension.

Frontend module có thể áp dụng điều kiện chung qua if, ví dụ chỉ bật một nhóm extension khi feature flag hoặc điều kiện phù hợp. Điều kiện ở plugin/module được kết hợp với điều kiện của extension theo quy tắc framework.

## 7. Kết nối plugin qua route reference

### 7.1. Vì sao không hard-code URL?

Plugin độc lập không nên giả định page của plugin khác luôn nằm ở một URL cụ thể. App integrator có thể đổi path, ẩn page hoặc thay implementation. Route reference tạo lớp gián tiếp để plugin tạo liên kết mà không biết URL cuối cùng.

New Frontend System có ba loại route reference:

- **Route reference**: định danh route mà plugin cung cấp.
- **Sub-route reference**: route con tương đối với route cha.
- **External route reference**: route mà plugin muốn liên kết tới ở plugin khác.

### 7.2. Khai báo route do plugin cung cấp

Plugin khai báo route reference và export trong thuộc tính routes:

```ts
import {
  createRouteRef,
  createFrontendPlugin,
  PageBlueprint,
} from '@backstage/frontend-plugin-api';

const rootRouteRef = createRouteRef();

const page = PageBlueprint.make({
  params: {
    routeRef: rootRouteRef,
    path: '/service-health',
    title: 'Service health',
    loader: () =>
      import('./components/ServiceHealthPage').then(
        m => <m.ServiceHealthPage />,
      ),
  },
});

export default createFrontendPlugin({
  pluginId: 'service-health',
  extensions: [page],
  routes: {
    root: rootRouteRef,
  },
});
```

Plugin khác có thể liên kết tới route này thông qua external route reference đã được app binding.

Trong plugin definition, routes là các route đích mà plugin cung cấp cho nơi khác liên kết tới; externalRoutes là các route đi ra mà plugin muốn liên kết tới ở plugin khác. Ví dụ Catalog có thể công bố route index và khai báo external route để mở trang tạo Component của Scaffolder:

```tsx
import {
  createExternalRouteRef,
  createFrontendPlugin,
} from '@backstage/frontend-plugin-api';

const createComponentExternalRouteRef = createExternalRouteRef();

const catalogPlugin = createFrontendPlugin({
  pluginId: 'catalog',
  extensions: [catalogPage],
  routes: {
    index: catalogIndexRouteRef,
  },
  externalRoutes: {
    createComponent: createComponentExternalRouteRef,
  },
});
```

Plugin chỉ công bố reference; app integrator quyết định reference đó được bind tới route thực tế nào. Cách này giúp Catalog không phải import trực tiếp Scaffolder.

### 7.3. Bind external route ở app

Ví dụ Catalog có liên kết đến trang Scaffolder tạo Component. App có thể bind route trong cấu hình:

```yaml
app:
  routes:
    bindings:
      catalog.createComponent: scaffolder.createComponent
      scaffolder.componentDetails: catalog.details
```

Tên route reference phải khớp với route mà plugin thực tế export. Một external route có thể được bind trong code qua tùy chọn bind routes của app hoặc qua cấu hình. Nếu binding không tồn tại và không có default target, link có thể không được tạo hoặc không hoạt động.

### 7.4. Dùng route reference trong component

Plugin dùng hook route reference để lấy path:

```tsx
import { useRouteRef } from '@backstage/frontend-plugin-api';
import { rootRouteRef } from '../routes';

export function OpenServiceHealthLink() {
  const getServiceHealthPath = useRouteRef(rootRouteRef);

  if (!getServiceHealthPath) {
    return null;
  }

  return <a href={getServiceHealthPath()}>Open service health</a>;
}
```

Không tạo link nếu external route không được bind hoặc route đích không tồn tại. Trong trường hợp đó, UI nên ẩn action hoặc hiển thị trạng thái phù hợp thay vì render link hỏng.

### 7.5. Router bên trong page

Trong New Frontend System hiện hành, app quản lý browser history và mỗi page có thể chọn router adapter phù hợp. Các page hiện có giữ khả năng tương thích với React Router v6 match; khi chuyển page sang React Router v7 hoặc TanStack Router, hãy đặt adapter trong component được lazy-load của page. Entity content đã nằm bên trong adapter của entity page, vì vậy không thêm adapter thứ hai vào tab/card.

## 8. Dùng API, configuration và feature flag trong frontend plugin

### 8.1. Dùng Utility API thay vì ghép logic vào component

Frontend plugin thường cần identity, catalog, discovery, fetch hoặc API riêng. Backstage Utility API cung cấp contract chung và factory implementation được đăng ký trong app. Plugin có thể gọi API qua hook tương ứng thay vì tự tạo singleton hoặc truyền credential từ component.

Trong New Frontend System, API factory có thể được cung cấp bằng ApiBlueprint. Component lấy API bằng useApi và API reference do plugin định nghĩa/export. Ví dụ khái quát:

File api.ts của plugin cần khai báo API interface, API reference và implementation; plugin đăng ký implementation bằng ApiBlueprint. Đoạn dưới chỉ minh họa cách page tiêu thụ API.

```tsx
import { useApi } from '@backstage/frontend-plugin-api';
import { serviceHealthApiRef } from '../api';

export function ServiceHealthPage() {
  const healthApi = useApi(serviceHealthApiRef);

  // Dùng API để tải trạng thái service và render loading/error/data.
  return <div>Service health view</div>;
}
```

API implementation cần xử lý timeout, lỗi mạng và dữ liệu không hợp lệ. Nếu API gọi hệ thống ngoài có credential riêng, nên đi qua backend API có authorization thay vì nhúng secret vào frontend.

### 8.2. Configuration của extension

Extension có thể khai báo config schema để app integrator thay đổi hành vi. Ví dụ page cho phép tùy chỉnh title hoặc chế độ hiển thị. Cấu hình được đặt dưới app.extensions và extension ID tương ứng.

Ví dụ cấu hình khái quát:

```yaml
app:
  extensions:
    - page:service-health:
        config:
          path: /platform/service-health
```

Cấu trúc chính xác của config phụ thuộc extension blueprint và plugin. Không phải mọi tham số của React component đều tự động có thể cấu hình từ YAML; plugin author phải khai báo schema và cách sử dụng.

### 8.3. Feature flag và điều kiện hiển thị

Plugin có thể khai báo feature flag ở plugin definition và sử dụng Utility API tương ứng. New Frontend System cũng hỗ trợ điều kiện if ở plugin, module hoặc extension để kiểm soát việc cài đặt/khởi tạo feature.

Dùng điều kiện để:

- Ẩn một tính năng chưa rollout.
- Bật page cho nhóm người dùng hoặc môi trường thử nghiệm.
- Chỉ hiển thị extension khi plugin có dữ liệu phù hợp.
- Thay đổi cấu hình theo môi trường.

Ẩn UI không thay thế authorization. Backend vẫn phải xác thực và kiểm tra quyền cho mọi thao tác hoặc dữ liệu nhạy cảm. Người dùng có thể gọi API trực tiếp dù button không xuất hiện.

## 9. Tích hợp plugin trong Legacy Frontend System

### 9.1. Tạo plugin và routable extension

Trong hệ thống legacy, plugin được tạo bằng createPlugin từ @backstage/core-plugin-api. Page được đóng gói thành routable extension bằng createRoutableExtension:

```tsx
import {
  createPlugin,
  createRoutableExtension,
  createRouteRef,
} from '@backstage/core-plugin-api';

const rootRouteRef = createRouteRef({
  id: 'service-health',
});

export const serviceHealthPlugin = createPlugin({
  id: 'service-health',
  routes: {
    root: rootRouteRef,
  },
});

export const ServiceHealthPage = serviceHealthPlugin.provide(
  createRoutableExtension({
    name: 'ServiceHealthPage',
    component: () =>
      import('./components/ServiceHealthPage').then(
        m => m.ServiceHealthPage,
      ),
    mountPoint: rootRouteRef,
  }),
);
```

Routable extension thường được lazy-load và gắn với một route reference. Route reference cũng có thể được dùng để tạo liên kết từ component hoặc plugin khác.

### 9.2. Mount route trong app

Trong packages/app/src/App.tsx, import page và đặt trong FlatRoutes:

```tsx
import { FlatRoutes, Route } from '@backstage/core-app-api';
import { ServiceHealthPage } from '@internal/plugin-service-health';

const routes = (
  <FlatRoutes>
    <Route
      path="/service-health"
      element={<ServiceHealthPage />}
    />
  </FlatRoutes>
);
```

Route path là nơi app mount page. Nếu route reference của plugin được export trong plugin routes, app và plugin khác có thể sử dụng route reference để liên kết thay vì tự tạo URL string.

### 9.3. Thêm navigation vào Sidebar

Trong app legacy, thêm mục điều hướng trong Root component:

```tsx
import { SidebarItem } from '@backstage/core-components';
import HealthAndSafetyIcon from '@material-ui/icons/HealthAndSafety';

// Bên trong Sidebar
<SidebarItem
  icon={HealthAndSafetyIcon}
  to="service-health"
  text="Service health"
/>
```

to phải trỏ đến route đã mount. Một SidebarItem không tự tạo route. Nếu route không tồn tại, người dùng sẽ đi tới trang lỗi khi nhấn mục navigation.

### 9.4. Thêm content vào EntityPage

Plugin có thể xuất component để nhúng vào entity page legacy. App thường chỉnh packages/app/src/components/catalog/EntityPage.tsx:

```tsx
import { EntityLayout } from '@backstage/plugin-catalog';
import { EntityHealthContent } from '@internal/plugin-service-health';

const entityPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <EntityOverviewContent />
    </EntityLayout.Route>
    <EntityLayout.Route path="/health" title="Health">
      <EntityHealthContent />
    </EntityLayout.Route>
  </EntityLayout>
);
```

Trong app thực tế, entityPage thường được đặt trong EntitySwitch để chọn nội dung theo kind hoặc type của entity. Ví dụ, tab Health chỉ nên hiển thị cho Component có annotation hoặc metadata phù hợp. Có thể dùng EntitySwitch.Case hoặc predicate riêng để tránh hiển thị nội dung sai loại entity.

### 9.5. Legacy frontend API

Plugin legacy thường khai báo API bằng createApiRef và app cung cấp implementation qua API factory, ví dụ createApiFactory. Component dùng hook useApi từ package API legacy.

Khi plugin cần Catalog entity, có thể dùng hook như useEntity từ @backstage/plugin-catalog-react. Hãy kiểm tra API ref và package đúng phiên bản; không copy Utility API factory của Legacy Frontend System sang New Frontend System nếu chưa chuyển đổi contract.

## 10. Chọn cách triển khai theo hệ thống đang dùng

| Nhu cầu | New Frontend System | Legacy Frontend System |
| --- | --- | --- |
| Tạo plugin | createFrontendPlugin | createPlugin |
| Đóng gói page | PageBlueprint | createRoutableExtension |
| Thêm page vào app | Feature discovery hoặc features | FlatRoutes và Route |
| Thêm entity tab | EntityContentBlueprint | EntityLayout.Route |
| Thêm entity card | EntityCardBlueprint | React component nhúng trong EntityPage |
| Thêm module tùy biến | createFrontendModule | Không có API tương đương |
| Override plugin | plugin.withOverrides hoặc frontend module | Thay props, route hoặc component trong app |
| Navigation | Page/navigation extension | SidebarItem trong Root |
| Liên kết plugin | Route reference và external route binding | RouteRef và bindRoutes |
| API frontend | Utility API và ApiBlueprint | API ref và API factory |
| Tùy biến cấu hình | app.extensions và extension config schema | App config, props và code app |

Không chuyển một hướng dẫn từ hệ thống này sang hệ thống kia bằng cách đổi tên import. Cần chuyển cả mô hình composition, route, API và entity content.

## 11. Chuyển dần từ Legacy sang New Frontend System

### 11.1. Migration theo hai pha

Tài liệu Backstage đề xuất chuyển app theo hai pha:

1. **Hybrid configuration**: thực hiện thay đổi tối thiểu để app chạy được với New Frontend System cùng các compatibility helper và phần legacy còn lại.
2. **Complete transition**: chuyển dần plugin, route, entity content và API; sau khi phần thay thế hoạt động ổn định thì xóa code legacy tương ứng.

Hybrid giúp giảm phạm vi thay đổi trong một lần triển khai, nhưng không nên duy trì quá lâu. Compatibility helper và legacy support có thể bị loại bỏ trong các phiên bản tương lai.

### 11.2. Kiểm tra plugin có hỗ trợ New Frontend System không

Trước khi chuyển plugin:

- Kiểm tra plugin có default export New Frontend System hoặc subpath /alpha không.
- Kiểm tra package có createFrontendPlugin, extension blueprint và route refs không.
- Xác định page, entity content, API và external routes đang được app sử dụng.
- Đọc migration guide và release notes của plugin.
- Với plugin bên thứ ba chưa hỗ trợ, kiểm tra conversion utilities trong @backstage/core-compat-api.

Feature discovery chỉ cài feature tương thích mà app có thể phát hiện từ package exports. Một plugin chỉ có export legacy có thể cần compatibility wrapper hoặc giữ cách tích hợp cũ trong giai đoạn chuyển tiếp.

### 11.3. Xóa legacy route sau khi thay thế

Sau khi page mới được cài và xác minh:

1. Mở app bằng route mới và kiểm tra hành vi.
2. Xác minh external route bindings vẫn trỏ đúng đích.
3. Kiểm tra plugin khác không còn dùng route ref cũ.
4. Xóa route legacy và import component cũ.
5. Với Catalog entity page, thay từng tab/card bằng extension tương ứng.
6. Xóa compatibility helper khi không còn feature nào cần nó.
7. Chạy smoke test toàn app sau mỗi nhóm thay đổi.

Không xóa route legacy chỉ vì plugin mới đã được cài. Nếu legacy route có độ ưu tiên cao hơn hoặc còn được sử dụng ở một nơi khác, app có thể hiển thị page cũ hoặc mất liên kết.

## 12. Kiểm thử frontend plugin và extension

### 12.1. Kiểm thử component độc lập

Dùng renderInTestApp từ @backstage/frontend-test-utils để render component trong môi trường Backstage test app. Component nên được test độc lập với extension nếu có thể tái sử dụng ở nhiều nơi.

Kiểm tra:

- Nội dung hiển thị với dữ liệu hợp lệ.
- Loading, empty và error state.
- Dữ liệu entity thiếu field tùy chọn.
- API timeout hoặc trả lỗi.
- Người dùng có/không có quyền.
- Responsive layout và keyboard navigation.

### 12.2. Kiểm thử extension

createExtensionTester cho phép khởi tạo extension trong harness và render output. Có thể thêm extension khác để kiểm tra inputs/outputs, truyền config và mock API.

Ví dụ:

```tsx
import { screen } from '@testing-library/react';
import {
  createExtensionTester,
  renderInTestApp,
} from '@backstage/frontend-test-utils';
import { serviceHealthPage } from './plugin';

describe('Service health page extension', () => {
  it('renders the page', async () => {
    const tester = createExtensionTester(serviceHealthPage);

    await renderInTestApp(tester.reactElement());

    expect(
      await screen.findByText('Service health'),
    ).toBeInTheDocument();
  });
});
```

Đây là ví dụ minh họa; trong package thực tế có thể giữ extension export ở phạm vi nội bộ để test, trong khi package entry point chỉ export plugin instance theo convention.

### 12.3. Kiểm thử integration trong app

Smoke test cần xác nhận:

- Feature discovery hoặc manual feature registration nhận plugin.
- Page xuất hiện đúng path và navigation.
- External route binding tạo đúng link.
- Entity card/content chỉ hiển thị cho entity phù hợp.
- Utility API có implementation và response đúng.
- Feature flag/config được áp dụng.
- Không có lỗi runtime hoặc lỗi extension ID trùng.
- Build production thành công.

### 12.4. Kiểm thử migration

Khi app chạy hybrid, kiểm tra cả hai đường đi:

- Người dùng đang ở legacy page có thể tiếp tục thao tác trong giai đoạn chuyển tiếp.
- Người dùng thử New Frontend System nhìn thấy extension mới.
- Các route binding không bị trỏ tới route đã xóa.
- Entity content không bị hiển thị hai lần.
- Sau khi bỏ legacy route, page mới vẫn có navigation và quyền truy cập đúng.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Plugin đã cài nhưng không xuất hiện | Feature discovery tắt, package bị exclude hoặc thiếu export tương thích | Kiểm tra app.packages, package exports và features |
| Plugin ID bị trùng | Hai plugin instance có cùng pluginId | Đổi ID hoặc loại bỏ plugin trùng |
| Frontend module không có tác dụng | Plugin đích chưa cài hoặc module chưa được đăng ký | Kiểm tra pluginId, dependency và feature list |
| Extension không render | Extension không được gắn vào input hoặc output không tương thích | Kiểm tra attachment point, inputs và outputs |
| Page không có navigation item | Thiếu title/icon hoặc page extension không được phát hiện | Kiểm tra PageBlueprint params và feature registration |
| Route reference trả undefined | External route chưa bind hoặc route đích không được cài | Kiểm tra app.routes.bindings và plugin routes |
| Entity tab không xuất hiện | Thiếu entity extension, filter không khớp hoặc Catalog page chưa hỗ trợ | Kiểm tra blueprint, entity kind và plugin version |
| Entity content lỗi routing | Thêm router adapter không cần thiết trong entity content | Dùng adapter của entity page; không tạo router lồng sai scope |
| Override không thay thế page | Extension ID khác hoặc module target sai plugin ID | Kiểm tra extension ID, namespace và pluginId |
| Legacy page vẫn xuất hiện | Legacy route còn được đăng ký và có ưu tiên | Xác minh NFS page rồi xóa route legacy |
| Lỗi import /alpha | Plugin version không export alpha hoặc package cài sai | Kiểm tra exports và release tương ứng |
| UI hoạt động nhưng API lỗi | Backend/API implementation chưa sẵn sàng hoặc auth sai | Kiểm tra API ref, backend, proxy và permission |
| Feature flag không có hiệu lực | Flag chưa được khai báo hoặc predicate sai | Kiểm tra plugin featureFlags và extension if |
| App lỗi sau migration | Compatibility helper hoặc legacy route còn xung đột | Kiểm tra từng phase và migration guide |

## 14. Bài thực hành: thêm trang Service Health và tab Catalog

### Bối cảnh

Nhóm Platform Engineering muốn cung cấp trang Service Health để lập trình viên xem tổng quan tình trạng service. Mỗi Component trong Catalog cũng cần có tab Health để hiển thị trạng thái riêng. App hiện có một môi trường New Frontend System và một app legacy dùng để so sánh quá trình chuyển đổi.

### Các bước thực hiện

1. Xác định app đang dùng Legacy hay New Frontend System bằng entry point và cấu trúc route.
2. Tạo package frontend plugin service-health.
3. Tạo route reference và page extension bằng PageBlueprint.
4. Khai báo plugin bằng createFrontendPlugin và export default.
5. Cài plugin vào app; kiểm tra feature discovery hoặc thêm vào features.
6. Tạo EntityContentBlueprint cho tab Health.
7. Đọc entity hiện tại bằng useEntity; xác định service key qua metadata/annotation đã quy ước.
8. Tạo API frontend để lấy health status qua backend API.
9. Thêm frontend module nếu tab Health cần được đóng gói riêng để mở rộng Catalog.
10. Bind external route nếu một plugin khác cần liên kết tới Service Health.
11. Cấu hình title, path, icon và group cho extension.
12. Viết test component và extension bằng renderInTestApp/createExtensionTester.
13. Kiểm tra loading, empty, error và permission state.
14. Trên app legacy, tích hợp page bằng createRoutableExtension, FlatRoutes và SidebarItem.
15. Thêm tab vào EntityPage.tsx bằng EntityLayout.Route.
16. So sánh cách tổ chức code, route và extension giữa hai hệ thống.
17. Nếu đang migration, giữ app hybrid trong thời gian kiểm thử và chỉ xóa legacy route sau khi page mới đã được xác minh.

### Tiêu chí hoàn thành

- Xác định đúng frontend system của từng app.
- Page Service Health được cài và hiển thị đúng route.
- Entity tab Health chỉ hiển thị cho entity phù hợp.
- Component lấy entity metadata qua Catalog API/hook đúng cách.
- External route binding hoạt động.
- Frontend module chỉ có tác dụng khi plugin đích được cài.
- API có loading/error handling và không chứa secret trong frontend.
- Test component, extension và app integration đạt.
- Legacy app có route/sidebar/entity content đúng.
- Có ghi chú migration để loại bỏ legacy code khi chuyển đổi hoàn tất.

### Câu hỏi tự kiểm tra

1. Dấu hiệu nào giúp nhận biết Legacy Frontend System và New Frontend System?
2. Frontend plugin khác frontend module như thế nào?
3. Extension gồm những thành phần nào và được ghép vào app ra sao?
4. Vì sao nên dùng extension blueprint thay vì createExtension trong đa số trường hợp?
5. PageBlueprint và EntityContentBlueprint phục vụ hai mục đích gì?
6. Frontend module có tác dụng gì nếu plugin đích chưa được cài?
7. Khi nào nên dùng extension override và khi nào chỉ cần app config?
8. Route reference giúp plugin giảm phụ thuộc vào URL cụ thể như thế nào?
9. External route cần được bind ở đâu?
10. Vì sao entity content không nên tự tạo router adapter thứ hai?
11. Khi nào nên giữ compatibility wrapper cho plugin legacy?
12. Vì sao phải xác minh page mới trước khi xóa route legacy?
13. createExtensionTester hỗ trợ kiểm thử những phần nào?
14. Vì sao ẩn một nút trên frontend không thay thế authorization ở backend?

## 15. Nguyên tắc sử dụng frontend plugin, module và extension

- Xác định frontend system trước khi làm theo tutorial.
- Cài frontend plugin như dependency của app và kiểm tra package export phù hợp.
- Dùng createFrontendPlugin cho plugin mới trong New Frontend System.
- Dùng createFrontendModule để bổ sung hoặc override extension của plugin đích.
- Dùng PageBlueprint, EntityCardBlueprint, EntityContentBlueprint và các blueprint phù hợp thay cho API thấp cấp khi có thể.
- Giữ extension ID duy nhất và attachment point tương thích với input/output.
- Dùng route reference và external route binding thay cho hard-code URL giữa plugin.
- Dùng Utility API để chia sẻ API contract và tránh nhúng credential trong frontend.
- Với Legacy Frontend System, ghép page, sidebar và entity content theo đúng route/component tree hiện có.
- Không trộn API legacy và New Frontend System mà chưa có compatibility layer.
- Test component, extension, route, API và trạng thái quyền.
- Chuyển app theo từng pha; chỉ xóa legacy code sau khi extension mới đã hoạt động và được xác minh.

## Tài liệu tham khảo

- [Backstage — Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/): plugin instance, plugin ID, extensions, routes và external routes.
- [Backstage — Installing Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/): cài plugin và feature discovery.
- [Backstage — Building Frontend Plugins](https://backstage.io/docs/frontend-system/building-plugins/): createFrontendPlugin, PageBlueprint, API và entity content.
- [Backstage — Frontend Extensions](https://backstage.io/docs/frontend-system/architecture/extensions/): extension ID, inputs, outputs và attachment points.
- [Backstage — Extension Blueprints](https://backstage.io/docs/frontend-system/architecture/extension-blueprints/): cách tạo extension bằng blueprint.
- [Backstage — Common Extension Blueprints](https://backstage.io/docs/frontend-system/building-plugins/common-extension-blueprints/): Page, EntityCard, EntityContent, Search result, navigation và API blueprints.
- [Backstage — Frontend Modules API](https://backstage.io/api/stable/functions/_backstage_frontend-plugin-api.index.createFrontendModule.html): tạo module và target plugin.
- [Backstage — Extension Overrides](https://backstage.io/docs/frontend-system/architecture/extension-overrides/): override extension và plugin.withOverrides.
- [Backstage — Frontend Routes](https://backstage.io/docs/frontend-system/architecture/routes/): route reference, sub route và external route binding.
- [Backstage — Testing Frontend Plugins](https://backstage.io/docs/frontend-system/building-plugins/testing/): renderInTestApp, createExtensionTester và API mocks.
- [Backstage — Migrating Apps](https://backstage.io/docs/frontend-system/building-apps/migrating/): chuyển app theo hybrid mode và hoàn tất migration.
- [Backstage — Legacy Plugin Development](https://backstage.io/docs/plugins/plugin-development/): createPlugin, createRoutableExtension và RouteRef của Legacy Frontend System.
