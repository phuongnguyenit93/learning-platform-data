# Xác định ranh giới tin cậy giữa người dùng, plugin và dịch vụ ngoài

## 1. Mục tiêu của việc xác định ranh giới tin cậy

Backstage là cổng thông tin kết nối nhiều nhóm người dùng, plugin frontend/backend, Software Catalog, Scaffolder, Search và các hệ thống như GitHub, GitLab, Argo CD, Kubernetes hoặc CI/CD. Mỗi kết nối mang theo một loại danh tính, quyền và dữ liệu khác nhau. Nếu không xác định rõ ranh giới tin cậy, một request hợp lệ ở một tầng có thể vô tình được xem là được phép ở tầng khác.

Ví dụ, người dùng đã đăng nhập Backstage không đồng nghĩa họ có quyền đọc mọi deployment. Backend plugin có thể được xác thực khi gọi Catalog nhưng điều đó không tự cấp quyền gọi Git provider. Một proxy có thể yêu cầu Backstage token nhưng vẫn chuyển tiếp credential dùng chung tới upstream. Một plugin được cài từ npm có thể chạy cùng quyền truy cập cấu hình và tài nguyên backend của ứng dụng.

Trong module **DEVOPS_BACKSTAGE**, ranh giới tin cậy cần được xác định cho các luồng:

- Người dùng đăng nhập và nhận Backstage identity.
- Frontend plugin gọi backend plugin.
- Backend plugin gọi plugin khác bằng service-to-service authentication.
- Backend plugin gọi dịch vụ ngoài bằng delegated user credential hoặc service credential.
- Plugin đọc/ghi Catalog, tạo tài nguyên qua Scaffolder hoặc đưa dữ liệu vào Search.
- Operator cài plugin, cấu hình secret, network và database.

Mục tiêu là biết ai đang gọi, đang gọi tài nguyên nào, bằng credential nào, quyền được kiểm tra ở đâu và dữ liệu có thể đi tới đâu.

## 2. Ba khái niệm phải tách biệt

Ba khái niệm sau thường bị gọi chung là auth, nhưng giải quyết những vấn đề khác nhau:

| Khái niệm | Câu hỏi | Ví dụ trong Backstage |
| --- | --- | --- |
| Authentication | Request đến từ principal nào? | User token, service token, external access token |
| Authorization | Principal đó được phép làm gì trên tài nguyên nào? | Permission policy, ownership rule, Argo CD RBAC |
| Delegation | Một hệ thống được phép gọi dịch vụ khác thay mặt ai? | OAuth token của người dùng để trigger CI build |

Authentication thành công chỉ xác nhận danh tính. Authorization phải được kiểm tra riêng cho hành động và tài nguyên. Delegation cho phép một ứng dụng sử dụng quyền đã được người dùng cấp cho một dịch vụ bên ngoài; nó không làm cho Backstage user token trở thành credential hợp lệ ở mọi hệ thống.

Ví dụ: user user:default/alex đăng nhập Backstage; backend xác minh token và xác định principal là Alex. Khi Alex mở trang payments-api, plugin vẫn phải kiểm tra quyền đọc deployment của Component. Nếu backend cần gọi Argo CD, nó dùng một token chỉ đọc do backend quản lý hoặc delegated credential phù hợp với chính sách. Ba quyết định này nằm ở ba ranh giới khác nhau.

## 3. Các nhóm tham gia trong trust model của Backstage

Threat Model chính thức của Backstage mô tả bốn nhóm cần phân biệt:

| Nhóm | Mức tin cậy | Trách nhiệm hoặc rủi ro |
| --- | --- | --- |
| Internal user | Đã xác thực và thuộc tổ chức; không được mặc định tin cậy về confidentiality/integrity | Có thể đọc, sửa hoặc kích hoạt hành động ngoài ý muốn nếu permission quá rộng |
| Operator | Người cấu hình và vận hành Backstage; có quyền hệ thống/database | Bảo vệ config, secret, deployment, database và plugin inventory |
| Builder | Người đóng góp code/plugin, nội bộ hoặc bên ngoài | Plugin code có thể có quyền tương đương operator trong runtime |
| External user | Người không thuộc các nhóm trên | Threat Model giả định không có quyền truy cập trực tiếp vào instance; operator phải thực thi ranh giới này |

Một điểm quan trọng: Backstage không sandbox plugin backend. Plugin được cài vào cùng host có thể truy cập tài nguyên runtime và secret mà process được cấp. Vì vậy, việc cài plugin cộng đồng tương tự việc cài một package chạy code trong ứng dụng server của tổ chức; cần review nguồn gốc, dependency và quyền trước khi cài.

Backstage Threat Model hiện mô tả các giả định của Backend System từ phiên bản 1.24 trở lên. Nếu dùng release cũ hoặc kiến trúc backend khác, cần kiểm tra lại cơ chế bảo vệ request của đúng phiên bản.

## 4. Xác định ranh giới theo từng luồng

