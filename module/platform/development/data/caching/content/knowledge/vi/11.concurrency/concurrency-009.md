# Dùng khóa phân tán: quyền sở hữu, thời hạn thuê và giải phóng

## 1. Vấn đề thực tế: nhiều instance cùng nạp một cache key

Trong chương **Đồng thời** của module **DATA_CACHING**, một tình huống thường gặp là nhiều API instance cùng phát hiện cache miss cho một key rất nóng. Mỗi instance đều muốn lấy dữ liệu từ database rồi ghi vào Redis. Một lần miss tưởng như vô hại có thể trở thành hàng trăm truy vấn giống nhau, làm tăng độ trễ và tải nguồn.

Ví dụ, catalog có key `catalog:v4:tenant:42:product:P123`. Redis vừa hết TTL, đồng thời 1.000 request đi tới 10 pod Spring Boot. Nếu mỗi pod đều thấy miss rồi gọi database, nguồn dữ liệu có thể chịu một đợt truy vấn thừa. Một cách giảm việc nạp đồng thời là **chọn một bên giữ khóa phân tán cho key đó**, để bên giữ khóa nạp và điền cache, còn các bên khác chờ có giới hạn, kiểm tra lại cache hoặc chọn fallback theo chính sách.

Nhưng khóa phân tán không chỉ là phép thử “key lock đã tồn tại hay chưa”. Một giải pháp đúng phải trả lời:

1. **Ai đang sở hữu khóa?** Làm sao nhận diện đúng bên đã lấy khóa?
2. **Khóa có hiệu lực tới khi nào?** Nếu tiến trình chết hoặc ngắt mạng, khi nào hệ thống được tiếp tục?
3. **Ai được giải phóng hoặc gia hạn?** Làm sao không xóa khóa của chủ mới khi lease của chủ cũ đã hết?
4. **Công việc cũ có thể tiếp tục sau khi mất khóa không?** Nếu có, protected resource từ chối nó bằng cơ chế nào?
5. **Độ an toàn được yêu cầu là gì?** Chỉ muốn giảm các lần nạp trùng, hay phải bảo đảm bất biến giao dịch không được vi phạm?

Trong DATA_CACHING, mục tiêu là **giảm độ trễ và tải nguồn dữ liệu nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**. Khóa phân tán có thể hỗ trợ chống cache stampede, nhưng cần kết hợp cache key, TTL, eviction, invalidation, revision, Caffeine, Redis, Spring Cache và giám sát vận hành.

Sau bài học, bạn có thể:

- Mô tả **mutual exclusion**, ownership token, lease, renewal, release và fencing.
- Dùng Redis `SET ... NX PX` để xin khóa, và thao tác **so sánh token rồi xóa nguyên tử** để giải phóng.
- Giải thích vì sao kiểm tra lease trước khi ghi **chưa đủ** nếu lease hết hạn ngay sau lần kiểm tra.
- Thiết kế loser path có timeout, backoff và recheck, không quay vòng chờ vô hạn.
- Chọn giữa local single-flight, Redis lease, database lock, coordinator có bảo đảm mạnh và việc **không dùng khóa**.
- Kiểm thử crash, GC pause, network partition, retry, failover và việc chủ cũ hoạt động trở lại.

## 2. Ba yêu cầu: safety, liveness và hiệu quả vận hành

Một giao thức khóa nên được đánh giá theo ba góc nhìn khác nhau.

### 2.1. Safety: không để hai bên cùng tạo tác động trái phép

Trong mô hình khóa loại trừ lẫn nhau, lý tưởng là **không có hai chủ hợp lệ đồng thời** cho một khóa trong phạm vi bảo đảm đã xác định. Nhưng ở hệ phân tán, điều này còn phụ thuộc storage, mạng, failover và đồng hồ.

Hơn nữa, **không có hai lease hợp lệ** chưa đồng nghĩa **không có hai công việc đang chạy**: chủ cũ có thể tiếp tục sau khi lease hết hạn. Nếu công việc sửa database, gửi lệnh ra thiết bị hoặc publish snapshot vào cache, cần bảo vệ **thao tác ở tài nguyên đích**, không chỉ bảo vệ trạng thái khóa.

### 2.2. Liveness: tiến trình chết thì người khác vẫn tiếp tục được

Khóa không có thời hạn có thể bị giữ mãi khi process chết. **Lease** là quyền sở hữu có thời hạn, giúp một bên khác tiếp tục sau khi thời gian thuê hết, dù chủ cũ không kịp dọn.

Lease hết hạn không bảo đảm công việc cũ đã thực sự dừng. Đây là điểm phân biệt quan trọng giữa **khả năng phục hồi tiến trình** và **đúng đắn khi tiến trình chồng lấn**.

### 2.3. Hiệu quả: khóa có đáng chi phí không?

Một khóa phân tán tạo thêm network round trip, thời gian chờ, rủi ro mất kết nối và điểm phụ thuộc. Nếu một key được truy cập rất ít, việc điều phối có thể đắt hơn lần nạp trùng. Nếu Caffeine đã gộp load cùng key trong một JVM, thêm Redis lock cho mọi lần đọc có thể làm giảm throughput.

| Yêu cầu | Câu hỏi kiểm chứng |
| --- | --- |
| Mutual exclusion | Ai được cấp lease, trong phạm vi nào và khi failover thì sao? |
| Ownership | Chủ khóa có một token riêng cho **lần acquisition** không? |
| Bounded recovery | Khi chủ chết, người khác có được tiếp tục sau khoảng xác định không? |
| Safe release | Chủ cũ có thể xóa nhầm khóa của chủ mới không? |
| Stale writer protection | Tài nguyên đích có chặn việc ghi của chủ đã mất lease không? |
| Bounded wait | Request không lấy được khóa có chờ/ retry/ fallback có giới hạn không? |
| Performance | Giảm DB QPS và p99 đủ để bù overhead khóa, timeout và retry chưa? |

## 3. Định nghĩa key khóa và quyền sở hữu

Giả sử logical data key là:

~~~text
catalog:v4:tenant:42:product:P123
~~~

Có thể tạo một **lock key** riêng:

~~~text
lock:cache-load:v1:tenant:42:product:P123
~~~

**Không dùng chung key cho dữ liệu cache và khóa.** Dữ liệu cache có TTL theo độ mới nghiệp vụ; lock có TTL/lease theo thời gian dự kiến hoàn thành thao tác. Hai thời hạn giải quyết hai mục tiêu khác nhau.

### 3.1. Một khóa ứng với đúng một đơn vị cạnh tranh

Nếu cache value phụ thuộc tenant, locale và nhóm giá, key khóa phải đại diện đúng **đơn vị nạp cần phối hợp**. Hai request hỏi cùng product ID nhưng khác tenant có thể phải tải dữ liệu khác nhau; dùng một khóa chung cho toàn bộ product ID vừa gây tắc nghẽn không cần thiết, vừa có nguy cơ trộn logic dữ liệu.

~~~text
lock:cache-load:v1:tenant:42:locale:vi:product:P123
lock:cache-load:v1:tenant:43:locale:vi:product:P123
~~~

