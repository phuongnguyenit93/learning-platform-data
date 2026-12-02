# Đọc replica, READONLY và đánh đổi nhất quán trong Redis Cluster

> **Chương:** Redis Cluster  
> **Dịch vụ:** `DATABASE_ENGINE_KEY_VALUE_REDIS`  
> **Trọng tâm:** Đọc dữ liệu từ replica bằng `READONLY`, trở lại định tuyến mặc định bằng `READWRITE`, quan hệ hash slot–primary–replica, xử lý `MOVED`/`ASK`, nhân bản bất đồng bộ, stale read, read-after-write, lag/failover, chiến lược Java Jedis và vận hành production.  
> **Ngữ cảnh:** Redis là hệ thống khóa–giá trị trong bộ nhớ với các kiểu String, Hash, Set, Sorted Set, Streams, TTL và persistence; Redis Cluster phân vùng dữ liệu và nhân bản để tăng khả dụng. Bài này giải thích **đổi thông lượng đọc lấy độ mới dữ liệu**, không nhầm Replica Read với một giao thức nhất quán mạnh.

Một hệ thống thương mại điện tử dùng Redis Cluster để lưu giá sản phẩm, cache catalog và số lượng hàng. Khi traffic tăng, thay vì gửi toàn bộ `GET` tới primary, ứng dụng cân nhắc đọc từ replica để chia tải. Redis Cluster hỗ trợ điều đó bằng lệnh **`READONLY` trên connection nối trực tiếp tới replica**. Nhưng ngay sau khi primary `SET price 250` trả thành công, replica có thể vẫn giữ giá `200` trong một khoảng ngắn do **replication bất đồng bộ**. Như vậy lựa chọn “đọc nhanh hơn” có thể khiến API trả dữ liệu cũ.

```mermaid
sequenceDiagram
    participant A as Java client A
    participant P as Primary cho slot
    participant R as Replica của primary
    participant B as Java client B
    A->>R: READONLY (trên chính connection này)
    R-->>A: OK
    A->>R: GET product:{101}:price
    R-->>A: "200"
    B->>P: SET product:{101}:price "250"
    P-->>B: OK
    Note over P,R: Replication async chưa bắt kịp
    A->>R: GET product:{101}:price
    R-->>A: "200" (stale)
    P-->>R: Replication update
    A->>R: GET product:{101}:price
    R-->>A: "250"
```

Redis replica read **không tự đồng bộ** chỉ vì client gửi `READONLY`. Lệnh đó báo cho Redis Cluster rằng client **chấp nhận dữ liệu có thể cũ** và muốn đọc trên replica phù hợp. Không có giao kèo rằng replica luôn mới ngang primary, và cũng không có giới hạn tuyệt đối “chậm tối đa N milliseconds” trong mọi sự cố.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích kiến trúc hash slots, primary, replica và mục đích mở rộng đọc.
2. Phân biệt `READONLY`/`READWRITE` với `replica-read-only`.
3. Hiểu `READONLY` là trạng thái **theo connection**, không phải bật vĩnh viễn cho toàn cluster.
4. Xác định replica nào phục vụ một key dựa trên slot và primary tương ứng.
5. Biết khi nào replica trả dữ liệu và khi nào trả `MOVED`.
6. Phân biệt `MOVED` (địa chỉ chủ sở hữu slot thay đổi) và `ASK` (di chuyển tạm trong resharding).
7. Phân tích stale reads, read-your-writes và các dạng consistency không được bảo đảm.
8. Hiểu `WAIT`/`WAITAOF` có thể giảm rủi ro nhưng không làm replica reads trở thành strong consistency.
9. Thiết kế lựa chọn primary-only, replica-preferred hoặc replica-only theo yêu cầu nghiệp vụ.
10. Đánh giá độ trễ, read scaling, CPU/network, replica lag và failover.
11. Cấu hình Java Jedis kết nối Cluster, phân biệt hỗ trợ `READONLY` với routing thực sự.
12. Theo dõi `CLUSTER SHARDS`, `CLUSTER SLOTS`, `INFO replication`, `ROLE` và event topology.
13. Tổ chức thực hành an toàn bằng Redis Cluster riêng, không chủ động phá hạ tầng dùng chung.
14. Xác định điểm không phù hợp: quyền truy cập, số dư, thanh toán, thay đổi tồn kho cần read-after-write mạnh.

## 2. Redis Cluster phân vùng khóa bằng 16.384 hash slots

Redis Cluster không phân phát mỗi key tùy tiện cho mọi node. Key được ánh xạ thành một trong **16.384 hash slots**, số từ `0` tới `16383`, thông qua CRC16 và quy tắc hash tag.

```text
slot(key) = CRC16(hash-input) mod 16384
```

Trong đó hash-input thông thường là toàn bộ key; nếu có hash tag hợp lệ trong dấu `{...}`, Redis dùng nội dung bên trong tag.

```text
product:{101}:price
product:{101}:stock
product:{101}:name

Cùng hash tag {101} -> cùng slot.
```

Một Redis Cluster ví dụ:

```mermaid
flowchart LR
    C["Cluster-aware client"] --> P1["Primary P1: slots 0–5460"]
    C --> P2["Primary P2: slots 5461–10922"]
    C --> P3["Primary P3: slots 10923–16383"]
    P1 -->|"Replication async"| R1["Replica R1"]
    P2 -->|"Replication async"| R2["Replica R2"]
    P3 -->|"Replication async"| R3["Replica R3"]
```

Mỗi replica đi theo một **primary** và giữ bản sao của các key thuộc những slot mà primary ấy chịu trách nhiệm. Việc có replica của P1 không có nghĩa replica đó có cả key nằm ở P2 hoặc P3.

### 2.1. Vì sao muốn scale read?

Giả sử P1 chịu 50.000 GET/giây cùng các thao tác write cho một nhóm slots. Nếu workload chủ yếu là đọc và chấp nhận eventual consistency, một phần request có thể gửi tới R1.

Lợi ích tiềm năng:
- Giảm QPS đọc và CPU xử lý trên P1.
- Phân tán network egress của các lệnh đọc.
- Tăng tổng năng lực phục vụ read-heavy workload.
- Cho phép dành primary cho hot writes và các đọc cần mới nhất.

Giới hạn:
- Mỗi replica dùng thêm RAM tương đương phần dữ liệu được copy và tạo thêm replication traffic.
- Replica vẫn phải áp dụng write stream, xử lý TTL/eviction và có thể thực hiện persistence.
- Đọc replica có thể stale hoặc fail trong resharding/failover.
- Không có bằng chứng rằng cứ thêm replica thì **linear scale vô hạn**; có bottleneck nguồn, network, client pools hoặc hot keys.

## 3. Mặc định replica Redis Cluster xử lý GET như thế nào?

Khi một client gửi một lệnh key-based tới replica Redis Cluster, **mặc định replica thường trả về redirect tới primary nắm hash slot**, ngay cả với lệnh đọc.

Ví dụ mô hình:

```text
Client -> Replica R1: GET product:{101}:price
R1 -> Client: -MOVED <slot> <primary-address>
Client -> Primary P1: GET product:{101}:price
P1 -> Client: "250"
```

Điều này giúp client theo đường định tuyến **có thẩm quyền** mà không âm thầm đọc replica cũ khi chưa lựa chọn rõ tính nhất quán.

Redis Cluster **không làm proxy tự động mọi lệnh qua node khác**. Một node trả redirect để **client** kết nối node phù hợp. Cluster-aware client có thể tự xử lý việc này, còn client thô phải xử lý reply.

### 3.1. redis-cli -c có thể che redirect

`redis-cli -c` bật chế độ tự theo `MOVED`/`ASK`. Vì thế khi người học truy cập cổng replica qua CLI chế độ cluster, kết quả `GET` có thể đến từ **primary khác** mà người học không nhận ra.

Khi thí nghiệm `READONLY`, nên dùng một **connection trực tiếp không bật `-c`** tới đúng replica. Ghi lại cổng/node phục vụ request, để phân biệt “replica tự trả giá trị” với “CLI tự đi theo redirect đến primary”.

## 4. READONLY: bật đọc replica cho một connection

Cú pháp:

```redis
READONLY
```

