# TTL bản ghi trong kho lưu trữ opaque access token

> **Chương:** Token storage  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Hiểu cách thiết kế và vận hành **Time To Live (TTL) của bản ghi token** trong hệ thống OAuth 2.0 sử dụng **opaque access token**. Phân biệt **thời điểm token hết hiệu lực** với **thời điểm kho dữ liệu xóa bản ghi**, cấu hình TTL trên Redis/SQL/NoSQL, xử lý thu hồi sớm, introspection, caching, multi-node và sự cố theo nguyên tắc an toàn.

## 1. TTL bản ghi là gì, và vì sao không thể chỉ dựa vào nó?

Trong hệ thống dùng **opaque access token**, Authorization Server (AS) thường sinh một chuỗi khó đoán, sau đó lưu **bản ghi trạng thái token** vào một kho dữ liệu để tra cứu khi Resource Server (RS) thực hiện introspection.

Một bản ghi có thể lưu:

~~~yaml
token_record:
  token_lookup_key: "<protected-lookup-digest>"
  token_class: "access_token"
  issuer: "https://auth.example.vn"
  client_id: "order-web"
  subject: "user-42"
  audiences: ["orders-api"]
  scopes: ["orders:read"]
  issued_at: "2030-01-01T09:00:00Z"
  expires_at: "2030-01-01T09:15:00Z"
  status: "active"
  revoked_at: null
  purge_after: "2030-01-01T09:20:00Z"
~~~

Đây là **schema minh họa**, không phải cấu trúc chuẩn bắt buộc của OAuth.

**TTL (Time To Live) của bản ghi** nói về việc **bản ghi được lưu giữ bao lâu trong kho** trước khi bị coi là hết hạn lưu trữ hoặc đủ điều kiện bị xóa. Các database có thể thực thi TTL bằng cơ chế khác nhau: tự hết hạn key, TTL index, tác vụ cleanup, phân vùng dữ liệu hoặc chính sách retention.

Cần phân biệt:

- **Token validity / token expiration:** token có còn **được phép sử dụng** không? AS kiểm tra các điều kiện như **now < expires_at**, trạng thái chưa bị thu hồi, grant/policy còn hiệu lực.
- **Record TTL / physical retention:** bản ghi token có còn được **lưu để tra cứu** không, và khi nào hệ thống chủ động dọn dẹp?
- **Introspection cache TTL:** RS có thể dùng lại **kết quả introspection đã xác minh** bao lâu trước khi hỏi AS lần nữa?

**Kết luận quan trọng nhất:** *Một bản ghi chưa bị xóa không chứng minh token còn hợp lệ; một bản ghi đã bị xóa cũng không tự chứng minh hệ thống đã xử lý mọi yêu cầu thu hồi, audit hoặc phát hiện replay.*

### 1.1. Tình huống điển hình

AS phát hành token lúc **09:00**, có thời hạn 15 phút:

~~~text
09:00:00  AS phát hành token, expires_at=09:15:00
09:00:00  Token record được lưu vào database
09:15:00  Token hết hạn theo metadata
09:15:30  Database vẫn còn record vì job xóa chưa chạy
09:15:30  RS gửi introspection
09:15:30  AS PHẢI trả active=false
09:20:00  Job cleanup xóa record theo retention policy
~~~

**Sai:** Cho phép token ở 09:15:30 vì bản ghi còn tồn tại.

**Đúng:** AS kiểm tra **logical expiration** và trả **active=false** từ 09:15:00, bất kể cleanup chạy ở thời điểm nào.

### 1.2. Tại sao cần TTL bản ghi?

Một AS cấp hàng triệu token có thể tạo lượng bản ghi tăng liên tục. Nếu không có chính sách retention:

- Kho lưu token tăng không giới hạn, ảnh hưởng chi phí, bộ nhớ, index và backup.
- Tra cứu introspection chậm dần nếu index hoặc cấu trúc dữ liệu không được quản lý.
- Bản ghi hết hạn vẫn chứa metadata về Client, subject, scope, audience.
- Chính sách lưu dữ liệu tối thiểu và xóa dữ liệu có thể không được đáp ứng.
- Quá trình khôi phục, đồng bộ hoặc migration trở nên nặng.

TTL giúp **giải phóng tài nguyên và giảm thời gian lưu metadata không cần thiết**. Nhưng TTL phải phục vụ kiến trúc xác thực, **không được trở thành quy tắc duy nhất quyết định quyền truy cập**.

## 2. Ba đồng hồ thời gian: token, record và cache

| Khái niệm | Nơi áp dụng | Ý nghĩa | Có quyết định token active không? |
|---|---|---|---|
| **issued_at** | AS / token record | Thời điểm phát hành | Không, chỉ là ngữ cảnh |
| **expires_at** | AS / token record | Mốc token hết hiệu lực | **Có**, là điều kiện thời gian |
| **exp** | Introspection response | Mốc hết hạn được AS công bố | RS dùng để giới hạn chấp nhận |
| **expires_in** | Token endpoint response | Khoảng thời gian sống thông báo cho Client | Client dùng để lên lịch xin token mới |
| **record TTL** | Redis/SQL/NoSQL | Bản ghi tồn tại/đủ điều kiện bị xóa bao lâu | **Không trực tiếp** |
| **purge_after** | Kho token/audit policy | Mốc có thể dọn dữ liệu vật lý | Không, là retention |
| **positive cache TTL** | RS | Lưu active=true được bao lâu | Ảnh hưởng độ tươi của quyết định |
| **negative cache TTL** | RS | Lưu active=false được bao lâu | Ảnh hưởng cách RS phát hiện thay đổi |
| **grant/session expiration** | AS | Giới hạn của grant hoặc phiên | Có thể là điều kiện bổ sung theo policy |
| **revocation timestamp** | AS | Token bị vô hiệu hóa lúc nào | **Có**, nếu trạng thái đã được áp |

### 2.1. Mốc tuyệt đối và khoảng thời gian

Ví dụ:

~~~text
issued_at       = 2030-01-01T09:00:00Z
token_lifetime  = 900 seconds
expires_at      = 2030-01-01T09:15:00Z

retention_grace = 300 seconds
purge_after     = 2030-01-01T09:20:00Z

RS positive cache policy = max 20 seconds
~~~

**expires_at** và **purge_after** là mốc thời gian tuyệt đối; **token_lifetime**, **retention_grace** và **cache TTL** là các khoảng thời gian.

Không nhầm **900 giây** với Unix timestamp exp, hoặc Unix timestamp **1893489300** với TTL 1.893.489.300 giây.

### 2.2. Tại đúng mốc expiration

Theo ý nghĩa exp mà introspection tham chiếu đến [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4):

~~~text
token chưa hết hạn: now_epoch_seconds < exp_epoch_seconds
token đã hết hạn:   now_epoch_seconds >= exp_epoch_seconds
~~~

Vì vậy tại **09:15:00** token trong ví dụ đã hết hạn, không phụ thuộc bản ghi được xóa lúc 09:15, 09:20 hay muộn hơn.

### 2.3. TTL bản ghi không phải Session TTL

Người dùng đăng xuất khỏi giao diện ở 09:03 không tự chứng minh AS đã thu hồi access token của họ. Ngược lại, session người dùng có thể vẫn tồn tại sau khi một access token cụ thể đã hết hạn.

Khi có yêu cầu xóa theo chính sách phiên hoặc grant, AS phải quy định rõ token/grant nào bị invalidated, và retention của bản ghi nào còn cần giữ để audit hoặc ngăn sử dụng lại. Đừng dùng TTL của **user session** thay trực tiếp cho TTL của **opaque access token**.

## 3. Kiến trúc kho trạng thái của opaque token

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"Xin token qua HTTPS"| A["Authorization Server"]
    A -->|"CSPRNG"| T["Opaque token"]
    T -->|"Lưu digest / metadata + expires_at"| S[("Token state store")]
    A -->|"access_token, expires_in"| C
    C -->|"Bearer access token"| R["Resource Server"]
    R -->|"HTTPS introspection"| A
    A -->|"Tra cứu digest"| S
    S -->|"status, expires_at, aud, scope..."| A
    A -->|"active, exp, scope, aud"| R
    S -.->|"Cleanup theo purge_after"| P["Retention / TTL worker"]
~~~

Bên AS có thể có các thành phần:

1. **Token issuer:** xác minh Client/grant, chọn scope, audience và TTL.
2. **Token state store:** lưu bản ghi hoặc tham chiếu token, trạng thái và hạn sử dụng.
3. **Introspection endpoint:** xác minh caller rồi kiểm tra token và metadata để trả active/claims được phép.
4. **Revocation endpoint:** cập nhật trạng thái khi có yêu cầu thu hồi hợp lệ.
5. **TTL/cleanup controller:** dọn record đủ điều kiện theo retention policy.
6. **Audit/observability:** ghi sự kiện phù hợp mà không lộ raw bearer token.

