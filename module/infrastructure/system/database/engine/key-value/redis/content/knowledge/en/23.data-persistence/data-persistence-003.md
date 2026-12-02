# Lịch tạo RDB và điều kiện lỗi ghi dữ liệu trong Redis

## 1. Mục tiêu và ngữ cảnh

Redis là hệ thống dữ liệu chủ yếu phục vụ thao tác trên bộ nhớ, nhưng dữ liệu trong RAM có thể mất khi process dừng, máy chủ lỗi hoặc mất điện. **RDB (Redis Database snapshot)** là một trong những cơ chế Redis dùng để lưu trạng thái dữ liệu ra đĩa. Redis có thể tạo RDB thủ công, hoặc tự động dựa trên **thời gian đã trôi qua và số thay đổi dữ liệu**.

Một vấn đề vận hành quan trọng là: **nếu Redis được cấu hình tạo RDB nhưng lần lưu gần nhất thất bại thì điều gì xảy ra với các lệnh ghi?** Với cấu hình bảo vệ mặc định thường gặp `stop-writes-on-bgsave-error yes`, Redis có thể **từ chối những lệnh có khả năng sửa dữ liệu** và trả lỗi `MISCONF` để cảnh báo rằng việc ghi bền đang gặp vấn đề.

Bài thuộc chương **Lưu trữ bền vững** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Bài kết nối RDB với vận hành cache, giao dịch, replication, clustering, Java client và chẩn đoán hiệu năng.

Sau bài học, bạn có thể:

1. Giải thích RDB snapshot là gì, lúc nào snapshot được bắt đầu và dữ liệu nào nằm trong snapshot.
2. Viết và diễn giải các quy tắc `save <seconds> <changes>`, gồm nhiều quy tắc và `save ""`.
3. Phân biệt `SAVE`, `BGSAVE`, `BGSAVE SCHEDULE`, `LASTSAVE` và `INFO persistence`.
4. Nhận diện các nguyên nhân lưu RDB thất bại: hết đĩa, sai quyền, `fork()` lỗi, thiếu bộ nhớ hoặc lỗi hệ thống file.
5. Hiểu khi nào Redis trả `MISCONF` và vì sao **không nên vội tắt `stop-writes-on-bgsave-error`** để “chữa” production.
6. Đọc chỉ số và log để xác định snapshot đã thành công, đang chạy, bị lên lịch hay lỗi.
7. Xây dựng runbook xử lý sự cố và giám sát từ Java một cách an toàn.
8. Phân biệt RDB với AOF, replication và backup, đồng thời nêu được giới hạn RPO/RTO.

> **Quy tắc an toàn:** mọi lệnh `CONFIG SET`, `CONFIG REWRITE`, `SAVE`, `BGSAVE` hoặc thay đổi quyền/đĩa trong bài phải được đánh giá theo quyền vận hành. Không chạy lệnh làm hỏng persistence, tắt cơ chế bảo vệ ghi hoặc xóa RDB trên Redis production chỉ để tái hiện lỗi.

## 2. Redis lưu dữ liệu ở đâu và RDB đóng vai trò gì?

Để trả lời truy vấn nhanh, Redis chủ yếu thao tác với dữ liệu trong RAM. Cơ chế persistence cho phép một trạng thái dữ liệu được lưu trên ổ đĩa để phục hồi khi restart.

```text
                     Ứng dụng Java
                          |
                      SET / HSET /
                    ZADD / XADD ...
                          |
                          v
                  +----------------+
                  | Redis in-memory|
                  | dataset hiện tại|
                  +----------------+
                          |
        Quy tắc save hoặc BGSAVE thủ công
                          |
                          v
                 Fork tiến trình con
                          |
                Snapshot trạng thái
                  ở thời điểm fork
                          |
                          v
               File RDB tạm trên đĩa
                          |
                  Ghi hoàn tất
                          |
                          v
            Thay thế RDB cũ bằng RDB mới
```

Một RDB file thường có tên như `dump.rdb`, phụ thuộc các cấu hình `dbfilename` và `dir`. Nó biểu diễn **một ảnh chụp dữ liệu tại một thời điểm**. Không phải một log chứa riêng từng thay đổi được ghi sau snapshot.

### 2.1. Dữ liệu ghi sau khi BGSAVE bắt đầu có vào file vừa tạo không?

Về bản chất, **không**: RDB được dựng từ trạng thái dataset ở thời điểm snapshot bắt đầu, dựa trên cơ chế `fork()` và copy-on-write. Parent Redis tiếp tục nhận lệnh và có thể thay đổi dữ liệu, nhưng child ghi trạng thái snapshot mà nó nhìn thấy.

Ví dụ:

```text
10:00:00  SET account:balance 100
10:00:05  BGSAVE bắt đầu, child có snapshot balance=100
10:00:06  SET account:balance 150  (parent đã đổi RAM)
10:00:11  BGSAVE thành công

File RDB từ lần BGSAVE này:
   account:balance = 100

Redis đang chạy ở RAM:
   account:balance = 150
```

Nếu Redis crash ngay sau 10:00:11 và chỉ phục hồi từ RDB vừa tạo, cập nhật `150` có thể mất. **Lệnh SET trả OK không có nghĩa dữ liệu ấy đã nằm trong RDB.**

### 2.2. Một snapshot không đồng nghĩa không thể mất dữ liệu

RDB giúp phục hồi về một trạng thái đã lưu thành công. Nhưng nó không ghi mọi mutation ngay tức thời, do đó các thay đổi **sau snapshot gần nhất** có thể mất khi sự cố xảy ra.

Trong yêu cầu nghiệp vụ, nên phân biệt:

- **RPO (Recovery Point Objective):** chấp nhận mất dữ liệu tối đa trong khoảng nào.
- **RTO (Recovery Time Objective):** cần khôi phục dịch vụ trong bao lâu.
- **Persistence:** dữ liệu được ghi xuống phương tiện lưu trữ theo cơ chế nào.
- **Backup:** bản sao có thể khôi phục ở vị trí/định dạng thích hợp, tách khỏi rủi ro của hệ thống nguồn.
- **Replication:** bản sao dữ liệu giữa các Redis instance, không tự bảo đảm không mất ghi đã được ACK khi failover bất đồng bộ.

RDB là một phần của chiến lược bền vững; nó **không tự thay thế** AOF, backup, replication hoặc quy trình khôi phục đã diễn tập.

## 3. Cấu hình lịch tự động với save

Trong `redis.conf`, cú pháp cấu hình RDB thường là:

```conf
save <seconds> <changes>
```

Mỗi quy tắc có hai điều kiện phải **đồng thời** đạt:

1. Đã trôi qua ít nhất `seconds` giây kể từ mốc lưu liên quan.
2. Có ít nhất `changes` thay đổi dữ liệu được Redis theo dõi.

Khi **có nhiều quy tắc**, chỉ cần **một quy tắc** thỏa hai điều kiện để Redis cố gắng bắt đầu lưu tự động, nếu môi trường và trạng thái tiến trình cho phép.

### 3.1. Ví dụ ba quy tắc thường gặp

Cấu hình minh họa phổ biến trong những phiên bản Redis hiện đại:

```conf
save 3600 1
save 300 100
save 60 10000
```

Có thể đọc như sau:

| Quy tắc | Thời gian tối thiểu | Số thay đổi tối thiểu | Ý nghĩa |
| --- | ---: | ---: | --- |
| `save 3600 1` | 3.600 giây (1 giờ) | 1 | Sau khoảng một giờ, nếu dữ liệu có thay đổi, đủ điều kiện save |
| `save 300 100` | 300 giây (5 phút) | 100 | Sau khoảng năm phút, nếu có ít nhất 100 thay đổi |
| `save 60 10000` | 60 giây (1 phút) | 10.000 | Sau khoảng một phút, nếu lượng thay đổi rất cao |

Các quy tắc này có quan hệ **OR**:

```text
Save tự động nếu:
    (elapsed >= 3600  AND changes >= 1)
 OR (elapsed >= 300   AND changes >= 100)
 OR (elapsed >= 60    AND changes >= 10000)

và Redis có thể bắt đầu BGSAVE
trong trạng thái vận hành hiện tại.
```

Đây là **ví dụ cấu hình**, không phải lời khẳng định mọi bản Redis, container image và dịch vụ được quản lý đều có mặc định giống nhau. Luôn đọc giá trị hiệu lực ở instance thật.

