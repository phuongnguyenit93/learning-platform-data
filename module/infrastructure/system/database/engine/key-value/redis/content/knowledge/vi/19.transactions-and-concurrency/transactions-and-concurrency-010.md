# Thiết kế thao tác an toàn khi có yêu cầu đồng thời

## 1. Vì sao một lệnh Redis nhanh chưa đủ để tránh lỗi đồng thời?

Redis cung cấp các cấu trúc String, Hash, Set, Sorted Set và Streams với những lệnh như GET, INCR, HINCRBY, SADD, ZADD và XADD. Nhiều lệnh **được thực thi nguyên tử ở mức một lệnh trên một Redis primary**, nên rất thích hợp cho hệ thống Java có nhiều request cùng đến. Tuy nhiên, **một chuỗi gồm nhiều lệnh Redis riêng lẻ không tự trở thành một thao tác nghiệp vụ nguyên tử**.

Xét chức năng bán vé: Redis lưu số vé còn lại dưới key **tickets:concert:42:available**, ban đầu bằng 1. Hai request A và B chạy đồng thời:

~~~text
T0: Redis GET tickets:concert:42:available = 1

Request A: GET -> 1        Request B: GET -> 1
Request A: "còn vé"        Request B: "còn vé"
Request A: SET -> 0        Request B: SET -> 0

Hai request cùng báo "đặt thành công"
Nhưng hệ thống chỉ có đúng một vé ban đầu.
~~~

Vấn đề không phải Redis đã chạy **SET** nửa chừng. Mỗi SET đều nguyên tử, nhưng điều kiện “còn vé hay không?” được kiểm tra bằng GET ở **một thời điểm khác** với lúc SET. Trạng thái có thể thay đổi giữa hai lời gọi.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant R as Redis
    participant B as Request B
    A->>R: GET stock
    R-->>A: 1
    B->>R: GET stock
    R-->>B: 1
    A->>R: SET stock 0
    R-->>A: OK
    B->>R: SET stock 0
    R-->>B: OK
    Note over A,B: Cả hai tưởng đặt được 1 vé
~~~

**Mục tiêu của bài học** là biết thiết kế một thao tác sao cho, dù có nhiều request, worker và client Redis hoạt động đồng thời, hệ thống vẫn duy trì **bất biến nghiệp vụ** và xử lý được lỗi mạng, retry, TTL, failover cùng các side effect ở hệ thống bên ngoài.

Sau bài, bạn sẽ:

1. Nhận diện **lost update**, **check-then-act**, ghi đè stale data và double processing.
2. Phân biệt **atomic command**, **MULTI/EXEC**, **WATCH**, **Lua script** và **distributed lock**.
3. Chọn cách kiểm soát đồng thời cho từng mô hình dữ liệu Redis.
4. Xây dựng một thao tác trừ tồn kho có điều kiện, chống retry trùng bằng request ID.
5. Triển khai mẫu Java Lettuce dùng optimistic locking, giới hạn retry và giải quyết trạng thái kết quả không chắc chắn.
6. Hiểu ranh giới đảm bảo với Redis Cluster, TTL, eviction, replication và hệ thống khác Redis.

## 2. Thiết kế từ bất biến nghiệp vụ, không từ tên lệnh Redis

### 2.1. Bất biến (invariant) là gì?

**Bất biến** là điều kiện phải luôn đúng đối với trạng thái hợp lệ của nghiệp vụ, bất kể thứ tự request.

| Nghiệp vụ | Bất biến cần giữ | Rủi ro khi nhiều request |
| --- | --- | --- |
| Bán vé | **available ≥ 0**, mỗi vé chỉ cấp một lần | Hai request cùng vượt tồn kho |
| Ví điểm | Số dư không âm, không ghi nợ quá giới hạn | Hai lần trừ cùng đọc số dư cũ |
| Đổi thông tin hồ sơ | Không mất cập nhật dựa trên bản đọc cũ | Last writer ghi đè thay đổi của writer khác |
| Xếp hạng điểm cao nhất | Score chỉ tăng khi có kỷ lục mới | Request điểm thấp ghi đè score cao |
| Xử lý thanh toán | Một request ID không phát sinh side effect hai lần | Timeout khiến retry thanh toán |
| Cấp một slot lịch | Không có hai chủ sở hữu cho cùng slot | Check-then-create bị cạnh tranh |
| Khóa công việc tạm thời | Chỉ chủ hợp lệ thao tác trong thời hạn được phép | Lock hết hạn trong khi worker cũ vẫn chạy |

Redis cung cấp công cụ để xây các bất biến, nhưng **ứng dụng phải phát biểu chính xác bất biến trước**. Ví dụ không nên chọn ZADD GT chỉ vì nó là lệnh nguyên tử nếu chính sách điểm cho phép giảm sau xử phạt. Khi đó “score luôn tăng” không còn là bất biến đúng.

### 2.2. Ranh giới của tính nguyên tử

Redis thường xử lý một lệnh tại primary theo một thứ tự rõ ràng. Những điều sau cần được tách:

- **Một lệnh nguyên tử:** các request khác không xen vào giữa các bước nội bộ của lệnh.
- **Nhiều lệnh trong transaction Redis:** có thể nhóm để Redis thực thi liên tiếp trong EXEC, không bị lệnh khác chen giữa các lệnh đã xếp hàng.
- **Điều kiện phụ thuộc trạng thái hiện tại:** phải đặt việc kiểm tra và thay đổi vào cùng đơn vị nguyên tử hoặc dùng cơ chế lạc quan như WATCH.
- **Bền vững sau sự cố:** nguyên tử khi đang xử lý **không có nghĩa** bản ghi chắc chắn sống sót qua failover hoặc mất điện.
- **Side effect bên ngoài Redis:** Redis không tự rollback một giao dịch SQL, API thanh toán hay email nếu một lệnh Redis thất bại.

Đừng dùng từ “transaction” như lời bảo đảm bao trùm tất cả tính chất ACID của cơ sở dữ liệu quan hệ. Cần kiểm tra cụ thể **isolation**, xử lý lỗi, durability, phạm vi key và hành vi ứng dụng.

### 2.3. An toàn (safety) khác khả năng tiến triển (liveness)

Hai mục tiêu đều quan trọng:

- **Safety:** không bao giờ cấp hai vé cho một suất chỉ còn một vé, không giảm tồn kho dưới 0.
- **Liveness:** request hợp lệ không bị chờ vô hạn, pending được xử lý, xung đột có chính sách retry và hệ thống có đường phục hồi.

Một khóa giữ mãi có thể hạn chế lỗi xung đột nhưng làm mọi request khác kẹt. Một vòng lặp CAS retry không giới hạn có thể tiếp tục tranh chấp mà không hoàn thành. Thiết kế đúng cần cả **bất biến** lẫn **thời gian chờ, retry budget và fallback**.

## 3. Các kiểu lỗi đồng thời thường gặp

### 3.1. Lost update: hai client dùng cùng bản đọc cũ

~~~text
Counter = 10
A đọc 10, tính 11
B đọc 10, tính 11
A SET 11
B SET 11
Kết quả = 11, nhưng đã có 2 lần tăng -> mong đợi 12
~~~

Giải pháp đơn giản nhất là **INCR**: chuyển phép đọc–cộng–ghi vào một lệnh Redis nguyên tử.

### 3.2. Check-then-act (TOCTOU)

~~~text
IF GET available > 0:
    DECR available
    báo thành công
~~~

Hai request đều có thể kiểm tra thành công trước khi trừ. **DECR** tự nó nguyên tử, nhưng không chứa điều kiện “chỉ trừ khi available ≥ 1”; kết quả có thể xuống **-1** nếu không có cơ chế chặn.

Giải pháp cần **đọc điều kiện và ghi cùng một thao tác không bị xen vào**, chẳng hạn Lua hoặc WATCH/MULTI/EXEC.

### 3.3. Stale snapshot và ghi đè dữ liệu của người khác

Giả sử một Hash:

~~~text
user:42 -> {name: "An", city: "Ha Noi", _rev: 7}
~~~

Client A lấy snapshot rồi đổi **name**; client B đổi **city**. Nếu cả hai ghi lại toàn bộ Hash từ snapshot cũ, giá trị từ client chạy sau có thể ghi đè thay đổi của client kia.

Nếu hai field độc lập, dùng **HSET chỉ field cần sửa** giúp giảm phạm vi ghi đè. Nếu nhiều field tạo thành một bất biến chung, dùng **revision + CAS** để bảo đảm cập nhật chỉ diễn ra trên phiên bản đã đọc.

### 3.4. Double processing khi retry sau timeout

~~~text
A gửi INCR orders:processed
Redis tăng thành công
Phản hồi mất trên mạng
A timeout và gửi INCR lần nữa
Redis tăng lần hai
~~~

Nguyên tử của INCR **không có nghĩa** một request HTTP chỉ được áp dụng một lần. Với thao tác có side effect không idempotent, cần **request ID** và nơi ghi nhận kết quả đã xử lý, có cùng ranh giới nguyên tử với thao tác thay đổi trạng thái liên quan.

### 3.5. Lock cũ tiếp tục làm việc sau khi hết hạn

Worker A giữ khóa với TTL 10 giây, nhưng bị tạm dừng 20 giây. Redis cho khóa hết hạn và worker B nhận khóa mới; worker A tỉnh dậy vẫn có thể ghi vào database nếu không có **fencing/version check** ở tài nguyên đích. Có khóa phân tán không tự làm mọi thao tác phía sau được an toàn.

## 4. Chọn công cụ theo loại bất biến và mức cạnh tranh

