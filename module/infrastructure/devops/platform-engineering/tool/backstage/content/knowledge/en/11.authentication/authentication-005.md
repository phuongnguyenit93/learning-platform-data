# Quản lý phiên đăng nhập, token và thông tin người dùng

## 1. Bức tranh xác thực trong Backstage

Trong module **DEVOPS_BACKSTAGE**, Backstage là developer portal kết nối Software Catalog, Software Templates, TechDocs và các công cụ DevOps. Người dùng cần đăng nhập để có danh tính thống nhất trong portal; plugin cần xác định ai đang gọi API; một số tính năng còn cần truy cập GitHub, GitLab hoặc dịch vụ bên ngoài thay mặt người dùng.

Backstage authentication giải quyết hai nhu cầu liên quan nhưng khác nhau:

1. **Sign-in và nhận diện người dùng:** xác thực với một Identity Provider (IdP), sau đó ánh xạ danh tính bên ngoài thành User identity trong Backstage.
2. **Delegated access:** cấp quyền để plugin truy cập tài nguyên của hệ thống bên ngoài theo danh tính hoặc sự đồng ý của người dùng.

Sau khi đăng nhập, Backstage tạo danh tính nội bộ để các frontend/backend plugin có thể sử dụng. Token và phiên đăng nhập giúp duy trì danh tính đó qua các request. Tuy nhiên, mỗi loại token có mục đích, chủ thể và vòng đời khác nhau; không nên dùng một token cho mọi luồng.

Trong bài học này, chúng ta sẽ làm rõ:

- OAuth/OIDC sign-in và cách Backstage ánh xạ user identity.
- Backstage identity, ownership references và User Info API.
- Session, cookie, refresh và logout.
- Các loại token: user token, provider access token, refresh token, service token và limited-access cookie.
- Frontend Identity API và backend Auth/HttpAuth/User Info services.
- Thu hồi session, quản lý thời hạn và bảo mật token.

## 2. Các lớp danh tính và thông tin người dùng

Một người dùng đi qua nhiều lớp thông tin:

| Lớp | Thành phần | Ví dụ |
| --- | --- | --- |
| Danh tính bên ngoài | Identity Provider | GitHub account, Microsoft Entra ID, Google Workspace, Okta |
| User identity trong Backstage | Entity reference | `user:default/jane-doe` |
| Ownership references | Các entity mà user đại diện hoặc sở hữu | `group:default/team-platform`, `group:default/security-reviewers` |
| User profile | Thông tin hiển thị | Tên, email, avatar |
| Session | Trạng thái đăng nhập được duy trì | OAuth provider session, refresh token session |
| Credentials | Bằng chứng xác thực cho một request | Backstage user token hoặc service token |

Backstage identity thường gồm hai thành phần chính:

- **User entity reference:** xác định người dùng trong Backstage, ví dụ `user:default/jane-doe`.
- **Ownership references:** danh sách EntityRef thể hiện các nhóm hoặc thực thể mà người dùng đại diện, ví dụ chính User và các Group trực tiếp mà User là thành viên.

Ví dụ Jane thuộc nhóm Platform Engineering:

~~~text
User identity:
  userEntityRef: user:default/jane-doe

Ownership references:
  - user:default/jane-doe
  - group:default/team-platform
  - group:default/security-reviewers
~~~

Ownership references có thể được dùng trong permission policy và các plugin để xác định tài sản nào thuộc phạm vi người dùng. Chúng không tự động cấp quyền trên GitHub, Kubernetes hoặc cloud; mỗi hệ thống đích vẫn có cơ chế authorization riêng.

### 2.1. User identity không nhất thiết đồng nhất với tài khoản IdP

IdP có thể định danh người dùng bằng subject hoặc object ID bất biến. Backstage dùng EntityRef riêng. Sign-in resolver chịu trách nhiệm ánh xạ identity bên ngoài sang identity trong Backstage.

Nên dùng một định danh ổn định như immutable subject/object ID hoặc annotation được tổ chức quản lý. Email và display name có thể thay đổi hoặc được cấp lại, vì vậy không nên dùng chúng làm khóa duy nhất nếu nguồn không bảo đảm tính xác thực và ổn định.

User entity được khuyến nghị tồn tại trong Software Catalog để lưu profile, membership và ownership. Tuy nhiên, Backstage vẫn cho phép custom resolver tạo identity mà không tra Catalog; khi đó tổ chức phải tự giới hạn người được phép đăng nhập và tự xác định ownership references.

## 3. OAuth/OIDC sign-in và luồng tạo phiên

Backstage hỗ trợ nhiều authentication providers như GitHub, GitLab, Google, Microsoft/Azure, Okta, Auth0 và các provider cộng đồng. Thông thường, tổ chức chọn một provider làm phương thức sign-in chính; những provider khác có thể chỉ dùng để cấp quyền truy cập tài nguyên bên ngoài.