### 3.2. “Changes” không có nghĩa số key phân biệt

`changes` là số thay đổi dữ liệu mà Redis theo dõi, **không nhất thiết là số key khác nhau**.

Ví dụ:

```redis
INCR demo:rdb:counter
INCR demo:rdb:counter
INCR demo:rdb:counter
```

Các lệnh trên có thể làm tăng số thay đổi dù chỉ tác động **một key**. Vì vậy, không được diễn giải `save 300 100` thành “nếu có 100 key khác nhau bị sửa”.

Cũng không suy rằng 100 request gửi tới Redis đều tạo 100 thay đổi: những lệnh chỉ đọc hoặc thao tác không làm thay đổi dataset không được tính theo cách tương đương với mutation.

### 3.3. Lịch điều kiện không phải đồng hồ chụp ảnh đúng giờ

`save 300 100` **không** có nghĩa cứ đúng 00:00, 00:05, 00:10 Redis chụp ảnh; càng không phải bảo đảm một snapshot hoàn thành trong 300 giây kể từ lệnh ghi cuối.

Redis xem xét điều kiện trong vòng vận hành của server. Thời điểm thực sự có thể bị ảnh hưởng bởi:

- Chưa đủ số thay đổi.
- Redis đang tạo RDB hoặc đang xử lý một tác vụ persistence khác.
- Không thể `fork()` do thiếu tài nguyên.
- Đĩa chậm, I/O bị nghẽn hoặc tạo snapshot lâu.
- Lỗi lưu RDB trước đó và lịch retry.
- Phiên bản Redis và thiết lập quản lý persistence.

**Quy tắc save tạo điều kiện để thử tạo snapshot**, không phải SLA về độ trễ lưu hay giới hạn RPO tuyệt đối.

## 4. Bài toán về lịch: tính thời điểm có thể BGSAVE

Giả sử vừa có một snapshot thành công lúc 12:00:00, cấu hình chỉ có:

```conf
save 300 100
```

Theo các sự kiện minh họa:

| Thời điểm | Thay đổi kể từ mốc theo dõi | Đã đủ 300 giây? | Đủ cả hai điều kiện? |
| --- | ---: | --- | --- |
| 12:02:00 | 500 | Chưa | Chưa |
| 12:04:59 | 600 | Chưa | Chưa |
| 12:05:01 | 50 | Có | Chưa |
| 12:05:10 | 120 | Có | Có; Redis có thể bắt đầu BGSAVE |

Bảng chỉ là các **kịch bản độc lập** về giá trị quan sát, không phải một chuỗi bộ đếm bắt buộc đi theo thứ tự tăng như mô phỏng chính xác runtime. Mục tiêu là phân biệt hai điều kiện.

### 4.1. Với nhiều quy tắc, quy tắc nào đạt trước sẽ kích hoạt

Nếu cấu hình thêm:

```conf
save 60 10000
save 300 100
```

và ứng dụng ghi 20.000 thay đổi trong 30 giây, điều kiện của quy tắc `save 60 10000` **chưa đạt về thời gian**. Đến sau mốc 60 giây và có đủ thay đổi, Redis có thể khởi chạy một snapshot mà không cần chờ mốc 300 giây.

Ngược lại, ứng dụng ít ghi có thể không thỏa các ngưỡng lớn nhưng đến 1 giờ thì quy tắc `save 3600 1` mới trở nên phù hợp.

### 4.2. Không suy RPO trực tiếp từ rule ngắn nhất

Nếu cấu hình `save 60 10000`, không có căn cứ để nói “mất tối đa 60 giây dữ liệu”. Với lưu lượng ít, Redis có thể không đạt ngưỡng 10.000 thay đổi và không tạo snapshot trong nhiều giờ, trừ khi quy tắc khác kích hoạt hoặc có BGSAVE thủ công.

Ngoài ra, một snapshot có thể mất nhiều giây/phút và vẫn có thể thất bại. RPO phải được định nghĩa và đo theo **thời điểm snapshot thành công, lịch AOF và kịch bản crash thực tế**.

## 5. Kiểm tra cấu hình RDB đang hiệu lực

Không đoán Redis đang dùng `redis.conf` nào, nhất là với container, Kubernetes hoặc Redis được quản lý. Đọc trạng thái thực tế bằng:

```redis
CONFIG GET save
CONFIG GET stop-writes-on-bgsave-error
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appendonly
```

Những lệnh này có thể cần Redis ACL cho nhóm admin; một số dịch vụ được quản lý giới hạn quyền xem/sửa cấu hình.

### 5.1. Diễn giải CONFIG GET save

Ví dụ dữ liệu cấu hình trả về:

```text
save
3600 1 300 100 60 10000
```

Ý nghĩa là ba cặp điều kiện. Định dạng trả về có thể là một cặp tên/chuỗi ở RESP2 hoặc cấu trúc map ở RESP3.

Nếu trả chuỗi rỗng cho `save`, không có quy tắc snapshot RDB **tự động theo thay đổi/thời gian**. Điều này **không có nghĩa** lệnh `BGSAVE` thủ công bị cấm, và cũng **không có nghĩa** Redis không có AOF.

### 5.2. Cấu hình thay đổi trong lúc chạy và lưu vào file

Trên Redis được quyền quản lý, cấu hình có thể thay đổi runtime bằng:

```redis
CONFIG SET save "300 100 60 10000"
```

Đây là ví dụ cú pháp, **không phải bước bắt buộc** trong bài và không được thực thi trên production khi chưa có kế hoạch/ủy quyền.

`CONFIG SET` thay đổi cấu hình **đang chạy**, nhưng không nhất thiết ghi vào file cấu hình sẽ được dùng sau restart. Redis có lệnh:

```redis
CONFIG REWRITE
```

để viết lại file cấu hình hiệu lực khi server đã khởi động từ file phù hợp. Trên hệ điều phối, cấu hình nguồn có thể nằm ở Helm/ConfigMap/manifest thay vì file nội bộ; không dựa vào `CONFIG REWRITE` để thay thế quy trình quản lý cấu hình chuẩn của tổ chức.

### 5.3. Tắt lịch RDB bằng save ""

Cấu hình:

```conf
save ""
```

tắt **lịch snapshot RDB tự động** dựa trên ngưỡng thay đổi. Điều này có thể phù hợp nếu đã chọn AOF hoặc persistence khác và hiểu rủi ro.

**Cảnh báo:** không dùng `save ""` như một “cách sửa” nhanh khi đĩa hỏng mà chưa có phương án bền vững. Nếu không bật AOF hoặc cơ chế lưu khác, Redis có thể tiếp tục nhận ghi nhưng **không tạo điểm khôi phục mới** theo lịch RDB.

## 6. SAVE, BGSAVE và BGSAVE SCHEDULE khác nhau thế nào?

Redis cung cấp những lệnh khác nhau để yêu cầu snapshot.

| Lệnh | Cách thực hiện | Tình huống điển hình | Rủi ro/cần lưu ý |
| --- | --- | --- | --- |
| `SAVE` | Lưu **đồng bộ**, Redis chặn phục vụ lệnh khác trong lúc ghi snapshot | Bài lab nhỏ hoặc vận hành cực kỳ có kiểm soát | Có thể gây gián đoạn dịch vụ đáng kể |
| `BGSAVE` | Tạo tiến trình con ghi RDB, parent tiếp tục nhận lệnh | Snapshot thủ công, kiểm chứng sau sửa lỗi | Cần `fork()`, RAM/COW, I/O; câu trả lời “started” chưa phải success |
| `BGSAVE SCHEDULE` | Yêu cầu lên lịch BGSAVE khi đang có AOF rewrite | Khi BGSAVE chưa bắt đầu được vì AOF rewrite | “Scheduled” chưa phải completed; cần theo dõi |
| `LASTSAVE` | Trả timestamp lần lưu DB **thành công** gần nhất | Đối chiếu trước/sau BGSAVE | Không cho biết có bao nhiêu write đã xảy ra sau đó |
| `INFO persistence` | Trả trạng thái chi tiết của persistence | Giám sát và chẩn đoán | Một chỉ số không thay thế log và kiểm tra đĩa |

### 6.1. BGSAVE trả về gì?

```redis
BGSAVE
```

Nếu khởi chạy thành công, Redis thường trả phản hồi kiểu:

```text
Background saving started
```

