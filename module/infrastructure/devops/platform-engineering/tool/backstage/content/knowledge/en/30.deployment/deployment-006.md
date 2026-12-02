# Cấu hình auth provider thật và callback theo domain triển khai

## Mục tiêu học tập

Sau bài học thuộc chương **Triển khai** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Phân biệt đăng nhập vào Backstage với việc ủy quyền truy cập dịch vụ bên thứ ba.
2. Chọn auth provider phù hợp với hệ thống định danh của tổ chức, ví dụ GitHub, Google, Okta hoặc identity proxy.
3. Tạo OAuth/OIDC application với đúng Homepage URL, JavaScript origin, redirect URI và sign-out URI.
4. Cài đặt provider module vào Auth backend và cấu hình SignInPage ở frontend.
5. Thiết lập sign-in resolver để ánh xạ identity bên ngoài sang User entity trong Software Catalog.
6. Cấu hình client ID, client secret, environment và session cho môi trường production.
7. Phân biệt app.baseUrl, backend.baseUrl, backend.listen và callback URL.
8. Cấu hình callback theo domain public khi Backstage chạy sau ingress, reverse proxy hoặc dùng frontend/backend domain riêng.
9. Kiểm tra TLS, CORS, cookie, origin và route forwarding trong luồng OAuth.
10. Xác minh đăng nhập end-to-end, xử lý lỗi redirect_uri_mismatch, origin mismatch và User not found.
11. Bảo vệ credential, resolver, provider scope và production sign-in policy.
12. Lập checklist thay domain, rotate secret và vận hành auth provider trong DEVOPS_BACKSTAGE.

## 1. Vì sao cần cấu hình auth provider thật?

Backstage thường bắt đầu bằng guest sign-in để developer có thể chạy portal trên máy cá nhân. Guest provider gán mọi người dùng vào cùng một identity. Cách này hữu ích khi học hoặc kiểm tra giao diện, nhưng không phù hợp với production vì hệ thống không biết chính xác ai đang đăng nhập.

Khi triển khai DEVOPS_BACKSTAGE cho tổ chức, cần kết nối Backstage với hệ thống định danh thật:

- GitHub hoặc GitHub Enterprise OAuth cho tổ chức quản lý tài khoản trên GitHub.
- Google OAuth cho tổ chức dùng Google Workspace.
- Okta hoặc một nhà cung cấp OpenID Connect (OIDC) cho corporate identity.
- Microsoft Entra ID, GitLab hoặc các provider được Backstage hỗ trợ.
- AWS ALB, Google IAP hoặc Cloudflare Access nếu tổ chức xác thực người dùng ở identity-aware proxy.

Cấu hình provider cần khớp với domain triển khai. Một ứng dụng chạy ở localhost có thể dùng callback localhost; khi deploy sau HTTPS ingress, Identity Provider phải chuyển trình duyệt về callback public của Auth backend. Nếu URL đăng ký không khớp với URL mà Backstage sử dụng, provider sẽ từ chối OAuth flow.

Một cấu hình hoàn chỉnh có ba phần:

1. Provider application trên hệ thống định danh: client ID, client secret, allowed origin và redirect URI.
2. Backstage Auth backend: provider module, cấu hình credentials, callback endpoint và sign-in resolver.
3. Backstage frontend: SignInPage hiển thị phương thức đăng nhập và gửi kết quả tới ứng dụng.

Thiếu một trong ba phần có thể khiến provider đã được tạo nhưng người dùng vẫn không đăng nhập được.

## 2. Phân biệt sign-in và access delegation

Backstage auth hỗ trợ hai mục đích khác nhau.

| Mục đích | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Sign-in | Xác định người đang sử dụng Backstage và tạo Backstage user identity | Nhân viên đăng nhập portal bằng GitHub hoặc Okta |
| Access delegation | Cho phép plugin gọi dịch vụ bên thứ ba thay mặt người dùng | Plugin CI/CD dùng GitHub token để xem workflow hoặc yêu cầu chạy lại build |

Một provider có thể được cấu hình để phục vụ access delegation mà chưa được phép sign-in. Muốn dùng provider làm phương thức đăng nhập, cần khai báo sign-in resolver ở backend và thêm provider vào SignInPage ở frontend.

Một tổ chức có thể cài nhiều provider cho các plugin khác nhau, nhưng thường chỉ cần một provider chính để sign-in. Nếu cho phép cùng một người đăng nhập bằng nhiều provider, các resolver phải ánh xạ họ về cùng một Backstage user identity. Nếu không, một người có thể nhận nhiều identity hoặc quyền sở hữu không nhất quán.

### 2.1. Luồng OAuth tổng quát

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as Backstage Frontend
    participant A as Auth Backend
    participant I as Identity Provider
    participant C as Software Catalog

    B->>F: Mở portal và chọn Sign in
    F->>A: GET /api/auth/github/start
    A->>I: Redirect tới OAuth authorize
    I->>B: Hiển thị trang đăng nhập và consent
    B->>I: Người dùng xác thực
    I->>A: Redirect về /api/auth/github/handler/frame
    A->>I: Đổi authorization code lấy token
    A->>C: Sign-in resolver tìm User entity
    C-->>A: User entity và ownership
    A-->>F: Trả auth response qua popup
    F-->>B: Hoàn tất đăng nhập vào Backstage
~~~

Các endpoint thường gặp của một provider:

| Endpoint | Vai trò |
| --- | --- |
| /api/auth/{provider}/start | Bắt đầu luồng xác thực và redirect tới Identity Provider |
| /api/auth/{provider}/handler/frame | Nhận callback OAuth và hoàn tất xử lý trong popup |
| /api/auth/{provider}/refresh | Làm mới session/token khi provider hỗ trợ |
| /api/auth/{provider}/logout | Kết thúc session của provider khi được hỗ trợ |

Callback thường là endpoint handler/frame. Đây là địa chỉ mà Identity Provider gọi lại sau khi người dùng hoàn tất đăng nhập. Nó thuộc Auth backend, không phải trang chủ frontend.

## 3. Hiểu đúng các URL của Backstage

Bốn cấu hình thường bị nhầm khi deploy là app.baseUrl, backend.baseUrl, backend.listen và callback URL.