Ngược lại, nếu các biến thể cùng dùng một truy vấn nguồn chung được chia sẻ an toàn, có thể nhóm khóa ở cấp cao hơn để giảm nạp trùng. Đây là quyết định thiết kế, không mặc nhiên thêm hoặc bỏ chiều key.

### 3.2. Owner token phải gắn với **lần lấy khóa**

Mỗi lần acquire thành công nên có một giá trị nhận diện khó trùng, ví dụ UUID ngẫu nhiên được tạo cho **mỗi acquisition**:

~~~text
lock key:    lock:cache-load:v1:tenant:42:product:P123
lock value:  4bfa0814-aab7-4c56-8b75-7fa25314e9b2
lease:       10.000 milliseconds
~~~

**Token không phải bằng chứng vĩnh viễn về quyền ghi.** Nó giúp xác định bên nào được **release/renew khóa đang tồn tại**. Nếu lease hết hạn, giá trị token cũ không còn cho phép chủ cũ giải phóng khóa của người khác.

Không dùng một value cố định như `"locked"` hoặc một token tái sử dụng cho mọi lần acquire của cùng pod. Nếu một process dừng, khởi động lại và tái sử dụng token cũ, nó có thể gây nhầm lẫn quyền sở hữu. Token cũng không nên chứa thông tin bí mật của người dùng hoặc dữ liệu không cần thiết.

## 4. Lease: khóa có thời hạn và hai dòng thời gian khác nhau

Giả sử pod A lấy khóa với lease 10 giây; việc đọc database mất 3 giây:

~~~text
10:00:00  A acquire lock K, lease hết lúc khoảng 10:00:10.
10:00:01  A bắt đầu load database.
10:00:04  A hoàn tất load, publish cache có kiểm tra hợp lệ.
10:00:04  A release bằng token của chính nó.
~~~

Đường này hoạt động tốt trong điều kiện không có pause hay sự cố mạng. Nhưng nếu A bị **GC stop-the-world**, tạm ngừng scheduling hoặc mất kết nối, công việc có thể kéo dài vượt lease:

~~~mermaid
sequenceDiagram
    participant A as Pod A
    participant R as Redis lock
    participant B as Pod B
    participant D as Database / cache
    A->>R: SET K tokenA NX PX 10000 -> OK
    A->>D: Bắt đầu nạp dữ liệu
    Note over A: Pause 15 giây
    Note over R: Lease A hết hạn
    B->>R: SET K tokenB NX PX 10000 -> OK
    B->>D: Nạp và publish dữ liệu mới
    B->>R: So sánh tokenB, DEL K
    Note over A: A hoạt động trở lại
    A->>D: Cố publish kết quả cũ
~~~

Sau khi A tỉnh lại, B đã có thể hoàn thành. Dù trong Redis chỉ có **một token hợp lệ tại mỗi thời điểm** ở trường hợp lý tưởng, **A và B đều có thể tạo thao tác ghi**. Vì thế lease chỉ là phần đầu của lời giải; nếu yêu cầu không để chủ cũ ghi, phải có cơ chế từ chối ở **tài nguyên đích**.

### 4.1. Lease khác TTL của dữ liệu cache

| Cấu hình | Mục đích | Nếu quá ngắn | Nếu quá dài |
| --- | --- | --- | --- |
| **Lock lease** | Thu hồi quyền chiếm khóa khi chủ ngừng hoạt động | Chủ còn đang chạy đã mất lease; dễ có hai công việc chồng lấn | Chủ chết gây nhiều request chờ lâu |
| **Data cache TTL** | Hạn chế thời gian tái sử dụng snapshot | Tăng miss và tải nguồn | Có thể phục vụ dữ liệu stale |
| **Wait timeout** | Giới hạn request phải chờ ai đó nạp | Dễ bỏ cuộc dù sắp có kết quả | Tăng p99 và giữ thread/tài nguyên |
| **Operation deadline** | Giới hạn thời gian nạp/refresh | Có thể cắt tải hợp lệ | Kéo dài I/O và áp lực DB |

Đừng chọn lease 180 giây chỉ vì Redis data TTL 180 giây. Nạp sản phẩm bình thường có thể chỉ mất vài chục mili-giây, nhưng cần thiết kế cho tail latency, retry và các trường hợp bất thường.

## 5. Redis: acquire bằng một lệnh có điều kiện và thời hạn

Một primitive phổ biến cho khóa có lease tại **một Redis instance/primary**:

~~~redis
SET lock:cache-load:v1:tenant:42:product:P123 "4bfa0814-aab7-4c56-8b75-7fa25314e9b2" NX PX 10000
~~~

- `SET` ghi key/value.
- `NX` chỉ ghi khi key chưa tồn tại.
- `PX 10000` gắn expiration **10.000 ms** trong cùng lệnh.
- Nếu thành công, Redis trả `OK`; nếu key đã có, lệnh không đặt giá trị mới và trả kết quả không thành công tương ứng.

**Điểm tốt:** kiểm tra “chưa có khóa” và đặt token + TTL được thực hiện trong **một thao tác server-side**, tránh race của hai lệnh tách biệt:

~~~text
GET K
if missing:
    SET K token
    EXPIRE K 10
~~~

Với hai request chạy đồng thời, cả hai có thể thấy `GET` miss; hơn nữa nếu process chết giữa `SET` và `EXPIRE`, key có thể không có TTL. Dùng `SET ... NX PX` giải quyết hai lỗi đó **trong phạm vi lệnh trên Redis instance**.

### 5.1. Giá trị trả về không rõ vì timeout

Giả sử client gửi `SET ... NX PX` nhưng mất kết nối trước khi nhận response. Khóa **có thể đã được cấp** hoặc chưa. Client không được coi “timeout” là chắc chắn không acquire, rồi thực hiện protected work không có khóa.

Một chính sách an toàn:

1. Chỉ bắt đầu phần việc yêu cầu lock khi **đã nhận xác nhận acquire theo hợp đồng**.
2. Nếu kết quả không rõ, coi quyền sở hữu là **chưa được chứng minh**, tránh tự ý chạy.
3. Có thể kiểm tra lại lock/token khi kết nối khôi phục, nhưng việc nhìn thấy token một lần không tạo quyền vĩnh viễn: lease có thể hết ngay sau check.
4. Đặt thời hạn chờ/retry có jitter; không retry vô hạn theo một key nóng.

Nếu client không thể xác nhận có khóa, có thể để lease tự hết hoặc thực hiện thao tác release có so sánh token **chỉ khi nó đúng là token thuộc lần acquire đang xử lý**. Không chạy `DEL` mù để “dọn cho sạch”.

## 6. Giải phóng khóa: chỉ chủ hiện hành mới được phép xóa

Một lỗi cực phổ biến:

~~~text
A acquire tokenA, lease 10s.
A chạy 15s, lease hết.
B acquire tokenB.
A finally: DEL lockKey  <-- xóa mất khóa đang thuộc B.
C acquire, chạy đồng thời với B.
~~~

Gọi `DEL lockKey` trong `finally` **không an toàn**, vì không biết khóa còn thuộc về process A hay không.

### 6.1. So sánh token rồi xóa **nguyên tử**

Một cách phổ biến dùng Lua script trên Redis:

~~~lua
-- KEYS[1]: key khóa
-- ARGV[1]: token do lần acquire này sinh ra
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Nếu token trên Redis còn trùng, script xóa key và trả `1`; nếu key không tồn tại hoặc token đã thuộc chủ khác, script không xóa và trả `0`. Kiểm tra và xóa chạy cùng một script phía server, tránh khoảng trống giữa hai lệnh `GET` và `DEL` qua mạng.

~~~text
BAD:
    GET K == tokenA
    [lease hết; B acquire tokenB]
    DEL K              # xóa nhầm khóa của B

GOOD:
    EVAL(compare-token-and-delete, K, tokenA)
    # Không cho B chen giữa kiểm tra và xóa trong một thao tác Redis.
~~~

**Giới hạn:** script atomic trên Redis không chứng minh Redis không gặp failover làm mất trạng thái, và không ngăn chủ A **ghi vào database** sau khi lease hết. Nó chỉ giúp **release an toàn theo owner token** trong phạm vi trạng thái lock hiện thấy.

### 6.2. Kết quả release = 0 có ý nghĩa gì?

Nếu release trả `0`, không mặc nhiên coi đó là lỗi cần gọi `DEL` lần nữa. Những khả năng:

- Lease đã hết và key không còn.
- Chủ mới đã được cấp token khác.
- Key đã bị xóa bởi cơ chế vận hành.
- Logic phía client dùng sai token hoặc sai lock key.

Ghi metric `lock_release_not_owner_total` và điều tra khi tỷ lệ tăng, nhưng **không phá cơ chế owner check để làm cho release luôn trả 1**.

### 6.3. Lỗi mạng khi release

Khi lệnh release timeout, client không thể biết script đã chạy hay chưa. Retry script **với cùng token** thường an toàn về hành vi xóa: nếu đã xóa rồi thì trả `0`; nếu chủ mới chiếm key thì token không trùng. Tuy nhiên cần giới hạn retry và tôn trọng deadline vận hành; lock còn lại sẽ được lease expiration xử lý.

## 7. Gia hạn lease: chỉ chủ còn hợp lệ mới được gia hạn

Nếu thao tác lâu hơn lease dự kiến, có thể dùng heartbeat/renewal. **Không** gia hạn bằng `PEXPIRE lockKey ttl` vô điều kiện: khi chủ cũ đã mất khóa, lệnh ấy có thể gia hạn khóa của chủ mới.

### 7.1. Gia hạn với token check nguyên tử

~~~lua
-- KEYS[1]: lock key
-- ARGV[1]: token hiện tại
-- ARGV[2]: thời hạn mới, millisecond (positive integer)
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("PEXPIRE", KEYS[1], ARGV[2])
end
return 0
~~~

Chỉ khi giá trị còn thuộc về chủ hiện tại, lease mới được gia hạn. Nếu không, trả `0` và bên đang làm việc phải **ngừng coi mình còn quyền sở hữu**.

### 7.2. Heartbeat cũng có thể bị trễ

~~~text
Lease 10 giây
t=0:  acquire
t=3:  renew thành công
t=6:  renew thành công
t=7:  GC pause 20 giây
t=27: tiến trình tỉnh lại, lock đã có thể thuộc người khác
~~~

Một scheduler tự động renew không thể ngăn GC pause dài, mất mạng, dừng container hoặc failover. Cần:

- Gia hạn trước deadline với biên an toàn và theo dõi độ trễ thực tế.
- Ngừng/cancel phần việc khi không xác nhận được quyền sở hữu theo policy.
- Không gia hạn lease vô hạn khi tác vụ đã treo; nên có **operation deadline** tổng thể.
- Bảo vệ thao tác ghi vào tài nguyên đích bằng revision/fencing nếu chủ cũ có thể thức dậy và tiếp tục.

**Lưu ý:** ngay cả khi vừa renew thành công, kết quả đó chỉ nói khóa hợp lệ tại thời điểm Redis thực hiện renew. Không tự động biến mọi side effect kéo dài sau đó thành an toàn tuyệt đối.

## 8. Fencing token: chống chủ cũ hoạt động trở lại

**Owner token ngẫu nhiên** giúp release/renew đúng chủ. Nó **không tự tạo thứ tự giữa các lần sở hữu**. Một **fencing token** lại nhằm giúp tài nguyên đích phân biệt **lần sở hữu cũ** và **lần sở hữu mới**.

Ví dụ khi từng lease được cấp số tăng:

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant L as Lock coordinator
    participant B as Worker B
    participant S as Protected storage
    A->>L: Acquire K
    L-->>A: Fencing token 41
    Note over A: A bị pause, lease hết
    B->>L: Acquire K
    L-->>B: Fencing token 42
    B->>S: Write(valueNew, fence=42)
    S-->>B: Accepted
    A->>S: Write(valueOld, fence=41)
    S-->>A: Rejected (41 < 42)
~~~

**Điều kiện bắt buộc:** storage thực hiện **kiểm tra và cập nhật fencing token nguyên tử tại điểm ghi**. Nếu storage chấp nhận mọi lệnh, dù coordinator phát token 41/42 chính xác, stale writer A vẫn có thể ghi đè B.

### 8.1. Hai loại token có vai trò khác nhau

| Token | Dùng để | Yêu cầu |
| --- | --- | --- |
| **Owner token** | Chỉ người lấy khóa hiện hành được renew/release | Ngẫu nhiên, độc nhất cho lần acquire; Redis lưu token đúng |
| **Fencing token** | Tài nguyên đích từ chối lệnh đến từ lần sở hữu cũ | Có thứ tự tăng đơn điệu đáng tin và được kiểm tra tại điểm ghi |
| **Revision dữ liệu** | So sánh snapshot nguồn mới/cũ cùng entity | Được cấp bởi nguồn chân lý hoặc giao thức có thứ tự xác minh được |

Một triển khai có thể kết hợp các vai trò, nhưng không được gộp chúng bằng tên gọi rồi suy ra tính chất không có thật.

### 8.2. Vì sao `INCR` thông thường chưa đủ để tuyên bố fencing mạnh?

Redis có lệnh `INCR` tăng số nguyên nguyên tử trên instance hiện hành. Nhưng nếu dùng Redis replication bất đồng bộ và có failover làm mất những lần ghi gần nhất, counter có thể **không giữ tính đơn điệu qua mọi sự cố**. Cấp token mới qua hai lệnh rời nhau cũng có cửa sổ race với việc acquire.

Nếu cần fencing bảo đảm mạnh, hãy dùng một coordinator/sequencer và protocol có đặc tính phù hợp (ví dụ database transaction/sequence gắn với row state hoặc một dịch vụ điều phối có consistency model đã xác minh), và kiểm tra token tại nơi ghi. Không coi `SET NX PX + INCR` là giải pháp tuyến tính hóa xuyên failover chỉ vì mỗi lệnh riêng là atomic.

### 8.3. Fencing tại protected resource

Một ví dụ giao thức lưu trạng thái có `lastFence`:

~~~text
on write(K, incomingFence, snapshot):
    atomic transaction at protected resource:
        if incomingFence < lastFence[K]:
            reject
        else:
            lastFence[K] = max(lastFence[K], incomingFence)
            write snapshot according to business/version policy
