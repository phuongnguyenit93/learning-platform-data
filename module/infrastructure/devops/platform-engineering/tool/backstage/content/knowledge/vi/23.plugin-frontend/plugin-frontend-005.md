# Định nghĩa route và liên kết route giữa các plugin

> **Chương: Plugin frontend.** Trong **DEVOPS_BACKSTAGE**, trang entity của Software Catalog có thể liên kết tới các page do plugin khác cung cấp. Nếu mỗi plugin tự ghép URL bằng chuỗi path, thay đổi route hoặc cách tổ chức portal có thể làm hỏng liên kết ở nhiều nơi. Backstage dùng route reference để tách nơi tạo liên kết khỏi path cụ thể: plugin công bố đích điều hướng, còn app quyết định tham chiếu đó được gắn với route nào. Bài này hướng dẫn định nghĩa route, khai báo tham số, tạo subroute, liên kết Catalog với Scaffolder và kiểm tra điều hướng trong cả old frontend system lẫn new frontend system.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt URL/path, route, route reference và route binding.
2. Xác định plugin nào sở hữu route và app nào chịu trách nhiệm mount route.
3. Tạo regular RouteRef, SubRouteRef và ExternalRouteRef.
4. Khai báo route có path parameters và tạo link có tham số.
5. Dùng useRouteRef để tạo URL và useRouteRefParams để đọc tham số.
6. Công bố route của plugin qua routes và khai báo điểm đến ngoài qua externalRoutes.
7. Liên kết route giữa hai plugin bằng bindRoutes hoặc cấu hình app.
8. Thiết kế default target và optional external route.
9. Định nghĩa route cho old frontend system bằng createRoutableExtension.
10. Định nghĩa page route trong new frontend system bằng PageBlueprint.
11. Phân biệt app routing với nested router bên trong một page.
12. Kiểm thử điều hướng, xử lý route không khả dụng và chẩn đoán lỗi.

## 2. Mô hình routing của Backstage

Backstage là một ứng dụng được lắp ghép từ nhiều plugin. Một plugin không nên phải biết plugin khác được mount ở URL nào. Routing system tạo lớp trung gian giữa nơi phát sinh liên kết và nơi cung cấp trang đích.

### 2.1 Bốn khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Path | Đường dẫn cụ thể trong browser | /catalog/default/component/payments-service |
| Route | Quy tắc nhận path và render page/extension | /catalog/:kind/:namespace/:name |
| Route reference | Tham chiếu có tên tới một route, chưa phải URL cụ thể | entityDetailsRouteRef |
| Route binding | Quy tắc nối external route của plugin gọi tới route của plugin đích | catalog.createComponent → scaffolder.createComponent |

RouteRef là giá trị opaque đại diện cho một đích điều hướng. Nó không chứa URL mà component cần tự ghép. Khi app khởi động, Backstage resolve tham chiếu đó thành path theo cấu hình route của app.

### 2.2 Plugin và app chia sẻ trách nhiệm

- Plugin cung cấp page thì tạo route reference cho page đó.
- Plugin cần đi tới một page thuộc plugin khác thì tạo external route reference.
- Plugin instance công bố route đi ra và route được cung cấp.
- App kết nối external route với route đích.
- Component gọi useRouteRef để tạo đường dẫn tại runtime.

```mermaid
flowchart LR
  A["Plugin Catalog"] -->|"externalRoutes.createComponent"| X["ExternalRouteRef"]
  X --> B["App route binding"]
  B -->|"bind tới"| C["Plugin Scaffolder"]
  C -->|"routes.createComponent"| D["RouteRef đích"]
  D --> E["Path cụ thể trong app"]
  F["Catalog component"] -->|"useRouteRef"| X
  E --> G["Scaffolder page"]
```

Nhờ lớp tham chiếu này, app có thể đổi URL hoặc thay page đích mà không cần sửa mọi plugin đang tạo link.

## 3. Ba loại route reference

Backstage cung cấp ba loại route reference chính. Chọn đúng loại theo mối quan hệ giữa các page.

