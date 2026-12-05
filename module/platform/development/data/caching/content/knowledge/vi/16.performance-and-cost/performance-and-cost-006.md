# Phân biệt gộp lệnh, xử lý song song và tính nguyên tử

## 1. Ba kỹ thuật thường được gộp chung dưới chữ “tối ưu”

Trong module **DATA_CACHING**, chúng ta thiết kế cache để giảm độ trễ và tải lên nguồn dữ liệu, đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng. Khi dùng **Redis**, **Caffeine**, **Spring Cache** hay một tầng cache phân tán, một câu hỏi rất phổ biến là: “Có thể làm nhiều thao tác cùng lúc để nhanh hơn không?”

Câu trả lời phụ thuộc vào **“nhiều thao tác cùng lúc”** có nghĩa gì:

- **Gộp lệnh (batching/pipelining):** giảm số lượt đi–về mạng hoặc giảm overhead khi gửi nhiều thao tác; mục tiêu chính là **hiệu năng**.
- **Xử lý song song (parallelism/concurrency):** cho nhiều công việc độc lập cùng tiến triển; mục tiêu là **thông lượng và thời gian hoàn tất**, trong giới hạn tài nguyên.
- **Tính nguyên tử (atomicity):** một thao tác hoặc nhóm thao tác có hiệu ứng được quan sát như một đơn vị không thể chen vào giữa theo **phạm vi bảo đảm**; mục tiêu là **tính đúng đắn khi cạnh tranh**.

Ba tính chất không suy ra lẫn nhau. Một pipeline Redis gồm 100 lệnh SET có thể nhanh hơn 100 lần chờ phản hồi riêng, nhưng **không phải một transaction gồm 100 lệnh**. Một trăm worker cùng gọi INCR trên Redis có thể tăng mức song song ở phía client; mỗi INCR vẫn có tính nguyên tử riêng trên một key, nhưng **một workflow gồm GET rồi quyết định rồi SET** chưa chắc nguyên tử.

> **Quy tắc nhớ:** *Batching làm bớt lượt chờ; parallelism cho nhiều việc tiến hành; atomicity bảo vệ ranh giới trạng thái.* Chỉ chọn kỹ thuật sau khi xác định mục tiêu là giảm RTT, tăng throughput hay giữ bất biến nghiệp vụ.

Bài thuộc chương **Hiệu năng và chi phí** sẽ phân tích mô hình chi phí, lời gọi Redis và Spring Data Redis, rủi ro trong Redis Cluster, đồng thời chỉ ra cách kiểm thử để không đổi tính đúng đắn lấy những con số benchmark đẹp.

## 2. Bảng phân biệt nhanh và một ví dụ phản trực giác

| Cơ chế | Đơn vị tối ưu hoặc bảo vệ | Lợi ích thường có | Điều **không** tự được bảo đảm |
| --- | --- | --- | --- |
| **Batching ở ứng dụng** | Gom nhiều item thành lô | Giảm overhead gọi hàm, serialize hoặc query theo lô | Bất biến toàn lô |
| **Redis pipelining** | Nhiều lệnh gửi mà không chờ từng reply | Giảm round trip, tăng hiệu quả mạng | Lệnh không bị client khác chen vào giữa |
| **Redis MGET/MSET** | Một lệnh nhiều key (khi được hỗ trợ) | Giảm overhead; lệnh thực thi như một đơn vị ở server | Giao dịch với database hoặc key ở các slot khác |
| **Parallelism** | Nhiều request/connection/worker | Tận dụng I/O overlap, nhiều CPU/node | Thứ tự hoàn tất cố định hay tránh race |
| **Một lệnh Redis nguyên tử** | Ví dụ INCR, SET NX | Bảo vệ hiệu ứng riêng của lệnh trên Redis | Chuỗi GET → sửa ứng dụng → SET |
| **MULTI/EXEC hoặc Lua** | Nhóm lệnh/logic tại Redis theo semantics tương ứng | Không cho lệnh client khác chen vào giữa nhóm đang thực thi trên một server | Rollback mọi lỗi, durability tuyệt đối hay atomic với DB |
| **Transaction ở nguồn chuẩn** | Bất biến nghiệp vụ thuộc transaction đó | Kiểm tra và ghi theo bảo đảm của DB | Đồng thời cập nhật Redis, Caffeine, CDN nguyên tử |

**Phản ví dụ:** dùng pipeline gửi:

~~~redis
GET inventory:42
SET inventory:42 0
~~~

Việc gộp hai lệnh để giảm round trip không có nghĩa client đã đọc được giá trị rồi dùng nó để tạo một SET phụ thuộc. Nếu logic cần quyết định SET dựa trên kết quả GET, pipeline đơn giản không thể xử lý phụ thuộc ở giữa mà không chờ phản hồi hoặc chuyển logic sang một primitive có điều kiện/transaction/script phù hợp.

Ngay cả khi hai lệnh được gửi liên tiếp trong cùng một pipeline, **không nên giả định** chúng tạo ra một atomic read-modify-write.

## 3. Vẽ ba timeline để thấy khác biệt

### A. Gửi tuần tự: nhiều round trip

~~~mermaid
sequenceDiagram
    participant A as Client
    participant R as Redis
    A->>R: SET k1 v1
    R-->>A: OK
    A->>R: SET k2 v2
    R-->>A: OK
    A->>R: SET k3 v3
    R-->>A: OK
~~~

Client chờ phản hồi lệnh trước rồi mới gửi lệnh sau. Nếu mạng có RTT cao và mỗi lệnh rất rẻ, phần lớn thời gian nằm ở việc chờ.

### B. Pipelining: gửi trước, nhận reply sau

~~~mermaid
sequenceDiagram
    participant A as Client
    participant R as Redis
    A->>R: SET k1 v1
    A->>R: SET k2 v2
    A->>R: SET k3 v3
    R-->>A: OK của k1
    R-->>A: OK của k2
    R-->>A: OK của k3
    Note over A,R: Bớt RTT, không phải transaction
~~~

Các reply vẫn phải được đọc và ghép đúng với lệnh theo giao thức/connection. Redis có thể nhận lệnh từ nhiều kết nối; **không có cam kết** rằng toàn bộ các lệnh trong pipeline sẽ được thực thi như một khối không thể chen vào giữa đối với mọi client.

### C. MULTI/EXEC: nhóm thao tác tại Redis

~~~mermaid
sequenceDiagram
    participant A as Client
    participant R as Redis
    participant B as Client khác
    A->>R: MULTI
    A->>R: SET k1 v1
    R-->>A: QUEUED
    A->>R: SET k2 v2
    R-->>A: QUEUED
    A->>R: EXEC
    Note over R: Redis chạy các lệnh đã queue trong EXEC liên tiếp
    R-->>A: Danh sách kết quả
    B->>R: GET k1
    R-->>B: v1