| Giá trị | Ý nghĩa | Ví dụ production |
| --- | --- | --- |
| app.baseUrl | URL public của frontend mà người dùng thấy trên browser | https://backstage.example.com |
| backend.baseUrl | URL public mà frontend dùng để gọi backend | https://backstage.example.com |
| backend.listen | Địa chỉ và port mà backend process bind bên trong container/host | 0.0.0.0:7007 |
| OAuth callback URL | URL public của Auth backend để Identity Provider redirect về | https://backstage.example.com/api/auth/github/handler/frame |

### 3.1. app.baseUrl

app.baseUrl phải khớp origin người dùng nhìn thấy trên thanh địa chỉ trình duyệt, bao gồm scheme và hostname, cùng port nếu có.

Ví dụ:

~~~yaml
app:
  baseUrl: https://backstage.example.com
~~~

Nếu người dùng mở portal bằng https://portal.example.com nhưng app.baseUrl lại đặt thành http://backstage.internal:3000, Auth backend có thể từ chối origin khi hoàn tất sign-in.

Không đặt app.baseUrl thành Kubernetes service name, Docker hostname hoặc địa chỉ localhost trong production.

### 3.2. backend.baseUrl

backend.baseUrl là URL mà frontend dùng để truy cập Backstage backend. Với triển khai cùng domain, nó thường giống app.baseUrl vì reverse proxy nhận request public rồi route các path API về backend.

~~~yaml
backend:
  baseUrl: https://backstage.example.com
~~~

Nếu frontend và backend được public qua hai domain khác nhau, backend.baseUrl phải là domain backend mà browser truy cập được. Không dùng internal service DNS làm backend.baseUrl nếu browser không thể phân giải hoặc kết nối tới địa chỉ đó.

### 3.3. backend.listen

backend.listen điều khiển nơi backend process lắng nghe. Giá trị này có thể là địa chỉ nội bộ trong container:

~~~yaml
backend:
  listen:
    host: 0.0.0.0
    port: 7007
~~~

backend.listen không phải callback URL. Một backend có thể listen trên 0.0.0.0:7007 nhưng được reverse proxy public qua https://backstage.example.com.

### 3.4. Callback URL

Với GitHub provider, callback mặc định thường có dạng:

~~~text
https://BACKEND_PUBLIC_DOMAIN/api/auth/github/handler/frame
~~~

Nếu Auth backend được public tại https://backstage.example.com, callback tương ứng là:

~~~text
https://backstage.example.com/api/auth/github/handler/frame
~~~

Callback cần thỏa mãn:

- Có scheme HTTPS trong production.
- Có đúng hostname public mà Identity Provider có thể truy cập.
- Có đúng provider ID trong path, ví dụ github, google hoặc okta.
- Có đúng path /api/auth/{provider}/handler/frame.
- Không bị reverse proxy rewrite hoặc strip path sai.
- Được khai báo chính xác trong OAuth/OIDC application.

Không đăng ký callback bằng localhost, hostname nội bộ, IP private hoặc HTTP nếu portal production chạy bằng HTTPS.

## 4. Chọn topology domain khi triển khai

Có hai topology phổ biến. Hãy quyết định topology trước khi tạo OAuth application để tránh thay callback sau khi đã phát hành.

### 4.1. Frontend và backend cùng public domain

Đây là cấu hình đơn giản thường được khuyến nghị:

~~~text
Browser
  |
  | https://backstage.example.com
  v
