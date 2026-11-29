# WAIT và giới hạn của xác nhận nhân bản trong Redis

Redis replication thường hoạt động **bất đồng bộ**: primary xử lý một lệnh ghi, phản hồi cho client, rồi truyền các thay đổi tới replica qua replication stream. Điều đó tạo ra một khoảng thời gian mà ứng dụng đã nhận kết quả ghi thành công nhưng một hoặc nhiều replica vẫn chưa bắt kịp. Lệnh **`WAIT`** giúp client chờ **một số lượng replica nhất định xác nhận đã xử lý replication stream đến vị trí tương ứng với các lệnh ghi trước đó của chính kết nối client**.

Thoạt nhìn, `WAIT 1 1000` có vẻ biến Redis thành hệ thống ghi đồng bộ. Cách hiểu đó **không chính xác**. `WAIT` tăng mức độ tin cậy rằng thay đổi đã tới các replica, nhưng **không bảo đảm dữ liệu đã fsync ra đĩa**, **không tạo transaction xuyên các node**, và **không chứng minh một lần failover bất kỳ chắc chắn giữ lại thay đổi vừa xác nhận**. Ứng dụng cũng phải đọc **con số replica thực tế trả về**, thay vì coi việc lệnh `WAIT` trả lời là mục tiêu nhân bản đã đạt.

Bài thuộc chương **Nhân bản** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`, liên hệ đến persistence RDB/AOF, Redis Cluster, thiết kế cache, Java client, xử lý lỗi và độ trễ. Các ví dụ sử dụng Redis CLI, Spring Data Redis và môi trường Docker thử nghiệm; không khuyến khích thử failover hay ngắt replica trên production.

**Sau bài học, bạn có thể:**

1. Giải thích cơ chế Redis primary–replica và điểm mà `WAIT` xác nhận.
2. Gọi `WAIT numreplicas timeout`, diễn giải đúng reply, timeout và trường hợp trả về ít replica hơn yêu cầu.
3. Hiểu vì sao `WAIT` phải chạy **trên cùng kết nối đã thực hiện ghi** và vì sao việc dùng connection pool/Cluster cần cẩn thận.
4. Phân biệt replication acknowledgement, AOF fsync, `WAITAOF`, `min-replicas-to-write` và Redis transaction.
5. Đánh giá tác động tới read-after-write, failover, RPO/RTO, độ trễ và throughput.
6. Viết code Java xử lý cả phản hồi ghi, số ACK và tình huống kết quả không chắc chắn.

## 1. Nhắc lại replication bất đồng bộ

Trong mô hình Redis primary–replica, ứng dụng thường ghi vào primary, còn replica nhận luồng thay đổi và cập nhật dataset của mình.

```mermaid
sequenceDiagram
    participant C as Java client
    participant P as Primary
    participant R1 as Replica 1
    participant R2 as Replica 2
    C->>P: SET order:42 paid
    P-->>C: OK
    P-->>R1: Replication stream
    P-->>R2: Replication stream
    Note over C,R2: Sau OK, replica có thể chưa bắt kịp
    R1-->>P: ACK replication offset
    R2-->>P: ACK replication offset
```

Trong thực tế, thời điểm primary truyền dữ liệu và trả phản hồi có thể đan xen do buffering và networking. Sơ đồ chỉ làm rõ một sự thật quan trọng: **trả `OK` cho client không có nghĩa mọi replica đã xác nhận thay đổi đó**.

### 1.1. Vì sao replica có thể chậm hơn?

- Mạng giữa primary và replica có RTT hoặc mất gói.
- Replica tạm bị nghẽn CPU, I/O, event loop hoặc giải mã payload.
- Replication connection bị gián đoạn, đang reconnect hay full resync.
- Có dữ liệu lớn hoặc lượng ghi vượt tốc độ replica áp dụng.
- Replica bị restart, đang loading RDB/AOF hoặc chưa chuyển sang trạng thái online.

Một ứng dụng đọc từ replica ngay sau `SET` lên primary có thể nhận dữ liệu cũ vì **replication lag**. `WAIT` được thiết kế để cải thiện tình huống này trong một phạm vi nhất định, nhưng không thay thế một thiết kế consistency đầy đủ.

## 2. WAIT làm gì?

`WAIT` yêu cầu Redis chờ cho đến khi **ít nhất `numreplicas` replica** đã xác nhận một **replication offset** không nhỏ hơn offset gắn với các lệnh ghi trước đó của **chính client connection** đang gọi lệnh.

Cú pháp:

```text
WAIT numreplicas timeout
```

| Tham số | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `numreplicas` | Số nguyên không âm | Số replica mà client muốn xác nhận |
| `timeout` | Mili giây | Thời gian tối đa chờ trong ngữ cảnh lệnh có thể block |
| Reply | Integer | **Số replica thực tế** đã ACK tới vị trí yêu cầu tại thời điểm lệnh kết thúc |

Ví dụ:

```redis
SET lab:repl:006:order paid
WAIT 1 1000
```

Trong ví dụ này, client yêu cầu tối thiểu **1 replica** bắt kịp những ghi trước đó của **cùng kết nối**, và chờ tối đa **1.000 mili giây**.

Một phản hồi `(integer) 1` nghĩa là ít nhất một replica được Redis ghi nhận đã ACK offset phù hợp. Nếu phản hồi là `0`, mục tiêu một replica **không đạt vào thời điểm WAIT trả về**, dù lệnh `SET` trước đó đã có thể thành công trên primary.

**Quan trọng:** `WAIT` không ghi dữ liệu mới, không tạo key riêng, không có token giao dịch, không thay đổi lại điều kiện của lệnh `SET` đã chạy.

### 2.1. Timeout = 0 có nghĩa gì?

Trong ngữ cảnh `WAIT` có thể block, `timeout=0` có nghĩa là **không đặt hạn chờ theo thời gian**: lệnh có thể tiếp tục đợi cho tới khi đủ số replica yêu cầu.

```text
WAIT 2 0
```

Nếu hệ thống chỉ có một replica online, một yêu cầu chờ hai replica **có thể treo vô thời hạn** cho tới khi điều kiện thay đổi hoặc kết nối bị đóng. Vì thế, ứng dụng web/worker thường nên dùng **timeout hữu hạn** và xử lý nhánh không đủ ACK.

Ở những ngữ cảnh Redis không được phép block (ví dụ `WAIT` trong `MULTI`/Lua ở các phiên bản có hành vi không chặn), lệnh có thể **trả ngay số replica đã xác nhận**. Không suy `timeout=0` luôn làm nó chờ trong mọi ngữ cảnh.

## 3. Cơ chế đằng sau: replication offset và ACK

Primary duy trì một **replication stream** và vị trí trong stream, thường được gọi là **replication offset**. Replica gửi các thông báo xác nhận (ví dụ qua cơ chế `REPLCONF ACK` của giao thức replication) để primary biết replica đã xử lý stream đến vị trí nào.

Khi client gửi lệnh ghi, Redis gắn trạng thái vị trí replication liên quan cho client đó. `WAIT` sử dụng **offset của các ghi trước đó từ cùng kết nối**, đối chiếu với những offset đã ACK từ replica và chờ khi đủ số lượng.

```text
Connection A:
  SET k v      -> client write replication offset: X
  WAIT 1 1000  -> yêu cầu có >= 1 replica ACK offset >= X

Replica 1:
  ACK offset X - 10  -> chưa đủ
  ACK offset X       -> đạt mục tiêu