`READONLY` có từ Redis Open Source 3.0, dùng cho **Redis Cluster replica**. Khi gửi lệnh này qua connection đang nối tới replica, client tuyên bố sẵn sàng đọc dữ liệu **có thể cũ** thay vì luôn được redirect về primary.

```redis
READONLY
GET product:{101}:price
HGET product:{101}:metadata category
TTL product:{101}:price
```

Ví dụ trên **chỉ hoạt động tại replica đúng nhóm slot của các key**. Nếu replica không phục vụ slot được yêu cầu, Redis vẫn redirect. `READONLY` không cho replica khả năng đọc keys thuộc bất kỳ shard nào khác.

### 4.1. READONLY không tự sửa topology

Một lần `READONLY`:
- Không biến replica thành primary.
- Không chuyển dữ liệu từ primary sang replica ngay lập tức.
- Không tạo snapshot nhất quán của nhiều key.
- Không tăng tốc đồng bộ replication stream.
- Không tự chọn replica tốt nhất theo lag/QPS.
- Không chuyển chế độ của **các connection khác** trong pool.

Nó chỉ thay **cách một connection được phép phục vụ lệnh đọc từ replica phù hợp**.

### 4.2. READONLY là trạng thái trên connection

```text
Connection A -> replica R1: READONLY -> GET key có thể trả ngay tại R1
Connection B -> replica R1: GET key    -> hành vi mặc định, có thể MOVED
```

Một kết nối mới sau reconnect **không tự kế thừa** trạng thái READONLY từ connection cũ. Khi dùng pool, một connection có thể giữ mode READONLY sau khi trả về pool cho request khác; phần mềm phải quản lý trạng thái và loại lệnh định tuyến rõ ràng.

### 4.3. Phản hồi

Nếu lệnh được hỗ trợ và thực thi thành công:

```text
OK
```

`OK` xác nhận connection chuyển sang chế độ read-only routing; **không xác nhận replica đã bắt kịp primary** và cũng không mang dữ liệu mới nhất.

## 5. READWRITE: trở về định tuyến mặc định

Cú pháp:

```redis
READWRITE
```

`READWRITE` xóa trạng thái READONLY ở **connection đang gọi** để trả lại hành vi Redis Cluster mặc định: replica sẽ redirect các lệnh key-based về primary chịu trách nhiệm khi cần.

Ví dụ:

```redis
READONLY
GET product:{101}:price
READWRITE
GET product:{101}:price
```

Sau `READWRITE`, lần `GET` tới replica có thể nhận `MOVED` về primary, theo hành vi mặc định.

### 5.1. READWRITE không biến replica thành node cho phép ghi

Một nhầm lẫn nguy hiểm: “`READWRITE` trên replica nghĩa là tôi có thể `SET` trực tiếp ở replica”. **Sai.**

- `READWRITE` chỉ đặt lại flag định tuyến connection.
- Redis replica thông thường chạy với `replica-read-only yes` và không là authority cho hash slot.
- Write phải đến đúng **primary hiện hành** qua cluster-aware routing.
- Đừng tắt `replica-read-only` để cố biến một replica thành primary. Ghi local lên replica ngoài quy trình HA có thể mất khi resync.

### 5.2. READONLY không phải lệnh bảo mật thay ACL

Mặc dù tên là READONLY, đây không phải “tài khoản chỉ được phép GET” áp cho mọi node. Nó là một **connection mode** của Redis Cluster. Quyền thật của tài khoản cần thiết lập Redis ACL, key patterns và bảo vệ mạng/TLS.

Nếu client gửi write đến một primary phù hợp với ACL, không có lý do để cho rằng chỉ vì từng gửi `READONLY` trên một replica mà tài khoản đó đã bị cấm ghi toàn hệ thống.

## 6. Ba loại “read-only” phải phân biệt

| Khái niệm | Nằm ở đâu? | Mục đích | Có bảo đảm dữ liệu mới nhất? |
| --- | --- | --- | --- |
| `READONLY` | Flag **connection** ở Redis Cluster | Cho phép lệnh đọc dùng replica thích hợp | Không |
| `READWRITE` | Flag **connection** ở Redis Cluster | Đặt lại redirect mặc định | Không tự bảo đảm |
| `replica-read-only yes` | Cấu hình **server replica** | Ngăn client ghi lên replica trong replication | Không |
| Redis ACL read permissions | Quyền **identity/user** | Cấm lệnh ghi/truy cập key ngoài phạm vi | Không |
| `EVAL_RO`/`FCALL_RO` | Contract **lệnh/script** | Cấm script sửa dữ liệu | Không |
| Ứng dụng read-only endpoint | Semantics tầng business API | Không thực hiện mutation nghiệp vụ | Tùy chính sách định tuyến |

**Chú ý:** một user ACL chỉ-đọc có thể gọi `READONLY` nhưng vẫn bị giới hạn key/command theo ACL. Một client được phép ghi mà dùng `READONLY` cũng không có nghĩa “hết quyền ghi”.

## 7. Chọn đúng replica theo hash slot

Mỗi key ánh xạ sang một slot; slot có một primary có thẩm quyền, và các replica đi theo primary đó.

Các lệnh hỗ trợ quan sát topology:

```redis
CLUSTER KEYSLOT product:{101}:price
CLUSTER SHARDS
CLUSTER SLOTS
CLUSTER NODES
```

- `CLUSTER KEYSLOT`: tính hash slot của key.
- `CLUSTER SHARDS` (Redis 7.0+): mô tả phân nhóm slot, primary, replicas và trạng thái node, dành cho client discovery.
- `CLUSTER SLOTS`: cung cấp ánh xạ slot–nodes, có cả primary/replica; phiên bản mới khuyến nghị `CLUSTER SHARDS` khi có thể.
- `CLUSTER NODES`: thông tin cluster node IDs, role, liên kết, slots/migration.

### 7.1. Ví dụ minh họa

```text
Slot 4123 -> Primary P1 (10.0.0.10:7000)
             Replica R1 (10.0.0.11:7001)

Slot 10023 -> Primary P2 (10.0.0.12:7002)
              Replica R2 (10.0.0.13:7003)
```

Nếu `product:{101}:price` thuộc slot 4123, hãy kết nối R1 và gửi `READONLY`. Gửi cùng lệnh tới R2 **không có nghĩa** R2 sẽ tìm đến R1 để trả lời; R2 có thể trả `MOVED` về primary P1.

### 7.2. Redis Cluster không có database 1, 2, 3 theo SELECT

Redis Cluster sử dụng database index `0`, không cho phép `SELECT` để tách tenant như standalone Redis. Định tuyến đọc replica theo slot, namespace và quyền ACL; không có chuyện chuyển `SELECT 2` để tự đưa key sang shard thứ hai.

### 7.3. Hash tag và multi-key read

```redis
MGET product:{101}:price product:{101}:currency
```

Hai key chia sẻ hash tag nên cùng slot và có thể thực thi một lệnh multi-key theo quy tắc Cluster. Tuy nhiên:

```redis
MGET product:{101}:price product:{102}:price
```

có thể trả `CROSSSLOT` nếu hai hash slots khác nhau. **READONLY không giải quyết CROSSSLOT**. Một client cấp cao có thể tự tách yêu cầu và gộp kết quả, nhưng đó là nhiều thao tác, **không phải snapshot nguyên tử xuyên shard**.

## 8. Khi nào replica trả MOVED dù đã READONLY?

Đọc tài liệu Redis: connection trong mode READONLY sẽ chỉ không redirect nếu key nằm trong những slot thuộc **primary mà replica tin mình đang theo**.

Hai trường hợp phổ biến vẫn redirect:

1. Client hỏi key thuộc shard khác mà replica **chưa từng** là replica của primary nắm slot đó.
2. Cluster đã **reshard**/đổi topology; replica không còn phục vụ slot theo primary mà client nghĩ.

```text
Client -> R1: READONLY
Client -> R1: GET key_in_P2_slot
R1 -> Client: -MOVED <slot> <correct-primary-address>
```

`READONLY` không “bỏ kiểm tra slot” và không biến R1 thành Redis key-value toàn cục.

### 8.1. MOVED là yêu cầu cập nhật slot map

