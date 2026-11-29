# WAITAOF: điều kiện hỗ trợ và phạm vi xác nhận

## 1. Bài toán: khi Redis trả OK, dữ liệu đã được lưu bền đến đâu?

Trong một hệ thống Java dùng Redis làm cache, bộ đếm, trạng thái phiên, Redis Streams hoặc nguồn dữ liệu khóa–giá trị, thao tác như **SET**, **HSET**, **INCR** và **XADD** thường hoàn thành rất nhanh. Một lệnh ghi được Redis primary trả thành công chỉ xác nhận rằng thao tác đã được xử lý theo ngữ nghĩa của lệnh. **Nó không mặc nhiên xác nhận dữ liệu đã được fsync xuống AOF của primary hoặc replica**.

Ví dụ, ứng dụng gửi:

~~~text
Client Java                  Redis primary                 Redis replica
    |                           |                               |
    |----- SET order:42 paid -->|                               |
    |<---------- OK ------------|                               |
    |                           |-------- replicate ----------->|
    |                           |--- append/fsync AOF ...        |--- fsync ...
~~~

Nếu primary mất nguồn ngay sau phản hồi OK, dữ liệu có thể chưa đến replica hoặc chưa được đồng bộ ra thiết bị lưu trữ. Tương tự, replica đã nhận lệnh không nhất thiết đã **fsync** lệnh đó xuống AOF của chính nó.

**WAITAOF** là lệnh Redis cho phép ứng dụng yêu cầu **chờ xác nhận AOF fsync** đối với những lệnh ghi trước đó trên **cùng connection**, từ Redis primary hiện tại và/hoặc một số replica. Lệnh giúp tăng mức độ an toàn dữ liệu thực tế nhưng **không phải giao thức đồng thuận**, không biến Redis thành hệ thống nhất quán mạnh và không tạo transaction bền vững với SQL hay dịch vụ thanh toán.

~~~mermaid
sequenceDiagram
    participant J as Java connection A
    participant P as Redis primary (AOF)
    participant R as Redis replica (AOF)
    J->>P: SET order:42 paid
    P-->>J: OK
    P->>R: Replicate write
    J->>P: WAITAOF 1 1 2000
    Note over P: Chờ fsync local đạt offset cần thiết
    Note over R: Chờ replica fsync offset cần thiết
    R-->>P: Báo offset AOF đã fsync
    P-->>J: [1,1] nếu cả hai đạt
~~~

Trong bài này, **menuLevel1: Nhân bản** đặt WAITAOF vào mối quan hệ giữa **replication**, **AOF persistence**, **failover** và tính đúng đắn của ứng dụng Java.

### Mục tiêu học tập

Sau khi học, bạn có thể:

1. Nêu **phiên bản, cấu hình AOF, quyền lệnh và vai trò node** cần thiết để sử dụng WAITAOF.
2. Đọc đúng cú pháp **WAITAOF numlocal numreplicas timeout** và phản hồi **hai số nguyên**.
3. Giải thích vì sao **SET rồi WAITAOF phải nằm trên cùng Redis connection**.
4. Phân biệt **WAIT xác nhận replication** với **WAITAOF xác nhận AOF fsync**.
5. Đánh giá **timeout, thiếu replica, MULTI/EXEC, Lua, Cluster và failover** mà không hứa quá mức.
6. Triển khai mẫu với **redis-cli** và **Java Jedis**, kiểm tra phản hồi theo ngưỡng đã yêu cầu.
7. Thiết kế telemetry, retry/idempotency và phương án phục hồi phù hợp với RPO/RTO.

## 2. Điều kiện tiên quyết và tính khả dụng

### 2.1. Redis phải hỗ trợ lệnh WAITAOF

**WAITAOF được Redis Open Source giới thiệu từ phiên bản 7.2.0.** Một server Redis cũ hơn có thể trả lỗi unknown command. Client Redis CLI mới không làm cho server cũ tự hỗ trợ lệnh.

Kiểm tra trên đúng endpoint mà ứng dụng sử dụng:

~~~bash
redis-cli -p 6379 INFO server
redis-cli -p 6379 COMMAND INFO WAITAOF
~~~

Kết quả **COMMAND INFO** giúp xác định server có biết lệnh, nhưng không chứng minh AOF của primary/replica đã bật hoặc topology đã đủ replica. Các môi trường managed/proxy có thể áp dụng quyền, route và hỗ trợ lệnh khác nhau; cần kiểm tra trực tiếp dịch vụ/phiên bản được triển khai.

### 2.2. WAITAOF phải được gọi trên primary

Theo ngữ nghĩa Redis, **WAITAOF không được dùng trên replica instance**. Replica có nhiệm vụ nhận và xác nhận AOF fsync với primary; ứng dụng chờ thông qua primary cho luồng ghi tương ứng.

~~~bash
redis-cli -p 6379 INFO replication
~~~

Trong kết quả, kiểm tra **role:master** (tức primary ở cách gọi hiện đại) và các thông tin replica liên quan. Nếu client chỉ kết nối tới một replica read-only, không cố gọi WAITAOF ở replica rồi coi đó là xác nhận đối với một ghi thực hiện trên primary khác.

Trong Redis Cluster, cần kết nối/route tới **primary sở hữu hash slot của key đang ghi**. Các kết nối qua proxy hoặc service endpoint phải duy trì được ngữ nghĩa **cùng connection và cùng ngữ cảnh lệnh ghi** mà WAITAOF yêu cầu.

### 2.3. Local acknowledgment yêu cầu AOF local đang bật

Cấu hình minh họa:

~~~conf
appendonly yes
appendfsync everysec
~~~

Nếu muốn yêu cầu **numlocal=1**, Redis primary phải bật **AOF**. Nếu local AOF bị tắt, **WAITAOF 1 ...** không hợp lệ và có thể trả lỗi. Bật RDB snapshot (**save**) không thay thế AOF khi mục tiêu là xác nhận local fsync bằng WAITAOF.

Một số biến thể hợp lệ về mục tiêu xác nhận:

| Mục tiêu | Tham số minh họa | Điều kiện cần |
| --- | --- | --- |
| Chỉ chờ AOF local | **WAITAOF 1 0 2000** | Primary bật AOF |
| Chỉ chờ AOF của một replica | **WAITAOF 0 1 2000** | Có replica nhận ghi và fsync AOF |
| Chờ local và một replica | **WAITAOF 1 1 2000** | Primary và ít nhất một replica có AOF hoạt động |
| Chờ local và hai replica | **WAITAOF 1 2 3000** | Primary và ít nhất hai replica có khả năng xác nhận |

Việc yêu cầu **numlocal=0** chỉ **bỏ điều kiện bắt buộc fsync local**, không có nghĩa Redis chủ động ngăn local fsync hoặc phản hồi local luôn bằng 0. Nếu AOF local đã fsync, kết quả trả về vẫn có thể ghi nhận số xác nhận local tương ứng.

### 2.4. Replica phải có AOF để cung cấp fsync acknowledgment

Replica có thể nhận và áp dụng replication stream trong RAM nhưng **không bật appendonly**. Khi đó, replica ấy không thể được xem là một bản sao đã **fsync AOF** đáp ứng mục tiêu WAITAOF.

Nên xác minh trên **từng node dự kiến dùng để xác nhận**:

~~~bash
# Trên primary:
redis-cli -p 6379 CONFIG GET appendonly
redis-cli -p 6379 INFO replication
redis-cli -p 6379 INFO persistence

# Trên replica (đúng endpoint replica, nếu có quyền):
redis-cli -p 6380 CONFIG GET appendonly
redis-cli -p 6380 INFO replication
redis-cli -p 6380 INFO persistence
~~~

Port **6380** chỉ là ví dụ cho replica lab. Không được suy ra replica bật AOF chỉ vì primary bật AOF; cấu hình và trạng thái I/O của mỗi node có thể khác.

### 2.5. ACL và môi trường triển khai

Theo tài liệu Redis, WAITAOF thuộc các nhóm ACL gồm **@slow, @blocking, @connection**. Hệ thống áp dụng quyền tối thiểu có thể cần cho phép đúng lệnh **+waitaof** theo cơ chế ACL tương ứng, thay vì cấp toàn bộ quyền quản trị.

Cần kiểm tra:

- Server thực sự hỗ trợ Redis **7.2+** hoặc dịch vụ tương thích.
- Kết nối có quyền **SET/HSET/XADD** cần thiết và **WAITAOF**.
- AOF ở những node được yêu cầu hoạt động, không bị lỗi ghi/fsync.
- Topology có đủ replica **online và theo kịp luồng ghi**.
- **Timeout phía client** đủ dài so với timeout mong đợi của lệnh chặn.

Nếu thiếu một trong các điều kiện, **không được coi phản hồi WAITAOF thấp hơn ngưỡng như một lần ghi chắc chắn chưa xảy ra**.

## 3. Cú pháp WAITAOF và cách đọc kết quả

### 3.1. Cú pháp chính thức

~~~text
WAITAOF numlocal numreplicas timeout
~~~

| Đối số | Giá trị | Ý nghĩa |
| --- | --- | --- |
| **numlocal** | **0 hoặc 1** | Yêu cầu local primary đã fsync AOF hay không |
| **numreplicas** | Số nguyên không âm | Số replica tối thiểu phải xác nhận AOF fsync |
| **timeout** | Số nguyên không âm, **mili giây** | Thời gian chờ tối đa; **0 là chờ vô hạn** |

Ví dụ:

~~~text
WAITAOF 1 1 2000
~~~

Yêu cầu: đợi **local primary** và **ít nhất một replica** đã fsync toàn bộ những lệnh ghi trước đó trên **connection hiện tại**, hoặc trả lời khi hết **2.000 ms**.

Không nhầm timeout **2000** là 2000 giây hoặc 2 phút. Trong các lệnh Redis khác như **BLPOP**, timeout có thể theo đơn vị giây; **WAITAOF dùng mili giây**.

### 3.2. Phản hồi luôn chứa hai số nguyên

WAITAOF trả một **array gồm hai integer** (trong RESP2 và RESP3):

~~~text
1) (integer) <localCount>
2) (integer) <replicaCount>
~~~

Trong đó:

- **localCount**: 0 hoặc 1, thể hiện primary local đã fsync các ghi thuộc phạm vi connection tới AOF hay chưa.
- **replicaCount**: số replica đã xác nhận fsync AOF tới offset phù hợp.

Điều kiện ứng dụng được phép công bố “đã đạt mức xác nhận yêu cầu”:

\[
\text{localCount} \geq \text{numlocal}
\quad \land \quad
\text{replicaCount} \geq \text{numreplicas}
\]