~~~

Hình chỉ minh họa một lịch chạy hợp lệ, không khẳng định B buộc phải đợi tới cuối EXEC trước khi gửi lệnh. Điểm bảo đảm là **khi EXEC thực thi các lệnh đã được queue, lệnh từ client khác không xen vào giữa chúng trên Redis server**. Việc rollback trên lỗi runtime và cập nhật database ngoài Redis là vấn đề khác.

## 4. Gộp lệnh có ít nhất ba ý nghĩa khác nhau

Từ **batch** thường bị dùng để chỉ mọi thứ “nhiều item”, dẫn tới thiết kế sai.

**Gom dữ liệu ở tầng nghiệp vụ.** Thay vì gọi `findProduct(id)` 100 lần, có thể gọi `findProducts(ids)` một lần. Nếu repository thực hiện một truy vấn `WHERE id IN (...)`, nguồn có thể giảm parse/round trip, nhưng kết quả có thể thiếu ID, có thứ tự khác và cần giới hạn kích thước danh sách.

**Một lệnh Redis nhiều key.** `MGET k1 k2 k3` gom nhiều lần đọc vào một lệnh Redis. `MSET k1 v1 k2 v2` gom nhiều lần ghi. Trong Redis Cluster, các lệnh nhiều key đòi hỏi key thuộc cùng slot theo khả năng của lệnh/client; **không** mặc định có một atomic batch nhiều slot.

**Pipelining nhiều lệnh.** Client gửi `SET k1`, `EXPIRE k1`, `SET k2`... mà không chờ phản hồi của từng lệnh. Nó giảm overhead mạng nhưng **không gộp chúng thành một lệnh có tính nguyên tử**.

| Tình huống | Công cụ có thể cân nhắc | Điều cần kiểm tra |
| --- | --- | --- |
| Đọc 100 key gần nhau trên một Redis node | `MGET` hoặc pipeline GET | Key slot, payload, giới hạn batch |
| Ghi 10.000 entry có TTL khác nhau | Pipeline nhiều `SET ... EX` | Kết quả từng lệnh, retry và memory |
| Thay đổi hai trường phải nhất quán cùng nhau | Transaction/script hoặc một cấu trúc atomic | Phạm vi server/slot, lỗi, xung đột |
| Tính toán 100 biểu đồ độc lập | Batching query và/hoặc worker pool | CPU/DB concurrency và tail latency |
| Cập nhật quota có điều kiện | Atomic command/transaction ở nguồn thẩm quyền | Không chỉ pipeline GET/SET |
| Làm nóng dataset lớn | Batch + rate limit + coordination | Không để nhiều worker nạp trùng |

### Vì sao MSET khác pipeline SET?

Trên một Redis server, `MSET` là **một lệnh** và các key trong lệnh có hiệu ứng nguyên tử theo semantics Redis. Một pipeline gồm các lệnh SET **không** nhận bảo đảm “tất cả key cùng xuất hiện một lúc” chỉ vì chúng được gửi gần nhau.

Tuy nhiên, `MSET` **không cung cấp TTL riêng từng key trong cùng lệnh**. Nếu cần TTL khác nhau, có thể dùng `SET key value EX seconds` theo pipeline, hoặc script/transaction khi thực sự cần tính nguyên tử trong phạm vi hỗ trợ. Không coi sự thuận tiện của MSET là lý do bỏ yêu cầu expiration.

## 5. Mô hình chi phí RTT: tại sao pipelining thường tăng throughput?

Giả sử RTT giữa ứng dụng và Redis là **3 ms**, mỗi thao tác Redis tốn khoảng **0,1 ms** xử lý server ở tải thấp. Đây là **số liệu giả định** để minh họa, không phải benchmark.

Với **100 lệnh** gửi tuần tự và chờ từng reply, thời gian đơn giản hóa:

\[
T_{\mathrm{sequential}}\approx 100(3+0.1)=310\ \mathrm{ms}.
\]

Nếu gửi cùng 100 lệnh qua một pipeline, bỏ qua giới hạn băng thông, buffering, queue và chi phí decode:

\[
T_{\mathrm{pipeline}}\approx 3+100(0.1)=13\ \mathrm{ms}.
\]

Tăng tốc lý tưởng xấp xỉ \(310/13\approx23{,}8\) lần đối với **thời gian hoàn tất một lô**, không có nghĩa Redis server xử lý từng lệnh nhanh hơn 23,8 lần. Máy chủ vẫn phải làm tổng công việc của 100 lệnh. Khi Redis CPU, network throughput hoặc output buffers trở thành nút thắt, lợi ích giảm.

| Cấu hình giả định | RTT phải chờ theo lô | Tổng server work | Thời gian đơn giản hóa |
| --- | ---: | ---: | ---: |
| 100 lệnh tuần tự | 100 lần | 10 ms | ~310 ms |
| 2 pipeline × 50 lệnh, chạy lần lượt | 2 lần | 10 ms | ~16 ms |
| 1 pipeline × 100 lệnh | 1 lần | 10 ms | ~13 ms |

**Cẩn trọng:** server có thể nhận/trả gói theo streaming, client có thể giới hạn in-flight, và các lệnh không nhất thiết có thời gian bằng nhau. Các giá trị ở bảng chỉ giúp hiểu tỷ trọng RTT và xác định chỗ cần đo.

### Batch lớn không phải lúc nào tốt hơn

Pipeline 100.000 lệnh có thể:

- Tăng dung lượng buffer ở phía client và Redis trong lúc reply chưa được đọc.
- Làm tăng kích thước response/list kết quả, áp lực memory và GC.
- Kéo dài thời gian phát hiện lỗi từng item; một số lệnh thành công trước khi client biết lệnh khác thất bại.
- Chiếm bandwidth và kéo p99 của những request tương tác khác.
- Trở nên khó retry hoặc bị timeout khi chưa biết chính xác bao nhiêu lệnh đã áp dụng.

Chọn kích thước batch theo **byte, số command, thời gian xử lý, lượng reply và SLO**, không chỉ “càng nhiều càng tốt”.

## 6. Parallelism: cùng tiến triển không có nghĩa cùng kết thúc

**Parallelism** trong ứng dụng có thể là nhiều luồng, nhiều request bất đồng bộ, nhiều connection hoặc nhiều worker xử lý shard độc lập. Với công việc I/O-bound, concurrency giúp một tác vụ làm việc trong lúc tác vụ khác đang chờ mạng. Với CPU-bound, cần CPU core/worker phù hợp; tạo quá nhiều thread không tạo thêm CPU.

~~~mermaid
flowchart LR
    Q["100 request độc lập"] --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> W3["Worker 3"]
    Q --> W4["Worker 4"]
    W1 --> R["Redis hoặc DB"]
    W2 --> R
    W3 --> R
    W4 --> R
    R --> O["100 kết quả; thứ tự hoàn tất có thể khác"]
