# Kiểm thử component và tích hợp plugin vào ứng dụng

## 1. Mục tiêu kiểm thử frontend plugin

Trong module **DEVOPS_BACKSTAGE**, frontend plugin tạo ra các trang, tab, card và thao tác giúp developer sử dụng Software Catalog cùng các công cụ DevOps. Một plugin chỉ hoàn chỉnh khi component hiển thị đúng, phản hồi đúng với thao tác của người dùng, xử lý được trạng thái dữ liệu và được gắn vào ứng dụng Backstage đúng vị trí.

Kiểm thử frontend plugin cần trả lời ba câu hỏi:

1. **Component có hoạt động độc lập không?** Component có render đúng nội dung, trạng thái loading/empty/error, điều khiển bằng bàn phím và tương tác như người dùng mong đợi không?
2. **Extension có hoạt động trong ngữ cảnh Backstage không?** Entity card/content có đọc đúng entity, dùng đúng Utility API, route, permission và cấu hình không?
3. **Plugin có được tích hợp vào app không?** Package có được cài, feature có được phát hiện/đăng ký, route hoặc entity tab có xuất hiện và luồng dữ liệu có chạy qua backend không?

Backstage sử dụng Jest, React Testing Library và các test utility riêng. Với component cần gọi HTTP, Mock Service Worker (MSW) cho phép chặn request thật và trả response kiểm soát được. Với app dùng new frontend system, `@backstage/frontend-test-utils` cung cấp `renderInTestApp`, `renderTestApp`, `mockApis`, `createExtensionTester` và các helper dành cho entity page.

Bài học đi từ test component đơn giản tới test extension, kiểm tra tích hợp plugin vào cả legacy frontend và new frontend system, sau đó xây quy trình xác minh trong DEVOPS_BACKSTAGE.

## 2. Chiến lược kiểm thử theo tầng

Không cần dùng một loại test để kiểm tra mọi thứ. Hãy chọn phạm vi nhỏ nhất có thể chứng minh hành vi đang cần xác minh.

| Tầng | Đối tượng | Mục tiêu | Công cụ |
| --- | --- | --- | --- |
| Unit test | Hàm format, mapper, validator, hook logic | Kiểm tra input/output và edge case | Jest |
| Component test | React component | Kiểm tra nội dung và tương tác người dùng | React Testing Library |
| API interaction test | Component gọi Backstage backend | Kiểm tra request, response, loading và lỗi | MSW + React Testing Library |
| Utility API test | Component dùng Identity, Catalog, Permission, Config API | Kiểm tra hành vi với API giả | `mockApis`, API mock, `TestApiProvider` |
| Entity extension test | Entity card/content | Kiểm tra entity context và filter theo kind | `createTestEntityPage`, `renderTestApp` |
| Extension test | Page, nav item hoặc extension khác | Kiểm tra output, input, config và composition | `createExtensionTester` |
| App integration test | Plugin được nạp vào frontend app | Kiểm tra route, tab, feature discovery và điều hướng | `renderTestApp`, app test |
| Browser end-to-end | App đang chạy trong trình duyệt | Kiểm tra CSS, routing và API round-trip thực tế | Playwright |

Một test tốt tập trung vào hành vi nhìn thấy được. Ví dụ, khi API trả trạng thái deployment là `Healthy`, người dùng phải nhìn thấy trạng thái khỏe mạnh. Test nên xác minh nội dung đó thay vì kiểm tra tên state nội bộ hoặc component con cụ thể.

### 2.1. Test pyramid

~~~mermaid
flowchart TD
    E2E["End-to-end<br/>Playwright: luồng quan trọng"] --> APP["App integration<br/>Plugin, route, entity page"]
    APP --> EXT["Extension tests<br/>Entity card/content, page"]
    EXT --> COMP["Component tests<br/>Render, interaction, states"]
    COMP --> UNIT["Unit tests<br/>Mapper, formatter, validation"]
~~~

Unit test và component test thường chạy nhanh, nên có thể chạy trong mỗi lần thay đổi. App integration test có phạm vi rộng hơn. E2E test nên tập trung vào luồng có giá trị cao như mở entity, xem deployment, điều hướng sang trang plugin và xử lý lỗi tải dữ liệu.

## 3. Cấu trúc test và công cụ

Backstage dùng Jest làm test runner và React Testing Library để render React component. Backstage CLI cung cấp Jest configuration phù hợp với workspace và package layout của monorepo.

Tên file test thường dùng:

~~~text
plugins/deployment/
└── src/
    ├── components/
    │   └── DeploymentCard/
    │       ├── DeploymentCard.tsx
    │       └── DeploymentCard.test.tsx
    ├── api/
    │   ├── DeploymentApi.ts
    │   └── DeploymentApi.test.ts
    ├── alpha.tsx
    └── plugin.test.ts
~~~

Quy ước:

- Dùng `.test.ts` cho test không có JSX.
- Dùng `.test.tsx` cho test render React component.
- Đặt test gần file được kiểm thử để dễ tìm và bảo trì.
- Dùng `describe` để nhóm hành vi và `it`/`test` để mô tả kết quả mong đợi.
- Tận dụng setup Jest do Backstage CLI cung cấp; không tự thay toàn bộ cấu hình Jest nếu chưa có lý do.

Trong package đã được scaffold, test script thường đã có sẵn. Với workspace mới, cài test dependencies theo package template và version Backstage đang dùng. Không trộn version của `@backstage/frontend-test-utils`, React Testing Library và các package Backstage khác từ nhiều release khác nhau.

Từ Backstage v1.57, frontend system đạt mốc 1.0 và public API của `@backstage/frontend-test-utils` tuân theo versioning policy ổn định. Tuy nhiên, một số API/blueprint riêng vẫn có thể được export từ subpath `/alpha`; kiểm tra release note và export map của đúng package trước khi dùng.

Chạy test:

~~~bash
# Chạy test theo script repo
yarn test

# Chạy test của một package/plugin
yarn test plugins/deployment

# Chạy một file test cụ thể
yarn test plugins/deployment/src/components/DeploymentCard/DeploymentCard.test.tsx
~~~

