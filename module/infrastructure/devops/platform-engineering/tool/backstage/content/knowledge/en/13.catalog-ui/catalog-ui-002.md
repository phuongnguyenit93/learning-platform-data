# Đọc trang entity với thông tin sở hữu, liên kết và quan hệ

## 1. Trang entity là gì?

Trong Backstage, mỗi entity của Software Catalog có một trang chi tiết riêng. Người phát triển mở trang này bằng cách chọn tên Component, API, Resource, System, Domain, Group hoặc User từ danh sách Catalog. Trang entity tập hợp metadata mô tả đối tượng, thông tin sở hữu, liên kết tới công cụ bên ngoài và các quan hệ của nó với những entity khác.

Trong module **DEVOPS_BACKSTAGE**, trang entity là điểm vào quan trọng của developer portal. Người dùng có thể tìm một service, xác định nhóm chịu trách nhiệm, mở repository, đọc TechDocs, xem API mà service cung cấp và lần theo dependency tới database hoặc service khác. Những thông tin đó kết nối Software Catalog với Software Templates và các plugin DevOps thành một trải nghiệm tự phục vụ thống nhất.

Một trang entity hữu ích cần trả lời nhanh các câu hỏi:

- **Đây là gì?** Tên, mô tả, loại phần mềm, lifecycle và nhãn phân loại.
- **Ai chịu trách nhiệm?** Owner là User hoặc Group nào, thuộc System/Domain nào?
- **Tìm mã nguồn và tài liệu ở đâu?** Repository, dashboard, runbook, TechDocs hoặc API definition.
- **Nó liên quan tới những gì?** API cung cấp/tiêu thụ, Component phụ thuộc, Resource được sử dụng và các thành phần thuộc cùng System.
- **Có vấn đề về metadata không?** Entity có lỗi xử lý, relation chưa phân giải hoặc bị orphan không?

Trang entity không phải bản ghi vận hành realtime của service. Catalog cung cấp metadata và relation đã được ingest; trạng thái build, deployment, Kubernetes hoặc monitoring thường do plugin tương ứng lấy từ hệ thống nguồn.

## 2. Luồng từ danh sách Catalog tới trang entity

Người dùng thường bắt đầu ở trang Catalog, lọc theo kind, owner, lifecycle, type, namespace hoặc tag. Khi chọn một entity, Backstage điều hướng tới route chi tiết dựa trên entity reference. Trang hiển thị nội dung phù hợp với kind của entity.

```mermaid
flowchart TD
    A[Catalog index] --> B[Search / filter entities]
    B --> C[Chọn entity]
    C --> D[Entity reference: kind / namespace / name]
    D --> E[Entity page]
    E --> F[Header + About]
    E --> G[Links]
    E --> H[Relations]
    E --> I[Plugin cards / tabs]
    H --> J[Chọn entity liên quan]
    J --> E
    I --> K[TechDocs / CI-CD / Kubernetes / API docs]
```

Trang chi tiết được tạo từ dữ liệu entity trong Catalog và phần giao diện do frontend app/plugin lắp ráp. Một Component có thể có các card về owner, links, dependency và API; một System có thể có danh sách Component, API và Resource; một API có thể có trang định nghĩa hợp đồng cùng danh sách Component cung cấp hoặc tiêu thụ API đó.

Do nội dung phụ thuộc kind và cấu hình app, hai entity khác loại không nhất thiết có cùng tập tab/card. Đây là chủ đích: giao diện nên trình bày dữ liệu phù hợp với mô hình của từng entity.

## 3. Đọc phần About: tên, mô tả, type, lifecycle và owner

Card **About** trình bày các trường mô tả cơ bản để người dùng nhận biết entity. Với Component, các trường thường quan trọng gồm:

| Trường | Ví dụ | Ý nghĩa trên trang |
| --- | --- | --- |
| `kind` | `Component` | Loại entity đang xem |
| `metadata.name` | `payments-api` | Tên định danh ổn định |
| `metadata.title` | `Payments API` | Tên hiển thị thân thiện nếu được khai báo |
| `metadata.description` | `API xử lý thanh toán` | Mô tả chức năng |
| `metadata.namespace` | `default` | Namespace của entity |
| `spec.type` | `service` | Phân loại phần mềm |
| `spec.lifecycle` | `production` | Giai đoạn vòng đời |
| `spec.owner` | `group:default/payments-team` | Entity chịu trách nhiệm sở hữu |
| `metadata.tags` | `payments`, `critical` | Nhãn tìm kiếm/phân loại |

Ví dụ descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  title: Payments API
  description: API xử lý thanh toán cho Commerce Platform
  tags:
    - payments
    - critical
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: system:default/commerce-platform
```

Khi Catalog ingest entity, `EntityAboutCard` có thể hiển thị thông tin mô tả, owner, type, lifecycle và tags theo cách trình bày của phiên bản giao diện đang dùng. Owner thường được trình bày dưới dạng liên kết tới User/Group entity để người dùng mở tiếp trang của nhóm chịu trách nhiệm.

`spec.owner` nên chứa entity reference, không phải display name như `Payments Team`. Tên hiển thị và định danh máy có vai trò khác nhau. Nếu Group chưa được Catalog ingest hoặc reference sai kind/namespace/name, trang có thể không tạo được liên kết owner như mong đợi.

### Owner là điểm liên hệ, không phải bằng chứng cấp quyền

Backstage định nghĩa `ownedBy`/`ownerOf` để biểu diễn entity nào thuộc trách nhiệm của User hoặc Group. Quan hệ này giúp người xem biết ai là điểm liên hệ khi cần hỏi về service hoặc báo sự cố. Không nên tự suy ra rằng chỉ owner mới được phép truy cập mọi dữ liệu hoặc thao tác với entity; authorization phải được thực thi riêng bởi Permission Framework và backend plugin.

## 4. Hiển thị các liên kết trong EntityLinksCard

Entity có thể cung cấp các URL hữu ích qua `metadata.links`. Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  links:
    - url: https://github.com/acme/payments-api
      title: Source repository
      icon: github
    - url: https://runbooks.acme.example/payments
      title: Operations runbook
      icon: docs
    - url: https://grafana.acme.example/d/payments
      title: Service dashboard
      icon: dashboard
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Card **Links** (thường dùng `EntityLinksCard`) trình bày các liên kết này để người dùng mở đúng công cụ. Một liên kết tốt có title rõ ràng và trỏ tới URL ổn định, đúng với entity đang xem.

Một số quy tắc:

- Dùng title mô tả đích đến, ví dụ `Source repository`, `Runbook`, `Service dashboard`, `API documentation`.
- Chỉ thêm link mà người dùng có thể truy cập và nhóm chịu trách nhiệm duy trì.
- Không đặt token, password hoặc URL chứa credential trong `metadata.links`.
- Không đưa mọi URL tích hợp vào một danh sách dài; chọn các đích quan trọng với vòng đời service.
- Kiểm tra URL sau khi repository hoặc dashboard được di chuyển.

### `metadata.links` khác annotation như thế nào?

`metadata.links` là các liên kết hướng người dùng, có thể hiển thị trực tiếp trên trang entity. Annotation thường cung cấp metadata có cấu trúc cho plugin hoặc integration, ví dụ:

```yaml
metadata:
  annotations:
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir:.
```

Annotation `github.com/project-slug` có thể được plugin GitHub sử dụng để xác định repository. `backstage.io/techdocs-ref` chỉ vị trí nguồn tài liệu TechDocs theo cấu hình. Các annotation này không mặc nhiên xuất hiện như link trong `EntityLinksCard`. Nếu muốn người dùng nhìn thấy một liên kết rõ ràng, khai báo `metadata.links` hoặc dùng card/tab của plugin tương ứng.

## 5. Đọc phần Relations

Phần **Relations** cho thấy entity hiện tại liên kết với entity nào và theo chiều quan hệ nào. Mỗi relation có:

- Entity nguồn: entity đang chứa relation.
- `type`: loại quan hệ, ví dụ `ownedBy`, `dependsOn`, `providesApi`.
- `targetRef`: entity đích được tham chiếu.

Các quan hệ phổ biến:

| Relation | Quan hệ ngược | Ý nghĩa |
| --- | --- | --- |
| `ownedBy` | `ownerOf` | Entity thuộc trách nhiệm của User/Group |
| `partOf` | `hasPart` | Component/API/Resource thuộc System hoặc Component lớn hơn |
| `dependsOn` | `dependencyOf` | Entity cần một entity khác để hoạt động |
| `providesApi` | `apiProvidedBy` | Component/System cung cấp API |
| `consumesApi` | `apiConsumedBy` | Component/System sử dụng API |
| `memberOf` | `hasMember` | User/Group là thành viên của Group |
| `parentOf` | `childOf` | Quan hệ phân cấp giữa các Group |

Relation là quan hệ có hướng. Ví dụ, nếu `payments-api` có `dependsOn` tới `payments-db`, thì khi xem `payments-api` người dùng thấy nó phụ thuộc database; khi xem `payments-db`, relation ngược có thể thể hiện service nào phụ thuộc vào database đó.

Catalog thường tạo relation từ các trường trong descriptor như `spec.owner`, `spec.system`, `spec.dependsOn`, `spec.providesApis` và `spec.consumesApis`. Entity đích phải tồn tại và được Catalog nhận diện thì liên kết mới có thể được phân giải đầy đủ.

## 6. Ví dụ một Component và các entity liên quan

Giả sử `payments-api` thuộc nhóm Payments Team, nằm trong Commerce Platform, cung cấp API `payments-http` và phụ thuộc Resource `payments-db`:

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
```

