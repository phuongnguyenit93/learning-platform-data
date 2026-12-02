# Application properties

Ứng dụng cần cấu hình để biết cách xác thực người dùng, kết nối database, gọi API bên ngoài, ghi log, bật tính năng và xử lý dữ liệu. Các giá trị này thường nằm trong file application.properties, YAML, biến môi trường, command-line arguments, secret manager, config server hoặc nền tảng orchestration. Chúng quyết định hành vi thực tế của ứng dụng và vì vậy là một phần trực tiếp của configuration attack surface.

**Application properties** là các thuộc tính cấu hình có tên và giá trị mà ứng dụng đọc trong lúc khởi động hoặc trong quá trình chạy. Một property có thể điều khiển hành vi nghiệp vụ, kết nối hạ tầng, cơ chế bảo mật, giới hạn tài nguyên hoặc tính năng quản trị. Property có thể là giá trị không nhạy cảm như tên service, hoặc là dữ liệu nhạy cảm như credential, private key reference và endpoint nội bộ.

Một property sai có thể vô hiệu hóa TLS, mở endpoint quản trị, cho phép CORS quá rộng, làm session cookie thiếu thuộc tính bảo vệ, chuyển traffic tới máy chủ giả mạo hoặc khiến ứng dụng dùng database account có quyền quá lớn. Một property bị override từ nguồn ưu tiên cao hơn có thể làm cấu hình đã review mất hiệu lực. Một config server bị xâm phạm có thể thay đổi hành vi của nhiều service cùng lúc.

Thiết kế an toàn cần kiểm kê property, xác định nguồn cấp và precedence, xác thực kiểu và giá trị, tách secret khỏi cấu hình thông thường, kiểm soát ai được thay đổi cấu hình, bảo vệ quá trình reload và ghi audit cho mọi thay đổi có ảnh hưởng bảo mật.

## 1. Application properties trong attack surface

Application properties là giao diện điều khiển hành vi của ứng dụng. Khác với dữ liệu nghiệp vụ, một property có thể tác động tới nhiều request hoặc toàn bộ vòng đời service.

Các nhóm property phổ biến:

- **Identity và authentication:** issuer, audience, JWKS endpoint, session lifetime, MFA requirement.
- **Authorization:** role mapping, default access, policy mode và permission cache.
- **Network:** listen address, port, proxy trust, outbound endpoint, timeout và TLS.
- **Data store:** database host, schema, pool size, encryption và migration mode.
- **Messaging:** broker endpoint, topic, queue, consumer group và retry.
- **Application behavior:** feature flag, upload limit, pagination, rate limit và validation mode.
- **Operations:** log level, health endpoint, metrics, tracing, debug mode và admin interface.
- **Secrets references:** tên secret, key reference, certificate reference hoặc secret manager path.

Không phải property nào cũng nhạy cảm như nhau. Cần phân loại theo tác động nếu giá trị bị đọc, sửa, giả mạo hoặc bị thiếu.

### 1.1. Property và secret khác nhau

Property thường mô tả cách ứng dụng hoạt động. Secret là credential hoặc dữ liệu bí mật dùng để xác thực hay giải mã. Một property có thể chứa secret trực tiếp, nhưng thiết kế tốt thường lưu reference tới secret manager thay vì lưu giá trị bí mật trong file cấu hình.

Ví dụ:

- Không nhạy cảm: tên service, giới hạn trang, locale mặc định.
- Nhạy cảm về kiến trúc: hostname database, private endpoint, tên queue nội bộ.
- Secret: database password, API token, signing key, private key và session encryption key.

Không đưa secret vào property file chỉ vì framework hỗ trợ đọc từ file. Cần có quy tắc lưu trữ, cấp quyền, rotation và redaction riêng.

### 1.2. Property không phải nguồn authorization

Một property như admin.enabled, allow-all hoặc trusted.tenant không nên trở thành cách duy nhất để cấp quyền cho một người dùng hoặc tenant. Authorization cần dựa trên identity đã xác thực và policy được kiểm soát.

Feature flag có thể bật chức năng nhưng không thay thế kiểm tra quyền trên từng request. Nếu một flag mở tính năng quản trị, endpoint vẫn cần authentication và authorization độc lập.

## 2. Vòng đời cấu hình

Một property có thể đi qua nhiều bước trước khi ảnh hưởng tới request:

~~~mermaid
flowchart LR
  source["Config source"] --> load["Load and resolve"]
  load --> precedence["Source precedence"]
  precedence --> bind["Bind to typed settings"]
  bind --> validate["Validate policy and values"]
  validate --> runtime["Effective runtime config"]
  runtime --> app["Application components"]
  change["Config change"] --> audit["Approval and audit"]
  audit --> load
  validate --> reject["Reject / rollback"]
~~~

Các bước cần được xác định rõ:

1. Nguồn nào cung cấp property.
2. Thứ tự ưu tiên khi nhiều nguồn cùng khai báo.
3. Cách chuyển chuỗi thành kiểu dữ liệu.
4. Quy tắc kiểm tra giá trị và quan hệ giữa các property.
5. Thành phần nào nhận cấu hình.
6. Thời điểm cấu hình có hiệu lực.
7. Cách audit, rollback và khôi phục khi lỗi.

### 2.1. Static và dynamic configuration

Static configuration thường được đọc khi ứng dụng khởi động. Dynamic configuration có thể được tải lại khi service đang chạy, chẳng hạn feature flag, rate limit hoặc endpoint routing.

Dynamic configuration giúp phản ứng nhanh nhưng tạo thêm đường thay đổi hành vi mà không cần release ứng dụng. Cần có xác thực nguồn, schema validation, approval, version, audit và rollback.

