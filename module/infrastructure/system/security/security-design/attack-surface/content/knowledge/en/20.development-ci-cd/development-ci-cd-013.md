# Test environment

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt các loại môi trường development, test, QA, staging, UAT, performance, sandbox và ephemeral.
- Lập inventory tài sản, owner, dữ liệu, identity, network path, cloud account và dependency của từng môi trường.
- Xác định ranh giới tin cậy giữa môi trường non-production, production, CI runner, developer workstation và dịch vụ bên ngoài.
- Đánh giá rủi ro khi môi trường test dùng chung credential, network, cloud role hoặc dữ liệu production.
- Thiết kế dữ liệu tổng hợp, masking và quy trình quản lý bản sao dữ liệu an toàn.
- Bảo vệ secret, service account, test user, certificate, API key và token theo least privilege.
- Cô lập network, cloud account, storage, database, queue và endpoint của test environment.
- Kiểm soát mã test, dependency, fixture, test runner, ephemeral environment và workflow từ pull request không tin cậy.
- Giữ mức tương đồng cần thiết với production mà không sao chép quyền hoặc dữ liệu production một cách không kiểm soát.
- Giám sát, xử lý sự cố và kiểm thử test environment trong phạm vi được phê duyệt.

## 1. Test environment là gì?

**Test environment** là môi trường được tạo để phát triển, xác minh, kiểm thử, đánh giá hoặc diễn tập phần mềm trước khi đưa thay đổi vào production. Môi trường có thể chạy trên máy developer, máy chủ dùng chung, cloud account riêng, Kubernetes cluster, container hoặc nền tảng ephemeral được tạo tự động theo pull request.

Test environment thường bao gồm:
- Application và API.
- Database, cache, message broker và object storage.
- Identity provider, test user và service account.
- Network, DNS, ingress, load balancer và firewall.
- Secret, certificate, token và configuration.
- CI runner, test agent và build artifact.
- Mock server, service virtualization và external sandbox.
- Logging, metrics, tracing và test report.
- Test data, fixture, snapshot và backup.
- IaC, deployment manifest và automation.

Một môi trường test có thể chứa dữ liệu nhạy cảm, credential có quyền truy cập hệ thống thật hoặc kết nối tới production. Vì vậy, nhãn non-production không tự động có nghĩa là môi trường ít rủi ro.

## 2. Vì sao test environment thuộc attack surface?

Test environment thường có nhiều thay đổi, nhiều người truy cập và nhiều thành phần tạm thời. Nhóm phát triển có thể bật debug, mở port, dùng account dùng chung hoặc nới lỏng kiểm soát để tiện kiểm thử. Những ngoại lệ này có thể tạo đường tấn công tới dữ liệu, cloud resource hoặc production.

Một test environment bị xâm nhập có thể trở thành điểm pivot nếu:
- Dùng lại password, token hoặc SSH key của production.
- Có network route tới database, control plane hoặc management endpoint production.
- Dùng chung cloud account hoặc IAM role có quyền rộng.
- Chứa bản sao dữ liệu production chưa được masking.
- CI runner có credential deployment hoặc package publishing.
- Webhook hoặc integration có thể gọi production service.
- Test artifact hoặc image được promote thẳng sang production mà thiếu provenance.
- Debug endpoint, mock service hoặc test admin interface bị public.
- Developer workstation và runner dùng chung credential hoặc cache.

### 2.1. Tài sản cần kiểm kê

- Môi trường và deployment target.
- Cloud account, subscription, project và region.
- Cluster, namespace, VM, container và server.
- Application, API, database, cache, queue và storage.
- DNS, certificate, ingress và network rule.
- User, group, service account và workload identity.
- Secret, token, key và test credential.
- CI runner, build agent, test worker và automation.
- Dataset, fixture, snapshot và data export.
- Mock, sandbox và external integration.
- Artifact, image, package và release candidate.
- Monitoring, log, test report và backup.
- IaC, config repository và environment variable.

### 2.2. Inventory tối thiểu

| Trường | Nội dung |
|---|---|
| Environment ID | Mã định danh môi trường |
| Type | Dev, test, QA, staging, UAT, performance hoặc ephemeral |
| Owner | Nhóm kỹ thuật và người chịu trách nhiệm |
| Purpose | Mục tiêu kiểm thử hoặc phát triển |
| Lifecycle | Thời điểm tạo, expiry và quy trình xóa |
| Hosting | Cloud account, project, cluster hoặc data center |
| Network zone | Private, isolated, shared hoặc public |
| Application/version | Service và artifact đang chạy |
| Data classification | Loại dữ liệu được sử dụng |
| Identity | User, service account và role |
| Secrets | Nguồn cấp, scope, rotation và owner |
| Dependencies | Database, API, broker và external service |
| CI/CD | Pipeline, runner và deployment permission |
| Access policy | Người và workload được phép truy cập |
| Monitoring | Log, metrics, alert và audit |
| Evidence/review | Bằng chứng, exception và ngày rà soát |

Inventory cần thể hiện quan hệ giữa test environment với production, pipeline, data source, external service và owner.

## 3. Các loại môi trường và mức tin cậy

Không phải mọi non-production environment có cùng mục đích hoặc rủi ro.

| Loại | Mục đích | Điểm cần kiểm soát |
|---|---|---|
| Development | Phát triển và debug | Local secret, dependency và dữ liệu thử |
| Unit/integration test | Kiểm tra component và kết nối | Test fixture, mock và runner |
| QA/system test | Xác minh chức năng liên dịch vụ | Test identity, data isolation và integration |
| Staging/pre-production | Diễn tập gần production | Access, data, release candidate và parity |
| UAT | Người dùng nghiệp vụ xác nhận | Test account, dữ liệu và audit |
| Performance/load test | Đánh giá tải và capacity | Giới hạn tải, dữ liệu và downstream |
| Security test | Kiểm tra kiểm soát bảo mật | Scope, test credential và bằng chứng |
| Sandbox | Thử nghiệm công nghệ hoặc tích hợp | Quota, external access và cleanup |
| Preview/ephemeral | Môi trường tạm theo PR hoặc branch | TTL, isolation và quyền workflow |
| Disaster recovery test | Diễn tập phục hồi | Data copy, network và credential |