| Yêu cầu | Công cụ thường phù hợp | Ghi nhớ |
| --- | --- | --- |
| Cộng hoặc trừ không có điều kiện khác | **INCRBY/DECRBY**, **HINCRBY** | Một lệnh nguyên tử; chưa tự chặn số âm |
| Thêm phần tử nếu chưa tồn tại | **SADD**, **SET NX** theo đúng phạm vi | Set member và Redis key có ngữ nghĩa khác nhau |
| Giữ điểm cao nhất của một member | **ZADD GT** | Điều kiện trên score cùng member, không phải CAS version |
| Cập nhật nhiều field của một Hash cùng lúc | **HSET nhiều cặp field/value** | Một lệnh nguyên tử, nhưng không tự bảo vệ expected revision |
| Nhiều thao tác có trình tự xác định, không cần nhánh theo kết quả | **MULTI/EXEC** | Không có rollback tự động khi lỗi runtime |
| Đọc dữ liệu, quyết định ở client rồi ghi nếu không ai sửa | **WATCH/MULTI/EXEC** | Optimistic locking, có thể abort rồi retry |
| Kiểm tra điều kiện rồi ghi nhiều thao tác trong Redis | **Lua script / Redis Function** | Nguyên tử trong một lượt chạy; cần hạn chế thời gian chạy |
| Ngăn xử lý lại cùng request ID | **Idempotency record + thao tác nguyên tử** | Cần xử lý timeout và giữ record đủ lâu |
| Phối hợp công việc lâu, có side effect bên ngoài | **Lease/lock + fencing/idempotency** | SET NX PX không tự bảo vệ DB khỏi chủ khóa cũ |
| Giao dịch liên quan database và Redis | **Outbox/inbox, state machine, bù trừ** | Redis transaction không bao trùm database bên ngoài |

**Nguyên tắc:** dùng giải pháp **đơn giản nhất thỏa bất biến**, không mặc định thêm distributed lock cho mọi lệnh. Nếu một **INCRBY** hoặc **ZADD GT** giải quyết trọn yêu cầu, khóa ngoài thường chỉ tăng contention và độ phức tạp.

## 5. Các lệnh nguyên tử đã có sẵn: tận dụng trước khi tự viết transaction

### 5.1. INCR, DECR, HINCRBY

~~~bash
redis-cli -p 6379 SET lab:conc:views 10
redis-cli -p 6379 INCR lab:conc:views
redis-cli -p 6379 INCRBY lab:conc:views 5
redis-cli -p 6379 GET lab:conc:views
~~~

Kết quả theo thứ tự: 11, 16, giá trị cuối 16. Hai client gọi INCR đồng thời trên cùng primary không cùng đọc 10 rồi ghi đè nhau như ví dụ GET/SET trước đó.

Với một Hash:

~~~bash
redis-cli -p 6379 HINCRBY lab:conc:stats clicks 1
redis-cli -p 6379 HINCRBY lab:conc:stats clicks 5
redis-cli -p 6379 HGET lab:conc:stats clicks
~~~

HINCRBY có thể khởi tạo field số nguyên khi chưa có và tăng nguyên tử. Tuy nhiên nếu tồn kho chỉ được phép **≥ 0**, gọi DECRBY tự do có thể vẫn đưa nó xuống âm. Nguyên tử **không đồng nghĩa kiểm tra tất cả quy tắc nghiệp vụ**.

### 5.2. SET NX và XX với TTL

~~~bash
# Chỉ tạo key nếu key chưa tồn tại, hết hạn sau 30 giây.
redis-cli -p 6379 SET lab:conc:claim:order-42 worker-A NX PX 30000
redis-cli -p 6379 SET lab:conc:claim:order-42 worker-B NX PX 30000
redis-cli -p 6379 PTTL lab:conc:claim:order-42
~~~

Lần đầu thường trả OK, lần hai trả nil/null khi key vẫn tồn tại. **SET ... NX PX ...** kiểm tra key chưa có, gán value và TTL trong **một lệnh**; an toàn hơn chuỗi riêng **SETNX** rồi **EXPIRE** vì có cửa sổ crash giữa hai lệnh.

SET NX phù hợp tạo marker/key/lease theo điều kiện key vắng mặt. Nó không thay thế kiểm tra đúng chủ khóa khi **giải phóng** hay **gia hạn** khóa; không được DEL mù chỉ vì client từng giữ khóa.

### 5.3. SADD, HSET và ZADD có điều kiện

~~~bash
redis-cli -p 6379 SADD lab:conc:members user-42
redis-cli -p 6379 SADD lab:conc:members user-42
redis-cli -p 6379 HSET lab:conc:user:42 name An city Hue
redis-cli -p 6379 ZADD lab:conc:highscore GT CH 120 user-42
~~~

- **SADD** chỉ thêm member mới trong Set, trả 0 nếu member đã có.
- **HSET** cập nhật các field đã chỉ định trong một lệnh; không phải write-back toàn bộ Hash cũ.
- **ZADD GT CH** có thể bảo vệ tính chất score không giảm trong một primary, **nếu mọi writer đều tuân thủ quy tắc**. Trả 1 khi member mới được thêm hoặc score đã đổi; không phải báo lỗi nếu trả 0.

Các lệnh trên xử lý **một key mỗi lần**. Khi invariant liên quan **hai key** hoặc cần kiểm tra trạng thái ở client, phải chọn ranh giới nguyên tử rộng hơn.

## 6. MULTI/EXEC: chạy nhiều lệnh liên tiếp, không tự đọc để rẽ nhánh

### 6.1. Cơ chế của giao dịch Redis

Redis hỗ trợ:

~~~text
MULTI
  <command 1>
  <command 2>
  ...
EXEC
~~~

Sau **MULTI**, các lệnh hợp lệ được **xếp hàng** và thường trả phản hồi **QUEUED**. Khi client gọi **EXEC**, Redis thực thi các lệnh đã xếp theo thứ tự mà không cho lệnh từ client khác xen giữa các bước của transaction trên cùng primary. **DISCARD** hủy danh sách lệnh đang xếp và thoát trạng thái transaction.

Ví dụ:

~~~bash
# Dùng redis-cli tương tác để tất cả dòng chạy trên CÙNG connection.
redis-cli -p 6379

MULTI
INCR lab:conc:orders:count
HSET lab:conc:order:901 status accepted
EXEC
~~~

Hai lệnh Redis trong EXEC được thực thi liền nhau theo thứ tự. Nhưng **MULTI không tự biết** lệnh nào thỏa quy tắc nghiệp vụ: nó không giúp viết “GET stock, nếu > 0 mới DECR stock” bằng một nhánh điều kiện thuần Redis CLI trong cùng transaction.

### 6.2. Không được dựa vào kết quả lệnh đang QUEUED

Ví dụ ý tưởng sai:

~~~text
MULTI
GET stock              -> QUEUED, chưa trả số tồn
IF stock > 0 ...        -> không phải cú pháp điều kiện giao dịch Redis
DECR stock             -> QUEUED, sẽ chạy không điều kiện nếu được EXEC
EXEC
~~~

**GET trong MULTI không trả ngay giá trị để Java kiểm tra rồi quyết định xếp lệnh kế tiếp.** Kết quả của các lệnh chỉ được trả khi EXEC hoàn thành. Nếu cần quyết định dựa vào dữ liệu, phải đọc trước khi MULTI rồi **WATCH** để bảo đảm không ai thay đổi, hoặc chuyển logic sang Lua/Redis Function.

### 6.3. MULTI/EXEC không tự rollback khi lệnh đã chạy bị lỗi

Redis transaction **không phải** một transaction SQL có rollback tổng quát. Cần phân biệt:

| Thời điểm lỗi | Hành vi thường gặp |
| --- | --- |
| Lệnh sai cú pháp/sai số đối số khi xếp hàng | Redis ghi nhận lỗi queueing; EXEC có thể từ chối toàn bộ transaction với **EXECABORT** |
| Lệnh có cú pháp hợp lệ nhưng lỗi khi thực thi (ví dụ WRONGTYPE) | Lệnh đó trả error trong kết quả EXEC; **các lệnh khác vẫn có thể được thực thi** |
| WATCH phát hiện key bị thay đổi | **EXEC abort**, không chạy các lệnh xếp hàng; client nhận kết quả abort/null theo giao thức |
| Connection mất sau khi gửi EXEC | Client có thể **không biết** EXEC đã chạy hay chưa; không retry mù |

Ví dụ lỗi runtime:

~~~text
SET lab:conc:string hello
MULTI
INCR lab:conc:counter
LPUSH lab:conc:string x      # WRONGTYPE tại thời điểm thực thi
INCR lab:conc:other
EXEC
~~~

Lệnh LPUSH lỗi vì key là String, nhưng hai lệnh INCR vẫn có thể thành công. **Không được cho rằng mọi ghi trước lỗi tự được hoàn tác**. Trong production, validate type/schema trước khi vào transaction và thiết kế khả năng sửa chữa khi nhận partial application theo ngữ nghĩa Redis.

### 6.4. Kết quả EXEC cần được giải mã theo từng lệnh

EXEC trả một tập phản hồi tương ứng thứ tự các lệnh đã xếp (hoặc trạng thái abort). Nếu Java chỉ kiểm tra “EXEC không ném exception”, có thể bỏ qua lỗi runtime được chứa bên trong kết quả từng lệnh.

Khi triển khai:

1. Ghi lại thứ tự command được queue.
2. Xác định kiểu phản hồi từng command.
3. Phân biệt **abort do WATCH** với **runtime error** và **timeout không chắc kết quả**.
4. Chỉ xác nhận nghiệp vụ thành công khi các phản hồi cần thiết thỏa hợp đồng.

## 7. WATCH + MULTI/EXEC: optimistic locking và CAS

### 7.1. WATCH kiểm tra key có bị thay đổi giữa đọc và ghi không

**WATCH** cho phép client đánh dấu một hoặc nhiều key cần giám sát. Nếu một key đã WATCH bị thay đổi trước khi EXEC, Redis khiến EXEC **abort** để tránh dựa trên snapshot đã cũ.

Quy trình khái niệm:

~~~mermaid
flowchart TD
    A["WATCH key"] --> B["GET/HGET dữ liệu hiện tại"]
    B --> C{"Điều kiện nghiệp vụ đạt?"}
    C -- "Không" --> D["UNWATCH + trả kết quả nghiệp vụ"]
    C -- "Có" --> E["MULTI + xếp lệnh ghi"]
    E --> F["EXEC"]
    F --> G{"EXEC bị abort?"}
    G -- "Có" --> H["Backoff + đọc lại từ đầu"]
    H --> A
    G -- "Không" --> I["Xem toàn bộ phản hồi + hoàn tất"]
~~~

Điều kiện “key vẫn không đổi” được Redis kiểm tra **khi EXEC**, không cần giữ một mutex Java chung giữa các process. Hai request có thể cùng WATCH/GET, nhưng request chạy EXEC sau sẽ bị abort nếu request trước đã làm thay đổi key được WATCH.

### 7.2. Ví dụ bán một vé cuối bằng WATCH

Trên một kết nối Redis tương tác, khởi tạo:

~~~bash
redis-cli -p 6379 SET lab:conc:stock 1
~~~

Terminal A và B có thể dùng hai kết nối để tái hiện race:

~~~text
Terminal A: WATCH lab:conc:stock
Terminal A: GET lab:conc:stock                 -> "1"
Terminal B: WATCH lab:conc:stock
Terminal B: GET lab:conc:stock                 -> "1"

Terminal A: MULTI
Terminal A: DECR lab:conc:stock                -> QUEUED
Terminal A: EXEC                              -> [0]

Terminal B: MULTI
Terminal B: DECR lab:conc:stock                -> QUEUED
Terminal B: EXEC                              -> abort/null vì key đã đổi
~~~

Nếu B thực sự đọc lại sau khi A thắng, nó thấy stock=0 và phải từ chối nghiệp vụ thay vì thử DECR lần nữa. **WATCH không tự chặn số âm**: client vẫn có trách nhiệm kiểm tra stock trước MULTI và chỉ xếp lệnh nếu còn đủ.

### 7.3. WATCH theo key, không theo một field riêng trong Hash

~~~bash
WATCH lab:conc:user:42
HGET lab:conc:user:42 _rev
~~~

Nếu client khác cập nhật một field khác **trong cùng Hash key**, WATCH vẫn có thể khiến EXEC abort. Đó là vì Redis giám sát **key**, không phải field. Với entity “nóng” có nhiều trường độc lập, cách này có thể tạo nhiều **false contention** theo nghĩa nghiệp vụ (có thay đổi không liên quan nhưng transaction vẫn abort).

Cách giảm contention:

- Chỉ HSET field độc lập nếu không cần kiểm tra bất biến liên trường.
- Tách những phần trạng thái độc lập sang các key riêng **khi hợp đồng nghiệp vụ cho phép**.
- Hoặc đưa điều kiện chính xác trên từng field/revision vào Lua để không phải abort mọi thay đổi không liên quan.

### 7.4. WATCH có thể abort vì expire hoặc eviction

WATCH không chỉ quan tâm đến một lệnh SET/DEL thủ công. **Một key hết hạn hoặc bị eviction** có thể làm transaction WATCH abort; từ **Redis 6.0.9**, expiration được xử lý như thay đổi có thể khiến WATCH abort.

Vì vậy, khi làm CAS trên key có TTL:

- Đừng coi EXEC abort luôn là “một worker khác đã cập nhật dữ liệu nghiệp vụ”.
- Sau abort, đọc lại trạng thái và phân biệt key biến mất với revision thay đổi.
- Không tự tạo lại key rồi ghi với cùng revision cũ khi cần bảo vệ khỏi **ABA** (key xóa rồi tạo lại nhưng value trùng).

### 7.5. Retrying WATCH phải có giới hạn

Một vòng lặp CAS đúng không nên chạy mãi:

~~~text
for attempt = 1..MAX_ATTEMPTS:
    WATCH key
    read current state
    if business rule denies: UNWATCH; return DENIED
    MULTI; queue writes
    result = EXEC
    if committed: return SUCCESS
    backoff + jitter
return CONFLICT_OR_BUSY
~~~

**Backoff có jitter** giảm khả năng nhiều worker cứ xung đột ở cùng nhịp. Nhưng khi một request đã gửi EXEC mà **timeout**, nó không giống abort có xác nhận: có thể EXEC đã thành công. Nếu request có side effect không idempotent, phải xác minh bằng **request ID/idempotency record** hoặc trả trạng thái không chắc chắn; không tự coi đó là conflict rồi thực hiện lại.

## 8. Lua script và Redis Function: điều kiện và ghi trong một lượt

### 8.1. Khi nào nên đưa logic vào Redis?

Nếu thao tác cần kiểm tra điều kiện trước khi cập nhật, nhưng tất cả dữ liệu liên quan nằm trong Redis và phạm vi key đáp ứng ràng buộc, **Lua script** là lựa chọn ngắn gọn:

~~~text
EVAL script numkeys key [key ...] arg [arg ...]
~~~

Script có thể **GET**, kiểm tra bằng Lua, rồi **DECRBY/HSET/SET** trước khi nhường quyền xử lý cho lệnh client khác. Những lệnh Redis khác không xen vào giữa các bước script đang chạy trên cùng server.

Ví dụ mô tả:

~~~lua
-- KEYS[1]: stock key
-- ARGV[1]: số lượng đặt
local raw = redis.call('GET', KEYS[1])
if not raw then return -2 end

local stock = tonumber(raw)
local qty = tonumber(ARGV[1])
if not stock or not qty or qty < 1 or qty ~= math.floor(qty) then
    return redis.error_reply('ERR invalid stock or quantity')
end
if stock < qty then return 0 end

redis.call('DECRBY', KEYS[1], qty)
return 1
~~~

Quy ước:

- **1**: đã trừ kho thành công.
- **0**: không đủ tồn kho, không trừ.
- **-2**: key tồn kho chưa được khởi tạo.
- **Error reply**: dữ liệu số/đầu vào không hợp lệ.

Khi hai request cạnh tranh một vé, script chỉ cho phép request đầu thấy stock đủ và trừ thành 0; request sau thấy 0 rồi trả 0. Không có cửa sổ GET/DECRBY bị chen vào.

### 8.2. Giới hạn quan trọng của Lua

- **Script chạy nguyên tử đối với các lệnh Redis khác**, nhưng nếu chạy quá lâu sẽ chặn nhiều thao tác khác trên server; tránh vòng lặp lớn và công việc nặng.
- **Lỗi runtime không tự rollback các lệnh ghi đã thực hiện trước lỗi.** Phải validate key type/arguments/bất biến trước khi ghi và chú ý lỗi tài nguyên vẫn có thể xảy ra.
- Không gọi network/SQL/API ngoài Redis ngay bên trong Lua chạy ở Redis; Redis script không phải môi trường giao dịch phân tán với các hệ thống đó.
- Với Redis Cluster, các key được script truy cập phải tuân thủ ràng buộc **hash slot phù hợp** và khai báo key đúng cách; không suy diễn bằng cách tự xây tên key “ẩn” để né routing.
- Script phải có kết quả/định nghĩa trường hợp lỗi rõ ràng, được version hóa và kiểm thử đồng thời trên server thực.

### 8.3. EVALSHA và Redis Functions

Đối với script được dùng nhiều lần, client có thể nạp script và gọi bằng **EVALSHA** để không truyền lại toàn bộ mã mỗi request; nếu server chưa có script trong cache có thể nhận **NOSCRIPT** và cần nạp lại.

Trên các phiên bản Redis hỗ trợ **Redis Functions** (Redis 7 trở lên), có thể đóng gói logic dùng chung và gọi bằng **FCALL**. Functions giúp quản lý code phía Redis theo cách khác với script cache; **không** tự biến một thao tác đa hệ thống thành transaction bền vững hoặc cho phép bỏ qua các ràng buộc hash slot.

### 8.4. WATCH và Lua nên chọn cái nào?

| Đặc điểm | WATCH/MULTI/EXEC | Lua/Redis Function |
| --- | --- | --- |
| Quy tắc điều kiện nằm ở đâu? | Java đọc và quyết định | Redis kiểm tra/ghi ngay trong code server |
| Xung đột | EXEC abort và có thể retry | Thao tác được tuần tự hóa theo lượt script |
| Round trip | Nhiều bước WATCH, đọc, MULTI, EXEC | Thường một lời gọi EVAL/FCALL sau khi có code |
| Công việc phức tạp trong Java | Dễ dùng dữ liệu/validation tầng ứng dụng | Chỉ nên xử lý logic ngắn, không gọi IO ngoài |
| Runtime errors | Lệnh EXEC có thể lỗi từng phần | Lỗi script có thể để lại ghi trước lỗi |
| Phạm vi atomic | Cùng Redis instance/slot hợp lệ | Cùng Redis instance/slot hợp lệ |

Với yêu cầu chỉ so sánh số và cập nhật vài key, **Lua** thường đơn giản. Với nghiệp vụ cần đọc dữ liệu rồi áp dụng thuật toán Java phức tạp, **WATCH** có thể dễ duy trì hơn, miễn có retry/fallback và idempotency đúng.

## 9. Idempotency: xử lý an toàn khi một request bị gửi lại

### 9.1. Vì sao “một lần thực thi nguyên tử” chưa đủ?

Giả sử một request đặt hai vé có mã **req-901**. Server nhận request, trừ stock thành công, nhưng HTTP response bị mất. Client retry cùng request ID:

~~~text
Client -> Java -> Redis: request req-901, qty=2
Redis trừ 2 và trả SUCCESS
Java/crash/network làm response bị mất
Client retry: req-901, qty=2
~~~

Nếu logic chỉ kiểm tra **stock còn đủ**, một request có thể trừ stock hai lần nếu lúc retry vẫn còn vé. **Idempotency** có nghĩa áp dụng lại **cùng một thao tác nghiệp vụ** không làm side effect bị nhân đôi, và có thể trả lại kết quả đã xác định trước đó.

