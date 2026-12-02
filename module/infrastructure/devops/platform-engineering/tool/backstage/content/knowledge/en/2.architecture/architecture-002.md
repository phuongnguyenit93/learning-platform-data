# Luồng yêu cầu từ giao diện tới plugin backend và hệ thống ngoài

> **Phạm vi:** Kiến trúc của **DEVOPS_BACKSTAGE**, cổng thông tin lập trình viên xây dựng bằng Backstage. Bài học theo dõi một yêu cầu từ giao diện React, qua API của Backstage và plugin backend, đến hệ thống DevOps bên ngoài rồi trở về giao diện. Các ví dụ gắn với Software Catalog, metadata sở hữu, Software Templates, TechDocs, plugin tùy biến, danh tính và triển khai portal an toàn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **route trên giao diện**, **endpoint của plugin backend** và **API của hệ thống ngoài**.
2. Mô tả chính xác đường đi của một HTTP request, bao gồm khám phá địa chỉ dịch vụ, thông tin xác thực, phân quyền, xử lý nghiệp vụ, chuyển đổi dữ liệu và trả phản hồi.
3. Thiết kế một frontend plugin gọi đúng backend plugin bằng Discovery API và Fetch API, không hardcode địa chỉ máy chủ.
4. Giải thích khi nào dùng request trực tiếp, Backstage Proxy hoặc backend plugin tùy biến.
5. Xác định vị trí cần kiểm tra danh tính, quyền truy cập, bí mật tích hợp, lỗi mạng, timeout và khả năng quan sát.
6. Phân tích vì sao các tác vụ dài như tạo repository hoặc chạy pipeline cần một vòng đời bất đồng bộ.

## 2. Backstage tham gia vào luồng ở đâu?

Backstage là **developer portal**: tập hợp trải nghiệm phát hiện phần mềm, tài liệu, tạo thành phần và sử dụng các công cụ kỹ thuật. Nó không mặc nhiên thay thế Git, CI/CD, Kubernetes, công cụ giám sát hay hệ thống quản lý danh tính.

Trong triển khai phổ biến:

- **Trình duyệt:** chạy ứng dụng Backstage frontend và các plugin giao diện. Người dùng nhấn nút, mở trang entity, đọc tài liệu, xem pipeline.
- **Frontend plugin:** cung cấp trang, thành phần React, route giao diện và API client. Frontend chỉ nên giữ dữ liệu có thể công khai cho trình duyệt và dùng cơ chế xác thực phù hợp.
- **Backstage backend:** ứng dụng Node.js chứa các backend plugin và core services. Có thể chạy chung trong một tiến trình hoặc tách thành nhiều deployment.
- **Backend plugin:** cung cấp endpoint và nghiệp vụ cho một miền chức năng, ví dụ Catalog, Scaffolder, TechDocs, hoặc plugin tùy biến tên `delivery`.
- **Core services:** cung cấp HTTP router, discovery, auth/httpAuth, cấu hình, logging, database, cache, scheduler và các tiện ích được tiêm vào plugin.
- **Hệ thống ngoài:** GitHub/GitLab, Jenkins, Argo CD, Kubernetes API, Vault, hệ thống quan sát hoặc các API nội bộ.

Một màn hình Backstage có thể gọi nhiều backend plugin, và một backend plugin có thể gọi nhiều hệ thống ngoài. Vì vậy **không có một chuỗi request duy nhất cho mọi plugin**; mỗi hành động có topology và vòng đời riêng.

### 2.1 Sơ đồ logic

```mermaid
flowchart LR
  U["Lập trình viên"] --> B["Trình duyệt<br/>Backstage frontend"]
  B --> F["Frontend plugin<br/>React + API client"]
  F --> D["Discovery API<br/>xác định base URL"]
  D --> F
  F -->|"HTTPS + credentials"| G["Ingress / reverse proxy<br/>Backstage backend"]
  G --> H["HTTP router<br/>/api/:pluginId"]
  H --> P["Backend plugin<br/>xác thực, phân quyền,<br/>nghiệp vụ, chuyển đổi"]
  P --> C[("Database / Cache<br/>nếu cần")]
  P --> E["API ngoài<br/>CI/CD, Git, K8s..."]
  E --> P
  P -->|"JSON / mã lỗi"| F
  F --> B
```