### 2.2. Effective configuration

Giá trị trong file không nhất thiết là giá trị ứng dụng đang dùng. Environment variable, command-line argument, remote config hoặc platform injection có thể ghi đè giá trị ban đầu.

Vì vậy, cần kiểm tra effective configuration sau khi tất cả nguồn đã được hợp nhất và binding hoàn tất. Báo cáo cấu hình hiệu lực phải redaction secret và chỉ cho người có quyền xem.

## 3. Nguồn cấu hình và thứ tự ưu tiên

Ứng dụng có thể nhận property từ nhiều nguồn:

| Nguồn | Ví dụ | Rủi ro |
|---|---|---|
| Built-in default | Giá trị mặc định trong code | Default không an toàn hoặc bị quên cập nhật |
| Packaged config | File đi kèm artifact | Lộ topology hoặc secret bị đóng gói |
| Mounted config file | ConfigMap, volume hoặc file deploy | Quyền filesystem và thay file |
| Environment variable | Runtime environment | Override ngoài review, leak qua process |
| Command-line argument | Startup parameter | Người chạy process có thể đổi hành vi |
| Remote config server | Central configuration service | Compromise có thể ảnh hưởng nhiều ứng dụng |
| Secret manager | Secret reference và value | Identity đọc secret quá rộng |
| Orchestrator injection | Kubernetes, VM agent hoặc platform | Quyền control plane và drift |
| Feature flag service | Flag theo tenant hoặc rollout | Bật tính năng nguy hiểm ngoài quy trình |

### 3.1. Document precedence

Framework có thể áp dụng thứ tự ưu tiên khác nhau giữa default, file, environment, command line và remote source. Không nên giả định một thứ tự chung cho mọi framework.

Tổ chức cần:

- Ghi rõ precedence theo phiên bản framework đang dùng.
- Xác định property nào được phép override từ từng nguồn.
- Cấm nguồn có độ tin cậy thấp override security-critical property.
- Ghi lại nguồn cung cấp effective value.
- Kiểm thử precedence trong môi trường staging.

### 3.2. Override nguy hiểm

Ví dụ, file cấu hình production đặt authentication bắt buộc nhưng một environment variable có thể override thành chế độ permissive. Nếu người có quyền sửa deployment manifest hoặc pipeline có thể thay biến này, họ có thể vô hiệu hóa policy đã review.

Security-critical property nên có policy riêng, chẳng hạn chỉ lấy từ nguồn quản trị được bảo vệ, không cho override từ command line hoặc request parameter.

### 3.3. Default và fallback

Default phải an toàn khi property bị thiếu. Với authentication, authorization, TLS, encryption và access control, ưu tiên fail closed. Không tự chuyển sang chế độ cho phép rộng khi không đọc được config server hoặc secret manager.

Fallback có thể phù hợp với telemetry hoặc cache không nhạy cảm, nhưng cần định nghĩa rõ. Không dùng cùng một chiến lược fallback cho mọi property.

### 3.4. Configuration drift

Drift xảy ra khi cấu hình thực tế khác với cấu hình đã review hoặc khai báo trong source of truth. Nguyên nhân có thể là thay đổi thủ công, biến môi trường, hotfix, remote config hoặc controller.

Định kỳ so sánh desired state với effective state; cảnh báo thay đổi ngoài change record; xác định owner và cách khôi phục.

## 4. Property schema, type và validation

Không nên coi mọi property là chuỗi tùy ý. Cần định nghĩa schema để xác định kiểu, giá trị hợp lệ, mặc định, độ nhạy cảm và quan hệ với property khác.

### 4.1. Typed configuration

Bind property vào kiểu dữ liệu rõ ràng như boolean, integer, duration, URI, enum hoặc cấu trúc có schema. Tránh parse thủ công ở nhiều nơi vì mỗi thành phần có thể diễn giải khác nhau.

Ví dụ:

- Timeout là duration có giới hạn tối thiểu và tối đa.
- Port là integer trong dải hợp lệ.
- TLS mode là enum, không phải chuỗi tự do.
- Allowed origins là danh sách origin đã parse và chuẩn hóa.
- Retry count là số nguyên không âm có giới hạn.
- Endpoint là URI có scheme và host được kiểm tra.

### 4.2. Range và cross-field validation

Một property riêng lẻ có thể hợp lệ nhưng kết hợp với property khác lại không an toàn. Ví dụ:

- Session lifetime dài nhưng refresh token không rotate.
- CORS bật credentials cùng wildcard origin.
- TLS verification tắt trong khi endpoint là production.
- Debug mode bật cùng admin endpoint public.
- Retry vô hạn cùng queue không có dead-letter policy.
- Upload limit quá lớn cùng worker concurrency cao.

Kiểm tra cả giá trị đơn và các invariant giữa nhiều property.

### 4.3. Unknown property

Property sai tên có thể bị framework bỏ qua, khiến ứng dụng chạy bằng default không dự kiến. Trong môi trường production, nên phát hiện unknown hoặc deprecated property bằng validation, warning hoặc startup failure tùy mức độ quan trọng.

Không tự động chấp nhận mọi property mới từ remote source. Schema cần được version hóa và thay đổi có review.

### 4.4. Enum và allowlist

Với property quyết định mode, parser hoặc destination, dùng allowlist. Ví dụ chỉ cho phép TLS mode đã hỗ trợ, endpoint service trong registry được phê duyệt hoặc log level trong tập giá trị xác định.

Không cho phép giá trị tùy ý được diễn giải thành expression, class name, script, shell command hoặc dynamic code.

### 4.5. Validate sau khi resolve

