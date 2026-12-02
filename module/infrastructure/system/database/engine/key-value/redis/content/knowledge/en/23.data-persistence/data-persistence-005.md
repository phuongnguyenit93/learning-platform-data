# Viết lại AOF và quản lý các tệp liên quan trong Redis

Redis chủ yếu phục vụ dữ liệu trong bộ nhớ. Nhưng khi tiến trình dừng, máy chủ khởi động lại hoặc gặp sự cố, những hệ thống quan trọng cần **khôi phục trạng thái**. **Append Only File (AOF)** là một cơ chế persistence: Redis ghi các thao tác thay đổi dữ liệu vào tệp để có thể tái dựng tập dữ liệu lúc khởi động.

Với workload có nhiều lệnh ghi đè, tăng counter hoặc xóa key, AOF có thể liên tục lớn lên dù dataset hiện tại không lớn. **AOF rewrite** tạo một biểu diễn gọn hơn của trạng thái dữ liệu còn tồn tại, giảm lịch sử lệnh dư thừa. Trong **Redis 7+**, cơ chế này được quản lý theo dạng **multi-part AOF**, gồm **base**, **incremental files** và **manifest**, không chỉ một tệp appendonly.aof như mô hình cũ.

Bài thuộc chương **Lưu trữ bền vững** trong module Redis. Nội dung kết hợp AOF rewrite, fork/copy-on-write, chính sách fsync, capacity disk/RAM, cấu trúc file, backup/restore, Redis Cluster và Java client. Trọng tâm là **hiểu chính xác những gì được đảm bảo** và **không thao tác nguy hiểm trên các tệp persistence khi Redis đang chạy**.

## 1. Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt AOF, RDB, rewrite, fsync và backup.
2. Giải thích vì sao AOF tăng kích thước sau nhiều write.
3. Mô tả BGREWRITEAOF và chi phí fork/copy-on-write.
4. Nhận diện base, incremental AOF và manifest trong Redis 7+.
5. Giải thích vì sao Redis vẫn ghi dữ liệu trong lúc rewrite.
6. Cấu hình auto-aof-rewrite-percentage và auto-aof-rewrite-min-size.
7. So sánh appendfsync always/everysec/no và no-appendfsync-on-rewrite.
8. Theo dõi INFO persistence để kiểm tra tiến trình và kết quả rewrite.
9. Dự toán free disk, RAM headroom và I/O trước khi chạy.
10. Xử lý lỗi disk full, corrupt/truncated AOF và restore có kiểm chứng.
11. Hiểu AOF trên từng node Redis Cluster và giới hạn failover.
12. Tích hợp quan sát an toàn trong Java và thực hành trên Redis test.

## 2. AOF trong bức tranh persistence của Redis

~~~mermaid
flowchart TD
    A["Client SET/HSET/INCR/XADD"] --> B["Redis dataset trong RAM"]
    B --> C["RDB snapshot"]
    B --> D["AOF ghi các thay đổi"]
    D --> E["AOF rewrite"]
    E --> F["Base + incremental + manifest (Redis 7+)"]
    C --> G["Khôi phục Redis"]
    F --> G
~~~

| Khía cạnh | RDB | AOF |
| --- | --- | --- |
| Dữ liệu ghi xuống đĩa | Snapshot tại một thời điểm | Thao tác làm thay đổi dataset, hoặc base tái cấu trúc |
| File thông dụng | dump.rdb hoặc tên cấu hình | Bộ tệp AOF, đặc biệt multi-part ở Redis 7+ |
| Khi nào ghi | Theo chính sách save/BGSAVE | Theo write workload và fsync policy |
| Kích thước | Snapshot thường gọn | Có thể tăng vì nhiều thao tác cũ |
| Tối ưu dung lượng | BGSAVE tạo snapshot mới | BGREWRITEAOF tạo AOF được viết gọn |
| Khả năng mất dữ liệu | Từ snapshot cuối nếu chỉ dùng RDB | Phụ thuộc fsync, crash, replication và storage |
| Thời gian khôi phục | Nạp snapshot | Nạp base và replay phần incremental |

Khi Redis bật cả RDB và AOF, lúc khởi động Redis thông thường ưu tiên AOF để khôi phục vì dữ liệu AOF kỳ vọng mới hơn. Tuy nhiên cách cụ thể phụ thuộc cấu hình và phiên bản.

### 2.1. AOF không phải audit log

Một AOF sau rewrite không còn giữ nguyên mọi thao tác lịch sử. Vì thế không nên dùng AOF để truy cứu ai thanh toán, ai sửa tài khoản, hoặc coi nó là event log có business ID và retention policy.

Nếu cần audit và xử lý công việc bền vững, phải thiết kế database, outbox, Redis Streams hoặc hệ thống event log riêng phù hợp yêu cầu.

### 2.2. Rewrite khác backup

**Rewrite** tối ưu bộ persistence trên cùng hệ thống, không tạo bản sao ngoài failure domain. Nếu volume bị xóa hoặc hỏng, AOF và bản rewrite trên chính volume đó có thể cùng mất.

**Backup** cần một bộ dữ liệu có thể khôi phục độc lập, lưu ở vị trí phù hợp và được kiểm thử restore.

## 3. Vì sao AOF lớn hơn trạng thái hiện tại?

Giả sử ứng dụng thực hiện:

~~~redis
SET lab:aof:counter 0
INCR lab:aof:counter
INCR lab:aof:counter
INCR lab:aof:counter
INCR lab:aof:counter
~~~

Trạng thái cuối:

~~~text
lab:aof:counter = 4
~~~

Về mặt logic, tái tạo trạng thái ấy chỉ cần một biểu diễn gọn như:

~~~redis
SET lab:aof:counter 4
~~~

**Đây chỉ là minh họa logic.** Redis có thể rewrite thành các lệnh dựng dữ liệu hoặc base dùng định dạng RDB, không nhất thiết sinh chính xác một SET.

AOF phình to thường do:

- Ghi đè cùng một key liên tục.
- INCR/DECR hoặc HSET cập nhật nhiều lần.
- Thêm rồi xóa các phần tử không còn trong dataset.
- TTL khiến dữ liệu hết hạn sau nhiều thao tác.
- Xóa key cũ và tạo key mới theo workload.
- Một phần đáng kể dữ liệu lịch sử không còn cần để khôi phục.

### 3.1. Rewrite có thể loại bỏ thao tác dư thừa

Redis xây lại biểu diễn từ dataset đang còn sống theo snapshot logic. Những thao tác lịch sử đã bị ghi đè không còn cần được replay nguyên bản.

Mục tiêu là **khôi phục trạng thái**, không giữ lại **toàn bộ hành trình hình thành trạng thái**.

