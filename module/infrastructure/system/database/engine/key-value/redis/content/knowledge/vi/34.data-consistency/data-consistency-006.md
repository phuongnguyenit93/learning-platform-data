# Tính lũy đẳng và khử yêu cầu trùng lặp trong Redis

## 1. Bài toán trong hệ thống phân tán

Trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`, Redis được dùng để xây dựng cache, quản lý trạng thái tạm thời, xử lý cấu trúc dữ liệu `String`, `Hash`, `Set`, `Sorted Set` và `Streams`, kết hợp TTL, replication, clustering và Java client. Khi ứng dụng có nhiều instance hoặc kết nối mạng không ổn định, **một yêu cầu nghiệp vụ có thể được gửi và xử lý nhiều lần** dù người dùng chỉ thao tác một lần.

Ví dụ người dùng nhấn “Đặt hàng”:

1. Ứng dụng Java gửi lệnh tạo đơn đến service xử lý thanh toán.
2. Service hoàn tất giao dịch nhưng phản hồi bị mất vì timeout.
3. Java client, gateway hoặc chính người dùng gửi lại yêu cầu.
4. Nếu hệ thống xử lý yêu cầu mới như một giao dịch mới, người dùng có thể nhận **hai đơn hàng** hoặc bị tính tiền **hai lần**.

Các nguồn yêu cầu trùng thường gặp:

- HTTP client tự retry khi gặp timeout, mất kết nối hoặc phản hồi `502`/`503`.
- API gateway/load balancer gửi lại yêu cầu; người dùng bấm liên tục hoặc tải lại trang.
- Consumer Redis Streams nhận lại thông điệp đang pending vì worker chết trước khi `XACK`.
- Worker thực thi job lại sau khi hết lease hoặc failover; scheduler chạy trùng.
- Primary Redis đã phản hồi một lệnh nhưng ghi đó chưa kịp nhân bản sang replica được chọn sau failover.

Vấn đề cốt lõi là **client không phải lúc nào cũng biết hiệu ứng nghiệp vụ đã xảy ra hay chưa**. Redis giúp ghi dấu và điều phối yêu cầu, nhưng với các hiệu ứng quan trọng như thanh toán, đặt vé hoặc gửi tiền, phải kết hợp nguồn dữ liệu bền vững và quy tắc nghiệp vụ.

Sau bài này, người học có thể định nghĩa tính lũy đẳng cho một API/job, xây khóa khử trùng lặp có scope, triển khai cơ chế claim/replay nguyên tử bằng Redis, nhận diện các cửa sổ lỗi, thiết kế idempotency với database và áp dụng cho Java/Redis Streams.

## 2. Hiểu đúng tính lũy đẳng

### 2.1. Idempotency là thuộc tính của kết quả nghiệp vụ

Một thao tác có tính **lũy đẳng** nếu thực hiện lặp lại cùng một thao tác với cùng điều kiện định danh không tạo thêm tác động nghiệp vụ ngoài lần thực thi hợp lệ đầu tiên.

Về mặt toán học, toán tử `f` lũy đẳng khi:

\[
f(f(x)) = f(x)
\]

Trong hệ thống API, ta diễn giải theo **hiệu ứng quan sát được**: gửi lại cùng một yêu cầu tạo đơn với cùng idempotency key không được tạo đơn thứ hai. Phản hồi của lần gửi lại có thể là kết quả đã lưu, trạng thái “đang xử lý”, hoặc kết quả tra cứu lại; **điều quan trọng là không thực hiện lại hiệu ứng không được phép lặp**.

| Thao tác | Bản thân lệnh có lũy đẳng? | Ý nghĩa |
|---|---|---|
| `SET product:42 "A"` | Có, khi cùng key/giá trị và bỏ qua tác dụng phụ như thông báo keyspace | Ghi cùng trạng thái đích nhiều lần |
| `SADD tags:42 featured` | Có đối với thành viên set | Thành viên chỉ có một lần trong `Set` |
| `HSET order:42 status paid` | Có đối với giá trị trường cố định | Trạng thái trường trở về `paid` |
| `DEL key` | Có đối với trạng thái key vắng mặt | Xóa lặp lại vẫn không còn key |
| `INCR stock:sold` | Không | Mỗi lần gọi tăng số đếm thêm một |
| `LPUSH queue:work payload`, `XADD events * ...` | Không | Mỗi lần gọi tạo phần tử hoặc entry mới |
| Gửi yêu cầu chuyển tiền | Không tự có | Phải định danh giao dịch và kiểm tra hiệu ứng đã thực hiện |

Chú ý `SET ... EX/PX` có thể **đặt lại TTL** khi lặp, nên dù giá trị giống nhau, hành vi hết hạn quan sát được có thể khác. Không kết luận tính lũy đẳng toàn hệ thống chỉ từ tên lệnh Redis.

### 2.2. Khử trùng lặp và lũy đẳng khác nhau ở đâu?

**Deduplication** là phát hiện nhiều lần nhận cùng một yêu cầu/sự kiện để chặn hoặc gộp xử lý. **Idempotency** là cam kết hiệu ứng nghiệp vụ không bị nhân đôi.

- Redis `SET key token NX PX ...` có thể giúp **chỉ một worker thắng quyền xử lý** trong một khoảng thời gian.
- Redis lưu trạng thái `COMPLETED` và kết quả giúp **trả lại câu trả lời cũ** khi client retry.
- Unique constraint trong PostgreSQL và transaction nghiệp vụ có thể giúp **không tạo thêm đơn** ngay cả khi khóa Redis mất hoặc hết hạn.
- Nếu có dịch vụ bên ngoài (ví dụ payment gateway), còn cần idempotency key ở phía dịch vụ đó, lưu ý trạng thái chưa rõ và thủ tục đối soát.

Một khóa chống trùng ở Redis chỉ là **công cụ**; hiệu ứng lũy đẳng thực sự nằm ở toàn bộ luồng nghiệp vụ.

### 2.3. Giao hàng ít nhất một lần và “exactly once”

Ứng dụng phân tán thường chọn retry để tránh bỏ sót công việc. Cách giao nhận này có thể là **at-least-once**: cùng thông điệp được giao một hoặc nhiều lần. `XREADGROUP`/`XACK` trong Redis Streams giúp consumer quản lý pending và xác nhận, nhưng **không gộp nguyên tử** việc ghi database ngoài Redis với việc `XACK`.

“Chỉ xử lý một lần” cần phân biệt:

1. **Một lần nhận:** không thể giả định khi có retry/failover.
2. **Một lần chạy handler:** thường không thể bảo đảm trên mọi lỗi nếu worker được chạy lại.
3. **Một hiệu ứng nghiệp vụ:** có thể bảo vệ bằng khóa định danh bền vững, transaction và các ràng buộc nhất quán.

Đích thiết kế thực tế thường là: *chấp nhận nhận/thi hành lại, nhưng làm cho hiệu ứng chính có tính lũy đẳng và có thể đối soát*.

## 3. Định danh “cùng một yêu cầu”

### 3.1. Idempotency key

Một API tạo tài nguyên có thể yêu cầu client gửi:

~~~http
POST /api/orders HTTP/1.1
Authorization: Bearer <token>
Idempotency-Key: 4e7b5bb6-xxxx-xxxx-xxxx-2d6c6c3c8b10
Content-Type: application/json

{"cartId":"cart-93","shippingMethod":"standard"}
~~~

Giá trị UUID trên chỉ là ví dụ định danh. Khi retry **cùng ý định đặt hàng**, client phải **giữ nguyên idempotency key**; với yêu cầu đặt hàng mới, client phải tạo key khác. Tên header `Idempotency-Key` là quy ước phổ biến nhưng API phải tài liệu hóa chính xác cách sử dụng, thời gian hiệu lực và phạm vi.

**Chỉ dùng key do client gửi mà bỏ qua người dùng hoặc tenant là sai.** Hai người dùng vô tình gửi cùng chuỗi key không được ảnh hưởng lẫn nhau.

Ví dụ Redis key có namespace:

~~~text
idem:checkout:v1:{tenant-17}:user-82:4e7b5bb6...
idem:checkout:v1:{tenant-18}:user-82:4e7b5bb6...
idem:stream:orders:v1:{tenant-17}:event-1432
~~~

Ở Redis Cluster, dấu ngoặc nhọn `{tenant-17}` là hash tag, khiến các key cùng tag được phân bố vào cùng hash slot. Chỉ dùng hash tag khi cần thao tác nhiều key nguyên tử cùng slot; một tag quá rộng có thể tạo điểm nóng trên một shard. Nếu không cần nhiều key trong một script, thiết kế phân bố key đều quan trọng hơn.

### 3.2. Fingerprint của payload

Cùng key nhưng **nội dung yêu cầu khác nhau** phải bị từ chối, không thể vô tình trả kết quả đơn trước cho một đơn khác.

Tạo fingerprint từ dữ liệu chuẩn hóa:

~~~text
requestFingerprint =
    SHA-256(canonical(
        httpMethod,
        routeVersion,
        authenticatedTenantId,
        authenticatedPrincipalId,
        businessOperation,
        normalizedRequestBody
    ))
~~~

Các điểm cần định nghĩa rõ:

- Chỉ chọn những trường thực sự xác định hiệu ứng nghiệp vụ; thứ tự field JSON và khoảng trắng không được làm fingerprint thay đổi ngoài ý muốn.
- Số tiền phải có quy tắc chuẩn hóa currency/decimal; không để `100.0` và `100.00` trở thành hai thao tác khác nhau nếu API xem chúng tương đương.
- Không dựa vào thông tin tenant/user trong body không đáng tin cậy; dùng danh tính đã xác thực.
- Không đưa token đăng nhập, mật khẩu hoặc dữ liệu cá nhân thô vào tên Redis key, metrics hay log.
- Với cùng key nhưng fingerprint khác, trả lỗi rõ ràng (ví dụ `409 Conflict` hoặc `422` theo hợp đồng API), **không chạy nghiệp vụ mới**.

Fingerprint xác định tính đồng nhất của **một yêu cầu**. Nếu một đơn có thể được tạo từ hai idempotency key khác nhau, cần thêm business key bền vững như `cartCheckoutId`, `externalPaymentId` hoặc constraint trên đơn để bảo vệ bất biến “một checkout chỉ có một đơn hợp lệ”.

### 3.3. Thời hạn chống trùng và giới hạn hiệu lực

Chọn retention theo thời gian có thể phát sinh retry:

| Loại tác vụ | Hướng chọn thời gian |
|---|---|
| Chặn click đôi trong UI | Có thể chỉ vài giây đến phút nếu không có hiệu ứng bền vững |
| API tạo đơn có retry từ mobile | Dựa trên tối đa vòng đời retry, thời gian mất mạng và quy trình khôi phục |
| Consumer Streams hoặc job retry | Ít nhất bao phủ cửa sổ redelivery hợp lệ, trừ khi nguồn dữ liệu bền vững vẫn chặn trùng |
| Thanh toán/chuyển tiền | Không dùng TTL Redis làm hàng rào cuối; record giao dịch, business ID và đối soát cần tồn tại theo chính sách nghiệp vụ dài hạn |

**TTL của khóa Redis hết hạn không có nghĩa hiệu ứng cũ chưa từng xảy ra.** Khi key mất do TTL, eviction, failover hoặc restore backup cũ, phải tra cứu nguồn bền vững trước khi tái thực thi thao tác nhạy cảm.

## 4. Mô hình trạng thái cho yêu cầu lũy đẳng

Một thiết kế cơ bản phân biệt:

| Trạng thái | Nội dung | Request trùng nên nhận gì? |
|---|---|---|
| **ABSENT** | Redis không có bản ghi | Có thể thử giành quyền xử lý, **sau khi/đồng thời với** kiểm tra nguồn bền vững |
| **PROCESSING** | Đã có worker xử lý; lưu fingerprint, owner token, lease | Trả `202 Accepted`/`409 Conflict` theo API, hoặc chờ hữu hạn rồi tra cứu lại; không thực hiện song song |
| **COMPLETED** | Hiệu ứng đã được xác nhận; lưu status/result hoặc reference | Trả lại kết quả đã hoàn tất, không thực hiện hiệu ứng lần nữa |
| **UNKNOWN / RECOVERING** | Worker chết hoặc kết quả side effect chưa rõ | Đối soát nguồn bền vững/dịch vụ ngoài; không tự giả định đã thất bại |

Luồng thông thường:

~~~mermaid
flowchart TD
  A["Nhận request và idempotency key"] --> B["Xác thực, chuẩn hóa và tính fingerprint"]
  B --> C["Kiểm tra kết quả nghiệp vụ bền vững khi cần"]
  C --> D{"Đã hoàn tất với key này?"}
  D -- "Có" --> E["Trả lại kết quả đã ghi"]
  D -- "Chưa" --> F["Redis: claim nguyên tử"]
  F --> G{"Trạng thái trả về"}
  G -- "Khác fingerprint" --> H["409/422: key bị tái sử dụng sai"]
  G -- "Đang xử lý" --> I["202/409 hoặc chờ hữu hạn"]
  G -- "Đã hoàn tất" --> E
  G -- "Giành quyền thành công" --> J["Thực thi với bất biến bền vững"]
  J --> K{"Kết quả đã rõ?"}
  K -- "Thành công" --> L["Commit nghiệp vụ, lưu receipt rồi ghi COMPLETED vào Redis"]
  K -- "Không rõ / timeout" --> M["Tra cứu và đối soát trước khi retry"]
  L --> E
~~~

Nếu Redis không có bản ghi nhưng database đã commit, request sẽ nhận kết quả từ database và có thể khôi phục lại cache idempotency. Việc kiểm tra nguồn bền vững có thể được tối ưu theo mức rủi ro, nhưng **không được bỏ ràng buộc duy nhất ở nguồn giao dịch** chỉ để giảm một lần truy vấn.

### 4.1. Hai loại thời hạn phải tách riêng

- **Processing lease:** thời gian tạm thời một worker giữ quyền xử lý, ví dụ 30 giây.
- **Result retention:** thời gian giữ kết quả của yêu cầu hoàn tất, ví dụ 24 giờ hoặc theo hợp đồng API.

Không dùng một TTL ngắn chung cho cả hai. Lease quá ngắn có thể hết hạn khi side effect vẫn đang diễn ra; TTL hoàn tất quá ngắn khiến retry muộn không còn kết quả để replay. Với tác vụ tốn thời gian, có thể gia hạn lease **có xác thực owner**, song vẫn phải bảo vệ side effect bằng transaction/fencing.

## 5. Redis triển khai atomic claim và replay như thế nào?

### 5.1. Kiểu lưu dữ liệu

Với một logical operation, một Redis `Hash` có thể giữ:

~~~text
Key: idem:checkout:v1:{tenant-17}:user-82:request-abc

state        = PROCESSING | COMPLETED
fingerprint  = sha256:...
owner        = uuid-worker-attempt
http_status  = 201
result_ref   = order-2026-00042
~~~

Lưu `result_ref` hoặc kết quả đã được làm sạch thay vì dữ liệu thanh toán/PII không cần thiết. Redis Hash có một TTL cho **toàn khóa**, không phải TTL riêng từng field theo mô hình này.

Nếu dùng `SET lock NX PX` và một `Hash` kết quả riêng, việc kiểm tra/tạo hai key bằng các lệnh độc lập có thể tạo race. Cách dễ kiểm soát cho bước đầu là **một khóa Hash** cùng Lua, để kiểm tra và tạo trạng thái trong **một thao tác nguyên tử trên Redis**.

### 5.2. Lua claim: một tiến trình thắng

Đây là ví dụ logic của script `EVAL`/`EVALSHA`, chạy trên node Redis sở hữu key. Ứng dụng gọi qua client Java và cấp các tham số:

- `KEYS[1]`: tên Hash idempotency.
- `ARGV[1]`: fingerprint yêu cầu.
- `ARGV[2]`: owner token mới, ngẫu nhiên cho **mỗi attempt**.
- `ARGV[3]`: thời hạn processing lease (milliseconds).

~~~lua
-- KEYS[1] = idempotency Hash
-- ARGV[1] = request fingerprint
-- ARGV[2] = owner token
-- ARGV[3] = processing lease milliseconds
local key = KEYS[1]
local fp = ARGV[1]
local owner = ARGV[2]
local leaseMs = tonumber(ARGV[3])

if not leaseMs or leaseMs <= 0 then
  return {"INVALID_LEASE"}
end

if redis.call("EXISTS", key) == 0 then
  redis.call("HSET", key,
    "state", "PROCESSING",
    "fingerprint", fp,
    "owner", owner)
  redis.call("PEXPIRE", key, leaseMs)
  return {"ACQUIRED"}
end

local oldFp = redis.call("HGET", key, "fingerprint")
if oldFp ~= fp then
  return {"PAYLOAD_CONFLICT"}
end

local state = redis.call("HGET", key, "state")
if state == "COMPLETED" then
  return {
    "REPLAY",
    redis.call("HGET", key, "http_status") or "",
    redis.call("HGET", key, "result_ref") or ""
  }
elseif state == "PROCESSING" then
  return {"IN_PROGRESS"}
end

return {"UNKNOWN_STATE"}
~~~

Redis thực thi script nguyên tử với các lệnh Redis khác trên node đó. Nếu hai API instance gọi claim cùng lúc trên **cùng một key**, chỉ một instance tạo được trạng thái `PROCESSING`. Lua giúp kiểm tra fingerprint và trạng thái trong cùng điểm tuần tự hóa.

**Giới hạn quan trọng:** atomicity của Lua chỉ áp dụng cho thao tác Redis được thực thi trên node, không biến việc gọi PostgreSQL/HTTP bên ngoài thành cùng transaction. Trong failover, một ghi Redis vừa trả thành công còn có thể chưa đến replica; nếu key bị mất, hệ thống lại nhìn thấy `ABSENT`.

### 5.3. Lua hoàn tất với owner token

Khi hiệu ứng nghiệp vụ **đã được commit và biết rõ kết quả**, worker thử ghi trạng thái cuối cùng:

~~~lua
-- KEYS[1] = idempotency Hash
-- ARGV[1] = request fingerprint
-- ARGV[2] = owner token của attempt đang hoàn tất
-- ARGV[3] = HTTP status để replay
-- ARGV[4] = business result reference (ví dụ order ID)
-- ARGV[5] = completed result retention (milliseconds)
local key = KEYS[1]
local retentionMs = tonumber(ARGV[5])

if not retentionMs or retentionMs <= 0 then
  return {"INVALID_RETENTION"}
end

if redis.call("HGET", key, "fingerprint") ~= ARGV[1] then
  return {"MISSING_OR_FINGERPRINT_CHANGED"}
end
if redis.call("HGET", key, "state") ~= "PROCESSING" then
  return {"INVALID_STATE"}
end
if redis.call("HGET", key, "owner") ~= ARGV[2] then
  return {"STALE_OWNER"}
end

redis.call("HSET", key,
  "state", "COMPLETED",
  "http_status", ARGV[3],
  "result_ref", ARGV[4])
redis.call("HDEL", key, "owner")
redis.call("PEXPIRE", key, retentionMs)
return {"COMPLETED"}
~~~

Token tránh việc **worker A** xóa hoặc hoàn tất nhầm trạng thái `PROCESSING` hiện do **worker B** nắm giữ. Với một lần complete thành công, thời gian lưu kết quả được đổi sang retention của trạng thái cuối.

Tuy nhiên, kiểm tra token ở Redis **không thu hồi được side effect đã phát sang hệ thống ngoài**. Nếu A mất lease giữa lúc gọi payment gateway, B có thể chiếm lease và cũng gọi payment. **Chỉ ràng buộc giao dịch bền vững, idempotency của phía payment provider hoặc fencing token được tài nguyên đích thực thi** mới chặn được kiểu trùng này.

### 5.4. Nhả/khôi phục trạng thái khi xử lý lỗi

Không dùng `DEL idemKey` một cách mù quáng khi bắt exception. Có thể:

1. Hiệu ứng đã commit nhưng Redis hoàn tất lỗi: **giữ bằng chứng durable**, lần retry kiểm tra nguồn và replay.
2. Timeout từ hệ thống ngoài, chưa biết thành công hay chưa: giữ trạng thái cần đối soát, không mặc định “thất bại” để gọi lại với mã giao dịch mới.
3. Validation thất bại trước mọi side effect: trả lỗi theo hợp đồng; có thể kết thúc và cache lỗi xác định nếu API yêu cầu.
4. Lỗi tạm thời trước khi bắt đầu hiệu ứng: có thể xóa trạng thái bằng compare-owner hoặc để lease hết hạn rồi retry theo backoff.

Script xóa có điều kiện theo owner, chỉ dành cho tình huống **chắc chắn chưa tạo side effect**:

~~~lua
-- KEYS[1] = idempotency Hash; ARGV[1] = owner token
if redis.call("HGET", KEYS[1], "state") == "PROCESSING"
   and redis.call("HGET", KEYS[1], "owner") == ARGV[1] then
  return redis.call("DEL", KEYS[1])
end
return 0
~~~

Không sử dụng script này cho một giao dịch thanh toán đang ở trạng thái kết quả không rõ. Ở trạng thái đó, cần một bản ghi bền vững `UNKNOWN/RECONCILE_REQUIRED` trong database hoặc hệ thống quản lý giao dịch để tránh retry gây side effect mới.

## 6. Những cửa sổ lỗi Redis không tự đóng được

Xét một yêu cầu tạo đơn:

~~~text
T0  Redis claim thành công: PROCESSING
T1  Worker gọi database / payment provider
T2  Database commit đơn hàng 42 hoặc payment đã được chấp nhận
T3  Worker ghi COMPLETED + kết quả vào Redis
T4  Client nhận HTTP 201
~~~

| Điểm lỗi | Trạng thái có thể quan sát | Cách xử lý đúng |
|---|---|---|
| Trước T0 | Chưa có claim | Request có thể thử lại |
| Sau T0, trước hiệu ứng T2 | Redis có thể còn PROCESSING; lease có thể hết | Chờ hữu hạn hoặc retry sau lease; xác minh không có hiệu ứng trước khi chạy |
| Sau T2, trước T3 | Hiệu ứng đã xảy ra, Redis chưa lưu kết quả | **Tra database / provider bằng business key trước khi retry** |
| Sau T3, trước T4 | Redis đã có COMPLETED, client không nhận response | Replay kết quả đã lưu sau khi kiểm tra fingerprint |
| Redis mất key do TTL, eviction, failover hoặc restore | Không thể phân biệt yêu cầu mới/chưa mới chỉ bằng Redis | Unique business key/record giao dịch bền vững phải là hàng rào cuối |
| Lease hết hạn khi worker A còn đang chạy | Worker B có thể claim cùng key | Owner token chỉ bảo vệ việc ghi Redis; đích của side effect phải chặn trùng |

Redis replication thông thường **bất đồng bộ**. Dùng Redis Sentinel/Cluster, AOF, RDB, `WAIT` hay thêm replicas giúp độ sẵn sàng/khả năng giảm mất dữ liệu theo những cách khác nhau, nhưng **không đủ để cam kết mọi key idempotency được bảo toàn trong mọi lỗi**. `WAIT` chờ các replica xác nhận nhận write trên kết nối gọi nó; đây không phải atomic commit của Redis với PostgreSQL hoặc gateway thanh toán.

### 6.1. TTL và eviction làm giảm phạm vi dedup

Ví dụ đơn hàng được tạo lúc 09:00, Redis giữ `COMPLETED` với TTL 24 giờ. Sau 24 giờ một client gửi lại request cũ; Redis xem là `ABSENT`. Nếu nghiệp vụ cần bảo vệ lâu hơn một ngày, **database vẫn phải nhớ request/business ID**.

Ngay trước 24 giờ, Redis có thể evict key nếu `maxmemory-policy` cho phép. Hoặc replica sau failover chưa được nhận ghi `COMPLETED`. Vì vậy thiết kế phải chấp nhận việc Redis có thể trả trạng thái thiếu/stale, và lớp giao dịch sẽ trả kết quả chính xác.

### 6.2. Không cache lỗi tùy tiện

Không nên lưu mọi `500` vào Redis và replay vô hạn như một kết quả giao dịch chính thức:

- `400` do request vô hiệu trước khi side effect: có thể lưu có thời hạn nếu hợp đồng yêu cầu cùng request luôn nhận cùng lỗi.
- `409` vì cùng key nhưng payload khác: là lỗi idempotency phải được phát hiện qua fingerprint.
- `500`/timeout khi gọi provider: có thể **không rõ đã thành công**, cần truy vấn trạng thái trước khi quyết định retry hoặc phản hồi cuối.
- `201`/`200` với mã tài nguyên hoặc outcome đã commit: có thể lưu reference đã xác thực để replay.
- Lỗi nghiệp vụ xác định như “đã hết chỗ” cần quy định có phải outcome cuối của **cùng request** hay được phép retry khi điều kiện thay đổi; hợp đồng API phải nói rõ.

## 7. Mẫu kiến trúc mạnh hơn: Redis làm lớp tăng tốc, database giữ bất biến

Redis thực hiện **fast-path**: trả nhanh trạng thái hoàn tất, giảm đồng thời, hỗ trợ giới hạn retry. Database giao dịch giữ **business invariant**.

Giả sử API checkout Java/Spring dùng PostgreSQL. Một bảng minh họa:

~~~sql
CREATE TABLE checkout_idempotency (
    tenant_id        text        NOT NULL,
    idempotency_key  text        NOT NULL,
    request_hash     text        NOT NULL,
    state            text        NOT NULL,
    order_id         text,
    response_status  integer,
    response_body    jsonb,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, idempotency_key)
);

-- Chống hai request tạo hai order cho cùng business checkout,
-- kể cả khi chúng dùng hai idempotency key khác nhau.
ALTER TABLE orders
  ADD CONSTRAINT uk_orders_tenant_checkout
  UNIQUE (tenant_id, checkout_intent_id);
~~~

Đây là schema ví dụ, cần thiết kế retention, phạm vi tenant, indexing, mã hóa và trạng thái phù hợp. Với PostgreSQL, **unique constraint** là hàng rào đồng thời đáng tin cậy trong transaction. Một transaction hoàn tất nên ghi:

1. Định danh idempotency + fingerprint.
2. Thay đổi dữ liệu nghiệp vụ (ví dụ tạo order nếu chưa tồn tại).
3. Receipt/kết quả đủ để truy vấn và replay.

Nếu cả ba mục nằm **trong cùng một database transaction**, khi transaction commit thì record kết quả và hiệu ứng đơn hàng không thể “một cái có, một cái không” chỉ vì tiến trình Java chết. Sau commit, cập nhật Redis là thao tác cache có thể thử lại. Nếu commit thành công nhưng Redis chết, API tiếp theo lấy kết quả từ database.

### 7.1. Dòng xử lý được đề xuất

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API Java
    participant R as Redis
    participant D as PostgreSQL
    C->>A: POST /orders + Idempotency-Key K
    A->>R: Claim K, fingerprint F
    R-->>A: ACQUIRED
    A->>D: Transaction: đảm bảo unique(K) và business key
    D-->>A: Commit order 42 + receipt
    A->>R: COMPLETED(K, order 42)
    R-->>A: OK
    A-->>C: 201 Created, order 42
    Note over C,D: Mạng rớt trước khi client thấy kết quả
    C->>A: Retry cùng K, F
    A->>R: Read/claim K
    R-->>A: REPLAY order 42
    A-->>C: Kết quả của order 42
~~~

Trong biểu đồ, Redis có thể hết hạn hoặc mất dữ liệu. **Nhánh dự phòng bắt buộc**: nếu Redis trả `ABSENT` hoặc trạng thái không rõ, application phải dựa vào database để phát hiện/khôi phục outcome. Không nên lấy “ACQUIRED” ở Redis làm lý do bỏ unique constraint trong database.

### 7.2. Pseudocode cho service Java

Đoạn sau diễn tả luồng và hợp đồng của các thành phần; các class `redisIdempotency` và `orderTx` là adapter cần hiện thực theo Spring Data Redis/JPA/JDBC/Lettuce thực tế. Chức năng `orderTx.commitOrFindExisting` phải dùng transaction và ràng buộc duy nhất ở database.

~~~java
ApiResult checkout(AuthenticatedUser user,
                   String idempotencyKey,
                   CheckoutRequest request) {
    requireValidKey(idempotencyKey);

    String tenant = user.tenantId();
    String fingerprint = canonicalSha256(user, request);
    String redisKey = keyFor(tenant, user.id(), idempotencyKey);

    // Truy vấn durable receipt ở đây hoặc ở transaction bên dưới.
    Optional<ApiResult> saved = orderTx.findCompleted(tenant, idempotencyKey);
    if (saved.isPresent()) {
        return saved.get();
    }

    String owner = UUID.randomUUID().toString();
    ClaimResult claim = redisIdempotency.tryClaim(
        redisKey, fingerprint, owner, Duration.ofSeconds(30)
    );

    if (claim.isPayloadConflict()) {
        throw new ConflictException("Idempotency key reused with other payload");
    }
    if (claim.isCompleted()) {
        return orderTx.verifyOrReturn(claim.resultReference(), tenant);
    }
    if (claim.isInProgress()) {
        throw new ProcessingException("Retry later with same idempotency key");
    }
    if (!claim.isAcquired()) {
        // Redis unavailable / unknown: dùng đường DB-only được bảo vệ bởi unique key,
        // hoặc trả 503 nếu policy không cho phép degraded mode.
        return orderTx.commitOrFindExisting(tenant, idempotencyKey, fingerprint, request);
    }

    // Transaction DB phải chống trùng ngay cả khi nhiều instance cùng vào đây.
    // Xử lý external payment cần flow/outbox/reconciliation riêng.
    ApiResult result = orderTx.commitOrFindExisting(
        tenant, idempotencyKey, fingerprint, request
    );

    // Cache chỉ là tối ưu. Redis complete lỗi không đảo ngược DB commit.
    redisIdempotency.completeIfOwner(
        redisKey, fingerprint, owner,
        result.status(), result.orderId(), Duration.ofHours(24)
    );
    return result;
}
~~~

Trong hiện thực production, `findCompleted` cần kiểm tra **cùng fingerprint** của idempotency key trước khi replay; `verifyOrReturn` cũng phải kiểm tra scope tenant/user và tính hợp lệ của reference. `commitOrFindExisting` không được trả thành công cho một key cũ có payload khác. Nếu database cho thấy trạng thái `PROCESSING/UNKNOWN`, API cần nhánh chờ/tra cứu/đối soát thay vì tạo đơn mới.

Đặc biệt, phải xem độ dài transaction và concurrency: nếu muốn tránh khóa bảng lâu, thiết kế phân tách claim bền vững, work queue, transaction commit ngắn và trạng thái phục hồi, rồi xác nhận outcome. Đoạn pseudocode minh họa nguyên tắc chứ không phải mã Java đã có thể biên dịch độc lập.

### 7.3. Gọi hệ thống thanh toán bên ngoài

Không thể mở một PostgreSQL transaction rồi coi HTTP call đến payment gateway nằm trong cùng transaction. Các bước an toàn thường là:

1. Ghi **payment intent** có `merchantOperationId` duy nhất và trạng thái bền vững.
2. Gửi cùng **provider idempotency key** nếu provider hỗ trợ; mọi retry của cùng giao dịch giữ key đó.
3. Khi timeout, truy vấn trạng thái theo operation ID/webhook và **đối soát** trước khi gửi hành động mới.
4. Lưu trạng thái provider và order vào database, có invariant ngăn double capture/charge.
5. Dùng outbox nếu cần phát sự kiện sau commit, và consumer có dedup theo event ID.

Nếu provider **không** hỗ trợ idempotency và cũng không thể truy vấn kết quả đáng tin cậy, hệ thống không thể cam kết tuyệt đối “không bao giờ phát sinh hai hiệu ứng” chỉ với Redis lock. Khi đó cần thiết kế thỏa thuận với provider hoặc một quy trình xử lý ngoại lệ, không quảng bá “exactly once”.

## 8. Khử trùng lặp trong Redis Streams và job worker

### 8.1. Vì sao `XACK` không đủ?

Consumer group có thể nhận message qua `XREADGROUP`. Entry chưa `XACK` nằm trong Pending Entries List (PEL), có thể được đọc/claim lại bằng cơ chế redelivery như `XAUTOCLAIM` hoặc `XCLAIM` theo chính sách.

~~~text
T0  Worker A nhận event ID e-19 từ Streams
T1  A cập nhật đơn hàng trong PostgreSQL
T2  A chết trước khi XACK
T3  Worker B claim lại event e-19
T4  Nếu handler không lũy đẳng: tác động nghiệp vụ chạy lần hai
~~~

Ngược lại, nếu `XACK` **trước** lúc transaction PostgreSQL commit rồi worker chết, event có thể bị bỏ qua mà hiệu ứng chưa xảy ra. Không có thứ tự `XACK`/commit nào tự tạo được transaction nguyên tử giữa Redis và PostgreSQL.

### 8.2. Dùng event ID với processed-events table

Phương án phổ biến cho consumer:

~~~sql
CREATE TABLE processed_events (
    consumer_name text        NOT NULL,
    event_id      text        NOT NULL,
    processed_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Trong **một transaction PostgreSQL**, worker:

1. Chèn `(consumer_name, event_id)` hoặc kiểm tra đã có, dựa trên unique constraint.
2. Nếu event chưa xử lý: áp dụng thay đổi đơn hàng và commit cùng record `processed_events`.
3. Nếu event đã có: không lặp side effect; coi như xử lý thành công.
4. Sau commit, gọi `XACK` cho entry Redis Streams. Nếu `XACK` bị mất, redelivery sẽ kiểm tra database và bỏ qua hiệu ứng cũ.

Phải định nghĩa rõ `event_id` là **định danh sự kiện nghiệp vụ ổn định**. Redis Stream entry ID có thể dùng cho dedup trong **một stream cụ thể**, nhưng nếu cùng sự kiện nghiệp vụ được publish lại thành entry ID mới, chỉ dùng Redis entry ID sẽ không phát hiện trùng. Khi cần, lưu `businessEventId` trong payload và scope theo nhà phát/loại sự kiện.

Với event làm thay đổi thứ tự hoặc số lượng (ví dụ `INCR` số tiền đã thu), cần thêm business invariant và ordering/version. Chặn cùng event ID không tự xử lý trường hợp event A và B bị giao đảo thứ tự.

### 8.3. Redis Set làm cửa sổ dedup ngắn

Với dữ liệu **có thể tái xử lý và không gây hậu quả nghiêm trọng**, một Redis `Set` có thể dùng để ghi dấu event đã thấy:

~~~redis
SADD seen:analytics:2026-11-29 event-1432
SISMEMBER seen:analytics:2026-11-29 event-1432
EXPIRE seen:analytics:2026-11-29 86400
~~~

`SADD` trả `1` nếu phần tử mới, `0` nếu đã có. Đây là thao tác atomic với một Set key. Tuy nhiên, nếu **đánh dấu đã thấy trước side effect** và tiến trình chết, lần retry có thể bỏ qua tác vụ chưa thực hiện. Nếu **đánh dấu sau side effect**, crash giữa hai bước có thể tạo trùng. Redis Set phù hợp cho best-effort dedup có TTL hoặc như lớp tối ưu **trước một hệ thống có business invariant bền vững**.

Không dùng Bloom filter hoặc thống kê xác suất làm hàng rào cuối cho thanh toán: false positive có thể làm bỏ sót một giao dịch chưa từng xử lý.

### 8.4. Những điểm cần nhớ khi làm việc với Streams

- `XACK` xác nhận xử lý đối với một consumer group; nó không “xóa” entry khỏi stream và không xác nhận transaction ngoài Redis đã commit.
- `XPENDING`/`XAUTOCLAIM` giúp quan sát/thu hồi công việc từ consumer cũ; xử lý lại phải idempotent.
- Nếu thêm TTL, trimming (`XTRIM`), giới hạn `MAXLEN` hoặc retention của stream, phải bảo đảm thời gian cần thiết để retry và đối soát.
- Redis Stream ID mang tính định danh entry trong stream; khi triển khai producer có retry `XADD *`, cần mang **businessEventId** ổn định trong payload để nhận diện cùng sự kiện được publish nhiều lần.
- Khóa dedup và stream có thể nằm ở các hash slot khác nhau trong Redis Cluster; không dựa vào Lua/`MULTI` để gộp nhiều slot trong một atomic transaction.

## 9. Chọn công cụ Redis cho từng bài toán

| Công cụ | Trường hợp nên dùng | Giới hạn |
|---|---|---|
| `SET key token NX PX ttl` | Giành lease/lock ngắn, chặn nhiều worker cùng chạy một đoạn xử lý | Không lưu outcome; lease hết hạn không thu hồi side effect bên ngoài |
| `Hash + Lua` | Claim trạng thái, so fingerprint, replay kết quả, compare owner nguyên tử trên **một key** | Redis mất key vẫn mất bằng chứng; không thay thế transaction ngoài Redis |
| `Set + SADD` | Dấu vết event đã thấy trong cửa sổ thời gian, analytics/job best effort | Crash giữa mark và effect gây mất hoặc trùng; Set lớn cần giới hạn retention |
| `Sorted Set` | Theo dõi deadline/retry và dọn job theo score thời gian | Không tự bảo vệ business invariant; cần xử lý race trong worker |
| `Streams` | Phân phối sự kiện/job và quản lý consumer group, PEL | At-least-once thường cần handler idempotent, không có atomicity với database |
| `MULTI/EXEC` | Nhóm lệnh Redis trong transaction Redis | Không rollback toàn bộ theo cơ sở dữ liệu và không gộp với HTTP/PostgreSQL |
| PostgreSQL unique constraint/transaction | Giữ duy nhất business key/receipt và cập nhật dữ liệu nghiệp vụ bền vững | Cần thiết kế locking, isolation và failover DB; không tự bảo vệ HTTP call đến dịch vụ ngoài |

**Quy tắc chọn:** Redis làm lớp điều phối và cache trạng thái nhanh; database hoặc hệ thống nghiệp vụ nguồn phải kiểm soát tác động không được lặp. Với job ít rủi ro có thể dùng Redis-only theo SLA được chấp nhận, nhưng phải ghi rõ cửa sổ mất/trùng có thể xảy ra.

## 10. Java client, timeout và giao thức retry

### 10.1. Retry có cùng danh tính

Giả sử Java client gọi REST API:

~~~java
String idemKey = UUID.randomUUID().toString(); // Tạo một lần cho ý định đặt hàng
CheckoutRequest request = buildCheckoutRequest();

for (int attempt = 1; attempt <= 3; attempt++) {
    try {
        return checkoutApi.createOrder(request, idemKey);
    } catch (RetryableTimeoutException e) {
        // Retry cùng key và cùng payload.
        backoffWithJitter(attempt);
    }
}

throw new UnknownOutcomeException(
    "Cần tra cứu trạng thái checkout theo idempotency key trước khi tạo yêu cầu mới"
);
~~~

Đây là mã giả để mô tả protocol retry; adapter HTTP, timeout, số lần thử và phương thức tra cứu outcome phải được hiện thực theo môi trường thực tế. **Không tạo `UUID.randomUUID()` trong mỗi lần retry.** Client phải giữ key bền qua app restart hoặc kết nối bị mất nếu retry có thể diễn ra sau đó.

### 10.2. Khi nhiều client cùng retry

API nên định nghĩa rõ:

| Tình huống | Phản hồi gợi ý |
|---|---|
| Cùng key + cùng fingerprint, đã hoàn tất | Trả lại outcome/receipt, cùng order/payment ID |
| Cùng key + fingerprint khác | `409 Conflict` hoặc lỗi khác được hợp đồng quy định |
| Cùng key + đang xử lý | `202 Accepted` cùng cách polling, hoặc `409 Conflict` + `Retry-After` |
| Outcome chưa rõ vì timeout provider | `202` và endpoint tra cứu; không tự khởi tạo giao dịch mới |
| Key hết retention Redis nhưng đã có record DB | Tra DB và replay/cấp lại kết quả của cùng hiệu ứng |
| Redis unavailable | Đi theo đường giao dịch bền vững đã thiết kế hoặc trả lỗi tạm thời; không bỏ qua chặn trùng |

Không mặc định `Retry-After` luôn khiến mọi HTTP client thực hiện đúng cách; cần tài liệu hóa và tích hợp client với timeout/backoff có jitter. Sự khác nhau giữa `202` và `409` là quyết định hợp đồng API, không phải quy tắc của Redis.

### 10.3. Timeout không phải rollback

Ví dụ client đặt timeout 2 giây. PostgreSQL commit ở giây 1,9 nhưng server trả HTTP chậm tới giây 2,1. Client thấy timeout. Điều đó **không có nghĩa database chưa commit**.

Do đó:

- Không tự retry theo key mới khi thấy `SocketTimeoutException` hoặc timeout ứng dụng.
- Với giao dịch bên ngoài, không kết luận thất bại chỉ vì kênh phản hồi bị ngắt.
- Thiết kế endpoint truy vấn theo idempotency key/business operation ID; phân biệt `PENDING`, `SUCCEEDED`, `FAILED_FINAL`, `UNKNOWN`.
- Lưu kết quả/receipt đủ để đối soát, đồng thời tránh để log/Redis chứa dữ liệu thanh toán nhạy cảm không cần thiết.

## 11. RPO/RTO, replication và vận hành cụm Redis

### 11.1. Redis failover có thể làm mất marker chống trùng

Một primary nhận `HSET`/Lua rồi trả thành công. Nếu nó lỗi trước khi replica nhận được write đó, replica sau failover có thể không có key. Ngay cả khi bật AOF, độ bền còn phụ thuộc `appendfsync`, disk, quá trình phục hồi và loại lỗi. Backup RDB tạo theo chu kỳ không bảo toàn mọi marker mới.

Khi phục hồi cache idempotency từ backup cũ:

- Một số marker `COMPLETED` có thể không còn; không coi đó là chứng cứ giao dịch chưa tồn tại.
- Một số marker `PROCESSING` cũ có thể còn nhưng lease của chúng đã hết; không coi đó là worker đang xử lý thật.
- Các khóa đã hết TTL không được tự kéo dài retention do quá trình restore.
- Cần phát hiện/đối soát những trạng thái DB đã commit nhưng Redis chưa ghi outcome.

Vì vậy RPO của **marker Redis** có thể khác RPO của **hiệu ứng nghiệp vụ**. Nếu chính sách yêu cầu RPO = 0 đối với tiền/đơn, cần thiết kế hàng rào duy nhất bền vững và kiểm tra failover với dữ liệu nguồn, không lấy mỗi trạng thái Redis làm bảo đảm.

### 11.2. Hot key, phân vùng và giới hạn RAM

Idempotency key cá biệt có thể rất nóng khi hàng nghìn client retry cùng thao tác; Lua trên một key vẫn tuần tự và contention có thể tăng. Tối ưu bằng:

- Trả `PROCESSING`/`COMPLETED` nhanh, không gọi nguồn trong Lua.
- Dùng kết quả gọn, tham chiếu order ID thay vì response lớn và nhạy cảm.
- Phân bố namespace/tenant hợp lý trên Redis Cluster; tránh gộp tất cả vào một hash slot.
- Đặt TTL theo cửa sổ retry, đo `used_memory`, `evicted_keys`, latency Lua và các lần claim thất bại.
- Kiểm soát rate limit theo principal để không tạo lượng idempotency key mới vô hạn do tấn công hoặc client lỗi.

Ví dụ 2 triệu request có marker tồn tại đồng thời, mỗi marker trung bình 1 KiB dữ liệu ứng dụng đã là **xấp xỉ 2 GiB trước Redis key overhead, allocator, replication, persistence và fragmentation**. Phải thử tải/đo `MEMORY USAGE` với kiểu Hash/String và cấu hình thực, không lấy kích thước JSON thô làm tổng RAM.

### 11.3. Dọn dữ liệu và retention

- TTL Redis dùng để hạn chế bộ nhớ của marker tạm thời.
- Record giao dịch bền vững có chính sách retention và audit theo nghiệp vụ; khi xóa theo yêu cầu dữ liệu cá nhân, vẫn cần giữ **mã định danh/bằng chứng tối thiểu được phép** để chống tái xử lý trái quy tắc.
- Không dùng `KEYS idem:*` trong production để thống kê/xóa hàng loạt; dùng metrics, index phụ được thiết kế hoặc `SCAN` có kiểm soát khi thật sự cần.
- Redis ACL cấp quyền `EVAL`/`EVALSHA` và nhóm lệnh phù hợp ở phạm vi cần thiết; secrets nằm ở cơ chế quản lý bí mật.

## 12. Giám sát và kiểm thử đúng lỗi phân tán

### 12.1. Metrics

| Metric | Điều cần quan sát |
|---|---|
| `idempotency_claim_acquired_total` | Bao nhiêu request xử lý mới |
| `idempotency_replay_total` | Bao nhiêu retry nhận lại outcome |
| `idempotency_conflict_total` | Cùng key bị dùng với payload khác |
| `idempotency_in_progress_total` | Tranh chấp của request đang chạy |
| `idempotency_unknown_outcome_total` | Số giao dịch cần đối soát |
| `idempotency_redis_miss_db_hit_total` | Redis mất/TTL hết nhưng DB đã có outcome |
| `idempotency_lease_expired_total` | Job vượt lease, nguy cơ hai worker cùng thực thi |
| `business_duplicate_prevented_total` | Unique constraint/business invariant chặn thực thi trùng |
| `stream_redelivery_total`, `stream_pending_age_seconds` | Stream xử lý lại hoặc đang bị kẹt |
| `redis_evicted_keys`, `redis_replication_lag` | Chất lượng cache marker và rủi ro failover |

Không gắn idempotency key, user ID, order ID trực tiếp vào label Prometheus vì cardinality lớn và nguy cơ lộ dữ liệu. Trace/log có thể dùng request ID đã được kiểm soát truy cập; fingerprint và payload nhạy cảm cần được xử lý theo chính sách log.

### 12.2. Ma trận thử nghiệm

| Ca thử | Dữ kiện | Kết quả bắt buộc |
|---|---|---|
| Hai request đến cùng lúc với cùng key/payload | 2 Java instance | Một hiệu ứng nghiệp vụ, request còn lại chờ/replay |
| Cùng key nhưng payload khác | Body khác số tiền hoặc cart | Lỗi conflict, không tạo hiệu ứng mới |
| Client timeout sau commit DB | Mất HTTP response | Retry cùng key nhận đúng receipt/order cũ |
| Worker chết sau claim trước commit | Redis còn PROCESSING | Retry an toàn sau timeout/đối soát, không bị kẹt vô hạn |
| Worker chết sau commit trước complete Redis | DB có order, Redis PROCESSING | Retry tra DB và replay, không tạo order thứ hai |
| Lease hết hạn khi worker A chưa xong | B claim lại | Không nhân đôi side effect; A không ghi/xóa trạng thái của B |
| Failover mất marker Redis | Primary lỗi ngay sau claim/complete | Business unique constraint vẫn chặn trùng |
| Eviction hoặc TTL xóa key | DB vẫn giữ transaction | Retry muộn vẫn tìm được outcome hoặc bị chặn trùng |
| Stream đã commit nhưng chưa XACK | Redelivery đến consumer B | `processed_events`/business key chặn cập nhật lặp, sau đó có thể XACK |
| Stream ACK trước commit (mô phỏng lỗi thiết kế) | Worker chết sau ACK | Test chứng minh nguy cơ bỏ sót; sửa thứ tự và transaction |
| Provider trả timeout nhưng charge thành công | Không thấy response | Tra provider bằng operation ID; không gửi charge mới |
| Redis unavailable | Không kết nối | DB-only với unique constraint hoặc degraded-mode lỗi có kiểm soát |

Kiểm tra theo **hiệu ứng quan sát được**: số order, số lần capture tiền, tình trạng unique constraint, event được áp dụng, bản ghi receipt và API status. Chỉ đếm số lệnh `SET NX` thành công là chưa đủ.

### 12.3. Tình huống tính toán

Một API tạo đơn nhận 5 request có cùng `Idempotency-Key` trong 3 giây. Nếu Redis claim đúng, một request có thể đạt `ACQUIRED` và bốn request thấy `PROCESSING` hoặc `REPLAY`. Tuy vậy, **số lần Redis claim = 1 không chứng minh số lần charge = 1**, vì worker giữ lease có thể timeout sau khi provider charge rồi bị chạy lại.

Để chứng minh “một checkout chỉ có một giao dịch charge”, phải xem:

1. `checkout_intent_id` có unique constraint/bản ghi durable.
2. Mọi gọi provider cùng operation ID/idempotency key.
3. Response timeout được đối soát trước khi retry.
4. Dữ liệu từ database/provider cho thấy đúng một capture hợp lệ.

## 13. Bài tập thực hành

Hệ thống Java dùng PostgreSQL làm nguồn dữ liệu đơn hàng, Redis Cluster để lưu marker idempotency và Redis Streams cho worker gửi email xác nhận. Khách hàng gọi `POST /orders` với `Idempotency-Key: K-42`; API có processing lease 20 giây, completed retention Redis 24 giờ.

Tình huống:

~~~text
10:00:00  Request A với K-42 tạo PROCESSING trên Redis
10:00:02  A commit order #9001 vào PostgreSQL
10:00:03  A chết trước khi ghi COMPLETED vào Redis và trả HTTP
10:00:10  Request B retry cùng K-42; Redis vẫn thấy PROCESSING
10:00:21  Processing lease đã hết; request C retry cùng K-42
10:00:22  Worker Streams xử lý email event #E77, gửi thành công
10:00:23  Worker chết trước XACK; event #E77 có thể được claim lại
10:00:24  Redis primary của shard lưu marker failover, key K-42 biến mất
~~~

Hãy trả lời:

1. Vì sao sau 10:00:21 Redis có thể cho một request mới `ACQUIRED`, nhưng ứng dụng **không được tạo đơn thứ hai**?
2. Những trường nào cần lưu ở PostgreSQL để B/C đối soát đúng `K-42` và fingerprint? Nếu B gửi cùng key nhưng khác cart, API phải làm gì?
3. Nên lưu kết quả `COMPLETED` như thế nào để lần retry nhận lại `order #9001`? Nếu cập nhật Redis thất bại, hệ thống phải dựa vào nguồn nào?
4. Vì sao Redis Streams có thể gửi email xác nhận hai lần? Thiết kế `processed_events` và cơ chế gửi email/provider phải chú ý điểm nào?
5. Nếu yêu cầu “mỗi khách chỉ bị tính tiền một lần cho cùng checkout”, những bằng chứng nào cần có khi diễn tập failover?