Nếu property có placeholder, interpolation hoặc tham chiếu secret, validate giá trị cuối cùng sau khi resolve. Một chuỗi placeholder hợp lệ có thể trỏ tới giá trị runtime không hợp lệ hoặc nguồn không được phép.

Không log raw resolved secret khi validation thất bại. Chỉ ghi property name, source, validation rule và trạng thái đã redaction.

## 5. Property binding và mass assignment

Một số framework tự động bind property từ nhiều nguồn vào object cấu hình. Nếu binding quá rộng, người dùng hoặc nguồn không tin cậy có thể thay đổi trường mà ứng dụng không định cho phép.

### 5.1. Bind theo namespace

Nhóm property theo prefix và component rõ ràng, ví dụ app.security, app.database hoặc app.integrations. Tránh bind toàn bộ request parameter hoặc map tùy ý vào object cấu hình nội bộ.

### 5.2. Không bind config từ request

Không cho HTTP request, webhook payload hoặc message header ghi trực tiếp vào application properties. Nếu người dùng được phép chỉnh một số tùy chọn, tạo API nghiệp vụ riêng với schema, authorization, validation và audit.

### 5.3. Immutable configuration object

Sau khi load và validate, ưu tiên cấu hình bất biến hoặc chỉ cập nhật qua một service được kiểm soát. Tránh để nhiều component có thể sửa trực tiếp cùng một map cấu hình toàn cục.

### 5.4. Mass assignment và property pollution

Nếu ứng dụng merge object cấu hình từ nhiều nguồn không tin cậy, các key đặc biệt hoặc key lồng nhau có thể ghi đè trường bảo mật. Dùng allowlist field, typed schema, reject unknown key khi phù hợp và không merge arbitrary map vào security settings.

## 6. Secret và credential trong application properties

Secret thường xuất hiện trong cấu hình kết nối database, message broker, email, cloud API và service-to-service. Nếu lưu trực tiếp, chúng có thể bị lộ qua repository, artifact, backup, support bundle hoặc log.

### 6.1. Secret reference

Thay vì lưu password trực tiếp, cấu hình có thể giữ reference tới secret manager. Runtime identity đọc đúng secret cần thiết khi khởi động hoặc khi refresh credential.

Reference cũng có thể nhạy cảm vì tiết lộ tên service, môi trường hoặc topology. Giới hạn quyền đọc metadata và không công khai toàn bộ config.

### 6.2. Secret manager access

- Dùng workload identity riêng cho ứng dụng.
- Chỉ cấp quyền đọc secret theo path hoặc key cụ thể.
- Tách secret theo environment và service.
- Không dùng một master credential để đọc toàn bộ secret store.
- Ghi audit mỗi lần đọc hoặc thay đổi secret.
- Có rotation và revocation.

### 6.3. Environment variable

Environment variable tiện cho runtime injection nhưng có thể bị lộ qua process inspection, crash dump, diagnostic endpoint, shell tracing hoặc cấu hình debug. Không giả định environment variable là secret store.

Chỉ inject secret vào process cần dùng; giới hạn quyền truy cập process; tránh dump toàn bộ environment; không đưa giá trị vào command line hoặc log.

### 6.4. Secret file và mounted volume

Nếu ứng dụng cần đọc secret từ file:

- Mount vào đúng container và đúng path.
- Đặt permission tối thiểu.
- Dùng read-only mount khi phù hợp.
- Không đưa file vào image hoặc source repository.
- Không chia sẻ volume với container không cần secret.
- Có rotation và reload an toàn.

Kubernetes Secret thường được biểu diễn dưới dạng base64 trong manifest/API; base64 không phải encryption. Bảo vệ etcd encryption at rest, RBAC, API access và node access theo cấu hình cluster.

### 6.5. Không log effective secret

Diagnostic endpoint, startup banner, configuration dump và exception có thể vô tình in secret. Dùng metadata đánh dấu sensitive property và redaction mặc định. Không dựa vào việc developer nhớ xóa từng field.

## 7. Remote configuration và config server

Central configuration service giúp quản lý nhiều ứng dụng nhưng cũng tạo điểm kiểm soát tập trung. Một thay đổi sai có thể ảnh hưởng hàng loạt service.

### 7.1. Authentication và authorization

Ứng dụng phải xác thực config server; config server phải xác thực client. Dùng TLS và workload identity hoặc credential riêng. Giới hạn service chỉ đọc namespace, application và environment của nó.

Không cho mọi service đọc toàn bộ config repository hoặc secret path.

### 7.2. Integrity và provenance

Config cần có version, source revision, owner và change record. Với cấu hình có tác động lớn, dùng approval và chữ ký hoặc cơ chế integrity phù hợp trước khi phát hành.

Không tải config từ URL do client hoặc property không tin cậy chỉ định. Endpoint config server phải được cấu hình từ nguồn đáng tin cậy.

### 7.3. Availability và fallback

Nếu config server không khả dụng, ứng dụng cần hành vi đã định nghĩa. Với property bảo mật, không fallback sang cấu hình permissive hoặc secret cũ không còn hợp lệ. Có thể dùng last-known-good config đã xác minh nếu policy cho phép.

### 7.4. Blast radius

Chia namespace, project hoặc tenant config; rollout theo nhóm nhỏ; canary và rollback. Không phát hành thay đổi bảo mật toàn fleet mà không có đánh giá tác động.

### 7.5. Config server là tài sản đặc quyền

Bảo vệ admin API, signing key, repository, database và deployment pipeline của config server. Thay đổi trust policy hoặc quyền publish config phải được audit độc lập.

## 8. Parser, interpolation và configuration injection

File cấu hình là input có cấu trúc. Parser và cơ chế resolve property có thể mở rộng bề mặt tấn công.

### 8.1. YAML, JSON và properties parser

