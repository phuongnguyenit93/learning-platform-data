# Phân biệt replica với bản sao lưu độc lập trong Redis

Một hệ thống Redis có một primary và hai replicas. Cả ba node đều phản hồi `PING`, replication lag nhỏ, Sentinel có thể chuyển đổi primary khi một máy chết. Vậy hệ thống đã có **bản sao lưu** chưa? **Chưa chắc.** Nếu ứng dụng chạy nhầm `DEL`, `FLUSHDB` hoặc ghi đè toàn bộ session, những thay đổi hợp lệ theo giao thức Redis thường được **nhân bản sang replicas**. Khi phát hiện lỗi, cả primary lẫn replicas có thể đã cùng mất dữ liệu cần khôi phục.

**Replica** và **backup độc lập** giải quyết những câu hỏi khác nhau:

- **Replica:** “Khi node đang phục vụ ngừng hoạt động, có node nào còn trạng thái tương đối mới để tiếp tục phục vụ không?”
- **Backup độc lập:** “Khi dữ liệu bị xóa, sửa sai, hỏng hoặc toàn bộ hệ thống gặp sự cố, có thể lấy lại một **trạng thái được lưu từ trước** ngoài miền lỗi hiện tại không?”

Một hệ thống có thể có ba replicas nhưng vẫn không có điểm khôi phục hữu ích. Ngược lại, có RDB backup trong kho độc lập nhưng không có replica thì vẫn có thể phục hồi dữ liệu sau sự cố, tuy nhiên cần thời gian dựng lại dịch vụ và có thể chấp nhận RPO dài hơn. Thiết kế tốt thường kết hợp **replication cho high availability** và **backup có kiểm thử restore cho data recovery**, không dùng cái này thay thế cái kia.

Bài thuộc chương **Sao lưu và nâng cấp** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Redis được sử dụng cho String, Hash, Set, Sorted Set, Streams, TTL, giao dịch, cache, persistence, Sentinel, Cluster và Java clients. Vì vậy nội dung đặt backup trong toàn bộ vòng đời vận hành: phân loại dữ liệu, đặt RPO/RTO, tạo ảnh chụp, sao chép ra nơi độc lập, bảo vệ, phục hồi và kiểm chứng trước/sau nâng cấp.

**Mục tiêu học tập**

1. Phân biệt rõ **replica, Redis persistence, snapshot file, backup độc lập và disaster recovery**.
2. Hiểu replication bất đồng bộ, lag/offset, tác động của `DEL`/`EXPIRE`/`FLUSHALL` và failover.
3. Giải thích **RPO**, **RTO**, consistency point, backup retention và failure domain.
4. Thiết kế quy trình chụp **RDB trên replica** nhưng lưu tệp sao lưu **ra ngoài replica** với kiểm chứng hoàn tất.
5. Biết vì sao sao chép AOF live tùy tiện không phải một backup nhất quán, nhất là dạng multi-part AOF.
6. Xây quy trình restore cô lập, test dữ liệu và phục hồi an toàn cho standalone, Sentinel và Redis Cluster.
7. Phân tích chi phí, bảo mật, version compatibility và rủi ro backup/rollback khi nâng cấp Redis.
8. Viết runbook và checklist bảo vệ dữ liệu có thể áp dụng cho Java application.

## 1. Năm khái niệm không được đánh đồng

| Khái niệm | Đích chính | Đặc trưng | Không tự bảo đảm |
| --- | --- | --- | --- |
| **Redis replica** | Sẵn sàng phục vụ khi primary lỗi; đọc hoặc dự phòng | Theo dõi gần thời gian thực các thay đổi từ primary | Quay lại dữ liệu trước một lệnh xóa/sửa sai |
| **RDB persistence** | Lưu trạng thái dataset tại một thời điểm thành file | Có thể được tạo bởi `BGSAVE`, ghi xuống disk của Redis | Bản sao độc lập khỏi node/volume/host |
| **AOF persistence** | Ghi lại thay đổi dữ liệu theo log để khôi phục sau restart | Phụ thuộc `appendonly` và chính sách fsync/rewrite | Không lưu vĩnh viễn mọi phiên bản lịch sử hoặc ngăn lệnh xóa |
| **Backup độc lập** | Lấy lại dữ liệu từ một recovery point được giữ riêng | Snapshot/artifact được lưu ngoài failure domain, có retention và restore test | Sẵn sàng failover tức thời |
| **Disaster recovery (DR)** | Khôi phục dịch vụ sau sự cố lớn | Kết hợp dữ liệu, hạ tầng, identity, cấu hình và runbook | RPO/RTO bằng 0 nếu chưa thiết kế/kiểm thử |

**Tệp `dump.rdb` nằm duy nhất trên ổ đĩa của primary không phải chiến lược backup độc lập**, dù nó là snapshot có ích cho khởi động lại Redis. Nếu ổ đĩa hoặc tài khoản quản trị cùng bị compromise, tệp đó cũng có thể mất.

### 1.1. Replication có ích nhưng giải quyết vấn đề khác

```mermaid
flowchart TD
    P["Redis primary"] -->|"Replication stream"| R1["Replica 1"]
    P -->|"Replication stream"| R2["Replica 2"]
    P -.->|"BGSAVE/AOF trên cùng node"| LOCAL["Local persistence"]
    R1 -->|"BGSAVE + kiểm tra + copy"| B["Backup artifact"]
    B --> O["Kho độc lập: quyền riêng, retention, immutable/offsite"]
    O --> V["Isolated restore verification"]
    R2 -.->|"Có thể promote khi primary lỗi"| FAIL["Availability / failover"]
```

Sơ đồ phân biệt **hai luồng**: nhân bản để có node đang chạy và sao lưu theo phiên bản để có dữ liệu quá khứ. Backup có thể tạo từ primary hoặc replica, nhưng **phải được đưa ra ngoài miền lỗi chung** mới đáp ứng mục tiêu độc lập.

## 2. RPO và RTO: định nghĩa trước khi chọn công nghệ

**RPO — Recovery Point Objective:** lượng mất dữ liệu tối đa có thể chấp nhận, thường được biểu diễn bằng khoảng thời gian từ điểm khôi phục đến lúc sự cố xảy ra.

**RTO — Recovery Time Objective:** thời gian tối đa mong muốn để khôi phục một dịch vụ/khả năng nghiệp vụ tới mức chấp nhận sau sự cố.

Ví dụ giả định:

```text
12:00  Bản backup hợp lệ cuối cùng
12:37  Ứng dụng ghi nhầm/xóa dữ liệu
12:45  Phát hiện và ngăn ghi mới
13:15  Khôi phục xong trên môi trường cô lập
13:40  Dịch vụ được đưa trở lại phục vụ
```

Nếu quyết định khôi phục từ backup 12:00, những thay đổi hợp lệ sau 12:00 **có thể không nằm trong backup**; phần đó cần đối soát/replay từ nguồn khác hoặc được chấp nhận theo RPO nghiệp vụ. Thời gian khôi phục dịch vụ có thể bao gồm triage, quyết định, tải backup, restore, kiểm tra và chuyển traffic.

### 2.1. RPO của replica không bằng 0

Redis replication thông thường **bất đồng bộ**. Primary có thể đã ACK một write cho Java trong khi replica chưa áp dụng write đó. Nếu primary mất và replica chậm hơn được promote, một số write đã được ACK có thể không có trong primary mới.

`WAIT` giúp client chờ một số replica xác nhận offset, và `WAITAOF` trên phiên bản hỗ trợ giúp chờ mốc fsync liên quan; nhưng chúng **không biến Redis replication thành distributed commit bảo đảm zero data loss** trong mọi failover/network partition. Đồng thời các lệnh này **không tạo backup độc lập**.

### 2.2. Hai loại RPO cần phân biệt

- **Failover RPO:** có thể mất bao nhiêu thay đổi gần nhất nếu primary chết và replica được promote.
- **Backup recovery RPO:** điểm backup gần nhất an toàn là lúc nào; nếu restore sau lỗi xóa/sửa logic, sẽ mất hay cần tái áp dụng bao nhiêu thay đổi hợp lệ.

Hai số này có thể rất khác nhau. Hệ thống có failover trong vài giây vẫn có thể chỉ tạo backup mỗi ngày.

### 2.3. RTO không chỉ là thời gian tải file RDB

Khôi phục cần cả DNS/service discovery, ACL/TLS, Redis version, Cluster slots, Java reconnect, cache warmup, event consumers, đối soát và cutover. RTO đo **khả năng phục vụ nghiệp vụ trở lại**, không chỉ “redis-server đã PONG”.

## 3. Redis replication vận hành ở mức nào?

Trong mô hình cơ bản:

1. Replica kết nối tới primary và thực hiện synchronization.
2. Có thể xảy ra **full synchronization** với snapshot và phần replication stream liên quan, hoặc **partial resynchronization** nếu backlog/điều kiện cho phép.
3. Primary tiếp tục truyền những thay đổi dataset theo replication stream.
4. Replica áp dụng những thay đổi được nhận theo thứ tự/semantics của Redis.

```mermaid
sequenceDiagram
    participant J as Java service
    participant P as Primary
    participant R as Replica
    J->>P: SET inventory:sku9 20
    P-->>J: OK
    P-->>R: Replication stream chứa thay đổi
    Note over P,R: ACK cho Java có thể đến trước khi replica áp dụng
    R->>R: Áp dụng thay đổi
```

Đừng coi hình vẽ là bảo đảm thứ tự chính xác của từng packet. Trong thực tế, primary gửi luồng và trả replies theo thực thi, network buffering và event-loop scheduling có thể khác; điều cốt lõi là **ACK cho client không mặc nhiên xác nhận tất cả replicas đã lưu bền**.

### 3.1. Replica là bản sao đang thay đổi

Replica **không đóng băng** tại một thời điểm. Nó được thiết kế để đi theo trạng thái logic hiện tại của primary, bao gồm các thao tác sửa, xóa và expiration/eviction được phản ánh qua replication.

Điều này rất tốt cho failover: node dự phòng theo kịp trạng thái mới. Nhưng đối với khôi phục **dữ liệu quá khứ**, đây chính là giới hạn lớn nhất.

### 3.2. Quan sát bằng ROLE và INFO replication