Tạo một **idempotency key** duy nhất theo phạm vi nghiệp vụ, chẳng hạn **tenant + operation type + request ID**. Không dùng user ID làm request ID nếu một người được phép đặt nhiều lần.

### 9.2. Ghi nhận kết quả cùng ranh giới atomic với biến đổi Redis

Mô hình:

~~~text
stock:{concert-42}          -> String "3"
idem:{concert-42}:requests -> Hash:
                              req-901 -> "OK:2"
                              req-902 -> "DENIED"
~~~

Hai key chứa cùng **hash tag {concert-42}** để có thể dùng chung một script trong Redis Cluster. Dùng Hash là một lựa chọn minh họa; hệ thống thực cần kiểm soát kích thước lịch sử request và retention.

Pseudo-code:

~~~text
handle(requestId, qty):
    if requestId đã có trong idem:
        return kết quả đã lưu
    if qty sai hoặc stock chưa khởi tạo:
        return lỗi
    if stock < qty:
        ghi kết quả DENIED theo chính sách
        return DENIED
    giảm stock qty
    ghi kết quả OK với requestId
    return OK
~~~

Toàn bộ việc **kiểm tra request ID + kiểm tra tồn kho + ghi kết quả** phải nằm trong **cùng đơn vị xử lý nguyên tử** nếu muốn tránh hai request cùng ID chạy đồng thời đều được chấp nhận. Tách thành HGET request → GET stock → DECRBY stock → HSET request bằng các round trip độc lập vẫn có race condition.

### 9.3. Script mẫu: giữ stock không âm và chống request trùng

~~~lua
-- KEYS[1]: stock:{concert-42}
-- KEYS[2]: idem:{concert-42}:requests
-- ARGV[1]: request ID đã xác thực
-- ARGV[2]: số lượng vé, nguyên dương trong miền số an toàn

local requestId = ARGV[1]
local qty = tonumber(ARGV[2])
if not requestId or requestId == '' then
    return redis.error_reply('ERR empty request ID')
end
if not qty or qty < 1 or qty ~= math.floor(qty)
        or qty > 9007199254740991 then
    return redis.error_reply('ERR invalid quantity')
end

local stockType = redis.call('TYPE', KEYS[1]).ok
local idemType = redis.call('TYPE', KEYS[2]).ok
if stockType ~= 'string' or
        (idemType ~= 'none' and idemType ~= 'hash') then
    return redis.error_reply('ERR unexpected key type')
end

local existing = redis.call('HGET', KEYS[2], requestId)
if existing then
    -- 2 = đã xử lý request ID này; trả lại kết quả cũ.
    return {2, existing}
end

local stock = tonumber(redis.call('GET', KEYS[1]))
if not stock or stock < 0 or stock ~= math.floor(stock)
        or stock > 9007199254740991 then
    return redis.error_reply('ERR invalid stock value')
end

if stock < qty then
    redis.call('HSET', KEYS[2], requestId, 'DENIED')
    return {0, 'DENIED'}
end

redis.call('DECRBY', KEYS[1], qty)
redis.call('HSET', KEYS[2], requestId, 'OK:' .. ARGV[2])
return {1, 'OK:' .. ARGV[2]}
~~~

**Giải thích quy ước phản hồi:**

| Kết quả | Ý nghĩa |
| --- | --- |
| **{1, "OK:2"}** | Lần đầu xử lý request, đã trừ 2 vé |
| **{0, "DENIED"}** | Lần đầu xử lý request nhưng không đủ tồn kho, đã lưu quyết định từ chối |
| **{2, "OK:2"}** | Request ID đã xử lý trước, trả lại kết quả cũ mà không trừ tiếp |
| **{2, "DENIED"}** | Request ID từng bị từ chối, không xét lại tồn kho cho cùng ID |
| **Error reply** | Input/key không hợp lệ hoặc lỗi server; không coi là từ chối nghiệp vụ |

**Đây là mẫu hướng dẫn chứ không phải giao thức thanh toán production hoàn chỉnh.** Phần lớn lỗi dữ liệu được kiểm tra trước khi ghi, nhưng Redis Lua **không rollback** nếu xảy ra lỗi runtime, OOM hay lỗi ghi giữa **DECRBY** và **HSET**. Khi yêu cầu độ tin cậy cao hơn, cần kiểm soát cấu hình bộ nhớ, failover, persistence và khả năng đối soát/rebuild; thậm chí cần một hệ dữ liệu có transaction phù hợp hơn.

Đồng thời, trong môi trường Lua Redis dùng số dấu phẩy động, các giá trị nguyên lớn cần giới hạn miền biểu diễn an toàn hoặc sử dụng chiến lược xử lý số khác. **Không** dùng script này cho giá trị tiền/đơn vị tài chính đòi hỏi chính xác hoặc tồn kho vượt miền đã kiểm tra.

### 9.4. Ghi nhớ payload của một request ID

Một hệ thực cần tránh:

~~~text
req-901, qty=2  -> lưu OK:2
req-901, qty=5  -> bị xem như retry và trả OK:2
~~~

Trường hợp thứ hai là **request ID bị tái sử dụng với payload khác**, không phải retry cùng yêu cầu. Nên lưu thêm **hash/canonical representation của payload** và kiểm tra bằng một thao tác nguyên tử. Nếu payload khác, trả lỗi **IDEMPOTENCY_KEY_REUSED** thay vì trả một kết quả không đúng với input mới.

Quy tắc chuẩn hóa phải bao gồm tenant, loại tác vụ, SKU, qty và những trường nghiệp vụ quan trọng; không dựa vào thứ tự JSON ngẫu nhiên khi tính hash.

### 9.5. Retention của idempotency record

Nếu xóa record quá sớm, retry đến muộn có thể bị coi là request mới và trừ kho lần nữa. Với Hash nhiều request ID ở một key, **EXPIRE chỉ áp dụng cho toàn bộ key**, không tự xóa một field theo thời gian riêng biệt. Những phương án thường dùng:

- Tạo **key riêng cho mỗi request ID** với TTL theo thời gian retry tối đa; bảo đảm thao tác stock + marker cùng slot nếu dùng script.
- Dùng Hash và quy trình dọn field theo retention, cần một nguồn chứa timestamp/metadata và tránh xóa nhầm record còn cần.
- Lưu idempotency trong database bền vững có unique constraint khi thời gian replay/đối soát dài hoặc có hệ khác Redis.

Chỉ dựa vào TTL vài giây trong khi client/hàng đợi có thể retry sau hàng giờ là thiết kế dễ gây double processing.

### 9.6. Những lỗi idempotency không giải quyết được

Việc lưu request ID trong Redis cùng với thay đổi stock **không** làm transaction của **SQL database**, **cổng thanh toán**, **dịch vụ email** hoặc **bên vận chuyển** trở thành một phần của cùng atomic commit. Nếu side effect nằm ngoài Redis, dùng giao thức như **transactional outbox/inbox**, idempotency key được hệ thống đích công nhận, trạng thái xử lý trung gian và cơ chế đối soát.

## 10. Distributed lock: chỉ dùng khi thao tác dài thực sự cần quyền sở hữu

### 10.1. Thuê khóa có TTL bằng SET NX PX

Nếu muốn chỉ một worker xử lý **một công việc dài** tại một thời điểm, có thể dùng một khóa tạm thời:

~~~text
SET lock:{job-42} <random-unique-token> NX PX 30000
~~~

- **NX**: chỉ tạo khi key chưa tồn tại.
- **PX 30000**: thời gian thuê 30 giây.
- **Token riêng**: nhận diện đúng chủ sở hữu khóa ở thời điểm kiểm tra.
- **Phản hồi OK**: đã lấy khóa tại primary; null/nil: khóa đang tồn tại, chưa lấy được.

Đừng lưu value chỉ là chuỗi cố định **"locked"**. Một worker phải nhận diện được khóa nó đã lấy, để không xóa khóa do người khác lấy sau khi TTL cũ hết hạn.

### 10.2. Giải phóng có kiểm tra token

Ví dụ Lua:

~~~lua
-- KEYS[1]: lock key
-- ARGV[1]: token của worker
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
~~~

Không dùng:

~~~text
GET lockKey            -> so sánh token trong Java
DEL lockKey            -> xóa sau một round trip khác
~~~

vì khóa có thể hết hạn và worker khác có thể nhận khóa **giữa GET và DEL**. Script kết hợp so sánh token và xóa trong một thao tác.

Một số phiên bản Redis mới có các lệnh hỗ trợ xóa có điều kiện; khi triển khai thật, sử dụng cơ chế tương đương đã được kiểm chứng trên **đúng phiên bản server**. Mẫu Lua kiểm tra-token-và-DEL vẫn thể hiện bản chất cần bảo vệ.

### 10.3. Gia hạn lease cũng phải kiểm tra token

Không gia hạn bằng EXPIRE mù trên key lock; nếu key đã chuyển chủ sở hữu, worker cũ có thể gia hạn khóa của worker mới. Logic cần:

~~~lua
local ttl = tonumber(ARGV[2])
if not ttl or ttl < 1 or ttl ~= math.floor(ttl) then
    return redis.error_reply('ERR invalid lease TTL')
end
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('PEXPIRE', KEYS[1], ttl)
end
return 0
~~~

Ngoài kiểm tra token, cần giới hạn thời hạn thuê theo chính sách. Việc gia hạn nên xảy ra khi worker vẫn còn hợp lệ, có health/heartbeat và timeout; đừng để một tiến trình treo vẫn gia hạn vô hạn.

### 10.4. Fencing token: bảo vệ tài nguyên đích khỏi worker cũ

Giả sử worker A lấy khóa, bị pause; khóa hết hạn, worker B lấy khóa và ghi dữ liệu; sau đó A tỉnh dậy cũng ghi. Dù A không còn khóa Redis, **nếu database không kiểm tra quyền ghi**, A vẫn có thể phá dữ liệu của B.