`backstage-cli repo test` thường chạy các test thay đổi ở chế độ watch khi phát triển và chạy toàn bộ test không watch khi biến môi trường `CI` được bật. Có thể truyền đường dẫn để chỉ chạy test cần điều tra.

## 4. Nguyên tắc viết test React component

### 4.1. Kiểm tra giao diện qua accessibility semantics

Ưu tiên truy vấn theo role, accessible name, label hoặc text mà người dùng nhìn thấy:

- `getByRole('button', { name: 'Retry' })`
- `getByRole('heading', { name: 'Deployment status' })`
- `getByLabelText('Search services')`
- `findByText('Deployment is healthy')`

Hạn chế query theo class CSS, cấu trúc DOM sâu hoặc test ID nếu có thể dùng role/label. Khi người dùng thay đổi cách nhìn hoặc component được refactor, test dựa trên semantics thường bền vững hơn.

### 4.2. Dùng query đúng trạng thái

| Query | Dùng khi |
| --- | --- |
| `getBy...` | Phần tử phải tồn tại ngay lúc truy vấn |
| `queryBy...` | Kiểm tra phần tử không tồn tại |
| `findBy...` | Phần tử xuất hiện bất đồng bộ sau request/state update |

Không dùng `getBy...` ngay sau khi trigger một request bất đồng bộ rồi giả định response đã về. Dùng `findBy...` để đợi UI đạt trạng thái cần kiểm tra.

### 4.3. Tương tác như người dùng

Dùng `userEvent` để mô phỏng click, gõ phím, chọn option và thao tác bàn phím:

~~~tsx
import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { renderInTestApp } from '@backstage/frontend-test-utils';
import { DeploymentFilters } from './DeploymentFilters';

describe('DeploymentFilters', () => {
  it('filters deployments by environment', async () => {
    const user = userEvent.setup();

    await renderInTestApp(<DeploymentFilters />);

    await user.selectOptions(
      screen.getByRole('combobox', { name: 'Environment' }),
      'production',
    );

    expect(
      screen.getByRole('option', { name: 'Production' }),
    ).toBeSelected();
  });
});
~~~

Ví dụ trên minh họa cách mô phỏng thao tác. Khi test filter hoàn chỉnh, nên kiểm tra danh sách kết quả thay đổi theo lựa chọn, thay vì chỉ xác minh option tồn tại.

### 4.4. Kiểm tra trạng thái, không kiểm tra chi tiết nội bộ

Một component gọi API thường có các trạng thái:

1. Loading: dữ liệu đang được tải.
2. Success: dữ liệu được hiển thị.
3. Empty: request thành công nhưng không có dữ liệu.
4. Error: request thất bại và UI cung cấp thông báo hoặc hành động phù hợp.
5. Retry: người dùng có thể thử tải lại nếu sản phẩm hỗ trợ.

Test mỗi trạng thái bằng dữ liệu đầu vào hoặc response tương ứng. Tránh kiểm tra state variable, tên hook hoặc cách component phân chia thành phần con.

## 5. Test component độc lập với renderInTestApp

`renderInTestApp` từ `@backstage/frontend-test-utils` render component bên trong một Backstage test app tối giản. Helper này cung cấp các context và Utility API mặc định để component có thể sử dụng những khả năng của framework.

Ví dụ component trình bày trạng thái deployment:

~~~tsx
export type DeploymentStatus = 'healthy' | 'degraded' | 'unknown';

export const DeploymentSummary = ({
  status,
}: {
  status: DeploymentStatus;
}) => {
  const message = {
    healthy: 'Deployment is healthy',
    degraded: 'Deployment needs attention',
    unknown: 'Deployment status is unavailable',
  }[status];

  return (
    <section aria-labelledby="deployment-heading">
      <h2 id="deployment-heading">Deployment status</h2>
      <p role="status">{message}</p>
    </section>
  );
};
~~~

Test:

~~~tsx
import { screen } from '@testing-library/react';
import { renderInTestApp } from '@backstage/frontend-test-utils';
import { DeploymentSummary } from './DeploymentSummary';

describe('DeploymentSummary', () => {
  it('shows a healthy deployment status', async () => {
    await renderInTestApp(<DeploymentSummary status="healthy" />);

    expect(
      screen.getByRole('heading', { name: 'Deployment status' }),
    ).toBeInTheDocument();

    expect(screen.getByRole('status')).toHaveTextContent(
      'Deployment is healthy',
    );
  });

  it('explains when deployment status is unavailable', async () => {
    await renderInTestApp(<DeploymentSummary status="unknown" />);

    expect(screen.getByRole('status')).toHaveTextContent(
      'Deployment status is unavailable',
    );
  });
});
~~~

Component được kiểm thử bằng props nên không cần khởi tạo backend, Catalog entity hoặc external service. Cách này phù hợp với UI component có thể tái sử dụng ở nhiều nơi.

### 5.1. Khi nào dùng TestApiProvider?

Nếu chỉ render component cần Utility API context mà không cần test app, có thể dùng `TestApiProvider`:

~~~tsx
import { render, screen } from '@testing-library/react';
import {
  mockApis,
  TestApiProvider,
} from '@backstage/frontend-test-utils';
import { UserGreeting } from './UserGreeting';

it('uses the current Backstage identity', () => {
  render(
    <TestApiProvider
      apis={[
        mockApis.identity({
          displayName: 'Platform Developer',
          userEntityRef: 'user:default/developer',
        }),
      ]}
    >
      <UserGreeting />
    </TestApiProvider>,
  );

  expect(
    screen.getByText('Hello, Platform Developer'),
  ).toBeInTheDocument();
});
~~~

Với hầu hết test component, ưu tiên truyền `apis` vào `renderInTestApp` để có đầy đủ test app context. `TestApiProvider` phù hợp cho trường hợp render độc lập và cần cung cấp API context tối thiểu.

## 6. Mock Utility APIs

Frontend plugin thường tiêu thụ Utility APIs như Identity, Catalog, Config, Discovery, Permission, Fetch, Storage hoặc Analytics. Không nên để test gọi implementation thật hay phụ thuộc dữ liệu bên ngoài.

`mockApis` trong `@backstage/frontend-test-utils` cung cấp fake và Jest mock cho các core Utility API:

- Gọi `mockApis.identity(...)` để tạo fake identity có dữ liệu định trước.
- Gọi `mockApis.identity.mock(...)` để tạo API mà method là `jest.fn()`.
- Dùng `.mockResolvedValue(...)` để thay đổi response bất đồng bộ.
- Dùng `expect(mock.method).toHaveBeenCalledWith(...)` để kiểm tra API được gọi với tham số phù hợp.

Ví dụ mock API Discovery:

~~~tsx
import { screen } from '@testing-library/react';
import {
  mockApis,
  renderInTestApp,
} from '@backstage/frontend-test-utils';
import { DiscoveryLabel } from './DiscoveryLabel';

it('uses the configured catalog backend URL', async () => {
  const discovery = mockApis.discovery.mock({
    getBaseUrl: async pluginId => 'https://test.example/api/' + pluginId,
  });

  await renderInTestApp(<DiscoveryLabel />, {
    apis: [discovery],
  });

  expect(await screen.findByText('https://test.example/api/catalog'))
    .toBeInTheDocument();

  expect(discovery.getBaseUrl).toHaveBeenCalledWith('catalog');
});
~~~

Nếu plugin dùng API riêng, có thể cung cấp tuple `[apiRef, implementation]` trong `apis`:

~~~tsx
import { renderInTestApp } from '@backstage/frontend-test-utils';
import { deploymentApiRef } from '../api';
import { DeploymentPage } from './DeploymentPage';

it('renders deployment data from the plugin API', async () => {
  const deploymentApi = {
    getStatus: jest.fn().mockResolvedValue({
      status: 'healthy',
      revision: 'a1b2c3d',
    }),
  };

  await renderInTestApp(<DeploymentPage />, {
    apis: [[deploymentApiRef, deploymentApi]],
  });

  expect(await screen.findByText('a1b2c3d')).toBeInTheDocument();
  expect(deploymentApi.getStatus).toHaveBeenCalled();
});
~~~

Tuple implementation chỉ cần cung cấp những method component thực sự sử dụng. Nhờ vậy test không phải triển khai toàn bộ interface nếu chỉ cần một phần nhỏ.

`renderInTestApp` và `renderTestApp` cũng có một số fake mặc định: toast được thu thập trong memory, storage được cô lập theo từng test app và error API có thể thu thập lỗi để assertion. Nếu test cần kiểm tra notification hiển thị hoặc cần dùng localStorage thật, hãy inject API implementation phù hợp thay vì dựa vào default fake.

### 6.1. Mock Catalog API

Nếu component tìm entity hoặc relation qua Catalog API, dùng `catalogApiMock`:

~~~tsx
import { screen } from '@testing-library/react';
import {
  renderInTestApp,
  mockApis,
} from '@backstage/frontend-test-utils';
import { catalogApiMock } from '@backstage/plugin-catalog-react/testUtils';
import { MyEntitiesList } from './MyEntitiesList';

it('shows components owned by the current user', async () => {
  await renderInTestApp(<MyEntitiesList />, {
    apis: [
      mockApis.identity({
        userEntityRef: 'user:default/developer',
      }),
      catalogApiMock({
        entities: [
          {
            apiVersion: 'backstage.io/v1alpha1',
            kind: 'Component',
            metadata: { name: 'payment-service' },
            spec: {
              type: 'service',
              owner: 'user:default/developer',
            },
          },
        ],
      }),
    ],
  });

  expect(await screen.findByText('payment-service')).toBeInTheDocument();
});
~~~

Test này kiểm tra kết quả mà người dùng nhìn thấy khi Identity và Catalog trả dữ liệu đã biết. Không cần kết nối Catalog backend thật.

## 7. Kiểm thử HTTP với MSW

Khi component gọi Backstage backend qua HTTP, MSW giúp kiểm thử request/response ở ranh giới mạng. Thay vì mock function nội bộ của API client, MSW chặn request mà component thực sự gửi và trả response như server.

Ví dụ component gọi endpoint deployment:

~~~tsx
import { useEffect, useState } from 'react';
import { coreApis, useApi } from '@backstage/frontend-plugin-api';

export const DeploymentPage = () => {
  const discoveryApi = useApi(coreApis.discovery);
  const fetchApi = useApi(coreApis.fetch);
  const [status, setStatus] = useState<string>();

  useEffect(() => {
    let active = true;

    const load = async () => {
      const baseUrl = await discoveryApi.getBaseUrl('deployment');
      const response = await fetchApi.fetch(baseUrl + '/status');

      if (!response.ok) {
        throw new Error('Deployment API returned ' + response.status);
      }

      const data = (await response.json()) as { status: string };
      if (active) {
        setStatus(data.status);
      }
    };

    load().catch(() => {
      if (active) {
        setStatus('unavailable');
      }
    });

    return () => {
      active = false;
    };
  }, [discoveryApi, fetchApi]);

  if (!status) {
    return <p role="status">Loading deployment status</p>;
  }

  return <p role="status">Deployment: {status}</p>;
};
~~~

Đây là ví dụ tối giản để minh họa luồng HTTP; trong plugin thực tế nên tách request logic thành API client riêng và xử lý cancellation/error theo chuẩn của ứng dụng.

### 7.1. Cấu hình MSW server

~~~tsx
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';
import {
  registerMswTestHooks,
  renderInTestApp,
} from '@backstage/frontend-test-utils';
import { screen } from '@testing-library/react';
import { DeploymentPage } from './DeploymentPage';

const server = setupServer();
registerMswTestHooks(server);

describe('DeploymentPage', () => {
  it('renders the deployment status returned by the backend', async () => {
    server.use(
      http.get('*/api/deployment/status', () =>
        HttpResponse.json({ status: 'healthy' }),
      ),
    );

    await renderInTestApp(<DeploymentPage />);

    expect(
      await screen.findByText('Deployment: healthy'),
    ).toBeInTheDocument();
  });
});
~~~

`registerMswTestHooks` thiết lập và dọn MSW server quanh từng test. Handler được reset giữa các test để response của test trước không ảnh hưởng test sau. Pattern `*/api/deployment/status` không phụ thuộc host mà Discovery API trả về.

### 7.2. Test lỗi HTTP

