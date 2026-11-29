# Diễn tập khôi phục Redis trên môi trường tách biệt

## 1. Bối cảnh và mục tiêu

Redis có thể phục vụ cache, session, khóa phân tán, trạng thái nghiệp vụ, hàng đợi dựa trên Streams hoặc dữ liệu cần độ trễ thấp. Sự tồn tại của `dump.rdb` hay thư mục AOF trong kho lưu trữ mới chứng minh rằng đã có một bản sao; nó **chưa chứng minh** Redis sẽ khởi động được từ bản sao ấy, các khóa cần thiết còn sử dụng được, hoặc dịch vụ sẽ phục hồi đúng thời hạn.

**Diễn tập khôi phục trên môi trường tách biệt** (isolated restore drill) là việc lấy một bản sao lưu đã tạo, dựng Redis trong môi trường không thể liên lạc với production, nạp dữ liệu, kiểm chứng tính đúng đắn và đo thời gian phục hồi. Đây là kiểm thử có bằng chứng đối với quy trình khôi phục thảm họa (disaster recovery, DR).

Sau bài này, người học có thể:

1. Xác định bản sao cần kiểm tra, cấu hình Redis và phụ thuộc phải phục hồi cùng dữ liệu.
2. Thiết kế vùng diễn tập tách biệt về mạng, quyền truy cập, dữ liệu và điều khiển.
3. Phục hồi từ RDB hoặc AOF bằng cấu hình tương ứng, xử lý trường hợp Redis 7 trở lên dùng AOF nhiều phần.
4. Kiểm tra trạng thái nạp dữ liệu, cấu trúc khóa, TTL, Streams và hành vi ứng dụng mà không ghi vào production.
5. Tính RTO, ước lượng hoặc đo RPO từ bằng chứng, lập biên bản `PASS/FAIL` và đưa ra hành động khắc phục.

Phạm vi thực hành chính là Redis Open Source ở chế độ **standalone**. Phần cuối nêu cách mở rộng sang replica, Sentinel và Redis Cluster. Với dịch vụ managed Redis, sử dụng cơ chế khôi phục được nhà cung cấp hỗ trợ nhưng vẫn giữ nguyên yêu cầu cô lập, kiểm chứng và lưu bằng chứng.

## 2. Phân biệt backup, restore và recovery

| Khái niệm | Câu hỏi phải trả lời | Bằng chứng phù hợp |
|---|---|---|
| Backup | Có bản sao dữ liệu hoàn chỉnh tại thời điểm nào? | Mã backup, thời điểm, kích thước, checksum, trạng thái job |
| Restore | Redis có thể đọc bản sao ấy và nạp dữ liệu thành công? | Log khởi động, `PING`, `INFO persistence`, `INFO keyspace` |
| Data validation | Giá trị, kiểu dữ liệu, hạn hết hiệu lực và quan hệ nghiệp vụ có đúng? | Mẫu khóa/giá trị đã chuẩn hóa, hash, thống kê, truy vấn ứng dụng |
| Service recovery | Ứng dụng có sử dụng được phiên Redis vừa khôi phục? | Smoke test và lỗi/độ trễ ở môi trường diễn tập |
| Disaster recovery | Có thể khôi phục mức dịch vụ được cam kết trong giới hạn mất dữ liệu? | RTO/RPO đo được, quyết định và mốc thời gian được ghi lại |

Hai chỉ tiêu cần xác định **trước** khi chạy:

- **RTO (Recovery Time Objective)**: thời gian gián đoạn tối đa chấp nhận được. Để đo một lần diễn tập toàn quy trình, lấy thời điểm phát hiện hoặc công bố sự cố giả định làm mốc bắt đầu, lấy thời điểm ứng dụng được xác nhận phục vụ trở lại làm mốc kết thúc. Nếu chỉ đo thời gian nạp RDB/AOF, phải ghi rõ đó là một thành phần của RTO.
- **RPO (Recovery Point Objective)**: khoảng dữ liệu tối đa được phép mất nếu sự cố xảy ra. Khoảng này phụ thuộc thời điểm dữ liệu cuối cùng thực sự được giữ trong bản khôi phục, không chỉ phụ thuộc thời điểm tên tệp backup được tạo.

Ví dụ: giả sử sự cố được đặt tại 10:30, bản sao khôi phục có thay đổi cuối cùng lúc 10:25 và dịch vụ kiểm tra xong lúc 10:48. Khi ấy **RPO thực đo là khoảng 5 phút** nếu dấu mốc 10:25 phản ánh thay đổi bền vững cuối cùng; **RTO thực đo là 18 phút** nếu bắt đầu đo ở 10:30 và kết thúc đúng lúc ứng dụng đã sẵn sàng. Không thể tính RPO chính xác chỉ bằng `DBSIZE` hoặc thời gian sửa đổi file.