Chúng có thể nằm trong cùng một service hoặc tách thành nhiều thành phần. **Cleanup không được là thành phần duy nhất biết token đã hết hạn**.

### 3.1. Khóa tra cứu phải an toàn

Token opaque thường là giá trị entropy cao được tạo bằng CSPRNG. AS có thể dùng:

~~~text
raw_token
    │
    ▼
HMAC(server_lookup_key, raw_token)
    │
    ▼
token_lookup_key ──> token_record
~~~

Lưu **HMAC digest** giúp giảm nguy cơ lộ raw token khi database dump hoặc log bị truy cập. Cách xử lý thực tế cần bảo vệ khóa HMAC, có cơ chế rotation/migration và giới hạn quyền đọc dữ liệu.

Không dùng vài ký tự đầu token làm khóa tra cứu duy nhất; không biến **token_lookup_key** thành bearer credential khác được hệ thống tự chấp nhận.

### 3.2. Metadata cần được lưu thống nhất

Một bản ghi lưu trữ phù hợp thường gồm:

| Nhóm metadata | Ví dụ | Mục đích |
|---|---|---|
| Định danh token | token_lookup_key, token class | Tra cứu đúng và chống token confusion |
| Chủ thể/Client | client_id, subject (nếu có) | Ngữ cảnh quyền |
| Issuer | issuer ID | Không lẫn các AS |
| Audience | orders-api | Giới hạn Resource Server |
| Scope | orders:read | Giới hạn hành động |
| Thời gian | issued_at, expires_at | Hiệu lực token |
| Trạng thái | active, revoked, invalidated | Thu hồi trước hạn |
| Grant/family | grant ID, refresh family | Ràng buộc vòng đời |
| Retention | purge_after | Dọn dẹp có kiểm soát |
| Version/policy | record version, policy version | Đồng bộ, migration, cache invalidation |

**AS phải lưu đủ metadata để trả introspection đúng chính sách**; không bắt buộc mọi trường đều được tiết lộ cho RS trong response.

## 4. Logical expiration khác physical deletion

Đây là ranh giới quan trọng nhất khi thiết kế TTL bản ghi.

### 4.1. Logical expiration: quyết định bảo mật

AS đánh giá:

~~~text
logical_active =
    token_record_exists
    AND token_record.status == "active"
    AND now < token_record.expires_at
    AND grant_and_client_policy_allows_use
    AND token_context_is_valid_for_caller
~~~

Công thức chỉ mang tính minh họa; AS có thể có thêm ràng buộc khác.

Một token đã đến hạn phải **inactive** ngay cả khi database chưa xóa bản ghi.

### 4.2. Physical deletion: dọn dẹp tài nguyên

Job cleanup hoặc TTL engine có thể:

- Xóa các bản ghi quá **purge_after**.
- Dọn chỉ mục, partition, key-value entry.
- Điều chỉnh dữ liệu retention/audit theo chính sách.
- Giải phóng bộ nhớ và chi phí lưu trữ.

Các tác vụ xóa **có thể chạy bất đồng bộ**, chịu tải hoặc bị tạm dừng. Vì vậy, thời điểm xóa vật lý không được sử dụng như một **đồng hồ bảo mật duy nhất**.

### 4.3. Bốn trạng thái cần phân biệt

| Token state | Bản ghi hiện diện? | now < expires_at? | Quyết định introspection |
|---|---|---|---|
| Active, chưa hết hạn | Có | Có | Có thể active=true nếu mọi điều kiện khác đạt |
| Active nhưng quá hạn | Có | **Không** | **active=false** |
| Revoked trước hạn | Có | Có | **active=false** |
| Bản ghi không tồn tại | Không | Không biết | **active=false** đối với truy vấn token |

Đối với trạng thái cuối, không tự coi record miss là “token active nhưng đã được cleanup”; nếu token không tìm thấy trong kho có thẩm quyền, AS không có bằng chứng để xác nhận token tồn tại. Cần phân biệt **miss thực** với **lỗi kết nối hoặc dữ liệu chưa đồng bộ**.

### 4.4. Một lỗi bảo mật điển hình

~~~python
# SAI: Bản ghi tồn tại không có nghĩa token còn hợp lệ.
record = token_store.find_by_digest(lookup_key)
if record is not None:
    return {"active": True}
~~~

Ngay cả khi token store có TTL tự xóa, một bản ghi có thể tồn tại sau thời điểm token hết hạn; hơn nữa record có thể bị revoked trước expiration.

~~~python
# ĐÚNG VỀ NGUYÊN TẮC: trạng thái và thời hạn được xét độc lập.
record = token_store.find_by_digest(lookup_key)
if record is None:
    return {"active": False}
if record.status != "active" or now >= record.expires_at:
    return {"active": False}
# Còn cần kiểm tra grant, caller policy, audience và các điều kiện khác.
~~~

## 5. Ba chính sách retention phổ biến

### 5.1. Xóa gần như ngay khi token hết hạn

~~~text
expires_at = 09:15:00
purge_after ≈ 09:15:00
~~~

Phù hợp khi bản ghi access token chỉ cần phục vụ xác minh trạng thái, và các dữ liệu audit/thu hồi được quản lý riêng.

**Đánh đổi:**

- Tiết kiệm tài nguyên.
- Giảm khả năng tra cứu lịch sử token tại kho nóng.
- Nếu cleanup chạy sớm do lỗi clock/TTL, có thể gây từ chối token còn hạn.
- Khi cần phân tích sự cố, phải dựa trên audit hoặc kho dữ liệu khác.

### 5.2. Giữ thêm một khoảng sau expiration

~~~text
expires_at       = 09:15:00
retention_grace  = 05:00
purge_after      = 09:20:00
~~~

Khoảng grace **không gia hạn token**. Nó có thể phục vụ:

- Theo dõi/audit sự kiện sau expiration.
- Chẩn đoán token request/response hoặc introspection consistency.
- Đảm bảo dữ liệu trạng thái còn đủ trong một cửa sổ migration/replication.
- Kiểm soát replay theo một policy riêng, khi thật sự cần.

Nếu cần retention lâu hơn cho mục đích điều tra hoặc tuân thủ, nên tách **metadata audit tối thiểu** khỏi **token record có thể được dùng để xác minh quyền**, với quyền truy cập và thời hạn lưu riêng.

### 5.3. Tách hot token state và audit/tombstone

Một thiết kế thường dùng:

~~~text
Hot token store:
  token digest + active metadata
  TTL gần expiration/purge_after

Revocation/replay state:
  revoked identifiers, family status, tombstones
  TTL theo thời hạn còn rủi ro replay

Audit store:
  request ID, event type, timestamps, safe identifiers
  retention theo quy định, không chứa raw token
~~~

Không được sao chép dữ liệu nhạy cảm sang audit chỉ để “giữ lại mọi thứ”. Phải xác định loại dữ liệu nào thật sự cần, thời hạn lưu, quyền truy cập, mã hóa và quy trình xóa.

### 5.4. Chọn retention theo mục đích, không theo thói quen

| Chính sách | Ưu điểm | Rủi ro phải xử lý |
|---|---|---|
| Xóa tại expiration | Tiết kiệm kho trạng thái | Không còn record để điều tra; cleanup sớm |
| Xóa sau expiration + grace | Dễ theo dõi và đồng bộ | Lưu metadata lâu hơn; phải kiểm tra logical expiry |
| Tách token và tombstone | Dễ giữ replay/deny state riêng | Phức tạp hơn, cần thiết kế TTL từng loại |
| Audit lâu hơn hot state | Phù hợp điều tra/retention riêng | Quyền dữ liệu, tuân thủ và redaction |

**Không có một TTL cho mọi loại bản ghi OAuth.** Access token record, refresh token family, authorization code, grant, replay state và audit log có mục đích khác nhau.

## 6. Redis: dùng TTL key an toàn

Redis là lựa chọn phổ biến cho kho opaque token hoặc cache trạng thái vì truy cập nhanh và hỗ trợ key expiration. Tuy nhiên, phải hiểu chính xác **TTL của key** và **expiration của access token**.

### 6.1. Gắn TTL khi lưu token

Giả sử token được phát hành với:

~~~text
issued_at  = 1893488400  (2030-01-01T09:00:00Z)
expires_at = 1893489300  (2030-01-01T09:15:00Z)
~~~

Có thể dùng các lệnh Redis theo hợp đồng triển khai:

~~~text
SET token:<digest> <serialized-record> EX 900 NX
~~~

**EX 900** đặt TTL tương đối 900 giây tính từ khi lệnh ghi được Redis xử lý, không phải nhất thiết từ đúng mốc AS quyết định issued_at.

Nếu ứng dụng mất thời gian từ issued_at tới lúc ghi Redis, **EX 900 có thể khiến key còn tồn tại sau expires_at**. Điều này có thể chấp nhận nếu introspection **luôn kiểm tra expires_at**, nhưng không được lấy sự tồn tại của key để kết luận token active.

### 6.2. Expiration tuyệt đối bằng EXAT

