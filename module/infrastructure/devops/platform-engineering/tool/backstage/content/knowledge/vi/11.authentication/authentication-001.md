# Phân biệt đăng nhập Backstage và ủy quyền truy cập dịch vụ ngoài

## 1. Vì sao cần phân biệt Authentication và Authorization?

Một developer portal thường kết nối nhiều hệ thống: GitHub/GitLab, CI/CD, cloud, Kubernetes, hệ thống quản lý danh tính và các API nội bộ. Người phát triển cần đăng nhập vào Backstage để có danh tính thống nhất, nhưng các thao tác như đọc repository private, xem trạng thái pipeline, tạo repository hoặc gọi API triển khai còn cần quyền ở hệ thống đích.

Hai câu hỏi khác nhau cần được trả lời:

- **Authentication (xác thực):** ai đang truy cập? Ví dụ, người dùng đăng nhập bằng GitHub hoặc Microsoft Entra ID và Backstage xác định người đó là `user:default/alice`.
- **Authorization (ủy quyền):** danh tính đó được phép làm gì, trên tài nguyên nào? Ví dụ, Alice có thể xem Catalog, nhưng chỉ nhóm Platform được chạy template tạo cluster production.

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp Software Catalog, metadata sở hữu, Software Templates, TechDocs và plugin DevOps thành trải nghiệm tự phục vụ. Một đăng nhập thành công chỉ tạo ra danh tính trong Backstage. Nó không tự động cấp quyền chạy mọi Software Template, đọc mọi repository private hoặc thực hiện thao tác quản trị trên cloud.

Backstage còn có cơ chế **ủy quyền truy cập dịch vụ ngoài (access delegation)** và **xác thực giữa các dịch vụ**. Những luồng này cũng khác với đăng nhập người dùng. Nắm rõ ranh giới giúp tránh dùng nhầm token, cấp quyền quá rộng hoặc vô tình cho frontend tiếp cận secret backend.

## 2. Bốn luồng xác thực thường gặp

| Luồng | Chủ thể được xác thực | Credential được dùng để làm gì? | Ví dụ |
| --- | --- | --- | --- |
| User sign-in | Người dùng | Xác định danh tính Backstage | Alice đăng nhập qua GitHub hoặc Entra ID |
| User-to-service delegation | Người dùng trước dịch vụ ngoài | Gọi dịch vụ ngoài thay mặt người dùng với scope được cấp | Frontend lấy OAuth access token để gọi Git provider |
| Backend service-to-service | Backend plugin hoặc service | Xác thực lời gọi giữa các plugin/backend | Plugin Portal gọi Catalog backend |
| Machine/external caller | CI/CD, webhook hoặc hệ thống ngoài | Gọi một endpoint Backstage được cho phép | Pipeline gửi sự kiện hoàn tất tới plugin Events |

Authorization là lớp quyết định có cho phép hành động hay không, có thể áp dụng trong từng luồng. Ví dụ, token hợp lệ của người dùng vẫn có thể bị permission policy từ chối khi chạy template production.

```mermaid
flowchart TD
    U[Người dùng] -->|OAuth / OIDC sign-in| IDP[Identity Provider]
    IDP -->|Danh tính đã xác minh| AUTH[Backstage Auth Backend]
    AUTH -->|Backstage user identity/token| APP[Backstage Frontend]
    APP -->|Request có user identity| BE[Backstage Backend Plugin]
    BE -->|Hỏi policy| PERM[Permission Framework]
    PERM -->|ALLOW / DENY / CONDITIONAL| BE
    BE -->|Delegated token hoặc service credential| EXT[Git / CI-CD / Cloud API]
    CI[CI/CD hoặc webhook] -->|Machine credential| BE
```

## 3. Authentication Provider và `auth` plugin

Backstage cung cấp `auth` backend plugin để xử lý luồng OAuth/OIDC hoặc các phương thức đăng nhập được tích hợp. Các provider phổ biến gồm GitHub, GitLab, Google, Microsoft/Azure, Okta, Auth0, Cloudflare Access và nhiều provider khác. Mỗi provider có cấu hình riêng về client ID, client secret, callback, scope và profile.

