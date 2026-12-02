# Sao lưu RDB, AOF và cấu hình cần thiết

## 1. Vì sao có Redis replication vẫn phải sao lưu?

Một ứng dụng Java dùng Redis để giữ giỏ hàng, session, cache, bộ đếm, Sorted Set bảng xếp hạng hoặc Redis Streams thường cần khôi phục sau sự cố. Khi primary mất điện, **replica** có thể nhận vai trò mới nhưng không bảo đảm giữ được mọi ghi chưa đồng bộ. Nếu ứng dụng chạy nhầm **FLUSHDB**, đặt TTL sai hoặc xóa key, lệnh lỗi có thể được truyền ngay sang replica. Replication làm tăng **khả năng sẵn sàng**, chứ không giữ được một bản lịch sử độc lập để quay lại trước lỗi logic.

Muốn phục hồi, cần một bộ sao lưu gồm **dữ liệu**, **cấu hình có ý nghĩa tái tạo**, **danh tính và bí mật quản trị được lưu an toàn**, cùng **quy trình restore đã kiểm thử**.

~~~mermaid
flowchart LR
    A["Java / Lettuce"] --> B["Redis primary"]
    B -->|"Replication bất đồng bộ"| C["Redis replica"]
    B -->|"RDB snapshot hoặc bộ AOF nhất quán"| D["Backup staging"]
    D -->|"Mã hóa, checksum, upload"| E["Offsite/immutable storage"]
    F["redis.conf + ACL + TLS + module + manifests"] --> E
    E -->|"Restore drill"| G["Redis isolated recovery"]
    G -->|"Kiểm tra key, TTL, dữ liệu nghiệp vụ"| H["Go/No-go"]
~~~

Ví dụ, khi một đợt nâng cấp Redis bị rollback vì lỗi client, một file **dump.rdb** được sao lưu có thể giúp khôi phục dữ liệu đến thời điểm snapshot, nhưng nếu thiếu ACL user, TLS certificates, module, topology và cấu hình persistence, ứng dụng vẫn có thể **không kết nối hoặc không đọc được key**. Ngược lại, lưu trữ đầy đủ **redis.conf** mà không lưu RDB/AOF cũng không phục hồi được dữ liệu.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **RDB, AOF, RDB+AOF, replication và backup offsite** theo RPO/RTO.
2. Tạo và xác minh một **RDB snapshot** bằng BGSAVE, INFO persistence, LASTSAVE; lưu bản snapshot ổn định ngoài thư mục dữ liệu.
3. Nhận diện **multi-part AOF từ Redis 7.0** gồm BASE, INCR và manifest; sao lưu nhất quán khi kiểm soát AOF rewrite.
4. Hiểu quy trình **BACKUP START, STATUS, LIST, SEAL, CLEANUP** được hỗ trợ từ Redis Open Source 8.10.
5. Xác định file cấu hình, ACL, TLS, module, Sentinel/Cluster metadata và cấu hình hạ tầng cần khôi phục cùng dữ liệu.
6. Xây dựng lịch sao lưu, checksum, mã hóa, retention/immutability, giám sát và diễn tập khôi phục.
7. Thực hành RDB và AOF trên **Redis lab độc lập**, không ghi đè Redis đang hoạt động.
8. Nhận diện rủi ro backup **theo từng shard** của Redis Cluster và giới hạn của khôi phục xuyên Redis/SQL.

## 2. RPO, RTO và bản đồ các phương pháp bảo vệ dữ liệu

### 2.1. Hai mục tiêu không được trộn lẫn

- **RPO (Recovery Point Objective):** khoảng dữ liệu tối đa doanh nghiệp chấp nhận mất tính theo thời điểm. Ví dụ RPO 5 phút nghĩa là cần có đường khôi phục đủ gần sự cố để không mất quá khoảng dữ liệu mục tiêu, **không** bảo đảm thực tế luôn đạt.
- **RTO (Recovery Time Objective):** khoảng thời gian mục tiêu để dịch vụ trở lại trạng thái có thể dùng sau sự cố.

Giả sử:

~~~text
12:00  RDB hoàn tất
12:04  Ứng dụng SET order:42 paid
12:07  Redis mất toàn bộ máy và disk
12:10  Dùng RDB 12:00 phục hồi
~~~

Bản RDB 12:00 chỉ chứa trạng thái tại thời điểm snapshot; thay đổi 12:04 có thể không có trong bản khôi phục. Nếu có một bộ **AOF đủ và nhất quán** hoặc backup mới hơn, RPO thực tế có thể tốt hơn.

**Không thể suy RPO từ câu “Redis dùng appendfsync everysec” một cách đơn giản** nếu chỉ có bản AOF đã chuyển ra offsite mỗi ngày: fsync policy quyết định độ bền **trên đĩa Redis hiện tại**, còn thời điểm backup/offsite quyết định bản sao còn sống khi mất toàn bộ máy/vùng.

### 2.2. Bảng so sánh

| Biện pháp | Giữ gì? | Giá trị | Không thay thế được |
| --- | --- | --- | --- |
| **RDB** | Dataset tại một thời điểm snapshot | Gọn, phù hợp sao lưu và phục hồi từ checkpoint | Các ghi sau thời điểm snapshot |
| **AOF** | Nhật ký ghi để dựng lại dataset; Redis 7+ có nhiều phần | RPO local có thể ngắn hơn tùy fsync/backup | Backup offsite, chữa lỗi logic, giao dịch ngoài Redis |
| **RDB + AOF** | Hai cơ chế persistence | Tính linh hoạt phục hồi, bản RDB cho backup | Quy trình backup/restore thực sự |
| **Replica** | Trạng thái được nhân bản bất đồng bộ | Khả dụng/failover, có thể là nguồn để lấy snapshot | Lịch sử độc lập khi DEL/FLUSH lan truyền |
| **Offsite backup** | Bản tách khỏi primary/failure domain | Phục hồi khi mất node/volume/region | Giảm latency ứng dụng, đảm bảo RPO tự động |
| **Immutable backup** | Bản backup có bảo vệ chống sửa/xóa theo retention | Giảm rủi ro ransomware/xóa nhầm | Quyền quản trị, mã hóa và restore drill |
| **Transactional outbox ở SQL** | Ghi và sự kiện thuộc transaction SQL | Đối soát quy trình đa hệ | Sao lưu chính bản Redis không còn tái tạo được |

### 2.3. Chiến lược theo tính chất workload

| Workload Redis | Hướng cân nhắc |
| --- | --- |
| Cache-aside dựng lại từ PostgreSQL | Có thể không cần backup mọi cache key; ưu tiên bảo vệ nguồn SQL và quy trình warmup |
| Session làm gián đoạn người dùng khi mất | Snapshot/AOF theo RPO, có thể chấp nhận đăng nhập lại ở mức đã định |
| Counter/leaderboard analytics | Đánh giá có thể tái tổng hợp từ event log không trước khi đầu tư backup liên tục |
| Redis Streams làm event queue quan trọng | AOF + snapshot/offsite, kiểm tra consumer groups/PEL, idempotency và recovery |
| Redis giữ dữ liệu nghiệp vụ khó tái tạo | RPO/RTO nghiêm ngặt, backup được kiểm chứng, HA và kế hoạch DR; cân nhắc nguồn giao dịch có durability phù hợp |

**Câu hỏi trước khi viết script backup:** dữ liệu nào có thể dựng lại, dữ liệu nào không, tối đa mất bao lâu và cần đưa dịch vụ trở lại trong bao lâu?

### 2.4. Một backup hợp lệ cần nhiều điều kiện

Một file có tên **backup.rdb** không đương nhiên là bản sao lưu có thể sử dụng. Tiêu chuẩn tối thiểu:

~~~text
Backup artifact tồn tại
  AND chứa dữ liệu mong đợi
  AND toàn bộ thành phần của bộ file nhất quán
  AND file không bị hỏng / checksum khớp
  AND có key/chứng chỉ giải mã
  AND đúng phiên bản Redis/module có thể đọc
  AND bản ở failure domain độc lập
  AND đã có restore drill thành công
~~~

Trạng thái backup “đã upload thành công” mà chưa kiểm tra khả năng restore chỉ chứng minh **đã vận chuyển bytes**, không chứng minh hệ thống hồi phục.

## 3. RDB: snapshot, BGSAVE và trạng thái file an toàn để sao chép

### 3.1. RDB là ảnh chụp dữ liệu tại một thời điểm

Redis có thể tạo snapshot RDB tự động theo cấu hình **save** hoặc theo lệnh:

~~~text
BGSAVE
~~~

Thông thường Redis thực hiện **fork()** một child process để ghi snapshot, trong khi parent vẫn phục vụ client. Child tạo file tạm, hoàn thành rồi Redis chuyển sang tên file RDB đích bằng thao tác atomic rename. Vì vậy, bản **dump.rdb đã hoàn tất** là một file ổn định, có thể copy khi Redis tiếp tục phục vụ request.

~~~mermaid
sequenceDiagram
    participant O as Backup operator
    participant P as Redis parent
    participant C as Redis child
    participant F as RDB file
    O->>P: BGSAVE
    P-->>O: Background saving started
    P->>C: fork()
    C->>F: Ghi temp RDB từ snapshot
    Note over P: Parent tiếp tục xử lý ghi
    C->>F: Hoàn tất và atomic rename
    O->>P: INFO persistence / LASTSAVE
    P-->>O: BGSAVE complete, status ok
    O->>F: Sao chép RDB đã hoàn tất ra backup storage
~~~

**RDB không chứa “các lệnh ghi xảy ra sau thời điểm snapshot”** chỉ vì parent vẫn chạy. Đây là lựa chọn point-in-time, không phải continuous log.

### 3.2. Những tham số chính

~~~conf
# Minh họa Redis Open Source tự vận hành
dir /var/lib/redis
dbfilename dump.rdb

# Mẫu trigger snapshot, chọn theo tải/RPO thực tế
save 900 1
save 300 10
save 60 10000

rdbcompression yes
rdbchecksum yes
stop-writes-on-bgsave-error yes
~~~

| Cấu hình | Tác dụng |
| --- | --- |
| **dir** | Thư mục làm việc/data dir của instance |
| **dbfilename** | Tên RDB file, thường **dump.rdb** |
| **save seconds changes** | Điều kiện snapshot khi đủ thay đổi trong khoảng thời gian |
| **rdbcompression** | Cơ chế nén phù hợp khi ghi RDB |
| **rdbchecksum** | Kiểm tra checksum RDB |
| **stop-writes-on-bgsave-error** | Có thể ngăn ghi nếu snapshot background thất bại theo policy |

Các dòng **save** trên là ví dụ cấu hình phổ biến, **không phải lịch backup offsite**. Redis ghi snapshot cùng data volume; nếu volume bị xóa/mất, RDB có thể mất theo. Phải **sao chép sang vùng lưu trữ khác**.

### 3.3. Kiểm tra vị trí thực trước khi sao chép

~~~bash
# Chỉ chạy trên endpoint có quyền admin, đúng node.
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET dir
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET dbfilename
redis-cli -h 127.0.0.1 -p 6379 INFO persistence
redis-cli -h 127.0.0.1 -p 6379 LASTSAVE
~~~

Từ kết quả **dir** và **dbfilename**, lấy chính xác đường dẫn file RDB được Redis sử dụng. Đừng tự đoán **/var/lib/redis/dump.rdb** trên Docker, Kubernetes, Redis Cloud hoặc cấu hình tùy chỉnh.

Nếu dùng Redis Cloud/managed Redis, nhiều lệnh CONFIG/BGSAVE và filesystem có thể không được cấp quyền; cần dùng **snapshot/backup API chính thức của nhà cung cấp**, không tìm cách đọc underlying volume ngoài hợp đồng dịch vụ.

### 3.4. BGSAVE không hoàn tất ngay khi trả response

~~~bash
redis-cli -p 6379 BGSAVE
redis-cli -p 6379 INFO persistence
redis-cli -p 6379 LASTSAVE
~~~

BGSAVE trả rằng child process đã bắt đầu hoặc việc lưu đã được xếp lịch; **không có nghĩa dump.rdb mới đã hoàn tất**. Xem:

- **rdb_bgsave_in_progress=0** sau khi child kết thúc.
- **rdb_last_bgsave_status=ok**.
- **rdb_last_save_time** / LASTSAVE thay đổi phù hợp thời điểm job.
- File RDB tồn tại và đọc được khi copy/check.

**LASTSAVE tính theo giây**, nên hai snapshot hoàn tất trong cùng một giây có thể không đổi giá trị hiển thị; không dùng duy nhất điều kiện LASTSAVE tăng để chứng minh một snapshot mới hoàn thành. Kết hợp INFO persistence, job logs và xác minh artifact.

Nếu AOF rewrite đang chạy, BGSAVE có thể bị từ chối; **BGSAVE SCHEDULE** cho phép lịch chạy khi có thể trong phiên bản hỗ trợ. Không coi response “scheduled” là artifact đã xuất hiện.

### 3.5. SAVE đồng bộ và BGSAVE khác nhau

~~~text
SAVE   -> đồng bộ, chặn server trong quá trình lưu
BGSAVE -> tạo snapshot background qua fork khi có thể
~~~

Trên một Redis production bận, **không dùng SAVE đồng bộ để backup theo lịch** vì có thể làm toàn bộ client bị trì hoãn. BGSAVE thích hợp hơn trong đa số trường hợp, nhưng bản thân fork/CoW vẫn có chi phí RAM/latency.

### 3.6. Vì sao RDB hoàn tất thường có thể copy online?