Một cluster-aware client khi thấy `MOVED` nên:
1. Xác minh reply, cập nhật route tới node có thẩm quyền.
2. Tải lại slot map khi cần (`CLUSTER SHARDS`/`CLUSTER SLOTS`).
3. Retry trong giới hạn deadline/retry budget.
4. Nếu vẫn muốn read replica, chọn replica thuộc **primary mới** và thiết lập READONLY cho connection tới replica đó.

Đừng hardcode “cứ MOVED là thử lại ở R1” vì có thể tạo vòng lặp, tăng latency và che lỗi topology.

## 9. ASK khi resharding khác MOVED thế nào?

Trong quá trình di chuyển hash slot, Redis Cluster có thể trả hai loại redirect:

| Redirect | Ý nghĩa thực tế | Client nên làm gì? |
| --- | --- | --- |
| `MOVED slot host:port` | Slot đã thuộc node khác theo bảng định tuyến | Chuyển route, cập nhật slot map |
| `ASK slot host:port` | Điều hướng **tạm thời** trong giai đoạn migrating/importing | Gửi `ASKING` trên connection đích rồi **lệnh tương ứng**, không thay slot map vĩnh viễn chỉ do ASK |
| `TRYAGAIN` | Điều kiện resharding/chia key khiến lệnh chưa thể thực thi an toàn | Retry có giới hạn/backoff, không giả định thành công |
| `CROSSSLOT` | Multi-key command gồm nhiều slot không được phép | Sửa key design hoặc tách nghiệp vụ |

Ví dụ minh họa:

```text
Client -> node source: GET product:{101}:price
Source -> Client: -ASK 4123 10.0.0.20:7004
Client -> 10.0.0.20:7004: ASKING
Client -> 10.0.0.20:7004: GET product:{101}:price
```

`ASKING` mang tính **tạm thời theo command trên connection**, khác `READONLY` là mode phục vụ replica. Không dùng `READONLY` để thay `ASKING`. Trong resharding, read-routing tới replica có thể thêm phức tạp; cần cập nhật topology và đánh đổi độ mới/availability.

### 9.1. Không retry vô hạn

Nếu client gặp dãy `MOVED`/`ASK`/`TRYAGAIN` kéo dài:
- Rà lại slot map, số lần redirect và sự cố Cluster.
- Dùng deadline và backoff thay vì vòng lặp vô hạn.
- Kiểm tra request có side effect (nếu lệnh ghi đã được xử lý nhưng response mất).
- Ghi log node/slot/attempts nhưng không làm lộ thông tin nhạy cảm.

## 10. Vì sao replica đọc có thể stale?

Redis Cluster dùng **asynchronous replication** giữa primary và replica. Primary có thể chấp nhận write, trả `OK`, sau đó replica mới nhận luồng thay đổi.

```text
t0  P chứa cart:{u1}:count=2, R cũng =2.
t1  Client W: INCR cart:{u1}:count trên P.
t2  P trả 3 cho W.
t3  Client R: READONLY + GET trên R -> 2.
t4  Replication stream tới R, áp dụng count=3.
t5  Client R: GET trên R -> 3.
```

Hành vi này là **bình thường** theo contract eventual consistency, không nhất thiết là bug.

### 10.1. Các nguyên nhân khiến stale kéo dài

- Network latency hoặc packet loss giữa primary–replica.
- Replica CPU cao vì nhiều read, Lua/Function hoặc I/O/persistence.
- Full resynchronization đang diễn ra, backlog không đủ.
- Redis replica vừa reconnect và chưa bắt kịp.
- Replication stream lớn từ write-heavy workload.
- Failover, resharding hoặc routing client đang dùng node cũ.
- Replica bị cô lập khỏi primary nhưng vẫn được một số client truy cập.

### 10.2. Không có SLA stale mặc định

`READONLY` không nhận đối số `maxLag=50ms`, không đo độ mới từng key và không chặn tới khi replica bắt kịp. Nếu ứng dụng cần giới hạn stale, phải **tự triển khai và kiểm chứng chính sách** (routing fallback, version/offset fences, giám sát replica health).

`INFO replication` có offset/lag hữu ích nhưng **không tự chứng minh** dữ liệu của một key vừa ghi đã hiện diện tại replica của request cụ thể.

## 11. Các mức độ nhất quán khi đọc Redis

| Semantics | Diễn giải | Đọc replica READONLY mặc định? |
| --- | --- | --- |
| Eventual consistency | Sau khi hệ thống ổn định và replication bắt kịp, replica hội tụ về primary | Có, trong điều kiện bình thường |
| Read-your-writes | Client vừa ghi X, đọc kế tiếp luôn thấy X | **Không bảo đảm** |
| Monotonic reads | Đã thấy version 5, đọc sau không quay về version 4 | **Không bảo đảm** nếu đổi replica/failover |
| Linearizability | Đọc sau khi write hoàn tất phản ánh thứ tự thời gian thực | **Không bảo đảm** |
| Snapshot consistency đa key/shard | Nhiều key đại diện cùng một snapshot giao dịch | **Không bảo đảm** |
| Durability sau failover | Write đã ACK chắc chắn còn trên primary mới | **Không bảo đảm** bởi replica read |

### 11.1. Non-monotonic read do đổi replica

```text
T1: R1 đã nhận version 5.
T2: Client đọc R1, nhận v5.
T3: Load balancer chuyển cùng client sang R2, mới có v4.
T4: Client đọc R2, nhận v4.
```

Ứng dụng từng thấy **v5 nhưng sau đó thấy v4**. Đây là rủi ro ngay cả khi cả hai node là replica khỏe theo quan sát cơ bản. Nếu giao diện/phân quyền không cho phép version giảm, cần stickiness + version guard/fallback phù hợp.

### 11.2. Đọc qua nhiều slot không là transaction

Lệnh đọc từ P1 và R2 ở hai shard khác nhau có thể phản ánh những thời điểm khác nhau. Redis Cluster không cho “READONLY toàn cụm tại timestamp T” chỉ bằng một command.

## 12. Read-after-write: ví dụ quan trọng nhất

Một API thực hiện:

```text
PUT /products/101/price -> SET price=250 trên primary -> OK
GET /products/101      -> READONLY replica -> 200
```

Dưới góc nhìn người dùng, GET thứ hai trả **giá cũ** dù PUT trước đã trả thành công. Để bảo đảm read-your-writes ở một request/phiên người dùng, có thể áp dụng:

1. **Primary-only** cho lần đọc ngay sau ghi.
2. **Sticky-to-primary** trong một thời gian/phiên được kiểm soát; không là bảo đảm tuyệt đối khi failover.
3. **Minimum version/offset fence**: ghi version cùng value, kiểm tra replica có đạt ngưỡng; nếu chưa, fallback primary.
4. Chỉ dùng replica cho dữ liệu mà stale được định nghĩa rõ và chấp nhận.
5. Với quyết định nghiệp vụ critical, dùng source-of-truth/database có consistency đúng yêu cầu.

### 12.1. Primary-only không giải quyết mọi loại mất dữ liệu

Đọc primary hiện hành thường tránh replication lag giữa P và R trong tình huống bình thường. Nhưng nếu primary vừa failover sang replica cũ, acknowledged writes từ primary cũ **có thể đã mất**. Do đó “đọc primary” là một chiến lược mạnh hơn cho freshness thường ngày, **không phải cam kết ACID/durability tuyệt đối qua failover**.

### 12.2. Không dùng sleep(100ms) làm chứng minh

```java
writer.set(key, "250");
Thread.sleep(100);
String value = replica.get(key);
```

Đây chỉ là một **delay theo kinh nghiệm**, có thể chạy đúng trong demo nhưng fail khi replica lag 500 ms hoặc network partition. Nếu business yêu cầu tính đúng, phải có điều kiện kiểm chứng, deadline và fallback.

## 13. WAIT có biến replica READONLY thành đọc nhất quán không?

`WAIT numreplicas timeout` cho phép client đợi một số replica xác nhận đã xử lý replication stream tới vị trí của các write trước đó **trên cùng connection** tới primary.

```redis
SET product:{101}:price "250"
WAIT 1 1000
```

Nếu `WAIT 1 1000` trả `1`, ít nhất một replica đã ACK tới offset của write đó trong điều kiện theo dõi. Nhưng:

- Cluster có thể có **nhiều replicas của cùng primary**.
- Replica được client đọc **không nhất thiết** là replica đã ACK.
- Replica có thể disconnect/failover sau ACK.
- ACK replication không đồng nghĩa AOF đã fsync.
- Client có thể route GET tới replica cũ hoặc shard đã đổi.
- Kết quả `WAIT` < số yêu cầu không **rollback write** ở primary.

Vì thế **`WAIT 1` không phải một read barrier chung cho mọi replica**.

### 13.1. WAIT phải cùng connection

```text
Connection A: SET key v2
Connection A: WAIT 1 1000        -> gắn với write của A.

Connection B: WAIT 1 1000        -> KHÔNG tự gắn với write của A.
```

Với pool, hãy đảm bảo cùng **physical connection đến đúng primary của slot** cho cả hai lệnh. Gọi một `WAIT` ngẫu nhiên qua Cluster client sau khi các writes đi tới nhiều primaries **không chứng minh tất cả shard đã ACK**.

### 13.2. Để đọc một replica cụ thể theo version

Một chiến lược mạnh hơn cho một aggregate:

```text
Primary SET value + version=42 trong cùng aggregate/slot.
Client muốn GET trên R1.
R1 trả version>=42? -> Có thể dùng theo contract phiên bản.
R1 version<42? -> Fallback đọc primary hoặc trả "chưa đồng bộ".
```

Cần lưu version một cách **nguyên tử** với value nếu logic ứng dụng yêu cầu, kiểm soát key design/cùng slot, race và failover. Một timestamp do client tự phát sinh không bảo đảm thứ tự khi nhiều writer.

## 14. WAITAOF, persistence và hạn chế data-loss

Redis 7.2+ có `WAITAOF numlocal numreplicas timeout` để chờ một số node fsync dữ liệu ghi vào AOF theo contract lệnh. Nó khác `WAIT` (ACK replication).

```redis
WAITAOF 1 1 1000
```

Điều kiện: AOF và version hỗ trợ trên những node cần đếm, cùng connection tới primary đã ghi, kiểm tra cả số local và replica fsync trả về.

**WAITAOF không ép mỗi GET trên replica lập tức thấy bản mới.** Nó chủ yếu tăng mức xác nhận **durability** của những write trước đó. Đọc replica cần **freshness semantics** và routing riêng.

### 14.1. Persistence không phải replication

- **RDB** lưu ảnh chụp theo thời điểm.
- **AOF** ghi chuỗi thay đổi để phục hồi theo chính sách fsync.
- **Replication** nhân bản trạng thái/luồng thay đổi giữa nodes.
- **READONLY** chỉ thay quyền phục vụ lệnh đọc theo kết nối trên replica Cluster.

Bật cả AOF lẫn RDB không biến replica reads thành linearizable reads. Không nhầm durability, availability và consistency.

## 15. Trường hợp nào nên đọc primary, trường hợp nào đọc replica?

| Loại dữ liệu | Mức độ stale có thể chấp nhận | Đề xuất |
| --- | --- | --- |
| Catalog tĩnh, tên/miêu tả sản phẩm | Vài giây có thể được | Replica-preferred, có fallback/metric |
| Danh mục khóa học ít cập nhật | Có thể chấp nhận stale có giới hạn | Replica nếu SLO cho phép |
| Cấu hình feature flag an toàn | Tùy rủi ro khi bật/tắt | Primary hoặc replica có version fence |
| Dashboard analytics tổng hợp | Có thể chấp nhận trễ | Replica, nêu thời điểm dữ liệu |
| Search autocomplete cache | Thường stale chấp nhận được | Replica/read scaling |
| Số lượng tồn kho tại thời điểm đặt hàng | Stale có thể oversell | Quyết định trừ tồn kho tại primary/DB transaction |
| Session thu hồi, quyền truy cập | Stale có thể gây lỗ hổng bảo mật | Primary/source of truth, fail-closed |
| Số dư, thanh toán, sổ cái | Stale không chấp nhận cho quyết định | Database transactional authoritative |
| Lock ownership/lease | Stale gây ra hành vi sai | Không quyết định từ replica stale |
| Counter hiển thị trên UI | Có thể chấp nhận lệch tạm thời | Replica theo yêu cầu sản phẩm |
| Trạng thái job/queue quan trọng | Tùy yêu cầu at-least-once/ack | Dùng primary và idempotency |

### 15.1. Phân tách endpoint

Một API có thể quy định:
- `GET /catalog`: replica-preferred.
- `PUT /catalog/item`: primary-only.
- `GET /catalog/item?consistent=true`: primary-only hoặc có fence.
- `POST /checkout`: dùng source-of-truth/transaction, không dựa vào số tồn kho stale ở replica.

Đây là **contract API**; client Redis không tự suy ra semantics từ HTTP method.

## 16. READONLY và replica-serve-stale-data khi mất liên kết

Một Redis replica có thể tạm mất liên kết tới primary. Tham số server `replica-serve-stale-data` ảnh hưởng hành vi có phục vụ dữ liệu cũ khi replication down hay không.

```redis
CONFIG GET replica-serve-stale-data
CONFIG GET replica-read-only
```

Nhưng khi hoạt động **trong Redis Cluster**, còn có các quy tắc cluster state/slot coverage/failover. Vì vậy không bảo đảm rằng chỉ cần `READONLY` thì replica **luôn trả GET** trong mọi trạng thái disconnected, `fail` hoặc `CLUSTERDOWN`.

### 16.1. Hai tầng kiểm tra độc lập

1. **Replica readiness:** liên kết master còn tốt? đang full sync? data age?
2. **Cluster routing/health:** node còn tin mình phục vụ slot đó? cluster state có cho phép xử lý lệnh? slot đã migrate chưa?

Một node có RAM chứa giá trị cũ nhưng không còn phù hợp role/slot state có thể trả redirect hoặc lỗi. Đừng dùng `READONLY` như “cách vượt qua trạng thái Cluster down”.

### 16.2. Khi nào chấp nhận stale dù link down?

Một số hệ thống content read-only có thể chấp nhận dữ liệu cũ tạm thời trong tình huống lỗi. Nếu lựa chọn này, phải có:
- Thời gian stale tối đa theo contract.
- Telemetry về thời điểm đồng bộ gần nhất.
- Phân biệt lỗi hệ thống với dữ liệu không còn tồn tại.
- Chính sách tránh phục vụ stale auth/payment/permissions.
- Cấu hình Cluster và Redis version đã test trước khi triển khai.

## 17. Redis Cluster failover thay đổi cả role và slot routing

Khi primary lỗi, Redis Cluster có thể promote một replica (nếu điều kiện majority/failover đáp ứng), sau đó phần còn lại cập nhật slot map.

```text
Trước:
P1 sở hữu slot S; R1 theo P1; client đọc R1 bằng READONLY.

Sau failover:
R1 có thể thành primary mới sở hữu slot S.
P1 cũ có thể quay lại làm replica.
Replica khác có thể được tái cấu hình.
```

Lúc đó:
- Một connection từng vào R1 với READONLY không còn đồng nghĩa “đang đọc replica”.
- Một connection đang ở P1 cũ có thể nhận redirect/READONLY errors.
- Node ID/role và slot map thay đổi; địa chỉ cũ không thể giữ vĩnh viễn.
- Một write đã ACK trên P1 nhưng chưa tới R1 **có thể mất** khi R1 thành primary.

### 17.1. Đừng chỉ kiểm tra địa chỉ IP

Topology cần theo dõi **node ID, role, master ID và slot ownership**. Một host/cổng thường không phải định nghĩa duy nhất của vai trò sau promotion. CLUSTER SHARDS/ROLE/INFO giúp xác nhận role đúng.

### 17.2. Khi failover, chọn an toàn trước load balancing

Trong khoảng failover/topology churn, ứng dụng có thể tạm **ưu tiên primary-only read** hoặc fail-closed trên các API nhạy cảm đến khi có cluster topology mới. Không buộc đọc tiếp replica stale chỉ để duy trì con số QPS.

## 18. Redis Cluster resharding và tình trạng “replica cũ”

Khi operator chuyển hash slot từ primary P1 sang P2, các key và quyền sở hữu slot biến động. Một replica của P1 có thể từng phục vụ key đó, nhưng sau khi slot chuyển sang P2, client đọc R1 bằng READONLY **không nên tiếp tục coi R1 là nguồn hợp lệ**.

