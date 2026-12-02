# Gọi backend qua discovery, fetch và Utility APIs

## 1. Mục tiêu của giao tiếp frontend và backend

Frontend plugin thường cần đọc hoặc cập nhật dữ liệu do backend plugin cung cấp: trạng thái deployment, thông tin từ Software Catalog, lịch sử pipeline, kết quả kiểm tra bảo mật hoặc dữ liệu từ một hệ thống nội bộ. Để làm việc này ổn định, plugin cần biết endpoint nào đang phục vụ backend, gửi request theo cơ chế xác thực của Backstage và cung cấp một giao diện API có thể tái sử dụng.

Backstage cung cấp ba thành phần thường được dùng cùng nhau:

- **Discovery API** tìm base URL của backend plugin theo plugin ID. Frontend không phải tự ghép hostname hoặc giả định backend chạy cùng origin.
- **Fetch API** cung cấp wrapper quanh Fetch API, tích hợp các hành vi dành cho Backstage như xác thực khi cần và hỗ trợ cách định tuyến plugin theo phiên bản.
- **Utility API** đóng gói một hợp đồng TypeScript cùng implementation để component và plugin khác sử dụng mà không phụ thuộc trực tiếp vào cách gọi HTTP.

Trong module **DEVOPS_BACKSTAGE**, ví dụ điển hình là một frontend card gọi backend plugin để lấy trạng thái Argo CD hoặc CI của Component. Card chỉ cần gọi một hàm như `getDeploymentStatus(entityRef)`; API client chịu trách nhiệm tìm endpoint, gửi request, kiểm tra response và chuyển lỗi thành dạng có thể xử lý.

## 2. Chọn đúng cách gọi dịch vụ

Trước khi viết code, xác định API nằm ở đâu và ai nên giữ credential:

| Tình huống | Cách tiếp cận | Khi nào phù hợp |
| --- | --- | --- |
| Backend plugin của chính Backstage app | Discovery API + Fetch API | Frontend gọi endpoint do plugin backend cung cấp |
| Backend plugin khác trong cùng Backstage deployment | Discovery API + Fetch API | Plugin cần đọc API của plugin khác qua public backend route |
| Dịch vụ ngoài hỗ trợ CORS và user authentication | Fetch API gọi trực tiếp | Người dùng được xác thực trực tiếp với dịch vụ ngoài |
| Dịch vụ ngoài không hỗ trợ CORS hoặc cần proxy | Backstage Proxy + Discovery API + Fetch API | Chỉ cần chuyển tiếp HTTP có kiểm soát |
| Dịch vụ ngoài cần credential bí mật hoặc logic nghiệp vụ | Custom backend plugin | Backend giữ secret, kiểm tra quyền và gọi upstream |
| Nhiều component cần dùng chung một client | Utility API | Muốn có interface ổn định, dễ mock và thay implementation |

Discovery và Fetch không thay thế backend plugin. Chúng giải quyết việc định tuyến và gửi request từ frontend. Nếu request cần API key bí mật, quyền service-to-service hoặc kiểm soát nghiệp vụ, hãy đặt logic đó ở backend.

## 3. Luồng giao tiếp tổng quát

~~~mermaid
flowchart LR
    UI[React component] --> U[Utility API / API client]
    U --> D[Discovery API]
    D --> URL[Backend base URL]
    U --> F[Fetch API]
    URL --> F
    F --> AUTH[Backstage auth behavior]
    AUTH --> BE[Backstage backend plugin]
    BE --> UP[Database / external service]
    UP --> BE
    BE --> F
    F --> U
    U --> UI
~~~

Component không cần biết hostname của backend, cấu hình reverse proxy hoặc token nội bộ. API client nhận các Utility APIs qua dependency injection và dùng chúng khi cần.

## 4. API Ref và Utility API là gì?

Utility API là một interface TypeScript được truy cập thông qua một API reference (`ApiRef`). `ApiRef` định danh hợp đồng; implementation thực tế được cung cấp bởi plugin hoặc app.

| Thành phần | Vai trò |
| --- | --- |
| API interface | Khai báo các phương thức và kiểu dữ liệu mà consumer được phép gọi |
| API Ref | Định danh API và cho phép framework tìm implementation |
| API factory/extension | Tạo implementation cùng các dependency cần thiết |
| `useApi` | Lấy implementation trong React component |
| `DiscoveryApi` | Tìm base URL backend theo plugin ID |
| `FetchApi` | Gửi HTTP request theo cơ chế của Backstage |

Một API client có thể thay đổi từ gọi backend nội bộ sang proxy hoặc mock mà không cần sửa component consumer, miễn là implementation vẫn đáp ứng interface.

## 5. Discovery API ở frontend

Frontend Discovery API có phương thức:

~~~ts
getBaseUrl(pluginId: string): Promise<string>
~~~

Ví dụ gọi:

~~~ts
const baseUrl = await discoveryApi.getBaseUrl('deployment');
~~~

Giá trị trả về là base URL của backend plugin `deployment`, không có dấu `/` ở cuối. Trong một deployment đơn giản, URL có thể giống `/api/deployment`; trong môi trường có reverse proxy, split backend hoặc routing tùy chỉnh, URL có thể khác.

**Hãy gọi `getBaseUrl` ngay trước request.** Không lấy URL một lần khi khởi tạo API client rồi lưu cache lâu dài. Discovery có thể áp dụng routing động và trả về endpoint phù hợp tại thời điểm request.

Plugin ID phải khớp với `pluginId` mà backend plugin đăng ký. Ví dụ backend plugin có `pluginId: 'deployment'` thì frontend tìm bằng `getBaseUrl('deployment')`.

## 6. Fetch API ở frontend

Fetch API là wrapper quanh `fetch`:

~~~ts
const response = await fetchApi.fetch(url, {
  method: 'GET',
});
~~~

Fetch API có thể tự thêm thông tin xác thực Backstage khi request cần xác thực. Vì vậy, khi gọi backend plugin Backstage, thông thường không cần tự đọc identity rồi tự ghép `Authorization` header.

Fetch API vẫn trả về `Response`. Consumer phải kiểm tra `response.ok`, đọc body theo content type và xử lý lỗi. `fetch` không tự reject Promise chỉ vì server trả HTTP 400, 401, 403 hoặc 500.

Một số phiên bản Fetch API còn hỗ trợ URL protocol `plugin://<pluginId>/<path>` và tự resolve qua Discovery API. Hãy kiểm tra API reference của phiên bản đang pin trước khi dùng dạng này; cách tường minh `getBaseUrl` rồi `fetchApi.fetch` vẫn giúp thấy rõ luồng định tuyến trong ví dụ và dễ debug.

## 7. Gọi backend trực tiếp từ React component

Ví dụ một Component page cần lấy trạng thái deployment từ backend plugin có ID `deployment`:

~~~tsx
import { useEffect, useState } from 'react';
import {
  discoveryApiRef,
  fetchApiRef,
  useApi,
} from '@backstage/core-plugin-api';

type DeploymentStatus = {
  entityRef: string;
  application: string;
  syncStatus: 'Synced' | 'OutOfSync' | 'Unknown';
  healthStatus: 'Healthy' | 'Progressing' | 'Degraded' | 'Unknown';
};