~~~

Điểm khác pipelining:

| Tiêu chí | Pipelining trên một connection | Nhiều worker/connection song song |
| --- | --- | --- |
| Chính yếu | Bớt chờ reply theo round trip | Tăng công việc in-flight/overlap |
| Thứ tự | Reply tương ứng thứ tự lệnh trên connection | Hoàn tất có thể đảo thứ tự |
| Số connection | Có thể chỉ cần một | Thường nhiều connection hoặc task |
| Giới hạn | Output buffer, network, server work | Thread/connection pool, tài nguyên nguồn |
| Rủi ro | Lô quá lớn, khó xác định partial success | Quá tải, tranh chấp, deadlock, retry storm |
| Atomicity | Không tự có | Không tự có |

Redis có thể xử lý việc phục vụ các lệnh command theo semantics tuần tự tại server, dù những phiên bản Redis có thể dùng thêm I/O threads cho phần mạng. **Nhiều client đồng thời không có nghĩa một lệnh đơn lẻ được chia công việc tính toán để chạy nhanh hơn**, và nhiều lệnh gửi song song vẫn phải đi qua giới hạn CPU/network/node phù hợp.

### Vì sao tăng worker có thể làm tổng thể chậm đi?

Khi số worker tăng quá năng lực Redis hoặc DB:

- Hàng đợi tại server và client tăng; request chờ connection lâu hơn.
- CPU tăng do context switching, serialize, callback và garbage collection.
- Cùng key nóng bị tranh chấp nhiều hơn; lock retry tạo tải phụ.
- Timeout và retry đồng loạt làm đỉnh QPS còn lớn hơn.
- Batch từ nhiều worker cùng lúc có thể gây áp lực băng thông và memory.

Vì vậy **concurrency là một ngân sách**, không phải một cài đặt luôn tăng đến khi CPU đạt 100%.

## 7. Khác biệt giữa concurrency, parallelism và atomicity

Trong thảo luận, “xử lý song song” đôi khi được dùng cho cả **concurrency** (nhiều công việc có thể tiến triển xen kẽ) lẫn **parallelism** (thực sự chạy đồng thời trên nhiều tài nguyên). Với Redis/cache:

- Hai request đến cùng lúc là **concurrent** dù Redis xử lý các lệnh liên tiếp tại một điểm thực thi.
- Hai CPU worker xử lý hai bộ dữ liệu độc lập thật sự cùng lúc là **parallel**.
- Một thao tác `INCR counter` có hiệu ứng nguyên tử trong Redis theo semantics lệnh của nó, bất kể có bao nhiêu client đồng thời gọi.
- Một chuỗi `GET counter → cộng 1 trong Java → SET counter` **không nguyên tử**, dù chạy tuần tự bên trong **một request**.

**Race lost update**:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant R as Redis
    A->>R: GET counter
    R-->>A: 10
    B->>R: GET counter
    R-->>B: 10
    A->>R: SET counter 11
    B->>R: SET counter 11
    Note over R: Hai request tăng, kết quả 11 thay vì 12
~~~

Thay bằng hai lệnh `INCR counter`, Redis có thể đưa giá trị từ 10 lên 12 mà không mất một lần tăng trong điều kiện hai lệnh được chấp nhận, thực thi thành công trên cùng key. **INCR là atomic primitive**, không cần GET trước ở Java.

Không nên nói “Redis thread-safe nên đoạn GET/SET an toàn”: sự an toàn của **từng lệnh** không kéo dài qua **hai lần trao đổi mạng**.

## 8. Atomicity phải có phạm vi cụ thể

| Ranh giới | Ví dụ | Bảo đảm có thể yêu cầu | Giới hạn |
| --- | --- | --- | --- |
| Một lệnh Redis | `INCR`, `SET NX`, `MSET` cùng slot | Tác động không bị lệnh khác xen vào giữa thao tác đó | Không nguyên tử với DB, API ngoài |
| Redis MULTI/EXEC | Nhiều lệnh đã queue rồi EXEC | Các lệnh EXEC chạy liền nhau ở Redis | Không rollback hiệu ứng của lệnh thành công khi một lệnh khác lỗi runtime |
| Redis Lua/Function | Logic đọc, kiểm tra và ghi trên server | Chạy như một thao tác nguyên tử tương đối với lệnh khác theo semantics server | Script dài làm block; không tạo transaction DB |
| DB transaction | `UPDATE ... WHERE`, ràng buộc/giao dịch | Bất biến trong ranh giới DB theo isolation | Không tự đồng bộ cache/CDN |
| Caffeine atomic loader | `cache.get(key, loader)` | Phối hợp miss/load theo key trong một cache instance | Không phải distributed single-flight |
| Distributed lease | Lock theo key/shard với TTL | Giới hạn owner trong điều kiện lease còn hiệu lực | Worker cũ vẫn có thể tiếp tục khi lease hết hạn |

**Atomic không đồng nghĩa durable.** Một nhóm lệnh có thể có tính nguyên tử đối với observer nhưng vẫn cần thiết kế lưu bền, phục hồi sau crash, Redis replication/failover và xác nhận client đã nhận được kết quả hay chưa.

**Atomic cũng không tự đồng nghĩa “all-or-nothing trên mọi kiểu lỗi”.** Ví dụ các lệnh trong Redis MULTI/EXEC không có rollback kiểu transaction SQL cho từng runtime error; còn thao tác với database, queue và Redis không thuộc cùng một transaction nếu không có giao thức phối hợp riêng.

## 9. MULTI/EXEC: tránh interleaving nhưng không giống giao dịch SQL

Một ví dụ cập nhật hai key Redis trên cùng server/slot:

~~~redis
MULTI
SET product:{t7:42}:price 120000
SET product:{t7:42}:version 8
EXEC
~~~

Sau `MULTI`, các lệnh được queue, rồi Redis thực thi trong `EXEC` mà không cho lệnh client khác xen vào giữa trong nhóm thực thi đó. Trong Redis Cluster, các key của transaction phải nằm trên slot được hỗ trợ; ví dụ dùng cùng hash tag `{t7:42}` để collocate hai key.

Nhưng cần phân biệt các loại lỗi:

1. **Lỗi lúc queue:** một số lỗi ở giai đoạn đưa lệnh vào transaction khiến EXEC từ chối thực thi transaction theo quy tắc Redis.
2. **Lỗi khi EXEC đang chạy:** một lệnh có thể thất bại do kiểu dữ liệu hoặc điều kiện runtime, trong khi những lệnh khác **vẫn thực thi**; Redis không tự rollback toàn bộ thay đổi đã chạy.
3. **Lỗi giao tiếp:** client timeout trước khi nhận reply EXEC không chứng minh lệnh chưa chạy; retry mù có thể tạo side effect trùng.