Sign-in provider phải được cấu hình ở cả frontend và auth backend:

- Frontend hiển thị Sign-In Page hoặc gọi provider đã được cấu hình.
- Auth backend xử lý luồng OAuth/OIDC, callback, trao đổi authorization code và tạo Backstage identity.
- Sign-in resolver ánh xạ kết quả IdP thành User EntityRef và ownership references.

### 3.1. Luồng OAuth Authorization Code

Luồng popup thường diễn ra như sau:

~~~mermaid
sequenceDiagram
    participant U as Người dùng / Browser
    participant F as Backstage Frontend
    participant A as Auth Backend
    participant I as Identity Provider
    participant C as Software Catalog
    U->>F: Chọn Sign in
    F->>A: /api/auth/{provider}/start
    A->>I: Redirect tới authorization endpoint
    I-->>U: Đăng nhập và consent
    I->>A: Redirect callback /handler/frame
    A->>I: Đổi authorization code lấy token
    A->>C: Resolver tra User và membership (nếu cấu hình)
    C-->>A: User EntityRef và ownership
    A-->>F: Gửi kết quả qua postMessage
    F->>A: Refresh/session khi cần
    A-->>F: Backstage identity/token
~~~

Các endpoint auth backend thường có dạng:

| Endpoint | Vai trò |
| --- | --- |
| `/api/auth/{provider}/start` | Bắt đầu đăng nhập hoặc delegated authorization |
| `/api/auth/{provider}/handler/frame` | Nhận callback và trả kết quả về cửa sổ frontend |
| `/api/auth/{provider}/refresh` | Kiểm tra/khôi phục phiên và làm mới thông tin xác thực khi provider hỗ trợ |
| `/api/auth/{provider}/logout` | Kết thúc phiên của provider theo khả năng tích hợp |

Trong OAuth flow, auth backend tạo nonce và kiểm tra state/cookie để giảm nguy cơ login CSRF hoặc login bằng tài khoản do kẻ tấn công chọn. Callback được gửi về đúng origin frontend đã cấu hình; vì vậy `app.baseUrl` phải khớp origin người dùng truy cập.

### 3.2. Cấu hình sign-in provider

Ví dụ cấu hình GitHub:

~~~yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        sessionDuration: { hours: 24 }
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

Đây là ví dụ cấu trúc. `sessionDuration` là thời hạn phiên của GitHub provider; cú pháp duration được provider hỗ trợ. Resolver `userIdMatchingUserEntityAnnotation` dành cho GitHub provider và cần annotation `github.com/user-id` trong User entity, chứa GitHub numeric user ID bất biến. Các resolver khác nhau tùy auth provider; phải chọn resolver đúng với dữ liệu trả về và chính sách danh tính của tổ chức.

Ví dụ User entity tương ứng:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane-doe
  namespace: default
  annotations:
    github.com/user-id: '12345678'
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@acme.example
~~~

Một số nguyên tắc:

- Chỉ cấu hình một sign-in resolver cho mỗi provider, trừ khi tổ chức chủ động hỗ trợ nhiều phương thức đăng nhập.
- Nếu nhiều provider cùng cho một người đăng nhập, chúng phải ánh xạ về cùng một Backstage identity.
- Email resolver chỉ an toàn khi provider cung cấp email đã xác minh hoặc bất biến từ nguồn đáng tin cậy.
- Với resolver dùng local part của email làm User name, cần giới hạn `allowedDomains`.
- Không dùng Guest provider trong production; Guest khiến nhiều người chia sẻ cùng một danh tính.

## 4. Backstage user token và ownership claims

Sau khi sign-in thành công, Backstage phát hành một user token để nhận diện người dùng trong các request nội bộ. Token này là JWT được Backstage ký và backend xác minh.

Trong mô hình identity truyền thống:

| Claim | Ý nghĩa |
| --- | --- |
| `sub` | User EntityRef, ví dụ `user:default/jane-doe` |
| `ent` | Ownership EntityRefs; thường chứa User và Group membership |

Ví dụ payload minh họa:

~~~json
{
  "sub": "user:default/jane-doe",
  "ent": [
    "user:default/jane-doe",
    "group:default/team-platform"
  ]
}
~~~

Tuy nhiên, ở backend system mới, ownership references được lấy qua User Info API của auth backend thay vì phụ thuộc vào claim `ent` trong JWT. Từ Backstage 1.50, `auth.omitIdentityTokenOwnershipClaim` mặc định là `true`; do đó không nên viết plugin mới bằng cách giải mã JWT rồi đọc `ent`.

Hãy dùng frontend Identity API hoặc backend User Info Service để lấy danh tính và ownership. JWT là credential để xác thực request; không nên coi việc đọc payload token thủ công là API ổn định.

### 4.1. EntityRef phải đầy đủ