export function DeploymentStatusCard({
  entityRef,
}: {
  entityRef: string;
}) {
  const discoveryApi = useApi(discoveryApiRef);
  const fetchApi = useApi(fetchApiRef);
  const [status, setStatus] = useState<DeploymentStatus>();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string>();

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setLoading(true);
      setError(undefined);

      try {
        const baseUrl = await discoveryApi.getBaseUrl('deployment');
        const query = new URLSearchParams({ entityRef });
        const response = await fetchApi.fetch(
          baseUrl + '/deployments?' + query.toString(),
        );

        if (!response.ok) {
          throw new Error(
            'Deployment API trả về HTTP ' + response.status,
          );
        }

        const result = (await response.json()) as DeploymentStatus;
        if (!cancelled) {
          setStatus(result);
        }
      } catch (cause) {
        if (!cancelled) {
          setError(
            cause instanceof Error ? cause.message : 'Không thể tải trạng thái',
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, [discoveryApi, fetchApi, entityRef]);

  if (loading) return <p>Đang tải trạng thái triển khai...</p>;
  if (error) return <p role="alert">{error}</p>;
  if (!status) return <p>Chưa có dữ liệu triển khai.</p>;

  return (
    <section>
      <h3>{status.application}</h3>
      <p>Sync: {status.syncStatus}</p>
      <p>Health: {status.healthStatus}</p>
    </section>
  );
}
~~~

Đây là ví dụ theo Classic Frontend System. Component quản lý loading, error, empty và success states; effect có cờ hủy để tránh cập nhật state sau khi component unmount hoặc entity thay đổi. Trong ứng dụng thực tế, nên dùng API client chung và schema validation thay vì lặp logic HTTP ở nhiều component.

## 8. Xây dựng API client dùng chung

Đầu tiên, định nghĩa hợp đồng API:

~~~ts
export type DeploymentStatus = {
  entityRef: string;
  application: string;
  syncStatus: string;
  healthStatus: string;
  revision: string;
};

export interface DeploymentApi {
  getStatus(entityRef: string): Promise<DeploymentStatus>;
}
~~~

API interface chỉ mô tả nghiệp vụ. Nó không để lộ Discovery API, Fetch API hoặc URL backend cho component consumer.

Implementation sử dụng Discovery và Fetch:

~~~ts
// Chỉ phụ thuộc vào hai phương thức mà API client cần.
// Structural types này dùng được với refs của Classic và New Frontend System.
type BackendDiscovery = {
  getBaseUrl(pluginId: string): Promise<string>;
};

type BackstageFetch = {
  fetch(input: RequestInfo | URL, init?: RequestInit): Promise<Response>;
};

export class DeploymentApiClient implements DeploymentApi {
  constructor(
    private readonly discoveryApi: BackendDiscovery,
    private readonly fetchApi: BackstageFetch,
  ) {}

  async getStatus(entityRef: string): Promise<DeploymentStatus> {
    const baseUrl = await this.discoveryApi.getBaseUrl('deployment');
    const query = new URLSearchParams({ entityRef });
    const response = await this.fetchApi.fetch(
      baseUrl + '/deployments?' + query.toString(),
    );

    if (!response.ok) {
      throw new Error(
        'Không thể đọc deployment status: HTTP ' + response.status,
      );
    }

    const body: unknown = await response.json();
    return body as DeploymentStatus;
  }
}
~~~

Ví dụ cast kiểu để tập trung vào luồng gọi. Production client nên validate `body` bằng schema runtime như Zod hoặc validator tương đương; TypeScript type assertion không xác minh JSON thực tế từ server.

## 9. Đăng ký Utility API trong Classic Frontend System

Với Classic Frontend System, tạo API Ref và đăng ký factory trong plugin:

~~~ts
import {
  createApiRef,
  createApiFactory,
  createPlugin,
  discoveryApiRef,
  fetchApiRef,
} from '@backstage/core-plugin-api';

export const deploymentApiRef =
  createApiRef<DeploymentApi>({
    id: 'plugin.deployment.service',
  });

export const deploymentPlugin = createPlugin({
  id: 'deployment',
  apis: [
    createApiFactory({
      api: deploymentApiRef,
      deps: {
        discoveryApi: discoveryApiRef,
        fetchApi: fetchApiRef,
      },
      factory: ({ discoveryApi, fetchApi }) =>
        new DeploymentApiClient(discoveryApi, fetchApi),
    }),
  ],
});
~~~

Sau khi đăng ký, component trong app có thể lấy API:

~~~tsx
import { useApi } from '@backstage/core-plugin-api';
import { deploymentApiRef } from '../api';

export function DeploymentPanel({ entityRef }: { entityRef: string }) {
  const deploymentApi = useApi(deploymentApiRef);
  // Gọi deploymentApi.getStatus(entityRef) trong effect hoặc query hook.
  return <div>Deployment panel</div>;
}
~~~

`ApiRef` ID nên theo quy ước `plugin.<plugin-id>.<api-name>`. API được chia sẻ cho plugin khác nên được export từ package `-react` hoặc package public phù hợp, để consumer không phải import từ implementation package.

## 10. Đăng ký Utility API trong New Frontend System

New Frontend System sử dụng `@backstage/frontend-plugin-api`, `ApiBlueprint` và `coreApis`. API contract có thể được export từ package `-react`:

~~~ts
import { createApiRef } from '@backstage/frontend-plugin-api';

export const deploymentApiRef =
  createApiRef<DeploymentApi>().with({
    id: 'plugin.deployment.client',
  });
~~~

Plugin cung cấp implementation qua API extension:

~~~tsx
import {
  ApiBlueprint,
  coreApis,
  createFrontendPlugin,
} from '@backstage/frontend-plugin-api';
import { deploymentApiRef } from '@internal/plugin-deployment-react';

const deploymentApi = ApiBlueprint.make({
  name: 'client',
  params: defineParams =>
    defineParams({
      api: deploymentApiRef,
      deps: {
        discoveryApi: coreApis.discovery,
        fetchApi: coreApis.fetch,
      },
      factory: ({ discoveryApi, fetchApi }) =>
        new DeploymentApiClient(discoveryApi, fetchApi),
    }),
});

export default createFrontendPlugin({
  pluginId: 'deployment',
  extensions: [deploymentApi],
});
~~~

Khi plugin được cài vào app, framework khởi tạo API extension và dependency theo thứ tự. Component tiêu thụ API bằng `useApi(deploymentApiRef)` từ `@backstage/frontend-plugin-api`.

Với New Frontend System, ưu tiên `coreApis.discovery`, `coreApis.fetch`, `coreApis.config`, `coreApis.identity` và `coreApis.toast`. Các core refs riêng lẻ trong `@backstage/frontend-plugin-api`, ví dụ `discoveryApiRef`, đã được đánh dấu deprecated trong tài liệu hiện hành; API refs từ `@backstage/core-plugin-api` của Classic Frontend System vẫn thuộc mô hình cũ.

## 11. Khi nào nên dùng Utility API?

Gọi Discovery và Fetch trực tiếp trong component phù hợp với request nhỏ, chỉ dùng một lần. Nên đóng gói thành Utility API khi:

- Nhiều component hoặc nhiều plugin cần gọi cùng backend.
- Có nhiều endpoint và logic mapping/error handling.
- Cần thay đổi giữa backend trực tiếp, proxy hoặc mock mà không sửa consumer.
- Muốn tái sử dụng client trong nhiều extension.
- Muốn kiểm thử component bằng một mock API nhỏ.
- Cần giữ contract nghiệp vụ ổn định trong khi backend implementation thay đổi.

Ví dụ API có thể cung cấp `getStatus`, `getHistory`, `retryDeployment` thay vì để mỗi component tự dựng URL và tự quyết định HTTP method. Với action ghi như retry hoặc deploy, backend vẫn phải kiểm tra permission và quyền nguồn đích.

## 12. Dùng Fetch API với Backstage Proxy

Proxy phù hợp khi upstream API đã tồn tại nhưng không hỗ trợ CORS, chỉ có thể truy cập từ backend network hoặc cần thêm header định tuyến. Cấu hình proxy trong `app-config.yaml`:

Đảm bảo backend đã mount proxy plugin. Trong app mặc định, plugin này thường đã được thêm; nếu chưa có, đăng ký trong `packages/backend/src/index.ts`:

~~~ts
backend.add(import('@backstage/plugin-proxy-backend'));
~~~

~~~yaml
proxy:
  endpoints:
    /deployment-service:
      target: https://deployment-api.sandbox.example.test/v1
      credentials: require
      allowedMethods:
        - GET
~~~

Request từ frontend đi tới route proxy do Backstage backend cung cấp:

~~~ts
const proxyBaseUrl = await discoveryApi.getBaseUrl('proxy');
const response = await fetchApi.fetch(
  proxyBaseUrl + '/deployment-service/status',
);
~~~

Proxy được mount dưới `/api/proxy`. Khi Discovery API trả base URL của plugin `proxy`, client chỉ cần thêm route đã khai báo trong `proxy.endpoints`.

Giá trị `credentials: require` yêu cầu request có Backstage user hoặc service credentials; đây là mặc định an toàn. `allowedMethods: ['GET']` giới hạn proxy ở thao tác đọc. Nếu cần POST/PUT/DELETE, chỉ mở method cụ thể sau khi đã đánh giá quyền và tác động.

## 13. Giới hạn và rủi ro của Proxy

Proxy chỉ chuyển tiếp request; nó không tự hiểu quyền nghiệp vụ của từng user trong hệ thống upstream. Đặc biệt, nếu cấu hình một Authorization header dùng chung ở proxy, mọi user có thể gọi được route proxy có nguy cơ sử dụng chung credential đó.

Các nguyên tắc:

- Không đưa secret vào frontend hoặc Catalog entity.
- Không inject credential quyền rộng qua proxy chỉ để browser gọi API.
- Giới hạn `allowedMethods` và `allowedHeaders`.
- Không forward cookie hoặc header nhận diện nội bộ nếu upstream không cần.
- Không đặt `credentials: dangerously-allow-unauthenticated` cho endpoint nhạy cảm.
- Không forward Backstage token tới upstream nếu upstream không được thiết kế để xác minh token đó.
- Nếu upstream cần service credential hoặc logic phân quyền theo user, tạo backend plugin chuyên biệt.

Backstage Proxy mặc định chỉ forward các header an toàn; header nhạy cảm như Authorization phải được cho phép rõ ràng qua `allowedHeaders`. Cấu hình này cần được review như một ranh giới bảo mật.

## 14. Khi nào cần tạo backend plugin riêng?

Tạo backend plugin nếu request cần một trong các khả năng:

- Giữ API key, client secret hoặc service account credential.
- Gọi nhiều upstream APIs rồi hợp nhất kết quả.
- Áp dụng permission policy, ownership hoặc tenant isolation.
- Validate input và kiểm soát các hành động ghi.
- Cache, retry, rate limiting hoặc audit log.
- Chuyển đổi dữ liệu upstream thành response contract ổn định.

Ví dụ frontend gọi `GET /api/deployment/deployments?entityRef=component:default/payments-api`; backend đọc Catalog entity, xác minh user có quyền xem, lấy mapping deployment từ cấu hình và gọi Argo CD bằng service credential. Browser chỉ nhận dữ liệu đã được phép, không nhận Argo CD token.

## 15. Backend plugin và route xác thực

Backend plugin New Backend System đăng ký route qua `coreServices.httpRouter`. Route của backend được bảo vệ xác thực theo mặc định; chỉ những endpoint thật sự công khai, như health check không chứa dữ liệu, mới nên được khai báo cho phép unauthenticated.

Ví dụ route đơn giản:

~~~ts
import { coreServices, createBackendPlugin } from '@backstage/backend-plugin-api';
import { Router } from 'express';

export default createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        logger: coreServices.logger,
      },
      async init({ httpRouter, logger }) {
        const router = Router();

        router.get('/health', (_req, res) => {
          logger.info('Deployment plugin health check');
          res.json({ status: 'ok' });
        });

        router.get('/deployments', async (_req, res) => {
          // Thay bằng service có validation, authz và upstream client.
          res.json({ items: [] });
        });

        httpRouter.use(router);
      },
    });
  },
});
~~~