~~~tsx
it('shows an unavailable status when the backend fails', async () => {
  server.use(
    http.get('*/api/deployment/status', () =>
      new HttpResponse(null, { status: 503 }),
    ),
  );

  await renderInTestApp(<DeploymentPage />);

  expect(
    await screen.findByText('Deployment: unavailable'),
  ).toBeInTheDocument();
});
~~~

Nên có test cho:

- Response thành công với dữ liệu đầy đủ.
- Response rỗng hoặc thiếu field.
- HTTP 401/403 nếu UI có xử lý quyền.
- HTTP 404 khi resource chưa được đăng ký.
- HTTP 5xx hoặc network error.
- Retry hoặc refresh nếu component có nút tương ứng.

MSW làm test độc lập với service thật. Không để test gửi request tới production/staging API.

## 8. Kiểm thử component phụ thuộc Catalog Entity

Component trong entity page thường dùng `useEntity` hoặc `EntityProvider` để lấy entity hiện tại. Khi test độc lập, component cần được đặt trong entity context.

Với new frontend system, cách đơn giản nhất là dùng `createTestEntityPage` từ `@backstage/plugin-catalog-react/testUtils`. Helper tạo một test page ở `/`, cung cấp `EntityProvider` và nhận entity card/content extension qua input redirects.

Ví dụ entity mẫu:

~~~ts
const paymentEntity = {
  apiVersion: 'backstage.io/v1alpha1',
  kind: 'Component',
  metadata: {
    name: 'payment-service',
    annotations: {
      'platform.acme.example/deployment-id': 'payments-prod',
    },
  },
  spec: {
    type: 'service',
    lifecycle: 'production',
    owner: 'group:default/team-payments',
  },
} as const;
~~~

Test entity card:

~~~tsx
import { screen } from '@testing-library/react';
import { renderTestApp } from '@backstage/frontend-test-utils';
import { createTestEntityPage } from '@backstage/plugin-catalog-react/testUtils';
import { deploymentCard } from './alpha';

describe('Deployment card', () => {
  it('renders for a Component entity', async () => {
    renderTestApp({
      extensions: [
        createTestEntityPage({ entity: paymentEntity }),
        deploymentCard,
      ],
    });

    expect(
      await screen.findByText('Deployment status'),
    ).toBeInTheDocument();
  });
});
~~~

Entity content extension có thể test theo cách tương tự; thay card extension bằng content extension.

### 8.1. Kiểm tra entity filter

Entity card/content thường chỉ phù hợp với một số kind hoặc type. Hãy test cả trường hợp match và không match:

| Entity | Kết quả mong đợi |
| --- | --- |
| `kind: Component`, `spec.type: service` | Hiển thị card deployment |
| `kind: API` | Không hiển thị card dành riêng cho Component |
| `kind: Resource` | Không hiển thị nếu filter chỉ nhận Component |
| Component thiếu annotation bắt buộc | Hiển thị empty state hoặc không render theo thiết kế |

`createTestEntityPage` hỗ trợ filter của extension. Truyền entity kind khác vào test để xác minh card/content không xuất hiện ngoài phạm vi.

### 8.2. Khi cần dùng EntityProvider trực tiếp

Trong test component legacy hoặc test nhỏ, có thể render component bên trong `EntityProvider`:

~~~tsx
import { render, screen } from '@testing-library/react';
import { EntityProvider } from '@backstage/plugin-catalog-react';
import { DeploymentEntityCard } from './DeploymentEntityCard';

it('reads the deployment annotation from the entity', () => {
  render(
    <EntityProvider entity={paymentEntity}>
      <DeploymentEntityCard />
    </EntityProvider>,
  );

  expect(screen.getByText('payments-prod')).toBeInTheDocument();
});
~~~

`EntityProvider` chỉ cấp entity context. Nếu component còn dùng Utility APIs, route hoặc theme của Backstage, cần bổ sung provider tương ứng hoặc dùng `renderInTestApp`/`renderTestApp` để có môi trường gần với ứng dụng hơn.

## 9. Kiểm thử extension của new frontend system

New frontend system mô hình hóa plugin bằng các extension và blueprint. Test component độc lập chỉ chứng minh UI component hoạt động; test extension còn cần xác minh extension được tạo đúng, nhận config, nhận input và xuất output mong đợi.

### 9.1. createExtensionTester

`createExtensionTester` từ `@backstage/frontend-test-utils` tạo harness để kiểm thử extension. Sau đó có thể render output React bằng `renderInTestApp`:

~~~tsx
import { screen } from '@testing-library/react';
import {
  createExtensionTester,
  renderInTestApp,
} from '@backstage/frontend-test-utils';
import { toolsPage } from './alpha';

it('renders the tools page extension', async () => {
  const tester = createExtensionTester(toolsPage);

  await renderInTestApp(tester.reactElement());

  expect(screen.getByText('Developer tools')).toBeInTheDocument();
});
~~~

Nếu extension output không phải React element, lấy output qua `.get(dataRef)` thay vì `.reactElement()`. Có thể thêm extension phụ thuộc bằng `.add(...)`, truyền config cho extension và mock API qua option `apis`.

### 9.2. Test extension composition

Một extension có thể nhận input từ extension khác. Khi cần kiểm tra composition:

1. Tạo tester từ extension chính.
2. Dùng `.add(...)` để thêm extension cung cấp input.
3. Render React output nếu extension có output React.
4. Dùng `.query(extension)` để đọc output của extension được thêm.
5. Kiểm tra cả nội dung render và dữ liệu trao đổi giữa các extension.

Không kiểm tra toàn bộ extension tree của ứng dụng nếu chỉ cần xác minh một extension. Dùng tester nhỏ giúp test ít phụ thuộc vào các plugin không liên quan.

### 9.3. Test extension config

Nếu extension nhận config, truyền config ngay khi tạo tester:

~~~tsx
const tester = createExtensionTester(deploymentPage, {
  config: {
    title: 'Production deployments',
  },
});

await renderInTestApp(tester.reactElement(), {
  config: {
    app: {
      title: 'DEVOPS_BACKSTAGE test',
    },
  },
});

expect(
  await screen.findByText('Production deployments'),
).toBeInTheDocument();
~~~

