# Dependency cấu hình hoặc dịch vụ danh tính tạm thời không sẵn sàng

## Mục tiêu bài học

Ứng dụng thường phụ thuộc vào dịch vụ cấu hình để nhận tham số vận hành và dịch vụ danh tính để xác thực, lấy thông tin principal hoặc kiểm tra quyền. Khi một trong các dependency này tạm thời không sẵn sàng, ứng dụng có thể không khởi động được, từ chối request hợp lệ, dùng cấu hình cũ quá lâu hoặc xử lý sai chính sách bảo mật.

Hai dependency có vai trò khác nhau. Dịch vụ cấu hình cung cấp cách ứng dụng hoạt động; dịch vụ danh tính quyết định ai đang gọi và caller được phép làm gì. Vì vậy, fallback cần dựa trên loại dữ liệu, thời điểm lỗi, độ mới của trạng thái và tác động nghiệp vụ. Dùng cấu hình last-known-good có thể hợp lý trong một giới hạn; tự động cho phép truy cập khi không thể xác minh danh tính hoặc quyền thường tạo rủi ro nghiêm trọng.

Bài học này hướng dẫn cách thiết kế và kiểm thử khi configuration service hoặc identity service gặp sự cố tạm thời, bao gồm timeout, retry, cache, trạng thái stale, xác minh token, phục hồi và bằng chứng reliability.

Sau bài học, bạn có thể:

- Phân biệt vai trò và failure mode của configuration dependency với identity dependency.
- Thiết kế bootstrap config, snapshot có version và last-known-good có giới hạn.
- Xử lý dynamic configuration update theo cách nguyên tử và có thể rollback.
- Phân biệt xác thực (authentication) với phân quyền (authorization) khi identity service lỗi.
- Đánh giá khi nào có thể xác minh token cục bộ bằng khóa đã cache và khi nào phải fail closed.
- Thiết kế timeout, retry, circuit breaker, bulkhead và fallback theo deadline.
- Kiểm thử outage lúc startup, runtime, key rotation, token expiry và config change.
- Đo SLI/SLO, goodput, độ mới cấu hình và thời gian phục hồi.

## 1. Xác định dependency và phạm vi ảnh hưởng

Configuration service và identity service có thể là dịch vụ dùng chung cho nhiều ứng dụng. Một outage nhỏ ở dependency có thể lan rộng nếu mọi instance cùng retry, cùng khởi động lại hoặc cùng mất khả năng xử lý request.

### 1.1. Dịch vụ cấu hình cung cấp điều gì?

Configuration service có thể cung cấp:

- Endpoint, host, port và routing target của dependency.
- Timeout, retry, pool size, rate limit và circuit-breaker policy.
- Feature flag và rollout percentage.
- Tham số nghiệp vụ như giới hạn đơn hàng hoặc quy tắc xử lý.
- Tham chiếu đến secret, certificate hoặc key version.
- Chính sách logging, telemetry và sampling.
- Cấu hình tenant, region hoặc môi trường.

Không phải mọi cấu hình đều có mức độ quan trọng như nhau. Một giá trị hiển thị giao diện có thể chấp nhận stale trong thời gian ngắn; một cấu hình endpoint, quyền truy cập hoặc mã hóa có thể cần được xử lý nghiêm ngặt hơn.

### 1.2. Dịch vụ danh tính cung cấp điều gì?

Identity service có thể đảm nhiệm một hoặc nhiều chức năng:

- Xác thực người dùng hoặc workload.
- Cấp access token, refresh token hoặc credential ngắn hạn.
- Cung cấp metadata, discovery document và public signing keys.
- Introspect opaque token hoặc kiểm tra trạng thái token.
- Cung cấp nhóm, role, entitlement hoặc policy.
- Hỗ trợ session, logout, revocation và credential rotation.
- Quản lý danh tính dịch vụ và trust relationship.

Một ứng dụng có thể xác minh chữ ký token cục bộ nhưng vẫn cần identity service để lấy policy hoặc trạng thái thu hồi. Cần xác định chính xác chức năng nào đang phụ thuộc vào network call và chức năng nào có thể dùng dữ liệu đã cache.

### 1.3. Phân loại mức độ quan trọng

| Dependency/data | Câu hỏi cần trả lời | Hướng xử lý khi unavailable |
|---|---|---|
| Cấu hình hiển thị hoặc không trọng yếu | Giá trị cũ có gây sai nghiệp vụ không? | Có thể dùng snapshot cũ trong thời hạn được phép |
| Routing và endpoint | Endpoint cũ còn an toàn và hoạt động không? | Dùng last-known-good nếu còn hợp lệ; nếu không thì dừng luồng phụ thuộc |
| Timeout/retry policy | Giá trị mặc định có bảo vệ hệ thống không? | Dùng safe bootstrap default đã được kiểm thử |
| Security policy | Policy cũ có còn được phép áp dụng không? | Áp dụng giới hạn freshness; không tự nới quyền |
| Token signing keys | Khóa cache có còn trong trust window không? | Xác minh theo chính sách key rotation; không chấp nhận chữ ký không hợp lệ |
| Token introspection | Có thể xác nhận token còn hiệu lực không? | Fail closed khi không có căn cứ hợp lệ theo policy |
| Role/entitlement | Quyền cũ có thể đã bị thu hồi không? | Giới hạn thời gian cache và yêu cầu kiểm tra lại cho thao tác nhạy cảm |

