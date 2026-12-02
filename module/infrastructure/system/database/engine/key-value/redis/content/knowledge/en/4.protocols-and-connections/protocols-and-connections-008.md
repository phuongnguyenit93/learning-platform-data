# Kết nối lại, thử lại và nguy cơ thực thi lệnh nhiều lần

Redis thường được dùng để lưu cache, bộ đếm, trạng thái phiên, khóa điều phối và dữ liệu phục vụ xử lý bất đồng bộ. Các ứng dụng này giao tiếp với Redis qua kết nối TCP (hoặc TLS trên TCP), thường thông qua connection pool hay client có khả năng tự kết nối lại. Vì mạng, tiến trình client và máy chủ đều có thể gặp sự cố, **khôi phục được kết nối không có nghĩa là biết chắc lệnh trước đó đã chạy hay chưa**.

Tài liệu này tập trung vào ba quyết định cần tách bạch: khôi phục đường truyền, thử gửi lại yêu cầu và bảo đảm tác động nghiệp vụ chỉ xảy ra theo số lần mong muốn. Đây là một phần quan trọng của thiết kế ứng dụng Redis tin cậy, bên cạnh việc hiểu cấu trúc dữ liệu, TTL, replication và Redis Cluster.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt lỗi kết nối, lỗi timeout và **kết quả thực thi không xác định** của một lệnh Redis.
- Giải thích vì sao thử lại lệnh như `INCR`, `LPUSH` hoặc `XADD` có thể làm thay đổi dữ liệu nhiều lần.
- Phân loại lệnh có thể thử lại theo tính idempotent (lặp lại cùng yêu cầu mà không làm tăng thêm tác động mong muốn).
- Thiết kế cơ chế thử lại có giới hạn, backoff và request ID để chống xử lý trùng.
- Nhận diện giới hạn của Lua script, transaction, Redis Streams, persistence và failover đối với bài toán này.

## 2. Vì sao timeout không đồng nghĩa với lệnh thất bại?

Với một lệnh thông thường, client gửi yêu cầu theo Redis Serialization Protocol (RESP), Redis xử lý lệnh rồi gửi phản hồi. TCP giúp truyền byte theo thứ tự trên một kết nối còn hoạt động, nhưng không cung cấp cho ứng dụng một bản ghi bền vững xác nhận giao dịch nghiệp vụ đã hoàn tất.

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant R as Redis
    A->>R: INCR orders:paid
    Note over R: Bộ đếm tăng từ 10 lên 11
    R--xA: Phản hồi 11 bị mất
    Note over A: Timeout, chưa biết lệnh đã chạy
    A->>R: INCR orders:paid (thử lại)
    Note over R: Bộ đếm tăng từ 11 lên 12
    R-->>A: 12
