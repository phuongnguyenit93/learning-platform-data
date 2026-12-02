# Profile setting

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vai trò của application profile trong việc chọn cấu hình theo môi trường hoặc mục đích chạy.
- Phân biệt profile setting, environment variable, configuration source và feature flag.
- Lập bản đồ nguồn kích hoạt profile, thứ tự ưu tiên cấu hình, profile group/include và cấu hình kế thừa.
- Đánh giá rủi ro khi profile không an toàn được kích hoạt trên production.
- Kiểm soát ai có thể đặt, thay đổi hoặc ghi đè profile trong source, CI/CD, container, Kubernetes và cloud control plane.
- Thiết kế default profile an toàn, allowlist profile và cơ chế fail closed khi cấu hình mâu thuẫn.
- Bảo vệ secret, authentication, authorization, TLS, logging và network policy theo profile.
- Phát hiện profile drift, profile lạ, debug mode và cấu hình production bị ghi đè.
- Kiểm thử profile selection và effective configuration mà không làm lộ secret hoặc thay đổi production ngoài phạm vi.

## 1. Profile setting là gì?

**Application profile** là một nhãn hoặc tập hợp điều kiện được ứng dụng sử dụng để chọn cấu hình phù hợp với một môi trường hay mục đích chạy. Ví dụ, một ứng dụng có thể dùng profile development, test, staging và production. Mỗi profile có thể chọn endpoint, logging, feature, data source, cache, security policy hoặc dependency khác nhau.

**Profile setting** là cấu hình xác định profile nào được kích hoạt, profile nào được kết hợp và quy tắc nào quyết định cấu hình có hiệu lực.

Profile thường được dùng để:
- Chọn database hoặc API endpoint theo môi trường.
- Bật/tắt debug, tracing và diagnostic.
- Chọn authentication provider hoặc security integration.
- Chọn cache, message broker và storage.
- Chọn TLS certificate hoặc trust store.
- Bật cấu hình test, mock hoặc sandbox.
- Điều chỉnh logging và monitoring.
- Chọn adapter hoặc implementation cho một dependency.
- Nạp cấu hình đặc thù theo region, deployment hoặc workload.

Profile không phải là ranh giới bảo mật tự thân. Việc đặt tên một cấu hình là production không khiến cấu hình đó an toàn; việc đặt tên là test cũng không đảm bảo dữ liệu và quyền trong môi trường test không nhạy cảm.

## 2. Vì sao profile setting thuộc configuration attack surface?

Profile có thể thay đổi hành vi của toàn bộ ứng dụng. Một profile sai hoặc bị kích hoạt trái phép có thể:
- Bật debug endpoint hoặc verbose error.
- Tắt authentication, authorization hoặc CSRF protection.
- Dùng database, queue hoặc API endpoint không đúng môi trường.
- Chuyển traffic qua proxy hoặc host không tin cậy.
- Bật mock service trong môi trường cần dependency thật.
- Tắt TLS verification hoặc chọn trust store sai.
- Nạp secret, certificate hoặc credential của môi trường khác.
- Bật migration, seed hoặc cleanup job không phù hợp.
- Thay đổi log retention, audit hoặc monitoring.
- Kích hoạt implementation thử nghiệm có quyền rộng.

Rủi ro xuất hiện khi profile được đặt từ nhiều nguồn, có default không an toàn, được ghi đè bởi command line hoặc environment variable, hoặc được thay đổi qua control plane mà không có approval và audit.

### 2.1. Tài sản cần kiểm kê

- Tên profile và mục đích.
- Profile mặc định và profile được phép.
- Nguồn kích hoạt profile.
- Profile group, include, inheritance hoặc composition.
- File cấu hình theo profile.
- Cấu hình security, network, data và logging trong mỗi profile.
- Environment variable, command-line argument và system property.
- CI/CD variable, deployment manifest và release parameter.
- Secret reference, certificate và workload identity.
- Feature flag và điều kiện kích hoạt liên quan.
- Runtime configuration API hoặc dynamic configuration service.
- Owner, approver, audit và lịch rà soát.

### 2.2. Inventory tối thiểu

| Trường | Nội dung |
|---|---|
| Application ID | Mã định danh ứng dụng |
| Profile name | Tên profile |
| Purpose | Mục đích sử dụng |
| Allowed environments | Môi trường được phép kích hoạt |
| Activation source | File, environment, CLI, platform hoặc API |
| Default behavior | Profile khi không có giá trị |
| Included profiles | Profile được kết hợp |
| Configuration files | File hoặc document được nạp |
| Security controls | Authentication, authorization, TLS, audit |
| Data endpoints | Database, cache, queue, storage và API |
| Secret references | Secret manager path hoặc credential reference |
| Override policy | Nguồn nào được phép ghi đè |
| Owner/approver | Người chịu trách nhiệm và phê duyệt |
| Monitoring | Audit, drift detection và alert |
| Review | Bằng chứng, exception và ngày rà soát |

Inventory chỉ lưu tên biến, profile, metadata và reference. Không đưa password, token, private key hoặc secret value vào bảng inventory.

## 3. Profile selection và trust boundary

Một ứng dụng có thể nhận profile từ source code, file cấu hình, environment variable, command line, container runtime, orchestrator hoặc cloud control plane.

~~~mermaid
flowchart TD
    A[Source defaults] --> F[Configuration resolution]
    B[Config files] --> F
    C[Environment variables] --> F
    D[Command line / system properties] --> F
    E[Deployment platform] --> F
    G[Profile allowlist and validation] --> F
    F --> H[Active profile set]
    H --> I[Effective configuration]
    I --> J[Application components]
    I --> K[Security controls]
    I --> L[Data and network endpoints]
    M[Audit and drift monitoring] --> F
~~~

Sơ đồ mô tả luồng khái niệm. Thứ tự ưu tiên cụ thể phụ thuộc framework, version, config loader và cách triển khai. Cần xác minh precedence thật của ứng dụng thay vì giả định một quy tắc chung.

### 3.1. Các ranh giới tin cậy

