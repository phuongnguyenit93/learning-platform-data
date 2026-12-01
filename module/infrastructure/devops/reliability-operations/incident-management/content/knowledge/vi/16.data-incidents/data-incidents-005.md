# Đánh giá replication lag và sự khác biệt dữ liệu giữa các bản sao

Trong một sự cố dữ liệu, hai máy chủ trả về những giá trị khác nhau cho cùng một đơn hàng không nhất thiết chứng minh một bên đã bị hỏng. Một bản sao đọc có thể **chưa bắt kịp bản chính**; một bộ tiêu thụ sự kiện có thể đang chờ áp dụng thay đổi; hoặc dữ liệu thực sự đã **phân kỳ, bị ghi sai, thiếu bản ghi hay mất tính nhất quán** sau failover. Việc xử lý vội vàng—promote một replica chậm, restore đè bản chính, xóa replication slot hoặc ép replay—có thể biến vấn đề độ mới thành sự cố mất dữ liệu.

Bài thuộc chương **Sự cố dữ liệu** của module **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu là giúp đội trực phát hiện và phân cấp tác động, tổ chức Incident Command, xác định nơi dữ liệu bị chậm hoặc lệch, giảm thiểu an toàn, xác nhận khôi phục, truyền thông trung thực, viết postmortem không đổ lỗi và cải tiến runbook/diễn tập.

> **Nguyên tắc:** **Replication lag là chênh lệch về tiến độ**, còn **data divergence là chênh lệch về trạng thái dữ liệu** sau khi đã kiểm soát điều kiện so sánh. Không suy “mất dữ liệu” từ một read replica chưa thấy bản ghi mới; cũng không suy “dữ liệu đúng” chỉ từ lag bằng 0. Phải xác định **nguồn chuẩn, timeline/LSN hoặc version, điều kiện nhất quán, cửa sổ ghi và bản ghi nghiệp vụ**.

Các ví dụ PostgreSQL, mã SEV, số liệu và thời gian trong bài chỉ để đào tạo. Cú pháp, cột thống kê, quyền giám sát và semantics khác nhau theo phiên bản/triển khai PostgreSQL, DB managed, MySQL, SQL Server và hệ CDC/stream. Trên production, chỉ dùng công cụ theo runbook và quyền đã được phê duyệt; các truy vấn SQL dưới đây đều mang tính **quan sát đọc**, không phải lệnh sửa hoặc failover.

## 1. Trước khi đo lag: biết mình đang so sánh những bản sao nào

### 1.1. Các kiểu sao chép thường gặp

| Kiểu | Sao chép cái gì? | Bản sao có thể khác nguồn vì đâu? | Điểm cần kiểm chứng |
|---|---|---|---|
| **Physical / WAL streaming** | Các thay đổi ở tầng lưu trữ/log của database, thường cùng một cụm và timeline | Receive/apply chậm, standby conflict, mất kết nối, replica chưa bắt kịp | LSN, receive/replay progress, role, timeline, replay state |
| **Logical replication / CDC** | Thay đổi bảng/row/event theo publication/filter/connector | Lọc bảng, schema khác, transform, event lỗi, thứ tự, checkpoint, consumer chậm | Data contract, table/row filter, event ID, slot/offset và sink apply |
| **Application-level replication** | Sự kiện hoặc command giữa microservice/region | Retry, mất thứ tự, xung đột phiên bản, idempotency, business rules | Entity ID, version vector/sequence, nguồn chuẩn và logic merge |
| **Read cache / search index / materialized view** | Biểu diễn phụ hoặc kết quả đã tổng hợp | TTL, invalidation, reindex, refresh, dữ liệu bị lọc | Freshness objective, index generation, source key/version |
| **Backup / snapshot** | Trạng thái tại một thời điểm phục hồi | Theo thiết kế không chứa các thay đổi sau snapshot | Timestamp, consistency point, PITR và khả năng restore |

Không gọi mọi cache hoặc data warehouse là “replica” theo nghĩa physical replication. Chúng có thể **biến đổi, lọc hoặc gộp dữ liệu**. Hai bản sao có schema hoặc dữ liệu kỳ vọng khác nhau cần **data contract** trước khi đối chiếu.

### 1.2. Bản đồ sao chép và đường đọc

```mermaid
flowchart LR
    C["Client / API"] --> WR["Primary writer / source of truth"]
    WR --> WAL["WAL / commit log"]
    WAL --> RA["Physical standby A"]
    WAL --> RB["Physical standby B"]
    WR --> OUT["Outbox / CDC"]
    OUT --> BUS["Stream / Queue"]
    BUS --> PROJ["Read model / Search / Analytics"]
    C -.->|"Read routing"| RA
    C -.->|"Read routing"| RB
    C -.->|"Read routing"| PROJ
```

Từ góc nhìn người dùng, cần biết request đã đọc **node nào**. Nếu API trả về giá trị cũ từ standby A nhưng request ghi trước đó được ACK ở primary, biểu hiện có thể là **read-after-write inconsistency** chứ chưa phải ghi bị mất.

### 1.3. Bốn câu hỏi cần trả lời

1. **Nguồn chuẩn là gì?** Primary đang có quyền ghi, một hệ sổ cái độc lập, hoặc upstream event source?
2. **Bản sao kỳ vọng nhất quán ở mức nào?** Đồng bộ/không đồng bộ, strong/eventual, batch, read-your-writes, RPO hoặc freshness SLO?
3. **Điểm tiến độ có so được với nhau không?** Cùng timeline/epoch/shard/partition, cùng định nghĩa checkpoint, cùng snapshot logic?
4. **Hậu quả nào người dùng đang gặp?** Đọc cũ, không thấy ghi vừa tạo, kết quả sai, timeout, mất commit đã xác nhận hoặc vi phạm deadline?

Không nên bắt đầu bằng lệnh “đồng bộ lại tất cả” khi chưa có bốn câu trả lời này.

## 2. Phân biệt receive lag, flush lag, replay lag và độ mới người dùng

### 2.1. Một commit có nhiều cột mốc

Trong physical streaming replication, tiến độ có thể được nhìn như sau:

```mermaid
flowchart LR
    P["Primary tạo WAL / commit"] --> S["WAL sender gửi"]
    S --> R["Standby nhận WAL"]
    R --> W["Standby ghi WAL"]
    W --> F["Standby flush WAL"]
    F --> A["Standby replay/apply"]
    A --> V["Read query nhìn thấy thay đổi"]
```

**Nhận**, **ghi**, **flush** và **replay** không cùng nghĩa:

- **Receive progress:** standby đã nhận tới vị trí nào trong stream. Dữ liệu có thể còn ở bộ đệm.
- **Write progress:** WAL đã được ghi tới tiến độ nào theo thông tin sender quan sát, chưa chắc đủ điều kiện durability theo hợp đồng.
- **Flush progress:** WAL đã được flush bền vững tới tiến độ được báo cáo, nhưng có thể **chưa được áp dụng để truy vấn đọc thấy**.
- **Replay/apply progress:** standby đã áp dụng WAL tới vị trí nào; với physical hot standby, đây là mốc liên quan trực tiếp tới khả năng đọc dữ liệu mới.
- **Application visibility:** truy vấn thực tế qua route, transaction snapshot, cache hoặc read model có nhìn thấy bản mới không?

Dù **replay LSN** đã bắt kịp, một client giữ transaction snapshot cũ hoặc một cache phía trước vẫn có thể thấy dữ liệu cũ. Muốn chứng minh phục hồi phải kiểm tra **outcome qua đúng đường đọc của người dùng**.

### 2.2. Lag theo byte khác lag theo thời gian

| Phép đo | Cho biết | Không chứng minh |
|---|---|---|
| **WAL byte gap** giữa primary và standby trên cùng timeline | Còn bao nhiêu byte WAL giữa hai mốc tiến độ | Mất bao nhiêu giây để bắt kịp; có bao nhiêu bản ghi nghiệp vụ thiếu |
| **Replication time lag** trong các thống kê phù hợp | Khoảng trễ của các mốc commit gần đây theo cơ chế báo cáo | Tổng tuổi dữ liệu cho mọi bảng/tenant trong điều kiện idle |
| **Thời điểm transaction cuối replay** | Mốc commit transaction gần nhất đã được áp dụng | “Giờ hệ thống trừ mốc này” là lag chính xác khi không có giao dịch mới |
| **Queue/CDC backlog age** | Tuổi công việc hoặc event chưa xử lý theo hợp đồng | Dữ liệu consumer đúng hay chưa sau khi backlog rỗng |
| **Read-after-write visibility delay** | Sau khi nguồn ACK, bao lâu một đường đọc cụ thể thấy cùng entity/version | Độ mới của mọi tập dữ liệu khác |

Nếu primary không phát sinh ghi trong một giờ, timestamp của transaction replay cuối có thể cũ một giờ trong khi replica đã **bắt kịp hoàn toàn**. Đừng báo “replication lag một giờ” chỉ từ phép trừ đó.

### 2.3. Ba loại độ trễ ở mức người dùng

