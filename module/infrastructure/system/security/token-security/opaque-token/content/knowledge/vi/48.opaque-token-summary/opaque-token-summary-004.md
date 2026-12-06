# Checklist bảo mật

## 1. Mục đích và cách sử dụng

Checklist này giúp đội phát triển, security reviewer và vận hành đánh giá một hệ thống dùng **opaque access token trong OAuth 2.0** trước khi đưa vào production và trong các đợt rà soát định kỳ. Phạm vi bao gồm Authorization Server (AS), OAuth client, Resource Server (RS), introspection, token lifecycle, cache, dữ liệu, quan sát hệ thống và ứng phó sự cố.

Opaque token không chứa claims công khai để RS tự xác minh như JWT. RS phải dựa vào introspection hoặc một cơ chế xác minh đã được AS ủy quyền và định nghĩa rõ. Dù chuỗi token không thể đọc được, nó vẫn là credential. Với Bearer token, bên nào sở hữu chuỗi token có thể sử dụng nó trong phạm vi và thời gian token còn hiệu lực.

Checklist sử dụng ba mức:

- **MUST:** điều kiện bắt buộc trước khi production. Nếu chưa đạt, phải có quyết định chặn phát hành hoặc ngoại lệ được phê duyệt, giới hạn phạm vi và thời hạn khắc phục.
- **SHOULD:** biện pháp mạnh nên triển khai. Nếu bỏ qua, cần ghi lại lý do và rủi ro còn lại.
- **CONTEXTUAL:** phụ thuộc loại client, dữ liệu, threat model hoặc khả năng của AS. Chọn phương án, ghi rõ lý do và kiểm thử.

Không đánh dấu một mục là đạt chỉ vì có cấu hình. Cần bằng chứng như test, cấu hình triển khai, audit event, runbook, dashboard hoặc kết quả diễn tập.

### 1.1. Thông tin đánh giá

| Trường | Giá trị cần điền |
| --- | --- |
| Hệ thống / API | Tên service và resource |
| Environment | Dev / test / staging / production |
| Issuer | URL issuer đã cấu hình |
| Resource audience | Audience dự kiến của API |
| OAuth clients | Danh sách client và loại client |
| Owner kỹ thuật | Nhóm chịu trách nhiệm AS, client, RS |
| Security reviewer | Người/nhóm phê duyệt |
| Ngày đánh giá | Ngày thực hiện |
| Phiên bản policy | Commit, release hoặc policy version |
| Ngoại lệ đang mở | ID, owner, hạn xử lý và biện pháp bù |

### 1.2. Cách ghi nhận kết quả

Mỗi mục checklist cần có:

1. Trạng thái: **PASS**, **FAIL**, **N/A** hoặc **EXCEPTION**.
2. Bằng chứng có thể kiểm tra lại.
3. Owner chịu trách nhiệm.
4. Hành động khắc phục và thời hạn nếu chưa đạt.

Không ghi access token, refresh token, session cookie, client secret hoặc private key vào bằng chứng. Dùng token synthetic, request ID hoặc fingerprint HMAC có kiểm soát.

## 2. Điều kiện chặn phát hành

Các mục sau là security gate. Một mục FAIL cần được xử lý trước khi production, trừ khi có ngoại lệ được người có thẩm quyền phê duyệt với thời hạn rõ ràng.

| ID | Kiểm tra bắt buộc | Bằng chứng |
| --- | --- | --- |
| G01 | Token chỉ được truyền qua TLS trên mọi hop có credential | TLS configuration, ingress/proxy policy, integration test |
| G02 | RS xác minh token qua introspection của đúng issuer | Cấu hình endpoint và test với AS |
| G03 | RS xác thực chính nó với introspection endpoint | Client authentication/mTLS config và audit |
| G04 | Token inactive, hết hạn hoặc revoked không được chấp nhận | Negative integration tests |
| G05 | RS kiểm tra audience dành cho chính resource | Test sai audience và thiếu audience |
| G06 | Scope được giới hạn theo resource và client; quyền thiếu bị từ chối | Scope matrix và authorization tests |
| G07 | Không có đường fail-open khi introspection thất bại hoặc cache miss | Fault-injection test |
| G08 | Raw token, refresh token, cookie và Authorization header không xuất hiện trong log/trace | Synthetic secret scan qua telemetry |
| G09 | Token và client credentials không được hard-code hoặc commit | Secret scan và deployment config |
| G10 | Có quy trình revoke token/grant/session khi credential bị lộ | Incident runbook và diễn tập |
| G11 | Browser không lưu OAuth token trong Web Storage nếu kiến trúc có BFF | Browser inspection và architecture review |
| G12 | Quyền giải mã token lưu trữ chỉ cấp cho workload cần thiết | KMS/IAM policy và access test |
| G13 | Cache positive có hard TTL, không vượt expiry và đáp ứng revocation freshness | Cache config và revoke propagation test |
| G14 | Không log request/response body nhạy cảm của token/introspection endpoint | Proxy/APM/log redaction tests |
| G15 | Backup, dump và snapshot không để lộ raw credential | Backup policy và restore/access review |

Nếu G01–G15 chưa được chứng minh, trạng thái phát hành là **NOT READY**. Không dùng một test unit đơn lẻ để thay bằng chứng cho toàn bộ đường truyền và vận hành.

## 3. Checklist thiết kế token và cấp phát

### 3.1. Token format và entropy

