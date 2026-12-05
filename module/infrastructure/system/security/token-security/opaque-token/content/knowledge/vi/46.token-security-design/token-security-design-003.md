# Chọn thời hạn cho opaque access token an toàn

Thời hạn của access token quyết định credential có thể được sử dụng trong bao lâu trước khi AS tự xem nó hết hiệu lực. Chọn thời hạn quá dài làm tăng khoảng thời gian kẻ tấn công có thể dùng token bị lộ; chọn quá ngắn làm tăng số lần cấp token, refresh, introspection và nguy cơ gián đoạn khi Authorization Server (AS) gặp sự cố.

Với **opaque access token**, token thường là một chuỗi tham chiếu ngẫu nhiên; trạng thái và metadata như thời điểm cấp, thời điểm hết hạn, subject, client, scope, audience và trạng thái revoke được AS quản lý phía server. Resource Server (RS) xác minh token bằng introspection theo RFC 7662. Cơ chế này giúp AS có thể thu hồi token trước hạn, nhưng hiệu quả thu hồi phụ thuộc vào việc RS introspect lại thường xuyên đến đâu và cache positive được giữ trong bao lâu.

Bài **“Chọn thời hạn”** thuộc chương **Thiết kế token security** của mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Bài trình bày cách chọn access-token lifetime theo mức độ rủi ro, phân biệt access token với refresh token và session lifetime, tính giới hạn cache/revocation, xử lý clock skew, cân bằng tải AS, cấu hình Resource Server, kiểm thử, quan sát và vận hành.

**Không có một con số TTL đúng cho mọi hệ thống.** Thời hạn phải xuất phát từ threat model, độ nhạy của resource, quyền được cấp, khả năng phát hiện/thu hồi token bị lộ, giới hạn chấp nhận stale authorization và năng lực phục hồi của AS. OAuth 2.0 không quy định một access-token lifetime cố định áp dụng cho mọi deployment.

## 1. Thời hạn token giải quyết vấn đề gì?

### 1.1. Access-token lifetime là một giới hạn rủi ro

Access token là credential được client gửi tới Resource Server. Nếu token bị sao chép từ memory, log, browser extension, crash dump, proxy trace, CI output hoặc thiết bị bị mất, người có token có thể sử dụng nó trong phạm vi scope/resource cho phép cho tới khi token hết hạn, bị revoke hoặc bị một cơ chế bảo vệ khác chặn.

Thời hạn ngắn giúp giới hạn thời gian sử dụng của một credential bị lộ. Nó không ngăn token bị đánh cắp, không ngăn replay trong thời gian token còn active và không thay thế TLS, least privilege, sender-constraining hoặc secret hygiene.

### 1.2. TTL không phải toàn bộ thời gian phiên đăng nhập

Cần phân biệt:

| Khái niệm | Ý nghĩa | Ai quản lý chính |
| --- | --- | --- |
| Access-token lifetime | Khoảng thời gian access token được chấp nhận | AS và RS theo contract |
| Refresh-token lifetime | Khoảng thời gian refresh credential có thể dùng để xin access token mới | AS |
| Login/session lifetime | Thời gian phiên xác thực của user được duy trì | Identity/session system |
| Idle timeout | Thời gian không hoạt động trước khi session/credential bị hết hạn | AS/session policy |
| Absolute session lifetime | Giới hạn tổng thời gian phiên dù user vẫn hoạt động | AS/session policy |
| Introspection cache TTL | Thời gian RS tái sử dụng kết quả xác minh | RS/cache |
| Revocation propagation time | Thời gian từ khi revoke tới khi mọi enforcement point từ chối | AS, event/cache, RS |

Ví dụ: user có phiên đăng nhập tối đa 8 giờ, access token sống 10 phút và refresh token có idle timeout 30 phút cùng absolute lifetime 8 giờ. User có thể dùng ứng dụng nhiều giờ bằng cách nhận access token mới; access token hiện tại vẫn chỉ sống 10 phút.

Các con số trong ví dụ là cấu hình minh họa, không phải giá trị mặc định hay yêu cầu của OAuth.

### 1.3. Opaque và JWT không tự quyết định TTL

Opaque token không mặc nhiên phải ngắn hơn hoặc dài hơn JWT. Cả hai loại đều cần lifetime phù hợp với threat model.

Điểm khác biệt là opaque token thường dựa vào trạng thái do AS quản lý và introspection; JWT có thể được RS xác minh cục bộ bằng chữ ký/claims. Một JWT đã phát hành có thể tiếp tục được chấp nhận tới exp nếu RS không có denylist/introspection hoặc cơ chế revoke khác. Opaque token cho phép kiểm tra trạng thái trung tâm, nhưng positive cache tại RS có thể trì hoãn hiệu lực revoke.

Không chọn TTL dài chỉ vì token opaque “có thể revoke”, cũng không chọn TTL ngắn chỉ vì token JWT “không thể revoke”. Hãy đo enforcement thực tế.

## 2. Những yếu tố quyết định access-token lifetime

### 2.1. Mức độ nhạy cảm của hành động

Một token chỉ có quyền đọc dữ liệu công khai có thể chấp nhận lifetime dài hơn token có quyền thay đổi thông tin cá nhân, xuất dữ liệu lớn, hoàn tiền, cấp quyền, disable user hoặc thao tác quản trị.

Phân loại theo **tác động khi credential bị lạm dụng**, không chỉ theo tên endpoint:

| Risk tier | Ví dụ hành động | Cân nhắc lifetime |
| --- | --- | --- |
| Low | Đọc dữ liệu ít nhạy cảm, không có side effect | Có thể dùng TTL dài hơn nếu scope hẹp và revoke/cache kiểm soát được |
| Medium | Đọc dữ liệu cá nhân, tạo/cập nhật bản ghi | TTL ngắn vừa phải, refresh được kiểm soát |
| High | Export dữ liệu, thay đổi quyền, thao tác tài chính | TTL ngắn, cache positive rất hạn chế, revoke nhanh |
| Critical | Admin, cấp credential, thay đổi security policy | TTL rất ngắn hoặc re-auth/step-up cho từng thao tác; cân nhắc không cache |

Một access token rộng có thể gọi nhiều hành động khác nhau. Lifetime của token đó nên theo hành động nhạy cảm nhất mà token được phép thực hiện, hoặc tách thành các tokens có scope nhỏ hơn.

### 2.2. Scope và audience

Scope càng rộng, blast radius khi token bị lộ càng lớn. Một token có audience đúng nhưng scope admin rộng vẫn nguy hiểm. Một token có scope hẹp nhưng audience sai vẫn không được chấp nhận.

Kết hợp:

- Audience/resource giới hạn RS nhận token.
- Scope giới hạn hành động coarse-grained.
- Tenant/object policy giới hạn dữ liệu cụ thể.
- Lifetime giới hạn khoảng thời gian credential được dùng.
- Sender constraint giảm khả năng replay token bị đánh cắp ở nơi khác.