```mermaid
flowchart TD
    A["Redis production"] --> B["Quy trình tạo backup nhất quán"]
    B --> C["Kho backup có định danh, checksum, thời điểm"]
    C --> D["Sao chép bản được chọn vào vùng diễn tập"]
    D --> E["Redis cô lập: chỉ dùng bản sao"]
    E --> F["Kiểm tra nạp dữ liệu và tính đúng đắn"]
    F --> G["Smoke test ứng dụng và đo RTO/RPO"]
    G --> H["Biên bản, bằng chứng, khắc phục và diễn tập lại"]
```

Mũi tên đầu tiên mô tả quy trình backup đã có. **Trong thời gian restore drill, Redis diễn tập không được kết nối ngược đến Redis production.**

## 3. Điều kiện đầu vào và tiêu chí cô lập

### 3.1. Hồ sơ của bản sao lưu

Trước khi phục hồi, lưu tối thiểu các thông tin sau:

| Nhóm | Thông tin cần có | Vì sao cần |
|---|---|---|
| Định danh | `backup_id`, hệ thống nguồn, môi trường, thời điểm chụp/niêm phong, người tạo | Truy vết đúng bản sao |
| Loại | RDB, AOF một tệp, AOF nhiều phần hoặc backup của dịch vụ managed | Chọn đúng đường nạp dữ liệu |
| Phiên bản | Phiên bản Redis nguồn, phiên bản dự kiến khôi phục, module và định dạng dữ liệu | Tránh thử hạ cấp/thiếu module không được hỗ trợ |
| Cấu hình | `dir`, `dbfilename`, `appendonly`, `appenddirname`, `appendfilename`, số DB, chế độ cluster, `maxmemory`, policy | Phục hồi cùng ngữ nghĩa |
| Tính toàn vẹn | Danh sách file, kích thước, SHA-256 hoặc checksum tin cậy, trạng thái job | Phát hiện thiếu hoặc thay đổi file |
| Phụ thuộc | TLS, ACL/`aclfile`, key mã hóa, custom modules, cấu hình ứng dụng, sơ đồ shard | Snapshot dữ liệu không tự mang theo toàn bộ hạ tầng |
| Mốc dữ liệu | Thời điểm thay đổi được xác nhận cuối cùng hoặc canary/sequence nghiệp vụ | Đối chiếu RPO |

Đối với RDB, chỉ lấy **file snapshot đã hoàn tất**; Redis tạo file tạm rồi đổi tên khi snapshot thành công. Với AOF nhiều phần (Redis 7+), cần một bộ **base + các incremental file + manifest** nhất quán. Sao chép riêng `*.base.rdb` hoặc chỉ `*.incr.aof` sẽ không tạo thành bản khôi phục hợp lệ. Nếu thu thập AOF trong lúc rewrite, phải áp dụng cơ chế backup nhất quán của phiên bản đang dùng; một bản sao thư mục chụp tùy tiện có thể thiếu hoặc không khớp manifest.

Một số phiên bản Redis hoặc sản phẩm cung cấp cơ chế backup riêng. Không suy diễn rằng các lệnh backup của phiên bản mới tồn tại trên mọi bản Redis cũ. Kiểm tra tài liệu và cấu hình thực tế trước khi chọn cách lấy bản sao.

### 3.2. Hàng rào bảo vệ môi trường diễn tập

Một môi trường được coi là tách biệt khi đáp ứng cả bốn lớp dưới đây:

1. **Mạng:** không có route đến Redis production, Sentinel production, cluster bus, mạng ứng dụng production hay hệ thống điều khiển có thể thay đổi chúng. Không mở cổng Redis ra Internet; với bài standalone có thể dùng Docker `--network none` và `docker exec` để truy vấn bên trong.
2. **Danh tính/quyền:** dùng tài khoản, secret và vai trò dành cho diễn tập; chỉ cho phép đọc từ kho backup và ghi vào thư mục sandbox. Không tái sử dụng quyền ghi hoặc chức năng tự động failover của production.
3. **Dữ liệu/lưu trữ:** backup gốc ở chế độ chỉ đọc; chỉ bản **sao chép** được mount vào Redis khôi phục để Redis có thể tạo file tạm và cập nhật AOF. Dữ liệu thật vẫn phải được mã hóa, hạn chế người truy cập và có hạn lưu giữ.
4. **Điều khiển/ứng dụng:** tắt lịch tác vụ có side effect (consumer, email, thanh toán, webhook, job scheduler) và chỉ kết nối ứng dụng thử nghiệm đến endpoint nội bộ của diễn tập.

Một namespace hay tên container khác **không đủ** để chứng minh cô lập nếu vẫn truy cập được production. Với môi trường cần kết nối giữa nhiều node Redis Cluster, dùng một mạng riêng cho các node diễn tập, kèm chính sách chặn toàn bộ đường ra production; `--network none` chỉ phù hợp với kiểm tra một instance độc lập.

**Điều kiện dừng ngay:** phát hiện cấu hình `replicaof`, Sentinel, endpoint ứng dụng hoặc credential đang trỏ tới production; route mạng có thể đi từ môi trường diễn tập sang production; hoặc backup chứa dữ liệu nhạy cảm nhưng không có biện pháp bảo vệ được phê duyệt. Phải sửa môi trường rồi kiểm tra lại ranh giới trước khi nạp dữ liệu.

