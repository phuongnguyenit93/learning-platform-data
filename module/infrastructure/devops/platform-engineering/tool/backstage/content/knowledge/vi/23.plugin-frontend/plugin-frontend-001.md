# Thiết kế trang, card hoặc khả năng dùng chung cho plugin

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chọn đúng hình thức giao diện: trang độc lập, card trên Catalog entity hay tab nội dung chi tiết.
- Tổ chức frontend plugin theo Frontend System mới của Backstage.
- Tạo trang bằng `PageBlueprint` và liên kết bằng route reference.
- Tạo entity card bằng `EntityCardBlueprint` và tab nội dung bằng `EntityContentBlueprint`.
- Xây dựng component dùng chung theo hướng tách logic dữ liệu khỏi giao diện.
- Cung cấp Utility API để các plugin khác sử dụng một khả năng chung.
- Dùng Backstage UI để tạo trải nghiệm nhất quán và có thể truy cập.
- Thiết kế loading, empty, error và permission states.
- Kiểm thử component, extension và luồng điều hướng.

## 1. Bắt đầu từ nhu cầu của người dùng

Trong **DEVOPS_BACKSTAGE**, frontend plugin đưa các khả năng của developer portal tới đúng vị trí mà lập trình viên cần. Một tính năng có thể là trang tổng quan deployment, card hiển thị trạng thái build trên trang Component, hoặc một API dùng chung để nhiều plugin lấy thông tin deployment theo cùng một cách.

Không phải tính năng nào cũng cần một trang riêng. Một trang mới có thể làm tăng số mục điều hướng và khiến người dùng phải rời khỏi ngữ cảnh của service. Ngược lại, một card nhỏ không phù hợp để chứa quy trình nhiều bước hoặc bảng dữ liệu lớn. Hãy xác định người dùng đang làm việc ở cấp độ toàn portal hay đang xem một entity cụ thể trước khi chọn cách trình bày.

| Hình thức | Dùng khi | Ví dụ trong developer portal |
| --- | --- | --- |
| **Trang độc lập** | Người dùng cần làm việc trên nhiều entity hoặc thực hiện một workflow cấp portal | Trang xem các deployment trên nhiều cluster |
| **Entity card** | Cần hiển thị vài thông tin quan trọng ngay trên trang Component | Card trạng thái deployment, owner hoặc cảnh báo |
| **Entity content/tab** | Người dùng cần xem nội dung chi tiết gắn với một entity | Tab Deployment hiển thị rollout, events và lịch sử |
| **Component dùng chung** | Nhiều trang/card cần cùng một cách hiển thị hoặc tương tác | Status badge, bảng tài nguyên, empty state |
| **Utility API** | Nhiều plugin cần dùng chung logic hoặc kết nối dữ liệu | Client lấy deployment summary từ backend |

Các hình thức này có thể kết hợp. Một trang deployment tổng quan có thể dùng chung status component với entity card; cả hai cùng gọi một Utility API để tránh tạo hai cách lấy dữ liệu khác nhau.

## 2. Frontend System mới và cấu trúc plugin

Backstage frontend plugin đóng gói chức năng cho ứng dụng như trang, navigation, API, entity cards và các extension của plugin khác. Trong Frontend System mới, plugin được tạo bằng `createFrontendPlugin` và cung cấp chức năng thông qua các extension. Ứng dụng có thể phát hiện extension, lắp ghép chúng và cho phép integrator cấu hình vị trí hoặc hành vi.

Một cấu trúc package có thể dùng:

~~~text
plugins/
└── deployment/
    ├── dev/
    │   └── index.ts
    ├── src/
    │   ├── components/
    │   │   ├── DeploymentOverviewPage/
    │   │   ├── DeploymentSummaryCard/
    │   │   └── DeploymentDetailsContent/
    │   ├── api/
    │   │   └── DefaultDeploymentApi.ts
    │   ├── routes.ts
    │   ├── plugin.ts
    │   └── index.ts
    └── package.json
~~~

`plugin.ts` định nghĩa plugin và extension; `components/` chứa React component; `routes.ts` định nghĩa route reference; `api/` chứa implementation của API. Nếu API hoặc component cần được plugin khác sử dụng, hãy cân nhắc tách public contract sang package `deployment-react` hoặc package shared phù hợp.

### 2.1. Tạo plugin và export mặc định

Trong Backstage monorepo, có thể bắt đầu bằng:

~~~bash
yarn new
~~~

Chọn loại plugin và khai báo ID. Plugin frontend hiện đại dùng ID chữ thường, phân cách bằng dấu gạch ngang. Ví dụ `deployment-overview`.

Plugin instance:

~~~ts
// src/plugin.ts
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';

export const deploymentOverviewPlugin = createFrontendPlugin({
  pluginId: 'deployment-overview',
  extensions: [],
});
~~~

Package entry point:

~~~ts
// src/index.ts
export { deploymentOverviewPlugin as default } from './plugin';
~~~

