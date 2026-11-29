# Tính nhất quán của bản sao và quy trình sao chép an toàn trong Redis

## 1. Mục tiêu và tình huống đặt ra

Giả sử dịch vụ đặt hàng dùng Redis để lưu `order:{id}:state` (Hash), `inventory:{sku}` (String), hàng đợi xử lý bằng Stream và các khóa cache có TTL. Đội vận hành muốn sao lưu trước khi nâng cấp Redis. Một lệnh `cp` chạy thành công chưa đủ chứng minh rằng dữ liệu có thể khôi phục: tệp có thể được chép giữa lúc AOF rewrite, một shard có thể được chụp muộn hơn shard khác, hoặc bản sao có thể chỉ chứa dữ liệu cũ hơn thời điểm hệ thống xác nhận giao dịch.

Sau bài này, người học có thể:

- Phân biệt **bản sao tệp hợp lệ**, **trạng thái Redis nhất quán tại một thời điểm**, và **trạng thái nghiệp vụ nhất quán giữa nhiều node hoặc hệ thống**.
- Giải thích cơ chế tạo RDB, AOF và lý do cách sao chép an toàn khác nhau.
- Thực hiện quy trình sao lưu RDB, AOF nhiều phần hoặc cơ chế `BACKUP` trên phiên bản hỗ trợ; có kiểm tra, đóng gói, chuyển đi và phục hồi thử.
- Đánh giá giới hạn của replication, TTL, Redis Cluster, RPO/RTO và thiết kế kiểm chứng sau khôi phục.
- Lập một runbook có điều kiện thành công, điều kiện dừng và trách nhiệm rõ ràng để dùng trước khi nâng cấp hay khi xử lý sự cố.

**Phạm vi:** Redis Open Source vận hành trên máy chủ hoặc container do đội kỹ thuật quản lý. Với Redis Cloud/Redis Software hoặc dịch vụ Redis được quản lý, ưu tiên API và chính sách backup/restore chính thức của nhà cung cấp. Đường dẫn, cổng và tên instance trong các ví dụ là minh họa; cần thay bằng cấu hình được xác nhận trên môi trường thực tế.

## 2. “Nhất quán” cần được hiểu ở ba lớp

| Lớp | Câu hỏi cần trả lời | Ví dụ vi phạm |
| --- | --- | --- |
| **Nhất quán hiện vật** (*artifact consistency*) | Có đủ tệp, đúng phiên bản, đọc được bằng Redis và chưa bị hỏng khi lưu/chuyển không? | Chỉ sao chép `*.base.rdb` nhưng bỏ quên tệp incremental AOF và manifest; tệp bị cắt giữa chừng. |
| **Nhất quán trạng thái một instance** (*point-in-time consistency*) | Các key, cấu trúc dữ liệu, TTL có biểu diễn trạng thái hợp lệ của cùng một instance ở mốc xác định không? | Chép nhiều file thay đổi trong khi rewrite mà không có bộ manifest tương ứng. |
| **Nhất quán nghiệp vụ và nhiều node** | Bản sao của tất cả shard, database và hệ thống phụ thuộc có cùng ranh giới nghiệp vụ không? | Redis shard A được backup lúc 10:00, shard B lúc 10:03; giao dịch chuyển số dư qua hai shard xuất hiện ở một bên. |

Một RDB hợp lệ có thể là ảnh chụp nhất quán của **một Redis process** nhưng vẫn chưa đủ mới theo mục tiêu RPO. Một bộ AOF hợp lệ có thể phục hồi tới một tiền tố lịch sử ghi, song không bảo đảm đã bao gồm mọi phản hồi `OK` trước sự cố. Một bộ backup của Redis Cluster có thể gồm nhiều hiện vật hợp lệ nhưng **không tự động** trở thành ảnh chụp nguyên tử toàn cluster.

Cần phân biệt thêm:

- **Atomicity của lệnh:** Một lệnh Redis được thực thi nguyên tử trên instance. `MULTI`/`EXEC` cho phép nhóm thao tác trên instance được thực thi liền nhau; các lần ghi tách biệt vẫn có thể tạo trạng thái trung gian mà snapshot hợp lệ ghi nhận.
- **Durability:** `OK` trả về cho client, dữ liệu đã tới replica và dữ liệu đã `fsync` xuống lưu trữ là các mức cam kết khác nhau.
- **RPO** (*Recovery Point Objective*): lượng dữ liệu tối đa doanh nghiệp chấp nhận mất tính theo thời gian. **RTO** (*Recovery Time Objective*): thời gian tối đa chấp nhận để phục hồi dịch vụ.
- **Restoreability:** kiểm tra hash hoặc kích thước chỉ xác nhận tính toàn vẹn tệp theo nghĩa truyền tải; chỉ có nạp lại và kiểm chứng logic mới chứng minh bộ backup hữu dụng.

Ví dụ RDB tạo xong lúc 09:00 và được đẩy lên kho lúc 09:05. Sự cố lúc 09:14 có thể khiến các thay đổi sau mốc snapshot mất đi; mốc chuyển lên kho không biến nó thành ảnh chụp dữ liệu lúc 09:05. Với cache có thể tái tạo, RPO vài chục phút có thể chấp nhận được; với số dư, khóa định danh hoặc đơn hàng không có nguồn khôi phục khác, cần chính sách bền vững hơn và thường phải giữ *system of record* ở cơ sở dữ liệu giao dịch.