| Luồng | Principal tại điểm vào | Ranh giới cần kiểm tra | Credential đi tiếp |
| --- | --- | --- | --- |
| Browser → Backstage frontend | Người dùng chưa/đã đăng nhập | Ingress, sign-in, public/protected frontend entry | Session và Backstage identity |
| Frontend → backend plugin | User hoặc service token được gửi theo request | Backend auth policy, route, permission | Backstage credentials |
| Backend plugin → backend plugin | User/service principal được ủy quyền | Target plugin, token audience/target, permission ở plugin nhận | Plugin request token |
| Backend → Git/Argo CD/CI | User-delegated hoặc service principal | Upstream scopes, project, repository, environment | OAuth token hoặc service credential của upstream |
| Scaffolder task → hệ thống đích | Người khởi tạo task cùng task context/secret | Template authorization, action policy, input validation, target allowlist | Credential backend được cấp cho task/action |
| Search collator → nguồn dữ liệu | Service principal của collator | Read-only scope, ACL, dữ liệu được index | Service credential |
| Plugin → database/cache | Backend plugin process | Database/schema/host isolation, query authorization | Database connection của runtime |

Không nên dùng một credential duy nhất cho mọi luồng. Mỗi luồng cần principal, target và scope riêng để khi credential bị lộ hoặc plugin bị xâm nhập, phạm vi ảnh hưởng được giới hạn.

## 5. Sơ đồ ranh giới tin cậy

~~~mermaid
flowchart TD
    USER[Internal user] -->|Sign-in| IDP[Identity provider]
    IDP -->|Resolved Backstage identity| FE[Backstage frontend]
    FE -->|User token| BE[Backstage backend]
    BE --> AUTH[Authentication and permission checks]
    AUTH --> PLUGINS[Backend plugins]
    PLUGINS -->|Target-scoped service token| OTHER[Other Backstage plugins]
    PLUGINS -->|Least-privilege credential| EXT[Git / Argo CD / CI / Kubernetes]
    PLUGINS --> DB[(Database and cache)]
    OP[Operator / builder] -->|Deploy, config, packages| BE
    EDGE[Authenticating ingress / WAF] --> FE
    EDGE --> BE
    EXT -->|Webhook with signature/token| WEBHOOK[Webhook endpoint]
    WEBHOOK --> AUTH
~~~

Sơ đồ thể hiện các ranh giới chính. Trong triển khai thực tế, frontend/backend có thể nằm sau cùng ingress hoặc được tách thành nhiều service. Dù topology thay đổi, vẫn phải xác thực principal ở backend, kiểm tra quyền tại điểm thực thi và giới hạn credential khi gọi upstream.

## 6. Sign-in identity và access delegation là hai mục đích riêng

Backstage auth provider có thể phục vụ hai mục đích:

- **Sign-in:** xác thực người dùng và ánh xạ external identity thành Backstage user identity.
- **Access delegation:** xin quyền truy cập dịch vụ bên ngoài thay mặt người dùng, ví dụ GitHub hoặc CI.

Một provider được cài không có nghĩa nó tự động cho phép sign-in. Muốn dùng provider để đăng nhập, phải cấu hình sign-in resolver. Resolver quyết định external account nào tương ứng với Backstage user nào. Đây là một điểm kiểm soát quyền truy cập vào portal.

Trong phần lớn tổ chức, nên có một sign-in resolver cho mỗi provider và hạn chế số phương thức sign-in. Nếu cùng một người có thể đăng nhập bằng nhiều provider, các provider phải ánh xạ về cùng Backstage identity. Ánh xạ không nhất quán có thể tạo hai identity cho một người hoặc cho phép account linking sai.

## 7. Backstage user identity và ownership claims

Backstage user identity gồm:

- User entity reference duy nhất, ví dụ user:default/alex.
- Ownership references, ví dụ user:default/alex, group:default/platform-team.

Backstage token xác định user principal. Ownership references giúp các plugin và permission policy biết user tuyên bố thuộc nhóm hoặc sở hữu những entity nào. Chúng là input cho authorization; không nên tự xem một chuỗi owner trong Catalog là bằng chứng quyền truy cập mà không có policy kiểm tra.

Trong New Backend System, dùng httpAuth để lấy credentials đã được xác minh và userInfo để đọc ownership references của user. userInfo chỉ nhận user principal; nếu endpoint cũng chấp nhận service principal, hãy kiểm tra principal type trước khi gọi.

Ví dụ:

~~~ts
const credentials = await httpAuth.credentials(req, {
  allow: ['user'],
});

const user = await userInfo.getUserInfo(credentials);

logger.info('Authenticated user request', {
  userEntityRef: user.userEntityRef,
});
~~~

Không tự giải mã JWT rồi tin các claim mà không xác minh chữ ký. Không dùng email, display name hoặc username rút gọn làm authorization key nếu hệ thống cần entity reference canonical.

## 8. Guest identity chỉ phù hợp cho phát triển

Backstage app mới tạo có thể dùng guest provider để chạy nhanh local. Guest provider khiến nhiều người dùng cùng chia sẻ một identity guest; đây là tiện ích phát triển và không an toàn cho production.

Trước khi triển khai:

- Chọn provider đăng nhập phù hợp với IdP của tổ chức.
- Cấu hình sign-in resolver ánh xạ external account tới Backstage user.
- Đồng bộ User và Group entities từ nguồn nhân sự/identity có thẩm quyền.
- Xác minh user bị khóa hoặc rời tổ chức không thể tiếp tục đăng nhập.
- Kiểm tra ownership references sau khi đổi nhóm hoặc đổi tên user.
- Tránh bật tùy chọn nguy hiểm cho phép sign-in khi user không tồn tại trong Catalog nếu chưa có quy trình kiểm soát onboarding riêng.

Không dùng guest làm principal chung cho developer, bot, webhook và operator. Các actor này cần identity riêng để permission, audit và revoke hoạt động chính xác.

## 9. Backend auth policy và xác thực request

Với New Backend System, các request tới backend plugin mặc định cần credentials hợp lệ thuộc user hoặc service principal. Backend framework xác minh token trước khi route xử lý. Plugin dùng coreServices.httpAuth khi cần đọc principal hoặc giới hạn endpoint chỉ nhận một loại principal.

Ví dụ chỉ cho phép user gọi endpoint:

~~~ts
const credentials = await httpAuth.credentials(req, {
  allow: ['user'],
});
~~~

Nếu endpoint chỉ dành cho service-to-service, thiết kế route và policy để chấp nhận service credentials theo đúng luồng. Không biến mọi route thành public chỉ vì một webhook hoặc integration đang gặp lỗi xác thực.

Không bật cấu hình backend.auth.dangerouslyDisableDefaultAuthPolicy trong production. Tắt default auth policy khiến backend không còn chặn request không xác thực ở lớp mặc định và làm suy yếu cả luồng gọi giữa plugins. Nếu cần tích hợp caller bên ngoài, cấu hình external access có scope và restrictions rõ ràng.

## 10. Authentication không thay thế permission check

Backend auth policy trả lời request có credential hợp lệ không. Permission Framework trả lời principal có được thực hiện hành động hay không.

Ví dụ một user có thể đăng nhập thành công nhưng không được phép:

- Xem trạng thái deployment của service thuộc nhóm khác.
- Tạo repository trong organization.
- Chạy template tạo resource production.
- Đọc tài liệu vận hành có giới hạn truy cập.
- Gọi action thay đổi cấu hình hoặc restart workload.

Permission check phải nằm ở backend route/service thực thi hành động. Việc frontend ẩn tab hoặc disable button chỉ cải thiện UX; caller vẫn có thể gửi HTTP request trực tiếp.

## 11. Kiểm tra quyền bằng Permissions Service

Backend plugin có thể inject coreServices.permissions và coreServices.httpAuth. Ví dụ dưới đây là phần kiểm tra nằm bên trong route handler; hai service đã được inject trong registerInit, còn myDeploymentReadPermission là permission do plugin khai báo:

~~~ts
import { NotAllowedError } from '@backstage/errors';
import { AuthorizeResult } from '@backstage/plugin-permission-common';

// myDeploymentReadPermission là permission do plugin định nghĩa.
const credentials = await httpAuth.credentials(req);
const [decision] = await permissions.authorize(
  [{ permission: myDeploymentReadPermission }],
  { credentials },
);

if (decision.result !== AuthorizeResult.ALLOW) {
  throw new NotAllowedError(
    'Bạn không có quyền xem thông tin triển khai này',
  );
}
~~~

Ví dụ trên minh họa basic permission. Với resource permission, policy có thể trả CONDITIONAL; plugin phải áp dụng resource-specific authorization/filtering theo hướng dẫn của Permission Framework thay vì chỉ kiểm tra một kết quả ALLOW/DENY chung.

Nếu plugin chưa tích hợp Permission Framework, logic authorization vẫn phải được thực hiện ở backend service. Tuy nhiên, permission framework giúp policy tập trung và có thể được cấu hình bởi integrator.

## 12. Ownership không tự động là quyền

Catalog entity thường có spec.owner, nhưng field này là metadata ownership. Nó không tự động bảo vệ mọi API của plugin.

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  owner: group:default/payments-team
  lifecycle: production
~~~

Để dùng owner trong authorization, plugin cần:

1. Xác định user principal và ownership references từ credentials đã xác minh.
2. Đọc entity từ Catalog qua API/service được phép.
3. Xác định owner reference và các quan hệ được policy công nhận.
4. Áp dụng permission rule cho đúng hành động và entity.
5. Từ chối nếu entity thiếu owner, owner không hợp lệ hoặc quan hệ không xác định theo chính sách.

Không tin owner do người dùng truyền trong query/body. Cũng không coi spec.owner là dữ liệu bất biến: Catalog entity có thể được cập nhật từ SCM hoặc provider. Nếu owner là căn cứ quyền, phải bảo vệ nguồn dữ liệu và quy trình thay đổi metadata.

## 13. Backend-to-backend authentication

Khi backend plugin gọi plugin khác, dùng Auth Service để tạo plugin request token có target plugin cụ thể. Nếu request bắt đầu từ một user request, nên giữ nguyên principal của người gọi bằng onBehalfOf.

~~~ts
const credentials = await httpAuth.credentials(req);

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: credentials,
  targetPluginId: 'catalog',
});

const catalogUrl = await discovery.getBaseUrl('catalog');
const response = await fetch(catalogUrl + '/entities/by-query', {
  headers: {
    Authorization: 'Bearer ' + token,
  },
});
~~~

