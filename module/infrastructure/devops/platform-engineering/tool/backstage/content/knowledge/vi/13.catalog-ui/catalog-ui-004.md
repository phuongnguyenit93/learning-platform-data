# Điều khiển hiển thị nội dung theo annotation hoặc khả năng tích hợp

## 1. Vì sao Catalog UI cần hiển thị có điều kiện?

Trong module **DEVOPS_BACKSTAGE**, Software Catalog là điểm khám phá Component, API, System, Resource, User và Group. Mỗi entity có thể được tích hợp với các công cụ khác nhau: repository trên GitHub, tài liệu TechDocs, workload Kubernetes, pipeline CI/CD, dashboard quan sát hoặc hệ thống ticket.

Không phải entity nào cũng có đủ mọi tích hợp. Một Component có thể có TechDocs nhưng chưa chạy trên Kubernetes; một API có OpenAPI definition nhưng không có repository riêng; một Group có profile và thành viên nhưng không có pipeline. Nếu trang Catalog luôn hiển thị tất cả tab/card, người dùng sẽ gặp các vùng trống hoặc thông báo lỗi không liên quan.

Backstage cho phép điều khiển nội dung giao diện theo metadata của entity và theo khả năng mà plugin tích hợp hỗ trợ. Ví dụ:

- Chỉ hiển thị tab Docs khi entity có cấu hình TechDocs hợp lệ.
- Chỉ hiển thị liên kết repository khi có annotation GitHub.
- Chỉ hiển thị Kubernetes tab cho entity có Kubernetes identifier.
- Chỉ hiển thị dashboard quan sát khi entity có mã dashboard và backend integration đã sẵn sàng.

Mục tiêu là tạo trang Catalog phù hợp với từng entity, giảm UI rỗng và giúp người dùng tìm đúng công cụ. Cần phân biệt rõ **điều kiện hiển thị** với **quyền truy cập**: annotation có thể quyết định một tab có liên quan hay không, nhưng không phải cơ chế xác thực hoặc phân quyền.

## 2. Metadata nào có thể điều khiển UI?

Entity descriptor có một số vùng metadata với mục đích khác nhau:

| Trường | Mục đích | Ví dụ |
| --- | --- | --- |
| `metadata.name` | Định danh kỹ thuật | `payment-service` |
| `metadata.title` | Tên hiển thị thân thiện | `Payment Service` |
| `metadata.labels` | Nhãn phân loại, tìm kiếm và chọn tập entity | `team: payments` |
| `metadata.annotations` | Metadata bổ sung cho plugin, tích hợp hoặc công cụ | `github.com/project-slug` |
| `spec.type` | Phân loại entity theo nghiệp vụ | `service`, `website`, `library` |
| `spec.lifecycle` | Giai đoạn vòng đời | `production`, `experimental` |
| `relations` | Quan hệ được Catalog tính toán | `ownedBy`, `dependsOn`, `providesApi` |

**Annotation** là map key/value dạng chuỗi. Nó phù hợp để cung cấp thông tin cho plugin, chẳng hạn repository slug, TechDocs reference hoặc Kubernetes workload identifier. Annotation không tự động tạo UI; frontend/plugin phải đọc và hiểu đúng key đó.

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-service
  namespace: payments
  title: Payment Service
  annotations:
    backstage.io/techdocs-ref: dir:.
    github.com/project-slug: acme/payment-service
    backstage.io/kubernetes-id: payment-service
    backstage.io/kubernetes-namespace: payments
  labels:
    acme.org/team: payments
    acme.org/tier: critical
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
~~~

Trong ví dụ:

- `backstage.io/techdocs-ref` cho biết vị trí nguồn tài liệu TechDocs.
- `github.com/project-slug` xác định repository GitHub theo dạng `organization/repository`.
- `backstage.io/kubernetes-id` là định danh workload để Kubernetes plugin tìm tài nguyên tương ứng.
- `backstage.io/kubernetes-namespace` giới hạn namespace Kubernetes nếu plugin và cấu hình backend sử dụng key này.
- Labels `acme.org/team` và `acme.org/tier` là quy ước phân loại riêng của tổ chức.