```

Ứng dụng chỉ muốn ghi nhận một đơn hàng thanh toán thành công, nhưng một yêu cầu nghiệp vụ đã làm bộ đếm tăng hai lần. Nếu chỉ nhìn vào lần gọi cuối, ứng dụng thấy lệnh Redis thành công và dễ bỏ qua việc ghi thừa.

Các thời điểm lỗi có thể xảy ra:

| Thời điểm xảy ra sự cố | Điều có thể biết | Hệ quả khi thử lại |
| --- | --- | --- |
| Kết nối không thiết lập được, chưa gửi lệnh | Lần gọi đó chưa đến Redis | Có thể gửi lệnh sau khi kết nối lại, nếu chắc chắn chưa có lần gửi trước |
| Client đã ghi byte vào socket, sau đó mất kết nối | Chưa chắc Redis đã nhận đủ hoặc thực thi | Cần xem kết quả là **không xác định** |
| Redis đã thực thi, phản hồi mất trên đường về | Tác động đã xảy ra nhưng client không biết | Gửi lại lệnh không idempotent sẽ tạo tác động lần nữa |
| Client nhận được phản hồi thành công | Có bằng chứng lệnh được xử lý tại máy chủ đã trả lời | Không tự động suy ra dữ liệu chắc chắn sống sót sau mọi tình huống failover |
| Lệnh bị từ chối rõ ràng trước khi thực thi | Có thể xác định yêu cầu chưa được áp dụng, tùy loại lỗi | Có thể sửa nguyên nhân và thử lại, cần xét cả chuỗi lệnh liên quan |

**Ghi byte thành công vào socket chưa phải là xác nhận Redis đã thực thi.** Tương tự, timeout của Future, yêu cầu hủy ở phía client hoặc đóng socket không tự động hoàn tác lệnh đang chạy trên Redis. Đặc biệt với pipelining, có thể một số lệnh trong lô đã chạy trong khi toàn bộ phản hồi chưa đến ứng dụng.

Một API nội bộ nên phân biệt tối thiểu ba trạng thái:

- `SUCCESS`: có phản hồi thành công phù hợp với yêu cầu.
- `FAILED`: có bằng chứng yêu cầu không được áp dụng hoặc bị từ chối rõ ràng.
- `UNKNOWN`: không đủ bằng chứng để khẳng định đã áp dụng hay chưa, ví dụ timeout sau khi có khả năng đã gửi lệnh.

Không nên tự biến mọi `UNKNOWN` thành `FAILED`, cũng không nên xem mọi ngoại lệ mạng là căn cứ để phát lại vô điều kiện.

## 3. Kết nối lại khác với thực thi lại

**Reconnect** là tạo lại kênh truyền hoặc phục hồi connection do client quản lý. **Retry** là thực hiện thêm một lần gửi yêu cầu nghiệp vụ. Một client Redis có thể hỗ trợ tự kết nối lại mà không tự động phát lại mọi lệnh đang xử lý; cũng có client lưu hàng đợi lệnh lúc mất kết nối hoặc có chính sách gửi lại tùy cấu hình và phiên bản.

Do đó, khi dùng Java client như Jedis hoặc Lettuce, cần kiểm tra các hành vi thực tế sau:

1. Lệnh gửi trong lúc ngắt kết nối bị từ chối, xếp hàng hay chờ kết nối lại?
2. Lệnh **đang chờ phản hồi** khi socket đứt được báo lỗi, giữ pending hay được tự phát lại?
3. Timeout chỉ làm hết hạn thời gian đợi của caller hay còn ảnh hưởng tới hàng đợi gửi?
4. Connection pool phát hiện và thay thế connection hỏng bằng cách nào?
5. Thư viện có tính năng retry ở lớp driver, trong framework hoặc do mã ứng dụng tự viết không?

Nếu cả driver, tầng service, HTTP gateway và message consumer đều thử lại, một yêu cầu có thể bị nhân số lần thực thi. Ví dụ mỗi tầng thử tối đa ba lần có thể tạo nhiều lần gửi thực tế hơn dự kiến. Phải quản lý **ngân sách retry từ đầu đến cuối**.

### 3.1. Trạng thái gắn với kết nối

Kết nối TCP mới không mang nguyên vẹn mọi trạng thái của kết nối cũ. Tùy chế độ vận hành, client hoặc ứng dụng cần thiết lập lại xác thực, lựa chọn database, tên client và các chế độ theo connection như `READONLY`, client-side caching/tracking hoặc đăng ký Pub/Sub. Các thư viện có thể tự khôi phục một phần, nhưng không được giả định mọi trạng thái sẽ được phục hồi.

Đặc biệt:

- `WATCH` theo dõi khóa trong phạm vi connection; ngắt kết nối làm mất ngữ cảnh transaction đó.
- `MULTI` và các lệnh đang xếp hàng trong transaction không thể được tiếp tục từ connection mới như thể không có gì xảy ra.
- Subscriber Pub/Sub có thể phải đăng ký lại; thông điệp phát trong thời gian mất kết nối không tự xuất hiện lại.
- Blocking command như `BLPOP` hoặc `XREADGROUP BLOCK` cần được xử lý theo trạng thái thực tế sau khi reconnect, tránh tự suy luận rằng lần chờ cũ chưa có tác động.
- Khi Redis Cluster thay đổi topology, client có thể gặp `MOVED` hoặc `ASK` và cần điều hướng tới node phù hợp; điều này khác với việc tùy tiện gửi lại lệnh vì timeout không rõ kết quả.

### 3.2. Phân biệt loại đảm bảo thực thi

| Cách tiếp cận | Ý nghĩa ở mức yêu cầu | Đánh đổi |
| --- | --- | --- |
| *At-most-once attempt* | Không tự gửi lại một lần gọi có kết quả không rõ | Tránh một nguồn gây trùng, nhưng lệnh có thể chưa từng được áp dụng |
| *At-least-once delivery/attempt* | Tiếp tục gửi lại cho tới khi có xác nhận, trong giới hạn hệ thống còn khả dụng | Có thể thực thi lặp |
| *Effectively-once effect* | Cho phép gửi lại, nhưng nhận diện cùng yêu cầu và chặn tác động trùng | Cần thiết kế idempotency, thời hạn lưu và phạm vi dữ liệu phù hợp |

Không thể có bảo đảm “exactly once” tuyệt đối chỉ bằng tự reconnect hoặc tăng số lần retry. Mục tiêu thực tế thường là **một tác động nghiệp vụ cho mỗi request ID** trong một phạm vi và giả định vận hành đã xác định.

## 4. Lệnh nào an toàn khi thử lại?

Tính idempotent nói về **tác động khi thực hiện nhiều lần**, không đơn thuần về việc hai phản hồi có giống nhau hay không. Còn cần xét thao tác đồng thời của client khác, TTL và ý nghĩa nghiệp vụ.

| Lệnh / nhóm lệnh | Nhận xét khi phát lại cùng yêu cầu |
| --- | --- |
| `GET`, `HGET`, `EXISTS` | Chỉ đọc, không trực tiếp làm thay đổi dữ liệu. Kết quả có thể khác vì dữ liệu thay đổi giữa hai lần |
| `SET k v`, `HSET h f v` | Ghi lại cùng giá trị thường cho trạng thái cuối giống nhau nếu không có ghi cạnh tranh; `SET` lặp vẫn có thể ghi đè cập nhật mới |
| `SADD s member` | Thêm cùng phần tử nhiều lần không tạo nhiều bản sao; mã phản hồi số phần tử mới thêm có thể thay đổi |
| `INCR`, `DECR`, `INCRBY`, `HINCRBY`, `ZINCRBY` | Mỗi lần gọi thay đổi bộ đếm hoặc điểm số thêm một lần; **không idempotent** |
| `LPUSH`, `RPUSH`, `XADD ... *` | Mỗi lần gửi có thể tạo thêm phần tử hoặc stream entry; **không idempotent** |
| `LPOP`, `RPOP`, `BLPOP`, `GETDEL` | Có thể tiêu thụ hoặc xóa dữ liệu khác ở mỗi lần gọi; **không idempotent** |
| `EXPIRE k seconds`, `SET k v EX seconds` | Phát lại làm thời điểm hết hạn bị đẩy về sau; không nên xem là hoàn toàn idempotent theo thời gian |
| `SET k v NX` | Có điều kiện, hỗ trợ chống tạo trùng trong một số bài toán; lần gọi lại có thể nhận kết quả khác, và TTL hoặc việc xóa khóa làm thay đổi bảo đảm |
| `EVAL`, `FCALL`, `MULTI/EXEC` | Không tự idempotent; phụ thuộc các lệnh và kiểm tra nghiệp vụ bên trong |

Ví dụ với `SET order:123 status:paid`, việc ghi lại `paid` có vẻ không làm tăng tác động. Nhưng nếu một tiến trình khác đã chuyển trạng thái sang `refunded`, lần retry đến muộn có thể ghi đè `refunded` thành `paid`. Lúc này cần điều kiện về **phiên bản hoặc chuyển trạng thái hợp lệ**, không chỉ tính idempotent của cú pháp lệnh.

Một nguyên tắc đơn giản: **nếu lệnh có tính cộng dồn, tiêu thụ, sinh phần tử mới hoặc cập nhật tương đối theo thời gian, mặc định coi là nguy hiểm khi tự phát lại** cho đến khi có cơ chế chống trùng.

## 5. Ví dụ: tăng bộ đếm đơn hàng đúng một lần cho mỗi yêu cầu

Giả sử service nhận sự kiện “đơn hàng `ord-123` đã thanh toán” và dùng Redis để tăng bộ đếm:

```redis
INCR orders:paid-count
```

Nếu timeout xảy ra sau khi Redis tăng số đếm, lặp lại `INCR` sẽ tăng lần thứ hai. Đọc `GET orders:paid-count` sau timeout cũng không thể chứng minh lần tăng nào thuộc về yêu cầu `ord-123` vì các đơn hàng khác có thể xử lý đồng thời.

### 5.1. Dùng request ID ổn định và kiểm tra nguyên tử

Ứng dụng cần một `requestId` ổn định qua mọi lần retry của **cùng hành động nghiệp vụ**, ví dụ `pay:ord-123`. Không tạo UUID mới mỗi khi retry, vì như vậy mỗi lần gửi lại sẽ bị coi là một hành động mới.

Ta dùng hai khóa Redis:

- `idem:{shop42}:pay:ord-123`: lưu kết quả lần xử lý đầu tiên cho request ID.
- `orders:{shop42}:paid-count`: bộ đếm cần cập nhật.

Đoạn Lua sau đọc dấu vết idempotency, tăng bộ đếm nếu chưa xử lý, rồi lưu kết quả. Nó được thực thi bằng `EVAL` hoặc đưa vào Redis Function qua client:

```lua
-- KEYS[1] = idem:{shop42}:pay:ord-123
-- KEYS[2] = orders:{shop42}:paid-count
-- ARGV[1] = 86400 (thoi gian luu dau vet, tinh bang giay)