Mỗi package frontend plugin nên export plugin instance dưới dạng default export. App có thể cài package mà không phải biết tên biến nội bộ của plugin.

Các đoạn code trong bài minh họa từng extension độc lập. Trong plugin thực tế, hãy gom page, card, content và API extensions vào cùng một mảng `extensions` của một plugin instance thay vì khai báo nhiều default export trong cùng package.

**Lưu ý về scaffolding:** tài liệu Backstage hiện hành cho biết template plugin do `yarn new` tạo vẫn có thể dùng wiring của frontend system cũ. Nếu mục tiêu là Frontend System mới, hãy kiểm tra code scaffold và chuyển phần plugin wiring sang `createFrontendPlugin` cùng các blueprint tương ứng trước khi phát hành.

## 3. Thiết kế trang độc lập bằng PageBlueprint

Trang độc lập phù hợp khi chức năng có phạm vi rộng hơn một Component. Ví dụ, nhóm Platform cần xem trạng thái rollout của nhiều service, lọc theo cluster, namespace, owner và môi trường. Một trang tổng quan giúp người dùng xử lý công việc xuyên entity tại một nơi.

### 3.1. Tạo route reference

Route reference biểu diễn một đích điều hướng mà không buộc plugin phải biết URL cuối cùng. App integrator có thể thay đổi path hoặc liên kết route của hai plugin mà không phải sửa logic tạo link.

~~~ts
// src/routes.ts
import { createRouteRef } from '@backstage/frontend-plugin-api';

export const deploymentOverviewRouteRef = createRouteRef();
~~~

### 3.2. Đăng ký PageBlueprint

~~~tsx
// src/plugin.ts
import {
  createFrontendPlugin,
  PageBlueprint,
} from '@backstage/frontend-plugin-api';

import { deploymentOverviewRouteRef } from './routes';

export const deploymentOverviewPage = PageBlueprint.make({
  params: {
    path: '/deployments',
    routeRef: deploymentOverviewRouteRef,
    title: 'Deployments',
    loader: async () => {
      const { DeploymentOverviewPage } = await import(
        './components/DeploymentOverviewPage'
      );
      return <DeploymentOverviewPage />;
    },
  },
});

export default createFrontendPlugin({
  pluginId: 'deployment-overview',
  extensions: [deploymentOverviewPage],
  routes: {
    root: deploymentOverviewRouteRef,
  },
});
~~~

`PageBlueprint` tạo một page extension cho route. `title` xuất hiện trong page header và có thể dùng làm metadata điều hướng. `loader` tải component theo cơ chế lazy loading để phần code của trang chỉ được tải khi người dùng mở trang.

Có thể export named extension trong file nội bộ để test, nhưng package entry point vẫn chỉ cần export plugin instance mặc định. Không đưa extension nội bộ thành public API nếu consumer không cần truy cập trực tiếp.

### 3.3. Tổ chức nội dung trang

Một trang deployment overview có thể được chia thành:

- Bộ lọc cluster, namespace, owner và trạng thái.
- Tổng quan số lượng deployment thành công, đang chạy và thất bại.
- Bảng các service có rollout gần đây.
- Khu vực lỗi hoặc cảnh báo cần xử lý.
- Link mở Catalog entity tương ứng.

Đặt bộ lọc và thông tin tổng quan ở đầu trang để người dùng hiểu phạm vi dữ liệu. Bảng chi tiết nên có phân trang hoặc tải theo nhu cầu khi số deployment lớn. Không tải toàn bộ cluster resources vào trình duyệt chỉ để hiển thị vài dòng đầu tiên.

### 3.4. Cấu hình path tại app level

Plugin cung cấp path mặc định, nhưng app có thể điều chỉnh extension configuration. Ví dụ:

~~~yaml
app:
  extensions:
    - page:deployment-overview:
        config:
          path: /platform/deployments
~~~

ID extension được hình thành từ kind, namespace và tên extension. Khi thay đổi path hoặc title, cần kiểm tra các link nội bộ và route binding đang sử dụng route reference đó.

## 4. Dùng route reference để điều hướng giữa plugin

Không nên hard-code URL của plugin khác trong component. Nếu plugin Deployment muốn mở Catalog entity hoặc plugin Scaffolder, route reference giúp app quyết định đích điều hướng thực tế.

### 4.1. Expose route cho plugin khác

Plugin cung cấp route có thể expose route reference qua thuộc tính `routes`:

~~~ts
export default createFrontendPlugin({
  pluginId: 'deployment-overview',
  extensions: [deploymentOverviewPage],
  routes: {
    root: deploymentOverviewRouteRef,
  },
});
~~~

Component có thể dùng `useRouteRef` để tạo URL:

~~~tsx
import { useRouteRef } from '@backstage/frontend-plugin-api';
import { deploymentOverviewRouteRef } from '../../routes';

