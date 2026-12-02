# Environment variable

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích cách biến môi trường được gắn với process và được kế thừa bởi process con.
- Lập inventory tên biến, nguồn cấp, owner, scope, thời gian tồn tại và mức nhạy cảm.
- Phân biệt cấu hình thông thường, secret, credential tạm thời và metadata runtime.
- Đánh giá rủi ro rò rỉ qua process environment, log, crash dump, container image, CI runner và control plane.
- Phát hiện nguy cơ khi giá trị biến môi trường được đưa vào shell, command, path, URL, SQL, template hoặc dynamic loader.
- Kiểm soát precedence giữa default, file cấu hình, environment, command line và secret manager.
- Bảo vệ biến môi trường trong Linux, Windows, container, Kubernetes, cloud và CI/CD.
- Thiết kế secret injection, rotation, redaction, access review và audit theo least privilege.
- Kiểm thử việc phân quyền, masking và xử lý giá trị không tin cậy trong phạm vi được phê duyệt.

## 1. Environment variable là gì?

**Environment variable (biến môi trường)** là cặp tên và giá trị được process nhận khi khởi chạy. Ứng dụng và thư viện có thể đọc các biến này để xác định cấu hình, đường dẫn, chế độ chạy, locale, proxy, endpoint hoặc credential.

Ví dụ tên biến thường gặp:
- APP_ENV hoặc NODE_ENV: phân biệt môi trường chạy.
- PORT và HOST: cấu hình listener.
- LOG_LEVEL: mức ghi log.
- DATABASE_URL: thông tin kết nối database.
- API_TOKEN: credential truy cập API.
- HTTP_PROXY và HTTPS_PROXY: proxy outbound.
- PATH: đường dẫn tìm executable.
- HOME hoặc USERPROFILE: thư mục người dùng.
- JAVA_TOOL_OPTIONS hoặc NODE_OPTIONS: tùy chọn runtime.

Tên biến và ý nghĩa phụ thuộc ứng dụng, framework, hệ điều hành và runtime. Một biến không có giá trị nhạy cảm vẫn có thể tiết lộ cấu trúc nội bộ; một biến có vẻ chỉ là cấu hình có thể chứa password, token hoặc private endpoint.

Environment variable là một phần của cấu hình runtime, không phải một kho bí mật được mã hóa. Việc đặt secret vào biến môi trường không tự động bảo vệ secret khỏi process khác, diagnostic tool, log, crash dump hoặc người có quyền quản trị môi trường.

## 2. Vì sao environment variable thuộc attack surface?

Biến môi trường thường được dùng để nối ứng dụng với database, cloud, API, proxy và hệ thống triển khai. Nhiều hệ thống cấp biến qua CI/CD, container orchestrator hoặc control plane. Nếu một principal có thể sửa giá trị hoặc đọc môi trường của process, họ có thể thay đổi hành vi ứng dụng hoặc lấy credential.

Rủi ro thường xuất hiện khi:
- Secret được đặt trong environment của process có nhiều child process.
- Job CI in toàn bộ environment vào log.
- Container image chứa secret trong ENV hoặc build argument.
- Pod nhận Secret qua env nhưng quyền đọc Kubernetes Secret quá rộng.
- Environment file có quyền filesystem không phù hợp.
- Giá trị không tin cậy được ghép vào shell command.
- PATH hoặc biến dynamic loader bị kiểm soát bởi attacker.
- Biến cấu hình thay đổi endpoint sang host ngoài dự kiến.
- Debug endpoint hoặc crash dump làm lộ environment.
- Cấu hình khác nhau giữa staging và production gây security drift.

### 2.1. Tài sản cần kiểm kê

- Tên biến và mô tả.
- Nguồn cấp: OS, service manager, container, orchestrator, CI hoặc secret manager.
- Process, container, job hoặc workload nhận biến.
- Environment scope và namespace.
- Owner nghiệp vụ và owner kỹ thuật.
- Classification: public, internal, confidential hoặc secret.
- Quyền đọc và quyền sửa.
- Default value và configuration precedence.
- Rotation, expiry và lifecycle.
- Log, dump, telemetry và artifact có thể lưu giá trị.
- Child process hoặc plugin được kế thừa environment.
- Dependency và downstream endpoint chịu ảnh hưởng.

### 2.2. Inventory tối thiểu

| Trường | Nội dung |
|---|---|
| Variable name | Tên biến |
| Purpose | Mục đích sử dụng |
| Classification | Public, internal, confidential hoặc secret |
| Source | OS, file, secret manager, CI, container hoặc orchestrator |
| Scope | User, process, job, container, pod hoặc host |
| Consumer | Ứng dụng, thư viện hoặc child process |
| Owner | Nhóm chịu trách nhiệm |
| Read access | Principal có thể đọc giá trị |
| Write access | Principal có thể đặt hoặc thay đổi |
| Precedence | Thứ tự ưu tiên khi có nhiều nguồn |
| Lifetime | Thời gian tồn tại và cách rotation |
| Exposure path | Log, dump, inspect API, file hoặc telemetry |
| Validation | Kiểu, format, allowlist và giới hạn |
| Audit | Sự kiện thay đổi và truy cập |
| Review | Bằng chứng, exception và ngày rà soát |

Inventory nên ghi nhận cả tên biến không nhạy cảm lẫn biến chứa secret. Với secret, lưu metadata và reference tới secret manager; không sao chép giá trị thật vào inventory hoặc ticket.

## 3. Process environment và cơ chế kế thừa

Khi process khởi chạy, nó nhận một environment block hoặc environment map. Process con thường kế thừa environment từ process cha trừ khi chương trình tạo process cung cấp environment khác.

~~~mermaid
flowchart TD
    A[OS / Service manager] --> B[Parent process]
    C[Container / Pod specification] --> B
    D[CI job variables] --> B
    E[Secret manager injection] --> B
    B --> F[Application process]
    F --> G[Child process / plugin]
    F --> H[Crash handler / diagnostics]
    F --> I[Application logs / telemetry]
    G --> J[External command or tool]
~~~

Sơ đồ minh họa các đường có thể nhận hoặc quan sát environment. Cách kế thừa và quyền đọc phụ thuộc OS, process boundary, container runtime và cấu hình bảo mật.

### 3.1. Kế thừa tới process con

Một ứng dụng gọi compiler, shell, test runner hoặc helper process có thể vô tình truyền toàn bộ environment. Child process có thể nhận database password hoặc cloud credential dù chỉ cần một số biến cấu hình.

Ưu tiên tạo environment allowlist cho child process. Chỉ truyền biến thật sự cần thiết và loại bỏ secret không liên quan.

### 3.2. Environment snapshot

