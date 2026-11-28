# Runtime override: kiểm kê và bảo vệ bề mặt ghi đè cấu hình khi ứng dụng đang chạy

**Runtime override** là cơ chế thay đổi một giá trị cấu hình hoặc hành vi của ứng dụng trong lúc chương trình đang hoạt động, thường không cần build lại hay triển khai lại toàn bộ ứng dụng. Override có thể được thực hiện qua biến môi trường, tham số dòng lệnh, file cấu hình được reload, API quản trị, console vận hành, feature flag, dynamic configuration service, database setting, Kubernetes ConfigMap/Secret, service mesh hoặc công cụ điều phối.

Trong quản lý bề mặt tấn công, **runtime override surface** gồm mọi giao diện, identity, nguồn dữ liệu, đường phân phối và cơ chế precedence có thể thay đổi trạng thái hiệu lực của ứng dụng sau khi khởi động. Một override có thể đổi endpoint, tắt xác minh TLS, nới rate limit, bật debug, thay logging destination, thay routing, bật chức năng chưa được duyệt hoặc thay chính sách xử lý dữ liệu. Vì vậy, quyền override có thể tương đương quyền điều khiển hành vi production và cần được quản lý như quyền quản trị nhạy cảm.

Runtime override hữu ích khi cần điều chỉnh timeout, giới hạn tải, bật kill switch hoặc khắc phục sự cố nhanh. Rủi ro xuất hiện khi nguồn override không được xác thực, người thay đổi có quyền quá rộng, giá trị không được validate, precedence không rõ, trạng thái tồn tại lâu hơn dự kiến hoặc không có audit. Một giá trị an toàn trong file cấu hình ban đầu không bảo đảm ứng dụng vẫn an toàn nếu một nguồn runtime khác có thể ghi đè nó.

## 1. Runtime override trong bề mặt tấn công cấu hình

Ứng dụng thường nhận cấu hình từ nhiều nguồn. Một số giá trị được đóng gói cùng binary hoặc container image; một số được truyền qua environment variable; một số đến từ command line, config file, remote configuration service, feature flag hoặc API quản trị. Runtime override cho phép thay một phần cấu hình đang có hiệu lực trong quá trình vận hành.

Các ví dụ phổ biến:

- Operator thay `LOG_LEVEL` từ `INFO` sang `DEBUG` để điều tra sự cố.
- Admin thay timeout, retry count hoặc concurrency limit mà không restart service.
- Feature flag bật một luồng xử lý mới cho một nhóm tenant.
- API quản trị chuyển một integration sang chế độ tạm dừng.
- Kubernetes ConfigMap được cập nhật và workload reload giá trị mới.
- Service mesh thay routing weight hoặc circuit breaker.
- Một job vận hành thay destination của exporter hoặc endpoint của connector.
- Emergency override tắt một chức năng đang gây lỗi để giảm tác động incident.

Các thay đổi này có thể tác động đến bảo mật, tính sẵn sàng, tính toàn vẹn và quyền riêng tư. Ví dụ, tăng timeout quá mức có thể làm cạn worker; bật debug có thể ghi token; đổi URL có thể tạo SSRF hoặc chuyển dữ liệu đến host ngoài; tắt certificate verification có thể làm suy yếu xác thực peer; thay tenant filter có thể gây truy cập chéo dữ liệu.

### 1.1. Phân biệt runtime override với cấu hình khởi động

| Cơ chế | Thời điểm áp dụng | Đặc điểm bảo mật |
|---|---|---|
| Build-time configuration | Khi build artifact | Giá trị có thể bị đóng gói trong binary/image; cần kiểm soát build provenance |
| Startup configuration | Khi process khởi động | Environment, command line, mounted file hoặc bootstrap config có thể quyết định trạng thái ban đầu |
| Runtime override | Khi process đang chạy | Cần xác thực actor, validate giá trị, audit, expiry và rollback |
| Dynamic policy/feature flag | Khi evaluator nhận context | Cần bảo vệ context, rule, cache và authorization phía backend |
| Emergency override | Khi xử lý incident | Cần break-glass, giới hạn thời gian, cảnh báo và hậu kiểm |

Một số nền tảng dùng thuật ngữ runtime configuration cho cả giá trị được tải lúc khởi động lẫn giá trị được thay đổi khi đang chạy. Khi kiểm kê, hãy ghi nhận hành vi thực tế: process có reload không, thay đổi có áp dụng ngay không, có restart không, và giá trị được lưu ở đâu.

### 1.2. Runtime override không phải authorization

Override có thể quyết định một tính năng có được bật, một route có được nhận traffic hoặc một giới hạn vận hành được đặt ở mức nào. Nó không nên thay thế xác thực và authorization của từng request. Ẩn chức năng trên UI, tắt một nút hoặc bật flag cho một tenant không đủ để bảo vệ API. Backend vẫn phải xác thực principal, kiểm tra role, tenant, object ownership và policy tại điểm truy cập dữ liệu.

## 2. Các nguồn runtime override

Một inventory đầy đủ cần tìm tất cả nguồn có thể ghi đè giá trị, kể cả nguồn chỉ dùng trong incident hoặc chỉ được truy cập bởi platform team.

| Nguồn override | Cách hoạt động | Điểm cần kiểm soát |
|---|---|---|
| Environment variable | Giá trị được inject vào process/container | Ai sửa deployment spec, secret/env và restart workload? |
| Command-line argument | Tham số được truyền khi khởi chạy | Ai điều khiển command, argument và process supervisor? |
| Reloadable config file | File được theo dõi hoặc reload định kỳ | ACL, atomic write, symlink, parser và file provenance |
| Admin API/console | Operator gọi API hoặc UI để đổi giá trị | Authentication, RBAC, approval, validation và audit |
| Remote configuration service | Client polling/streaming cấu hình | Identity hai đầu, profile scope, cache và integrity |
| Feature flag | Rule đánh giá theo user/tenant/context | Context trust, permission và fallback |
| Database setting | Giá trị được đọc từ bảng/config store | Database ACL, transaction, tenant scope và audit |
| Orchestrator setting | ConfigMap, Secret, workload annotation, service mesh | Cluster RBAC, admission policy và rollout |
| Runtime management interface | JMX, actuator, debug endpoint hoặc control socket | Network exposure, authentication và operation scope |
| Automation/ChatOps | Bot hoặc incident workflow thực hiện thay đổi | Actor attribution, token scope, replay và approval |
| Local operator tool | CLI hoặc script kết nối process/host | OS identity, sudo/admin, socket ACL và command logging |