Nếu tác vụ chạy hoàn toàn dưới identity của service, dùng auth.getOwnServiceCredentials() làm onBehalfOf. Token được tạo cho plugin đích và phải được truyền nguyên vẹn trong Authorization header.

Không tự ký JWT, không tự tạo token không có target và không tái sử dụng token cho một plugin khác. Không tắt default auth policy để thay thế service-to-service authentication.

## 14. External access cho webhook và công cụ bên ngoài

Caller bên ngoài như CI webhook, automation hoặc script vận hành không sử dụng plugin-to-plugin auth nội bộ. Backstage hỗ trợ external access mechanisms như static token hoặc JWKS.

Ví dụ static token chỉ cho phép gọi Events plugin:

~~~yaml
backend:
  auth:
    externalAccess:
      - type: static
        options:
          token: ${CICD_EVENTS_TOKEN}
          subject: cicd-completion-events
        accessRestrictions:
          - plugin: events
~~~

Token phải đủ dài, được lưu trong secret manager, có quy trình rotation/revocation và chỉ cấp cho integration cần thiết. accessRestrictions giới hạn token vào plugin cụ thể; nếu không có restriction, external access method có thể có quyền rộng hơn dự kiến.

JWKS phù hợp khi caller có hệ thống phát hành JWT riêng. Khi cấu hình, xác minh issuer, audience, algorithm và key rotation. Không chỉ kiểm tra chữ ký; token phải đúng issuer và intended audience.

## 15. Chọn credential khi gọi dịch vụ ngoài

Backend plugin có thể gọi upstream bằng hai mô hình:

| Mô hình | Credential | Khi phù hợp |
| --- | --- | --- |
| User delegation | OAuth/access token của user được cấp cho provider | Hành động phải phản ánh quyền cá nhân, ví dụ trigger pipeline dưới danh nghĩa user |
| Service identity | Token/service account của backend plugin | Tác vụ nền, đọc trạng thái chung hoặc thao tác do platform team quản lý |

Chọn mô hình theo yêu cầu nghiệp vụ và audit. Không dùng Backstage JWT làm GitHub/Argo CD token trừ khi upstream được thiết kế để xác minh đúng token đó. Không chuyển tiếp một service token quyền rộng tới browser.

Credential của upstream nên có scope tối thiểu: repository cụ thể, Argo CD project cụ thể, Kubernetes namespace cụ thể hoặc chỉ quyền đọc. Tách token theo môi trường và integration để có thể thu hồi độc lập.

## 16. Proxy là một ranh giới bảo mật

Backstage Proxy cho phép frontend gọi một upstream qua backend, nhưng proxy không tự thực hiện authorization nghiệp vụ của hệ thống đích. Cấu hình mặc định credentials: require yêu cầu Backstage user hoặc service credentials; credentials đó không được forward tới upstream.

Ví dụ endpoint chỉ đọc:

~~~yaml
proxy:
  endpoints:
    /deployment-read:
      target: https://deployment-api.internal.example/v1
      credentials: require
      allowedMethods:
        - GET
~~~

Các giá trị credentials:

| Giá trị | Hành vi |
| --- | --- |
| require | Yêu cầu Backstage credentials; không forward chúng tới target |
| forward | Yêu cầu Backstage credentials và forward tới target |
| dangerously-allow-unauthenticated | Không yêu cầu Backstage credentials; target tự xử lý auth nếu có |

Chỉ mở allowedMethods và allowedHeaders thật sự cần. Header như Authorization không được forward mặc định; nếu bật, cần hiểu credential nào sẽ tới upstream. Tránh forward cookie, identity headers hoặc Backstage token tới hệ thống bên ngoài nếu chưa có thiết kế xác thực rõ ràng.

Nếu backend.auth.dangerouslyDisableDefaultAuthPolicy bật, credentials của proxy không còn bảo vệ route theo cách bình thường; mọi endpoint có thể hoạt động như dangerously-allow-unauthenticated.

## 17. SSRF và kiểm soát URL đọc từ bên ngoài

Các chức năng đọc URL, fetch metadata hoặc proxy có thể bị lạm dụng để truy cập dịch vụ nội bộ. Ví dụ attacker đăng ký entity với URL trỏ tới cloud instance metadata endpoint, internal admin API hoặc địa chỉ IP trong private network.

Để giảm rủi ro:

- Dùng allowlist host cho URL Reader và nguồn SCM được phép.
- Không cho người dùng nhập URL tùy ý rồi backend fetch trực tiếp.
- Chặn loopback, link-local, private ranges và cloud metadata endpoints nếu không phải nguồn được cho phép.
- Validate scheme, hostname, redirect target và DNS resolution theo chính sách.
- Giới hạn outbound egress ở network layer; allowlist trong app không thay thế network policy.
- Đặt timeout, giới hạn kích thước response và số lần redirect.
- Với proxy, khai báo target tĩnh do operator kiểm soát; không tạo proxy endpoint từ request parameter.

Backstage Threat Model nhấn mạnh backend.reading.allow vì URL Reader có thể đọc nội dung từ host mà backend truy cập được. Không cho phép rộng tới metadata endpoints hoặc dịch vụ chứa thông tin nhạy cảm.

