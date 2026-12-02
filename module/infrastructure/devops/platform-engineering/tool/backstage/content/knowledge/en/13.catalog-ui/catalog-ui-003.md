# Tổ chức tab, card và nội dung theo loại entity

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích cấu trúc của Catalog index page và entity page trong Backstage.
- Phân biệt tab, tab group, entity card, entity content và entity context menu.
- Tổ chức nội dung riêng cho Component, API, System, Domain, Resource, User, Group và Template.
- Dùng entity predicate filter để chỉ hiển thị extension phù hợp với từng loại entity.
- Sắp xếp nhóm tab, đổi tên, gắn icon và bố trí card theo mức độ ưu tiên.
- Tạo entity card/content extension trong frontend system mới.
- Đọc và tùy chỉnh `EntitySwitch`/`EntityLayout` trong ứng dụng legacy.
- Thiết kế trang Catalog dễ quét, nhất quán và hữu ích cho quy trình phát triển, vận hành và tự phục vụ.

## 1. Catalog có hai cấp giao diện

Software Catalog không chỉ là bảng liệt kê phần mềm. Người dùng thường bắt đầu từ danh sách để tìm đúng entity, sau đó mở entity page để xem thông tin và thực hiện công việc liên quan.

| Cấp giao diện | Câu hỏi người dùng cần trả lời | Thành phần thường gặp |
| --- | --- | --- |
| **Catalog index page** | Có những phần mềm/tài nguyên nào? Tôi tìm đúng dịch vụ bằng cách nào? | Search, filter, bảng entity, cột, row actions, pagination |
| **Entity page** | Entity này là gì, ai sở hữu, liên quan tới gì và tôi có thể làm gì tiếp theo? | Header, tab, tab group, card, nội dung plugin, context menu |

Ví dụ, kỹ sư tìm `checkout-api` trong Catalog index page. Khi mở entity, họ cần biết owner, repository, API contract, trạng thái triển khai, tài liệu TechDocs và các dependency. Các nội dung này nên được chia thành những vùng dễ tìm thay vì dồn tất cả vào một trang dài.

Entity page thay đổi theo loại entity. Component là một phần mềm có thể build/deploy; API mô tả hợp đồng; System gom các thành phần hợp tác; Domain gom các System theo một lĩnh vực; Group và User mô tả tổ chức; Resource đại diện cho tài nguyên hạ tầng; Template mô tả quy trình tạo phần mềm. Một bố cục chung có thể giữ cách điều hướng nhất quán, nhưng nội dung cần phù hợp với ý nghĩa của từng loại.

## 2. Phân biệt tab, group, card và content

Các thuật ngữ này có liên quan nhưng không đồng nghĩa:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Entity page** | Khung trang hiển thị một entity | Trang `component:default/checkout-api` |
| **Tab** | Một vùng nội dung có route riêng trong entity page | Overview, Deployment, Docs |
| **Tab group** | Nhóm các tab có chủ đề gần nhau; có thể hiển thị như một mục điều hướng | Operations chứa Deployments và Kubernetes |
| **Entity content** | Nội dung dạng trang/tab do Catalog hoặc plugin cung cấp | API definition, Kubernetes resources, TechDocs |
| **Entity card** | Một khối thông tin ngắn đặt trong layout của entity page | About, Links, Health, Recent builds |
| **Entity context menu item** | Hành động ở menu ngữ cảnh của entity | Mở repository, tạo ticket, chạy một thao tác |

Một tab có thể chứa nhiều card. Một entity card thường tóm tắt thông tin hoặc cung cấp hành động nhanh; entity content phù hợp với chức năng cần nhiều không gian như biểu đồ, bảng dependency hoặc lịch sử deployment.

~~~mermaid
flowchart TD
    E[Entity Page] --> H[Entity Header]
    E --> N[Tabs / Tab Groups]
    N --> O[Overview]
    N --> R[Operations]
    N --> D[Documentation]
    O --> C1[About Card]
    O --> C2[Links Card]
    O --> C3[Ownership Card]
    R --> T1[Deployment Content]
    R --> T2[Kubernetes Content]
    D --> T3[TechDocs Content]
    E --> M[Entity Context Menu]