**Điểm dễ nhầm:** URL giao diện như `/catalog/default/component/payment` thuộc router của ứng dụng frontend. URL `/api/catalog/entities` là một endpoint HTTP backend. Một đường dẫn giao diện **không tự động** ánh xạ thành endpoint backend cùng tên.

### 2.2 Ba loại route và chủ thể sở hữu

| Loại | Ví dụ | Ai xử lý? | Vai trò |
|---|---|---|---|
| Route giao diện | `/catalog/default/component/payment` | React router / frontend plugin | Hiển thị trang và trạng thái |
| Endpoint Backstage | `/api/delivery/jobs` | `httpRouter` của backend plugin `delivery` | Kiểm tra request và cung cấp API nội bộ |
| Endpoint bên ngoài | `https://ci.example.internal/api/jobs` | Máy chủ CI độc lập | Truy xuất thông tin job thực tế |

Trong production, một reverse proxy có thể phục vụ tài nguyên frontend và chuyển tiếp `/api/*` tới backend. `app.baseUrl` và `backend.baseUrl` có thể là các URL khác nhau tùy cách triển khai. Đừng suy ra URL backend bằng cách nối chuỗi với URL hiện tại của trình duyệt.

## 3. Luồng đồng bộ: xem tình trạng job CI từ giao diện

Giả sử cổng **DEVOPS_BACKSTAGE** có trang `Delivery` hiển thị các pipeline CI liên quan đến thành phần trong Software Catalog. Một người dùng mở trang và nhấn **Tải job**. Ở đây ta chọn một backend plugin `delivery` làm lớp tích hợp.

### 3.1 Sơ đồ trình tự từ yêu cầu tới phản hồi

```mermaid
sequenceDiagram
    autonumber
    actor User as Lập trình viên
    participant UI as Frontend plugin (React)
    participant Discovery as Discovery API
    participant Fetch as Fetch API
    participant Router as Backstage HTTP router
    participant Plugin as delivery backend plugin
    participant CI as CI API bên ngoài

    User->>UI: Mở trang /delivery
    UI->>Discovery: getBaseUrl("delivery")
    Discovery-->>UI: URL gốc của backend plugin
    UI->>Fetch: GET {baseUrl}/jobs
    Fetch->>Router: HTTP request + Backstage credentials
    Router->>Router: Kiểm tra auth policy mặc định
    Router->>Plugin: Chuyển tới route GET /jobs
    Plugin->>Plugin: Kiểm tra danh tính và quyền nghiệp vụ
    Plugin->>CI: GET /api/jobs + secret của backend
    CI-->>Plugin: Kết quả CI hoặc lỗi
    Plugin->>Plugin: Chuẩn hóa dữ liệu / lỗi
    Plugin-->>Fetch: HTTP status + JSON
    Fetch-->>UI: Response
    UI-->>User: Danh sách job, trạng thái hoặc thông báo lỗi
```

Các bước quan trọng:

1. **Tương tác:** component React nhận sự kiện tải dữ liệu và chuyển giao cho API client; frontend giữ trạng thái `loading`, `success` và `error`.
2. **Service discovery:** API client gọi `discoveryApi.getBaseUrl('delivery')` để tìm URL endpoint của backend plugin. Đây là bước xác định đường dẫn, chưa phải gọi dữ liệu CI.
3. **Gọi API Backstage:** `fetchApi.fetch(...)` thực hiện HTTP request tới backend. Khi được cấu hình đúng, Fetch API hỗ trợ luồng thông tin xác thực của Backstage; tránh tự tạo một request không kèm credential tới endpoint được bảo vệ.
4. **Định tuyến:** reverse proxy đưa request tới backend; core `httpRouter` gắn route plugin dưới tiền tố `/api/delivery`. Route `GET /jobs` vì vậy trở thành `GET /api/delivery/jobs`.
5. **Xác thực và phân quyền:** framework áp dụng auth policy; plugin đọc credentials khi cần biết người gọi và thực hiện các kiểm tra quyền theo nghiệp vụ. Đã xác thực không có nghĩa là được phép thực hiện mọi hành động.
6. **Tích hợp ngoài:** backend lấy secret từ cấu hình phía server, gọi CI API, xử lý timeout/lỗi và chuyển dữ liệu về một contract ổn định cho frontend.
7. **Trả dữ liệu và render:** backend trả mã HTTP + JSON, component cập nhật trạng thái tương ứng. Nếu request bị hủy do chuyển trang, frontend tránh cập nhật component đã không còn sử dụng.