### 1.4. Lập dependency map

Với từng ứng dụng, ghi rõ:

- Dependency endpoint, region và cơ chế discovery.
- Chức năng phụ thuộc trực tiếp và gián tiếp.
- Startup dependency hay runtime dependency.
- Dữ liệu có thể cache, TTL và nguồn chuẩn.
- Timeout, retry budget và circuit breaker.
- Hành vi khi dependency unavailable.
- Owner, on-call và runbook phục hồi.

Đừng chỉ ghi “ứng dụng phụ thuộc config” hoặc “ứng dụng dùng SSO”. Hãy xác định request path nào cần gọi network, request path nào dùng snapshot, và thao tác nào cần kiểm tra quyền mới nhất.

## 2. Phân biệt startup failure và runtime outage

Dependency có thể mất trước khi ứng dụng khởi động hoặc sau khi ứng dụng đã phục vụ traffic. Hai tình huống cần chính sách khác nhau.

### 2.1. Dependency không sẵn sàng lúc startup

Ứng dụng có thể cần config để biết endpoint database, broker hoặc identity provider. Nếu không có bootstrap config hợp lệ, process không thể hoạt động an toàn.

Các câu hỏi:

- Có bootstrap config tối thiểu và an toàn không?
- Snapshot gần nhất có đúng environment và version không?
- Ứng dụng có thể khởi động ở trạng thái degraded/readiness false không?
- Orchestrator có tạo restart loop khi dependency vẫn lỗi không?
- Các instance mới có đồng loạt retry gây thundering herd không?

Không nên đánh dấu readiness thành công nếu ứng dụng thiếu cấu hình cần thiết để xử lý request đúng. Liveness và readiness phải có ý nghĩa riêng: dependency ngoài có thể làm readiness false trong khi process vẫn sống và có thể tự phục hồi.

### 2.2. Dependency mất trong runtime

Ứng dụng đã có cấu hình và có thể đang giữ cache, token key hoặc policy snapshot. Khi dependency mất, một số request có thể tiếp tục dùng dữ liệu hiện có; các request cần dữ liệu mới phải được xử lý theo freshness policy.

Không nên để mọi request đồng bộ gọi dependency rồi chờ đến timeout. Cần phân biệt luồng có thể tiếp tục với snapshot hợp lệ, luồng cần kiểm tra online và luồng phải từ chối an toàn.

### 2.3. Phục hồi sau outage

Khi dependency trở lại, ứng dụng có thể cần:

- Reconnect với backoff và jitter.
- Refresh service discovery hoặc DNS.
- Tải config version mới và validate trước khi áp dụng.
- Cập nhật signing keys hoặc metadata.
- Đồng bộ policy, role và entitlement.
- Xử lý các request đã timeout hoặc operation còn trạng thái chưa xác định.
- Tránh đồng loạt refresh hoặc đăng nhập lại tạo tải đột biến.

Endpoint trả health OK chưa chứng minh toàn bộ ứng dụng đã đồng bộ. Cần kiểm tra version, freshness, key set và hành trình nghiệp vụ.

## 3. Bootstrap configuration và last-known-good

Một ứng dụng cần một tập cấu hình tối thiểu để biết cách tìm configuration service và các dependency quan trọng. Tập này thường được cung cấp qua artifact, environment hoặc một nguồn bootstrap đáng tin cậy.

### 3.1. Bootstrap config

Bootstrap config nên nhỏ, ổn định và chỉ chứa những giá trị cần để kết nối tới nguồn cấu hình chính. Tránh đặt toàn bộ business policy hoặc quyền truy cập nhạy cảm vào một bộ default không được quản lý.

Ví dụ các trường có thể có:

- Config service discovery URI.
- Environment/region identity.
- TLS trust reference.
- Request timeout và retry budget ban đầu.
- Đường dẫn hoặc ID của snapshot config đã ký.
- Phiên bản schema cấu hình được hỗ trợ.

Bootstrap config cần được version hóa, review và triển khai theo quy trình kiểm soát thay đổi.

### 3.2. Last-known-good snapshot

