# Hiển thị catalog graph và các phụ thuộc liên quan

## 1. Catalog Graph giải quyết vấn đề gì?

Một trang Catalog cho biết service nào tồn tại, ai sở hữu và metadata của nó. Nhưng khi hệ thống có nhiều Component, API, Resource và System, người phát triển còn cần hiểu **các thành phần liên kết với nhau như thế nào**. Một service phụ thuộc database nào? Website gọi API nào? Nếu một Resource gặp sự cố, những Component nào có thể bị ảnh hưởng? Một nhóm đang sở hữu những phần mềm nào?

**Catalog Graph** biểu diễn các entity của Backstage dưới dạng các nút (nodes) và các quan hệ (relations) dưới dạng các cạnh (edges). Nhờ đó, người dùng có thể quan sát ownership, cấu trúc System, API exposure và dependency giữa các phần mềm trong một góc nhìn trực quan.

Trong module **DEVOPS_BACKSTAGE**, Software Catalog là nền tảng cho metadata sở hữu, Software Templates, TechDocs và tích hợp DevOps. Graph giúp developer lần theo các mối liên hệ từ một Component tới owner, System, API và Resource; hỗ trợ tìm phạm vi ảnh hưởng khi thay đổi một service hoặc tài nguyên.

Catalog Graph phản ánh quan hệ đã được Catalog ingest và xử lý. Nó phù hợp để xem mô hình phần mềm ở mức kiến trúc; nó không tự khám phá mọi lời gọi mạng hoặc trạng thái phụ thuộc runtime theo thời gian thực. Nếu cần topology động, trạng thái deployment hoặc service calls hiện tại, hãy tích hợp hệ thống quan sát/mesh qua plugin riêng.

## 2. Node và edge được tạo từ đâu?

Catalog Graph không phải một sơ đồ vẽ thủ công. Nó sử dụng entity descriptor và relations đã được Catalog tạo trong quá trình ingestion.

| Thành phần graph | Nguồn dữ liệu | Ví dụ |
| --- | --- | --- |
| Node | Một Catalog entity | `component:default/payments-api`, `group:default/payments-team` |
| Node attributes | `kind`, `metadata`, `spec` | Kind `Component`, name `payments-api`, type `service` |
| Edge | Một relation của entity | `ownedBy`, `dependsOn`, `providesApi` |
| Edge direction | Chiều của relation | Component `dependsOn` Resource |
| Filter | Kind và relation đã được Catalog Graph hỗ trợ | Chỉ hiển thị Component và Resource có quan hệ dependency |

Một entity có thể được tạo từ `catalog-info.yaml`, static location hoặc entity provider. Khi Catalog xử lý các trường như `spec.owner`, `spec.system`, `spec.dependsOn`, `spec.providesApis` và `spec.consumesApis`, nó tạo các relation tương ứng. Graph đọc các relation đó để vẽ cạnh.

Ví dụ một Component:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: API xử lý thanh toán
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: system:default/commerce-platform
  providesApis:
    - api:default/payments-http
  dependsOn:
    - resource:default/payments-db
    - component:default/customer-profile
