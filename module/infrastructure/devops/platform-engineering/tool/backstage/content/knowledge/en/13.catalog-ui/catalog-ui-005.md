# Tùy chỉnh bộ lọc và cách trình bày tên entity

> **Chương: Giao diện catalog.** Trong **DEVOPS_BACKSTAGE**, Software Catalog cần giúp lập trình viên tìm đúng service, API, resource và nhóm chịu trách nhiệm giữa hàng trăm hoặc hàng nghìn entity. Có thể cấu hình bộ lọc có sẵn, bổ sung bộ lọc theo metadata của tổ chức, thay đổi cột bảng và hiển thị tên thân thiện cho entity. Bài này tập trung vào cách tùy chỉnh Catalog UI mà vẫn giữ entity reference ổn định và kết quả tìm kiếm nhất quán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả các bộ lọc mặc định của Catalog và cách chúng kết hợp.
2. Cấu hình bộ lọc khởi tạo, phân trang và ẩn bộ lọc không cần thiết.
3. Phân biệt cách tùy chỉnh Catalog trên new frontend system và old frontend system.
4. Tạo custom filter dựa trên annotation hoặc label của entity.
5. Hiểu khác biệt giữa lọc ở Catalog backend và lọc cục bộ trên frontend.
6. Tùy chỉnh bảng Catalog bằng cách thêm cột, giữ cột mặc định và hiển thị metadata bổ sung.
7. Sử dụng Entity Presentation API để hiển thị tên entity thân thiện.
8. Giữ entity reference dựa trên kind, namespace và name, không dùng display name làm định danh.
9. Kiểm thử filter, phân trang, URL state, empty state và khả năng truy cập.
10. Chẩn đoán các lỗi thường gặp khi filter không hoạt động hoặc UI vẫn hiển thị tên kỹ thuật.

## 2. Catalog UI giúp người dùng khám phá entity

Catalog page thường có một vùng filter và một bảng kết quả. Người dùng kết hợp nhiều tiêu chí để thu hẹp danh sách, sau đó mở entity page để xem owner, dependency, TechDocs và các plugin liên quan.

Các tiêu chí mặc định thường có:

| Bộ lọc | Mục đích | Dữ liệu liên quan |
|---|---|---|
| Name / Filter | Tìm entity theo chuỗi tên | `metadata.name` |
| Kind | Chọn loại entity cấp cao | `kind` |
| Type | Phân loại trong một kind | `spec.type` |
| Owner | Lọc theo người hoặc nhóm sở hữu | `spec.owner` / ownership relation |
| Lifecycle | Lọc theo giai đoạn vòng đời | `spec.lifecycle` |
| Tag | Lọc theo nhãn tìm kiếm | `metadata.tags` |
| Namespace | Phân vùng entity | `metadata.namespace` |
| Processing Status | Tìm entity orphan hoặc đang lỗi | Catalog processing status |
| Owned / Starred / All | Chọn phạm vi danh sách theo người dùng | User context và starred entities |

Danh sách option của Type phụ thuộc Kind đang chọn và các type thực tế đã được đăng ký. Ví dụ khi Kind là Component, các type có thể là `service`, `website`, `library`; khi Kind là API, type có thể là `openapi` hoặc `asyncapi`.

Catalog mặc định có thể mở ở phạm vi Owned để người dùng xem entity của mình hoặc nhóm mình sở hữu. Người dùng có thể chuyển sang All để khám phá toàn bộ Catalog và Starred để xem entity đã đánh dấu. Cấu hình khởi tạo cần phù hợp với tình trạng dữ liệu: Catalog mới triển khai thường chưa có ownership đầy đủ nên bộ lọc Owned có thể hiển thị danh sách trống.

### 2.1 Các bộ lọc kết hợp như thế nào?

Khi người dùng chọn nhiều tiêu chí, kết quả cần thỏa các điều kiện đang bật. Ví dụ:

- Kind = Component
- Type = service hoặc website
- Lifecycle = production
- Owner = `group:default/payments-team`

Tương đương logic:

```text
kind = Component
AND spec.type IN (service, website)
AND spec.lifecycle = production
AND owner = group:default/payments-team
```

Trong predicate query, `$all` biểu diễn AND, `$any` biểu diễn OR và `$not` biểu diễn phủ định. Các toán tử giá trị thường dùng gồm `$exists`, `$in` và `$contains`.

Ví dụ predicate:

```json
{
  "$all": [
    { "kind": "Component" },
    { "spec.type": { "$in": ["service", "website"] } },
    { "spec.lifecycle": "production" },
    { "spec.owner": "group:default/payments-team" }
  ]
}
```

Mỗi filter UI nên biểu diễn đúng ý nghĩa dữ liệu. Chẳng hạn filter Owner dùng entity reference đầy đủ; filter Type không nên dùng tag hoặc tên hiển thị để thay thế `spec.type`.

### 2.2 Filter UI không phải cơ chế phân quyền

Bộ lọc chỉ thay đổi tập kết quả mà người dùng đang duyệt. Việc ẩn entity khỏi danh sách bằng filter không bảo vệ dữ liệu. Nếu một entity hoặc API cần giới hạn theo quyền, backend phải áp dụng Permission Framework và kiểm tra authorization ở endpoint tương ứng.