Last-known-good (LKG) là snapshot cấu hình hợp lệ gần nhất mà ứng dụng đã tải và kích hoạt thành công. Khi config service tạm thời unavailable, ứng dụng có thể tiếp tục dùng LKG nếu snapshot còn trong freshness limit và không chứa cấu hình đã bị thu hồi hoặc hết hiệu lực.

Snapshot nên có metadata:

- Environment, application và tenant/region scope.
- Config version hoặc revision.
- Thời điểm phát hành và thời điểm ứng dụng nhận.
- Schema version.
- Checksum/chữ ký và nguồn phát hành.
- Expiry hoặc maximum staleness.
- Compatibility range của application version.

Không dùng một snapshot từ staging cho production hoặc snapshot thuộc tenant khác. Kiểm tra scope và tính toàn vẹn trước khi kích hoạt.

### 3.3. Giới hạn độ cũ

Mỗi nhóm config cần một maximum staleness. Ví dụ:

- Cấu hình giao diện có thể chấp nhận cũ lâu hơn.
- Feature flag có thể dùng LKG trong thời gian ngắn nếu rollback không gây lỗi nghiệp vụ.
- Endpoint hoặc routing config cần kiểm tra endpoint cũ còn hợp lệ.
- Security policy, denylist hoặc key rotation có thể cần thời hạn chặt hơn hoặc fail closed.

Nếu LKG vượt giới hạn, ứng dụng phải chuyển sang hành vi đã định nghĩa: từ chối một luồng, giảm chức năng, giữ readiness false hoặc yêu cầu operator can thiệp. Không âm thầm dùng snapshot cũ vô thời hạn.

### 3.4. Safe defaults

Default chỉ nên dùng khi đã xác minh an toàn cho đúng chức năng. Ví dụ timeout hữu hạn, retry ít lần và concurrency limit thường an toàn hơn timeout vô hạn hoặc retry vô hạn. Nhưng default cho endpoint, authorization policy hoặc encryption mode không thể tùy tiện đặt.

Phân biệt:

- Default để process có thể khởi tạo và quan sát được.
- Default cho luồng nghiệp vụ không nhạy cảm.
- Cấu hình bắt buộc phải có từ nguồn tin cậy.

Nếu thiếu cấu hình bắt buộc, fail startup/readiness theo policy thay vì đoán giá trị.

## 4. Dynamic configuration update an toàn

Config service có thể gửi thay đổi khi ứng dụng đang chạy. Nếu áp dụng từng field riêng lẻ, ứng dụng có thể quan sát một trạng thái nửa cũ nửa mới.

### 4.1. Validate trước khi activate

Quy trình an toàn:

1. Nhận candidate config cùng version/revision.
2. Xác minh source, chữ ký/checksum và environment scope.
3. Kiểm tra schema và compatibility.
4. Kiểm tra invariant giữa các field.
5. Kiểm tra endpoint, range, timeout và policy bắt buộc.
6. Tạo immutable config snapshot mới.
7. Chuyển reference sang snapshot mới theo thao tác nguyên tử.
8. Ghi nhận version active và kết quả activation.

Nếu validation fail, giữ LKG và phát cảnh báo. Không áp dụng một phần config rồi để các thread đọc thấy trạng thái không nhất quán.

### 4.2. Version và thứ tự cập nhật

Dùng version monotonic hoặc revision có quy tắc so sánh rõ để tránh ứng dụng kích hoạt config cũ đến muộn. Nếu nhận version thấp hơn version đang active, bỏ qua hoặc xử lý theo contract.

Khi nhiều instance cập nhật không cùng lúc, hệ thống có thể chạy nhiều config version đồng thời. Điều này cần được đo và chấp nhận trong một rollout window; nếu không tương thích, cần cơ chế đồng bộ hoặc gate chuyển đổi.

### 4.3. Rollback config

Rollback config nên trỏ về một revision đã biết, đã validate và còn tương thích. Không khôi phục file hoặc giá trị cũ một cách thủ công mà không có revision/audit trail.

Một config rollback cũng có thể gây lỗi nếu database schema hoặc dependency đã thay đổi theo phiên bản mới. Xem xét compatibility với code và state hiện tại trước khi activate.

### 4.4. Config thay đổi giữa request

Một request nên dùng một snapshot nhất quán trong suốt vòng đời xử lý. Tránh đọc timeout từ config version A, retry count từ version B và endpoint từ version C trong cùng một operation. Có thể gắn config revision vào request context và trace để điều tra.

## 5. Xác thực và phân quyền khi identity service unavailable

Authentication xác định caller là ai; authorization xác định caller được phép làm gì. Khi identity dependency lỗi, cần đánh giá hai bước riêng.

### 5.1. Xác minh token cục bộ

Với token có chữ ký như JWT, resource server có thể xác minh chữ ký bằng public key đã cache, đồng thời kiểm tra issuer, audience, expiry, not-before và các claim bắt buộc. Cách này có thể giảm phụ thuộc vào một network call cho mỗi request.