Provider được cấu hình trong phần `auth.providers` của `app-config.yaml`. Ví dụ GitHub:

```yaml
auth:
  environment: development
  providers:
    github:
      development:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
```

`auth.environment` chọn cấu hình môi trường tương ứng bên dưới provider, chẳng hạn `development` hoặc `production`. Có thể khai báo nhiều provider và nhiều môi trường, nhưng chỉ bật những provider cần dùng.

Với new backend system, cần đăng ký Auth backend và module provider tương ứng. Ví dụ GitHub:

```ts
// packages/backend/src/index.ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-auth-backend-module-github-provider'));

backend.start();
```

Package provider phải được thêm vào dependency của backend. Các provider khác có module/package tương ứng; cần theo đúng hướng dẫn của provider và phiên bản Backstage đang dùng. Dự án dùng legacy backend có cách đăng ký khác, vì vậy không copy nguyên entrypoint new backend sang dự án cũ.

## 4. Đăng nhập và Sign-In Resolver

Sau khi Identity Provider xác thực thành công, Backstage cần ánh xạ external identity thành một **Backstage user identity**. Công việc này do sign-in resolver đảm nhiệm.

Ví dụ, GitHub trả về một user ID/login. Resolver cần xác định login đó tương ứng với User entity nào trong Catalog và phát hành Backstage token cho entity đó. Cấu hình minh họa:

```yaml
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
```

`userIdMatchingUserEntityAnnotation` là resolver dành cho GitHub. Danh sách resolver có sẵn phụ thuộc provider. Một số resolver chung có thể khớp email với profile email của User entity hoặc dùng local part của email làm tên User. Không chọn resolver chỉ vì nó tiện; cần kiểm tra external identity có ổn định, duy nhất và được xác minh hay không.

### User entity và Group membership

Backstage identity gồm một entity reference đại diện người dùng và tập ownership references. Ví dụ:

```text
sub: user:default/alice
ownership references:
  - user:default/alice
  - group:default/platform-team
  - group:default/developer-experience
```

User entity có thể được lưu trong Software Catalog cùng Group và quan hệ `memberOf`. Việc này giúp resolver tìm đúng người dùng và xác định membership phục vụ permission policy. Một số resolver yêu cầu User entity tồn tại trong Catalog; nếu không có dữ liệu khớp, sign-in có thể thất bại với lỗi không resolve được identity.

Token Backstage là JWT chứa thông tin identity. `sub` đại diện user entity reference; ownership information được thể hiện theo cơ chế của backend system và API user info tương ứng. Entity reference nên ở dạng đầy đủ như `user:default/alice` và `group:default/platform-team`, không dựa vào tên rút gọn thiếu namespace.

### Cấu hình resolver an toàn

- Chỉ cấu hình resolver cần thiết cho provider dùng sign-in; resolver là một phần quyết định ai được vào portal và dưới danh tính nào.
- Tránh nhiều resolver có thể ánh xạ cùng một external account tới các Backstage identity khác nhau, vì có thể tạo cơ hội account hijacking.
- Nếu dùng email resolver, chỉ tin email đã được provider xác minh hoặc được cấp từ nguồn tổ chức đáng tin cậy.
- Nếu dùng `emailLocalPartMatchingUserEntityName`, giới hạn `allowedDomains` theo domain tổ chức.
- Không bật tùy chọn cho phép đăng nhập khi không có User entity trong Catalog nếu chưa có cách xác minh người dùng tương đương an toàn.
- Không tự suy đoán owner/group từ chuỗi email mà không kiểm tra dữ liệu directory có thẩm quyền.

Ví dụ giới hạn domain:

```yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: emailLocalPartMatchingUserEntityName
              allowedDomains:
                - acme.example
```

Đây là ví dụ minh họa; domain và resolver phải phù hợp dữ liệu identity thực tế. Không dùng domain mẫu này trong production.

## 5. Guest authentication chỉ dành cho phát triển

Ứng dụng được tạo từ `@backstage/create-app` thường có guest provider để khởi động nhanh. Guest provider khiến mọi người dùng chia sẻ một identity `guest`, hữu ích khi phát triển local hoặc chạy demo cô lập.