### 3.2. Không đảm bảo file nào cũng nhỏ đi rất nhiều

Nếu dataset chứa hàng triệu member/entries vẫn phải lưu đầy đủ, base vẫn lớn. Nếu phát sinh nhiều writes trong thời gian rewrite, incremental file mới cũng có thể lớn.

Phải đo kết quả thực tế thay vì giả định “rewrite luôn giảm 90% disk”.

## 4. BGREWRITEAOF: rewrite trong nền

Command:

~~~redis
BGREWRITEAOF
~~~

Trong Redis test có AOF enabled:

~~~bash
redis-cli BGREWRITEAOF
redis-cli INFO persistence
~~~

Phản hồi của BGREWRITEAOF thường cho biết **yêu cầu khởi chạy hoặc lên lịch được chấp nhận**, không phải bằng chứng quá trình rewrite đã hoàn tất.

### 4.1. Quy trình logic

~~~mermaid
flowchart TD
    A["Redis đang append AOF"] --> B["BGREWRITEAOF / trigger tự động"]
    B --> C["Fork tiến trình con"]
    C --> D["Child dựng base từ dataset snapshot"]
    C --> E["Parent tiếp tục phục vụ writes"]
    E --> F["Incremental AOF giữ writes mới"]
    D --> G{"Rewrite thành công?"}
    F --> G
    G -->|Có| H["Chuyển bộ AOF hợp lệ qua manifest"]
    H --> I["Dọn files cũ khi an toàn"]
    G -->|Không| J["Giữ đường khôi phục cũ, báo lỗi"]
~~~

Hình mô tả mô hình Redis 7+ ở mức tổng quát. Redis trước 7 có cơ chế tệp khác, nên không nên áp dụng nguyên xi hướng dẫn quản lý file mới cho phiên bản cũ.

### 4.2. Redis vẫn phục vụ request

Redis dùng tác vụ background để giảm thời gian chặn hoạt động thông thường. Nhưng fork, CPU, RAM COW và I/O trong rewrite vẫn có thể gây tăng latency.

**Background không có nghĩa “miễn phí”.** Hệ thống có SLA p99 thấp phải đo ảnh hưởng thực tế trước khi bật rewrite theo lịch trong giờ cao điểm.

### 4.3. Không gọi nhiều rewrite liên tiếp

Nếu đã có rewrite hoặc background persistence xung đột, yêu cầu mới có thể bị từ chối hoặc được lên lịch theo phiên bản. Không cần một vòng lặp gửi BGREWRITEAOF liên tục để ép Redis dọn file.

## 5. Fork và copy-on-write

Khi Redis fork child, tiến trình con có góc nhìn về dataset ở thời điểm fork. Hệ điều hành có thể cho parent và child chia sẻ những trang nhớ chưa thay đổi qua **copy-on-write (COW)**.

~~~text
T0:
    Parent và child có nhiều memory pages chia sẻ.

T1:
    Child đọc dataset snapshot để tạo base.
    Parent tiếp tục SET/HSET/INCR.
    Một trang bị parent ghi có thể được sao chép do COW.

T2:
    Child hoàn thành base và báo kết quả.
    Parent chuyển bộ AOF theo cơ chế phiên bản.
~~~

### 5.1. Vì sao peak RAM tăng?

Nếu Redis cập nhật nhiều trang bộ nhớ lúc child chạy, COW làm RSS tăng. Nếu Redis đang dùng gần hết RAM vật lý hoặc container limit, fork/COW có thể dẫn đến memory pressure hoặc OOM.

Cần theo dõi:

- used_memory và used_memory_rss.
- Memory fragmentation.
- Memory headroom của host và container.
- COW metric được Redis version xuất ra.
- Write rate trong thời gian rewrite.
- Overcommit/fork policy của hệ điều hành.

Không dùng kích thước AOF trên đĩa để suy ra peak RAM của child.

### 5.2. Fork latency và I/O

Fork có thể tạo một khoảng gián đoạn ngắn trên server, đặc biệt với dataset lớn. Child quét dataset và ghi base, trong khi parent vẫn append dữ liệu mới.

Nếu storage đang phục vụ database khác hoặc RDB snapshot đồng thời, I/O contention có thể tăng mạnh.

## 6. Multi-part AOF trong Redis 7+

Redis 7+ sử dụng bộ tệp AOF được quản lý qua **manifest**. Một cấu trúc minh họa:

~~~text
<dir>/
  appendonlydir/
    appendonly.aof.manifest
    appendonly.aof.3.base.rdb
    appendonly.aof.3.incr.aof
~~~

Đây **không phải tên tệp cố định**: tên phụ thuộc appendfilename, sequence number, cấu hình, rewrite và số incremental files.

### 6.1. Base file

Base đại diện dataset tại một mốc. Khi **aof-use-rdb-preamble yes**, base thường ở dạng RDB, ví dụ:

~~~text
appendonly.aof.3.base.rdb
~~~

Phần đuôi .base.rdb không có nghĩa AOF đang tắt. Redis vẫn dùng nó như **base của bộ AOF**, rồi replay incremental files.

Nếu không dùng RDB preamble, base có thể chứa biểu diễn AOF theo khả năng phiên bản.

### 6.2. Incremental AOF files

Incremental AOF chứa những thay đổi diễn ra sau trạng thái base. Trong lúc rewrite, Redis có thể tạo incremental file mới để lưu writes tiếp tục đến từ client.

**Mất một incremental file được manifest tham chiếu có thể khiến bộ backup không thể khôi phục đầy đủ.**

### 6.3. Manifest

Manifest cho biết những file nào cấu thành bộ AOF hiện hành và thứ tự của chúng. Một ví dụ minh họa:

~~~text
file appendonly.aof.3.base.rdb seq 3 type b
file appendonly.aof.3.incr.aof seq 3 type i
~~~

- **type b** đại diện base.
- **type i** đại diện incremental.
- **seq** mô tả thứ tự.
- Manifest có thể có **nhiều incremental entries**, không phải luôn một file.

Không tự chỉnh manifest, đổi tên file hoặc đổi seq để “sửa lỗi”. Redis quản lý tính nhất quán của manifest với các file data.

## 7. Rewrite trong Redis 7+ diễn ra thế nào?

Một cách hình dung:

~~~text
Trước rewrite:
  Manifest hiện tại -> base cũ + incremental cũ.

Bắt đầu:
  Parent chuẩn bị incremental file mới.
  Child tạo base mới từ dataset tại fork.
  Parent tiếp tục append những writes mới.

Khi hoàn tất:
  Redis chuyển sang manifest hợp lệ cho base mới
  cùng các incremental cần thiết.
  Redis có thể dọn file cũ không còn được dùng.