- [ ] **MUST** Opaque token được sinh bằng CSPRNG của nền tảng hoặc thư viện mật mã chuẩn.
- [ ] **MUST** Token có entropy đủ lớn để không thể đoán thực tế; thiết kế phổ biến dùng ít nhất 128 bit entropy, thường 256 bit cho token ngẫu nhiên.
- [ ] **MUST** Không sinh token từ timestamp, email, user ID, database sequence hoặc giá trị có thể dự đoán.
- [ ] **MUST** Không dùng Base64/encoding như thể đó là encryption.
- [ ] **SHOULD** Token không chứa PII, role, scope hoặc dữ liệu nghiệp vụ ở dạng đọc được.
- [ ] **SHOULD** Có token identifier hoặc lookup strategy nội bộ không làm lộ raw token.
- [ ] **MUST** Token chỉ được cấp cho client và grant đã xác thực, được phép.
- [ ] **MUST** Không ghi raw token vào application log, audit log, trace, metric, URL hoặc support ticket.

**Bằng chứng:** thiết kế token generator, code review, entropy assessment, secret scan và test token không suy ra được từ dữ liệu người dùng.

### 3.2. Access token lifetime

- [ ] **MUST** Có access token lifetime được định nghĩa theo risk, resource và khả năng revoke.
- [ ] **MUST** RS kiểm tra expiry theo dữ liệu introspection đáng tin cậy hoặc trạng thái AS.
- [ ] **MUST** Cache positive không thể kéo dài hiệu lực qua expiry.
- [ ] **SHOULD** Access token ngắn hạn để giảm cửa sổ rủi ro khi bị đánh cắp.
- [ ] **SHOULD** Có giới hạn idle/absolute lifetime cho session và refresh grant.
- [ ] **CONTEXTUAL** Token đặc quyền cao, dữ liệu nhạy cảm hoặc client khó bảo vệ có thể cần lifetime ngắn hơn hoặc sender constraint.

Không chọn lifetime chỉ theo sự tiện lợi của client. Cần tính cả độ trễ revoke, khả năng AS chịu tải, trải nghiệm refresh và hành vi khi AS unavailable.

### 3.3. Token metadata

- [ ] **MUST** Có issuer/resource context xác định; RS biết metadata đến từ AS nào.
- [ ] **MUST** Có audience policy rõ cho từng RS/API.
- [ ] **MUST** Scope được cấp theo least privilege.
- [ ] **MUST** Client identity được xác minh và gắn với token.
- [ ] **SHOULD** Subject, client, grant và session reference đủ để audit/revoke mà không phải lưu PII thừa.
- [ ] **SHOULD** AS chỉ trả introspection metadata cần thiết cho RS caller.
- [ ] **MUST** Các claim mở rộng như tenant, actor hoặc role có nguồn gốc, semantics và policy được tài liệu hóa.
- [ ] **MUST** Không suy ra role/tenant từ chuỗi token hoặc từ dữ liệu request không tin cậy.

**Bằng chứng:** token metadata schema, scope/audience matrix, introspection contract và test claim tampering/omission.

## 4. Checklist Authorization Server

### 4.1. Token issuance và grant

- [ ] **MUST** Chỉ bật OAuth grant phù hợp use case; loại bỏ flow không còn cần.
- [ ] **MUST** Authorization Code flow cho user sign-in dùng PKCE theo best practice hiện hành.
- [ ] **MUST** Redirect URI được so khớp chính xác theo đăng ký; không dùng wildcard rộng.
- [ ] **MUST** Confidential client authenticate bằng phương thức được AS hỗ trợ và cấu hình an toàn.
- [ ] **MUST** Public client không được giả định có thể giữ client secret.
- [ ] **MUST** Client chỉ được xin scope trong allowlist và policy đã phê duyệt.
- [ ] **MUST** AS không cấp scope vượt consent, grant hoặc policy.
- [ ] **SHOULD** Phân biệt user-delegated token và client-credentials token trong metadata/policy.
- [ ] **SHOULD** Token được giới hạn audience theo resource cụ thể.
- [ ] **CONTEXTUAL** Với API cần sender constraint, đánh giá mTLS hoặc DPoP thay cho Bearer-only.

### 4.2. Token storage tại AS

- [ ] **MUST** Persistent store chỉ lưu thông tin cần để introspect, revoke và audit.
- [ ] **SHOULD** Với token ngẫu nhiên entropy cao, lưu digest/HMAC lookup thay vì raw token nếu thiết kế cho phép.
- [ ] **MUST** HMAC lookup key được giữ ngoài database và quản lý bằng KMS/secret manager.
- [ ] **MUST** Có key version/rotation strategy cho digest lookup.
- [ ] **MUST** Database role chỉ cho phép service cần thiết đọc/ghi token records.
- [ ] **MUST** Backup, snapshot, replica và export tuân theo cùng phân loại dữ liệu.
- [ ] **SHOULD** Tách bảng/token store theo issuer hoặc security boundary khi cần.
- [ ] **MUST** Có index/lookup path đáp ứng tải introspection mà không ghi raw token vào query log.
- [ ] **MUST** Record có trạng thái expiry/revocation và liên kết grant/session cần thiết.
- [ ] **SHOULD** Có cleanup/retention policy cho token hết hạn và dữ liệu audit.

Digest không thể khôi phục raw token. Vì vậy AS có thể tra cứu token bằng digest, trong khi OAuth client/BFF cần token gốc để gọi API phải bảo vệ token theo cách có thể giải mã được. Hai yêu cầu lưu trữ này không được đánh đồng.

### 4.3. Introspection endpoint

