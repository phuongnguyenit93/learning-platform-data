# Configuration server: kiểm kê và bảo vệ dịch vụ cấu hình tập trung

**Configuration server** là dịch vụ lưu trữ, quản lý và phân phối cấu hình cho ứng dụng hoặc workload trong lúc triển khai và vận hành. Client có thể lấy cấu hình khi khởi động, polling theo chu kỳ, nhận cập nhật qua streaming hoặc dùng snapshot đã được phát hành. Cấu hình thường gồm endpoint, timeout, giới hạn tài nguyên, connection option, feature parameter, logging level, routing và các thuộc tính vận hành khác.

Trong quản lý bề mặt tấn công, **configuration server surface** gồm control plane quản trị, API đọc/ghi, nguồn cấu hình, kho lưu trữ/version, danh tính client, cơ chế phân phối, cache, parser, secret reference và các ứng dụng phụ thuộc. Một thay đổi cấu hình có thể tác động đồng thời đến nhiều instance mà không cần build lại ứng dụng. Vì vậy, quyền sửa cấu hình production có thể tương đương quyền thay đổi hành vi runtime hoặc đường kết nối của hệ thống.

Configuration server không nên trở thành kho bí mật tổng hợp hoặc nơi thay thế authorization của ứng dụng. Password, private key, access token và credential nên được lưu trong secret manager hoặc hệ thống quản lý khóa chuyên dụng; cấu hình chỉ tham chiếu đến secret theo định danh và phiên bản. Client phải xác thực server, còn server phải xác thực client và giới hạn cấu hình theo ứng dụng, môi trường, tenant và vai trò. Dữ liệu cấu hình cũng cần schema, integrity, audit, versioning và quy trình rollback.

## 1. Configuration server trong bề mặt tấn công quản trị

Ứng dụng thường cần cấu hình khác nhau giữa development, staging và production. Một dịch vụ cấu hình tập trung giúp quản lý giá trị, lịch sử, rollout và cập nhật mà không phải sửa từng máy chủ. Cấu hình có thể được lưu trong Git, database, object storage hoặc hệ thống quản trị riêng; configuration server cung cấp API để client lấy cấu hình phù hợp.

Một cấu hình có thể điều khiển:

- Hostname, port, base URL và route đến dịch vụ phụ thuộc.
- Timeout, retry, circuit breaker và concurrency limit.
- Connection pool, cache TTL và queue/batch size.
- Logging level, tracing, sampling và telemetry endpoint.
- Feature parameter, chế độ bảo trì và operational mode.
- Đường dẫn lưu trữ, bucket/prefix, topic hoặc database schema.
- Quy tắc xử lý dữ liệu, mapping, threshold và business parameter.
- Tên secret, certificate reference hoặc workload identity binding.

Nếu attacker sửa được cấu hình, họ có thể chuyển traffic đến endpoint giả, tắt logging, nới giới hạn, làm suy yếu TLS, thay đổi queue, khiến ứng dụng gửi dữ liệu đến nơi khác hoặc gây gián đoạn. Nếu client tải nhầm cấu hình của môi trường khác, hệ thống có thể kết nối nhầm database hoặc dùng sai tenant. Nếu parser xử lý cấu hình không an toàn, dữ liệu cấu hình có thể trở thành đường injection hoặc resource exhaustion.

### 1.1. Các thành phần chính

| Thành phần | Vai trò | Câu hỏi bảo mật |
|---|---|---|
| Configuration source | Git repository, database, object store hoặc admin console | Ai có thể tạo/sửa nguồn? |
| Control plane | API quản trị, UI, identity, approval và policy | Ai có thể publish cấu hình? |
| Configuration API | Endpoint để client đọc hoặc operator ghi | Client nào được truy cập profile nào? |
| Distribution channel | Polling, streaming, event, CDN hoặc agent | Cấu hình được chuyển đến client qua đâu? |
| Client/agent | SDK, sidecar, daemon hoặc application bootstrap | Client xác thực và xử lý lỗi ra sao? |
| Parser/validator | Đọc định dạng và kiểm tra schema | Input được giới hạn và parse an toàn thế nào? |
| Cache/snapshot | Giữ cấu hình cục bộ | Cấu hình cũ được dùng trong bao lâu? |
| Secret manager | Lưu secret được cấu hình tham chiếu | Ai được đọc secret khi runtime? |
| Audit/version store | Lưu lịch sử và bằng chứng thay đổi | Có thể truy vết và rollback không? |

### 1.2. Control plane và data plane

Control plane tạo, sửa, phê duyệt và publish cấu hình. Data plane phục vụ yêu cầu đọc cấu hình của client và phân phối bản đã phát hành. Nên tách quyền write của operator khỏi quyền read của workload. Một backend chỉ cần đọc config không nên dùng management token có thể sửa hoặc xóa cấu hình.

Nếu control plane bị chiếm, attacker có thể thay đổi nhiều ứng dụng cùng lúc. Nếu data plane bị lộ, attacker có thể đọc cấu hình nội bộ hoặc metadata. Nếu distribution channel bị can thiệp, client có thể nhận cấu hình sai hoặc cấu hình cũ. Mỗi mặt phẳng cần identity, network policy, logging và giới hạn quyền riêng.