local ttl = tonumber(ARGV[1])
if not ttl or ttl < 1 or ttl ~= math.floor(ttl) then
    return redis.error_reply('TTL must be a positive integer')
end

local previous = redis.call('GET', KEYS[1])
if previous then
    -- Da xu ly: tra lai ket qua cu, khong tang bo dem.
    return {0, previous}
end

local count = redis.call('INCR', KEYS[2])
redis.call('SET', KEYS[1], tostring(count), 'EX', ttl)

-- 1 = moi xu ly; 0 = request ID da ton tai.
return {1, tostring(count)}
```

Trong điều kiện dữ liệu và khóa còn nguyên trên cùng primary:

1. Lần đầu nhận `pay:ord-123`, script chưa thấy khóa idempotency, tăng bộ đếm một lần, lưu kết quả trong 86.400 giây và trả về `{1, "1"}` (nếu bộ đếm ban đầu bằng 0).
2. Nếu phản hồi lần đầu bị mất, client gửi lại **cùng request ID**. Script thấy khóa đã tồn tại, trả `{0, "1"}` mà không tăng tiếp.
3. Một yêu cầu thanh toán khác phải có request ID khác, nên có thể tăng bộ đếm hợp lệ.

Lua script được Redis thực thi tuần tự so với các lệnh khác, vì vậy hai request đồng thời dùng cùng idempotency key không cùng vượt qua bước kiểm tra `GET`. Đây là ưu điểm quan trọng so với cách kiểm tra `EXISTS` rồi gửi `INCR` bằng hai lệnh rời rạc.

**Với Redis Cluster, tất cả khóa được truy cập trong một script phải nằm ở cùng hash slot**. Cặp khóa trên sử dụng cùng hash tag `{shop42}`. Client cũng cần gửi đầy đủ danh sách khóa qua `KEYS`; không suy tạo thêm khóa động trong script.

### 5.2. Phạm vi đảm bảo và giới hạn thực tế

Cơ chế trên cung cấp chống trùng **trong thời gian còn giữ idempotency key** và khi trạng thái cần thiết vẫn tồn tại. Không nên diễn đạt nó thành bảo đảm vĩnh viễn hoặc bền vững tuyệt đối:

- **Hết TTL:** nếu cùng request ID được gửi lại sau 24 giờ, Redis có thể coi đó là yêu cầu mới và tăng tiếp. Chọn thời gian lưu dựa trên thời hạn retry, khả năng phát lại thông điệp và yêu cầu nghiệp vụ; một số giao dịch phải lưu khóa lâu dài ở hệ thống bền vững.
- **Eviction / xóa khóa:** khi khóa idempotency bị loại khỏi bộ nhớ hoặc bị xóa, khả năng nhận diện yêu cầu cũ cũng mất. Cần lựa chọn memory policy và cách lưu dữ liệu cho phù hợp.
- **Failover / mất dữ liệu:** primary có thể đã phản hồi thành công nhưng bản ghi bộ đếm hoặc idempotency chưa tới replica được bầu lên, hoặc chưa được lưu bền. Replication bất đồng bộ và cấu hình persistence ảnh hưởng tới phạm vi bảo đảm. `WAIT` có thể giảm một số cửa sổ mất dữ liệu, nhưng không biến Redis thành giao dịch phân tán “exactly once”.
- **Lỗi khi đang chạy Lua:** tính nguyên tử của script chủ yếu ngăn lệnh từ client khác chen ngang, **không đồng nghĩa tự rollback mọi thao tác nếu script phát sinh lỗi sau khi đã ghi**. Phải kiểm tra tham số, kiểu dữ liệu, tràn số và điều kiện tài nguyên trước khi ghi; không coi Lua là transaction có rollback đầy đủ.
- **Dùng lại request ID với nội dung khác:** nếu `pay:ord-123` được gắn với hai nghiệp vụ khác nhau, cơ chế sẽ bỏ qua yêu cầu sau. Trong hệ thống thực tế nên lưu thêm fingerprint của loại thao tác, tenant và payload quan trọng, trả lỗi khi cùng ID nhưng dữ liệu khác.

Khi đơn hàng, thanh toán hoặc số dư tiền cần tính đúng ngay cả sau failover và khôi phục thảm họa, nên đặt ràng buộc duy nhất theo ID nghiệp vụ ở **nguồn dữ liệu có tính bền vững và giao dịch phù hợp**. Redis có thể đóng vai trò cache, trạng thái xử lý nhanh hoặc bộ lọc trùng bổ trợ.

### 5.3. Mẫu sai thường gặp: đặt cờ rồi mới cập nhật

```text
SET idem:pay:ord-123 1 NX EX 86400
    | nếu thành công
    v
