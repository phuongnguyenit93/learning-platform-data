# Sử dụng auth, httpAuth và userInfo service theo trách nhiệm trong Backstage

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage được dùng để xây dựng cổng thông tin lập trình viên, kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ. Khi một developer gọi API backend, plugin cần biết request đến từ ai, credential thuộc loại nào và có cần gọi plugin khác thay mặt người dùng hay không.

Backend System của Backstage cung cấp ba core service liên quan trực tiếp tới việc này:

- **`coreServices.auth`:** làm việc ở mức token và credentials object; xác thực token, kiểm tra principal và tạo token gọi plugin khác.
- **`coreServices.httpAuth`:** lấy credentials đã được xác thực từ HTTP request/response.
- **`coreServices.userInfo`:** lấy thông tin User Catalog và các entity ownership từ credentials của user.

Ba service có liên quan nhưng có trách nhiệm riêng. Dùng đúng service giúp plugin tránh tự parse token, tránh truyền sai danh tính giữa các plugin và tránh nhầm thông tin người dùng với quyền được phép thực hiện.

Sau bài này, người học có thể:

1. Phân biệt trách nhiệm của `auth`, `httpAuth` và `userInfo`.
2. Khai báo dependency bằng `coreServices` trong backend plugin.
3. Trích xuất user/service credentials từ HTTP request.
4. Lấy User entity reference và ownership entity references.
5. Tạo token gọi backend plugin khác theo user hoặc service principal.
6. Thiết kế endpoint an toàn, kiểm soát principal và tránh lỗi xác thực/ủy quyền.

## 2. Phân biệt ba core service

| Service | Đầu vào thường gặp | Trách nhiệm chính | Kết quả điển hình |
| --- | --- | --- | --- |
| `auth` | Raw token hoặc credentials object | Xác thực token, kiểm tra loại principal, tạo credentials/token cho lời gọi plugin | Credentials object, token gọi plugin khác |
| `httpAuth` | Express HTTP request | Trích xuất credentials đã được framework xác thực từ request | User credentials hoặc service credentials |
| `userInfo` | User credentials | Truy xuất thông tin danh tính Catalog và ownership của user | `userEntityRef`, `ownershipEntityRefs` |

Có thể ghi nhớ:

- **`httpAuth` trả lời:** request này mang credentials nào?
- **`auth` trả lời:** credentials này đại diện principal nào và có thể dùng để gọi plugin nào?
- **`userInfo` trả lời:** nếu principal là user, User entity và ownership refs của họ là gì?

Các service này không thay thế nhau. `userInfo` không trích token HTTP; `httpAuth` không cung cấp danh sách ownership; `auth` không tự quyết định user được phép xem hay sửa một entity nghiệp vụ.

## 3. Đặt ba service trong luồng xử lý request

~~~mermaid
flowchart TD
  Client["Frontend / service caller"]
  Request["HTTP request<br/>Authorization credential"]
  Router["Backstage httpRouter<br/>authentication barrier"]
  Handler["Plugin route handler"]
  HttpAuth["httpAuth.credentials(req)"]
  Auth["auth service<br/>principal / token operations"]
  UserInfo["userInfo.getUserInfo(credentials)"]
  Permission["Permission policy / business authorization"]
  Action["Business logic / call another plugin"]
  Client --> Request --> Router --> Handler
  Handler --> HttpAuth
  HttpAuth --> Auth
  HttpAuth --> UserInfo
  UserInfo --> Permission
  Auth --> Action
  Permission --> Action
~~~

Backstage backend framework xác thực request theo policy của `httpRouter` trước khi route handler được gọi. Handler dùng `httpAuth.credentials` khi cần lấy credentials để xử lý tiếp, ví dụ xác định user, phân biệt user/service hoặc chuyển tiếp danh tính sang plugin khác.

Nếu route không cần thao tác với credentials, không cần gọi `httpAuth.credentials` chỉ để xác nhận token hợp lệ. Framework đã thực hiện bước xác thực đầu vào theo auth policy của router.

## 4. Dependency injection trong backend plugin

Các core service được cung cấp thông qua namespace `coreServices` của package `@backstage/backend-plugin-api`. Plugin khai báo service cần dùng trong `deps` của `registerInit`:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';