**Fencing token** là một số phiên bản/quyền sở hữu có thứ tự tăng dần; nơi chịu side effect chỉ chấp nhận thao tác có token mới hơn mức đã ghi nhận, và từ chối thao tác thuộc lease cũ.

~~~mermaid
sequenceDiagram
    participant A as Worker A (fence 101)
    participant R as Redis lease
    participant B as Worker B (fence 102)
    participant D as Database/Resource
    A->>R: Nhận lease, fence=101
    Note over A: Dừng lâu vượt TTL
    B->>R: Nhận lease mới, fence=102
    B->>D: Write với fence=102
    D-->>B: Chấp nhận
    A->>D: Write với fence=101
    D-->>A: Từ chối vì token cũ
~~~

**Token ngẫu nhiên để chứng minh quyền xóa lock không phải fencing token có thứ tự.** Fencing cần một nguồn cấp số thứ tự đáng tin cậy và **đích phải kiểm tra token trong cùng transaction với ghi dữ liệu**. Một counter Redis đơn lẻ có thể mất cập nhật sau failover bất đồng bộ, làm token không đơn điệu theo yêu cầu; các hệ thống cần bảo đảm mạnh phải đánh giá nguồn phát token bền vững/đồng thuận phù hợp.

### 10.5. Khi nào không cần lock?

Không nên dùng lock cho:

- INCRBY một counter độc lập.
- SADD một member vào Set.
- ZADD GT để giữ điểm cao nhất.
- Một Lua script ngắn đã kiểm tra đủ điều kiện và cập nhật nguyên tử.

Lock phù hợp hơn khi **công việc cần tài nguyên ngoài Redis** kéo dài nhiều giây và yêu cầu phối hợp worker, nhưng khi đó phải có heartbeat, timeout, retry và bảo vệ side effect bằng fencing/idempotency.

### 10.6. Khóa trên Redis primary không phải cam kết đồng thuận

Redis replication thường bất đồng bộ: nếu master nhận **SET NX** thành công nhưng ghi chưa sang replica, khi failover hai worker có thể ở trạng thái đều tin rằng mình sở hữu lock trong những khoảng thời gian chồng lấp. Không xem một lock đơn node/primary-replica là distributed mutex có bảo đảm linearizability xuyên failover cho nghiệp vụ tối quan trọng.

Các thuật toán nhiều instance độc lập như **Redlock** có những giả định và đánh đổi riêng, không thay thế việc fencing/kiểm soát tài nguyên đích khi cần safety mạnh. Đối với hệ thống đòi hỏi đồng thuận nghiêm ngặt, đánh giá cơ chế consensus/transaction thích hợp thay vì dựa vào TTL lock Redis một cách mặc định.

## 11. Redis Cluster, TTL và failover: những ranh giới không được bỏ qua

### 11.1. Atomicity chỉ có ý nghĩa trong phạm vi server/slot hợp lệ

Một Redis key nằm trên một trong **16.384 hash slot** của Cluster. Với các thao tác multi-key, transaction và script phải thỏa ràng buộc **cùng slot**:

~~~text
stock:{concert-42}:available   -> slot của "concert-42"
idem:{concert-42}:requests    -> cùng slot
stock:{concert-43}:available  -> có thể ở slot khác
~~~

Hash tag trong cặp dấu ngoặc nhọn giúp thiết kế các key cần cập nhật cùng nhau. Không dùng hash tag chung cho mọi tenant hoặc mọi concert chỉ để tránh CROSSSLOT: điều đó gom toàn bộ tải vào một master và không tạo giao dịch nguyên tử trên nhiều master.

Nếu có hai key thuộc các slot khác nhau:

- Lua multi-key và WATCH/MULTI/EXEC trên cả hai key có thể báo **CROSSSLOT** hoặc không được hỗ trợ như mong muốn.
- Không tự chia thành **hai transaction** rồi gọi là một transaction toàn cục.
- Cân nhắc thay đổi mô hình key, hoặc dùng database/giao thức giao dịch phân tán bên ngoài Redis khi cần invariant xuyên shard.

### 11.2. Expiration và eviction có thể phá state machine

Một entity với revision, stock hoặc idempotency marker có thể:

- **Hết TTL** giữa hai lần đọc hoặc trước khi retry.
- **Bị evict** do maxmemory policy, nếu cấu hình cho phép.
- **Được DEL** bởi một worker khác.
- **Được tạo lại** với giá trị trùng trước đó nhưng thuộc thế hệ khác (**ABA**).

Ví dụ **stock=5** có thể là stock của phiên bán hàng cũ, sau đó key mất và được tái tạo thành 5 cho phiên mới. CAS chỉ so sánh giá trị 5 không phân biệt được hai “thế hệ”. Khi điều này ảnh hưởng an toàn, cần thêm **generation/epoch ID** bền vững hơn, hoặc thao tác chỉ được thực hiện trong vòng đời key đã được quản lý.

Nếu Redis đóng vai trò nguồn trạng thái quan trọng, không dùng eviction policy làm mất key tùy ý. Nếu Redis chỉ là cache có thể tái tạo từ database, hệ thống phải phát hiện cache miss và đi lại theo đường đúng, thay vì giả định một key bị mất có nghĩa số dư bằng 0 hoặc chưa từng xử lý request.

### 11.3. Replication và durability không giống serial execution

Redis xử lý các lệnh có thứ tự trên một primary, nhưng replication mặc định thường **bất đồng bộ**. Sau khi client nhận phản hồi thành công, ghi có thể chưa được replica xác nhận hoặc chưa bền vững trên disk tùy cấu hình persistence.

Một số lệnh như **WAIT** có thể đợi số lượng replica xác nhận dữ liệu đã nhận; những tính năng xác nhận AOF (nếu phiên bản hỗ trợ) có thể cải thiện mức đảm bảo lưu bền. Nhưng **chúng không tự biến Redis thành hệ thống đồng thuận mạnh và không làm transaction xuyên Redis–SQL trở nên nguyên tử**. Cần xác định RPO/RTO, replication/persistence và quy trình phục hồi với kịch bản failover thật.

### 11.4. Không ghép Redis transaction với API ngoài rồi gọi là nguyên tử

~~~text
MULTI
DECR inventory
EXEC
HTTP POST /charge-card
~~~

Nếu Redis giảm kho xong nhưng POST thất bại, không có rollback tự động ở Redis. Nếu POST thành công nhưng client timeout và retry, có thể phát sinh phí trùng. Giải pháp là một **state machine** rõ ràng, ví dụ:

1. Ghi trạng thái **PENDING** với request ID tại nguồn transaction chính.
2. Ghi outbox cùng transaction nếu nguồn là database quan hệ.
3. Consumer thực hiện side effect với idempotency key và lưu kết quả.
4. Chuyển trạng thái **CONFIRMED/FAILED** có điều kiện theo phiên bản.
5. Có timeout, reconciliation và tác vụ bù trừ cho trạng thái mắc kẹt.

Redis có thể cung cấp cache, reservation hoặc coordination trong kiến trúc này, nhưng không được xem như thay thế toàn bộ cơ chế giao dịch phân tán và đối soát.

## 12. Java Lettuce: optimistic concurrency control bằng WATCH

### 12.1. Điều kiện chuẩn bị

Ví dụ Java dùng Lettuce trên **Redis lab standalone** tại 127.0.0.1:6379, không có password/TLS. Trong ứng dụng thật cần kết nối bảo mật, pool/config phù hợp, kiểm soát thời gian chờ và dependency Lettuce được khóa phiên bản.

Một transaction Redis được ràng buộc với **connection**: trạng thái WATCH/MULTI/EXEC không phải trạng thái thread-local Java. **Không dùng chung một Redis connection đang trong MULTI cho nhiều request đồng thời**, vì lệnh của request khác có thể bị đưa vào transaction ngoài ý muốn. Với Lettuce, dùng một connection riêng trong phạm vi thao tác hoặc quản lý connection pool có isolation rõ ràng.

### 12.2. Ví dụ trừ tồn kho theo WATCH, có retry giới hạn

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.TransactionResult;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class WatchInventoryDemo {
    private static final String KEY = "lab:conc:java:stock";
    private static final int MAX_ATTEMPTS = 5;

    enum Outcome { RESERVED, OUT_OF_STOCK, BUSY }

    static Outcome reserveOne(RedisClient client) throws InterruptedException {
        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            // Dedicated connection for a single attempt. No request interleaving.
            try (StatefulRedisConnection<String, String> connection =
                         client.connect()) {
                RedisCommands<String, String> redis = connection.sync();
                redis.watch(KEY);

                String raw = redis.get(KEY);
                if (raw == null) {
                    redis.unwatch();
                    throw new IllegalStateException("Stock not initialized");
                }

                long available;
                try {
                    available = Long.parseLong(raw);
                } catch (NumberFormatException ex) {
                    redis.unwatch();
                    throw new IllegalStateException("Invalid stock", ex);
                }
                if (available < 1) {
                    redis.unwatch();
                    return Outcome.OUT_OF_STOCK;
                }

                redis.multi();
                // Queue one atomic decrement; client uses result of EXEC.
                redis.decr(KEY);
                TransactionResult tx = redis.exec();

                // Aborted by WATCH: another operation changed the key.
                if (!tx.wasDiscarded()) {
                    // Check command responses for runtime errors in real code.
                    Long newStock = tx.get(0);
                    if (newStock < 0) {
                        throw new IllegalStateException("Invariant violated");
                    }
                    return Outcome.RESERVED;
                }
            }

            // Simple bounded backoff. Add random jitter under real load.
            Thread.sleep(10L * attempt);
        }
        return Outcome.BUSY;
    }

    public static void main(String[] args) throws InterruptedException {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try {
            try (StatefulRedisConnection<String, String> seed = client.connect()) {
                seed.sync().set(KEY, "2"); // Lab setup only.
            }
            System.out.println(reserveOne(client));
            System.out.println(reserveOne(client));
            System.out.println(reserveOne(client));
        } finally {
            client.shutdown();
        }
    }
}
~~~