Config của extension và config cấp app là hai lớp riêng. Test cả hai nếu extension phụ thuộc vào cấu hình mặc định hoặc override của app.

### 9.4. Test Utility API do plugin tự cung cấp

Nếu plugin công bố Utility API riêng, nên cung cấp mock/fake API cho consumer test. Pattern thường gồm:

- `attachMockApiFactory` để tạo fake có hành vi thực tế.
- `createApiMock` để tạo Jest mock mà các method là `jest.fn()`.
- Export helper từ test entry point của package.

Nhờ vậy app hoặc plugin consumer có thể test component mà không cần dựng service thật.

## 10. Tích hợp plugin vào app dùng new frontend system

Các Backstage app mới dùng new frontend system. Plugin được cài như dependency của `packages/app`, sau đó được app phát hiện qua feature discovery hoặc cài thủ công vào `createApp`.

### 10.1. Cài package frontend

~~~bash
yarn --cwd packages/app add @backstage/plugin-example
~~~

Thay `@backstage/plugin-example` bằng package thật của plugin. Frontend plugin được thêm vào workspace `packages/app`; backend package nếu có được cài vào `packages/backend`.

### 10.2. Feature discovery

App mới thường bật feature discovery trong `app-config.yaml`:

~~~yaml
app:
  packages: all
~~~

Khi feature discovery hoạt động và app được build bằng Backstage CLI, plugin package được thêm vào app dependencies sẽ tự động được phát hiện và cài đặt.

Có thể giới hạn discovery:

~~~yaml
app:
  packages:
    include:
      - '@backstage/plugin-catalog'
      - '@backstage/plugin-scaffolder'
      - '@backstage/plugin-example'
~~~

Hoặc loại trừ package không muốn tự động phát hiện bằng `exclude`. Trước khi chỉnh, kiểm tra app đã dùng `all`, `include` hay `exclude`; không tạo nhiều cấu hình mâu thuẫn.

### 10.3. Cài thủ công qua createApp

Khi feature discovery chưa bật hoặc cần kiểm soát thứ tự feature, import plugin và truyền vào `features`:

~~~tsx
import { createApp } from '@backstage/frontend-defaults';
import examplePlugin from '@backstage/plugin-example/alpha';

const app = createApp({
  features: [examplePlugin],
});

export default app.createRoot();
~~~

Một số plugin export default từ entry point chính, một số plugin mới dùng `/alpha` hoặc subpath khác. Dùng đúng export được README của package công bố. Không tự thêm `/alpha` nếu package không có export đó.

Plugin được phát hiện tự động và cài thủ công có thể được deduplicate bởi app. Tuy vậy, nên chọn một cách quản lý nhất quán để người bảo trì hiểu nguồn cài plugin.

### 10.4. Kiểm tra page và navigation

Plugin cung cấp page extension có thể tự đăng ký navigation item trong new frontend system. App owner có thể cấu hình extension bằng `app.extensions`:

~~~yaml
app:
  extensions:
    - page:example:
        config:
          path: /example
~~~

Tên extension ID và config schema phải lấy từ tài liệu plugin. Không giả định mọi plugin dùng `page:example` hoặc đều có trường `path` giống nhau.

## 11. Đưa plugin vào Software Catalog trong new frontend system

Catalog plugin cung cấp hai blueprint thường dùng:

- `EntityCardBlueprint`: tạo card hiển thị trong entity overview.
- `EntityContentBlueprint`: tạo tab/content trên entity page.

Hai blueprint được export từ `@backstage/plugin-catalog-react/alpha` trong các phiên bản hiện hành có hỗ trợ. Kiểm tra export và trạng thái API theo release mà app đang dùng.

### 11.1. Entity card

Ví dụ tạo card deployment chỉ áp dụng cho Component:

~~~tsx
import { compatWrapper } from '@backstage/core-compat-api';
import { EntityCardBlueprint } from '@backstage/plugin-catalog-react/alpha';

export const deploymentCard = EntityCardBlueprint.make({
  name: 'deployment',
  params: {
    filter: 'kind:component',
    loader: async () =>
      import('./components/DeploymentCard').then(m =>
        compatWrapper(<m.DeploymentCard />),
      ),
  },
});
~~~

`filter` xác định entity nào được phép hiển thị card. `loader` tải component khi cần. `compatWrapper` hữu ích khi component dùng một số API/context legacy trong khi app chuyển sang new frontend system; nếu component thuần new system, dùng cách render phù hợp với package/version thay vì thêm wrapper không cần thiết.

### 11.2. Entity content

Ví dụ tạo tab Kubernetes/deployment:

~~~tsx
import { compatWrapper } from '@backstage/core-compat-api';
import { EntityContentBlueprint } from '@backstage/plugin-catalog-react/alpha';

export const deploymentContent = EntityContentBlueprint.make({
  name: 'deployment',
  params: {
    defaultPath: '/deployment',
    defaultTitle: 'Deployment',
    defaultGroup: 'deployment',
    filter: 'kind:component',
    loader: async () =>
      import('./components/DeploymentContent').then(m =>
        compatWrapper(<m.DeploymentContent />),
      ),
  },
});
~~~

Entity content là nội dung của trang entity, không phải page độc lập. Nó không cần khai báo page router adapter riêng; adapter của entity page đã quản lý route context.

### 11.3. Đóng gói extension thành plugin

Sau khi tạo các extension, export chúng qua một plugin instance:

~~~tsx
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';
import { deploymentCard, deploymentContent } from './entityExtensions';

export default createFrontendPlugin({
  pluginId: 'deployment',
  title: 'Deployment',
  info: {
    packageJson: () => import('../package.json'),
  },
  extensions: [
    deploymentCard,
    deploymentContent,
  ],
});
~~~

Plugin instance là default export của package. `pluginId` phải duy nhất trong app; các extension được namespaced theo plugin ID nếu không chỉ định namespace riêng. Sau đó app cài package này bằng feature discovery hoặc import plugin instance vào `createApp({ features: [...] })`.

### 11.4. Nhóm tab và icon

`defaultGroup` giúp nhóm tab theo mục đích như `overview`, `quality`, `deployment` hoặc `documentation`. App có thể override group qua `app.extensions[...].config.group`.

