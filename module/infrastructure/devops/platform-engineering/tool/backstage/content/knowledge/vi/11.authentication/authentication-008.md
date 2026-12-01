# Kiểm tra default auth policy và các endpoint được miễn xác thực

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích default auth policy của Backstage backend mới và các loại credential được chấp nhận.
- Phân biệt route được bảo vệ mặc định, route cho phép anonymous, route dùng user cookie và endpoint của giao thức đăng nhập.
- Xác định các endpoint health check ở cấp backend và các ngoại lệ do từng plugin khai báo.
- Sử dụng HttpRouterService để miễn xác thực cho đúng một route cần thiết.
- Kiểm tra cấu hình proxy, external service token và tùy chọn vô hiệu hóa default auth policy.
- Kiểm thử endpoint bằng HTTP request và rà soát các điểm truy cập public trong portal DEVOPS_BACKSTAGE.

## 1. Default auth policy là gì?

Backstage backend mới được thiết kế theo nguyên tắc **bảo vệ route mặc định**. Khi một plugin đăng ký HTTP route qua coreServices.httpRouter, framework yêu cầu request phải có credential Backstage hợp lệ trước khi request được chuyển tới handler của plugin.

Chính sách này được gọi là **default auth policy**. Mặc định, request phải được xác thực bằng một trong hai loại credential:

- **User credentials:** request được thực hiện dưới danh tính một người dùng Backstage.
- **Service credentials:** request được thực hiện bởi một backend plugin hoặc một hệ thống dịch vụ đã được cấp credential hợp lệ.

Default auth policy không chấp nhận limited-access user token theo cơ chế mặc định. Những token giới hạn này được dùng trong một số luồng cookie-based access; plugin cần khai báo chính sách user-cookie và cho phép limited access khi đọc credential.

```mermaid
flowchart TD
    A[HTTP request tới plugin route] --> B{Có Backstage credential?}
    B -->|User token hợp lệ| C[Default auth policy cho phép]
    B -->|Service token hợp lệ| C
    B -->|Không có token| D[401 Unauthorized]
    B -->|Token sai hoặc hết hạn| D
    B -->|Limited-access token| E[Không được chấp nhận theo mặc định]
    C --> F[Plugin route handler]
    E --> D
```

Ví dụ, nếu plugin catalog có route GET /entities, đường dẫn đầy đủ thường là:

```text
/api/catalog/entities
```

Trong backend mới, request không có credential hợp lệ sẽ bị chặn ở lớp HTTP auth trước khi logic xử lý entity của plugin chạy. Điều này áp dụng ngay cả khi handler Express không tự viết middleware xác thực.

### 1.1. Phạm vi phiên bản

Backstage bắt đầu triển khai mô hình backend bảo vệ mặc định cùng hệ thống auth service mới trong dòng phát hành 1.24. Các plugin sử dụng backend system mới được bảo vệ bởi default auth policy. Tài liệu plugin hiện hành mô tả mô hình secure-by-default từ các bản 1.25.

Điều kiện quan trọng là ứng dụng đang sử dụng **new backend system**. Một ứng dụng cũ vẫn dùng backend system legacy có thể đang dựa trên middleware hoặc cách bảo vệ API riêng; không được mặc định rằng các route legacy đã có cùng chính sách.

