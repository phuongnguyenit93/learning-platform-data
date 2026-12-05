# Rate limit validation: giới hạn tần suất xác minh opaque token và chống lạm dụng

Trong chương **Replay protection** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học **Rate limit validation** tập trung vào việc **giới hạn tần suất các yêu cầu xác minh và sử dụng access token** trong hệ thống OAuth 2.0. Đây là một biện pháp bảo vệ **Resource Server (RS)**, **Authorization Server (AS)** và **introspection endpoint** khỏi quét token, yêu cầu lặp quá mức, cạn kiệt tài nguyên hoặc lỗi lan truyền giữa các dịch vụ.

Bối cảnh là **opaque access token**: client nhận một chuỗi credential từ AS, trình bày token tại RS; RS thường gọi **RFC 7662 Token Introspection** để biết token có `active` hay không, sau đó kiểm tra **issuer, audience, scope, thời hạn, thu hồi và quyền đối với tài nguyên**. Rate limiting phải bảo vệ đường xác minh này **mà không làm sai kết luận bảo mật**.

**Điểm quan trọng nhất:** Rate limiting **không đồng nghĩa** với cơ chế chống replay tuyệt đối. Với **Bearer access token**, việc cùng một token được dùng cho nhiều API request hợp lệ là bình thường. Rate limit chỉ hạn chế **mức độ và tốc độ sử dụng**; nó không tự chứng minh người gửi đang sở hữu khóa riêng hoặc ngăn kẻ đánh cắp token sử dụng ở tần suất nhỏ. Các cơ chế như **mTLS certificate-bound token** hoặc **DPoP** mới cung cấp một số bảo đảm *sender-constraining/proof-of-possession* theo profile tương ứng.

**Sau bài học, bạn có thể:**

1. Xác định nơi cần giới hạn tần suất: gateway, RS, AS introspection và các API xác thực liên quan.
2. Phân biệt **request rate limit**, **token validation rate limit**, **concurrency limit**, **replay detection** và **object-level authorization**.
3. Chọn khóa quota theo danh tính đã xác minh mà không dùng raw bearer token hoặc tin dữ liệu client tự khai.
4. Thiết kế token bucket, burst budget, quota nhiều tầng và giới hạn chi phí của introspection.
5. Xử lý `429 Too Many Requests`, `Retry-After`, `401 invalid_token`, `403 insufficient_scope` và `503` đúng ngữ cảnh.
6. Dùng cache introspection/single-flight để giảm tải mà vẫn tôn trọng `exp` và revocation.
7. Hiểu vì sao DPoP `jti` replay cache, mTLS sender binding và idempotency có mục tiêu khác với rate limiting.
8. Định nghĩa kiểm thử, monitoring, runbook và điều kiện rollout để không làm hỏng luồng OAuth hợp lệ.

## 1. Vấn đề: xác minh token cũng tiêu tốn tài nguyên

Giả sử **Orders API** dùng opaque access token. Mỗi request chưa có dữ liệu cache có thể khiến RS gọi AS:

```text
Client -- Bearer token --> Orders API
Orders API -- POST /introspect --> Authorization Server
Authorization Server -- lookup --> Token/Grant Store
Authorization Server -- active, aud, scope, exp --> Orders API
Orders API -- authorization --> Business handler
```

Một kẻ tấn công có thể gửi hàng nghìn token ngẫu nhiên trong mỗi giây:

```http
GET /v1/orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer <TOKEN_KHONG_HOP_LE_1>
```

Mỗi giá trị token khác nhau có thể tạo một lần cache miss. Nếu RS không giới hạn tốc độ và AS introspection phải thực hiện tra cứu storage tốn kém, một lượng traffic giả có thể làm ảnh hưởng tới cả **client hợp lệ** đang cần xác minh token.

Ngoài ra, một client có token hợp lệ nhưng bị lỗi retry cũng có thể gửi hàng chục nghìn request vào cùng một route, làm cạn pool kết nối hoặc làm tăng độ trễ.

**Rate limit validation** trong bài này bao gồm hai lớp quan trọng:

- **Giới hạn lượng request cần xác minh token:** chống quá tải ở RS và bảo vệ ngân sách gọi introspection.
- **Giới hạn lượng introspection mà từng caller được phép yêu cầu:** bảo vệ AS và token store, kể cả khi RS/client gặp lỗi hoặc bị lạm dụng.

### Kịch bản tại thời điểm quá tải

```mermaid
sequenceDiagram
    autonumber
    participant A as Attacker / Client lỗi
    participant G as API Gateway
    participant RS as Orders API
    participant AS as Authorization Server
    participant DB as Token Store

    loop Nhiều request với token khác nhau
        A->>G: Bearer token ngẫu nhiên
        G->>G: Coarse pre-auth rate limit
        alt Vượt ngân sách edge
            G-->>A: 429 hoặc drop theo policy
        else Được qua gateway
            G->>RS: Chuyển request
            RS->>RS: Quota chi phí xác minh
            alt Vượt validation budget
                RS-->>A: 429 / từ chối theo policy
            else Còn ngân sách
                RS->>AS: POST /introspect
                AS->>AS: Xác thực RS và kiểm tra quota caller
                AS->>DB: Tra token state khi được phép
                DB-->>AS: Token không hoạt động
                AS-->>RS: active=false
                RS-->>A: 401 invalid_token
            end
        end
    end
```

Sơ đồ chỉ minh họa logic; trong production cần có *caller identity*, budget nhiều tầng, thời gian chờ, concurrency limit và cơ chế chống làm lộ thông tin qua lỗi.

## 2. Hiểu đúng “replay” trước khi giới hạn tần suất

Từ **replay** dễ bị dùng sai trong hệ thống Bearer.

**Replay attack** là tình huống attacker dùng lại một credential hoặc proof đã quan sát được để thực hiện hành động trái phép. Nhưng với một **bearer access token**, nhiều lần trình bày **cùng token** là cách OAuth client thường hoạt động; không thể coi tất cả lần lặp là tấn công.

Ví dụ hợp lệ:

```text
10:00  Inventory Worker dùng token T gọi GET /reports/1
10:01  Worker vẫn dùng T gọi GET /reports/2
10:02  Worker vẫn dùng T gọi GET /reports/3
```

Token `T` có thể sống 15 phút. AS và RS không thể chỉ đếm lần xuất hiện của `T` rồi coi lần thứ hai là replay độc hại.

### 2.1. Năm khái niệm khác nhau

| Khái niệm | Mục tiêu | Cách làm tiêu biểu | Giới hạn |
| --- | --- | --- | --- |
| **Rate limiting** | Hạn chế số request/đơn vị thời gian | Token bucket, quota per client/route | Không chứng minh ai sở hữu token |
| **Concurrency limiting** | Hạn chế số request đang chạy cùng lúc | Semaphore, queue có giới hạn | Không trực tiếp hạn chế tổng request dài hạn |
| **Replay detection** | Nhận diện việc dùng lại *proof* không được phép tái sử dụng | DPoP `jti` cache và kiểm tra thời gian theo RFC 9449 | Cần khóa và phạm vi replay cache đúng |
| **Sender constraint** | Buộc người dùng token chứng minh quyền sở hữu khóa/chứng chỉ | DPoP hoặc mTLS-bound token | Không tự thay thế scope/audience |
| **Idempotency** | Ngăn cùng thao tác nghiệp vụ bị thực thi hai lần | Idempotency key + business state | Không thay thế xác minh OAuth token |

**Giới hạn 100 request/phút không bảo đảm chống replay:** attacker có một token bị lộ vẫn có thể gửi 1 request/phút và gây thiệt hại trong phạm vi quyền của token.

### 2.2. Rate limit đặc biệt có ích trước tấn công nào?

- **Token spraying/guessing:** thử nhiều chuỗi access token không hợp lệ; dù opaque token đủ entropy khó brute force, tải xác minh vẫn là rủi ro DoS.
- **Validation amplification:** mỗi HTTP request ngoài Internet tạo một introspection request và nhiều truy vấn storage nội bộ.
- **Retry storm:** nhiều client/instance cùng retry khi AS chậm.
- **Hot token abuse:** token hợp lệ bị script dùng ở tốc độ bất thường.
- **Quota exhaustion:** một client chiếm toàn bộ công suất AS, khiến các RS khác không xác minh được token.
- **Scraping/resource exhaustion:** token đủ scope đọc nhưng API bị gọi quá thường xuyên.

### 2.3. Rate limit không giải quyết điều gì?

- Token Bearer bị lộ và dùng **dưới ngưỡng quota**.
- Sai audience hoặc thiếu kiểm tra object/tenant policy.
- Token đã revoked nhưng RS vẫn dùng cache active quá hạn.
- DPoP proof bị dùng lại nếu hệ thống không lưu/kiểm tra `jti`.
- Thao tác thanh toán bị xử lý lặp nếu API thiếu idempotency contract.
- Attacker phân tán qua nhiều IP/identity nếu chính sách chỉ giới hạn từng IP.

Rate limit là **phòng thủ nhiều lớp**, không phải sự thay thế cho xác minh và phân quyền.

## 3. Xác định rõ các điểm áp dụng rate limit

Trong hệ thống OAuth opaque token, không có một bộ đếm quota nào bảo vệ được tất cả đường đi.

