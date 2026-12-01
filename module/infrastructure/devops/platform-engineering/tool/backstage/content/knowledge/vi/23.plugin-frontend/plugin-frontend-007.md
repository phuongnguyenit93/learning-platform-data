# Đọc entity context để hiển thị nội dung theo thành phần phần mềm

## Mục tiêu học tập

Sau bài học thuộc chương **Plugin frontend**, bạn có thể:

1. Giải thích entity context và cách Software Catalog cung cấp entity hiện tại cho giao diện.
2. Đọc metadata, spec, relations và annotations của entity trong frontend plugin.
3. Dùng `useEntity` và `useAsyncEntity` để lấy entity cùng trạng thái loading/error.
4. Phân biệt `kind`, `spec.type`, namespace và entity reference khi quyết định nội dung cần hiển thị.
5. Tạo entity card hoặc tab để trình bày nội dung riêng cho từng Component.
6. Tích hợp nội dung vào cả legacy frontend system và new frontend system.
7. Gọi API bên ngoài theo entity reference, xử lý trạng thái bất đồng bộ và kiểm tra quyền truy cập.
8. Kiểm thử plugin trong entity context và xử lý các lỗi thường gặp.

Trong mô-đun **DEVOPS_BACKSTAGE**, Software Catalog là nơi lưu danh mục các thành phần phần mềm, owner, lifecycle, quan hệ và metadata vận hành. Frontend plugin có thể đọc entity hiện tại để hiển thị build status, deployment, security findings, service health hoặc tài liệu riêng của Component. Entity context giúp component biết nó đang được render cho entity nào mà không cần truyền thủ công cùng một object qua nhiều tầng component.

## 1. Entity context là gì?

Một Catalog entity mô tả một đối tượng trong hệ thống phần mềm. Ví dụ, `Component` có thể đại diện cho một service, website, thư viện hoặc ứng dụng. Entity thường được khai báo trong `catalog-info.yaml` và được Software Catalog xử lý trước khi hiển thị.

Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  namespace: billing
  title: Invoice API
  description: API quản lý hóa đơn
  tags:
    - java
    - spring-boot
  annotations:
    backstage.io/techdocs-ref: dir:.
    github.com/project-slug: acme/invoice-api
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
  system: billing-platform
```

Sau khi Catalog xử lý entity, trang chi tiết của entity hiển thị thông tin như tên, mô tả, owner, lifecycle, relations và các annotation. Khi một plugin được gắn vào trang này, Catalog entity page cung cấp entity đang được xem thông qua React context. Context đó được gọi là **entity context**.

Luồng dữ liệu cơ bản:

```mermaid
flowchart LR
  SRC["catalog-info.yaml"]
  CAT["Software Catalog"]
  PAGE["Catalog Entity Page"]
  CTX["Entity context"]
  PLUGIN["Frontend plugin"]
  UI["Card / tab / content"]
  SRC --> CAT
  CAT --> PAGE
  PAGE --> CTX
  CTX --> PLUGIN
  PLUGIN --> UI
