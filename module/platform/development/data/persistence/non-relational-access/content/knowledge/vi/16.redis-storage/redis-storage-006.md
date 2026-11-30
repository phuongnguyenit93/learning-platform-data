# Xác nhận ghi, nhân bản và nguy cơ mất dữ liệu trong các tình huống sự cố

Một lệnh `SET progress:u42:l17 COMPLETED` trả `OK` chỉ xác nhận Redis đã xử lý lệnh theo ngữ nghĩa của kết nối và cấu hình hiện tại; **không mặc nhiên chứng minh** dữ liệu đã đến mọi replica, đã được `fsync` xuống đĩa hoặc sẽ tồn tại sau một lần failover. Nếu primary gặp sự cố ngay sau khi trả lời, một replica được bầu làm primary mới có thể **không chứa** cập nhật vừa được API thông báo thành công. Với thao tác như tăng điểm thưởng hoặc ghi trạng thái hoàn thành bài học, khác biệt giữa “đã nhận ACK” và “được bảo vệ bền vững” có thể quyết định tính đúng đắn của nghiệp vụ.

Bài học thuộc chương **Redis lưu trữ** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Trong phạm vi ứng dụng Java truy cập NoSQL (MongoDB, Redis, Cassandra, Neo4j), bài này đào sâu **xác nhận ghi, replication, persistence, failover và nguy cơ mất dữ liệu của Redis**, đồng thời chỉ ra cách dùng Lettuce, giới hạn retry và các biện pháp vận hành. Những cơ chế Redis như `WAIT`, `WAITAOF`, Redis Sentinel và Redis Cluster có những phạm vi riêng; không nên xem chúng là một transaction hoặc một cam kết durability tương đương của mọi hệ quản trị.

## 1. Phải xác định “ghi thành công” thành công ở tầng nào

Với một hệ phân tán, các mốc sau không giống nhau:

| Mốc | Điều đã xảy ra | Điều **chưa** được tự suy ra |
| --- | --- | --- |
| Java gửi command vào socket | Client đã chuẩn bị/đưa yêu cầu lên đường truyền | Redis đã nhận hay thực thi |
| Primary xử lý `SET` và trả `OK` | Thao tác được chấp nhận/thực thi trên primary theo ngữ nghĩa lệnh | Replica đã nhận, AOF đã `fsync`, dữ liệu tồn tại qua failover |
| Một hay nhiều replica xác nhận offset | Các replica đã xử lý luồng nhân bản tới mốc yêu cầu | Mọi replica đều cập nhật hoặc dữ liệu đã bền vững trên đĩa |
| Bản ghi AOF được xác nhận đồng bộ xuống đĩa trong phạm vi được hỗ trợ | Đã đạt một mốc bền vững lưu trữ cụ thể | Không có khả năng mất dữ liệu trong mọi kiểu lỗi phần cứng/restore |
| Dữ liệu được tìm thấy sau khi đổi primary/khởi động lại | Đường khôi phục cụ thể giữ được cập nhật đó | Cấu hình sẽ luôn bảo vệ được mọi lần ghi tương lai |

Một lần ghi còn có thể thay đổi nhiều **đơn vị dữ liệu nghiệp vụ**: cập nhật điểm Redis, tạo bản sự kiện MongoDB, ghi feed Cassandra và cập nhật graph Neo4j. **ACK của Redis không có nghĩa các kho dữ liệu khác đã commit.**

### 1.1. Bốn khái niệm thường bị lẫn

- **Acknowledgment:** phía gọi nhận tín hiệu một thao tác đã hoàn tất theo chính sách được yêu cầu.
- **Replication:** bản thay đổi được truyền và áp dụng lên các replica để hỗ trợ sẵn sàng/đọc/failover.
- **Persistence:** dữ liệu được giữ vào hình thức lưu trữ có thể phục hồi sau khi tiến trình dừng, tùy cấu hình RDB/AOF và hạ tầng đĩa.
- **Durability:** khả năng duy trì một thay đổi đã được công bố thành công trước các kiểu sự cố đã xác định.

**Có replication mà không có persistence** có thể mất dữ liệu khi toàn bộ node mất nguồn. **Có persistence trên một primary** vẫn có thể mất một ghi vừa nhận ACK khi disk hỏng trước khi bản ghi được lưu đủ an toàn hoặc khi failover chọn một replica chưa theo kịp. Cần xác định **failure model** thay vì gọi chung “Redis đã có backup nên an toàn”.

## 2. Dòng thời gian: một ghi có thể biến mất sau khi đã trả `OK`

Giả sử Redis primary `P` và hai replica `R1`, `R2`. Tại đầu phiên, khóa `progress:u42:l17` có giá trị `IN_PROGRESS` trên cả ba node.

```mermaid
sequenceDiagram
    participant J as Java API
    participant P as Redis primary P
    participant R1 as Replica R1
    participant R2 as Replica R2
    J->>P: SET progress:u42:l17 COMPLETED
    P-->>J: OK
    Note over P,R2: ACK đến trước khi mọi replica bắt kịp
    P-->>R1: Replication: SET mới
    Note over R2: R2 vẫn giữ IN_PROGRESS
    Note over P: P mất kết nối / gặp sự cố
    Note over R2: R2 được chọn làm primary mới (tình huống có thể xảy ra)
    J->>R2: GET progress:u42:l17
    R2-->>J: IN_PROGRESS
```

Đây là **một lịch sự cố minh họa**, không khẳng định Sentinel/Cluster luôn chọn replica `R2`. Điểm quan trọng: **Redis replication thông thường là bất đồng bộ**. Khi primary đã thực hiện lệnh, bản sao vẫn cần nhận/áp dụng thay đổi. Nếu primary mất trước khi mốc ghi được bảo vệ đủ theo chính sách, một thay đổi mà Java đã nhận `OK` có thể không được nhìn thấy trên primary mới.

Khi Redis là **cache có thể tái tạo** từ MongoDB nguồn chuẩn, hệ thống có thể đọc lại và làm đầy cache. Nhưng nếu Redis là **nơi duy nhất** giữ khoản điểm thưởng hoặc kết quả giao dịch, cùng sự cố có thể dẫn đến mất dữ liệu nghiệp vụ.

### 2.1. Không đồng nhất ba tình huống

1. **Đọc cũ tạm thời:** primary vẫn giữ thay đổi, replica chưa bắt kịp; đọc tại replica có thể trả trạng thái cũ, rồi dần thấy mới.
2. **Mất ghi sau failover:** primary mới không có thay đổi đã nhận `OK` trên primary cũ; nếu không có nguồn khác, dữ liệu có thể biến mất khỏi trạng thái cluster.
3. **Khôi phục từ snapshot cũ:** dữ liệu vừa ghi không nằm trong điểm lưu RDB/AOF được phục hồi; ngay cả khi không có failover ngay sau ghi, restart có thể làm mất cập nhật gần nhất.

Ba hiện tượng có **nguyên nhân và biện pháp khác nhau**. Một chiến lược chỉ chuyển đọc sang primary không sửa được dữ liệu đã thực sự bị mất sau failover.

## 3. Topology Redis quyết định cơ chế chịu lỗi, không tự định nghĩa độ bền

| Kiểu triển khai | Mô hình | Lưu ý về độ bền |
| --- | --- | --- |
| Redis standalone | Một server nhận đọc/ghi | Không có replica để tự failover; phụ thuộc RDB/AOF/backup nếu muốn phục hồi |
| Primary + replica không có failover tự động | Một primary nhận ghi, replica theo luồng replication | Replica có thể chậm; cần cơ chế promote/quản trị khi primary mất |
| Redis Sentinel | Theo dõi/giám sát và điều phối failover cho primary–replica | Bầu primary mới **không** chứng minh mọi ghi cũ đã được nhân bản đầy đủ |
| Redis Cluster | Chia keyspace thành hash slots, mỗi nhóm primary/replica chịu một phần | Mỗi hash slot có ranh giới replication/failover; bảo vệ một slot không mặc nhiên bảo vệ các slot khác |