User identity và ownership references nên dùng EntityRef đầy đủ:

~~~text
user:default/jane-doe
group:default/team-platform
~~~

Tránh lưu dạng viết tắt như `jane-doe` hoặc `group:team-platform` ở ranh giới hệ thống, vì namespace mặc định có thể khác theo ngữ cảnh.

### 4.2. Ownership không phải danh sách mọi Group cha

Resolver mặc định có thể tính ownership từ User và các Group có quan hệ `MEMBER_OF` trực tiếp. Không nên mặc định tất cả Group cha trong cấu trúc tổ chức đều xuất hiện trong ownership references. Nếu permission policy cần membership bắc cầu, hãy thiết kế và kiểm thử quy tắc đó rõ ràng.

## 5. Các loại token trong Backstage

Không phải mọi token đều có cùng mục đích:

| Loại | Ai phát hành? | Dùng để làm gì? |
| --- | --- | --- |
| Backstage user token | Auth backend | Nhận diện người dùng khi gọi backend plugin của Backstage |
| OAuth access token của provider | GitHub, Google, GitLab hoặc IdP/resource provider | Truy cập API/tài nguyên bên ngoài theo quyền được cấp |
| Refresh token | OAuth provider hoặc Auth backend trong offline access flow | Xin access token mới mà không cần đăng nhập lại |
| Plugin-to-plugin token | Backstage Auth Service | Backend plugin gọi backend plugin khác với service/user principal |
| Limited-access cookie token | Backstage backend framework | Một số route đặc biệt cần quyền truy cập giới hạn, ví dụ static resource |

### 5.1. Backstage user token

Đây là token xác nhận user identity trong Backstage. Frontend dùng token này khi gọi backend plugin; backend xác minh token và tạo credentials object tương ứng.

Backstage user token không phải GitHub token, Kubernetes bearer token hay cloud access key. Không gửi nó tới API bên ngoài trừ khi hệ thống đích được thiết kế để tin cậy Backstage token.

### 5.2. OAuth access token cho dịch vụ bên ngoài

Khi plugin cần gọi GitHub API thay mặt người dùng, frontend có thể yêu cầu token ngắn hạn từ GitHub auth API. Các API như `githubAuthApiRef`, `gitlabAuthApiRef` hoặc SCM auth utility cung cấp abstraction phù hợp.

Ví dụ ý tưởng:

~~~ts
const token = await githubAuthApi.getAccessToken([
  'read:user',
]);

// Dùng token cho GitHub API đọc profile người dùng.
~~~

Đoạn code minh họa; scope và phương thức cụ thể phụ thuộc provider/API. Với thao tác repository, workflow hoặc organization, hãy chọn scope/permission tương ứng theo tài liệu GitHub và plugin đang dùng; không yêu cầu scope rộng hơn nhu cầu thực tế. Với thao tác cần bí mật hoặc quyền hệ thống, có thể chuyển request qua backend plugin để giữ credential ở server.

### 5.3. Refresh token

Refresh token dùng để xin access token mới mà không bắt người dùng đăng nhập lại. Nó có vòng đời dài hơn access token nên phải được bảo vệ chặt.

Trong OAuth provider flow của Backstage, nếu upstream provider hỗ trợ offline refresh, refresh token có thể được giữ trong HTTP-only cookie gắn với provider ở auth backend. Frontend gọi refresh endpoint để khôi phục phiên; không nên tự đọc cookie hoặc sao chép refresh token vào JavaScript storage.

### 5.4. Plugin-to-plugin service token

Backend plugin gọi backend plugin khác bằng Auth Service. Token được tạo theo target plugin và có thể đại diện cho chính service hoặc user ban đầu.

Ví dụ:

~~~ts
const credentials = await httpAuth.credentials(req);

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: credentials,
  targetPluginId: 'catalog',
});

// Gửi token ngay trong request tới Catalog backend.
~~~

Nếu request được khởi tạo bởi chính plugin (không có người dùng ở request gốc), dùng `auth.getOwnServiceCredentials()` làm `onBehalfOf`. Không lưu và tái sử dụng token plugin-to-plugin; hãy tạo token ngay trước request để tránh dùng token hết hạn hoặc sai principal.

### 5.5. Limited-access cookie

Một số route cần cho phép browser truy cập tài nguyên tĩnh bằng credential có quyền giới hạn. Đây là trường hợp đặc biệt, ví dụ một số luồng phục vụ TechDocs. Plugin thông thường không nên tự phát hoặc xử lý cookie loại này; hãy dùng cơ chế HTTP Auth và route policy của backend framework.

## 6. Quản lý session và refresh

Session là trạng thái cho phép người dùng tiếp tục làm việc mà không phải thực hiện lại toàn bộ OAuth flow cho mỗi request. Trong Backstage, session có thể được duy trì thông qua cookie/refresh mechanism của provider; access token được cấp lại khi cần.