Đây là skeleton minh họa. Route thật cần validate query/body, xác thực principal, kiểm tra permission, xử lý lỗi và giới hạn dữ liệu trả về. Không coi việc request đã có Backstage token là bằng chứng user được phép đọc mọi deployment.

## 16. Backend-to-backend Discovery Service

Discovery Service ở backend khác với Discovery API ở frontend. Backend plugin nhận service qua dependency injection:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export default createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        discovery: coreServices.discovery,
        auth: coreServices.auth,
      },
      async init({ discovery, auth }) {
        const catalogUrl = await discovery.getBaseUrl('catalog');
        // Dùng catalogUrl và auth ngay trước request tới Catalog backend.
      },
    });
  },
});
~~~

`getBaseUrl(pluginId)` trả internal base URL phù hợp cho giao tiếp service-to-service trong backend deployment. `getExternalBaseUrl(pluginId)` trả external URL có thể truy cập từ bên ngoài, ví dụ khi cần cung cấp callback/webhook URL. Không dùng external URL cho request nội bộ nếu internal URL là lựa chọn đúng.

Tương tự frontend Discovery API, gọi Discovery Service ngay trước request thay vì lưu base URL vĩnh viễn trong singleton client. Discovery có thể định tuyến khác nhau khi backend được chia thành nhiều deployment.