## 4. Kịch bản và tiêu chí chấp nhận

Không chỉ diễn tập theo kịch bản “mọi thứ đều đúng”. Nên có ít nhất một trường hợp lỗi có kiểm soát để chứng minh quy trình dừng an toàn.

| Kịch bản | Mục đích | Dấu hiệu PASS |
|---|---|---|
| RDB hợp lệ | Thử đường phục hồi snapshot | Redis tải RDB, mẫu dữ liệu đúng, ứng dụng đọc được |
| AOF hợp lệ | Thử replay log ghi và manifest (nếu dùng) | Dữ liệu cuối cùng khớp mốc AOF, không thiếu thành phần |
| Backup cũ | Kiểm tra RPO thực tế | Mức dữ liệu thiếu được đo, nằm trong giới hạn hoặc ghi rõ FAIL |
| Key hết TTL | Kiểm tra hành vi hết hạn sau restore | Khóa đã hết hạn không bị báo nhầm là lỗi khôi phục |
| Thiếu file AOF/manifest | Kiểm tra xử lý lỗi | Restore thất bại rõ ràng, không báo thành công giả |
| Sai phiên bản/module | Kiểm tra khả năng tương thích | Phát hiện sai khác, dừng hoặc dùng phiên bản hợp lệ |
| Redis Cluster | Kiểm tra toàn bộ shard và slot | Tất cả master cần thiết được phục hồi; slot và key phân bố đúng |
| Phục hồi ứng dụng | Kiểm tra đường truy cập thực tế | Smoke test đọc/ghi trong sandbox đúng, không có tác vụ ngoài môi trường |

Các điều kiện chấp nhận phải định lượng được: ví dụ RTO ≤ 20 phút, RPO ≤ 5 phút, 100% kiểm tra dữ liệu trọng yếu PASS, không có traffic chạm production, SHA-256 khớp và không có lỗi nạp dữ liệu. Đây chỉ là **ví dụ chỉ tiêu**; mỗi hệ thống phải xác định mục tiêu từ yêu cầu nghiệp vụ của mình.

## 5. Runbook thực hành: khôi phục RDB trên một Redis độc lập

Ví dụ sau sử dụng Docker trên máy diễn tập Linux. Giả định bản sao lưu đã được xuất hợp lệ tại `/mnt/backup-set-01/dump.rdb` và Redis nguồn dùng một phiên bản tương thích với ảnh `redis:7.2`. Trong dự án thật, **chọn đúng phiên bản/ảnh đã kiểm định và nên khóa image digest**, không mặc định Redis 7.2 tương thích với mọi backup. Các đường dẫn chỉ là ví dụ; đổi theo máy diễn tập của bạn.

### Bước 1: tạo bản staging và kiểm tra file

```bash
# Chạy trên máy diễn tập, không chạy trên host production.
DRILL_DIR=/srv/redis-drills/run-001
mkdir -p "$DRILL_DIR"

# Chỉ sao chép từ nguồn backup đã được duyệt.
cp -- /mnt/backup-set-01/dump.rdb "$DRILL_DIR/dump.rdb"

# Ghi lại kết quả và so sánh checksum với manifest backup.
sha256sum /mnt/backup-set-01/dump.rdb "$DRILL_DIR/dump.rdb"
ls -lh "$DRILL_DIR/dump.rdb"
```

Hai mã SHA-256 phải giống nhau; nếu manifest có checksum do hệ thống backup tạo, đối chiếu thêm với giá trị đó. Mã hash khớp chứng minh bản staging giống nguồn đã chọn, **chưa** chứng minh nguồn là snapshot đúng thời điểm hoặc Redis đọc được.

Kiểm tra cấu trúc RDB bằng công cụ cùng dòng phiên bản Redis:

```bash
docker run --rm --network none \
  --mount type=bind,src="$DRILL_DIR",dst=/data,readonly \
  redis:7.2 redis-check-rdb /data/dump.rdb
```

Công cụ kiểm tra định dạng giúp phát hiện một số hư hỏng, nhưng kiểm tra cuối cùng vẫn phải là **khởi động Redis và kiểm tra dữ liệu**.

### Bước 2: khởi động Redis chỉ với bản staging

```bash
docker run -d --name redis-drill-rdb --network none \
  --mount type=bind,src="$DRILL_DIR",dst=/data \
  redis:7.2 redis-server \
  --dir /data --dbfilename dump.rdb \
  --appendonly no --save "" --protected-mode yes
```

Trong ví dụ này:

- `--network none` không cho container kết nối mạng; không có `-p` hay `--publish`.
- `--dir /data --dbfilename dump.rdb` chỉ rõ snapshot cần nạp.
- `--appendonly no` đảm bảo kiểm thử **đường RDB**, tránh để AOF hiện diện làm thay đổi nguồn nạp.
- `--save ""` tắt lịch snapshot tự động trong lần diễn tập; không dùng dữ liệu staging làm backup mới.
- Volume staging có thể ghi được để Redis xử lý file tạm; **không mount trực tiếp nơi giữ bản backup gốc**.