Tuy nhiên, xác minh chữ ký cục bộ không tự chứng minh token chưa bị revoke hoặc quyền chưa thay đổi. Nếu hệ thống yêu cầu kiểm tra revocation/introspection online, outage identity service có thể khiến kết quả không xác định.

### 5.2. JWKS và key rotation

Nếu dùng JSON Web Key Set (JWKS), resource server có thể cache public keys theo policy. Khi token chứa `kid` chưa biết, server có thể cần refresh JWKS. Nếu identity service không sẵn sàng, cần:

- Dùng key đã cache chỉ khi key vẫn thuộc trust policy và token được xác minh đầy đủ.
- Không chấp nhận token vì không tải được key mới.
- Có timeout và single-flight cho refresh để tránh mọi request cùng fetch JWKS.
- Giới hạn thời gian dùng key cache theo rotation/revocation policy.
- Phân biệt unknown `kid` với lỗi kết nối hoặc lỗi parse JWKS.

Nếu token được ký bằng key mới mà resource server chưa có public key, hành vi an toàn thường là từ chối xác minh cho đến khi có key đáng tin cậy. Không bỏ qua kiểm tra chữ ký để giữ availability.

### 5.3. Opaque token và introspection

Opaque token không chứa đủ claim để resource server tự xác minh chữ ký và nội dung. Nếu phải gọi introspection endpoint để biết token còn active hay không, outage identity service làm trạng thái token không xác định.

Có thể dùng kết quả introspection đã cache trong một khoảng ngắn nếu policy cho phép, nhưng phải tính đến revocation và quyền thay đổi. Khi cache hết freshness limit hoặc token cần kiểm tra online theo policy, không coi lỗi mạng là phản hồi `active=true`.

### 5.4. Authorization policy và quyền bị thu hồi

Role, group và entitlement có thể thay đổi khi người dùng bị khóa hoặc quyền bị thu hồi. Nếu ứng dụng dùng policy snapshot cũ quá lâu, caller có thể tiếp tục có quyền mà lẽ ra đã mất.

Định nghĩa:

- TTL cho role/entitlement cache.
- Quyền nào cần kiểm tra online.
- Hành động nào nhạy cảm và cần freshness cao.
- Cách xử lý khi không lấy được policy mới.
- Cách audit khi sử dụng cached decision.

Với thao tác nhạy cảm, nếu không thể xác minh quyền theo policy, fail closed hoặc yêu cầu retry sau. Không biến identity outage thành quyền truy cập mặc định.

### 5.5. Service-to-service identity

Workload identity hoặc credential của service cũng có expiry và rotation. Khi identity provider unavailable:

- Credential hiện tại chỉ được dùng đến thời điểm và phạm vi policy cho phép.
- Không kéo dài token hết hạn bằng cách bỏ qua validation.
- Không ghi credential vào log để debug.
- Không dùng credential của workload khác làm fallback.
- Theo dõi thời gian còn lại trước expiry để tránh nhiều service cùng bị hết token.

## 6. Fail open, fail closed và degraded mode

Quyết định fail open/closed phải dựa trên loại request và tác động nếu xử lý sai.

| Tình huống | Hướng xử lý tham khảo | Lý do |
|---|---|---|
| Đọc nội dung công khai, config hiển thị cũ còn hợp lệ | Có thể dùng LKG/stale trong giới hạn | Không làm thay đổi quyền hoặc dữ liệu trọng yếu |
| Ghi giao dịch cần policy mới | Fail closed hoặc retry có kiểm soát | Tránh áp dụng rule cũ sai |
| Xác minh JWT bằng key cache còn tin cậy | Có thể xác minh cục bộ theo policy | Không cần gọi identity cho mọi request |
| Token opaque cần introspection nhưng endpoint lỗi | Fail closed hoặc trả lỗi tạm thời | Trạng thái token chưa xác định |
| Authorization cho thao tác nhạy cảm không lấy được policy | Fail closed | Không cấp quyền khi thiếu bằng chứng |
| Feature flag không trọng yếu | Dùng LKG trong maximum staleness | Giữ hành vi ổn định khi config service gián đoạn |
| Cấu hình mã hóa/key reference không hợp lệ | Dừng luồng liên quan | Không dùng cấu hình đoán hoặc yếu hơn |

Degraded mode nên giữ những chức năng có thể hoạt động đúng và từ chối rõ ràng các chức năng cần dependency unavailable. Trả lỗi có kiểm soát thường tốt hơn chờ vô hạn hoặc cho phép thao tác không đủ căn cứ.

## 7. Timeout, retry, circuit breaker và bulkhead

Khi config hoặc identity service gặp sự cố, retry không kiểm soát có thể làm outage nặng hơn. Mọi lời gọi cần có timeout hữu hạn và nằm trong deadline đầu-cuối của request.

