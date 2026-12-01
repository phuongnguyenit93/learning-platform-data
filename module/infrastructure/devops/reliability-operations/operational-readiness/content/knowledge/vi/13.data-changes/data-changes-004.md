# Ước lượng thời gian, khóa và tải phát sinh khi chạy migration

Migration dữ liệu hoặc schema có thể ảnh hưởng trực tiếp đến dịch vụ đang phục vụ production. Một câu lệnh thay đổi vài triệu bản ghi có thể chạy trong vài giây ở môi trường thử nghiệm nhưng kéo dài hàng giờ khi dữ liệu lớn hơn, index khác biệt hoặc traffic đồng thời tạo thêm cạnh tranh. Một thao tác DDL có thể chờ metadata lock; một batch update có thể tạo nhiều transaction log, làm replica tụt lại hoặc khiến connection pool cạn. Vì vậy, trước khi triển khai cần ước lượng thời gian, hiểu loại khóa sẽ phát sinh và xác định ngân sách tải mà migration được phép sử dụng.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, chuẩn bị migration an toàn là một phần của việc đánh giá khả năng vận hành trước production. Module tập trung vào quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; do đó kế hoạch migration cần cho thấy dịch vụ vẫn đáp ứng được nhu cầu quan trọng trong lúc dữ liệu thay đổi, có thể dừng và tiếp tục, và có cách xử lý khi thời gian hoặc tác động vượt dự kiến. Operational Readiness Review (ORR) cần xem được phép tính, kết quả thử nghiệm, giới hạn concurrency, kế hoạch quan sát và quyết định rollback/forward-fix.

Không có một con số thời gian hoặc một mức khóa áp dụng cho mọi database. Hành vi phụ thuộc database engine và version, storage, schema, index, isolation level, câu lệnh, transaction size, replication topology, workload đồng thời và cấu hình. Các ví dụ dưới đây là phương pháp lập kế hoạch; phải xác minh semantics trên đúng nền tảng production trước khi phê duyệt.

## 1. Xác định phạm vi migration trước khi ước lượng

Trước hết, mô tả chính xác migration sẽ thay đổi gì và vì sao. “Chạy script cập nhật dữ liệu” chưa đủ để đánh giá rủi ro.

### 1.1. Phân loại thay đổi

| Loại migration | Ví dụ | Tác động cần đánh giá |
|---|---|---|
| Schema DDL | Thêm cột, đổi kiểu, tạo index, đổi constraint | Metadata/table lock, rewrite table, catalog work, disk và replication |
| Data backfill | Tính và điền giá trị cho bản ghi cũ | Row lock, transaction log, CPU, I/O, cache và replication lag |
| Data transformation | Chuẩn hóa trạng thái, mã hóa/đổi định dạng, tách bảng | CPU, read/write amplification, consistency và tính đúng dữ liệu |
| Data cleanup | Xóa bản ghi hết hạn, gộp duplicate, sửa orphan | Lock, vacuum/purge/undo, log volume và ảnh hưởng query |
| Index/constraint build | Tạo index hoặc xác thực constraint | I/O, CPU, lock phase, disk space và query plan |
| Partition operation | Tạo, attach, detach hoặc chuyển partition | Metadata lock, catalog, index/constraint và thời điểm cutover |
| Cross-system migration | Chuyển dữ liệu sang service/store mới | Network, dual-write, ordering, reconciliation và cutover |

Một release có thể chứa nhiều loại thay đổi. Tách chúng thành các bước có thể quan sát và dừng độc lập thay vì gom thành một transaction hoặc một cửa sổ deploy lớn.

### 1.2. Thu thập thông tin đầu vào

Hồ sơ đầu vào nên gồm:

- Database engine, version, topology, storage class và cấu hình liên quan.
- Bảng, partition, cột, index, constraint, trigger và foreign key bị ảnh hưởng.
- Số hàng, kích thước dữ liệu, kích thước index và tốc độ tăng trưởng hiện tại.
- Phân phối giá trị: null, trạng thái, độ dài dữ liệu, tỷ lệ bản ghi cần thay đổi.
- Query workload trên bảng trong giờ bình thường và peak.
- Số connection, transaction rate, CPU, I/O, lock wait và replication lag nền.
- Các job, batch, backup, vacuum/purge hoặc tác vụ bảo trì trùng thời điểm.
- Yêu cầu downtime, mức gián đoạn chấp nhận được và deadline nghiệp vụ.
- Khả năng rollback, forward-fix, restore và thời gian phục hồi dự kiến.

Đếm số hàng thôi chưa đủ. Một bảng 20 triệu hàng có thể có 2 triệu hàng cần cập nhật; một bảng nhỏ nhưng có index lớn, foreign key phức tạp hoặc traffic ghi cao có thể khó migration hơn. Dùng số liệu thống kê gần thời điểm triển khai và ghi thời điểm thu thập.

### 1.3. Xác định phạm vi tác động

Vẽ luồng ứng dụng sử dụng bảng/cột sẽ thay đổi. Xác định API, worker, report, CDC consumer, replica reader, ETL, dashboard và hệ thống ngoài có phụ thuộc. Nếu đổi semantics của cột, cần tìm cả nơi đọc và ghi, không chỉ service sở hữu database.

Ghi rõ:

- Bảng/partition và tập bản ghi mục tiêu.
- Các index, constraint và trigger có thể được thực thi.
- Query/transaction đang sử dụng cùng tài nguyên.
- Service và team owner.
- Region/replica và data consumer bị ảnh hưởng.
- Các điều kiện dừng nếu SLI hoặc capacity vượt ngưỡng.

## 2. Ước lượng thời gian migration

Ước lượng thời gian cần dựa trên lượng công việc thực tế và tốc độ xử lý đo được trong điều kiện gần production. Một phép chia đơn giản là điểm bắt đầu, không phải cam kết thời gian.

### 2.1. Ước lượng theo số bản ghi và throughput

Với migration xử lý theo hàng, có thể dùng:

\[
T_{base}=\frac{N}{R_{effective}}
\]

Trong đó:

- `N` là số bản ghi thực sự cần xử lý.
- `R_effective` là throughput ổn định đã đo, tính bằng bản ghi/giây.
- `T_base` là thời gian xử lý lý thuyết, tính bằng giây.

Ví dụ, cần backfill 18 triệu bản ghi. Benchmark trên bản sao dữ liệu tương đương cho thấy job xử lý ổn định 6.000 bản ghi/giây khi giữ latency dịch vụ trong ngưỡng. Thời gian cơ sở là:

\[
18.000.000/6.000=3.000\text{ giây}\approx50\text{ phút}
\]

Đây chưa phải cửa sổ migration cuối cùng. Cần cộng thời gian khởi tạo, kiểm tra, pause/resume, batch commit, retry, replication catch-up, validation và các giai đoạn cutover. Throughput cũng có thể giảm khi dữ liệu phân bố khác, cache lạnh hoặc traffic production tăng.

### 2.2. Dùng throughput hiệu dụng thay vì tốc độ tối đa

`R_effective` nên là tốc độ duy trì được trong giới hạn tài nguyên đã phê duyệt, không phải tốc độ cao nhất đạt được trong một lần benchmark. Đo trong một khoảng đủ dài để thấy checkpoint, commit, log flush, index maintenance và dao động tải.

Với một migration có nhiều bước tuần tự:

\[
T_{total}=T_{prepare}+T_{scan}+T_{transform}+T_{write}+T_{validate}+T_{catchup}+T_{cutover}
\]

Một số bước có thể chạy song song, nhưng không nên trừ thời gian một cách tùy tiện. Ghi rõ dependency giữa các bước và bước nào là critical path. Nếu validation chỉ bắt đầu sau khi backfill hoàn tất, hai thời gian phải cộng; nếu index build chạy song song nhưng cạnh tranh I/O, throughput của cả hai có thể giảm.

### 2.3. Tính theo batch

Với batch size `B`, tổng số batch gần đúng là:

\[
K=\left\lceil\frac{N}{B}\right\rceil
\]

Nếu mỗi batch mất trung bình `t_batch` giây, thời gian cơ sở:

\[
T_{batch}=K\times t_{batch}
\]

Ví dụ, 2.400.000 bản ghi, batch 4.000 bản ghi và thời gian trung bình mỗi batch 1,8 giây tạo ra 600 batch, tương đương 1.080 giây hay 18 phút thời gian chạy cơ sở. Phép tính cần bổ sung thời gian nghỉ giữa batch, retry, commit overhead, checkpoint và validation.

Batch size lớn giảm số lần commit nhưng làm transaction dài hơn, giữ lock lâu hơn, tạo burst log lớn hơn và tăng chi phí rollback. Batch nhỏ giảm thời gian giữ lock và dễ dừng/tiếp tục hơn, nhưng tăng overhead, số round trip và số commit. Chọn batch bằng thử nghiệm, không dựa vào một giá trị quen dùng.

### 2.4. Ước lượng theo kích thước dữ liệu và I/O

Nếu migration đọc `D_read` byte và ghi `D_write` byte, throughput I/O hiệu dụng bị giới hạn bởi storage, index update, log và workload đang chạy. Một ước lượng sơ bộ:

\[
T_{io}\geq\frac{D_{read}+D_{write}+D_{log}}{BW_{effective}}
\]

Trong đó `BW_effective` là băng thông hiệu dụng dành cho migration sau khi trừ phần sử dụng của workload khác. Công thức này chỉ cho giới hạn gần đúng; random I/O, fsync, page split, index maintenance và write amplification có thể làm thời gian thực tế dài hơn đáng kể.

Với DDL tạo index, kích thước dữ liệu đầu vào không phải yếu tố duy nhất. Cần xem số cột, độ rộng key, sort/build strategy, số partition, concurrent write và disk space tạm thời. Dùng kết quả benchmark trên dữ liệu có phân phối tương tự.

### 2.5. Đưa độ bất định vào ước lượng

Không báo một con số đơn nếu dữ liệu đầu vào chưa chắc chắn. Có thể lập ba kịch bản:

| Kịch bản | Giả định | Cách sử dụng |
|---|---|---|
| Optimistic | Dữ liệu, cache và tải gần điều kiện benchmark thuận lợi | Tham khảo mức tốt nhất, không dùng làm cam kết duy nhất |
| Expected | Tải và phân phối dữ liệu đại diện, có overhead thông thường | Cơ sở lập lịch |
| Conservative | Peak traffic, throughput giảm, retry/catch-up và headroom lớn hơn | Cơ sở xác định cửa sổ, deadline và điều kiện dừng |

Ghi cả nguồn số liệu, thời điểm benchmark, kích thước mẫu, độ biến động và phần dự phòng. Nếu migration có deadline cứng, cần một stop/rollback point trước khi vượt quá cửa sổ an toàn.

## 3. Hiểu các loại khóa và tác động của chúng

Khóa (lock) là cơ chế điều phối truy cập đồng thời để bảo vệ dữ liệu hoặc metadata. Không phải mọi migration đều khóa toàn bộ bảng, nhưng cũng không thể suy ra “online” nghĩa là không có lock.

### 3.1. Các loại khóa thường gặp

| Loại khóa | Mục đích | Tác động có thể có |
|---|---|---|
| Row/record lock | Bảo vệ hàng đang được cập nhật/xóa | Transaction khác cập nhật cùng hàng phải chờ hoặc deadlock |
| Page lock | Bảo vệ một page dữ liệu trong một số engine/operation | Các hàng khác cùng page có thể bị ảnh hưởng tùy engine |
| Table lock | Bảo vệ một phần hoặc toàn bộ bảng | DML/DDL khác có thể bị chặn tùy lock mode |
| Metadata lock | Bảo vệ metadata/schema object | DDL có thể chờ transaction đang dùng bảng; query mới có thể bị xếp hàng phía sau |
| Predicate/range lock | Bảo vệ điều kiện hoặc khoảng dữ liệu theo isolation/engine | Có thể chặn insert/update trong range và tăng deadlock |
| Advisory/application lock | Đồng bộ logic do ứng dụng định nghĩa | Có thể chặn workflow nếu lock scope hoặc timeout không hợp lý |
| Schema/catalog lock | Bảo vệ cấu trúc metadata | Có thể ảnh hưởng DDL, planning hoặc thao tác catalog |