Dùng parser được duy trì và cấu hình an toàn. Tránh unsafe object deserialization, custom constructor không cần thiết hoặc parser cho phép thực thi code khi load dữ liệu.

Với YAML, kiểm tra schema và tránh các tính năng tag/object construction không cần thiết. Với JSON, giới hạn độ sâu, số field và kích thước. Với properties file, xử lý encoding và escape theo chuẩn framework.

### 8.2. Include và import

Một config có thể include file khác hoặc import từ URL. Nếu path hoặc URL do nguồn không tin cậy kiểm soát, có thể tạo path traversal, đọc file ngoài phạm vi hoặc SSRF.

Chỉ cho phép nguồn import đã cấu hình; giới hạn scheme, host và thư mục; chặn redirect tới host không được phép; không cho remote config tự mở rộng nguồn tùy ý.

### 8.3. Placeholder và interpolation

Placeholder có thể tham chiếu environment, file, secret manager hoặc property khác. Giới hạn namespace được phép và ngăn chuỗi tham chiếu vòng lặp. Không cho input người dùng tham gia vào biểu thức interpolation có quyền đọc file hoặc environment.

### 8.4. Expression language

Một số framework hỗ trợ expression trong cấu hình. Expression có thể truy cập object, gọi method hoặc thực thi logic. Không evaluate expression từ config do người dùng hoặc repository không tin cậy kiểm soát. Tắt tính năng không cần và dùng literal value hoặc enum.

### 8.5. Command và script property

Property như startup command, post-deploy hook, health check command hoặc script path có thể dẫn tới thực thi mã. Giá trị phải đến từ nguồn được bảo vệ, được review và có allowlist. Không đưa property đó vào shell bằng string concatenation.

## 9. Các property bảo mật quan trọng

Property bảo mật cần owner, default an toàn, validation chặt và kiểm tra effective value sau deploy.

### 9.1. Authentication

Các property có thể gồm issuer, audience, JWKS URI, allowed algorithm, token clock skew, session lifetime và login policy.

Rà soát:

- Issuer và audience được allowlist.
- Không cho phép algorithm yếu hoặc none.
- JWKS endpoint dùng TLS và host được xác minh.
- Không tắt signature validation khi endpoint key lỗi.
- Clock skew có giới hạn.
- Session và refresh token có thời hạn phù hợp.
- Thay đổi authentication mode cần approval.

### 9.2. Authorization

Default access phải fail closed. Không dùng cấu hình mặc định cho phép mọi user hoặc mọi tenant. Role mapping và policy source phải được kiểm soát, version hóa và audit.

Nếu policy service không khả dụng, định nghĩa hành vi rõ cho từng action; action nhạy cảm không được tự chuyển sang allow.

### 9.3. TLS và certificate

Rà soát:

- TLS version tối thiểu theo baseline hiện hành.
- Certificate validation được bật.
- Trust store chỉ chứa CA cần thiết.
- Hostname verification không bị tắt.
- Private key được lưu trong secret manager hoặc HSM phù hợp.
- Certificate expiry và rotation được giám sát.
- Không dùng insecure skip verify trong production.

### 9.4. CORS

Chỉ cho phép origin cần thiết. Tránh wildcard origin khi credentials được bật. Không phản chiếu Origin bất kỳ vào Access-Control-Allow-Origin. Phân biệt CORS với authorization; CORS không ngăn client không phải browser gọi API.

### 9.5. Cookie và session

Kiểm tra Secure, HttpOnly, SameSite, domain, path, session timeout và rotation. Không đặt cookie domain quá rộng nếu subdomain có mức tin cậy khác nhau. Không cho config override cookie security trong production mà không có approval.

### 9.6. Proxy và host trust

Chỉ tin forwarded header từ proxy đã xác định. Canonical host và public base URL nên đến từ config được bảo vệ hoặc allowlist. Không tạo password reset URL hoặc redirect dựa trên Host header tùy ý.

### 9.7. Database

Tách runtime identity khỏi migration/admin identity. Giới hạn host, database, schema và quyền. TLS verification cần bật; connection pool, timeout và retry phải có giới hạn.

Không để debug hoặc health endpoint hiển thị connection string và credential.

### 9.8. Logging và diagnostics

Production log level nên phù hợp; tránh debug/trace chứa payload hoặc credential. Error response không nên hiển thị stack trace hoặc config nội bộ cho người dùng. Diagnostic endpoint chỉ mở cho nhóm vận hành được xác thực.

### 9.9. Management và health endpoints

Endpoint health, metrics, env, config, heap dump, thread dump và management có thể tiết lộ thông tin hoặc cho phép thao tác. Chỉ expose endpoint cần thiết, giới hạn mạng và authentication, tắt endpoint nguy hiểm và redaction dữ liệu.

Với Spring Boot Actuator, cần review danh sách endpoint được expose qua web và quyền truy cập từng endpoint. Không expose toàn bộ endpoint chỉ để tiện debug.

## 10. Feature flags và dynamic properties

Feature flag có thể thay đổi hành vi mà không cần deploy. Flag liên quan tới security control cần được quản lý như cấu hình đặc quyền.

### 10.1. Flag không thay authorization

Một flag bật chức năng admin không đồng nghĩa user được phép dùng chức năng đó. Endpoint vẫn phải kiểm tra quyền. Flag chỉ quyết định tính năng có khả dụng hay không.

### 10.2. Flag theo tenant

Nếu flag được cấu hình theo tenant, kiểm tra tenant context từ identity đã xác minh. Không cho user sửa tenant ID để bật tính năng ở tenant khác.

### 10.3. Kill switch

Kill switch có thể tắt chức năng khi xảy ra sự cố. Bảo vệ quyền thay đổi, xác định ai được bật lại, ghi audit và test đường hoạt động khi config service không khả dụng.

