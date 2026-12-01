# Gọi plugin khác bằng giao thức API và thông tin xác thực phù hợp

## 1. Mục tiêu bài học

Backend plugin trong Backstage được thiết kế như các dịch vụ độc lập. Mỗi plugin công bố một API, còn plugin khác gọi API đó qua network. Ngay cả khi nhiều plugin được cài trong cùng một backend process, chúng vẫn không nên gọi trực tiếp hàm nội bộ, import router hoặc truy cập database của nhau. Cách giao tiếp qua API giữ ranh giới trách nhiệm, cho phép triển khai plugin trên các backend node khác nhau và thay đổi topology mà không phải sửa logic nghiệp vụ của caller.

Để gọi một backend plugin khác đúng cách, caller cần hai thông tin: địa chỉ của plugin đích và credentials mà plugin đích chấp nhận. Backstage cung cấp `DiscoveryService` để tìm base URL và `AuthService` để tạo service-to-service token. Khi xử lý một HTTP request đến, `HttpAuthService` lấy credentials đã được xác thực để caller có thể gọi tiếp thay mặt người dùng hoặc service ban đầu.

Bài học thuộc chương **Plugin backend** của module **DEVOPS_BACKSTAGE**. Module xây dựng cổng thông tin lập trình viên với Software Catalog, metadata sở hữu, Software Templates và TechDocs; backend plugin kết nối các hệ thống DevOps để tổng hợp dữ liệu và cung cấp API cho frontend. Sau bài này, bạn có thể:

- Giải thích vì sao backend plugin giao tiếp qua network API thay vì gọi code trực tiếp.
- Phân biệt internal base URL và external base URL của plugin.
- Dùng `DiscoveryService` để tìm địa chỉ plugin đích.
- Dùng `HttpAuthService` để lấy credentials từ request hiện tại.
- Dùng `AuthService` để tạo token hướng tới đúng `targetPluginId`.
- Chọn giữa gọi thay mặt người dùng và gọi bằng service credentials của plugin.
- Gửi token qua HTTP Authorization header và xử lý response.
- Thiết kế endpoint nhận request từ plugin khác bằng `httpAuth.credentials`.
- Phân biệt authentication với authorization.
- Gọi Catalog API hoặc API của plugin nội bộ bằng REST/JSON.
- Phân biệt plugin-to-plugin auth với xác thực API của hệ thống bên thứ ba và external callers.
- Xử lý timeout, lỗi upstream, retry, pagination, logging và kiểm thử.

## 2. Mô hình giao tiếp giữa backend plugin

### 2.1. Plugin là dịch vụ độc lập

Mỗi backend plugin có plugin ID, API và phần dữ liệu/logic riêng. Backstage xem plugin như một ranh giới dịch vụ; các plugin chỉ giao tiếp với nhau qua network calls. Một dự án mặc định có thể chạy nhiều plugin trong cùng một backend, nhưng vẫn giữ mô hình giao tiếp giống như khi tách chúng thành nhiều backend.

Điều này tạo ra một số lợi ích:

- **Cô lập**: plugin không phụ thuộc vào implementation nội bộ hoặc database schema của plugin khác.
- **Triển khai linh hoạt**: có thể đặt plugin ở backend node hoặc service khác nhau.
- **Hợp đồng rõ ràng**: API request/response có thể được versioning, kiểm thử và tài liệu hóa.
- **Quyền truy cập có kiểm soát**: plugin nhận biết caller và quyết định cho phép thao tác nào.
- **Khả năng thay thế**: implementation có thể thay đổi miễn API contract được giữ tương thích.

Không import router, service implementation hoặc repository nội bộ của plugin khác để gọi trực tiếp. Nếu cần chia sẻ kiểu dữ liệu hoặc client API, hãy dùng một node library package được thiết kế như client cho API của plugin đích.

### 2.2. Các thành phần của một lời gọi

| Thành phần | Vai trò |
| --- | --- |
| Caller plugin | Plugin khởi tạo request |
| Target plugin | Plugin nhận request, ví dụ `catalog` |
| API contract | HTTP method, path, query, body và response schema |
| Discovery service | Tìm internal base URL của target plugin |
| HTTP auth service | Lấy credentials đã xác thực từ request đến |
| Auth service | Cấp plugin request token có audience là target plugin |
| HTTP client | Gửi request, thường dùng `fetch` |
| Permission policy | Quyết định caller được thực hiện thao tác nào |

Luồng cơ bản:

```mermaid
sequenceDiagram
    participant U as User / Scheduler
    participant A as Caller plugin
    participant D as DiscoveryService
    participant H as AuthService
    participant B as Target plugin
    U->>A: Request hoặc job
    A->>H: Lấy credentials / tạo token
    H-->>A: Token cho target plugin
    A->>D: getBaseUrl(targetPluginId)
    D-->>A: Internal base URL
    A->>B: HTTP request + Bearer token
    B->>B: Verify token và authorize action
    B-->>A: JSON response / HTTP error
    A-->>U: Kết quả đã xử lý
```