### 2.1. Nguồn trực tiếp và nguồn gián tiếp

Nguồn trực tiếp ghi giá trị vào ứng dụng hoặc config store. Nguồn gián tiếp thay đổi một thành phần khác mà ứng dụng đọc, ví dụ sửa ConfigMap, secret reference, database row, service discovery record hoặc feature flag. Một operator có thể không có quyền gọi admin API nhưng vẫn có thể thay deployment environment variable hoặc chỉnh ConfigMap; do đó cần kiểm soát cả đường quản trị của nền tảng.

### 2.2. Override do người dùng và override do hệ thống

Người dùng cuối có thể chọn tùy chọn cá nhân, trong khi operator có thể thay setting toàn service. Cần phân biệt preference không nhạy cảm với operational/security setting. User preference không được ghi đè TLS, authentication, tenant isolation, audit, encryption hoặc policy bắt buộc. Cùng một key không nên được dùng cho cả tùy chọn UI và kiểm soát bảo mật.

## 3. Kiến trúc và trust boundary

Một runtime override flow thường gồm actor hoặc automation tạo yêu cầu, control plane xác thực và kiểm tra quyền, validator xác minh giá trị, config store ghi revision mới, distribution channel thông báo cho client, client xác minh rồi áp dụng và audit ghi lại kết quả.

```mermaid
flowchart LR
    A[Operator / automation] --> B[Authenticated control plane]
    B --> C[RBAC and approval policy]
    C --> D[Schema and value validation]
    D --> E[Versioned override store]
    E --> F[Signed / authenticated distribution]
    F --> G[Runtime client]
    G --> H[Atomic apply and health check]
    H --> I[Effective configuration state]
    B --> J[Audit and alerting]
    E --> J
    G --> J
```

Các trust boundary cần xác định:

- Từ operator, user hoặc bot đến control plane.
- Từ control plane đến config store và audit system.
- Từ config store đến message bus, webhook, CDN hoặc polling endpoint.
- Từ distribution channel đến runtime client.
- Từ runtime process đến filesystem, network, database và secret manager.
- Từ tenant/user context đến rule evaluator.
- Từ emergency workflow đến production workload.

Không để một credential duy nhất vừa tạo override, phê duyệt, xóa audit và truy cập mọi runtime. Tách quyền sửa, approve, publish và quản trị identity. Runtime client chỉ cần đọc cấu hình thuộc application/environment/tenant của nó; không cần quyền sửa control plane.

## 4. Kiểm kê runtime override surface

Inventory cần liên kết từng override key với ứng dụng, owner, nguồn có thẩm quyền, giá trị mặc định, phạm vi áp dụng và tác động nếu thay đổi. Một key có thể bị ghi đè bởi nhiều nguồn; ghi nhận thứ tự precedence và đường thay đổi của từng nguồn.

| Nhóm | Trường cần ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Định danh | Override ID, key, application, component | Giá trị nào có thể thay đổi khi chạy? |
| Mục đích | Business purpose, operational purpose, security impact | Vì sao cần override? |
| Owner | Service owner, platform owner, approver | Ai chịu trách nhiệm? |
| Source | Env, CLI, file, API, flag, database, orchestrator | Nguồn nào có thể ghi? |
| Precedence | Source priority, merge/replace semantics | Nếu có nhiều nguồn, giá trị nào thắng? |
| Scope | Process, instance, service, region, tenant, user | Thay đổi ảnh hưởng ai? |
| Type/schema | Type, enum, range, format, validation | Giá trị hợp lệ là gì? |
| Default | Startup default, fallback, last-known-good | Khi lỗi thì dùng giá trị nào? |
| Permission | Read, write, approve, publish, reset | Principal nào được làm gì? |
| Distribution | Poll, stream, file watch, event, restart | Giá trị đến runtime bằng cách nào? |
| Persistence | Memory, file, database, remote store | Giá trị tồn tại sau restart không? |
| Expiry | TTL, start/end time, auto-revert | Khi nào override tự hết hiệu lực? |
| Audit | Actor, before/after, reason, request ID | Có thể truy vết thay đổi không? |
| Validation | Schema, policy, compatibility, health check | Có kiểm tra trước và sau apply không? |
| Recovery | Previous revision, rollback, reset path | Có thể quay lại trạng thái an toàn không? |

### 4.1. Nguồn phát hiện

Kết hợp application config schema, code search, environment manifest, deployment pipeline, Kubernetes ConfigMap/Secret và RBAC, admin API, remote config provider, feature flag inventory, service mesh config, database config table, process supervisor, management endpoint, secret manager và audit log. Đối chiếu cấu hình mong muốn với effective configuration mà process đang dùng.

Không chỉ tìm key có tên `override`. Các giá trị có thể nằm trong `debug`, `maintenance`, `endpoint`, `allow_insecure`, `auth_mode`, `rate_limit`, `tenant_filter`, `log_level`, `routing_weight` hoặc `feature_enabled`. Tìm cả quyền ghi gián tiếp như sửa deployment, restart process hoặc cập nhật config store.

## 5. Precedence và nguồn sự thật

Ứng dụng có thể kết hợp nhiều nguồn cấu hình. Nếu thứ tự ưu tiên không được tài liệu hóa, operator có thể sửa một nơi nhưng process vẫn dùng giá trị khác. Kẻ tấn công có thể lợi dụng nguồn ưu tiên cao hơn để ghi đè một baseline an toàn.

Ví dụ về precedence có thể là:

1. Security policy bắt buộc do platform enforce.
2. Runtime override đã xác thực và được phê duyệt.
3. Remote application configuration.
4. Mounted configuration file.
5. Environment variable.
6. Command-line argument hoặc startup default, tùy thiết kế cụ thể.
7. Default được đóng gói trong code.

Thứ tự trên chỉ là ví dụ; từng ứng dụng phải định nghĩa rõ thứ tự thực tế. Command line thường được ưu tiên hơn file trong một số framework, nhưng điều đó không phổ quát. Environment variable có thể được inject trước khi process khởi động và không tự cập nhật trong process đang chạy.