```

Ví dụ khi developer mở `Component: billing/invoice-api`, một card Deployment có thể đọc entity context để biết:

- Entity đang xem có `kind` là `Component`.
- `metadata.name` là `invoice-api`.
- `metadata.namespace` là `billing`.
- `spec.owner` là `group:default/team-billing`.
- `spec.lifecycle` là `production`.
- Annotation `github.com/project-slug` xác định repository liên quan.

Plugin dùng những giá trị đó để quyết định có hiển thị card hay không, lấy dữ liệu deployment của đúng service và tạo liên kết đến repository.

### Entity context không phải một bản sao đầy đủ của mọi hệ thống

Entity context chứa entity mà Catalog cung cấp. Nó không tự động chứa trạng thái build mới nhất, danh sách Pod, alert hoặc thông tin chi tiết của hệ thống CI/CD. Các dữ liệu động đó cần được lấy từ API tương ứng, thường thông qua backend của Backstage.

`spec.owner` cũng chỉ là một entity reference như `group:default/team-billing`, không phải object Group đã được nhúng đầy đủ. Nếu plugin cần hiển thị tên hoặc thành viên của owner, hãy dùng Catalog API hoặc các component presentation phù hợp để tra cứu entity liên quan.

## 2. Cấu trúc entity cần đọc trong frontend

Một entity có các trường chính:

| Trường | Mục đích | Ví dụ |
| --- | --- | --- |
| `apiVersion` | Phiên bản schema Catalog | `backstage.io/v1alpha1` |
| `kind` | Nhóm đối tượng | `Component`, `API`, `System`, `Resource`, `Group`, `User` |
| `metadata.name` | Tên định danh trong namespace | `invoice-api` |
| `metadata.namespace` | Không gian tên | `billing` |
| `metadata.title` | Tiêu đề thân thiện để hiển thị | `Invoice API` |
| `metadata.description` | Mô tả ngắn | `API quản lý hóa đơn` |
| `metadata.labels` | Nhãn tùy chỉnh | `tier: backend` |
| `metadata.annotations` | Metadata mở rộng theo key | `github.com/project-slug` |
| `spec.type` | Kiểu cụ thể của entity | `service`, `website`, `library` |
| `spec.lifecycle` | Giai đoạn vòng đời | `experimental`, `production`, `deprecated` |
| `spec.owner` | Entity reference của owner | `group:default/team-billing` |
| `relations` | Quan hệ đã được Catalog xử lý | `ownedBy`, `partOf`, `dependsOn` |

### Phân biệt kind và spec.type

`kind` trả lời câu hỏi “đây là nhóm entity nào?”. `spec.type` mô tả loại cụ thể trong nhóm đó.

| Entity | `kind` | `spec.type` |
| --- | --- | --- |
| Invoice API | `Component` | `service` |
| Web portal | `Component` | `website` |
| Shared Java library | `Component` | `library` |
| OpenAPI contract | `API` | `openapi` |
| PostgreSQL database | `Resource` | `database` |

Không dùng `spec.type === 'service'` để kiểm tra tất cả Component nếu nghiệp vụ cần hỗ trợ cả website hoặc library. Ngược lại, `kind === 'Component'` không nói rằng entity đó chắc chắn là một service.

### Entity reference

Entity reference xác định duy nhất một entity theo bộ ba `kind`, `namespace` và `name`. Dạng chuỗi chuẩn thường dùng:

`component:billing/invoice-api`

Khi gọi API hoặc tạo cache key, dùng entity reference thay vì chỉ dùng `metadata.name`, vì nhiều namespace có thể chứa các entity trùng tên. Có thể dùng `stringifyEntityRef` từ `@backstage/catalog-model` để tạo chuỗi reference từ entity:

```ts
import { stringifyEntityRef } from '@backstage/catalog-model';

const entityRef = stringifyEntityRef(entity);
// component:billing/invoice-api
```

Không tự nối chuỗi bằng tên Component nếu ứng dụng cần hỗ trợ namespace và kind khác nhau.

## 3. Đọc entity bằng useEntity

Frontend library `@backstage/plugin-catalog-react` cung cấp hook `useEntity`. Hook này lấy entity từ context do Catalog entity page cung cấp.

Ví dụ:

```tsx
import { useEntity } from '@backstage/plugin-catalog-react';

export function ComponentSummary() {
  const { entity } = useEntity();

  const name = entity.metadata.name;
  const title = entity.metadata.title ?? name;
  const description = entity.metadata.description;
  const owner = entity.spec?.owner;
  const lifecycle = entity.spec?.lifecycle;

  return (
    <section>
      <h2>{title}</h2>
      <p>{description ?? 'Chưa có mô tả'}</p>
      <p>Owner: {typeof owner === 'string' ? owner : 'Chưa khai báo'}</p>
      <p>Lifecycle: {typeof lifecycle === 'string' ? lifecycle : 'Chưa khai báo'}</p>
    </section>
  );
}
```

`useEntity()` trả về object có trường `entity`, vì vậy cần viết `const { entity } = useEntity()`. Hook này giả định entity đã được tải và tồn tại trong context. Nếu gọi ngoài EntityLayout/entity content, hoặc entity chưa được tải, hook sẽ throw error.

### Đọc annotation và label

Annotation thường dùng để kết nối Catalog entity với hệ thống bên ngoài. Ví dụ plugin Deployment có thể đọc repository hoặc cluster metadata:

```tsx
import { useEntity } from '@backstage/plugin-catalog-react';