## 2. Phạm vi cấu hình và các loại dữ liệu

Không phải mọi giá trị cấu hình có cùng mức nhạy cảm. Cần phân loại theo khả năng ảnh hưởng đến bảo mật, dữ liệu và tính sẵn sàng.

| Loại cấu hình | Ví dụ | Rủi ro nếu thay đổi trái phép |
|---|---|---|
| Connectivity | Service URL, hostname, port, proxy | Chuyển traffic đến endpoint giả hoặc ngoài phạm vi |
| Transport security | TLS mode, CA reference, hostname verification | Làm suy yếu xác minh peer hoặc mã hóa |
| Runtime behavior | Timeout, retry, concurrency, cache | Gây overload, outage hoặc retry storm |
| Data routing | Bucket, topic, database, schema | Rò rỉ hoặc ghi dữ liệu sai nơi |
| Logging/telemetry | Log level, collector URL, sampling | Tắt detection hoặc gửi telemetry đến đích lạ |
| Business parameter | Threshold, mapping, limit, pricing option | Sai lệch nghiệp vụ hoặc vượt hạn mức |
| Feature/operation | Maintenance mode, module enablement | Bật chức năng chưa sẵn sàng hoặc dừng dịch vụ |
| Secret reference | Secret ID, key version, certificate alias | Ứng dụng đọc nhầm hoặc mở rộng quyền secret |
| Security policy | Allowed origin, auth mode, validation mode | Tạo đường bypass nếu được dùng sai |

Configuration server nên lưu giá trị không bí mật và tham chiếu đến secret. Không lưu trực tiếp password database, private key, OAuth client secret, bearer token hoặc signing key trong file cấu hình thông thường. Nếu nền tảng buộc phải hỗ trợ secret field, cần có cơ chế mã hóa, masking, access control, audit, rotation và quy trình riêng; không coi việc ẩn trên UI là bảo vệ đủ.

## 3. Kiểm kê configuration server surface

Inventory cần liên kết service, project, application, profile, environment, client identity và nguồn dữ liệu. Một client có thể lấy nhiều profile; một profile có thể được phân phối đến nhiều instance hoặc tenant.

| Nhóm | Trường cần ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Service | Provider, cluster, region, service owner | Dịch vụ cấu hình nằm ở đâu? |
| Source | Git repo, database, bucket, admin UI | Nguồn sự thật của cấu hình là gì? |
| Application | App ID, service name, workload, owner | Cấu hình phục vụ ứng dụng nào? |
| Environment | Dev, test, staging, production | Môi trường được tách thế nào? |
| Profile | Profile name, label, tenant, region | Client có thể lấy profile nào? |
| Config artifact | File/key, format, schema version, revision | Nội dung và version nào đang được dùng? |
| API | Read/write endpoint, method, scope | Endpoint nào đọc hoặc sửa cấu hình? |
| Identity | Human admin, workload identity, service account | Ai được truy cập? |
| Authorization | Read, publish, rollback, delete, approve | Quyền được giới hạn theo phạm vi nào? |
| Distribution | Polling, stream, event, agent, CDN | Cấu hình được phát tán ra sao? |
| Client | SDK/version, instance, namespace, region | Client nào đang phụ thuộc? |
| Cache | TTL, snapshot, stale policy, persistence | Cấu hình cũ còn hiệu lực bao lâu? |
| Secret reference | Secret ID, version, access principal | Cấu hình tham chiếu secret nào? |
| Integrity | Signature, hash, ETag, source commit | Client xác minh cấu hình thế nào? |
| Audit | Actor, before/after, approval, timestamp | Có thể truy vết thay đổi không? |
| Lifecycle | Owner, review date, expiry, deprecation | Profile/field còn cần thiết không? |

### 3.1. Nguồn phát hiện

Kết hợp service catalog, cloud inventory, configuration repository, IaC, API gateway, service mesh, SDK dependency inventory, CI/CD, secret manager, IAM, DNS, firewall, audit log và runtime telemetry. Đối chiếu desired configuration với bản đã publish và bản client thực sự đang dùng.

Không chỉ kiểm tra file cấu hình trong Git. Có thể có override qua environment variable, command-line argument, admin console, database, ConfigMap, sidecar hoặc runtime API. Cần biết precedence giữa các nguồn để tránh operator nghĩ rằng đã sửa một giá trị trong khi client vẫn dùng override khác.

## 4. Xác thực client và server

Configuration server thường phục vụ nhiều workload tự động. Cần xác thực cả client lẫn server để tránh workload giả đọc cấu hình hoặc client bị lừa lấy config từ endpoint giả.

Các cơ chế phù hợp tùy kiến trúc:

- Workload identity hoặc service account được cấp riêng cho từng ứng dụng.
- mTLS với client certificate được ánh xạ đến service identity.
- OAuth 2.0 client credentials hoặc token ngắn hạn với audience/scope cụ thể.
- IAM role/service principal của cloud provider cho API nội bộ.
- TLS server certificate validation và hostname verification ở client.
- Private connectivity, service mesh identity hoặc network policy bổ sung.

