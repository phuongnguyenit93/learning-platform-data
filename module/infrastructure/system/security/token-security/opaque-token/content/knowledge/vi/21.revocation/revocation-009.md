# Propagation revocation

## 1. Propagation revocation là gì và vì sao quan trọng?

Trong OAuth 2.0, **revocation** là hành động làm một token không còn được phép sử dụng trước khi thời hạn thông thường của token kết thúc. **Propagation revocation** (*lan truyền thông tin thu hồi*) là quá trình đưa quyết định vô hiệu hóa đó từ **Authorization Server (AS)** đến **mọi thành phần có thể đang chấp nhận token**, nhất là **Resource Server (RS)**, API gateway, cache introspection, các replica và vùng triển khai khác nhau.

Một token bị đánh dấu `revoked` tại AS **không đồng nghĩa** tất cả RS sẽ lập tức từ chối token trong cùng một mili giây. Nếu một RS vừa cache kết quả introspection `active: true`, RS có thể tiếp tục chấp nhận token trong khoảng thời gian đã được chính sách cache cho phép, trừ khi có cơ chế vô hiệu cache nhanh hơn.

Ví dụ:

~~~text
10:00:00  Orders API introspect token T1 -> active=true.
          Cache kết quả trong 30 giây, đến 10:00:30.

10:00:05  Chủ tài khoản yêu cầu AS thu hồi T1.
          AS ghi revoked=true và xác nhận yêu cầu.

10:00:06  AS introspection mới trả active=false cho T1.
          Nhưng Orders API vẫn có cache active=true trước đó.

10:00:30  Cache Orders hết TTL; introspection lại -> active=false.
          Orders API từ chối T1.
~~~

Trong trường hợp này, **AS hoàn tất thu hồi tại 10:00:05 nhưng RS có thể ngừng chấp nhận ở 10:00:30**. Độ trễ quan sát được có thể khoảng **25 giây**. Đây là *revocation propagation delay*, không phải *access token lifetime*.

**Mục tiêu bảo mật:** xác định rõ token cần được ngừng chấp nhận ở những nơi nào, sau bao lâu, bằng cơ chế gì, và hệ thống phải xử lý thế nào khi cache hoặc hạ tầng không nhận được thông tin thu hồi.

Bài thuộc chương **Revocation** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Trọng tâm là lan truyền thu hồi trong hệ thống **opaque access token** của OAuth 2.0, kết nối với RFC 7009, token introspection theo RFC 7662, scope, audience, thời hạn, caching, độ nhất quán dữ liệu và khả năng chịu lỗi.

### 1.1. Ba câu hỏi phải được tách riêng

| Câu hỏi | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| **Đã nhận yêu cầu revoke chưa?** | Client → AS | Endpoint xử lý yêu cầu, xác thực caller và trả phản hồi theo hợp đồng |
| **AS đã đánh dấu token inactive chưa?** | AS / Token Store | Nguồn trạng thái có thẩm quyền không còn coi token là active |
| **Mọi nơi sử dụng token đã ngừng chấp nhận chưa?** | RS, gateway, cache, region | Quyết định mới đã được phản ánh trong đường xử lý request thực tế |

Ba điều kiện này không nhất thiết xảy ra đồng thời. Không nên lấy HTTP 200 của revocation endpoint làm bằng chứng rằng **mọi request đang chạy đã bị dừng**, hoặc rằng **mọi cache tích cực đã được xóa**.

## 2. Những thành phần tham gia lan truyền thu hồi

Một hệ thống thực tế có thể gồm:

- **OAuth client:** ứng dụng giữ access token, có thể yêu cầu thu hồi token được phép quản lý.
- **Resource Owner:** người dùng có thể yêu cầu đăng xuất, rút quyền truy cập hoặc báo token bị lộ thông qua một chức năng được AS hỗ trợ.
- **Authorization Server:** quyết định và ghi trạng thái thu hồi, quản lý grant, client, token family và endpoint introspection.
- **Token Store:** nguồn trạng thái token; có thể được phân phối qua database primary/replica hoặc hệ thống cache.
- **Introspection endpoint:** trả `active` và metadata cho RS caller đã được xác thực và phân quyền.
- **Resource Server:** xác minh token theo audience/scope, có thể cache kết quả introspection dương.
- **API gateway / auth proxy:** đôi khi xác minh token thay RS hoặc giữ cache xác minh riêng.
- **Message broker / event bus:** có thể phát thông báo thu hồi đến các RS/cache nếu hệ thống triển khai push invalidation.
- **Monitoring / audit:** đo thời gian sự kiện revoke đến lúc các thành phần ngừng chấp nhận token, không phải nguồn cấp quyền.

~~~mermaid
flowchart LR
    C[OAuth Client / Resource Owner] -->|Revocation request| AS[Authorization Server]
    AS -->|Commit trạng thái| ST[(Token Store)]
    ST -->|State read| I[Introspection endpoint]
    RS1[Orders RS-A] -->|Introspection| I
    RS2[Orders RS-B] -->|Introspection| I
    RS3[Payments RS] -->|Introspection| I
    AS -->|Revocation event nếu hỗ trợ| EB[(Event bus)]
    EB -->|Invalidate| CA[(RS-A cache)]
    EB -->|Invalidate| CB[(RS-B cache)]
    CA --> RS1
    CB --> RS2
~~~

Sơ đồ là **kiến trúc minh họa**, không phải tất cả hệ thống đều phải có event bus. Trong mô hình đơn giản, **introspection mới trên mỗi request** có thể đủ để phản ánh trạng thái thu hồi, miễn AS/Token Store nhất quán và đủ khả dụng.

### 2.1. Thu hồi một token không phải lúc nào cũng thu hồi mọi token

Một user grant có thể sinh nhiều access token và refresh token. Chính sách phải định nghĩa rõ:

- Thu hồi **một access token** có làm các token khác thuộc cùng grant mất hiệu lực không?
- Thu hồi **refresh token** có kéo theo access token đã phát hành không?
- Thu hồi **toàn bộ grant**, **client session** hoặc **token family** làm mất hiệu lực những credential nào?
- Khi người dùng “đăng xuất khỏi mọi thiết bị”, quyền truy cập đã cấp cho ứng dụng bên thứ ba có được thu hồi theo cùng hành động không?

Theo **RFC 7009**, AS có thể thu hồi các token liên quan tùy chính sách, và quan hệ thu hồi refresh/access token cần được làm rõ. **Không giả định revocation của một token luôn thu hồi toàn bộ token hoặc mọi phiên đăng nhập.**

## 3. RFC 7009: client yêu cầu thu hồi token như thế nào?

**RFC 7009 — OAuth 2.0 Token Revocation** định nghĩa một **revocation endpoint** tại AS. Client gửi token cần thu hồi, thường qua POST với body form-encoded và cơ chế client authentication nếu được AS yêu cầu.

Ví dụ:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<token-to-revoke>&token_type_hint=access_token
~~~

Ở đây:

- `token` là tham số bắt buộc chứa giá trị token cần thu hồi.
- `token_type_hint` chỉ là **gợi ý tùy chọn** (ví dụ `access_token` hoặc `refresh_token`), không chứng minh token hợp lệ và không được làm thay thế việc tra trạng thái.
- AS phải **xác thực client phù hợp** và bảo đảm caller được phép thu hồi token theo chính sách; không cho caller bất kỳ thu hồi token của client khác.
- Revocation endpoint cần **HTTPS/TLS**; bản thân token là credential nhạy cảm, không được ghi vào logs, URL hoặc lỗi trả về.

### 3.1. HTTP 200 không xác nhận rằng token từng tồn tại

Một đặc điểm bảo mật quan trọng của RFC 7009: **AS trả HTTP 200 khi token đã thu hồi thành công hoặc giá trị token được gửi không hợp lệ/không còn nhận diện được**, với caller/request hợp lệ. Điều này tránh biến endpoint thành công cụ dò token có tồn tại hay không.

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Length: 0
~~~

Phản hồi trên chỉ minh họa; RFC 7009 không yêu cầu payload JSON `{"revoked":true}`. Client không được suy từ HTTP 200 rằng token đã từng hợp lệ, mọi refresh token đã bị thu hồi hay tất cả RS đã xóa cache.

Lỗi caller authentication hoặc request không hợp lệ được xử lý **riêng**; không biến mọi lỗi xác thực client thành HTTP 200. Khi loại token không được hỗ trợ, chuẩn có mã lỗi `unsupported_token_type`. Nếu AS không sẵn sàng, client cần phân biệt lỗi hạ tầng với phản hồi thu hồi thành công.

### 3.2. Idempotency của thao tác revoke

Về góc nhìn API, gọi revoke nhiều lần với cùng token đã thu hồi không nên làm token hoạt động trở lại:

~~~text
revoke(T1)  -> T1 inactive
revoke(T1)  -> T1 vẫn inactive
revoke(T1)  -> T1 vẫn inactive
~~~

Hệ thống có thể thực hiện **idempotent state transition** từ active sang revoked. Phản hồi HTTP 200 cho token không hợp lệ/đã thu hồi hỗ trợ hành vi này. Nhưng idempotency của endpoint **không giải quyết** việc một AS replica hoặc RS cache còn nhìn thấy trạng thái cũ.

### 3.3. Thứ tự hiệu lực và phản hồi revoke

Một thiết kế production nên coi **ghi trạng thái đã commit bền vững** là điều kiện trước khi xác nhận thao tác thu hồi thành công theo contract nội bộ. Không nên trả “đã thu hồi” trong UI nếu yêu cầu mới chỉ được đẩy vào hàng đợi mà chưa có cam kết có thể bảo đảm.