```mermaid
flowchart TD
    C["OAuth Client"] --> E["Edge / CDN / WAF"]
    E --> GW["API Gateway"]
    GW --> RS["Resource Server"]
    RS --> AC[("RS introspection cache")]
    RS -->|"Introspection cache miss"| AS["AS introspection endpoint"]
    AS --> Q["Quota theo caller RS đã xác thực"]
    Q --> ST[("Token / Grant State")]
    AS --> TOK["AS token endpoint"]
    AS --> REV["AS revocation endpoint"]
    E -.-> PRE["Pre-auth network budget"]
    RS -.-> POST["Post-auth client/route budget"]
    AS -.-> AUTH["AS caller authentication + fair share"]
```

**Chú ý:** sơ đồ thể hiện các vùng kiểm soát; token endpoint và revocation endpoint là các điểm vào AS riêng, không phải đích gọi mặc định của mỗi introspection request.

### Ma trận chính sách

| Lớp | Bảo vệ cái gì? | Khóa quota đáng cân nhắc | Điều cần tránh |
| --- | --- | --- | --- |
| **Edge trước xác thực** | Chặn burst thô, bot, IP gây tải | Network/source đã được proxy tin cậy xác định, route, zone | Coi IP là user identity hoặc tin `X-Forwarded-For` public |
| **RS trước introspection** | Bảo vệ pool/gọi AS trước token bất kỳ | Service/route, verified upstream identity, network reputation | Dùng `client_id` do attacker tự khai |
| **RS sau introspection** | Giới hạn request của client hợp lệ | Issuer + `client_id`/subject/tenant đã xác minh, endpoint, cost | Log raw token hoặc bỏ qua scope/audience |
| **AS introspection** | Bảo vệ lookup store và chia sẻ công bằng | `client_id` của RS caller đã xác thực, instance tier, quota global | Tin `token_type_hint` làm danh tính caller |
| **AS token endpoint** | Bảo vệ việc cấp token | Client đã xác thực, grant, preauth network | Nhầm token issuance quota với API validation quota |
| **AS revocation endpoint** | Bảo vệ thao tác ghi revoked | Caller đã xác thực, source, request cost | Chặn quyền xử lý sự cố vì quota thiết kế thiếu emergency path |
| **RS business handler** | Bảo vệ DB/downstream API | Verified client/tenant, route, business cost | Cho request vào transaction trước khi kiểm tra quota |

Một hệ thống có thể gộp một số điểm nếu kiến trúc đơn giản. Vấn đề là **không chỉ giới hạn ở RS rồi mặc định AS đã an toàn**, vì AS có thể phục vụ nhiều RS và endpoints khác.

## 4. Trình tự rate limit và xác minh token

Có hai loại giới hạn cần đặt ở **hai phía của ranh giới xác thực**.

### 4.1. Pre-auth limit: chưa biết client là ai

Trước introspection, token chưa được xác minh. Attacker có thể tự tạo:

```http
X-Client-ID: premium-tenant
X-Forwarded-For: 203.0.113.8
Authorization: Bearer <RANDOM_TOKEN>
```

Không thể dùng `X-Client-ID` hoặc giá trị claims chưa xác minh để quyết định attacker thuộc gói premium. Tương tự, chỉ tin `X-Forwarded-For` khi header được **proxy đáng tin** thiết lập theo chính sách.

Bộ giới hạn trước xác thực có thể dựa trên:

- Nguồn mạng được gateway xác định hoặc authenticated connection context.
- Tenant/route của **listener** đã được cấu hình, không phải giá trị user tự khai.
- Global budget cho số yêu cầu chưa xác minh.
- Chỉ số số request đang chờ introspection để giảm overload.
- Threat signal từ WAF đã được kiểm chứng.

**Không dùng raw bearer token làm quota key trước xác thực.** Attacker chỉ cần đổi mỗi token là có thể tạo vô số bucket và gây bùng nổ bộ nhớ.

### 4.2. Post-auth limit: có danh tính được AS khẳng định

Sau khi introspection trả `active:true` và metadata đã vượt qua các kiểm tra issuer, audience, scope thích hợp, RS có thể dùng:

- `issuer_id + client_id`.
- `issuer_id + subject_id` nếu là user-flow và có hợp đồng subject.
- `tenant_id` đã xác minh bởi policy của ứng dụng.
- `route policy group` và **cost class**.
- Tập quota chung cho một client trên nhiều token, tránh tăng quota bằng cách xin liên tục token mới.

**Đừng chỉ rate limit theo access token ID khi mong muốn giới hạn một client.** Client có thể lấy nhiều token hợp lệ và nhận nhiều bucket, làm quota bị vượt theo tổng lưu lượng.

### 4.3. Sau khi rate limit vẫn phải phân quyền

Một token nằm trong quota **không có nghĩa request được cấp quyền**. RS vẫn phải kiểm tra:

1. `active=true` từ AS tin cậy.
2. Issuer và audience đúng API.
3. Scope đủ cho route.
4. Thời hạn và trạng thái thu hồi theo bằng chứng còn hiệu lực.
5. Sender binding mTLS/DPoP nếu token profile yêu cầu.
6. Quyền của principal với **object/tenant cụ thể**.

Nếu giới hạn traffic được kiểm tra sớm để tiết kiệm tải, việc từ chối sớm là hành vi **hạn chế truy cập**; nó không tạo đường đi bỏ qua authentication.

## 5. Hai ngân sách không nên gộp: API quota và validation budget

**API quota** đếm yêu cầu nghiệp vụ đối với Orders API. **Validation budget** đếm những hoạt động có chi phí xác minh, đặc biệt là cache miss gây introspection.

Ví dụ cùng một token `T` gọi Orders API 100 lần:

```text
100 HTTP request tới Orders API
   1 introspection miss cho T (cache còn hạn)
  99 introspection cache hits

API quota cost:                100 request (hoặc tính theo business cost)
AS introspection quota cost:    1 request
```

Nếu giới hạn RS 100 RPS nhưng introspection cache hit thấp do token ngẫu nhiên, gần như mỗi request sẽ gọi AS. Ngược lại, client hợp lệ có cache hit cao không nhất thiết làm AS quá tải dù API traffic tăng.

### 5.1. Vì sao cần hai quota?

- Giới hạn **API traffic** bảo vệ business database, CPU và downstream.
- Giới hạn **introspection traffic** bảo vệ AS, token lookup DB và các client khác.
- Giới hạn **concurrency** bảo vệ pool kết nối và bộ nhớ trong lúc AS response chậm.
- Giới hạn theo **client/tenant** tạo tính công bằng khi nhiều workload dùng chung RS.

Một thiết kế chỉ có số request/giây chung có thể quá thô: một API đọc báo cáo nặng 10 giây khác hoàn toàn một `GET /health` hoặc cache hit đơn giản.

### 5.2. Weighted cost

Có thể gán chi phí cho hoạt động:

| Hoạt động | Cost minh họa | Lý do |
| --- | ---: | --- |
| Check introspection cache hit | 0–1 | Chi phí thấp |
| AS introspection cache miss | 1 | Gọi AS và state lookup |
| Token lookup cần kiểm tra grant/policy phức tạp | 2–3 | Chi phí DB/remote policy cao |
| API GET nhẹ sau auth | 1 | Bảo vệ throughput |
| Báo cáo xuất dữ liệu lớn | 5–10 | Bảo vệ CPU/DB/downstream |

**Các số trên chỉ là ví dụ thiết kế**; cần đo CPU, latency, memory, queue và SLO thực tế. Weighted quota không thay thế concurrency limit; một request cost lớn vẫn có thể chiếm tài nguyên trong thời gian dài.

## 6. Các thuật toán giới hạn tần suất thường dùng

### 6.1. Fixed window

Đếm số request trong các cửa sổ thời gian cố định:

```text
Cho phép tối đa 100 request / 60 giây.
Cửa sổ 12:00:00–12:00:59: đếm tối đa 100.
Sang 12:01:00: reset hoặc dùng key cửa sổ mới.
```

Ưu điểm: dễ hiểu, triển khai và quan sát. Nhược điểm: **burst tại ranh giới**; client có thể gửi gần 200 request trong vài giây giao nhau giữa hai cửa sổ mà không vượt 100 mỗi cửa sổ.

### 6.2. Sliding window

Tính số request trong khoảng thời gian **trượt** hoặc dùng một phép xấp xỉ hai cửa sổ. Fairness tốt hơn fixed window trong nhiều workload; đổi lại chi phí state/time lớn hơn hoặc có sai số xấp xỉ.

### 6.3. Token bucket

Có dung lượng `B` (burst capacity) và tốc độ nạp lại `r` token/giây. Mỗi request tiêu thụ một lượng token tương ứng cost.

```text
available = min(B, previous_available + elapsed_seconds * r)

if available >= request_cost:
    available = available - request_cost
    allow
else:
    reject_or_queue
```

Ưu điểm: cho phép burst ngắn nhưng kiểm soát tốc độ trung bình. Phù hợp với introspection và API có traffic không đều.

### 6.4. Leaky bucket/queue có giới hạn

Điều tiết request ra với tốc độ tương đối đều, có thể hữu ích khi downstream nhạy với burst. Tuy nhiên, **queue quá dài** có thể tăng latency, giữ request có bearer token quá lâu và tạo timeout ở client. Cần giới hạn queue length và max wait.

### 6.5. Concurrency limit