Không dùng TTL dài để bù cho scope quá rộng. Sửa grant model trước.

### 2.3. Khả năng thu hồi

Nếu hệ thống có thể revoke token và mọi RS kiểm tra trạng thái gần real-time, có thể đánh giá lifetime khác với hệ thống chỉ dựa trên expiry. Nhưng phải tính cache TTL, event lag, region propagation và request đang chạy.

Hỏi rõ: sau khi admin revoke token, request mới ở mỗi RS bị chặn trong bao lâu? Câu trả lời phải dựa trên test và telemetry, không dựa vào việc AS có endpoint revoke.

### 2.4. Mức độ phơi lộ credential

Các client có bề mặt rò rỉ khác nhau:

- Browser SPA có nguy cơ token bị lấy qua XSS hoặc extension.
- Mobile có nguy cơ thiết bị bị mất, root/jailbreak hoặc backup không an toàn.
- Backend service có thể lộ token qua logs, tracing, crash dump hoặc environment diagnostics.
- CI/CD workload có thể lộ token qua job output/artifacts.
- Batch/automation có thể chạy lâu và tạo áp lực dùng credential sống lâu.

Lifetime cần xét cách token được lưu, truyền, redacted và bảo vệ trên từng loại client.

### 2.5. Khả năng cấp lại token và AS availability

TTL ngắn chỉ hoạt động tốt khi client có thể lấy token mới đúng lúc, AS đủ capacity và refresh flow an toàn. Nếu AS thường xuyên unavailable, TTL quá ngắn có thể làm user/service mất quyền truy cập dù không có incident security.

Không kéo dài TTL vô hạn để che AS availability yếu. Tách bài toán: cải thiện AS HA, connection pools, client backoff, refresh scheduling, token reuse hợp lý và capacity planning.

## 3. Phương pháp chọn TTL theo threat model

### 3.1. Bắt đầu từ mục tiêu revocation

Đặt một yêu cầu cụ thể:

~~~text
Sau khi token bị revoke:
- request mới tại RS phải bị từ chối trong tối đa bao lâu?
- có cho phép cache positive không?
- có push invalidation không?
- request đang chạy được xử lý thế nào?
- vùng/region mất kết nối có được dùng cache cũ không?
~~~

Ví dụ một hệ thống đặt mục tiêu token bị revoke không được dùng cho request mới sau tối đa 60 giây. Đây là security objective của hệ thống, không phải đặc tính tự có của opaque token.

### 3.2. Xác định các thành phần của exposure window

Exposure window thực tế có thể gồm:

- Thời gian từ lúc token bị lộ tới lúc phát hiện.
- Thời gian từ lúc revoke request tới lúc AS commit trạng thái.
- Thời gian propagation tới cache/event consumers.
- Thời gian positive cache còn hiệu lực tại RS.
- Clock skew và sai lệch timestamp.
- Thời gian một request đã authenticate nhưng chưa hoàn thành side effect.

TTL access token chủ yếu giới hạn tuổi credential; nó không tự giới hạn mọi thành phần trên.

### 3.3. Chọn TTL policy theo resource và client

Tạo policy matrix, thay vì một biến global áp cho tất cả:

| Client/resource class | Quyền | TTL khởi điểm để thử nghiệm | Cache/revoke policy |
| --- | --- | --- | --- |
| User read-only | Read scope hẹp | 5–15 phút | Cache ngắn, có expiry bound |
| User write | Create/update | 5–10 phút | Cache ngắn hơn hoặc recheck theo thao tác |
| Privileged/admin | Thay đổi security/financial | 1–5 phút hoặc step-up | Không positive-cache hoặc cache rất ngắn |
| Service-to-service | Một resource, scope hẹp | 5–10 phút | Client tự xin token mới có backoff/jitter |
| Batch job | Một job/resource cụ thể | 5–10 phút, cấp lại theo chặng | Token exchange hoặc renewal theo phase |
| Low-risk public read | Dữ liệu ít nhạy cảm | 10–30 phút nếu có lý do | Cache bounded, audience/scope hẹp |

Các khoảng thời gian trên chỉ là **starting points để benchmark và threat-model review**. Chúng không phải standard, không phải khuyến nghị áp dụng trực tiếp cho production. Hệ thống nhạy cảm có thể cần ngắn hơn; hệ thống có client constrained và revoke rất tốt có thể chọn khác.

### 3.4. Chọn TTL theo quyền mạnh nhất trong token

Nếu một token chứa orders.read và orders.refund, đừng lấy lifetime của read-only token. Có hai cách:

1. Tách access tokens theo resource/scope/risk tier để mỗi token chỉ có quyền cần thiết.
2. Nếu vẫn cấp chung, chọn TTL theo mức rủi ro cao nhất của các grants.

Cách tách token thường giúp thu hẹp blast radius và đơn giản hóa policy.

### 3.5. Ghi lại quyết định

Mỗi lifetime policy nên có:

- Policy ID/version.
- Client class và resource/audience.
- Allowed scopes/grant profile.
- Access-token maximum lifetime.
- Refresh-token idle/absolute lifetime nếu áp dụng.
- Positive cache maximum TTL.
- Revocation propagation objective.
- Clock-skew allowance.
- AS availability/capacity assumptions.
- Owner, approver và review date.
- Evidence từ tests/load/security review.

Không để client tự chọn lifetime dài tùy ý qua request parameter.

## 4. Ví dụ tính toán lifetime và cache

### 4.1. Công thức giới hạn positive cache

Nếu introspection response có exp, RS có thể giới hạn cache TTL:

\[
TTL_{positive} =
\max\left(0,\min(TTL_{policy}, exp-now-\Delta_{clock})\right)
\]

Trong đó:

- TTL_policy: maximum cache TTL được security policy cho phép.
- exp: expiry time do AS trả theo contract.
- now: thời gian hiện tại tại RS.
- Δ_clock: conservative clock-skew margin.

Nếu response không có exp, RS không thể tự tính remaining lifetime từ metadata. Khi đó cần AS–RS contract với bounded token lifetime/cache policy, hoặc không positive-cache. Không suy ra exp bằng cách decode opaque token.

### 4.2. Công thức revocation bound khi chỉ dùng polling cache

Nếu RS giữ positive introspection result và không có push invalidation, một revoke ngay sau lần introspection có thể không được nhìn thấy cho tới khi cache entry hết hạn.

Một bound gần đúng cho request mới:

\[
T_{revoke} \leq T_{cache\ remaining} + \Delta_{clock}
\]

Cần cộng thêm thời gian request đã được authorize/in-flight nếu mục tiêu tính tới khi side effect hoàn tất:

\[
T_{effect} \leq T_{cache\ remaining} + \Delta_{clock} + T_{inflight}
\]