Redis có thể hỗ trợ expiration theo mốc Unix seconds:

~~~text
SET token:<digest> <serialized-record> EXAT 1893489300 NX
~~~

Ở đây, Redis được yêu cầu hết hạn key theo **mốc tuyệt đối**. Trên các phiên bản hỗ trợ, đây là cách làm cho storage TTL bám sát expiration token hơn so với việc đo lại 900 giây ở lúc ghi.

**Lưu ý:**

- Cú pháp và khả năng hỗ trợ phụ thuộc **phiên bản Redis**; kiểm tra với bản triển khai thực.
- Token store có thể cố ý giữ record sau expiration để audit/grace; khi đó **EXAT phải tương ứng purge_after**, không phải expires_at.
- Key expiration của Redis **không thay thế** phép kiểm tra thời hạn logic tại AS.
- Việc xóa vật lý khỏi bộ nhớ có thể chịu tác động của cơ chế expiration nội bộ.

### 6.3. Đọc TTL không đồng nghĩa kiểm tra token

Redis cung cấp các thao tác như **TTL** hoặc **PTTL** để xem thời gian key còn sống.

~~~text
TTL token:<digest>
PTTL token:<digest>
~~~

Nhưng những lệnh ấy **không xác minh scope, audience, status, grant hoặc token class**. Việc TTL trả số dương chỉ nói key còn hạn lưu trữ ở thời điểm truy vấn; token vẫn có thể revoked.

Đồng thời, một key có thể **không có expiration** do lỗi cấu hình; sự tồn tại của nó không được khiến AS bỏ qua trường expires_at.

### 6.4. Redis expiration khác eviction

**Expiration** là key hết hạn theo TTL; **eviction** là Redis loại key theo chính sách bộ nhớ khi đạt giới hạn và có memory pressure. Hai việc khác nhau.

| Hiện tượng | Nguyên nhân | Tác động lên opaque token store |
|---|---|---|
| Key expired | TTL/hạn lưu của key | Lookup miss sau khi key bị coi đã hết hạn |
| Key evicted | Memory policy loại key | Token record có thể mất **trước expires_at** |
| Key deleted | Ứng dụng/admin xóa chủ động | Có thể là revocation hoặc cleanup, cần hiểu đúng |
| Redis unavailable | Lỗi mạng/server/failover | **Không có kết luận** token hợp lệ hay không |
| Key exists but record expired | TTL và token expiration không trùng | AS vẫn phải trả inactive |

Nếu Redis là **kho trạng thái có thẩm quyền**, eviction sớm có thể làm token hợp lệ bị từ chối vì lookup miss. Đây thường là lỗi availability, không phải lý do để RS **fail open**.

**Không chọn chính sách eviction có thể làm mất token state mà không chấp nhận rõ hậu quả**. Một hệ thống có thể chọn noeviction và giám sát memory, hoặc dùng backend bền vững hơn tùy yêu cầu.

### 6.5. Lệnh ghi đè có thể làm mất TTL

Một số thao tác cập nhật giá trị key có thể thay đổi hoặc bỏ expiration tùy lệnh và tùy cách sử dụng. Vì vậy, khi cập nhật trạng thái token, cần kiểm thử rằng **thời hạn lưu trữ không bị xóa hoặc tự gia hạn ngoài ý muốn**.

Ví dụ một thiết kế sai:

~~~text
Token đã cấp với exp=09:15.
09:05: SET key <record-updated>   (không bảo toàn expiration theo cách dùng)
09:15: Key vẫn còn vô thời hạn.
~~~

Dù **logical check vẫn ngăn sử dụng token quá hạn**, lỗi này có thể tạo rò rỉ dữ liệu retention và làm kho tăng vô hạn.

**Giải pháp:** dùng lệnh/upsert có chính sách TTL rõ, kiểm tra atomic update, hoặc đặt lại expiration tuyệt đối theo **purge_after** sau khi cập nhật. Tránh dùng GET → SET rời rạc khi có concurrent writers.

### 6.6. Redis keyspace notifications không phải nguồn thu hồi bảo đảm

Redis có thể phát thông báo về key expiration, nhưng không nên coi các notification đó là **event log bền vững duy nhất** cho token revocation hoặc audit. Trong các tình huống mất kết nối, restart hoặc thay đổi hạ tầng, cơ chế notification không thay thế một quy trình thông báo trạng thái có khả năng phục hồi.

**Trạng thái token phải được kiểm chứng từ kho authoritative** hoặc một cơ chế phân phối trạng thái có bảo đảm được thiết kế riêng.

## 7. SQL: quản lý expires_at và cleanup job

Với relational database, phổ biến là lưu **expires_at** trong một cột timestamp rồi dọn dữ liệu theo lịch, thay vì dựa vào native key TTL.

Một bảng khái niệm:

~~~sql
CREATE TABLE oauth_access_token_record (
    token_digest     BYTEA PRIMARY KEY,
    issuer_id        TEXT NOT NULL,
    client_id        TEXT NOT NULL,
    subject_id       TEXT,
    audiences_json   TEXT NOT NULL,
    scopes_json      TEXT NOT NULL,
    issued_at        TIMESTAMPTZ NOT NULL,
    expires_at       TIMESTAMPTZ NOT NULL,
    purge_after      TIMESTAMPTZ NOT NULL,
    status           TEXT NOT NULL,
    revoked_at       TIMESTAMPTZ
);

CREATE INDEX idx_oauth_token_purge_after
    ON oauth_access_token_record (purge_after);
~~~

Cú pháp trên sử dụng phong cách PostgreSQL nhằm minh họa **schema**, chưa bao gồm CHECK constraints, phân vùng, foreign keys, encryption, locking và access control.

### 7.1. Introspection vẫn phải kiểm tra expires_at

Một truy vấn có thể dùng các điều kiện trạng thái và hạn:

~~~sql
SELECT token_digest, issuer_id, client_id, audiences_json,
       scopes_json, expires_at, status
FROM oauth_access_token_record
WHERE token_digest = :digest;
~~~

Sau đó AS phải kiểm tra **status, expires_at, grant/policy và caller authorization**. Có thể đưa điều kiện thời gian vào truy vấn nếu phù hợp transaction và ngữ cảnh, nhưng không đồng nhất **record exists** với **active**.

### 7.2. Cleanup là tác vụ riêng

Ví dụ ý tưởng:

~~~sql
-- Pseudocode SQL: chạy theo batch, transaction và cơ chế phân trang phù hợp.
DELETE FROM oauth_access_token_record
WHERE purge_after < CURRENT_TIMESTAMP;
~~~

**Không chạy một lệnh DELETE quy mô rất lớn trên bảng production mà không đánh giá lock, I/O, WAL/replication lag và phương án rollback.**

Nên triển khai:

- Xóa theo **batch** có giới hạn.
- Index phục vụ truy vấn purge.
- Giám sát số lượng hàng bị xóa và thời gian cleanup.
- Giới hạn contention với truy vấn introspection.
- Dùng partition theo thời gian khi quy mô và truy vấn phù hợp.
- Thiết kế backup/restore và retention audit riêng.

### 7.3. Partition theo thời gian

Với rất nhiều token, việc chia partition theo khoảng thời gian có thể giúp dọn dữ liệu cũ rẻ hơn so với DELETE từng dòng. Nhưng phải đảm bảo:

- Partition chứa những record thực sự đã đủ điều kiện purge.
- Không xóa nhầm token có expires_at/purge_after lâu hơn.
- Không phá foreign key, grant/revocation state còn cần.
- Việc drop partition không lộ dữ liệu qua bản backup tồn tại ngoài retention policy.

### 7.4. Transaction và tính nhất quán lúc cấp token

AS nên chỉ trả access token **sau khi token record đã được lưu thành công theo mức nhất quán cần thiết**. Nếu AS trả token trước rồi transaction thất bại, RS có thể introspect ngay và thấy token “không tồn tại”.

Đây là lỗi issuance consistency, không phải lỗi bản chất của TTL. TTL job không được xóa record **trước expires_at** vì đánh giá sai timestamp hoặc múi giờ.

## 8. NoSQL TTL: đừng mặc định xóa đúng thời điểm

Nhiều cơ sở dữ liệu NoSQL hỗ trợ TTL, nhưng đặc điểm thực thi khác nhau.

### 8.1. MongoDB TTL index

Một thiết kế có thể tạo TTL index cho trường kiểu thời gian, ví dụ **purge_after**, theo khả năng của MongoDB:

~~~javascript
// Ví dụ MongoDB: giá trị purge_after phải là kiểu Date phù hợp.
db.tokenRecords.createIndex(
  { purge_after: 1 },
  { expireAfterSeconds: 0 }
)
~~~

Điều quan trọng:

- TTL monitor thường dọn dữ liệu **bất đồng bộ**, không cam kết xóa tại đúng microsecond đến hạn.
- Introspection không được coi **record còn tồn tại** là token active.
- Mốc lưu và kiểu Date phải đúng; trường sai kiểu có thể làm cleanup không chạy như dự kiến.
- Index/TTL configuration cần được kiểm thử trong môi trường tương tự production.