Chặn số introspection request **đang chạy**:

```text
max_inflight_introspection = 80   # ví dụ minh họa

Khi số request đang chạy đạt 80:
    không tạo thêm 1.000 lời gọi AS mới.
    phản hồi/queue có giới hạn theo policy.
```

Concurency limit giải quyết tải đồng thời, không phải tổng request mỗi phút. Một service bảo mật tốt thường cần **rate budget và concurrency budget** cùng lúc.

## 7. Chọn khóa quota: danh tính tin cậy và cardinality

Một bộ đếm chỉ có ý nghĩa nếu khóa quota thực sự biểu thị đối tượng cần giới hạn.

### 7.1. Không dùng token chưa xác minh làm principal

Ví dụ nguy hiểm:

```typescript
// SAI: attacker tự thay đổi token => vô hạn bucket.
const quotaKey = request.headers.authorization;
```

Nó gây:

- Bucket/state cardinality không bị giới hạn.
- Token leak nếu key xuất hiện ở Redis monitoring và log.
- Bypass quota bằng cách đổi chuỗi credential mỗi request.
- Khó gộp lưu lượng của một client có nhiều token.

### 7.2. Sau khi xác minh, dùng principal ổn định

Ví dụ:

```text
api_quota_key =
    trusted_issuer_id + ":" +
    validated_client_id + ":" +
    resource_server_id + ":" +
    route_policy_group
```

`validated_client_id` phải đến từ **AS introspection response đáng tin cậy** và được RS kiểm tra theo schema/hợp đồng. Không lấy `client_id` từ query, token prefix, user-agent hoặc JWT chưa xác minh.

Tùy nghiệp vụ, có thể chia thêm quota theo **tenant có quyền** hoặc người dùng đã xác thực. Các trường đó có thể là dữ liệu cá nhân, nên cần quyền truy cập và retention thích hợp.

### 7.3. Khi cần tương quan theo token

Một số trường hợp cache/single-flight cần khóa phân biệt **từng token**. Có thể dùng:

```text
token_fingerprint =
    HMAC_SHA256(secret_for_cache_keys, raw_access_token)

introspection_cache_key =
    trusted_issuer_id + ":" +
    resource_server_id + ":" +
    validation_policy_version + ":" +
    hex(token_fingerprint)
```

Điều kiện:

- Secret HMAC được bảo vệ, tách theo purpose.
- Raw bearer token **không** xuất hiện trong log/key/metric.
- Cache key không tiết lộ issuer nhạy cảm hoặc danh tính user vượt yêu cầu.
- Có giới hạn số entry, kích thước key, TTL và eviction.
- Không dùng **mỗi fingerprint** làm metric label; cardinality rất lớn.
- Không chỉ dùng fingerprint để rate limit lượng token ngẫu nhiên, vì mỗi token là một key mới.

**Fingerprint dùng cho cache/dedup không tự trở thành danh tính tin cậy để cấp quota cho người dùng.**

### 7.4. IP address chỉ là tín hiệu thô

Nhiều người dùng có thể dùng chung IP NAT, còn attacker có thể sở hữu botnet hoặc dùng proxy. IP-based throttling hữu ích **trước xác thực**, nhưng nếu chỉ giới hạn IP có thể vừa làm sai fairness vừa dễ bị phân tán.

Nếu traffic qua nhiều reverse proxies, chỉ tin source-IP metadata được một **trusted ingress** xác nhận. Không đọc header `X-Forwarded-For` bất kỳ do client public tự đặt.

## 8. Bảo vệ endpoint introspection tại Authorization Server

Theo **RFC 7662**, RS hoặc caller được phép gửi token đến introspection endpoint của AS để biết trạng thái.

Ví dụ:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_OPAQUE_TOKEN>&token_type_hint=access_token
```

**Có hai loại dữ liệu nhạy cảm** trong request: token cần xác minh và credential để RS tự xác thực với AS. Không log cả hai.

### 8.1. Xác thực và ủy quyền caller trước truy vấn tốn kém

AS nên:

1. Kiểm tra TLS, request method/content type và kích thước request theo chính sách.
2. Xác thực introspection caller bằng cơ chế đã đăng ký: client secret, private key assertion hoặc mTLS.
3. Kiểm tra caller được phép introspect token thuộc resource/issuer/tenant nào.
4. Đánh giá **quota theo caller đã xác thực** cùng budget chung.
5. Chỉ sau đó thực hiện token lookup, grant/policy checks và tạo response.
6. Trả metadata tối thiểu caller được phép biết.

Bước xác thực caller cũng có chi phí; do đó **coarse pre-auth rate limit** vẫn cần thiết để chặn lũ request không có credential trước khi AS thực hiện xác minh mTLS/JWT assertion tốn kém.

### 8.2. Không dùng `token_type_hint` làm khóa quota

`token_type_hint=access_token` là **gợi ý loại credential**, không phải danh tính caller. Nó do người gọi đưa vào và không chứng minh token hợp lệ.

Tương tự, token có vẻ dài 43 ký tự hoặc mang prefix nội bộ không thể được xem là credential hợp lệ trước khi AS tra cứu có thẩm quyền.

### 8.3. Fair-share giữa nhiều RS

Giả sử AS phục vụ:

- Orders API: khoảng 400 introspection/s thông thường.
- Billing API: khoảng 120 introspection/s.
- Reports API: khoảng 80 introspection/s.

Nếu Orders API bị lỗi retry, nó có thể gửi 10.000 introspection/s và chiếm hết pool AS. Chỉ dùng global limit 2.000/s có thể khiến Billing/Reports mất khả năng xác minh token.

**Một thiết kế công bằng** có thể dành **quota tối thiểu/công suất** cho từng RS tin cậy và có global budget chung. Các giá trị cần điều chỉnh theo workload và capacity thực tế, không coi con số trên là chuẩn RFC.

### 8.4. Không dùng rate limit thành token oracle

AS cần hạn chế tình huống response/timing cho phép bên không được ủy quyền suy ra token có tồn tại hay không. Rate limit response nên dựa chủ yếu trên **caller/source/budget đáng tin cậy**, không tạo thông báo chi tiết khác nhau cho token thật và token rác khi chưa xác minh.

**Rate limiting không thay thế yêu cầu bảo mật RFC 7662** về caller authentication, giới hạn metadata và `active`.

## 9. Resource Server: lọc request mà không quá tải AS

Ở RS có ba quyết định khác nhau:

1. Có nên **xử lý request ở pre-auth layer** hay đã vượt traffic/burst budget?
2. Có đủ **bằng chứng token hợp lệ** để xây principal hay không?
3. Principal này còn nằm trong **API/business quota** và đủ quyền dữ liệu không?

### Một luồng đề xuất

```mermaid
flowchart TD
    A["API request + opaque bearer token"] --> B{"Coarse edge / pre-auth budget?"}
    B -->|Vượt| Z["429 / hạn chế theo policy"]
    B -->|Còn| C{"Header hợp lệ, token có kích thước hợp lý?"}
    C -->|Không| U["401 invalid_token hoặc invalid_request"]
    C -->|Có| D{"Introspection cache còn hạn?"}
    D -->|Có| F["Metadata đã xác minh"]
    D -->|Không| E{"Validation cost và inflight budget?"}
    E -->|Vượt| Z
    E -->|Còn| G["Gọi AS introspection đã cấu hình"]
    G --> H{"Kết quả protocol đáng tin?"}
    H -->|Không| X["503 / không cấp quyền"]
    H -->|Có| F
    F --> I{"active=true, issuer/aud/scope đúng?"}
    I -->|Không| U
    I -->|Có| J{"Sender proof phù hợp nếu cần?"}
    J -->|Không| U
    J -->|Có| K{"Post-auth API quota?"}
    K -->|Vượt| Z
    K -->|Còn| L{"Object/tenant authorization?"}
    L -->|Không| V["403 hoặc 404 theo policy"]
    L -->|Có| M["Business handler"]
```

**Giới hạn trước xác thực có thể chặn cả token hợp lệ** do hệ thống chưa xác minh identity. Vì vậy cần cấu hình theo năng lực, phân chia công suất và thử nghiệm false positive; không nên đặt quota quá chặt rồi tưởng là tăng bảo mật.

### Đặc biệt: cache không phải quyền truy cập vĩnh viễn

Introspection cache lưu **bản chụp trạng thái**. Một cache hit hợp lệ phải:

- Thuộc issuer/RS/policy đúng ngữ cảnh.
- Chưa quá TTL và chưa vượt `exp` nếu AS trả `exp`.
- Giữ đủ metadata để đánh giá audience, scope, token type và sender binding.
- Không bỏ qua bước xác minh proof DPoP/mTLS cho **request hiện tại** nếu profile yêu cầu.
- Không coi cache hit làm lý do bỏ **API rate limit** hoặc object authorization.

## 10. Khi RS không có đủ ngân sách introspection

Một lỗi thiết kế phổ biến là **fail open**:

```text
Introspection budget exhausted
    => Bỏ qua token validation
    => Cho request vào business handler