```

`X` là ký hiệu minh họa, không phải offset cố định hoặc số byte của một riêng lệnh `SET`. Nội dung replication stream và thay đổi offset phụ thuộc các lệnh đã được primary phát ra.

### 3.1. WAIT dựa vào ACK, không gửi lại dữ liệu

`WAIT` không tự retransmit toàn bộ RDB hoặc các lệnh bị mất cho replica. Việc đưa replica bắt kịp phụ thuộc **cơ chế replication bình thường**. `WAIT` chủ yếu yêu cầu Redis quan sát và chờ xác nhận tiến độ ở mốc cần thiết.

### 3.2. Replica ACK những gì?

Ý nghĩa thực tế của ACK là replica đã **nhận/xử lý replication stream tới offset tương ứng theo cơ chế Redis**. Đó là thông tin quan trọng để giảm khả năng replica chưa nhìn thấy ghi, nhưng khác với bằng chứng rằng:

- Replica đã **fsync** phần dữ liệu đó ra thiết bị lưu trữ.
- Replica đã có một backup độc lập/không thể mất.
- Replica sẽ chắc chắn được chọn làm primary khi failover.
- Ứng dụng downstream đã xử lý nghiệp vụ xong.

Những bảo đảm trên cần cơ chế khác và bài kiểm tra vận hành riêng.

## 4. WAIT trả về số replica, không trả OK/FAILED

Một ví dụ có hai replica:

```redis
SET lab:repl:006:counter 10
WAIT 2 500
```

Trong 500 ms, có thể xảy ra:

| Reply của WAIT | Diễn giải | Hành động ứng dụng |
| ---: | --- | --- |
| `2` | Có ít nhất 2 replica ACK tới offset yêu cầu | Có thể đánh dấu mục tiêu replication ACK đạt |
| `1` | Chỉ 1 replica ACK tới offset cần thiết trước khi lệnh kết thúc | **Mục tiêu 2 replica chưa đạt** |
| `0` | Chưa có replica nào ACK tới mốc đó khi kết thúc | **Mục tiêu chưa đạt**, không suy SET rollback |

Nếu yêu cầu `WAIT 2 500` và nhận `1`, **lệnh WAIT vẫn đã thực hiện hợp lệ**. Việc trả ít hơn mục tiêu không nhất thiết là Redis Error Reply; nó là kết quả dữ liệu để ứng dụng quyết định.

### 4.1. WAIT timeout khác lỗi ghi

Giả sử:

```text
SET order:42 paid -> OK
WAIT 2 500        -> 1
```

Trạng thái chính xác:

- **Ghi đã thành công trên primary** theo phản hồi `SET`.
- Redis chỉ xác nhận được **1 replica** ở mốc yêu cầu.
- **Không có rollback tự động** của `SET` vì `WAIT` thiếu 1 replica.
- Có thể không phù hợp chính sách độ bền của nghiệp vụ, nhưng đó không đồng nghĩa phép ghi “chưa bao giờ xảy ra”.

Nếu ứng dụng trả HTTP 500 rồi **retry `INCR` hoặc lệnh trừ tiền** như thể chưa ghi, có thể tạo tác động trùng. Phải có **idempotency** và phân loại rõ trạng thái.

### 4.2. Khi WAIT trả ít hơn mục tiêu thì sao?

Không nên mặc định:

```text
WAIT < target -> tự gửi lại toàn bộ lệnh ghi
```

Thay vào đó, một trong các hướng tùy yêu cầu:

1. Đánh dấu **WRITE_APPLIED_REPLICATION_BELOW_TARGET** trong hệ thống.
2. Giữ operation ID để đối soát trên nguồn nghiệp vụ.
3. Thông báo "đã ghi nhưng chưa đạt mức ACK mong muốn" nếu hợp đồng sản phẩm cho phép.
4. Nếu còn cùng kết nối và operation chưa bị thay đổi, có thể chờ thêm theo chính sách, nhưng phải hiểu rằng đây chỉ là quan sát thêm ACK.
5. Nếu yêu cầu durability mạnh hơn, thiết kế lại lưu bền/consensus thay vì tăng `timeout` vô hạn.

## 5. Tại sao bắt buộc chú ý cùng client connection?

`WAIT` theo dõi **replication offset của những lệnh ghi trước đó trên chính kết nối đã gửi WAIT**. Nó không nhận tên key và không nhận transaction ID để suy ra “chờ ghi của request HTTP này” nếu Java đã đổi kết nối.

Sai lầm phổ biến:

```bash
# KHÔNG đúng để kiểm chứng cùng một write-offset:
redis-cli SET lab:repl:006:demo value
redis-cli WAIT 1 1000
```

Hai dòng trên thông thường tạo **hai tiến trình redis-cli và hai kết nối TCP khác nhau**. `WAIT` thứ hai không được bảo đảm chờ offset của `SET` ở kết nối thứ nhất. Nó có thể trả kết quả nghe có vẻ hợp lệ nhưng **không xác minh đúng ghi mà bài toán muốn chờ**.

### 5.1. Cách đúng: một phiên redis-cli tương tác

```bash
redis-cli -p 16379
```

Sau khi vào đúng một phiên:

```redis
SET lab:repl:006:demo value
WAIT 1 1000
GET lab:repl:006:demo
```

Giữ một kết nối cho cả `SET` và `WAIT` để offset mà WAIT sử dụng tương ứng với những ghi client đó vừa gửi.

### 5.2. Kết nối pool trong Java

Ví dụ dễ sai:

```text
redisTemplate.opsForValue().set("k", "v");  // connection A
redisTemplate.execute(raw WAIT);             // có thể connection B
```

Nếu abstraction/pool không bảo đảm connection affinity, `WAIT` có thể chạy trên kết nối khác. **Không coi hai lời gọi template độc lập là một session Redis duy nhất.**

Giải pháp:

- Sử dụng một `RedisCallback` và **một RedisConnection** trong phạm vi callback.
- Hoặc dùng một connection Lettuce/Jedis được giữ tường minh cho cả ghi và WAIT.
- Với Redis Cluster, phải bảo đảm cả lệnh ghi và WAIT hướng đến **đúng primary/node và cùng connection** cho shard liên quan.

### 5.3. Không chuyển sang connection mới rồi nghĩ có thể "WAIT tiếp"

Nếu kết nối gửi ghi đã bị mất, kết nối mới không có **per-client write offset** của kết nối cũ theo cách ứng dụng có thể tự động nối tiếp. `WAIT` trên kết nối mới **không phải công cụ truy vấn lại tình trạng nhân bản của operation cũ**.

Trong trường hợp write outcome không chắc chắn, cần đối soát trạng thái/idempotency từ dữ liệu nguồn thay vì chờ một offset mà client mới không định danh đúng.

## 6. Timeline: write, replica ACK và failover

Ví dụ có hai replica R1/R2:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary P
    participant R1 as Replica R1
    participant R2 as Replica R2
    C->>P: INCR counter
    P-->>C: 11
    C->>P: WAIT 1 500
    P-->>R1: Replication stream tới offset X
    R1-->>P: ACK X
    P-->>C: 1
    Note over P,R2: R2 có thể vẫn chậm
    P-xP: Giả định primary gặp sự cố
    Note over R1,R2: Failover không tự được ràng buộc bởi WAIT
```

Phản hồi `1` chứng minh Redis đã nhìn thấy ACK của **một** replica ở thời điểm xử lý `WAIT`; nó không chỉ ra **replica nào** sẽ được chọn làm primary mới và không hứa rằng dữ liệu đã fsync.

Nếu một kịch bản mất điện làm primary và replica đã ACK cùng mất dữ liệu chưa ghi bền vững, hoặc cơ chế failover chọn một bản sao chưa có phần cuối, ghi từng được `WAIT` xác nhận vẫn có thể không xuất hiện ở hệ thống phục vụ sau sự cố.

**WAIT tăng cường tính an toàn theo xác suất/hoàn cảnh, không biến Redis replication bất đồng bộ thành consensus.**

## 7. Tính nhất quán khi đọc replica sau WAIT

Ứng dụng có thể muốn:

```text
SET user:42:profile v2
WAIT 1 1000
GET user:42:profile từ replica
```