export function RepositoryInfo() {
  const { entity } = useEntity();

  const repository =
    entity.metadata.annotations?.['github.com/project-slug'];
  const team = entity.metadata.labels?.['platform.example.com/team'];

  return (
    <dl>
      <dt>Repository</dt>
      <dd>{repository ?? 'Chưa cấu hình repository'}</dd>
      <dt>Platform team</dt>
      <dd>{team ?? 'Chưa gán team'}</dd>
    </dl>
  );
}
```

Luôn dùng optional chaining và fallback cho metadata có thể không tồn tại. Annotation có thể không được khai báo ở một số entity, do đó component không nên crash chỉ vì thiếu một key.

### Hiển thị owner và entity reference

Owner là reference đến một entity khác. Có thể dùng `EntityRefLink` để hiển thị liên kết Catalog:

```tsx
import { EntityRefLink, useEntity } from '@backstage/plugin-catalog-react';

export function OwnerLink() {
  const { entity } = useEntity();
  const owner = entity.spec?.owner;

  if (typeof owner !== 'string') {
    return <span>Chưa khai báo owner</span>;
  }

  return <EntityRefLink entityRef={owner} />;
}
```

Nếu cần tên hiển thị, icon hoặc tooltip nhất quán cho entity reference, dùng `EntityDisplayName` hoặc `useEntityPresentation` thay vì tự tách chuỗi reference.

## 4. Xử lý loading và error bằng useAsyncEntity

`useEntity` phù hợp khi component được render bên trong entity page đã có entity. Nếu component cần chủ động hiển thị trạng thái tải, lỗi và thao tác refresh, dùng `useAsyncEntity`.

Hook trả về các trường:

| Trường | Ý nghĩa |
| --- | --- |
| `entity` | Entity khi đã tải thành công |
| `loading` | Đang tải entity |
| `error` | Lỗi khi tải entity |
| `refresh` | Hàm yêu cầu tải lại entity nếu được cung cấp |

Ví dụ:

```tsx
import { useAsyncEntity } from '@backstage/plugin-catalog-react';

export function EntityHealthPanel() {
  const { entity, loading, error, refresh } = useAsyncEntity();

  if (loading) {
    return <p>Đang tải thông tin thành phần...</p>;
  }

  if (error) {
    return (
      <section>
        <p>Không thể tải entity: {error.message}</p>
        <button onClick={refresh}>Thử lại</button>
      </section>
    );
  }

  if (!entity) {
    return <p>Không tìm thấy entity.</p>;
  }

  return <h2>{entity.metadata.title ?? entity.metadata.name}</h2>;
}
```

`useAsyncEntity` vẫn cần entity context. Hook không tự tìm entity theo URL bất kỳ; nó đọc trạng thái của entity page đang chứa component. Nếu plugin tạo một page độc lập, hãy dùng Catalog API để tải entity theo reference hoặc bọc component bằng provider phù hợp.

## 5. Hiển thị nội dung theo kind và component type

Một plugin có thể chỉ áp dụng cho một nhóm entity. Ví dụ:

- Deployment status chỉ dành cho `Component` có `spec.type: service`.
- API contract chỉ dành cho `API`.
- Cluster resources chỉ dành cho `Component` có annotation Kubernetes.
- Ownership information có thể dành cho `Group` hoặc `User`.

Nên xác định điều kiện hiển thị rõ ràng và dùng cùng quy tắc ở nơi đăng ký extension với component. Điều này tránh trường hợp tab xuất hiện trên entity không hỗ trợ nhưng bên trong chỉ hiển thị lỗi hoặc trang trống.

### Kiểm tra trong component

```tsx
import { useEntity } from '@backstage/plugin-catalog-react';