### MULTI/EXEC không đủ cho kiểm tra–sửa phụ thuộc kết quả vừa đọc

Một GET được queue trong MULTI không gửi giá trị về cho Java **trước** EXEC để Java quyết định enqueue lệnh kế tiếp dựa vào giá trị đó. Nếu yêu cầu “chỉ cập nhật nếu version vẫn bằng 7”, dùng một **primitive có điều kiện**, **WATCH**, hoặc **Lua** theo semantics phù hợp.

### WATCH: optimistic concurrency trước EXEC

~~~text
WATCH product:{t7:42}:version
GET product:{t7:42}:version       -> 7
# Ứng dụng xác minh giá trị phù hợp.
MULTI
SET product:{t7:42}:price 120000
SET product:{t7:42}:version 8
EXEC
# Nếu watched key bị thay đổi theo cơ chế WATCH trước EXEC:
# transaction bị từ chối/abort, ứng dụng phải đánh giá lại.
~~~

Cần xử lý abort/retry có giới hạn và không trộn logic giữa connection khi WATCH/MULTI. WATCH chỉ theo dõi các key được đăng ký, không tự tạo ràng buộc với một cập nhật ở DB hay API ngoài. Nếu bất biến có nhiều key, phải xác định **toàn bộ tập trạng thái cần kiểm tra**.

## 10. Lua: atomic read–check–write nhưng không miễn phí

Khi logic cần kiểm tra rồi ghi tại Redis như một đơn vị, **Lua script** có thể phù hợp hơn gửi GET và SET từ ứng dụng:

~~~lua
-- KEYS[1]: key quota dùng chung một Redis slot
-- ARGV[1]: số lượt muốn tiêu thụ; ARGV[2]: giới hạn
local requested = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
if not requested or requested <= 0 or not limit then
    return redis.error_reply("invalid arguments")
end
local used = tonumber(redis.call("GET", KEYS[1]) or "0")
if used + requested > limit then
    return 0
end
redis.call("SET", KEYS[1], used + requested)
return 1
~~~

Với một key quota mà **Redis đang là nguồn có thẩm quyền cho giá trị đó** theo thiết kế được phê duyệt, script gộp thao tác đọc–kiểm tra–ghi để client khác không thể chen vào giữa. Nhưng nếu giá trị này chỉ là cache của quota thực lưu tại DB, script **không** khiến Redis trở thành nguồn quyết định đúng của quota DB.

Cần quản lý thêm:

- **TTL của quota window:** nếu phải reset theo kỳ, script phải xử lý tạo kỳ/expire nhất quán. Đoạn code trên chưa xử lý expiration.
- **Idempotency:** sau timeout, retry cùng một consume có thể trừ hai lần nếu không có idempotency key/đối soát.
- **Giới hạn thời gian:** script chạy dài làm Redis khó phục vụ lệnh khác; không đưa truy vấn/loop lớn vào Lua.
- **Cluster hash slot:** script truy cập nhiều key phải tuân thủ cùng slot và hợp đồng Redis Cluster; không dùng key động ngoài tập KEYS được khai báo.
- **Phiên bản/script deployment:** cần quản lý code, lỗi, đầu vào và test như thành phần production.

Lua/Redis Functions có thể giảm round trip **và** cung cấp tính nguyên tử ở server trong cùng phạm vi, nhưng điều đó không có nghĩa mọi batching đều là script, hay script sẽ tự tăng throughput khi Redis đã CPU-bound.

## 11. Redis Cluster: tính nguyên tử nhiều key đổi lấy collocation

Redis Cluster ánh xạ key vào **16.384 hash slot**. Một số lệnh nhiều key, transaction hoặc script phải thao tác các key ở cùng slot. Ví dụ:

~~~redis
MGET product:{t7:42}:price product:{t7:42}:version
MSET product:{t7:42}:price 120000 product:{t7:42}:version 8
~~~

Hai key có cùng hash tag `{t7:42}`, nên cùng slot. Nhưng:

~~~redis
MGET product:{t7:42}:price product:{t7:43}:price
~~~

hai tag khác nhau có thể nằm khác slot và không đáp ứng điều kiện multi-key của cluster; có thể nhận `CROSSSLOT` hoặc client phải phân tách thành các request riêng. Khi client tự chia `MGET` thành nhiều lệnh theo slot, **không còn một atomic snapshot chung** trên các slot.

### Không gom cả tenant vào một slot chỉ vì muốn dùng MGET

~~~text
product:{tenant:t7}:1
product:{tenant:t7}:2
product:{tenant:t7}:3
...
~~~

Các key có cùng tag `{tenant:t7}` sẽ bị đặt cùng slot. Với tenant lớn, điều đó có thể gây **hot slot** dù các master khác còn rảnh. Một slot nóng không thể được Redis tự tách để cho hai master cùng phục vụ một key.

Quyết định key scheme cần cân bằng:

- Những key nào thật sự phải có **multi-key atomicity**?
- Có thể nhóm chúng theo **một đối tượng hoặc nhóm bất biến nhỏ nhất** thay vì toàn tenant không?
- Nếu đọc nhiều entity độc lập, liệu **pipeline/batch theo slot** đủ để giảm network mà không cần collocate?
- Khi đổi key format, có cần **version namespace, dual-read, invalidation và migration** không?

**Atomicity nhiều key và phân bố tải có đánh đổi.** Không nên “sửa CROSSSLOT” bằng một hash tag toàn cục để đổi lấy một nút nghẽn vật lý.

## 12. Spring Data Redis: ví dụ pipeline và giới hạn thực tế

Một ví dụ minh họa Spring Boot dùng `RedisTemplate<String,String>` và `RedisCallback`. Giả sử key/value đã được biểu diễn thành UTF-8 và mỗi entry cần TTL 120 giây:

~~~java
Map<String, String> batch = Map.of(
        "product:v3:t7:42", "view-42",
        "product:v3:t7:43", "view-43");

List<Object> results = redisTemplate.executePipelined(
        (RedisCallback<Object>) connection -> {
            for (var entry : batch.entrySet()) {
                byte[] key = entry.getKey().getBytes(StandardCharsets.UTF_8);
                byte[] value = entry.getValue().getBytes(StandardCharsets.UTF_8);
                connection.stringCommands().setEx(key, 120, value);
            }
            return null; // Callback pipeline không trả result trực tiếp.
        });
~~~

Cấu hình ứng dụng thực cần **serializer/key prefix** phù hợp với đường đọc và cần xử lý đúng kết quả deserialization của `executePipelined`. Đây là ví dụ về *gửi nhiều lệnh một lượt*, không mô tả transaction. Một số API có chữ `multi` hoặc `pipeline` trong tên nhưng semantics khác nhau; cần xác minh provider/driver đang dùng.