Đó là **bắt đầu**, chưa phải thông báo rằng RDB đã được ghi thành công.

Nếu đang có background save khác, lệnh có thể trả lỗi. Nếu AOF rewrite đang chạy, `BGSAVE` có thể bị từ chối do Redis tránh đồng thời hai tác vụ persistence nặng.

### 6.2. BGSAVE SCHEDULE

```redis
BGSAVE SCHEDULE
```

Khi AOF rewrite đang chạy, Redis có thể chấp nhận yêu cầu và trả thông báo:

```text
Background saving scheduled
```

Khi đó phải theo dõi `INFO persistence` để biết lúc nào snapshot thực sự bắt đầu và hoàn tất. `SCHEDULE` không bảo đảm BGSAVE luôn thành công và không phải cách bỏ qua lỗi `fork()`, đầy đĩa hoặc sai quyền.

### 6.3. SAVE có nên dùng trong production?

Thông thường **không nên** dùng `SAVE` trực tiếp trên Redis đang phục vụ traffic cao, vì đây là thao tác chặn các lệnh khác trong suốt thời gian lưu. Đối với dữ liệu lớn, có thể gây timeout hàng loạt.

Ưu tiên `BGSAVE` trong quy trình đã kiểm soát, nhưng vẫn phải kiểm tra tài nguyên, latency và trạng thái AOF rewrite. Đừng nhầm từ “background” thành “không có chi phí”: `fork()`, copy-on-write và ghi file vẫn tiêu tốn CPU/RAM/I/O.

## 7. BGSAVE hoạt động bên trong ra sao?

Một quy trình đơn giản:

```text
                 Redis parent (đang phục vụ client)
                           |
                    bắt đầu BGSAVE
                           |
                         fork()
                      /          \
                     v            v
                Parent          Child
             tiếp tục ghi       dữ liệu nhìn thấy
               dữ liệu          tại lúc fork
                     |            |
                Page COW      ghi file RDB tạm
                     |            |
                     |          fsync/đóng file
                     |            |
                     |         thay thế RDB cũ
                     |            |
                     +------<- kết quả child
                           |
                  cập nhật INFO persistence
```

Child tiến hành ghi nội dung snapshot vào file tạm và khi thành công sẽ thay thế RDB cũ theo cơ chế an toàn của Redis. Parent tiếp tục cập nhật dataset trong RAM.

### 7.1. Copy-on-write và bộ nhớ

Trên hệ điều hành hỗ trợ `fork()`, parent và child ban đầu chia sẻ các trang bộ nhớ; khi parent sửa dữ liệu trong lúc child đang ghi, hệ điều hành có thể phải tạo bản sao các trang bị thay đổi (**copy-on-write — COW**).

Hệ quả:

- Data set lớn có thể khiến `fork()` tốn thời gian và làm tăng latency ngắn hạn.
- Tốc độ ghi cao trong lúc BGSAVE có thể làm tăng lượng memory COW.
- Máy chủ có RAM sát giới hạn có thể không đủ tài nguyên.
- Linux kernel overcommit và môi trường container có thể ảnh hưởng khả năng fork.
- Redis ghi RDB thành công không có nghĩa lúc nào cũng nên chạy quá dày.

`INFO persistence` có chỉ số `rdb_last_cow_size` để tham khảo lượng memory COW cho lần BGSAVE trước, tùy phiên bản hỗ trợ.

### 7.2. RDB file nằm ở đâu?

Xem:

```redis
CONFIG GET dir
CONFIG GET dbfilename
```

Ví dụ nếu:

```text
dir        = /var/lib/redis
dbfilename = dump.rdb
```

thì file mục tiêu thường là `/var/lib/redis/dump.rdb`. Nhưng đường dẫn thực tế phải được xác minh theo cấu hình, quyền và cách mount volume. Container path có thể khác đường dẫn host.

**Không xóa/di chuyển file RDB của production khi Redis đang hoạt động** mà chưa có quy trình backup/restore và kế hoạch bảo vệ dữ liệu.

### 7.3. BGSAVE không nhất thiết làm gián đoạn toàn bộ Redis

Parent tiếp tục phục vụ client, nhưng vẫn có:
- Trễ tại thời điểm `fork()`.
- Áp lực memory do COW.
- I/O đĩa tăng, tác động các dịch vụ khác cùng volume.
- Chi phí CPU cho nén/serialize.
- Tranh chấp khi AOF rewrite hoặc backup chạy đồng thời.

Vì vậy, lịch RDB nên được thiết kế cùng capacity planning chứ không chỉ bằng cách giảm `seconds`.

## 8. Kiểm tra một lần BGSAVE đã hoàn thành thành công

Ba tín hiệu quan trọng:

```redis
LASTSAVE
INFO persistence
CONFIG GET save
```

### 8.1. LASTSAVE

`LASTSAVE` trả **Unix timestamp** thời điểm Redis lưu DB thành công gần nhất. Dùng để theo dõi:

1. Ghi timestamp ban đầu.
2. Yêu cầu `BGSAVE`.
3. Theo dõi trạng thái BGSAVE.
4. Đọc `LASTSAVE` lại sau khi `rdb_bgsave_in_progress = 0`.
5. Xác minh `rdb_last_bgsave_status = ok` và timestamp phù hợp.

Lưu ý `LASTSAVE` có độ phân giải tính bằng **giây**. Nếu hai lần snapshot thành công trong cùng một giây, timestamp có thể không tăng rõ ràng; **không** dùng một phép so sánh timestamp duy nhất làm bằng chứng tuyệt đối trong mọi bài test.

### 8.2. Các trường INFO persistence

```redis
INFO persistence
```

Những trường có ích:

| Trường | Ý nghĩa | Cách diễn giải |
| --- | --- | --- |
| `rdb_bgsave_in_progress` | Có BGSAVE đang chạy không | `1` đang chạy, `0` không chạy |
| `rdb_last_bgsave_status` | Trạng thái lần BGSAVE gần nhất | `ok` hoặc `err` |
| `rdb_last_save_time` | Thời điểm lưu thành công gần nhất (epoch) | Đánh giá độ cũ của snapshot |
| `rdb_changes_since_last_save` | Số thay đổi dataset kể từ mốc save được Redis theo dõi | Dùng cùng lịch `save`, không phải số key phân biệt |
| `rdb_last_bgsave_time_sec` | Thời lượng lần BGSAVE trước, giây | Đánh giá performance |
| `rdb_current_bgsave_time_sec` | Thời lượng BGSAVE đang chạy, nếu có | Phát hiện BGSAVE kéo dài |
| `rdb_last_cow_size` | Bộ nhớ COW của lần save trước, byte | Áp lực RAM khi snapshot |
| `aof_enabled` | AOF đang bật không | Không có AOF nếu `0`, còn phải xem cấu hình khác |
| `aof_rewrite_in_progress` | AOF rewrite đang chạy không | Giải thích một số trạng thái BGSAVE phải chờ |
| `aof_last_write_status` | Ghi AOF gần nhất có lỗi không | Tách lỗi AOF và lỗi RDB |

Tên trường hoặc tập trường có thể khác theo phiên bản; chỉ sử dụng các chỉ số server thực sự trả về, và theo dõi cả log nếu status bất thường.

### 8.3. “Không đang chạy” không có nghĩa “thành công”

`rdb_bgsave_in_progress:0` chỉ có nghĩa **không có BGSAVE đang chạy ngay lúc quan sát**. Có thể vì:

- Chưa đủ điều kiện để bắt đầu.
- Snapshot vừa thành công.
- Snapshot vừa thất bại.
- Không bật lịch tự động.
- Lệnh bị từ chối trước khi tạo child.

Phải kết hợp `rdb_last_bgsave_status`, `rdb_last_save_time`, cấu hình `save` và log mới có kết luận đúng.

### 8.4. Không chỉ nhìn giá trị ok

`rdb_last_bgsave_status:ok` có thể là trạng thái của một lần save **đã lâu**. Nếu snapshot gần nhất đã quá cũ so với yêu cầu RPO, hệ thống vẫn có rủi ro dù status không phải `err`.

Cần theo dõi:
- `age_seconds = now - rdb_last_save_time`.
- Thời điểm thay đổi gần nhất/dirty state.
- Cấu hình `save` và AOF.
- Số lần lỗi liên tiếp.
- Khối lượng dữ liệu và tốc độ thay đổi.