Chỉ dùng annotation đã được plugin/tích hợp tài liệu hóa khi có thể. Với annotation riêng, hãy đặt namespace thuộc quyền kiểm soát của tổ chức, mô tả kiểu và ý nghĩa của giá trị, rồi thống nhất cách producer và consumer xử lý.

## 3. Annotation là tín hiệu metadata, không phải bảo đảm tích hợp

Annotation giúp trả lời câu hỏi **entity có khai báo liên kết với hệ thống này không?** Nó không tự trả lời được:

- Plugin backend đã được cài và đăng ký chưa?
- Integration đã có credential hợp lệ chưa?
- Backend có truy cập được hệ thống ngoài không?
- Repository/workload/dashboard có còn tồn tại không?
- Người dùng hiện tại có quyền xem dữ liệu đó không?

Ví dụ entity có `github.com/project-slug: acme/payment-service` nhưng GitHub integration chưa được cấu hình hoặc token đã hết hạn. Tab GitHub có thể phù hợp để hiển thị, nhưng dữ liệu vẫn có thể lỗi khi tải.

Tương tự, có `backstage.io/kubernetes-id` không có nghĩa Kubernetes plugin đã kết nối được cluster. Backend có thể thiếu cluster, credential, RBAC hoặc cấu hình label selector.

Vì vậy, hãy xem annotation như **metadata định tuyến hoặc khai báo liên kết**. Plugin cần thực hiện kiểm tra capability/health ở phía backend khi cần và UI cần xử lý trạng thái loading, empty, error và unavailable.

~~~mermaid
flowchart TD
    E["Catalog entity"] --> A{"Có annotation cần thiết?"}
    A -->|Không| H["Ẩn nội dung tùy chọn<br/>hoặc hướng dẫn cấu hình"]
    A -->|Có| B{"Backend integration sẵn sàng?"}
    B -->|Không| U["Hiển thị trạng thái unavailable"]
    B -->|Có| P{"User có quyền truy cập?"}
    P -->|Không| F["Ẩn hoặc hiển thị forbidden"]
    P -->|Có| D["Render tab/card<br/>và tải dữ liệu"]
~~~

## 4. Dùng EntitySwitch để render có điều kiện

Entity page của Backstage thường được cấu hình bằng `EntityLayout` và các route/tab. `EntitySwitch` cùng `EntitySwitch.Case` cho phép chọn nội dung dựa trên predicate nhận entity hiện tại.

Một predicate có thể kiểm tra:

- Kind của entity.
- Annotation cụ thể có tồn tại hay không.
- Spec field có giá trị phù hợp hay không.
- Entity có thuộc loại service hoặc lifecycle cụ thể không.
- Một điều kiện tùy chỉnh do tổ chức định nghĩa.

### 4.1. Chỉ hiển thị tab TechDocs khi có tài liệu

TechDocs có predicate dựng sẵn `isTechDocsAvailable` để xác định entity có cấu hình TechDocs hay không. Có thể dùng nó để chỉ thêm Docs route khi cần:

~~~tsx
import { EntityLayout } from '@backstage/plugin-catalog';
import { EntitySwitch } from '@backstage/plugin-catalog-react';
import {
  EntityTechdocsContent,
  isTechDocsAvailable,
} from '@backstage/plugin-techdocs';

export const entityPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <EntityAboutCard />
    </EntityLayout.Route>

    <EntitySwitch>
      <EntitySwitch.Case if={isTechDocsAvailable}>
        <EntityLayout.Route path="/docs" title="Docs">
          <EntityTechdocsContent />
        </EntityLayout.Route>
      </EntitySwitch.Case>
    </EntitySwitch>
  </EntityLayout>
);
~~~

Kết quả:

- Entity có TechDocs reference hợp lệ theo predicate sẽ có tab Docs.
- Entity chưa khai báo tài liệu sẽ không có tab Docs.
- Nếu reference tồn tại nhưng TechDocs backend/publisher gặp lỗi, tab vẫn có thể xuất hiện và nội dung cần hiển thị lỗi tải phù hợp.

Predicate xác định tính phù hợp dựa trên entity metadata; nó không thay thế kiểm tra khả dụng của TechDocs backend.