Nhiều runtime đọc environment khi khởi động hoặc lần đầu khởi tạo cấu hình. Thay đổi ở control plane thường không tự cập nhật process đang chạy; cần restart, rollout hoặc cơ chế reload được thiết kế rõ.

Không giả định rotation đã có hiệu lực chỉ vì giá trị ở secret manager đã thay đổi. Xác minh process cũ đã ngừng dùng credential trước đó.

### 3.3. Process boundary

Quyền đọc environment của process khác phụ thuộc OS, user identity, namespace, container runtime và policy. Không coi environment là riêng tư tuyệt đối với mọi process cùng host.

### 3.4. Child process và plugin

Plugin, extension, shell script và test framework có thể kế thừa biến từ ứng dụng hoặc CI runner. Hạn chế plugin được nạp và truyền environment tối thiểu cho từng bước.

## 4. Phân loại biến môi trường

Không phải mọi biến đều là secret. Phân loại giúp chọn biện pháp bảo vệ phù hợp.

| Nhóm | Ví dụ | Rủi ro |
|---|---|---|
| Runtime behavior | APP_ENV, NODE_ENV | Bật debug hoặc thay đổi policy |
| Listener | HOST, PORT | Bind sai interface hoặc port |
| Logging | LOG_LEVEL | Lộ dữ liệu khi bật debug |
| Database | DATABASE_URL | Password, host và database metadata |
| Cloud identity | AWS_ROLE_ARN, workload metadata | Quyền cloud nếu identity bị lạm dụng |
| API credential | API_TOKEN, CLIENT_SECRET | Truy cập hệ thống bên ngoài |
| Proxy | HTTPS_PROXY, NO_PROXY | Định tuyến traffic hoặc bypass proxy |
| Loader/runtime | PATH, LD_PRELOAD, NODE_OPTIONS | Thay đổi executable hoặc runtime behavior |
| TLS | SSL_CERT_FILE, REQUESTS_CA_BUNDLE | Thay trust store hoặc certificate path |
| Feature flag | FEATURE_X_ENABLED | Bật chức năng chưa được phê duyệt |
| Tenant/context | TENANT_ID, REGION | Thay đổi scope dữ liệu hoặc endpoint |

### 4.1. Public configuration

Giá trị như port hoặc locale có thể không cần giữ bí mật, nhưng vẫn cần integrity. Attacker sửa PORT, HOST hoặc endpoint có thể làm ứng dụng không sẵn sàng hoặc lộ listener.

### 4.2. Confidential configuration

Hostname nội bộ, region, account ID, database name và topology có thể hỗ trợ reconnaissance. Giới hạn việc ghi log và hiển thị chúng ra endpoint công khai.

### 4.3. Secret

Password, token, private key và client secret cần được lưu trong secret manager hoặc cơ chế cấp credential được kiểm soát. Chỉ cấp cho process và thời gian cần thiết.

### 4.4. Temporary credential

Credential ngắn hạn giảm thời gian lạm dụng nhưng vẫn cần scope, audience, expiry và rotation. Không ghi token tạm vào log chỉ vì nó sắp hết hạn.

## 5. Nguồn cấp và configuration precedence

Một biến có thể được đặt từ nhiều nguồn:
- Default trong code hoặc framework.
- File cấu hình.
- File .env hoặc environment file.
- Environment do OS/service manager cung cấp.
- Container image hoặc runtime option.
- Kubernetes ConfigMap/Secret.
- Cloud task definition hoặc workload configuration.
- CI/CD variable.
- Command-line argument.
- Secret manager hoặc dynamic configuration service.

Không có thứ tự precedence chung cho mọi framework. Một số ứng dụng ưu tiên command line, một số ưu tiên environment hoặc file cấu hình; dotenv loader có thể ghi đè hoặc chỉ bổ sung giá trị tùy option.

### 5.1. Xác định precedence rõ ràng

Tài liệu hóa thứ tự nguồn cho từng ứng dụng. Tránh hai nguồn cùng quản lý một biến nếu không có quy tắc rõ ràng.

### 5.2. Duplicate variable

Nếu cùng tên xuất hiện ở nhiều nguồn, giá trị hiệu lực có thể khác với giá trị operator mong đợi. Kiểm tra cấu hình effective trong runtime mà không in secret.

### 5.3. Default value

Không dùng default yếu cho production như debug enabled, wildcard host, anonymous access hoặc credential mặc định. Nếu thiếu biến bắt buộc, ứng dụng nên fail closed với thông báo không chứa secret.

### 5.4. Environment-specific configuration

Tách cấu hình dev, test, staging và production. Không dùng chung secret, cloud account, database credential hoặc signing key giữa các môi trường.

### 5.5. Configuration drift

So sánh giá trị cấu hình theo metadata và policy. Không đưa giá trị secret vào báo cáo diff; so sánh reference, version, hash được bảo vệ hoặc trạng thái rotation khi phù hợp.

## 6. Biến môi trường như kênh truyền secret

Environment variable được dùng phổ biến để inject secret vì thuận tiện và được nhiều runtime hỗ trợ. Tuy nhiên, nó có các giới hạn.

### 6.1. Các đường có thể lộ secret

- Environment của process và child process.
- Diagnostic endpoint hoặc debug console.
- Crash dump, core dump và memory dump.
- Process inspection với quyền đủ cao.
- Container inspect hoặc orchestrator API.
- CI log, debug trace và test report.
- Error message và exception.
- Application log hoặc telemetry.
- Shell command, process argument và temporary script.
- Backup hoặc snapshot của host/container metadata.

### 6.2. Không in toàn bộ environment

Tránh lệnh hoặc code dump toàn bộ environment vào terminal, CI log hay support ticket. Log chỉ tên biến hoặc trạng thái đã được redact khi cần chẩn đoán.

### 6.3. Environment variable không phải encryption

Giá trị thường được cung cấp ở dạng plaintext cho process. Việc control plane mã hóa dữ liệu lưu trữ không có nghĩa process environment được mã hóa khi ứng dụng đọc.

### 6.4. Secret reference

Nếu nền tảng hỗ trợ, cấp secret trực tiếp từ secret manager hoặc file descriptor/volume được bảo vệ. Điều này vẫn cần permission, lifecycle và cleanup; không có cơ chế nào tự loại bỏ rủi ro khi process bị compromise.

### 6.5. File-based secret

Secret file có thể giảm khả năng lộ qua environment dump, nhưng cần permission chặt, filesystem phù hợp, không bake vào image và xóa hoặc unmount theo lifecycle.

## 7. Biến môi trường ảnh hưởng tới executable và runtime

Một số biến có thể thay đổi cách process tìm executable, nạp thư viện hoặc khởi tạo runtime. Nếu attacker kiểm soát chúng, họ có thể thay đổi code được thực thi.

