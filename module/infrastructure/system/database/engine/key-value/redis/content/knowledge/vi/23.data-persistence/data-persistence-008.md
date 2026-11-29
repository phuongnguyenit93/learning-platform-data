# Phát hiện tệp hỏng và sử dụng công cụ kiểm tra trong Redis

## 1. Bối cảnh: Redis chạy trong RAM nhưng dữ liệu bền vững nằm trên đĩa

Redis phục vụ các cấu trúc dữ liệu như String, Hash, Set, Sorted Set và Streams chủ yếu từ bộ nhớ. Để khôi phục dữ liệu sau khi tiến trình dừng, Redis có các cơ chế **persistence** phổ biến:

- **RDB** (*Redis Database snapshot*): chụp trạng thái dữ liệu tại một thời điểm và lưu thành tệp snapshot.
- **AOF** (*Append Only File*): lưu các thao tác ghi theo cơ chế nhật ký để khôi phục trạng thái khi khởi động lại.
- **Kết hợp RDB + AOF**: trong một số cấu hình Redis dùng cả hai để cân bằng tốc độ khôi phục và mục tiêu mất dữ liệu.
- **Không bật persistence**: thường phù hợp với cache có thể tái dựng, nhưng không được coi là kho dữ liệu bền vững.

Giả sử hệ thống đăng ký khóa học dùng Redis để lưu:

~~~text
app:course:redis101:remaining       -> String: 12
app:course:redis101:participants    -> Set user IDs
app:stream:course-events            -> Redis Stream
app:cache:lesson:101                -> String JSON có TTL
~~~

Sau sự cố mất điện hoặc lỗi ổ đĩa, Redis có thể **không khởi động được**, khởi động với ít dữ liệu hơn kỳ vọng hoặc phát cảnh báo persistence. Nguyên nhân có thể là tệp RDB/AOF hỏng, tệp bị cắt cụt, thiếu segment trong AOF nhiều phần, lỗi quyền truy cập hoặc trạng thái backup/restore không nhất quán.

Khi gặp sự cố, quyết định nguy hiểm nhất là **sửa hoặc xóa tệp gốc ngay để Redis khởi động**. Thao tác này có thể phá hủy chứng cứ, làm mất những write còn có khả năng cứu được và khiến việc đối soát nghiệp vụ khó hơn.