- **Propagation delay:** từ commit/ACK ở nguồn đến lúc bản sao có trạng thái tương ứng.
- **Visibility delay:** từ commit đến khi query trên đúng route, snapshot và cache có thể nhìn thấy giá trị.
- **Business freshness:** dữ liệu dùng cho nghiệp vụ có còn đáp ứng mốc cần thiết hay không.

Một báo cáo doanh thu cập nhật mỗi 30 phút theo thiết kế có thể hợp lệ, nhưng dùng chính báo cáo đó để xác nhận giao dịch tiền vừa thực hiện là sai data contract. **Lag hợp lệ** luôn cần đối chiếu **freshness objective cụ thể của consumer**.

## 3. Nhất quán, bất đồng bộ và rủi ro failover

### 3.1. Các mô hình không thể đánh đồng

| Mô hình | Đặc tính chính | Điều cần hiểu |
|---|---|---|
| **Asynchronous replication** | Primary có thể ACK trước khi replica nhận/flush/apply | Failover sang standby chậm có thể mất một số ghi đã được ACK trên primary |
| **Synchronous replication** | Một hoặc nhiều standby được yêu cầu xác nhận theo mức cấu hình commit | Cần biết chế độ chờ **receive/write, flush hay apply**, quorum, và ngoại lệ khi standby không khả dụng |
| **Eventual consistency** | Khi ngừng cập nhật và không có lỗi mới, các bản sao kỳ vọng hội tụ | Không cam kết thấy ngay ghi vừa tạo; vẫn phải xử lý conflict/filter hoặc bug |
| **Read-your-writes** | Sau khi client ghi thành công, cùng client được thấy bản vừa ghi | Có thể đòi route về primary hoặc version/LSN fence trong read path |
| **Monotonic reads** | Một phiên không quay về phiên bản cũ hơn đã thấy | Routing ngẫu nhiên giữa các replica có lag khác nhau có thể phá cam kết |

Ngay cả khi cấu hình synchronous ở tầng database, còn phụ thuộc **cơ chế commit thực sự, transaction semantics, số standby bắt buộc và đường đọc**. Không suy “sync = mọi replica luôn giống nhau ở mọi thời điểm” hoặc “sync = không thể mất dữ liệu dưới mọi kiểu lỗi”.

### 3.2. RPO và RTO là mục tiêu khác nhau

- **RPO (Recovery Point Objective):** phạm vi mất dữ liệu theo thời gian tối đa *được chấp nhận* khi khôi phục, đo dựa trên cam kết của dịch vụ. Cần so với **commit đã ACK** và nguồn chứng cứ đáng tin.
- **RTO (Recovery Time Objective):** thời gian mục tiêu khôi phục khả năng phục vụ chấp nhận được, gồm cả điều kiện dữ liệu phải đúng theo hợp đồng.

Một standby có độ trễ nhỏ vẫn có thể thiếu **một giao dịch tài chính trọng yếu**. Ngược lại một byte gap lớn có thể chỉ chứa nhiều WAL từ thao tác bảo trì và không tương ứng số phút dữ liệu nghiệp vụ. **Không đổi byte gap thành RPO time bằng một hằng số đơn giản**.

### 3.3. Tránh split-brain và timeline fork

Nếu primary cũ chưa bị fence nhưng replica được promote thành primary mới, có thể tồn tại **hai đường ghi** trên những timeline khác nhau. Khi đó việc chỉ so LSN hoặc timestamp không đủ:

- Hai nhánh có thể đã nhận các transaction khác nhau.
- LSN sau khi fork **không phải một trục thứ tự chung đáng tin** nếu không xác nhận timeline history.
- Ghi ở primary cũ chưa được nhân bản không thể được “tìm lại” bằng cách buộc replica mới chạy theo LSN cao hơn một cách tùy tiện.
- Cần quyết định **nguồn chuẩn sau failover**, bảo toàn log hai bên và kế hoạch reconciliation theo quyền.

Đặc biệt, **không cho primary cũ tự tham gia lại với quyền ghi** chỉ vì nó đã kết nối mạng. Fencing/rejoin phải theo quy trình cluster quản lý quyền ghi và tính toàn vẹn dữ liệu.

## 4. Đo replication lag trên PostgreSQL bằng truy vấn đọc

Các ví dụ trong mục này giả định PostgreSQL có chức năng thống kê tương ứng và người dùng giám sát được cấp quyền. Một số cột/thông số thay đổi theo phiên bản, nên kiểm tra runbook/phiên bản đã triển khai. Đọc metadata có thể lộ địa chỉ hoặc tên ứng dụng; chỉ lưu trong kênh có kiểm soát. Mọi giá trị là **ảnh chụp tức thời**, không thay thế timeseries có thời điểm.

### 4.1. Từ primary: trạng thái từng standby và vị trí WAL

```sql
SELECT
    application_name,
    state,
    sync_state,
    sent_lsn,
    write_lsn,
    flush_lsn,
    replay_lsn,
    write_lag,
    flush_lag,
    replay_lag
FROM pg_stat_replication
ORDER BY application_name;
```

**Đọc kết quả:**

- `state` và `sync_state` gợi ý trạng thái kết nối và vai trò đối với synchronous commit, **không tự chứng minh app read route tới node đó**.
- `sent_lsn` là tiến độ đã gửi, `write_lsn` / `flush_lsn` / `replay_lsn` là các mốc standby báo về.
- `write_lag`, `flush_lag`, `replay_lag` liên quan độ trễ để WAL gần đây đi tới các mốc xác nhận; các trường này có thể **NULL** khi không có hoạt động phù hợp. **NULL không có nghĩa 0 ms**.
- Bản sao không còn kết nối có thể **không xuất hiện trong view**. Đừng báo tất cả standby khỏe chỉ vì các hàng còn thấy đều tốt; đối chiếu inventory node/kết nối.

Có thể xem **ước lượng chênh lệch WAL theo byte** tới vị trí replay của từng standby đang báo cáo, trong cùng timeline phù hợp:

```sql
SELECT
    application_name,
    replay_lsn,
    CASE
        WHEN replay_lsn IS NOT NULL
        THEN pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn)
    END AS estimated_replay_gap_bytes
FROM pg_stat_replication
ORDER BY estimated_replay_gap_bytes DESC NULLS LAST;
```

**Giới hạn:** Dữ liệu tiến độ gửi/nhận cập nhật không đồng bộ; `pg_current_wal_lsn()` và báo cáo `replay_lsn` không phải hai mẫu được lấy nguyên tử. Byte gap chỉ hữu ích khi các vị trí nằm **trên lineage/timeline có thể so sánh**, và không đo độ đúng của dữ liệu nghiệp vụ. Kết quả có thể thay đổi mạnh khi workload ghi WAL cao.

### 4.2. Trên standby: đã nhận và replay đến đâu?

```sql
SELECT
    pg_is_in_recovery() AS is_standby,
    pg_last_wal_receive_lsn() AS last_received_lsn,
    pg_last_wal_replay_lsn() AS last_replayed_lsn,
    pg_last_xact_replay_timestamp() AS last_replayed_commit_time;
```

Nếu hệ thống là standby đang nhận WAL, có thể so chênh lệch receive–replay:

```sql
SELECT
    pg_last_wal_receive_lsn() AS receive_lsn,
    pg_last_wal_replay_lsn() AS replay_lsn,
    CASE
        WHEN pg_last_wal_receive_lsn() IS NOT NULL
         AND pg_last_wal_replay_lsn() IS NOT NULL
        THEN pg_wal_lsn_diff(
            pg_last_wal_receive_lsn(),
            pg_last_wal_replay_lsn()
        )
    END AS received_but_not_replayed_bytes;
```

Nếu `received_but_not_replayed_bytes` lớn và tăng, có thể có điểm nghẽn ở **apply/replay**. Nếu receive không tiến, hãy kiểm tra **network/sender/WAL availability** trước. Tuy vậy, khi primary nhàn rỗi hoặc standby không còn nhận WAL, một snapshot vẫn chưa đủ để xác định nguyên nhân.

**Cảnh báo quan trọng:** `pg_last_xact_replay_timestamp()` cho biết timestamp của transaction cuối replay, **không phải đồng hồ đo lag chính xác**. Nếu primary không có commit mới, giá trị cũ là bình thường. Nếu clock giữa node lệch, trừ timestamp còn gây ảo giác lag.

### 4.3. Trên standby: thông tin WAL receiver

```sql
SELECT
    status,
    sender_host,
    latest_end_lsn,
    latest_end_time,
    last_msg_receipt_time
FROM pg_stat_wal_receiver;
```

Nếu không có hàng, cần xác định đó là **node không nhận WAL qua cơ chế này, cấu hình khác, hoặc kết nối receiver chưa hoạt động**; không tự kết luận primary khỏe/yếu. `last_msg_receipt_time` cho biết mốc nhận thông điệp gần đây, **không trực tiếp đo người dùng đang thấy dữ liệu cũ bao lâu**.

### 4.4. Trên primary: replication slot và nguy cơ WAL retention

```sql
SELECT
    slot_name,
    slot_type,
    active,
    restart_lsn,
    confirmed_flush_lsn
FROM pg_replication_slots
ORDER BY slot_name;
```