```

Từ descriptor này, Catalog có thể tạo các quan hệ ownership, membership trong System, API được cung cấp và dependency tới Resource/Component. Entity đích cần được Catalog nhận diện để relation được phân giải đầy đủ.

## 3. Các relation thường thấy trên graph

Một số relation phổ biến và cặp quan hệ ngược:

| Relation | Quan hệ ngược | Ý nghĩa |
| --- | --- | --- |
| `ownedBy` | `ownerOf` | Entity thuộc trách nhiệm của User hoặc Group |
| `partOf` | `hasPart` | Entity là một phần của System hoặc Component khác |
| `dependsOn` | `dependencyOf` | Entity phụ thuộc vào một entity khác |
| `providesApi` | `apiProvidedBy` | Component/System cung cấp API |
| `consumesApi` | `apiConsumedBy` | Component/System sử dụng API |
| `memberOf` | `hasMember` | User/Group là thành viên của Group |
| `parentOf` | `childOf` | Quan hệ phân cấp giữa các Group |

Các relation có hướng. Ví dụ, `payments-api` có `dependsOn` tới `payments-db`; khi nhìn từ phía database, quan hệ ngược có thể thể hiện `dependencyOf` từ service. Cặp relation giúp người dùng hiểu cả chiều “service cần gì” và “tài nguyên này đang được ai sử dụng”.

Không phải mọi quan hệ đều tự xuất hiện chỉ vì hai entity có liên quan trong thực tế. Chúng cần được biểu diễn bằng field chuẩn trong descriptor, hoặc được processor/provider tạo theo mô hình đã cấu hình. Nếu một dependency không được khai báo hoặc không được ingest, graph không thể tự suy ra nó từ mã nguồn hay traffic.

## 4. Chuẩn bị dữ liệu để graph có ý nghĩa

Trước khi cài graph plugin, hãy kiểm tra mô hình Catalog:

1. Mỗi Component có `spec.owner` hợp lệ và owner entity đã được ingest.
2. Component thuộc System thông qua `spec.system` nếu tổ chức quản lý System.
3. API được khai báo thành entity `API` và được Component liên kết bằng `providesApis`/`consumesApis`.
4. Database, bucket, queue hoặc hạ tầng cần theo dõi được mô hình hóa thành `Resource`.
5. `spec.dependsOn` chỉ mô tả các dependency có ý nghĩa với người dùng và được duy trì.
6. Các reference dùng đúng `kind:namespace/name`, không dùng display name thay cho entity reference.
7. Location/provider đã ingest entity đích; Catalog không còn lỗi processing ảnh hưởng tới quan hệ cần xem.

Ví dụ quan hệ trong một hệ thống Commerce:

```mermaid
flowchart TD
    TEAM[Group: payments-team] -->|ownedBy / ownerOf| API_SERVICE[Component: payments-api]
    SYSTEM[System: commerce-platform] -->|hasPart / partOf| API_SERVICE
    API_SERVICE -->|providesApi| CONTRACT[API: payments-http]
    WEB[Component: storefront] -->|consumesApi| CONTRACT
    API_SERVICE -->|dependsOn| DB[Resource: payments-db]
    API_SERVICE -->|dependsOn| PROFILE[Component: customer-profile]
```

Sơ đồ là ví dụ mô hình logic. Khi đưa vào Catalog, cần có descriptor cho Group, System, API, Resource và các Component tương ứng; chỉ một file Component không thể tạo ra toàn bộ graph nếu các entity đích không tồn tại.

## 5. Catalog Graph plugin cung cấp những gì?

Plugin chính thức là `@backstage/plugin-catalog-graph`. Plugin cung cấp ba thành phần quan trọng:

| Thành phần | Vai trò | Cách dùng |
| --- | --- | --- |
| `EntityCatalogGraphCard` | Card hiển thị các entity liên quan trực tiếp tới entity đang mở | Đặt trên Entity Page |
| `CatalogGraphPage` | Trang graph độc lập để duyệt quan hệ và lọc các entity | Truy cập qua route Catalog Graph |
| `EntityRelationsGraph` | React component mức thấp để xây dựng graph tùy chỉnh | Dùng trong custom plugin/card khi cần kiểm soát giao diện |

Card giúp người dùng nhìn nhanh quan hệ xung quanh một Component. Nút **View Graph** có thể mở trang graph đầy đủ hơn để mở rộng phạm vi, thay đổi bộ lọc và lần theo các node liên quan.

Trang graph độc lập phù hợp khi muốn duyệt từ một entity gốc qua nhiều cấp quan hệ. `EntityRelationsGraph` phù hợp khi portal cần bố cục hoặc hành vi đặc thù; cần đọc API của đúng phiên bản plugin trước khi tự xây component.

## 6. Cài đặt plugin Catalog Graph

Tại root của Backstage repository, thêm dependency vào frontend app:

```bash
yarn --cwd packages/app add @backstage/plugin-catalog-graph
```

Plugin mở rộng khả năng của Catalog, do đó app cũng cần có Catalog plugin. Các app Backstage mới thường đã có Catalog; nếu app đã được tùy biến hoặc tách plugin, hãy xác nhận dependency và feature Catalog tương ứng đã được cài.

Sau khi cài, cách kích hoạt phụ thuộc frontend system:

- Với **new frontend system**, package có thể được phát hiện qua cơ chế feature discovery; cần bật entity card extension vì card graph không được bật mặc định.
- Với **old/classic frontend system**, cần tự thêm route và card vào app như hướng dẫn ở phần sau.

Không trộn cấu hình extension của new frontend system với code `EntityLayout`/`FlatRoutes` của classic app. Hãy xác định frontend system mà repository đang dùng trước khi làm theo ví dụ.

## 7. Bật graph card trong new frontend system

Với new frontend system, bật card bằng extension ID `entity-card:catalog-graph/relations` trong `app-config.yaml`:

```yaml
app:
  extensions:
    - entity-card:catalog-graph/relations