Ví dụ, ẩn entity thuộc team khác bằng custom filter có thể hữu ích cho trải nghiệm, nhưng không thay thế permission policy nếu dữ liệu đó thực sự không được phép truy cập.

## 3. Xác định frontend system trước khi tùy chỉnh

Backstage hiện có hai cách tổ chức frontend:

| Frontend system | Cách tùy chỉnh Catalog | Khi gặp trong dự án |
|---|---|---|
| New frontend system | Extension trong app-config.yaml, CatalogFilterBlueprint, frontend module và page override | Mặc định của các app mới |
| Old frontend system | Props của CatalogIndexPage, DefaultFilters, EntityFilter và route trong App.tsx | Ứng dụng chưa migration |

Không trộn các API của hai hệ thống trong cùng một ví dụ. Trước khi sửa, xác định app đang dùng createApp với frontend feature discovery hay đang khai báo FlatRoutes và CatalogIndexPage theo cấu trúc cũ. Các package và phiên bản Backstage phải tương thích với cách tích hợp đang dùng.

Bài này ưu tiên new frontend system, sau đó ghi chú cách xử lý cho ứng dụng cũ.

### 3.1 Tham chiếu nhanh cho old frontend system

Ứng dụng cũ có thể cấu hình trực tiếp props của `CatalogIndexPage`. Ví dụ:

```tsx
import { CatalogIndexPage } from '@backstage/plugin-catalog';

<Route
  path="/catalog"
  element={
    <CatalogIndexPage
      initialKind="component"
      initiallySelectedFilter="all"
      ownerPickerMode="all"
      pagination={{ mode: 'offset', limit: 20 }}
    />
  }
/>
```

`CatalogIndexPage` cũ cũng nhận `filters`, `columns`, `actions` và `tableOptions`. Có thể dùng `DefaultFilters` rồi bỏ hoặc thay một số picker. Cấu hình props này chỉ áp dụng cho old frontend system; new frontend system dùng extension config và page override như các phần trên.

## 4. Cấu hình bộ lọc mặc định trên new frontend system

New frontend system cho phép cấu hình các extension của Catalog qua app-config.yaml, không cần tự dựng lại toàn bộ Catalog page.

### 4.1 Chọn Kind và phạm vi danh sách ban đầu

Ví dụ muốn mở Catalog ở Kind Component và hiển thị All thay vì Owned:

```yaml
app:
  extensions:
    - catalog-filter:catalog/kind:
        config:
          initialFilter: component

    - catalog-filter:catalog/list:
        config:
          initialFilter: all
```

`catalog-filter:catalog/kind` điều khiển filter Kind ban đầu. `catalog-filter:catalog/list` điều khiển phạm vi danh sách ban đầu, ví dụ `owned`, `starred` hoặc `all` tùy cấu hình/phiên bản.

Khi Catalog đã có dữ liệu ownership đáng tin cậy, Owned có thể là lựa chọn hợp lý để người dùng tập trung vào trách nhiệm của mình. Với portal mới, All thường giúp tránh cảm giác Catalog trống trong giai đoạn onboarding.

### 4.2 Cấu hình phân trang

Danh mục lớn nên phân trang để giảm lượng entity tải và render trên trình duyệt:

```yaml
app:
  extensions:
    - page:catalog:
        config:
          pagination:
            mode: offset
            limit: 20
```

`limit` là số entity mỗi trang. Chọn giá trị theo độ rộng bảng, tốc độ API và trải nghiệm người dùng. Nếu danh mục rất lớn, kiểm tra khả năng pagination/cursor của phiên bản Catalog backend đang triển khai.

Không tải toàn bộ entity về trình duyệt chỉ để lọc hoặc sắp xếp. Dùng filter được chuyển xuống backend để Catalog xử lý trước khi trả dữ liệu.

### 4.3 Ẩn bộ lọc không dùng

Có thể tắt một số filter mặc định:

```yaml
app:
  extensions:
    - catalog-filter:catalog/lifecycle: false
    - catalog-filter:catalog/tag: false
    - catalog-filter:catalog/processing-status: false
```

Chỉ ẩn filter khi tổ chức đã xác định người dùng không cần tiêu chí đó hoặc có một cách điều hướng khác rõ ràng. Processing Status hữu ích cho quản trị Catalog vì giúp phát hiện entity orphan hoặc processing error; ẩn filter này khỏi trang người dùng không đồng nghĩa bỏ công cụ vận hành dành cho admin.

### 4.4 Cấu hình các filter khác

Một số filter có thể được cấu hình qua extension tương ứng:

- Kind: Component, API, Resource, System, Domain, Group, User...
- Type: phụ thuộc kind và dữ liệu đang có.
- Owner: chỉ owner thực tế đang sở hữu entity hoặc toàn bộ User/Group tùy mode.
- Lifecycle: experimental, production, deprecated hoặc taxonomy của tổ chức.
- Tag: các nhãn đã khai báo trong `metadata.tags`.
- Namespace: namespace của entity.
- Processing Status: normal, orphaned hoặc error theo Catalog UI/provider.

Tên extension và schema config cần được đối chiếu với phiên bản plugin đang cài. Không thêm một khóa config tùy ý vào app-config.yaml nếu extension không công bố khóa đó.

## 5. Tạo custom filter theo metadata của tổ chức