## 9. Khi lưu RDB thất bại: điều gì xảy ra với lệnh ghi?

Đây là trọng tâm thứ hai của bài.

Nếu Redis được cấu hình tạo RDB và có `stop-writes-on-bgsave-error yes`, khi snapshot nền thất bại trong điều kiện bảo vệ tương ứng, Redis có thể **từ chối các lệnh có khả năng thay đổi dataset**.

Thông báo lỗi thường gặp:

```text
MISCONF Redis is configured to save RDB snapshots,
but it's currently unable to persist to disk.
Commands that may modify the data set are disabled,
because this instance is configured to report errors
during writes if RDB snapshotting fails
(stop-writes-on-bgsave-error option).
```

Đây là **lỗi bảo vệ**, không phải Redis đột nhiên “quên mật khẩu” hoặc key bị sai kiểu.

### 9.1. Vì sao Redis chọn chặn ghi?

Nếu Redis tiếp tục tiếp nhận hàng triệu ghi trong RAM dù không thể lưu RDB, tổ chức có thể tưởng dữ liệu vẫn đang được bảo vệ. Redis chọn **fail closed đối với thao tác ghi** theo policy đã cấu hình, để người vận hành sớm nhận ra vấn đề persistence.

Điều này đánh đổi:
- Tăng tính hiển lộ của rủi ro mất dữ liệu.
- Nhưng có thể làm API ghi dữ liệu trả lỗi, gây giảm khả dụng.

Quyết định bật/tắt cơ chế này phải dựa trên **mức độ quan trọng của dữ liệu và kế hoạch vận hành**, không chỉ dựa trên mong muốn dashboard “hết báo đỏ”.

### 9.2. Các loại thao tác bị tác động

Khi điều kiện chặn ghi RDB đang có hiệu lực:

| Lệnh/tác vụ | Kỳ vọng |
| --- | --- |
| `SET cache:key value` | Có thể bị từ chối bằng `MISCONF` |
| `HSET order:42 status PAID` | Có thể bị từ chối |
| `INCR counters:views` | Có thể bị từ chối |
| `XADD stream:* ...` | Có thể bị từ chối |
| `ZADD ranking ...` | Có thể bị từ chối |
| `GET cache:key` | Thường vẫn đọc được |
| `HGET order:42 status` | Thường vẫn đọc được |
| `PING` | Thường vẫn phục vụ để kiểm tra kết nối |
| `INFO persistence` | Dùng chẩn đoán, nếu ACL cho phép |

Redis bảo vệ theo loại lệnh có thể sửa dataset; không nên chỉ kiểm tra một lệnh `SET` rồi suy mọi command khác hoạt động tương tự, nhất là lệnh phức tạp, module hoặc Lua script. Hãy kiểm tra theo phiên bản và các loại lệnh nghiệp vụ đang dùng.

### 9.3. Lỗi RDB khác lỗi AOF

Redis cũng có thể trả `MISCONF` nếu **ghi AOF** thất bại. Nhưng:

- `rdb_last_bgsave_status:err` gợi ý lỗi snapshot RDB.
- `aof_last_write_status:err` gợi ý lỗi ghi append-only file.
- `stop-writes-on-bgsave-error` là tùy chọn riêng cho **lỗi snapshot RDB**, không trực tiếp tắt/chỉnh hành vi lỗi ghi AOF.

Đừng phân loại mọi `MISCONF` thành “RDB hết đĩa”; hãy đọc đầy đủ thông báo, `INFO persistence` và log.

## 10. Nguyên nhân điển hình khiến BGSAVE thất bại

| Nguyên nhân | Dấu hiệu | Cách kiểm tra |
| --- | --- | --- |
| Disk đầy | `No space left on device`, tạo file tạm thất bại | Dung lượng filesystem nơi Redis ghi RDB |
| Sai quyền | `Permission denied` | Quyền user Redis trên thư mục và file đích |
| Filesystem read-only | Lỗi `Read-only file system` | Mount option, volume status, storage sự cố |
| `fork()` thất bại | `Can't save in background: fork...` hoặc log thiếu RAM | RAM, swap, process limits, overcommit |
| RAM thiếu do COW | BGSAVE quá nặng, OOM killer/process bị kill | Memory RSS, COW, container limit, OOM events |
| I/O hoặc ổ đĩa lỗi | `Input/output error`, ghi/rename thất bại | Kernel/storage logs, health volume |
| Thư mục không tồn tại | Không tạo được temp RDB | `CONFIG GET dir`, mount path |
| Tắc nghẽn persistence | AOF rewrite đang chạy, BGSAVE chưa khởi động | `aof_rewrite_in_progress`, log |
| Quyền ghi của container sai | Process UID/GID không được ghi volume | Mount ownership, security context |

Không vội tăng memory hoặc chạy lại BGSAVE nhiều lần trước khi xác nhận nguyên nhân. Những lần fork liên tục có thể làm Redis thêm thiếu RAM, tăng latency và kéo dài sự cố.

### 10.1. Full disk và quyền trên thư mục

Redis cần tạo file RDB tạm trong đường dẫn lưu, rồi thay thế file mục tiêu. Vì vậy, không chỉ file `dump.rdb` cần hợp lệ; **thư mục chứa** cũng cần quyền ghi, đủ đĩa và khả năng rename file.

Đọc cấu hình:

```redis
CONFIG GET dir
CONFIG GET dbfilename
```

Sau đó người vận hành có quyền OS phù hợp mới kiểm tra filesystem. Không chạy lệnh xóa tệp hoặc sửa quyền tùy tiện từ ứng dụng Java.

### 10.2. fork, Linux memory overcommit và container

BGSAVE cần tạo child process. Một hệ thống Linux thiếu bộ nhớ hoặc cấu hình memory overcommit quá chặt có thể làm `fork()` thất bại. Tài liệu Redis có đề cập khuyến nghị vận hành `vm.overcommit_memory = 1` trong môi trường Linux thích hợp.

Tuy nhiên, đây là **cấu hình kernel có phạm vi hệ thống**. Không coi việc bật overcommit là sửa mọi lỗi; phải kiểm tra giới hạn RAM container/cgroup, lượng dữ liệu Redis, page COW và thực tế OOM. Thay đổi kernel setting cần quyền và quy trình của đội hạ tầng.

### 10.3. AOF rewrite không phải lỗi RDB

Nếu Redis báo đang có AOF rewrite, BGSAVE có thể **chưa được khởi chạy vì tài nguyên background persistence đang bận**, chứ chưa hẳn có lỗi ghi RDB xuống đĩa.

Kiểm tra:

```redis
INFO persistence
```

Quan sát `aof_rewrite_in_progress` và `rdb_bgsave_in_progress`. Nếu phù hợp, `BGSAVE SCHEDULE` cho phép lên lịch save sau rewrite. **Phân biệt lỗi “đang bận” với lỗi “lần save đã chạy nhưng thất bại”.**

## 11. Giải thích stop-writes-on-bgsave-error

Cấu hình:

```conf
stop-writes-on-bgsave-error yes
```

đặt Redis vào chế độ bảo vệ khi cơ chế RDB đang gặp lỗi lưu thích hợp. Trong những cấu hình Redis OSS thông dụng, `yes` là lựa chọn mặc định; cần kiểm tra instance thực bằng:

```redis
CONFIG GET stop-writes-on-bgsave-error
```

### 11.1. Tình huống lỗi từng bước

```text
1. Redis được cấu hình snapshot RDB theo lịch.
2. Dataset thay đổi đủ điều kiện save.
3. Redis cố chạy BGSAVE.
4. BGSAVE thất bại (ví dụ: disk full).
5. INFO persistence:
      rdb_last_bgsave_status:err
6. stop-writes-on-bgsave-error = yes
7. Client SET/HSET/INCR... nhận MISCONF.
8. Client GET/INFO vẫn có thể đọc phục vụ chẩn đoán.
```

Sau khi nguyên nhân lỗi được khắc phục, chạy snapshot thành công theo quy trình có kiểm soát. Redis có thể **tự cho phép ghi trở lại** khi nhận thấy trạng thái lưu RDB đã phục hồi.

### 11.2. Có thể đổi thành no không?

Có tùy chọn:

```conf
stop-writes-on-bgsave-error no
```

và có thể được chỉnh ở runtime bởi người có quyền khi phiên bản/triển khai cho phép. Nhưng đây là **quyết định rủi ro**, không phải cách khắc phục nguyên nhân:

- Redis có thể tiếp tục nhận write vào RAM.
- RDB vẫn có thể **không lưu được**.
- Những thay đổi mới có thể **mất toàn bộ** nếu máy hỏng trước khi có snapshot hợp lệ.
- Ứng dụng không còn nhận cùng tín hiệu cảnh báo `MISCONF` cho lỗi RDB đó.
- Nếu AOF bị lỗi, công tắc này không tự chữa được AOF.

**Không khuyến nghị vô hiệu hóa bảo vệ chỉ để API hết lỗi**. Chỉ được cân nhắc khi có quan sát tốt, backup/AOF/nguồn tái tạo dữ liệu đáng tin và người sở hữu dữ liệu chấp thuận mức rủi ro.

### 11.3. Bản chất của thay đổi tạm thời

Nếu một hệ thống chỉ giữ **cache có thể tái tạo hoàn toàn** từ database, có thể cân nhắc chính sách availability cao hơn durability của cache. Ngược lại, với Redis giữ trạng thái đơn hàng, giao dịch hoặc queue quan trọng, tắt bảo vệ khi RDB hỏng có thể làm tăng mất mát.

Cùng một Redis command nhưng **giá trị nghiệp vụ của dữ liệu** có thể khiến hai service chọn chính sách khác nhau.

### 11.4. Nếu save "" thì sao?

Khi không có lịch RDB tự động và dữ liệu được bảo vệ bằng AOF hoặc giải pháp khác, ngữ nghĩa chặn ghi do **lỗi snapshot RDB theo chính sách `save`** có thể không áp dụng như trường hợp RDB được bật. Không nên dùng điều này như mẹo bypass sự cố: cần xác định đầy đủ cấu hình AOF và mục tiêu persistence.

## 12. Runbook: xử lý MISCONF do lỗi RDB

**Mục tiêu:** khôi phục khả năng tạo snapshot và khả năng ghi dữ liệu, nhưng không phá hỏng bản dữ liệu còn phục hồi được.

### Bước 1. Xác định phạm vi và mức độ ảnh hưởng

- Instance nào bị `MISCONF`? Standalone, primary, replica, Redis Cluster shard nào?
- Có bao nhiêu API đang nhận write error?
- `GET`/`INFO` còn trả lời không?
- Dữ liệu đang nằm trong RAM có còn phục vụ đọc không?
- Redis có AOF hay chỉ RDB?
- Có backup/replica phù hợp không?
- Từ lúc nào không có snapshot thành công?

Không restart Redis vội: nếu chỉ còn dữ liệu mới trong RAM mà snapshot/AOF không hoạt động, restart có thể làm mất phần dữ liệu chưa được ghi bền.

### Bước 2. Thu thập dữ kiện **chỉ đọc**

```redis
INFO persistence
LASTSAVE
CONFIG GET save
CONFIG GET stop-writes-on-bgsave-error
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appendonly
```

Ghi nhận giá trị `rdb_last_bgsave_status`, `rdb_last_save_time`, `rdb_bgsave_in_progress` và `aof_last_write_status`. Đây là bộ dữ kiện phân biệt hỏng RDB, hỏng AOF hoặc một sự cố khác.

### Bước 3. Đọc log Redis và quan sát hệ điều hành

Tìm các chuỗi như:

```text
Failed opening the temp RDB file ...
Permission denied
No space left on device
Can't save in background: fork ...
Read-only file system
Background saving terminated with error
```

Log là dữ liệu **để điều tra**, không phải lệnh cần copy chạy. Kiểm tra filesystem, dung lượng volume, quyền UID/GID, trạng thái kernel/OOM và container. Không xóa RDB cũ, AOF hoặc backup chưa xác minh.

### Bước 4. Sửa **nguyên nhân gốc**

Ví dụ:

- Mở rộng/khắc phục disk full trên đúng volume.
- Sửa quyền ghi của thư mục trong quy trình vận hành.
- Khắc phục lỗi mount read-only hoặc storage I/O.
- Cấp đủ memory, xem overcommit/cgroup và áp lực COW.
- Chờ/giải quyết AOF rewrite hợp lệ trước khi yêu cầu snapshot.
- Điều chỉnh lịch snapshot/tải nếu `fork` và COW liên tục gây áp lực.

Không có một lệnh Redis duy nhất chữa được mọi nguyên nhân lỗi hệ điều hành.

### Bước 5. Yêu cầu tạo snapshot có kiểm soát

Nếu môi trường cho phép và không có tác vụ persistence khác cản trở:

```redis
BGSAVE
```

Nếu đang AOF rewrite và yêu cầu được phép lên lịch:

```redis
BGSAVE SCHEDULE
```

**Không chạy lặp vô hạn**. BGSAVE trả “started” hoặc “scheduled” không có nghĩa dữ liệu đã lưu thành công.

### Bước 6. Xác nhận kết quả và phục hồi ghi

```redis
INFO persistence
LASTSAVE
```

Kiểm tra:

- `rdb_bgsave_in_progress:0` sau khi hoàn tất.
- `rdb_last_bgsave_status:ok`.
- `rdb_last_save_time` phù hợp với lần save vừa chạy.
- Log không còn lỗi ghi RDB.
- Dung lượng/permission của nơi lưu được xử lý.
- Kiểm thử một write **ở key thử nghiệm được phép**, không sửa dữ liệu nghiệp vụ nhạy cảm.
- Các API ghi trở lại bình thường và không còn `MISCONF`.

Nếu vẫn lỗi, tiếp tục điều tra hoặc chuyển theo quy trình incident; không kết luận thành công chỉ vì `BGSAVE` trả thông báo bắt đầu.

### Bước 7. Đối soát và ngăn tái diễn

Sau khi khôi phục, đối soát những request đã bị từ chối, những giao dịch đã timeout hoặc những write có kết quả không chắc chắn. Khi client retry, cần xét idempotency để tránh ghi trùng.

Thiết lập cảnh báo cho snapshot age, `rdb_last_bgsave_status`, RAM COW, dung lượng đĩa, thời lượng BGSAVE và lỗi write. Bổ sung runbook phù hợp với chế độ AOF/replication/backup của tổ chức.

## 13. Không dùng các thao tác nguy hiểm để thử lỗi trên production

Một số cách kiểm thử **không nên thực hiện** trên Redis dùng chung:

- Cố làm đầy volume để BGSAVE thất bại.
- `chmod` hoặc `chown` sai thư mục dữ liệu để gây permission denied.
- Tắt bảo vệ `stop-writes-on-bgsave-error` rồi xem Redis còn nhận write không.
- `CONFIG SET save ""` rồi restart để “chứng minh” mất dữ liệu.
- `SAVE` trên dataset lớn đang phục vụ người dùng.
- Xóa `dump.rdb` hoặc AOF đang dùng.
- Gọi `DEBUG SEGFAULT`/kill process trên production.
- Tự chạy reshard/failover chỉ để thử một bài nhỏ.

**Thay thế an toàn:** dùng Redis lab tách biệt hoặc test có fault injection được hạ tầng kiểm soát; kiểm thử unit logic phản ứng với `MISCONF` bằng stub, rồi test tích hợp chỉ đọc trạng thái bình thường trên instance hợp lệ.

## 14. Lịch RDB trong Redis Cluster và replication

### 14.1. Mỗi node có trạng thái persistence riêng

Trong Redis Cluster, dữ liệu được chia theo nhiều primary và replica. Không có một file RDB duy nhất đại diện cho trạng thái nguyên tử của **toàn bộ cluster**.

Ví dụ:

```text
Redis Cluster:
   Primary A (slots một phần) -> RDB A, lastsave A
   Primary B (slots một phần) -> RDB B, lastsave B
   Primary C (slots một phần) -> RDB C, lastsave C

   Replica A -> RDB/ghi bền theo cấu hình replica
   Replica B -> RDB/ghi bền theo cấu hình replica
   Replica C -> RDB/ghi bền theo cấu hình replica
```

Nếu `INFO persistence` trên A báo `ok`, điều đó không chứng minh B và C đều lưu thành công.

### 14.2. Replication không tự thay thế snapshot

Redis replication thường **bất đồng bộ**. Nếu primary nhận một write, trả thành công, rồi mất trước khi replica nhận/cất dữ liệu, failover có thể gây mất write mới nhất.