Tên, granularity và semantics lock khác nhau giữa PostgreSQL, MySQL/InnoDB, SQL Server, Oracle và các hệ thống phân tán. Một engine có thể dùng MVCC cho đọc nhưng vẫn cần lock cho ghi hoặc DDL. Phải kiểm tra tài liệu và quan sát đúng engine/version, isolation level và câu lệnh sẽ chạy.

### 3.2. Lock duration và lock wait

Rủi ro không chỉ là loại lock mà còn là thời gian giữ lock và số transaction đang chờ. Một transaction cập nhật ít hàng nhưng giữ lock trong lúc gọi network hoặc chờ operator có thể chặn luồng khác lâu hơn một batch lớn chạy nhanh.

Theo dõi:

- Thời gian từ khi lấy lock đến khi commit/rollback.
- Số session đang chờ và tuổi của lock wait lâu nhất.
- Blocking session và blocked session.
- Deadlock count và victim transaction.
- Transaction age và idle-in-transaction session.
- Lock timeout và statement timeout.
- Query latency của workload bị ảnh hưởng.

Nếu một migration tạo chuỗi blocker, các query mới có thể xếp hàng phía sau dù bản thân chúng không cần lock xung đột trực tiếp. Đây là lý do cần theo dõi cả wait queue và query latency, không chỉ số lock đang giữ.

### 3.3. DDL và metadata lock

Một số thao tác DDL cần lock mạnh hoặc metadata lock trong một giai đoạn. DDL có thể chờ transaction dài đang truy cập bảng; trong thời gian chờ, request DDL có thể tạo hàng đợi khiến các query mới bị ảnh hưởng. Một thao tác được quảng bá là online/concurrent thường vẫn có các phase cần lock ngắn hoặc có yêu cầu đặc biệt.

Trước khi chạy DDL, xác minh:

- Lock mode từng phase và thời điểm lấy lock.
- Transaction nào có thể giữ metadata/table lock lâu.
- Thao tác có rewrite/copy table hoặc build index không.
- Có cho phép concurrent DML trong lúc build không.
- Điều kiện timeout, cancel và cleanup khi thất bại.
- Ảnh hưởng đến replica, CDC, backup và schema-dependent application.

Không dựa vào tên tùy chọn `ONLINE`, `CONCURRENTLY` hoặc `INSTANT` mà không kiểm tra giới hạn phiên bản, loại bảng, kiểu index, constraint và trường hợp fallback. Một thao tác có thể online với một loại thay đổi nhưng cần lock mạnh với loại khác.

## 4. Transaction size, isolation và deadlock

### 4.1. Transaction dài

Transaction dài có thể giữ row lock, metadata lock hoặc snapshot lâu; làm tăng version retention, undo/WAL pressure và cản trở vacuum/purge/cleanup tùy engine. Nếu transaction bị rollback sau khi đã xử lý lượng lớn dữ liệu, thời gian rollback cũng có thể đáng kể.

Với backfill lớn, ưu tiên transaction theo batch nếu semantics cho phép. Commit mỗi batch giúp giải phóng lock và giới hạn lượng công việc phải rollback. Tuy nhiên, chia batch làm thay đổi atomicity: hệ thống có thể quan sát trạng thái partial migration. Ứng dụng phải tương thích với dữ liệu đang ở trạng thái chuyển tiếp.

### 4.2. Isolation level

Isolation level quyết định những bất thường đọc/ghi nào được ngăn chặn và loại lock/version behavior được sử dụng. Không tự ý giảm isolation chỉ để migration nhanh hơn. Trước khi thay đổi, xác định invariant nghiệp vụ, read/write pattern và tác động đến transaction ứng dụng.

Một migration chỉ đọc rồi cập nhật có thể gặp dữ liệu thay đổi giữa hai bước. Dùng snapshot/version check, điều kiện cập nhật có kiểm soát hoặc transaction isolation phù hợp để tránh ghi đè dữ liệu mới. Nếu có optimistic concurrency, xử lý conflict như một kết quả dự kiến chứ không retry vô hạn.

### 4.3. Deadlock

Deadlock xảy ra khi các transaction giữ tài nguyên mà transaction khác cần theo một vòng chờ. Migration chạy nhiều worker cập nhật các hàng theo thứ tự khác với ứng dụng có thể làm tăng khả năng deadlock.

Giảm rủi ro bằng cách:

- Xử lý khóa theo thứ tự ổn định, chẳng hạn theo primary key.
- Giữ transaction ngắn và phạm vi update nhỏ.
- Tránh gọi network hoặc chờ bên ngoài khi đang giữ transaction.
- Giới hạn concurrency của migration.
- Bắt và phân loại deadlock; retry transaction đã rollback bằng backoff/jitter nếu thao tác idempotent.
- Theo dõi deadlock rate và workload bị ảnh hưởng.

Không coi deadlock retry thành công là bằng chứng migration an toàn nếu số lần deadlock tăng liên tục hoặc query người dùng bị ảnh hưởng.

## 5. Tính tải phát sinh ngoài câu lệnh chính

Migration tạo ra nhiều công việc phụ ngoài việc đọc và ghi bản ghi mục tiêu.

| Nguồn tải | Cơ chế phát sinh | Tín hiệu cần theo dõi |
|---|---|---|
| CPU | Transform, sort, index build, checksum, compression | CPU usage, run queue, throttling |
| Storage read | Scan bảng/index, sort, lookup và validation | Read IOPS, throughput, latency, cache hit |
| Storage write | Row update, page split, index maintenance, temp file | Write IOPS, fsync latency, disk queue, free space |
| Transaction log | WAL/binlog/redo/undo hoặc log tương đương | Log generation rate, log disk, flush latency |
| Replication/CDC | Chuyển log và apply thay đổi ở replica/consumer | Replication lag, apply rate, slot/log retention |
| Network | Đọc/ghi dữ liệu qua client, replica hoặc hệ thống ngoài | Bandwidth, retransmit, connection saturation |
| Memory/cache | Buffer pool, sort/hash, page cache và application heap | Memory pressure, cache eviction, GC, temp spill |
| Lock manager | Lock acquisition, wait queue và deadlock detection | Lock wait, blocked session, deadlock |
| Application | Connection pool, thread, retry và queue | Pool wait, thread queue, rejected task, retry rate |
| Downstream | CDC consumer, search index, analytics và event handler | Consumer lag, queue age, processing failure |

