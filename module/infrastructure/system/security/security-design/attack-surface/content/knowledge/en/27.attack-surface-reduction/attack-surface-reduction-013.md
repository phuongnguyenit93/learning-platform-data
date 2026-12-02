# Reduce feature surface: giảm bề mặt tấn công bằng cách thu hẹp tính năng

**Feature surface** là tập hợp chức năng, capability, protocol, module, plugin, API operation và tùy chọn cấu hình mà một sản phẩm hoặc hệ thống có thể cung cấp. Mỗi feature có thể thêm code, dependency, endpoint, quyền, dữ liệu, trạng thái và đường thực thi cần được bảo vệ. Feature không còn cần thiết hoặc được bật rộng mặc định làm tăng số thành phần có thể bị khai thác và số điều kiện phải kiểm soát.

**Reduce feature surface** là quá trình xác định chức năng thật sự cần cho mục đích nghiệp vụ, loại bỏ capability dư thừa, giới hạn phạm vi và quyền sử dụng, đồng thời duy trì cách khôi phục có kiểm soát. Ví dụ gồm tắt giao thức cũ, loại bỏ module không dùng, bỏ endpoint debug, giới hạn file format, vô hiệu hóa plugin không được phê duyệt, thu hẹp HTTP method, tắt scripting engine không cần và giới hạn tính năng admin theo role.

Giảm feature surface không đồng nghĩa tắt ngẫu nhiên các chức năng. Cần hiểu consumer, dependency, business process, security control và recovery trước khi thay đổi. Mục tiêu là làm cho hệ thống chỉ cung cấp những capability có owner, purpose, access policy và vòng đời rõ ràng.

## 1. Feature surface trong bề mặt tấn công

Một feature có thể tồn tại ở nhiều lớp:

- Chức năng nghiệp vụ trong application.
- API route, operation, method và version.
- Module, package, library và plugin.
- Protocol và network listener.
- File format, parser, converter và upload capability.
- Admin, debug, profiling và diagnostic tool.
- Scripting, template, expression engine và dynamic code.
- Authentication method, federation option và legacy login.
- Database extension, stored procedure và management command.
- Cloud service, integration connector và automation action.
- Feature flag, configuration toggle và product edition.
- Browser/client capability và mobile permission.

Một feature có thể không có endpoint riêng nhưng vẫn mở rộng khả năng của một thành phần. Ví dụ, bật XML parser có thể thêm entity processing; bật plugin loader có thể cho phép code mới được thực thi; bật import/export có thể tạo luồng dữ liệu mới; bật custom script có thể cho phép người dùng điều khiển hành vi runtime.

### 1.1. Vì sao feature dư thừa làm tăng rủi ro?

Mỗi capability có thể tạo thêm:

- Code path cần kiểm thử và cập nhật.
- Dependency và parser cần vá.
- Quyền và policy cần thiết kế.
- Endpoint hoặc protocol có thể tiếp cận.
- Loại dữ liệu mới được xử lý.
- Cấu hình và feature flag có thể bị thay đổi.
- Trạng thái cần theo dõi và khôi phục.
- Tương tác với feature khác có thể tạo tổ hợp nguy hiểm.

Một chức năng không được dùng vẫn có thể được attacker gọi trực tiếp nếu nó còn được triển khai. Một module không hiển thị trong UI vẫn có thể được gọi qua API hoặc CLI. Một feature flag bị tắt ở giao diện nhưng code và endpoint vẫn tồn tại có thể chưa thực sự loại bỏ bề mặt.

### 1.2. Phân biệt feature, endpoint và permission

| Khái niệm | Mô tả | Ví dụ |
|---|---|---|
| Feature | Khả năng sản phẩm cung cấp | Import dữ liệu, scripting |
| Endpoint | Điểm giao tiếp để gọi chức năng | POST /imports |
| Permission | Quyền cho phép principal thực hiện | import:write |
| Module | Thành phần code triển khai capability | CSV parser, plugin loader |
| Configuration | Cách bật/tắt hoặc điều chỉnh | feature flag, config key |
| Dependency | Thành phần hỗ trợ feature | Library, runtime, external service |

Một feature có thể có nhiều endpoint và permission. Ngược lại, một endpoint có thể expose nhiều feature qua parameter hoặc operation. Cần kiểm kê các quan hệ này để không nhầm việc ẩn nút UI với việc loại bỏ capability.

## 2. Mô hình hóa feature và capability

Mỗi feature nên có một hồ sơ mô tả mục đích, owner, consumer, dữ liệu, quyền, dependency và trạng thái lifecycle.