Không dùng một API key chung cho mọi ứng dụng và mọi môi trường. Một workload chỉ cần đọc profile của chính nó; không cấp quyền đọc toàn bộ cấu hình của organization. Client phải xác minh TLS certificate và hostname; không tắt certificate validation trong production để xử lý lỗi kết nối.

### 4.1. Bootstrap trust

Client cần một cách tin cậy để biết configuration server đầu tiên. Bootstrap endpoint, CA bundle hoặc identity provider phải được phân phối qua kênh được quản lý, ví dụ image/config đã ký, secret manager hoặc nền tảng workload identity. Không lấy trust anchor từ chính endpoint chưa được xác minh.

Nếu client dùng bootstrap token, token cần scope tối thiểu, thời hạn ngắn và cơ chế rotation. Không nhúng credential quản trị vào application package để client tự lấy cấu hình.

### 4.2. Xác thực server-side và client-side

Server xác minh principal của client và quyền đọc profile. Client xác minh server và integrity của response. Đây là hai kiểm soát độc lập. mTLS có thể xác thực cả hai phía ở tầng transport nhưng vẫn cần authorization ở tầng ứng dụng: certificate hợp lệ không đồng nghĩa client được đọc mọi profile.

## 5. Authorization và phân tách môi trường

Configuration server nên áp dụng quyền theo application, project, profile, environment, tenant và action. Read access cũng có thể nhạy cảm vì config có thể tiết lộ topology, internal hostname, feature behavior hoặc secret reference.

Một ma trận quyền tham khảo:

| Vai trò | Dev/Test | Staging | Production |
|---|---|---|---|
| Developer | Đọc/đề xuất thay đổi theo project | Đọc hoặc đề xuất | Không publish trực tiếp nếu không được giao |
| Config editor | Sửa và kiểm thử | Sửa trong phạm vi | Tạo change request, không tự approve thay đổi nhạy cảm |
| Approver | Có thể approve theo policy | Approve release | Approve thay đổi production theo mức tác động |
| Runtime service identity | Chỉ đọc profile của workload | Chỉ đọc profile staging | Chỉ đọc profile production tương ứng |
| Platform administrator | Quản lý service và policy | Quản lý service và policy | Quyền break-glass được giới hạn và audit |

Nguyên tắc:

- Dùng SSO/MFA cho operator và quản trị viên.
- Tách quyền read, write, publish, rollback, delete và member administration.
- Dùng danh tính runtime riêng theo ứng dụng/môi trường.
- Không cho service account production đọc cấu hình development hoặc tenant khác nếu không cần.
- Tách production source/branch hoặc áp policy promotion có kiểm soát.
- Bảo vệ role mapping và group sync từ IdP; rà soát thành viên cũ.
- Quyền break-glass phải có thời hạn, lý do và audit.

### 5.1. Tenant isolation

Với hệ thống multi-tenant, tenant context phải đến từ identity đã xác minh hoặc mapping server-side. Không để client tự chọn `tenant_id` trong query/header để đọc profile tenant khác. Server phải kiểm tra tenant, application và environment cho mỗi request, kể cả khi dùng cache hoặc CDN.

### 5.2. Profile và label không phải cơ chế bảo mật

Tên profile như `prod`, `admin` hoặc `internal` không tự tạo authorization. Client không được truy cập profile chỉ vì biết tên. Policy cần ràng buộc principal với profile/resource cụ thể; không dựa vào URL khó đoán hoặc label bí mật.

## 6. Bảo vệ nguồn cấu hình và chuỗi cung ứng thay đổi

Configuration server thường lấy dữ liệu từ Git, database hoặc object store. Nếu nguồn bị sửa trái phép, server có thể phân phối cấu hình độc hại dù API và TLS hoạt động bình thường.

Với Git/IaC:

- Bảo vệ branch production bằng review, required checks và CODEOWNERS/ownership policy.
- Yêu cầu commit identity rõ ràng, MFA và signed commit/tag khi phù hợp.
- Giới hạn quyền push/merge và bảo vệ pipeline deploy config.
- Không cho pipeline dùng token admin toàn repository nếu chỉ cần đọc một path hoặc publish một profile.
- Kiểm tra diff, schema, policy và secret scanning trước khi publish.
- Gắn bản publish với commit SHA, artifact digest và build identity.
- Bảo vệ runner, dependency và environment secret.

Với database/object storage:

- Tách quyền writer, reader và administrator.
- Bật versioning/backup, retention và audit truy cập.
- Dùng immutable version hoặc conditional update khi phù hợp.
- Mã hóa at rest và quản lý key độc lập.
- Chặn public access và giới hạn network source.
- Theo dõi thay đổi ngoài pipeline chính thức.

Nếu console là nguồn sự thật, export lịch sử và kiểm tra config drift định kỳ. Nếu Git là nguồn sự thật, cần xác định cách xử lý thay đổi trực tiếp trong console để tránh drift hoặc mất thay đổi khi pipeline publish lại.

## 7. Schema validation và parser safety

Configuration server thường parse YAML, JSON, properties, TOML hoặc format riêng. Một file cấu hình là input có thể bị thay đổi bởi người dùng có quyền write, pipeline, nguồn đồng bộ hoặc attacker đã chiếm nguồn.