Một backfill có thể hoàn thành nhanh trên primary nhưng tạo log nhiều đến mức replica mất hàng giờ để bắt kịp. Một index build có thể không block DML đáng kể nhưng chiếm I/O khiến query latency tăng. Capacity review phải xem cả tác động gián tiếp.

## 6. Ước lượng lock và tải bằng thử nghiệm

Ước lượng trên giấy giúp chọn thiết kế ban đầu; thử nghiệm trên dữ liệu và topology tương đương mới cho thấy tác động thực tế.

### 6.1. Chuẩn bị môi trường benchmark

Môi trường thử nghiệm nên gần production về:

- Engine/version, extension và cấu hình transaction.
- Schema, index, constraint, trigger và partition.
- Số hàng, kích thước row, phân phối dữ liệu và tỷ lệ cần thay đổi.
- Storage class, IOPS/throughput và memory.
- Replication/CDC topology và retention.
- Application traffic mix và các query cạnh tranh.
- Connection pool, migration concurrency và batch size.

Nếu không thể sao chép dữ liệu production, tạo dữ liệu tổng hợp có phân phối tương đương và giữ nguyên các đặc tính ảnh hưởng đến query plan, index selectivity và row width. Ghi rõ khác biệt còn lại.

### 6.2. Đo baseline trước migration

Thu thập baseline trong một cửa sổ đại diện:

- p50/p95/p99 latency và success/error rate của API quan trọng.
- Query latency, transaction rate và active session.
- CPU, memory, IOPS, storage latency và network.
- Connection pool usage và pending acquire.
- Lock wait, deadlock, long-running transaction.
- Replication lag, WAL/binlog generation và disk free space.
- Queue lag của CDC/consumer.

Không có baseline thì khó biết migration tạo ra bao nhiêu overhead hoặc hệ thống vốn đã gần saturation.

### 6.3. Chạy thử theo các mức concurrency

Thử nhiều mức batch size/concurrency có giới hạn. Với mỗi lần, ghi throughput, p95/p99, lock wait, DB CPU/I/O, log generation và replication lag. Tìm vùng mà throughput tăng nhưng SLI của ứng dụng vẫn nằm trong ngưỡng và dependency còn headroom.

Không chọn mức concurrency chỉ vì migration hoàn tất nhanh nhất. Nếu tăng worker từ 2 lên 8 làm throughput tăng 15% nhưng p99 API tăng gấp đôi và replica lag vượt giới hạn, mức 8 không phù hợp.

### 6.4. Thử điều kiện bất lợi

Mô phỏng hoặc kiểm tra:

- Traffic ứng dụng ở mức peak dự kiến.
- Một query dài giữ transaction/metadata lock.
- Replica apply chậm hoặc CDC consumer bị dừng.
- Disk còn ít dung lượng tạm.
- Migration bị cancel giữa batch hoặc process restart.
- Deadlock/serialization conflict và retry.
- Một batch có dữ liệu bất thường hoặc transform lỗi.

Thử nghiệm cần có phạm vi và tiêu chí dừng. Không tạo lock hoặc tải nặng trên production thật nếu chưa có phê duyệt và biện pháp bảo vệ.

## 7. Chọn chiến lược migration giảm lock và tải

### 7.1. Expand-and-contract

Với thay đổi schema có thể ảnh hưởng code đang chạy, dùng chiến lược expand-and-contract:

1. **Expand:** thêm cấu trúc mới theo cách tương thích với phiên bản ứng dụng hiện tại.
2. **Deploy compatible code:** ứng dụng mới có thể đọc/ghi theo cách tương thích với schema cũ và mới.
3. **Backfill:** chuyển dữ liệu cũ theo batch có giới hạn.
4. **Validate:** đối soát số lượng, giá trị, constraint và hành vi ứng dụng.
5. **Switch:** chuyển đọc/ghi sang cấu trúc mới theo rollout có kiểm soát.
6. **Contract:** chỉ sau khi không còn consumer cũ, loại bỏ cột/index/logic cũ bằng một thay đổi riêng.

Chiến lược này giảm nhu cầu downtime và giúp rollback ứng dụng dễ hơn, nhưng kéo dài giai đoạn schema kép. Cần quản lý dual-read/dual-write, đồng bộ dữ liệu và thứ tự deploy chặt chẽ.

```mermaid
flowchart LR
    A[Old schema + old code] --> B[Expand schema]
    B --> C[Deploy compatible code]
    C --> D[Backfill in bounded batches]
    D --> E[Validate and reconcile]
    E --> F[Switch reads/writes]
    F --> G[Remove old path]
    G --> H[Contract schema]
```

### 7.2. Backfill theo keyset và checkpoint

Ưu tiên xử lý theo khóa ổn định, ví dụ primary key tăng dần, thay vì offset pagination trên tập dữ liệu lớn có thay đổi liên tục. Keyset pagination thường tránh chi phí scan/skip lớn của offset và giúp tiếp tục từ checkpoint.

Một batch nên:

- Chọn phạm vi ID rõ ràng.
- Đọc đúng số bản ghi cần thiết.
- Transform xác định và có thể lặp lại.
- Ghi bằng điều kiện version/state phù hợp.
- Commit transaction ngắn.
- Lưu checkpoint sau khi commit thành công.
- Ghi số hàng đọc, cập nhật, bỏ qua và lỗi.

Checkpoint phải phản ánh công việc đã commit, không phải ID lớn nhất đã đọc. Nếu process crash giữa commit và checkpoint, lần chạy sau có thể xử lý lại batch; vì vậy update phải idempotent hoặc có deduplication.