Nếu `WAIT` trả `1`, **ít nhất một replica** đã ACK mốc tương ứng. Nhưng WAIT **không trả ID của replica**, vì vậy nếu ứng dụng chọn ngẫu nhiên một replica đọc, replica được chọn có thể **không phải replica đã ACK**.

### 7.1. Chiến lược read-after-write

| Yêu cầu | Phương án đáng cân nhắc |
| --- | --- |
| Read-your-write ngay sau ghi | Đọc lại từ **primary** trên tuyến phù hợp |
| Chấp nhận stale read ngắn | Đọc replica thông thường và hiểu replication lag |
| Muốn tăng khả năng có dữ liệu trên replica | Dùng `WAIT` với target phù hợp, **không suy ra replica bất kỳ đã cập nhật** |
| Cần xác nhận một replica cụ thể | Kiểm tra state/offset của replica đó bằng cơ chế được kiểm thử; WAIT không trả ID |
| Tính nhất quán mạnh qua failover | Xem xét nguồn dữ liệu/kiến trúc có bảo đảm phù hợp, không chỉ WAIT |

Kể cả sau WAIT, một read từ replica đang lag hoặc một node vừa restart có thể thấy trạng thái cũ. Đặc biệt khi topology thay đổi, "ít nhất một replica đã ACK" không phải bảo đảm đọc nhất quán trên mọi endpoint.

### 7.2. Read-only replica không tự trở thành strongly consistent

Redis replicas có thể phục vụ read-only traffic theo cấu hình, nhưng replica reads về cơ bản gắn với replication lag. WAIT không thay đổi bản chất đó trên tất cả replica. Hãy đánh giá tính nhất quán theo **đường đọc thực tế**, không chỉ đường ghi.

## 8. WAIT không đồng nghĩa fsync của AOF hoặc RDB

Redis cung cấp persistence thông qua RDB và AOF; ACK replication là một mốc **khác** với ghi bền vững lên ổ đĩa.

```text
Primary:
  xử lý SET -> truyền replication stream -> trả OK

Replica:
  nhận/áp dụng thay đổi -> gửi ACK replication offset
  [có thể còn chờ ghi/fdatasync/fsync tùy AOF và OS]
```

Vì vậy `WAIT 2 1000` có thể đạt hai ACK dù:

- Các replica đang dùng AOF `appendfsync everysec`, chưa fsync phần ghi cuối.
- Replica không bật AOF/RDB phù hợp cho recovery mong muốn.
- Ổ đĩa hoặc node bị mất dữ liệu sau ACK.
- Failover chưa chọn replica đã xác nhận.

| Mốc | Bằng chứng nhận được | Không tự bảo đảm |
| --- | --- | --- |
| `SET` trả `OK` | Primary đã báo ghi thành công | Replica đã áp dụng, fsync, failover giữ lại |
| `WAIT` trả đủ | Đủ replica ACK mốc replication của client | fsync trên replica, consensus, transaction xuyên node |
| AOF fsync | Một mốc bền vững trên storage của node theo cấu hình/cơ chế | Mọi replica có dữ liệu, bảo đảm phần cứng tuyệt đối |
| Backup/restore test | Có bằng chứng phục hồi một bộ dữ liệu theo quy trình | Zero RPO cho mọi sự cố tương lai |

### 8.1. Ví dụ rủi ro mất điện

```text
T0: SET order:42 paid -> OK
T1: R1 nhận write và ACK -> WAIT 1 trả 1
T2: R1 chưa fsync thay đổi (AOF everysec)
T3: Primary và R1 đều mất điện đột ngột
T4: Khôi phục có thể chỉ còn dữ liệu cũ
```

Trường hợp minh họa không có nghĩa Redis chắc chắn mất dữ liệu ở mỗi lần mất điện; nó chứng minh **ACK trong RAM khác ACK bền vững trên ổ đĩa**.

## 9. WAITAOF: công cụ khác dành cho xác nhận fsync

Trong những phiên bản Redis có hỗ trợ, đặc biệt từ **Redis 7.2**, lệnh **`WAITAOF`** cung cấp khả năng chờ các ghi AOF liên quan được đồng bộ trên **local primary** và/hoặc số replica yêu cầu.

Cú pháp:

```text
WAITAOF numlocal numreplicas timeout
```

Trong đó:

- `numlocal`: yêu cầu trạng thái AOF fsync ở node local, thường là `0` hoặc `1`.
- `numreplicas`: số replica cần xác nhận đã fsync thay đổi tương ứng qua AOF.
- `timeout`: mili giây.
- Reply cung cấp **hai con số** về mức fsync local và replica đã đạt, không đơn thuần là integer một phần tử như WAIT.

Ví dụ **chỉ minh họa**, phụ thuộc phiên bản, cấu hình AOF và quyền:

```redis
SET lab:repl:006:durable yes
WAITAOF 1 1 1000
```

Khi hệ thống và storage đáp ứng điều kiện, kết quả có thể tương đương hai số `1` cho local và `1` cho replicas. Nhưng nếu AOF chưa được bật hoặc endpoint không hỗ trợ, lệnh có thể báo lỗi hay không đạt chỉ tiêu.

### 9.1. WAIT và WAITAOF khác nhau thế nào?

| Tiêu chí | `WAIT` | `WAITAOF` |
| --- | --- | --- |
| Mục tiêu | ACK **replication offset** | ACK **AOF fsync** theo khả năng hỗ trợ |
| Tham số | `numreplicas timeout` | `numlocal numreplicas timeout` |
| Reply | Một số replica ACK | Số local và số replica fsync được ghi nhận |
| Phụ thuộc AOF bật? | Không trực tiếp | Có liên quan đến AOF và hỗ trợ phiên bản |
| Kiểm soát failover đồng thuận? | Không | **Không** |
| Có tự tạo distributed transaction? | Không | Không |
| Tính sẵn có | Từ nhiều phiên bản Redis trước đây | Redis 7.2+ khi được triển khai hỗ trợ |

**WAITAOF cũng không biến Redis thành cơ sở dữ liệu đồng thuận hoặc bảo đảm “không bao giờ mất dữ liệu”.** Fsync có giới hạn do hệ điều hành, thiết bị lưu trữ, lỗi đồng thời và quy trình failover/restore. Hãy kiểm chứng khả năng endpoint thực tế, đừng chỉ dựa vào tên phiên bản.

### 9.2. Không gọi WAITAOF như một bản thay thế mặc định

Nếu workload chỉ cần cache có thể xây lại, tăng số lần chờ fsync trên mỗi request thường không đáng chi phí. Nếu workload là sổ thanh toán cần độ bền và giao dịch mạnh, ngay cả `WAITAOF` cũng chưa đủ thay thế một hệ thống lưu trữ có transaction/consensus phù hợp.

## 10. WAIT và cấu hình min-replicas-to-write

Redis có một cơ chế khác:

```text
min-replicas-to-write 1
min-replicas-max-lag 10
```

Những cấu hình này cho phép primary **từ chối ghi khi không có đủ số replica được xem là tương đối cập nhật** theo tiêu chí lag, tùy phiên bản và trạng thái hệ thống.

**Điều quan trọng:** đây là một điều kiện về **tình trạng kết nối/lag replica trước khi cho phép các ghi**, không phải bằng chứng rằng **mỗi ghi cụ thể** đã được những replica đó ACK.

| Cơ chế | Câu hỏi được trả lời |
| --- | --- |
| `min-replicas-to-write` + `min-replicas-max-lag` | Có đủ replica tương đối khỏe để primary **tiếp tục nhận write** không? |
| `WAIT N T` | Những write trước đó của **kết nối này** đã được ít nhất N replica ACK tới offset tương ứng chưa? |
| `WAITAOF` | Mốc fsync AOF local/replica tương ứng đã đạt chưa theo cơ chế hỗ trợ? |