- `restart_lsn` gợi ý điểm WAL cũ nhất có thể cần giữ cho slot.
- `confirmed_flush_lsn` áp dụng theo semantics của logical slot và có thể NULL ở slot loại khác.
- Slot không hoạt động hoặc tiến chậm **có thể giữ WAL**, làm tăng áp lực dung lượng.
- Slot giữ nhiều WAL không tự động chứng minh consumer đã mất dữ liệu; phải kiểm tra trạng thái, retention, checkpoint, subscriber/sink.

**Không xóa slot hoặc chỉnh checkpoint chỉ để giải phóng dung lượng** khi chưa phân tích khả năng replay, backup, RPO và hệ thống phụ thuộc. Với hệ quản trị managed hoặc proxy, giao diện theo dõi có thể khác và cần owner phù hợp.

### 4.5. Chỉ số conflict trên hot standby

Trong PostgreSQL, truy vấn đọc trên standby có thể xung đột với việc áp dụng WAL, khiến replay bị trì hoãn hoặc query bị hủy theo cấu hình:

```sql
SELECT
    datname,
    confl_lock,
    confl_snapshot,
    confl_bufferpin,
    confl_deadlock
FROM pg_stat_database_conflicts
WHERE datname = current_database();
```

Các bộ đếm tích lũy cần so **delta cùng cửa sổ và mốc reset**, không coi một con số lớn là số conflict hiện tại. Query báo cáo dài trên standby, cấu hình recovery delay và workload có thể gây trade-off giữa **đọc ổn định** và **replica freshness**. Không tự hủy mọi query đọc dài trước khi xét hậu quả nghiệp vụ.

## 5. Diễn giải lag đúng: các tình huống dễ bị hiểu sai

### 5.1. Không có ghi mới nhưng replay timestamp cũ

**Quan sát:** `pg_last_xact_replay_timestamp()` là 11:00, hiện 12:00; primary không có commit nghiệp vụ mới từ 11:00.

**Không nên kết luận:** “Replica chậm đúng một giờ.”

**Cần làm:** Xem receive/replay LSN so với primary trên lineage phù hợp, WAL generation, mốc nhận gần đây và test phiên bản/transaction đã commit. Nếu không có thay đổi mới, “tuổi commit cuối” có thể lớn nhưng **chênh lệch sao chép thực bằng 0**.

### 5.2. WAL byte gap lớn nhưng chưa rõ tác động nghiệp vụ

**Quan sát:** Gap 2 GB sau batch lớn tạo WAL; các giao dịch checkout gần đây vẫn được phục vụ từ primary.

**Diễn giải:** Có backlog để replica bắt kịp, nhưng mức độ nghiêm trọng phụ thuộc **replica có nhận traffic đọc trọng yếu không**, có cần failover gấp không, WAL có nguy cơ bị mất do retention không, và consumer có vi phạm freshness objective không.

Không kết luận “2 GB tương đương 20 phút mất dữ liệu”. Thời gian bắt kịp phụ thuộc tốc độ tạo WAL, network, disk, replay và workload cạnh tranh.

### 5.3. Lag = 0 nhưng kết quả nghiệp vụ vẫn sai

Có thể xảy ra khi:

- Nguồn chuẩn đã chứa **giá trị sai**, replica sao chép đúng giá trị sai đó.
- Đường đọc qua **cache** hoặc transaction snapshot cũ.
- Logical replication có **filter/transform** không sao chép mọi entity cần thiết.
- Bản sao mới được promote nằm trên **timeline khác**, không so sánh tiến độ trực tiếp.
- Consumer skip event lỗi để làm backlog rỗng.
- Chỉ số lag bao phủ một subscription/partition, không bao phủ tập dữ liệu người dùng đang đọc.

Do đó, cần phân biệt **pipeline caught up** với **business state reconciled**.

### 5.4. Phân vùng và vùng địa lý có lag khác nhau

Một giá trị trung bình toàn hệ thống dễ che lỗi tập trung. Cần chia theo:

- Replica/node, region/AZ;
- Shard, partition, logical subscription;
- Bảng/entity hoặc publication được sao chép;
- Ứng dụng/tenant/loại hành trình;
- Thời gian cao điểm và đường read routing.

Một tenant chịu outage toàn phần do đọc replica B có thể nghiêm trọng dù các replica khác khỏe. Không suy phạm vi từ metric global duy nhất.

## 6. Từ “replica chậm” đến “dữ liệu phân kỳ”: cách phân loại

### 6.1. Năm loại khác biệt cần nhận diện

| Loại | Ví dụ | Điểm phân biệt |
|---|---|---|
| **Chưa thấy ghi mới (expected lag)** | Primary có order phiên bản 8; standby mới replay tới phiên bản 7 | Bản sao chưa đạt tiến độ tương ứng; có thể bắt kịp nếu log còn |
| **Thiếu bản ghi sau khi đã bắt kịp (missing)** | Hai bên được xác minh ở cùng consistency point nhưng replica thiếu một order trong data contract | Cần điều tra filter, copy lỗi, dữ liệu thực sự thiếu hoặc so sánh không đúng điều kiện |
| **Giá trị lệch sau khi đã đủ tiến độ (mismatch)** | Cùng order và version nhưng số tiền khác | Nguy cơ corruption, transform khác, local writes hoặc so snapshot không nhất quán |
| **Bản ghi thừa/trùng (extra/duplicate)** | Consumer replay tạo hai projection cho một event | Idempotency, key mapping, filter/soft-delete, merge semantics |
| **Phân kỳ sau fork (divergence)** | Primary cũ và primary mới đều nhận ghi sau failover | Không thể xử lý chỉ bằng “đợi lag về 0”; phải đối soát hai nhánh và chỉ định nguồn chuẩn |

Không bắt buộc chỉ một nhãn. Một incident có thể vừa **stale** ở một shard vừa **incorrect** ở read model và có nguy cơ **loss** sau failover.

### 6.2. Chênh lệch dữ liệu có thể hoàn toàn hợp lệ

- Snapshot được chụp ở **hai thời điểm khác nhau**.
- Logical replication cố tình không sao chép một số bảng/cột/tenant.
- Hệ phân tích chuyển đổi đơn vị, schema, trạng thái hoặc gộp nhiều row.
- TTL/retention/delete policy khác nhau được phê duyệt.
- Transaction đang mở trên client và đọc theo snapshot cách ly cũ.
- Dữ liệu “đã commit” chỉ tồn tại trong một đường nghiệp vụ chưa được ACK theo cam kết.

Trước khi gọi là corruption, phải xác minh **hai tập dữ liệu lẽ ra phải tương đương theo data contract và cùng điểm nhất quán**.

### 6.3. “Không thấy trên replica” không chứng minh lost write

Một trường hợp điển hình:

1. Client ghi order `ORD-42`, primary ACK.
2. Client đọc ngay từ một standby async.
3. Standby chưa replay commit tương ứng, trả “not found”.
4. Một lúc sau standby bắt kịp và order xuất hiện.

Đây là **read-after-write inconsistency** nếu hợp đồng client đòi thấy ngay; chưa có chứng cứ order bị mất ở primary. Cách giảm thiểu có thể là **route đọc xác minh về primary**, session stickiness hoặc chờ đến progress/version yêu cầu—với điều kiện capacity, quyền và consistency policy cho phép.

### 6.4. Không so timestamp khi cần so version

Hai row có `updated_at` bằng nhau không bảo đảm nội dung giống nhau nếu timestamp có độ phân giải thấp, clock skew hoặc cập nhật lại cùng mốc. Cũng không dùng `MAX(updated_at)` làm bằng chứng đầy đủ: một row mới có thể che hàng nghìn row cũ chưa đồng bộ.

Ưu tiên **primary key, transaction/version ID, commit marker, event sequence và digest được định nghĩa thống nhất**. Digest phải tính trên **cùng dữ liệu chuẩn hóa**, không lấy checksum giữa hai schema khác nhau rồi quy mọi mismatch thành corruption.

## 7. Quy trình đối soát hai bản sao mà không gây hại thêm

### 7.1. Trước khi so: khóa phạm vi và điểm nhất quán

Cần ghi tối thiểu:

1. **Nguồn chuẩn** và vai trò read-only của bản sao; timeline/epoch nào đang có quyền ghi.
2. **Dataset và data contract:** bảng, tenant, key, filter, cột, delete/retention, conversion.
3. **Consistency point:** commit LSN/transaction version/event checkpoint hoặc snapshot time phù hợp.
4. **Tập được kỳ vọng:** những ghi đã ACK và phải xuất hiện ở consumer tại điểm đó.
5. **Tập kiểm chứng:** các tenant, partition, shard và cửa sổ nguy cơ.
6. **Điều kiện so sánh an toàn:** có snapshot nhất quán, giới hạn truy vấn, ảnh hưởng tới production.
7. **Mức tin cậy và khoảng chưa thể đối chiếu**.

Với **physical standby PostgreSQL**, muốn kiểm tra tại mốc WAL nhất định, cần xác minh standby trên **cùng timeline hợp lệ** đã replay đến hoặc vượt mốc đó, và hai tập dữ liệu được đọc dưới điều kiện snapshot nhất quán. Không chạy hai truy vấn độc lập lúc primary tiếp tục ghi rồi quy mọi khác biệt là corruption.