Nếu hệ thống lựa chọn kiểu xử lý bất đồng bộ, phải phân biệt **“đã nhận yêu cầu”** và **“đã có hiệu lực”** trong hợp đồng nội bộ. Không thay đổi ngữ nghĩa RFC 7009 hoặc hứa thu hồi tức thời khi thực tế vẫn còn replication và caches cần cập nhật.

## 4. Token Store và trạng thái revocation có thẩm quyền

Với opaque reference access token, AS thường lưu **handle khó đoán** và metadata trạng thái tương ứng.

~~~text
token = BASE64URL(CSPRNG(32 bytes))
lookup_key = HMAC_SHA256(as_lookup_secret, token)

TokenStore[lookup_key] = {
    token_id: "tok-9c4f",         # định danh nội bộ, không phải Bearer token
    issuer: "https://auth.example.com",
    client_id: "shop-web",
    subject_id: "user-42",
    grant_id: "grant-105",
    scopes: ["orders.read", "orders.write"],
    audiences: ["https://api.example.com/orders"],
    issued_at: 1893455100,
    expires_at: 1893456000,
    revoked_at: null,
    state_version: 8
}
~~~

Đây là **pseudocode/schema minh họa**, không phải định dạng do OAuth bắt buộc. `token_id` là ID nội bộ dùng cho quản lý trạng thái hoặc thông báo vô hiệu cache; không được để nó trở thành Bearer credential dễ đoán.

Khi thu hồi:

~~~text
transaction:
    row = find_authorized_token_to_revoke(client, token)
    if row exists and row.revoked_at is null:
        row.revoked_at = authoritative_server_now()
        row.state_version += 1
        persist(row)
        append_revocation_outbox_event(row.token_id, row.state_version)
commit
~~~

Nếu không tìm thấy token thuộc phạm vi được phép, AS tuân chính sách và phản hồi protocol phù hợp mà **không tiết lộ token của bên khác**. Phần `outbox_event` là lựa chọn kiến trúc khi triển khai push, không phải trường của RFC 7009.

### 4.1. Invariant: trạng thái revoked không được hồi sinh

Các bất biến quan trọng:

1. Một token bị thu hồi **không được trở lại active** vì retry, replication lag hay event đến sai thứ tự.
2. Introspection mới dựa trên nguồn state có thẩm quyền phải trả `active:false` đối với token đã revoked.
3. Không ghi đè `revoked_at` thành null khi bản sao dữ liệu cũ đồng bộ đến.
4. Token đã hết hạn không được phát sinh hiệu lực mới do gia hạn cache hay điều chỉnh local clock.
5. Thu hồi có thể có phạm vi grant/family rộng hơn một token ID; phải xác định rõ khi thiết kế.

Với cơ sở dữ liệu phân tán, phiên bản trạng thái tăng dần (*monotonic version*) hoặc cách mã hóa state transition bất biến có thể giúp chống việc trạng thái cũ ghi đè trạng thái mới. Tuy nhiên, **version chỉ hữu ích nếu mọi reader/writer thật sự thực thi quy tắc so sánh và nguồn dữ liệu có bảo đảm nhất quán tương ứng**.

### 4.2. Khi cần dọn Token Store

Đừng xóa ngay mọi bản ghi revoked nếu việc xóa khiến:

- AS replica cũ vẫn thấy token active và có thể trả sai.
- Hệ thống mất dấu **tombstone** cần thiết để chống bản ghi cũ “sống lại”.
- Pipeline event/invalidation không còn metadata định tuyến theo token/grant.
- Audit an ninh bị mất dữ liệu trước thời hạn retention.

Retention của bản ghi revoked/tombstone nên ít nhất đủ để ngăn token còn trong cửa sổ tồn tại bị tái chấp nhận theo **threat model, TTL, replication và chính sách khôi phục**. Không có một retention cố định do RFC 7009 áp cho mọi kiến trúc.

## 5. RFC 7662: khi nào Resource Server nhìn thấy token đã bị revoke?

**Token Introspection** theo RFC 7662 cho phép RS xác minh opaque token với AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-orders-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

AS có thể trả khi token đang hoạt động:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "shop-web",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
~~~

Sau khi token bị thu hồi và trạng thái đó đã hiển thị tới introspection:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

**HTTP 200 của introspection không phải bằng chứng token còn hiệu lực.** RS phải đọc chính xác `active` ở dạng Boolean; `"active": "false"` hoặc thiếu `active` không phải response hợp lệ để cấp quyền.

Theo RFC 7662, `active` là trường bắt buộc của phản hồi introspection thành công; các metadata khác như `scope`, `aud`, `iss`, `exp` là tùy chọn theo chuẩn nhưng có thể bắt buộc trong **hợp đồng AS–RS**. Nếu RS yêu cầu audience thì cần `aud` đáng tin cậy hoặc chính sách introspection ràng buộc danh tính RS caller được kiểm chứng.

### 5.1. Introspection là phép đo trạng thái tại một thời điểm

Một phản hồi `active:true` có nghĩa AS **coi token còn active tại thời điểm đánh giá**, không bảo đảm trạng thái vẫn đúng ở mọi thời điểm sau đó.

~~~mermaid
sequenceDiagram
    autonumber
    participant RS as Orders RS
    participant AS as AS Introspection
    participant ST as Token Store
    participant C as Client
    RS->>AS: Introspect T1
    AS->>ST: Read token state
    ST-->>AS: active
    AS-->>RS: active=true
    C->>AS: Revoke T1
    AS->>ST: Commit revoked_at
    ST-->>AS: committed
    AS-->>C: HTTP 200
    Note over RS,AS: RS đã nhận một kết quả active cũ
    RS->>AS: Introspect lại T1 sau TTL/cache invalidation
    AS->>ST: Read state revoked
    ST-->>AS: revoked
    AS-->>RS: active=false
~~~

Nếu RS **không cache** và AS/Token Store bảo đảm read nhất quán, request mới đến sau khi commit có thể thấy trạng thái mới ngay trong lượt introspection. Nhưng điều đó không tự giải quyết **request đang xử lý**, **replica lag** hoặc **cache** ở các hop khác.

### 5.2. AS phải bảo vệ introspection endpoint

Việc thử introspect một token nhặt được không được trở thành kênh liệt kê tài khoản hoặc quan sát trạng thái credential. AS cần:

- Xác thực và **phân quyền RS caller** được phép hỏi về token.
- Giới hạn metadata theo caller và audience khi cần.
- Bảo vệ TLS và credential introspection.
- Rate limit, audit và xử lý lỗi không lộ token thô.
- Không trả metadata nhạy cảm đi kèm `active:false` chỉ để debug.

Với caller không được phép nhìn token, AS có thể dùng phản hồi không tiết lộ trạng thái theo policy; RS phải tuân đúng hợp đồng và không bỏ qua kiểm tra audience/scope.

## 6. Đường lan truyền từ AS đến nhiều RS: ba cơ chế nền tảng

Có ba cơ chế thường được kết hợp:

1. **Xác minh đồng bộ:** mỗi request gọi introspection đến AS/nguồn trạng thái tin cậy.
2. **Polling / cache TTL:** RS tạm giữ kết quả `active:true` trong TTL giới hạn, sau đó xác minh lại.
3. **Push invalidation:** AS hoặc dịch vụ trạng thái phát sự kiện thu hồi để RS/gateway chủ động xóa cache hoặc đánh dấu token đã vô hiệu.

| Cơ chế | Độ trễ thấy revoke | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| Introspection mỗi request, không positive cache | Phụ thuộc state visibility và network | Thu hồi nhanh nếu AS nhất quán | Tăng latency, tải AS, phụ thuộc availability |
| Positive cache TTL ngắn | Có thể chậm đến hết TTL cộng lag trạng thái | Giảm tải đáng kể | Có cửa sổ chấp nhận token revoked |
| Push event invalidation | Có thể nhanh theo delivery/processing | Giảm cửa sổ stale mà vẫn cache được | Cần broker, event ordering, retry, auth, xử lý mất sự kiện |
| Push + TTL fallback | Thường nhanh nhờ push; TTL vẫn là chốt chặn | Cân bằng latency/tải/thu hồi | Phức tạp hơn, phải đo cả đường push và TTL |
| Denylist trạng thái tập trung | Có thể truy vấn revoke nhanh | Dễ phản ánh state chặn | Nếu mọi request vẫn cần network thì phụ thuộc availability; denylist cần TTL/HA |

**Không có cơ chế nào tự tạo bảo đảm “instant revocation” trong mọi điều kiện phân tán.** Sản phẩm phải nêu rõ mục tiêu độ trễ và bảo đảm hệ thống.

### 6.1. Xác minh mỗi request

Ở mô hình không cache:

~~~text
request -> RS -> AS introspection -> token state
                     |
                     +-- active=false -> RS từ chối
                     +-- active=true  -> RS kiểm tra aud/scope/ACL
~~~

Ưu điểm: token mới bị thu hồi có thể được phát hiện ngay khi AS nhận commit. Nhược điểm: RS tăng số lần gọi AS; hỏng AS có thể làm mọi request không có bằng chứng xác minh.

**Không fail open:** nếu AS timeout/HTTP 5xx và RS không có kết quả cache đủ tin cậy, RS không được dùng token như hợp lệ.

### 6.2. Polling bằng cache TTL

RS lưu `active:true` trong tối đa `TTL_positive`. Sau TTL, request tiếp theo buộc phải introspect.

~~~text
RS cache miss:
  introspect -> active=true -> cache 15 seconds