## 3. Cơ chế RDB và AOF quyết định cách sao chép

### 3.1. RDB: một ảnh chụp đã hoàn tất là bất biến

`BGSAVE` tạo tiến trình con để ghi trạng thái dữ liệu vào một tệp RDB tạm, dựa vào cơ chế copy-on-write khi tiến trình chính tiếp tục xử lý truy vấn. Redis thay tệp RDB đích bằng phép đổi tên nguyên tử **sau khi** tiến trình con hoàn tất. Bởi vậy, khi sao chép `dump.rdb` trong lúc Redis đang phục vụ, ta nhận được một tệp RDB hoàn chỉnh của **lần chụp trước hoặc lần chụp mới**, thay vì các khối bị trộn giữa hai lần ghi. Đây là bảo đảm quan trọng về tệp, không phải bảo đảm bản sao nhất định thuộc lượt `BGSAVE` vừa yêu cầu.

Thời điểm logic của ảnh chụp tương ứng với trạng thái mà tiến trình con nhìn thấy khi fork; các lệnh ghi sau ranh giới đó không có trong RDB, dù chúng đã trả `OK`. Nếu muốn gắn backup với một lượt tạo snapshot xác định, cần điều phối các job sao lưu, xác nhận thời điểm `LASTSAVE`/`rdb_last_save_time` đã tiến lên, kiểm soát việc `BGSAVE` trùng lặp và ghi metadata của lượt chụp.

### 3.2. AOF: lịch sử ghi phải tương thích với manifest

AOF ghi lại các thao tác thay đổi dữ liệu để Redis phát lại lúc khởi động. Tùy `appendfsync`, thay đổi có thể còn nằm trong bộ đệm hệ điều hành tại thời điểm máy gặp sự cố. `appendfsync everysec` thường giới hạn mất dữ liệu khoảng một giây trong tình huống thông thường nhưng không là bảo đảm tuyệt đối cho mọi loại lỗi thiết bị hay lưu trữ.

Từ **Redis 7.0**, AOF dùng dạng **multi-part AOF** (MP-AOF): một tệp *base* (có thể ở định dạng RDB), một hoặc nhiều tệp *incremental*, và một **manifest** xác định những tệp thuộc bộ hiện hành. Chúng thường nằm trong thư mục được cấu hình bằng `appenddirname`, dưới `dir`. Trong `BGREWRITEAOF`, Redis tạo base mới, mở incremental mới và sau cùng hoán đổi manifest. Do đó, việc chép tùy ý từng tệp qua thời điểm rewrite có thể tạo một bộ **không thể khôi phục**.

Với Redis trước 7.0, AOF thường là một tệp đơn. Sao chép khi Redis tiếp tục append có thể để lại một lệnh chưa đầy đủ ở cuối bản chép; tùy phiên bản và `aof-load-truncated`, Redis có thể bỏ đoạn cuối hoặc không khởi động. Không được coi việc công cụ có thể cắt phần lỗi là bảo đảm không mất dữ liệu.

| Thuộc tính | RDB | AOF nhiều phần (Redis 7+) |
| --- | --- | --- |
| Đơn vị phục hồi | Một tệp `.rdb` hoàn chỉnh | **Cả bộ** base, incremental liên quan và manifest |
| Ranh giới dữ liệu | Mốc fork tạo snapshot | Chuỗi thay đổi được thể hiện bởi bộ AOF đã chép |
| Sao chép khi đang chạy | An toàn đối với tệp RDB đã công bố | Phải ngăn rewrite giao cắt quá trình chép, hoặc dùng tính năng backup nhất quán theo phiên bản |
| Rủi ro chính | Snapshot cũ; `BGSAVE` thất bại; TTL hết hạn | Thiếu tệp; manifest lệch; incremental cuối chưa trọn; rewrite đồng thời |
| Cách xác minh | `redis-check-rdb`, thử restore | Kiểm tra bộ tệp và thử nạp AOF trên Redis tương thích |

Nếu bật đồng thời RDB và AOF, Redis thường ưu tiên **AOF** khi khởi động vì dữ liệu thường mới hơn. Chỉ đặt `dump.rdb` vào thư mục của instance còn bật AOF không bảo đảm Redis sẽ nạp nội dung RDB mong muốn.

## 4. Quy trình chung trước khi sao chép

Một lượt backup có kiểm soát nên đi theo trình tự sau:

```mermaid
flowchart TD
    A[Chọn instance, RPO/RTO và mã backup] --> B[Kiểm tra role, phiên bản, cấu hình, dung lượng]
    B --> C{Loại backup}
    C -->|RDB| D[BGSAVE và xác nhận hoàn tất]
    C -->|AOF 7+| E[Ngăn rewrite, xác nhận không rewrite]
    C -->|BACKUP 8.10+| F[BACKUP START rồi SEAL]
    D --> G[Sao chép bộ hiện vật]
    E --> G
    F --> G
    G --> H[Khôi phục cấu hình tạm, giải phóng backup đã seal]
    H --> I[Checksum, metadata, mã hóa, chuyển kho khác]
    I --> J[Restore thử trong môi trường cách ly]
    J --> K{Kiểm chứng đủ yêu cầu?}
    K -->|Có| L[Đánh dấu backup dùng được, cập nhật RPO thực tế]
    K -->|Không| M[Giữ chứng cứ, cảnh báo và tạo bản sao mới]
```

