# Đọc credentials bằng auth hoặc httpAuth service

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt vai trò của `AuthService`, `HttpAuthService` và `UserInfoService`.
- Lấy credentials đã được xác thực từ HTTP request trong backend plugin.
- Giới hạn endpoint chỉ nhận user credentials hoặc chấp nhận cả user và service credentials.
- Nhận diện principal bằng `auth.isPrincipal`.
- Lấy user entity reference và ownership claims bằng `userInfo`.
- Xác thực raw token trong các tình huống cần thao tác ở mức token.
- Tạo request token để gọi backend plugin khác theo danh tính người gọi.
- Dùng service credentials cho tác vụ do chính plugin khởi tạo.
- Bảo toàn ngữ cảnh quyền trong chuỗi gọi plugin-to-plugin.
- Thiết kế endpoint, xử lý lỗi và kiểm thử authentication đúng cách.

## 1. Vì sao backend plugin cần đọc credentials?

Một backend plugin thường nhận request từ frontend hoặc từ backend plugin khác. Plugin cần biết request được gửi bởi ai để quyết định dữ liệu nào được trả về, hành động nào được phép và khi gọi dịch vụ khác thì cần giữ lại danh tính ban đầu hay dùng danh tính của chính plugin.

Trong **DEVOPS_BACKSTAGE**, ví dụ plugin Deployment có thể nhận yêu cầu xem rollout của một Component. Nếu request được gửi bởi developer, plugin có thể cần giữ nguyên danh tính developer khi đọc Catalog để permission policy của Catalog tiếp tục được áp dụng. Một tác vụ đồng bộ chạy theo lịch lại không có người dùng khởi tạo; nó cần gọi Catalog bằng service identity của chính plugin.

Backstage cung cấp ba core services để xử lý các nhu cầu này:

- `httpAuth`: đọc credentials đã được xác thực từ HTTP request/response.
- `auth`: xác thực raw token, kiểm tra loại principal và phát hành token gọi plugin khác.
- `userInfo`: lấy thông tin bổ sung của user principal như user entity reference và ownership entity references.