Ví dụ yêu cầu **WAITAOF 1 2 1500**:

| Phản hồi | Đạt mục tiêu? | Diễn giải |
| --- | --- | --- |
| **[1,2]** | **Có** | Local và ít nhất hai replica đã báo fsync |
| **[1,3]** | **Có** | Có nhiều replica xác nhận hơn mức yêu cầu |
| **[1,1]** | **Không** | Local đạt, chỉ một replica xác nhận |
| **[0,2]** | **Không** | Hai replica đạt, local chưa đạt |
| **[0,0]** | **Không** | Chưa có các xác nhận cần thiết tại thời điểm phản hồi |

**WAITAOF không trả boolean SUCCESS/FAILED để thay ứng dụng đánh giá ngưỡng.** Ngay cả khi timeout, nó vẫn trả những số đếm xác nhận hiện có; timeout không làm dữ liệu đã ghi bị rollback.

### 3.3. Một số trường hợp thử nhanh

~~~text
SET lab:wa:example "v1"
WAITAOF 1 0 2000
=> thường [1,0] nếu AOF local hoạt động đúng

WAITAOF 1 1 2000
=> [1,1] nếu có replica AOF xác nhận kịp
=> [1,0] cũng có thể xảy ra khi không có replica đủ điều kiện
~~~

**Hai lệnh SET và WAITAOF phải chạy trên cùng connection.** Đây là các dòng minh họa trong một phiên **redis-cli tương tác duy nhất**, không phải hai lời gọi redis-cli độc lập được khởi tạo nối tiếp từ shell.

### 3.4. Hết timeout không có nghĩa thao tác ghi thất bại

~~~text
T0: SET lab:wa:order:42 paid -> OK
T1: WAITAOF 1 1 500
T2: primary đã fsync nhưng replica chưa kịp
T3: 500 ms hết hạn -> [1,0]
T4: replica có thể fsync sau đó
~~~

Tại T3, ứng dụng chỉ biết mục tiêu **local + 1 replica chưa được xác nhận đủ trong thời gian chờ**. Nó không biết rằng SET đã bị đảo ngược (vì Redis không rollback SET như vậy), cũng không thể suy ra replica **vĩnh viễn** sẽ không nhận dữ liệu.

Thiết kế API nên có trạng thái riêng như **ACK_LEVEL_NOT_MET** hoặc **UNCERTAIN_DURABILITY**, rồi kiểm tra lại bằng cơ chế thích hợp thay vì lặp ghi không idempotent.

### 3.5. Timeout bằng 0 có nghĩa chờ vô hạn

~~~text
WAITAOF 1 1 0
~~~

Nếu replica cần thiết không thể cung cấp AOF fsync, request có thể **chờ vô hạn** theo ngữ nghĩa Redis, trừ khi client disconnect hoặc điều kiện khác chấm dứt. Trong API Java/HTTP production, thường nên đặt **timeout hữu hạn** và chính sách cancellation rõ ràng.

Đặc biệt, dùng timeout Redis 2 giây trong khi client command timeout chỉ 500 ms có thể khiến **client timeout trước khi Redis trả kết quả**, làm tăng số tình huống chưa biết mức xác nhận thực tế.

## 4. Phạm vi xác nhận theo connection và replication offset

### 4.1. Vì sao phải dùng cùng connection?

Redis ghi nhớ một **replication offset liên quan những lệnh ghi gần nhất do mỗi client connection thực hiện**. Khi WAITAOF được gọi, Redis dùng mốc đó để xác định local và các replica nào đã fsync một offset bằng hoặc vượt mốc cần xác nhận.

~~~mermaid
flowchart LR
    C["Connection A"] --> W["SET key=v1"]
    W --> O["Redis ghi nhận offset ghi của A"]
    O --> B["WAITAOF trên A"]
    B --> P["Kiểm tra offset local đã fsync"]
    B --> R["Kiểm tra offset replica đã fsync"]
    P --> D["[localCount, replicaCount]"]
    R --> D
~~~

Điểm quan trọng là **WAITAOF không kiểm tra một key bất kỳ theo tên, không đọc lại giá trị key và không kiểm tra mọi thao tác ghi của tất cả client trong hệ thống**. Nó xác nhận những lệnh ghi **thuộc ngữ cảnh connection gọi lệnh**, đến mốc mà Redis đã theo dõi.

### 4.2. Mẫu đúng và sai

Mẫu **đúng** trong cùng một kết nối:

~~~text
Connection A:
    SET lab:wa:order:42 paid
    WAITAOF 1 1 2000
    -> kiểm tra [local, replicas]
~~~

Mẫu **sai**:

~~~text
Connection A:
    SET lab:wa:order:42 paid

Connection B:
    WAITAOF 1 1 2000
~~~

Connection B không mang cùng mốc ghi của A. Dù B trả một số xác nhận nào đó, kết quả **không phải bằng chứng được thiết kế để xác nhận chính lệnh SET trên A**.

Tương tự, hai lần chạy sau từ shell **không giữ cùng kết nối**:

~~~bash
# CỐ Ý MINH HỌA CÁCH SAI: hai process redis-cli khác nhau.
redis-cli -p 6379 SET lab:wa:order:42 paid
redis-cli -p 6379 WAITAOF 1 1 2000
~~~

Hãy dùng một phiên **redis-cli tương tác** hoặc một **client Java giữ connection chuyên dụng** cho cả thao tác ghi và WAITAOF.

### 4.3. Nhiều lệnh ghi liên tiếp trên cùng connection

~~~text
Connection A:
    HSET lab:wa:order:42 status paid
    INCR lab:wa:metrics:paid
    XADD lab:wa:events * orderId 42 event paid
    WAITAOF 1 1 2500
~~~

Nếu những lệnh ghi hợp lệ đã thực hiện trên cùng primary, WAITAOF nhằm chờ các xác nhận AOF fsync đến mốc chứa **toàn bộ các lệnh ghi trước đó của connection A**, không cần gọi WAITAOF sau từng lệnh.

Nhưng **ba lệnh trên không trở thành transaction nguyên tử** chỉ vì chúng được gửi trước một WAITAOF. Giữa các lệnh có thể có cập nhật từ client khác, và nếu một lệnh lỗi runtime thì những ghi khác vẫn có thể thành công.

Khi ba bước phải giữ cùng một bất biến nghiệp vụ, cân nhắc **lệnh nguyên tử, MULTI/EXEC hoặc Lua/Function** trước, rồi gọi WAITAOF sau khi thao tác hợp lệ hoàn tất.

### 4.4. Chia connection trong Java có thể làm mất ranh giới xác nhận

Một số Java client/pool có thể cấp connection khác nhau cho hai lời gọi API. Ví dụ:

~~~text
repository.saveOrder()  -> borrow connection #12 -> HSET -> release
durability.waitForAof() -> borrow connection #03 -> WAITAOF
~~~

Dù hai thao tác dùng cùng Redis hostname, chúng **không** thuộc cùng connection. Không thiết kế một helper WAITAOF không nhận ngữ cảnh connection rồi giả định nó có thể xác nhận mọi lệnh trước đó do các service khác phát ra.

Nên thực thi:

~~~text
borrow dedicated connection
    write(command)
    waitAOF(requiredLocal, requiredReplicas, timeout)
    check reply counts
release connection
~~~

Nếu dùng transaction, giữ độc quyền connection từ **MULTI đến EXEC rồi WAITAOF**. Với Redis Cluster, còn cần đúng connection/router của **primary slot tương ứng**.

### 4.5. WAITAOF không tự xác nhận thao tác đã thực sự thành công

Nếu client gửi một lệnh **HSET sai kiểu** và Redis trả WRONGTYPE, sau đó gọi WAITAOF, phản hồi fsync không biến lệnh lỗi thành một thay đổi thành công. Ứng dụng phải kiểm tra:

1. **Lệnh ghi** có phản hồi hợp lệ và đạt điều kiện nghiệp vụ?
2. **WAITAOF** có đạt ngưỡng local/replica đã yêu cầu?
3. Có cần kiểm tra thêm **dữ liệu/commit ở hệ ngoài Redis**?

Phải thỏa cả ba nhóm điều kiện tương ứng với hợp đồng nghiệp vụ. Một WAITAOF [1,1] không thể thay cho việc kiểm tra nội dung mà application vừa cố ghi.

## 5. WAIT và WAITAOF khác nhau ở điểm nào?

### 5.1. WAIT chờ replica nhận dữ liệu, WAITAOF chờ AOF fsync

Redis có lệnh **WAIT** từ các phiên bản cũ:

~~~text
WAIT numreplicas timeout
~~~

**WAIT** chờ số replica xác nhận đã nhận/áp dụng replication stream đến offset ghi liên quan connection. Nó không yêu cầu replica đã **fsync AOF** tới đĩa.

**WAITAOF** chờ local và/hoặc replica xác nhận **AOF fsync** đến offset tương ứng:

~~~text
WAITAOF numlocal numreplicas timeout
~~~

| Tiêu chí | **WAIT** | **WAITAOF** |
| --- | --- | --- |
| Phiên bản Redis Open Source | Từ **3.0.0** | Từ **7.2.0** |
| Mục tiêu chính | Tăng xác nhận bản ghi đã được **replica nhận** | Tăng xác nhận bản ghi đã được **AOF fsync** |
| Tham số local | Không có | **numlocal 0/1** |
| Tham số replica | Số replica cần ACK replication | Số replica cần ACK AOF fsync |
| Cần AOF? | **Không** để chờ replication receipt | **Có** trên các node cần xác nhận fsync |
| Kết quả | Một số nguyên: replica count | Hai số nguyên: **[local, replica]** |
| Timeout 0 | Chờ vô hạn | Chờ vô hạn |
| Gắn với connection? | Có | Có |
| Biến Redis thành strongly consistent? | **Không** | **Không** |

### 5.2. Một replica ACK cho WAIT vẫn có thể mất dữ liệu

Ví dụ:

~~~text
Primary SET event:1 accepted
Replica nhận và áp dụng trong RAM
WAIT 1 1000 -> 1
Replica chưa fsync AOF
Mất điện đồng thời -> không chắc AOF replica còn bản ghi
~~~

Với WAITAOF, nếu replica được yêu cầu có AOF và xác nhận fsync, kết quả cho biết **mức lưu bền bổ sung** mà WAIT không xác nhận. Tất nhiên, nếu toàn bộ hạ tầng lưu trữ hỏng hoặc failover chọn replica chưa có dữ liệu, vẫn có thể mất cập nhật.

### 5.3. Hai lệnh không thay thế nhau trong mọi cấu hình