**Bước chuẩn bị:**

1. Xác định bản sao thuộc môi trường nào, Redis phiên bản nào, một instance hay Cluster, primary hay replica, và quyền truy cập dữ liệu. Đối với Cluster, phải liệt kê **mọi primary đang sở hữu hash slot**, không lấy một RDB duy nhất làm đại diện toàn cluster.
2. Xác định loại bền vững đang bật: `appendonly`, `save`, `appenddirname`, `dbfilename`, `dir`, cùng quyền đọc thực tế trên ổ đĩa. Không tự suy đoán đường dẫn từ lệnh ví dụ.
3. Ghi mốc UTC, mã backup, số phiên bản Redis, topology và các trường liên quan trong `INFO persistence`, `INFO replication`, `INFO server`; phân biệt dữ liệu thời điểm khảo sát với dữ liệu thời điểm snapshot.
4. Kiểm tra dung lượng đĩa, inode, bộ nhớ cho copy-on-write khi fork, I/O, dung lượng kho nhận và khả năng đọc lại hiện vật. Tránh xếp nhiều lượt fork lớn trên cùng máy hoặc toàn bộ các node cùng lúc.
5. Dùng nơi tạm riêng và quyền hạn tối thiểu, đặt tên hiện vật duy nhất, chuyển đi bằng kênh bảo mật; mã hóa và kiểm soát người được giải mã. Không ghi mật khẩu Redis hoặc nội dung khóa nhạy cảm vào metadata hay log.

Các lệnh khảo sát mẫu (đã cấu hình xác thực qua cơ chế bảo mật phù hợp, không chèn mật khẩu trực tiếp vào command line):

```bash
redis-cli -h 127.0.0.1 -p 6379 INFO server
redis-cli -h 127.0.0.1 -p 6379 INFO replication
redis-cli -h 127.0.0.1 -p 6379 INFO persistence
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET dir dbfilename appendonly appenddirname appendfilename
redis-cli -h 127.0.0.1 -p 6379 LASTSAVE
```

Lưu ý: `CONFIG GET` có thể bị chặn bởi ACL hoặc dịch vụ Redis quản lý; khi đó lấy đường dẫn từ cấu hình triển khai được quản lý tập trung. `LASTSAVE` chỉ phản ánh lần lưu RDB thành công; nó không xác nhận việc bản backup đã được chuyển đến kho hoặc thử restore.

## 5. Runbook A — Sao chép RDB khi Redis đang chạy

Quy trình này phù hợp để tạo điểm phục hồi có thể kiểm soát trước khi nâng cấp, hoặc trích xuất một bản RDB độc lập từ hệ thống đang chạy.

**A1. Ghi mốc và yêu cầu snapshot.** Lưu giá trị `LASTSAVE` ban đầu; chạy `BGSAVE` khi được phép. Không dùng `SAVE` (chặn luồng xử lý chính) trên instance production chỉ để thực hiện tác vụ backup thường kỳ.

```bash
# Các lệnh bên dưới chạy trên instance ví dụ 127.0.0.1:6379.
redis-cli -p 6379 LASTSAVE
redis-cli -p 6379 BGSAVE
redis-cli -p 6379 INFO persistence
```

**A2. Chờ và đánh giá kết quả.** Kiểm tra `rdb_bgsave_in_progress:0`, `rdb_last_bgsave_status:ok`, `rdb_last_save_time` (hoặc `LASTSAVE`) đã phản ánh lượt snapshot mong muốn. Nếu chưa có lần hoàn tất mới hoặc gặp lỗi fork/disk, dừng và xử lý lỗi; **không** đánh dấu lượt backup mới thành công dựa vào tệp `dump.rdb` cũ. Việc gọi `BGSAVE` có thể bị từ chối khi một tác vụ nền tương ứng đang chạy; cần điều phối hoặc chờ theo trạng thái thực tế.

**A3. Chép tệp đã công bố.** Ví dụ bên dưới giả sử đã xác nhận Redis lưu tại `/var/lib/redis/dump.rdb` và có thư mục backup riêng. Chọn mã backup ở dạng UTC, đảm bảo đích chưa tồn tại, và kiểm tra tệp sau chép.

```bash
# Ví dụ trên Linux; điều chỉnh đường dẫn và quyền truy cập thực tế.
mkdir -p /backup/staging
cp -- /var/lib/redis/dump.rdb \
  /backup/staging/orders-20261129T034000Z.rdb

redis-check-rdb /backup/staging/orders-20261129T034000Z.rdb
sha256sum /backup/staging/orders-20261129T034000Z.rdb \
  > /backup/staging/orders-20261129T034000Z.rdb.sha256
```

Redis công bố RDB bằng đổi tên nguyên tử, nên nếu một `BGSAVE` khác xuất hiện đúng lúc `cp`, bản chép vẫn phải là tệp RDB hoàn chỉnh. Tuy nhiên, tên đường dẫn đang trỏ tới **generation nào** cần được xác minh riêng. Trong hệ thống yêu cầu truy xuất chính xác mốc chụp, điều phối một job RDB tại mỗi instance, kiểm tra timestamp/metadata của hiện vật hoặc tạo hard link trên cùng filesystem để giữ một generation ổn định trước khi chuyển đi. Hard link chỉ là công cụ quản lý inode; cần kiểm tra hỗ trợ của filesystem và quyền truy cập.