### 7.1. Timeout budget

Không đặt timeout downstream lớn hơn deadline còn lại của request. Chừa thời gian để xử lý fallback, ghi telemetry và trả response. Với startup, dùng một startup budget riêng để tránh process chờ vô hạn.

### 7.2. Retry có giới hạn

- Chỉ retry lỗi tạm thời có khả năng phục hồi.
- Dùng exponential backoff và jitter.
- Giới hạn attempt count và tổng thời gian retry.
- Không retry validation error, invalid credential hoặc policy denial như thể đó là lỗi mạng.
- Tránh nhiều lớp cùng retry khiến số request tăng theo cấp số nhân.
- Với token/JWKS refresh, dùng single-flight để gộp request cùng mục tiêu.

### 7.3. Circuit breaker

Khi dependency liên tục lỗi, circuit breaker có thể ngăn request tiếp tục chờ và cho hệ thống chuyển sang fallback đã định nghĩa. Half-open probe cần giới hạn để không tạo burst khi dependency vừa phục hồi.

Circuit breaker không thay thế correctness policy. Nếu identity service unavailable, breaker mở không có nghĩa tự động cho phép request.

### 7.4. Bulkhead

Tách tài nguyên cho các call đến config service, identity service và các dependency nghiệp vụ. Nếu identity provider chậm, thread pool hoặc connection pool dành cho luồng này không được làm cạn toàn bộ request worker.

Có thể dùng bounded queue, semaphore, pool riêng và concurrency limit. Theo dõi số request chờ và rejected execution.

### 7.5. Jitter và refresh schedule

Không để mọi instance refresh config, JWKS hoặc token cùng thời điểm. Dùng jitter, refresh trước hạn theo nhóm và cache refresh coalescing. Sau outage, ramp-up có kiểm soát để tránh reconnect storm.

## 8. Caching config, key và identity decision

Cache giảm phụ thuộc network nhưng tạo bài toán freshness. Mỗi loại dữ liệu cần TTL và semantics riêng.

### 8.1. Cache configuration snapshot

Cache immutable snapshot theo revision. Một request lấy snapshot một lần và dùng xuyên suốt. Khi có version mới, validate rồi swap atomically. Nếu fetch thất bại, giữ LKG trong giới hạn đã quy định.

### 8.2. Cache public signing keys

Cache JWKS theo `kid` và metadata của key. Xác minh issuer, algorithm allowlist, key use và validity. Khi unknown `kid`, refresh có giới hạn. Không cho phép token chọn thuật toán yếu hoặc key tùy ý chỉ vì identity service không truy cập được.

### 8.3. Cache introspection/authorization result

Cache decision có TTL ngắn và gắn với subject, audience, scope/resource và policy version. Không dùng một kết quả allow cho resource khác. Quyết định deny cũng có thể cache ngắn để giảm tải, nhưng phải cân nhắc khi quyền vừa được cấp.

### 8.4. Invalidation và revocation

Khi policy hoặc key bị thu hồi, invalidation event có thể bị mất trong outage. Cần có version, TTL, polling hoặc reconciliation để phát hiện drift. Với security-critical revocation, policy có thể yêu cầu fail closed khi không xác minh được freshness.

## 9. Kiểm thử reliability cho configuration dependency

### 9.1. Kịch bản outage lúc startup

1. Khởi động ứng dụng trong môi trường test khi config service không truy cập được.
2. Xác minh bootstrap config được đọc và đúng environment.
3. Kiểm tra LKG có chữ ký/checksum hợp lệ và còn freshness.
4. Xác minh ứng dụng chỉ khởi động nếu các config bắt buộc có mặt.
5. Kiểm tra readiness phản ánh trạng thái degraded và không báo healthy giả.
6. Khôi phục config service và xác minh refresh không tạo restart loop.

### 9.2. Kịch bản runtime outage

- Làm chậm config fetch hoặc ngắt kết nối trong khi traffic đang chạy.
- Xác minh request đang xử lý dùng một snapshot nhất quán.
- Xác minh config LKG không vượt maximum staleness.
- Kiểm tra timeout, retry và circuit breaker.
- Khôi phục service và xác minh version mới được validate/activate nguyên tử.

### 9.3. Kịch bản config sai hoặc không tương thích

- Gửi candidate thiếu field bắt buộc.
- Gửi version schema ứng dụng chưa hỗ trợ.
- Gửi endpoint hoặc range không hợp lệ.
- Gửi revision cũ đến sau revision mới.
- Gửi config thuộc environment khác.

Kết quả mong đợi: candidate bị từ chối, LKG vẫn active, có metric/log rõ và không áp dụng nửa cấu hình.

### 9.4. Kịch bản phục hồi và rollout