Với stock ban đầu bằng 2 và chạy lần lượt ba lời gọi trong demo, kết quả kỳ vọng là **RESERVED, RESERVED, OUT_OF_STOCK**. Nếu chạy nhiều tiến trình cùng lúc, một số lần thử có thể bị WATCH abort và retry; chỉ request quan sát stock đủ mới được phép xếp DECR.

**Các giới hạn quan trọng của demo:**

- Đây là **ví dụ optimistic concurrency** trong Redis, **chưa phải API reservation có idempotency key**. Nếu mất phản hồi sau EXEC, retry request có thể trừ tiếp. Trong production nên dùng mã request và mẫu ở mục 9.
- **Connection timeout tại EXEC** là trạng thái không chắc chắn, không phải WATCH abort có xác nhận. Không được xử lý mọi exception bằng cách retry vô điều kiện.
- Khi **EXEC trả kết quả chứa lỗi runtime**, cần kiểm tra cụ thể từng phản hồi, không xem “không bị discard” là đủ cho mọi transaction đa lệnh.
- Kiểu và overload của API Lettuce có thể khác giữa các major version; đối chiếu JavaDoc đúng phiên bản. Mẫu mã ưu tiên minh họa WATCH và kiểm tra kết quả.
- Tạo/đóng connection trên mỗi attempt làm ví dụ dễ hiểu nhưng có chi phí lớn. Production nên sử dụng connection pool chuyên cho transaction và không chia sẻ kết nối đang có trạng thái transaction giữa request.

### 12.3. Tại sao không đặt synchronized ở một Java instance?

~~~java
public synchronized void updateStock() {
    // GET ... SET ...
}
~~~

**synchronized** chỉ điều phối các thread đi qua cùng một monitor trong **một JVM**. Nếu ứng dụng có nhiều replica/pod hoặc worker khác dùng Redis trực tiếp, chúng không chia sẻ monitor Java. Điều kiện và thao tác trên state Redis nên được bảo vệ tại **đúng ranh giới truy cập Redis** (atomic command, WATCH, Lua) hoặc tại nguồn transaction chính.

### 12.4. Trường hợp nhiều request cạnh tranh cùng hot key

WATCH có thể abort liên tục trên một key rất nóng, nhất là khi mỗi client đọc/validate lâu trước EXEC. Khi đó:

- Rút ngắn thời gian giữa WATCH và EXEC.
- Ưu tiên lệnh nguyên tử hoặc Lua ngắn cho điều kiện có thể xử lý ngay ở Redis.
- Giới hạn retry, thêm backoff/jitter và trả BUSY/HTTP 409/429 theo hợp đồng API.
- Chia dữ liệu thành nhiều key khi có **phạm vi nghiệp vụ độc lập**; tránh chia counter rồi không biết tổng còn đủ hay không.
- Theo dõi **tỷ lệ conflict**, latency, lỗi timeout và phân bố hot key thay vì chỉ tăng số thread.

**Không tăng số retry lên vô hạn** để che giấu contention. Điều đó có thể làm CPU/network và latency tăng mạnh mà không cải thiện throughput thực.

## 13. Thực hành Redis CLI: tái hiện race, sửa bằng WATCH và Lua

**Phạm vi:** Redis standalone lab tại cổng **6379**, chỉ dùng key có tiền tố **lab:conc:**. Cần hai cửa sổ terminal riêng khi mô phỏng xung đột, bởi **WATCH/MULTI là trạng thái theo connection**. Không dùng DEL/SET dữ liệu production và không chạy thử nghiệm tải trên Redis chia sẻ.

### Bước 1 — Thấy lỗi đọc rồi ghi không được bảo vệ

Khởi tạo:

~~~bash
redis-cli -p 6379 SET lab:conc:lab-stock 1
~~~

Tại terminal A:

~~~bash
redis-cli -p 6379 GET lab:conc:lab-stock
~~~

Tại terminal B, trước khi A ghi:

~~~bash
redis-cli -p 6379 GET lab:conc:lab-stock
~~~

Cả hai có thể thấy 1. Nếu cả hai quyết định “được bán một vé” rồi chạy:

~~~bash
redis-cli -p 6379 DECR lab:conc:lab-stock
~~~

hai lần từ A và B, kết quả lần lượt có thể là 0 rồi **-1**. Mỗi lệnh DECR riêng lẻ vẫn nguyên tử; lỗi là **không đưa điều kiện stock ≥ 1 vào cùng thao tác**.

Không thực hiện một giao dịch thanh toán thật hoặc ghi database ngoài trong bước này. Đây là ví dụ cố ý vi phạm invariant trên key lab.

### Bước 2 — Mô phỏng WATCH với hai connection

Đặt lại:

~~~bash
redis-cli -p 6379 SET lab:conc:lab-stock 1
~~~

Mở hai phiên **redis-cli tương tác**, mỗi phiên giữ một kết nối:

~~~text
Terminal A:
    WATCH lab:conc:lab-stock
    GET lab:conc:lab-stock             -> "1"

Terminal B:
    WATCH lab:conc:lab-stock
    GET lab:conc:lab-stock             -> "1"

Terminal A:
    MULTI
    DECR lab:conc:lab-stock            -> QUEUED
    EXEC                              -> [0]

Terminal B:
    MULTI
    DECR lab:conc:lab-stock            -> QUEUED
    EXEC                              -> abort/null
~~~

Kết quả mong đợi là **một request trừ thành công** và một request bị WATCH abort. Terminal B cần **bắt đầu một lần thử mới** (WATCH và GET lại); lúc đó stock=0 nên phải từ chối nghiệp vụ và UNWATCH thay vì tiếp tục DECR.

Không chạy các dòng WATCH và MULTI dưới dạng các lần gọi redis-cli tách rời: mỗi lần khởi chạy redis-cli mới là một connection khác, không giữ trạng thái WATCH của phiên trước.

### Bước 3 — Cùng invariant bằng Lua, không cần nhiều round trip

Đặt lại stock thành 1:

~~~bash
redis-cli -p 6379 SET lab:conc:lab-stock 1
~~~

Trên Redis lab, gọi script ngắn:

~~~bash
redis-cli -p 6379 EVAL "local v=redis.call('GET',KEYS[1]); local n=tonumber(ARGV[1]); if not v or not n or n<1 or n~=math.floor(n) then return redis.error_reply('ERR invalid stock or qty') end; local s=tonumber(v); if not s or s<0 or s~=math.floor(s) then return redis.error_reply('ERR invalid stock') end; if s<n then return 0 end; redis.call('DECRBY',KEYS[1],n); return 1" 1 lab:conc:lab-stock 1
redis-cli -p 6379 EVAL "local v=redis.call('GET',KEYS[1]); local n=tonumber(ARGV[1]); if not v or not n or n<1 or n~=math.floor(n) then return redis.error_reply('ERR invalid stock or qty') end; local s=tonumber(v); if not s or s<0 or s~=math.floor(s) then return redis.error_reply('ERR invalid stock') end; if s<n then return 0 end; redis.call('DECRBY',KEYS[1],n); return 1" 1 lab:conc:lab-stock 1
redis-cli -p 6379 GET lab:conc:lab-stock
~~~

Lần EVAL đầu trả **1**, lần thứ hai trả **0**, stock cuối là **0**. Nếu hai client thực sự chạy đồng thời, chúng vẫn được xử lý lần lượt trên primary; chỉ một lần có thể trừ vé cuối khi mọi writer tuân thủ cùng script.

**Lưu ý:** script lab sử dụng số nhỏ an toàn, key đã khởi tạo là String nguyên hợp lệ, không tính đến idempotency theo request ID và sự cố failover. Những ràng buộc đó cần bổ sung ở hệ thống thật.

### Bước 4 — Thử retry idempotent với hai key cùng slot

Khởi tạo riêng:

~~~bash
redis-cli -p 6379 DEL "lab:conc:{demo}:stock" "lab:conc:{demo}:idem"
redis-cli -p 6379 SET "lab:conc:{demo}:stock" 3
~~~

Script trong một dòng dưới đây là phiên bản rút gọn để thấy hành vi request ID; dữ liệu đầu vào do lab kiểm soát:

~~~bash
redis-cli -p 6379 EVAL "local p=redis.call('HGET',KEYS[2],ARGV[1]); if p then return {2,p} end; local v=redis.call('GET',KEYS[1]); local n=tonumber(ARGV[2]); if not v or not n or n<1 or n~=math.floor(n) then return redis.error_reply('ERR invalid input') end; local s=tonumber(v); if not s or s<0 or s~=math.floor(s) then return redis.error_reply('ERR invalid stock') end; if s<n then redis.call('HSET',KEYS[2],ARGV[1],'DENIED'); return {0,'DENIED'} end; redis.call('DECRBY',KEYS[1],n); redis.call('HSET',KEYS[2],ARGV[1],'OK'); return {1,'OK'}" 2 "lab:conc:{demo}:stock" "lab:conc:{demo}:idem" req-901 2
redis-cli -p 6379 EVAL "local p=redis.call('HGET',KEYS[2],ARGV[1]); if p then return {2,p} end; local v=redis.call('GET',KEYS[1]); local n=tonumber(ARGV[2]); if not v or not n or n<1 or n~=math.floor(n) then return redis.error_reply('ERR invalid input') end; local s=tonumber(v); if not s or s<0 or s~=math.floor(s) then return redis.error_reply('ERR invalid stock') end; if s<n then redis.call('HSET',KEYS[2],ARGV[1],'DENIED'); return {0,'DENIED'} end; redis.call('DECRBY',KEYS[1],n); redis.call('HSET',KEYS[2],ARGV[1],'OK'); return {1,'OK'}" 2 "lab:conc:{demo}:stock" "lab:conc:{demo}:idem" req-901 2
redis-cli -p 6379 GET "lab:conc:{demo}:stock"
redis-cli -p 6379 HGETALL "lab:conc:{demo}:idem"
~~~