Nếu Redis primary **không bật AOF**, bạn vẫn có thể dùng **WAIT** để đợi replica ACK replication; nhưng **WAITAOF numlocal=1** là không hợp lệ.

Nếu một replica có replication link ổn định nhưng AOF của replica bị tắt, WAIT có thể báo ACK; **WAITAOF không thể coi replica đó đã fsync AOF**.

Với Redis chỉ dùng **RDB snapshots**, WAITAOF không phải lệnh “chờ snapshot tiếp theo thành công”. Muốn kiểm tra RDB phải dùng cơ chế quan sát **BGSAVE/LASTSAVE/INFO persistence** phù hợp, không giả mạo xác nhận RDB bằng WAITAOF.

### 5.4. Có nên gọi WAIT rồi WAITAOF liên tiếp?

Trong một số hệ thống, WAITAOF đã là yêu cầu mạnh hơn tại các node có AOF. Gọi cả hai lệnh có thể giúp đo **replication ACK** và **fsync ACK** riêng rẽ, nhưng cũng tăng thời gian chờ và độ phức tạp.

Nên chọn dựa trên mục tiêu:

- Cần biết dữ liệu đã đến một số replica: **WAIT**.
- Cần biết local/replica đã fsync AOF: **WAITAOF**.
- Cần cả metric trung gian lẫn cuối: có thể gọi cả hai theo chính sách, **giữ cùng connection** và đo latency.

Không suy ra nếu **WAIT trả 2** thì **WAITAOF replicaCount chắc chắn cũng là 2 ngay lúc đó**; replica có thể chưa fsync.

## 6. Fsync, appendfsync và thời gian chờ thực tế

### 6.1. BA chế độ appendfsync

Redis AOF có các chính sách thường gặp:

~~~conf
appendonly yes
appendfsync always

# Hoặc:
# appendfsync everysec
# appendfsync no
~~~

| Chính sách | Hành vi cơ bản | Ảnh hưởng khi gọi WAITAOF |
| --- | --- | --- |
| **always** | Redis yêu cầu đồng bộ AOF rất thường xuyên khi ghi | Có thể ACK fsync gần thời điểm ghi hơn, nhưng tăng chi phí latency/disk |
| **everysec** | Redis chủ động fsync định kỳ, thường khoảng mỗi giây | WAITAOF có thể phải chờ chu kỳ fsync tiếp theo |
| **no** | Không chủ động fsync theo mỗi ghi/giây như hai chính sách trên; nhường quyết định cho OS/cơ chế triển khai | Không nên kỳ vọng WAITAOF đạt ngưỡng với thời hạn ngắn; kiểm tra trên version/config thực |

**WAITAOF không tự đổi appendfsync thành always** và không được xem như phép màu để ép mọi hệ thống đĩa ngay lập tức hoàn thành. Khi chính sách fsync chậm hoặc storage nghẽn, lệnh có thể chờ đến timeout.

### 6.2. Ví dụ chọn timeout thực tế

Một ứng dụng muốn chờ local và một replica có AOF:

~~~text
Redis appendfsync:  everysec
WAITAOF:           1 1 2500
Client timeout:    lớn hơn tổng thời gian vận hành dự kiến
HTTP deadline:     phù hợp với ngân sách p99 của endpoint
~~~

**2.500 ms chỉ là thông số minh họa**, không phải giá trị mặc định được khuyến nghị. Nếu disk p99 fsync vượt 2.500 ms hoặc replica lag, ngưỡng thường xuyên không đạt. Nếu đặt deadline 20 giây cho mọi request checkout chỉ để đợi AOF, trải nghiệm có thể tệ và giảm số kết nối sẵn sàng.

Hãy benchmark theo **số replica, throughput ghi, kích thước payload, fsync mode, network RTT, topology và loại ổ đĩa**. Có thể cấp mức xác nhận khác nhau cho cache không quan trọng và trạng thái nghiệp vụ cần bền.

### 6.3. WAITAOF chặn client đang gọi, không chặn toàn Redis như BGSAVE đồng bộ

WAITAOF là một **blocking command** theo nghĩa connection đang gọi có thể phải đợi đủ xác nhận. Redis vẫn phục vụ request từ các connection khác theo cơ chế bình thường; lệnh chờ không phải một mutex khóa toàn bộ dataset.

Nhưng nếu quá nhiều request đồng thời gọi WAITAOF:

- Số connection đang chờ tăng, chiếm slot trong connection pool.
- Độ trễ end-to-end có thể tăng.
- Khi replica chậm, nhiều request cùng đợi đến timeout.
- Ứng dụng Java có thể bị thread starvation nếu dùng client đồng bộ và pool quá nhỏ.

Không dùng **timeout=0** cho endpoint web không có cơ chế hủy và không chấp nhận chờ vô hạn.

### 6.4. Fsync acknowledgment khác tính bền vững tuyệt đối của thiết bị

Fsync acknowledgment thể hiện Redis/hệ điều hành xác nhận đã đồng bộ đến offset tương ứng theo giao thức. Nó **không** thể loại trừ mọi tình huống lỗi như firmware/controller nói sai, mất cùng lúc nhiều thiết bị, corruption, filesystem hỏng, xóa nhầm hoặc failover chọn node không có offset đó.

Vì thế WAITAOF cải thiện độ tin cậy trong các kịch bản được thiết kế nhưng **không phải bằng chứng RPO=0 cho mọi dạng sự cố**.

### 6.5. Đừng quên chi phí của quá trình AOF rewrite

**BGREWRITEAOF** có thể tạo base AOF mới và các phần incremental theo thiết kế Redis hiện đại. Trong lúc rewrite, vẫn có cập nhật mới và I/O, khiến độ trễ fsync, độ trễ replica và memory/disk pressure tăng.

Theo dõi thêm **INFO persistence**, disk free và các metric fsync để phân biệt “không có replica” với “replica có nhưng chưa fsync vì disk đang quá tải”.

## 7. WAITAOF trong topology replication: xác nhận được gì và chưa được gì?

### 7.1. Replication bất đồng bộ là điểm xuất phát

Redis replication thông thường là **asynchronous**. Khi primary xử lý SET, nó không nhất thiết phải chờ mọi replica trước khi trả OK. Replica theo dõi luồng replication và báo tiến độ đã xử lý; với WAITAOF, Redis còn có tiến độ đã **fsync AOF**.

~~~mermaid
flowchart TB
    C["Java: SET + WAITAOF 1 2 2000"] --> P["Primary / AOF local"]
    P --> R1["Replica A / AOF"]
    P --> R2["Replica B / AOF"]
    P --> R3["Replica C / AOF"]
    R1 --> A["A xác nhận offset đã fsync"]
    R2 --> B["B xác nhận offset đã fsync"]
    R3 --> D["C có thể chậm/chưa xác nhận"]
    A --> E["Primary đếm 2 replica đạt yêu cầu"]
    B --> E
    E --> F["Trả [1,2] nếu local cũng đạt"]
~~~

Yêu cầu **numreplicas=2** không đồng nghĩa phải chờ **mọi replica** nếu cụm có ba replica và đã có hai replica xác nhận. Đây là yêu cầu **số lượng**, không phải danh sách đích có tên cụ thể.

### 7.2. Không xác nhận replica được chọn trong failover

Giả sử primary P có ba replica A, B, C:

~~~text
P ghi event-42.
A và B đã fsync AOF.
C đang chậm, chưa nhận hoặc chưa fsync.
WAITAOF 1 2 2000 -> [1,2].

Sự cố sau đó làm P/A/B không khả dụng;
chỉ C còn khả dụng và được cân nhắc promote.
~~~

Lệnh WAITAOF đã **đạt yêu cầu xác nhận** tại thời điểm nó trả lời. Tuy nhiên, nó **không ra lệnh cho cơ chế failover chỉ được promote một replica trong A/B**, và cũng không tạo cam kết đồng thuận về bản ghi. Nếu một replica chưa có event được promote trong điều kiện cụ thể, dữ liệu vừa xác nhận ở các node khác có thể không xuất hiện trên primary mới.

Các cơ chế lựa chọn leader, quorum và tính sống của Cluster/Sentinel có quy tắc riêng; **WAITAOF không thay thế các quy tắc đó**.

### 7.3. Một ACK local không bảo vệ trước mất node/volume

~~~text
SET event-43 -> OK
WAITAOF 1 0 2000 -> [1,0]
Primary bị hỏng ổ hoàn toàn và không có replica/backup
~~~

Tại thời điểm WAITAOF trả [1,0], Redis đã có xác nhận AOF fsync tại local. Nhưng khi **cả thiết bị chứa dữ liệu** bị mất, không còn file nào để phục hồi. Cần **replication, backup độc lập và DR** theo yêu cầu.

Tương tự, replica AOF có thể cùng bị ảnh hưởng nếu lưu trên cùng rack, vùng điện hoặc hệ lưu trữ dùng chung. Số ACK không nói cho ứng dụng biết tính độc lập vật lý của các failure domain.

### 7.4. WAIT/WAITAOF không sao lưu một lịch sử trước lỗi logic

Nếu một ứng dụng có bug:

~~~text
SET balance:42 100
WAITAOF 1 2 2000 -> [1,2]
DEL balance:42      -- lỗi ứng dụng/người vận hành
WAITAOF 1 2 2000 -> [1,2]
~~~

Lần WAITAOF thứ hai có thể xác nhận rằng **thao tác xóa sai đã được fsync** trên nhiều node. Nó không giữ một phiên bản trước đó để bạn hồi phục tùy ý.

Vì vậy, **replication + AOF acknowledgment không thay cho backup có retention**, quyền xóa hạn chế và khả năng dựng lại từ nguồn có thẩm quyền.

### 7.5. Cân nhắc số replica yêu cầu theo mức sẵn sàng

| Chính sách | Lợi ích | Đánh đổi |
| --- | --- | --- |
| **1 local, 0 replica** | Không phụ thuộc replica | Mất primary/disk có thể mất dữ liệu nếu không có bản khác |
| **0 local, 1 replica** | Cần bản fsync ở ít nhất một replica | Primary không bắt buộc fsync, replica có thể không sẵn |
| **1 local, 1 replica** | Có thêm một node fsync ngoài primary | Latency/tỷ lệ timeout chịu phụ thuộc replica |
| **1 local, 2 replicas** | Nhiều bản fsync hơn | Có thể giảm availability của điều kiện ACK khi một replica chậm |

Chọn ngưỡng theo **SLO**, mục tiêu dữ liệu và số replica thật sự đang phục vụ. Không yêu cầu hai replica ở một cụm thực tế chỉ có một replica rồi xem timeout thường trực là lỗi của Redis.

### 7.6. Khi replica đã fsync, dữ liệu vẫn có thể chưa đồng bộ với SQL