Redis ghi RDB vào file tạm rồi **atomic rename** đến tên ổn định sau khi hoàn thành. Khi một file dump.rdb cũ đang được copy, snapshot mới có thể được tạo và thay thế tại tên path. Tác vụ backup phải bảo đảm đã **mở/giữ đúng nội dung file được chọn** (hoặc dùng filesystem snapshot/cơ chế backup) và ghi metadata thời điểm tương ứng, tránh xem output của lệnh BGSAVE hiện tại như đảm bảo về file do một job khác đồng thời tạo.

Trong production, lịch backup nên được **điều phối để chỉ một quy trình chiếm quyền tạo/chụp**; có thể dùng bản sao từ replica để giảm ảnh hưởng lên primary khi topology và độ trễ replication cho phép.

### 3.7. Sao lưu từ replica có những đánh đổi riêng

Lấy RDB từ replica có thể giảm tải trên primary, nhưng:

- Replica có thể **chậm hơn primary**, nên RPO snapshot thực tế có thể cũ hơn thời gian gọi.
- Replica có thể đang full sync, bận snapshot hoặc gặp lỗi disk.
- Role có thể thay đổi do failover; endpoint “replica” không phải role bất biến.
- Dù RDB được tạo thành công, application có thể vẫn thiếu bản ghi chưa replicate.

Cần ghi nhận **source node ID, role, replication offset, thời điểm snapshot hoàn tất và lag**. Không tuyên bố backup từ replica có dữ liệu mới nhất chỉ vì redis-cli PING trên replica trả PONG.

## 4. AOF: tái tạo dữ liệu và cách backup theo phiên bản

### 4.1. AOF ghi các thay đổi đã được Redis xử lý

Khi bật:

~~~conf
appendonly yes
appendfsync everysec
~~~

Redis ghi các thao tác thay đổi dataset để có thể tái dựng lại sau restart. Chính sách **appendfsync** kiểm soát tần suất đồng bộ dữ liệu AOF xuống thiết bị lưu trữ:

| Chính sách | Ý nghĩa khái quát | Đánh đổi |
| --- | --- | --- |
| **always** | Fsync rất thường xuyên theo batch ghi | An toàn local cao hơn, tăng chi phí disk/latency |
| **everysec** | Fsync theo chu kỳ khoảng mỗi giây | Cân bằng hiệu năng và rủi ro mất dữ liệu gần nhất |
| **no** | Redis không chủ động fsync thường xuyên, để OS quyết định | Không thích hợp nếu đòi hỏi độ bền local cao |

Chính sách fsync **không có nghĩa backup offsite được thực hiện từng giây**. AOF cũng có thể chứa lệnh xóa nhầm: nếu backup chỉ có trạng thái sau xóa, việc khôi phục lịch sử yêu cầu backup cũ và quy trình point-in-time được thiết kế riêng.

### 4.2. Từ Redis 7.0: multi-part AOF

Redis 7.0+ chuyển từ mô hình AOF đơn file sang **multi-part AOF (MP-AOF)**. Một bộ thường gồm:

~~~text
/var/lib/redis/
└── appendonlydir/                    <- appenddirname
    ├── appendonly.aof.5.base.rdb     <- BASE (cũng có thể .base.aof)
    ├── appendonly.aof.5.incr.aof     <- INCR (có thể nhiều file)
    ├── appendonly.aof.6.incr.aof
    └── appendonly.aof.manifest       <- manifest tham chiếu file còn hiệu lực
~~~

Các tên và sequence **chỉ là ví dụ**. Bộ thực tế có thể có base AOF thay vì base RDB và nhiều incremental files. Manifest là nguồn thông tin về **bộ file đang có hiệu lực**; không suy chỉ từ số thứ tự nào lớn nhất hoặc đuôi file.

~~~mermaid
flowchart LR
    M["Manifest"] --> B["BASE snapshot"]
    M --> I1["INCR segment 1"]
    M --> I2["INCR segment 2"]
    B --> R["Replay đúng thứ tự -> Dataset"]
    I1 --> R
    I2 --> R
~~~

**Sai lầm nghiêm trọng:** sao lưu duy nhất file có đuôi **.base.rdb** rồi gọi là AOF backup mới nhất. Nó có thể thiếu mọi lệnh ghi trong các INCR segments. Cũng không được chỉ lấy các INCR mà bỏ BASE hoặc manifest.

### 4.3. Các tham số AOF nên ghi nhận

~~~conf
dir /var/lib/redis
appendonly yes
appendfilename "appendonly.aof"
appenddirname "appendonlydir"
appendfsync everysec
auto-aof-rewrite-percentage 100
auto-aof-rewrite-min-size 64mb
aof-use-rdb-preamble yes
~~~

Những giá trị trên là **ví dụ minh họa Redis 7.x**; các default và cơ chế có thể khác theo phiên bản/managed provider. AOF rewrite có thể tạo một base file ở định dạng RDB khi **aof-use-rdb-preamble yes**. Điều này **không biến toàn bộ bộ MP-AOF thành một file dump.rdb độc lập**.

### 4.4. AOF rewrite không phải một lần sao lưu độc lập

Lệnh:

~~~text
BGREWRITEAOF
~~~

nhằm giảm kích thước log bằng cách tạo một base representation mới của trạng thái, rồi chuyển manifest/segments khi hoàn tất. Nó **không** giữ vô thời hạn lịch sử cũ để có thể quay lại trước một thao tác DEL nhầm, và không tự chuyển các file sang offsite.

Từ Redis 7.0, trong quá trình rewrite, Redis có thể đang tạo **base mới, incremental mới và manifest tạm**. Copy một nửa bộ cũ và một nửa bộ mới có thể dẫn đến **manifest tham chiếu file không tồn tại hoặc dữ liệu không khớp**.

### 4.5. Không được copy MP-AOF tùy tiện trong lúc rewrite

Quy trình truyền thống được Redis khuyến nghị để sao lưu MP-AOF của một instance **Redis 7.x**:

1. **Ghi nhớ** giá trị cấu hình **auto-aof-rewrite-percentage** ban đầu.
2. Trong cửa sổ backup được điều phối, tạm **ngăn tự rewrite** và không khởi động BGREWRITEAOF thủ công.
3. Xác nhận **aof_rewrite_in_progress=0** qua INFO persistence; theo dõi thêm trạng thái scheduled.
4. Copy **toàn bộ bộ file trong appenddirname** (manifest, BASE, mọi INCR liên quan) thành bản backup nhất quán.
5. **Khôi phục giá trị auto-aof-rewrite-percentage cũ** ngay sau backup, kể cả khi job thất bại.
6. Chuyển bản backup ra ngoài failure domain, kiểm tra manifest/file/checksum và diễn tập restore.

~~~text
CONFIG GET auto-aof-rewrite-percentage
CONFIG SET auto-aof-rewrite-percentage 0
INFO persistence
-- Copy toàn bộ appenddirname bằng công cụ OS/backup được phê duyệt --
CONFIG SET auto-aof-rewrite-percentage <giá trị cũ>
~~~

Đây là **quy trình tham khảo**, không phải tập lệnh chạy nguyên xi với dấu **<...>**. Cần một controller có error handling/finally và quyền quản trị, ghi trạng thái trước/sau. Không để auto rewrite bị tắt vô hạn vì quên dọn sau job hoặc node restart.

Một tùy chọn khác được tài liệu Redis mô tả là tạo **hard links** cho bộ file trong khi rewrite đã được kiểm soát, nhanh chóng cho phép bật lại rewrite rồi copy từ các liên kết ổn định. Cách này yêu cầu hiểu filesystem, disk quota, đời sống của các INCR và tính nhất quán; không hard-link bừa sang filesystem khác (thường không hỗ trợ) hoặc giả định INCR đang được append sẽ trở thành immutable chỉ vì có hard link.

### 4.6. Nếu AOF và RDB cùng bật, Redis load gì?

Trong mô hình thông thường, khi Redis restart và **appendonly yes**, Redis ưu tiên tái dựng dataset từ **AOF** vì được thiết kế để chứa các thay đổi mới hơn snapshot RDB định kỳ. Do đó:

~~~text
RDB backup đã phục hồi ở /data/dump.rdb
Nhưng /data/appendonlydir vẫn có AOF hiện hữu
Redis startup với appendonly yes
-> Redis có thể load AOF thay vì dump.rdb bạn muốn restore.
~~~

Khi diễn tập **RDB-only restore**, dùng **data directory riêng sạch**, **appendonly no** hoặc cơ chế preload được hỗ trợ theo version, không để bộ AOF khác trong thư mục làm việc khiến bạn kiểm tra nhầm state.

### 4.7. Chuyển từ RDB sang AOF trên instance live phải có runbook riêng

Không chỉ sửa:

~~~conf
appendonly yes
~~~

trong file cấu hình rồi restart và tin rằng mọi dữ liệu RAM trước đó tự chuyển thành log bền. Tài liệu Redis khuyến cáo **bật AOF ở runtime một cách có kiểm soát**, chờ quá trình ghi nền hoàn tất, xác minh INFO persistence, rồi cập nhật cấu hình bền vững. Nếu bỏ qua bước chuyển đổi hoặc trùng lặp một directory cũ, có nguy cơ tải dữ liệu sai/mất dữ liệu.

Đây là **thay đổi chính sách persistence**, không phải bước nhỏ trong job backup; cần backup trước, preflight, maintenance/rollback plan và test restore.

## 5. Redis 8.10+: nhóm lệnh BACKUP tạo bộ sao lưu online

### 5.1. Phân biệt tính năng mới với cách copy AOF của Redis 7

Từ **Redis Open Source 8.10.0**, Redis hỗ trợ nhóm lệnh **BACKUP** chuyên tạo một bộ sao lưu nhất quán dựa trên định dạng MP-AOF. Chúng hoạt động với instance đang bật **appendonly yes hoặc appendonly no**.

| Lệnh | Ý nghĩa |
| --- | --- |
| **BACKUP START** | Bắt đầu phiên sao lưu, tạo BASE snapshot và cửa sổ ghi INCR |
| **BACKUP STATUS** | Xem trạng thái sao lưu của node hiện tại |
| **BACKUP LIST** | Liệt kê đường dẫn những file backup đã được pin |
| **BACKUP SEAL** | Đóng băng backup thành bộ BASE + INCR + manifest nhất quán |
| **BACKUP CLEANUP** | Dọn bản đã seal sau khi sao chép/kiểm tra thành công |
| **BACKUP ABORT** | Hủy backup chưa được seal khi cần |
| **BACKUP HELP** | Kiểm tra cú pháp nhóm lệnh của server |

**Lưu ý phiên bản:** Redis 7.0–8.8 không có nhóm lệnh này chỉ vì hỗ trợ MP-AOF. Trên Redis cũ, gọi BACKUP START thường trả unknown command. Redis managed/cloud có thể không cho phép dùng các lệnh này dù backend dùng version mới; hãy kiểm tra quyền và khả năng thực của endpoint.

### 5.2. BACKUP START và state machine

~~~mermaid
stateDiagram-v2
    [*] --> idle
    idle --> snapshotting: BACKUP START
    snapshotting --> incrementing: BASE hoàn tất
    incrementing --> sealed: BACKUP SEAL
    sealed --> idle: BACKUP CLEANUP
    snapshotting --> idle: BACKUP ABORT
    incrementing --> idle: BACKUP ABORT
~~~

Nếu Redis đang có child process khác chạy, backup có thể ở trạng thái **pending** trước khi snapshotting. Trong thực tế cần dựa vào **BACKUP STATUS**, không giả định chỉ cần START trả OK là BASE đã xong. Một node chỉ có thể có một phiên backup do Redis quản lý tại một thời điểm.

### 5.3. Chu trình chuẩn trên một node

~~~text
BACKUP START
BACKUP STATUS
# Đợi chuyển sang trạng thái incrementing / BASE sẵn sàng
BACKUP LIST
# Lúc này có thể sao chép BASE đã được pin
BACKUP SEAL
BACKUP STATUS
BACKUP LIST
# Nhận đầy đủ BASE + INCR + manifest
# Copy bộ file được liệt kê, kiểm tra checksum/size
BACKUP CLEANUP
~~~

Khi **SEAL**, Redis fsync INCR và tạo manifest riêng chỉ tham chiếu bộ file backup đó. Bộ đã sealed **bất biến** và có thể chuyển sang lưu trữ lâu dài an toàn hơn. Không gọi CLEANUP trước khi xác minh bản sao offsite đã hoàn thành.

Với **BACKUP LIST**, đường dẫn file được server trả về là **đường dẫn trên máy Redis**, không phải file nằm ở máy redis-cli. Nếu công cụ orchestration chạy từ container/VM khác, cần quyền đọc và một data plane có thể copy từ host/volume thích hợp.

### 5.4. backupdirname và quyền truy cập

~~~conf
# Redis >= 8.10, chọn theo thiết kế storage thật
dir /var/lib/redis
backupdirname backupdir
backup-sealed-ttl 0
~~~

**backupdirname** là cấu hình khởi động (startup-only), tạo thư mục backup trong thư mục Redis đang dùng. Tài liệu yêu cầu **thư mục đích trống khi BACKUP START**; đừng sử dụng cùng đường dẫn với nơi chứa dữ liệu Redis hoặc một backup đang cần giữ.

**backup-sealed-ttl** điều khiển thời gian giữ bản sealed trước khi có thể được Redis dọn tự động; **0** có nghĩa không tự dọn theo TTL. Nếu cơ chế orchestration ngừng sau BACKUP SEAL mà không CLEANUP, các file pinned có thể tiêu tốn disk lâu dài. Giám sát dung lượng và thời gian phiên backup.