- [ ] **MUST** Endpoint introspection chỉ truy cập qua TLS.
- [ ] **MUST** Caller RS phải authenticate theo policy, ví dụ client secret được bảo vệ, private_key_jwt hoặc mTLS.
- [ ] **MUST** Chỉ caller được cấp quyền mới được introspect token/resource tương ứng.
- [ ] **MUST** AS xác minh token tồn tại, chưa hết hạn, chưa bị revoke và grant/session còn hợp lệ.
- [ ] **MUST** Token không hợp lệ trả trạng thái inactive theo contract; không tiết lộ lý do nội bộ nhạy cảm cho caller không được phép.
- [ ] **MUST** Response chỉ chứa metadata cần thiết.
- [ ] **SHOULD** Có timeout, connection limit, rate limit và abuse detection.
- [ ] **SHOULD** Có audit cho caller, resource, outcome và latency nhưng không ghi raw token.
- [ ] **MUST** Lỗi database, cache hoặc dependency nội bộ không được biến thành response active.
- [ ] **SHOULD** Có health check và alert riêng cho endpoint introspection.

### 4.4. Revocation tại AS

- [ ] **MUST** Có cách revoke access token và refresh token theo RFC 7009/provider contract.
- [ ] **MUST** Xác định revoke token đơn lẻ có ảnh hưởng tới grant, refresh token family hoặc session hay không.
- [ ] **MUST** Logout và account/session compromise có quy trình thu hồi rõ.
- [ ] **SHOULD** Hỗ trợ revoke toàn bộ grant/session theo subject, client hoặc thiết bị khi cần.
- [ ] **MUST** Revoke commit vào authoritative state trước khi thông báo hoàn tất.
- [ ] **SHOULD** Có event/invalidation để RS và gateway cập nhật cache sớm.
- [ ] **MUST** Event revoke có version/sequence, issuer, token/grant reference và timestamp; không chứa raw token.
- [ ] **MUST** Event consumer xử lý duplicate, retry, ordering và stale event an toàn.
- [ ] **SHOULD** Đo revoke propagation end-to-end và đặt SLO.

## 5. Checklist OAuth client và BFF

### 5.1. Browser và SPA

- [ ] **MUST** Dùng Authorization Code + PKCE cho SPA/native public client theo kiến trúc OAuth hiện hành.
- [ ] **SHOULD** Ưu tiên BFF để giữ access/refresh token ở server side khi sản phẩm phù hợp.
- [ ] **MUST** Không lưu access token/refresh token trong URL, query string hoặc fragment để truyền tới API.
- [ ] **MUST** Không đưa token vào localStorage hoặc sessionStorage nếu có phương án an toàn hơn.
- [ ] **MUST** Có CSP, output encoding, dependency hygiene và XSS controls phù hợp.
- [ ] **MUST** Không trả OAuth token vào HTML bootstrap payload, browser console hoặc frontend error report.
- [ ] **CONTEXTUAL** Nếu SPA giữ access token trong memory, chấp nhận rõ rằng XSS vẫn có thể sử dụng token trong phiên hoạt động.
- [ ] **MUST** CORS allowlist cụ thể; không dùng wildcard origin cùng credentials.
- [ ] **MUST** Không coi CORS là cơ chế authentication hoặc CSRF defense.

### 5.2. BFF session

- [ ] **MUST** Browser chỉ nhận session identifier của BFF, không nhận OAuth access/refresh token.
- [ ] **MUST** Session cookie có HttpOnly và Secure.
- [ ] **MUST** SameSite được chọn theo login/redirect flow và CSRF threat model.
- [ ] **SHOULD** Dùng host-only cookie và phạm vi Domain/Path hẹp nhất có thể.
- [ ] **MUST** Session ID được rotate sau login và privilege elevation.
- [ ] **MUST** Có idle timeout và absolute timeout.
- [ ] **MUST** Bật CSRF protection cho request được xác thực bằng cookie.
- [ ] **MUST** Logout invalidate session server-side và xóa cookie với thuộc tính phù hợp.
- [ ] **SHOULD** Có giới hạn concurrent sessions hoặc session/device management theo risk.
- [ ] **MUST** Không đưa session ID vào URL hoặc log.

HttpOnly giảm khả năng JavaScript đọc cookie, nhưng không ngăn XSS gửi request từ origin đã bị compromise. SameSite cũng không thay thế toàn bộ CSRF design.

### 5.3. Lưu OAuth token tại BFF/backend client

- [ ] **MUST** Token cần persistence được mã hóa trước khi lưu.
- [ ] **SHOULD** Dùng envelope encryption/AEAD với key được quản lý bởi KMS.
- [ ] **MUST** Key material không nằm chung database với ciphertext.
- [ ] **MUST** Chỉ workload cần thiết được quyền decrypt.
- [ ] **MUST** Không dùng cùng key cho encryption, HMAC lookup, signing và client authentication.
- [ ] **MUST** Nonce/IV tuân thủ yêu cầu uniqueness của thuật toán.
- [ ] **SHOULD** Giải mã token trong phạm vi xử lý request và giảm thời gian plaintext tồn tại trong memory.
- [ ] **MUST** Không ghi token vào temp file, command line, heap dump không kiểm soát hoặc debug output.
- [ ] **MUST** Refresh token có bảo vệ ít nhất tương đương access token, thường nghiêm ngặt hơn.
- [ ] **SHOULD** Có concurrency control cho refresh để tránh nhiều request cùng rotate một token.
- [ ] **MUST** Có cleanup authorized-client record khi logout/revoke theo policy.

### 5.4. Native mobile và desktop