```

Đây là **sai nghiêm trọng**. Không đủ capacity xác minh không đồng nghĩa token đã active.

Những phương án hợp lý:

- Nếu có introspection cache **còn hạn**, dùng bằng chứng đó theo policy.
- Nếu request có thể chờ, queue rất ngắn và có giới hạn, bảo đảm timeout/TTL phù hợp.
- Nếu vượt budget, từ chối request mới với `429` hoặc lỗi load-shedding được hợp đồng cho phép.
- Nếu AS/storage thực sự unavailable, trả lỗi tạm thời như `503` và không cấp quyền.
- Ưu tiên giữ nguồn lực cho RS và route quan trọng theo mô hình fairness đã định nghĩa.
- Scale AS và state store/điều chỉnh caching theo số đo, không hạ thấp xác thực.

### 429 khác với 401 như thế nào?

`401 invalid_token` thường được dùng khi bearer credential không hợp lệ/đã hết hạn/đã thu hồi theo bằng chứng.

`429 Too Many Requests` dùng khi giới hạn tần suất đang chặn request **trước hoặc sau xác thực**. Nó không tự nói token có hợp lệ hay không.

Nếu request bị từ chối vì quota **trước khi xác minh token**, RS không được ghi nhận nó là `inactive_token` trong audit. Chỉ biết rằng request bị **throttled**.

## 11. HTTP 429, `Retry-After` và các lỗi liên quan

**RFC 6585** định nghĩa mã `429 Too Many Requests`. Máy chủ có thể trả `Retry-After` để hướng dẫn client thời điểm thử lại; cú pháp header được mô tả trong **RFC 9110**.

Ví dụ API rate limit:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 5
Cache-Control: no-store

{
  "error": "rate_limited",
  "message": "Request rate exceeded"
}
```

`Retry-After: 5` là đề nghị client đợi ít nhất 5 giây trước khi thử lại theo chính sách; header có thể dùng số giây hoặc HTTP-date, tùy triển khai.

**Không cần trả raw access token, client secret, user identity hoặc token lookup ID** để giải thích rate limit.

### Bảng phân biệt

| Tình huống | Mã HTTP minh họa | Ý nghĩa |
| --- | --- | --- |
| Bearer token thiếu/sai/đã hết hạn theo kiểm tra | **401** + `invalid_token` khi phù hợp | Không có credential hợp lệ cho API |
| Token hoạt động nhưng thiếu scope | **403** + `insufficient_scope` | Credential hợp lệ nhưng thiếu quyền thao tác |
| Vượt quota request/validation | **429** | Đang bị giới hạn tốc độ; token có thể chưa được kiểm tra |
| Introspection AS trả 429 cho RS | **429** tại giao diện AS–RS | AS đang throttling caller; RS chưa có kết luận token |
| AS introspection timeout/5xx, không có cache hợp lệ | **503** tại RS theo hợp đồng | Không thể xác minh; không cấp quyền |
| RS business handler bị lỗi | **5xx** tùy tình huống | Không tự là lỗi token |

**Không sao chép máy móc HTTP 429 của AS thành phản hồi OAuth `active:false`.** Introspection response hợp lệ theo RFC 7662 có trường `active`; lỗi rate limit/outage thuộc lớp transport/endpoint, không phải kết luận trạng thái token.

### Client nên xử lý 429

- Tuân thủ `Retry-After` nếu có, kèm backoff/jitter hợp lý.
- Đặt số lần retry có giới hạn; không tạo vòng lặp retry liên tục.
- Phân biệt `429` với `401`: rate limit không nhất thiết cần xin token mới.
- Không tạo nhiều token mới để né quota theo client/tenant.
- Không retry mù quáng thao tác không idempotent; kiểm tra trạng thái và idempotency contract.

## 12. Tính toán công suất introspection trước khi đặt quota

Giả sử Reports API nhận **4.000 request/giây**, introspection cache hit rate **98%** và không có dedup/retry bổ sung.

Số cache miss trung bình:

\[
Q_{\text{introspect}} \approx Q_{\text{api}} \times (1-h)
\]

Với `Q_api = 4.000 req/s` và `h = 0,98`:

\[
Q_{\text{introspect}} \approx 4000\times(1-0.98)=80\ \text{req/s}
\]

Nếu attacker gửi token ngẫu nhiên không có cache entry, một phần lớn request của attacker có thể trở thành cache miss; `h` giảm mạnh và **AS load tăng gần theo số request**, trừ khi lớp giới hạn trước xác thực ngăn lại.

### 12.1. Có tính retry và single-flight không?

Số introspection thực tế còn phụ thuộc:

```text
actual_introspection_requests =
  unique_cache_misses
  - in_flight_requests_deduplicated
  + retries
  + additional_verification_requests
```

Đó là mô hình khái niệm; cache miss ratio quan sát được tại RS không tự phản ánh mọi retry hay cache của AS.

### 12.2. Dung lượng phải chừa cho burst và failure

Một AS có năng lực tối đa khoảng 1.000 introspection/s không nên được cấu hình toàn bộ 1.000/s thành quota cho một RS. Cần dành chỗ cho:

- Các RS khác và lưu lượng production bình thường.
- Spike khi cache cold hoặc ứng dụng deploy/failover.
- Revocation, token endpoint và tác vụ bảo mật khác.
- Network variation, retries và chi phí grant/policy lookup.
- Tác vụ vận hành và emergency response.

Các giá trị phải xác nhận bằng **load test và dữ liệu thực tế**, không mặc định từ một ví dụ.

## 13. Cache introspection: tối ưu hợp lệ nhưng có revocation lag

**RFC 7662** cho phép RS cache introspection response trong một giới hạn phù hợp với chính sách. Nhưng cache làm tồn tại **cửa sổ trạng thái cũ**, đặc biệt khi token vừa bị thu hồi.

### 13.1. Giới hạn TTL bằng `exp`

Ví dụ AS trả:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456900
}
```

Nếu token còn 7 giây và cache TTL cấu hình 30 giây:

```text
remaining = exp - trusted_now - safety_margin
ttl = max(0, min(configured_ttl, remaining))
```

Không được sử dụng cache active vượt expiry. Nếu `exp` không xuất hiện, RS cần **hợp đồng TTL** rõ ràng với AS. `exp` là trường tùy chọn trong RFC 7662, nhưng điều đó không có nghĩa token vô hạn.

### 13.2. Revocation và stale cache

```text
10:00:00  RS introspect T: active=true
10:00:05  AS revoke T
10:00:07  RS có cache T còn hạn
10:00:20  RS cache hết hạn, introspect lại: active=false
```

Rate limiting không làm revoke có hiệu lực nhanh hơn. Ngược lại, **quota quá thấp** có thể trì hoãn xác minh lại sau cache miss. Cần phối hợp TTL, capacity và invalidation event nếu có.

### 13.3. Negative caching

AS trả `active:false` cho token không hợp lệ, RS có thể cache rất ngắn để giảm lặp truy vấn. Nhưng:

- Không giữ negative cache quá lâu nếu token vừa cấp có thể bị replica trả false inactive do độ trễ.
- Không cache network timeout/`429`/`503` thành `active:false`.
- Không cache token ngẫu nhiên không giới hạn; attacker có thể dùng hàng triệu giá trị tạo memory DoS.
- Không lấy kết quả 401 của API downstream làm dữ liệu trạng thái token của AS.

**Positive cache, negative cache và “unknown due to outage” là ba trạng thái khác nhau.**

## 14. Single-flight: tránh nhiều request cùng introspect một token

Khi một token hợp lệ có 500 request đến cùng lúc ngay sau cache expiry, tất cả có thể gây 500 introspection calls nếu không có **in-flight deduplication**.

Một cơ chế *single-flight* cho phép:

```text
500 request cùng token T trong một process
    -> 1 introspection in-flight cho T
    -> 499 request chờ cùng kết quả
    -> kết quả được cache ngắn nếu phù hợp
```

### 14.1. Khóa single-flight

Khóa nên bao gồm ngữ cảnh tin cậy:

```text
single_flight_key =
    trusted_issuer_id + ":" +
    resource_server_id + ":" +
    token_validation_profile_version + ":" +
    hex(HMAC_SHA256(local_secret, raw_access_token))
```

Không dùng raw token làm key dễ xuất hiện trong debug/metrics. Không chia sẻ một kết quả `aud=orders-api` cho Billing API chỉ vì chuỗi token giống nhau nếu hợp đồng introspection giới hạn metadata theo caller/resource.

### 14.2. Khi single-flight không giúp

- Attacker tạo **token ngẫu nhiên khác nhau** mỗi request.
- Có hàng trăm RS instances nhưng chỉ dùng single-flight riêng trong process.
- AS trả `429` và các request đang đợi đều retry đồng loạt.
- Cache key sai khiến kết quả của issuer A bị dùng cho issuer B.

Vì vậy single-flight phải kết hợp **rate limit và global concurrency budget**, không phải thay thế chúng.

### 14.3. Không cache lỗi như thành công

Nếu introspection in-flight timeout, tất cả request đang chờ nhận kết quả **không thể xác minh**. Không được thay thế bằng `active:true` hoặc coi nó là `active:false` có thẩm quyền. Kết quả lỗi có thể được xử lý bằng backoff/circuit breaker, nhưng phải bảo toàn ngữ nghĩa xác thực.

## 15. Ví dụ TypeScript: bộ đếm token bucket trong một process

Ví dụ dưới đây minh họa **rate limiting ở lớp RS trước khi gọi introspection**, sử dụng một bucket có khóa đã được tính từ **trusted service context** thay vì raw token. Nó **không** thực hiện kiểm chứng token và **không** phù hợp để áp dụng làm quota phân tán production nếu chưa bổ sung shared state và xử lý concurrency.

```typescript
type RateDecision =
  | { allowed: true; remaining: number }
  | { allowed: false; retryAfterSeconds: number };