Một quy trình:

~~~text
Redis SET reservation:42 confirmed
WAITAOF 1 1 2000 -> [1,1]
SQL INSERT reservation -> lỗi
~~~

Kết quả WAITAOF chỉ nói về **AOF fsync của những ghi Redis liên quan**. Nó không làm SQL transaction thành công, không rollback Redis và không hứa sẽ có một event được xử lý bởi hệ thống khác.

Khi cần cập nhật xuyên Redis và SQL/payment, dùng **transactional outbox/inbox, idempotency, state machine và đối soát** ở nguồn có thẩm quyền.

## 8. MULTI/EXEC, WATCH và Lua: đặt WAITAOF ở đâu?

### 8.1. Đặt WAITAOF sau EXEC trên cùng connection

Nếu cần nhiều lệnh Redis được thực thi theo transaction:

~~~text
Connection A:
    MULTI
    HSET order:{42}:state status paid
    INCR order:{42}:metrics
    EXEC
    WAITAOF 1 1 2000
~~~

Đây là cách phân tách rõ:

1. **MULTI/EXEC** tạo phạm vi các lệnh được Redis xếp rồi thực thi liền nhau.
2. **Đánh giá kết quả EXEC** để xác định các lệnh cần thiết có thành công không.
3. **WAITAOF sau EXEC**, trên cùng connection, chờ các xác nhận fsync cần thiết.
4. **Đánh giá cặp count** trước khi quyết định mức bảo đảm trả cho caller.

Nếu EXEC gặp lỗi runtime như WRONGTYPE trong một phần tử kết quả, những lệnh khác **vẫn có thể đã chạy**. WAITAOF không rollback hay biến những lệnh lỗi thành thành công. Cần xử lý nguyên tắc an toàn nghiệp vụ riêng.

### 8.2. WAITAOF ở bên trong MULTI không phải barrier blocking

Mẫu dễ gây nhầm:

~~~text
MULTI
SET lab:wa:tx:status accepted
WAITAOF 1 1 2000
EXEC
~~~

Trong ngữ cảnh **MULTI/EXEC** không cho phép blocking theo cách thông thường, **WAITAOF không chờ đủ ngưỡng** mà trả ngay số count hiện có lúc chạy. Nó **không** có nghĩa sau EXEC mọi thao tác đã đạt local + replica AOF fsync.

Do đó, khi cần chờ thực sự, hãy dùng **WAITAOF sau EXEC**, không đặt nó trong danh sách command queue chỉ để giảm số round trip.

### 8.3. Lua script/Redis Functions cũng không phải nơi chờ fsync

Theo tài liệu Redis, khi WAITAOF được gọi trong **context không cho phép blocking**, chẳng hạn script, nó **không chờ** mà chỉ trả số xác nhận tại thời điểm đó.

Mẫu hợp lý:

~~~text
Connection A:
    EVAL <script kiểm tra điều kiện và ghi> ...
    // kiểm tra script trả kết quả nghiệp vụ đúng
    WAITAOF 1 1 2000
    // kiểm tra số xác nhận local/replicas
~~~

Một script Redis thường chạy nguyên tử đối với các lệnh Redis khác trên cùng server, nhưng **lỗi runtime không tự rollback tất cả ghi đã thực hiện trước lỗi**. WAITAOF chỉ thêm khả năng đợi xác nhận log, không sửa ngữ nghĩa đó.

### 8.4. WATCH và optimistic locking

Với **WATCH**, ứng dụng đọc dữ liệu rồi ra quyết định ở client:

~~~text
WATCH stock:{42}
GET stock:{42}
if stock >= requested:
    MULTI
    DECRBY stock:{42} requested
    EXEC
    nếu EXEC commit thành công:
        WAITAOF 1 1 2000
else:
    UNWATCH
~~~

Hai điều cần nhớ:

- **WATCH + GET + EXEC phải dùng cùng connection**.
- **EXEC abort** không giống **WAITAOF timeout**: abort nghĩa là transaction có giám sát không được commit, còn timeout WAITAOF thường xảy ra **sau khi lệnh ghi đã thực thi** nhưng chưa xác nhận đủ mức fsync.

Nếu chỉ cần kiểm tra stock rồi trừ trong một bước, một Lua script ngắn có thể đơn giản hơn WATCH với nhiều round trip; sau đó vẫn có thể gọi WAITAOF trên connection dùng thực thi script.

### 8.5. Giới hạn với module/script propagation đặc biệt

Redis có khả năng để một số **module hoặc Lua script tạo thay đổi chỉ được propagate tới AOF mà không có luồng replication tương ứng**. Tài liệu WAITAOF nêu các trường hợp dùng cơ chế module propagation đặc biệt hoặc **redis.set_repl** như tình huống **không tương thích với cách WAITAOF hiện được triển khai**, có thể dẫn đến hành vi không đúng.

Vì vậy:

1. Nếu ứng dụng dùng module Redis hoặc script **điều chỉnh propagation**, không mặc định WAITAOF áp dụng chính xác như lệnh SET thông thường.
2. Kiểm thử trên đúng module/script/phiên bản Redis, đánh giá các cảnh báo tương thích.
3. Với yêu cầu durability quan trọng, ưu tiên hành vi ghi chuẩn được Redis hỗ trợ chính thức.

Không tự tạo script AOF-only rồi dùng WAITAOF làm chứng cứ rằng replica đã fsync đầy đủ luồng ghi tương ứng.

## 9. Redis Cluster: ranh giới của một shard, không phải toàn cụm

### 9.1. Mỗi lệnh ghi một key thuộc một hash slot

Redis Cluster có **16.384 hash slot**. Khi Java thực hiện:

~~~text
SET order:{42}:status paid
SET order:{43}:status paid
~~~

hai key với hash tag khác nhau **có thể thuộc các slot/master khác nhau**. Một lệnh WAITAOF trên một connection đến primary của slot 42 **không tự xác nhận ghi trên primary khác của slot 43**.

~~~mermaid
flowchart TD
    A["Ứng dụng Java Redis Cluster"] --> B["SET order:{42}:status"]
    A --> C["SET order:{43}:status"]
    B --> P1["Primary shard 1"]
    C --> P2["Primary shard 2"]
    P1 --> W1["WAITAOF cho stream ghi tại shard 1"]
    P2 --> W2["WAITAOF cho stream ghi tại shard 2"]
    W1 --> R["Tổng hợp kết quả từng shard ở ứng dụng"]
    W2 --> R
~~~

Đây là **hai xác nhận riêng**, không phải một transaction atomic toàn cụm. Nếu shard 1 đạt ngưỡng và shard 2 timeout, một nửa thao tác liên shard có thể đã chạy hoặc được fsync, nửa còn lại không chắc trạng thái.

### 9.2. Không tự động coi cluster-aware client bảo đảm same-connection cho WAITAOF

Một client Redis Cluster-aware có thể định tuyến **SET keyA** tới node A, sau đó **WAITAOF** không chứa tên key lại đi qua một route/connection khác theo API thư viện. Do WAITAOF phụ thuộc **ngữ cảnh connection của thao tác ghi**, thiết kế phải xác nhận được:

- Command ghi đi tới primary nào, connection nào?
- Lời gọi WAITAOF được thực hiện trên **chính connection primary** đó hay không?
- Khi có MOVED/ASK, client có giữ được mốc ghi cần đợi không?
- Driver/proxy có tự tách connection hoặc multiplex request từ nhiều caller không?

Nếu API cấp cao không bảo đảm điều này, cần dùng **kết nối dành riêng tới node sở hữu slot**, hoặc một API có hỗ trợ rõ ràng ngữ nghĩa WAITAOF trong Cluster theo phiên bản đang dùng.

### 9.3. Hash tag giải quyết cùng slot, không giải quyết mọi bài toán durability

~~~text
order:{concert-42}:stock
order:{concert-42}:reservation
~~~

Hai key dùng cùng hash tag **{concert-42}** nên có thể nằm cùng slot, cho phép một transaction/script multi-key hợp lệ. Sau khi commit, bạn có thể yêu cầu WAITAOF cho **primary xử lý slot đó**, nếu giữ đúng connection.

Nhưng đưa mọi order vào **{all}** để dễ giao dịch có thể tạo **hot slot** và dồn I/O/fdatasync liên quan vào một master; cần cân nhắc phân bố tải và giới hạn độ lớn phạm vi atomic.

### 9.4. Resharding và failover giữa SET và WAITAOF

Trong Redis Cluster, chủ sở hữu slot có thể đổi khi resharding hoặc failover. Nếu connection bị ngắt sau khi SET nhưng trước WAITAOF:

~~~text
SET -> primary A trả OK
primary A hoặc network gặp sự cố
client reconnect đến primary B
WAITAOF trên connection mới
~~~

WAITAOF trên B **không tự tái tạo ngữ cảnh offset của SET trước đó trên A**. Kết quả ghi đã xảy ra hay chưa bền vững lúc mất kết nối có thể phải được xác minh bằng request ID, bản ghi nghiệp vụ hoặc quy trình đối soát.

Đừng viết **catch (Exception) { redis.set(...); redis.waitAOF(...); }** rồi coi retry là an toàn cho lệnh INCR, XADD * hoặc trừ stock không có idempotency.

### 9.5. Không có quorum toàn Cluster chỉ từ một mảng [1,N]

Phản hồi **[1,2]** có nghĩa **một local primary và hai replica tương ứng của ngữ cảnh ghi đã xác nhận fsync**. Nó **không** nghĩa tất cả primary trong Redis Cluster đã fsync hoặc toàn cụm đã biểu quyết chấp thuận một transaction toàn hệ thống.

Khi transaction thực sự xuyên nhiều shard hoặc hệ ngoài Redis cần tính nhất quán mạnh, sử dụng cơ chế nghiệp vụ/DB thích hợp: transactional outbox, idempotency, reconcile, hoặc hệ thống có hỗ trợ atomic commit/phối hợp đa node cần thiết.

## 10. Java với Jedis: ghi và đợi WAITAOF trên một connection

### 10.1. Vì sao chọn một connection Jedis trực tiếp trong ví dụ?

Trong Java có thể dùng Lettuce hoặc Jedis. Ví dụ sau dùng **Jedis 7.5.x** vì API **waitAOF(long numLocal, long numReplicas, long timeout)** được cung cấp trực tiếp và trả về **KeyValue<Long, Long>**.

**Jedis instance** trong ví dụ giữ một **connection đơn** trong phạm vi khối try-with-resources. Điều này minh họa rõ yêu cầu **SET và WAITAOF dùng chính cùng connection**.

