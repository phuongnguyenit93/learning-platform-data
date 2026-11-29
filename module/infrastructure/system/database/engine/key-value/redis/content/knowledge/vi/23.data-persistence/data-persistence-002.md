# Tạo ảnh chụp RDB với SAVE và BGSAVE trong Redis

> **Chương:** Lưu trữ bền vững  
> **Dịch vụ:** `DATABASE_ENGINE_KEY_VALUE_REDIS`  
> **Trọng tâm:** RDB snapshot, `SAVE` và `BGSAVE`, cơ chế fork/copy-on-write, xác minh snapshot, cấu hình tự động, sao lưu/khôi phục, tương tác AOF, replication/cluster, Java Jedis và an toàn vận hành.

Redis xử lý dữ liệu chủ yếu trong bộ nhớ RAM. Nhờ vậy các lệnh như `GET`, `SET`, `HSET`, `SADD`, `ZADD` và `XADD` có độ trễ thấp, nhưng nếu toàn bộ máy chủ đột ngột dừng thì **dữ liệu chỉ ở RAM có thể biến mất**. Để có khả năng phục hồi khi restart, Redis hỗ trợ những cơ chế persistence, trong đó **RDB (Redis Database snapshot)** ghi trạng thái dữ liệu tại một thời điểm ra tệp nhị phân trên bộ lưu trữ bền vững.

Có hai lệnh quan trọng trong chủ đề này:

- `SAVE` tạo RDB **đồng bộ trong tiến trình Redis**, chặn xử lý lệnh của các client khác trong lúc ghi snapshot. Đây thường **không phải** lựa chọn phù hợp cho production.
- `BGSAVE` yêu cầu Redis tạo RDB **ở nền**: Redis tạo tiến trình con bằng cơ chế `fork()`, tiến trình cha tiếp tục phục vụ client còn tiến trình con ghi một ảnh chụp nhất quán của dữ liệu tại thời điểm fork.

Tuy nhiên, một `BGSAVE` được chấp nhận **không đồng nghĩa tệp RDB đã lưu thành công**. Một RDB tạo thành công **không bảo đảm mọi write sau thời điểm snapshot đều được lưu**. Và một tệp `dump.rdb` **không tự động là bản backup an toàn** nếu chỉ nằm trên cùng ổ đĩa với Redis.

Bài này hướng tới việc hiểu chính xác cơ chế, kiểm tra bằng số liệu, lựa chọn cách lưu và vận hành không gây mất dữ liệu.

## 1. Mục tiêu học tập và phạm vi

Sau bài học, bạn có thể:

1. Giải thích RDB là **point-in-time snapshot** và xác định khoảng dữ liệu có thể mất khi server gặp sự cố.
2. Phân biệt `SAVE`, `BGSAVE` và cơ chế tự động lưu theo cấu hình `save`.
3. Mô tả chu trình `fork → child viết tệp tạm → thay thế tệp RDB cũ` và cách Redis tiếp tục xử lý write.
4. Hiểu copy-on-write (COW), chi phí fork, memory headroom và áp lực I/O.
5. Dùng `CONFIG GET save`, `dir`, `dbfilename` và `INFO persistence` để kiểm tra điều kiện snapshot.
6. Xác minh `BGSAVE` thành công bằng `rdb_bgsave_in_progress`, `rdb_last_bgsave_status` và `LASTSAVE`.
7. Phân biệt RDB với AOF, replication và backup ngoại tuyến; hiểu quy tắc chọn tệp khi restart.
8. Nhận diện lỗi disk full, permission, fork failure, memory pressure và `stop-writes-on-bgsave-error`.
9. Thiết kế quy trình sao lưu, khôi phục, diễn tập restore và kiểm tra integrity an toàn.
10. Hiểu ảnh hưởng của Redis Cluster, container, managed Redis và quyền ACL.
11. Sử dụng Jedis để giám sát/thực hiện `BGSAVE` trong một công cụ quản trị được cấp quyền.
12. Hoàn thành lab trên một Redis **riêng cho thực hành**, không ảnh hưởng môi trường thật.

**Phạm vi:** bài tập trung vào việc tạo ảnh chụp RDB. Các chủ đề như AOF, high availability, backup rotation và disaster recovery được giải thích ở mức cần thiết để sử dụng `SAVE`/`BGSAVE` đúng, không coi chúng là phương án thay thế lẫn nhau.

## 2. RDB là gì? Ảnh chụp dữ liệu tại một thời điểm

Một RDB snapshot là tệp nhị phân chứa trạng thái dữ liệu Redis trong phạm vi **instance** tại thời điểm chụp, bao gồm những key và giá trị đang có cùng metadata cần thiết như thông tin hết hạn. Tên tệp mặc định thường là `dump.rdb`, nhưng có thể thay qua cấu hình.

Ví dụ:

```redis
SET lab:rdb:002:product:101 "keyboard"
HSET lab:rdb:002:account:7 plan basic active true
SADD lab:rdb:002:categories devices books
XADD lab:rdb:002:events * event_id evt-1 kind created
EXPIRE lab:rdb:002:product:101 3600
```

RDB không chỉ lưu một loại String; Redis có cơ chế tuần tự hóa các kiểu dữ liệu phù hợp của instance. Dữ liệu có TTL được ghi với thông tin hết hạn, **không** phải được gia hạn TTL tính từ lúc restore. Một key đã hết hạn theo đồng hồ khi nạp lại có thể không còn sau restore.

### 2.1. Point-in-time snapshot khác log từng write

```text
Thời gian            t0             t1             t2             t3
                     |--------------|--------------|--------------|
RAM Redis            A=10           A=11           A=12           A=13
                     |
                     +---- BGSAVE bắt đầu, snapshot đại diện trạng thái tại t0
                                                  |
                                                  +---- RDB ghi xong
                                                                  |
                                                                  +---- Mất điện
```

Nếu tệp RDB vừa tạo chỉ đại diện cho trạng thái ở `t0`, các thay đổi `t1`–`t3` **không nhất thiết có trong tệp ấy**, dù Redis đã trả `OK` cho client ở những thời điểm sau.

Đó là sự khác nhau giữa:
- **Snapshot point**: thời điểm dữ liệu được chọn để ghi.
- **Snapshot completion time**: thời điểm child ghi xong tệp RDB.
- **Write acknowledgment time**: thời điểm client nghe Redis trả thành công cho một lệnh.

Ba thời điểm này không đồng nghĩa nhau.

### 2.2. RDB không phải event log

Nếu cần xem mỗi lần `INCR` xảy ra, một RDB cuối cùng chỉ giữ **giá trị counter hiện tại** ở thời điểm snapshot; nó không cung cấp lịch sử các lệnh tăng. Nếu cần replay sự kiện nghiệp vụ, nên thiết kế Redis Streams, outbox hoặc log có độ bền và chính sách phù hợp.

### 2.3. RDB không phải bản backup độc lập khi cùng ổ đĩa

Một `dump.rdb` nằm cạnh chính Redis process không bảo vệ khỏi ổ đĩa hỏng, xóa nhầm volume, ransomware hoặc mất cả máy. **Backup** cần có bản sao ở nơi độc lập, kiểm tra hash/kích thước, chính sách giữ bản và **diễn tập khôi phục**.

## 3. SAVE và BGSAVE: khác biệt quan trọng nhất

| Tiêu chí | `SAVE` | `BGSAVE` |
| --- | --- | --- |
| Cách thực thi | Đồng bộ trong tiến trình Redis | Tạo tiến trình con, ghi snapshot ở nền |
| Phục vụ lệnh client khi đang ghi | **Bị chặn** cho tới khi SAVE xong | Parent vẫn tiếp tục phục vụ, trừ pause do fork/tài nguyên |
| Khi lệnh trả thành công | Tác vụ SAVE đã hoàn tất | Tác vụ background **được khởi động hoặc lên lịch**, chưa chắc hoàn tất |
| Chi phí tiến trình con | Không cần fork để ghi RDB | Fork, COW, RAM/headroom và I/O |
| Rủi ro latency | Chặn toàn bộ client theo thời gian ghi RDB | Fork stall ngắn, COW và disk pressure vẫn ảnh hưởng p99 |
| Môi trường nên dùng | Lab/cửa sổ bảo trì rất đặc biệt, giải pháp cuối khi fork lỗi | Phương án phổ biến của Redis Open Source cho snapshot thủ công |
| Theo dõi kết quả | Phản hồi lệnh và INFO/log | `INFO persistence`, `LASTSAVE`, log và tệp |
| Redis Cloud/Software | Không mặc định hỗ trợ trực tiếp | Không mặc định hỗ trợ trực tiếp; dùng cơ chế backup của sản phẩm |

### 3.1. Cú pháp

```redis
SAVE
BGSAVE
BGSAVE SCHEDULE
```

`SAVE` là lệnh đồng bộ, có thể trả `OK` sau khi ghi xong hoặc lỗi nếu không thể thực hiện. `BGSAVE` thường trả thông báo như `Background saving started` hoặc `Background saving scheduled` theo ngữ cảnh/phiên bản.

**Không diễn giải `Background saving started` là `snapshot completed`.** Đây chỉ xác nhận Redis đã chấp nhận khởi động tác vụ.

### 3.2. SAVE chặn những gì?