Các kiểm soát:

- Dùng schema rõ ràng với kiểu dữ liệu, required field, enum, range và default.
- Từ chối field không được phép hoặc đưa vào review thay vì âm thầm áp dụng.
- Giới hạn kích thước file, số key, độ sâu lồng, độ dài string và số phần tử.
- Dùng safe parser; tránh unsafe object deserialization và dynamic code evaluation.
- Tắt YAML custom tag/object constructor nếu không cần.
- Không thực thi expression/script tùy ý trong cấu hình.
- Giới hạn regex và tránh pattern có thể gây catastrophic backtracking.
- Validate hostname, URL, port, path và reference theo allowlist phù hợp.
- Kiểm tra duplicate key và xử lý nhất quán để tránh parser khác nhau hiểu khác nhau.
- Validate cả ở API server và client trước khi áp dụng.

### 7.1. Không dùng config để thực thi code tùy ý

Một số hệ thống cho phép template, expression hoặc script trong config. Nếu evaluator dùng `eval`, shell hoặc engine có quyền rộng, người sửa config có thể biến quyền cập nhật cấu hình thành quyền thực thi code. Ưu tiên declarative schema và expression language giới hạn. Nếu thực sự cần script, chạy trong sandbox, identity riêng, network hạn chế và quy trình review như mã nguồn.

### 7.2. Duplicate key và parser differential

Một số parser có thể chọn giá trị đầu tiên, parser khác chọn giá trị cuối cùng khi YAML/JSON có key trùng hoặc cấu trúc mơ hồ. Điều này tạo khác biệt giữa validator và runtime. Từ chối duplicate key, dùng một parser/schema thống nhất hoặc xác minh cùng artifact được validator và client sử dụng.

## 8. Configuration injection và các giá trị nguy hiểm

Giá trị cấu hình có thể trở thành input cho network, filesystem, database, command hoặc logging. Cần xem xét cách ứng dụng sử dụng giá trị chứ không chỉ format của nó.

Rủi ro thường gặp:

- **Endpoint substitution:** thay URL database, API hoặc telemetry collector sang host không tin cậy.
- **SSRF:** config chứa URL khiến server/client fetch metadata hoặc private endpoint.
- **Path traversal:** thay file path, log path hoặc storage path ra ngoài thư mục được phép.
- **Command injection:** giá trị được ghép vào shell command hoặc process argument không an toàn.
- **SQL/NoSQL injection:** cấu hình query/filter động được ghép với dữ liệu.
- **TLS downgrade:** tắt certificate verification hoặc chọn protocol/cipher yếu.
- **Logging bypass:** tắt audit, giảm log hoặc đổi collector endpoint.
- **Resource exhaustion:** tăng concurrency, retry, batch size hoặc regex complexity quá mức.
- **Credential confusion:** đổi secret reference hoặc identity binding sang resource khác.

Biện pháp:

- Allowlist scheme/hostname/port cho endpoint; xác minh DNS và redirect nếu server fetch URL.
- Không cho config điều khiển command shell tùy ý; dùng API/tham số có cấu trúc.
- Chuẩn hóa path và kiểm tra containment trong root được cấp.
- Không cho cấu hình production tắt TLS peer verification.
- Bảo vệ security-sensitive field bằng role/approval riêng.
- Đặt min/max cho timeout, retry, concurrency, payload và sampling.
- Dùng enum/typed field thay cho string tự do khi có thể.
- Theo dõi destination hoặc behavior thay đổi khỏi baseline.

## 9. Secret reference và quản lý bí mật

Configuration server có thể lưu tên secret hoặc reference như `secret://payments/db-password` nhưng không nên lưu giá trị secret trực tiếp. Runtime identity của ứng dụng mới là principal đọc secret từ vault/secret manager.

Thiết kế nên bảo đảm:

- Config chỉ tham chiếu secret ID/path và version cần thiết.
- Secret manager xác minh workload identity và áp policy theo ứng dụng/environment.
- Không trả secret value trong config API, UI, diff hoặc audit log.
- Không cho operator đọc secret value chỉ vì họ có quyền sửa config.
- Rotation có thể cập nhật reference/version mà không lộ giá trị.
- Không dùng một secret chung cho nhiều ứng dụng nếu có thể tách.
- Không đưa private key, token hoặc password vào config snapshot/bootstrap file.
- Xử lý cache secret riêng với cache config; có quy trình invalidate khi thu hồi.

Nếu một field cấu hình chứa secret do yêu cầu legacy, phải đánh dấu classification, mask khi hiển thị, mã hóa bằng key management chuyên dụng, giới hạn export/backup và audit mọi lần đọc. Không dùng Base64 hoặc obfuscation như encryption.

## 10. Phân phối cấu hình và bảo vệ kênh

Client có thể lấy cấu hình bằng polling, long polling, streaming, message bus, sidecar hoặc agent. Cần xác định client nhận bản cấu hình nào và làm sao bảo đảm bản đó đến từ nguồn tin cậy.

Các kiểm soát:

- TLS với certificate validation và hostname verification.
- Client identity riêng và authorization theo profile.
- Signed configuration hoặc integrity check nếu kiến trúc yêu cầu bảo vệ end-to-end.
- Config version, ETag hoặc revision để phát hiện update và rollback.
- Hạn chế cache/CDN theo identity và tenant; tránh cache response private dùng chung.
- Không phát tán management metadata hoặc secret đến client không cần.
- Xác minh webhook/stream event bằng signature hoặc authenticated channel.
- Giới hạn retry/backoff và xử lý reconnect để tránh request storm.
- Ghi nhận config revision client đã áp dụng.

TLS bảo vệ kênh nhưng không tự bảo đảm cấu hình không bị thay đổi ở nguồn hoặc sau khi lưu cache. Nếu cần xác minh end-to-end, dùng signature/hash gắn với revision và trust anchor đã được bootstrap an toàn.

### 10.1. Polling và streaming

Polling đơn giản nhưng có thể tạo tải lớn nếu interval quá ngắn hoặc nhiều client khởi động cùng lúc. Streaming/long polling giảm độ trễ nhưng cần kiểm soát connection, reconnect, heartbeat và authorization trong suốt phiên. Với cả hai mô hình, cần jitter/backoff, rate limit và cơ chế cập nhật khi config thay đổi.

### 10.2. CDN và cache intermediary

Không cache cấu hình private chỉ dựa trên URL nếu response phụ thuộc identity, tenant hoặc environment. Dùng cache key đúng, `private`/`no-store` theo yêu cầu, token-aware caching hoặc endpoint riêng. Tránh để một tenant nhận response đã cache cho tenant khác. Không đưa bearer token vào query string.

## 11. Client SDK, cache và cấu hình cũ

Client có thể giữ cấu hình trong memory, disk hoặc bootstrap snapshot. Khi server mất kết nối, ứng dụng có thể tiếp tục dùng cấu hình cuối cùng. Đây là trade-off giữa availability và freshness.

Cần xác định:

- Cache TTL và thời gian tối đa được phép dùng config cũ.
- Cache được gắn với application, environment, tenant và identity nào.
- Cache có được mã hóa và bảo vệ khỏi người dùng local không.
- Cách invalidation khi profile/secret reference bị thu hồi.
- Hành vi khi config không tải được hoặc schema không hợp lệ.
- Có cho phép startup bằng snapshot cũ hay phải dừng.
- Cách phát hiện client không cập nhật hoặc đang dùng revision quá cũ.

### 11.1. Fail-open và fail-closed theo từng cấu hình

Không nên chọn một hành vi lỗi chung cho mọi field. Ví dụ:

- Nếu config chỉ điều khiển màu giao diện, dùng giá trị mặc định cục bộ có thể phù hợp.
- Nếu config chứa destination của database hoặc API, dùng endpoint đã biết an toàn; không tự chuyển sang URL không xác minh.
- Nếu config cần thiết cho TLS/authentication, không được âm thầm hạ cấp kiểm tra khi server lỗi.
- Nếu config điều khiển giới hạn tải, dùng ngưỡng bảo vệ mặc định thay vì bỏ giới hạn.
- Nếu config chứa secret reference đã thu hồi, không tiếp tục dùng secret cũ vô thời hạn.

Mỗi field quan trọng cần có owner, default, stale policy và hành vi khi lỗi. Ghi nhận lý do fallback và revision được sử dụng để điều tra.

### 11.2. Atomic reload

Khi nhận config mới, client nên parse và validate toàn bộ snapshot trước, sau đó áp dụng atomically hoặc theo nhóm tương thích. Tránh cập nhật từng field rời rạc làm ứng dụng rơi vào trạng thái nửa cũ nửa mới. Nếu validation thất bại, giữ bản hợp lệ trước đó theo policy và phát cảnh báo; không áp dụng một phần cấu hình không nhất quán.

## 12. Versioning, integrity và rollback

Mọi thay đổi cấu hình cần tạo revision bất biến hoặc lịch sử before/after. Không ghi đè mà không giữ bằng chứng. Versioning giúp biết client đang dùng cấu hình nào, so sánh thay đổi và quay lại bản đã biết an toàn.

Kiểm soát nên có:

- Revision ID, timestamp, actor và source commit/artifact.
- Diff trước/sau với masking cho secret reference nhạy cảm.
- Optimistic concurrency/ETag để tránh lost update.
- Approval cho thay đổi production hoặc security-sensitive.
- Signed artifact/manifest khi cần xác minh nguồn và integrity.
- Rollback có audit, approval và xác minh tác động.
- Client report revision đã áp dụng.
- Retention và backup của các bản cấu hình đã publish.
- Phát hiện config drift giữa source of truth, server và client.

Rollback config không nhất thiết an toàn nếu schema đã thay đổi hoặc ứng dụng mới không còn tương thích với cấu hình cũ. Cần kiểm tra compatibility, rollout và rollback cùng nhau. Không rollback sang revision có secret reference đã thu hồi hoặc endpoint đã bị vô hiệu hóa.

## 13. Quản lý precedence và override

Giá trị cấu hình có thể đến từ nhiều nguồn: default trong code, file local, environment variable, command-line argument, configuration server, secret manager hoặc runtime override. Nếu precedence không rõ, một giá trị yếu có thể ghi đè giá trị an toàn.