Ví dụ cần kiểm soát:
- PATH và PATHEXT trên Windows.
- LD_PRELOAD và LD_LIBRARY_PATH trên Linux.
- DYLD_* trên macOS, với các giới hạn bảo vệ của hệ điều hành.
- PYTHONPATH và PYTHONHOME.
- NODE_OPTIONS.
- JAVA_TOOL_OPTIONS và CLASSPATH.
- RUBYOPT và PERL5OPT.
- GIT_CONFIG_* và các biến cấu hình công cụ.
- COMSPEC và PSModulePath trên Windows.

### 7.1. PATH hijacking

Nếu thư mục do người không tin cậy ghi đứng trước thư mục executable tin cậy trong PATH, process có thể chạy binary giả cùng tên. Dùng absolute path cho executable quan trọng hoặc PATH tối thiểu đã kiểm soát.

### 7.2. Dynamic loader

Biến loader có thể ảnh hưởng thư viện được nạp vào process. Không nhận LD_PRELOAD hoặc LD_LIBRARY_PATH từ request, file upload, webhook hay dữ liệu user. Chạy process nhạy cảm với environment sạch.

### 7.3. Runtime options

NODE_OPTIONS hoặc JAVA_TOOL_OPTIONS có thể thêm option, agent hoặc preload tùy runtime. Không cho phép người dùng cuối điều khiển các biến này trong service process.

### 7.4. Build và test tool

Compiler, test runner và package manager cũng đọc biến môi trường. Một biến có thể thay registry, proxy, plugin path hoặc script behavior của build.

### 7.5. Secure environment construction

Khi tạo process con, đặt PATH và runtime options từ cấu hình tin cậy, không kế thừa tùy ý. Ghi nhận executable path và tool version trong build provenance.

## 8. Injection khi dùng giá trị biến môi trường

Environment variable có thể chứa dữ liệu do người dùng, CI input hoặc control plane cung cấp. Rủi ro xuất hiện khi giá trị được đưa vào một interpreter hoặc parser khác.

### 8.1. Shell injection

Không ghép giá trị biến vào shell command bằng string interpolation. Ưu tiên API thực thi process với danh sách argument riêng, không qua shell. Nếu buộc dùng shell, validate allowlist và quoting đúng shell cụ thể.

### 8.2. SQL injection

Không nối DATABASE_FILTER hoặc biến tương tự vào SQL. Dùng parameterized query; identifier động phải được allowlist và quote theo database engine.

### 8.3. Path traversal

Không dùng biến như EXPORT_DIR, LOG_PATH hoặc UPLOAD_DIR để ghi file nếu giá trị chưa được chuẩn hóa và giới hạn trong root được phép. Xử lý symlink và junction.

### 8.4. URL và SSRF

Biến endpoint, webhook URL hoặc proxy có thể bị thay đổi để gửi request tới host ngoài ý muốn. Allowlist scheme/host/port và kiểm tra redirect, DNS resolution cùng private/link-local destination.

### 8.5. Template và expression

Không diễn giải biến không tin cậy thành template source hoặc expression. Truyền dưới dạng data và escape theo output context.

### 8.6. Command option injection

Ngay cả khi không qua shell, giá trị bắt đầu bằng dấu gạch có thể bị chương trình đích hiểu là option. Dùng API hỗ trợ end-of-options marker khi phù hợp và validate tham số.

## 9. Biến môi trường trong ứng dụng web và API

Ứng dụng web thường dùng environment để cấu hình listener, database, session, CORS, OAuth, proxy, logging và feature flag.

Cần kiểm soát:
- APP_ENV hoặc profile runtime.
- HOST, PORT và bind address.
- DATABASE_URL và cache endpoint.
- SESSION_SECRET, JWT_SECRET và cookie policy.
- CORS_ORIGINS và trusted proxy.
- OAUTH_CLIENT_ID/SECRET và callback URL.
- LOG_LEVEL và debug mode.
- FEATURE_FLAG và admin mode.
- TLS certificate path và trust store.
- External API endpoint.

### 9.1. Debug mode

Không bật debug hoặc verbose error trên production do biến cấu hình bị đặt sai. Debug response có thể tiết lộ stack trace, path, environment hoặc query.

### 9.2. Trusted proxy

Biến cấu hình trusted proxy hoặc forwarded header có thể ảnh hưởng source IP, scheme và host được ứng dụng tin cậy. Không trust mọi proxy nếu network path không được giới hạn.

### 9.3. CORS và origin

Không lấy CORS allowlist từ biến có thể bị user điều khiển. Parse origin thành danh sách hợp lệ; tránh wildcard cùng credential.

### 9.4. Feature flag

Feature flag có thể bật chức năng admin, beta hoặc bypass. Gắn owner, scope, expiry và audit; không coi flag là authorization.

## 10. Linux và Unix process environment

Trên Linux/Unix, environment được truyền khi process được tạo. Một số hệ thống cho phép process có quyền phù hợp đọc thông tin process khác; quyền cụ thể phụ thuộc user, ptrace policy, procfs mount option, namespace và hardening.

### 10.1. Quyền process

Chạy service dưới user riêng, hạn chế shell và quyền đọc file. Không chạy ứng dụng với root nếu không cần.

### 10.2. Procfs

Một số thông tin process có thể được hiển thị qua procfs. Cấu hình hidepid hoặc cơ chế tương đương có thể giảm khả năng user khác quan sát process metadata, nhưng không thay thế isolation và privilege separation.

### 10.3. Core dump

Core dump có thể chứa environment và dữ liệu trong memory. Kiểm soát ai có thể tạo, đọc, upload và lưu dump; mã hóa storage và đặt retention.

### 10.4. systemd

Environment có thể đến từ Environment=, EnvironmentFile=, drop-in hoặc manager configuration. Bảo vệ unit file và environment file bằng permission phù hợp; tránh đặt secret trực tiếp trong unit file hoặc file dễ đọc.

### 10.5. Shell startup

Không dùng shell profile để cấp secret cho service. Service manager và application runtime nên có cấu hình riêng, dễ kiểm tra và audit.

## 11. Windows process environment

Windows process nhận environment block khi được tạo. Quyền đọc hoặc sửa phụ thuộc process access, token, user context, service configuration và quyền quản trị.

### 11.1. User và machine scope

Biến có thể được đặt ở user scope hoặc machine scope. Machine-level variable có thể ảnh hưởng nhiều service và process. Hạn chế quyền sửa và kiểm tra inheritance.

### 11.2. Windows Service

Service có thể nhận environment từ service host, service wrapper hoặc launcher. Bảo vệ service configuration, registry key và file cấu hình được dùng để cấp environment.