### 5.5. Khôi phục backup 8.10 bằng preload-file

Từ Redis 8.10, Redis có cấu hình khởi động **preload-file**. Khi restore một bộ BACKUP đã seal:

~~~conf
# Mẫu Redis 8.10+ trong instance khôi phục cô lập.
# Đường dẫn phải trỏ tới manifest đã copy và có đầy đủ BASE/INCR liên quan.
preload-file aof:/tmp/restore-backup/appendonly.aof.manifest
~~~

Hoặc nạp trực tiếp một snapshot RDB:

~~~conf
preload-file rdb:/tmp/backup-to-recover.rdb
~~~

Với preload-file, Redis sẽ đọc **đích được chỉ định** thay vì quy trình tải RDB/AOF mặc định ở data directory. Nếu thiếu file hoặc file lỗi, Redis không khởi động bình thường với một dataset thay thế ngầm; cần điều tra. Sau khi nạp, Redis tiếp tục dùng chính sách persistence đã cấu hình.

**Không dùng preload-file trong Redis 7.x** nếu version đó chưa có tham số. Không đưa dòng preload-file vào cấu hình production lâu dài nếu chưa có runbook xóa/điều chỉnh sau lần restore; startup tiếp theo có thể nạp lại bản sao cũ không mong muốn.

### 5.6. Cluster: BACKUP START/SEAL từng node vẫn không là transaction toàn cụm

Các primary của Redis Cluster quản lý những slot khác nhau; một lệnh **BACKUP START** gửi tới node A **không** làm Redis tự tạo snapshot đồng thời trên B/C. Tài liệu khuyến nghị điều phối START lệch nhau để tránh nhiều fork cùng lúc, rồi seal theo kế hoạch.

~~~text
Shard A: START -> BASE A -> SEAL tại T1
Shard B: START -> BASE B -> SEAL tại T2
Shard C: START -> BASE C -> SEAL tại T3
~~~

Kết quả là **ba bộ backup độc lập**; Redis Cluster không cấp một **global transaction snapshot timestamp** cho toàn bộ key ở mọi shard. Nếu một nghiệp vụ ghi xuyên hai slot hoặc Redis phối hợp với PostgreSQL, phải có **application write barrier, event-log/replay, đối soát hoặc transaction source of truth** riêng để bảo đảm tính nhất quán cần thiết khi khôi phục.

### 5.7. Các bước tránh mất dữ liệu do cleanup sai

- Sau SEAL, lưu **BACKUP LIST** cùng metadata phiên bản/node ID/timestamp vào manifest orchestration độc lập.
- Copy hết **BASE, INCR, manifest**, không chỉ BASE.
- Tính checksum sau khi transfer, xác nhận file size/disk và bản sao có thể đọc.
- Thử restore một bản trong môi trường cô lập.
- Chỉ sau đó gọi BACKUP CLEANUP theo retention/cost policy.
- Với backup thất bại khi chưa seal, gọi BACKUP ABORT khi phù hợp; **không** gọi CLEANUP vô điều kiện rồi mất bằng chứng lỗi.

### 5.8. Phân biệt BACKUP mới với BGSAVE

| Đặc điểm | **BGSAVE** | **BACKUP START/SEAL (8.10+)** |
| --- | --- | --- |
| Dữ liệu đầu ra | Một RDB point-in-time | Bộ MP-AOF BASE + INCR + manifest |
| Backup được tạo trong khi ghi tiếp? | Có, snapshot phản ánh một thời điểm | Có, INCR ghi các thay đổi đến SEAL |
| Khôi phục | Nạp dump.rdb theo đường thông thường hoặc preload-file phiên bản hỗ trợ | Redis 8.10+ preload-file trỏ manifest |
| Quản lý AOF rewrite thủ công | Không cần chỉ để copy RDB đã hoàn tất | BACKUP quản lý nội bộ |
| Đòi hỏi version | BGSAVE từ các Redis rất cũ | Redis Open Source từ **8.10.0** |
| Mặc định sao lưu offsite? | Không | Không, vẫn phải copy bộ file đến storage an toàn |

## 6. Những cấu hình phải sao lưu cùng RDB/AOF

### 6.1. Nhóm cấu hình tối thiểu

| Nhóm | Ví dụ | Tại sao cần khi restore? |
| --- | --- | --- |
| **Redis config** | redis.conf hoặc config management source | Định nghĩa port, bind, persistence, memory, modules |
| **Runtime changes** | Những tham số từ CONFIG SET | Không phải thay đổi nào cũng đã được ghi vào file |
| **ACL** | aclfile, users/password policy hoặc nguồn Secret Manager | Java client/replica/Sentinel có thể không AUTH được |
| **TLS identity/trust** | CA chain, server/client certificates và quyền truy cập private keys | Kết nối TLS, replication/Cluster bus không hoạt động nếu thiếu |
| **Persistence layout** | dir, dbfilename, appendonly, appendfilename, appenddirname, fsync policy | Redis phải biết tải đúng RDB/MP-AOF |
| **Module/extensions** | loadmodule path, module version/config; index/schema tương ứng | Payload Redis có thể yêu cầu module compatible |
| **Topology HA** | Sentinel config, Cluster deployment topology, node ownership metadata | Tái dựng replica/primary, failover và routing |
| **Infrastructure** | Container image digest, Helm/K8s manifests, PVC/storage class, network/TLS, OS tuning | Đưa service lên lại đúng version/quyền/network |
| **Credentials** | Truy cập storage/KMS, secret references và quyền phục hồi | Có thể tải/giải mã backup và cho ứng dụng truy cập |
| **Job/runbook** | Backup schedule, retention, restore steps, on-call, validations | Phục hồi có thể thực hiện được dưới áp lực sự cố |

**Không nên chép plaintext password/private key** vào cùng thư mục backup dữ liệu rồi mở quyền rộng chỉ để “đủ bộ”. Cần backup/khôi phục **secret thông qua secret store/KMS** với RBAC độc lập và quy trình break-glass được kiểm soát.

### 6.2. CONFIG GET khác redis.conf đã được lưu

Redis có lệnh:

~~~text
CONFIG GET save
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appendfilename
CONFIG GET appenddirname
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
~~~

Đây là **trạng thái cấu hình runtime của Redis**, có thể khác file khởi động nếu quản trị viên từng **CONFIG SET**. Lưu bản gốc file config + các override từ systemd/container/Helm/ENV, đồng thời thu inventory runtime để kiểm tra drift.

**CONFIG REWRITE** có thể đồng bộ nhiều thay đổi runtime vào redis.conf khi server được khởi động từ file cấu hình và có quyền ghi. Tuy nhiên:

- Không tự động chạy CONFIG REWRITE trên production chỉ để tạo backup.
- Lệnh có thể lỗi nếu server không khởi động từ config file.
- Không thay thế backup của file ACL ngoài hoặc những secret được quản lý riêng.
- File config có thể chứa password hay token; phải mã hóa/hạn chế truy cập.

### 6.3. ACL SAVE không đồng nghĩa CONFIG REWRITE

Khi Redis dùng một **aclfile** ngoài:

~~~conf
aclfile /etc/redis/users.acl
~~~

Thay đổi ACL qua **ACL SETUSER** trong RAM cần được lưu theo chính sách bằng **ACL SAVE** để cập nhật file ACL. **CONFIG REWRITE không tự gọi ACL SAVE**.

~~~text
ACL SAVE
~~~

Lệnh chỉ phù hợp khi Redis thực sự cấu hình **aclfile** và client có quyền admin; nếu không có aclfile hoặc không ghi được, nó có thể trả lỗi. Không chạy **ACL LIST/GETUSER** rồi đưa password hashes/rules nhạy cảm vào log công khai: quyền quản trị/backup cần phân tách và audit.

Managed Redis có cơ chế IAM/ACL riêng; không giả định lệnh ACL SAVE được hỗ trợ trong mọi dịch vụ.

### 6.4. TLS, ACL, authentication của replica và Sentinel

Nếu Redis hiện tại có:

~~~conf
port 0
tls-port 6379
tls-replication yes
tls-cluster yes
tls-cert-file /etc/redis/tls/node.crt
tls-key-file /etc/redis/tls/node.key
tls-ca-cert-file /etc/redis/tls/ca.pem
~~~

thì restore chỉ RDB mà không khôi phục TLS trust/certificates phù hợp có thể khiến Java/replica/Cluster không kết nối được. Nhưng khi khôi phục một cluster mới, cần **cấp lại chứng chỉ/định danh tương ứng địa chỉ mới** nếu certificate cũ không có SAN đúng hoặc bị thu hồi, không copy private key cũ vô điều kiện.

Nếu replication dùng **masteruser/masterauth**, Sentinel dùng ACL riêng hoặc Java dùng Secret Manager, phải phục hồi **tham chiếu secret và quyền chính xác**; không đưa plaintext secret vào hướng dẫn/metadata backup.

### 6.5. Redis modules, Redis 8 và tương thích định dạng

Redis có thể chứa các object được tạo bởi RedisJSON, Search, Bloom, Vector/TimeSeries hoặc modules tùy môi trường. Một bản RDB chứa dữ liệu module có thể **không tải được nếu Redis restore thiếu module tương ứng hoặc dùng phiên bản không tương thích**. Ngoài ra, index Search có thể cần cơ chế riêng tùy version/module.

Ghi metadata:

~~~text
Redis version/build/release
Redis modules đang nạp + version + cấu hình
Java client codec/serializer và schema version
Persistence files type (RDB / MP-AOF / BACKUP 8.10)
Architecture/platform và lưu ý compatibility của bản restore
~~~

**Không giả định file RDB/AOF từ Redis mới luôn có thể nạp bằng Redis cũ**. Upgrade/restore/rollback phải kiểm tra compatibility matrix; nhiều trường hợp rollback Redis binary không đồng nghĩa có thể load lại persistence format mới.

### 6.6. Sentinel và Redis Cluster có metadata runtime riêng

**Sentinel** thường ghi cập nhật trạng thái vào file cấu hình Sentinel, gồm địa chỉ primary hiện hành và metadata failover. Cần backup/khả năng tái dựng topology Sentinel để service discovery hoạt động.

**Redis Cluster** có file metadata nội bộ thường tên **nodes.conf**, ghi node IDs, slot ownership và epochs theo tiến trình. Đây là **trạng thái quản trị được Redis tự duy trì**, không phải template cấu hình tĩnh để copy nguyên xi sang nhiều node khởi động mới. Copy cùng một nodes.conf cho nhiều instances có thể làm **trùng node ID, nhầm owner hoặc lỗi slot coverage**.

Khôi phục Cluster cần một kế hoạch rõ: khi nào giữ identity/topology cũ trên **cùng node/volume**, khi nào dựng **cluster mới** với node IDs và slot assignment mới rồi nạp dữ liệu theo từng shard; kiểm tra bằng CLUSTER SHARDS/NODES/INFO, không tự chép nodes.conf cũ thành bản cấu hình cho mọi node.

### 6.7. Manifest backup độc lập do đội vận hành tạo

Ngoài manifest **AOF nội bộ**, đội vận hành nên lưu một metadata file hoặc database record riêng, ví dụ:

~~~yaml
backup_id: "redis-prod-2026-11-29T0200Z-shard-a"
source_service: "redis-checkout"
source_node_id: "node-a"
source_role: "primary"
redis_version: "8.10.x"
persistence_format: "backup-mp-aof"
source_region: "example-region-1"
snapshot_started_utc: "2026-11-29T02:00:00Z"
sealed_utc: "2026-11-29T02:02:10Z"
files:
  - "appendonly.aof.manifest"
  - "appendonly.aof.7.base.rdb"
  - "appendonly.aof.7.incr.aof"
sha256_manifest: "<sha256 computed by backup pipeline>"
encryption_key_ref: "kms://example-key-alias"
restore_test_status: "pending"
~~~

Các giá trị trên hoàn toàn **minh họa**, không phải kết quả đo. Không đặt mật khẩu hoặc bí mật giải mã trong manifest. Đối với Redis Cluster, cần thêm **shard ID, slot ranges, topology generation và backup-set ID chung** để biết những phần nào thuộc cùng một đợt bảo vệ.

## 7. Lab 1: BGSAVE, copy RDB và khôi phục trên Redis mới

### 7.1. Quy tắc an toàn và điều kiện chạy

Lab này chỉ tạo và chỉnh sửa **Redis container độc lập**. Cần:

- Docker và Bash/Linux/WSL, quyền chạy container trên máy test.
- Chưa có container tên **lab-redis-rdb-src** hoặc **lab-redis-rdb-restore**.
- Cổng localhost **6395** và **6396** đang trống.
- Thư mục test được tạo bởi **mktemp**, không có dữ liệu thật.

Chỉ dùng **Redis 7.4** trong lab để nội dung có thể lặp lại; không thử sao lưu file Redis production hoặc sửa CONFIG SET trên endpoint dùng chung. Không ghi secret/password trong các command.

### 7.2. Tạo thư mục và khởi động Redis nguồn

~~~bash
umask 077
LAB="$(mktemp -d /tmp/redis-backup-003.XXXXXX)"
mkdir -p "$LAB/rdb-source" "$LAB/rdb-restore" "$LAB/archive"
echo "Lab folder: $LAB"

docker run -d --name lab-redis-rdb-src \
  -p 127.0.0.1:6395:6379 \
  -v "$LAB/rdb-source:/data" \
  redis:7.4 redis-server \
  --dir /data \
  --dbfilename dump.rdb \
  --save "" \
  --appendonly no
~~~