Các nguyên tắc:

- Chỉ định source of truth cho từng key.
- Tài liệu hóa precedence, merge semantics và behavior khi field bị thiếu.
- Tách security invariant khỏi override thông thường; không cho nguồn ít tin cậy ghi đè policy bắt buộc.
- Expose effective value, source và revision cho operator có quyền, nhưng không lộ secret.
- Cảnh báo khi effective value khác desired value hoặc nguồn không nằm trong allowlist.
- Hạn chế số nơi có thể ghi cùng một key.
- Dùng typed config thay cho việc ghép chuỗi từ nhiều nguồn.
- Không để user request parameter hoặc client context ghi đè operational/security config.

### 5.1. Merge và replace

Một override có thể thay toàn bộ object hoặc chỉ cập nhật một field. Merge không rõ semantics có thể để lại giá trị cũ, tạo cấu hình nửa cũ nửa mới hoặc khiến field bị xóa không thực sự được reset. Quy định rõ patch semantics, null/delete behavior, defaulting và version compatibility. Với cấu hình nhạy cảm, ưu tiên một snapshot nhất quán đã được validate.

### 5.2. Effective configuration

Effective configuration là tập giá trị cuối cùng mà process sử dụng sau khi kết hợp mọi nguồn, default và override. Cần quan sát được key nào đến từ source nào, revision nào và thời điểm áp dụng. Chỉ hiển thị config trong control plane không đủ nếu process có local override hoặc cache riêng.

## 6. Phân loại override theo mức độ nhạy cảm

Không phải mọi runtime setting có cùng tác động. Phân loại theo chức năng, dữ liệu và khả năng làm suy yếu kiểm soát.

| Mức/nhóm | Ví dụ | Kiểm soát phù hợp |
|---|---|---|
| Presentation | Theme, locale, UI layout | User-scoped preference, validation cơ bản |
| Performance | Timeout, pool size, cache TTL | Range limit, owner và health monitoring |
| Availability | Maintenance, retry, circuit breaker | Approval theo impact, expiry và rollback |
| Connectivity | API endpoint, proxy, DNS target | Destination allowlist, TLS validation và approval |
| Data handling | Export, retention, redaction, routing | Data owner approval, audit và policy validation |
| Identity/security | Auth mode, TLS verify, MFA, authorization | Protected policy, dual control và không cho override yếu hơn baseline |
| Tenant/entitlement | Tenant mapping, plan, feature access | Server-side authorization và verified context |
| Debug/diagnostic | Debug endpoint, verbose log, profiler | Time-bound, redaction, restricted access và auto-disable |
| Emergency | Kill switch, degraded mode | Break-glass, alert tức thì, hậu kiểm và auto-revert |

Các key có thể tắt xác thực, encryption, audit, input validation, tenant isolation hoặc security monitoring cần được khóa hoặc bảo vệ bằng policy riêng. Không coi mọi key là một trường cấu hình bình thường chỉ vì cùng được lưu trong một config store.

## 7. Authentication và authorization cho thao tác override

Mọi thay đổi runtime cần gắn với principal đã xác minh. Control plane phải kiểm tra cả danh tính người yêu cầu lẫn quyền đối với key, application, environment và scope cụ thể.

Các nguyên tắc:

- Dùng SSO/MFA cho operator và admin; ưu tiên MFA chống phishing cho quyền cao.
- Tách viewer, requester, editor, approver, publisher và administrator.
- Giới hạn quyền theo application, environment, region, tenant và loại key.
- Service identity chỉ được sửa những key và scope cần cho automation.
- Không dùng API token chung giữa nhiều team hoặc workflow.
- Dùng token ngắn hạn/OIDC federation khi có thể; lưu credential trong secret manager.
- Yêu cầu approval độc lập cho thay đổi security-sensitive hoặc phạm vi lớn.
- Ghi actor gốc khi thay đổi được thực hiện qua bot, pipeline hoặc ChatOps.
- Thu hồi session/token khi nhân sự hoặc service ngừng hoạt động.
- Kiểm tra authorization ở server cho mỗi request, không chỉ ẩn nút trong UI.

### 7.1. Tách quyền theo action

Đọc effective config, đề xuất thay đổi, publish, approve, reset, rollback và sửa policy là các hành động khác nhau. Người chỉ được xem trạng thái không nên có quyền gọi write API. Người tạo override không nên tự phê duyệt thay đổi nhạy cảm nếu policy yêu cầu separation of duties. Người có quyền sửa value không mặc nhiên có quyền thay expiry, scope hoặc audit policy.

### 7.2. Authorization theo scope

Một override có thể áp dụng cho một instance, một service, một region, một tenant hoặc toàn organization. Quyền phải gắn với đúng scope. Không dùng tên environment hoặc tenant do client tự gửi làm bằng chứng. Server cần ánh xạ principal sang resource được phép và kiểm tra object-level authorization.

## 8. Validation và giới hạn giá trị

Runtime override là input có thể thay đổi hành vi hệ thống. Cần validate cả kiểu dữ liệu lẫn ý nghĩa bảo mật trước khi lưu và trước khi áp dụng.

Kiểm soát nên có:

- Schema/type rõ ràng: boolean, integer, duration, enum, URI, list hoặc structured object.
- Min/max, length, count, precision và allowed values.
- Allowlist cho hostname, scheme, port, path, topic và resource identifier.
- Kiểm tra quan hệ giữa các field, ví dụ timeout tổng phải lớn hơn timeout connect.
- Từ chối field không biết hoặc field chỉ dành cho platform policy.
- Từ chối duplicate key và cấu trúc mơ hồ.
- Giới hạn kích thước payload, nesting depth và số rule.
- Kiểm tra compatibility với version ứng dụng đang chạy.
- Chạy policy validation cho security-sensitive field.
- Không thực thi expression, shell command hoặc code tùy ý từ override.

### 8.1. Endpoint và URL override

Nếu override cho phép thay URL hoặc hostname, có thể tạo SSRF, data exfiltration hoặc kết nối đến dịch vụ nội bộ. Parse URL bằng thư viện chuẩn; allowlist scheme/host/port; kiểm tra DNS resolution, IP range và redirect; giới hạn egress ở network layer. Không chỉ chặn một vài hostname nguy hiểm vì DNS rebinding hoặc redirect có thể đổi đích sau kiểm tra.