| Thuộc tính | Nội dung cần ghi |
|---|---|
| Feature ID | ID ổn định |
| Name | Tên chức năng/capability |
| Purpose | Mục đích nghiệp vụ |
| Owner | Team chịu trách nhiệm |
| Consumer | User, service, partner hoặc job |
| Exposure | Public, internal, admin-only, local |
| Entry points | UI, API, CLI, event, file |
| Permissions | Role, scope, action |
| Data | Classification và data flow |
| Dependencies | Module, library, service, protocol |
| Configuration | Default, feature flag, override |
| Risk | Abuse case, attack path, blast radius |
| Lifecycle | Active, deprecated, disabled, removed |
| Evidence | Usage, test, owner approval, audit |

Nguồn phát hiện:

- Product catalog và service inventory.
- Source code, module registry và dependency graph.
- API specification và route registry.
- Configuration schema, feature flag platform.
- UI navigation, admin console và CLI command.
- Container image, package manifest và runtime module list.
- Firewall, listener, protocol và cloud service inventory.
- Telemetry, access log và product analytics.
- Support ticket, customer contract và change record.

### 2.1. Feature dependency graph

Một feature có thể phụ thuộc vào feature khác. Ví dụ, export cần report generation, object storage và download endpoint; plugin marketplace cần plugin loader, package verification và admin approval. Loại bỏ một feature cần hiểu cả dependency upstream/downstream.

~~~mermaid
flowchart TD
    A[Business feature] --> B[API operation]
    A --> C[Application module]
    C --> D[Parser or plugin]
    B --> E[Permission and identity]
    C --> F[External service]
    D --> G[Runtime capability]
    H[Feature flag and config] --> A
    I[Telemetry and owner evidence] --> J[Impact assessment]
    B --> J
    C --> J
    D --> J
    J --> K[Disable, restrict or remove]
    K --> L[Post-change verification]
~~~

### 2.2. Capability inventory và effective behavior

Cấu hình khai báo có thể khác runtime do default, environment override, tenant setting, plugin hoặc feature flag. Quan sát effective state trên từng instance và environment.

Ghi nhận:

- Feature được compile vào binary hay load động.
- Module có thực sự được nạp không.
- Endpoint hoặc command có còn được đăng ký không.
- Feature flag có thể bị override từ đâu.
- Tenant/user có thể tự bật capability không.
- Config được đồng bộ qua control plane nào.
- Dependency nào vẫn tồn tại sau khi tắt feature.
- Có đường gọi trực tiếp bỏ qua UI hoặc gateway không.

Không kết luận feature đã bị loại bỏ chỉ vì toggle đang ở false. Cần xác minh runtime, route, permission và dependency.

## 3. Xác định feature thật sự cần thiết

Trước khi tắt feature, xác định nhu cầu và consumer hợp lệ.

Câu hỏi đánh giá:

- Feature phục vụ business outcome nào?
- Ai là owner và ai phê duyệt?
- Consumer nào đang sử dụng?
- Tần suất và thời điểm sử dụng?
- Có consumer theo lịch hoặc chỉ dùng khi recovery không?
- Có contract, regulatory requirement hoặc support obligation không?
- Có feature thay thế không?
- Tắt feature có ảnh hưởng đến data retention, backup hoặc migration không?
- Có thể giới hạn feature theo role, tenant hoặc environment không?

### 3.1. Usage evidence

Dùng access log, feature event, API metric, job schedule, product telemetry, support ticket và owner confirmation. Cửa sổ quan sát phải bao phủ chu kỳ nghiệp vụ. Một feature dùng mỗi quý không nên bị kết luận unused từ dữ liệu một tuần.

Phân biệt usage thực tế với health check, synthetic monitoring, automated test và scanner. Một endpoint có traffic không nhất thiết chứng minh có business consumer; một feature ít traffic vẫn có thể có giá trị recovery.

### 3.2. Business owner và technical owner

Business owner xác nhận mục đích và consumer; technical owner hiểu code, dependency, configuration và deployment. Security/risk owner đánh giá tác động và kiểm soát cần thiết.

Nếu không xác định được owner, gán owner tạm thời, thu thập evidence và đặt thời hạn review. Không để feature orphaned vô thời hạn.

## 4. Đánh giá rủi ro và lợi ích của feature

Feature cần được đánh giá theo khả năng bị lạm dụng, mức exposure và tác động.