### 6.1. Session persistence trong trình duyệt

Sau khi đăng nhập, frontend có thể gọi:

~~~http
GET /api/auth/github/refresh
~~~

Auth backend kiểm tra cookie/session của provider và trả thông tin xác thực nếu phiên còn hợp lệ. Nếu trang reload mà người dùng bị sign out, hãy kiểm tra request `/refresh` trong Network panel:

- Cookie có được gửi tới backend không?
- Domain, path, Secure và SameSite có phù hợp không?
- Frontend và backend có cùng origin/cấu hình CORS mong muốn không?
- Provider có refresh token và còn quyền refresh không?
- Auth backend có log lỗi khi xác minh session hoặc đổi token không?

Không phải mọi provider đều hỗ trợ refresh giống nhau. Có provider duy trì session qua cookie, có provider cần người dùng đăng nhập lại khi access token hết hạn hoặc consent bị thu hồi.

### 6.2. Session API ở frontend

Với auth provider có persistent session, `SessionApi` cung cấp các thao tác:

| Method | Vai trò |
| --- | --- |
| `sessionState$()` | Theo dõi trạng thái session qua Observable |
| `signIn()` | Bắt đầu đăng nhập |
| `signOut()` | Kết thúc session của provider; có thể reload trang |

Không phải provider nào cũng có persistent session API. Plugin nên dùng API abstraction được provider hỗ trợ thay vì tự gọi trực tiếp endpoint auth nội bộ.

### 6.3. Offline access cho CLI và MCP clients

Backstage có cơ chế refresh token riêng cho client đăng nhập qua OAuth flow của auth backend, ví dụ Backstage CLI hoặc MCP client. Client có thể yêu cầu scope `offline_access`; refresh token được lưu trong database của auth backend và gắn với một offline session.

Tính năng này hiện được tài liệu hóa dưới cấu hình experimental và tắt mặc định:

~~~yaml
auth:
  experimentalRefreshToken:
    enabled: true
~~~

Các giá trị mặc định trong tài liệu hiện hành:

| Cấu hình | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `tokenLifetime` | 30 ngày | Thời gian refresh token có hiệu lực nếu không được sử dụng; mỗi lần dùng sẽ rotate token |
| `maxRotationLifetime` | 1 năm | Tuổi thọ tối đa của session dù refresh liên tục |
| `maxTokensPerUser` | 20 | Số session tối đa mỗi user; khi vượt giới hạn, session ít dùng gần đây nhất bị loại |
| `dangerouslyDisableCatalogPresenceCheck` | `false` | Có kiểm tra User còn tồn tại trong Catalog khi refresh hay không |

Đây là cấu hình experimental; cần kiểm tra tài liệu và phiên bản Backstage thực tế trước khi bật cho production. Không nên bật offline access chỉ vì muốn giữ phiên trình duyệt lâu hơn; hai cơ chế session này phục vụ các client/luồng khác nhau.

### 6.4. Thu hồi session

Client có thể thu hồi refresh token của chính nó qua endpoint:

~~~http
POST /api/auth/v1/revoke
~~~

Endpoint cần xác định client bằng `client_id`. Với client đăng ký động, có thể cần xác thực thêm bằng client secret.

Một backend service được phép có thể thu hồi tất cả offline sessions của một User:

~~~http
POST /api/auth/v1/offline-sessions/revoke
Content-Type: application/json

{
  "userEntityRef": "user:default/jane-doe"
}
~~~

Endpoint này chỉ chấp nhận service credentials; không cho người dùng tự gọi trực tiếp. Service gọi endpoint phải kiểm tra quyền của người yêu cầu, ví dụ chỉ cho admin thực hiện.

Thu hồi session ngăn client xin token mới. Những access token đã phát hành trước đó vẫn hợp lệ tới khi hết hạn; có thể giảm thời gian hiệu lực bằng `auth.backstageTokenExpiration`.

## 7. Logout và tự động kết thúc phiên

Logout ở Backstage có thể gồm:

1. Frontend gọi `IdentityApi.signOut()` hoặc `SessionApi.signOut()`.
2. Auth provider xử lý endpoint logout và xóa session/cookie của provider nếu hỗ trợ.
3. Frontend loại bỏ identity hiện tại và quay lại Sign-In Page.
4. Nếu IdP còn session riêng, lần đăng nhập sau có thể tự động đăng nhập lại mà không hỏi mật khẩu.

Vì vậy, **Backstage logout không nhất thiết là IdP global logout**. Nếu tổ chức cần single logout trên nhiều ứng dụng, phải cấu hình cơ chế logout tương ứng ở IdP/OIDC/SAML và kiểm thử end-to-end.

### 7.1. Auto Logout khi không hoạt động

Backstage có component `AutoLogout` để kết thúc phiên sau một khoảng thời gian người dùng không tương tác. Ví dụ:

~~~tsx
import { AutoLogout } from '@backstage/core-components';

export default app.createRoot(
  <>
    <AutoLogout
      idleTimeoutMinutes={30}
      promptBeforeIdleSeconds={60}
    />
    <AppRouter>
      <Root>{routes}</Root>
    </AppRouter>
  </>,
);
~~~

Có thể cấu hình bằng app-config:

~~~yaml
auth:
  autologout:
    enabled: true
    idleTimeoutMinutes: 30
    promptBeforeIdleSeconds: 60
    logoutIfDisconnected: true
~~~

Auto Logout theo dõi hoạt động như mouse movement, click, key press và touch. Khi hết idle timeout, component kết thúc phiên và điều hướng người dùng tới trang đăng nhập. Cấu hình trong app-config có ưu tiên cao hơn props của component. Hãy chọn thời gian phù hợp chính sách tổ chức và trải nghiệm người dùng, đặc biệt với thiết bị dùng chung.

## 8. Frontend: đọc identity và gọi backend an toàn

Frontend plugin có thể dùng `IdentityApi` qua `identityApiRef` để lấy thông tin user:

~~~tsx
import {
  identityApiRef,
  useApi,
} from '@backstage/core-plugin-api';

function CurrentUserPanel() {
  const identityApi = useApi(identityApiRef);

  const loadIdentity = async () => {
    const identity = await identityApi.getBackstageIdentity();
    const profile = await identityApi.getProfileInfo();

    return {
      userEntityRef: identity.userEntityRef,
      ownershipEntityRefs: identity.ownershipEntityRefs,
      displayName: profile.displayName,
      email: profile.email,
    };
  };

  return null;
}
~~~

Các method chính:

| Method | Kết quả |
| --- | --- |
| `getBackstageIdentity()` | User EntityRef và ownership references trong Backstage |
| `getProfileInfo()` | Profile nhẹ của người dùng |
| `getCredentials()` | Token chứng minh identity của user; có thể `undefined` với demo/mock identity |
| `signOut()` | Đăng xuất người dùng hiện tại |

Ví dụ trên minh họa cách gọi API trong plugin; trong UI thật, hãy quản lý loading/error state và tránh gọi lặp lại mỗi lần render.

### 8.1. Ưu tiên FetchApi khi gọi backend plugin

Khi frontend gọi Catalog hoặc backend plugin của Backstage, nên dùng `fetchApiRef`. FetchApi tự thêm Backstage token phù hợp vào request:

~~~tsx
import {
  fetchApiRef,
  useApi,
} from '@backstage/core-plugin-api';

function useCatalogRequest() {
  const fetchApi = useApi(fetchApiRef);

  const loadEntities = async (backendBaseUrl: string) => {
    const response = await fetchApi.fetch(
      `${backendBaseUrl}/api/catalog/entities`,
    );

    if (!response.ok) {
      throw new Error(`Catalog request failed: ${response.status}`);
    }

    return response.json();
  };

  return { loadEntities };
}
~~~

Điều này giảm việc plugin tự lấy token, tự gắn Authorization header và tự xử lý các chi tiết auth. Chỉ dùng `getCredentials()` khi thật sự cần truyền token cho một API hoặc thư viện không tích hợp FetchApi.

### 8.2. Truy cập tài nguyên bên thứ ba

Nếu plugin cần truy cập GitHub API, dùng GitHub auth API để lấy OAuth access token theo scope tối thiểu. Nếu thao tác đòi hỏi secret đặc quyền hoặc phải thực thi từ server, đưa request qua backend plugin và lưu credential ở secret manager/config backend.

Không gửi Backstage identity token tới GitHub, GitLab hoặc Kubernetes như thể nó là access token của các hệ thống đó. Cũng không lưu token tùy tiện trong localStorage, URL query string, log hoặc analytics event.

## 9. Backend: Auth, HttpAuth và User Info services

Trong backend system mới, các core services được dùng để xử lý credential và danh tính:

| Service | Trách nhiệm |
| --- | --- |
| `coreServices.auth` | Xác minh token, tạo credentials object, tạo token cho plugin/service khác |
| `coreServices.httpAuth` | Trích xuất và kiểm tra credentials từ HTTP request/response |
| `coreServices.userInfo` | Lấy User EntityRef và ownership references từ user credentials |

`coreServices.identity` và `coreServices.tokenManager` là các service cũ/deprecated trong backend system mới; plugin mới nên dùng Auth, HttpAuth và User Info services.

### 9.1. Lấy user identity trong backend plugin

Ví dụ backend plugin chỉ cho phép user principal gọi endpoint `/me`:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';

export default createBackendPlugin({
  pluginId: 'account-info',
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

        router.get('/me', async (req, res) => {
          const credentials = await httpAuth.credentials(req, {
            allow: ['user'],
          });

          const user = await userInfo.getUserInfo(credentials);

          res.json({
            userEntityRef: user.userEntityRef,
            ownershipEntityRefs: user.ownershipEntityRefs,
          });
        });

        httpRouter.use(router);
      },
    });
  },
});
~~~