| Loại | Dùng khi | Có path riêng? | Có cần app binding? |
|---|---|---|---|
| RouteRef | Route do plugin hiện tại cung cấp, hoặc page nội bộ cùng plugin | Path được gắn khi page được mount | Không cần external binding |
| SubRouteRef | Một route con nằm dưới route cha | Khai báo path tương đối với parent | Không cần external binding |
| ExternalRouteRef | Plugin muốn liên kết tới page thuộc plugin khác | Chưa biết path đích | Có, trừ khi có default target hợp lệ |

### 3.1 Regular RouteRef

Plugin tạo RouteRef để đại diện cho một page hoặc route mà nó cung cấp. Route reference thường được khai báo trong file riêng như src/routes.ts, tránh import vòng giữa component và plugin definition.

### 3.2 SubRouteRef

Subroute đại diện cho một phần đường dẫn nằm dưới regular route hoặc một subroute khác. Nó phù hợp với trang có các màn hình con như overview, revisions và attachments.

### 3.3 ExternalRouteRef

External route biểu diễn một điểm đến mà plugin không sở hữu. Plugin không tự quyết định URL hay phụ thuộc trực tiếp vào package của plugin đích. App tích hợp quyết định route thực tế thông qua binding.

## 4. Định nghĩa route trong new frontend system

New frontend system dùng API routing từ @backstage/frontend-plugin-api. Ví dụ dưới đây tạo trang danh sách và trang chi tiết entity cho một plugin Catalog nội bộ.

### 4.1 Khai báo route reference

Tạo src/routes.ts:

```ts
import { createRouteRef } from '@backstage/frontend-plugin-api';

export const indexRouteRef = createRouteRef();

export const entityDetailsRouteRef = createRouteRef({
  params: ['kind', 'namespace', 'name'],
});
```

Route chi tiết cần ba path parameter. Tên parameter trong params phải khớp với path mà page extension khai báo.

### 4.2 Gắn RouteRef vào page extension

Tạo page extension bằng PageBlueprint:

```tsx
import {
  createFrontendPlugin,
  PageBlueprint,
} from '@backstage/frontend-plugin-api';

import {
  indexRouteRef,
  entityDetailsRouteRef,
} from './routes';

const catalogIndexPage = PageBlueprint.make({
  params: {
    path: '/entities',
    routeRef: indexRouteRef,
    loader: () =>
      import('./components/IndexPage').then(m => <m.IndexPage />),
  },
});

const entityDetailsPage = PageBlueprint.make({
  params: {
    path: '/entities/:kind/:namespace/:name',
    routeRef: entityDetailsRouteRef,
    loader: () =>
      import('./components/EntityDetailsPage').then(
        m => <m.EntityDetailsPage />,
      ),
  },
});

export const catalogPlugin = createFrontendPlugin({
  pluginId: 'internal-catalog',
  routes: {
    index: indexRouteRef,
    entityDetails: entityDetailsRouteRef,
  },
  extensions: [catalogIndexPage, entityDetailsPage],
});
```

routeRef gắn page extension với tham chiếu. routes công bố các route mà plugin cung cấp để component khác hoặc app có thể sử dụng. Path trong PageBlueprint là path mặc định của page trong app.

Đặt route refs ở routes.ts giúp các component dùng lại chúng mà không cần import plugin instance, đồng thời giảm nguy cơ circular dependency.

### 4.3 Tạo link tới route cùng plugin

Trong component danh sách entity:

```tsx
import { useRouteRef } from '@backstage/frontend-plugin-api';
import { entityDetailsRouteRef } from '../routes';

export function IndexPage() {
  const getEntityDetailsPath = useRouteRef(entityDetailsRouteRef);

  const path = getEntityDetailsPath?.({
    kind: 'component',
    namespace: 'default',
    name: 'payments-service',
  });

  return path ? (
    <a href={path}>Mở Payments Service</a>
  ) : null;
}
```

useRouteRef trả về hàm tạo URL. Hàm đó nhận object chứa các parameter mà route yêu cầu. Với route không khả dụng, giá trị trả về có thể là undefined; kiểm tra trước khi render link.

### 4.4 Đọc path parameters trong page đích