Ví dụ, production server có thể dùng config server cho `tls.verify=true` nhưng một environment variable cũ đặt `TLS_VERIFY=false`. Nếu ứng dụng ưu tiên environment variable, operator nhìn vào console sẽ không thấy giá trị thực tế client đang sử dụng.

Các kiểm soát:

- Tài liệu hóa precedence theo từng loại field.
- Hạn chế runtime override trong production và audit khi sử dụng.
- Không cho user-controlled environment hoặc request parameter ghi đè security setting.
- Expose effective config metadata (không lộ secret) để operator biết nguồn và revision.
- Cảnh báo khi effective value khác desired value.
- Xác minh cấu hình sau restart, autoscaling và rolling deployment.
- Tách cấu hình bắt buộc bảo mật khỏi tuning thông thường; có thể khóa field hoặc chỉ cho policy engine quản lý.

## 14. Network exposure và hardening configuration server

Configuration server thường có internal hostname nhưng vẫn có thể truy cập từ subnet, peering, VPN hoặc workload khác. Không coi nhãn “internal” là kiểm soát đủ.

Các nguyên tắc:

- Chỉ expose read API đến workload/zone cần thiết.
- Đặt management API và admin console trong management network hoặc access gateway.
- Dùng private endpoint/service mesh/mTLS khi phù hợp.
- Giới hạn ingress theo identity và network source; không chỉ dựa trên IP allowlist.
- Giới hạn egress của server đến source repository, secret manager, database và telemetry endpoint đã đăng ký.
- Không cho configuration server fetch URL tùy ý từ request/config.
- Bảo vệ DNS, service discovery và certificate renewal.
- Tắt endpoint debug, actuator hoặc admin API không cần thiết; giới hạn chúng bằng auth và network policy.
- Vá runtime, framework, parser, SDK và dependency.

### 14.1. SSRF khi server đồng bộ nguồn từ xa

Một số configuration server có chức năng import từ Git URL, HTTP endpoint hoặc remote repository. Nếu operator hoặc API caller có thể cung cấp URL tùy ý, server có thể bị lừa truy cập metadata service, internal admin API hoặc host trong mạng riêng. Dùng repository allowlist, scheme allowlist, DNS/IP validation, redirect policy, egress firewall và credential riêng. Không gửi credential Git cho hostname chưa xác minh.

## 15. Logging, audit và phát hiện bất thường

Audit cần trả lời ai đọc hoặc sửa cấu hình nào, từ nguồn nào, ở environment nào, thay đổi gì và client nào đã áp dụng. Log đọc cấu hình có thể hữu ích để phát hiện enumeration hoặc truy cập profile ngoài phạm vi; log write cần có before/after và approval.

Các trường nên ghi nhận:

- Actor/principal, role và authentication context.
- Application, project, environment, profile và revision.
- Action: read, create, update, publish, rollback, delete hoặc approve.
- Before/after diff đã redacted, source commit và change reference.
- Request ID, timestamp, source IP/device theo policy.
- Client identity, SDK/version và revision đã áp dụng.
- Validation result, schema version và policy decision.
- Secret reference ID/version được thay đổi, không ghi secret value.
- Distribution status, cache age và fallback reason.

Không log private key, password, token hoặc secret value. Bảo vệ audit khỏi người có quyền sửa cấu hình; chuyển log đến hệ thống tập trung với retention, access control và đồng bộ thời gian.

Các cảnh báo hữu ích:

- Production profile thay đổi ngoài change window hoặc không có approval.
- Endpoint, CA, TLS verification, auth mode hoặc destination thay đổi bất thường.
- Một client đọc profile của application/environment khác.
- Management API được gọi từ principal, IP hoặc service lạ.
- Số lượng config read/write tăng đột biến.
- Client dùng revision cũ quá ngưỡng hoặc không nhận được update.
- Config parser/schema validation failure tăng.
- Secret reference đổi sang ID/version không dự kiến.
- Cấu hình logging/audit bị giảm hoặc collector endpoint thay đổi.
- Nhiều client đồng thời fallback hoặc reconnect gây request storm.

## 16. Kiểm thử configuration server có phạm vi

Kiểm thử cần xác định service, project, environment, profile, principal, client SDK và workload thuộc phạm vi. Dùng project/profile thử nghiệm; không sửa cấu hình production có thể làm đổi endpoint, tắt TLS hoặc gây gián đoạn nếu chưa có phê duyệt.

Các bước xác minh phù hợp:

1. Đối chiếu source of truth, bản publish và effective config trên client.
2. Kiểm tra TLS server verification và client identity/mTLS hoặc workload identity.
3. Xác minh principal chỉ đọc profile/environment được cấp.
4. Thử quyền write/publish/rollback/delete bằng principal test trong project thử nghiệm.
5. Kiểm tra environment và tenant isolation; profile name không được thay authorization.
6. Xác minh management credential không nằm trong client artifact, source hoặc log.
7. Kiểm tra schema, duplicate key, unknown field, type/range và parser safety bằng fixture.
8. Xác minh config không thể thực thi script/expression tùy ý.
9. Kiểm tra endpoint/path/URL allowlist và SSRF protection trong môi trường lab.
10. Mô phỏng server unavailable, stale cache, invalid snapshot và client restart.
11. Kiểm tra atomic reload, version, ETag, rollback và client revision reporting.
12. Xác minh secret chỉ được tham chiếu và runtime identity có quyền đọc đúng secret.
13. Kiểm tra CDN/cache key không trộn response giữa tenant hoặc environment.
14. Rà soát audit, alert, redaction và phát hiện config drift.

