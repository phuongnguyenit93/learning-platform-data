# Giới hạn của token introspection trong OAuth 2.0

**Token introspection** là cơ chế cho phép một Resource Server (RS) hỏi Authorization Server (AS) về **trạng thái hiện tại và một số thuộc tính của token**, thường thông qua endpoint theo **RFC 7662**. Với **opaque access token** — giá trị mà RS không thể tự diễn giải thành các claim đáng tin cậy — introspection thường là mắt xích chính để biết token còn hoạt động, được cấp cho client nào, có scope và audience gì.

Tuy nhiên, **introspection không phải lời giải trọn vẹn cho xác thực và phân quyền API**. Một phản hồi `{"active": true}` không tự chứng minh người gọi được phép thực hiện hành động cụ thể. Một phản hồi đã được cache có thể không phản ánh việc token vừa bị thu hồi. Một endpoint introspection bị lỗi có thể làm nhiều RS không thể xác minh token. Ngay cả introspection hợp lệ cũng không tự chống phát lại bearer token bị đánh cắp.

Bài thuộc chương **Token introspection**, với đề tài **Giới hạn introspection**, trong module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mục tiêu là hiểu chính xác các giới hạn về **ý nghĩa `active`, metadata, scope/audience, thu hồi, caching, độ trễ, độ sẵn sàng, bảo mật, tính nhất quán và quyền nghiệp vụ** để thiết kế hệ thống OAuth 2.0 an toàn.

> **Nguyên tắc:** Introspection cung cấp **bằng chứng về trạng thái token từ một nguồn được tin cậy tại một thời điểm xác định**. Quyết định có cho phép **request hiện tại** hay không vẫn thuộc Resource Server và chính sách truy cập của hệ thống.

## 1. Giới hạn đầu tiên: introspection trả trạng thái, không trả quyết định nghiệp vụ

Một câu trả lời introspection minh họa:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

Thông điệp cơ bản của `active: true` là AS **coi token đang hoạt động trong ngữ cảnh mà AS đánh giá**. Nó **không** có nghĩa:

- Token được dùng ở **mọi API** của tổ chức.
- Token được thực hiện **mọi HTTP method**.
- Người dùng được xem **mọi đơn hàng** vì đã có `orders:read`.
- Token đã được ràng buộc với **đúng người đang gửi request**, nếu đó là bearer token.
- Các quyền nghiệp vụ đã được đồng bộ tức thời từ cơ sở dữ liệu của RS.
- Token chắc chắn vẫn hoạt động trong mọi thời điểm sau khi introspection trả kết quả.

Ví dụ: `user-123` có `orders:read` nhưng cố truy cập đơn hàng thuộc `user-999`. RS phải từ chối theo ownership hoặc ACL, dù `active: true`.

### Ba lớp quyết định của Resource Server

```mermaid
flowchart TD
    A["Client gọi Orders API bằng access token"] --> B{"Token có được xác minh trong ngữ cảnh tin cậy?"}
    B -- "Không" --> X["Không cấp quyền"]
    B -- "Có" --> C{"Audience đúng và đủ scope?"}
    C -- "Không" --> Y["Từ chối sai audience/thiếu scope"]
    C -- "Có" --> D{"Principal được phép trên đơn hàng cụ thể?"}
    D -- "Không" --> Z["Từ chối theo ACL/ownership/tenant"]
    D -- "Có" --> E["Cho phép thao tác"]
```

| Lớp | Bằng chứng cần thiết | Cơ chế |
|---|---|---|
| **Trạng thái token** | Token còn hoạt động theo AS | Introspection hoặc xác minh tương đương |
| **Quyền ở cấp API** | Đúng audience và scope cho endpoint | RS kiểm tra metadata từ AS và hợp đồng của API |
| **Quyền ở cấp đối tượng** | Chủ thể/client được phép dùng bản ghi, tenant, thao tác | RS hoặc policy service có dữ liệu nghiệp vụ |

Đặc biệt, introspection **không tự thay thế** kiểm tra BOLA/IDOR, chính sách tenant, kiểm tra trạng thái đơn hàng, giới hạn số tiền giao dịch hoặc các quy tắc business authorization.

## 2. `active: true` không bảo đảm có đủ metadata để cấp quyền

Theo RFC 7662, response có **`active`** kiểu boolean là trường quan trọng bắt buộc. Các trường khác như `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`, `iat` và `nbf` là metadata **tùy chọn**, được AS công bố theo loại token, hợp đồng và quyền của bên hỏi.

Hai AS có thể đều tuân theo RFC 7662 nhưng trả tập dữ liệu khác nhau:

```json
{"active": true}
```

```json
{
  "active": true,
  "client_id": "reports-worker",
  "scope": "reports:read",
  "aud": ["https://api.example.com/reports"],
  "exp": 1924992000
}
```

Cả hai có thể là response introspection hợp lệ về mặt schema. Nhưng với RS yêu cầu kiểm tra `aud` và `scope`, phản hồi đầu tiên **không đủ thông tin để cho phép** nếu không tồn tại bảo đảm khác được xác minh đáng tin cậy.