Trong backend mới, điểm khởi tạo thường có dạng:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-catalog-backend'));
backend.start();
```

Nếu repository vẫn sử dụng cách khởi tạo backend legacy, hãy kiểm tra middleware xác thực hiện có và kế hoạch migration theo tài liệu của đúng phiên bản.

## 2. Default auth policy áp dụng ở phạm vi nào?

HttpRouterService gắn chính sách xác thực vào các route do backend plugin đăng ký. Một route plugin thông thường được mount dưới:

```text
/api/<plugin-id>/<route>
```

Ví dụ:

| Plugin ID | Route khai báo trong plugin | URL đầy đủ |
| --- | --- | --- |
| catalog | /entities | /api/catalog/entities |
| scaffolder | /tasks | /api/scaffolder/tasks |
| inventory | /health | /api/inventory/health |
| inventory | /items/:id | /api/inventory/items/<id> |

Chính sách mặc định bảo vệ route plugin, không phụ thuộc handler có gọi httpAuth.credentials() hay không. Handler vẫn cần dùng Auth/HttpAuth service để đọc danh tính và phân biệt user/service khi nghiệp vụ yêu cầu, nhưng lớp bảo vệ mặc định đã chặn request chưa được xác thực trước đó.

### 2.1. Default auth policy không phải permission policy

| Cơ chế | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication / default auth policy** | Request có danh tính hoặc credential Backstage hợp lệ không? | Có user token hoặc service token hợp lệ. |
| **Authorization / Permission Framework** | Danh tính đó được phép thực hiện hành động nào? | User có quyền tạo Software Template hoặc đọc một tài nguyên cụ thể không. |

Một request có user token hợp lệ có thể vượt qua default auth policy nhưng vẫn bị permission policy từ chối. Ngược lại, nếu route được cho phép anonymous, request vẫn có thể bị permission policy từ chối vì principal là unauthenticated.

Khi Permission Framework được bật, request không xác thực được xem đúng là một unauthenticated identity; policy quyết định các quyền nào được phép cho danh tính đó. Việc khai báo route public không tự động cấp mọi permission.

### 2.2. Backend API và frontend bundle là hai phạm vi khác nhau

Default auth policy bảo vệ HTTP route của backend plugin. Nó không tự biến toàn bộ file JavaScript/CSS của frontend thành nội dung riêng tư. Người vận hành cần đánh giá riêng cách frontend app được phục vụ, CDN/reverse proxy và các cơ chế public entry point nếu yêu cầu bảo vệ cả giao diện tĩnh.

Không nên suy luận rằng bật default auth policy đồng nghĩa mọi byte của portal đều chỉ có thể tải sau đăng nhập. Hãy kiểm tra threat model và cấu hình frontend/backend tương ứng.

## 3. Những nhóm endpoint cần nhận diện

Khi rà soát endpoint, hãy phân biệt các nhóm sau:

| Nhóm endpoint | Ví dụ | Có cần Backstage bearer token trước request? | Cơ chế kiểm soát |
| --- | --- | --- | --- |
| Plugin API thông thường | /api/catalog/entities | Có | Default auth policy |
| Root health check | /.backstage/health/v1/readiness | Thường không | Root Health / Root HTTP Router và ingress |
| Auth provider flow | /api/auth/github/start, /handler/frame | Không cần Backstage token có sẵn để bắt đầu luồng | Auth backend, OAuth/OIDC state, callback/origin validation và provider |
| Plugin route được miễn xác thực | /api/inventory/health | Không | httpRouter.addAuthPolicy với unauthenticated |
| Plugin route dùng user cookie | /api/techdocs/static/:id | Không cần bearer token đầy đủ; cần cookie hợp lệ | user-cookie và limited-access handling |
| Proxy endpoint công khai | /api/proxy/public-status | Không, nếu cấu hình dangerously-allow-unauthenticated | Proxy config và kiểm soát của upstream |
| API cho hệ thống tự động | /api/events/... | Có service credential hoặc static external token | backend.auth.externalAccess và access restrictions |

Không có một danh sách cố định áp dụng cho mọi Backstage installation. Tập endpoint được miễn xác thực phụ thuộc phiên bản, plugin được cài, cách plugin khai báo auth policy và cấu hình proxy của ứng dụng.

## 4. Root health check endpoints

Backstage cung cấp **Root Health Service** cho các health check ở cấp backend. Với cấu hình mặc định, rootHttpRouter công bố hai endpoint:

```text
/.backstage/health/v1/liveness
/.backstage/health/v1/readiness
```

Ý nghĩa:

- **Liveness:** cho biết tiến trình/backend còn sống và có thể tiếp tục chạy hay không.
- **Readiness:** cho biết backend đã sẵn sàng nhận traffic theo trạng thái của các service health check.

Đây là các endpoint ở root backend, không nằm dưới /api/<plugin-id>. Chúng được phục vụ bởi Root Health Service và thường được dùng bởi Kubernetes probes, load balancer hoặc hệ thống giám sát.

Ví dụ kiểm tra local:

```bash
curl -i http://localhost:7007/.backstage/health/v1/liveness
curl -i http://localhost:7007/.backstage/health/v1/readiness
```

Phản hồi thành công thường là HTTP 200 cùng JSON payload thể hiện trạng thái. Nếu backend đang khởi động, shutdown hoặc một service chưa sẵn sàng, readiness có thể trả trạng thái lỗi để nền tảng triển khai ngừng chuyển traffic tới instance đó.

Có thể thêm header riêng cho health response:

```yaml
backend:
  health:
    headers:
      service-name: devops-backstage