```

Card này hiển thị graph quan hệ trên trang entity. Khi cài plugin, trang Catalog Graph độc lập được cung cấp dưới page extension `page:catalog-graph`; route mặc định là `/catalog-graph`. Nếu ứng dụng dùng package discovery có allowlist, bảo đảm `@backstage/plugin-catalog-graph` được đưa vào danh sách package được phép.

Có thể tùy chỉnh card trong cấu hình:

```yaml
app:
  extensions:
    - entity-card:catalog-graph/relations:
        config:
          title: Quan hệ và phụ thuộc
          height: 460
          kinds:
            - component
            - api
            - resource
            - system
            - group
          relations:
            - ownedBy
            - ownerOf
            - partOf
            - hasPart
            - dependsOn
            - dependencyOf
            - providesApi
            - apiProvidedBy
            - consumesApi
            - apiConsumedBy
          maxDepth: 2
          unidirectional: false
          mergeRelations: true
          showArrowHeads: true
          direction: LR
```

Các giá trị minh họa giới hạn graph ở những kind và relation hữu ích cho một Component. Tên relation phải khớp với relation Catalog thực sự tạo ra. Nếu muốn xem mọi loại entity/relation, có thể bỏ các filter `kinds` hoặc `relations`.

### Cấu hình trang graph độc lập

Page extension có thể được cấu hình riêng:

```yaml
app:
  extensions:
    - page:catalog-graph:
        config:
          path: /catalog-graph
          initialState:
            selectedKinds:
              - component
              - system
              - api
              - resource
              - group
            selectedRelations:
              - ownedBy
              - ownerOf
              - partOf
              - hasPart
              - dependsOn
              - dependencyOf
            maxDepth: 2
            unidirectional: false
            mergeRelations: true
            direction: LR
            showFilters: true
```

`initialState` xác định bộ lọc ban đầu khi mở trang. Các giới hạn `kinds`, `relations`, `maxDepth` ở cấp extension quy định những gì page được phép hiển thị; `initialState` quy định lựa chọn khởi đầu. Nếu đổi `path`, cập nhật các liên kết/route khác đang trỏ tới đường dẫn cũ.

## 8. Tích hợp trong old/classic frontend system

Với classic app, thêm `CatalogGraphPage` vào `FlatRoutes` trong `packages/app/src/App.tsx`:

```tsx
import { CatalogGraphPage } from '@backstage/plugin-catalog-graph';

// Trong FlatRoutes hiện có của ứng dụng
<FlatRoutes>
  {/* Các route hiện có */}
  <Route
    path="/catalog-graph"
    element={
      <CatalogGraphPage
        initialState={{
          selectedKinds: ['component', 'system', 'api', 'resource', 'group'],
          maxDepth: 2,
        }}
      />
    }
  />
</FlatRoutes>
```

Để nút **View Graph** điều hướng ngược tới trang entity đúng, bind external route của graph plugin tới route Catalog:

```tsx
import {
  catalogGraphPlugin,
} from '@backstage/plugin-catalog-graph';
import {
  catalogPlugin,
} from '@backstage/plugin-catalog';