~~~

### 7.1. Vì sao không chỉ dùng base mới?

Base do child tạo phản ánh dữ liệu quanh thời điểm fork. Nếu parent nhận thêm những writes sau đó, base chưa chứa chúng. Incremental AOF lưu phần tiếp theo cần thiết.

Khôi phục theo ý nghĩa logic:

\[
\text{Recovered state} =
\text{base state} + \text{replayed valid incremental writes}
\]

Đây là phép cộng **khái niệm**, không phải phép cộng hai con số. Redis phải đọc và áp đúng các thay đổi hợp lệ theo thứ tự manifest.

### 7.2. Vì sao chuyển manifest cần được quản lý chặt?

Trong lúc child tạo file mới, bộ file cũ phải tiếp tục là một đường khôi phục hợp lệ. Nếu file mới thất bại, không thể mặc định thay bộ cũ bằng một base chưa hoàn tất.

**Không chọn file có timestamp mới nhất rồi bỏ các file còn lại**. Timestamp của file không thay thế logic manifest.

### 7.3. Nếu child rewrite thất bại

Server có thể vẫn sử dụng bộ persistence hợp lệ trước đó, nhưng rewrite lỗi cũng có thể tạo tệp trung gian và ảnh hưởng disk.

Không tự xóa mọi file có tên old hoặc temp. Cần xem log, trạng thái Redis, manifest, backup và quy trình dọn file phù hợp với đúng phiên bản.

## 8. Redis trước 7: tránh nhầm mô hình

Trước multi-part AOF, Redis thường quản lý một tệp AOF chính và rewrite qua tệp tạm được thay thế sau khi kết hợp những thay đổi trong giai đoạn background.

| Khía cạnh | Redis trước 7 | Redis 7+ |
| --- | --- | --- |
| Dạng AOF điển hình | Một file chính | Base, incremental và manifest |
| Rewrite | Tạo tệp AOF mới rồi thay thế | Tạo base mới và chuyển bộ file qua manifest |
| Backup | Phải sao lưu tệp đang dùng một cách nhất quán | Phải giữ manifest và các file được tham chiếu |
| Restore | Nạp AOF phù hợp phiên bản | Nạp base rồi replay incremental hợp lệ |
| Công cụ sửa | Phụ thuộc format tệp cũ | Phải hiểu multi-part và manifest |

Không áp dụng các lệnh/shell script xóa file của Redis cũ cho Redis 7+ mà không kiểm chứng.

## 9. Cấu hình tên và đường dẫn AOF

Các cấu hình hữu ích:

~~~bash
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfilename
redis-cli CONFIG GET appenddirname
redis-cli CONFIG GET dir
redis-cli CONFIG GET aof-use-rdb-preamble
~~~

Một cấu hình minh họa Redis 7+:

~~~conf
appendonly yes
appendfilename "appendonly.aof"
appenddirname "appendonlydir"
dir "/var/lib/redis"
aof-use-rdb-preamble yes
~~~

**appenddirname** là thư mục dành cho multi-part AOF trong phiên bản hỗ trợ; cần biết chính xác **dir**, Docker volume và quyền truy cập filesystem.

### 9.1. Không hardcode tên file khi backup

Java app thường không cần biết tệp AOF. Backup tooling phải đọc cấu hình server và nhận diện đúng bộ file.

Ở managed Redis, provider có thể không cho truy cập appendonlydir hoặc CONFIG SET, nên sử dụng API/backup service mà provider cung cấp.

### 9.2. Không di chuyển file khi Redis đang append

Di chuyển, xóa hoặc copy đè các file đang được Redis mở có thể khiến dataset RAM không khớp với bộ persistence trên đĩa. Mọi storage migration cần có runbook, backup, giai đoạn dừng/chuyển và restore test.

### 9.3. Không coi file tạm là rác

Trong rewrite, những tệp cũ hoặc tệp có sequence khác có thể vẫn được dùng hoặc cần để khôi phục sau crash. Không quyết định cleanup dựa riêng vào tên hoặc ngày sửa file.

## 10. Bật AOF và initial rewrite

Cấu hình cơ bản:

~~~conf
appendonly yes
~~~

Trên Redis local hoặc staging:

~~~bash
redis-cli CONFIG GET appendonly
redis-cli INFO persistence
~~~

Ở một số phiên bản, bật AOF khi Redis đã có dataset có thể kích hoạt quá trình tạo AOF ban đầu/rewrite để đưa dữ liệu sẵn có vào bộ persistence.

**Không dùng CONFIG SET appendonly yes trên production như một lệnh kiểm tra vô hại.** Việc bật AOF có thể làm tăng fork, CPU, I/O, dung lượng disk và yêu cầu thay đổi cấu hình bền vững sau restart.

### 10.1. AOF enabled chưa đồng nghĩa mọi write đã an toàn

Cần biết appendfsync, tình trạng storage, replication, hệ thống backup và RPO/RTO. Nếu Redis là cache tái tạo được thì yêu cầu khác với Redis đang giữ dữ liệu quan trọng mà không có nguồn sự thật bên ngoài.

### 10.2. AOF không tự tạo giao dịch xuyên hệ thống

Một write Redis và một COMMIT SQL không có tính nguyên tử chỉ vì Redis bật AOF. Với workflow nhiều hệ thống, cần transactional outbox, idempotency hoặc đối soát riêng.

## 11. Auto rewrite: percentage và minimum size

Redis có thể tự bắt đầu AOF rewrite khi file tăng đủ nhiều so với kích thước cơ sở và vượt ngưỡng tối thiểu.

~~~bash
redis-cli CONFIG GET auto-aof-rewrite-percentage
redis-cli CONFIG GET auto-aof-rewrite-min-size
redis-cli INFO persistence
~~~

Ví dụ cấu hình phổ biến:

~~~conf
auto-aof-rewrite-percentage 100
auto-aof-rewrite-min-size 64mb
~~~

| Tham số | Tác dụng |
| --- | --- |
| **auto-aof-rewrite-percentage** | Ngưỡng tăng trưởng AOF tương đối so với mốc base size |
| **auto-aof-rewrite-min-size** | Kích thước tối thiểu tránh rewrite quá thường xuyên |
| **aof_current_size** | Kích thước AOF hiện tại theo cách Redis đo |
| **aof_base_size** | Mốc dùng để so phần trăm tăng |
| **aof_rewrite_in_progress** | Trạng thái rewrite hiện tại |

### 11.1. Tính ngưỡng giả định

Cho:

~~~text
aof_base_size = 100 MiB
auto-aof-rewrite-percentage = 100
auto-aof-rewrite-min-size = 64 MiB
~~~