Kiểm tra nhiều instance nhận revision theo thứ tự, có thể tạm thời khác version nhưng không phá invariant. Đo config convergence time, số instance còn stale và hành vi khi một instance tải config thất bại.

## 10. Kiểm thử reliability cho identity dependency

### 10.1. Identity service outage

Mô phỏng timeout hoặc network partition tới identity service. Chạy các loại request:

- Request có JWT hợp lệ và public key còn cache.
- Request có JWT với `kid` chưa biết.
- Request có token hết hạn.
- Request dùng opaque token cần introspection.
- Request thực hiện thao tác cần authorization policy mới.
- Request public không cần authentication.

Xác minh từng loại có kết quả theo policy. Không dùng một kết quả “identity unavailable” chung cho mọi request.

### 10.2. JWKS refresh failure

1. Cache một bộ public key hợp lệ.
2. Làm identity/JWKS endpoint unavailable.
3. Gửi token được ký bởi key đã cache.
4. Gửi token có `kid` mới chưa cache.
5. Gửi token hết hạn hoặc sai issuer/audience.
6. Khôi phục JWKS endpoint và kiểm tra refresh.

Kết quả cần xác minh: key đã cache chỉ được dùng theo trust/freshness policy; key mới chưa xác minh không được chấp nhận; token sai hoặc hết hạn vẫn bị từ chối.

### 10.3. Token introspection timeout

Làm chậm hoặc ngắt introspection endpoint. Xác minh:

- Request không chờ vô hạn.
- Không biến timeout thành `active=true`.
- Cache introspection chỉ được dùng trong TTL đã phê duyệt.
- Thao tác nhạy cảm từ chối khi không đủ bằng chứng.
- Các request không cần introspection vẫn hoạt động theo policy.

### 10.4. Authorization policy stale

Thay đổi role hoặc thu hồi quyền trong identity service, sau đó làm mất kết nối trước khi ứng dụng nhận invalidation. Đo thời gian policy stale và xác minh thao tác nhạy cảm không tiếp tục được cho phép vượt giới hạn đã định.

### 10.5. Token expiry và clock skew

Kiểm thử token gần `exp`, `nbf` và thời điểm hệ thống lệch đồng hồ trong giới hạn được định nghĩa. Xác minh clock skew allowance nhỏ, có cấu hình và không làm token hết hạn được chấp nhận quá lâu.

Không kéo dài expiry chỉ vì identity service unavailable. Nếu cần cấp token mới, phải có cơ chế được ủy quyền và bằng chứng xác thực phù hợp.

## 11. Ma trận kịch bản tổng hợp

| Kịch bản | Fault | Kết quả cần xác minh |
|---|---|---|
| Config service unreachable at startup | DNS/connect timeout | Bootstrap/LKG đúng scope; readiness không báo healthy giả |
| Config service slow at runtime | Latency injection | Deadline hữu hạn, request không bị giữ tài nguyên vô hạn |
| Config response invalid | Thiếu field/schema sai | Candidate bị từ chối; LKG vẫn active |
| Config revision out of order | Revision cũ đến muộn | Không rollback nhầm version active |
| Config outage vượt freshness limit | Giữ dependency unavailable | Ứng dụng chuyển degraded/blocked theo policy |
| Identity endpoint unavailable | Network partition | Phân biệt JWT local verify với online introspection |
| Unknown signing key | `kid` chưa cache, JWKS down | Không chấp nhận token không xác minh được |
| Key rotation | Key cũ và mới cùng tồn tại | Refresh/overlap đúng trust policy |
| Token revocation | Introspection unavailable | Không giả định token còn active khi thiếu bằng chứng |
| Authorization change | Role bị thu hồi nhưng cache stale | Stale permission nằm trong giới hạn cho phép |
| Identity recovery | Endpoint trở lại | Refresh có jitter, policy/key convergence và không có burst |
| Shared dependency overload | Nhiều app retry cùng lúc | Circuit breaker, bulkhead và retry budget giới hạn tải |

## 12. Đo SLI/SLO và bằng chứng

Không chỉ đo uptime của config hoặc identity service. Cần đo hành vi ứng dụng và độ chính xác của quyết định.

### 12.1. Metric cho configuration

- Config fetch success/error rate.
- Config fetch latency và timeout rate.
- Active config revision theo instance.
- Config age/staleness và số instance vượt freshness limit.
- Candidate validation/activation failure.
- Config convergence time sau recovery.
- Số request dùng LKG và thời gian dùng LKG.

### 12.2. Metric cho identity

- Authentication success/failure theo loại lỗi.
- Authorization allow/deny và dependency unavailable.
- JWKS fetch success, cache age và unknown `kid` rate.
- Introspection latency/error/timeout.
- Token verification failure theo issuer/audience/expiry/signature.
- Policy cache age và thời gian propagation của revocation.
- Request bị fail closed hoặc degraded do identity outage.