Redis Cluster là **sharding kết hợp replication**; Redis Sentinel chủ yếu phục vụ phát hiện sự cố và failover trong mô hình primary–replica. Cả hai không biến Redis thành kho dữ liệu có ghi đồng thuận kiểu quorum cho mọi lệnh thông thường.

Trong Redis Cluster, `SET user:{u42}:profile ...` được định tuyến đến primary sở hữu slot của khóa đó. Một lệnh `WAIT` hoặc thao tác đồng bộ cần đi đúng **kết nối và primary liên quan tới lần ghi**, không thể gửi đến node ngẫu nhiên rồi kết luận mọi slot đã được bảo vệ. Cấu hình client Cluster, kết nối từng node và cách xử lý redirect/route phải được xem kỹ khi thiết kế.

### 3.1. Primary và replica có thể quan sát dữ liệu khác nhau

Nhiều client mặc định đọc từ primary, nhưng một ứng dụng có thể chủ động chọn đọc replica để giảm tải và chấp nhận một độ trễ. Với Redis Cluster, cơ chế đọc replica phụ thuộc cách client thiết lập `READONLY`/read preference và routing. Khi đọc từ replica:

- Bản đọc có thể cũ hơn primary.
- Sau failover, cùng khóa có thể được phục vụ bởi primary mới với trạng thái khác.
- TTL/eviction và cập nhật cache từ luồng ngoài Redis tạo thêm nguồn sai khác, không chỉ replication lag.

**Không kết luận “Redis GET luôn stale”**: nếu Java đọc primary đã thực hiện ghi trong điều kiện bình thường, nó thường thấy trạng thái hiện tại của primary. Vấn đề ở đây là **bảo đảm xuyên replica, failover và sự cố**, không phải mỗi `GET` tự nhiên trả sai.

## 4. RDB snapshot: chụp trạng thái tại một thời điểm

Redis có cơ chế lưu snapshot **RDB**: một bản biểu diễn dữ liệu tại mốc chụp, được ghi ra tệp để phục hồi. Snapshot thường được tạo theo cấu hình `save` hoặc theo tác vụ vận hành.

```conf
# Minh họa cấu hình snapshot dựa trên số lần thay đổi và thời gian.
# Cú pháp, các giá trị mặc định và chính sách triển khai cần kiểm tra
# với phiên bản Redis đang sử dụng.
save 900 1
save 300 10
save 60 10000
```

Nếu Redis tạo một bản snapshot tại `T0`, sau đó nhận thêm 1.000 thao tác `SET` trước khi `T1` nhưng tiến trình/máy mất nguồn trước khi snapshot mới hoàn tất, các thay đổi sau mốc snapshot có thể không được khôi phục bằng **RDB đơn thuần**.

```text
T0: RDB snapshot đã hoàn tất, balance=100
T1: SET balance 120 -> OK
T2: SET balance 140 -> OK
T3: máy gặp sự cố và chỉ còn RDB ở T0
T4: Redis khởi động lại từ RDB -> balance=100
```

**RDB là một chiến lược snapshot, không phải ghi bền vững từng command.** Tần suất snapshot ảnh hưởng khoảng dữ liệu có thể mất; một snapshot cũng có chi phí CPU, bộ nhớ copy-on-write và I/O tùy kích thước/tải.

### 4.1. `BGSAVE` và `LASTSAVE` không thay cho xác nhận durability của mỗi request

```redis
BGSAVE
LASTSAVE
INFO persistence
```

`BGSAVE` yêu cầu tạo snapshot ở nền khi được chấp nhận; nó không có nghĩa tất cả các cập nhật xảy ra *sau* khi snapshot bắt đầu sẽ nằm trong snapshot đó. `LASTSAVE` cho biết mốc snapshot gần nhất đã hoàn tất, không xác nhận `SET` vừa gửi đã nằm trong tệp.

Ứng dụng Java thông thường **không nên gọi `BGSAVE` trong mỗi HTTP request** để cố tạo durability. Lựa chọn này làm tăng chi phí vận hành mà vẫn không thay thế một chính sách lưu trữ và xác nhận ghi được thiết kế có chủ đích.

### 4.2. Snapshot và backup là hai tầng khác nhau

Một tệp RDB dùng để restart không tự bảo vệ khỏi mất toàn bộ đĩa, thao tác xóa nhầm hoặc sự cố vùng hạ tầng. Backup độc lập cần có vị trí lưu trữ, lịch lưu, mã hóa, retention, kiểm tra restore và kiểm soát quyền. Tương tự, bản backup cũ còn dữ liệu đã xóa có thể làm “sống lại” dữ liệu nếu restore không áp dụng lại sự kiện xóa theo chính sách.

## 5. AOF: log thao tác và chính sách đồng bộ xuống đĩa

**Append Only File (AOF)** ghi thông tin các lệnh làm thay đổi dữ liệu để Redis có thể phục hồi bằng cách phát lại. AOF thường cho phép thu hẹp khoảng dữ liệu có thể mất so với chỉ dùng snapshot định kỳ, nhưng **mức bảo vệ phụ thuộc `appendfsync`** và chất lượng hạ tầng lưu trữ.

Ví dụ cấu hình:

```conf
appendonly yes
appendfsync everysec
```

Các chế độ quan trọng:

| `appendfsync` | Cách đồng bộ đĩa | Hệ quả cần hiểu |
| --- | --- | --- |
| `always` | Yêu cầu đồng bộ bền vững rất thường xuyên, thường theo thao tác ghi | Giảm cửa sổ mất dữ liệu do crash, đổi lại có thể tăng latency/I/O |
| `everysec` | Thường đồng bộ khoảng mỗi giây | Có thể mất các thay đổi gần nhất sau sự cố; “1 giây” là mức gần đúng, không là SLA tuyệt đối |
| `no` | Để hệ điều hành/quy trình I/O quyết định việc đồng bộ | Cửa sổ mất dữ liệu có thể lớn hơn, tùy môi trường |

**Chú ý:** `SET` trả `OK` không có nghĩa thao tác đó đã được `fsync` bền vững theo chính sách AOF, đặc biệt khi dùng `everysec` hoặc `no`. `appendonly yes` không đồng nghĩa “không bao giờ mất một lệnh đã ACK”.

AOF cũng cần **rewrite** để tránh file log tăng mãi. Cơ chế tệp AOF, snapshot nền và rewrite có những thay đổi theo phiên bản Redis (ví dụ cấu trúc nhiều phần AOF ở các phiên bản hiện đại). Không nên lập kế hoạch backup/restore dựa trên giả định luôn chỉ có **một tệp `appendonly.aof`**.

### 5.1. AOF và RDB có thể cùng tồn tại

Redis có thể cấu hình cả snapshot RDB và AOF. Khi khởi động lại, Redis thường ưu tiên dữ liệu từ AOF nếu AOF được bật và khả dụng, vì nó thường phản ánh lịch sử mới hơn snapshot; cách phục hồi thật còn phụ thuộc phiên bản và trạng thái các tệp.

**Không coi “bật cả hai” là một bảo đảm tuyệt đối.** Phải kiểm tra cấu hình thực tế, dung lượng đĩa, kết quả ghi AOF, cơ chế xử lý lỗi/khôi phục file và quy trình backup ngoài node. Nếu ổ đĩa đầy hoặc fsync gặp lỗi, khả năng ghi và phục hồi có thể suy giảm dù client còn nhìn thấy một số phản hồi.

### 5.2. AOF `always` có thay thế replication không?

Không. Nó giúp tăng mức bền vững trên **node lưu AOF**, nhưng một node duy nhất vẫn là điểm lỗi của phần cứng/ổ đĩa/vùng hạ tầng. Ngược lại, nhiều replica trong bộ nhớ mà không có tệp bền vững không tự thay thế AOF hoặc backup. Hai trục phải được đánh giá độc lập.