Với **logical replication**, checkpoint/LSN một mình chưa đủ nếu publication filter, snapshot khởi tạo, transform hoặc lỗi apply làm tập dữ liệu kỳ vọng khác.

### 7.2. Thiết kế so sánh theo nhiều cấp

- **Cấp 1 — Coverage:** hai tập có cùng tenant, partition, schema/version và khoảng thời gian kỳ vọng?
- **Cấp 2 — Count/aggregate:** số bản ghi hợp lệ và chỉ số tổng hợp có tương đồng? Chỉ dùng để phát hiện bất thường ban đầu.
- **Cấp 3 — Set of keys:** ID nào có ở bên này nhưng vắng bên kia?
- **Cấp 4 — Version/digest:** cùng ID/version nhưng nội dung business fields có khác?
- **Cấp 5 — Business invariants:** tổng tiền, trạng thái giao dịch, ràng buộc tenant, tính đầy đủ quan hệ có đúng?
- **Cấp 6 — User outcome:** request qua đúng read route có trả kết quả đủ mới/đúng, không chỉ hai snapshot giống nhau?

**Hai bảng có cùng COUNT không bảo đảm giống tập ID**: một bên có thể thiếu 10 ID và thừa 10 ID khác.

### 7.3. SQL so sánh hai snapshot đã xuất an toàn

Để tránh giả định PostgreSQL join được hai node bằng SQL thông thường, ví dụ sau **chỉ áp dụng trong môi trường đối soát tách biệt**, nơi chủ dữ liệu đã cung cấp hai snapshot bảo mật ở **cùng consistency point** và cùng data contract:

- `primary_snapshot(tenant_id, entity_id, entity_version, value_digest)`;
- `replica_snapshot(tenant_id, entity_id, entity_version, value_digest)`.

`value_digest` được tạo bằng cùng quy tắc chuẩn hóa dữ liệu, không chứa plaintext nhạy cảm trên kênh rộng.

```sql
SELECT
    COALESCE(p.tenant_id, r.tenant_id) AS tenant_id,
    COALESCE(p.entity_id, r.entity_id) AS entity_id,
    CASE
        WHEN p.entity_id IS NULL THEN 'ONLY_ON_REPLICA'
        WHEN r.entity_id IS NULL THEN 'ONLY_ON_PRIMARY'
        WHEN p.entity_version IS DISTINCT FROM r.entity_version
            THEN 'VERSION_MISMATCH'
        WHEN p.value_digest IS DISTINCT FROM r.value_digest
            THEN 'CONTENT_MISMATCH'
        ELSE 'MATCH'
    END AS comparison_result
FROM primary_snapshot AS p
FULL OUTER JOIN replica_snapshot AS r
  ON p.tenant_id = r.tenant_id
 AND p.entity_id = r.entity_id
WHERE COALESCE(p.tenant_id, r.tenant_id) = :tenant_id
ORDER BY entity_id
LIMIT 100;
```

**Giới hạn:** Truy vấn giả định khóa `(tenant_id, entity_id)` là duy nhất ở cả hai tập và không NULL. Nếu có duplicate keys, cần kiểm tra riêng trước; `FULL OUTER JOIN` có thể nhân bản dòng. `LIMIT 100` chỉ là mẫu kết quả hiển thị, **không đếm tổng chênh lệch**. Nếu snapshot không thật sự cùng điểm nhất quán, kết quả `ONLY_ON_PRIMARY` có thể chỉ là dữ liệu đến sau snapshot của replica. Quy tắc digest và quyền dữ liệu phải được chuẩn hóa trước khi sử dụng.

### 7.4. Đếm chênh lệch mà không lộ dữ liệu thô

Trong cùng môi trường đối soát, có thể tổng hợp theo phân loại từ phép so sánh trên thay vì xuất hàng triệu ID lên chat. Với dataset lớn:

- Chia thành **partition/range/hash buckets** theo khóa, so count/digest ở mức bucket trước.
- Chỉ mở rộng các bucket có mismatch, lưu ID chi tiết trong kho có quyền hạn.
- Đối chiếu **tập duplicate, soft-delete, version conflict** trước khi kết luận.
- Ghi mốc snapshot, thuật toán chuẩn hóa và độ bao phủ; có thể dùng tổng kiểm tra độc lập.
- Không tin tuyệt đối vào một hash ngắn: collision hoặc khác quy tắc serialization có thể tạo sai kết luận.

## 8. Tìm nguyên nhân lag: sender, network, receiver hay replay?

### 8.1. Phân đoạn điểm nghẽn

| Quan sát | Khu vực cần xem tiếp | Bằng chứng bổ sung |
|---|---|---|
| Primary WAL tiếp tục tăng, `sent_lsn` không tiến | Sender, network hoặc kết nối replication | Sender state, mạng giữa vùng, WAL sender capacity |
| WAL đã gửi nhưng standby không nhận/flush được | Network, disk/IO trên standby, receiver | Receiver messages, bandwidth, disk/IO, storage space |
| Receive/flush tiến nhưng replay kẹt | Apply/replay, recovery conflict, tài nguyên standby | Receive−replay gap, conflict metrics, IO/CPU và query read dài |
| Mọi LSN bắt kịp nhưng app vẫn đọc cũ | Routing, transaction snapshot, cache, read model | Node phục vụ request, freshness của cache, query isolation |
| Logical subscription không bắt kịp | CDC connector, schema, event/filter, consumer/checkpoint | Subscription workers, DLQ, apply errors, publication rules |
| Replica không xuất hiện trong sender view | Mất kết nối, node dừng, inventory sai hoặc triển khai khác | Cluster topology, receiver logs, node health |

**Đừng coi primary đang khỏe là toàn bộ replication khỏe.** Primary có thể tiếp tục ACK ghi trong khi standby đã ngắt, khiến rủi ro failover/RPO tăng dần.

### 8.2. Những nguyên nhân phổ biến

- Kết nối giữa vùng chập chờn, throughput nhỏ hơn tốc độ tạo WAL.
- Đĩa standby chậm, thiếu dung lượng hoặc IOPS, replay/apply bị nghẽn.
- Một query dài trên hot standby gây recovery conflict hoặc buộc cân bằng giữa query và replay.
- Batch/migration tạo lượng WAL lớn đột biến.
- Physical standby bị chậm vì CPU/memory/storage; logical consumer bị nghẽn vì transform, khóa hoặc index.
- Schema drift khiến apply lỗi, dead-letter queue tăng và checkpoint không tiến.
- Replication slot chậm giữ WAL, gây áp lực lên primary.
- Reconnect/backfill sau sự cố mạng tạo catch-up storm, ảnh hưởng truy vấn người dùng.
- Cấu hình retention/checkpoint quá ngắn khiến WAL cần thiết không còn.
- Split-brain, lỗi quản lý leader hoặc bản sao bị ghi cục bộ ngoài data contract.

Không quyết định tăng tài nguyên, restart hoặc skip dữ liệu chỉ từ một biểu đồ. **Vị trí nghẽn và hậu quả phụ** phải được kiểm tra.

### 8.3. Lag vẫn tăng dù replica đang replay

Một replica có thể replay **50 MB/s** trong khi primary tạo WAL **80 MB/s**, tức backlog vẫn tăng xấp xỉ 30 MB/s trong điều kiện đơn giản. Đây là xu hướng không hội tụ ở tải hiện tại; phải xét khả năng giảm tải nguồn, tăng năng lực replica hoặc thay đổi routing/khối lượng công việc theo policy.

Ngược lại, nếu primary tạo 20 MB/s và replica xử lý 50 MB/s, backlog có thể giảm, nhưng **thời gian bắt kịp** còn phụ thuộc biến động tải, điểm nghẽn, độ trễ I/O và tính an toàn của replay. Đừng hứa một thời điểm cụ thể khi chưa có dữ liệu xu hướng đáng tin.

## 9. Nhánh logical replication và CDC cần kiểm tra riêng

### 9.1. Vì sao “đã nhận event” chưa đủ?

Một pipeline CDC thường có các mốc:

```mermaid
flowchart LR
    DB["Commit ở source"] --> CAP["CDC capture"]
    CAP --> Q["Broker / Queue"]
    Q --> CONS["Consumer nhận"]
    CONS --> APPLY["Sink apply thành công"]
    APPLY --> VIEW["Người dùng thấy kết quả"]
```

Có thể một event đã tới broker nhưng chưa được apply; có thể apply thành công nhưng bị ghi đè bởi event cũ; cũng có thể `checkpoint advanced` sau khi skip event lỗi. Vì vậy đo:

- Capture progress từ source log và khoảng log còn giữ;
- Lag theo event ID/partition;
- **Last applied source version/transaction ID** ở sink;
- Retry/DLQ, lỗi schema và filter;
- Tính đúng đắn sau transform, merge, deduplicate;
- Read freshness ở consumer cuối.

### 9.2. Những bẫy riêng