RS cache hit còn TTL:
  sử dụng metadata đã xác minh, tiếp tục ACL

RS cache expired:
  introspect lại; không dùng kết quả cũ
~~~

Đây là cách thực tế để giảm tải, nhưng tốc độ lan truyền phụ thuộc TTL, replica lag và ranh giới consistency. Cache TTL phải **không vượt token expiration `exp`** hoặc chính sách được duyệt.

### 6.3. Push invalidation qua event

Một message broker có thể phân phát sự kiện `TOKEN_REVOKED` tới các RS đang cache token.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client / Security Admin
    participant AS as Authorization Server
    participant DB as Token Store + Outbox
    participant EV as Event Bus
    participant A as Orders RS-A
    participant B as Orders RS-B
    C->>AS: POST /revoke token T1
    AS->>DB: Transaction: revoked + outbox event
    DB-->>AS: Commit OK
    AS-->>C: 200 (theo RFC 7009)
    DB->>EV: Publish committed TOKEN_REVOKED
    EV-->>A: token_id, issuer, version
    EV-->>B: token_id, issuer, version
    A->>A: Remove cached positive decision; mark tombstone if configured
    B->>B: Remove cached positive decision; mark tombstone if configured
    Note over A,B: Request sau đó introspect lại hoặc áp dụng deny state
~~~

Event push chỉ nên chứa **định danh kỹ thuật cần thiết**, không phát raw Bearer token đến mọi subscriber. Luồng outbox trong hình giúp giảm khả năng AS đã commit revocation nhưng mất sự kiện khi process crash. Nó **không tự bảo đảm exactly-once delivery**; consumers vẫn phải idempotent và bảo vệ ordering.

## 7. Độ trễ lan truyền thu hồi và SLO

Để thiết kế và kiểm chứng, cần đo từ **một mốc revocation có thẩm quyền** (ví dụ transaction chuyển state đã commit) tới **mốc cuối cùng mà RS trong phạm vi phải bảo vệ còn có thể chấp nhận token theo policy**.

Một cách chia thành phần:

| Thành phần | Ký hiệu | Nguồn phát sinh |
| --- | --- | --- |
| Commit/visibility của revoked state tới mọi introspection reader | `D_state` | Database replication, region lag, index/cache của AS |
| Positive cache ở RS/gateway | `T_cache` | TTL được cấu hình và thời điểm RS cache lần cuối |
| Event publish/delivery/process nếu có push | `D_event` | Broker lag, retry, subscriber delay |
| Clock uncertainty và safety margin | `D_clock` | Drift, delay đo lường, timestamp interpretation |
| Request đã được chấp nhận và đang chạy | `D_inflight` | Thời gian thực thi, transaction, revalidation policy |

**Đường TTL không có push:** dưới các giả định rằng AS không trả active stale sau khi `D_state` đã kết thúc, RS tuân hard TTL và không cache quá hạn, một **ước lượng bảo thủ** cho độ trễ chấp nhận request mới là:

\[
D_{\text{visibility}} \lesssim D_{\text{state}} + T_{\text{cache}} + D_{\text{clock}}
\]

Biểu thức trên là **mô hình ngân sách thiết kế**, không phải bất đẳng thức do RFC bảo đảm. Nếu AS tiếp tục phục vụ response stale vô hạn, cache bị kéo dài khi lỗi hoặc có cache ẩn ở gateway, giới hạn này **không còn đúng**.

Với **push + TTL fallback**, trong điều kiện event được phân phối và xử lý thành công, đường push có thể giảm trễ xuống quanh `D_event`; còn trường hợp event thất lạc, **hard TTL** phải giới hạn lần xác minh lại. Cần kiểm tra cả trường hợp dữ liệu AS vẫn chưa nhất quán tại thời điểm RS introspect lại.

### 7.1. Ví dụ ngân sách 30 giây

Giả sử:

~~~text
SLO: 99,9% token bị thu hồi phải ngừng được chấp nhận
     cho request MỚI tại mọi Orders RS trong vòng 30 giây.

D_state upper budget   = 4 seconds
T_cache upper bound    = 20 seconds
D_clock safety budget  = 2 seconds
Other bounded overhead = 2 seconds

Budget tổng            = 28 seconds
~~~

Đây là **mô hình ví dụ**, không phải mức bảo đảm chung của OAuth 2.0. Mức `99,9%` cần được đo bằng sự kiện thực tế và phân tích đường đi xấu nhất; không thể khẳng định chỉ vì các giá trị cấu hình cộng lại nhỏ hơn 30.

### 7.2. Điều gì không nằm trong SLO “ngừng chấp nhận request mới”?

Một request có thể được RS **xác thực trước thời điểm revoke** rồi tiếp tục chạy:

~~~text
10:00:00  PATCH /orders/123 được xác thực.
10:00:01  AS revoke token.
10:00:03  RS commit thay đổi.
~~~

Revocation không mặc định **hủy transaction đang chạy, quay lui side effect hoặc xóa dữ liệu đã trả**. Với hành động nhạy cảm, có thể thêm **revalidation trước commit**, cancellation hoặc kiểm tra trạng thái grant trong transaction; đây là **chính sách nghiệp vụ bổ sung**, không tự được RFC 7009 áp đặt.

Khi công bố SLO, hãy tách rõ:

- **Ngừng chấp nhận authentication mới** tại mỗi RS.
- **Ngừng thực thi request mới** sau khi authentication bị chặn.
- **Xử lý in-flight requests** và những side effects đã xảy ra.

### 7.3. Đo thay vì suy đoán từ TTL

Monitoring cần đo tối thiểu:

- Thời gian từ `revoked_state_committed` đến khi AS introspection trả `active:false` ở mọi region.
- Thời gian event outbox được publish, delivered và processed nếu có.
- Thời điểm từng RS cache hit/miss/invalidation và kết quả revalidation.
- Thời điểm request mới cuối cùng có thể được chấp nhận bằng token đã thu hồi trong bài test kiểm soát.

Không dùng raw token làm nhãn metric. Nếu cần liên kết dữ liệu phục vụ đo độ trễ, dùng **opaque token ID nội bộ hoặc correlation ID được bảo vệ** và đặt retention phù hợp.

## 8. Thiết kế positive introspection cache không kéo dài token đã revoke

Một cache tích cực cho phép RS tránh gọi introspection trên mọi request. Nhưng mỗi entry `active:true` tạo ra **một quyết định xác minh có giới hạn thời gian**, không phải giấy phép vĩnh viễn.

### 8.1. TTL bị chặn bởi token expiration

Giả sử chính sách cho Orders API:

~~~text
max_positive_ttl = 15 seconds
clock_safety_margin = 2 seconds
~~~

Nếu introspection trả `exp` còn **9 giây** trước hạn:

~~~text
ttl = max(0, min(
    max_positive_ttl,
    exp - now_utc_seconds - clock_safety_margin
))

ttl = max(0, min(15, 9 - 2)) = 7 seconds
~~~

**RS chỉ được cache tối đa 7 giây** trong ví dụ. Không cache đủ 15 giây rồi vô tình chấp nhận token sau `exp`.

Một nguyên tắc triển khai:

\[
TTL_{\text{positive}}=\max(0,\min(TTL_{\text{policy}},exp-now-\delta))
\]

Trong đó `δ` là safety margin được thiết kế phù hợp với clock uncertainty và hiệu năng. **Công thức chỉ an toàn khi đồng hồ server được quản lý tốt**; nếu RS chạy chậm 40 giây mà margin chỉ 2 giây, cache vẫn có thể giữ token quá hạn thực tế.

Theo RFC 7662, `exp` là metadata **tùy chọn**. Nếu AS không trả `exp`, RS phải có **hợp đồng TTL rõ ràng** hoặc quyết định không cache. Không tự giả định opaque token còn hạn 24 giờ.

### 8.2. Cache key phải chứa ngữ cảnh đã xác minh

Không cache global chỉ bằng `token` nếu có nhiều issuer, audience, tenant hoặc caller introspection:

~~~text
cache_key = (
    trusted_issuer_id,
    introspection_caller_identity,
    expected_resource_audience,
    HMAC_SHA256(local_cache_key, raw_bearer_token)
)

cache_value = (
    validated_active_metadata,
    expiry_deadline,
    policy_version
)
~~~

**HMAC key** là một lựa chọn bảo vệ cache token reference; không phải thuật toán RFC bắt buộc. Không đưa Bearer token thô vào log hoặc metrics để làm cache key. Cần bảo vệ khóa HMAC, cached metadata, đường quản lý cache và nội dung memory dump.

Nếu AS áp dụng **audience-aware introspection theo RS caller**, cùng một token có thể được trả `active:true` cho Orders nhưng `active:false` cho Payments. **Kết quả Orders không thể chuyển sang Payments** chỉ vì token text trùng nhau.

### 8.3. Wall-clock và monotonic deadline

Một RS có thể sử dụng:

~~~text
now_wall = synchronized_unix_seconds()
now_mono = monotonic_now()

ttl = calculate_safe_positive_ttl(result.exp, now_wall)
deadline_mono = now_mono + ttl

cache.put(key, result, deadline_mono)

on_cache_hit:
    require monotonic_now() < deadline_mono
    require cached_result_not_tombstoned_or_invalidated
    require token_time_policy_still_satisfied
~~~

Monotonic clock thích hợp để đếm TTL **trong cùng một máy/tiến trình**. Không copy monotonic timestamp của RS-A sang RS-B như một Unix epoch; cache phân tán cần cơ chế deadline tương thích với clock và dữ liệu của chính nó.

### 8.4. Cache `active:false`