### 10.4. Rollout và targeting

Giới hạn rollout theo nhóm, tenant, region hoặc cohort. Không đưa PII hoặc secret vào targeting rule. Theo dõi thay đổi targeting và bảo đảm rule không vô tình bao gồm toàn bộ production.

### 10.5. Atomic update

Khi reload nhiều property liên quan, tránh trạng thái nửa cũ nửa mới. Validate toàn bộ snapshot rồi áp dụng nguyên tử; nếu validation thất bại, giữ last-known-good hoặc fail theo policy.

## 11. Tenant-specific configuration

Ứng dụng multi-tenant có thể cho phép mỗi tenant tùy chỉnh theme, integration, limit hoặc feature. Đây là bề mặt riêng vì cấu hình của một tenant không được ảnh hưởng tenant khác.

### 11.1. Tách cấu hình theo tenant

Mỗi record cấu hình phải gắn với tenant đã xác minh và được bảo vệ bằng authorization ở cấp object. Không dùng tenant ID do client tự gửi làm khóa duy nhất.

### 11.2. Allowlist property

Chỉ cho tenant chỉnh property nghiệp vụ đã phê duyệt như locale, branding hoặc notification preference. Không cho tenant sửa TLS, authentication issuer, database endpoint, secret reference, network route hoặc admin setting.

### 11.3. Giới hạn và validation

Giới hạn kích thước, số lượng, kiểu và tần suất thay đổi. Validate URL, hostname, regex và template theo đúng ngữ cảnh sử dụng. Một tenant không được dùng config để gọi nội bộ hoặc truy cập resource của tenant khác.

### 11.4. Isolation

Cache key, config lookup và event reload phải bao gồm tenant context. Kiểm thử không để cấu hình tenant A bị trả về hoặc áp dụng cho tenant B.

## 12. Configuration file và deployment platform

Property file có thể nằm trong source, image, mounted volume, ConfigMap, VM filesystem hoặc remote store. Mỗi vị trí có quyền truy cập và vòng đời khác nhau.

### 12.1. Không đóng gói môi trường vào image

Image nên chứa default không nhạy cảm và application code. Cấu hình môi trường và secret được inject lúc deploy theo policy. Không bake production password, private endpoint credential hoặc signing key vào image layer.

### 12.2. File permission và ownership

Giới hạn ai có thể đọc/sửa file cấu hình. Dùng owner và permission phù hợp; không để world-writable config hoặc thư mục cha. Theo dõi file integrity và thay đổi ngoài deployment pipeline.

### 12.3. Kubernetes ConfigMap và Secret

ConfigMap phù hợp cho dữ liệu cấu hình không bí mật; Secret dành cho dữ liệu nhạy cảm nhưng cần cấu hình encryption at rest, RBAC và access control. Pod chỉ mount resource cần thiết. Không cho mọi container trong Pod đọc secret nếu không cần.

### 12.4. Environment và deployment manifest

Deployment manifest, Helm values, Terraform variables và CI variables đều có thể thay đổi effective config. Bảo vệ repository, pipeline, state và quyền deploy. Review thay đổi security-critical property như code.

### 12.5. Image và config compatibility

Config mới có thể không tương thích với phiên bản ứng dụng cũ. Version hóa schema; kiểm tra compatibility trước rollout; tránh property bị bỏ qua âm thầm hoặc có default khác giữa phiên bản.

## 13. Configuration change management

Thay đổi property có thể thay đổi ranh giới tin cậy hoặc mở endpoint mới. Cần quản lý thay đổi theo mức độ rủi ro.

### 13.1. Change record

Mỗi thay đổi quan trọng nên ghi:

- Property hoặc nhóm property thay đổi.
- Giá trị trước/sau đã redaction.
- Lý do và ticket.
- Người yêu cầu và người phê duyệt.
- Source of truth và version.
- Environment và service bị ảnh hưởng.
- Thời điểm hiệu lực.
- Kết quả validation.
- Rollback plan.

### 13.2. Approval theo rủi ro

Thay đổi log level có thể ít rủi ro hơn thay đổi authentication issuer, CORS, TLS, admin endpoint hoặc database identity. Đặt approval và separation of duties tương ứng.

### 13.3. Canary và staged rollout

Phát hành config cho một nhóm nhỏ trước. Theo dõi lỗi authentication, authorization, connection và resource usage; sau đó mở rộng theo từng giai đoạn.

### 13.4. Rollback

Lưu phiên bản cấu hình trước đó đã được xác minh. Rollback phải khôi phục cả nhóm property có quan hệ với nhau và được audit. Không rollback về cấu hình permissive chỉ để khôi phục availability.

### 13.5. Emergency change

Emergency change cần actor được xác minh, lý do, phạm vi, thời hạn và audit. Sau sự kiện phải review, hợp thức hóa hoặc rollback, và thu hồi quyền tạm thời.

## 14. Logging, audit và monitoring

Application properties cần được giám sát cả khi khởi động lẫn khi thay đổi runtime.

### 14.1. Sự kiện cần ghi

- Config source added/removed.
- Property created, changed, deprecated hoặc deleted.
- Effective value changed, đã redaction.
- Secret reference hoặc identity binding thay đổi.
- Config reload success/failure.
- Validation rejection và fallback.
- Feature flag targeting hoặc rollout thay đổi.
- Admin endpoint exposure thay đổi.
- TLS, authentication, CORS hoặc authorization policy thay đổi.
- Config server access và publication event.
- Drift detection và rollback.

### 14.2. Context cần liên kết