## 18. Plugin không phải sandbox

Một backend plugin chạy trong cùng process/host thường không có ranh giới bảo mật với plugin khác. Plugin có thể truy cập:

- Cấu hình backend mà process được cấp.
- Environment variables và secret mount của runtime.
- Network routes mà host/container được phép truy cập.
- Shared database, cache và các core services.
- File và tài nguyên khác theo quyền OS/container.

Vì vậy, plugin từ npm hoặc source bên ngoài cần được vet như code chạy trong backend production. Kiểm tra repository, maintainer, release history, license, transitive dependencies, install scripts, quyền truy cập và security advisories.

Nếu cần cô lập plugin có mức rủi ro khác nhau, có thể triển khai ở backend service/host riêng, cấp database và credentials riêng, giới hạn network và chỉ expose API cần thiết. Chỉ tách process nhưng vẫn dùng chung database hoặc secret có thể không tạo được ranh giới thực chất.

## 19. Shared database và shared resources

Backstage Threat Model chỉ ra rằng các plugin trên cùng host hoặc có quyền truy cập database logic của nhau không được xem là bị cô lập. Plugin có quyền truy cập database của plugin khác nên được coi là có khả năng truy cập dữ liệu của plugin đó.

Ví dụ tách Auth và Catalog thành hai host nhưng vẫn cấp cho Catalog credentials truy cập database Auth không tạo ranh giới database. Tương tự, shared cache hoặc shared resource cũng có thể làm suy yếu isolation.

Nếu dữ liệu có mức nhạy cảm khác nhau:

- Dùng database/schema và credential tách biệt theo service khi kiến trúc cho phép.
- Không cấp database credential rộng cho plugin không cần.
- Dùng network policy để giới hạn kết nối database.
- Tránh lưu token hoặc secret trong shared cache.
- Phân loại dữ liệu và định nghĩa owner cho từng plugin/database.
- Audit truy cập và rotation credentials.

## 20. Quản lý secret và cấu hình

Frontend bundle là tài nguyên công khai đối với người truy cập bundle. Không đặt secret trong frontend config, React source, catalog-info.yaml, template parameter mặc định hoặc Search document.

Đăng nhập không tự bảo vệ frontend bundle khỏi truy cập trực tiếp. Backstage có hướng dẫn experimental public entry point để tách bundle công khai (ví dụ trang đăng nhập) khỏi bundle chính chỉ dành cho người đã xác thực. Đây là biện pháp bảo vệ tài nguyên frontend; backend routes vẫn phải tự xác thực và kiểm tra quyền.

Secret nên:

- Được lưu trong secret manager hoặc hệ thống secret của môi trường triển khai.
- Được inject vào backend qua environment/config reference.
- Có scope tối thiểu, thời hạn và quy trình rotation.
- Tách biệt giữa development, sandbox, staging và production.
- Không xuất hiện trong log, error response, task output hoặc browser network payload.

Ví dụ backend config tham chiếu biến môi trường:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_READ_TOKEN}
~~~

Biến trên là placeholder; token thật được cấp ở runtime. Không commit giá trị secret vào app-config.yaml hoặc file cấu hình môi trường.

## 21. Ranh giới tin cậy của Scaffolder

Software Template là dữ liệu có thể kích hoạt hành động. Người có quyền sửa template có thể thay đổi steps, parameters và action được gọi. Custom action có thể ghi file, tạo repository, gọi cloud API hoặc thay đổi deployment.

Các lớp kiểm soát:

1. Giới hạn ai được đăng ký, sửa và publish template.
2. Bật Scaffolder authorization cho việc tạo task và thực thi action nhạy cảm.
3. Validate input ở action handler; không tin giá trị chỉ vì JSON Schema đã khai báo.
4. Giới hạn target project, namespace, repository và cloud account bằng allowlist.
5. Dùng resolveSafeChildPath cho file path trong workspace.
6. Cấp secret qua Scaffolder task environment ở backend; không đưa secret vào form hoặc output.
7. Dùng idempotency/checkpoint cho side effects và ghi audit event.
8. Không cho template không tin cậy dùng service credential production.

Ví dụ Scaffolder hỗ trợ defaultEnvironment.secrets để cung cấp secret cho action. Secret được giữ ở backend task context; không render vào frontend parameters hoặc ctx.output.

## 22. Ranh giới tin cậy của Software Catalog

Catalog entity có thể đến từ Git repository, provider, webhook hoặc đăng ký thủ công. Vì thế, entity YAML và annotations là input từ nguồn khác, không phải mọi giá trị đều đã được tin cậy.

Kiểm soát nên bao gồm:

- Chỉ chấp nhận Catalog locations/SCM hosts được phép.
- Xác định nguồn nào có quyền tạo, cập nhật hoặc xóa entity.
- Kiểm tra ownership và namespace theo policy.
- Không dùng annotation để truyền secret hoặc credential.
- Không thực thi URL/script được nhúng trong entity.
- Validate custom fields mà plugin sử dụng để gọi API.
- Theo dõi thay đổi spec.owner, lifecycle, system và integration annotations.

Nếu plugin dùng annotation để ánh xạ entity tới Argo CD Application, chỉ cho phép format và project/instance đã được quản trị viên duyệt. Không để entity tùy ý trỏ tới production Application hoặc cluster khác.

