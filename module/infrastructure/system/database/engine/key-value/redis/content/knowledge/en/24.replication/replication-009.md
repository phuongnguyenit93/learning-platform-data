# Đổi vai trò, khởi động lại và khôi phục kết nối

## 1. Bối cảnh: một primary bị ngắt kết nối thì điều gì xảy ra?

Trong module Redis về dữ liệu khóa–giá trị, ứng dụng Java có thể lưu cache, bộ đếm, session, hàng đợi Streams hoặc các trạng thái tạm thời. Khi cần tăng khả năng sẵn sàng và có bản sao dữ liệu, Redis hỗ trợ **replication**: một node **primary** nhận các thao tác ghi, còn các **replica** đồng bộ dữ liệu từ primary để phục vụ đọc hoặc chờ được nâng vai trò.

Giả sử hệ thống đang chạy:

~~~text
Java application
       |
       | ghi SET/INCR/XADD
       v
Primary A (:6379)
       |
       +--- replication --> Replica B (:6380)
       |
       +--- replication --> Replica C (:6381)
~~~

Những sự cố quan trọng:

- Replica B mất kết nối TCP trong 10 giây rồi kết nối lại.
- Redis B restart sau khi tiến trình bị dừng.
- Primary A mất điện, B được chuyển thành primary mới.
- Primary cũ A trở lại sau failover, vẫn tưởng mình là primary.
- Java client vẫn cố ghi vào endpoint cũ hoặc đọc ở replica chưa bắt kịp.
- Một replica mất backlog cần **full synchronization**, làm tăng băng thông và bộ nhớ.

Điểm trọng tâm của bài này là **vòng đời thay đổi vai trò, restart và phục hồi kết nối**. Nó không chỉ là “replica tự nối lại” mà còn bao gồm việc Redis chọn **partial/full resynchronization**, hệ quản lý topology quyết định ai là primary, và ứng dụng cần tránh mất hoặc ghi lặp dữ liệu khi mạng gặp sự cố.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Đọc vai trò của Redis và trạng thái replication bằng `ROLE`, `INFO replication`.
2. Giải thích replication ID, offset, replication backlog và `PSYNC`.
3. Phân biệt reconnect ngắn dẫn tới **partial resync** và reconnect dài phải **full resync**.
4. Hiểu tác động của restart primary/replica đến dữ liệu và đường nối replication.
5. Phân biệt chuyển vai trò thủ công, Sentinel failover và Redis Cluster failover.
6. Thiết kế Java client xử lý `READONLY`, chuyển primary, timeout và trạng thái kết quả không xác định.
7. Đánh giá eventual consistency, replication lag, `WAIT` và rủi ro split-brain.
8. Lập checklist và kiểm thử failover an toàn trên môi trường Redis lab.

## 2. Các thuật ngữ cần thống nhất

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Primary** | Node đóng vai trò nguồn replication, thường nhận ghi |
| **Replica** | Node đi theo primary, nhận luồng thay đổi và đồng bộ dataset |
| **Replication link** | Kết nối và trạng thái đồng bộ giữa primary và replica |
| **Replication offset** | Vị trí logic trong luồng replication |
| **Replication ID** | Danh tính của lịch sử replication; dùng cùng offset để đối chiếu |
| **Backlog** | Bộ đệm vòng giữ một đoạn lịch sử replication gần đây |
| **PSYNC** | Giao thức yêu cầu đồng bộ theo history ID/offset |
| **Partial resync** | Chỉ chuyển phần thay đổi replica còn thiếu |
| **Full resync** | Cung cấp bản chụp dataset rồi đồng bộ phần thay đổi tiếp theo |
| **Failover** | Thay primary sau sự cố hoặc chuyển quyền theo quy trình |
| **Promotion** | Nâng replica thành primary |
| **Reparenting** | Cho một replica theo primary mới |
| **Split-brain** | Nhiều phía nhận mình là primary hoặc tiếp nhận write trong phân vùng mạng |

Redis vẫn dùng những tên trường như `role:master`, `role:slave`, `master_link_status`, `slave_repl_offset` hoặc từ `SLAVEOF` ở các phiên bản/tài liệu cũ. Bài dùng từ **primary/replica**, nhưng phải nhận biết những chuỗi legacy trong output và công cụ vận hành.

## 3. Replication Redis thông thường là bất đồng bộ

Lệnh ghi tới primary:

~~~redis
SET lab:repl:cart:42 ready
~~~

Primary có thể trả `OK` **trước khi** một hoặc mọi replica đã nhận/áp dụng update. Quá trình:

~~~mermaid
sequenceDiagram
    participant J as Java Client
    participant A as Primary A
    participant B as Replica B
    J->>A: SET key value
    A-->>J: OK
    A->>B: Replication stream (async)
    B->>B: Apply update
~~~

Đây là sơ đồ khái niệm, không phải cam kết mọi lần phản hồi đều theo thứ tự chính xác giữa các bước network. Điều cần nhớ: **ACK của primary không đồng nghĩa mọi replica đã được cập nhật hoặc fsync dữ liệu xuống ổ đĩa**.

### Hệ quả của replication bất đồng bộ

- Đọc ngay sau ghi từ một replica có thể thấy **giá trị cũ**.
- Replica lagging có thể thiếu những write cuối khi được promote.
- Khi primary bị cô lập, có thể có những write được phía cũ nhận mà không đi tới primary mới.
- Failover phục hồi khả năng phục vụ, **không tự tạo RPO = 0**.

Khi Redis dùng làm cache có thể tái tạo từ database, mức rủi ro này có thể chấp nhận được. Khi Redis giữ trạng thái giao dịch không được mất, cần thêm nguồn dữ liệu có transaction và chính sách durability phù hợp.

## 4. Quan sát vai trò thực tế bằng ROLE và INFO replication

Trên primary của một cụm Redis standalone replication:

~~~redis
ROLE
INFO replication
~~~

Một phần thông tin thường gặp:

~~~text
role:master
connected_slaves:2
slave0:ip=...,port=6380,state=online,offset=...,lag=...
slave1:ip=...,port=6381,state=online,offset=...,lag=...
master_replid:...
master_repl_offset:...
repl_backlog_active:1
repl_backlog_size:...
~~~

Trên replica:

~~~redis
ROLE
INFO replication
~~~

Có thể thấy:

~~~text
role:slave
master_host:...
master_port:6379
master_link_status:up
master_sync_in_progress:0
slave_read_repl_offset:...
slave_repl_offset:...
master_last_io_seconds_ago:...
slave_priority:...
slave_read_only:1
~~~

**Đừng parse theo vị trí dòng**: số field và tên một số chỉ số có thể khác theo phiên bản. Theo dõi các trường phù hợp về **vai trò**, **đường link**, **offset**, **sync in progress**, **số replica online** và **lag**.

### ROLE khác INFO replication như thế nào?

`ROLE` cung cấp trả lời có cấu trúc về vai trò hiện tại. `INFO replication` cung cấp nhiều trường trạng thái chi tiết. Cả hai phản ánh **thời điểm truy vấn**, không phải bảo đảm node sẽ giữ vai trò đó trong suốt các request Java tiếp theo.

## 5. Cấu hình cho một replica theo primary

Với Redis **standalone/lab**, có thể đặt replica đi theo một primary:

~~~redis
REPLICAOF 127.0.0.1 6379
~~~

Hoặc cấu hình tĩnh:

~~~conf
replicaof 127.0.0.1 6379
~~~

Trong những phiên bản Redis cũ, cú pháp `SLAVEOF` và `slaveof` vẫn xuất hiện trong ví dụ legacy; dùng `REPLICAOF` trong tài liệu hiện đại.

### Cần phân biệt cấu hình runtime và sau restart

Lệnh `REPLICAOF` có thể thay đổi quan hệ replication **đang chạy**, nhưng không được suy rằng mọi thay đổi runtime sẽ tự động được lưu vào file cấu hình hay chính sách orchestration sau restart. Kiểm tra:

- Redis được start từ `redis.conf` nào, hoặc arguments/env nào?
- `CONFIG REWRITE` có được sử dụng và được phép không?
- Sentinel/Cluster/Operator có tự điều khiển topology khi node khởi động lại không?
- Có configuration management ghi đè thay đổi runtime không?

**Không dùng `REPLICAOF` thủ công trên node đang được Sentinel/Cluster/Kubernetes operator quản lý** như một cách xử lý mặc định; hệ thống quản lý có thể chuyển lại vai trò hoặc coi đó là sự cố topology.

## 6. REPLICAOF NO ONE và thao tác promote thủ công

Trong một instance replication không được Sentinel/Cluster điều phối, có thể tách một replica ra khỏi primary hiện tại:

~~~redis
REPLICAOF NO ONE
~~~

Sau khi thực hiện thành công, node không còn theo primary trước đó và có thể nhận vai trò primary độc lập. Đây là **thao tác có khả năng thay đổi luồng ghi và tạo hai primary** nếu node cũ vẫn tiếp tục phục vụ.

### Không sử dụng để “cứu production” một cách tùy tiện

Ví dụ rủi ro:

~~~text
Primary A vẫn nhận write.
Replica B chưa bắt kịp A.
Operator chạy REPLICAOF NO ONE trên B.
Java bắt đầu ghi B nhưng vẫn có client ghi A.
=> Hai nhánh dữ liệu phân kỳ.
~~~

Nếu sau đó B trở thành nguồn replication cho A, những ghi chỉ tồn tại ở A có thể bị mất khỏi view chính thức của hệ thống. Phải có **quyết định rõ ai được quyền ghi**, fencing/định tuyến client, và kế hoạch phục hồi phần dữ liệu phân kỳ.

`REPLICAOF NO ONE` là công cụ điều khiển vai trò, **không phải cơ chế bầu chọn leader có consensus**.

## 7. Mô hình trạng thái đơn giản của replica

Một replica có thể đi qua các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Connecting
    Connecting --> FullSync: Không có lịch sử chung / không thể PSYNC
    Connecting --> PartialSync: Có replid + offset + backlog phù hợp
    FullSync --> Online: Nhận snapshot và stream tiếp theo
    PartialSync --> Online: Bắt kịp phần còn thiếu
    Online --> Disconnected: Link lỗi / timeout / primary đổi
    Disconnected --> Connecting: Thử kết nối lại
    Online --> Promoted: Được điều phối chuyển vai trò
    Promoted --> [*]
~~~