~~~

## 3. Chọn nội dung theo loại entity

Trước khi cấu hình tab và card, hãy xác định thông tin nào có ý nghĩa với từng kind. Không nên gắn một card triển khai vào mọi entity chỉ vì plugin có thể render card đó.

| Entity kind | Nội dung nên ưu tiên | Ví dụ tab/card |
| --- | --- | --- |
| **Component** | Mô tả dịch vụ, owner, repository, API, quan hệ, vận hành | Overview, About, Links, Dependencies, Deployments, Kubernetes, TechDocs |
| **API** | Contract, version, provider, consumer và Component liên quan | Definition, Implementations, Consuming Components |
| **System** | Các Component, API và Resource hợp thành System | Overview, Components, APIs, Resources, Ownership |
| **Domain** | Mục đích nghiệp vụ, owner và các System thuộc Domain | Overview, Systems, Documentation |
| **Resource** | Loại tài nguyên, hạ tầng liên quan, Component sử dụng | Overview, Consumed By, Infrastructure Details |
| **Group** | Hồ sơ nhóm, thành viên và phần mềm nhóm sở hữu | Profile, Members, Owned Entities |
| **User** | Hồ sơ người dùng, nhóm tham gia và phần mềm được sở hữu | Profile, Groups, Ownership |
| **Template** | Mô tả template, input, quy trình tạo và quyền sử dụng | Overview, Template Details, Usage |

Một nguyên tắc hữu ích là đưa câu trả lời thường dùng lên Overview. Thông tin chuyên sâu hoặc có thao tác riêng nên nằm trong tab chuyên biệt. Ví dụ, trạng thái deployment mới nhất có thể là một card nhỏ ở Overview; lịch sử deployment, logs và rollback controls phù hợp với tab Operations.

## 4. Trang Catalog index: giúp người dùng tìm đúng entity

Catalog index page mặc định có các bộ lọc như kind, type, owner, lifecycle, tag, namespace và processing status. Với Component, các cột thường hiển thị Name, System, Owner, Type, Lifecycle, Description, Tags và Actions.

Ví dụ cấu hình initial filters trong frontend system mới:

~~~yaml
app:
  extensions:
    - catalog-filter:catalog/kind:
        config:
          initialFilter: component
    - catalog-filter:catalog/list:
        config:
          initialFilter: all
    - page:catalog:
        config:
          pagination:
            mode: offset
            limit: 20
~~~

`initialFilter: component` giúp người dùng bắt đầu với Component; `all` hiển thị entity thuộc phạm vi quyền truy cập thay vì chỉ entity họ sở hữu. Hãy chọn giá trị mặc định phù hợp với công việc phổ biến của tổ chức.

Có thể tắt filter mặc định không còn hữu ích:

~~~yaml
app:
  extensions:
    - catalog-filter:catalog/lifecycle: false
    - catalog-filter:catalog/tag: false
    - catalog-filter:catalog/processing-status: false
~~~

Chỉ nên bỏ filter khi dữ liệu hoặc quy trình của portal không dùng đến nó. Ví dụ, nếu nhóm vận hành thường xuyên xử lý entity có processing error, filter Processing Status có giá trị chẩn đoán.

### 4.1. Khi nào cần tùy chỉnh cột và action?

Nếu người dùng thường tìm dịch vụ theo System, Owner hoặc Lifecycle, hãy ưu tiên các cột đó. Nếu họ cần xem deployment state ngay từ danh sách, có thể bổ sung cột qua custom Catalog page hoặc extension phù hợp.

Trong frontend system mới, tùy chỉnh sâu columns, row actions và table options được thực hiện bằng cách override `page:catalog` qua frontend module. Trang tùy chỉnh có thể ghép `EntityListProvider`, `CatalogFilterLayout`, các picker và `CatalogTable`.

~~~tsx
import {
  PageBlueprint,
  createFrontendModule,
  createRouteRef,
} from '@backstage/frontend-plugin-api';