`WAIT` có thể giúp chờ replica xác nhận nhận dữ liệu theo điều kiện nhất định, nhưng **không biến Redis thành hệ thống đồng bộ hoàn toàn**. Cần đánh giá durability và consistency theo ứng dụng, không chỉ dựa trên số replica.

### 14.3. BGSAVE và full synchronization

Trong một số quy trình replication, Redis có thể cần tạo snapshot RDB hoặc sử dụng cơ chế liên quan để cung cấp dữ liệu khi replica full sync. Lỗi `fork()`, memory hoặc disk có thể ảnh hưởng cả khả năng đồng bộ replica, không chỉ RDB backup.

### 14.4. Backup cluster cần orchestration

Nếu muốn khôi phục toàn cluster tại một mốc nhất quán, chỉ thu thập ngẫu nhiên file RDB từ các node ở các thời điểm khác nhau có thể tạo trạng thái không nhất quán xuyên shard. Cần chiến lược backup được thiết kế cho topology, dữ liệu và ứng dụng, kèm diễn tập restore.

## 15. RDB và AOF: lựa chọn theo RPO/RTO

Hai cơ chế persistence chính của Redis:

| Đặc điểm | RDB | AOF |
| --- | --- | --- |
| Dạng dữ liệu | Snapshot nhị phân của dataset | Nhật ký các thao tác ghi, có thể được rewrite |
| Tần suất | Theo quy tắc `save` hoặc BGSAVE/SAVE thủ công | Theo policy append/fsync |
| Mức mất dữ liệu sau crash | Có thể mất từ snapshot gần nhất | Phụ thuộc `appendfsync` và trạng thái hệ thống |
| Khởi động lại | Thường phục hồi snapshot nhanh với file gọn | Có thể replay log; bản mới hỗ trợ multi-part AOF/RDB preamble |
| Dung lượng | Tập trung trạng thái tại một thời điểm | Log có thể lớn trước rewrite |
| Chi phí runtime | `fork()`, COW, I/O snapshot | Ghi liên tục, fsync, rewrite |
| Failure signal | `rdb_last_bgsave_status`, `MISCONF` theo bảo vệ RDB | `aof_last_write_status` và lỗi ghi AOF |
| Có đủ đảm bảo đúng một lần? | Không | Không |

### 15.1. appendfsync everysec không phải “đảm bảo tuyệt đối không mất dữ liệu”

Nếu AOF được bật với `appendfsync everysec`, Redis cố gắng đồng bộ vào đĩa theo chu kỳ. Một lỗi power/process có thể làm mất những thay đổi chưa được fsync. Không đánh đồng “ghi vào AOF buffer” với “đã được lưu bền trên phương tiện”.

### 15.2. Khi cả RDB và AOF cùng bật

Redis có thể dùng AOF để khôi phục khi restart vì nó thường chứa dữ liệu cập nhật hơn RDB, theo quy tắc phiên bản/triển khai. Nhưng cần giám sát **cả hai** cơ chế thay vì chỉ lấy `rdb_last_bgsave_status:ok` làm tiêu chí an toàn.

### 15.3. Snapshot quá cũ chưa chắc là sự cố nếu RDB không phải cơ chế chính

Nếu instance chỉ dùng AOF hoặc được thiết kế như cache có thể tái tạo, “không có RDB mới mỗi phút” có thể đúng thiết kế. Hệ thống giám sát cần hiểu **cấu hình hiệu lực và mục tiêu nghiệp vụ**, không áp một ngưỡng toàn bộ Redis.

### 15.4. RDB không thay thế backup ngoài node

Nếu disk/volume chứa Redis bị hỏng, file RDB trên cùng volume có thể mất. Nếu vận hành vô tình xóa key và BGSAVE ghi trạng thái sau khi xóa, RDB mới sẽ phản ánh dữ liệu đã bị xóa.

Cần có bản sao được kiểm soát, retention và khả năng khôi phục độc lập. Bảo vệ file backup bằng phân quyền, mã hóa phù hợp và kiểm tra tính khôi phục được.

## 16. Theo dõi sức khỏe RDB qua Java/Jedis

Ứng dụng Java nên **quan sát** persistence, không tự thay đổi cấu hình RDB hoặc gọi `BGSAVE` trong mỗi request HTTP.

Ví dụ dùng Jedis, giả định dự án có dependency phù hợp và kết nối Redis lab có quyền đọc `INFO persistence`:

```java
import redis.clients.jedis.Jedis;

import java.time.Instant;
import java.util.HashMap;
import java.util.Map;

public final class RedisRdbHealthProbe {
    private static Map<String, String> parseInfo(String text) {
        Map<String, String> metrics = new HashMap<>();
        for (String line : text.split("\\r?\\n")) {
            if (line.isEmpty() || line.startsWith("#")) {
                continue;
            }
            int sep = line.indexOf(':');
            if (sep > 0) {
                metrics.put(line.substring(0, sep), line.substring(sep + 1));
            }
        }
        return metrics;
    }

    private static long parseLong(
            Map<String, String> info, String key, long fallback) {
        try {
            return Long.parseLong(info.get(key));
        } catch (RuntimeException error) {
            return fallback;
        }
    }

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            Map<String, String> p = parseInfo(jedis.info("persistence"));

            String status = p.getOrDefault("rdb_last_bgsave_status", "unknown");
            long lastSave = parseLong(p, "rdb_last_save_time", -1);
            long ageSeconds = lastSave >= 0
                ? Math.max(0, Instant.now().getEpochSecond() - lastSave)
                : -1;

            System.out.println("RDB status      = " + status);
            System.out.println("Last save age   = " + ageSeconds);
            System.out.println(
                "BGSAVE active   = " + p.getOrDefault(
                    "rdb_bgsave_in_progress", "unknown"));
            System.out.println(
                "Changes pending = " + p.getOrDefault(
                    "rdb_changes_since_last_save", "unknown"));
            System.out.println(
                "AOF write       = " + p.getOrDefault(
                    "aof_last_write_status", "unknown"));
        }
    }
}
```

### 16.1. Vì sao probe cần biết cấu hình?

Nếu `save ""` và AOF bật, snapshot age lâu không nhất thiết là sự cố. Tầng quan sát cần lấy `CONFIG GET save` khi quyền cho phép, hoặc có metadata cấu hình được quản lý từ deployment, để chọn ngưỡng cảnh báo hợp lý.

Một probe không biết môi trường mà đặt “RDB age > 60 giây là DOWN” có thể tạo hàng loạt **false positive**.

### 16.2. Không nên cho mỗi HTTP request tự chạy INFO

Trong production, chỉ thu thập metrics theo nhịp hợp lý, ví dụ exporter/agent vài chục giây một lần, rồi đưa vào dashboard. `INFO` vốn khá nhẹ so với lưu RDB, nhưng gọi quá nhiều từ mọi request là không cần thiết.

### 16.3. Phân biệt trạng thái với kết quả nghiệp vụ

Nếu service ghi `SET` nhận `MISCONF`, hãy trả lỗi phù hợp, không tự chuyển thành `200 OK`. Nếu request có thể đã được gửi nhưng mất reply, cần xem xét idempotency và đối soát khi retry. Metrics RDB chỉ giúp chẩn đoán nguyên nhân, không chứng minh mỗi write đã commit vào nguồn dữ liệu bên ngoài Redis.

### 16.4. Redis Cluster cần kiểm tra từng primary

Ví dụ trên dùng một `Jedis` kết nối vào một instance, chỉ phản ánh **node đó**. Khi chạy Cluster, ứng dụng giám sát phải kết nối/thu thập `INFO persistence` từ tất cả primary/replica cần quan sát, không lấy node đầu tiên làm đại diện cho toàn cluster.

## 17. Thiết kế alerting dựa trên nhiều điều kiện

Một dashboard persistence nên có những số liệu:

- `rdb_last_bgsave_status`: lỗi/ok.
- `rdb_bgsave_in_progress`: trạng thái đang chạy.
- `rdb_last_save_time` và snapshot age.
- `rdb_last_bgsave_time_sec`: thời lượng save.
- `rdb_last_cow_size`: mức RAM copy-on-write.
- `rdb_changes_since_last_save`: mức thay đổi chưa được phản ánh qua một mốc save.
- `aof_enabled` và `aof_last_write_status` nếu có AOF.
- Dung lượng disk còn trống và I/O latency.
- Lỗi `MISCONF`/write failures trên client.
- Memory RSS, fork latency, container OOM events.