| Yếu tố | Câu hỏi | Dấu hiệu rủi ro |
|---|---|---|
| Reachability | Ai có thể gọi feature? | Public hoặc anonymous |
| Privilege | Feature có quyền gì? | Admin, filesystem, network, secret |
| Input complexity | Xử lý loại input nào? | File, script, XML, archive, binary |
| Data sensitivity | Dữ liệu nào được truy cập? | PII, credential, confidential |
| Dependencies | Có module/vendor nào? | Unmaintained hoặc high-risk dependency |
| Usage | Có consumer hợp lệ? | Không owner, không usage evidence |
| Configuration | Ai có thể bật feature? | User-controlled override |
| Isolation | Feature chạy trong context nào? | Shared process, broad service account |
| Monitoring | Có log/alert không? | Không audit hoặc không owner |
| Interaction | Kết hợp feature khác ra sao? | Plugin + script + network access |

Ưu tiên giảm hoặc loại bỏ feature có quyền cao, exposure rộng, dữ liệu nhạy cảm, parser phức tạp hoặc không có consumer rõ ràng.

### 4.1. Toxic combination

Các feature riêng lẻ có thể hợp lệ nhưng khi kết hợp tạo khả năng nguy hiểm:

- File upload + archive extraction + writable filesystem.
- Plugin loader + network access + broad service identity.
- Scripting engine + secret access + production environment.
- Admin export + cross-tenant query + public download link.
- Legacy authentication + password reset + privileged role.
- Debug mode + verbose exception + sensitive data.
- Custom webhook + unrestricted outbound URL + internal network reachability.

Xác định tổ hợp theo architecture và threat model. Có thể giữ một feature nhưng giới hạn quyền hoặc tách execution boundary để loại bỏ toxic combination.

## 5. Secure defaults và default-deny

Feature nên bắt đầu ở trạng thái cần thiết tối thiểu. Capability nhạy cảm chỉ được bật khi có owner, purpose và approval phù hợp.

Nguyên tắc:

- Tắt feature không cần cho deployment.
- Chỉ enable module được phê duyệt.
- Dùng allowlist cho plugin, protocol và file format.
- Default-deny với capability có thể thực thi code hoặc truy cập tài nguyên.
- Giới hạn feature theo environment và tenant.
- Không cho client tự bật admin/debug capability.
- Tách read-only khỏi write/execute.
- Yêu cầu explicit opt-in cho tính năng nhạy cảm.
- Có expiry cho temporary feature và tự động revert.
- Ghi audit mọi lần enable/disable.

### 5.1. Default config và upgrade behavior

Nâng version có thể bật feature mới hoặc thay đổi default. Review release note, config migration và runtime diff. Không để upgrade âm thầm bật endpoint, protocol hoặc plugin mới trong production.

### 5.2. Fail-safe behavior

Nếu config service không khả dụng, feature nhạy cảm không nên tự chuyển sang permissive mode. Xác định rõ fallback: giữ trạng thái đã xác minh, disable capability hoặc chuyển sang chế độ read-only theo risk assessment.

## 6. Feature flags và runtime toggles

Feature flag cho phép bật/tắt chức năng mà không cần build lại. Nó cũng tạo một control surface mới vì người có quyền sửa flag có thể thay đổi behavior production.

Kiểm kê:

- Flag name, owner, purpose và consumer.
- Default value theo environment.
- Targeting rule theo user/tenant/region.
- Admin API hoặc console điều khiển.
- Source of truth và precedence.
- Cache/propagation delay.
- Audit và approval.
- Expiry/cleanup date.
- Behavior khi flag service lỗi.
- Code path sau khi flag bị loại bỏ.

Kiểm soát:

- Tách quyền tạo, sửa, approve và publish flag.
- Giới hạn ai có thể bật feature nhạy cảm.
- Không để client request quyết định flag đặc quyền.
- Yêu cầu ticket/reason cho production override.
- TTL cho temporary enablement.
- Alert khi flag security-sensitive thay đổi.
- Xác minh effective state trên mọi instance.
- Xóa flag và dead code sau khi migration hoàn tất.

### 6.1. Flag không phải authorization

Ẩn chức năng bằng feature flag không thay thế authorization. Backend phải kiểm tra quyền cho từng request. Client có thể gọi endpoint trực tiếp hoặc sửa request để bỏ qua UI.

### 6.2. Flag lifecycle

Flag thử nghiệm cần owner, expiry và kế hoạch xóa. Flag lâu dài cần được quản lý như cấu hình sản phẩm. Flag không owner có thể trở thành đường bật lại feature đã bị retire.

## 7. Loại bỏ module và dependency không cần thiết

Module hoặc library được đóng gói có thể thêm code path, parser, protocol và dependency ngay cả khi chức năng không được sử dụng.

Kiểm kê:

- Module/package được compile hoặc load.
- Dependency trực tiếp và bắc cầu.
- Optional feature và build profile.
- Plugin, extension và runtime loader.
- CLI command và admin utility.
- Native library, driver và system package.
- Feature trong base image và operating system.
- Package có install script hoặc dynamic code.

Kiểm soát:

- Tạo minimal build profile theo deployment purpose.
- Loại dependency không cần.
- Tắt auto-discovery plugin nếu không cần.
- Pin và kiểm tra dependency.
- Review SBOM trước/sau khi loại module.
- Xác minh không có runtime consumer.
- Test chức năng còn lại và compatibility.
- Theo dõi module được load thực tế.
- Xóa dead code và config cũ sau migration.

### 7.1. Minimal container và appliance image

Dùng base image tối giản phù hợp workload. Loại shell, package manager, compiler, debugging tool và daemon không cần trong runtime image khi có thể. Tách build tool khỏi runtime stage. Không loại thành phần thiết yếu cho patching, observability hoặc recovery nếu chưa có phương án thay thế.

### 7.2. Optional dependency

Một package có thể được khai báo là optional nhưng vẫn bị load do auto-registration hoặc plugin discovery. Kiểm tra dependency graph, runtime classpath và module loader thay vì chỉ xem manifest.

## 8. Thu hẹp protocol và network capability

Protocol cũ hoặc không cần thiết tạo thêm parser, listener và authentication path.

Ví dụ:

- Tắt HTTP method không dùng.
- Loại TLS version/cipher suite yếu theo policy.
- Tắt FTP/Telnet hoặc giao thức cleartext.
- Tắt SMB/NFS hoặc remote administration không cần.
- Hạn chế WebSocket, gRPC reflection và alternate listener.
- Tắt database protocol hoặc management port không dùng.
- Giới hạn outbound protocol và destination.
- Loại bỏ IPv6 hoặc interface phụ chỉ khi đã xác minh không cần và phù hợp kiến trúc.

Kiểm soát:

- Inventory listener, port, protocol và owner.
- Phân tích flow log và consumer.
- Dùng allowlist inbound/outbound.
- Chặn listener ở application, host và network layer.
- Xác minh không có route thay thế.
- Theo dõi lỗi client sau thay đổi.
- Cập nhật documentation và network baseline.

Không chỉ chặn port ở firewall nếu process vẫn listen và có thể bị mở lại. Đồng thời không tắt protocol cần cho recovery hoặc inter-service communication mà chưa có impact analysis.

## 9. Thu hẹp API và operation surface

API có thể expose nhiều method, route, version và operation hơn nhu cầu thực tế.

Các hướng giảm:

- Xóa route/version deprecated sau khi consumer migrate.
- Allowlist HTTP method theo resource.
- Tắt GraphQL introspection ở production nếu không cần công khai.
- Giới hạn mutation, batch operation và bulk export.
- Tắt admin/debug route khỏi public listener.
- Loại endpoint test/mock khỏi production build.
- Giới hạn content type và response format.
- Hạn chế dynamic query, arbitrary filter và sort expression.
- Giới hạn webhook destination và callback.
- Bảo vệ API version và compatibility window.

Mỗi API operation cần authentication, authorization, validation, rate limit, audit và owner. Feature flag hoặc ẩn nút UI không đủ để loại operation khỏi backend.

### 9.1. GraphQL và RPC

GraphQL có thể expose schema và resolver rộng; gRPC có thể cung cấp reflection hoặc service method không cần thiết. Kiểm tra service registry, resolver, introspection, reflection, method authorization và request complexity. Tắt operation không cần và giới hạn query depth/cost.

### 9.2. Admin và diagnostic API

Tách management API khỏi business API. Đặt admin capability sau access broker hoặc private management network; yêu cầu MFA, role riêng, audit và session control. Không để admin route được expose chỉ vì cùng listener với application API.

## 10. Thu hẹp file format và parser capability

Mỗi file format được hỗ trợ thêm parser và code path. Chỉ chấp nhận loại file thực sự cần cho nghiệp vụ.

Kiểm soát:

- Dùng allowlist MIME/format.
- Tắt parser không cần như XML hoặc legacy office format.
- Giới hạn file size, nesting và decompression ratio.
- Tách upload, scanning, conversion và storage.
- Không thực thi macro/script hoặc embedded content.
- Cô lập converter/renderer.
- Giới hạn filesystem và network access.
- Xóa converter hoặc dependency đã ngừng sử dụng.
- Kiểm tra archive path, symlink và file overwrite.
- Xác minh file signature thay vì chỉ tin extension.