```bash
redis-cli -h redis-primary.internal -p 6379 ROLE
redis-cli -h redis-replica.internal -p 6379 ROLE
redis-cli -h redis-primary.internal -p 6379 INFO replication
redis-cli -h redis-replica.internal -p 6379 INFO replication
```

Các host chỉ minh họa; khi thực hành cần endpoint/ACL/TLS được phép. Những trường thường hữu ích là `role`, `connected_slaves` trên primary, `master_link_status`, `master_sync_in_progress` và các replication offsets.

### 3.3. Replication offset không phải số bản ghi

Nếu primary và replica có offset chênh nhau 1000, điều đó **không có nghĩa replica thiếu đúng 1000 key hoặc 1000 commands**. Offset là vị trí trong replication stream. Dùng nó cùng tình trạng link, thời gian và workload để theo dõi tiến độ, không dùng làm phép đo số record dữ liệu bị mất.

## 4. Khi DEL xảy ra, replica cũng có thể mất key

Giả sử ứng dụng đã vô tình xóa một key quan trọng:

```redis
SET order:42:state PAID
DEL order:42:state
```

Nếu hai command được ghi nhận và nhân bản thành công, replica có thể đã có trạng thái giống primary: **key không còn tồn tại**.

```mermaid
sequenceDiagram
    participant A as Ứng dụng/Operator
    participant P as Primary
    participant R as Replica
    participant B as Backup snapshot từ trước
    Note over P,R: order:42:state = PAID
    Note over B: Snapshot giữ trạng thái PAID
    A->>P: DEL order:42:state
    P-->>A: 1
    P->>R: Replicate deletion
    R->>R: Xóa key
    Note over P,R: Trạng thái mới đều không còn key
    Note over B: Bản lưu độc lập vẫn còn dữ liệu cũ
```

**Nếu cố promote replica sau khi lệnh xóa đã được nhân bản, ta có thể chỉ đổi máy phục vụ một dataset đã bị xóa**, không lấy lại key. Replica được sinh ra để **đồng bộ**, không phải duy trì phiên bản lịch sử.

### 4.1. FLUSHDB/FLUSHALL cũng có thể lan truyền

`FLUSHDB`/`FLUSHALL` là các lệnh gây xóa dữ liệu ở phạm vi tương ứng và tác động của chúng có thể được truyền theo replication. Trong Redis Cluster, `FLUSHALL` trên một node có phạm vi theo node đó; không suy nó là một lệnh điều phối toàn Cluster. Dù vậy tác hại đối với dữ liệu của node và các replicas liên quan vẫn nghiêm trọng.

**Không bao giờ chạy các lệnh này như một lab trên Redis dùng chung.**

### 4.2. Ghi đè sai khó phát hiện hơn xóa

Nếu một deploy lỗi ghi giá thành `0` hoặc cache tenant A dưới key tenant B, replicas cũng nhận cập nhật sai. `GET` và `ROLE` có thể tiếp tục trả kết quả bình thường. Backup theo phiên bản giúp có **điểm đối chiếu trước lỗi** và cho phép khôi phục có chọn lọc khi có công cụ thích hợp.

## 5. Replica không giải quyết được những kiểu sự cố nào?

| Sự cố | Replica giúp gì? | Vì sao vẫn cần backup độc lập? |
| --- | --- | --- |
| Primary process chết | Có thể promote replica để phục vụ | Replica có thể thiếu writes gần nhất; cần điểm phục hồi độc lập |
| Primary VM hỏng | Replica khác host/zone tăng availability | Một lỗi shared storage/credential vẫn có thể ảnh hưởng tất cả |
| Ứng dụng xóa key nhầm | Không đáng tin để lấy lại key sau khi đã replicate | Cần ảnh chụp trước khi xóa |
| Ghi đè giá trị sai | Replica thường sao chép giá trị sai | Cần phiên bản lịch sử và đối soát |
| TTL hết hạn | Replica cũng phải phản ánh expiration đúng semantics | Snapshot cũ có thể có bản trước hạn, nhưng TTL cần xem xét khi restore |
| Eviction vì thiếu RAM | Key được chọn thu hồi có thể bị xóa khỏi dataset replicas theo replication | Phải có backup/source of truth nếu dữ liệu cần giữ |
| Corruption logic | Có thể nhân bản trạng thái dữ liệu không hợp lệ | Cần bản có mốc và test integrity |
| Credential bị lộ | Các node cùng nhận lệnh hợp lệ nhưng độc hại | Kho backup tách identity và immutable retention |
| Xóa volume/bucket chung | Replicas ở cùng failure domain có thể cùng mất | Backup cần lưu ngoài miền lỗi |
| Entire region outage | Replica cùng region có thể cũng unreachable | Cross-region/cross-account backup theo RTO/RPO |
| Nâng cấp lỗi | Replica có thể đang dùng cùng version/cấu hình lỗi | Recovery artifact từ trước upgrade và test restore |

### 5.1. “Có replica khác region” có phải backup?

Chưa chắc. Cross-region replica giúp bảo vệ availability trước lỗi của một region, nhưng **vẫn sao chép DELETE hoặc ghi nhầm**. Nó không tự có lịch sử rollback hoặc retention. Cần bản backup có recovery point độc lập và quyền xóa riêng.

### 5.2. “Tắt replication để giữ dữ liệu cũ” là phương án nguy hiểm

Ngắt replica để giữ snapshot tạm tạo ra **bản dữ liệu tĩnh không được quản trị như backup**, dễ nhầm role, gặp full resync xóa/ghi lại dataset khi nối trở lại và ảnh hưởng HA. Không dùng `REPLICAOF NO ONE` hoặc chặn mạng replication như quy trình backup thông thường khi chưa có kế hoạch được duyệt.

## 6. Bản sao lưu độc lập cần độc lập với những gì?

Một backup file chỉ hữu ích khi có thể truy cập nó **sau sự cố mà nó được thiết kế để chống lại**.

Các chiều độc lập cần đánh giá:

1. **Failure domain vật lý:** khác disk/host, có thể khác availability zone/region.
2. **Tài khoản và quyền:** service có thể ghi Redis không nhất thiết xóa được backup.
3. **Thời gian:** có nhiều phiên bản theo mốc, không chỉ một tệp bị overwrite.
4. **Thao tác vận hành:** lỗi deploy/automation của Redis không tự xóa bản sao lưu.
5. **Network:** kho backup không cần mở Redis data port public.
6. **Khả năng khôi phục:** có quy trình, công cụ, Redis version và kiểm thử restore được.
7. **Tính toàn vẹn:** có hash/checksum, trạng thái copy thành công và bằng chứng chưa hỏng.

**Tách ra một thư mục khác cùng đĩa không phải độc lập khỏi lỗi đĩa**. Lưu sang bucket khác nhưng dùng cùng identity có quyền xóa mọi phiên bản cũng chưa bảo vệ tốt trước credential compromise.

### 6.1. Định nghĩa tối thiểu một backup artifact

Một bản lưu cần có metadata:

```text
backup_id
created_at_utc
redis_version
source_role_and_node
source_cluster_or_shard_identity
snapshot_start_and_completion
replication_offset_or_sync_state_if_available
file_names_and_sizes
checksums
encryption_and_storage_location
retention_until
restore_test_status
```

Không đưa passwords/ACL secrets trực tiếp vào manifest chia sẻ. Thông tin node/offset hữu ích nhưng **không thay thế** test khôi phục và đối chiếu nghiệp vụ.

## 7. Persistence không tự biến thành backup độc lập

Redis hỗ trợ hai cơ chế persistence chính thường gặp:

- **RDB:** tạo file snapshot thể hiện dataset tại một thời điểm.
- **AOF:** lưu dãy thay đổi dữ liệu để khôi phục trạng thái theo log và cơ chế rewrite.

Các cơ chế này giúp Redis **khởi động lại** sau khi process/host gặp lỗi trong phạm vi dữ liệu đã được persist. Nhưng nếu tệp vẫn nằm trên volume cùng ứng dụng, thao tác phá hủy volume hoặc quyền xóa dữ liệu vẫn ảnh hưởng cả Redis và persistence.

### 7.1. RDB lưu trạng thái, không phải mọi thay đổi trong quá khứ

`BGSAVE` tạo snapshot nền và trả lời khi việc tạo snapshot **đã được yêu cầu/bắt đầu**, chứ không phải khẳng định artifact đã hoàn tất. Khi snapshot hoàn thành, file RDB phản ánh dữ liệu theo mốc chụp của Redis process đó; những thay đổi sau mốc không nằm trong snapshot.

### 7.2. AOF không phải audit log bất biến

AOF ghi dữ liệu để dựng lại Redis dataset. Việc rewrite có thể biểu diễn **trạng thái hiện tại** thay vì giữ mọi lệnh cũ. Vì vậy AOF đang hoạt động không tự là lịch sử khôi phục tùy ý tới từng thời điểm như một transaction log retention độc lập.

### 7.3. Snapshot đã có vẫn có thể bị hỏng hoặc ghi đè

Nếu chỉ giữ `dump.rdb` trên một volume:

- Backup job chạy lần mới có thể thay phiên bản cũ.
- Operator xóa sai thư mục.
- Disk/volume bị mã hóa hoặc hỏng.
- Tệp không được kiểm tra tính toàn vẹn.

Đó là lý do **lưu bản sao ra nơi khác, có retention và restore drill**.

## 8. RDB snapshot: phương pháp phổ biến để tạo một điểm phục hồi

Một workflow thường gặp là chọn primary hoặc replica làm nguồn, chạy `BGSAVE`, đợi hoàn tất, kiểm chứng artifact và **copy file ra kho độc lập**.

```redis
BGSAVE
LASTSAVE
```

Các tín hiệu khi theo dõi:

```bash
redis-cli INFO persistence
redis-cli LASTSAVE
```

Trên bản Redis phù hợp, cần xem `rdb_bgsave_in_progress`, `rdb_last_bgsave_status`, `rdb_last_save_time` hoặc trường tương đương.

### 8.1. BGSAVE là công việc bất đồng bộ

`BGSAVE` trả thành công khi yêu cầu background save được chấp nhận, **không phải luôn khi file đã ghi và fsync xong**. Thực hiện copy quá sớm có thể lấy phiên bản `dump.rdb` cũ hoặc tệp chưa phải artifact mong muốn.

Vì vậy một backup job phải:

1. Ghi nhận mốc bắt đầu và source identity.
2. Kích hoạt `BGSAVE` nếu cần và được phép.
3. Poll tới khi background save kết thúc thành công.
4. Kiểm tra timestamp/size/path đúng artifact mới.
5. Copy theo cơ chế an toàn, tính checksum và xác nhận kho đích.

### 8.2. RDB có ảnh hưởng hiệu năng

Redis dùng fork/copy-on-write khi tạo background snapshot trong môi trường hỗ trợ. Trên node có dataset lớn hoặc write rate cao, quá trình có thể ảnh hưởng **CPU, disk I/O, RSS và latency**. Thực hiện trên replica có thể giảm tải ở primary, **nhưng vẫn tạo tải lên replica**, disk và mạng, và có thể làm replica lag.

### 8.3. Snapshot trên replica có thể cũ hơn primary

Nếu replica lag, RDB trên replica đại diện cho **trạng thái mà replica đã áp dụng**, không phải nhất thiết mọi write mà primary đã ACK tại cùng thời điểm.

Không dùng `BGSAVE` từ replica rồi tuyên bố “RPO = khoảng giữa hai lần backup, luôn không mất dữ liệu thêm vì có replication”. Phải xem cả replication lag và mốc thực tế của snapshot.

## 9. Sao lưu RDB trên replica: tại sao hợp lý và khi nào không?

**Lợi ích thường có:**

- Giảm một phần tải fork/snapshot I/O trên primary phục vụ traffic.
- Có thể copy file qua mạng quản trị/backup riêng.
- Đơn giản hóa kế hoạch lấy artifact từ một node đã được chọn.
- Giảm nguy cơ backup job dùng quyền ghi/admin rộng trên primary ứng dụng.

**Nhưng có rủi ro:**

1. Replica đang lag/full sync, snapshot không có các write mới.
2. Replica có disk/IO kém, `BGSAVE` thất bại hoặc gây lag.
3. Node bị promote trong failover hoặc đang resync giữa chừng.
4. Replica chung volume/host với primary nên không độc lập.
5. Backup copy vẫn nằm trong account mà attacker có thể xóa.
6. Thay đổi trong Redis version/format khiến restore sang bản khác cần test.

### 9.1. Điều kiện lựa chọn replica làm nguồn backup

- Replica có link khỏe và mức lag trong ngân sách recovery.
- Không đang full sync hoặc failover bất thường.
- Tài nguyên CPU/RAM/disk còn headroom để snapshot.
- Có thời điểm và metadata đủ xác định source.
- File sau chụp được copy **ra ngoài node** và xác minh.

**Một replica khỏe là nguồn tạo backup phù hợp; bản thân replica không phải backup.**

## 10. AOF: khác RDB ở cách khôi phục và cách backup

Trong Redis có AOF, những thay đổi được ghi vào log với cơ chế `appendfsync` và rewrite. Redis hiện đại có thể lưu AOF theo **nhiều phần** (base, incremental và manifest), thay vì chỉ một file append-only đơn giản.

| Thành phần | Chức năng |
| --- | --- |
| AOF base | Nền dữ liệu được tạo trong rewrite hoặc giai đoạn cấu hình tương ứng |
| AOF incremental | Các thay đổi mới kể từ base |
| AOF manifest | Liên kết/thứ tự các phần cần dùng để khôi phục |
| AOF fsync policy | Đánh đổi độ trễ ghi và durability khi crash |

### 10.1. Vì sao không sao chép một AOF file đang được ghi?

Copy giữa lúc rewrite hoặc ghi liên tục có thể lấy manifest ở thời điểm A và incremental file ở thời điểm B, làm bộ artifacts thiếu/không khớp. Với các bản Redis dùng multi-part AOF, chỉ lấy file `appendonly.aof` theo thói quen cũ **không nhất thiết đủ để restore**.

**Không** xem `cp /data/appendonly.aof ...` trên primary đang chạy là quy trình backup hoàn chỉnh không cần xét version/config.

### 10.2. Phương án an toàn hơn

- Dùng **RDB snapshot đã hoàn tất** và chuyển ra kho độc lập cho backup định kỳ.
- Nếu cần backup AOF, làm theo quy trình nhất quán được Redis version/managed provider hỗ trợ: snapshot filesystem phối hợp ứng dụng, quiesce hoặc export có kiểm soát tất cả manifest/base/incremental files.
- Xác minh artifact bằng restore trên Redis version mục tiêu; không chỉ dựa vào việc các file tồn tại.
- Không dùng `BGREWRITEAOF` như một “nút bấm tạo bản sao lưu độc lập”: rewrite là quá trình nội bộ của persistence.

### 10.3. AOF và RDB có thể cùng bật

Nhiều deployment dùng cả RDB và AOF để có tính chất phục hồi khác nhau. Không suy rằng bật cả hai là đã có **offsite immutable backup**. Vẫn cần chiến lược export/retention/restore riêng.

## 11. Thiết kế một quy trình backup có thể kiểm tra

```mermaid
flowchart TD
    S["Chọn source Redis node khỏe"] --> C{"Replica link/role/offset OK?"}
    C -->|"Không"| AB["Dừng và báo lỗi: không tạo bản thiếu độ tin cậy"]
    C -->|"Có"| BG["Yêu cầu BGSAVE trên node được chọn"]
    BG --> W["Đợi background save thành công"]
    W --> F{"RDB file mới và hợp lệ?"}
    F -->|"Không"| AB
    F -->|"Có"| CP["Copy artifact ra staging/kho độc lập"]
    CP --> CH["Checksum, manifest, encryption, retention"]
    CH --> ST["Kho backup: tách quyền/failure domain"]
    ST --> RS["Isolated restore drill"]
    RS --> QA{"Kiểm tra Redis và dữ liệu nghiệp vụ"}
    QA -->|"PASS"| OK["Đánh dấu backup recoverable"]
    QA -->|"FAIL"| AB
```

### 11.1. Ba loại trạng thái cần ghi riêng

```text
SNAPSHOT_CREATED       -> BGSAVE hoàn tất trên Redis nguồn
ARTIFACT_COPIED        -> Backup file đã tới kho độc lập, checksum khớp
RESTORE_VERIFIED       -> Đã restore/test thành công ở môi trường cô lập
```

Không tự suy `SNAPSHOT_CREATED` = `RESTORE_VERIFIED`. Một bản có checksum tốt vẫn có thể không phục hồi được trong môi trường mục tiêu do thiếu Redis version, module, ACL/config hoặc dữ liệu snapshot không đúng recovery point.

### 11.2. Không ghi đè một backup duy nhất

Một tên cố định như `redis-backup.rdb` bị overwrite mỗi giờ sẽ mất khả năng lựa chọn mốc trước khi lỗi được phát hiện. Hãy dùng backup IDs theo thời gian, versioning và chính sách retention có chủ đích.

### 11.3. Định nghĩa trạng thái job thất bại

Job phải báo FAILED nếu:

- Replica chưa sync đủ theo chính sách.
- `BGSAVE` báo lỗi hoặc quá thời gian.
- File snapshot không được sinh mới đúng dự kiến.
- Upload/copy chưa hoàn thành hoặc checksum không khớp.
- Artifact không được mã hóa/cấp quyền theo policy.
- Restore verification không đạt hoặc quá hạn chưa được thực hiện.

Một script cron “exit 0” không đồng nghĩa có backup hợp lệ.

## 12. Backup retention: cần giữ được trạng thái trước khi lỗi xảy ra

Giả sử phần mềm triển khai lỗi lúc 10:00, nhưng team chỉ phát hiện dữ liệu sai sau 5 ngày. Nếu retention chỉ giữ snapshot gần nhất trong 24 giờ, mọi bản còn lại có thể đều chứa **dữ liệu đã sai**.

**Retention phải xét detection delay**, không chỉ RPO của lỗi phần cứng.

| Chính sách | Có ích khi | Rủi ro |
| --- | --- | --- |
| Nhiều snapshot gần nhau | Muốn RPO ngắn | Tăng storage/chi phí upload |
| Daily backups nhiều ngày | Lỗi logic phát hiện chậm | RPO có thể dài trong ngày |
| Weekly/monthly retention | Khôi phục lịch sử lâu hơn | Restore xa có thể cần đối soát lớn |
| Cross-region/offsite copy | Region/host bị mất | Chi phí egress và restore time |
| Immutable/object lock | Credential/automation xóa nhầm hoặc tấn công | Cần thiết kế retention, quyền và thay đổi policy |
| Air-gapped hoặc account tách biệt | Giảm blast radius | Khó tự động restore hơn |

### 12.1. “3-2-1” là nguyên tắc định hướng, không phải công thức đủ

Có nhiều bản sao, nhiều loại lưu trữ và một bản ngoài site là gợi ý hữu ích, nhưng không thay thế **khả năng khôi phục đúng dữ liệu, kiểm soát quyền và test restore**. Hai bản trên cùng tài khoản có thể cùng bị xóa khi credential bị compromise.

### 12.2. Định nghĩa retention theo dữ liệu

Cache sản phẩm có nguồn DB dễ rebuild có thể không cần backup từng key; Redis Streams chứa event chưa xử lý lại cần retention và recovery thiết kế khác. Đừng sao lưu mọi namespace cùng tần suất/chi phí khi giá trị và rủi ro khác nhau.

## 13. Bảo vệ backup khỏi mất, sửa hoặc lộ

Backup là **bản sao dữ liệu có thể chứa PII, session, tokens, tên key nhạy cảm và nội dung nghiệp vụ**. Đường sao lưu là một trust boundary riêng:

1. Dùng TLS khi chuyển artifact qua mạng không tin cậy.
2. Mã hóa at-rest bằng hệ thống lưu trữ/KMS phù hợp.
3. Tách backup writer khỏi backup retention/deletion admin.
4. Áp dụng object versioning/immutability nếu khả thi.
5. Giới hạn danh sách principal có quyền đọc/restore.
6. Không đưa secrets, raw Redis URIs hoặc passwords vào manifest/logs.
7. Có audit truy cập và alert khi backup bị xóa/thay policy.
8. Chỉ phục hồi dữ liệu thật vào môi trường kiểm soát, không copy tùy tiện sang laptop.

### 13.1. TLS cho Redis không tự mã hóa dump.rdb

`tls-port` bảo vệ traffic đến Redis; nó không tự làm RDB/AOF/backup trên disk được mã hóa. Cần kiểm soát volume, backup bucket, secret management và KMS riêng.