**save ""** ở đây tắt RDB snapshot tự động, để bài lab chủ động gọi BGSAVE; **appendonly no** giúp restore từ RDB không bị AOF khác ưu tiên. Không áp dụng hai cài đặt này cho production mà không có một chiến lược persistence được phê duyệt.

Kiểm tra Redis lab đã sẵn sàng:

~~~bash
docker exec lab-redis-rdb-src redis-cli PING
docker exec lab-redis-rdb-src redis-cli CONFIG GET dir
docker exec lab-redis-rdb-src redis-cli CONFIG GET dbfilename
docker exec lab-redis-rdb-src redis-cli CONFIG GET appendonly
~~~

Kỳ vọng PONG, **dir=/data**, **dbfilename=dump.rdb**, **appendonly=no**. Nếu output không đúng, dừng bài lab và xác nhận bạn đang dùng đúng container, không ghi dữ liệu trước khi sửa.

### 7.3. Tạo dữ liệu có thể đối soát

~~~bash
docker exec lab-redis-rdb-src redis-cli SET lab:backup:order:42 paid
docker exec lab-redis-rdb-src redis-cli HSET \
  lab:backup:user:42 name An city Hue
docker exec lab-redis-rdb-src redis-cli SADD \
  lab:backup:roles:42 reader editor
docker exec lab-redis-rdb-src redis-cli ZADD \
  lab:backup:ranking 100 user42 80 user43
docker exec lab-redis-rdb-src redis-cli EXPIRE \
  lab:backup:order:42 3600
~~~

Các kiểu String, Hash, Set, Sorted Set và TTL giúp test restore đa dạng hơn một key duy nhất. Với TTL, lúc restore cần so sánh **thời hạn tuyệt đối/TTL còn lại phù hợp thời gian trôi**, không kỳ vọng EXPIRE 3600 sẽ quay lại 3600 sau 10 phút.

### 7.4. Kích hoạt BGSAVE và xác nhận hoàn tất

~~~bash
docker exec lab-redis-rdb-src redis-cli LASTSAVE
docker exec lab-redis-rdb-src redis-cli BGSAVE
docker exec lab-redis-rdb-src redis-cli INFO persistence
docker exec lab-redis-rdb-src redis-cli LASTSAVE
~~~

**Không copy ngay chỉ vì BGSAVE trả lời đã bắt đầu.** Đọc lại INFO persistence cho đến khi **rdb_bgsave_in_progress:0** và **rdb_last_bgsave_status:ok**; kiểm tra **rdb_last_save_time** tương ứng. Nếu đã hoàn tất, file **$LAB/rdb-source/dump.rdb** được ghi lên volume từ Redis.

Do yêu cầu job backup thường có deadline, nếu child lâu không xong thì **đánh dấu lỗi và báo động** thay vì đợi vô hạn. Lỗi có thể đến từ fork/OOM, disk full, permission hoặc quy trình AOF rewrite khác.

### 7.5. Sao chép file snapshot đã hoàn tất

~~~bash
# Chỉ chạy SAU khi BGSAVE hoàn tất và xác nhận thành công.
test -s "$LAB/rdb-source/dump.rdb"
cp "$LAB/rdb-source/dump.rdb" \
   "$LAB/archive/rdb-point-in-time.rdb"

sha256sum "$LAB/archive/rdb-point-in-time.rdb"
ls -lh "$LAB/archive/rdb-point-in-time.rdb"
~~~

Lưu hash/checksum, size và timestamp vào manifest backup; đối với một backup offsite thực, upload qua kênh đã mã hóa tới vùng lưu trữ độc lập rồi xác nhận checksum của **bản đã tải lên**, không chỉ file local.

Trong lab chưa cần upload lên dịch vụ đám mây. Không dùng filename trùng một bản đã lưu khác trong một pipeline production; đặt tên theo backup ID/timestamp và dùng atomic publish sau khi copy/verify thành công.

### 7.6. Kiểm tra tính toàn vẹn RDB

Nếu image cung cấp công cụ redis-check-rdb:

~~~bash
docker run --rm \
  -v "$LAB/archive:/archive:ro" \
  redis:7.4 redis-check-rdb /archive/rdb-point-in-time.rdb
~~~

**redis-check-rdb** giúp phát hiện một số vấn đề định dạng/checksum, nhưng không chứng minh rằng mọi lệnh nghiệp vụ đã được ghi vào snapshot hoặc cấu hình kết nối đã đủ. Vì vậy phải tiếp tục **restore và đọc dữ liệu**.

### 7.7. Khởi động Redis phục hồi cô lập

~~~bash
# Khôi phục vào data directory MỚI, không ghi đè server nguồn.
cp "$LAB/archive/rdb-point-in-time.rdb" \
   "$LAB/rdb-restore/dump.rdb"

docker run -d --name lab-redis-rdb-restore \
  -p 127.0.0.1:6396:6379 \
  -v "$LAB/rdb-restore:/data" \
  redis:7.4 redis-server \
  --dir /data \
  --dbfilename dump.rdb \
  --save "" \
  --appendonly no
~~~

Redis đích dùng port **6396** riêng. Khi Redis khởi động thành công, nó nạp file **dump.rdb** đã chép. Nếu không start được, kiểm tra log container và file format/version; không chuyển Redis production sang đọc file chưa được xác minh.

### 7.8. Đọc dữ liệu từ Redis phục hồi

~~~bash
docker exec lab-redis-rdb-restore redis-cli PING
docker exec lab-redis-rdb-restore redis-cli GET lab:backup:order:42
docker exec lab-redis-rdb-restore redis-cli HGETALL lab:backup:user:42
docker exec lab-redis-rdb-restore redis-cli SMEMBERS lab:backup:roles:42
docker exec lab-redis-rdb-restore redis-cli ZRANGE \
  lab:backup:ranking 0 -1 WITHSCORES
docker exec lab-redis-rdb-restore redis-cli TTL lab:backup:order:42
~~~

Kỳ vọng GET trả **paid**, Hash có **name=An/city=Hue**, Set có **reader/editor**, Sorted Set theo score; TTL phải hợp lý với thời gian đã trôi. Nếu key TTL đã hết do bạn để lab quá lâu, điều đó không tự chứng minh backup lỗi — cần đánh giá timestamp và chính sách expiration.

Bạn cũng có thể so sánh **DBSIZE** giữa source/restore trong lab, nhưng một con số key count khớp **không đủ** xác minh các field, giá trị, TTL, consumer groups hay nội dung module đã đúng.

### 7.9. Dọn lab đúng phạm vi

~~~bash
docker rm -f lab-redis-rdb-restore lab-redis-rdb-src
~~~

Sau đó, chỉ xóa thư mục **LAB** nếu đã xác minh đó là thư mục mktemp do chính bạn tạo, không chứa bản cần giữ. Đừng chạy câu lệnh xóa recursive vào một biến chưa được kiểm tra hoặc đường dẫn Redis production. Nếu còn lab AOF tiếp theo, **giữ LAB/archive** và chỉ dừng hai container RDB.

## 8. Lab 2: sao lưu và khôi phục bộ MP-AOF Redis 7.4

### 8.1. Tạo instance AOF riêng để không ảnh hưởng lab RDB

Lab này dùng **LAB** được tạo ở mục 7. Nếu đang mở terminal mới, gán lại đúng đường dẫn đã in ở mục 7, không gán vào thư mục Redis có dữ liệu thật.

~~~bash
mkdir -p "$LAB/aof-source" "$LAB/aof-restore"

docker run -d --name lab-redis-aof-src \
  -p 127.0.0.1:6397:6379 \
  -v "$LAB/aof-source:/data" \
  redis:7.4 redis-server \
  --dir /data \
  --appendonly yes \
  --appenddirname appendonlydir \
  --appendfilename appendonly.aof \
  --appendfsync everysec \
  --save ""
~~~

Một Redis 7.4 khi bật AOF sẽ tạo bộ file trong **/data/appendonlydir**. Đừng đoán một file **/data/appendonly.aof** đơn lẻ mới là toàn bộ backup; kiểm tra đúng config và manifest.

### 8.2. Tạo dữ liệu có thay đổi theo thời gian

~~~bash
docker exec lab-redis-aof-src redis-cli PING
docker exec lab-redis-aof-src redis-cli SET lab:backup:aof:order:7 pending
docker exec lab-redis-aof-src redis-cli HSET \
  lab:backup:aof:user:7 name Binh state active
docker exec lab-redis-aof-src redis-cli XADD \
  lab:backup:aof:events '*' order 7 event created
docker exec lab-redis-aof-src redis-cli SET lab:backup:aof:order:7 paid

docker exec lab-redis-aof-src redis-cli INFO persistence
docker exec lab-redis-aof-src redis-cli CONFIG GET appenddirname
~~~

Các lệnh tạo một String đã được sửa, một Hash và một Stream. Dù **appendfsync everysec**, không giả định một lệnh vừa trả OK đã được fsync trong thời điểm tức thì.

### 8.3. Lấy giá trị cấu hình rewrite và kiểm tra trạng thái

~~~bash
docker exec lab-redis-aof-src redis-cli CONFIG GET \
  auto-aof-rewrite-percentage
docker exec lab-redis-aof-src redis-cli INFO persistence
~~~

Trên instance lab mới, ghi lại giá trị rewrite ban đầu (thường **100** trong cấu hình ví dụ). Với pipeline production, controller phải lưu **giá trị thật** cho từng node và khôi phục nó ngay cả khi thất bại.

### 8.4. Tạm ngăn rewrite khi copy

~~~bash
# Chỉ trên container lab-redis-aof-src.
docker exec lab-redis-aof-src redis-cli CONFIG SET \
  auto-aof-rewrite-percentage 0

docker exec lab-redis-aof-src redis-cli INFO persistence
~~~

Trước khi copy, xác minh:

~~~text
aof_rewrite_in_progress:0
aof_rewrite_scheduled:0  (nếu được Redis version báo)
aof_last_write_status:ok
~~~

Không gọi **BGREWRITEAOF** trong lúc backup. Nếu rewrite vẫn đang tiến hành, đợi hoàn tất hoặc đánh dấu job backup cần thử lại; không “sửa” bằng cách xóa file AOF đang sống.

### 8.5. Sao chép cả thư mục appendonlydir

~~~bash
# Chỉ khi không có AOF rewrite và data volume thuộc lab.
cp -a "$LAB/aof-source/appendonlydir" \
      "$LAB/archive/appendonlydir"

ls -lh "$LAB/archive/appendonlydir"
sha256sum "$LAB/archive/appendonlydir/"*
~~~

Trong bài lab không có writers khác ngoài các lệnh ở bước 8.2, nên bộ file hầu như tĩnh sau khi dữ liệu đã fsync. Trong hệ thực có nhiều writers, copy INCR đang được append có thể chỉ phản ánh một **prefix** tại thời điểm copy; cần runbook bảo đảm bộ file/manifest nhất quán, yêu cầu RPO phù hợp, kiểm tra sau copy và ưu tiên **BACKUP 8.10+** hoặc snapshot filesystem khi available.

**Không được chỉ copy file .base.rdb**. File **appendonly.aof.manifest** và mọi file mà nó tham chiếu phải nằm trong artifact và được bảo vệ cùng nhau.

### 8.6. Khôi phục chính sách rewrite về giá trị cũ

~~~bash
# Dòng 100 chỉ đúng nếu bước 8.3 đã cho biết giá trị ban đầu của LAB là 100.
docker exec lab-redis-aof-src redis-cli CONFIG SET \
  auto-aof-rewrite-percentage 100
docker exec lab-redis-aof-src redis-cli CONFIG GET \
  auto-aof-rewrite-percentage
~~~

Không để tự rewrite bị tắt lâu dài chỉ vì pipeline backup lỗi/timeout. Một job thực nên dùng **finally/defer** để restore config, kèm cảnh báo nếu thao tác restore config thất bại.

### 8.7. Dựng một Redis AOF mới từ bộ file sao lưu

~~~bash
# Redis đích là instance khác, volume riêng hoàn toàn trống.
cp -a "$LAB/archive/appendonlydir" \
      "$LAB/aof-restore/appendonlydir"

docker run -d --name lab-redis-aof-restore \
  -p 127.0.0.1:6398:6379 \
  -v "$LAB/aof-restore:/data" \
  redis:7.4 redis-server \
  --dir /data \
  --appendonly yes \
  --appenddirname appendonlydir \
  --appendfilename appendonly.aof \
  --appendfsync everysec \
  --save ""
~~~

Ở đây Redis phục hồi sẽ đọc **bộ AOF theo manifest**. Không đặt thêm một bộ AOF khác vào data directory restore rồi mong Redis tự chọn đúng. Kiểm tra log startup nếu Redis báo manifest corrupt/missing segments hoặc format không tương thích.

### 8.8. Đối soát dữ liệu AOF restore

~~~bash
docker exec lab-redis-aof-restore redis-cli PING
docker exec lab-redis-aof-restore redis-cli GET lab:backup:aof:order:7
docker exec lab-redis-aof-restore redis-cli HGETALL lab:backup:aof:user:7
docker exec lab-redis-aof-restore redis-cli XRANGE \
  lab:backup:aof:events - +
docker exec lab-redis-aof-restore redis-cli INFO persistence
~~~

Kỳ vọng order:7 là **paid**, Hash chứa name/state và Stream có event created. Nếu không khớp, điều tra **AOF manifest, file sequences, trạng thái fsync, timeline và hướng dẫn restore**; không chỉ sửa key ở Redis restore cho giống source rồi coi backup PASS.

### 8.9. Dọn các container lab AOF

~~~bash
docker rm -f lab-redis-aof-restore lab-redis-aof-src
~~~