Ước lượng kích thước kích hoạt:

\[
100 \times (1+100/100) = 200\ \text{MiB}
\]

Khi AOF lớn khoảng 200 MiB và các điều kiện background persistence phù hợp, Redis có thể xét rewrite.

**Đây là mô hình đơn giản**, không phải cam kết thời điểm chính xác. Trigger còn phụ thuộc Redis version, kích thước thực, rewrite hiện có và trạng thái server.

### 11.2. Tại sao cần min-size?

Với AOF chỉ 1 MiB, tăng 100% thành 2 MiB không đáng fork để tạo bộ file mới. Minimum size giảm rủi ro rewrite quá thường xuyên trên dataset nhỏ.

### 11.3. Có nên tắt auto-rewrite?

Percentage bằng **0** thường tắt trigger tự động nhưng không nhất thiết cấm BGREWRITEAOF thủ công. Nếu tắt, cần lịch operator và cảnh báo dung lượng; không nên để AOF tăng vô hạn.

## 12. BGREWRITEAOF thủ công có kiểm soát

Khi AOF đã bật, operator có thể thực hiện:

~~~bash
redis-cli BGREWRITEAOF
~~~

Nhưng phải kiểm tra trước:

1. Node/role/phiên bản đang nhắm đến.
2. AOF enabled.
3. Rewrite hoặc BGSAVE nào đang chạy.
4. Dung lượng disk và I/O.
5. Headroom RAM/copy-on-write.
6. Thời điểm tải và SLA latency.
7. Quy trình backup và khả năng khôi phục.
8. Metric/alert để biết rewrite có thành công.

### 12.1. Phản hồi command chưa phải kết quả cuối

BGREWRITEAOF có thể báo việc khởi chạy hoặc lên lịch. Khi còn background job khác, hoạt động có thể bị trì hoãn theo phiên bản.

**Chỉ kết luận hoàn thành sau khi kiểm tra INFO persistence và trạng thái tác vụ nền.**

### 12.2. Không chạy cron gọi rewrite liên tục

Nếu rewrite chưa xong, gọi lặp lại không giúp file compact nhanh hơn. Cần dùng auto-rewrite thresholds hoặc lịch vận hành có giới hạn, không dùng một loop theo từng HTTP request.

## 13. appendfsync: always, everysec, no

Redis có thể ghi AOF vào buffer của hệ điều hành trước khi dữ liệu được đồng bộ bền vững ra thiết bị lưu trữ.

~~~bash
redis-cli CONFIG GET appendfsync
~~~

| Giá trị | Ý tưởng | Đánh đổi |
| --- | --- | --- |
| **always** | Fsync rất thường xuyên theo mỗi write policy | Durability tốt hơn nhưng tốn I/O/latency |
| **everysec** | Thường fsync mỗi giây | Cân bằng hiệu năng và durability |
| **no** | Để OS quyết định flush | Có thể nhanh hơn nhưng mất dữ liệu nhiều hơn khi crash |

### 13.1. everysec không phải SLA mất tối đa đúng 1 giây

Disk overload, fsync delay, crash OS, storage controller và failover có thể tạo kết quả xấu hơn trực giác từ tên everysec. Phải hiểu failure mode và đo RPO chứ không suy luận tuyệt đối.

### 13.2. Rewrite khác fsync

- **Rewrite** làm gọn biểu diễn dữ liệu còn sống.
- **Fsync** yêu cầu đồng bộ các bytes ghi xuống storage.
- **Backup** sao chép bộ dữ liệu ra nơi có thể phục hồi.
- **Replication** truyền dữ liệu tới node khác.

Bốn cơ chế liên quan nhưng **không thay thế nhau**.

### 13.3. Không giải quyết exactly-once

Nếu client gửi EXEC/INCRBY, server xử lý nhưng reply bị mất, appendfsync always không thể nói cho client rằng request đã chạy. Retry non-idempotent vẫn cần operation ID và đối soát.

## 14. no-appendfsync-on-rewrite

Quan sát cấu hình:

~~~bash
redis-cli CONFIG GET no-appendfsync-on-rewrite
~~~

Ví dụ:

~~~conf
no-appendfsync-on-rewrite no
~~~

Trong những phiên bản phù hợp, lựa chọn này điều chỉnh fsync AOF khi background rewrite/save đang diễn ra.

### 14.1. Vì sao có tùy chọn này?

Trong lúc child ghi base lớn, parent đồng thời append/fsync có thể cạnh tranh I/O. Tránh fsync trong giai đoạn ấy có thể giảm latency do disk contention.

### 14.2. Đánh đổi durability

Giảm yêu cầu fsync có thể làm cửa sổ mất dữ liệu khi crash tăng. Không bật một cờ theo benchmark tốc độ mà chưa xét RPO.

### 14.3. Nếu disk chậm kéo dài

Cần xem storage latency, queue depth, tốc độ ghi, snapshot trùng lịch và khả năng nâng cấp storage thay vì chỉ tạm giảm fsync.

## 15. Dự toán dung lượng đĩa cho rewrite

Sai lầm phổ biến:

~~~text
Old AOF set = 1 GiB
New base dự kiến = 650 MiB
=> Chỉ cần 650 MiB free
~~~

Trong rewrite, Redis có thể giữ đồng thời:

- Bộ AOF cũ còn hợp lệ.
- Base mới đang được tạo.
- Incremental đang nhận writes.
- Tệp tạm/manifest.
- RDB snapshots, backups và file khác trên volume.

### 15.1. Ví dụ tính headroom

~~~text
Old AOF set:                  1,000 MiB
New base:                       650 MiB
Incremental trong rewrite:      180 MiB
Reserve:                        chưa tính
~~~

Có giai đoạn cần giữ **cả old set lẫn new files**. Không thể chỉ nhìn dung lượng file mới sau compact.

Dự toán:

\[
D_{\text{peak}}\approx
D_{\text{old}}+
D_{\text{new-base}}+
D_{\text{incremental}}+
D_{\text{other}}+
D_{\text{reserve}}
\]

Đây là mô hình capacity, không phải công thức Redis bảo đảm. Đặt margin theo tốc độ ghi, thời gian rewrite, hệ thống storage và file backup cùng volume.

### 15.2. Disk full giữa rewrite

Hậu quả có thể gồm child không ghi xong base, parent AOF append/fsync gặp lỗi, write errors hoặc startup recovery khó khăn.

**Không xóa manifest hoặc những incremental files đang được dùng** để lấy thêm chỗ trống. Ưu tiên tăng disk an toàn, kiểm tra dữ liệu đã backup và phục hồi theo runbook.

## 16. INFO persistence: đọc rewrite state