INCR orders:paid-count
```

Nếu ứng dụng chết sau khi `SET NX` thành công nhưng trước `INCR`, retry sẽ thấy cờ đã tồn tại và **không bao giờ tăng bộ đếm**. Đảo thứ tự hai lệnh lại tạo cửa sổ tăng hai lần. Đó là lý do bước đánh dấu và tác động cần được phối hợp nguyên tử trong cùng ranh giới dữ liệu, với hiểu biết rõ về giới hạn lỗi và tính bền vững.

## 6. Thiết kế chính sách retry theo loại lỗi

Không nên áp dụng một annotation “retry mọi exception” cho tất cả các thao tác Redis. Một bảng quyết định hữu ích:

| Tình huống | Hành động phù hợp |
| --- | --- |
| Không kết nối được **trước khi gửi** | Thử thiết lập lại kết nối rồi gửi yêu cầu, có giới hạn số lần |
| Timeout / socket mất sau thời điểm có thể đã gửi | Xem kết quả là `UNKNOWN`; chỉ gửi lại tự động nếu thao tác idempotent hoặc có request ID chống trùng |
| Redis trả lỗi do tham số sai, sai kiểu dữ liệu, sai câu lệnh | Sửa lỗi ứng dụng/dữ liệu; gửi lại nguyên trạng thường vô ích |
| Bị quá tải, giới hạn kết nối, endpoint tạm thời không sẵn sàng | Backoff có jitter, giới hạn thời gian và lượng yêu cầu đang chờ |
| Chuyển hướng Cluster `MOVED` / `ASK` | Dùng cơ chế định tuyến Cluster của client, tuân theo ngữ nghĩa lỗi và chính sách phát lại của từng lệnh |
| Cần xử lý lại một transaction hoặc Lua script sau mất phản hồi | Không tự phát lại khi chưa đánh giá tính idempotent của **toàn bộ tác động** |

Chính sách thực tế nên có đủ các thành phần:

1. **Phân loại thao tác:** đọc thuần, ghi idempotent, ghi không idempotent hoặc thao tác có request ID.
2. **Hạn mức:** số lần thử và deadline cho toàn yêu cầu, tính cả thời gian chờ kết nối, không chỉ timeout của một lệnh.
3. **Exponential backoff + jitter:** giảm số client cùng gửi lại khi Redis vừa phục hồi; ví dụ chờ ngẫu nhiên quanh 50 ms, 100 ms, 200 ms trong phạm vi budget cho phép.
4. **Giới hạn tải:** kiểm soát số lệnh pending/queue và kết hợp circuit breaker nếu cần; đừng để hàng đợi vô hạn rồi dồn xuống Redis sau khi reconnect.
5. **Kết quả không xác định:** trả mã trạng thái nội bộ có thể tra cứu hoặc đối soát, thay vì báo chắc chắn “chưa xử lý”.
6. **Đồng nhất request ID:** giữ nguyên ID qua các tầng HTTP, worker, client Redis và lần gửi lại.

Ví dụ giả mã ở service Java:

```java
// Gia ma: API redisExecutor va retryPolicy do ung dung dinh nghia.
String requestId = command.getRequestId(); // Tao mot lan tai bien he thong