Trong `SAVE`, Redis đang ghi dữ liệu trên main process và không xử lý bình thường các lệnh từ client khác. Một số hệ quả:
- HTTP handler gọi Redis có thể timeout.
- Kết nối mới có thể xếp hàng hoặc bị giới hạn.
- SLA API có thể bị vi phạm nếu snapshot kéo dài.
- Kích thước dataset và tốc độ đĩa quyết định thời gian bị chặn.

Không dùng `SAVE` như lệnh “backup nhanh” trên production chỉ vì nó đơn giản hơn `BGSAVE`.

### 3.3. BGSAVE không hoàn toàn “không ảnh hưởng hiệu năng”

Redis cần thực hiện `fork()`. Trên hệ điều hành/dataset lớn, thao tác fork có thể làm parent tạm ngừng trong thời gian ngắn. Khi child đang ghi, COW và cạnh tranh CPU/I/O vẫn ảnh hưởng Redis. Cần đo `latest_fork_usec`, thời gian bgsave, memory/RSS, p99 latency và cảnh báo.

## 4. Cơ chế BGSAVE: parent, child, tệp tạm và thay thế an toàn

Đường đi khái niệm:

```mermaid
flowchart TD
    A[Client gọi BGSAVE hoặc cấu hình save kích hoạt] --> B[Redis parent kiểm tra có background job xung đột?]
    B -->|Cho phép| C[fork child process]
    B -->|Không cho phép| X[Báo lỗi hoặc schedule tùy trường hợp]
    C --> D[Parent tiếp tục xử lý client]
    C --> E[Child ghi ảnh dữ liệu vào temporary RDB]
    D --> F[Writes mới tạo copy-on-write khi cần]
    E --> G{Ghi thành công?}
    G -->|Có| H[Thay thế RDB cuối bằng tệp mới]
    G -->|Không| I[Giữ RDB trước đó, ghi lỗi và trạng thái thất bại]
    H --> J[INFO/LASTSAVE xác nhận hoàn tất]
```

Một cách diễn giải theo các bước:

1. Redis nhận lệnh `BGSAVE`.
2. Nếu trạng thái cho phép, Redis tạo **child** bằng `fork()` trên nền tảng hỗ trợ.
3. Child có ảnh nhìn dữ liệu ở thời điểm fork theo cơ chế hệ điều hành.
4. Parent tiếp tục nhận/ghi lệnh Redis.
5. Child ghi một tệp RDB **tạm thời**.
6. Nếu ghi thành công, tệp tạm được thay thế thành tệp RDB đích theo cơ chế phù hợp của Redis/hệ điều hành.
7. Redis cập nhật trạng thái, thống kê và mốc thời gian lưu thành công.

### 4.1. Vì sao không ghi đè trực tiếp dump.rdb từ đầu?

Nếu Redis mở thẳng `dump.rdb` và ghi đè từ byte đầu, sự cố giữa chừng có thể phá hỏng **bản snapshot cũ còn tốt**. Bằng cơ chế ghi tệp tạm rồi thay thế khi hoàn tất, Redis tránh để một RDB dở dang bị coi là bản hợp lệ cuối cùng trong các tình huống thông thường.

**Không suy ra** điều này tạo độ bền tuyệt đối trước mọi trường hợp lỗi phần cứng, mất điện, filesystem hoặc sự cố lưu trữ phân tán. Cần backup độc lập và kiểm tra restore.

### 4.2. Ảnh snapshot được xác định khi nào?

Child được fork ở một thời điểm xác định. Snapshot của child về logic đại diện cho trạng thái tại điểm fork đó; write mới do parent xử lý sau đó **không tự xuất hiện** trong snapshot đang ghi.

Điều này giải thích tại sao `BGSAVE` có thể phục vụ truy vấn liên tục mà ảnh RDB vẫn có trạng thái nhất quán: dữ liệu child thấy không phải tập giá trị thay đổi tùy lúc file đang ghi.

### 4.3. Nếu ghi thất bại?

Khi disk full, sai permission hoặc child lỗi, Redis có thể:
- Ghi lỗi vào log.
- Đặt `rdb_last_bgsave_status` thành `err`.
- Không cập nhật `LASTSAVE` cho lần thất bại.
- Giữ RDB cũ nếu snapshot mới chưa thay thế thành công.

Không cố coi `dump.rdb` đang tồn tại là bằng chứng **lần BGSAVE vừa yêu cầu đã thành công**. Nó có thể là bản nhiều giờ trước.

## 5. Copy-on-write (COW): snapshot ở nền vẫn cần RAM

Khi `fork()` tạo child, hệ điều hành không sao chép ngay toàn bộ dataset RAM sang vùng nhớ riêng. Parent và child ban đầu cùng tham chiếu tới các trang vật lý; khi parent hoặc child cần sửa nội dung, hệ điều hành tạo bản sao trang theo **copy-on-write**.

```text
Ngay sau fork:
    Parent ──┐
             ├──> Page A (cùng dữ liệu vật lý)
    Child  ──┘

Sau parent sửa key thuộc Page A:
    Parent ─────> Page A' (bản sao mới)
    Child  ─────> Page A  (ảnh cũ để ghi RDB)
```

### 5.1. Không tính COW theo số byte của key một cách ngây thơ

Một update vài byte có thể làm copy cả trang bộ nhớ. Mức sử dụng thực tế phụ thuộc memory pages, allocator, tần suất write, kích thước dataset và thời gian child tồn tại. Không có công thức cố định “COW = X% dataset” phù hợp mọi ứng dụng.

### 5.2. Ví dụ ước lượng headroom

Giả sử Redis sử dụng 8 GiB dữ liệu đang hoạt động, có nhiều client liên tục cập nhật key lớn trong lúc child ghi RDB. Trong thời gian bgsave, hệ điều hành có thể phải giữ cả phiên bản trang cũ cho child và trang mới cho parent, khiến RSS/physical memory tăng đáng kể.

Do đó cấu hình:
- `maxmemory = 8 GiB` không có nghĩa container 8 GiB RAM đủ an toàn cho BGSAVE.
- Không đặt giới hạn RAM container sát bằng `used_memory` của Redis.
- Cần memory headroom cho COW, page tables, kernel, client buffers, replication/AOF buffers, allocator fragmentation và thao tác fork.
- Khi RAM thiếu, `fork()` có thể thất bại hoặc kernel/container OOM killer có thể dừng tiến trình.

### 5.3. Metric cần theo dõi

Các trường thường hữu ích:

```redis
INFO persistence
INFO memory
INFO stats
```

Quan sát:
- `rdb_last_cow_size`: số byte COW của lần RDB fork gần nhất khi phiên bản có field này.
- `used_memory`, `used_memory_rss` và fragmentation.
- `latest_fork_usec` trong `INFO stats`: thời gian fork gần nhất, tính bằng microseconds.
- Memory limit của VM/container, peak RSS và OOM log ở hệ điều hành.

### 5.4. Transparent Huge Pages và latency

Trên Linux, Transparent Huge Pages (THP) có thể làm COW tốn nhiều tài nguyên hơn trong một số workload. Tài liệu vận hành Redis thường khuyến nghị kiểm tra/cấu hình THP cho môi trường cụ thể. Không sửa kernel settings hoặc overcommit trên production chỉ từ ví dụ bài học; thay đổi OS phải được SRE/DBA kiểm chứng theo loại hệ điều hành và deployment.

## 6. SAVE: hiểu đúng giá trị và giới hạn

`SAVE` được Redis mô tả là lệnh tạo ảnh RDB **đồng bộ**. Trong phần lớn môi trường production, nó không nên được dùng vì chặn mọi client khác. Một tình huống đặc biệt có thể xem xét là khi hệ thống không thể `fork()` tạo child để `BGSAVE`, nhưng operator cần tạo một bản dump gần nhất và có thể chấp nhận downtime.

### 6.1. Không sử dụng SAVE làm health check

Sai:

```text
GET /health → redis SAVE → nếu OK thì Redis khỏe
```

Điều này có thể khiến mọi lần gọi health check **chặn Redis**, đặc biệt nguy hiểm khi load balancer gọi lặp liên tục.

Đúng hơn:
- Health check kiểm tra kết nối và các yếu tố cần thiết bằng lệnh ít tốn tài nguyên.
- Health riêng của persistence đọc `INFO persistence` và cảnh báo.
- Lịch BGSAVE/backup được quản trị bởi job có quyền, không nằm trong request path.

### 6.2. Khi nào SAVE được phép trong lab?

Chỉ trên **instance Redis nhỏ, biệt lập, không phục vụ ứng dụng thật**, người học có thể:
1. Tạo vài key demo.
2. Gọi `SAVE`.
3. Xác minh `OK`.
4. Kiểm tra `LASTSAVE` và `INFO persistence`.

Không tạo hàng triệu key chỉ để “thấy SAVE chậm”; điều đó không cần thiết và có thể ảnh hưởng máy dùng chung.

### 6.3. SAVE và timeout ở client

Nếu client có timeout ngắn trong khi `SAVE` còn đang ghi, phía client có thể báo timeout nhưng Redis có thể tiếp tục `SAVE`. Đừng dùng một exception ở Java như bằng chứng chắc chắn rằng disk chưa được ghi.