~~~

Đây là giao thức khái niệm. Phải định nghĩa xử lý **token bằng nhau**, retry trùng, độ bền `lastFence`, failure/restart và cả revision của dữ liệu. Nếu protected resource là DB cập nhật tồn kho hoặc tài khoản, cần thêm các invariant giao dịch ngoài kiểm tra fence.

## 9. Khóa chống cache stampede: đường thắng và đường thua

Khóa phân tán thường có ích nhất khi **nhiều pod cùng cache miss một key đắt**, chứ không phải ở mọi lần cache hit.

### 9.1. Đường đọc gợi ý

~~~mermaid
flowchart TD
    A["Request cần key K"] --> B{"Cache có snapshot hợp lệ?"}
    B -->|Có| H["Trả cache hit"]
    B -->|Không| C{"Thử acquire lease cho K"}
    C -->|Thành công| D["Double-check cache sau acquire"]
    D --> E{"Cache đã được điền?"}
    E -->|Có| R["Release bằng owner token, trả bản hợp lệ"]
    E -->|Chưa| F["Load nguồn với timeout + budget"]
    F --> G["Publish có kiểm tra freshness/version khi cần"]
    G --> R
    C -->|Thất bại| I["Wait bounded + jitter/backoff"]
    I --> J{"Cache đã có giá trị hợp lệ?"}
    J -->|Có| H
    J -->|Không, còn budget| I
    J -->|Hết budget| K["Fallback/timeout theo SLO, không chờ vô hạn"]
~~~

**Double-check** quan trọng: hai request có thể cùng miss ban đầu, nhưng khi request B acquire thành công sau khi A release, cache có thể đã được A điền. Nếu B không kiểm tra lại, B vẫn nạp nguồn thừa dù không còn miss.

### 9.2. Pseudocode người thắng khóa

~~~text
read(K):
    result = cache.get(K)
    if valid(result): return result

    token = randomPerAttempt()
    if tryAcquire(lockKey(K), token, boundedLease):
        try:
            result = cache.get(K)           # double-check
            if valid(result): return result

            snapshot = loadSourceWithTimeout(K)
            if not acceptable(snapshot): return handleAccordingToPolicy()

            publishIfAllowedByRevisionAndFreshness(K, snapshot)
            return snapshot
        finally:
            releaseIfOwner(lockKey(K), token)
    else:
        return waitAndRecheckOrFallback(K, boundedDeadline)
~~~

**Cảnh báo quan trọng:** ví dụ này là cấu trúc xử lý request, không phải chứng minh correctness của Redis cache. `publishIfAllowedByRevisionAndFreshness` cần có logic riêng nếu data update/invalidation có thể xảy ra khi loader đang chạy. Với dữ liệu cho phép stale, contract phải xác định lúc nào được trả snapshot đã nạp, ngay cả khi không còn giữ lease. Với dữ liệu không cho phép stale, phải đọc/kiểm tra nguồn chân lý ở điểm quyết định.

**Cuộc đua read–invalidate–put:** loader R giữ lock và đọc snapshot revision 10; đồng thời writer W commit revision 11 rồi invalidation key dữ liệu; R vẫn có thể put revision 10 **sau khi key đã bị xóa**. Việc R giữ lock chỉ điều phối **các loader cùng dùng giao thức khóa**, không khóa transaction update hay ngăn event invalidation, trừ khi mọi bên tham gia một giao thức nhất quán đã được chứng minh. Vì vậy cần revision/watermark/fencing tại điểm publish hoặc một freshness policy chấp nhận được; không tuyên bố “có lock thì cache luôn đúng”.

### 9.3. Loser path không được tự tạo bão đọc

Khi request không acquire được:

- Không mở vòng `while(true) GET lock` không sleep.
- Không bắn 1.000 request database “để khỏi chờ” khi DB đã quá tải.
- Chờ bằng **bounded exponential backoff + jitter**, hoặc notification hỗ trợ theo hệ thống.
- Kiểm tra lại **data cache**, không chỉ chờ lock biến mất: lock có thể được release mà loader thất bại.
- Giới hạn số lần thử, tổng thời gian, số thread hoặc async task chờ.
- Khi hết budget, trả lỗi có hợp đồng, fallback dữ liệu cũ **chỉ khi nghiệp vụ cho phép**, hoặc thực hiện truy vấn nguồn có rate limit/circuit breaker.

Không bảo đảm fairness: request đến trước chưa chắc acquire trước sau khi lease hết. Không đưa vào SLO giả định Redis lease cung cấp hàng đợi FIFO.

### 9.4. Khi lock holder load thất bại

Nếu database timeout, winner không được điền cache bằng lỗi timeout như thể “không có sản phẩm”. Phải release an toàn và để lần tiếp theo retry có giới hạn; với hot key có thể dùng cooldown hoặc circuit breaker theo chính sách để tránh bão retry. **Negative caching** chỉ dành cho kết quả `NotFound` đã xác minh, với TTL ngắn và đúng scope, không dành cho lỗi nguồn tạm thời.

## 10. Java/Spring Data Redis: một adapter lease tối thiểu

Ví dụ dưới đây minh họa **owner token, thời hạn thuê và safe release** trên một Redis deployment. Nó không phải thư viện distributed lock production-ready: chưa có renewal, global fairness, chống failover mất lock, fencing hoặc instrumentation đầy đủ.

~~~java
import java.time.Duration;
import java.util.Collections;
import java.util.UUID;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

final class RedisLeaseManager {
    private static final String RELEASE_LUA = """
        if redis.call('GET', KEYS[1]) == ARGV[1] then
            return redis.call('DEL', KEYS[1])
        end
        return 0
        """;

    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> releaseScript;

    RedisLeaseManager(StringRedisTemplate redis) {
        this.redis = redis;
        this.releaseScript =
            new DefaultRedisScript<>(RELEASE_LUA, Long.class);
    }

    Lease tryAcquire(String lockKey, Duration duration) {
        if (duration.isZero() || duration.isNegative()) {
            throw new IllegalArgumentException("Lease must be positive");
        }
        String token = UUID.randomUUID().toString();
        Boolean acquired = redis.opsForValue()
            .setIfAbsent(lockKey, token, duration);
        if (!Boolean.TRUE.equals(acquired)) {
            return null;
        }
        return new Lease(lockKey, token);
    }

    long release(Lease lease) {
        Long result = redis.execute(
            releaseScript,
            Collections.singletonList(lease.lockKey()),
            lease.ownerToken()
        );
        return result == null ? -1L : result;
    }

    record Lease(String lockKey, String ownerToken) {}
}
~~~

Giả định ứng dụng đã cấu hình Spring Data Redis, serializer key/value dạng string và Redis script support phù hợp. Tên `Lease` là record lưu **bằng chứng acquire ban đầu**, không phải bảo đảm quyền hiện vẫn hợp lệ sau khi trả về. Thời hạn thật do Redis lưu; ứng dụng nên lưu thêm deadline quan sát/timeout để quản lý tác vụ nhưng không dùng deadline client thay thế kiểm tra tại store.

Sử dụng:

~~~java
String lockKey =
    "lock:cache-load:v1:tenant:42:product:P123";