### 8.2. Path và file override

Giá trị path có thể dẫn đến đọc/ghi file ngoài vùng dự kiến hoặc thay đổi log/config. Chuẩn hóa path sau decode, kiểm tra containment trong root được cấp, xử lý symlink và race condition, dùng identity filesystem tối thiểu. Tránh ghép path do user/operator nhập trực tiếp vào command hoặc file operation.

### 8.3. Numeric và resource override

Giá trị timeout, retry, concurrency, batch size, memory limit hoặc queue depth cần giới hạn. Giá trị quá lớn có thể gây cạn tài nguyên; giá trị quá nhỏ có thể làm lỗi dây chuyền. Kiểm tra range, tổng tải dự kiến và tương tác giữa các field, không chỉ validate từng con số độc lập.

## 9. Security invariant và khóa cấu hình bắt buộc

Một số thuộc tính phải luôn được giữ bất kể runtime override. Ví dụ: TLS peer verification, authentication, authorization, audit integrity, tenant isolation, encryption requirement và giới hạn quyền của service identity.

Có thể thực thi invariant bằng:

- Policy engine độc lập với config store thông thường.
- Field được đánh dấu immutable hoặc platform-managed.
- Admission policy chặn cấu hình làm suy yếu baseline.
- Server-side authorization không phụ thuộc flag/override từ client.
- Validation bắt buộc trước khi publish và trước khi apply.
- Runtime assertion/health check phát hiện giá trị vi phạm.
- Alert và auto-revert khi invariant bị vi phạm, nếu hành động tự động đã được kiểm thử.

Không cho một operator override `tls.verify=false`, `auth.required=false` hoặc `audit.enabled=false` chỉ bằng quyền editor thông thường. Nếu có nhu cầu exception hợp lệ, phải có quy trình bảo mật riêng, thời hạn ngắn, approval độc lập, phạm vi tối thiểu và bằng chứng bù trừ. Với một số kiểm soát, không nên cho phép exception runtime.

## 10. Distribution, authenticity và integrity

Sau khi override được chấp nhận, giá trị phải đến đúng runtime client. Cần xác minh nguồn phát hành, revision, integrity và phạm vi recipient.

Các kiểm soát:

- Dùng TLS với certificate/hostname validation cho control plane và distribution.
- Xác thực client và authorize theo application/environment/tenant.
- Gắn revision ID, timestamp và actor với từng thay đổi.
- Dùng signed config/manifest hoặc integrity mechanism khi cần end-to-end trust.
- Xác minh signature bằng trust anchor được bootstrap độc lập.
- Không dùng hash không xác thực làm bằng chứng nguồn nếu attacker có thể thay cả payload và hash.
- Chống replay bằng revision tăng đơn điệu, expiry, nonce hoặc event ID.
- Không phân phối response private qua cache/CDN dùng chung giữa tenant.
- Xác minh config snapshot sau khi tải và trước khi apply.
- Ghi nhận runtime instance đã nhận và áp dụng revision nào.

TLS bảo vệ kênh nhưng không chứng minh config store hoặc publisher không bị chiếm. Chữ ký giúp xác minh nguồn và integrity nếu signing key được bảo vệ; nó không chứng minh nội dung đúng nghiệp vụ. Policy validation vẫn cần thiết.

## 11. Atomic apply, reload và concurrency

Một thay đổi cấu hình nhiều field cần được áp dụng nhất quán. Nếu process cập nhật từng field khi request đang chạy, có thể xuất hiện trạng thái nửa cũ nửa mới. Nếu hai operator sửa cùng lúc, thay đổi của người này có thể ghi đè thay đổi của người kia.

Nguyên tắc:

- Parse và validate toàn bộ snapshot trước khi thay trạng thái hiệu lực.
- Áp dụng atomically hoặc theo transaction/config generation phù hợp.
- Dùng revision, ETag hoặc optimistic concurrency để tránh lost update.
- Kiểm tra dependency giữa field và tương thích với phiên bản runtime.
- Giữ last-known-good config nếu bản mới không hợp lệ và policy cho phép.
- Health check sau apply; nếu không đạt, rollback theo quy tắc đã định.
- Ghi trạng thái `received`, `validated`, `applied`, `rejected` hoặc `rolled_back`.
- Không báo thành công chỉ vì control plane đã lưu giá trị; cần biết runtime đã áp dụng chưa.

### 11.1. TOCTOU và kiểm tra lại lúc apply

TOCTOU xảy ra khi giá trị được validate nhưng bị thay đổi trước lúc runtime sử dụng. Gắn validation result với immutable revision/digest và buộc client apply đúng revision đó. Không kiểm tra một file path rồi mở lại path có thể bị thay thế; không xác minh một object rồi đọc object key đã bị ghi đè. Nếu config thay đổi sau approval, yêu cầu validation/approval lại theo policy.

### 11.2. Đồng bộ nhiều instance

Một service có thể có nhiều replica nhận override ở thời điểm khác nhau. Cần theo dõi revision trên từng instance, xác định rollout strategy và ngưỡng lệch cho phép. Với thay đổi ảnh hưởng schema hoặc protocol, dùng staged rollout và backward compatibility. Không coi config store đã cập nhật là mọi instance đã đồng bộ.

## 12. Expiry, TTL và override tạm thời

Override tạm thời thường được tạo để xử lý incident hoặc thử nghiệm. Nếu không có expiry, nó có thể trở thành cấu hình vĩnh viễn không qua review định kỳ.

Mỗi override nên có:

- Người yêu cầu và owner chịu trách nhiệm.
- Lý do, ticket/incident/change reference.
- Thời điểm bắt đầu và thời điểm hết hạn.
- Scope và danh sách runtime/tenant bị ảnh hưởng.
- Giá trị trước đó hoặc revision dùng để khôi phục.
- Điều kiện gia hạn và người phê duyệt.
- Cảnh báo trước khi hết hạn và khi auto-revert thất bại.

TTL cần được enforce ở control plane hoặc runtime, không chỉ là metadata. Nếu hệ thống không thể tự revert an toàn, phải tạo reminder/escalation và có owner xác nhận. Không kéo dài expiry vô hạn bằng thao tác tự động không cần review.

### 12.1. Hết hạn khi client offline