### 3.1. Phân loại theo dữ liệu và quyền

Mức tin cậy cần dựa trên:
- Loại dữ liệu có thể truy cập.
- Quyền của principal và workload.
- Network path tới hệ thống khác.
- Khả năng thay đổi tài nguyên hoặc phát hành artifact.
- Thời gian tồn tại và cách xóa môi trường.
- Độ tin cậy của code được chạy trong môi trường.

Một staging environment có dữ liệu thật và production deployment credential có thể có rủi ro cao hơn một production-like environment cô lập, dùng dữ liệu tổng hợp và identity riêng.

### 3.2. Không mặc định test thấp hơn production

Phân loại security control theo threat model và dữ liệu thực tế. Không miễn patching, access review, audit hoặc backup chỉ vì môi trường mang tên dev/test.

## 4. Kiến trúc và ranh giới tin cậy

Một luồng thường gặp bắt đầu từ developer hoặc pull request, đi qua CI runner, deploy vào test environment, kết nối test data và external sandbox, rồi tạo test result hoặc artifact.

~~~mermaid
flowchart LR
    A[Developer / Pull request] --> B[Source repository]
    B --> C[CI runner]
    C --> D[Build and test artifact]
    D --> E[Test environment]
    E --> F[Test database / queue / storage]
    E --> G[Mock / external sandbox]
    C --> H[Test reports and logs]
    I[Identity and secret manager] --> C
    I --> E
    J[Production environment] -. restricted boundary .- E
    K[Monitoring and audit] --> E
~~~

Sơ đồ thể hiện luồng khái niệm. Một số nền tảng chạy runner bên trong cluster hoặc dùng ephemeral environment theo PR. Cần xác định chính xác nơi credential được cấp, nơi dữ liệu được lưu và liệu test có thể gọi production endpoint hay không.

### 4.1. Ranh giới quan trọng

- Developer workstation và repository.
- Pull request từ contributor hoặc fork không tin cậy.
- CI control plane và runner.
- Build artifact và package registry.
- Test environment và test data store.
- Production network, identity và data store.
- External sandbox và đối tác.
- Secret manager và key management service.
- Monitoring, report và log storage.
- Shared service hoặc shared cluster giữa nhiều team.

### 4.2. Câu hỏi lập bản đồ

- Ai có thể tạo, thay đổi hoặc xóa môi trường?
- Pipeline nào có thể deploy vào môi trường?
- Runner có quyền truy cập network hoặc secret nào?
- Test environment có route tới production không?
- Dữ liệu được tạo mới, masking hay copy từ đâu?
- Secret có được tách theo environment không?
- Test user có quyền quản trị hoặc quyền cross-tenant không?
- External sandbox có thể gửi webhook vào môi trường nào?
- Artifact có được promote giữa các môi trường không?
- Môi trường tạm có TTL và cleanup được xác minh không?

## 5. Môi trường tách biệt và production boundary

Tách biệt môi trường giúp hạn chế blast radius khi test code hoặc credential bị xâm nhập.

### 5.1. Tách cloud account hoặc subscription

Với workload quan trọng, ưu tiên account/project/subscription riêng cho production và non-production. Tách biệt ở cấp account giúp giảm nguy cơ IAM, quota, network và resource policy bị chia sẻ ngoài ý muốn.

Nếu buộc phải dùng chung account, cần tách bằng project, VPC/VNet, namespace, IAM boundary, resource policy, tag và guardrail; đánh giá các quyền xuyên ranh giới.

### 5.2. Tách network

- Dùng VPC/VNet hoặc subnet riêng.
- Hạn chế peering và transit route.
- Không mở route tới production database chỉ để chạy test.
- Giới hạn egress tới dependency cần thiết.
- Tách management access và user traffic.
- Kiểm tra IPv4, IPv6, DNS và private endpoint.

### 5.3. Tách identity

Dùng user, service account, role, token và certificate riêng. Không dùng credential production trong test, kể cả khi test cần xác minh một luồng tương tự.

### 5.4. Tách data store

Dùng database, bucket, queue và cache riêng. Kiểm tra backup, replica, snapshot và export không trỏ về production ngoài thiết kế.

### 5.5. Production connectivity exception

Nếu cần kiểm thử integration với production:
- Ghi use case và owner.
- Giới hạn endpoint, method, data và thời gian.
- Dùng identity riêng có quyền tối thiểu.
- Dùng dữ liệu không nhạy cảm hoặc đã được phê duyệt.
- Áp dụng rate limit và audit.
- Có kill switch và điều kiện dừng.
- Thu hồi quyền sau khi hoàn tất.

Không tạo kết nối rộng hoặc lâu dài chỉ vì một bài test cần xác minh.

## 6. Configuration parity và drift

Test environment cần đủ tương đồng với production để kết quả kiểm thử có ý nghĩa. Tuy nhiên, parity không có nghĩa sao chép toàn bộ quyền, dữ liệu và network production.

### 6.1. Những thành phần cần so sánh

- Application version và runtime.
- OS, container base image và kernel khi liên quan.
- Database engine và schema version.
- API gateway, proxy và TLS policy.
- Authentication provider và authorization rule.
- Network route, DNS và firewall.
- Feature flag và application configuration.
- Message broker, queue và retention.
- Storage class, backup và encryption.
- CI workflow, build tool và dependency.
- Observability agent và alert rule.

### 6.2. Configuration drift

Drift xảy ra khi cấu hình thực tế khác baseline hoặc IaC. Một môi trường test có thể tích lũy port mở, role dư, secret cũ hoặc endpoint debug sau nhiều lần sửa thủ công.

Dùng IaC, configuration management và policy check để phát hiện drift. Ghi nhận thay đổi thủ công và đưa về source of truth theo quy trình.

### 6.3. Parity có kiểm soát

Giữ tương đồng về phiên bản, schema, protocol, security setting và luồng tích hợp cần kiểm thử. Tách dữ liệu, credential, account, network boundary và quyền release.

### 6.4. Không giả định staging giống production

Staging có thể khác về scale, region, service dependency hoặc traffic. Ghi rõ khác biệt ảnh hưởng kết quả kiểm thử và xác minh control quan trọng vẫn được áp dụng.