Đây là model đơn giản. Hệ thống thực tế cần tính event lag, cache replication, region isolation, retry, queueing và failure modes.

### 4.3. Công thức với push invalidation

Nếu có revocation event đáng tin cậy:

\[
T_{revoke} \leq T_{event\ delivery} + T_{cache\ invalidation}
\]

Nhưng nếu event có thể mất hoặc consumer bị partition, phải có fallback bound dựa trên positive TTL. Không đặt security guarantee chỉ dựa trên happy path của event bus.

### 4.4. Ví dụ objective 60 giây

Giả sử:

- Mục tiêu từ revoke tới từ chối request mới: 60 giây.
- Clock margin: 5 giây.
- Request in-flight budget không nằm trong mục tiêu request mới; nếu tính tới side effect thì dành thêm 10 giây.
- Không giả định push invalidation luôn thành công.

Khi chỉ dùng positive cache polling và muốn bound side effect trong 60 giây:

\[
TTL_{cache} \leq 60 - 5 - 10 = 45\ seconds
\]

Có thể chọn TTL 30 giây để còn margin. Nếu dùng reliable push invalidation, phải đo p99/p999 event delivery + invalidation và vẫn giữ polling fallback phù hợp.

### 4.5. Remaining lifetime quan trọng hơn configured lifetime

Token được cấp 10 phút nhưng request đến khi còn 20 giây. RS không được cache thêm 30 giây. Cache entry chỉ được sống tối đa tới exp trừ skew. Cache hit không làm token trẻ lại.

## 5. Access token, refresh token và session lifetime

### 5.1. Access token

Access token là credential gửi tới resource server. Nó nên có lifetime ngắn vừa đủ để giới hạn exposure window, nhưng đủ dài để client không phải renew quá thường xuyên.

Client không nên tự giải mã opaque token để tìm expiry. Dùng expires_in từ token response và metadata/contract được cấp bởi AS. RS xác minh trạng thái bằng introspection hoặc trusted cache.

### 5.2. Refresh token

Refresh token được client gửi tới AS để xin access token mới. Nó không phải credential để gọi Resource Server và không được forward tới RS.

Refresh token thường sống lâu hơn access token, vì vậy cần bảo vệ chặt hơn:

- Confidential client authenticate đúng cách.
- Public clients dùng cơ chế phù hợp theo OAuth security profile.
- Rotation/reuse detection theo AS capability/policy.
- Idle timeout và absolute lifetime.
- Revocation khi logout, compromise hoặc session termination.
- Không ghi vào logs/traces.
- Không đặt trong browser storage dễ bị script đọc nếu kiến trúc có lựa chọn an toàn hơn.

Không kéo dài access token để tránh triển khai refresh flow đúng.

### 5.3. Session lifetime

Session có thể sống lâu hơn một access token bằng cách cấp access token mới qua refresh/session flow. Tuy nhiên, absolute session lifetime vẫn cần giới hạn. Refresh thành công không nên vô tình kéo dài session vô hạn nếu policy yêu cầu absolute cap.

### 5.4. Client credentials

Với client-credentials flow, workload thường xin access token mới bằng client authentication khi token gần hết hạn hoặc hết hạn. Refresh token thường không cần thiết cho flow này; AS policy và OAuth profile quyết định hành vi cụ thể.

Không cấp token sống nhiều ngày chỉ để tránh gọi token endpoint. Dùng client credentials được bảo vệ, short-lived access token và renewal có jitter/backoff.

### 5.5. Delegation và token exchange

Khi service gọi downstream thay mặt user, token exchange/delegation có thể cấp token mới cho resource đích. Lifetime của token downstream nên được giới hạn theo:

- Lifetime còn lại của subject/delegated credential hoặc policy session.
- Thời gian cần thiết cho downstream action.
- Downstream resource risk.
- Delegation chain/actor constraints.
- AS maximum lifetime policy.

Không để token exchange tạo credential có lifetime dài hơn authority/session gốc nếu không có policy rõ ràng.

## 6. Absolute lifetime và idle lifetime

### 6.1. Absolute expiration

Absolute expiry là thời điểm cố định tính từ lúc token được phát hành. Mỗi lần sử dụng hoặc introspection không làm thay đổi thời điểm này.

Ví dụ:

~~~text
issued_at = 10:00
expires_at = 10:10
request at 10:08 -> token còn 2 phút
request at 10:09 -> token còn 1 phút
~~~

Không biến cache hit thành cơ chế gia hạn token.

### 6.2. Idle expiration

Idle expiry giới hạn khoảng thời gian không hoạt động. Nó có thể được áp dụng ở session/refresh-token layer hoặc server-side token state theo policy.

Nếu áp dụng idle timeout cho access token, cần định nghĩa rõ hoạt động nào cập nhật last_used_at, cách đồng bộ nhiều RS, race condition, chi phí storage và cách tránh mỗi request trở thành một write transaction. Không giả định mọi OAuth deployment đều có idle expiration cho access token.

### 6.3. Không sliding expiry ngoài ý muốn

Sai:

~~~text
on every introspection/cache hit:
    token.expires_at = now + configured_ttl
~~~

Điều này có thể làm token sống vô hạn nếu client gửi request thường xuyên.

Đúng: access token có absolute exp được AS ấn định. Nếu cần gia hạn, thực hiện refresh/token issuance mới theo policy, tạo credential mới và áp dụng giới hạn session absolute lifetime.

### 6.4. Inactivity không thay revocation

Một user không hoạt động 30 phút có thể bị session idle timeout, nhưng token bị đánh cắp vẫn có thể được attacker dùng để tạo activity. Do đó idle timeout cần được kết hợp với revoke, sender binding, device/session risk và audit.

## 7. Clock, exp và boundary behavior

### 7.1. Đồng bộ clock

AS, RS, cache nodes và event consumers cần đồng bộ thời gian. Clock drift có thể làm RS chấp nhận token quá hạn hoặc từ chối token sớm.

Dùng time synchronization đáng tin cậy, monitor offset và alert khi lệch vượt threshold.

### 7.2. Conservative skew margin

Một skew margin nhỏ, được phê duyệt, có thể tránh khác biệt timestamp ở biên. Với positive cache, trừ skew khỏi remaining lifetime để không cache vượt exp:

\[
TTL \leq exp-now-\Delta_{clock}
\]

Không tăng skew allowance lớn để chữa clock sync kém. Với quyền nhạy cảm, policy có thể chọn không chấp nhận token sau thời điểm exp theo AS contract.

### 7.3. Boundary tests

Kiểm thử:

- now trước exp.
- now đúng exp.
- now sau exp.
- now gần exp trong skew margin.
- AS clock nhanh/chậm hơn RS.
- cache node lệch clock.
- event timestamp đến trễ.
- leap/clock correction behavior của platform.

### 7.4. exp trong introspection là optional metadata