```

Header giúp hệ thống kiểm tra phân biệt đúng service trong môi trường nhiều backend. Health endpoint không nên trả token, thông tin kết nối database, stack trace hoặc chi tiết cấu hình nhạy cảm.

**Lưu ý triển khai:** root health endpoint là route phục vụ kiểm tra hạ tầng. Reverse proxy, ingress hoặc network policy bên ngoài Backstage vẫn có thể giới hạn nguồn gọi. Hãy xác minh đường đi thực tế từ health probe tới backend.

## 5. Endpoint của Authentication Provider

Authentication Provider phải có thể tiếp nhận request khởi tạo sign-in trước khi người dùng có Backstage user token. Auth backend tạo các route theo provider ID. Với provider github, các endpoint thường gặp gồm:

```text
/api/auth/github/start
/api/auth/github/handler/frame
/api/auth/github/refresh
/api/auth/github/logout
```

Provider có thể hỗ trợ thêm method hoặc endpoint theo implementation. Các route có vai trò:

| Endpoint | Vai trò |
| --- | --- |
| /start | Bắt đầu luồng đăng nhập, thường chuyển hướng popup tới IdP. |
| /handler/frame | Nhận callback/kết quả xác thực và gửi thông điệp về cửa sổ frontend. |
| /refresh | Làm mới hoặc kiểm tra phiên provider theo khả năng hỗ trợ. |
| /logout | Xử lý đăng xuất provider/session theo implementation. |

Ví dụ kiểm tra luồng GitHub ở môi trường development:

```bash
curl -i "http://localhost:7007/api/auth/github/start?env=development"
```

Khi provider đã được cấu hình đúng, endpoint start thường trả redirect HTTP 302 với header Location trỏ tới nhà cung cấp đăng nhập. Callback URL phải khớp với cấu hình OAuth app của GitHub.

Các endpoint này là bề mặt public-facing có chủ đích của giao thức xác thực. Chúng không yêu cầu người dùng đã có Backstage bearer token trước khi bắt đầu đăng nhập; auth backend vẫn phải thực hiện kiểm tra origin, state, redirect URI, callback và quy tắc của provider. Không coi việc endpoint auth có thể được gọi từ trình duyệt là lý do để miễn xác thực cho các API nghiệp vụ khác.

Không tự thêm policy unauthenticated rộng cho toàn bộ /api/auth nếu auth backend đã quản lý luồng của nó. Hãy giữ cấu hình provider và các kiểm soát bảo mật theo tài liệu auth backend.

## 6. Miễn xác thực cho route cụ thể bằng addAuthPolicy

### 6.1. Khi nào cần miễn xác thực?

Một số route cần được truy cập trước khi người dùng đăng nhập hoặc bởi hệ thống probe không có Backstage credential. Ví dụ:

- Health endpoint tối giản của plugin.
- Một endpoint trả metadata công khai, không chứa dữ liệu nội bộ.
- Một webhook endpoint có cơ chế xác thực riêng như chữ ký HMAC.
- Tài nguyên tĩnh mà plugin chủ động công bố công khai.

Plugin phải chủ động khai báo ngoại lệ qua httpRouter.addAuthPolicy(). Chính sách này chỉ áp dụng trong phạm vi router của plugin đó.

### 6.2. Ví dụ khai báo health endpoint công khai

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';

export const inventoryPlugin = createBackendPlugin({
  pluginId: 'inventory',
  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
      },
      async init({ httpRouter }) {
        const router = Router();

        router.get('/health', (_req, res) => {
          res.status(200).json({ status: 'ok' });
        });

        httpRouter.use(router);

        httpRouter.addAuthPolicy({
          path: '/health',
          allow: 'unauthenticated',
        });
      },
    });
  },
});
```

Với pluginId inventory, URL đầy đủ là:

```text
/api/inventory/health
```

path trong addAuthPolicy là đường dẫn **tương đối với plugin router**, không phải URL đầy đủ có /api/<plugin-id>. Nó phải khớp với path đã đăng ký trong Express router, bao gồm các placeholder nếu có.

Ví dụ, nếu route là /public/:id, policy tương ứng phải dùng cùng pattern:

```ts
httpRouter.addAuthPolicy({
  path: '/public/:id',
  allow: 'unauthenticated',
});
```

Không khai báo path /api/inventory/public/:id ở đây vì prefix plugin đã được framework quản lý.

### 6.3. Miễn xác thực không đồng nghĩa bỏ kiểm soát đầu vào

Khi một route được đặt allow: unauthenticated, request anonymous có thể đi tới handler. Plugin phải tự chịu trách nhiệm kiểm tra mọi điều kiện còn lại:

- Chỉ trả dữ liệu thực sự công khai.
- Validate path parameter, query, body và content type.
- Giới hạn HTTP method; không mở POST/DELETE nếu không cần.
- Áp dụng rate limit phù hợp để giảm spam và denial-of-service.
- Không trả stack trace, thông tin nội bộ hoặc dữ liệu người dùng.
- Nếu là webhook, xác minh chữ ký, timestamp, replay protection và nguồn gửi.
- Nếu route gọi hệ thống ngoài, dùng credential phía backend và giới hạn quyền truy cập.

Không nên miễn xác thực cho route có thể đọc entity nội bộ, kích hoạt deployment, tạo resource cloud hoặc thay đổi quyền người dùng chỉ vì muốn frontend gọi API thuận tiện.

## 7. user-cookie không phải anonymous

Backstage hỗ trợ một số luồng cookie-based access. Plugin có thể khai báo:

```ts
httpRouter.addAuthPolicy({
  path: '/static/:id',
  allow: 'user-cookie',
});
```

user-cookie cho phép request dùng limited-access user credential được phát hành qua cookie. Request vẫn gắn với danh tính người dùng; nó không trở thành anonymous request.

Khi handler đọc credential, cần cho phép limited access:

Ví dụ dưới đây giả định `httpAuth` đã được inject từ `coreServices.httpAuth` khi khởi tạo plugin.

```ts
router.get('/static/:id', async (req, res) => {
  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
    allowLimitedAccess: true,
  });

  // Dùng credentials đã xác minh để xử lý request.
  res.status(200).end();
});
```

Nếu plugin dùng auth.authenticate() trực tiếp với token giới hạn, cũng cần bật tùy chọn allowLimitedAccess: true theo API phù hợp. Không bật tùy chọn này cho route thông thường nếu không có yêu cầu cookie-based access.

| Chính sách | Có yêu cầu Backstage user identity? | Có cho request không có credential? | Mục đích |
| --- | --- | --- | --- |
| Default | Có user hoặc service credential hợp lệ | Không | API plugin thông thường |
| unauthenticated | Không | Có | Endpoint public/anonymous có chủ đích |
| user-cookie | Có user identity qua limited cookie token | Không | Một số route phục vụ truy cập bằng cookie |

## 8. Proxy endpoint và tùy chọn dangerously-allow-unauthenticated

Proxy backend có cơ chế credential riêng trong app-config.yaml. Mặc định, proxy endpoint yêu cầu Backstage user hoặc service credential. Có thể chọn:

- require: yêu cầu Backstage credential; không forward credential đó tới upstream.
- forward: yêu cầu Backstage credential và forward credential tới upstream theo cấu hình.
- dangerously-allow-unauthenticated: cho phép gọi proxy mà không cần Backstage credential.

Ví dụ endpoint chỉ đọc dữ liệu status công khai:

```yaml
proxy:
  endpoints:
    /public-status:
      target: https://status.example.org/api
      credentials: dangerously-allow-unauthenticated
      allowedMethods:
        - GET
```

Đường dẫn proxy đầy đủ thường là:

```text
/api/proxy/public-status
```

Tùy chọn dangerously-allow-unauthenticated khiến Backstage proxy không còn ngăn caller anonymous truy cập upstream. Upstream vẫn có thể áp dụng xác thực riêng, nhưng không được dựa vào Backstage để chặn caller trong trường hợp này.

Chỉ mở các method cần thiết, ưu tiên GET cho dữ liệu công khai và không forward header Authorization nếu không có lý do rõ ràng. Tránh tạo proxy public tới API nội bộ, endpoint quản trị hoặc hệ thống có khả năng thay đổi dữ liệu.

Nếu backend.auth.dangerouslyDisableDefaultAuthPolicy được bật, cấu hình credentials của proxy không còn có tác dụng như khi default policy hoạt động; proxy sẽ hành xử như các endpoint được cho phép anonymous. Vì vậy, không bật global bypass để xử lý một route proxy đơn lẻ.