| Metadata | Nếu thiếu hoặc không đúng định dạng | Hành vi an toàn tại RS |
|---|---|---|
| `active` | Thiếu hoặc không phải boolean | Coi là lỗi giao thức/xác minh, không cấp quyền |
| `scope` | API cần scope nhưng không có thông tin đáng tin cậy | Không tự suy đoán đủ scope |
| `aud` | API cần ràng buộc audience nhưng thiếu trường hoặc ràng buộc tương đương | Không chấp nhận token chỉ vì `active: true` |
| `sub` / `client_id` | Không thể dựng principal đáng tin cậy theo loại grant | Không tự gán người dùng/ứng dụng |
| `iss` | Hệ thống nhiều issuer nhưng không có cách xác định nguồn phát hành | Không dùng một kết quả chưa phân biệt miền tin cậy |
| `exp` | Không biết thời điểm hết hạn từ metadata | Áp dụng chính sách cache ngắn hoặc không cache, không giả định vô hạn |

**Không ép kiểu lỏng.** Ví dụ `{"active":"true"}` hoặc `{"active":1}` không tương đương `{"active":true}`. Nếu hợp đồng của RS yêu cầu `aud` là một giá trị hoặc mảng giá trị, parser phải xử lý đúng kiểu và so khớp chính xác với tập audience đã cấu hình.

### Metadata được tiết lộ theo quyền bên hỏi

AS có thể hạn chế thông tin mà một RS được phép xem. RS phục vụ Orders API có thể chỉ được xem token dành cho Orders API; AS có thể trả `active: false` nếu token nằm ngoài quyền introspect của RS, dù token tồn tại và đang hoạt động ở hệ thống khác.

Điều này tạo giới hạn quan trọng: **`active: false` không nhất thiết chứng minh token đã bị thu hồi**. Nó có thể chỉ có nghĩa token không tồn tại, đã hết hạn hoặc bên hỏi không được phép biết trạng thái token đó.

Không thiết kế nghiệp vụ hiển thị cho người dùng thông báo chắc chắn “token đã bị thu hồi” chỉ dựa trên response tối giản `active: false`.

## 3. Giới hạn về thời gian: introspection là ảnh chụp trạng thái

Kết quả introspection phản ánh **một quyết định tại thời điểm được kiểm tra**, dưới những điều kiện và dữ liệu mà AS đang có. Sau thời điểm đó:

- Token có thể hết hạn theo `exp`.
- Chủ thể hoặc client có thể bị vô hiệu.
- AS có thể nhận một lệnh thu hồi access token.
- Chính sách hoặc metadata liên quan có thể thay đổi.
- Các nút AS ở vùng khác có thể chưa đồng bộ trạng thái mới.
- RS có thể đang dùng kết quả introspection lưu trong cache.

Vì vậy, **không có bảo đảm thu hồi tức thời chỉ từ RFC 7662**. Muốn công bố “thu hồi có hiệu lực tại RS trong tối đa N giây”, hệ thống phải tính cả ghi trạng thái, replication và cache.

### Ví dụ độ trễ phát hiện thu hồi

Giả sử RS cache response `active: true` trong **60 giây**:

```text
10:00:00  RS introspect -> active: true; cache đến 10:01:00
10:00:12  AS đánh dấu token bị thu hồi
10:00:25  RS nhận request -> cache còn hạn -> có thể vẫn chấp nhận token
10:01:00  Cache hết hạn
10:01:01  RS introspect lại -> active: false -> từ chối
```

Cửa sổ RS có thể chấp nhận token đã thu hồi ở ví dụ trên gần **48 giây**, giả sử AS đã cập nhật trạng thái và không có invalidation sớm. Thực tế còn có thể có độ trễ replication phía AS.

**Không đồng nhất các mốc:**

| Mốc | Ý nghĩa | Bên chịu trách nhiệm |
|---|---|---|
| `t_revoke_requested` | Có yêu cầu thu hồi token | Client/người dùng/quản trị |
| `t_revoke_committed` | AS ghi trạng thái thu hồi vào nguồn dữ liệu có thẩm quyền | AS và token store |
| `t_revoke_visible` | Endpoint introspection được RS gọi nhìn thấy trạng thái mới | AS và cơ chế đồng bộ |
| `t_rs_rejects` | RS không còn chấp nhận token ở request tiếp theo | RS, cache/invalidation và AS |

Một công thức định tính để ước lượng giới hạn trong điều kiện không có invalidation là:

```text
do_tre_phat_hien_thu_hoi
    ~ do_tre_ghi_va_dong_bo_trang_thai_AS
    + thoi_gian_cache_duong_con_lai_tai_RS
    + do_tre_kiem_tra_lai
```

Đây là mô hình tư duy, không phải cam kết toán học tuyệt đối; đồng thời phải xem xét race condition, mất sự kiện và tất cả instance RS. **TTL 10 giây không bảo đảm thu hồi toàn hệ thống trong 10 giây nếu AS đồng bộ chậm hoặc RS dùng stale lâu hơn.**

### Khác biệt với `exp`

Mốc `exp` là hạn sử dụng token, thường trả dạng Unix timestamp tính bằng giây. Một token có thể còn `active: true` trước `exp` nhưng bị thu hồi trước hạn. Ngược lại, nếu token đã hết hạn, RS không được giữ response cache dương qua `exp` được biết, dù cache TTL danh nghĩa chưa hết.