export function DeploymentContent() {
  const { entity } = useEntity();

  const isComponent = entity.kind.toLowerCase() === 'component';
  const componentType = entity.spec?.type;

  if (!isComponent || componentType !== 'service') {
    return <p>Nội dung này chỉ áp dụng cho service Component.</p>;
  }

  return <p>Deployment của {entity.metadata.name}</p>;
}
```

Kiểm tra trong component là lớp bảo vệ bổ sung. Tốt hơn nữa, hãy cấu hình filter ở extension để tab/card không xuất hiện với entity không phù hợp.

### Không nhầm entity filter với authorization

Filter quyết định UI có hiển thị extension cho entity nào. Nó không phải cơ chế bảo vệ dữ liệu. Nếu backend trả thông tin deployment nhạy cảm, backend phải kiểm tra identity và permission của người dùng cho từng request.

## 6. Tích hợp vào legacy frontend system

Trong legacy frontend system, app thường khai báo Entity page trong `packages/app/src/components/catalog/EntityPage.tsx`. `EntitySwitch` chọn trang dựa trên kind; `EntityLayout` tạo các route/tab cho entity.

Ví dụ component page:

```tsx
import {
  EntityLayout,
  EntitySwitch,
  isKind,
} from '@backstage/plugin-catalog';
import { Grid } from '@material-ui/core';
import { DeploymentCard } from '@internal/plugin-deployment';

const componentPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <Grid container spacing={3}>
        <Grid item xs={12} md={6}>
          <DeploymentCard />
        </Grid>
      </Grid>
    </EntityLayout.Route>
    <EntityLayout.Route path="/deployment" title="Deployment">
      <DeploymentContent />
    </EntityLayout.Route>
  </EntityLayout>
);

export const entityPage = (
  <EntitySwitch>
    <EntitySwitch.Case
      if={isKind('component')}
      children={componentPage}
    />
    <EntitySwitch.Case>
      {defaultEntityPage}
    </EntitySwitch.Case>
  </EntitySwitch>
);
```

`DeploymentCard` và `DeploymentContent` có thể gọi `useEntity` vì chúng được render bên trong entity layout. Nếu thêm plugin vào một page đã có sẵn, đặt card/tab vào đúng layout hiện tại thay vì tạo một entity page thứ hai trùng route.

`defaultEntityPage` trong ví dụ là trang fallback đã được khai báo sẵn trong `EntityPage.tsx` của ứng dụng.

### Chỉ hiển thị theo component type

Với legacy app, `EntitySwitch` có thể dùng predicate tùy chỉnh:

```tsx
import type { Entity } from '@backstage/catalog-model';

const isServiceComponent = (entity: Entity) =>
  entity.kind.toLowerCase() === 'component' &&
  entity.spec?.type === 'service';

const componentPage = (
  <EntitySwitch>
    <EntitySwitch.Case if={isServiceComponent}>
      <ServiceEntityPage />
    </EntitySwitch.Case>
    <EntitySwitch.Case>
      {defaultEntityPage}
    </EntitySwitch.Case>
  </EntitySwitch>
);
```

Trong code thực tế, giữ predicate ở module riêng nếu được dùng ở nhiều nơi. `EntitySwitch` render case đầu tiên khớp điều kiện; sắp xếp case cụ thể trước case mặc định.

## 7. Tích hợp vào new frontend system

Trong new frontend system, entity card và entity content được đăng ký bằng blueprint của Catalog plugin:

- `EntityCardBlueprint` tạo card trên trang Overview.
- `EntityContentBlueprint` tạo nội dung cho một tab của entity page.

Các blueprint này được export từ `@backstage/plugin-catalog-react/alpha` trong tài liệu hiện hành. Kiểm tra release và export path của phiên bản đang dùng vì API alpha có thể thay đổi.

### Tạo entity content

Ví dụ một tab Deployment chỉ hiển thị với Component:

```tsx
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';
import { EntityContentBlueprint } from '@backstage/plugin-catalog-react/alpha';

const deploymentContent = EntityContentBlueprint.make({
  name: 'deployment',
  params: {
    defaultPath: '/deployment',
    defaultTitle: 'Deployment',
    defaultGroup: 'deployment',
    filter: 'kind:component',
    loader: () =>
      import('./components/DeploymentContent').then(m => (
        <m.DeploymentContent />
      )),
  },
});

export default createFrontendPlugin({
  pluginId: 'deployment',
  extensions: [deploymentContent],
});
```

`DeploymentContent` là React component bình thường và đọc entity context bằng `useEntity`. Entity content đã được render bên trong adapter của entity page; không thêm router adapter thứ hai vào component này vì có thể làm mất route match của tab.

### Tạo entity card

Nếu nội dung ngắn, phù hợp để hiển thị cùng Overview, dùng `EntityCardBlueprint`:

```tsx
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';
import { EntityCardBlueprint } from '@backstage/plugin-catalog-react/alpha';

