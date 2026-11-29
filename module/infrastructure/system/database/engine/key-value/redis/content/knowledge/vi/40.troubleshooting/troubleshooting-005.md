# MISCONF và lỗi ghi RDB hoặc AOF

## Mục tiêu và phạm vi

Trong chương **Xử lý sự cố**, bài này giải thích vì sao Redis vẫn có dữ liệu trong RAM nhưng ứng dụng lại không ghi được do sự cố lưu bền. Trọng tâm là phân biệt lỗi snapshot RDB, lỗi ghi AOF đang hoạt động và lỗi rewrite AOF; từ đó thu bằng chứng, sửa nguyên nhân và xác nhận khả năng phục hồi.

Sau bài học, bạn cần trả lời được:

- Redis đang chặn command vì điều kiện nào?
- Lỗi nằm ở filesystem, quyền, dung lượng, I/O hay quá trình fork?
- Dữ liệu nào mới chỉ có trong RAM, dữ liệu nào có bằng chứng đã lưu?
- Làm thế nào khôi phục ghi mà giữ chính sách mất dữ liệu đã cam kết?
- Ứng dụng Java cần phản ứng ra sao để không làm sự cố nặng thêm?

Ví dụ quản trị hướng tới Redis Open Source trên Linux, dùng Redis 7.2 làm mốc cho cấu hình và AOF nhiều phần. Các phiên bản khác, Redis Software và dịch vụ managed có thể khác tên trường, quyền command và cách phục hồi. Lệnh trong bài là ví dụ để xây runbook; phải chọn đúng node, đường dẫn và quyền của môi trường thực.

## 1. MISCONF là tín hiệu từ đường lưu bền

Một thao tác SET có thể bị từ chối dù kết nối TCP, xác thực và một số thao tác đọc vẫn hoạt động. MISCONF cho biết Redis gặp vấn đề lưu dữ liệu và áp dụng cơ chế bảo vệ liên quan, không phải thông báo rằng String, Hash hay JSON của key đang sai.

Hai dạng nhận diện ngắn:

```text
MISCONF Redis is configured to save RDB snapshots ...
MISCONF Errors writing to the AOF file: No space left on device
```