Trong một request chain có người dùng, caller nên giữ danh tính ban đầu bằng cách tạo token on-behalf-of. Với background job do plugin tự khởi tạo, caller dùng service credentials của chính nó.

## 3. Tìm địa chỉ plugin đích bằng DiscoveryService

### 3.1. Không hard-code URL

Địa chỉ API của plugin có thể thay đổi giữa local development, staging, production, reverse proxy hoặc khi plugin được tách sang backend riêng. Không nên tự ghép URL theo mẫu `/api/<pluginId>` trong code nghiệp vụ.

`DiscoveryService` cung cấp hai phương thức:

- `getBaseUrl(pluginId)`: trả về internal HTTP base URL dùng cho giao tiếp giữa backend plugin.
- `getExternalBaseUrl(pluginId)`: trả về external HTTP base URL có thể truy cập từ frontend hoặc hệ thống bên ngoài, ví dụ URL callback/webhook.

Khi backend plugin gọi backend plugin khác, dùng `getBaseUrl`. Địa chỉ này có thể là một URL nội bộ như `http://10.1.2.3/api/catalog`, tùy topology.

### 3.2. Khai báo dependency

Trong New Backend System, plugin khai báo `coreServices.discovery` ở `registerInit`:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export default createBackendPlugin({
  pluginId: 'service-health',
  register(env) {
    env.registerInit({
      deps: {
        discovery: coreServices.discovery,
      },
      async init({ discovery }) {
        const catalogUrl = await discovery.getBaseUrl('catalog');
        // Sử dụng catalogUrl khi chuẩn bị request tới Catalog.
      },
    });
  },
});
```

Đây chỉ là ví dụ khai báo service dependency. Khi gọi API thực tế, hãy lấy URL ngay trước mỗi request.

### 3.3. Lấy URL ngay trước khi gọi

`getBaseUrl` cần được gọi ngay trước mỗi request, thay vì lưu kết quả khi khởi tạo API client. Discovery có thể trả về địa chỉ khác theo từng lần gọi để hỗ trợ các cách routing linh hoạt.

```ts
const catalogBaseUrl = await discovery.getBaseUrl('catalog');