## 17. Service-to-service authentication giữa backend plugins

Discovery chỉ tìm endpoint; nó không cấp quyền truy cập. Backend-to-backend request cần token phù hợp. Với New Backend System, dùng `coreServices.auth` để tạo plugin request token và gửi trong Authorization header.

Ví dụ một background task gọi Catalog bằng identity của chính plugin:

Trong plugin init ở phần trước, inject thêm `coreServices.auth`; nếu request chạy trong Express handler thay mặt người dùng, inject thêm `coreServices.httpAuth` để lấy credentials từ request.

~~~ts
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: await auth.getOwnServiceCredentials(),
  targetPluginId: 'catalog',
});

const catalogUrl = await discovery.getBaseUrl('catalog');
const response = await fetch(catalogUrl + '/entities/by-query', {
  headers: {
    Authorization: 'Bearer ' + token,
  },
});
~~~

Nếu request được thực hiện bên trong handler thay mặt người dùng, lấy credentials từ request qua `httpAuth.credentials(req)` rồi truyền vào `onBehalfOf`. Cách này giữ ngữ cảnh người gọi và permission trên đường đi giữa các plugin.

Không lưu hoặc tái sử dụng plugin request token. Gọi `getPluginRequestToken` ngay trước request vì token có thời hạn và được cấp cho target plugin cụ thể. Không tắt default backend authentication toàn cục để làm request chạy được.

## 18. Các Utility APIs thường dùng

Backstage cung cấp nhiều Utility APIs để plugin tương tác với framework:

| Utility API | Công dụng | Ví dụ |
| --- | --- | --- |
| Discovery | Tìm backend base URL | Gọi plugin `catalog`, `deployment` hoặc `proxy` |
| Fetch | Gửi HTTP request có tích hợp hành vi Backstage | Gọi backend API |
| Config | Đọc cấu hình frontend được phép expose | Title, feature configuration không bí mật |
| Identity | Đọc user identity/profile và Backstage token | Hiển thị user context hoặc dùng trong flow phù hợp |
| Permission | Kiểm tra quyền của user đối với action/resource | Ẩn/disable action khi bị từ chối |
| Error | Chuyển lỗi tới hệ thống xử lý lỗi chung | Báo lỗi API không mong đợi |
| Toast | Hiển thị thông báo ngắn | Báo lưu thành công/thất bại |
| Storage | Lưu state phía client theo bucket | Lưu filter hoặc lựa chọn giao diện |
| Analytics | Ghi nhận sự kiện sử dụng | Đo số lần mở deployment panel |