### 10.1. Không coi min-replicas là quorum consensus

Cấu hình này hữu ích để hạn chế primary tiếp tục nhận ghi khi cluster bị cô lập với replica, nhưng không có thuật toán commit đa số bảo đảm mọi ghi đã được replicate trước khi primary báo thành công.

Thời điểm cập nhật lag và trạng thái mạng có thể tạo cửa sổ sai khác. Nếu ứng dụng cần kiểm chứng riêng một lần ghi, dùng cơ chế tương ứng và xử lý kết quả trên mỗi operation, không chỉ đọc cấu hình Redis.

### 10.2. Cẩn trọng khi điều chỉnh cấu hình

Các dòng trên là **ví dụ nội dung redis.conf**. Không thay đổi runtime configuration của production để thực hành nếu chưa có quyền và kế hoạch giảm thiểu rủi ro. Việc đặt min-replicas quá cao có thể làm Redis **từ chối write khi replica gặp sự cố**, tác động trực tiếp đến availability.

## 11. WAIT sau MULTI/EXEC, pipeline và Lua

Nhiều thao tác có thể được gom bằng transaction hoặc script, nhưng vẫn cần xác định rõ nơi đặt `WAIT` để đạt mục tiêu.

### 11.1. Sau EXEC trên cùng kết nối

```redis
MULTI
SET lab:repl:006:a A
INCR lab:repl:006:counter
EXEC
WAIT 1 1000
```

Với cùng một client connection trên primary, `WAIT` **sau `EXEC`** là mẫu dễ hiểu: nó quan sát replication offset gắn với những ghi đã chạy trong transaction đó (và các ghi trước đó thuộc cùng kết nối cần được theo dõi).

**Không có rollback:** nếu `WAIT` trả `0`, các lệnh trong `EXEC` không tự được hủy. Nếu một lệnh trong `EXEC` trả lỗi runtime, transaction Redis cũng không tự undo các lệnh thành công khác.

### 11.2. WAIT nằm bên trong MULTI/Lua không có ý nghĩa chờ như kỳ vọng

Trên những phiên bản Redis hiện đại có hỗ trợ gọi `WAIT` trong ngữ cảnh không được phép blocking (như transaction hoặc script), `WAIT` có thể **trả ngay số ACK đã hiện có** thay vì chờ đủ thời gian `timeout`.

Vì vậy không nên thiết kế:

```redis
MULTI
SET k v
WAIT 1 1000
EXEC
```

và giả định `WAIT` trong transaction sẽ thật sự trì hoãn commit cho tới khi một replica bắt kịp. Mẫu đúng hướng là **thực hiện ghi/EXEC, rồi gọi WAIT bên ngoài** trên cùng kết nối.

Với Lua/Redis Functions cũng vậy: để quan sát ACK của những write từ script, hãy gọi `WAIT` **sau khi `EVAL`/`FCALL` trả kết quả**, trên session/connection phù hợp, thay vì cố tạo một lời chờ đồng bộ bên trong script.

### 11.3. Pipeline không phải transaction

Nếu Java queue:

```text
SET key1 v1
SET key2 v2
WAIT 2 1000
```

trên **cùng connection**, được gửi đúng thứ tự và lệnh WAIT thực sự chạy sau hai write, nó có thể chờ các offset liên quan. Tuy nhiên cần phân biệt:

- Pipeline **không** bảo đảm hai lệnh ghi là một transaction.
- Nếu một write báo lỗi, không nên giả định toàn batch thành công chỉ vì WAIT sau đó đạt mục tiêu.
- Java client có thể dùng nhiều node/connection trong Redis Cluster; bảo đảm **cùng connection/primary** phải được kiểm tra.
- Nếu timeout/mất kết nối trước khi nhận reply của từng lệnh, trạng thái của các lệnh có thể **UNKNOWN**; WAIT không biến chúng thành đã xử lý thành công.

## 12. Redis Cluster: WAIT chỉ có phạm vi theo primary của shard

Redis Cluster chia 16.384 hash slots giữa các primary. Mỗi primary có luồng replication riêng cho các replica thuộc shard của nó.

Giả sử:

```text
Shard A: Primary A -> Replica A1, A2
Shard B: Primary B -> Replica B1, B2
```

Lệnh `SET order:{tenant42:order7}:state paid` được route tới primary sở hữu hash slot của key đó. `WAIT 1 1000` muốn chờ ghi này phải chạy **đúng kết nối/primary tương ứng**, không phải trên một node ngẫu nhiên khác trong cluster.

### 12.1. WAIT trên node khác có thể gây hiểu nhầm

```text
Java client:
  SET key ở Primary A
  WAIT 1 1000 ở Primary B
```

Kết quả WAIT trên B **không chứng minh** write của A đã nhân bản. Hai primary có replication offset và danh sách replica khác nhau.

### 12.2. Một batch nhiều slot

Nếu ứng dụng ghi hai key thuộc hai primary khác nhau:

```text
SET keyA -> Primary A
SET keyB -> Primary B
```

Không có một lệnh `WAIT` duy nhất trên một node bất kỳ cung cấp **quorum ACK toàn cluster** cho cả hai write. Cần:

1. Xác định từng primary/slot có write.
2. Giữ connection/session tương ứng với các write trên từng node.
3. Chờ/đánh giá ACK **riêng từng primary** theo yêu cầu.
4. Chấp nhận rằng đây **không phải transaction nguyên tử giữa hai shard**.

### 12.3. Hash tag không phải giải pháp cho mọi bài toán

Key cùng hash tag:

```text
order:{tenant42:order7}:status
order:{tenant42:order7}:counter
```

thường vào cùng slot, thuận tiện cho transaction hoặc script multi-key trong Cluster. Nhưng gom quá nhiều dữ liệu vào cùng một slot có thể tạo **hot slot**. Đừng thay thiết kế sharding chỉ để mọi write dùng một `WAIT` nếu nghiệp vụ không thật sự cần cùng phạm vi.

## 13. Demo nhanh trên Redis có sẵn replica

Giả sử đã có một primary và tối thiểu một replica đang hoạt động. Trên primary, kiểm tra topology:

```bash
redis-cli INFO replication
```

Các thông tin thường gặp:

```text
role:master
connected_slaves:2
master_repl_offset:...
slave0:ip=...,port=...,state=online,offset=...,lag=...
slave1:ip=...,port=...,state=online,offset=...,lag=...
```

Đây là **mẫu đầu ra minh họa**. Redis có thể dùng tên trường `master/slave` lịch sử trong `INFO` dù bài học dùng khái niệm primary/replica; số trường thay đổi theo phiên bản.

### 13.1. Dùng cùng kết nối tương tác

```bash
redis-cli
```

Trong phiên:

```redis
SET lab:repl:006:status updated
WAIT 1 1000
GET lab:repl:006:status
```

Nếu replica đang online và bắt kịp, `WAIT` có thể trả `1` hoặc lớn hơn nếu có nhiều replica ACK. **Đừng viết test bắt buộc kết quả bằng đúng `1`** nếu topology có nhiều replica; điều kiện cần là `ackCount >= target`.

### 13.2. Số ACK không phải số replica được cấu hình

Nếu `INFO replication` có `connected_slaves:2`, `WAIT 2 500` vẫn có thể trả `1` khi một replica chậm, hoặc `0` khi không ACK kịp. Phân biệt:

- Replica đang được primary liệt kê.
- Replica thực sự online/bắt kịp.
- Replica đã ACK offset cần thiết **trong cửa sổ WAIT**.

Không coi `connected_slaves` là một chỉ số đủ để đánh giá durability của một operation.

## 14. Docker lab: dựng một primary và hai replica

Lab này **chỉ là hướng dẫn thực hành**; không cần chạy công cụ hoặc tạo file trong workspace bài học. Các lệnh Docker phải được thực hiện trên máy thử nghiệm được phép, với tên container/network riêng biệt.