Bài thuộc chương **Lưu trữ bền vững** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`: liên hệ persistence với cấu trúc Redis, TTL, replication, Redis Cluster, Java client và vận hành hệ thống.

**Sau bài học, bạn có thể:**

1. Phân biệt tệp RDB, AOF truyền thống và multipart AOF của Redis hiện đại.
2. Nhận ra dấu hiệu tệp hỏng và phân biệt với lỗi quyền, thiếu đĩa, sai cấu hình hoặc phiên bản.
3. Thu thập log, metadata, `INFO persistence`, dấu thời gian và checksum **mà không làm xấu thêm hiện trạng**.
4. Dùng `redis-check-rdb` và `redis-check-aof` trong chế độ kiểm tra phù hợp trên **bản sao offline**.
5. Hiểu rủi ro của `redis-check-aof --fix`: sửa cấu trúc bằng cách bỏ phần không thể phục hồi có thể **mất lệnh ghi**.
6. Xử lý tình huống AOF có đoạn cuối bị cắt, phần thân lỗi, manifest thiếu segment hoặc RDB checksum không hợp lệ.
7. Lập kế hoạch phục hồi từ backup, replica hoặc nguồn dữ liệu có thẩm quyền theo RPO/RTO.
8. Thiết kế runbook sự cố, kiểm thử restore, xác minh dữ liệu sau phục hồi và giảm nguy cơ tái diễn.

## 2. Định nghĩa “tệp hỏng” phải gắn với bằng chứng

Một tệp persistence được xem là có vấn đề khi Redis hoặc công cụ kiểm tra **không thể đọc/giải mã hợp lệ**, hoặc dữ liệu nhận được không đáp ứng yêu cầu khôi phục. Tuy nhiên, **không phải mọi lỗi khởi động Redis đều là tệp bị hỏng**.

| Hiện tượng | Khả năng nguyên nhân | Chưa nên kết luận |
|---|---|---|
| Redis báo checksum RDB sai | Byte trong snapshot không khớp checksum | Không tự biết nguyên nhân do disk, copy lỗi hay can thiệp |
| Redis báo unexpected EOF ở AOF | AOF bị cắt, có thể ở phần đuôi sau crash | Không mặc định mọi dữ liệu đều mất |
| Redis báo cannot open dump file | Quyền, đường dẫn, mount, thiếu file | Không chứng minh nội dung tệp lỗi |
| Redis không ghi AOF mới được | Disk full, read-only filesystem, permission | Không tự suy AOF cũ đã hỏng |
| Redis khởi động với dữ liệu cũ | Snapshot/AOF cũ, cấu hình khác, replica lag | Có thể không liên quan corruption |
| Redis 7+ báo manifest/segment AOF thiếu | Bộ multipart AOF không đủ tệp hoặc đường dẫn sai | Không chỉ “sửa một file appendonly.aof” |
| `redis-check-rdb` báo lỗi khi mở file | Phiên bản công cụ không tương thích, file sai hoặc byte hỏng | Phải đối chiếu header/version/log |
| Key mất sau restart | TTL hết hạn, eviction, sai database, failover mất write | Không thể khẳng định RDB/AOF corruption |
| `BGSAVE` fail | Fork/memory/disk/quyền/IO | Không phải bằng chứng RDB đang load lỗi |
| Replica có dữ liệu khác primary | Replication lag/failover/config khác | Không thể giải thích chỉ bằng checksum |

**Nguyên tắc chẩn đoán:** thu thập **thông báo lỗi chính xác**, tên tệp, mốc thời gian, version, cấu hình và trạng thái filesystem. Chỉ sau đó mới chọn công cụ kiểm tra.

### 2.1. RDB và AOF có tính chất sự cố khác nhau

RDB là snapshot một thời điểm: nếu snapshot duy nhất hỏng, có thể phải phục hồi từ snapshot/backup khác hoặc một nguồn có dữ liệu đủ mới.

AOF là chuỗi thay đổi dữ liệu: một phần đuôi bị cắt khi crash có thể được xử lý theo chính sách tải AOF và công cụ kiểm tra, nhưng **mất một đoạn giữa, thiếu segment hoặc lỗi byte nghiêm trọng** có thể ảnh hưởng nhiều lệnh sau đó. Không có bảo đảm rằng một thao tác `--fix` sẽ khôi phục được tất cả lệnh ghi.

### 2.2. Đảm bảo khôi phục khác với đảm bảo đã nhận ghi

Một `SET`, `EXEC` hoặc `EVAL` trả thành công xác nhận thao tác ở Redis tại thời điểm xử lý, **không mặc định** cho biết write đã fsync vào đĩa hoặc đã được mọi replica áp dụng.

- RDB phụ thuộc lịch snapshot.
- AOF phụ thuộc `appendfsync` và các cơ chế buffering/fdatasync.
- Replication thường bất đồng bộ; primary failover có thể có cửa sổ mất write.
- Backup có thời điểm tạo và retention, có thể cũ hơn dữ liệu vừa phục vụ.

Do đó trước khi “sửa” file phải biết **RPO** (*Recovery Point Objective*: mức mất dữ liệu theo thời gian chấp nhận) và **RTO** (*Recovery Time Objective*: thời gian khôi phục chấp nhận). Một tệp có thể đọc được sau sửa chưa chắc đáp ứng RPO hay invariant nghiệp vụ.

## 3. Nhận diện các loại tệp persistence

### 3.1. RDB snapshot

Một cấu hình điển hình:

~~~text
dir /var/lib/redis
dbfilename dump.rdb
save 900 1
rdbchecksum yes
~~~

Các dòng trên chỉ là **ví dụ cấu hình**, không được sửa vào Redis production khi không có kế hoạch. `dir` xác định thư mục lưu trữ, `dbfilename` là tên tệp snapshot và `rdbchecksum` liên quan tới kiểm tra checksum khi tính năng đó được bật.

RDB có header/metadata định dạng theo version, nội dung dữ liệu và có thể có checksum. `redis-check-rdb` có thể phân tích định dạng để phát hiện nhiều kiểu lỗi, nhưng **không phải công cụ phục hồi tự động mọi RDB bị hỏng**.

### 3.2. AOF truyền thống: một tệp append-only

Trong cách tổ chức AOF cũ, thường thấy tệp như:

~~~text
/var/lib/redis/appendonly.aof
~~~

Nội dung AOF mang ngữ nghĩa các lệnh ghi trong định dạng protocol phù hợp. Khi crash xảy ra ở cuối một bản ghi, có thể có **đuôi chưa hoàn chỉnh**. Tùy cấu hình và phiên bản, Redis có thể xử lý/truncate phần đuôi trong lúc nạp hoặc từ chối khởi động.

Không mở và sửa AOF bằng editor thông thường để “xóa dòng cuối” vì định dạng có **độ dài byte của tham số**, không đơn giản là văn bản mỗi dòng một lệnh.

### 3.3. Multipart AOF (Redis 7+ và các bản phân phối hỗ trợ)

Trong Redis 7 trở lên, AOF có thể được tổ chức thành nhiều tệp trong một thư mục do cấu hình `appenddirname` xác định. Một hình thức thường gặp:

~~~text
/var/lib/redis/
└── appendonlydir/
    ├── appendonly.aof.manifest
    ├── appendonly.aof.1.base.rdb
    ├── appendonly.aof.1.incr.aof
    └── ... các segment do Redis quản lý
~~~

Tên cụ thể phụ thuộc cấu hình, phiên bản và lịch sử rewrite. **Không suy ra tệp gốc luôn tên giống ví dụ**.

- **Manifest** mô tả các file AOF thuộc tập dữ liệu hiện tại và vai trò/thứ tự của chúng.
- **Base file** có thể là RDB preamble hoặc dạng AOF tùy cách rewrite/config.
- **Incremental file** chứa các thay đổi sau mốc base, có thể có nhiều segment.
- Rewrite AOF có thể tạo file mới, chuyển manifest và dọn file cũ sau khi hoàn tất.

Với multipart AOF, **không được chép một segment đơn lẻ rồi coi đó là backup hoàn chỉnh**, không tự đổi tên/xóa file dựa trên số thứ tự và không đưa `redis-check-aof --fix` vào file gốc mà chưa xác minh cách công cụ của phiên bản đó làm việc với manifest/segment.

### 3.4. Khi cùng bật RDB và AOF

Nếu Redis được cấu hình sử dụng AOF, lúc startup Redis thường ưu tiên nạp dữ liệu phục hồi từ AOF theo cơ chế/version thích hợp, thay vì mặc định chọn `dump.rdb` chỉ vì snapshot đó có mặt.

Điều này quan trọng: **một dump.rdb hợp lệ không chứng minh server có thể khởi động khi AOF được bật và hỏng**. Ngược lại, tệp AOF trong thư mục có thể không phải nguồn đang được server cấu hình dùng.

Không “chữa cháy” bằng cách tắt AOF hoặc đổi `appendonly no` rồi start dữ liệu cũ mà chưa xác định **mất bao nhiêu write** và ảnh hưởng invariant.

## 4. Thu thập chứng cứ trước khi sửa bất cứ tệp nào

### 4.1. Thông tin cơ bản cần ghi nhận

Một phiếu sự cố nên có:

| Trường | Ví dụ / cách thu thập | Mục đích |
|---|---|---|
| Incident ID | `redis-persist-incident-2026-001` | Liên kết log, quyết định, bản sao |
| Redis version/build | `INFO server` hoặc binary/version đã xác minh | Dùng công cụ tương thích |
| Mode/topology | Standalone/primary/replica/Cluster | Chọn nguồn restore, tránh tác động sai node |
| Đường dẫn cấu hình | `dir`, `dbfilename`, `appendfilename`, `appenddirname` | Xác định file thật đang được dùng |
| Persistence mode | RDB, AOF hoặc cả hai | Chọn phương pháp kiểm tra |
| Log lỗi đầu tiên | Message, timestamp, file/offset nếu có | Khoanh vùng vị trí hỏng |
| File metadata | Size, modified time, owner, mount | Phân biệt truncation/quyền |
| Filesystem health | Free space, read-only, I/O error | Tránh sửa file khi hardware vẫn lỗi |
| Backup gần nhất | Timestamp, integrity và restore test | Lựa chọn khôi phục an toàn |
| Replica state | Lag, có đủ dữ liệu hay không | Nguồn thay thế tiềm năng |
| RPO/RTO | Yêu cầu từ vận hành/nghiệp vụ | Quyết định dùng backup hay repair |
| Bản sao phục vụ điều tra | Vị trí, SHA-256, quyền truy cập | Bảo toàn chứng cứ |

Không dán các giá trị secret, private data hoặc đường dẫn chứa credential vào ticket hay chat công khai.

### 4.2. Nếu Redis còn chạy

Với tài khoản có quyền và việc đọc không gây tải quá mức, có thể lấy:

~~~redis
INFO server
INFO persistence
INFO replication
INFO memory
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appendonly
CONFIG GET appendfilename
CONFIG GET appenddirname
CONFIG GET appendfsync
CONFIG GET aof-load-truncated
CONFIG GET rdbchecksum
LASTSAVE
~~~

Cần diễn giải:

- `INFO persistence` có các trường về trạng thái `rdb_last_bgsave_status`, `rdb_last_save_time`, `aof_enabled`, `aof_last_write_status`, `aof_last_bgrewrite_status` hoặc những trường tương ứng theo version.
- `INFO replication` giúp xác định primary/replica và trạng thái liên kết, **không phải một phép kiểm tra integrity của file**.
- `LASTSAVE` cho thời điểm snapshot cuối đã hoàn tất theo Redis, **không chứng minh bản backup độc lập đã kiểm tra đọc được**.
- `CONFIG GET` có thể bị ACL hạn chế; một lỗi `NOPERM` không có nghĩa Redis bị hỏng.
- Một số option `appenddirname` hoặc field persistence có thể không tồn tại trên Redis cũ; không suy từ đó là corruption.
- `INFO persistence` báo `ok` ở một lần save/write không bảo đảm mọi byte trên filesystem sẽ đọc được mãi mãi, nên cần verify trên backup.

**Không dùng `CONFIG SET`, `BGSAVE` hoặc `BGREWRITEAOF` một cách tự phát để thăm dò** khi disk/full, I/O lỗi hoặc đang cần giữ chứng cứ. Những lệnh đó có thể tạo I/O và thay đổi file trên đĩa.

### 4.3. Nếu Redis không khởi động

Khi instance đang down, không thể lấy `INFO` trực tiếp từ chính instance đó. Thu thập qua:

- Log của Redis ở lần startup thất bại.
- Config file/command-line của tiến trình đã được quản trị.
- Metadata bản sao volume/container và mount path.
- Thông tin binary/version từ môi trường triển khai.
- Lịch backup/monitoring trước thời điểm lỗi.
- Replica/primary khác **nếu được phép**, không nhầm với node đang lỗi.

Không tự khởi động nhiều instance Redis trên **cùng một thư mục dữ liệu đang được tiến trình khác dùng**. Những tiến trình đó có thể ghi đè, rewrite hoặc làm thay đổi trạng thái file trong lúc điều tra.

### 4.4. Khung thời gian điều tra

~~~mermaid
flowchart TD
    A["Phát hiện startup/persistence error"] --> B["Chặn thao tác có thể thay đổi file gốc"]
    B --> C["Lưu log, config, metadata và mức ảnh hưởng"]
    C --> D["Xác định node, RDB/AOF, file set"]
    D --> E["Sao chép toàn bộ dataset/manifest/segment"]
    E --> F["Kiểm chứng checksum và bản sao"]
    F --> G["Chạy công cụ check trên copy offline"]
    G --> H{"Có backup/replica tốt phù hợp RPO?"}
    H -- "Có" --> I["Restore vào môi trường cô lập và validate"]
    H -- "Không" --> J["Xét sửa copy AOF có điều kiện và đối soát"]
    I --> K["Chạy tiêu chí nghiệm thu dữ liệu/ứng dụng"]
    J --> K
    K --> L["Quyết định cutover theo runbook"]
~~~

Mục đích là **không sửa tệp gốc trước khi biết nguyên nhân** và luôn có đường rollback. Nếu ổ đĩa đang có I/O errors, cần thực hiện imaging/thu thập bản sao bằng công cụ hạ tầng phù hợp, hạn chế hoạt động trên thiết bị lỗi.

## 5. Quy trình tạo bản sao offline để kiểm tra

### 5.1. Nguyên tắc bất biến

**Bước 1 — Xác định nguồn:** đường dẫn RDB/AOF thật, bao gồm manifest và mọi segment liên quan đối với multipart AOF.

**Bước 2 — Ngừng writer trên nguồn dùng làm bản sao:** dừng tiến trình Redis sau khi đã đánh giá impact, hoặc dùng snapshot storage nhất quán theo công cụ của hạ tầng. Không copy từng tệp multipart AOF rải rác trong lúc Redis đang rewrite rồi coi tập đó là snapshot nguyên tử.

**Bước 3 — Sao chép vào thư mục điều tra riêng:** đặt tên theo incident ID và thời điểm lấy mẫu. Giữ nguyên cấu trúc directory, file name/manifest và metadata phù hợp.

**Bước 4 — Ghi nhận checksum:** SHA-256 của bản sao và, nếu có thể, nguồn ngay tại thời điểm snapshot. Hash giúp phát hiện bản sao bị thay đổi sau đó; **một checksum mới không tự chứng minh tệp hợp lệ với Redis**.

**Bước 5 — Tách 2 working copy:** một **evidence copy** chỉ đọc, một **repair test copy** dùng để kiểm tra/sửa có kiểm soát.

**Bước 6 — Không đưa working copy vào đường dữ liệu live:** bản sao dùng ở thư mục/hệ thống lab khác; không cho Redis production tự động mount và rewrite nó.

### 5.2. Ví dụ ghi hash trên Linux và Windows

Ví dụ Linux khi đã có file copy và được phép truy cập:

~~~bash
sha256sum /safe/redis-incident/evidence/dump.rdb
sha256sum /safe/redis-incident/evidence/appendonlydir/appendonly.aof.manifest
~~~

Ví dụ PowerShell trên Windows:

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "D:\redis-incident\evidence\dump.rdb"
~~~

Chỉ làm khi đường dẫn thật đã được xác nhận. **Không suy đường dẫn production từ ví dụ**; không chạy thao tác `rm`, `mv` hoặc đổi tên file gốc để “thử nhanh”.

Hash của mỗi file trong multipart AOF giúp biết file nào được kiểm tra, nhưng phải bảo toàn **cả tập file và manifest**. Một bộ file lấy từ hai thời điểm khác nhau có thể không khớp dù từng file có hash hợp lệ.

### 5.3. Snapshot storage không có nghĩa mọi database đã đồng bộ

Một filesystem snapshot có thể cung cấp hình ảnh ổ đĩa tại một thời điểm, nhưng tính nhất quán ứng dụng/Redis còn phụ thuộc dữ liệu đã được flush, cấu hình persistence và cách chụp volume. Nếu dataset trải nhiều volume, cần snapshot nhất quán **tất cả volume liên quan**.

Không coi snapshot VM đang có Redis ghi mạnh vào nhiều file là backup chắc chắn restore được nếu chưa thực hiện **restore test**.

## 6. Công cụ redis-check-rdb: kiểm tra snapshot RDB

### 6.1. Mục đích và điều kiện sử dụng

`redis-check-rdb` là công cụ kiểm tra cấu trúc/khả năng đọc của tệp RDB trong những bản Redis có cung cấp utility tương ứng. Nó có thể phát hiện lỗi định dạng, dữ liệu bị cắt và checksum khi RDB có checksum thích hợp.

Dùng công cụ **cùng phiên bản Redis hoặc một phiên bản được xác nhận tương thích với file**. Nếu lấy Redis checker quá cũ để đọc RDB format mới, checker có thể từ chối format mặc dù tệp không bị hỏng.

Cách gọi thông dụng:

~~~bash
redis-check-rdb /safe/redis-incident/evidence/dump.rdb
~~~

Đây là thao tác **kiểm tra**, không phải công cụ bảo đảm có thể sửa mọi dữ liệu hỏng. Trên một số môi trường, `redis-check-rdb` có thể là binary riêng hoặc được phân phối cùng Redis tooling; tên/path cài đặt phụ thuộc gói.

### 6.2. Diễn giải kết quả

Một kết quả check hợp lệ có thể cho biết checker đọc được cấu trúc RDB đến cuối và không phát hiện lỗi theo các phép kiểm tra được thực hiện. Điều đó **không bảo đảm**:

- Snapshot đủ mới theo RPO.
- Mọi business invariant còn đúng.
- Redis application sẽ không gặp lỗi do schema/kiểu dữ liệu.
- Phần đĩa/volume live vẫn khỏe sau khi kiểm tra bản copy.
- RDB khôi phục đúng với các module/extension không có trên server đích.
- Mọi byte là dữ liệu “đúng nghiệp vụ” thay vì đã bị ghi sai trước lúc snapshot.

Nếu checker báo lỗi, thu lại **toàn bộ error output và offset** (nếu có), không tự sửa byte bằng editor. So sánh với log Redis và bản backup khác để xác định có phải lỗi file thật hay mismatch phiên bản/tool.

### 6.3. Khi RDB bị hỏng thì sửa bằng gì?

Thông thường ưu tiên:

1. Tìm **backup/snapshot RDB hợp lệ** và thử restore trong môi trường cô lập.
2. Nếu có **replica hoặc nguồn dữ liệu khác** đủ mới, đánh giá có thể lấy snapshot an toàn từ đó.
3. Nếu Redis còn chạy và dataset trong RAM vẫn đúng, cân nhắc phương án tạo snapshot mới theo runbook được phê duyệt sau khi đã bảo toàn chứng cứ và xử lý lỗi storage.
4. Nếu không có nguồn tốt, thực hiện điều tra phục hồi chuyên sâu và đánh giá mất dữ liệu; **không coi redis-check-rdb là một tùy chọn --fix tương đương redis-check-aof**.

Không ghi đè `dump.rdb` trên đĩa lỗi bằng bản mới khi chưa hiểu tại sao lần ghi trước bị hỏng. Sửa hoặc thay hardware/filesystem/permissions trước khi đưa dữ liệu khôi phục vào phục vụ.

### 6.4. RDB checksum và giới hạn

RDB có thể dùng checksum (ví dụ theo cấu hình `rdbchecksum yes`) để phát hiện thay đổi byte ngoài dự kiến. Checksum hỗ trợ xác minh toàn vẹn **ở mức file**, nhưng không phải chữ ký số xác thực nguồn hay bằng chứng chống can thiệp có chủ đích.

Nếu chức năng checksum bị tắt hoặc bản format khác không có trường tương ứng, checker vẫn có các bước kiểm tra định dạng nhưng sẽ không có cùng khả năng phát hiện mọi lỗi bit. Không tắt checksum production chỉ để vượt một lỗi đọc snapshot.


## 7. Kiểm tra AOF bằng redis-check-aof

### 7.1. Định dạng không phải file log văn bản thông thường

AOF lưu các thao tác ghi theo một định dạng Redis có thể tải lại; trong một số trường hợp nó chứa nội dung kiểu RESP. Ví dụ mô tả dễ đọc của một lệnh:

~~~text
*3
$3
SET
$8
demo:key
$5
hello
~~~

File thực dùng CRLF và những trường độ dài byte; không được mở AOF trong editor rồi tùy tiện xóa “một dòng” vì có thể phá định dạng. Ngoài ra, AOF base của Redis hiện đại có thể dùng **RDB preamble** và AOF có thể được tổ chức thành nhiều segment.

### 7.2. Kiểm tra AOF một file trên bản sao

~~~bash
redis-check-aof /safe/redis-incident/evidence/appendonly.aof
~~~

Cú pháp trên là cách sử dụng phổ biến đối với AOF truyền thống. Trước khi chạy, cần chắc chắn:

1. File đó là **bản sao offline** tách khỏi Redis đang ghi.
2. Binary checker tương thích với version/format.
3. Có đủ quyền đọc, không cần thay permissions tệp gốc.
4. Lưu stdout, stderr, return code và file path trong incident report.
5. Không suy “file không lỗi” thành “đã khôi phục đủ data nghiệp vụ”.

Với **multipart AOF**, phải đối chiếu cách checker phiên bản đó xử lý manifest và file thành phần. Kiểm tra ngẫu nhiên một incremental segment rồi kết luận toàn bộ dataset hợp lệ là sai.

### 7.3. Tìm cú pháp đúng theo phiên bản

Có thể thử cách xem usage trên môi trường lab/được cấp phép:

~~~bash
redis-check-aof --help
redis-check-rdb --help
~~~

Nếu binary không hỗ trợ tùy chọn help như trên, tham khảo hướng dẫn của đúng build. Cú pháp, những tùy chọn fix, RDB preamble và cách kiểm tra multi-part AOF có thể thay đổi theo phiên bản; không sao chép một ví dụ cũ để dùng lên production.

### 7.4. Đuôi bị cắt khác corruption phần thân

- **Đuôi AOF chưa hoàn chỉnh:** Redis crash trong lúc append một lệnh. Có thể bỏ phần cuối chưa hoàn chỉnh theo cơ chế được hỗ trợ, nhưng vẫn mất write.
- **Hỏng ở giữa file:** lỗi byte/định dạng xuất hiện trước nhiều write hợp lệ. Truncate tại vị trí lỗi có thể bỏ **rất nhiều thay đổi sau đó**.
- **Thiếu segment/manifest:** AOF multipart không thể đọc như một file độc lập dù những segment còn lại không có lỗi parser.

Cần phân biệt ba trường hợp trước khi quyết định can thiệp, vì mức độ dữ liệu có nguy cơ mất khác nhau.

## 8. redis-check-aof --fix: thao tác có khả năng mất write

### 8.1. --fix không tự phục hồi mọi dữ liệu

Trong phiên bản hỗ trợ, `redis-check-aof --fix` có thể thay đổi file nhằm tạo dạng AOF có thể đọc lại, ví dụ loại bỏ phần cuối lỗi. Nó **không** tái tạo các lệnh bị mất.

Rủi ro:

- Loại bỏ các write sau điểm lỗi.
- Làm state Redis lệch với database, broker hoặc các replica.
- Mất bằng chứng forensic nếu chạy trên file gốc.
- Phá mối quan hệ manifest/segment nếu dùng không đúng cách trên multipart AOF.

**Luôn giữ evidence copy chỉ đọc. Chỉ thử sửa một working copy riêng** sau khi có quyết định theo RPO, phê duyệt vận hành và xác định không có nguồn backup/replica tốt hơn.

### 8.2. Quy trình mẫu trên AOF truyền thống

Các lệnh chỉ minh họa trên một bản sao đã xác minh đường dẫn; cú pháp chính xác phải đối chiếu binary/version:

~~~bash
redis-check-aof /safe/redis-incident/working/appendonly.aof
redis-check-aof --fix /safe/redis-incident/working/appendonly.aof
redis-check-aof /safe/redis-incident/working/appendonly.aof
~~~

Không dùng `yes | redis-check-aof --fix` để tự động đồng ý thay đổi dữ liệu. Một công cụ có thể hỏi xác nhận; trước khi trả lời phải biết file nào sẽ thay đổi và phần nội dung nào có thể bị bỏ.

Trình tự kiểm soát:

1. Thu thập log/checksum và đóng băng evidence.
2. Tạo working copy và ghi hash ban đầu.
3. Chạy check trước khi sửa, ghi offset lỗi.
4. Ước lượng phần dữ liệu sẽ mất hoặc chưa phục hồi.
5. Phê duyệt fix, chỉ chạy trên working copy.
6. Chạy checker lại.
7. Khởi động Redis **test cô lập** với working copy.
8. Đối chiếu key, key type, TTL, Streams và dữ liệu bên ngoài.
9. Chỉ cutover khi restore test và RPO/RTO đạt yêu cầu.

### 8.3. Khi file hợp lệ sau sửa nhưng business sai

~~~text
10:00 - SET order:42:status pending
10:01 - DECR product:9:stock
10:02 - SET order:42:status paid
10:03 - XADD stream:order-events ...
10:04 - Host crash khi append
~~~

Nếu công cụ cắt AOF đến một offset trước các ghi quan trọng, Redis có thể khởi động nhưng thiếu trạng thái đơn hàng hoặc event. Dù parser báo PASS, dữ liệu đã phục hồi **không tự thỏa** bất biến tồn kho và thanh toán.

Cần đối soát orderId/transactionId với nguồn sự thật. Nếu Redis là cache có thể tái dựng, cân nhắc rebuild; nếu Redis đang chứa event/job duy nhất, phải đánh giá mất dữ liệu nghiêm trọng.

### 8.4. aof-load-truncated

`aof-load-truncated` liên quan cách Redis xử lý **AOF bị cắt cụt** khi tải trong những tình huống được hỗ trợ. Tùy version/config, Redis có thể chấp nhận phần AOF hợp lệ và bỏ phần đuôi thay vì từ chối startup.

Điều đó không có nghĩa “data intact”: các write ở cuối có thể mất. Hơn nữa, không tự coi corruption giữa file hoặc manifest thiếu segment là một tail truncation thông thường.

Không chỉnh tùy chọn này để ép production startup trước khi lưu bản sao và xác định hậu quả dữ liệu. Ngay cả khi Redis tự xử lý đuôi, cần lưu log và reconcile.

## 9. Multipart AOF và manifest trong Redis 7+

### 9.1. Nhận diện tập file

~~~text
appendonlydir/
  appendonly.aof.manifest
  appendonly.aof.5.base.rdb
  appendonly.aof.5.incr.aof
  appendonly.aof.6.incr.aof
~~~

Tên chỉ là ví dụ. Manifest mô tả những base/incremental file đang thuộc dataset và thứ tự phù hợp. Không chọn “file số lớn nhất” rồi bỏ phần còn lại.

### 9.2. Những lỗi thường gặp

| Dấu hiệu | Khả năng nguyên nhân | Bước đầu |
|---|---|---|
| Manifest nhắc file không tồn tại | Copy/backup thiếu hoặc cleanup sai | Tìm lại **cả bộ** nhất quán |
| Base file `.base.rdb` hỏng | Lỗi RDB hoặc storage | Kiểm tra base với utility phù hợp |
| `incr.aof` lỗi ở đuôi | Crash lúc append | Phân tích phạm vi dữ liệu có thể mất |
| File có trên disk nhưng manifest không nhắc | Rewrite, file tạm/cũ | Không tự thêm file vào manifest |
| Manifest đọc lỗi | Metadata bị cắt hoặc copy giữa lúc rewrite | Giữ evidence, tìm backup |
| File và manifest khác timestamp | Snapshot không nhất quán | Chụp lại khi có writer quiescence |

### 9.3. Không sửa manifest tùy tiện

Sửa manifest bằng editor để bỏ một segment thiếu có thể làm Redis replay một lịch sử không đầy đủ. Thêm file khác không nằm trong manifest cũng không tự đúng; thứ tự của những write có thể sai.

Không tự xóa file có hậu tố `old`, `tmp` hoặc số generation nhỏ vì cho rằng không còn dùng. Khi AOF rewrite đang chạy, Redis có thể cần file cũ và mới trong một chu kỳ chuyển đổi.

### 9.4. Khi kiểm tra multi-part AOF

Cần ghi rõ:

- Phiên bản Redis và checker.
- `appenddirname`, `appendfilename` và đường dẫn manifest.
- Tập segment/base của cùng một bản snapshot.
- Kết quả kiểm tra từng file/tập file theo khả năng utility.
- Cách Redis cô lập đã load cả bộ từ manifest.
- Những segment bị mất/không kiểm chứng được và hậu quả RPO.

Không dùng checker một segment như bằng chứng **toàn bộ** multipart AOF tốt.

## 10. Backup, replica hay sửa copy: lựa chọn khôi phục

| Tình huống | Ưu tiên | Kiểm tra quan trọng |
|---|---|---|
| Backup đủ mới và đã thử restore | Restore backup vào test instance | RPO, integrity, business invariant |
| Replica còn dữ liệu gần thời điểm lỗi | Đánh giá replica làm nguồn phục hồi | Replication lag, consistency |
| Redis chỉ là cache hoàn toàn tái dựng được | Rebuild có kiểm soát | Không tồn tại dữ liệu độc nhất |
| AOF cũ lỗi cuối file | Sửa **working copy** nếu được phê duyệt | Mức mất write và restore test |
| AOF lỗi giữa file | Tìm backup/replica trước | Truncate có thể mất hàng loạt write |
| Multipart AOF thiếu segment | Khôi phục nguyên bộ đủ manifest | Không trộn dữ liệu từ hai thời điểm |
| RDB duy nhất bị hỏng | Backup/dữ liệu từ hệ khác; phục hồi chuyên sâu | `redis-check-rdb` không tự sửa |
| Không có nguồn tốt và dữ liệu quan trọng | Escalate quyết định phục hồi/mất dữ liệu | Giữ evidence, không overwrite |

### 10.1. Replica không thay thế backup

Replica có thể nhận update gần đây hơn RDB backup, nhưng cũng có thể:

- Chưa nhận write mới do replication bất đồng bộ.
- Đồng bộ cả lỗi logic/xóa nhầm từ primary.
- Nằm trong cùng failure domain ổ đĩa/mạng.
- Không có lịch sử để phục hồi state trước một bug triển khai.

Vì vậy cần backup tách biệt, theo phiên bản, kiểm tra định kỳ; không tự promote replica hoặc dùng `REPLICAOF NO ONE` trên production để thử khi chưa có runbook.

### 10.2. Cache có thể rebuild nhưng cần kiểm tra phạm vi

Trước khi bỏ persistence hỏng của “Redis cache”, kiểm tra xem Redis có đang giữ **session, counter, Stream, lock, requestId, dữ liệu chưa được ghi vào hệ thống khác** hay không. Đảm bảo nguồn dữ liệu có thẩm quyền còn đủ, hệ thống có thể chịu cold start và có cơ chế warm cache/rate limit.

Không chạy `FLUSHDB` hoặc `FLUSHALL` chỉ vì tên service có chữ “cache”.

## 11. Restore test trên Redis cô lập

### 11.1. Vì sao check OK chưa phải hoàn tất?

Checker xác minh định dạng theo khả năng. Restore test chứng minh Redis có thể **nạp** dataset và ứng dụng có thể **đọc/diễn giải** các key quan trọng.

Tạo môi trường test với Redis version/module tương thích, RAM/disk đủ, port và volume tách production, ACL/TLS phù hợp, không kết nối nhầm vào cluster live, không chạy side effect (email/payment) khi smoke test.

### 11.2. Luồng nghiệm thu

~~~mermaid
flowchart TD
    A["Chọn backup/copy AOF đã check"] --> B["Khởi động Redis cô lập"]
    B --> C{"Load thành công?"}
    C -- "Không" --> D["Giữ log, chọn phương án khác"]
    C -- "Có" --> E["Smoke test INFO persistence và key"]
    E --> F["Đối chiếu TTL, Hash/Set/Streams"]
    F --> G["Đối soát invariant với nguồn sự thật"]
    G --> H{"Đạt RPO, RTO và business correctness?"}
    H -- "Không" --> D
    H -- "Có" --> I["Phê duyệt cutover theo runbook"]
~~~

### 11.3. Ví dụ kiểm tra dữ liệu

Chỉ gọi trên **instance test** có key phù hợp:

~~~redis
PING
INFO server
INFO persistence
DBSIZE
TYPE app:course:redis101:remaining
GET app:course:redis101:remaining
SCARD app:course:redis101:participants
XLEN app:stream:course-events
TTL app:cache:lesson:101
~~~

`DBSIZE` không chứng minh các key có giá trị đúng. Với Redis Cluster, phải kiểm tra đúng shard/slot, không suy từ một node đơn lẻ.

### 11.4. Invariant ví dụ

~~~text
capacity = 100
remaining >= 0
SCARD(participants) <= capacity
remaining + SCARD(participants) == capacity
~~~

Ngoài kiểm tra key/value cần đối chiếu transaction IDs, các event đã ghi ở Streams, consumer groups, TTL, thời điểm hết hạn và những thay đổi đã commit ở database.

Một AOF parse hợp lệ sau fix vẫn có thể có `remaining=-1` hoặc mất một entry nghiệp vụ.

## 12. RPO/RTO và dữ liệu có nguy cơ mất

### 12.1. Timeline

~~~text
10:00:00  RDB backup hoàn tất
10:04:00  AOF tiếp tục nhận ghi
10:05:20  Crash
10:06:00  Startup lỗi do AOF
10:12:00  Có working copy sau khi check
~~~

Nếu restore RDB từ 10:00, những write sau đó có thể mất. Nếu restore AOF đã sửa, mốc dữ liệu cuối là những write thực tế còn có thể **replay**, không nhất thiết trùng mốc crash.

Lưu trong incident report:

- Mốc backup và latest confirmed state.
- Request/transaction IDs có nguy cơ mất.
- State đã commit ở database hoặc dịch vụ ngoài Redis.
- Các bước đối soát để tái tạo hoặc xử lý bất nhất.
- RPO và RTO thực tế sau phục hồi.

### 12.2. Integrity file khác correctness nghiệp vụ

| Lớp kiểm chứng | Cách kiểm | Kết luận có thể rút ra |
|---|---|---|
| Byte giống baseline | SHA-256 | Copy không thay đổi so với bản gốc ở thời điểm hash |
| RDB/AOF có cấu trúc hợp lệ | Checker đúng version | Chưa phát hiện lỗi cú pháp trong phạm vi checker |
| Redis nạp được | Restore test | Dataset có thể được đọc ở Redis test |
| Key type, TTL, Streams | Smoke test | Một tập thuộc tính đúng |
| Invariant nghiệp vụ | So với database/event log | Dữ liệu đáp ứng điều kiện ứng dụng |
| RPO/RTO | Incident metrics | Phục hồi đạt mục tiêu đã định |

Checksum không chứng minh dữ liệu ghi bởi ứng dụng là đúng: một AOF hợp lệ có thể chứa lỗi nghiệp vụ đã tồn tại trước crash.

### 12.3. Chờ replica/AOF không loại bỏ mọi rủi ro

Redis có những cơ chế chờ replica xác nhận và một số version có lệnh theo dõi trạng thái AOF, nhưng không có một lệnh riêng lẻ thay thế backup, transaction có thẩm quyền và đối soát cho mọi kiểu crash/failover. Không hứa “zero data loss” chỉ vì một lời gọi thành công.


## 13. Runbook ứng cứu tệp persistence hỏng

### 13.1. Pha A — Xác định ảnh hưởng, bảo toàn chứng cứ

Khi Redis báo lỗi load RDB/AOF hoặc không thể ghi persistence:

1. Xác định **instance, node, shard, role** và ứng dụng bị ảnh hưởng.
2. Thu thập log startup, Redis version, thời điểm lỗi và tình trạng traffic.
3. Kiểm tra có dấu hiệu disk full, read-only filesystem, I/O error hoặc permission.
4. Theo runbook, ngăn writer làm biến đổi thêm tệp cần điều tra; không chạy Redis thứ hai dùng chung volume.
5. Tạo snapshot/bản sao nhất quán của **toàn bộ file liên quan**, lưu checksum.
6. Ghi nhận RPO/RTO và dữ liệu quan trọng trước khi quyết định sửa.
7. Không restart lặp vô hạn, rewrite AOF hoặc chạy fix trên source gốc trong lúc chưa rõ nguyên nhân.

Một lỗi `MISCONF` hoặc background save thất bại có thể bắt nguồn từ disk/quyền, **không nhất thiết từ một RDB đã bị corrupt**. Không xóa snapshot chỉ vì Redis từ chối write.

### 13.2. Pha B — Phân loại nguyên nhân

~~~mermaid
flowchart TD
    A["Persistence/startup failure"] --> B{"Lỗi mở/ghi file, disk, ACL?"}
    B -- "Có" --> C["Kiểm tra filesystem, bảo toàn evidence"]
    B -- "Không" --> D{"Lỗi đọc RDB?"}
    D -- "Có" --> E["redis-check-rdb trên copy"]
    D -- "Không" --> F{"Lỗi AOF/manifest?"}
    F -- "Có" --> G["Checker đúng version trên bộ AOF copy"]
    F -- "Không" --> H["Đối chiếu log, cấu hình, version, module"]
    E --> I["Chọn backup/replica/repair test"]
    G --> I
    C --> I
    H --> I
    I --> J["Restore test cô lập + đối soát"]
~~~

Nếu ổ đĩa có bad blocks/I/O errors, việc tiếp tục đọc đi đọc lại file có thể gây hại. Cần phối hợp đội storage và dùng phương pháp snapshot/imaging phù hợp, thay vì cố chạy utility trực tiếp trên thiết bị lỗi.

### 13.3. Pha C — Chọn nguồn khôi phục

Ưu tiên backup đã xác minh nếu đáp ứng RPO. Nếu replica có dữ liệu tốt hơn, đánh giá replication lag và tính nhất quán trước khi lấy làm nguồn. Nếu không có nguồn tốt, chỉ cân nhắc sửa **working copy** khi tổ chức chấp nhận nguy cơ mất write.

Mọi quyết định phải ghi: chọn file/bản sao nào, lý do, phạm vi data có nguy cơ mất, kết quả check/restore và kế hoạch rollback.

### 13.4. Pha D — Nghiệm thu và cutover

Trước khi đưa Redis phục hồi vào phục vụ:

- Đã restore trên instance cô lập và không có lỗi load.
- Key quan trọng, TTL, Set/ZSet/Hash, Streams và invariant đạt kỳ vọng.
- Cấu hình persistence/volume/permission đã được kiểm tra.
- Đã xác định nguy cơ mất transaction hoặc event, có kế hoạch reconciliation.
- Không tạo tình trạng split-brain hai primary cùng nhận write.
- Đã phê duyệt cutover, điều phối Java clients và theo dõi sau chuyển.
- RPO/RTO thực tế và những giới hạn của phương án được ghi trong incident report.

Không biến “Redis PING OK” thành tiêu chí nghiệm thu duy nhất.

### 13.5. Pha E — Hậu kiểm

Sau sự cố, xác định nguyên nhân gốc: disk full, mất điện, permission đổi, container mount sai, backup thiếu segment, copy lúc rewrite, version checker không tương thích, bug ứng dụng hay thiếu restore test.

Theo dõi hạng mục phòng ngừa cụ thể thay vì chỉ ghi “đã sửa AOF”.

## 14. Đọc INFO persistence và phân biệt lỗi hạ tầng

### 14.1. Những trường thường dùng

Trên Redis còn hoạt động và với quyền đọc phù hợp:

~~~redis
INFO server
INFO persistence
INFO replication
INFO commandstats
CONFIG GET appendonly
CONFIG GET appenddirname
CONFIG GET dbfilename
~~~

Trong `INFO persistence`, tùy phiên bản có thể gặp:

| Trường | Ý nghĩa | Điều không được suy |
|---|---|---|
| `loading` | Redis đang nạp data | Không tự khẳng định load thất bại |
| `rdb_last_save_time` | Mốc save RDB cuối | Không chứng minh bản backup đọc được |
| `rdb_last_bgsave_status` | Kết quả BGSAVE gần nhất | Không chứng minh đĩa không còn lỗi |
| `rdb_bgsave_in_progress` | Save đang chạy | Không copy giữa lúc rewrite/snapshot tùy tiện |
| `aof_enabled` | AOF được bật | Không kết luận file AOF đã hoàn toàn hợp lệ |
| `aof_last_write_status` | Trạng thái ghi AOF được ghi nhận | Không bảo đảm fsync mọi write đã nhận |
| `aof_rewrite_in_progress` | AOF rewrite đang tiến hành | Không xóa file tạm/segment |
| `aof_last_bgrewrite_status` | Rewrite gần nhất thành công hay không | Cần xem log, disk và manifest |
| `aof_pending_bio_fsync` | Công việc fsync chờ xử lý (khi có) | Không tự là lỗi corrupt |

Các field có thể không tồn tại trong Redis cũ hoặc có ngữ nghĩa khác theo bản phân phối. Không viết dashboard giả định mọi version có cùng trường.

### 14.2. Nhóm lỗi qua log

Ví dụ minh họa, **không phải log lấy từ server thật**:

~~~text
[example] RDB checksum mismatch
[example] Unexpected EOF loading AOF
[example] Cannot open append only file
[example] Background saving error
[example] No space left on device
[example] Permission denied
~~~

Lưu lại nguyên văn message thật, pathname và offset nếu có. `Permission denied` liên quan quyền filesystem có thể giải quyết mà không sửa byte file. `No space left on device` có thể ngăn AOF/RDB ghi, chưa đủ chứng minh phần file đã ghi trước đó bị lỗi.

### 14.3. Lỗi storage thường bị nhầm là file corruption

| Nhóm | Cần xác minh | Tránh làm |
|---|---|---|
| Disk full | Free bytes, inode, quota | Xóa segment được manifest dùng |
| Read-only volume | Kernel/storage events | Ghi/sửa lặp vào volume lỗi |
| Permission | UID/GID, ACL filesystem | Cấp chmod 777 đại trà |
| Container mount | Đúng PersistentVolume/path | Khởi động Redis với empty dir rồi coi là mất file |
| I/O errors | Ổ đĩa, controller, filesystem health | Truncate data gốc để thử |
| Version mismatch | Redis build, module, RDB/AOF format | Dùng checker quá cũ để “sửa” format mới |

Nếu môi trường có Redis Cluster, ghi lại **node identity và hash slot** của dữ liệu bị ảnh hưởng; không trộn file từ những shard khác nhau.

### 14.4. Dữ liệu replication và file health là hai trục riêng

~~~text
File integrity:   valid / invalid / unknown
Replica lag:      low / high / unknown
Data role:        authoritative / cache / mixed
RPO:              acceptable / violated / unknown
~~~

Một replica healthy không chứng minh file của primary hợp lệ. Một file RDB hợp lệ không chứng minh replica đã nhận mọi write. Hai chiều này phải được quan sát độc lập.


## 15. Phòng ngừa qua backup, monitor và diễn tập

### 15.1. Chính sách backup cần bảo toàn file set nhất quán

Một quy trình backup trưởng thành nên trả lời được:

1. Những loại dữ liệu nào nằm trong Redis và có thể tái dựng hay không?
2. RPO/RTO được quy định cho cache, session, Streams và dữ liệu quan trọng như thế nào?
3. Đang dùng RDB, AOF hay cả hai; file nào được Redis load khi restart?
4. Cách snapshot đảm bảo **manifest và tất cả segment AOF được lấy cùng mốc**?
5. Backup có nằm **ngoài failure domain** của volume Redis live không?
6. Có mã hóa, giới hạn quyền, audit access và chính sách giữ bản cũ không?
7. Có hash/checksum cho file và danh sách tên file đã copy không?
8. Có metadata Redis version, module, ACL cần cho restore không?
9. Có tự động kiểm tra backup bằng Redis checker và restore test định kỳ không?
10. Có nghiệm thu key types, TTL và invariant nghiệp vụ sau restore không?

Một bản backup tạo bằng cách lần lượt copy các file trong `appendonlydir` **đúng lúc Redis đang rewrite** có thể lấy các tệp từ những mốc khác nhau. Không coi đó là backup nhất quán nếu chưa có cơ chế snapshot/coordination phù hợp.

### 15.2. Giám sát chủ động

| Nhóm giám sát | Ví dụ cảnh báo | Mục đích |
|---|---|---|
| RDB save | `rdb_last_bgsave_status != ok` | Phát hiện background save thất bại |
| AOF write | `aof_last_write_status != ok` | Phát hiện lỗi append |
| AOF rewrite | Rewrite thất bại/bị kẹt | Nhận diện tải/ổ đĩa |
| Storage | Free space/inode thấp, I/O errors | Phòng ngừa disk full/hỏng |
| Mount/permission | Remount read-only, volume khác thường | Tránh ghi sai path |
| Replication | Replica lag/disconnect | Ước lượng cửa sổ mất write |
| Backup | Last successful backup quá cũ | Bảo vệ RPO |
| Restore drill | Restore test không chạy hoặc FAIL | Tránh backup giả tạo |
| Business | Invariant mismatch hoặc event gap | Phát hiện mất/đảo trạng thái |
| Java clients | Timeout, retry storm | Tách lỗi client/server |

`INFO persistence` thường cung cấp các metric server nhưng không chứng minh backup đã được kiểm tra. Cần **health của backup và restore** như một lớp observability riêng.

### 15.3. Diễn tập với các lỗi có chủ ý trong lab

Để tránh phá hoại dữ liệu thật, tạo dataset nhỏ trong Redis test, rồi chụp bản sao. Có thể mô phỏng:

- RDB copy bị cắt ở phần đuôi và RDB hợp lệ.
- AOF copy mất vài byte cuối.
- AOF copy lỗi ở phần thân.
- Multipart AOF copy bị thiếu một segment.
- Manifest copy và segment lấy từ hai thời điểm khác nhau.
- Permission denied trên bản sao.
- Không đủ disk khi tạo backup test.
- Redis load OK nhưng invariant sai vì dữ liệu đã bị bỏ.

Mỗi thử nghiệm cần: kỳ vọng checker, log, dữ liệu còn/thiếu, thời gian phục hồi, và sự khác biệt giữa **file valid** với **business valid**. Không thử `--fix` trên file Redis đang phục vụ traffic.

### 15.4. Nâng cấp Redis cần kiểm tra cả định dạng persistence

Khi nâng cấp server, snapshot/AOF được tạo ở phiên bản mới có thể không còn được đọc bởi checker/server quá cũ. Phải ghi Redis version tương ứng với backup và kiểm tra khả năng restore theo chiều mong muốn.

Không mặc định “downgrade Redis binary rồi mở lại volume” là rollback an toàn. Trước thay đổi lớn, cần backup đã test, tài liệu compatibility và đường khôi phục dữ liệu tương ứng.

## 16. Phía Java: phân biệt kết nối lỗi và mất tính đúng dữ liệu

### 16.1. Client thấy lỗi gì?

Khi Redis không thể khởi động vì persistence, Java client có thể nhận connection refused hoặc timeout. Khi Redis đang tải file lớn, client có thể gặp trạng thái loading/timeout. Khi ứng dụng vô tình kết nối replica, có thể nhận lỗi đối với lệnh ghi.

**Không suy từ một Java exception rằng tệp RDB/AOF hỏng.** Cần bằng chứng server log và checker trên file copy.

Ở application nên có:

- Retry/backoff có giới hạn để không gây connection storm.
- Degradation mode cho cache có thể rebuild.
- Không tự retry non-idempotent write khi commit status chưa rõ.
- Circuit breaker/readiness theo dependency.
- Alert có correlation ID và không log secrets.
- Resync sau restore cho cache/state nếu Redis là replica của nguồn chính.

### 16.2. Những loại dữ liệu có thể bị ảnh hưởng sau restore

| Dữ liệu | Triệu chứng | Phục hồi thêm |
|---|---|---|
| String cache | Key mất, value cũ | Rebuild từ database và TTL policy |
| Hash profile | Một số field cũ/thiếu | Đồng bộ từ nguồn có thẩm quyền |
| Set membership | Thiếu thành viên mới | Reconcile user IDs |
| Sorted Set ranking | Score lùi mốc backup | Tái tính từ event/DB |
| Stream | Thiếu entry, pending state không như trước | Kiểm tra consumer group/checkpoint |
| Session | User bị logout hoặc session cũ | Xác minh session security |
| Lock/lease | Key còn/hết hạn khác kỳ vọng | Không mặc định lock sau restore còn đúng |
| Counter | Số đếm nhỏ hơn trước crash | Dedupe/replay event khi có nguồn |
| TTL | Giá trị `TTL` khác trước incident | Đảm bảo expiration đúng nghiệp vụ |

### 16.3. Ví dụ Java/Jedis smoke test chỉ đọc

Ví dụ dùng Redis restore test trên cổng lab `6389`, không phải production:

~~~java
import redis.clients.jedis.Jedis;

public final class RedisRestoreSmokeTest {
    public static void main(String[] args) {
        String key = "app:course:redis101:remaining";

        try (Jedis jedis = new Jedis("127.0.0.1", 6389)) {
            String type = jedis.type(key);
            if (!"string".equals(type)) {
                throw new IllegalStateException("Wrong key type: " + type);
            }

            String value = jedis.get(key);
            if (value == null) {
                throw new IllegalStateException("Key missing after restore");
            }

            long remaining = Long.parseLong(value);
            if (remaining < 0) {
                throw new IllegalStateException("Invalid remaining");
            }

            System.out.println("Basic restore invariant PASS");
        }
    }
}
~~~

Đây chỉ là một phép kiểm tra ví dụ. Bài test production cần lấy `capacity` từ nguồn thích hợp và xác minh `remaining + SCARD(participants) == capacity`, cùng các key Stream, TTL và transaction IDs. Không chạy một client Java có khả năng write vào Redis restore test nếu chưa được cách ly với môi trường nghiệp vụ.

### 16.4. Retry, idempotency và hệ thống ngoài Redis

Giả sử một `INCR` hoặc Lua script đã ghi vào Redis, sau đó crash trước fsync hay trước khi Java nhận reply. Sau restore, Redis có thể ở state cũ, trong khi database/email đã thực hiện side effect. Retry mù quáng có thể gây trùng.

Dùng `requestId`/`transactionId`, outbox/inbox, unique constraints hoặc durable event log ở **nguồn có thẩm quyền**, rồi đối soát. Một lời xác nhận từ `redis-check-aof` không thể thay thế exactly-once semantics của ứng dụng.

### 16.5. Hành vi ứng dụng khi restore làm lùi trạng thái

Khi phục hồi từ snapshot cũ:

1. Đặt service ở chế độ kiểm soát traffic trong lúc kiểm tra dữ liệu.
2. Phân loại key có thể rebuild và key cần reconciliation.
3. Chặn các quyết định giao dịch dựa trên counter/inventory chưa đối soát.
4. Nạp lại hoặc tái tạo dữ liệu theo nguồn có thẩm quyền.
5. Mở traffic dần dần với metrics/feature flags và rollback.
6. Ghi lại mốc snapshot và những API request cần thông báo/đối soát.

Không mặc định mọi key vừa load thành công đều an toàn cho read/write nghiệp vụ.


## 17. Tình huống thực tế và cách suy luận

### 17.1. Redis báo RDB checksum mismatch khi startup

**Hiện tượng:** service không khởi động, log nhắc tới RDB checksum hoặc định dạng dump.

**Không làm:** xóa `dump.rdb`, chạy Redis ghi đè file hoặc tắt `rdbchecksum` để vượt kiểm tra.

**Cách xử lý:**

1. Xác minh server version và đường dẫn RDB hiện đang load.
2. Kiểm tra disk/permissions và lưu đầy đủ log.
3. Lấy evidence copy offline và hash.
4. Dùng `redis-check-rdb` tương thích trên copy.
5. Thử backup RDB khác hoặc nguồn replica tốt ở môi trường cô lập.
6. Đối chiếu data/invariant rồi mới quyết định cutover.

**Bài học:** checksum hỏng là bằng chứng file có vấn đề hoặc không tương thích với checker, không phải một lời mời sửa byte thủ công. RDB checker chủ yếu phục vụ kiểm tra, không phải công cụ cứu tất cả dữ liệu.

### 17.2. Redis 6 AOF chỉ thiếu một phần lệnh ở cuối

**Hiện tượng:** AOF legacy được tạo từ instance crash đột ngột, checker báo đoạn cuối chưa hoàn chỉnh.

**Quy trình:** giữ bản gốc, làm working copy, kiểm tra `redis-check-aof` rồi cân nhắc `--fix` trên copy theo thẩm quyền. Sau đó nạp vào Redis test và đối soát write gần mốc crash.

**Rủi ro:** có thể mất những write chưa được fsync hoặc đoạn cuối bị truncate. Nếu dữ liệu tài chính/đơn hàng nằm trong những write đó, file hợp lệ sau sửa vẫn chưa đáp ứng RPO.

### 17.3. Redis 7+ thiếu một file incremental AOF

**Hiện tượng:** manifest nhắc một segment nhưng file không có trên volume.

**Không làm:** tự xóa dòng manifest, đổi tên segment còn lại hoặc lấy segment từ replica khác rồi chắp vá không kiểm chứng.

**Quy trình:** giữ nguyên manifest và file set, kiểm tra lịch backup/volume snapshot, tìm bản **multipart AOF nhất quán**, chọn restore test. Nếu backup bị copy giữa lúc rewrite, sửa cách chụp backup chứ không chỉ sửa một file.

### 17.4. Redis không thể ghi RDB vì disk full

**Hiện tượng:** `BGSAVE` báo fail, disk hết dung lượng, application có thể gặp lỗi write tùy `stop-writes-on-bgsave-error` và cấu hình.

**Không làm:** coi ngay `dump.rdb` là corrupt, xóa toàn bộ file AOF để giải phóng dung lượng hoặc disable cơ chế bảo vệ trước khi đánh giá.

**Quy trình:** xác minh disk/quota/mount, làm sạch không gian theo policy (không chạm file dữ liệu chưa rõ vai trò), xử lý root cause, sau đó kiểm tra khả năng save và restore.

**Bài học:** lỗi persistence *write* và lỗi persistence *load* là hai vấn đề khác nhau.

### 17.5. Backup RDB hợp lệ nhưng phục hồi thiếu đơn hàng

**Hiện tượng:** checker PASS, Redis test khởi động, nhưng một số đơn hàng tạo sau mốc snapshot không còn.

**Nguyên nhân:** snapshot RDB chỉ phản ánh một thời điểm, không chứa những write đến sau.

**Cách xử lý:** so sánh timeline, event log/database, xác định RPO thực tế, replay/đối soát theo request ID. Không gắn nhãn “file RDB hỏng” nếu snapshot hoạt động đúng cơ chế.

### 17.6. Replica mới được promote nhưng thiếu write gần nhất

**Hiện tượng:** primary cũ trả success, failover xảy ra, primary mới có dữ liệu cũ hơn.

**Nguyên nhân có thể:** replication bất đồng bộ và cửa sổ chưa đồng bộ khi failover.

**Cách xử lý:** phân tích replication lag, persistence của cả hai node, các request cần đối soát. Sửa AOF trên node mới không tự tạo những write chưa từng đến node đó.

### 17.7. Checker mới báo PASS nhưng Java client lỗi parse

**Hiện tượng:** RDB/AOF được load thành công; Java đọc String JSON và gặp dữ liệu không hợp schema.

**Khả năng:** code Java đã đổi schema, key thuộc version cũ hoặc restore về snapshot trước migration. File integrity và compatibility ứng dụng là hai tầng kiểm tra khác nhau.

**Cách xử lý:** kiểm tra schema version, migration/fallback và dữ liệu nguồn; không sửa Redis file bytes bằng tay.

### 17.8. Copy một file AOF đang rewrite

**Hiện tượng:** bản backup xuất hiện `base.rdb` và incremental file, nhưng manifest và các segment không khớp.

**Nguyên nhân:** copy từng file tại các mốc khác nhau trong khi rewrite.

**Cách xử lý:** thay chiến lược backup bằng snapshot/coordination nhất quán, giữ bộ file của cùng một thời điểm, kiểm tra restore. Không giả định file có modified time mới nhất là nguồn đầy đủ.

## 18. Bài thực hành và kịch bản kiểm chứng

**Nguyên tắc an toàn:** mọi bài có tác động dữ liệu phải chạy trong Redis lab/staging riêng. Không cố tạo tệp hỏng trên Redis production, không sửa file live và không chạy `--fix` trên bản evidence duy nhất.

### Bài 1 — Nhận diện chế độ persistence

Với Redis lab có quyền phù hợp:

~~~redis
INFO server
INFO persistence
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appendonly
CONFIG GET appendfilename
CONFIG GET appenddirname
LASTSAVE
~~~

**Yêu cầu:** xác định server đang dùng RDB, AOF hay cả hai. Giải thích vì sao presence của `dump.rdb` không tự chứng minh startup đang chọn nó khi `appendonly yes`.

### Bài 2 — Kiểm tra một RDB copy hợp lệ

Từ một backup RDB lab đã được tạo nhất quán, đặt bản sao ở thư mục điều tra và chạy:

~~~bash
redis-check-rdb /safe/redis-incident/evidence/dump.rdb
~~~

**Yêu cầu:** ghi version checker, output, file path và SHA-256. Vì sao PASS chưa chứng minh snapshot đủ mới theo RPO?

### Bài 3 — Mô phỏng RDB hỏng trên working copy

Tạo một working copy khác của RDB lab, rồi dùng công cụ chuyên biệt trong **môi trường test** để mô phỏng mất byte.

**Yêu cầu:** chạy `redis-check-rdb` và đối chiếu thông báo lỗi với bản hợp lệ. Không xóa hoặc thay đổi evidence copy. Giải thích vì sao không có một phép `redis-check-rdb --fix` chung có thể bảo đảm cứu mọi RDB.

### Bài 4 — Kiểm tra AOF bị cắt ở đuôi

Dùng một AOF **legacy/test** và làm bản copy bị cắt trong lab; không truncate file Redis live.

**Yêu cầu:** kiểm tra bằng `redis-check-aof`; nếu dùng `--fix` hãy chỉ sửa working copy theo cú pháp version tương ứng. Sau sửa, restore vào Redis test và báo những write bị thiếu.

### Bài 5 — So sánh lỗi đuôi với lỗi phần thân

Chuẩn bị hai working copy AOF: một mất byte ở cuối và một có đoạn lỗi ở giữa.

**Yêu cầu:** so sánh offset lỗi, lượng data có nguy cơ mất nếu cắt và khả năng restore từ backup. Giải thích vì sao không phải lỗi nào cũng phù hợp để truncate.

### Bài 6 — Multipart AOF manifest

Quan sát một bộ AOF từ Redis 7+ trong môi trường thử nghiệm:

~~~text
appendonlydir/
  appendonly.aof.manifest
  appendonly.aof.N.base.rdb
  appendonly.aof.N.incr.aof
~~~

**Yêu cầu:** lập bảng từng file và vai trò, xác minh bộ snapshot có đủ file manifest nhắc đến. Tại sao chỉ copy một incremental segment không tạo backup?

### Bài 7 — Khôi phục từ backup vào Redis cô lập

Chọn một backup đã check và nạp vào Redis test với phiên bản tương thích. Không cho ứng dụng production kết nối vào.

**Yêu cầu:** xác minh `INFO persistence`, `TYPE`, `GET`, `TTL`, `SCARD` và `XLEN` cho key lab; đối chiếu một invariant nghiệp vụ. Ghi RTO và nguồn dữ liệu dùng để khôi phục.

### Bài 8 — So sánh hai phương án phục hồi

Một dự án có:

~~~text
RDB backup: 10:00
AOF latest: 10:05, nhưng hỏng cuối
Replica:    last confirmed offset không rõ
Crash:      10:06
RPO:        2 phút
~~~

**Yêu cầu:** lập danh sách kiểm tra trước khi chọn RDB/AOF fix/replica. Không suy từ timestamp AOF rằng mọi write tới 10:05 đều bền vững; cần chứng cứ offset, checker, replica lag và đối soát.

### Bài 9 — Lỗi quyền vs file hỏng

Trên một thư mục test, mô phỏng Redis service account không thể đọc file; ghi message tương ứng.

**Yêu cầu:** giải thích vì sao `Permission denied` chưa phải corruption và cách xử lý theo quyền tối thiểu. Không tự cấp quyền world-readable cho bản backup có dữ liệu nhạy cảm.

### Bài 10 — Mô hình DR cho Redis Streams

Redis chứa `app:stream:course-events` và consumer group xử lý phát chứng chỉ. Sau restore từ snapshot cũ, có thể thiếu entry hoặc thay đổi pending/consumer progress.

**Yêu cầu:** lập quy trình đối soát nguồn hoàn thành khóa học và chứng chỉ đã phát, dùng idempotency ID và kiểm tra consumer group. Vì sao `XLEN` bằng một số kỳ vọng vẫn chưa đủ chứng minh đúng mọi event?

### Bài 11 — Viết runbook có rollback

Viết runbook ứng cứu từ lúc Redis không startup đến khi cutover:

~~~text
Detect → Preserve → Classify → Copy → Check
       → Choose backup/replica/fix copy
       → Isolated restore → Reconcile → Approve
       → Cutover → Monitor → Postmortem
~~~

**Yêu cầu:** chỉ rõ điểm cần người có thẩm quyền phê duyệt, file nào không được sửa, tiêu chí dừng khi invariant FAIL và cách phục hồi phương án cũ.

### Bài 12 — Thiết kế giám sát chủ động

Định nghĩa alert cho: BGSAVE lỗi, AOF write error, backup quá cũ, disk/inode thấp, replication lag, restore drill FAIL và Java retry storm.

**Yêu cầu:** phân biệt alert về **khả năng ghi persistence**, **độ lành file**, **khả năng phục hồi** và **tính đúng nghiệp vụ**.

## 19. Câu hỏi tự kiểm tra

1. Redis RDB và AOF khác nhau thế nào về nội dung, thời điểm và cách khôi phục?
2. Vì sao không thể khẳng định file hỏng chỉ từ lỗi Redis không khởi động?
3. Redis báo `Permission denied` nên kiểm tra gì trước khi dùng fixer?
4. `INFO persistence` và `LASTSAVE` cung cấp bằng chứng nào, chưa cung cấp bằng chứng nào?
5. Vì sao một Redis có cả RDB và AOF có thể vẫn không khởi động được khi AOF bị hỏng?
6. `redis-check-rdb` dùng để làm gì? Có tự sửa mọi RDB bị corrupt không?
7. Một RDB checksum hợp lệ có chứng minh dữ liệu business đúng không?
8. Vì sao công cụ kiểm tra phải tương thích với version/format của file?
9. `redis-check-aof` khác `redis-check-aof --fix` ra sao?
10. Khi dùng `--fix` trên AOF hỏng, những thao tác nào có thể bị mất?
11. Vì sao phải tách evidence copy và working copy?
12. Vì sao không được chạy fixer trên AOF Redis đang append/rewrite?
13. Lỗi AOF phần đuôi khác lỗi giữa file như thế nào?
14. `aof-load-truncated` có thể tác động tới startup và mất write ra sao?
15. Multipart AOF của Redis 7+ có manifest để làm gì?
16. Vì sao không thể chỉ copy file `incr.aof` mới nhất làm backup?
17. Nếu manifest thiếu một segment, có nên xóa dòng đó bằng editor không?
18. Vì sao cần snapshot nhất quán khi Redis đang AOF rewrite?
19. RDB base file trong multipart AOF khác gì incremental AOF?
20. Replica có thay thế backup có lịch sử và tách failure domain được không?
21. Vì sao file có SHA-256 khớp baseline vẫn có thể sai nghiệp vụ?
22. Một RDB backup thành công nhưng quá cũ ảnh hưởng RPO như thế nào?
23. Một Redis test khởi động được đã đủ cho phép cutover chưa?
24. Invariant `remaining + participants = capacity` giúp phát hiện loại lỗi nào?
25. Khi Redis chỉ là cache, cần kiểm tra gì trước khi rebuild toàn bộ dữ liệu?
26. Redis Streams/consumer groups cần được đối soát ra sao sau restore?
27. Tại sao Java client timeout không chứng minh AOF bị corrupt?
28. Một primary đã ACK write nhưng failover xảy ra, vì sao replica có thể thiếu write đó?
29. Những thay đổi nào cần thực hiện sau sự cố disk full để không tái diễn?
30. Vì sao cần restore drill định kỳ thay vì chỉ giám sát backup file có tồn tại?

## 20. Tổng kết và checklist trước khi phục hồi

| Câu hỏi | Điều kiện cần trước quyết định |
|---|---|
| Có xác định đúng node/volume/file đang được dùng? | Log, config, metadata khớp |
| Đã phân biệt lỗi đọc file với permission/disk/version? | Evidence được thu đầy đủ |
| Có bản sao không bị sửa? | Evidence copy + SHA-256 + manifest/segments |
| Đã dùng checker đúng format? | redis-check-rdb hoặc redis-check-aof theo version |
| Có cần dùng `--fix`? | Chỉ sau phê duyệt, trên working copy, hiểu nguy cơ mất write |
| Multipart AOF có đầy đủ không? | Manifest và các segment cùng snapshot |
| Backup/replica có tốt hơn bản sửa không? | Đã đánh giá RPO và tính đúng |
| Restore test có khởi động được không? | Redis cô lập, log và INFO được lưu |
| Key/TTL/Streams có đúng không? | Smoke test và đối soát |
| Business invariants có đạt? | Có nguồn dữ liệu độc lập để kiểm tra |
| RPO/RTO có đạt? | Có timeline và số liệu thực tế |
| Có rollback không? | Không overwrite evidence, giữ đường quay lui |
| Nguyên nhân gốc đã được xử lý? | Storage, backup, config hoặc bug đã có owner |
| Có theo dõi sau cutover? | Persistence, clients, latency, data correctness |

**Ghi nhớ:** phát hiện tệp hỏng trong Redis đòi hỏi phân biệt **RDB, AOF, multipart AOF, lỗi filesystem và cấu hình**. `redis-check-rdb`/`redis-check-aof` giúp kiểm tra định dạng; `redis-check-aof --fix` có thể làm **mất write** và chỉ nên thử trên bản sao có kiểm soát. Với Redis 7+, manifest và các segment AOF phải là một bộ nhất quán. Không thay thế nguyên tắc **bảo toàn chứng cứ → kiểm tra đúng version → chọn nguồn khôi phục → restore cô lập → đối soát dữ liệu → phê duyệt cutover** bằng một lệnh sửa file. Checker báo PASS không đồng nghĩa dữ liệu đã đủ và đúng theo nghiệp vụ, RPO hoặc SLA.