### 11.3. PATH và executable resolution

Kiểm soát thư mục trong PATH, quyền ghi và thứ tự resolution. Không để thư mục user-writable đứng trước executable tin cậy của service.

### 11.4. PowerShell và script

Tránh in toàn bộ Env: vào transcript hoặc CI output. Không ghép biến thành Invoke-Expression hoặc command string; truyền argument an toàn và validate input.

### 11.5. Dump và diagnostics

WER, crash dump, diagnostic bundle và support tool có thể chứa process memory. Bảo vệ file, quyền truy cập, retention và quy trình chia sẻ.

## 12. Container image và runtime environment

Container runtime thường kết hợp biến từ image, container create options, orchestrator và secret injection.

### 12.1. Không bake secret vào image

ENV trong Dockerfile có thể trở thành image configuration metadata. ARG có thể xuất hiện trong build metadata hoặc layer tùy cách build. Không dùng ENV/ARG để lưu secret lâu dài.

### 12.2. Runtime injection

Cấp cấu hình và secret lúc chạy qua orchestrator hoặc secret manager. Dùng identity riêng cho container và chỉ cấp các biến cần thiết.

### 12.3. Image layer và cache

Xóa secret trong layer sau không nhất thiết loại bỏ secret khỏi layer trước. Nếu secret từng được đưa vào image hoặc build cache, cần coi là có khả năng bị lộ và rotate.

### 12.4. Container inspect

Người có quyền truy cập Docker/container runtime API có thể xem metadata cấu hình và environment. Bảo vệ socket/runtime API như quyền quản trị host.

### 12.5. Multi-container pod

Container trong cùng Pod thường chia sẻ một số namespace và network. Không giả định mỗi container có thể giữ secret riêng tuyệt đối nếu cùng quyền truy cập Pod hoặc cùng volume.

## 13. Kubernetes ConfigMap và Secret

Kubernetes cung cấp environment từ field env, envFrom, ConfigMap và Secret. Cách cấp biến cần được quản lý cùng RBAC và Pod security.

### 13.1. ConfigMap

Dùng ConfigMap cho cấu hình không bí mật. Không đặt password, token hoặc private key trong ConfigMap chỉ vì namespace là private.

### 13.2. Secret

Kubernetes Secret được biểu diễn dưới dạng object API; base64 encoding không phải encryption. Bảo vệ bằng:
- RBAC giới hạn get/list/watch.
- Encryption at rest cho etcd theo cấu hình cluster.
- Network và API server access control.
- Secret scope theo namespace và workload.
- External secret provider khi phù hợp.
- Rotation và audit.

### 13.3. envFrom

envFrom có thể đưa nhiều key vào process cùng lúc. Điều này tiện nhưng dễ cấp thừa biến và làm lộ secret không cần thiết. Ưu tiên khai báo key cụ thể khi có thể.

### 13.4. Pod specification

Người có quyền đọc Pod spec có thể thấy tên Secret/ConfigMap và key reference; quyền đọc Secret object có thể tiết lộ giá trị. Review cả quyền đọc workload metadata lẫn secret data.

### 13.5. Secret update

Biến môi trường trong container không tự cập nhật khi Secret thay đổi. Cần rollout/restart hoặc cơ chế reload được hỗ trợ. Xác minh old Pod đã bị thay thế và credential cũ đã bị thu hồi.

## 14. Cloud workload và managed runtime

Cloud service có thể inject environment qua task definition, function configuration, app settings hoặc deployment descriptor.

Cần xem xét:
- Cloud account/project/subscription.
- IAM role hoặc workload identity.
- Secret manager reference.
- Task/function configuration.
- Deployment revision và rollback.
- Control plane API permission.
- Runtime diagnostics và crash log.
- Cross-account access và region.

### 14.1. Environment configuration API

Người có quyền sửa function/task/app configuration có thể thay environment và có thể tác động runtime. Hạn chế quyền update configuration, tách quyền deploy khỏi quyền đọc secret.

### 14.2. Workload identity

Ưu tiên short-lived credential từ workload identity hoặc IAM role thay cho access key tĩnh trong environment. Giới hạn audience, role scope và resource.

### 14.3. Metadata service

Không lưu cloud key tĩnh nếu có cơ chế identity cấp tạm thời. Bảo vệ metadata endpoint trước SSRF và giới hạn quyền của role gắn với workload.

### 14.4. Secret reference

Nếu cloud runtime hỗ trợ tham chiếu secret, xác minh runtime có fetch giá trị lúc khởi chạy hay refresh định kỳ, principal nào đọc secret và giá trị có bị đưa vào diagnostics hay không.

## 15. CI/CD variable và build runner

CI/CD thường dùng biến môi trường để truyền token, package credential, signing key và deployment parameter. Runner thực thi code từ repository nên có thể bị điều khiển bởi thay đổi source hoặc pull request.

### 15.1. Variable scope

Tách variable theo:
- Organization/group.
- Repository/project.
- Pipeline/workflow.
- Job/step.
- Environment như staging hoặc production.
- Protected branch/tag và deployment environment.

Chỉ cấp biến cho job cần sử dụng.

### 15.2. Fork và untrusted pull request

Code từ fork hoặc contributor không tin cậy không được nhận production secret hoặc token có quyền write rộng. Tách job kiểm tra source không cần secret khỏi job publish/deploy.

### 15.3. Masking

Masking giúp giảm rò rỉ vô tình nhưng không phải sandbox. Script có thể encode, chia nhỏ hoặc biến đổi secret trước khi in; vì vậy không cấp secret cho code không tin cậy.

### 15.4. Debug logging

Bật debug có thể làm lộ variable expansion, command, request header hoặc environment. Không bật debug lâu dài; giới hạn người truy cập log và kiểm tra artifact sau job.

### 15.5. Runner isolation

Dùng runner ephemeral hoặc workspace sạch. Tách runner test khỏi release runner, không chia sẻ process, cache hoặc credential giữa trust domain khác nhau.

### 15.6. Deployment environment

Production variable cần protected environment, approval và branch restriction. Tách quyền sửa variable khỏi quyền xem giá trị secret khi nền tảng hỗ trợ.

## 16. File .env và environment file

File .env thường dùng trong local development hoặc công cụ dotenv. Cú pháp và precedence phụ thuộc thư viện; không phải file .env nào cũng có semantics giống shell.

### 16.1. Permission

Đặt permission tối thiểu cho file chứa secret. Không đặt file vào web root, shared directory hoặc source control.

### 16.2. Ignore và history

.gitignore giúp tránh add file mới nhưng không xóa file đã track hoặc secret trong Git history. Nếu secret đã commit, revoke/rotate trước khi dọn history.