Không ghi token, secret, private key hoặc thông tin xác thực thô vào log/metric label.

### 12.3. Metric nghiệp vụ và reliability

- Goodput của logical operation hoàn tất đúng và đúng hạn.
- p95/p99 latency của luồng phụ thuộc identity/config.
- Tỷ lệ request thất bại do dependency unavailable.
- Số request bị từ chối đúng policy và số quyết định sai (nếu có thể đo qua audit).
- Queue/backlog và resource saturation.
- Thời gian từ khi dependency phục hồi đến khi ứng dụng hội tụ.

### 12.4. Bằng chứng cần lưu

- Run ID, test scenario, commit/config revision và application version.
- Environment, region, identity provider/config endpoint đã dùng.
- Fault type, thời điểm bắt đầu/kết thúc và target scope.
- Config snapshot revision, age, validation và activation result.
- Key ID/metadata cần thiết để tái hiện (không lưu private key hoặc token thô).
- Metric, log, trace và audit event đã loại bỏ dữ liệu nhạy cảm.
- Kết quả từng request class và tiêu chí pass/fail.
- Thời gian phục hồi, convergence và deviation.

## 13. Ví dụ luồng xử lý khi config service tạm thời unavailable

```mermaid
flowchart TD
    A[Ứng dụng cần config] --> B{Config service reachable?}
    B -->|Có| C[Fetch candidate revision]
    C --> D{Validate scope, schema, integrity?}
    D -->|Pass| E[Activate immutable snapshot]
    D -->|Fail| F[Keep last-known-good and alert]
    B -->|Không| G{LKG exists and within freshness limit?}
    G -->|Có| H[Use LKG under its policy]
    G -->|Không| I[Degraded or not ready]
    E --> J[Serve with active revision]
    H --> J
    F --> J
```

Luồng này chỉ áp dụng khi LKG được phép dùng cho cấu hình đang xét. Nếu config liên quan đến trust, authorization hoặc key đã bị thu hồi, policy có thể yêu cầu dừng luồng thay vì tiếp tục với snapshot cũ.

## 14. Ví dụ luồng xác thực khi identity service unavailable

```mermaid
flowchart TD
    A[Request with access token] --> B{Token format?}
    B -->|Signed JWT| C[Verify signature and claims locally]
    C --> D{Known trusted key and valid claims?}
    D -->|No| X[Deny request]
    D -->|Yes| E{Online revocation/policy check required?}
    E -->|No| F[Apply local authorization policy]
    E -->|Yes| G{Identity endpoint reachable?}
    G -->|Yes| H[Introspect or fetch policy]
    G -->|No| I{Approved fresh cached decision?}
    I -->|Yes| F
    I -->|No| X
    B -->|Opaque token| G
    H --> J{Active and authorized?}
    J -->|Yes| F
    J -->|No| X
    F --> K[Allow only if policy permits]
```

Sơ đồ mô tả một cách phân nhánh khái niệm. Quy tắc cuối cùng phải theo giao thức, issuer, token type và security policy của hệ thống. Không được bỏ qua signature, issuer, audience, expiry hoặc authorization chỉ để giữ availability.

## 15. Mẫu cấu hình resilience policy

```yaml
dependency_resilience:
  configuration_service:
    connect_timeout_ms: 300
    request_timeout_ms: 800
    retry:
      max_attempts: 3
      backoff: exponential
      jitter: true
    circuit_breaker:
      enabled: true
      half_open_probe_limit: 1
    last_known_good:
      enabled: true
      max_age_seconds: 900
      require_integrity_check: true
      require_environment_match: true
    activation:
      validate_before_swap: true
      atomic_snapshot: true
  identity_service:
    connect_timeout_ms: 250
    request_timeout_ms: 700
    retry:
      max_attempts: 2
      backoff: exponential
      jitter: true
    jwks:
      cache_enabled: true
      refresh_single_flight: true
      reject_unknown_kid_when_refresh_fails: true
    introspection:
      cache_ttl_seconds: 30
      fail_closed_when_no_valid_result: true
    authorization:
      max_policy_staleness_seconds: 60
      sensitive_actions_require_fresh_policy: true
```

Các con số chỉ minh họa. Timeout, TTL, freshness và retry budget phải dựa trên SLO, token lifetime, key rotation policy, mức độ nhạy cảm và khả năng của dependency. Không sao chép mẫu vào production mà chưa được security/service owner xác minh.

## 16. Quy trình phục hồi sau khi dependency trở lại

### 16.1. Configuration service

1. Xác minh endpoint, TLS, authentication và service health.
2. Bật reconnect theo backoff/jitter; giới hạn số request refresh đồng thời.
3. Tải revision hiện tại và kiểm tra scope, schema, integrity.
4. So sánh với active LKG và xác định thay đổi có breaking không.
5. Activate snapshot mới một cách nguyên tử.
6. Theo dõi số instance đã hội tụ và instance còn stale.
7. Xác minh request dùng đúng revision và không có config mix.
8. Lưu audit và kết quả convergence.

