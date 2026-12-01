# Quản lý chính sách xác thực endpoint, CORS và kênh truy cập production

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Bảo mật  
> **Mục tiêu:** Thiết kế đường truy cập an toàn cho Backstage bằng cách kết hợp authentication, authorization, endpoint auth policy, CORS và network ingress. Bài học hướng dẫn phân loại các kênh truy cập từ trình duyệt, backend plugin, CI/CD và operator; cấu hình CORS đúng origin; bảo vệ endpoint trong New Backend System; và triển khai portal production sau reverse proxy/TLS.

## 1. Backstage cần được đặt trong một ranh giới tin cậy rõ ràng

Backstage là developer portal có thể truy cập nhiều nguồn dữ liệu nội bộ: Software Catalog, SCM, CI/CD, cloud, Kubernetes, tài liệu kỹ thuật và hệ thống quản trị. Một người dùng đăng nhập có thể nhìn thấy dữ liệu hoặc kích hoạt thao tác mà họ không thể gọi trực tiếp ở từng hệ thống nguồn.

Vì vậy, bảo mật portal phải bảo vệ cả ba lớp:

- **Danh tính và quyền:** xác định caller là ai, token có hợp lệ không và caller được phép làm gì.
- **Đường truy cập HTTP:** endpoint nào được gọi từ trình duyệt, service hoặc bên ngoài; origin nào được browser đọc response.
- **Ranh giới mạng production:** chỉ cho traffic cần thiết đi qua ingress/reverse proxy, giới hạn đường vào backend và bảo vệ dịch vụ phụ trợ.

Backstage được thiết kế để chạy trong một môi trường được bảo vệ. Threat model của dự án giả định external user không có quyền truy cập trực tiếp vào instance. Một reverse proxy có authentication, VPN hoặc lớp access gateway như AWS ALB, GCP IAP hay Cloudflare Access có thể là lớp bảo vệ bổ sung.

Không xem màn hình Sign In là ranh giới mạng. Cần bảo vệ endpoint và hạ tầng ngay cả khi người dùng chưa tải giao diện portal.

## 2. Phân biệt authentication, authorization, CORS và network access

Bốn cơ chế thường bị nhầm lẫn:

| Cơ chế | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| Authentication | Caller là ai? Credential có hợp lệ không? | OIDC sign-in, Backstage user token, service token |
| Authorization | Caller được phép làm hành động nào trên resource nào? | User có quyền tạo production deployment không? |
| CORS | JavaScript từ browser origin nào được đọc response cross-origin? | Portal tại https://portal.example.com gọi API ở origin khác |
| Network access | Kết nối có được phép tới host/port/service không? | Ingress public, backend service private, database chỉ nhận kết nối nội bộ |

CORS không xác thực caller và không thay thế permission policy. Một request từ curl, server-to-server client hoặc script ngoài browser không bị browser CORS enforcement chặn. Ngược lại, một request có CORS hợp lệ vẫn có thể bị Backstage trả 401 hoặc 403.

Network policy/firewall quyết định ai có thể kết nối tới backend. Authentication và authorization quyết định caller đã kết nối được phép làm gì. Production cần cả hai lớp.

## 3. Hiểu default authentication policy của New Backend System

New Backend System của Backstage áp dụng default auth policy cho HTTP route: request phải có credential Backstage hợp lệ và mặc định chấp nhận user hoặc service credentials, không chấp nhận limited access token cho route thông thường.

Điều này giúp các backend plugin mới được bảo vệ ngay cả khi router không tự viết middleware kiểm tra token. Plugin đăng ký route qua coreServices.httpRouter; framework thực hiện authentication policy trước khi request đến handler.

Có thể vô hiệu hóa hành vi mặc định bằng cấu hình:

~~~yaml
backend:
  auth:
    dangerouslyDisableDefaultAuthPolicy: true
~~~

Không bật cờ này trong production. Khi tắt, request không xác thực có thể đi tới plugin và mỗi plugin phải tự chịu trách nhiệm bảo vệ toàn bộ route. Việc vô hiệu hóa cũng ảnh hưởng đến token service-to-service giữa các plugin.

Ứng dụng dùng backend cũ hoặc plugin chưa được migrate có thể có hành vi khác. Kiểm tra phiên bản Backstage và mô hình backend thực tế trước khi kết luận một route đã được bảo vệ.

## 4. Cấu hình sign-in provider và danh tính người dùng