// Trong bindRoutes của app plugin
bindRoutes({ bind }) {
  bind(catalogGraphPlugin.externalRoutes, {
    catalogEntity: catalogPlugin.routes.catalogEntity,
  });
}
```

Đoạn code là phần bổ sung vào cấu trúc `App.tsx` hiện có; không tạo một `bindRoutes` thứ hai nếu app đã có binding function. Cần bảo đảm `catalogPlugin` và `catalogGraphPlugin` được import từ đúng package/version.

Thêm graph card vào Entity Page mà bạn muốn hiển thị:

```tsx
import { EntityCatalogGraphCard } from '@backstage/plugin-catalog-graph';

// Bên trong tab Overview của EntityLayout
<Grid item md={6} xs={12}>
  <EntityCatalogGraphCard variant="gridItem" height={400} />
</Grid>
```

Ví dụ trên dùng layout classic với MUI Grid. Nếu app đã chuyển sang Backstage UI hoặc card layout khác, điều chỉnh wrapper theo UI framework hiện tại. Không dùng props legacy nếu phiên bản plugin mới đã loại bỏ chúng.

## 9. Hiểu các bộ lọc của Catalog Graph

Trang graph cung cấp các bộ lọc để kiểm soát lượng thông tin hiển thị. Những bộ lọc phổ biến gồm:

| Bộ lọc | Tác dụng | Cách dùng |
| --- | --- | --- |
| **Max depth** | Số cấp relation tính từ entity gốc | Dùng `1` để xem láng giềng trực tiếp; tăng lên `2` hoặc `3` khi cần lần theo dependency |
| **Kinds** | Giới hạn loại entity được hiển thị | Chọn Component, API, Resource hoặc System tùy câu hỏi |
| **Relations** | Giới hạn loại cạnh | Chọn `dependsOn` để xem dependency; `ownedBy` để xem ownership |
| **Direction** | Hướng bố trí graph | Trên xuống (`TB`), dưới lên (`BT`), trái sang phải (`LR`), phải sang trái (`RL`) |
| **Unidirectional** | Chỉ hiển thị quan hệ theo chiều source → target | Tắt khi cần xem cả chiều liên hệ ngược |
| **Merge relations** | Gộp cặp relation ngược thành một đường biểu diễn | Bật để giảm số cạnh trùng khi xem tổng quan |
| **Show arrow heads** | Hiển thị đầu mũi tên | Bật khi cần nhấn mạnh chiều relation |
| **Curve** | Kiểu đường nối giữa các node | Chọn dạng step hoặc monotone để phù hợp bố cục |
| **Zoom** | Điều khiển thao tác phóng to/thu nhỏ | Bật, tắt hoặc chỉ bật sau khi click tùy nhu cầu |

Khi mở graph, nên bắt đầu với `maxDepth = 1`. Nếu graph quá ít thông tin, tăng depth từng bước. Nếu graph rối, giảm depth, lọc kind hoặc chỉ chọn một nhóm relation. Depth lớn không đồng nghĩa với thông tin tốt hơn; nó có thể làm người xem khó nhận ra đường phụ thuộc quan trọng.

## 10. Chọn relation để trả lời từng câu hỏi

Không nên bật mọi relation trong mọi tình huống. Hãy chọn bộ lọc dựa trên câu hỏi người dùng muốn giải quyết.

| Câu hỏi | Kind nên hiển thị | Relation nên chọn |
| --- | --- | --- |
| Nhóm nào sở hữu service này? | Component, Group, User | `ownedBy`, `ownerOf`, `memberOf`, `hasMember` |
| Service thuộc System nào? | Component, System, Domain | `partOf`, `hasPart` |
| Service phụ thuộc service/database nào? | Component, Resource | `dependsOn`, `dependencyOf` |
| Service cung cấp API nào? | Component, API | `providesApi`, `apiProvidedBy` |
| Website sử dụng API nào? | Component, API | `consumesApi`, `apiConsumedBy` |
| Nếu database thay đổi, service nào liên quan? | Resource, Component | `dependencyOf`, `dependsOn` |

Ví dụ điều tra dependency: mở Component `payments-api`, chọn graph, lọc `Component` và `Resource`, chỉ giữ `dependsOn`/`dependencyOf`, sau đó tăng depth lên `2`. Người dùng có thể lần theo `payments-db` và `customer-profile` rồi mở các entity đích để xem owner, tài liệu hoặc liên kết vận hành.

Ví dụ điều tra ownership: giữ `Component`, `Group`, `User`, lọc `ownedBy`/`ownerOf` và `memberOf`/`hasMember`. Graph giúp quan sát cấu trúc sở hữu; để sửa ownership, cập nhật descriptor hoặc nguồn chuẩn rồi để Catalog ingest lại.

## 11. Tùy chỉnh graph card và trang độc lập

Plugin cho phép tùy chỉnh card và page bằng các cấu hình như:

- `title`: tiêu đề card.
- `height`: chiều cao graph.
- `kinds` và `relations`: tập node kind và relation được phép hiển thị.
- `maxDepth`: độ sâu tối đa.
- `unidirectional`, `mergeRelations`, `showArrowHeads`: cách thể hiện chiều và cặp quan hệ.
- `direction`, `curve`, `zoom`: bố cục và tương tác.
- `filter`: điều kiện để extension card được hiển thị trong entity context.

Card extension không được bật mặc định sau khi cài plugin; cần thêm `entity-card:catalog-graph/relations`. Page extension `page:catalog-graph` được bật mặc định trong new frontend system và có thể cấu hình `path`, `initialState`, `kinds`, `relations` cùng các tùy chọn hiển thị.

Nếu không muốn card xuất hiện ở một môi trường, có thể tắt extension theo cấu hình môi trường:

```yaml
app:
  extensions:
    - entity-card:catalog-graph/relations: false