- [ ] **MUST** Dùng secure storage do hệ điều hành cung cấp như Keychain/Keystore/credential vault.
- [ ] **MUST** Không lưu token plaintext trong shared preferences, file cấu hình hoặc log.
- [ ] **SHOULD** Đánh giá backup, device migration, reinstall, rooted/jailbroken device và screen lock.
- [ ] **MUST** Không đóng gói encryption key tĩnh trong app binary với giả định người dùng không thể trích xuất.
- [ ] **SHOULD** Có remote session/token revoke khi thiết bị bị mất hoặc người dùng yêu cầu logout toàn thiết bị.

## 6. Checklist Resource Server

### 6.1. Token reception và transport

- [ ] **MUST** Nhận Bearer token qua Authorization header theo contract.
- [ ] **MUST** Từ chối token trong query parameter/path.
- [ ] **MUST** TLS được áp dụng tới boundary tin cậy; proxy hop nội bộ cũng phải có bảo vệ phù hợp.
- [ ] **MUST** Không forward Bearer token tới host/redirect target không được phép.
- [ ] **SHOULD** Reject malformed/duplicate Authorization header theo parser/proxy policy.
- [ ] **MUST** Không chấp nhận token từ header tùy ý do ứng dụng tự đặt nếu không có contract.
- [ ] **MUST** Không ghi token vào access log của ingress, gateway hoặc application.

### 6.2. Introspection client

- [ ] **MUST** Endpoint introspection là cấu hình tin cậy, không lấy từ request.
- [ ] **MUST** RS authenticate caller bằng credential riêng; không dùng user access token làm client secret.
- [ ] **MUST** Validate TLS certificate và hostname; không dùng trust-all TLS.
- [ ] **SHOULD** Có connect/read timeout, connection pool và giới hạn concurrency.
- [ ] **SHOULD** Retry chỉ với điều kiện an toàn, giới hạn số lần và có backoff/jitter.
- [ ] **MUST** Không retry vô hạn hoặc làm tăng tải AS khi AS đang lỗi.
- [ ] **MUST** Introspection failure không tạo principal active.
- [ ] **SHOULD** Có circuit breaker/bulkhead theo dependency policy.
- [ ] **MUST** Tách metrics invalid-token khỏi dependency-error.

### 6.3. Introspection response validation

- [ ] **MUST** Chỉ tin response từ endpoint và caller-authenticated channel đã cấu hình.
- [ ] **MUST** Kiểm tra active là Boolean true trước khi tạo authenticated principal.
- [ ] **MUST** Kiểm tra expiry nếu AS cung cấp và contract yêu cầu RS enforce.
- [ ] **MUST** Kiểm tra issuer/resource context theo policy.
- [ ] **MUST** Kiểm tra audience khớp resource hiện tại.
- [ ] **MUST** Scope thiếu hoặc không được nhận diện không tạo quyền.
- [ ] **MUST** Claim sai kiểu được xử lý deny-safe.
- [ ] **SHOULD** Validate response schema và giới hạn kích thước response.
- [ ] **MUST** Không sử dụng response cũ quá freshness boundary.
- [ ] **MUST** Không tự decode opaque token thành JWT.

### 6.4. Authorization policy

- [ ] **MUST** Có scope matrix theo resource, client và hành động.
- [ ] **MUST** Ánh xạ scope sang authority bằng allowlist.
- [ ] **MUST** Scope không tự động bao hàm nhau trừ khi policy ghi rõ.
- [ ] **MUST** Phân biệt scope, authority, role và object-level permission.
- [ ] **MUST** Không map scope thành role đặc quyền chỉ dựa vào tên.
- [ ] **MUST** Endpoint nhạy cảm yêu cầu authority tối thiểu.
- [ ] **SHOULD** Dùng method security cho service operation nhạy cảm.
- [ ] **MUST** Kiểm tra tenant, ownership và object state tại domain layer.
- [ ] **MUST** Phân biệt user-delegated và client-credentials principal khi nghiệp vụ yêu cầu.
- [ ] **MUST** Không lấy quyền từ request body/header/query do client tự khai báo.

## 7. Checklist scope, audience và tenant

### 7.1. Scope

- [ ] Mỗi scope có định nghĩa, owner và resource context.
- [ ] Tên scope ổn định, có naming convention.
- [ ] Scope chỉ cấp cho client/grant cần dùng.
- [ ] Scope nhạy cảm có approval/consent hoặc policy riêng.
- [ ] Có test scope thiếu, lạ, duplicate và gần giống.
- [ ] RS không cấp quyền từ scope không nằm trong allowlist.
- [ ] Scope mapping được review như thay đổi security policy.
- [ ] Có quy trình deprecate/retire scope cũ.
- [ ] Scope không chứa dữ liệu cá nhân hoặc business secret.

### 7.2. Audience

- [ ] Mỗi API có audience identifier rõ ràng.
- [ ] AS cấp audience đúng cho token.
- [ ] RS từ chối token thiếu hoặc sai audience theo policy.
- [ ] Không suy ra audience chỉ từ hostname hoặc path của request.
- [ ] Token có nhiều audience chỉ được chấp nhận nếu resource policy cho phép.
- [ ] Cache introspection được phân vùng theo resource/caller context khi response khác nhau.
- [ ] Có test token của API A được gửi tới API B.
- [ ] Có kiểm soát audience trong API gateway và service mesh nếu các lớp đó cũng authorize.

### 7.3. Tenant và object authorization

- [ ] Tenant identity đến từ claim/identity đã xác minh, không phải input tự khai báo.
- [ ] Tenant claim có issuer, semantics và lifecycle được tài liệu hóa.
- [ ] Query dữ liệu có tenant predicate hoặc row-level policy tương đương.
- [ ] IDOR/BOLA được kiểm tra bằng test truy cập object của tenant khác.
- [ ] Background job và async consumer cũng enforce tenant/object boundary.
- [ ] Admin/support access có policy riêng, audit và giới hạn.
- [ ] Không coi scope rộng là quyền truy cập mọi tenant.