Nếu cần hỗ trợ nhiều format, xử lý trong worker cô lập với identity và resource limit riêng. Không cho một parser được phép đọc secret hoặc metadata endpoint chỉ vì nó cần chuyển đổi file.

## 11. Thu hẹp scripting, template và dynamic execution

Scripting engine, expression language, SQL console, template evaluation và dynamic code execution có thể biến một feature thành khả năng thực thi code.

Kiểm kê:

- Eval/exec hoặc dynamic compiler.
- User-defined function và plugin script.
- Template engine và expression language.
- Notebook hoặc admin query console.
- Shell command integration.
- Runtime module loading.
- Browser custom JavaScript hoặc extension.
- Workflow action và automation script.

Nếu không cần, loại bỏ capability khỏi build/runtime. Nếu cần:

- Dùng sandbox và allowlist API.
- Tắt filesystem/network access mặc định.
- Không expose secret hoặc environment variable.
- Giới hạn CPU, memory, execution time và output.
- Tách process và identity.
- Review script source và version.
- Audit execution và actor.
- Có kill switch và expiry.
- Không cho untrusted user sửa script chạy với quyền service.

### 11.1. Template và expression

Template engine có thể có function, reflection, file include hoặc network access. Tắt tính năng không cần và phân biệt template content với executable expression. Không render template do user kiểm soát trong context có quyền cao.

### 11.2. Automation action

Workflow automation có thể gọi API, sửa resource hoặc đọc secret. Chỉ đăng ký action được duyệt; giới hạn action theo role và environment; yêu cầu approval cho side effect quan trọng; và audit execution.

## 12. Thu hẹp authentication và identity feature

Hỗ trợ nhiều authentication mechanism có thể tăng compatibility nhưng cũng thêm code, policy và recovery path.

Đánh giá:

- Password login, SSO, federation và social login.
- Legacy protocol và fallback authentication.
- API key, personal access token và service credential.
- Local account và emergency login.
- Password reset, MFA reset và recovery method.
- Impersonation, delegation và token exchange.
- Anonymous/guest access.
- Device enrollment và trust bypass.

Loại bỏ mechanism không còn consumer hoặc có risk cao sau khi migrate. Không tắt phương thức cuối cùng có thể khôi phục hệ thống; recovery path cần được thiết kế riêng, giới hạn và giám sát.

### 12.1. Authentication fallback

Fallback sang password hoặc local account khi SSO lỗi có thể mở đường bypass. Xác định rõ điều kiện, scope, duration, approval và alert. Không để fallback tự bật khi identity provider unavailable.

### 12.2. Token capability

Giới hạn scope, audience, lifetime và resource. Loại token type không còn dùng; revoke credential cũ; xóa client registration và redirect URI không cần.

## 13. Thu hẹp quyền và feature theo role

Một feature có thể vẫn cần tồn tại nhưng chỉ dành cho một nhóm principal. Giảm feature surface bằng cách giới hạn ai có thể gọi capability.

Nguyên tắc:

- Tách viewer, operator, administrator và security auditor.
- Áp least privilege theo action/resource.
- Giới hạn feature theo tenant, environment và data classification.
- Dùng JIT cho capability đặc quyền.
- Tách quyền enable feature khỏi quyền sử dụng feature.
- Không cấp quyền quản trị chỉ để hỗ trợ một thao tác nhỏ.
- Audit grant, revoke và feature override.
- Rà soát role inheritance và permission combination.

Ẩn feature trên UI không thay thế kiểm tra backend. Mỗi API operation cần enforce authorization độc lập.

## 14. Feature trong cloud và managed service

Cloud platform có thể cung cấp nhiều service và option mặc định. Mỗi service, integration hoặc feature bật thêm có thể tạo endpoint, identity, data path và billing/security responsibility.

Kiểm kê:

- Managed service và API được enable.
- Public endpoint và private endpoint.
- Service account, role và integration connector.
- Logging, analytics, data export và diagnostic feature.
- Serverless trigger, event subscription và webhook.
- Snapshot, backup, replication và sharing option.
- Marketplace extension và third-party integration.
- Management console và API operation.

Loại service không cần, disable API không dùng và thu hẹp permission. Kiểm tra resource dependency trước khi xóa service hoặc tắt API; cloud control plane có thể tự tạo lại capability từ IaC.

## 15. Browser, mobile và client feature

Client có thể chứa capability không cần cho mọi deployment: local file access, deep link, custom URL scheme, browser extension, debug menu, remote inspection, clipboard, camera/microphone, background service hoặc embedded webview.

Kiểm soát:

- Build variant riêng cho production.
- Loại debug menu và test endpoint khỏi release.
- Hạn chế mobile permission theo chức năng.
- Validate deep link và custom scheme.
- Không để webview bật debugging hoặc bridge rộng.
- Tắt extension/plugin không cần.
- Giới hạn local storage và clipboard handling.
- Bảo vệ update channel và version policy.
- Kiểm tra feature flag không bật capability debug từ xa.

Không dựa vào client để enforce authorization; backend phải kiểm tra mọi request và resource.

## 16. Feature flag và product configuration

Feature flag có thể tạo nhiều tổ hợp runtime. Một tổ hợp ít được test có thể mở code path không được bảo vệ đầy đủ.

Quản lý:

- Flag owner và business purpose.
- Default state theo environment.
- Targeting rule theo tenant/user.
- Quyền thay đổi flag.
- TTL và cleanup date.
- Dependency giữa flag.
- Test matrix cho tổ hợp được hỗ trợ.
- Audit và alert.
- Rollback và fallback behavior.

Xóa flag đã kết thúc thử nghiệm cùng dead code và config liên quan. Flag security-sensitive cần approval, reason, expiry và independent audit.

## 17. Kiểm tra tương tác giữa feature

Feature surface không chỉ là tổng các chức năng. Tổ hợp capability có thể tạo đường tấn công mới.

Ví dụ:

- File upload + archive extraction + public download.
- Plugin loader + scripting + service identity rộng.
- Debug mode + production data + verbose logging.
- Custom webhook + unrestricted URL + internal network.
- Admin export + bulk query + weak authorization.
- Legacy auth + password reset + privileged role.
- Remote configuration + feature flag + unauthenticated client.
- User-defined template + filesystem read + shared process.

Lập ma trận feature interaction cho các capability có quyền hoặc data access cao. Đánh giá các edge và toxic combination; giới hạn một trong các capability hoặc tách execution boundary để loại bỏ đường nguy hiểm.

## 18. Deprecation và removal lifecycle

Feature cần lifecycle rõ ràng:

1. **Register:** ghi feature, owner, purpose và consumer.
2. **Classify:** xác định privilege, data và exposure.
3. **Review:** kiểm tra usage, dependency và attack path.
4. **Deprecate:** thông báo và đặt sunset date.
5. **Migrate:** chuyển consumer sang capability thay thế.
6. **Disable:** tắt feature theo giai đoạn.
7. **Verify:** kiểm tra runtime, API, config và dependency.
8. **Remove:** xóa code, module, package, permission và documentation cũ.
9. **Monitor:** theo dõi error, request và feature re-enable.
10. **Close:** cập nhật inventory và evidence.

### 18.1. Disable và remove

Disable là trạng thái tắt có thể đảo ngược. Remove là loại bỏ code/config/dependency khỏi sản phẩm. Một feature flag false chưa đồng nghĩa feature đã bị loại khỏi attack surface nếu endpoint hoặc module vẫn được triển khai.

### 18.2. Compatibility và migration

Xác định consumer, contract, data migration, fallback và thời hạn hỗ trợ. Không remove feature nếu vẫn có consumer hợp lệ mà chưa có phương án chuyển đổi được xác nhận.

### 18.3. Decommission exception

Exception cần owner, business reason, scope, compensating control, expiry và review date. Không để feature deprecated hoặc temporary trở thành capability permanent không owner.

## 19. Verification sau khi giảm feature surface

Sau thay đổi, xác minh:

- Feature không còn được expose qua UI/API/CLI.
- Backend từ chối operation đã retire.
- Module/package không còn được load nếu đã remove.
- Listener/protocol không còn mở.
- Permission và role binding đã được thu hẹp.
- Feature flag không thể bật lại bởi principal không phù hợp.
- IaC/GitOps không tái tạo capability.
- Dependency và secret liên quan đã được xử lý.
- Logs/metrics không còn ghi nhận feature ngoài kế hoạch.
- Test và monitoring không phụ thuộc chức năng đã loại bỏ.
- Rollback chỉ khôi phục phiên bản được phê duyệt.
- Inventory, documentation và SBOM được cập nhật.

Một 404 ở UI không chứng minh capability đã bị loại bỏ. Thử backend/API trực tiếp bằng test principal; kiểm tra route, module, config và runtime state.

## 20. Detection cho feature surface drift

Tín hiệu cần theo dõi:

- Feature flag security-sensitive thay đổi.
- Module/plugin mới được nạp.
- API operation hoặc HTTP method mới xuất hiện.
- Listener/protocol mới được bật.
- Debug/admin endpoint xuất hiện trong production.
- File format hoặc converter mới được cài.
- Package/dependency mới làm tăng capability.
- Role mới có quyền enable hoặc execute feature.
- Cloud service/API được bật ngoài change record.
- Feature đã retired xuất hiện lại sau deploy.
- Config drift giữa instance.
- Unusual use của scripting, export hoặc diagnostic capability.

Kết hợp runtime inventory, configuration audit, API telemetry, package/SBOM scan và change management. Mỗi finding cần owner và SLA theo privilege, exposure và data impact.

## 21. Ưu tiên remediation

| Phát hiện | Tác động tiềm tàng | Hướng xử lý |
|---|---|---|
| Debug/admin feature public | Lộ thông tin hoặc thay đổi hệ thống | Tắt hoặc chuyển sang management plane |
| Scripting không cần thiết | Code execution | Remove hoặc sandbox, least privilege |
| Plugin loader rộng | Load code không tin cậy | Allowlist, signature và isolation |
| Legacy protocol | Parser/authentication yếu | Disable sau khi migrate consumer |
| File format dư thừa | Parser attack surface | Allowlist format và remove converter |
| Feature flag không owner | Bật lại capability ngoài kiểm soát | Assign owner, expiry và audit |
| API operation không dùng | Endpoint cũ hoặc bypass | Deprecate, migrate và remove |
| Identity fallback yếu | Authentication bypass | Loại bỏ hoặc giới hạn recovery |
| Module không được load | Dependency và patch burden | Remove khỏi build/runtime |
| Toxic feature combination | Privilege/data path mở rộng | Tách capability hoặc cắt một cạnh |

Ưu tiên theo exposure, privilege, parser complexity, data sensitivity, dependency và blast radius. Feature có khả năng thực thi code, đọc secret hoặc thay đổi security policy cần ưu tiên cao.

## 22. Kiểm thử giảm feature surface có phạm vi

Kiểm thử cần xác định feature, environment, consumer, role, API và hành động được phép.

Các bước:

1. Đối chiếu inventory với feature flag và runtime module.
2. Xác minh owner và business purpose.
3. Kiểm tra usage evidence theo chu kỳ phù hợp.
4. Xác định direct/indirect consumer và dependency.
5. Thử truy cập feature đã disable bằng test principal.
6. Kiểm tra backend/API trực tiếp, không chỉ UI.
7. Xác minh module/plugin không còn được load nếu đã remove.
8. Kiểm tra listener, protocol và firewall sau thay đổi.
9. Thử role không đủ quyền và role được phép.
10. Kiểm tra feature flag override, TTL và audit.
11. Kiểm tra IaC/GitOps không tái tạo capability.
12. Kiểm tra compatibility và migration consumer.
13. Thử rollback và xác minh version được khôi phục hợp lệ.
14. Theo dõi error, request và support ticket.
15. Cập nhật SBOM, inventory và documentation.

Dùng test identity, staging và fixture phù hợp. Không tắt capability production ngoài change window được duyệt.

### 22.1. Negative test

Chứng minh capability không còn được sử dụng: request đến endpoint đã retire phải bị từ chối; principal không đủ quyền không thể bật flag; plugin không nằm trong allowlist không được load; protocol đã tắt không còn listener.

### 22.2. Regression test

Kiểm tra các business flow còn được hỗ trợ, integration, monitoring, recovery và admin operation. Đảm bảo việc giảm feature không làm mất kiểm soát thiết yếu hoặc phá vỡ consumer hợp lệ.

## 23. Attack path thường gặp

| Điểm bắt đầu | Điều kiện yếu | Đường tác động |
|---|---|---|
| Feature flag console | Quyền bật flag quá rộng | Bật lại debug/admin capability |
| Plugin upload | Loader không verify publisher | Thực thi code ngoài allowlist |
| File import | Hỗ trợ format/parser dư thừa | Khai thác parser cũ |
| Legacy protocol | Listener còn mở | Truy cập qua giao thức yếu |
| Admin API | UI ẩn nhưng backend còn | Gọi trực tiếp operation nhạy cảm |
| Dynamic script | Shared process và quyền rộng | Đọc secret hoặc truy cập network |
| Cloud integration | Service/API cũ còn enable | Tạo thêm identity và endpoint |
| Feature interaction | Nhiều capability kết hợp | Mở đường từ input đến privileged action |
| Config override | Client có thể thay config | Bật capability không được phê duyệt |
| Runtime plugin | Writable path và auto-load | Nạp module ngoài release |

## 24. Ví dụ feature inventory