- **Initial snapshot chưa hoàn thành:** một số bảng có dữ liệu, bảng khác chưa.
- **Publication/filter sai:** bản ghi bị loại khỏi replication hợp lệ theo cấu hình, nhưng consumer tưởng thiếu.
- **Schema đổi không tương thích:** consumer từ chối message hoặc áp sai field.
- **At-least-once delivery:** xử lý lại tạo duplicate nếu không idempotent.
- **Out-of-order arrival:** event cũ đến sau ghi mới; cần sequence/version guard.
- **DDL và dữ liệu:** logical replication không nhất thiết đồng bộ toàn bộ DDL/schema theo cách physical replication.
- **Slot/backlog retention:** nguồn vẫn hoạt động nhưng WAL không còn đủ cho một đường replay cũ.

Không sửa sự cố logical apply bằng cách chỉ đọc `pg_stat_replication` rồi khẳng định subscriber đã đúng. Cần telemetry riêng của connector/subscription, sink và dữ liệu nghiệp vụ.

### 9.3. Khi nào cần re-seed hoặc rebuild?

Một bản sao có thể cần xây dựng lại nếu nguồn log cần replay đã bị mất, checkpoint không thể tin cậy hoặc trạng thái sink bị corruption khó sửa chọn lọc. Nhưng re-seed/rebuild có thể:

- Gây tải nặng lên source;
- Làm bản sao không phục vụ hoặc dữ liệu stale lâu hơn;
- Tạo duplicate và side effects nếu replay thiếu idempotency;
- Ghi đè cập nhật hợp lệ ở sink;
- Thay đổi replication slot/checkpoint và retention.

Chỉ tiến hành khi có **phương án đã kiểm chứng, snapshot/consistency point, nguồn chuẩn, dữ liệu cần giữ và phê duyệt**, không tự xóa rồi tạo lại trong lúc đang điều tra.

## 10. Đánh giá tác động người dùng và phân cấp sự cố

### 10.1. Chỉ số kỹ thuật phải gắn với hành trình

| Chỉ số quan sát | Câu hỏi tác động |
|---|---|
| Replica replay gap tăng | Có request đọc quan trọng đang được phục vụ từ replica này không? |
| Read-after-write thất bại | Người dùng vừa tạo đơn có thấy đơn để tiếp tục thanh toán hoặc xác nhận không? |
| Dashboard chậm cập nhật | Báo cáo có deadline, quyết định thời gian thực hay chỉ cập nhật batch theo lịch? |
| Logical consumer lag tăng | Có giao dịch downstream chưa hoàn thành, đối tác chưa nhận hay dữ liệu hiện sai không? |
| Failover candidate chậm | Nếu primary hỏng, có nguy cơ mất ghi đã ACK vượt RPO không? |
| Replica có số liệu khác primary | So sánh có cùng snapshot/data contract không? Có hậu quả tính tiền/quyền sai không? |

Không suy severity từ một ngưỡng “lag 30 giây = SEV2” dùng cho mọi hệ thống. Một giây dữ liệu sai trong quyền truy cập có thể nghiêm trọng hơn 20 phút trễ một dashboard không trọng yếu.

### 10.2. Bốn nhóm tác động cần ghi riêng

1. **Availability:** các request đọc/ghi có hoàn tất đúng hạn không?
2. **Freshness:** bản sao có đủ mới cho consumer/hành trình không?
3. **Correctness/completeness:** cùng điểm nhất quán, dữ liệu có khớp bản chuẩn và bất biến không?
4. **Durability/failover risk:** còn những ghi đã ACK nào chưa có trên candidate và có nguy cơ không phục hồi khi primary mất không?

Một incident có thể chưa làm người dùng lỗi nhưng **tăng rủi ro mất dữ liệu khi failover**. Đây là điều kiện ưu tiên hành động/điều phối; severity theo policy phải phân biệt **hậu quả đã xác nhận** với **rủi ro tiềm năng**.

### 10.3. Tránh mẫu số sai

Không nói “100% replica đều khỏe” khi chỉ thấy 2/3 replica còn kết nối. Không nói “0 giao dịch mất” khi chưa kiểm tra tập transaction đã ACK. Tỷ lệ đọc sai cần tính trên **lượt đọc đủ điều kiện theo từng route/tenant/cửa sổ**, không từ mọi request API. Với số người dùng duy nhất, phải khử trùng theo định danh; một người dùng retry 10 lần không phải 10 người dùng bị ảnh hưởng.

## 11. Incident Command: vòng điều tra và ra quyết định

### 11.1. Phân vai

| Vai trò | Nhiệm vụ |
|---|---|
| **Incident Commander (IC)** | Xác định hậu quả, severity/priority theo policy, điều phối thay đổi routing/mitigation, quyết định mốc review và truyền thông |
| **Database/Replication Lead** | Phân tích topology, LSN/timeline, slot/receiver/replay, failover safety và quyền thao tác DB |
| **Application Owner** | Xác định request đọc node nào, cache/snapshot, read-after-write và hành trình người dùng |
| **Data/CDC Owner** | Kiểm tra source of truth, logical filters, event ID, completeness, version conflict và reconciliation |
| **SRE/Infrastructure** | Network/disk/CPU, capacity, monitoring freshness, kết nối liên vùng và backlog |
| **Business/Security Owner** | Xác nhận freshness objective, hậu quả nghiệp vụ, sai tiền/quyền và nghĩa vụ liên quan |
| **Comms/Scribe** | Timeline, quyết định, bản cập nhật, phần chưa biết, kênh thông báo và handoff |

Đội nhỏ có thể kiêm nhiệm, nhưng phải phân biệt **ai đề xuất thay đổi role/route/failover**, **ai được quyền phê duyệt** và **ai xác nhận tác động dữ liệu**.

### 11.2. Cây điều tra có thể dùng trong bridge

```mermaid
flowchart TD
    A["Người dùng thấy dữ liệu cũ/khác nhau"] --> B["Xác định source, read route, node, data contract"]
    B --> C{"Hai bản sao cùng điểm nhất quán và timeline?"}
    C -->|"Chưa"| D["Đo receive/flush/replay lag và snapshot/version"]
    D --> E{"Replica đang bắt kịp?"}
    E -->|"Không"| F["Tìm sender/network/receiver/replay/slot/CDC bottleneck"]
    E -->|"Có"| G["Đối chiếu read-after-write và freshness SLO"]
    C -->|"Có, đã xác minh"| H["So key/version/digest và bất biến"]
    H --> I{"Có mismatch vượt hợp đồng?"}
    I -->|"Có"| J["Ngăn lan, giữ chứng cứ, xác định nguồn chuẩn, không merge vội"]
    I -->|"Không"| G
    F --> K["IC chọn mitigation có quyền, xét RPO/failover risk"]
    J --> K
    G --> K
    K --> L["Kiểm tra user outcome, correctness, backlog và độ bền"]
    L --> M{"Đã đạt điều kiện recovery?"}
    M -->|"Chưa"| B
    M -->|"Đạt"| N["Monitoring/resolved theo policy, giữ lịch sử"]
```

Sơ đồ ưu tiên **định nghĩa đúng vấn đề**. Nếu có nguy cơ dữ liệu nhạy cảm hiển thị sai tenant hoặc split-brain đang ghi, cần kích hoạt nhánh khống chế và quyền chuyên biệt **ngay**, không đợi đủ phép đối soát toàn bộ.

### 11.3. Sáu bước ra quyết định

**Bước 1 — Xác minh ảnh hưởng:** Ai đang đọc đâu, thấy entity/version gì, dữ liệu kỳ vọng mới đến mức nào.

**Bước 2 — Kiểm tra topology:** Primary/candidate hiện tại, cluster generation/timeline, trạng thái những replica không có trong dashboard.

**Bước 3 — Định vị lag hoặc mismatch:** Đo tiến độ WAL/CDC, khoảng thiếu quan sát, thử read-after-write có ID, đối chiếu cùng consistency point nếu nghi sai dữ liệu.

**Bước 4 — Bảo toàn chứng cứ:** Snapshot/log/LSN/timeline, replication slot, transaction IDs, route config và decision log trong kho có quyền.

**Bước 5 — Chọn mitigation:** Điều chỉnh route đọc, cô lập read model sai, giảm tải hoặc xử lý bottleneck; failover/rebuild chỉ khi đánh giá RPO, thẩm quyền và phương án khôi phục.

**Bước 6 — Xác minh nghiệp vụ và truyền thông:** Kiểm tra dữ liệu đủ mới/đúng qua đường người dùng, retry/backlog, hậu quả tồn dư và đặt mốc review.

## 12. Giảm thiểu lag mà không làm mất hoặc ghi sai dữ liệu

### 12.1. Ma trận lựa chọn