export const identityExamplePlugin = createBackendPlugin({
  pluginId: 'identity-example',
  register(env) {
    env.registerInit({
      deps: {
        auth: coreServices.auth,
        httpAuth: coreServices.httpAuth,
        userInfo: coreServices.userInfo,
        httpRouter: coreServices.httpRouter,
      },
      async init({ auth, httpAuth, userInfo, httpRouter }) {
        const router = Router();

        // Các route được khai báo ở những phần tiếp theo.
        httpRouter.use(router);
      },
    });
  },
});
~~~

Ý nghĩa:

- `coreServices.auth` inject token/credentials service.
- `coreServices.httpAuth` inject service đọc credentials từ HTTP request.
- `coreServices.userInfo` inject service lấy thông tin User.
- `coreServices.httpRouter` đăng ký router của plugin dưới base path tương ứng, thường là `/api/identity-example`.

Chỉ khai báo dependency mà plugin thực sự sử dụng. Không tự tạo singleton token service hoặc đọc header thủ công nếu core service đã đảm nhận trách nhiệm đó.

## 5. `httpAuth` — trích xuất credentials từ HTTP request

### 5.1. Lấy credentials của request

Trong route handler, dùng `httpAuth.credentials(req)` để nhận credentials object đã được xác thực:

~~~ts
router.get('/whoami', async (req, res) => {
  const credentials = await httpAuth.credentials(req);

  res.json({
    principal: credentials.principal,
  });
});
~~~

Mặc định, `httpAuth.credentials` chấp nhận cả user credentials và service credentials, nhưng không chấp nhận limited-access credentials. Kết quả là một credentials object có principal tương ứng với caller.

Không nên mặc định mọi request đều đến từ một người dùng. Các plugin backend có thể gọi lẫn nhau bằng service credentials; endpoint cần xác định rõ loại principal được phép.

### 5.2. Chỉ cho phép user principal

Nếu endpoint cần danh tính người dùng, truyền option `allow: ['user']`:

~~~ts
router.get('/profile', async (req, res) => {
  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  res.json({
    userEntityRef: credentials.principal.userEntityRef,
  });
});
~~~

Lợi ích:

- Request mang service credentials sẽ bị từ chối.
- TypeScript biết principal là user và thu hẹp kiểu dữ liệu tương ứng.
- Handler có thể đọc `userEntityRef` mà không phải đoán loại principal.

Chỉ dùng `allow: ['user']` khi endpoint thực sự cần user identity. Nếu endpoint được thiết kế cho cả user và service caller, hãy giữ khả năng đó và phân nhánh bằng `auth.isPrincipal`.

### 5.3. Limited-access credentials

`httpAuth.credentials` có tùy chọn `allowLimitedAccess: true` cho một số luồng dùng cookie với quyền giới hạn. Đây là trường hợp hiếm, ví dụ browser cần tải static resource trong một luồng được Backstage hỗ trợ.

Không bật tùy chọn này một cách mặc định. Nếu route cần cookie-based access, phải khai báo auth policy tương ứng trên `httpRouter` và hiểu rõ giới hạn của credential. Plugin thông thường nên dùng user/service credentials chuẩn.

## 6. `userInfo` — lấy User entity và ownership

### 6.1. Lấy thông tin của user hiện tại

`userInfo.getUserInfo(credentials)` nhận user credentials và trả về thông tin được trích xuất trong quá trình sign-in. Hai trường quan trọng:

- `userEntityRef`: entity reference của User trong Catalog, ví dụ `user:default/alice.nguyen`.
- `ownershipEntityRefs`: danh sách entity reference của user và các Group mà user có quan hệ ownership thông qua.

Ví dụ:

~~~ts
router.get('/me', async (req, res) => {
  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  const info = await userInfo.getUserInfo(credentials);

  res.json({
    userEntityRef: info.userEntityRef,
    ownershipEntityRefs: info.ownershipEntityRefs,
  });
});
~~~

Kết quả minh họa:

~~~json
{
  "userEntityRef": "user:default/alice.nguyen",
  "ownershipEntityRefs": [
    "user:default/alice.nguyen",
    "group:default/platform-engineering"
  ]
}
~~~

Danh sách thực tế phụ thuộc thông tin danh tính và cấu hình resolver/ownership của ứng dụng. Không hard-code kết quả ví dụ vào plugin.

### 6.2. `userInfo` chỉ nhận user credentials

`userInfo` không xử lý service principal. Nếu route chấp nhận cả user và service, cần kiểm tra principal trước:

~~~ts
router.get('/caller', async (req, res) => {
  const credentials = await httpAuth.credentials(req);

  if (auth.isPrincipal(credentials, 'user')) {
    const info = await userInfo.getUserInfo(credentials);

    res.json({
      principalType: 'user',
      userEntityRef: info.userEntityRef,
      ownershipEntityRefs: info.ownershipEntityRefs,
    });
    return;
  }

  res.json({
    principalType: 'service',
  });
});
~~~

Không gọi `userInfo.getUserInfo` với service credentials; service principal không có User entity/ownership theo hợp đồng của service này.

### 6.3. Ownership không đồng nghĩa với quyền được cấp

`ownershipEntityRefs` cho biết những entity mà user hoặc các Group liên quan được xem là sở hữu. Đây là thông tin ngữ cảnh hữu ích cho permission policy hoặc logic nghiệp vụ.

Tuy nhiên:

- Ownership không tự động cho phép mọi thao tác sửa/xóa.
- User có thể là thành viên Group nhưng permission framework vẫn có thể từ chối một hành động.
- Một số entity có chính sách truy cập riêng, không chỉ dựa trên owner.
- Backend phải thực hiện authorization theo permission policy hoặc quy tắc nghiệp vụ phù hợp.

Không dùng điều kiện kiểu “user có ownership ref nên cho phép mọi hành động” nếu chính sách tổ chức chưa quy định như vậy.

## 7. `auth` — xác thực token và quản lý credentials

`auth` làm việc ở mức token và credentials object. Các thao tác thường gặp:

| Method | Mục đích |
| --- | --- |
| `auth.authenticate(token)` | Xác thực raw token và chuyển thành credentials object |
| `auth.isPrincipal(credentials, 'user')` | Kiểm tra credentials có đại diện user principal không và thu hẹp kiểu |
| `auth.isPrincipal(credentials, 'service')` | Kiểm tra service principal |
| `auth.getOwnServiceCredentials()` | Tạo credentials đại diện cho chính plugin/service hiện tại |
| `auth.getPluginRequestToken(...)` | Tạo token để gọi một backend plugin khác |

Trong request handler thông thường, ưu tiên `httpAuth.credentials` thay vì tự đọc token rồi gọi `auth.authenticate`. `authenticate` phù hợp với trường hợp đặc biệt khi plugin thực sự đang nắm raw token ngoài luồng HTTP chuẩn.

### 7.1. Kiểm tra principal

Ví dụ:

~~~ts
const credentials = await httpAuth.credentials(req);

if (auth.isPrincipal(credentials, 'user')) {
  // credentials.principal.userEntityRef có kiểu user principal.
} else if (auth.isPrincipal(credentials, 'service')) {
  // Đây là lời gọi từ backend service.
}
~~~

Kiểm tra principal giúp code phân biệt rõ request đến từ người dùng hay plugin khác. Không suy ra principal từ tên header, URL, query parameter hoặc dữ liệu do client tự gửi.

### 7.2. Tạo credentials cho chính plugin

Với tác vụ nền do plugin chủ động khởi chạy, không có user request làm nguồn gốc, có thể dùng:

~~~ts
const ownCredentials = await auth.getOwnServiceCredentials();
~~~

Credentials này đại diện cho service hiện tại. Khi gọi plugin khác, dùng nó làm giá trị `onBehalfOf` trong `getPluginRequestToken`. Không giả mạo một user cụ thể cho tác vụ nền.

## 8. Gọi backend plugin khác bằng danh tính caller

Một use case quan trọng là plugin nhận request từ user, sau đó cần gọi Catalog backend để lấy entity. Nếu tạo token bằng danh tính riêng của plugin, lời gọi tiếp theo có thể mất ngữ cảnh caller và quyền tương ứng.