Một cache âm có thể giúp giảm chi phí khi kẻ tấn công gửi rất nhiều token không tồn tại, nhưng có hai cạm bẫy:

- Token vừa phát hành có thể chưa được replica introspection nhận biết do **replication lag**.
- Một AS outage/HTTP 5xx **không** có nghĩa token `active:false`.

Vì vậy, nếu áp dụng **negative caching**, TTL phải ngắn, có chính sách riêng và không gộp các lỗi hạ tầng vào kết quả âm đáng tin. Cũng không để cache âm của issuer/RS-A được tái sử dụng cho issuer/RS-B không tương ứng.

### 8.5. Không cho cache được "gia hạn khi có hit"

Anti-pattern:

~~~text
on_cache_hit:
    cache.extend_ttl(15 seconds)   # SAI: sliding TTL vô hạn
~~~

Nếu entry cứ được làm mới TTL sau mỗi lần truy cập, một token bị revoke có thể vẫn active mãi ở RS đang chịu tải cao.

Cách đúng là **hard expiry từ thời điểm kết quả được AS xác minh** hoặc một cơ chế tái xác minh mới qua AS; cache hit không tự tạo ra bằng chứng mới về hiệu lực token.

## 9. Push invalidation: sự kiện, định danh, xác thực và reliability

Push invalidation có thể giảm thời gian RS giữ quyết định `active:true` sau revoke, nhưng chỉ an toàn nếu bảo vệ **toàn bộ event pipeline**.

### 9.1. Payload không chứa raw token

Một message minh họa:

~~~json
{
  "event_id": "evt-8341",
  "event_type": "TOKEN_REVOKED",
  "issuer_id": "commerce-as",
  "token_id": "tok-9c4f",
  "grant_id": "grant-105",
  "state_version": 9,
  "occurred_at": "2026-12-05T03:00:05Z"
}
~~~

Đây là **schema ứng dụng minh họa**, không phải format sự kiện do RFC 7009 hay RFC 7662 quy định.

- `event_id` hỗ trợ dedup/retry.
- `issuer_id` ngăn nhầm tenant/issuer.
- `token_id` là định danh **nội bộ không phải Bearer credential**.
- `grant_id` có thể dùng để thu hồi cả nhóm token theo policy; không phải hệ thống nào cũng cần trường này.
- `state_version` giúp xử lý ordering.
- `occurred_at` hữu ích để quan sát latency, **không được dựa duy nhất vào timestamp để giải quyết xung đột** nếu các node lệch đồng hồ.

**Câu hỏi tích hợp quan trọng:** RS biết `token_id` nào tương ứng với entry cache? Nếu RS chỉ có HMAC theo khóa riêng, event AS không thể tự tính HMAC đó. Cần một mapping tin cậy từ introspection metadata, một registry token ID trong RS, hoặc chiến lược xóa cache theo grant/issuer/namespace. **Không phát raw Bearer token lên event bus chỉ để xóa cache dễ hơn.**

### 9.2. Bảo vệ người phát và nhận sự kiện

Subscriber phải xác minh sự kiện đến từ nguồn tin cậy. Các biện pháp:

1. Broker dùng **mTLS/TLS**, service authentication và ACL publish/subscribe.
2. Chỉ service/AS được phép phát sự kiện revocation vào topic phù hợp.
3. Event schema và issuer/tenant được validate; chặn dữ liệu giả gây xóa cache hàng loạt hoặc lộ metadata.
4. Nếu event vượt ranh giới broker hoặc vùng tin cậy, cân nhắc **chữ ký/đảm bảo toàn vẹn** phù hợp.
5. Audit truy cập topic, bảo vệ dead-letter queue và tránh lộ subject/client ID.

**Một revocation event giả** có thể gây từ chối dịch vụ bằng cách xóa cache hoặc đánh dấu token hợp lệ là revoked; cần xác thực nguồn, dù xóa cache thường dẫn tới introspection lại chứ không trực tiếp cấp quyền.

### 9.3. At-least-once và idempotency

Message bus có thể gửi cùng event nhiều lần. Handler nên idempotent:

~~~text
on_event(TOKEN_REVOKED event):
    verify_event_source_and_schema(event)
    require event.issuer_id in allowed_issuers
    require event.state_version is valid

    current_version = stored_version(event.token_id)
    if event.state_version <= current_version:
        acknowledge_as_duplicate_or_old()
        return

    store_version_and_revoked_tombstone(
        event.token_id, event.state_version
    )
    evict_matching_positive_cache_entries(event.token_id)
    acknowledge_event()
~~~

Đây là mã giả; lưu version/tombstone và xóa cache phải được phối hợp để tránh race. Không xóa trạng thái revoked khi nhận event cũ kiểu `TOKEN_ISSUED`.

### 9.4. Outbox pattern để tránh mất sự kiện

Sai:

~~~text
commit revoke to DB
publish event directly
# process crash ngay giữa hai bước => không có event
~~~

Mô hình có thể dùng **transactional outbox**:

~~~text
DB transaction:
    mark token revoked
    insert durable outbox event
commit

outbox dispatcher:
    publish event to broker
    mark event delivered (retry khi thất bại)
~~~

Outbox làm giảm nguy cơ mất event giữa commit và publish, nhưng **không tự bảo đảm subscriber nhận đúng một lần**. Subscriber vẫn cần idempotency, replay/anti-entropy và monitoring backlog.

## 10. Race condition: response introspection cũ hồi sinh cache

Một lỗi khó phát hiện:

~~~text
t0  RS-A gửi introspection cho T1.
t1  AS đọc T1 = active=true, response bị chậm trên mạng.
t2  T1 bị revoke, AS phát TOKEN_REVOKED.
t3  RS-A nhận event, xóa cache của T1.
t4  Response introspection tạo tại t1 mới tới RS-A: active=true.
t5  RS-A ghi active=true vào cache một lần nữa.  # RACE!
~~~

Khi đó **push event đã xử lý thành công vẫn không bảo đảm cache sạch**, vì kết quả cũ đến trễ. Cần chống việc *stale reinsert*.

### 10.1. Dùng version, generation hoặc tombstone

Một phương án:

~~~text
on_introspection_start(token_key):
    observed_generation = local_revocation_generation(token_key)

on_introspection_success(active=true):
    current_generation = local_revocation_generation(token_key)
    if current_generation != observed_generation:
        do_not_cache_stale_positive_response()
        revalidate_against_authoritative_state_if_required()
    else:
        cache_positive_response_with_hard_ttl()

on_revocation_event(token_id, version):
    increase_local_revocation_generation_for_matching_token(token_id)
    persist_tombstone_if_design_requires()
    invalidate_matching_cache()
~~~

Giải pháp cần bảo đảm **mapping giữa cache key và token_id** đáng tin, thao tác update và cache put không bị race thứ hai, và event state không mất khi restart. Một thư viện cache có compare-and-set hoặc các atomic primitives có thể hỗ trợ.

**Không chỉ so timestamp `occurred_at`** nếu clocks giữa AS/RS không đồng bộ đủ tốt. `state_version` tăng đơn điệu trong phạm vi token/grant và token epoch thường có ý nghĩa ordering tin cậy hơn.

### 10.2. Nếu không có version/tombstone?

Nếu triển khai không thể chống mọi race bằng event invalidation, **hard TTL ngắn** vẫn cần là cơ chế bảo vệ dự phòng. Hệ thống rủi ro cao nên chọn xác minh trạng thái đồng bộ ở điểm quyết định quan trọng, thay vì quảng cáo push “revoke ngay” mà không kiểm thử race.

### 10.3. Invalidation fan-out đến nhiều layer

Một token có thể được cache ở:

- API gateway.
- RS instance A/B/C.
- Shared Redis/distributed cache.
- Local Caffeine/Guava cache tại mỗi JVM.
- Sidecar/proxy xác thực.

Evict entry trong **Redis** không xóa entry local đã copy sang mỗi JVM. Event phải tới đúng các cache **đang thực sự tham gia quyết định authentication**, hoặc thiết kế phải dùng một lớp duy nhất có semantics rõ ràng.

## 11. Multi-region và độ nhất quán của trạng thái revoked

Hệ thống có nhiều vùng:

~~~text
Region A:
  AS primary / revoke writer
  Token Store primary

Region B:
  AS introspection replica
  Token Store replica

Region C:
  Resource Server và cache local
~~~

### 11.1. Replication lag tạo "active after revoke"

Tình huống:

~~~text
10:00:00.000  Region A commit revoked=true.
10:00:00.300  Region B chưa nhận thay đổi (replication lag).
10:00:00.350  RS-C introspect qua AS-B -> active=true (stale).
10:00:00.500  Region B nhận trạng thái revoked.
10:00:00.600  RS-C vẫn có thể cache kết quả active cũ.
~~~

Chỉ giảm TTL của RS xuống 30 giây không loại bỏ hoàn toàn nguy cơ nếu **introspection endpoint vẫn trả trạng thái stale**. Cần đánh giá **độ nhất quán của nguồn introspection** cùng TTL.

### 11.2. Các phương án kiến trúc

| Phương án | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Đọc state từ leader/authoritative partition | Thu hẹp cửa sổ stale | Latency cross-region, HA/partition tradeoff |
| Replication đồng bộ/quorum cho state nhạy cảm | Tăng consistency | Có thể giảm availability hoặc tăng latency |
| Revocation deny state phân phối tới các region | Chặn token sớm hơn khi event đến | Event ordering/availability và retention |
| Local replica + hard TTL ngắn | Dễ mở rộng, chi phí thấp | Chấp nhận bounded lag nếu kiểm soát được |
| Bám AS region theo tenant/token family | Giảm cross-region ambiguity | Cần routing tin cậy, failover đúng contract |