## 7. Test data và dữ liệu production

Dữ liệu test có thể là dữ liệu tổng hợp, dữ liệu đã masking, dữ liệu giả lập hoặc bản sao từ production. Bản sao production làm tăng rủi ro privacy và data exposure.

### 7.1. Ưu tiên dữ liệu tổng hợp

Synthetic data được tạo cho test và không đại diện trực tiếp cho cá nhân thật. Nó có thể mô phỏng:
- Quan hệ giữa bảng và object.
- Phân bố dữ liệu và trường hợp biên.
- Dữ liệu lớn và tải.
- Tenant, user và trạng thái nghiệp vụ.
- Lỗi, null, duplicate và malformed input.

Dữ liệu tổng hợp cần có cấu trúc hợp lý để test phản ánh hành vi thực tế, nhưng không nên được tạo bằng cách biến đổi sơ sài dữ liệu thật rồi gọi là synthetic.

### 7.2. Masking và pseudonymization

Nếu cần dùng bản sao production:
- Xác định trường nhạy cảm và data owner.
- Mask hoặc tokenize trước khi đưa vào test.
- Bảo toàn quan hệ tham chiếu mà không giữ định danh gốc.
- Xóa token, credential, email, số điện thoại và identifier không cần thiết.
- Kiểm tra cả free-text, log, attachment, metadata và file export.
- Giới hạn người truy cập và thời gian lưu.

Pseudonymization vẫn có thể cho phép liên kết lại danh tính nếu còn mapping hoặc dữ liệu phụ trợ. Cần bảo vệ mapping và đánh giá khả năng tái nhận diện.

### 7.3. Không chỉ mask database

Dữ liệu nhạy cảm có thể nằm trong:
- Object storage và file đính kèm.
- Cache và search index.
- Message queue và event log.
- Backup, snapshot và replica.
- Log, trace và crash dump.
- Test report và screenshot.
- Analytics export và notebook.

Phải xử lý toàn bộ bản sao trong phạm vi test data flow.

### 7.4. Synthetic account và test identity

Tạo test user riêng theo role và tenant. Không dùng account thật của khách hàng hoặc nhân viên để chạy automation. Gắn dữ liệu test với marker rõ để tránh gửi nhầm ra ngoài.

### 7.5. Data retention

Đặt thời hạn cho fixture, snapshot và dataset. Xóa dữ liệu tạm khi hết mục đích và xác minh backup/replica tuân theo policy.

## 8. Secret và credential theo environment

Test environment thường cần database password, API key, certificate, signing key, OAuth client secret và token. Credential không nên được nhúng vào source, image hoặc test report.

### 8.1. Tách secret theo môi trường

- Development secret chỉ truy cập dev resource.
- Test secret chỉ truy cập test resource.
- Staging secret chỉ có quyền staging.
- Production secret chỉ cấp trong deployment hoặc runtime production được kiểm soát.

Không tái sử dụng secret giữa environment vì một runner test bị xâm nhập có thể làm lộ production.

### 8.2. Secret manager

Dùng secret manager hoặc workload identity để cấp secret theo runtime. Giới hạn principal đọc secret, audit access và rotation.

### 8.3. CI secret

Không cấp secret cho job không cần. Đặc biệt, pull request từ fork hoặc code không tin cậy không được nhận production credential hoặc token có quyền write rộng.

### 8.4. Secret trong fixture và report

Không lưu password hoặc token trong test fixture, snapshot, screenshot, assertion message hoặc test report. Dùng placeholder và secret injection có kiểm soát.

### 8.5. Rotation và cleanup

Khi môi trường ephemeral bị xóa, thu hồi credential, token và certificate của môi trường đó. Không để secret tạm tồn tại sau khi workload đã bị xóa.

## 9. Identity và access control

Cần phân biệt người dùng, workload identity và quyền của automation.

### 9.1. Human access

Cấp quyền theo team và purpose. Dùng SSO/MFA theo policy, session expiry và access review. Truy cập admin nên qua management path được kiểm soát.

### 9.2. Test user

Test user cần role rõ và dữ liệu phù hợp. Tạo account riêng cho anonymous, basic user, operator, admin và tenant fixture nếu cần. Không cấp admin để giảm công sức setup test.

### 9.3. Service account

Mỗi application, test runner, data seeder và integration nên có identity riêng. Giới hạn resource và action cần thiết.

### 9.4. Temporary access

Quyền tạm thời cần owner, expiry và audit. Tự động thu hồi khi test hoặc engagement kết thúc.

### 9.5. Break-glass

Nếu cần quyền khẩn cấp, dùng quy trình break-glass có approval, MFA, audit và review sau sự kiện. Không dùng account khẩn cấp cho automation thông thường.

## 10. Network, DNS và endpoint isolation

Test environment cần truy cập dependency của chính nó và một số dịch vụ dùng chung. Cần kiểm soát inbound, east-west và outbound.

### 10.1. Inbound

Chỉ mở port cần thiết cho user, runner, monitoring và admin. Không public database, debug server hoặc mock endpoint chỉ để tiện truy cập.

### 10.2. East-west

Giới hạn giao tiếp giữa service trong cùng môi trường. Một service bị xâm nhập không nên mặc nhiên truy cập mọi database, queue hoặc admin endpoint.

### 10.3. Egress

Allowlist endpoint cần thiết như package registry, identity provider, test sandbox và telemetry. Giới hạn outbound giúp giảm nguy cơ exfiltration và truy cập production.

### 10.4. DNS

Dùng zone hoặc naming rõ cho non-production. Kiểm tra split-horizon, wildcard record, search domain và DNS alias không còn sử dụng. Tránh để hostname test trỏ tới production ngoài chủ đích.

### 10.5. IPv6 và private endpoint

Kiểm tra route và firewall cho IPv4/IPv6. Private endpoint vẫn cần xác thực và authorization; private route không thay thế identity control.

## 11. Cloud account, IAM và metadata service

Test workload chạy trên cloud có thể truy cập metadata service để lấy temporary credential. Một SSRF hoặc workload compromise có thể làm lộ credential nếu metadata access và role scope không được kiểm soát.

### 11.1. IAM role riêng