const response = await fetch(
  `${catalogBaseUrl}/entities/by-name/component/default/payments-api`,
);
```

Không cache `catalogBaseUrl` lâu dài trong singleton nếu việc routing có thể thay đổi. Có thể cache dữ liệu nghiệp vụ hoặc kết quả query theo chiến lược riêng, nhưng cần tuân theo chính sách cache và invalidation của ứng dụng.

### 3.4. Khi nào dùng external base URL?

`getExternalBaseUrl` dành cho URL cần được truy cập từ bên ngoài backend, ví dụ tạo webhook callback URL hoặc link mà hệ thống CI/CD bên ngoài phải gọi. Nó không phải lựa chọn mặc định cho lời gọi giữa hai backend plugin trong cùng hệ thống.

## 4. Xác thực plugin-to-plugin bằng AuthService

### 4.1. Plugin request token

`AuthService` tạo token dành cho lời gọi tới một backend plugin cụ thể bằng `getPluginRequestToken`. Token được tạo cho `targetPluginId`, giúp hệ thống xác định plugin nhận request.

Các credentials được dùng trong lời gọi có thể đại diện cho:

- User ban đầu đã gửi request tới caller plugin.
- Service principal của một plugin.
- Một service identity khác đã được Backstage xác thực.

Backend System mặc định hỗ trợ plugin-to-plugin auth an toàn. Các plugin sử dụng `auth` và `httpAuth` sẽ tạo token tự ký; plugin nhận xác minh token dựa trên public key set của caller. Với cấu hình mặc định, không cần tự tạo một shared API key riêng cho từng plugin.

### 4.2. Gọi thay mặt người dùng

Khi caller xử lý một HTTP request của người dùng và cần gọi plugin khác, lấy credentials từ request bằng `httpAuth.credentials(req)`, sau đó tạo token on-behalf-of:

```ts
const callerCredentials = await httpAuth.credentials(req);

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: callerCredentials,
  targetPluginId: 'catalog',
});
```

Cách này giữ lại principal của request ban đầu trong request chain. Plugin đích có thể phân biệt user hoặc service caller và thực hiện kiểm tra quyền tương ứng.

Ưu tiên mô hình này khi có incoming request chứa credentials. Không tự tạo service token của caller nếu thao tác thực tế cần phản ánh danh tính người dùng.

### 4.3. Gọi bằng service credentials của plugin

Một background task hoặc scheduled job không có incoming user request có thể gọi bằng service identity của chính plugin:

```ts
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: await auth.getOwnServiceCredentials(),
  targetPluginId: 'catalog',
});
```

Target plugin sẽ nhận biết caller là service principal. Quyền của service phải được thiết kế theo mục tiêu của tác vụ và policy ở plugin nhận.

Không dùng service credentials để né quyền người dùng. Nếu thao tác được thực hiện theo yêu cầu của một người dùng, hãy chuyển tiếp credentials của request ban đầu.

### 4.4. Không lưu hoặc tái sử dụng token

Token do `getPluginRequestToken` cấp có thời hạn. Hãy tạo token ngay trước khi thực hiện request và gửi token đó trong request tương ứng. Không lưu token trong database, cache dài hạn, cấu hình hoặc singleton.

Nếu cần gọi nhiều endpoint trong một chuỗi xử lý ngắn, chỉ tái sử dụng token trong phạm vi request flow phù hợp với lifetime của token; với cách triển khai thông thường, tạo token mới ngay trước lời gọi sẽ đơn giản và an toàn hơn.

### 4.5. Truyền token trong Authorization header

Gửi token nguyên vẹn dưới dạng Bearer token:

```ts
const response = await fetch(targetUrl, {
  headers: {
    Authorization: `Bearer ${token}`,
    Accept: 'application/json',
  },
});
```

Không đổi token, tự decode rồi ký lại, đưa token vào query string hoặc ghi token vào log. HTTPS/TLS cần được bật trên các đường truyền qua network không tin cậy.

### 4.6. Ví dụ cũ dùng TokenManager

Một số plugin hoặc bài hướng dẫn legacy có thể dùng `TokenManager` và `tokenManager.getToken()`. Trong Core Backend Services hiện hành, Token Manager đã được đánh dấu deprecated; luồng mới nên dùng `AuthService` để tạo token và `HttpAuthService` để lấy credentials từ request. Khi nâng cấp plugin cũ, hãy chuyển cả dependency injection và cách chọn principal sang hai service mới, thay vì chỉ đổi tên biến.

## 5. Tích hợp DiscoveryService, AuthService và HTTP client

### 5.1. Ví dụ đầy đủ: Service Health gọi Catalog

Giả sử plugin `service-health` cần đọc entity Component từ Catalog để lấy owner, lifecycle và annotation. API Catalog cung cấp endpoint:

`GET /entities/by-name/{kind}/{namespace}/{name}`

Plugin cần khai báo dependency `auth`, `discovery`, `httpAuth` và `httpRouter`. Đoạn dưới minh họa một route đọc entity thay mặt caller ban đầu:

```ts
import { Router } from 'express';
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export default createBackendPlugin({
  pluginId: 'service-health',
  register(env) {
    env.registerInit({
      deps: {
        auth: coreServices.auth,
        discovery: coreServices.discovery,
        httpAuth: coreServices.httpAuth,
        httpRouter: coreServices.httpRouter,
      },
      async init({ auth, discovery, httpAuth, httpRouter }) {
        const router = Router();

        router.get('/catalog/:namespace/:name', async (req, res, next) => {
          try {
            const credentials = await httpAuth.credentials(req);

            const { token } = await auth.getPluginRequestToken({
              onBehalfOf: credentials,
              targetPluginId: 'catalog',
            });

            const baseUrl = await discovery.getBaseUrl('catalog');
            const namespace = encodeURIComponent(req.params.namespace);
            const name = encodeURIComponent(req.params.name);

            const response = await fetch(
              `${baseUrl}/entities/by-name/component/${namespace}/${name}`,
              {
                headers: {
                  Authorization: `Bearer ${token}`,
                  Accept: 'application/json',
                },
              },
            );

            if (!response.ok) {
              res.status(response.status).json({
                error: 'Catalog request failed',
              });
              return;
            }

            const entity = await response.json();
            res.json(entity);
          } catch (error) {
            next(error);
          }
        });

        httpRouter.use(router);
      },
    });
  },
});
```

Trong ví dụ:

1. `httpAuth.credentials(req)` lấy credentials đã xác thực của request đến `service-health`.
2. `auth.getPluginRequestToken` tạo token có `targetPluginId: 'catalog'`.
3. `discovery.getBaseUrl('catalog')` tìm internal URL của Catalog.
4. Caller gọi Catalog REST API và gửi Bearer token.
5. Response được trả về cho client của `service-health`.

Ví dụ tập trung vào luồng giao tiếp. Plugin thực tế cần bổ sung validation input, schema response, logging, timeout, error mapping và permission check phù hợp với nghiệp vụ.

### 5.2. Giới hạn dữ liệu cần lấy

Không tải toàn bộ entity hoặc trường dữ liệu không cần thiết. Catalog API hỗ trợ query, filter, fields và pagination. Ví dụ nếu cần danh sách service production:

Đoạn ví dụ dùng service credentials vì phù hợp với scheduled indexing do plugin chủ động chạy. Nếu lời gọi nằm trong request handler của người dùng, thay phần tạo token bằng `httpAuth.credentials(req)` và truyền credentials đó vào `onBehalfOf`.

```ts
const query = new URLSearchParams({
  filter: 'kind=component,spec.type=service',
  fields: 'kind,metadata.name,metadata.namespace,spec.owner,spec.lifecycle',
  limit: '50',
});

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: await auth.getOwnServiceCredentials(),
  targetPluginId: 'catalog',
});