> **Hai lớp credentials khác nhau:** token Backstage dùng để xác thực frontend với backend; token CI dùng để backend giao tiếp với CI. Không gửi token CI xuống browser và không mặc định chuyển nguyên token Backstage sang hệ thống ngoài.

### 3.2 URL và địa chỉ được xác định như thế nào?

Một triển khai minh họa:

```text
Frontend route:        https://portal.example.com/delivery
Backend plugin route:  https://portal.example.com/api/delivery/jobs
External CI route:     https://ci.example.internal/api/jobs
```

Đây chỉ là **ví dụ topology**. Trong môi trường khác, frontend và backend nằm trên hai host khác nhau, chẳng hạn `portal.example.com` và `backstage-api.example.com`. Discovery API giúp frontend không phụ thuộc vào sơ đồ triển khai cụ thể.

Nếu backend plugin được tạo với `pluginId: 'delivery'` và đăng ký `router.get('/jobs', ...)` vào `coreServices.httpRouter`, framework cung cấp endpoint `/api/delivery/jobs` theo mặc định. Plugin phải được thêm vào backend instance và khởi động thành công thì route mới tồn tại.

## 4. Frontend gọi backend plugin

Ví dụ tối thiểu dùng kiểu API quen thuộc với Backstage frontend truyền thống. Với frontend system mới, các utility API tương ứng cũng có thể được truy cập qua `@backstage/frontend-plugin-api`; cách đóng gói plugin/extension có thể khác, nhưng nguyên tắc discovery và fetch vẫn giữ nguyên.

```tsx
import {
  discoveryApiRef,
  fetchApiRef,
  useApi,
} from '@backstage/core-plugin-api';

type Job = {
  id: string;
  name: string;
  status: 'queued' | 'running' | 'succeeded' | 'failed';
};

type JobsResponse = { jobs: Job[] };

// Ví dụ bên trong một React component của frontend plugin
function useDeliveryApis() {
  const discoveryApi = useApi(discoveryApiRef);
  const fetchApi = useApi(fetchApiRef);

  async function loadJobs(signal?: AbortSignal): Promise<Job[]> {
    const baseUrl = await discoveryApi.getBaseUrl('delivery');
    const response = await fetchApi.fetch(`${baseUrl}/jobs`, { signal });

    if (!response.ok) {
      throw new Error(`Backstage API trả về HTTP ${response.status}`);
    }

    const body = (await response.json()) as JobsResponse;
    return body.jobs;
  }

  return { loadJobs };
}
```

Khi sử dụng trong trang thật:

- Gọi `loadJobs` trong sự kiện người dùng hoặc effect có kiểm soát, quản lý `loading/error/data`. Có thể dùng `AbortController` để hủy request khi unmount hay thay bộ lọc.
- Thực hiện kiểm tra schema phản hồi trong API client cho dữ liệu không đáng tin cậy; phép ép kiểu `as JobsResponse` ở trên chỉ để bài học ngắn gọn, **không phải kiểm tra runtime**.
- Hiển thị thông báo thân thiện cho 401/403/404/502, có thao tác thử lại phù hợp.
- Chỉ lấy dữ liệu cần để hiển thị. Tránh đưa secret và đặc điểm kết nối nội bộ của CI vào state hoặc log phía browser.

Một frontend plugin có thể dùng client chuyên biệt, ví dụ Catalog API hoặc Scaffolder API, thay vì tự gọi `fetch` từng endpoint. Cùng một nguyên tắc áp dụng: frontend truy cập qua API client thích hợp, còn backend chịu trách nhiệm cho phần công việc phía server.

## 5. Backend plugin: định tuyến, xử lý và gọi hệ thống ngoài

Backend system mới sử dụng `createBackendPlugin`, `registerInit` và dependency injection qua `coreServices`. Ví dụ sau minh họa cấu trúc, không phải toàn bộ tích hợp CI cấp production.