## 9. Tắt default auth policy toàn cục

Backstage có cấu hình:

```yaml
backend:
  auth:
    dangerouslyDisableDefaultAuthPolicy: true
```

Khi bật, backend không còn chặn request thiếu credential ở lớp default auth policy; request được chuyển tiếp tới plugin dưới dạng unauthenticated. Các handler, permission policy và middleware riêng vẫn có thể từ chối request, nhưng lớp bảo vệ mặc định đã bị vô hiệu hóa.

Tên cấu hình có từ dangerously để nhấn mạnh mức độ rủi ro. Tài liệu migration cũng lưu ý cơ chế này dự kiến bị loại bỏ trong tương lai và khuyến nghị chuyển sang auth service mới cùng các policy theo từng route.

Không nên dùng cấu hình này để:

- Làm cho mọi endpoint hoạt động với curl không có token.
- Khắc phục lỗi auth của một plugin chưa migration.
- Cho phép frontend gọi API nội bộ mà không cần thiết kế quyền.
- Thay thế việc cấu hình user/service token cho các lời gọi backend-to-backend.

Nếu một plugin legacy chưa khai báo policy cần thiết, hãy nâng cấp/migration plugin hoặc cài module bổ sung policy hẹp cho plugin đó. Giữ default auth policy hoạt động trên toàn bộ backend mới.

## 10. External service token không phải endpoint miễn xác thực

Một hệ thống CI/CD, webhook processor hoặc script bên ngoài có thể cần gọi Backstage backend. Thay vì mở route anonymous, có thể cấp **static external access token** qua backend.auth.externalAccess.

Ví dụ:

```yaml
backend:
  auth:
    externalAccess:
      - type: static
        options:
          token: ${CICD_EVENTS_TOKEN}
          subject: cicd-system
        accessRestrictions:
          - plugin: events
```

Caller gửi token:

```bash
curl -i \
  -H "Authorization: Bearer <CICD_EVENTS_TOKEN>" \
  http://localhost:7007/api/events/http/incoming
```

Đây vẫn là request được xác thực bằng **service credential**, không phải request anonymous. accessRestrictions giới hạn token vào plugin được chỉ định. Nếu không khai báo giới hạn, access method có thể có quyền truy cập rộng tới chức năng của các plugin; vì vậy nên đặt restriction cụ thể.

Token phải đủ dài, được lưu trong secret manager/CI secret store, không commit vào repository, không đưa vào log và có quy trình rotate/revoke. Tạo token riêng theo caller hoặc workload để dễ kiểm toán.

## 11. Kiểm tra default auth policy trong thực tế

Không nên chỉ đọc app-config.yaml rồi kết luận endpoint nào public. Hãy kiểm tra cả code plugin, cấu hình proxy, backend type và kết quả HTTP thực tế.

### 11.1. Tìm các cấu hình có ảnh hưởng đến auth policy

Từ thư mục gốc Backstage repository, có thể tìm:

```bash
rg -n "addAuthPolicy|dangerouslyDisableDefaultAuthPolicy|dangerously-allow-unauthenticated|user-cookie|externalAccess" .
```

Kết quả giúp tìm:

- Plugin nào gọi addAuthPolicy.
- Route nào cho phép unauthenticated.
- Route nào dùng user-cookie.
- Cấu hình global có tắt default auth policy không.
- Proxy endpoint nào được đánh dấu dangerously-allow-unauthenticated.
- External access token và access restriction được cấu hình ở đâu.

Đọc từng kết quả cùng route handler tương ứng. Chỉ nhìn thấy addAuthPolicy chưa đủ; cần xác định path tương đối plugin, URL đầy đủ, HTTP method và dữ liệu mà handler trả về.

### 11.2. Lập bảng endpoint inventory

Nên ghi lại tối thiểu các cột:

| Trường | Nội dung cần ghi |
| --- | --- |
| Plugin/root service | catalog, auth, proxy, root health hoặc plugin nội bộ. |
| HTTP method | GET, POST, PUT, DELETE, v.v. |
| Path tương đối | Ví dụ /health, /static/:id, /entities. |
| URL đầy đủ | Ví dụ /api/inventory/health. |
| Auth policy | Default, unauthenticated, user-cookie, proxy credentials. |
| Caller hợp lệ | User, service, cookie-based user, anonymous hoặc health probe. |
| Dữ liệu/hành động | Public status, entity metadata, tạo task, thay đổi tài nguyên. |
| Kiểm soát bổ sung | Permission, HMAC, rate limit, validation, network restriction. |
| Owner | Nhóm chịu trách nhiệm duy trì endpoint và policy. |