Phần còn lại của lỗi và Redis log mới cho biết điều kiện cụ thể. Không suy rằng mọi MISCONF đều là disk đầy, cũng không suy rằng chỉ có lỗi RDB mới tạo MISCONF. Xem [MISCONF trong tài liệu Redis](https://redis.io/docs/latest/develop/reference/errors/common/misconf/).

### 1.1. Bốn trạng thái cần tách riêng

```mermaid
flowchart TD
    A[Ứng dụng báo lỗi ghi] --> B[Giữ mã lỗi và nguyên nhân gốc]
    B --> C{Nhánh bằng chứng}
    C --> D[RDB snapshot thất bại]
    C --> E[AOF append hoặc sync có lỗi]
    C --> F[AOF rewrite thất bại]
    C --> G[Lỗi khác: OOM, READONLY, ACL, mạng]
    D --> H[Log + cấu hình + trạng thái persistence]
    E --> H
    F --> H
    H --> I[Sửa storage, quyền hoặc tài nguyên]
    I --> J[Kiểm chứng lưu bền và khả năng ghi]
```

| Quan sát | Ý nghĩa ban đầu | Chưa thể kết luận |
|---|---|---|
| MISCONF nói tới RDB | Điều kiện chặn ghi gắn với snapshot | File RDB cũ đã hỏng |
| MISCONF nói tới AOF | Đường ghi AOF có lỗi | Mọi ghi trong RAM đều rollback |
| Chỉ rewrite AOF báo lỗi | Công việc tạo bản gọn mới thất bại | AOF đang append cũng hỏng |
| Timeout hoặc connection reset | Kết quả command có thể chưa rõ | Redis từ chối command bằng MISCONF |

RDB lỗi không tự làm dữ liệu trong RAM biến mất. Rủi ro nằm ở khoảng dữ liệu chưa có bản lưu hợp lệ và ở hành động tiếp theo như restart, failover hoặc sửa file không đúng.

### 1.2. PING không đủ để đánh giá

Không thiết kế kết luận “PING được thì persistence khỏe”. Ngược lại, trong các trạng thái bảo vệ lưu bền, PING cũng có thể bị từ chối; đây không nhất thiết là lỗi mạng. Tài liệu lỗi server mô tả cả việc chặn command ghi và PING trong các nhánh MISCONF tương ứng. Xem [Redis server errors](https://redis.io/docs/latest/develop/reference/errors/all/redis/).

Cần phân biệt khả năng sống của tiến trình, khả năng phục vụ đọc, khả năng nhận ghi và trạng thái lưu bền. Một health check duy nhất không chứng minh cả bốn.

## 2. RDB và AOF thất bại ở các công đoạn khác nhau

### 2.1. Đường tạo snapshot RDB

Mô hình giản lược:

```text
dataset trong RAM
    -> tạo tiến trình con bằng fork
    -> tiến trình con ghi snapshot tạm
    -> hoàn tất file và công đoạn filesystem liên quan
    -> công bố snapshot mới thành công
```

Có thể lỗi trước khi tạo file, trong khi ghi hoặc khi hoàn tất file. Ví dụ: fork bị từ chối, không tạo được file tạm, hết quota, volume chuyển read-only, lỗi thiết bị hoặc tiến trình con bị hệ điều hành kết thúc.

Với Redis 7.2, cấu hình mẫu mô tả chặn ghi khi có ít nhất một save point, lần background save gần nhất thất bại và `stop-writes-on-bgsave-error` được bật. Không chỉ nhìn một cờ rồi bỏ qua cấu hình `save` hiệu lực. Xem [snapshotting trong redis.conf 7.2](https://github.com/redis/redis/blob/7.2/redis.conf).

### 2.2. Đường AOF đang hoạt động

Cần tách các mốc:

```text
thay đổi trong RAM
    -> buffer AOF
    -> write vào file qua hệ điều hành
    -> fsync/fdatasync theo policy
    -> dữ liệu đi qua các lớp storage
```

“Command đã trả OK”, “write vào page cache thành công” và “dữ liệu bền theo policy” là những mốc khác nhau. Với policy không sync từng ghi, không thể suy rằng tất cả ACK gần nhất đều đã an toàn trước sự cố máy.

Cách phản ứng còn tùy phiên bản và policy. Chẳng hạn, mã nguồn Redis 7.2 có nhánh thoát tiến trình khi AOF write hoặc fsync thất bại với `appendfsync always`; các nhánh khác có thể giữ trạng thái lỗi để từ chối ghi mới và thử flush lại. Vì vậy, sự cố storage cũng có thể xuất hiện ở ứng dụng dưới dạng mất kết nối hoặc vòng restart. Xem [xử lý lỗi trong aof.c 7.2](https://github.com/redis/redis/blob/7.2/src/aof.c).

### 2.3. Rewrite AOF là công việc riêng

BGREWRITEAOF tạo biểu diễn gọn hơn của dữ liệu hiện tại. Lỗi rewrite không tự đồng nghĩa AOF đang hoạt động ngừng ghi: bộ AOF cũ vẫn có thể được giữ để phục hồi.

Nếu `aof_last_bgrewrite_status:err` nhưng `aof_last_write_status:ok`, cần điều tra rewrite và xu hướng dung lượng; không gộp hai trường thành một loại lỗi. Tài liệu [BGREWRITEAOF](https://redis.io/docs/latest/commands/bgrewriteaof/) nêu cách xử lý khi rewrite không thể bắt đầu hoặc đã có công việc nền khác.

Đây vẫn là sự cố cần xử lý: rewrite thất bại kéo dài có thể làm log tiếp tục tăng, đưa hệ thống đến lỗi dung lượng ở lần sau.

## 3. Thu thập bằng chứng trước khi thay đổi

### 3.1. Xác định đúng node và thời điểm

Ghi lại hồ sơ nhỏ:

```text
mã sự cố và thời điểm có múi giờ
endpoint mà ứng dụng thực sự sử dụng
node/shard, vai trò primary/replica, phiên bản server
command category và mã lỗi gốc
lần triển khai, đổi volume/quyền/cấu hình gần nhất
thời điểm snapshot/backup thành công đã biết
tác động: cache, session, counter, queue, Streams hay dữ liệu nghiệp vụ
```

Trong Cluster, mỗi node có RAM, filesystem và persistence riêng. Một node lỗi không khiến INFO của node khác phản ánh đúng tình trạng đó. Trong Sentinel hoặc client có topology discovery, endpoint khởi tạo không luôn là node đang nhận command.

Không đưa credential, toàn bộ key nhạy cảm hoặc payload nghiệp vụ vào hồ sơ điều tra. Một lỗi lưu bền thường cần trạng thái node và filesystem hơn là dump dữ liệu ứng dụng.

### 3.2. Các lệnh Redis đọc trạng thái

Ví dụ trong phiên CLI đã kết nối đúng môi trường:

```text
INFO server
INFO persistence
INFO memory
INFO replication
```

Nếu được cấp quyền quản trị, đọc từng cấu hình cần thiết:

```text
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET save
CONFIG GET stop-writes-on-bgsave-error
CONFIG GET appendonly
CONFIG GET appenddirname
CONFIG GET appendfilename
CONFIG GET appendfsync
```

Đọc từng parameter giúp ví dụ dễ dùng với các phiên bản có cú pháp khác nhau. CONFIG GET trả cấu hình hiệu lực, quan trọng hơn việc chỉ đọc một file cấu hình có thể không được tiến trình sử dụng. Không cần dùng `CONFIG GET *` để tìm vài giá trị đã biết. Xem [CONFIG GET](https://redis.io/docs/latest/commands/config-get/).

Nếu dịch vụ managed không cho CONFIG hoặc không cho truy cập filesystem, dùng dashboard, log và quy trình hỗ trợ của dịch vụ. Không coi lỗi NOPERM ở lệnh chẩn đoán là bằng chứng Redis không cấu hình persistence.

### 3.3. Đọc log đúng cửa sổ

Thu log trước và sau lỗi đầu tiên, gồm thông báo về:

- Tạo tiến trình con, bắt đầu/kết thúc snapshot hoặc rewrite.
- Tên file/đường dẫn và mã lỗi hệ điều hành.
- Short write, sync, rename hoặc không mở được file.
- Tiến trình con chết do signal.
- Disk/mount, quota, quyền hoặc OOM trong lớp host/container.

Các từ khóa `Permission denied`, `Read-only file system`, `No space left on device`, `Input/output error` và `Cannot allocate memory` định hướng các nhánh khác nhau. Giữ nguyên nhân gốc trong kho log có kiểm soát; không thay tất cả bằng “Redis unavailable”.

## 4. Đọc INFO persistence theo bằng chứng

Những tên sau thường gặp ở mốc Redis 7.x; field có thể khác hoặc không xuất hiện nếu tính năng không bật:

| Trường | Điều cần đọc |
|---|---|
| `rdb_bgsave_in_progress` | Snapshot nền còn chạy không |
| `rdb_last_bgsave_status` | Lần background save gần nhất ok hay err |
| `rdb_last_save_time` | Mốc snapshot thành công gần nhất |
| `rdb_changes_since_last_save` | Mức thay đổi từ lần lưu; không phải số key |
| `rdb_last_cow_size` | Copy-on-write trong lần save |
| `aof_enabled` | AOF có bật trên node này không |
| `aof_last_write_status` | Trạng thái ghi AOF gần nhất |
| `aof_last_bgrewrite_status` | Trạng thái rewrite gần nhất |
| `aof_rewrite_in_progress` | Rewrite đang chạy không |
| `aof_rewrite_scheduled` | Có rewrite chờ không |
| `aof_current_size` | Kích thước AOF hiện tại |
| `aof_pending_bio_fsync` | Công việc sync nền đang chờ |
| `aof_delayed_fsync` | Bộ đếm sync trễ |

Ý nghĩa trường được định nghĩa trong [INFO](https://redis.io/docs/latest/commands/info/). Kích thước, COW và hàng đợi cần được đọc theo chuỗi thời gian, không chỉ một mẫu.

### 4.1. Trạng thái cuối chưa nói nguyên nhân

Ví dụ rút gọn:

```text
rdb_bgsave_in_progress:0
rdb_last_bgsave_status:err
aof_enabled:0
```

Suy luận hợp lý: không có snapshot nền đang chạy và lần gần nhất lỗi; cần đối chiếu cấu hình chặn ghi và log của lần đó.

Không suy rằng file cũ đã mất, disk đã đầy hoặc phải restart. Ba kết luận này cần bằng chứng khác.

### 4.2. Sync trễ khác lỗi append

Một hệ thống có sync chậm có thể tăng latency hoặc mở rộng cửa sổ rủi ro trước khi xuất hiện lỗi ghi rõ ràng. `aof_delayed_fsync` tăng không tự đồng nghĩa AOF đã corrupt.

Cần nối metric với I/O latency, giới hạn throughput/IOPS, hàng đợi thiết bị và công việc backup/rewrite cùng thời điểm. Lỗi chậm và lỗi không thể ghi đều quan trọng, nhưng cách xác minh khác nhau.

### 4.3. Tuổi snapshot gắn với yêu cầu nghiệp vụ

Giả sử yêu cầu phục hồi trạng thái chậm nhất 10 phút. Snapshot thành công gần nhất cách 40 phút là vi phạm cần xử lý dù GET vẫn nhanh.

Nếu dataset không đổi, snapshot cũ có thể vẫn biểu diễn cùng dữ liệu; cảnh báo tuổi snapshot nên kết hợp hoạt động ghi và policy. Đừng quy `rdb_changes_since_last_save` thành số bản ghi chắc chắn mất: một key có thể thay đổi nhiều lần, còn lượng mất thực phụ thuộc bản lưu/backup nào được phục hồi.

## 5. Tìm nguyên nhân ở storage và quyền

### 5.1. Kiểm tra đúng filesystem

Giả sử thư mục dữ liệu là `/var/lib/redis`. Trên đúng Linux host hoặc namespace chứa mount đó, các lệnh chỉ đọc tham khảo:

```bash
df -h /var/lib/redis
df -i /var/lib/redis
findmnt -T /var/lib/redis
ls -ld /var/lib/redis
```

`df -h` và `df -i` lần lượt cho góc nhìn dung lượng block và inode. Có filesystem còn nhiều GB nhưng hết inode để tạo file mới. Xem [GNU df](https://www.gnu.org/software/coreutils/manual/html_node/df-invocation.html).

Thay đường dẫn bằng đường đã xác minh. Kiểm tra ổ gốc của host không đủ nếu Redis đang ghi vào volume khác.

Ngoài block/inode cần xét quota của user/project/volume, dung lượng khả dụng cho user Redis và giới hạn storage service. Root thử ghi được không chứng minh user Redis cũng ghi được.

### 5.2. Không xóa file persistence tùy ý để lấy chỗ

Có thể mở rộng volume hoặc dọn những đối tượng đã xác minh an toàn theo policy, chẳng hạn log/backup ngoài bộ dữ liệu hoạt động có kế hoạch retention riêng.

Không xóa dump.rdb, incremental AOF, manifest hoặc file đang được Redis sử dụng chỉ vì chúng lớn. File chưa rõ ownership phải được xác minh trước.

Xóa một file đang mở có thể không trả dung lượng ngay. `df` và `du` cũng đo các góc nhìn khác nhau; chênh lệch không tự chứng minh công cụ sai. Xem [GNU Coreutils FAQ về df và du](https://www.gnu.org/software/coreutils/faq/coreutils-faq.html).

### 5.3. Quyền của cả thư mục và công đoạn hoàn tất

Nếu Redis cần tạo file tạm và công bố file mới, quyền với file cũ thôi chưa đủ. Cần xem:

- UID/GID thực của tiến trình và mapping trong container.
- Quyền đi qua thư mục cha.
- Ownership, mode, ACL và quyền tạo/đổi tên tại thư mục đích.
- SELinux/AppArmor hoặc sandbox của service.
- Mount có read-only không và có thay đổi sau lỗi thiết bị không.

Không sửa hàng loạt bằng `chmod -R 777` hoặc đổi Redis sang root. Cách đó mở quyền ngoài nhu cầu mà có thể vẫn không xử lý quota, mount read-only hoặc policy bắt buộc.

Sửa quyền theo danh tính service và đường dẫn đã xác minh; ghi lại trong cấu hình triển khai để không mất sau lần tạo container tiếp theo.

### 5.4. Container dễ làm nhìn nhầm đường dẫn

Bind mount có thể được cấu hình read-only; thư mục trong container được ánh xạ tới vị trí trên máy chạy Docker daemon. Đường tương ứng trên máy cá nhân chạy CLI chưa chắc là nơi chứa dữ liệu server. Xem [Docker bind mounts](https://docs.docker.com/engine/storage/bind-mounts/).

Trong Kubernetes cần kiểm tra volume mount, PVC/PV, sự kiện storage và securityContext. Pod “Running” chưa xác nhận volume còn ghi được. Trong dịch vụ managed, các bước tương đương thường nằm ở metric/log/provider thay vì shell trên node.

### 5.5. Lỗi I/O là sự cố storage

Nếu log báo I/O error hoặc filesystem chuyển read-only, giải phóng vài GB không chứng minh đã sửa. Cần đối chiếu thiết bị, kernel log, storage backend và tính toàn vẹn bản lưu.

Không liên tục remount hoặc restart để buộc ghi tiếp khi chưa hiểu nguyên nhân. Mục tiêu là đường lưu đáng tin cậy và phương án phục hồi, không chỉ làm một SET trở lại OK.

## 6. Fork, bộ nhớ và copy-on-write

### 6.1. BGSAVE có thể lỗi dù disk khỏe

Fork tạo tiến trình con với không gian địa chỉ dựa trên tiến trình cha. Copy-on-write cho phép chia sẻ trang nhớ ban đầu; các trang thay đổi trong lúc công việc chạy có thể cần bản sao.

Vì thế, `used_memory` chưa chạm maxmemory không đủ để kết luận có headroom cho persistence. Còn RSS, page table, fragmentation, buffer, tiến trình khác và thay đổi trang trong thời gian snapshot.

Redis FAQ giải thích vì sao chính sách overcommit Linux có thể làm fork thất bại dù quan sát “còn RAM”; xem [Background saving và fork](https://redis.io/docs/latest/develop/get-started/faq/).

### 6.2. Overcommit không tạo thêm RAM

Redis khuyến nghị `vm.overcommit_memory = 1` trên Linux để tránh một số trường hợp từ chối fork do cơ chế commit. Đây là cấu hình host cần quản lý đúng môi trường; không phải cách chữa mọi lỗi bộ nhớ.

Sau khi fork thành công, áp lực copy-on-write vẫn có thể vượt giới hạn thực và dẫn tới OOM. Nếu tiến trình con chết, xem signal/exit status và log hệ điều hành thay vì chỉ đặt lại cờ Redis.

Tham chiếu [Redis administration](https://redis.io/docs/latest/operate/oss_and_stack/management/admin/) khi lập kế hoạch tài nguyên. Nên đo COW, thời gian snapshot/rewrite và write rate dưới tải đại diện.

### 6.3. Giới hạn container khác RAM host

Host còn RAM nhưng cgroup Redis vẫn có thể chạm giới hạn. Với cgroup v2, `memory.current`, `memory.max` và `memory.events` hỗ trợ xác minh áp lực và sự kiện OOM tại đúng nhóm tài nguyên. Xem [Linux cgroup v2 memory controller](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html).

Đường cgroup phải được xác định từ tiến trình/container thực; không copy đường host bất kỳ rồi coi là số liệu của Redis.

Nếu snapshot mất nhiều thời gian vì storage chậm, writer có thêm thời gian làm bẩn trang và tăng nhu cầu COW. Cần nhìn I/O và bộ nhớ cùng nhau.

### 6.4. Gọi BGSAVE liên tục có thể làm chậm phục hồi

Fork có chi phí và công việc nền dùng I/O. Khi nguyên nhân chưa sửa, gửi BGSAVE mỗi giây chỉ tạo thêm lỗi và nhiễu log.

Sau khi sửa tài nguyên, khởi động một công việc phù hợp, chờ trạng thái cuối rồi đánh giá. Xem [Redis latency và fork](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/).

## 7. Phục hồi nhánh RDB

Runbook theo bằng chứng:

1. Xác nhận nhánh RDB, cấu hình save và lỗi trên đúng node.
2. Giữ log, mốc snapshot thành công và thông tin bản sao hiện có.
3. Sửa nguyên nhân cụ thể: dung lượng/quota, quyền/mount, I/O hoặc fork.
4. Kiểm tra công việc persistence đang chạy cần chờ.
5. Yêu cầu một BGSAVE theo quy trình vận hành.
6. Theo dõi đến khi công việc kết thúc và snapshot mới thành công.
7. Xác nhận ghi ứng dụng phục hồi, kiểm tra đường backup và cảnh báo.

Ví dụ:

```text
BGSAVE
INFO persistence
```

Phản hồi bắt đầu hoặc xếp lịch không có nghĩa snapshot đã ghi xong. Theo dõi `rdb_bgsave_in_progress`, kết quả lần save và mốc thành công mới, đối chiếu log đúng công việc. Xem [BGSAVE](https://redis.io/docs/latest/commands/bgsave/).

### 7.1. Chờ công việc nền đúng cách

BGSAVE thông thường có thể bị từ chối khi đã có công việc nền không phù hợp để chạy đồng thời. Xếp lịch với option phụ thuộc phiên bản; không lặp command mù hoặc bỏ qua phản hồi.

`in_progress:0` chỉ nói công việc không còn chạy, không tự nói thành công. Phải đọc kết quả cuối.

### 7.2. SAVE không phải lối tắt vô hại

SAVE lưu đồng bộ và có thể chặn xử lý client trong thời gian đáng kể với dataset lớn. Không dùng SAVE chỉ vì không muốn chờ BGSAVE. Nó không sửa disk đầy hoặc quyền sai. Xem [SAVE](https://redis.io/docs/latest/commands/save/).

Nếu quy trình phục hồi đặc biệt cần SAVE, phải đánh giá thời gian chặn, tải và trạng thái dữ liệu theo runbook của hệ thống đó.

### 7.3. Snapshot thành công chưa thay restore test

File mới và status ok là bằng chứng công việc lưu thành công theo Redis. Để chứng minh khả năng phục hồi dịch vụ, vẫn cần backup có retention, lưu ngoài failure domain phù hợp và diễn tập restore trên môi trường tách biệt.

Không restart production chỉ để kiểm tra file có đọc lại được. Việc đó có thể biến sự cố đang được kiểm soát thành mất dữ liệu hoặc thời gian dừng dài.

## 8. Phục hồi nhánh AOF

### 8.1. Sửa khả năng ghi trước

Với nhánh lỗi AOF mà tiến trình còn sống, sửa filesystem/quota/quyền/I/O trước rồi theo dõi Redis thử ghi lại. Không cần bật/tắt appendonly như thao tác reset lỗi.

Đối chiếu `aof_last_write_status`, log phục hồi, buffer/sync và metric storage theo policy. Nếu Redis đã thoát hoặc bị supervisor restart, giữ log lần trước và bảo toàn bộ file trước khi tiếp tục.

GET thành công không kiểm chứng đường append hoặc sync. SET thành công cũng chưa chứng minh khả năng restore toàn bộ trạng thái theo mục tiêu mất dữ liệu cho phép, thường gọi là RPO.

### 8.2. Rewrite thất bại nhưng append còn hoạt động

Không dùng BGREWRITEAOF như cách mặc định chữa lỗi write vào file đang hoạt động. Rewrite cũng cần tài nguyên và chỗ tạo file mới; có thể làm áp lực hiện tại nặng hơn.

Khi đã sửa nguyên nhân rewrite và đủ headroom, mới kích hoạt hoặc để cơ chế tự động chạy. Theo dõi hoàn tất, không chỉ phản hồi started/scheduled. Nếu công việc khác đang chạy, rewrite có thể được xếp lịch theo semantics command.

### 8.3. Redis 7+ có bộ AOF nhiều phần

Một bộ AOF có thể gồm:

```text
manifest
base file: biểu diễn nền, có thể dùng format RDB
một hoặc nhiều incremental AOF theo thứ tự
```

Tên thực do cấu hình và thế hệ rewrite quyết định. Không giả định chỉ có một `appendonly.aof` để copy hoặc sửa.

Cơ chế được triển khai trong [AOF manifest của Redis 7.2](https://github.com/redis/redis/blob/7.2/src/aof.c). Cần giữ quan hệ giữa manifest và các file tham chiếu; base file có đuôi RDB trong bộ AOF không đồng nghĩa đó là snapshot RDB độc lập mặc định.

### 8.4. Lỗi ghi đang chạy khác lỗi load lúc startup

Lúc khởi động có thể gặp:

- AOF thiếu phần cuối do lần ghi dang dở.
- Dữ liệu hỏng ở giữa file.
- Manifest tham chiếu file thiếu hoặc không đọc được.
- File/format không tương thích phiên bản/module đang khởi động.

Các dạng này cần quy trình offline/restore tương ứng, không chỉ mở chặn command. Tài liệu [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) phân biệt AOF truncate cuối với lỗi giữa file và giải thích nguy cơ mất phần dữ liệu sau vị trí sửa.

`aof-load-truncated` không phải cơ chế bỏ qua mọi corruption. Không bật một cờ rồi coi dữ liệu đã được xác nhận đầy đủ.

### 8.5. Công cụ kiểm tra dành cho bản phục hồi đã bảo toàn

Trước repair:

1. Bảo toàn bản sao nhất quán của bộ persistence và cấu hình liên quan.
2. Xác nhận không có tiến trình ghi bộ file được đem kiểm tra/sửa.
3. Dùng binary tương thích phiên bản và format.
4. Chạy kiểm tra trước, hiểu vị trí lỗi và phạm vi dữ liệu có thể bị cắt.
5. Thống nhất phương án theo RPO và đối soát nghiệp vụ trước khi sửa bản phục hồi.

Ví dụ **chỉ kiểm tra**, khi bộ file đã offline trong môi trường phục hồi:

```bash
redis-check-aof /srv/redis-recovery/appendonly.aof.manifest
```

Cú pháp manifest phụ thuộc công cụ đúng phiên bản. Mã nguồn [redis-check-aof 7.2](https://github.com/redis/redis/blob/7.2/src/redis-check-aof.c) hỗ trợ các kiểu AOF tương ứng; dùng hướng dẫn binary đang triển khai.

Không chạy `--fix` tự động lên volume đang phục vụ. Repair có thể loại bỏ dữ liệu, không khôi phục phần chưa từng ghi xuống storage. Sau repair/restore, cần đối soát key quan trọng, schema, TTL, queue/Streams và các bất biến nghiệp vụ.

## 9. Tắt chặn ghi là quyết định thay đổi rủi ro

### 9.1. Cờ chặn không sửa persistence

Lệnh thường được thấy:

```text
CONFIG SET stop-writes-on-bgsave-error no
```

Nó thay đổi phản ứng với lỗi snapshot, không làm disk thêm chỗ, không sửa quyền và không tạo snapshot hợp lệ. Nó không phải công tắc bỏ qua lỗi AOF.

Nếu tiếp tục ghi khi snapshot hỏng, dữ liệu mới có thể chỉ tồn tại trong RAM và khoảng cách tới bản phục hồi có thể tăng. Hết MISCONF sau đổi cờ không phải tiêu chí đóng sự cố.

### 9.2. Khi nào đánh giá phương án này?

Hệ thống cache có nguồn chuẩn, cơ chế rebuild và monitoring đầy đủ có thể chọn ưu tiên phục vụ ghi cache khi persistence lỗi. Hệ thống giữ session quan trọng, queue hoặc trạng thái không tái tạo được có yêu cầu khác.

Quyết định cần phạm vi, người chịu trách nhiệm, RPO chấp nhận, thời hạn áp dụng, cảnh báo và điều kiện khôi phục policy. Không biến workaround thành cấu hình dài hạn không ai biết.

Lựa chọn kiến trúc cache không lưu bền cần được thiết kế riêng; không nên vô tình tạo ra bằng cách gỡ cờ bảo vệ trong một incident.

### 9.3. Runtime và nguồn cấu hình triển khai

CONFIG SET thay đổi cấu hình đang chạy; restart có thể lấy giá trị từ file/operator khác. Xem [CONFIG SET](https://redis.io/docs/latest/commands/config-set/).

CONFIG REWRITE cố lưu cấu hình hiệu lực vào file cấu hình đang dùng, nhưng có thể không phù hợp khi file read-only, được sinh bởi operator hoặc quản lý bằng code. Đây cũng là thao tác ghi filesystem, không bảo đảm mọi thay đổi runtime tự trở thành cấu hình triển khai. Xem [CONFIG REWRITE](https://redis.io/docs/latest/commands/config-rewrite/).

Nếu có ngoại lệ tạm, sau phục hồi phải đưa policy về trạng thái thống nhất và đồng bộ nguồn cấu hình quản lý. Kiểm chứng qua chu kỳ triển khai phù hợp, không chỉ trong phiên CLI hiện tại.

## 10. Ứng dụng Java phản ứng ra sao?

### 10.1. Giữ mã lỗi server và nguyên nhân

Lettuce trực tiếp thường đưa lỗi command server qua `RedisCommandExecutionException`; Jedis có lớp riêng; Spring Data có thể dịch sang hệ exception Spring. Async/reactive còn có lớp bọc hoặc thời điểm phát lỗi khác.

Không chỉ log exception ngoài cùng như `ExecutionException` rồi kết luận Redis mất mạng. Giữ cause, command category, node và correlation ID, với dữ liệu nhạy cảm được che.

### 10.2. Chuyển lỗi sang ý nghĩa ứng dụng

Ví dụ rút gọn với Spring Data Redis 3.5, Java 17; writer String này giả định connection và serializer đã cấu hình đúng:

```java
import java.time.Duration;

import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class PersistenceAwareWriter {
    private final StringRedisTemplate redis;

    public PersistenceAwareWriter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void write(String key, String value) {
        try {
            redis.opsForValue().set(key, value, Duration.ofMinutes(2));
        } catch (DataAccessException ex) {
            if (containsMisconf(ex)) {
                throw new PersistenceUnavailableException(
                    "Redis persistence requires operator attention", ex);
            }
            throw ex;
        }
    }

    private static boolean containsMisconf(Throwable failure) {
        Throwable current = failure;
        for (int depth = 0; current != null && depth < 16; depth++) {
            String message = current.getMessage();
            if (message != null && message.startsWith("MISCONF ")) {
                return true;
            }
            current = current.getCause();
        }
        return false;
    }

    public static final class PersistenceUnavailableException
            extends RuntimeException {
        public PersistenceUnavailableException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

Helper minh họa kiểm tra prefix lỗi server trong chuỗi nguyên nhân; adapter thực cần xác minh với driver/phiên bản đang dùng. Nó không thay phân loại timeout, kết quả không rõ hoặc lỗi khác. Tham chiếu abstraction tại [Spring RedisTemplate](https://docs.spring.io/spring-data/redis/reference/3.5/redis/template.html).

Không biến lỗi này thành cache miss hoặc phản hồi ghi thành công. Tầng nghiệp vụ quyết định phản hồi lỗi, trì hoãn công việc hoặc fallback theo hợp đồng dữ liệu.

### 10.3. Retry phụ thuộc điều kiện và tính lặp

Nếu storage chưa sửa, hàng nghìn request retry nhanh chỉ tăng tải và backlog. Có thể giảm tải/circuit breaker theo policy, đồng thời cảnh báo vận hành.

| Tình huống | Hướng xử lý |
|---|---|
| Command đơn lẻ nhận MISCONF trước thực thi | Chờ điều kiện phục hồi; retry có kiểm soát nếu nghiệp vụ cho phép |
| Timeout/mất kết nối lúc storage lỗi | Kết quả có thể chưa rõ; dùng idempotency/đối soát |
| Pipeline có một số command thành công | Đọc từng kết quả, không phát lại cả batch mù |
| Script/transaction có lỗi | Xem semantics và tác động trước lỗi |
| Công việc bị chặn lâu | Quản lý backlog, deadline và áp lực lên nguồn khác |

INCR/XADD hoặc thao tác nghiệp vụ có tác động không nên phát lại chỉ vì exception tổng quát chứa từ Redis. Khi lỗi xuất hiện ở lúc flush/ACK hoặc sau một phần chuỗi thao tác, cần đối soát kết quả.

### 10.4. Readiness không nên tạo vòng restart

Nếu probe persistence fail và liveness lập tức giết tiến trình, hệ thống có thể lặp restart khi RAM còn chứa dữ liệu mới hơn disk. Thiết kế probe theo mục đích: tiến trình còn sống khác với node đủ điều kiện nhận traffic ghi.

Gỡ node khỏi luồng ghi, failover hoặc restart thuộc runbook topology; không suy tự động từ một GET hoặc PING.

## 11. Replication và restart không thay sửa nguyên nhân

Replica có thể giữ bản sao RAM khác mức độ mới so với primary và có persistence trên storage riêng. Cần xác minh replication lag, node đích và khả năng lưu bền trước khi xem failover là phương án.

Replication Redis có tính bất đồng bộ trong mô hình thông thường; không phải mọi ghi đã ACK ở primary đều chắc có trên replica được chọn. Tài liệu [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) cũng nêu rủi ro khi primary không lưu bền tự restart thành dataset rỗng rồi đồng bộ trạng thái đó cho replica.

Do đó:

- Không restart để xóa trạng thái MISCONF khi chưa biết nguồn dữ liệu sẽ load.
- Không coi replica là backup lịch sử; lỗi logic có thể được sao chép.
- Không ép promote replica chỉ vì nó trả PING.
- Không đổi AOF/RDB trong sự cố mà thiếu kế hoạch dữ liệu load sau restart.
- Không copy file đang thay đổi rồi coi bản copy nhất quán chỉ vì copy thành công.

Nếu cả AOF và RDB bật, phải hiểu chính sách load của phiên bản và bộ file thực tế. Chọn file mới nhất theo thời gian sửa file không đủ để quyết định nguồn phục hồi.

## 12. Tiêu chí xác nhận đã phục hồi

Cần bằng chứng kỹ thuật và dịch vụ:

| Lớp | Tiêu chí tham khảo |
|---|---|
| Nguyên nhân | Storage/quota/quyền/fork/I/O được sửa, có bằng chứng |
| RDB | Công việc mới thành công, mốc lưu mới hợp lệ nếu RDB là yêu cầu |
| AOF | Append/sync theo policy; rewrite hoàn tất nếu đó là nhánh lỗi |
| Ứng dụng | Ghi/đọc kiểm soát bằng client, namespace chỉ định |
| Dữ liệu | Không còn khoảng mất dữ liệu chưa đánh giá/đối soát |
| Triển khai | Runtime và nguồn cấu hình nhất quán |
| Phục hồi | Backup/restore xác minh trong môi trường riêng |
| Theo dõi | Không lặp lỗi qua chu kỳ lưu và tải đại diện |

Canary SET với TTL ngắn trong namespace riêng có thể kiểm chứng đường ghi ứng dụng mà không đụng dữ liệu nghiệp vụ. Nó không thay kiểm tra persistence. Không đặt canary vào key lock, counter hoặc Stream của luồng thật.

### 12.1. Cảnh báo theo điều kiện có ý nghĩa

Theo dõi:

- Lỗi RDB/AOF và thời gian từ bản lưu thành công theo policy.
- Dung lượng, inode, quota và xu hướng tăng của persistence.
- I/O latency, sync trễ và backlog sync.
- Thời gian snapshot/rewrite, số lần lỗi và headroom bộ nhớ/COW.
- MISCONF từ ứng dụng theo node/command category.
- Backup thiếu, restore drill lỗi và đổi cấu hình ngoài kế hoạch.

Tránh chỉ cảnh báo lúc disk 100%. Dự báo cần tính thời gian mở rộng volume, kích thước bản lưu mới, tốc độ tăng trong lúc chạy công việc nền và retention.

### 12.2. Ví dụ ngân sách dung lượng

Giả sử còn 18 GiB; tạo bản lưu mới thường cần thêm khoảng 12 GiB; lượng dữ liệu phát sinh trong 20 phút xử lý có thể thêm 5 GiB. Khoảng còn lại chỉ 1 GiB trước overhead chưa tính.

Đây là ví dụ lập kế hoạch, không phải công thức kích thước cho mọi Redis. Cần đo dataset, compression, rewrite và storage thực. Hệ số cố định “còn gấp đôi là đủ” có thể sai khi write rate, số incremental file hoặc retention thay đổi.

## 13. Thực hành và hồ sơ sự cố

### 13.1. Lab trên instance riêng

Dùng Redis thử nghiệm không chung volume, namespace, replica hoặc credential với môi trường thật. Ghi dữ liệu mẫu có thể bỏ và giữ cấu hình gốc của lab.

Bài tập nhánh RDB:

1. Bật snapshot và policy chặn ghi của lab, xác nhận snapshot thành công.
2. Cô lập quyền/mount trong lab để thư mục snapshot không thể ghi; không thay quyền thư mục production.
3. Yêu cầu BGSAVE, đọc log và trạng thái cuối.
4. Thử ghi mẫu, phân loại MISCONF với lỗi mạng.
5. Khôi phục điều kiện filesystem, chạy BGSAVE một lần và chờ kết quả.
6. Xác nhận ghi phục hồi; giải thích vì sao chỉ đổi cờ chặn không tương đương.

Nhánh AOF nên dùng fault injection hoặc volume/quota thử nghiệm biệt lập. Không làm đầy ổ dùng chung bằng file rác. Quan sát riêng append error và rewrite error; ghi trạng thái trước/sau và bộ file nhiều phần.

Cuối lab, giải thích dữ liệu có thể tái tạo, dữ liệu có thể chưa bền và cách restore test riêng.

### 13.2. Ba tình huống cần chẩn đoán

**A:** Sau đổi securityContext, snapshot lỗi quyền; disk còn nhiều. Kiểm chứng UID/GID, mount và quyền đường dẫn thực. Không mở rộng volume chỉ từ chữ MISCONF.

**B:** AOF write ok, rewrite err nhiều lần, dung lượng giảm đều. Kiểm chứng log rewrite, headroom và công việc nền. Không coi mọi dữ liệu đã mất; cũng không bỏ qua xu hướng có thể dẫn tới hết chỗ.

**C:** Node liên tục restart với policy AOF always và lỗi storage. Kiểm chứng log lần chạy trước và bộ persistence, không chỉ exception kết nối cuối cùng từ Java.

### 13.3. Mẫu kết luận điều tra

```text
Nhánh lỗi và thời điểm đầu tiên:
Node/role/version và persistence policy:
Command bị ảnh hưởng, kết quả rõ hay chưa rõ:
Bằng chứng INFO + log + storage/cgroup:
Nguyên nhân được xác minh:
Nguồn phục hồi và khoảng dữ liệu có nguy cơ:
Thao tác sửa và cấu hình tạm nếu có:
Bằng chứng snapshot/append/sync/rewrite phục hồi:
Đối soát dữ liệu và kiểm thử restore:
Theo dõi sau sửa và biện pháp ngăn tái diễn:
```

Kết luận tốt nối được lỗi ứng dụng với công đoạn lưu bền cụ thể, bằng chứng nguyên nhân và điều kiện phục hồi. Chỉ có “SET chạy lại được” hoặc “đã restart” chưa đủ để khẳng định dữ liệu có thể phục hồi đúng cam kết.