## 8. Checklist expiry, refresh và revocation

### 8.1. Expiry

- [ ] AS phát hành expiry phù hợp với risk.
- [ ] RS từ chối token hết hạn.
- [ ] Positive cache TTL không vượt thời gian còn lại của token.
- [ ] Clock synchronization được giám sát trên AS, RS và cache.
- [ ] Có clock-skew allowance được định nghĩa, giới hạn và test.
- [ ] Không cho phép client kéo dài expiry bằng request parameter.
- [ ] Có policy cho token sắp hết hạn khi request đang chạy.

### 8.2. Refresh token

- [ ] Refresh token chỉ được gửi tới AS token endpoint.
- [ ] Refresh token được lưu trữ an toàn và không gửi tới RS.
- [ ] Có rotation nếu AS hỗ trợ và threat model yêu cầu.
- [ ] Có reuse detection cho refresh token đã rotate.
- [ ] Reuse response có thể revoke token family/grant theo policy.
- [ ] Có absolute lifetime và inactivity timeout.
- [ ] Refresh token gắn với client/grant/session phù hợp.
- [ ] Có test concurrent refresh và lost-response/retry case.
- [ ] Không log refresh request/response.

### 8.3. Revocation

- [ ] Có revoke token đơn lẻ và revoke grant/session theo nhu cầu.
- [ ] Revoke access token, refresh token và token family có semantics rõ.
- [ ] Logout local không bị nhầm với revoke tại AS.
- [ ] AS commit authoritative revoke state trước khi báo thành công.
- [ ] RS cache có hard TTL và invalidation path.
- [ ] Có test token bị revoke trong lúc cache positive.
- [ ] Đo thời gian revoke tới deny trên mọi RS liên quan.
- [ ] Có kế hoạch khi event revoke bị mất, trễ, lặp hoặc sai thứ tự.
- [ ] Có revoke-all/session compromise runbook.

## 9. Checklist introspection caching

Cache có thể giảm tải AS và giảm latency, nhưng positive cache cũng tạo khoảng trễ giữa revoke và deny.

- [ ] **MUST** Có lý do rõ ràng cho việc bật cache.
- [ ] **MUST** Positive TTL không vượt expiry của token.
- [ ] **MUST** Positive TTL đáp ứng revocation freshness SLO.
- [ ] **MUST** Không dùng sliding TTL để giữ active vô hạn.
- [ ] **MUST** Cache key không chứa raw token.
- [ ] **SHOULD** Dùng HMAC fingerprint với key riêng để tạo cache key.
- [ ] **MUST** Phân biệt issuer, audience/resource và caller context nếu cần.
- [ ] **MUST** Cache inactive response theo TTL ngắn, có kiểm soát và không biến lỗi dependency thành inactive.
- [ ] **MUST** Không cache exception/timeout thành kết quả token invalid.
- [ ] **SHOULD** Có invalidation event và xử lý event idempotent.
- [ ] **MUST** Có behavior xác định khi cache unavailable.
- [ ] **MUST** Cache miss khi AS unavailable không được tạo authentication thành công.
- [ ] **SHOULD** Theo dõi hit ratio, stale decision, eviction và memory pressure.
- [ ] **MUST** Test race giữa revoke, cache fill và concurrent request.
- [ ] **SHOULD** Có cách flush/invalidate cache trong incident response.

### 9.1. Công thức freshness

Nếu positive cache có TTL tối đa là T và event invalidation có thể trễ D, thời gian RS tiếp tục chấp nhận token sau revoke có thể bị chi phối bởi TTL còn lại, độ trễ event và in-flight request. Hệ thống cần đo worst-case thực tế, không chỉ lấy TTL trên cấu hình làm con số cam kết.

Một mục tiêu đơn giản có thể diễn đạt:

\[
\text{revocation delay} \leq \text{freshness SLO}
\]

Giá trị SLO phải xuất phát từ risk và được chứng minh bằng test/telemetry. Với thao tác có rủi ro cao, cân nhắc không cache positive hoặc dùng invalidation mạnh hơn.

## 10. Checklist replay protection và token binding

- [ ] Xác định rõ hệ thống đang dùng Bearer token hay sender-constrained token.
- [ ] Với Bearer token, thừa nhận rằng token bị đánh cắp có thể được replay cho tới khi hết hạn/revoke.
- [ ] TLS được dùng để bảo vệ token trên đường truyền.
- [ ] Access token không xuất hiện trong URL hoặc referrer.
- [ ] Client không gửi token tới origin ngoài allowlist.
- [ ] Với risk phù hợp, đánh giá mTLS-bound access token.
- [ ] Với public client và use case phù hợp, đánh giá DPoP.
- [ ] RS xác minh proof/binding theo đúng RFC và AS contract nếu sử dụng.
- [ ] DPoP proof có kiểm tra method, URI, timestamp, nonce và replay theo profile.
- [ ] mTLS certificate binding được xác minh ở đúng TLS termination boundary.
- [ ] Không tuyên bố opaque token tự có replay protection chỉ vì token không đọc được.
- [ ] Có test replay proof/token theo cơ chế binding đã chọn.
- [ ] Có kế hoạch certificate/key rotation và thiết bị mất khóa.

Sender constraint làm giảm khả năng dùng token bị đánh cắp độc lập, nhưng không thay thế expiry, scope, audience, revocation hoặc endpoint authorization.