### 7.3. Throttle và adaptive pacing

Giới hạn batch rate hoặc concurrency để migration sử dụng phần capacity còn lại. Có thể đặt pause interval giữa batch hoặc điều chỉnh theo tín hiệu hệ thống:

- Nếu p99 API, lock wait hoặc replica lag vượt ngưỡng, giảm tốc độ hoặc pause.
- Nếu hệ thống có headroom ổn định trong một cửa sổ, tăng nhẹ batch rate.
- Nếu xuất hiện deadlock/timeout hoặc log disk tăng nhanh, dừng và điều tra.
- Nếu downstream lag không giảm, không tăng thêm producer throughput.

Adaptive pacing cần có min/max rõ ràng, hysteresis để tránh dao động liên tục và owner giám sát. Không để job tự tăng concurrency không giới hạn dựa trên một metric đơn lẻ.

### 7.4. Tách workload và thời điểm chạy

Có thể chạy migration ngoài peak, tách pool/role, giới hạn connection hoặc chạy trên replica/snapshot khi semantics cho phép. Tuy nhiên, migration trên replica không tự cập nhật primary; nếu cần ghi lại kết quả, phải có chiến lược apply/cutover rõ. Đừng chuyển tải nặng sang replica đọc nếu nó đang phục vụ query người dùng quan trọng.

### 7.5. Tạo index và constraint có kiểm soát

Xem xét chế độ concurrent/online của engine nếu được hỗ trợ. Xác minh các phase, lock mode, disk usage, khả năng chạy đồng thời với DML, cách xử lý index invalid/failed và tác động replica. Với constraint, có thể có cách thêm ở trạng thái chưa validate rồi validate riêng trên một số engine; phải kiểm tra chính xác semantics của phiên bản đang chạy.

Không chạy nhiều index build lớn đồng thời nếu chúng tranh chấp I/O hoặc temp space. Lập thứ tự dựa trên dependency giữa index, query plan và cửa sổ capacity.

## 8. Chọn batch size và concurrency

Batch size và số worker là hai biến liên quan nhưng không thể thay thế cho nhau.

### 8.1. Batch size

Batch lớn:

- Giảm overhead mỗi commit và round trip.
- Có thể cải thiện throughput khi công việc nhỏ và storage có headroom.
- Tăng thời gian transaction, lock duration, log burst và lượng rollback.
- Tăng memory cần cho dữ liệu đang xử lý.

Batch nhỏ:

- Giải phóng lock thường xuyên và dễ pause/resume.
- Giảm lượng công việc mất đi khi một batch lỗi.
- Tăng số commit, round trip và overhead điều phối.
- Có thể làm throughput thấp nếu mỗi batch quá nhỏ.

### 8.2. Concurrency

Tăng worker concurrency có thể tăng throughput đến khi một tài nguyên trở thành bottleneck. Sau điểm đó, thêm worker chủ yếu làm tăng contention, queueing, connection usage và context switching.

Tổng concurrency cần tính trên mọi replica/worker, không chỉ một process. Nếu mỗi worker giữ một connection, `workers × replicas` có thể trở thành số connection tiềm năng. Nếu một worker mở nhiều connection hoặc chạy nhiều statement song song, cần tính theo hành vi thật.

### 8.3. Quy trình chọn giá trị

1. Bắt đầu với concurrency thấp và batch nhỏ vừa đủ đo.
2. Chạy trên dữ liệu đại diện, đo throughput và tác động lên SLI.
3. Tăng một biến theo từng bước.
4. Dừng tăng khi throughput không cải thiện đáng kể hoặc contention/SLI xấu đi.
5. Chọn mức thấp hơn điểm bão hòa để có headroom.
6. Kiểm tra lại với peak traffic và số replica tối đa.

Không dùng giá trị benchmark từ môi trường một node để quyết định concurrency cho production nhiều replica nếu storage, replication hoặc traffic topology khác.

## 9. Ảnh hưởng của log, replication và cleanup

### 9.1. Transaction log

Update hàng loạt có thể tạo lượng WAL/binlog/redo/undo lớn. Log generation rate cao có thể làm tăng disk usage, flush latency, backup duration và thời gian apply ở replica. Kiểm tra log retention, archive throughput, replication slot hoặc cơ chế giữ log tương ứng để tránh hết dung lượng.

Không xóa log hoặc thay đổi retention chỉ để migration tiếp tục nếu điều đó phá vỡ khả năng replication, backup hoặc recovery. Xác định trước dung lượng trống, tốc độ sinh log và điều kiện dừng.

### 9.2. Replication và CDC

Replica có thể chậm do lượng log lớn hoặc apply worker không theo kịp. Theo dõi cả byte lag và time lag nếu nền tảng cung cấp; một con số thời gian có thể dao động do traffic. Với CDC, theo dõi offset/LSN/binlog position và consumer lag.

Nếu ứng dụng đọc từ replica, migration có thể làm freshness SLI suy giảm. Có thể giảm tốc độ backfill, tăng apply capacity theo cách đã kiểm chứng hoặc chuyển một số read traffic có kiểm soát. Không cutover sang replica chưa bắt kịp nếu nghiệp vụ yêu cầu dữ liệu mới nhất.

### 9.3. MVCC, vacuum và purge

Update/delete lớn có thể tạo phiên bản row cũ hoặc undo history cần được dọn theo cơ chế engine. Transaction dài có thể ngăn cleanup tiến triển và làm tăng table/index bloat hoặc undo retention. Sau migration, có thể cần maintenance/cleanup riêng; không giả định dữ liệu đã được giải phóng khỏi disk ngay khi transaction commit.

Lập kế hoạch cho vacuum/purge/rebuild nếu cần, tính cả tải và lock của bước đó. Tránh chạy đồng thời nhiều tác vụ maintenance nặng.

## 10. Thiết kế điều kiện dừng và khả năng tiếp tục

Migration production phải có stop condition định lượng và cơ chế resume.

### 10.1. Stop conditions

Ví dụ tín hiệu có thể khiến job pause hoặc stop:

- p95/p99 latency của API quan trọng vượt ngưỡng trong thời gian xác định.
- Error rate hoặc timeout tăng trên mức cho phép.
- Lock wait lâu nhất hoặc số blocked session vượt ngưỡng.
- Deadlock rate tăng liên tục.
- DB CPU, I/O latency hoặc connection usage chạm giới hạn.
- Replication/CDC lag vượt mục tiêu hoặc log disk sắp đầy.
- Disk free space hoặc temporary space xuống dưới reserve.
- Batch error/row count khác expected result.
- SLI hoặc freshness của dữ liệu người dùng suy giảm.

Ngưỡng phải lấy từ baseline, SLO, capacity test và policy của hệ thống. Mỗi stop condition cần ghi rõ ai nhận alert, job tự pause hay người trực quyết định, và cách resume sau khi nguyên nhân được xử lý.

### 10.2. Pause và resume

Job nên hỗ trợ:

- Pause sau khi batch hiện tại commit.
- Lưu checkpoint bền vững.
- Hiển thị batch cuối đã hoàn tất và batch tiếp theo.
- Không tạo duplicate khi resume.
- Xác minh config/version không đổi ngoài dự kiến.
- Có thể giảm batch size hoặc concurrency khi resume.
- Có báo cáo progress và estimated remaining time.

Không kill process giữa transaction trừ khi cần thiết để bảo vệ hệ thống. Nếu buộc phải cancel, xác minh transaction đã rollback/commit và trạng thái checkpoint trước khi chạy lại.

### 10.3. Ước lượng thời gian còn lại

Nếu còn `N_remaining` bản ghi và throughput hiệu dụng gần đây là `R_recent`, ước lượng:

\[
ETA=\frac{N_{remaining}}{R_{recent}}
\]

Lấy throughput trên một cửa sổ đủ dài, không dùng tốc độ của batch gần nhất nếu dữ liệu có phân phối khác. ETA nên hiển thị như ước lượng có độ bất định và cập nhật khi workload/capacity thay đổi.

## 11. Rollback, forward-fix và tương thích ứng dụng

Không phải migration nào cũng có rollback nhanh hoặc an toàn.

### 11.1. Phân biệt schema và data rollback

DDL rollback có thể cần thao tác ngược, nhưng thao tác ngược cũng có thể cần lock hoặc rewrite. Data rollback có thể cần lưu giá trị cũ, nhưng dữ liệu đã được ứng dụng cập nhật sau migration có thể không còn khôi phục đơn giản.

Với migration dài, forward-fix thường thực tế hơn rollback toàn bộ: sửa logic hoặc tiếp tục chuyển dữ liệu từ trạng thái hiện tại. Kế hoạch phải nêu rõ điều kiện chọn rollback, forward-fix hoặc restore.

### 11.2. Expand-and-contract giảm rủi ro deploy

Giữ schema cũ hoạt động trong giai đoạn ứng dụng mới được triển khai và backfill chạy. Chỉ xóa cột/constraint cũ sau khi:

- Không còn instance hoặc consumer cũ.
- Mọi dữ liệu đã backfill và validate.
- Traffic đã chuyển sang path mới.
- Dashboard xác nhận không còn truy cập schema cũ.
- Có approval và kế hoạch phục hồi nếu contract thất bại.

### 11.3. Backup và restore không thay thế rollback plan

Backup là lớp bảo vệ quan trọng nhưng restore toàn bộ database có thể gây downtime dài và mất các thay đổi hợp lệ phát sinh sau snapshot. Xác minh RPO/RTO, khả năng point-in-time recovery, thời gian restore và quy trình đối soát sau restore. Không ghi “có backup” như bằng chứng duy nhất rằng migration có thể rollback.

## 12. Ví dụ: backfill một cột trạng thái

Giả sử bảng `orders` có 24 triệu hàng. 7,2 triệu hàng có `normalized_status` chưa được điền. Ứng dụng hiện tại vẫn đọc `status`; phiên bản mới có thể đọc cột mới nếu giá trị đã được backfill, và có fallback trong giai đoạn chuyển tiếp.

### 12.1. Lập phép tính ban đầu

Benchmark trên bản sao dữ liệu cho kết quả:

| Thử nghiệm | Batch size | Concurrency | Throughput | p99 API | DB/replica |
|---|---:|---:|---:|---:|---|
| A | 1.000 | 1 | 2.500 rows/s | 310 ms | DB CPU 42%, lag 1 s |
| B | 2.000 | 2 | 5.200 rows/s | 340 ms | DB CPU 55%, lag 3 s |
| C | 4.000 | 4 | 6.000 rows/s | 620 ms | DB CPU 78%, lag 35 s |
| D | 8.000 | 8 | 6.300 rows/s | 1.450 ms | DB CPU 92%, lag 4 phút |

Throughput tăng rất ít từ C lên D trong khi p99 và replica lag xấu đi đáng kể. Nếu SLO API yêu cầu p99 dưới 700 ms và replica lag dưới 30 giây, cấu hình D không đạt. Cấu hình B có thể là điểm khởi đầu an toàn hơn; cấu hình C cần giảm concurrency hoặc điều chỉnh rate để giữ lag dưới ngưỡng.

Với 7,2 triệu hàng và throughput 5.200 rows/s, thời gian cơ sở theo B là khoảng 1.385 giây, tương đương 23,1 phút. Kế hoạch thực tế cần cộng validation, pause, catch-up và headroom; có thể dự trù một cửa sổ dài hơn dựa trên kịch bản conservative.

### 12.2. Chiến lược triển khai

1. Thêm cột mới theo cách tương thích với ứng dụng hiện tại.
2. Deploy code có thể đọc cột cũ và mới, đồng thời ghi theo quy tắc đã định.
3. Chạy backfill theo primary key range, batch 2.000, concurrency 2 ban đầu.
4. Sau mỗi batch, commit, lưu checkpoint và theo dõi p99/DB/replica lag.
5. Pause khi stop condition xảy ra; resume từ checkpoint sau khi capacity ổn định.
6. Đối soát số lượng, trạng thái và checksum/sample record theo quy tắc.
7. Chuyển read path theo canary và quan sát SLI.
8. Chỉ contract cột cũ trong release riêng sau khi xác nhận không còn consumer cũ.