Các filter mặc định đáp ứng phần lớn nhu cầu khám phá. Tuy nhiên, DEVOPS_BACKSTAGE có thể cần tiêu chí riêng, ví dụ:

- Security tier: `gold`, `silver`, `bronze`.
- Criticality: `critical`, `high`, `medium`, `low`.
- Data classification: `public`, `internal`, `confidential`.
- Runtime platform: `kubernetes`, `serverless`, `vm`.
- Compliance scope: `pci`, `sox`, `gdpr`.

Trước khi tạo filter, chọn một field metadata ổn định. Ví dụ security tier được khai báo dưới annotation:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
  title: Payments Service
  annotations:
    company.com/security-tier: gold
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Giá trị `company.com/security-tier` là dữ liệu do tổ chức định nghĩa. Các team cần thống nhất tập giá trị hợp lệ và cách cập nhật để filter không xuất hiện các giá trị gần nghĩa như `Gold`, `tier-1`, `critical` cùng lúc.

### 5.1 Custom filter trên new frontend system

New frontend system dùng `CatalogFilterBlueprint` từ `@backstage/plugin-catalog-react/alpha` để đăng ký filter extension.

Ví dụ tạo extension cho filter Security Tier:

```tsx
import { CatalogFilterBlueprint } from '@backstage/plugin-catalog-react/alpha';

export const securityTierFilter = CatalogFilterBlueprint.make({
  name: 'security-tier',
  params: {
    loader: async () => {
      const { EntitySecurityTierPicker } = await import(
        './EntitySecurityTierPicker'
      );
      return <EntitySecurityTierPicker />;
    },
  },
});
```

Đưa extension vào frontend module:

```tsx
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { securityTierFilter } from './SecurityTierFilter';

export default createFrontendModule({
  pluginId: 'catalog',
  extensions: [securityTierFilter],
});
```

Sau đó đăng ký module trong app features:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import catalogCustomizations from './catalog/catalogCustomizations';

const app = createApp({
  features: [
    // Các feature khác của ứng dụng
    catalogCustomizations,
  ],
});

export default app.createRoot();
```

Blueprint đưa picker vào Catalog filter layout. Component picker đọc giá trị hiện tại, hiển thị option và cập nhật filter context.

### 5.2 Thiết kế filter component và filter model

Một custom filter thường có ba phần:

1. **Filter model:** lưu các giá trị đã chọn và mô tả cách so khớp entity.
2. **Picker component:** hiển thị checkbox, select hoặc search field cho người dùng.
3. **Backend predicate:** chuyển lựa chọn thành query mà Catalog backend hiểu.

Ví dụ filter model cho Security Tier:

```ts
import type { Entity } from '@backstage/catalog-model';
import type { EntityFilter } from '@backstage/plugin-catalog-react';

export class EntitySecurityTierFilter implements EntityFilter {
  constructor(readonly values: string[]) {}

  filterEntity(entity: Entity): boolean {
    const tier =
      entity.metadata.annotations?.['company.com/security-tier'];

    return tier !== undefined && this.values.includes(tier);
  }

  getCatalogQuery() {
    return {
      'metadata.annotations.company.com/security-tier': {
        $in: this.values,
      },
    };
  }

  toQueryValue(): string[] {
    return this.values;
  }
}
```

`filterEntity` thể hiện cách so khớp ở phía frontend khi filter cần đánh giá entity đã tải. `getCatalogQuery` biểu diễn cùng điều kiện để Catalog backend lọc trước khi trả dữ liệu. `toQueryValue` cung cấp dạng giá trị có thể serialize vào query state của filter UI.

Với custom filter có thể biểu diễn bằng field metadata, ưu tiên backend predicate. Lọc cục bộ sau khi tải danh sách có thể làm kết quả phân trang, số lượng entity và export không còn nhất quán nếu chỉ một trang được tải.

### 5.3 Kết nối picker với EntityList context

Picker dùng `useEntityList` để đọc filter đang chọn và cập nhật khi người dùng thao tác. Ví dụ phần xử lý toggle:

```tsx
import { useEntityList } from '@backstage/plugin-catalog-react';

// Đặt phần xử lý này bên trong EntitySecurityTierPicker.
const { filters, updateFilters } = useEntityList<CustomFilters>();
const selectedTiers = filters.securityTiers?.values ?? [];

function toggleTier(tier: string) {
  const nextValues = selectedTiers.includes(tier)
    ? selectedTiers.filter(value => value !== tier)
    : [...selectedTiers, tier];

  updateFilters({
    securityTiers: nextValues.length
      ? new EntitySecurityTierFilter(nextValues)
      : undefined,
  });
}
```

Trong component thực tế, khai báo kiểu filter mở rộng từ `DefaultEntityFilters`:

```ts
import type { DefaultEntityFilters } from '@backstage/plugin-catalog-react';