## 11. Checklist bảo vệ dữ liệu và secret

### 11.1. Data at rest

- [ ] Database, cache, backup và snapshot được phân loại dữ liệu.
- [ ] AS lưu digest/HMAC lookup khi phù hợp.
- [ ] BFF lưu token ciphertext nếu cần persistence.
- [ ] Encryption dùng AEAD và thư viện chuẩn.
- [ ] Key tách khỏi ciphertext/database.
- [ ] KMS policy giới hạn workload và operation.
- [ ] Có key version, rotation và retirement plan.
- [ ] Có kiểm soát export, dump, replica và support access.
- [ ] Có retention/deletion policy cho token metadata và audit.
- [ ] Restore backup được thử trong môi trường cô lập.

### 11.2. Secrets và workload identity

- [ ] Client secret/private key không hard-code trong source, image hoặc repo.
- [ ] Secret được phân tách theo service và environment.
- [ ] Dùng workload identity/secret manager khi nền tảng hỗ trợ.
- [ ] Quyền đọc secret theo least privilege.
- [ ] Có rotation/revocation process cho client credentials.
- [ ] Private key/certificate có owner, expiry alert và rotation window.
- [ ] Không truyền secret trong command line hoặc in environment ra log.
- [ ] Audit truy cập secret và KMS decrypt operation.
- [ ] Có quy trình xử lý khi secret store/KMS unavailable.

### 11.3. Data minimization

- [ ] Introspection response chỉ trả claim RS cần.
- [ ] Không đưa PII vào token nếu không cần.
- [ ] Subject/tenant reference được giới hạn trong log/dashboard.
- [ ] Audit retention phù hợp privacy/legal policy.
- [ ] Không dùng token hoặc fingerprint làm analytics identity ngoài mục đích bảo mật.

## 12. Checklist logging, tracing và monitoring

- [ ] Redact Authorization header tại ingress, gateway, service, APM và trace collector.
- [ ] Redact access_token, refresh_token, client_secret và cookie.
- [ ] Redact token endpoint form body và introspection request body.
- [ ] Kiểm tra cả success, 4xx, 5xx, timeout và exception path.
- [ ] Không log toàn bộ security principal nếu principal chứa sensitive attributes.
- [ ] Có correlation ID để điều tra mà không cần raw token.
- [ ] Fingerprint HMAC chỉ dùng khi thực sự cần correlation, có key riêng và retention giới hạn.
- [ ] Không dùng token/fingerprint/subject làm metric label có cardinality cao.
- [ ] Theo dõi introspection latency, error rate, timeout và active/inactive ratio.
- [ ] Theo dõi 401, 403 và dependency 5xx riêng biệt.
- [ ] Theo dõi audience mismatch, scope denial và mapping version.
- [ ] Theo dõi cache hit/miss, stale decision và revoke propagation.
- [ ] Alert khi introspection error tăng, AS latency cao hoặc revoke freshness vượt SLO.
- [ ] Có dashboard phân biệt lỗi token, lỗi authorization và lỗi dependency.

### 12.1. Ví dụ log an toàn

~~~text
event=token_introspection
issuer=company-as
resource=orders-api
client_id=orders-bff
result=active
latency_ms=18
request_id=correlation-123
~~~

Không ghi raw token, Authorization header hoặc response đầy đủ. Chỉ thêm subject reference nếu use case audit yêu cầu và policy dữ liệu cho phép.

## 13. Checklist resilience và failure semantics

- [ ] AS introspection endpoint có SLO/availability objective.
- [ ] RS có timeout ngắn phù hợp request budget.
- [ ] Connection pool/concurrency được giới hạn để tránh cạn tài nguyên.
- [ ] Retry có giới hạn, backoff và jitter; không retry mọi lỗi vô điều kiện.
- [ ] Circuit breaker/bulkhead không làm ảnh hưởng toàn bộ request processing.
- [ ] AS database/cache failure không tạo active response.
- [ ] RS cache miss + AS unavailable không fail open.
- [ ] Cached positive chỉ được dùng trong freshness contract.
- [ ] Dependency unavailable được phân biệt với invalid token trong metrics và logs.
- [ ] API gateway không biến 5xx introspection dependency thành 401 giả nếu điều đó làm sai semantics vận hành.
- [ ] Client nhận response phù hợp API contract; không lộ chi tiết nội bộ AS.
- [ ] Có test AS latency, timeout, connection reset, malformed response và 5xx.
- [ ] Có load test introspection khi token cache cold.
- [ ] Có capacity plan cho login burst, refresh burst và revoke storm.
- [ ] Có quy trình degraded mode được security owner phê duyệt.

### 13.1. Phân biệt lỗi

| Tình huống | Ý nghĩa | Hành vi bảo mật |
| --- | --- | --- |
| Token inactive/invalid | AS xác nhận token không active | Không xác thực; thường trả 401 |
| Active nhưng thiếu scope | Authentication hợp lệ, quyền không đủ | Từ chối authorization; thường trả 403 |
| Sai audience | Token không dành cho resource này | Reject token cho resource |
| Introspection timeout/5xx | Không xác định được trạng thái hiện tại | Không fail open; báo dependency failure theo API policy |
| Cache miss khi AS unavailable | Không có bằng chứng mới để xác thực | Không tạo principal active |
| Cache positive còn hạn theo SLO | Có quyết định gần đây được phép dùng | Chỉ chấp nhận trong hard freshness bound |

## 14. Checklist multi-resource và multi-tenant