Khi hệ thống yêu cầu giới hạn thu hồi rất ngắn, cần cân nhắc **introspection thường xuyên hơn**, TTL thấp, sự kiện invalidation đáng tin cậy hoặc kiểm tra lại tại thao tác nhạy cảm. Mỗi lựa chọn đều ảnh hưởng hiệu năng và khả năng sẵn sàng.

## 4. Caching giảm độ trễ nhưng làm yếu tính “thời gian thực”

Không có cache, mỗi yêu cầu tại RS có thể tạo một lần gọi AS. Với lưu lượng lớn, đây là chi phí đáng kể. Có cache, RS ít cần kết nối AS hơn nhưng dựa vào trạng thái cũ.

| Chính sách | Lợi ích | Giới hạn |
|---|---|---|
| Introspection mỗi request | Nhìn thấy trạng thái mới thường xuyên | Phụ thuộc AS và mạng, tăng chi phí/độ trễ |
| Cache `active: true` 5–15 giây | Giảm đáng kể lookup lặp lại với token nóng | Có thể nhận token bị thu hồi trong TTL còn lại |
| Cache `active: true` vài phút | Tỷ lệ cache hit cao | Khó đáp ứng mục tiêu thu hồi nhanh |
| Event invalidation + cache TTL | Giảm thời gian giữ trạng thái cũ nếu sự kiện tin cậy | Phải xử lý mất sự kiện, độ trễ, race và nhiều vùng |
| Dùng stale sau TTL khi AS lỗi | Cải thiện khả năng phục vụ một số request | Tăng rủi ro chấp nhận token không còn hợp lệ; cần chính sách đặc biệt |

Một quy tắc khi biết `exp` đáng tin cậy:

```text
remaining_lifetime = exp - current_unix_time
positive_cache_ttl =
    max(0, min(policy_max_ttl, remaining_lifetime - allowed_time_margin))
```

`allowed_time_margin` minh họa phần dự phòng thời gian theo thiết kế, không phải giá trị chuẩn. Nếu `exp` không được trả, RS phải dựa trên hợp đồng về giới hạn hiệu lực hoặc đặt TTL bảo thủ. **Không cache dương vô hạn** vì token không công bố thời gian hết hạn.

### Hai loại cache không được nhập làm một

- **Introspection cache** lưu trạng thái token và metadata AS cung cấp.
- **Authorization/ACL cache** lưu quyền trên bản ghi nghiệp vụ, ví dụ quyền xem `order-42`.

Người dùng có thể bị xóa khỏi nhóm nhân sự trong khi token vẫn `active: true` và `scope` không đổi. Đổi quyền nghiệp vụ cần được phản ánh theo chính sách của hệ thống dữ liệu, độc lập với cache trạng thái token.

### Cache key và ngữ cảnh tin cậy

Nếu cache key chỉ là chuỗi bearer token và được dùng chung qua nhiều AS/tenant/RS, hệ thống có nguy cơ **nhận nhầm metadata thuộc miền tin cậy khác**. Cân nhắc khóa theo fingerprint bảo mật của token **kèm AS/issuer, tenant, caller RS và ngữ cảnh ảnh hưởng kết quả**. Một AS có thể trả khác nhau tùy bên introspect.

Không đưa raw token vào metric label hoặc log để “theo dõi cache hit”; dùng fingerprint/HMAC với quyền truy cập thích hợp khi thật sự cần correlation.

**Tôn trọng chính sách caching của AS.** Nếu response có các HTTP cache directive, RS phải xử lý theo quy định và hợp đồng đã thống nhất; không tự bỏ qua `Cache-Control: no-store` để kéo dài thời gian sử dụng response.

## 5. Giới hạn về độ trễ, thông lượng và chi phí vận hành

Introspection thường là một **remote procedure call** cần TLS, xác thực RS và xử lý phía AS, có thể bao gồm truy vấn token store hoặc dịch vụ trạng thái. Ngay cả khi token chỉ vài chục ký tự, việc kiểm tra có thể tiêu tốn nhiều hơn việc phân tích một JWT access token tại RS.

Các thành phần độ trễ:

```text
T_token_verification
  = T_cache_lookup
  + (cache_miss ? (T_network + T_AS_auth + T_token_store + T_AS_response) : 0)
```

Đây là mô hình gần đúng; thực tế còn có contention, queueing, connection setup, DNS, TLS handshake, circuit breaker, retry, cache stampede và khả năng gọi nhiều dependency.

### Ví dụ sizing

Giả sử hệ thống có **20.000 request/giây** cần access token:

| Cache hit của RS | Cache miss | Số introspection/giây (ước lượng đơn giản) |
|---:|---:|---:|
| 0% | 100% | 20.000 |
| 80% | 20% | 4.000 |
| 95% | 5% | 1.000 |
| 99% | 1% | 200 |

Công thức:

```text
introspection_rps
  ≈ protected_api_rps × (1 - introspection_cache_hit_ratio)
```

Con số là **giả định minh họa**, chưa cộng retry, các luồng kiểm tra đặc biệt hoặc hiệu ứng nhiều RS. Cache hit rất cao có thể giảm tải, nhưng **token bị thu hồi sẽ khó được phát hiện sớm hơn nếu TTL dài**. Hệ thống cần đo p95/p99 latency, RPS, tỷ lệ lỗi và cửa sổ phát hiện thu hồi cùng nhau.

### Tình huống bùng nổ cache miss