Không dùng chung một Jedis instance đơn giữa nhiều thread mà không có cơ chế đồng bộ; trong ứng dụng nhiều request, quản lý pool/lease connection theo vòng đời thao tác, đảm bảo không chuyển connection giữa write và WAITAOF.

### 10.2. Ví dụ độc lập: yêu cầu fsync local

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.util.KeyValue;

public final class RedisWaitAofExample {
    private static final String KEY = "lab:wa:java:state";

    private RedisWaitAofExample() {}

    public static void main(String[] args) {
        // Lab Redis primary tại localhost:6385, AOF đã bật.
        // connect timeout = 3000 ms; socket read timeout = 5000 ms.
        try (Jedis jedis = new Jedis("127.0.0.1", 6385, 3000, 5000)) {
            String reply = jedis.set(KEY, "accepted");
            if (!"OK".equals(reply)) {
                throw new IllegalStateException("SET was not accepted");
            }

            // Cùng đối tượng Jedis = cùng connection của lời gọi SET.
            KeyValue<Long, Long> ack = jedis.waitAOF(1, 0, 2500);
            long local = ack.getKey();
            long replicas = ack.getValue();

            System.out.printf("WAITAOF: local=%d replicas=%d%n",
                    local, replicas);

            if (local >= 1) {
                System.out.println("Required local AOF fsync confirmed");
            } else {
                // KHÔNG kết luận SET bị rollback / chưa thực thi.
                System.err.println("Required fsync level not confirmed");
            }
        }
    }
}
~~~

Với Redis **7.2+** và AOF local hoạt động tốt, phản hồi thường là **[1,0]**. Ví dụ cần Jedis có phương thức **waitAOF**, một server Redis lab đúng port, không cần replica vì **numreplicas=0**.

Nếu timeout phía Redis là 2.500 ms, client socket read timeout được đặt lớn hơn để giảm khả năng client tự ngắt quá sớm. Mức 5.000 ms chỉ phù hợp minh họa; production còn phải tính network RTT, pool wait, deadline HTTP và khả năng hủy lệnh.

### 10.3. Đợi local và một replica

Khi lab có replica bật AOF:

~~~java
// Nằm trên CÙNG Jedis connection đã thực hiện lệnh ghi.
KeyValue<Long, Long> ack = jedis.waitAOF(1, 1, 2500);
long local = ack.getKey();
long replicas = ack.getValue();

boolean levelReached = local >= 1 && replicas >= 1;
if (!levelReached) {
    // Bản ghi vẫn có thể đã thực thi trong Redis.
    // Chuyển sang quy trình xác minh/đối soát phù hợp.
}
~~~

**Không** coi giá trị **getValue()** là value của Redis key vừa SET. Ở đây **KeyValue** là cặp kết quả thống kê WAITAOF: **getKey() = local count, getValue() = replica count**.

### 10.4. Kết quả cần được biểu diễn thành các trạng thái khác nhau

Một ứng dụng nên phân biệt:

| Trạng thái | Dữ liệu đã biết |
| --- | --- |
| **WRITE_REJECTED** | Lệnh ghi trả lỗi hoặc không được chấp nhận theo hợp đồng |
| **WRITE_APPLIED_ACK_MET** | Ghi được chấp nhận và WAITAOF đạt ngưỡng yêu cầu |
| **WRITE_APPLIED_ACK_SHORT** | Ghi được chấp nhận nhưng WAITAOF trả count chưa đủ |
| **WRITE_OUTCOME_UNKNOWN** | Mất kết nối/timeout khi gửi hoặc nhận kết quả ghi; chưa biết có commit không |
| **DURABILITY_OUTCOME_UNKNOWN** | Ghi đã được chấp nhận nhưng client mất phản hồi WAITAOF |

Nếu **WRITE_APPLIED_ACK_SHORT**, không tự gọi lại **INCR** hay **XADD \***, vì những thao tác này có thể tạo tác động thứ hai. Nếu **DURABILITY_OUTCOME_UNKNOWN**, kết quả fsync có thể đã đạt sau khi client không nhận được reply.

### 10.5. Với connection pool, phải pin physical connection

Mẫu an toàn về mặt cấu trúc:

~~~text
try (resource = pool.borrowConnection()) {
    resource.write(command)
    result = resource.waitAOF(local, replicas, timeout)
    check result
}
~~~

**Không nên** triển khai hai service method độc lập dùng pool với giả định:

~~~text
orderRepository.saveRedis()     // pool có thể cấp connection A
durabilityService.waitForAof()  // pool có thể cấp connection B
~~~

Ngay cả khi hostname giống nhau, đó không phải bảo đảm về connection context. Nếu dùng **Lettuce**, cần một API/đường raw command hỗ trợ WAITAOF trên **StatefulRedisConnection đã ghi** theo phiên bản, bảo đảm decoding response hai phần và routing đúng primary. Không tự bịa một phương thức Lettuce chỉ vì tên lệnh có trong Redis.

### 10.6. Không đặt WAITAOF trong một pipeline không đọc kết quả

Có thể giảm RTT bằng cách gửi những lệnh theo thứ tự trên connection, nhưng **phải đọc và kiểm tra**:

~~~text
SET key value -> response OK
WAITAOF 1 1 2500 -> response [1,N]
~~~

Nếu ứng dụng fire-and-forget toàn bộ, nó không biết liệu lệnh ghi đã trả WRONGTYPE/READONLY, liệu WAITAOF báo thiếu replica, hoặc connection đã bị mất sau khi thực hiện ghi hay không. **Pipeline không thay thế hợp đồng xác nhận mức độ lưu bền**.

## 11. Thực hành redis-cli: xác nhận AOF local

### 11.1. Chuẩn bị Redis lab độc lập

Bài lab không thay đổi Redis production. Dùng một Redis container **7.2+** cô lập và chỉ tạo key **lab:wa:**:

~~~bash
# Ví dụ Docker trên Bash/WSL, dùng port localhost 6385.
# Chỉ chạy khi tên container và cổng chưa có ứng dụng khác sử dụng.
docker run -d --name lab-waitaof-primary \
  -p 127.0.0.1:6385:6379 \
  redis:7.4 redis-server \
  --appendonly yes --appendfsync everysec --save ""
~~~

Docker image/phiên bản phải được đội vận hành cho phép. Container không có volume riêng trong ví dụ; **xóa container sẽ xóa dữ liệu trong writable layer của nó**, nên chỉ dùng dữ liệu lab.

Kiểm tra:

~~~bash
docker exec lab-waitaof-primary redis-cli PING
docker exec lab-waitaof-primary redis-cli INFO server
docker exec lab-waitaof-primary redis-cli CONFIG GET appendonly
docker exec lab-waitaof-primary redis-cli INFO persistence
docker exec lab-waitaof-primary redis-cli INFO replication
~~~

Kỳ vọng: PONG, AOF bật và role primary. Không tiếp tục nếu Redis báo **unknown command WAITAOF**, AOF local không bật hoặc container không khởi động.

### 11.2. Dùng redis-cli tương tác để giữ nguyên connection

Mở **một** phiên CLI:

~~~bash
docker exec -it lab-waitaof-primary redis-cli
~~~

Bên trong phiên đó, gõ theo thứ tự:

~~~text
SET lab:wa:order:1 accepted
WAITAOF 1 0 2000
GET lab:wa:order:1
~~~

Nếu local AOF có khả năng fsync kịp, WAITAOF trả hai dòng tương ứng **[1,0]**; GET trả **accepted**. Phản hồi GET không chứng minh file AOF bền, còn cặp [1,0] xác nhận mức fsync theo ngữ nghĩa WAITAOF.

**Cảnh báo quan trọng:** không chạy SET bằng một lệnh docker exec ... redis-cli SET ... rồi chạy WAITAOF bằng một lệnh docker exec ... redis-cli WAITAOF ... khác, vì hai process CLI dùng hai **connection khác nhau**.

### 11.3. Không có replica, yêu cầu một replica sẽ không đạt

Trong **cùng phiên redis-cli tương tác**, thử:

~~~text
SET lab:wa:order:2 accepted
WAITAOF 1 1 500
~~~

Trên primary không có replica, kết quả có thể là **[1,0]** nếu local đã fsync khi trả về. Dù local đạt, **replicaCount=0** nên mục tiêu **1 local + 1 replica** chưa đạt.

Quan sát: Redis vẫn giữ giá trị order:2 trong RAM. Việc WAITAOF không đạt mức ACK không làm Redis tự xóa key.

### 11.4. Kiểm chứng timeout=0 có nguy cơ chờ vô hạn

Không chạy **WAITAOF 1 1 0** trên primary không có replica trong phiên CLI dùng chung với các bài lab khác: nó có thể **chờ không có giới hạn thời gian**. Chỉ thử trong môi trường tách biệt khi đã có phương án hủy kết nối hoặc bổ sung replica phù hợp.

### 11.5. Phân biệt AOF và RDB bằng một instance khác

Nếu chỉ dùng RDB mà không bật AOF, ví dụ:

~~~conf
save 60 1
appendonly no
~~~

thì **WAITAOF 1 0 2000 không hợp lệ** vì numlocal=1 yêu cầu AOF local. Điều đó không có nghĩa instance không có dữ liệu trong RAM hay không thể BGSAVE; nó chỉ thiếu cơ chế AOF fsync mà WAITAOF dùng để xác nhận.

Không thay đổi **appendonly no** trên primary đang chạy có dữ liệu nghiệp vụ chỉ để tạo lỗi minh họa; dùng một container Redis thứ hai nếu muốn thử điều kiện này.

### 11.6. Ghi lại quan sát

| Bài thử | Kỳ vọng | Phải kiểm tra |
| --- | --- | --- |
| **SET + WAITAOF 1 0 2000** | Thường [1,0] | Cùng connection, local AOF bật |
| **SET + WAITAOF 1 1 500** khi không có replica | Mục tiêu không đạt, replica count 0 | Không tự rollback SET |
| **WAITAOF 1 0 ...** với AOF local off | Redis error | Không ép lỗi thành [0,0] |
| **WAITAOF ... 0** khi thiếu replica | Có thể chờ vô hạn | Dùng timeout/cancellation |
| **WAITAOF trong MULTI** | Không chờ như khi gọi độc lập | Dời lệnh sau EXEC |

Không lấy một kết quả lab trên container cục bộ làm cam kết độ trễ fsync của Redis Cloud, Cluster production hay disk khác.

## 12. Thực hành mở rộng: primary và một replica cùng bật AOF

### 12.1. Tạo mạng Docker dành riêng cho lab

Giữ container **lab-waitaof-primary** của mục 11 và tạo một **Docker network cô lập** để replica tìm thấy primary qua DNS nội bộ:

~~~bash
# Chỉ chạy khi những tên Docker dưới đây chưa bị môi trường khác sử dụng.
docker network create lab-waitaof-net
docker network connect lab-waitaof-net lab-waitaof-primary
~~~

Không cần mở port của replica cho máy ngoài để phục vụ bài lab; ta sẽ dùng docker exec kết nối trực tiếp vào container.

### 12.2. Khởi động replica có AOF

~~~bash
docker run -d --name lab-waitaof-replica \
  --network lab-waitaof-net \
  redis:7.4 redis-server \
  --replicaof lab-waitaof-primary 6379 \
  --appendonly yes --appendfsync everysec --save ""
~~~

Đây là mô hình **một primary và một replica** cho môi trường học, không có Sentinel hoặc tự động failover. Nếu replica chưa bắt kịp hoặc full sync chưa xong, WAITAOF có thể timeout và đó là điều cần quan sát.

Kiểm tra cả hai node:

~~~bash
docker exec lab-waitaof-primary redis-cli INFO replication
docker exec lab-waitaof-replica redis-cli INFO replication
docker exec lab-waitaof-primary redis-cli CONFIG GET appendonly
docker exec lab-waitaof-replica redis-cli CONFIG GET appendonly
docker exec lab-waitaof-replica redis-cli INFO persistence
~~~

Đợi replica báo **role:slave** (tên trường Redis) và **master_link_status:up**, primary hiển thị một replica online trong INFO replication; không giả định chỉ cần container đã ở trạng thái running là replication đã sẵn sàng.

### 12.3. Xác nhận local và replica

Mở một phiên **redis-cli tương tác** trên primary:

~~~bash
docker exec -it lab-waitaof-primary redis-cli
~~~

Gõ:

~~~text
SET lab:wa:order:3 accepted
WAITAOF 1 1 3000
~~~

Khi cả primary và replica đã fsync offset ghi trước thời hạn, phản hồi kỳ vọng **[1,1]**. Nếu nhận **[1,0]**, có thể replica chưa nhận/chưa fsync kịp, AOF lỗi hoặc replication chưa sẵn sàng. Đối chiếu INFO replication và INFO persistence thay vì gửi lại SET một cách mù quáng.

### 12.4. Mô phỏng ngưỡng không thể đạt

Trong **chính phiên primary còn mở**, thử:

~~~text
SET lab:wa:order:4 accepted
WAITAOF 1 2 700
~~~

Lab chỉ có một replica. Vì yêu cầu **2 replicas**, ngưỡng không thể đạt trong topology hiện tại, nên sau timeout cặp trả về thường gần **[1,1]** khi primary và replica đều đã fsync. Dù có bao nhiêu local/replica xác nhận, **replicaCount < 2** vẫn là mức chưa đạt.

Sau đó, bạn có thể đọc:

~~~text
GET lab:wa:order:4
~~~

Đa số trường hợp key vẫn tồn tại; **timeout WAITAOF không tự xóa hay rollback lệnh SET**.

### 12.5. Phân biệt WAIT và WAITAOF ngay trong lab

Gõ trên primary:

~~~text
SET lab:wa:order:5 accepted
WAIT 1 1000
WAITAOF 1 1 3000
~~~

**WAIT** trả **một số** replica đã ACK replication, còn WAITAOF trả **hai số**, trong đó số replica là số đã ACK **AOF fsync**. Dù đôi khi cả hai đều nhanh với dữ liệu nhỏ, thông tin xác nhận của chúng khác nhau.

Nếu một replica không bật AOF, WAIT vẫn có thể đạt một replica nhưng WAITAOF không thể tính replica đó là đã fsync AOF. Để quan sát trường hợp này, cần **một replica lab khác được tạo với cấu hình AOF off**; không nên tắt AOF của replica đang mang dữ liệu quan trọng.

### 12.6. Đừng thử failover thật mà không có bản sao dữ liệu cần giữ

Nếu muốn làm bài nâng cao mô phỏng sự cố:

- Chỉ dùng **key lab**, không có dữ liệu người dùng.
- Ghi nhận thời điểm SET/WAITAOF, kết quả ACK và offset trước sự cố.
- Làm rõ **docker stop/restart** thường khác mô phỏng mất điện đột ngột.
- Không tự promote một replica rồi tuyên bố failover đảm bảo không mất dữ liệu từ một lần thử may mắn.
- Đọc lại cả primary/replica khi trở lại, đối chiếu những request ID đã xác nhận.

Mục tiêu là **kiểm chứng ranh giới đảm bảo**, không cố tạo dữ liệu bị lỗi hoặc phá file AOF để chứng minh một phỏng đoán.

### 12.7. Dọn lab đúng phạm vi

Sau khi hoàn thành và đóng phiên redis-cli tương tác:

~~~bash
# Chỉ xóa hai container và network tạo riêng cho bài học này.
docker rm -f lab-waitaof-replica lab-waitaof-primary
docker network rm lab-waitaof-net
~~~

Không dùng FLUSHALL/FLUSHDB trên Redis dùng chung. Nếu Docker báo network đang có endpoint khác, xác định quyền sở hữu trước khi xóa; không cưỡng chế xóa những container không thuộc lab.

### 12.8. Kết quả kỳ vọng tổng hợp

| Bài thử | Đủ điều kiện? | Kỳ vọng |
| --- | --- | --- |
| Local AOF, không replica, **WAITAOF 1 0 2000** | Có local AOF | Thường **[1,0]** |
| Không replica, **WAITAOF 1 1 500** | Thiếu replica | Mục tiêu không đạt |
| Một replica AOF online, **WAITAOF 1 1 3000** | Local + replica đúng cấu hình | Thường **[1,1]** |
| Một replica, yêu cầu **WAITAOF 1 2 700** | Thiếu số replica | Mục tiêu không đạt |
| AOF local off, **WAITAOF 1 0 ...** | Thiếu điều kiện bắt buộc | Redis error |
| Gọi WAITAOF ở replica | Sai vai trò | Redis error |

Các phản hồi cụ thể có thể thay đổi theo fsync timing và tải. **Bài thực hành chỉ có giá trị khi phân tích số count thực tế, không học thuộc một mảng rồi coi là luôn đúng.**

## 13. Sự cố và tính đúng đắn: đừng đồng nhất ACK với an toàn nghiệp vụ

### 13.1. Ghi thành công nhưng WAITAOF không đủ ACK

Tình huống:

~~~text
INCR bookings:accepted -> 51
WAITAOF 1 1 1000 -> [1,0]
~~~

Nếu HTTP server coi [1,0] là “booking failed, hãy retry request từ đầu”, client có thể thực hiện **INCR lần hai**, làm số lượng booking tăng 52. WAITAOF không hoàn tác INCR và không tạo tính idempotent.

Nên định nghĩa **request ID** ổn định và một cơ chế ghi kết quả nguyên tử với thao tác nghiệp vụ:

~~~text
requestId=booking-abc
    -> kiểm tra requestId có kết quả cũ không
    -> cập nhật trạng thái một lần theo quy tắc nghiệp vụ
    -> lưu marker/kết quả cùng phạm vi atomic thích hợp
    -> WAITAOF chờ xác nhận log
    -> nếu ACK chưa đủ, trả trạng thái cần đối soát
~~~

Nếu operation đã được thực hiện nhưng ACK chưa đủ, lần retry cần **tra cứu trạng thái đã xử lý** thay vì tái thực hiện side effect.

### 13.2. Nếu client mất kết nối trước khi nhận SET reply

~~~text
Client gửi SET/INCR
Redis có thể đã thực hiện
Network mất trước khi client nhận reply
Client reconnect
~~~

Trong trường hợp này, **chưa xác định** thao tác ghi có xảy ra hay không. WAITAOF trên connection mới không phải cách xác nhận mốc ghi của connection đã mất. Với **SET cố định** có thể cân nhắc idempotent retry theo hợp đồng, nhưng **INCR, LPUSH, XADD *** và các lệnh trừ stock phải có biện pháp chống trùng.

### 13.3. Nếu client mất kết nối sau khi nhận SET nhưng trong WAITAOF

~~~text
SET -> OK
WAITAOF đã gửi
Client timeout/ngắt kết nối
~~~

SET đã được primary xác nhận; nhưng ứng dụng không biết WAITAOF đã đạt ngưỡng trước/sau khi ngắt hay chưa. Nó không thể gán “chắc chắn chưa fsync” từ việc không nhận được phản hồi.

Chính sách thường phù hợp:

- Ghi nhận **WRITE_APPLIED_DURABILITY_UNKNOWN**.
- Tránh retry nguyên thao tác ghi không idempotent.
- Với dữ liệu quan trọng, tra cứu request ID và nguồn sự thật/chuỗi log được thiết kế để đối soát.
- Nếu vẫn trên connection sống và có thể gọi WAITAOF lại, phải xác nhận đúng phạm vi offset/connection; khi đã reconnect thì không được tự suy diễn cùng ngữ cảnh.

### 13.4. Sự cố sau khi WAITAOF đạt [1,1]

Ngay cả khi **WAITAOF 1 1** trả **[1,1]**:

- Disk của primary và replica có thể cùng hỏng hoặc bị xóa.
- Một hệ failover có thể chọn node khác chưa có bản ghi.
- Replication/persistence trên node khác không nằm trong số ACK có thể khác trạng thái.
- Lệnh ghi sai vẫn được fsync đầy đủ.
- Dữ liệu SQL hoặc API ngoài Redis chưa chắc đã được cập nhật.

Đây là lý do phải **xác định failure model** khi công bố mức an toàn dữ liệu. “Ít nhất một replica đã fsync” là một khẳng định có kiểm chứng; “không thể mất dữ liệu” là khẳng định khác và không được suy ra chỉ từ một WAITAOF.

### 13.5. Không coi ACK của replica là backup

Replica mang trạng thái đang hoạt động, bao gồm cả thao tác xóa nhầm được propagate. AOF replica có thể ghi nhận lỗi logic đó. Backup cần **retention, bản sao độc lập, quy trình restore, quyền hạn và kịch bản phục hồi** riêng.

Khi Redis là cache có thể rebuild từ database, WAITAOF có thể không cần thiết cho mọi thao tác cache. Khi Redis là nguồn dữ liệu quan trọng, WAITAOF có thể được dùng như một **mức xác nhận bổ sung**, không thay thiết kế backup và kế hoạch khôi phục.

### 13.6. Bảng quyết định khi mất phản hồi hoặc thiếu ACK