type CustomFilters = DefaultEntityFilters & {
  securityTiers?: EntitySecurityTierFilter;
};
```

Sau đó dùng `useEntityList<CustomFilters>()` để lấy `filters` và `updateFilters`. Picker có thể dùng checkbox cho các giá trị `gold`, `silver`, `bronze`; cần hiển thị trạng thái đang chọn và cho phép bỏ chọn để xóa điều kiện.

Các chi tiết import/type của filter API có thể thay đổi theo phiên bản `@backstage/plugin-catalog-react`. Kiểm tra type definitions trong phiên bản ứng dụng trước khi hoàn thiện component.

### 5.4 Predicate query và logic kết hợp

Ví dụ người dùng chọn `gold` hoặc `silver`. Filter có thể gửi điều kiện:

```json
{
  "metadata.annotations.company.com/security-tier": {
    "$in": ["gold", "silver"]
  }
}
```

Nếu người dùng đồng thời chọn Kind Component và Lifecycle production, EntityListProvider kết hợp các filter đang hoạt động bằng logic AND:

```json
{
  "$all": [
    { "kind": "Component" },
    { "spec.lifecycle": "production" },
    {
      "metadata.annotations.company.com/security-tier": {
        "$in": ["gold", "silver"]
      }
    }
  ]
}
```

Các predicate có thể lồng `$all`, `$any`, `$not` và toán tử giá trị như `$exists`, `$in`, `$contains`. Ví dụ chỉ hiển thị Component có annotation security tier và không thuộc nhóm thử nghiệm:

```yaml
query:
  $all:
    - kind: Component
    - metadata.annotations.company.com/security-tier:
        $exists: true
    - $not:
        metadata.tags:
          $contains: experimental
```

Đây là ngôn ngữ predicate của Catalog API, không phải cú pháp filter tùy ý trong YAML entity descriptor.

### 5.5 Lưu ý phiên bản getCatalogQuery

Trong các phiên bản mới của `@backstage/plugin-catalog-react`, `EntityFilter` có phương thức `getCatalogQuery()` để biểu diễn backend predicate. `getCatalogFilters()` đã được đánh dấu deprecated trong phiên bản plugin mới hơn; các filter mặc định cũng đã chuyển sang predicate query.

Backend Catalog cần hỗ trợ predicate query (Backstage 1.49 trở lên theo tài liệu phát hành hiện hành). Khi frontend/backend lệch phiên bản hoặc filter custom chỉ triển khai API cũ, query có thể không được áp dụng như mong muốn, đặc biệt với pagination và export.

Nếu app đang dùng phiên bản cũ, đọc tài liệu đúng version và dùng API filter mà package đó hỗ trợ. Không copy class filter từ ví dụ cũ rồi giả định nó sẽ hoạt động y nguyên trong new frontend system mới nhất.

## 6. Tùy chỉnh Catalog page và bảng entity

Ngoài filter, Catalog page có thể được tùy chỉnh để thêm cột phù hợp với nhu cầu vận hành. Ví dụ đội Platform muốn hiển thị security tier, namespace hoặc service criticality ngay trong danh sách.

### 6.1 Tạo custom page trên new frontend system

Khi cần kiểm soát layout, cột và action của bảng, new frontend system cho phép override `page:catalog` extension bằng frontend module.

Ví dụ đăng ký page:

```tsx
import {
  PageBlueprint,
  createFrontendModule,
  createRouteRef,
} from '@backstage/frontend-plugin-api';

const customCatalogPage = PageBlueprint.make({
  params: {
    path: '/catalog',
    routeRef: createRouteRef({
      aliasFor: 'catalog.catalogIndex',
    }),
    loader: async () => {
      const { CustomCatalogPage } = await import('./CustomCatalogPage');
      return <CustomCatalogPage />;
    },
  },
});

export default createFrontendModule({
  pluginId: 'catalog',
  extensions: [customCatalogPage],
});
```

Trong custom page, có thể compose các building block có sẵn thay vì tự viết Catalog API client và toàn bộ filter state:

```tsx
import { CatalogTable } from '@backstage/plugin-catalog';
import {
  EntityListProvider,
  CatalogFilterLayout,
  EntityKindPicker,
  EntityTypePicker,
  EntityOwnerPicker,
  EntityLifecyclePicker,
  EntityTagPicker,
  EntityProcessingStatusPicker,
  EntityNamespacePicker,
  UserListPicker,
} from '@backstage/plugin-catalog-react';

export const CustomCatalogPage = () => (
  <EntityListProvider pagination>
    <CatalogFilterLayout>
      <CatalogFilterLayout.Filters>
        <EntityKindPicker />
        <EntityTypePicker />
        <UserListPicker />
        <EntityOwnerPicker />
        <EntityLifecyclePicker />
        <EntityTagPicker />
        <EntityProcessingStatusPicker />
        <EntityNamespacePicker />
      </CatalogFilterLayout.Filters>

      <CatalogFilterLayout.Content>
        <CatalogTable />
      </CatalogFilterLayout.Content>
    </CatalogFilterLayout>
  </EntityListProvider>
);
```

Có thể thêm header, mô tả, nút hỗ trợ và filter riêng quanh cấu trúc này. Nếu tự dựng toàn bộ page, cần theo dõi Catalog changelog vì page mặc định có thể được bổ sung filter, action hoặc khả năng accessibility theo thời gian.

### 6.2 Thêm cột vào CatalogTable

`CatalogTable` cho phép truyền danh sách cột hoặc một hàm tạo cột theo `EntityListContext`. Có thể giữ các cột mặc định và thêm cột Label:

```tsx
import { CatalogTable } from '@backstage/plugin-catalog';
import type { CatalogTableColumnsFunc } from '@backstage/plugin-catalog';