RFC 7662 cho phép nhiều response attributes là optional. RS và AS cần thống nhất liệu exp có được trả về hay không. Nếu RS cần tính remaining cache TTL hoặc hiển thị thời gian hết hạn, contract phải cung cấp exp hoặc một cách tương đương đáng tin cậy.

Nếu exp không có, không decode opaque token. Cần cap cache TTL theo policy và AS guarantee; với high-risk path có thể không positive-cache.

### 7.5. expires_in và client clock

Token endpoint thường trả expires_in. Client nên tính thời điểm renew từ response, có safety margin và jitter; không suy expiry từ độ dài/prefix token. Client clock chỉ hỗ trợ scheduling, không phải authority xác minh cuối cùng.

## 8. Introspection và cache freshness

### 8.1. Opaque token không có nghĩa mọi request phải gọi AS

RS có thể cache introspection response để giảm latency/load. Tuy nhiên, cache positive tạo khoảng thời gian RS chưa nhìn thấy revoke mới nhất.

Chọn cache TTL cùng access-token lifetime. Một token 10 phút với positive cache 9 phút có thể vẫn được dùng gần 9 phút sau khi bị revoke nếu không có invalidation. Token TTL ngắn không bù được cache policy quá dài.

### 8.2. Positive cache

Positive entry cần giữ tối thiểu metadata để tái áp dụng policy:

- active.
- issuer/resource context.
- audience.
- scopes.
- exp/absolute expiry nếu contract có.
- subject/client reference cần thiết.
- sender-binding information nếu áp dụng.
- fetched_at và absolute cache expiry.
- revocation generation/version nếu architecture cung cấp.

Không chỉ cache Boolean active.

### 8.3. Negative cache

Có thể cache active=false trong thời gian ngắn để giảm repeated introspection cho token sai. Nhưng không cache lỗi network/timeout/caller-auth failure thành inactive. Negative cache cần bounded key/context và không được biến resource-specific audience mismatch thành global token revocation.

### 8.4. Cache key

Cache key nên gắn với trusted issuer và resource-server context, cộng token fingerprint/HMAC:

~~~text
cache_key =
  issuer_alias
  + resource_server_alias
  + caller_auth_profile
  + HMAC(cache_secret, raw_token)
~~~

Không đưa raw bearer token vào Redis key, metrics hoặc debug output nếu hệ thống có thể expose key.

### 8.5. Cache hit không refresh absolute expiry

Mỗi hit chỉ đọc metadata đã xác minh. Không đẩy absolute cache expiry ra xa hơn mỗi lần hit. Nếu AS trả exp, cache expiry không vượt exp trừ skew.

### 8.6. Cache và revocation race

Nếu revoke xảy ra trong lúc introspection active=true đang in-flight, late response không được ghi đè deny marker mới hơn. Dùng generation/fencing hoặc conditional writes theo architecture. Cache eviction đơn thuần có thể không đủ nếu response cũ vẫn có thể được ghi lại.

## 9. Chọn lifetime khi có nhiều Resource Servers

### 9.1. Mỗi RS có risk khác nhau

Orders read và Billing refund không nên tự động dùng cùng policy chỉ vì chung AS. Token lifetime có thể phụ thuộc resource, scope profile, client type và risk tier.

### 9.2. Per-client/per-resource policy

AS nên áp maximum lifetime theo client/resource/grant profile. Ví dụ một client được xin token cho Orders read tối đa 15 phút, nhưng token cho Billing refund tối đa 3 phút. Client không được tự nâng lifetime.

### 9.3. Không dùng lifetime của gateway cho downstream

Gateway token và downstream token có recipient khác nhau. Downstream token được cấp qua token exchange/delegation phải có lifetime phù hợp với downstream action và authority gốc.

### 9.4. Multi-region consistency

Nếu AS phát token ở một region và RS introspect ở region khác, cần xác định:

- Token state replication lag.
- Revocation propagation objective.
- Cache namespace và invalidation.
- Clock synchronization.
- Behavior khi inter-region network partition.
- Region failover và AS failover.

Một TTL ngắn không cứu được hệ thống nếu region partition tiếp tục dùng stale positive cache không giới hạn.

## 10. Chọn TTL theo loại client và workload

### 10.1. Browser SPA

SPA có thể dùng access token trong memory và refresh theo authorization architecture. XSS có thể lấy token khi ứng dụng đang chạy; TTL ngắn giảm thời gian reuse nhưng không ngăn attacker hoạt động trong session bị compromise.

Cân nhắc Backend-for-Frontend (BFF) để giữ OAuth tokens phía server khi phù hợp. Nếu browser giữ token, giảm scope, tránh persistent storage không cần thiết, bảo vệ CSP/XSS và refresh theo policy.

### 10.2. Mobile application

Mobile app có thể lưu credential trong secure platform storage, nhưng thiết bị bị mất hoặc compromised vẫn là risk. Access token ngắn, refresh token bảo vệ/rotation, device/session revocation và sender-constraining nếu hệ sinh thái hỗ trợ.

### 10.3. Backend service

Service-to-service token nên có audience một resource hoặc approved resource set, scopes hẹp và lifetime ngắn. Service lấy token mới bằng client authentication; không lấy một token admin chung để gọi mọi API.

### 10.4. Batch job

Batch job có thể chạy lâu hơn access-token TTL. Chia job thành các chặng, cấp token ngắn cho mỗi chặng hoặc exchange token theo resource/action. Không nhúng token nhiều giờ/ngày vào job arguments, logs hoặc persisted queue messages.

### 10.5. Long-lived connection

WebSocket, server-sent events và streaming request có thể sống lâu hơn access token. Cần policy cho:

- Authentication tại handshake.
- Maximum connection lifetime.
- Re-auth/reconnect trước expiry.
- Authorization recheck cho sensitive message/action.
- Close/revoke behavior.
- In-flight message semantics.

Không giả định token hết hạn tự động đóng socket hoặc hủy transaction nếu framework không làm điều đó.

## 11. Tính tải phát sinh từ TTL ngắn

### 11.1. Token issuance rate

Nếu mỗi session/workload xin token một lần mỗi TTL, giảm TTL làm tăng token endpoint traffic. Ước lượng sơ bộ:

\[
R_{issue} \approx \frac{N_{active\ sessions}}{T_{effective}}
\]

Công thức đơn giản này bỏ qua token reuse, concurrency, refresh jitter và grant-specific flows; dùng để ước lượng ban đầu, sau đó đo thực tế.

### 11.2. Renewal synchronization

Nếu hàng nghìn clients được khởi động cùng lúc và cùng renew tại 80% lifetime, AS có thể nhận một burst lớn.

Dùng jitter ngẫu nhiên, backoff có giới hạn và refresh scheduling theo client profile. Không retry liên tục hoặc đồng loạt sau AS outage.

### 11.3. Introspection load khác issuance load