```ts
// plugins/delivery-backend/src/plugin.ts
import { coreServices, createBackendPlugin } from '@backstage/backend-plugin-api';
import Router from 'express-promise-router';

export const deliveryPlugin = createBackendPlugin({
  pluginId: 'delivery',

  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        httpAuth: coreServices.httpAuth,
        config: coreServices.rootConfig,
        logger: coreServices.logger,
      },

      async init({ httpRouter, httpAuth, config, logger }) {
        const router = Router();

        router.get('/jobs', async (req, res) => {
          // Chỉ người dùng đã xác thực được gọi route này.
          await httpAuth.credentials(req, { allow: ['user'] });

          // TODO: kiểm tra quyền xem job tương ứng với entity/team.
          const baseUrl = config.getString('delivery.ci.baseUrl');
          const apiToken = config.getString('delivery.ci.token');
          const url = new URL('/api/jobs', baseUrl);

          try {
            const upstream = await fetch(url, {
              headers: {
                Authorization: `Bearer ${apiToken}`,
                Accept: 'application/json',
              },
              signal: AbortSignal.timeout(8000),
            });

            if (!upstream.ok) {
              logger.warn(`CI API returned ${upstream.status}`);
              res.status(502).json({ error: 'CI_UPSTREAM_ERROR' });
              return;
            }

            // Giả định CI trả { jobs: [...] }.
            // Production: kiểm tra schema và chuẩn hóa status trước khi trả.
            const payload = await upstream.json();
            res.status(200).json(payload);
          } catch (error) {
            logger.error('Unable to fetch CI jobs', error as Error);
            res.status(502).json({ error: 'CI_UNAVAILABLE' });
          }
        });

        // Mount: GET /api/delivery/jobs
        httpRouter.use(router);
      },
    });
  },
});
```

Trong ứng dụng backend, tính năng phải được đăng ký, ví dụ:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
backend.add(import('@internal/plugin-delivery-backend'));
// ...các plugin và module khác
backend.start();
```

Cấu hình chỉ phía server có thể có dạng:

```yaml
delivery:
  ci:
    baseUrl: https://ci.example.internal
    token: ${CI_API_TOKEN}