## 23. Ranh giới tin cậy của Search

Search collator có thể đọc dữ liệu từ runbook service, ticket system, SCM hoặc deployment platform rồi đưa vào index. Khi đã index, nội dung có thể được tìm kiếm qua một giao diện chung.

Nếu nguồn dữ liệu có ACL riêng, collator phải giữ được ranh giới đó. Không index toàn bộ tài liệu private rồi chỉ ẩn kết quả ở frontend bằng filter tự viết. Xác định cơ chế authorization của Search và nguồn, hoặc chỉ index tập dữ liệu đã được phép công khai cho toàn bộ nhóm người dùng portal.

Không index:

- Token, private key, password hoặc secret.
- Nội dung log có dữ liệu cá nhân/production nhạy cảm nếu không cần thiết.
- Tài liệu mà user portal không có quyền đọc.
- URL có thể dẫn tới host không tin cậy.

Kiểm tra ACL khi dữ liệu thay đổi quyền, bị xóa hoặc owner thay đổi. Đặt lịch reindex phù hợp và có quy trình xóa document đã mất quyền truy cập.

## 24. Webhook từ hệ thống bên ngoài

Webhook thường đi từ Git provider, CI/CD hoặc Argo CD tới Backstage. Endpoint webhook cần một cơ chế external authentication được thiết kế riêng:

- Dùng HMAC signature hoặc token theo khả năng của nguồn.
- Xác minh chữ ký trên raw request body trước khi xử lý.
- Kiểm tra timestamp/nonce để giảm replay attack nếu protocol hỗ trợ.
- Giới hạn endpoint chỉ nhận đúng plugin/event type.
- Validate payload schema và repository/project identity.
- Idempotency key để không xử lý event lặp.
- Rate limit, body size limit và timeout.
- Không tin user, owner hoặc environment trong payload nếu không được xác minh.

Nếu dùng backend.auth.externalAccess, cấp static/JWKS credential với accessRestrictions giới hạn plugin nhận event. Không dùng token của operator cho webhook CI.

## 25. Network, ingress và egress

Backstage được thiết kế chủ yếu cho môi trường được bảo vệ. Threat Model khuyến nghị operator đảm bảo external users không truy cập trực tiếp instance và có thể đặt Backstage sau authenticating proxy như ALB, IAP hoặc Cloudflare Access.

Các lớp network nên được thiết kế:

| Lớp | Kiểm soát |
| --- | --- |
| Edge/Ingress | Authentication, WAF, TLS termination, request size và rate limit |
| Frontend | Chỉ expose assets/entry point phù hợp; không nhúng secret |
| Backend | Không public trực tiếp nếu ingress là điểm vào bắt buộc; xác thực request |
| Egress | Allowlist host/port của Git, Argo CD, Kubernetes API, CI và identity provider |
| Database/cache | Private network, service identity riêng, không expose public |
| Admin access | VPN/bastion, MFA và audit cho operator |

Backstage chỉ cung cấp khả năng chống DoS ở mức cơ bản. Operator cần bảo vệ ingress, giới hạn request, concurrency, body size và upstream calls để một user hoặc integration không thể làm cạn tài nguyên portal.

## 26. TLS, CORS và header forwarding

TLS bảo vệ dữ liệu trên đường truyền; CORS chỉ điều khiển browser có được đọc response cross-origin hay không. CORS không thay thế authentication hoặc authorization.

Nguyên tắc:

- Dùng HTTPS cho frontend, backend và upstream có credential/dữ liệu nhạy cảm.
- Xác minh certificate chain; không tắt TLS verification trong production.
- Chỉ cho phép origin cần thiết trong CORS.
- Không dùng wildcard origin cùng credentials.
- Không forward cookie, Authorization hoặc identity headers tới host không được duyệt.
- Kiểm tra proxy và ingress có ghi đè header do client tự gửi hay không.
- Không tin X-Forwarded-User, X-Forwarded-Email hoặc IP header nếu chúng không được tạo bởi proxy tin cậy và được xác minh.

Khi dùng proxy, chỉ thêm header vào allowedHeaders sau khi xác định chính xác header được gửi tới target và dữ liệu trả về có thể được forward ngược về browser.

## 27. Audit log và khả năng truy vết

Các hành động ảnh hưởng dữ liệu hoặc hạ tầng cần có audit trail. Nên ghi nhận:

- Principal: user hoặc service identity.
- Action: hành động đã thực hiện.
- Resource: entity, repository, project, namespace hoặc Application.
- Target system/environment.
- Kết quả allow/deny/success/failure.
- Timestamp và request/correlation ID.
- Nguồn gọi: UI, Scaffolder task, webhook hoặc scheduled job.

Không ghi raw token, cookie, password, private key hoặc toàn bộ payload nhạy cảm. Audit log cần có retention, quyền đọc và cơ chế chống sửa/xóa phù hợp với yêu cầu tổ chức.

Đối với Scaffolder, ghi task ID và action ID để liên kết với task log. Với backend-to-backend, ghi plugin caller và target plugin. Với external API, ghi upstream name và status code thay vì credential hoặc response body thô.