| Tình huống | Biện pháp có thể cân nhắc | Điều phải kiểm chứng |
|---|---|---|
| Read replica chậm, primary còn khỏe | Tạm route **đọc cần nhất quán** về primary, giữ đọc ít nhạy ở replica phù hợp | Primary capacity, latency, quyền, không khuếch đại tải |
| Replay chậm vì query báo cáo dài | Hoãn/hạn chế workload báo cáo ở standby theo runbook | Tác động báo cáo, conflict, lag trend và user SLO |
| Network/receiver gián đoạn | Khôi phục kết nối/cấu hình đã phê duyệt, theo dõi WAL retention | Không mất WAL cần thiết, replay tiếp tục an toàn |
| WAL backlog tăng vì workload quá lớn | Giảm tải ghi không trọng yếu/batch, điều chỉnh capacity có kiểm soát | Deadline, queue retention, không bỏ/skip transaction |
| CDC connector lỗi schema | Cô lập event lỗi, sửa schema mapping và thử replay idempotent | Không bỏ bản ghi, correctness sau apply |
| Read model có giá trị sai | Dừng publish/route dữ liệu sai, đối soát nguồn đúng và sửa chọn lọc | Không ghi đè phần sạch, ordering/version, downstream |
| Failover candidate lag đáng kể | Đánh giá candidate và RPO trước promote, tránh thao tác thiếu fencing | Commit ACK chưa replay, timeline và quyền leader |
| Split-brain nghi ngờ | Kích hoạt quy trình leader fencing/bảo toàn chứng cứ và security/data owner | Chỉ một writer có quyền, hai nhánh được lưu để đối soát |

### 12.2. Routing về primary có thể tạo điểm nghẽn mới

Đưa tất cả read traffic từ nhiều replica về primary có thể làm primary quá tải, tăng thời gian commit và làm outage rộng hơn. Nên:

- Phân loại **read cần dữ liệu vừa ghi** và read cho phép stale theo data contract.
- Dùng route giới hạn theo user/session/tenant, không chuyển mọi request nếu chưa cần.
- Có capacity budget, rate limit và rollback plan.
- Theo dõi DB CPU/IO, connection pool, lock, p95/p99 và ảnh hưởng tới write path.
- Nói rõ với stakeholder khi phải phục vụ ở degraded mode.

Một workaround giảm số người dùng thấy dữ liệu cũ **không tự chứng minh replica đã sửa**.

### 12.3. Không giảm lag bằng cách bỏ dữ liệu

Những hành động nguy hiểm nếu thiếu kế hoạch và quyền:

- Xóa slot để giảm WAL retention rồi làm mất đường replay cần thiết.
- Tăng checkpoint/offset vượt qua message chưa apply.
- Re-seed đè replica mà chưa bảo toàn nhánh có ghi hợp lệ.
- Promote một standby thiếu ghi đã ACK nhưng tuyên bố RPO bằng 0.
- Bật ghi trên node cũ sau failover khi chưa fence/tái tham gia đúng.
- Chạy backfill/replay không idempotency làm trùng giao dịch hoặc đảo trạng thái.
- So sánh hai snapshot lệch thời điểm rồi sửa hàng loạt những “mismatch” giả.

**Containment** như cô lập một read route có thể được thực hiện sớm theo quyền; **repair/rebuild/promote** là quyết định riêng có trade-off lớn và cổng phê duyệt.

## 13. Failover khi replica chưa bắt kịp: quyết định có hậu quả dữ liệu

### 13.1. Điều cần biết trước khi promote

Đánh giá ứng viên theo:

- Vai trò hiện tại, **timeline/epoch** và nguồn WAL.
- Vị trí **receive/flush/replay** của candidate với primary ở consistency point so sánh được.
- Có **ghi đã được ACK ở primary nhưng chưa tới candidate** không, theo commit semantics?
- Những ghi đó có thể phục hồi từ log khác, client journal, outbox hoặc đối tác không?
- RPO cam kết và hậu quả nghiệp vụ của khoảng thiếu có chấp nhận được không?
- Primary cũ đã **fence** hay chưa, tránh hai writer?
- Hạ tầng candidate có đủ capacity, credential, network route và dependency?
- Có plan bảo toàn chứng cứ, rejoin, rollback và đối soát after failover?

Nếu primary đã mất hoàn toàn, không thể luôn xác định chính xác mọi commit chưa nhân bản. Khi đó cần **nêu rõ độ chắc chắn và rủi ro mất ghi**. Không tô đẹp bằng cách ghi “replication lag=0” sau khi đổi primary vì thước đo cũ không còn cùng mốc tham chiếu.

### 13.2. Timeline minh họa

| Thời điểm | Sự kiện | Ý nghĩa |
|---|---|---|
| **10:00** | Primary commit và ACK order 101 | Nguồn có bằng chứng ghi đã được cam kết |
| **10:00:01** | Standby A replay đến trước order 101 | A chưa có ghi mới, có nguy cơ nếu promote ngay |
| **10:00:02** | Primary mất kết nối nhưng chưa chắc đã dừng ghi | Cần xác nhận role/fencing |
| **10:00:05** | Nhóm đề xuất promote A | Phải đối chiếu RPO, khả năng lấy log còn thiếu và quy trình quyền |
| **10:00:20** | Candidate được chọn theo quy trình sau kiểm tra | Chưa tuyên bố mọi ACK đã có ở candidate nếu chưa đối soát |
| **Sau failover** | Client đọc/ghi lại từ primary mới | Kiểm tra các transaction đã ACK, phân kỳ timeline và read-after-write |

Nếu chọn A khi chưa có order 101, order có thể **không xuất hiện sau failover** dù client đã nhận ACK từ primary cũ. Hậu quả là **risk/loss cần đối soát**, không thể chữa bằng việc chỉ chờ A “replay thêm” nếu WAL không có.

### 13.3. Recovery sau failover

- Lưu log của primary cũ, candidate, hệ thống leader election/fencing.
- Xác minh một writer hợp lệ và các client đã route đúng.
- Đối soát tập transaction ACK trong cửa sổ nguy cơ bằng ID/nguồn độc lập.
- Phân biệt dữ liệu cần **replay/merge** với dữ liệu đã được commit lại trên primary mới.
- Xử lý transaction pending/trùng và hậu quả tiền/đối tác có approval.
- Xác minh các replica mới/rejoined trên timeline đúng và data contract.
- Giữ peak severity và timeline quyết định trung thực.

**Không cho node cũ quay lại bằng cách đơn giản start lại dịch vụ** nếu nó chứa nhánh WAL khác; rejoin cần cơ chế tương ứng, backup và sự phê duyệt của database owner.

## 14. Tám tình huống vận hành để luyện phân loại

### Tình huống A — Người dùng không thấy đơn vừa tạo trên read replica

**Quan sát:** API tạo order trả thành công; trang lịch sử đơn đọc standby B và trả “không tìm thấy” trong vài giây.

**Phân loại:** Có thể là **read-after-write visibility lag**. Chưa chứng minh order bị mất.

**Kiểm tra:** Order ID trên source, đường route đọc, version/commit marker, replay progress của B và freshness objective của trang.

**Mitigation:** Đọc nhất quán qua primary/route có version fence nếu capacity và policy cho phép; đánh giá lại UX.

**Recovery:** Người dùng đọc lại thấy đúng order, các nhóm bị ảnh hưởng không còn lỗi read-your-writes, không có duplicate do retry.

### Tình huống B — Standby replay timestamp cũ dù không có transaction mới

**Quan sát:** Giám sát báo “lag 50 phút” vì lấy hiện tại trừ timestamp transaction cuối replay; primary nhàn rỗi.

**Phân loại:** Cảnh báo có thể **dương tính giả về thời gian lag**.

**Kiểm tra:** WAL position trên cùng timeline, số commit thực và receiver health; tách “last commit age” khỏi replication progress.

**Mitigation:** Sửa metric/alert rule phù hợp, không restart standby chỉ để timestamp mới.

**Recovery:** SLI đo hợp lệ qua giai đoạn idle và giai đoạn có ghi, synthetic chứng minh data visibility.

### Tình huống C — Batch lớn làm WAL tạo nhanh hơn khả năng replay

**Quan sát:** Primary phát WAL 80 MB/s trong batch, standby replay khoảng 50 MB/s và gap liên tục tăng.

**Phân loại:** **Replication backlog tăng**, chưa tự động có mất dữ liệu.

**Kiểm tra:** Receive/flush/replay từng node, disk IO, network, query conflict, slot retention và thời gian còn trước deadline.

**Mitigation:** Điều phối giảm batch không trọng yếu/điều chỉnh tài nguyên theo quyền, đảm bảo không mất log.

**Recovery:** Gap giảm và bản sao đạt freshness objective ở tải nghiệp vụ, người dùng không bị ảnh hưởng bởi việc giảm batch.

### Tình huống D — Snapshot primary/standby lệch thời điểm tạo mismatch giả

**Quan sát:** Export lúc 11:00 từ primary và 10:58 từ standby: 2.000 order xuất hiện chỉ ở primary.

**Phân loại:** **Chưa đủ điều kiện kết luận corruption**.

**Kiểm tra:** Mốc consistency, transaction commit time, receive/replay LSN và cùng data contract; có 2 phút ghi hợp lệ nằm giữa không?

**Mitigation:** Không chạy script đồng bộ 2.000 row. Tạo snapshot so sánh nhất quán/cùng watermark, đối chiếu key/version.

**Recovery:** Chênh lệch được giải thích thành expected lag hay mismatch thực; không có dữ liệu sạch bị ghi đè.

### Tình huống E — Logical CDC checkpoint tiến nhưng missing events ở sink

**Quan sát:** Consumer checkpoint tăng, dashboard lag=0, nhưng reconciliation thấy một số order không có trong index.