Khi một token nóng hết TTL, hàng trăm request đồng thời có thể cùng miss, tạo **cache stampede** đến introspection. Có thể dùng cơ chế gộp các request đồng thời theo token và ngữ cảnh (single-flight), giới hạn số lần introspect đồng thời, timeout, retry có giới hạn và connection pooling.

**Không giải quyết quá tải bằng cách tự chấp nhận token chưa xác minh.** Nếu AS không chịu được tải, phải điều chỉnh hạ tầng và chính sách SLA/TTL, hoặc đánh giá mô hình xác minh khác.

## 6. Giới hạn về tính sẵn sàng: RS phụ thuộc vào AS

Opaque access token thường khiến Resource Server **phụ thuộc vào introspection endpoint** khi cache miss. Nếu AS bị lỗi, mạng phân vùng hoặc RS không thể xác thực với AS, RS **không có kết quả mới** để xác minh token.

Điều đó ảnh hưởng trực tiếp đến yêu cầu “API phải hoạt động dù Authorization Server đang down”.

```mermaid
flowchart TD
    A["RS nhận bearer token"] --> B{"Có cache introspection còn hạn?"}
    B -- Có --> C["Sử dụng metadata đã xác minh"]
    B -- Không --> D["Gọi AS introspection có timeout"]
    D --> E{"Kết quả?"}
    E -- "active: true" --> C
    E -- "active: false" --> F["Từ chối token"]
    E -- "Lỗi mạng/5xx/credential/schema" --> G["Không có bằng chứng hợp lệ mới"]
    G --> H["Fail closed; trả lỗi dịch vụ phù hợp"]
    C --> I["Kiểm tra audience, scope, thời gian và quyền nghiệp vụ"]
    I --> J["Cho phép hoặc từ chối"]
```

### Phân biệt lỗi xác minh với token không hoạt động

| Kết quả introspection | Ý nghĩa | RS nên làm gì? |
|---|---|---|
| HTTP 200 + `{"active": true}` | Token hoạt động trong ngữ cảnh AS đánh giá | Tiếp tục các kiểm tra cấp quyền |
| HTTP 200 + `{"active": false}` | Token không được xác nhận đang hoạt động | Từ chối token |
| HTTP 401 **từ AS** | Credential của RS tới AS không hợp lệ/không được chấp nhận | Không cấp quyền; khắc phục xác thực/cấu hình |
| HTTP 403 từ AS | RS thiếu quyền introspection theo chính sách | Không cấp quyền; khắc phục quyền |
| HTTP 429 từ AS, nếu được dùng | Quá giới hạn truy vấn | Backoff/giảm tải; không cho phép mặc định |
| HTTP 5xx / timeout / lỗi TLS | Không thể nhận quyết định mới đáng tin cậy | Fail closed nếu cache hết hạn hoặc không có |
| HTTP 200 nhưng body sai schema | Không có dữ liệu xác minh hợp lệ | Không cấp quyền; báo lỗi giao thức |

**HTTP 200 không phải “token hợp lệ”.** Ngược lại, **timeout không phải “token không hợp lệ”**. Hai trường hợp cần phân biệt ở metric, log và mã lỗi để tránh biến sự cố AS thành một loạt lỗi đăng nhập giả.

Khi không có cache được phép sử dụng, RS có thể trả **503 Service Unavailable** do phụ thuộc xác minh không khả dụng. Token thiếu/hết hiệu lực thường dẫn tới **401 Unauthorized**, còn token hợp lệ nhưng thiếu scope thường dẫn tới **403 Forbidden** và `insufficient_scope` theo RFC 6750. Mã chính xác phải nhất quán với chính sách API.

### Sử dụng cache quá TTL có an toàn không?

**Không thể xem là mặc định an toàn.** Một kết quả `active: true` đã hết TTL có thể thuộc token vừa bị thu hồi, đổi quyền hoặc hết hạn. Nếu nghiệp vụ chủ động chấp nhận sử dụng dữ liệu stale, phải xác định: loại endpoint được phép, giới hạn stale tối đa, điều kiện loại trừ, khả năng giám sát và quy trình chấp thuận rủi ro. Các thao tác nhạy cảm nên ưu tiên fail closed khi không xác minh được.

Các biện pháp vận hành an toàn gồm timeout hợp lý, retry có giới hạn và backoff, circuit breaker, giới hạn song song, rate limiting token rác, nhiều instance AS, connection pooling, giám sát endpoint và diễn tập lỗi.

## 7. Introspection không tự xác minh người đang cầm bearer token

Với **Bearer Token** (RFC 6750), bên nào sở hữu giá trị token có thể **thử gửi token tới RS**. Introspection trả `active: true` chỉ xác minh **trạng thái token**, không chứng minh người gửi request chính là client được cấp token hoặc thiết bị ban đầu.

Giả sử token `opq_abc...` bị lấy cắp từ log:

1. Kẻ tấn công gửi `Authorization: Bearer opq_abc...`.
2. RS gọi introspection, AS trả `active: true` vì token chưa hết hạn hoặc bị thu hồi.
3. Nếu RS chỉ kiểm tra `active`, `aud` và `scope` mà không có cơ chế gắn token với người gửi, kẻ tấn công có thể được phép trong phạm vi token.

**Token opaque không chống phát lại chỉ vì không thể đọc claim.**

### Sender-constrained token: bổ sung một bài toán khác