### 16.2. Identity service

1. Xác minh discovery, TLS, issuer và endpoint cần thiết.
2. Refresh JWKS theo single-flight và kiểm tra key metadata.
3. Kiểm tra token mới, token hết hạn và token bị revoke theo test policy.
4. Đồng bộ policy/role/entitlement theo version.
5. Xác minh cache decision cũ hết hạn hoặc được invalidate.
6. Kiểm tra workload credential rotation và thời gian còn lại của token.
7. Quan sát auth latency, error rate và request backlog.
8. Đảm bảo không có luồng nào được mở quyền rộng hơn do fallback tạm thời.

### 16.3. Đóng sự cố

Chỉ đánh dấu dependency recovery hoàn tất khi ứng dụng đã hội tụ, request quan trọng hoạt động, dữ liệu/policy đúng và telemetry trở về vùng baseline. Ghi rõ phần nào đã dùng LKG hoặc cached identity decision trong outage window để phục vụ audit.

## 17. Những sai lầm thường gặp

- **Dùng config cũ vô thời hạn:** có thể tiếp tục áp dụng endpoint hoặc policy đã bị thay đổi.
- **Áp dụng config từng field:** request có thể nhìn thấy tổ hợp cấu hình nửa cũ nửa mới.
- **Dùng default permissive:** outage config biến thành thay đổi bảo mật ngoài ý muốn.
- **Retry không giới hạn:** nhiều ứng dụng cùng làm config/identity service quá tải hơn.
- **Restart loop khi startup:** orchestrator liên tục tạo process mới trong lúc dependency vẫn unavailable.
- **Coi JWT local verification là kiểm tra revocation:** chữ ký hợp lệ không chứng minh quyền chưa bị thu hồi.
- **Chấp nhận token khi JWKS fetch lỗi:** token không có key tin cậy vẫn bị xử lý.
- **Coi introspection timeout là active:** lỗi mạng không phải bằng chứng token hợp lệ.
- **Dùng authorization cache quá lâu:** quyền đã thu hồi vẫn được sử dụng.
- **Fail open cho thao tác nhạy cảm:** tạo quyền truy cập khi không đủ bằng chứng.
- **Không phân biệt public và protected endpoint:** outage identity làm hỏng cả chức năng không cần xác thực.
- **Refresh đồng loạt sau recovery:** tạo reconnect storm và tiếp tục kéo dài outage.
- **Chỉ kiểm tra health endpoint:** không xác minh version, key, policy hoặc hành trình nghiệp vụ.
- **Ghi token/secret vào log:** làm tăng rủi ro lộ thông tin trong lúc điều tra.

## 18. Checklist hoàn thành

- [ ] Đã lập dependency map cho config service và identity service.
- [ ] Đã phân biệt startup failure, runtime outage và recovery.
- [ ] Bootstrap config nhỏ, versioned và đủ để tìm dependency tin cậy.
- [ ] LKG có environment scope, integrity, version và maximum staleness.
- [ ] Dynamic config được validate trước khi activate và swap nguyên tử.
- [ ] Request dùng một config snapshot nhất quán.
- [ ] Đã tách authentication khỏi authorization.
- [ ] JWT verification kiểm tra chữ ký, issuer, audience, expiry và claim cần thiết.
- [ ] JWKS refresh có cache, single-flight và xử lý unknown key an toàn.
- [ ] Introspection timeout không bị hiểu thành token active.
- [ ] Authorization cache có TTL và freshness policy; thao tác nhạy cảm yêu cầu policy phù hợp.
- [ ] Timeout, retry, circuit breaker và bulkhead có giới hạn.
- [ ] Startup/readiness không tạo restart loop hoặc báo healthy giả.
- [ ] Đã kiểm thử outage, latency, config invalid, key rotation, token expiry và revocation.
- [ ] Đã đo config age, policy age, auth latency, goodput và convergence time.
- [ ] Sau recovery đã xác minh config/key/policy đồng bộ và không có quyền bị mở rộng ngoài policy.
- [ ] Bằng chứng được lưu an toàn, không chứa token hoặc secret thô.

Khi configuration service hoặc identity service tạm thời không sẵn sàng, ứng dụng cần biết dữ liệu nào có thể dùng lại, dữ liệu nào đã quá cũ và thao tác nào phải dừng để bảo vệ correctness hoặc security. Bootstrap config, last-known-good có giới hạn, token verification đúng chuẩn, timeout/retry có kiểm soát và kiểm tra convergence sau recovery giúp giảm tác động outage mà không biến fallback thành một lỗ hổng hoặc nguồn lỗi dây chuyền.