- Repository và file cấu hình.
- Developer workstation và local shell.
- CI control plane và runner.
- Container image và runtime configuration.
- Kubernetes API, ConfigMap, Secret và Pod specification.
- Cloud task/function/app configuration.
- Secret manager và identity provider.
- Runtime admin endpoint hoặc dynamic configuration service.
- Operator, deployment bot và service account.

### 3.2. Câu hỏi lập bản đồ

- Ai có thể chọn profile?
- Ai có thể thay đổi profile sau khi deploy?
- Có profile mặc định nào được kích hoạt khi thiếu cấu hình?
- Có profile nào chứa debug hoặc security bypass?
- Nguồn nào có precedence cao nhất?
- Profile có thể kích hoạt profile khác không?
- Profile group có kéo theo cấu hình không mong muốn không?
- Cấu hình production có thể bị ghi đè từ PR hoặc job không tin cậy không?
- Có thể xem effective profile mà không in secret không?
- Mọi thay đổi profile có được audit và cảnh báo không?

## 4. Phân biệt profile, environment và feature flag

Các khái niệm này có thể liên quan nhưng có mục đích khác nhau.

| Khái niệm | Mục đích | Ví dụ |
|---|---|---|
| Deployment environment | Nơi ứng dụng chạy | dev, staging, production |
| Application profile | Tập cấu hình được kích hoạt | production, read-only, batch |
| Environment variable | Kênh truyền giá trị vào process | APP_PROFILE=production |
| Configuration source | Nơi lưu cấu hình | YAML, JSON, secret manager |
| Feature flag | Bật/tắt tính năng theo điều kiện | new-checkout=true |
| Tenant context | Xác định phạm vi dữ liệu khách hàng | tenant ID đã xác thực |
| Runtime mode | Chế độ hoạt động của process | worker, web, migration |

### 4.1. Profile không phải authorization

Không dùng profile name để quyết định user có được phép truy cập chức năng admin hay dữ liệu nhạy cảm. Authorization phải dựa trên principal, permission và policy được xác thực.

### 4.2. Profile không phải tenant selector

Không cho request của người dùng tự đặt profile hoặc dùng profile để chọn tenant. Tenant context cần được xác minh từ identity và dữ liệu tin cậy ở server side.

### 4.3. Profile không phải feature flag

Profile thường chọn cấu hình ở cấp ứng dụng hoặc deployment. Feature flag thường thay đổi hành vi theo user, cohort hoặc thời điểm. Không dùng profile production/debug để bật tính năng cho một nhóm người dùng.

### 4.4. Environment name không phải bằng chứng

Biến APP_ENV=production hoặc profile=prod chỉ là giá trị cấu hình. Nó không chứng minh ứng dụng đang chạy trong production account, network hoặc workload identity đúng. Xác minh các thuộc tính deployment độc lập.

## 5. Các loại profile phổ biến

Tên profile cần phản ánh mục đích và owner, tránh tạo quá nhiều profile chồng chéo.

| Profile | Mục đích | Kiểm soát cần chú ý |
|---|---|---|
| development | Phát triển local | Không dùng secret production; debug có giới hạn |
| test | Unit/integration test | Fixture riêng, mock có kiểm soát |
| qa | Kiểm thử hệ thống | Identity và dữ liệu test riêng |
| staging | Diễn tập trước release | Security parity với production |
| production | Phục vụ người dùng thật | Hardening, audit và least privilege |
| performance | Load/capacity test | Target, rate và downstream được xác nhận |
| migration | Chạy tác vụ schema/data | Quyền và approval riêng |
| batch/worker | Xử lý nền | Scope dữ liệu và queue rõ ràng |
| read-only | Chỉ đọc dữ liệu | Enforce ở data/API layer, không chỉ tên profile |
| debug | Chẩn đoán | Chỉ dùng trong môi trường và thời gian được phê duyệt |

### 5.1. Tránh profile quá rộng

Một profile tên internal hoặc trusted không mô tả rõ quyền và mục đích. Đặt tên theo use case, owner và môi trường.

### 5.2. Profile kết hợp

Một ứng dụng có thể kết hợp profile production với profile observability hoặc worker. Cần hiểu cấu hình được hợp nhất ra sao và profile nào có thể ghi đè profile khác.

### 5.3. Profile đặc biệt

Migration, bootstrap, admin, debug hoặc maintenance profile có thể có quyền cao. Chỉ kích hoạt trong job riêng, với approval, thời gian và identity cụ thể.

## 6. Default profile và fail-safe behavior

Default profile được sử dụng khi deployment không cung cấp profile tường minh hoặc khi framework kích hoạt profile mặc định.

### 6.1. Default an toàn

Default cần có cấu hình an toàn và không chứa:
- Debug endpoint public.
- Anonymous administration.
- Wildcard CORS hoặc network access.
- TLS verification disabled.
- Credential mặc định.
- Data seeding hoặc destructive migration tự động.
- Secret của môi trường production khác.

### 6.2. Fail closed

Nếu ứng dụng production không nhận được profile bắt buộc, nên dừng khởi động hoặc từ chối phục vụ thay vì tự chuyển sang development/debug.

### 6.3. Không suy đoán từ hostname

Không tự chọn profile production chỉ dựa trên hostname, IP hoặc DNS suffix nếu các giá trị đó có thể bị thay đổi hoặc không đáng tin cậy.

### 6.4. Xác minh environment độc lập

Có thể đối chiếu profile với workload identity, cloud account, namespace, deployment metadata hoặc signed deployment manifest. Nếu các nguồn mâu thuẫn, fail closed và tạo alert.

## 7. Nguồn kích hoạt profile

Profile có thể được kích hoạt qua:
- Default trong code/framework.
- File cấu hình chính.
- File cấu hình profile-specific.
- Environment variable.
- Command-line argument.
- System property hoặc runtime option.
- Container entrypoint và image configuration.
- Kubernetes Pod specification.
- Cloud task/function configuration.
- CI/CD deployment parameter.
- Runtime management API.
- Configuration server hoặc dynamic configuration service.