## 7. BGSAVE: cách khởi động và theo dõi tác vụ

`BGSAVE` là lựa chọn thông thường để tạo ảnh RDB thủ công trên **Redis Open Source tự quản lý**.

```redis
BGSAVE
```

Phản hồi thường là một thông báo xác nhận đã bắt đầu, không phải nội dung dataset.

### 7.1. Khi đã có background save hoặc AOF rewrite

Redis không muốn chạy đồng thời nhiều background process tiêu tốn tài nguyên đĩa/CPU. Nếu đã có `BGSAVE`, một yêu cầu `BGSAVE` khác có thể trả lỗi. Nếu AOF rewrite đang chạy, Redis cũng có thể từ chối bắt đầu save ngay.

```redis
BGSAVE SCHEDULE
```

Tùy phiên bản Redis, `SCHEDULE` cho phép **đặt lịch BGSAVE tại thời điểm thích hợp**, đặc biệt khi một AOF rewrite đang diễn ra. Lệnh có thể trả thông báo `Background saving scheduled`.

**Quan trọng:** lên lịch không đồng nghĩa:
- Snapshot đã hoàn tất.
- Snapshot sẽ bắt đầu tại một timestamp cụ thể mà ứng dụng chọn.
- Tác vụ không thể thất bại khi thực thi sau đó.
- Cần cho phép nhiều lệnh BGSAVE song song.

### 7.2. BGSAVE không tạo một tệp duy nhất trên mỗi lần gọi

Nhiều lần BGSAVE thành công thông thường cập nhật tệp RDB mục tiêu mà Redis được cấu hình sử dụng. Nếu cần **lưu lịch sử nhiều phiên bản**, một quy trình backup bên ngoài phải sao chép tệp đã hoàn tất vào thư mục/object storage có tên phiên bản, timestamp, checksum và retention riêng.

### 7.3. RDB trong replica và replication

Một replica cũng có trạng thái dữ liệu và cấu hình persistence của chính nó; replication không phải backup. Việc tạo snapshot có thể liên quan cơ chế full synchronization hoặc backup tùy Redis mode, nhưng `BGSAVE` trên một node **không tạo một snapshot nguyên tử toàn cluster**. Trước khi gọi trên replica phải xác minh quyền, cấu hình, replica lag và dữ liệu có phù hợp mục tiêu backup hay không.

## 8. Cấu hình snapshot tự động với save points

Redis Open Source có thể tự động tạo RDB theo số thay đổi và khoảng thời gian. Cú pháp trong cấu hình:

```conf
save 900 1
save 300 10
save 60 10000
```

Ý nghĩa:
- `save 900 1`: nếu ít nhất 1 thay đổi xảy ra trong khoảng tối thiểu 900 giây.
- `save 300 10`: nếu ít nhất 10 thay đổi trong khoảng tối thiểu 300 giây.
- `save 60 10000`: nếu ít nhất 10.000 thay đổi trong khoảng tối thiểu 60 giây.

Các dòng thể hiện **nhiều điều kiện thay thế**, không bắt buộc cả ba điều kiện đồng thời đúng. Redis tự xem xét dirty count, mốc thời gian lần lưu và trạng thái background job để quyết định lúc nào snapshot thích hợp.

Đây là **một bộ ví dụ**, không tuyên bố mọi Redis version/redis.conf đều dùng ba giá trị mặc định này. Luôn kiểm tra cấu hình thực của instance.

### 8.1. Kiểm tra cấu hình mà không thay đổi server

Trên Redis Open Source có quyền:

```redis
CONFIG GET save
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appendonly
CONFIG GET stop-writes-on-bgsave-error
```

Các câu hỏi cần trả lời:
- `save` đang bật với các ngưỡng nào?
- `dir` nằm ở filesystem nào? Có volume bền không?
- `dbfilename` là tên gì? Thường `dump.rdb` nhưng không được giả định.
- `appendonly` có bật không?
- Nếu BGSAVE lỗi, cấu hình có hạn chế write không?
- Các giá trị được đặt qua config file, dòng lệnh hay môi trường managed?

`CONFIG GET` có thể bị ACL/managed Redis chặn. Không tự cấp quyền `CONFIG SET` cho tài khoản ứng dụng.

### 8.2. Thay đổi cấu hình runtime khác cấu hình sau restart

Một thay đổi `CONFIG SET save ...` có thể chỉ tồn tại trong runtime nếu chưa được ghi lại vào file cấu hình/khai báo deployment tương ứng. Môi trường container, Kubernetes, Redis Operator hoặc managed service có thể áp cấu hình qua cơ chế riêng.

**Không chạy `CONFIG SET save ""` trên production trong bài thực hành** vì đó là thao tác có thể tắt snapshot tự động. Mục tiêu bài là hiểu và quan sát, không điều chỉnh cấu hình máy thật.

### 8.3. RDB không bảo đảm snapshot đúng mỗi N giây

Điều kiện `save 60 10000` không có nghĩa sẽ ghi đúng 60.000 ms sau lần ghi cuối. Nó yêu cầu số thay đổi tối thiểu và còn phụ thuộc lịch xử lý background, resource, lỗi fork và hoạt động AOF rewrite. Đừng dùng ngưỡng save như một SLA chính xác tới từng giây nếu chưa có giám sát kiểm chứng.

## 9. Đường dẫn RDB: dir, dbfilename và volume

Thông thường Redis xác định vị trí tệp từ:

```text
<dir>/<dbfilename>
```

Ví dụ nếu:

```conf
dir /var/lib/redis
dbfilename dump.rdb
```

thì tệp đích nằm tại:

```text
/var/lib/redis/dump.rdb
```

**Đây là ví dụ**, đường dẫn thật phụ thuộc OS, container image và cấu hình đang dùng. Nếu Redis không có quyền ghi thư mục, snapshot sẽ thất bại. Nếu path nằm trên ephemeral container filesystem, tệp có thể biến mất khi pod/container bị thay thế.

### 9.1. Đừng mặc định làm việc trong thư mục cài đặt chương trình

Binary Redis có thể ở `/usr/bin/redis-server` trong khi RDB ở một volume riêng. Cần xem đúng `dir` của tiến trình và kiểm tra mount/persistent volume.

### 9.2. Tên tệp tạm và atomic replace

Khi `BGSAVE` đang chạy có thể xuất hiện tệp tạm kiểu `temp-*.rdb`. **Không copy tệp tạm đó như backup hợp lệ.** Chỉ sao chép bản RDB hoàn tất sau khi Redis báo save success và quá trình replace đã xong, hoặc dùng cơ chế snapshot/backup chính thức của sản phẩm.

### 9.3. Backup trên cùng ổ đĩa chưa đạt disaster recovery

Một lịch “mỗi giờ copy dump.rdb sang thư mục khác cùng ổ” không bảo vệ khỏi mất cả ổ. Nên có lớp sao lưu ra hệ thống độc lập (object storage, kho backup, site khác), mã hóa, checksum và quyền truy cập hạn chế.

## 10. Xác minh BGSAVE: phản hồi lệnh không đủ

Lệnh cần biết:

```redis
LASTSAVE
INFO persistence
```

`LASTSAVE` trả **Unix timestamp tính bằng giây** của lần lưu database thành công gần nhất. Dùng `INFO persistence` để xem tiến độ và tình trạng cuối.

### 10.1. Quy trình tối thiểu

1. Đọc `LASTSAVE` và các trường `INFO persistence` trước khi bắt đầu.
2. Gọi `BGSAVE` một lần trong cửa sổ phù hợp.
3. Nếu BGSAVE được chấp nhận, kiểm tra `rdb_bgsave_in_progress` theo chu kỳ với timeout hợp lý.
4. Khi process kết thúc, xem `rdb_last_bgsave_status = ok` (nếu field được phiên bản cung cấp).
5. Xem `LASTSAVE`/`rdb_last_save_time` và log để xác nhận lần save mới.
6. Kiểm tra file/backup copy trong môi trường được phép.
7. Chỉ đánh dấu “backup hoàn tất” sau khi **bản sao độc lập và kiểm thử integrity** đạt yêu cầu.

### 10.2. Các field hữu ích của INFO persistence

| Field | Ý nghĩa thực tế | Lưu ý |
| --- | --- | --- |
| `rdb_bgsave_in_progress` | `1` khi đang BGSAVE, `0` khi không | Không tự nói lần vừa chạy thành công |
| `rdb_last_bgsave_status` | Kết quả gần nhất: `ok`/`err` | Kiểm tra sau khi job kết thúc |
| `rdb_last_bgsave_time_sec` | Thời lượng BGSAVE hoàn tất gần nhất | Thường `-1` trước khi có kết quả |
| `rdb_current_bgsave_time_sec` | Thời gian BGSAVE hiện tại nếu đang chạy | Field/version có thể khác |
| `rdb_changes_since_last_save` | Số thay đổi từ lần lưu gần nhất | Không phải số entry hay byte có thể mất |
| `rdb_last_save_time` | Unix timestamp lần lưu thành công | Đơn vị **giây** |
| `rdb_last_cow_size` | COW của child RDB gần nhất | Đo RAM phát sinh |
| `rdb_saves` | Bộ đếm lần save theo version | Không thay status/error |
| `aof_rewrite_in_progress` | AOF rewrite có đang chạy? | Có thể ảnh hưởng lịch BGSAVE |
| `aof_last_bgrewrite_status` | Kết quả AOF rewrite | Chỉ liên quan khi AOF được bật |