## 6. `WAIT`: chờ replica xác nhận offset, không đợi mọi đĩa bền vững

Redis cung cấp lệnh `WAIT numreplicas timeout` để client đợi một số replica xác nhận luồng ghi đến mốc liên quan tới **các ghi trước đó của cùng kết nối client**.

```redis
SET progress:u42:l17 "COMPLETED"
WAIT 1 1000
```

- `WAIT 1 1000` yêu cầu chờ tối đa khoảng **1.000 ms** để ít nhất **một replica** xác nhận đã xử lý luồng replication tới offset tương ứng.
- **Kết quả là số replica đã xác nhận** vào thời điểm trả lời. Nếu chỉ có 0 replica đáp ứng trong timeout, lệnh có thể trả `0`; **không mặc định ném lỗi**.
- Nếu có hai replica nhưng chỉ một replica xác nhận, `WAIT 1 ...` có thể trả `1` rồi kết thúc. Điều đó không nói replica còn lại đã nhận dữ liệu.
- Cần gửi trên **cùng kết nối** với các ghi liên quan và tới đúng primary. Một lời gọi `WAIT` từ connection khác không mặc nhiên đại diện cho ghi trên connection cũ.
- Ở các ngữ cảnh không thể block (như trong một transaction/script đang thực thi), hành vi chờ khác; không dùng `WAIT` bên trong `MULTI/EXEC` hoặc Lua script rồi giả định nó chờ đủ thời gian như lệnh top-level.

```mermaid
sequenceDiagram
    participant J as Java client, same connection
    participant P as Redis primary
    participant R as Redis replica
    J->>P: SET key newValue
    P-->>J: OK
    P-->>R: Replication stream tới offset X
    J->>P: WAIT 1 1000
    R-->>P: ACK offset ≥ X
    P-->>J: 1 replica đã ACK
```

**`WAIT` cải thiện độ tin cậy quan sát replication, nhưng không chuyển Redis thành hệ thống strong consistency hoặc đồng thuận quorum cho mọi ghi.** Một replica xác nhận offset có thể vẫn chưa `fsync` dữ liệu; failover có thể chọn một replica chưa nhận thay đổi, tùy trạng thái và quy trình bầu chọn. Đồng thời, nếu Java nhận timeout của chính lệnh `WAIT`, nó không thể suy rằng `SET` trước đó thất bại.

### 6.1. Vì sao kết quả `WAIT` không nên bị bỏ qua?

```text
SET ... -> OK
WAIT 2 1000 -> 1
```

Nếu ứng dụng cần ít nhất hai replica xác nhận thì kết quả `1` là **chưa đạt yêu cầu đặt ra**, mặc dù primary đã ghi và một replica đã ACK. Không được đổi kết quả này thành “không ghi gì” rồi gửi lại lệnh `INCR`. Phải coi thao tác đã ghi ở primary nhưng **chưa đạt mức xác nhận replication mong muốn**, rồi đưa ra kết quả/đối soát theo hợp đồng nghiệp vụ.

Khi dùng `WAIT` thường xuyên trên đường request, phải tính thêm độ trễ của `WAIT` vào deadline API. Nếu số replica mong đợi cao hơn số có sẵn, mỗi request có thể phải đợi tới timeout, làm tăng in-flight/pool pressure.

## 7. `WAITAOF`: chờ xác nhận AOF đã đồng bộ trong phạm vi hỗ trợ

Ở các phiên bản Redis có hỗ trợ **`WAITAOF` (Redis 7.2 trở lên)**, client có thể yêu cầu chờ việc đồng bộ AOF của các ghi trước đó với một số điều kiện về local server và replica. Đây là chức năng khác `WAIT` vì tiêu chí hướng tới **AOF fsync**, không chỉ offset replication đã được xử lý.

Cú pháp:

```redis
WAITAOF numlocal numreplicas timeout
```

Ví dụ minh họa **khi AOF được bật, cấu hình phù hợp và command được server hỗ trợ**:

```redis
SET progress:u42:l17 "COMPLETED"
WAITAOF 1 1 1000
```

Ý tưởng: chờ AOF trên local primary đạt mốc theo `numlocal=1` và ít nhất một replica đạt điều kiện tương ứng theo `numreplicas=1`, tối đa khoảng 1.000 ms. Phản hồi thể hiện **số lượng local/replica đã đáp ứng**; client phải kiểm tra cả hai số, không chỉ kiểm tra “có phản hồi” là đủ.

**Giới hạn quan trọng:**

- `WAITAOF` cần phiên bản, chế độ persistence và điều kiện triển khai phù hợp; không giả định mọi Redis/managed service hoặc thư viện client đều hỗ trợ.
- Nó không thay thế backup, xử lý đĩa hỏng, kiểm tra restore, hay điều phối failover theo đồng thuận.
- Một ACK AOF đạt được ở một số node không tự đồng nghĩa replica được promote về sau chắc chắn là node đó trong mọi lịch sự cố.
- Nếu lệnh timeout hoặc trả ít xác nhận hơn mong muốn, **`SET` trước đó không tự rollback**.
- Trong Redis Cluster, vẫn phải gắn thao tác với đúng key slot/primary và kết nối; không coi một `WAITAOF` trên một node là bảo vệ toàn bộ cluster.
- Không đưa lệnh vào ngữ cảnh không hỗ trợ chờ block rồi suy rằng đã đạt xác nhận.

**So sánh ngắn:** `WAIT` hỏi “bao nhiêu replica đã ACK replication offset?”, còn `WAITAOF` hỏi “bao nhiêu local/replica đã đáp ứng mốc AOF fsync theo yêu cầu?”. Cả hai có thể làm tăng độ bền trong tình huống nhất định, nhưng **không** làm Redis có transaction phân tán hoặc bảo đảm zero data loss trong mọi dạng sự cố.

## 8. `min-replicas-to-write`: hàng rào sẵn sàng, không phải xác nhận từng lần ghi

Redis có hai cấu hình thường được dùng cùng nhau:

```conf
min-replicas-to-write 1
min-replicas-max-lag 10
```

Cách hiểu: primary có thể từ chối ghi khi không còn đủ replica được xem là **đang online và không trễ quá ngưỡng lag** theo cơ chế kiểm tra liên quan. Ví dụ ở đây muốn có ít nhất một replica đủ điều kiện với lag dưới/đến mức được cấu hình.

Nhưng **không được hiểu**:

- “Mỗi lệnh `SET` chỉ trả `OK` khi replica đã nhận lệnh đó.”
- “Tất cả lệnh ghi đều được `fsync` ở replica.”
- “Cài `min-replicas-to-write 1` thì failover không bao giờ mất một write đã ACK.”

Cấu hình này dựa trên trạng thái replica mà primary quan sát ở những thời điểm liên quan; nó giúp hạn chế tiếp tục nhận ghi khi replication đang không đảm bảo tình trạng mong đợi, **không phải per-write synchronous acknowledgment**. Nếu cần kiểm tra offset của một lần ghi, `WAIT` là cơ chế khác; nếu cần AOF fsync theo phạm vi hỗ trợ, xét `WAITAOF`.

Trade-off: khi replica thiếu hoặc mạng phân vùng, yêu cầu ghi có thể bị từ chối để tránh nhận thêm dữ liệu ở điều kiện không an toàn. Vì vậy **tăng yêu cầu an toàn có thể giảm tính sẵn sàng của ghi**. Không đặt ngưỡng mà không cân nhắc topology số replica, failover, độ trễ địa lý và SLO API.

## 9. Ma trận tình huống mất dữ liệu và kết quả ghi chưa xác định

Không có một nhãn “Redis HA” nào đủ để trả lời mọi sự cố. Hãy đọc theo **cấu hình persistence, replication và dạng lỗi**.