Một số hệ thống sử dụng **mTLS-bound access token** hoặc **DPoP** để ràng buộc quyền dùng token với khóa/chứng thư của bên gửi. Khi đó RS cần **kiểm tra bằng chứng sở hữu khóa** theo giao thức, không chỉ introspect trạng thái token.

Ví dụ với DPoP, RS có thể phải xác minh proof signature, public key binding, `htm`/`htu`, thời gian, `jti` và các yêu cầu chống phát lại/nonce theo thiết kế. Nếu introspection cung cấp thông tin xác nhận khóa ràng buộc (ví dụ `cnf` khi hợp đồng hỗ trợ), RS vẫn phải thực thi kiểm tra proof tương ứng.

| Việc cần chứng minh | Introspection có đủ không? |
|---|---|
| Token đang hoạt động theo AS | **Có thể**, theo ngữ cảnh và thời điểm trả lời |
| Token có metadata scope/audience | **Có thể**, nếu AS cung cấp và RS xác minh |
| Request do bên giữ khóa đã đăng ký thực hiện | **Không**, cần kiểm tra mTLS/DPoP hoặc cơ chế tương ứng |
| Request chưa bị replay | **Không**, cần chống replay theo token/proof và chính sách |
| Chủ thể được xem bản ghi nghiệp vụ cụ thể | **Không**, cần phân quyền của RS |

Introspection là một **tầng** của thiết kế truy cập an toàn; nó không thay thế việc bảo vệ token tại client, TLS, chống replay hoặc chính sách phân quyền.

## 8. Giới hạn về bảo mật và riêng tư của introspection endpoint

Endpoint này có thể tiết lộ thông tin nhạy cảm: `sub`, `username`, `client_id`, `scope`, `aud`, thông tin tenant, thời hạn và trạng thái token. Đối tượng biết token hoặc đoán được token có thể cố dùng endpoint để **dò token** hoặc **liệt kê chủ thể** nếu AS không bảo vệ.

### Những rủi ro chính

| Rủi ro | Hậu quả | Biện pháp |
|---|---|---|
| Endpoint cho mọi người truy vấn | Token enumeration, lộ trạng thái/metadata | Xác thực và **ủy quyền** RS/caller, giới hạn quyền xem |
| Dùng shared introspection secret quá rộng | Một RS bị xâm nhập có thể xem token hệ thống khác | Mỗi RS có credential riêng, least privilege, rotation |
| Trả quá nhiều metadata | Lộ thông tin cá nhân hoặc cấu trúc phân quyền | Chỉ trả trường cần thiết theo caller |
| Log request body hoặc header | Raw token/credential có thể bị lấy và phát lại | Redaction, hạn chế log, bảo vệ trace |
| URL introspection do client điều khiển | Gửi token tới endpoint kẻ tấn công, SSRF | Pin endpoint theo AS tin cậy, whitelist và TLS |
| Không rate-limit | Truy vấn token giả gây quá tải AS | Rate limiting, monitoring, quota và circuit breaker |
| Trả lý do `active: false` quá chi tiết | Tiết lộ token tồn tại, user/tenant liên quan | Phản hồi tối giản theo RFC và chính sách |
| Cache metadata sai ngữ cảnh | RS khác lấy được thông tin không được phép xem | Tách cache theo issuer/tenant/RS và chính sách |
| Dùng HTTP không mã hóa | Lộ token và thông tin xác thực trong đường truyền | Bắt buộc HTTPS/TLS, kiểm tra certificate |

### Không tiết lộ trạng thái chi tiết cho caller không đủ quyền

Với token không tồn tại, không hoạt động hoặc caller không được phép kiểm tra token đó, AS có thể trả một response tối giản như:

```json
{"active": false}
```

Không nên bổ sung `sub`, email hoặc thông tin thu hồi chi tiết vào trường hợp này. Một AS có thể cấp metadata khác nhau cho các RS theo quyền; đây là lý do cache introspection cần nhận diện **bên hỏi và ngữ cảnh**.

**Mục tiêu riêng tư:** opaque token giảm lượng metadata có thể đọc trực tiếp từ chuỗi access token, nhưng metadata vẫn tồn tại tại AS và có thể được truyền qua introspection. Endpoint và phản hồi vẫn phải được bảo vệ như dữ liệu nhạy cảm.

## 9. Introspection không tự giải quyết issuer, audience và nhiều tenant

Trong một hệ thống có nhiều Authorization Server hoặc nhiều tenant, RS cần biết **mình đang tin AS nào và trong ngữ cảnh nào**. Một lỗi phổ biến là nhận một opaque token bất kỳ rồi gửi tới endpoint do client tự chỉ định, hoặc chấp nhận `active: true` từ AS không phải bên phát hành có thẩm quyền cho API.

Ví dụ có hai API:

| API | Issuer tin cậy | Audience yêu cầu | Scope đọc |
|---|---|---|---|
| Orders API | `https://auth.example.com` | `https://api.example.com/orders` | `orders:read` |
| Billing API | `https://auth.example.com` | `https://api.example.com/billing` | `invoices:read` |

AS trả token dành cho Orders API:

```json
{
  "active": true,
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com"
}
```

Billing API **không được chấp nhận token đó** dù `active: true`: audience không đúng, scope không đủ. Nếu token thuộc tenant khác, RS cũng phải kiểm tra ràng buộc tenant và quyền trên dữ liệu.