### 7.1. Quyền sửa nguồn kích hoạt

Người có quyền sửa deployment manifest, pipeline variable hoặc service definition có thể thay profile. Bảo vệ các nguồn này bằng review, branch protection, RBAC và audit.

### 7.2. Nguồn bên ngoài

Không nhận profile từ query string, HTTP header, cookie, request body hoặc dữ liệu do end user kiểm soát. Nếu ứng dụng cần lựa chọn mode theo request, dùng policy riêng và allowlist chức năng thay vì đổi global profile.

### 7.3. CLI và system property

Command line có thể có precedence cao hơn file cấu hình trong một số framework. Bảo vệ entrypoint, startup script và quyền chạy process; tránh để người dùng hoặc job không tin cậy chèn tham số profile.

### 7.4. Runtime mutation

Nếu framework hoặc platform cho phép thay cấu hình khi process đang chạy, cần xác định endpoint, principal, approval, atomicity và rollback. Không cho phép profile switch tùy ý từ giao diện quản trị không được bảo vệ.

## 8. Configuration precedence và override

Khi nhiều nguồn cung cấp cùng một thuộc tính, framework sẽ chọn giá trị hiệu lực theo precedence đã định nghĩa.

Các nguồn thường gặp:
- Default trong code.
- File cấu hình packaged trong artifact.
- File cấu hình bên ngoài.
- Profile-specific file hoặc document.
- Environment variable.
- System property.
- Command-line argument.
- Remote configuration service.
- Runtime override hoặc management API.

Không có thứ tự chung cho mọi framework. Thứ tự còn có thể thay đổi theo version và config loader.

### 8.1. Tài liệu hóa precedence

Ghi lại thứ tự nguồn và các ngoại lệ. Mỗi biến bảo mật quan trọng cần có một source of truth và owner.

### 8.2. Override không mong muốn

Một giá trị debug hoặc endpoint có thể bị ghi đè ở runtime dù file production đã được review. Kiểm tra effective configuration sau khi tất cả nguồn đã được hợp nhất.

### 8.3. Duplicate key

Cùng một key xuất hiện ở nhiều file hoặc document có thể tạo behavior khó dự đoán. Tránh duplicate hoặc xác định rõ nguồn được phép override.

### 8.4. Override có kiểm soát

Chỉ cho phép override trong phạm vi hẹp, có schema, allowlist, owner, approval và audit. Không cho phép wildcard override từ user input.

### 8.5. Không log giá trị secret

Để xác minh precedence, log source, key name, profile set hoặc config version; không in password, token, private key hoặc connection string.

## 9. Profile-specific configuration files

Nhiều framework hỗ trợ file riêng theo profile. Ví dụ trong Spring Boot, application.yaml có thể đi cùng application-development.yaml, application-test.yaml hoặc application-production.yaml.

### 9.1. Quy ước file

Dùng tên profile rõ ràng, thống nhất và được version control. Không tạo file có tên gần giống nhưng khác chữ hoa/thường hoặc dấu gạch gây nhầm lẫn giữa hệ điều hành.

### 9.2. Cấu hình nhạy cảm

File profile-specific không phải nơi phù hợp để lưu secret tĩnh. Dùng secret reference hoặc secret manager; hạn chế quyền đọc file và bảo vệ repository.

### 9.3. Profile document

Một số framework cho phép nhiều document trong cùng file và điều kiện kích hoạt theo profile. Review cả document marker và activation condition.

### 9.4. Include và group

Profile có thể include profile khác hoặc tạo group. Rà soát toàn bộ đồ thị kích hoạt để biết cấu hình nào được nạp cuối cùng.

### 9.5. Không để file debug nằm trong production artifact

Nếu không cần, tách file development/debug khỏi artifact production hoặc bảo đảm profile đó không thể được kích hoạt trong production. Kiểm tra package thực tế, không chỉ repository.

## 10. Ví dụ Spring Boot profile setting

Spring Boot hỗ trợ profile để chọn bean và cấu hình theo môi trường. Một ví dụ khái niệm:

~~~yaml
# application.yaml
spring:
  profiles:
    default: safe
  application:
    name: order-api

management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

File profile riêng:

~~~yaml
# application-production.yaml
server:
  error:
    include-message: never

logging:
  level:
    root: INFO

management:
  endpoint:
    health:
      show-details: never
~~~

Kích hoạt profile từ deployment:

~~~bash
SPRING_PROFILES_ACTIVE=production
~~~

Đây là ví dụ minh họa. Cần xác minh behavior theo Spring Boot version, config source và deployment platform đang dùng. Không lưu secret thật trong file YAML hoặc command line.

### 10.1. Profile group

Spring Boot hỗ trợ nhóm profile để kích hoạt nhiều profile cùng nhau. Ví dụ khái niệm:

~~~yaml
spring:
  profiles:
    group:
      production:
        - prod-database
        - prod-observability
~~~

Khi profile production được kích hoạt, các profile thành viên có thể cùng được kích hoạt theo semantics của framework. Cần review mọi file thành viên và precedence khi hợp nhất.

### 10.2. Profile activation trong document

Một số cấu hình Spring Boot sử dụng spring.config.activate.on-profile để chọn document theo profile. Các thuộc tính điều khiển active/default/include/group có giới hạn vị trí khai báo theo phiên bản; không đặt chúng tùy tiện trong profile-specific document.

### 10.3. Bean activation

Annotation hoặc điều kiện profile có thể quyết định bean nào được tạo. Review bean production/test, mock adapter, security filter, data seeder và scheduled job để tránh implementation thử nghiệm xuất hiện trong production.

## 11. Profile setting trong các framework khác

Khái niệm profile tồn tại ở nhiều nền tảng nhưng tên và precedence khác nhau.