Dùng role dành riêng cho test environment. Không attach production administrator role vào VM, container, function hoặc CI runner test.

### 11.2. Workload identity

Ưu tiên identity gắn với workload thay vì key tĩnh. Giới hạn audience, namespace, service account và resource scope.

### 11.3. Metadata service

Dùng cơ chế bảo vệ metadata service theo cloud provider, giới hạn hop hoặc yêu cầu token khi nền tảng hỗ trợ. Kiểm soát SSRF và outbound path để workload không thể tùy ý truy cập metadata endpoint.

### 11.4. Resource policy

Kiểm tra bucket policy, KMS key policy, secret policy, database access và cross-account role. Không cho test role truy cập production resource qua wildcard hoặc inherited permission.

### 11.5. Billing và quota

Test load hoặc ephemeral environment có thể tạo chi phí và tiêu thụ quota. Đặt budget, quota, TTL và cleanup automation.

## 12. Database, cache và storage trong test

Data store test cần được tách về network, identity, data và lifecycle.

### 12.1. Database

- Dùng instance/schema riêng theo môi trường.
- Không dùng production credential.
- Hạn chế public listener.
- Bật TLS khi cần.
- Giới hạn database role và migration permission.
- Mask hoặc tổng hợp dữ liệu.
- Xóa dataset khi hết thời hạn.

### 12.2. Cache

Không dùng chung cache namespace với production. Session, token và cache key có thể làm lẫn dữ liệu hoặc tác động người dùng thật.

### 12.3. Object storage

Dùng bucket/container riêng, policy riêng và encryption. Kiểm tra public access, presigned URL, retention và file upload fixture.

### 12.4. Backup và snapshot

Snapshot test có thể chứa toàn bộ dữ liệu nguồn. Kiểm soát quyền tạo, copy, restore và xóa snapshot; áp dụng masking trước khi cấp quyền truy cập.

## 13. External integration và sandbox

Test environment có thể kết nối payment gateway sandbox, email provider test mode, SMS sandbox, identity provider, webhook receiver hoặc API đối tác.

### 13.1. Xác minh endpoint

Đảm bảo test config trỏ tới sandbox endpoint. Không chỉ dựa vào tên host; kiểm tra account, tenant, key và mode của provider.

### 13.2. Credential riêng

Sandbox credential phải khác production credential. Không cho test workflow đọc secret production để kết nối sandbox.

### 13.3. Webhook và callback

Callback có thể đến từ Internet hoặc provider. Xác minh signature, timestamp, replay control và destination. Không để webhook test gọi endpoint production do URL cấu hình sai.

### 13.4. Email, SMS và payment

Dùng sink, mailbox test, phone number test hoặc payment instrument do provider cung cấp. Kiểm soát để test không gửi thông báo tới khách hàng thật hoặc tạo giao dịch thật.

### 13.5. Mock và service virtualization

Mock giúp cô lập dependency nhưng không chứng minh integration production hoạt động đúng. Bảo vệ mock endpoint, fixture và behavior để tránh mock trở thành đường bypass authorization.

## 14. CI runner và test execution

CI runner thực thi source, dependency, script và test fixture. Runner có thể có quyền truy cập repository, artifact, secret và network.

### 14.1. Runner isolation

Tách runner theo trust level. Runner chạy code từ pull request không tin cậy không nên dùng chung host, workspace hoặc credential với release runner.

### 14.2. Ephemeral runner

Runner tạm thời giảm persistence của workspace và credential. Xác minh runner thực sự bị hủy hoặc reset sau job, bao gồm disk, cache, process và network identity.

### 14.3. Permission tối thiểu

Chỉ cấp token và secret cần cho job. Tách test, package publish, release và deployment job.

### 14.4. Network access

Runner chỉ nên truy cập source, dependency registry, test environment và artifact store cần thiết. Không cho runner test route rộng vào production management network.

### 14.5. Artifact và cache

Cache có thể chứa dependency, source, build output hoặc dữ liệu nhạy cảm. Không chia sẻ cache giữa trust domain khác nhau nếu cache có thể bị poison hoặc đọc chéo.

### 14.6. Fork và pull request

Workflow từ fork cần xử lý như code không tin cậy. Không chạy script của contributor với secret hoặc token write. Tách job validation không secret khỏi job cần credential.

## 15. Test framework, fixture và dependency

Test code cũng là code có thể thực thi. Dependency test có thể có quyền đọc file, network, environment variable và credential của runner.

Cần kiểm tra:
- Test framework và plugin version.
- Dependency manifest và lockfile.
- Fixture, mock server và test data.
- Setup/teardown script.
- Browser driver và test agent.
- Container image và base image.
- Package registry và artifact source.
- Test report generator và upload action.

### 15.1. Dependency test

Không bỏ qua security scanning chỉ vì dependency chỉ dùng trong test. Một package độc hại có thể chạy script trong quá trình install hoặc test.

### 15.2. Fixture

Fixture không nên chứa secret, dữ liệu cá nhân hoặc production export. Kiểm soát file binary, snapshot và test database dump.

### 15.3. Test plugin

Plugin có thể chạy code trong runner. Pin version, kiểm tra nguồn và chỉ cấp quyền cần thiết.

### 15.4. Test command

Không thực thi shell command được tạo từ input không tin cậy. Validate tham số và tránh ghép chuỗi command từ dữ liệu test.

## 16. Ephemeral và preview environment

Ephemeral environment được tạo cho một PR, branch hoặc test run và tồn tại trong thời gian ngắn.

Lợi ích:
- Giảm chia sẻ state giữa nhóm.
- Kiểm thử integration theo từng thay đổi.
- Tạo môi trường có thể lặp lại.
- Giảm chi phí khi tự động cleanup.

Rủi ro:
- Mỗi environment tạo endpoint và identity mới.
- DNS, certificate hoặc ingress có thể tồn tại sau cleanup.
- Secret và test data bị bỏ quên.
- Resource được tạo với quyền rộng.
- Preview app có thể public hoặc bị index.
- Cleanup job thất bại làm tài nguyên tồn tại lâu dài.

### 16.1. TTL và owner

Mỗi môi trường cần owner, creation time, expiry và cleanup policy. Dùng TTL tag hoặc controller để tự động xóa tài nguyên hết hạn.