const baseUrl = await discovery.getBaseUrl('catalog');

const response = await fetch(
  `${baseUrl}/entities/by-query?${query.toString()}`,
  {
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: 'application/json',
    },
  },
);
```

Với dữ liệu lớn, tiếp tục đọc theo cursor trong `pageInfo.nextCursor`. Không tăng limit không giới hạn hoặc tải mọi entity vào memory chỉ để lọc ở caller.

### 5.3. Tách API client khỏi route handler

Khi nhiều route hoặc service cần gọi cùng một target plugin, đóng gói lời gọi thành client riêng. Client có thể nhận các service cần thiết qua dependency injection và cung cấp method nghiệp vụ như `getEntity`, `listComponents` hoặc `getDeployment`.

Client vẫn cần gọi `discovery.getBaseUrl` ngay trước mỗi request và tạo token phù hợp với credentials của từng request. Không gắn user credentials vào singleton dùng chung giữa nhiều request.

Một client tốt nên:

- Che giấu HTTP path và query construction khỏi route handler.
- Định nghĩa TypeScript type cho request/response.
- Kiểm tra status code và parse response có kiểm soát.
- Hỗ trợ timeout và cancellation.
- Không log token hoặc payload nhạy cảm.
- Có unit test với mock `DiscoveryService`, `AuthService` và HTTP response.

## 6. Nhận và xử lý request ở plugin đích

### 6.1. Backend framework xác thực request

Trong New Backend System, HTTP router áp dụng default auth policy để request tới backend plugin phải có credentials hợp lệ. Backend framework xác minh token trước khi handler chạy. Plugin không cần tự parse header Bearer hoặc tự decode JWT.

Khi handler cần biết caller là ai, dùng `httpAuth.credentials(req)`:

```ts
router.get('/details', async (req, res) => {
  const credentials = await httpAuth.credentials(req);

  if (auth.isPrincipal(credentials, 'user')) {
    // credentials đã được thu hẹp thành user principal.
    res.json({
      callerType: 'user',
      userRef: credentials.principal.userEntityRef,
    });
    return;
  }

  res.json({
    callerType: 'service',
  });
});
```

Mặc định `httpAuth.credentials(req)` chấp nhận user và service credentials, không chấp nhận limited-access credentials. Nếu endpoint chỉ phục vụ một loại principal, có thể khai báo `allow` để giới hạn và thu hẹp kiểu TypeScript. Chỉ bật limited access cho những luồng cookie đặc biệt thực sự cần thiết.

### 6.2. Authentication khác authorization

Authentication trả lời câu hỏi “ai đang gọi?”. Authorization trả lời “caller này được phép làm gì với tài nguyên nào?”.

Một token hợp lệ không tự động cấp quyền đọc mọi entity, chạy mọi thao tác Scaffolder hoặc thay đổi cấu hình production. Plugin nhận cần kiểm tra:

- Principal là user hay service.
- User có quyền nghiệp vụ tương ứng không.
- Service caller có nằm trong trust boundary của endpoint không.
- Permission policy có cho phép hành động không.
- Entity/resource được yêu cầu có thuộc phạm vi của caller không.
- External system có quyền riêng cần được kiểm tra không.

Đặc biệt, service credentials không đồng nghĩa với administrator. Cấp quyền cho service principal theo đúng use case và giới hạn thao tác.

### 6.3. Giữ nguyên quyền của người dùng

Nếu `service-health` nhận request từ user rồi gọi `catalog` on-behalf-of user, Catalog có thể áp dụng policy với principal gốc. Không thay credentials của user bằng service identity của caller trừ khi đây thực sự là một tác vụ service-initiated.

Nếu caller không có incoming user request, service principal là danh tính phù hợp. Khi target plugin cần biết thông tin ownership của user, có thể dùng `UserInfoService` sau khi credentials đã xác định là user principal.

## 7. Phân biệt lời gọi nội bộ, external caller và hệ thống bên thứ ba

### 7.1. Plugin-to-plugin

Đây là luồng giữa hai backend plugin của Backstage:

- Dùng `DiscoveryService.getBaseUrl(targetPluginId)`.
- Dùng `AuthService.getPluginRequestToken`.
- Truyền token trong `Authorization: Bearer`.
- Target plugin xác minh token qua Backend System.
- Không cần phát một static API key riêng cho từng plugin trong cấu hình thông thường.

### 7.2. External caller gọi vào Backstage

CI/CD webhook, script quản trị hoặc hệ thống bên ngoài không thể dùng internal plugin-to-plugin token flow. Với external caller, Backstage có cơ chế `backend.auth.externalAccess`, ví dụ static token hoặc JWKS token.

Ví dụ static token chỉ cho phép CI/CD gọi plugin `events`:

```yaml
backend:
  auth:
    externalAccess:
      - type: static
        options:
          token: ${CICD_TOKEN}
          subject: cicd-system-completion-events
        accessRestrictions:
          - plugin: events