Guest auth không phải mô hình đăng nhập production. Khi nhiều người dùng cùng identity, Backstage không thể phân biệt ownership và quyền cá nhân đáng tin cậy. Một số guest provider cũng từ chối hoạt động ở môi trường production.

Trước khi triển khai portal thật, hãy chọn provider phù hợp với identity platform của tổ chức, cấu hình resolver và kiểm tra membership. Không để guest sign-in trở thành phương thức dự phòng vô điều kiện nếu sign-in provider chính bị lỗi.

## 6. Authentication không đồng nghĩa Authorization

Authentication trả lời **ai đang truy cập**. Authorization trả lời **người đó có thể thực hiện hành động nào trên tài nguyên nào**.

Ví dụ trong developer portal:

| Người dùng | Đã đăng nhập? | Hành động | Quyết định authorization mong muốn |
| --- | --- | --- | --- |
| Alice, thành viên Platform Team | Có | Xem Component Catalog | Allow |
| Alice | Có | Chạy template tạo service thử nghiệm | Allow nếu policy cho phép |
| Alice | Có | Xóa cluster production | Deny nếu không có quyền vận hành |
| Bob, thành viên nhóm khác | Có | Chỉnh sửa metadata của service do Platform sở hữu | Deny hoặc yêu cầu quy trình phê duyệt |
| Webhook CI/CD có machine token | Có credential máy | Gửi sự kiện tới endpoint Events được cấp | Allow đúng plugin/action đã giới hạn |

Backstage Permission Framework cho phép định nghĩa permission, policy và cách plugin thực thi quyết định. Policy có thể dựa trên RBAC, ABAC hoặc logic riêng. Plugin chịu trách nhiệm khai báo permission và thực thi kết quả; policy quyết định allow, deny hoặc conditional.

### Permission Framework

Một permission biểu diễn hành động như đọc entity, chạy Software Template hoặc thao tác trên resource. Policy trung tâm nhận thông tin user và permission, sau đó trả quyết định. Với resource permission, policy có thể trả điều kiện để plugin kiểm tra trên từng resource.

```mermaid
flowchart LR
    U[User request] --> P[Plugin backend]
    P -->|Permission + identity| F[Permission Framework]
    F -->|Policy decision| P
    P -->|ALLOW| A[Thực thi nghiệp vụ]
    P -->|DENY| D[Từ chối]
    P -->|CONDITIONAL| R[Kiểm tra rule trên resource]
    R --> A
    R --> D
```

Việc bật authentication không tự động tạo policy granular. Nếu yêu cầu phân quyền theo owner, group hoặc environment, cần bật và cấu hình permission framework, cung cấp group membership chính xác và bảo đảm backend plugin thực sự enforce permission.

Ví dụ phần cấu hình:

```yaml
permission:
  enabled: true
```

Backend cần đăng ký permission backend và policy module phù hợp với phiên bản dự án. Không dùng allow-all policy làm chính sách production khi mục tiêu là giới hạn quyền; nếu chưa có policy thực tế, cần nhận diện rõ rằng các hành động có thể vẫn được cho phép rộng.

## 7. Ủy quyền truy cập dịch vụ ngoài thay mặt người dùng

Một số thao tác cần thực hiện với quyền của chính người dùng tại hệ thống ngoài. Ví dụ Alice đăng nhập Backstage, sau đó mở GitHub repository private mà Alice có quyền đọc, hoặc yêu cầu CI/CD re-run build bằng danh tính của Alice.

Đây là **access delegation**. Backstage Auth Provider có thể lấy OAuth access token từ provider và cấp cho frontend plugin hoặc backend flow sử dụng. Token đại diện quyền của người dùng ở hệ thống ngoài, thường có scope và thời hạn do provider quy định.

Luồng khái quát:

1. Người dùng đăng nhập hoặc kết nối provider ở luồng OAuth.
2. Backstage nhận external access token theo provider.
3. Plugin yêu cầu token với scope phù hợp khi cần thao tác.
4. Request được gửi trực tiếp tới external service hoặc qua backend plugin.
5. External service kiểm tra token, scope và quyền thực tế của người dùng.