Sơ đồ mang tính khái niệm; tên state chi tiết trong Redis và cách xử lý khởi động lại có thể khác theo version.

### Những câu hỏi hữu ích khi link bị ngắt

1. Replica có biết primary host/port không?
2. Có thể kết nối TCP/auth/TLS lại không?
3. Replication ID và offset replica đang có là gì?
4. Backlog bên primary còn chứa các byte mà replica bỏ lỡ không?
5. Nếu không, có đủ RAM/disk/network cho full resync không?
6. Trong lúc resync, client có nên đọc từ replica hay không?

## 8. Replication ID và offset không phải số phiên bản của từng key

Redis theo dõi lịch sử replication bằng **replication ID (replid)** và **offset**. Offset tăng khi có dữ liệu replication mới đi qua stream; đó là **vị trí trong lịch sử truyền**, không phải:

- số lượng lệnh write,
- số key đã sửa,
- timestamp của lần cuối ghi,
- version riêng của từng object,
- hay tổng số request HTTP.

Ví dụ:

~~~text
Primary A:
  master_replid      = aaaa...
  master_repl_offset = 105000

Replica B:
  master_replid / cached history = aaaa...
  slave_repl_offset             = 104000
~~~

Nếu lịch sử phù hợp và primary còn byte từ offset mà B cần, nó có thể truyền phần thiếu. Nếu replid không phù hợp hoặc phần cần thiết đã bị đẩy khỏi backlog, phải làm **full sync**.

### Vì sao replid quan trọng khi đổi primary?

Hai node có offset bằng nhau nhưng **khác replication history** không thể tự coi dataset giống hệt. Redis dùng replid cùng offset để xác định đoạn lịch sử chung hợp lệ khi đồng bộ.

## 9. Replication backlog là bộ đệm vòng cho partial resync

Primary giữ một bộ đệm vòng (*replication backlog*) chứa **đoạn gần đây của replication stream**. Cấu hình có thể gồm:

~~~conf
repl-backlog-size 16mb
repl-backlog-ttl 3600
~~~

Ý nghĩa:

- `repl-backlog-size`: dung lượng backlog, giới hạn tổng byte lịch sử recent có thể giữ.
- `repl-backlog-ttl`: khoảng thời gian liên quan đến việc giải phóng backlog khi không có replica dùng, theo cơ chế Redis/version.

**Backlog không phải queue đảm bảo replay mọi thay đổi từ trước tới nay**; nó có dung lượng hữu hạn và chỉ đủ cho các lần gián đoạn ngắn so với tốc độ thay đổi.

### Ví dụ tính ngân sách

Nếu replication stream có thông lượng trung bình `2 MiB/s` và cần sống sót trước mất link trong khoảng `10 s`, lượng byte thay đổi ước tính:

\[
2\ \mathrm{MiB/s}\times10\ \mathrm{s}=20\ \mathrm{MiB}.
\]

Backlog 16 MiB **có thể không đủ** để partial resync. Đây là ví dụ đơn giản chưa tính burst, traffic replication, thời gian reconnect và overhead; muốn có headroom phải đo **tốc độ byte thực tế, peak và khoảng mất kết nối mong muốn**.

## 10. PSYNC: bắt kịp thay đổi khi reconnect

Replica sử dụng cơ chế đồng bộ có thể yêu cầu Redis tiếp tục từ một replid/offset đã biết bằng `PSYNC`. Đây là phần giao thức replication, không phải API ứng dụng Java cần trực tiếp gọi cho mỗi GET.

Khái niệm:

~~~text
Replica B:
    "Tôi có history aaaa... đến offset 104000"

Primary A:
    "Tôi cũng có aaaa... và backlog chứa bytes sau 104000"

=> partial resynchronization:
   chỉ truyền phần còn thiếu, không cần snapshot toàn bộ dataset
~~~

Nếu điều kiện không thỏa:

~~~text
Replica B:
    "Tôi cần offset quá cũ / history không hợp lệ"

Primary A:
    "Backlog đã ghi đè phần đó / replid khác không có lịch sử chung"

=> full resynchronization
~~~

### Partial sync không có nghĩa dữ liệu chưa mất ở mọi tình huống

Partial resync giúp replica bắt kịp **primary hiện tại** khi còn chung lịch sử. Nó không khôi phục được một ghi đã chỉ xảy ra trên primary cũ bị loại khỏi topology. Sau failover, lịch sử chính thức có thể thay đổi; cần phân biệt đồng bộ kỹ thuật thành công với **không mất write ACK trong nghiệp vụ**.

## 11. Full resynchronization: chi phí đắt hơn reconnect ngắn

Khi không thể PSYNC một phần, primary cần cung cấp trạng thái dataset để replica có nền dữ liệu mới, rồi tiếp tục áp dụng thay đổi phát sinh trong thời gian đồng bộ.

~~~text
Replica B mất link quá lâu.
         |
         v
PSYNC không thể dùng backlog.
         |
         v
Primary tạo/cung cấp snapshot cho replica (có thể diskless theo config).
         |
         v
Replica nạp dataset.
         |
         v
Replica nhận stream thay đổi tiếp theo.
         |
         v
master_link_status:up; sync complete
~~~

### Chi phí

- Primary có thể cần fork/BGSAVE hoặc cơ chế diskless sync được cấu hình.
- CPU, I/O, network và memory tăng.
- Copy-on-write memory có thể tăng khi primary tiếp tục nhận write.
- Replica có thể phải load dataset lớn và chưa sẵn sàng phục vụ đọc theo policy.
- Full sync nhiều replica đồng thời có thể tạo đỉnh tải.

**Không nên cố tình giết/restart nhiều replica cùng lúc** trên production chỉ để “refresh dữ liệu”; nên giữ vận hành rolling và theo dõi áp lực full sync.

## 12. Partial resync và full resync: so sánh

| Tiêu chí | Partial resync | Full resync |
|---|---|---|
| Điều kiện | History/offset tương thích; backlog đủ | Không đủ lịch sử chung hoặc trạng thái yêu cầu sync đầy đủ |
| Dữ liệu truyền | Phần stream còn thiếu | Snapshot dataset cộng các thay đổi liên quan |
| Tốc độ | Thường nhanh khi gap nhỏ | Có thể lâu với dataset lớn |
| Băng thông | Theo byte đã bỏ lỡ | Có thể gần kích thước dataset và phần buffer |
| CPU/RAM/I/O | Thường thấp hơn | Có thể tăng mạnh do snapshot/load/CoW |
| Khả năng ảnh hưởng phục vụ | Ít hơn | Có thể ảnh hưởng p95/p99 và load |
| Là bảo đảm không mất ghi? | Không | Không |

Lựa chọn không đơn thuần dựa vào “mất mạng 30 giây” mà còn vào **tốc độ ghi, kích thước backlog, replid và thay đổi vai trò**.

## 13. Những lỗi kết nối khiến replica phải sync lại

Một số nguyên nhân:

1. TCP link bị đứt hoặc reset.
2. DNS/host/port primary không còn đúng.
3. Authentication/ACL cho replication thay đổi.
4. TLS yêu cầu certificate/SNI hoặc phiên bản không khớp.
5. Replica bị chặn bởi firewall, route hoặc security group.
6. Primary quá tải nên heartbeat/replication phản hồi chậm.
7. OS/network packet loss hoặc pause dài.
8. Primary restart hoặc bị promote/demote.
9. Replica restart, mất phần trạng thái/cache phục vụ PSYNC.
10. Backlog nhỏ so với tốc độ write hoặc thời gian disconnect.

### Đừng tăng mọi timeout một cách mù quáng

Tham số như `repl-timeout` hay `repl-ping-replica-period` ảnh hưởng cách Redis nhận biết link im lặng. Tăng timeout có thể làm ít false positive nhưng cũng kéo dài thời gian phát hiện sự cố. Cần đo network jitter, CPU pause, disk stall và yêu cầu failover trước khi đổi config.

## 14. Đọc replication lag: nhiều thước đo không giống nhau

Thường xem:

~~~redis
INFO replication
~~~

Các trường:

- `master_repl_offset`: offset trên primary.
- `slave_repl_offset`/`replica offset`: offset replica đã đồng bộ theo chỉ số tương ứng.
- `lag`: thời gian liên quan xác nhận/heartbeat trong `slaveN` trên primary, không phải một con số “số write đã mất”.
- `master_last_io_seconds_ago`: thời gian từ lần I/O gần đây trên link ở replica.
- `master_link_status`: kết nối up/down.
- `master_sync_in_progress`: đang sync dữ liệu hay không.

### Ví dụ offset lag

~~~text
Primary offset:  2,000,000
Replica offset:  1,990,000
Gap:                10,000 bytes of replication history (ước tính)
~~~

Không suy “đúng 10.000 transaction chưa replicate”. Offset đo **vị trí byte trong luồng**, không phải số business events.

Nếu replica có link `up` nhưng offset luôn tụt xa và không bắt kịp, replica có thể không thích hợp cho read-after-write hoặc failover dữ liệu quan trọng.

## 15. Replica restart: khi nào nối lại được một phần?

Một replica đã restart thường:

1. Nạp dữ liệu persistence nếu có.
2. Đọc cấu hình/vai trò được áp dụng bởi service manager, Sentinel hoặc Cluster.
3. Xác định primary hiện tại.
4. Thiết lập kết nối replication.
5. Thử tiếp tục đồng bộ theo replid/offset nếu trạng thái phù hợp vẫn còn.
6. Full sync nếu lịch sử không thể xác nhận hoặc dữ liệu nền không phù hợp.

Không hứa “replica restart luôn full sync” hoặc “replica restart luôn partial resync”. Redis phiên bản hiện đại có thể giữ metadata replication trong RDB cho một số trường hợp **restart PSYNC**, nhưng thành công phụ thuộc cách lưu persistence, history hợp lệ và backlog phía primary.

### Hai kịch bản tương phản

**A — Restart ngắn với thông tin phù hợp:** Replica khôi phục dataset/replid/offset có thể sử dụng; primary còn backlog; partial resync có thể xảy ra.

**B — Restart sau khi xóa dữ liệu local hoặc backlog không còn:** Replica không có checkpoint/history phù hợp; full resync là kết quả thường gặp.

Do đó phải xem log và trạng thái thực tế thay vì chỉ đo thời gian restart.

## 16. Primary restart: không chỉ là reconnect TCP

Primary A restart có thể ảnh hưởng:

- Replicas mất link và bắt đầu reconnect.
- Replication ID/history và trạng thái backlog sau restart.
- Persistence AOF/RDB quyết định dataset A khôi phục đến đâu.
- Sentinel/Cluster có thể đã thực hiện failover trong lúc A offline.
- Client Java phải xác định **ai đang là primary**, không chỉ reconnect địa chỉ cũ.

Nếu A restart với dataset **cũ hơn** replica hoặc primary mới, không được tự cho A nhận ghi và ghi đè topology chính thức. Trong hệ thống có Sentinel/Cluster, quy trình phục hồi thường đưa A về vai trò phù hợp với leader hiện tại.

**Một endpoint Redis cũ trở lại online không đồng nghĩa nó đã trở lại vai trò primary hợp lệ.**

## 17. Chuyển vai trò và replication IDs

Khi replica được promote lên primary, Redis cần xử lý sự chuyển tiếp **lịch sử replication** sao cho các replica khác có thể nhận biết đoạn history chung trước/sau promotion.

Redis có khái niệm:

- `master_replid`: replication ID chính của primary hiện tại.
- `master_replid2`: replication ID thứ hai, phục vụ nhận biết lịch sử trước khi thay đổi ID ở một số tình huống.
- `second_repl_offset`: ranh giới offset mà lịch sử secondary ID còn có ý nghĩa.

Ví dụ khái niệm:

~~~text
Trước promotion:
  Primary A history = replid_A
  Replica B theo replid_A đến offset N

Sau promotion:
  B trở thành primary mới, có replid_B
  B có thể còn giữ reference history replid_A đến ranh giới N

Replica C reconnect:
  nếu yêu cầu thuộc lịch sử chung còn được chấp nhận
  và backlog đủ, C có cơ hội partial resync.
~~~

Đây là một phần tối ưu **PSYNC sau failover**. Không đồng nghĩa mọi replica chắc chắn partial resync hoặc mọi ghi trên primary cũ đều sống sót.

## 18. Failover thủ công trong replication standalone

Đối với môi trường thử nghiệm standalone, có thể mô phỏng đổi vai trò:

~~~text
Primary A (:6379) -> Replica B (:6380)
~~~

Các bước ở mức kiến trúc:

1. **Dừng/giới hạn write** vào A theo cơ chế ứng dụng hoặc điều phối có thẩm quyền.
2. Đảm bảo B bắt kịp càng nhiều trạng thái A càng tốt.
3. Chuyển vai trò có kiểm soát.
4. Cập nhật đường đi ghi của Java sang primary mới.
5. Cho A theo B sau khi A trở lại.
6. Kiểm tra offset, key kiểm chứng, dữ liệu bất nhất và tiếp tục write.

Lệnh thủ công `REPLICAOF NO ONE` trên B, rồi `REPLICAOF hostB portB` trên A có thể tạo quan hệ mới, **nhưng không phải một quy trình failover an toàn hoàn chỉnh** khi có client ghi song song. Cần quản lý fencing và nguồn sự thật về primary.

### FAILOVER là lệnh hỗ trợ chuyển primary có kiểm soát

Trong Redis 6.2+ có lệnh `FAILOVER` hỗ trợ chuyển vai trò có điều phối ở những topology/phiên bản phù hợp. Các tùy chọn như `TO host port`, `TIMEOUT`, `FORCE` có ngữ nghĩa cần đọc kỹ trước khi áp dụng. **Không dùng `FORCE` như “nút tăng tốc an toàn”**; khi bỏ qua một số điều kiện, nguy cơ mất ghi có thể tăng.

Trên các triển khai Sentinel/Cluster, ưu tiên **cơ chế chuyển vai trò của chính bộ điều phối** thay vì trộn lệnh thủ công tùy ý.

## 19. Redis Sentinel điều phối failover

Sentinel giám sát nhóm primary–replica của Redis standalone, phát hiện lỗi và phối hợp **failover** khi các điều kiện về quorum/đa số và trạng thái Sentinel được đáp ứng.

~~~mermaid
flowchart TB
    J["Java + Sentinel-aware client"] --> S["Sentinel instances"]
    S --> A["Primary A"]
    A --> B["Replica B"]
    A --> C["Replica C"]
    S -.->|"failover khi A lỗi"| B
    B -.->|"promote thành primary mới"| D["Primary B"]
    D --> E["Replica A/C khi kết nối lại"]
~~~

Sơ đồ mô tả logic điều phối, không đồng nghĩa dữ liệu sẽ di chuyển như một transaction giữa tất cả node.

### Sentinel làm những gì?

- Theo dõi primary và các replica.
- Phân biệt quan sát lỗi tại một Sentinel với quyết định failover của tập Sentinel theo quy tắc.
- Chọn một replica phù hợp để promote khi cần và điều kiện cho phép.
- Cập nhật cấu hình replication của những replica khác theo primary mới.
- Cung cấp cơ chế **discovery primary hiện tại** cho client.

Sentinel **không** chuyển replication từ bất đồng bộ thành durable consensus về từng lệnh ghi. Mất write cuối vẫn có thể xảy ra.

## 20. Quan sát Sentinel và khám phá primary

Trên Sentinel endpoint, ví dụ lab tên master group `mymaster`:

~~~redis
SENTINEL MASTERS
SENTINEL MASTER mymaster
SENTINEL REPLICAS mymaster
SENTINEL GET-MASTER-ADDR-BY-NAME mymaster
SENTINEL CKQUORUM mymaster
~~~

Kết quả `GET-MASTER-ADDR-BY-NAME` là địa chỉ primary Sentinel đang biết **tại thời điểm gọi**, không phải địa chỉ bất biến. Nếu Java chỉ hỏi đúng một lần lúc khởi động rồi hard-code IP/port suốt vòng đời service, nó có thể không theo kịp failover.

### Cần có nhiều Sentinel endpoints

Khi client chỉ cấu hình **một** Sentinel, chính Sentinel đó trở thành điểm yếu discovery nếu nó không truy cập được. Thông thường cấu hình nhiều Sentinel endpoint phù hợp với topology và quyền truy cập. Theo dõi khả năng phân giải địa chỉ, DNS/NAT và ACL trên cả đường tới Sentinel lẫn Redis data nodes.

### Khi nào cần SENTINEL FAILOVER?

`SENTINEL FAILOVER mymaster` có thể yêu cầu failover thủ công theo cơ chế Sentinel; đây là **thao tác thay đổi topology** và cần sự cho phép của vận hành trên lab/production tương ứng. Không dùng nó để thí nghiệm trên hệ đang phục vụ dữ liệu thật.

## 21. Redis Cluster có cơ chế vai trò riêng

Redis Cluster quản lý hash slots và các primary/replica theo cơ chế Cluster. Không trộn điều phối Sentinel vào vai trò của node Cluster như thể hai hệ quản lý là một.

Trên Cluster node:

~~~redis
CLUSTER INFO
CLUSTER NODES
CLUSTER REPLICAS <node-id-cua-primary>
~~~

`CLUSTER NODES` có thể hiển thị node ID, địa chỉ, cờ `master`/`slave` theo định dạng cũ, link state và vùng hash slot. Các địa chỉ/slot đang phản ánh topology hiện thời.

### Failover trong Redis Cluster

Một replica được chọn/promote theo cơ chế failover của Cluster, các primary khác và cluster bus trao đổi thông tin topology để cập nhật ownership slot. Client cluster-aware phải theo dõi `MOVED`/`ASK` và thay đổi slot mapping, không chỉ đổi một hostname primary như Sentinel.

### Không dùng REPLICAOF như quy trình Cluster

Các lệnh và trạng thái Cluster phải được điều khiển theo cơ chế Cluster. Trực tiếp cố sửa vai trò bằng lệnh replication của standalone có thể bị từ chối hoặc xung đột với topology. Ưu tiên API Cluster và quy trình được hỗ trợ.

## 22. CLUSTER FAILOVER và rủi ro của chế độ ép

Trong Redis Cluster, trên một replica có thể có lệnh:

~~~redis
CLUSTER FAILOVER
~~~

Nó yêu cầu chuyển vai trò theo quy trình Cluster được hỗ trợ. Các biến thể như:

~~~text
CLUSTER FAILOVER FORCE
CLUSTER FAILOVER TAKEOVER
~~~

đều có mục đích đặc biệt và rủi ro khác chuyển vai trò bình thường. **TAKEOVER** bỏ qua một số bước điều phối an toàn thông thường, có thể tạo trạng thái bất đồng, split-brain hoặc mất dữ liệu trong những tình huống partition nhất định.

Không coi `FORCE` hay `TAKEOVER` là “cách sửa replica mất link”. Đây là thao tác quản trị **chỉ dùng khi hiểu trạng thái Cluster, quorum/slot ownership và kế hoạch khôi phục**.

## 23. Sự cố split-brain: primary cũ vẫn nhận ghi

Giả sử:

~~~text
Mạng chia hai phía:
   Phía 1: Primary A còn nhận SET x=old-side.
   Phía 2: Replica B được promote -> SET x=new-side.
~~~

Nếu ứng dụng có client kết nối đến cả hai phía, có thể tạo hai nhánh write. Sau khi mạng liền lại, **chỉ một nhánh là history chính thức** và nhánh còn lại có thể phải chuyển thành replica, dẫn tới mất các ghi chỉ có ở nhánh bị loại.

### Vì sao replication đơn thuần không giải quyết split-brain?

Replication **không** là giao thức commit đồng bộ giữa mọi replica. Sentinel/Cluster có các quy tắc quorum/đa số để giới hạn failover không hợp lệ, nhưng trong một số kịch bản mạng, primary cũ có thể nhận một số write trước khi nhận ra không còn phù hợp/không có replica.

Vì vậy:

- Client chỉ ghi qua cơ chế discovery/topology được hỗ trợ.
- Khi không xác định chắc primary, ưu tiên **ngừng hoặc từ chối ghi nhạy cảm**.
- Dùng fencing/lease/version ở nơi side effect xảy ra khi cần.
- Giữ nguồn có thẩm quyền và đối soát những kết quả không rõ sau partition.

## 24. Replica phục vụ đọc và dữ liệu stale

Replica thường được cấu hình chỉ đọc, phản hồi:

~~~redis
SET lab:repl:replica:demo value
# (error) READONLY ...
~~~