Quy trình client cluster-aware cần:
1. Xử lý `MOVED` hoặc `ASK`.
2. Cập nhật topology khi cần.
3. Xác định primary P2 mới và danh sách replicas P2.
4. Cấu hình READONLY trên connection đến replica được chọn.
5. Kiểm tra điều kiện freshness phù hợp.
6. Không retry vô hạn qua các node đã chuyển slot.

### 18.1. Multi-key trong resharding

Một lệnh multi-key cùng slot trên lý thuyết vẫn có thể gặp `TRYAGAIN` khi các key của nó đang nằm xen giữa source/destination trong migration. `READONLY` không bảo đảm các lệnh multi-key sẽ thành công và không tạo snapshot consistency cross-shard.

## 19. Java Jedis: dùng RedisClusterClient cho định tuyến chính

Tài liệu Jedis hiện đại có `RedisClusterClient` dành cho Redis Cluster; đây là lựa chọn cơ bản tốt hơn việc tự hash slot và theo `MOVED` bằng một connection đứng yên.

Ví dụ Java với API Jedis mới:

```java
import java.util.Set;
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.RedisClusterClient;

public final class ClusterPrimaryExample {
    public static void main(String[] args) {
        Set<HostAndPort> seeds = Set.of(
                new HostAndPort("127.0.0.1", 7000),
                new HostAndPort("127.0.0.1", 7001),
                new HostAndPort("127.0.0.1", 7002)
        );

        // Dùng Redis Cluster LAB; production cần TLS, ACL, timeout,
        // host mapping và secret lấy từ cấu hình bảo mật.
        try (RedisClusterClient cluster = RedisClusterClient.create(seeds)) {
            String key = "lab:cluster:009:{sku17}:price";
            cluster.set(key, "250");           // Route tới primary slot.
            System.out.println(cluster.get(key));
        }
    }
}
```

**Mục đích:** minh họa *cluster-aware routing*. Đoạn code này **không chứng minh đã đọc replica**; gọi `cluster.get` theo cấu hình mặc định thường đi qua primary routing. Phải cấu hình chính sách replica reads phù hợp client/version và xác minh thực tế node xử lý.

### 19.1. Builder READONLY không tự đồng nghĩa replica load balancing

Jedis cung cấp cấu hình `DefaultJedisClientConfig.Builder.readOnlyForRedisClusterReplicas()` trong các phiên bản hiện hành. Flag đó điều khiển việc gửi lệnh `READONLY` khi tạo connection tới Redis Cluster replica.

**Điểm then chốt:** bật mode READONLY trên connection là **điều kiện kỹ thuật**, nhưng việc chọn replica, phân phối read và phân loại command vẫn thuộc **routing policy/client API**. Không suy ra cứ bật flag là mọi lần `get` từ `RedisClusterClient` tự chuyển tới một replica thay vì primary.

```java
import redis.clients.jedis.DefaultJedisClientConfig;

var config = DefaultJedisClientConfig.builder()
        .readOnlyForRedisClusterReplicas()
        .build();

// Truyền cấu hình vào RedisClusterClient builder theo đúng
// phiên bản Jedis và chính sách replica routing được sử dụng.
// Chỉ đoạn config không tự tạo routing readReplica cho mọi lệnh.
```

Cần kiểm tra đúng dependency/client API (Jedis 7.2+ có `RedisClusterClient`; các API cũ dùng `JedisCluster`) và test với `MONITOR` trên Redis lab hoặc metrics theo node để xác định reads thật sự được xử lý ở replica.

### 19.2. Khi cần đọc một replica cụ thể

Trong **lab** có thể dùng CLI direct connection và `READONLY` (mục 25), hoặc Jedis connection thấp hơn theo API chính xác của bản thư viện. Với production:
- Ưu tiên thư viện có cơ chế chọn replica dựa trên topology.
- Không tự gắn cố định `host:7003` khi resharding/failover có thể đổi role.
- Tách **read policy** khỏi **write policy**.
- Ghi nhận fallback primary và stale threshold.
- Test reconnect/connection pooling vì READONLY flag thuộc từng physical connection.

### 19.3. Connection pool và mode leakage

Nếu ứng dụng dùng một pool chung:
- Request A bật READONLY trên connection C.
- Trả C về pool.
- Request B mượn C để thực hiện thao tác ghi hoặc đọc mạnh.

B không nên giả định C đang ở default routing mode. Dù thư viện có thể kiểm soát mode, thiết kế tốt vẫn phân tách rõ pool/strategy theo loại request hoặc reset state qua `READWRITE` khi phù hợp. Quan trọng hơn, **không** dùng `READWRITE` như cách biến replica thành nơi ghi.

## 20. Các chiến lược chọn node đọc trong client

| Strategy | Định tuyến đọc | Lợi ích | Rủi ro |
| --- | --- | --- | --- |
| Primary-only | Luôn tới primary slot | Freshness tốt hơn dưới replication bình thường | Tải read trên primary |
| Replica-only | Chọn replica cùng shard | Scale reads | Stale, unavailable khi replica lỗi |
| Replica-preferred | Ưu tiên replica khỏe, fallback primary | Phân tán tải + khả dụng | Fallback cần policy, có thể non-monotonic |
| Primary-preferred | Dùng primary mặc định, replica khi cần | Kiểm soát stale tốt hơn | Khó đo khi nào dùng replica |
| Latency-based | Chọn node RTT thấp | Tối ưu độ trễ mạng | RTT thấp không nói lên data freshness |
| Lag-aware | Chỉ đọc replica có lag trong ngưỡng | Giảm stale so với random | Lag metric chưa phải per-key guarantee |
| Session-affinity | Ghim read theo replica/primary cho một session | Giảm non-monotonic trong trường hợp ổn định | Failover/lag vẫn phá guarantee |

### 20.1. Replica-preferred cần fallback hợp lý

Một quyết định có thể là:

```text
if request.requireStrongFreshness:
    return readPrimaryOrAuthoritativeDB(key)

replica = findHealthyReplica(slot(key))
if replica == none:
    return readPrimary(key)

if replicaLagAbovePolicy(replica):
    return readPrimary(key)

try:
    return readReplicaWithREADONLY(replica, key)
catch MOVED/ASK:
    refreshTopology()
    retryWithinBudgetOrFallback()
catch network error:
    fallbackPrimaryWithinBudget()
```

Đây là **pseudocode**, không phải SDK Jedis API. Chính sách này cung cấp **best effort freshness**; nếu cần chứng minh read-your-writes, bổ sung version/offset fence hoặc đọc primary/source of truth.

### 20.2. Fallback làm thay đổi phân bố traffic

Khi nhiều replica chậm/đứt link, mọi request fallback primary có thể tạo **thundering herd** làm primary quá tải đúng lúc hệ thống đang sự cố. Áp circuit breaker, concurrency limits, backoff, caching và load shedding theo mục tiêu SLO.

## 21. Phân biệt Cluster replica reads với CLIENT TRACKING

Hai cách tối ưu đọc:

| Thuộc tính | Redis Cluster replica read | Client-side caching / `CLIENT TRACKING` |
| --- | --- | --- |
| Giá trị được lấy từ | Replica Redis qua network | RAM process Java khi cache hit |
| Mục tiêu | Phân phối QPS giữa primary–replica | Loại network RTT tới Redis |
| Dữ liệu stale? | Có thể do async replication | Có thể do invalidation trễ/mất |
| Cơ chế bật | `READONLY` và routing policy | `CLIENT TRACKING`/RESP3 push và cache library |
| Cần thêm RAM ở đâu | Redis replica nodes | JVM/app instance |
| Consistency của multi-key | Không tạo snapshot chung | Không tạo snapshot chung |
| Failover xử lý | Refresh cluster topology, replica mapping | Flush/re-register cache tracking |
| Thay thế primary authoritative reads? | Không cho yêu cầu strict | Không cho yêu cầu strict |

Không nhầm `READONLY` (một lệnh Cluster) với `CLIENT TRACKING ON` (thông báo invalidation). Cả hai cùng có thể tăng performance cho workload read-heavy nhưng có rủi ro khác nhau.

## 22. Observability: đo lag, route và stale thật sự

Chỉ số nên theo dõi:

| Metric | Đo ở đâu? | Cách dùng |
| --- | --- | --- |
| Primary/replica roles | `CLUSTER SHARDS`, `CLUSTER NODES`, `ROLE` | Biết ai sở hữu slot, ai là replica |
| `master_link_status` | `INFO replication` trên replica | Link tới primary up/down |
| `master_sync_in_progress` | `INFO replication` trên replica | Full sync có đang chạy? |
| `master_repl_offset` | `INFO replication` trên primary | Mốc luồng thay đổi của primary |
| `slaveN.offset` / `lag` | `INFO replication` trên primary | Ước lượng replication gap |
| Replica `slave_repl_offset` | `INFO replication` trên replica | Offset replica đã xử lý |
| Request route: primary vs replica | Client instrumentation | Có thực sự phân tải không? |
| Replica stale samples / version gap | Application versioned reads | Đo data freshness theo nghiệp vụ |
| `MOVED`/`ASK`/`TRYAGAIN` count | Client metrics | Topology churn/resharding |
| p50/p95/p99 GET latency per target | Tracing/JVM metrics | Hiệu năng thực tế |
| CPU/network/ops per node | Redis exporter | Read distribution và áp lực |
| Pool used/wait/reconnect | Jedis metrics | Saturation/connection churn |
| Failover/slot migration count | Cluster events/logs | Nguy cơ đọc từ node cũ |
| `WAIT`/`WAITAOF` shortfalls | API metrics | Mức bảo vệ write chưa đạt |

### 22.1. Offset phải cùng replication history

Chênh giữa primary offset và replica offset chỉ có ý nghĩa khi chúng cùng replication ID/history. Sau failover/PSYNC, phải xác minh `master_replid` và topology; không trừ hai số từ hai shard rồi kết luận replica chậm N commands.

### 22.2. Lag=0 chưa bảo đảm fresh

Một field `lag=0` thường phản ánh tuổi ACK gần nhất tính bằng giây, không nói rằng **lệnh SET vừa diễn ra 3 milliseconds trước đã tới replica**. Nếu cần xác minh một write, dùng barrier/version/route theo chính sách thay vì tin “lag 0”.

### 22.3. Benchmark với số liệu nguồn và đích

Khi bật replica reads, đo:
- Tổng QPS GET trên primary trước/sau.
- Tổng QPS GET trên từng replica trước/sau.
- p95/p99 latency và error rate.
- Cỡ dữ liệu, hot-key skew và GC.
- Replication lag tăng hay giảm khi replica vừa phục vụ read vừa áp dụng writes.
- Mức stale thực tế theo request/business version, không chỉ synthetic load.

## 23. Security, ACL và dữ liệu nhạy cảm

`READONLY` không thay thế authorization:

- TLS cho connection Java→Redis trên mạng không tin cậy.
- ACL giới hạn command và key patterns theo tenant/service.
- Không expose replica trực tiếp ra Internet chỉ vì “read-only”.
- Không dùng read replica stale cho quyết định revoke token/quyền truy cập trừ khi policy cho phép.
- Không đặt dữ liệu nhạy cảm trong key names/log.
- Không cho người dùng tùy ý chọn host/port Redis replica trong API.
- Không dùng `CONFIG SET replica-read-only no` để “sửa” một lỗi routing.
- Không mở quyền toàn hệ thống để ép `READONLY` trên dịch vụ managed.

### 23.1. Giới hạn Redis Cloud / Redis Software

Theo bảng compatibility trong tài liệu Redis hiện hành, **lệnh Cluster `READONLY` và `READWRITE` không được hỗ trợ trực tiếp trong các deployment Redis Cloud/Redis Software tiêu chuẩn và Active-Active**. Đây là khác biệt sản phẩm quan trọng với Redis Open Source Cluster tự quản lý.

Nếu dùng một dịch vụ managed:
- Xem cơ chế read endpoint/replica reads do nhà cung cấp tài liệu hóa.
- Không dựa vào `redis-cli READONLY` của Redis Open Source để đoán compatibility.
- Kiểm tra API, routing, consistency và topology từ provider.
- Không tự phá proxy/ACL để gửi lệnh bị chặn.

**Tài liệu bài học về `READONLY` áp dụng trực tiếp cho Redis Open Source Cluster** (hoặc hệ tương thích đã được kiểm chứng), không mặc định cho mọi sản phẩm có chữ Redis.

## 24. Các lỗi thực tế và hướng xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Hướng giải quyết |
| --- | --- | --- |
| Replica trả `MOVED` cho `GET` | Chưa bật READONLY trên connection đó | Bật READONLY đúng connection nếu dùng replica reads |
| Đã READONLY vẫn MOVED | Key thuộc slot/shard khác hoặc đã reshard | Update slot map và chọn replica của primary mới |
| `ASK` trong resharding | Slot migrating/importing | ASKING trên connection đích + command, không thay slot map vĩnh viễn |
| `TRYAGAIN` | Key đang di chuyển/chia trạng thái | Retry bounded/backoff, kiểm tra reshard |
| `CROSSSLOT` | Multi-key khác hash slots | Hash tag đúng aggregate hoặc tách request |
| `READONLY You can't write...` | Write nhầm replica hoặc role vừa đổi | Gửi write tới primary, refresh topology |
| `CLUSTERDOWN` | Cluster state/coverage chưa sẵn sàng | Kiểm tra slot/node/quorum, không bypass mù |
| Replica GET cũ ngay sau SET | Replication bất đồng bộ | Primary read/fence/version hoặc chấp nhận stale |
| Kết quả GET giảm version | Chuyển R1 đã mới sang R2 cũ | Session fence, chọn primary hoặc lag-aware |
| `GET` stale kéo dài | Link down, sync/backlog/CPU | `INFO replication`, ưu tiên primary nếu policy |
| Failover mất acknowledged write | Primary cũ ACK trước replica promoted | RPO, persistence, idempotency/DB |
| Java đọc vẫn toàn primary dù đã bật READONLY | Client chưa chọn replica, chỉ bật connection flag | Xác minh routing policy, metrics node |
| Client giữ READONLY mode sai sau pool reuse | State per connection không quản lý | Chọn pool phù hợp/reset READWRITE/recreate |
| Managed Redis báo unknown/unsupported | Product không hỗ trợ READONLY | Dùng chính sách provider |
| CPU replica cao gây thêm lag | Read traffic vượt khả năng replica | Rate limit, thêm capacity, primary fallback có kiểm soát |
| Fallback primary gây spike tải | Replica down đồng loạt | Circuit breaker và load shedding |
| Dữ liệu quyền truy cập stale | Dùng replica cho auth critical | Primary/source-of-truth hoặc fail-closed |

## 25. Thực hành an toàn: xác minh READONLY trên Cluster lab

**Điều kiện:** Redis Open Source Cluster **riêng cho học tập**, có ít nhất một primary và replica phù hợp; người học được phép ghi key tiền tố `lab:cluster:009:`. Ví dụ thường dùng các cổng `7000–7005` cho sáu node; **đây chỉ là minh họa**. Không tắt node, không `CLUSTER FAILOVER`, không `CLUSTER ADDSLOTS`, không reshard trên production.

### 25.1. Quan sát topology

Trên một node Cluster lab:

```bash
redis-cli -h 127.0.0.1 -p 7000 CLUSTER INFO
redis-cli -h 127.0.0.1 -p 7000 CLUSTER SHARDS
redis-cli -h 127.0.0.1 -p 7000 CLUSTER NODES
```

Nếu Redis version trước 7.0 chưa hỗ trợ `CLUSTER SHARDS`, dùng:

```bash
redis-cli -h 127.0.0.1 -p 7000 CLUSTER SLOTS
```

Lấy node **primary P** sở hữu slot của key demo và node **replica R đi theo P**. Đừng giả định cổng `7003` luôn là replica của `7000`; topology sau failover có thể khác.

### 25.2. Tạo key demo qua cluster-aware CLI

```bash
redis-cli -c -h 127.0.0.1 -p 7000 SET 'lab:cluster:009:{sku17}:price' 200
redis-cli -h 127.0.0.1 -p 7000 CLUSTER KEYSLOT 'lab:cluster:009:{sku17}:price'
```

`-c` theo redirect giúp write đi tới primary tương ứng. Kết quả `CLUSTER KEYSLOT` là số nguyên 0..16383, dùng số này đối chiếu `CLUSTER SHARDS` để tìm R chính xác.