| Sự cố | RDB-only | AOF `everysec` | Replication/HA | Điều Java phải nhớ |
| --- | --- | --- | --- | --- |
| Redis process crash rồi restart cùng đĩa | Có thể mất thay đổi sau snapshot gần nhất | Có thể mất cập nhật chưa fsync gần nhất | Replica có thể cung cấp bản mới hơn hoặc cũ hơn tùy thực tế | `OK` trước crash không chứng minh lần ghi nằm trong dữ liệu đã phục hồi |
| Mất nguồn đột ngột | Khoảng mất dữ liệu theo snapshot | Cửa sổ gần nhất phụ thuộc fsync/đĩa | Nếu các replica khác cũng mất nguồn mà không có persistence, có thể mất | Đừng hứa không mất dữ liệu chỉ vì có nhiều replica RAM |
| Primary hỏng trước khi nhân bản ghi mới | Primary riêng có thể còn snapshot cũ | Primary riêng có thể có AOF mới nếu còn đĩa | Replica được promote có thể thiếu write đã ACK | `WAIT` giúp quan sát ACK nhưng không là bảo đảm tuyệt đối |
| Replica chậm nhưng primary còn sống | Primary có thể đọc được giá trị mới | Primary có thể đọc được giá trị mới | Đọc replica có thể stale | Phân biệt stale read và lost write |
| Network partition giữa primary và replica | Persistence của từng node độc lập | Persistence của từng node độc lập | Có thể phát sinh failover và cửa sổ ghi không được giữ sau hội tụ | Không suy từ ACK trên một phía rằng cluster sau phục hồi giữ nguyên |
| AOF write/fsync lỗi hoặc đĩa đầy | RDB có thể vẫn dùng nếu độc lập và hợp lệ | AOF có rủi ro phục hồi và ghi tiếp | Replica còn khỏe không sửa lỗi đĩa local một cách tự động | Giám sát persistence errors, fail-closed khi dữ liệu là nguồn chuẩn |
| Snapshot/backup được restore về trạng thái cũ | Thấy dữ liệu ở mốc snapshot | Tùy gói AOF/backup có được lưu không | Replica cluster đang chạy không tự sửa lịch sử backup tùy ý | Cần reconcile/replay từ hệ chuẩn và dấu xóa |
| Client timeout sau `INCR` | Có thể lệnh đã chạy | Có thể lệnh đã chạy | Chưa rõ đã nhân bản tới đâu | Không retry `INCR` mù; dùng idempotency và đối soát |

Đọc ma trận như **khả năng xảy ra**, không phải tuyên bố RDB/AOF luôn mất dữ liệu. Đánh giá thật cần xác định node nào mất, máy có reboot hay thay đĩa, persistence có bật không, những replica nào đã nhận ghi, primary mới được chọn như thế nào và nguồn chuẩn nằm ở đâu.

### 9.1. Failover thành công vẫn có thể có dữ liệu mất

Một hệ thống có khả năng tự bầu primary mới và quay lại xử lý request **đã phục hồi availability**. Nhưng nếu primary mới chưa có cập nhật gần nhất, hệ thống có thể phục vụ **một trạng thái cũ**. Đây là khác biệt giữa:

- **RTO (Recovery Time Objective):** khoảng thời gian cần để khôi phục dịch vụ.
- **RPO (Recovery Point Objective):** lượng dữ liệu có thể mất tính từ mốc trước sự cố.

Một cấu hình có RTO thấp không mặc định có RPO bằng 0. Đối với tiến độ học tập hoặc bộ đếm quan trọng, phải xác định nghiệp vụ có chấp nhận ghi mất không và làm sao tái tạo từ nguồn chuẩn.

## 10. Đọc `INFO replication` và `INFO persistence` khi điều tra

Redis có các lệnh quan sát trực tiếp:

```redis
INFO replication
INFO persistence
ROLE
INFO memory
```

Chú ý các trường/tín hiệu tùy vai trò và phiên bản:

| Tín hiệu | Gợi ý điều tra | Giới hạn |
| --- | --- | --- |
| `role` / `ROLE` | Node đang là primary hay replica? | Không nói write vừa ACK đã bền vững |
| `connected_slaves` / danh sách replica kết nối | Có bao nhiêu replica đang kết nối? | Có kết nối không đồng nghĩa đã nhận offset mới nhất |
| `master_repl_offset`, `slave_repl_offset` hoặc tên tương ứng | Độ lệch vị trí replication giữa primary và replica | Offset không tự tương ứng số giây dữ liệu cũ hoặc durability đĩa |
| `master_link_status` | Replica còn nối tới upstream không? | Link “up” không bảo đảm hoàn toàn bắt kịp |
| `master_last_io_seconds_ago` | Replica gần đây có trao đổi I/O với upstream không? | Không phải xác nhận từng write |
| `aof_enabled`, `aof_last_write_status` | AOF có bật và lệnh ghi gần đây vào AOF có lỗi không? | Không chứng minh mọi lệnh đã được fsync |
| `aof_pending_bio_fsync` và metric fsync tương ứng | Có công việc fsync chờ/đang thực thi không? | Cần xét ngữ nghĩa từng phiên bản |
| `rdb_last_bgsave_status` / `rdb_last_save_time` | Snapshot gần nhất hoàn tất thành công khi nào? | Snapshot có thể cũ hơn ghi vừa ACK |
| `used_memory`, `maxmemory`, `mem_fragmentation_ratio` | Đang quá tải RAM hoặc có phân mảnh? | Không thay thế theo dõi dữ liệu bị eviction |

**Không chỉ giám sát `PING`.** Redis có thể trả `PONG` trong khi replica đang trễ, AOF lỗi, disk gần đầy, client queue lớn hoặc dữ liệu cũ đang được phục vụ. Đặc biệt, trạng thái “connected” và độ trễ đọc không chứng minh khả năng phục hồi sau sự cố.

### 10.1. Replication backlog và full synchronization

Redis có cơ chế replication backlog hỗ trợ **partial resynchronization** trong những tình huống replica mất kết nối ngắn và còn đủ lịch sử. Nếu replica tụt quá xa hoặc backlog không đủ, nó có thể cần **full resynchronization**, truyền lại tập dữ liệu lớn rồi áp dụng các cập nhật phát sinh trong lúc đồng bộ.

Hệ quả:

- Full sync tốn mạng, CPU, memory và I/O.
- Replica có thể chưa sẵn sàng để phục vụ read đúng độ mới.
- Một hệ thống nhiều key lớn hoặc ghi nhanh cần capacity phù hợp cho backlog và thời gian phục hồi.
- Không thể dùng “đã reconnect” làm chỉ báo replica đã bắt kịp.

Giới hạn luồng ghi và kế hoạch failover cần được đánh giá cùng độ lớn dữ liệu, đường truyền, số replica và vị trí địa lý.

## 11. Java với Lettuce: phân biệt `SET` và `WAIT`