Client offline có thể không nhận thông báo hết hạn. Khi reconnect, nó cần kiểm tra revision và expiry trước khi dùng cached override. Nếu không xác minh được trạng thái, áp dụng fallback đã định nghĩa theo loại key; không dùng override cũ vô thời hạn.

### 12.2. Override theo cohort hoặc tenant

Nếu override chỉ áp dụng cho nhóm người dùng, xác định key phân nhóm ổn định và nguồn context đáng tin. Không để client tự khai báo tenant/role để nhận giá trị đặc quyền. Với dữ liệu hoặc schema dùng chung, cân nhắc rollout theo tenant để tránh các request trong cùng tenant dùng trạng thái không tương thích.

## 13. Fallback, fail-open và fail-closed

Khi control plane mất kết nối, config không hợp lệ hoặc cache hết hạn, runtime phải có hành vi dự phòng rõ ràng. Không có một lựa chọn fail-open/fail-closed phù hợp cho mọi setting.

Ví dụ:

- Với theme hoặc locale, dùng default cục bộ thường ít tác động.
- Với endpoint database, dùng last-known-good đã xác minh hoặc dừng kết nối; không tự chọn URL khác không tin cậy.
- Với TLS/authentication/audit, không hạ cấp kiểm soát để tiếp tục hoạt động.
- Với rate limit hoặc concurrency, dùng giới hạn bảo vệ mặc định để tránh overload.
- Với kill switch cho integration bị lỗi, có thể tạm dừng integration nếu điều đó bảo vệ dữ liệu.
- Với chức năng đọc thiết yếu, fail-closed có thể gây outage; quyết định phải dựa trên threat model và yêu cầu dịch vụ.

Mỗi key quan trọng cần định nghĩa startup behavior, refresh behavior, max stale age, default và lý do fallback. Ghi log revision, nguồn, tuổi cache và trạng thái evaluation; không để fallback diễn ra im lặng.

## 14. Persistence, restart và config drift

Runtime override có thể chỉ nằm trong memory, được lưu trong database/config store hoặc được ghi ngược vào file/manifest. Sau restart, giá trị có thể mất hoặc được nạp lại. Nếu nhiều nguồn lưu khác nhau, trạng thái mong muốn và trạng thái thực tế có thể lệch.

Các câu hỏi cần trả lời:

- Override có tồn tại qua process restart, node replacement hoặc redeploy không?
- Giá trị nào được lưu trong control plane và giá trị nào chỉ ở local memory?
- Config store có backup/versioning và retention không?
- Khi deploy lại, pipeline có ghi đè runtime override không?
- Khi restart, client dùng revision mới nhất hay snapshot local?
- Có thể phát hiện một instance đang dùng giá trị khác baseline không?
- Ai được reset override và khôi phục baseline?

### 14.1. Desired state và effective state

Desired state là cấu hình được khai báo hoặc phê duyệt. Effective state là cấu hình thực tế process đang dùng. Drift xảy ra khi hai trạng thái khác nhau do override, cache, local file, environment hoặc thao tác ngoài quy trình. Cần báo cáo cả hai trạng thái và nguồn tạo drift; không tự động ghi đè mọi drift nếu đó là emergency change đang được xử lý hợp lệ.

### 14.2. Reconciliation

Reconciliation đối chiếu effective state với desired state và quyết định giữ, cảnh báo hoặc khôi phục. Với security invariant, có thể cần tự động chặn hoặc revert thay đổi trái policy. Với operational tuning, cần owner/approval để tránh controller liên tục ghi đè một thay đổi đang điều tra. Reconciliation phải có audit và giới hạn để tránh tạo vòng lặp thay đổi.

## 15. Debug, diagnostic và management endpoint

Debug override có thể bật verbose logging, profiler, heap dump, diagnostic endpoint hoặc remote shell. Những chức năng này hữu ích khi điều tra nhưng có thể làm lộ dữ liệu hoặc tạo đường truy cập quản trị.

Kiểm soát:

- Chỉ bật khi có ticket/incident, owner và expiry ngắn.
- Giới hạn theo instance hoặc nhóm nhỏ thay vì toàn service.
- Redact token, password, cookie, PII và payload nhạy cảm trong log.
- Giới hạn ai được tải heap dump, thread dump hoặc diagnostic bundle.
- Không mở debug endpoint/public actuator ra Internet.
- Dùng authentication mạnh và network restriction cho management endpoint.
- Tắt tự động khi hết hạn và xác minh trạng thái sau khi tắt.
- Ghi audit mọi lần bật/tắt và mọi lần truy cập diagnostic artifact.
- Xóa artifact chẩn đoán theo retention policy.

Không dùng debug mode như một cách khắc phục mặc định. Nếu cần tăng log, ưu tiên log có cấu trúc, chọn component và thời lượng cụ thể, giới hạn payload và có kế hoạch quay lại mức bình thường.

## 16. Runtime override trong container, Kubernetes và cloud

Orchestrator cung cấp nhiều đường thay đổi runtime: sửa Deployment/StatefulSet, ConfigMap, Secret, environment, command/args, annotation, sidecar, service mesh và admission policy. Quyền sửa một object có thể gián tiếp thay đổi process đang chạy.

### 16.1. Environment variable và command/args

Environment variable thường được cố định khi container khởi động; thay ConfigMap/Secret không nhất thiết cập nhật environment của process hiện tại. Command/args có thể được thay qua workload spec và thường cần tạo pod mới. Cần kiểm soát ai có quyền patch workload, đọc Secret, tạo ephemeral container hoặc exec vào pod.

### 16.2. ConfigMap và Secret

ConfigMap phù hợp với cấu hình không bí mật; Secret chứa dữ liệu nhạy cảm và cần encryption at rest, RBAC, audit và secret manager integration khi có. Mounted volume có thể cập nhật theo cơ chế của nền tảng nhưng ứng dụng phải reload; environment variable thường không tự thay đổi trong process đang chạy. Không giả định mọi cách mount có cùng semantics.

### 16.3. Kubernetes RBAC và admission policy

Quyền `patch`/`update` Deployment, ConfigMap, Secret, RoleBinding hoặc MutatingWebhookConfiguration có thể tạo đường override. Tách quyền theo namespace và resource; hạn chế `pods/exec`, `pods/ephemeralcontainers`, Secret read và quyền tạo privileged workload. Admission policy có thể chặn `hostPath`, privileged mode, insecure environment hoặc field làm suy yếu baseline.