**Phân loại:** Có thể là **completeness/correctness issue**, không phải chỉ lag.

**Kiểm tra:** Publication filter, schema errors, DLQ, offset semantics, event IDs, idempotency và tập source đã commit.

**Mitigation:** Ngăn skip event không có kiểm soát, bảo toàn DLQ/log, sửa mapping, reprocess có scope và version guard.

**Recovery:** Key sets và invariant khớp nguồn đúng, read model đáp ứng freshness objective và query của người dùng đúng.

### Tình huống F — Failover candidate có lag nhỏ nhưng thiếu giao dịch trọng yếu

**Quan sát:** Candidate chỉ sau primary vài commit, nhưng một commit đó là thanh toán giá trị lớn đã được ACK.

**Phân loại:** **Durability/failover risk lớn** dù lag kỹ thuật nhỏ.

**Kiểm tra:** Commit semantics, LSN/timeline, transaction IDs, nguồn thanh toán độc lập, khả năng phục hồi log và RPO.

**Mitigation:** Thực hiện quyết định failover theo quyền và trade-off được ghi; không promote theo ngưỡng byte duy nhất.

**Recovery:** Đối soát đúng giao dịch, xử lý pending/mất/trùng, một writer hợp lệ và dữ liệu đúng trên đường phục vụ mới.

### Tình huống G — Primary cũ vẫn ghi sau khi promote replica

**Quan sát:** Hai node đều nhận ghi từ một phần ứng dụng do network partition; nhiều record có version khác nhau.

**Phân loại:** **Split-brain/data divergence** với nguy cơ phá dữ liệu, không phải replication lag thông thường.

**Kiểm tra:** Leader/epoch/fencing, routing, timeline, tập transaction trên từng nhánh và hệ quả nghiệp vụ.

**Mitigation:** Kích hoạt quy trình ngăn hai writer theo thẩm quyền, bảo toàn chứng cứ ở cả hai bên; không ép đồng bộ một chiều thiếu kiểm tra.

**Recovery:** Chỉ định nguồn chuẩn, hợp nhất/correction có kiểm soát, xác minh data invariants và một đường ghi ổn định.

### Tình huống H — Query báo cáo kéo dài chặn replay trên standby

**Quan sát:** Truy vấn lớn giữ snapshot trên hot standby; WAL đến liên tục nhưng replay lag tăng, read query khác thấy dữ liệu cũ.

**Phân loại:** **Replay contention/standby conflict** có tác động freshness.

**Kiểm tra:** Receive−replay gap, recovery conflict counters, thời gian query, cấu hình standby và yêu cầu báo cáo.

**Mitigation:** Chủ báo cáo/DBA cân nhắc dời workload hoặc cơ chế quản lý truy vấn theo policy; không kill query không rõ tác động.

**Recovery:** Report có phương án phù hợp, replica bắt kịp và read SLI theo tenant đạt yêu cầu.

## 15. Truyền thông khi chưa biết bản sao “chậm” hay “sai”

### 15.1. Không dùng nhãn khẳng định vượt chứng cứ

| Chưa nên nói | Cách diễn đạt có căn cứ |
|---|---|
| “Dữ liệu của khách hàng đã mất” khi replica chưa thấy order | “Một đường đọc đang trả dữ liệu chậm hơn nguồn; đang đối chiếu trạng thái ghi đã được xác nhận” |
| “Lag bằng 0 nên dữ liệu đúng” | “Tiến độ sao chép đã bắt kịp theo metric hiện tại; đang xác minh giá trị nghiệp vụ và tính đầy đủ” |
| “Đã mất 10 phút dữ liệu” từ last replay timestamp | “Timestamp commit cuối replay cách đây 10 phút; chưa đủ kết luận chênh lệch dữ liệu vì chưa kiểm tra commit mới” |
| “Failover an toàn tuyệt đối vì chỉ chậm vài byte” | “Đang kiểm tra những commit đã ACK và RPO của candidate trước quyết định failover” |
| “Đã khôi phục sau promote” khi chưa đối soát | “Primary mới đang phục vụ; đang xác minh transaction consistency và tác động tồn dư sau failover” |
| “Hai bản sao sai khác nhau” từ hai snapshot khác giờ | “Phép đối chiếu hiện chưa cùng consistency point; đang lấy bằng chứng tương đương trước khi kết luận” |

### 15.2. Mẫu cập nhật incident

> **14:20 ICT — Read replica vùng Đông có độ mới suy giảm**
>
> **Đã xác nhận:** API đọc lịch sử đơn đang được route tới standby B; một nhóm order đã được primary ACK chưa xuất hiện trên đường đọc này trong cửa sổ 14:12–14:18. Receive/replay progress của B thấp hơn primary theo cùng lineage đang được xác minh.
>
> **Chưa rõ:** Có commit đã ACK nào không còn ở nguồn chuẩn không; cache phía API có góp phần làm dữ liệu cũ không; ảnh hưởng của batch tiếp theo.
>
> **Mitigation:** Hạn chế các đọc cần read-your-writes về tuyến đã kiểm chứng, theo dõi capacity; chưa promote/rebuild standby.
>
> **Đầu việc:** DBA kiểm tra sender/receiver/replay và WAL retention; app owner xác minh route; data owner đối soát order IDs; IC đánh giá severity theo tác động thực.
>
> **Cập nhật tiếp:** Sau đối soát mốc commit và đo freshness end-to-end trong nhóm khách hàng bị ảnh hưởng.

Bản tin bên ngoài cần tập trung vào **chức năng nào hiển thị chưa cập nhật và thời điểm dự kiến của lần cập nhật thông tin**, không phát ngôn về mất dữ liệu nếu chưa có chứng cứ. Với tiền, dữ liệu nhạy cảm và quyền truy cập sai, thông tin ra ngoài phải được người có quyền phê duyệt theo quy trình.

## 16. Mẫu runbook và hồ sơ bằng chứng

### 16.1. YAML incident record minh họa

Đây là **mẫu học tập**, không phải schema hoặc chính sách sản xuất:

```yaml
incident_id: INC-REPLICATION-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: investigating

classification:
  severity_current: "Theo policy của tổ chức"
  confidence: medium
  peak_severity: "Lưu sau quyết định theo policy"

data_contract:
  source_of_truth: primary-transaction-db
  consumer: orders-read-api
  freshness_objective: "Theo yêu cầu nghiệp vụ"
  read_your_writes_required: true

topology:
  primary: "primary-a"
  replica_under_review: "standby-b"
  replication_type: physical_streaming
  source_timeline: "Đang xác minh"
  target_timeline: "Đang xác minh"
  read_route: "East region orders history"

lag_evidence:
  observed_at: "14:20 ICT"
  primary_wal_position: "Evidence reference"
  standby_receive_lsn: "Evidence reference"
  standby_flush_lsn: "Evidence reference"
  standby_replay_lsn: "Evidence reference"
  byte_gap: "Đo nếu cùng timeline và đủ mẫu"
  replay_timestamp: "Không dùng đơn lẻ để tính lag"
  receiver_health: "Đang xác minh"
  telemetry_freshness: "Cần đối chiếu dashboard"

consistency:
  comparison_point: "Chưa đủ điều kiện kết luận"
  confirmed_stale_entities: 42
  confirmed_missing_after_catchup: unknown
  confirmed_content_mismatch: unknown
  source_acknowledged_transactions: "Đang đối soát"
  failover_rpo_risk: "Đang đánh giá"

response:
  incident_commander: ic-oncall
  replication_owner: db-oncall
  application_owner: orders-oncall
  data_owner: orders-data-owner
  mitigation: "Route đọc cần nhất quán qua đường đã xác minh"
  promotion_authorized: false
  rebuild_authorized: false
  next_review: "Sau khi xác minh timeline và consistency point"

recovery_gates:
  user_reads_fresh: pending
  snapshots_comparable: pending
  entity_versions_reconciled: pending
  wal_or_cdc_backlog_safe: pending
  failover_risk_assessed: pending
  residual_work_owned: pending
```

Không ghi mật khẩu, token hay dữ liệu khách hàng thô vào hồ sơ phổ biến rộng. Với incident thật cần dấu thời gian tuyệt đối có timezone, ID bằng chứng, quyền phê duyệt và định nghĩa chính xác của mỗi chỉ số.

### 16.2. Mã giả quá trình điều tra

```text
impact = measure_user_reads_and_business_deadlines()
topology = identify_primary_replicas_routes_and_timelines()

if not topology.has_comparable_lineage:
    record_unknown_lag_comparison()
    escalate_to_database_owner_before_failover()

lag = observe_sender_receiver_flush_replay_and_cdc_progress()

if lag.is_increasing:
    locate_sender_network_receiver_or_apply_bottleneck()
    protect_wal_retention_and_replication_evidence()

if business_values_differ:
    establish_source_of_truth_and_consistency_point()
    compare_keys_versions_digests_and_business_invariants()

    if difference_explained_by_expected_lag:
        mitigate_read_visibility_per_contract()
    else:
        preserve_both_snapshots_and_investigate_divergence()
        do_not_merge_or_rebuild_without_authorization()

if failover_considered:
    verify_fencing_timelines_acknowledged_commits_and_rpo()
    request_authorized_decision_with_tradeoffs()

verify_user_outcome_correctness_freshness_and_stability()
record_current_and_peak_severity_by_policy()
update_communication_owners_and_next_review()
```