const columns: CatalogTableColumnsFunc = entityListContext => [
  ...CatalogTable.defaultColumnsFunc(entityListContext),
  CatalogTable.columns.createLabelColumn('security-tier', {
    title: 'Security tier',
    defaultValue: 'Not classified',
  }),
];
```

Sau đó truyền `columns` vào bảng:

```tsx
<CatalogTable columns={columns} />
```

Ví dụ trên dùng `metadata.labels.security-tier`. Nếu dữ liệu của tổ chức đang nằm trong annotation `company.com/security-tier`, hãy tạo custom column đọc annotation hoặc chuẩn hóa metadata sang label theo quy ước. Không khai báo filter dựa trên một field rồi tạo cột dựa trên field khác mà không giải thích mối liên hệ.

Có thể tạo cột tùy theo Kind:

```tsx
const columns: CatalogTableColumnsFunc = context => {
  const defaults = CatalogTable.defaultColumnsFunc(context);

  if (context.filters.kind?.value === 'user') {
    return [
      ...defaults,
      {
        title: 'Email',
        field: 'entity.spec.profile.email',
        render: ({ entity }) =>
          entity.spec?.profile?.email ?? 'Chưa khai báo',
      },
    ];
  }

  return defaults;
};
```

Kiểu `CatalogTableColumnsFunc` nên import từ `@backstage/plugin-catalog`. Ví dụ minh họa cách phân nhánh cột; cần điều chỉnh kiểu `render` theo type definitions của phiên bản Catalog UI.

### 6.3 Cột hiển thị tên và cột định danh

Một bảng có thể hiển thị tên thân thiện cho người dùng, đồng thời vẫn cần một cách truy xuất entity reference kỹ thuật. Ví dụ:

| Nội dung hiển thị | Giá trị |
|---|---|
| Tên thân thiện | Payments Service |
| Entity name | `payments-service` |
| Entity reference | `component:default/payments-service` |

Không dùng `metadata.title` làm giá trị khóa trong dependency, owner, route hoặc API. Nếu muốn thêm cột định danh kỹ thuật, có thể dùng `metadata.name` hoặc entity ref; tên hiển thị vẫn dùng Entity Presentation API.

## 7. Trình bày tên entity thân thiện

### 7.1 metadata.name và metadata.title có vai trò khác nhau

`metadata.name` là tên kỹ thuật của entity, được dùng trong entity reference, URL và quan hệ giữa các entity. `metadata.title` là tên hiển thị tùy chọn, có thể dễ đọc hơn và không bị ràng buộc format nghiêm ngặt như name.

Ví dụ Component:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
  title: Payments Service
  description: Backend xử lý giao dịch thanh toán
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Entity reference vẫn là:

```text
component:default/payments-service
```

`title` chỉ dành cho presentation. Đặt title ngắn, dễ phân biệt và không trùng với tên hiển thị của entity khác. Nếu title không có, UI thường fallback về tên kỹ thuật.

### 7.2 Tên hiển thị cho User và Group

User và Group có thể khai báo display name trong `spec.profile.displayName`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments-team
spec:
  type: team
  profile:
    displayName: Payments Team
    email: payments-team@example.com
  children: []
  members:
    - user:default/alex
```

Với User:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: alex
spec:
  profile:
    displayName: Alex Nguyen
    email: alex@example.com
  memberOf:
    - payments-team
```

Entity Presentation API có thể lấy tên hiển thị từ `metadata.title` và `spec.profile.displayName`, tùy kind và dữ liệu entity. Vì thế, không cần tự ghép `kind + namespace + name` ở mọi component UI.

### 7.3 Dùng EntityDisplayName

Đây là lựa chọn đơn giản khi cần hiển thị entity name trong React component:

```tsx
import { EntityDisplayName } from '@backstage/plugin-catalog-react';

export const OwnerLinkLabel = () => (
  <EntityDisplayName
    entityRef="group:default/payments-team"
  />
);
```

Component nhận entity ref, entity object hoặc compound entity ref; có thể hiển thị icon và tooltip theo presentation đã phân giải. Nếu chỉ cần tên thuần không icon hoặc tooltip, có thể cấu hình props phù hợp như `hideIcon` hoặc `disableTooltip`.

Ưu tiên name column có sẵn của `CatalogTable` hoặc dùng `EntityDisplayName` trong custom render. Nếu custom column chỉ in `entity.metadata.name`, nó sẽ bỏ qua display title đã được Entity Presentation API phân giải.

### 7.4 Dùng useEntityPresentation

Khi cần tự thiết kế layout, hook trả về dữ liệu presentation:

```tsx
import { useEntityPresentation } from '@backstage/plugin-catalog-react';

export const EntityHeading = ({ entityRef }: { entityRef: string }) => {
  const { primaryTitle, secondaryTitle, Icon } =
    useEntityPresentation(entityRef);

  return (
    <div>
      {Icon && <Icon />}
      <span>{primaryTitle}</span>
      {secondaryTitle && <small>{secondaryTitle}</small>}
    </div>
  );
};
```

`primaryTitle` là tên chính để hiển thị; `secondaryTitle` có thể dùng trong tooltip hoặc dòng phụ; `Icon` là icon tương ứng nếu có. Hook đăng ký theo dõi presentation API và snapshot có thể cập nhật khi dữ liệu bổ sung được tải ở background.

### 7.5 Dùng Entity Presentation API trong async code

Trong loader hoặc event handler có thể `await`, dùng `entityPresentationApiRef` để lấy presentation đầy đủ:

```ts
import type { Entity } from '@backstage/catalog-model';
import type { EntityPresentationApi } from '@backstage/plugin-catalog-react';