### 4.2. Predicate tùy chỉnh dựa trên annotation

Với annotation của tổ chức, có thể tự định nghĩa predicate:

~~~tsx
import type { Entity } from '@backstage/catalog-model';
import { EntityLayout } from '@backstage/plugin-catalog';
import { EntitySwitch } from '@backstage/plugin-catalog-react';

const hasGithubProject = (entity: Entity) =>
  Boolean(entity.metadata.annotations?.['github.com/project-slug']);

const isProductionService = (entity: Entity) =>
  entity.kind.toLocaleLowerCase('en-US') === 'component' &&
  entity.spec?.lifecycle === 'production' &&
  entity.spec?.type === 'service';

export const integrationRoutes = (
  <EntitySwitch>
    <EntitySwitch.Case if={hasGithubProject}>
      <EntityLayout.Route path="/repository" title="Repository">
        <RepositoryOverview />
      </EntityLayout.Route>
    </EntitySwitch.Case>

    <EntitySwitch.Case if={isProductionService}>
      <EntityLayout.Route path="/operations" title="Operations">
        <ProductionOperations />
      </EntityLayout.Route>
    </EntitySwitch.Case>
  </EntitySwitch>
);
~~~

`hasGithubProject` kiểm tra annotation; `isProductionService` kiểm tra kind và spec. Cả hai chỉ quyết định route có được render cho entity hiện tại hay không. `RepositoryOverview` và `ProductionOperations` vẫn phải tải dữ liệu qua API phù hợp và xử lý lỗi.

### 4.3. Kết hợp nhiều điều kiện

Có thể kết hợp điều kiện để tab chỉ xuất hiện khi entity vừa là Component vừa có annotation:

~~~tsx
const hasKubernetesWorkload = (entity: Entity) =>
  entity.kind.toLocaleLowerCase('en-US') === 'component' &&
  Boolean(entity.metadata.annotations?.['backstage.io/kubernetes-id']);
~~~

Nếu predicate phức tạp, hãy tách thành hàm có tên và kiểm thử riêng. Tránh nhúng nhiều điều kiện dài vào JSX vì sẽ khó đọc và khó xác định vì sao một tab không xuất hiện.

## 5. Điều khiển card và nội dung trong component

Không phải mọi điều kiện đều cần ẩn cả route. Có thể chỉ ẩn một card hoặc hiển thị Empty State bên trong trang.

Ví dụ component đọc entity:

~~~tsx
import { useEntity } from '@backstage/plugin-catalog-react';

export function RepositoryCard() {
  const { entity } = useEntity();
  const projectSlug =
    entity.metadata.annotations?.['github.com/project-slug'];

  if (!projectSlug) {
    return null;
  }

  return <GithubRepositoryCard projectSlug={projectSlug} />;
}
~~~

Khi component được dùng trong Entity Page, `useEntity` cung cấp entity hiện tại. Nếu annotation không tồn tại, card không render. Component con chỉ nhận slug và dùng GitHub integration/API để lấy dữ liệu.

Nếu muốn giải thích vì sao card không xuất hiện, có thể dùng Empty State:

~~~tsx
export function ObservabilityCard() {
  const { entity } = useEntity();
  const dashboardId =
    entity.metadata.annotations?.['acme.org/observability-dashboard'];

  if (!dashboardId) {
    return (
      <EmptyState
        title="Chưa liên kết dashboard"
        description="Nhóm sở hữu có thể bổ sung annotation dashboard vào descriptor."
      />
    );
  }

  return <DashboardPanel dashboardId={dashboardId} />;
}
~~~

Ẩn card phù hợp khi phần nội dung không liên quan tới entity. Empty State phù hợp khi người dùng cần biết bước tiếp theo để bật tích hợp. Hãy chọn một hành vi nhất quán trong toàn portal.

## 6. Các annotation phổ biến cho tích hợp Catalog UI