Backstage hỗ trợ nhiều authentication provider như GitHub, GitLab, Google, Microsoft, Okta và OIDC. Provider có thể dùng để đăng nhập Backstage hoặc cấp quyền truy cập tài nguyên bên thứ ba. Hai mục đích này có thể dùng chung provider nhưng là hai luồng khác nhau.

Một cấu hình production cần:

- Chọn provider doanh nghiệp phù hợp với identity provider của tổ chức.
- Cấu hình callback/redirect URL chính xác theo origin mà người dùng truy cập.
- Dùng sign-in resolver ánh xạ danh tính provider sang một Backstage User entity ổn định.
- Chỉ bật các provider thực sự cần dùng.
- Lưu client secret bằng environment/secret manager.
- Kiểm tra user entity và membership trước khi dựa vào ownership trong Catalog.

Ví dụ cấu hình khung cho provider GitHub:

~~~yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
~~~

Đây mới là phần cấu hình provider; cần cài auth backend module và cấu hình sign-in resolver theo tài liệu của provider. Không dùng email hoặc tên hiển thị làm định danh duy nhất nếu tổ chức có immutable subject/ID phù hợp hơn.

Guest provider chỉ phù hợp cho local development hoặc môi trường demo cô lập. Tắt guest ở production:

~~~yaml
auth:
  providers:
    guest: null
~~~

Nếu guest login còn bật, nhiều người có thể dùng chung một danh tính guest và các quyết định ownership/permission sẽ mất ý nghĩa.

## 5. Bảo vệ endpoint bằng httpRouter auth policy

Plugin đăng ký router dưới prefix /api/<pluginId>. Auth policy khai báo path tương đối với router của plugin, không bao gồm prefix /api/<pluginId>.

Ví dụ chỉ mở endpoint health công khai:

~~~typescript
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',

  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        logger: coreServices.logger,
      },

      async init({ httpRouter, logger }) {
        httpRouter.use(createRouter({ logger }));

        httpRouter.addAuthPolicy({
          path: '/health',
          allow: 'unauthenticated',
        });
      },
    });
  },
});
~~~

Endpoint đầy đủ là /api/deployment/health. Những route còn lại vẫn giữ default auth policy. Path trong addAuthPolicy phải khớp route, bao gồm placeholder như /:id nếu có.

Chỉ mở route không chứa dữ liệu nhạy cảm và không thực hiện thao tác thay đổi. Health check công khai nên trả trạng thái tối thiểu như {"status":"ok"}; không trả environment variables, database URL, version secret, cấu hình plugin hoặc thông tin nội bộ.

## 6. Khi nào dùng user-cookie cho endpoint?

Một số route hiếm gặp cần browser lấy static resource bằng cookie chứa limited user access token. Ví dụ TechDocs có thể dùng luồng phục vụ tài nguyên tĩnh theo danh tính user.

Khai báo policy cụ thể:

~~~typescript
httpRouter.addAuthPolicy({
  path: '/static/:id',
  allow: 'user-cookie',
});
~~~

Khi lấy credential cho route này, code phải cho phép limited access token:

~~~typescript
const credentials = await httpAuth.credentials(request, {
  allowLimitedAccess: true,
});
~~~

Đừng bật user-cookie cho API nghiệp vụ thông thường. Limited token chỉ chứng minh user identity ở mức giới hạn; nó không phải full access token. Nếu endpoint không có nhu cầu cookie-based access, giữ default policy yêu cầu user/service credential.

Cookie-based access cũng cần đánh giá SameSite, Secure, CSRF và origin. CORS không phải cơ chế chống CSRF.

## 7. Authentication chưa đồng nghĩa với quyền nghiệp vụ

Default auth policy xác nhận caller có credential hợp lệ. Nó không tự suy ra rằng mọi user đều được phép tạo deployment, xóa entity hoặc đọc mọi tài nguyên.

Threat model Backstage lưu ý user nội bộ đã đăng nhập thường có quyền truy cập rộng nếu tổ chức không cấu hình permission framework. Khi cần kiểm soát chi tiết, bật permission framework và yêu cầu từng plugin kiểm tra permission phù hợp.

Ví dụ kiểm tra permission trước khi tạo deployment:

~~~typescript
const credentials = await httpAuth.credentials(request);

const [decision] = await permissions.authorize(
  [{ permission: deploymentCreatePermission }],
  { credentials },
);

if (decision.result !== AuthorizeResult.ALLOW) {
  throw new NotAllowedError(
    'You are not allowed to create deployments',
  );
}