Cần bảo đảm UID chạy Redis có quyền đọc/ghi thư mục staging. Không khắc phục lỗi phân quyền bằng cách mở quyền toàn bộ kho backup.

### Bước 3: xác nhận Redis đã nạp dữ liệu

```bash
docker logs redis-drill-rdb
docker exec redis-drill-rdb redis-cli PING
docker exec redis-drill-rdb redis-cli INFO server
docker exec redis-drill-rdb redis-cli INFO persistence
docker exec redis-drill-rdb redis-cli INFO keyspace
docker exec redis-drill-rdb redis-cli -n 0 DBSIZE
```

Kỳ vọng `PING` trả `PONG` và log thể hiện đã đọc snapshot thành công. Xem `loading`, `rdb_last_load_keys_loaded`, `rdb_last_load_keys_expired` (nếu phiên bản cung cấp) trong `INFO persistence`; xem các `dbN:keys=...,expires=...` trong `INFO keyspace`. `DBSIZE` chỉ tính một database được chọn bằng `-n`, không phải tổng của tất cả DB.

**Không coi `PING` hay `DBSIZE > 0` là đủ để PASS.** Một Redis trống cũng trả lời `PING`; tổng số khóa đúng vẫn có thể che giấu sai giá trị hoặc sai thời điểm backup.

Nếu Redis không lên, thu thập log và trạng thái container để phân tích. Không chạy `FLUSHALL`, `CONFIG SET replicaof`, `REPLICAOF` hoặc bất kỳ lệnh xử lý sự cố nào trên production.

## 6. Nhánh khôi phục AOF: cấu hình phải khớp định dạng

Redis có hai nhóm định dạng cần phân biệt:

- **AOF một tệp ở các thế hệ cũ:** ví dụ `appendonly.aof`; cách bố trí tùy phiên bản và cấu hình.
- **AOF nhiều phần từ Redis 7.0:** có file base, một hoặc nhiều incremental file và manifest trong thư mục cấu hình bằng `appenddirname`. Trên một số bản base có thể ở định dạng RDB nhưng vẫn là **một phần của bộ AOF**, không phải bản RDB đơn lẻ để phục hồi tùy ý.

Không dùng ví dụ RDB với `--appendonly no` để kết luận về AOF. Ví dụ dưới đây chỉ áp dụng cho **bộ AOF nhiều phần** có `appenddirname=appendonlydir`, `appendfilename=appendonly.aof` và đã được sao chép nhất quán từ Redis phiên bản phù hợp.

```bash
AOF_DRILL_DIR=/srv/redis-drills/run-002
mkdir -p "$AOF_DRILL_DIR"

# Sao chép toàn bộ thư mục đã được backup theo điểm nhất quán.
cp -a -- /mnt/backup-set-02/appendonlydir "$AOF_DRILL_DIR/"

# Đối chiếu tất cả file với manifest/checksum của hệ thống backup.
find "$AOF_DRILL_DIR/appendonlydir" -maxdepth 1 -type f -print

docker run -d --name redis-drill-aof --network none \
  --mount type=bind,src="$AOF_DRILL_DIR",dst=/data \
  redis:7.2 redis-server \
  --dir /data --appendonly yes \
  --appenddirname appendonlydir --appendfilename appendonly.aof \
  --save "" --aof-load-truncated no --protected-mode yes

docker logs redis-drill-aof
docker exec redis-drill-aof redis-cli INFO persistence
docker exec redis-drill-aof redis-cli INFO keyspace
```

`--aof-load-truncated no` ở đây giúp lần kiểm thử phát hiện bản AOF bị cắt phần cuối thay vì tự chấp nhận bỏ phần lệnh không hoàn chỉnh. Điều này có thể khiến Redis từ chối khởi động; đó là kết quả **FAIL có giá trị chẩn đoán**, không nên lặng lẽ nới lỏng tiêu chí để có `PONG`.

Khi `appendonly yes`, Redis dùng AOF để dựng lại dữ liệu nếu cả RDB và AOF hiện diện. Một cấu hình AOF sai hoặc bộ AOF rỗng có thể dẫn đến tập dữ liệu khác mong đợi dù `dump.rdb` hợp lệ vẫn nằm trên ổ. Vì vậy phải ghi rõ **đường phục hồi nào** đang được thử và kiểm tra log cho nguồn nạp thực sự.

Với AOF một tệp, dùng quy trình riêng khớp phiên bản, tên file và cấu hình gốc. Không đổi cấu trúc file sang kiểu nhiều phần bằng cách đổi tên. Nếu cần kiểm tra/sửa AOF bằng `redis-check-aof`, thực hiện trên **bản sao thứ cấp**, xác nhận cú pháp của phiên bản đang dùng và đánh giá khả năng mất dữ liệu khi sửa. Đặc biệt, không tự chạy `redis-check-aof --fix` lên backup gốc để “làm xanh” kết quả.