### 14.1. Tạo network và primary

```bash
docker network create redis-wait-lab

docker run -d --name redis-wait-primary \
  --network redis-wait-lab -p 16379:6379 \
  redis:7.4 redis-server --appendonly yes
```

`redis:7.4` chỉ là tag minh họa cho lab Redis 7.x, không phải yêu cầu sử dụng bản mới nhất. Không dùng image hoặc cổng mà môi trường của bạn không cho phép.

### 14.2. Tạo hai replica

```bash
docker run -d --name redis-wait-r1 \
  --network redis-wait-lab -p 16380:6379 \
  redis:7.4 redis-server --replicaof redis-wait-primary 6379

docker run -d --name redis-wait-r2 \
  --network redis-wait-lab -p 16381:6379 \
  redis:7.4 redis-server --replicaof redis-wait-primary 6379
```

Các container cùng mạng Docker nên có thể phân giải tên `redis-wait-primary` qua DNS mạng đó. Nếu một replica chưa online, đợi replication hoàn thành **trước khi kiểm tra phản hồi WAIT**, thay vì suy lỗi từ một replica còn đang full sync.

### 14.3. Kiểm tra trạng thái

```bash
docker exec redis-wait-primary redis-cli INFO replication
docker exec redis-wait-r1 redis-cli INFO replication
docker exec redis-wait-r2 redis-cli INFO replication
```

Trên primary mong đợi `connected_slaves:2` và các replica báo trạng thái online khi đã đồng bộ xong. Trên replica có thể thấy `role:slave`, `master_link_status:up`, offset liên quan.

### 14.4. Thực hành WAIT đúng connection

Mở phiên redis-cli **tương tác** trên primary:

```bash
docker exec -it redis-wait-primary redis-cli
```

Gõ trong phiên đó:

```redis
SET lab:repl:006:counter 1
WAIT 2 1000
GET lab:repl:006:counter
```

Khi cả hai replica khỏe, kết quả WAIT có thể đạt `2`. Nếu không, hãy kiểm tra `INFO replication` và replication lag. Không ép kết quả bằng cách gửi lại `INCR` nhiều lần.

### 14.5. Thử thiếu replica

**Trong lab riêng**, dừng replica thứ hai:

```bash
docker stop redis-wait-r2
docker exec redis-wait-primary redis-cli INFO replication
```

Trên phiên primary còn hoạt động, thử:

```redis
SET lab:repl:006:counter 2
WAIT 2 500
GET lab:repl:006:counter
```

Trong điều kiện chỉ còn một replica online/bắt kịp, WAIT thường trả `1` sau khoảng timeout; key trên primary vẫn là `2`. **Kết quả thực tế phụ thuộc trạng thái kết nối và thời điểm lab**, nên ghi nhận con số thật và giải thích thay vì khẳng định mọi lần chạy đều trả cùng số.

### 14.6. Khởi động lại replica và kiểm tra

```bash
docker start redis-wait-r2
docker exec redis-wait-primary redis-cli INFO replication
```

Sau khi replica thứ hai đồng bộ lại, thử một lần ghi mới và `WAIT 2 1000` trên **cùng phiên redis-cli** với ghi đó. Không dùng kết quả WAIT trong một session mới để suy chính xác tình trạng ghi cũ từ session trước.

### 14.7. Dọn tài nguyên lab

```bash
docker stop redis-wait-r2 redis-wait-r1 redis-wait-primary
docker rm redis-wait-r2 redis-wait-r1 redis-wait-primary
docker network rm redis-wait-lab
```

Chỉ chạy sau khi xác minh các tên Docker trên thuộc **lab của bạn**. Không chạy xóa container/network production; không dùng `FLUSHDB`/`FLUSHALL` trên Redis dùng chung.

## 15. Spring Data Redis: ghi và WAIT trên cùng RedisConnection

Ví dụ sau dùng một `RedisCallback` để giữ cùng `RedisConnection` trong phạm vi thao tác. Nó áp dụng tốt nhất cho **Redis standalone hoặc một primary endpoint cụ thể**; với Redis Cluster cần thêm adapter/routing có khả năng ghim đúng primary.

```java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ReplicationWaitService {
    private final StringRedisTemplate redis;

    public ReplicationWaitService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] bytes(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    public record WriteAck(boolean writeSucceeded,
                           long replicasAcknowledged,
                           boolean replicationTargetMet) {}

    public WriteAck setAndWait(String key, String value,
                               int requiredReplicas, long timeoutMillis) {
        if (requiredReplicas < 0 || timeoutMillis < 0) {
            throw new IllegalArgumentException("Invalid WAIT parameters");
        }
        return redis.execute((RedisCallback<WriteAck>) connection -> {
            // Cùng connection cho SET và WAIT; không dùng template calls
            // riêng lẻ có thể lấy connection khác từ pool.
            Boolean written = connection.stringCommands().set(
                bytes(key), bytes(value));

            if (!Boolean.TRUE.equals(written)) {
                throw new IllegalStateException(
                    "SET was not confirmed successful");
            }

            Object reply = connection.execute(
                "WAIT",
                bytes(Integer.toString(requiredReplicas)),
                bytes(Long.toString(timeoutMillis))
            );
            if (!(reply instanceof Number number)) {
                throw new IllegalStateException(
                    "Unexpected WAIT response");
            }

            long ackCount = number.longValue();
            return new WriteAck(true, ackCount,
                                ackCount >= requiredReplicas);
        });
    }
}
```

**Điều kiện và giới hạn của code:**

- Dùng Java hỗ trợ `record` và pattern matching `instanceof`; cần điều chỉnh nếu dự án dùng Java cũ.
- `connection.stringCommands().set` và raw `execute("WAIT", ...)` phải được xác minh với **phiên bản Spring Data Redis/Lettuce/Jedis** thực tế; không bảo đảm proxy hoặc cluster client bất kỳ định tuyến đúng.
- `RedisCallback` sử dụng connection trong callback; điều quan trọng là không tách `SET` và `WAIT` thành hai callback trên pool.
- Ví dụ chỉ xử lý đường **đã nhận phản hồi thành công**. Trong production phải phân loại exception ghi/WAIT, mất kết nối, timeout và outcome UNKNOWN.
- `replicationTargetMet=false` **không xóa lại key** vừa ghi. Nó cho biết mục tiêu replica ACK chưa đạt.
- Không suy `writeSucceeded=true` là dữ liệu đã fsync hoặc sẽ tồn tại qua mọi failover.

### 15.1. Điều chỉnh cho Redis Cluster

`SET` trên một key trong Cluster có thể được client route đến primary của slot tương ứng. `WAIT` không có tên key, nên việc gửi nó qua một connection abstraction chung **không chắc** đi tới chính primary ấy.

Nếu dùng Cluster:

1. Tính slot từ key.
2. Chọn primary đang sở hữu slot.
3. Dùng connection cụ thể tới primary đó để ghi và WAIT.
4. Khi gặp `MOVED`/`ASK`, topology change hoặc failover, xử lý lại toàn bộ khả năng commit/ACK của operation.
5. Không nối response của `WAIT` trên node khác với write ở node ban đầu.

**Không mặc định** ví dụ `RedisCallback` ở trên là triển khai Cluster-safe chỉ vì `RedisTemplate` có Cluster support. Cần integration test với topology và client thực tế.

## 16. Mô hình kết quả cho nghiệp vụ: không dùng một boolean

Một API ghi trả `true`/`false` không đủ diễn đạt tất cả các tình huống khi có `WAIT`.

Đề xuất:

```text
WRITE_FAILED_CONFIRMED
WRITE_APPLIED_ACK_TARGET_MET
WRITE_APPLIED_ACK_TARGET_NOT_MET
WRITE_OUTCOME_UNKNOWN
ACK_OUTCOME_UNKNOWN_AFTER_WRITE
```