### 8.2. DynamoDB TTL

DynamoDB có tính năng TTL theo một thuộc tính timestamp được cấu hình, thường dùng **Unix epoch seconds**. Một bản ghi có thể có:

~~~json
{
  "token_digest": "PROTECTED_DIGEST_EXAMPLE",
  "expires_at": 1893489300,
  "purge_at_epoch": 1893489600,
  "status": "active",
  "audiences": ["orders-api"]
}
~~~

**purge_at_epoch** ở đây là **thuộc tính TTL lưu trữ**, còn **expires_at** là hạn hiệu lực token. Tính năng TTL dọn các item đủ điều kiện **không nhất thiết ngay lập tức**; một item đã qua TTL vẫn có thể được đọc trước khi hệ thống xóa nó.

Do đó, AS phải **tự so now với expires_at và kiểm tra status**. Không để logical validation phụ thuộc một tác vụ dọn item chạy khi nào.

### 8.3. Kho key-value tự xây

Một kho nội bộ có thể quản lý TTL bằng một hàng đợi ưu tiên expiration hoặc periodic sweeper. Khi đó cần kiểm tra:

- Clock nào quyết định TTL?
- TTL có được lưu bền vững sau restart/failover?
- Nếu process crash trước cleanup, bản ghi còn bị coi inactive không?
- Nếu sweeper chậm dưới tải, introspection có tiếp tục kiểm tra logical expiration không?
- Có đảm bảo cập nhật revocation không bị lost update không?

**Thiết kế một TTL engine đúng không dễ hơn việc xác minh expires_at ở mỗi lần introspection**; hai phần phải được triển khai độc lập và kiểm thử cùng nhau.

## 9. TTL và revocation: hai mốc không đồng nghĩa

Một token được cấp với:

~~~text
issued_at  = 09:00:00
expires_at = 09:15:00
purge_after = 09:20:00
~~~

AS thu hồi token lúc **09:05:00** do nghi lộ credential.

~~~mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành
    Issued --> Active: Có quyền theo grant/policy
    Active --> Revoked: Thu hồi trước exp
    Active --> Expired: now >= expires_at
    Revoked --> Retained: Giữ record/tombstone theo policy
    Expired --> Retained: Giữ metadata tới purge_after
    Retained --> Purged: Cleanup
    Purged --> [*]
~~~

Ở 09:06, token **đã revoked**, dù còn 9 phút trước exp và bản ghi vẫn tồn tại. Introspection phải trả **active=false**.

### 9.1. Revocation không nên chỉ là giảm TTL

Một lỗi thiết kế:

~~~text
Bị yêu cầu revoke lúc 09:05.
AS chỉ đặt Redis TTL còn 1 giây.
Trong 1 giây đó introspection vẫn thấy status="active".
~~~

**Không nên** lấy TTL lưu trữ thay thao tác đánh dấu vô hiệu hóa. Nếu revocation phải có hiệu lực ngay sau cập nhật thành công, AS phải cập nhật **trạng thái logic** sang revoked/invalidated (hoặc một cơ chế deny state tương đương) và khiến introspection phản ánh điều đó.

### 9.2. Xóa record để revoke: khi nào phù hợp?

Trong một kho tham chiếu chỉ có trạng thái **present=valid**, xóa key có thể khiến introspection trả inactive. Tuy nhiên, thiết kế đó cần bảo đảm:

- Không có cache hoặc replica cũ trả active ngoài ngân sách thu hồi.
- Không có đường “khôi phục” record từ replica/backup cũ mà bỏ qua deny state.
- Không có yêu cầu tombstone để phát hiện reuse/rotation.
- Audit không phụ thuộc vào việc record vẫn tồn tại.
- Mọi lỗi lookup được phân biệt với **record not found**.

Đối với hệ thống có concurrency hoặc refresh token family, **đánh dấu revoked / lưu tombstone** thường giúp giữ thông tin cần thiết để phát hiện sử dụng lại, nhưng TTL tombstone phải được thiết kế theo yêu cầu cụ thể.

### 9.3. Tombstone có cần giữ mãi không?

Không nhất thiết. Một tombstone có thể được giữ đến khi credential không còn khả năng được chấp nhận hoặc còn rủi ro replay cần phát hiện, cộng khoảng retention nếu có.

Với **opaque access token** có expiration cố định, khi mọi hệ thống thực thi **now >= exp → inactive**, việc giữ bản ghi revoked để ngăn sử dụng sau exp có thể không còn cần. Tuy nhiên, audit, điều tra hoặc mô hình token family có thể yêu cầu lưu dài hơn.

Với **refresh token rotation**, yêu cầu chống tái sử dụng có thể khác; không dùng TTL ngắn của access token để quyết định tombstone của refresh family.

## 10. Refresh token và authorization code cần TTL riêng

Không phải mọi credential trong OAuth đều là access token.

| Loại record | Mục đích | TTL thường được thiết kế theo |
|---|---|---|
| **Opaque access token** | Truy cập Resource Server | exp + retention cần thiết |
| **Refresh token** | Xin access token mới | refresh expiration, rotation/family state |
| **Authorization code** | Đổi token một lần | Hạn rất ngắn và single-use |
| **Revocation tombstone** | Ngăn/nhận biết sử dụng lại | Replay risk window + chính sách |
| **Client secret state** | Xác thực confidential Client | Credential lifecycle, không dùng token TTL |
| **DPoP replay/jti entry** | Phát hiện replay proof | Cửa sổ xác minh proof/nonce |
| **Introspection result cache** | Giảm tải AS | Min(policy TTL, token remaining lifetime) |
| **Audit record** | Điều tra/tuân thủ | Retention và privacy policy riêng |

### 10.1. Authorization code phải single-use

Một authorization code có thể chưa tới TTL nhưng **đã được sử dụng**. Nếu AS chỉ kiểm tra record còn tồn tại, cùng code có thể được đổi nhiều lần.

Khi đổi code, AS cần đảm bảo **single-use atomically** và Client/PKCE/redirect binding. TTL chỉ ngăn code quá hạn; không thay thế chống replay.

### 10.2. Refresh token rotation phải chống race

Giả sử hai request dùng cùng refresh token tới AS gần như đồng thời:

~~~text
Request A: refresh_token=RT1
Request B: refresh_token=RT1
~~~

Nếu cùng thấy bản ghi RT1 “còn TTL” rồi đều cấp token mới, rotation có thể sai. Cần transaction/compare-and-swap/atomic operation cùng chính sách phát hiện reuse.

**TTL bản ghi không thay thế trạng thái consumed/rotated**, cũng không thay chính sách ràng buộc Client và token family.

### 10.3. TTL của replay state không bằng token TTL

Một DPoP proof có cửa sổ thời gian và jti riêng. Cache chống replay jti cần sống theo cửa sổ bảo vệ proof; không mặc định kéo dài bằng thời hạn access token. Ngược lại, TTL quá ngắn có thể khiến replay được chấp nhận trong cùng cửa sổ.

Đây là ví dụ vì sao hệ thống cần **nhiều loại TTL theo mục đích**, thay vì một biến **TOKEN_TTL_SECONDS** áp cho mọi bảng.

## 11. Lỗi “token sống thêm” do trộn TTL tương đối và tuyệt đối

Giả sử AS chốt mốc:

~~~text
issued_at  = 09:00:00
expires_at = 09:15:00
token_ttl  = 900 seconds
~~~

Nhưng ghi database tại **09:00:12**:

~~~text
Redis SET key value EX 900
key có thể tồn tại đến khoảng 09:15:12
~~~

Nếu AS **chỉ kiểm tra key tồn tại**, token sẽ được dùng thêm gần 12 giây ngoài expiration.

Cách bảo vệ:

1. AS lưu **expires_at tuyệt đối**.
2. AS kiểm tra **now >= expires_at** trước khi trả active.
3. Khi dùng native TTL, cân nhắc đặt theo **mốc purge_after tuyệt đối** khi có hỗ trợ.
4. Nếu dùng thời gian tương đối, tính **remaining lifetime tại lúc ghi**, không mặc định dùng TTL ban đầu.
5. Giữ safety margin cần thiết cho clock uncertainty; không tự cộng leeway vô hạn.

### 11.1. Giá trị clock phải có nguồn tin cậy

Đồng hồ node AS và database có thể không hoàn toàn đồng bộ. Vì vậy:

- Đồng bộ thời gian trên các node bằng cơ chế đáng tin.
- Dùng epoch/UTC và quy tắc đơn vị rõ ràng.
- Giám sát clock drift giữa issuer, introspection node và storage.
- Tránh ghi timestamp local thiếu timezone.
- Nếu cấu hình expiration tương đối, định nghĩa ai là clock authority.
- Khi phát hiện lệch đồng hồ lớn, ưu tiên **không cấp quyền dựa trên trạng thái không chắc chắn**.