**Không có một phương án tối ưu cho mọi hệ thống.** Với Payments API có thay đổi tài chính, mục tiêu consistency có thể nghiêm ngặt hơn API đọc thông tin ít nhạy cảm; phải ghi rõ sự đánh đổi.

### 11.3. Network partition và fail closed

Khi Region B mất kết nối với nguồn revocation authoritative:

- Nếu AS-B không bảo đảm state còn tươi, **không nên tiếp tục trả `active:true` vô thời hạn từ replica stale**.
- AS có thể trả lỗi hạ tầng/verification unavailable cho các token không thể xác minh đúng policy.
- RS chỉ dùng cache của chính mình **nếu còn hard TTL và đúng issuer/audience/caller context**.
- Khi cache hết hạn, RS **fail closed** thay vì “tạm thời bỏ qua revocation”.

Nếu doanh nghiệp chủ ý chấp nhận một **staleness budget** trong network partition, nó phải có giới hạn đo được, được đánh giá rủi ro và bảo đảm không trái với SLO bảo mật. Không tự biến quyết định này thành hành vi mặc định của mọi dịch vụ.

### 11.4. Cẩn trọng khi restore backup

Phục hồi Token Store từ snapshot **trước khi revoke** có thể khiến token bị thu hồi xuất hiện lại như active. Cần quản lý:

- Revocation log/tombstone được lưu và replay sau restore.
- State version hoặc epoch không đi lùi.
- Những token có trạng thái không thể khẳng định sẽ bị từ chối theo policy.
- Runbook DR có kiểm thử cụ thể cho token đã revoked trước snapshot.

**Disaster recovery không được hồi sinh access token đã bị vô hiệu**, đặc biệt khi token có quyền ghi hoặc thanh toán.

## 12. Thu hồi refresh token, grant và token family lan truyền như thế nào?

Access token không phải credential duy nhất trong OAuth 2.0. Một grant có thể gồm:

~~~text
grant-105
  ├── refresh-token R1
  ├── access-token A1 (Orders, read)
  ├── access-token A2 (Orders, write)
  └── access-token A3 (Reports, read)
~~~

Khi revoke `R1`, AS có thể **đồng thời làm các access token liên quan không còn active** tùy chính sách. RFC 7009 cho phép và thảo luận việc vô hiệu những token dựa trên cùng grant; **phạm vi cascade phải được công bố rõ** trong hợp đồng AS và hệ thống.

### 12.1. Revoke access token vs refresh token

| Hành động | Tác dụng tối thiểu mong đợi trong chính sách ví dụ | Điều cần xác nhận |
| --- | --- | --- |
| Revoke `A1` | `A1` không còn được chấp nhận | Có ảnh hưởng `A2`, `A3` hoặc `R1` không? |
| Revoke `R1` | Không thể tiếp tục dùng `R1` để xin token mới | Access tokens đã phát hành có bị thu hồi cascade không? |
| Revoke toàn bộ grant `grant-105` | Không dùng credential dựa trên grant đó | Cần vô hiệu những token còn sống và replica/cache tương ứng |
| Disable client `shop-web` | AS ngừng cấp/quyết định chấp nhận theo policy | Các access token cũ có lập tức inactive hay còn TTL? |
| Logout khỏi BFF session | Browser không còn session BFF | Token AS và grant có được thu hồi không? |

Một lời hứa UI “Đăng xuất khỏi mọi thiết bị” cần chỉ rõ **session nào** và **token nào** thật sự mất hiệu lực. Đăng xuất khỏi một website không tự bảo đảm access token đã phát cho client độc lập đều bị vô hiệu.

### 12.2. Refresh token rotation và replay detection

Với refresh token rotation, AS có thể phát hiện token cũ được dùng lại trái phép và quyết định thu hồi **token family hoặc grant**. Khi đó propagation phải phủ đến **tất cả access tokens** mà chính sách coi bị ảnh hưởng, không chỉ một refresh token.

Ví dụ:

~~~text
refresh token family F1
    R1 -> rotated to R2 -> rotated to R3

reuse of R1 detected
    => AS marks F1 compromised under policy
    => invalidates affected refresh/access tokens
    => events emitted for affected grant/family
~~~

Đây là **ví dụ policy**; cách AS xử lý reuse và phạm vi vô hiệu phải đúng grant, bảo vệ chống false positive và được kiểm thử. Không coi refresh rotation tự động làm các access token đã cấp mất hiệu lực nếu AS chưa áp dụng chính sách đó.

### 12.3. Chọn invalidation theo token hay theo grant

**Per-token event:** chi tiết, ít ảnh hưởng ngoài mục tiêu, nhưng có thể tạo hàng nghìn sự kiện khi revoke cả grant.

**Per-grant event:** gọn hơn khi cần thu hồi một họ token, nhưng RS cần biết token thuộc grant nào và bảo vệ tính riêng tư của metadata đó.

**Per-client/tenant event:** phù hợp khi xảy ra sự cố lớn, song fan-out cache và sự ảnh hưởng đến availability lớn hơn, phải kiểm soát quyền phát event.

## 13. Opaque token so với JWT khi lan truyền thu hồi

**Opaque access token** thường được RS kiểm tra qua AS: một trạng thái revoked được lưu tập trung có thể thể hiện ở lần introspection tiếp theo. Với **JWT access token ký số và RS xác minh offline**, RS có thể tiếp tục chấp nhận JWT còn `exp` dù AS đã revoke grant, **nếu không có đường cập nhật trạng thái bổ sung**.

| Khía cạnh | Opaque token + introspection | JWT JWS xác minh offline |
| --- | --- | --- |
| Phát hiện token bị revoke | AS trả `active:false` khi trạng thái mới hiển thị | Không biết revoke chỉ từ signature/`exp` |
| Phụ thuộc mạng tại request | Có nếu cache miss hoặc không cache | Thường không cần gọi AS nếu khóa xác minh đã có |
| Cửa sổ trễ | Replica lag + cache TTL + event delay | Có thể kéo dài đến `exp` nếu không có cơ chế trạng thái khác |
| Cách giảm độ trễ | Cache TTL ngắn, event invalidation, state consistency | JWT denylist/status check, introspection, ngắn TTL hoặc sender-constraints theo threat model |
| Khả năng điều tra | Có trạng thái token/grant trong AS | Cần bảo vệ event, denylist và JWT identifier theo thiết kế |
| Metadata riêng tư | RS nhận claim qua AS được phép | Payload JWS thường đọc được, chữ ký không mã hóa |

**Không phải JWT lúc nào cũng "không thu hồi được":** nếu triển khai denylist, introspection hoặc cơ chế trạng thái khác, JWT cũng có thể bị vô hiệu trước hạn. Đổi lại, hệ thống mất một phần lợi ích xác minh hoàn toàn offline.

**Không phải opaque lúc nào cũng "thu hồi tức thì":** cache dài và AS replica stale có thể làm thời gian lan truyền không đạt mục tiêu.

### 13.1. TTL ngắn là giảm rủi ro, không thay revocation

Access token sống 5 phút giới hạn thời gian lạm dụng nếu token bị lộ, nhưng không bảo đảm dừng trong 5 giây sau revoke. Nếu cần phản ứng gần thời gian thực, cần trạng thái được xác minh hoặc một kênh invalidation phù hợp.

### 13.2. Sender-constrained token

mTLS certificate-bound access token theo RFC 8705 hoặc DPoP theo RFC 9449 có thể giảm khả năng một kẻ chỉ lấy được token text sử dụng lại credential. Nhưng chúng **không thay thế revocation**, expiry, scope, audience hoặc quyền nghiệp vụ.

Nếu một khóa/chứng chỉ cũng bị xâm nhập, revoke vẫn cần lan truyền qua hệ thống; đừng dựa vào sender-constraining để loại bỏ SLO thu hồi.

## 14. Lỗi HTTP, an toàn khi AS mất kết nối và hành vi RS

Phân biệt ba điểm tương tác:

1. **Client → AS revocation:** RFC 7009; client yêu cầu thu hồi.
2. **RS → AS introspection:** RFC 7662; RS hỏi token còn active không.
3. **Client → RS resource endpoint:** RFC 6750 Bearer; RS phản hồi truy cập được phép hay bị từ chối.

| Tình huống | Kết luận | Hành vi HTTP điển hình |
| --- | --- | --- |
| Client revoke token đã thu hồi/không hợp lệ, request và caller hợp lệ | Không tiết lộ token tồn tại hay không | Revocation HTTP 200 |
| Client không được xác thực với revocation endpoint | Không có quyền revoke | Lỗi client authentication theo OAuth |
| Introspection trả HTTP 200 + `active:false` | Token inactive | RS từ chối token, thường HTTP 401 |
| Introspection trả HTTP 200 + `active:true` nhưng sai `aud` | Token không dành cho RS | RS từ chối, thường HTTP 401 |
| Token active, đúng audience nhưng thiếu required scope | Thiếu quyền endpoint | RS HTTP 403 `insufficient_scope` |
| Token active/scope đúng, không có ACL trên bản ghi | Không có quyền nghiệp vụ | RS HTTP 403 hoặc 404 theo policy |
| AS timeout/HTTP 5xx, cache RS đúng context còn TTL | Có kết quả xác minh vẫn trong giới hạn | Có thể dùng cache và kiểm tra tiếp scope/ACL |
| AS timeout/HTTP 5xx, cache trống hoặc hết TTL | Không có bằng chứng token còn active | RS fail closed, có thể HTTP 503 |
| Event broker mất kết nối, TTL cache vẫn còn giới hạn | Mất kênh push, còn fallback | Theo dõi backlog, revalidate khi TTL hết |
| AS replica không chắc dữ liệu state còn tươi | Chưa có trạng thái đáng tin | Lỗi xác minh/hạ tầng; không tự cấp quyền |