### Cần thỏa thuận cách chọn AS

Với opaque token, RS không nên đoán issuer bằng cách giải mã token như JWT. Có thể sử dụng cấu hình AS cố định cho từng API/tenant, routing theo ngữ cảnh request đã được tin cậy hoặc cơ chế nhận diện an toàn do nền tảng xác định. Một token có prefix trông giống “tenant-A” không tự chứng minh nó được cấp bởi AS của tenant A.

**Không coi `client_id` là `audience`.** `client_id` là ứng dụng đã được cấp token; `aud` là tài nguyên được phép sử dụng token. Cùng một client có thể xin token cho những resource khác nhau.

## 10. Introspection không bảo đảm quyền được cập nhật theo thời gian thực

Một cách quản lý quyền là AS **ghi scope vào bản ghi token tại lúc phát hành**. Khi quyền của người dùng thay đổi, bản ghi đó có thể vẫn chứa scope cũ tới khi token bị thu hồi hoặc hết hạn. Introspection khi đó chỉ trả **metadata hiện có của token**, không nhất thiết tính lại mọi chính sách nghiệp vụ trong thời gian thực.

Ví dụ:

- 09:00: AS phát token có `reports:read`.
- 09:05: quản trị viên thu hồi quyền truy cập vào một báo cáo cụ thể của người dùng.
- 09:06: AS vẫn trả `active: true` và `reports:read` vì token chưa bị thu hồi và scope không đổi.
- 09:06: Reports API phải kiểm tra quyền trên **báo cáo cụ thể** theo dữ liệu ủy quyền hiện hành, rồi từ chối nếu user đã mất quyền.

Có thể thiết kế AS chủ động vô hiệu hóa token khi quyền thay đổi, hoặc cập nhật trạng thái/metadata của token theo hợp đồng. Nhưng hành vi đó là **chính sách triển khai**, không phải bảo đảm phổ quát của RFC 7662.

Điều tương tự áp dụng với **client credentials grant**: RS có thể xác minh `client_id` và scope của dịch vụ gọi, nhưng vẫn cần kiểm tra service principal có quyền thực hiện thao tác nghiệp vụ hiện tại không.

## 11. Giới hạn so với JWT access token xác minh cục bộ

Trong OAuth 2.0, **opaque** và **JWT** là lựa chọn liên quan tới cách biểu diễn và xác minh token. Introspection là một giao thức trạng thái; nó không bị giới hạn ở opaque token. JWT access token **cũng có thể introspect** nếu hệ thống hỗ trợ.

| Tiêu chí | Opaque + introspection | JWT access token xác minh cục bộ |
|---|---|---|
| Bằng chứng RS sử dụng | Kết quả AS trả và cache được phép | Chữ ký, khóa tin cậy, claim và chính sách tại RS |
| Phụ thuộc AS cho mỗi cache miss | **Có** | **Không nhất thiết**, nếu khóa và chính sách sẵn có |
| Thu hồi sớm | AS có thể phản ánh `active: false` khi RS kiểm tra lại; có trễ cache | Chữ ký hợp lệ không tự phản ánh thu hồi; cần kênh kiểm tra trạng thái khác |
| Độ trễ kiểm tra | Có thể có round trip mạng/kho trạng thái | Thường chủ yếu kiểm tra cục bộ |
| Metadata trong token | Không tự mô tả cho RS | JWT ký thường có payload đọc được, chưa mặc định mã hóa |
| Rủi ro bearer token bị lộ | Vẫn có | Vẫn có |
| Kiểm tra scope/audience/ACL | Vẫn thuộc RS | Vẫn thuộc RS |
| Khi AS không kết nối được | Cache miss có thể không xác minh được | RS có thể tiếp tục kiểm tra nếu khóa, token và chính sách đủ điều kiện |

**Chọn JWT không tự giải quyết thu hồi sớm.** Nếu buộc JWT phải gọi một dịch vụ trạng thái trên mỗi request, hệ thống có thể mang lại các phụ thuộc tương tự introspection. Ngược lại, chọn opaque nhưng cache dương rất lâu có thể khiến yêu cầu “thu hồi nhanh” không đạt.

Lựa chọn hợp lý phụ thuộc SLO thu hồi, thời gian hoạt động offline, tải API, mức lộ metadata, khả năng vận hành AS và mức rủi ro chấp nhận được.

## 12. Ví dụ xử lý đúng khi gặp các giới hạn

Giả sử một API SaaS quản lý chứng từ dùng opaque token. Đường truy cập cần:

- AS tin cậy `https://auth.example.com`.
- Audience `https://api.example.com/documents`.
- Scope `documents:read`.
- Principal có quyền xem chứng từ trong tenant của mình.
- Cache introspection dương tối đa **15 giây**, không vượt `exp`.
- Không cho phép dùng cache quá hạn khi AS lỗi.

Pseudocode:

```text
authorize_document_read(request, document_id):
    token = parse_bearer_token(request)
    if token missing or malformed:
        return HTTP_401

    context = trusted_as_and_tenant_context(request)

    try:
        info = introspection_cache.get_valid(token, context)
        if info is missing:
            info = introspect_with_authenticated_as(token, context)
            introspection_cache.put_if_allowed(
                token, context, info, ttl_not_beyond_exp=true
            )
    except ASUnavailableOrProtocolError:
        return HTTP_503_WITHOUT_PROTECTED_DATA

    if info.active is not boolean true:
        return HTTP_401_INVALID_TOKEN

    if not issuer_or_tenant_matches(info, context):
        return HTTP_401_INVALID_TOKEN

    if not audience_allows(info, "https://api.example.com/documents"):
        return HTTP_401_INVALID_TOKEN

    if not token_time_constraints_hold(info):
        return HTTP_401_INVALID_TOKEN

    if "documents:read" not in parse_exact_scope_set(info.scope):
        return HTTP_403_INSUFFICIENT_SCOPE

    principal = derive_principal_from_trusted_metadata(info)
    document = load_document(document_id)

    if not may_read_document(principal, document):
        return HTTP_403_OR_404_BY_POLICY

    return HTTP_200_WITH_DOCUMENT
```

**Lưu ý:** Đây là pseudocode để học, không phải mã hoàn thiện. Trong triển khai thật, parser phải xác minh schema metadata, xử lý đúng aud là chuỗi/mảng, tránh race trong cache, bảo đảm kiểm tra thời gian và chặn rò rỉ tài liệu khi người dùng thiếu quyền.

### Tình huống có vấn đề: API tự cho qua khi AS lỗi

Giả sử `POST /documents/export` là thao tác nhạy cảm. AS mất kết nối, RS không có cache còn hạn. Nếu RS “ưu tiên uptime” bằng cách coi token là hợp lệ, một bearer token đã bị thu hồi có thể tiếp tục được dùng. Phương án an toàn mặc định là **không thực hiện export**, trả lỗi phụ thuộc thích hợp và ghi metric giám sát.

### Tình huống có vấn đề: cùng cache giữa hai tenant

Một RS A introspect token `T` cho tenant X và cache `active: true`. RS B ở tenant Y sử dụng lại cache chỉ vì khóa là `T`. Nếu quyền xem token hoặc metadata phụ thuộc caller/tenant, RS B có thể tin nhầm trạng thái. Khóa cache cần đưa vào **ngữ cảnh AS/tenant/RS** hoặc có biện pháp bảo đảm cách chia sẻ cache là đúng theo chính sách.

## 13. Hướng giảm thiểu theo từng giới hạn

| Giới hạn | Biện pháp phù hợp | Điều phải đánh đổi |
|---|---|---|
| `active` không thay quyết định nghiệp vụ | RS kiểm tra audience, scope, ownership/ACL | Logic phân quyền phải được kiểm thử và cập nhật |
| Metadata tùy chọn | Hợp đồng AS–RS xác định trường bắt buộc, schema validation | Tương thích phiên bản/schema khi nâng cấp |
| Thu hồi không tức thì | TTL ngắn, invalidation tin cậy, kiểm tra lại thao tác nhạy cảm | Tăng tải AS hoặc phức tạp phân tán |
| Độ trễ mạng | Cache, connection pooling, đặt AS gần RS, single-flight | Cửa sổ trạng thái cũ và thêm hạ tầng |
| AS không khả dụng | HA, retry có giới hạn, breaker, fail closed và lỗi phù hợp | Ảnh hưởng availability khi cache miss |
| Token enumeration/lộ metadata | Xác thực/ủy quyền caller, giới hạn metadata, rate limit | Quản lý credential và quyền RS |
| Bearer token bị phát lại | TLS, bảo vệ lưu trữ, thời hạn hợp lý, mTLS/DPoP khi được hỗ trợ | Phức tạp xác minh proof/binding |
| Sai issuer/tenant/audience | Pin AS tin cậy, kiểm tra audience và ngữ cảnh cache | Cần cấu hình rõ cho đa tenant/đa RS |
| Quyền nghiệp vụ thay đổi độc lập | ACL/ABAC/RBAC ở RS với dữ liệu mới phù hợp | Phụ thuộc nguồn dữ liệu quyền và caching riêng |
| Tải introspection lớn | Capacity planning, kiểm soát cache miss, autoscale AS | Chi phí vận hành và tradeoff revocation freshness |

## 14. Kiểm thử giới hạn introspection trước khi vận hành

Các bài test nên đo hành vi **end-to-end** từ client đến RS, qua AS, cache, chính sách nghiệp vụ. Chỉ unit test một response `active: true` không đủ.

| Test case | Kết quả cần đạt |
|---|---|
| Token còn active, đúng aud/scope/ACL | RS cho phép |
| Token còn active, sai audience | RS từ chối |
| Token còn active, thiếu scope | RS từ chối |
| Token còn active, khác tenant hoặc không sở hữu dữ liệu | RS từ chối |
| `active: false` | RS từ chối token, không tiết lộ lý do nội bộ |
| Response thiếu `active` | RS không cấp quyền |
| `active` là chuỗi `"true"` hoặc số `1` | RS không ép kiểu để chấp nhận |
| Response thiếu metadata bắt buộc | RS không tự đoán quyền |
| AS trả HTTP 401 vì RS sai secret | Không biến thành token hợp lệ; ghi lỗi xác thực phụ thuộc |
| AS timeout, cache miss | Fail closed và trả lỗi dịch vụ phù hợp |
| AS timeout, cache dương còn hạn | Theo chính sách cache, vẫn kiểm tra mọi lớp quyền |
| AS timeout, cache dương hết hạn | Không tự dùng stale nếu chính sách không cho phép |
| Thu hồi trong khi cache dương còn hạn | Đo chính xác thời gian RS ngừng chấp nhận |
| Token hết `exp` nhưng cache TTL còn | RS không chấp nhận token |
| AS nhiều vùng, replication chậm | Đo thêm độ trễ thu hồi của AS, không chỉ TTL RS |
| Dùng cùng token ở Orders và Billing API | Mỗi RS kiểm tra audience/scope riêng |
| Bên gọi introspection không có quyền | Không tiết lộ token metadata trái phép |
| Gửi hàng loạt token ngẫu nhiên | Rate-limit, bảo vệ AS và RS trước quá tải |
| Bearer token bị sao chép | Xác nhận giới hạn bearer; nếu dùng sender constraint phải kiểm tra proof |
| Đổi quyền trên bản ghi khi token vẫn active | RS cập nhật quyết định nghiệp vụ theo nguồn tin cậy |