Nếu extension khai báo icon, entity page cần bật hiển thị icon và icon phải có trong Icons API/bundle:

~~~yaml
app:
  extensions:
    - page:catalog/entity:
        config:
          showNavItemIcons: true
          groups:
            - overview:
                title: Overview
            - deployment:
                title: Deployment
~~~

Tên group và config cần theo schema của Catalog plugin phiên bản đang dùng. Test entity extension bằng `createTestEntityPage` để xác minh card/tab xuất hiện cho đúng entity kind.

## 12. Tích hợp plugin vào legacy frontend system

Một số Backstage app vẫn dùng legacy frontend system với `EntityPage.tsx`, `EntityLayout`, `EntitySwitch` và `EntityLayout.Route`. Plugin cũ hoặc plugin bên thứ ba chưa hỗ trợ new frontend system có thể cần cách tích hợp này.

### 12.1. Thêm plugin vào EntityPage

Ví dụ:

~~~tsx
import {
  EntityLayout,
  EntitySwitch,
  isKind,
} from '@backstage/plugin-catalog';
import { DeploymentContent } from '@internal/plugin-deployment';

const componentPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <ComponentOverview />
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
~~~

Đây là cấu trúc minh họa. `ComponentOverview` và `defaultEntityPage` đại diện cho nội dung hiện có của ứng dụng. Trong app thật, thêm route vào `componentPage` hiện hữu thay vì thay toàn bộ entity page.

### 12.2. Chọn đúng entity kind

`EntitySwitch` cho phép hiển thị page khác nhau theo `Component`, `API`, `Group`, `User`, `System` hoặc `Domain`. Nếu plugin chỉ áp dụng cho Component, không gắn nó vào mọi entity page.

Nếu plugin dùng `useEntity`, component phải được render bên trong entity page để nhận entity context. Nếu render trực tiếp trong test, hãy cấp `EntityProvider` hoặc dùng test entity page.

### 12.3. Test legacy integration

Với legacy app, test component và entity context riêng trước, sau đó kiểm tra EntityPage wiring trong app. Có thể dùng test wrapper của `@backstage/test-utils` và `EntityProvider` tùy package version. Nếu ứng dụng có local helper `wrapInTestApp`, dùng helper đó để cung cấp theme, routing và core app providers.

Không giả định một test của component độc lập chứng minh route đã được gắn vào `EntityPage.tsx`. Cần có test hoặc smoke test riêng cho page integration.

## 13. Kiểm thử route và điều hướng

Component dùng `useRouteRef` hoặc route ref cần route tương ứng được mount trong test. `renderInTestApp` và `renderTestApp` hỗ trợ option `mountedRoutes`.

Ví dụ:

~~~tsx
import { screen } from '@testing-library/react';
import { renderInTestApp } from '@backstage/frontend-test-utils';
import { detailsRouteRef } from './routes';
import { DeploymentLink } from './DeploymentLink';

it('links to the deployment details page', async () => {
  await renderInTestApp(<DeploymentLink />, {
    mountedRoutes: {
      '/deployment/details': detailsRouteRef,
    },
  });

  expect(
    await screen.findByRole('link', { name: 'View deployment' }),
  ).toHaveAttribute('href', '/deployment/details');
});
~~~

Test điều hướng trong new frontend system có thể dùng in-memory `AppHistoryApi` từ render result. Điều này giúp kiểm tra navigation mà không cần tạo browser history riêng hoặc chạy server.

~~~tsx
import { act, screen } from '@testing-library/react';
import { coreApis } from '@backstage/frontend-plugin-api';
import { renderTestApp } from '@backstage/frontend-test-utils';
import { toolsPage } from './alpha';

it('navigates to the tool details view', async () => {
  const { apis } = renderTestApp({
    extensions: [toolsPage],
    initialRouteEntries: ['/tools'],
  });

  const appHistory = apis.get(coreApis.appHistory)!;

  expect(await screen.findByText('All tools')).toBeInTheDocument();

  await act(async () => {
    appHistory.navigate('/tools/details');
  });

  expect(await screen.findByText('Tool details')).toBeInTheDocument();
});
~~~

Không bọc component bằng một `MemoryRouter` riêng nếu test app đã cung cấp routing/history. Hai history độc lập có thể khiến route ref và URL không đồng bộ.

### 13.1. Page router context trong test

Từ frontend system 1.0, app sở hữu browser history chung thông qua `AppHistoryApi`. Mỗi page có thể chọn router adapter riêng. `renderInTestApp` không tự cài adapter của page; nếu component cần React Router context, bọc nó bằng đúng adapter mà page production sử dụng và đặt `mountPath` theo route pattern:

~~~tsx
import { renderInTestApp } from '@backstage/frontend-test-utils';
import { ReactRouterV6PageRouter } from '@backstage/frontend-adapter-react-router-v6';
import { EntityHeader } from './EntityHeader';

await renderInTestApp(
  <ReactRouterV6PageRouter>
    <EntityHeader />
  </ReactRouterV6PageRouter>,
  {
    mountPath: '/catalog/:namespace/:kind/:name',
    initialRouteEntries: ['/catalog/default/component/payment-service'],
  },
);
~~~

Nếu page dùng TanStack Router hoặc router khác, dùng adapter tương ứng. Một test của component độc lập có thể không cần router; hãy chỉ thêm adapter khi component thực sự dùng router-specific hooks hoặc relative links.

## 14. Test permission và feature visibility

Plugin có thể ẩn tab hoặc nút khi user không có permission. Cần test cả hai trường hợp:

| Principal | Permission | Kết quả mong đợi |
| --- | --- | --- |
| Platform admin | Allow | Thấy tab và thao tác được phép |
| Service owner | Allow read | Xem dữ liệu service |
| Developer không thuộc owner | Deny write | Không thấy hoặc không dùng được nút thay đổi |
| Anonymous/guest | Deny | Không thấy nội dung cần đăng nhập |

Mock Permission API:

~~~tsx
import { renderInTestApp, mockApis } from '@backstage/frontend-test-utils';
import { AuthorizeResult } from '@backstage/plugin-permission-common';
import { screen } from '@testing-library/react';
import { DeploymentActions } from './DeploymentActions';