type Bucket = {
  credits: number;
  updatedAtMs: number;
};

class LocalTokenBucket {
  private buckets = new Map<string, Bucket>();

  constructor(
    private readonly capacity: number,
    private readonly refillPerSecond: number,
    private readonly nowMs: () => number
  ) {
    if (
      !Number.isFinite(capacity) || capacity <= 0 ||
      !Number.isFinite(refillPerSecond) || refillPerSecond <= 0
    ) {
      throw new Error("Invalid rate limit configuration");
    }
  }

  consume(key: string, cost = 1): RateDecision {
    if (!Number.isFinite(cost) || cost <= 0) {
      throw new Error("Invalid request cost");
    }

    const now = this.nowMs();
    if (!Number.isFinite(now) || key.length === 0) {
      throw new Error("Invalid limiter clock or key");
    }

    const previous = this.buckets.get(key) ?? {
      credits: this.capacity,
      updatedAtMs: now
    };

    // Giả định nowMs là monotonic clock của process.
    const elapsedSeconds = Math.max(0, now - previous.updatedAtMs) / 1000;
    const available = Math.min(
      this.capacity,
      previous.credits + elapsedSeconds * this.refillPerSecond
    );

    if (available < cost) {
      this.buckets.set(key, {
        credits: available,
        updatedAtMs: now
      });

      return {
        allowed: false,
        retryAfterSeconds:
          Math.ceil((cost - available) / this.refillPerSecond)
      };
    }

    const remaining = available - cost;
    this.buckets.set(key, {
      credits: remaining,
      updatedAtMs: now
    });

    return {
      allowed: true,
      remaining
    };
  }
}
```

### Cách dùng minh họa

```typescript
import { performance } from "node:perf_hooks";

const validationLimiter = new LocalTokenBucket(
  30,                // burst capacity
  10,                // refill / second
  () => performance.now()
);

function preIntrospectionBudget(routeGroup: string): RateDecision {
  // Chỉ minh họa một budget thuộc service, không tính theo token.
  const trustedServiceKey = "orders-rs:validate:" + routeGroup;
  return validationLimiter.consume(trustedServiceKey, 1);
}
```

**Giới hạn quan trọng của code:**

1. `Map` tăng vô hạn nếu key đến từ dữ liệu tùy ý; production phải giới hạn keyspace, TTL/eviction và cardinality.
2. Một process không chia sẻ state với pod khác, nên quota tổng có thể bị nhân lên.
3. Đây là *token bucket* về lưu lượng, không phải **OAuth token storage** hay proof replay cache.
4. Cần validate `cost <= capacity` theo policy; nếu cost lớn hơn capacity, request sẽ không bao giờ được chấp nhận bởi bộ đếm này.
5. Cần xử lý clock/backward jump và test định lượng; dùng monotonic time khi đo elapsed.
6. Cần kết hợp global limit, identity-based post-auth quota và concurrency limit.
7. **Không** coi `allowed:true` là xác nhận bearer token hợp lệ.

### Ví dụ đặt limiter trong pipeline

```text
if not preIntrospectionBudget(routeGroup).allowed:
    return 429

introspection_evidence = introspectOrFreshCache(token)

if introspection_evidence unavailable:
    return 503

if introspection_evidence.active != true:
    return 401

verifyIssuerAudienceScopeExpiryAndSenderBinding()
if invalid:
    return 401_or_403

principal = trustedPrincipal(introspection_evidence)

if not postAuthQuotaAllows(principal, businessRoute):
    return 429

verifyObjectTenantAuthorizationOrDeny()
return businessHandler()
```

Đây là **pseudocode pipeline**, không xử lý mọi edge case HTTP. Đặc biệt, pre-auth budget nên có scope theo source/caller/route đáng tin cậy và **cơ chế bảo vệ công suất cho client hợp lệ**, thay vì chỉ dùng một bucket service như ví dụ.

## 16. Rate limiting phân tán: vì sao cần thao tác atomically?

Giả sử 10 RS instances cùng nhận request với một quota chung của Orders tenant. Nếu mỗi instance giữ bộ đếm riêng:

```text
Quota mong muốn: 1.000 request/phút cho tenant A

10 instances, mỗi instance tự cho 1.000:
  lưu lượng thực tế có thể tới 10.000/phút
```

Để thực thi quota chung, cần một cơ chế **shared/central rate limiting** hoặc phân bổ budget có kiểm soát cho từng instance.

### 16.1. Race condition của read–modify–write

Mô hình nguy hiểm:

```text
Worker 1 đọc count=99 (limit=100)
Worker 2 đọc count=99
Worker 1 ghi count=100, allow
Worker 2 ghi count=100, allow

Kết quả: 2 request được cho qua nhưng count chỉ tăng 1
```

Sử dụng Redis script atomic, transaction/compare-and-set hoặc dịch vụ quota có bảo đảm tương đương để cập nhật count/tokens.

### 16.2. Ví dụ Redis Lua: fixed-window limiter đơn giản

Đoạn code dưới đây mô tả **một bộ đếm cửa sổ cố định** (không phải token bucket) chạy atomically trong một Redis instance/cluster slot phù hợp:

```lua
-- KEYS[1] = quota key được tạo từ identity tin cậy + window
-- ARGV[1] = window length in milliseconds (ví dụ 1000)
-- ARGV[2] = max number of requests trong window (ví dụ 50)
-- Caller validate cả hai tham số > 0 trước khi gọi.

local current = redis.call("INCR", KEYS[1])

if current == 1 then
  redis.call("PEXPIRE", KEYS[1], tonumber(ARGV[1]))
end

local ttl_ms = redis.call("PTTL", KEYS[1])
local allowed = 0

if current <= tonumber(ARGV[2]) then
  allowed = 1
end

return { allowed, current, ttl_ms }
```

**Cảnh báo:** fixed-window có burst ở ranh giới; cần xây `KEYS[1]` từ time window nhất quán và giới hạn số key; một key vắng TTL hoặc script được dùng sai có thể làm state tồn tại lâu. Không dùng raw bearer token làm key. Ví dụ không bao gồm chính sách Redis cluster/replica failover, Lua time, timeout, circuit breaker và capacity.

### 16.3. Nếu Redis quota store bị lỗi?

Đây là một quyết định **riêng với token validation**:

- **Token validation/introspection unavailable:** khi không có bằng chứng còn hạn, RS phải **không cấp quyền**.
- **Rate limiter unavailable:** chính sách có thể **từ chối an toàn, dùng budget cục bộ dự phòng hoặc giảm tải** tùy độ nhạy và SLO. Không có một cấu hình “luôn allow” phù hợp mọi hệ thống.
- Không được sử dụng lỗi limiter để **bỏ qua kiểm tra OAuth token**.
- Nếu chọn local emergency budget, phải đủ bảo thủ để không tạo overload chung và có alert rõ ràng.

Đối với route tài chính/quản trị hoặc nơi chống lạm dụng là yêu cầu trọng yếu, **fail closed** cho limiter có thể phù hợp hơn. Với route ít nhạy cảm, *bounded degraded mode* có thể cân nhắc nếu vẫn xác thực/ủy quyền đầy đủ.

## 17. DPoP replay detection khác rate limit validation

**DPoP (RFC 9449)** cho phép access token ràng buộc với khóa của client. Khi gọi API, client trình bày token cùng **DPoP proof JWT** được ký.

```http
GET /v1/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: DPoP <ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
```

RS phải kiểm tra các điều kiện proof/profile phù hợp, gồm:

- Chữ ký proof và khóa công khai.
- `htm`: method được ràng buộc.
- `htu`: URI mục tiêu được ràng buộc.
- `iat`: thời điểm proof, trong cửa sổ chấp nhận.
- `jti`: định danh proof, phục vụ phát hiện tái sử dụng.
- `ath`: hash access token, khi proof được dùng tại resource request.
- Nonce nếu endpoint/AS yêu cầu.
- Khóa trong proof khớp **confirmation/binding metadata** của access token.

### 17.1. Replay cache dành cho proof, không phải access token Bearer

Một kiến trúc DPoP có thể dùng key:

```text
proof_replay_key =
    validated_dpop_key_thumbprint + ":" +
    HMAC(replay_cache_secret, proof_jti)

atomic_set_if_absent(proof_replay_key, ttl=replay_acceptance_window)
    success -> proof chưa thấy trong cửa sổ
    failure -> proof bị dùng lại