Ví dụ YAML dưới đây mô tả một capability scripting đang được review. Các giá trị chỉ minh họa.

~~~yaml
feature:
  id: custom-report-script
  name: Custom report scripting
  owner_team: analytics-platform
  business_owner: reporting
  purpose: allow approved report customization
  lifecycle:
    state: restricted
    review_date: "2027-02-01"
    expiry_date: "2027-06-30"

  exposure:
    entry_points:
      - admin-report-api
    environments:
      - production
    allowed_roles:
      - report-author

  capabilities:
    filesystem: denied
    network: denied
    secret_access: denied
    execution_timeout_seconds: 5
    memory_limit_mb: 64

  dependencies:
    - approved-expression-runtime

  controls:
    sandbox: required
    code_review: required
    execution_audit: required
    feature_flag_owner: analytics-platform

  consumers:
    - report-template-a
    - report-template-b

  removal:
    unused_consumer_review: required
    rollback_plan: required
~~~

Inventory phải phản ánh effective behavior và consumer thực tế. Nếu feature được tắt nhưng runtime vẫn load scripting engine, cần đánh giá module đó còn mở attack surface hay không.

## 25. Ví dụ feature reduction plan

~~~yaml
feature_reduction:
  change_id: CHG-EXAMPLE-318
  feature_id: legacy-xml-import
  owner: integration-platform
  approver: service-owner

  assessment:
    usage_window_days: 180
    consumer_count: 0
    owner_confirmation: approved
    replacement: json-import-v2
    dependencies_reviewed: true

  stages:
    - name: announce
      action: notify_consumers
    - name: disable
      action: disable_feature_flag
    - name: observe
      action: monitor_rejected_requests
      duration_hours: 72
    - name: remove
      action: remove_parser_and_route
    - name: cleanup
      action: remove_dependency_and_config

  verification:
    backend_operation_denied: true
    parser_not_loaded: true
    dependency_removed: true
    inventory_updated: true

  rollback:
    owner: integration-platform
    trigger: confirmed_critical_consumer
    action: restore_approved_release
~~~

Thời gian quan sát, điều kiện consumer và rollback phải phù hợp hệ thống thực tế. Không xóa dependency trước khi xác nhận không còn code path hoặc data migration sử dụng nó.

## 26. Checklist Reduce feature surface

- [ ] Đã kiểm kê feature, module, plugin, protocol, API operation và config toggle.
- [ ] Mỗi feature có owner, purpose và consumer.
- [ ] Đã xác minh usage theo chu kỳ nghiệp vụ.
- [ ] Đã kiểm tra direct và indirect consumer.
- [ ] Đã đánh giá exposure, privilege, data và dependency.
- [ ] Feature không cần được tắt hoặc remove theo plan.
- [ ] Secure default và default-deny được áp dụng.
- [ ] Feature flag có owner, audit và expiry.
- [ ] UI visibility không được dùng thay backend authorization.
- [ ] Module/dependency không cần đã được remove khỏi build/runtime.
- [ ] Protocol và listener dư thừa đã được tắt ở mọi lớp.
- [ ] File format/parser chỉ hỗ trợ loại cần thiết.
- [ ] Scripting/plugin được sandbox và allowlist khi cần.
- [ ] Authentication fallback và legacy identity được rà soát.
- [ ] Role và permission chỉ cấp capability cần thiết.
- [ ] Toxic feature combination đã được phân tích.
- [ ] IaC/GitOps không tái tạo capability đã retire.
- [ ] Consumer migration và deprecation communication hoàn tất.
- [ ] Negative test chứng minh feature đã bị chặn.
- [ ] Regression test xác minh business flow còn hỗ trợ.
- [ ] SBOM, inventory, documentation và monitoring được cập nhật.
- [ ] Có rollback, owner và evidence cho thay đổi.

## Kết luận

Feature surface mở rộng khi hệ thống cung cấp nhiều capability, module, protocol, parser, endpoint và tùy chọn hơn nhu cầu thực tế. Giảm bề mặt cần bắt đầu từ inventory và usage evidence, xác định owner/consumer, phân tích dependency và toxic combination, áp dụng secure defaults, least privilege và default-deny, sau đó deprecate, disable, remove và verify theo giai đoạn. Feature flag không thay thế authorization; ẩn UI không loại bỏ backend capability; và tắt một module không đủ nếu listener hoặc dependency vẫn tồn tại. Khi mỗi feature có purpose, owner, permission và lifecycle rõ ràng, tổ chức có thể giảm code path cần bảo vệ, hạn chế khả năng bị lạm dụng và làm cho hệ thống dễ kiểm thử, giám sát hơn.