**Lettuce** là Redis client phổ biến trong Java, hỗ trợ kết nối đồng bộ, bất đồng bộ và reactive. Ví dụ dưới dùng API sync theo mô hình **standalone primary + replica**, không phải cluster routing. `RedisClient` được tạo/tái sử dụng ở tầng hạ tầng; `StatefulRedisConnection` dùng riêng cho chuỗi lệnh cần theo dõi cùng một kết nối.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisWriteExample {
    public static void writeAndCheckReplica(RedisClient redisClient) {
        // URI/client config phải trỏ đến primary của replication group.
        try (StatefulRedisConnection<String, String> connection =
                 redisClient.connect()) {
            RedisCommands<String, String> commands = connection.sync();

            String key = "progress:u42:l17";
            String status = commands.set(key, "COMPLETED");

            if (!"OK".equals(status)) {
                throw new IllegalStateException(
                    "Primary did not acknowledge SET");
            }

            // Cùng connection, ngay sau SET.
            long acknowledged =
                commands.waitForReplication(1, 1000);

            if (acknowledged < 1) {
                // SET có thể đã chạy; nhưng chưa đủ 1 replica ACK.
                // Không được coi đây là rollback hay gửi lại ghi
                // không idempotent.
                throw new ReplicationNotConfirmedException(
                    "Replication acknowledgment below required level");
            }
        }
    }

    static final class ReplicationNotConfirmedException
            extends RuntimeException {
        ReplicationNotConfirmedException(String message) {
            super(message);
        }
    }
}
```

**Hợp đồng của ví dụ:**

- Phương thức `waitForReplication` là API Lettuce cho Redis `WAIT` trong những phiên bản Lettuce hỗ trợ; cần dùng phiên bản driver thực tế và cấu hình kết nối phù hợp.
- Dùng **cùng connection** để `WAIT` quan sát các write trước đó; không phát một `SET` trên pooled connection A rồi `WAIT` trên connection B mà suy chúng thuộc cùng chuỗi.
- Kết nối ở ví dụ được dùng **tuần tự**, không chia sẻ cho các request/thread khác có thể xen lệnh vào đoạn `SET → WAIT`. Với Redis Cluster, phải xác định đúng primary của slot và cách lấy kết nối node phù hợp.
- Một lời gọi `WAIT` timeout bên ngoài hoặc trả ít replica hơn yêu cầu không có nghĩa `SET` thất bại. Ví dụ ném exception để tầng service biết **chưa đạt mục tiêu xác nhận nhân bản**, không phải yêu cầu retry ghi mù.
- Driver có timeout, retry/reconnect và command queue riêng; các cơ chế này cần phối hợp với deadline HTTP và bulkhead, không chỉ dùng tham số `1000` của Redis.
- Nếu cần kiểm soát khả năng dữ liệu sống qua crash trên đĩa, `WAIT` **không đủ**; xét AOF/`WAITAOF` và thiết kế backup, hoặc lựa chọn kho dữ liệu chuẩn bền vững hơn.

### 11.1. Tại sao code ví dụ không tự đảm bảo “đã lưu bền vững”?

Ngay cả khi `acknowledged == 1`, một replica có thể chỉ đã áp dụng lệnh trong bộ nhớ. Việc nó đã ghi vào AOF hoặc ổ đĩa được xác định bằng **cấu hình persistence và các cơ chế xác nhận khác**, không phải kết quả `WAIT`. Ngoài ra, trong hệ có nhiều replica, replica được promote sau failover không bắt buộc chính là replica vừa ACK cho lần ghi này theo mọi hoàn cảnh.

## 12. Retry sau timeout và idempotency: tránh tạo ghi trùng

Với Redis, nhiều lệnh tưởng đơn giản vẫn có side effect:

| Lệnh | Nếu Java gửi lại như một request mới | Độ an toàn |
| --- | --- | --- |
| `SET key "COMPLETED"` | Thường giữ giá trị cuối như nhau trên cùng key | Có thể vẫn làm đổi TTL, sự kiện/log hoặc đè trạng thái mới hơn nếu có cạnh tranh |
| `INCR score:u42` | Có thể tăng thêm lần nữa | **Không idempotent** |
| `LPUSH queue event` | Có thể thêm phần tử trùng | **Không idempotent** |
| `SADD set member` | Thêm cùng member thường không nhân bản phần tử | Kết quả tập tương đối idempotent, nhưng các side effect ngoài Redis vẫn cần xử lý |
| `SET key value NX` | Gửi lại có thể thấy “key đã tồn tại” | Không phân biệt được chính request trước hay người khác đã tạo nếu thiếu operation ID |
| `XADD stream * ...` | Sinh message ID mới mỗi lần | Retry có thể tạo nhiều sự kiện |
| Lua script tăng đếm + marker cùng slot | Có thể khử trùng operation ID trong một lần thực thi | Marker vẫn có thể mất nếu Redis mất dữ liệu; cần retention và source-of-truth |

Một client bị mất kết nối **sau khi Redis đã thực hiện lệnh** có thể nhận timeout. Nếu service tự tạo lệnh mới, nó không thể dựa vào exception để suy lần đầu chưa xảy ra. Điều này đúng dù Redis đang ở trạng thái healthy sau reconnect.

### 12.1. Mẫu Lua kiểm tra operation ID trước khi tăng bộ đếm

Giả sử điểm tạm thời được lưu trong Redis và mỗi sự kiện có `operationId` ổn định. Một Lua script có thể làm việc **đọc marker → tăng điểm → ghi marker** trong một lần thực thi ở Redis server:

```lua
-- KEYS[1] = "score:{u42}:total"
-- KEYS[2] = "score:{u42}:op:op-900"
-- ARGV[1] = delta nguyên, ví dụ "10"
-- ARGV[2] = TTL marker theo giây, ví dụ "86400"
local delta = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
if not delta or delta <= 0 or math.floor(delta) ~= delta
   or not ttl or ttl <= 0 or math.floor(ttl) ~= ttl then
    return redis.error_reply('invalid delta or ttl')
end

local previous = redis.call('GET', KEYS[2])
if previous then
    return {0, tonumber(previous)} -- operation đã áp dụng
end