for (int attempt = 1; attempt <= 3; attempt++) {
    try {
        return redisExecutor.executeIdempotently(
            requestId, command.getBusinessPayload());
    } catch (ConnectionProblemOrTimeout ex) {
        if (attempt == 3 || retryPolicy.deadlineReached()) {
            return Result.UNKNOWN; // Can doi soat qua requestId
        }
        retryPolicy.backoffWithJitter(attempt);
    }
}
```

Đây là **giả mã**, không phải API có sẵn của Jedis/Lettuce. Điểm quyết định nằm ở `executeIdempotently`: phương thức này phải triển khai kiểm soát tác động trùng thực sự. Nếu thay bằng `INCR` trực tiếp, vòng lặp vẫn có thể tăng nhiều lần. Trong mã chạy thật, tránh chặn event loop hoặc thread nhạy cảm chỉ để ngủ giữa các lần thử.

### 6.1. Không chỉ có lỗi Redis

Giả sử hệ thống nhận một HTTP request, ghi Redis thành công rồi HTTP response bị mất. Người dùng hoặc gateway có thể gửi lại **toàn bộ HTTP request**. Redis kết nối ổn định vẫn không ngăn tác động trùng. Vì vậy request ID nên được xác định tại biên nghiệp vụ (ví dụ ID sự kiện thanh toán, idempotency key của API), rồi đi xuyên qua các tầng; chỉ tạo ID ngẫu nhiên ở mỗi lần gọi Redis là không đủ.

## 7. Transaction, pipelining và Lua không tự giải quyết retry

### 7.1. MULTI/EXEC

`MULTI` đưa các lệnh vào hàng đợi transaction; `EXEC` yêu cầu Redis thực thi chúng liên tiếp, không bị các lệnh từ client khác chen vào. Nếu phản hồi `EXEC` bị mất, client vẫn không thể biết chắc transaction đã được áp dụng hay chưa. Phát lại nguyên transaction có thể tăng bộ đếm hoặc thêm phần tử nhiều lần.

`WATCH` hỗ trợ kiểm tra thay đổi để giao dịch có điều kiện. Khi `EXEC` bị hủy do khóa bị thay đổi, ứng dụng có thể đọc lại trạng thái và tính toán lại transaction. Nhưng đây là một đường xử lý khác với timeout sau khi `EXEC` có thể đã chạy; hai trường hợp không được gom chung thành “cứ chạy lại”.

Redis transaction cũng không cung cấp rollback cho mọi lỗi thực thi lệnh bên trong `EXEC`. Khi thiết kế retry, cần xét kết quả của từng thao tác liên quan và quy tắc nghiệp vụ.

### 7.2. Pipelining

Pipeline giảm round trip bằng cách gửi nhiều lệnh trước khi chờ phản hồi. Nó không tự biến các lệnh thành một transaction nguyên tử. Khi đứt kết nối giữa chừng, một số lệnh có thể đã được Redis xử lý trong khi client chưa nhận đủ kết quả. Việc thử lại **cả pipeline** có thể ghi trùng một tập con của lô.

Cách an toàn hơn là gắn ID cho từng thao tác ghi không idempotent hoặc thiết kế lô có cơ chế tra cứu trạng thái theo ID, thay vì đánh đồng lỗi mạng với việc toàn bộ lô chưa chạy.

### 7.3. Lua script / Redis Function

Lua giúp gom bước kiểm tra và cập nhật vào một lượt thực thi nguyên tử về mặt cô lập so với các client khác. Tuy nhiên, nếu script được gửi lại sau khi đã chạy, chính script đó cũng có thể tăng bộ đếm lần hai nếu không kiểm tra request ID. Tính nguyên tử và tính idempotent là **hai thuộc tính khác nhau**.

## 8. Redis Streams, hàng đợi và thông điệp có thể xuất hiện lại

Đối với Redis Streams, consumer group giúp theo dõi các entry đã được giao và chưa `XACK` qua Pending Entries List (PEL). Một consumer có thể:

1. Nhận entry bằng `XREADGROUP`.
2. Xử lý nghiệp vụ thành công.
3. Mất kết nối trước khi gửi hoặc nhận xác nhận `XACK`.
4. Sau đó entry được đọc lại từ pending hoặc được consumer khác nhận qua cơ chế claim.

Vì vậy consumer có thể xử lý **cùng entry nhiều lần**, ngay cả khi Redis không tạo thêm stream entry. Đó là một dạng trùng khác với việc retry `XADD *` làm tạo **nhiều entry mới**.

Thứ tự xử lý được khuyến nghị trong bài toán cần tránh mất việc:

```mermaid
flowchart TD
    A[Nhận entry từ Redis Streams] --> B{ID sự kiện đã xử lý?}
    B -- Có --> E[XACK nếu còn pending]
    B -- Chưa --> C[Thực thi nghiệp vụ kèm chống trùng]
    C --> D{Tác động đã được xác nhận bền vững?}
    D -- Có --> E
    D -- Không hoặc chưa rõ --> F[Giữ pending để đối soát hoặc retry có kiểm soát]