```

`CI_API_TOKEN` cần được cấp qua cơ chế secret của môi trường chạy backend. Không hardcode token thật trong source control, không expose trường `delivery.ci.token` ra frontend, không ghi giá trị token vào log. Cấu hình và cơ chế truyền secret thực tế phụ thuộc môi trường triển khai.

**Các điểm cần bổ sung để đưa ví dụ vào production:**

- Kiểm tra quyền truy cập theo entity, nhóm sở hữu hoặc permission policy trước khi yêu cầu CI; chỉ kiểm tra `allow: ['user']` mới là kiểm tra loại principal, chưa đủ phân quyền nghiệp vụ.
- Xác thực dữ liệu CI và ánh xạ sang DTO cố định (`id`, `name`, `status`) để frontend không phụ thuộc vào schema upstream.
- Phân loại lỗi timeout, DNS, 401/403 từ CI, 429 và 5xx; ánh xạ response không rò rỉ thông tin hạ tầng hoặc credential.
- Dùng timeout, retry có giới hạn (chỉ khi thao tác an toàn), connection pool, cache hoặc giới hạn đồng thời tùy đặc tính API.
- Đảm bảo plugin hoạt động khi có nhiều replica; trạng thái dùng chung nên lưu ở DB/cache phù hợp, không chỉ nằm trong biến bộ nhớ của một process.

### 5.1 Auth policy mặc định và kiểm tra quyền

Trong backend system hiện đại, `httpRouter` mặc định yêu cầu request có credentials hợp lệ khi vào route plugin; có thể thay đổi policy cho một số route với `addAuthPolicy`. **Không thêm cấu hình cho phép unauthenticated chỉ vì muốn thử endpoint bằng curl.**

Khi cần biết người gọi, `httpAuth.credentials(req, { allow: ['user'] })` xác định đây là request của người dùng. Nếu cần danh tính Backstage như entity ref hoặc danh sách sở hữu, plugin có thể dùng `coreServices.userInfo` và `userInfo.getUserInfo(credentials)`. Để quyết định người dùng có quyền xem/job hoặc kích hoạt deployment hay không, cần chính sách ủy quyền cụ thể: kiểm tra trên backend, gắn tài nguyên với entity/team, và áp dụng permission framework khi phù hợp.

Ẩn một nút ở frontend chỉ là cải thiện trải nghiệm. Người dùng vẫn có thể tự gọi URL API, nên việc bảo vệ thao tác nhạy cảm luôn cần ở backend.

### 5.2 Độ ổn định của API contract

Một contract nội bộ nên giữ dạng nhất quán:

```http
GET /api/delivery/jobs
Authorization: Bearer <backstage-user-token>
Accept: application/json
```

Phản hồi thành công:

```json
{
  "jobs": [
    { "id": "deploy-104", "name": "deploy-payment", "status": "running" },
    { "id": "test-105", "name": "test-payment", "status": "succeeded" }
  ]
}
```

Phản hồi lỗi từ plugin:

```json
{
  "error": "CI_UNAVAILABLE"
}
```

Dấu `<backstage-user-token>` ở ví dụ request chỉ là placeholder, không phải token thật. Contract nên có type/schema, quy ước mã lỗi, cơ chế phân trang cho danh sách lớn và kế hoạch tiến hóa khi upstream thay đổi.

## 6. Chọn cách kết nối tới hệ thống ngoài

Backstage hỗ trợ nhiều chiến lược. Quyết định phụ thuộc yêu cầu bảo mật, CORS, nghiệp vụ và vận hành.

| Cách đi | Luồng chính | Phù hợp khi | Giới hạn cần quản lý |
|---|---|---|---|
| **Frontend gọi trực tiếp API ngoài** | Browser → API ngoài | API hỗ trợ HTTPS, CORS, người dùng có quyền truy cập trực tiếp, không cần secret server | CORS, mạng người dùng, cấp token và lộ thông tin ngoài |
| **Backstage Proxy plugin** | Browser → `/api/proxy/...` → API ngoài | Chuyển tiếp đơn giản, chuẩn hóa điểm truy cập, bổ sung header theo cấu hình | Cấu hình route chặt chẽ, giới hạn truy cập và nguy cơ proxy quá rộng |
| **Backend plugin riêng** | Browser → `/api/delivery/...` → nghiệp vụ → API ngoài | Phân quyền theo entity, tổng hợp nguồn, cache, chuyển đổi schema, workflow, truy vết | Cần viết, kiểm thử và vận hành backend logic |

Ví dụ cấu hình proxy (mang tính minh họa):

```yaml
proxy:
  endpoints:
    '/ci':
      target: https://ci.example.internal/api
      credentials: require
```

Frontend có thể lấy `discoveryApi.getBaseUrl('proxy')` rồi gọi `${baseUrl}/ci/jobs` thông qua Fetch API. Cần đối chiếu khả năng cấu hình proxy của phiên bản Backstage đang dùng; các header chứa secret hay đường dẫn cho phép truy cập phải được rà soát cẩn thận.

**Nguyên tắc chọn lựa:** nếu mục tiêu chỉ là chuyển tiếp GET tới API đủ an toàn, proxy thường giảm số mã cần duy trì; nếu cần phân quyền, quy tắc nghiệp vụ hoặc chuẩn hóa dữ liệu, backend plugin là ranh giới dễ quản lý hơn.

## 7. Không phải mọi nghiệp vụ đều là request–response tức thời

Ba tính năng cốt lõi của DEVOPS_BACKSTAGE minh họa các biến thể khác nhau:

### 7.1 Software Catalog: truy vấn và thu thập dữ liệu là hai luồng khác nhau

Khi người dùng mở trang entity, frontend gọi Catalog API để đọc entity đã được lưu/index trong Backstage. Dữ liệu catalog thường được hình thành từ `catalog-info.yaml`, location, entity providers, processors và tác vụ xử lý nền. Do đó:

- **Luồng đọc:** trang Catalog → Catalog API → backend catalog → dữ liệu catalog hiện có → frontend.
- **Luồng đồng bộ hóa:** nguồn Git/đăng ký location/provider → ingestion/processing → lưu trạng thái catalog. Nó không nhất thiết xảy ra ngay trong cùng request mà người dùng mở trang.
- Thuộc tính như `metadata.name`, `metadata.annotations`, `spec.owner` được frontend sử dụng để hiển thị danh mục, liên kết và quyền sở hữu; độ mới của dữ liệu tùy chu kỳ cập nhật.

Điều này giải thích trường hợp Git đã đổi YAML nhưng trang Catalog vẫn chưa hiển thị ngay: cần kiểm tra lịch xử lý và lỗi ingestion, ngoài request GET của frontend.

### 7.2 Software Templates: gửi tác vụ, theo dõi và nhận kết quả

Người dùng chọn template, nhập tham số và submit form. Scaffolder backend tạo **task**; các actions có thể tạo repository, đẩy code, mở pull request hoặc gọi hệ thống CI. Tác vụ có thể kéo dài hơn một HTTP request.

```mermaid
sequenceDiagram
    autonumber
    actor Dev as Lập trình viên
    participant FE as Template UI
    participant SF as Scaffolder API / backend
    participant Store as Task storage
    participant Git as Git provider / CI
    Dev->>FE: Điền biểu mẫu, Submit
    FE->>SF: POST tạo task (tham số, template)
    SF->>Store: Lưu task và trạng thái
    SF-->>FE: taskId
    SF->>Git: Chạy các action theo workflow
    Git-->>SF: Kết quả / lỗi
    SF->>Store: Cập nhật trạng thái và log
    FE->>SF: Theo dõi trạng thái/log (poll/stream)
    SF-->>FE: Sự kiện / trạng thái
    FE-->>Dev: Hoàn tất hoặc thất bại + liên kết đầu ra