export function OpenDeploymentsLink() {
  const getDeploymentPath = useRouteRef(deploymentOverviewRouteRef);

  return <a href={getDeploymentPath()}>View deployments</a>;
}
~~~

### 4.2. Dùng external route để giảm phụ thuộc chéo

Nếu plugin A cần liên kết tới một chức năng thuộc plugin B, plugin A có thể khai báo `ExternalRouteRef` thay vì import trực tiếp route của plugin B. App integrator sẽ bind route tới đích phù hợp.

Ví dụ cấu hình binding trong `app-config.yaml`:

~~~yaml
app:
  routes:
    bindings:
      deployment-overview.catalogEntity: catalog.details
~~~

Tên route binding cụ thể phải khớp với external route và route name mà plugin công bố. Nếu app không bind external route, link có thể không có đích. Có thể bind bằng code khi tạo app thay cho cấu hình YAML.

External route được khai báo trong plugin:

~~~ts
import { createExternalRouteRef } from '@backstage/frontend-plugin-api';

export const catalogEntityRouteRef = createExternalRouteRef({
  params: ['kind', 'namespace', 'name'],
});

// Trong createFrontendPlugin:
externalRoutes: {
  catalogEntity: catalogEntityRouteRef,
},
~~~

Khi tạo link tới entity, kiểm tra route đã được bind vì external route có thể không có target:

~~~tsx
import { useRouteRef } from '@backstage/frontend-plugin-api';

const getCatalogEntityPath = useRouteRef(catalogEntityRouteRef);
const entityPath = getCatalogEntityPath?.({
  kind: 'component',
  namespace: 'default',
  name: 'orders-api',
});

return entityPath ? <a href={entityPath}>Open Component</a> : null;
~~~

Route reference tạo lớp gián tiếp hữu ích cho plugin được chia sẻ giữa nhiều Backstage app. Mỗi app có thể chọn path và trang đích phù hợp với cấu trúc portal của mình.

## 5. Thiết kế entity card

Entity card hiển thị một phần thông tin gắn với Component, API, Resource hoặc entity khác. Card phù hợp với câu hỏi ngắn mà người dùng cần trả lời ngay khi mở trang entity:

- Service đang deploy ở cluster nào?
- Bản release gần nhất thành công hay thất bại?
- Có cảnh báo nào đang mở?
- Ai là owner cần liên hệ?

Một card tốt tập trung vào một mục đích, ưu tiên thông tin quan trọng và cung cấp đường dẫn tới nơi xem chi tiết. Tránh đưa bảng dài, biểu đồ lớn hoặc form nhiều bước vào card nhỏ.

### 5.1. Đăng ký EntityCardBlueprint

Entity card của Frontend System mới được tạo bằng `EntityCardBlueprint` từ `@backstage/plugin-catalog-react/alpha`:

Hai blueprint `EntityCardBlueprint` và `EntityContentBlueprint` hiện được export qua alpha entry point của Catalog React plugin. Kiểm tra phiên bản package trong Backstage app và theo dõi thay đổi API khi nâng cấp.

~~~tsx
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';
import { EntityCardBlueprint } from '@backstage/plugin-catalog-react/alpha';

const deploymentSummaryCard = EntityCardBlueprint.make({
  name: 'deployment-summary',
  params: {
    filter: 'kind:component',
    loader: async () => {
      const { DeploymentSummaryCard } = await import(
        './components/DeploymentSummaryCard'
      );
      return <DeploymentSummaryCard />;
    },
  },
});

export default createFrontendPlugin({
  pluginId: 'deployment-overview',
  extensions: [deploymentSummaryCard],
});
~~~

`filter` giới hạn loại entity mà card được hiển thị. Ví dụ `kind:component` chỉ gắn card vào Component. Có thể dùng điều kiện phù hợp với loại entity mà plugin hỗ trợ.

### 5.2. Đọc entity context trong card

Card có thể lấy entity hiện tại bằng `useEntity`:

~~~tsx
import { useEntity } from '@backstage/plugin-catalog-react';
import { Card, CardBody, CardHeader } from '@backstage/ui';

export function DeploymentSummaryCard() {
  const { entity } = useEntity();
  const cluster =
    entity.metadata.annotations?.['backstage.io/kubernetes-cluster'];
  const namespace =
    entity.metadata.annotations?.['backstage.io/kubernetes-namespace'];

  return (
    <Card>
      <CardHeader>Deployment</CardHeader>
      <CardBody>
        <p>Cluster: {cluster ?? 'Chưa khai báo'}</p>
        <p>Namespace: {namespace ?? 'Chưa khai báo'}</p>
      </CardBody>
    </Card>
  );
}
~~~

Ví dụ trên đọc Catalog metadata để hiển thị ngữ cảnh triển khai. Nếu card cần trạng thái runtime như replica hoặc rollout status, hãy gọi backend API qua Utility API hoặc API client đã được đăng ký. Annotation chỉ là metadata liên kết, không chứng minh workload đang khỏe mạnh.