| Trạng thái | Khi nào dùng? | Cách ứng xử |
| --- | --- | --- |
| `WRITE_FAILED_CONFIRMED` | Redis trả lỗi ghi rõ ràng, không có write từ lệnh đó | Sửa lỗi hoặc xử lý theo chính sách |
| `WRITE_APPLIED_ACK_TARGET_MET` | Có reply ghi thành công và WAIT đủ ACK | Báo mức ACK đạt, không hứa fsync |
| `WRITE_APPLIED_ACK_TARGET_NOT_MET` | Ghi thành công, WAIT trả số thấp hơn target | Không rollback; lưu kết quả và đối soát nếu cần |
| `WRITE_OUTCOME_UNKNOWN` | Mất reply của write hoặc kết nối khi ghi | Reconcile/idempotency trước retry |
| `ACK_OUTCOME_UNKNOWN_AFTER_WRITE` | Đã biết write thành công nhưng mất reply WAIT | Không rõ ACK của WAIT, nhưng ghi không tự bị undo |

### 16.1. Ví dụ trạng thái HTTP/API

Một API cập nhật cache có thể chấp nhận `WAIT` thấp hơn target và ghi metric cảnh báo. Một API nghiệp vụ quan trọng có thể yêu cầu độ bền cao hơn và **không công bố “durable committed”** cho tới khi các điều kiện khác được xác minh.

Không có mã HTTP duy nhất đúng cho mọi domain. Điều quan trọng là **định nghĩa rõ hợp đồng phản hồi** và tránh trả “thất bại hoàn toàn, hãy thử lại” khi write thật ra đã áp dụng.

### 16.2. Idempotency khi thử lại

```text
operationId = payment-123
intent = "mark payment completed"
SET payment:123 status=completed
WAIT 1 500 -> 0
```

Nếu retry toàn bộ thao tác mà không kiểm tra operation ID/phiên bản, có thể ghi đè trạng thái mới hoặc lặp tác động. Với `INCR`/`XADD`/`LPUSH`, rủi ro duplicate rõ hơn.

Thiết kế an toàn hơn dùng:

- Operation ID duy nhất và marker/trạng thái idempotency.
- Lệnh cập nhật có điều kiện hoặc Lua/Function khi cần kiểm tra và ghi nguyên tử.
- Nguồn sự thật nghiệp vụ có transaction/unique constraint khi dữ liệu quan trọng.
- Reconciliation định kỳ khi phát hiện write ACK chưa đạt hoặc client mất phản hồi.

## 17. WAIT không tạo exactly-once và không thay thế transaction

Ba khái niệm cần tách:

1. **Atomicity của thao tác**: một lệnh `INCR` hoặc một Lua script có thể thực thi nguyên tử trong phạm vi Redis primary.
2. **Replication acknowledgement**: `WAIT` nói bao nhiêu replica đã ACK một vị trí trong replication stream.
3. **Exactly-once nghiệp vụ**: một yêu cầu như “trừ tiền đúng một lần” cần xử lý idempotency, duplicate requests, DB transactions và lỗi đa hệ thống.

`WAIT` chỉ nằm ở tầng thứ hai.

### 17.1. Ví dụ sai

```text
INCR orders:processed
WAIT 2 1000 -> 1
HTTP 500 -> client retry
INCR orders:processed
WAIT 2 1000 -> 2
```

Counter có thể đã tăng **hai lần** mặc dù ứng dụng nghĩ đã “đợi replication” sau mỗi lần. `WAIT` không giúp nhận ra hai lệnh `INCR` thuộc cùng operation nghiệp vụ.

### 17.2. Ví dụ đúng hướng

```text
requestId = "evt-42"
Lua:
  if processedRequestId exists:
    return previousResult
  validate request
  apply increment once
  store processedRequestId and result
EVAL -> result
WAIT target timeout
```

Script vẫn phải tuân thủ key declaration/Cluster same-slot, retention marker và xử lý lỗi runtime. `WAIT` chỉ là bước quan sát ACK **sau** thao tác đã được thực thi, không giải quyết idempotency một mình.

## 18. Hiệu năng: WAIT tăng độ trễ và giảm throughput ra sao?

Redis pipelining thường làm giảm thời gian chờ RTT theo lô. `WAIT` lại cố ý thêm một rào chờ để các replica bắt kịp một mốc replication.

Thời gian phục vụ một request có thể bao gồm:

```text
request latency
  = thời gian xử lý ghi trên primary
  + thời gian truyền/áp dụng tới replica
  + thời gian ACK quay lại primary
  + chi phí client/queue/scheduler
```

Mô hình này chỉ là khái niệm; các bước có thể chồng lấp theo thứ tự mạng, buffering và tải server.

### 18.1. Target càng cao, càng dễ chờ lâu

| Thiết kế | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Không WAIT | Latency ghi thấp, đơn giản | Replica có thể chưa bắt kịp khi client nhận OK |
| `WAIT 1 100` | Tăng khả năng ít nhất 1 replica nhận ghi | Có thêm tail latency và nguy cơ không đủ ACK |
| `WAIT 2 1000` | Yêu cầu 2 replica ACK, nếu có đủ replica | Chậm hơn khi replica yếu/thiếu |
| `WAIT 2 0` | Không đặt timeout chờ trong ngữ cảnh block | Có thể chờ vô hạn và gây cạn pool |
| `WAITAOF` | Xác nhận thêm mốc AOF fsync theo khả năng hỗ trợ | I/O/latency, không miễn nhiễm lỗi |

**Đừng chọn timeout chỉ bằng cảm giác.** Cần benchmark RTT đến replica, độ trễ p50/p95/p99, tốc độ ghi, khả năng replica bị gián đoạn và mức RPO chấp nhận được.

### 18.2. Chờ theo batch khi nghiệp vụ cho phép

Nếu một client connection gửi nhiều write tuần tự rồi mới `WAIT`, nó có thể chờ replication tới offset cuối, qua đó bao hàm các write trước đó của cùng kết nối.

```text
Connection A:
  SET cache:a v1
  SET cache:b v2
  SET cache:c v3
  WAIT 1 500
```

Điều này có thể tiết kiệm chi phí chờ so với WAIT sau từng lệnh. Tuy nhiên:

- Không tạo transaction nguyên tử cho batch.
- Nếu một lệnh lỗi, phải xử lý kết quả riêng.
- Khi kết nối mất trước WAIT, outcome một số write có thể không rõ.
- Trong Cluster, phải tách batch theo primary/connection.
- Một ACK ở offset cuối không chứng minh từng write là nghiệp vụ thành công, chỉ nói về replication stream đã xử lý.

## 19. Quan sát và chẩn đoán replica ACK

### 19.1. INFO replication

```bash
redis-cli INFO replication
```

Thông tin hữu ích:

- Role của node: primary/replica.
- Số replica được primary biết tới (`connected_slaves` ở các phiên bản thường gặp).
- Trạng thái `online` hoặc syncing của từng replica.
- Primary replication offset (`master_repl_offset`).
- Offset/lag và liên kết tới primary của replica.

Một số trường hiển thị có tên lịch sử `master`/`slave`. Không sử dụng tên trường như bằng chứng phiên bản cụ thể nếu chưa kiểm tra server đang chạy.

### 19.2. INFO persistence

```bash
redis-cli INFO persistence
```

Thông tin này giúp xem AOF/RDB trạng thái nào đang bật/đang lỗi, hỗ trợ phân biệt:

- `WAIT` thiếu ACK vì replication lag.
- Ghi/khôi phục bị ảnh hưởng bởi lỗi storage.
- AOF fsync chưa ổn hoặc rewrite đang gây tải I/O.