```

API submit thành công nghĩa là **đã nhận công việc**, chưa chứng minh repository đã được tạo hoặc pipeline đã xong. Quyền chạy action, secret cho Git và kiểm tra đầu vào vẫn thuộc phía backend/task runtime.

### 7.3 TechDocs: đọc nội dung đã xuất bản

Trang tài liệu TechDocs thường đọc metadata và nội dung tài liệu đã được dựng/lưu trữ theo cấu hình TechDocs. Quy trình build/publish tài liệu (local, CI hoặc dịch vụ build) có thể tách biệt với request đọc. Vì thế một trang TechDocs lỗi có thể bắt nguồn từ quyền truy cập storage, tài liệu chưa được publish, cấu hình TechDocs hoặc API backend, chứ không nhất thiết do frontend.

## 8. Danh tính, quyền và bí mật đi qua các ranh giới tin cậy

Đọc luồng dưới góc độ ranh giới:

```text
Ranh giới A: Trình duyệt -> Backstage backend
  Người gọi: Backstage user/service principal
  Kiểm tra: authentication + authorization với tài nguyên/tác vụ

Ranh giới B: Backstage backend -> Hệ thống DevOps ngoài
  Người gọi: service account / token riêng / cơ chế ủy quyền được thiết kế
  Kiểm tra: quyền tối thiểu, scope, network policy, audit

Ranh giới C: Plugin -> Plugin trong backend
  Giao tiếp: API qua mạng và service discovery/auth phù hợp
  Không chia sẻ trực tiếp trạng thái nội bộ như một thư viện tùy ý