await deploymentService.create(input);
~~~

Với quyền phụ thuộc resource, dùng resource permission/policy phù hợp để kiểm tra Component, environment hoặc ownership cụ thể. Không chỉ kiểm tra nút Deploy có hiển thị ở frontend hay không; caller có thể gọi API trực tiếp.

Để sử dụng permission framework, bật permission backend và cài policy của tổ chức:

~~~yaml
permission:
  enabled: true
~~~

Việc bật framework không tự tạo quyền cho mọi plugin. Plugin cần khai báo permission tương ứng, gọi permission service ở backend và kết hợp policy/resource rules của tổ chức.

spec.owner của Catalog giúp xác định trách nhiệm phần mềm, nhưng bản thân field này không tự cấp quyền runtime. Plugin phải thực thi authorization dựa trên permission policy và resource data.

## 8. Kênh backend-to-backend và service-to-service

Các plugin chạy trong New Backend System có cơ chế service-to-service auth. Khi plugin gọi plugin khác và sử dụng auth/httpAuth service, Backstage tự phát hành token service được ký và xác minh bằng public key của plugin nhận. Cấu hình thông thường không cần chia sẻ một static token chung giữa mọi plugin.

Giữ cơ chế này bật. Không tắt default auth policy để tránh xử lý credential trong một plugin; hãy inject coreServices.auth và coreServices.httpAuth và truyền credential theo API của Backstage.

Khi một backend plugin gọi plugin khác thay mặt user, framework có thể chuyển user identity trong limited token được bọc trong service token của caller. Plugin nhận chỉ nên chấp nhận limited user token ở endpoint cần chức năng đó.

Đừng chuyển tiếp tùy tiện token đầy đủ của user tới một hệ thống ngoài. Dùng OAuth delegated access hoặc credential service riêng theo đúng phạm vi được cấp.

## 9. Cấp quyền cho CI/CD, webhook và external automation

External caller như CI/CD pipeline, webhook hoặc công cụ vận hành không dùng cơ chế plugin-to-plugin nội bộ. Backstage hỗ trợ backend.auth.externalAccess với static token hoặc JWKS.

Ví dụ static token chỉ được phép gọi Events plugin:

~~~yaml
backend:
  auth:
    externalAccess:
      - type: static
        options:
          token: ${CICD_EVENTS_TOKEN}
          subject: cicd-events-publisher
        accessRestrictions:
          - plugin: events
~~~

Token phải đủ dài, ngẫu nhiên, lưu trong secret manager và có kế hoạch rotation. subject là tên nhận diện caller trong credentials object.

Có thể dùng JWKS khi bên gọi phát hành JWT:

~~~yaml
backend:
  auth:
    externalAccess:
      - type: jwks
        options:
          url: https://identity.example.com/.well-known/jwks.json
          issuer: https://identity.example.com
          algorithm: RS256
          audience: backstage
        accessRestrictions:
          - plugin: events
~~~

Luôn khai báo accessRestrictions theo plugin cần gọi. Nếu bỏ phần này, access method có thể có quyền gọi mọi plugin. Không dùng một token CI/CD duy nhất với quyền quản trị toàn portal.

## 10. Phân loại các kênh truy cập production

| Kênh | Danh tính/credential | Quy tắc |
| --- | --- | --- |
| Người dùng truy cập UI | OIDC/SAML/OAuth sign-in và Backstage user token | Resolver ánh xạ user đúng; permission kiểm soát hành động |
| Frontend gọi backend plugin | Backstage token được Fetch API gắn vào request | Endpoint giữ default auth; kiểm tra permission nếu cần |
| Plugin gọi plugin | Service token do Backstage phát hành | Giữ service-to-service auth mặc định |
| CI/CD hoặc webhook | Static token hoặc JWT/JWKS | externalAccess giới hạn plugin và subject |
| Health probe | Không cần credential nếu được mở có chủ đích | Chỉ trả trạng thái tối thiểu |
| Operator/admin | SSO/VPN/access gateway và quyền quản trị riêng | Tách quyền vận hành khỏi quyền user thông thường |
| Upstream API qua proxy | Backstage credential và/hoặc credential upstream | Giới hạn method, header, target và quyền caller |

Mỗi kênh cần owner, credential rotation, logging và giới hạn quyền riêng. Không tái sử dụng token của CI/CD cho browser hoặc dùng credential của GitHub integration làm danh tính người dùng Backstage.