~~~bash
redis-cli INFO persistence
~~~

Các trường thường gặp tùy phiên bản:

| Trường | Ý nghĩa |
| --- | --- |
| **aof_enabled** | AOF có bật không |
| **aof_rewrite_in_progress** | Có rewrite đang chạy |
| **aof_rewrite_scheduled** | Có rewrite đang chờ |
| **aof_last_bgrewrite_status** | Kết quả rewrite nền gần nhất |
| **aof_current_size** | Kích thước AOF hiện tại |
| **aof_base_size** | Mốc cho auto-rewrite |
| **aof_last_write_status** | Trạng thái ghi AOF khi có |
| **aof_delayed_fsync** | Tín hiệu fsync bị trễ |
| **aof_last_cow_size** | COW của lần ghi nền gần nhất khi có |
| **rdb_bgsave_in_progress** | Có RDB save đang chạy |

Tên trường và mức độ hiện diện thay đổi theo Redis version.

### 16.1. Không nhầm kết quả lần trước với tác vụ hiện tại

Ví dụ giả định:

~~~text
aof_enabled:1
aof_rewrite_in_progress:1
aof_last_bgrewrite_status:ok
aof_current_size:209715200
aof_base_size:104857600
~~~

**aof_last_bgrewrite_status:ok** có thể chỉ phản ánh lần rewrite trước, trong khi in_progress=1 cho biết lần mới vẫn đang chạy.

### 16.2. Tiêu chí xác minh cuối

- in_progress về 0.
- last_bgrewrite_status phản ánh kết quả.
- Redis logs không có fork/I/O errors.
- Disk/RSS/latency trở lại mức hợp lý.
- Key vẫn đọc đúng.
- Backup/restore test còn hiệu lực.

Chỉ thấy file nhỏ đi không chứng minh nó có thể được dùng để khôi phục.

## 17. Crash ở các giai đoạn rewrite

### 17.1. Trước rewrite

Redis có bộ persistence hiện hành. Những write đã được fsync/replicate tùy cấu hình là dữ liệu có cơ hội được khôi phục; không suy ra toàn bộ write gần nhất đều bền.

### 17.2. Child đang tạo base

Bộ AOF cũ phải còn là đường phục hồi hợp lệ, trong khi file base mới có thể chưa xong. Multi-part AOF được thiết kế để quản lý chuyển trạng thái.

Dữ liệu chưa fsync vẫn có thể mất khi crash, đặc biệt nếu storage bị lỗi vật lý hoặc write traffic rất cao.

### 17.3. Chuyển manifest

Redis quản lý manifest để chọn bộ file được dùng. Không tự chọn file có timestamp mới nhất hoặc tự đổi sequence khi server không khởi động.

Cần bảo toàn logs, file, manifest, chọn đúng phiên bản và chạy quy trình recovery đã kiểm chứng.

### 17.4. Sau rewrite

Base mới và incremental hợp lệ tiếp tục phục vụ startup; những writes tiếp theo vẫn append vào AOF theo chính sách hiện tại. Rewrite không đóng băng trạng thái dataset.

## 18. AOF bị cắt dở, corruption và kiểm tra

~~~bash
redis-cli CONFIG GET aof-load-truncated
~~~

Ở phiên bản hỗ trợ, tham số này có thể cho phép Redis xử lý một số tình huống **phần cuối AOF bị cắt dở** sau sự cố.

**Nó không sửa được mọi lỗi**: file base hỏng, manifest tham chiếu file thiếu, bytes sai ở giữa, format không tương thích hoặc lỗi dữ liệu nghiệp vụ.

### 18.1. redis-check-aof

Redis cung cấp công cụ **redis-check-aof** theo format/phiên bản để kiểm tra hoặc hỗ trợ sửa lỗi. Chạy chế độ sửa **--fix** có thể cắt bỏ dữ liệu.

Không chạy --fix trực tiếp trên bộ AOF production đang live. Cần:

1. Cách ly instance và giữ bản gốc.
2. Tạo bản sao nguyên vẹn của manifest và mọi file liên quan.
3. Dùng đúng công cụ hỗ trợ phiên bản.
4. Kiểm tra trước khi sửa.
5. Đánh giá phần dữ liệu có thể mất.
6. Chỉ sửa trên bản sao được chấp thuận.
7. Restore trên test instance, rồi đối soát nghiệp vụ.

### 18.2. Không nhầm permission error với corruption

Redis có thể không đọc/ghi AOF vì ownership, read-only filesystem, mount config, SELinux/AppArmor hoặc quota. Kiểm tra nguyên nhân trước khi sửa file; không mở quyền toàn bộ filesystem như giải pháp tạm.

## 19. Backup multi-part AOF nhất quán

Một bộ file minh họa:

~~~text
appendonlydir/
  appendonly.aof.manifest
  appendonly.aof.5.base.rdb
  appendonly.aof.5.incr.aof
  appendonly.aof.6.incr.aof
~~~

Backup cần **manifest và tất cả files được tham chiếu**, cùng config/Redis version cần để restore.

### 19.1. Copy từng file khi Redis đang ghi có rủi ro

~~~text
T0: copy manifest
T1: Redis rewrite thành công, đổi manifest
T2: copy base
T3: copy incremental
~~~

Các file được lấy ở những thời điểm khác nhau có thể không thuộc cùng một bộ hợp lệ.

### 19.2. Chiến lược sao lưu

Tùy hạ tầng:

- Filesystem/volume snapshot nhất quán phù hợp với Redis.
- Backup tooling/provider APIs chuyên dụng.
- Dừng server/dừng ghi có kiểm soát khi cần bản sao file tĩnh.
- Tạo RDB snapshot hoàn chỉnh như một phương án backup riêng.
- Lưu backup ngoài failure domain, kèm config/ACL metadata phù hợp.
- Kiểm thử restore định kỳ.

Snapshot Redis độc lập không tự tạo transaction nhất quán với SQL nếu workflow ghi cả hai hệ thống.

## 20. Restore trên instance cô lập

~~~text
Chuẩn bị:
  Redis version hỗ trợ format.
  Volume sạch và đủ free disk.
  Manifest cùng toàn bộ files được tham chiếu.
  Cấu hình appendonly/appenddirname/dir tương ứng.

Thực hiện:
  Dừng instance đích nếu đang chạy.
  Đặt bộ backup vào đường dẫn hợp lệ.
  Kiểm tra owner và file permissions.
  Khởi động Redis để nạp base và incremental.
  Đọc logs, INFO persistence.
  Xác minh keys, types, TTL và dữ liệu mẫu.
  Đối soát nghiệp vụ rồi mới mở traffic.
~~~

### 20.1. Không copy đè trên Redis đang chạy