- **ASP.NET Core:** environment name và configuration providers có thể chọn appsettings theo environment.
- **Node.js:** ứng dụng thường tự định nghĩa APP_ENV/NODE_ENV hoặc config module; không có một profile model thống nhất cho mọi ứng dụng Node.
- **Python:** framework hoặc ứng dụng thường dùng settings module, environment variable và config object.
- **Java/Spring:** Spring profiles có thể điều khiển bean và config document.
- **.NET deployment:** environment name, appsettings và provider order cần được xác minh theo host/runtime.
- **Mobile app:** build flavor hoặc build configuration có thể chọn endpoint và feature theo bản build.

Không áp dụng quy tắc của Spring Boot cho framework khác. Tài liệu hóa profile model và precedence của chính ứng dụng.

## 12. Profile và security controls

Profile có thể thay đổi các kiểm soát bảo mật. Cần review ít nhất các nhóm sau trong từng profile.

### 12.1. Authentication

Xác định identity provider, token validation, session policy và anonymous access. Profile test không nên vô tình được dùng trong production.

### 12.2. Authorization

Role mapping, permission và admin endpoint phải được enforce ở application/data layer. Không dựa vào profile name để cấp quyền.

### 12.3. TLS và certificate

Kiểm tra TLS version, hostname verification, trust store, client certificate và certificate path. Không dùng cấu hình test chấp nhận mọi certificate trong production.

### 12.4. Network exposure

Review bind address, port, ingress, egress, proxy và service discovery. Profile development không nên làm production listener bind wildcard ngoài policy.

### 12.5. Logging và diagnostics

Debug logging, stack trace, actuator/management endpoint và diagnostic bundle cần policy theo môi trường. Production phải hạn chế thông tin trả về client.

### 12.6. Data protection

Profile không được tự chuyển database hoặc storage sang nguồn khác ngoài allowlist. Kiểm tra encryption, backup, retention và data classification.

### 12.7. Audit

Security-sensitive profile change, override, runtime activation và configuration reload cần audit event.

## 13. Debug, development và test profile

Development/test profile thường cần công cụ hỗ trợ nhanh, nhưng các tiện ích này có thể trở thành rủi ro nếu bị kích hoạt ngoài môi trường cho phép.

Các cấu hình cần rà soát:
- Debug endpoint và remote debugger.
- Verbose error và stack trace.
- Mock authentication hoặc fixed test user.
- In-memory database hoặc test database.
- Seed data và fixture.
- CORS rộng cho local frontend.
- TLS verification tắt trong test.
- Admin account mặc định.
- Hot reload và dynamic class loading.
- Diagnostic console và profiler.

### 13.1. Mock authentication

Mock identity chỉ được dùng trong test cô lập. Không cho phép request bên ngoài kích hoạt mock authentication hoặc bypass token validation.

### 13.2. Test data seeding

Seed job có thể xóa hoặc tạo dữ liệu. Chỉ chạy trong data store test đã xác minh; không cho profile nhầm kích hoạt seed/cleanup trên production.

### 13.3. Debug interface

Remote debugger, console và diagnostic endpoint cần bind vào interface phù hợp, authentication và network restriction. Tắt khi không cần.

### 13.4. Test profile không phải sandbox

Test profile vẫn có thể dùng cloud credential, network route hoặc dữ liệu thật. Đánh giá resource và identity thực tế.

## 14. Production profile và hardening

Production profile cần cấu hình rõ ràng và kiểm tra trước khi nhận traffic.

Baseline có thể gồm:
- Debug và development tool tắt.
- Error response không chứa stack trace hoặc secret.
- Authentication/authorization bắt buộc theo use case.
- TLS verification và trust store đúng.
- Management endpoint chỉ expose tối thiểu.
- Logging có redaction và retention phù hợp.
- Database/queue/storage endpoint thuộc production allowlist.
- Credential ngắn hạn hoặc secret reference.
- Audit và monitoring được bật.
- Migration, seed và destructive job cần approval riêng.

### 14.1. Production profile không tự bảo vệ production

Cần xác minh cloud account, workload identity, namespace, network, endpoint và deployment provenance độc lập.

### 14.2. Startup validation

Khi profile production được kích hoạt, ứng dụng có thể kiểm tra các invariant bắt buộc như debug disabled, approved identity provider, TLS verification enabled và endpoint nằm trong allowlist.

### 14.3. Không có fallback insecure

Nếu production config thiếu secret hoặc certificate, fail startup hoặc fail readiness theo policy. Không fallback sang anonymous, plaintext hoặc mock service.

## 15. Profile group, include và inheritance

Một số framework cho phép profile bao gồm hoặc kích hoạt profile khác. Cơ chế này giúp tái sử dụng nhưng tạo quan hệ phụ thuộc.

### 15.1. Activation graph

Lập đồ thị profile gốc, profile được include/group và file tương ứng. Kiểm tra vòng lặp, tên không tồn tại và profile được kích hoạt ngoài dự kiến.

### 15.2. Override order

Nếu nhiều profile cùng định nghĩa một key, giá trị cuối phụ thuộc thứ tự và framework. Không dựa vào thứ tự hiển thị trong file; kiểm tra effective configuration.

### 15.3. Profile collision

Tránh hai profile độc lập cùng sửa security-critical property. Nếu cần, chỉ định owner và quy tắc precedence.

### 15.4. Inheritance không đồng nghĩa kế thừa an toàn

Một profile base có thể chứa giá trị yếu rồi profile con quên override. Dùng baseline rõ ràng và policy check để bảo đảm mọi profile production đáp ứng yêu cầu.

### 15.5. Unknown profile

Từ chối profile không nằm trong allowlist. Không âm thầm bỏ qua typo khiến ứng dụng chạy với default không mong muốn.

## 16. Profile setting trong container và Kubernetes

Container image có thể chứa cấu hình mặc định; runtime có thể override bằng environment hoặc command. Kubernetes có thể đặt profile trong Pod spec, ConfigMap, Secret hoặc Helm values.

### 16.1. Image configuration

Không bake secret hoặc profile production nhạy cảm vào image. Ưu tiên một image đã xác minh, cấu hình được cấp khi deploy.

### 16.2. Pod environment

Bảo vệ quyền sửa Pod spec, env, command và args. Principal có thể thay SPRING_PROFILES_ACTIVE hoặc biến tương tự có thể đổi cấu hình runtime.