Lần đầu **{1, OK}**, lần thứ hai cùng req-901 **{2, OK}**, stock cuối là **1**: request trùng không trừ thêm. Điều này khác với việc chạy DECRBY hai lần.

Để kiểm tra không đủ stock, gọi script trên với một request ID mới và qty=2; trả **{0, DENIED}** và stock giữ 1. Đối với production cần lưu payload hash cùng kết quả, kiểm tra kiểu key, chính sách hết hạn của dedupe và phương án khôi phục sau lỗi; đây mới chỉ là lab minh họa.

### Bước 5 — Kiểm tra khóa bằng SET NX PX và giải phóng an toàn

~~~bash
redis-cli -p 6379 DEL "lab:conc:{demo}:lock"
redis-cli -p 6379 SET "lab:conc:{demo}:lock" token-A NX PX 30000
redis-cli -p 6379 SET "lab:conc:{demo}:lock" token-B NX PX 30000
redis-cli -p 6379 EVAL "if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) end; return 0" 1 "lab:conc:{demo}:lock" token-B
redis-cli -p 6379 GET "lab:conc:{demo}:lock"
redis-cli -p 6379 EVAL "if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) end; return 0" 1 "lab:conc:{demo}:lock" token-A
~~~

Nếu chưa quá 30 giây:

- SET token-A trả OK.
- SET token-B trả null do key đã tồn tại.
- Script giải phóng bằng **token-B** trả 0, không xóa khóa của A.
- GET vẫn thấy token-A.
- Script giải phóng bằng **token-A** trả 1, xóa khóa.

Nếu TTL hết hạn trong lúc thử, kết quả có thể khác; đó cũng là một phần cần hiểu về lease. Token lab cố định chỉ để dễ quan sát; trong production phải dùng token độc nhất khó đoán cho mỗi lần acquire.

### Bước 6 — Dọn đúng dữ liệu lab

~~~bash
redis-cli -p 6379 DEL lab:conc:lab-stock "lab:conc:{demo}:stock" "lab:conc:{demo}:idem" "lab:conc:{demo}:lock"
redis-cli -p 6379 DEL lab:conc:views lab:conc:stats lab:conc:claim:order-42 lab:conc:members lab:conc:user:42 lab:conc:highscore lab:conc:string lab:conc:counter lab:conc:other
redis-cli -p 6379 DEL lab:conc:java:stock
~~~

Chỉ DEL các key thuộc bài lab mà bạn đã tạo. Không dùng FLUSHDB hoặc FLUSHALL để dọn một bài thực hành. Không suy ra các lệnh ví dụ phải chạy thành công trên Redis Cluster nhiều slot hoặc Redis chỉ đọc; cần môi trường thích hợp.

## 14. Kiểm thử cạnh tranh, lỗi sự cố và giám sát

### 14.1. Chỉ test tuần tự là chưa đủ

Một test gọi 10 request đặt vé **lần lượt** không chứng minh hệ thống an toàn khi 10 request **chạy đồng thời**. Nên có những nhóm test:

| Nhóm test | Dữ liệu/thao tác | Invariant cần xác nhận |
| --- | --- | --- |
| Cạnh tranh stock | 100 request, stock ban đầu 10, mỗi request qty=1 | **Tối đa 10 request thành công** và stock không âm |
| Cùng request ID | 20 request đồng thời cùng ID | Tác động trừ kho không vượt quá một lần |
| Khác request ID | 20 request hợp lệ khác ID | Mỗi ID được xử lý độc lập theo giới hạn stock |
| WATCH conflict | Hai client cùng đọc revision rồi ghi | Một commit, client kia abort/retry hoặc có thông báo conflict |
| Payload reuse | Một request ID gắn hai payload khác nhau | Trả lỗi tái sử dụng ID, không dùng kết quả sai |
| Timeout sau EXEC/EVAL | Client không nhận phản hồi nhưng server có thể đã commit | Retry phải kiểm tra request ID, không trừ lần hai |
| Redis key expire | Stock/marker hết hạn giữa thao tác | Không mặc định “key mất = request chưa xử lý” |
| Eviction/failover | Ghi vừa thành công rồi primary chết | Có quy trình đối soát và RPO xác định |
| Lock lease expire | Worker A chậm, B lấy khóa mới | Resource từ chối ghi với fencing token cũ |
| Redis Cluster | Multi-key cùng slot và khác slot | Cùng slot hợp lệ; khác slot bị chặn/được xử lý theo kiến trúc |

Khi triển khai kiểm thử, dùng môi trường lab và tạo **request ID duy nhất** cho những request khác nhau, cùng một request ID cho trường hợp retry. Thu thập cả **kết quả phản hồi HTTP**, **stock cuối**, **số operation ID đã commit** và **log lỗi**; chỉ nhìn số response 200 chưa đủ để biết số side effect.

### 14.2. Ngẫu nhiên hóa interleaving để bắt race

Race có thể xuất hiện khi hai request tình cờ thực thi sát nhau. Để tăng cơ hội quan sát:

1. Cho nhiều worker bắt đầu đồng thời bằng barrier trong chương trình test.
2. Ở phiên bản code cố ý sai, thêm độ trễ giữa GET và SET để phơi bày lost update.
3. Chạy bản WATCH/Lua đúng trên cùng workload và đối chiếu invariant.
4. Thử nhiều giá trị stock ban đầu, qty khác nhau, trường hợp stock=0 và request ID lặp.
5. Kiểm tra cả lúc đang tải cao, lúc Redis bắt đầu timeout và lúc hủy/khởi động lại worker.

Không đặt độ trễ nhân tạo trong script Lua production để “tăng tính an toàn”; script chạy dài sẽ chặn Redis. Kỹ thuật tăng khoảng race chỉ dùng trong test đối với **code phía client**.

### 14.3. Metrics quan trọng

| Metric | Ý nghĩa |
| --- | --- |
| **CAS abort/conflict rate** | Tần suất WATCH bị invalidated; phát hiện hot key hoặc cạnh tranh cao |
| **Transaction/Script latency p50/p95/p99** | Độ trễ và áp lực server khi dùng EXEC/EVAL |
| **Retry count / max-attempt failures** | Ứng dụng mất bao nhiêu công sức vì contention |
| **Idempotency duplicate-hit rate** | Bao nhiêu request ID được gửi lại |
| **Unknown-outcome count** | Timeout ở điểm có thể đã commit, cần đối soát |
| **Failed invariant checks** | Stock âm, revision không hợp lệ hoặc double booking; phải cảnh báo |
| **Lock acquisition failure** | Cạnh tranh lock hoặc TTL không phù hợp |
| **Lock lease age / renewal failure** | Khóa có thể đã hết hạn khi worker còn làm việc |
| **Fencing reject count** | Resource phát hiện writer cũ đang cố ghi |
| **Redis OOM/eviction/reconnect** | Nguy cơ mất trạng thái và lỗi đồng bộ |
| **Replica lag / failover events** | Rủi ro lost update sau sự cố hạ tầng |

Quan sát Redis bằng lệnh:

~~~bash
redis-cli -p 6379 INFO commandstats
redis-cli -p 6379 INFO memory
redis-cli -p 6379 INFO replication
redis-cli -p 6379 SLOWLOG GET 10
redis-cli -p 6379 TYPE lab:conc:lab-stock
redis-cli -p 6379 PTTL "lab:conc:{demo}:lock"
~~~

**SLOWLOG** ghi nhận thời gian xử lý ở server theo cấu hình, không bao gồm toàn bộ thời gian client đợi network hay connection pool. Một ứng dụng cần kết hợp telemetry phía Java, Redis, database đích và hệ thống message để phân biệt contention với lỗi hạ tầng.

### 14.4. Phân loại lỗi cho chính xác

| Tín hiệu | Diễn giải | Hành động thường phù hợp |
| --- | --- | --- |
| **EXEC abort do WATCH** | Dữ liệu WATCH đã thay đổi | Retry bounded với đọc lại trạng thái |
| **Script trả 0 = OUT_OF_STOCK** | Bất biến từ chối một request hợp lệ | Trả kết quả nghiệp vụ, **không** retry mù |
| **Idempotency record tồn tại** | Yêu cầu đã được nhận trước đó | Kiểm tra payload hash, trả kết quả đã ghi |
| **EXEC/EVAL trả Redis error** | Lỗi cú pháp, dữ liệu, OOM hoặc quyền | Điều tra; có thể có side effect trước lỗi runtime |
| **Timeout sau khi gửi ghi** | Không biết đã commit chưa | Trạng thái chưa xác định; kiểm tra marker/nguồn dữ liệu |
| **CROSSSLOT** | Dữ liệu multi-key không cùng slot trong Cluster | Sửa mô hình key hoặc thay đổi kiến trúc |
| **READONLY/MOVED/ASK** | Endpoint/route primary thay đổi | Cluster-aware client và topology refresh phù hợp |
| **Lock token không khớp** | Client không còn sở hữu lease | Không DEL/renew/ghi resource như chủ hợp lệ |
| **TTL key bất ngờ mất** | Expire/evict/xóa key | Fallback nguồn thật, không tự tái sử dụng revision cũ |

Một HTTP endpoint nên phân biệt **409 Conflict** (trạng thái đã đổi hoặc yêu cầu xung đột), **hết tồn kho** (kết quả nghiệp vụ có thể dùng 409/422 theo hợp đồng), **429/503** (busy/unavailable) và **unknown outcome** cần truy vấn trạng thái. Không trả “thành công” chỉ vì Redis nhận được một lệnh; không trả “thất bại chắc chắn” khi chưa biết write đã commit hay chưa.