### 16.3. Sample file

Dùng .env.example với placeholder rõ ràng. Không copy secret production rồi đổi vài ký tự để làm sample.

### 16.4. Parser differences

Một số dotenv parser xử lý quote, comment, multiline và expansion khác shell. Kiểm tra parser đang dùng; không source file tùy tiện như shell script.

### 16.5. Shared environment file

Không dùng một environment file chung cho nhiều service nếu chúng không cần cùng secret. Tách file theo workload và owner.

## 17. Proxy, TLS và trust configuration

Một số biến môi trường điều khiển proxy, CA bundle hoặc TLS behavior.

Ví dụ:
- HTTP_PROXY, HTTPS_PROXY và ALL_PROXY.
- NO_PROXY.
- SSL_CERT_FILE và SSL_CERT_DIR.
- REQUESTS_CA_BUNDLE và CURL_CA_BUNDLE.
- NODE_EXTRA_CA_CERTS.
- Một số biến runtime hoặc SDK riêng cho cloud.

### 17.1. Proxy redirection

Nếu attacker thay proxy variable, traffic có thể đi qua proxy không tin cậy. Xác minh proxy endpoint, authentication và TLS trust.

### 17.2. NO_PROXY bypass

NO_PROXY cấu hình sai có thể khiến request tới endpoint nhạy cảm bypass proxy kiểm soát. Kiểm tra domain suffix, IP range và cách thư viện parse biến.

### 17.3. CA bundle

CA bundle tùy chỉnh có thể thêm trust anchor không được phê duyệt hoặc làm ứng dụng tin certificate giả. Bảo vệ file, owner và update process.

### 17.4. TLS verification

Không tắt certificate verification qua biến môi trường để “sửa lỗi” kết nối. Xác minh chain, hostname, time và trust store thay vì bỏ kiểm tra.

## 18. Logging, diagnostics và telemetry

Environment có thể bị lộ khi ứng dụng hoặc công cụ vận hành thu thập cấu hình để debug.

Các kênh cần kiểm tra:
- Startup log và configuration dump.
- Debug endpoint hoặc admin console.
- Crash/core dump.
- Heap/memory dump.
- CI job log và test report.
- APM agent và telemetry.
- Support bundle.
- Container/orchestrator inspect API.
- Process monitoring và endpoint detection.

### 18.1. Redaction

Redact theo tên biến và classification, nhưng không chỉ dựa vào suffix như PASSWORD hoặc TOKEN. Secret có thể mang tên tùy chỉnh hoặc nằm trong URL, JSON và nested config.

### 18.2. Log allowlist

Ưu tiên log các giá trị không nhạy cảm được allowlist. Khi cần xác minh cấu hình secret, log trạng thái presence, version hoặc reference ID thay vì giá trị.

### 18.3. Diagnostic bundle

Trước khi chia sẻ bundle, quét environment, command line, config file, dump và log. Xóa hoặc redact secret; ghi lại người nhận và retention.

### 18.4. Telemetry

Không đưa secret hoặc dữ liệu cá nhân vào span attribute, metric label hoặc event property. Giới hạn access và retention của telemetry.

## 19. Quyền đọc, quyền sửa và process isolation

Bảo vệ environment cần kiểm soát cả người đọc và người có thể thay đổi giá trị.

### 19.1. Read access

Ai có thể đọc có thể lấy credential hoặc metadata. Hạn chế host admin, container runtime API, Kubernetes Secret access, CI log và diagnostics.

### 19.2. Write access

Ai có thể đặt biến có thể thay endpoint, bật debug, đổi PATH hoặc thay identity configuration. Bảo vệ deployment manifest, service definition, pipeline variable và control plane API.

### 19.3. Separation of duties

Tách người quản lý secret khỏi người chạy job khi cần. Tách quyền deploy khỏi quyền đọc secret và quyền sửa branch/workflow.

### 19.4. Process user

Chạy ứng dụng dưới user riêng, không đặc quyền. Hạn chế shell, ptrace/debug permission và quyền truy cập file của process khác theo khả năng nền tảng.

### 19.5. Child process allowlist

Xây dựng environment riêng cho process con. Không truyền toàn bộ biến của parent nếu child chỉ cần PATH, locale và một số config cụ thể.

## 20. Validation và fail-safe behavior

Giá trị biến môi trường có thể sai định dạng, thiếu, vượt giới hạn hoặc bị cố ý thao túng.

Cần xác thực:
- Kiểu dữ liệu và format.
- Port nằm trong range hợp lệ.
- URL có scheme/host/port allowlist.
- File path nằm trong root cho phép.
- Boolean có representation được định nghĩa.
- Numeric value có min/max.
- Enum chỉ nhận giá trị hợp lệ.
- Secret reference trỏ tới resource được phép.
- Feature flag không bypass authorization.

### 20.1. Fail closed

Nếu biến bắt buộc cho authentication, TLS hoặc authorization bị thiếu/sai, ứng dụng nên dừng khởi động hoặc từ chối chức năng nhạy cảm. Không tự chuyển sang anonymous mode hoặc insecure fallback.

### 20.2. Safe default

Default cần an toàn và phù hợp production. Ví dụ không bật debug, không bind public, không trust proxy tùy ý và không tắt TLS verification.

### 20.3. Error handling

Thông báo lỗi có thể nêu tên biến và lý do validation nhưng không in giá trị. Tránh đưa secret vào exception, stack trace hoặc support log.

### 20.4. Unicode và normalization

Định nghĩa quy tắc tên biến và giá trị. Tránh tên gần giống, ký tự Unicode confusable hoặc normalization khác nhau giữa platform.

## 21. Environment variable và configuration drift

Biến môi trường có thể thay đổi theo deployment, host, runner hoặc operator. Drift có thể tạo hành vi khác nhau dù cùng một image hoặc source commit.

### 21.1. So sánh cấu hình

So sánh tên biến, source, version, policy và secret reference. Không xuất secret value để diff.

### 21.2. Baseline

Duy trì schema hoặc manifest mô tả biến được phép, required/optional, type, owner và classification.

### 21.3. Unknown variable

Ứng dụng có thể bỏ qua biến không biết hoặc thư viện khác đọc biến đó. Rà soát biến lạ và tên gần giống; không giả định biến không được ứng dụng chính đọc là vô hại.

### 21.4. Drift alert

Cảnh báo khi biến nhạy cảm được thêm, xóa hoặc thay đổi; khi debug bật; khi endpoint chuyển public; hoặc khi identity/role thay đổi.

### 21.5. Rollback

Rollback cần khôi phục cả cấu hình và secret reference tương thích. Không khôi phục credential đã bị revoke chỉ để làm ứng dụng hoạt động lại.