Ví dụ token đã bị revoke:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Ví dụ token hợp lệ nhưng thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
~~~

### 14.1. Không cache 5xx như `active:false`

Anti-pattern:

~~~text
try:
    return introspection(token)
catch Timeout:
    return {"active": false}   # SAI: che mất outage
~~~

Một timeout không chứng minh token đã thu hồi. Nếu biến mọi lỗi hạ tầng thành `active:false`, hệ thống có thể gây 401 hàng loạt, kích hoạt client refresh vô ích và che dấu sự cố AS. **RS vẫn phải fail closed**, nhưng **phân loại đúng** lỗi xác minh không khả dụng.

### 14.2. Không fail open khi event bus ngừng hoạt động

Nếu push invalidation không đến, **fallback TTL phải được thực thi**. Không có logic:

~~~text
if event_bus_down:
    cache_ttl = infinity      # SAI
    accept_last_active_token  # SAI
~~~

Nếu hệ thống có yêu cầu thu hồi khẩn cấp cực ngắn mà push là bắt buộc, policy có thể chuyển sang introspection đồng bộ hoặc từ chối hành động rủi ro cao cho đến khi kênh state phục hồi. Phải đo khả năng xử lý tải AS khi fallback, tránh thác lũ retry.

## 15. Spring Security: introspection, policy và cache revocation

Trong Spring Boot/Spring Security (Servlet Resource Server), ứng dụng có thể xác minh opaque Bearer access token bằng **OpaqueTokenIntrospector**. Hệ thống không cần biết cách AS lưu opaque handle; RS cần kiểm tra trạng thái/metadata từ AS tin cậy.

### 15.1. Cấu hình introspection

Ví dụ `application.yml`:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_CLIENT_SECRET}
~~~

Credential này là **danh tính RS dùng để gọi introspection**, không phải secret của browser hoặc Bearer access token. Nó phải được lấy từ secret manager/runtime configuration và **không commit vào source**. Ví dụ giả định AS hỗ trợ Basic; nếu AS yêu cầu mTLS/private-key JWT hoặc cơ chế xác thực client khác, cần cấu hình HTTP client và introspector phù hợp.

### 15.2. Cấu hình scope không thay thế revocation

Ví dụ:

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));

    return http.build();
}
~~~

Ở cấu hình thông thường, Spring Security nhận Bearer token, dùng introspector và ánh xạ scope trong response thành authorities như `SCOPE_orders.read`.

**Tuy nhiên:**

- Spring Security **không tự biết SLO revocation** và hệ thống event bus/cache của bạn.
- Chỉ kiểm tra `SCOPE_orders.read` không đủ; phải kiểm tra **issuer/audience/thời hạn/điều kiện token** theo hợp đồng.
- Một cache tự tạo bao quanh `OpaqueTokenIntrospector` có thể làm thay đổi thời gian RS nhìn thấy revoke.
- Khi thu hồi, nếu có nhiều cache layers, phải biết **lớp nào** đang giữ quyết định `active:true`.

### 15.3. Custom introspector: xác minh rồi mới cache

Pseudocode cho một lớp bên ngoài trusted introspector:

~~~text
function introspect_with_policy_and_cache(raw_token, request_context):
    key = context_bound_hmac_cache_key(
        trusted_issuer, rs_identity, expected_audience, raw_token
    )

    cached = cache.get_if_unexpired(key)
    if cached exists and cached.revocation_state_still_acceptable:
        return cached.authenticated_principal

    generation_at_start = local_revocation_generation(key)
    verified = trusted_delegate_introspector.introspect(raw_token)

    # Delegate phải từ chối active:false / response không hợp lệ.
    require verified satisfies issuer_and_audience_contract
    require verified satisfies expiry_and_sender_binding_contract
    require verified scopes are granted_scopes_from_trusted_as

    ttl = bounded_positive_ttl(verified.exp, synchronized_server_clock)

    if ttl > 0
       and local_revocation_generation(key) == generation_at_start:
        cache.put_if_generation_matches(key, verified, ttl)

    return verified
~~~

Đây là **pseudocode**, không phải Java compilable hoặc API của một cache library cụ thể. Nó mô tả các bảo đảm cần hiện thực:

1. Cache chỉ chứa **kết quả đã được xác minh và validate**.
2. Cache hit không vượt hard TTL, `exp` và bối cảnh issuer/audience/RS.
3. Event revoke có thể **vô hiệu cache và ngăn stale reinsertion**.
4. Lỗi AS phải được phân loại **verification unavailable**, không giả là token hợp lệ hoặc không hợp lệ.
5. Policy token phải được chạy **trước khi Authentication thành công**; mọi route vẫn cần ACL/tenant ở service layer.

### 15.4. Event invalidation và các entry trong RS

Pseudocode tại subscriber:

~~~text
on_authenticated_revocation_event(event):
    validate_schema_issuer_and_event_version(event)

    for each matching_local_cache_entry(event.token_id, event.grant_id):
        atomically_mark_revoked_or_increase_generation(entry)
        evict_positive_entry(entry)

    update_cache_invalidation_metrics_without_raw_token()
    acknowledge_event_after_durable_or_safe_processing()
~~~

Nếu event và cache nằm ở hai tiến trình hoặc hai data stores, thao tác “mark và evict” có thể không atomic. Cần xử lý race và idempotent replay theo **chính khả năng của công nghệ dùng thật**. Một broker có thông báo delivered không chứng minh mọi JVM/RS đã áp dụng invalidation.

### 15.5. Quyền trên dữ liệu vẫn là điều kiện riêng

~~~java
@GetMapping("/api/orders/{orderId}")
public OrderDto getOrder(
        @PathVariable String orderId,
        Authentication authentication) {
    return orderService.findVisibleOrderForVerifiedCaller(
        orderId, authentication);
}
~~~

Service phải kiểm tra tenant, chủ thể và quyền trên chính đơn hàng. Token có `orders.read` **không** tự cho phép đọc mọi đơn. Revocation propagation giải quyết **thời điểm token dừng được chấp nhận**, không thay authorization nghiệp vụ.

## 16. Quan sát hệ thống và đo hiệu lực revocation

Không nên vận hành revocation bằng cách chỉ kiểm tra log AS “revoke succeeded”. Cần quan sát **cả chuỗi**: AS state → outbox/event → AS introspection → RS cache → request acceptance.

### 16.1. Metrics cốt lõi

| Metric gợi ý | Định nghĩa | Hành động khi xấu |
| --- | --- | --- |
| `revocation_commit_latency_ms` | Thời gian AS thực hiện transaction revoke | Kiểm tra Token Store, contention, database |
| `revocation_state_visibility_lag_ms` | Từ commit đến khi introspection ở mỗi region thấy inactive | Kiểm tra replication/reader caches |
| `revocation_outbox_backlog` | Số event chưa publish thành công | Kiểm tra dispatcher/broker |
| `revocation_event_delivery_lag_ms` | Từ event commit đến subscriber nhận | Kiểm tra broker, network, consumer lag |
| `revocation_cache_invalidation_lag_ms` | Từ event đến khi cache local được evict | Kiểm tra queue nội bộ, concurrency |
| `introspection_positive_cache_age_ms` | Tuổi của quyết định cache đang được dùng | Đối chiếu hard TTL, clock và SLO |
| `introspection_active_false_rate` | Tỷ lệ token inactive trên truy vấn hợp lệ | Phát hiện revoke/expiration/attack, tránh suy luận đơn nhân |
| `revoked_token_accepted_after_commit_ms` | Độ trễ request mới cuối được chấp nhận trong canary test | Đo SLO end-to-end |
| `verification_unavailable_rate` | Tỷ lệ AS outage/timeout hoặc lỗi xác minh | Cảnh báo HA, circuit breaker |

Tên metric ở đây là **gợi ý ứng dụng**, không do RFC quy định.

### 16.2. Tránh cardinality cao và lộ credential

**Không** tạo nhãn Prometheus như `token="<raw-access-token>"` hoặc `username="<email>"`. Việc đó vừa lộ credential vừa có thể tạo số lượng time series không giới hạn.

Nên dùng:

- `issuer_id` được quản trị, `resource_server`, `region`, loại grant, mã lý do.
- Correlation ID hoặc token ID nội bộ ở logs/audit được phân quyền, không phải nhãn metrics phổ thông.
- Phân cấp quyền xem logs, retention rõ, che `Authorization`, `refresh_token` và client secrets.

### 16.3. Thời gian của event và lệch đồng hồ

Đo latency bằng cách trừ timestamps từ hai máy có thể sai nếu đồng hồ lệch. Cần:

- Đồng bộ UTC/NTP và giám sát offset AS/RS.
- Dùng **monotonic duration** trong một tiến trình khi có thể.
- Phân biệt `event_occurred_at`, `published_at`, `consumer_received_at` và `cache_invalidated_at`.
- Báo cáo phương pháp đo và độ bất định, không lấy một phép trừ timestamp thô làm bảo đảm chính xác tuyệt đối.

Một SLO đáng tin cần có **canary end-to-end**: cấp một token thử nghiệm cô lập, để RS kiểm tra, revoke, rồi thử lại trong môi trường kiểm soát và đo khi nào mọi RS liên quan đều từ chối.