### 11.3. Thử request không có credential

Giả sử plugin inventory có:

- GET /health được khai báo unauthenticated.
- GET /items dùng default auth policy.

Kiểm tra:

```bash
curl -i http://localhost:7007/api/inventory/health
curl -i http://localhost:7007/api/inventory/items
```

Kết quả mong đợi trong ví dụ:

| Request | Kết quả mong đợi |
| --- | --- |
| /api/inventory/health | HTTP 200 nếu handler đang hoạt động. |
| /api/inventory/items | HTTP 401 nếu không gửi credential và default auth policy đang bật. |

HTTP 401 cho thấy request chưa được xác thực. HTTP 403 thường cho thấy request đã đi qua một phần xác thực nhưng bị từ chối bởi quyền hoặc policy ở lớp sau; cần đọc response body và backend log để xác định chính xác.

### 11.4. Thử với user/service credential

Khi có token hợp lệ từ sign-in flow hoặc external access config, gửi:

```bash
curl -i \
  -H "Authorization: Bearer <BACKSTAGE_TOKEN>" \
  http://localhost:7007/api/inventory/items
```

Default auth policy chấp nhận user và service credential hợp lệ. Sau đó, plugin vẫn có thể áp dụng permission check và logic nghiệp vụ. Vì vậy, token hợp lệ không bảo đảm request sẽ nhận HTTP 200.

Không ghi token thật vào tài liệu, shell history dùng chung hoặc log CI. Khi chia sẻ ví dụ, chỉ dùng placeholder như <BACKSTAGE_TOKEN>.

### 11.5. Kiểm tra root health và Auth provider

```bash
curl -i http://localhost:7007/.backstage/health/v1/liveness
curl -i http://localhost:7007/.backstage/health/v1/readiness
curl -i "http://localhost:7007/api/auth/github/start?env=development"
```

Root health endpoints thường trả HTTP 200 khi backend đạt trạng thái tương ứng. Auth start endpoint chỉ hoạt động khi provider github được cài và cấu hình; phản hồi redirect cho thấy luồng bắt đầu được xử lý. Nếu provider không được cấu hình, hãy xem log Auth backend thay vì coi đó là lỗi default auth policy.

### 11.6. Kiểm tra từ bên ngoài môi trường local

Khi chạy sau ingress, reverse proxy hoặc API gateway, cần kiểm tra cả hai đường:

1. Gọi trực tiếp backend service trong mạng nội bộ.
2. Gọi qua URL công khai của portal.

Nếu kết quả khác nhau, lớp ingress/gateway có thể đang thêm Basic Auth, OIDC proxy, allowlist IP hoặc rewrite path. Ghi rõ lớp nào thực hiện kiểm soát để tránh hiểu nhầm đó là chính sách do Backstage plugin áp dụng.