| Trường hợp | Có thể biết chắc | Không được suy diễn | Việc nên làm |
| --- | --- | --- | --- |
| SET trả OK, WAITAOF đạt ngưỡng | Redis đã xử lý SET, các node báo fsync đủ ngưỡng | Không thể mất trong mọi failover/đĩa | Trả ACK level theo hợp đồng, ghi metric |
| SET trả OK, WAITAOF chưa đạt | SET đã được xử lý | SET đã rollback hoặc replica sẽ không bao giờ có | Trạng thái ACK ngắn, đối soát |
| SET response mất | Chưa đủ bằng chứng để xác định | SET chắc chắn không thực thi | Kiểm tra request ID/nguồn sự thật |
| WAITAOF response mất | Lệnh ghi có thể đã được xác nhận trước đó | WAITAOF chắc chắn không đạt | Đối soát, không retry ghi mù |
| Redis báo lỗi WAITAOF | Chưa có mức fsync xác nhận từ lệnh này | Mọi ghi trước đó đều hỏng | Kiểm tra config, ACL, role, server log |
| Redis failover sau ACK | Đã có số node fsync theo phản hồi | Node mới chắc chắn có offset đó | Kiểm tra replica được chọn, đối soát và DR |
| SQL commit thất bại sau WAITAOF | Redis đã có mức fsync tương ứng | SQL cũng đã commit | Bù trừ/state machine/outbox |

### 13.7. Không xác nhận durability bằng cách đọc GET ở replica

Ngay cả nếu **GET** từ replica trả giá trị vừa ghi, điều đó chỉ thể hiện replica đang phục vụ trạng thái đó ở thời điểm đọc. Nó **không chứng minh AOF đã fsync**. Tương tự, nếu primary đã nhận SET nhưng replica GET chưa thấy, điều này chưa đủ kết luận AOF local chưa fsync.

Khi cần xác nhận cụ thể về AOF fsync, dùng **WAITAOF** đúng phạm vi và kiểm tra count; khi cần đọc nhất quán với cơ chế nghiệp vụ, phải thiết kế chính sách đọc/phân phối riêng.

## 14. Quan sát, hiệu năng, kiểm thử và chẩn đoán

### 14.1. Theo dõi đủ ba lớp: ghi, replication và AOF fsync

Một hệ thống báo “WAITAOF chậm” chưa đủ để biết lỗi nằm ở đâu:

1. **Lớp ứng dụng:** Java có nhận SET/EXEC thành công không? Có giữ đúng connection không? Timeout của Jedis có phù hợp không?
2. **Lớp replication:** có đủ replica online, đã bắt kịp luồng ghi và network ổn định không?
3. **Lớp persistence:** AOF đã bật ở node yêu cầu chưa, disk còn trống không, fsync có bị trễ hoặc thất bại không?

~~~bash
# Chỉ quan sát trên instance/endpoint có quyền.
redis-cli -p 6379 INFO server
redis-cli -p 6379 INFO replication
redis-cli -p 6379 INFO persistence
redis-cli -p 6379 INFO memory
redis-cli -p 6379 INFO clients
redis-cli -p 6379 INFO commandstats
redis-cli -p 6379 CONFIG GET appendonly
redis-cli -p 6379 CONFIG GET appendfsync
redis-cli -p 6379 SLOWLOG GET 10
~~~

Những lệnh trên có thể bị giới hạn trong dịch vụ managed hoặc ACL. Nếu không có quyền, dùng dashboard/telemetry được phép; không tự nâng quyền cho một client ứng dụng chỉ để quan sát.

### 14.2. Những metric Redis hữu ích

| Nhóm | Chỉ số/công cụ thường gặp | Mục đích |
| --- | --- | --- |
| Role và topology | **INFO replication** / role, connected_slaves | Xác nhận primary, số replica đang gắn |
| Offset | **master_repl_offset**, offset của replica | Xác định độ trễ replication sơ bộ |
| AOF đang bật | **aof_enabled**, CONFIG GET appendonly | Kiểm tra điều kiện local/replica AOF |
| Lỗi ghi AOF | **aof_last_write_status** | Phát hiện vấn đề persistence |
| Fsync chậm | **aof_delayed_fsync** và chỉ số fsync phù hợp phiên bản | Phát hiện quá tải disk/fsync |
| Rewrite | **aof_rewrite_in_progress**, aof_last_bgrewrite_status | Kiểm tra tải và lỗi AOF rewrite |
| Bộ nhớ/buffer | **INFO memory**, **INFO clients** | Phát hiện nhiều client chờ hoặc quá tải |
| Lệnh chậm | **SLOWLOG**, **LATENCY** nếu cấu hình | Bổ trợ phân tích chậm tại server |
| Lỗi Java | Timeout/connection exception, reply parsing error | Chẩn đoán thành công một phần |

Tên trường và độ chính xác của metric phụ thuộc **phiên bản Redis** và hạ tầng. Một số số liệu từ INFO thể hiện tình trạng node hiện tại chứ không đại diện cho toàn Redis Cluster.

### 14.3. Metric ứng dụng phải tự thu thập

Các chỉ số có ý nghĩa trực tiếp cho SLO:

| Metric | Ví dụ label nên dùng |
| --- | --- |
| **WAITAOF latency p50/p95/p99** | requiredLocal, requiredReplicas, service, node |
| **ACK_MET rate** | Chính sách xác nhận, endpoint |
| **ACK_SHORT rate** | Local thiếu/replica thiếu, timeout bucket |
| **WAITAOF error rate** | unknown-command, NOPERM, AOF-off, replica-target, network |
| **Unknown outcome rate** | Sau SET, sau WAITAOF |
| **Replica count returned** | 0/1/2/3..., không chỉ true/false |
| **Number of blocked connections** | Pool/worker role, slot primary |
| **AOF fsync latency / disk utilization** | Node/disk/failure domain |
| **Reconciliation pending** | Request ID cần xác minh, tuổi tồn đọng |

Không ghi trực tiếp **giá trị key nhạy cảm, token hay request body** vào metric label: nhãn có cardinality quá lớn và có thể gây lộ dữ liệu. Với request ID dùng log/tracing được bảo vệ, không dùng làm label Prometheus.

### 14.4. Phân loại lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| **ERR unknown command WAITAOF** | Server cũ hơn 7.2 hoặc endpoint không hỗ trợ | Kiểm tra Redis version/provider |
| **NOPERM/NOAUTH** | ACL thiếu quyền | Cấp đúng quyền lệnh và xác thực |
| **WAITAOF ở replica báo lỗi** | Kết nối vào read-only replica | Dùng primary đúng slot/endpoint |
| **numlocal=1 nhưng appendonly off** | Primary không bật AOF | Điều chỉnh chính sách vận hành ở môi trường được phép; không tự toggle dữ liệu thật |
| **replicaCount luôn 0** | Không có replica, AOF replica off, link lỗi hoặc không fsync | INFO replication/persistence ở cả hai |
| **localCount=0 khi cần local** | AOF chưa fsync, lỗi disk hoặc command chưa xác nhận | Kiểm tra fsync/disk/AOF, thời hạn chờ |
| **[1,0] sau thời hạn** | Local đạt, replica chưa đạt | Không retry nguyên thao tác ghi; đối soát |
| **WAITAOF trong MULTI trả ngay** | Context không cho phép blocking | Dời lệnh ra sau EXEC |
| **Java nhận ACK nhưng không đúng write** | Hai thao tác không dùng cùng connection/node | Pin connection của primary đã ghi |
| **WAITAOF timeout nhưng GET thấy key** | Ghi đã áp dụng, mức fsync chưa đủ | Phân biệt applied với durability level |
| **Client timeout trước Redis timeout** | soTimeout/deadline quá ngắn | Căn chỉnh timeout với budget API |
| **Latency cao trong rewrite** | Disk I/O/fork/CoW hoặc replica lag | Theo dõi rewrite và disk, benchmark |
| **MOVED/ASK giữa lệnh ghi và đợi** | Slot di chuyển/topology đổi | Cluster-aware routing, idempotency, không suy offset |
| **ACK đủ nhưng sau failover thiếu dữ liệu** | Replica được chọn chưa có ghi hoặc lỗi hạ tầng | Điều tra failure model, bù trừ/DR |

### 14.5. Một kế hoạch benchmark hợp lệ

Benchmark nên chạy trên lab cùng phiên bản và storage gần production:

1. Chọn cùng số lệnh **SET/HSET/INCR**, payload size và write rate.
2. Đo baseline không WAITAOF.
3. Đo **WAITAOF 1 0** với local AOF everysec.
4. Đo **WAITAOF 1 1** với một replica AOF.
5. Tăng số replica yêu cầu khi topology thực sự có đủ replica.
6. Lặp ở các mức tải ghi thấp/trung bình/cao, khi AOF rewrite chạy và khi replica có lag.
7. Thu p50/p95/p99, ACK_SHORT, timeout, disk I/O, replica lag và số connection chờ.
8. Diễn tập failover có kiểm soát và đối soát các request ID đã được báo ACK.

Không lấy **ops/s Redis benchmark không WAITAOF** làm throughput kỳ vọng của API checkout đang chờ local và hai replica fsync; mỗi chính sách có chi phí và đường chờ khác nhau.

### 14.6. Chọn chính sách cho từng workload

| Workload | WAITAOF có đáng cân nhắc? | Ghi chú |
| --- | --- | --- |
| **Cache-aside**, có database nguồn | Thường không cần mỗi SET cache | Có thể rebuild khi mất cache |
| **Session ngắn**, có thể login lại | Tùy trải nghiệm và RPO | Cân nhắc latency/availability |
| **Counter telemetry không quan trọng** | Thường không cần cho mỗi INCR | Có thể batch/aggregation |
| **Thay đổi trạng thái đặt chỗ** | Có thể cần mức ACK cao hơn | Vẫn phải có idempotency và nguồn sự thật |
| **Redis Streams sự kiện quan trọng** | Có thể cần fsync ACK theo nhóm yêu cầu | XADD retry cần dedupe, consumer idempotent |
| **Khóa phân tán ngắn** | Không tự giải quyết bài toán lock | Lease/fencing/failover là bài toán riêng |
| **Thanh toán/tài chính** | Không dùng như đảm bảo duy nhất | Database transaction, outbox, idempotency |

Nếu không chấp nhận tăng thời gian chờ hoặc giảm availability khi replica hỏng, cần thiết kế **trạng thái pending hoặc thực hiện bất đồng bộ** thay vì ép mọi request HTTP phải đợi rất lâu.

## 15. Checklist, câu hỏi tự kiểm tra và tài liệu tham khảo

### 15.1. Checklist triển khai WAITAOF