async function getEntityDisplayName(
  entity: Entity,
  entityPresentationApi: EntityPresentationApi,
): Promise<string> {
  const presentation = await entityPresentationApi
    .forEntity(entity, {
      defaultKind: 'group',
    })
    .promise;

  return presentation.primaryTitle;
}
```

Trong React component, lấy instance bằng `useApi(entityPresentationApiRef)` bên trong component rồi truyền vào helper. Trong loader hoặc service, lấy API từ API registry phù hợp với cấu trúc app. Không gọi hook `useApi` ở cấp module hoặc bên ngoài React component.

Trong hàm đồng bộ như sort comparator hoặc column factory, có thể dùng `entityPresentationSnapshot` làm fallback. Snapshot dùng dữ liệu đã cache; nếu entity chưa được tải, nó có thể chỉ có thông tin rút ra từ entity ref.

Tránh gọi API async bên trong comparator chạy nhiều lần. Nếu cần sort theo display name, chuẩn bị dữ liệu presentation trước rồi mới sắp xếp.

### 7.6 Không dùng humanizeEntityRef cho presentation mới

`humanizeEntityRef` và `humanizeEntity` đã deprecated trong tài liệu Entity Presentation hiện hành. Chúng chỉ rút gọn entity ref, không giải quyết display name từ `metadata.title` hoặc `spec.profile.displayName`.

Thay thế theo ngữ cảnh:

| Nhu cầu | Cách dùng |
|---|---|
| JSX cần render tên entity | `EntityDisplayName` |
| React component cần lấy text | `useEntityPresentation(entity).primaryTitle` |
| Async loader | `entityPresentationApi.forEntity(entity).promise` |
| Comparator/column factory đồng bộ | `entityPresentationSnapshot(...)` |

Quan trọng: entity ref luôn dựa trên `kind`, `namespace` và `metadata.name`. `title` và `displayName` không thay đổi định danh hoặc relation.

## 8. Giữ filter và presentation nhất quán

Filter và display name phục vụ hai nhu cầu khác nhau:

- Filter xác định entity nào được đưa vào kết quả.
- Presentation xác định người dùng nhìn thấy entity đó bằng tên nào.

Ví dụ người dùng tìm `payments-service` bằng Name filter, nhưng bảng hiển thị `Payments Service`. Khi sao chép link hoặc xem dependency, entity ref vẫn dùng `component:default/payments-service`.

Một số quy tắc hữu ích:

1. Dùng `metadata.name` làm định danh ổn định, chữ thường và phù hợp quy tắc entity name.
2. Dùng `metadata.title` để trình bày Component, API, Resource hoặc System khi tên kỹ thuật khó đọc.
3. Dùng `spec.profile.displayName` cho User/Group theo schema tương ứng.
4. Dùng entity reference đầy đủ trong filter Owner, dependency và URL.
5. Chuẩn hóa tag, label, type và lifecycle để filter không có nhiều giá trị trùng nghĩa.
6. Không filter bằng title nếu nghiệp vụ thực sự cần lọc theo identity hoặc field metadata ổn định.
7. Khi custom table column hiển thị entity reference, dùng Entity Presentation API nếu muốn tên thân thiện.

## 9. Catalog API và predicate query

Các filter mặc định và custom filter có thể được chuyển thành query cho Catalog backend. Với query đơn giản, Catalog API hỗ trợ filter theo field; với điều kiện phức tạp, dùng predicate query.

Ví dụ POST /entities/by-query:

```json
{
  "query": {
    "$all": [
      { "kind": "Component" },
      {
        "spec.type": {
          "$in": ["service", "website"]
        }
      },
      {
        "metadata.annotations.company.com/security-tier": {
          "$exists": true
        }
      },
      {
        "$not": {
          "spec.lifecycle": "experimental"
        }
      }
    ]
  },
  "limit": 20
}
```

Endpoint này trả các entity phù hợp với query. Với tập dữ liệu lớn, sử dụng phân trang/cursor theo API thay vì tải hết kết quả về frontend.

Các toán tử thường gặp:

| Toán tử | Ý nghĩa | Ví dụ |
|---|---|---|
| `$all` | Tất cả điều kiện phải đúng (AND) | Kind Component và Lifecycle production |
| `$any` | Ít nhất một điều kiện đúng (OR) | Type service hoặc website |
| `$not` | Phủ định một điều kiện | Không phải Template |
| `$exists` | Field có hoặc không tồn tại | Có security tier |
| `$in` | Giá trị nằm trong danh sách | Tier gold hoặc silver |
| `$contains` | Mảng có phần tử khớp | Tags chứa `payments` |

Trong các phiên bản Catalog hiện hành, EntityListProvider kết hợp predicate của các filter đang hoạt động thành query gửi tới backend. Catalog export và các thành phần dùng EntityList cũng có thể tôn trọng query filter đó nếu implement đúng API.

Không dùng filter frontend để thay thế Catalog API filter trong trường hợp cần phân trang, tổng số kết quả chính xác hoặc export theo tập kết quả đã lọc.

## 10. Kiểm thử Catalog UI customization

### 10.1 Kiểm thử bộ lọc mặc định

- Kind thay đổi thì danh sách Type hiển thị đúng option của kind đó.
- Owner filter trả đúng entity thuộc owner được chọn.
- Lifecycle và Namespace lọc đúng entity.
- Processing Status tìm được entity orphan/error khi quyền cho phép.
- Owned, Starred và All có hành vi đúng theo user context.
- Nhiều filter được kết hợp đúng theo AND/OR.
- Clear filter đưa kết quả về trạng thái dự kiến.
- Query state được khôi phục đúng khi refresh hoặc chia sẻ URL nếu app hỗ trợ.

### 10.2 Kiểm thử custom filter

Với Security Tier:

1. Entity có tier `gold` xuất hiện khi chọn Gold.
2. Entity tier `silver` không xuất hiện nếu chỉ chọn Gold.
3. Chọn Gold và Silver trả về cả hai nhóm nếu filter dùng `$in`.
4. Bỏ chọn toàn bộ tier sẽ loại bỏ điều kiện custom filter.
5. Entity thiếu annotation không xuất hiện khi filter đang yêu cầu tier.
6. Kết hợp Security Tier với Kind/Owner/Lifecycle trả đúng giao của các điều kiện.
7. Pagination và tổng kết quả phản ánh filter backend.
8. Export dùng cùng tập filter khi extension hỗ trợ.

Unit test nên kiểm tra `filterEntity`, `getCatalogQuery` và `toQueryValue`. Integration test cần xác minh query thực sự được Catalog backend xử lý, không chỉ mock picker component.

### 10.3 Kiểm thử entity presentation

- Component có `metadata.title` hiển thị title thay cho name ở vị trí dùng Entity Presentation API.
- Component không có title fallback về metadata.name hoặc entity ref phù hợp.
- Group/User hiển thị `spec.profile.displayName` khi có.
- Entity không có profile displayName vẫn hiển thị được.
- Icon và tooltip không làm mất khả năng truy cập bằng bàn phím hoặc screen reader.
- Entity reference trong URL, relation và API vẫn dùng name kỹ thuật.
- Custom table column không tự in raw ref ở nơi người dùng cần tên thân thiện.

### 10.4 Kiểm thử khả năng truy cập và responsive

- Mọi checkbox/select có label dễ hiểu.
- Filter có thể thao tác bằng bàn phím.
- Trạng thái đang chọn có thể nhận biết mà không chỉ dựa vào màu sắc.
- Bảng có empty state rõ khi không có entity phù hợp.
- Cột dài có cách hiển thị/truncate và tooltip phù hợp.
- Layout filter/table vẫn sử dụng được trên màn hình hẹp.
- Tên entity dài không làm vỡ bảng hoặc che action.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Catalog mở ra danh sách trống | Initial filter là Owned nhưng user chưa có ownership | Chuyển initial list filter sang All hoặc kiểm tra Group membership |
| Type filter không có option | Kind chưa chọn hoặc chưa có entity type tương ứng | Kiểm tra kind và spec.type |
| Owner filter thiếu Group | Group chưa được nạp hoặc đang dùng owners-only | Kiểm tra Group entities và owner picker mode |
| Custom filter không xuất hiện | Blueprint/module chưa đăng ký hoặc plugin ID sai | Kiểm tra CatalogFilterBlueprint, frontend module và app features |
| Custom filter có UI nhưng không lọc | Component chưa gọi updateFilters hoặc filter key/type không khớp | Kiểm tra useEntityList và custom filter model |
| Filter chỉ đúng ở trang hiện tại | Đang lọc cục bộ sau khi tải một page | Implement backend predicate bằng getCatalogQuery |
| Predicate query bị bỏ qua | Catalog backend quá cũ hoặc filter chỉ dùng API deprecated | Kiểm tra phiên bản backend và EntityFilter API |
| Export khác danh sách đang thấy | Custom filter không được biểu diễn thành backend query | Implement query predicate và kiểm tra exporter |
| Cột custom luôn trống | Field path sai hoặc metadata chưa được khai báo | Kiểm tra entity YAML và render |
| Bảng mất cột mặc định | Tạo columns mới mà không gọi default columns | Kết hợp CatalogTable.defaultColumnsFunc |
| Tên entity vẫn là component:default/... | Component tự render raw ref hoặc dùng helper cũ | Dùng EntityDisplayName hoặc useEntityPresentation |
| Title không xuất hiện | Entity chưa có metadata.title hoặc UI không dùng presentation API | Bổ sung title và thay component render |
| Group/User hiển thị name kỹ thuật | Thiếu spec.profile.displayName hoặc UI bỏ qua presentation | Bổ sung profile và dùng Entity Presentation API |
| Query kết quả không ổn định khi phân trang | Filter client-side hoặc sort field thiếu dữ liệu | Chuyển filter xuống backend và xác định giá trị sort |
| Filter không khôi phục sau refresh | Không serialize/restore query value | Kiểm tra toQueryValue và queryParameters |

## 12. Bài thực hành: tùy chỉnh Catalog cho Payments Team

### Bối cảnh

DEVOPS_BACKSTAGE có nhiều Component và API. Đội Platform muốn người dùng dễ tìm service production, nhận biết Security Tier và đọc tên entity thân thiện.

### Phần A — Chuẩn hóa entity metadata

Cập nhật Component mẫu:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
  title: Payments Service
  description: Backend xử lý thanh toán
  tags:
    - payments
    - backend
  labels:
    security-tier: gold
  annotations:
    company.com/security-tier: gold
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Đảm bảo các Component khác dùng cùng taxonomy security tier và owner reference hợp lệ.

### Phần B — Cấu hình Catalog filter

1. Chọn initial Kind là Component.
2. Chọn initial list filter là All nếu ownership chưa hoàn chỉnh.
3. Bật pagination với limit phù hợp.
4. Giữ Owner, Lifecycle, Tag và Namespace filter.
5. Tắt filter không phục vụ persona người dùng nếu đã có quy trình quản trị thay thế.

### Phần C — Tạo Security Tier filter

1. Tạo filter model cho annotation `company.com/security-tier`.
2. Tạo picker với các option Gold, Silver, Bronze.
3. Dùng `useEntityList` để lưu lựa chọn và cập nhật filter context.
4. Implement backend predicate bằng `getCatalogQuery`.
5. Đăng ký `CatalogFilterBlueprint` qua frontend module.
6. Kết hợp filter Security Tier với Kind và Lifecycle.
7. Kiểm tra pagination và export.

### Phần D — Hiển thị tên thân thiện

1. Bổ sung `metadata.title` cho Component.
2. Bổ sung `spec.profile.displayName` cho Group/User.
3. Dùng `EntityDisplayName` tại cột Owner hoặc component liên kết.
4. Dùng `useEntityPresentation` nếu cần bố cục tùy chỉnh.
5. Xác minh entity ref và URL vẫn dùng name kỹ thuật.

### Phần E — Tùy chỉnh bảng

1. Giữ các cột mặc định.
2. Thêm cột Security Tier từ label hoặc annotation đã thống nhất.
3. Thêm cột Email khi Kind là User nếu nghiệp vụ cho phép hiển thị dữ liệu đó.
4. Cấu hình empty state và truncate/tooltip cho dữ liệu dài.
5. Kiểm tra bảng ở màn hình desktop và mobile.

### Kết quả cần xác minh

| Hạng mục | Kết quả mong đợi |
|---|---|
| Initial Kind | Component |
| Initial list filter | All hoặc Owned theo tình trạng dữ liệu |
| Security Tier filter | Lọc chính xác Gold/Silver/Bronze |
| Combined filters | Kind + Lifecycle + Owner + Tier hoạt động cùng nhau |
| Pagination | Không mất entity phù hợp ở trang sau |
| Custom columns | Hiển thị tier và thông tin bổ sung đúng |
| Entity display | Payments Service thay cho payments-service tại vị trí presentation |
| Entity reference | Vẫn là `component:default/payments-service` |
| Accessibility | Picker có label và thao tác bàn phím |

### Tiêu chí hoàn thành

- Phân biệt được new frontend system và old frontend system.
- Cấu hình được default filters và pagination.
- Tạo được custom filter theo metadata ổn định.
- Custom filter có backend predicate khi cần pagination.
- Bảng giữ cột mặc định và có thể thêm cột mới.
- Entity name hiển thị qua Entity Presentation API.
- Entity reference không bị thay bằng title.
- Có unit/integration tests cho filter và presentation.
- Không dùng filter UI như cơ chế authorization.

### Câu hỏi tự kiểm tra

1. Vì sao Catalog mới triển khai có thể mở ra danh sách Owned trống?
2. Filter Kind ảnh hưởng đến danh sách Type như thế nào?
3. Khác biệt giữa lọc cục bộ và backend predicate là gì?
4. Vì sao `getCatalogQuery` phù hợp hơn với danh mục lớn và phân trang?
5. Khi nào dùng `CatalogFilterBlueprint`?
6. Vì sao phải giữ `CatalogTable.defaultColumnsFunc` khi thêm cột?
7. `metadata.title` khác `metadata.name` như thế nào?
8. `spec.profile.displayName` thường hữu ích cho những kind nào?
9. Vì sao `EntityDisplayName` tốt hơn việc tự in entity ref?
10. Tại sao thay đổi display name không được làm thay đổi entity reference?

## 13. Tài liệu tham khảo

- [Backstage — Catalog Customization](https://backstage.io/docs/features/software-catalog/catalog-customization/)
- [Backstage — Entity Presentation](https://backstage.io/docs/features/software-catalog/entity-presentation/)
- [Backstage — Filtering the Catalog](https://backstage.io/docs/getting-started/filter-catalog/)
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
- [Backstage — Catalog Customization (Old Frontend System)](https://backstage.io/docs/features/software-catalog/catalog-customization--old/)
- [Backstage — Release v1.56.0](https://backstage.io/docs/releases/v1.56.0/)

> **Lưu ý phiên bản:** `CatalogFilterBlueprint` nằm trong API alpha của `@backstage/plugin-catalog-react`; filter predicate và Entity Presentation API phụ thuộc phiên bản frontend/backend. Các ví dụ new frontend system phản ánh tài liệu Backstage hiện hành; ứng dụng dùng old frontend system cần theo guide tương ứng. Bài này tập trung vào cấu hình và triển khai UI customization; chưa thực hiện vòng Content QA chuyên môn.