```

Không `XACK` trước khi tác động nghiệp vụ được ghi nhận đáng tin cậy nếu việc mất tác vụ là không chấp nhận được. Đồng thời, khi tác động đã hoàn tất nhưng `XACK` không thành công, cơ chế chống trùng vẫn phải nhận diện lần đọc lại.

Redis Pub/Sub có ngữ nghĩa khác: thông điệp thường không được lưu để phát lại cho subscriber vắng mặt. Reconnect và subscribe lại không khôi phục các thông điệp đã bỏ lỡ. Nếu cần lưu lịch sử, theo dõi pending và xử lý lại, hãy cân nhắc Streams hoặc hệ thống hàng đợi có đảm bảo tương ứng.

## 9. Vận hành, quan sát và xử lý sự cố

Khi có lỗi kết nối hàng loạt, mục tiêu là biết **đã thử lại cái gì, vì sao, và cùng request có gây tác động nhiều lần không**.

Nên theo dõi các chỉ số và dấu vết:

| Quan sát | Mục đích |
| --- | --- |
| Số lần reconnect, timeout, kết nối bị từ chối | Phát hiện bất ổn mạng, pool hoặc Redis |
| Tỷ lệ retry theo loại lệnh và nguyên nhân | Phát hiện chính sách gửi lại quá rộng hoặc cơn bão retry |
| Số lệnh pending, độ dài hàng đợi phía client, latency | Nhận ra sự tích tụ tải trong lúc ngắt kết nối |
| Số lần gặp lại request ID (`dedupe hit`) | Định lượng các yêu cầu bị lặp và hiệu lực chống trùng |
| Số lần trả trạng thái `UNKNOWN` và thời gian đối soát | Theo dõi yêu cầu chưa biết kết cục |
| Redis `INFO clients`, `INFO stats` và các metric liên quan | Đối chiếu áp lực kết nối, rejected connections và hoạt động máy chủ |
| Dấu vết request ID trong log/trace | Ghép các lần HTTP retry, consumer retry và lệnh Redis của cùng nghiệp vụ |

Request ID có thể có độ phân biệt rất cao: nên đặt trong log/trace với chính sách bảo vệ dữ liệu thích hợp, **không** đưa mọi request ID thành nhãn metric vì sẽ làm bùng nổ cardinality. Tránh dùng `MONITOR` thường trực trên Redis production vì chi phí và nguy cơ lộ nội dung lệnh; ưu tiên metric và tracing có chọn lọc.

Quy trình chẩn đoán khi phát hiện bộ đếm tăng bất thường:

1. Xác định ID nghiệp vụ, thời điểm, khóa liên quan và giá trị kỳ vọng từ nguồn sự thật.
2. Đối chiếu log timeout, reconnect, số lần retry ở từng tầng và các lần thực thi có cùng ID.
3. Kiểm tra cơ chế idempotency: ID có giữ nguyên không, TTL có đủ dài không, khóa có bị eviction hoặc failover làm mất không?
4. Xác định lỗi chỉ nằm ở số liệu Redis hay đã lan thành tác động thật như gửi email, trừ tiền, tạo đơn hàng.
5. Khắc phục số liệu bằng thao tác có kiểm soát và điều chỉnh retry/idempotency; không tự phát lại một loạt lệnh sửa khi chưa đối soát.

## 10. Bài tập tình huống

**Tình huống A — Bộ đếm lượt xem.** Mỗi lượt xem gọi `INCR view:article:42`. Mạng mất sau khi Redis đã tăng. Nếu chấp nhận thống kê xấp xỉ, có thể thiết kế chính sách đơn giản với sai số đã định lượng. Nếu đòi đúng một lượt cho mỗi sự kiện, cần ID sự kiện hoặc nguồn sự thật để chống trùng. Hãy nêu rõ mức chính xác mà sản phẩm thực sự cần.

**Tình huống B — Giữ chỗ.** Hệ thống gọi `DECR available:seat:show7`, timeout rồi retry. Hai lần trừ có thể giữ hai chỗ. Đề xuất cơ chế dựa trên booking ID, kiểm tra số ghế và trạng thái đặt chỗ trong một ranh giới nguyên tử phù hợp; chỉ dựa vào `DECR` và retry là không đủ.

**Tình huống C — Consumer Streams.** Worker ghi kết quả vào database xong thì chết trước `XACK`. Một worker khác claim entry và chạy lại. Hãy chỉ ra chỗ đặt ràng buộc unique theo event ID trong database, thời điểm `XACK` và cách xử lý trường hợp database commit thành công nhưng ứng dụng không nhận được xác nhận.

**Tình huống D — Đọc cache.** `GET session:123` timeout. Lệnh đọc thường an toàn để thử lại, nhưng nếu session thay đổi giữa hai lần đọc, kết quả có thể khác. Hãy giải thích vì sao “có thể retry” không đồng nghĩa “kết quả đọc phải giữ nguyên”.

## 11. Checklist trước khi đưa retry vào production

- [ ] Đã xác định lệnh nào có thể gây tác động lặp và đâu là nguồn sự thật của nghiệp vụ.
- [ ] Đã phân biệt timeout/lỗi mạng với bằng chứng chắc chắn lệnh chưa thực thi.
- [ ] Đã kiểm tra hành vi reconnect, hàng đợi và retry thực tế của phiên bản Redis client đang dùng.
- [ ] Các thao tác không idempotent có request ID ổn định, quy tắc xử lý trùng và xử lý ID trùng nhưng payload khác.
- [ ] Thời gian lưu idempotency phù hợp cửa sổ retry; đã xét eviction, persistence, replication và failover.
- [ ] Script và các thao tác nhiều khóa tuân thủ giới hạn Redis Cluster; đã xét lỗi phát sinh sau khi có ghi.
- [ ] Retry có deadline, số lần thử, backoff có jitter và giới hạn tải phía client.
- [ ] Hệ thống ghi nhận `UNKNOWN`, theo dõi dedupe hit và có đường đối soát khi cần.
- [ ] Đã kiểm tra bằng tình huống **Redis đã thực thi nhưng phản hồi bị mất**, không chỉ thử bằng cách ngắt kết nối trước lúc gửi.

Điểm cần ghi nhớ là một yêu cầu Redis có thể **đã tạo tác động dù client nhận lỗi**. Vì thế, kết nối lại phục hồi khả năng giao tiếp; retry quyết định có gửi yêu cầu thêm lần nữa; còn tính đúng đắn nghiệp vụ phụ thuộc vào thiết kế idempotency, ranh giới nguyên tử và khả năng đối soát.