## 7. Kiểm chứng dữ liệu và chức năng

### 7.1. Kiểm tra nhiều lớp

Nên dùng ít nhất bốn lớp kiểm tra, từ rẻ đến đắt:

| Lớp | Ví dụ | Điều kiện kiểm tra |
|---|---|---|
| Hạ tầng | Log nạp RDB/AOF, `INFO server`, `INFO persistence` | Đúng Redis version, đúng tệp được nạp, không lỗi |
| Thống kê | `INFO keyspace`, `DBSIZE` từng DB, kích thước/tỷ lệ TTL | Sai lệch được giải thích theo mốc backup và thời gian |
| Dữ liệu | Mẫu key được chỉ định trước, `TYPE`, `HLEN`, `SCARD`, `ZCARD`, `XLEN`, checksum đã chuẩn hóa | Khớp schema/giá trị/nhóm dữ liệu trọng yếu |
| Hành vi | Ứng dụng thử nghiệm dùng Java client tương ứng, đọc session, truy vấn bảng xếp hạng, đọc Streams | Chạy được với endpoint sandbox, không tạo side effect bên ngoài |

Ví dụ các lệnh read-only, cần thay tên key bằng mẫu đã xác nhận tồn tại trong bộ backup:

```bash
docker exec redis-drill-rdb redis-cli -n 0 TYPE 'user:{42}:profile'
docker exec redis-drill-rdb redis-cli -n 0 HLEN 'user:{42}:profile'
docker exec redis-drill-rdb redis-cli -n 0 SCARD 'users:active'
docker exec redis-drill-rdb redis-cli -n 0 ZCARD 'ranking:weekly'
docker exec redis-drill-rdb redis-cli -n 0 XLEN 'events:orders'
docker exec redis-drill-rdb redis-cli -n 0 XINFO STREAM 'events:orders'
docker exec redis-drill-rdb redis-cli -n 0 XINFO GROUPS 'events:orders'
```

Đây là các **mẫu minh họa**, không phải dữ liệu chắc chắn có trong backup. Nếu key chứa thông tin nhạy cảm, ưu tiên số lượng, loại, checksum/HMAC của giá trị đã chuẩn hóa và phép kiểm tra nghiệp vụ. Không chép trực tiếp dữ liệu cá nhân, access token hay nội dung session vào biên bản diễn tập.

Đối với dataset lớn, không chạy `KEYS *` trên môi trường vận hành. Có thể dùng `SCAN` hoặc `redis-cli --scan` trên chính Redis diễn tập, giới hạn tốc độ lấy mẫu và kiểm tra theo loại khóa. `SCAN` có thể trả trùng khóa trong quá trình quét, nên nếu muốn tính số lượng chính xác cần xử lý trùng và trạng thái dữ liệu thay đổi.

### 7.2. TTL: lý do số khóa thay đổi sau restore

Redis lưu thời điểm hết hạn dưới dạng thời điểm tuyệt đối. Nếu backup được chụp trước đây, các key đã hết hạn tính đến lúc khôi phục có thể bị loại bỏ khi nạp hoặc ở lần truy cập sau. Điều đó **không tự động có nghĩa restore lỗi**.

Ví dụ, một session được ghi trong backup lúc 09:00 và hết hạn lúc 09:30. Nếu diễn tập khôi phục lúc 11:00 thì session không còn là dữ liệu cần hiện diện. So sánh tổng `DBSIZE` ở 09:00 với số khóa tại 11:00 mà không xét TTL sẽ tạo cảnh báo sai.

Với Redis 7.0 trở lên, `PEXPIRETIME` trả mốc Unix tính bằng mili giây, giúp so sánh thời điểm hết hạn có kiểm soát:

```bash
docker exec redis-drill-rdb redis-cli -n 0 PEXPIRETIME 'session:{abc}'
docker exec redis-drill-rdb redis-cli -n 0 PTTL 'session:{abc}'
```

- `PEXPIRETIME` trả `-1` khi key tồn tại nhưng không có hạn, `-2` khi key không tồn tại.
- `PTTL` cho biết khoảng sống còn lại và sẽ giảm theo thời gian; so sánh hai `PTTL` ở hai thời điểm khác nhau theo phép bằng tuyệt đối là sai.
- Với Redis cũ không hỗ trợ `PEXPIRETIME`, dùng `TTL`/`PTTL` kết hợp thời điểm đo, hoặc đối chiếu metadata hết hạn từ bản xuất trước đó.

Với dữ liệu **phải tồn tại lâu dài**, thiếu key là lỗi nghiêm trọng. Với dữ liệu cache hoặc session hết hạn đúng quy tắc, thiếu key có thể được chấp nhận nếu đã có bằng chứng và tiêu chí từ trước.

### 7.3. Streams và trạng thái nghiệp vụ