Ba service có phạm vi riêng. Chọn đúng service giúp plugin giữ đúng identity và không tự xử lý token theo cách dễ gây lỗi. [Auth Service](https://backstage.io/docs/next/backend-system/core-services/auth/) · [Http Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/) · [User Info Service](https://backstage.io/docs/backend-system/core-services/user-info/)

## 2. Phân biệt AuthService và HttpAuthService

| Service | Làm việc với | Công việc chính | Ví dụ |
| --- | --- | --- | --- |
| `HttpAuthService` (`httpAuth`) | Express request/response | Lấy credentials đã được framework xác thực từ request | Đọc user/service identity trong route handler |
| `AuthService` (`auth`) | Raw token và credentials object | Xác thực token, kiểm tra principal, tạo service credentials và request token cho plugin đích | Gọi Catalog thay mặt người gọi |
| `UserInfoService` (`userInfo`) | User credentials | Lấy user entity reference và ownership claims | Kiểm tra user thuộc nhóm owner nào |

### 2.1. HttpAuthService đọc credentials từ request

Với REST endpoint, đây thường là điểm bắt đầu:

~~~ts
const credentials = await httpAuth.credentials(req);
~~~

`httpAuth.credentials` trích xuất và trả về credentials đã được xác thực gắn với request. Mặc định, service chấp nhận user và service credentials, nhưng không chấp nhận limited-access credentials.

Nếu endpoint chỉ dành cho người dùng, hãy khai báo rõ principal được chấp nhận:

~~~ts
const credentials = await httpAuth.credentials(req, {
  allow: ['user'],
});
~~~

Khi đó, kiểu TypeScript của kết quả được thu hẹp thành user credentials. Nếu request mang service credentials, lời gọi sẽ bị từ chối bằng lỗi Unauthorized.

Nếu endpoint thực sự hỗ trợ cả frontend lẫn backend plugin, có thể cho phép cả hai:

~~~ts
const credentials = await httpAuth.credentials(req, {
  allow: ['user', 'service'],
});
~~~

Trong trường hợp này, plugin phải kiểm tra principal trước khi truy cập các thuộc tính riêng của user hoặc service.

### 2.2. AuthService xử lý token và credentials

`auth` làm việc ở mức thấp hơn HTTP request. Các phương thức thường dùng:

| Phương thức | Mục đích |
| --- | --- |
| `authenticate(token)` | Xác thực raw Backstage token và chuyển thành credentials object |
| `getOwnServiceCredentials()` | Tạo credentials đại diện cho service/plugin hiện tại |
| `getPluginRequestToken({ onBehalfOf, targetPluginId })` | Tạo token để gọi backend plugin đích theo credentials đã chỉ định |
| `isPrincipal(credentials, type)` | Kiểm tra loại principal và thu hẹp TypeScript type |

Trong route handler, hãy ưu tiên `httpAuth.credentials(req)` thay vì tự đọc header `Authorization` rồi gọi `auth.authenticate`. Chỉ dùng `auth.authenticate` khi plugin thật sự đang giữ raw token ngoài luồng HTTP request thông thường.

### 2.3. UserInfoService cung cấp thông tin user

`userInfo` chỉ làm việc với credentials chứa user principal. Nó có thể trả về:

- `userEntityRef`: Catalog entity reference của user.
- `ownershipEntityRefs`: user và các Group mà user thuộc về, được dùng trong các quy tắc ownership.

Ví dụ:

~~~ts
const user = await userInfo.getUserInfo(userCredentials);
logger.info('Request from ' + user.userEntityRef);
~~~

Không gọi `userInfo.getUserInfo` với service credentials. Nếu endpoint cho phép cả user và service, hãy dùng `auth.isPrincipal` để kiểm tra trước.

## 3. Khai báo core service dependencies

Backend plugin của Backstage dùng dependency injection. Plugin khai báo service trong `deps`, sau đó nhận các instance tương ứng trong callback `init`.

Ví dụ plugin cần đọc credentials và gọi Catalog:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        auth: coreServices.auth,
        httpAuth: coreServices.httpAuth,
        httpRouter: coreServices.httpRouter,
        userInfo: coreServices.userInfo,
        discovery: coreServices.discovery,
        logger: coreServices.logger,
      },
      async init({
        auth,
        httpAuth,
        httpRouter,
        userInfo,
        discovery,
        logger,
      }) {
        const router = Router();

        // Các route được đăng ký trong router.

        httpRouter.use(router);
      },
    });
  },
});
~~~

Chỉ khai báo những dependencies plugin thực sự dùng. Nếu không gọi plugin khác thì không cần `discovery`; nếu không cần đọc user ownership thì không cần `userInfo`.

Plugin ID trong `createBackendPlugin` phải khớp với plugin ID mà backend dùng để đăng ký route. Với ví dụ này, endpoint sẽ có base path `/api/deployment`. [Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/)

## 4. Đọc user credentials trong HTTP route

Giả sử endpoint `/me` chỉ phục vụ người dùng đã đăng nhập và cần trả về thông tin user hiện tại.

~~~ts
router.get('/me', async (req, res, next) => {
  try {
    const credentials = await httpAuth.credentials(req, {
      allow: ['user'],
    });

    const user = await userInfo.getUserInfo(credentials);

    res.json({
      userEntityRef: user.userEntityRef,
      ownershipEntityRefs: user.ownershipEntityRefs,
    });
  } catch (error) {
    next(error);
  }
});
~~~

Request:

~~~http
GET /api/deployment/me
Authorization: Bearer <backstage-user-token>
~~~

Response minh họa:

~~~json
{
  "userEntityRef": "user:default/alice",
  "ownershipEntityRefs": [
    "user:default/alice",
    "group:default/payments-platform"
  ]
}
~~~

Trong ví dụ này:

1. Backend framework kiểm tra authentication của request trước khi route handler chạy.
2. `httpAuth.credentials` xác định request có user principal theo yêu cầu `allow`.
3. `userInfo.getUserInfo` lấy entity reference và ownership claims.
4. Plugin sử dụng claims để thực hiện logic nghiệp vụ hoặc authorization.