~~~mermaid
flowchart LR
  User["Browser user<br/>OIDC + user token"] --> Ingress["HTTPS ingress / access gateway"]
  Ingress --> Frontend["Frontend bundle"]
  Ingress --> API["Backstage backend<br/>endpoint auth + permission"]
  CI["CI/CD webhook<br/>static token or JWKS"] --> API
  PluginA["Backend plugin A"] -->|"signed service token"| PluginB["Backend plugin B"]
  API --> Data["Database / cache / internal APIs"]
~~~

## 11. CORS là gì và khi nào Backstage cần CORS?

CORS (Cross-Origin Resource Sharing) là cơ chế browser kiểm tra JavaScript từ một origin có được đọc response của origin khác hay không.

Origin gồm scheme, host và port. Ví dụ hai địa chỉ sau là hai origin khác nhau:

- https://portal.example.com
- https://api.example.com

Ngay cả khi cùng domain gốc, khác subdomain hoặc port vẫn là cross-origin. Nếu frontend và backend được reverse proxy phục vụ dưới cùng origin, browser không cần CORS cho các request đó.

CORS middleware phản hồi các header như Access-Control-Allow-Origin, Access-Control-Allow-Methods và Access-Control-Allow-Credentials. Với request cần preflight, browser gửi OPTIONS trước request thực tế để hỏi server có chấp nhận origin, method và headers hay không.

CORS không chặn client server-to-server, không thay firewall và không thay authentication. Một request bị browser chặn đọc response vẫn có thể đã tới server và gây side effect nếu API thiết kế sai.

## 12. Cấu hình backend.cors cho frontend và backend khác origin

Ví dụ frontend chạy tại https://portal.example.com và backend API chạy tại https://api.example.com:

~~~yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://api.example.com
  cors:
    origin: https://portal.example.com
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
~~~

origin phải là origin thực của frontend mà người dùng mở trong browser, không phải URL có path như /catalog. Dùng HTTPS cho production.

credentials: true chỉ bật khi browser cần gửi credential theo chế độ credentials, thường là cookie/session hoặc HTTP authentication. Nếu không cần cross-origin credential, không bật chỉ để “cho chắc”. Khi bật credentials, không dùng wildcard origin *; browser yêu cầu origin cụ thể.

Danh sách methods cần khớp với HTTP method mà frontend thực sự gọi. CORS config là cấu hình backend-level, áp dụng cho các route backend theo cấu hình của instance.

## 13. CORS cho local development và same-origin production

Trong local development, frontend và backend thường chạy ở hai port:

~~~yaml
app:
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007
  cors:
    origin: http://localhost:3000
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
~~~

Đây là cấu hình phát triển cục bộ. Không copy http://localhost:3000 thành cấu hình production.

Một kiến trúc production đơn giản hơn là reverse proxy phục vụ frontend và API dưới cùng origin:

~~~text
Browser
  |
  | HTTPS https://portal.example.com
  v