Đối với Streams, cần kiểm tra thêm `XINFO STREAM`, `XINFO GROUPS` và khi phù hợp `XPENDING`. Số phần tử stream đúng nhưng consumer group, pending entries hoặc mốc xử lý không phù hợp vẫn có thể gây xử lý lặp hay bỏ sót khi ứng dụng khởi động lại.

Diễn tập nên có smoke test theo luồng nghiệp vụ, ví dụ: truy vấn hồ sơ trong Hash, đọc Set phân quyền, lấy top-N từ Sorted Set và đọc Stream ở chế độ phù hợp. Không kích hoạt worker xử lý đơn hàng/thanh toán thật; nếu cần thử đọc/ghi, sử dụng ứng dụng sandbox và khóa thử nghiệm được tách rõ khỏi dữ liệu phục hồi ban đầu.

### 7.4. Những phần snapshot không giải quyết một mình

Một tệp RDB/AOF **không thay thế** toàn bộ kế hoạch phục hồi hạ tầng. Cần phục hồi hoặc tái tạo độc lập các thành phần theo kiến trúc:

- Cấu hình `redis.conf`, chính sách `maxmemory` / eviction và số logical database.
- ACL, người dùng, secret, TLS certificate và đường mạng của ứng dụng; các thành phần này không nên mặc nhiên coi là đã nằm trong snapshot dữ liệu.
- Redis Modules, phiên bản module và dữ liệu module tương ứng. Thiếu module có thể khiến Redis không nạp được dữ liệu hoặc ứng dụng không hiểu kiểu dữ liệu.
- Replica/Sentinel/Cluster topology và service discovery; client Java phải kết nối đến endpoint mới đúng mode.
- Các tác vụ nền, cấu hình kết nối và quy trình đưa ứng dụng trở lại phục vụ.

## 8. Đo RTO/RPO và bảo toàn bằng chứng

Ghi timestamp từ cùng một nguồn đồng hồ đã đồng bộ (ví dụ UTC với ISO 8601). Khuyến nghị tối thiểu:

| Mốc | Tên | Nội dung |
|---|---|---|
| `T0` | Detect/declare | Bắt đầu sự cố giả định hoặc kích hoạt runbook |
| `T1` | Select | Chọn xong backup đủ điều kiện |
| `T2` | Provision | Môi trường tách biệt sẵn sàng |
| `T3` | Load | Redis khởi động và nạp xong dữ liệu |
| `T4` | Validate | Kiểm tra dữ liệu và ứng dụng PASS |
| `T5` | Service ready | Điểm kết thúc mô phỏng khôi phục dịch vụ |

Tính `RTO_measured = T5 - T0`. Có thể báo cáo thêm `load_duration = T3 - thời điểm bắt đầu nạp` để chẩn đoán. Không lấy mỗi thời gian `PING` thành RTO nếu còn bỏ qua cấp hạ tầng, xác nhận ứng dụng hoặc thao tác cutover.

RPO nên dựa trên dữ liệu có dấu mốc, ví dụ một sequence id hoặc sự kiện nghiệp vụ đã ghi thành công và được biết thời điểm. Nếu sự cố giả định xảy ra tại `T_failure`, bản khôi phục có thay đổi cuối cùng tại `T_last_recovered` thì `RPO_measured = T_failure - T_last_recovered`. Cần phân biệt thời điểm ứng dụng **phát lệnh ghi** với thời điểm dữ liệu được lưu bền theo chính sách persistence; AOF `appendfsync everysec` có giới hạn mất dữ liệu khác snapshot RDB theo chu kỳ.

Nếu chỉ có thời điểm backup, hãy ghi `RPO_estimated` với cách tính và giới hạn, không gắn nhãn “thực đo”. AOF thường giúp giảm cửa sổ mất dữ liệu nhưng bản AOF đơn thuần không mặc nhiên cung cấp phục hồi chính xác đến **mọi timestamp tùy chọn**; khả năng point-in-time recovery cần một thiết kế và bằng chứng riêng.

Để bài diễn tập có giá trị audit, lưu bằng chứng ít nhất gồm: phiên bản ảnh Redis, `backup_id`, manifest và checksum (không để lộ secret), lệnh/cấu hình restore đã làm sạch thông tin nhạy cảm, log nạp dữ liệu, kết quả kiểm tra, RTO/RPO, lỗi và người phê duyệt.

Ví dụ một bản tóm tắt kết quả trong biên bản (giá trị minh họa):

```yaml
drill_id: redis-restore-2026-11-29-001
backup_id: rdb-2026-11-29T10-25Z
source_mode: standalone
restore_mode: rdb
redis_version: "7.2.x"
network_isolated: true
checksum_matches_manifest: true
load_success: true
critical_checks_passed: 18
critical_checks_total: 18
rto_target_minutes: 20
rto_measured_minutes: 18
rpo_target_minutes: 5
rpo_measured_minutes: 5
result: PASS
evidence_location: "restricted://drills/redis/2026-11-29-001"
```