Không thử đọc profile hoặc secret của tenant khác trên production. Không gửi URL metadata/internal admin vào endpoint fetch thực tế. Kiểm tra SSRF/parser bằng fixture và môi trường cách ly. Mọi thay đổi config test cần có rollback và xác minh client trở lại revision ổn định.

## 17. Ưu tiên phát hiện và hướng xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Client dùng management token | Workload bị xâm phạm có thể sửa cấu hình | Thu hồi token, tách read-only SDK identity và rotate credential |
| Mọi ứng dụng dùng chung API key | Một credential lộ có thể đọc nhiều profile | Identity riêng theo app/environment và scope hẹp |
| Production config có thể sửa không cần approval | Thay đổi runtime trái phép hoặc gây outage | RBAC, diff, approval và audit |
| TLS verification có thể bị tắt qua config | Client có thể kết nối server giả | Khóa field, policy enforce và không cho downgrade |
| Config chứa password/private key | Lộ secret qua API, cache, backup hoặc log | Chuyển sang secret manager và chỉ lưu reference |
| Client tự chọn profile/tenant | Đọc cấu hình của môi trường hoặc tenant khác | Authorization server-side theo identity đã xác minh |
| Parser hỗ trợ unsafe object/expression | Config có thể gây code execution hoặc parser abuse | Safe parser, schema và loại bỏ dynamic evaluation |
| Server fetch URL tùy ý | SSRF đến metadata/private service | Repository allowlist, DNS/redirect validation và egress control |
| Cache giữ config cũ vô hạn | Cấu hình bị thu hồi vẫn có hiệu lực | TTL, max stale age, revision expiry và alert |
| Không có version/audit before-after | Không xác định được thay đổi hoặc rollback | Immutable revision, audit tập trung và source attribution |
| Override precedence không rõ | Giá trị yếu ghi đè security setting | Effective config, policy lock và drift detection |
| Cache/CDN không phân tách tenant | Rò rỉ config giữa ứng dụng/tenant | Identity-aware cache key và private/no-store policy |
| Không giới hạn retry/concurrency | Config server hoặc client bị quá tải | Backoff, jitter, quota và rate limit |

Ưu tiên cao với quyền write production, config điều khiển TLS/authentication/logging, endpoint database/API, secret reference hoặc data routing. Một config read endpoint cũng nhạy cảm nếu trả internal topology, secret metadata hoặc profile của tenant khác.

## 18. Ví dụ cấu hình ứng dụng an toàn

Ví dụ YAML dưới đây minh họa một profile cho backend production. Giá trị thực tế cần lấy từ nguồn quản lý đã phê duyệt; secret chỉ được tham chiếu, không ghi trực tiếp.

```yaml
application:
  id: orders-api
  environment: production
  config_revision: orders-prod-r42

server:
  connect_timeout_ms: 1500
  request_timeout_ms: 5000
  tls:
    verify_peer: true
    ca_bundle_ref: secret://platform/trust/internal-ca/current

database:
  endpoint: orders-db.service.internal
  port: 5432
  tls_required: true
  credential_ref: secret://orders-api/database/credential/current
  connection_limit: 30

logging:
  level: INFO
  audit_enabled: true
  collector_ref: telemetry://platform/audit/production

resilience:
  retry_max_attempts: 3
  retry_backoff_ms: 200
  max_concurrency: 100

security:
  allow_insecure_tls: false
  remote_debug: false
  config_stale_max_age_seconds: 300
```

Configuration server cần xác minh schema, range và endpoint allowlist trước khi publish. Ứng dụng phải xác minh TLS peer, đọc credential từ secret manager bằng workload identity và không cho config override tắt audit/TLS nếu policy yêu cầu bắt buộc. Các giá trị `secret://` và `telemetry://` là reference minh họa, không phải URL có thể truy cập trực tiếp.

## 19. Ví dụ inventory configuration profile

Ví dụ sau mô tả một profile production cùng các kiểm soát cần theo dõi:

```yaml
configuration_profile:
  id: orders-api-production
  application: orders-api
  environment: production
  source:
    type: protected-git-repository
    repository: platform-config
    path: applications/orders-api/production.yaml
    branch_protection: required
    required_review: platform-and-service-owner
  access:
    read_identity: orders-api-production-workload
    write_role: orders-config-editor
    approval_role: production-config-approver
    tenant_scope: application-bound
  distribution:
    transport: tls
    client_verification: workload-identity
    revision: orders-prod-r42
    cache_ttl_seconds: 60
    max_stale_age_seconds: 300
  integrity:
    artifact_digest: sha256:approved-config-digest
    signature_verification: required
  secrets:
    values_in_config: prohibited
    references_only: true
  audit:
    before_after: enabled
    publish_actor: required
    approval_reference: required
  lifecycle:
    owner_team: orders-platform
    last_reviewed: "2026-11-28"
    next_review: policy-defined
```