- [ ] Mỗi RS có audience và policy riêng.
- [ ] RS credential không được dùng rộng hơn mức cần thiết.
- [ ] AS phân quyền introspection caller theo resource/client context.
- [ ] Token dành cho API A không được chấp nhận mặc định ở API B.
- [ ] Cache key phân biệt resource và issuer.
- [ ] Không chia sẻ authority mapping giữa resource khác semantics.
- [ ] Tenant context được xác minh từ AS hoặc identity service tin cậy.
- [ ] Repository/query có tenant boundary.
- [ ] Cross-tenant access có negative test.
- [ ] Admin cross-tenant capability có policy và audit riêng.
- [ ] Event revoke được phân phối tới mọi region/RS liên quan.
- [ ] DR/failover không làm mất trạng thái revoke đã commit.
- [ ] Có test consistency khi replica lag hoặc event bus chậm.
- [ ] Có owner rõ cho từng issuer, client, resource và tenant policy.

## 15. Checklist kiểm thử bảo mật

### 15.1. Token issuance và validation

- [ ] Token hợp lệ, active, đúng audience và scope.
- [ ] Token không tồn tại.
- [ ] Token bị sửa một ký tự.
- [ ] Token hết hạn.
- [ ] Token bị revoke.
- [ ] Token từ issuer khác.
- [ ] Token có audience khác hoặc thiếu audience.
- [ ] Token thiếu scope.
- [ ] Token có scope lạ.
- [ ] Token có metadata sai kiểu hoặc thiếu field cần thiết.
- [ ] Token dùng bởi client không được phép.

### 15.2. Cache và failure

- [ ] Positive cache TTL nhỏ hơn hoặc bằng thời gian còn lại của token.
- [ ] Revoke trong khi positive cache còn hiệu lực.
- [ ] Event invalidation đến trễ, duplicate hoặc out-of-order.
- [ ] Cache unavailable.
- [ ] AS timeout, 5xx, connection reset.
- [ ] Cache cold dưới tải cao.
- [ ] Race giữa cache fill và revoke.
- [ ] Clock skew và token gần expiry.
- [ ] Không có fail-open path khi exception xảy ra.

### 15.3. Authorization và domain

- [ ] Mỗi endpoint kiểm tra authority tối thiểu.
- [ ] Scope write không tự cấp read/approve nếu policy không quy định.
- [ ] Scope lạ không tạo quyền.
- [ ] Tenant khác bị từ chối.
- [ ] Object không thuộc subject/tenant bị từ chối.
- [ ] User token và client-credentials token đi đúng policy.
- [ ] Role claim không được map nếu chưa có contract.
- [ ] Async job và background task enforce policy cần thiết.

### 15.4. Leakage và storage

- [ ] Synthetic token không xuất hiện trong application logs.
- [ ] Synthetic token không xuất hiện trong proxy/gateway logs.
- [ ] Token không xuất hiện trong APM/trace.
- [ ] Token không xuất hiện trong exception report.
- [ ] Token không xuất hiện trong browser history/URL.
- [ ] Token không xuất hiện trong localStorage/sessionStorage khi dùng BFF.
- [ ] DB dump AS không chứa raw token.
- [ ] BFF authorized-client dump chỉ có ciphertext.
- [ ] Backup/snapshot không chứa plaintext credential.
- [ ] Unauthorized workload không decrypt được token.
- [ ] KMS rotation không làm mất khả năng xử lý token còn sống ngoài kế hoạch.

## 16. Checklist triển khai và thay đổi

### 16.1. Trước deploy

- [ ] Security review scope/audience matrix hoàn tất.
- [ ] Introspection endpoint, issuer và RS credential đã cấu hình đúng environment.
- [ ] TLS certificate/hostname validation được bật.
- [ ] Secret được cấp qua secret manager/workload identity.
- [ ] Timeout, pool, retry và circuit breaker đã cấu hình.
- [ ] Cache TTL và revocation freshness đã phê duyệt.
- [ ] Log redaction đã kiểm tra ở mọi hop.
- [ ] Dashboard và alert đã hoạt động.
- [ ] Rollback plan và owner đã xác định.
- [ ] Synthetic integration tests chạy thành công.

### 16.2. Khi thay đổi scope/audience

- [ ] Xác định client và RS bị ảnh hưởng.
- [ ] Thay đổi AS policy trước hoặc theo thứ tự tương thích.
- [ ] Thay đổi RS mapping và test trước khi phát token mới.
- [ ] Không vô tình cấp audience rộng hơn.
- [ ] Kiểm tra consent/approval cho scope mới.
- [ ] Có deprecation window cho scope cũ nếu cần.
- [ ] Theo dõi token cũ trong thời gian chuyển đổi.
- [ ] Có kế hoạch revoke hoặc để token cũ hết hạn.
- [ ] Ghi lại policy version và quyết định review.

### 16.3. Khi thay đổi key/client credential

- [ ] Có overlap window cho rotation nếu cần.
- [ ] Có cách nhận diện key version.
- [ ] Test token đang active trong quá trình rotation.
- [ ] Có rollback/retire plan cho key cũ.
- [ ] Rotate credential của mọi workload bị ảnh hưởng.
- [ ] Audit lần sử dụng cuối của credential cũ.
- [ ] Không ghi key/secret vào change ticket.

## 17. Checklist vận hành định kỳ

### Hàng ngày hoặc theo ca trực

- [ ] Kiểm tra introspection availability, latency và error rate.
- [ ] Kiểm tra alert revoke freshness và cache failure.
- [ ] Kiểm tra lỗi 401/403/5xx bất thường.
- [ ] Kiểm tra access log/telemetry redaction sau deploy.
- [ ] Kiểm tra certificate/secret sắp hết hạn nếu có cảnh báo.