### 11.2. Seconds và milliseconds

~~~text
exp_seconds       = 1893489300
exp_milliseconds  = 1893489300000
~~~

Nếu AS đặt native TTL sai đơn vị, key có thể biến mất quá sớm hoặc tồn tại quá lâu. Redis có **EX/PX** theo thời lượng và **EXAT/PXAT** theo mốc tuyệt đối với đơn vị tương ứng; các NoSQL có quy tắc kiểu dữ liệu/đơn vị khác.

Không tự đoán theo số chữ số. Đặt tên biến cụ thể như **expires_at_epoch_seconds**, **ttl_milliseconds** và kiểm tra giới hạn khi serialize.

### 11.3. Năm 2038 và overflow

Epoch seconds có thể vượt signed 32-bit sau năm 2038. Dùng kiểu số nguyên và kiểu timestamp đủ rộng, tránh toán tử bitwise 32-bit hoặc cột không chứa được mốc tương lai.

Trong JavaScript, khi nhận dữ liệu từ JSON, cần xác minh **số nguyên an toàn** và giới hạn hợp lý trước khi chuyển đổi.

## 12. Race condition giữa token issuance, TTL và introspection

### 12.1. Trả token trước khi ghi trạng thái

Một trình tự lỗi:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Authorization Server
    participant S as Token store
    participant R as Resource Server
    A-->>C: Trả access_token trước khi commit
    C->>R: Bearer token vừa cấp
    R->>A: Introspection
    A->>S: Tìm token
    S-->>A: Not found
    A-->>R: active=false
    A->>S: Ghi record muộn
~~~

Client có token nhưng RS không chấp nhận ngay. Một nguyên nhân là write chưa commit/replication lag; đây là lỗi nhất quán cần xử lý ở AS.

**Thiết kế tốt hơn:** lưu trạng thái với mức nhất quán cần thiết rồi mới trả token, và đảm bảo introspection có thể đọc được bản ghi ngay theo hợp đồng hệ thống.

### 12.2. Cleanup và introspection chạy đồng thời

Giả sử cleanup muốn xóa record tại **purge_after** trong khi introspection đang đọc. Nếu purge_after luôn sau expires_at đủ để tuân policy, token đã inactive trước khi cleanup. Nhưng khi clock lệch hoặc purge_after tính sai, cleanup có thể xóa record còn hạn.

Cần test concurrency giữa:

- Grant issuance.
- Token record creation/update.
- Revocation.
- Introspection.
- TTL cleanup.
- Replication/failover.

Không chỉ test một truy vấn đơn lẻ.

### 12.3. Revocation và replica chậm

~~~text
09:05:00  AS cập nhật revoked tại primary
09:05:01  Replica B vẫn có status=active
09:05:02  Introspection node đọc Replica B
~~~

Nếu AS cho phép đọc từ replica có độ trễ, introspection có thể phản hồi **active=true cũ**, ngay cả khi logical expiry chưa tới.

Giải pháp tùy kiến trúc:

- Đọc từ nguồn có consistency đủ mạnh cho revocation.
- Có version/generation hoặc denylist/tombstone được phân phối an toàn.
- Giới hạn và đo **revocation propagation lag**.
- Không chuyển từ lỗi đọc primary sang replica tùy ý mà không đánh giá độ tươi.
- Cấu hình RS cache TTL phù hợp với mục tiêu phát hiện thu hồi.

### 12.4. Lost update có thể làm sống lại token

Một race nguy hiểm:

~~~text
A: đọc status=active
B: revoke -> status=revoked
A: ghi lại bản ghi cũ status=active do update metadata
~~~

Phải dùng **conditional update / version check / transaction** và trạng thái chuyển đổi một chiều khi chính sách yêu cầu. Không để thao tác cập nhật TTL, audit field hay metadata vô tình ghi đè một revocation đã commit.

## 13. Multi-region và failover: TTL không giống nhau ở mọi node

Trong hệ thống đa vùng, token có thể được phát hành ở Region A nhưng introspect ở Region B.

### 13.1. Các nguồn bất nhất

| Nguồn | Biểu hiện | Rủi ro |
|---|---|---|
| Clock skew | Region B tính now khác A | Xác minh expiration sai |
| Replication lag | Token mới chưa có ở B | False inactive |
| Revocation lag | B chưa nhận revoked | False active |
| TTL engine chạy khác thời điểm | Record bị dọn khác nhau | Miss hoặc bản ghi thừa |
| Failover restore snapshot cũ | Record cũ xuất hiện lại | Token revoked có thể bị coi active |
| Cache namespace sai | Token của issuer/audience khác được tái dùng | Sai quyền |
| Partition mạng | Một vùng không truy cập source of truth | Không thể xác minh trạng thái mới |

### 13.2. Cách xử lý an toàn

- Mỗi token record có **expires_at** và **issuer** rõ, không phụ thuộc “đến nơi thì còn TTL bao nhiêu” do ứng dụng đoán.
- Thiết kế mức consistency đọc đủ cho mục tiêu phát hành/thu hồi.
- Có cơ chế invalidation hoặc versioning khi cần.
- Tránh restore một snapshot cũ rồi **bỏ qua các sự kiện revoke đã xảy ra sau snapshot**.
- Không dùng kết quả token cache đã hết TTL để né lỗi multi-region.
- Khi dữ liệu không khả dụng, RS **fail closed** trừ khi có metadata đã xác minh và còn hiệu lực theo chính sách.

### 13.3. Negative cache có thể kéo dài false inactive

Giả sử Region B chưa thấy record token vừa cấp và trả active=false, rồi RS cache kết quả ấy trong 60 giây. Dù replication hoàn tất sau 1 giây, Client tiếp tục bị từ chối.

Vì vậy **negative cache TTL** cần được thiết kế riêng, thường ngắn và gắn với tính nhất quán phát hành/replication. Không dùng TTL token hay positive cache TTL một cách máy móc cho negative cache.

## 14. TTL bản ghi và introspection cache là hai chính sách khác nhau

Đối với opaque token, RS thường gửi request introspection theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

AS kiểm tra **caller được phép introspect** rồi tra token record, xác minh trạng thái và hạn sử dụng. Một response:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300
}
~~~

### 14.1. Positive cache TTL

Nếu AS trả exp, một công thức khái niệm tại RS:

~~~text
remaining = exp - now_epoch_seconds

positive_introspection_cache_ttl = max(
    0,
    min(policy_max_cache_ttl, remaining - safety_margin)
)
~~~

Ví dụ:

~~~text
now                = 09:14:40
exp                = 09:15:00
remaining          = 20 seconds
max cache TTL      = 60 seconds
safety margin      = 3 seconds
effective cache TTL= 17 seconds
~~~

**RS không được cache active=true vượt hạn token**. Khi cache hit, vẫn kiểm tra lại exp, audience, scope và policy request.

### 14.2. Negative cache TTL

Một kết quả:

~~~json
{"active": false}
~~~

có thể được cache ngắn để giảm tấn công lặp token sai. Tuy nhiên, phải phân biệt:

- **Token không tồn tại** có thể do request giả hoặc replication lag.
- **Token revoked** không tự phục hồi theo policy.
- **Token expired** không hoạt động lại chỉ vì cleanup chưa xóa.
- **Lỗi AS/timeout** **không phải** active=false và không được cache như kết luận token inactive.

Không lưu negative cache vô thời hạn chỉ vì record chưa tìm thấy.

### 14.3. Cache key phải có ngữ cảnh

~~~text
cache_key =
    HMAC(cache_secret, raw_access_token)
    + trusted_issuer_id
    + resource_server_audience
    + tenant_or_validation_policy_context
~~~

Các phần phải được mã hóa/ghép không nhập nhằng.

Nếu **orders-api** được AS trả active=true theo ngữ cảnh caller, **payments-api** không được lấy lại entry ấy rồi coi token có thể dùng ở payments-api. Cache phải phân biệt issuer, RS, audience, policy và tenant khi phù hợp.

### 14.4. Exp là tùy chọn theo RFC 7662

Theo RFC 7662, **active** là trường bắt buộc; **exp** và các metadata khác là tùy chọn.

Nếu AS không trả exp, RS cần một hợp đồng rõ:

1. Yêu cầu AS luôn trả exp theo chính sách.
2. Introspect mỗi request, không cache active=true.
3. Cache rất ngắn nếu AS bảo đảm expiration/active và chấp nhận rủi ro độ tươi trạng thái.

**Không tự đặt exp = now + 24 giờ** vì response thiếu exp. Record TTL của AS cũng không tự là nguồn dữ liệu mà RS có thể biết.

## 15. Mã giả lưu record an toàn tại Authorization Server

Ví dụ theo Python-like pseudocode. Đây không phải thư viện OAuth/Redis production; các hàm phải được hiện thực và kiểm thử bằng thành phần tin cậy.