Các giá trị chỉ minh họa cấu trúc. Cần xác minh source protection, identity, signature verification và cache behavior từ cấu hình thực tế; trường metadata tự khai báo không tự chứng minh control đã được bật.

## 20. Vòng đời và quản lý thay đổi

Configuration profile thường được tạo khi deploy ứng dụng và tồn tại qua nhiều phiên bản. Khi ứng dụng đổi schema hoặc dependency, field cũ có thể bị bỏ qua hoặc hiểu khác; khi môi trường chuyển cloud, endpoint và identity có thể thay đổi. Cần quản lý cấu hình như một artifact có version và owner.

Một vòng đời tham khảo:

1. **Đăng ký:** xác định application, owner, environment, profile và data classification.
2. **Thiết kế schema:** định nghĩa field, type, range, default, secret reference và compatibility.
3. **Thiết kế quyền:** xác định client read identity, operator write role và approver.
4. **Thiết lập nguồn:** bảo vệ Git/database/object store và pipeline publish.
5. **Rà soát:** kiểm tra endpoint, TLS, parser, secret, network và fallback.
6. **Phê duyệt:** review diff và tác động trước khi publish production.
7. **Phân phối:** publish revision, xác minh client đã áp dụng và theo dõi lỗi.
8. **Vận hành:** monitor cache age, config drift, read/write anomaly và client fallback.
9. **Rà soát định kỳ:** kiểm tra owner, quyền, field, secret reference và profile cũ.
10. **Ngừng sử dụng:** thu hồi client identity, xóa endpoint/profile và xử lý snapshot/cache theo retention.

Các thay đổi cần kích hoạt rà soát gồm thêm ứng dụng/tenant, đổi profile, thêm field security-sensitive, thay source repository, SDK upgrade, đổi bootstrap trust, endpoint/CA change, secret rotation, cache policy và migration provider. Ngoại lệ cần owner, lý do, scope, kiểm soát bù và ngày hết hạn.

## 21. Checklist kiểm kê configuration server

- [ ] Đã lập inventory service, source, application, environment, profile và client.
- [ ] Đã phân biệt control plane, data plane, distribution và telemetry.
- [ ] Nguồn cấu hình có owner, branch/ACL protection, version và audit.
- [ ] Operator dùng SSO/MFA; quyền read/write/publish/approve/delete được tách.
- [ ] Mỗi workload có identity riêng và chỉ đọc profile/environment cần thiết.
- [ ] Client xác minh TLS server certificate/hostname; server xác thực client.
- [ ] Bootstrap trust và CA bundle được phân phối qua kênh đáng tin.
- [ ] Management token không nằm trong client artifact, repository hoặc log.
- [ ] Secret value không nằm trong config thông thường; chỉ lưu reference đến secret manager.
- [ ] Authorization được kiểm tra server-side theo app, environment, tenant và action.
- [ ] Schema, parser, duplicate key, expression và resource limit được kiểm soát.
- [ ] Endpoint, URL, path, TLS option và resource destination có validation/allowlist.
- [ ] Server không fetch URL tùy ý; SSRF và egress được kiểm soát.
- [ ] Distribution channel được bảo vệ; cache/CDN không trộn tenant/profile.
- [ ] Cache TTL, max stale age, fallback và atomic reload được định nghĩa.
- [ ] Version, ETag, signature/hash, approval và rollback có bằng chứng.
- [ ] Precedence giữa config server, environment, file và runtime override được tài liệu hóa.
- [ ] Effective config và revision client đang dùng có thể quan sát mà không lộ secret.
- [ ] Audit ghi actor, before/after, approval, source và client revision.
- [ ] Có cảnh báo cho write bất thường, stale client, config drift và security field change.
- [ ] Kiểm thử dùng project/profile/principal trong phạm vi được phê duyệt.
- [ ] Profile, credential và client identity được thu hồi khi ứng dụng ngừng hoạt động.

## Kết luận

Configuration server là control plane có thể thay đổi hành vi của nhiều ứng dụng trong runtime. Bề mặt tấn công gồm nguồn cấu hình, management API, client identity, authorization, parser, distribution channel, SDK/cache, secret reference và override precedence. Bảo vệ dịch vụ cần tách quyền quản trị khỏi quyền đọc của workload, xác minh hai đầu, phân quyền theo application/environment/tenant, validate schema và giá trị nhạy cảm, giữ secret trong secret manager, version hóa và audit mọi thay đổi. Client cần xử lý stale config và lỗi provider theo policy riêng cho từng field, áp dụng snapshot atomically và báo revision đang dùng. Khi nguồn được bảo vệ, thay đổi production có phê duyệt, distribution có integrity và profile cũ được thu hồi, cấu hình tập trung có thể hỗ trợ vận hành linh hoạt mà không trở thành đường vòng để thay endpoint, tắt bảo vệ hoặc làm rò rỉ dữ liệu.