it('hides the deploy button when permission is denied', async () => {
  const permissionApi = mockApis.permission.mock({
    authorize: async () => ({ result: AuthorizeResult.DENY }),
  });

  await renderInTestApp(<DeploymentActions />, {
    apis: [permissionApi],
  });

  expect(
    screen.queryByRole('button', { name: 'Deploy' }),
  ).not.toBeInTheDocument();
});
~~~

Mock API chỉ kiểm tra cách frontend phản ứng với kết quả permission. Backend vẫn phải kiểm tra authorization ở API/action; ẩn nút trên UI không phải biện pháp bảo mật.

## 15. Kiểm thử app integration

Sau khi test component và extension riêng lẻ, cần xác minh plugin được app phát hiện và hiển thị đúng.

### 15.1. Kiểm tra dependency và feature registration

- Package frontend nằm trong `packages/app/package.json`.
- Backend package (nếu có) nằm trong `packages/backend/package.json`.
- Feature discovery có include package cần thiết hoặc plugin được thêm vào `features`.
- Export path đúng package/version.
- Plugin ID và extension ID không trùng.
- Extension filter khớp entity kind/type.
- Backend route/service mà frontend gọi đã được đăng ký.

### 15.2. Test plugin page hoặc extension trong test app

`renderTestApp` có thể dựng app test từ danh sách extensions:

~~~tsx
import { screen } from '@testing-library/react';
import { renderTestApp } from '@backstage/frontend-test-utils';
import { examplePage } from './alpha';

it('installs the example page extension', async () => {
  renderTestApp({
    extensions: [examplePage],
    initialRouteEntries: ['/example'],
  });

  expect(
    await screen.findByRole('heading', { name: 'Example plugin' }),
  ).toBeInTheDocument();
});
~~~

Test này kiểm tra extension có thể tham gia vào app test và route được render. Nó không thay thế việc chạy app thật để kiểm tra bundling, reverse proxy, environment config hoặc backend deployment.

Từ Backstage v1.57, `renderInTestApp`, `renderTestApp` và `createExtensionTester` báo lỗi khi app/extension tree có lỗi trong lúc khởi tạo, kể cả một số trường hợp trước đây chỉ ghi warning như `EXTENSION_IGNORED`. Hãy sửa nguyên nhân trong test setup; chỉ dùng option `isExpectedError` khi lỗi đó thực sự được chủ ý chấp nhận và đã được nhận diện cụ thể.

### 15.3. Smoke test trong môi trường local

Sau khi test tự động đạt:

1. Chạy backend và frontend theo script của workspace.
2. Mở trang plugin hoặc Catalog entity page.
3. Kiểm tra navigation và route.
4. Mở entity có kind/type phù hợp và xác minh tab/card.
5. Kiểm tra API request trong browser network và backend log.
6. Thử entity không phù hợp để xác minh filter.
7. Thử response rỗng và lỗi để xác minh UI.

Nếu plugin có backend integration, smoke test nên dùng sandbox endpoint và dữ liệu test, không dùng production token.

## 16. End-to-end test bằng Playwright

Playwright phù hợp để kiểm tra luồng quan trọng trong trình duyệt thật, ví dụ:

- Developer mở Software Catalog.
- Tìm `payment-service`.
- Mở entity page.
- Chuyển sang tab Deployment.
- Xem trạng thái release.
- Nhấn link tới pipeline hoặc deployment details.

Ví dụ:

~~~ts
import { test, expect } from '@playwright/test';

test('developer can open the deployment tab', async ({ page }) => {
  await page.goto('/catalog/default/component/payment-service');

  await expect(
    page.getByRole('heading', { name: 'Payment Service' }),
  ).toBeVisible();

  await page.getByRole('link', { name: 'Deployment' }).click();

  await expect(
    page.getByRole('heading', { name: 'Deployment status' }),
  ).toBeVisible();
});
~~~

URL và role selector cần theo cấu hình app thực tế. E2E test cần app đang chạy, entity test đã được đăng ký và API dependency được mock hoặc trỏ tới sandbox. Giữ E2E tập trung vào user journey có giá trị; không lặp lại mọi edge case đã được component test bao phủ.

## 17. Chất lượng test và các lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `useApi` báo thiếu provider | Component được render bằng RTL thuần | Dùng `renderInTestApp`, `TestApiProvider` hoặc API context phù hợp |
| `useEntity` báo thiếu entity context | Component nằm ngoài Catalog entity page | Dùng `createTestEntityPage` hoặc `EntityProvider` |
| Test không tìm thấy text ngay sau render | Request/state update bất đồng bộ | Dùng `findBy...` thay cho `getBy...` |
| Test treo khi gọi API | Request chưa được mock hoặc promise không resolve | Thêm MSW handler hoặc mock API method |
| Test gọi ra mạng thật | Thiếu MSW handler cho endpoint | Dùng `registerMswTestHooks`; thêm handler cho mọi request |
| Handler MSW rò sang test khác | Không reset handler giữa các test | Dùng lifecycle helper và tạo handler theo từng test |
| Entity card không xuất hiện | Filter không khớp kind/type hoặc extension chưa được gắn | Kiểm tra entity fixture và extension registration |
| Entity content mất tab route | Content extension khai báo adapter riêng không đúng | Dùng page adapter của entity page; không tạo router lồng sai scope |
| Link route rỗng/không resolve | Route ref chưa mount trong test | Truyền `mountedRoutes` |
| App integration test báo extension ID trùng | Hai extension dùng cùng ID/name trong namespace | Đổi tên extension và kiểm tra plugin namespace |
| Component test pass nhưng app không thấy plugin | Package chưa được discovery hoặc import thủ công | Kiểm tra `app.packages`, dependency và `features` |
| Permission test luôn allow | Test đang dùng API fake mặc định | Inject mock Permission API với kết quả cụ thể |
| Test phụ thuộc class CSS | Assertion gắn với implementation | Dùng role, accessible name và nội dung người dùng thấy |
| Test chập chờn | Dùng timeout cố định hoặc request không kiểm soát | Dùng `findBy...`, mock response và dọn handler |
| Snapshot thay đổi liên tục | Snapshot bao phủ quá nhiều markup | Viết assertion theo hành vi quan trọng |

### 17.1. Tránh những anti-pattern