### 16.2. Unique identity

Dùng namespace, database/schema, bucket prefix và credential riêng theo environment. Không dùng một secret dùng chung cho mọi preview.

### 16.3. Cleanup verification

Kiểm tra cả compute, volume, snapshot, DNS, certificate, IAM role, token, secret, firewall rule và artifact. Xóa Pod không có nghĩa toàn bộ tài nguyên liên quan đã được xóa.

### 16.4. Public preview

Nếu preview endpoint cần truy cập bên ngoài, yêu cầu authentication, expiry, rate limit và không chứa dữ liệu thật. Tắt index hoặc discovery nếu phù hợp nhưng không coi obscurity là kiểm soát bảo mật.

## 17. Staging và pre-production

Staging thường mô phỏng production để xác minh release candidate, migration và cấu hình.

### 17.1. Production-like nhưng có boundary riêng

Giữ parity về phiên bản, schema, protocol, TLS và policy cần kiểm thử. Dùng account, identity, data store, network và secret riêng.

### 17.2. Không tự động tin staging

Staging có thể chứa debug, test account, dữ liệu copy hoặc route tạm. Áp dụng access control, patching và monitoring phù hợp với dữ liệu và quyền thực tế.

### 17.3. Release candidate

Ghi commit SHA, image digest, package version và build provenance. Staging nên kiểm thử chính artifact sẽ được promote, tránh build lại từ source khác mà không có traceability.

### 17.4. Migration và rollback

Thử migration trên bản sao đã xử lý dữ liệu. Kiểm tra backup, rollback và compatibility. Không dùng staging làm nơi lưu bản sao production lâu dài ngoài policy.

## 18. Performance và load test environment

Performance test có thể tạo lượng lớn request, connection, message hoặc dữ liệu.

Rủi ro:
- Gây quá tải shared network hoặc cloud quota.
- Gửi traffic tới production do cấu hình sai.
- Tạo email, SMS hoặc giao dịch thật.
- Làm cạn database, queue hoặc storage.
- Tạo chi phí lớn.
- Gây ảnh hưởng tenant hoặc service dùng chung.

Biện pháp:
- Xác nhận target và scope trước khi chạy.
- Dùng data store và downstream test riêng.
- Đặt rate, duration, concurrency và stop condition.
- Dùng synthetic data.
- Theo dõi latency, error, cost và resource.
- Có owner và kênh liên lạc vận hành.
- Không chạy stress test production nếu chưa có approval và kế hoạch riêng.

### 18.1. Safe load profile

Bắt đầu tải thấp, tăng theo bước và dừng khi đạt threshold. Không dùng uncontrolled loop hoặc traffic generator không giới hạn.

### 18.2. Shared service

Nếu test phụ thuộc shared service, xác định quota và lịch sử dụng. Phân biệt lỗi do môi trường test với ảnh hưởng của team khác.

## 19. Security test environment

Security testing có thể cần công cụ scanner, proxy, fuzzing, test account và payload kiểm tra. Môi trường này cần scope và data rõ.

### 19.1. Dữ liệu và account

Dùng fixture và account test. Không dùng dữ liệu khách hàng hoặc credential production trừ khi có quy trình được phê duyệt.

### 19.2. Tooling

Công cụ security test cũng có thể đọc source, lưu request/response hoặc gửi traffic. Kiểm soát version, plugin, telemetry và nơi lưu report.

### 19.3. Scope

Ghi hostname, IP, API, account, time window, rate và thao tác được phép. Không để scanner tự mở rộng sang production hoặc third-party target.

### 19.4. Evidence

Bảo vệ report, screenshot, packet capture và payload. Các artifact này có thể chứa token, PII hoặc chi tiết khai thác.

### 19.5. Cleanup

Thu hồi test account, reset data fixture và xóa temporary listener sau test. Xác minh không còn webhook, token hoặc firewall exception tạm.

## 20. Container, Kubernetes và shared cluster

Nhiều team có thể dùng chung cluster cho dev/test/staging. Namespace là lớp tổ chức, không phải ranh giới cô lập hoàn chỉnh.

Cần kiểm tra:
- Namespace và RBAC.
- NetworkPolicy và CNI enforcement.
- ServiceAccount và token automount.
- Pod Security Standards và securityContext.
- Node pool và workload placement.
- Secret và ConfigMap.
- Persistent volume và snapshot.
- Ingress, LoadBalancer và NodePort.
- Admission policy và image registry.
- ClusterRole, CRD và operator.
- Runtime class và privileged workload.

### 20.1. Shared cluster

Nếu dùng chung cluster, tách namespace, RBAC, network, quota, secret và storage. Workload không tin cậy không nên chạy cùng node hoặc có quyền quản trị cluster.

### 20.2. Test namespace

Không cấp cluster-admin cho test runner. Dùng role theo namespace và giới hạn resource. Tắt automount service account token nếu workload không cần Kubernetes API.

### 20.3. Pod và container

Chạy non-root, drop capabilities, read-only root filesystem khi phù hợp, seccomp/LSM và resource limit. Không mount runtime socket hoặc hostPath nhạy cảm vào workload test.

### 20.4. Preview ingress

Đặt authentication và expiry cho preview endpoint. Xóa ingress, DNS và certificate khi environment hết hạn.

## 21. Logging, monitoring và observability

Test environment vẫn cần telemetry để phát hiện truy cập trái phép, cấu hình sai và hành vi bất thường.

### 21.1. Sự kiện nên thu thập

- Environment create/update/delete.
- User, service account và role change.
- Secret access và rotation.
- Network rule, DNS và ingress change.
- Deployment và image digest.
- CI job, runner identity và workflow permission.
- Database connection và authentication failure.
- Test data import/export.
- External sandbox request và webhook.
- Artifact upload/download.
- Resource creation và cleanup.
- Policy violation và configuration drift.

### 21.2. Tín hiệu bất thường

- Test workload kết nối tới production endpoint.
- Runner truy cập secret ngoài scope.
- Public ingress được tạo không có owner.
- Test account có quyền admin hoặc cross-tenant.
- Dataset production xuất hiện trong test.
- Ephemeral resource quá hạn chưa bị xóa.
- Secret hoặc token xuất hiện trong log/report.
- CI runner có outbound tới destination không dự kiến.
- Image digest thay đổi ngoài pipeline.
- Shared cache được đọc bởi job khác trust domain.