Hãy chuyển tiếp credentials của request bằng `getPluginRequestToken`:

~~~ts
router.get('/owned-components', async (req, res) => {
  const callerCredentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  const { token } = await auth.getPluginRequestToken({
    onBehalfOf: callerCredentials,
    targetPluginId: 'catalog',
  });

  // catalogEndpoint là URL Catalog đã được resolve qua discovery.
  const catalogResponse = await fetch(catalogEndpoint, {
    headers: {
      Authorization: 'Bearer ' + token,
    },
  });

  if (!catalogResponse.ok) {
    throw new Error('Catalog request failed: ' + catalogResponse.status);
  }

  res.json(await catalogResponse.json());
});
~~~

Ví dụ giả định plugin đã inject Discovery service và resolve `catalogEndpoint` tới endpoint phù hợp trước đó. Trong ứng dụng thực tế, có thể dùng HTTP/Catalog client hiện có thay cho `fetch`; điều quan trọng là gửi token trong backend request và không trả token nội bộ về frontend.

Luồng xử lý:

1. `httpAuth.credentials` lấy credentials đã xác thực của caller.
2. `auth.getPluginRequestToken` tạo token dành cho plugin đích `catalog`.
3. Token mang ngữ cảnh principal gốc theo cơ chế service-to-service auth.
4. Plugin gửi token trong Authorization header khi gọi Catalog.
5. Catalog backend xác minh token và áp dụng quyền phù hợp với principal.

**Không tạo token mới với own service credentials trong trường hợp cần thực hiện hành động thay mặt user.** Làm như vậy sẽ biến caller thành service principal và có thể thay đổi kết quả permission check.

### Không lưu và tái sử dụng token

Token do `getPluginRequestToken` cấp có thời hạn. Tạo token ngay trước mỗi request cần thực hiện; không lưu lâu dài trong database, cache hoặc biến dùng lại cho các request sau. Token hết hạn có thể gây lỗi xác thực và sai ngữ cảnh quyền.

## 9. Gọi plugin khác trong tác vụ nền

Không phải mọi lời gọi backend đều bắt đầu từ HTTP request. Ví dụ scheduler chạy job đồng bộ metadata hoặc index dữ liệu. Trong trường hợp này, plugin tự khởi chạy công việc và sử dụng service principal của chính nó:

~~~ts
const ownCredentials = await auth.getOwnServiceCredentials();

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: ownCredentials,
  targetPluginId: 'catalog',
});

// Dùng token ngay trong request backend tới Catalog.
~~~

Khác biệt:

| Bối cảnh | Giá trị `onBehalfOf` |
| --- | --- |
| Request handler đang xử lý user | Credentials lấy từ `httpAuth.credentials(req)` |
| Request handler được gọi bởi backend service | Service credentials lấy từ request |
| Job nền do plugin chủ động chạy | `auth.getOwnServiceCredentials()` |

Chọn đúng caller identity giúp permission và audit phản ánh đúng ai/đơn vị nào khởi tạo hành động.

## 10. `httpRouter` và auth policy của endpoint

`httpRouter` đăng ký route và quản lý auth policy áp dụng cho route. Với backend system, policy mặc định yêu cầu request đã xác thực và chấp nhận user/service credentials, không bao gồm limited-access credentials.

Ví dụ route mặc định:

~~~ts
httpRouter.use(router);
~~~

Không cần thêm một middleware tự parse Bearer token nếu route dùng cơ chế xác thực chuẩn của backend. Framework đã kiểm tra token trước khi request tới handler.

### Route công khai hoặc cookie-based

Một số route đặc biệt có thể cần policy khác, ví dụ static asset:

~~~ts
httpRouter.addAuthPolicy({
  path: '/static/:id',
  allow: 'unauthenticated',
});
~~~

Đây là cấu hình mở route cho request không xác thực; chỉ dùng khi nội dung thực sự công khai và đã đánh giá rủi ro. Nếu route cần user-cookie/limited access, phải khai báo policy tương ứng theo tài liệu và chỉ cho phép `allowLimitedAccess` trong trường hợp được thiết kế rõ.