Redis có state RAM và file handles đang mở; copy đè AOF trực tiếp lên một primary đang phục vụ có thể khiến state và persistence không khớp.

### 20.2. Không xóa incremental để rollback tùy tiện

Incremental có thể chứa writes mới sau base. Xóa chúng có thể khiến dữ liệu mất, không phải một thao tác compact an toàn.

### 20.3. Lưu ý TTL khi restore

Một key có TTL còn sống lúc backup có thể đã hết hạn khi Redis startup sau downtime. Do đó số key sau restore có thể khác; cần xét timestamp, TTL và mục tiêu khôi phục.

## 21. Replication, failover và độ bền dữ liệu

Redis replication thường bất đồng bộ. Khi client ghi trên primary:

~~~mermaid
flowchart LR
    A["Client"] --> B["Redis primary"]
    B --> C["Dataset RAM"]
    B --> D["AOF append/fsync"]
    B --> E["Replica nhận write bất đồng bộ"]
    D --> F["Disk local"]
~~~

Một phản hồi write thành công từ primary **không nhất thiết** chứng minh:

- Replica đã nhận thay đổi.
- Replica đã fsync thay đổi.
- Local disk đã fsync theo mọi mức bảo đảm mong muốn.
- Failover sẽ chọn một replica có đủ writes mới nhất.

### 21.1. BGREWRITEAOF không tạo replication đồng bộ

AOF rewrite chỉ làm gọn bộ persistence ở **node đang chạy rewrite**. Nó không gửi một snapshot consensus tới toàn bộ replica và không tạo giao dịch phân tán.

Các replica có cấu hình persistence và tiến trình background riêng. Không coi primary rewrite thành công là dấu hiệu mọi replica đều có AOF mới.

### 21.2. WAIT và WAITAOF

Những lệnh có thể tăng mức xác nhận sau write trong các phiên bản phù hợp:

- **WAIT**: chờ số replica xác nhận đã nhận những writes trước đó theo ngữ nghĩa Redis.
- **WAITAOF**: ở các phiên bản hỗ trợ, chờ các điều kiện ghi AOF ở local/replica.

Chúng có thể nâng mức đảm bảo nhưng **không biến Redis thành hệ thống strong-consistency tuyệt đối** và không giải quyết mọi trường hợp mất dữ liệu qua failover.

### 21.3. Failover quanh rewrite

Nếu primary thay đổi ngay lúc BGREWRITEAOF đang chạy, cần xác định role mới của từng node, trạng thái AOF riêng của chúng và cấu hình persistence. Không gửi lệnh vận hành theo danh sách primary cũ mà không cập nhật topology.

## 22. Redis Cluster: persistence theo node, không phải toàn cụm

Redis Cluster chia key theo hash slot. **Mỗi Redis process có bộ file AOF và trạng thái rewrite riêng**.

~~~text
Primary A:
  appendonlydir A
  aof_rewrite_in_progress A

Primary B:
  appendonlydir B
  aof_rewrite_in_progress B

Primary C:
  appendonlydir C
  aof_rewrite_in_progress C
~~~

Hệ quả:

1. BGREWRITEAOF trên A không rewrite bộ file của B.
2. Disk free trên A không đại diện disk free trên B.
3. Backup một node không phải backup đầy đủ của Cluster.
4. Rewrite đồng loạt trên nhiều node có thể gây peak fork/COW và I/O.
5. Khi failover, phải kiểm tra cấu hình persistence trên primary mới.

### 22.1. Tránh đồng loạt rewrite trên cùng host/storage

Nếu ba primary dùng chung host hay disk backend, việc fork và ghi base cùng lúc có thể làm latency tăng, memory pressure hoặc I/O saturation.

Điều phối tác vụ dựa trên tải và capacity; không chỉ kích BGREWRITEAOF đồng thời trên mọi node vì tiện thao tác.

### 22.2. Managed Redis

Provider có thể giới hạn CONFIG, BGREWRITEAOF và truy cập file AOF vật lý. Khi đó sử dụng API, backup feature và monitoring được hỗ trợ; không cố dùng shell script đụng vào appendonlydir không có quyền truy cập.

## 23. Java/Lettuce: quan sát AOF an toàn

Ứng dụng Java nghiệp vụ thông thường **không nên tự gọi BGREWRITEAOF**. Một công cụ theo dõi có thể dùng INFO persistence để hiển thị trạng thái và phát cảnh báo.

Ví dụ Lettuce trên Redis standalone local:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class PersistenceMonitor {

    public String readPersistenceInfo() {
        RedisClient client =
            RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisCommands<String, String> commands = connection.sync();
            return commands.info("persistence");
        } finally {
            client.shutdown();
        }
    }
}
~~~

Ví dụ chỉ để minh họa, chưa có TLS/auth/Cluster setup. Trong production, RedisClient thường được tái sử dụng theo vòng đời ứng dụng, không tạo mới cho mỗi HTTP request.

### 23.1. Parse INFO theo field name

INFO trả text gồm các cặp tên–giá trị. Java nên:

1. Bỏ qua dòng trống và dòng comment.
2. Tách ở dấu hai chấm đầu tiên.
3. Chuyển số với kiểm tra format/range.
4. Cho phép field mới hoặc field thiếu theo version.
5. Không kết luận rewrite thành công chỉ vì một trường status đang là ok.

### 23.2. Phân loại health

Pseudo-code:

~~~text
info = read INFO persistence

if aof_enabled != 1:
    report AOF_DISABLED
else if aof_rewrite_in_progress == 1:
    report REWRITE_RUNNING
else:
    report aof_last_bgrewrite_status

check aof_delayed_fsync trend
compare aof_current_size / aof_base_size
join metrics for disk free and Redis RSS
~~~

Host disk free thường cần node exporter/monitoring system ngoài INFO Redis.

### 23.3. Quyền vận hành

Nếu cần trang admin kích hoạt rewrite, phải có phân quyền mạnh, audit và rate limit, và nên cân nhắc để operator orchestration thay vì endpoint HTTP trong app nghiệp vụ.

Không để một request chưa xác thực gây fork/rewrite và làm nghẽn storage.

## 24. Metrics và cảnh báo

| Metric | Câu hỏi cần trả lời |
| --- | --- |
| **aof_enabled** | Node có bật AOF đúng chính sách? |
| **aof_current_size** | AOF đang tăng nhanh không? |
| **aof_base_size** | Rewrite trigger có gần không? |
| **aof_rewrite_in_progress** | Có tác vụ đang chạy không? |
| **aof_rewrite_scheduled** | Có tác vụ bị hoãn không? |
| **aof_last_bgrewrite_status** | Rewrite gần nhất có thành công? |
| **aof_delayed_fsync** | I/O có gây fsync delay? |
| **aof_last_cow_size** | Fork/COW tốn memory bao nhiêu? |
| **used_memory_rss** | Redis đang dùng bao nhiêu RSS? |
| **disk_free_bytes** | Volume có đủ headroom? |
| **disk_write_latency** | Storage có bị nghẽn? |
| **restore_test_success** | Backup có thực sự restore được? |