Trạng thái thực tế phụ thuộc `replica-read-only` và sản phẩm Redis. Một số cấu hình cho phép thao tác đặc biệt trên replica, nhưng **không** nên dùng replica như một nơi ghi độc lập sẽ được đồng bộ ngược trở lại primary.

### Đọc từ replica phải chấp nhận lag

~~~text
Java:
  SET order:42=paid -> primary ACK
  GET order:42      -> replica có thể trả pending
~~~

Nếu cần read-your-writes hoặc logic phân quyền/tài chính, đọc primary hoặc sử dụng mô hình consistency có kiểm chứng. Không lấy kết quả stale replica làm lý do retry lại write không idempotent.

### replica-serve-stale-data

Trong replication standalone, `replica-serve-stale-data` ảnh hưởng cách replica phản hồi một số request khi mất link với primary hoặc trong quá trình sync. Khi bật, replica có thể phục vụ **dữ liệu cũ**; khi tắt, một số lệnh dữ liệu có thể bị từ chối trong trạng thái thiếu đồng bộ.

Không xem việc GET trả thành công từ replica là bằng chứng replica đã bắt kịp primary.

## 25. WAIT giúp giảm rủi ro mất ghi cuối nhưng không bảo đảm tuyệt đối

Sau một write:

~~~redis
SET lab:repl:wait x
WAIT 1 1000
~~~

`WAIT 1 1000` chờ tới 1.000 ms để một replica xác nhận replication offset tương ứng các ghi trước đó **trên cùng connection**. Kết quả là số replica đã xác nhận, không phải `OK` chung.

### Những giới hạn cần nhớ

- Không có fsync replica được bảo đảm bởi `WAIT`.
- Chờ đủ một replica không có nghĩa replica đó chắc được promote.
- Replica đã ACK vẫn có thể gặp sự cố.
- `WAIT` trả ít hơn mong muốn khi timeout; phải kiểm tra kết quả.
- Không tạo distributed transaction hoặc durable business ledger.

Redis phiên bản hỗ trợ còn có `WAITAOF`, cho phép chờ xác nhận AOF fsync theo hợp đồng phù hợp. Ngay cả vậy, mất storage/failover và trạng thái ngoài Redis vẫn cần được đánh giá.

## 26. Primary cũ trở lại sau failover: rejoin không phải giành lại vai trò

Một trong những tình huống dễ làm sai nhất:

~~~text
T0: Primary A; Replica B theo A.
T1: A mất kết nối với phần lớn hệ thống.
T2: Sentinel/Cluster promote B thành primary.
T3: Java client chuyển sang B, ghi các giá trị mới.
T4: A trở lại mạng.
~~~

**Điều không được làm:** mặc định điều hướng Java ghi trở lại A chỉ vì hostname cũ đã ping được. A có thể giữ dataset với **những ghi không thuộc lịch sử chính thức của B**.

Trong một quá trình rejoin được điều phối:

1. Hệ quản lý topology xác định **primary hiện tại** là B.
2. A được chuyển vai trò thành replica theo B.
3. A đồng bộ theo replication history hiện hành, có thể cần full resync.
4. Client vẫn hướng write tới primary B; A chỉ được xem là replica sau khi state ổn định.
5. Những write chỉ từng nằm trên A nhưng không được B thừa nhận cần **đối soát riêng** nếu có ý nghĩa nghiệp vụ.

Khi A chuyển thành replica của B, dataset local của A có thể bị **thay thế** bởi dataset theo B trong quá trình full sync. Vì vậy, nếu nghi ngờ có dữ liệu phân kỳ quan trọng, hãy **giữ bằng chứng/backup theo runbook** trước khi cho rejoin làm mất lịch sử cũ.

## 27. Sentinel thay đổi cấu hình runtime: tránh tự sửa ngược

Sentinel không chỉ nói “B là primary”; nó còn có thể gửi chỉ thị tới replica để theo primary mới. Vì thế:

~~~text
redis.conf gốc:
   replicaof A

Sau failover:
   topology thực tế:
   A -> B (A replica, B primary)
~~~

Một service manager khởi động lại node A với file config **cũ** hoặc một template bị ghim có thể khiến nó thử theo sai địa chỉ hoặc tạo churn nếu không tương thích với cơ chế cập nhật/ghi config của Sentinel.

### Nguyên tắc cấu hình

- Quản lý đúng file cấu hình và thư mục được Sentinel/Redis quyền ghi theo deployment.
- Không ghi đè tự động topology runtime bằng config tĩnh lỗi thời sau mỗi container restart.
- Kiểm tra các cấu hình được Sentinel cập nhật và cách operator quản lý persistence của chúng.
- Nếu dùng Helm/Kubernetes Operator, xem rõ phần nào do operator làm chủ.
- Không can thiệp bằng `CONFIG REWRITE`/`REPLICAOF` tùy ý khi cơ chế quản lý có quy tắc riêng.

**Đừng đồng nhất Redis data node và Sentinel node**: mỗi bên có endpoint, lệnh, thông số giám sát và chu kỳ cấu hình khác nhau.

## 28. Khi mất primary, Sentinel chọn replica nào?

Việc promote replica không chỉ dựa vào replica có IP dễ kết nối nhất. Sentinel có xét những yếu tố liên quan khả năng ứng viên đang khỏe, dữ liệu replication, cấu hình ưu tiên và điều kiện failover.

Một cấu hình có thể dùng:

~~~conf
replica-priority 100
~~~

Thông số `replica-priority` có vai trò trong lựa chọn candidate Sentinel; replica với priority `0` thông thường không được Sentinel chọn promote. Ngoài priority, lịch sử synchronization và offset/lag còn ảnh hưởng quyết định.

### Vì sao không chọn replica chậm?

Giả sử:

~~~text
A primary: offset = 10,000,000
B replica: offset =  9,999,900
C replica: offset =  9,000,000
~~~

Với các điều kiện khác tương đương, B có lịch sử gần A hơn C. Promote C có thể làm mất nhiều write hơn, dù C đang online. Nhưng **không dùng một phép so offset đơn giản làm mô phỏng đầy đủ thuật toán chọn replica** của Sentinel.

### Priority khác “được đảm bảo promote”

Chọn priority cao không cam kết replica sẽ được promote: network, tình trạng replication, quorum, cấu hình và trạng thái các node vẫn có thể khiến failover không thành công.

## 29. Redis Cluster: reshard và failover không phải cùng một thao tác

Redis Cluster có hai loại thay đổi topology mà client Java phải phân biệt:

**Failover:** replica trở thành primary cho một vùng hash slot đang được một primary trước đó phục vụ.

**Resharding:** một phần hash slots được chuyển từ primary này sang primary khác để thay đổi phân bố dữ liệu.

Cả hai có thể gây các phản hồi định tuyến như `MOVED` hoặc `ASK` trong những tình huống liên quan, nhưng nguyên nhân và cách vận hành khác nhau.

~~~text
Cluster trước:
  A (primary slots 0..5000)
  B (primary slots 5001..10000)

Reshard:
  Một phần slots từ A -> B

Failover A:
  A-replica được promote phục vụ slots trước của A
~~~

Client cluster-aware phải cập nhật slot map và thực hiện retry có kiểm soát, thay vì chỉ dùng một connection tới địa chỉ cố định. Chuyển key giữa slot/node không có nghĩa mọi thao tác đa-key tự được hỗ trợ trên các slot khác nhau.

## 30. Khôi phục replica bị đứt link: trình tự chẩn đoán

Giả sử `master_link_status:down` trên replica:

~~~redis
INFO replication
ROLE
PING
~~~

Quy trình khái niệm:

1. **Xác minh vai trò:** replica thật sự đang theo primary nào?
2. **Kiểm tra connectivity:** host/port, firewall, routing, DNS, TLS, auth.
3. **Đọc log:** vì sao link bị ngắt hoặc handshake thất bại?
4. **Kiểm tra primary:** nó có đang chạy, là primary hợp lệ và cho phép replication không?
5. **Kiểm tra offsets/backlog:** reconnect có cơ hội partial sync không?
6. **Quan sát sync:** `master_sync_in_progress`, throughput, lag và trạng thái load.
7. **Kiểm tra sau phục hồi:** link up, replica offset bắt kịp, dữ liệu đọc phù hợp.
8. **Theo dõi tái phát:** nếu mỗi vài phút lại full sync thì xử lý nguyên nhân sâu hơn.

### Không bắt đầu bằng FLUSHALL

Xóa toàn bộ replica để “đồng bộ lại cho chắc” có thể gây full sync tốn kém và loại dữ liệu phục vụ phân tích sự cố. Đừng chạy `FLUSHALL`, xóa RDB/AOF hoặc thay role khi chưa xác định đúng nguyên nhân.

## 31. Authentication và TLS trong đường replication

Một số nguyên nhân reconnect thất bại thuộc **bảo mật kết nối**, không phải backlog:

- Password/auth token của primary đổi.
- Replica đang dùng username không có quyền đúng.
- Primary được chuyển sang TLS-only port nhưng replica vẫn dùng TCP plaintext.
- Chứng chỉ TLS hết hạn hoặc hostname verification thất bại.
- Redis replica được khởi động với cấu hình secret cũ.

Các cấu hình replication có thể gồm:

~~~conf
masteruser repl-user
masterauth <secret-configured-via-secret-manager>
~~~

Đây là ví dụ mô tả **tên tham số**, không phải yêu cầu đưa mật khẩu vào tài liệu hay source. Với Redis ACL, tài khoản replication phải có quyền tương ứng theo phiên bản/server.

### Quy tắc vận hành

- Quản lý secret qua hệ thống bảo mật; không hard-code credentials vào code Java hay repo.
- Rotate secrets theo trình tự tránh làm tất cả replicas mất link cùng lúc.
- Đồng bộ cấu hình TLS với Sentinel/Cluster và client khi thay endpoint.
- Kiểm tra server certificate/hostname và CA trong môi trường triển khai thật.
- Không tắt xác thực hoặc TLS chỉ để “sửa lỗi replication” trên production.

## 32. Primary host/port và địa chỉ công bố trong NAT, Docker, Kubernetes

Replica có thể biết endpoint primary nhưng **endpoint đó không truy cập được từ môi trường của nó**:

~~~text
Primary Redis container:
  listen nội bộ: 6379
  host mapping: 16379

Replica container:
  dùng 127.0.0.1:16379
  => 127.0.0.1 là chính replica container, không phải primary
~~~