Ví dụ, một plugin dùng GitHub Auth API để lấy access token cho request tới GitHub API. Trong frontend, các API ref của provider thường có hậu tố `AuthApiRef`, ví dụ `githubAuthApiRef`. Cách lấy token cụ thể phụ thuộc frontend system, provider và package đang sử dụng.

Điểm quan trọng: **Backstage sign-in token và external OAuth access token là hai credential khác nhau**. Backstage token chứng minh user identity trong Backstage; external access token cho phép gọi API của provider. Không gửi Backstage token cho GitHub rồi kỳ vọng GitHub chấp nhận, và không lưu external token vào `catalog-info.yaml`.

### Delegation và backend integration credential

Không phải mọi tích hợp đều cần hành động thay mặt người dùng. Ví dụ, Catalog backend định kỳ đọc metadata từ repository bằng một GitHub App hoặc service credential do platform team quản lý. Đây là backend-to-service access bằng danh tính của ứng dụng, không phải token của Alice.

| Tiêu chí | Delegated user access | Backend service credential |
| --- | --- | --- |
| Chủ thể tại hệ thống ngoài | Người dùng | Ứng dụng/service account |
| Quyền phụ thuộc | Quyền và scope user được cấp | Quyền được cấp cho workload |
| Vị trí sử dụng | Frontend hoặc backend theo flow hỗ trợ | Backend runtime |
| Phù hợp với | Thao tác cá nhân, truy cập tài nguyên theo user | Job nền, đồng bộ Catalog, webhook, tích hợp hệ thống |
| Rủi ro chính | Scope quá rộng, token bị lộ hoặc lưu lâu | Credential service quá quyền, nhiều người dùng chung quyền backend |

Chọn mô hình theo yêu cầu nghiệp vụ. Nếu hành động phải tôn trọng quyền riêng của từng người dùng trên hệ thống ngoài, delegated access thường phù hợp hơn. Nếu là tác vụ nền thuộc trách nhiệm của portal, service identity riêng với quyền tối thiểu thường phù hợp hơn.

## 8. Xác thực giữa các backend plugin

Các backend plugin có thể gọi nhau, ví dụ plugin Portal cần lấy entity từ Catalog hoặc plugin TechDocs cần gọi dịch vụ khác. Với new backend system, Backstage cung cấp `auth` và `httpAuth` core services để tạo/kiểm tra token giữa plugin.

Ví dụ trong request handler, lấy credential của caller rồi tạo token tới Catalog:

```ts
const credentials = await httpAuth.credentials(req);

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: credentials,
  targetPluginId: 'catalog',
});
```

Nếu request hoàn toàn do service tự khởi tạo, không đại diện cho user/caller, dùng service credentials của chính plugin:

```ts
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: await auth.getOwnServiceCredentials(),
  targetPluginId: 'catalog',
});
```

Token được gửi tới backend plugin đích qua header `Authorization: Bearer ...`. Token có thông tin source/target plugin và được xác minh bằng public keys của plugin gọi. Cơ chế này giúp phân biệt request của user được chuyển tiếp với request do service tự thực hiện.

Không tắt mặc định cơ chế auth giữa plugin bằng `backend.auth.dangerouslyDisableDefaultAuthPolicy` chỉ để sửa lỗi gọi API. Tắt cơ chế này làm backend plugin mất lớp bảo vệ; chỉ cân nhắc trong tình huống đặc biệt đã có ingress/network boundary thay thế và đánh giá rủi ro rõ ràng.

## 9. Xác thực từ CI/CD hoặc hệ thống bên ngoài gọi vào Backstage

Một số hệ thống bên ngoài cần gọi API của Backstage, chẳng hạn CI/CD gửi webhook, automation báo trạng thái triển khai hoặc một công cụ vận hành gọi plugin Events. Đây là **external machine caller**, không phải user sign-in và cũng không phải plugin-to-plugin auth.

Backstage hỗ trợ cấu hình external access, trong đó có static token cho các caller đơn giản:

```yaml
backend:
  auth:
    externalAccess:
      - type: static
        options:
          token: ${CICD_BACKSTAGE_TOKEN}
          subject: cicd-deployment-events
        accessRestrictions:
          - plugin: events
```