Không mở public route cho API chứa dữ liệu Catalog riêng tư, dữ liệu người dùng hoặc thao tác thay đổi hệ thống. Nếu endpoint cần authentication, giữ policy mặc định.

## 11. Authentication, identity và authorization là ba việc khác nhau

| Lớp | Mục tiêu | Thành phần liên quan |
| --- | --- | --- |
| Authentication | Xác minh request/token đến từ principal hợp lệ | Backend auth framework, `auth`, `httpRouter` |
| Identity context | Biết principal là user/service nào và user thuộc ownership refs nào | `httpAuth`, `userInfo` |
| Authorization | Quyết định principal có được phép thực hiện hành động không | Permission framework và business policy |

Ví dụ:

- `httpAuth` xác nhận request có user credentials hợp lệ.
- `userInfo` cho biết caller là `user:default/alice.nguyen` và có ownership refs của các Group liên quan.
- Permission policy quyết định Alice có được phép tạo repository, xem entity hoặc chạy template hay không.

Không bỏ qua authorization chỉ vì authentication thành công. Tương tự, không dùng User entity reference do frontend gửi lên làm bằng chứng danh tính; backend phải lấy identity từ credentials đã được xác thực.

## 12. Lỗi thường gặp và cách xử lý

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `httpAuth.credentials` trả Unauthorized | Request thiếu token, token sai/hết hạn hoặc principal không được phép | Kiểm tra caller credential và auth policy |
| Service gọi endpoint chỉ dành cho user | Route dùng `allow: ['user']` nhưng caller là service | Xác định endpoint có thực sự chỉ dành cho user không; nếu hỗ trợ service, xử lý cả hai principal |
| `userInfo.getUserInfo` lỗi với service credentials | Service không nhận service principal | Kiểm tra bằng `auth.isPrincipal` trước khi gọi |
| Không tìm thấy User entity | Sign-in resolver ánh xạ sai hoặc User chưa có trong Catalog | Kiểm tra resolver và User entity reference |
| Ownership refs không như mong đợi | Membership/ownership trong Catalog hoặc sign-in context chưa đồng bộ | Kiểm tra Group/User mapping và dữ liệu ownership |
| Gọi Catalog bị 401/403 | Token sai target plugin, hết hạn hoặc không chuyển tiếp đúng principal | Tạo token mới với đúng `targetPluginId` và `onBehalfOf` |
| Permission kết quả khác nhau giữa user và service | Hai principal có quyền khác nhau | Kiểm tra permission policy và loại caller |
| Token hết hạn trong job chạy dài | Token được tạo sớm và dùng lại | Tạo token ngay trước mỗi request |
| API bị gọi không xác thực | Route được mở bằng unauthenticated policy ngoài dự kiến | Rà soát `httpRouter.addAuthPolicy` và cấu hình backend |

### Quy trình chẩn đoán

1. Xác định request đến từ frontend user hay backend service.
2. Kiểm tra route có auth policy mặc định hay policy ngoại lệ.
3. Xác minh credentials được trích xuất bằng `httpAuth`.
4. Kiểm tra principal bằng `auth.isPrincipal`.
5. Nếu là user, gọi `userInfo` để kiểm tra User reference và ownership refs.
6. Nếu gọi plugin khác, kiểm tra `targetPluginId` và cách tạo token.
7. Kiểm tra permission policy ở plugin đích.
8. Đọc log an toàn; không ghi raw token hoặc secret vào log.

## 13. Bảo mật khi sử dụng ba service

- **Không parse token thủ công:** dùng `httpAuth.credentials` trong request handler.
- **Không tin identity từ client:** lấy User entity reference từ credentials và `userInfo`.
- **Không coi ownership là quyền tuyệt đối:** dùng permission framework hoặc business authorization.
- **Không chuyển tiếp service identity khi cần user identity:** giữ nguyên caller credentials qua `onBehalfOf`.
- **Không lưu token nội bộ:** tạo token ngay trước mỗi lời gọi plugin.
- **Không mở route công khai tùy tiện:** giữ auth policy mặc định, chỉ tạo ngoại lệ có lý do.
- **Không dùng `userInfo` cho service principal:** kiểm tra loại principal trước.
- **Không log credential:** chỉ log entity reference, plugin ID, request ID hoặc thông tin chẩn đoán không nhạy cảm.
- **Không vô hiệu hóa auth mặc định trong production:** cờ `backend.auth.dangerouslyDisableDefaultAuthPolicy` làm request chưa xác thực đi vào plugin và có thể khiến backend mất lớp bảo vệ quan trọng.