**Không coi `INFO persistence` là bằng chứng mỗi write cụ thể đã fsync**. Với yêu cầu đó phải sử dụng cơ chế được hỗ trợ và kết quả per-operation tương ứng.

### 19.3. Những metric ứng dụng cần đo

| Metric gợi ý | Vì sao cần |
| --- | --- |
| `redis_wait_requests_total` | Tần suất WAIT được dùng |
| `redis_wait_target_replicas` | Mục tiêu ACK từng request |
| `redis_wait_ack_count` | Số ACK thật nhận được |
| `redis_wait_below_target_total` | Tỷ lệ không đạt chỉ tiêu |
| `redis_wait_latency_ms` | p50/p95/p99 latency WAIT |
| `redis_write_unknown_total` | Ghi mất phản hồi |
| `redis_ack_unknown_total` | WAIT mất phản hồi sau ghi thành công |
| `replication_lag_bytes` | Khoảng cách offset giữa primary/replica |
| `replication_link_down_total` | Mất liên kết replication |
| `reconciliation_pending` | Các operation cần đối soát |

Các tên trên là **đề xuất metric của ứng dụng**, không phải field mặc định có sẵn trong Redis. Không log mật khẩu, token, nội dung PII hoặc toàn bộ key chứa thông tin nhạy cảm khi ghi metric.

## 20. Runbook khi WAIT liên tục trả ít replica

Giả sử ứng dụng yêu cầu `WAIT 2 500` nhưng nhiều lần nhận `1` hoặc `0`:

1. **Xác nhận topology**: primary có bao nhiêu replica đang online? Có replica nào đang full sync/restart?
2. **Đúng connection không?** Ghi và WAIT có đi qua cùng kết nối tới đúng primary không?
3. **Đúng cluster shard không?** WAIT có bị gửi sang node khác do routing trong client Java không?
4. **Đúng timeout không?** `500` là mili giây; có quá ngắn so với RTT/lag thực tế?
5. **Kiểm tra network**: packet loss, jitter, sự cố DNS/proxy/TLS, giới hạn băng thông.
6. **Kiểm tra replica CPU/I/O**: node có bận loading/persistence, swap hoặc bị giới hạn tài nguyên không?
7. **Đọc INFO replication**: offset, lag, trạng thái link, sync; kiểm tra các replica được primary biết.
8. **Kiểm tra tải Redis**: spike write throughput, write amplification, backlog, large values.
9. **Phân loại ảnh hưởng nghiệp vụ**: viết thành công nhưng ACK thấp khác với command ghi lỗi.
10. **Đối soát và điều chỉnh**: xử lý operation chưa đạt ACK, cập nhật alert và capacity plan.

### 20.1. Không chữa bằng tăng timeout vô hạn

Nếu chỉ có 1 replica mà ứng dụng chờ 2, `WAIT 2 0` có thể chờ mãi. Hãy sửa topology hoặc chính sách mục tiêu; tăng timeout không tạo thêm replica.

### 20.2. Kiểm tra auto-reconnect của client

Driver có thể reconnect rồi gửi command mới trên một connection khác. Nếu dùng offset của session cũ mà không có bảo đảm đúng, `WAIT` mới không mang ý nghĩa của write cũ. Cần nhận diện rõ connection lifecycle và trạng thái commit UNKNOWN.

### 20.3. Giới hạn quyền trên managed Redis

`INFO replication`, `CONFIG GET` hoặc các command quản trị có thể bị ACL/nhà cung cấp hạn chế. Lỗi `NOPERM` không chứng minh Redis không có replica; dùng metric/provider API chính thức hoặc tài khoản quan sát được cấp quyền.

## 21. Các bài thực hành kiểm chứng

Những bài dưới đây dùng Redis lab có primary và replica được phép tạo/ngắt. **Không chủ động shutdown replica hay failover production** chỉ để xem phản hồi WAIT.

### Bài A — So sánh ghi không WAIT và có WAIT

Trên một kết nối redis-cli tương tác:

```redis
SET lab:repl:006:a A
WAIT 1 1000
GET lab:repl:006:a
```

Giải thích hai mốc: phản hồi của `SET` và phản hồi của `WAIT`; xác nhận nào mô tả replica, xác nhận nào mô tả primary?

### Bài B — WAIT với target cao hơn số replica

Trong lab có một replica online:

```redis
SET lab:repl:006:b B
WAIT 2 300
GET lab:repl:006:b
```

Kỳ vọng thường thấy: WAIT trả ít hơn `2`, còn key trên primary đã ghi thành công. Không đánh dấu toàn bộ thao tác “chưa từng xảy ra”.

### Bài C — So sánh WAIT sau cùng kết nối và hai kết nối

Chạy:

```bash
redis-cli SET lab:repl:006:c C
redis-cli WAIT 1 1000
```

Giải thích **vì sao đây không phải phép kiểm chứng đúng cho cặp ghi vừa làm**, bất kể reply WAIT là bao nhiêu. Sau đó dùng một phiên tương tác và đối chiếu.

### Bài D — Đọc từ hai replica

Sau một `SET` + `WAIT 1 1000` trên primary, đọc cùng key từ **cả R1 và R2**. Nếu hai replica khác nhau hoặc một replica offline, giải thích vì sao `WAIT 1` không hứa replica bất kỳ đều có dữ liệu tại thời điểm đọc.

### Bài E — WAIT sau MULTI/EXEC

```redis
MULTI
SET lab:repl:006:txn ready
INCR lab:repl:006:txn-count
EXEC
WAIT 1 1000
```

Đặt câu hỏi: `WAIT` thấp hơn target có rollback `EXEC` không? Có thể biết các lệnh trong `EXEC` đều thành công chỉ từ reply WAIT không?

### Bài F — Tình huống INCR và retry nguy hiểm

```text
INCR processed:orders -> 11
WAIT 2 500 -> 1
Java retry INCR -> 12
```

Viết một thiết kế có operation ID để không tăng hai lần khi business request giống nhau, và một cơ chế reconcile nếu ACK chưa đạt.

### Bài G — Cluster và hai primary

Trong Redis Cluster lab, xác định slot của:

```bash
redis-cli CLUSTER KEYSLOT 'order:{tenant42:order7}:state'
redis-cli CLUSTER KEYSLOT 'order:{tenant42:order8}:state'
```

Giả sử chúng nằm ở hai primary. Vẽ luồng connection/write/WAIT riêng cho hai shard và giải thích vì sao một WAIT ở primary A không xác nhận write ở B.

### Bài H — Phân tích durability khi mất điện

Cho hai cấu hình:

```text
Scenario 1: WAIT 2 1000, replica AOF appendfsync everysec
Scenario 2: WAITAOF 1 1 1000, Redis hỗ trợ và AOF bật
```

So sánh mức xác nhận, chi phí I/O/latency và lý do không thể gọi cả hai là “zero data loss tuyệt đối”. Không cố tình mất điện trên máy dùng chung để kiểm tra.

### Bài I — Đọc INFO replication và metric

```bash
redis-cli INFO replication
redis-cli INFO persistence
```

Ghi số replica online, offsets và trạng thái AOF/RDB. Đối chiếu với kết quả `WAIT 2 500` trong session phù hợp. Vì sao `connected_slaves=2` vẫn có thể nhận `WAIT=1`?

### Bài J — Cleanup đúng namespace lab

Chỉ xóa những key chắc chắn thuộc lab và do bạn tạo:

```bash
redis-cli DEL lab:repl:006:demo lab:repl:006:status lab:repl:006:counter lab:repl:006:a lab:repl:006:b lab:repl:006:c lab:repl:006:txn lab:repl:006:txn-count
```

Không dùng `FLUSHDB`/`FLUSHALL` hay thay đổi replica production để cleanup. Nếu đã tạo Docker lab ở mục 14, dọn đúng các container/network của lab theo bước đã mô tả.

## 22. Những lỗi hiểu sai thường gặp