Chỉ đọc config được thiết kế để công khai cho frontend. Không đặt API key, database password hoặc backend secret dưới config mà frontend có thể truy cập.

## 19. Dùng useApi và xử lý API không bắt buộc

Trong React component, `useApi(apiRef)` là cách thông thường để lấy Utility API:

~~~tsx
import { useApi, coreApis } from '@backstage/frontend-plugin-api';

export function AppTitle() {
  const configApi = useApi(coreApis.config);
  return <h1>{configApi.getString('app.title')}</h1>;
}
~~~

`useApi` giả định API đã được đăng ký. Nếu không resolve được API Ref, hook sẽ throw. Với API thực sự optional, New Frontend System có `useApiHolder`; kiểm tra API có tồn tại trước khi dùng.

Khi bắt lỗi để nhận biết API không được cung cấp, chỉ bắt `NotImplementedError` bằng helper `NotImplementedError.is(error)`. Không catch mọi exception rồi coi API là absent, vì có thể nuốt lỗi khởi tạo hoặc Promise suspension của React.

## 20. Quản lý response và lỗi HTTP

API client nên thống nhất cách chuyển HTTP response thành dữ liệu hoặc lỗi:

| HTTP status | Ý nghĩa thường gặp | Cách xử lý ở UI |
| --- | --- | --- |
| 200–299 | Request thành công | Parse và validate response |
| 400 | Input/query không hợp lệ | Hiển thị thông báo hoặc sửa input |
| 401 | Chưa xác thực hoặc credential hết hạn | Yêu cầu đăng nhập lại theo auth flow |
| 403 | Đã xác thực nhưng không có quyền | Hiển thị thông báo không được phép |
| 404 | Resource không tồn tại hoặc không thuộc phạm vi truy cập | Empty/not-found state |
| 409 | Xung đột trạng thái | Yêu cầu refresh hoặc xử lý conflict |
| 429 | Vượt rate limit | Backoff và hiển thị retry guidance |
| 5xx | Backend/upstream lỗi | Hiển thị lỗi có thể thử lại, ghi correlation ID |

Không đưa raw stack trace hoặc response body nội bộ lên giao diện. API client có thể tạo lỗi có status và message an toàn; component quyết định cách hiển thị qua error state, Error API hoặc Toast API.

## 21. Pagination, timeout, cancellation và retry

Một request đơn giản có thể trở thành vấn đề khi plugin đọc hàng nghìn Application hoặc gọi upstream chậm. Thiết kế client cần:

- Dùng pagination hoặc cursor cho danh sách lớn.
- Đặt timeout phù hợp và hỗ trợ `AbortSignal` khi component unmount hoặc query thay đổi.
- Tránh gửi request lặp lại do React render; dùng effect/query library với dependency rõ ràng.
- Retry có giới hạn cho lỗi tạm thời và request idempotent.
- Không tự retry các thao tác ghi như deploy, delete hoặc retry job nếu chưa có idempotency key.
- Cache dữ liệu có thời hạn phù hợp và invalidation sau mutation.
- Hủy request cũ khi người dùng chuyển entity hoặc filter.

Discovery base URL nên được resolve ngay trước từng request. Có thể cache dữ liệu nghiệp vụ theo entity và thời gian, nhưng không nên nhầm cache kết quả với cache URL backend.

## 22. Bảo mật khi gọi backend và API bên ngoài

Frontend code được tải xuống trình duyệt và có thể được người dùng xem. Vì vậy:

- Không đặt API key, client secret, service token hoặc credential dùng chung trong frontend.
- Dùng Fetch API cho request tới Backstage backend để áp dụng auth behavior phù hợp.
- Backend phải kiểm tra authentication, authorization và input; UI ẩn nút không phải security boundary.
- Dùng backend proxy chỉ cho các endpoint và method được giới hạn.
- Nếu upstream cần credential bí mật, ưu tiên custom backend plugin.
- Validate entity reference, URL, query và path parameter trước khi dùng.
- Không cho backend fetch URL tùy ý do người dùng cung cấp; tránh SSRF.
- Giới hạn dữ liệu trả về theo user/ownership/tenant.
- Không log token, cookie, Authorization header hoặc payload nhạy cảm.
- Dùng HTTPS/TLS và trust store đúng; không tắt certificate verification trong production.

Nếu frontend gửi request trực tiếp tới third-party API, upstream cần CORS và authentication phù hợp với user. Không dùng credential của service trong browser để né CORS.

## 23. Kiểm thử Utility APIs và API client

Backstage có `mockApis` trong `@backstage/frontend-test-utils`. Có thể mock Discovery API và truyền implementation vào `renderInTestApp`:

~~~tsx
import { renderInTestApp, mockApis } from '@backstage/frontend-test-utils';
import { screen } from '@testing-library/react';