## 14. Bài tập thực hành

**Tình huống:** Plugin `service-insights` cung cấp endpoint `GET /api/service-insights/owned-components`. Endpoint cần lấy danh sách Component thuộc User hiện tại hoặc các Group mà User sở hữu, bằng cách gọi Catalog backend.

**Yêu cầu:**

1. Khai báo dependency `auth`, `httpAuth`, `userInfo` và `httpRouter`.
2. Dùng `httpAuth.credentials(req, { allow: ['user'] })` để chỉ nhận user principal.
3. Dùng `userInfo.getUserInfo` lấy `userEntityRef` và `ownershipEntityRefs`.
4. Tạo plugin request token cho `catalog` với `onBehalfOf` là credentials của user.
5. Gọi Catalog API bằng token vừa tạo và dùng ownership refs làm điều kiện truy vấn phù hợp.
6. Không trả token về frontend và không lưu token để tái sử dụng.
7. Kiểm tra request service principal bị từ chối ở endpoint chỉ dành cho user.
8. Giải thích vì sao ownership refs không thay thế permission policy.

**Tiêu chí hoàn thành:** Endpoint chỉ chấp nhận user credentials; trả về dữ liệu dựa trên User/Group ownership context; lời gọi tới Catalog giữ nguyên caller identity; token không bị lộ; permission ở Catalog vẫn được thực thi.

## 15. Checklist khi review backend plugin

- [ ] Plugin inject core service qua `coreServices`.
- [ ] `httpRouter` giữ auth policy mặc định cho endpoint cần bảo vệ.
- [ ] `httpAuth.credentials` chỉ được gọi khi handler cần xử lý credentials.
- [ ] Endpoint chỉ dành cho user có `allow: ['user']`.
- [ ] Endpoint hỗ trợ user/service phân nhánh bằng `auth.isPrincipal`.
- [ ] `userInfo` chỉ nhận user credentials.
- [ ] `userEntityRef` và `ownershipEntityRefs` được lấy từ service, không lấy từ client input.
- [ ] Authorization được kiểm tra riêng qua permission/business policy.
- [ ] Lời gọi plugin khác dùng đúng `onBehalfOf` và `targetPluginId`.
- [ ] Token được tạo ngay trước mỗi request và không lưu/tái sử dụng.
- [ ] Tác vụ nền dùng own service credentials.
- [ ] Không log token, không mở public route hoặc tắt auth policy ngoài ý muốn.

## 16. Ghi nhớ

`httpAuth` làm việc với credentials của HTTP request; `auth` xác thực và thao tác với token/credentials, bao gồm tạo token gọi backend plugin khác; `userInfo` cung cấp User entity reference và ownership refs khi caller là user. Hãy lấy credentials từ request, giữ đúng principal khi gọi plugin khác, kiểm tra loại principal trước khi dùng userInfo và luôn thực hiện authorization riêng. Đây là nền tảng để các plugin DEVOPS_BACKSTAGE truy cập Catalog, Software Templates và các API nội bộ theo đúng danh tính và quyền hạn.

## Tài liệu tham khảo

- [Backstage — Auth Service](https://backstage.io/docs/backend-system/core-services/auth/)
- [Backstage — Http Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
- [Backstage — User Info Service](https://backstage.io/docs/backend-system/core-services/user-info/)
- [Backstage — Http Router Service](https://backstage.io/docs/backend-system/core-services/http-router/)
- [Backstage — Service to Service Auth](https://backstage.io/docs/auth/service-to-service-auth/)
- [Backstage — Core Backend Services](https://backstage.io/docs/backend-system/core-services/)
- [Backstage — Backend Plugin Authentication Example](https://backstage.io/docs/plugins/backend-plugin/)