Trong component của trang chi tiết:

```tsx
import { useRouteRefParams } from '@backstage/frontend-plugin-api';
import { entityDetailsRouteRef } from '../routes';

export function EntityDetailsPage() {
  const { kind, namespace, name } = useRouteRefParams(
    entityDetailsRouteRef,
  );

  return (
    <main>
      <h1>{name}</h1>
      <p>Kind: {kind}</p>
      <p>Namespace: {namespace}</p>
    </main>
  );
}
```

Dùng useRouteRefParams khi page cần lấy các parameter thuộc route reference. Không tự parse window.location.pathname vì cách đó làm component phụ thuộc vào URL cụ thể và dễ hỏng khi app thay đổi route.

## 5. Liên kết giữa hai plugin bằng ExternalRouteRef

Giả sử Catalog muốn hiển thị nút “Tạo Component” dẫn sang trang tạo mới của Scaffolder. Catalog không nên import route path hoặc component từ Scaffolder. Catalog chỉ công bố một external route mô tả ý định điều hướng.

### 5.1 Khai báo external route trong plugin gọi

Trong package Catalog, tạo src/routes.ts:

```ts
import { createExternalRouteRef } from '@backstage/frontend-plugin-api';

export const createComponentExternalRouteRef =
  createExternalRouteRef();
```

Trong plugin definition:

```tsx
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';
import { createComponentExternalRouteRef } from './routes';

export const catalogPlugin = createFrontendPlugin({
  pluginId: 'catalog',
  externalRoutes: {
    createComponent: createComponentExternalRouteRef,
  },
  extensions: [
    // Các page extension của Catalog
  ],
});
```

Tên createComponent là key mà app dùng để binding. createComponentExternalRouteRef là tham chiếu mà component trong Catalog sử dụng.

### 5.2 Sử dụng external route trong component

```tsx
import { useRouteRef } from '@backstage/frontend-plugin-api';
import { createComponentExternalRouteRef } from '../routes';

export function CatalogHeader() {
  const getCreateComponentPath = useRouteRef(
    createComponentExternalRouteRef,
  );

  return getCreateComponentPath ? (
    <a href={getCreateComponentPath()}>Tạo Component</a>
  ) : null;
}
```

Component chỉ biết ý nghĩa của liên kết là “create component”. Nó không cần biết Scaffolder đang dùng path nào.

### 5.3 Plugin đích công bố route của mình

Scaffolder công bố route tạo Component trong plugin instance. Ví dụ cách truy cập route đích:

```ts
export const scaffolderPlugin = createFrontendPlugin({
  pluginId: 'scaffolder',
  routes: {
    createComponent: createComponentRouteRef,
  },
  extensions: [
    // Page extension tạo Component
  ],
});
```

Tên route trong ví dụ là minh họa. Khi tích hợp plugin thực tế, dùng đúng route key mà package Scaffolder phiên bản đang cài công bố.

### 5.4 App binding hai plugin

Trong app dùng new frontend system, cấu hình binding trong createApp:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import { catalogPlugin } from './plugins/catalog';
import scaffolder from '@backstage/plugin-scaffolder';

const app = createApp({
  bindRoutes({ bind }) {
    bind(catalogPlugin.externalRoutes, {
      createComponent: scaffolder.routes.createComponent,
    });
  },
});

export default app.createRoot();
```

Binding nối key createComponent của Catalog với route createComponent do Scaffolder cung cấp. Từ đó, useRouteRef(createComponentExternalRouteRef) tạo path thực tế tới trang Scaffolder.

Nếu plugin đích không được cài hoặc route không được bind, external route bắt buộc có thể khiến app không resolve được liên kết. Nếu điểm đến có thể không tồn tại trong một số deployment, thiết kế external route optional và ẩn link khi không có target.

## 6. Default target và optional external route

Không phải mọi app đều muốn cấu hình lại cùng một binding. Plugin có thể cung cấp default target hợp lý, còn app có thể override khi cần.

### 6.1 Default target

```ts
import { createExternalRouteRef } from '@backstage/frontend-plugin-api';