**Gợi ý:** lease Redis chỉ kiểm soát khoảng xử lý. PostgreSQL phải có unique constraint cho `(tenant, idempotency_key)` và/hoặc `checkout_intent_id`, lưu fingerprint, trạng thái, order ID, receipt cùng transaction. C sẽ tra durable outcome và trả lại #9001. B với payload khác bị conflict. Email cũng là external side effect; đánh dấu event đã xử lý trong PostgreSQL trước khi gửi email có nguy cơ bỏ sót, đánh dấu sau khi gửi có nguy cơ gửi trùng. Cần outbox/job state, provider idempotency hoặc chính sách chấp nhận/đối soát khi không thể xác nhận kết quả gửi, thay vì tin rằng `XACK` đủ để đảm bảo đúng một email.

## 14. Ghi nhớ để áp dụng

- **Tính lũy đẳng** là cam kết cùng một logical operation không tạo thêm tác động nghiệp vụ ngoài lần hợp lệ đầu; **deduplication** giúp nhận ra các lần giao nhận trùng.
- Key phải gắn với tenant/principal, endpoint hoặc operation và fingerprint của payload; **retry phải giữ nguyên key và payload**.
- Redis `SET NX`, `Hash + Lua`, TTL và owner token rất hữu ích cho claim/replay, nhưng chỉ nguyên tử **trong Redis**. Lease hết hạn, eviction, persistence và failover có thể làm mất marker hoặc tạo cơ hội chạy lại.
- Với đơn hàng/thanh toán, dùng **business ID + database unique constraint + transaction + receipt bền vững**; với dịch vụ ngoài, thêm idempotency/reconciliation phù hợp.
- Với Redis Streams, `XACK` không nguyên tử với ghi database; consumer phải có xử lý lũy đẳng và nhận diện cùng business event.
- Kiểm thử phải cố ý gây timeout, crash sau commit, lease expiry, failover, redelivery và replay; đánh giá **hiệu ứng nghiệp vụ cuối cùng**, không chỉ trạng thái khóa Redis.