Ví dụ giới hạn token cho plugin `events`. Tên plugin, token và cấu hình endpoint phải khớp với tích hợp thực tế. Static token nên dài, ngẫu nhiên, lưu trong secret manager của CI/CD, có rotation và chỉ được cấp cho plugin cần thiết.

Nếu hệ thống ngoài hỗ trợ identity federation hoặc cơ chế xác thực mạnh hơn, hãy đánh giá provider phù hợp thay vì tạo một token dùng chung không thời hạn. Không nhúng machine token vào frontend hoặc log pipeline. Machine identity không có membership người dùng; nếu cần kiểm soát hành động theo user, phải truyền/ủy quyền identity một cách rõ ràng và có kiểm chứng.

## 10. Đăng nhập qua reverse proxy

Backstage có thể nhận identity từ một authenticating reverse proxy như AWS ALB, Google IAP hoặc Cloudflare Access. Trong trường hợp này, proxy thực hiện xác thực trước và chuyển thông tin identity tới Backstage thông qua provider tương ứng.

Một số proxy auth providers xác minh chữ ký của request được chuyển tiếp, trong khi những provider khác dựa vào header do proxy đặt. Phải cấu hình trust boundary đúng: backend chỉ nhận traffic từ proxy tin cậy, proxy loại bỏ header identity do client tự gửi và provider xác minh nguồn request theo hướng dẫn.

Không để backend auth endpoint có thể bị truy cập trực tiếp từ Internet khi nó dựa vào header do proxy chèn mà không xác minh chữ ký. Nếu dùng OAuth2 Proxy hoặc custom proxy, cần khóa đường truy cập tới endpoint auth và đảm bảo request không thể giả mạo identity header.

Backstage chủ yếu được thiết kế triển khai trong môi trường được bảo vệ. Nếu portal được mở ra mạng công cộng, cần reverse proxy/ingress bảo vệ, rate limit, TLS, network policy và đánh giá threat model. Việc yêu cầu sign-in không tự bảo vệ frontend bundle tĩnh khỏi truy cập trực tiếp.

## 11. Bảo vệ credential và dữ liệu nhạy cảm

Credential là một trong những tài sản nhạy cảm nhất của Backstage vì backend plugin có thể dùng chúng để truy cập Git, CI/CD, cloud hoặc hệ thống nội bộ.

- Lưu client secret, service token và private key trong secret manager hoặc biến môi trường của runtime.
- Không đưa secret vào `app-config.yaml` đã commit, frontend config, React props, URL query, template parameter hoặc entity annotations.
- Cấp scope tối thiểu cho từng provider và workload; tách credential đọc với credential ghi khi có thể.
- Không log access token, refresh token, cookie, Authorization header hoặc response body chứa credential.
- Đặt thời hạn, rotation và revoke procedure; xử lý ngay khi phát hiện secret bị lộ.
- Kiểm soát ai được sửa auth config, sign-in resolver và permission policy vì đây là các thay đổi ảnh hưởng trực tiếp tới quyền truy cập.
- Rà soát plugin bên thứ ba và dependency; plugin backend chạy trên cùng host có thể tiếp cận cấu hình và secret mà host được cấp.
- Dùng TLS cho frontend/backend, auth callback và kết nối tới external services; kiểm tra cookie, proxy và redirect URI theo domain production.

Không dùng cùng một token admin cho mọi plugin chỉ để giảm số lần cấu hình. Mỗi workload nên có danh tính riêng và quyền đủ dùng cho đúng nhiệm vụ.

## 12. Quy trình cấu hình authentication và authorization

Một quy trình triển khai có thể thực hiện theo thứ tự:

```mermaid
flowchart TD
    A[Chọn Identity Provider] --> B[Cấu hình auth provider và secrets]
    B --> C[Đăng ký auth backend/provider module]
    C --> D[Thiết kế sign-in resolver]
    D --> E[Đồng bộ User và Group vào Catalog]
    E --> F[Cấu hình frontend SignInPage]
    F --> G[Test sign-in và Backstage identity]
    G --> H[Enable Permission Framework]
    H --> I[Viết policy và plugin enforcement]
    I --> J[Thiết kế delegated/service credentials]
    J --> K[Test positive, negative và token rotation]
```