## 28. Threat modeling theo luồng dữ liệu

Trước khi thêm plugin hoặc integration, mô tả:

1. **Asset:** dữ liệu hoặc hành động cần bảo vệ, ví dụ production deployment, Git token, private runbook.
2. **Actor:** user, operator, builder, service account, webhook hoặc external user.
3. **Entry point:** sign-in, frontend route, backend API, proxy, webhook, Catalog provider.
4. **Trust boundary:** nơi principal, credential hoặc dữ liệu chuyển từ miền này sang miền khác.
5. **Threat:** spoofing, tampering, repudiation, information disclosure, denial of service hoặc elevation of privilege.
6. **Control:** authentication, permission, validation, allowlist, network policy, audit, rate limit.
7. **Evidence:** test case, config review, log hoặc kiểm thử bảo mật xác nhận control hoạt động.

Ví dụ threat review cho một Deployment panel:

| Threat | Kịch bản | Control |
| --- | --- | --- |
| Spoofing | Caller giả user bằng header tự gửi | Xác minh Backstage token tại backend; chỉ tin header từ ingress tin cậy |
| Tampering | Catalog annotation đổi sang production Application | Allowlist instance/project và kiểm tra mapping phía backend |
| Repudiation | Không biết ai đã trigger deployment | Audit principal, action, resource, task/request ID |
| Information disclosure | User đọc deployment của team khác | Permission resource/ownership check ở backend |
| Denial of service | User gọi endpoint liên tục hoặc upstream chậm | Rate limit, timeout, concurrency limit và ingress protection |
| Elevation of privilege | Scaffolder action dùng service token quyền admin | Permission action, allowlist target và token scope tối thiểu |

## 29. Checklist khi thêm plugin hoặc integration mới

Trước khi cài hoặc bật plugin, hãy trả lời:

- Plugin chạy ở frontend, backend hay cả hai?
- Ai duy trì package và có thể review source/dependency không?
- Plugin có đọc config, secret, filesystem, database hoặc network không?
- Plugin gọi backend nào và bằng principal nào?
- Route có authentication mặc định không?
- Permission nào bảo vệ hành động và resource?
- Credential upstream là delegated user token hay service token?
- Credential có scope tối thiểu, expiry, rotation và revoke không?
- Có URL do user/entity cung cấp được backend fetch không?
- Có proxy endpoint nào forward header hoặc method ghi không?
- Dữ liệu được đưa vào Catalog/Search có ACL hoặc secret không?
- Có audit log, rate limit, timeout và incident owner không?
- Plugin có cần deployment riêng để tạo isolation không?

Nếu chưa trả lời được câu hỏi về secret, database, network hoặc quyền upstream, chưa nên bật plugin trong production.

## 30. Troubleshooting các vấn đề ranh giới tin cậy

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| User đăng nhập được nhưng API trả 401 | Frontend không gửi Backstage token hoặc backend auth policy sai | Dùng Fetch API/credentials flow và kiểm tra auth provider |
| User đăng nhập được nhưng nhận 403 | Permission policy từ chối hoặc thiếu ownership claim | Kiểm tra principal, userInfo, permission và resource rule |
| Guest user xem được dữ liệu production | Guest provider hoặc policy quá rộng | Bỏ guest ở production và kiểm tra sign-in resolver |
| Service token gọi được plugin ngoài dự kiến | External access thiếu accessRestrictions | Giới hạn target plugin và rotate token |
| Plugin A gọi Plugin B nhận 401 | Thiếu plugin request token hoặc targetPluginId sai | Dùng Auth Service với đúng target plugin |
| Proxy route gọi được khi chưa đăng nhập | dangerously-allow-unauthenticated hoặc default auth policy bị tắt | Kiểm tra credentials và auth policy |
| Upstream nhận Backstage token ngoài ý muốn | credentials: forward hoặc allowedHeaders quá rộng | Chuyển về require, bỏ Authorization khỏi allowlist |
| Backend fetch được cloud metadata | URL Reader allowlist hoặc egress quá rộng | Siết backend.reading.allow và network egress |
| Plugin mới đọc được secret không liên quan | Plugin cùng process/host hoặc shared config | Review plugin; tách deployment và secret scope |
| User đổi query để đọc entity khác | Authorization chỉ nằm ở UI | Kiểm tra permission tại backend cho từng resource |
| Search trả tài liệu user không được xem | Collator index dữ liệu vượt ACL nguồn | Giới hạn tập dữ liệu hoặc triển khai authorization đúng |
| Webhook bị phát lại | Không kiểm tra signature/timestamp/idempotency | Thêm signature verification, replay defense và deduplication |

Thứ tự điều tra nên là **principal → credential validation → target → permission → resource ownership/ACL → proxy/network → upstream credential → audit log**.

## 31. Bài thực hành

Thiết kế trust boundary cho một Deployment panel trong DEVOPS_BACKSTAGE:

1. Vẽ luồng user đăng nhập qua IdP và sign-in resolver.
2. Xác định Backstage user entity reference và ownership references.
3. Tạo backend route đọc deployment status, chỉ chấp nhận user credentials.
4. Định nghĩa permission cho hành động đọc deployment và kiểm tra tại backend.
5. Kiểm tra ownership của Component bằng nguồn Catalog tin cậy.
6. Cấu hình backend service credential read-only cho Argo CD sandbox.
7. Nếu backend gọi Catalog, dùng plugin request token có target catalog.
8. Thử gọi route bằng user không có quyền và service principal không được chấp nhận.
9. Cấu hình proxy chỉ đọc với credentials require và allowedMethods GET.
10. Thử webhook CI bằng external access token chỉ giới hạn Events plugin.
11. Kiểm tra không có secret trong frontend bundle, Catalog entity, task output hoặc logs.
12. Thử URL Reader với host ngoài allowlist và xác nhận bị từ chối.
13. Kiểm tra audit record cho user request, Scaffolder task và webhook.
14. Viết threat table cho spoofing, tampering, disclosure, DoS và privilege escalation.

Bảng ghi nhận:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| User identity | Resolver ánh xạ đúng user và ownership | ... |
| Backend authentication | Route chỉ nhận principal phù hợp | ... |
| Authorization | User không có quyền bị từ chối ở backend | ... |
| Service-to-service | Token target đúng plugin | ... |
| External access | Webhook token giới hạn đúng plugin | ... |
| Upstream credential | Argo CD token read-only và scope hẹp | ... |
| Proxy | Chỉ route/method/header đã duyệt được forward | ... |
| SSRF | Host không được phép bị chặn | ... |
| Secret handling | Không lộ secret qua frontend/log/response | ... |
| Audit | Có principal, action, resource và request ID | ... |

## 32. Checklist production

- [ ] Threat model xác định user, operator, builder, service principal và external caller.
- [ ] External users không thể truy cập trực tiếp Backstage instance ngoài thiết kế ingress.
- [ ] Guest provider chỉ dùng trong môi trường phát triển.
- [ ] Sign-in resolver ánh xạ external identity tới Backstage user một cách nhất quán.
- [ ] Không bật backend.auth.dangerouslyDisableDefaultAuthPolicy.
- [ ] Backend routes yêu cầu user/service credentials theo đúng use case.
- [ ] Authentication và authorization được kiểm tra riêng.
- [ ] Permission được enforce ở backend, không chỉ ẩn UI.
- [ ] Ownership claims và Catalog metadata có nguồn tin cậy.
- [ ] Plugin-to-plugin calls dùng Auth Service và target plugin ID.
- [ ] External access token có scope, expiry, rotation và access restrictions.
- [ ] Upstream credential có least privilege và tách theo môi trường.
- [ ] Proxy dùng credentials require nếu không có yêu cầu khác.
- [ ] allowedMethods và allowedHeaders được giới hạn.
- [ ] Không forward cookie/Authorization/identity headers tới target ngoài nếu chưa review.
- [ ] URL Reader và outbound fetch dùng allowlist; có bảo vệ SSRF.
- [ ] Plugin bên thứ ba được review source, maintainer, license và dependencies.
- [ ] Plugin có mức rủi ro cao được cân nhắc tách deployment/database/network.
- [ ] Secret chỉ ở backend/secret manager, không nằm trong frontend hoặc Catalog.
- [ ] Scaffolder action có permission, validation, target allowlist và audit.
- [ ] Search collator không index nội dung vượt quá quyền đọc.
- [ ] Webhook xác minh signature/token, chống replay và giới hạn plugin đích.
- [ ] TLS, ingress authentication, egress policy và rate limiting được cấu hình.
- [ ] Logs/audit không chứa credential hoặc payload nhạy cảm.
- [ ] Có owner, runbook, quy trình revoke credential và xử lý sự cố.

Người học hoàn thành chủ đề **Bảo mật — Xác định ranh giới tin cậy giữa người dùng, plugin và dịch vụ ngoài** khi có thể mô tả principal và credential của từng luồng, phân biệt authentication với authorization/delegation, bảo vệ backend route và plugin-to-plugin calls, giới hạn quyền của proxy/upstream, kiểm soát plugin supply chain và dữ liệu Catalog/Search/Scaffolder. Đây là nền tảng để **DEVOPS_BACKSTAGE** kết nối hệ sinh thái DevOps mà vẫn giữ được confidentiality, integrity, auditability và khả năng giới hạn phạm vi ảnh hưởng khi một thành phần gặp sự cố.

## Tài liệu tham khảo

- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/)
- [Backstage — Authentication](https://backstage.io/docs/auth/)
- [Backstage — Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/)
- [Backstage — Service-to-Service Auth](https://backstage.io/docs/auth/service-to-service-auth/)
- [Backstage — Auth Service](https://backstage.io/docs/backend-system/core-services/auth/)
- [Backstage — HTTP Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
- [Backstage — User Info Service](https://backstage.io/docs/backend-system/core-services/user-info/)
- [Backstage — Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/)
- [Backstage — Permission Framework Overview](https://backstage.io/docs/permissions/overview/)
- [Backstage — Proxying](https://backstage.io/docs/plugins/proxying/)
- [Backstage — Enabling a Public Entry Point](https://backstage.io/docs/tutorials/enable-public-entry/)
- [Backstage — Scaffolder Backend Configuration](https://backstage.io/api/stable/modules/_backstage_plugin-scaffolder-backend.html)