RS có thể introspect mỗi request, mỗi cache miss hoặc theo một policy khác. Access-token TTL ngắn làm client xin token thường hơn; nó không tự quyết định số lần introspection. Token reuse và cache hit ratio mới ảnh hưởng trực tiếp đến introspection QPS.

### 11.4. Capacity model

Theo dõi:

- Token endpoint requests/second.
- Introspection requests/second.
- Cache hit/miss ratio.
- Active token count và token state storage.
- Refresh success/failure.
- AS p95/p99 latency.
- Connection pool saturation.
- Retry/backoff volume.
- Revocation event lag.

Không chọn TTL trước rồi mới phát hiện AS không đủ capacity.

## 12. Client renewal và failure behavior

### 12.1. Renew trước expiry

Client có thể bắt đầu renewal trước expiry một safety margin. Margin phải tính network latency, AS p99 latency, clock skew và retry budget.

Ví dụ client renew khi còn khoảng 20% lifetime, cộng jitter. Đây là scheduling example; không phải chuẩn bắt buộc.

### 12.2. Giữ token cũ trong lúc renew

Nếu token cũ vẫn active, client có thể tiếp tục dùng nó tới expiry trong khi token mới được cấp. Sau khi token cũ hết hạn, client phải chuyển sang token mới. Không làm token cũ sống lâu hơn bằng cách tự sửa expires_in.

### 12.3. AS outage

Khi AS không cấp token mới:

- Dùng token hiện tại chỉ tới expiry và theo policy.
- Không tạo token giả hoặc decode opaque token để bypass.
- Backoff có jitter.
- Không refresh storm.
- Khi token hết hạn, RS fail closed.
- Security-critical operation không dùng stale credential vượt bound.

Nếu hệ thống cần hoạt động offline, phải thiết kế một mode riêng với risk acceptance, bounded grace và authorization scope cực hẹp; không âm thầm fail open.

### 12.4. Client credentials

Workload có thể lấy token mới bằng client authentication sau khi AS phục hồi. Secret/certificate/key của client cần rotation độc lập với access-token TTL.

### 12.5. Refresh-token reuse

Nếu AS hỗ trợ refresh-token rotation/reuse detection, client phải xử lý token mới atomically và tránh nhiều threads dùng cùng refresh token cũ. Race có thể khiến AS coi refresh token bị reuse và revoke token family/session.

### 12.6. Retry semantics

Không retry refresh liên tục với cùng credential khi nhận invalid_grant/reuse detection. Phân biệt network transient với credential invalid/revoked; yêu cầu re-authentication hoặc incident response khi cần.

## 13. Spring Security và cấu hình lifetime

### 13.1. Lifetime chủ yếu được quyết định ở AS

Spring Security Resource Server xác minh opaque token qua introspection. Nó không phải nơi phát hành access token trong kiến trúc thông thường. Lifetime policy nằm ở AS/token service; RS cấu hình introspection, validation, cache và authorization.

### 13.2. Resource Server configuration sketch

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_RS_CLIENT_ID}
          client-secret: ${OAUTH_RS_CLIENT_SECRET}
~~~

Tên property và cách binding cần đối chiếu Spring Boot/Spring Security version của dự án. Dùng secret manager hoặc workload identity phù hợp để cung cấp client secret; không commit secret vào repository.

### 13.3. Validate expiry theo AS contract

AS phải xem token hết hạn là inactive. Nếu introspection response có exp, RS có thể dùng nó để giới hạn cache và có thể thêm expiry guard để chống metadata/cache contract sai. Không dựa vào việc token opaque có thể decode được.

### 13.4. Cache decorator

Nếu custom cache quanh OpaqueTokenIntrospector, cache key cần chứa resource context và token HMAC; cache TTL bị giới hạn bởi policy và remaining exp; revoke marker phải thắng positive cache. Kiểm thử behavior khi AS timeout, malformed response và Redis unavailable.

### 13.5. MVC và WebFlux

Servlet stack dùng OpaqueTokenIntrospector. Reactive stack dùng ReactiveOpaqueTokenIntrospector. Không gọi block() trên event loop; timeout/cancellation phải không tạo principal. Cả hai cần cùng lifetime, audience, expiry và revocation contract.

### 13.6. Method security không thay token lifetime

hasAuthority(SCOPE_orders.read) kiểm tra grant sau authentication. Nó không thay việc AS cấp expiry đúng, RS kiểm tra active, audience và tenant/object policy.

## 14. Những lựa chọn lifetime sai cần tránh

1. Một TTL global cho mọi client, resource và scope.
2. Token admin sống lâu như token read-only.
3. Token opaque sống dài vì nghĩ revoke luôn tức thời.
4. Positive cache dài gần bằng token lifetime dù revoke objective ngắn.
5. Cache hit tự đẩy exp ra xa.
6. Token không có exp và RS positive-cache vô thời hạn.
7. Refresh token được gửi tới Resource Server.
8. Access token được kéo dài để tránh triển khai refresh flow.
9. Client tự chọn expires_in mà AS không enforce maximum.
10. Session refresh vô hạn dù có absolute session limit.
11. Client credentials dùng một token admin chung nhiều ngày.
12. Batch job lưu bearer token trong queue/artifact.
13. Renew đồng loạt không jitter.
14. AS timeout được xử lý bằng fail-open.
15. Clock skew được tăng lớn để che time-sync lỗi.
16. Revocation event mất nhưng không có TTL fallback.
17. Long-lived WebSocket không có re-auth/close policy.
18. Không tính in-flight operation vào revoke objective.
19. Dùng cùng TTL cho dev/staging/prod mà không xem xét risk.
20. Không đo issuance QPS, introspection QPS và cache freshness.
21. Tạo token mới nhưng refresh token/session không được rotate theo policy.
22. Token exchange downstream có lifetime dài hơn authority gốc mà không có phê duyệt.
23. Dùng expires_in từ một response cũ để renew token mới.
24. Log raw token để debug expiry.
25. Không có test tại biên exp hoặc khi AS outage.

## 15. Metrics và observability

### 15.1. Metrics đề xuất

| Metric | Mục đích |
| --- | --- |
| oauth_access_token_issued_total | Số access token được cấp |
| oauth_access_token_lifetime_seconds | Phân phối configured/issued lifetime |
| oauth_access_token_expired_total | Token hết hạn bị từ chối |
| oauth_introspection_requests_total | Introspection request count |
| oauth_introspection_duration_seconds | AS latency |
| oauth_introspection_active_total | Active/inactive result |
| oauth_introspection_errors_total | Network/protocol/caller errors |
| oauth_introspection_cache_hit_total | Cache hit |
| oauth_introspection_cache_age_seconds | Age của positive metadata |
| oauth_revocation_propagation_seconds | Revoke tới stable deny |
| oauth_refresh_requests_total | Refresh/renew request count |
| oauth_refresh_failures_total | Refresh failures |
| oauth_refresh_reuse_detected_total | Reuse detection nếu AS expose |
| oauth_token_renewal_lead_seconds | Thời gian renew trước exp |
| oauth_clock_offset_seconds | Clock offset quan sát được |