**A4. Chuyển đến kho backup và kiểm tra lại.** Đưa cả RDB, checksum và metadata lên vùng lưu trữ độc lập (tốt nhất khác máy/miền lỗi). Tính checksum của **bản đã nhận** rồi so sánh với giá trị từ bản staging; kiểm soát thời hạn lưu, bản không thể bị sửa hoặc xóa ngoài ý muốn và chính sách mã hóa. Chỉ báo thành công khi kho xác nhận đã lưu đủ hiện vật và kiểm thử restore theo lịch đạt yêu cầu.

Một lựa chọn khi không đọc trực tiếp tệp trên host là `redis-cli --rdb /path/backup.rdb` để lấy RDB qua kết nối Redis, nếu phiên bản/triển khai hỗ trợ và tài khoản được phép. Đây là hoạt động nặng về kết nối, bộ nhớ và I/O; phải kiểm tra trạng thái và thử nạp tệp xuất ra, không coi một lần truyền thành công là đủ.

## 6. Runbook B — Sao chép multi-part AOF (Redis 7.x trở lên)

Đơn vị cần sao chép là **toàn bộ tập tin đang được manifest tham chiếu**, không phải chỉ file có đuôi `.aof`. Tài liệu vận hành Redis hướng dẫn tạm ngăn rewrite tự động, kiểm tra rewrite đã dừng, sao chép thư mục `appenddirname`, rồi phục hồi cấu hình. Phải bảo đảm **không ai chạy `BGREWRITEAOF` thủ công** trong cửa sổ này.

**B1. Ghi cấu hình trước khi đổi.** Lưu nguyên giá trị `auto-aof-rewrite-percentage` (ví dụ 100, nhưng không mặc định coi nó là 100). Bảo đảm chỉ một bộ điều phối backup sở hữu thao tác này; nếu ứng dụng hay công cụ quản lý cấu hình có thể can thiệp đồng thời thì cần phối hợp khóa/lịch bảo trì.

```bash
redis-cli -p 6379 CONFIG GET auto-aof-rewrite-percentage
redis-cli -p 6379 INFO persistence
```

**B2. Tạm ngăn rewrite và xác nhận đã ngừng.**

```bash
redis-cli -p 6379 CONFIG SET auto-aof-rewrite-percentage 0
redis-cli -p 6379 INFO persistence
# Chỉ tiếp tục khi aof_rewrite_in_progress:0,
# không còn rewrite được lên lịch và không có tác nhân kích hoạt thủ công.
```

**B3. Chép nguyên thư mục AOF.** Giả sử `dir=/var/lib/redis` và `appenddirname=appendonlydir` đã được xác nhận; giữ nguyên tên các tệp bên trong khi đóng gói.

```bash
mkdir -p /backup/staging
tar -C /var/lib/redis -cf \
  /backup/staging/orders-aof-20261129T034000Z.tar \
  appendonlydir

tar -tf /backup/staging/orders-aof-20261129T034000Z.tar
sha256sum /backup/staging/orders-aof-20261129T034000Z.tar \
  > /backup/staging/orders-aof-20261129T034000Z.tar.sha256
```

**B4. Phục hồi ngay tham số đã lưu**, kể cả nếu bước đóng gói lỗi. Trong script thực tế, nên dùng `trap`/`finally` để đưa cấu hình trở lại và phát cảnh báo nếu phục hồi thất bại. Ví dụ nếu **giá trị được ghi trước đó thực sự là `100`**:

```bash
redis-cli -p 6379 CONFIG SET auto-aof-rewrite-percentage 100
redis-cli -p 6379 CONFIG GET auto-aof-rewrite-percentage
```

`CONFIG SET` thường là thay đổi runtime. Nếu có khả năng Redis khởi động lại giữa cửa sổ backup, quy trình cần quản lý cả cấu hình được lưu bền vững và hoàn nguyên sau đó; `CONFIG REWRITE` có thể thích hợp tùy cách quản lý `redis.conf`. Đừng dùng `CONFIG REWRITE` tùy tiện khi file cấu hình thuộc hệ thống quản lý triển khai tự động.

**B5. Chuyển, kiểm tra và phục hồi thử.** Sau khi giải nén trên máy kiểm thử, phải thấy manifest và mọi tệp được manifest dẫn chiếu, không có tên bị đổi hay thiếu file. Nạp bằng Redis phiên bản tương thích trong môi trường độc lập, kiểm tra log khởi động để phát hiện AOF bị cắt hoặc không hợp lệ. Không chạy `redis-check-aof --fix` trực tiếp trên hiện vật gốc: cách sửa tự động có thể bỏ toàn bộ phần dữ liệu sau vị trí lỗi.

Việc ghi incremental AOF vẫn có thể tiếp diễn trong thời gian đóng gói. Quy trình an toàn khi không có rewrite giúp tránh lệch thành phần do hoán đổi manifest; **nó không tạo ranh giới commit đồng thời cho các hệ thống khác**. Nếu yêu cầu điểm phục hồi có ranh giới rõ ràng, dùng tính năng backup nhất quán của phiên bản Redis phù hợp, snapshot storage được phối hợp đúng cách hoặc tạm ngừng ghi có kiểm soát ở tầng ứng dụng, rồi kiểm tra restore.