Ở ví dụ:

1. `httpAuth.credentials(req, { allow: ['user'] })` chỉ chấp nhận request có user principal.
2. `userInfo.getUserInfo(credentials)` trả về `userEntityRef` và `ownershipEntityRefs`.
3. Plugin trả thông tin cần thiết cho client, không cần tự giải mã JWT.

Nếu endpoint chấp nhận cả user và service principal, hãy lấy credentials theo chính sách phù hợp rồi kiểm tra `auth.isPrincipal(credentials, 'user')` trước khi gọi User Info Service. User Info Service không xử lý service principal.

### 9.2. Xác minh request credentials

Phần lớn plugin không cần thao tác trực tiếp với raw token. Backend framework áp dụng auth policy cho route trước khi code handler được gọi; khi handler cần biết principal là ai, dùng `httpAuth.credentials(req)`.

Ví dụ chỉ cho user:

~~~ts
const credentials = await httpAuth.credentials(req, {
  allow: ['user'],
});
~~~

Mặc định, HttpAuth chấp nhận user và service credentials, trừ limited-access credentials. Chỉ bật `allowLimitedAccess: true` khi route được thiết kế rõ ràng để nhận cookie có quyền giới hạn.

### 9.3. Tạo token gọi plugin khác

Khi một backend plugin gọi Catalog thay mặt user ban đầu:

~~~ts
const credentials = await httpAuth.credentials(req);

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: credentials,
  targetPluginId: 'catalog',
});

const response = await fetch(
  `${catalogBaseUrl}/entities`,
  {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  },
);
~~~

Nếu tác vụ do plugin tự khởi tạo, không có user request ban đầu:

~~~ts
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: await auth.getOwnServiceCredentials(),
  targetPluginId: 'catalog',
});
~~~

Token được tạo theo target plugin và principal. Không cache token rồi dùng lại lâu dài; hãy tạo ngay trước khi gọi. Với luồng on-behalf-of, giữ nguyên credentials ban đầu để permission và danh tính được truyền đúng qua chuỗi request.

## 10. Session, token và dữ liệu người dùng trong quy trình DEVOPS_BACKSTAGE

Một ví dụ thực tế:

1. Jane mở Backstage và đăng nhập bằng GitHub Enterprise hoặc OIDC provider của công ty.
2. Auth backend xác thực với IdP, sau đó resolver ánh xạ tài khoản thành `user:default/jane-doe`.
3. Resolver tính ownership references từ User và membership trong Catalog.
4. Backstage cấp user token để frontend gọi Catalog, Scaffolder và plugin nội bộ.
5. Khi frontend gọi GitHub API, GitHub auth API cung cấp OAuth access token có scope phù hợp.
6. Khi backend plugin gọi Catalog, Auth Service tạo service/plugin token đúng target.
7. Khi Jane logout, frontend gọi signOut và auth provider kết thúc session theo khả năng hỗ trợ.
8. Nếu Jane rời tổ chức, IdP khóa tài khoản; các session cần được revoke, credential ngoài Backstage bị thu hồi và Catalog cập nhật User/Group.

~~~mermaid
flowchart TD
    USER["Jane / Browser"]
    IDP["GitHub Enterprise / OIDC"]
    AUTH["Backstage Auth Backend"]
    RES["Sign-in resolver"]
    CAT["Software Catalog<br/>User + Group"]
    FRONT["Frontend IdentityApi<br/>FetchApi"]
    PLUGIN["Backend plugin"]
    SVC["Auth / HttpAuth / UserInfo"]
    EXT["GitHub API / CI / Kubernetes"]
    USER --> IDP --> AUTH --> RES
    RES <--> CAT
    AUTH --> FRONT
    FRONT --> PLUGIN
    PLUGIN --> SVC
    FRONT --> EXT
    SVC --> CAT
~~~

Sơ đồ cho thấy các token khác nhau được sử dụng ở các ranh giới khác nhau. Ví dụ, token user của Backstage được dùng cho request nội bộ; token OAuth GitHub dùng cho GitHub API; service token dùng cho giao tiếp plugin-to-plugin.

## 11. Bảo mật phiên và token

### 11.1. Bảo vệ secret và token

- Lưu OAuth client secret, private key và provider credentials trong secret manager hoặc biến môi trường được quản lý.
- Không commit token vào `app-config.yaml`, repository hoặc Software Template.
- Không log Authorization header, cookie, refresh token, raw auth response hoặc toàn bộ JWT.
- Không truyền token qua URL query string; URL có thể xuất hiện trong browser history, proxy log và analytics.
- Dùng HTTPS cho frontend/backend và endpoint IdP.
- Giới hạn OAuth scopes theo nguyên tắc least privilege.
- Không tự lưu token vào localStorage hoặc IndexedDB nếu Backstage đã cung cấp API quản lý credential.
- Với cookie, giữ cấu hình domain/path/Secure/HttpOnly/SameSite phù hợp với origin và kiến trúc reverse proxy.