const deploymentCard = EntityCardBlueprint.make({
  name: 'deployment-status',
  params: {
    filter: 'kind:component',
    loader: () =>
      import('./components/DeploymentCard').then(m => (
        <m.DeploymentCard />
      )),
  },
});

export default createFrontendPlugin({
  pluginId: 'deployment',
  extensions: [deploymentCard],
});
```

Card và content được Catalog plugin phát hiện từ frontend feature đã cài. App integrator không cần thêm component trực tiếp vào cây `EntityPage.tsx` legacy khi đã dùng new frontend system và extension discovery.

### Điều chỉnh nhóm tab

`defaultGroup` có thể gom tab vào một nhóm như `overview`, `quality` hoặc `deployment`. App có thể thay đổi nhóm thông qua extension config. Nếu muốn hiển thị icon trong tab, bật `showNavItemIcons` trên Catalog entity page và dùng icon ID đã được đăng ký với Icons API.

## 8. Dùng entity context để lấy dữ liệu động từ backend

Entity context cung cấp metadata để xác định service hiện tại. Nếu plugin cần deployment status, release history hoặc security findings, hãy gửi entity reference tới API backend.

Luồng khuyến nghị:

1. Frontend đọc entity bằng `useEntity`.
2. Tạo entity reference chuẩn bằng `stringifyEntityRef`.
3. Gọi Utility API của plugin.
4. Utility API gửi request đến Backstage backend.
5. Backend kiểm tra permission, lấy credential server-side và gọi hệ thống ngoài.
6. Frontend hiển thị dữ liệu trả về cùng loading/error state.

```mermaid
sequenceDiagram
  participant Page as Catalog entity page
  participant Plugin as Frontend component
  participant API as Plugin Utility API
  participant Backend as Backstage backend
  participant CI as CI/CD service
  Page->>Plugin: Cung cấp entity context
  Plugin->>Plugin: stringifyEntityRef(entity)
  Plugin->>API: getDeploymentStatus(entityRef)
  API->>Backend: HTTP request + entityRef
  Backend->>Backend: Authenticate và authorize user
  Backend->>CI: Gọi API bằng credential server-side
  CI-->>Backend: Deployment status
  Backend-->>API: Kết quả đã kiểm tra quyền
  API-->>Plugin: Status DTO
  Plugin-->>Page: Render card/tab
```

Không gọi API provider trực tiếp từ component nếu việc đó đòi hỏi token bí mật. Không đặt token trong `metadata.annotations`, app config frontend hoặc biến được đóng gói vào JavaScript.

### Truy vấn entity liên quan

Nếu cần lấy thông tin owner hoặc system, có thể dùng `catalogApiRef` của `@backstage/plugin-catalog-react` thay vì tự gọi REST endpoint:

```tsx
import { useApi } from '@backstage/core-plugin-api';
import {
  catalogApiRef,
  useEntity,
} from '@backstage/plugin-catalog-react';

export function OwnerDetails() {
  const { entity } = useEntity();
  const catalogApi = useApi(catalogApiRef);
  const ownerRef = entity.spec?.owner;

  // Dùng ownerRef làm khóa để gọi catalogApi.getEntityByRef(...)
  // và xử lý loading/error trong hook riêng của component.
  return <span>{typeof ownerRef === 'string' ? ownerRef : 'Unknown owner'}</span>;
}
```

Đoạn code chỉ minh họa cách lấy API và owner reference; trong component hoàn chỉnh, đặt truy vấn bất đồng bộ trong hook/effect có cleanup hoặc dùng data-fetching utility của app. Không gọi `getEntityByRef` ngay trong thân component vì mỗi render có thể tạo request mới.

## 9. Kiểm thử component có entity context

Component dùng `useEntity` cần được render bên trong provider khi kiểm thử. Có thể dùng `EntityProvider` của Catalog React package để cấp entity mẫu:

```tsx
import { render, screen } from '@testing-library/react';
import { EntityProvider } from '@backstage/plugin-catalog-react';
import { ComponentSummary } from './ComponentSummary';

const entity = {
  apiVersion: 'backstage.io/v1alpha1',
  kind: 'Component',
  metadata: {
    name: 'invoice-api',
    namespace: 'billing',
    title: 'Invoice API',
  },
  spec: {
    type: 'service',
    lifecycle: 'production',
    owner: 'group:default/team-billing',
  },
};