### Hàng tuần

- [ ] Review client mới, scope mới và audience mới.
- [ ] Review introspection caller và client credential access.
- [ ] Review cache hit/miss, stale decision và AS capacity.
- [ ] Kiểm tra token leakage findings và incident ticket.
- [ ] Kiểm tra token/authorized-client cleanup và retention job.

### Hàng tháng hoặc theo policy

- [ ] Review scope grants theo least privilege.
- [ ] Review workload identity, KMS policy và secret access.
- [ ] Review key rotation status và certificate lifecycle.
- [ ] Kiểm tra backup/restore và quyền truy cập snapshot.
- [ ] Diễn tập revoke token/session và đo propagation.
- [ ] Review exception/risk acceptance còn mở.
- [ ] Xác nhận owner và contact vận hành của AS/RS/client.

Tần suất cần được điều chỉnh theo mức độ nhạy cảm, thay đổi hệ thống và nghĩa vụ compliance.

## 18. Runbook rút gọn khi nghi ngờ token bị lộ

1. **Contain:** giới hạn quyền truy cập log/ticket/artifact đang chứa credential; ngừng phát tán bản sao.
2. **Identify:** dùng audit reference an toàn để xác định issuer, client, grant, subject/resource và khoảng thời gian.
3. **Revoke:** revoke token, refresh family, grant hoặc session theo blast radius.
4. **Invalidate:** xóa session BFF và invalidation cache ở gateway/RS theo cơ chế đã định nghĩa.
5. **Rotate:** rotate client secret, private key hoặc encryption key nếu credential/key liên quan bị lộ.
6. **Investigate:** kiểm tra request/audit history để xác định resource và hành động đã thực hiện.
7. **Verify:** xác nhận các RS liên quan từ chối token trong freshness SLO.
8. **Recover:** cấp lại credential qua flow hợp lệ; yêu cầu reauthentication/reauthorization khi cần.
9. **Document:** ghi root cause, blast radius, timeline, owner và remediation.
10. **Improve:** bổ sung test/alert/guardrail để ngăn tái diễn.

Không copy raw token vào incident channel. Dùng token reference/fingerprint đã được kiểm soát; nếu cần bảo toàn bằng chứng, tuân theo incident evidence handling policy.

### 18.1. Bằng chứng đóng incident

- [ ] Token/grant/session liên quan đã revoke hoặc hết hạn.
- [ ] Refresh token family đã được xử lý theo policy.
- [ ] Cache positive đã bị invalidate hoặc hết hard TTL.
- [ ] Mọi RS liên quan đã từ chối token.
- [ ] Credential/key liên quan đã rotate nếu cần.
- [ ] Telemetry/ticket đã được hạn chế hoặc xử lý theo retention/legal hold.
- [ ] Không còn dấu hiệu sử dụng trái phép trong observation window.
- [ ] Root cause và remediation có owner/deadline.

## 19. Mẫu kết quả đánh giá

~~~text
SYSTEM:
ENVIRONMENT:
ISSUER:
RESOURCE AUDIENCE:
REVIEW DATE:
REVIEWER:
POLICY VERSION:

GATE RESULT:
[ ] READY
[ ] NOT READY
[ ] READY WITH APPROVED EXCEPTIONS

MUST ITEMS:
PASS:
FAIL:
N/A:
EXCEPTION:

TOP RISKS:
1.
2.
3.

REMEDIATION:
- Finding:
  Owner:
  Due date:
  Compensating control:
  Evidence:

APPROVAL:
Security owner:
Service owner:
Operations owner:
Decision date:
~~~

Không ghi token thật hoặc secret vào mẫu. Liên kết bằng chứng qua hệ thống quản lý thay đổi/kiểm thử đã được kiểm soát quyền truy cập.

## 20. Tiêu chí kết thúc đánh giá

Một hệ thống chỉ được đánh dấu **READY** khi:

- Tất cả gate MUST có bằng chứng PASS hoặc ngoại lệ được phê duyệt hợp lệ.
- AS, client và RS có owner và contract rõ ràng.
- Token issuance, introspection, audience, scope, expiry và revocation được kiểm thử.
- Cache/failure behavior phù hợp freshness SLO và không fail open.
- Token được bảo vệ khi truyền, lưu, xử lý và xóa.
- Browser/session và client credential có threat model phù hợp.
- Log/trace/backup/KMS đã được kiểm tra rò rỉ.
- Có dashboard, alert, runbook và diễn tập revoke.
- Các rủi ro còn lại có owner, deadline và biện pháp bù.
- Security owner và service owner chấp thuận kết quả.

**NOT READY** nếu có bất kỳ đường nào chấp nhận token không xác minh được, vượt audience/scope, kéo dài qua expiry, fail-open khi AS lỗi hoặc làm lộ raw credential mà chưa có biện pháp kiểm soát được phê duyệt.

## 21. Tài liệu tiêu chuẩn và tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, grants, access token và refresh token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách sử dụng Bearer token và các rủi ro bảo mật.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint và semantics thu hồi.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection request/response và trạng thái active.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị bảo mật OAuth hiện hành.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): bảo vệ Authorization Code flow.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained token và proof of possession.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication và certificate-bound token.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): các lưu ý bảo mật OAuth.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): quản lý vòng đời secret.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): mã hóa dữ liệu và quản lý khóa.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle và cookie.
- [Spring Security — OAuth 2.0 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): cấu hình introspection và opaque token.
- [Spring Security — Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html): authority và authorization policy.