RedisLeaseManager.Lease lease =
    leases.tryAcquire(lockKey, Duration.ofSeconds(10));

if (lease == null) {
    return awaitCacheOrFallbackWithinDeadline(productKey);
}

try {
    ProductSnapshot existing = readValidCache(productKey);
    if (existing != null) return existing;

    ProductSnapshot loaded = loadSourceWithTimeout(productKey);
    // Chỉ publish nếu phù hợp chính sách revision/freshness.
    publishSafely(productKey, loaded);
    return loaded;
} finally {
    long released = leases.release(lease);
    if (released != 1L) {
        recordReleaseNoLongerOwnedOrUnknown(released);
    }
}
~~~

Đây là **đoạn sử dụng minh họa**, các method `awaitCacheOrFallbackWithinDeadline`, `readValidCache`, `loadSourceWithTimeout`, `publishSafely`, `recordReleaseNoLongerOwnedOrUnknown` và `productKey` phải được ứng dụng định nghĩa. Nếu lệnh release ném lỗi mạng, lỗi cần được ghi nhận và xử lý mà không che lấp exception chính của nghiệp vụ; lease còn lại có thể hết hạn tự nhiên.

### 10.1. Ba giới hạn rõ ràng của adapter

1. **Không hỗ trợ renewal:** nếu load lâu hơn 10 giây, lease có thể hết. Không dùng adapter để mặc định bảo đảm độc quyền cho tác vụ không giới hạn thời gian.
2. **Không ngăn stale writer:** `publishSafely` phải bảo vệ được snapshot cũ khi lease đã mất nếu freshness/correctness yêu cầu.
3. **Không có bảo đảm strong-consistency qua failover:** Redis asynchronous replication hoặc thao tác cluster có thể thay đổi hành vi lock khi node lỗi. Chỉ dùng trong mức độ rủi ro đã được đánh giá.

## 11. Caffeine, Redis và Spring Cache: phân tầng đúng phạm vi khóa

### 11.1. Local load coalescing trong Caffeine

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<ProductKey, ProductSnapshot> local =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(20))
        .build(key -> repository.loadSnapshot(key));

ProductSnapshot snapshot = local.get(productKey);
~~~

Trong **một instance**, `LoadingCache.get` của Caffeine có cơ chế phối hợp loader cùng key thay vì mọi thread đều tự gọi `loadSnapshot`. Nhưng mỗi pod giữ một `LoadingCache` riêng; 10 pod vẫn có thể cùng nạp một key từ database.

Vì vậy, một phương án hợp lý là **Caffeine L1** lazy load từ **Redis L2**, còn Redis miss mới kích hoạt đường đọc nguồn có điều phối cấp cụm. Không đặt Redis lock ở **mọi Caffeine hit**, vì như vậy làm mất lợi thế cache local.

### 11.2. Spring Cache `@Cacheable(sync = true)`

~~~java
@Cacheable(
    cacheNames = "productSnapshots",
    key = "'v4:tenant:' + #p0 + ':product:' + #p1",
    sync = true
)
public ProductSnapshot find(String tenantId, String productId) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

`sync = true` yêu cầu cache provider phối hợp nạp cùng key khi hỗ trợ. Nó **không tự dựng distributed lease, owner token, renewal hoặc fencing trên mọi Redis/Caffeine instance**. Semantics thực tế phụ thuộc `CacheManager`/provider, version framework, đường gọi qua Spring proxy và cách xử lý lỗi. Không tự coi `sync=true` là distributed lock production-grade.

Đặc biệt, self-invocation trong cùng bean thường bỏ qua Spring proxy và không thực hiện cache interception như dự kiến. Nếu cần điều phối phân tán, hãy thiết kế rõ adapter/hợp đồng ở tầng đọc nguồn sau L2 miss.

### 11.3. Redis lock key không phải Redis data key

~~~text
Data key: catalog:v4:tenant:42:product:P123
Lock key: lock:cache-load:v1:tenant:42:product:P123

Data TTL: 120 giây, theo freshness budget.
Lock lease: 10 giây, theo operation deadline.
~~~

Khi data key bị invalidation do cập nhật giá, **không mặc nhiên xóa lock key** đang thuộc một loader hợp lệ. Nếu cần hủy công việc cũ, phải thiết kế cancellation/version/revision fencing; xóa khóa mù có thể cho loader thứ hai chạy trong khi loader thứ nhất vẫn ghi.

## 12. Một ví dụ khác: khóa không thể thay thế transaction trong database

Giả sử hai request cùng trừ tồn kho. Nếu chỉ dựa vào Redis lease:

~~~text
A acquire lock inventory:SKU1, tokenA.
A đọc available=10, chuẩn bị trừ 2.
A bị pause; lease hết.
B acquire tokenB, trừ 3 và commit available=7.
A tỉnh lại, ghi available=8 từ snapshot cũ.
~~~

Database sai vì xảy ra lost update. Cho dù A không release nhầm khóa của B, nó vẫn có thể ghi sau khi mất lease.

Với nghiệp vụ cần bất biến (không oversell, không trừ tiền hai lần):

- **Database là nguồn chân lý**, sử dụng optimistic version, row lock, atomic conditional update, unique constraint và idempotency thích hợp.
- Nếu dùng khóa phân tán để giảm tranh chấp, vẫn phải **xác thực ownership/fencing tại điểm ghi** hoặc áp dụng revision/transaction do DB bảo đảm.
- Không dùng cache entry hoặc Redis lease như nguồn bền duy nhất xác nhận một lệnh tài chính đã hoàn thành.

Ví dụ SQL trừ tồn kho nguyên tử:

~~~sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE tenant_id = :tenantId
  AND sku = :sku
  AND available >= :quantity;
~~~

Ứng dụng phải kiểm tra số dòng cập nhật, xử lý giao dịch đơn hàng và retry bằng idempotency key. Lệnh này bảo vệ một bất biến đơn giản ở DB khi dùng trong transaction tương thích; nó không thay thế toàn bộ logic đặt hàng/phân bổ tồn ở nhiều kho.

### Khi nào có thể bỏ khóa phân tán?

Nếu DB đã giải quyết concurrency đúng và hot-key load có thể hợp nhất bằng cache provider/local single-flight, đôi khi Redis lock chỉ tăng độ phức tạp. Hãy đo lợi ích thực tế: **giảm số load đồng thời và DB QPS** hay chỉ làm request chờ thêm?

## 13. Redis đơn nút, replication và lựa chọn điều phối khác

Một Redis primary có thể phục vụ `SET NX PX` và Lua compare-delete **nguyên tử tại instance đó**. Nhưng nếu triển khai có replica và tự động failover sử dụng replication bất đồng bộ:

~~~text
1. A acquire lock trên primary cũ, nhận OK.
2. Primary chết trước khi thông tin lock tới replica.
3. Replica chưa có key được promote thành primary.
4. B acquire cùng lock trên primary mới, cũng nhận OK.
5. A có thể vẫn đang chạy.
~~~

Kịch bản này giải thích vì sao **Redis có replica không tự tạo một khóa an toàn tuyệt đối khi failover**. Mức chấp nhận được tùy tác động:

| Mục đích | Mức hậu quả khi có hai loader | Hướng chọn |
| --- | --- | --- |
| Giảm nạp DB trùng cho cache thông tin hiển thị | Thường là thêm tải/latency; có thể quản lý bằng giới hạn tải | Redis lease có thể đủ **như tối ưu hiệu năng**, cộng fencing dữ liệu khi cần |
| Chỉ cho một worker chạy tác vụ có thể retry/idempotent | Có thể tạo duplicate work | Coordinator + idempotency + kiểm tra nguồn, cân nhắc lease/fencing |
| Điều khiển thiết bị hoặc đảm bảo một writer duy nhất gây tác động không thể đảo | Sai có thể nghiêm trọng | Cần coordinator/protocol có bảo đảm stronger consistency và fencing tại resource |
| Giao dịch tiền/tồn kho không được mất cập nhật | Có thể vi phạm invariant | DB transaction, atomic update, version/constraints; không chỉ Redis lease |

### 13.1. Redlock có phải câu trả lời mặc định?

**Redlock** là một giao thức sử dụng nhiều Redis master độc lập và quorum với các giả định thời gian nhất định để giảm phụ thuộc một node. Đây không phải chỉ là bật replication và cũng **không phải chứng minh tự động về tính nhất quán mạnh cho mọi workload**. Những đánh giá an toàn phải xem xét clock drift, network delay, failover, lease expiry và nhất là liệu **tài nguyên đích có fencing** hay không.

Với correctness nghiêm ngặt, cân nhắc giải pháp có consistency model và transaction/fencing phù hợp như database lock/row version hoặc một dịch vụ điều phối dựa trên consensus (ví dụ ZooKeeper/etcd/Consul khi được cấu hình và dùng đúng). Dù dùng công cụ nào, **lease hết hạn không thể tự dừng một process đang pause**; protected resource vẫn cần xác nhận quyền thao tác.

## 14. Chọn lease, thời gian chờ và retry bằng số liệu

Đừng sao chép `lease=30s` hoặc `retry=100ms` từ một bài blog rồi dùng mọi endpoint.

### 14.1. Các thành phần thời gian

Đối với đường nạp dữ liệu:

~~~text
T_operation =
  thời gian tra source hoặc Redis L2
  + deserialize/transform
  + publish cache/metadata
  + network/queue/scheduling overhead
~~~

Cần đo p50/p95/p99 và thời gian cực đoan (GC pause, network outage, DB lock wait) trong môi trường tương tự production. Không có lease hữu hạn nào bảo đảm luôn dài hơn mọi pause có thể xảy ra; vì thế việc chọn biên an toàn **không thay được fencing/correctness check**.

### 14.2. Một bộ tham số giả định

| Tham số | Giá trị thử nghiệm minh họa | Lý do và điều kiện |
| --- | --- | --- |
| P99 load nguồn | 180 ms | Đo từ trace thực, chưa tính sự cố |
| Loader timeout | 1 giây | Giới hạn I/O, phải phù hợp SLO |
| Lease | 3 giây | Đủ chỗ cho thao tác thường và phần lớn tail; không bảo đảm khi process pause |
| Loser wait budget | 250 ms | Tùy latency budget request |
| Retry delay | 10–80 ms có jitter | Tránh tất cả loser gọi Redis đồng bộ |
| Cache TTL | 120 giây | Độ mới dữ liệu, độc lập với lease |
| Max concurrent DB loaders | Ví dụ 20 trên một cụm | Phải được thiết kế/đo, không tự suy từ số pod |

Các số trên chỉ để **minh họa cách suy nghĩ**, không phải thông số có thể áp dụng nguyên cho sản xuất. Khi loser wait budget ngắn hơn loader p99, một tỷ lệ request có thể hết thời gian chờ; cần chính sách phản hồi rõ, không mặc định ai cũng hit.

### 14.3. Bounded waiting và backpressure

Một retry loop nên có:

1. **Tổng deadline** từ request hoặc job, không chỉ timeout cho từng lệnh Redis.
2. **Backoff + jitter** có giới hạn; không tạo hot spin.
3. **Recheck data cache** sau mỗi khoảng phù hợp, ngừng khi value đủ mới đã có.
4. **Cancellation/interruption** đúng lúc request bị hủy.
5. **Concurrency budget** cho loader và số request chờ.
6. Fallback rõ khi vượt deadline, tránh fail-open bằng truy vấn database không giới hạn.

Nếu một hot key bị nạp lỗi liên tục, cần cân nhắc cooldown/circuit breaker. Nếu dữ liệu cũ được phép phục vụ trong một cửa sổ stale-while-revalidate, hợp đồng phải mô tả rõ tuổi tối đa; không dùng stale cho kiểm tra quyền hoặc giao dịch nếu nghiệp vụ cấm.

## 15. Lỗi phổ biến: khóa đúng về hình thức nhưng sai về quyền sở hữu

| Mẫu sai | Hậu quả | Cách sửa |
| --- | --- | --- |
| `GET lock` rồi `SET lock` | Hai pod cùng nghĩ mình lấy khóa | `SET ... NX PX` nguyên tử |
| `SET NX` rồi `EXPIRE` trong hai lệnh | Crash giữa hai lệnh để lại khóa không TTL | Đặt expiration cùng lệnh acquire |
| Value cố định `"locked"` cho mọi chủ | Không phân biệt chủ mới/cũ | Owner token riêng mỗi acquisition |
| `finally { DEL lockKey; }` | Chủ cũ xóa khóa của chủ mới | Compare-token-and-delete nguyên tử |
| `GET token` rồi `DEL` tách rời | Lease có thể hết giữa check và delete | Lua script/atomic primitive phù hợp |
| `PEXPIRE` không kiểm token | Gia hạn khóa của người khác | Compare-token-and-renew |
| Tin lease còn hạn vì client vừa check | Lease có thể hết ngay sau check | Resource-level fencing/revision khi cần |
| Không có lease | Tiến trình chết giữ khóa vô hạn | Bounded lease và recovery |
| Lease quá ngắn mà không có protection | Công việc cũ và mới cùng ghi | Timeouts, fencing, version; không chỉ tăng lease |
| Lease quá dài | Lâu phục hồi khi chủ chết | Đo operation duration, giới hạn deadline, renewal đúng |
| Chờ lock bằng vòng lặp không giới hạn | Redis QPS/CPU và p99 tăng | Backoff/jitter + wait deadline |
| Không double-check data cache | Sau khi lấy khóa vẫn nạp DB thừa | Recheck cache dưới phạm vi workflow khóa |
| Dùng một lock toàn catalog | Một hot key làm mọi key khác chờ | Khóa theo đơn vị cạnh tranh phù hợp |
| Dùng distributed lock thay DB transaction | Lost update hoặc sai bất biến | DB version/transaction/constraint |
| Chỉ dựa vào Redis failover replication | Có thể hai bên cùng nhận lock qua failover | Đánh giá consistency model, resource fencing |
| `@Cacheable(sync=true)` = distributed lock | Các pod vẫn cùng load | Xác minh provider và thiết kế coordination riêng |

## 16. An toàn vận hành: quan sát khóa như một dependency quan trọng

### 16.1. Metrics