it('renders the current entity from context', () => {
  render(
    <EntityProvider entity={entity}>
      <ComponentSummary />
    </EntityProvider>,
  );

  expect(screen.getByText('Invoice API')).toBeInTheDocument();
});
```

Đối với kiểm thử entity page hoặc extension discovery, dùng test utilities của Catalog frontend như `createTestEntityPage` nếu phù hợp với release. Kiểm thử nên bao gồm:

- Component nhận đúng entity reference khi đổi từ entity A sang entity B.
- Entity thiếu description, owner, annotation hoặc label vẫn render an toàn.
- Entity không đúng kind/type không hiển thị card/tab.
- `useAsyncEntity` hiển thị loading, error và empty state đúng.
- Request backend dùng đúng entity reference.
- User không có permission không xem được dữ liệu nhạy cảm.
- Khi component unmount hoặc entity đổi, request cũ không ghi đè kết quả mới.

## 10. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `useEntity` báo không có entity context | Component được render ngoài EntityLayout/entity content hoặc context chưa tải xong | Đặt component trong entity page; dùng `useAsyncEntity` nếu cần trạng thái tải |
| `useEntity` trả lỗi khi mở page độc lập | Page không có Catalog entity provider | Tải entity qua Catalog API hoặc cung cấp `EntityProvider` phù hợp |
| Owner hiển thị `undefined` | Entity không khai báo `spec.owner` hoặc field không phải string | Dùng optional chaining và fallback |
| Plugin hiện trên API/User thay vì Component | Filter extension không giới hạn đúng kind | Thêm filter và kiểm tra điều kiện trong component |
| Tab có mặt nhưng nội dung rỗng | Component đọc nhầm field hoặc annotation không tồn tại | Kiểm tra entity YAML và fallback cho field optional |
| Dữ liệu deployment của service khác xuất hiện | API cache key chỉ dùng `metadata.name` hoặc state cũ không reset | Dùng entity reference đầy đủ gồm kind/namespace/name |
| Entity card không xuất hiện trong new frontend app | Plugin feature chưa được cài/khám phá hoặc filter không khớp | Kiểm tra feature discovery, package export và filter |
| Tab không có icon | Chưa bật `showNavItemIcons` hoặc icon ID chưa được đăng ký | Kiểm tra Catalog page config và Icons API |
| API trả 401/403 | Backend authentication/permission không phù hợp | Kiểm tra identity, policy và token scope |
| Giao diện hiển thị dữ liệu cũ | Request cũ hoàn tất sau khi entity đổi hoặc cache key thiếu entity ref | Cleanup request, reset state và dùng key đầy đủ |
| Entity reference không tìm thấy owner | Owner reference sai namespace/kind hoặc Group chưa được ingest | Kiểm tra Catalog entity và relation processing |

## 11. Checklist triển khai production

- [ ] Component nằm trong entity context được Catalog cung cấp.
- [ ] Hook dùng đúng API shape: `const { entity } = useEntity()`.
- [ ] Dùng `useAsyncEntity` khi cần loading/error/refresh state.
- [ ] Đọc field optional bằng optional chaining và có fallback.
- [ ] Phân biệt `kind` với `spec.type`.
- [ ] Tạo entity reference đầy đủ bằng helper của Catalog Model.
- [ ] Card/tab có filter đúng với entity kind/type hỗ trợ.
- [ ] Chọn đúng cách tích hợp: legacy `EntityLayout` hoặc new `EntityContentBlueprint`/`EntityCardBlueprint`.
- [ ] Component không tự tạo router adapter thứ hai trong entity content.
- [ ] Dữ liệu động được lấy qua API phù hợp và cache key chứa entity reference.
- [ ] Credential được giữ ở backend; frontend không chứa secret.
- [ ] Backend kiểm tra permission; UI filter không được xem là security boundary.
- [ ] Có loading, error, empty state và request cleanup.
- [ ] Unit test cấp entity context và integration test entity page.
- [ ] Có kiểm thử quyền truy cập bằng nhiều loại user.

## 12. Bài thực hành

**Bối cảnh:** nhóm Platform muốn thêm Deployment panel vào trang Catalog của mỗi service. Panel cần hiển thị môi trường triển khai, phiên bản release gần nhất và trạng thái deployment. Mỗi Component có thể trỏ tới một repository khác nhau.

**Yêu cầu:**

1. Tạo entity mẫu `Component` với `metadata.name`, `namespace`, `spec.type`, `spec.owner` và annotation repository.
2. Tạo React component đọc entity bằng `useEntity`.
3. Hiển thị title, description, owner và lifecycle; xử lý trường hợp thiếu metadata.
4. Chỉ hiển thị panel cho Component có `spec.type: service`.
5. Tạo entity content tab bằng `EntityContentBlueprint` hoặc tích hợp tab vào `EntityLayout` nếu app dùng legacy frontend system.
6. Tạo entity reference đầy đủ và gọi Utility API để lấy deployment status của đúng service.
7. Để backend xác thực user, kiểm tra permission và gọi CI/CD API bằng credential server-side.
8. Thêm loading, error, empty state và xử lý khi người dùng chuyển sang entity khác.
9. Viết test với entity provider cho service, website, entity thiếu owner và user không có permission.
10. Kiểm tra tab/card xuất hiện đúng entity và không rò rỉ dữ liệu của service khác.

**Tiêu chí hoàn thành:** panel hiển thị dữ liệu đúng theo entity hiện tại; kind/type filter hoạt động; owner và metadata optional có fallback; request backend dùng entity reference đầy đủ; quyền được kiểm tra ở backend; test bao phủ loading/error/entity switching và unauthorized user.

## 13. Câu hỏi tự kiểm tra

1. Entity context được cung cấp bởi thành phần nào trong Software Catalog?
2. `useEntity` trả về cấu trúc dữ liệu nào?
3. Khi nào nên dùng `useAsyncEntity` thay cho `useEntity`?
4. Vì sao `kind: Component` không đồng nghĩa `spec.type: service`?
5. Vì sao không nên dùng riêng `metadata.name` làm cache key?
6. Legacy frontend system gắn component vào entity page bằng thành phần nào?
7. New frontend system dùng blueprint nào để tạo card và tab?
8. Vì sao entity content không nên thêm router adapter thứ hai?
9. Entity filter khác authorization như thế nào?
10. Vì sao dữ liệu deployment và credential phải đi qua backend?

**Gợi ý:** Catalog entity page cung cấp context; `useEntity` trả `{ entity }`; `useAsyncEntity` có loading/error/refresh; kind là nhóm entity, type là loại cụ thể; entity reference gồm kind/namespace/name; legacy dùng EntityLayout/EntitySwitch; new frontend dùng EntityCardBlueprint/EntityContentBlueprint; content đã ở trong route adapter của entity page; filter chỉ điều khiển hiển thị; backend chịu trách nhiệm xác thực, phân quyền và giữ secret.

## Tài liệu tham khảo

- [Backstage – Integrate into the Software Catalog](https://backstage.io/docs/plugins/integrating-plugin-into-software-catalog/) — entity context, `useEntity`, `EntitySwitch` và `EntityLayout` trong legacy frontend system.
- [Backstage – Building Frontend Plugins](https://backstage.io/docs/frontend-system/building-plugins/) — cấu trúc plugin frontend và cách tạo extension.
- [Backstage – Common Extension Blueprints](https://backstage.io/docs/frontend-system/building-plugins/common-extension-blueprints/) — `EntityCardBlueprint`, `EntityContentBlueprint`, filter và nhóm tab.
- [Backstage – useEntity API](https://backstage.io/api/stable/functions/_backstage_plugin-catalog-react.index.useEntity.html) — giá trị trả về và điều kiện sử dụng hook.
- [Backstage – useAsyncEntity API](https://backstage.io/api/stable/functions/_backstage_plugin-catalog-react.index.useAsyncEntity.html) — loading, error và refresh state.
- [Backstage – Entity Presentation](https://backstage.io/docs/features/software-catalog/entity-presentation/) — `EntityDisplayName`, `useEntityPresentation` và cách trình bày entity reference.
- [Backstage – Catalog API](https://backstage.io/api/stable/interfaces/_backstage_plugin-catalog-react.index.CatalogApi.html) — tra cứu entity, entity reference và các API của Catalog.

Các blueprint của new frontend system và một số export của Catalog React hiện có thể nằm trong entry point alpha. Hãy kiểm tra API của đúng release Backstage mà portal đang sử dụng trước khi triển khai.