`ownershipEntityRefs` là thông tin identity, không tự động cấp quyền cho mọi hành động. Plugin vẫn cần kiểm tra permission hoặc điều kiện ownership phù hợp với tài nguyên đang truy cập.

## 5. Khi endpoint chấp nhận cả user và service credentials

Một số endpoint được gọi từ cả frontend lẫn backend plugin. Ví dụ endpoint đọc deployment summary có thể nhận request từ developer hoặc từ một plugin tổng hợp trạng thái.

Trong trường hợp đó, không nên giả định mọi credentials đều có `userEntityRef`. Hãy kiểm tra loại principal:

~~~ts
router.get('/summary', async (req, res, next) => {
  try {
    const credentials = await httpAuth.credentials(req);

    if (auth.isPrincipal(credentials, 'user')) {
      const user = await userInfo.getUserInfo(credentials);

      res.json({
        callerType: 'user',
        caller: user.userEntityRef,
        ownershipEntityRefs: user.ownershipEntityRefs,
      });
      return;
    }

    if (auth.isPrincipal(credentials, 'service')) {
      res.json({
        callerType: 'service',
      });
      return;
    }

    res.status(403).json({ error: 'Unsupported caller type' });
  } catch (error) {
    next(error);
  }
});
~~~

`auth.isPrincipal` là type guard: sau khi kiểm tra, TypeScript biết chính xác principal type và cho phép truy cập thuộc tính tương ứng.

Service principal có trường `subject` mang tính thông tin; không dùng giá trị này làm quy tắc cấp quyền. Hãy dựa vào permission policy và access restrictions của request để quyết định service nào được thực hiện thao tác.

Nếu endpoint chỉ dành cho user, dùng `allow: ['user']` ngay tại bước trích xuất credentials. Đây là cách khai báo ý định rõ ràng và giảm nhánh xử lý không cần thiết.

## 6. Không cần gọi httpAuth chỉ để xác minh request

Backend framework đã xác minh token theo authentication policy trước khi request đến plugin. Vì vậy, không cần gọi `httpAuth.credentials(req)` chỉ để biết token có hợp lệ hay không.

Hãy gọi `httpAuth.credentials` khi route cần sử dụng credentials, ví dụ:

- Đọc `principal` để phân biệt user và service.
- Truyền credentials sang API client hoặc service khác.
- Tạo token mới theo danh tính người gọi.
- Lấy user information qua `userInfo`.

Nếu route không cần identity hoặc credentials object, có thể chỉ xử lý request sau khi framework đã áp dụng policy của route.

### 6.1. Authentication policy của HttpRouterService

`httpRouter` quản lý policy áp dụng cho route. Mặc định, request phải có authentication và chấp nhận user hoặc service credentials; limited-access credentials bị loại trừ.

Ví dụ một endpoint health check thật sự không chứa dữ liệu nhạy cảm có thể được mở công khai:

~~~ts
httpRouter.addAuthPolicy({
  path: '/health',
  allow: 'unauthenticated',
});
~~~

Path phải khớp với route được đăng ký trong router, bao gồm cả placeholder nếu có. Chỉ mở những endpoint không cần danh tính, chẳng hạn health check tối giản. Không mở endpoint dữ liệu hoặc endpoint có side effect chỉ để tránh xử lý authentication.

Việc thêm `httpAuth.credentials(req)` vào một route không thay thế policy của `httpRouter`; hai bước có mục đích khác nhau. Router policy quyết định request nào được đi vào plugin, còn `httpAuth` cung cấp credentials cho logic route.

## 7. Đọc raw token bằng AuthService

Hầu hết backend plugin không cần tự xử lý raw token. Tuy nhiên, có trường hợp một integration nhận token từ một thành phần khác trong một luồng không gắn với Express request. Khi đó có thể dùng:

~~~ts
const credentials = await auth.authenticate(rawToken);
~~~

Phương thức này xác thực token và trả về credentials object. Nếu cần kiểm tra principal:

~~~ts
if (auth.isPrincipal(credentials, 'user')) {
  const user = await userInfo.getUserInfo(credentials);
  logger.info('Authenticated user ' + user.userEntityRef);
}
~~~

Đối với limited-access token như cookie credentials, `authenticate` có tùy chọn `allowLimitedAccess: true`. Chỉ bật tùy chọn này nếu plugin được thiết kế rõ ràng để hỗ trợ cookie-based access. Đây là trường hợp hiếm; phần lớn REST endpoints nên dùng user hoặc service credentials tiêu chuẩn.

Không tự decode JWT để tin vào payload, không tự kiểm tra chữ ký bằng logic riêng và không tự lấy token từ header khi `httpAuth` đã hỗ trợ luồng request. Việc xác thực và tạo credentials cần đi qua các core service của Backstage.

## 8. Gọi backend plugin khác thay mặt người dùng

Đây là trường hợp quan trọng nhất khi kết hợp `httpAuth` với `auth`.

Giả sử người dùng gọi Deployment plugin để xem thông tin Component. Deployment plugin cần gọi Catalog plugin để đọc entity. Request tới Catalog cần giữ danh tính người dùng ban đầu để permission policy của Catalog có thể áp dụng đúng.

Luồng:

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant D as Deployment Backend
    participant H as HttpAuthService
    participant A as AuthService
    participant C as Catalog Backend
    U->>D: GET /api/deployment/entity
    D->>H: credentials(req)
    H-->>D: User credentials
    D->>A: getPluginRequestToken(onBehalfOf=user, target=catalog)
    A-->>D: Short-lived request token
    D->>C: GET /api/catalog/... + Bearer token
    C->>C: Verify token and evaluate permissions
    C-->>D: Entity response
    D-->>U: Deployment response
~~~

Tạo request token:

~~~ts
const callerCredentials = await httpAuth.credentials(req);

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: callerCredentials,
  targetPluginId: 'catalog',
});
~~~

Sau đó gọi plugin đích:

~~~ts
const catalogBaseUrl = await discovery.getBaseUrl('catalog');
const catalogPath =
  catalogBaseUrl + '/entities/by-name/component/default/orders-api';

const response = await fetch(catalogPath, {
  headers: {
    Authorization: 'Bearer ' + token,
  },
});

if (!response.ok) {
  throw new Error('Catalog request failed: ' + response.status);
}

const entity = await response.json();
~~~

Đường dẫn endpoint chỉ là ví dụ cho một entity lookup. Trong plugin thực tế, hãy dùng endpoint phù hợp với thao tác Catalog cần thực hiện.

Token được phát hành cho plugin đích `catalog` và gắn với credentials của người gọi. Nhờ vậy, Catalog nhận được ngữ cảnh của caller thay vì chỉ thấy một service identity chung của Deployment plugin.

### 8.1. Vì sao phải giữ credentials gốc?

Nếu thay credentials người dùng bằng `auth.getOwnServiceCredentials()` trong một request được khởi tạo bởi user, Catalog sẽ nhận request như thể Deployment plugin tự thực hiện. Điều này có thể làm mất ngữ cảnh người dùng và thay đổi kết quả permission check.

Quy tắc:

- Có HTTP request của user/service đang được xử lý: dùng `httpAuth.credentials(req)` làm `onBehalfOf`.
- Plugin tự khởi tạo tác vụ nền: dùng `auth.getOwnServiceCredentials()`.
- Client downstream nhận credentials object trực tiếp: truyền credentials nếu client hỗ trợ, không cần tự tạo token.

## 9. Gọi plugin khác bằng service credentials của chính plugin

Một tác vụ đồng bộ chạy theo lịch không có request của người dùng. Ví dụ, Deployment plugin chạy mỗi 10 phút để cập nhật cache tổng hợp từ Catalog.

Khi đó, plugin có thể dùng service credentials của chính nó:

~~~ts
const ownCredentials = await auth.getOwnServiceCredentials();

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: ownCredentials,
  targetPluginId: 'catalog',
});