## 17. Runbook khi cần thu hồi khẩn cấp token bị lộ

Khi phát hiện access token có nguy cơ bị đánh cắp, thứ tự xử lý phù hợp có thể là:

1. **Xác định phạm vi:** token nào, client/grant/tenant/audience/scope nào có thể bị ảnh hưởng? Không cần sao chép raw token vào ticket công khai.
2. **Gọi revoke theo giao thức được phép:** dùng RFC 7009 hoặc đường quản trị AS được xác thực, theo hợp đồng về token/grant/family.
3. **Xác minh AS state:** kiểm tra nguồn có thẩm quyền đã commit revoke; không suy từ UI hoặc HTTP 200 rằng mọi RS đã biết.
4. **Kích hoạt propagation:** bảo đảm event/outbox được publish, subscribers nhận, caches và gateway invalidated.
5. **Xác minh tại RS:** thử truy cập **trong môi trường kiểm soát** tới mọi audience/region có liên quan; token phải bị từ chối khi đã đến mốc SLO.
6. **Giảm cửa sổ rủi ro:** nếu sự cố nghiêm trọng và propagation bất thường, áp dụng deny state/cắt đường truy cập hoặc chuyển endpoint nhạy cảm sang xác minh mới theo runbook.
7. **Điều tra side effects:** audit request đã được chấp nhận **trước và trong cửa sổ propagation**; không coi revoke đã hoàn tác thao tác ghi.
8. **Khắc phục nguồn rò:** redaction log, sửa redirect, chặn token trong URL, rotation credential phù hợp và xem xét các session/grant liên quan.
9. **Khôi phục và hậu kiểm:** xác nhận caches/replicas không hồi sinh token, kiểm thử DR, đo SLO và cập nhật threat model.

### 17.1. Những thao tác dễ gây tác dụng phụ

**Không** in raw token trong logs để "tìm mọi nơi đã cache". Có thể cần một **fingerprint có khóa**, token ID nội bộ và audit có phân quyền.

**Không** xóa toàn bộ cache production nếu không tính đến tải introspection tăng đột biến; một cache flush hàng loạt có thể gây thác lũ tới AS và làm dịch vụ mất khả dụng. Nếu cần purge, chuẩn bị capacity, rate limit và circuit breaker trước.

**Không** tắt audience validation hoặc tăng TTL vô hạn khi broker/AS lỗi chỉ để các request tiếp tục thành công.

### 17.2. Khi phát hiện lộ refresh token

Với refresh token bị lộ, cần xác định **token family/grant** và chính sách refresh rotation/replay detection. Nếu chỉ thu hồi một access token trong khi refresh token còn dùng được, kẻ tấn công có thể xin **access token mới**.

Revocation policy phải giải quyết cả **khả năng sinh token mới** và **những access token đã phát hành**. Hai vấn đề này có thể yêu cầu các state transitions và sự kiện propagation khác nhau.

## 18. Case study: Commerce AS và ba Resource Server ở hai region

### 18.1. Bối cảnh kiến trúc

Một hệ thống thương mại có:

- **Authorization Server:** `https://auth.example.com`, cung cấp token endpoint, revocation RFC 7009 và introspection RFC 7662.
- **Token Store:** primary ở Region A, replica introspection ở Region B.
- **Orders API:** audience `https://api.example.com/orders`, scope `orders.read` và `orders.write`; chạy nhiều RS instances ở hai region.
- **Payments API:** audience `https://api.example.com/payments`, scope `payments.charge`, yêu cầu kiểm soát revocation nghiêm ngặt hơn.
- **Reports API:** audience `https://api.example.com/reports`, scope `reports.read`.
- **shop-web:** OAuth client dùng Authorization Code + PKCE cho người dùng `user-42`.
- **Cache:** Orders có positive TTL tối đa 15 giây, Payments thường introspect mới cho hành động thanh toán rủi ro cao, Reports có TTL ngắn theo rủi ro dữ liệu.
- **Event:** AS dùng transactional outbox để phát `TOKEN_REVOKED` đến các instance/cache.

Những TTL và chính sách trên **là giả định của case study**, không phải yêu cầu cố định của OAuth.

### 18.2. Tình huống A — Thu hồi bình thường và event đến đúng thứ tự

~~~text
10:00:00.000  AS cấp opaque token T1 cho Orders.
               exp=10:15:00; scope=orders.read; aud=Orders.

10:04:00.000  RS-A introspect T1 -> active=true.
               RS-A cache đến 10:04:15.

10:04:03.000  Client yêu cầu revoke T1 qua RFC 7009.
10:04:03.050  AS commit state revoked, ghi outbox event.
10:04:03.060  AS trả HTTP 200.
10:04:03.130  Event tới RS-A và RS-B.
10:04:03.140  Cả hai xóa/đánh dấu invalid cache T1.

10:04:03.200  Request mới dùng T1 đến RS-A.
               RS-A không còn cache positive; introspect.
               AS trả active=false -> RS trả 401.
~~~

Trong tình huống này, việc push invalidation giúp ngừng chấp nhận request mới nhanh hơn TTL tối đa 15 giây. Tuy nhiên, **không được suy một lần chạy tốt thành bảo đảm mọi lần đều tốt**; còn phải kiểm thử event trễ/mất, subscriber crash và replica lag.

### 18.3. Tình huống B — Event bị trì hoãn

~~~text
10:04:03.050  AS commit revoke.
10:04:03.100  Broker chậm, RS-A chưa nhận event.
10:04:15.000  Positive cache RS-A hết hard TTL.
10:04:15.050  RS-A introspect lại, AS trả active=false.
10:04:15.100  RS-A từ chối token.
10:04:20.000  Event cuối cùng đến RS-A; xử lý idempotent.
~~~

Ở đây **hard TTL** là fallback. Subscriber nhận event muộn không được làm token sống lại hoặc ghi version cũ đè version mới.

### 18.4. Tình huống C — Replica Region B chưa thấy revoke

~~~text
10:04:03.050  Region A commit revoke.
10:04:03.100  RS-B cache miss, introspect qua AS-B.
10:04:03.120  AS-B replica vẫn đọc active=true.
10:04:03.180  RS-B nhận response stale active=true.
10:04:04.000  Region B nhận state revoked.
~~~

Nếu RS-B cache response cũ 15 giây, token có thể được chấp nhận thêm trong cửa sổ propagation. Các lựa chọn kiểm soát:

- Đọc revocation state từ nguồn có consistency mạnh hơn.
- Dùng revocation event/tombstone chặn positive result cũ.
- Giảm TTL và giám sát visibility lag.
- Với Payments API, cân nhắc yêu cầu một quyết định xác minh mới từ nguồn đủ nhất quán trước side effect nhạy cảm.

**Chỉ cấu hình cache TTL ngắn là chưa đủ** nếu AS trả stale `active:true` liên tục vì hỏng replication hoặc xử lý failover sai.

### 18.5. Tình huống D — Token được phép tại Orders nhưng bị trình ở Payments

Token `T1` có audience Orders. Dù chưa revoke, Payments API **phải từ chối** vì token không dành cho mình. Sau revoke, việc `active:false` càng củng cố từ chối, nhưng **revocation không thay thế audience validation**.

Nếu gateway cache xác minh của Orders rồi forward token tới Payments, Payments không được dùng kết quả đó để cấp quyền. Cache key và trust policy phải phân biệt issuer, resource audience, caller và grant.

### 18.6. Tình huống E — User đăng xuất nhưng refresh token còn hiệu lực

Người dùng ấn “Đăng xuất” trên shop-web. BFF xóa session local, nhưng refresh token ở AS chưa được thu hồi theo policy.

Khi đó có thể vẫn còn grant/refresh token mà ứng dụng hoặc kẻ đã lấy được credential tiếp tục sử dụng. Cần phân biệt **logout session**, **revoke access token**, **revoke refresh token** và **revoke toàn bộ grant**.

UI không nên hứa “mọi phiên đã bị vô hiệu” nếu backend mới chỉ xóa cookie browser. Để đáp ứng yêu cầu bảo mật, phải thu hồi đúng phạm vi token/grant và đo propagation tại các RS.

### 18.7. Tình huống F — AS outage trong lúc cần xác minh token mới

Orders RS-C nhận Bearer token `T2` chưa từng introspect. AS timeout và RS-C không có cache hợp lệ.

RS-C **không được** cấp quyền chỉ vì token có dạng `ot_...` hoặc thuộc client từng đăng nhập. RS fail closed và có thể trả lỗi 503 cho sự cố xác minh. Trong khi đó, request chứa token `T1` đã bị thu hồi nhưng cache chưa xóa cũng phải tuân hard TTL, không được gia hạn “đến khi AS phục hồi”.

## 19. Ma trận kiểm thử propagation revocation