## 22. Rotation và lifecycle của secret

Secret trong environment có vòng đời từ tạo, cấp, sử dụng, rotate tới revoke.

### 22.1. Short-lived credential

Ưu tiên credential ngắn hạn hoặc workload identity. Scope theo resource và audience; tránh static key có quyền rộng.

### 22.2. Rotation

Khi rotate:
1. Tạo credential mới.
2. Cấp cho workload theo cơ chế an toàn.
3. Rollout process để nhận giá trị mới.
4. Xác minh kết nối và hành vi.
5. Thu hồi credential cũ.
6. Kiểm tra log/dump/cache theo policy.

### 22.3. Overlap window

Một số hệ thống cần khoảng thời gian hai credential cùng hợp lệ để rollout. Giới hạn thời gian overlap và theo dõi việc sử dụng credential cũ.

### 22.4. Revocation

Khi nghi bị lộ, revoke ngay theo incident procedure; không chờ lịch rotation. Xác định downstream service có thể đã nhận credential.

### 22.5. Cleanup

Xóa secret khỏi environment file, CI variable, deployment revision, runner cache và backup theo retention policy. Xác minh process cũ đã dừng.

## 23. Kiểm thử và security validation

Kiểm thử environment variable cần xác nhận nguồn cấp, scope, behavior và các đường lộ dữ liệu.

### 23.1. Kiểm tra inventory

Đối chiếu biến được khai báo với biến thực sự được sử dụng. Xác định biến bắt buộc, biến không còn owner và biến có nhiều nguồn cấp.

### 23.2. Kiểm tra quyền

Dùng principal test để xác minh ai có thể đọc hoặc sửa environment, service definition, Secret object và CI variable.

### 23.3. Kiểm tra redaction

Dùng giá trị canary không nhạy cảm để xác nhận log, error và report đã mask. Không dùng production secret để thử redaction.

### 23.4. Kiểm tra inheritance

Dùng fixture process con để xác minh chỉ biến allowlist được truyền. Không dump environment thật vào test output.

### 23.5. Kiểm tra validation

Thử giá trị thiếu, sai kiểu, URL không allowlist, path boundary và giá trị dài trong môi trường test. Xác nhận ứng dụng fail closed.

### 23.6. Kiểm tra rotation

Dùng credential test để xác minh rollout, overlap và revoke. Kiểm tra process cũ không tiếp tục sử dụng credential đã hết hạn.

### 23.7. Kiểm tra drift

So sánh cấu hình effective với baseline, bao gồm CI, container, Kubernetes và cloud control plane.

## 24. Monitoring và audit

Cần theo dõi ai tạo, đọc, sửa và sử dụng environment variable nhạy cảm.

### 24.1. Sự kiện cần thu thập

- Environment variable create/update/delete.
- Secret manager access và version change.
- CI variable scope và permission change.
- Container image/configuration change.
- Kubernetes ConfigMap/Secret/Pod spec change.
- Service manager unit/environment file change.
- Cloud task/function configuration update.
- Process restart và deployment revision.
- Debug mode hoặc logging level change.
- Unexpected outbound proxy/endpoint change.
- Access tới diagnostic bundle hoặc crash dump.

### 24.2. Tín hiệu bất thường

- Secret được đọc bởi principal hoặc job lạ.
- Biến PATH hoặc loader thay đổi ngoài lịch.
- Debug mode bật trên production.
- DATABASE_URL hoặc API endpoint trỏ tới host lạ.
- Production secret xuất hiện trong test runner.
- Environment dump được tạo hoặc upload.
- CI job in giá trị bị mask.
- Pod nhận envFrom từ Secret không thuộc workload.
- Credential cũ tiếp tục được sử dụng sau rotation.
- Biến cấu hình thay đổi nhưng không có deployment/change record.

### 24.3. Audit không lưu secret value

Ghi actor, resource, variable name, source, version và timestamp. Tránh ghi giá trị đầy đủ. Với secret manager, dùng version/reference ID và event metadata.

### 24.4. Centralized logging

Đẩy audit tới hệ thống tập trung với quyền và retention độc lập. Người có quyền sửa deployment không nên tự xóa được audit evidence.

## 25. Ứng phó sự cố environment variable bị lộ hoặc bị sửa

Khi nghi ngờ secret hoặc cấu hình runtime bị lộ/thao túng:

### Bước 1: Xác định phạm vi

Ghi application, host, container, Pod, CI job, variable name, source, process, principal và thời điểm. Không sao chép giá trị secret vào ticket.

### Bước 2: Bảo toàn bằng chứng

Thu thập audit log, deployment revision, secret version, CI log đã redact, process metadata và network event. Bảo vệ dump hoặc bundle nếu cần điều tra.

### Bước 3: Containment

Theo incident commander:
- Thu hồi hoặc rotate credential nghi bị lộ.
- Dừng job hoặc process bị compromise.
- Chặn network route hoặc endpoint bất thường.
- Thu hồi principal có quyền sửa environment.
- Cô lập runner/container/host nếu cần.
- Tạm dừng deployment dùng cấu hình nghi bị thao túng.

### Bước 4: Đánh giá exposure

Xác định secret có thể xuất hiện trong child process, log, dump, image, CI artifact hoặc diagnostics không. Xác định credential có quyền tới hệ thống nào và có bị sử dụng không.

### Bước 5: Khôi phục cấu hình

Khôi phục từ baseline hoặc version đã xác minh. Sửa precedence, scope, permission và validation. Rebuild image nếu secret từng được bake vào layer.

### Bước 6: Rollout và xác minh

Restart/rollout workload để nhận cấu hình mới. Xác minh credential cũ bị revoke, endpoint đúng, debug tắt và ứng dụng hoạt động theo policy.

### Bước 7: Rút kinh nghiệm

Cập nhật inventory, secret lifecycle, CI scope, process isolation, redaction và drift alert. Thêm test ngăn tái diễn.

## 26. Quy trình kiểm thử environment variable có kiểm soát

### Bước 1: Xác nhận phạm vi

Ghi host, application, process, container/Pod, CI job, environment, principal và biến được phép kiểm tra. Loại trừ production secret hoặc dữ liệu không có quyền truy cập.

### Bước 2: Thu thập metadata read-only

Lấy tên biến, source, owner, scope, type, classification và consumer. Không đọc hoặc xuất secret value khi không cần.

### Bước 3: Kiểm tra quyền đọc/sửa

Xác minh permission trên service definition, environment file, secret manager, CI variable, Pod spec và control plane.

### Bước 4: Kiểm tra precedence

Dùng biến fixture không nhạy cảm để xác nhận nguồn có ưu tiên cao hơn và giá trị hiệu lực. Ghi nhận behavior theo framework/version.