### 13.2. Ransomware/credential compromise cần bản bất biến

Nếu attacker dùng credential có quyền xóa cả Redis dataset lẫn bucket backup, việc có nhiều snapshot trong cùng bucket không đủ. Tách quyền retention, immutable copies, cơ chế khôi phục khóa và account phù hợp để giảm phạm vi sự cố.

## 14. Phân biệt backup của dữ liệu với backup của cấu hình

Một file RDB có thể giúp nạp lại Redis keys nhưng **không thay thế toàn bộ infrastructure state**:

| Loại | Ví dụ phải bảo vệ | Vì sao cần |
| --- | --- | --- |
| Dữ liệu | RDB/AOF artifact | Khôi phục Redis keys và data structures |
| Redis config | `redis.conf`, `appendonly`, `maxmemory-policy` | Giữ đúng hành vi runtime |
| ACL/secrets | ACL file, users/credentials từ secret manager | Clients có thể xác thực lại sau restore |
| Sentinel config | Monitored names, quorum, endpoints | Discovery/HA sau recovery |
| Cluster topology | Slot/node mapping, cluster config theo quy trình | Reconstruct phân vùng và clients routing |
| Redis modules/functions | Module/version, function libraries và dependency files | Dataset/queries có thể cần đúng khả năng server |
| Java service config | Endpoint, TLS truststore, serializer, feature flags | Ứng dụng không đọc nhầm dữ liệu |
| Backup manifests | IDs, timestamps, checksum, node identity | Xác minh artifacts và chọn recovery point |

Không lưu nguyên secrets trong một RDB artifact chỉ vì “backup đầy đủ”: secrets cần kho và cơ chế khôi phục được bảo vệ độc lập. Cũng không tự copy file cấu hình runtime của Cluster rồi startup đồng loạt trên các node mới nếu nó chứa node identity/topology không phù hợp; khôi phục topology cần quy trình riêng.

## 15. Backup vẫn phải xét TTL và expiration

Redis RDB có thể chứa thông tin expiration của keys. Khi khôi phục vào một thời điểm **sau khi TTL tuyệt đối đã qua**, key đó có thể được xem là **đã hết hạn** và không xuất hiện trong dataset sau restore.

Ví dụ:

```redis
SET session:42 value EX 60
```

Nếu snapshot tạo lúc 12:00:10 khi key còn 50 giây và restore lúc 15:00, **không được kỳ vọng session sống thêm 50 giây từ lúc restore**. TTL không tự reset như dữ liệu cache vừa được tạo mới.

### 15.1. Vì sao phục hồi session cũ có thể nguy hiểm?

Nếu cố loại bỏ expiration để “khôi phục đủ session”, ta có thể hồi sinh phiên xác thực đã kết thúc hoặc marker idempotency đã vượt thời hạn. Cần hiểu nghiệp vụ và có chính sách **khôi phục/không khôi phục theo loại key**, không sửa TTL bừa.

### 15.2. Key không có TTL vẫn có thể biến mất do eviction

Với `allkeys-*`, Redis có thể evict key không TTL vì memory pressure, và replicas sẽ phản ánh dataset đã mất key. Backup là một lớp recovery; nhưng **không nên dựa vào backup để vá thiết kế dùng eviction sai cho inventory/session/Streams**.

## 16. Snapshot và tính nhất quán nghiệp vụ

RDB snapshot của **một Redis process** phản ánh trạng thái tại một mốc chụp theo semantics server. Tuy nhiên nghiệp vụ có thể chạy nhiều lệnh trên Redis, database SQL và Kafka/HTTP services.

Ví dụ:

```text
12:00:00  SQL order: PAID
12:00:01  Redis order:status = PROCESSING
12:00:02  RDB snapshot Redis
12:00:03  Kafka event ORDER_PAID
```

Restore Redis về 12:00:02 nhưng SQL/Kafka giữ trạng thái hiện tại có thể tạo **bất nhất cross-system**. Snapshot của Redis không tạo transaction nhất quán giữa Redis, SQL và broker.

### 16.1. Chọn nguồn sự thật

Nếu Redis chỉ là cache từ DB, sau restore có thể nên **invalidate và rebuild** thay vì phục hồi cache cũ gây stale dữ liệu. Nếu Redis giữ state không thể rebuild, cần giao thức backup/restore và event reconciliation mạnh hơn.

### 16.2. Mục tiêu là trạng thái có thể phục vụ đúng

Một restore trả `PONG`, có số lượng key đúng nhưng business invariants sai vẫn là **restore không đạt**. Test nên kiểm tra mẫu record, idempotency keys, Streams/consumer groups, TTL, dữ liệu SQL liên quan và serialization Java.

## 17. Redis Cluster: không có một dump.rdb cho toàn bộ cụm

Redis Cluster phân chia keys vào **16.384 hash slots**, các primary giữ những nhóm slots khác nhau. `BGSAVE` trên một primary chỉ tạo snapshot dataset của **node đó**, không chứa toàn bộ Cluster.

```mermaid
flowchart TD
    APP["Java Cluster-aware app"] --> A["Primary A: slots nhóm A"]
    APP --> B["Primary B: slots nhóm B"]
    APP --> C["Primary C: slots nhóm C"]
    A --> RA["Replica A"]
    B --> RB["Replica B"]
    C --> RC["Replica C"]
    RA --> BA["RDB backup A"]
    RB --> BB["RDB backup B"]
    RC --> BC["RDB backup C"]
    BA --> M["Manifest: slots, node, timestamp, checksum"]
    BB --> M
    BC --> M
    M --> O["Kho độc lập + restore test Cluster"]
```

### 17.1. Phải backup tất cả primary shard datasets

Nếu Cluster có ba primary, tạo RDB trên một replica của primary A **chỉ lấy dữ liệu shard A**. Không dùng ảnh chụp đó để tuyên bố “đã backup Redis Cluster”.

### 17.2. Consistency giữa các shards không có sẵn

Snapshot A lúc 12:00:00, B lúc 12:00:07, C lúc 12:00:15 **không phải một global point-in-time atomic**. Nếu workflow thay đổi state ở nhiều shards, restore có thể thấy một phần operation.

Cần phương án phù hợp:

- Chụp trong maintenance/quiesce window khi nghiệp vụ cho phép.
- Dùng application checkpoint/operation log để tái đồng bộ sau restore.
- Thiết kế idempotency/saga và reconciliation cho multi-slot workflows.
- Ghi timestamp/offset/slot inventory vào manifest để biết phạm vi.

Không tự giả định ba lệnh `BGSAVE` đồng thời tạo distributed transaction nhất quán.

### 17.3. Resharding làm backup phức tạp hơn

Khi slots đang migrate giữa primaries, một key có thể chuyển shard trong lúc nhiều snapshots diễn ra. Không dựa vào danh sách nodes cũ rồi bỏ sót hoặc nhân đôi dữ liệu; kiểm tra topology/slot coverage trước, trong và sau backup theo quy trình.

### 17.4. Restore Cluster không chỉ là copy RDB

Phải xây lại một topology hợp lệ, restore data theo cách không làm hỏng ownership/slot mapping, kiểm tra modules/functions, TLS/ACL, replication và cách client chuyển hướng `MOVED`/`ASK`. Một số bản snapshot từ nhiều shards có thể cần restore vào staging rồi dùng công cụ migration đã kiểm chứng, không copy tùy tiện mọi `dump.rdb` vào tất cả nodes.

## 18. Sentinel: failover nhanh không có nghĩa có điểm phục hồi quá khứ

Redis Sentinel quan sát primary/replicas và có thể tổ chức failover trong một mô hình HA được cấu hình đúng. Sau khi primary gặp sự cố, một replica đủ điều kiện được promote. Java Sentinel-aware client phải tìm primary mới và reconnect.

```mermaid
sequenceDiagram
    participant J as Java
    participant S as Sentinel
    participant P as Primary cũ
    participant R as Replica mới
    participant B as Backup độc lập
    Note over P,R: Trước sự cố, replication cập nhật liên tục
    P--xJ: Primary cũ không còn phục vụ
    S->>R: Điều phối promote theo quy trình Sentinel
    R-->>S: Thành primary
    J->>S: Hỏi địa chỉ primary mới
    S-->>J: Địa chỉ node R
    J->>R: Kết nối và tiếp tục phục vụ
    Note over B: Bản sao lưu ở mốc trước vẫn độc lập
```

Failover có ích nếu mục tiêu là **giảm downtime khi node mất**. Nhưng nếu người vận hành chạy nhầm `DEL key` trước khi primary lỗi và replicas đã nhận lệnh xóa, Sentinel sẽ promote một node **cũng thiếu key**.

### 18.1. Các đại lượng phải quan sát riêng

- Thời điểm primary ngừng phục vụ.
- Thời gian Sentinel xác định lỗi và promote.
- Thời gian Java client reconnect và requests thành công trở lại.
- Replication offset/lag trước failover.
- Những writes có reply không chắc chắn/không có trong primary mới.
- Backup checkpoint gần nhất có thể restore.

Không cộng các số “quorum OK”, “ROLE=master” và “PING=PONG” để kết luận dữ liệu đã khôi phục đúng. Readiness nghiệp vụ cần test theo key/operation cụ thể.

### 18.2. Không biến replica cũ thành backup bằng cách dừng failover

Ngắt link hoặc chạy `REPLICAOF NO ONE` để cố giữ trạng thái trước sự cố có thể phá vỡ topology, tăng khả năng split brain và làm Redis tự resync đè dataset khi nối lại. Giữ version lịch sử phải là **quy trình backup riêng**, không phải tác động tùy hứng vào cơ chế HA.

## 19. Nâng cấp Redis: tại sao backup độc lập là điều kiện bắt đầu?

Nâng cấp không chỉ là thay binary. Một lần upgrade có thể đi kèm:

- Định dạng RDB/AOF hoặc hành vi persistence thay đổi giữa versions.
- Modules/functions không tương thích.
- Redis ACL/TLS/client protocol behavior thay đổi.
- Rolling restart làm replicas resync và tạm mất HA redundancy.
- Cluster reshard/topology metadata thay đổi.
- Java Lettuce/Jedis thay version, serialization hoặc cách reconnect khác.
- Migration nhầm namespace/TTL, tạo dữ liệu không còn hợp với ứng dụng cũ.