Tên metrics là schema đề xuất, không mặc định có sẵn trong Spring.

### 15.2. Labels bounded

Dùng resource_alias, client_class, grant_type, environment, result và region. Không dùng raw token, token hash/fingerprint, subject, email hoặc arbitrary audience URL làm labels.

### 15.3. Dashboard cần trả lời

- Token lifetime thực tế theo client/resource có đúng policy?
- Bao nhiêu request đến khi token gần exp?
- Refresh success rate và retry burst ra sao?
- Introspection p95/p99 và AS error rate?
- Positive cache age có vượt revocation budget?
- Revoke propagation p99/p999 ở mỗi region?
- Bao nhiêu token bị từ chối do expired/inactive?
- Có client nào tiếp tục dùng token sau expiry?
- Clock offset có vượt margin?

### 15.4. PromQL minh họa

Issuance rate:

~~~promql
sum by (resource_alias, client_class) (
  rate(oauth_access_token_issued_total[5m])
)
~~~

Refresh failure ratio:

~~~promql
sum(rate(oauth_refresh_failures_total[10m]))
/
clamp_min(sum(rate(oauth_refresh_requests_total[10m])), 1)
~~~

Cache age p99:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, resource_alias) (
    rate(oauth_introspection_cache_age_seconds_bucket[5m])
  )
)
~~~

Revocation propagation p99:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, resource_alias) (
    rate(oauth_revocation_propagation_seconds_bucket[15m])
  )
)
~~~

Các truy vấn giả định metrics đã được instrument/export đúng. Kiểm tra unit của histogram và label cardinality trước khi dùng alert production.

## 16. Test strategy

### 16.1. Test dimensions

- Client class: SPA, mobile, confidential backend, workload, batch.
- Resource sensitivity: low, medium, high, critical.
- Token age: new, middle, near-expiry, expired.
- Introspection: active, inactive, timeout, 429, 5xx, malformed.
- Cache: miss, fresh hit, near expiry, expired, stale, unavailable.
- Revocation: before cache fill, after cache fill, in-flight race, event delay.
- Time: normal clock, skew, exp boundary, clock jump.
- Renewal: early, late, concurrent, refresh rotation, reuse detection.
- Network: latency, partition, DNS/TLS, pool saturation.
- Runtime: Servlet, WebFlux, gateway, long-lived connection.

### 16.2. Unit tests

Test lifetime policy calculation, TTL cap, exp/skew handling, client-class policy, scope risk mapping, refresh scheduling jitter bounds và malformed metadata. Không để parser failure thành allow.

### 16.3. Integration tests

Dùng AS test server/mock HTTP server để kiểm tra actual token endpoint và introspection. Xác nhận active=false khi expired/revoked, exp metadata, caller authentication, error semantics và cache behavior.

### 16.4. Load tests

Đo token endpoint QPS khi giảm TTL; test refresh synchronization, retry storm, introspection concurrency, connection pool, Redis throughput và AS failover. Dùng synthetic clients, không dùng production bearer tokens.

### 16.5. Revocation drills

Cấp token, warm positive cache, revoke token, đo thời gian tới stable deny ở từng RS/region. Lặp lại với event bus delay, dropped event, cache outage và in-flight introspection response.

### 16.6. Long-running operation tests

Kiểm tra token hết hạn giữa upload/download/streaming/WebSocket/transaction. Xác định operation có tiếp tục, bị dừng ở checkpoint hay cần re-auth. Side effects nhạy cảm cần policy rõ tại commit boundary.