### 16.4. Cloud control plane và service mesh

Cloud console/API có thể thay environment, task definition, parameter store, autoscaling, route hoặc secret reference. Service mesh có thể thay traffic split, TLS mode và retry policy. Ghi nhận identity, resource scope và audit từ cloud provider; giới hạn quyền theo project/account/cluster và không cấp admin toàn cục cho operator chỉ cần chỉnh một service.

## 17. Override có thể tạo injection hoặc đường tấn công mới

Runtime override có thể được dùng làm input cho network, filesystem, database, command, template hoặc policy engine. Cần xem giá trị được sử dụng ở đâu và với quyền nào.

Rủi ro thường gặp:

- **SSRF:** override endpoint/URL khiến service fetch metadata hoặc private address.
- **Command injection:** string override được nối vào shell command.
- **Path traversal:** file path override thoát khỏi thư mục được phép.
- **SQL/NoSQL injection:** query/filter động được thay bằng biểu thức không an toàn.
- **TLS downgrade:** override tắt peer verification hoặc chọn protocol yếu.
- **Authorization bypass:** override role/tenant/permission hoặc tắt policy check.
- **Log injection/data exposure:** bật debug hoặc thay log destination.
- **Resource exhaustion:** tăng retry, concurrency, regex complexity hoặc payload limit.
- **Routing abuse:** chuyển traffic đến host hoặc tenant ngoài dự kiến.
- **Secret confusion:** đổi secret reference sang credential khác hoặc mở rộng identity.

Biện pháp là dùng typed field, allowlist, parameterized API, egress control, path containment, secure defaults và policy validation. Không cho override chứa shell fragment hoặc dynamic code. Nếu cần biểu thức, dùng DSL giới hạn với parser an toàn và complexity budget.

## 18. Approval, change management và break-glass

Thay đổi runtime cần tương xứng với mức tác động. Một chỉnh sửa locale có thể không cần approval; thay endpoint thanh toán, TLS, authentication, tenant mapping hoặc export policy cần kiểm soát chặt hơn.

Quy trình tham khảo:

1. Ghi key, giá trị hiện tại, giá trị đề xuất và scope.
2. Ghi lý do, owner, ticket/incident và thời hạn.
3. Chạy schema/policy validation và preview blast radius.
4. Yêu cầu reviewer/approver theo classification.
5. Publish revision bất biến và phân phối đến runtime.
6. Theo dõi instance đã nhận, health check và security telemetry.
7. Xác minh effective state và điều kiện hoàn tất.
8. Tự động revert khi hết hạn hoặc rollback khi health/policy không đạt.
9. Hậu kiểm, đóng ticket và lưu bằng chứng.

### 18.1. Break-glass

Break-glass cho phép thực hiện thay đổi khẩn cấp khi quy trình thường không đáp ứng thời gian incident. Nó cần danh tính mạnh, scope nhỏ, lý do bắt buộc, thời hạn, audit độc lập và hậu kiểm. Có thể dùng dual control hoặc notification ngay lập tức cho thay đổi có tác động lớn. Không dùng break-glass làm tài khoản vận hành hàng ngày.

### 18.2. Preview blast radius

Trước khi publish, hiển thị application, instance, tenant, user cohort, region và dependency bị ảnh hưởng. Nếu không thể tính chính xác, nêu rõ giới hạn và dùng rollout nhỏ. Không chỉ dựa trên tỷ lệ phần trăm; một instance có thể xử lý phần lớn traffic hoặc dữ liệu quan trọng.

## 19. Logging, audit và monitoring

Audit cần trả lời ai thay đổi key nào, từ giá trị nào sang giá trị nào, ở scope nào, qua giao diện nào, vì lý do gì và runtime nào đã áp dụng. Control plane log và runtime log phục vụ hai mục đích khác nhau: một log chứng minh thay đổi được yêu cầu; log kia chứng minh process thực sự nhận và áp dụng.

Thông tin nên ghi nhận:

- Override ID/key, application, environment, tenant và scope.
- Actor/principal, role, authentication context và source channel.
- Before/after value đã redacted, revision và digest.
- Reason, ticket/incident/change reference và approval identity.
- Requested/effective timestamp, expiry và auto-revert status.
- Validation result, policy decision và rejection reason.
- Runtime instance, version và revision đã nhận/áp dụng.
- Health check, error rate và trạng thái rollback.
- Config source/precedence và fallback reason.

Không ghi password, token, private key, cookie hoặc secret value. Với dữ liệu nhạy cảm, lưu reference/version hoặc masked metadata. Bảo vệ audit khỏi principal có quyền override; chuyển log đến hệ thống tập trung với retention, access control và đồng bộ thời gian.

Các cảnh báo hữu ích:

- Security-sensitive key bị thay đổi hoặc policy bị yếu đi.
- Override production được tạo ngoài change window hoặc không có approval.
- Actor/service identity mới hoặc scope quyền tăng đột ngột.
- Destination, TLS mode, authentication mode hoặc tenant mapping thay đổi.
- Debug mode/verbose logging được bật quá thời hạn.
- Override không có expiry hoặc bị gia hạn nhiều lần.
- Instance dùng revision cũ hoặc effective config lệch baseline.
- Nhiều instance nhận giá trị khác nhau ngoài rollout plan.
- Validation failure, rejected update hoặc signature mismatch tăng.
- Auto-revert thất bại hoặc emergency override vẫn còn sau incident.

## 20. Kiểm thử runtime override có phạm vi

Kiểm thử cần xác định application, key, source, actor, environment, instance và tenant thuộc phạm vi. Dùng staging/test service và identity thử nghiệm; không thay đổi security control hoặc endpoint production nếu chưa có phê duyệt rõ ràng.

Các bước xác minh phù hợp:

1. Đối chiếu inventory với mọi nguồn override thực tế và quyền ghi tương ứng.
2. Xác minh precedence bằng test case có nhiều nguồn cùng đặt một key.
3. Kiểm tra user/role không có quyền write không thể gọi admin API hoặc sửa resource gián tiếp.
4. Xác minh quyền theo application/environment/tenant/instance.
5. Thử giá trị sai type, ngoài range, field lạ, duplicate key và payload quá lớn trong môi trường test.
6. Kiểm tra endpoint/path override bằng allowlist và fixture; không gọi target ngoài scope.
7. Xác minh security invariant không thể bị hạ cấp qua runtime override thông thường.
8. Kiểm tra approval, dual control, break-glass và actor attribution.
9. Kiểm tra revision, signature/integrity, replay protection và stale update.
10. Mô phỏng client offline, cache hết hạn, config store lỗi và invalid snapshot.
11. Xác minh atomic apply, concurrent update, health check và rollback.
12. Kiểm tra TTL/expiry, auto-revert và behavior khi instance offline lúc hết hạn.
13. Đối chiếu desired state với effective state và phát hiện drift.
14. Xác minh audit before/after, redaction, alert và runtime acknowledgment.
15. Kiểm tra Kubernetes/cloud permissions có thể thay override gián tiếp.

Không thử tắt MFA/TLS/audit trên production để chứng minh policy. Dùng key test hoặc policy simulation. Không đưa URL metadata/private network vào fetcher production; kiểm tra SSRF bằng fixture và môi trường lab. Mọi override thử nghiệm cần có owner, expiry và kế hoạch reset.

## 21. Attack path thường gặp

| Điểm bắt đầu | Điều kiện yếu | Đường tác động có thể xảy ra |
|---|---|---|
| Operator token bị lộ | Token có quyền sửa mọi key | Attacker đổi endpoint/debug/auth setting → lộ dữ liệu hoặc gián đoạn |
| Environment variable bị sửa | Quyền deploy rộng hoặc manifest không được review | Process khởi động với cấu hình yếu hoặc endpoint giả |
| Admin API không kiểm tra scope | Chỉ ẩn nút UI, không enforce server-side | User sửa config của service/tenant khác |
| Precedence không rõ | Nguồn ít tin cậy được ưu tiên cao | Override cũ hoặc độc hại thắng secure baseline |
| Runtime file reload không an toàn | ACL/symlink/atomic write yếu | File bị thay giữa validation và load |
| Dynamic config cache không expiry | Client giữ giá trị cũ sau revoke | Security setting yếu tiếp tục hiệu lực |
| Feature flag dùng thay authorization | Backend không kiểm tra quyền | Gọi API trực tiếp vượt UI gate |
| Debug override không hết hạn | Không có TTL/alert | Lộ token, PII hoặc diagnostic endpoint kéo dài |
| Config URL không allowlist | Service fetch URL tùy ý | SSRF hoặc gửi dữ liệu đến host ngoài |
| Kubernetes ConfigMap/Deployment có RBAC rộng | Operator/bot patch workload | Thay env/command và hành vi process |
| Audit nằm cùng quyền với config store | Actor có thể xóa dấu vết | Khó điều tra thay đổi trái phép |
| Approval không gắn revision | Giá trị bị thay sau approve | Runtime áp dụng nội dung khác nội dung được duyệt |

## 22. Ưu tiên phát hiện và hướng xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Không có inventory nguồn override | Không biết ai có thể thay hành vi runtime | Lập bản đồ key, source, scope, owner và writer identity |
| Nhiều nguồn ghi cùng key không có precedence | Giá trị hiệu lực khó dự đoán | Chỉ định source of truth và expose effective config |
| User preference có thể ghi đè security setting | Bypass kiểm soát bắt buộc | Tách key và enforce security invariant ở backend |
| Admin API thiếu object-level authorization | Thay config service/tenant khác | Server-side RBAC/ABAC và scope theo resource |
| Override không có TTL | Exception tồn tại lâu dài | Enforce expiry, auto-revert và escalation |
| Endpoint override cho phép host tùy ý | SSRF hoặc data exfiltration | Allowlist, DNS/redirect validation và egress restriction |
| Debug mode ghi dữ liệu nhạy cảm | Token/PII xuất hiện trong log | Redaction, scope nhỏ, expiry và alert |
| Runtime apply không atomic | Trạng thái nửa cũ nửa mới | Snapshot validation, atomic swap và health check |
| Không xác minh revision/integrity | Replay hoặc config tampering | Signed revision, anti-replay và immutable history |
| Config cache không có max age | Giá trị đã thu hồi vẫn hoạt động | TTL, stale limit, refresh và revoke path |
| Deployment RBAC cho phép sửa mọi ConfigMap/Secret | Override gián tiếp vượt phạm vi | Namespace/resource-scoped RBAC và admission policy |
| Audit không ghi runtime acknowledgment | Không biết instance đã áp dụng gì | Ghi revision theo instance và đối chiếu effective state |

Ưu tiên cao với override có thể ảnh hưởng authentication, TLS, authorization, tenant mapping, secret reference, data export, network destination, audit hoặc deployment control. Override phạm vi toàn service/organization có blast radius lớn hơn override một instance, nhưng instance đặc biệt quan trọng vẫn cần đánh giá theo vai trò và traffic.

## 23. Ví dụ inventory runtime override

Ví dụ YAML sau mô tả một override điều chỉnh timeout của dịch vụ. Các giá trị chỉ minh họa cấu trúc inventory.

```yaml
runtime_override:
  id: orders-api-request-timeout
  application: orders-api
  environment: production
  key: request.timeout_ms
  purpose: temporary-latency-mitigation
  classification:
    category: performance
    security_impact: low
    blast_radius: service
  source:
    authoritative_store: runtime-config-control-plane
    allowed_channels:
      - authenticated-admin-api
    precedence: approved-runtime-override-over-static-default
  value_policy:
    type: integer
    minimum: 500
    maximum: 10000
    unit: milliseconds
    unknown_fields: reject
  authorization:
    requester_role: orders-operator
    approver_role: service-owner
    runtime_identity: orders-api-production-reader
  lifecycle:
    requested_by: named-operator-identity
    reason_reference: incident-or-change-id
    expires_at: required
    auto_revert: enabled
  distribution:
    revision: immutable-revision-id
    integrity_verification: required
    max_stale_age_seconds: 300
  observability:
    audit_before_after: enabled
    runtime_acknowledgment: required
    alert_on_expiry_failure: enabled
```

Các trường metadata không tự chứng minh policy đang được enforce. Cần xác minh API authorization, range validator, expiry scheduler, runtime identity và audit từ cấu hình thực tế. Giá trị `security_impact: low` cũng cần được owner đánh giá lại nếu timeout có thể ảnh hưởng đến resource exhaustion hoặc downstream behavior.