Trường chính xác phụ thuộc Redis version/build/edition. **Không hardcode parser giả định mọi server có đủ tất cả field.**

### 10.3. Vì sao LASTSAVE chưa đủ chứng minh?

`LASTSAVE` có độ phân giải giây, và Redis coi trạng thái DB là đã được lưu thành công khi khởi động theo contract lệnh. Vì vậy:
- Hai lần lưu trong cùng một giây có thể không làm giá trị tăng rõ rệt.
- `LASTSAVE` tăng không tự nói bản backup đã được copy ra nơi khác.
- `LASTSAVE` không phải timestamp “write cuối cùng đã bền vững”.
- Một `BGSAVE` trả lỗi hoặc bị schedule cần được đối soát bằng trạng thái và log, không chỉ so sánh hai số.

### 10.4. Khi nào cần cảnh báo?

Ví dụ điều kiện cảnh báo:
- `rdb_last_bgsave_status = err`.
- `rdb_changes_since_last_save` tăng lớn bất thường và khoảng cách từ save cuối vượt mục tiêu.
- BGSAVE kéo dài hơn budget và `rdb_current_bgsave_time_sec` vượt ngưỡng.
- `latest_fork_usec` tăng gây pause.
- `rdb_last_cow_size` cao sát giới hạn memory.
- Disk gần đầy, IOPS/latency cao, tệp RDB không được copy ra kho backup như kế hoạch.

Cần gắn các metric vào **RPO/RTO và SLO ứng dụng**, không chỉ một ngưỡng toàn cục.

## 11. STOP-WRITES-ON-BGSAVE-ERROR và tình huống mất khả năng ghi

Cấu hình `stop-writes-on-bgsave-error` thường tồn tại để bảo vệ hệ thống tránh tiếp tục nhận write vô hạn khi Redis được yêu cầu tạo RDB nhưng không thể lưu bền.

Ví dụ khi:
- Có cấu hình save points.
- `stop-writes-on-bgsave-error yes`.
- BGSAVE thất bại do hết dung lượng hoặc permission.

Redis có thể bắt đầu từ chối các lệnh ghi (thường hiển thị lỗi `MISCONF` theo nội dung thông báo) cho tới khi vấn đề persistence được giải quyết và snapshot hoạt động trở lại.

### 11.1. Không tắt cơ chế bảo vệ một cách mù quáng

Sai hướng xử lý:

```text
BGSAVE failed → disable stop-writes-on-bgsave-error
               → applications ghi tiếp
               → không khắc phục disk/memory/permissions
```

Điều này che giấu sự cố lưu trữ và có thể kéo dài khoảng dữ liệu không được snapshot. Hướng đúng:
1. Xác định lỗi qua `INFO persistence` và log.
2. Kiểm tra disk space, inode, permissions, mount, memory/fork và AOF rewrite.
3. Sửa nguyên nhân gốc theo quy trình vận hành.
4. Chạy/đợi lần BGSAVE thành công và đối soát trạng thái.
5. Chỉ điều chỉnh policy stop-writes khi có quyết định vận hành phù hợp RPO và rủi ro.

### 11.2. Lỗi đọc vẫn có thể không giống lỗi ghi

Trong trạng thái này, một số lệnh read có thể vẫn chạy, còn write bị từ chối. Ứng dụng cần phân loại lỗi Redis rõ ràng để tránh đánh dấu request ghi là thành công hoặc retry vô hạn làm nghẽn hệ thống.

## 12. SAVE/BGSAVE so với AOF: không phải hai tên của cùng một tính năng

**RDB** ghi snapshot theo thời điểm; **AOF (Append Only File)** ghi log lệnh thay đổi và có thể phát lại để phục hồi dữ liệu.

| Nội dung | RDB snapshot | AOF |
| --- | --- | --- |
| Dữ liệu lưu | Trạng thái dataset tại thời điểm chụp | Chuỗi thao tác thay đổi (và cấu trúc base/incremental tùy version) |
| Lúc mất điện | Có thể mất writes sau snapshot gần nhất | Phụ thuộc `appendfsync` và chính sách lưu |
| Dung lượng | Thường gọn, thuận tiện copy backup | Có overhead của log/rewrite |
| Khôi phục | Nạp tệp RDB | Replay AOF; bản Redis mới có cơ chế multi-part AOF |
| Chi phí khi tạo/cập nhật | Fork và ghi snapshot định kỳ | Ghi append liên tục, rewrite khi cần |
| Cần quan sát | `rdb_last_bgsave_status`, LASTSAVE | `aof_enabled`, rewrite, fsync errors |
| Độc lập với replication? | Có | Có |

### 12.1. RDB không giúp khôi phục mọi write vừa được ACK

Giả sử RDB được tạo ở `10:00`, server nhận nhiều write tới `10:04` và crash ở `10:05`. Nếu chỉ bật RDB, snapshot gần nhất có thể chỉ khôi phục trạng thái `10:00`. Mất các thay đổi sau thời điểm đó là rủi ro theo thiết kế.

### 12.2. Kết hợp RDB và AOF

Redis hỗ trợ bật cả hai. Khi restart trên hệ thống có AOF được cấu hình và hợp lệ, Redis thường **ưu tiên nạp AOF** vì AOF có thể chứa lịch sử write đầy đủ hơn RDB. **Không** giả định đơn giản rằng chỉ copy `dump.rdb` mới vào thư mục Redis rồi restart là dữ liệu sẽ theo RDB nếu AOF còn đang bật.

AOF từ Redis 7 có thể có base RDB/AOF và các incremental files; sao lưu/khôi phục cần tính đầy đủ AOF manifest và các thành phần liên quan, không chỉ một file tên `appendonly.aof` theo hướng dẫn rất cũ.

### 12.3. Không chuyển sang AOF bằng sửa cấu hình rồi restart tùy tiện

Redis có hướng dẫn migration cụ thể khi muốn chuyển một instance đang chạy từ RDB sang AOF. Nếu thay cấu hình trong file nhưng chưa đảm bảo AOF đã được tạo/đồng bộ đúng, restart có thể dẫn tới tải dữ liệu không như mong đợi hoặc mất dữ liệu. Đây là thao tác migration **ngoài phạm vi lab** của bài này.

## 13. RDB, replication, HA và Cluster: bốn khái niệm khác nhau

- **RDB:** ghi dữ liệu tại một thời điểm ra tệp để khôi phục/sao lưu.
- **Replication:** sao chép trạng thái từ primary sang replica, thường có độ trễ và không thay bản backup lịch sử.
- **Failover:** chuyển primary khi node lỗi; không chứng minh toàn bộ write đã được lưu bền trước đó.
- **Redis Cluster:** phân dữ liệu theo hash slots giữa nhiều primary; mỗi node chứa một phần dataset.

### 13.1. Một BGSAVE không snapshot toàn Redis Cluster

Giả sử Cluster có ba primary:

```text
node A: slots 0..5460
node B: slots 5461..10922
node C: slots 10923..16383
```

Gửi `BGSAVE` tới node A chỉ tạo snapshot dữ liệu mà node A quản lý, không khiến B/C cùng ghi snapshot với **một timestamp transaction toàn cục**.

Để backup cluster, cần giải pháp điều phối các shard/nodes, hiểu thời điểm tương quan, replica lag và phương án phục hồi mapping/topology. Chỉ ghép ngẫu nhiên ba `dump.rdb` lấy ở ba thời điểm khác nhau **không tạo một snapshot nhất quán mạnh cho giao dịch xuyên shard**.

### 13.2. Lấy snapshot trên replica có thể giảm ảnh hưởng primary

Một số kiến trúc tạo backup trên replica để tránh ảnh hưởng trực tiếp tới primary. Tuy nhiên:
- Replica có thể chậm hơn primary, nên snapshot có thể không chứa write mới nhất.
- Replica vẫn cần fork/RAM/I/O headroom.
- Full resync hoặc failover có thể xảy ra đúng lúc backup.
- Phải kiểm chứng backup copy và restore, không chỉ xem `role=slave/replica`.

### 13.3. WAIT không thay thế snapshot bền vững

`WAIT` có thể đợi một số replica xác nhận đã nhận write theo ngữ nghĩa lệnh, nhưng **không phải đảm bảo dữ liệu đã được fsync vào tệp RDB trên tất cả node** và không tạo một snapshot backup.

### 13.4. Sentinel cũng không thay RDB

Redis Sentinel giám sát/failover cho Redis replication. Nó không tự tạo lịch sử snapshot hay offsite backups với retention. RDB/AOF/backup vẫn cần kế hoạch riêng.

## 14. RPO và RTO: cách đánh giá snapshot có đáp ứng nghiệp vụ không?

**RPO (Recovery Point Objective)**: mức dữ liệu tối đa chấp nhận mất theo thời gian hoặc trạng thái khi có sự cố.  
**RTO (Recovery Time Objective)**: thời gian tối đa chấp nhận để khôi phục dịch vụ.

Ví dụ:

```text
Cấu hình snapshot thành công mỗi 10 phút
Dịch vụ crash trước snapshot tiếp theo
→ dữ liệu sau snapshot cuối có thể mất, xấp xỉ 10 phút
```

Đây chỉ là mô hình đơn giản; BGSAVE kéo dài, thất bại, không đủ write threshold hoặc backup copy muộn có thể làm RPO thực tế **tệ hơn** lịch dự kiến.

### 14.1. Các workload có RPO khác nhau

| Workload | Ví dụ RPO | Gợi ý kiến trúc |
| --- | --- | --- |
| Cache có thể dựng lại | Có thể chấp nhận mất toàn bộ cache | RDB không bắt buộc |
| Session đăng nhập | Vài phút hoặc ít hơn tùy sản phẩm | Xem TTL, AOF/replica, UX khi mất session |
| Metric/analytics tạm thời | Phụ thuộc tần suất thu thập lại | RDB + lưu nguồn bền ở nơi khác |
| Message queue quan trọng | Mất message có hậu quả cao | AOF, durable upstream/outbox, recovery |
| Thanh toán/sổ cái | Gần như không chấp nhận mất hoặc trùng | Database giao dịch có thẩm quyền; Redis không là nguồn duy nhất |

**Không** dùng RDB snapshots định kỳ như cơ chế duy nhất để bảo đảm không mất dữ liệu tài chính nếu nghiệp vụ yêu cầu từng commit đều bền vững.

### 14.2. Snapshot nhanh nhưng khôi phục chưa chắc nhanh

RDB có thể giúp restart nhanh với nhiều dataset, nhưng RTO còn gồm:
- Thời gian phát hiện sự cố.
- Khôi phục tệp/volume từ nơi backup.
- Tạo VM/container/node.
- Đọc RDB vào RAM và kiểm tra integrity.
- Tái lập Cluster/replication/routing.
- Làm nóng cache, đối soát dữ liệu và mở traffic.

Một bản backup tốt phải được **restore-tested** dưới thời gian mục tiêu.

## 15. Lập quy trình backup: không dừng ở BGSAVE

Quy trình bài bản:

```mermaid
flowchart TD
    A[Xác nhận đúng instance/role và quyền] --> B[Đọc LASTSAVE/INFO]
    B --> C[Yêu cầu BGSAVE trong cửa sổ phù hợp]
    C --> D[Chờ rdb_bgsave_in_progress về 0]
    D --> E{rdb_last_bgsave_status == ok?}
    E -->|Không| X[Incident và không đánh dấu thành công]
    E -->|Có| F[Xác định dir/dbfilename và file đã hoàn tất]
    F --> G[Copy tới vùng staging/backup độc lập]
    G --> H[Checksum, metadata, encryption]
    H --> I[Upload offsite và xác minh đọc lại]
    I --> J[Định kỳ khôi phục vào Redis test]
    J --> K[Đối soát dữ liệu, RTO/RPO và retention]
```

### 15.1. Metadata nên lưu kèm backup

Một bản ghi backup có thể lưu:

```yaml
backupId: redis-rdb-20261129-090000-utc
sourceNode: redis-primary-a
redisVersion: "7.x-example"
rdbFileName: dump.rdb
snapshotCompletedAt: "2026-11-29T09:00:00Z"
backupUploadedAt: "2026-11-29T09:02:00Z"
checksumSha256: "<computed-checksum>"
fileBytes: "<measured-size>"
verification: "restored-to-isolated-test"
```

Đây chỉ là **mẫu metadata trong bài học**, không phải file được tạo, và timestamp/version minh họa. Nên dùng timestamp UTC và tên có thể đối chiếu với job, không đồng nhất tên file với giờ fork nếu không ghi riêng.

### 15.2. Copy đúng thời điểm

Redis thực hiện ghi RDB tạm rồi thay thế khi hoàn tất. Sau khi BGSAVE thành công, việc sao chép **tệp đích hoàn chỉnh** là cách backup phổ biến. Tuy nhiên, nếu tự sao chép trong lúc một BGSAVE mới lại bắt đầu/kết thúc, cần định nghĩa trạng thái và snapshot reference thật cụ thể, tránh nhầm nội dung/version.

Một hệ thống backup có thể dùng snapshot filesystem hoặc cơ chế copy được điều phối. Phải kiểm tra consistency của backup trên đúng filesystem, không chỉ dựa vào tên tệp.

### 15.3. Rotation và offsite

Ví dụ retention:
- Giữ backup theo giờ trong 48 giờ.
- Giữ backup theo ngày 30 ngày.
- Giữ backup theo tuần/tháng theo chính sách.

Đây là ví dụ, không áp dụng cứng cho mọi tổ chức. Nên có:
- Mã hóa khi lưu và truyền.
- Quyền đọc/ghi/xóa phân tách.
- Object versioning/immutability nếu phù hợp.
- Kiểm tra dung lượng và cảnh báo backup trễ.
- Kiểm thử integrity và phục hồi định kỳ.

## 16. Khôi phục RDB an toàn: runbook khái niệm

**Không thực hành thay file RDB đang dùng trên production.** Một quy trình restore phải phù hợp cách Redis được vận hành, version, AOF, Cluster, ACL và ứng dụng.

### 16.1. Trình tự khôi phục vào instance test mới

1. Chọn backup theo RPO yêu cầu, kiểm tra nguồn gốc, timestamp, checksum.
2. Chuẩn bị một Redis test **không dùng chung data directory** với production.
3. Xác nhận version Redis hỗ trợ format RDB của bản backup và các data types/modules liên quan.
4. Tắt Redis test theo đúng quy trình quản trị trước khi thay tệp dữ liệu.
5. Đặt file RDB hợp lệ vào thư mục `dir`, tên `dbfilename` mà instance test cấu hình.
6. Đảm bảo `appendonly`/AOF được xử lý phù hợp để Redis thực sự nạp **RDB mong muốn**, không vô tình ưu tiên bộ AOF khác.
7. Khởi động instance test và quan sát log load.
8. Kiểm tra số key, lấy mẫu key/TTL/type, và đối soát business invariants.
9. Ghi lại thời gian khôi phục và kết quả. Không tự chuyển traffic production.

### 16.2. redis-check-rdb

Redis có công cụ như `redis-check-rdb` để kiểm tra tính hợp lệ/cấu trúc file RDB trong môi trường cho phép. Nó hữu ích cho integrity nhưng **không thay thử nghiệm restore thực sự**: một tệp parse được vẫn có thể thiếu dữ liệu cần thiết hoặc không tương thích ứng dụng.

Không yêu cầu học viên chạy lệnh này trên tệp đang được Redis production ghi đồng thời. Sao chép backup ra nơi kiểm tra độc lập rồi dùng phiên bản công cụ phù hợp.

### 16.3. Đừng copy RDB vào thư mục Redis đang chạy và hy vọng tự load

Redis đang chạy giữ dataset trong RAM. Thay `dump.rdb` trên đĩa **không tự làm Redis đổi dataset đang phục vụ**; có thể khiến thao tác lưu kế tiếp ghi đè file backup hoặc làm rối runbook. Restore cần quá trình có điều phối và kiểm tra.

### 16.4. Không dùng FLUSHALL để “chuẩn bị restore”

Xóa key trong Redis đang chạy để copy RDB là một thao tác phá hủy dữ liệu và **không phải cơ chế nhập snapshot an toàn**. Dùng isolated instance/volume và quy trình chuyên dụng.

## 17. Redis trong container và Kubernetes

Container image Redis thường có một data directory; nhưng filesystem lớp container có thể **không bền** sau khi container bị xóa. Dù `BGSAVE` trả thành công và có `dump.rdb`, việc pod bị thay thế có thể làm mất file nếu volume không được cấu hình đúng.

### 17.1. Cần kiểm tra trong container

- Mount volume bền tại đúng `dir`.
- Pod/container có đủ memory **ngoài dataset** cho fork+COW.
- Disk quota và filesystem permissions.
- Chính sách restart, liveness/readiness và termination grace period.
- Quy trình backup volume/object storage nằm ngoài lifecycle của pod.
- Quyền user Redis bên trong container đọc/ghi được RDB file.
- Cảnh báo `OOMKilled`, disk full và backup stale.

### 17.2. Đừng sử dụng BGSAVE làm preStop hook mặc định

Kubernetes preStop có thời gian hữu hạn. Nếu BGSAVE cần nhiều phút, job có thể chưa xong khi container bị dừng. Bản RDB cũ có thể là thứ duy nhất còn lại.

Để đảm bảo dữ liệu, phải thiết kế graceful shutdown, persistence strategy và backup control plane đúng theo SLO, không chỉ đặt một dòng `BGSAVE` trong lifecycle hook.

## 18. Redis Cloud/Software: không giả định có quyền gọi SAVE/BGSAVE

Theo tài liệu lệnh Redis hiện hành, **`SAVE`, `BGSAVE` và `LASTSAVE` không được hỗ trợ như lệnh trực tiếp trong các deployment Redis Cloud/Redis Software tiêu chuẩn** theo bảng compatibility tương ứng. Managed service có cơ chế backup/snapshot riêng.