Ví dụ chỉ minh họa cách đọc kết quả benchmark. Các số liệu không phải ngưỡng hay cấu hình khuyến nghị cho database cụ thể.

## 13. Metrics, dashboard và cảnh báo

Migration cần dashboard riêng và liên kết với dashboard sức khỏe dịch vụ.

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Progress | Rows scanned/updated/skipped, batches complete, checkpoint | Tiến độ thực tế |
| Throughput | Rows/s, batch duration, ETA | Tốc độ và thời gian còn lại |
| Lock | Lock wait, blocked sessions, transaction age, deadlocks | Tác động cạnh tranh |
| Database | CPU, active sessions, query latency, IOPS, disk free | Capacity và saturation |
| Log/replication | WAL/binlog rate, replica lag, CDC offset lag | Khả năng theo kịp thay đổi |
| Application | SLI success/latency, pool wait, timeout, error rate | Ảnh hưởng người dùng |
| Runtime | CPU throttling, memory, GC, thread/queue | Tác động lên workload |
| Safety | Batch failures, row count mismatch, retry, pause count | Tính an toàn của job |

Alert quan trọng gồm lock wait vượt ngưỡng, query người dùng bị block, replica lag tăng, log disk sắp đầy, p99/error rate suy giảm, batch thất bại hoặc ETA vượt cửa sổ được phê duyệt. Alert cần owner, severity, dashboard và runbook.

Không chỉ hiển thị phần trăm hoàn thành. Một migration 99% có thể đang mắc ở vài bản ghi lỗi quan trọng; một migration 20% có thể đã tạo tác động không chấp nhận được. Progress cần được đọc cùng chất lượng và capacity.

## 14. Runbook khi migration chậm hoặc gây contention

Runbook nên giúp người trực xác định migration đang chậm vì throughput thấp, lock wait, I/O, log, replica hay ứng dụng bị ảnh hưởng.

Trình tự điều tra:

1. Xác định migration ID, release, owner, checkpoint và batch đang chạy.
2. Kiểm tra SLI của service và phạm vi người dùng bị ảnh hưởng.
3. So sánh throughput hiện tại với benchmark và ETA đã duyệt.
4. Kiểm tra active transaction, lock holder/waiter, deadlock và query duration.
5. Kiểm tra DB CPU, I/O, connection, memory, disk và transaction log.
6. Kiểm tra replica/CDC lag và downstream queue.
7. Kiểm tra batch size, worker concurrency, retry và dữ liệu bất thường.
8. Pause job ở ranh giới batch nếu stop condition xảy ra.
9. Ghi lại checkpoint, batch đã commit và lỗi cần xử lý.
10. Giảm concurrency/batch hoặc điều chỉnh lịch sau khi xác định nguyên nhân.
11. Resume theo runbook, theo dõi SLI và validation.
12. Ghi nhận quyết định, thay đổi cấu hình và kết quả sau migration.

### 14.1. Triệu chứng và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| DDL chờ lâu trước khi bắt đầu | Transaction cũ giữ metadata lock | Xác định blocker, đánh giá transaction và dùng lock timeout đã duyệt |
| Query người dùng xếp hàng | Migration giữ lock hoặc gây I/O saturation | Pause migration, xác định blocker/resource bottleneck |
| Throughput giảm theo thời gian | Cache lạnh, log flush, replica lag, contention hoặc dữ liệu khó hơn | Đo từng lớp, giảm rate và điều chỉnh batch |
| Deadlock tăng | Thứ tự khóa khác nhau, transaction dài | Giảm concurrency, ổn định thứ tự key, retry có giới hạn |
| Replica lag tăng nhanh | Log generation vượt apply rate | Throttle migration, theo dõi disk/log retention và consumer |
| Disk/temp space giảm mạnh | Index build, sort hoặc log lớn | Pause trước khi hết reserve, đánh giá cleanup và storage |
| API p99 tăng, DB CPU thấp | Lock wait, pool wait hoặc thread contention | Kiểm tra blocker, pool, thread dump và query path |
| Migration bị restart | Không có checkpoint hoặc job không idempotent | Dừng, xác minh trạng thái đã commit, resume theo record ledger |

Không kill blocker hoặc terminate session chỉ dựa vào tuổi transaction. Xác định owner, tác động và khả năng rollback trước khi can thiệp. Một transaction lâu có thể là backup, migration khác hoặc thao tác nghiệp vụ quan trọng.

## 15. Hồ sơ kế hoạch migration

Mỗi migration production nên có bản ghi có thể review:

| Trường | Nội dung |
|---|---|
| `migration_id` | Định danh duy nhất |
| Mục đích | Lý do và kết quả mong đợi |
| Owner | Service Owner, DBA/Data Owner, operator và approver |
| Engine/version | Database engine, version, topology và storage |
| Scope | Schema/table/partition, row count và data range |
| Operation | DDL, backfill, cleanup, index/constraint hoặc transform |
| Compatibility | Phiên bản ứng dụng có thể chạy trong từng phase |
| Estimate | Expected/conservative duration, throughput và assumptions |
| Lock analysis | Lock mode/phase, blocker risk, timeout và deadlock handling |
| Capacity budget | CPU, I/O, connection, log, disk và replication budget |
| Batch strategy | Batch size, concurrency, pacing, checkpoint và retry |
| Stop conditions | SLI, lock, lag, disk và error thresholds |
| Recovery | Pause/resume, rollback, forward-fix, restore và reconciliation |
| Verification | Row count, checksum, invariant, query plan và application test |
| Evidence | Benchmark, dashboard, test result và approval |

### 15.1. Mẫu YAML tham khảo