~~~python
def issue_opaque_access_token(request, now_epoch_seconds):
    client, grant = validate_client_and_grant(request)
    scopes, audiences = authorize_scopes_and_resources(
        client, grant, request
    )

    lifetime_seconds = choose_access_token_lifetime(
        client=client,
        grant=grant,
        scopes=scopes,
        audiences=audiences,
    )
    if lifetime_seconds <= 0:
        raise TokenIssuanceDenied("invalid_lifetime")

    issued_at = now_epoch_seconds
    expires_at = issued_at + lifetime_seconds

    # Policy ví dụ: giữ record thêm 300 giây sau expiration.
    # Đây KHÔNG phải thời gian token còn được chấp nhận.
    retention_grace_seconds = 300
    purge_after = expires_at + retention_grace_seconds

    token = csprng_reference_token(entropy_bits=256)
    digest = hmac_token_lookup_key(token)

    record = {
        "token_digest": digest,
        "token_class": "access_token",
        "issuer": "https://auth.example.vn",
        "client_id": client.id,
        "subject": grant.subject_if_any,
        "audiences": audiences,
        "scopes": scopes,
        "issued_at": issued_at,
        "expires_at": expires_at,
        "purge_after": purge_after,
        "status": "active",
        "version": 1,
    }

    # Ghi atomically, có khóa duy nhất và TTL phù hợp PURGE_AFTER.
    # Không trả access_token trước khi state có thể được introspect.
    token_state_store.insert_atomically(
        digest=digest,
        record=record,
        absolute_storage_expiration=purge_after,
    )

    return oauth_token_success(
        access_token=token,
        token_type="Bearer",
        expires_in=lifetime_seconds,
        granted_scopes=scopes,
        cache_control="no-store",
    )
~~~

### 15.1. Giải thích các quyết định

- **CSPRNG** sinh token khó đoán; thời gian không được dùng làm bí mật token.
- **HMAC digest** giúp lookup mà giảm phơi bày raw bearer token trong storage.
- **expires_at** quyết định logical expiration.
- **purge_after** quyết định thời điểm bản ghi đủ điều kiện dọn.
- **insert_atomically** phải có uniqueness, persistence và consistency phù hợp.
- **300 giây grace** chỉ là ví dụ, không phải giá trị RFC quy định.
- **audience/scope** được AS giới hạn theo Client/grant, không sao chép tùy ý request.
- **Client secret / refresh token** không được nằm trong access token record nếu không có lý do và biện pháp bảo vệ riêng.

### 15.2. Phải làm gì nếu token store không lưu được?

Nếu AS không thể persist token record, nó không nên trả access token thành công như thể token đã được cấp. Có thể trả lỗi tạm thời phù hợp và xử lý retry theo chính sách idempotency/grant.

Nếu Client nhận token nhưng RS không introspect được vì record chưa có, hệ thống đã phá hợp đồng về khả năng sử dụng access token. Không dùng fallback “active=true nếu token có prefix hợp lệ” để che lỗi.

## 16. Mã giả introspection kiểm tra logical expiration

~~~python
def introspect_token(raw_token, caller, now_epoch_seconds):
    # RFC 7662: endpoint phải kiểm soát caller được quyền introspect.
    require_authenticated_and_authorized_caller(caller)

    if not bounded_token_input(raw_token):
        return {"active": False}

    lookup_key = hmac_token_lookup_key(raw_token)

    try:
        record = token_state_store.get(lookup_key)
    except StoreUnavailableError:
        # LỖI STORE không giống bản ghi không tồn tại.
        raise IntrospectionTemporarilyUnavailable()

    if record is None:
        return {"active": False}

    # Token phải đúng mục đích và caller được phép hỏi/nhận metadata.
    if record["token_class"] != "access_token":
        return {"active": False}
    if not caller_may_introspect(caller, record):
        return {"active": False}

    # Không dùng "record exists" hoặc storage TTL như bằng chứng active.
    if record["status"] != "active":
        return {"active": False}
    if now_epoch_seconds >= record["expires_at"]:
        return {"active": False}
    if not grant_and_client_still_authorized(record):
        return {"active": False}

    return {
        "active": True,
        "client_id": record["client_id"],
        "scope": serialize_scopes(record["scopes"]),
        "aud": record["audiences"],
        "exp": record["expires_at"],
    }
~~~

**Lưu ý:** Tùy AS và hợp đồng caller, token của loại khác hoặc của audience khác có thể được xử lý theo policy riêng. Ví dụ trên là một **introspection contract dành cho RS kiểm tra access token**; không có nghĩa chuẩn RFC 7662 bắt mọi AS trả active=false với mọi refresh token trong mọi ngữ cảnh.

### 16.1. Không nhầm AS error với active=false

Nếu token store timeout, AS không có bằng chứng rằng token không tồn tại. Vì vậy, nội bộ phải phân biệt:

~~~text
Lookup success + no record       -> active=false trong ngữ cảnh phù hợp
Lookup success + expired record  -> active=false
Lookup success + revoked record  -> active=false
Lookup failed / store unavailable -> lỗi hạ tầng, KHÔNG tự quy về inactive
~~~

RS khi gặp introspection timeout/5xx phải **fail closed** nếu không có cache đã xác minh còn hiệu lực, và phản hồi lỗi tạm thời theo policy, không tùy tiện chuyển thành **401 invalid_token**.

## 17. Mã giả cleanup theo purge_after

Một job SQL-like có thể quét các record quá thời gian retention:

~~~python
def purge_expired_token_records(now_epoch_seconds, batch_size=500):
    # Worker dọn dữ liệu, không phải cổng xác thực.
    while True:
        candidates = token_state_store.find_purge_candidates(
            purge_after_lte=now_epoch_seconds,
            limit=batch_size,
        )
        if not candidates:
            break

        for record in candidates:
            token_state_store.delete_if_eligible(
                lookup_key=record.lookup_key,
                expected_version=record.version,
                purge_after_lte=now_epoch_seconds,
            )

        report_cleanup_progress_without_raw_tokens()
~~~

**Không chạy pseudocode này như một cleanup job production**: cần giới hạn số vòng/batch, retry/backoff, transaction, lock, quota, thời gian chạy và xử lý lỗi.

### 17.1. Tại sao delete_if_eligible cần điều kiện?

Trong lúc cleanup đọc record, thành phần khác có thể cập nhật metadata hoặc revocation state. Nếu cleanup xóa theo một bản copy đã cũ, nó có thể xóa nhầm record chưa đủ điều kiện trong chính sách mới.

**Conditional delete / version check** và các quy tắc trạng thái được kiểm soát giúp tránh thao tác dọn dữ liệu gây phá tính nhất quán.

### 17.2. Cleanup thất bại nên ảnh hưởng gì tới introspection?

Nếu cleanup worker bị dừng nhưng token store vẫn hoạt động:

- Introspection vẫn **từ chối** record có expires_at đã qua.
- Các record cũ có thể chiếm thêm dung lượng và gây chi phí.
- Có thể phát cảnh báo **purge backlog** và chạy cleanup có kiểm soát.
- Không nên làm cho RS cấp quyền vì “record vẫn còn trong database”.

**Cleanup backlog là một vấn đề vận hành và dữ liệu**, không phải bằng chứng access token được gia hạn.

## 18. Khi TTL/Storage lỗi: xử lý an toàn và chịu lỗi

Một hệ thống production cần biết rõ các lỗi nào ảnh hưởng tới **tính sẵn sàng** và lỗi nào gây nguy cơ **sai quyết định bảo mật**.

| Tình huống | Tác động | Xử lý |
|---|---|---|
| TTL cleanup chạy chậm | Record quá hạn vẫn tồn tại | Logical expiration vẫn hoạt động; cảnh báo backlog |
| Redis evict key sớm | Token còn hạn bị lookup miss | Từ chối theo dữ liệu có thẩm quyền; xử lý availability, không fail open |
| Token store timeout | Không thể tra cứu trạng thái | AS trả lỗi tạm thời; RS fail closed |
| Replica chưa nhận token mới | Token vừa cấp bị coi inactive | Sửa read-after-write consistency/replication |
| Replica chưa nhận revoke | Có thể trả active=true cũ | Giới hạn lag, tăng consistency/invalidation |
| DB timestamp sai timezone | Token quá hạn/sớm sai | Sửa serialization, UTC, kiểm tra schema |
| Redis TTL bị mất sau update | Record tồn tại lâu, retention leak | Đảm bảo TTL trên update, monitoring |
| Cleanup xóa nhầm record còn hạn | False inactive | Conditional delete, validate purge_after |
| Restore snapshot cũ | Token revoked có thể hiện lại | Reconcile revocation/generation/deny state |
| HMAC lookup key rotate sai | Token lookup miss | Kế hoạch rotation/migration |
| Cache RS quá hạn | Token revoked/expired còn được nhận | TTL theo exp, recheck trên cache hit |
| Storage pressure | Tăng latency, lỗi ghi/read | Capacity planning, backpressure, HA |
| AS 401 introspection caller | RS credential/policy lỗi | Không quy thành token user expired |
| Backup còn raw token | Credential có thể bị lộ | Không lưu raw token khi không cần, bảo vệ backup |