### 11.2. Bảo vệ resolver và identity mapping

Sign-in resolver là một phần của ranh giới bảo mật. Resolver yếu có thể ánh xạ nhầm tài khoản bên ngoài vào User nội bộ hoặc cho phép người ngoài tổ chức đăng nhập.

- Chỉ cho phép một resolver đáng tin cậy cho mỗi provider nếu không có nhu cầu đặc biệt.
- Dùng immutable ID hoặc annotation đã được kiểm soát.
- Nếu dùng email, phải xác minh email là authoritative và thuộc domain được phép.
- Không bật sign-in không cần User Catalog nếu chưa có allow-list hoặc kiểm tra membership thay thế.
- Nếu nhiều provider cùng cho đăng nhập, đảm bảo cùng một người luôn nhận cùng Backstage identity.

### 11.3. Giữ auth policy mặc định của backend

Backend system mới có auth policy mặc định để xác minh request giữa các plugin. Không bật:

~~~yaml
backend:
  auth:
    dangerouslyDisableDefaultAuthPolicy: true
~~~

trừ trường hợp đặc biệt đã đánh giá rủi ro và có lớp bảo vệ ingress phù hợp. Cấu hình này làm suy yếu hoặc tắt việc phát hành/xác minh token giữa các backend plugin, khiến endpoint có thể bị gọi mà không có xác thực cần thiết.

### 11.4. Session expiration và revocation

Khi người dùng nghỉ việc hoặc credential bị lộ:

1. Disable tài khoản ở IdP.
2. Thu hồi refresh token/session của provider.
3. Thu hồi offline sessions của Backstage nếu tính năng đó được bật.
4. Rút quyền và credential ở Git, CI/CD, cloud, Kubernetes và secret manager.
5. Giảm thời hạn Backstage token nếu cần để giới hạn khoảng thời gian token đã phát hành còn hiệu lực.
6. Kiểm tra các phiên còn hoạt động và audit event sau revocation.

Thu hồi refresh session không tự làm mọi access token đã cấp biến mất ngay lập tức; token đang tồn tại có thể hợp lệ đến khi hết hạn. Vì vậy, thời hạn token và quy trình incident response phải được thiết kế đồng bộ.

## 12. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Sign-in báo provider chưa hỗ trợ sign-in | Provider chỉ được cấu hình cho delegated access | Kiểm tra `signIn.resolvers` và frontend SignInPage |
| Provider bị misconfigured | Thiếu client ID/secret, sai environment hoặc URL | Kiểm tra config, environment variables và backend logs |
| Origin không được phép | `app.baseUrl` không khớp origin trình duyệt | Kiểm tra địa chỉ trên browser và cấu hình auth |
| Báo User not found | Resolver yêu cầu User entity nhưng Catalog chưa có bản ghi phù hợp | Kiểm tra EntityRef, annotation và Catalog ingestion |
| Reload trang bị sign out | Refresh endpoint lỗi hoặc cookie không được gửi | Network panel, lọc `/api/auth/{provider}/refresh` |
| Token hết hạn khi gọi backend | Client dùng token cũ hoặc không dùng FetchApi | Dùng FetchApi hoặc lấy credentials mới |
| Backend plugin từ chối service token | Sai target plugin ID, principal hoặc token hết hạn | Kiểm tra `getPluginRequestToken` và request target |
| User Info không hoạt động | Credentials là service principal hoặc không phải user principal | Kiểm tra `httpAuth.credentials` và `auth.isPrincipal` |
| User vẫn có ownership cũ | Membership Catalog chưa cập nhật hoặc identity chưa refresh | Kiểm tra User/Group relations và session refresh |
| Logout xong tự đăng nhập lại | IdP còn session SSO riêng | Kiểm tra logout flow của IdP và Backstage provider |
| Session bị thu hồi nhưng request vẫn chạy | Access token đã phát hành chưa hết hạn | Kiểm tra token expiration và policy ở backend |

### 12.1. Kiểm tra refresh

Nếu reload trang khiến người dùng bị đăng xuất:

1. Mở Developer Tools → Network.
2. Lọc request có `/refresh`.
3. Tìm request tới `{backend.baseUrl}/api/auth/{provider}/refresh`.
4. Kiểm tra status code, response và cookie request/response.
5. Xem backend logs để xác định provider, refresh token hoặc origin bị lỗi.

Có thể có nhiều request refresh khi frontend kiểm tra các provider khác nhau. Tập trung vào provider dùng cho sign-in chính.

### 12.2. Kiểm tra identity và token