### Bước 5: Kiểm tra process inheritance

Chạy process test không có secret thật và xác nhận child process chỉ nhận biến allowlist.

### Bước 6: Kiểm tra injection và validation

Dùng fixture chứa ký tự đặc biệt, URL test, path boundary và giá trị sai kiểu. Xác nhận không thực thi command, không ghi file ngoài root và không gọi endpoint ngoài scope.

### Bước 7: Kiểm tra redaction

Xác nhận log, error, CI report và telemetry không chứa canary value đầy đủ.

### Bước 8: Kiểm tra rotation

Dùng secret test để xác nhận process nhận version mới và credential cũ bị revoke theo kế hoạch.

### Bước 9: Kiểm tra container/orchestrator

Xác minh image không chứa secret, Pod chỉ nhận key cần thiết, RBAC hạn chế và cleanup hoạt động.

### Bước 10: Ghi bằng chứng

Ghi variable name, source, principal, policy, kết quả và thời điểm. Không ghi secret value hoặc full environment.

## 27. Ví dụ cấu hình an toàn theo nguyên tắc

Ví dụ YAML khái niệm mô tả schema cho một ứng dụng. Đây không phải syntax chung cho mọi framework:

~~~yaml
environment:
  APP_ENV:
    required: true
    type: enum
    allowed:
      - development
      - test
      - staging
      - production
    classification: internal
    owner: application-platform
  LOG_LEVEL:
    required: false
    type: enum
    allowed:
      - INFO
      - WARN
      - ERROR
    production_default: INFO
    classification: internal
  DATABASE_URL:
    required: true
    type: secret_reference
    source: secret-manager
    scope: application-database-only
    rotation: managed
    classification: secret
  HTTPS_PROXY:
    required: false
    type: url
    allowed_hosts:
      - approved-egress-proxy.internal
    classification: confidential
  DEBUG:
    required: false
    type: boolean
    production_allowed: false
    classification: internal
  PATH:
    source: trusted-runtime
    writable_by_application_user: false
    classification: internal
process:
  child_environment: allowlist
  dump_environment: prohibited
  log_secret_values: prohibited
~~~

Schema cần được chuyển thành validation thực tế của framework hoặc deployment platform. Không chỉ ghi policy trong tài liệu mà cần kiểm tra effective configuration ở runtime.

## 28. Ví dụ lệnh kiểm tra read-only

Các lệnh dưới đây minh họa việc xem tên biến hoặc metadata, không in secret value.

PowerShell: liệt kê tên biến của process hiện tại:

~~~powershell
Get-ChildItem Env: | Select-Object -ExpandProperty Name
~~~

PowerShell: kiểm tra một biến có tồn tại mà không in giá trị:

~~~powershell
if (Test-Path Env:APP_ENV) { "APP_ENV is present" } else { "APP_ENV is missing" }
~~~

Bash: liệt kê tên biến trong shell hiện tại:

~~~bash
compgen -e
~~~

Kubernetes: liệt kê tên biến được khai báo trực tiếp trong container của Pod:

~~~bash
kubectl get pod POD_NAME -n NAMESPACE -o jsonpath='{range .spec.containers[*].env[*]}{.name}{"\n"}{end}'
~~~

Kubernetes: xem quyền của principal hiện tại đối với Secret API mà không đọc secret:

~~~bash
kubectl auth can-i get secrets -n NAMESPACE
~~~

Linux: xem listener process mà không dump environment:

~~~bash
ss -lntp
~~~

Các lệnh có thể tiết lộ tên biến, namespace hoặc process metadata. Dùng đúng context và principal được phê duyệt. Tránh các lệnh dump toàn bộ environment, process command line hoặc Secret object vào terminal/log.

## 29. Ví dụ thực tế: API service trên Kubernetes

Một API service chạy trong Kubernetes, cần DATABASE_URL, API endpoint, log level và cloud identity. CI deploy Pod từ image đã ký.

Quy trình đánh giá:

1. **Inventory:** xác định tên biến, purpose, classification, source, owner và consumer.
2. **Secret source:** DATABASE_URL được cấp qua Secret manager integration; không lưu literal trong Dockerfile hoặc ConfigMap.
3. **Identity:** Pod dùng workload identity riêng, chỉ truy cập database và secret cần thiết.
4. **Pod spec:** env khai báo key cụ thể, không envFrom toàn bộ Secret nếu không cần.
5. **RBAC:** developer không có quyền get/list/watch Secret production; deployment identity chỉ có quyền cần thiết.
6. **Network:** Pod chỉ kết nối database endpoint được phép; egress được giới hạn.
7. **Process:** ứng dụng chạy non-root và không truyền secret sang child process không cần.
8. **Logging:** startup log chỉ ghi variable presence và configuration version; không in giá trị.
9. **Debug:** production profile không cho bật debug qua biến ngoài policy.
10. **Rotation:** Secret version mới kích hoạt rollout; credential cũ bị revoke sau khi xác minh.
11. **CI:** fork pull request không nhận production secret; release job dùng protected environment.
12. **Audit:** thay đổi Pod spec, Secret reference và IAM policy được ghi nhận.
13. **Recovery:** nếu environment dump bị lộ, rotate credential, rebuild Pod và kiểm tra downstream access.

Kết quả mong muốn là process chỉ nhận cấu hình cần thiết, secret không bị ghi vào image/log và thay đổi environment có thể truy vết.

## 30. Mẫu inventory cho environment variable

Ví dụ metadata minh họa, không chứa giá trị secret:

~~~yaml
application_id: ORDER-API-01
environment: production
owner: order-platform
variables:
  - name: APP_ENV
    purpose: runtime_profile
    classification: internal
    source: deployment_config
    scope: application_process
    writable_by: release_pipeline
    allowed_values:
      - production
    audit: enabled
  - name: DATABASE_URL
    purpose: database_connection
    classification: secret
    source: secret_manager_reference
    scope: order-api-database
    consumer: application_process
    rotation: managed
    value_in_inventory: prohibited
  - name: LOG_LEVEL
    purpose: application_logging
    classification: internal
    source: deployment_config
    allowed_values:
      - INFO
      - WARN
      - ERROR
    production_default: INFO
  - name: HTTPS_PROXY
    purpose: outbound_proxy
    classification: confidential
    source: platform_config
    allowed_hosts:
      - approved-egress-proxy.internal
process_controls:
  child_environment: allowlist
  dump_environment: restricted
  debug_mode: disabled
  run_as_non_root: true
monitoring:
  variable_changes: audited
  secret_access: monitored
  debug_enablement: alerted
  configuration_drift: alerted
review:
  owner: order-platform
  date: "2027-05-01"