| Annotation | Giá trị ví dụ | Tích hợp/ý nghĩa |
| --- | --- | --- |
| `backstage.io/techdocs-ref` | `dir:.` | Nguồn tài liệu TechDocs |
| `github.com/project-slug` | `acme/payment-service` | GitHub organization/repository |
| `backstage.io/kubernetes-id` | `payment-service` | Định danh workload cho Kubernetes plugin |
| `backstage.io/kubernetes-namespace` | `payments` | Namespace Kubernetes liên quan |
| `backstage.io/kubernetes-label-selector` | `app=payment-service` | Selector để tìm workload phù hợp |
| `backstage.io/source-location` | `url:https://github.com/acme/payment-service` | Vị trí mã nguồn |
| `backstage.io/managed-by-location` | URL location | Location đang quản lý entity trong Catalog |
| `backstage.io/managed-by-origin-location` | URL nguồn ban đầu | Nguồn gốc quản lý entity |

Hai annotation `backstage.io/managed-by-location` và `backstage.io/managed-by-origin-location` là metadata quản lý do Catalog tạo ra trong entity đầu ra; không tự đặt chúng trong descriptor để điều khiển UI. Các plugin có thể sử dụng annotation khác nhau và có thể thay đổi theo phiên bản. Kiểm tra tài liệu plugin đang cài trước khi chuẩn hóa key cho toàn tổ chức.

### 6.1. TechDocs

Descriptor có thể khai báo:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

`dir:.` thường chỉ thư mục tài liệu liên quan tới repository/location chứa descriptor. TechDocs plugin dùng reference này để tìm và hiển thị tài liệu. Cần có cấu trúc TechDocs hợp lệ, chẳng hạn `mkdocs.yml`, và backend builder/publisher được cấu hình.

### 6.2. GitHub

Descriptor có thể khai báo:

~~~yaml
metadata:
  annotations:
    github.com/project-slug: acme/payment-service
~~~

GitHub plugin dùng slug này để liên kết Component với repository. Các tab như Pull Requests, Issues hoặc Actions chỉ hữu ích khi plugin tương ứng được cài, GitHub integration hoạt động và token có quyền cần thiết.

### 6.3. Kubernetes

Descriptor có thể khai báo:

~~~yaml
metadata:
  annotations:
    backstage.io/kubernetes-id: payment-service
    backstage.io/kubernetes-namespace: payments
    backstage.io/kubernetes-label-selector: app=payment-service
~~~

Kubernetes plugin dùng annotation để liên kết entity với workload. Backend phải có cluster configuration và credential đủ quyền đọc tài nguyên cần thiết. Không nên cho phép người dùng sửa annotation tùy ý rồi dùng giá trị đó làm selector truy vấn mọi namespace/cluster mà không kiểm soát phạm vi.

## 7. Kiểm tra khả năng tích hợp ở runtime

Annotation cho biết entity khai báo liên kết. Một số tích hợp còn cần xác minh backend capability trước khi hiển thị dữ liệu.

Ví dụ, một plugin Observability có thể cần:

1. Entity có annotation `acme.org/observability-dashboard`.
2. Backend plugin Observability được cài và đăng ký.
3. Cấu hình datasource hợp lệ.
4. Backend truy cập được datasource.
5. User có quyền xem dashboard tương ứng.

Có thể thiết kế endpoint capability riêng ở backend, ví dụ `GET /api/observability/capabilities`, để trả trạng thái không nhạy cảm:

~~~json
{
  "available": true,
  "features": {
    "dashboards": true,
    "alerts": false
  }
}
~~~

Đây là API minh họa do plugin tự xây dựng, không phải endpoint chuẩn của Backstage. Endpoint chỉ nên trả capability cần cho UI; không trả URL nội bộ nhạy cảm, credential, token hoặc cấu hình secret.

### 7.1. Kết hợp annotation và capability

Điều kiện hiển thị dashboard có thể là:

~~~text
show dashboard =
  entity có annotation dashboard-id
  AND plugin backend đã cấu hình datasource
  AND API capability cho biết dashboards được bật
~~~

Annotation gắn dashboard cụ thể với entity; capability xác nhận plugin có thể phục vụ loại nội dung đó. Khi API capability trả unavailable, UI nên hiển thị thông báo tạm thời hoặc ẩn card theo quy ước UX, không tự tạo URL giả.

### 7.2. Không kiểm tra capability bằng secret ở frontend