```

Đây là **mô hình minh họa**, không thay thế yêu cầu chi tiết của RFC 9449. Cần xác định cửa sổ thời gian, nonce, phạm vi uniqueness, reset sau key rotation và cách xử lý nhiều vùng.

**Rate limiter có thể cho phép 100 proof/s nhưng vẫn để cùng proof bị dùng lại nhiều lần nếu không có kiểm tra `jti` riêng.** Ngược lại, replay cache đúng có thể từ chối proof lặp lại ngay từ lần thứ hai dù quota chưa hết.

### 17.2. Atomicity quan trọng với DPoP replay cache

Nếu hai RS instances cùng nhận **một proof** trước khi replication hoàn tất:

```text
RS A: kiểm tra proof chưa thấy -> allow
RS B: kiểm tra proof chưa thấy -> allow
```

Lỗi race khiến replay thành công. Cần chiến lược **atomic deduplication** trên phạm vi nhận proof, hoặc chấp nhận/giải quyết giới hạn consistency theo security contract. Một cache per-instance không bảo đảm replay prevention xuyên cụm.

### 17.3. Rate limiting hỗ trợ DPoP như thế nào?

Rate limiting có thể giảm:

- Số proof JWT sai được yêu cầu kiểm chứng chữ ký.
- Mức tải replay-cache backend.
- Tốc độ brute-force/abuse tại DPoP endpoints.
- Mức retry khi server yêu cầu nonce mới.

Nhưng **proof validation và replay detection** vẫn phải được thực thi, kể cả khi request nằm trong quota.

## 18. mTLS-bound access token và rate limiting

**RFC 8705** mô tả access token ràng buộc với TLS client certificate. RS đối chiếu certificate đang được trình bày và chứng minh quyền sở hữu private key với binding token do AS xác nhận, ví dụ metadata `cnf.x5t#S256` khi áp dụng.

Ngay cả token mTLS-bound:

- Vẫn có thể được sử dụng hợp lệ nhiều lần qua kết nối mTLS tương ứng.
- Vẫn cần **rate limit** để chống client bị lỗi/compromise gửi request quá nhiều.
- Vẫn cần `active`, audience, scope và object policy.
- Vẫn có thể bị thu hồi trước hạn; introspection cache vẫn có độ trễ.
- Có thể cần quota theo **client identity đã xác thực** hoặc tenant, không phải chỉ theo certificate fingerprint vì rotation certificate có thể tạo bucket mới.

**mTLS client authentication tại AS không tự biến mọi access token thành certificate-bound token.** Phải kiểm tra binding/profile riêng. Và rate limiting không phải bằng chứng TLS certificate hợp lệ.

## 19. Idempotency: rate limit không ngăn thao tác bị lặp

Hãy xét API:

```http
POST /v1/payments HTTP/1.1
Host: billing.example.test
Authorization: Bearer <ACCESS_TOKEN>
Idempotency-Key: <UNIQUE_PAYMENT_OPERATION_ID>
Content-Type: application/json

{"invoice_id":"inv-456","amount":10000}
```

Nếu client timeout, nó có thể retry. Rate limit 10 request/giây vẫn cho phép **hai lần POST** nếu bộ đếm chưa hết.

Một API thanh toán cần **idempotency contract**: lưu kết quả theo key/operation identity phù hợp với principal và payload, xử lý concurrency, trả kết quả nhất quán cho retry hợp lệ.

Phân biệt:

- **Bearer validation:** request có credential hợp lệ?
- **Rate limit:** request có vượt quota?
- **Idempotency:** cùng thao tác đã được thực thi chưa?
- **Authorization:** principal có quyền thanh toán invoice này?

Bốn câu hỏi độc lập. Đừng dùng “token chỉ dùng một lần” như biện pháp mặc định cho mọi API Bearer, vì OAuth access token thông thường **không** được định nghĩa là credential dùng một lần.

## 20. Attack scenarios: khi rate limit giúp và khi không

### 20.1. Flood token ngẫu nhiên

Attacker gửi 2.000 request/s với 2.000 token ngẫu nhiên.

**Nếu rate limit theo token value:** mỗi token chỉ có một request → không bucket nào vượt quota. AS bị 2.000 introspection/s.

**Thiết kế tốt hơn:** pre-auth network/global budget + validation concurrency + quota theo authenticated introspection caller + cache/AS capacity controls.

### 20.2. Một RS hợp lệ bị lỗi retry

Reports API introspection client được AS xác thực bằng mTLS, nhưng một bug làm nó retry ngay 50 lần mỗi timeout.

**Vấn đề:** mỗi lần retry tiêu tốn công suất chung và có thể ảnh hưởng Orders/Billing.

**Bảo vệ:** quota theo RS client, bounded retry/backoff, global concurrency và circuit breaker. Dashboard phân biệt `429` do quota với `503` do store unavailable.

### 20.3. Attacker có bearer token hợp lệ

Attacker lấy token trong log và gửi 1 request mỗi 30 giây để đọc dữ liệu.

**Rate limit thông thường không ngăn được.** RS phải kiểm tra audience/scope/tenant, phát hiện bất thường theo risk signals, rút ngắn thời hạn hoặc revoke token, và cân nhắc sender-constrained token. Dữ liệu log phải được bảo vệ ngay từ đầu.

### 20.4. Lấy nhiều access token để vượt quota

Client hợp lệ xin 50 token cùng `client_id` và gửi request phân tán.

Nếu post-auth quota keyed theo **từng token**, client có thể nhận quota gấp 50. Nếu quota keyed theo **validated client/tenant**, cả 50 token chia sẻ budget theo chính sách.

### 20.5. Nhiều IP cùng tấn công

Attacker dùng botnet gửi 1 request/s trên hàng nghìn IP. Per-IP quota có thể không phát hiện.

Giải pháp nhiều tầng: network reputation, global validation budget, WAF signals, per-AS-caller fairness, anomaly detection. Không có thuật toán quota duy nhất loại bỏ mọi tấn công phân tán.

### 20.6. Negative-cache memory exhaustion

Attacker gửi 1 triệu token rác. RS lưu mỗi `active:false` trong một entry lớn, khiến Redis/memory đầy.

Giải pháp: giới hạn số entry, memory/cost, TTL rất ngắn và eviction; rate limit **trước cache lookup mới** cho traffic không đáng tin. Không dùng unbounded negative caching như phương pháp chống DoS.

### 20.7. Rate limit khiến client hợp lệ bị chặn

Nhiều người ở cùng NAT IP, hoặc gateway deploy cold cache làm introspection miss tăng bất thường.

Thiết kế chỉ dùng IP và global quota có thể tạo **false positive**. Cần fair-share theo danh tính đã xác minh, burst allowance và canary/metrics; tránh nới quota bằng cách bỏ authentication.

## 21. Tránh lộ credential qua limiter, logging và telemetry

Một hệ thống rate limit có thể trở thành nguồn lộ token nếu ghi raw key/request.

**Không log:**

- `Authorization: Bearer <TOKEN>`.
- `DPoP` proof nguyên bản.
- Form body `token=...` của introspection/revocation.
- `access_token`, `refresh_token`, client secret hoặc client assertion.
- Raw bearer token trong Redis keys hoặc metric labels.
- Full request URL/query chứa credential.

### Structured logging an toàn

```json
{
  "event": "oauth.validation_throttled",
  "service": "orders-api",
  "route_group": "orders-read",
  "limiter_tier": "preauth-validation-budget",
  "decision": "deny",
  "reason": "budget_exhausted",
  "http_status": 429,
  "retry_after_seconds": 3
}
```

Đây là event minh họa, không chứa token/identity cá nhân. Nếu cần thêm `client_id`, `tenant` hoặc IP, phải có mục đích, RBAC và retention phù hợp.

### Các metrics nên có

- `oauth_introspection_requests_total` theo **caller RS** đã kiểm soát và outcome enum.
- `oauth_validation_throttled_total` theo limiter tier/route group.
- `introspection_cache_hit_ratio` và positive/negative cache counts.
- `as_introspection_latency_seconds` p50/p95/p99, timeout, 429, 5xx.
- `api_auth_decision_total` theo `allowed/invalid_token/insufficient_scope/unavailable`.
- `rate_limit_store_error_total` và fallback-mode transitions.
- `introspection_inflight`, queue wait, rejection do concurrency limit.
- `revoke_enforcement_lag_seconds` theo workload, **không theo raw token label**.
- DPoP invalid proof/replay-rejected counts khi profile được dùng.

**Không đưa token fingerprint vào Prometheus label**, dù đã HMAC. Nó tạo cardinality cao và có thể liên kết request theo credential ngoài mục đích.

## 22. Quy trình rollout rate limit mà không phá OAuth client hợp lệ

Đặt một quota quá thấp rồi bật ngay ở tất cả RS có thể làm tăng `429` và dẫn tới **retry storm**, khiến tình hình xấu hơn.

### Giai đoạn A — Quan sát và đo baseline

- Đo RPS theo route và nguồn traffic.
- Đo introspection cache hit/miss, latency, concurrency và token issuance rates.
- Xác định RS nào chia sẻ AS, caller identity nào đã được xác thực.
- Xác định peak, burst, cache cold, maintenance và tình huống AS một vùng lỗi.
- Đo chính sách revocation TTL hiện tại.

### Giai đoạn B — Shadow mode

Tính toán liệu request **sẽ** vượt quota hay không nhưng chưa chặn:

```text
would_limit = limiter.evaluate(request)

if would_limit:
    metrics.increment("would_throttle", safe_dimensions)

continue_normal_validation_and_authorization()
```

Không log token; shadow mode vẫn có chi phí tính quota và phải bảo vệ state. Đây là công cụ đo false positives, không phải cơ chế giảm overload khi đang bị DDoS thật.

### Giai đoạn C — Canary và phân tầng

- Bật pre-auth limit nhẹ ở một nhóm instances/traffic.
- Thêm validation-concurrency cap bảo vệ AS.
- Bật per-RS quota tại introspection endpoint.
- Sau khi danh tính đã xác minh, bật per-client/tenant quota với fairness.
- Cấu hình `Retry-After` và retry budgets.
- Giám sát tỷ lệ chặn **client hợp lệ**, AS p99 và thông lượng nghiệp vụ.