Ghi service, environment, tenant nếu phù hợp, property name, source, config version, actor, approval, timestamp và result. Không ghi secret value hoặc toàn bộ config dump.

### 14.3. Dấu hiệu bất thường

- Security-critical property đổi ngoài change window.
- Production config nhận override từ nguồn không được phép.
- Debug hoặc actuator endpoint được expose đột ngột.
- TLS verification hoặc authentication validation bị tắt.
- CORS origin chuyển thành wildcard.
- Config server được truy cập từ workload lạ.
- Secret manager read tăng đột biến.
- Dynamic config reload thất bại liên tục.
- Tenant-specific config chứa URL hoặc property ngoài allowlist.
- Effective config khác desired state.

### 14.4. Bảo vệ audit

Gửi audit tới hệ thống tập trung mà application operator thông thường không thể sửa hoặc xóa. Hạn chế quyền xem config vì metadata có thể tiết lộ topology, endpoint và tên secret.

## 15. Application properties inventory

Inventory giúp xác định property nào ảnh hưởng bảo mật, ai quản lý và giá trị đến từ đâu.

### 15.1. Trường thông tin nên có

| Trường | Mục đích |
|---|---|
| Property name | Tên đầy đủ |
| Description | Mục đích |
| Component | Service hoặc module sử dụng |
| Type | Boolean, integer, duration, URI, enum hoặc structure |
| Classification | Public, internal, sensitive hoặc secret |
| Security impact | Authentication, network, data, operations hoặc feature |
| Default | Giá trị mặc định an toàn |
| Allowed values | Range, enum hoặc allowlist |
| Source of truth | File, env, secret manager hoặc config server |
| Precedence | Quy tắc override |
| Owner | Team chịu trách nhiệm |
| Change approval | Người hoặc policy phê duyệt |
| Reload behavior | Startup-only hoặc dynamic |
| Audit source | Nơi ghi thay đổi |
| Environment scope | Dev, staging, production |
| Last reviewed | Ngày rà soát |

Không lưu raw secret trong inventory. Dùng reference tới secret manager và metadata cần thiết.

### 15.2. Ví dụ inventory

~~~yaml
application_property:
  name: app.security.session.max-idle
  description: Maximum idle time for an authenticated session
  component: web-api
  type: duration
  classification: sensitive
  security_impact: authentication
  default: 15m
  allowed_range:
    minimum: 1m
    maximum: 30m
  source_of_truth: protected_environment_config
  override_sources:
    - approved_config_release
  owner: identity-platform
  reload_behavior: dynamic
  audit_required: true
  environment_scope:
    - staging
    - production
~~~

Giá trị chỉ minh họa. Range và thời hạn thực tế cần theo threat model, yêu cầu nghiệp vụ và chính sách của tổ chức.

### 15.3. Đối chiếu inventory

Định kỳ đối chiếu inventory với:

- Property schema trong source code.
- File properties/YAML trong repository và artifact.
- Environment variable của deployment.
- ConfigMap, Secret và mounted volume.
- Secret manager và cloud IAM.
- Remote config server và feature flag service.
- Deployment manifest, Helm values và infrastructure code.
- Effective config report và audit log.

## 16. Quy trình thiết kế application properties an toàn

### Bước 1: Liệt kê property

Tập hợp property từ source, deployment, environment, secret manager, config server và feature flag service.

### Bước 2: Phân loại tác động

Đánh dấu property liên quan tới authentication, authorization, network, secret, data store, diagnostics và feature.

### Bước 3: Xác định source và precedence

Chỉ rõ nguồn nào được phép cấp giá trị, nguồn nào có thể override và ai có quyền sửa từng nguồn.

### Bước 4: Định nghĩa schema

Khai báo type, default, allowed range, enum, cross-field invariant và sensitivity.

### Bước 5: Tách secret

Dùng secret manager hoặc workload identity; giới hạn secret access và redaction.

### Bước 6: Bảo vệ parser và remote source

Dùng parser an toàn, allowlist import, validate interpolation và xác thực config server.

### Bước 7: Kiểm soát thay đổi

Version hóa config, review, approval, canary, audit và rollback.

### Bước 8: Kiểm tra effective config

Xác minh giá trị cuối cùng sau binding và override trong từng environment; không hiển thị secret.

### Bước 9: Giám sát drift

So sánh desired state với runtime state và xử lý thay đổi ngoài quy trình.

## 17. Kiểm thử bảo mật application properties

Chỉ kiểm thử môi trường, config server và tài khoản được phê duyệt. Dùng secret thử nghiệm; không in hoặc sao chép credential production vào log hay tài liệu kiểm thử.

### 17.1. Ma trận kiểm thử

| Hạng mục | Tình huống | Kết quả mong đợi |
|---|---|---|
| Default | Security property bị thiếu | Default fail closed |
| Precedence | Nguồn không tin cậy override security property | Bị từ chối hoặc override bị chặn |
| Type validation | Boolean/duration/URI sai kiểu | Startup hoặc reload thất bại an toàn |
| Range | Timeout hoặc size vượt giới hạn | Bị từ chối |
| Cross-field | CORS wildcard cùng credentials | Validation thất bại |
| Unknown property | Property sai tên hoặc không hỗ trợ | Có cảnh báo hoặc fail theo policy |
| Secret storage | Secret xuất hiện trong source/image | Scanner phát hiện và credential được rotate |
| Secret access | Service đọc secret ngoài scope | Secret manager từ chối |
| Log redaction | Config dump chứa secret | Secret không xuất hiện |
| Remote config | Client không xác thực đọc config | Bị từ chối |
| Config integrity | Config version hoặc signature không hợp lệ | Không áp dụng |
| Import | URL/path ngoài allowlist | Bị từ chối |
| Parser | YAML/object payload không an toàn | Bị từ chối |
| Interpolation | Placeholder trỏ tới nguồn không được phép | Bị từ chối |
| Dynamic reload | Một property trong snapshot không hợp lệ | Không áp dụng trạng thái nửa vời |
| Rollback | Config mới gây lỗi bảo mật | Khôi phục last-known-good đã xác minh |
| Feature flag | Tenant sửa flag của tenant khác | Bị từ chối |
| Management endpoint | Endpoint nhạy cảm bị expose ngoài policy | Network/auth policy chặn |
| TLS | Certificate invalid hoặc hostname mismatch | Kết nối thất bại |
| Drift | Runtime value khác desired state | Cảnh báo và xử lý |
| Audit | Security property bị thay đổi | Có actor, source, version và approval |