**Các điểm quan trọng:**

1. Kết quả từng command vẫn cần được kiểm tra; đừng mặc định toàn bộ lô thành công vì method không ném exception.
2. Lệnh SET EX áp TTL cho từng key; thay bằng MSET có thể làm mất chính sách TTL nếu không xử lý riêng.
3. Nếu Redis Cluster, phải xét mapping slot, cách driver định tuyến pipeline và lỗi khi multi-key không cùng slot.
4. Gửi lô lớn cần giới hạn **số command/byte**, thời gian flush và số reply giữ trong bộ nhớ.
5. Timeout ở client có thể khiến trạng thái **partial/unknown**; retry dùng key/value idempotent hoặc version/conditional publish thay vì side effect tùy tiện.

### Đường đọc nhiều key bằng multiGet

~~~java
List<String> keys = List.of(
        "product:{t7:catalog}:42",
        "product:{t7:catalog}:43");

List<String> views = redisTemplate.opsForValue().multiGet(keys);
// Mỗi vị trí có thể null khi key vắng mặt;
// thứ tự kết quả tương ứng các key theo hợp đồng API.
~~~

Ví dụ dùng cùng hash tag để một lệnh nhiều key có thể hợp lệ trong cluster, **không phải khuyến nghị collocate toàn bộ catalog vào một slot**. Với dữ liệu nhiều tenant và nhiều key phân tán, cân nhắc chia lô theo slot hoặc API từng key, so sánh chi phí và yêu cầu nhất quán.

## 13. Caffeine: atomic loading không đồng nghĩa bulk loading hay xử lý song song

Một cache local **Caffeine** có thể thread-safe ở mức API, nhưng cách sử dụng quyết định có bị nhiều lần load nguồn trùng hay không.

~~~java
// Các thao tác riêng rẽ, hai thread cùng MISS có thể cùng load.
ProductView value = cache.getIfPresent(key);
if (value == null) {
    value = repository.load(key);
    cache.put(key, value);
}
~~~

~~~java
// Trong một cache instance, lấy/nạp theo key có tính nguyên tử phù hợp.
ProductView value = cache.get(key, repository::load);
~~~

`cache.get(key, loader)` phối hợp việc tính giá trị theo key trong cùng cache instance; nó không đảm bảo nạp một lần trên mọi JVM và không biến DB load với Redis SET thành một transaction.

**Bulk loading** lại là vấn đề khác: nếu cần nhiều key, `getAll` hoặc LoadingCache với bulk loader phù hợp có thể gom công việc nguồn thành một lần truy vấn lô. Cần hiểu các semantics cụ thể khi key thiếu, loader ném exception và cách populate cache. Không nên coi `getAll` tự động tương đương với một transaction chứa toàn bộ key.

Với **AsyncLoadingCache**, nhiều task bất đồng bộ có thể đang hoạt động; nó không làm mọi task chạy đồng thời vô hạn, và các caller có thể cùng chờ một future cho cùng key theo hợp đồng API. Vẫn cần executor/connection-pool và giới hạn in-flight.

**Spring Cache `@Cacheable(sync = true)`** cũng không tự cung cấp batching hay distributed atomicity. Nó yêu cầu provider hỗ trợ phối hợp nạp theo key khi phù hợp. Cần kiểm tra semantics của cache manager thay vì suy từ tên annotation.

## 14. Database và Redis không tự cùng chung một ranh giới nguyên tử

Giả sử dịch vụ tạo đơn thực hiện:

~~~text
1. UPDATE database tồn kho: available = available - 1
2. SET cache:inventory:42 = newValue
3. Gửi event OrderConfirmed
~~~

Dù bước 2 là lệnh SET atomic và bước 3 được pipelined với các lệnh Redis khác, **ba bước không trở thành một transaction phân tán**. DB có thể commit rồi Redis timeout, hoặc Redis SET thành công nhưng gửi event thất bại.

Với quyết định quan trọng, đặt điều kiện và ghi trong **nguồn có thẩm quyền**:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE tenant_id = :tenantId
  AND sku = :sku
  AND available >= :quantity;
~~~

Kiểm tra số dòng cập nhật, transaction boundary và quy tắc idempotency tại service sở hữu. Sau commit, invalidation/refresh cache có thể thực hiện qua sự kiện/outbox thích hợp; lỗi cache không được cho phép bán vượt tồn kho.

| Mục tiêu | Cơ chế nên dùng | Không dùng để thay thế |
| --- | --- | --- |
| Chấp nhận giữ hàng khi còn đủ | Conditional UPDATE/transaction tại nguồn | Pipeline GET/SET Redis |
| Giảm RTT khi SET 10.000 cache entry | Redis pipelining theo batch | Một global transaction Redis |
| Tính thống nhất một nhóm metadata Redis | MULTI/EXEC hoặc script cùng slot | Transaction DB có bảo đảm xuyên Redis |
| Không phát event mất sau commit DB | Transactional outbox hoặc cơ chế bền phù hợp | MSET hay `@CachePut` |
| Tránh ghi cache cũ sau invalidation | Version/generation, conditional publish | Chỉ tăng số worker song song |
| Giảm duplicate load ở một JVM | Caffeine atomic loader | Redis distributed lock cho mọi thứ |

**Đọc đúng nguồn vẫn chưa đủ** nếu SELECT và UPDATE tách rời trong cạnh tranh (TOCTOU). Hãy bảo vệ **toàn bộ quyết định và hành động** trong ranh giới được định nghĩa.

## 15. Pipelining và parallelism khi cache stampede xảy ra

Một key nóng vừa hết hạn; có 200 request cùng muốn tải giá trị. Ba thao tác nhìn bề ngoài đều “tăng tốc” nhưng tác dụng khác nhau:

1. **Pipeline 200 GET Redis:** giảm round trip của 200 lệnh từ một client có dữ liệu cần đọc, nhưng khi cả 200 đều miss, không tự gom **200 lượt truy vấn DB** sau đó.
2. **200 worker song song:** có thể làm source QPS tăng vọt, khiến database connection pool bão hòa và p99 xấu đi.
3. **Single-flight/lock theo key:** các request cùng key dùng chung kết quả một loader theo phạm vi phối hợp; đây là cơ chế thực sự giảm **duplicate source load**.

~~~mermaid
flowchart TD
    R["200 caller cùng hỏi key K"] --> M{"Cache MISS"}
    M -->|"Không phối hợp"| P["200 loader DB đồng thời"]
    P --> F["DB/QPS/connection pool tăng"]
    M -->|"Single-flight theo K"| L["Một loader đang chạy trong phạm vi phối hợp"]
    L --> W["Caller còn lại chờ có giới hạn"]
    L --> C["Cache SET K theo TTL/version"]
    C --> W
~~~