Các entity đích có descriptor riêng. Ví dụ Group:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments-team
spec:
  type: team
  children: []
```

System:

```yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce-platform
spec:
  owner: group:default/commerce-team
```

Resource:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-db
spec:
  type: database
  owner: group:default/payments-team
  system: system:default/commerce-platform
```

API:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-http
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  definition: |
    openapi: 3.0.0
    info:
      title: Payments API
      version: 1.0.0
    paths: {}
```

Phần `paths` rỗng chỉ là placeholder để minh họa cấu trúc; descriptor API thực tế phải có definition hợp lệ. Sau khi các entity được ingest, trang Component có thể hiển thị owner, System, API được cung cấp và Resource phụ thuộc.

```mermaid
flowchart TD
    TEAM[Group: payments-team] -->|ownedBy / ownerOf| COMP[Component: payments-api]
    SYS[System: commerce-platform] -->|hasPart / partOf| COMP
    COMP -->|providesApi| API[API: payments-http]
    COMP -->|dependsOn| DB[Resource: payments-db]
```

Sơ đồ mô tả các relation logic; khi xem entity cụ thể, trang có thể hiển thị relation theo chiều của entity đó. Không phải mọi relation đều được gom vào một card mặc định; cần lắp các card tương ứng hoặc dùng card quan hệ tổng quát theo frontend system đang dùng.

## 7. Những card thường có trên trang Component

Với frontend classic, `EntityPage` thường được cấu hình để ghép các card trong tab Overview. Một tập card thường hữu ích:

| Card | Nội dung |
| --- | --- |
| `EntityAboutCard` | Mô tả, owner, type, lifecycle và tags |
| `EntityLinksCard` | Liên kết repository, runbook, dashboard và tài liệu |
| `EntityDependsOnComponentsCard` | Component mà service phụ thuộc |
| `EntityDependsOnResourcesCard` | Resource như database, bucket, queue |
| `EntityHasSubcomponentsCard` | Component con nếu có cấu trúc phân cấp |
| Card từ API Docs plugin | API definition, Component cung cấp hoặc tiêu thụ API |
| Card TechDocs | Trạng thái/điều hướng tới tài liệu kỹ thuật |
| Card từ CI/CD hoặc Kubernetes plugin | Build, deployment, cluster và workload theo tích hợp đã cấu hình |

Không cần thêm tất cả card cho mọi kind. Ví dụ, một Group page nên tập trung vào profile, thành viên và Component được sở hữu; một API page nên tập trung vào định nghĩa API và các Component cung cấp/tiêu thụ API.

## 8. Ghép EntityPage trong frontend classic

Với ứng dụng dùng **old/classic frontend system**, trang entity thường được cấu hình trong `packages/app/src/components/catalog/EntityPage.tsx` hoặc đường dẫn tương đương. `EntityLayout` tạo các tab; `EntitySwitch` chọn layout theo kind.

Ví dụ Component page tối giản:

```tsx
import {
  EntityAboutCard,
  EntityDependsOnComponentsCard,
  EntityDependsOnResourcesCard,
  EntityHasSubcomponentsCard,
  EntityLayout,
  EntityLinksCard,
  EntitySwitch,
  isKind,
} from '@backstage/plugin-catalog';

const componentPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))',
          gap: 16,
        }}
      >
        <EntityAboutCard />
        <EntityLinksCard />
        <EntityDependsOnComponentsCard />
        <EntityDependsOnResourcesCard />
        <EntityHasSubcomponentsCard />
      </div>
    </EntityLayout.Route>
  </EntityLayout>
);

export const entityPage = (
  <EntitySwitch>
    <EntitySwitch.Case if={isKind('component')} children={componentPage} />
    <EntitySwitch.Case>{defaultEntityPage}</EntitySwitch.Case>
  </EntitySwitch>
);
```

Đây là ví dụ cấu trúc classic để minh họa cách lắp card; `defaultEntityPage` đại diện layout fallback đã được khai báo trong app. Một số phiên bản Backstage có thay đổi package exports và UI primitives. Đặc biệt, các phiên bản mới đã chuyển nhiều catalog cards từ MUI sang Backstage UI và loại bỏ một số props legacy như `variant`. Hãy dùng API của phiên bản được pin trong repository.

Có thể thêm các route như `/docs`, `/api` hoặc `/operations` vào `EntityLayout` để tách nội dung dài thành các tab. Chỉ thêm tab khi nó có một nhóm nội dung đủ rõ; tránh tạo tab rỗng hoặc trùng thông tin với Overview.

## 9. Phân biệt frontend classic và new frontend system

Backstage hiện có hai cách lắp giao diện entity page:

| Hệ thống | Cách tích hợp entity page | Khi phù hợp |
| --- | --- | --- |
| Classic/old frontend system | App ghép `EntitySwitch`, `EntityLayout` và `EntityLayout.Route` trực tiếp | Repository cũ hoặc đang dùng app composition classic |
| New frontend system | Plugin cung cấp `EntityCardBlueprint` và `EntityContentBlueprint` | App mới hoặc plugin đã chuyển sang extension blueprints |

Tài liệu `Integrate into the Software Catalog` hiện được đánh dấu **Legacy Documentation**. Nó vẫn hữu ích để hiểu cách `EntityLayout` hoạt động, nhưng plugin mới cho frontend system nên dùng blueprint tương ứng. Không chuyển một đoạn code classic sang new frontend system mà không điều chỉnh API.

### Thêm tab bằng EntityContentBlueprint

Với new frontend system, plugin có thể cung cấp nội dung cho trang entity bằng `EntityContentBlueprint`:

```tsx
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';
import { EntityContentBlueprint } from '@backstage/plugin-catalog-react/alpha';