const customCatalogPage = PageBlueprint.make({
  params: {
    path: '/catalog',
    routeRef: createRouteRef({ aliasFor: 'catalog.catalogIndex' }),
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
~~~

Đây là khung override route. `CustomCatalogPage` sẽ chứa phần table, filter, columns và actions theo nhu cầu của ứng dụng. Khi tự dựng lại Catalog index page, cần theo dõi thay đổi của Catalog plugin để không bị lệch hành vi mặc định sau khi nâng cấp.

## 5. Entity predicate filter: quyết định extension xuất hiện ở đâu

Trong frontend system mới, nhiều entity content và entity card extension hỗ trợ thuộc tính `filter`. Filter quyết định extension có được gắn vào entity page hiện tại hay không.

Một entity predicate query là biểu thức JSON/YAML tối giản. Các key dùng đường dẫn đầy đủ trong entity, ví dụ `kind`, `spec.type`, `metadata.namespace` hoặc `metadata.annotations.<key>`.

Filter cơ bản:

~~~yaml
filter:
  kind: component
  spec.type: service
~~~

Điều kiện trên chỉ khớp Component có `spec.type` là `service`.

Dùng `$in` khi một extension phục vụ nhiều loại:

~~~yaml
filter:
  kind: component
  spec.type:
    $in: [service, website]
~~~

Dùng `$all` và `$any` để kết hợp logic:

~~~yaml
filter:
  $all:
    - kind: component
    - $any:
        - spec.type: service
        - spec.type: website
~~~

Một filter khác có thể kiểm tra annotation:

~~~yaml
filter:
  kind: component
  metadata.annotations.backstage.io/kubernetes-id:
    $exists: true
~~~

Các toán tử thường dùng:

| Toán tử | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `$all` | Mọi biểu thức con đều phải đúng | kind là component và type là service |
| `$any` | Chỉ cần một biểu thức con đúng | service hoặc website |
| `$not` | Đảo kết quả biểu thức | Mọi kind trừ template |
| `$exists` | Kiểm tra trường có tồn tại | Có annotation Kubernetes |
| `$in` | Giá trị thuộc danh sách | type thuộc service/website |
| `$contains` | Mảng chứa phần tử khớp biểu thức | relations có targetRef phù hợp |

Trong cấu hình, filter dùng entity predicate query. Khi định nghĩa extension bằng code, có thể dùng predicate function hoặc query. Nên ưu tiên filter ngắn, thể hiện rõ điều kiện nghiệp vụ và có thể kiểm thử.

### 5.1. Ví dụ: chỉ hiển thị Kubernetes cho Component có annotation

~~~yaml
app:
  extensions:
    - entity-content:kubernetes/kubernetes:
        config:
          group: operations
          filter:
            kind: component
            metadata.annotations.backstage.io/kubernetes-id:
              $exists: true
~~~

Nhờ filter, tab Kubernetes chỉ xuất hiện với Component đã khai báo annotation định danh Kubernetes. Entity không dùng Kubernetes sẽ không có một tab trống hoặc lỗi không cần thiết.

## 6. Sắp xếp tab group trong frontend system mới

Frontend system mới là mặc định trong các Backstage app mới. Entity page được cấu hình qua extension `page:catalog/entity` trong `app-config.yaml`.

Ví dụ tổ chức Overview, Operations và Documentation:

~~~yaml
app:
  extensions:
    - page:catalog/entity:
        config:
          showNavItemIcons: true
          defaultContentOrder: title
          groups:
            - overview:
                title: Tổng quan
                icon: dashboard
            - operations:
                title: Vận hành
                icon: verified
            - documentation:
                title: Tài liệu
                icon: description

    - entity-content:catalog/overview:
        config:
          group: overview

    - entity-content:kubernetes/kubernetes:
        config:
          group: operations

    - entity-content:techdocs/reader:
        config:
          group: documentation
~~~

`groups` là danh sách có thứ tự. Khi khai báo danh sách group tùy chỉnh, danh sách đó thay thế các group mặc định; cần khai báo lại các group muốn giữ. `groups: []` tắt toàn bộ group mặc định. Một group chỉ có một tab có thể được hiển thị như tab thông thường.

### 6.1. Thứ tự nội dung trong group

Mặc định, content item trong group được sắp xếp theo title không phân biệt chữ hoa/thường. `defaultContentOrder` hỗ trợ:

- `title`: sắp xếp theo tiêu đề; đây là mặc định.
- `natural`: giữ thứ tự discovery/registration tự nhiên của extension.

Có thể override theo từng group:

~~~yaml
app:
  extensions:
    - page:catalog/entity:
        config:
          defaultContentOrder: title
          groups:
            - operations:
                title: Vận hành
                contentOrder: natural
~~~

Lựa chọn `natural` phù hợp khi thứ tự các tab phản ánh quy trình làm việc, ví dụ Deployments trước Kubernetes rồi mới tới Logs. Những tab không thuộc group vẫn giữ thứ tự tự nhiên.

### 6.2. Di chuyển tab hoặc bỏ group

Một entity content extension có thể khai báo group mặc định trong code. Cấu hình ứng dụng có thể override group đó:

~~~yaml
app:
  extensions:
    - entity-content:example/deployment-history:
        config:
          group: operations

    - entity-content:example/raw-metadata:
        config:
          group: false
~~~

`group: false` đặt tab ở trạng thái độc lập, không gắn vào group. Có thể dùng `aliases` để đổi tên hoặc hợp nhất group mà không cần sửa từng extension:

~~~yaml
app:
  extensions:
    - page:catalog/entity:
        config:
          groups:
            - develop:
                title: Phát triển
                aliases:
                  - development
~~~

Extension đang khai báo group ID `development` sẽ được đưa vào group `develop`.

### 6.3. Icon cho tab và group

Có thể khai báo icon cho group hoặc entity content. Để icon hiển thị:

- Entity page phải bật `showNavItemIcons: true`.
- Icon ID phải có trong icon bundles được ứng dụng cài đặt/đăng ký.
- Các icon được resolve qua `IconsApi`.

Không nên dùng icon chỉ để trang trí. Chọn biểu tượng giúp người dùng nhận ra nhóm chức năng, ví dụ vận hành, chất lượng hoặc tài liệu.

## 7. Gắn card theo loại entity

Entity card là khối thông tin nhỏ trên entity page. Với frontend system mới, `EntityCardBlueprint` cho phép plugin tạo card và đặt filter theo entity.

Ví dụ card thông tin triển khai chỉ xuất hiện trên Component:

~~~tsx
import React from 'react';
import { EntityCardBlueprint } from '@backstage/plugin-catalog-react/alpha';

export const deploymentHealthCard = EntityCardBlueprint.make({
  name: 'deployment-health',
  params: {
    filter: 'kind:component',
    type: 'peek',
    loader: async () => {
      const { DeploymentHealthCard } = await import('./DeploymentHealthCard');
      return <DeploymentHealthCard />;
    },
  },
});
~~~

Có thể giới hạn thêm theo loại Component hoặc annotation. Ví dụ filter chỉ áp dụng cho Component có type service và đã khai báo Kubernetes ID:

~~~yaml
filter:
  kind: component
  spec.type: service
  metadata.annotations.backstage.io/kubernetes-id:
    $exists: true
~~~

### 7.1. Ba loại card: info, peek và full

Trong các phiên bản hỗ trợ card layout mới, entity card có ba loại:

| Loại card | Vị trí trong layout mặc định | Nội dung phù hợp |
| --- | --- | --- |
| `info` | Vùng cố định bên phải | Metadata quan trọng, owner, links, hành động thường dùng |
| `peek` | Phía trên vùng nội dung chính | Thông tin nhanh như health, deployment gần nhất, build status |
| `full` | Vùng nội dung chính, dưới peek cards | Card giàu thông tin, biểu đồ hoặc bảng tóm tắt |

Ví dụ đổi About card thành `info`:

~~~yaml
app:
  extensions:
    - entity-card:catalog/about:
        config:
          type: info
~~~

Nếu không khai báo `type`, card giữ cách render mặc định của layout. Có thể đặt type khi tạo extension hoặc override qua app config.

Chọn card type theo mức độ ưu tiên và lượng thông tin. Một card `peek` nên trả lời được một câu hỏi trong nháy mắt; nội dung dài, có nhiều bộ lọc hoặc thao tác chuyên sâu nên ở tab riêng.

### 7.2. Bố cục Overview gợi ý cho Component

Với một backend service, Overview có thể sắp xếp như sau:

~~~text
+--------------------------------------------------------------+
| Component: checkout-api          Owner: team-checkout         |
+-----------------------------+--------------------------------+
| INFO                        | PEEK                           |
| About / Lifecycle / Links    | Health / Latest Deployment     |
| Repository / API references | Build status / Alerts          |
+-----------------------------+--------------------------------+
| FULL: Dependencies / Subcomponents / Recent activity          |
+--------------------------------------------------------------+
~~~

Thông tin nhận diện và owner nên dễ thấy. Health/deployment là tín hiệu vận hành có giá trị cao nên có thể đặt ở vùng peek. Danh sách dependency hoặc lịch sử hoạt động dài hơn phù hợp với vùng full hoặc tab riêng.

## 8. Tạo entity content extension cho tab riêng

Khi một plugin cần cung cấp một trang nội dung trên entity page, dùng `EntityContentBlueprint`. Extension có thể khai báo:

- `defaultPath`: route con của entity page.
- `defaultTitle`: tiêu đề tab.
- `defaultGroup`: group ID mặc định.
- `filter`: loại entity được hỗ trợ.
- `loader`: tải component hiển thị nội dung.

Ví dụ tab Deployment cho Component:

~~~tsx
import React from 'react';
import { EntityContentBlueprint } from '@backstage/plugin-catalog-react/alpha';

export const deploymentContent = EntityContentBlueprint.make({
  name: 'deployment',
  params: {
    defaultPath: '/deployments',
    defaultTitle: 'Deployments',
    defaultGroup: 'operations',
    filter: 'kind:component',
    loader: async () => {
      const { DeploymentContent } = await import('./DeploymentContent');
      return <DeploymentContent />;
    },
  },
});
~~~

Đăng ký extension trong frontend module:

~~~tsx
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { deploymentContent } from './deploymentContent';

export default createFrontendModule({
  pluginId: 'deployment',
  extensions: [deploymentContent],
});
~~~

Entity content là nội dung trang được render bên trong entity page đã có router. Không cần tự thêm một page router thứ hai cho tab này. Nếu component phụ thuộc API hoặc context của plugin, hãy giữ logic đó trong component nội dung và để extension chịu trách nhiệm gắn nó vào Catalog.

### 8.1. Một plugin, nhiều kind

Plugin có thể cung cấp nhiều extension với filter riêng:

~~~tsx
export const apiDefinitionContent = EntityContentBlueprint.make({
  name: 'definition',
  params: {
    defaultPath: '/definition',
    defaultTitle: 'Definition',
    defaultGroup: 'overview',
    filter: 'kind:api',
    loader: async () => {
      const { ApiDefinitionContent } = await import('./ApiDefinitionContent');
      return <ApiDefinitionContent />;
    },
  },
});

export const componentConsumersContent = EntityContentBlueprint.make({
  name: 'consumers',
  params: {
    defaultPath: '/consumers',
    defaultTitle: 'Consumers',
    defaultGroup: 'overview',
    filter: 'kind:component',
    loader: async () => {
      const { ComponentConsumersContent } = await import(
        './ComponentConsumersContent'
      );
      return <ComponentConsumersContent />;
    },
  },
});
~~~

API Definition chỉ xuất hiện trên API entity; Consumers chỉ xuất hiện trên Component. Điều này giữ trang gọn và tránh nội dung không liên quan.

## 9. Custom layout cho tab chứa nhiều card

Layout mặc định phù hợp với nhiều ứng dụng. Khi một nhóm entity cần cấu trúc riêng, frontend system mới có `EntityContentLayoutBlueprint` trong `@backstage/plugin-catalog-react/alpha`.

Custom layout nhận danh sách card, mỗi card có:

- `element`: React element được render.
- `type`: `info`, `peek`, `full` hoặc không khai báo.

Ví dụ chiến lược bố cục:

1. Tạo vùng bên phải cho `info` cards.
2. Đặt `peek` cards ở đầu vùng nội dung chính.
3. Đặt `full` cards phía dưới.
4. Điều chỉnh responsive layout cho màn hình hẹp.

Custom layout có thể được giới hạn theo kind, ví dụ chỉ áp dụng cho Template hoặc Component. Chỉ nên tạo layout riêng khi cấu trúc mặc định không diễn đạt được nhu cầu. Nếu chỉ cần di chuyển một card, hãy đổi type hoặc group trước.

Lưu ý phiên bản: các loại card `info`/`peek`/`full` và `EntityContentLayoutBlueprint` được giới thiệu trong dòng phát hành có `@backstage/plugin-catalog` 1.28. Hãy xác nhận package của ứng dụng hỗ trợ API này; các export trong `/alpha` có thể thay đổi trước khi ổn định.

## 10. Tổ chức entity page theo kind trong frontend system legacy

Các ứng dụng dùng frontend system cũ thường xây dựng entity page trong `packages/app/src/components/catalog/EntityPage.tsx`. Cách phổ biến là dùng `EntitySwitch` để chọn page theo kind, sau đó dùng `EntityLayout` để khai báo tab bằng `EntityLayout.Route`.

Ví dụ rút gọn:

~~~tsx
import {
  EntityLayout,
  EntitySwitch,
  isKind,
} from '@backstage/plugin-catalog';
import Grid from '@material-ui/core/Grid';
import {
  EntityAboutCard,
  EntityLinksCard,
  EntityHasComponentsCard,
  EntityHasResourcesCard,
  EntityHasApisCard,
} from '@backstage/plugin-catalog';

const componentPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <Grid container spacing={3}>
        <Grid item md={6}>
          <EntityAboutCard />
        </Grid>
        <Grid item md={6}>
          <EntityLinksCard />
        </Grid>
      </Grid>
    </EntityLayout.Route>
    <EntityLayout.Route path="/dependencies" title="Dependencies">
      <Grid container spacing={3}>
        <Grid item md={6}>
          <EntityHasComponentsCard />
        </Grid>
        <Grid item md={6}>
          <EntityHasResourcesCard />
        </Grid>
      </Grid>
    </EntityLayout.Route>
  </EntityLayout>
);

const systemPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <Grid container spacing={3}>
        <Grid item md={6}>
          <EntityAboutCard />
        </Grid>
        <Grid item md={6}>
          <EntityHasComponentsCard />
        </Grid>
        <Grid item md={6}>
          <EntityHasApisCard />
        </Grid>
        <Grid item md={6}>
          <EntityHasResourcesCard />
        </Grid>
      </Grid>
    </EntityLayout.Route>
  </EntityLayout>
);

export const entityPage = (
  <EntitySwitch>
    <EntitySwitch.Case if={isKind('component')} children={componentPage} />
    <EntitySwitch.Case if={isKind('system')} children={systemPage} />
    <EntitySwitch.Case>{defaultEntityPage}</EntitySwitch.Case>
  </EntitySwitch>
);
~~~

`EntitySwitch` chọn layout theo kind; `EntityLayout.Route` tạo tab và route con; Grid quyết định cách bố trí card. Có thể thêm các nhánh `api`, `domain`, `resource`, `group`, `user` hoặc `template` khi cần.

Trong legacy frontend system, các plugin thường cung cấp component card để import trực tiếp vào `EntityPage.tsx`. Đây là cách mở rộng phổ biến của ứng dụng cũ. Với frontend system mới, ưu tiên các blueprint như `EntityCardBlueprint` và `EntityContentBlueprint` thay vì chuyển đổi extension mới bằng compatibility converter.

## 11. Thiết kế nội dung theo hành trình người dùng

Một entity page hữu ích nên hỗ trợ các câu hỏi theo thứ tự:

1. **Nhận diện:** Entity này là gì? Mô tả, kind, type và lifecycle ra sao?
2. **Trách nhiệm:** Ai sở hữu và chịu trách nhiệm vận hành?
3. **Kết nối:** Repository, API, System, dependency và Resource liên quan là gì?
4. **Tình trạng:** Health, build, deployment hoặc processing status hiện tại ra sao?
5. **Tài liệu:** Tôi cần đọc hướng dẫn nào để phát triển hoặc xử lý sự cố?
6. **Hành động:** Tôi có thể tạo, cập nhật, triển khai hoặc yêu cầu hỗ trợ ở đâu?

Từ các câu hỏi này, có thể thiết kế một cấu trúc nhất quán:

| Group | Nội dung thường đặt |
| --- | --- |
| Overview | About, Owner, Links, Relations, API summary |
| Development | Repository, API definition, source metadata, templates |
| Operations | Deployments, Kubernetes, health, alerts, dependencies |
| Documentation | TechDocs, runbooks, architecture documents |
| Governance | Ownership, lifecycle, compliance, security posture |

Không phải entity nào cũng cần đủ các group. API có thể ưu tiên Definition và Consumers; Group ưu tiên Members và Ownership; Template ưu tiên Inputs và Usage. Filter giúp chỉ gắn những extension phù hợp.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Mọi kind đều có cùng card | Nhiều vùng trống hoặc thông tin không liên quan | Dùng filter theo kind/type |
| Đưa quá nhiều card lên Overview | Người dùng phải cuộn lâu mới thấy thông tin quan trọng | Ưu tiên info/peek; chuyển nội dung sâu sang tab |
| Group có tên không nhất quán giữa plugin | Tab bị phân tán hoặc xuất hiện thành tab riêng | Thống nhất group ID và dùng aliases khi đổi tên |
| Không khai báo thứ tự group | Điều hướng khó dự đoán | Khai báo `groups` theo thứ tự hành trình |
| Đổi `groups` nhưng quên group mặc định | Một số tab biến mất khỏi nhóm cũ | Nhớ danh sách tùy chỉnh thay thế mặc định |
| Filter quá rộng | Card lỗi hoặc tab trống trên entity không hỗ trợ | Kiểm tra kind, type và annotation |
| Filter quá hẹp | Nội dung cần thiết không xuất hiện | Kiểm tra dữ liệu entity và predicate |
| Dùng card cho nội dung rất dài | Card khó đọc, trang Overview nặng | Dùng entity content/tab riêng |
| Dùng tab cho một chỉ số ngắn | Người dùng phải mở nhiều trang để xem trạng thái | Dùng peek card |
| Dùng icon không có trong bundle | Icon không hiển thị | Kiểm tra IconsApi và icon bundles |
| Copy nguyên Catalog page để tùy chỉnh nhỏ | Dễ lệch khỏi thay đổi của plugin | Override tối thiểu và theo dõi changelog |
| Dùng API /alpha mà không kiểm tra version | Build hỏng khi nâng cấp | Đối chiếu phiên bản và changelog |

## 13. Quy trình triển khai

### Bước 1 — Liệt kê kind và thông tin người dùng cần

Lập bảng các kind trong Catalog và câu hỏi quan trọng cho từng loại. Xác định thông tin nào là metadata chung, thông tin nào do plugin khác cung cấp.

### Bước 2 — Phác thảo group và tab

Chọn các nhóm Overview, Development, Operations, Documentation hoặc Governance theo hành trình thực tế. Đặt ID ổn định, title dễ hiểu và thứ tự ưu tiên.

### Bước 3 — Chọn card hay content

- Card cho dữ liệu ngắn, trạng thái nhanh hoặc hành động thường dùng.
- Tab/content cho quy trình nhiều bước, bảng lớn, biểu đồ hoặc tài liệu chuyên sâu.
- Context menu cho hành động gắn với entity.

### Bước 4 — Đặt filter theo entity

Dùng `kind`, `spec.type`, annotation hoặc các thuộc tính khác để giới hạn extension. Thử với entity có và không có dữ liệu tương ứng.

### Bước 5 — Cấu hình thứ tự và bố cục

Đặt group order, `defaultContentOrder`, icon và card type. Chỉ thêm custom layout khi bố cục mặc định không đáp ứng được.

### Bước 6 — Kiểm tra responsive và dữ liệu trống

Xem trang ở màn hình rộng và hẹp; kiểm tra trạng thái loading, lỗi API, entity thiếu annotation và entity không có relation. Tránh để card trống không có giải thích.

### Bước 7 — Kiểm tra quyền và hành động

Ẩn/hiện hành động theo permission phù hợp, nhưng backend vẫn phải enforcement. Đảm bảo card không làm lộ thông tin nhạy cảm chỉ vì entity page có thể render nó.

## 14. Bài tập thực hành

### Bài tập A — Thiết kế entity page cho Component

Một tổ chức có hàng trăm backend service. Mỗi Component có `owner`, `system`, `lifecycle`, Git repository, API reference và Kubernetes annotation.

Yêu cầu:

1. Chọn các card nên xuất hiện trên Overview.
2. Chọn nội dung nên nằm trong Operations và Documentation.
3. Viết filter chỉ hiển thị Kubernetes content khi annotation tồn tại.
4. Quyết định card nào là `info`, `peek` hoặc `full`.
5. Giải thích thông tin nào nên được đưa lên đầu trang để owner dễ xử lý.

### Bài tập B — Tổ chức tab cho nhiều kind

Portal có Component, API, System, Group và User. Hãy lập ma trận tab/card cho từng kind:

1. Component có Deployments và Dependencies.
2. API có Definition và Consuming Components.
3. System có Components, APIs và Resources.
4. Group có Members và Ownership.
5. User có Profile và Owned Entities.

Yêu cầu viết ít nhất ba entity predicate filters và xác định group nào được chia sẻ giữa các kind.

### Bài tập C — Cấu hình group và thứ tự

Tạo `app-config.yaml` để có ba group:

- Overview đứng đầu.
- Operations đứng thứ hai và dùng thứ tự tự nhiên.
- Documentation đứng thứ ba.

Bật icon cho tab/group. Chuyển Kubernetes content vào Operations và bỏ group cho một tab Debug riêng.

### Bài tập D — Chuyển một tab legacy sang frontend system mới

Một ứng dụng legacy đang khai báo:

~~~tsx
<EntityLayout.Route path="/deployments" title="Deployments">
  <DeploymentHistoryCard />
</EntityLayout.Route>
~~~

Yêu cầu:

1. Chuyển nội dung thành `EntityContentBlueprint`.
2. Chỉ hiển thị với Component.
3. Đặt tab vào group Operations.
4. Khai báo default path và title.
5. Giải thích vì sao không cần tạo page router thứ hai cho entity content.

## 15. Ghi nhớ

Entity page là nơi Catalog biến metadata thành trải nghiệm làm việc theo ngữ cảnh. **Tab/group** tổ chức các luồng nội dung; **card** tóm tắt thông tin quan trọng; **entity content** cung cấp trang chức năng chuyên sâu; **filter** bảo đảm từng extension chỉ xuất hiện với entity phù hợp.

Với frontend system mới, hãy dùng `page:catalog/entity`, `EntityCardBlueprint` và `EntityContentBlueprint` để cấu hình group, card và nội dung. Với ứng dụng legacy, `EntitySwitch` và `EntityLayout.Route` vẫn là mô hình quen thuộc. Dù dùng hệ thống nào, hãy bắt đầu từ kind và câu hỏi của người dùng, sau đó mới quyết định tab, card và vị trí hiển thị.

## Tài liệu chính thức để đối chiếu

- [Catalog Customization](https://backstage.io/docs/features/software-catalog/catalog-customization/)
- [Viewing the Catalog](https://backstage.io/docs/getting-started/viewing-catalog/)
- [Common Extension Blueprints](https://backstage.io/docs/frontend-system/building-plugins/common-extension-blueprints/)
- [EntityLayout API Reference](https://backstage.io/api/stable/functions/_backstage_plugin-catalog.index.EntityLayout.html)
- [Backstage v1.37 Release Notes](https://backstage.io/docs/releases/v1.37.0-changelog/)