Frontend không được đọc client secret, GitHub token, Kubernetes credential hoặc datasource password để xác định tích hợp đã sẵn sàng. Backend giữ credential và cung cấp API có xác thực. Frontend gọi API bằng `FetchApi` hoặc client plugin tương ứng, rồi xử lý response.

Ví dụ một component kiểm tra capability endpoint:

~~~tsx
import { useEffect, useState } from 'react';
import {
  fetchApiRef,
  useApi,
} from '@backstage/core-plugin-api';

type ObservabilityCapabilities = {
  available: boolean;
  features: {
    dashboards: boolean;
  };
};

export function DashboardCapability({
  dashboardId,
}: {
  dashboardId: string;
}) {
  const fetchApi = useApi(fetchApiRef);
  const [state, setState] = useState<
    'loading' | 'ready' | 'unavailable' | 'forbidden' | 'error'
  >('loading');

  useEffect(() => {
    let cancelled = false;

    fetchApi
      .fetch('/api/observability/capabilities')
      .then(async response => {
        if (response.status === 403) {
          if (!cancelled) {
            setState('forbidden');
          }
          return undefined;
        }
        if (!response.ok) {
          throw new Error(`Capability request failed: ${response.status}`);
        }
        return (await response.json()) as ObservabilityCapabilities;
      })
      .then(capabilities => {
        if (cancelled || !capabilities) {
          return;
        }
        setState(
          capabilities.available && capabilities.features.dashboards
            ? 'ready'
            : 'unavailable',
        );
      })
      .catch(() => {
        if (!cancelled) {
          setState('error');
        }
      });

    return () => {
      cancelled = true;
    };
  }, [fetchApi]);

  if (state === 'loading') {
    return <Progress />;
  }
  if (state === 'forbidden') {
    return <AccessDenied />;
  }
  if (state === 'unavailable') {
    return <EmptyState title="Dashboard chưa khả dụng" />;
  }
  if (state === 'error') {
    return <ErrorPanel />;
  }

  return <DashboardPanel dashboardId={dashboardId} />;
}
~~~

Các component `Progress`, `AccessDenied`, `EmptyState`, `ErrorPanel` và `DashboardPanel` là UI của ứng dụng cần được triển khai hoặc thay bằng component có sẵn. Ví dụ chỉ minh họa cách dùng FetchApi và phân biệt trạng thái; endpoint capability phải xác thực request, kiểm tra quyền và không trả secret.

## 8. Trạng thái loading, empty, error và unavailable

Một tích hợp có điều kiện thường có nhiều trạng thái:

| Trạng thái | Ý nghĩa | UI phù hợp |
| --- | --- | --- |
| Không có annotation | Entity chưa khai báo liên kết | Ẩn card hoặc hướng dẫn cấu hình |
| Loading | Đang kiểm tra capability/tải dữ liệu | Progress indicator hoặc skeleton |
| Available + có dữ liệu | Tích hợp sẵn sàng | Render card/tab |
| Available + không có dữ liệu | Tích hợp hoạt động nhưng chưa có bản ghi | Empty State |
| Unavailable | Backend/plugin/datasource chưa sẵn sàng | Thông báo tạm thời, chỉ dẫn owner |
| Error | Request thất bại hoặc không hợp lệ | Error panel và hành động thử lại |
| Forbidden | User không có quyền | Thông báo quyền hoặc ẩn nội dung nhạy cảm theo policy |

Không nên coi mọi lỗi là “không có annotation”. Nếu backend trả 403, UI không nên hiển thị Empty State như thể dữ liệu chưa được cấu hình; đó là trạng thái quyền truy cập. Nếu backend trả 503, người dùng cần biết dịch vụ tích hợp tạm thời không khả dụng.

## 9. Annotation và permission có vai trò khác nhau

Đây là ranh giới quan trọng khi xây dựng Catalog UI:

| Cơ chế | Quyết định | Có bảo vệ dữ liệu không? |
| --- | --- | --- |
| Annotation predicate | Entity có khai báo tích hợp/nội dung hay không | Không |
| Kind/spec predicate | Entity thuộc loại nào, lifecycle nào | Không |
| Integration capability | Plugin/datasource có khả năng phục vụ nội dung hay không | Không thay authorization |
| Permission Framework | User được phép thực hiện/đọc hành động hoặc resource nào | Có, khi backend plugin thực thi decision |
| Backend API authorization | Request thực tế có được phép truy cập dữ liệu không | Có |