const deploymentContent = EntityContentBlueprint.make({
  params: {
    path: 'deployment',
    title: 'Deployment',
    loader: () =>
      import('./components/DeploymentEntityContent').then(m => (
        <m.DeploymentEntityContent />
      )),
  },
});

export default createFrontendPlugin({
  pluginId: 'deployment',
  extensions: [deploymentContent],
});
```

Khi cài plugin, extension có thể đóng góp một tab Deployment vào entity page mà không cần chỉnh sửa trực tiếp file `EntityPage.tsx` của app. `EntityCardBlueprint` được dùng cho card hiển thị trong trang entity; `EntityContentBlueprint` dùng cho nội dung dạng tab.

Các API nằm trong entrypoint `/alpha` có thể thay đổi giữa các phiên bản. Pin phiên bản Backstage và kiểm tra release notes trước khi nâng cấp. Tham khảo [Common Extension Blueprints](https://backstage.io/docs/frontend-system/building-plugins/common-extension-blueprints/).

## 10. Đọc entity trong custom card hoặc tab bằng useEntity

Plugin cần biết entity hiện đang được hiển thị có thể dùng hook `useEntity` từ `@backstage/plugin-catalog-react`. Hook đọc entity từ context mà trang Catalog cung cấp:

```tsx
import { EntityRefLink, useEntity } from '@backstage/plugin-catalog-react';

export const OwnershipSummary = () => {
  const { entity } = useEntity();
  const owner = entity.spec?.owner;

  if (typeof owner !== 'string') {
    return <p>Entity chưa khai báo owner.</p>;
  }

  return (
    <p>
      Owner: <EntityRefLink entityRef={owner} />
    </p>
  );
};
```

Component trên phải được render bên trong entity page, nơi `useEntity` context tồn tại. Nếu dùng hook ở route độc lập ngoài Catalog, cần truyền entity context phù hợp hoặc dùng Catalog API để tải entity theo reference.

Có thể đọc metadata links và relations từ entity:

```tsx
import { useEntity } from '@backstage/plugin-catalog-react';