export const createComponentExternalRouteRef =
  createExternalRouteRef({
    defaultTarget: 'scaffolder.createComponent',
  });
```

defaultTarget dùng dạng pluginId.routeId. Framework dùng target mặc định khi plugin đích và route tương ứng có trong app. App vẫn có thể thay đổi binding.

Default target giúp tích hợp có cấu hình mặc định tốt, đặc biệt với plugin cộng đồng được dùng trong nhiều Backstage app.

### 6.2 Optional external route

Nếu liên kết là tùy chọn, khai báo:

```ts
export const documentationRouteRef = createExternalRouteRef({
  optional: true,
});
```

Khi app không bind route này, useRouteRef(documentationRouteRef) trả về undefined. Component có thể bỏ link hoặc hiển thị thông báo phù hợp.

Optional route phù hợp khi plugin hỗ trợ tích hợp với một plugin khác nhưng không bắt buộc mọi app phải cài plugin đích.

### 6.3 Tắt binding

Trong route binding configuration, app có thể gán external route thành false để vô hiệu hóa liên kết đó. Khi route bị tắt, các component dùng route ref phải xử lý trường hợp không có URL.

Không dùng optional route để che lỗi cấu hình bắt buộc. Nếu app cần Scaffolder để hoàn thành luồng tự phục vụ, binding thiếu phải được phát hiện trong kiểm thử cấu hình.

## 7. SubRouteRef và cấu trúc page nhiều cấp

Subroute giúp chia route của một page thành các đích nhỏ hơn mà vẫn giữ quan hệ với route cha.

### 7.1 Khai báo subroute

```ts
import {
  createRouteRef,
  createSubRouteRef,
} from '@backstage/frontend-plugin-api';

export const docsRootRouteRef = createRouteRef();

export const docsDetailsRouteRef = createSubRouteRef({
  parent: docsRootRouteRef,
  path: '/details',
});

export const docsRevisionRouteRef = createSubRouteRef({
  parent: docsDetailsRouteRef,
  path: '/:revision',
});
```

Subroute path là tương đối với parent trực tiếp. Trong ví dụ, revision route nằm dưới details route. Nếu subroute có path parameter, parameter phải xuất hiện trong path của subroute và được kế thừa theo chuỗi parent.

### 7.2 Dùng subroute để điều hướng

```tsx
import { useRouteRef } from '@backstage/frontend-plugin-api';
import { docsRevisionRouteRef } from '../routes';

export function RevisionLink() {
  const getRevisionPath = useRouteRef(docsRevisionRouteRef);
  const path = getRevisionPath?.({ revision: 'v2' });

  return path ? <a href={path}>Xem revision v2</a> : null;
}
```

Khi dùng subroute lồng nhau, tên parameter phải duy nhất trong toàn bộ parent chain. Tránh khai báo lại cùng một tên parameter ở hai cấp khác nhau.

### 7.3 Khi nào nên dùng subroute?

Dùng subroute khi:

- Các trang con thuộc cùng một khu vực chức năng.
- URL có cấu trúc cha/con rõ ràng.
- Nhiều component cần link tới một màn hình con.
- Muốn giữ tham số route cha trong các màn hình con.

Nếu chỉ cần một tab nội bộ không được điều hướng từ plugin khác, không nhất thiết phải tạo thêm route reference. Giữ cấu trúc đơn giản theo nhu cầu thực tế.

## 8. Route parameters, query string và hash

Path parameters, query parameters và hash có mục đích khác nhau.

| Loại | Ví dụ | Dùng cho |
|---|---|---|
| Path parameter | /entities/:kind/:namespace/:name | Định danh tài nguyên hoặc page con |
| Query parameter | ?status=failed&page=2 | Filter, phân trang, trạng thái hiển thị |
| Hash | #logs | Vị trí hoặc anchor trong page |

Route reference khai báo path parameters để tạo URL đúng cấu trúc. Query string thường được quản lý bằng app location/search params hoặc router của page. Không khai báo query key như path parameter.

Ví dụ đường dẫn:

```text
/catalog/component/default/payments-service?tab=overview#owners
```

- component, default, payments-service là các phần path.
- tab=overview là query parameter.
- owners là hash anchor.

Với new frontend system, dùng framework routing APIs như useAppLocation và useAppSearchParams khi cần đọc app location hoặc query state. Chỉ dùng router adapter nếu page cần nested route tree hoặc API riêng của routing library.

## 9. Định nghĩa route trong old frontend system

Old frontend system sử dụng routing APIs từ @backstage/core-plugin-api. Plugin định nghĩa RouteRef, tạo routable extension và app mount extension bằng React Router.

### 9.1 Khai báo RouteRef

Trong src/routes.ts:

```ts
import { createRouteRef } from '@backstage/core-plugin-api';