Chỉ xóa **các container có tên do bài lab tạo**. Thư mục LAB/archive có thể được giữ tạm để kiểm tra checksum/restore thêm lần nữa, hoặc xóa có kiểm soát sau khi hoàn thành. Không xóa Redis source thực hay một volume được nhiều người sử dụng.

### 8.10. Lab chứng minh được gì?

| Kết quả | Có thể khẳng định | Không được suy |
| --- | --- | --- |
| BGSAVE đã tạo RDB | Có snapshot point-in-time | Đã backup ra region khác |
| Redis restore từ RDB | File snapshot có thể tải trên Redis lab cùng version | Mọi module/version production tương thích |
| Copy MP-AOF và restore | Bộ AOF lab có manifest/segments đủ | Copy AOF bất kỳ trong lúc rewrite luôn an toàn |
| Redis restore có Stream event | Event tồn tại trong backup | Consumer bên ngoài đã xử lý đúng một lần |
| Kiểm tra checksum local | File local không bị biến đổi ngoài dự kiến | Bản offsite có cùng checksum nếu chưa kiểm tra |
| RDB và AOF đều dùng được | Có hai phương án persistence | Không thể mất dữ liệu trong mọi sự cố |

## 9. Restore runbook: khôi phục đúng dữ liệu vào đúng hệ thống

### 9.1. Nguyên tắc: không phục hồi lên Redis đang nhận ghi nếu chưa có cutover plan

Restore là thao tác **thay đổi toàn bộ trạng thái**, có thể xóa dữ liệu mới hơn hoặc khiến ứng dụng đọc một snapshot cũ. Không copy dump.rdb hay AOF trực tiếp lên volume của Redis đang chạy rồi restart không kiểm soát.

Một restore production nên có các giai đoạn:

~~~mermaid
flowchart TD
    A["Incident / restore request"] --> B["Xác định RPO/RTO và phạm vi ảnh hưởng"]
    B --> C["Chọn backup version + verify checksum"]
    C --> D["Khởi tạo Redis cô lập, đúng version/module"]
    D --> E["Load RDB hoặc MP-AOF"]
    E --> F["Kiểm tra key/value/TTL/Streams/ACL/TLS"]
    F --> G{"Đạt điều kiện nghiệp vụ?"}
    G -- "Không" --> H["Khoanh vùng lỗi, chọn backup khác/đối soát"]
    G -- "Có" --> I["Cắt chuyển traffic có kiểm soát"]
    I --> J["Giám sát và ghi nhận điểm phục hồi"]
~~~

### 9.2. Chọn recovery point phải nhìn vào thời gian thực

Giả sử:

~~~text
02:00  Backup RDB #A
02:15  Backup RDB #B
02:24  Ứng dụng DEL nhầm một số key
02:30  Backup RDB #C ghi nhận trạng thái sau lỗi
02:35  Sự cố được phát hiện
~~~

Chọn backup mới nhất **#C** có thể vẫn chứa lỗi xóa; đôi khi cần quay về **#B**, rồi replay/đối soát những thay đổi tốt xảy ra từ 02:15 đến trước 02:24.

Không có thuật toán chọn “file thời gian lớn nhất” nào tự phân biệt good write và bad write. Cần **incident timeline, nguồn sự thật nghiệp vụ, lịch backup và audit logs**.

### 9.3. Phục hồi từ RDB trên Redis 7.x

Với một bản RDB được xác minh:

1. Chọn **Redis binary/module compatible** với định dạng snapshot.
2. Tạo **data directory sạch** và chỉ đặt bản RDB mong muốn đúng tên **dbfilename**.
3. Cấu hình **dir**, **dbfilename**, **appendonly no** cho lần nạp RDB trong môi trường cô lập, tránh load AOF khác.
4. Khởi động Redis, đọc startup logs; kiểm tra không có lỗi RDB checksum/format/module.
5. Đọc một tập key đại diện, kiểm tra TTL/expiration, kiểu dữ liệu, Streams/consumer groups và giá trị nghiệp vụ.
6. Đối soát với SQL/event store khi Redis không phải nguồn giao dịch duy nhất.
7. Chỉ dùng hệ phục hồi làm primary thật sau quy trình cutover/failover được phê duyệt.

Nếu muốn bật lại AOF sau khi nạp RDB, dùng **quy trình chuyển đổi persistence phù hợp phiên bản**, không chỉ thay appendonly yes và restart bất kỳ. Không xóa AOF của nguồn production để “ép” nạp RDB.

### 9.4. Phục hồi từ MP-AOF Redis 7+

Với AOF backup:

1. Xác nhận backup có **manifest, BASE và mọi INCR** mà manifest tham chiếu.
2. Đặt **toàn bộ bộ file** trong appenddirname tương ứng dưới data dir sạch.
3. Cấu hình **appendonly yes**, appendfilename/appenddirname đúng layout và version thích hợp.
4. Khởi động Redis và kiểm tra log replay AOF; nếu thiếu file, không cố “bổ sung đại” một file INCR từ bộ backup khác.
5. Kiểm tra dữ liệu, cardinality, Stream events/PEL và TTL.
6. Ghi nhận thời điểm khôi phục thực tế và chênh lệch RPO với hoạt động nghiệp vụ.

Nếu AOF corrupt, hãy **giữ nguyên bản backup gốc**, chỉ thử phân tích/công cụ sửa trên **bản sao**. Công cụ **redis-check-aof** có thể phát hiện/sửa một số lỗi theo version, nhưng **--fix** có thể loại bỏ phần log từ điểm corrupt trở đi và làm mất dữ liệu. Không tự sửa manifest hoặc xóa INCR vì Redis không start mà chưa hiểu nội dung.

### 9.5. TTL trong dữ liệu phục hồi

Redis lưu expiration theo một mốc thời gian tuyệt đối hoặc biểu diễn phù hợp định dạng persistence. Vì vậy:

~~~text
T0: SET session:42 active EX 3600
T1: RDB được tạo sau vài phút
T2: Restore sau hai ngày
~~~

Key session:42 **có thể đã hết hạn và không còn tồn tại** khi Redis phục hồi; nó không bắt đầu lại một giờ chỉ vì được load từ backup. Đây là tính năng đúng theo hợp đồng TTL, không phải bằng chứng backup lỗi.

Ngược lại, những session/counter **không có TTL nhưng đáng lẽ phải hết hạn** có thể xuất hiện trở lại nếu schema trước đó không đặt TTL đúng. Việc restore có thể tái tạo một lỗi dữ liệu lịch sử, vì vậy cần cleanup/validation nghiệp vụ riêng.

### 9.6. Kiểm tra Redis Streams và pending messages

Một Redis Streams restore nên kiểm tra:

~~~text
TYPE events:orders
XLEN events:orders
XINFO STREAM events:orders
XINFO GROUPS events:orders
XPENDING events:orders order-group
~~~

Sau restore, trạng thái consumer group, PEL, last-delivered ID và entry stream có thể quay về thời điểm snapshot; một consumer bên ngoài có thể đã **xử lý thành công một message sau thời điểm backup** nhưng marker XACK trong Redis chưa nằm trong bản khôi phục.

**Kết quả:** có thể xử lý lại event. Consumer phải idempotent theo event/operation ID hoặc dùng một inbox/outbox giao dịch phù hợp, không hứa exactly-once toàn hệ từ RDB/AOF.

### 9.7. Restore vào môi trường cô lập tránh rò rỉ dữ liệu

RDB/AOF có thể chứa token, session, email, địa chỉ và dữ liệu nhạy cảm. Một Redis staging restore không được:

- Mở cổng Redis ra Internet hoặc cấp user mặc định không có ACL.
- Kết nối nhầm tới worker/consumer production khiến job chạy lại.
- Gửi email, thanh toán hoặc callback khi test read path.
- Đưa data thật vào môi trường dev không có kiểm soát truy cập.

Sử dụng network isolation, redaction/test data phù hợp, quyền truy cập và thời hạn xóa dữ liệu restore. Chỉ chạy những truy vấn kiểm chứng đã được phê duyệt.

### 9.8. Điều kiện một restore drill được coi là PASS

| Kiểm tra | Điều kiện đạt |
| --- | --- |
| File integrity | Checksum, size và đầy đủ manifest/segments |
| Redis startup | Server load dữ liệu thành công, không lỗi format/module |
| Type correctness | String/Hash/Set/ZSet/Stream đúng |
| Value correctness | Key/value mẫu khớp nguồn hoặc snapshot metadata |
| TTL correctness | Expiration phù hợp timestamp, không cố tái tạo TTL ban đầu |
| Authentication | ACL/TLS/secret refs được cấp đúng trong môi trường phục hồi |
| App compatibility | Java client codec/schema, API smoke test hoạt động |
| RPO evidence | Đo khoảng mất dữ liệu giữa recovery point và incident |
| RTO evidence | Đo thời gian từ bắt đầu sự cố đến lúc dịch vụ hồi phục |
| Isolation | Không ghi vào hệ sản xuất từ môi trường thử nghiệm |
| Clean-up | Artifact tạm/secret được dọn theo retention policy |

“Redis PING trả PONG” **chưa đủ** để đánh dấu restore PASS. Redis có thể khởi động với dataset rỗng, version sai, thiếu module hoặc đọc một AOF không phải bản đang mong muốn.

## 10. Redis Cluster và Sentinel: sao lưu không gian dữ liệu phân tán

### 10.1. Mỗi primary sở hữu một phần hash slot

Redis Cluster có **16.384 hash slot**, phân cho nhiều primary. Một lần **BGSAVE trên primary A** chỉ lưu tập key mà node đó đang giữ; nó **không** xuất snapshot của tất cả primary còn lại.

~~~mermaid
flowchart LR
    subgraph CL["Redis Cluster"]
        A["Primary A | tập slot A"]
        B["Primary B | tập slot B"]
        C["Primary C | tập slot C"]
    end
    A --> BA["Backup A + slot map"]
    B --> BB["Backup B + slot map"]
    C --> BC["Backup C + slot map"]
    BA --> Z["Backup set toàn cụm"]
    BB --> Z
    BC --> Z
~~~

Cần **bản backup của mọi shard/primary cần thiết**, hoặc backup tương đương lấy từ replica tương ứng có độ trễ được đo. Không cộng backup hai replica của cùng một primary rồi coi đó là backup hai shard khác nhau.

### 10.2. Ghi nhận slot ranges, primary ID và thời điểm backup

Cho mỗi bộ backup, lưu:

~~~text
backup_set_id
cluster_name / environment
node_id, role, shard_owner, replication offset
slot ranges thuộc node tại thời điểm backup
timestamp start / snapshot complete / seal
Redis version, module version
RDB/AOF format và SHA256 của từng file
~~~

Nếu Cluster đang **reshard**, một số key/slot có thể đang migrating/importing. Backup từng node vào các thời điểm khác nhau có thể thấy dữ liệu chuyển dịch, gây **trùng hoặc thiếu** một phần key nếu ghép snapshot không đúng. Tốt nhất tránh reshard trong cửa sổ backup hoặc có một coordinator đảm bảo trạng thái/cutover rõ.

### 10.3. Không có snapshot nguyên tử toàn Redis Cluster

Giả sử đơn hàng X được tách:

~~~text
stock:{sku9}        -> shard A
order:{order42}     -> shard B
~~~

Ở thời điểm T1, shard A đã giảm stock; ở T2, shard B mới ghi order. Nếu backup A trước T1 nhưng B sau T2, restore có thể có order nhưng stock chưa giảm, dù từng file RDB đều hợp lệ.

Các cách tránh hiểu sai:

- Cố gắng giữ những key cần thao tác nguyên tử cùng **hash slot** khi thiết kế.
- Nếu thật sự xuyên shard, dùng **transactional source of truth, outbox/inbox, operation ID và đối soát**.
- Có thể đặt **write barrier/quiesce** cho quy trình snapshot điều phối nếu RPO/RTO và business cho phép.
- Với Redis 8.10, BACKUP SEAL từng shard vẫn không tự sinh một transaction đồng thời xuyên tất cả shard.

### 10.4. Backup replica hay primary?

| Tiêu chí | Lấy từ primary | Lấy từ replica |
| --- | --- | --- |
| Độ mới của ghi | Gần write path nhất | Có thể chậm do replication lag |
| Chi phí fork/disk | Ảnh hưởng trực tiếp primary | Có thể giảm ảnh hưởng primary |
| Khả năng thay đổi role | Primary có thể bị failover | Replica có thể thành primary |
| Đảm bảo consistency | Point-in-time tại node | Point-in-time tại replica, không tự khẳng định dữ liệu mới nhất |
| Cần theo dõi | CPU, CoW, AOF/RDB, slot changes | Offset/lag, resync, role và persistence health |

Chọn theo khả năng chịu tải, failure domain và **RPO thực tế**. Với dữ liệu quan trọng, có thể cần cả snapshot từ replica và chính sách backup primary/offset reconciliation, không chọn một phía chỉ vì “ít tải hơn”.

### 10.5. Sentinel khác Redis Cluster

**Sentinel** giám sát một nhóm primary/replica và giúp client tìm primary hiện tại; nó **không shard keyspace** như Redis Cluster. Thường chỉ cần backup dataset của **nhóm replication tương ứng** cho mỗi service, đồng thời phải giữ được **Sentinel config/discovery, ACL/TLS và quy trình failover**.

Sau một failover:

~~~text
Trước: Primary A, Replica B
Sau:   Primary B, Replica A (khi A hồi phục)
~~~

Backup job cấu hình cố định “luôn sao lưu A” có thể đang lấy **một replica rất lag hoặc node đã tách khỏi topology**. Job nên tự xác minh role, source identity và replication offset trước khi coi backup mới là hợp lệ.