~~~

Inventory thực tế chỉ lưu tên, metadata và secret reference. Không lưu secret value, token hoặc private key.

## 31. Những sai lầm thường gặp

**Coi environment là secret store:** process và công cụ có quyền phù hợp có thể đọc giá trị.

**Dump toàn bộ environment để debug:** log hoặc support bundle có thể chứa credential.

**Đặt secret trong Dockerfile ENV/ARG:** image metadata, layer hoặc build cache có thể lưu lại giá trị.

**Dùng chung secret giữa môi trường:** test runner có thể mở đường truy cập production.

**Cho child process kế thừa mọi biến:** compiler hoặc plugin có thể nhận secret không cần thiết.

**Tin masking của CI:** script có thể biến đổi secret trước khi ghi log.

**Dùng PATH hoặc loader variable từ input không tin cậy:** có thể thay executable hoặc thư viện được nạp.

**Ghép biến vào shell command:** có thể dẫn tới command injection.

**Dùng URL từ environment không validate:** có thể chuyển traffic tới endpoint không mong muốn hoặc SSRF.

**Dựa vào .gitignore:** file đã track và Git history vẫn có thể chứa secret.

**Đặt secret trong ConfigMap:** ConfigMap không dành cho dữ liệu bí mật.

**Hiểu base64 là encryption:** Kubernetes Secret cần RBAC và encryption at rest phù hợp.

**Không kiểm tra configuration precedence:** giá trị hiệu lực có thể khác giá trị operator mong đợi.

**Rotate secret nhưng không restart process:** process cũ có thể tiếp tục dùng credential cũ.

**Không audit thay đổi biến:** attacker có thể bật debug hoặc đổi endpoint mà không bị phát hiện.

**Không cleanup environment tạm:** secret và token vẫn tồn tại sau khi job kết thúc.

## 32. Checklist rà soát environment variable

- [ ] Đã inventory tên biến, purpose, owner, source và consumer.
- [ ] Biến được phân loại public, internal, confidential hoặc secret.
- [ ] Secret value không nằm trong inventory, source hoặc ticket.
- [ ] Configuration precedence được tài liệu hóa và kiểm tra.
- [ ] Default production an toàn và fail closed khi thiếu biến bắt buộc.
- [ ] Secret được cấp qua secret manager hoặc cơ chế runtime phù hợp.
- [ ] Credential được tách theo environment và workload.
- [ ] Read/write access tới environment và secret được giới hạn.
- [ ] Child process chỉ nhận environment allowlist.
- [ ] PATH, loader và runtime option được kiểm soát.
- [ ] Giá trị được validate theo type, range, path và URL allowlist.
- [ ] Không ghép biến không tin cậy vào shell, SQL hoặc template.
- [ ] Debug mode và verbose logging bị hạn chế trong production.
- [ ] Log, dump, report và telemetry được redact.
- [ ] Container image và build cache không chứa secret.
- [ ] Kubernetes ConfigMap không chứa secret; Secret được bảo vệ bằng RBAC và encryption at rest.
- [ ] CI variable có scope, protected environment và masking phù hợp.
- [ ] Fork/untrusted job không nhận production credential.
- [ ] Cloud workload ưu tiên short-lived identity thay static key.
- [ ] Proxy, NO_PROXY và CA bundle có owner và allowlist.
- [ ] Rotation bao gồm rollout, revoke và xác minh process cũ.
- [ ] Configuration drift và unknown variable được theo dõi.
- [ ] Audit ghi actor, variable name, source, version và timestamp mà không ghi value.
- [ ] Có alert cho secret access bất thường, debug enablement và endpoint change.
- [ ] Crash dump, support bundle và diagnostic API có access/retention control.
- [ ] Ephemeral job/environment thu hồi secret sau khi kết thúc.
- [ ] Có quy trình incident response khi environment bị lộ hoặc sửa trái phép.
- [ ] Owner, exception expiry và lịch review được cập nhật.

## 33. Kết luận

Environment variable là một giao diện cấu hình phổ biến giữa hệ điều hành, runtime, ứng dụng, container, cloud và CI/CD. Attack surface gồm nguồn cấp, precedence, process inheritance, child process, quyền đọc/sửa, secret injection, runtime loader, proxy, log, dump, image metadata và control plane.

Thiết kế an toàn cần phân loại biến, kiểm soát nguồn và precedence, cấp secret theo least privilege, giới hạn inheritance, validate giá trị theo context và không ghi secret vào log hoặc artifact. Environment variable không thay thế secret manager và không tự được mã hóa trong process. Với container, Kubernetes, cloud và CI, cần kiểm soát cả quyền sửa cấu hình lẫn quyền đọc giá trị. Rotation chỉ hoàn tất khi workload nhận credential mới và credential cũ đã bị thu hồi. Inventory, audit và kiểm thử bằng canary fixture giúp phát hiện rò rỉ và drift mà không phải xuất secret thật.

## Thuật ngữ cần nhớ

- **Environment variable:** cặp tên/giá trị được cung cấp cho process khi khởi chạy.
- **Process environment:** tập biến mà một process có thể đọc.
- **Environment inheritance:** cơ chế process con nhận biến từ process cha.
- **Configuration precedence:** thứ tự ưu tiên khi nhiều nguồn cung cấp cùng cấu hình.
- **Secret manager:** dịch vụ quản lý, cấp phát và rotation secret.
- **Secret injection:** đưa secret vào workload tại runtime.
- **Redaction:** che hoặc loại bỏ giá trị nhạy cảm khỏi log/output.
- **PATH hijacking:** lợi dụng thứ tự tìm executable để chạy binary không mong muốn.
- **Dynamic loader:** thành phần nạp thư viện vào process.
- **SSRF:** Server-Side Request Forgery, khiến server gửi request tới đích không mong muốn.
- **Configuration drift:** khác biệt giữa cấu hình runtime và baseline.
- **Workload identity:** danh tính gắn với ứng dụng hoặc workload.
- **Short-lived credential:** credential có thời hạn ngắn.
- **ConfigMap:** tài nguyên Kubernetes lưu cấu hình không bí mật.
- **Kubernetes Secret:** tài nguyên Kubernetes quản lý dữ liệu nhạy cảm; cần thêm RBAC và encryption.
- **Ephemeral runner:** runner tạm thời được tạo và dọn sau job.
- **Fail closed:** từ chối hoạt động khi không thể xác minh điều kiện bảo mật.
- **Allowlist:** danh sách rõ ràng các giá trị hoặc nguồn được phép.
- **Crash dump:** bản ghi trạng thái process tại thời điểm lỗi.
- **Least privilege:** chỉ cấp quyền tối thiểu cần thiết.