export const rootRouteRef = createRouteRef({
  id: 'payments-root',
});

export const detailsRouteRef = createRouteRef({
  id: 'payments-details',
  params: ['paymentId'],
});
```

Trong old frontend system, route reference thường có id để nhận diện trong cấu hình và thông báo lỗi.

### 9.2 Tạo routable extension

Trong src/plugin.ts:

```tsx
import {
  createPlugin,
  createRoutableExtension,
} from '@backstage/core-plugin-api';

import { rootRouteRef } from './routes';

export const paymentsPlugin = createPlugin({
  id: 'payments',
  routes: {
    root: rootRouteRef,
  },
});

export const PaymentsPage = paymentsPlugin.provide(
  createRoutableExtension({
    name: 'PaymentsPage',
    component: () =>
      import('./components/PaymentsPage').then(m => m.PaymentsPage),
    mountPoint: rootRouteRef,
  }),
);
```

mountPoint gắn routable extension với route reference. Page được lazy load khi cần.

### 9.3 Mount extension trong app

Trong App.tsx, app dùng FlatRoutes và khai báo path:

```tsx
import { FlatRoutes } from '@backstage/core-app-api';
import { Route } from 'react-router-dom';
import { PaymentsPage } from '@internal/plugin-payments';

const appRoutes = (
  <FlatRoutes>
    <Route path="/payments" element={<PaymentsPage />} />
  </FlatRoutes>
);
```

Đưa appRoutes trực tiếp vào cây React do AppProvider, AppRouter và Root của Backstage tạo ra. Không bọc route extensions trong một component trung gian tùy ý vì app cần quan sát element tree để resolve route references. Path /payments là nơi app mount extension. Plugin không cần tự biết app đã chọn path nào nếu component dùng useRouteRef(rootRouteRef) để tạo link.

### 9.4 Tạo link trong old frontend system

```tsx
import { useRouteRef } from '@backstage/core-plugin-api';
import { rootRouteRef } from '../routes';

export function PaymentsLink() {
  const paymentsPath = useRouteRef(rootRouteRef);

  return <a href={paymentsPath()}>Payments</a>;
}
```

Old frontend app có thể sử dụng Link của Backstage hoặc React Router tùy component. Điểm quan trọng là URL cần được sinh từ route ref thay vì lặp lại chuỗi path.

## 10. Liên kết plugin trong old frontend system

Old frontend system cũng hỗ trợ external route reference. Plugin gọi khai báo ExternalRouteRef, còn app bind nó tới route được plugin đích công bố.

### 10.1 Khai báo external route

```ts
import { createExternalRouteRef } from '@backstage/core-plugin-api';

export const createServiceRouteRef = createExternalRouteRef({
  id: 'create-service',
  optional: true,
});
```

Trong plugin definition:

```ts
export const catalogPlugin = createPlugin({
  id: 'catalog',
  externalRoutes: {
    createService: createServiceRouteRef,
  },
});
```

### 10.2 Bind route trong app

Ví dụ app tạo từ createApp của old app defaults:

```tsx
import { createApp } from '@backstage/app-defaults';
import { catalogPlugin } from '@internal/plugin-catalog';
import { scaffolderPlugin } from '@backstage/plugin-scaffolder';