### 21.3. Log hygiene

Mask token, password, cookie, connection string và dữ liệu cá nhân. Không lưu full request/response nếu không cần. Giới hạn retention của test report và trace.

### 21.4. Audit và cost

Audit ai tạo, thay đổi và xóa environment. Theo dõi cost, quota và tài nguyên tồn tại lâu để phát hiện orphan resource hoặc misuse.

## 22. Backup, snapshot và artifact

Test environment có thể tạo backup, database dump, container image, package, test report và log.

Cần kiểm soát:
- Encryption at rest và in transit.
- Access control và owner.
- Retention và deletion.
- Provenance và digest.
- Secret scanning và data classification.
- Cross-account/cross-region copy.
- Restore permission và test.
- Cache và temporary artifact cleanup.

Không để artifact test có quyền deploy production chỉ vì cùng package registry. Phân tách namespace, role và promotion policy.

## 23. Quản lý cấu hình bằng IaC

Infrastructure as Code giúp tạo môi trường nhất quán nhưng cũng có thể triển khai sai quyền hoặc public exposure nếu template lỗi.

### 23.1. Module và template

Dùng module được review, version hóa và có owner. Tránh copy template cũ chứa security group rộng, IAM wildcard hoặc public bucket.

### 23.2. Policy as code

Thêm kiểm tra ngăn:
- Public data store ngoài exception.
- IAM wildcard không cần thiết.
- Production role gắn vào test resource.
- Security group mở rộng.
- Secret literal trong config.
- Encryption hoặc audit bị tắt.
- Resource không có owner hoặc TTL.

### 23.3. Plan và approval

Review plan/diff trước khi apply. Tách quyền plan và apply; production approval không được tái sử dụng cho test job không tin cậy.

### 23.4. Drift detection

So sánh state thực tế với IaC. Phân loại drift theo severity và owner; sửa theo quy trình để không làm gián đoạn test đang chạy.

## 24. Lifecycle và cleanup

Môi trường test có lifecycle từ request, provisioning, use, refresh đến decommission.

### 24.1. Provisioning

Mỗi environment cần:
- Owner và purpose.
- Classification và data policy.
- Account, network và identity.
- Resource quota và budget.
- TTL hoặc review date.
- Baseline và monitoring.

### 24.2. Refresh

Khi refresh data hoặc deploy version mới, xác minh masking, secret rotation, schema và access policy. Không restore production snapshot thẳng vào test mà bỏ qua data handling.

### 24.3. Decommission

Khi không còn cần:
- Chặn truy cập và dừng workload.
- Thu hồi identity, token và certificate.
- Xóa data store, volume, snapshot và backup theo policy.
- Xóa DNS, ingress, firewall và private endpoint.
- Thu hồi IAM role và secret.
- Xóa cache, artifact và temporary report.
- Cập nhật inventory và ghi bằng chứng cleanup.

### 24.4. Orphan resource

Tìm resource không còn owner, tag, deployment hoặc environment record. Có quy trình xác minh trước khi xóa để tránh xóa nhầm tài nguyên còn dùng.

## 25. Change management và exception

Thay đổi test environment có thể mở rộng attack surface hoặc ảnh hưởng production.

Các thay đổi cần review:
- Public exposure hoặc network peering.
- IAM role và cross-account access.
- Dữ liệu production được copy.
- Secret hoặc certificate mới.
- Runner permission và CI trigger.
- External integration hoặc webhook.
- Shared cluster role và admission policy.
- Backup, retention và snapshot.
- TTL hoặc cleanup policy.
- Release artifact và promotion route.

Exception cần owner, purpose, scope, approver, expiry, compensating control và bằng chứng. Tự động nhắc hoặc thu hồi khi hết hạn.

## 26. Ứng phó sự cố test environment

Khi nghi ngờ test environment bị xâm nhập hoặc trở thành đường vào production:

### Bước 1: Xác định phạm vi

Ghi environment ID, account/project, cluster/namespace, application, owner, identity, data source, network path và thời điểm.

### Bước 2: Bảo toàn bằng chứng

Thu thập cloud audit, CI log, runner event, network flow, application log, identity event, secret access và configuration snapshot. Bảo vệ report và test data liên quan.

### Bước 3: Containment

Theo incident commander:
- Cô lập environment hoặc runner bị ảnh hưởng.
- Thu hồi token, secret, certificate và role có nguy cơ bị lộ.
- Chặn route tới production hoặc external destination không hợp lệ.
- Dừng workflow và deployment liên quan.
- Tách shared cache/storage nếu có nguy cơ truy cập chéo.
- Bảo toàn evidence trước cleanup phá hủy.

### Bước 4: Đánh giá blast radius

Xác định attacker có thể truy cập production, cloud metadata, secret manager, repository, package registry, data store hoặc tenant khác không. Kiểm tra credential reuse và artifact đã được promote.

### Bước 5: Khắc phục

- Xóa hoặc rebuild runner/host từ image tin cậy.
- Vá dependency và base image.
- Sửa IAM, network, ACL và security policy.
- Rotate credential có liên quan.
- Mask hoặc xóa dữ liệu test không hợp lệ theo policy.
- Sửa pipeline, IaC và cleanup automation.

### Bước 6: Phục hồi

Tạo lại environment từ template đã xác minh. Kiểm tra identity, data, network, secret, artifact và monitoring trước khi cho phép test tiếp.

### Bước 7: Rút kinh nghiệm

Cập nhật inventory, trust boundary, test data process, runner isolation và alert. Bổ sung kiểm thử cho đường tấn công đã phát hiện.

## 27. Quy trình kiểm thử test environment có kiểm soát

### Bước 1: Xác nhận phạm vi

Ghi environment, account, region, namespace, hostname, application, data store, principal, thời gian và thao tác được phép. Xác định production và third-party target bị loại trừ.

### Bước 2: Thu thập inventory read-only

Lấy owner, resource, version, identity, network, data classification, secret source, dependency và TTL. Không xuất secret hoặc dữ liệu nhạy cảm.