const catalogBaseUrl = await discovery.getBaseUrl('catalog');
const response = await fetch(catalogBaseUrl + '/entities', {
  headers: {
    Authorization: 'Bearer ' + token,
  },
});
~~~

Catalog sẽ nhận biết caller là service plugin, thay vì một user. Permission policy và endpoint của Catalog phải cho phép loại service identity này thực hiện thao tác cần thiết.

Không dùng service credentials cho request đang được thực hiện thay mặt user nếu downstream cần giữ permission của user đó.

Với backend system hiện đại, plugin-to-plugin authentication được bật an toàn theo mặc định: plugin nguồn phát hành token có chữ ký và plugin đích xác minh token bằng public key của caller. Không cần tự tạo shared secret giữa các plugin cho luồng tiêu chuẩn này. Tránh bật `backend.auth.dangerouslyDisableDefaultAuthPolicy`; tùy chọn đó vô hiệu hóa lớp bảo vệ mặc định và có thể khiến request không xác thực đi vào plugin. [Service to Service Auth](https://backstage.io/docs/next/auth/service-to-service-auth/)

## 10. Không lưu hoặc tái sử dụng request token

`getPluginRequestToken` tạo token dành cho một request tới plugin đích. Backstage khuyến nghị gọi phương thức này ngay trước khi gửi request.

Không:

- Lưu token vào database hoặc cache.
- Đưa token vào log.
- Dùng một token cũ cho các request tương lai.
- Chia sẻ token của plugin đích cho frontend.
- Dùng token cấp cho một `targetPluginId` để gọi plugin khác.

Ví dụ đúng:

~~~ts
import type { BackstageCredentials } from '@backstage/backend-plugin-api';

async function fetchCatalogEntity(
  credentials: BackstageCredentials,
  entityPath: string,
) {
  const { token } = await auth.getPluginRequestToken({
    onBehalfOf: credentials,
    targetPluginId: 'catalog',
  });

  const baseUrl = await discovery.getBaseUrl('catalog');

  return fetch(baseUrl + entityPath, {
    headers: {
      Authorization: 'Bearer ' + token,
    },
  });
}
~~~

Mỗi lần gọi hàm sẽ tạo request token mới. Token có thời hạn và target cụ thể; tái sử dụng token cũ có thể gây lỗi hết hạn hoặc sai ngữ cảnh quyền.

## 11. Credentials của Backstage và credentials của hệ thống bên ngoài

`auth` và `httpAuth` xử lý Backstage credentials. Chúng không tự động cấp GitHub OAuth access token, cloud provider token hoặc token của một CI/CD platform.

Phân biệt:

| Loại credentials | Dùng để | Cơ chế phù hợp |
| --- | --- | --- |
| Backstage user credentials | Xác định user gọi backend | `httpAuth.credentials` |
| Backstage service credentials | Xác định backend plugin gọi backend khác | `auth.getOwnServiceCredentials` |
| Backstage plugin request token | Gọi một backend plugin đích | `auth.getPluginRequestToken` |
| GitHub/GitLab OAuth token | Gọi SCM API | Auth provider API hoặc SCM integration phù hợp |
| Cloud provider credentials | Gọi AWS/GCP/Azure API | Workload identity, cloud SDK hoặc integration credential provider |

Không chuyển Backstage user token tới GitHub như thể đó là GitHub token. Nếu backend cần gọi SCM, hãy dùng integration credential provider hoặc OAuth token flow tương ứng. Nếu cần hành động theo quyền cá nhân, chọn user-to-service flow phù hợp với provider.

## 12. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `httpAuth.credentials` trả Unauthorized | Principal không nằm trong danh sách `allow` hoặc token không hợp lệ | Kiểm tra caller type, token và route policy |
| Endpoint chỉ nhận user nhưng backend plugin gọi bị lỗi | `allow: ['user']` từ chối service principal | Dùng endpoint riêng hoặc cho phép service nếu đúng yêu cầu |
| `userInfo.getUserInfo` lỗi với service credentials | Service principal không phải user principal | Kiểm tra bằng `auth.isPrincipal` trước khi gọi |
| Không có ownership entity refs | Sign-in resolver hoặc user identity chưa có claims phù hợp | Kiểm tra UserInfoService và dữ liệu identity |
| Downstream plugin trả `401` | Token hết hạn, target plugin ID sai hoặc request không gửi Bearer token | Tạo token mới ngay trước request và kiểm tra target |
| Downstream plugin trả `403` | Permission policy từ chối principal hoặc action | Kiểm tra caller credentials, permission và ownership |
| User bị biến thành service trong downstream call | Dùng `getOwnServiceCredentials` trong request thay mặt user | Dùng credentials trích xuất từ request làm `onBehalfOf` |
| Background task bị từ chối | Chưa tạo service credentials hoặc policy không cho service principal | Dùng `getOwnServiceCredentials` và cấu hình policy phù hợp |
| Token hợp lệ nhưng route không vào handler | `httpRouter` auth policy chặn request | Kiểm tra route policy và auth configuration |
| Cookie-based request bị từ chối | Route chưa cho phép `user-cookie` hoặc thiếu `allowLimitedAccess` | Chỉ cấu hình khi thực sự cần limited access |
| Tự parse token nhưng không lấy được identity | Đang dùng raw token handling không cần thiết | Dùng `httpAuth.credentials(req)` |
| Gọi GitHub API bị `401` | Dùng nhầm Backstage token thay cho GitHub token | Dùng GitHub Auth API hoặc integration credentials |

## 13. Kiểm thử credentials và luồng gọi plugin

Một backend plugin cần kiểm thử cả principal được chấp nhận lẫn principal bị từ chối.

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| User token gọi endpoint chỉ dành cho user | Credentials được trả về với user principal |
| Service token gọi endpoint chỉ dành cho user | Bị từ chối |
| User token gọi endpoint nhận user/service | Được nhận diện là user |
| Service token gọi endpoint nhận user/service | Được nhận diện là service |
| User credentials được chuyển sang Catalog | Catalog nhận request trong ngữ cảnh user |
| Service credentials được dùng trong job nền | Catalog nhận request trong ngữ cảnh service |
| Request token cũ được tái sử dụng sau khi hết hạn | Downstream request thất bại; tạo token mới để xử lý |
| Service credentials truyền vào UserInfoService | Bị từ chối hoặc bị chặn trước bởi type guard |

### 13.1. Unit test cho user-only route

Khi test router, có thể inject `httpAuth` giả để kiểm soát credentials trả về:

~~~ts
const httpAuth = {
  credentials: jest.fn().mockResolvedValue(userCredentials),
};

const userInfo = {
  getUserInfo: jest.fn().mockResolvedValue({
    userEntityRef: 'user:default/alice',
    ownershipEntityRefs: ['user:default/alice'],
  }),
};
~~~

Kiểm tra route trả đúng identity và `userInfo` chỉ được gọi với user credentials. Với nhánh service principal, mock `auth.isPrincipal` hoặc dùng credentials object có principal phù hợp để kiểm tra đường xử lý.

### 13.2. Integration test cho plugin-to-plugin auth

Integration test nên xác nhận:

1. Plugin nguồn lấy credentials từ request.
2. `getPluginRequestToken` được gọi với đúng credentials và target plugin ID.
3. Header Authorization được gửi tới plugin đích.
4. Plugin đích xác thực được token và nhận đúng principal.
5. Permission policy của plugin đích cho phép hoặc từ chối theo principal.

Không ghi token thật vào assertion output hoặc log test. Có thể kiểm tra header tồn tại và token được truyền đúng vị trí mà không in toàn bộ giá trị.

## 14. Quy trình chọn service phù hợp

1. **Xác định nguồn request:** route nhận request từ frontend, plugin khác hay tác vụ nền?
2. **Chọn httpAuth:** nếu cần đọc credentials từ Express request.
3. **Giới hạn principal:** dùng allow user nếu chỉ user được phép gọi.
4. **Chọn auth:** khi cần xác thực raw token, kiểm tra principal hoặc tạo request token.
5. **Chọn userInfo:** khi cần user entity ref hoặc ownership claims.
6. **Giữ caller context:** với upstream call trong request handler, dùng credentials vừa trích xuất làm onBehalfOf.
7. **Dùng service identity:** với batch/scheduled task do plugin tự khởi tạo, dùng getOwnServiceCredentials.
8. **Tạo token đúng lúc:** gọi getPluginRequestToken ngay trước request và chỉ định đúng targetPluginId.
9. **Kiểm tra downstream permission:** bảo đảm plugin đích áp dụng policy cho đúng user/service principal.
10. **Kiểm thử các nhánh:** user, service, unauthorized, forbidden và token hết hạn.

## 15. Bài tập thực hành

### Bài tập A — Đọc danh tính user

Plugin Deployment có endpoint /me cần trả về user entity reference và ownership claims.

Yêu cầu:

1. Khai báo dependency httpAuth và userInfo.
2. Dùng httpAuth.credentials(req, { allow: ['user'] }).
3. Gọi userInfo.getUserInfo.
4. Viết response JSON và xử lý lỗi.
5. Giải thích vì sao service credentials bị từ chối.

### Bài tập B — Một endpoint nhận user và service

Endpoint /summary được gọi từ frontend lẫn một backend plugin khác.

Yêu cầu:

1. Lấy credentials không giới hạn chỉ user.
2. Dùng auth.isPrincipal để phân biệt user và service.
3. Chỉ gọi userInfo với user principal.
4. Xác định dữ liệu response phù hợp cho từng caller.

### Bài tập C — Gọi Catalog thay mặt user

Developer gọi Deployment plugin; plugin cần đọc Component từ Catalog.

Yêu cầu:

1. Lấy caller credentials từ request.
2. Tạo request token với targetPluginId là catalog.
3. Gọi Catalog qua Discovery Service.
4. Truyền token trong Authorization header.
5. Giải thích vì sao không dùng getOwnServiceCredentials trong luồng này.

### Bài tập D — Tác vụ nền gọi Catalog

Một scheduled job trong Deployment plugin cần liệt kê entity mỗi 10 phút.

Yêu cầu:

1. Lấy service credentials bằng auth.getOwnServiceCredentials.
2. Tạo request token cho Catalog.
3. Gọi endpoint Catalog cần thiết.
4. Xác định permission mà service principal cần có.
5. Giải thích vì sao không lưu token giữa các lần chạy.

### Bài tập E — Phân biệt Backstage token và GitHub token

Plugin cần đọc thông tin Component từ Catalog và đọc repository từ GitHub.

Yêu cầu:

1. Chọn httpAuth/auth cho request nội bộ Backstage.
2. Chọn GitHub Auth API hoặc integration credentials cho SCM.
3. Giải thích vì sao không dùng Backstage token gọi GitHub API.
4. Thiết kế test cho cả hai luồng credentials.

## 16. Ghi nhớ

`httpAuth` là lựa chọn chính khi backend route cần lấy credentials từ HTTP request. `auth` xử lý raw token và tạo request token để gọi backend plugin khác. `userInfo` cung cấp dữ liệu bổ sung cho user principal.

Với request thay mặt user, luôn giữ credentials gốc khi tạo request token cho plugin đích. Với tác vụ do plugin tự khởi tạo, dùng service credentials của chính plugin. Hãy giới hạn principal theo nhu cầu endpoint, không tự parse hoặc lưu token, và phân biệt Backstage credentials với token của hệ thống bên ngoài.

## Tài liệu chính thức để đối chiếu

- [Auth Service](https://backstage.io/docs/next/backend-system/core-services/auth/)
- [Http Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
- [User Info Service](https://backstage.io/docs/backend-system/core-services/user-info/)
- [Http Router Service](https://backstage.io/docs/backend-system/core-services/http-router/)
- [Service to Service Auth](https://backstage.io/docs/next/auth/service-to-service-auth/)
- [Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/)
- [Authentication in Backstage](https://backstage.io/docs/auth/)