- Không dùng `setTimeout` để chờ component render.
- Không gọi API thật từ unit/component test.
- Không assert state hoặc tên hook nội bộ.
- Không query DOM bằng selector CSS dài khi có role/label.
- Không mock tất cả child component khiến test mất ý nghĩa tích hợp.
- Không dùng cùng một mutable mock instance cho nhiều test nếu trạng thái có thể rò rỉ.
- Không bỏ qua lỗi console hoặc warning về extension/context; các lỗi này thường báo test setup thiếu.
- Không coi test component là bằng chứng route hoặc feature discovery trong app đã đúng.

## 18. Quy trình phát triển plugin frontend cho DEVOPS_BACKSTAGE

~~~mermaid
flowchart TD
    A["Tạo component/API contract"] --> B["Unit test logic và mapping"]
    B --> C["Component test với renderInTestApp"]
    C --> D["Mock Utility API và HTTP bằng MSW"]
    D --> E["Test entity card/content hoặc extension"]
    E --> F["Đăng ký plugin vào frontend app"]
    F --> G["Kiểm tra feature discovery và route"]
    G --> H["Smoke test app local"]
    H --> I["E2E test luồng quan trọng"]
    I --> J["CI chạy test và build"]
~~~

Trình tự thực hiện:

1. Tạo component có props/API contract rõ ràng.
2. Test formatter, mapper và validation độc lập.
3. Test component với trạng thái loading/success/empty/error.
4. Mock Utility APIs và external HTTP calls.
5. Test entity context, filter và permission.
6. Tạo entity card/content hoặc page extension.
7. Cài và đăng ký plugin trong app theo frontend system đang dùng.
8. Test route, navigation và config.
9. Chạy app local để kiểm tra CSS, network và backend round-trip.
10. Viết Playwright test cho user journey quan trọng.

## 19. Checklist trước khi merge

### Component và API

- [ ] Component hiển thị đúng nội dung và semantics.
- [ ] Loading, success, empty và error states được kiểm tra.
- [ ] Tương tác được test bằng user event.
- [ ] API success/error được mock bằng MSW hoặc API fake phù hợp.
- [ ] Không có request thật tới môi trường ngoài.
- [ ] Accessibility role, label và keyboard interaction phù hợp.

### Backstage context và extension

- [ ] Utility APIs được mock đúng.
- [ ] Entity context được cấp đúng entity.
- [ ] Entity card/content filter đúng kind/type.
- [ ] Permission allow/deny được kiểm tra.
- [ ] Route refs được mount và điều hướng đúng.
- [ ] Extension config và composition được kiểm tra nếu có.

### App integration

- [ ] Plugin package được cài trong đúng workspace.
- [ ] Feature discovery hoặc manual registration hoạt động.
- [ ] Legacy EntityPage/new frontend blueprint được tích hợp đúng.
- [ ] Backend plugin/API route đã được đăng ký nếu cần.
- [ ] Navigation và entity tab/card xuất hiện đúng.
- [ ] App local không có lỗi extension/config.

### CI và vận hành

- [ ] Test chạy qua Backstage CLI.
- [ ] Test không phụ thuộc thứ tự hoặc trạng thái giữa các suite.
- [ ] MSW handlers được reset giữa test.
- [ ] Build app/package thành công.
- [ ] E2E test bao phủ luồng quan trọng.
- [ ] Không có secret hoặc production endpoint trong fixture/test config.

## 20. Bài thực hành định hướng

Hãy phát triển một frontend plugin `deployment` cho DEVOPS_BACKSTAGE để hiển thị trạng thái triển khai của Component.

1. Tạo plugin package và component `DeploymentCard`.
2. Định nghĩa deployment API client với method `getStatus(entityRef)`.
3. Viết unit test cho việc map response thành trạng thái hiển thị.
4. Viết component test cho healthy, degraded, loading và unavailable.
5. Dùng `renderInTestApp` và mock Utility APIs cần thiết.
6. Dùng MSW để mock endpoint deployment backend.
7. Tạo entity fixture `payment-service` có annotation deployment ID.
8. Tạo entity card hoặc entity content extension với filter dành cho Component.
9. Dùng `createTestEntityPage` và `renderTestApp` để test extension.
10. Kiểm tra entity không phải Component không hiển thị card.
11. Thêm plugin vào app qua feature discovery hoặc `createApp({ features })`.
12. Nếu app dùng legacy frontend, thêm tab vào `EntityPage.tsx` bằng `EntityLayout.Route`.
13. Test route và permission của deployment details.
14. Chạy app local, xác minh tab, API request và lỗi backend.
15. Viết Playwright test mở `payment-service` và xem tab Deployment.

**Kết quả mong đợi:** người học có thể kiểm thử React component độc lập, mock Utility APIs và HTTP calls, kiểm tra entity card/content, tích hợp plugin vào đúng frontend system và xác minh hành vi trong ứng dụng DEVOPS_BACKSTAGE.

## Tài liệu tham khảo

- [Backstage – Testing Frontend Plugins](https://backstage.io/docs/frontend-system/building-plugins/testing/)
- [Backstage – Testing with Utility APIs](https://backstage.io/docs/frontend-system/utility-apis/testing/)
- [Backstage – Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/)
- [Backstage – Common Extension Blueprints](https://backstage.io/docs/frontend-system/building-plugins/common-extension-blueprints/)
- [Backstage – Installing Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/)
- [Backstage – Integrate into the Software Catalog (Legacy)](https://backstage.io/docs/plugins/integrating-plugin-into-software-catalog/)
- [Backstage – Test Module](https://backstage.io/docs/tooling/cli/module-test/)
- [Backstage – Release v1.57.0](https://backstage.io/docs/releases/v1.57.0-changelog/)
- [Backstage – Golden Path: Frontend Plugin Testing](https://backstage.io/docs/golden-path/plugins/frontend/testing/)
- [Backstage – Frontend System Migration Guide](https://backstage.io/docs/frontend-system/building-apps/migrating/)
- [React Testing Library](https://testing-library.com/docs/react-testing-library/intro/)
- [MSW – Mock Service Worker](https://mswjs.io/docs/)
- [Playwright – Writing Tests](https://playwright.dev/docs/writing-tests)