### 10.6. Khôi phục Cluster mới cần điều phối dữ liệu và slot

**Không** copy cùng một RDB/AOF vào tất cả primary mới: điều đó làm trùng dataset và có thể vi phạm phân vùng slot. Không copy cùng **nodes.conf** cho mọi node mới.

Một restore Cluster cần:

1. Khôi phục hoặc dựng Cluster topology tương thích số shard/slot assignment.
2. Xác định snapshot nào thuộc **shard/slot ranges** nào tại recovery point.
3. Nạp dữ liệu vào đúng node/slot ownership hoặc dùng công cụ migration được hỗ trợ.
4. Tái tạo replica, permissions/TLS và các modules như môi trường nguồn.
5. Kiểm tra CLUSTER INFO/SHARDS/NODES, coverage 16.384 slot, key sample từng shard.
6. Đối soát business events/SQL và trạng thái client khi cutover.

Nếu muốn giảm/thay số shard trong lúc restore, đây là **migration dữ liệu và topology**, không chỉ thao tác copy file. Nên tách lần đầu phục hồi “đúng trạng thái nguồn” khỏi dự án mở rộng/reshard nếu RTO quan trọng.

### 10.7. Việc restore không đồng nghĩa Redis Cluster tự chọn trạng thái chính xác nhất

Khi một snapshot từ A có thời điểm mới hơn snapshot B, Cluster không có cơ chế đọc hai mốc thời gian và tự sửa invariant business. Cần ghi nhận **backup-set timestamp, độ lệch giữa các shard và sự kiện đã commit ở hệ ngoài Redis**, đặc biệt với thanh toán, tồn kho, quota và event queue.

**Lời nhắc:** Redis backup theo shard bảo vệ dữ liệu từng node. **Application-level consistency** phải được thiết kế vượt ra ngoài filesystem persistence khi nhiều shard/hệ thống tham gia một giao dịch.

## 11. Chính sách lưu trữ backup: offsite, mã hóa, retention và quyền truy cập

### 11.1. Không để bản sao duy nhất cùng failure domain

Một backup nằm trong **cùng volume/PVC/disk** với Redis source không chống được sự cố mất volume. Một bản ở cùng availability zone có thể không bảo vệ đủ trước sự cố cả zone. Cân nhắc nguyên tắc **3-2-1**:

- Ít nhất ba bản dữ liệu theo cách tính phù hợp: một bản hoạt động và các bản sao.
- Hai dạng lưu trữ/hệ thống hoặc failure domain độc lập để tránh single point of failure.
- Ít nhất một bản **ngoài site/region** theo RPO/RTO và yêu cầu pháp lý.

Đây là nguyên tắc thiết kế, không phải lệnh Redis. Một số hệ yêu cầu thêm **immutable/offline copy, nhiều regions, air-gapped workflow hoặc cross-account storage**.

### 11.2. Backup phải được mã hóa khi truyền và khi lưu

Redis RDB/AOF có thể chứa phiên đăng nhập, token, dữ liệu cá nhân, financial states và payload Stream. Vì vậy:

~~~text
Redis data dir
    -> kiểm tra artifact
    -> mã hóa qua KMS/envelope encryption hoặc công cụ được phê duyệt
    -> upload qua TLS tới storage độc lập
    -> xác minh checksum/metadata
    -> chính sách retention/immutability
~~~

Không lưu **private keys/password giải mã** cùng bucket có quyền truy cập giống bản backup. Nếu mất KMS key/credential hoặc quyền unwrap, backup vẫn tồn tại nhưng **không thể phục hồi**. Cần kiểm tra đường truy cập secret khi DR diễn ra, kể cả cross-account/cross-region.

### 11.3. Checksum, integrity và authenticity