## 17. Ma trận kiểm thử — 100 trường hợp

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 001 | Token mới cấp với policy 10 phút | exp đúng theo AS policy |
| 002 | Client yêu cầu lifetime vượt maximum | AS giới hạn hoặc từ chối |
| 003 | Client yêu cầu lifetime ngắn hơn maximum | AS xử lý theo contract |
| 004 | Token read-only | Dùng profile lifetime đã phê duyệt |
| 005 | Token write | Dùng profile risk phù hợp |
| 006 | Token admin | TTL ngắn/step-up theo policy |
| 007 | Token refund | High-risk profile |
| 008 | Token audience Orders | Resource-specific lifetime |
| 009 | Token audience Billing | Không kế thừa TTL Orders nếu policy khác |
| 010 | Token có scope rộng | TTL theo grant rủi ro cao nhất hoặc tách token |
| 011 | Token có scope hẹp | Không tự động được cấp TTL vô hạn |
| 012 | Client SPA | Renewal và storage policy đúng |
| 013 | Mobile client | Secure storage/session policy đúng |
| 014 | Confidential backend | Client authentication và renewal đúng |
| 015 | Client credentials | Re-acquire theo policy, không dựa refresh token mặc định |
| 016 | Batch job chạy lâu | Cấp lại/exchange theo phase |
| 017 | Delegated token downstream | Lifetime không vượt authority policy |
| 018 | Token exchange | Audience/resource và lifetime mới được kiểm tra |
| 019 | Token issued_at | Thời điểm cấp được ghi nhận đúng |
| 020 | Token expires_at | Absolute expiry đúng |
| 021 | Introspection active trước exp | Token tiếp tục qua các checks |
| 022 | Introspection active false sau exp | Reject |
| 023 | Exp thiếu trong response | Theo contract; không suy đoán/infinite cache |
| 024 | Exp là string sai format | Reject metadata/schema |
| 025 | Exp là number hợp lệ | Parse theo contract |
| 026 | Exp đúng thời điểm hiện tại | Boundary policy reject |
| 027 | Exp đã qua | Reject |
| 028 | Exp gần tương lai trong skew margin | Conservative TTL/deny theo policy |
| 029 | AS clock nhanh | Clock monitoring và boundary test |
| 030 | RS clock chậm | Không chấp nhận quá exp do drift |
| 031 | Cache node lệch clock | TTL guard vẫn bounded |
| 032 | Clock offset vượt threshold | Alert |
| 033 | Positive TTL nhỏ hơn remaining exp | Cache expires theo TTL |
| 034 | Positive TTL lớn hơn remaining exp | Clamp về exp minus skew |
| 035 | Cache hit gần exp | Không extend absolute expiry |
| 036 | Cache hit sau exp | Reject |
| 037 | Missing exp, no bounded contract | Không positive-cache |
| 038 | Missing exp, bounded AS contract | TTL không vượt contract cap |
| 039 | Positive cache TTL vượt revoke objective | Policy validation fails |
| 040 | Revoke ngay sau cache fill | Stable deny trong bound |
| 041 | Revoke event đến đúng hạn | Cache invalidated |
| 042 | Revoke event bị trễ | Fallback TTL giữ bound |
| 043 | Revoke event bị mất | Polling fallback/alert |
| 044 | Late active response sau revoke | Deny-wins fencing |
| 045 | Cache store unavailable | Fail closed hoặc re-introspect theo policy |
| 046 | Deny marker store unavailable | Không dùng stale positive cho critical path |
| 047 | Token inactive bị negative-cache | TTL bounded |
| 048 | Network timeout bị cache thành inactive | Error classification test fails |
| 049 | AS caller 401 | Integration incident, không nhầm user invalid |
| 050 | AS caller 403 | Caller permission incident |
| 051 | AS 429 | Bounded retry/backoff |
| 052 | AS 5xx | Dependency unknown, fail closed |
| 053 | AS timeout | No new trusted decision |
| 054 | AS DNS failure | Dependency alert |
| 055 | AS TLS certificate failure | Fail closed and alert |
| 056 | Connection pool exhausted | Bounded wait, no retry storm |
| 057 | AS recovery | Client renews with jitter |
| 058 | Thousands of clients renew together | Jitter spreads load |
| 059 | Refresh request concurrent | Single-flight/atomic client handling |
| 060 | Refresh token rotates | Client stores new value safely |
| 061 | Old refresh token reused | AS reuse detection policy |
| 062 | Refresh token revoked | Re-auth/session handling |
| 063 | Refresh idle timeout reached | Refresh rejected |
| 064 | Absolute session lifetime reached | No further renewal |
| 065 | Refresh succeeds repeatedly | Absolute session cap still enforced |
| 066 | Client tries to refresh access token at RS | RS rejects wrong endpoint/credential |
| 067 | Refresh token appears in logs | Privacy/security test fails |
| 068 | Access token appears in trace | Redaction test fails |
| 069 | Client renews too late | Expiry/retry behavior defined |
| 070 | Client renews too early | Avoid unnecessary issuance load |
| 071 | Renewal jitter | Values remain inside configured window |
| 072 | Retry uses exponential backoff | No unbounded loop |
| 073 | AS outage while token still active | Use current token only within policy |
| 074 | AS outage after token expiry | Fail closed |
| 075 | Client attempts stale-token fallback | Reject outside approved grace |
| 076 | Offline mode enabled | Explicit risk acceptance and bounded scope |
| 077 | Admin operation during AS outage | Fail closed/re-auth according to policy |
| 078 | Read-only low-risk path during AS outage | Follow explicit stale-cache policy |
| 079 | Token revoked during request | In-flight semantics follow documented boundary |
| 080 | Token expires during long upload | Checkpoint/operation policy applies |
| 081 | Token expires during WebSocket session | Re-auth/close policy applies |
| 082 | Token expires during streaming response | Defined stream behavior |
| 083 | Token expires before transaction commit | Sensitive action recheck policy |
| 084 | Session idle timeout | Session/refresh policy applied |
| 085 | Access token used frequently | Absolute expiry unchanged |
| 086 | Introspection hit updates last_used_at | Does not silently extend exp |
| 087 | Shared token across several RS | Resource-specific cache and policy |
| 088 | Token has wrong audience | Reject regardless of TTL |
| 089 | Token has insufficient scope | 403 after valid authentication |
| 090 | Token belongs to wrong tenant | Domain deny |
| 091 | Token from staging reaches production | Environment trust policy rejects |
| 092 | JWT and opaque token same risk profile | TTL selected by threat model, not format |
| 093 | JWT without revoke mechanism | Exposure window assessed |
| 094 | Opaque token with long positive cache | Revoke bound test fails |
| 095 | Short TTL increases token endpoint QPS | Capacity model catches increase |
| 096 | Introspection per request | AS QPS/load test passes |
| 097 | Cache hit ratio changes | Metrics reflect actual behavior |
| 098 | Multi-region revoke | Stable deny measured in every region |
| 099 | Spring Servlet introspector expires token | Authentication rejected |
| 100 | Spring WebFlux introspection timeout | No principal; reactive failure handled |

## 18. Bài thực hành: chọn lifetime cho Orders và Billing

### Bước 1 — Lập inventory

Liệt kê Orders read/write/export và Billing read/refund. Ghi audience, scopes, principal types và data sensitivity.

### Bước 2 — Xếp risk tier

Đánh dấu read-only, write, export và refund. Refund/export có thể cần TTL ngắn hơn read-only vì tác động khi token bị lộ lớn hơn.

### Bước 3 — Xác định revoke objective

Ví dụ đặt mục tiêu request mới sau revoke phải bị từ chối trong 60 giây. Ghi rõ có tính in-flight side effect hay không.

### Bước 4 — Đo cache và event behavior

Đo positive cache TTL, event delivery p99/p999, invalidation time, missed event behavior và regional propagation.

### Bước 5 — Chọn access TTL candidate

Thử nghiệm một profile ngắn cho Billing refund và profile phù hợp cho Orders read/write. Không dùng một con số cho tất cả chỉ để đơn giản config.

### Bước 6 — Tính cache budget

Dùng exp-now-skew để clamp positive TTL; đối chiếu với revoke objective và in-flight budget. Nếu cache budget không đạt, giảm TTL hoặc cải thiện invalidation.

### Bước 7 — Kiểm tra AS capacity

Ước lượng issuance QPS khi giảm TTL, kiểm tra introspection QPS riêng, refresh concurrency và AS p99 latency.

### Bước 8 — Thiết kế client renewal

Renew trước expiry với safety margin và jitter. Phân biệt transient AS errors với invalid/revoked refresh credentials.

### Bước 9 — Cấu hình AS

Đặt maximum lifetime theo client/resource/scope profile. Không để client request vượt maximum.

### Bước 10 — Cấu hình RS

Đặt introspection client credentials, resource context, positive cache cap, expiry clamp và fail-closed behavior. Giữ secrets trong secret manager.

### Bước 11 — Chạy expiry boundary tests

Test ngay trước, đúng và sau exp; test skew và cache hit near expiry.

### Bước 12 — Chạy revoke drills

Warm cache, revoke token, đo stable deny trên Orders/Billing và mọi region. Test event loss và late active response.

### Bước 13 — Load test

Giả lập clients renew đồng thời, AS 429/503, pool saturation và recovery. Kiểm tra không có refresh storm.

### Bước 14 — Canary

Canary theo client/resource/risk tier. Theo dõi expiry rejects, refresh failures, cache age, AS latency và revocation propagation.

### Bước 15 — Chốt policy

Ghi policy version, owner, risk rationale, TTL, cache TTL, revoke objective, session/refresh limits và review date. Điều chỉnh sau khi có telemetry production.

## 19. Runbook: lifetime quá ngắn hoặc quá dài

### 19.1. Triệu chứng lifetime quá ngắn