local newTotal = redis.call('INCRBY', KEYS[1], delta)
redis.call('SET', KEYS[2], tostring(newTotal), 'EX', ttl)
return {1, newTotal}
```

Hai khóa dùng **cùng hash tag `{u42}`** để rơi vào một hash slot nếu triển khai Redis Cluster. Script giải quyết **tranh chấp đồng thời** cho các key đó trong một Redis instance/slot phù hợp, nhưng cần hiểu:

- Dùng cùng `operationId` và payload khi retry. Nếu cùng ID nhưng delta khác, script như trên **chưa xác thực payload hash**; production phải thêm kiểm tra và từ chối yêu cầu khác nội dung.
- `ttl` cần dài hơn cửa sổ các request/sự kiện có thể được phát lại; sau TTL, operation cũ có thể được áp dụng lần nữa.
- Một script chạy không có nghĩa các thay đổi đã `fsync` hoặc nhân bản bền vững; **marker và giá trị có thể cùng bị mất** khi Redis mất dữ liệu.
- Redis script thường thực thi nguyên tử đối với các lệnh khác nhưng **không có rollback tổng quát** nếu một lệnh phía sau đã gây side effect rồi script gặp lỗi. Kiểm tra tiền điều kiện và kiểu dữ liệu trước khi đổi trạng thái.
- Nếu điểm số là dữ liệu tiền tệ/quyền lợi quan trọng, không coi Redis volatile và marker TTL làm sổ cái duy nhất. Nên có event/ledger bền vững được bảo vệ ở nguồn chuẩn.

### 12.2. Redis `MULTI/EXEC` không biến mất nguy cơ lost write

```redis
MULTI
INCR score:u42
SET event:op-900 applied
EXEC
```

`MULTI/EXEC` nhóm thực thi các lệnh trên server theo ngữ nghĩa Redis, giúp tránh lệnh client khác chen giữa trong nhóm trên instance đó. Tuy nhiên:

- Một command lỗi tại lúc `EXEC` không đồng nghĩa Redis rollback mọi command khác đã chạy.
- Nhóm lệnh vẫn có thể chưa được nhân bản/fsync đầy đủ trước sự cố.
- Retry `EXEC` như một thao tác mới có thể làm tăng thêm điểm nếu không có cơ chế idempotency.
- Trong Redis Cluster, multi-key transaction phải thỏa quy tắc slot.

**Atomicity của nhóm lệnh** và **durability qua failover** là hai yêu cầu độc lập.

## 13. TTL, eviction và deletion: dữ liệu biến mất không nhất thiết vì replication lỗi

Redis thường được dùng làm cache có TTL. Vì thế, một key không còn tồn tại có thể là hành vi **được thiết kế**:

```redis
SET cache:profile:u42 "{...}" EX 600
TTL cache:profile:u42
EXISTS cache:profile:u42
```

Sau 600 giây, key đủ điều kiện hết hạn. Redis cũng có thể **evict** key để tuân `maxmemory` và `maxmemory-policy` nếu cấu hình cho phép. Điều này hoàn toàn khác với việc mất một ghi do primary failover.

| Nguyên nhân key không còn | Tín hiệu | Có cần xem là mất dữ liệu không? |
| --- | --- | --- |
| TTL hết hạn | Expire time được đặt theo chính sách | Thường là cache expiration hợp lệ; cần xem dữ liệu có thể tái tạo không |
| Eviction dưới áp lực bộ nhớ | `evicted_keys` tăng; bộ nhớ gần maxmemory | Hợp lệ với cache; nguy hiểm nếu key giữ dữ liệu chuẩn |
| `DEL` hoặc `UNLINK` | Ứng dụng/job chủ động xóa | Phải kiểm tra nguồn phát lệnh và audit |
| Failover sang replica chưa theo kịp | Có thay đổi primary và mốc replication không được giữ | Có thể là lost write thực sự |
| Restart từ snapshot/AOF cũ | Dữ liệu sau mốc lưu không được phục hồi | Có thể là mất durability |
| Cache invalidation/read model trễ | Nguồn chuẩn mới hơn cache hoặc cache đã bị xóa | Cần phân biệt lỗi đồng bộ ứng dụng với lỗi Redis |

Với dữ liệu quan trọng, **`noeviction`** có thể được dùng để từ chối các ghi tăng bộ nhớ khi đạt ngưỡng, thay vì tự xóa key theo policy eviction. Nhưng nó **không giải quyết** replication lag hoặc persistence loss; còn cần dự phòng bộ nhớ, ứng xử khi hết dung lượng và cách phục hồi.

### 13.1. Khôi phục từ backup có thể làm hồi sinh dữ liệu đã xóa

Giả sử `profile:u42` bị xóa vì người dùng yêu cầu, nhưng một snapshot cũ còn key đó. Khi restore từ snapshot, key cũ có thể xuất hiện lại nếu không có **sổ sự kiện xóa/tombstone nghiệp vụ** được replay trước khi cho phép truy cập. RDB/AOF bảo vệ dữ liệu theo mốc nhất định, không tự hiểu chính sách xóa dữ liệu cá nhân toàn hệ thống.

## 14. Redis làm cache hay nguồn chuẩn: quyết định kiến trúc thay đổi hoàn toàn mức rủi ro

| Use case | Redis thường đóng vai trò gì? | Nếu Redis mất dữ liệu gần nhất | Thiết kế nên xem xét |
| --- | --- | --- | --- |
| Cache hồ sơ người học | Read model có TTL | Cache miss, có thể nạp lại | Nguồn chuẩn MongoDB, TTL/invalidation, chống cache stampede |
| Session đăng nhập | Có thể là stateful session store | User có thể bị đăng xuất; tùy cơ chế có rủi ro an toàn khác | Chính sách session, TTL, persistence/failover và khả năng thu hồi |
| Bảng xếp hạng hiển thị | Sorted set read model | Điểm hiển thị cũ hoặc bị reset | Dựng lại từ sự kiện/sổ điểm chuẩn, có checkpoint |
| Rate limiting | Bộ đếm theo thời gian | Quota có thể được reset sau failover | Chấp nhận sai số hay yêu cầu cơ chế bảo vệ mạnh hơn? |
| Hàng đợi tạm thời | List/Stream | Có thể mất message khi chưa persistence đủ; replay khác biệt | Xác định ACK, consumer group, persistence, dedupe và backup |
| Điểm thưởng có giá trị nghiệp vụ | Nếu là nguồn chuẩn duy nhất thì rủi ro cao | Mất điểm/nhân đôi điểm khi retry | Ledger bền vững, unique operation ID, reconciliation |
| Quyền truy cập tức thời | Không nên phụ thuộc cache trễ thiếu kiểm soát | Có thể dùng trạng thái quyền cũ | Đọc authoritative store với freshness requirement |

**Redis rất hữu ích cho truy cập theo khóa nhanh**, nhưng quyết định lưu một loại dữ liệu vào Redis phải xuất phát từ **mức mất dữ liệu cho phép (RPO), thời gian khôi phục (RTO) và tính đúng đắn nghiệp vụ**. Chọn `appendfsync always` không tự biến một thiết kế thiếu idempotency thành an toàn; chọn `WAIT` không khiến mọi luồng ứng dụng trong MongoDB/Cassandra/Neo4j commit cùng nhau.

### 14.1. Khi có nhiều kho NoSQL, xác định nguồn chuẩn

Một nền tảng học tập có thể dùng:

```mermaid
flowchart LR
    API[Java API] --> DB[(MongoDB: progress chuẩn)]
    DB --> O[Outbox / durable event]
    O --> W[Consumer với checkpoint]
    W --> R[(Redis: cache và leaderboard)]
    W --> C[(Cassandra: activity feed)]
    W --> N[(Neo4j: graph gợi ý)]
    R --> UI[Dashboard]
    C --> UI
    N --> UI
```

Điều kiện bắt buộc: thay đổi progress và sự kiện dùng để cập nhật các projection phải được lưu **bền vững trong cùng ranh giới commit phù hợp** (ví dụ transactional outbox trong MongoDB). Worker cần retry, deduplicate `eventId` và không áp dụng event `version` cũ sau mới.

Khi Redis mất một phần trạng thái sau failover, worker có thể **rebuild Redis** từ nguồn/sự kiện chuẩn. Nếu Redis là nơi duy nhất giữ trạng thái mới, không có cách tái tạo chắc chắn từ các nguồn còn lại, thì lựa chọn persistence và replication phải đáp ứng mức độ rủi ro nghiêm ngặt hơn hoặc phải thay kiến trúc.

## 15. Định nghĩa API Java không che giấu kết quả chưa rõ

Một method `void saveProgress(...)` quá mơ hồ nếu caller cần biết độ bền. Có thể mô hình hóa kết quả:

```java
enum WriteObservation {
    PRIMARY_ACKNOWLEDGED,
    REPLICA_ACK_TARGET_MET,
    REPLICA_ACK_TARGET_MISSED,
    UNKNOWN_OUTCOME
}