**Replica chạy cùng dataset và nhận mọi thay đổi của version mới không phải một rollback point ổn định**. Nếu upgrade tạo dữ liệu sai rồi đã replicate, cả primary và replicas có thể cùng chứa kết quả sai.

### 19.1. Trước khi upgrade

1. Xác định target Redis version, support matrix và thay đổi breaking changes.
2. Ghi lại topology/role, config, ACL, modules, functions và kích thước dataset.
3. Chọn backup checkpoint **trước thay đổi** và đưa vào kho độc lập.
4. Kiểm tra checksum, backup retention và **khả năng restore bằng bản Redis dự kiến**.
5. Kiểm tra Java client compatibility và đặc tính reconnect/serialization.
6. Kiểm tra HA/replication/Cluster quorum và capacity cho rolling upgrade.
7. Lập cutover/rollback/incident runbook với điểm quyết định rõ ràng.

### 19.2. Sau upgrade

Đừng chỉ `PING`. Kiểm tra:

- Tính đầy đủ key types, mẫu key/value và TTL.
- Redis Streams/group pending state nếu có.
- Lua/Functions và Redis modules cần cho ứng dụng.
- ACL/TLS, Sentinel discovery, Cluster slot coverage.
- Java reads/writes, serialization và tỷ lệ lỗi/reconnect.
- Replication lag, persistence trạng thái tốt, latency p95/p99.
- Backup job **vẫn chạy và restore được** trên phiên bản mới.

### 19.3. Rollback binary không mặc nhiên rollback dữ liệu

Version cũ có thể không đọc được RDB/AOF đã được version mới ghi hoặc có modules/data schema mới. Đừng tin “có replica cũ nên chỉ cần chạy binary cũ lại”; phải **kiểm tra downgrade compatibility** hoặc có kế hoạch dựng lại từ backup trước upgrade trên môi trường phiên bản thích hợp.

## 20. So sánh các mô hình theo tình huống

| Hệ thống | High availability | Khôi phục xóa nhầm | Khôi phục mất toàn vùng | Ghi chú |
| --- | --- | --- | --- | --- |
| Một Redis, không persistence | Thấp | Không từ Redis | Không | Hợp với cache có thể rebuild |
| Một Redis với RDB cùng disk | Thấp | Có thể từ RDB cũ nếu còn | Không nếu cùng disk/region mất | Chưa độc lập |
| Primary + replica cùng host | Hạn chế | Không đáng tin | Không | Chung failure domain |
| Primary + replica khác zone | Tốt hơn cho node/AZ failures | Không đáng tin | Tùy vùng | Dữ liệu sai vẫn replicate |
| Primary + 2 replicas + Sentinel | Có auto failover nếu cấu hình/điều kiện đúng | Không đáng tin | Tùy placement | HA không thay retention |
| Redis Cluster với replicas | Chịu một số node failures; scale-out | Không đáng tin | Tùy placement | Backup tất cả shards |
| Redis + snapshot offsite định kỳ | Tùy replication | Có, nếu có mốc cũ tốt | Có thể, nếu kho còn và restore được | RPO/RTO theo lịch và quy trình |
| HA + offsite immutable versions + restore drills | Tốt hơn cho nhiều loại sự cố | Có đường recovery đáng tin hơn | Tốt hơn nếu đã thiết kế/kiểm thử | Vẫn không bảo đảm RPO/RTO bằng 0 |

Từ “tốt hơn” ở đây là đánh giá kiến trúc, **không phải SLA cam kết**. Kết quả thực tế phụ thuộc topology, failure domains, permissions, recovery automation, hạ tầng và phép thử.

## 21. Chọn thứ gì phải backup theo loại dữ liệu Redis

Redis thường chứa dữ liệu với giá trị khôi phục rất khác nhau.

| Dữ liệu | Đặc tính | Hướng recovery |
| --- | --- | --- |
| Product catalog cache | Có thể rebuild từ DB | Rebuild/invalidate, không nhất thiết backup cache |
| Search result cache | Có thể tính lại nhưng tốn chi phí | TTL/eviction và capacity, cân nhắc warm-start |
| Session đăng nhập | Có TTL, liên quan bảo mật | Thường ưu tiên expire/login lại có kiểm soát thay vì hồi sinh session cũ |
| Rate limit counter | Mất key có thể làm reset hạn mức | Thiết kế fail-safe, không chỉ dựa vào backup cũ |
| Idempotency marker | Cần tồn tại đủ thời gian để chống duplicate | Nguồn durable/operation log, retention và đối soát |
| Inventory balance | Trạng thái nghiệp vụ | Transaction/source of truth và backup/reconciliation chặt |
| Redis Streams | Event backlog, pending/group state | Kiểm tra trimming/PEL, retention và external event source |
| Leader lock | Có TTL/fencing semantics | Không phục hồi lock cũ mù; thiết kế tái bầu an toàn |

### 21.1. Một backup có thể làm xấu trạng thái hiện tại

Khôi phục nguyên Redis instance từ RDB cũ để lấy lại **một key cache** có thể đồng thời:

- Xóa hàng nghìn thay đổi hợp lệ khác.
- Khôi phục danh sách jobs chưa ACK và gây xử lý lại.
- Đưa inventory về số lượng cũ.
- Làm session/marker bị mất hoặc expired theo thời điểm.

Không restore toàn bộ production chỉ vì một key sai trước khi xác định **blast radius và nguồn dữ liệu đúng**.

### 21.2. Cần kế hoạch selective recovery

Có thể dựng backup lên Redis **cô lập**, trích đúng key/value cần thiết, kiểm tra ACL/tenant/TTL rồi áp dụng lại với API được kiểm soát; hoặc rebuild từ DB. Chọn kỹ thuật theo data type và invariants, không copy bytes vào production mà không xác minh.

## 22. Java client và ý nghĩa “không nhận reply”

Sau backup/restore hoặc failover, ứng dụng Java có thể gặp:

```text
GET -> timeout
INCR -> không nhận reply
XADD -> reconnect giữa chừng
SET -> READONLY (đang gửi tới replica)
MGET -> MOVED / ASK khi Cluster topology đổi
```

Các trường hợp trên khác nhau về **kết quả đã xảy ra**.

### 22.1. Phân loại kết quả ghi

| Quan sát | Diễn giải |
| --- | --- |
| Redis trả OK/giá trị thành công | Command được Redis xử lý theo reply; durability vẫn tùy cơ chế |
| Redis trả lỗi rõ ràng do permission/validation | Ghi nhận command error theo semantics cụ thể |
| Client không nhận reply sau khi gửi | **UNKNOWN outcome**; command có thể đã chạy |
| Replica báo READONLY khi ghi | Client đang ở node/role không nhận write theo trạng thái hiện tại |
| Cluster trả MOVED/ASK | Client phải route/refresh topology đúng cách |

**Không retry vô hạn `INCR`, `LPUSH`, `XADD` hoặc chuyển tiền khi outcome UNKNOWN**. Cần request ID/idempotency hoặc nguồn giao dịch để đối chiếu trước khi quyết định phát lại.

### 22.2. Recovery point ảnh hưởng Java cache behavior

Nếu restore một dataset cũ, Java clients có thể đang giữ L1 cache/client-side caching metadata mới hơn. Cần xem xét flush/invalidation/tracking và reconnect để tránh trả giá trị cũ hoặc hiểu nhầm key đã tồn tại. Một service có Redis reconnect nhưng DB schema và serializer mới không khớp bản RDB cũ cũng có thể gây lỗi.

### 22.3. Java library và upgrade

Lettuce/Jedis/Spring Data Redis phải được kiểm thử với Redis target version, TLS, ACL, Sentinel/Cluster. Nâng cấp server không tự nâng cấp Java client; rollback server cũng không tự quay Java version/config về trước.

## 23. Lab: dựng Redis primary và replica tách biệt

Phần này dành cho **máy thử nghiệm riêng** với Docker và Redis CLI, không chạy thay đổi topology hoặc xóa key trên production. Lệnh chỉ là tài liệu để người học thực hành, **không tạo file bổ sung trong workspace biên soạn bài này**.

### 23.1. Tạo Docker network riêng

```bash
docker network create redis-backup-002-lab
```

### 23.2. Chạy primary và replica

```bash
docker run -d --name redis-backup-002-primary \
  --network redis-backup-002-lab \
  -p 127.0.0.1:16381:6379 \
  redis:7.4 redis-server \
    --save "" --appendonly no

docker run -d --name redis-backup-002-replica \
  --network redis-backup-002-lab \
  -p 127.0.0.1:16382:6379 \
  redis:7.4 redis-server \
    --replicaof redis-backup-002-primary 6379 \
    --save "" --appendonly no
```

Image `redis:7.4` chỉ là ví dụ Redis 7.x cho lab, không phải khẳng định phiên bản mới nhất. Lab cố ý **tắt snapshot tự động và AOF** để dễ quan sát manual `BGSAVE`; không phù hợp với production cần durability.

### 23.3. Kiểm tra replication link

```bash
redis-cli -p 16381 PING
redis-cli -p 16382 PING
redis-cli -p 16381 ROLE
redis-cli -p 16382 ROLE
redis-cli -p 16382 INFO replication
```

Đợi replica kết nối và hoàn tất đồng bộ đầu tiên; kiểm tra trạng thái link trước khi tiếp tục. Nếu các cổng 16381/16382 đã dùng, chọn cổng host khác và cập nhật nhất quán trong toàn lab.

### 23.4. Tạo dữ liệu mẫu

```bash
redis-cli -p 16381 SET lab:backup:002:order42 PAID
redis-cli -p 16381 HSET lab:backup:002:cart42 item_count 3 total 170000
redis-cli -p 16381 XADD lab:backup:002:events '*' type PAID orderId 42

redis-cli -p 16382 GET lab:backup:002:order42
redis-cli -p 16382 HGETALL lab:backup:002:cart42
redis-cli -p 16382 XLEN lab:backup:002:events
```

Replicas sẽ dần áp dụng writes; nếu đọc ngay sau ghi thấy thiếu dữ liệu thì phải phân biệt **replication lag** với sai cấu hình. Chờ/tìm trạng thái đồng bộ trước khi tạo snapshot.

## 24. Lab: tạo một RDB snapshot trên replica

Trong Redis lab đã sẵn sàng:

```bash
redis-cli -p 16382 BGSAVE
redis-cli -p 16382 INFO persistence
redis-cli -p 16382 LASTSAVE
```