### 5.3. Khi nào nên dùng EntityContentBlueprint?

Nếu chức năng cần nhiều dữ liệu hoặc thao tác, dùng tab nội dung thay cho card. `EntityContentBlueprint` tạo nội dung cho entity page và có thể đặt trong một tab group:

~~~tsx
import { EntityContentBlueprint } from '@backstage/plugin-catalog-react/alpha';

const deploymentDetailsContent = EntityContentBlueprint.make({
  name: 'deployment-details',
  params: {
    path: 'deployment',
    title: 'Deployment',
    group: 'deployment',
    loader: async () => {
      const { DeploymentDetailsContent } = await import(
        './components/DeploymentDetailsContent'
      );
      return <DeploymentDetailsContent />;
    },
  },
});
~~~

Entity content là phần nội dung của entity page, không phải một page độc lập. Nó đã nằm trong router adapter của entity page nên không cần khai báo thêm page router bên trong tab. `group` có thể gom các tab theo chủ đề như Overview, Quality hoặc Deployment.

### 5.4. Card hay tab?

| Nhu cầu | Nên dùng |
| --- | --- |
| Hiển thị 2–4 thuộc tính quan trọng | Entity card |
| Hiển thị trạng thái hiện tại và một link hành động | Entity card |
| Danh sách events dài hoặc lịch sử rollout | Entity content/tab |
| Form thay đổi cấu hình hoặc workflow nhiều bước | Entity content/tab hoặc trang độc lập |
| Nội dung không gắn với một entity cụ thể | Trang độc lập |

Card và tab có thể cùng tồn tại: card tóm tắt trạng thái, tab Deployment chứa chi tiết. Dùng cùng component hoặc API contract để dữ liệu hiển thị nhất quán.

## 6. Xây dựng component dùng chung

Một component dùng chung nên thể hiện một khái niệm giao diện có thể tái sử dụng mà không mang theo phụ thuộc vào một trang cụ thể. Ví dụ:

- `DeploymentStatusBadge` nhận trạng thái và hiển thị nhãn.
- `ResourceTable` nhận danh sách resource và cột cần hiển thị.
- `OwnerLink` nhận entity reference và tạo link tới owner.
- `LoadingPanel`, `EmptyState` và `ErrorPanel` dùng chung giữa các trang.

Ví dụ component presentational:

~~~tsx
type DeploymentStatus = 'healthy' | 'progressing' | 'failed' | 'unknown';

export function DeploymentStatusLabel({
  status,
}: {
  status: DeploymentStatus;
}) {
  const labels: Record<DeploymentStatus, string> = {
    healthy: 'Healthy',
    progressing: 'Progressing',
    failed: 'Failed',
    unknown: 'Unknown',
  };

  return <span>{labels[status]}</span>;
}
~~~

Component này không tự gọi API, không đọc entity context và không biết nó đang nằm trong card hay page. Vì nhận dữ liệu qua props, nó dễ kiểm thử và có thể tái sử dụng ở nhiều vị trí.

### 6.1. Tách presentational component khỏi data hook

Khi một card và một page cần cùng dữ liệu, tách phần lấy dữ liệu thành hook hoặc API client:

Ví dụ sau giả sử type `DeploymentSummary` đã được khai báo trong contract dùng chung:

~~~tsx
function DeploymentSummaryView({
  summary,
}: {
  summary: DeploymentSummary;
}) {
  return (
    <section>
      <h3>{summary.serviceName}</h3>
      <DeploymentStatusLabel status={summary.status} />
      <p>Version: {summary.version}</p>
    </section>
  );
}
~~~

Card và page có thể gọi cùng hook/API rồi truyền kết quả vào `DeploymentSummaryView`. Cách này giữ cách hiển thị nhất quán mà không buộc hai nơi dùng chung toàn bộ layout.

### 6.2. Chọn package để export component

Nếu component chỉ dùng trong một plugin, đặt nó trong package plugin đó. Nếu plugin khác cần dùng, cân nhắc package `<plugin-id>-react` để export component, type, hook và API reference công khai.

Không export mọi file nội bộ. Public API nên nhỏ, có tên ổn định và có tài liệu về props, behavior, accessibility và dependency.

## 7. Cung cấp khả năng dùng chung bằng Utility API

Component dùng chung giải quyết phần giao diện. Utility API giải quyết phần chức năng mà nhiều plugin cần gọi, ví dụ lấy deployment summary, kiểm tra rollout hoặc chuẩn hóa dữ liệu từ backend.

Utility API có ba phần:

1. TypeScript interface mô tả contract.
2. `ApiRef` làm định danh để consumer lấy implementation.
3. API extension cung cấp factory và implementation mặc định.

### 7.1. Định nghĩa API contract

Nếu plugin khác cần sử dụng API, đặt interface và API reference trong package `deployment-react` hoặc package public riêng:

~~~ts
// @internal/plugin-deployment-react/src/api/DeploymentApi.ts
import { createApiRef } from '@backstage/frontend-plugin-api';

export interface DeploymentSummary {
  serviceName: string;
  status: 'healthy' | 'progressing' | 'failed' | 'unknown';
  version: string;
}

export interface DeploymentApi {
  getSummary(entityRef: string): Promise<DeploymentSummary>;
}

export const deploymentApiRef = createApiRef<DeploymentApi>({
  id: 'plugin.deployment-overview.api',
});
~~~

ID API theo mẫu `plugin.<plugin-id>.*` giúp framework nhận diện plugin sở hữu API và tránh plugin khác vô tình override nhầm.

### 7.2. Cung cấp implementation qua ApiBlueprint

Plugin chính cung cấp API extension và implementation:

~~~ts
import {
  ApiBlueprint,
  createFrontendPlugin,
} from '@backstage/frontend-plugin-api';

import { deploymentApiRef } from '@internal/plugin-deployment-react';
import type { DeploymentApi } from '@internal/plugin-deployment-react';

class DefaultDeploymentApi implements DeploymentApi {
  async getSummary(entityRef: string) {
    // Gọi backend API và chuyển response về contract chung.
    return {
      serviceName: entityRef,
      status: 'unknown' as const,
      version: 'unknown',
    };
  }
}

const deploymentApi = ApiBlueprint.make({
  name: 'deployment',
  params: defineParams =>
    defineParams({
      api: deploymentApiRef,
      deps: {},
      factory: () => new DefaultDeploymentApi(),
    }),
});

export default createFrontendPlugin({
  pluginId: 'deployment-overview',
  extensions: [deploymentApi],
});
~~~

Phần thân API trong ví dụ là placeholder minh họa contract; implementation thật cần dùng API backend, xử lý lỗi và xác thực theo chuẩn Backstage. API factory có thể khai báo dependencies tới các Utility API khác như Discovery API hoặc Fetch API nếu cần.

### 7.3. Sử dụng API trong component

Consumer lấy implementation bằng `useApi`:

~~~tsx
import { useApi } from '@backstage/frontend-plugin-api';
import { useState } from 'react';
import { deploymentApiRef } from '@internal/plugin-deployment-react';
import type { DeploymentSummary } from '@internal/plugin-deployment-react';