Ở Caffeine, phạm vi single-flight là một cache instance. Với nhiều instance Spring Boot cùng miss Redis, có thể cần **distributed load coordination** nếu số liệu chứng minh là cần. Nếu dùng Redis lease, phải có token-safe release, timeout, backoff và cơ chế chống stale writer khi lease hết hạn. Không biến lock key thành hot slot bằng retry `SET NX` liên tục.

**TTL jitter** giúp rải thời điểm hết hạn của nhiều key; nó không thay thế single-flight trên một key nóng. Pipelining có thể giúp làm nóng nhiều key, nhưng bản thân việc nạp nhanh hơn có thể tạo **đợt hết hạn đồng loạt** sau một TTL cố định.

## 16. Mô hình ngân sách tài nguyên và quy mô batch

Một pipeline phù hợp phải cân đối thời gian, memory, mạng và độ mới:

| Biến | Ký hiệu | Ảnh hưởng |
| --- | --- | --- |
| Số lệnh/lô | \(B\) | B lớn giảm RTT tương đối, tăng buffer/recovery cost |
| Kích thước trung bình command+reply | \(S\) | \(B\times S\) xấp xỉ payload cần xử lý mỗi lô |
| RTT network | \(R\) | Phần được amortize khi pipeline |
| Công việc server mỗi command | \(c\) | Không mất đi chỉ vì pipeline |
| Số lô đồng thời | \(P\) | Có thể tăng tải server và độ trễ do queue |
| Tốc độ đến | \(\lambda\) | Nếu vượt năng lực xử lý, queue/timeout tăng |
| Thời gian phản hồi trung bình | \(W\) | Liên quan số việc đang chờ/in-flight |

Một mô hình một lô rất đơn giản:

\[
T_{\mathrm{batch}}\approx R+B\,c+T_{\mathrm{serialize}}+
T_{\mathrm{networkBytes}}+T_{\mathrm{queue}}.
\]

Nếu payload mỗi command trung bình **4 KiB** (tính cả reply) và pipeline gồm **2.000 command**, payload trao đổi có thể đã khoảng **8 MiB** theo phép nhân lý tưởng, chưa kể overhead bộ đệm/metadata. Không có một giá trị B tối ưu chung cho tất cả hệ thống.

### Little's Law và nguy cơ “song song” quá mức

Với một hệ thống ổn định, quan hệ trung bình:

\[
L=\lambda W
\]

trong đó \(L\) là số request trung bình đang trong hệ thống, \(\lambda\) là throughput hoàn tất/request rate và \(W\) là thời gian trung bình. Nếu tăng concurrency khi server đã bão hòa, \(W\) tăng, \(L\) tăng nhưng throughput không tăng tương ứng.

Đây không phải công thức chọn trực tiếp thread-pool size; cần đo queue, connection utilization và latency distribution để chọn giới hạn phù hợp. Đừng dùng hàng nghìn worker chỉ vì pipeline có thể gửi hàng nghìn command.

## 17. Xử lý lỗi và kết quả không rõ khi gửi lô

| Tình huống | Gộp lệnh/pipeline | Parallelism | Atomic operation |
| --- | --- | --- | --- |
| Redis command báo lỗi kiểu dữ liệu | Một vài reply lỗi, lệnh khác có thể thành công | Worker độc lập có thể thất bại riêng | Phụ thuộc primitive; MULTI không rollback mọi runtime error |
| Client timeout giữa chừng | Không chắc phần nào đã tới server nếu không nhận đủ reply | Nhiều task có trạng thái chưa rõ | Atomic ở server không bảo đảm client biết kết quả |
| Redis failover | Batch có thể cần xử lý lại | Nhiều task cùng retry gây bão tải | Bảo đảm durability/replication tùy cấu hình, không suy từ atomic |
| Một key không tồn tại | MGET có thể chứa null từng vị trí | Nhiều loader có thể cùng hỏi nguồn | Negative cache phải phân biệt MISS/NOT_FOUND |
| Command không idempotent | Retry INCR có thể đếm hai lần | Task chạy lại tạo side effect trùng | Atomic mỗi lần không bảo đảm exactly-once |
| Lô quá lớn | Output buffer/memory/latency tăng | Tương tác bị đẩy ra sau | Transaction/script dài có thể block node |
| Nguồn đổi giữa hai lệnh | Pipeline có thể thấy hai phiên bản ở hai mốc | Các worker lấy snapshot khác nhau | Cần atomic read/check/write hoặc version theo hợp đồng |

### Tại sao retry SET thường an toàn hơn retry INCR?

`SET key value` cùng key/value là một thao tác **idempotent về trạng thái cuối của chính key đó** trong tình huống không có cập nhật cạnh tranh; nhưng khi nguồn/phiên bản đã đổi, retry SET cũ vẫn có thể **ghi đè v2 bằng v1**. Vì vậy trong hệ thống có concurrent writes, hãy dùng version hoặc conditional publish.

`INCR counter` không idempotent: sau timeout, gửi lại có thể tăng thêm lần nữa. Nếu đó là một lượt tiêu thụ quota hoặc giao dịch có hậu quả, phải có **idempotency key** và ràng buộc atomic phù hợp.

Không đánh đồng “lệnh atomic” với “retry an toàn”.

## 18. Thiết kế đo benchmark: phải tách throughput, latency và tính đúng đắn

Một benchmark nên so ít nhất bốn cấu hình:

- **A — Sequential:** mỗi request chờ phản hồi từng Redis command.
- **B — Pipelined:** cùng command và dữ liệu, gửi theo lô B phù hợp.
- **C — Parallel:** nhiều worker/connection không pipeline hoặc cùng mức pipeline xác định.
- **D — Atomic logic:** primitive/transaction/script cần thiết để giữ bất biến, với cùng workload nghiệp vụ.

Không so thời gian một pipeline 100 lệnh với thời gian một GET đơn lẻ rồi kết luận pipeline nhanh hơn “mỗi thao tác”. Đơn vị đo cần rõ: **item/s, batch/s, request latency, end-to-end completion time hoặc cost/request**.

### Ma trận workload

| Chiều | Các giá trị nên thử | Vì sao |
| --- | --- | --- |
| Số item/lô | 1, 10, 100, 1.000, 5.000 | Tìm điểm lợi ích pipeline bão hòa |
| Số worker đồng thời | 1, 2, 4, 8, 16... | Tìm queueing/cạnh tranh |
| Key distribution | Uniform, Zipfian/hot key | Hotspot và lock contention |
| Value size | 100 B, 4 KiB, 64 KiB | Network/serialization/GC |
| Cache hit rate | Cao, thấp, negative misses | Đường nguồn ảnh hưởng khác nhau |
| RTT | Cùng máy, cùng AZ, khác vùng | Pipelining nhạy với round trip |
| Failure | Timeout, network drop, Redis failover | Kiểm tra partial/unknown result |
| Consistency | Ghi đồng thời, invalidation | Bắt race và stale publish |