### 17.1. Ma trận cảnh báo tham khảo

| Tình huống | Mức ưu tiên | Điều kiện giải thích |
| --- | --- | --- |
| RDB bật, `rdb_last_bgsave_status=err` | Cao | Nguy cơ không thể lưu snapshot |
| API bắt đầu nhận `MISCONF` | Cao | Đã ảnh hưởng khả năng ghi dữ liệu |
| Snapshot age tăng quá mục tiêu | Trung bình/Cao | Cần xét lịch save, số changes và AOF |
| BGSAVE kéo dài bất thường | Trung bình | Disk I/O, size, COW, tải server |
| Disk gần hết | Trung bình/Cao | Dễ gây lỗi tạo file tạm RDB |
| RDB disabled theo chủ đích, AOF healthy | Theo policy | Không cảnh báo như một lỗi RDB mặc định |
| Mỗi snapshot làm COW tăng rất cao | Trung bình/Cao | Rủi ro OOM và latency trong lần sau |

Ngưỡng thực tế phải theo SLO, mức dữ liệu, cỡ RAM/disk và lịch snapshot. Một ngưỡng cho mọi cluster sẽ khó hữu ích.

### 17.2. Alerting cần phản ánh rủi ro, không chỉ thay đổi biến

Trường hợp `rdb_last_bgsave_status:ok` nhưng save cuối cách đây 10 ngày có thể đáng lo nếu Redis cần snapshot hằng giờ; còn môi trường cache AOF-only có thể hoàn toàn bình thường.

Tương tự, snapshot thất bại **một lần** rồi save thành công có thể không còn chặn ghi nhưng vẫn cần postmortem nếu lỗi là disk pressure lặp lại.

## 18. Bài lab A — Quan sát cấu hình và snapshot

Tất cả ví dụ thực hành dùng Redis **độc lập, không chứa dữ liệu thật**. Đừng thay đổi `redis.conf` hoặc cấu hình runtime của hệ thống chung chỉ để chạy bài.

### 18.1. Chuẩn bị key demo

```redis
SET demo:rdb:lesson:counter 0
HSET demo:rdb:lesson:user name "An" city "Da Nang"
INCR demo:rdb:lesson:counter
```

### 18.2. Đọc cấu hình

```redis
CONFIG GET save
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET stop-writes-on-bgsave-error
CONFIG GET appendonly
```

Ghi chú:
- Có những quy tắc `save` nào?
- Có bật `stop-writes-on-bgsave-error` không?
- Đường dẫn RDB dự kiến ở đâu?
- Có bật AOF không?

### 18.3. Đọc số liệu trước BGSAVE

```redis
LASTSAVE
INFO persistence
```

Ghi lại `rdb_last_save_time`, `rdb_changes_since_last_save`, `rdb_bgsave_in_progress` và `rdb_last_bgsave_status`.

### 18.4. Yêu cầu save nền trên Redis lab

```redis
BGSAVE
```

Nếu được phép và không có tác vụ background persistence khác, Redis sẽ trả thông báo bắt đầu. Kiểm tra lại:

```redis
INFO persistence
LASTSAVE
```

Không kết luận thành công cho tới khi BGSAVE kết thúc và status `ok`.

### 18.5. Kiểm tra dữ liệu vẫn đọc được

```redis
GET demo:rdb:lesson:counter
HGETALL demo:rdb:lesson:user
```

BGSAVE thường cho phép parent tiếp tục nhận lệnh trong lúc child lưu. Lưu ý data có thể tiếp tục được cập nhật sau mốc snapshot.

## 19. Bài lab B — Diễn giải lịch save

Giả sử các quy tắc:

```conf
save 900 1
save 300 10
save 60 10000
```

Hãy đánh giá các tình huống:

| Tình huống | Thời gian đã trôi | Số thay đổi | Có quy tắc nào thỏa? |
| --- | ---: | ---: | --- |
| A | 30 giây | 20.000 | Không |
| B | 70 giây | 20.000 | Có: `save 60 10000` |
| C | 320 giây | 12 | Có: `save 300 10` |
| D | 800 giây | 2 | Không |
| E | 920 giây | 2 | Có: `save 900 1` |

Những kết quả này nói về **đủ điều kiện kích hoạt**, không cam kết snapshot đã hoàn tất thành công.

### 19.1. Tại sao C có thể save dù không đủ 10.000 changes?

Vì nhiều quy tắc tạo thành phép **OR**. `save 300 10` đủ điều kiện mà không cần chờ `save 60 10000`.

### 19.2. Tại sao A chưa save dù có 20.000 changes?

Vì vẫn chưa đủ thời gian của bất kỳ quy tắc nào. `save 60 10000` yêu cầu ít nhất 60 giây **và** ít nhất 10.000 thay đổi.

### 19.3. Một quy tắc có tạo lịch định kỳ cố định không?

Không. Nếu không có thay đổi dữ liệu, Redis không cần chụp lại dataset chỉ vì đủ thời gian; nếu snapshot đang bận/lỗi, thời điểm thực tế còn bị dời. Không thiết kế SLA chỉ từ việc đọc một con số `seconds`.

## 20. Bài lab C — Phân biệt ba trạng thái BGSAVE

Xem các trường được server báo:

```redis
INFO persistence
LASTSAVE
```

Phân loại:

| Tình huống | `rdb_bgsave_in_progress` | `rdb_last_bgsave_status` | Kết luận |
| --- | --- | --- | --- |
| Đang ghi RDB mới | `1` | Có thể là trạng thái lần trước | Chưa hoàn tất; chờ |
| Không chạy, lần gần nhất thành công | `0` | `ok` | Lần đã hoàn tất gần nhất thành công; xem timestamp |
| Không chạy, lần gần nhất thất bại | `0` | `err` | Cần kiểm tra log/nguyên nhân |
| Không có save theo lịch | `0` | Có thể `ok` từ mốc cũ | Kiểm tra `CONFIG GET save` và AOF |

**Câu hỏi:** nếu `BGSAVE` trả “Background saving started”, bạn có được ghi vào ticket “backup completed” ngay không? Tại sao?

## 21. Bài lab D — Nhận diện MISCONF an toàn

**Không cần và không nên phá disk/quyền trên production để tái hiện.** Dùng một mẫu lỗi giả lập:

```text
(error) MISCONF Redis is configured to save RDB snapshots,
but it's currently unable to persist to disk...
(stop-writes-on-bgsave-error option).
```

Giả sử kiểm tra thấy:

```text
rdb_last_bgsave_status:err
rdb_bgsave_in_progress:0
aof_last_write_status:ok
stop-writes-on-bgsave-error:yes
```

Hãy trả lời:

1. Lỗi nghiêng về RDB hay AOF?
2. Vì sao `GET` có thể vẫn hoạt động nhưng `SET` trả `MISCONF`?
3. Cần kiểm tra log, filesystem và quyền gì trước khi restart?
4. Vì sao `BGSAVE` trả “started” chưa đủ để mở lại traffic ghi?
5. Khi nào người vận hành có thể cân nhắc `stop-writes-on-bgsave-error no`, và rủi ro của lựa chọn đó?
6. Nếu dataset chứa giao dịch bắt buộc, tại sao nguồn dữ liệu chính/backup là yếu tố sống còn?

Đây là bài **phân tích tình huống**, không yêu cầu chạy command phá persistence.

## 22. Bài tập thiết kế: cache, queue và trạng thái đơn hàng

Ba service dùng Redis với yêu cầu khác nhau:

1. **Image cache:** dữ liệu có thể tải lại từ object storage, cache miss chỉ làm tăng latency.
2. **Session store:** mất session có thể buộc user đăng nhập lại.
3. **Order processing:** mất trạng thái xử lý có thể tạo giao dịch sai hoặc job bị bỏ sót.

### 22.1. Chọn policy theo giá trị dữ liệu

| Service | Rủi ro khi mất một snapshot | Chính sách cần đánh giá |
| --- | --- | --- |
| Cache | Có thể tái tạo, chủ yếu tăng tải backend | RDB tùy chọn, TTL phù hợp, giới hạn rủi ro |
| Session | Ảnh hưởng trải nghiệm/đăng nhập | AOF/RDB theo SLA, replication và chiến lược khôi phục |
| Order processing | Có thể gây mất tác vụ quan trọng | Durable queue/log, DB nguồn sự thật, outbox/idempotency; không dựa độc nhất RDB |