### Bước 3: Kiểm tra isolation

Xác minh test environment không có route hoặc credential ngoài ý muốn tới production. Kiểm tra IPv4/IPv6, DNS, peering, private endpoint và egress.

### Bước 4: Kiểm tra identity

Dùng principal test để xác minh quyền theo resource. Xác nhận test user không có admin hoặc cross-environment access nếu không cần.

### Bước 5: Kiểm tra dữ liệu

Xác minh dữ liệu tổng hợp/masked, fixture và backup. Kiểm tra test report, log và object storage không chứa secret hoặc PII ngoài policy.

### Bước 6: Kiểm tra secret

Xác minh secret tách theo environment, scope nhỏ và rotation. Không in secret ra terminal hoặc report.

### Bước 7: Kiểm tra CI runner

Xác minh runner không chia sẻ workspace/cache/credential giữa trust domain khác nhau. Kiểm tra fork workflow không nhận secret production.

### Bước 8: Kiểm tra artifact

Xác minh image/package digest, provenance và promotion policy. Test artifact không được deploy production nếu thiếu release gate.

### Bước 9: Kiểm tra ephemeral cleanup

Dùng environment fixture hết hạn để xác minh compute, storage, DNS, ingress, IAM, secret và artifact được cleanup theo policy.

### Bước 10: Kiểm tra monitoring

Tạo event test được phê duyệt để xác nhận audit, alert và correlation. Không tạo tải lớn hoặc gửi request tới production.

### Bước 11: Ghi bằng chứng

Ghi environment ID, principal, resource, policy, kết quả và thời điểm. Mask token, PII, hostname nhạy cảm và dữ liệu nghiệp vụ.

## 28. Ví dụ lệnh kiểm tra read-only

Các lệnh dưới đây minh họa việc xem trạng thái trong môi trường được phê duyệt. Cú pháp phụ thuộc cloud provider, Kubernetes và công cụ đang dùng.

Xem context Kubernetes hiện tại:

~~~bash
kubectl config current-context
~~~

Liệt kê namespace:

~~~bash
kubectl get namespaces
~~~

Xem workload và Service trong namespace test:

~~~bash
kubectl get deployments,pods,services -n test-environment
~~~

Xem NetworkPolicy trong namespace:

~~~bash
kubectl get networkpolicies -n test-environment
~~~

Xem service account và role binding:

~~~bash
kubectl get serviceaccounts,rolebindings -n test-environment
~~~

Kiểm tra Terraform plan mà không apply:

~~~bash
terraform plan -refresh-only
~~~

Lệnh Terraform có thể truy cập backend/state và provider API; chỉ chạy với workspace và credential read-only được phê duyệt. Không dùng apply hoặc destroy trong bước kiểm kê.

Xem Git status của repository cấu hình test:

~~~bash
git status --short --branch
~~~

Các lệnh có thể tiết lộ cluster, namespace, resource name và topology. Kiểm tra context trước khi thao tác và che dữ liệu nhạy cảm trong báo cáo. Không dùng command để truy cập production ngoài phạm vi.

## 29. Ví dụ thực tế: preview environment theo pull request

Một nhóm phát triển API tạo preview environment cho mỗi pull request. CI build image, tạo namespace riêng, deploy API và database tạm, chạy integration test rồi xóa môi trường sau khi merge hoặc hết TTL.

Quy trình đánh giá:

1. **Source trust:** pull request từ fork được xem là không tin cậy; job build không nhận secret production.
2. **Runner:** runner ephemeral, workspace và cache không dùng chung với release runner.
3. **Identity:** mỗi preview có service account và credential riêng, chỉ truy cập namespace và database fixture của nó.
4. **Network:** namespace chỉ nhận traffic qua preview gateway có authentication; egress chỉ tới dependency test.
5. **Data:** database dùng synthetic fixture, không copy production dump.
6. **Secret:** test credential được cấp ngắn hạn và revoke khi environment kết thúc.
7. **Artifact:** image được pin bằng digest và liên kết với commit SHA; preview không có quyền publish release.
8. **Storage:** volume, bucket prefix và queue được tách theo preview ID.
9. **Monitoring:** audit ghi create/delete, secret access, public route và deployment.
10. **TTL:** controller xóa environment sau thời hạn; cleanup kiểm tra DNS, ingress, volume, IAM, secret và certificate.
11. **Verification:** test principal của preview A không truy cập được preview B.
12. **Recovery:** nếu cleanup lỗi, alert cho owner và quarantine resource quá hạn.

Kết quả mong muốn là mỗi pull request có môi trường kiểm thử riêng, code không tin cậy không được cấp credential production và tài nguyên tạm không tồn tại vô thời hạn.

## 30. Mẫu inventory cho test environment

Ví dụ metadata minh họa:

~~~yaml
environment_id: ORDER-API-STAGING-01
type: staging
purpose: release_candidate_validation
owner: order-platform
lifecycle:
  created_at: "2027-05-01"
  expiry: "2027-05-31"
  cleanup_owner: platform-engineering
hosting:
  cloud_account: nonproduction-account
  project: staging
  region: approved-region
  cluster: staging-cluster
network:
  zone: private
  public_ingress: approved_gateway_only
  production_routes: denied
  egress: allowlisted
identity:
  human_access: sso_mfa
  workload_identity: environment_specific
  production_role: prohibited
data:
  source: synthetic
  classification: test
  production_copy: prohibited
  retention: short_lived
secrets:
  source: secret_manager
  scope: environment_only
  rotation: enabled
ci:
  runner: ephemeral
  fork_pr_secrets: denied
  production_deploy_permission: denied
artifacts:
  image_digest: recorded
  provenance: required
  promotion: approved_release_gate
monitoring:
  audit: enabled
  network_flow: enabled
  cleanup_drift: alerted
review:
  owner: order-platform
  date: "2027-05-01"
~~~

Các giá trị chỉ mang tính minh họa. Inventory thực tế cần phản ánh account, network, identity, data, secret và lifecycle đã được xác minh.

## 31. Những sai lầm thường gặp

**Cho rằng non-production không cần bảo vệ:** test có thể chứa dữ liệu, secret và đường truy cập tới production.