```

Các điểm thực hành:

1. **Dùng HTTPS** cho đường truy cập thực; cấu hình CORS theo đúng origin khi frontend/backend khác host.
2. **Tách secret** khỏi frontend bundle. Cấu hình bí mật chỉ được truy cập từ runtime backend; dùng secret manager hoặc environment injection.
3. **Kiểm tra quyền phía server:** ví dụ user có thể xem pipeline của một Component nhưng chưa chắc có quyền kích hoạt deploy production.
4. **Không tin dữ liệu từ browser:** validate ID, query, payload, giới hạn kích thước và chống truyền URL tùy ý gây SSRF.
5. **Không mặc định chuyển tiếp credential:** khi gọi API ngoài, sử dụng cơ chế token/ủy quyền phù hợp cho API đó, cân nhắc user delegation nếu thực sự cần.
6. **Ghi log có chọn lọc:** giữ request ID, plugin ID, route, mã trạng thái, thời gian và loại lỗi; loại bỏ Authorization header, cookies, access token và dữ liệu nhạy cảm.
7. **Bảo vệ chức năng ghi:** cân nhắc idempotency key hoặc cơ chế chống gọi trùng khi kích hoạt CI, tạo resource hay triển khai.

## 9. Lỗi và quan sát luồng end-to-end

Một yêu cầu người dùng báo "trang không tải" có thể thất bại ở bất kỳ chặng nào. Kiểm tra từ trong ra ngoài theo thứ tự có tín hiệu.

| Triệu chứng | Điểm cần kiểm tra | Cách xác minh |
|---|---|---|
| Trắng trang / lỗi chunk JS | Frontend build hoặc cấu hình route | DevTools Console, Network, version artifact |
| Request gửi sai host | Discovery / `backend.baseUrl` / ingress | Xem Request URL, host, path |
| 404 tại `/api/delivery/jobs` | Plugin chưa được đăng ký, sai `pluginId` hoặc route | Xác nhận backend startup và định tuyến plugin |
| 401 | Không có/không hợp lệ credentials, token hết hạn, auth policy | Network headers an toàn, backend auth log |
| 403 | User hợp lệ nhưng thiếu quyền | Kiểm tra permission policy, ownership, tài nguyên |
| 429 | Rate limit Backstage hoặc API ngoài | Kiểm tra response, giới hạn và retry policy |
| 502/503/504 | Upstream không sẵn sàng, lỗi mạng, timeout, gateway | Plugin log, DNS/TLS, health, latency |
| API 200 nhưng UI sai | Không thống nhất contract, mapping dữ liệu, stale cache | So sánh JSON với schema, kiểm tra thời điểm cập nhật |
| Tác vụ Scaffolder đứng lâu | Task worker/action, Git/CI và hàng đợi | Task ID, trạng thái, task log và upstream |

### 9.1 Quan sát một request cụ thể

Mẫu chẩn đoán theo từng lớp:

1. Mở **Browser DevTools → Network**, chọn request cụ thể, kiểm tra URL, method, HTTP status, duration và body không nhạy cảm.
2. Xác minh `pluginId` ở Discovery và path route. Phân biệt lỗi "không tới được backend" với lỗi "đã vào plugin nhưng upstream lỗi".
3. Tra **backend log** theo request/correlation ID và plugin ID. Nên ghi thời gian chờ upstream, mã trạng thái upstream và loại lỗi đã chuẩn hóa.
4. Kiểm tra health, DNS, TLS, egress policy và quyền của secret từ **nơi backend chạy**; kết nối hoạt động trên laptop chưa chứng minh pod backend truy cập được.
5. Với request chạy dài, theo dõi trace xuyên qua frontend/API/plugin/API ngoài; đặt timeout và retry theo ngân sách thời gian chung.
6. Với tác vụ bất đồng bộ, liên kết request submit với `taskId` và log từng action để xác định lỗi thực sự.

### 9.2 Khả năng phục hồi

- **Timeout:** đặt giới hạn rõ ràng cho API ngoài, tránh treo request vô thời hạn.
- **Retry:** chỉ retry tự động khi lỗi tạm thời và thao tác có thể lặp an toàn. POST tạo resource có thể tạo trùng.
- **Cache:** dùng cho dữ liệu đọc ít biến động như trạng thái tổng hợp, kèm TTL và cơ chế invalidation thích hợp; không cache kết quả nhạy cảm chung cho mọi user.
- **Phân trang / batch:** tránh hàng trăm HTTP request từ một bảng entity; backend có thể tổng hợp dữ liệu theo batch.
- **Rate limiting:** bảo vệ cả Backstage API lẫn downstream; cân nhắc tải lên server khi nhiều người truy cập portal.
- **Circuit breaking / graceful degradation:** khi CI hỏng, phần Catalog và TechDocs vẫn nên dùng được; hiển thị lỗi cục bộ ở widget CI.

## 10. Thiết kế một integration theo từng quyết định

Giả sử muốn thêm nút **Xem pipeline của Component** vào trang entity. Hãy phân tích từ yêu cầu trước khi code:

1. **Dữ liệu nguồn:** entity có annotation định danh CI nào? Đầu vào phải được validate, không dùng URL do người dùng tùy ý truyền.
2. **Frontend:** component chỉ truyền entity ref hoặc pipeline ID hợp lệ, gọi API client và render trạng thái.
3. **Backend:** plugin sở hữu `GET /jobs?entityRef=...`, kiểm tra principal, quyền xem entity/pipeline và mapping tới hệ thống CI.
4. **Upstream:** dùng token phía server, giới hạn scope đọc, áp dụng timeout và chuyển dữ liệu về DTO riêng của portal.
5. **Contract:** định nghĩa trạng thái chuẩn; phản hồi 404 khi entity/pipeline không tồn tại, 403 khi không có quyền, và thông báo lỗi upstream ổn định khi CI lỗi.
6. **Observability:** gắn request ID; log có cấu trúc, đo độ trễ từng lớp, thống kê tỷ lệ lỗi và tránh ghi thông tin bí mật.

Thiết kế được ưu tiên khi UI chỉ biết contract `delivery` của portal. Nếu đổi Jenkins sang hệ thống CI khác, backend adapter có thể thay đổi mà không buộc các component React sửa hàng loạt.

## 11. Bài thực hành và tiêu chí hoàn thành

**Bài tập:** Thiết kế một plugin `delivery` hiển thị tối đa 20 job mới nhất của một Component trong Catalog và cho phép xem chi tiết job. Chưa cần tích hợp hệ thống CI thật; có thể sử dụng một upstream giả lập trong môi trường phát triển.

Các việc cần làm:

1. Vẽ đường đi cho hai request: tải danh sách job và xem chi tiết một job. Chỉ rõ bên sở hữu từng URL.
2. Tạo một API client frontend dùng Discovery API + Fetch API; mô tả trạng thái loading, empty và error.
3. Tạo backend plugin với `pluginId='delivery'`, đăng ký `GET /jobs` và `GET /jobs/:id` qua `coreServices.httpRouter`.
4. Đề xuất quy tắc phân quyền: chỉ thành viên nhóm sở hữu Component mới xem được job nội bộ; chỉ vai trò được cấp quyền mới được kích hoạt deploy.
5. Cho upstream giả lập trả lần lượt 200, 401, 429, 500, phản hồi chậm quá timeout và JSON sai schema; ghi lại mã lỗi hiển thị cho frontend.
6. Mô tả cách debug một request có mã tương quan từ DevTools tới backend log và upstream; giải thích bí mật nào tuyệt đối không xuất hiện trong log.

**Tiêu chí đạt:** giải thích được route, base URL, auth và quyền truy cập; không nhầm token của Backstage với token CI; không để secret ở frontend; chuẩn hóa được dữ liệu/lỗi; phân biệt GET đồng bộ với Scaffolder task bất đồng bộ.

### Câu hỏi tự kiểm tra

- Vì sao frontend nên gọi `discoveryApi.getBaseUrl('delivery')` thay vì hardcode `http://localhost:7007/api/delivery`?
- `httpRouter.use(router)` và `router.get('/jobs')` kết hợp tạo path nào khi `pluginId='delivery'`?
- Một request đã vượt qua xác thực của Backstage thì có tự động được phép deploy production không? Vì sao?
- Vì sao user nhấn Submit trong Software Templates có thể nhận `taskId` trước khi repository được tạo?
- Bạn sẽ kiểm tra gì nếu request thành công ở máy lập trình viên nhưng từ backend chạy trong Kubernetes lại timeout?
- Khi nào dùng Backstage Proxy là đủ và khi nào một backend plugin riêng mang lại giá trị?

## 12. Tài liệu tham khảo

Các tài liệu chính thức của Backstage giúp đối chiếu với phiên bản framework bạn đang triển khai:

- [Architecture overview](https://backstage.io/docs/overview/architecture-overview/)
- [Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/)
- [Backend Services](https://backstage.io/docs/backend-system/architecture/services/)
- [HTTP Router Service](https://backstage.io/docs/backend-system/core-services/http-router/)
- [HTTP Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
- [Call Existing API](https://backstage.io/docs/plugins/call-existing-api/)
- [Proxying](https://backstage.io/docs/plugins/proxying/)

> **Lưu ý phiên bản:** hệ sinh thái Backstage có frontend system truyền thống và frontend system mới. Ví dụ minh họa sử dụng API/hình thức phổ biến để làm rõ kiến trúc; khi triển khai, kiểm tra package và hướng dẫn đúng với phiên bản Backstage thực tế.