const app = createApp({
  bindRoutes({ bind }) {
    bind(catalogPlugin.externalRoutes, {
      createService: scaffolderPlugin.routes.createComponent,
    });
  },
});
```

Khi binding, dùng route map từ plugin instance. Không import một route ref riêng lẻ từ package đích rồi tự quản lý mapping nếu plugin đã công bố route qua routes.

Old frontend system cũng có thể dùng cấu hình tĩnh trong app-config.yaml:

```yaml
app:
  routes:
    bindings:
      catalog.createService: scaffolder.createComponent
```

Cấu hình tĩnh thuận tiện cho app integrator nhưng không có mức kiểm tra kiểu ở compile time như binding trong TypeScript. Chỉ chọn một cách binding cho cùng một route để tránh cấu hình khó hiểu.

## 11. So sánh old và new frontend routing

| Nội dung | Old frontend system | New frontend system |
|---|---|---|
| Route API package | @backstage/core-plugin-api | @backstage/frontend-plugin-api |
| Định nghĩa plugin | createPlugin | createFrontendPlugin |
| Định nghĩa page | createRoutableExtension | PageBlueprint |
| Gắn route vào page | mountPoint | routeRef |
| Công bố route | routes trong plugin instance | routes trong frontend plugin |
| External route | createExternalRouteRef | createExternalRouteRef |
| Dùng route trong component | useRouteRef | useRouteRef |
| Mount page | FlatRoutes và Route | Page extension được app lắp ghép |
| Binding | bindRoutes hoặc app.routes.bindings | bindRoutes hoặc app.routes.bindings |

Tên API có phần tương đồng, nhưng import source và cách page được mount khác nhau. Không trộn RouteRef tạo từ hai package khác nhau trong cùng một luồng plugin. Khi migrate plugin, chuyển route definition, page extension, external routes và app bindings cùng một đợt.

## 12. App routing và router nội bộ của page

Backstage app quản lý browser history và navigation giữa các plugin. Một page có thể cần router riêng cho các màn hình con, nhưng điều đó không có nghĩa mỗi page phải tự tạo một router.

### 12.1 Dùng framework routing trước

Trong new frontend system, useRouteRef, useRouteRefParams, useAppHref, useAppLocation và useAppSearchParams giải quyết phần lớn nhu cầu điều hướng hoặc đọc URL. Chúng hoạt động với các page không dùng router library cụ thể.

Path do framework quản lý cần là app-absolute path bắt đầu bằng / và không bao gồm deployment basename. Dùng route ref để tạo path theo route mount thay vì hardcode path.

### 12.2 Khi nào cần page router adapter?

Chỉ thêm adapter khi page cần nested routes, outlets hoặc APIs riêng của một routing library. Backstage cung cấp adapter cho React Router v6, React Router v7 và TanStack Router.

Adapter được render bên trong lazy-loaded page component. Không thêm adapter thứ hai vào entity tab hoặc card vốn đã được render bên trong route scope của page cha; làm vậy có thể khiến relative route match bị lệch.

### 12.3 Tránh tự sửa browser history

Không gọi trực tiếp window.history.pushState hoặc replaceState để điều hướng trong Backstage. Cách đó bỏ qua app history và có thể làm trạng thái route của app không đồng bộ. Dùng route refs hoặc app navigation API được cung cấp.

## 13. Quy tắc thiết kế route và bảo mật

Route reference là cơ chế điều hướng, không phải cơ chế kiểm soát truy cập.

- Không dùng việc ẩn link hoặc không bind route làm authorization cho dữ liệu backend.
- Backend API vẫn phải xác thực caller và kiểm tra permission ở từng operation.
- Kiểm tra quyền ở page đích và API đích, không dựa vào việc người dùng chỉ có thể tới page qua menu.
- Không đưa token hoặc secret vào path/query string.
- Tránh nhúng dữ liệu nhạy cảm vào path parameters vì URL có thể xuất hiện trong browser history, logs và referrer.
- Dùng path parameters cho identifier ổn định, không dùng cho payload lớn.
- Dùng query parameters cho filter không nhạy cảm; validate giá trị ở page/backend.
- Với external links ra ngoài Backstage, phân biệt rõ route reference nội bộ và URL ngoài.

Nếu route trỏ tới page optional, component phải xử lý trường hợp route không được bind. Nếu route bắt buộc, kiểm thử app startup để phát hiện binding thiếu trước khi rollout.

## 14. Kiểm thử và lỗi thường gặp

### 14.1 Checklist kiểm thử

1. Mở trực tiếp path của page và xác nhận đúng extension được render.
2. Tạo link bằng useRouteRef và xác nhận URL đúng.
3. Thử route có path parameters với nhiều giá trị.
4. Xác nhận page đích đọc đúng parameter.
5. Kiểm tra external route khi binding tồn tại.
6. Kiểm tra external route optional khi plugin đích không được cài.
7. Kiểm tra app binding thay đổi target mà plugin gọi không cần sửa.
8. Kiểm tra subroute lồng nhau và parameter kế thừa.
9. Thử browser back/forward và refresh trang.
10. Kiểm tra deployment dưới basename hoặc reverse proxy prefix.
11. Xác nhận permission ở backend độc lập với khả năng hiển thị link.
12. Chạy build/typecheck của app sau khi thay đổi plugin route.

### 14.2 Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Link tạo ra undefined hoặc không render | Route không có trong app hoặc optional route chưa bind | Kiểm tra plugin đã được cài và route binding |
| App báo thiếu route binding khi khởi động | External route bắt buộc chưa được nối | Bind external route tới route đích hoặc cung cấp default target |
| Click link nhưng tới sai page | Binding trỏ nhầm plugin route key | Đối chiếu externalRoutes và routes của plugin instance |
| Page không nhận được parameter | params và path không khớp | Đồng bộ tên parameter giữa route ref và page path |
| TypeScript báo thiếu parameter | Gọi route generator không truyền đủ keys | Truyền object đủ tham số đã khai báo |
| Link cùng plugin hoạt động nhưng link khác plugin lỗi | Chưa công bố route hoặc chưa bind external route | Kiểm tra routes, externalRoutes và app binding |
| Subroute tạo path sai | Dùng path tuyệt đối hoặc parent không đúng | Đặt path tương đối với parent trực tiếp |
| Parameter subroute không được nhận | Path thiếu parameter hoặc tên trùng parent | Kiểm tra toàn bộ parent chain |
| Import gây circular dependency | Route refs khai báo trong plugin file và component import chéo | Tách routes.ts riêng |
| New frontend page có relative link không đúng | Chưa có router adapter trong page cần nested route | Dùng app-absolute route ref hoặc thêm adapter phù hợp |
| Refresh trang trả 404 | Reverse proxy/server chưa fallback về Backstage app entry point | Cấu hình SPA fallback và basename đúng |
| Browser back/forward không cập nhật UI | Dùng window.history trực tiếp | Dùng Backstage routing/navigation API |
| Người không có quyền vẫn mở được URL trực tiếp | Chỉ ẩn link ở frontend | Enforce permission tại page/backend API |
| Old plugin không hoạt động sau migration | Dùng lẫn core-plugin-api và frontend-plugin-api hoặc bỏ route mount | Chuyển đồng bộ page, refs, plugin instance và bindings |

## 15. Bài thực hành: liên kết Catalog và Scaffolder

### Bối cảnh

DEVOPS_BACKSTAGE có hai plugin:

- Catalog hiển thị danh sách Component và trang chi tiết entity.
- Scaffolder cung cấp trang tạo Component mới.

Mục tiêu là thêm nút “Tạo Component” ở Catalog và liên kết từ Scaffolder về trang chi tiết entity sau khi task hoàn tất. App integrator phải có thể thay đổi page đích mà không sửa component của plugin gọi.

### Phần A — Công bố route đích

1. Kiểm tra Scaffolder plugin instance công bố route tạo Component qua routes.
2. Xác định route key chính xác của phiên bản package đang cài.
3. Kiểm tra route Catalog details có đủ kind, namespace, name.

### Phần B — Tạo external route từ Catalog

1. Tạo createComponentExternalRouteRef trong routes.ts.
2. Đăng ký nó vào externalRoutes.createComponent.
3. Dùng useRouteRef trong Catalog header.
4. Chỉ render link khi route generator có giá trị.

### Phần C — Bind trong app

1. Import Catalog và Scaffolder plugin instances.
2. Trong createApp, bind catalog.externalRoutes.createComponent tới route tạo Component của Scaffolder.
3. Nếu dùng app config, khai báo binding tương ứng dưới app.routes.bindings.
4. Chạy app và kiểm tra link tạo Component.

### Phần D — Điều hướng về Catalog details

Phần này minh họa new frontend system. Với old frontend system, tài liệu Composability hiện hành chưa hỗ trợ parameterized ExternalRouteRef hoặc bind external route vào route đích có path parameters; cần thiết kế luồng khác hoặc dùng một route trung gian không tham số.

1. Tạo external route ở Scaffolder có kind, namespace, name.
2. Công bố external route qua scaffolder.externalRoutes.
3. Bind nó tới catalog.routes.entityDetails.
4. Sau khi Scaffolder tạo xong entity, gọi route generator với đúng ba parameter.
5. Xác minh trang Catalog mở đúng entity.

### Phần E — Kiểm thử trường hợp thiếu plugin

1. Bỏ binding tạo Component trong một môi trường thử nghiệm.
2. Nếu route optional, xác minh link không xuất hiện.
3. Nếu route bắt buộc, xác minh app cấu hình thiếu được phát hiện.
4. Khôi phục binding và kiểm tra browser refresh/back/forward.

### Tiêu chí hoàn thành

- Định nghĩa được regular, sub và external route refs.
- Gắn RouteRef vào page extension đúng cách.
- Tạo link bằng useRouteRef.
- Truyền và đọc path parameters chính xác.
- Liên kết Catalog với Scaffolder qua external route.
- Cấu hình binding trong app bằng TypeScript hoặc YAML.
- Phân biệt optional route và route bắt buộc.
- Biết khi nào dùng subroute và page router adapter.
- Phân biệt old và new frontend APIs.
- Không dùng route visibility thay cho backend authorization.

### Câu hỏi tự kiểm tra

1. Route path khác RouteRef như thế nào?
2. Vì sao plugin không nên hardcode path của plugin khác?
3. routes và externalRoutes khác nhau ở vai trò nào?
4. App chịu trách nhiệm gì khi binding external route?
5. Khi nào cần createSubRouteRef?
6. Path parameters được khai báo ở đâu?
7. useRouteRef trả về gì khi route optional không được bind?
8. Default target có tác dụng gì?
9. Vì sao nên đặt route refs trong file routes.ts?
10. Old frontend system dùng mountPoint như thế nào?
11. Khi nào new frontend page cần router adapter?
12. Vì sao route binding không phải authorization?

## 16. Tài liệu tham khảo

- [Backstage — Frontend Routes](https://backstage.io/docs/frontend-system/architecture/routes/)
- [Backstage — Frontend Plugin Architecture](https://backstage.io/docs/frontend-system/architecture/plugins/)
- [Backstage — Choose a Router for a Page](https://backstage.io/docs/frontend-system/building-plugins/page-routers/)
- [Backstage — Plugin Development (Old Frontend System)](https://backstage.io/docs/plugins/plugin-development/)
- [Backstage — Composability System (Old Frontend System)](https://backstage.io/docs/plugins/composability/)
- [Backstage — createRouteRef API](https://backstage.io/api/stable/functions/_backstage_frontend-plugin-api.index.createRouteRef.html)
- [Backstage — useRouteRef API](https://backstage.io/api/stable/functions/_backstage_frontend-plugin-api.index.useRouteRef.html)
- [Backstage — createExternalRouteRef API](https://backstage.io/api/next/functions/_backstage_core-plugin-api.index.createExternalRouteRef.html)

> **Lưu ý phiên bản:** Ví dụ new frontend system dùng @backstage/frontend-plugin-api, PageBlueprint và createFrontendPlugin; ví dụ old frontend system dùng @backstage/core-plugin-api, createPlugin và createRoutableExtension. Tên route key và export cụ thể của plugin bên thứ ba phải được đối chiếu với phiên bản package đang cài. Bài này tập trung vào định nghĩa và liên kết route; chưa thực hiện vòng Content QA chuyên môn.