`BGSAVE` có thể chỉ trả thông báo đã bắt đầu. Tiếp tục truy vấn `INFO persistence` cho tới khi:

1. `rdb_bgsave_in_progress` trở về `0`.
2. `rdb_last_bgsave_status` báo `ok` (ở phiên bản cung cấp field).
3. `rdb_last_save_time`/`LASTSAVE` phù hợp với lần chụp mới.
4. Không có lỗi disk/permissions/OOM trong Redis logs.

### 24.1. Không copy ngay sau câu “Background saving started”

Một lệnh `BGSAVE` thành công về mặt **khởi động job** có thể chưa tạo xong RDB. Copy trước khi hoàn tất có nguy cơ lấy bản cũ, dù file `dump.rdb` đã tồn tại từ lần trước.

### 24.2. Copy artifact ra ngoài container

Sau khi xác minh snapshot mới đã hoàn tất:

```bash
docker cp redis-backup-002-replica:/data/dump.rdb \
  ./redis-backup-002.rdb
```

Trong Redis official Docker image với cấu hình lab trên, `/data/dump.rdb` là vị trí dự kiến. Nếu `dir`/`dbfilename` được đổi, phải kiểm tra cấu hình thay vì suy đường dẫn.

**File trên host của cùng máy Docker chỉ là bước học cách tạo artifact ngoài Redis container; nó chưa phải offsite/independent backup trước thảm họa host.** Production cần upload ra kho bảo vệ riêng, mã hóa, phân quyền và retention.

### 24.3. Kiểm tra file và checksum

Trên máy lab có `sha256sum`:

```bash
ls -lh ./redis-backup-002.rdb
sha256sum ./redis-backup-002.rdb
```

Nếu hệ điều hành dùng công cụ hash khác, dùng một phương pháp checksum tương đương. Ghi checksum vào manifest và xác minh lại sau upload/download. Hash khớp giúp phát hiện artifact bị thay đổi **sau khi tính hash**, nhưng không chứng minh source dataset đúng hoặc restore thành công.

## 25. Lab: DEL nhân bản, backup vẫn giữ giá trị cũ

Sau khi `BGSAVE` và `docker cp` hoàn tất, chạy trên **primary lab**:

```bash
redis-cli -p 16381 DEL lab:backup:002:order42
redis-cli -p 16381 GET lab:backup:002:order42
redis-cli -p 16382 GET lab:backup:002:order42
```

Kết quả kỳ vọng sau khi replica bắt kịp:

```text
Primary:  key lab:backup:002:order42 không tồn tại
Replica:  key lab:backup:002:order42 không tồn tại
Snapshot: artifact cũ vẫn ghi lại trạng thái trước DEL
```

**Điểm học quan trọng:** hai Redis nodes hoạt động khỏe, nhưng **cả hai đều không có key** vì replication đã làm đúng nhiệm vụ. Nếu chỉ có primary + replica, không có bản RDB đã được copy riêng, người học có thể không còn cách lấy lại giá trị `PAID` từ Redis.

### 25.1. Điều gì xảy ra nếu DEL trước lúc chụp?

Nếu `DEL` đã được replica áp dụng **trước** mốc RDB snapshot, backup mới cũng có thể **không có key**. Vì vậy một chính sách chỉ giữ bản mới nhất có thể vô tình thay thế bản tốt bằng bản sau sự cố. Cần retention nhiều mốc.

### 25.2. Không suy một snapshot trên replica chứa mọi write primary vừa ACK

Trước snapshot phải kiểm tra link/offset. Trong lab ít tải, replica thường theo kịp nhanh; production có network lag và throughput lớn, nên snapshot có thể thiếu một phần thay đổi hợp lệ.

## 26. Lab: khôi phục RDB vào Redis cô lập

Để chứng minh backup có thể phục hồi key, tạo **một container hoàn toàn khác** và nạp file RDB đã copy. Không restore đè primary/replica đang chạy.

### 26.1. Tạo container restore nhưng chưa start

```bash
docker create --name redis-backup-002-restore \
  --network none \
  redis:7.4 redis-server \
    --bind 127.0.0.1 --save "" --appendonly no
```

Container không publish port và dùng `--network none` để tách kết nối. Redis chỉ nghe loopback trong namespace của container.

### 26.2. Đưa snapshot vào data directory rồi khởi động

```bash
docker cp ./redis-backup-002.rdb \
  redis-backup-002-restore:/data/dump.rdb

docker start redis-backup-002-restore
```

Redis startup sẽ đọc RDB theo `dir`/`dbfilename` của cấu hình; trong lab dùng location mặc định. Nếu log báo file không đọc được, kiểm tra permissions/version/cấu hình; **không** đổi sang production để thử lại.

### 26.3. Xác minh dữ liệu phục hồi

```bash
docker exec redis-backup-002-restore redis-cli PING
docker exec redis-backup-002-restore \
  redis-cli GET lab:backup:002:order42
docker exec redis-backup-002-restore \
  redis-cli HGETALL lab:backup:002:cart42
docker exec redis-backup-002-restore \
  redis-cli XLEN lab:backup:002:events
```

Kỳ vọng:

```text
GET order42     -> "PAID" từ snapshot trước DEL
HGETALL cart42  -> các fields đã có lúc chụp
XLEN events     -> các entries đã có lúc chụp
```

Điều này chứng minh khác biệt:

| Nguồn | Trạng thái sau DEL ở primary |
| --- | --- |
| Primary lab | Mất key |
| Replica lab | Mất key sau khi đồng bộ |
| Redis restore từ RDB cũ | Có thể vẫn giữ key `PAID` |

### 26.4. Khi nào lab không khôi phục được key?

- Snapshot đã tạo sau lệnh `DEL`.
- Replica chưa nhận `SET` ban đầu trước khi chụp.
- Artifact được copy khi `BGSAVE` chưa hoàn tất.
- Redis đọc nhầm RDB file/path hoặc có AOF khác được ưu tiên trong config.
- File bị lỗi/không tương thích.
- Key có TTL và đã expire khi restore.

Vì vậy **phép thử phục hồi dữ liệu cụ thể** quan trọng hơn việc chỉ thấy Redis startup thành công.

### 26.5. Dọn đúng tài nguyên lab

```bash
docker stop redis-backup-002-restore \
  redis-backup-002-replica \
  redis-backup-002-primary

docker rm redis-backup-002-restore \
  redis-backup-002-replica \
  redis-backup-002-primary

docker network rm redis-backup-002-lab
```

Giữ hoặc xóa file `redis-backup-002.rdb` theo nhu cầu học và quyền trên máy lab. Nếu chứa dữ liệu thật, phải áp dụng chính sách lưu giữ/xóa an toàn; ở đây chỉ dùng dữ liệu giả. Không chạy `FLUSHALL` trên Redis dùng chung để dọn môi trường.

## 27. Kiểm tra bản backup: checksum chưa đủ

Một quy trình kiểm định tốt có nhiều lớp:

### 27.1. Lớp tệp

- Artifact có tồn tại và dung lượng khác 0?
- Filename/backup ID/manifest có khớp?
- Checksum có khớp bản đã ghi sau copy?
- Quyền truy cập/encryption/retention có đúng?
- Khi download từ object storage, hash có còn trùng?

### 27.2. Lớp định dạng

Redis đi kèm công cụ kiểm tra RDB (như `redis-check-rdb` ở môi trường/phiên bản phù hợp). Ví dụ trên **máy lab** nếu công cụ sẵn có:

```bash
redis-check-rdb ./redis-backup-002.rdb
```

Nếu công cụ không được cài, dùng Redis version tương thích trong container kiểm tra và **khởi động restore riêng**. RDB checksum/format hợp lệ vẫn có thể thiếu key nghiệp vụ hoặc được tạo từ replica quá lag.

### 27.3. Lớp Redis dataset

Đối chiếu:

- Redis startup không báo lỗi nghiêm trọng.
- Các key types/representative keys có đúng?
- TTL còn hợp lệ với thời gian hiện tại?
- Hash/Set/Sorted Set/Stream entries và consumer groups có trạng thái đúng?
- Với Cluster, các shards/slot coverage có đầy đủ?

### 27.4. Lớp nghiệp vụ

Chạy các checks chọn lọc từ Java/application trong môi trường cô lập:

- Có thể đọc giá trị và deserialize đúng schema?
- Đơn hàng/counter/marker có khớp nguồn sự thật?
- Consumer Streams có thể recover pending đúng không?
- Các events sau recovery point có kế hoạch replay/đối soát?
- SLO của quá trình restore có đáp ứng RTO đã đặt?

**Chỉ khi những lớp phù hợp đều PASS mới nên báo artifact “recoverable” theo mục tiêu đã định.**

## 28. Những sự cố cần runbook khác nhau

| Sự cố | Giải pháp ưu tiên | Có cần phục hồi backup không? |
| --- | --- | --- |
| Primary chết, replicas khỏe | HA failover qua Sentinel/Cluster | Có thể không, nếu dữ liệu chấp nhận failover RPO |
| Replica chết | Recreate/resync replica, kiểm tra HA redundancy | Không nhất thiết |
| Ứng dụng xóa nhầm một key cache | Rebuild từ DB/source of truth | Thường không |
| Xóa nhầm state không thể rebuild | Cô lập lỗi, chọn recovery point, selective recovery | Thường có |
| Cả Redis volume mất | Dựng service + restore backup độc lập | Có |
| Region outage | DR hạ tầng + offsite backup hoặc HA region khác | Tùy mục tiêu |
| Redis Cluster mất một shard dataset | Phân tích replica/slot recovery; restore shard đúng topology | Có thể |
| Nâng cấp lỗi trước khi mở traffic | Rollback theo kế hoạch và backup trước upgrade | Có thể |
| Nâng cấp ghi sai schema nhiều giờ | Quarantine, restore checkpoint và reconcile | Có thể, thường phức tạp |
| Credential bị lộ | Cô lập/rotate, điều tra ảnh hưởng và integrity | Backup có thể cần nếu data bị sửa |

Không có runbook duy nhất “restore cả Redis” đúng cho mọi sự cố. **Khôi phục dư phạm vi có thể phá hủy dữ liệu hợp lệ mới hơn.**

## 29. Runbook: ứng dụng xóa hoặc ghi nhầm dữ liệu

**Triệu chứng:** một deploy/worker/operator làm mất giá trị, và replicas đã theo trạng thái sai.