it('loads deployment data through the API client', async () => {
  const discovery = mockApis.discovery.mock({
    getBaseUrl: async pluginId =>
      'http://backstage.test/api/' + pluginId,
  });

  const fetch = mockApis.fetch.mock({
    fetch: async () =>
      new Response(
        JSON.stringify({
          entityRef: 'component:default/payments-api',
          application: 'payments-api',
          syncStatus: 'Synced',
          healthStatus: 'Healthy',
          revision: 'abc123',
        }),
        {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        },
      ),
  });

  await renderInTestApp(<DeploymentStatusCard entityRef="component:default/payments-api" />, {
    apis: [discovery, fetch],
  });

  expect(await screen.findByText('Synced')).toBeInTheDocument();
});
~~~

Ví dụ minh họa cách cung cấp mock API; tùy version của `mockApis.fetch`, có thể cần cấu hình handler hoặc mock implementation theo type hiện hành. Ngoài happy path, kiểm tra discovery reject, fetch network error, HTTP 401/403/404/500, JSON sai schema và response chậm.

Với API client được chia sẻ, tạo mock riêng theo interface của client để test component không phụ thuộc HTTP. Dùng MSW hoặc backend test harness cho integration test để xác minh request thực, headers, route và response contract.

## 24. Troubleshooting

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `getBaseUrl` trả URL không đúng | Plugin ID sai hoặc discovery/reverse proxy config chưa đúng | So sánh với `pluginId` backend và routing thực tế |
| Frontend nhận 404 | Backend plugin chưa đăng ký hoặc path sai | Kiểm tra backend entrypoint và route |
| Frontend nhận 401 | Request thiếu Backstage credentials hoặc session hết hạn | Dùng Fetch API, kiểm tra auth state và backend auth policy |
| Frontend nhận 403 | User đã xác thực nhưng permission policy từ chối | Kiểm tra permission backend và resource ownership |
| Native `fetch` chạy nhưng `fetchApi` khác | Auth/protocol middleware hoặc URL khác nhau | Kiểm tra URL, headers và Fetch API version |
| API ngoài bị CORS | Upstream không cho phép origin của Backstage | Dùng CORS đúng hoặc proxy/backend plugin |
| Proxy trả 401 | Endpoint yêu cầu Backstage credentials | Kiểm tra `credentials` và request auth |
| Proxy upstream trả 403 | Credential upstream hoặc quyền service sai | Kiểm tra upstream policy, allowed headers/methods |
| Request POST mất body | Proxy đã tiêu thụ request body trước khi chuyển tiếp | Xem `proxy.reviveConsumedRequestBodies` và Content-Type |
| Utility API không resolve | Factory/extension chưa đăng ký hoặc sai ApiRef ID | Kiểm tra plugin feature, extension và API ownership |
| `useApi` throw | API không có implementation trong app | Kiểm tra plugin cung cấp API và app feature list |
| UI loading vô hạn | Promise không settle hoặc error path không cập nhật state | Kiểm tra network, timeout và finally handling |
| Backend-to-backend nhận 401 | Thiếu service token hoặc target plugin ID sai | Dùng `auth.getPluginRequestToken` với đúng target |
| Token backend hết hạn | Token bị cache/reuse | Lấy token mới ngay trước mỗi request |
| Gọi nhầm backend instance | URL được cache quá sớm hoặc dùng hardcode | Resolve discovery ngay trước request |

Thứ tự điều tra nên là **plugin ID → Discovery URL → request path → Fetch/auth → backend route → permission → upstream/proxy → response parsing/UI state**. Giữ request ID và correlation ID để nối frontend, backend và upstream logs.

## 25. Bài thực hành

Xây dựng Deployment panel cho Component `payments-api` trong DEVOPS_BACKSTAGE:

1. Tạo backend plugin có ID `deployment` và route đọc trạng thái deployment.
2. Bảo vệ route bằng Backstage authentication và permission phù hợp.
3. Tạo API interface `DeploymentApi` với phương thức `getStatus(entityRef)`.
4. Viết `DeploymentApiClient` sử dụng Discovery API và Fetch API.
5. Đăng ký client bằng API factory trong Classic Frontend System hoặc API Blueprint trong New Frontend System.
6. Tạo component dùng `useApi(deploymentApiRef)` và hiển thị loading, error, empty, success states.
7. Xác nhận Discovery API tìm đúng backend URL khi chạy local và qua reverse proxy.
8. Thử gọi API ngoài qua proxy với `allowedMethods: ['GET']`.
9. Nếu upstream cần secret, chuyển credential sang backend plugin và không expose trong frontend.
10. Tạo backend-to-backend request tới Catalog bằng Discovery Service và plugin request token.
11. Kiểm thử 401, 403, 404, 429 và 5xx.
12. Viết frontend test bằng `mockApis.discovery` và `mockApis.fetch`.
13. Xác minh user không có quyền không thể gọi route bằng cách gửi request trực tiếp.
14. Ghi lại API contract, plugin ID, endpoint, auth flow và cách xử lý lỗi.