Nếu sign-in thành công nhưng plugin không nhận đúng user:

- Kiểm tra resolver đang dùng và kết quả User EntityRef.
- Kiểm tra ownership references trong User Info API.
- Xác nhận User/Group entity và quan hệ membership đã được Catalog xử lý.
- Kiểm tra plugin có dùng Auth/HttpAuth/UserInfo services hay đang dựa vào service cũ.
- Không debug bằng cách log raw token hoặc cookie; chỉ ghi thông tin principal đã được xác thực ở mức cần thiết.

## 13. Checklist triển khai authentication cho DEVOPS_BACKSTAGE

### Trước production

- [ ] Chọn IdP/provider phù hợp với chính sách tổ chức.
- [ ] Cấu hình auth backend và Sign-In Page ở frontend.
- [ ] Chọn một sign-in resolver ổn định, ánh xạ đúng User EntityRef.
- [ ] Đồng bộ User/Group vào Catalog nếu resolver và ownership cần dữ liệu này.
- [ ] Xác minh profile email/subject và annotation identity.
- [ ] Cấu hình secret qua secret manager/environment.
- [ ] Bảo đảm `app.baseUrl`, `backend.baseUrl`, CORS và origin khớp.
- [ ] Dùng FetchApi cho frontend gọi backend.
- [ ] Dùng Auth/HttpAuth/UserInfo services trong backend plugin.
- [ ] Giữ default backend auth policy.
- [ ] Thiết lập session lifetime, logout và auto logout theo yêu cầu bảo mật.
- [ ] Xác định cách revoke session khi user nghỉ việc hoặc credential bị lộ.
- [ ] Kiểm tra log/audit không chứa token hoặc secret.

### Kiểm thử vận hành

- Đăng nhập bằng tài khoản hợp lệ.
- Từ chối tài khoản không thuộc tổ chức hoặc không có User mapping hợp lệ.
- Reload trang và xác minh refresh session.
- Gọi Catalog API qua FetchApi.
- Kiểm tra User Info và ownership references.
- Logout và xác minh session bị kết thúc.
- Thử token hết hạn hoặc bị revoke.
- Kiểm tra permission sau khi membership thay đổi.
- Thực hiện offboarding test và xác minh các hệ thống đích đã thu hồi quyền.

## 14. Bài thực hành định hướng

Hãy thiết kế authentication cho một Backstage portal của tổ chức Acme:

1. Dùng GitHub Enterprise hoặc OIDC provider của công ty làm sign-in chính.
2. Cấu hình frontend Sign-In Page và auth backend provider.
3. Chọn sign-in resolver ánh xạ external identity sang `user:default/<name>` bằng immutable identifier.
4. Đồng bộ User/Group từ nguồn tổ chức để ownership references được tính đúng.
5. Viết một frontend component đọc `IdentityApi` và hiển thị user profile.
6. Dùng `FetchApi` gọi Catalog API, xác minh Backstage token được thêm tự động.
7. Viết backend endpoint `/me` sử dụng `httpAuth.credentials` và `userInfo.getUserInfo`.
8. Thực hiện một request plugin-to-plugin bằng `auth.getPluginRequestToken` với target là Catalog.
9. Bật auto logout theo idle timeout 30 phút.
10. Nếu bật offline access cho CLI/MCP, cấu hình session lifetime và thử revoke một session.
11. Mô phỏng nhân viên nghỉ việc: disable ở IdP, revoke session, cập nhật Catalog membership và kiểm tra token cũ.

**Kết quả mong đợi:** người học phân biệt được session, Backstage user token, OAuth access token và service token; biết lấy identity ở frontend/backend bằng API chính thức; hiểu refresh/logout/revocation và thiết kế quy trình bảo vệ danh tính, phiên đăng nhập và quyền truy cập trong DEVOPS_BACKSTAGE.

## Tài liệu tham khảo

- [Backstage – Authentication in Backstage](https://backstage.io/docs/auth/)
- [Backstage – Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/)
- [Backstage – OAuth and OpenID Connect](https://backstage.io/docs/auth/oauth/)
- [Backstage – Offline Access](https://backstage.io/docs/auth/offline-access/)
- [Backstage – Auto Logout](https://backstage.io/docs/auth/autologout/)
- [Backstage – Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/)
- [Backstage – Auth Service](https://backstage.io/docs/backend-system/core-services/auth/)
- [Backstage – Http Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
- [Backstage – User Info Service](https://backstage.io/docs/backend-system/core-services/user-info/)
- [Backstage – Service to Service Auth](https://backstage.io/docs/auth/service-to-service-auth/)
- [Backstage – IdentityApi reference](https://backstage.io/api/stable/types/_backstage_core-plugin-api.index.IdentityApi.html)
- [Backstage – SessionApi reference](https://backstage.io/api/next/types/_backstage_frontend-plugin-api.index.SessionApi.html)