## 12. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Request API plugin trả 401 dù route handler không có middleware auth | Default auth policy của backend mới đang bảo vệ route. | Gửi user/service token hoặc khai báo policy hẹp nếu route thực sự cần public. |
| Route /health vẫn trả 401 | Chưa gọi addAuthPolicy, khai báo sai path hoặc policy được gắn cho plugin khác. | Kiểm tra pluginId, path tương đối và route thực tế. |
| Đã khai báo policy nhưng URL public vẫn 401 | Path có prefix /api/<plugin-id> bị ghi nhầm trong policy hoặc route pattern không khớp. | Dùng path đúng như trong Express router, không thêm prefix plugin. |
| Request có token vẫn trả 401 | Token sai, hết hạn, issuer/key không đúng hoặc token là limited-access token. | Lấy token mới, kiểm tra loại principal và cấu hình auth; chỉ cho limited token vào route user-cookie phù hợp. |
| Request có token trả 403 | Permission policy hoặc logic plugin từ chối. | Kiểm tra permission policy, ownership và log của plugin. |
| Health probe Kubernetes thất bại | Probe gọi nhầm /api/<plugin>/health, sai port/path hoặc readiness đang báo chưa sẵn sàng. | Dùng root health path mặc định hoặc cấu hình probe theo endpoint thực tế; kiểm tra readiness payload. |
| OAuth login không bắt đầu được | Provider chưa được cài/cấu hình, thiếu client ID/secret hoặc sai environment. | Kiểm tra module provider, biến môi trường, auth.providers và backend logs. |
| Auth callback lỗi origin/redirect | app.baseUrl, callback URL hoặc allowed origin không khớp. | Đồng bộ URL frontend/backend và OAuth redirect URI; không mở wildcard quá rộng. |
| Proxy endpoint trước đây gọi được nay trả 401 | Proxy mới yêu cầu credential theo mặc định. | Gửi user/service token hoặc chỉ cấu hình dangerously-allow-unauthenticated cho endpoint public thực sự. |
| Static token bị từ chối | Token không được nạp, sai header hoặc access restriction không cho plugin đích. | Kiểm tra backend.auth.externalAccess, secret injection và plugin restriction. |
| Mọi route đều cho request không token | dangerouslyDisableDefaultAuthPolicy: true hoặc một lớp proxy đang bỏ kiểm tra. | Kiểm tra config và ingress; khôi phục default policy rồi thêm ngoại lệ theo route. |
| Cookie route trả lỗi limited access | Policy chưa đặt user-cookie hoặc handler không bật allowLimitedAccess. | Đồng bộ policy và cách đọc credential theo cookie flow. |

## 13. Bài thực hành: audit public endpoint cho DEVOPS_BACKSTAGE

### Đề bài

Portal nội bộ DEVOPS_BACKSTAGE có backend mới với các thành phần:

1. Root health check phục vụ Kubernetes readiness/liveness.
2. Plugin inventory cung cấp dữ liệu danh mục tài sản.
3. Plugin auth cung cấp đăng nhập GitHub.
4. Proxy endpoint gọi dịch vụ status công khai.
5. Một pipeline CI cần gửi sự kiện vào Events plugin.

Hãy lập endpoint inventory, xác định route nào cần user/service token, route nào cần public, và kiểm tra cấu hình không vô tình mở rộng quyền anonymous.

### Bước 1. Xác định các endpoint

| Endpoint | Caller dự kiến | Policy/cơ chế |
| --- | --- | --- |
| /.backstage/health/v1/liveness | Liveness probe | Root Health endpoint |
| /.backstage/health/v1/readiness | Readiness probe | Root Health endpoint |
| /api/inventory/items | Người dùng portal hoặc backend service | Default auth policy |
| /api/inventory/health | Health probe nếu plugin cần endpoint riêng | unauthenticated cho đúng path |
| /api/auth/github/start | Browser bắt đầu đăng nhập | Auth provider protocol |
| /api/auth/github/handler/frame | OAuth callback | Auth provider protocol |
| /api/proxy/public-status | Browser đọc status công khai | dangerously-allow-unauthenticated, GET only |
| /api/events/http/incoming | Pipeline CI | Static service token, giới hạn plugin events |

### Bước 2. Khai báo health route của plugin

Trong plugin inventory, tạo handler chỉ trả trạng thái tối giản và khai báo:

```ts
httpRouter.addAuthPolicy({
  path: '/health',
  allow: 'unauthenticated',
});
```

Không miễn xác thực cho /items, /admin, /sync hoặc toàn bộ router chỉ để health probe hoạt động.

### Bước 3. Cấu hình proxy public có giới hạn

```yaml
proxy:
  endpoints:
    /public-status:
      target: https://status.example.org/api
      credentials: dangerously-allow-unauthenticated
      allowedMethods:
        - GET
```

Xác nhận upstream chỉ trả dữ liệu công khai và không nhận header credential nhạy cảm từ trình duyệt.

### Bước 4. Cấp service token cho pipeline

```yaml
backend:
  auth:
    externalAccess:
      - type: static
        options:
          token: ${CICD_EVENTS_TOKEN}
          subject: devops-ci
        accessRestrictions:
          - plugin: events
```

Pipeline gửi token qua Authorization header. Kiểm tra token không truy cập được các plugin khác.

### Bước 5. Kiểm thử