export const EntitySummary = () => {
  const { entity } = useEntity();

  const links = entity.metadata.links ?? [];
  const relations = entity.relations ?? [];

  return (
    <section>
      <h2>{entity.metadata.title ?? entity.metadata.name}</h2>
      <p>{entity.metadata.description ?? 'Chưa có mô tả'}</p>

      <h3>Liên kết</h3>
      <ul>
        {links.map(link => (
          <li key={`${link.title}-${link.url}`}>
            <a href={link.url} target="_blank" rel="noreferrer">
              {link.title ?? link.url}
            </a>
          </li>
        ))}
      </ul>

      <h3>Quan hệ</h3>
      <ul>
        {relations.map((relation, index) => (
          <li key={`${relation.type}-${relation.targetRef}-${index}`}>
            {relation.type}: {relation.targetRef}
          </li>
        ))}
      </ul>
    </section>
  );
};
```

Đây là ví dụ minh họa cách đọc dữ liệu, không thay thế các card chuẩn về accessibility, localization, entity links và trạng thái loading/error. Khi render link do metadata cung cấp, tổ chức cần có quy ước nguồn được phép và xử lý URL an toàn. Với dữ liệu quan hệ, nên dùng `EntityRefLink` hoặc component Catalog tương ứng để người dùng điều hướng tới entity đích.

## 11. Điều hướng theo quan hệ và Catalog Graph

Trang entity giúp người dùng đi sâu vào system model bằng cách chọn một relation. Ví dụ:

- Từ Component, mở Group owner để tìm nhóm chịu trách nhiệm.
- Từ Component, mở System để xem các phần mềm cùng hệ thống.
- Từ service, mở Resource để hiểu dependency tới database hoặc queue.
- Từ API, mở Component cung cấp API hoặc các Component tiêu thụ API.
- Từ Group, mở các User thành viên hoặc Component do nhóm sở hữu.

Khi đồ thị quan hệ lớn, danh sách card có thể chưa đủ trực quan. **Catalog Graph** cung cấp cách xem các entity và relation trên đồ thị, cho phép lọc kind, relation và độ sâu. Plugin `@backstage/plugin-catalog-graph` có thể được tích hợp vào trang entity theo cơ chế của frontend system đang dùng.

Với new frontend system, plugin có thể cung cấp extension/card đồ thị và bật qua app configuration. Một số extension graph hiện được đánh dấu alpha; hãy kiểm tra README và version trước khi sử dụng production. Không giả định mọi quan hệ custom đều tự xuất hiện trong graph nếu Catalog chưa tạo relation tương ứng.

## 12. Hiểu dữ liệu thiếu, relation chưa phân giải và orphan

Khi trang entity thiếu owner hoặc relation, nguyên nhân thường nằm ở metadata hoặc ingestion chứ không chỉ ở giao diện.

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| About không hiển thị owner | `spec.owner` thiếu hoặc sai cấu trúc | Mở descriptor nguồn và kiểm tra field |
| Owner không mở được Group/User | Entity owner chưa ingest hoặc reference sai | Tìm entity đích trong Catalog, kiểm tra kind/namespace/name |
| Links card trống | Không có `metadata.links` hoặc link sai cấu trúc | Kiểm tra YAML và URL |
| Relation dependency không xuất hiện | `spec.dependsOn` thiếu, sai reference hoặc entity đích chưa được ingest | Kiểm tra cả hai descriptor và relation sau ingestion |
| Component không thuộc System | `spec.system` thiếu hoặc System entity chưa có | Kiểm tra descriptor System và reference |
| Trang entity có processing warning | Descriptor/processor gặp lỗi | Mở processing errors và xem nguồn gây lỗi |
| Entity được đánh dấu orphan | Location nguồn không còn quản lý entity | Kiểm tra catalog location/provider và repository nguồn |

**Orphan không đồng nghĩa với thiếu owner.** Catalog có thể đánh dấu entity orphan bằng annotation `backstage.io/orphan` khi entity không còn được quản lý bởi một location gốc phù hợp. Orphan nói về nguồn quản lý/registration của entity; thiếu owner là vấn đề metadata ownership. Một entity có owner hợp lệ vẫn có thể orphan nếu location gốc bị xóa. Ngược lại, entity có thể được ingest bình thường nhưng chưa khai báo owner.

Nếu dữ liệu sai, sửa tại source of truth như `catalog-info.yaml`, identity directory hoặc provider nguồn, rồi chờ/trigger ingestion theo quy trình. Không chỉnh sửa trực tiếp bản ghi đã được Catalog xử lý để chữa gốc; thay đổi đó có thể bị ghi đè ở lần đồng bộ sau.

## 13. Ownership, relation và bảo mật

Thông tin owner và relation giúp người dùng hiểu mô hình phần mềm, nhưng không thay thế permission system.

- `spec.owner` cho biết nhóm/cá nhân chịu trách nhiệm; nó không tự cấp quyền sửa entity hoặc truy cập repository.
- Relation `ownedBy` là dữ liệu mô hình Catalog, không phải policy runtime để cấp quyền trong hệ thống ngoài.
- Một link tới Grafana, GitHub hoặc cloud console không bảo đảm người dùng có quyền ở hệ thống đích; hệ thống đích vẫn phải xác thực và ủy quyền.
- Không đưa token, password, secret hoặc thông tin nội bộ nhạy cảm vào description, tags, links hoặc annotations hiển thị trên trang.
- Các plugin hiển thị CI/CD, Kubernetes hoặc cloud data cần enforce permission ở backend và chỉ trả dữ liệu người dùng được phép xem.

Trang entity có thể được nhìn thấy bởi nhiều người dùng trong tổ chức. Hãy coi metadata hiển thị như thông tin có thể được truy cập bởi nhóm có quyền đọc Catalog. Nếu một field cần giới hạn quyền, thiết kế nó trong backend/service có authorization phù hợp thay vì đưa vào entity metadata công khai.

## 14. Tổ chức trang entity theo từng loại

Không nên dùng một layout chung với cùng card cho mọi kind. Gợi ý bố cục:

| Kind | Thông tin chính | Card/tab nên cân nhắc |
| --- | --- | --- |
| Component | Mô tả, owner, lifecycle, type, links, dependency | About, Links, Dependencies, API, TechDocs, CI/CD |
| API | Loại API, owner, lifecycle, định nghĩa hợp đồng | About, API Definition, Providing Components, Consuming Components |
| Resource | Loại tài nguyên, owner, System, Component sử dụng | About, Links, Dependency/Dependent Components |
| System | Owner, Domain, các Component/API/Resource thành phần | About, Has Components, Has APIs, Has Resources, Graph |
| Domain | Phạm vi nghiệp vụ, owner, các System | About, Has Systems, Subdomains |
| Group | Profile, thành viên, Component do nhóm sở hữu | Group Profile, Members, Ownership |
| User | Profile và Group membership | User Profile, Membership, Owned entities |

Ví dụ, một Component page có thể có Overview, Docs và Operations. Một API page có thể có Overview và Definition. Một Group page nên ưu tiên thành viên và ownership. Cách chia tab nên dựa trên câu hỏi người dùng cần giải quyết, không dựa trên số lượng plugin đang cài.

## 15. Kiểm thử trang entity

Trang entity cần được kiểm tra cả nội dung bình thường và dữ liệu thiếu:

1. **Metadata đầy đủ:** title, description, owner, type, lifecycle, tags hiển thị đúng.
2. **Owner link:** chọn owner mở đúng User/Group entity.
3. **Metadata links:** title và URL đúng, mở đúng đích và không lộ credential.
4. **Relations:** các relation đúng chiều, targetRef phân giải tới entity đích.
5. **Kind-specific layout:** Component, API, System, Resource, Group và User hiển thị đúng card/tab.
6. **Optional fields:** thiếu description, owner, tags hoặc links không làm trang crash.
7. **Processing error/orphan:** người dùng thấy cảnh báo phù hợp và có thể xác định nguồn cần sửa.
8. **Permission:** API backend từ chối request không có quyền, kể cả khi gọi trực tiếp không qua UI.
9. **Responsive/accessibility:** card và tab dùng được trên kích thước màn hình khác nhau, hỗ trợ keyboard và screen reader.

Với custom entity card hoặc tab, dùng test utilities của Catalog React/frontend system để cung cấp entity context giả lập. Test nên bao phủ ít nhất một entity đầy đủ, một entity thiếu metadata tùy chọn và một entity có relation chưa phân giải. Với plugin gọi API bên ngoài, mock API và kiểm tra loading/error state thay vì phụ thuộc dịch vụ thật trong unit test.

## 16. Bài thực hành

Thực hành với một Component thử nghiệm trong Backstage development environment:

1. Tạo `catalog-info.yaml` cho `payments-api`, khai báo title, description, tags, `spec.type`, lifecycle, owner và System.
2. Thêm `metadata.links` cho repository, runbook và dashboard.
3. Khai báo `providesApis` và `dependsOn` để liên kết tới API và Resource đã được Catalog ingest.
4. Đăng ký các descriptor cần thiết và chờ Catalog xử lý.
5. Mở trang Component; kiểm tra About và Links hiển thị chính xác.
6. Chọn owner, System, API và Resource từ các relation để điều hướng qua lại.
7. Nếu dùng classic frontend, cấu hình `EntityLayout` với các card phù hợp; nếu dùng new frontend system, cài entity card/content extension tương ứng.
8. Tạo một custom tab dùng `useEntity` để hiển thị thông tin triển khai hoặc một summary có liên quan tới entity.
9. Thử bỏ `spec.owner` hoặc tham chiếu tới Group chưa tồn tại để quan sát khác biệt giữa thiếu metadata và relation không phân giải.
10. Khôi phục descriptor đúng, xác nhận ingestion hoàn tất và kiểm tra trang không còn warning không cần thiết.

Ghi nhận kết quả:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| About | Tên, mô tả, type, lifecycle và owner chính xác | ... |
| Links | Repository, runbook và dashboard mở đúng | ... |
| Relations | Owner, System, API, Resource điều hướng đúng | ... |
| Layout | Card/tab phù hợp kind và frontend system | ... |
| Custom content | `useEntity` đọc đúng entity context | ... |
| Missing data | Trang xử lý field thiếu và relation lỗi | ... |
| Security | Metadata không chứa secret, backend enforce permission | ... |

## 17. Checklist và tiêu chí hoàn thành

Trước khi đưa trang entity vào sử dụng, hãy xác nhận:

- [ ] Entity có tên định danh ổn định và mô tả dễ hiểu.
- [ ] `spec.owner` trỏ tới User/Group entity tồn tại và đúng namespace.
- [ ] `EntityAboutCard` hoặc card tương ứng trình bày đúng type, lifecycle, owner và tags.
- [ ] `metadata.links` chỉ chứa URL hữu ích, có title rõ ràng và không có secret.
- [ ] Annotation được dùng cho integration; không nhầm annotation với link hiển thị.
- [ ] Relations `ownedBy`, `partOf`, `dependsOn`, `providesApi`, `consumesApi` phản ánh đúng mô hình.
- [ ] Entity đích được ingest và relation có thể điều hướng.
- [ ] Layout/card được chọn theo kind; không hiển thị card không liên quan.
- [ ] Đã xác định frontend classic hay new frontend system và dùng đúng API tương ứng.
- [ ] Custom plugin content sử dụng `useEntity` bên trong entity context.
- [ ] Processing errors và orphan được phân biệt, hiển thị và xử lý tại nguồn chuẩn.
- [ ] Ownership/relation không bị dùng thay authorization; backend plugin enforce permission.
- [ ] Trang đã được kiểm thử với dữ liệu đầy đủ, thiếu trường tùy chọn và relation lỗi.

Người học hoàn thành chủ đề **Giao diện catalog — Đọc trang entity với thông tin sở hữu, liên kết và quan hệ** khi có thể đọc các trường About, hiểu `metadata.links`, lần theo relation trong Catalog, cấu hình card/tab theo kind và dùng `useEntity` để phát triển nội dung tùy chỉnh. Đây là kỹ năng giúp **DEVOPS_BACKSTAGE** biến metadata Catalog thành bản đồ phần mềm có thể điều hướng, hỗ trợ ownership, tài liệu và các thao tác DevOps hằng ngày.

## Tài liệu tham khảo

- [Backstage — Viewing the Catalog](https://backstage.io/docs/getting-started/viewing-catalog/)
- [Backstage — Viewing Entity Relationships](https://backstage.io/docs/getting-started/viewing-entity-relationships/)
- [Backstage — Well-known Relations](https://backstage.io/docs/features/software-catalog/well-known-relations/)
- [Backstage — Integrate into the Software Catalog (Legacy Frontend)](https://backstage.io/docs/plugins/integrating-plugin-into-software-catalog/)
- [Backstage — Common Extension Blueprints](https://backstage.io/docs/frontend-system/building-plugins/common-extension-blueprints/)
- [Backstage — Catalog Customization](https://backstage.io/docs/features/software-catalog/catalog-customization/)
- [Backstage — Catalog React API](https://backstage.io/api/next/modules/_backstage_plugin-catalog-react.html)