### 17.2. Kiểm thử precedence

Tạo một property thử nghiệm với giá trị khác nhau ở default, file, environment và command line. Xác minh thứ tự thực tế của framework và ghi lại nguồn tạo effective value. Lặp lại với security-critical property trong môi trường thử nghiệm để bảo đảm nguồn không được phép không thể override.

### 17.3. Kiểm thử dynamic reload

Gửi config hợp lệ rồi config không hợp lệ. Xác minh ứng dụng áp dụng snapshot hợp lệ nguyên tử, không rơi vào trạng thái một phần. Kiểm tra audit, rollback và hành vi khi config server mất kết nối.

### 17.4. Kiểm thử tenant isolation

Tạo hai tenant thử nghiệm với property khác nhau. Thử đọc, sửa, cache và reload chéo tenant; xác minh cấu hình của tenant này không được áp dụng cho tenant khác.

## 18. Giám sát và ứng phó sự cố cấu hình

### 18.1. Tín hiệu bất thường

- Authentication hoặc authorization mode thay đổi không có approval.
- Debug, trace hoặc management endpoint được bật trong production.
- TLS verification bị tắt hoặc trust store thay đổi bất thường.
- Database hoặc outbound endpoint chuyển sang host lạ.
- CORS, cookie hoặc proxy trust thay đổi ngoài baseline.
- Config server publish version ngoài change window.
- Secret reference đổi sang path hoặc identity khác.
- Feature flag bật cho toàn bộ tenant ngoài rollout.
- Effective config drift so với desired state.
- Service reload liên tục hoặc fallback bất thường.

### 18.2. Khi nghi cấu hình bị sửa trái phép

1. Xác định service, environment, property, source và config version.
2. Lưu audit event và effective config đã redaction.
3. Dừng rollout hoặc dynamic reload nếu có thể.
4. Thu hồi identity hoặc quyền publish config bị nghi xâm phạm.
5. Xác định property nào đã ảnh hưởng tới request và dữ liệu.
6. Khôi phục phiên bản cấu hình đã xác minh.
7. Rotate secret nếu config hoặc log có thể đã làm lộ credential.
8. Kiểm tra endpoint, TLS, authentication, CORS và outbound connection.
9. Kiểm tra các service khác dùng chung config source.
10. Bảo toàn log và deployment metadata.
11. Kiểm thử lại effective config và security invariant.
12. Cập nhật inventory, owner và quy trình change control.

Không chỉ khôi phục file trong repository. Cần kiểm tra environment override, remote config, mounted file và dynamic state vì chúng có thể tiếp tục ghi đè cấu hình đã khôi phục.

## 19. Những sai lầm thường gặp

- **Chỉ review file cấu hình:** bỏ qua environment variable, CLI và remote override.
- **Đặt secret trong application.properties:** credential có thể đi vào source, image hoặc artifact.
- **Tin masking là đủ:** secret vẫn có thể bị đọc qua process, file hoặc network.
- **Dùng default permissive:** ứng dụng mở quyền khi config bị thiếu.
- **Không validate effective value:** cấu hình cuối cùng có thể khác giá trị đã review.
- **Cho remote config sửa mọi property:** một nguồn có thể thay đổi cả authentication và network.
- **Bind arbitrary map:** property không dự kiến có thể ghi đè security setting.
- **Evaluate expression từ config:** biến cấu hình thành đường thực thi code.
- **Import URL tùy ý:** tạo SSRF hoặc đọc nguồn ngoài phạm vi.
- **Expose toàn bộ actuator/management endpoint:** tiết lộ thông tin hoặc mở thao tác quản trị.
- **Dùng wildcard CORS cùng credentials:** mở rộng origin ngoài dự kiến.
- **Tắt TLS verification để sửa lỗi:** cho phép kết nối tới endpoint giả mạo.
- **Không version hóa feature flag:** khó biết ai đã bật tính năng và khi nào.
- **Reload từng property riêng lẻ:** tạo trạng thái cấu hình nửa cũ nửa mới.
- **Không kiểm tra tenant isolation:** cấu hình của tenant này ảnh hưởng tenant khác.
- **Không theo dõi drift:** thay đổi thủ công tồn tại ngoài source of truth.

## 20. Checklist thiết kế và vận hành

Trước khi đưa ứng dụng vào production, hãy kiểm tra:

- [ ] Có inventory property và owner.
- [ ] Property được phân loại theo sensitivity và security impact.
- [ ] Source of truth và precedence được ghi rõ.
- [ ] Security-critical property chỉ nhận giá trị từ nguồn được bảo vệ.
- [ ] Default cho authentication, authorization và TLS là fail closed.
- [ ] Property được bind vào type rõ ràng và validate range.
- [ ] Cross-field invariant được kiểm tra.
- [ ] Unknown/deprecated property được phát hiện.
- [ ] Không bind request hoặc arbitrary map vào security settings.
- [ ] Secret được lưu trong secret manager hoặc cơ chế phù hợp.
- [ ] Environment variable và secret file có quyền truy cập tối thiểu.
- [ ] Secret được redaction khỏi log, diagnostics và error.
- [ ] Remote config có authentication, authorization và integrity.
- [ ] Config import và interpolation bị giới hạn.
- [ ] Parser không dùng unsafe deserialization hoặc expression evaluation không cần thiết.
- [ ] TLS, CORS, cookie, proxy trust và management endpoint có baseline.
- [ ] Feature flag không thay thế authorization.
- [ ] Tenant-specific config có isolation và allowlist.
- [ ] Dynamic reload được validate và áp dụng nguyên tử.
- [ ] Config change có owner, approval, audit và rollback.
- [ ] Effective config được kiểm tra sau deploy.
- [ ] Drift và thay đổi ngoài change record được cảnh báo.
- [ ] Có kiểm thử precedence, secret leakage, tenant isolation và rollback.

## 21. Ví dụ thực hành: cấu hình an toàn cho web API

Giả sử một web API dùng OIDC để xác thực, PostgreSQL làm database, một service nội bộ để gửi thông báo và Spring Boot Actuator cho health monitoring. Mục tiêu là cấu hình riêng theo environment, giữ secret ngoài artifact và không expose endpoint quản trị.

### 21.1. Ví dụ application.properties

~~~properties
spring.application.name=invoice-api
server.port=8080
server.error.include-message=never
server.error.include-stacktrace=never

app.security.oidc.issuer-uri=https://identity.example.internal
app.security.oidc.audience=invoice-api
app.security.session.max-idle=15m
app.security.cors.allowed-origins=https://portal.example.internal

spring.datasource.url=jdbc:postgresql://db.internal.example:5432/invoice
spring.datasource.username=invoice_runtime
spring.datasource.password=<SECRET_MANAGER_REFERENCE>
spring.datasource.hikari.maximum-pool-size=20
spring.datasource.hikari.connection-timeout=5s

management.endpoints.web.exposure.include=health
management.endpoint.health.show-details=never
logging.level.root=INFO
~~~

Đây là cấu hình minh họa theo phong cách Spring Boot. Tên property và đơn vị duration cần được kiểm tra theo phiên bản framework thực tế. Giá trị password ở đây chỉ là placeholder; runtime cần lấy secret từ secret manager hoặc cơ chế được phê duyệt. Không commit credential thật vào file.

### 21.2. Tách theo environment

- Development dùng database và identity provider riêng.
- Staging dùng role và secret staging.
- Production dùng identity và secret production, được cấp qua workload identity.
- Production config chỉ được publish từ pipeline được bảo vệ.
- Environment variable chỉ override property nằm trong allowlist.

### 21.3. Validation

Khi khởi động, ứng dụng kiểm tra:

- OIDC issuer thuộc allowlist và dùng HTTPS.
- Audience không rỗng.
- Session idle timeout nằm trong range đã duyệt.
- CORS origin là origin cụ thể, không wildcard khi dùng credential.
- Database TLS verification được bật theo policy.
- Pool size và timeout nằm trong giới hạn.
- Chỉ health endpoint được expose qua management web.
- Không có debug mode hoặc error stack trace trong production.

Nếu validation security-critical thất bại, ứng dụng không nhận traffic và phát cảnh báo; không tự chuyển sang authentication hoặc TLS permissive.

### 21.4. Thay đổi cấu hình

1. Người vận hành tạo change record.
2. Pipeline validate schema và policy.
3. Người có thẩm quyền review property security-sensitive.
4. Config được publish thành version mới.
5. Một instance canary tải config, validate và báo effective version.
6. Theo dõi authentication, database và error metrics.
7. Rollout theo nhóm; rollback nếu invariant bị vi phạm.
8. Audit ghi actor, version, property names và kết quả, không ghi secret value.

### 21.5. Kiểm thử

- Environment variable không được phép không thể override OIDC issuer.
- Secret password không xuất hiện trong log hoặc actuator.
- CORS origin ngoài allowlist bị từ chối.
- Management endpoint env/config không được expose.
- Config server không xác thực không thể đọc hoặc publish cấu hình.
- Config không hợp lệ không được áp dụng một phần.
- Runtime effective config khớp version đã phê duyệt.

Ví dụ này cho thấy application properties cần được quản lý như một phần của release và access control. File cấu hình chỉ là một nguồn; điều quan trọng là giá trị hiệu lực, nguồn gốc và quyền thay đổi của chúng.

## 22. Tự kiểm tra

1. Vì sao application properties thuộc attack surface?
2. Effective configuration khác file cấu hình như thế nào?
3. Vì sao cần document precedence giữa file, environment và remote config?
4. Những property nào nên fail closed khi thiếu hoặc lỗi?
5. Vì sao secret manager reference vẫn cần được bảo vệ?
6. Property binding quá rộng có thể gây mass assignment hoặc property pollution ra sao?
7. Remote config server cần những kiểm soát identity và integrity nào?
8. Vì sao dynamic configuration cần atomic update và rollback?
9. Feature flag có thể thay thế authorization không?
10. Inventory cần ghi những gì mà không lưu raw secret?

Application properties quyết định hành vi runtime và có thể thay đổi trực tiếp ranh giới bảo mật của ứng dụng. Thiết kế an toàn xác định source of truth và precedence, dùng typed schema và validation, tách secret, bảo vệ remote config, giới hạn dynamic change, kiểm tra effective value và audit mọi thay đổi quan trọng. Khi inventory bao phủ cả file, environment, secret manager, config server và feature flag, tổ chức có thể phát hiện cấu hình bị override hoặc drift trước khi nó mở ra đường truy cập ngoài dự kiến.