### 25.3. Quan sát replica mặc định trả MOVED

Mở terminal nối **trực tiếp** tới R (thay địa chỉ/cổng từ bước 25.1):

```bash
redis-cli -h <REPLICA_HOST> -p <REPLICA_PORT>
```

Trong terminal đó, **trước khi bật READONLY**:

```redis
ROLE
GET lab:cluster:009:{sku17}:price
```

Nếu R thật sự là replica của primary chứa key, lệnh GET thường trả `MOVED <slot> <primary>`. Nếu CLI tự theo redirect, hãy đảm bảo bạn **không** dùng flag `-c` cho thí nghiệm này.

### 25.4. Bật READONLY trên chính terminal R

```redis
READONLY
GET lab:cluster:009:{sku17}:price
```

Kỳ vọng `READONLY` trả `OK`; `GET` có thể trả `200` từ replica nếu R đã áp dụng write. Nếu replica chưa sync, kết quả có thể khác; hãy kiểm tra `INFO replication` và node role.

**Không** coi đây là phép đo mạnh rằng R sẽ có mọi write ngay tức thì.

### 25.5. Thay đổi giá từ terminal primary khác

Ở terminal ghi W:

```bash
redis-cli -c -h 127.0.0.1 -p 7000 SET 'lab:cluster:009:{sku17}:price' 250
```

Ở terminal R đang READONLY:

```redis
GET lab:cluster:009:{sku17}:price
```

Thông thường bạn sẽ sớm nhận `250` sau khi replication bắt kịp. Nếu đọc quá sát write, vẫn **có thể** nhận `200`; nếu không tái hiện được stale trong lab ít tải, **không suy ra Cluster replication là đồng bộ**.

### 25.6. Trở lại READWRITE

Trên **cùng terminal R**:

```redis
READWRITE
GET lab:cluster:009:{sku17}:price
```

Kỳ vọng `READWRITE` trả `OK`; `GET` trên replica quay về hành vi redirect mặc định. Lệnh không biến R thành primary và không cấp quyền ghi.

### 25.7. Kiểm tra khác shard

Nếu có key thuộc primary P2 khác P, ở terminal R:

```redis
READONLY
GET lab:cluster:009:{other}:value
```

Nếu `{other}` thuộc slot khác nhóm primary của R, kết quả sẽ là redirect, không phải “R trả giá trị toàn cluster”. Phải xác định slot trước khi so sánh; không dựa vào tên `other` để đoán nó thuộc P2.

### 25.8. Đọc trạng thái replication

Trên primary P và replica R:

```redis
ROLE
INFO replication
```

Ghi:
- `master_link_status` ở R.
- `master_sync_in_progress` ở R.
- `master_repl_offset` của P.
- Replica offset/lag và replication ID tương ứng.

Không biến chênh offset thành số milliseconds bằng một công thức không có cơ sở.

### 25.9. Dọn key trong Cluster lab

Dùng cluster-aware CLI kết nối primary bất kỳ:

```bash
redis-cli -c -h 127.0.0.1 -p 7000 UNLINK 'lab:cluster:009:{sku17}:price'
```

Nếu đã tạo thêm key demo thì chỉ xóa những key bạn thực sự sở hữu. **Không** dùng `FLUSHALL`, `FLUSHDB`, `CLUSTER RESET` hoặc bất kỳ lệnh điều khiển failover nào để dọn bài.

## 26. Đo hiệu năng đọc primary và replica

Một benchmark hợp lệ phải có workload tiêu biểu:
- Tỷ lệ đọc/ghi và số hot keys thực tế.
- Kích thước String/Hash/Set và TTL.
- RTT giữa Java và từng Redis node.
- Số replica mỗi primary và số connection.
- Tốc độ thay đổi dữ liệu/replication throughput.
- Cách fallback khi replica quá chậm hoặc unavailable.
- Read freshness mà người dùng chấp nhận.
- p50/p95/p99 latency **và** tỷ lệ stale read.

### 26.1. Thử nghiệm A/B gợi ý

| Phase | Route | Thu thập |
| --- | --- | --- |
| A | 100% GET primary | Baseline QPS/node CPU/p99 |
| B | 70% GET replica, 30% primary | QPS, p99 và stale ratio |
| C | Replica-preferred với lag threshold | Fallback rate/lag/p99 |
| D | Replica disconnect/resharding mô phỏng trên staging cô lập | Error rate, fallback và correctness |

Đừng kích hoạt failover/partition trên Cluster chung chỉ để đo Phase D; dùng staging/chaos lab riêng và approval vận hành.

### 26.2. Khi nào replica reads không đáng đầu tư?

Nếu phần lớn read chỉ tra một lần rồi bỏ hoặc dữ liệu thay đổi rất nhanh, overhead:
- Giao tiếp replication,
- Nhiều Redis nodes và TLS connections,
- Bộ định tuyến/fallback,
- Monitoring và xử lý stale,

có thể cao hơn lợi ích giảm read QPS trên primary. Cần đo ROI kỹ thuật, không chỉ lấy thêm replica làm “best practice”.

## 27. Các tình huống thiết kế thực tế

### 27.1. Catalog giá sản phẩm

Catalog nhiều lượt xem, thay đổi giá ít. Chấp nhận stale vài giây cho trang danh sách, nhưng **checkout phải lấy giá có thẩm quyền** trước khi tạo đơn. Dùng replica-preferred cho UI read, primary/DB transaction cho nghiệp vụ tài chính.

### 27.2. Session và thu hồi token

Token bị thu hồi ở primary, replica còn bản cũ trong khoảng replication lag. Nếu auth gateway đọc replica, request không hợp lệ có thể được chấp nhận. Với kiểm tra nhạy cảm, chọn primary/source of truth hoặc cơ chế token validation/revocation phù hợp; không coi READONLY là biện pháp bảo mật.

### 27.3. Giữ tồn kho đồng thời

Hai khách hàng cùng thanh toán, mỗi người đọc `stock=1` từ hai replicas. Cả hai có thể tin còn hàng. Quyết định thành công phải dùng **một thao tác có điều kiện nguyên tử tại primary/DB**, ví dụ Lua script, transaction có ràng buộc hoặc database inventory authority. Read replica có thể dùng để **hiển thị sơ bộ**, không làm cơ chế khóa.

### 27.4. Dashboard analytics

Truy vấn từ replica để giảm tải primary thường hợp lý nếu dashboard có chú thích “dữ liệu cập nhật đến thời điểm ...” hoặc chấp nhận trễ. Nếu dashboard hiển thị trạng thái khẩn cấp cần dữ liệu tức thời, phải xem xét freshness SLO cụ thể.

### 27.5. Job queue / Redis Streams

Một consumer đọc từ replica có thể không nhìn thấy stream entry mới ngay, và việc `XREADGROUP`/`XACK` liên quan state/consumer group không nên được coi là chỉ-đọc tự do. Với queue cần phân phối và ack có tính đúng đắn, ưu tiên primary và tài liệu semantics Streams; không chuyển toàn bộ traffic Streams sang replica chỉ vì muốn thêm throughput.

## 28. Câu hỏi tự kiểm tra

**Câu 1.** Redis Cluster có bao nhiêu hash slots và key được ánh xạ slot như thế nào?

**Câu 2.** Tại sao một replica mặc định có thể trả `MOVED` cho `GET`?

**Câu 3.** `READONLY` thay đổi server role hay chỉ connection mode? Nó có tính toàn cluster không?

**Câu 4.** `READWRITE` trên replica có cho phép client `SET` trực tiếp vào replica không? Vì sao?

**Câu 5.** `READONLY` khác `replica-read-only yes` ra sao?

**Câu 6.** Client đã gửi READONLY tới R1 nhưng key thuộc P2/R2. Chuyện gì xảy ra?

**Câu 7.** Phân biệt `MOVED`, `ASK`, `ASKING` và `TRYAGAIN`.

**Câu 8.** `READONLY` có giúp hai key khác slot thực thi `MGET` nguyên tử không?

**Câu 9.** Vì sao `SET` trên primary trả OK, `GET` ngay sau ở replica lại có thể trả giá trị cũ?