Ingress / Reverse Proxy
  |-- /          -> Frontend
  |-- /api/*     -> Backstage Backend
                       |
                       | /api/auth/github/handler/frame
                       v
                 Auth Backend
~~~

Cấu hình:

~~~yaml
app:
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com
  listen:
    host: 0.0.0.0
    port: 7007
~~~

GitHub OAuth App:

~~~text
Homepage URL:
https://backstage.example.com

Authorization callback URL:
https://backstage.example.com/api/auth/github/handler/frame
~~~

Trong topology này, browser và API dùng cùng origin. Reverse proxy phải route /api/* về backend và route phần còn lại tới frontend. Callback public vẫn đi qua reverse proxy nhưng cuối cùng phải tới Auth backend.

### 4.2. Frontend và backend dùng domain riêng

Một số tổ chức public frontend và backend qua hai subdomain:

~~~text
Browser
  |
  | https://portal.example.com
  v
Frontend
  |
  | API calls
  v
https://portal-api.example.com
  |
  v
Auth Backend
~~~

Cấu hình:

~~~yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal-api.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://portal.example.com
    credentials: true
~~~

GitHub OAuth App:

~~~text
Homepage URL:
https://portal.example.com

Authorization callback URL:
https://portal-api.example.com/api/auth/github/handler/frame
~~~

Trong trường hợp này:

- app.baseUrl là frontend origin.
- backend.baseUrl là backend origin public.
- backend.cors.origin phải cho phép chính xác frontend origin.
- Nếu frontend cần gửi credential/cookie tới backend, CORS phải hỗ trợ credentials và không dùng wildcard origin.
- Cả hai domain cần TLS hợp lệ.
- Browser phải truy cập được backend API và callback endpoint.

Không dùng CORS wildcard khi bật credentials. Chỉ cho phép origin thực sự cần thiết.

### 4.3. Tránh deploy dưới path prefix chưa được kiểm chứng

Một số ingress đặt portal dưới path như /developer hoặc /backstage. Cấu hình subpath có thể ảnh hưởng asset path, API route, callback URI và reverse proxy rewrite.

Nếu triển khai dạng này, cần xác minh phiên bản Backstage và ingress hỗ trợ base path theo đúng cách. Không tự thêm prefix vào callback URL rồi kỳ vọng Backstage tự nhận diện. Hãy kiểm tra public route cuối cùng mà Auth backend thực sự nhận được và đăng ký đúng URI đó với Identity Provider.

Nếu có thể, dùng một subdomain riêng như backstage.example.com để giảm độ phức tạp của routing và OAuth callback.

## 5. Tạo OAuth application thật trên GitHub

Ví dụ chính của bài dùng GitHub OAuth. Các bước tương tự áp dụng cho provider khác nhưng tên trường có thể khác.

### 5.1. Tạo OAuth App

Trong GitHub Developer Settings, tạo OAuth App cho Backstage.

Thiết lập:

| Trường GitHub | Giá trị |
| --- | --- |
| Application name | Backstage Developer Portal |
| Homepage URL | URL frontend public |
| Authorization callback URL | URL public của Auth backend kết thúc bằng /api/auth/github/handler/frame |

Ví dụ nếu dùng cùng domain:

~~~text
Homepage URL:
https://backstage.example.com

Authorization callback URL:
https://backstage.example.com/api/auth/github/handler/frame
~~~

Nếu backend ở domain riêng:

~~~text
Homepage URL:
https://portal.example.com

Authorization callback URL:
https://portal-api.example.com/api/auth/github/handler/frame
~~~

Homepage URL và callback URL có mục đích khác nhau. Homepage là trang người dùng sử dụng; callback là endpoint backend nhận authorization response.

### 5.2. Lưu Client ID và Client Secret

Sau khi tạo OAuth App, GitHub cung cấp Client ID và Client Secret.

- Client ID được dùng để nhận diện OAuth application.
- Client Secret được dùng bởi Auth backend khi đổi authorization code lấy token.
- Không đưa Client Secret vào frontend bundle.
- Không commit secret vào app-config.yaml.
- Không gửi secret qua template input, Catalog annotation hoặc log.
- Dùng secret manager hoặc environment variables của runtime.

Không dùng một OAuth App duy nhất cho local, staging và production nếu điều đó làm callback và quyền truy cập khó kiểm soát. Tách application theo môi trường giúp quản lý redirect URI, secret và quyền rõ ràng hơn.

### 5.3. OAuth App và GitHub App

GitHub OAuth App và GitHub App có cách quản lý scope khác nhau.

- OAuth App dùng OAuth scopes được yêu cầu trong luồng xác thực.
- GitHub App quản lý quyền theo cấu hình installation của app; scope yêu cầu từ frontend không thay thế quyền đã cấp cho GitHub App.
- Kiểm tra README của các plugin GitHub đang dùng để biết quyền cần thiết.
- Chỉ cấp quyền tối thiểu phục vụ tính năng cần thiết.

Không cấp quyền repository write hoặc organization administration chỉ để người dùng đăng nhập vào Backstage.

## 6. Cài GitHub provider vào Auth backend

Với Backstage backend system mới, provider được cài bằng backend module.

Từ thư mục gốc Backstage:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-auth-backend-module-github-provider
~~~

Trong packages/backend/src/index.ts, đăng ký Auth backend và GitHub provider module:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-auth-backend-module-github-provider'));

// Các plugin và module khác của ứng dụng được đăng ký tại đây.

backend.start();
~~~

Nếu project đã đăng ký auth backend, không thêm trùng plugin. Chỉ xác minh module GitHub provider đã được cài và nạp trong cùng backend instance.

### 6.1. Cấu hình provider ID

Trong cấu hình, provider ID là github:

~~~yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
~~~

Provider ID trong config phải tương ứng với module provider đã đăng ký. Nếu config dùng github nhưng backend không nạp GitHub provider module, Auth backend không thể xử lý provider đó.

## 7. Cấu hình app-config cho production

Ví dụ sau dùng frontend và backend cùng public domain:

~~~yaml
app:
  title: DEVOPS_BACKSTAGE
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com
  listen:
    host: 0.0.0.0
    port: 7007

auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

Các giá trị AUTH_GITHUB_CLIENT_ID và AUTH_GITHUB_CLIENT_SECRET phải được inject vào process backend từ secret manager hoặc runtime environment.

### 7.1. Cấu hình riêng theo môi trường

Có thể giữ cấu hình chung trong app-config.yaml và cấu hình riêng trong app-config.production.yaml.

Ví dụ file production:

~~~yaml
app:
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com

auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

Trong file development:

~~~yaml
app:
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007

auth:
  environment: development
  providers:
    github:
      development:
        clientId: ${AUTH_GITHUB_DEV_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_DEV_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

Backstage chọn provider configuration tương ứng với auth.environment. Nếu auth.environment là production nhưng chỉ khai báo github.development, provider sẽ không có cấu hình đúng môi trường.

### 7.2. Biến môi trường và secret

Một số biến thường dùng:

~~~text
AUTH_GITHUB_CLIENT_ID
AUTH_GITHUB_CLIENT_SECRET
AUTH_GITHUB_DEV_CLIENT_ID
AUTH_GITHUB_DEV_CLIENT_SECRET
~~~

Trong Kubernetes, các giá trị có thể được inject từ Secret qua environment variables hoặc secret manager integration. Với container platform khác, dùng cơ chế quản lý secret tương đương.

Lưu ý:

- Environment variables phải có mặt trong process backend thực sự chạy.
- Không giả định biến trong file .env sẽ được Auth backend production tự động đọc.
- Không in toàn bộ environment ra log.
- Không chạy lệnh config print ở môi trường production nếu output có thể chứa secret.
- Rotate client secret theo quy trình của Identity Provider và cập nhật runtime secret.
- Không dùng cùng client secret giữa development và production.

## 8. Thêm GitHub vào SignInPage của frontend

Backend provider chỉ cung cấp endpoint xác thực. Frontend cũng cần hiển thị lựa chọn đăng nhập.

Ví dụ sau dùng new frontend system của Backstage:

~~~tsx
import { githubAuthApiRef } from '@backstage/core-plugin-api';
import { SignInPage } from '@backstage/core-components';
import { SignInPageBlueprint } from '@backstage/plugin-app-react';
import { createFrontendModule } from '@backstage/frontend-plugin-api';

const signInPage = SignInPageBlueprint.make({
  params: {
    loader: async () => props => (
      <SignInPage
        {...props}
        provider={{
          id: 'github-auth-provider',
          title: 'GitHub',
          message: 'Sign in using GitHub',
          apiRef: githubAuthApiRef,
        }}
      />
    ),
  },
});

export const authFrontendModule = createFrontendModule({
  pluginId: 'app',
  extensions: [signInPage],
});
~~~

Thêm authFrontendModule vào danh sách features của createApp trong packages/app/src/App.tsx cùng các frontend plugin/module hiện có.

Nếu ứng dụng vẫn dùng legacy frontend system, hãy dùng cách cấu hình SignInPage của frontend version đó. Không trộn API của new frontend system với ví dụ legacy.

### 8.1. Provider ID ở frontend và backend

Frontend dùng apiRef tương ứng để gọi auth API. Backend dùng provider ID trong app-config và module registration.

Với GitHub:

- Backend provider config key: github.
- Backend package: @backstage/plugin-auth-backend-module-github-provider.
- Frontend API ref: githubAuthApiRef.
- Frontend SignInPage provider hiển thị tên GitHub.

Đảm bảo frontend API ref và backend provider tương ứng cùng chỉ tới GitHub. Nếu frontend hiển thị nút nhưng backend chưa đăng ký provider, thao tác đăng nhập sẽ thất bại.

### 8.2. Không đưa Guest vào production

Mẫu development có thể giữ Guest để developer chạy local nhanh. Trong production:

- Gỡ guest provider khỏi danh sách SignInPage.
- Không đăng ký guest provider trong production config.
- Chỉ hiển thị provider đã được tổ chức phê duyệt.
- Kiểm tra route và policy để người dùng chưa xác thực không được truy cập dữ liệu nội bộ.

Guest identity không phải phương thức dự phòng an toàn khi OAuth provider gặp sự cố.

## 9. Cấu hình sign-in resolver và User Catalog

OAuth thành công chỉ chứng minh Identity Provider đã xác thực tài khoản. Backstage còn cần xác định tài khoản đó tương ứng với User entity nào.

Sign-in resolver thực hiện mapping giữa identity bên ngoài và Backstage identity.

### 9.1. Ưu tiên GitHub user ID ổn định

GitHub username có thể đổi và sau đó được người khác sử dụng. Vì vậy, với GitHub, nên dùng resolver userIdMatchingUserEntityAnnotation dựa trên GitHub user ID bất biến.

Cấu hình:

~~~yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

User entity tương ứng cần có annotation:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: platform-engineer
  annotations:
    github.com/user-id: '12345678'
spec:
  profile:
    displayName: Platform Engineer
    email: engineer@example.com
  memberOf:
    - platform-engineering
~~~

Giá trị 12345678 là ID minh họa. Hãy đồng bộ đúng GitHub user ID từ nguồn tổ chức đáng tin cậy.

### 9.2. Resolver theo email

Một số provider như Google hoặc Okta có thể dùng email resolver:

~~~yaml
signIn:
  resolvers:
    - resolver: emailMatchingUserEntityAnnotation
~~~

Resolver phải dựa trên email đã được xác minh hoặc được cấp từ nguồn tổ chức có thẩm quyền. Một email chỉ trùng với Catalog entity không tự chứng minh người đăng nhập sở hữu địa chỉ đó.

Nếu dùng emailLocalPartMatchingUserEntityName, nên cấu hình allowedDomains để giới hạn domain tổ chức:

~~~yaml
signIn:
  resolvers:
    - resolver: emailLocalPartMatchingUserEntityName
      allowedDomains:
        - example.com
~~~

Không dùng email local-part làm định danh nếu tổ chức có thể có người trùng tên hoặc domain email không được kiểm soát.

### 9.3. Chỉ cấu hình resolver thực sự cần

Backstage khuyến nghị chỉ dùng một sign-in resolver cho một provider trong trường hợp thông thường. Thêm nhiều resolver làm tăng độ phức tạp và có thể tạo rủi ro account hijacking nếu các resolver ánh xạ không nhất quán.

Nếu người dùng có thể đăng nhập bằng nhiều provider, hãy bảo đảm các provider ánh xạ cùng một người về cùng user:default/name và cùng ownership references.

### 9.4. Không bỏ qua Catalog user check trong production

Nhiều built-in resolver yêu cầu User entity tồn tại trong Catalog. Nếu identity provider xác thực thành công nhưng User không được tìm thấy, Backstage sẽ từ chối sign-in.

Giải pháp đúng thường là đồng bộ User/Group từ HR, Entra ID, GitHub organization hoặc nguồn danh tính có thẩm quyền. Không bật dangerouslyAllowSignInWithoutUserInCatalog chỉ để bỏ qua lỗi provisioning mà chưa đánh giá quyền và onboarding.

## 10. Google OAuth và Okta OIDC

GitHub là ví dụ chính. Các provider khác có cấu trúc tương tự nhưng tên trường và thiết lập trên Identity Provider khác nhau.

### 10.1. Google OAuth

Trong Google Cloud Console, tạo OAuth Client ID loại Web Application.

Thiết lập:

| Trường Google | Giá trị production |
| --- | --- |
| Authorized JavaScript origins | https://backstage.example.com |
| Authorized Redirect URIs | https://backstage.example.com/api/auth/google/handler/frame |

Nếu frontend/backend dùng domain riêng:

- JavaScript origin là domain frontend.
- Redirect URI là domain backend public kết thúc bằng /api/auth/google/handler/frame.

Cấu hình Backstage:

~~~yaml
auth:
  environment: production
  providers:
    google:
      production:
        clientId: ${AUTH_GOOGLE_CLIENT_ID}
        clientSecret: ${AUTH_GOOGLE_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityAnnotation
~~~

Google provider cần các scope OpenID profile/email phù hợp với luồng đăng nhập. Nếu dùng Google OAuth consent screen ở chế độ External, hãy kiểm tra publishing status và danh sách test users theo chính sách của Google Workspace.

User entity có thể dùng annotation google.com/email nếu resolver được chọn là emailMatchingUserEntityAnnotation.

### 10.2. Okta OIDC

Trong Okta Admin Console, tạo Application Integration với:

- Sign-in method: OIDC - OpenID Connect.
- Application type: Web Application.
- Grant type: Authorization Code và Refresh Token nếu cần session refresh.
- Sign-in redirect URI: domain public Auth backend cộng với /api/auth/okta/handler/frame.
- Sign-out redirect URI: URL public của Backstage theo cấu hình ứng dụng.

Ví dụ:

~~~text
Sign-in redirect URI:
https://backstage.example.com/api/auth/okta/handler/frame

Sign-out redirect URI:
https://backstage.example.com
~~~

Cấu hình Backstage:

~~~yaml
auth:
  environment: production
  providers:
    okta:
      production:
        clientId: ${AUTH_OKTA_CLIENT_ID}
        clientSecret: ${AUTH_OKTA_CLIENT_SECRET}
        audience: ${AUTH_OKTA_DOMAIN}
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityAnnotation
~~~

Giá trị audience và các tùy chọn auth server phụ thuộc Okta organization. Hãy lấy đúng domain và authorization server ID từ ứng dụng Okta đã tạo.

### 10.3. Chọn provider theo identity architecture

| Tình huống | Hướng lựa chọn |
| --- | --- |
| Developer account nằm trên GitHub | GitHub OAuth hoặc GitHub Enterprise |
| Nhân viên dùng Google Workspace | Google OAuth |
| Doanh nghiệp quản lý SSO qua Okta | Okta OIDC |
| Tổ chức dùng Microsoft Entra ID | Microsoft/Azure provider |
| Đã có identity-aware proxy ở ingress | Provider tương ứng như AWS ALB, Google IAP hoặc Cloudflare Access |
| Có OAuth/OIDC gateway riêng | OAuth 2 Custom Proxy hoặc provider phù hợp |

Nếu ingress đã xác thực người dùng qua proxy, hãy quyết định rõ Backstage sẽ tin cậy identity từ proxy theo provider tương ứng hay thực hiện OAuth trực tiếp. Tránh tạo hai luồng sign-in chồng chéo mà không có identity mapping thống nhất.

## 11. Cấu hình reverse proxy và ingress

Auth callback phải đi qua đường public giống như Identity Provider đã được cấu hình. Reverse proxy không được gửi callback về frontend static server hoặc một backend khác không có Auth plugin.

### 11.1. Route callback tới Auth backend

Với topology cùng domain, ingress cần route:

~~~text
/                  -> Backstage frontend
/api/*             -> Backstage backend
/api/auth/*        -> Auth backend routes trong Backstage backend
~~~

Nếu có rule cụ thể cho /api/auth/*, bảo đảm rule đó không bị route tổng quát khác ghi đè.

Các điều kiện cần kiểm tra:

- Giữ nguyên path /api/auth/{provider}/handler/frame.
- Giữ query parameters của OAuth callback.
- Chuyển request HTTPS public tới backend đúng.
- Không rewrite provider path thành một path khác.
- Không redirect callback sang internal hostname.
- Không để callback bị WAF chặn do query string hoặc method hợp lệ.
- Giữ cấu hình host/protocol public nhất quán qua proxy.
- Browser và Identity Provider đều truy cập được endpoint public.

### 11.2. TLS và scheme

Production nên sử dụng HTTPS từ browser tới ingress và HTTPS cho callback đăng ký với Identity Provider.

Nếu TLS terminate ở load balancer:

- External URL vẫn phải là HTTPS.
- Backend cần nhận request qua proxy đúng cấu hình.
- Không để callback được tạo thành HTTP hoặc trỏ tới port nội bộ.
- Cookie/session cần hoạt động trong secure context.
- Certificate của public domain phải hợp lệ và được browser tin cậy.

### 11.3. CORS khi tách domain

Nếu app và backend ở hai origin riêng, cấu hình CORS cho đúng frontend origin:

~~~yaml
backend:
  cors:
    origin: https://portal.example.com
    credentials: true
~~~

Không dùng origin wildcard khi bật credentials. Nếu có nhiều frontend domain, hãy liệt kê origin được phép theo chính sách của tổ chức. Không mở CORS cho mọi domain chỉ để tránh lỗi đăng nhập.

### 11.4. Không nhầm callback với callbackUrl

Một số provider có cấu hình callbackUrl tùy chọn. Với GitHub, callbackUrl chỉ cần khi Auth backend không phải nơi nhận callback trực tiếp, ví dụ có intermediate service hoặc một OAuth app dùng chung cho nhiều Backstage instance.

Trong topology phổ biến:

- Không cần tự đặt callbackUrl.
- Identity Provider đăng ký callback mặc định của Auth backend.
- Callback URI phải khớp domain public và path thực tế.
- Không đặt callbackUrl thành URL frontend root.

Nếu dùng callback intermediary, phải xác định service trung gian chịu trách nhiệm chuyển authorization response về đúng Backstage instance và bảo vệ state/nonce theo thiết kế đó.

## 12. Kiểm tra origin, cookie và session

Backstage Auth sử dụng popup-based flow trong đó callback handler trả kết quả về cửa sổ frontend. Luồng này có nonce check và CSRF protection. Không tự bỏ các cơ chế đó hoặc viết một callback route tùy ý để thay thế.

Các điều cần xác minh:

- Origin của app.baseUrl khớp origin browser đang mở.
- Backend base URL mà frontend gọi là địa chỉ public hợp lệ.
- Callback hoàn tất trên đúng domain.
- Browser cho phép popup theo chính sách hiện hành.
- Cookie của provider được tạo và gửi theo domain/scheme đúng.
- Refresh endpoint hoạt động sau khi reload.
- Không có proxy rewrite làm mất header hoặc cookie cần thiết.
- Không có nhiều host alias khiến origin thay đổi giữa các bước.

Nếu người dùng có thể mở portal bằng nhiều domain alias, nên chọn một canonical domain và redirect các alias về domain đó. Việc cho phép nhiều origin cùng sign-in có cấu hình experimental và cần review kỹ; không thay thế canonical URL bằng wildcard.

### 12.1. Session duration

Provider có thể hỗ trợ sessionDuration. Ví dụ:

~~~yaml
auth:
  providers:
    github:
      production:
        sessionDuration: 24h
~~~

Giá trị cụ thể phụ thuộc provider và định dạng thời lượng được hỗ trợ. Hãy cân bằng trải nghiệm đăng nhập với chính sách bảo mật, thời gian sống token và khả năng refresh. Không đặt session quá dài chỉ để tránh người dùng phải đăng nhập lại.

## 13. Kiểm tra cấu hình trước khi deploy

Trước khi phát hành production:

1. Xác minh app-config production có app.baseUrl đúng.
2. Xác minh backend.baseUrl là public URL browser truy cập được.
3. Xác minh backend.listen chỉ dùng cho bind nội bộ.
4. Xác minh auth.environment là production.
5. Xác minh auth.providers.github.production có đủ client ID và secret.
6. Xác minh provider module được cài và đăng ký.
7. Xác minh SignInPage có GitHub provider.
8. Xác minh sign-in resolver ánh xạ đúng Catalog User.
9. Xác minh OAuth App callback URL khớp chính xác.
10. Xác minh ingress route /api/auth/* tới backend.
11. Xác minh TLS certificate và CORS nếu khác origin.
12. Xác minh production không còn guest provider.

Có thể kiểm tra cấu hình bằng:

~~~bash
yarn backstage-cli config:check --strict
~~~

Lệnh kiểm tra schema và cấu trúc config. Nếu cần chẩn đoán cấu hình runtime, dùng công cụ config print ở môi trường local/test và bảo đảm không chia sẻ output chứa client secret hoặc thông tin nhạy cảm.

### 13.1. Kiểm tra backend startup log

Khi provider được cấu hình đúng, Auth backend sẽ đăng ký provider. Nếu thiếu package, sai config hoặc thiếu environment variable, backend có thể bỏ qua provider trong development hoặc fail khi khởi động production.

Kiểm tra log startup để xác nhận provider được cấu hình. Không log giá trị client secret.

### 13.2. Kiểm tra route bắt đầu OAuth

Có thể mở endpoint start trong browser để quan sát redirect:

~~~text
https://backstage.example.com/api/auth/github/start?env=production
~~~

Kỳ vọng:

- Auth backend nhận request.
- Provider được chọn theo env=production.
- Browser được redirect tới GitHub authorize endpoint.
- Sau khi đăng nhập, GitHub redirect về callback đã đăng ký.

Không dùng lệnh gọi callback thủ công với code giả để kiểm tra. Callback cần authorization code/state do Identity Provider phát hành trong một flow hợp lệ.

## 14. Kiểm thử end-to-end sau deploy

Thực hiện trong staging trước production, sau đó chạy smoke test production với tài khoản được phép.

### 14.1. Kiểm tra đăng nhập

1. Mở URL canonical của portal.
2. Xác nhận SignInPage hiển thị GitHub hoặc provider được chọn.
3. Chọn đăng nhập.
4. Xác nhận browser chuyển tới đúng Identity Provider.
5. Đăng nhập bằng tài khoản staging được cấp quyền.
6. Chấp thuận scope được yêu cầu.
7. Xác nhận callback quay về public Auth backend.
8. Xác nhận popup đóng và Backstage hiển thị user identity.
9. Xác nhận User entity được resolve.
10. Reload trang và xác minh session được duy trì theo chính sách.

### 14.2. Kiểm tra identity

Sau khi sign-in:

- User entity reference đúng namespace/name.
- User được gắn ownership references phù hợp.
- Group membership được phản ánh theo Catalog.
- Component owner hiển thị đúng nhóm.
- Người không nằm trong allowlist hoặc không có User entity hợp lệ bị từ chối theo policy.

Không chỉ kiểm tra nút Sign in biến mất. Cần xác minh identity và ownership được cấp đúng.

### 14.3. Kiểm tra refresh

Mở Developer Tools của browser, vào Network và lọc theo /refresh. Xác minh request tới:

~~~text
https://backstage.example.com/api/auth/github/refresh
~~~

Kiểm tra response, cookie và origin. Một số provider có thể trả trạng thái chưa có session khi người dùng chưa từng đăng nhập provider đó; tập trung vào provider đang được kiểm thử.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| redirect_uri_mismatch | Callback đăng ký khác callback Backstage gửi | So sánh scheme, host, port và path từng ký tự |
| GitHub báo redirect URI không hợp lệ | Dùng localhost hoặc internal service URL trong production | Đăng ký public callback HTTPS của Auth backend |
| Callback trả 404 | Ingress không route /api/auth/* tới backend | Kiểm tra route và rewrite rule |
| Callback trả 502/504 | Backend không reachable hoặc timeout | Kiểm tra service, port, readiness và upstream |
| Login failed: Origin is not allowed | app.baseUrl không khớp origin browser | Đặt app.baseUrl thành canonical public frontend URL |
| Provider is not configured to support sign-in | Thiếu signIn.resolvers hoặc provider chỉ dùng delegation | Thêm resolver đúng provider và kiểm tra config |
| Auth provider registered ... is misconfigured | Thiếu client ID/secret, sai environment hoặc module | Kiểm tra runtime env, provider block và backend registration |
| User not found | Resolver không tìm thấy User entity | Kiểm tra Catalog User, annotation và identity ID |
| User đăng nhập thành nhiều identity | Nhiều provider resolver không thống nhất | Chuẩn hóa mapping về cùng entity reference |
| Popup mở rồi đóng với lỗi | Callback hoặc postMessage origin không đúng | Kiểm tra app.baseUrl, backend.baseUrl và browser console |
| Login thành công nhưng reload bị logout | Refresh request/cookie không hoạt động | Kiểm tra /refresh, domain, HTTPS, CORS và cookie |
| CORS error khi frontend/backend tách domain | backend.cors.origin sai hoặc thiếu credentials | Cho phép đúng frontend origin và cấu hình credentials |
| Provider không có trong SignInPage | Frontend API ref hoặc module chưa được thêm | Kiểm tra SignInPage và frontend features |
| Backend không có provider route | Auth provider module chưa được đăng ký | Kiểm tra packages/backend/src/index.ts |
| Callback về hostname nội bộ | backend.baseUrl hoặc proxy host không đúng | Đặt backend.baseUrl thành public backend URL |
| Login chỉ lỗi ở production | Config production khác development hoặc secret chưa inject | Kiểm tra auth.environment và runtime environment variables |
| Google báo origin không hợp lệ | Authorized JavaScript origin sai | Khai báo đúng frontend origin trên Google Console |
| Okta báo redirect URI không hợp lệ | Sign-in redirect URI chưa cập nhật domain | Cập nhật Okta redirect URI và sign-out URI |
| GitHub user không match Catalog | Annotation user ID thiếu hoặc sai | Đồng bộ github.com/user-id chính xác |
| Sign-in resolver email không tìm thấy user | Email không khớp annotation/profile | Đồng bộ email authoritative và chọn resolver phù hợp |

### 15.1. redirect_uri_mismatch

Đây là lỗi phổ biến nhất khi đổi domain. Kiểm tra theo thứ tự:

1. Đọc callback URL đã đăng ký trên GitHub/Google/Okta.
2. Xác định public backend URL mà Backstage đang sử dụng.
3. Thêm đúng path /api/auth/{provider}/handler/frame.
4. Kiểm tra HTTPS/HTTP và port.
5. Kiểm tra reverse proxy có thêm/bớt path hay không.
6. Cập nhật provider app và deploy config đồng bộ.

Không sửa callback bằng cách đổi sang URL nội bộ để làm lỗi biến mất. Identity Provider cần redirect về endpoint public có thể truy cập.

### 15.2. Origin không được phép

Lỗi NotAllowedError thường xảy ra khi app.baseUrl không khớp origin mà người dùng mở portal.

Ví dụ browser mở https://portal.example.com nhưng config lại đặt app.baseUrl là https://backstage.example.com. Hãy chọn một canonical domain và điều chỉnh DNS/ingress/redirect theo domain đó.

### 15.3. User not found

OAuth callback có thể hoàn tất nhưng resolver không tìm thấy User entity. Kiểm tra:

- User entity đã được ingest vào Catalog chưa.
- Annotation có đúng tên và giá trị không.
- GitHub user ID có bị lấy nhầm username không.
- Email có được provider xác minh và đồng bộ đúng không.
- Resolver đang dùng có phù hợp với provider không.

Nếu nguồn tổ chức chưa có User/Group, hãy xây dựng ingestion hoặc entity provider phù hợp trước khi mở sign-in cho toàn tổ chức.

### 15.4. Session mất sau reload

Kiểm tra request /refresh trong browser Network:

- Request có đi tới backend.baseUrl đúng không?
- Cookie có được gửi không?
- Có CORS credentials mismatch không?
- Domain hoặc secure cookie có sai không?
- Reverse proxy có strip Set-Cookie hoặc Cookie header không?
- Backend có dùng cùng auth config/secret giữa các replica không?

Nếu có nhiều backend replica, xác minh cấu hình và secret đồng nhất giữa các replica để refresh không bị lỗi ngẫu nhiên.

## 16. Thay domain sau khi đã đưa vào production

Đổi domain không chỉ là cập nhật DNS. OAuth application, Backstage config và ingress cần được thay đổi đồng bộ.

Ví dụ chuyển từ backstage.old.example.com sang backstage.example.com:

1. Tạo DNS record và TLS certificate cho domain mới.
2. Cấu hình ingress route frontend và backend.
3. Cập nhật app.baseUrl.
4. Cập nhật backend.baseUrl.
5. Cập nhật backend.cors.origin nếu frontend/backend khác origin.
6. Cập nhật Homepage URL trên OAuth application.
7. Cập nhật callback URL theo domain mới.
8. Cập nhật sign-out redirect URI nếu provider yêu cầu.
9. Cập nhật redirect/canonical host để tránh hai origin chạy song song ngoài ý muốn.
10. Deploy cấu hình và kiểm tra OAuth flow.
11. Theo dõi log, refresh session và sign-in errors.
12. Gỡ callback domain cũ sau khi hết thời gian chuyển tiếp.

Nếu Identity Provider cho phép nhiều redirect URI, có thể giữ URI cũ trong thời gian migration có kiểm soát. Xóa URI cũ khi không còn traffic và đã xác minh domain mới ổn định.

Không để cả domain cũ và mới có thể cấp identity khác nhau hoặc sử dụng secret không đồng bộ trong thời gian dài.

## 17. Bảo mật production auth

### 17.1. Credential và secret

- Client secret chỉ tồn tại ở backend runtime.
- Dùng secret manager hoặc Kubernetes Secret.
- Không commit secret vào Git.
- Không đặt secret trong frontend configuration hoặc static bundle.
- Không log authorization code, access token, refresh token hoặc client secret.
- Rotate secret khi nhân sự, quyền ứng dụng hoặc rủi ro thay đổi.
- Dùng OAuth application riêng theo environment.

### 17.2. Redirect URI và origin

- Chỉ đăng ký callback URI cụ thể.
- Không dùng wildcard domain nếu provider không yêu cầu.
- Dùng HTTPS trong production.
- Dùng canonical frontend domain.
- Không để callback trỏ tới internal hostname.
- Chỉ cho phép frontend origin cần thiết trong CORS.
- Không mở rộng allowed origins bằng wildcard để xử lý lỗi tạm thời.

### 17.3. Identity mapping

- Ưu tiên immutable provider ID nếu provider hỗ trợ.
- Với email resolver, yêu cầu email verified hoặc authoritative.
- Chỉ cấu hình resolver cần thiết.
- Đồng bộ User/Group từ nguồn có thẩm quyền.
- Không bật guest sign-in trong production.
- Không bật dangerouslyAllowSignInWithoutUserInCatalog nếu chưa có security review.
- Kiểm tra ownership references để tránh cấp quyền nhầm nhóm.

### 17.4. Auth backend và plugin

Backstage Auth backend là thành phần nhạy cảm. Hãy:

- Chỉ cài provider module cần dùng.
- Cập nhật package và kiểm tra dependency.
- Không đặt backend sau public route không có kiểm soát nếu deployment yêu cầu protected environment.
- Không bật backend.auth.dangerouslyDisableDefaultAuthPolicy trong production.
- Dùng permission framework cho hành động nhạy cảm.
- Theo dõi login failure, callback error và token refresh failure.
- Hạn chế truy cập quản trị OAuth application.

### 17.5. Tách trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Identity administrator | Tạo OAuth/OIDC app, quản lý client ID/secret và redirect URI |
| Platform engineer | Cấu hình Backstage, ingress, provider module và SignInPage |
| Catalog owner | Đồng bộ User/Group và identity annotations |
| Security team | Review resolver, scope, origin, session và policy |
| Service owner | Kiểm tra quyền truy cập và hành vi plugin sau sign-in |

## 18. Bài tập thực hành cho DEVOPS_BACKSTAGE

Platform team chuẩn bị deploy Backstage lên domain https://backstage.example.com. Tổ chức dùng GitHub Enterprise để quản lý tài khoản developer.

Hãy triển khai trong môi trường staging:

1. Tạo GitHub OAuth App dành riêng cho staging.
2. Đặt Homepage URL là domain frontend staging.
3. Đặt callback URL là domain public Auth backend staging cộng với /api/auth/github/handler/frame.
4. Tạo client ID và client secret.
5. Cài @backstage/plugin-auth-backend-module-github-provider.
6. Đăng ký auth backend và GitHub provider module trong backend.
7. Cấu hình auth.environment là staging.
8. Inject client ID/secret qua runtime secret.
9. Thêm githubAuthApiRef vào SignInPage.
10. Chọn resolver userIdMatchingUserEntityAnnotation.
11. Đồng bộ User entity có annotation github.com/user-id.
12. Cấu hình app.baseUrl và backend.baseUrl theo domain public.
13. Cấu hình ingress route /api/* tới backend.
14. Kiểm tra TLS và callback URL.
15. Đăng nhập bằng tài khoản staging đã được cấp quyền.
16. Xác minh User identity và ownership references.
17. Reload portal và kiểm tra /refresh.
18. Thử callback sai domain để nhận diện redirect_uri_mismatch.
19. Thử resolver với User entity không tồn tại và quan sát lỗi.
20. Xóa Guest provider khỏi production SignInPage.
21. Viết runbook cho rotate client secret và thay domain.
22. Ghi lại callback URL chính xác trong tài liệu vận hành TechDocs.

**Gợi ý đối chiếu:**

- Homepage URL là frontend; OAuth callback là Auth backend.
- app.baseUrl phải khớp origin browser.
- backend.baseUrl phải là URL backend mà browser truy cập được.
- backend.listen là địa chỉ bind nội bộ.
- Callback GitHub mặc định có path /api/auth/github/handler/frame.
- Provider cần được cài trong backend và thêm vào frontend SignInPage.
- Sign-in resolver phải ánh xạ identity ngoài sang User entity.
- GitHub user ID bất biến an toàn hơn username.
- Không dùng Guest hoặc resolver bỏ qua Catalog User trong production.
- Reverse proxy phải route callback tới Auth backend.
- CORS chỉ mở cho frontend origin cần thiết.
- Khi đổi domain, cập nhật OAuth app, Backstage config và ingress cùng lúc.

## 19. Checklist production

### Identity Provider

- [ ] OAuth/OIDC application được tạo riêng cho production.
- [ ] Homepage URL hoặc JavaScript origin trỏ tới frontend public.
- [ ] Callback URL trỏ tới Auth backend public.
- [ ] Scheme, hostname, port và path callback khớp chính xác.
- [ ] Sign-out URI được cấu hình nếu provider yêu cầu.
- [ ] Client ID và client secret được lưu trong secret manager.
- [ ] Scope/permission ở mức tối thiểu.
- [ ] Không dùng callback localhost hoặc internal hostname.

### Backstage configuration

- [ ] app.baseUrl khớp canonical browser origin.
- [ ] backend.baseUrl là public backend URL.
- [ ] backend.listen chỉ định bind host/port nội bộ.
- [ ] auth.environment khớp provider config environment.
- [ ] Provider module được cài và đăng ký.
- [ ] SignInPage có đúng provider API reference.
- [ ] Sign-in resolver được cấu hình rõ.
- [ ] Không bật Guest provider trong production.
- [ ] Không bật dangerouslyDisableDefaultAuthPolicy.
- [ ] Cấu hình được kiểm tra bằng config:check.

### Network và reverse proxy

- [ ] DNS và TLS certificate hợp lệ.
- [ ] Frontend route và backend route đúng.
- [ ] /api/auth/* được chuyển tới Auth backend.
- [ ] Callback query string và path được giữ nguyên.
- [ ] Không redirect về internal hostname.
- [ ] CORS origin chính xác khi tách frontend/backend.
- [ ] Credentials/cookie được xử lý đúng.
- [ ] Browser truy cập được backend public URL.

### Identity và vận hành

- [ ] User entity được đồng bộ từ nguồn có thẩm quyền.
- [ ] Resolver dùng ID ổn định hoặc email authoritative.
- [ ] Ownership references phản ánh membership đúng.
- [ ] User không được phép đăng nhập bị từ chối.
- [ ] Refresh/session hoạt động sau reload.
- [ ] Có runbook rotate secret và thay domain.
- [ ] Có monitoring callback, sign-in và refresh failures.
- [ ] Có audit trail cho thay đổi OAuth application.
- [ ] Có staging test trước mỗi lần đổi domain hoặc provider.

## 20. Ghi nhớ

- Auth provider có thể phục vụ sign-in hoặc access delegation; hai mục đích này cần cấu hình riêng.
- Sign-in cần cấu hình cả Auth backend và frontend SignInPage.
- app.baseUrl là origin frontend người dùng nhìn thấy.
- backend.baseUrl là public URL mà frontend gọi backend.
- backend.listen là địa chỉ bind nội bộ của backend process.
- OAuth callback luôn trỏ tới Auth backend, không trỏ tới trang frontend.
- GitHub callback mặc định có dạng /api/auth/github/handler/frame.
- Homepage URL của OAuth App trỏ tới frontend.
- Identity Provider phải đăng ký callback chính xác theo domain public.
- Sign-in resolver ánh xạ external identity tới User entity trong Catalog.
- Với GitHub, ưu tiên userIdMatchingUserEntityAnnotation dùng GitHub user ID bất biến.
- Guest provider không phù hợp với production.
- Reverse proxy phải chuyển callback tới đúng Auth backend và giữ nguyên path.
- Khi frontend/backend khác origin, CORS phải cho phép đúng frontend origin.
- Không dùng wildcard origin hoặc callback wildcard để xử lý lỗi.
- Khi đổi domain, cập nhật app config, ingress và OAuth application đồng bộ.
- Secret chỉ được cấp cho backend runtime và phải có quy trình rotate.

## Tài liệu tham khảo

1. [Backstage — Authentication](https://backstage.io/docs/auth/) — các auth provider, cấu hình backend và SignInPage frontend.
2. [Backstage — GitHub Authentication Provider](https://backstage.io/docs/auth/github/provider/) — tạo GitHub OAuth App, callback URL, cấu hình provider và cài backend module.
3. [Backstage — Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/) — ánh xạ external identity, resolver, Catalog User và ownership references.
4. [Backstage — Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/) — origin mismatch, provider misconfiguration, User not found và refresh troubleshooting.
5. [Backstage — Writing Configuration Files](https://backstage.io/docs/conf/writing/) — app.baseUrl, backend.baseUrl và cấu hình môi trường.
6. [Backstage — OAuth and OpenID Connect](https://backstage.io/docs/auth/oauth/) — OAuth popup flow, callback handler, token exchange, nonce và CSRF checks.
7. [Backstage — Google Authentication Provider](https://backstage.io/docs/auth/google/provider/) — Google OAuth client, JavaScript origins và redirect URIs.
8. [Backstage — Okta Authentication Provider](https://backstage.io/docs/auth/okta/provider/) — Okta OIDC, sign-in redirect URI và sign-out URI.
9. [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/) — operator responsibilities, authentication và bảo vệ Backstage deployment.
10. [Backstage — Getting Started Authentication](https://backstage.io/docs/getting-started/config/authentication/) — cài provider, cấu hình resolver và xác minh user identity.