Ví dụ entity có annotation `github.com/project-slug` không có nghĩa mọi user đều được xem repository private. GitHub backend integration phải sử dụng credential hợp lệ và permission phù hợp. Tương tự, entity có Kubernetes annotation không cho phép mọi user xem Secret hoặc Pod logs.

Không bao giờ dùng đoạn code frontend như:

~~~tsx
if (entity.metadata.annotations?.['acme.org/admin'] === 'true') {
  return <DeleteProductionButton />;
}
~~~

để làm cơ chế cấp quyền. Nếu cần hiển thị nút Delete, dùng Permission Framework để quyết định UX; khi người dùng gọi API, backend vẫn phải kiểm tra permission và authorization ở hệ thống đích.

## 10. Tổ chức Entity Page cho nhiều loại entity

Không phải entity nào cũng cần cùng một layout. Có thể dùng `EntitySwitch` để phân biệt kind và điều kiện:

~~~tsx
import type { Entity } from '@backstage/catalog-model';
import { EntityLayout } from '@backstage/plugin-catalog';
import { EntitySwitch } from '@backstage/plugin-catalog-react';
import {
  EntityTechdocsContent,
  isTechDocsAvailable,
} from '@backstage/plugin-techdocs';

const isComponent = (entity: Entity) =>
  entity.kind.toLocaleLowerCase('en-US') === 'component';

const isApi = (entity: Entity) =>
  entity.kind.toLocaleLowerCase('en-US') === 'api';

export const entityContent = (
  <EntityLayout>
    <EntitySwitch>
      <EntitySwitch.Case if={isComponent}>
        <EntityLayout.Route path="/" title="Overview">
          <ComponentOverview />
        </EntityLayout.Route>
        <EntityLayout.Route path="/dependencies" title="Dependencies">
          <ComponentDependencies />
        </EntityLayout.Route>
      </EntitySwitch.Case>

      <EntitySwitch.Case if={isApi}>
        <EntityLayout.Route path="/" title="Overview">
          <ApiOverview />
        </EntityLayout.Route>
        <EntityLayout.Route path="/definition" title="Definition">
          <ApiDefinition />
        </EntityLayout.Route>
      </EntitySwitch.Case>
    </EntitySwitch>

    <EntitySwitch>
      <EntitySwitch.Case if={isTechDocsAvailable}>
        <EntityLayout.Route path="/docs" title="Docs">
          <EntityTechdocsContent />
        </EntityLayout.Route>
      </EntitySwitch.Case>
    </EntitySwitch>
  </EntityLayout>
);
~~~

Ví dụ trên minh họa cấu trúc điều kiện theo kind và TechDocs. Các component `ComponentOverview`, `ApiOverview`, `ApiDefinition` và `ComponentDependencies` là component của ứng dụng cần được triển khai hoặc thay bằng component/plugin thực tế. Import và vị trí route cần đối chiếu với phiên bản `@backstage/plugin-catalog` đang sử dụng.

### 10.1. Tổ chức tab theo capability

Một trang Component có thể gồm:

| Tab/Card | Điều kiện gợi ý |
| --- | --- |
| Overview | Mọi Component |
| Docs | TechDocs predicate trả true |
| Repository | Có `github.com/project-slug` |
| Kubernetes | Có Kubernetes identifier và plugin hỗ trợ |
| CI/CD | Có pipeline identifier và CI plugin được cấu hình |
| Observability | Có dashboard ID và capability dashboard |
| API | Có relation `providesApi` hoặc `consumesApi` |

Hãy ưu tiên component có sẵn của Backstage/plugin chính thức khi chúng đáp ứng nhu cầu. Chỉ viết predicate và card riêng khi tổ chức có metadata hoặc workflow đặc thù.

## 11. Thiết kế annotation riêng cho tổ chức

Khi tích hợp nội bộ không có annotation chuẩn, có thể định nghĩa convention riêng. Ví dụ:

~~~yaml
metadata:
  annotations:
    acme.org/observability-dashboard: payments-prod
    acme.org/ci-pipeline: payments-service-main
    acme.org/runbook-ref: docs://payments/runbook
~~~

Một convention tốt cần:

- Có prefix thuộc quyền kiểm soát của tổ chức, ví dụ `acme.org/`.
- Đặt tên key theo chức năng, không gắn chặt vào tên component React.
- Quy định kiểu và format value.
- Xác định producer nào được phép ghi annotation.
- Xác định consumer/plugin nào đọc annotation.
- Quy định hành vi khi annotation thiếu, sai định dạng hoặc trỏ tới tài nguyên không tồn tại.
- Không lưu credential, token, mật khẩu, thông tin cá nhân nhạy cảm hoặc dữ liệu bí mật.

Nếu annotation chứa URL, không render URL tùy ý thành iframe hoặc tự động gọi backend. Hãy kiểm tra scheme, hostname và allowlist; chống open redirect, SSRF và nội dung độc hại. Với dashboard, thường an toàn hơn khi lưu một ID/slug rồi backend ánh xạ sang URL từ cấu hình tin cậy.

### 11.1. Kiểm tra dữ liệu annotation

Có thể validate format ngay trong pipeline hoặc custom entity processor. Ví dụ:

~~~ts
function getDashboardId(entity: Entity): string | undefined {
  const value =
    entity.metadata.annotations?.['acme.org/observability-dashboard'];

  if (!value || !/^[a-z0-9][a-z0-9-]{0,62}$/.test(value)) {
    return undefined;
  }

  return value;
}
~~~

Ví dụ chỉ chấp nhận slug chữ thường, số và dấu gạch ngang. Quy tắc thực tế phải phù hợp ID của hệ thống dashboard. Nếu giá trị sai, không tạo link tùy tiện; hiển thị trạng thái cấu hình không hợp lệ và ghi log phù hợp ở backend.

## 12. Kiểm thử điều kiện hiển thị

Mỗi predicate nên có test cho các trường hợp có/không có metadata:

~~~ts
describe('hasGithubProject', () => {
  it('returns true when the GitHub project annotation exists', () => {
    const entity = {
      apiVersion: 'backstage.io/v1alpha1',
      kind: 'Component',
      metadata: {
        name: 'payment-service',
        annotations: {
          'github.com/project-slug': 'acme/payment-service',
        },
      },
    };

    expect(hasGithubProject(entity)).toBe(true);
  });

  it('returns false when the annotation is missing', () => {
    const entity = {
      apiVersion: 'backstage.io/v1alpha1',
      kind: 'Component',
      metadata: { name: 'payment-service' },
    };

    expect(hasGithubProject(entity)).toBe(false);
  });
});
~~~

Ngoài predicate, cần kiểm thử:

1. Entity có annotation hợp lệ nhưng backend integration chưa cấu hình.
2. Annotation tồn tại nhưng resource bên ngoài đã bị xóa.
3. Backend integration trả 401/403/429/503.
4. User có và không có quyền truy cập resource.
5. Entity có annotation sai format hoặc hostname ngoài allowlist.
6. Entity kind khác nhưng vô tình có annotation cùng tên.
7. Entity được cập nhật annotation sau khi đã xuất hiện trong Catalog.

Test predicate chỉ chứng minh logic hiển thị. Cần integration test hoặc API test để chứng minh plugin backend và permission hoạt động đúng.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Tab Docs không xuất hiện | Thiếu `backstage.io/techdocs-ref` hoặc predicate không nhận entity | Kiểm tra annotation và TechDocs helper |
| Tab GitHub xuất hiện nhưng không tải dữ liệu | Thiếu integration/token hoặc repository slug sai | Kiểm tra GitHub integration và quyền API |
| Kubernetes tab trống | Identifier/namespace/selector sai hoặc backend không truy cập cluster | Kiểm tra annotation, cluster config và RBAC |
| Card bị ẩn dù annotation có | Key sai chính tả, predicate kiểm tra sai kind hoặc value | Log entity metadata ở môi trường dev và test predicate |
| Tab xuất hiện dù integration lỗi | Predicate chỉ kiểm tra annotation | Bổ sung capability/readiness state và error handling |
| UI hiển thị dữ liệu nhạy cảm | Dựa vào annotation thay cho permission | Enforce authorization ở backend và hệ thống đích |
| Link mở host ngoài dự kiến | Render annotation URL không validate | Dùng ID/slug, allowlist host và kiểm tra scheme |
| UI nhấp nháy khi tải | Không quản lý loading state | Hiển thị skeleton/loading hoặc trì hoãn render |
| Mọi lỗi đều thành Empty State | Gộp 403/503 với trường hợp không có dữ liệu | Phân biệt forbidden, unavailable, error và empty |