### Giai đoạn D — Chaos/failure tests

Thử:

- AS introspection timeout hoặc HTTP 429.
- Quota Redis unavailable.
- Cold cache sau deployment.
- RS instance restart/failover hoặc tăng số pod.
- DPoP replay cache replication lag.
- Token vừa revoke và token vừa phát hành.
- Nhiều client dùng chung NAT/proxy.
- Hệ thống bảo vệ route quan trọng khi một RS khác quá tải.

### Giai đoạn E — Runbook và policy exceptions

Nếu cần một đường **emergency revocation/incident response**, phải thiết kế phân quyền, quota và cơ chế dự phòng riêng; không tạo “admin bypass toàn bộ auth”. Exception phải có owner, TTL, audit và được review.

## 23. Tình huống xuyên suốt: ba Resource Server cùng một AS

**Bối cảnh:**

- **Authorization Server:** `https://auth.example.test`, cung cấp introspection theo RFC 7662.
- **Orders API:** `orders-api`, thường 1.200 API req/s, cache hit 95%.
- **Billing API:** `billing-api`, thường 300 API req/s, cache hit 90%.
- **Reports API:** `reports-api`, thường 500 API req/s, cache hit 98%.
- Cả ba dùng **opaque access token**; RS phải kiểm tra audience và scope độc lập.

### 23.1. Tính tải introspection cơ sở

| RS | API req/s | Cache hit | Introspection req/s ước tính |
| --- | ---: | ---: | ---: |
| Orders | 1.200 | 95% | 60 |
| Billing | 300 | 90% | 30 |
| Reports | 500 | 98% | 10 |
| **Tổng** | **2.000** | Không áp dụng | **100** |

Số liệu chỉ minh họa tải trung bình, **chưa bao gồm retry, burst hoặc single-flight**.

### 23.2. Sự cố: Orders API gặp token spraying

Một attacker bắn token rác vào Orders API, làm cache hit giảm mạnh và tạo 2.500 cache miss/s bổ sung. Nếu AS không phân chia quota, Billing và Reports có thể bị ảnh hưởng dù traffic của chúng bình thường.

### 23.3. Thiết kế bảo vệ

**Ở gateway Orders:**

- Pre-auth limit/source reputation và global validation budget.
- Hạn chế kích thước Authorization header và concurrent requests.
- Không dùng token chưa xác minh làm quota principal.

**Ở Orders RS:**

- Cache introspection tích cực theo TTL hợp lệ và `exp`.
- Single-flight cho cùng token nhưng không coi đó là bảo vệ flood token ngẫu nhiên.
- Bounded number of introspection in-flight.
- API quota sau khi xác minh danh tính client/tenant.
- Khi vượt budget: trả `429` hoặc lỗi load shedding theo hợp đồng; không bypass auth.

**Ở AS:**

- Xác thực Orders/Billing/Reports introspection callers.
- Quota công bằng theo client ID đã xác thực của từng RS.
- Global capacity guard và DB connection pool bound.
- Không để Orders dùng hết capacity cần thiết cho Billing/Reports.
- Theo dõi 429, p99 latency và lỗi lookup; không coi 429 là `active:false`.

### 23.4. Tình huống: token bị revoke đúng lúc rate limit tăng

Token `T` của Orders bị AS thu hồi, nhưng Orders RS còn cache `active:true` 10 giây. Hệ thống bị traffic spike; khi cache hết, quota introspection đã cạn.

**Hành vi an toàn:** không dùng cache quá TTL chỉ vì hết quota, không suy token active theo prefix. Có thể trả `429`/`503` theo nguồn lỗi và hợp đồng; khi có kết quả introspection mới, token phải bị từ chối. Thu hồi end-to-end vẫn cần được giám sát.

### 23.5. Kết quả mong muốn

- Flood Orders không làm Billing/Reports mất hết khả năng introspect.
- Không có request vượt quota mà được xử lý bằng cách **bỏ qua xác thực**.
- Client hợp lệ nhận lỗi/thông báo retry thích hợp khi quá tải.
- `active:false`, sai audience/scope, thiếu sender proof vẫn bị từ chối dù quota còn.
- Không có raw bearer token hoặc credential AS–RS trong logs và limiter state.

## 24. Ma trận kiểm thử Rate limit validation

| Tình huống | Kỳ vọng |
| --- | --- |
| Một bearer token được dùng hợp lệ nhiều lần | Không mặc định coi lần thứ hai là replay |
| Nhiều token ngẫu nhiên từ một nguồn | Pre-auth/global budget hạn chế tải |
| Attacker thay token sau mỗi request | Không bypass hạn mức chỉ vì quota keyed theo token |
| Client hợp lệ có 20 access tokens | Post-auth client quota vẫn tính cùng identity |
| Hai client cùng NAT IP | Tránh chặn nhầm hàng loạt khi quota cần tách theo verified client |
| Client tự khai `X-Client-ID=premium` | Không tăng quota trước khi xác minh |
| Client tự khai `X-Forwarded-For` | Không tin khi không qua trusted ingress |
| RS introspection caller credential sai | AS từ chối trước lookup tốn kém khi phù hợp |
| RS đã được AS xác thực nhưng vượt introspection quota | AS trả throttle/error; không trả `active:true` giả |
| AS trả HTTP 429 | RS không parse như response `active:false` |
| AS HTTP 5xx/timeout, RS cache hết hạn | RS không cấp quyền |
| Introspection cache còn hạn, issuer/aud/scope đúng | Có thể dùng theo TTL và policy |
| Introspection cache vượt `exp` | Không được dùng |
| Token vừa revoke nhưng RS đang cache active | Hành vi trong TTL/revocation policy, không kéo dài vì quota |
| Token mới cấp từ AS replica chưa hội tụ | Không negative-cache sai quá lâu |
| Attacker tạo 1 triệu negative cache keys | Memory/cardinality bounded |
| 500 request cùng token, cache miss | Single-flight giảm duplicate introspection |
| 500 request token khác nhau | Rate limit/concurrency bảo vệ AS, không trông vào single-flight |
| Rate limiter Redis cập nhật count race | Test atomicity; không vượt quota đáng kể |
| Redis limiter storage outage | Chế độ dự phòng theo policy, không bỏ xác minh token |
| 10 RS pods với local quota 100/s | Không cho tổng traffic gấp 10 nếu policy yêu cầu shared quota |
| Fixed-window ranh giới | Test có burst vượt trung bình, áp dụng buffer/algorithm phù hợp |
| Token bucket hết credits | Trả 429/retry-after theo policy |
| 429 bị client retry tức thời liên tục | Client phải backoff có giới hạn |
| Client nhận 401 expired token | Xin token mới theo grant hợp lệ, không coi là quota |
| Client nhận 403 thiếu scope | Không spam xin token mới với cùng grant và nghĩ đã sửa quyền |
| DPoP proof `jti` bị reuse | Replay cache từ chối dù request còn quota |
| DPoP proof đến đồng thời hai RS instances | Atomic replay cache kiểm tra uniqueness theo profile |
| DPoP token/proof thiếu `ath` khi bắt buộc | RS từ chối dù quota còn |
| mTLS-bound token sai certificate | RS từ chối dù quota còn |
| Bearer token bị lộ, attacker gọi chậm | Rate limit có thể không phát hiện; cần revoke/PoP/authorization |
| POST payment retry trong quota | Idempotency bảo vệ nghiệp vụ |
| Metrics có raw token làm label | Test cấu hình phải thất bại |
| Access log ghi Authorization header | Test secret redaction phải thất bại |
| Shadow mode tính sai baseline | Chưa bật enforcement, chỉnh chính sách |
| AS một vùng unavailable | Chống retry storm, không fail open |
| Quota của một RS gây đói RS khác | Fair-share/priority test phải phát hiện |
| AS revocation emergency request | Có đường xử lý bảo mật phù hợp, không tắt client auth |

### Given–When–Then

```gherkin
Feature: Rate limit validation cho opaque access token

  Scenario: Token spraying không làm AS bị introspection flood
    Given Orders API nhận nhiều Bearer token ngẫu nhiên
    And hệ thống có validation budget và concurrency limit
    When tốc độ vượt budget theo nguồn và service
    Then RS giới hạn request mới trước khi tạo thêm introspection
    And RS không tự coi token chưa xác minh là active
    And Billing API còn công suất introspection theo fair-share

  Scenario: Introspection bị rate limit
    Given Resource Server gọi AS qua credential hợp lệ
    And AS introspection trả HTTP 429
    When Resource Server không có cache còn hiệu lực
    Then Resource Server không coi HTTP 429 là active=false có thẩm quyền
    And Resource Server không cho phép protected request
    And client nhận lỗi phù hợp với API contract

  Scenario: Bearer token hợp lệ được sử dụng nhiều lần
    Given access token T active với aud=orders-api
    And client đã được cấp scope orders:read
    When client dùng T cho nhiều GET khác nhau trong quota
    Then RS không coi việc lặp token là bằng chứng replay tấn công
    And mỗi request vẫn được kiểm tra authorization phù hợp

  Scenario: DPoP proof bị dùng lại trong khi chưa hết quota
    Given RS xác nhận DPoP token và proof phù hợp lần đầu
    And replay cache đã ghi jti của proof
    When cùng DPoP proof được trình bày lại
    Then RS từ chối proof bị replay theo RFC 9449
    And rate-limit quota chưa cạn không thay đổi kết luận đó

  Scenario: Token vừa bị revoke và cache đã hết hạn
    Given AS đã ghi revoke token T
    And RS introspection cache đã hết hạn
    And AS đang quá tải hoặc rate limiting
    When client gửi T tới protected API
    Then RS không dùng lại stale active cache
    And RS không bỏ qua token validation
```