Địa chỉ được Redis/Sentinel/Cluster công bố phải phù hợp **vùng mạng của những client và node khác**. Các cấu hình announce IP/port, DNS, service discovery hoặc NAT cần được đánh giá theo đúng topology.

### Không lấy localhost từ ví dụ lab làm cấu hình production

Trong một máy local, `127.0.0.1:6379` có thể hợp lý. Nhưng với nhiều container/pod, mỗi process có network namespace riêng. Nếu replica không kết nối được, xác minh hướng route **từ container/pod replica** chứ không chỉ thử PING từ laptop lập trình viên.

## 33. repl-timeout và heartbeat: cân bằng phát hiện lỗi

Replication link có thể im lặng vì:

- Network đứt.
- Một node bị pause dài do tải.
- I/O/tài nguyên máy không đáp ứng.
- Chậm khi đồng bộ snapshot.

Redis có các tham số như:

~~~conf
repl-timeout 60
repl-ping-replica-period 10
~~~

Đây là giá trị minh họa thường gặp trong cấu hình Redis, **không** là khuyến nghị cho mọi môi trường. Cách chúng tương tác phụ thuộc phiên bản Redis và trạng thái link.

### Trade-off

| Thay đổi | Lợi ích có thể có | Rủi ro |
|---|---|---|
| Timeout ngắn hơn | Phát hiện link im lặng nhanh hơn | False disconnect khi jitter/CPU pause |
| Timeout dài hơn | Dung thứ các khoảng chậm tạm thời | Phát hiện sự cố thật chậm hơn |
| Ping thường hơn | Có tín hiệu heartbeat thường xuyên | Tăng một ít traffic và công việc |
| Backlog lớn hơn | Tăng khả năng partial resync sau disconnect | Tốn RAM trên primary |

Thông số timeout replication **không phải toàn bộ thời gian failover của Sentinel/Cluster**. Hệ điều phối còn có cơ chế phát hiện lỗi, quorum và chuyển vai trò riêng.

## 34. Replication backlog: dùng số đo thực để chọn dung lượng

Một cách ước lượng gần đúng:

\[
\text{BacklogBudget}
\ge
\text{PeakReplicationBytesPerSecond}
\times
\text{ReconnectWindowSeconds}
\times
\text{SafetyFactor}.
\]

Ví dụ:

~~~text
Peak replication traffic: 5 MiB/s
Muốn chịu link down:     30 s
Safety factor:             2

Ước tính budget: 5 × 30 × 2 = 300 MiB.
~~~

Đây là **công thức thiết kế sơ bộ**, không phải điều kiện đủ tuyệt đối của Redis. Nếu primary restart làm mất lịch sử backlog, hoặc failover thay đổi replid theo cách không còn chung history, backlog lớn vẫn có thể không giúp partial resync.

### Bốn chỉ số nên quan sát

- `repl_backlog_size`: dung lượng cấu hình.
- `repl_backlog_histlen`: độ dài phần lịch sử đang giữ.
- `master_repl_offset`: offset hiện tại primary.
- Offset của replica và thời gian link down.

Khi replica thường xuyên full sync sau link down ngắn, **kiểm tra cả backlog và tính liên tục replid**, không chỉ tăng kích thước backlog theo cảm tính.

## 35. Full sync và memory: tránh thắt nút tài nguyên

Khi một replica cần full sync, primary có thể tạo snapshot và gửi dữ liệu. Với dataset lớn:

- Fork/COW có thể làm tăng RAM.
- Buffer ghi trong lúc sync có thể tiêu tốn thêm bộ nhớ.
- Disk I/O tăng nếu dùng RDB trên disk.
- CPU và network tăng khi serialize/chuyển snapshot.
- Replica phải nạp dataset, có thể ảnh hưởng khả năng đáp ứng GET.

### Disk-based và diskless replication

Redis có lựa chọn liên quan `repl-diskless-sync`, cho phép stream RDB trực tiếp tới replica trong những tình huống được hỗ trợ thay vì luôn tạo một file trung gian trên primary. Các tham số khác, như `repl-diskless-load` và delay để gom replicas, còn ảnh hưởng cách hoạt động tùy version.

~~~conf
repl-diskless-sync yes
~~~

**Không mặc định diskless luôn tốt hơn**: tải CPU, network, bộ nhớ replica, số lượng replica, hiệu suất ổ đĩa và tần suất full sync phải được benchmark. Diskless replication vẫn có thể dùng snapshot RDB dưới dạng luồng dữ liệu; “diskless” không có nghĩa replication không cần RAM hoặc không ảnh hưởng latency.

## 36. Đọc replica trong lúc reconnect hoặc full resync

Một ứng dụng Java có thể đọc từ replica để giảm tải primary. Nhưng khi link bị ngắt:

~~~text
Primary A: order:42 = shipped
Replica B: order:42 = pending (vì lag)
Java GET từ B: pending
~~~

Trong quá trình full sync, replica có thể đang loading/replacing dataset, không phục vụ read bình thường hoặc trả lỗi tùy state/config/version.

### Chính sách đọc phải phù hợp dữ liệu

| Dữ liệu | Đọc từ replica lagging có chấp nhận được? |
|---|---|
| Cache nội dung ít thay đổi | Có thể, nếu TTL/độ trễ chấp nhận |
| Dashboard số liệu gần thời gian thực | Tùy độ trễ cho phép |
| Trạng thái xác thực/thu hồi quyền | Nguy hiểm nếu dùng stale read làm nguồn duy nhất |
| Tồn kho giao dịch | Cần xem bảo đảm không over-sell |
| Thanh toán và số dư | Thường cần nguồn transaction có thẩm quyền |

Khi route read tới replica, cần giới hạn `max lag` theo yêu cầu và **fallback/deny** khi replica không khỏe. Một cờ `link up` không chứng minh dữ liệu không lag.

## 37. Java client sau failover: DNS cố định không đủ

Giả sử Java tạo kết nối trực tiếp:

~~~java
RedisClient client = RedisClient.create("redis://primary-a:6379");
~~~

Sau failover A → B:

- Kết nối cũ có thể mất.
- Khi A trở lại với vai trò replica, connection cũ có thể nối được nhưng `SET` trả `READONLY`.
- Client không biết B là primary nếu không có Sentinel-aware/Cluster-aware discovery hoặc endpoint/route được platform cập nhật.

### Ba trường hợp

**Standalone + thủ công:** ứng dụng phải có một cơ chế cập nhật endpoint và owner fencing khi đổi primary.

**Sentinel:** dùng Redis client hỗ trợ Sentinel, cấu hình **nhiều Sentinel nodes** và master group name.

**Redis Cluster:** dùng client Cluster-aware, hỗ trợ slot map, redirects và topology refresh.

**Không** lấy một RedisClient standalone rồi tự lập danh sách IP primary/replica và round-robin các write. Điều đó bỏ qua chủ sở hữu dữ liệu và dễ tạo `READONLY` hoặc stale read.

## 38. Java Lettuce: discovery qua Sentinel

Ví dụ Java 17+ dùng Lettuce:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.time.Duration;