Do đó:
- Không thử cấp thêm `+@admin` để buộc lệnh chạy nếu sản phẩm không hỗ trợ.
- Không tự dùng `CONFIG SET dir` hay truy cập filesystem managed.
- Tra cứu lịch backup/retention, point-in-time restore, export RDB, SLA và API quản trị của **nhà cung cấp**.
- Không suy ra từ một lệnh tương thích RESP thông thường rằng mọi command quản trị Redis Open Source đều khả dụng.

**Bài thực hành trực tiếp `SAVE`/`BGSAVE` dành cho Redis Open Source self-managed hoặc Redis lab có quyền phù hợp.**

## 19. Java Jedis: công cụ quan sát BGSAVE, không nằm trên hot path

Ứng dụng Java bình thường **không nên** gọi `SAVE`/`BGSAVE` từ HTTP business request. Nếu tổ chức có một job quản trị được cấp quyền và chạy Redis Open Source, Jedis có thể gửi `BGSAVE` và đọc trạng thái.

API cơ bản được trình bày theo Jedis phổ biến; tên overload/return type có thể khác theo phiên bản client, nên kiểm tra dependency thực tế trước khi chạy.

```java
import java.util.HashMap;
import java.util.Map;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class RedisRdbStatus {
    private final JedisPool pool;

    public RedisRdbStatus(JedisPool pool) {
        this.pool = pool;
    }

    public Map<String, String> snapshotInfo() {
        try (Jedis jedis = pool.getResource()) {
            return parseInfo(jedis.info("persistence"));
        }
    }

    public long lastSuccessfulSaveUnixSeconds() {
        try (Jedis jedis = pool.getResource()) {
            return jedis.lastsave();
        }
    }

    // Chỉ gọi từ job quản trị sau khi đã kiểm tra quyền và
    // tác động đến CPU, I/O, RAM và lịch AOF rewrite.
    public String requestBackgroundSave() {
        try (Jedis jedis = pool.getResource()) {
            return jedis.bgsave(); // BẮT ĐẦU/SCHEDULE, chưa phải completed.
        }
    }

    private static Map<String, String> parseInfo(String info) {
        Map<String, String> out = new HashMap<>();
        if (info == null) return out;
        for (String line : info.split("\\r?\\n")) {
            if (line.isEmpty() || line.startsWith("#")) continue;
            int sep = line.indexOf(':');
            if (sep < 0) continue;
            out.put(line.substring(0, sep).trim(),
                    line.substring(sep + 1).trim());
        }
        return out;
    }
}
```

Đoạn code chỉ minh họa đọc status và khởi động BGSAVE; chưa quản lý:
- Quyền Redis ACL/TLS, secret rotation.
- Redis Cluster/replica routing.
- Deadline, rate limit, leader election cho cron job.
- Trạng thái đã có BGSAVE/AOF rewrite.
- Poll tới khi hoàn tất, kiểm tra status và copy RDB offsite.
- Handling timeout/connection failover và notification failure.

### 19.1. Không trả thành công chỉ vì jedis.bgsave() trả

Sai:

```java
jedis.bgsave();
return "BACKUP_SUCCESS"; // SAI: child có thể vẫn đang ghi.
```

Đúng về ý tưởng:

```text
reply = bgsave()
if reply == accepted/scheduled:
    mark JOB_STARTED
poll INFO persistence with bounded deadline:
    if rdb_bgsave_in_progress == 0:
        if rdb_last_bgsave_status == ok AND
           observed save belongs to requested attempt:
            proceed to copy/checksum/restore-test
        else:
            mark JOB_FAILED
```

Trong môi trường có nhiều actor cùng gọi BGSAVE, không thể dựa duy nhất vào status gần nhất nếu không có correlation/job ownership và mốc bắt đầu. Hãy dùng một backup coordinator được phép thay vì cho nhiều service tự kích hoạt cùng lúc.

### 19.2. Timeout và kết quả không rõ

Nếu Jedis bị timeout sau khi gửi `BGSAVE`, Redis có thể đã chấp nhận tác vụ nhưng response bị mất. Không tự lặp vô hạn `BGSAVE`; kiểm tra `INFO persistence`, log và lịch backup rồi xác định nên đợi hay retry.

## 20. Case study: 20 GiB RAM, BGSAVE trong giờ cao điểm

Một dịch vụ có:
- Dataset Redis `used_memory` khoảng 20 GiB.
- Giới hạn container 24 GiB.
- Write-heavy workload cập nhật dữ liệu trong RAM liên tục.
- Thời gian BGSAVE 70 giây trên ổ đĩa hiện tại.
- Cron gọi BGSAVE đúng giờ traffic tăng.

### 20.1. Vấn đề

`fork()` có thể tạo pause, child giữ ảnh dữ liệu cũ; trong 70 giây parent sửa nhiều trang nên COW làm RSS tăng. Mức headroom 4 GiB **có thể không đủ** cho peak RSS, dẫn đến OOM kill/fork failure. Đồng thời I/O ghi RDB có thể làm API p99 tăng.

### 20.2. Chẩn đoán

Thu thập:
- `rdb_last_cow_size` và peak RSS.
- `latest_fork_usec`.
- `rdb_last_bgsave_time_sec`.
- `rdb_last_bgsave_status`.
- Host/container memory/OOM events.
- Disk throughput, fsync/disk latency và `INFO persistence`.
- QPS/write throughput trước, trong và sau snapshot.

### 20.3. Các hướng khắc phục

- Cấp memory headroom đủ cho worst-case COW + overhead.
- Tránh giờ write peak cho backup chủ động.
- Tăng I/O capacity hoặc điều chỉnh hạ tầng lưu trữ.
- Giảm kích thước dataset hoặc tách namespace/shard phù hợp.
- Cân nhắc backup từ replica nếu đáp ứng replication lag/RPO.
- Đánh giá chiến lược AOF/RDB theo RPO thay vì cứ tăng tần suất BGSAVE.
- Diễn tập failure và xác nhận phục hồi từ bản backup độc lập.

**Không có kết luận** rằng chỉ tăng CPU/RAM là đủ; phải đo tình trạng thật và so với mục tiêu RPO/RTO.

## 21. Case study: BGSAVE thất bại vì disk full

Tình huống:
1. Snapshot trước đó đã thành công.
2. Dataset tăng và tệp RDB mới cần thêm nhiều dung lượng.
3. Disk gần đầy, child không tạo/ghi xong tệp tạm.
4. `rdb_last_bgsave_status` báo `err`, log nêu lỗi ghi.
5. Khi `stop-writes-on-bgsave-error yes` và save points được yêu cầu, writer có thể nhận `MISCONF`.

Runbook:

1. **Không** gắn nhãn “Redis mất dữ liệu” chỉ vì BGSAVE lỗi; dữ liệu RAM có thể vẫn còn.
2. Xác định node, disk mount, free space/inode và chính sách retention.
3. Kiểm tra có tồn tại RDB hoàn chỉnh cũ hay không.
4. Không xóa tệp đang được Redis dùng hoặc xóa RDB cuối cùng tốt nhất một cách vội vàng.
5. Mở rộng đĩa/khôi phục permission hoặc xử lý log/backup cũ theo phê duyệt.
6. Thử BGSAVE theo cửa sổ được phép và quan sát success.
7. Sao chép bản snapshot mới vào kho backup và kiểm thử restore.
8. Cập nhật cảnh báo dung lượng và lịch rotate.

Cần phân biệt **disk full cho RDB** với **RAM OOM/fork failure**; cùng báo snapshot lỗi nhưng hướng khắc phục khác nhau.

## 22. Case study: có RDB nhưng restore ra dữ liệu cũ

Sự kiện:
- Snapshot gần nhất của `orders:cache` tạo lúc 09:00.
- Ứng dụng ghi thêm dữ liệu tới 09:08.
- Redis crash lúc 09:09, chỉ có RDB, không có AOF.
- Redis khởi động lại và đọc tệp snapshot lúc 09:00.

Khi đó, dữ liệu từ 09:00–09:09 có thể không còn. **Đây không phải lỗi SAVE/BGSAVE** nếu sản phẩm đã chấp nhận mô hình snapshot theo chu kỳ; đó là RPO thực tế của thiết kế.

Nếu ứng dụng cần replay 9 phút đó, phải có nguồn sự thật, AOF, log thay đổi, outbox hoặc cơ chế dữ liệu bền khác. Đừng chỉ đổ lỗi “Redis không ghi đủ” khi không có yêu cầu durable write đã được triển khai.

### 22.1. Cache có thể dựng lại khác queue có trách nhiệm

Nếu Redis chỉ cache kết quả từ database, khôi phục về bản cũ có thể được xử lý bằng invalidation/rebuild. Nếu Redis là nơi **duy nhất** giữ các message quan trọng, mất write có thể gây mất công việc vĩnh viễn. Cần đánh giá data ownership trước khi chọn persistence.

## 23. Thực hành an toàn: quan sát BGSAVE trên Redis test

**Điều kiện bắt buộc:** Redis Open Source self-managed **riêng cho thực hành**, không có dữ liệu thật, người học được phép gọi lệnh quản trị snapshot, có thư mục lưu RDB bền phù hợp. Không thực thi `SAVE`/`BGSAVE` trên Redis dùng chung hoặc production chỉ để học.

### 23.1. Kiểm tra version và cấu hình

```redis
PING
INFO server
CONFIG GET save
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appendonly
CONFIG GET stop-writes-on-bgsave-error
```