## 7. Runbook C — BACKUP trực tuyến ở phiên bản hỗ trợ

Từ **Redis 8.10.0**, họ lệnh `BACKUP` hỗ trợ tạo hiện vật có thể phục hồi mà không phải tự chặn AOF rewrite. Tính năng này **không có** ở Redis 6, 7 và các bản 8.x trước 8.10; cần xác nhận phiên bản thực tế (`INFO server`) và quyền quản trị trước khi dùng.

Trên **mỗi instance được sao lưu**, quy trình cơ bản là:

```text
BACKUP START      # bắt đầu tạo BASE, tiếp tục ghi thay đổi vào INCR
BACKUP STATUS     # theo dõi tiến trình và trạng thái
BACKUP LIST       # lấy danh sách đường dẫn hiện vật được giữ
BACKUP SEAL       # đóng ranh giới ghi của bộ backup
BACKUP LIST       # lấy danh sách đầy đủ BASE + INCR + manifest
<sao chép toàn bộ các tệp đã seal, xác minh bản nhận>
BACKUP CLEANUP    # giải phóng hiện vật sau khi sao chép xong
```

Chỉ thực hiện `SEAL` khi quá trình ở trạng thái cho phép. `BACKUP ABORT` dùng để hủy lượt chưa seal nếu gặp lỗi; `CLEANUP` phải được tổ chức sao cho không xóa hiện vật trước khi kho backup đã nhận và xác minh. Khi tạo backup toàn cluster, có thể dàn trải thời điểm `START` để giảm tải fork; **mỗi node vẫn có ranh giới SEAL riêng**, không suy diễn thành một transaction snapshot nguyên tử toàn cluster.

Redis lưu bộ backup này trong `backupdirname`. Tài liệu Redis 8.10+ mô tả cách phục hồi bằng cấu hình khởi động `preload-file` trỏ đến manifest, chẳng hạn:

```conf
# Ví dụ chỉ dành cho Redis hỗ trợ preload-file và dữ liệu thử nghiệm đã cách ly
preload-file aof:/tmp/restore-backup/appendonly.aof.manifest
```

`preload-file` được xử lý khi server khởi động, không phải lệnh gửi tới instance đang chạy. Khi dùng, server nạp bộ hiện vật được chỉ định thay cho tệp persistence mặc định; cần kiểm thử trên instance tách biệt với production, có đầy đủ file được manifest tham chiếu và quyền truy cập thư mục. Nếu phiên bản không hỗ trợ tính năng này, dùng đường phục hồi RDB/AOF phù hợp với phiên bản đó.

## 8. Replication, Sentinel và Redis Cluster: bản sao dữ liệu chưa phải backup

### Replica có thể có độ trễ và có thể bị ghi đè

Redis replication mặc định là **bất đồng bộ**. Primary có thể xác nhận lệnh ghi trước khi replica nhận được thay đổi đó. Nếu backup một replica, ảnh chụp có thể phản ánh trạng thái **cũ hơn** primary. `INFO replication` cung cấp `master_link_status`, offset, độ trễ và trạng thái link để nhận diện replica bị tụt hậu; không dùng các giá trị này làm bằng chứng rằng toàn bộ giao dịch nghiệp vụ đã được lưu bền vững.

`WAIT` có thể yêu cầu một số replica xác nhận đã xử lý các thao tác ghi trước đó trên kết nối client, giúp giảm xác suất mất dữ liệu, nhưng **không** biến Redis thành hệ thống nhất quán mạnh hay đảm bảo các bản sao đã `fsync`. Cấu hình `min-replicas-to-write`/`min-replicas-max-lag` có thể hạn chế cửa sổ mất dữ liệu nhưng cũng không thay thế backup. Dù có Sentinel/Cluster tự chuyển primary, dữ liệu đã được xác nhận vẫn có thể mất trong một số chuỗi lỗi.

**Tình huống nguy hiểm:** primary không bật persistence, tự động khởi động lại với dataset rỗng rồi replica đồng bộ từ primary đó. Dữ liệu trên replica có thể bị xóa theo. Do vậy, replica hoạt động tốt không phải là bản phục hồi lịch sử độc lập; cần giữ backup ở nơi tách biệt và kiểm thử được.

### Nhiều shard không có snapshot toàn cục mặc định

Redis Cluster phân phối 16.384 hash slot cho các primary khác nhau. Nếu lấy snapshot từng primary khi vẫn có ghi, mỗi primary có một điểm thời gian riêng. Một thao tác nghiệp vụ gồm các thay đổi ở nhiều slot hoặc liên quan tới database bên ngoài có thể bị chụp lệch.

| Trường hợp | Mức bảo đảm có thể đạt | Hướng xử lý |
| --- | --- | --- |
| Dữ liệu chỉ nằm trong **một key** hoặc các key được cập nhật nguyên tử trên cùng instance | Snapshot của instance biểu diễn một trạng thái hợp lệ | Dùng thao tác nguyên tử, Lua hoặc `MULTI`/`EXEC` phù hợp; kiểm tra trong restore |
| Nhiều key thuộc **cùng hash slot** trong Cluster | Có thể điều phối thao tác nhiều key trong giới hạn Redis Cluster hỗ trợ | Thiết kế hash tag, tránh split các dữ liệu phải đi cùng nhau; kiểm tra semantics ứng dụng |
| Nhiều primary hoặc Redis + cơ sở dữ liệu ngoài | Không có snapshot nguyên tử liên hệ giữa các hệ thống từ lệnh backup Redis đơn lẻ | Dùng cửa sổ tạm dừng ghi, mốc sự kiện nghiệp vụ, journal/replay hoặc orchestration hỗ trợ nhất quán ứng dụng |
| Backup ở replica | Nhẹ tải primary nhưng có thể bị lag | Đặt ngưỡng lag, ghi nhận offset, xử lý failover và xác minh trạng thái trước sao lưu |