```

Token phải đủ ngẫu nhiên, được lưu trong secret manager và gửi qua HTTPS. `subject` định danh external caller. Nên khai báo `accessRestrictions`; nếu không giới hạn, một external access entry có thể được phép gọi mọi plugin và chức năng mà policy cho phép. Có thể giới hạn thêm theo permission name hoặc permission attributes khi permission framework được bật.

JWKS phù hợp khi external caller phát hành JWT và Backstage cần xác minh token bằng public key set. Cần cấu hình đúng issuer, algorithm và audience. Không dùng static token dài hạn cho người dùng cuối nếu hệ thống đã có cơ chế identity phù hợp.

### 7.3. Backend plugin gọi hệ thống bên thứ ba

Khi target là GitHub, GitLab, Jira, Kubernetes hoặc một API bên ngoài, `targetPluginId` không phải tên hệ thống đó. Plugin-to-plugin token chỉ dành cho backend plugin Backstage.

Đối với external service, dùng cơ chế xác thực mà API đích yêu cầu:

- OAuth access token hoặc provider-specific auth API.
- Personal access token hoặc application token được lưu ở backend.
- Workload identity hoặc cloud IAM.
- Integration configuration của Backstage.
- Connections framework khi plugin hỗ trợ connection type tương ứng.

Connections framework cho phép khai báo endpoint/credential ở cấu hình root và giới hạn connection theo plugin ID. Ví dụ một GitHub connection có thể dùng token read-only và chỉ hiển thị cho Catalog plugin. Cơ chế này giúp cô lập credential giữa các plugin, nhưng không thay thế permission framework hoặc quyền do GitHub kiểm soát.

### 7.4. Bảng chọn cơ chế xác thực

| Caller | Target | Cơ chế phù hợp |
| --- | --- | --- |
| Backend plugin | Backend plugin Backstage | DiscoveryService + AuthService plugin request token |
| Backend plugin xử lý request user | Backend plugin Backstage | httpAuth.credentials(req) + AuthService on-behalf-of |
| Scheduler/background job | Backend plugin Backstage | AuthService với getOwnServiceCredentials |
| CI/CD hoặc webhook | Backend plugin Backstage | externalAccess static/JWKS và accessRestrictions |
| Backend plugin | GitHub/GitLab/Jira/Kubernetes | OAuth, integration credential, cloud identity hoặc Connections |
| Browser frontend | Backend plugin Backstage | Fetch API/Backstage user token theo frontend auth flow |

## 8. Thiết kế API contract giữa các plugin

### 8.1. Dùng giao thức và định dạng rõ ràng

HTTP/REST với JSON là lựa chọn phổ biến cho API backend plugin. Một contract nên xác định:

- HTTP method và resource path.
- Request path parameters, query parameters và body.
- Response schema, status code và error format.
- Authentication principal được chấp nhận.
- Permission cần thiết.
- Pagination, sorting và filtering.
- Versioning và chính sách tương thích.

Ví dụ API đọc trạng thái deployment:

```text
GET /api/deployments/entities/component/default/payments-api

200 OK
Content-Type: application/json