1. **Ngăn lỗi tiếp diễn:** ngắt hoặc rollback nguồn ghi sai theo quy trình, hạn chế quyền nếu có dấu hiệu abuse.
2. **Bảo toàn bằng chứng:** thời điểm, service version, affected keys/shards, logs/traces/operation IDs.
3. **Phân loại dữ liệu:** cache rebuild được hay state quan trọng?
4. **Xác định “good point”:** lúc nào dữ liệu còn đúng; kiểm tra backup manifests/retention.
5. **Không tự promote replica để sửa dữ liệu:** kiểm tra đã replicate thao tác sai hay chưa.
6. **Restore vào môi trường cô lập:** không overwrite production trước khi biết phạm vi.
7. **Đối soát trạng thái:** SQL/Streams/operation log và key values/TTL tại thời điểm hiện tại.
8. **Chọn selective restore/rebuild hoặc full restore:** phải được business owner và operator phê duyệt theo quy trình.
9. **Áp dụng có kiểm soát:** canary, snapshots trước can thiệp, idempotency và khả năng rollback.
10. **Xác minh sau khôi phục:** data invariants, API Java, p95/p99, consumer recovery, alerts.

### 29.1. Vì sao backup mới nhất có thể là bản xấu?

Nếu dữ liệu bị ghi sai lúc 09:00 nhưng cron tiếp tục sao lưu mỗi giờ, backup 10:00 và 11:00 cũng có thể chứa dữ liệu sai. Cần tìm **snapshot trước sự cố**, không lấy bản mới nhất mà không đánh giá.

### 29.2. Không sửa thẳng từ RDB bằng công cụ chưa được kiểm chứng

RDB là định dạng Redis, không phải file CSV để biên tập từng record bằng text editor. Cách thường an toàn hơn là restore vào Redis riêng, truy xuất đúng key với Redis commands/API được phép, xác minh và import qua workflow kiểm soát.

## 30. Runbook: mất toàn bộ Redis node hoặc volume

1. Xác định **node failure hay dataset loss**, và chính xác failure domain.
2. Nếu replica khỏe và còn đủ tính nhất quán, ưu tiên HA failover theo quy trình.
3. Nếu không còn bản dữ liệu hợp lệ, cô lập hạ tầng lỗi và xác định backup point tốt nhất.
4. Dựng Redis version, module/config và ACL/TLS tương thích trong network private.
5. Download artifact từ kho độc lập, kiểm tra checksum và restore vào môi trường được phép.
6. Với Cluster, lập inventory shards/slots và phương pháp tái tạo topology.
7. Kiểm tra dữ liệu/TTL/Stream/Java serializer, replication và observability.
8. Đối soát writes giữa backup point và sự cố từ nguồn bên ngoài nếu có.
9. Cutover Java clients theo cơ chế Sentinel/Cluster/service discovery; theo dõi unknown writes/retries.
10. Tái thiết lập backups/retention và tạo restore proof sau khi dịch vụ ổn định.

**Không dùng tệp RDB từ một primary shard để khôi phục nguyên Cluster**. Cũng không khởi động hai Redis processes trên cùng data directory khi chưa hiểu lock/persistence ownership.

## 31. Runbook: backup job báo SUCCESS nhưng không restore được

Một số nguyên nhân phổ biến:

| Triệu chứng | Hướng điều tra |
| --- | --- |
| File chỉ vài byte hoặc bằng 0 | Job copy nhầm path/đã bị truncate |
| BGSAVE được chấp nhận nhưng không có snapshot mới | Poll status, disk space, fork errors, permissions |
| Checksum đổi sau upload | Copy/upload incomplete hoặc artifact đã bị thay |
| Restore không nạp RDB | Sai `dir`/`dbfilename`, AOF config, permissions, file/version |
| Redis startup nhưng thiếu key | Snapshot cũ, replica lag, key TTL hết hạn, sai shard |
| Redis load nhưng Java deserialize lỗi | Serializer/schema/version chưa tương thích |
| Cluster slots thiếu hoặc trùng | Không backup/restore đủ shards hoặc sai topology |
| Backup encrypted nhưng không giải mã được | KMS key/role đã thay hoặc mất |
| Backup tồn tại nhưng quá hạn retention | Restore không còn recovery point trước sự cố |

### 31.1. Quy tắc cảnh báo

Không chỉ cảnh báo “cron failed”. Cảnh báo khi **không có backup được kiểm chứng và phục hồi được trong RPO window**, khi restore drills quá hạn, khi không xác minh được checksum hoặc khi kho backup/secret/KMS không truy cập được theo runbook.

### 31.2. Không thay snapshot cũ bằng một lần copy chưa kiểm tra

Để tránh mất bản tốt cuối cùng, backup workflow nên ghi vào **artifact ID mới**, verify, sau đó mới cập nhật danh mục “latest verified”. Không overwrite ngay bản đang hoạt động tốt khi một job chưa hoàn thành.

## 32. Monitoring và cảnh báo cho replication lẫn backups

Mỗi cơ chế cần metric riêng:

| Nhóm | Metric/signal | Câu hỏi |
| --- | --- | --- |
| Replication | `master_link_status`, offsets, lag | Replica theo kịp primary không? |
| Replication | `master_sync_in_progress`, full resync rate | Replica có sẵn sàng failover không? |
| Persistence | `rdb_bgsave_in_progress` | Snapshot job còn đang chạy? |
| Persistence | `rdb_last_bgsave_status`, `rdb_last_save_time` | Snapshot cuối có hoàn tất thành công? |
| AOF | `aof_enabled`, rewrite/fsync counters nếu có | Persistence có đang hoạt động tốt? |
| Resources | Disk free, RSS, CPU, fork/COW | Backup có gây tải hoặc sắp lỗi? |
| Artifact | Last copied timestamp/bytes/checksum | Có bản ngoài node mới và nguyên vẹn? |
| Retention | Oldest/newest recoverable backup, version count | Có bản tốt trước lỗi phát hiện chậm? |
| Security | Kho backup access/immutability/KMS alerts | Ai có thể sửa/xóa/giải mã bản lưu? |
| Restore | Last restore drill time, pass/fail, RTO | Có thể thực sự khôi phục không? |
| Application | Retry/unknown outcome, API/consumer readiness | Dịch vụ có phục vụ đúng sau restore? |

### 32.1. Không lấy “replication lag thấp” làm chứng nhận backup

Một dashboard có `master_link_status=up` và offset gần bằng primary có thể cho biết HA khá tốt. Nhưng nó **không nói** backup cuối đã được copy, checksum khớp, retention đáp ứng hoặc Redis restore được.

### 32.2. INFO chỉ là ảnh chụp Redis, không phải manifest backup

`INFO persistence` báo tình trạng RDB/AOF trên node được hỏi; nó không tự biết object storage, KMS key hoặc bản snapshot đã copy khỏi node có tồn tại hay không. Cần metric từ **backup orchestrator và kho lưu trữ**.

### 32.3. Timestamp cần chuẩn UTC

Để tránh lỗi timezone/DST giữa Java, Redis node và object storage, ghi mốc backup/restore dưới dạng UTC có offset/timestamp rõ ràng. Cũng cần lưu **thời điểm dữ liệu được chụp** chứ không chỉ upload hoàn tất.

## 33. Kiến trúc tham khảo theo mức quan trọng

| Tình huống | Replication/HA | Backup | Hướng khuyến nghị |
| --- | --- | --- | --- |
| Cache có source DB, rebuild rẻ | Tùy SLO | Không nhất thiết backup cache | Ưu tiên TTL, performance và rebuild runbook |
| Cache đắt để warm hoặc khối lượng lớn | Có thể | Snapshot để warm-start | Đảm bảo cache cũ không gây sai dữ liệu |
| Session | Có thể dùng replicas | Phụ thuộc yêu cầu bảo mật | Không phục hồi session cũ một cách mù quáng |
| Rate limit/idempotency | Phải có mô hình correctness rõ | Có thể cần nguồn durable ngoài Redis | Thiết kế fail-safe và retention chặt |
| Redis Streams nghiệp vụ | Có replicas, nhưng chưa đủ | Snapshot + external durable event log nếu cần | Kiểm thử retention/consumer recovery |
| State nghiệp vụ không thể rebuild | HA theo RTO | Offsite immutable versions + restore tests | Có nguồn sự thật/transaction/reconciliation phù hợp |
| Redis Cluster đa shard | Replicas per primary | Artifact per shard + manifest | Kiểm tra cross-shard consistency/topology |

### 33.1. Chi phí backup cần so sánh với chi phí mất dữ liệu

Backup mỗi giờ, lưu nhiều phiên bản, mã hóa và restore drills có chi phí CPU/I/O/storage/nhân công. Nhưng “đã có hai replicas nên không cần backup” có thể tạo rủi ro mất dữ liệu không thể chấp nhận khi một lệnh xóa sai được đồng bộ.

### 33.2. Bảo vệ backup không được làm Redis production nghẽn

Thời điểm `BGSAVE`, mức copy-on-write, replica lag, upload bandwidth và disk headroom phải được theo dõi. Có thể dùng replica chuyên cho backup trong một topology được thiết kế/kiểm chứng, nhưng vẫn cần tính HA redundancy và nguồn dữ liệu thật.