Các tên metric như disk_free_bytes và restore_test_success là **gợi ý cho hệ thống giám sát**, không nhất thiết là field Redis INFO.

### 24.1. Những cảnh báo nên có

- Rewrite lỗi lặp lại.
- AOF tăng quá nhanh hoặc lâu không compact.
- Disk free thấp hơn margin thực tế của rewrite.
- aof_delayed_fsync tăng trong giờ tải.
- Fork failed, COW cao, OOM hoặc Redis restart.
- Rewrite chạy lâu bất thường.
- Backup/restore test thất bại hoặc quá hạn.
- p99 write latency tăng quanh thời điểm background persistence.

Không dùng một ngưỡng free disk như 10% cho mọi dataset; cần đo peak files và throughput của từng node.

## 25. Runbook trước, trong và sau BGREWRITEAOF

### 25.1. Preflight chỉ đọc

~~~bash
redis-cli INFO server
redis-cli INFO persistence
redis-cli INFO memory
redis-cli INFO replication
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfsync
redis-cli CONFIG GET auto-aof-rewrite-percentage
redis-cli CONFIG GET auto-aof-rewrite-min-size
redis-cli CONFIG GET aof-use-rdb-preamble
~~~

Kết hợp metrics filesystem/host để biết disk free và COW headroom. Kiểm tra đúng Redis node/role/topology, không đang có rewrite khác và không có maintenance nặng trùng lịch.

### 25.2. Thực hiện khi đủ điều kiện

~~~bash
redis-cli BGREWRITEAOF
~~~

Chỉ chạy trên instance được phép, có theo dõi đầy đủ và khả năng xử lý lỗi.

### 25.3. Quan sát

~~~bash
redis-cli INFO persistence
redis-cli INFO memory
redis-cli LATENCY LATEST
redis-cli SLOWLOG GET 10
~~~

Chạy kiểm tra định kỳ theo công cụ giám sát, không polling dày đặc. SLOWLOG phản ánh một phần server execution chứ không đo toàn bộ latency end-to-end của Java.

### 25.4. Xác minh

- in_progress về 0.
- last_bgrewrite_status phản ánh kết quả cuối.
- Logs không có persistence/fork/I/O errors.
- Disk và RAM không bất thường.
- Những key test/nghiệp vụ vẫn có trạng thái đúng.
- Backup process và restore test còn khả dụng.

### 25.5. Khi rewrite thất bại

1. Giữ nguyên bộ AOF/manifest hiện tại.
2. Thu thập log, INFO persistence, disk/memory metrics.
3. Khắc phục nguyên nhân (disk, fork, permissions, storage).
4. Không tự xóa những tệp đang được manifest dùng.
5. Chỉ thử rewrite lại khi đủ headroom.
6. Nếu khôi phục dữ liệu cần thiết, dùng backup và restore runbook trên môi trường cô lập.

## 26. Case study: AOF 80 GiB, disk còn 16 GiB

Một Redis primary có:

~~~text
Dataset trong RAM:             25 GiB
AOF hiện tại:                  80 GiB
Base size sau rewrite trước:   30 GiB
Dung lượng volume:            120 GiB
Đã dùng:                      104 GiB
Còn trống:                     16 GiB
Write rate:                    10 MiB/s
~~~

Operator muốn chạy BGREWRITEAOF ngay để AOF nhỏ lại. Đây là một quyết định nhiều rủi ro.

### 26.1. Vì sao chưa nên bắt đầu?

Trong rewrite có thể cần giữ bộ AOF cũ, ghi base mới và incremental mới cùng lúc. Với 16 GiB free, **disk có thể đầy trước khi Redis chuyển manifest thành công**.

Dù base mới nhỏ hơn 80 GiB, điều đó không đủ chứng minh peak occupancy an toàn.

### 26.2. Kế hoạch hợp lý hơn

1. Kiểm tra AOF current/base size, disk utilization, log và write latency.
2. Ước lượng thời gian rewrite và số byte write phát sinh trong lúc đó.
3. Kiểm tra RAM/COW headroom và container limit.
4. Tăng dung lượng volume hoặc di chuyển storage theo một kế hoạch có thể rollback.
5. Không xóa manifest/incremental để lấy chỗ.
6. Khi đủ dung lượng, chọn thời điểm phù hợp và chạy rewrite.
7. Theo dõi kết quả; chỉ cleanup qua cơ chế Redis/quy trình được xác nhận.
8. Kiểm thử backup/restore độc lập.

### 26.3. Những cách xử lý sai

- Đổi appendfsync no chỉ để làm AOF nhỏ ngay.
- Xóa những file tên cũ mà không biết manifest có dùng.
- Copy đè một base mới lên Redis đang chạy.
- Gửi BGREWRITEAOF liên tục khi lần trước lỗi ENOSPC.
- Tin rằng bộ file có timestamp mới nhất chắc chắn đủ để restore.

## 27. Bài thực hành trên Redis local hoặc staging

Mọi thao tác chỉ dành cho Redis test, key prefix **lab:aof:**. Không thử trên production hoặc dữ liệu quan trọng.

### Bài 1 — Kiểm tra persistence

~~~bash
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfsync
redis-cli INFO persistence
~~~

Ghi lại AOF enabled, fsync policy và trạng thái rewrite.

### Bài 2 — Lịch sử lệnh và trạng thái cuối

~~~bash
redis-cli SET lab:aof:counter 0
redis-cli INCRBY lab:aof:counter 10
redis-cli INCRBY lab:aof:counter 20
redis-cli INCRBY lab:aof:counter 30
redis-cli GET lab:aof:counter
~~~

Kết quả dự kiến **60**. Giải thích vì sao replay đủ toàn bộ lịch sử và tái tạo gọn trạng thái có thể khác nhau về kích thước.

### Bài 3 — Trigger BGREWRITEAOF

Trên Redis lab có AOF enabled:

~~~bash
redis-cli INFO persistence
redis-cli BGREWRITEAOF
redis-cli INFO persistence
~~~

Quan sát tới khi rewrite thực sự kết thúc, kiểm tra aof_last_bgrewrite_status và sự thay đổi current/base size.

### Bài 4 — Nhận diện manifest