| Metric | Điều muốn biết |
| --- | --- |
| `lock_acquire_success_total` và `lock_acquire_failure_total` | Bao nhiêu request giành được/không được lock? |
| `lock_acquire_latency_p95/p99` | Redis lock có làm tăng tail latency không? |
| `lock_wait_duration` và timeout ratio | Có nhiều loser chờ vượt SLO không? |
| `lease_expired_during_work_total` | Lease quá ngắn, GC pause hoặc loader chậm? |
| `lock_release_not_owner_total` | Chủ đã mất lease, token sai hoặc key bị xóa? |
| `lock_renew_failure_total` | Mất kết nối, pause hay quyền sở hữu đã đổi? |
| `fencing_rejection_total` / stale-write rejected | Có công việc cũ tiếp tục ghi và bị chặn không? |
| `cache_load_concurrency` và single-flight dedupe | Có giảm nạp trùng cùng key không? |
| DB QPS, source CPU, DB p95/p99 | Khóa có thật sự bảo vệ nguồn? |
| Cache hit/miss và stampede events | Eviction, TTL, invalidation có tạo bão miss không? |
| Redis error, failover, restart, lock key count | Lock store có ổn định và lock key tự expire không? |
| Data freshness/revision mismatch | Khóa tối ưu performance có che lấp lỗi dữ liệu cũ không? |

Không đưa toàn bộ `tenantId`, product ID hoặc owner token vào metric label có cardinality vô hạn. Có thể đưa vào trace/log được bảo vệ và lấy mẫu, trong khi metrics được nhóm theo cache name, operation, region, shard và trạng thái.

### 16.2. Log một lần acquisition

Một trace có thể ghi:

~~~text
operation=cache_load
lock_scope=product_snapshot
lock_key_hash=<stable non-sensitive hash>
owner_attempt_id=<random id for tracing>
acquired=true
lease_ms=3000
load_ms=142
release_status=owner_released
snapshot_revision=142
~~~

Không log token đầy đủ nếu nó có thể được dùng như một credential trên hệ thống chưa có giới hạn quyền Redis. Key Redis và lệnh `EVAL` cần chịu authorization/quota hợp lý; không để input người dùng tự chọn namespace lock tùy ý hoặc tạo vô hạn key để gây áp lực memory.

### 16.3. Tình huống báo động

- Lease expiry tăng cùng lúc với GC pause hoặc database query p99.
- Acquire thất bại tăng mạnh sau khi cache TTL hàng nghìn key cùng hết.
- Release status `not owner` tăng đột ngột sau Redis failover.
- DB QPS không giảm dù acquire success cao: có thể loser vẫn tự load hoặc load xảy ra ngoài khóa.
- Redis unavailable khiến mọi request fallback trực tiếp database không giới hạn.
- Có stale write bị chặn bởi fencing: đó là tín hiệu lớp bảo vệ đang cần thiết, không phải lỗi để “tắt version check”.

## 17. Kiểm thử concurrency bằng lịch chạy có chủ đích

Các test chỉ mở 100 thread và sleep ngẫu nhiên có thể bỏ sót lỗi khó. Nên dùng **latch/barrier, fake adapter tại ranh giới I/O, fault injection** và provider Redis thực cho các semantics khóa cần xác minh.

### 17.1. Test A: chỉ một acquire trong lease còn hợp lệ

~~~text
Given: khóa K chưa tồn tại.
When: 100 worker đồng thời tryAcquire(K), mỗi lần token khác nhau.
Then: chỉ một worker nhận OK trong cùng trạng thái Redis không lỗi,
      các worker khác không được tự chạy protected work.
After: owner release bằng token đúng, worker khác có thể acquire.
~~~

Test nên dùng cùng một key, không phải mỗi worker một key khác nhau. Với Redis failover, phải có test riêng; không suy từ một Redis đơn lẻ rằng tính an toàn giữ nguyên khi primary thay đổi.

### 17.2. Test B: chủ cũ không xóa khóa chủ mới

~~~text
1. A acquire K với tokenA, lease rất ngắn.
2. Chờ hoặc điều khiển thời gian để lease A hết.
3. B acquire K với tokenB, xác nhận thành công.
4. A gọi release(K, tokenA).
5. Assert release trả 0; GET K vẫn bằng tokenB.
6. B release(K, tokenB) trả 1.
~~~

Đây là test quan trọng nhất để phân biệt `DEL` mù và compare-and-delete. Không sửa test bằng cách cho A “biết” B đang làm gì từ shared memory; Redis phải thực thi atomic check.

### 17.3. Test C: không gia hạn khóa của chủ mới

~~~text
1. A acquire tokenA, lease hết.
2. B acquire tokenB.
3. A gửi renew(K, tokenA, 10s).
4. Assert kết quả 0 và TTL của khóa B không bị tăng vì lệnh A.
5. B renew bằng tokenB thành công.
~~~

Tách rõ kết quả renew và TTL; dùng `PTTL`/đồng hồ mô phỏng có kiểm soát khi kiểm thử biên thời gian, chấp nhận sai lệch nhỏ do thời gian thực.

### 17.4. Test D: stale writer sau lease expiry

~~~text
1. A acquire lease, nạp snapshot v10 rồi dừng trước publish.
2. Lease A hết. B acquire, đọc v11 và publish v11.
3. B release. Cho A tiếp tục publish v10.
4. Nếu publish vô điều kiện, test có thể nhận v10 => phát hiện lỗi.
5. Nếu contract cấm regression, protected storage từ chối A
   bằng revision/fencing có kiểm tra nguyên tử.
~~~

Chỉ dùng owner token khi release **không đủ** để test D đạt; phải có version/fence ở nơi ghi.

### 17.5. Test E: winner chết, loser không chờ vô hạn

~~~text
1. A acquire K rồi bị kill trước khi điền cache.
2. 500 request cùng miss K và không acquire được.
3. Assert mỗi request chờ trong deadline, recheck cache có backoff.
4. Sau khi lease hết, một bên phù hợp được phép acquire mới.
5. Assert DB concurrency nằm trong budget và hệ thống phục hồi.
~~~

### 17.6. Test F: Redis unavailable hoặc failover

~~~text
1. Redis không truy cập được: tryAcquire timeout/error.
2. Request không giả định đã có lock.
3. Fallback giới hạn tải hoặc trả lỗi theo policy.
4. Khi primary failover, đánh giá trường hợp lock đã ACK
   nhưng trạng thái chưa được replicate tới primary mới.
5. Nếu invariant yêu cầu mạnh, resource fencing/DB guard vẫn bảo vệ.
~~~

Không coi test dùng mock `StringRedisTemplate` là đủ cho `SET NX PX`, Lua atomicity, TTL, network timeouts và failover. Test logic bằng mock vẫn hữu ích, nhưng cần integration test với Redis thật và kiểm thử lỗi phù hợp.

## 18. Bốn tình huống chọn giải pháp

### A. API cache catalog có hot key, dữ liệu chỉ dùng để hiển thị

**Bài toán:** 20 pod cùng miss một key sau khi Redis expire. Mỗi DB load 100 ms, dữ liệu chấp nhận stale ngắn theo policy.