### 22.2. Câu hỏi kiến trúc

- Nếu `save 300 100`, một service chỉ ghi 10 lần mỗi giờ có thể phải chờ bao lâu cho snapshot tự động?
- Bật thêm `save 3600 1` giải quyết được điều kiện nào, và điều gì vẫn không được bảo đảm?
- Vì sao một Redis replica không bảo đảm mọi write vừa được primary ACK sẽ không mất?
- Có nên dùng Redis Pub/Sub để truyền thông báo “snapshot thành công” làm cơ chế backup không?
- Nếu Redis chạy trong container với ephemeral filesystem, file `dump.rdb` có thực sự tồn tại qua việc tái tạo pod không?
- Làm sao biết một node Cluster đã save tốt nhưng node khác chưa save?
- Khi nào nên kiểm tra bản khôi phục thực tế thay vì chỉ kiểm tra timestamp `LASTSAVE`?

## 23. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Đọc `save 60 1000` thành “cứ 60 giây save” | Hiểu sai lịch | Phải đủ cả thời gian **và** số thay đổi |
| Đọc ba quy tắc `save` thành AND | Snapshot không được dự đoán đúng | Các quy tắc kết hợp bằng OR |
| Nghĩ `changes` = số key phân biệt | Sai điều kiện kích hoạt | Dựa trên số thay đổi Redis theo dõi |
| Coi BGSAVE started = saved | Báo backup thành công sớm | Kiểm tra status, thời gian, file/log |
| `rdb_bgsave_in_progress=0` nghĩa đã thành công | Bỏ qua lần save lỗi | Kiểm tra `rdb_last_bgsave_status` |
| `rdb_last_bgsave_status=ok` nghĩa snapshot mới | Có thể đã rất cũ | Xem `rdb_last_save_time`/RPO |
| Coi `LASTSAVE` tăng là bằng chứng mọi write đã lưu | Bỏ qua write sau fork | RDB chỉ chứa ảnh tại mốc snapshot |
| Dùng `SAVE` trên instance lớn | Block client, gây timeout | Dùng BGSAVE có kiểm soát |
| Tưởng BGSAVE không tốn RAM | OOM/fork fail | Đo COW, RSS, giới hạn container |
| Coi `MISCONF` là lỗi xác thực | Sửa sai phần mềm | Đọc thông báo, INFO và log |
| Tắt `stop-writes-on-bgsave-error` ngay | Nhận ghi nhưng persistence vẫn hỏng | Sửa nguyên nhân trước, đánh giá rủi ro |
| Tắt lịch RDB mà không bật AOF/backup | Dữ liệu chỉ còn RAM | Thiết kế durability đầy đủ |
| Chỉ kiểm tra một primary trong Cluster | Bỏ lỗi trên shard khác | Thu thập INFO của từng node |
| Coi replication là backup | Mất/xóa dữ liệu lan sang replica | Sao lưu độc lập, test restore |
| Coi AOF always 100% an toàn | Bỏ qua fsync, lỗi đĩa, failover | Đánh giá policy thực tế |
| Retry write sau timeout không idempotent | Có thể ghi trùng | Request ID, đối soát và retry có kiểm soát |
| Không kiểm tra permission thư mục | Snapshot ghi file tạm lỗi | Kiểm tra dir, mount và user Redis |
| Đặt RDB cùng volume không có bản sao | Lỗi volume làm mất cả dữ liệu và RDB | Backup ngoài node/volume |
| Thay `CONFIG SET` nhưng quên cấu hình nguồn | Restart đổi lịch bất ngờ | Đồng bộ config file/manifest qua quản lý cấu hình |

## 24. Checklist production cho RDB

1. **Đã phân loại dữ liệu?** Cache tái tạo được hay trạng thái nghiệp vụ cần bền vững?
2. **Đã xác định RPO/RTO?** Không suy RPO chỉ từ số giây trong `save`.
3. **Đã đọc cấu hình thực tế?** `CONFIG GET save` và `appendonly` trên đúng instance.
4. **Đã hiểu các điều kiện?** Mỗi rule là AND, nhiều rule là OR.
5. **Đã rõ file path?** `dir`, `dbfilename`, quyền, dung lượng, volume persistence.
6. **Đã có kế hoạch fork/COW?** Đủ memory, tính ảnh hưởng của snapshot lên latency.
7. **Đã kiểm tra BGSAVE success?** Không chỉ xem lệnh bắt đầu, mà theo dõi status hoàn tất.
8. **Đã cấu hình alerting?** `rdb_last_bgsave_status`, age, duration, disk, write failures.
9. **Đã hiểu MISCONF?** Lỗi ghi có thể bị chặn khi RDB save thất bại.
10. **Không tắt fail-safe tùy tiện?** `stop-writes-on-bgsave-error no` cần phê duyệt rủi ro.
11. **Đã tách lỗi AOF?** `aof_last_write_status`, `aof_enabled`, AOF rewrite.
12. **Đã giám sát từng node?** Cluster và replica có tình trạng riêng.
13. **Đã có backup độc lập?** Lưu trữ ngoài host/volume và retention phù hợp.
14. **Đã test restore?** File tồn tại chưa đủ; phải khôi phục và kiểm tra dữ liệu trong lab.
15. **Đã xử lý retry an toàn?** Timeout/write error không được chuyển thành success giả.
16. **Đã kiểm thử vận hành?** Disk pressure, failover, restart và phiên bản Redis trên môi trường tách biệt.
17. **Đã bảo vệ quyền?** Admin commands và file RDB không cho mọi application user chỉnh sửa.
18. **Đã quản lý cấu hình nguồn?** Hạn chế drift giữa runtime, redis.conf và hệ điều phối.
19. **Đã xem SLA của ứng dụng Java?** Metrics persistence chỉ là tín hiệu hệ thống, không thay nghiệp vụ ACK.
20. **Đã diễn tập xử lý sự cố?** Có runbook, người chịu trách nhiệm và phương án khôi phục đã thử.

## 25. Tài liệu tham khảo chính thức

- Redis — [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): snapshotting, copy-on-write, AOF và giới hạn durability.
- Redis — [BGSAVE](https://redis.io/docs/latest/commands/bgsave/): lưu nền, `SCHEDULE` và trạng thái trả về.
- Redis — [SAVE](https://redis.io/docs/latest/commands/save/): lưu đồng bộ và giới hạn blocking.
- Redis — [LASTSAVE](https://redis.io/docs/latest/commands/lastsave/): thời điểm lưu thành công gần nhất.
- Redis — [INFO](https://redis.io/docs/latest/commands/info/): các trường quan sát `persistence`.
- Redis — [CONFIG GET](https://redis.io/docs/latest/commands/config-get/), [CONFIG SET](https://redis.io/docs/latest/commands/config-set/), [CONFIG REWRITE](https://redis.io/docs/latest/commands/config-rewrite/): cấu hình runtime và lưu cấu hình.
- Redis — [MISCONF error](https://redis.io/docs/latest/develop/reference/errors/common/misconf/): nguyên nhân lỗi ghi do RDB/AOF và cách chẩn đoán.
- Redis — [redis.conf](https://github.com/redis/redis/blob/unstable/redis.conf): mô tả tùy chọn `save` và `stop-writes-on-bgsave-error`; kiểm tra phiên bản Redis thật thay vì dùng cấu hình `unstable` làm mặc định tuyệt đối.

**Kết luận:** lịch tạo RDB trong Redis là **điều kiện kết hợp thời gian và số thay đổi**, không phải cron cố định hay bảo đảm mất dữ liệu tối đa bằng chính con số `seconds`. `BGSAVE` giúp Redis tạo snapshot nền nhưng phản hồi “started” chưa chứng minh hoàn tất; cần kiểm tra `INFO persistence`, `LASTSAVE` và log. Khi RDB thất bại, `stop-writes-on-bgsave-error yes` có thể chủ động chặn ghi để cảnh báo rủi ro — đó là tín hiệu phải điều tra, **không phải lý do mặc định để tắt bảo vệ**. Kiến trúc bền vững cần phối hợp RDB/AOF, backup/restore, giám sát từng node, kiểm soát tài nguyên và xử lý lỗi an toàn trong ứng dụng Java.