### 16.3. ConfigMap và Secret

ConfigMap dành cho cấu hình không bí mật. Secret cần RBAC, encryption at rest và secret lifecycle. Không đưa giá trị secret vào profile file trong source.

### 16.4. Helm và Kustomize

Review values, overlays, patch và template render. Một overlay production có thể bị ghi đè bởi values file khác hoặc command-line set parameter.

### 16.5. Namespace và cluster

Không xem namespace là ranh giới tuyệt đối. Giới hạn RBAC, admission policy, network policy và quyền quản trị cluster.

### 16.6. Rollout

Thay profile thường cần tạo Pod mới hoặc restart process. Kiểm tra rollout hoàn tất, old Pod đã dừng và không còn workload chạy profile cũ.

## 17. Profile setting trong CI/CD và cloud

Pipeline có thể chọn profile thông qua variable, parameter, task definition hoặc deployment manifest.

### 17.1. Protected variable

Giới hạn ai có thể sửa profile variable cho production. Dùng protected branch/tag, environment approval và audit.

### 17.2. Untrusted pull request

Code từ fork hoặc pull request không tin cậy không được đặt profile để nhận secret production, deployment role hoặc runner có network nội bộ.

### 17.3. Build-time và runtime

Phân biệt profile dùng khi build với profile dùng khi chạy. Build-time profile có thể ảnh hưởng source bundle, endpoint, dependency hoặc feature được đóng gói; runtime profile chọn cấu hình process.

### 17.4. Cloud control plane

Quyền sửa task definition, function configuration, app settings hoặc deployment slot có thể thay profile. Tách quyền deploy, quyền sửa config và quyền đọc secret khi phù hợp.

### 17.5. Release promotion

Promote cùng artifact đã kiểm thử, thay cấu hình qua nguồn được quản lý. Tránh rebuild artifact khác chỉ để chuyển profile nếu điều đó làm mất provenance.

## 18. Secret và credential theo profile

Profile có thể chọn secret reference khác nhau cho dev, staging và production. Tuy nhiên, secret value cần được quản lý độc lập với profile file.

Cần:
- Secret manager path riêng theo workload/environment.
- Role chỉ đọc đúng secret cần thiết.
- Short-lived credential khi nền tảng hỗ trợ.
- Rotation và revoke.
- Audit access và version.
- Không ghi secret vào log hoặc effective config dump.
- Không chia sẻ signing key giữa test và production.
- Không cho profile debug đọc secret production.

### 18.1. Profile không phải secret boundary

Nếu process có thể kích hoạt profile khác và đọc secret manager, cần IAM policy ngăn nó lấy secret ngoài scope. Tên profile không thể thay thế access control.

### 18.2. Secret reference validation

Kiểm tra secret reference thuộc environment/account/namespace đúng. Không cho cấu hình từ pull request trỏ tới secret path production.

### 18.3. Rotation

Sau khi thay secret reference, xác minh workload đã reload hoặc restart và credential cũ đã được revoke. Không chỉ kiểm tra file cấu hình mới.

## 19. Dynamic configuration và runtime profile switch

Một số hệ thống hỗ trợ cập nhật cấu hình khi ứng dụng đang chạy. Việc đổi profile runtime có thể ảnh hưởng đồng thời nhiều component.

Rủi ro:
- Một số component reload, số khác giữ giá trị cũ.
- Request đang chạy gặp cấu hình nửa cũ nửa mới.
- Credential hoặc connection pool không được thay đồng bộ.
- Profile switch bật debug hoặc thay endpoint.
- Admin API bị lạm dụng để thay đổi runtime.

Biện pháp:
- Hạn chế runtime profile switch nếu không cần.
- Yêu cầu authentication, authorization và approval.
- Validate toàn bộ cấu hình trước khi áp dụng.
- Áp dụng atomic update hoặc versioned config khi có thể.
- Ghi audit trước/sau, actor và reason.
- Có rollback và health verification.
- Không cho user request trực tiếp kích hoạt profile switch.

## 20. Feature flag và profile interaction

Feature flag có thể tương tác với profile nhưng cần có policy riêng.

### 20.1. Security invariant

Một feature flag không được tắt authentication, authorization, audit hoặc TLS verification nếu policy yêu cầu chúng. Security invariant phải được enforce ở backend.

### 20.2. Profile-specific flag

Có thể đặt default flag theo profile, nhưng runtime targeting cần owner, scope, expiry và audit.

### 20.3. Flag drift

Flag có thể tồn tại lâu sau khi experiment kết thúc. Rà soát flag không owner, flag debug và flag có thể mở chức năng admin.

### 20.4. Không dùng flag thay permission

Ẩn nút trên UI hoặc tắt feature theo profile không ngăn caller gọi API trực tiếp. Authorization vẫn cần được kiểm tra ở server side.

## 21. Validation và policy enforcement

Profile selection cần được kiểm tra trước khi ứng dụng khởi động hoặc nhận traffic.

### 21.1. Allowlist

Định nghĩa danh sách profile hợp lệ và môi trường được phép sử dụng từng profile. Từ chối giá trị lạ, typo hoặc profile không được hỗ trợ.

### 21.2. Cross-field validation

Kiểm tra tổ hợp cấu hình. Ví dụ:
- production không được bật debug.
- production không được dùng mock authentication.
- production endpoint phải thuộc allowlist.
- TLS verification phải bật.
- destructive migration phải có mode/job riêng.
- secret reference phải thuộc đúng account/environment.

### 21.3. Fail closed

Nếu profile hoặc cấu hình không hợp lệ, không chuyển sang cấu hình yếu hơn. Dừng startup hoặc không đưa instance vào service.

### 21.4. Startup/readiness gate

Chỉ readiness khi security invariant được xác minh. Không expose health detail chứa giá trị cấu hình.

### 21.5. Policy as code

Dùng schema validation, unit test cấu hình, policy-as-code hoặc deployment admission policy để ngăn cấu hình không đạt baseline.