| Kiểm thử | Dữ liệu / sự kiện | Kết quả mong đợi |
| --- | --- | --- |
| Revoke token đang active | RFC 7009 POST hợp lệ | AS chuyển state inactive, phản hồi theo chuẩn |
| Revoke token đã revoked | Gửi cùng token lần hai | Không làm token active trở lại; không tiết lộ tồn tại |
| Revoke token không tồn tại | Request/caller hợp lệ | HTTP 200 theo RFC 7009, không token enumeration |
| Client khác cố revoke token | Caller không có quyền | AS bảo vệ client binding, không thu hồi trái phép |
| Introspection trước revoke | Token hợp lệ, đúng audience | Có thể trả `active:true` |
| Introspection sau state commit | Nguồn state authoritative | Trả `active:false` |
| Introspection HTTP 200 inactive | `{"active":false}` | RS từ chối Bearer token |
| Introspection `active` sai kiểu | `{"active":"false"}` | RS không ép kiểu thành kết quả hợp lệ |
| Token hết hạn trước revoke | `now >= exp` | Token vẫn không hoạt động, không được gia hạn |
| Cache positive còn TTL | Vừa revoke tại AS | Có thể stale theo policy, phải nằm trong ngân sách SLO |
| Cache positive hết TTL | Event chưa đến nhưng AS đã cập nhật | RS introspect lại, không kéo dài cache |
| Cache không có `exp` | Contract cho phép/vắng `exp` | TTL theo hợp đồng rõ hoặc không cache |
| Cache TTL vượt `exp` | Token gần hết hạn | TTL bị cắt theo `exp` và margin |
| Cache key sai issuer | Cùng token text, issuer khác | Không chia sẻ cache quyết định |
| Cache key sai audience | Token Orders tại Payments | Không tái dùng cache Orders |
| Cache của RS caller khác | AS lọc response theo caller | Không reuse ngoài đúng context |
| Event revoke đến đúng | Subscriber nhận `TOKEN_REVOKED` | Xóa/đánh dấu invalidate đúng entry |
| Event revoke bị lặp | Event ID/version trùng | Idempotent, không gây rollback state |
| Event sai thứ tự | Version 10 đến trước version 9 | Giữ trạng thái mới nhất, không hồi sinh |
| Event giả mạo | Publisher không được phép | Bị từ chối trước cache mutation |
| Event thiếu tenant/issuer hợp lệ | Metadata sai contract | Không áp event chéo tenant |
| Event bus outage | Push không hoạt động | Hard TTL/revalidation vẫn đảm bảo fail closed |
| Outbox dispatcher crash | Revoke đã commit, event chưa publish | Event có thể retry sau restart |
| Subscriber restart | Local state/cache tái tạo | Không hồi sinh token từ snapshot cũ |
| Local cache và Redis cùng tồn tại | Invalidate Redis thôi | Test phát hiện JVM vẫn cache stale; phải xử lý cả hai |
| Introspection response cũ đến sau revoke event | Race stale reinsert | Generation/version fence ngăn cache lại active cũ |
| AS replica lag | Region B trả active cũ tạm thời | Có giới hạn visibility; monitor/revalidate theo policy |
| AS replica stale vô hạn | Region không nhận state revoke | Không khẳng định SLO; áp fail-closed/route state đáng tin |
| Network partition | Region mất nguồn state mới | Không fail open, không gia hạn stale cache |
| AS crash sau DB commit | Outbox event bền vững | Event có thể được xuất bản lại |
| Token Store restore snapshot cũ | T1 đã revoke trước snapshot | Tombstone/log ngăn hồi sinh |
| Revoke access token A1 | Grant có A1/A2/R1 | Chỉ các token thuộc scope policy bị ảnh hưởng |
| Revoke refresh token R1 | Access tokens đã phát hành | Cascade đúng hợp đồng, không giả định mặc định |
| Refresh reuse detected | Token family nghi compromise | Thu hồi family/grant theo policy và fan-out đúng |
| Logout BFF session | Xóa session nhưng token AS còn | Hệ thống không hứa revoke toàn grant nếu chưa làm |
| JWT offline bị revoke tại AS | JWT chưa `exp` | Offline RS không biết nếu thiếu state/denylist mechanism |
| DPoP/mTLS-bound token mất token text | Kẻ không có proof | Sender constraint được xác minh, vẫn áp revoke |
| AS introspection timeout | Không có cache hợp lệ | Fail closed, có thể HTTP 503 |
| AS lỗi nhưng RS có cache còn hạn | Đúng issuer/audience/policy | Có thể dùng trong hard TTL, vẫn ACL |
| Lỗi credential introspection của RS | AS HTTP 401 tới RS | Cảnh báo hệ thống, không coi token client active |
| Token bị revoked nhưng scope còn lưu | `active:false` + metadata cũ | Scope không vượt qua trạng thái revoked |
| Token revoked nhưng request đã chạy | Auth trước revoke, commit sau | Hành vi theo chính sách in-flight/revalidation |
| Invalidation hàng loạt | Thu hồi toàn grant/client | Không gây thác lũ AS ngoài capacity đã kiểm tra |
| Canary end-to-end | Revoke rồi thử lại mọi RS/region | Đo độ trễ chấp nhận request mới, kiểm chứng SLO |
| Clock skew AS–RS | Clock nhanh/chậm | Không dùng timestamps lệch để suy trạng thái revoke chính xác |
| Log credential | Revocation/introspection logs | Không xuất raw access/refresh token hay client secret |

**Ưu tiên kiểm thử:** *stale positive response được cache lại sau event*, AS replica chậm, cache hai tầng, event mất/lặp/sai thứ tự, revoke refresh token có cascade, mất kết nối AS và backup restore. Đây là những lỗi khó thấy trong unit test “gọi revoke rồi introspect ngay trên một node”.

## 20. Checklist thiết kế production

1. **Phạm vi revoke:** Có phân biệt access token, refresh token, grant, client, user session và token family không?
2. **RFC 7009:** Endpoint có xác thực/ủy quyền caller, hỗ trợ `token_type_hint` đúng vai trò và không cho token enumeration?
3. **Durable state:** AS có commit revoke vào nguồn có thẩm quyền trước khi xác nhận hiệu lực theo hợp đồng?
4. **Monotonic state:** Token revoked không bị hồi sinh do retry, replication hoặc restore snapshot?
5. **RFC 7662:** Introspection mới có trả `active:false` sau khi revoke đã hiển thị, và RS đọc `active` đúng Boolean?
6. **Audience/scope:** RS vẫn kiểm tra issuer, audience, scope và quyền trên dữ liệu; revoke không thay các lớp đó?
7. **RS cache:** Cache có hard TTL, không sliding TTL vô hạn, không vượt `exp` và không mở rộng khi AS lỗi?
8. **Context separation:** Cache key tách issuer, tenant/RS caller, audience và token fingerprint an toàn?
9. **Negative cache:** Lỗi AS/timeout có được phân biệt với `active:false` và không bị cache nhầm?
10. **Propagation strategy:** Có lý do lựa chọn introspection mỗi request, TTL, push event hoặc kết hợp?
11. **Outbox/event reliability:** Nếu dùng push, event có khả năng retry, dedup, ordering và chống mất khi process crash?
12. **Event authentication:** Broker/topic có xác thực/ACL và chống forged revocation events?
13. **Không lộ credential:** Event payload không chứa raw Bearer token; token ID mapping và log được bảo vệ?
14. **Race handling:** Có chống response introspection cũ đến sau event rồi ghi active lại vào cache?
15. **Tất cả cache layers:** Gateway, Redis, local JVM, sidecar đều nằm trong sơ đồ propagation và test?
16. **Multi-region:** Có đo replication lag và bảo đảm reader không trả stale vô hạn?
17. **Network partition:** Khi không bảo đảm state tươi, RS/AS có chính sách fail closed phù hợp?
18. **DR/restore:** Có tombstone/revocation journal và test không hồi sinh token sau restore?
19. **Refresh token:** Cascade, rotation/reuse detection và token family có propagation riêng được định nghĩa?
20. **SLO:** Có đo thời gian từ revoke commit đến request mới cuối cùng được chấp nhận tại các RS liên quan?
21. **In-flight:** Có chính sách với request đã được xác thực trước revoke, nhất là giao dịch nhạy cảm?
22. **Khả dụng:** Timeout/retry/circuit breaker không tự biến thành authentication bypass; capacity AS đủ khi cache purge?
23. **Clock:** Đồng hồ UTC/monotonic đo TTL/latency được đồng bộ và giám sát offset?
24. **Observability:** Có metric backlog/lag/cache age, canary và cảnh báo nhưng không chứa token thô trong labels?
25. **Incident response:** Có runbook khi token bị lộ, làm rõ token nào cần revoke, cách kiểm tra RS và cách điều tra side effects?
26. **Kiểm thử:** Có integration/chaos tests event trễ/mất, AS failover, cache stale, DR và multi-tenant?

**Kết luận:** **Propagation revocation** không kết thúc ở thao tác đánh dấu token `revoked` tại Authorization Server. Nó chỉ đạt mục tiêu khi **mọi Resource Server thuộc phạm vi bảo vệ ngừng chấp nhận token theo thời gian cam kết**, kể cả trong tình huống có cache, replica lag, event trễ và lỗi hạ tầng. Với opaque access token, RFC 7009 cung cấp cơ chế yêu cầu thu hồi, RFC 7662 giúp RS xác minh trạng thái; còn **độ trễ thu hồi thực tế** phụ thuộc thiết kế consistency, cache TTL, invalidation, fail closed và SLO được đo end-to-end. Một hệ thống an toàn phải đồng thời **không hồi sinh token đã thu hồi, không cấp quyền khi không thể xác minh, không lộ token qua log/event**, và vẫn kiểm tra audience, scope cùng quyền nghiệp vụ tại mỗi API.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint, token_type_hint, xử lý phản hồi và các token liên quan.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, bảo vệ introspection endpoint, metadata và caching.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): grant, access token, refresh token, client authentication và scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): trình Bearer token, HTTP 401/403 và `invalid_token`/`insufficient_scope`.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): các claim thời gian để so sánh với JWT offline.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): bảo vệ Authorization Code khi client có người dùng.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): ràng buộc token theo Resource Server đích.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constraining bằng mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449): sender-constraining bằng DPoP.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo mật OAuth và refresh-token protection.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): tích hợp introspection và principal/authorities tại Resource Server.