{
  "entityRef": "component:default/payments-api",
  "status": "healthy",
  "environment": "production",
  "lastUpdated": "2026-11-30T10:30:00Z"
}
```

Không để caller truy cập database hoặc internal model của target plugin. API response nên chỉ công bố dữ liệu mà caller cần.

### 8.2. Versioning và tương thích

Khi thay đổi API, giữ tương thích với caller hiện có nếu có thể:

- Thêm field optional thay vì đổi tên field đang dùng.
- Không thay đổi ý nghĩa enum hoặc status mà caller đã xử lý.
- Version endpoint hoặc schema khi có breaking change.
- Công bố OpenAPI spec nếu nhiều team cần tích hợp.
- Viết contract test giữa client và server.
- Theo dõi caller đang dùng phiên bản API cũ trước khi loại bỏ.

Nếu hai plugin cùng thuộc một repository, điều đó không loại bỏ nhu cầu giữ API contract ổn định. Chúng có thể được triển khai ở thời điểm khác nhau hoặc nằm trên các backend node khác nhau.

### 8.3. Tránh gọi vòng và chuỗi phụ thuộc dài

Thiết kế call graph có hướng rõ ràng. Ví dụ `service-health` gọi `catalog`, `catalog` không gọi ngược `service-health` trong cùng luồng. Nếu A gọi B và B gọi lại A, hệ thống có thể tạo vòng lặp, deadlock logic hoặc request chain khó debug.

Hạn chế chuỗi gọi đồng bộ quá dài. Nếu cần phối hợp nhiều hệ thống hoặc xử lý mất nhiều thời gian, cân nhắc job bất đồng bộ, event hoặc workflow có trạng thái thay vì giữ HTTP request mở.

## 9. Timeout, lỗi và retry

### 9.1. Timeout mỗi request

Không để lời gọi plugin khác chờ vô hạn. Đặt timeout phù hợp với SLA của API đích:

```ts
const response = await fetch(targetUrl, {
  headers: {
    Authorization: `Bearer ${token}`,
    Accept: 'application/json',
  },
  signal: AbortSignal.timeout(5000),
});
```

Timeout cần được chọn theo latency thực tế và budget của request tổng thể. Nếu caller có nhiều upstream dependency, tổng thời gian chờ phải nằm trong giới hạn mà frontend hoặc gateway chấp nhận.

### 9.2. Phân loại lỗi upstream

| HTTP status / lỗi | Ý nghĩa thường gặp | Cách xử lý |
| --- | --- | --- |
| 400 | Request sai schema hoặc tham số | Kiểm tra input và contract |
| 401 | Token thiếu, hết hạn hoặc không hợp lệ | Tạo token mới và kiểm tra auth chain |
| 403 | Caller không đủ quyền | Kiểm tra principal và permission policy |
| 404 | Plugin/route/entity không tồn tại | Kiểm tra plugin ID, path và entity reference |
| 409 | Xung đột trạng thái nghiệp vụ | Đọc response và giải quyết conflict |
| 429 | Bị giới hạn tốc độ | Tôn trọng Retry-After và giới hạn retry |
| 5xx | Plugin đích hoặc dependency của nó lỗi | Retry có giới hạn nếu thao tác an toàn |
| Timeout/network | Không nhận được response đúng hạn | Kiểm tra discovery, DNS, network và health |

Không trả nguyên stack trace hoặc nội dung nhạy cảm của upstream cho frontend. Ghi log đủ correlation ID, target plugin, endpoint và status code; loại bỏ Bearer token và secret.

### 9.3. Retry có giới hạn

Chỉ retry khi lỗi có thể tạm thời và thao tác an toàn. GET thường dễ retry hơn POST/PUT/DELETE. Với write request, cần idempotency key hoặc contract bảo đảm không tạo tác dụng phụ lặp lại.

Một chính sách retry nên có:

- Số lần retry tối đa.
- Exponential backoff và jitter.
- Tôn trọng `Retry-After` khi có.
- Không retry vô hạn hoặc đồng thời dồn tải vào target plugin.
- Không retry lỗi 400/401/403 một cách mù quáng.
- Ghi metric về số lần retry và tỷ lệ upstream failure.

### 9.4. Circuit breaker và bulkhead

Với API quan trọng hoặc traffic lớn, có thể dùng circuit breaker để tạm ngừng gọi target plugin khi tỷ lệ lỗi vượt ngưỡng. Bulkhead giới hạn số request đồng thời tới một dependency để lỗi ở một plugin không làm cạn tài nguyên của toàn backend.

Đây là các cơ chế thiết kế ứng dụng; hãy chọn thư viện và cấu hình theo runtime của dự án. Không tự viết circuit breaker sơ sài chỉ để che lỗi API.

## 10. Logging, metrics và bảo mật

### 10.1. Logging

Log một lời gọi nên có:

- Caller plugin ID và target plugin ID.
- HTTP method và route template.
- Thời gian xử lý.
- Status code và phân loại lỗi.
- Correlation/request ID nếu có.
- Số lần retry.

Không log:

- Bearer token hoặc refresh token.
- API key, password, private key.
- Header `Authorization`.
- Payload chứa secret hoặc dữ liệu cá nhân không cần thiết.
- Full response body của hệ thống ngoài nếu có thông tin nhạy cảm.

### 10.2. Metrics và tracing

Theo dõi số request, latency, error rate, timeout và retry theo target plugin. Nếu tracing được bật, truyền trace context qua HTTP client theo cơ chế tracing của Backstage để có thể theo dõi request từ frontend qua caller tới target plugin.

Một dashboard hữu ích có thể hiển thị p50/p95/p99 latency, tỷ lệ 4xx/5xx, số timeout, số request đang chờ và độ sẵn sàng của dependency.

### 10.3. Bảo vệ credentials

- Tạo token đúng lúc và đúng target plugin.
- Không lưu token vào cấu hình hoặc database.
- Không chuyển user token thành service token nếu cần giữ user context.
- Không chia sẻ credential giữa các plugin nếu không có lý do.
- Dùng service principal có quyền tối thiểu.
- Dùng HTTPS/TLS cho network calls.
- Quản lý key và secret qua secret manager.
- Luân chuyển key theo quy trình có overlap khi cần.
- Giới hạn external access theo plugin và permission.
- Không tắt default auth policy trong production.

`backend.auth.dangerouslyDisableDefaultAuthPolicy: true` sẽ làm mất cơ chế chặn request chưa xác thực ở backend. Đây không phải cách sửa lỗi 401/403 và không nên bật để đơn giản hóa giao tiếp plugin.

## 11. Cấu hình key và các trường hợp triển khai đặc biệt

### 11.1. Cơ chế mặc định

Plugin-to-plugin auth mặc định dùng cơ chế ký và xác minh token được Backstage quản lý. Trong cấu hình thông thường, không cần tạo static key cho từng plugin.

### 11.2. Static key cho trường hợp đặc biệt

Một số topology đặc biệt, chẳng hạn worker chạy trên database replica chỉ đọc, có thể cần dùng static key store thay cho public-key scheme mặc định. Khi đó cần cấu hình cùng bộ key trên các node liên quan và có quy trình rotation.

Đây là lựa chọn triển khai chuyên biệt. Không dùng static key chỉ vì muốn đơn giản hóa lời gọi API trong một Backstage deployment thông thường.

### 11.3. Key rotation

Nếu dùng static key:

- Key đầu tiên trong cấu hình được dùng để ký token.
- Các key tiếp theo vẫn được chấp nhận để xác minh trong giai đoạn chuyển tiếp.
- Đưa key mới lên đầu danh sách và giữ key cũ trong thời gian overlap.
- Sau khi tất cả node dùng key mới và token cũ hết hạn, loại bỏ key cũ.
- Giới hạn quyền đọc private key và không đưa key vào source control.

## 12. Kiểm thử lời gọi plugin-to-plugin

### 12.1. Unit test caller

Mock `DiscoveryService`, `AuthService` và HTTP client để xác minh:

- Caller yêu cầu đúng target plugin ID.
- Request credentials được dùng khi on-behalf-of.
- Background job dùng own service credentials.
- Discovery URL được lấy ngay trước request.
- Token được gửi đúng Bearer header.
- Error status và timeout được chuyển thành lỗi nghiệp vụ phù hợp.
- Token và secret không xuất hiện trong log.

### 12.2. Integration test hai plugin

Chạy caller và target trong test backend hoặc môi trường integration. Kiểm tra:

1. Target plugin đăng ký route và auth policy.
2. Caller tìm được internal URL.
3. Token được cấp đúng target plugin.
4. Target xác minh token thành công.
5. User/service principal được giữ đúng.
6. Permission được đánh giá đúng.
7. Response schema khớp contract.
8. Trường hợp token sai, thiếu quyền hoặc target unavailable trả lỗi phù hợp.

### 12.3. Test tình huống lỗi

Tối thiểu cần kiểm thử:

- Target plugin trả 401, 403, 404 và 500.
- Target plugin không phản hồi trong timeout.
- Discovery service không tìm thấy target.
- Target plugin bị tách sang backend khác.
- Token hết hạn hoặc sai audience.
- Caller user không có quyền đọc entity.
- Background service principal bị từ chối thao tác không được cấp.
- External caller chỉ được phép gọi plugin nằm trong access restriction.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `getBaseUrl` không tìm thấy plugin | Plugin ID sai hoặc plugin chưa được đăng ký | Kiểm tra plugin ID thực tế và backend topology |
| URL đúng nhưng trả 404 | Path hoặc API prefix sai | Đọc API contract của target plugin |
| Target trả 401 | Thiếu Bearer token, token hết hạn hoặc sai audience | Tạo token mới với đúng `targetPluginId` |
| Target trả 403 | Principal hợp lệ nhưng không có quyền | Kiểm tra permission policy và service/user principal |
| Lỗi xác minh plugin token | Public key discovery hoặc key store không đồng nhất | Kiểm tra cấu hình auth và kết nối giữa các node |
| Chạy local được nhưng production lỗi | Discovery topology, proxy, TLS hoặc network khác nhau | Dùng discovery service, kiểm tra endpoint nội bộ và chứng chỉ |
| Request chậm hoặc treo | Thiếu timeout hoặc dependency chậm | Đặt timeout và theo dõi upstream latency |
| Retry làm tăng tải | Retry không giới hạn hoặc không có backoff | Giới hạn retry, exponential backoff và jitter |
| User bị đổi thành service | Caller dùng `getOwnServiceCredentials` trong user request flow | Dùng `httpAuth.credentials(req)` và on-behalf-of |
| API gọi được nhưng dữ liệu bị từ chối | Authentication thành công nhưng authorization thất bại | Kiểm tra permission và quyền tài nguyên |
| CI/CD gọi plugin nhận 401 | Dùng internal plugin token flow cho external caller | Cấu hình externalAccess static/JWKS |
| API GitHub nhận plugin token và từ chối | Nhầm Backstage plugin token với token của GitHub | Dùng OAuth/integration credential/Connections |
| Token cũ gây lỗi ngẫu nhiên | Token bị lưu và tái sử dụng sau khi hết hạn | Tạo token mới ngay trước request |
| Plugin phụ thuộc nhau theo vòng | A gọi B và B gọi lại A | Thiết kế call graph một chiều hoặc dùng workflow/event |

## 14. Bài thực hành: Service Health đọc entity từ Catalog

### Bối cảnh

Nhóm Platform Engineering xây dựng plugin `service-health` để tổng hợp trạng thái service. Plugin cần đọc entity metadata từ Software Catalog trước khi truy vấn dữ liệu deployment. Catalog có thể nằm trong cùng backend hoặc một backend service riêng trong production.

### Các bước thực hiện

1. Xác định plugin ID của caller là `service-health` và target là `catalog`.
2. Xác định Catalog API cần dùng, ví dụ `GET /entities/by-name/{kind}/{namespace}/{name}`.
3. Khai báo dependency `coreServices.discovery`, `coreServices.auth`, `coreServices.httpAuth` và `coreServices.httpRouter`.
4. Tạo route nhận entity namespace và name.
5. Lấy incoming credentials bằng `httpAuth.credentials(req)`.
6. Tạo plugin request token với `onBehalfOf` là credentials vừa lấy và `targetPluginId: 'catalog'`.
7. Lấy URL bằng `discovery.getBaseUrl('catalog')` ngay trước request.
8. Gửi GET request với Bearer token và xử lý JSON response.
9. Kiểm tra Catalog có trả đúng entity và field cần dùng.
10. Thử với user không có quyền để xác minh authorization được giữ trong request chain.
11. Tạo một scheduled task đọc danh sách entity; ở luồng này dùng `auth.getOwnServiceCredentials()`.
12. Đặt timeout, xử lý 401/403/404/5xx và ghi log không chứa token.
13. Mock DiscoveryService/AuthService trong unit test.
14. Chạy integration test khi Catalog nằm ở backend riêng.
15. Ghi lại API contract, principal được phép, timeout và cách xử lý lỗi.

### Tiêu chí hoàn thành

- Caller không import trực tiếp code hoặc truy cập database của Catalog.
- Internal URL được lấy qua DiscoveryService.
- Token được tạo đúng target plugin.
- Request theo user giữ user credentials; background task dùng service credentials.
- Token không được lưu hoặc ghi log.
- Target plugin xác thực caller và kiểm tra authorization.
- API response có schema và lỗi được xử lý rõ ràng.
- Có timeout và retry policy hợp lý.
- Unit test và integration test bao phủ luồng thành công cùng các lỗi quan trọng.
- Có tài liệu về quyền truy cập và API contract.

### Câu hỏi tự kiểm tra

1. Vì sao hai backend plugin trong cùng process vẫn nên giao tiếp qua network API?
2. DiscoveryService khác với việc tự ghép /api/pluginId như thế nào?
3. Khi nào dùng getBaseUrl và khi nào dùng getExternalBaseUrl?
4. targetPluginId trong getPluginRequestToken có ý nghĩa gì?
5. Vì sao request user cần dùng httpAuth.credentials(req)?
6. Khi nào dùng auth.getOwnServiceCredentials()?
7. Vì sao không nên lưu plugin request token?
8. Target plugin nhận credentials bằng service nào?
9. Authentication khác authorization ra sao?
10. Vì sao plugin-to-plugin token không thể dùng thay GitHub token?
11. External CI/CD gọi Backstage cần cơ chế nào?
12. Vì sao cần timeout, bounded retry và idempotency cho upstream request?

## 15. Nguyên tắc gọi plugin khác an toàn và có thể vận hành

- Gọi backend plugin qua network API; không import trực tiếp implementation của plugin đích.
- Dùng DiscoveryService để tìm internal base URL.
- Lấy URL ngay trước mỗi request.
- Dùng AuthService để tạo token hướng tới đúng targetPluginId.
- Trong request user, chuyển tiếp credentials bằng httpAuth.credentials(req).
- Trong background job, dùng auth.getOwnServiceCredentials().
- Không lưu hoặc ghi log token.
- Gửi token trong Authorization Bearer header.
- Target plugin dùng httpAuth.credentials khi cần truy cập principal.
- Kiểm tra authorization riêng cho từng thao tác và tài nguyên.
- Phân biệt plugin-to-plugin auth, external caller auth và credential của third-party API.
- Đặt timeout, retry có giới hạn, pagination và error mapping.
- Theo dõi latency, error rate và request chain.
- Duy trì API contract, versioning và integration tests.
- Không tắt default auth policy để xử lý lỗi xác thực.

## Tài liệu tham khảo

- [Backstage — Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/): ranh giới plugin và quy tắc giao tiếp qua network.
- [Backstage — Discovery Service](https://backstage.io/docs/backend-system/core-services/discovery/): tìm internal và external base URL theo plugin ID.
- [Backstage — Auth Service](https://backstage.io/docs/backend-system/core-services/auth/): tạo request token và xử lý credentials.
- [Backstage — Http Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/): trích xuất credentials từ HTTP request.
- [Backstage — Service to Service Auth](https://backstage.io/docs/auth/service-to-service-auth/): plugin-to-plugin auth, static keys, external static/JWKS tokens và access restrictions.
- [Backstage — Core Backend Service APIs](https://backstage.io/docs/backend-system/core-services/): danh mục core services và service dependency.
- [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/): REST endpoints, entity query và pagination.
- [Backstage — Connections Concepts](https://backstage.io/docs/backend-system/core-services/connections/concepts/): cấu hình connection, auth method và plugin scoping cho external services.
- [Backstage — Auth Service Migration](https://backstage.io/docs/tutorials/auth-service-migration/): chuyển từ TokenManager sang AuthService.