Với một lần nâng cấp lớn, lựa chọn chặt chẽ là đưa ứng dụng về trạng thái *quiescent* (ngừng nhận ghi mới, hoàn tất những xử lý đang dở, xác nhận hàng đợi/worker đã đạt barrier), lấy bản backup trên toàn bộ primary theo topology đã khóa, rồi mới mở ghi lại. Nếu không thể dừng ghi, phải định nghĩa rõ cách tái phát sự kiện hoặc reconcile sau restore; lịch chụp gần nhau đơn thuần không chứng minh nhất quán toàn cục. Khi Cluster đang resharding hay failover, cần thu thập topology ở đầu và cuối đợt backup; nếu hash slot đã đổi chủ trong lúc chụp thì phải đánh giá lại phạm vi bộ hiện vật.

## 9. TTL và các cấu trúc dữ liệu: kiểm tra những gì sau restore?

Redis lưu thời điểm hết hạn của key. Một key có TTL còn 20 giây khi snapshot được tạo có thể **đã hết hạn** trước khi người vận hành phục hồi vào ngày hôm sau. Đếm key trên instance gốc ngay trước backup rồi yêu cầu số lượng bằng hệt trên instance phục hồi thường là bài kiểm tra sai đối với hệ thống nhiều TTL.

Nên tách nhóm dữ liệu kiểm chứng:

| Dạng dữ liệu | Kiểm tra đề xuất | Sai sót thường gặp |
| --- | --- | --- |
| String/Hash không có TTL, mang ý nghĩa nghiệp vụ | Kiểm tra `TYPE`, giá trị hoặc hash nội dung trên mẫu key cố định; xác minh version/counter | Đếm tổng số key nhưng không kiểm tra giá trị quan trọng |
| Cache String/Hash có TTL | Kiểm tra key còn hợp lệ tại thời điểm restore, quy tắc hết hạn và khả năng tái tạo từ nguồn gốc | Diễn giải key hết hạn đúng thiết kế thành lỗi backup |
| Set/Sorted Set | Kiểm tra cardinality và mẫu member/score, tính đối xứng với dữ liệu nguồn | Còn đúng số member nhưng score hoặc member đã sai |
| Stream và consumer group | Kiểm tra ID cuối (`XINFO STREAM`), các group (`XINFO GROUPS`), pending (`XPENDING`) và khả năng xử lý tiếp có tính idempotent | Chỉ thấy Stream tồn tại nhưng bỏ qua pending message hoặc xử lý trùng sau restore |
| Cấu trúc nhiều key cùng nghiệp vụ | Kiểm tra invariant, chẳng hạn tổng số dư hoặc số đơn đã xác nhận so với sự kiện nguồn | Snapshot riêng lẻ hợp lệ nhưng business state bị lệch |

Đối với hệ thống cache, quy trình phục hồi có thể chủ động xóa hoặc làm nóng lại cache sau khi phục hồi, miễn là được ghi thành quyết định vận hành. Với Stream dùng như hàng đợi xử lý, cần phối hợp cơ chế idempotency và replay để không tạo tác dụng phụ lặp lại. Không bao giờ coi `DBSIZE` bằng nhau là bằng chứng đầy đủ về tính đúng đắn của dữ liệu.

## 10. Khôi phục thử an toàn và tiêu chí chấp nhận

Kiểm tra nên diễn ra trên **instance Redis độc lập**, khác cổng, khác thư mục dữ liệu và không có kết nối replica tự động tới production. Tách mạng khi cần; ghi rõ phiên bản Redis và module liên quan nếu dữ liệu sử dụng Redis modules.

Ví dụ kiểm chứng một **RDB** đã được sao chép vào `/tmp/redis-restore/dump.rdb`:

```bash
mkdir -p /tmp/redis-restore
# Chép bản RDB đã giải mã/xác minh checksum vào đường dẫn sau.
# /tmp/redis-restore/dump.rdb

redis-check-rdb /tmp/redis-restore/dump.rdb

# Dành cho instance kiểm thử, localhost, cổng riêng.
# Không chạy nếu cổng 6389 đã phục vụ ứng dụng khác.
redis-server --port 6389 --bind 127.0.0.1 \
  --protected-mode yes \
  --dir /tmp/redis-restore --dbfilename dump.rdb \
  --appendonly no --save ""
```

Trong terminal khác:

```bash
redis-cli -p 6389 PING
redis-cli -p 6389 INFO persistence
redis-cli -p 6389 INFO keyspace
redis-cli -p 6389 TYPE order:demo:state
redis-cli -p 6389 HGETALL order:demo:state
# Các kiểm tra nghiệp vụ khác thực hiện bằng tập key chuẩn riêng.
```