## 22. Logging, monitoring và audit profile

Cần ghi lại profile selection và các thay đổi cấu hình có tác động bảo mật.

### 22.1. Sự kiện nên thu thập

- Profile active set lúc startup.
- Source và revision của cấu hình.
- Environment và deployment identity.
- Profile/override change.
- Config reload hoặc runtime switch.
- Profile unknown hoặc validation failure.
- Debug/diagnostic enablement.
- Secret reference/version change.
- Endpoint, TLS hoặc authentication provider change.
- Deployment rollback và rollout result.
- Access tới management/configuration API.

### 22.2. Tín hiệu bất thường

- Production chạy profile development, test hoặc debug.
- Profile active set khác deployment manifest.
- Nguồn override không được phê duyệt.
- Profile mới xuất hiện mà không có change record.
- Debug bật hoặc management endpoint mở rộng.
- Production endpoint trỏ tới sandbox/test host.
- Secret reference thuộc sai environment.
- Runtime profile switch ngoài lịch.
- Configuration precedence thay đổi sau upgrade.
- Startup validation bị bypass hoặc tắt.

### 22.3. Log an toàn

Ghi profile name, source, config version và validation result. Không ghi password, token, private key hoặc full effective configuration.

### 22.4. Audit integrity

Đẩy audit event tới hệ thống tập trung có retention và quyền độc lập. Người có quyền sửa profile không nên có thể xóa dấu vết tập trung.

## 23. Configuration drift và profile review

Profile có thể thay đổi trong source, CI, platform hoặc runtime. Drift làm cho cùng một artifact chạy với behavior khác nhau.

### 23.1. Baseline

Lưu baseline profile và security invariant theo application/environment. Baseline phải có owner và version.

### 23.2. Effective configuration

Thu thập metadata của cấu hình hiệu lực: profile active set, source, version và key status. Redact secret values.

### 23.3. Drift detection

So sánh runtime với baseline và deployment declaration. Cảnh báo khi profile lạ, debug bật, endpoint đổi hoặc security control bị tắt.

### 23.4. Review theo sự kiện

Rà soát khi:
- Thêm hoặc xóa profile.
- Thay đổi profile group/include.
- Nâng cấp framework.
- Sửa deployment pipeline.
- Thay đổi secret manager hoặc identity.
- Thêm endpoint hoặc integration.
- Chuyển môi trường hoặc region.

### 23.5. Exception

Exception cần owner, lý do, scope, approver, expiry, compensating control và lịch kiểm tra. Không để profile debug được cho phép vô thời hạn.

## 24. Ví dụ cấu hình profile an toàn

Ví dụ YAML khái niệm minh họa cách tách profile. Cú pháp thực tế cần theo framework.

~~~yaml
application:
  allowed-profiles:
    - development
    - test
    - staging
    - production

  profile-policy:
    production:
      debug: false
      mock-authentication: false
      tls-verification: required
      public-management-endpoints: false
      secret-source: secret-manager
      destructive-jobs: approval-required

    staging:
      debug: false
      mock-authentication: false
      tls-verification: required
      data-source: masked-test-data

    test:
      debug: limited
      mock-authentication: test-fixture-only
      data-source: synthetic-data

    development:
      debug: local-only
      secret-source: local-development-store

runtime:
  reject-unknown-profile: true
  reject-production-debug: true
  log-secret-values: false
  audit-profile-change: true
~~~

Đây là policy minh họa, không phải cấu hình native cho mọi framework. Cần triển khai bằng validation và policy enforcement thật, không chỉ lưu mô tả trong YAML.

## 25. Ứng phó sự cố profile bị kích hoạt hoặc ghi đè trái phép

Khi phát hiện production chạy profile không đúng hoặc security setting bị thay đổi:

### Bước 1: Xác định phạm vi

Ghi application, environment, deployment ID, active profile set, source, config version, principal và thời điểm.

### Bước 2: Bảo toàn bằng chứng

Thu thập deployment manifest, CI run, configuration snapshot đã redact, audit log, startup log và runtime metadata. Không dump secret hoặc full config.

### Bước 3: Containment

Theo incident commander:
- Chặn thay đổi profile hoặc runtime config tiếp theo.
- Tạm dừng rollout hoặc release liên quan.
- Thu hồi principal/token có quyền sửa cấu hình nếu nghi bị lạm dụng.
- Cô lập endpoint debug hoặc management bị mở.
- Ngăn workload kết nối tới endpoint sai nếu cần.
- Bảo toàn audit và deployment evidence.

### Bước 4: Đánh giá tác động

Xác định profile đã bật/tắt control nào, dữ liệu nào bị truy cập, secret nào được nạp, request nào đi tới endpoint sai và có tác vụ migration/seed/cleanup nào chạy không.

### Bước 5: Khôi phục

Khôi phục profile và configuration từ baseline đã xác minh. Sửa source precedence, role và policy. Nếu credential bị lộ, rotate/revoke trước khi đưa instance trở lại service.

### Bước 6: Xác minh

Kiểm tra active profile, effective config metadata, identity, TLS, endpoint, audit và readiness. Xác nhận old instance đã dừng.

### Bước 7: Rút kinh nghiệm

Cập nhật allowlist, startup validation, change approval, monitoring và test. Thêm regression test cho profile combination gây sự cố.

## 26. Quy trình kiểm thử profile setting có kiểm soát

### Bước 1: Xác nhận phạm vi

Ghi application, framework/version, environment, profile được phép, source cấu hình, principal và thao tác được phép. Không thử kích hoạt profile debug hoặc production trên hệ thống ngoài scope.

### Bước 2: Thu thập metadata read-only

Lấy profile names, active profile set, config source, precedence, profile group/include và owner. Không đọc secret value.

### Bước 3: Kiểm tra allowlist và default

Xác minh profile lạ bị từ chối và default không kích hoạt cấu hình yếu. Dùng fixture trong môi trường test.

### Bước 4: Kiểm tra precedence

Đặt giá trị canary không nhạy cảm ở các source test để xác minh nguồn ưu tiên. Không override production security setting để thử.