Ingress / Reverse proxy
  |-- /, static assets ------> Frontend
  |
  |-- /api/* ----------------> Backstage backend (private service)
                                  |
                                  +--> PostgreSQL / Redis / internal APIs
~~~

Trong mô hình same-origin, frontend gọi /api/... cùng origin và thường không cần cấu hình CORS. Nếu cần tách origin vì kiến trúc, cấu hình allowlist cụ thể như phần trước.

## 14. CORS với credential: tránh wildcard và origin phản chiếu

Nếu response có Access-Control-Allow-Credentials: true, không trả Access-Control-Allow-Origin: *. Browser sẽ từ chối expose response cho JavaScript. Hãy chỉ định origin cụ thể.

Các sai lầm thường gặp:

- Cho phép mọi origin trong khi endpoint trả dữ liệu user-specific.
- Bật credentials nhưng dùng wildcard.
- Đặt origin có path hoặc dấu slash cuối không khớp với origin thực tế.
- Để cả ingress và Backstage cùng thêm các CORS header khác nhau.
- Tự thêm Access-Control-Allow-Origin bằng middleware riêng nhưng quên xử lý preflight.
- Mở CORS để chữa lỗi 401/403 vốn là lỗi authentication/authorization.
- Coi CORS là lớp bảo vệ API khỏi curl hoặc automation.

Nên chọn một lớp chịu trách nhiệm phát CORS header, thường là Backstage backend hoặc gateway. Tránh cấu hình trùng ở cả hai nơi nếu không có thiết kế rõ ràng.

## 15. Thiết kế base URL và reverse proxy production

app.baseUrl là URL người dùng thực sự nhìn thấy khi mở portal. backend.baseUrl là URL frontend dùng để gọi backend. Nếu dùng một hostname qua ingress, hai giá trị có thể cùng origin; nếu tách frontend/backend, chúng sẽ khác nhau.

Ví dụ same-origin:

~~~yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal.example.com
  listen:
    host: 0.0.0.0
    port: 7007
~~~

Ingress chuyển / tới frontend và /api/* tới backend. Backend port 7007 chỉ được mở trong private network/service mesh; không expose trực tiếp ra Internet chỉ vì process bind 0.0.0.0.

Với split-origin:

~~~yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://api.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://portal.example.com
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
~~~

Đăng ký callback URL của auth provider theo URL public thực tế và bảo đảm app.baseUrl khớp origin người dùng nhìn thấy. Nếu callback origin sai, sign-in có thể thất bại với lỗi origin không được phép.

## 16. TLS, proxy headers và trustProxy

Production nên kết thúc TLS tại ingress/load balancer hoặc reverse proxy được quản lý. Dùng HTTPS cho cả browser-facing origin và kết nối giữa các thành phần theo chính sách mạng của tổ chức.

Reverse proxy thường truyền Host, X-Forwarded-Proto và thông tin client. Backstage có thể cần backend.trustProxy để nhận diện client IP đúng khi rate limiting sau proxy:

~~~yaml
backend:
  trustProxy: true
~~~

Chỉ bật trustProxy khi backend chỉ nhận traffic từ proxy đáng tin cậy và proxy ghi đè các forwarded headers theo cấu hình an toàn. Nếu backend còn truy cập trực tiếp từ mạng không tin cậy, client có thể giả mạo forwarded headers và làm sai IP-based rate limit hoặc URL detection.

Ở tầng ingress, cấu hình HSTS và các security header phù hợp với domain. Không chuyển tiếp request HTTP không mã hóa tới một endpoint production có thể nhận credential nếu hạ tầng cho phép bắt buộc HTTPS.

## 17. Bảo vệ proxy plugin và upstream credentials

Backstage proxy plugin có thể giúp frontend gọi API bên ngoài qua backend, đặc biệt khi upstream không hỗ trợ CORS hoặc chỉ truy cập được từ mạng nội bộ. Proxy không nên trở thành cổng mở tới mọi hệ thống.

Mỗi endpoint proxy có credentials:

| Giá trị | Hành vi |
| --- | --- |
| require | Mặc định; caller phải có Backstage user/service credential, credential không được forward tới upstream |
| forward | Caller phải xác thực; credential Backstage được forward tới upstream |
| dangerously-allow-unauthenticated | Không yêu cầu Backstage credential; target tự chịu trách nhiệm xác thực |

Ví dụ endpoint read-only:

~~~yaml
proxy:
  endpoints:
    /build-status:
      target: https://ci.example.com/api/
      credentials: require
      allowedMethods: [GET]
~~~

Giới hạn allowedMethods và allowedHeaders theo nhu cầu. Không cho phép forward Authorization hoặc Cookie nếu không cần.

Đặc biệt cẩn trọng khi cấu hình header upstream cố định như service token. Nếu mọi người có thể gọi proxy endpoint, họ có thể sử dụng credential được gắn vào request upstream. Với API nhạy cảm, nên viết backend plugin có authorization theo caller và resource thay vì inject token quyền rộng vào proxy.

## 18. Content Security Policy và CORS giải quyết hai hướng khác nhau

CORS kiểm soát browser có được đọc response từ origin khác. Content Security Policy (CSP) kiểm soát trang Backstage được phép tải script, ảnh, kết nối, frame và tài nguyên từ đâu.

Backstage cấu hình CSP ở backend.csp, theo format Helmet:

~~~yaml
backend:
  csp:
    connect-src: ["'self'", 'https://api.example.com']
    img-src: ["'self'", 'data:', 'https://assets.example.com']
    frame-src: ['https://video.example.com']
~~~

Chỉ thêm host cần thiết. Nếu plugin cần gọi API mới, hãy bổ sung origin có chủ đích vào connect-src và kiểm tra cả CORS của upstream. Không mở rộng script-src với unsafe-inline hoặc unsafe-eval để chữa lỗi tải tài nguyên khi chưa hiểu nguyên nhân.

CSP không thay authentication/authorization và cũng không thay network egress policy của backend.

## 19. Rate limiting và chống lạm dụng endpoint

Backstage có rate limiting ở HTTP router service. Có thể bật toàn cục hoặc giới hạn theo plugin:

~~~yaml
backend:
  rateLimit:
    global: true
    window: 6s
    incomingRequestLimit: 100
    plugin:
      catalog:
        window: 3s
        incomingRequestLimit: 50
~~~

Mặc định rate-limit counters có thể nằm trong memory theo từng backend instance. Khi chạy nhiều replica và cần quota chia sẻ, cấu hình store dùng chung như Redis:

~~~yaml
backend:
  rateLimit:
    global: true
    store:
      type: redis
      connection: ${REDIS_URL}
~~~

Chọn giới hạn dựa trên traffic thật, API tốn tài nguyên và năng lực upstream. Health check, webhook, search và endpoint tạo resource có thể cần policy khác nhau.

Rate limiting trong Backstage không thay WAF, DDoS protection hoặc giới hạn kết nối ở ingress. Nếu backend đứng sau proxy, chỉ tin proxy đã được cấu hình; nếu không, client IP có thể bị giả mạo.

## 20. Bảo vệ frontend bundle và cấu hình công khai

Default auth policy bảo vệ backend route trong New Backend System, nhưng frontend bundle không tự được bảo vệ khỏi tải xuống. Bundle chứa code frontend đã build và các tài nguyên tĩnh; không đặt secret, private key, client secret hoặc token trong frontend config.

Nếu cần chỉ user đã xác thực mới tải main frontend bundle, Backstage có public entry point để tách bundle đăng nhập khỏi bundle chính. Tính năng này hiện là Experimental và cần dùng app backend cùng cấu hình tương ứng.

app.publicConfig có thể giới hạn config được inject vào public entry point. Đây là lọc cấu hình frontend công khai, không phải kho bí mật. Mọi giá trị frontend nhận được đều phải được xem là có thể bị người dùng xem.

## 21. Quản lý secret và cấu hình theo môi trường

Tách cấu hình local, staging và production. Có thể dùng app-config.production.yaml hoặc cơ chế config deployment để mỗi môi trường có URL, provider, CORS và database tương ứng.

Các nguyên tắc:

- Lấy OAuth client secret, static token, database password và private key từ secret manager/environment.
- Không commit secret vào Git, Docker image hoặc frontend config.
- Giới hạn quyền của credential theo plugin/upstream cần truy cập.
- Rotation token và key theo lịch, có owner và kế hoạch thay thế.
- Không log Authorization, cookie, OAuth code, access token hoặc full request body.
- Kiểm tra config sau khi merge các file môi trường; array config có thể bị thay thế hoàn toàn bởi file ưu tiên cao hơn.
- Dùng yarn backstage-cli config:docs để xem config schema của đúng ứng dụng và các package đang cài.

Không dùng một file local development làm cấu hình production mà không rà lại guest, CORS origin, database, proxy, provider và secret.

## 22. Monitoring và audit đường truy cập

Theo dõi ít nhất:

- Tỷ lệ request 401, 403, 429 và 5xx theo plugin/route.
- Số request public vào endpoint được mở unauthenticated.
- Auth provider callback failure và lỗi origin mismatch.
- CORS preflight failure theo origin/method.
- Rate limit rejection và upstream latency.
- External access token subject, plugin đích và kết quả authorization.
- Thay đổi cấu hình auth, permission, ingress và proxy endpoint.

Log nên ghi request ID, plugin ID, route, actor/subject, status code và thời gian xử lý. Không ghi token hoặc cookie. Với thao tác nhạy cảm như tạo/xóa deployment, lưu audit event ở nơi bền vững theo retention policy.

## 23. Troubleshooting lỗi xác thực, CORS và production ingress

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| API trả 401 | Thiếu token, token hết hạn hoặc route yêu cầu credential | Kiểm tra Authorization, auth provider và default auth policy |
| API trả 403 | Đã xác thực nhưng permission policy từ chối | Kiểm tra permission và resource rule |
| Health check trả 401 | Chưa khai báo public auth policy hoặc sai path | So khớp route tương đối với addAuthPolicy |
| Sign-in báo origin không được phép | app.baseUrl không khớp origin trên browser | So sánh scheme/host/port và callback URL |
| Browser báo CORS error | backend.cors.origin không đúng hoặc preflight không được đáp ứng | Kiểm tra Origin, OPTIONS và response headers |
| CORS hoạt động nhưng API trả 401 | CORS chỉ cho browser đọc response; authentication vẫn thất bại | Kiểm tra credential độc lập với CORS |
| Browser gọi được local nhưng không gọi được production | Production config còn localhost hoặc sai public URL | Kiểm tra config theo môi trường và ingress routing |
| Cookie không được gửi cross-origin | credentials mode, CORS credentials hoặc cookie attributes chưa phù hợp | Kiểm tra request credentials, Secure, SameSite và response headers |
| Backend nhận sai client IP | Proxy headers không được tin đúng cách hoặc trust proxy quá rộng | Kiểm tra proxy chain và backend.trustProxy |
| Plugin-to-plugin call trả 401 | Auth service bị tắt hoặc caller không dùng credentials service | Kiểm tra default auth policy và cách tạo request |
| CI/CD gọi được plugin ngoài ý muốn | External access token thiếu access restrictions | Giới hạn accessRestrictions theo plugin |
| Proxy cho phép truy cập upstream quá rộng | dangerously-allow-unauthenticated, method/header mở hoặc token inject | Thu hẹp credentials, allowedMethods và allowedHeaders |
| Frontend bundle vẫn tải khi chưa đăng nhập | Bundle không được bảo vệ mặc định | Đánh giá public entry point Experimental và không chứa secret trong bundle |
| Rate limit khác nhau giữa replicas | Counter nằm trong memory từng instance | Cấu hình shared store và kiểm tra proxy IP |

Khi chẩn đoán CORS, dùng browser DevTools xem request OPTIONS và response header. curl hữu ích để kiểm tra header server trả về, nhưng không mô phỏng browser CORS enforcement.

## 24. Bài thực hành: chuẩn bị kênh truy cập production cho DEVOPS_BACKSTAGE

### Tình huống

Portal được triển khai tại https://portal.example.com. Người dùng đăng nhập bằng IdP doanh nghiệp. CI/CD cần gửi deployment event vào Events plugin. Backend chạy nhiều replica sau ingress; chỉ ingress được phép truy cập backend service.

### Bước 1 — Cấu hình URL và sign-in

~~~yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal.example.com
  auth:
    # Giữ default auth policy; không bật dangerouslyDisableDefaultAuthPolicy.
    dangerouslyDisableDefaultAuthPolicy: false

auth:
  environment: production
  providers:
    guest: null
~~~

Cài và cấu hình provider doanh nghiệp cùng sign-in resolver theo tài liệu provider. Đảm bảo callback URL dùng đúng public origin.

### Bước 2 — Giữ endpoint nội bộ được bảo vệ

- Endpoint tạo deployment yêu cầu user/service credential.
- Permission deployment.create được kiểm tra ở backend.
- Chỉ /health được mở unauthenticated nếu probe cần gọi từ ingress/orchestrator.
- Health response không trả secret hoặc thông tin hạ tầng.

### Bước 3 — Cấp token CI/CD có giới hạn

~~~yaml
backend:
  auth:
    externalAccess:
      - type: static
        options:
          token: ${CICD_EVENTS_TOKEN}
          subject: cicd-events-publisher
        accessRestrictions:
          - plugin: events
~~~

CI/CD gửi Bearer token tới Events endpoint. Không dùng token này để gọi Catalog, Scaffolder hoặc deployment API.

### Bước 4 — Cấu hình ingress và CORS

Trong kiến trúc same-origin, ingress chuyển / tới frontend và /api/* tới backend; không cần CORS cho browser request cùng origin. Backend service chỉ nhận kết nối từ ingress/private network.

Nếu frontend và backend buộc phải khác origin, đặt backend.cors.origin bằng đúng frontend origin và chỉ bật credentials khi cần.

### Bước 5 — Bật rate limit và quan sát

- Bật rate limit toàn cục hoặc theo plugin.
- Dùng Redis store nếu cần quota chia sẻ giữa replicas.
- Chỉ bật trustProxy sau khi ingress được cấu hình và backend không thể bị truy cập trực tiếp.
- Theo dõi 401/403/429, external token subject và lỗi sign-in.
- Thử restart một replica và xác nhận service-to-service calls vẫn hoạt động.

### Ma trận kiểm thử

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Browser chưa đăng nhập gọi deployment API | 401 |
| User đã đăng nhập nhưng thiếu permission | 403 |
| User có permission tạo deployment | Thành công |
| Probe gọi /health | 200, không có dữ liệu nhạy cảm |
| CI/CD dùng token đúng gọi Events plugin | Được xác thực |
| CI/CD token gọi Catalog plugin | Bị từ chối bởi access restriction |
| Origin không nằm trong CORS allowlist | Browser không được đọc response |
| Origin hợp lệ gọi API với credential phù hợp | CORS pass; auth/permission vẫn được kiểm tra |
| Backend replica restart | Endpoint và service-to-service auth tiếp tục hoạt động |
| Proxy upstream chỉ cho GET | POST/DELETE bị chặn |
| External token bị rotation | Token cũ bị thu hồi theo kế hoạch |
| Direct public connection tới backend port | Bị network layer chặn |

## 25. Checklist trước khi mở portal production

- [ ] Xác nhận đang dùng New Backend System và default auth policy được bật.
- [ ] Không đặt backend.auth.dangerouslyDisableDefaultAuthPolicy: true.
- [ ] Guest provider đã bị tắt ở production.
- [ ] Sign-in provider có resolver ánh xạ danh tính đúng và ổn định.
- [ ] Callback URL khớp origin mà người dùng truy cập.
- [ ] Endpoint chỉ public khi có lý do rõ ràng.
- [ ] Public health route trả dữ liệu tối thiểu.
- [ ] Endpoint nhạy cảm kiểm tra authentication và permission ở backend.
- [ ] user-cookie chỉ dùng cho route cần limited access.
- [ ] Plugin-to-plugin service auth được giữ hoạt động.
- [ ] Static/JWKS external access có subject và accessRestrictions.
- [ ] CORS origin là scheme/host/port cụ thể, không phải wildcard khi dùng credentials.
- [ ] Same-origin deployment không bật CORS không cần thiết.
- [ ] app.baseUrl và backend.baseUrl phản ánh URL production thực tế.
- [ ] TLS được bật ở ingress/reverse proxy.
- [ ] Backend port không public trực tiếp.
- [ ] trustProxy chỉ bật khi proxy được kiểm soát.
- [ ] Proxy endpoints có credentials, methods và headers giới hạn.
- [ ] Không inject upstream credential quyền rộng vào proxy công khai.
- [ ] CSP chỉ cho phép script/connect/image/frame source cần thiết.
- [ ] Rate limit được cấu hình và chia sẻ giữa replicas khi cần.
- [ ] Secrets nằm trong secret manager/environment, không nằm trong frontend bundle.
- [ ] Public entry point Experimental được đánh giá nếu cần bảo vệ bundle.
- [ ] Có log/audit cho auth, permission và external access.
- [ ] Có test 401, 403, CORS preflight, webhook token và direct network access.

## Tài liệu tham khảo

- [Backstage — Authentication](https://backstage.io/docs/auth/): auth providers, sign-in identity, resolver và frontend identity.
- [Backstage — Http Router Service](https://backstage.io/docs/backend-system/core-services/http-router/): default auth policy, addAuthPolicy và rate limiting.
- [Backstage — Http Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/): xử lý request credentials và limited user access.
- [Backstage — Service to Service Auth](https://backstage.io/docs/auth/service-to-service-auth/): plugin-to-plugin token, static token, JWKS và access restrictions.
- [Backstage — Permissions Overview](https://backstage.io/docs/permissions/overview/): permission framework và authorization.
- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/): trust model, protected environment, frontend bundle và trách nhiệm operator.
- [Backstage — Deploying to Production](https://backstage.io/docs/next/golden-path/deployment/): production database, authentication, deployment và monitoring.
- [Backstage — Deploying with Kubernetes](https://backstage.io/docs/next/deployment/k8s/): backend service, public URL, database và cấu hình triển khai.
- [Backstage — Proxying](https://backstage.io/docs/plugins/proxying/): proxy credentials, allowed methods/headers và upstream access.
- [Backstage — Writing Configuration Files](https://backstage.io/docs/conf/writing/): environment config, public config và secret substitution.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): origin, preflight, credentialed requests và wildcard restrictions.

> **Lưu ý phiên bản:** Ví dụ tập trung vào New Backend System. Default auth policy, external access, proxy config, CSP và rate-limit schema phụ thuộc Backstage release và package đã cài. Dùng yarn backstage-cli config:docs để xác minh cấu hình của ứng dụng; kiểm tra threat model và API tương ứng trước khi áp dụng.