Các lệnh giả định đã chuẩn bị sẵn dữ liệu mẫu và quyền truy cập phù hợp; không thực thi `FLUSHALL`, `RESTORE REPLACE` hoặc thao tác ghi dữ liệu thử nghiệm trên production. Khi khôi phục AOF, chỉ dùng bản sao của **cả thư mục AOF**, cấu hình tên `appenddirname`/`appendfilename` khớp hiện vật, và để Redis nạp theo cơ chế của phiên bản đó. Với backup được seal bằng `BACKUP` 8.10+, thực hiện đường `preload-file` đã mô tả và nạp trên instance thử nghiệm tương thích.

Một lượt restore đạt yêu cầu khi thỏa **đồng thời**:

1. Kiểm tra checksum tại kho nhận PASS; tệp/manifest đầy đủ; không có lỗi đọc/giải nén hay log lỗi AOF/RDB trong lúc nạp.
2. Redis khởi động, thực thi truy vấn đọc và cấu trúc key quan trọng đúng định dạng; kiểm tra `INFO keyspace`, dữ liệu mẫu, invariant nghiệp vụ và TTL với kỳ vọng đã định nghĩa trước.
3. Đánh giá độ mới của bản phục hồi từ **thời điểm dữ liệu được chụp/seal**, không chỉ timestamp tải file lên kho. RPO thực tế không vượt mục tiêu; đo thời gian tải xuống, giải mã, nạp và xác minh để đối chiếu RTO.
4. Cấu hình Redis, ACL/certificates, các module, topology và phụ thuộc cần để ứng dụng hoạt động được lưu/khôi phục theo quy trình riêng; RDB/AOF không tự thay thế toàn bộ cấu hình hạ tầng.
5. Có biên bản restore thử: ai chạy, phiên bản, mốc dữ liệu, kết quả kiểm tra, lỗi đã gặp và cách lặp lại. Bất kỳ tiêu chí cốt lõi nào thất bại thì không gắn nhãn bản backup là dùng được.

## 11. Metadata, giám sát và quản trị vòng đời bản sao

Mỗi bộ backup nên có một manifest **vận hành** riêng ngoài manifest AOF nội bộ của Redis. Metadata ví dụ:

```yaml
backup_id: redis-orders-20261129T034000Z
service: DATABASE_ENGINE_KEY_VALUE_REDIS
environment: staging
redis_version: "8.x"                # ghi chính xác ở runtime
instance_id: "orders-primary-01"   # tên do đội vận hành gán
role_at_capture: primary
artifact_type: rdb                  # rdb | multipart-aof | backup-sealed
capture_started_at_utc: "2026-11-29T03:40:00Z"
capture_completed_at_utc: "2026-11-29T03:40:22Z"
storage_received_at_utc: "2026-11-29T03:41:13Z"
checksum_algorithm: sha256
checksum_file: "orders-20261129T034000Z.rdb.sha256"
restore_test: passed               # chỉ ghi passed sau khi thật sự kiểm chứng
```

Thông tin trên chỉ là **mẫu**, không phải chứng cứ một lượt backup đã xảy ra. Trong triển khai thực, bổ sung thông tin topology/slot, loại persistence, file manifest, cấu hình `appendfsync`, kết quả `INFO persistence`, độ trễ replica và bằng chứng chuyển kho. Metadata không chứa credential, token hoặc dữ liệu nhạy cảm mà người vận hành không cần.

Theo dõi tối thiểu các chỉ số/sự kiện sau:

- Tuổi của **bản backup đã chuyển và restore thử thành công**; phân biệt với thời gian `rdb_last_save_time` của Redis.
- `rdb_last_bgsave_status`, `rdb_bgsave_in_progress`, `aof_rewrite_in_progress`, `aof_last_bgrewrite_status`, lỗi ghi và dung lượng đĩa; phát hiện job sao lưu treo hoặc thất bại.
- Kích thước hiện vật, tốc độ chuyển kho, kiểm tra hash sau chuyển, số phiên bản giữ lại, tình trạng khóa mã hóa và lần thử phục hồi gần nhất.
- Độ trễ/offset replica và lịch sử đổi primary hoặc thay đổi hash-slot trong cửa sổ sao lưu.

Thiết kế chính sách giữ lại theo RPO và rủi ro: giữ nhiều phiên bản, lưu ít nhất một bản ngoài máy/miền lỗi, hạn chế sửa/xóa và kiểm thử khôi phục định kỳ. Không dọn bản backup cũ chỉ vì vừa tạo tệp mới, nếu tệp mới chưa qua khâu xác minh.