## 14. Nguyên tắc thiết kế cho DEVOPS_BACKSTAGE

1. **Dùng annotation có tài liệu:** ưu tiên key chuẩn của plugin; annotation riêng phải có convention và owner.
2. **Predicate đơn giản, có tên:** mỗi điều kiện hiển thị nên dễ đọc và kiểm thử.
3. **Chỉ render nội dung phù hợp:** không tạo tab trống cho tích hợp entity không sử dụng.
4. **Tách metadata khỏi capability:** annotation cho biết entity khai báo liên kết; backend kiểm tra plugin và datasource thật sự sẵn sàng.
5. **Xử lý trạng thái đầy đủ:** loading, empty, unavailable, error và forbidden phải khác nhau.
6. **Không coi annotation là quyền:** UI gating chỉ phục vụ trải nghiệm; backend API phải enforce permission.
7. **Không đưa secret vào metadata:** annotation/label có thể xuất hiện trong Catalog API và giao diện.
8. **Validate URL và identifier:** tránh open redirect, SSRF và truy vấn tài nguyên ngoài phạm vi.
9. **Tái sử dụng plugin chính thức:** dùng predicate/card có sẵn trước khi tự viết UI tích hợp.
10. **Kiểm thử nhiều loại entity:** Component, API, System, Group và các entity có metadata không đầy đủ.

## 15. Bài thực hành định hướng

Hãy tùy biến trang entity cho một Component `payment-service` trong DEVOPS_BACKSTAGE:

1. Thêm `backstage.io/techdocs-ref: dir:.` để khai báo TechDocs.
2. Thêm `github.com/project-slug: acme/payment-service` để liên kết repository.
3. Thêm Kubernetes annotations phù hợp với workload đang chạy.
4. Dùng `isTechDocsAvailable` để chỉ hiển thị tab Docs khi entity có TechDocs.
5. Viết predicate `hasGithubProject` và chỉ hiển thị tab Repository khi có slug.
6. Viết predicate Kubernetes và xử lý trường hợp annotation có nhưng backend chưa kết nối cluster.
7. Tạo annotation riêng `acme.org/observability-dashboard` và kiểm tra format ID.
8. Tạo capability endpoint cho Observability plugin; UI chỉ hiển thị dashboard khi entity có ID và capability bật.
9. Kiểm tra loading, empty, error, unavailable và forbidden states.
10. Gọi trực tiếp backend API bằng user không có quyền để xác minh annotation không cấp quyền truy cập.
11. Viết unit test cho các predicate và integration test cho API/plugin.

**Kết quả mong đợi:** người học có thể thiết kế Entity Page linh hoạt, dùng annotation và capability để quyết định nội dung phù hợp, tận dụng EntitySwitch/predicates, đồng thời giữ đúng ranh giới giữa hiển thị giao diện và bảo vệ dữ liệu.

## Tài liệu tham khảo

- [Backstage – Customizing the Entity Page](https://backstage.io/docs/features/software-catalog/catalog-customization/)
- [Backstage – Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Entity References and Metadata](https://backstage.io/docs/features/software-catalog/references/)
- [Backstage – TechDocs: Add to Entity Page](https://backstage.io/docs/features/techdocs/adding-techdocs-to-the-entity-page/)
- [Backstage – Kubernetes Plugin](https://backstage.io/docs/features/kubernetes/)
- [Backstage – GitHub Integration](https://backstage.io/docs/integrations/github/locations/)
- [Backstage – Frontend Authorization](https://backstage.io/docs/permissions/frontend-integration/)