record RedisWriteReceipt(
    String key,
    String operationId,
    WriteObservation observation,
    long replicaAcks
) {}
```

Đây là **mô hình ứng dụng minh họa**, không phải kiểu trả về sẵn có của Lettuce. `REPLICA_ACK_TARGET_MET` chỉ chứng tỏ đã đáp ứng mục tiêu `WAIT` được kiểm tra, **không** có nghĩa fsync hoặc không mất dữ liệu. Nếu muốn mô tả yêu cầu bền vững, phải thêm trạng thái dựa trên `WAITAOF`/persistence và điều kiện hạ tầng thực.

### 15.1. Xử lý exception theo bản chất

| Phản hồi Java quan sát | Điều đã biết | Điều chưa biết |
| --- | --- | --- |
| `SET -> OK` | Primary đã xử lý write theo đường được chọn | Replica và đĩa đã đạt mốc mong đợi chưa |
| `SET OK; WAIT -> 0` | Write đã chạy ở primary, chưa có replica ACK đủ vào mốc kiểm tra | Write có được nhân bản sau đó hoặc có sống qua failover không |
| `SET OK; WAIT -> 1` | Ít nhất 1 replica ACK offset tới mốc yêu cầu | Replica đó có fsync chưa, failover sẽ chọn ai |
| `SET timeout / connection reset` | Client không có ACK chắc chắn | Redis có thể đã nhận/thực thi một phần hoặc toàn bộ lệnh |
| `WAIT timeout ở client` | Client không có kết quả kiểm chứng hoàn chỉnh | SET trước đó có thể vẫn còn; WAIT có thể đã chờ/đạt ở phía server |
| `READ returns null` | Key không được thấy ở nguồn đọc đó | TTL, eviction, failover, replica lag, wrong DB/slot hay thực sự chưa ghi? |
| Lỗi persistence từ Redis | Tín hiệu không thể bảo đảm lưu trữ mong muốn | Có thể có thay đổi trong RAM; cần kiểm tra và ngừng tuyên bố bền vững |

Khi có **UNKNOWN_OUTCOME**, không tự chuyển nó thành `NOT_FOUND` hoặc “ghi thất bại chắc chắn”. Nếu nghiệp vụ cần xác nhận kết quả, tra cứu theo `operationId` và nguồn dữ liệu có mức đảm bảo phù hợp. Đối với Redis làm cache, đôi khi tốt hơn là **bỏ cache và đọc nguồn chuẩn** thay vì cố suy luận từ khóa có thể đã bị eviction.

## 16. Ngân sách timeout, bulkhead và tránh retry storm lúc failover

Nếu Redis primary failover và mỗi request Java chờ 2 giây rồi retry ba lần, số command chờ có thể tăng gấp nhiều lần. Dù `WAIT` giúp quan sát replica, nó cũng **kéo dài đường request** khi replica đang chậm.

Một cấu hình vận hành cần xác định:

1. **Overall deadline** cho API (bao gồm chờ pool, kết nối, command, `WAIT`/`WAITAOF` và mọi retry).
2. **Concurrency limit** cho nhóm gọi Redis; tránh vô hạn in-flight trên một kết nối multiplexed.
3. **Circuit breaker** cho phụ thuộc có tỷ lệ timeout/lỗi cao; phân biệt lỗi hạ tầng với `SET NX` không áp dụng do key đã tồn tại.
4. **Retry budget** giới hạn số attempt, backoff + jitter và không retry thao tác không idempotent.
5. **Fallback đúng nghiệp vụ:** nguồn chuẩn có bulkhead riêng; đừng để Redis hỏng khiến 10.000 request cùng tràn vào MongoDB.
6. **Metrics theo trạng thái:** failover, replica offset, AOF health, ratio của `WAIT` không đủ ACK, unknown outcomes, stale read và mất kết quả sau phục hồi.

Ví dụ một deadline tổng 1 giây **không thể** đồng thời dành `WAIT 1000 ms` rồi thêm 800 ms để retry và mong HTTP vẫn trả trong 1 giây. Phải phân bổ ngân sách, và trong đường ghi quan trọng có thể trả trạng thái đang chờ đối soát thay vì hứa chắc chắn khi không đủ xác nhận.

Không giảm yêu cầu durability một cách âm thầm khi Redis đang lỗi nếu nghiệp vụ không cho phép. Với cache gợi ý, trả trạng thái degraded có thể chấp nhận; với tài khoản điểm có giá trị, báo lỗi tạm thời/đối soát có thể đúng hơn trả `200 OK` sai.

## 17. Quan sát và cảnh báo vận hành

Một dashboard hữu ích cần phân biệt **ghi được ACK**, **replica đã bắt kịp**, **persistence khỏe** và **khả năng phục hồi**.

| Chỉ số/nhật ký | Khi nào cần cảnh báo? | Hành động |
| --- | --- | --- |
| Primary role/failover count | Primary thay đổi liên tục hoặc election kéo dài | Kiểm tra Sentinel/Cluster, network, log và replica promotion |
| Replication offset/lag | Replica chậm tăng hoặc link down | Xem network, backlog, full sync, CPU/I/O |
| `WAIT` ack count vs required | Tỷ lệ dưới ngưỡng tăng | Ngừng tuyên bố đạt mức replication, điều tra replica |
| `WAITAOF` local/replica ack nếu dùng | AOF fsync không đạt mốc trong deadline | Xem persistence, disk/IOPS và topology |
| `aof_last_write_status`/fsync delay | AOF lỗi hoặc fsync kéo dài | Xem disk đầy, lỗi filesystem, cấu hình `appendfsync` |
| `rdb_last_bgsave_status`/snapshot age | Snapshot thất bại hoặc quá cũ | Khắc phục I/O/memory và lịch snapshot |
| `rejected_connections` / client queue | Quá nhiều kết nối hoặc lệnh chờ | Giới hạn concurrency, kiểm tra pool và timeout |
| `evicted_keys` / `expired_keys` | Tăng trái dự kiến đối với key quan trọng | Kiểm tra maxmemory policy, TTL và nguồn chuẩn |
| Time to recover (RTO) / observed lost window (RPO) | Vượt mục tiêu đã phê duyệt | Thay persistence/topology/kiến trúc hoặc cải tiến restore |
| Backlog/outbox và cache version lag | Cache projection không bắt kịp nguồn | Replay, idempotency và đối soát |

Tránh gắn nhãn `userId`, `operationId` không giới hạn vào từng metric vì cardinality có thể bùng nổ; dùng log có correlation ID và sampling phù hợp. Không log raw session token, mật khẩu, thông tin cá nhân hoặc toàn bộ giá trị key nhạy cảm để “debug độ bền”.

### 17.1. Tiêu chí kiểm tra restore đáng tin cậy

Có bản backup mà **chưa thử restore** không đủ để chứng minh khả năng khôi phục. Một bài kiểm tra restore nên ghi:

- Mốc snapshot/AOF nào đã được sử dụng, kết quả nạp có thành công không.
- Có bao nhiêu key/dữ liệu nghiệp vụ trong bộ mẫu đối chiếu được khôi phục.
- Những sự kiện nào nằm sau mốc snapshot và **có nguồn để replay** hay không.
- Độ trễ để đưa dịch vụ hoạt động trở lại (RTO) và mức dữ liệu có thể mất (RPO quan sát).
- Cache/read model có được đối soát với nguồn chuẩn trước khi phục vụ người dùng không.
- Các deletion events/đối tượng đã yêu cầu xóa có được áp dụng lại sau khi restore backup cũ không.

## 18. Thực hành fault injection: tái hiện khác biệt giữa ACK và durability

Chỉ test bằng `redis-server` local duy nhất, rồi xác nhận `SET → GET`, **không kiểm tra được** replication/failover/disk loss. Hãy dùng môi trường thử nghiệm riêng với primary + ít nhất một replica, Sentinel hoặc Cluster theo khả năng; không gây gián đoạn production.

| Bài test | Cách tạo điều kiện | Kết quả cần chứng minh |
| --- | --- | --- |
| Replication lag | Làm chậm/tạm ngắt đường truyền replica trong lab | Primary `SET` vẫn có thể trả `OK` trước khi replica nhận |
| `WAIT` dưới thiếu replica | Ghi rồi yêu cầu số ACK cao hơn số replica sẵn sàng | Lệnh trả số ACK thực tế sau timeout; Java không báo đạt mức mong muốn |
| Primary chết ngay sau `OK` | Trong lab, gây lỗi primary trước khi replica chắc chắn bắt kịp | Failover có thể thiếu write; không dựa vào may mắn của một lần test |
| AOF `everysec` và restart | Đối chiếu write mới với mốc fsync/restore | Cửa sổ rủi ro khác snapshot-only; không đo từ một lần chạy rồi gọi là SLA |
| RDB-only snapshot cũ | Chụp tại T0, ghi thêm ở T1, khôi phục từ snapshot T0 | Các write sau snapshot không tồn tại trong bản phục hồi đó |
| Replica ACK nhưng disk không bền | Đo `WAIT` với persistence tắt hoặc chưa fsync | Replication ACK khác disk durability |
| `WAITAOF` khi đủ điều kiện | Dùng Redis phiên bản/cấu hình AOF hỗ trợ | Đọc đúng số local/replica fsync đã đạt |
| Redis Cluster slot failover | Ghi key trong một slot, theo dõi primary của slot đó | Hiểu rằng ack/route chỉ thuộc replication group liên quan |
| `INCR` timeout sau khi thực thi | Cố tạo mất ACK trong môi trường test | Retry không idempotent gây tăng trùng nếu thiếu operation ID |
| Replay sự kiện sau mất cache | Xóa/restore Redis rồi phát lại event chuẩn | Rebuild có thứ tự, không tăng đôi và không làm sống lại bản cũ |
| `maxmemory` và TTL | Cố ý tạo dữ liệu cache vượt ngưỡng trong lab | Phân biệt eviction/expiration với mất ghi do failover |

Đối với fault injection, cần theo dõi **log mốc thời gian, offset replication, số ACK, role của từng node và trạng thái persistence**. Một lần test không thấy mất dữ liệu **không chứng minh RPO = 0**. Nhiều tình huống race cần điều khiển thời điểm tương đối chính xác và lặp với mạng/đĩa khác nhau để quan sát.

## 19. Bài tập tình huống: hoàn thành bài học nhưng Redis mất primary

Nền tảng học tập Java nhận `POST /users/u42/lessons/l17/complete`. Nhóm vận hành muốn dùng Redis để phục vụ dashboard nhanh, đồng thời bảo đảm người dùng không phải làm lại bài học vì một lần failover.

Dữ kiện:

1. MongoDB có thể lưu trạng thái `COMPLETED` version 8 làm **nguồn chuẩn**, hoặc nhóm có thể chọn **chỉ ghi Redis**. Hãy đánh giá hai phương án.
2. Redis có primary `P`, replica `R1` và `R2`. Ứng dụng ghi `SET progress:u42:l17 COMPLETED` và nhận `OK`.
3. `R1` đã nhận thay đổi, `R2` chưa theo kịp; primary `P` gặp sự cố.
4. `WAIT 1 1000` (nếu được gọi đúng cùng connection trước sự cố) có thể trả 1; `WAIT 2 1000` có thể không đạt đủ 2.
5. Persistence hiện tại là RDB mỗi vài phút; AOF chưa bật.
6. Một người dùng đọc dashboard qua Redis sau failover, thấy `IN_PROGRESS`.
7. Một event `PROGRESS_COMPLETED(version=8, eventId=e900)` có thể được replay từ nguồn chuẩn.
8. Một bản event `version=7` đến trễ sau `version=8`.

**Câu hỏi:**

1. `SET → OK` khẳng định được điều gì, và không khẳng định được điều gì về replica/đĩa?
2. Vì sao Sentinel/Cluster failover thành công vẫn có thể làm dashboard quay về trạng thái cũ?
3. `WAIT 1` có cho phép tuyên bố không thể mất dữ liệu không? Khi nào dùng `WAIT 2` sẽ tăng thời gian chờ?
4. Nếu bật AOF `everysec`, mức rủi ro thay đổi ra sao? `appendfsync always` đổi lấy điều gì? `WAITAOF` giúp quan sát mốc nào nếu server hỗ trợ?
5. `min-replicas-to-write 1` ngăn mọi write loss hay chỉ hạn chế ghi khi không đủ replica đủ điều kiện?
6. Để user không phải làm lại bài, nên chọn nguồn chuẩn ở đâu và thiết kế đường rebuild Redis như thế nào?
7. Khi Java timeout sau lệnh tăng điểm `INCR`, vì sao retry không có operation ID có thể gây trùng?
8. Redis cache nhận event version 7 sau version 8; cần lưu marker/so sánh version ra sao để không lùi trạng thái?
9. Nếu `GET` trả null sau failover, làm thế nào phân biệt cache miss do TTL/eviction với mất write hoặc sai routing?
10. Bạn sẽ giám sát metric nào để xác minh recovery, RTO/RPO và tỷ lệ replica ACK dưới yêu cầu?

**Gợi ý đối chiếu:**

- Chọn MongoDB nguồn chuẩn với conditional update/version và outbox bền vững, Redis là projection có thể tái tạo. API xác nhận hoàn thành dựa vào kết quả nguồn chuẩn, **không** dựa vào cache Redis.
- `WAIT` quan sát replica ACK của các write trước đó trên cùng connection, không phải cam kết disk fsync hoặc failover sẽ bảo toàn tuyệt đối.
- RDB-only có khoảng mất dữ liệu dựa trên snapshot. AOF giảm khoảng rủi ro theo chế độ fsync nhưng không phải “zero-loss switch”.
- Rebuild Redis bằng sự kiện `eventId` duy nhất và `version` tăng đơn điệu, chỉ áp dụng bản mới hơn; giữ đủ deletion watermark/idempotency state khi cần.
- Khi đọc cache stale, quay về nguồn chuẩn qua bulkhead phù hợp thay vì bắt user gửi lại thao tác hoàn thành.
- Cần test sự cố có điều khiển: primary mất trước replication, reconnect, failover và replay; không suy từ một benchmark thành bảo đảm vĩnh viễn.

## 20. Checklist và kết luận

Trước khi lưu dữ liệu quan trọng vào Redis từ Java, hãy kiểm tra:

1. **Vai trò dữ liệu:** Redis là cache/read model có thể dựng lại hay là nguồn chuẩn duy nhất?
2. **ACK:** `OK` đến từ primary nào? Có yêu cầu kiểm tra replica ACK hay AOF fsync không?
3. **Persistence:** RDB, AOF, `appendfsync` đang cấu hình gì? Có backup độc lập và kiểm thử restore không?
4. **Replication:** Có bao nhiêu replica, lag/offset hiện tại thế nào và có khả năng full resync không?
5. **Failover:** Sentinel/Cluster sẽ promote replica nào; một ghi ACK trước failover có thể biến mất không?
6. **`WAIT`/`WAITAOF`:** Có dùng đúng connection/primary, đọc kết quả số lượng xác nhận và tính vào deadline không?
7. **Điều kiện ghi:** `min-replicas-to-write` có đúng số replica/trạng thái mong đợi, và có hiểu nó không phải synchronous write acknowledgment không?
8. **Retry:** Có phân biệt `OK`, chưa đủ replication ACK và `UNKNOWN_OUTCOME`? Lệnh `INCR`/`XADD` có idempotency không?
9. **Dữ liệu biến mất hợp lệ:** TTL/eviction có được phép cho loại dữ liệu này không?
10. **Giới hạn tải:** Connection/command queue, retry budget, bulkhead và failover burst có được kiểm soát?
11. **Giám sát:** AOF/RDB status, replica offset, role changes, read staleness, RTO/RPO và cache rebuild backlog có metric không?
12. **Nhiều datastore:** Nếu Redis mất dữ liệu, nguồn MongoDB/Cassandra/Neo4j hay event log nào có thể tái tạo đúng trạng thái?
13. **Bảo mật/vòng đời:** Backup cũ có thể phục hồi dữ liệu đã xóa không, và có quy trình replay deletion events trước khi mở truy cập không?
14. **Kiểm thử:** Đã làm fault injection với replication lag, disk/fsync, restart, failover và mất ACK thực sự chưa?

**Ghi nhớ:** Trong Redis, **ACK ghi**, **replica xác nhận đã nhận cập nhật**, **AOF/RDB có khả năng phục hồi** và **mất dữ liệu thực tế sau sự cố** là những trạng thái khác nhau. `WAIT` và `WAITAOF` có thể nâng khả năng quan sát mốc bảo vệ, nhưng không xóa bỏ mọi rủi ro failover, lỗi đĩa hay retry trùng. Ứng dụng Java đáng tin cậy cần gắn độ bền với **hợp đồng nghiệp vụ**, định nghĩa RPO/RTO, lưu operation ID ổn định, đo hệ thống thật và có nguồn chuẩn cùng cơ chế rebuild khi Redis đóng vai trò cache.