Ghi kết quả ra ghi chú cá nhân:
- Redis version.
- Đường dẫn RDB.
- Các save points hiện hành.
- AOF đang bật hay tắt.
- Cấu hình khi snapshot lỗi.

Nếu nhận `NOPERM` hoặc command không được hỗ trợ ở sản phẩm, **dừng bài thực hành**. Không cấp quyền tự động hoặc ép managed service chạy lệnh bị chặn.

### 23.2. Tạo vài key minh họa

```redis
SET lab:rdb:002:counter 10
HSET lab:rdb:002:user:17 name demo score 42
SADD lab:rdb:002:tags red blue green
EXPIRE lab:rdb:002:user:17 7200
GET lab:rdb:002:counter
TTL lab:rdb:002:user:17
```

Không tạo tập dữ liệu lớn; mục tiêu là kiểm chứng snapshot và xác minh status, không benchmark throughput disk.

### 23.3. Ghi trạng thái trước khi BGSAVE

```redis
LASTSAVE
INFO persistence
```

Ghi lại:
- `LASTSAVE` hiện tại.
- `rdb_bgsave_in_progress`.
- `rdb_last_bgsave_status`.
- `rdb_changes_since_last_save`.

Không cần cố làm giá trị LASTSAVE khác nhiều nếu Redis vừa tự lưu theo schedule.

### 23.4. Gọi BGSAVE

```redis
BGSAVE
```

Nếu tác vụ đã có hoặc AOF rewrite đang chạy, **không liên tục gửi lại lệnh**. Kiểm tra trạng thái và chờ background task hiện hành kết thúc hoặc dùng quy trình được phép cho `BGSAVE SCHEDULE` theo phiên bản.

Đừng khẳng định snapshot thành công ngay khi CLI trả `Background saving started`.

### 23.5. Kiểm tra trạng thái sau BGSAVE

```redis
INFO persistence
LASTSAVE
```

Kiểm tra:
- `rdb_bgsave_in_progress` đã trở về `0`.
- `rdb_last_bgsave_status` thành `ok`.
- LASTSAVE/rdb_last_save_time phản ánh lần lưu hợp lệ.
- Không có lỗi trong Redis log.

Vì dataset rất nhỏ, BGSAVE có thể kết thúc quá nhanh để người học quan sát trạng thái `in_progress = 1`; đây không phải lỗi.

### 23.6. Kiểm chứng trạng thái sau snapshot không tự vào RDB cũ

Sau khi BGSAVE thành công:

```redis
INCRBY lab:rdb:002:counter 5
GET lab:rdb:002:counter
```

Redis trả 15 trong RAM. Tuy nhiên, **không được tự restart Redis để thử mất 5 đơn vị** trong một instance không hoàn toàn biệt lập. Snapshot kế tiếp/tự động có thể đã lưu giá trị mới; muốn minh họa khôi phục bản cũ, dùng bản sao RDB chụp có version và restore vào **một Redis lab thứ hai** theo runbook.

### 23.7. Quan sát SAVE chỉ trong lab nhỏ

```redis
SAVE
LASTSAVE
```

Đây là bước **tùy chọn** chỉ dành cho **instance rất nhỏ, riêng biệt** không phục vụ người dùng. `SAVE` chặn xử lý client khác đến khi ghi xong, nhưng lab chỉ vài key có thể không thấy độ trễ rõ rệt. Không tăng dữ liệu thành hàng triệu key để “đo blocking”.

Nếu chính sách phòng lab không cho phép lệnh quản trị `SAVE`, có thể bỏ bước này; phần hiểu sự khác nhau vẫn hoàn chỉnh.

### 23.8. Kiểm tra file RDB ở host/container

Dùng quyền quản trị hệ thống dành cho **Redis lab** để xác nhận:
- File ở đúng `dir/dbfilename`.
- Dung lượng và thời gian sửa đổi phù hợp.
- Tệp mới là RDB hoàn chỉnh, không phải `temp-*.rdb`.
- Có thể copy tới thư mục backup lab và tính checksum.
- Có thể restore bản sao này vào instance lab độc lập.

Không truy cập filesystem của Redis Cloud/Software theo đường dẫn giả định và không đưa dump chứa dữ liệu nhạy cảm lên dịch vụ công khai.

### 23.9. Dọn chỉ key demo trong Redis lab

```redis
UNLINK lab:rdb:002:counter
UNLINK lab:rdb:002:user:17
UNLINK lab:rdb:002:tags
UNLINK lab:rdb:002:product:101
UNLINK lab:rdb:002:account:7
UNLINK lab:rdb:002:categories
UNLINK lab:rdb:002:events
```

**Lưu ý:** dọn key trong RAM **không xóa các giá trị đã chụp trong tệp backup RDB cũ**. Nếu backup chứa dữ liệu nhạy cảm hoặc lab dùng chung, áp retention/cleanup có kiểm soát. Không dùng `FLUSHDB`/`FLUSHALL` và không xóa tệp RDB sản xuất.

## 24. Bài tập phân tích: ba tình huống quyết định

### Tình huống A: Redis 16 GiB RAM, ghi liên tục, cần RPO 30 giây

Câu hỏi:
1. Chỉ dùng RDB save point mỗi 5 phút có đáp ứng RPO không?
2. Tăng tần suất BGSAVE có làm hết rủi ro mất dữ liệu không?
3. Đâu là chi phí tài nguyên cần đo?

Gợi ý: không; tăng tần suất cũng có giới hạn fork/COW/I/O và snapshot gap. Cần đánh giá AOF/fsync cùng nguồn dữ liệu bền và replication/backup theo mục tiêu, không chỉ đổi `save`.

### Tình huống B: LASTSAVE hôm nay nhưng không có bản backup offsite

Câu hỏi:
1. Có thể tuyên bố đã có disaster recovery backup không?
2. Nếu mất cả ổ Redis thì sao?
3. Cần thêm công đoạn nào?

Gợi ý: không. Cần copy bản hoàn tất, checksum, offsite, retention và thử restore.

### Tình huống C: BGSAVE trả OK, không tạo RDB mới

Câu hỏi:
1. “OK” nói lên điều gì?
2. Cần kiểm tra những field nào?
3. Khi nào ghi nhận job thất bại?

Gợi ý: BGSAVE accepted/scheduled, chưa hoàn tất; xem in-progress, last status, LASTSAVE, log và file, đánh failed nếu không có snapshot mới thành công trong deadline.

## 25. Câu hỏi tự kiểm tra

**Câu 1.** RDB lưu những gì và vì sao gọi nó là point-in-time snapshot?

**Câu 2.** Vì sao `SAVE` có thể làm các client khác timeout? Trong production nên ưu tiên gì?

**Câu 3.** `BGSAVE` trả `Background saving started` có nghĩa dump.rdb mới đã sẵn sàng sao chép không?

**Câu 4.** Vai trò của tiến trình parent và child sau `fork()` là gì? Write sau fork có xuất hiện trong RDB của lần đó không?

**Câu 5.** Copy-on-write là gì? Tại sao RAM container chỉ nhỉnh hơn `used_memory` có thể chưa đủ cho BGSAVE?

**Câu 6.** Redis tạo tệp tạm và thay thế RDB cũ khi ghi thành công có ích gì?

**Câu 7.** `LASTSAVE` trả thời gian theo đơn vị nào? Vì sao không chỉ dựa vào LASTSAVE để xác nhận cả backup pipeline?

**Câu 8.** Ba field `rdb_bgsave_in_progress`, `rdb_last_bgsave_status` và `rdb_changes_since_last_save` trả lời những câu hỏi gì?

**Câu 9.** `save 60 1000` có nghĩa cứ 60 giây chắc chắn chụp RDB bất kể thay đổi nào không?

**Câu 10.** `BGSAVE SCHEDULE` giúp trường hợp gì? Tại sao scheduled không đồng nghĩa complete?

**Câu 11.** `stop-writes-on-bgsave-error yes` có thể gây điều gì khi disk full và save points đang bật?

**Câu 12.** RDB khác AOF thế nào về phạm vi dữ liệu và thời điểm có thể mất write?

**Câu 13.** Khi cả AOF và RDB bật, Redis thường ưu tiên nguồn nào để phục hồi và vì sao?

**Câu 14.** `dir` và `dbfilename` liên quan gì tới file snapshot? Docker/Kubernetes làm nảy sinh rủi ro gì?

**Câu 15.** Tại sao `BGSAVE` một lần trên node A của Cluster không tạo một snapshot nguyên tử cho các node B/C?

**Câu 16.** Vì sao replication/replica không thay thế backup offsite có lịch sử phiên bản?

**Câu 17.** Nếu sản phẩm yêu cầu RPO gần 0, RDB mỗi 5 phút có phù hợp làm nguồn dữ liệu duy nhất không?

**Câu 18.** Một tệp RDB copy được nhưng restore thất bại do phiên bản/data type, có đủ tiêu chí “backup thành công” không?

**Câu 19.** Vì sao không đưa `SAVE` vào health check của API Java?

**Câu 20.** Nếu Java gặp timeout ngay sau khi gọi `BGSAVE`, nên retry vô điều kiện hay kiểm tra trạng thái?