### Bước 5: Kiểm tra profile composition

Xác minh group/include, file profile-specific và document activation. Kiểm tra duplicate key và profile không tồn tại.

### Bước 6: Kiểm tra security invariant

Xác nhận production profile không bật debug, mock auth, insecure TLS hoặc public management endpoint. Xác nhận authorization được enforce độc lập với profile.

### Bước 7: Kiểm tra CI/CD và platform

Review variable scope, protected environment, Pod spec, Helm values, task definition và quyền sửa profile.

### Bước 8: Kiểm tra secret isolation

Xác minh profile chỉ tham chiếu secret đúng environment và workload. Không in hoặc export secret value.

### Bước 9: Kiểm tra audit/drift

Tạo một thay đổi test được phê duyệt để xác nhận audit, alert và drift detection hoạt động.

### Bước 10: Kiểm tra rollback

Dùng deployment fixture để xác nhận rollback khôi phục đúng profile/config version và không khôi phục credential đã revoke.

### Bước 11: Ghi bằng chứng

Ghi active profile, source, version, principal, policy và kết quả. Redact secret và dữ liệu nhạy cảm.

## 27. Ví dụ lệnh kiểm tra read-only

Các lệnh sau chỉ minh họa cách xem metadata hoặc kiểm tra cấu hình trong workspace được phê duyệt. Tham số thực tế phụ thuộc framework và nền tảng.

Kiểm tra biến profile mà không in giá trị secret:

~~~bash
if [ -n "$SPRING_PROFILES_ACTIVE" ]; then
  printf '%s\n' "SPRING_PROFILES_ACTIVE is set"
else
  printf '%s\n' "SPRING_PROFILES_ACTIVE is not set"
fi
~~~

Xem profile được khai báo trong file cấu hình repository:

~~~bash
rg -n "profiles:|active:|default:|include:|group:" config/ application*.yml
~~~

Kiểm tra trạng thái Git của cấu hình:

~~~bash
git status --short --branch
~~~

Xem diff cấu hình mà không áp dụng:

~~~bash
git diff -- config/
~~~

Kiểm tra Kubernetes deployment metadata, không dump Secret object:

~~~bash
kubectl get deployment APP_NAME -n NAMESPACE -o yaml
~~~

Lệnh xem Deployment có thể hiển thị tên biến, Secret reference, image, command và cấu trúc nội bộ. Review output trước khi lưu hoặc chia sẻ; không dùng lệnh đọc Secret object để kiểm tra profile.

Kiểm tra quyền đọc Pod và ConfigMap trong namespace được phê duyệt:

~~~bash
kubectl auth can-i get pods -n NAMESPACE
kubectl auth can-i get configmaps -n NAMESPACE
~~~

Không chạy lệnh thay đổi profile, restart, rollout, patch hoặc set environment trên production trong bước kiểm kê read-only.

## 28. Ví dụ thực tế: Spring Boot API trên Kubernetes

Một API service có ba môi trường development, staging và production. Spring Boot dùng profile để chọn database, logging, health detail và integration. Kubernetes deployment đặt SPRING_PROFILES_ACTIVE trong Pod specification.

Quy trình đánh giá:

1. **Source of truth:** xác định profile policy và deployment repository được bảo vệ.
2. **Allowlist:** chỉ chấp nhận development, staging và production.
3. **Activation:** production profile được đặt từ protected deployment pipeline, không lấy từ request.
4. **Precedence:** kiểm tra environment, command line và config source để tránh override ngoài ý muốn.
5. **Security:** production không bật debug, mock authentication hoặc management endpoint rộng.
6. **Data:** mỗi profile trỏ tới data store đúng môi trường; staging dùng dữ liệu đã masking.
7. **Secret:** database credential được tham chiếu từ secret manager và chỉ workload tương ứng đọc được.
8. **Network:** production endpoint và egress được giới hạn theo baseline.
9. **CI/CD:** pull request không tin cậy không thể sửa protected variable hoặc deploy production.
10. **Runtime:** rollout tạo Pod mới; xác minh old Pod đã dừng và active profile đúng.
11. **Audit:** thay đổi profile, Helm values và Pod spec được ghi lại.
12. **Monitoring:** alert khi production chạy development/test/debug hoặc endpoint đổi sang sandbox.
13. **Recovery:** rollback về deployment revision đã xác minh, sau đó kiểm tra profile và credential lifecycle.

Kết quả mong muốn là profile được chọn từ nguồn có kiểm soát, security invariant không phụ thuộc vào tên profile và cấu hình hiệu lực có thể truy vết.

## 29. Mẫu inventory cho profile setting

Ví dụ metadata minh họa:

~~~yaml
application_id: ORDER-API-01
owner: order-platform
framework: spring-boot
profile_policy:
  allowed:
    - development
    - test
    - staging
    - production
  unknown_profile: reject
  default_profile: safe
activation:
  source: protected_deployment_configuration
  request_controlled: false
  runtime_switch: disabled
profiles:
  production:
    debug: false
    mock_authentication: false
    tls_verification: required
    management_exposure: minimal
    secret_source: secret_manager
    data_store: production_only
  staging:
    debug: false
    mock_authentication: false
    tls_verification: required
    data_store: masked_test_data
  test:
    debug: limited
    mock_authentication: fixture_only
    data_store: synthetic
  development:
    debug: local_only
    data_store: local_test
composition:
  groups_reviewed: true
  include_graph_validated: true
  duplicate_security_keys: prohibited
override:
  precedence_documented: true
  production_override: protected_and_audited
monitoring:
  active_profile: recorded
  config_drift: alerted
  debug_enablement: alerted
  secret_values_in_logs: prohibited
review:
  owner: order-platform
  date: "2027-05-01"
~~~

Các giá trị chỉ mang tính minh họa. Inventory thật cần phản ánh framework, nguồn kích hoạt, effective configuration và policy được xác minh.

## 30. Những sai lầm thường gặp

**Coi profile name là ranh giới bảo mật:** profile không thay thế authentication, authorization, IAM hoặc network isolation.