**Dùng lại production credential:** runner hoặc developer workstation bị xâm nhập có thể làm lộ quyền production.

**Copy nguyên database production:** bản sao có thể chứa PII, token, password hoặc dữ liệu nhạy cảm trong log và attachment.

**Chỉ mask bảng chính:** cache, queue, object storage, backup và test report vẫn có thể chứa dữ liệu thật.

**Dùng shared admin account:** khó truy vết và khó giới hạn quyền theo môi trường.

**Cho test runner quyền deployment rộng:** code test không tin cậy có thể lấy secret hoặc thay đổi production.

**Chia sẻ runner giữa fork PR và release:** workspace, cache và credential có thể bị truy cập chéo.

**Dựa vào private subnet:** workload trong cùng network vẫn có thể bị xâm nhập.

**Mở debug endpoint tạm rồi quên:** endpoint có thể tồn tại sau khi test kết thúc.

**Cho staging kết nối production tùy ý:** test có thể thay đổi dữ liệu hoặc gửi hành động thật.

**Không đặt TTL:** ephemeral environment trở thành tài nguyên tồn tại lâu dài, không owner.

**Chỉ xóa Pod:** volume, snapshot, DNS, IAM role và secret có thể vẫn tồn tại.

**Dùng mock như bằng chứng production parity:** mock không xác minh behavior của dependency thật.

**Không kiểm soát test dependency:** package test có thể thực thi code trong runner có credential.

**Không kiểm tra sau refresh:** restore snapshot có thể đưa lại dữ liệu hoặc credential nhạy cảm.

## 32. Checklist rà soát test environment

- [ ] Mỗi environment có ID, type, purpose, owner và lifecycle.
- [ ] Cloud account/project/subscription và network boundary được xác định.
- [ ] Production và non-production được tách identity, network và data store.
- [ ] Route, peering, DNS, IPv4/IPv6 và egress được rà soát.
- [ ] Public ingress có authentication, owner và expiry.
- [ ] User, service account, role và token có scope tối thiểu.
- [ ] Không tái sử dụng production credential.
- [ ] Secret được cấp từ secret manager và rotation.
- [ ] Pull request/fork workflow không nhận production secret.
- [ ] CI runner được tách theo trust level.
- [ ] Workspace, cache và artifact không bị chia sẻ chéo ngoài policy.
- [ ] Test data là synthetic hoặc đã masking theo policy.
- [ ] Cache, queue, object storage, backup và report được kiểm tra dữ liệu.
- [ ] Test account và tenant fixture có quyền giới hạn.
- [ ] External sandbox và webhook không gọi production ngoài exception.
- [ ] Database, cache và broker có listener private và ACL phù hợp.
- [ ] Container/Kubernetes có RBAC, NetworkPolicy và Pod security controls.
- [ ] IaC, policy as code và drift detection được áp dụng.
- [ ] Artifact có digest/provenance và promotion gate.
- [ ] Performance test có rate, duration và stop condition.
- [ ] Security test có scope, account và evidence handling.
- [ ] Ephemeral environment có TTL và cleanup verification.
- [ ] Log/report không chứa secret hoặc PII ngoài policy.
- [ ] Audit ghi environment, identity, network, data và configuration change.
- [ ] Có alert cho production access, secret exposure và orphan resource.
- [ ] Backup/snapshot có encryption, access control và retention.
- [ ] Có quy trình incident response và rebuild từ baseline tin cậy.
- [ ] Owner, exception expiry và lịch review được cập nhật.

## 33. Kết luận

Test environment là một phần quan trọng của attack surface vì nó thực thi source và dependency đang thay đổi, lưu test data, sử dụng credential và kết nối nhiều dịch vụ. Môi trường non-production có thể trở thành đường vào production nếu dùng chung identity, network, secret, runner hoặc dữ liệu thật.

Thiết kế an toàn cần inventory rõ ràng, phân loại theo dữ liệu và quyền, tách account/network/identity, dùng synthetic hoặc masked data, cấp secret ngắn hạn, cô lập CI runner và giới hạn external integration. Staging cần parity có kiểm soát; ephemeral environment cần TTL và cleanup xác minh. Audit, monitoring và quy trình ứng phó phải bao phủ cả tài nguyên tạm, artifact, snapshot và credential. Kiểm thử bằng principal và fixture riêng giúp xác nhận boundary thực tế hoạt động như policy.

## Thuật ngữ cần nhớ

- **Test environment:** môi trường phục vụ phát triển, kiểm thử hoặc xác minh phần mềm.
- **Non-production:** môi trường không trực tiếp phục vụ người dùng production.
- **Staging:** môi trường tiền production dùng để xác minh release candidate.
- **UAT:** User Acceptance Testing, kiểm thử chấp nhận bởi người dùng nghiệp vụ.
- **Ephemeral environment:** môi trường tạm được tạo và xóa theo vòng đời ngắn.
- **Environment parity:** mức tương đồng cấu hình và dependency giữa các môi trường.
- **Configuration drift:** khác biệt giữa cấu hình thực tế và baseline mong muốn.
- **Synthetic data:** dữ liệu tổng hợp không đại diện trực tiếp cho cá nhân thật.
- **Data masking:** thay thế hoặc che trường dữ liệu nhạy cảm.
- **Pseudonymization:** thay identifier trực tiếp bằng giá trị thay thế có thể liên kết qua mapping được bảo vệ.
- **Workload identity:** danh tính gắn với ứng dụng hoặc workload.
- **CI runner:** agent thực thi build, test và pipeline job.
- **Sandbox:** môi trường thử nghiệm được giới hạn.
- **Test fixture:** dữ liệu hoặc trạng thái chuẩn bị sẵn cho test.
- **Service virtualization:** mô phỏng dependency để kiểm thử mà không gọi dịch vụ thật.
- **TTL:** Time To Live, thời hạn tồn tại của tài nguyên.
- **Blast radius:** phạm vi tác động khi một thành phần bị xâm nhập.
- **Least privilege:** chỉ cấp quyền tối thiểu cần thiết.
- **Artifact provenance:** bằng chứng về nguồn và quy trình tạo artifact.
- **Cleanup verification:** xác minh tài nguyên, dữ liệu và credential đã được dọn đúng policy.