~~~bash
# Sau khi có backup artifact trong môi trường lab:
sha256sum /path/to/backup/dump.rdb
sha256sum /path/to/backup/appendonlydir/*
~~~

SHA-256 giúp phát hiện file bị thay đổi ngoài dự kiến khi so sánh cùng một bản. Nhưng **checksum đặt cùng một thư mục có thể bị attacker chỉnh đồng thời**. Với backup quan trọng, lưu checksum/manifest trong control plane có quyền ghi tách biệt hoặc dùng chữ ký số/metadata bất biến.

Kiểm tra ít nhất:

1. File inventory không thiếu phần tử nào.
2. Tổng số byte và checksum trước/sau upload khớp.
3. Metadata source node/backup time/version đúng.
4. Khả năng tải xuống và giải mã thực tế.
5. Kiểm thử đọc bằng Redis compatible/version phù hợp.

### 11.4. Retention không chỉ là số ngày

Ví dụ chính sách minh họa:

| Loại bản sao | Tần suất giả định | Retention minh họa | Mục tiêu |
| --- | --- | --- | --- |
| RDB snapshots gần | Mỗi giờ | 48 giờ | Khôi phục lỗi vừa xảy ra |
| RDB daily | Mỗi ngày | 30 ngày | Quay lại trước lỗi logic bị phát hiện chậm |
| RDB weekly/monthly | Theo chính sách | Vài tháng | Kiểm toán/khôi phục dài hạn |
| MP-AOF sealed backup | Theo RPO | Phụ thuộc giá trị dữ liệu | Recovery point gần hơn |
| Restore drills | Hàng tháng/quý | Lưu kết quả/bằng chứng | Chứng minh thời gian và chất lượng phục hồi |

Các khoảng trên **không phải mặc định Redis**. Cần chọn theo dữ liệu, chi phí storage, quy định pháp lý, tốc độ tạo dữ liệu và khả năng phát hiện lỗi. Nếu lỗi logic chỉ được phát hiện sau 40 ngày trong khi chỉ giữ backup 30 ngày, bạn có thể không còn bản trước lỗi.

### 11.5. Retention và legal hold

Trên object storage, một bucket có versioning/immutability giúp tránh xóa nhầm hoặc ransomware nếu được cấu hình đúng. Tuy nhiên:

- Retention phải tuân thủ quyền xóa dữ liệu/các quy định dữ liệu cá nhân theo chính sách tổ chức.
- Các bản backup có thể giữ thông tin mà app production đã xóa; cần một quy trình xử lý data subject requests tương ứng.
- Xóa key khỏi Redis bằng DEL **không** xóa nó khỏi RDB đã được lưu trong backup object.
- Khi phục hồi từ bản cũ, ứng dụng có thể cần chạy **deletion journal/tombstone replay** trước khi công khai dịch vụ.

### 11.6. Phân quyền backup operator

| Vai trò | Quyền nên có | Quyền không nhất thiết có |
| --- | --- | --- |
| Backup job | Tạo/đọc artifact, upload bucket cụ thể, gọi lệnh admin được duyệt | FLUSHALL, truy cập mọi database không liên quan |
| Restore operator | Truy xuất bản được phê duyệt, tạo môi trường restore, giải mã qua KMS | Xóa toàn bộ production backups |
| Security/KMS admin | Quản trị khóa mã hóa và rotation | Đọc plaintext Redis dataset tùy tiện |
| Auditor | Xem manifest/status/checksum/restore report | Xem secret hoặc Redis payload |

Tránh dùng một access key root/account có quyền **đọc dữ liệu + xóa backup + đổi KMS policy** cho tất cả pipeline. Audit mọi hành động xóa/retention override.

### 11.7. Chi phí và lifecycle

Một bản RDB 50 GiB tạo mỗi giờ có thể phát sinh hàng chục TB lưu trữ trong 30 ngày trước khi tính compression/chuyển storage tier. AOF INCR có thể tăng nhanh khi workload ghi nhiều, kể cả dataset cuối cùng không tăng tương ứng.

Lập budget:

~~~text
Storage cost ~ size per backup × retained backup count
Data transfer ~ size per backup × backup frequency
Restore throughput ~ download + decrypt + Redis load + warm-up
~~~

Đây là công thức xấp xỉ, không tính incremental/dedupe/compression và phí request. Không giảm retention một cách tùy ý để chữa chi phí mà bỏ qua RPO, legal requirements hoặc khả năng quay lại trước thao tác xóa nhầm.

## 12. Giám sát pipeline backup và các lỗi vận hành

### 12.1. Backup SLO cần đo cả độ mới lẫn khả năng restore

Các chỉ số hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| **last_successful_backup_timestamp** | Lần backup thực sự được ghi nhận thành công |
| **last_verified_restore_timestamp** | Lần gần nhất tải/giải mã/restore kiểm tra thành công |
| **backup_age_seconds** | Tuổi bản phục hồi gần nhất so với RPO |
| **backup_duration_seconds** | Thời gian BGSAVE/BACKUP START→SEAL và upload |
| **backup_artifact_size_bytes** | Kích thước mỗi RDB/BASE/INCR |
| **backup_checksum_mismatch_total** | Số lần lỗi toàn vẹn file |
| **backup_copy_upload_failures_total** | Lỗi nguồn, mạng, object storage, KMS |
| **restore_duration_seconds** | Thời gian khôi phục thực đo theo RTO |
| **aof_rewrite_disabled_duration** | Phát hiện job để rewrite off quá lâu |
| **backup_sealed_age_seconds** | Phát hiện BACKUP 8.10 chưa CLEANUP |
| **backup_storage_free_bytes** | Dung lượng còn lại trên Redis volume/staging/bucket |
| **cluster_backup_set_completeness** | Có đủ tất cả shard cần thiết trong cùng bộ backup? |

Mỗi metric cần label hữu hạn như **service, environment, cluster, shard, backup format, region, outcome**. Không dùng full key, token, user ID hoặc UUID của mỗi Redis key làm metric label.

### 12.2. INFO persistence cho RDB và AOF

~~~text
INFO persistence
~~~

Các trường đáng chú ý tùy version:

| Trường | Ý nghĩa |
| --- | --- |
| **rdb_bgsave_in_progress** | Có child RDB đang chạy hay không |
| **rdb_last_bgsave_status** | Snapshot gần nhất thành công/lỗi |
| **rdb_last_save_time** | Thời điểm snapshot thành công cuối |
| **rdb_last_bgsave_time_sec** | Thời gian thực hiện lần gần nhất |
| **rdb_last_cow_size** | Copy-on-write memory dùng bởi child RDB |
| **aof_enabled** | AOF có được bật trong runtime không |
| **aof_rewrite_in_progress** | Đang rewrite AOF không |
| **aof_rewrite_scheduled** | Rewrite đang chờ chạy không |
| **aof_last_bgrewrite_status** | Trạng thái rewrite gần nhất |
| **aof_last_write_status** | Trạng thái ghi AOF |
| **aof_delayed_fsync** | Dấu hiệu fsync bị trì hoãn |

Các trường có thể khác/không tồn tại trên version/managed service; instrumentation nên xử lý missing metric rõ ràng, không coi không thấy là trạng thái **ok**.

### 12.3. RDB fork và copy-on-write (CoW)

BGSAVE có thể tạo **child** với cùng không gian địa chỉ ảo theo fork. Khi parent tiếp tục ghi, những memory pages bị sửa có thể phát sinh **copy-on-write**, tạo thêm áp lực RAM. Nếu Redis gần giới hạn cgroup/container memory, một BGSAVE có thể thất bại hoặc khiến OOM killer giết process.

Trong kế hoạch backup:

- Đo **used_memory, RSS, peak, rdb_last_cow_size/aof_last_cow_size**.
- Đảm bảo headroom theo write rate và child lifetime.
- Kiểm tra disk free, IOPS và CPU trong lúc snapshot/upload.
- Với Redis Cluster, tránh fork đồng thời mọi primary khi memory pressure đang cao.
- Không mở rộng backup frequency mà không benchmark trên peak load.

### 12.4. Bảng lỗi và hành động khuyến nghị

| Triệu chứng | Nguyên nhân thường gặp | Xử lý |
| --- | --- | --- |
| **rdb_last_bgsave_status:err** | Disk full, permission, fork failure | Redis logs, disk, memory, quyền dir; retry khi đã sửa |
| **MISCONF Redis is configured to save RDB snapshots...** | Redis từ chối ghi sau snapshot failure theo policy | Khắc phục root cause, không tắt stop-writes-on-bgsave-error mù |
| **aof_last_write_status:err** | Lỗi ghi AOF/disk | Khắc phục storage, kiểm tra durability |
| **aof_rewrite_in_progress:1** khi backup AOF | Rewrite đang tạo base/manifest mới | Đợi finish hoặc retry; không copy lẫn generations |
| **AOF manifest thiếu INCR** | Copy không đủ bộ, rewrite race | Backup lại nhất quán, không ghép file tùy ý |
| **BACKUP START unknown command** | Redis <8.10 hoặc provider không hỗ trợ | Dùng RDB/MP-AOF quy trình phù hợp version |
| **BACKUP START không tiến** | Child busy, backupdirname không trống, disk | BACKUP STATUS, INFO persistence, logs |
| **Backup sealed chiếm nhiều disk** | Quên BACKUP CLEANUP hoặc retention sai | Xác minh offsite xong, dọn qua lệnh phù hợp |
| **ACL SAVE error** | Không có aclfile hoặc không ghi được | Kiểm tra ACL policy và external aclfile |
| **Checksum mismatch** | Transfer/file corrupt/không cùng version artifact | Không promote bản này; tải lại/khôi phục bản khác |
| **Restore trả dataset rỗng** | Tải nhầm dir, appendonly/filename sai | Startup logs, CONFIG GET, đúng backup ID |
| **Redis khởi động nhưng Java AUTH fail** | Thiếu ACL/secrets/TLS trust | Restore cấu hình/secret references, test client |
| **Restore fail unknown RDB encoding** | Redis/module version không compatible | Chọn Redis/module version đã kiểm chứng |
| **DBSIZE khác source** | TTL trôi, source tiếp tục ghi, snapshot cũ hoặc thiếu shard | Đối chiếu timestamp và dữ liệu nghiệp vụ |
| **Redis Cluster thiếu key sau restore** | Backup thiếu shard/reshard race/slot mapping sai | Xem backup-set manifest, CLUSTER SHARDS, reconcile |
| **Backup không giải mã được** | KMS key/role bị mất hoặc revoked | Diễn tập quyền giải mã, chính sách rotation và DR |

### 12.5. Đừng xử lý MISCONF bằng cách phá chính sách bền vững

Nếu Redis báo:

~~~text
MISCONF Redis is configured to save RDB snapshots, but it is currently unable to persist on disk
~~~

nguyên nhân có thể nằm ở disk full, permission, fork/CoW hoặc storage fault. Với một instance coi Redis là dữ liệu quan trọng, **CONFIG SET stop-writes-on-bgsave-error no** có thể khiến ghi tiếp dù snapshot vẫn lỗi, làm rủi ro mất dữ liệu khó nhận biết. Chỉ thực hiện sau khi đánh giá tác động và có kế hoạch phục hồi, không coi đây là cách sửa root cause.

### 12.6. Giới hạn quyền quản trị ở production

BGSAVE, CONFIG SET/REWRITE, ACL SAVE và BACKUP commands là thao tác quản trị hoặc có thể ảnh hưởng tài nguyên. Không cấp quyền này cho mọi Java application account chỉ để ứng dụng tự tạo backup trong request xử lý giao dịch.

Nên chạy backup qua **control-plane job** có RBAC/ACL riêng, audit log, maintenance windows/quotas, và chỉ gọi những lệnh được policy cho phép.

### 12.7. Cảnh báo nên dựa trên RPO thay vì chỉ “job fail”

Ví dụ:

~~~text
RPO target: 15 phút
Backup schedule: mỗi 5 phút
Hai lần job liên tiếp lỗi
Time since last verified backup: 17 phút
=> Alarm: vượt RPO
~~~

Trường hợp **job thành công nhưng upload/verify checksum thất bại** cũng phải coi là backup không khả dụng cho DR. Tương tự, không thể tuyên bố RTO đạt nếu chưa từng đo thời gian download/decrypt/restore và khởi động ứng dụng.

## 13. Sao lưu trước và trong quá trình nâng cấp Redis

### 13.1. Nâng cấp là thay đổi định dạng và topology tiềm năng

Khi nâng Redis, Java client hoặc module, bạn có thể thay đổi version và encoding trong RDB/AOF, module metadata/index, config defaults, replication compatibility, TLS/ACL, và cách lưu trữ AOF. **Khả năng Redis mới đọc được RDB cũ không đồng nghĩa Redis cũ chắc chắn đọc được file tạo bằng Redis mới**.

Một downgrade phải có **test restore thực tế** và hiểu rõ cách xử lý các ghi mới phát sinh sau khi nâng cấp.

### 13.2. Gói bảo vệ trước maintenance window

1. Tạo backup RDB/MP-AOF **đầy đủ, nhất quán và có checksum**, bao gồm mọi shard liên quan.
2. Đảm bảo bản đã ở ngoài node/volume và kiểm thử load trong Redis version tương thích.
3. Lưu **redis.conf, aclfile, certificates/secret references, module versions, deployment manifests, topology**.
4. Ghi Redis binary/container image digest, version modules, Java client codec và schema.
5. Đo baseline INFO persistence, replication, CLUSTER INFO/SHARDS, memory/disk, p95/p99, error rate.
6. Kiểm tra BGSAVE/AOF rewrite/backup job đang chạy và đặt một khoảng thay đổi được quản lý.
7. Định nghĩa RPO/RTO, tiêu chí rollback và người phê duyệt.

**Backup trước nâng cấp** là yêu cầu tối thiểu; bản đó phải thực sự có thể restore theo phương án rollback.

### 13.3. Dry-run upgrade nên đi qua dữ liệu thật đã bảo vệ

~~~text
Backup đã verified của dataset đại diện
 -> Redis source-version cô lập, load và baseline
 -> Smoke test key/TTL/Streams/ACL/modules/Java
 -> Upgrade Redis target-version trên staging
 -> Đo startup, latency, disk, replication, compatibility
 -> Tạo backup mới từ version đích
 -> Kiểm tra rollback bằng backup source-version
 -> Report để quyết định go/no-go
~~~

Chỉ khởi động Redis version mới **với database rỗng** không chứng minh nó tương thích với Stream consumer groups, module RDB, ACL hoặc AOF multi-part của dataset thực.

### 13.4. Rolling upgrade với replication và Sentinel

- Xác minh ma trận tương thích replication giữa các version theo release notes cụ thể.
- Giữ đủ replica/availability, không restart đồng thời toàn bộ hệ nếu RTO không cho phép.
- Theo dõi replication link, lag, AOF/RDB statuses, node role và client reconnects sau mỗi bước.
- Sau failover, đảm bảo backup job đang lấy từ **node theo đúng role/shard**, không phải một endpoint stale.
- Tránh chạy đợt snapshot nặng cùng thời điểm với full resync khi memory headroom thấp.

Thứ tự nâng primary/replica phụ thuộc topology/version; không dùng một kịch bản cứng cho mọi Redis release.

### 13.5. Redis Cluster: đừng đồng thời reshard nếu không cần

~~~text
slot ownership thay đổi
 + node restart / failover
 + replication catch-up
 + BGSAVE / AOF rewrite
 + Java MOVED/ASK/reconnect
 = nhiều chiều rủi ro khó khoanh vùng
~~~

Nếu có thể, thực hiện **backup verified → upgrade theo runbook → kiểm tra cluster coverage → reshard ở đợt khác**. Khi restore phải biết mỗi bản backup được tạo lúc các slot thuộc node nào.

### 13.6. Rollback binary khác rollback dataset

Giả sử Redis target đã nhận thêm 10 phút ghi rồi gặp sự cố. Khởi động lại binary cũ chỉ an toàn nếu persistence format và module tương thích. Nếu phải quay về backup trước upgrade, có thể mất 10 phút ghi mới. Muốn giữ các ghi hợp lệ đó cần **event replay, outbox hoặc cơ chế đối soát**.

Không công bố rollback **không mất dữ liệu** chỉ vì còn container image cũ.

### 13.7. Checklist sau upgrade

| Nhóm | Kiểm tra |
| --- | --- |
| Persistence | Startup/load, RDB/AOF rewrite/BGSAVE, disk growth |
| Dữ liệu | Key/TTL/Hash/Set/ZSet/Streams/consumer groups |
| Topology | INFO replication, CLUSTER SHARDS/NODES, Sentinel failover |
| Java | Lettuce/Jedis codec, TLS/ACL, transactions, MOVED/ASK |
| Modules | Load, version, Search/JSON/Vector metadata |
| Observability | p99 latency, errors, RSS, QPS, lag |
| Backup | Job tiếp theo chạy đúng và restore được |
| Security | Secret/certificate lifecycle, RBAC, network policy |

## 14. Tính nhất quán với ứng dụng Java và các hệ thống khác

### 14.1. RDB/AOF không bao gồm tất cả state của ứng dụng

Ứng dụng Java thường phối hợp Redis với PostgreSQL/MySQL cho đơn hàng, Kafka cho event, S3 cho tài liệu, và dịch vụ thanh toán/notification. Khôi phục Redis về 12:00 trong khi PostgreSQL ở 12:10 **không phải transaction rollback có phối hợp**.

Các Redis keys như idempotency marker, cached stock và trạng thái job có thể mâu thuẫn với nguồn sự thật. Cần định nghĩa **cơ chế đối soát sau restore** trước khi mở traffic lại.

### 14.2. Ví dụ đặt chỗ với Redis và SQL

~~~mermaid
sequenceDiagram
    participant C as Client
    participant J as Java service
    participant R as Redis
    participant DB as PostgreSQL
    C->>J: POST reservation requestId=abc
    J->>DB: Transaction tạo reservation + outbox
    DB-->>J: COMMIT
    J->>R: SET reservation:abc:status confirmed
    R-->>J: OK
    Note over R: Sau restore từ RDB cũ, marker có thể thiếu
    C->>J: Retry requestId=abc
    J->>DB: Tra cứu requestId
    DB-->>J: Existing reservation
    J-->>C: Trả kết quả cũ, không xử lý lần hai
~~~

Mẫu này yêu cầu request ID, uniqueness/transaction phù hợp tại database nguồn và xử lý idempotent. **AOF fsync hoặc RDB backup không thay cho giao dịch SQL**; nó chỉ bảo vệ dữ liệu nằm trong Redis theo giới hạn đã định.

### 14.3. Không chạy BGSAVE trong HTTP request path

Anti-pattern:

~~~java
// Mã minh họa, không dùng cho production:
public Receipt checkout(Order order) {
    redis.set("order:" + order.id(), "paid");
    redis.bgsave(); // Cần quyền admin, chỉ bắt đầu snapshot, không chờ hoàn tất.
    return new Receipt(order.id());
}
~~~

Cách này gây fork/disk I/O theo số request, cấp quyền backup admin cho tài khoản ứng dụng, chưa đảm bảo snapshot đã xong và **không upload backup offsite**. Thiết kế đúng là **backup controller/scheduler riêng**, với ACL tối thiểu, khả năng phối hợp job, giám sát và restore drill.

### 14.4. Java cache-aside cần warmup sau restore

Nếu Redis được khôi phục rỗng hoặc một snapshot rất cũ:

~~~text
Redis restart / restore
 -> hàng nghìn cache misses cùng lúc
 -> nhiều Java instances truy vấn SQL
 -> database nguồn quá tải
 -> cascading timeouts
~~~

Kế hoạch khôi phục cần **warmup có kiểm soát, rate limit, request coalescing, TTL jitter, circuit breaker** và chỉ mở traffic khi hệ đủ capacity. Redis PING trả PONG **không phải chứng nhận hệ đã sẵn sàng phục vụ tải peak**.

### 14.5. Backup Redis không bao trùm giao dịch đa nguồn

~~~text
Redis key order:42
SQL row orders.id=42
Kafka offset partition=3
S3 object receipt/42.pdf
~~~

Một RDB snapshot không chứa SQL/Kafka/S3. Khi cần phục hồi toàn bộ quy trình, phải điều phối **backup timelines, event offsets, consumer idempotency và replay**. Nếu chưa có consistent snapshot xuyên nhiều nguồn, dùng một database source-of-truth và quy trình dựng lại state Redis theo một mốc sự kiện đã xác định.

### 14.6. Java serialization cũng cần version metadata

Redis lưu bytes. Java service dùng JSON, Protobuf, JDK serialization hoặc codec tự viết có thể thay đổi định dạng qua upgrade. Dù Redis load RDB/AOF thành công, ứng dụng cũ vẫn có thể không deserialize được một value do ứng dụng mới ghi.

Ghi vào manifest:

~~~text
Java service version
Serialization codec / schema version
Redis key prefix and hash tag contract
Redis module/index version
Migration status and compatibility range
~~~

Khôi phục thử cần chạy **Java smoke test trên phiên bản ứng dụng dự kiến vận hành sau DR**, đọc những key đại diện, kiểm tra TTL, data type, Stream consumer và quyền ACL.

### 14.7. Lock, rate limit và consumer group sau restore

Một Redis lock hoặc rate-limit counter từ snapshot cũ có thể không còn phản ánh thời điểm hiện tại; TTL có thể đã hết hoặc token đã được sử dụng. Đừng khôi phục lock cũ để “tiếp tục” critical section nếu chưa có fencing token/lease logic.

Một consumer group PEL sau restore cũng có thể chứa thông điệp đã được worker ngoài Redis xử lý sau mốc backup. Dùng **idempotency marker ở nguồn phù hợp, consumer retry policy và đối soát** thay vì giả định XREADGROUP không phát lại.

### 14.8. Nếu không có quyền đọc filesystem Redis

Một cách lấy snapshot RDB ở máy quản trị là **redis-cli --rdb** trong Redis Open Source có hỗ trợ:

~~~bash
# Ví dụ cho lab/admin endpoint; kiểm tra ACL/TLS/địa chỉ trước.
redis-cli -h redis.example.internal -p 6379 \
  --rdb /secure/backups/redis-point-in-time.rdb
~~~

Cơ chế này tạo snapshot thông qua luồng đồng bộ/replication thích hợp rồi ghi file **ở phía máy chạy redis-cli**, không phải tự copy file dump.rdb từ Redis data dir. Nó có thể tạo tải lên primary và yêu cầu quyền phù hợp, không thay cấu hình backup policy của managed provider.

Nếu Redis yêu cầu TLS/ACL, phải dùng flags/credential mechanism tương ứng mà không lộ secret trên shell history. Sau khi nhận file vẫn cần checksum, mã hóa, offsite storage và restore test. Không xem **--rdb** là snapshot nguyên tử đa shard của Redis Cluster.

## 15. Checklist, tự kiểm tra và tài liệu tham khảo

### 15.1. Checklist backup và phục hồi trước khi triển khai

| Câu hỏi | Điều kiện cần được xác minh |
| --- | --- |
| Đã định nghĩa RPO/RTO theo dữ liệu? | SLA và nguồn sự thật/giá trị dữ liệu |
| Redis version, module version chính xác? | INFO server, image digest, MODULE LIST nếu phù hợp |
| RDB dùng dir/dbfilename nào? | CONFIG GET dir/dbfilename hoặc provider backup API |
| BGSAVE đã hoàn tất? | rdb_bgsave_in_progress=0, rdb_last_bgsave_status=ok |
| Có biết snapshot thực sự chứa thời điểm nào? | LASTSAVE/rdb_last_save_time và metadata pipeline |
| AOF dùng single-file hay MP-AOF? | Redis version, appenddirname/appendfilename, manifest |
| AOF backup có đủ BASE/INCR/manifest? | File inventory khớp manifest, checksum |
| Có tránh copy MP-AOF trong rewrite? | Auto rewrite policy, INFO persistence, controller locks |
| Sau backup có bật lại rewrite? | Config restore/finally và alert |
| Có dùng BACKUP 8.10+? | BACKUP STATUS/LIST/SEAL/CLEANUP; phiên bản hợp lệ |
| Redis 8.10 backup có đúng backupdirname? | Dir startup-only, disk headroom, directory trống |
| Khôi phục backup 8.10 có preload-file đúng? | Manifest/BASE/INCR tại đường dẫn và version hỗ trợ |
| redis.conf và runtime overrides có đủ? | Config inventory, deployment source of truth |
| ACL có lưu đúng? | aclfile và ACL SAVE khi áp dụng, policy managed service |
| TLS/secret/KMS có thể dùng khi DR? | CA/cert refs, keystore, IAM/ACL, key recovery |
| Module và Java codec có được khôi phục? | Version/schema compatibility test |
| Redis Cluster đủ toàn bộ shards? | Backup set completeness, slot ranges, topology |
| Có backup từ replica bị lag không? | Role, replication offset, lag và recovery point |
| Backup đã được mã hóa/offsite chưa? | Object storage, TLS upload, RBAC/KMS, checksum |
| Có đủ retention/immutability? | Lifecycle, xóa nhầm/ransomware, legal constraints |
| Restore test có sử dụng dataset thực? | Startup, read key/TTL/Stream, app smoke |
| Có đo RPO/RTO thực tế? | Restore report và timestamps |
| Có giám sát backup tuổi quá ngưỡng? | Last verified backup, age, checksum/restore failures |
| Có chống double processing sau restore? | Idempotency, outbox, consumer recovery |
| Có thử nâng cấp/rollback bằng backup? | Version compatibility và runbook go/no-go |

### 15.2. Những nhận định sai thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Có replica nghĩa là đã có backup.” | Replica có thể nhận cả lệnh xóa nhầm, cần bản độc lập. |
| “BGSAVE trả OK nghĩa là RDB mới đã xong.” | BGSAVE chạy nền; cần kiểm tra trạng thái và file. |
| “RDB copy vào cùng disk đủ để DR.” | Mất volume/zone có thể mất cả Redis lẫn bản copy. |
| “LASTSAVE không đổi là backup chắc chắn lỗi.” | LASTSAVE theo giây; kết hợp INFO và xác minh artifact. |
| “Redis 7 AOF chỉ có một file.” | Redis 7+ thường dùng MP-AOF gồm BASE/INCR/manifest. |
| “Chỉ cần file .base.rdb để restore AOF.” | Thường cần đầy đủ các INCR được manifest tham chiếu. |
| “Copy AOF trong rewrite lúc nào cũng an toàn.” | Có thể tạo bộ không nhất quán; phải điều phối rewrite. |
| “appendfsync everysec nghĩa là backup offsite mỗi giây.” | Fsync local và lịch backup/offsite là hai khái niệm khác. |
| “BGREWRITEAOF là backup version giữ lịch sử.” | Rewrite tối ưu log và có thể loại lịch sử thao tác cũ. |
| “RDB và AOF cùng bật thì dump.rdb luôn được load.” | Redis có thể ưu tiên AOF khi khởi động với appendonly yes. |
| “BACKUP START dùng được từ Redis 7.” | Nhóm BACKUP được giới thiệu ở Redis Open Source 8.10. |
| “BACKUP SEAL tự upload offsite.” | Vẫn phải copy file, mã hóa, kiểm tra và lưu trữ. |
| “BACKUP 8.10 tạo snapshot atomic toàn Cluster.” | BACKUP làm việc theo từng node; cần điều phối liên shard. |
| “CONFIG REWRITE lưu luôn external aclfile.” | Cần ACL SAVE theo policy nếu dùng aclfile. |
| “Chỉ cần dữ liệu, không cần cấu hình.” | Thiếu ACL/TLS/module/dir có thể không khởi động hoặc không truy cập được. |
| “Copy nodes.conf cũ cho mọi node giúp dựng Cluster.” | Có thể tạo trùng ID/slot metadata sai; cần topology restore plan. |
| “Checksum thành công là restore chắc chắn chạy.” | Vẫn cần thử Redis load, ứng dụng, TTL và modules. |
| “Restore Redis về quá khứ đồng bộ cả SQL.” | Phải dùng đối soát/event replay hoặc transaction source of truth. |
| “Một lệnh BGSAVE từ seed Cluster lưu toàn bộ Cluster.” | Nó chỉ tạo snapshot dữ liệu của node nhận lệnh. |
| “DBSIZE khớp nghĩa là toàn bộ dữ liệu đúng.” | Cần kiểm tra giá trị, TTL, Stream/PEL và dữ liệu nghiệp vụ. |

### 15.3. Câu hỏi tự kiểm tra

1. RPO và RTO khác nhau như thế nào? Một backup mỗi giờ có luôn đạt RPO 5 phút không?
2. Vì sao replication không thay thế backup cho sự cố FLUSHDB?
3. BGSAVE và SAVE khác nhau ở cách ảnh hưởng Redis serving?
4. Redis làm gì để file dump.rdb hoàn tất có thể copy khi server vẫn chạy?
5. Ba trường INFO persistence quan trọng để xác nhận BGSAVE thành công?
6. Vì sao chỉ kiểm tra LASTSAVE không đủ trong mọi trường hợp?
7. Từ Redis 7.0, AOF được tổ chức bằng những thành phần nào?
8. Manifest của MP-AOF có ý nghĩa gì?
9. Copy một phần AOF trong khi BGREWRITEAOF đang chạy có rủi ro gì?
10. Sau khi tắt auto AOF rewrite để backup, cần làm gì?
11. BACKUP START/SEAL/CLEANUP được giới thiệu từ phiên bản Redis Open Source nào?
12. BACKUP LIST trả đường dẫn file trên máy Redis hay trên máy chạy redis-cli?
13. BACKUP SEAL có tự đưa file lên object storage không?
14. preLoad-file/preload-file dùng cho việc gì trong Redis 8.10?
15. Vì sao CONFIG REWRITE không đủ để sao lưu ACL khi Redis dùng aclfile ngoài?
16. File nodes.conf Redis Cluster có thể copy nguyên sang mọi node mới không?
17. Khôi phục RDB khi Redis có AOF cũ trong data dir có thể bị gì?
18. TTL của key được phục hồi sau hai ngày có được reset về giá trị ban đầu không?
19. Vì sao restore Stream có thể khiến consumer xử lý lại event?
20. Nếu có ba Redis Cluster primary, BGSAVE trên một primary có đủ toàn bộ key không?
21. Một backup được mã hóa nhưng mất KMS key có hữu ích khi DR không?
22. Vì sao cần test Java serializer/schema cùng Redis restore?
23. Khi Redis báo MISCONF sau lỗi snapshot, giải quyết root cause thế nào?
24. Tại sao rollback binary không đồng nghĩa rollback an toàn dataset?
25. Những chỉ số nào chứng minh backup có thể sử dụng, ngoài status upload thành công?

### 15.4. Gợi ý trả lời ngắn

1. **RPO:** lượng dữ liệu có thể mất; **RTO:** thời gian phục hồi. Backup mỗi giờ thường không bảo đảm RPO 5 phút.
2. Lệnh xóa nhầm được replicate; backup độc lập có thể giữ trạng thái trước lỗi.
3. SAVE đồng bộ có thể chặn server; BGSAVE tạo child background.
4. Redis ghi file tạm rồi atomic rename thành tên RDB ổn định.
5. **rdb_bgsave_in_progress**, **rdb_last_bgsave_status**, **rdb_last_save_time**.
6. LASTSAVE có độ phân giải giây và chỉ ghi nhận lần save thành công cuối.
7. **BASE, INCR (có thể nhiều), manifest**.
8. Xác định tập file và thứ tự cần để tái dựng dataset.
9. Có thể copy lẫn generation file khiến manifest thiếu dữ liệu.
10. Khôi phục **auto-aof-rewrite-percentage** cũ, kiểm tra trạng thái và giám sát.
11. **Redis Open Source 8.10.0**.
12. Đường dẫn **ở server Redis**.
13. Không; data plane phải copy/upload và kiểm tra.
14. Load một RDB hoặc bộ MP-AOF được chỉ định khi server khởi động.
15. Redis quản lý file ACL riêng; cần ACL SAVE khi phù hợp.
16. Không; phải xử lý node identity/slot ownership đúng topology.
17. Với appendonly yes, Redis có thể load AOF thay vì RDB mong muốn.
18. Không; expiration chịu ảnh hưởng của thời gian tuyệt đối, key có thể đã hết hạn.
19. Redis PEL/XACK quay về mốc snapshot, worker ngoài Redis có thể đã xử lý rồi.
20. Không; chỉ backup shard mà node đó giữ.
21. Không thể giải mã thì không thể restore; phải bảo đảm đường recovery KMS.
22. File Redis hợp lệ vẫn có thể chứa bytes Java không deserialize được.
23. Xem disk/permission/fork/CoW/log, sửa persistence thật trước.
24. Persistence format có thể không backward-compatible và các ghi mới có thể mất.
25. Checksum, complete files, offsite/secret access, startup, key/value/TTL tests, RPO/RTO đo thực tế.

### 15.5. Bài tập thiết kế: bảo vệ dữ liệu Redis checkout

Một hệ thống có:

~~~text
Java + Lettuce, PostgreSQL và Redis Cluster
Redis Cluster: 3 primary + 3 replica, AOF everysec
Redis Streams dùng cho sự kiện xác nhận đơn hàng
PostgreSQL là nguồn giao dịch chính
RPO mong muốn cho Redis: 5 phút
RTO mục tiêu: 30 phút
Một số key cache có thể rebuild, một số request marker cần đối soát
Redis version: 7.4, dự kiến nâng lên 8.10+
~~~

Hãy thiết kế:

1. Lịch BGSAVE/RDB, backup MP-AOF hoặc BACKUP 8.10 khi đã nâng cấp; lý do chọn.
2. Điều phối backup đủ từng shard, xử lý replica lag và trạng thái reshard.
3. Sao lưu config, ACL, TLS, Sentinel/Cluster metadata và module/Java schema.
4. Chính sách encryption/KMS, offsite, retention, immutability và quyền xóa.
5. Các bước chọn recovery point trước lỗi xóa nhầm.
6. Runbook tải, verify, restore Redis cô lập và kiểm tra TTL/Streams/PEL.
7. Cách đồng bộ lại marker Redis với SQL/outbox sau restore.
8. Thử nghiệm upgrade/rollback khi persistence format của version đích khác.
9. Dashboard/alerts cho tuổi backup, aof rewrite, disk, checksum, restore duration.
10. Các điều kiện go/no-go trước khi mở traffic Java sau DR.

**Tiêu chí đạt:** phải có một bản backup hoàn chỉnh từ mọi shard, có thể tải/giải mã và restore; RPO/RTO được đo, idempotency sau khôi phục được kiểm chứng; không đưa dữ liệu production vào lab thiếu kiểm soát.

### 15.6. Tài liệu chính thức để đối chiếu

- [Redis persistence — RDB, AOF, MP-AOF, backup và DR](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [BGSAVE — chạy snapshot nền và SCHEDULE](https://redis.io/docs/latest/commands/bgsave/)
- [LASTSAVE — thời điểm lưu thành công cuối](https://redis.io/docs/latest/commands/lastsave/)
- [INFO — persistence/replication/memory metrics](https://redis.io/docs/latest/commands/info/)
- [CONFIG REWRITE — ghi runtime config vào redis.conf](https://redis.io/docs/latest/commands/config-rewrite/)
- [ACL SAVE — lưu ACL khi dùng external aclfile](https://redis.io/docs/latest/commands/acl-save/)
- [BACKUP START — Redis Open Source từ 8.10](https://redis.io/docs/latest/commands/backup-start/)
- [BACKUP SEAL — đóng băng BASE, INCR và manifest](https://redis.io/docs/latest/commands/backup-seal/)
- [BACKUP LIST — xem toàn bộ file được pin](https://redis.io/docs/latest/commands/backup-list/)
- [Redis Cluster — hash slot, node topology và failover](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/)

**Kết luận:** Backup Redis là quy trình **tạo artifact nhất quán, lưu ngoài failure domain, bảo vệ bằng checksum/mã hóa và chứng minh khả năng restore**, chứ không chỉ bật appendonly hoặc có replica. **RDB** phù hợp cho snapshot point-in-time; **Redis 7+ MP-AOF** cần đầy đủ BASE/INCR/manifest và kiểm soát rewrite khi copy; **Redis 8.10+ BACKUP** cung cấp quy trình START/SEAL để tạo bộ file online theo từng node. Khi khôi phục cần cả **redis.conf, ACL, TLS, modules, topology, deployment config và secrets** theo quyền phù hợp. Với Redis Cluster và ứng dụng Java/SQL, phải đối soát dữ liệu xuyên shard, kiểm tra Streams/idempotency, đo RPO/RTO thực tế và diễn tập trước khi tuyên bố một hệ thống có khả năng phục hồi.