public class SentinelDiscoveryDemo {
    public static void main(String[] args) {
        RedisURI uri = RedisURI.Builder
            .sentinel("sentinel-a.example.net", 26379, "mymaster")
            .withSentinel("sentinel-b.example.net", 26379)
            .withTimeout(Duration.ofSeconds(3))
            .build();

        RedisClient client = RedisClient.create(uri);
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String key = "lab:repl:sentinel:demo";
            String result = redis.set(key, "ready");
            System.out.println("write: " + result);

            String value = redis.get(key);
            System.out.println("read: " + value);
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Giới hạn ví dụ:** hai host Sentinel là placeholder, không kết nối thật nếu không có môi trường tương ứng. Java client phải có cấu hình xác thực Redis và Sentinel/TLS theo setup thực, cùng chính sách reconnect/retry/timeout. API builder và cấu hình chi tiết phụ thuộc Lettuce version; kiểm tra dependency khi triển khai.

### Sentinel discovery không giải quyết dữ liệu mất sau failover

Client tìm đúng B là primary mới giúp tiếp tục phục vụ, **không** chứng minh B có mọi write A đã ACK. Phải tách logic **tìm endpoint mới** khỏi logic **đối soát dữ liệu**.

## 39. Java Lettuce: Redis Cluster client và xử lý topology

Mô hình Cluster-aware:

~~~java
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.sync.RedisAdvancedClusterCommands;

public class ClusterTopologyDemo {
    public static void main(String[] args) {
        RedisClusterClient client = RedisClusterClient.create(
            "redis://cluster-seed.example.net:6379"
        );

        try (StatefulRedisClusterConnection<String, String> connection =
                 client.connect()) {
            RedisAdvancedClusterCommands<String, String> redis =
                connection.sync();

            redis.set("lab:repl:cluster:key1", "v1");
            System.out.println(redis.get("lab:repl:cluster:key1"));
        } finally {
            client.shutdown();
        }
    }
}
~~~

Đây là **mẫu API định tuyến Cluster**, không phải sản phẩm hoàn chỉnh:

- Seed endpoint có thể chết; nên cấu hình discovery phù hợp.
- Kiểm tra client topology refresh, adaptive refresh và xử lý `MOVED`/`ASK` theo version.
- Dùng ACL/TLS và kiểm soát timeout.
- Không gửi transaction/operation đa-key qua các hash slot khác nhau nếu Redis không hỗ trợ.
- Khi topology thay đổi, một số lệnh đang in-flight có thể thất bại hoặc có kết quả không rõ.

Không nhầm `RedisAdvancedClusterCommands` với lệnh SQL transaction: nó định tuyến commands theo slot, không tạo nguyên tử trên toàn cluster.

## 40. Reconnect tự động không đồng nghĩa retry an toàn

Lettuce và nhiều client Redis hỗ trợ tự reconnect. Điều này **không** có nghĩa mọi lệnh ứng dụng gửi trong khoảng lỗi sẽ tự hoàn thành chính xác một lần.

Timeline:

~~~text
T0 Java gửi INCR orders:count tới Primary A.
T1 A thực hiện INCR.
T2 Response bị mất do network disconnect.
T3 Sentinel promote B.
T4 Client nối lại B.
T5 Ứng dụng retry INCR.
~~~

Có hai khả năng:

- Ghi lần đầu **đã replicate** sang B → retry có thể tăng **hai lần**.
- Ghi lần đầu **chỉ trên A** rồi bị mất khi failover → retry có thể là lần tăng đầu tiên trên B.

Client chỉ thấy timeout **không tự phân biệt được** hai trường hợp. Vì vậy cần **idempotency ở tầng nghiệp vụ** và khả năng truy vấn trạng thái hiện tại từ nguồn có thẩm quyền.

### Không retry “mọi RedisException”

| Lệnh/thao tác | Đặc điểm khi retry sau kết quả không rõ |
|---|---|
| `GET` | Không tạo write; có thể thử đọc lại nếu chấp nhận thay đổi giữa hai lần |
| `SET key fixedValue` | Có thể idempotent theo value, nhưng cần xem TTL/version/race |
| `INCR`/`DECR` | Có thể đếm lặp |
| `LPUSH`/`RPUSH` | Có thể thêm phần tử trùng |
| `XADD *` | Có thể sinh **hai ID** nếu retry |
| `SADD sameMember` | Có tính idempotent theo member, nhưng side effect khác vẫn phải xem |
| Lua check-and-update | Mỗi lần thực thi nguyên tử, **không tự** idempotent giữa hai lần |

Khi write quan trọng, gửi `requestId` và ghi marker kết quả theo cùng thao tác Redis nếu có thể, hoặc dùng transaction của database/outbox để định danh logical operation.

## 41. Java: thiết kế timeout, backoff và retry có idempotency

Một lớp truy cập Redis trong ứng dụng Java nên có:

- Timeout kết nối và timeout command riêng phù hợp.
- Giới hạn tổng số lần thử và ngân sách thời gian của yêu cầu HTTP.
- Backoff có jitter khi lỗi tạm thời để tránh **thundering herd** sau failover.
- Phân loại lỗi: `READONLY`, `MOVED`, `ASK`, lỗi mạng, timeout, `WRONGTYPE`, `NOPERM`.
- Tách **reconnect của connection** khỏi **retry một business operation**.
- Correlation ID và idempotency key cho các write không tự idempotent.
- Circuit breaker/overload policy khi Cluster/Sentinel chưa ổn định.
- Không block event-loop của Lettuce với thao tác đợi/phục hồi nặng.

Pseudocode:

~~~java
Result executeWrite(Operation operation, RequestId id) {
    for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
        try {
            // Operation phải có cách nhận biết logical request đã xử lý.
            return operation.executeIdempotently(id);
        } catch (RedisTopologyTransientException e) {
            refreshTopology();
            sleepWithBoundedJitter(attempt);
        } catch (RedisOutcomeUnknownException e) {
            // Không tự chạy lại INCR/XADD nếu không có dedup.
            return reconcileOrReportUnknown(id);
        }
    }
    return Result.RETRY_EXHAUSTED;
}
~~~

**Đây là pseudocode, không phải class API có sẵn trong Lettuce**. Nó minh họa contract và nhánh xử lý lỗi; `RedisTopologyTransientException`, `RedisOutcomeUnknownException` và `executeIdempotently` phải được ứng dụng định nghĩa, dựa trên lỗi được client cung cấp.

### Với command thật, không thể luôn biết lệnh cũ đã chạy hay chưa

Nếu một connection bị mất trước khi nhận reply, chỉ reconnect thành công không đủ để kết luận trạng thái của lệnh trước. Với business write không chấp nhận lặp, phải có **hợp đồng bất biến** hoặc nguồn có thẩm quyền để điều tra.

## 42. Phân biệt sự cố topology với lỗi dữ liệu

Lỗi sau khi thay vai trò có thể phản ánh:

| Triệu chứng | Khả năng | Cách xử lý |
|---|---|---|
| `READONLY You can't write against a read only replica` | Client còn gửi write tới node đã thành replica | Refresh discovery, kết nối primary mới |
| `MOVED <slot> <host:port>` | Cluster slot owner đã thay đổi | Cluster-aware redirect và refresh slot map |
| `ASK <slot> <host:port>` | Slot đang trong giai đoạn chuyển | Client xử lý ASK theo giao thức Cluster |
| Connection refused/timeout | Node down, route/DNS/firewall hoặc failover | Backoff/reconnect, giám sát |
| `NOAUTH`/`WRONGPASS` | Credential sai hoặc chưa xác thực | Kiểm tra secret/ACL, không retry vô hạn |
| `WRONGTYPE` | Dữ liệu/key schema sai | Không giải bằng failover; sửa schema dữ liệu |
| Stale read sau SET | Đọc từ lagging replica | Đọc primary hoặc đổi consistency policy |
| Full sync lặp lại | Backlog/history quá nhỏ hoặc link thường rớt | Chẩn đoán root cause, capacity |
| `LOADING` trên replica | Đang nạp dataset/snapshot | Chờ state phù hợp, tránh route read nhạy cảm |

**Không cứ thấy lỗi Redis là chạy `REPLICAOF NO ONE`**. Nhiều lỗi nằm ở network, auth, topology cache hoặc dữ liệu ứng dụng.

## 43. Case study A: mất mạng replica 5 giây

Giả sử:

~~~text
Primary A: replication stream trung bình 500 KiB/s
Replica B: link down 5 s
Backlog A: 16 MiB
~~~

Phần backlog cần cho gap xấp xỉ:

\[
500\ \mathrm{KiB/s}\times5\ \mathrm{s}=2500\ \mathrm{KiB}\approx2.44\ \mathrm{MiB}.
\]

Nếu replid không thay đổi theo cách làm mất lịch sử chung và backlog còn đoạn offset B cần, Redis **có cơ hội** partial resync mà không truyền toàn bộ dataset.

### Các bước xác nhận

1. Đọc `master_link_status` từ B trước/sau sự cố.
2. Theo dõi `master_repl_offset` của A và `slave_repl_offset` của B.
3. Kiểm tra server logs về `PSYNC` hoặc full resync.
4. Quan sát B bắt kịp offset và `master_sync_in_progress` về 0.
5. Đo p95/p99 của Redis và Java trong thời gian nối lại.

Không sử dụng chỉ riêng `link=up` để chứng minh B đã nhận mọi ghi ngay tại thời điểm đó.

## 44. Case study B: mất mạng replica 20 phút và full sync

Giả sử:

~~~text
Primary A: stream 3 MiB/s
Replica B: link down 20 phút
Backlog A: 64 MiB
~~~

Khoảng byte bị bỏ lỡ theo thông lượng trung bình:

\[
3\ \mathrm{MiB/s}\times1200\ \mathrm{s}=3600\ \mathrm{MiB}.
\]

Backlog 64 MiB **không thể giữ đủ toàn bộ gap** trong tình huống giả định này. B thường cần full resync:

~~~text
PSYNC partial không thể đáp ứng
  -> snapshot dữ liệu
  -> truyền cho B
  -> B load snapshot
  -> replay thêm những thay đổi trong quá trình đồng bộ
  -> link online
~~~

### Chuẩn bị capacity

- Kiểm tra đủ memory headroom cho CoW và dữ liệu buffering.
- Kiểm tra băng thông giữa A và B, có QoS/rate limit phù hợp không.
- Tránh khởi chạy nhiều full sync lớn cùng lúc.
- Đánh giá `repl-diskless-sync` theo cấu hình/khả năng storage.
- Theo dõi liệu B có an toàn để đưa vào read pool sau khi hoàn tất.

**Không kết luận tăng backlog lên 3.600 MiB luôn là đáp án tốt nhất**. Chi phí giữ RAM có thể lớn hơn lợi ích; cần so với tần suất sự cố, đường truyền và chiến lược HA.

## 45. Case study C: failover thành công nhưng mất một ghi đã ACK

Timeline:

~~~text
T0: A primary, B replica.
T1: Java SET payment:42=paid -> A trả OK.
T2: B chưa nhận được SET.
T3: A mất liên lạc với phía được phép failover.
T4: Sentinel/Cluster promote B.
T5: Java GET payment:42 trên B -> giá trị cũ/thiếu.
~~~

Failover đã khôi phục đường phục vụ, nhưng **một write được primary cũ ACK đã mất khỏi history mà client hiện tại nhìn thấy**.

### Cách nhìn đúng

- Không xem đây là “mâu thuẫn với replication”, vì replication async vốn cho phép lag.
- Không khẳng định có `WAIT 1` là chắc chắn hết mọi rủi ro; ACK replica không đồng nghĩa durable ở mọi node.
- Nếu `payment:42` là bản ghi nghiệp vụ có thẩm quyền, kiến trúc đã đặt rủi ro quá lớn vào Redis async.
- Giữ ledger/transaction ở nguồn có bảo đảm phù hợp; Redis có thể làm cache và đồng bộ lại.

### Điều tra

So sánh request IDs và kết quả business commit, primary/replica offsets, failover logs, persistence status và source-of-truth. Không tự dùng A cũ quay lại làm “nguồn mới nhất” mà bỏ qua tính toàn vẹn sau failover.

## 46. Case study D: restart primary cũ sau khi Sentinel đã promote

Giả sử trong khi A không hoạt động, B nhận thêm 100 lệnh ghi. Khi A trở lại:

~~~text
Old A:
  dữ liệu từ trước failover

New B:
  dữ liệu mới sau failover
~~~

Nếu hệ thống được điều phối đúng, A sẽ được nhận biết và reconfigure thành **replica của B**, sau đó có thể cần full sync để theo history mới. A không tự giành lại vị trí primary chỉ vì nó là endpoint cũ.

### Vấn đề với static client

Nếu Java vẫn giữ Redis URI đến A:

~~~text
redis://old-primary-a:6379
~~~

thì sau rejoin A có thể trả `READONLY`. Sửa đúng là dùng Sentinel-aware discovery hoặc endpoint được vận hành cập nhật; không tắt `replica-read-only` chỉ để ghi tạm vào A.

## 47. Case study E: Redis Cluster failover và client cache topology cũ

Giả sử các slot từng thuộc primary A, replica B của A được promote. Java Cluster client còn giữ slot map cũ:

~~~text
Java command -> A (không còn phục vụ owner cũ)
  -> error / MOVED / connection failure
Java refresh topology -> B
  -> request mới được route tới B
~~~

Một Redis Cluster client đủ khả năng phải xử lý thông điệp redirect và cập nhật slot owner. Nhưng:

- Một redirect hợp lệ không chứng minh lệnh trước đã không chạy.
- Nếu client tự retry một `INCR` sau timeout, có thể tạo double increment.
- Khi failover/reshard cùng lúc, cần bounded retries và topology refresh.
- Nếu dùng pipeline đa-slot, thứ tự kết quả và retry cần tuân theo contract của client.

Không dùng socket client standalone trong mô hình Cluster rồi tự bỏ qua `MOVED`.

## 48. Quan sát biến động vai trò và rủi ro reconnect

Metrics hữu ích:

~~~text
redis_replication_role
redis_replication_link_up
redis_primary_replication_offset
redis_replica_replication_offset
redis_replication_offset_gap_bytes
redis_replication_full_sync_total
redis_replication_partial_sync_total
redis_replication_reconnect_total
redis_failover_total
redis_replica_sync_duration_seconds
redis_client_readonly_errors_total
redis_client_redirects_total
redis_client_command_timeouts_total
redis_client_retries_total
~~~

Tên là **gợi ý thiết kế** theo hệ metrics; không phải tên field Redis Exporter bắt buộc. Với Redis server:

~~~redis
INFO replication
INFO stats
INFO persistence
ROLE
~~~

Trong `INFO stats`, một số phiên bản có các counters như `sync_full`, `sync_partial_ok` và `sync_partial_err` giúp quan sát lịch sử resynchronization, nhưng cần xác minh tên trường thực tế.

### Tín hiệu cảnh báo

- Replication link down kéo dài.
- Offset gap tăng, replica không bắt kịp.
- Full sync xảy ra nhiều lần trong một giờ.
- Số lần promote/failover vượt kỳ vọng.
- Client `READONLY` errors tăng sau failover.
- `MOVED`/`ASK` tăng liên tục không phải do reshard có chủ đích.
- Replication reconnect loops do auth/TLS sai.
- Snapshot/CoW memory tăng mạnh trong full resync.

Đọc metric tại **mọi node liên quan**; không chỉ tại primary hiện hành.

## 49. Runbook: replica mất link trong khi primary còn khỏe

**Mục tiêu:** khôi phục replica mà không thay primary không cần thiết.

**Bước 1 – Kiểm tra node và vai trò.** Dùng `ROLE`, `INFO replication` trên A và B.

**Bước 2 – Xác minh network.** DNS, firewall, port, TLS và auth từ vị trí B tới A.

**Bước 3 – Đọc trạng thái link.** `master_link_status`, `master_last_io_seconds_ago`, offsets.

**Bước 4 – Đánh giá backlog.** Tốc độ stream × downtime, backlog history còn không.

**Bước 5 – Quan sát reconnect.** Partial hay full resync, thời gian sync và tài nguyên.

**Bước 6 – Kiểm tra data-read readiness.** B có bắt kịp và có phù hợp phục vụ traffic đọc không?

**Bước 7 – Điều tra nguyên nhân gốc.** Network flapping, credential rotation, overcommitted CPU, disk latency, OOM.

**Bước 8 – Ngăn tái phát.** Cập nhật alert, capacity và playbook, không chỉ restart để che lỗi.

Không thay vai trò primary nếu chỉ một replica bị mất link và hệ thống hiện tại còn phục vụ bình thường, trừ khi có lý do vận hành cụ thể.

## 50. Runbook: primary lỗi và hệ điều phối bắt đầu failover

**Bước 1 – Khoanh vùng:** primary có chết thật hay chỉ một client không truy cập được?

**Bước 2 – Xác định cơ chế:** Sentinel, Redis Cluster hay standalone thủ công?

**Bước 3 – Không tạo nhiều primary:** tránh `REPLICAOF NO ONE`/`CLUSTER FAILOVER TAKEOVER` ngẫu hứng.

**Bước 4 – Quan sát bầu/chuyển vai trò:** xem trạng thái Sentinel hoặc Cluster theo quyền vận hành.

**Bước 5 – Theo dõi client:** discovery, reconnect, `READONLY`, `MOVED` và timeout.

**Bước 6 – Đánh giá độ mất ghi:** offsets, replication lag, AOF/RDB và nguồn nghiệp vụ.

**Bước 7 – Xác minh primary mới:** đọc/ghi một bộ key **lab/health-check** riêng, không sửa key business.

**Bước 8 – Rejoin primary cũ:** theo hướng dẫn topology, không tự promote cũ.

**Bước 9 – Đối soát:** xử lý các logical writes bị timeout hoặc biến mất sau failover.

**Bước 10 – Ghi nhận sự cố:** RPO/RTO thực tế, thời điểm failover, lỗi client, root cause.

Với hệ thống nhạy cảm, không kết luận “failover thành công” chỉ khi `PING` thành công; cần kiểm tra **đúng role, đúng dữ liệu và đúng đường ghi**.

## 51. Thực hành A — xác định primary và replica

Chuẩn bị Redis **lab** có một primary và một replica, ví dụ:

~~~text
Primary: 127.0.0.1:16379
Replica: 127.0.0.1:16380
~~~

Không dùng port Redis production; việc khởi tạo các instance độc lập thuộc lab đã được chuẩn bị.

Trên primary:

~~~redis
ROLE
INFO replication
~~~

Trên replica:

~~~redis
ROLE
INFO replication
~~~

**Câu hỏi:** primary có bao nhiêu replica kết nối? Replica đang theo host/port nào? `master_link_status` là gì?

**Đáp án:** đọc kết quả thật thay vì suy từ tên port. Khi link ổn định, primary nhìn thấy replica online, replica ghi nhận đúng primary và `master_link_status:up`. Nếu kết quả không đúng, phải sửa cấu hình/topology lab trước khi thử failover.

## 52. Thực hành B — mô phỏng replica mất kết nối ngắn

Trên lab:

1. Ghi một số key thử nghiệm vào primary.
2. Tạo một gián đoạn network ngắn **có thể đảo ngược** tới replica, không đụng production.
3. Quan sát `master_link_status:down` trên replica nếu gián đoạn kéo dài đủ để phát hiện.
4. Khôi phục network.
5. Quan sát replica nối lại và log sync.

**Câu hỏi:** làm sao biết đó là partial resync?

**Đáp án:** xem replication logs và các counters `sync_partial_ok`/`sync_full` nếu version hỗ trợ, cùng replid/offset/backlog. Không lấy mỗi việc GET trả giá trị đúng làm bằng chứng “chắc chắn partial sync”.

## 53. Thực hành C — đổi kích thước backlog và phân tích trade-off

Cho:

~~~text
Replication stream peak = 4 MiB/s
Link down dự kiến       = 20 s
Backlog hiện tại        = 32 MiB
~~~

**Câu hỏi:**

1. Lượng replication history có thể cần trong gap là bao nhiêu?
2. Backlog 32 MiB có chắc đủ không?
3. Khi tăng backlog lên 128 MiB, cái giá là gì?

**Đáp án:**

\[
4\times20=80\ \mathrm{MiB}.
\]

Backlog 32 MiB có thể không đủ, làm Redis cần full sync. Tăng lên 128 MiB tạo thêm cơ hội partial sync khi histories phù hợp, nhưng tiêu tốn RAM và không giải quyết mất replid/primary history hay downtime lâu hơn.

## 54. Thực hành D — primary crash và promotion thủ công

Chỉ trong lab **không do Sentinel/Cluster điều phối**, chuẩn bị:

~~~text
A primary -> B replica
~~~

**Nhiệm vụ phân tích:**

1. Ghi key thử nghiệm vào A và kiểm tra B bắt kịp.
2. Giả lập A không còn phục vụ, chặn đường write tới A.
3. Mô tả thao tác đưa B thành primary bằng `REPLICAOF NO ONE`.
4. Mô tả cách rejoin A thành replica của B khi A trở lại.
5. Trả lời vì sao cần dừng/định tuyến lại client và đối soát ghi.

**Đáp án:** promotion không tự mang consensus, và A/B có thể có lịch sử khác nhau. Client phải chỉ ghi tới primary được hệ thống xác nhận; replica cũ hoặc primary cũ cần sync theo đúng history.

## 55. Thực hành E — phân biệt Sentinel với Cluster

Đặt hai môi trường:

~~~text
Môi trường 1:
  Redis standalone primary + replicas + Sentinel ensemble

Môi trường 2:
  Redis Cluster với 3 primary + 3 replica
~~~

**Câu hỏi:**

1. Với Sentinel, client tìm primary mới bằng cách nào?
2. Với Cluster, client biết key thuộc node nào bằng cách nào?
3. `REPLICAOF NO ONE` có phải thao tác failover chung cho cả hai không?

**Đáp án:**

1. Sentinel discovery theo master group name, có nhiều Sentinel endpoints.
2. Cluster-aware client duy trì slot map và xử lý redirects/topology changes.
3. Không; cần cơ chế đổi vai trò tương ứng với từng topology, tránh ghi thủ công gây xung đột.

## 56. Thực hành F — client nhận READONLY sau failover

Timeline:

~~~text
A primary bị lỗi.
B được promote.
A quay lại làm replica của B.
Java vẫn dùng redis://A:6379.
Java SET x 1 -> READONLY.
~~~

**Câu hỏi:** có nên tắt `replica-read-only` trên A để ứng dụng tiếp tục ghi không?

**Đáp án:** không. Phải sửa discovery/đường định tuyến ghi để tới B, bảo vệ tránh split-brain. Việc cho phép ghi cục bộ trên replica có thể không được truyền ngược lên primary và gây trạng thái khó hiểu.

## 57. Thực hành G — stale read từ replica

Giả sử:

~~~text
A primary nhận SET stock:42=0 -> OK
B replica chưa nhận write mới, đang giữ stock:42=1
Java GET stock:42 từ B -> 1
~~~

**Câu hỏi:** liệu việc B `master_link_status:up` chứng minh GET luôn mới nhất không?

**Đáp án:** không. Link up không xóa độ trễ replication. Với quyết định bán hàng, phải có thao tác nguyên tử và nguồn có thẩm quyền; không quyết định bán chỉ dựa trên một stale read.

## 58. Thực hành H — WAIT và nguy cơ failover

Trên Redis lab có replica:

~~~redis
SET lab:repl:exercise:wait value
WAIT 1 1000
~~~

**Câu hỏi:**

1. Vì sao dùng cùng connection sau `SET`?
2. `WAIT` trả `1` có nghĩa replica đã fsync chưa?
3. Nếu replica B ACK, sau đó B chết và C khác được promote thì dữ liệu thế nào?

**Đáp án:** `WAIT` chờ replication offset trên connection, không xác nhận fsync; replica khác được promote có thể không có ghi. Không biến kết quả WAIT thành cam kết durable mọi lỗi.

## 59. Thực hành I — unknown outcome với INCR

~~~text
Java gửi INCR counter:orders.
Primary A đã chạy.
Reply mất.
Client chuyển sang primary B.
Java muốn retry.
~~~

**Câu hỏi:** retry tự động an toàn không?

**Đáp án:** không, vì B có thể đã nhận tăng lần đầu hoặc chưa. Thiết kế logical request ID, marker idempotency/transaction phù hợp hoặc đối soát từ nguồn nghiệp vụ. Không khẳng định mọi retry của thư viện đều biết đúng outcome.

## 60. Thực hành J — lập kế hoạch rolling restart

Một nhóm có:

~~~text
Primary A
Replica B
Replica C
Dataset lớn, backlog hữu hạn
~~~

**Nhiệm vụ:** mô tả thứ tự restart ít ảnh hưởng khả năng phục vụ.

**Đáp án gợi ý:**

1. Đo health/lag và xác nhận hiện có đủ replica khỏe.
2. Restart **từng replica** có kiểm soát, không đồng loạt.
3. Đợi replica đã restart bắt kịp và kiểm tra resync/CPU/RAM.
4. Nếu cần restart primary, dùng quy trình failover có kiểm soát phù hợp Sentinel/Cluster (không chỉ kill tùy ý).
5. Xác minh client rediscovery và write path.
6. Khi primary cũ trở lại, kiểm tra vai trò rejoin và replication link.
7. Đối soát một vài key lab/health-check và theo dõi replication errors.

**Không** coi rolling restart là biện pháp chữa tất cả lỗi; nó có thể kích hoạt full sync nặng và tăng rủi ro thiếu replica nếu thực hiện khi cluster đang suy giảm.

## 61. Thực hành K — phân loại lỗi và viết runbook

Cho ba triệu chứng:

~~~text
1. Replica B: master_link_status:down, auth error trong log.
2. Java: MOVED sau khi Redis Cluster reshard.
3. Java: READONLY sau Sentinel failover.
~~~

**Câu hỏi:** triệu chứng nào cần sửa replication credential, topology refresh, hoặc primary discovery?

**Đáp án:**

1. Sửa auth/ACL/TLS của **replication link**, không tăng backlog trước.
2. Dùng Cluster-aware redirect/refresh slot map.
3. Dùng Sentinel-aware discovery hoặc endpoint được cập nhật, không ghi vào replica.

Không đồng nhất tất cả thành “Redis bị chậm” hoặc “cần restart”.

## 62. Những ngộ nhận phổ biến

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Replica đọc được nghĩa là đã bắt kịp primary.” | Replica có thể phục vụ stale data. |
| “Primary trả OK nghĩa là mọi replica đã có ghi.” | Replication thông thường bất đồng bộ. |
| “Một replica mất mạng luôn cần full sync.” | Nếu replid/offset và backlog phù hợp có thể partial resync. |
| “Backlog là lịch sử không giới hạn.” | Nó là bộ đệm hữu hạn, dữ liệu cũ bị ghi đè. |
| “Backlog size = số key lưu được.” | Backlog tính byte replication stream, không phải số key. |
| “Offset là số transaction đã xử lý.” | Offset là vị trí trong luồng replication. |
| “Hai node offset giống nhau chắc cùng dataset.” | Cần cùng replication history ID/ràng buộc phù hợp. |
| “Restart replica luôn full sync.” | Có thể partial nếu trạng thái restart PSYNC tương thích. |
| “Restart primary cũ là tự lấy lại vai trò.” | Vai trò do topology hiện hành và điều phối quyết định. |
| “REPLICAOF NO ONE là bầu leader an toàn.” | Đây là thao tác thay vai trò, không phải consensus. |
| “SENTINEL FAILOVER có nghĩa không mất dữ liệu.” | Failover tăng availability, vẫn có async lag. |
| “Sentinel và Redis Cluster dùng cùng cơ chế slot/role.” | Sentinel quản lý nhóm standalone; Cluster còn có hash slots/redirects. |
| “CLUSTER FAILOVER TAKEOVER luôn an toàn.” | Chế độ ép bỏ qua một số bước và tăng rủi ro consistency. |
| “READONLY sau failover nên tắt replica-read-only.” | Phải route write tới primary hiện tại. |
| “MOVED/ASK là dữ liệu hỏng.” | Thường phản ánh topology/slot routing của Cluster. |
| “WAIT 1 = replica đã fsync ghi xuống disk.” | WAIT chờ replication ACK, không phải durable fsync. |
| “WAITAOF là transaction đa hệ thống.” | Không thay thế backup/failover/SQL transaction. |
| “Tự reconnect nghĩa là INCR retry đúng một lần.” | Outcome trước disconnect có thể không rõ. |
| “Một Sentinel endpoint là đủ cho HA client.” | Cần tránh single point of failure ở discovery. |
| “Một primary cũ quay lại thì phải dùng nó vì dữ liệu có vẻ mới hơn.” | Nó có thể chứa nhánh history bị loại; cần rejoin theo primary chính thức. |
| “Chỉ đo lag giây là biết đúng số write có thể mất.” | Cần offsets, write pattern và nguồn có thẩm quyền. |
| “Cứ tăng timeout là hết disconnect.” | Có thể che network/auth/resource issue và làm phát hiện lỗi chậm hơn. |
| “Restart đồng loạt replicas tiết kiệm thời gian.” | Có thể tạo nhiều full sync và rủi ro HA. |

## 63. Checklist trước khi triển khai thay vai trò và reconnect

- [ ] Đã xác định topology: standalone, Sentinel hay Redis Cluster?
- [ ] Ứng dụng có phân biệt primary và replica trên đường ghi/đọc?
- [ ] Có theo dõi `ROLE` và `INFO replication` trên các node?
- [ ] Có quan sát replication IDs, offsets, backlog và trạng thái link?
- [ ] Backlog được chọn theo throughput byte và downtime mong muốn?
- [ ] Có biết khi nào partial sync và khi nào phải full sync?
- [ ] Có memory/disk/network headroom cho full resync và CoW?
- [ ] Có chính sách rolling restart, tránh nhiều replica full sync đồng thời?
- [ ] Cấu hình sau restart có thể giữ đúng primary sau failover?
- [ ] Primary cũ rejoin theo primary mới, không tự nhận ghi?
- [ ] Các thao tác `REPLICAOF`/`FAILOVER`/`CLUSTER FAILOVER` có giới hạn quyền?
- [ ] Sentinel quorum, nhiều endpoints và master-name discovery được kiểm tra?
- [ ] Cluster-aware client có xử lý `MOVED`/`ASK` và refresh slot map?
- [ ] Auth/ACL/TLS replication và Sentinel/Cluster được cấu hình nhất quán?
- [ ] Địa chỉ announce/DNS/NAT đúng trong tất cả network namespaces?
- [ ] Có tránh route read nhạy cảm tới replica lagging?
- [ ] Có đối soát lệnh đã ACK nhưng bị mất trên primary mới?
- [ ] Có xử lý timeout không rõ kết quả và idempotency của `INCR`/`XADD`?
- [ ] `WAIT`/`WAITAOF` được dùng đúng ngữ nghĩa nếu có yêu cầu?
- [ ] RPO/RTO được định nghĩa và đo trong failover drill?
- [ ] Có giám sát số full/partial resync và vòng reconnect lặp?
- [ ] Có kịch bản thử network partition và failover trong lab?
- [ ] Có runbook kiểm tra hậu sự cố và nguồn dữ liệu có thẩm quyền?

## 64. Tổng kết

**Đổi vai trò, khởi động lại và khôi phục kết nối** là những trạng thái vận hành có thể xảy ra thường xuyên trong Redis replication. Khi replica mất link, nó cố nối lại theo **replication ID và offset**: nếu primary còn đoạn stream cần thiết trong **replication backlog**, nó có thể thực hiện **partial resynchronization**; nếu không còn lịch sử tương thích, cần **full resynchronization** bằng snapshot và các thay đổi tiếp theo. Full sync có thể tốn CPU, RAM, I/O và băng thông hơn nhiều so với việc nối lại một phần.

Khi primary bị lỗi, **Sentinel** hoặc **Redis Cluster** có thể điều phối việc promote một replica và cập nhật topology, nhưng replication thông thường vẫn **bất đồng bộ**. Một write đã được primary cũ trả `OK` có thể không tồn tại trên primary mới. `WAIT` giúp kiểm tra xác nhận từ replica theo offset nhưng không chứng minh fsync; Redis có `WAITAOF` trên phiên bản hỗ trợ nếu cần xác nhận persistence cụ thể. Không thao tác `REPLICAOF NO ONE`, `CLUSTER FAILOVER FORCE/TAKEOVER` hoặc ghi vào primary cũ một cách tùy tiện.

Đối với Java, khả năng **discovery lại primary**, reconnect, refresh Cluster slot map, xử lý `READONLY`/`MOVED`/`ASK`, bounded retries và **idempotency** quan trọng như chính cơ chế replication. Khi primary cũ quay lại, nó phải theo topology hợp lệ chứ không tự giành lại quyền ghi. Nền tảng đáng tin cần giám sát **role/link/offset/lag/full sync**, có headroom và rolling restart, runbook failover, kiểm thử RPO/RTO và một nguồn dữ liệu nghiệp vụ có độ bền tương ứng với yêu cầu.

## Tài liệu tham khảo

- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — replication IDs, offsets, PSYNC, backlog, full/partial resynchronization.
- [Redis — REPLICAOF](https://redis.io/docs/latest/commands/replicaof/) — chuyển primary upstream và dừng replication.
- [Redis — ROLE](https://redis.io/docs/latest/commands/role/) và [INFO](https://redis.io/docs/latest/commands/info/) — trạng thái role, link, sync và offsets.
- [Redis — Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/) — discovery, failover, cấu hình theo dõi primary–replica.
- [Redis — Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — hash slot, topology và failover.
- [Redis — CLUSTER FAILOVER](https://redis.io/docs/latest/commands/cluster-failover/) — chuyển role thủ công trong Cluster.
- [Redis — WAIT](https://redis.io/docs/latest/commands/wait/) và [WAITAOF](https://redis.io/docs/latest/commands/waitaof/) — confirmation replication và AOF fsync.
- [Redis — FAILOVER](https://redis.io/docs/latest/commands/failover/) — chuyển primary có kiểm soát ở topology được hỗ trợ.