### Metrics cần có

Nên theo dõi **introspection RPS**, p50/p95/p99 latency, tỷ lệ timeout/5xx, lỗi xác thực caller, tỷ lệ `active: false`, cache hit/miss, mức độ dùng stale, replication lag, thời gian phát hiện thu hồi, rate-limit, số quyết định thiếu scope/sai audience và tỷ lệ thất bại nghiệp vụ.

Không ghi **raw bearer token**, credential introspection hoặc toàn bộ response nhạy cảm vào log/metric label. Nếu cần liên kết sự kiện giữa AS và RS, dùng correlation ID hoặc fingerprint được tạo an toàn và chỉ cho người được ủy quyền truy cập.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** RS introspect token, nhận HTTP 200 và `{"active": true}`, nhưng API bắt buộc `orders:read` và ràng buộc audience. RS có thể cho phép không?

**Đáp án:** Không tự cho phép. RFC 7662 có thể trả `active` nhưng không có metadata tùy chọn. Nếu không có bằng chứng scope/audience đáng tin cậy theo hợp đồng, RS thiếu cơ sở để cấp quyền.

**Câu 2.** Token bị thu hồi lúc 10:00:05; RS cache `active: true` từ 10:00:00 trong 60 giây. Hệ thống có thể tuyên bố “thu hồi trong tối đa 5 giây” không?

**Đáp án:** Không, trừ khi có cơ chế invalidation hoặc kiểm tra lại được chứng minh hoạt động trong giới hạn ấy. Cache TTL có thể làm RS nhận token bị thu hồi tới gần 10:01:00.

**Câu 3.** AS lỗi 503, token chưa từng được RS introspect. RS có được chấp nhận token để giữ uptime không?

**Đáp án:** Không có bằng chứng trạng thái đáng tin cậy. Mặc định **fail closed** và trả lỗi dịch vụ phù hợp; HTTP 503 không chứng minh token hợp lệ hoặc không hợp lệ.

**Câu 4.** Token đang active có `orders:read` nhưng user cố xem đơn hàng người khác. Đây có phải thiếu sót của introspection không?

**Đáp án:** Introspection không có nhiệm vụ thay kiểm tra quyền theo bản ghi. RS phải áp dụng ownership/tenant/ACL và từ chối.

**Câu 5.** Token bearer bị đánh cắp, kẻ tấn công gọi API trước khi token bị thu hồi. Introspection có tự biết request đến từ kẻ đánh cắp không?

**Đáp án:** Không. Introspection kiểm tra trạng thái token. Để ràng buộc người gửi phải có cơ chế như sender-constrained token và kiểm tra proof thích hợp.

**Câu 6.** Hai RS dùng chung AS, token dành cho Orders API. Billing API nhận `active: true` qua introspection. Billing API có được đọc hóa đơn không?

**Đáp án:** Không. Billing API phải kiểm tra audience dành cho mình, scope phù hợp và chính sách quyền trên dữ liệu.

**Câu 7.** AS ghi lệnh thu hồi vào database nhưng một read replica trả trạng thái cũ thêm 20 giây. RS không cache introspection. Token có thể vẫn được chấp nhận không?

**Đáp án:** Có thể, nếu introspection đọc từ replica chậm đồng bộ và trả `active: true`. Không dùng cache tại RS không tự loại bỏ giới hạn **độ mới của nguồn AS**.

## Ghi nhớ

**Introspection là một công cụ xác minh trạng thái token rất hữu ích nhưng có giới hạn rõ ràng**: `active: true` không phải quyết định phân quyền; metadata không bảo đảm luôn đầy đủ; kết quả chỉ phản ánh trạng thái tại thời điểm kiểm tra; cache và replication tạo độ trễ thu hồi; AS lỗi làm RS có thể không xác minh được; bearer token bị đánh cắp vẫn có thể bị phát lại.

Một thiết kế an toàn cần kết hợp **hợp đồng AS–RS rõ ràng, xác thực/ủy quyền endpoint, kiểm tra issuer/tenant/audience/scope, quyền nghiệp vụ, TTL cache, đo thời gian phát hiện thu hồi và fail closed khi không có bằng chứng hợp lệ**. JWT xác minh cục bộ có các đánh đổi khác, nhưng cũng không thay thế kiểm tra quyền trên tài nguyên hoặc giải quyết thu hồi sớm một cách tự động.

**Tài liệu nền tảng:** [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068); [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707); [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449); [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705).