```yaml
migration:
  id: MIG-ORDERS-004
  service: order-service
  owner: "[service owner]"
  database:
    engine: "[engine and version]"
    topology: "[primary/replica topology]"
  operation:
    type: data_backfill
    table: orders
    target_column: normalized_status
    estimated_rows: 7200000
  estimate:
    benchmark_rows_per_second: 5200
    expected_duration: "[measured and reviewed estimate]"
    conservative_duration: "[conservative estimate]"
    assumptions: "[data distribution, traffic and storage assumptions]"
  execution:
    batch_size: 2000
    concurrency: 2
    ordering: primary_key_ascending
    checkpoint: durable_batch_checkpoint
    idempotent: true
  controls:
    max_lock_wait: "[approved threshold]"
    max_replica_lag: "[approved threshold]"
    stop_on_sli_degradation: true
    stop_on_unexpected_row_count: true
  recovery:
    pause_at_batch_boundary: true
    resume_from_checkpoint: true
    strategy: forward_fix_or_approved_rollback
  verification:
    row_count_check: true
    invariant_check: true
    application_canary: true
```

Mẫu này chỉ minh họa cấu trúc; giá trị cần được điền từ benchmark và policy thật. Không coi `idempotent: true` là bằng chứng nếu code không được kiểm thử khi chạy lại sau commit hoặc crash.

## 16. Đưa ước lượng và tác động migration vào ORR

Reviewer cần xác nhận migration có thể hoàn tất trong cửa sổ được phê duyệt mà không làm dịch vụ vượt ngưỡng rủi ro.

| Câu hỏi ORR | Bằng chứng cần xem |
|---|---|
| Phạm vi và số dữ liệu mục tiêu có đáng tin? | Row count, size, data distribution và scope query |
| Thời gian được ước lượng từ throughput đo? | Benchmark report, batch timing, expected/conservative ETA |
| Lock behavior đã được hiểu theo engine/version? | Lock analysis, DDL phase, test với transaction cạnh tranh |
| Transaction/batch có giới hạn? | Batch design, lock duration, checkpoint và retry test |
| Tổng tải có nằm trong capacity budget? | CPU/I/O/log/disk/connection/replication measurements |
| SLI của workload quan trọng được bảo vệ? | Baseline, stop thresholds, dashboard và load test |
| Có khả năng pause/resume an toàn? | Crash/restart test, checkpoint và idempotency evidence |
| Rollback/forward-fix có khả thi? | Recovery plan, compatibility phase và restore/compensation test |
| Validation chứng minh dữ liệu đúng? | Row count, checksums, invariants và reconciliation result |
| Owner và quyền quyết định rõ? | Approval, on-call, DBA/Data Owner và runbook |

Các điều kiện có thể chặn phát hành gồm: không biết DDL cần lock gì; thời gian dự kiến vượt cửa sổ nhưng không có phương án chia nhỏ; tổng log/disk/connection vượt capacity; migration có thể làm SLI quan trọng vi phạm mà không có stop control; hoặc không thể resume/khôi phục trạng thái partial. Ngoại lệ cần người có thẩm quyền chấp nhận, biện pháp giảm thiểu và thời hạn.

## 17. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Ước lượng theo số hàng mà không benchmark | Bỏ qua index, log, I/O và contention | Đo throughput trên dữ liệu/topology tương đương |
| Dùng tốc độ tối đa làm cam kết | Thời gian thực tế vượt cửa sổ | Dùng effective throughput và conservative estimate |
| Chạy một transaction quá lớn | Lock dài, rollback nặng và log tăng | Chia batch có checkpoint khi semantics cho phép |
| Cho rằng online DDL không có lock | DDL chờ metadata hoặc có phase lock mạnh | Kiểm tra từng phase theo engine/version |
| Tăng concurrency khi DB bão hòa | Deadlock, lock wait và p99 tăng | Tìm bottleneck và giữ headroom |
| Bỏ qua replication/CDC | Replica và downstream tụt lại | Đặt lag budget và throttle theo lag |
| Không tính autoscaling/rollout surge | Tổng connection và tải vượt dự kiến | Tính toàn bộ replica và migration worker |
| Không có checkpoint | Crash khiến chạy lại toàn bộ hoặc bỏ sót | Checkpoint bền vững và idempotency |
| Không kiểm tra trạng thái partial | Ứng dụng đọc dữ liệu nửa cũ nửa mới sai semantics | Expand-and-contract và compatibility test |
| Dựa vào backup để khẳng định rollback | Restore có thể lâu và mất thay đổi mới | Phân biệt rollback, forward-fix và restore; diễn tập thực tế |
| Không có stop condition | Migration tiếp tục dù SLI hoặc disk vượt ngưỡng | Pause/stop tự động hoặc runbook có owner |

## 18. Tiêu chí hoàn thành đánh giá migration

Kế hoạch có thể đưa ra ORR khi đáp ứng các điều kiện sau:

1. Loại migration, phạm vi schema/data và dependency được xác định rõ.
2. Row count, data size, index, constraint và workload baseline được thu thập.
3. Thời gian được ước lượng từ throughput đo, có expected và conservative scenario.
4. Lock mode, lock duration, metadata lock, transaction và deadlock behavior được kiểm tra theo engine/version.
5. Tải CPU, I/O, log, disk, memory, connection và replication được đưa vào capacity budget.
6. Batch size, concurrency, throttle và checkpoint được thử nghiệm.
7. SLI/SLO của workload quan trọng có stop threshold và dashboard.
8. Có pause/resume an toàn, idempotency và cách xử lý partial progress.
9. Ứng dụng tương thích với schema/data trong từng phase; expand-and-contract được dùng khi phù hợp.
10. Rollback, forward-fix, restore và reconciliation được phân biệt, có bằng chứng khả thi.
11. Validation kiểm tra row count, giá trị, invariant và consumer/downstream state.
12. Owner, approver, runbook và cửa sổ triển khai được xác nhận.

Ước lượng thời gian, khóa và tải phát sinh giúp nhóm lựa chọn cách migration phù hợp với năng lực production thay vì chỉ tối ưu thời gian chạy của script. Khi có benchmark, giới hạn tài nguyên, stop condition và cơ chế phục hồi rõ ràng, ORR có thể đánh giá rủi ro dựa trên bằng chứng và quyết định triển khai với mức độ tin cậy cao hơn.