Trong thực tế, chỉ ghi `PASS` khi **tất cả** cổng kiểm tra bắt buộc đạt. Nếu 17/18 kiểm tra dữ liệu trọng yếu thành công, không nên dùng tỷ lệ thành công cao để bỏ qua lỗi còn lại. Biên bản phải chỉ rõ hạng mục FAIL, chủ sở hữu, thời hạn khắc phục và lần diễn tập lại.

## 9. Các lỗi thường gặp và cách phân tích

| Biểu hiện | Nguyên nhân có thể | Cách xác minh/xử lý trong sandbox |
|---|---|---|
| Redis trả `PONG` nhưng không có dữ liệu | Chỉ nạp AOF trống, sai `dir`/`dbfilename` hoặc chọn sai DB | Đọc log startup, cấu hình persistence, `INFO keyspace` và `SELECT`/`-n` |
| Redis không nạp được AOF | Thiếu manifest/incremental, bộ file chụp trong lúc rewrite, log bị cắt | Đối chiếu danh sách file và checksum, thử bản backup nhất quán khác; giữ nguyên mẫu lỗi |
| Redis không nạp được RDB | File lỗi, không phù hợp phiên bản hoặc thiếu module | Chạy `redis-check-rdb` trên bản sao, xem log và phiên bản/module |
| Thiếu key có TTL | Key hết hạn hợp lệ tính tới thời điểm restore | So sánh thời gian hết hạn tuyệt đối và timestamp backup |
| Số lượng key đúng nhưng ứng dụng lỗi | Sai schema, namespace, ACL, module, encoding hoặc endpoint | Kiểm tra mẫu theo kiểu dữ liệu và chạy smoke test ứng dụng |
| Redis mất kết quả restore sau khi chạy | Replica tự đồng bộ lại từ upstream; script/job thử nghiệm ghi đè | Kiểm tra vai trò `ROLE`, cấu hình `replicaof`, kết nối ứng dụng và cô lập mạng |
| Restore rất chậm/OOM | RAM/disk thiếu, file AOF dài, tải module lớn | Đo RAM, I/O, thời gian load; phân biệt thời gian cấp máy với nạp dữ liệu |
| Cluster lên nhưng key thiếu | Chỉ sao lưu một shard hoặc sơ đồ slot không phù hợp | Đối chiếu đủ backup từng master, slot map và kiểm tra từng shard |

Đặc biệt nguy hiểm là kiểu xử lý “cho Redis lên bằng mọi giá”: xóa file AOF hỏng, bật tùy chọn bỏ qua lỗi nạp hoặc tắt xác thực mà không ghi nhận mất dữ liệu. Trong diễn tập, lỗi cần được giữ lại thành **bằng chứng**, sau đó mới thử phương án khắc phục trên **bản sao mới** để lượng hóa phần dữ liệu mất.

## 10. Khi dùng replication, Sentinel hoặc Redis Cluster

### Replication và Sentinel

Một replica có thể có bản copy dữ liệu nhưng không được phép tự động quay lại đồng bộ từ primary production trong diễn tập: quá trình sync sẽ thay đổi dữ liệu vừa restore. Khởi động node phục hồi với cấu hình độc lập, loại bỏ tuyến replication và Sentinel production trong sandbox. Nếu mục tiêu là diễn tập failover, hãy dựng **cả** primary, replica và Sentinel cô lập, dùng endpoint nội bộ, sau đó xác minh promotion, độ trễ sao chép và hành vi reconnect của client.

### Redis Cluster

Redis Cluster chia **16.384 hash slot** cho nhiều master. Backup của một master chỉ phản ánh các key trên shard đó; không đủ để chứng minh khả năng phục hồi **toàn cluster**.

Quy trình mở rộng cần:

1. Lập danh sách backup phù hợp **cho từng master shard** tại một điểm khôi phục chấp nhận được, kèm metadata topology/slot và thông tin nhất quán giữa các shard.
2. Dựng các node trên mạng riêng không kết nối production, cấp đủ RAM/disk và các module cần thiết.
3. Phục hồi đúng dữ liệu cho từng shard, tạo hoặc tái lập cluster configuration chỉ trong sandbox; không sử dụng mù quáng `nodes.conf` hay địa chỉ node còn trỏ về production.
4. Kiểm tra `CLUSTER INFO`, `CLUSTER SLOTS`/`CLUSTER SHARDS` và công cụ `redis-cli --cluster check` tại endpoint nội bộ; xác nhận mọi slot cần thiết được phục vụ và key mẫu trên từng master có mặt.
5. Chạy thử một **cluster-aware Java client** (ví dụ Lettuce hoặc Jedis đã cấu hình Cluster), đo chuyển hướng `MOVED`/`ASK` và kiểm tra reconnect nếu kịch bản có failover.

Cần làm rõ giới hạn: snapshot các shard ở các thời điểm khác nhau có thể không đại diện cho một transaction nhất quán trên toàn cluster. Đối với nghiệp vụ yêu cầu nhất quán xuyên shard, bổ sung quy tắc kiểm tra ở tầng ứng dụng và cơ chế tạo backup đáp ứng yêu cầu đó.