## 24. Ví dụ quy trình apply và auto-revert

Pseudocode sau minh họa cách kiểm tra quyền, validate, version hóa, apply và tự hoàn nguyên override. Hàm cụ thể phụ thuộc kiến trúc:

```python
def apply_runtime_override(request, actor, control_plane, runtime):
    policy = control_plane.policy_for(request.application, request.key)
    if not policy.allows(actor, action="override", scope=request.scope):
        raise PermissionError("override_not_allowed")

    if policy.requires_approval and not verify_independent_approval(request):
        raise PermissionError("approval_required")

    validate_type_range_and_relationships(request.key, request.value, policy)
    enforce_security_invariants(request.key, request.value, policy)
    require_expiry_for_temporary_override(request, policy)

    revision = control_plane.create_immutable_revision(
        key=request.key,
        value=request.value,
        scope=request.scope,
        actor=actor.id,
        reason=request.reason,
        expires_at=request.expires_at,
    )

    publish_authenticated_revision(revision)
    result = runtime.wait_for_acknowledgment(revision.id)
    if not result.applied:
        control_plane.mark_failed(revision.id, result.reason)
        raise RuntimeError("runtime_apply_failed")

    schedule_revert(
        revision_id=revision.id,
        previous_revision=revision.previous_revision,
        expires_at=request.expires_at,
    )
    return revision.id
```

Đây là cấu trúc minh họa, không phải mã dùng trực tiếp. Auto-revert phải kiểm tra revision hiện tại trước khi ghi đè để tránh hoàn nguyên nhầm một thay đổi mới hơn. Nếu runtime không online khi hết hạn, control plane cần đánh dấu pending, cảnh báo owner và buộc client kiểm tra expiry khi reconnect.

## 25. Vòng đời và quản lý thay đổi

Runtime override thường bắt đầu như một thao tác ngắn hạn nhưng có thể tồn tại qua nhiều lần deploy, restart hoặc thay đổi owner. Cần quản lý từ lúc đề xuất đến lúc reset, bao gồm cả credential và đường phân phối.

Một vòng đời tham khảo:

1. **Đăng ký:** xác định key, application, owner, purpose và mức nhạy cảm.
2. **Phân loại:** đánh giá security impact, blast radius và khả năng rollback.
3. **Thiết kế policy:** định nghĩa source of truth, precedence, type, range và invariant.
4. **Thiết lập quyền:** xác định requester, editor, approver, runtime identity và admin.
5. **Tích hợp:** cấu hình API, distribution, signature/integrity và audit.
6. **Yêu cầu thay đổi:** ghi reason, scope, before/after và expiry.
7. **Validate/approve:** kiểm tra schema, policy, preview và approval.
8. **Publish/apply:** phát hành revision và chờ runtime acknowledgment.
9. **Monitor:** theo dõi health, effective state, drift và expiry.
10. **Revert/close:** khôi phục baseline, xác minh mọi instance và đóng change/incident.
11. **Review:** rà soát override cũ, quyền và nguồn có thể ghi.

Các thay đổi cần kích hoạt review gồm thêm source override, đổi precedence, mở rộng scope, thay API/admin role, thay runtime SDK, thay cache/expiry, thêm debug option, đổi security invariant hoặc thay cách lưu/publish. Ngoại lệ cần owner, lý do, scope, kiểm soát bù và ngày hết hạn.

## 26. Checklist kiểm kê runtime override

- [ ] Đã liệt kê mọi nguồn override: environment, CLI, file, API, flag, database, orchestrator và automation.
- [ ] Mỗi key có owner, purpose, classification, scope và consumer.
- [ ] Đã xác định source of truth và precedence thực tế.
- [ ] Effective configuration có thể truy vết đến source và revision.
- [ ] Security invariant không thể bị override bởi user hoặc editor thông thường.
- [ ] Admin API/console xác thực mạnh và kiểm tra authorization server-side.
- [ ] Quyền read, request, edit, approve, publish, reset và admin được tách.
- [ ] Quyền được giới hạn theo application, environment, tenant, region và key.
- [ ] Giá trị được validate theo type, range, enum, relationship và allowlist.
- [ ] Endpoint/path/command không tạo SSRF, traversal hoặc injection.
- [ ] Runtime distribution có TLS, identity, integrity và anti-replay phù hợp.
- [ ] Client xác minh revision và áp dụng snapshot atomically.
- [ ] Concurrent update dùng revision/ETag để tránh lost update.
- [ ] Fallback, max stale age và last-known-good được định nghĩa theo từng key.
- [ ] Override tạm thời có expiry được enforce và auto-revert có giám sát.
- [ ] Break-glass có identity mạnh, scope nhỏ, audit và hậu kiểm.
- [ ] Debug/diagnostic có redaction, restricted access và auto-disable.
- [ ] Kubernetes/cloud control-plane permission được kiểm tra như đường override gián tiếp.
- [ ] Desired state và effective state được đối chiếu để phát hiện drift.
- [ ] Audit ghi actor, before/after, reason, approval, revision và runtime acknowledgment.
- [ ] Log không chứa secret, token, cookie hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Có cảnh báo cho security key change, expiry failure, stale client và scope expansion.
- [ ] Kiểm thử dùng key, principal, service và environment thuộc phạm vi được duyệt.
- [ ] Override cũ, credential và quyền không còn cần được thu hồi.

## Kết luận

Runtime override là một bề mặt quản trị có thể thay đổi hành vi ứng dụng ngay khi đang chạy. Bề mặt này bao gồm nguồn ghi trực tiếp và gián tiếp, control plane, identity, precedence, validation, distribution, cache, runtime apply và đường reset. Cần kiểm kê từng key cùng owner, scope, source of truth và security impact; tách quyền theo action; validate giá trị; khóa security invariant; xác minh revision/integrity; áp dụng snapshot atomically; và theo dõi effective state trên từng instance. Override tạm thời phải có expiry được enforce, auto-revert có kiểm soát và audit độc lập. Khi mọi thay đổi có actor, lý do, phạm vi, revision và bằng chứng runtime acknowledgment, tổ chức có thể điều chỉnh hệ thống linh hoạt mà vẫn kiểm soát được nguy cơ bypass policy, drift cấu hình và thay đổi production ngoài dự kiến.