**Dùng default development khi thiếu cấu hình:** ứng dụng production có thể khởi chạy với debug hoặc mock service.

**Nhận profile từ request:** user có thể kích hoạt cấu hình không dành cho họ.

**Chỉ kiểm tra file YAML chính:** environment, CLI hoặc remote config có thể override giá trị.

**Cho rằng profile group đơn giản:** include/group có thể kích hoạt thêm file và ghi đè security property.

**Đặt secret trong profile file:** repository, artifact hoặc diagnostic có thể làm lộ credential.

**Dùng mock authentication trên production:** profile nhầm có thể bypass identity validation.

**Dùng chung profile giữa staging và production:** endpoint, data và secret có thể bị trộn lẫn.

**Không kiểm tra active profile sau rollout:** deployment có thể chạy profile cũ hoặc profile không mong muốn.

**Bật debug tạm thời rồi quên tắt:** debug có thể tồn tại qua restart hoặc rollout.

**Cho phép runtime profile switch rộng:** admin endpoint bị lạm dụng có thể thay đổi toàn bộ cấu hình.

**Dùng profile thay feature flag hoặc tenant authorization:** có thể tạo bypass ở tầng nghiệp vụ.

**Không audit profile change:** khó xác định ai kích hoạt cấu hình yếu.

**Không validate profile unknown:** typo có thể làm ứng dụng rơi về default ngoài ý muốn.

**Tin production profile tự an toàn:** cloud account, identity và network vẫn cần được xác minh độc lập.

## 31. Checklist rà soát profile setting

- [ ] Mỗi profile có purpose, owner và môi trường được phép.
- [ ] Default profile an toàn và fail closed khi thiếu cấu hình bắt buộc.
- [ ] Profile name nằm trong allowlist.
- [ ] Profile không được nhận từ request hoặc dữ liệu user.
- [ ] Nguồn kích hoạt và configuration precedence được tài liệu hóa.
- [ ] File profile-specific và document activation được kiểm tra.
- [ ] Profile group/include/inheritance có activation graph rõ ràng.
- [ ] Duplicate key và override security-critical bị hạn chế.
- [ ] Development/test/debug profile không thể kích hoạt trái phép trên production.
- [ ] Production không bật debug, mock authentication hoặc insecure TLS.
- [ ] Authentication và authorization được enforce độc lập với profile.
- [ ] Data store, endpoint, proxy và network đúng môi trường.
- [ ] Secret được cấp qua secret manager và tách theo workload/environment.
- [ ] Profile file và deployment manifest được bảo vệ bằng review/RBAC.
- [ ] CI/CD variable và production environment có protection/approval.
- [ ] Untrusted pull request không thể sửa profile production hoặc nhận secret.
- [ ] Container/Kubernetes/Cloud control plane có audit và least privilege.
- [ ] Runtime profile switch bị tắt hoặc có authorization/approval/audit.
- [ ] Startup validation kiểm tra security invariant.
- [ ] Effective configuration có thể kiểm tra mà không lộ secret.
- [ ] Rollout xác minh instance cũ đã dừng và profile mới đã hoạt động.
- [ ] Feature flag không bypass authorization hoặc security invariant.
- [ ] Có alert cho profile lạ, debug enablement và configuration drift.
- [ ] Audit ghi actor, source, revision và thời điểm thay đổi.
- [ ] Exception có owner, scope, expiry và compensating control.
- [ ] Có quy trình incident response và rollback profile.
- [ ] Owner và lịch review được cập nhật.

## 32. Kết luận

Profile setting quyết định tập cấu hình mà ứng dụng sử dụng và có thể ảnh hưởng tới identity, data source, network, TLS, logging, diagnostic và các tác vụ runtime. Attack surface bao gồm profile activation, default, precedence, profile-specific file, group/include, environment variable, command line, CI/CD, container, Kubernetes, cloud control plane và runtime configuration API.

Thiết kế an toàn cần allowlist profile, default an toàn, fail closed khi cấu hình không hợp lệ, bảo vệ mọi nguồn override và kiểm tra effective configuration sau deployment. Profile không phải authorization boundary, tenant selector hoặc secret store. Các security invariant như authentication, authorization, TLS, audit và network policy phải được enforce độc lập với profile name. Audit, drift detection và kiểm thử bằng fixture giúp phát hiện profile sai hoặc bị ghi đè trước khi nó ảnh hưởng production.

## Thuật ngữ cần nhớ

- **Application profile:** nhãn hoặc tập điều kiện chọn cấu hình của ứng dụng.
- **Profile setting:** cấu hình kích hoạt, kết hợp hoặc chọn profile.
- **Active profile:** profile đang được ứng dụng sử dụng.
- **Default profile:** profile được dùng khi không có lựa chọn tường minh.
- **Profile-specific configuration:** file hoặc document cấu hình dành cho profile.
- **Profile group:** nhóm profile được kích hoạt cùng nhau theo framework.
- **Profile include:** cơ chế kích hoạt hoặc nạp profile khác.
- **Configuration precedence:** thứ tự ưu tiên giữa các nguồn cấu hình.
- **Effective configuration:** giá trị cấu hình cuối cùng sau khi hợp nhất các nguồn.
- **Configuration drift:** khác biệt giữa cấu hình thực tế và baseline.
- **Feature flag:** cờ bật/tắt tính năng theo điều kiện.
- **Fail closed:** từ chối hoạt động khi không xác minh được điều kiện an toàn.
- **Allowlist:** danh sách giá trị hoặc nguồn được phép.
- **Runtime configuration:** cấu hình được process sử dụng khi đang chạy.
- **Protected environment:** môi trường triển khai có approval và access policy riêng.
- **Security invariant:** điều kiện bảo mật phải luôn được duy trì.
- **Secret reference:** tham chiếu tới secret được lưu trong secret manager.
- **Profile activation graph:** đồ thị quan hệ kích hoạt giữa các profile.
- **Least privilege:** chỉ cấp quyền tối thiểu cần thiết.