## 11. Lịch diễn tập và các cổng đánh giá

Có thể tổ chức diễn tập định kỳ theo mức độ quan trọng dữ liệu: chẳng hạn hàng tháng cho hệ thống trọng yếu, sau lần thay đổi lớn về Redis version, AOF/RDB, topology, backup job, Redis client hoặc kiến trúc lưu trữ; và trước đợt chuyển đổi có rủi ro cao. Tần suất thực tế phụ thuộc RTO/RPO, quy mô thay đổi và yêu cầu quản trị.

Đề xuất các cổng `GO/NO-GO` trong runbook:

- **G0 — Backup có thể kiểm chứng:** có manifest, mốc thời gian, phiên bản và checksum; thiếu là NO-GO.
- **G1 — Cô lập đã xác nhận:** không có kết nối production, backup gốc chỉ đọc; không đạt là NO-GO.
- **G2 — Redis nạp dữ liệu:** quá trình restore hoàn tất và không có lỗi bắt buộc; không đạt là FAIL.
- **G3 — Dữ liệu/chức năng đúng:** tất cả phép kiểm trọng yếu và smoke test ứng dụng đạt; không đạt là FAIL.
- **G4 — Mục tiêu DR đạt:** RTO/RPO trong ngưỡng và có bằng chứng; nếu không đạt, ghi FAIL với chênh lệch cụ thể.
- **G5 — Kết thúc an toàn:** dừng container, thu hồi quyền tạm, lưu bằng chứng có kiểm soát và xóa staging đúng chính sách giữ dữ liệu.

Ví dụ dọn container sau khi đã thu thập log và xác nhận không còn cần chạy lại:

```bash
docker rm -f redis-drill-rdb
docker rm -f redis-drill-aof
```

Các lệnh trên chỉ dành cho **container của diễn tập** và chỉ chạy nếu chúng thực sự được tạo. Việc hủy staging/khóa mã hóa/bản ghi tạm phải theo chính sách lưu giữ bằng chứng; đừng xóa bản gốc trong kho backup.

## 12. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập 1 — RDB có TTL.** Chuẩn bị một Redis sandbox chứa String, Hash, Set, Sorted Set và Stream; tạo một key session có hạn 2 phút. Tạo snapshot, đợi hơn 2 phút rồi khôi phục sang Redis sandbox thứ hai. Ghi lại kết quả `INFO keyspace`, `TYPE`, `DBSIZE`, `PTTL` và giải thích lý do key session không còn.

**Bài tập 2 — AOF không đầy đủ.** Dùng một **bản sao thử nghiệm** của backup AOF nhiều phần, cố ý bỏ đi một incremental file hoặc manifest. Khởi động Redis với chế độ kiểm tra nghiêm ngặt, ghi log lỗi và xác minh runbook báo FAIL. Khôi phục lại bản AOF đầy đủ, chạy cùng bộ kiểm tra và ghi kết quả.

**Bài tập 3 — Đo RTO/RPO.** Đặt RTO mục tiêu 15 phút, RPO mục tiêu 3 phút; chọn mốc sự cố, mốc dữ liệu phục hồi và các mốc T0–T5 từ log. Tính kết quả, xác định PASS/FAIL và đề xuất cách rút ngắn bước có thời gian dài nhất.

Câu hỏi để tự kiểm tra:

1. Vì sao không thể kết luận backup thành công chỉ từ việc file `dump.rdb` tồn tại?
2. Trong Redis 7+, vì sao phải giữ cả manifest và các thành phần AOF?
3. Vì sao khi bật AOF, file RDB có thể không phải nguồn Redis dùng khi khởi động?
4. Tại sao `PING`, `DBSIZE` và checksum là ba phép kiểm khác nhau nhưng vẫn chưa đủ để xác nhận dữ liệu nghiệp vụ?
5. Tại sao RPO không thể được xác nhận chính xác chỉ bằng timestamp trên tên file backup?
6. Một Redis Cluster ba master cần ít nhất những bằng chứng gì để chứng minh toàn bộ keyspace có thể phục hồi?
7. Tại sao `--network none` phù hợp với thử một instance nhưng không đủ cho một cluster diễn tập nhiều node?

## Tài liệu tham khảo

- Redis documentation, *Redis persistence*: https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/
- Redis documentation, *INFO command*: https://redis.io/docs/latest/commands/info/
- Redis documentation, *PEXPIRETIME command*: https://redis.io/docs/latest/commands/pexpiretime/
- Redis documentation, *Redis Cluster*: https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/

> **Điểm cần nhớ:** Diễn tập đạt yêu cầu khi một bản backup xác định có thể được phục hồi **trong môi trường tách biệt**, vượt qua kiểm tra dữ liệu và ứng dụng, đạt RTO/RPO đã đặt và để lại bằng chứng có thể kiểm tra lại.