- 401 expired tăng.
- Refresh request tăng đột ngột.
- AS token endpoint QPS/p99 tăng.
- Client renew không kịp khi mobile/network chậm.
- Batch jobs và long-lived connections bị gián đoạn.
- AS outage ngắn làm nhiều client mất phiên đồng thời.

### 19.2. Triage lifetime quá ngắn

1. Xác định client class/resource/scope bị ảnh hưởng.
2. Kiểm tra AS exp/expires_in và client renewal scheduling.
3. Kiểm tra clock offset, network latency và safety margin.
4. Kiểm tra refresh rotation/concurrency.
5. Kiểm tra AS rate limit, pool và p99 latency.
6. Kiểm tra batch/streaming semantics.
7. Phân biệt token expired thật với introspection dependency error.

### 19.3. Mitigation lifetime quá ngắn

- Sửa client renew scheduling và jitter.
- Tăng AS capacity/connection pools nếu bottleneck đã được xác nhận.
- Điều chỉnh TTL theo risk tier sau security review.
- Giữ scope/audience least privilege.
- Không bỏ expiry validation hoặc fail-open khi AS lỗi.

### 19.4. Triệu chứng lifetime quá dài

- Token bị lộ vẫn được dùng lâu sau incident.
- Revocation objective không đạt.
- Positive cache age quá cao.
- Session không kết thúc theo absolute policy.
- Client giữ token trong storage/logs lâu.
- Broad scopes tồn tại lâu hơn nhu cầu.

### 19.5. Mitigation lifetime quá dài

- Giảm maximum access-token lifetime theo resource/client policy.
- Thu hẹp scopes/audience.
- Bật refresh rotation/reuse detection nếu phù hợp.
- Giảm positive cache TTL.
- Cải thiện revocation event propagation.
- Revoke tokens/grants bị compromise theo incident procedure.
- Xác minh stable deny trên mọi RS/region.

### 19.6. Recovery criteria

- Issued exp nằm trong approved policy.
- Client renew thành công mà không tạo burst.
- Token expired bị reject.
- Revoke propagation đạt objective.
- Cache không vượt exp/revocation budget.
- AS outage không gây fail-open.
- Long-running operations tuân theo policy.
- Metrics và alerts phản ánh đúng trạng thái.

## 20. Checklist production: chọn thời hạn

### Threat model và policy

- [ ] Lifetime được chọn theo risk tier, không theo một global default.
- [ ] Mỗi client/resource/scope profile có owner.
- [ ] Token scope và audience được giới hạn.
- [ ] Privileged actions có policy TTL/step-up riêng.
- [ ] Token format không được dùng làm lý do chọn TTL dài tùy tiện.
- [ ] Access token, refresh token và session lifetime được phân biệt.
- [ ] Idle timeout và absolute lifetime được định nghĩa.
- [ ] Long-running operations có expiry/re-auth semantics.
- [ ] Revocation objective được định nghĩa và đo.
- [ ] Policy có version, approver và review date.

### AS issuance và client renewal

- [ ] AS enforce maximum access-token lifetime.
- [ ] Client không thể tự nâng expires_in vượt policy.
- [ ] AS trả expires_in theo contract.
- [ ] exp/introspection metadata contract được xác định nếu RS cần.
- [ ] Refresh token không được gửi tới RS.
- [ ] Refresh token idle/absolute lifetime rõ.
- [ ] Rotation/reuse detection được kiểm thử khi áp dụng.
- [ ] Client renew trước expiry với safety margin.
- [ ] Renewal có jitter/backoff.
- [ ] Concurrent refresh được xử lý an toàn.
- [ ] Batch/service workloads có renewal strategy.

### RS, cache và revocation

- [ ] AS active=false khi token expired/revoked theo contract.
- [ ] RS không decode opaque token để suy exp.
- [ ] Positive cache TTL không vượt remaining exp minus skew.
- [ ] Missing exp không tạo infinite cache.
- [ ] Cache hit không extend absolute expiry.
- [ ] Cache key tách issuer/resource context.
- [ ] Cache value giữ metadata cần thiết, không chỉ Boolean active.
- [ ] Revocation deny-wins với in-flight responses.
- [ ] Event loss/lag có fallback bound.
- [ ] Critical routes có stale-cache policy rõ.
- [ ] AS/cache failure không tạo implicit fail-open.

### Time, capacity và observability

- [ ] AS/RS/cache clocks được đồng bộ và monitor.
- [ ] Skew margin nhỏ, được phê duyệt.
- [ ] Expiry boundary tests pass.
- [ ] Token issuance QPS được ước lượng và load test.
- [ ] Introspection QPS được đo riêng.
- [ ] Refresh burst/jitter được test.
- [ ] AS p95/p99, cache age và error rates được dashboard.
- [ ] Revocation propagation p99/p999 được đo theo region.
- [ ] Metrics labels bounded; không log raw tokens.
- [ ] Runbook lifetime/AS outage/revocation được cập nhật.

## 21. Kết luận

**Chọn thời hạn** là một quyết định security architecture và operations. Access-token lifetime giới hạn thời gian credential có thể được sử dụng; refresh/session lifetime điều khiển khả năng tiếp tục phiên; introspection cache TTL quyết định RS có thể dùng lại một quyết định active cũ trong bao lâu. Ba lớp này phải được thiết kế cùng nhau.

Với opaque access token, AS quản lý trạng thái tập trung và có thể revoke trước exp, nhưng RS chỉ nhìn thấy revoke theo tần suất introspection hoặc cơ chế invalidation. Vì vậy positive cache, event lag, clock skew và in-flight requests phải được tính vào revocation objective. Token hết hạn không tự dừng một operation đã được authorize trước đó nếu ứng dụng không có checkpoint/recheck policy.

Chọn TTL theo mức độ nhạy cảm, scope, audience, client type, credential exposure, revoke bound và AS capacity. Dùng lifetime ngắn cho quyền mạnh, tách grants theo resource, renew có jitter, clamp cache tới exp, bảo vệ refresh tokens và fail closed khi không thể có trusted token decision. Các con số TTL chỉ có ý nghĩa sau khi được kiểm thử, đo lường và phê duyệt theo threat model thực tế.

### Tài liệu tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access-token response, expires_in, refresh-token and grant semantics.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer credential use and error handling.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint and token lifecycle.
- **RFC 7662 — OAuth 2.0 Token Introspection:** active state and optional exp/token metadata.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource-specific token requests.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegated/downstream token issuance.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof-of-possession and replay mitigation.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth security hardening and refresh-token protection.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens:** introspection and authenticated principal mapping.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** reactive introspection.
- **Spring Boot Reference — OAuth2 Resource Server Configuration:** property configuration and externalized credentials.
- **OWASP OAuth 2.0 Cheat Sheet:** OAuth implementation security guidance.
- **OWASP Secrets Management Cheat Sheet:** protection and rotation of AS client credentials.
- **OWASP Logging Cheat Sheet:** avoiding exposure of tokens and sensitive authentication data.