Đo **Redis CPU, memory, commands/s, network, output buffers, p95/p99 server latency, client queue, connection pool** và các chỉ số từ DB. Ở API, đo **p50/p95/p99 end-to-end, error rate, source QPS, stale-read rate, duplicate effect**.

Không tăng lượng request liên tục rồi chỉ lấy trung bình khi hệ thống đã quá tải; latency quan sát trong tình huống queue và timeout cần được báo rõ, tránh chỉ tính những request thành công nhanh mà loại bỏ thất bại.

## 19. Bài kiểm thử đồng thời: chứng minh ba tính chất độc lập

### A. Pipelining làm nhanh hơn nhưng không nguyên tử

1. Dùng hai client A và B cùng truy cập Redis ở workload có lệnh đọc/ghi đan xen.
2. A gửi một pipeline gồm nhiều SET vào các key độc lập, không dùng MULTI/EXEC.
3. B liên tục quan sát trạng thái nhiều key.
4. Tìm một lịch chạy mà B thấy kết quả **một phần** của pipeline; dùng hooks/proxy hoặc mô phỏng khi cần kiểm soát.
5. Chạy lại bằng primitive/transaction phù hợp cùng slot nếu yêu cầu là quan sát nhất quán.

### B. Song song gây lost update

1. Khởi tạo counter bằng 0.
2. Cho 100 worker cùng `GET → +1 → SET` với barrier để tăng xác suất race.
3. Ghi nhận giá trị cuối có thể **nhỏ hơn 100**.
4. Thay mỗi workflow bằng một lệnh `INCR`; xác minh kết quả bằng 100 nếu tất cả lệnh thành công đúng một lần, không có tác động khác.
5. Mô phỏng timeout/duplicate retry để hiểu vì sao **INCR atomic nhưng không exactly-once**.

### C. MULTI/EXEC và runtime error

1. Queue hai lệnh trong transaction: một lệnh hợp lệ, một lệnh có thể báo lỗi runtime.
2. Thực thi EXEC rồi quan sát kết quả từng lệnh.
3. Kiểm tra thay đổi từ lệnh thành công vẫn có thể tồn tại; không tự động rollback như một số transaction DB.
4. Viết lại logic để xác minh điều kiện trước hoặc dùng primitive phù hợp; vẫn kiểm thử race với client khác.

### D. Lua và contention

1. Chạy script cập nhật có điều kiện trên cùng key với nhiều client.
2. Quan sát các điều kiện được kiểm tra **tại Redis** thay vì tách GET/SET qua client.
3. Tạo script có khối lượng làm việc lớn trong môi trường test; đo ảnh hưởng lên request khác và p99.
4. Đặt ngân sách thời gian/script complexity, không coi script là miễn phí.

### E. Cluster và CROSSSLOT

1. Tạo các key ở nhiều hash slot.
2. Thử một lệnh multi-key có yêu cầu cùng slot; xác nhận phản hồi/lỗi phù hợp.
3. So với key có hash tag nhóm nhỏ cùng slot.
4. Đo phân bố tải khi dùng một hash tag toàn tenant để thấy nguy cơ hot slot.
5. Thử pipeline các lệnh theo slot trong client; không coi toàn bộ lệnh là một transaction.

### F. Batch failure và retry

1. Gửi 1.000 SET theo pipeline, mô phỏng mất connection sau một phần lệnh.
2. Quan sát trạng thái thực tế của một số key và reply có thể thiếu.
3. Retry bằng key/phiên bản idempotent rồi xác minh trạng thái cuối.
4. Đổi một số command thành INCR để minh họa rủi ro side effect trùng khi retry.
5. Giới hạn số worker retry cùng lúc; tránh retry storm.

Các bài test phải kiểm tra **trạng thái nguồn và cache, kết quả cho caller, thứ tự quan sát và số lần side effect**, không chỉ thời gian chạy.

## 20. Case study: làm mới 50.000 sản phẩm qua Redis Cluster

Một hệ thống có **8 Spring Boot instance**, Redis Cluster, Caffeine L1 trong mỗi JVM và nguồn dữ liệu sản phẩm. Mỗi lần triển khai, hệ thống cần nạp 50.000 product view trong 60 giây mà không làm nguồn chuẩn bị dồn tải.

**Thiết kế ban đầu:**

~~~text
for product in allProducts:
    redis.SET(productKey, productValue)
    redis.EXPIRE(productKey, 300)
~~~

Mỗi sản phẩm cần hai lệnh Redis (SET và EXPIRE), chờ tuần tự, chưa có điều phối giữa tám instance. Nếu tiến trình chết sau SET nhưng trước EXPIRE, có thể tạo **entry không TTL**. Lưu ý đây là vấn đề **tính nguyên tử giữa SET và EXPIRE**, không chỉ hiệu năng mạng.

**Thiết kế cải thiện theo từng lớp:**

1. **Đổi primitive:** dùng `SET key value EX 300` để giá trị và TTL được ghi **trong một lệnh Redis**, tránh cửa sổ SET thành công nhưng EXPIRE thất bại.
2. **Gộp lệnh có giới hạn:** pipeline nhóm khoảng 200–500 SET theo lô, đo network, memory và p99. Không suy từ pipeline rằng toàn bộ 50.000 entry được công bố nguyên tử.
3. **Không nhân nguồn theo instance:** một job hoặc các shard có lease/idempotent checkpoint được điều phối, thay vì tám JVM tự đọc cùng dataset.
4. **Song song có ngân sách:** giới hạn tối đa vài shard active, dùng rate limiter cho nguồn. Chia lô theo key/slot hoặc source partition thích hợp.
5. **Tính nhất quán dataset:** ghi vào namespace theo **generation**, xác minh đủ key, source snapshot/version; chỉ đổi `active-generation` sau khi READY bằng conditional publish nguyên tử theo semantics nơi nhận.
6. **Bảo vệ stale writer:** worker từ generation cũ không được công bố đè phiên bản mới dù lease đã hết hạn; version/fencing phải được kiểm tra lúc publish.
7. **Caffeine L1:** chỉ giữ hot subset tại mỗi JVM, không bắt tám instance nạp lại toàn bộ 50.000 key vào heap.
8. **Quan sát:** đo source QPS, Redis command/s, batch completion, p99, memory, retry/partial writes, stale reads và tính đầy đủ tại publish.

~~~mermaid
flowchart LR
    S["Job scheduler"] --> W["Worker pool có giới hạn"]
    W --> D[("Nguồn sản phẩm có phiên bản")]
    W --> P["Pipelined SET EX theo lô"]
    P --> R[("Redis staging generation V")]
    R --> C["Verifier: completeness và TTL"]
    C --> A["Atomic conditional publish pointer"]
    A --> U["Reader dùng generation READY"]