## 15. Checklist thiết kế và câu hỏi tự kiểm tra

### 15.1. Checklist trước khi đưa vào production

| Câu hỏi | Điều cần được chứng minh |
| --- | --- |
| Bất biến nào phải luôn đúng? | Phát biểu được bằng điều kiện kiểm tra cụ thể và test tự động |
| Có thể giải bằng một lệnh Redis không? | Ưu tiên INCRBY, HINCRBY, SADD, ZADD GT hoặc SET NX đúng ngữ nghĩa |
| Có read-modify-write không? | Phải có WATCH hoặc Lua/Function kiểm tra rồi ghi nguyên tử |
| Nhiều key cùng cập nhật? | Kiểm tra cùng primary/slot và lỗi CROSSSLOT |
| Ghi vào hệ thống ngoài Redis? | Có idempotency, outbox/inbox hoặc transaction/bù trừ tương ứng |
| Request có thể được retry? | Có request ID, kiểm tra payload và retention đủ dài |
| EXEC/EVAL có thể timeout? | Có nhánh **unknown outcome**, không retry ghi mù |
| Key có TTL/eviction? | Có generation/coverage/rebuild; không hiểu key miss là trạng thái hợp lệ một cách ngầm định |
| Có lock tạm thời? | Token riêng khi xóa/gia hạn, TTL hợp lý, cơ chế fencing tại đích nếu cần |
| Phải xử lý failover? | Có RPO/RTO, persistence/replication và kế hoạch đối soát |
| Redis Cluster? | Các key của một transaction/script đáp ứng ràng buộc slot |
| Contention lớn? | Retry budget, jitter/backoff, telemetry và giới hạn in-flight |
| Java client có chia connection? | Không interleave WATCH/MULTI/EXEC giữa các request |
| Có test chạy đồng thời thực? | Kiểm tra kết quả cuối và mọi side effect, không chỉ HTTP status |

### 15.2. Những nhầm lẫn nguy hiểm

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Redis chạy đơn luồng nên GET rồi SET luôn an toàn.” | Chỉ **mỗi lệnh** được xử lý nguyên tử; các request khác có thể chen giữa GET và SET. |
| “DECR nguyên tử nên tồn kho không bao giờ âm.” | DECR có thể làm số âm; muốn stock ≥ 0 cần kiểm tra điều kiện nguyên tử. |
| “MULTI có thể GET rồi IF ngay trong transaction.” | GET trả QUEUED trước EXEC; nhánh điều kiện không chạy như Java trong MULTI. |
| “EXEC lỗi thì rollback toàn bộ.” | Lỗi runtime có thể để những lệnh khác vẫn chạy. |
| “WATCH khóa key cho một client.” | WATCH là kiểm soát lạc quan; không ngăn client khác sửa key. |
| “WATCH theo dõi từng field của Hash.” | WATCH theo dõi **Redis key**. |
| “Lua script lỗi thì rollback các lệnh trước.” | Redis không tự rollback những ghi đã hoàn tất trong script trước lỗi. |
| “Script Redis có thể gọi SQL như một transaction chung.” | Redis Lua/Function không tạo atomic commit với database ngoài Redis. |
| “Timeout nghĩa là Redis chắc chắn không ghi.” | Phản hồi có thể bị mất sau khi ghi đã thành công. |
| “INCR chỉ cần nguyên tử là tự chống retry trùng.” | Cùng request có thể tăng lần thứ hai; cần idempotency. |
| “SET NX PX giải quyết mọi vấn đề phân tán.” | Cần kiểm tra token, lease expiration, failover và bảo vệ resource bằng fencing/idempotency. |
| “Khóa đang nằm ở Redis thì worker cũ không thể ghi SQL.” | Worker cũ vẫn có thể tiếp tục sau khi lease hết hạn nếu DB không kiểm tra quyền. |
| “Hai key khác slot có thể MULTI như một transaction chung.” | Redis Cluster áp dụng ràng buộc slot cho multi-key atomic operations. |
| “WAIT luôn bảo đảm không mất ghi và không split brain.” | Xác nhận replica không tương đương đồng thuận và durability tuyệt đối. |
| “CAS bị abort phải retry vô hạn.” | Retry cần giới hạn và phân biệt conflict với unknown outcome. |

### 15.3. Câu hỏi tự kiểm tra

1. Vì sao hai request **GET stock**, rồi **DECR stock** có thể vi phạm invariant stock ≥ 0 dù DECR nguyên tử?
2. Muốn tăng một counter từ 10 lên 12 với hai request đồng thời, lệnh nào đơn giản hơn GET + SET?
3. Nếu một Hash có **name** và **city** độc lập, vì sao HSET chỉ field cần sửa giảm nguy cơ lost update?
4. **MULTI/EXEC** có tự rollback khi một lệnh runtime trả WRONGTYPE không?
5. **WATCH** khác mutex/lock truyền thống như thế nào? WATCH theo key hay theo field?
6. Hai client WATCH cùng key, cùng đọc stock=1. Client A EXEC trừ thành 0 trước, client B EXEC sẽ ra sao?
7. Một Lua script kiểm tra GET stock rồi DECRBY trong cùng lượt xử lý giúp tránh race nào?
8. Nếu Lua script đã DECRBY thành công rồi HSET idempotency marker bị lỗi, Redis có tự khôi phục stock không?
9. Request **req-901** thành công nhưng client timeout và retry; vì sao một record theo request ID cần tồn tại đủ lâu?
10. Hai request có **cùng ID nhưng qty khác nhau**, ứng dụng nên làm gì?
11. Vì sao **SET lock NX PX** không đủ bảo đảm an toàn cho worker có side effect lâu hơn TTL?
12. Token ngẫu nhiên để kiểm tra chủ khóa và **fencing token tăng dần** khác nhau thế nào?
13. Nếu stock và idempotency Hash được cập nhật bởi một script trong Redis Cluster, chúng cần đáp ứng ràng buộc gì?
14. Vì sao key hết hạn rồi tái tạo có thể gây ABA dù giá trị mới giống cũ?
15. Khác biệt giữa WATCH abort được xác nhận và **network timeout sau EXEC** là gì?
16. Khi nào nên dùng source-of-truth database với outbox thay vì cố bao toàn bộ nghiệp vụ trong Redis transaction?

### 15.4. Gợi ý trả lời

1. Điều kiện kiểm tra không nguyên tử cùng DECR; hai request có thể cùng thấy stock=1.
2. **INCR** hoặc **INCRBY** trên một key.
3. Không gửi snapshot cũ của field không được sửa để ghi đè cập nhật của worker khác.
4. Không; các lệnh khác vẫn có thể thực thi.
5. WATCH không khóa, chỉ khiến EXEC abort nếu key đã thay đổi; theo key.
6. EXEC của B abort, B phải đọc lại và đánh giá lại điều kiện.
7. Chặn check-then-act/TOCTOU giữa GET và DECRBY.
8. Không; cần thiết kế pre-validation, theo dõi lỗi và đối soát.
9. Nếu record mất sớm, retry có thể bị coi là request mới và trừ lại.
10. Từ chối việc tái sử dụng idempotency key với payload khác.
11. Worker cũ có thể tiếp tục sau TTL; resource đích cần idempotency/fencing.
12. Token ngẫu nhiên nhận diện đúng owner của một lease; fencing có thứ tự để resource từ chối owner cũ.
13. Các key phải cùng hash slot; hash tag thích hợp có thể giúp bố trí.
14. CAS chỉ so sánh value không nhận ra thế hệ/key đã thay đổi giữa hai lần.
15. Abort xác nhận transaction chưa chạy; timeout có thể xảy ra sau khi đã commit.
16. Khi phải phối hợp thanh toán, database, API bên ngoài hoặc cần commit/rollback bền vững xuyên hệ thống.

### 15.5. Bài tập thiết kế

Thiết kế API **POST /tickets/reservations** nhận **concertId**, **requestId**, **quantity** và principal của caller. Bất biến: stock không âm; cùng requestId/payload chỉ cấp vé một lần; khác payload cùng requestId bị từ chối; request timeout phải có đường tra cứu trạng thái.

Hãy xác định:

1. Những key Redis và hash tag dùng cho inventory/idempotency nếu thao tác phải nguyên tử trong một Cluster slot.
2. Cách validate quantity và payload trước khi ghi.
3. Kết quả phân biệt **RESERVED**, **OUT_OF_STOCK**, **DUPLICATE**, **INVALID_REQUEST**, **UNKNOWN_OUTCOME**.
4. Thời hạn giữ idempotency marker so với cửa sổ retry thực tế.
5. Cách đối soát khi primary failover hoặc khi booking còn phải ghi SQL/thanh toán bên ngoài.
6. Bộ test 100 request song song khi stock=10, với request ID trùng và khác nhau.

Nếu chỉ có Redis làm dữ liệu phục vụ tạm thời, hãy nêu cách **rebuild** từ database có thẩm quyền. Nếu Redis giữ trạng thái chính, phải nêu cấu hình durability và mức mất dữ liệu có thể chấp nhận; không tuyên bố “an toàn tuyệt đối” chỉ vì Lua trả thành công.

**Kết luận:** Thiết kế Redis an toàn trước yêu cầu đồng thời bắt đầu bằng **bất biến nghiệp vụ** và **ranh giới nguyên tử đúng**. Ưu tiên lệnh có sẵn khi đủ đáp ứng; dùng WATCH/MULTI/EXEC hoặc Lua/Function cho read-modify-write có điều kiện; kết hợp idempotency để chống retry và fencing khi khóa phải bảo vệ tài nguyên dài hạn. Đặc biệt, hãy tách **nguyên tử trên primary**, **bền vững qua failover** và **tính nhất quán với hệ thống bên ngoài** thành ba vấn đề cần giải quyết riêng, đồng thời đo contention, xác nhận kết quả sau timeout và kiểm thử với nhiều worker thực sự.