Các bước nên được kiểm tra riêng:

1. Chọn một provider chính cho sign-in; quyết định nguồn chuẩn cho User/Group.
2. Cấu hình provider và secret theo môi trường; đăng ký provider module ở backend.
3. Chọn một sign-in resolver phù hợp, kiểm tra mapping và ownership references.
4. Cấu hình frontend SignInPage với provider tương ứng và callback URL đúng.
5. Kiểm tra đăng nhập, logout, session refresh và trường hợp user không tồn tại trong Catalog.
6. Bật Permission Framework và cài policy module phù hợp; xác định permission cho Catalog, Scaffolder và plugin nội bộ.
7. Xác định mỗi external API dùng delegated user token hay backend service credential.
8. Cấu hình service-to-service auth và external machine access nếu có caller bên ngoài.
9. Kiểm tra cả trường hợp được phép và bị từ chối; xác minh token không vượt scope.
10. Hoàn thiện rotation, audit, alerting và quy trình revoke credential.

## 13. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Provider không được cấu hình để sign-in | Chưa khai báo `signIn.resolvers` hoặc cấu hình sai | Kiểm tra provider config và chạy config check |
| OAuth callback báo lỗi | Callback URL, client ID/secret, environment hoặc proxy URL sai | Đối chiếu redirect URI với cấu hình provider và `auth.environment` |
| Đăng nhập thành công nhưng không resolve được identity | Không tìm thấy User entity hoặc resolver không khớp | Đồng bộ User/Group từ nguồn chuẩn, kiểm tra entity reference và annotation |
| User đăng nhập được nhưng ownership sai | Group membership hoặc ownership references không chính xác | Kiểm tra directory provider, `memberOf` relations và resolver |
| Email resolver ánh xạ nhầm user | Email không verified, có thể thay đổi hoặc không duy nhất | Dùng provider ID ổn định/nguồn email tin cậy và domain allowlist |
| Guest identity xuất hiện ở production | Guest provider hoặc SignInPage development chưa được loại bỏ | Cấu hình provider production và loại guest khỏi luồng production |
| Người dùng đã đăng nhập nhưng vẫn làm được mọi thao tác | Permission Framework chưa bật, policy allow-all hoặc plugin chưa enforce | Kiểm tra permission backend, policy và enforcement ở plugin |
| Frontend gọi external API bị `401` | Chưa xin delegated token hoặc token hết hạn/sai audience | Kiểm tra provider Auth API, scope và luồng refresh |
| Backend đọc external API được nhưng user không được phép | Backend dùng service credential chung thay user | Chuyển sang delegated access nếu nghiệp vụ cần quyền cá nhân, hoặc enforce permission tại Backstage |
| Backend plugin gọi nhau bị `401` | Thiếu token plugin-to-plugin hoặc sai target plugin ID | Dùng `auth`/`httpAuth` core services và đúng `targetPluginId` |
| CI/CD gọi Backstage bị từ chối | External access token thiếu/sai hoặc restriction không khớp plugin | Kiểm tra subject, token và access restriction; không nới quyền toàn hệ thống |
| Sign-in popup không hoàn tất | Cookie, popup, callback, proxy hoặc TLS cấu hình sai | Kiểm tra browser console, auth backend log và endpoint `/start` của provider |

Khi điều tra, phân loại lỗi theo giai đoạn: **provider authentication → sign-in resolver → Backstage identity → permission decision → credential tới external service → authorization tại hệ thống đích**. Không thay token hoặc tăng scope ngay khi chưa xác định lớp gây lỗi.

## 14. Bài thực hành

Thực hành trong một Backstage development environment hoặc staging có Identity Provider thử nghiệm:

1. Cấu hình một provider sign-in, ví dụ GitHub hoặc Entra ID, với client secret được cấp qua môi trường backend.
2. Đăng ký auth backend và provider module tương ứng.
3. Đồng bộ một User và Group thử nghiệm vào Catalog; xác định entity reference chuẩn và membership.
4. Cấu hình sign-in resolver ánh xạ external identity tới User entity; đăng nhập và kiểm tra identity được tạo.
5. Thử đăng nhập bằng user không nằm trong danh sách cho phép và xác nhận resolver từ chối.
6. Bật Permission Framework trong môi trường thử nghiệm, tạo policy cho phép một nhóm xem Catalog nhưng từ chối thao tác nhạy cảm.
7. Gọi một API external bằng delegated token của user thử nghiệm và so sánh với backend service credential.
8. Tạo một lời gọi plugin-to-plugin bằng `auth` và `httpAuth` core services trong new backend system.
9. Cấp machine token cho CI/CD thử nghiệm, giới hạn nó vào một plugin endpoint và xác nhận token không gọi được plugin khác.
10. Xoay vòng credential, kiểm tra log không lộ secret và xác minh các luồng hợp lệ vẫn hoạt động.

Ghi kết quả:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| Sign-in | Provider xác thực đúng user | ... |
| Identity mapping | User và ownership refs chính xác | ... |
| Negative sign-in | User không được phép bị từ chối | ... |
| Permission policy | Allow/deny đúng hành động và resource | ... |
| Delegated access | External API nhận đúng quyền user | ... |
| Service credential | Backend chỉ có quyền workload cần thiết | ... |
| Plugin-to-plugin auth | Token chỉ hợp lệ với target plugin | ... |
| External machine access | CI/CD chỉ gọi plugin được giới hạn | ... |
| Secret handling | Không có credential trong log hoặc frontend | ... |

## 15. Checklist và tiêu chí hoàn thành

Trước khi đưa authentication và authorization vào production, hãy xác nhận:

- [ ] Chọn provider sign-in phù hợp với identity platform của tổ chức.
- [ ] Guest auth chỉ dùng cho local/development, không dùng làm cơ chế production.
- [ ] Provider module, `auth.environment`, client ID/secret và callback được cấu hình đúng.
- [ ] Sign-in resolver ánh xạ external identity tới một Backstage user identity duy nhất.
- [ ] Resolver kiểm tra danh tính đáng tin cậy; email được xác minh và domain được giới hạn khi cần.
- [ ] User/Group và membership được đồng bộ từ nguồn chuẩn nếu policy cần ownership.
- [ ] Sign-in được phân biệt với delegated external access và backend service credentials.
- [ ] Permission Framework được bật, policy không mặc định allow-all ngoài chủ đích và plugin thực sự enforce.
- [ ] External OAuth token có scope tối thiểu và được dùng đúng audience/resource.
- [ ] Backend plugin-to-plugin auth dùng `auth`/`httpAuth`; không tắt default auth policy để né lỗi.
- [ ] Machine/external caller có subject, token và plugin restrictions phù hợp.
- [ ] Reverse proxy, TLS, callback, cookie và network boundary được cấu hình an toàn.
- [ ] Secret không xuất hiện trong frontend bundle, source, entity metadata hoặc log.
- [ ] Có test cho cả positive/negative access, token expiry, rotation và revoke.

Người học hoàn thành chủ đề **Xác thực — Phân biệt đăng nhập Backstage và ủy quyền truy cập dịch vụ ngoài** khi có thể cấu hình provider và sign-in resolver, giải thích Backstage identity, phân biệt Authentication với Authorization, lựa chọn delegated user access hay backend service credential, và thiết lập xác thực giữa plugin hoặc machine caller. Đây là nền tảng bảo mật để **DEVOPS_BACKSTAGE** cung cấp Catalog, Software Templates, TechDocs và tích hợp DevOps theo đúng danh tính và quyền hạn.

## Tài liệu tham khảo

- [Authentication in Backstage](https://backstage.io/docs/auth/)
- [Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/)
- [Service-to-Service Auth](https://backstage.io/docs/auth/service-to-service-auth/)
- [Backstage Permissions — Overview](https://backstage.io/docs/permissions/overview/)
- [Backstage Permissions — Concepts](https://backstage.io/docs/permissions/concepts/)
- [Backstage Permissions — Getting Started](https://backstage.io/docs/permissions/getting-started/)
- [Backstage Threat Model](https://backstage.io/docs/overview/threat-model/)