Các tình huống Gherkin là **kịch bản minh họa**, chưa phải bộ test chạy được trực tiếp.

## 25. Runbook khi rate limit gây sự cố

### A. AS báo 429 tăng đột biến

**Kiểm tra:** introspection caller nào đang chiếm traffic, cache miss ratio, retry/backoff, concurrency, burst sau deploy và tình trạng backend token store.

**Hành động:** kiểm soát retry storm, tăng capacity có kiểm soát, điều chỉnh quota/fair-share hoặc restore cache phù hợp; không tắt client authentication của introspection.

### B. RS trả nhiều 401 ngay sau bật rate limit

**Kiểm tra:** middleware có nhầm lỗi `429`/`503` của AS thành `active:false` không, parser có coi mọi HTTP không-200 là token invalid không, negative caching có bị ghi từ lỗi vận hành không.

**Hành động:** sửa phân loại response thành **verified active / verified inactive / unavailable / throttled**; không giả định client cần refresh token vì lỗi quota.

### C. Client hợp lệ bị 429 do chung NAT

**Kiểm tra:** khóa quota có chỉ dựa IP không; gateway có cung cấp danh tính tin cậy không; hậu xác thực có được per-client/tenant quota không.

**Hành động:** điều chỉnh quota nhiều tầng và bảo đảm không lấy client-supplied identity để vượt pre-auth limit.

### D. Redis limiter outage

**Kiểm tra:** endpoint nào bị ảnh hưởng, backend có đang bị flood không, local emergency budget/circuit breaker theo policy đã được thử chưa.

**Hành động:** dùng degraded mode hữu hạn hoặc từ chối theo mức rủi ro, **không** tắt token validation. Cảnh báo về khả năng mất fairness xuyên cluster.

### E. Token revoked vẫn được dùng

**Kiểm tra:** RS active cache TTL, AS replica lag, invalidation events, clock skew và policy lỗi; rate limit không được dùng để kéo dài cache.

**Hành động:** ưu tiên xử lý security incident và revoke propagation; giới hạn tác động theo audience/scope/route. Không khẳng định “quota đã chặn replay” nếu attacker vẫn có thể dùng token dưới quota.

## 26. Checklist triển khai

### Tại Authorization Server

- [ ] Introspection endpoint dùng TLS và caller authentication/authorization.
- [ ] Có pre-auth protection cho request không được xác thực.
- [ ] Có quota theo **RS caller đã xác thực**, cùng global budget.
- [ ] Không tin `token_type_hint` hoặc raw token làm caller identity.
- [ ] Bounded DB concurrency, timeout, lookup cost và rate-limit key cardinality.
- [ ] Token lookup trả `active` đúng theo RFC 7662 khi xử lý bình thường.
- [ ] HTTP 429/503 được phân biệt với JSON introspection `active:false`.
- [ ] Quota fairness giữa nhiều Resource Servers được kiểm thử.
- [ ] Revocation/token issuance không bị ảnh hưởng ngoài mức SLO đã định.
- [ ] Metadata/audit không chứa raw token hoặc credential RS.

### Tại Resource Server

- [ ] Có pre-auth/global validation budget trước introspection.
- [ ] Có post-auth quota theo issuer/client/tenant **đã xác minh**.
- [ ] Có concurrency cap và bounded retry/backoff khi AS chậm.
- [ ] Cache introspection có TTL bị chặn bởi `exp` khi có và revocation policy.
- [ ] Có single-flight cho cùng token khi hữu ích, không dùng nó thay limit token-random flood.
- [ ] Không để negative cache không giới hạn bộ nhớ.
- [ ] Không cache 429/503/timeout như quyết định active/inactive có thẩm quyền.
- [ ] Vẫn kiểm tra audience, scope, expiry, sender binding và object-level policy.
- [ ] Không bypass auth khi vượt quota hoặc limiter unavailable.
- [ ] HTTP 401/403/429/503 được phân biệt và có retry guidance phù hợp.

### Tại gateway, telemetry và vận hành

- [ ] `X-Forwarded-For` chỉ đáng tin từ ingress được cấu hình.
- [ ] Token/raw Authorization không thành quota key, log hoặc metric label.
- [ ] Rate limiter distributed update atomically hoặc có cơ chế budget partition phù hợp.
- [ ] Có monitoring 429, false positives, limiter errors và AS p99.
- [ ] Có shadow/canary rollout, test cold cache và traffic spike.
- [ ] Có kịch bản AS outage, token revoke và key/replica propagation.
- [ ] Nếu dùng DPoP, replay cache `jti` là kiểm tra **riêng** với rate limit.
- [ ] Nếu dùng mTLS-bound token, proof/certificate binding được kiểm tra riêng.
- [ ] Nếu API có side effect không idempotent, có idempotency contract.
- [ ] Có runbook điều chỉnh limit mà không làm tăng quyền OAuth.

## 27. Câu hỏi tự kiểm tra

1. Vì sao cùng một bearer access token được sử dụng nhiều lần không tự là replay attack?
2. Rate limit 100 request/phút có ngăn attacker dùng token bị lộ mỗi phút một lần không?
3. Điểm khác biệt giữa **API quota** và **validation/introspection budget** là gì?
4. Tại sao AS cần quota theo RS caller đã xác thực thay vì `token_type_hint`?
5. Vì sao không nên dùng raw token làm pre-auth quota key?
6. Khi nào dùng IP có ích, và khi nào IP-based limit có thể chặn nhầm người dùng?
7. Fixed window có nhược điểm gì ở ranh giới hai cửa sổ?
8. Token bucket và concurrency limit bảo vệ những loại tài nguyên nào khác nhau?
9. Nếu AS trả HTTP 429, RS có được coi token `active:false` không?
10. Vì sao cache introspection phải bị chặn TTL bởi `exp`?
11. Vì sao rate limit quá thấp có thể làm trễ xác minh token đã revoke?
12. Single-flight giải quyết 500 request cùng token thế nào, và vì sao không giải quyết token spraying?
13. Tại sao per-process limiter không bảo đảm quota xuyên 10 RS pods?
14. Khi Redis limiter outage nhưng AS vẫn hoạt động, có được bỏ xác minh token không?
15. DPoP `jti` replay cache khác rate limiting thông thường ra sao?
16. Vì sao mTLS certificate binding không loại bỏ nhu cầu giới hạn request?
17. Tại sao idempotency key vẫn cần cho API thanh toán dù đã có rate limit?
18. Những signals nào cho thấy một RS đang làm đói quota introspection của RS khác?
19. Bạn sẽ tổ chức test nào để chứng minh `429` không bị ghi vào negative cache?
20. Cách nào rollout quota mới mà không tạo retry storm cho client hợp lệ?

## 28. Ghi nhớ

**Rate limit validation bảo vệ công suất xác minh token, không thay thế quyết định xác thực.** Trong hệ thống **opaque access token**, cần giới hạn request trước xác thực để chặn flood, giới hạn introspection theo **RS caller đã xác thực** và giới hạn nghiệp vụ sau xác thực theo **client/tenant có thẩm quyền**.

**Khi vượt quota, tuyệt đối không bỏ qua token validation.** `429` là thông báo bị throttling, **không phải** kết luận token `active:false`; `503` là tình trạng không thể xác minh hoặc service tạm unavailable, cũng không cấp quyền. RS vẫn phải kiểm tra issuer, audience, scope, expiry, revocation và object-level authorization dựa trên introspection/cache còn hợp lệ.

**Rate limiting không phải giải pháp chống replay mật mã của Bearer token.** Chống lạm dụng token bị đánh cắp cần thêm biện pháp bảo vệ credential, hạn dùng, thu hồi, giám sát và khi phù hợp là **mTLS/DPoP sender constraint**. Với DPoP, kiểm tra `jti` replay cache/`ath`/proof là bắt buộc theo profile và độc lập với quota. Với API có side effect, idempotency là một lớp khác.

Một thiết kế tốt kết hợp **rate budget, concurrency budget, cache TTL chặt, fairness giữa các RS, atomic distributed state, backoff/jitter, observability không làm lộ token và kiểm thử lỗi phân tán**.

### Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token, client authentication và OAuth grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): sử dụng Bearer credential và xử lý `invalid_token` / `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, introspection caller và caching metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi access/refresh token khi cần.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication mTLS và certificate-bound token.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof, `jti`, `iat`, `ath` và bảo vệ replay.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị bảo mật token và client.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): định nghĩa `429 Too Many Requests`.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `Retry-After` và semantics HTTP.

*Token bucket, fixed/sliding window, Redis Lua, quota phân tầng và SLO trong bài là kỹ thuật triển khai; các RFC OAuth không bắt buộc một thuật toán rate limit cụ thể cho mọi sản phẩm.*