**Câu 10.** Read-your-writes và monotonic reads có được bảo đảm khi ứng dụng chuyển qua lại giữa nhiều replicas không?

**Câu 11.** `WAIT 1 1000` trả 1 có bảo đảm mọi replica đều đã nhận write không?

**Câu 12.** `WAITAOF` cải thiện đặc tính gì? Có ép replica GET mới nhất không?

**Câu 13.** Tại sao `lag=0` trong `INFO replication` không là bằng chứng strict freshness cho một key vừa ghi?

**Câu 14.** Một replica bị mất kết nối master có luôn phục vụ GET với READONLY không?

**Câu 15.** Vì sao role và slot map phải được refresh sau failover/resharding?

**Câu 16.** Khác biệt giữa `READONLY` và `CLIENT TRACKING` là gì?

**Câu 17.** Jedis bật `readOnlyForRedisClusterReplicas()` có chứng minh mỗi lệnh GET tự được route tới replica chưa?

**Câu 18.** Khi replica-preferred fallback đồng loạt về primary, rủi ro vận hành là gì?

**Câu 19.** Vì sao đọc replica để quyết định tồn kho/thanh toán có thể gây bug nghiệp vụ?

**Câu 20.** Redis Cloud/Software có thể dùng trực tiếp `READONLY`/`READWRITE` như Redis Open Source Cluster không?

**Câu 21.** Cần những metric nào để đánh giá replica reads thực sự có lợi và an toàn?

**Câu 22.** Tại sao `redis-cli -c` có thể làm thí nghiệm READONLY bị hiểu sai?

**Câu 23.** Hash tag `{sku17}` giúp điều gì và có làm dữ liệu luôn mới không?

**Câu 24.** Vì sao một write đã ACK vẫn có thể mất sau failover dù một client đã đọc đúng trên primary cũ?

### Đáp án gợi ý

1. 16.384 slots, CRC16/hash tag modulo 16.384.
2. Replica mặc định redirect về authoritative primary của slot.
3. Connection mode, không đổi role và không áp các connection khác.
4. Không; replica vẫn không sở hữu write authority, server replica-read-only/cluster routing còn hiệu lực.
5. Connection routing hint vs server-level write restriction.
6. Redirect tới node phù hợp vì R1 không theo primary của slot đó.
7. MOVED thay map chủ slot; ASK là redirect tạm; ASKING là marker cho lần chuyển; TRYAGAIN retry có giới hạn.
8. Không, CROSSSLOT và multi-shard consistency không được giải quyết bằng READONLY.
9. Replication bất đồng bộ.
10. Không; R2 có thể cũ hơn R1 dù cùng shard.
11. Không; chỉ một replica ACK, chưa chắc là replica được đọc.
12. Xác nhận fsync AOF theo contract; không ép GET replica luôn fresh.
13. Lag thường đo tuổi ACK theo giây, không phải barrier trên từng write.
14. Không; còn replica-serve-stale-data, cluster state, role/slot và phiên bản.
15. Slot/role có thể đổi, connection cũ trở thành route sai.
16. Replica read qua network khác với JVM local cache và invalidation.
17. Chưa; cần xác minh routing policy thực sự chọn replica.
18. Thundering herd/overload primary, phải rate limit/circuit breaker.
19. Dữ liệu cũ khiến oversell hoặc quyết định thanh toán dựa trên trạng thái sai.
20. Theo compatibility hiện hành, các sản phẩm đó không hỗ trợ trực tiếp lệnh như OSS Cluster; cần provider-specific approach.
21. Per-node QPS/CPU/p99, replica lag/stale-rate, fallback/error/MOVED counts, cost RAM/network.
22. CLI tự theo MOVED nên GET thực chất có thể được primary trả.
23. Gom các key liên quan vào cùng slot; không thay consistency của replication.
24. Primary có thể ACK trước khi replica promoted nhận; failover có thể mất write.

## 29. Checklist trước production

| Nhóm | Điều kiện cần xác minh | Bằng chứng |
| --- | --- | --- |
| Cluster layout | Đúng primary/replica mỗi slot | `CLUSTER SHARDS`, `CLUSTER NODES` |
| Workload | Read-heavy, có hot keys và p99 baseline | Load profile |
| Consistency | Phân loại API được phép stale | Business requirements |
| Routing | Client thật sự gửi read tới replica đúng shard | Per-node command metrics |
| Connection state | READONLY được đặt đúng physical connection | Integration test và reconnection test |
| Read policy | Primary-only, replica-preferred/fallback rõ ràng | Code review/feature flag |
| Lag | Có ngưỡng cảnh báo và fallback | `INFO replication`, version checks |
| Failover | Refresh topology, role và slot ownership | Chaos staging test |
| Resharding | MOVED/ASK/TRYAGAIN được xử lý bounded | Migration integration test |
| ACL | Key/command patterns và TLS an toàn | Security review |
| Managed product | READONLY command có hỗ trợ không | Compatibility docs của provider |
| Java Jedis | Version, RedisClusterClient, replica routing API | Dependency + tests |
| Memory | Replica đủ RAM và network/CPU để sync | Host metrics |
| Staleness | Có đo observed stale ratio và freshness | Business version metrics |
| Durability | AOF/RDB/WAIT/WAITAOF không bị nhầm là replica freshness | Runbook/RPO review |
| Recovery | Idempotency khi timeout và write result unknown | Failure tests |
| Rollback | Có thể quay về primary-only nếu sai dữ liệu | Feature flag và playbook |

## 30. Tài liệu tham khảo

- [Redis READONLY — cho phép read replica trong Redis Cluster](https://redis.io/docs/latest/commands/readonly/)
- [Redis READWRITE — đặt lại READONLY flag theo connection](https://redis.io/docs/latest/commands/readwrite/)
- [Redis Cluster specification — hash slots, redirects, scaling reads from replicas](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis CLUSTER SHARDS — topology shard/primary/replica](https://redis.io/docs/latest/commands/cluster-shards/)
- [Redis CLUSTER SLOTS — slot mapping](https://redis.io/docs/latest/commands/cluster-slots/)
- [Redis CLUSTER KEYSLOT — key-to-slot](https://redis.io/docs/latest/commands/cluster-keyslot/)
- [Redis MOVED redirect and ASKING](https://redis.io/docs/latest/commands/asking/)
- [Redis replication — async, replica lag và data safety](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis WAIT — chờ replica ACK](https://redis.io/docs/latest/commands/wait/)
- [Redis WAITAOF — fsync AOF confirmation](https://redis.io/docs/latest/commands/waitaof/)
- [Redis INFO — replication metrics](https://redis.io/docs/latest/commands/info/)
- [Redis ROLE — primary/replica role](https://redis.io/docs/latest/commands/role/)
- [Redis Jedis guide — Java client và RedisClusterClient](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis Jedis connect — cluster configuration](https://redis.io/docs/latest/develop/clients/jedis/connect/)
- [Jedis 8.0.1 RedisClusterClient API](https://javadoc.io/static/redis.clients/jedis/8.0.1/redis/clients/jedis/RedisClusterClient.html)
- [Jedis 8.0.1 Builder — readOnlyForRedisClusterReplicas](https://javadoc.io/static/redis.clients/jedis/8.0.1/redis/clients/jedis/DefaultJedisClientConfig.Builder.html)
- [Redis client-side caching — CLIENT TRACKING](https://redis.io/docs/latest/develop/use/client-side-caching/)

**Ghi nhớ:** Trong **Redis Open Source Cluster**, `READONLY` cho phép **một connection** đọc từ replica của primary đang giữ hash slot, chấp nhận dữ liệu **có thể stale**. `READWRITE` chỉ đưa connection về định tuyến mặc định, **không biến replica thành node ghi**. Một replica vẫn trả `MOVED` khi key thuộc shard khác hoặc topology đã đổi; `ASK`/`TRYAGAIN` cần xử lý riêng khi resharding. **Replication bất đồng bộ không bảo đảm read-your-writes, monotonic reads hay linearizability**; `WAIT`/`WAITAOF` giảm rủi ro theo phạm vi ACK/fsync nhưng không tự tạo strict freshness cho mọi replica. Để vận hành an toàn, phải có **read policy theo nghiệp vụ, Cluster-aware routing, kiểm chứng lag/failover, monitoring, ACL, fallback có giới hạn và idempotency**.