~~~

**Điểm cần rạch ròi:** pipeline giúp ghi 50.000 entry nhanh hơn; worker pool giúp xử lý các shard độc lập; một lệnh SET EX giữ value và TTL cùng nhau; conditional publish bảo vệ **bước chuyển trạng thái active**. Không kỹ thuật nào một mình giải quyết đầy đủ bài toán.

## 21. Ma trận quyết định trước khi tối ưu

| Câu hỏi thiết kế | Cơ chế khởi đầu | Kiểm tra lại |
| --- | --- | --- |
| Nhiều command nhỏ bị chi phối bởi RTT? | Pipelining có giới hạn | Buffer, p99, partial failure |
| Đọc nhiều key độc lập? | MGET nếu hợp lệ, hoặc batch/pipeline theo slot | Thứ tự, key vắng mặt, crossslot |
| Nhiều công việc độc lập có thể overlap? | Worker pool/async với concurrency budget | Queue, CPU, pool và nguồn |
| Một key bị race read–modify–write? | Atomic primitive như INCR, Lua/WATCH | Retry, data type và semantics |
| Nhóm metadata Redis cần cập nhật cùng nhau? | MULTI/EXEC hoặc Lua cùng slot | Runtime error, failover, durability |
| Nhiều key ở các slot khác nhau? | Đặt lại ranh giới atomic hoặc thay mô hình dữ liệu | Đừng giả định atomic cross-slot |
| Workflow liên quan Redis và DB? | Giữ bất biến tại nguồn, outbox/điều phối nếu cần | Không có transaction tự động xuyên hai hệ thống |
| Loader cùng key bị stampede? | Caffeine single-flight local, phối hợp phân tán khi cần | Không dùng pipeline làm khóa |
| Warm-up nhiều key cần nhanh và đúng version? | Batch + bounded workers + generation/publish | Hoàn tất, TTL, stale writer |
| Redis/DB quá tải khi tăng worker? | Rate limit, giảm concurrency, batching hợp lý | Throughput, latency và failure |

### Checklist trước khi triển khai

- **Đơn vị đo:** giảm RTT, tăng items/s hay bảo đảm một bất biến?
- **Đường phụ thuộc:** lệnh sau có cần kết quả lệnh trước không? Nếu có, pipeline thuần không đủ.
- **Ranh giới dữ liệu:** cùng key, cùng hash slot, cùng DB transaction hay nhiều hệ thống?
- **Kích thước:** batch theo command/byte, số worker active và memory budget là bao nhiêu?
- **Lỗi:** nếu một phần lô thành công nhưng client timeout, trạng thái được xác định/đối soát thế nào?
- **Retry:** lệnh có idempotent không; có idempotency key và version tránh stale write không?
- **Tính đúng đắn:** atomic ở server có bảo vệ đúng bất biến nghiệp vụ không?
- **Độ mới:** TTL, eviction, invalidation và read replica ảnh hưởng kết quả thế nào?
- **Chi phí:** có thực sự giảm source QPS/p99 hay chỉ chuyển tải sang Redis/network?
- **Kiểm thử:** đã cố tình tạo interleaving và lỗi chưa, không chỉ đo lúc mọi thứ khỏe?

## 22. Câu hỏi tự kiểm tra và bài tập

1. Vì sao pipeline 100 lệnh SET có thể nhanh hơn gửi tuần tự nhưng không bảo đảm 100 key xuất hiện nguyên tử?
2. So sánh `MGET`, pipeline GET và nhiều worker chạy GET song song về round trip, phạm vi kết quả và thứ tự.
3. Tại sao `MSET` trên một server khác với pipeline nhiều SET khi client khác quan sát trạng thái?
4. Khi chạy Redis Cluster, điều kiện nào ảnh hưởng `MGET` hoặc MULTI/EXEC nhiều key? Tại sao không nên ép cả tenant vào một hash tag?
5. Ví dụ RTT 3 ms, server 0,1 ms/command, 100 command: hãy ước lượng thời gian tuần tự và một pipeline, rồi giải thích các giới hạn mô hình.
6. Hai client cùng GET counter=10 rồi SET 11. Phần nào thread-safe/atomic và phần nào bị lost update?
7. Tại sao nhiều worker cùng gọi `INCR` có thể giữ đúng tổng số lần tăng đã thực thi, nhưng retry sau timeout vẫn có thể tăng trùng?
8. `MULTI/EXEC` có rollback hiệu ứng của lệnh thành công khi một lệnh khác lỗi runtime không?
9. Nếu cần GET version rồi chỉ SET khi version vẫn đúng, `WATCH` hoặc Lua giải quyết vấn đề gì?
10. Tại sao Lua có thể vừa giảm RTT vừa giữ logic atomic, nhưng vẫn có nguy cơ tăng p99?
11. `@Cacheable(sync = true)` có tạo batching hoặc distributed atomicity trên mọi JVM không?
12. Với batch 2.000 command, reply trung bình 4 KiB, cần cân nhắc memory và network thế nào?
13. Nếu pipeline SET mất reply giữa chừng, đâu là dữ liệu cần xác minh trước khi retry?
14. Hãy thiết kế cách nạp 50.000 key với TTL, chia shard, version/generation và công bố READY; chỉ rõ thao tác nào có tính nguyên tử.

## 23. Kết luận: chọn đúng công cụ theo mục tiêu được đo

**Gộp lệnh** giúp giảm round trip và overhead, đặc biệt khi nhiều lệnh nhỏ bị network RTT chi phối. **Xử lý song song** giúp nhiều công việc độc lập cùng tiến triển, nhưng phải giới hạn concurrency theo năng lực Redis, database và network. **Tính nguyên tử** bảo vệ thao tác hoặc bất biến trong một ranh giới đã được xác định; nó không phát sinh chỉ vì lệnh được gửi cùng lô hay cùng lúc.

Trong **DATA_CACHING**, hãy kết hợp các công cụ có chủ đích: Caffeine atomic loader chống nạp trùng trong JVM, Redis pipelining/MGET cho batch phù hợp, `SET EX` hay script/MULTI/WATCH khi cần giữ trạng thái, và Spring Cache/Spring Data Redis theo đúng semantics thực tế. Khi nghiệp vụ có hậu quả cao, giữ bất biến tại nguồn có thẩm quyền, không dựa vào pipeline hoặc Redis cache như một transaction với database.

**Tối ưu đúng là giảm độ trễ và chi phí vận hành mà vẫn chứng minh được điều gì nguyên tử, điều gì chỉ chạy nhanh hơn, kết quả nào có thể chưa rõ khi lỗi và hệ thống giữ được độ mới, dung lượng cùng tính đúng đắn ra sao.**