```

Trước khi đổi cấu hình extension, hãy xác nhận extension ID của đúng phiên bản plugin. Các API trong `README-alpha.md` có thể thay đổi; cần pin phiên bản và kiểm tra tài liệu tương ứng với dependency của repository.

## 12. Thêm relation tùy chỉnh vào graph

Một số tổ chức mở rộng Catalog model với relation riêng, ví dụ `deployedTo`/`hosts` hoặc `managedBy`/`manages`. Catalog Graph cần biết relation và cặp relation ngược để có thể hiển thị/ghép chúng đúng cách.

Plugin cung cấp `catalogGraphApiRef` và `DefaultCatalogGraphApi` để cấu hình danh sách relation được hỗ trợ, cặp relation và loại relation được chọn mặc định. Về ý tưởng, cấu hình sẽ:

1. Giữ lại các relation chuẩn bằng `ALL_RELATIONS` và `ALL_RELATION_PAIRS`.
2. Thêm relation tùy chỉnh do Catalog model/processor của tổ chức tạo.
3. Khai báo cặp relation thuận/ngược để graph có thể gộp hoặc hiển thị chiều đúng.
4. Quyết định relation nào được chọn mặc định và relation nào chỉ xuất hiện khi người dùng bật filter.

Ví dụ cấu hình API cho classic frontend:

```ts
import {
  ALL_RELATIONS,
  ALL_RELATION_PAIRS,
  catalogGraphApiRef,
  DefaultCatalogGraphApi,
} from '@backstage/plugin-catalog-graph';
import { createApiFactory } from '@backstage/core-plugin-api';