## 12. Phân tích lỗi hay gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Quyết định an toàn |
| --- | --- | --- |
| `BGSAVE` trả lỗi hoặc `rdb_last_bgsave_status:err` | Thiếu bộ nhớ cho fork/copy-on-write, đầy đĩa, lỗi quyền hoặc I/O | Dừng đánh dấu backup mới; xử lý nguyên nhân rồi chụp lại, không dùng snapshot cũ như bản mới. |
| RDB checksum đúng nhưng dữ liệu thiếu thay đổi gần nhất | Ảnh chụp được lấy trước những lệnh ghi đó; RPO không phù hợp | Kiểm tra mốc capture và chính sách tần suất, cân nhắc AOF hoặc journal từ nguồn dữ liệu. |
| AOF không nạp được, thiếu tệp incremental | Chỉ chép manifest/base hoặc chép trong lúc rewrite | Giữ bản lỗi để phân tích, tạo bộ mới theo runbook và restore thử; tránh `--fix` trên bản gốc. |
| Backup từ replica bỏ sót các giao dịch đã xác nhận trên primary | Replica lag hoặc bị failover trong lúc sao lưu | Xác nhận role/topology, lag/offset, chuyển mục tiêu backup hoặc chờ đồng bộ theo chính sách. |
| Nạp RDB nhưng vẫn thấy dữ liệu từ AOF cũ | Cấu hình startup ưu tiên AOF còn tồn tại | Restore trong thư mục/cấu hình riêng; chỉ bật đúng nguồn persistence cần kiểm thử. |
| Số key sau restore thấp hơn | TTL đã hết hạn; hoặc bản sao bị thiếu dữ liệu | Phân nhóm key theo TTL, kiểm tra mẫu/invariant trước khi kết luận. |
| Các shard phục hồi nhưng dữ liệu đối soát sai | Mốc chụp lệch nhau, resharding, thay đổi ngoài Redis | Dùng barrier nghiệp vụ, event replay hoặc cơ chế đối soát; tránh tuyên bố snapshot toàn cluster nhất quán. |
| Backup tại cùng máy bị mất sau nâng cấp/sự cố đĩa | Không có bản offsite và chưa xác minh bản nhận | Chuyển kho độc lập, kiểm tra hash, chính sách lưu giữ và phục hồi thử. |

### Ví dụ đánh giá một đợt nâng cấp

Dịch vụ có ba Redis primary trong Cluster và yêu cầu **RPO ≤ 5 phút, RTO ≤ 30 phút** cho dữ liệu quan trọng. Job chỉ tạo RDB mỗi 15 phút, mất 2 phút chuyển tới kho và chưa từng restore thử. Dù từng file RDB có checksum đúng, hệ thống **chưa đủ bằng chứng** đáp ứng RPO/RTO: điểm phục hồi có thể cũ gần 15 phút, các shard không cùng ranh giới nghiệp vụ và thời gian phục hồi chưa đo được.

Nhóm vận hành cần (1) xác định dữ liệu nào thật sự phải được phục hồi, (2) chọn nguồn persistence hay event log đáp ứng RPO, (3) định nghĩa cách khóa hoặc đối soát ghi liên shard, (4) tập dượt restore toàn bộ topology để đo RTO và (5) chứng minh một phiên bản backup đã được kiểm chứng trên kho độc lập. Chỉ khi kết quả kiểm tra đạt yêu cầu mới sử dụng bản sao này như điểm quay lui trước nâng cấp.

## 13. Checklist thực hành trước khi cho phép khôi phục

- [ ] Đã xác nhận phiên bản Redis, số instance/shard, role, topology và phạm vi dữ liệu cần phục hồi.
- [ ] Đã chốt yêu cầu RPO/RTO và cách giữ nhất quán nghiệp vụ nếu có nhiều instance/hệ thống.
- [ ] Đã chọn đúng phương pháp RDB, AOF nhiều phần hoặc `BACKUP` theo phiên bản thực tế.
- [ ] Đã kiểm tra thành công bước tạo hiện vật: `BGSAVE` hoàn tất, rewrite AOF được kiểm soát hoặc bộ `BACKUP` đã seal.
- [ ] Đã sao chép **đủ** tệp và ghi metadata gắn với mốc capture; cấu hình tạm đã được hoàn nguyên.
- [ ] Đã lưu trên kho độc lập, kiểm checksum bản nhận, bảo vệ quyền truy cập, mã hóa và chính sách giữ lại.
- [ ] Đã nạp thử trên Redis cách ly, xác minh TTL, cấu trúc dữ liệu, mẫu key và invariant nghiệp vụ.
- [ ] Đã đo RPO/RTO thực tế, ghi kết quả và phân công người xử lý cảnh báo nếu một bước thất bại.

## 14. Câu hỏi tự kiểm tra

1. Vì sao có thể sao chép tệp RDB khi Redis vẫn đang chạy, nhưng không được tự động suy ra rằng đó là bản chụp của lần `BGSAVE` vừa gửi?
2. Khi Redis 7+ đang `BGREWRITEAOF`, vì sao việc chỉ chép một tệp `.aof` hoặc `manifest` chưa đủ để phục hồi?
3. `WAIT` giúp giảm khả năng mất dữ liệu sau failover thế nào? Vì sao nó không đồng nghĩa với một bản backup bền vững?
4. Một key có TTL 60 giây ở lúc tạo snapshot có nhất thiết xuất hiện khi phục hồi vào ngày hôm sau không? Điều này ảnh hưởng việc so `DBSIZE` thế nào?
5. Nếu mỗi primary trong Redis Cluster đều có RDB hợp lệ, còn thiếu điều kiện nào trước khi tuyên bố dữ liệu nghiệp vụ toàn cluster nhất quán?
6. Thế nào là một bộ backup đạt yêu cầu để dùng làm điểm quay lui trước nâng cấp, ngoài việc có tệp và checksum đúng?

## Tài liệu tham khảo

- [Redis Open Source — Persistence: RDB, AOF, backup, BACKUP command family](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis Open Source — Replication và giới hạn về tính nhất quán](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis Open Source — Redis Cluster: phân mảnh và consistency](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/)
- [Redis Open Source — High availability với Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [Redis command reference — BACKUP START (từ 8.10.0)](https://redis.io/docs/latest/commands/backup-start/)