Bảng ghi nhận:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| Backend route | Route hoạt động với plugin ID đúng | ... |
| Discovery | Base URL được resolve theo môi trường | ... |
| Fetch | Request gửi đúng path và auth | ... |
| Utility API | Component chỉ phụ thuộc interface nghiệp vụ | ... |
| Frontend system | Factory/Blueprint được đăng ký đúng | ... |
| Proxy | Chỉ cho phép route và method cần thiết | ... |
| Backend auth | Request không hợp lệ bị từ chối | ... |
| Service-to-service | Token đúng target và không bị reuse | ... |
| Error handling | UI có loading/error/empty/success states | ... |
| Tests | Discovery/Fetch và API client được mock | ... |

## 26. Checklist và tiêu chí hoàn thành

- [ ] Đã xác định API nằm ở backend plugin, plugin khác, external API hay proxy.
- [ ] Frontend dùng Discovery API để tìm base URL theo plugin ID.
- [ ] Gọi `getBaseUrl` ngay trước request; không hardcode hoặc cache URL lâu dài.
- [ ] Frontend dùng Fetch API cho request Backstage cần auth behavior.
- [ ] API client kiểm tra `response.ok`, parse và validate response.
- [ ] API interface/ApiRef được đặt ở package có thể chia sẻ nếu plugin khác cần dùng.
- [ ] Classic Frontend dùng API factory và refs đúng package.
- [ ] New Frontend System dùng `coreApis`, `ApiBlueprint` và `createFrontendPlugin` theo version hiện hành.
- [ ] Component lấy API qua `useApi` và xử lý loading/error/empty/success.
- [ ] Proxy route giới hạn credentials, methods và headers.
- [ ] Secret upstream chỉ được giữ ở backend/secret manager.
- [ ] Backend route kiểm tra authentication, authorization và input.
- [ ] Backend-to-backend dùng Discovery Service và plugin request token đúng target.
- [ ] Token service-to-service được tạo ngay trước request, không lưu hoặc reuse.
- [ ] Request thay mặt user giữ credentials của người gọi khi phù hợp.
- [ ] Có timeout, cancellation, pagination, retry và cache policy phù hợp.
- [ ] Unit/integration tests mock Discovery, Fetch và API client.
- [ ] Đã kiểm tra 401, 403, 404, 429, 5xx và network failure.
- [ ] Không có credential hoặc dữ liệu nhạy cảm trong frontend bundle, logs hay error messages.
- [ ] Đã kiểm tra hoạt động khi Backstage chạy sau reverse proxy hoặc split backend.

Người học hoàn thành chủ đề **Plugin frontend — Gọi backend qua discovery, fetch và Utility APIs** khi có thể gọi đúng backend theo plugin ID, dùng Fetch API theo cơ chế xác thực của Backstage, đóng gói HTTP client thành Utility API, lựa chọn proxy hoặc backend plugin cho external services và xác thực service-to-service giữa backend plugins. Đây là nền tảng để **DEVOPS_BACKSTAGE** xây dựng frontend plugin có thể triển khai ở nhiều môi trường, dễ kiểm thử và giữ credential cùng logic phân quyền ở đúng ranh giới.

## Tài liệu tham khảo

- [Backstage — Consuming Utility APIs](https://backstage.io/docs/frontend-system/utility-apis/consuming/)
- [Backstage — Creating Utility APIs](https://backstage.io/docs/frontend-system/utility-apis/creating/)
- [Backstage — Testing with Utility APIs](https://backstage.io/docs/frontend-system/utility-apis/testing/)
- [Backstage — Utility APIs Overview](https://backstage.io/docs/api/utility-apis/)
- [Backstage — DiscoveryApi Reference](https://backstage.io/api/stable/types/_backstage_frontend-plugin-api.index.DiscoveryApi.html)
- [Backstage — FetchApi Reference](https://backstage.io/api/next/types/_backstage_frontend-plugin-api.index.FetchApi.html)
- [Backstage — Using the Backstage Proxy from Within a Plugin](https://backstage.io/docs/tutorials/using-backstage-proxy-within-plugin/)
- [Backstage — Proxying](https://backstage.io/docs/plugins/proxying/)
- [Backstage — Backend Discovery Service](https://backstage.io/docs/backend-system/core-services/discovery/)
- [Backstage — Service-to-Service Authentication](https://backstage.io/docs/next/auth/service-to-service-auth/)
- [Backstage — HTTP Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