Trên instance test có quyền quan sát volume, phân biệt manifest, base, incremental và file tạm trong appenddirname.

**Chỉ quan sát; không sửa hoặc xóa bất cứ tệp nào khi Redis đang hoạt động.**

### Bài 5 — Tính ngưỡng tự động

Giả sử base=100 MiB, percentage=100, min-size=64 MiB. Tính ngưỡng khoảng 200 MiB. Nếu percentage=50, ngưỡng theo mô hình là khoảng 150 MiB, khi các điều kiện khác được thỏa.

### Bài 6 — So sánh fsync policies

Lập bảng ưu/nhược cho:

~~~conf
appendfsync always
appendfsync everysec
appendfsync no
~~~

Giải thích tác động tới latency, I/O và khả năng mất dữ liệu khi crash.

### Bài 7 — Tính incremental growth

Cho write rate 20 MiB/s, rewrite mất 120 giây:

\[
20\times120 = 2400\ \text{MiB}
\]

Ước lượng headroom cần thiết khi bộ AOF cũ 2 GiB, base mới dự kiến 1,3 GiB, chưa tính reserve/temporary files. Vì sao không chỉ dành 1,3 GiB free?

### Bài 8 — RDB preamble

Quan sát aof-use-rdb-preamble. Giải thích vì sao base có đuôi .rdb vẫn là thành phần của AOF và incremental file vẫn cần cho các writes sau snapshot.

### Bài 9 — Crash giữa rewrite

Vẽ ba thời điểm: trước fork, đang tạo base, sau chuyển manifest. Với mỗi thời điểm giải thích bộ persistence hợp lệ, rủi ro write chưa fsync và lý do không tự xóa file mới/cũ.

### Bài 10 — Restore test

Tạo backup đúng cách bằng công cụ/volume snapshot test, phục hồi trên Redis instance khác:

1. Dùng Redis version tương thích.
2. Giữ manifest và mọi file tham chiếu.
3. Cấu hình dir/appenddirname/appendonly chính xác.
4. Khởi động và kiểm tra Redis logs.
5. Đọc key lab:aof:counter, types, TTL.
6. Ghi lại thời gian restore, lỗi và kết quả đối soát.

### Bài 11 — Java monitoring

Dùng class PersistenceMonitor ở mục 23, parse các field INFO và lập điều kiện cảnh báo khi rewrite lỗi, quá lâu hoặc fsync delay tăng.

### Bài 12 — Thiết kế Cluster production

Một Cluster có sáu primary, mỗi node 20 GiB RAM, AOF everysec và ghi liên tục. Thiết kế cơ chế auto-rewrite, chính sách tránh fork đồng loạt, backup, RPO/RTO, disk alert, restore testing và phân công trách nhiệm vận hành.

## 28. Câu hỏi tự đánh giá

1. AOF phục vụ khôi phục Redis ra sao?
2. Vì sao AOF có thể lớn dù dataset hiện tại nhỏ?
3. BGREWRITEAOF khác BGSAVE thế nào?
4. Rewrite có giữ toàn bộ lịch sử request không?
5. Vì sao child process cần fork và COW?
6. Rewrite có thể làm tăng RSS như thế nào?
7. Redis 7+ có các loại file nào trong multi-part AOF?
8. Manifest xác định bộ file khôi phục như thế nào?
9. Vì sao không nên sửa seq hoặc đổi tên tệp trong manifest?
10. Base file .rdb có nghĩa AOF đã bị tắt không?
11. Incremental files lưu những gì?
12. Tại sao Redis cần giữ writes xảy ra trong lúc child tạo base?
13. Vì sao không thể xóa file cũ chỉ dựa vào timestamp?
14. auto-aof-rewrite-percentage tính trên mốc nào?
15. auto-aof-rewrite-min-size có mục đích gì?
16. BGREWRITEAOF trả phản hồi thì rewrite đã xong chưa?
17. appendfsync everysec có bảo đảm tuyệt đối không mất quá một giây không?
18. Rewrite khác fsync và backup thế nào?
19. no-appendfsync-on-rewrite ảnh hưởng durability ra sao?
20. Vì sao rewrite có thể làm đầy disk tạm thời?
21. aof_rewrite_in_progress và aof_last_bgrewrite_status nên được đọc cùng nhau thế nào?
22. Nếu child rewrite lỗi, có nên tự xóa manifest không?
23. aof-load-truncated có chữa được mọi corruption không?
24. redis-check-aof --fix có thể gây mất dữ liệu gì?
25. Backup multi-part AOF phải giữ các file nào?
26. Vì sao không copy các file AOF lần lượt trong lúc live write?
27. Restore test cần kiểm tra điều gì ngoài startup thành công?
28. TTL ảnh hưởng so sánh số key sau restore như thế nào?
29. Mỗi Redis Cluster node có bộ persistence riêng không?
30. BGREWRITEAOF trên primary A có ảnh hưởng trực tiếp AOF của B không?
31. Replication/failover có được giải quyết bởi rewrite không?
32. Vì sao Java business API không nên gọi BGREWRITEAOF mỗi request?
33. Những metrics nào giúp phát hiện nguy cơ disk full trước rewrite?
34. Vì sao AOF không phù hợp làm audit log nghiệp vụ?
35. RPO, RTO, disk, COW memory và restore test liên hệ ra sao?

## 29. Tổng kết và quy tắc vận hành

Để vận hành AOF an toàn, cần trả lời năm câu hỏi:

1. **Redis đang lưu dữ liệu bằng gì?** Biết appendonly, appendfsync, version và aof-use-rdb-preamble.
2. **Khi nào rewrite?** Theo dõi auto-rewrite threshold, current/base size và trạng thái BGREWRITEAOF.
3. **Bộ file nào hợp lệ?** Với Redis 7+, giữ manifest, base và toàn bộ incremental được tham chiếu.
4. **Có đủ tài nguyên không?** Capacity plan cho disk peak, fork/COW RAM, CPU/I/O và write rate.
5. **Khôi phục được không?** Có backup nhất quán ngoài failure domain, runbook và restore test định kỳ.

**Điểm cần nhớ:** **AOF rewrite tạo biểu diễn gọn hơn của trạng thái Redis đang tồn tại**, nhưng không phải backup, không thay thế fsync và không tự bảo đảm exactly-once. **Redis 7+ sử dụng manifest để quản lý bộ base/incremental files**, nên mọi thao tác xóa/đổi tên tệp thủ công trên Redis đang chạy đều có nguy cơ phá recovery. Hãy quan sát INFO persistence, giữ đủ headroom disk/RAM, hiểu fsync và failover, rồi kiểm thử restore trên instance độc lập trước khi tin rằng hệ thống đã có persistence đáng tin cậy.