**Câu 21.** Sau khi dọn key lab bằng `UNLINK`, RDB backup cũ có tự xóa giá trị của các key đó không?

**Câu 22.** Một instance có BGSAVE thành công lúc 10:00 rồi ghi đến 10:05 mới crash. Có thể mất những thay đổi nào nếu chỉ dùng RDB?

**Câu 23.** Vì sao `SAVE`/`BGSAVE` có thể bị từ chối trên Redis Cloud/Software dù `GET`/`SET` vẫn hoạt động?

**Câu 24.** Nêu tối thiểu bốn metric hoặc log cần theo dõi khi backup job liên tục thất bại.

### Đáp án gợi ý

1. Dữ liệu và metadata cần khôi phục tại một thời điểm; không giữ lịch sử từng write.
2. SAVE ghi đồng bộ, chặn main process; dùng BGSAVE trên OSS khi phù hợp.
3. Không; chỉ bắt đầu tác vụ, kiểm tra INFO/LASTSAVE.
4. Parent phục vụ lệnh, child ghi ảnh cũ; write sau fork không nằm trong ảnh đó.
5. Fork dùng trang chung, write tạo bản sao; RSS/COW có thể tăng rất lớn.
6. Tránh ghi dở làm phá hỏng trực tiếp RDB hoàn chỉnh trước đó.
7. Unix giây; chưa xác nhận copy/checksum/restore.
8. Đang chạy, kết quả gần nhất, và số thay đổi từ lần save thành công.
9. Không; cần ít nhất 1000 thay đổi và điều kiện lịch xử lý.
10. Xếp lịch khi tác vụ nền xung đột, đặc biệt AOF rewrite; tác vụ sau đó vẫn có thể thất bại.
11. Redis có thể từ chối write với lỗi MISCONF tới khi persistence được khôi phục.
12. RDB snapshot theo kỳ; AOF log write với fsync policy và rewrite.
13. Thường ưu tiên AOF vì phản ánh write gần hơn.
14. Vị trí/tên file; container ephemeral volume có thể mất file sau restart/recreate.
15. Mỗi node lưu một phần slots, không có global transaction snapshot.
16. Replica sao chép lỗi/xóa nhầm, không có lịch sử offsite độc lập.
17. Không đủ; cần thiết kế durability và source of truth khác.
18. Không; phải thử restore/correctness.
19. Chặn Redis dưới tải, gây downtime và timeout.
20. Kiểm tra INFO/backup job trước khi cân nhắc retry.
21. Không; backup snapshot là ảnh lịch sử đã ghi.
22. Có thể mất writes sau snapshot t0, tùy AOF và cơ chế khác.
23. Managed product điều phối backup qua control plane và giới hạn lệnh admin.
24. `rdb_last_bgsave_status`, `rdb_last_bgsave_time_sec`, `latest_fork_usec`, disk/OOM/log, backup copy status.

## 26. Checklist vận hành trước khi dùng RDB trong production

| Nhóm | Câu hỏi cần xác minh | Bằng chứng |
| --- | --- | --- |
| Phiên bản/edition | OSS tự quản lý hay managed product? | `INFO server`/control plane |
| RPO/RTO | Mất tối đa bao lâu, phục hồi trong bao lâu? | SLO và drill |
| RDB schedule | Save points, giờ backup, dirty threshold? | `CONFIG GET save` |
| Khả năng thực thi | Admin quyền `BGSAVE`, không gọi từ business API | ACL/job ownership |
| Ảnh chụp thành công | In-progress về 0, status ok, LASTSAVE/đối soát | `INFO persistence` và Redis logs |
| Bản sao độc lập | File đã copy và checksum khớp? | Job metadata, object storage |
| Restore | Đã nạp RDB vào lab với đúng version/data types? | Restore test report |
| RAM | Có headroom cho fork+COW? | `rdb_last_cow_size`, peak RSS |
| CPU/latency | Fork pause/p99 trong giới hạn? | `latest_fork_usec`, application tracing |
| Đĩa | Free space, inode, IOPS, permission? | Host/volume metrics |
| AOF | Có bật không và được nạp khi restart thế nào? | `CONFIG GET appendonly`, AOF metrics |
| Cluster | Snapshot đủ shards, topology mapping, replica lag? | Cluster backup runbook |
| Container | Volume persistent đúng `dir`, không OOM? | Mount/limit kiểm chứng |
| Bảo mật | Backup chứa dữ liệu nhạy cảm được mã hóa/ACL? | Key management/audit |
| Retention | Có giữ backup theo lịch và xóa an toàn? | Backup policy |
| Incident | BGSAVE failed/MISCONF có runbook? | Drill, cảnh báo |
| Deployment | Không đổi config đột ngột gây RDB/AOF mismatch | Change review |

## 27. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Khả năng | Hành động |
| --- | --- | --- |
| `SAVE` khiến Redis timeout | Ghi đồng bộ trên main process | Không chạy trên production; dùng BGSAVE phù hợp |
| `BGSAVE` trả started nhưng LASTSAVE cũ | Child chưa xong hoặc thất bại | `INFO persistence`, log, đợi hoặc điều tra |
| `rdb_last_bgsave_status = err` | Disk, permission, OOM/fork hoặc filesystem | Kiểm tra log/host; không tuyên bố backup thành công |
| `Background save already in progress` | Có job đang chạy | Đợi job; không spam BGSAVE |
| AOF rewrite xung đột | Redis không chạy hai tác vụ nặng đồng thời | Theo dõi AOF, cân nhắc SCHEDULE |
| `MISCONF` khi write | `stop-writes-on-bgsave-error` và save thất bại | Khắc phục persistence, không tắt cảnh báo mù |
| Không thấy tệp `dump.rdb` | `dir/dbfilename` khác, container mount khác | Đọc config thật, không đoán đường dẫn |
| RDB file nhỏ hơn kỳ vọng | Dữ liệu thực/encoding/compression khác | So sánh DBSIZE, key types, kiểm tra restore |
| RDB restore thiếu write gần nhất | Snapshot cũ, chỉ dùng RDB | Đối chiếu RPO, AOF/source of truth |
| Restore đọc dữ liệu không mong muốn | AOF ưu tiên khi restart, sai file/volume | Kiểm tra startup config và log |
| BGSAVE có p99 spike | Fork stall hoặc disk/COW pressure | `latest_fork_usec`, disk, RSS, SLO |
| Redis bị OOMKill khi BGSAVE | Không đủ memory headroom/COW | Tăng headroom, đo peak, đổi lịch/kiến trúc |
| Backup trên cùng volume mất hết | Hỏng volume/host | Offsite, immutable backup, restore drill |
| Cluster snapshot thiếu key | Chỉ backup một primary | Điều phối đủ shard, mapping slots |
| Cloud trả unknown/unsupported command | Managed service không hỗ trợ SAVE/BGSAVE | Dùng backup API/control plane nhà cung cấp |
| BGSAVE thành công nhưng không có backup mới | Chưa copy ra kho riêng | Hoàn thiện pipeline và checksum |
| Health check gọi SAVE | Thiết kế vận hành sai | Chỉ đọc health/persistence metrics |

## Tài liệu tham khảo

- [Redis persistence — RDB, AOF, fork, backup và restore](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis SAVE — snapshot đồng bộ và ảnh hưởng blocking](https://redis.io/docs/latest/commands/save/)
- [Redis BGSAVE — background snapshot, SCHEDULE và giới hạn](https://redis.io/docs/latest/commands/bgsave/)
- [Redis LASTSAVE — thời gian lưu thành công gần nhất](https://redis.io/docs/latest/commands/lastsave/)
- [Redis INFO — persistence/memory/stats metrics](https://redis.io/docs/latest/commands/info/)
- [Redis CONFIG GET — kiểm tra các thiết lập hiện hành](https://redis.io/docs/latest/commands/config-get/)
- [Redis CONFIG SET — lưu ý khi thay cấu hình runtime](https://redis.io/docs/latest/commands/config-set/)
- [Redis Redis CLI — tương tác và quản trị cơ bản](https://redis.io/docs/latest/develop/tools/cli/)
- [Redis Cluster specification — hash slots và các giới hạn của cluster](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis replication — role, replica lag và sync](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis Jedis — Java client kết nối và lệnh quản trị](https://redis.io/docs/latest/develop/clients/jedis/)
- [Redis administration — bảo vệ instance và persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/admin/)
- [Redis Cloud backup and restore — quản lý bản backup theo sản phẩm](https://redis.io/docs/latest/operate/rc/databases/back-up-data/)

**Ghi nhớ:** `SAVE` ghi RDB **đồng bộ và chặn client**, còn `BGSAVE` dùng **fork/child process** để ghi ảnh chụp ở nền, nhưng vẫn có chi phí fork, copy-on-write và I/O. Phản hồi `BGSAVE` chỉ xác nhận **bắt đầu hoặc lên lịch**; cần `INFO persistence`, `LASTSAVE`, log và bản backup đã được kiểm tra để kết luận thành công. RDB luôn có **khoảng mất dữ liệu tiềm tàng sau snapshot**, không thay AOF, transaction nghiệp vụ hay bản sao offsite. Một giải pháp persistence chỉ đáng tin khi có **RPO/RTO, headroom, monitoring và diễn tập restore** phù hợp.