- Gọi hai root health endpoint không kèm token.
- Gọi /api/inventory/health không token và xác nhận nhận HTTP 200.
- Gọi /api/inventory/items không token và xác nhận nhận HTTP 401.
- Gọi /api/inventory/items với user/service token hợp lệ và xác nhận qua được lớp authentication.
- Mở GitHub sign-in và xác nhận auth flow redirect/callback hoạt động.
- Gọi proxy status bằng GET không token; thử POST và xác nhận method bị giới hạn.
- Gọi Events plugin với static token; thử cùng token vào plugin khác và xác nhận bị từ chối.

### Tiêu chí hoàn thành

- [ ] Giải thích được default auth policy và phạm vi áp dụng.
- [ ] Phân biệt root health endpoint với plugin health route.
- [ ] Chỉ ra được route plugin được miễn xác thực qua addAuthPolicy.
- [ ] Phân biệt unauthenticated và user-cookie.
- [ ] Nhận diện được auth provider endpoints và vai trò của auth backend.
- [ ] Phân biệt proxy public endpoint với service token endpoint.
- [ ] Không bật global dangerouslyDisableDefaultAuthPolicy trong production.
- [ ] Có bảng endpoint inventory và kết quả kiểm thử tương ứng.

### Câu hỏi tự kiểm tra

**1. Trong backend mới, route plugin có mặc định cho anonymous request không?**

Không. Default auth policy yêu cầu user hoặc service credential hợp lệ, trừ khi route có policy khác được khai báo.

**2. httpRouter.addAuthPolicy với path /health và allow unauthenticated mở URL nào?**

Nó mở route /health tương đối với plugin router. Nếu plugin ID là inventory, URL đầy đủ là /api/inventory/health.

**3. user-cookie có nghĩa là không cần xác thực không?**

Không. Request vẫn cần user cookie/limited-access credential hợp lệ. Handler phải cho phép limited access khi đọc credential.

**4. Root readiness endpoint có phải route của Catalog plugin không?**

Không. /.backstage/health/v1/readiness là endpoint của Root Health Service ở cấp backend.

**5. Static token cho CI có phải miễn xác thực không?**

Không. Static external token là service credential. Caller vẫn phải cung cấp token và có thể bị giới hạn vào một plugin.

**6. Có nên đặt dangerouslyDisableDefaultAuthPolicy: true để sửa lỗi 401?**

Không nên. Hãy xác định endpoint nào cần public và khai báo policy hẹp cho endpoint đó; giữ mặc định bảo vệ cho phần còn lại.

## Tài liệu tham khảo

- [Backstage — Http Router Service](https://backstage.io/docs/backend-system/core-services/http-router/): default auth policy, addAuthPolicy, unauthenticated và user-cookie.
- [Backstage — Auth Service](https://backstage.io/docs/backend-system/core-services/auth/): user/service credentials, limited-access token và auth service.
- [Backstage — Migrating to New Auth Services](https://backstage.io/docs/tutorials/auth-service-migration/): secure-by-default backend, global bypass và migration plugin.
- [Backstage — Root Health Service](https://backstage.io/docs/backend-system/core-services/root-health/): liveness/readiness endpoints và health response.
- [Backstage — Root Http Router Service](https://backstage.io/docs/backend-system/core-services/root-http-router/): root routes và vị trí health router.
- [Backstage — Contributing New Auth Provider Modules](https://backstage.io/docs/auth/add-auth-provider/): các endpoint start, callback, refresh và logout của provider.
- [Backstage — Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/): kiểm tra sign-in flow và provider endpoints.
- [Backstage — Proxying](https://backstage.io/docs/plugins/proxying/): credentials modes và public proxy endpoint.
- [Backstage — Service to Service Auth](https://backstage.io/docs/auth/service-to-service-auth/): service credentials và static external access token.
- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/): giới hạn bảo vệ của authentication và frontend exposure.

## Kết luận

Trong Backstage backend mới, default auth policy yêu cầu user hoặc service credential hợp lệ cho các plugin route. Các ngoại lệ phải được hiểu theo đúng lớp: Root Health Service cung cấp readiness/liveness ở cấp backend; Auth backend cung cấp các route giao thức đăng nhập; plugin có thể khai báo unauthenticated hoặc user-cookie cho path cụ thể; proxy có chế độ public riêng; hệ thống CI nên dùng service token có giới hạn. Kiểm kê và kiểm thử từng endpoint giúp DEVOPS_BACKSTAGE giữ được bề mặt public nhỏ, đồng thời bảo đảm health probe, đăng nhập và tích hợp tự động vẫn hoạt động đúng.