| Câu hỏi | Điều kiện cần xác nhận |
| --- | --- |
| Server hỗ trợ chưa? | **Redis 7.2+**, endpoint hỗ trợ WAITAOF |
| Client có quyền không? | ACL cho lệnh ghi và WAITAOF |
| Node hiện tại là gì? | **Primary** sở hữu phạm vi ghi |
| Local AOF bật chưa? | Bắt buộc nếu **numlocal=1** |
| Replica AOF hoạt động không? | Tối thiểu **numreplicas** replica có khả năng fsync |
| Ghi và WAITAOF cùng connection chứ? | Pin physical connection và ngữ cảnh offset |
| Có transaction/script không? | Đặt WAITAOF **sau EXEC/EVAL**, không chờ bên trong |
| Redis Cluster? | Đúng primary slot, không tuyên bố ACK toàn Cluster |
| Timeout hợp lý? | Redis timeout, soTimeout, HTTP deadline, p99 storage |
| Đọc phản hồi đúng? | **localCount >= numlocal** và **replicaCount >= numreplicas** |
| Không đạt thì sao? | Trả ACK_SHORT/pending; không rollback tưởng tượng |
| Mất response thì sao? | Unknown outcome + request ID và đối soát |
| Retry thao tác ghi có an toàn? | INCR/XADD/decrement phải được dedupe đúng |
| Failover ảnh hưởng thế nào? | Xem topology, replica được promote, RPO và DR |
| Có backup riêng không? | AOF/replication ACK không thay snapshot/history |
| Có kiểm thử thực chưa? | Sự cố, fsync lag, replica offline, resharding |
| Có quan sát latency và lỗi không? | Metrics ACK level, disk, replica, blocked connections |

### 15.2. Những nhầm lẫn nguy hiểm

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “SET OK nghĩa là AOF đã fsync.” | SET ACK không tự chứng minh fsync, cần thêm chính sách/xác nhận. |
| “WAIT và WAITAOF là hai tên của một lệnh.” | WAIT đợi replication ACK; WAITAOF đợi AOF fsync ACK. |
| “WAITAOF chỉ trả một boolean.” | Trả **mảng hai số nguyên** local/replica. |
| “numlocal=0 làm local tuyệt đối không fsync.” | Chỉ bỏ điều kiện local bắt buộc, không cấm fsync. |
| “numreplicas=2 nghĩa là hai replica cụ thể A và B.” | Là yêu cầu số lượng, không lựa chọn danh tính. |
| “WAITAOF 1 0 dùng được khi chỉ bật RDB.” | numlocal=1 cần local AOF. |
| “Redis replica cũng có thể gọi WAITAOF thay primary.” | Lệnh không dùng trên replica instance. |
| “timeout=0 nghĩa là không chờ.” | **0 nghĩa là chờ vô hạn**. |
| “WAITAOF [1,0] sau timeout nghĩa là SET đã rollback.” | Ghi có thể đã áp dụng; replica chưa xác nhận đủ. |
| “Dùng hai redis-cli liên tiếp vẫn là một connection.” | Mỗi process CLI thường tạo connection mới. |
| “WAITAOF bên trong MULTI đợi đến khi đủ ACK.” | Không block trong transaction hoặc script. |
| “WAITAOF làm MULTI có rollback runtime.” | Không thay đổi ngữ nghĩa lỗi transaction. |
| “WAITAOF [1,2] là quorum của toàn Redis Cluster.” | Chỉ liên quan primary/replica của ngữ cảnh connection ghi. |
| “Replica đã fsync thì failover chắc chắn chọn đúng replica.” | WAITAOF không quyết định bầu chọn/promotion. |
| “ACK đủ có nghĩa dữ liệu SQL/payment đã commit.” | Chỉ xác nhận AOF Redis, không xác nhận hệ khác. |
| “ACK đủ thay thế backup.” | Xóa nhầm và mất cùng failure domain vẫn cần backup/DR. |
| “Timeout WAITAOF thì cứ retry INCR.” | Có nguy cơ double processing, cần idempotency. |
| “Client Cluster-aware luôn pin WAITAOF đúng connection.” | Phải xác minh API routing và connection context. |

### 15.3. Câu hỏi tự kiểm tra

1. **WAITAOF** xuất hiện từ phiên bản Redis Open Source nào?
2. Cú pháp WAITAOF có mấy đối số? Đơn vị của timeout là gì?
3. Vì sao **numlocal=1** không dùng được khi primary chỉ bật RDB?
4. WAITAOF có gọi được trên replica không?
5. **WAITAOF 1 2 2500** yêu cầu điều gì?
6. Phản hồi **[1,1]** có đạt mục tiêu của câu 5 không?
7. Nếu **WAITAOF 0 1** trả **[1,1]**, có bất thường không?
8. Vì sao SET trên connection A và WAITAOF trên B không xác nhận đúng mốc ghi của A?
9. **WAIT 1 2000** khác **WAITAOF 0 1 2000** ở đâu?
10. Khi WAITAOF hết timeout và trả **[1,0]**, có thể kết luận SET chưa chạy không?
11. Vì sao không gọi WAITAOF trong **MULTI** rồi coi là chờ fsync?
12. Nếu Lua script có lệnh ghi, nên đặt WAITAOF ở đâu?
13. AOF **appendfsync everysec** tác động thời gian WAITAOF như thế nào?
14. Khi một replica có replication link tốt nhưng AOF tắt, WAIT có thể đạt không? WAITAOF thì sao?
15. Vì sao WAITAOF trên một primary slot không xác nhận những ghi trên primary slot khác?
16. Nếu primary được ACK bởi hai replica nhưng failover chọn replica thứ ba, điều gì có thể xảy ra?
17. Vì sao WAITAOF không giải quyết bài toán **INCR bị retry sau timeout**?
18. Trong Jedis, phải đọc hai trường nào từ **KeyValue<Long,Long>**?
19. Những thông số nào nên monitor để phân biệt disk fsync chậm với thiếu replica?
20. Hãy thiết kế cơ chế trả lời HTTP khi Redis đã xử lý ghi nhưng WAITAOF không đủ ACK.

### 15.4. Gợi ý trả lời ngắn

1. **Redis 7.2.0**.
2. Ba: **numlocal**, **numreplicas**, **timeout**; timeout là **mili giây**.
3. Vì local AOF bị tắt, không có cơ chế AOF fsync local để xác nhận.
4. **Không**, dùng trên primary.
5. Local primary và tối thiểu hai replica đã fsync đến offset ghi của connection trong 2.500 ms.
6. **Không**, thiếu một replica.
7. **Không**; numlocal=0 chỉ bỏ yêu cầu local, local vẫn có thể fsync và được báo 1.
8. WAITAOF dựa trên offset ghi theo **connection**.
9. WAIT xác nhận replica nhận replication; WAITAOF xác nhận replica **fsync AOF**.
10. **Không**; ghi đã trả OK vẫn có thể đã được áp dụng.
11. Context không cho phép blocking; WAITAOF chỉ trả count hiện có.
12. **Sau EVAL/EVALSHA/FCALL** trên connection ghi, khi kết quả script hợp lệ.
13. Có thể phải đợi chu kỳ fsync tiếp theo; latency phụ thuộc I/O/tải.
14. WAIT có thể đạt ACK replication; WAITAOF không tính replica chưa fsync AOF.
15. Vì mỗi primary có luồng ghi/connection offset riêng; không có transaction toàn Cluster.
16. Node mới có thể không có cập nhật được xác nhận ở hai node kia.
17. WAITAOF không gắn nghiệp vụ với request ID và không tạo idempotency.
18. **getKey() = localCount**, **getValue() = replicaCount**.
19. INFO replication, INFO persistence, AOF status/fsync, disk latency, offset và ACK_SHORT.
20. Trạng thái **ghi đã áp dụng nhưng mức durability chưa xác nhận**, kèm request ID và đường kiểm tra/đối soát; không retry lệnh không idempotent.

### 15.5. Bài tập thiết kế

Hệ thống Java nhận **POST /reservations** có **requestId**, **concertId**, **quantity**. Redis Cluster giữ tồn kho và trạng thái đặt chỗ; mỗi primary có một hoặc hai replica. Yêu cầu: mọi lệnh trừ tồn kho hợp lệ phải được xử lý tối đa một lần, không giảm kho dưới 0 và khi có thể thì chỉ trả **CONFIRMED** nếu WAITAOF đạt **local=1, replicaCount>=1**.

Hãy mô tả:

1. Key design/hash tag để tồn kho và idempotency marker nằm trong cùng một slot khi cần transaction.
2. Lua/Redis Function hoặc WATCH/MULTI/EXEC để kiểm tra và trừ kho.
3. Cách **giữ nguyên connection** từ thao tác ghi đến WAITAOF ở primary đúng slot.
4. Cấu hình AOF của primary và replica, thời hạn chờ, deadline HTTP.
5. Trạng thái trả về khi lệnh ghi hợp lệ nhưng chỉ đạt **[1,0]** hoặc mất response.
6. Thử nghiệm failover khi replica được promote không thuộc nhóm đã ACK.
7. Metrics, phương án rollback nghiệp vụ/bù trừ và cơ chế backup/DR độc lập.

Không thể đạt mức đúng đắn đã yêu cầu nếu chỉ ghép **INCR + WAITAOF** mà không có request ID hoặc nếu ứng dụng cố biến hai primary độc lập thành một transaction bằng cách chờ hai lần WAITAOF rồi gọi đó là atomic.

### 15.6. Tài liệu tham khảo chính thức

- [Redis WAITAOF — cú pháp, điều kiện sử dụng, return counts và giới hạn](https://redis.io/docs/latest/commands/waitaof/)
- [Redis WAIT — xác nhận replication và phạm vi connection](https://redis.io/docs/latest/commands/wait/)
- [Redis Persistence — AOF, fsync và rewrite](https://redis.io/docs/latest/management/persistence/)
- [Jedis ServerCommands — waitAOF API và kiểu kết quả](https://javadoc.io/static/redis.clients/jedis/7.5.3/redis/clients/jedis/commands/ServerCommands.html)

**Kết luận:** **WAITAOF là cơ chế chờ xác nhận rằng những lệnh ghi trước đó trên cùng Redis connection đã được fsync vào AOF của local primary và/hoặc đủ số replica**. Lệnh chỉ dùng khi phiên bản, vai trò node, AOF, quyền truy cập và routing phù hợp. Ứng dụng phải đọc **hai số count**, phân biệt timeout với ghi thất bại, đặt WAITAOF **sau** EXEC/EVAL thay vì bên trong context không cho phép blocking và không coi [1,N] là cam kết không mất dữ liệu qua mọi failover. Khi kết hợp Redis replication với Java, hãy giữ connection đúng ngữ cảnh, dùng request ID/idempotency, quan sát AOF/replica lag và duy trì backup/DR độc lập.