Mã giả không chạy một thao tác production nào; “lag=0” không tự kích hoạt promotion hay resolved.

## 17. Cổng xác nhận khôi phục và bảo vệ dữ liệu

### 17.1. Sáu điều kiện cần kiểm tra

| Cổng | Bằng chứng cần có |
|---|---|
| **G1 — Topology và quyền ghi** | Có một writer hợp lệ, node/route/timeline rõ; node cũ được fence/rejoin đúng nếu có failover |
| **G2 — Replication tiến triển** | Receive/flush/replay hoặc CDC/apply đã bắt kịp mốc phù hợp; không còn backlog tăng ngoài khả năng xử lý |
| **G3 — Freshness người dùng** | Các nhóm từng lỗi đọc đúng phiên bản, đúng hạn theo data contract; read-after-write đáp ứng nếu được yêu cầu |
| **G4 — Correctness/completeness** | Key sets, versions và business invariants trên cùng consistency point được đối soát, không có mismatch chưa quản lý |
| **G5 — Durability/RPO** | Các commit đã ACK trong cửa sổ sự cố được đối chiếu hoặc có quyết định xử lý mất/trùng với owner và phê duyệt |
| **G6 — Stability và handoff** | Capacity, WAL retention, slots, network, replay/CDC và các tác vụ tồn dư có owner, trigger gọi lại, truyền thông nhất quán |

Không phải mọi incident đều cần rebuild toàn bộ replica trước khi đóng; tổ chức có thể cho phép chuyển remediation dài hạn sang công việc riêng. Nhưng **tác động còn lại, rủi ro dữ liệu và quyền sở hữu** phải được ghi, không được gọi “replication khỏe” chỉ vì tiến độ hiện tại trông tốt.

### 17.2. Điều kiện đánh giá lại severity

- **Nâng mức** nếu phát hiện loss của commit đã ACK, split-brain, dữ liệu sai quyền, phạm vi lớn hơn, hoặc rủi ro RPO vượt chấp nhận theo policy.
- **Giữ mức** khi metric lag giảm nhưng chưa chứng minh người dùng thấy dữ liệu đúng, hoặc còn transaction pending chưa đối soát.
- **Hạ tác động hiện tại/chuyển monitoring** khi đường đọc và dữ liệu đã được kiểm chứng theo chính sách, không chỉ sau lệnh restart.
- **Giữ peak severity** trong lịch sử incident nếu tổ chức yêu cầu, kể cả khi dịch vụ đã trở lại bình thường.

### 17.3. Trigger tái escalation

- Replica tụt sau trở lại khi batch hoặc peak traffic chạy.
- WAL retention/slot khiến primary thiếu disk hoặc nguy cơ không replay được.
- Read-after-write sai trở lại ở một region/tenant.
- CDC DLQ hoặc version conflict tăng, dù lag metric vẫn thấp.
- Failover/rejoin tạo thêm một writer hoặc dữ liệu mới phân kỳ.
- Mất telemetry freshness/coverage, không còn chứng minh được an toàn.
- RPO/transaction reconciliation phát hiện giao dịch mất hoặc trùng.

## 18. Diễn tập, postmortem không đổ lỗi và cải tiến runbook

### 18.1. Năm bài diễn tập

**Diễn tập A — Timestamp replay cũ:** Primary không ghi một giờ, alert báo “lag 60 phút”. Nhóm phải phân biệt age của last commit với replay gap thực, kiểm tra LSN và chất lượng cảnh báo.

**Diễn tập B — Read-your-writes thất bại:** Người dùng vừa tạo đơn nhưng replica trả “not found”. Nhóm xác định source, read route, version fence và cách mitigation không làm quá tải primary.

**Diễn tập C — Failover thiếu vài commit:** Primary mất kết nối, candidate thiếu một số WAL đã ACK. Nhóm đánh giá RPO, fencing, lineage và xử lý giao dịch không có trên candidate; không đưa ra kết luận “zero loss” thiếu chứng cứ.

**Diễn tập D — Logical consumer lag bằng 0 nhưng dữ liệu sai:** Replay đã skip một số event không tương thích schema. Nhóm phải phát hiện bằng key/version reconciliation, bảo vệ DLQ và sửa có kiểm soát.

**Diễn tập E — Hai primary sau network partition:** Hai vùng nhận ghi riêng rồi kết nối lại. Nhóm phải kích hoạt quyền ngăn split-brain, lưu hai nhánh và đề xuất reconciliation có chủ dữ liệu duyệt.

### 18.2. Câu hỏi postmortem

- Alert lag có phân biệt **byte progress, replay timestamp, độ mới người dùng và business correctness** không?
- Vì sao không biết route đọc đã đi tới replica nào?
- Có **source of truth, consistency point và quyền quyết định failover** được định nghĩa rõ?
- Physical/logical replication có chạy trên cùng timeline hoặc filter/transform được kiểm chứng?
- Có giám sát slot, WAL retention, receiver health, replay conflict và catch-up trend?
- Có kiểm thử **read-your-writes**, monotonic read và business freshness theo từng region/tenant?
- Vì sao đối soát dữ liệu chỉ chạy sau khi người dùng báo sai?
- Một thao tác promote/rebuild/replay có thể ghi đè dữ liệu lành hoặc tạo duplicate không?
- Hệ thống có **writer fencing và quy trình rejoin** đã diễn tập?
- Người trực có hiểu giới hạn `pg_last_xact_replay_timestamp()` và các thống kê `NULL`?
- Postmortem có ghi **độ trễ phát hiện, quyết định, truyền thông**, cũng như điều kiện tổ chức khiến xử lý bị chậm không?

Đầu ra nên là cải tiến có **owner, hạn và tiêu chí nghiệm thu**: dashboard per-replica/partition, freshness SLI, query theo transaction ID, topology inventory, standby conflict monitoring, WAL retention guardrail, safe failover simulation, reconciliation tooling và incident runbook. Mục tiêu là sửa hệ thống, không đổ lỗi cho người trực bằng thông tin chỉ biết sau incident.

## 19. Checklist ứng cứu replication lag và khác biệt dữ liệu

- [ ] Đã xác định **source of truth, kiểu replication, primary/standby, read route và các node đang mất kết nối**.
- [ ] Đã phân biệt **physical streaming, logical/CDC và projection/cache** theo data contract.
- [ ] Đã ghi **lag theo receive/write/flush/replay** hoặc capture/apply, không chỉ một timestamp.
- [ ] Đã so byte/LSN **chỉ trên cùng lineage/timeline hợp lệ**; không quy đổi byte gap thành giây một cách máy móc.
- [ ] Không suy **last replay commit timestamp cũ** là lag nếu primary không phát sinh ghi.
- [ ] Đã kiểm tra độ tươi telemetry, `NULL`, kết nối receiver và các replica không xuất hiện trên dashboard.
- [ ] Đã phân tổ theo **node, region, tenant, shard/partition, subscription và user journey**.
- [ ] Đã đo **read-after-write visibility**, freshness objective và hậu quả nghiệp vụ, không chỉ metric DB.
- [ ] Đã thiết lập **consistency point và snapshot tương đương** trước khi gọi hai bản sao lệch dữ liệu.
- [ ] Đã đối chiếu **key sets, entity versions, digest và business invariants**; không chỉ so COUNT.
- [ ] Đã phân biệt **expected lag, missing, wrong value, duplicate và split-brain divergence**.
- [ ] Đã kiểm tra **WAL retention, replication slot, sender/receiver/replay conflict, CDC/DLQ và checkpoint**.
- [ ] Không xóa slot, skip offset, rebuild hoặc promote thiếu đánh giá dữ liệu và quyền phê duyệt.
- [ ] Khi failover, đã kiểm tra **commit ACK, candidate progress, fencing, RPO/RTO, timeline và transaction reconciliation**.
- [ ] Nếu route đọc về primary, đã kiểm tra **capacity và phạm vi đọc cần nhất quán**.
- [ ] Các workstream **IC, DBA, app owner, data owner, business/security, comms** có người phụ trách.
- [ ] Thông báo phân biệt **đã xác nhận, nguy cơ có căn cứ và điều chưa biết**, có mốc cập nhật.
- [ ] Sau mitigation, đã xác minh **freshness, correctness, completeness, durability và ổn định** qua đường người dùng.
- [ ] Có owner/hạn cho dữ liệu tồn dư, trigger tái escalation và postmortem không đổ lỗi.

**Ghi nhớ:** Đánh giá replication không phải chỉ là đọc một con số “lag”. Hãy xác định **nguồn chuẩn, điểm commit, tiến độ vận chuyển/áp dụng, snapshot so sánh và hành trình người dùng**. Một bản sao chậm có thể bắt kịp; một bản sao đã phân kỳ không thể chữa bằng chờ thêm. Quyết định tốt bảo toàn log và dữ liệu lành, tránh failover/replay vội, rồi xác nhận rằng người dùng không chỉ **thấy dữ liệu mới**, mà còn **thấy dữ liệu đúng**.