export function DeploymentSummaryPanel({
  entityRef,
}: {
  entityRef: string;
}) {
  const deploymentApi = useApi(deploymentApiRef);
  const [summary, setSummary] = useState<DeploymentSummary | undefined>();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | undefined>();

  const refresh = async () => {
    setLoading(true);
    setError(undefined);
    try {
      setSummary(await deploymentApi.getSummary(entityRef));
    } catch {
      setError('Could not load deployment status. Try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <section>
      <button type="button" disabled={loading} onClick={() => void refresh()}>
        {loading ? 'Refreshing...' : 'Refresh deployment'}
      </button>
      {summary && <p>{summary.serviceName}: {summary.status}</p>}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
~~~

Ví dụ minh họa cách lấy API từ dependency container và quản lý loading/response. Component production cần bổ sung error state, retry phù hợp và hủy hoặc bỏ qua request cũ nếu `entityRef` thay đổi khi request còn chạy.

### 7.4. Vì sao không chia sẻ implementation bằng import trực tiếp?

Nếu plugin B import class nội bộ từ plugin A, hai plugin bị phụ thuộc vào cấu trúc source và cách khởi tạo của nhau. Khi A thay đổi constructor hoặc backend transport, B có thể phải sửa theo.

Utility API chỉ công bố contract. Plugin A giữ implementation; plugin B chỉ phụ thuộc vào interface và API reference. App integrator cũng có thể override implementation khi cần dùng một backend hoặc policy khác.

## 8. Thiết kế giao diện nhất quán với Backstage UI

Dùng component của Backstage UI để giữ typography, spacing, màu sắc, layout và accessibility nhất quán. Backstage UI cung cấp các primitive như `Box`, `Flex`, `Grid`, `Card`, `Button`, `Text` và `Table`.

Ví dụ layout card:

~~~tsx
import {
  Card,
  CardBody,
  CardFooter,
  CardHeader,
  Flex,
  Text,
} from '@backstage/ui';

export function DeploymentHealthCard() {
  return (
    <Card>
      <CardHeader>Deployment health</CardHeader>
      <CardBody>
        <Flex direction="column" gap="2">
          <Text>Production: Healthy</Text>
          <Text>Staging: Progressing</Text>
        </Flex>
      </CardBody>
      <CardFooter>
        <Text>Updated 2 minutes ago</Text>
      </CardFooter>
    </Card>
  );
}
~~~

Trong plugin, cài `@backstage/ui` nếu package chưa có dependency:

~~~bash
yarn --cwd plugins/deployment add @backstage/ui
~~~

CSS global của Backstage UI được import tại root app. Plugin không nên tự import lại global stylesheet. Với Frontend System mới, `BUIProvider` được cấu hình qua app mặc định; ứng dụng cũ hoặc custom app shell cần kiểm tra hướng dẫn cài đặt riêng.

### 8.1. Nguyên tắc thiết kế card

- Tiêu đề nói rõ card mô tả dữ liệu gì.
- Hiển thị trạng thái và số liệu quan trọng trước.
- Giữ số lượng field ở mức người đọc có thể quét nhanh.
- Dùng label rõ ràng, không chỉ dựa vào màu sắc.
- Có thời điểm cập nhật khi dữ liệu không real-time.
- Link tới trang chi tiết khi cần thêm thông tin.
- Giữ kích thước và spacing nhất quán với các card khác.

### 8.2. Responsive và accessibility

Một card có thể nằm ở cột hẹp trên desktop hoặc chiếm toàn chiều rộng trên mobile. Dùng layout component có hỗ trợ responsive hoặc breakpoint thay vì cố định chiều rộng và chiều cao. Kiểm tra keyboard navigation, focus state, screen reader label, contrast và trạng thái disabled.

Nếu toàn bộ card là một link hoặc button, cung cấp accessible label. Nếu card chứa nhiều nút riêng, tránh lồng button bên trong một button khác. Với card tương tác, dùng component có hỗ trợ nested actions đúng chuẩn accessibility.

## 9. Thiết kế loading, empty, error và permission states

Giao diện plugin phải cho người dùng biết dữ liệu đang ở trạng thái nào. Một vùng trống không giải thích nguyên nhân khiến người dùng khó phân biệt service không có deployment với backend đang lỗi.

| Trạng thái | Cách hiển thị gợi ý |
| --- | --- |
| Loading | Skeleton hoặc progress indicator; tránh nhấp nháy layout |
| Empty | Giải thích chưa có dữ liệu và hướng dẫn bước tiếp theo |
| Error | Thông báo ngắn, giữ nguyên ngữ cảnh và cho phép retry nếu phù hợp |
| Forbidden | Giải thích người dùng không có quyền và chỉ dẫn liên hệ owner |
| Stale data | Hiển thị thời điểm cập nhật gần nhất |
| Partial data | Nêu rõ phần nào tải thành công và phần nào không có dữ liệu |

Đối với card, trạng thái nên gọn. Đối với trang chi tiết, có thể cung cấp thông tin lỗi, correlation ID hoặc link tới tài liệu vận hành nếu người dùng có quyền xem.

## 10. Kết hợp Permission Framework trong frontend

Khi một nút thực hiện thao tác có kiểm soát quyền, frontend có thể dùng `usePermission` để ẩn hoặc disable hành động phù hợp với quyết định của Permission Framework.

Ví dụ:

~~~tsx
import { usePermission } from '@backstage/plugin-permission-react';
import { deploymentRestartPermission } from '@internal/plugin-deployment-common';

export function RestartDeploymentButton() {
  const { loading, allowed } = usePermission({
    permission: deploymentRestartPermission,
  });

  if (loading || !allowed) {
    return null;
  }

  return <button type="button">Restart deployment</button>;
}
~~~

Frontend authorization cải thiện trải nghiệm và giúp người dùng không thực hiện thao tác họ không được phép. Nó không thay thế kiểm tra quyền tại backend. Backend route phải tự authorize request trước khi gọi hệ thống DevOps hoặc Kubernetes; người dùng vẫn có thể gọi API trực tiếp mà không thông qua nút trên giao diện.

Nếu người dùng có thể xem dữ liệu nhưng không thể thay đổi, vẫn hiển thị nội dung đọc được và chỉ ẩn/disable phần action bị hạn chế. Không nên ẩn cả card chỉ vì user không có quyền thực hiện một hành động phụ.

## 11. Kiểm thử page, card và khả năng dùng chung

Backstage cung cấp `@backstage/frontend-test-utils` để render component trong test app và kiểm thử extension.

### 11.1. Kiểm thử component độc lập

~~~tsx
import { screen } from '@testing-library/react';
import { renderInTestApp } from '@backstage/frontend-test-utils';
import { DeploymentStatusLabel } from './DeploymentStatusLabel';

describe('DeploymentStatusLabel', () => {
  it('renders the deployment status', async () => {
    await renderInTestApp(
      <DeploymentStatusLabel status="healthy" />,
    );

    expect(screen.getByText('Healthy')).toBeInTheDocument();
  });
});
~~~

Component presentational được kiểm thử bằng props và kết quả render. Nếu component dùng Utility API, cung cấp API mock qua tùy chọn `apis` của test helper.

### 11.2. Kiểm thử extension

`createExtensionTester` tạo môi trường kiểm thử cho một extension hoặc nhiều extension kết hợp:

~~~tsx
import { screen } from '@testing-library/react';
import {
  createExtensionTester,
  renderInTestApp,
} from '@backstage/frontend-test-utils';

import { deploymentOverviewPage } from './plugin';

describe('Deployment overview page', () => {
  it('renders the page', async () => {
    const tester = createExtensionTester(deploymentOverviewPage);
    await renderInTestApp(tester.reactElement());

    expect(
      screen.getByText('Deployment overview'),
    ).toBeInTheDocument();
  });
});
~~~

Với entity card, tạo test Catalog entity page rồi thêm card extension vào test harness. Kiểm tra card chỉ hiển thị với kind phù hợp và không xuất hiện với entity bị loại bởi filter.

### 11.3. Kiểm thử route và API

- Dùng `mountedRoutes` khi component tạo link qua route reference.
- Mock Utility API để kiểm tra loading, success và error.
- Kiểm tra permission allowed và denied.
- Kiểm tra entity thiếu annotation hoặc metadata.
- Kiểm tra card với entity Component, API và Resource.
- Dùng Playwright cho luồng quan trọng trên app thật.

Không chỉ kiểm tra trang render được. Hãy kiểm tra link có đúng đích, dữ liệu có đúng entity và action có tuân thủ permission.

## 12. Phát triển plugin trong môi trường riêng

Plugin có thể có thư mục `dev/` để chạy trong một Backstage app nhỏ chỉ cài plugin đang phát triển.

~~~tsx
// dev/index.ts
import { createDevApp } from '@backstage/frontend-dev-utils';
import deploymentOverviewPlugin from '../src';

createDevApp({
  features: [deploymentOverviewPlugin],
});
~~~

Chạy từ thư mục plugin:

~~~bash
yarn start
~~~

Nếu plugin cần Catalog, Auth hoặc một plugin khác để hiển thị đầy đủ, thêm các feature đó vào `features` và bind route phụ thuộc bằng `bindRoutes` khi cần.

Môi trường riêng giúp kiểm tra nhanh component và extension. Trước khi phát hành, vẫn cần xác nhận plugin hoạt động khi cài trong app thật với theme, routes, permissions và API implementations của tổ chức.

## 13. Frontend System cũ và khả năng tương thích

Một số Backstage app hiện hữu vẫn dùng frontend system cũ. Những API thường gặp trong hệ thống cũ gồm:

| Frontend System mới | Frontend System cũ |
| --- | --- |
| `createFrontendPlugin` | `createPlugin` |
| `PageBlueprint` | `createRoutableExtension` |
| `EntityCardBlueprint` | `createEntityCardExtension` |
| `EntityContentBlueprint` | `createEntityContentExtension` |
| `ApiBlueprint` | `createApiFactory` và API extension cũ |
| `RouteRef` từ `@backstage/frontend-plugin-api` | RouteRef từ `@backstage/core-plugin-api` |

Không trộn hai mô hình trong cùng một plugin mới nếu không có lý do tương thích rõ ràng. Nếu app chưa thể migrate, hãy dùng API tương ứng với frontend system hiện tại và lên kế hoạch chuyển đổi riêng. Với plugin mới hướng tới chia sẻ, ưu tiên các extension blueprint trực tiếp thay vì viết adapter legacy.

## 14. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Plugin cài được nhưng không có page | Chưa đăng ký PageBlueprint hoặc feature discovery không nhận package | Kiểm tra default export, app package discovery và extension list |
| Page không có navigation item | Thiếu title hoặc page không được gắn vào app routes | Kiểm tra PageBlueprint và plugin configuration |
| Link sang plugin khác bị undefined | External route chưa được bind hoặc target không tồn tại | Kiểm tra externalRoutes và route bindings |
| Entity card không xuất hiện | Filter không khớp entity kind hoặc extension chưa được đăng ký | Kiểm tra filter và plugin extensions |
| Card hiện sai entity | Filter quá rộng hoặc component đọc nhầm entity context | Kiểm tra filter và useEntity |
| Tab entity page có router lỗi | Thêm router adapter thứ hai vào entity content | Xóa adapter; nội dung kế thừa router của entity page |
| Hai plugin gọi backend theo cách khác nhau | Chưa có Utility API dùng chung | Tách API contract và đăng ký ApiBlueprint |
| Giao diện khác nhau giữa các trang | Tự viết CSS hoặc component trùng lặp | Dùng Backstage UI và shared components |
| Người dùng thấy nút nhưng thao tác bị từ chối | Frontend chưa dùng permission state | Dùng usePermission để cải thiện UI và giữ backend authorization |
| Component test không tìm thấy API | Chưa cung cấp API mock | Truyền mock qua tùy chọn apis |
| Route test không tạo được link | Chưa mount route reference trong test app | Cấu hình mountedRoutes |
| Plugin mới vẫn dùng API legacy | Template scaffold sinh wiring cũ | Chuyển plugin sang createFrontendPlugin và blueprint tương ứng |

## 15. Quy trình thiết kế và triển khai

1. **Xác định ngữ cảnh:** tính năng thuộc toàn portal hay một Catalog entity?
2. **Chọn hình thức:** page cho workflow rộng; card cho thông tin tóm tắt; entity content cho nội dung chi tiết.
3. **Xác định contract dữ liệu:** thống nhất type, trạng thái, entity reference và lỗi.
4. **Tách logic dùng chung:** đặt data access trong Utility API; tách presentational component khỏi page.
5. **Đăng ký extension:** dùng PageBlueprint, EntityCardBlueprint hoặc EntityContentBlueprint.
6. **Thiết kế navigation:** dùng route reference và external route khi cần kết nối plugin khác.
7. **Dùng UI system:** chọn component Backstage UI, đảm bảo responsive và accessibility.
8. **Xử lý trạng thái:** loading, empty, error, permission denied và stale data.
9. **Kiểm thử:** component, extension, route, API mock và permission.
10. **Tích hợp app:** xác nhận extension discovery, route binding, configuration và theme trong Backstage app thật.

## 16. Bài tập thực hành

### Bài tập A — Chọn page hay card

Nhóm Platform muốn hiển thị deployment status của Component `orders-api` và đồng thời có trang tổng quan tất cả deployment trên nhiều cluster.

Yêu cầu:

1. Chọn nội dung nào đặt trong entity card.
2. Chọn nội dung nào đặt trong trang độc lập.
3. Xác định component và API nào nên được dùng chung.
4. Vẽ luồng điều hướng giữa card, entity page và deployment overview.

### Bài tập B — Tạo trang độc lập

Tạo plugin `deployment-overview` với trang `/deployments`.

Yêu cầu:

1. Tạo route reference.
2. Đăng ký PageBlueprint.
3. Lazy-load component trang.
4. Expose route qua plugin và tạo một link nội bộ dùng route reference.
5. Kiểm thử page extension bằng `createExtensionTester`.

### Bài tập C — Tạo entity card và tab chi tiết

Component có annotation cluster và namespace. Người dùng muốn xem tóm tắt ở Overview và thông tin rollout ở tab Deployment.

Yêu cầu:

1. Tạo EntityCardBlueprint với filter chỉ áp dụng cho Component.
2. Dùng `useEntity` để đọc metadata.
3. Tạo EntityContentBlueprint cho tab Deployment.
4. Giải thích vì sao tab content không cần router adapter riêng.
5. Kiểm thử filter với Component và API.

### Bài tập D — Tạo Utility API dùng chung

Hai plugin khác nhau cần lấy deployment summary của cùng một entity.

Yêu cầu:

1. Định nghĩa interface `DeploymentApi`.
2. Tạo `deploymentApiRef`.
3. Đăng ký implementation qua ApiBlueprint.
4. Dùng `useApi` trong card và page.
5. Mock API trong unit test.

### Bài tập E — Kiểm thử permission và error states

Một số người dùng chỉ được xem deployment, một số người có quyền restart workload.

Yêu cầu:

1. Dùng `usePermission` để ẩn hoặc disable nút restart.
2. Bảo vệ backend route bằng cùng permission.
3. Thiết kế loading, error và forbidden states.
4. Kiểm tra bằng user có quyền và không có quyền.
5. Giải thích vì sao kiểm tra frontend không thể thay thế backend authorization.

## 17. Ghi nhớ

Hãy chọn UI theo công việc người dùng: page cho workflow cấp portal, entity card cho thông tin tóm tắt, entity content cho nội dung chi tiết. Frontend System mới cung cấp PageBlueprint, EntityCardBlueprint và EntityContentBlueprint để đăng ký các phần giao diện này.

Component dùng chung giúp giữ trải nghiệm nhất quán; Utility API giúp các plugin chia sẻ contract và logic dữ liệu mà không phụ thuộc vào implementation nội bộ của nhau. Kết hợp route references, Backstage UI, permission checks và test utilities để tạo frontend plugin dễ tích hợp, dễ thay đổi và đáng tin cậy trong developer portal.

## Tài liệu chính thức để đối chiếu

- [Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/)
- [Building Frontend Plugins](https://backstage.io/docs/frontend-system/building-plugins/)
- [Common Extension Blueprints](https://backstage.io/docs/frontend-system/building-plugins/common-extension-blueprints/)
- [Frontend Routes](https://backstage.io/docs/frontend-system/architecture/routes/)
- [Creating Utility APIs](https://backstage.io/docs/frontend-system/utility-apis/creating/)
- [Testing Frontend Plugins](https://backstage.io/docs/frontend-system/building-plugins/testing/)
- [Backstage UI](https://ui.backstage.io/)
- [Backstage UI Card](https://ui.backstage.io/components/card)
- [Frontend Components with Authorization](https://backstage.io/docs/permissions/plugin-authors/05-frontend-authorization/)
- [Configuring App with Plugins](https://backstage.io/docs/getting-started/configure-app-with-plugins/)