export const catalogGraphApiFactory = createApiFactory({
  api: catalogGraphApiRef,
  deps: {},
  factory: () =>
    new DefaultCatalogGraphApi({
      knownRelations: [...ALL_RELATIONS, 'deployedTo', 'hosts'],
      knownRelationPairs: [
        ...ALL_RELATION_PAIRS,
        ['deployedTo', 'hosts'],
      ],
      defaultRelationTypes: {
        exclude: ['deployedTo', 'hosts'],
      },
    }),
});
```

Đoạn code minh họa việc đăng ký API factory trong `packages/app/src/apis.ts`; cần thêm factory vào danh sách API factories của app theo cấu trúc classic hiện có. Relation tùy chỉnh chỉ có tác dụng khi Catalog thực sự tạo ra relation đó và entity processor/provider duy trì dữ liệu đúng. Khai báo tên relation trong frontend không tự tạo relation trong Catalog.

Với new frontend system hoặc phiên bản plugin có thay đổi API, hãy kiểm tra entrypoint hiện hành và cơ chế API factory/extension tương ứng trước khi áp dụng ví dụ classic.

## 13. Graph không thay thế monitoring hoặc dependency map runtime

Catalog Graph mô tả quan hệ đã được khai báo/ingest. Nó không tự động biết:

- Service A vừa gọi Service B qua HTTP trong một request.
- Một pod đang restart hoặc một deployment vừa thất bại.
- Database hiện tại đang chậm hoặc có replication lag.
- Dependency runtime thay đổi theo traffic hoặc feature flag.
- Một lần chạy data pipeline đang thành công hay thất bại.

Để bổ sung góc nhìn vận hành, có thể gắn annotation/metadata trỏ tới dashboard và dùng plugin đọc dữ liệu từ Prometheus, Grafana, Kubernetes, CI/CD, service mesh hoặc workflow orchestrator. Plugin nên tải trạng thái động qua API backend phù hợp và hiển thị ở card/tab riêng; không ghi số liệu thay đổi liên tục vào `catalog-info.yaml`.

Catalog nên giữ mô hình cấp cao, ổn định và có owner. Hệ thống monitoring/tracing giữ dữ liệu runtime chi tiết. Hai lớp kết hợp sẽ cho người dùng biết service liên quan tới gì và tình trạng thực tế của service ở đâu.

## 14. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy graph card trên Entity Page | Chưa cài plugin hoặc chưa bật card extension | Kiểm tra dependency và `entity-card:catalog-graph/relations` |
| Có card nhưng không có node liên quan | Entity chưa có relation hoặc entity đích chưa ingest | Kiểm tra `spec.owner`, `spec.system`, `dependsOn`, API references và Catalog processing |
| Thiếu Resource trong graph | Resource chưa được mô hình hóa hoặc relation không được tạo | Tạo Resource descriptor và khai báo dependency hợp lệ |
| Graph chỉ có một cấp | `maxDepth` mặc định là `1` | Tăng depth theo nhu cầu và kiểm tra các relation kế tiếp |
| Graph quá rối | Depth cao, nhiều kind/relation được chọn | Giảm depth, lọc kind và relation, bật merge relations |
| Không thấy chiều quan hệ ngược | Đang bật `unidirectional` hoặc filter không chọn relation ngược | Tắt unidirectional hoặc chọn relation pair phù hợp |
| Nút View Graph không điều hướng đúng trong classic app | Chưa bind external route hoặc route Catalog sai | Kiểm tra `catalogGraphPlugin.externalRoutes` binding |
| Route `/catalog-graph` không tồn tại | Classic app chưa thêm route hoặc new frontend page extension bị tắt/đổi path | Kiểm tra route theo frontend system đang dùng |
| Relation custom không xuất hiện | Catalog không tạo relation hoặc Graph API chưa nhận relation | Kiểm tra processor và `knownRelations`/`knownRelationPairs` |
| Graph không phản ánh trạng thái deployment mới | Graph chỉ hiển thị relation Catalog, không phải telemetry runtime | Tích hợp plugin vận hành riêng và đọc trạng thái từ hệ thống nguồn |
| Một số entity không có owner | Descriptor thiếu owner hoặc Group/User chưa ingest | Sửa source of truth và xác nhận owner entity tồn tại |

Khi điều tra, đi theo thứ tự: **descriptor nguồn → Catalog ingestion → entity relations → graph filters → frontend route/extension**. Không bắt đầu bằng thay đổi style hoặc cài lại plugin nếu relation chưa được Catalog tạo.

## 15. Bài thực hành

Thực hành trên một Backstage development environment có các entity thử nghiệm:

1. Tạo hoặc chọn Group `payments-team`, System `commerce-platform`, Component `payments-api`, Component `storefront`, API `payments-http` và Resource `payments-db`.
2. Khai báo owner, System, `providesApis`, `consumesApis` và `dependsOn` bằng entity reference đầy đủ.
3. Đăng ký descriptor và chờ Catalog ingest; mở từng entity để xác nhận relation đã xuất hiện.
4. Cài `@backstage/plugin-catalog-graph` vào app.
5. Nếu dùng new frontend system, bật `entity-card:catalog-graph/relations` trong `app-config.yaml`; nếu dùng classic frontend, thêm route, bind external route và đặt `EntityCatalogGraphCard` vào Entity Page.
6. Mở trang `payments-api`, quan sát graph card và chọn **View Graph**.
7. Lọc kind `Component`, `API`, `Resource`, `Group`, `System`; thử chỉ hiển thị `dependsOn` và `dependencyOf`.
8. Thay đổi `maxDepth` từ `1` sang `2`, sau đó quan sát ảnh hưởng của `unidirectional` và `mergeRelations`.
9. Thử bộ lọc ownership để xác định các Component do `payments-team` sở hữu.
10. Thử bỏ một reference hoặc tạm thời chưa đăng ký entity đích; quan sát relation bị thiếu và khôi phục descriptor đúng.
11. Nếu tổ chức có relation tùy chỉnh, đăng ký relation trong Catalog model và cấu hình Graph API để hiển thị nó.
12. Xác định dữ liệu nào thuộc Catalog graph và dữ liệu nào cần plugin runtime như CI/CD hoặc Kubernetes.

Ghi nhận kết quả:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| Entity nodes | Component, API, Resource, Group và System xuất hiện | ... |
| Relations | Ownership, System, API và dependency đúng chiều | ... |
| Graph card | Hiển thị trên Entity Page | ... |
| Graph page | Route mở được và điều hướng tới entity đúng | ... |
| Filters | Kinds, relations, depth và direction hoạt động | ... |
| Custom relation | Relation mới được hiển thị nếu có | ... |
| Runtime data | Được lấy từ plugin/hệ thống vận hành phù hợp | ... |

## 16. Checklist và tiêu chí hoàn thành

Trước khi đưa Catalog Graph vào portal, hãy xác nhận:

- [ ] Các entity cần hiển thị đã được Catalog ingest.
- [ ] `spec.owner`, `spec.system`, `dependsOn`, `providesApis` và `consumesApis` được khai báo đúng khi phù hợp.
- [ ] Entity references dùng đúng `kind:namespace/name` và entity đích tồn tại.
- [ ] Đã cài `@backstage/plugin-catalog-graph` cùng Catalog plugin.
- [ ] New frontend system đã bật `entity-card:catalog-graph/relations` nếu cần graph card.
- [ ] Classic frontend system đã thêm `CatalogGraphPage`, route binding và `EntityCatalogGraphCard`.
- [ ] Card/page được cấu hình kinds, relations, maxDepth và direction phù hợp nhu cầu.
- [ ] Người dùng hiểu quan hệ có hướng và ý nghĩa của các relation pair.
- [ ] Relation tùy chỉnh được Catalog tạo và Graph API nhận diện trước khi đưa vào filter.
- [ ] Graph không được dùng thay monitoring, tracing hoặc deployment status realtime.
- [ ] Trang đã được kiểm thử với entity thiếu relation, reference chưa phân giải và graph nhiều cấp.
- [ ] Phiên bản plugin và cấu hình extension khớp với frontend system của repository.

Người học hoàn thành chủ đề **Giao diện catalog — Hiển thị catalog graph và các phụ thuộc liên quan** khi có thể chuẩn bị entity relations, cài và bật Catalog Graph, cấu hình card/page, lọc theo kind/relation/depth và dùng graph để lần theo ownership, API cùng dependency. Đây là kỹ năng giúp **DEVOPS_BACKSTAGE** biến metadata Catalog thành bản đồ quan hệ có thể khám phá, hỗ trợ phân tích ảnh hưởng và điều hướng giữa các thành phần phần mềm.

## Tài liệu tham khảo

- [Backstage — Creating the Catalog Graph](https://backstage.io/docs/features/software-catalog/creating-the-catalog-graph/)
- [Backstage — Viewing Entity Relationships](https://backstage.io/docs/getting-started/viewing-entity-relationships/)
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage — Catalog Graph Plugin API](https://backstage.io/api/stable/modules/_backstage_plugin-catalog-graph.html)
- [Backstage — Catalog Graph Extension Reference](https://github.com/backstage/backstage/blob/master/plugins/catalog-graph/README-alpha.md)