**Hướng làm:** Caffeine gộp load trong một pod, Redis là shared L2, chỉ tại Redis miss mới dùng per-key lease để giảm duplicate load cấp cụm. Loser bounded wait và recheck Redis. Data TTL theo freshness, lock lease theo load deadline. Có thể chấp nhận duplicate load hiếm khi Redis failover, nhưng phải đo DB QPS và stale snapshot.

**Lưu ý:** event cập nhật giá có thể đến trong lúc loader giữ lease; nếu snapshot cũ không được phép ghi, vẫn cần revision check/invalidation, không dựa vào “mình đang có lock”.

### B. Job đồng bộ báo cáo chạy một lần theo shard

**Bài toán:** cùng một shard có thể được nhiều worker pickup sau khi một pod chết.

**Hướng làm:** dùng durable job state/lease và idempotent processing, kèm fencing ở nơi ghi kết quả nếu job có thể kéo dài. Nếu một retry chạy lại, không được tạo hai báo cáo công bố mâu thuẫn. Định nghĩa operation deadline, checkpoint và recovery.

### C. Cập nhật tồn kho khi có đơn hàng

**Bài toán:** không được bán vượt tồn.

**Hướng làm:** transaction DB với atomic update/version/constraint và idempotency của đơn hàng là bắt buộc. Redis lease nếu dùng chỉ giúp giảm tranh chấp, không phải nguồn quyết định kết quả. Không cho phép chủ cũ sau lease ghi đè state mới.

### D. Thu hồi quyền hoặc phiên đăng nhập

**Bài toán:** một quyền bị thu hồi phải không còn được chấp nhận theo hợp đồng bảo mật.

**Hướng làm:** không dựa vào Redis lock + TTL của cache như cơ chế xác nhận quyền cuối cùng. Cần source/credential revision hoặc cơ chế kiểm tra có consistency model phù hợp tại điểm quyết định; event-driven invalidation và lease chỉ hỗ trợ phối hợp, không loại bỏ cửa sổ stale không được phép.

## 19. Bài thực hành: chống cache stampede và chứng minh release an toàn

Thiết kế một service Spring Boot có:

- 8 pod, mỗi pod có **Caffeine L1** với giới hạn dung lượng; **Redis L2** chia sẻ.
- PostgreSQL là nguồn chân lý; một lần load snapshot sản phẩm mất p95 khoảng 80 ms, p99 khoảng 180 ms.
- 300 key nóng chiếm 70% traffic; sau deploy hoặc TTL expiry có thể có 1.000 request cùng miss.
- Redis data TTL thử nghiệm 120 giây, Caffeine TTL 15 giây; giá hiển thị có freshness budget riêng.
- Lock là một key riêng theo tenant + product + biến thể value, thử lease 3 giây; loser chờ tối đa 250 ms.
- Một job thay đổi giá có thể commit bản revision mới trong lúc loader cũ đang chạy.

### Nhiệm vụ 1: lập giao thức acquire/renew/release

Viết bảng:

| Trường | Hợp đồng cần có |
| --- | --- |
| Lock key | Cùng đơn vị tranh chấp, không lẫn data key hay tenant |
| Owner token | Ngẫu nhiên, riêng cho mỗi lần acquire |
| Acquisition | `SET K token NX PX leaseMs` trong một thao tác |
| Lease expiry | Bên khác được thử acquire; chủ cũ phải ngừng coi mình còn quyền |
| Renewal | Chỉ gia hạn nếu key còn mang token đúng; operation có deadline |
| Release | So sánh token và `DEL` nguyên tử; không xóa khóa người khác |
| Failure path | Timeout, không rõ acquire, Redis outage và process crash |
| Stale writer guard | Revision/fencing/transaction bảo vệ ở protected resource |

### Nhiệm vụ 2: vẽ flow cache miss

1. Request đọc Caffeine L1; nếu miss, đọc Redis L2.
2. Chỉ Redis miss mới thử distributed lock. Winner double-check Redis rồi nạp PostgreSQL có timeout.
3. Khi nạp thành công, xác minh revision/freshness trước khi publish; release khóa bằng compare-delete.
4. Loser bounded wait và recheck Redis, không tự tạo một làn sóng truy vấn nguồn.
5. Khi winner chết hoặc nguồn lỗi, lease hết và hệ thống có lối phục hồi. Thử trường hợp hai pod cùng chạy khi lease chủ cũ hết.

### Nhiệm vụ 3: viết test race theo timeline cố định

Tạo bốn test:

~~~text
T1: 100 acquire cùng K -> 1 winner trong cùng Redis instance.
T2: A lease hết, B lấy K, A release -> không xóa khóa B.
T3: A lease hết, B lấy K, A renew -> không kéo dài lease B.
T4: A bị pause, B publish v12, A trở lại với v11
    -> resource không cho bản cũ ghi đè nếu policy cấm stale.
~~~

### Nhiệm vụ 4: đo trước và sau

Đo `lock_acquire_success/failure`, wait p95/p99, release-not-owner, lease-expired-during-work, DB QPS, number of duplicate loads, API p95/p99, hit ratio L1/L2, Redis QPS/memory, GC pause và revision mismatch. So sánh với phương án **không có distributed lock** dưới cùng workload và điều kiện lỗi, thay vì chỉ nhìn số lần acquire thành công.

### Câu hỏi tự kiểm tra

1. Vì sao `SET NX PX` an toàn hơn chuỗi `GET; SET; EXPIRE`?
2. Vì sao khóa cần owner token riêng cho **mỗi lần acquisition**, chứ không phải value cố định?
3. Nếu A bị pause tới khi lease hết và B lấy khóa, điều gì xảy ra khi A gọi `DEL K`?
4. So sánh token rồi xóa bằng hai lệnh `GET`, `DEL` có còn race không? Lua script giúp gì?
5. Tại sao `PEXPIRE` vô điều kiện có thể kéo dài lease của chủ khác?
6. Khi lease hết, điều gì khiến fencing token khác owner token ngẫu nhiên?
7. Vì sao protected resource phải kiểm fencing/version thay vì chỉ tin lock service?
8. Khóa Redis chỉ một primary có thể sai thế nào trong failover dùng replication bất đồng bộ?
9. `@Cacheable(sync=true)` có đồng nghĩa đã có distributed lock giữa mọi Spring Boot pod không?
10. Khi winner nạp nguồn thất bại, loser nên làm gì để không gây stampede?
11. Vì sao lock lease và data cache TTL phải được tính riêng?
12. Với tồn kho hoặc giao dịch tiền, tại sao Redis lease không thay thế DB transaction và idempotency?

**Tiêu chí hoàn thành:** bạn giải thích được **quyền sở hữu, thời hạn thuê, cách gia hạn và giải phóng an toàn** của một khóa phân tán; tự triển khai và kiểm tra `SET NX PX`, compare-token-and-delete, compare-token-and-renew; chứng minh được giới hạn khi chủ cũ thức dậy sau lease và đề xuất revision/fencing tại nơi ghi. Khi áp dụng vào **DATA_CACHING**, bạn chỉ thêm khóa để giảm nạp trùng khi có lợi ích thực, vẫn duy trì cache key, TTL, invalidation, Caffeine, Redis, Spring Cache và đo tải nguồn để không đánh đổi tính đúng đắn lấy một cache hit nhanh.