## 34. Những hiểu nhầm thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Có hai replicas là có hai backups.” | Replica liên tục đồng bộ, không giữ mốc lịch sử |
| “Sentinel tự khôi phục được key đã DEL.” | Sentinel promote replica, không undo dữ liệu sai |
| “Replica khác region đủ chống xóa nhầm.” | Xóa cũng có thể replicate cross-region |
| “Replica lag bằng 0 bảo đảm RPO bằng 0.” | Offset/link không chứng minh durability mọi write/failover |
| “WAIT làm backup tự động.” | WAIT là replica ACK, không tạo recovery artifact |
| “AOF chính là bản audit log bất biến.” | AOF phục vụ persistence/rewrite, không phải lịch sử bất biến |
| “RDB ở cùng data volume là offsite backup.” | Shared volume failure vẫn làm mất cả hai |
| “BGSAVE trả OK là copy file ngay được.” | Phải đợi background save hoàn tất |
| “Snapshot replica chứa mọi write primary đã ACK.” | Replica có thể còn lag |
| “RDB snapshot không ảnh hưởng performance.” | Fork/COW, RAM, disk I/O có chi phí |
| “Copy một file AOF khi rewrite vẫn luôn hợp lệ.” | Multi-part AOF cần bộ files/manifest nhất quán |
| “Bản mới nhất chắc chắn là bản tốt nhất.” | Logic corruption/deletion có thể được sao lưu vào bản mới |
| “Checksum khớp nghĩa dữ liệu nghiệp vụ đúng.” | Hash chỉ kiểm tra tính toàn vẹn của artifact tại thời điểm so sánh |
| “Redis startup thành công nghĩa restore đã PASS.” | Cần key/TTL/Stream/schema/business checks |
| “Snapshot của một primary đủ backup Cluster.” | Cần đủ mọi primary shards/slot inventory |
| “Ba BGSAVE tạo snapshot nguyên tử toàn Cluster.” | Không có global transaction snapshot mặc định |
| “Copy RDB vào mọi node rồi Cluster tự làm đúng.” | Có thể sai ownership/duplicate/lost keys |
| “Lưu nhiều backup trong cùng admin account là immutable.” | Người có quyền xóa có thể xóa các bản |
| “TLS Redis mã hóa cả dump.rdb.” | Cần bảo vệ at-rest riêng |
| “Backup là chạy cron xong exit 0.” | Cần hoàn tất copy/verify/restore evidence |
| “Restore làm TTL tự chạy lại từ đầu.” | TTL/expire timestamps có thể đã quá hạn |
| “Khôi phục full Redis để sửa một key là ít rủi ro.” | Có thể overwrite vô số dữ liệu mới hợp lệ |
| “Restore Redis rồi Java tự động hiểu data schema cũ.” | Serializer/schema/version cần tương thích |
| “Rollback binary chắc chắn đọc được AOF bản mới.” | Format/downgrade compatibility phải kiểm chứng |
| “Backup tốt chỉ cần RPO, không cần RTO.” | Recovery time còn gồm dựng lại topology, app, đối soát |
| “Replica khỏe nghĩa khỏi cần restore drills.” | HA và data recovery là hai mục tiêu khác |
| “Cache Redis nào cũng cần backup toàn bộ.” | Cache rebuild được có thể không đáng chi phí |
| “Có bản RDB nghĩa dữ liệu sau giờ chụp sẽ tự được replay.” | Cần external log/DB và quy trình đối soát |
| “Một test GET thành công đủ xác minh restore.” | Cần đa dạng data types, invariant và workload |

## 35. Câu hỏi ôn tập và bài tập thiết kế

1. Phân biệt Redis replica, RDB persistence, AOF persistence và independent backup bằng một câu cho mỗi loại.
2. Tại sao replica phản hồi PONG không chứng minh hệ thống có khả năng quay lại dữ liệu trước `DEL`?
3. Redis replication thường là đồng bộ hay bất đồng bộ? Điều này ảnh hưởng failover RPO ra sao?
4. `WAIT` làm gì và vì sao không tự biến Redis thành distributed commit?
5. RPO khác RTO như thế nào? Cho ví dụ recovery point 30 phút trước khi lỗi.
6. `DEL` và `FLUSHDB` có thể ảnh hưởng replicas như thế nào?
7. Một dữ liệu bị ghi sai lúc 09:00 và phát hiện lúc 15:00; tại sao bản backup 14:00 có thể không hữu ích?
8. Vì sao cross-region replica vẫn chưa phải backup độc lập?
9. Hãy nêu ít nhất năm chiều độc lập của một backup artifact.
10. Tại sao snapshot nằm trên volume của cùng Redis node không giải quyết lỗi mất volume?
11. RDB snapshot phản ánh trạng thái thời điểm nào?
12. `BGSAVE` trả đã bắt đầu. Bạn phải kiểm tra những field nào trước khi copy file?
13. Tại sao chụp trên replica có thể bớt tải primary nhưng vẫn ảnh hưởng replica?
14. Nếu replica đang full sync/lag, có nên tuyên bố bản RDB là backup cập nhật nhất không?
15. Phân biệt `rdb_bgsave_in_progress` và `rdb_last_bgsave_status`.
16. Vì sao không copy tùy ý một file AOF đang được Redis rewrite?
17. Multi-part AOF gồm những thành phần nào và tại sao manifest quan trọng?
18. Trong Redis Cluster có ba primary, bao nhiêu tập dữ liệu shard tối thiểu cần được xét cho backup?
19. Tại sao snapshot per-shard không tạo global point-in-time atomic?
20. Resharding giữa lúc backup có thể gây rủi ro gì?
21. Redis Sentinel giải quyết vấn đề nào và không giải quyết vấn đề nào?
22. Nếu một replica được promote sau khi đã nhận `DEL`, key đã bị xóa có tự quay lại không?
23. Vì sao file RDB tốt vẫn có thể thiếu một key có TTL khi restore nhiều giờ sau?
24. Đối với session đăng nhập, vì sao hồi sinh dữ liệu cũ từ backup có thể không an toàn?
25. Nếu Redis chỉ là cache từ SQL, khi nào rebuild an toàn hơn restore RDB?
26. Nếu Redis giữ inventory, tại sao full restore có thể làm sai order state hiện tại?
27. Một backup job báo SUCCESS ngay sau `BGSAVE`; thiếu những bước xác minh nào?
28. Tại sao checksum không thay thế restore drill?
29. Đề xuất manifest gồm những trường nào cho backup Redis Cluster.
30. Tại sao cần bảo vệ backup bucket/KMS và phân quyền deletion độc lập?
31. Thế nào là retention phù hợp khi lỗi dữ liệu phát hiện muộn sau nhiều ngày?
32. Cách kiểm tra `redis-check-rdb` khác việc khởi động Redis restore cô lập ở đâu?
33. Hãy mô tả lab: SET key trên primary, chụp RDB trên replica, DEL trên primary, restore backup để đọc giá trị cũ.
34. Vì sao phải đợi `master_link_status` tốt trước khi chụp backup từ replica?
35. Trong Java, timeout sau `INCR` có chắc Redis chưa thực thi không?
36. Redis Cluster client nhận `MOVED` sau restore có thể phản ánh vấn đề gì?
37. Nâng cấp Redis có rủi ro gì về RDB/AOF compatibility và modules?
38. Vì sao rollback Redis binary không đồng nghĩa rollback dataset?
39. Xây bảng monitoring riêng cho replication health và backup health.
40. Một backup đã copy được nhưng restore test quá hạn, alert nên báo như thế nào?
41. Hãy lập runbook cho sự cố ứng dụng xóa nhầm Stream key quan trọng.
42. Hãy lập runbook cho sự cố toàn bộ Redis data volume bị mất.
43. Thiết kế phương án offsite immutable backup cho Redis có các dữ liệu nhạy cảm.
44. Những yếu tố nào ngoài tải RDB ảnh hưởng RTO của một hệ thống Java?
45. Khi Redis được restore nhưng SQL/Kafka không rollback, cần xử lý inconsistency ra sao?
46. Vì sao replica không phải backup dù nó có file dump.rdb riêng?
47. Một backup file nằm trên Docker host sau khi `docker cp` đã độc lập trước sự cố mất host chưa?
48. Với Redis Cluster có 16.384 slots, bạn sẽ ghi nhận slot mapping/ownership trong backup manifest thế nào?
49. Hãy đề xuất tần suất backup và retention cho cache rebuild được, Streams nghiệp vụ và session.
50. Viết acceptance criteria để tuyên bố một backup Redis **đã được kiểm chứng có thể phục hồi**.

## 36. Checklist hoàn thành kỹ thuật và quyết định thiết kế

Trước khi chấp nhận một chiến lược sao lưu Redis cho workload quan trọng, xác minh:

- [ ] Đã phân loại Redis chứa cache hay state nghiệp vụ không thể rebuild.
- [ ] Đã xác định yêu cầu **failover RPO**, **backup recovery RPO** và **service RTO**.
- [ ] Replicas được phân bố failure domains và giám sát replication lag/role.
- [ ] Có backup artifacts **ngoài** Redis primary/replicas và ngoài failure domain cần chống.
- [ ] Có retention nhiều phiên bản đủ dài cho detection delay.
- [ ] Có kiểm tra `BGSAVE` hoàn tất, file mới đúng mốc, checksum và upload thành công.
- [ ] AOF (nếu backup) được thu thập **nhất quán** theo version/manifest, không copy live tùy tiện.
- [ ] Có encryption, IAM/ACL, deletion protection và vòng đời secret/KMS.
- [ ] Có restore thử trên Redis version/module tương thích, môi trường **cô lập**.
- [ ] Có kiểm tra các key types, TTL, Streams/group, Java serializers và data invariants.
- [ ] Với Cluster có snapshot/manifest đủ các primary shards và cơ chế reconcile cross-shard.
- [ ] Với Sentinel/Cluster có test HA reconnect và readiness sau restore.
- [ ] Upgrade/rollback plan có backup checkpoint **trước khi thay đổi**.
- [ ] Alert dựa trên **last verified recoverable backup**, không chỉ cron success.
- [ ] Runbook chọn được selective restore, full restore hoặc rebuild theo phạm vi lỗi.
- [ ] Có ownership/approval/cutover plan cho thao tác ảnh hưởng production.

**Ghi nhớ:** **Replica là thành phần duy trì availability bằng cách theo sát dữ liệu hiện tại; backup độc lập là một điểm khôi phục của dữ liệu quá khứ được lưu, bảo vệ và kiểm thử riêng.** Một lệnh `DEL`/`FLUSHDB` hoặc ghi đè sai thường được replication truyền sang replicas, nên Sentinel/Cluster failover không tự làm dữ liệu cũ quay lại. RDB/AOF nằm cùng Redis node là **persistence**, chưa đủ là offsite backup. Hãy tạo artifact ở mốc rõ ràng, đợi `BGSAVE` hoàn tất, copy ra kho tách failure domain/quyền xóa, lưu nhiều phiên bản, kiểm tra checksum và **restore trong môi trường cô lập**. Với Cluster, cần đủ các shards và phương án xử lý consistency giữa shards; với Java/SQL/Streams, phải đối soát state sau recovery. Trước nâng cấp, có **backup đã xác minh và kế hoạch rollback tương thích**. Chỉ tuyên bố phục hồi được khi đã chứng minh cả **dữ liệu đúng, ứng dụng hoạt động và RPO/RTO chấp nhận được**.