| Nhận định sai | Điều đúng |
| --- | --- |
| “SET trả OK tức là các replica đã lưu dữ liệu.” | Replication thường bất đồng bộ |
| “WAIT trả OK hoặc FAILED.” | WAIT trả **số replica ACK thực tế** |
| “WAIT 2 500 trả 1 tức là SET thất bại.” | Ghi có thể đã thành công; chỉ mục tiêu ACK chưa đạt |
| “WAIT thấp hơn mục tiêu sẽ rollback write.” | WAIT **không rollback** |
| “WAIT đảm bảo các replica đã fsync AOF.” | Nó kiểm tra **replication ACK**, không phải disk fsync |
| “Có 2 replica online thì WAIT 2 luôn trả 2.” | Replica có thể chưa ACK tới offset cần thiết |
| “timeout=0 nghĩa là không chờ.” | Trong ngữ cảnh blocking, nó nghĩa là có thể **chờ vô hạn** |
| “WAIT dùng key name để tìm write cần đợi.” | WAIT dùng trạng thái offset của **client connection** |
| “Hai lời gọi redis-cli riêng vẫn là cùng connection.” | Mỗi tiến trình thường mở kết nối mới |
| “RedisTemplate.set rồi RedisTemplate.WAIT riêng luôn đúng.” | Pool có thể dùng connection khác |
| “WAIT trả 1 thì đọc replica bất kỳ cũng chắc chắn mới.” | WAIT không trả ID của replica đã ACK |
| “WAIT 1 là đủ bảo vệ mọi tình huống failover.” | Failover có thể chọn replica khác, ACK không fsync |
| “WAIT là distributed consensus/quorum commit.” | Không có các bảo đảm đó |
| “WAITAOF giống WAIT nhưng chỉ đổi tên.” | WAITAOF liên quan **fsync local/replica** |
| “min-replicas-to-write xác nhận từng write đã tới replica.” | Đây là điều kiện nhận write dựa trên trạng thái replica |
| “WAIT bên trong MULTI chắc chắn block đúng timeout.” | Trong ngữ cảnh không blocking có thể trả ngay |
| “WAIT sau EXEC làm MULTI rollback nếu thiếu replica.” | EXEC đã chạy; WAIT chỉ chờ ACK |
| “WAIT ở primary A xác nhận write trên primary B.” | Replication offsets tách theo shard |
| “WAIT đạt target là mỗi write nghiệp vụ thành công.” | Phải kiểm tra reply của các write riêng |
| “Driver reconnect rồi WAIT được cho write của connection cũ.” | Mốc offset theo connection không được tự suy nối tiếp |
| “WAIT giải quyết exactly-once.” | Cần idempotency/operation ID riêng |
| “Tăng timeout sẽ giải quyết khi thiếu số replica vật lý.” | Không thể tạo thêm replica bằng timeout |
| “WAIT đủ ACK chứng minh dữ liệu trên mọi replica đã backup.” | ACK không phải backup/restore proof |
| “WAIT không ảnh hưởng latency.” | Nó có thể chờ network/replica, ảnh hưởng p99 |

## 23. Câu hỏi tự kiểm tra và tình huống thiết kế

1. Redis primary trả `OK` cho `SET` trước khi replica nhận thay đổi có thể xảy ra không? Vì sao?
2. Viết cú pháp `WAIT` và giải thích đơn vị của `timeout`.
3. `WAIT 2 500` trả `1`: ứng dụng biết chắc điều gì và chưa biết điều gì?
4. Vì sao `WAIT` cần được gọi trên cùng client connection đã thực hiện ghi?
5. Hai lệnh `redis-cli SET...` và `redis-cli WAIT...` trong hai tiến trình có phải một mẫu kiểm thử hợp lệ cho replication offset của ghi đầu không?
6. `timeout=0` có nghĩa gì trong ngữ cảnh WAIT có thể block? Rủi ro đối với Java connection pool là gì?
7. Primary có 3 replica online nhưng `WAIT 2 100` trả 1. Có phải Redis bị lỗi logic không?
8. ACK replication offset của replica có phải chứng cứ dữ liệu đã fsync trên ổ đĩa không?
9. Phân biệt `WAIT` và `WAITAOF` về phạm vi, phiên bản và reply.
10. `min-replicas-to-write 1` khác `WAIT 1 1000` ở điểm nào?
11. WAIT trả đủ 2 nhưng primary và cả hai replica cùng mất điện trước fsync. Dữ liệu có thể mất không?
12. WAIT trả 1, sau đó failover promote một replica khác chưa theo kịp. Điều gì có thể xảy ra?
13. Sau `WAIT 1`, ứng dụng đọc từ một replica bất kỳ: có bảo đảm read-your-write không?
14. Tại sao gọi `WAIT` sau `EXEC` trên cùng connection thường hợp lý hơn đặt WAIT trong transaction?
15. Nếu một lệnh trong `EXEC` lỗi runtime nhưng WAIT đạt 2, có được báo toàn bộ transaction nghiệp vụ thành công không?
16. Với pipeline gửi 100 write và một WAIT, những rủi ro nào còn tồn tại về lỗi từng lệnh và mất connection?
17. Redis Cluster có 3 primary; một WAIT trên primary A có xác nhận ghi của shard B/C không?
18. Mô tả cách dùng Redis Cluster-aware Java client để chờ ACK của write trên đúng primary/connection.
19. Trong Spring Data Redis, vì sao một `RedisCallback` bao gồm cả ghi và WAIT dễ kiểm soát hơn hai lời gọi độc lập?
20. Nếu kết nối mất sau khi primary thực hiện `INCR` nhưng trước reply WAIT, ứng dụng nên phân loại outcome và retry thế nào?
21. Nêu một thiết kế idempotency để không tăng bộ đếm xử lý đơn hai lần khi WAIT timeout.
22. Khi nào nên dùng WAIT theo batch thay vì từng lệnh? Mức rủi ro nào thay đổi?
23. Những metric nào thể hiện cả tỉ lệ WAIT thấp hơn target lẫn tình trạng replication lag?
24. Một API thanh toán có yêu cầu không mất dữ liệu: vì sao WAIT 2 chưa đủ thay thế DB transaction/consensus?
25. Bạn sẽ điều tra những gì nếu WAIT trên production bắt đầu trả 0 sau một đợt deploy Java?
26. Vì sao thay đổi số replica mục tiêu có thể làm tăng tail latency khi một replica chậm?
27. Làm thế nào kiểm thử an toàn phản hồi WAIT khi tắt một replica trong Docker lab?
28. Viết bảng trạng thái trả về API phân biệt **write đã áp dụng nhưng chưa đủ ACK** với **write chưa biết kết quả**.
29. Cấu hình AOF `appendfsync everysec` ảnh hưởng gì tới ý nghĩa của ACK replication khi mất điện?
30. Hãy đề xuất ngưỡng alert cho ACK thiếu và phản ứng vận hành nhưng không tự động retry các lệnh có tác dụng phụ.

**Ghi nhớ:** `WAIT numreplicas timeout` **không thực hiện ghi** và **không rollback**: nó đợi **số replica xác nhận replication offset liên quan đến những write trước đó của cùng client connection**, rồi trả về **số ACK thực tế**, có thể thấp hơn mục tiêu. ACK **không đồng nghĩa fsync, backup hay bảo đảm failover giữ dữ liệu**. Phải phân biệt `WAIT` với `WAITAOF`, các cấu hình giới hạn ghi theo replica và transaction nghiệp vụ. Trong Java dùng **cùng connection/primary** cho write và WAIT, kiểm tra từng reply, quản lý timeout/UNKNOWN và idempotency; với Redis Cluster phải xét từng shard riêng. `WAIT` là công cụ tăng độ tin cậy của replication, **không biến Redis replication bất đồng bộ thành consensus hoặc exactly-once**.