### 18.1. Fail closed không có nghĩa mọi lỗi là invalid_token

Nếu AS không thể xác minh do store outage, RS có thể trả:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"token_validation_unavailable"}
~~~

Một **200 + {"active":false}** là kết luận AS theo ngữ cảnh token. **503/timeout** là lỗi không thể xác minh. Không nhầm hai loại để tránh Client refresh vô hạn hoặc làm sai số liệu bảo mật.

### 18.2. Caching khi AS lỗi

Có thể dùng **metadata introspection đã xác minh còn TTL**, đúng issuer/audience/tenant/policy và chưa vượt exp nếu rủi ro được chấp nhận.

Không sử dụng **stale cache** quá hạn chỉ vì AS đang lỗi. Khi không còn bằng chứng hợp lệ, không cấp quyền.

### 18.3. Capacity planning

Cần ước lượng số record tồn tại trong kho:

~~~text
approx_live_records =
    token_issuance_rate_per_second
    × average_retention_seconds
~~~

Ví dụ:

~~~text
100 token/giây × (900 giây token TTL + 300 giây grace)
≈ 120.000 record trong steady state
~~~

Đây là ước lượng đơn giản với tốc độ cấp đều và retention cố định. Thực tế còn ảnh hưởng bởi burst, revoked records, refresh state, replicas, index overhead, backup và cleanup lag.

TTL dài hơn có thể làm tăng chi phí dữ liệu **ngay cả khi access token đã hết hạn sớm do revoke**.

## 19. Giám sát TTL và dữ liệu token

Một AS có thể có các chỉ số:

| Chỉ số | Ý nghĩa |
|---|---|
| Token issuance rate | Tốc độ sinh record mới |
| Token lookup latency p50/p95/p99 | Khả năng đáp ứng introspection |
| Active / inactive counts | Phân bố trạng thái theo chính sách |
| Logical expired record count | Số bản ghi đã quá expires_at |
| Purge backlog | Số record quá purge_after nhưng chưa xóa |
| Oldest purge delay | Cleanup chậm nhất bao lâu |
| Token store memory/storage usage | Dung lượng và áp lực tài nguyên |
| Redis eviction events | Phát hiện mất key trước expiration |
| TTL missing/invalid count | Record thiếu TTL hoặc purge_after sai |
| Revocation propagation lag | Độ trễ từ revoke đến các node/RS |
| Replica lag / failover events | Bất nhất dữ liệu |
| Introspection errors vs active=false | Phân biệt outage và token inactive |
| RS cache hit/miss, TTL distribution | Theo dõi độ tươi và tải AS |
| Expiration clock drift | So sánh đồng hồ trên các thành phần |

### 19.1. Log an toàn

**Không log**:

- Raw access token hoặc refresh token.
- Header Authorization, Client secret hay client assertion.
- Toàn bộ request introspection có token.
- Bản dump token store có thể tái sử dụng để gọi API.

**Nên log tối thiểu**: request ID, loại thao tác, issuer/Client/RS ID khi được phép, loại lỗi, thời gian xử lý, số bản ghi cleanup, safe token identifier dẫn xuất không thể dùng như bearer credential.

Chính sách retention của audit log cần được quản lý riêng, không sao chép toàn bộ metadata cá nhân của token vô thời hạn.

### 19.2. Cảnh báo đáng ưu tiên

- **Purge backlog** tăng liên tục.
- Tỷ lệ token không có TTL/purge_after bất thường.
- Redis eviction trong kho được xem là authoritative.
- Token active được trả khi now >= exp.
- Introspection trả active=true sau revoke vượt ngân sách đã cam kết.
- Tỷ lệ **store unavailable** hoặc 5xx tăng cao.
- Token cấp mới không introspect được ngay.
- Clock skew vượt ngưỡng đã kiểm thử.
- Restore/failover làm trạng thái revoked bị mất.

Không đặt **raw token** thành label metrics vì có thể rò credential, tăng cardinality và lưu secret quá lâu.

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| **Record exists ⇒ active=true** | Token quá hạn/revoked vẫn có quyền | Kiểm tra status, expires_at và policy |
| **Cleanup chạy chậm ⇒ gia hạn token** | Kéo dài quyền ngoài ý định | Tách logical expiration khỏi deletion |
| **TTL bản ghi = TTL cache RS** | Cache active quá lâu hoặc bị xóa quá sớm | Thiết kế TTL riêng theo mục đích |
| **Xóa Redis key mới coi token revoked** | Cửa sổ active trước deletion hoặc replica/cache còn cũ | Cập nhật logical status/deny state và invalidation |
| **Cập nhật record bằng SET làm mất expiration** | Rò retention, storage tăng | Đảm bảo TTL vẫn được bảo toàn |
| **Chỉ dùng EX 900 sau khi issuance đã lâu** | Key tồn tại quá token exp | Tính remaining hoặc dùng expiration tuyệt đối |
| **Nhầm epoch ms với seconds** | Xóa quá sớm hoặc quá muộn | Schema/đơn vị chặt chẽ |
| **Tin TTL index sẽ xóa đúng giờ** | Token quá hạn được coi active | Tự so expires_at |
| **Redis eviction thay expiration** | Mất token còn hạn, false inactive | Capacity/noeviction hoặc authoritative store phù hợp |
| **AS trả token trước commit record** | RS introspection không tìm thấy | Ghi và đọc nhất quán trước response |
| **Đọc replica quá stale khi revoke** | Token revoked còn active | Consistency, version, propagation |
| **Restore backup làm sống lại revoked token** | Vi phạm thu hồi | Reconcile deny state/generation |
| **Không lưu tombstone refresh family** | Không phát hiện reuse | Retention replay state riêng |
| **Log raw token để debug TTL** | Credential bị lộ | Dùng safe identifier/redaction |
| **AS timeout trả active=false như thể đã tra thành công** | Sai ngữ nghĩa, refresh storm | Phân biệt lỗi hạ tầng |
| **RS fail open khi AS mất kết nối** | Token không được xác minh vẫn được nhận | Chỉ cache còn hợp lệ, không thì từ chối |
| **Một TTL dùng cho access, refresh, grant, audit** | Xóa dữ liệu quá sớm hoặc lưu quá lâu | Policy theo từng record type |
| **Không giới hạn cleanup batch** | Lock/I/O lớn, làm chậm introspection | Cleanup có quota/index/monitoring |
| **Cache key chỉ theo token prefix** | Sai ngữ cảnh/collision | HMAC đầy đủ + issuer/audience/policy |

## 21. Ma trận kiểm thử TTL bản ghi

| Kịch bản | Kết quả mong đợi |
|---|---|
| Bản ghi mới cấp, TTL đúng | Trạng thái và purge_after được lưu hợp lệ |
| Bản ghi còn, now < expires_at, active | Có thể trả active=true khi grant/caller/policy đạt |
| **now = expires_at** | **Introspection trả active=false** |
| now > expires_at, bản ghi vẫn hiện diện | active=false dù cleanup chưa chạy |
| Bản ghi đã bị dọn đúng purge_after | Lookup miss → active=false |
| Bản ghi bị revoked trước expires_at | active=false |
| Revocation chỉ giảm storage TTL nhưng status chưa đổi | Test phải phát hiện thiết kế sai |
| Cập nhật metadata làm mất Redis TTL | Test/cảnh báo phát hiện thiếu TTL |
| Redis EX tương đối sau độ trễ issuance | Không làm token sống thêm; AS vẫn kiểm tra expires_at |
| Redis EXAT tuyệt đối | Key expiration theo mốc được cấu hình; vẫn check logic |
| Redis evict key chưa hết hạn | Không fail open; ghi nhận availability problem |
| Redis không kết nối được | Lỗi hạ tầng, không giả token inactive |
| MongoDB TTL cleanup chạy muộn | Token vẫn bị từ chối theo expires_at |
| DynamoDB item qua TTL nhưng còn đọc được | active=false khi đã hết hạn |
| SQL cleanup backlog lớn | Không làm quyền kéo dài; có alert |
| SQL cleanup xóa trước purge_after | Conditional guard ngăn hoặc test phát hiện |
| Node A cấp token, Node B introspect ngay | Đọc được record theo consistency hợp đồng |
| Node A revoke, Node B replica chậm | Độ trễ bị kiểm soát/giám sát |
| Failover restore snapshot cũ | Không làm sống lại revoked token |
| Refresh token consumed nhưng record chưa expired | Không được reuse |
| Authorization code còn TTL nhưng đã dùng | Không đổi lần hai |
| Tombstone bị purge trước replay window | Test phát hiện thiếu retention |
| HMAC lookup key rotation | Token còn hạn vẫn tra cứu được theo kế hoạch |
| Token store thiếu key/record thật | Không xác nhận active=true |
| Active token đúng audience, thiếu scope | RS từ chối thao tác |
| Token active nhưng audience khác RS | RS từ chối |
| Token đã hết hạn nhưng RS cache active=true | RS từ chối qua exp |
| Positive cache TTL cao hơn remaining token lifetime | TTL bị cắt về thời gian còn lại |
| Negative cache quá dài khi vừa cấp token | Test phát hiện false inactive kéo dài |
| Introspection timeout, cache đã hết hạn | Fail closed, lỗi hạ tầng |
| Introspection timeout, cache hợp lệ theo policy | Có thể sử dụng mà không vượt exp |
| Cleanup xóa audit log sớm hơn retention | Test phát hiện sai policy |
| Store backup chứa raw bearer token | Kiểm tra bảo vệ/redaction/thiết kế lưu |
| Burst cấp token khiến storage đầy | Có backpressure/alert, không trả token chưa persist |
| Clock drift giữa AS/DB/RS | Không mở rộng quyền; giám sát và test biên |
| now < exp nhưng record purge sớm | Token bị từ chối; điều tra availability/data loss |
| Token class không phải access_token | RS access-token introspection không được xác nhận active |
| Revoked token bị ghi đè lại status=active | Conditional update/version ngăn lost update |

### 21.1. Kiểm thử điểm biên với fake clock

~~~text
expires_at = 1893489300
purge_after = 1893489600

now = 1893489299  -> token chưa hết hạn theo thời gian
now = 1893489300  -> token đã hết hạn
now = 1893489301  -> token đã hết hạn
now = 1893489599  -> record có thể vẫn lưu nhưng token inactive
now = 1893489600  -> record đủ điều kiện purge
~~~

Cần dùng **fake clock** được kiểm soát, không phụ thuộc thời gian thật khiến test flake. Đối với storage TTL có cơ chế dọn bất đồng bộ, hãy kiểm tra riêng **quy tắc logical active** và **điều kiện đủ để cleanup**, không ép cleanup phải xảy ra chính xác tại cùng một giây.

### 21.2. Kiểm thử tích hợp phát hành → introspection → cleanup

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant S as Token store
    participant R as Resource Server
    participant P as TTL cleanup
    C->>A: Xin opaque access token
    A->>S: Ghi record với expires_at, purge_after
    S-->>A: Commit
    A-->>C: access_token + expires_in
    C->>R: Bearer token trước expiration
    R->>A: Introspection
    A->>S: Đọc status/expires_at
    A-->>R: active=true nếu đủ điều kiện
    P->>S: Cleanup kiểm tra purge_after
    Note over A,S: Tại now >= expires_at, record có thể còn tồn tại
    R->>A: Introspection sau expiration
    A->>S: Đọc record hoặc lookup miss
    A-->>R: active=false
~~~

Kiểm thử end-to-end cần bảo đảm **ngữ nghĩa token không phụ thuộc tốc độ cleanup**.

## 22. Checklist triển khai TTL bản ghi token

- [ ] Phân biệt **token expires_at**, **record purge_after**, **RS cache TTL** và **grant/session TTL**.
- [ ] Kho token lưu expiration logic và trạng thái không thể bị Client sửa.
- [ ] Introspection **không** dùng record exists hoặc Redis TTL dương làm bằng chứng active.
- [ ] Introspection trả inactive khi **now >= expires_at**, dù record chưa bị xóa.
- [ ] Thu hồi trước hạn cập nhật trạng thái logic, không chỉ giảm TTL lưu trữ.
- [ ] Có chính sách retention riêng cho access, refresh, code, replay/tombstone và audit.
- [ ] Không tự gia hạn token khi Client tiếp tục gọi API hoặc record được cập nhật.
- [ ] Token được sinh bằng CSPRNG; token lookup key được bảo vệ.
- [ ] Không lưu raw bearer token ở log, metric, trace hoặc backup nếu không cần.
- [ ] Ghi token state đủ nhất quán trước khi trả access token cho Client.
- [ ] Native TTL được đặt theo đúng đơn vị và mốc, không quên expiration khi ghi đè.
- [ ] Redis eviction/memory policy được đánh giá theo vai trò authoritative của kho.
- [ ] Với SQL, cleanup dùng index, batch, transaction và monitoring.
- [ ] Với NoSQL TTL, không giả định cleanup vật lý xảy ra chính xác tại expiration.
- [ ] Revocation/rotation không bị lost update bởi thao tác TTL hoặc metadata update.
- [ ] Replica/failover không làm sống lại token đã revoked.
- [ ] Multi-region có chính sách clock sync, consistency và revocation propagation lag.
- [ ] RS cache key phân biệt token digest, issuer, audience, tenant, policy.
- [ ] Positive cache TTL không vượt token remaining lifetime khi AS trả exp.
- [ ] Negative cache TTL không kéo dài false inactive bất hợp lý sau issuance.
- [ ] Khi AS/token store lỗi và thiếu cache hợp lệ, RS **fail closed**.
- [ ] Phân biệt **lookup not found**, **active=false** và **storage unavailable** trong metrics/lỗi.
- [ ] Có cảnh báo purge backlog, thiếu TTL, eviction, clock drift và replication lag.
- [ ] Có test now=expires_at, revoke trước hạn, cleanup muộn, xóa sớm, race, failover.
- [ ] Không coi STEP dọn dẹp dữ liệu là cơ chế bảo vệ token duy nhất.

## 23. Câu hỏi ôn tập

1. **TTL bản ghi** khác **expires_at của opaque access token** thế nào?
2. Vì sao record còn tồn tại sau expires_at không chứng minh token vẫn active?
3. Có nên dùng **Redis TTL > 0** làm điều kiện duy nhất trả active=true không?
4. **purge_after** có thể lớn hơn expires_at không? Điều đó có gia hạn token không?
5. Vì sao database TTL cleanup thường không phải đồng hồ bảo mật?
6. Redis **EX** và **EXAT** khác gì về mốc thời gian tính expiration?
7. Khi record được ghi muộn 12 giây, việc đặt **EX 900** có thể gây chênh lệch gì?
8. **Expiration** và **eviction** trong Redis khác nhau thế nào?
9. Nếu Redis evict record còn hạn, AS/RS có được tự cho phép token vì “có vẻ đúng format” không?
10. Vì sao refresh token rotation cần trạng thái consumed và chống replay, không chỉ TTL?
11. Khi token bị revoke trước expiration, giảm TTL xuống 1 giây đã đủ để bảo đảm token inactive ngay chưa?
12. Một tombstone nên được giữ theo tiêu chí nào?
13. Vì sao **authorization code** vẫn phải single-use khi còn TTL?
14. Bản ghi tồn tại ở replica nhưng primary đã đánh dấu revoked: rủi ro gì xảy ra?
15. Nếu restore backup cũ, những trạng thái nào có thể bị “sống lại” và phải ngăn bằng cách nào?
16. Introspection response thiếu exp có nghĩa access token không có hạn dùng không?
17. Cách tính positive cache TTL từ exp, policy và safety margin là gì?
18. Vì sao **negative cache** cần TTL riêng với positive cache?
19. Những chỉ số nào giúp phát hiện cleanup backlog và token record thiếu TTL?
20. Vì sao một access token mới chỉ nên được trả cho Client sau khi record đã được lưu đủ nhất quán?
21. Token record ở SQL có thể được dọn bằng những cách nào mà không gây khóa bảng quá lớn?
22. Nếu AS token store timeout, trả active=false có phải một kết luận xác minh đáng tin cậy không?
23. Vì sao token có audience đúng và TTL chưa hết vẫn có thể bị RS từ chối?
24. Khi thiết kế multi-region, mốc expiration tuyệt đối và việc đồng bộ clock có vai trò gì?

**Ghi nhớ:** **TTL bản ghi** quản lý **thời gian lưu trữ dữ liệu token**, còn **expires_at/exp** quản lý **thời điểm token không còn được chấp nhận**. Với opaque access token, **Authorization Server phải xác minh trạng thái, thời hạn, grant/policy và ngữ cảnh** trước khi trả introspection; **Resource Server** tiếp tục kiểm tra **active, audience, scope, expiration và quyền tài nguyên**. TTL Redis/SQL/NoSQL chỉ hỗ trợ dọn dẹp và hiệu năng, không thay thế logical validation. Thiết kế đúng còn cần **revocation/tombstone, concurrency, consistency đa vùng, cache TTL theo exp và fail closed khi trạng thái không thể xác minh**.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection request/response, active, exp và kiểm soát quyền hỏi token.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access/refresh token, token endpoint, grant và expires_in.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi credential trước hạn.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bảo vệ bearer token và lỗi invalid_token tại RS.
- [RFC 7519 — JSON Web Token, mục 4.1.4](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4): ngữ nghĩa mốc exp.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn audience/resource.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): ràng buộc token và chứng thư.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained token và bằng chứng chống replay.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo mật OAuth 2.0 hiện đại.
