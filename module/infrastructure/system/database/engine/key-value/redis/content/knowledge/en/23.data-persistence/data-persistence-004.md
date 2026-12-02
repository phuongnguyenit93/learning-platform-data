# AOF, chính sách fsync và đánh đổi mất dữ liệu–độ trễ trong Redis

Redis thường được giới thiệu là cơ sở dữ liệu hoạt động chủ yếu trong bộ nhớ. Điều đó giúp xử lý String, Hash, Set, Sorted Set và Streams với độ trễ thấp, nhưng cũng đặt ra câu hỏi: **nếu tiến trình Redis, máy chủ hoặc nguồn điện gặp sự cố, dữ liệu đã ghi còn lại bao nhiêu?** Đặc biệt, một client Java nhận `OK` từ `SET` hoặc nhận giá trị mới từ `INCR` có được hiểu là dữ liệu đã nằm an toàn trên đĩa không?

**Append Only File (AOF)** là cơ chế lưu bền của Redis bằng cách ghi lại các thao tác làm thay đổi dữ liệu vào một chuỗi nhật ký có thể dùng để khôi phục trạng thái khi khởi động lại. Tham số `appendfsync` điều khiển tần suất Redis yêu cầu hệ điều hành đồng bộ dữ liệu AOF xuống thiết bị lưu trữ. Chọn `always`, `everysec` hay `no` không chỉ là một tùy chọn cấu hình: đó là **quyết định đánh đổi giữa thời gian phản hồi, tải I/O và cửa sổ dữ liệu có nguy cơ mất khi sự cố**.

Bài thuộc chương **Lưu trữ bền vững** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Nội dung kết nối với key/TTL, giao dịch, replication, cache, Redis Cluster, client Java và quan sát hiệu năng. Bạn sẽ hiểu cách AOF hoạt động, cách đọc đúng các chính sách fsync, vai trò của `BGREWRITEAOF` và AOF nhiều phần trên Redis 7+, phương pháp kiểm tra độ bền dữ liệu, xử lý lỗi đĩa và thiết kế một bài lab có thể tái hiện.

**Kết luận nền tảng:** `OK` ở cấp lệnh, dữ liệu hiện diện trong RAM, dữ liệu đã được `fsync`, dữ liệu đã đến replica và bản backup phục hồi được là **những mức bảo đảm khác nhau**.

## 1. Từ ghi vào RAM đến khả năng khôi phục sau sự cố

Xét một API lưu số lượt học:

```redis
SET edu:course:42:views 100
INCR edu:course:42:views
GET edu:course:42:views
```

Khi Redis đang hoạt động, kết quả cuối là `101`. Nếu Redis chỉ lưu trong RAM mà **không** có persistence, khởi động lại tiến trình sau sự cố có thể làm mất trạng thái này. AOF bổ sung một đường đi tới đĩa:

```mermaid
flowchart TD
    A["Java client gửi lệnh ghi"] --> B["Redis thực thi, cập nhật RAM"]
    B --> C["Ghi các thay đổi vào AOF"]
    C --> D["Dữ liệu trong buffer / page cache OS"]
    D --> E["fsync/fdatasync theo chính sách"]
    E --> F["Thiết bị lưu trữ"]
    F --> G["Khởi động lại: đọc AOF, khôi phục trạng thái"]
```

Sơ đồ giúp phân biệt **các tầng**; không nhất thiết mỗi lệnh tương ứng với một lần ghi thiết bị riêng. Redis và hệ điều hành có bộ đệm, gom nhiều thao tác, hệ thống tệp và thiết bị có cách xử lý flush khác nhau.

| Mốc | Đã có gì? | Chưa thể tự kết luận |
| --- | --- | --- |
| Redis áp dụng lệnh lên RAM | Kết quả khả dụng cho các lệnh đọc tiếp theo | Đã bền vững trên đĩa |
| Nội dung AOF được đưa tới bộ đệm hệ điều hành | Hệ điều hành đang giữ dữ liệu cần ghi | Mất điện không làm mất phần đó |
| `fsync` hoàn tất thành công | Hệ điều hành được yêu cầu đồng bộ dữ liệu liên quan | Không có rủi ro từ controller, phần cứng, corruption hoặc lỗi vận hành |
| Replica đã nhận thay đổi | Có thêm một bản dữ liệu trên node khác | Replica đã fsync hoặc không thể mất dữ liệu khi failover |
| Có backup đã kiểm tra phục hồi | Có phương án khôi phục độc lập | Backup chứa mọi thay đổi phát sinh sau thời điểm chụp |

Việc dùng **AOF không thay thế backup**. Nếu ứng dụng chạy nhầm `DEL`/`FLUSHDB`, AOF có thể ghi lại chính thao tác xóa ấy. Muốn phục hồi trạng thái trước lỗi vận hành cần bản sao lưu/điểm phục hồi được quản lý riêng.

## 2. AOF ghi gì, không ghi gì?

Về mặt ý tưởng, Redis ghi các **thao tác làm thay đổi trạng thái** để có thể tái tạo dữ liệu. Ví dụ, một chuỗi thao tác:

```redis
SET lab:aof:counter 10
INCRBY lab:aof:counter 5
HSET lab:aof:course:42 title "Redis" status published
SADD lab:aof:course:42:tags database cache
```

sẽ làm Redis có đủ thông tin để khôi phục các key với kết quả cuối tương ứng. AOF **không phải** file chứa tuần tự mọi `GET`, `HGET` hay `SCAN` chỉ đọc.

**Không suy rằng từng byte trong AOF giống chính xác lệnh người dùng đã gõ.** Redis có thể chuẩn hóa/lựa chọn cách ghi lại thao tác, và khi AOF được rewrite, nội dung được tạo lại từ trạng thái hiện tại thay vì phải giữ nguyên mọi bước lịch sử. Ví dụ counter sau hàng triệu `INCR` có thể được biểu diễn gọn bằng trạng thái cuối trong AOF mới.

Một số đặc điểm quan trọng:

- AOF phục vụ **khôi phục dữ liệu**, không phải audit trail bất biến của từng request.
- AOF có thể chứa nội dung key/value nhạy cảm; file, backup và volume phải được kiểm soát quyền.
- TTL và thời hạn key cần được bảo toàn về ngữ nghĩa sau restart; key đã quá hạn có thể bị loại khi khôi phục theo trạng thái/thời gian hết hạn.
- Lệnh Redis module/Redis Stack cần tính tương thích của module và phiên bản khi khôi phục, không mặc định một file AOF có thể tải trên mọi bản Redis lõi.
- Ghi AOF và đồng bộ AOF là **hai thao tác khác nhau**: `appendonly yes` chưa nói chính sách mất dữ liệu khi crash.

## 3. Bật AOF và đọc cấu hình thực tế

Các tham số cấu hình phổ biến trong `redis.conf`:

```conf
appendonly yes
appendfsync everysec
appendfilename "appendonly.aof"
appenddirname "appendonlydir"
aof-use-rdb-preamble yes
```

Đây là **một ví dụ cấu hình**, không phải nội dung mặc định của mọi bản phân phối. `appenddirname` và AOF nhiều phần xuất hiện trong những phiên bản Redis mới; kiểm tra trước khi áp dụng cho Redis cũ.

| Cấu hình | Ý nghĩa |
| --- | --- |
| `appendonly yes` | Bật cơ chế AOF |
| `appendonly no` | Không dùng AOF để ghi bền theo đường này |
| `appendfsync always` | Yêu cầu đồng bộ AOF rất thường xuyên, gắn với từng đợt ghi |
| `appendfsync everysec` | Đồng bộ AOF theo nhịp khoảng một giây |
| `appendfsync no` | Redis không chủ động fsync theo chính sách này; để hệ điều hành quyết định |
| `appendfilename` | Tên gốc của bộ AOF |
| `appenddirname` | Thư mục chứa các file AOF trên các bản hỗ trợ multi-part AOF |
| `aof-use-rdb-preamble` | Cho phép dùng dạng RDB để biểu diễn phần base AOF khi rewrite |

Kiểm tra instance **đang chạy**:

```redis
PING
INFO server
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET appendfilename
CONFIG GET appenddirname
CONFIG GET aof-use-rdb-preamble
INFO persistence
```

**Cấu hình runtime có thể khác file khởi động.** `CONFIG SET` thay đổi giá trị hiện tại cho những tùy chọn được hỗ trợ; không mặc nhiên chỉnh sửa `redis.conf` hoặc các tham số Docker/Helm để thay đổi còn tồn tại sau restart. `CONFIG REWRITE` cũng cần một file config hợp lệ và quyền ghi; không thực hiện mù quáng trên production.

Nếu Redis được quản lý bởi dịch vụ cloud, thao tác qua `CONFIG SET` có thể bị cấm hoặc không bền vững; cần dùng cơ chế cấu hình của nhà cung cấp.

## 4. Ba chính sách fsync: always, everysec, no

`fsync` là yêu cầu đồng bộ dữ liệu từ bộ đệm hệ điều hành đến lưu trữ. Redis hỗ trợ ba mức chính:

| `appendfsync` | Nguyên tắc | Điểm mạnh | Đánh đổi và rủi ro |
| --- | --- | --- | --- |
| **always** | Đồng bộ AOF rất thường xuyên theo thao tác ghi | Giảm đáng kể cửa sổ ghi đã xác nhận nhưng chưa được fsync trên primary | Chi phí I/O và độ trễ ghi cao hơn; phụ thuộc độ tin cậy của thiết bị |
| **everysec** | Redis lên lịch fsync khoảng mỗi giây, thường bằng tác vụ nền | Cân bằng throughput và độ trễ với độ bền tương đối tốt | Thường có nguy cơ mất khoảng một giây thay đổi gần nhất khi crash, **không phải giới hạn cứng** |
| **no** | Không chủ động fsync theo chu kỳ AOF; hệ điều hành quyết định lúc flush | Giảm chi phí fsync do Redis chủ động | Cửa sổ mất dữ liệu khi sự cố có thể lớn hơn và khó dự đoán |

### 4.1. `appendfsync always`

Ý tưởng là yêu cầu dữ liệu AOF được đồng bộ xuống đĩa rất sát với thời điểm lệnh ghi hoàn tất. Nếu thiết bị ghi chậm hoặc `fsync` có latency cao, đường xử lý ghi của Redis có thể chậm đáng kể, làm tăng p95/p99 và giảm throughput.

Không nên diễn giải `always` thành “tuyệt đối không bao giờ mất dữ liệu”. Thiết bị lưu trữ, firmware, cache của controller, filesystem, nguồn điện, cấu hình OS và lỗi phần cứng vẫn có thể làm cam kết lưu bền không đạt kỳ vọng. Đây là **mức chính sách phần mềm mạnh hơn**, không phải phép bảo đảm toán học trước mọi loại sự cố.

### 4.2. `appendfsync everysec`

Đây là lựa chọn cân bằng phổ biến. Redis thường thực hiện `fsync` theo nhịp khoảng **1 giây** ở nền, nên nếu hệ thống crash đột ngột, các thao tác mới nhất chưa được đồng bộ có thể bị mất khi phục hồi.

**“Khoảng một giây” là kỳ vọng vận hành trong điều kiện thông thường**, không phải RPO tối đa được bảo đảm cứng. Thiết bị chậm, fsync bị trì hoãn, tải I/O cao, lỗi hệ điều hành hoặc sự cố khi rewrite có thể làm khoảng mất dữ liệu lớn hơn. Redis có cơ chế ghi nhận những lần `fsync` bị trễ và có thể trì hoãn một số thao tác ghi khi fsync trước đó chưa xong để tránh đẩy thêm dữ liệu quá mức.

### 4.3. `appendfsync no`

Redis tiếp tục ghi nội dung AOF vào đường dữ liệu của hệ điều hành nhưng **không gọi fsync theo chính sách AOF thường kỳ**. Thời điểm dữ liệu được flush phụ thuộc kernel, filesystem, dirty-page settings và thiết bị. Không nên khẳng định “`no` luôn mất đúng 30 giây” hoặc “`no` chắc chắn không mất gì vì hệ điều hành tự lo”.

Chính sách `no` có thể phù hợp cho dữ liệu có thể tái tạo và chịu được mất dữ liệu lớn hơn, **không** nên là mặc định cho nghiệp vụ đòi hỏi RPO nghiêm ngặt mà chưa có phép đo và kế hoạch phục hồi.

## 5. Dòng thời gian: ACK, fsync và sự cố nguồn điện

Giả sử Java tăng counter vào các thời điểm:

```text
Thời gian (minh họa)
  12:00:00.100  INCR counter -> Redis trả 101
  12:00:00.450  INCR counter -> Redis trả 102
  12:00:00.900  INCR counter -> Redis trả 103
  12:00:01.000  fsync AOF hoàn thành (giả định)
  12:00:01.200  INCR counter -> Redis trả 104
  12:00:01.350  Máy chủ mất điện đột ngột
```

Nếu chính sách là `everysec` và mốc fsync mô phỏng diễn ra đúng như trên, dữ liệu sau mốc fsync cuối **có nguy cơ** chưa bền vững. Khi khởi động lại, counter có thể quay về **103** thay vì **104**, tùy những byte đã thực sự được thiết bị lưu.

Đây là **kịch bản giả định**, không phải lịch fsync mặc định chính xác của mọi Redis. Trong thực tế, `fsync` không phải đồng hồ hẹn giờ hoàn hảo, còn hệ điều hành có thể chủ động flush dữ liệu trước mốc yêu cầu.

### Ba mức “thành công” rất dễ bị đánh đồng

```text
Redis trả OK
    !=
Đã fsync trên primary
    !=
Đã được replica ghi bền
    !=
Đã có bản backup phục hồi được ngoài hệ thống
```

Một `INCR` chạy thành công trong RAM chỉ trả lời câu hỏi “Redis đã xử lý lệnh chưa?”, không trả lời được câu hỏi “nếu cùng lúc mất điện thì có khôi phục chắc chắn đúng giá trị đó không?”.

## 6. RPO, RTO và quyết định lựa chọn chính sách

Hai chỉ tiêu thiết kế quan trọng:

- **RPO (Recovery Point Objective):** lượng dữ liệu/tầm thời gian mất dữ liệu mà nghiệp vụ có thể chấp nhận sau sự cố.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để hệ thống trở lại hoạt động sau sự cố.

| Workload | Câu hỏi cần đặt | Gợi ý lựa chọn |
| --- | --- | --- |
| Cache khóa học có thể tái tạo từ SQL | Có chấp nhận mất toàn bộ Redis cache? | Có thể không cần AOF hoặc dùng chính sách nhẹ hơn |
| Bộ đếm lượt xem không phục vụ thanh toán | Mất vài lượt cuối có được không? | `everysec` có thể hợp lý sau khi kiểm chứng |
| Trạng thái công việc đang xử lý | Mất ~1 giây lệnh có tạo job thất lạc/lặp? | Cần idempotency, replay và có thể chọn durability cao hơn |
| Số dư hoặc ledger | Có chấp nhận mất một giao dịch đã xác nhận? | Không dựa một mình vào AOF; dùng hệ thống giao dịch có bảo đảm phù hợp |
| Hệ thống audit bắt buộc lưu bất biến | AOF có là lịch sử kiểm toán không? | Không; cần event log/audit storage và backup riêng |

**Không quyết định chỉ dựa vào tốc độ.** Một cache Redis dành cho dữ liệu tái tạo được có thể đặt RPO rộng và ưu tiên latency; một hệ thống ghi nhận đơn hàng phải xác định rõ luồng cam kết, khả năng replay, đối soát, multi-node failure và retention trước khi dùng Redis làm nguồn chính.

Trong phần mềm thực tế, RPO bằng “xấp xỉ một giây” khi chọn `everysec` **không phải SLA được Redis cam kết**. RPO mục tiêu phải được thiết kế và xác minh trên toàn bộ kiến trúc cùng backup/failover.

## 7. AOF và RDB: hai cơ chế lưu bền, hai công dụng

Redis có hai họ cơ chế persistence phổ biến:

| Tiêu chí | AOF | RDB snapshot |
| --- | --- | --- |
| Nguyên tắc | Nhật ký thao tác ghi/trạng thái được tái tạo | Ảnh chụp dữ liệu tại một thời điểm |
| Rủi ro mất thay đổi gần nhất | Phụ thuộc `appendfsync` và I/O | Phụ thuộc khoảng giữa các snapshot |
| Kích thước/chi phí | Có thể tăng nhanh, cần rewrite | Tập dữ liệu snapshot thường gọn |
| Khởi động/khôi phục | Đọc AOF, có thể cần replay phần incremental | Nạp ảnh dữ liệu |
| Tài nguyên lúc tạo | Write I/O, fsync, rewrite/fork | Fork, copy-on-write, disk I/O |
| Phù hợp với | Giảm cửa sổ mất dữ liệu gần nhất | Backup/snapshot và khởi động từ ảnh |

Redis có thể bật **cả RDB lẫn AOF**. Khi AOF được bật và khả dụng, Redis thường ưu tiên khôi phục từ AOF vì nó có thể phản ánh trạng thái mới hơn bản RDB.

**Không suy rằng bật cả hai có nghĩa một lệnh ghi đã được hai cơ chế commit nguyên tử.** RDB có lịch snapshot riêng, AOF có fsync riêng. Nên có kế hoạch backup theo phiên bản, lưu bản ngoài node và thử restore định kỳ.

Một số bản Redis mới cho phép **RDB preamble bên trong bộ AOF** khi rewrite. Đây không phải việc đánh đồng AOF và RDB: dữ liệu base có thể được mã hóa dạng ảnh RDB, rồi các thay đổi mới được ghi vào incremental AOF.

## 8. AOF nhiều phần trên Redis 7+: base, incremental và manifest

Redis 7 giới thiệu cách quản lý **multi-part AOF** để tối ưu quá trình rewrite và chuyển đổi các file.

```text
data/
  appendonlydir/
    appendonly.aof.manifest
    appendonly.aof.1.base.rdb       (hoặc .base.aof)
    appendonly.aof.1.incr.aof

Tên, số thứ tự và số lượng file là ví dụ; thực tế thay đổi theo rewrite.
```

Các thành phần:

- **Base AOF:** biểu diễn trạng thái dữ liệu nền tại mốc rewrite; có thể dùng định dạng RDB preamble hoặc các lệnh dạng AOF.
- **Incremental AOF:** chứa những thay đổi mới hơn trạng thái base, theo tiến trình ghi.
- **Manifest:** ghi nhận những file AOF thuộc bộ hiện hành và thứ tự cần nạp.

```mermaid
flowchart LR
    A["Trạng thái Redis tại rewrite"] --> B["Base AOF mới"]
    C["Writes phát sinh song song"] --> D["Incremental AOF"]
    B --> E["Manifest hợp lệ"]
    D --> E
    E --> F["Restart: nạp base rồi incremental"]
```

**Không** tự tay xóa/sửa một file `.incr.aof` chỉ vì đã có `.base.rdb`: manifest và cả bộ file phối hợp để bảo toàn các thay đổi. Cũng không chỉ sao chép mỗi file `appendonly.aof.manifest` mà bỏ các file nó tham chiếu.

Lệnh kiểm tra trong lab:

```redis
CONFIG GET appendfilename
CONFIG GET appenddirname
CONFIG GET aof-use-rdb-preamble
INFO persistence
```

Cấu trúc AOF ở Redis cũ có thể khác (ví dụ dạng một file AOF chính). Khi hướng dẫn phục hồi, phải dựa vào **phiên bản và định dạng thực tế**, không ghép file theo suy đoán.

## 9. Vì sao cần AOF rewrite?

Một key bị tăng 1 triệu lần không cần giữ nguyên 1 triệu lệnh `INCR` trong bộ nhật ký mãi mãi chỉ để khôi phục giá trị cuối. AOF rewrite tạo lại một biểu diễn **gọn hơn** của trạng thái hiện có.

```redis
BGREWRITEAOF
INFO persistence
```

`BGREWRITEAOF` yêu cầu Redis thực hiện rewrite ở nền (thường thông qua tiến trình con trên các hệ hỗ trợ fork). Trong khi rewrite chạy, Redis vẫn phục vụ lệnh bình thường và những thay đổi mới tiếp tục được ghi nhận theo cơ chế AOF tương ứng.

### Rewrite khác việc dừng ghi như thế nào?

1. Redis bắt đầu tạo một base AOF mới từ dữ liệu hiện có.
2. Những thao tác ghi trong thời gian rewrite được lưu vào phần incremental cần thiết.
3. Khi base mới hoàn tất và đủ điều kiện, Redis chuyển bộ AOF hiện hành theo quy trình an toàn của phiên bản.
4. Các file cũ không còn cần thiết được dọn theo cơ chế quản lý AOF, không tự xóa thủ công.

**Rewrite không có nghĩa bỏ qua những lệnh ghi phát sinh trong lúc rewrite.** Nhưng nó có chi phí: fork, copy-on-write (COW), CPU, I/O, băng thông đĩa và không gian lưu trữ tạm thời có thể tăng mạnh.

### Tự động rewrite theo kích thước

Cấu hình thường gặp:

```conf
auto-aof-rewrite-percentage 100
auto-aof-rewrite-min-size 64mb
```

Đây là **giá trị minh họa thường dùng**, không phải cấu hình bắt buộc. Redis cân nhắc rewrite khi AOF tăng đủ tỷ lệ so với mốc trước cùng một ngưỡng dung lượng tối thiểu. Không dùng các ngưỡng này như một bảo đảm kích thước AOF không bao giờ vượt một giới hạn.

Trong môi trường nhiều ghi, một rewrite không thành công có thể làm AOF tiếp tục phình to; theo dõi `aof_rewrite_in_progress`, `aof_last_bgrewrite_status` và dung lượng còn trống.

## 10. Rewrite, fsync và cấu hình no-appendfsync-on-rewrite

Rewrite tạo tải đĩa và có thể cạnh tranh I/O với fsync AOF. Redis có tùy chọn:

```conf
no-appendfsync-on-rewrite no
```

Khi giữ giá trị `no`, Redis tiếp tục cố gắng thực hiện fsync theo chính sách thông thường trong lúc rewrite, dù có thể làm tăng độ trễ hoặc làm fsync bị trễ vì đĩa bận.

Khi chuyển thành `yes` (ở những bản Redis hỗ trợ), Redis có thể **tạm không gọi fsync AOF bình thường trong lúc một tiến trình nền ghi đĩa như rewrite/snapshot** để giảm cạnh tranh I/O. Đánh đổi quan trọng: **cửa sổ mất dữ liệu khi crash có thể lớn hơn**, ngay cả khi `appendfsync everysec` là chính sách đã chọn.

| Thiết lập | Lợi ích tiềm năng | Rủi ro |
| --- | --- | --- |
| `no-appendfsync-on-rewrite no` | Giữ nhịp đồng bộ theo fsync policy tốt hơn | Tải I/O và latency lúc rewrite |
| `no-appendfsync-on-rewrite yes` | Có thể giảm độ trễ do fsync cạnh tranh với rewrite | Tăng khoảng thời gian dữ liệu chưa được fsync |

**Đây không phải “bật yes để tối ưu miễn phí”.** Nếu yêu cầu RPO nghiêm ngặt, phải đánh giá riêng khoảng thời gian rewrite, disk latency, tốc độ ghi và chính sách fsync, không chỉ benchmark khi hệ thống rảnh.

## 11. Những lỗi khiến AOF không bảo đảm được dữ liệu

### 11.1. Hết dung lượng đĩa hoặc filesystem lỗi

Nếu volume AOF đầy, read-only, bị ngắt kết nối hoặc có lỗi ghi, Redis không thể bền vững hóa dữ liệu như bình thường. Tác động đến lệnh ghi phụ thuộc loại lỗi, thời điểm và Redis version. Có tình huống lệnh bị từ chối hoặc server gặp vấn đề nghiêm trọng; **không được tiếp tục coi mọi phản hồi đã nhận là cam kết bền vững**.

Cần theo dõi:

```redis
INFO persistence
INFO memory
INFO stats
```

Các trường hữu ích (tùy phiên bản) như `aof_last_write_status`, `aof_last_bgrewrite_status`, `aof_delayed_fsync`, `aof_pending_bio_fsync`, `aof_current_size`, `aof_base_size` và trạng thái rewrite. Ngoài Redis, giám sát **dung lượng volume, IOPS, disk latency, filesystem errors và log OS**.

### 11.2. Crash tạo phần cuối AOF không trọn vẹn

Một tiến trình hoặc máy bị dừng đột ngột giữa lúc ghi AOF có thể để lại command chưa đủ byte ở **cuối file**. Redis có cấu hình `aof-load-truncated` liên quan đến cách xử lý phần cuối bị cắt khi khởi động.

```redis
CONFIG GET aof-load-truncated
```

Ở cấu hình/phiên bản cho phép, Redis có thể **chấp nhận và cắt phần cuối không đầy đủ** để khởi động, đồng nghĩa mất những thay đổi không thể khôi phục từ phần đuôi. Trường hợp lỗi/corruption **ở giữa file** hoặc manifest không hợp lệ không thể xem như một đoạn đuôi bình thường và có thể khiến Redis không khởi động.

### 11.3. Phục hồi AOF bị hỏng

**Không tự chỉnh file AOF khi Redis còn chạy.** Quy trình xử lý có kiểm soát:

1. Cách ly node ảnh hưởng, tránh tiếp tục ghi vào dữ liệu nghi hỏng.
2. Giữ **bản sao nguyên trạng** của toàn bộ bộ AOF và manifest phục vụ điều tra.
3. Kiểm tra log khởi động Redis, lỗi thiết bị và trạng thái replica/backup.
4. Nếu cần dùng công cụ `redis-check-aof`, đọc đúng hướng dẫn và version, kiểm tra **bản sao**, hiểu rõ tùy chọn sửa có thể **cắt bỏ dữ liệu**.
5. Khôi phục từ bản backup/replica phù hợp, chạy kiểm tra tính đúng dữ liệu nghiệp vụ rồi mới đưa traffic trở lại.

**Không dùng `redis-check-aof --fix` một cách mù quáng trên file duy nhất của production.** Sửa file có thể giải quyết lỗi định dạng bằng cách loại bỏ phần dữ liệu; không có nghĩa khôi phục những thay đổi đã mất.

## 12. Redis replication, WAIT và WAITAOF

Replication và persistence giải quyết **những rủi ro khác nhau**:

- **Replication:** chuyển các thay đổi từ primary tới replica; cải thiện khả năng phục vụ khi một node hỏng nhưng có thể tồn tại replication lag.
- **AOF:** lưu các thay đổi trên thiết bị lưu trữ của node theo chính sách đã cấu hình.
- **Backup:** giữ một bản dữ liệu độc lập để phục hồi sau xóa nhầm, corruption hoặc sự cố lớn.

`WAIT` có thể yêu cầu chờ một số replica xác nhận đã nhận các thao tác trước đó trên connection:

```redis
WAIT 1 2000
```

Ví dụ trên yêu cầu chờ tối đa 2.000 ms để có 1 replica xác nhận mức replication liên quan. **`WAIT` không đồng nghĩa replica đã fsync AOF**, và không biến Redis replication thành một hệ thống đồng thuận có cam kết exactly-once.

### WAITAOF: khi ứng dụng cần chờ fsync có ý thức

Trên các phiên bản Redis hỗ trợ `WAITAOF` (Redis 7.2+), có thể yêu cầu chờ việc đồng bộ AOF của các thao tác trước đó trên **cùng connection** theo số local/replica mong muốn:

```redis
WAITAOF 1 0 2000
```

Tham số theo thứ tự: **numlocal, numreplicas, timeout (ms)**. Ví dụ yêu cầu chờ AOF local được đồng bộ và không yêu cầu replica, tối đa 2.000 ms. Kết quả trả về cho biết **số lượng local/replica thực sự đạt mức yêu cầu**, không nên suy rằng cứ lệnh hết thời gian là điều kiện đã đạt. Cần kiểm tra capability server, AOF đang bật và hỗ trợ của client trước khi dùng.

**Lưu ý:** `WAITAOF` chờ mức đồng bộ AOF, không phải distributed transaction hay lời bảo đảm chống lỗi thiết bị độc lập. Nó cũng không thay thế backup. Trong Redis Cluster, replica, failover và chuyển connection, phải xác minh semantics trên đúng topology thực tế.

### Độ bền không giải quyết retry/idempotency

Nếu Java gửi `INCR` rồi mất mạng **trước khi nhận reply**, lệnh có thể đã chạy, thậm chí đã fsync. Retry `INCR` ngay có thể làm counter tăng hai lần. `appendfsync always` cũng không giải quyết bài toán này. Cần event/request ID và cơ chế dedup/đối soát ở tầng nghiệp vụ.

## 13. Giao dịch, Lua và Streams dưới góc nhìn AOF

### MULTI/EXEC không tự làm lệnh ghi bền hơn

`MULTI/EXEC` đảm bảo các lệnh queue được thực thi theo thứ tự, không bị lệnh client khác chen vào giữa khi `EXEC` chạy. Nó **không tự nâng `appendfsync everysec` thành `always`**. Ngoài ra, khi một lệnh bên trong `EXEC` lỗi runtime, Redis có thể vẫn thực thi các lệnh khác; đây không phải transaction có rollback.

### Lua/Functions cũng có giới hạn tương tự

Một Lua script giúp kiểm tra–ghi trong một lần xử lý server-side nhưng không tự khiến dữ liệu được fsync ngay nếu chính sách AOF chưa yêu cầu. Nếu script lỗi sau một thao tác ghi, Redis cũng không tự rollback thao tác ấy.

### Redis Streams cần quan tâm RPO

`XADD`, `XACK` và thay đổi consumer group là những thay đổi dữ liệu Redis. Nếu ứng dụng dùng Streams làm hàng đợi công việc, mất các thao tác mới nhất khi crash có thể gây mất event hoặc làm trạng thái xử lý thay đổi sau restart. Đừng suy chỉ vì Stream có ID và consumer group là mọi entry/ACK đã được ghi bền.

Thiết kế đáng tin cần phối hợp:

| Lớp | Câu hỏi |
| --- | --- |
| Producer | Event có ID bất biến để dedup sau retry? |
| Redis persistence | Chính sách AOF có phù hợp RPO không? |
| Consumer | Xử lý idempotent và `XACK` đúng sau side effect? |
| Database | Có outbox hoặc giao dịch khi ghi dữ liệu nghiệp vụ không? |
| Recovery | Khi Redis restart/replica failover, ai đối soát event còn thiếu? |

Một bài thực hành có `XADD` chạy thành công chưa đủ để chứng minh cơ chế giao việc có khả năng chịu **crash ở bất kỳ thời điểm nào**.

## 14. Khởi động lại: AOF được nạp như thế nào?

Khi Redis khởi động với AOF được bật, nó đọc bộ AOF hiện hành (trên bản mới có thể gồm base, incremental và manifest) để dựng lại trạng thái bộ nhớ. Quá trình này cần:

- Volume và file AOF vẫn tồn tại ở đường dẫn đúng.
- Quyền đọc và metadata/manifest hợp lệ.
- Phiên bản Redis và module cần thiết tương thích với định dạng/lệnh được lưu.
- Đủ RAM/đĩa để dựng dữ liệu, tránh khởi động trong tình trạng cạn tài nguyên.
- Không có corruption vượt khả năng xử lý an toàn của Redis.

Nếu vừa bật RDB vừa bật AOF, **AOF được ưu tiên nạp khi hoạt động đúng**, vì thường chứa những thay đổi mới hơn snapshot.

### Restart có giống crash không?

**Không.** Dừng Redis có kiểm soát qua `SHUTDOWN` hay một tín hiệu dừng bình thường có thể cho Redis cơ hội đóng và đồng bộ file. Một bài lab `docker stop` rồi start lại **chứng minh dữ liệu có thể khôi phục sau restart bình thường**, nhưng **không đo chính xác dữ liệu có thể mất khi mất điện bất ngờ**.

Muốn đo khả năng chịu crash phải có môi trường thí nghiệm bị cách ly hoàn toàn, kế hoạch bảo toàn dữ liệu, mô hình failure injection được chấp nhận và kiểm tra dữ liệu sau mỗi lần. Không dùng thử nghiệm cắt điện/kill production để suy đoán RPO.

## 15. Java client: nhận OK không có nghĩa đã ghi bền

Một đoạn Java Jedis đơn giản:

```java
import redis.clients.jedis.JedisPooled;

public class AofDurabilityDemo {
    public static void main(String[] args) {
        // Chỉ minh họa trên Redis lab đã cấu hình AOF.
        try (JedisPooled jedis = new JedisPooled("127.0.0.1", 6379)) {
            String key = "lab:aof:java:views";
            jedis.set(key, "100");

            long newValue = jedis.incr(key);
            System.out.println("Redis acknowledged value: " + newValue); // 101

            String current = jedis.get(key);
            System.out.println("Current Redis value: " + current); // "101"
        }
    }
}
```

Jedis có thể cần cấu hình URL, TLS, auth, timeout và pool theo phiên bản và môi trường. Đoạn trên **không xác nhận fsync**: `newValue = 101` nghĩa là Redis đã trả phản hồi thao tác trong lần gọi đó.

### Khi nghiệp vụ muốn cam kết bền mạnh hơn

Một luồng minh họa:

```text
1. Gửi SET/INCR/XADD trên Redis connection được kiểm soát.
2. Nhận reply thành công ở cấp lệnh.
3. Nếu server hỗ trợ và yêu cầu, gửi WAITAOF trên cùng connection.
4. Kiểm tra số local/replica đã đạt điều kiện, xử lý timeout riêng.
5. Ghi lại ID nghiệp vụ và làm rõ chính sách retry khi mạng lỗi.
```

**Với connection pool:** không gửi `WAITAOF` trên một connection bất kỳ khác với connection vừa gửi lệnh ghi rồi tin rằng nó chờ đúng luồng command của mình. Các lệnh theo connection có semantics riêng; dùng API phù hợp hoặc connection chuyên dụng và kiểm thử rõ ràng.

Nếu Redis chỉ là cache, đôi khi không cần chờ fsync; nếu Redis giữ trạng thái thiết yếu, vấn đề lớn hơn là **toàn bộ kiến trúc** (backup, replica, idempotency, hồi phục), không chỉ thêm một lệnh Java.

## 16. Quan sát độ trễ, disk I/O và tình trạng AOF

Lệnh quản trị nên biết:

```redis
INFO persistence
INFO stats
INFO memory
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET no-appendfsync-on-rewrite
CONFIG GET auto-aof-rewrite-percentage
CONFIG GET auto-aof-rewrite-min-size
```

Một số chỉ số `INFO persistence` tùy phiên bản:

| Trường | Cách đọc |
| --- | --- |
| `aof_enabled` | AOF hiện có bật không |
| `aof_rewrite_in_progress` | Có rewrite đang chạy không |
| `aof_last_bgrewrite_status` | Rewrite gần nhất thành công hay thất bại |
| `aof_last_write_status` | Ghi AOF có báo lỗi không |
| `aof_current_size` | Dung lượng AOF hiện tại ước lượng theo Redis |
| `aof_base_size` | Mốc base để đánh giá tăng trưởng |
| `aof_pending_bio_fsync` | Công việc fsync nền đang chờ, nếu phiên bản xuất trường |
| `aof_delayed_fsync` | Số lần ghi nhận fsync bị trì hoãn |
| `aof_last_cow_size` | Bộ nhớ COW từ lần rewrite gần nhất, nếu khả dụng |

**Không chỉ xem một counter.** `aof_delayed_fsync` tăng có thể gợi ý I/O đang kẹt, nhưng phải đối chiếu với disk utilization, `iowait`, thời gian fsync, swap, cgroup, latency Redis và backup jobs.

Các phép đo nên có:

1. Throughput và p50/p95/p99 của thao tác ghi ở ứng dụng.
2. Tần suất `fsync` chậm, write error, rewrite failure và disk full.
3. Độ dài/chu kỳ rewrite, mức tăng AOF trong giờ cao điểm.
4. Kích thước AOF, không gian trống còn lại, IOPS/latency của volume.
5. Thời gian startup/restore từ bộ AOF lớn.
6. Số lần failover và khoảng dữ liệu cần đối soát sau sự cố.

`SLOWLOG` có thể giúp nhận diện lệnh Redis tốn CPU, nhưng không đo đầy đủ network và disk fsync ngoài đường xử lý lệnh. Muốn đo tail latency cần cả số liệu OS, Redis và Java.

## 17. Bài lab Docker: cấu hình, fsync và restart có kiểm soát

**Chỉ thực hành trên Redis riêng.** Những câu lệnh dưới đây là hướng dẫn để người học tự chạy, không phải kết quả đã được thực thi khi soạn bài. Chúng dùng Docker trên môi trường có shell tương thích POSIX/Bash. Không chạy trên volume, instance hoặc máy chủ chứa dữ liệu production.

### Bước A — Khởi tạo volume và Redis có AOF

```bash
docker volume create redis-aof-lab-data
docker pull redis:7.4
docker run --name redis-aof-lab --rm -d -v redis-aof-lab-data:/data redis:7.4 redis-server --appendonly yes --appendfsync everysec --save ""
docker exec redis-aof-lab redis-cli PING
```

Ý nghĩa:

- `-v redis-aof-lab-data:/data` gắn **named volume** giữ file sau khi container bị xóa.
- `--rm` chỉ dọn **container** khi dừng, không xóa named volume.
- `--appendonly yes` bật AOF.
- `--appendfsync everysec` đặt chính sách đồng bộ ban đầu.
- `--save ""` tắt lịch snapshot RDB cho **lab này** để dễ tập trung vào AOF; không khuyến nghị tắt RDB trên production chỉ vì học AOF.
- Không publish Redis port ra host, giảm nguy cơ thao tác nhầm từ ứng dụng bên ngoài.

### Bước B — Xác nhận chính sách trước khi ghi

```bash
docker exec redis-aof-lab redis-cli CONFIG GET appendonly
docker exec redis-aof-lab redis-cli CONFIG GET appendfsync
docker exec redis-aof-lab redis-cli INFO persistence
```

Kỳ vọng: AOF đang bật, `appendfsync` là `everysec`. Nếu image/version có những tên trường khác ví dụ trong bài, ưu tiên output thực tế và tài liệu bản đó.

### Bước C — Ghi dữ liệu và kiểm tra ở Redis

```bash
docker exec redis-aof-lab redis-cli SET lab:aof:course:42 "Redis"
docker exec redis-aof-lab redis-cli SET lab:aof:counter 100
docker exec redis-aof-lab redis-cli INCR lab:aof:counter
docker exec redis-aof-lab redis-cli HSET lab:aof:stats:42 completed 10 active 3
docker exec redis-aof-lab redis-cli GET lab:aof:counter
docker exec redis-aof-lab redis-cli HGETALL lab:aof:stats:42
```

Kỳ vọng counter là `101`; Hash có hai field. Những lệnh này xác nhận **RAM của Redis chứa dữ liệu**, không tự chứng minh dữ liệu đã fsync.

### Bước D — Quan sát file AOF theo phiên bản

```bash
docker exec redis-aof-lab redis-cli CONFIG GET appenddirname
docker exec redis-aof-lab redis-cli CONFIG GET appendfilename
docker exec redis-aof-lab sh -c 'ls -lah /data/appendonlydir'
```

Nếu Redis 7.4 dùng thư mục mặc định `appendonlydir`, sẽ thấy các file AOF và manifest tương ứng. Không tự thay đổi hoặc xóa file khi Redis còn chạy. Nếu đường dẫn khác do cấu hình, đọc giá trị `dir`, `appenddirname` và `appendfilename` trước khi kiểm tra.

### Bước E — Thay đổi appendfsync trong lab

```bash
docker exec redis-aof-lab redis-cli CONFIG SET appendfsync always
docker exec redis-aof-lab redis-cli CONFIG GET appendfsync
docker exec redis-aof-lab redis-cli INCR lab:aof:counter

docker exec redis-aof-lab redis-cli CONFIG SET appendfsync no
docker exec redis-aof-lab redis-cli CONFIG GET appendfsync
docker exec redis-aof-lab redis-cli INCR lab:aof:counter

docker exec redis-aof-lab redis-cli CONFIG SET appendfsync everysec
docker exec redis-aof-lab redis-cli CONFIG GET appendfsync
```

Sau bước này counter dự kiến là `103` nếu mọi command thành công. Những lệnh `CONFIG SET` là thay đổi runtime **chỉ trên Redis lab**. Nếu container khởi động lại, tham số startup đặt `everysec` sẽ có hiệu lực; không suy rằng giá trị runtime được lưu vào file cấu hình.

**Không dùng một vài lệnh `INCR` để kết luận `always` chậm hơn bao nhiêu phần trăm.** Cần benchmark có tải và đo disk latency, đặc biệt trong lúc rewrite hoặc có nhiều connection.

### Bước F — Thử rewrite và theo dõi trạng thái

```bash
docker exec redis-aof-lab redis-cli BGREWRITEAOF
docker exec redis-aof-lab redis-cli INFO persistence
docker exec redis-aof-lab sh -c 'ls -lah /data/appendonlydir'
```

`BGREWRITEAOF` bắt đầu tác vụ nền; output `INFO persistence` ngay sau đó có thể cho biết rewrite **đang chạy**. Chỉ đánh giá trạng thái cuối khi rewrite đã kết thúc và `aof_last_bgrewrite_status` thành công; không giả định sau một lệnh `BGREWRITEAOF` là file mới đã hoàn tất.

### Bước G — Dừng sạch và khởi động lại từ cùng volume

```bash
docker stop redis-aof-lab
docker run --name redis-aof-lab --rm -d -v redis-aof-lab-data:/data redis:7.4 redis-server --appendonly yes --appendfsync everysec --save ""
docker exec redis-aof-lab redis-cli GET lab:aof:counter
docker exec redis-aof-lab redis-cli GET lab:aof:course:42
docker exec redis-aof-lab redis-cli HGETALL lab:aof:stats:42
```

Kỳ vọng counter `103`, tên khóa học `"Redis"` và Hash được khôi phục. Đây là **restart có kiểm soát**: không dùng nó để kết luận giới hạn mất dữ liệu khi crash đột ngột hoặc power failure.

### Bước H — Dọn lab một cách có kiểm soát

```bash
docker exec redis-aof-lab redis-cli UNLINK lab:aof:course:42 lab:aof:counter lab:aof:stats:42 lab:aof:java:views
docker stop redis-aof-lab
```

**Named volume vẫn tồn tại** sau khi stop container `--rm`. Nếu chỉ muốn kết thúc lab, giữ volume để xem lại. Chỉ khi đã xác minh đúng tên volume **do chính bạn tạo** và không còn cần dữ liệu, mới chủ động dùng lệnh xóa volume của Docker. Không dùng `FLUSHALL`/`FLUSHDB`, không xóa thư mục AOF hay volume của ứng dụng khác.

## 18. Bài tập phân tích sự cố và lựa chọn chính sách

### Tình huống A — Cache từ PostgreSQL

Redis giữ cache các object khóa học, có thể dựng lại từ database. AOF bị tắt, Redis restart làm cache trống.

**Câu hỏi:** đây có nhất thiết là mất dữ liệu nghiệp vụ không? Ứng dụng cần làm gì khi cache miss hàng loạt?

**Gợi ý:** nguồn có thẩm quyền còn dữ liệu; cần cache-aside, backpressure, giới hạn cache stampede và kế hoạch warm-up. Bật `appendfsync always` có thể làm mất lợi thế latency mà không cải thiện tính đúng nghiệp vụ tương xứng.

### Tình huống B — Counter dùng `everysec`

Java nhận `INCR` trả 500, sau đó primary bị mất điện trước fsync kế tiếp. Khi khôi phục, Redis có thể trở về 498.

**Câu hỏi:** vì sao response 500 không chứng minh đã fsync? Có thể xác định chính xác số thao tác mất chỉ từ `appendfsync everysec` không?

**Gợi ý:** không; con số cụ thể tùy lịch fsync, dữ liệu OS/đĩa thực sự bền vững và lỗi. Thiết kế phải có RPO, đối soát hoặc event log nếu counter có ý nghĩa nghiệp vụ.

### Tình huống C — Rewrite làm p99 tăng

`aof_delayed_fsync` tăng, disk I/O đạt ngưỡng và p99 của `SET` xấu đi khi `BGREWRITEAOF` chạy.

**Câu hỏi:** có nên bật ngay `no-appendfsync-on-rewrite yes`?

**Gợi ý:** không tự động. Đo fork/COW, IOPS, bandwidth và tải khác, kiểm tra dung lượng; tùy chọn đó có thể tăng cửa sổ mất dữ liệu. Có thể cần volume nhanh hơn, giới hạn rewrite/tải, hoặc điều chỉnh kiến trúc theo RPO.

### Tình huống D — Replica mới được chọn làm primary

Primary cũ vừa trả `OK`, replica chưa nhận kịp thay đổi và xảy ra failover.

**Câu hỏi:** bật AOF `always` trên primary cũ có bảo đảm replica mới chứa thay đổi đó không?

**Gợi ý:** không. Primary durability và replica replication là hai tầng khác nhau. Cần chiến lược failover/replication, tiêu chí chấp nhận dữ liệu và đối soát.

### Tình huống E — AOF có đuôi bị cắt

Redis không khởi động do AOF bị cắt/corrupt. Một người đề xuất chạy ngay công cụ fix trên file duy nhất.

**Câu hỏi:** rủi ro là gì? Bước đầu nên làm gì?

**Gợi ý:** bảo toàn bản gốc, kiểm tra log và tình trạng đĩa, xem backup/replica, chỉ thao tác sửa trên bản sao có kế hoạch. Một tool sửa có thể phải cắt bỏ dữ liệu và không thể tự phục hồi các thay đổi đã mất.

## 19. Xử lý sự cố và checklist triển khai

| Triệu chứng | Cần kiểm tra | Không nên kết luận vội |
| --- | --- | --- |
| Redis restart, key biến mất | AOF/RDB bật chưa, volume có persist không | “`SET OK` chắc chắn đồng nghĩa có AOF” |
| `appendonly yes` nhưng vẫn mất thay đổi cuối | Chính sách fsync, lịch crash, disk | “AOF không hoạt động” |
| p99 ghi tăng khi chọn `always` | fsync latency, IOPS, TLS/network, tải command | “Redis luôn chậm vì String/Hash” |
| `aof_delayed_fsync` tăng | Disk bận, fsync nền chậm, rewrite | “RPO vẫn chắc chắn đúng 1 giây” |
| AOF tăng quá nhanh | Rewrite chưa chạy/thất bại, write rate, ngưỡng | “AOF luôn tự giữ kích thước nhỏ” |
| `BGREWRITEAOF` thất bại | Log, fork/COW, RAM, disk free, quyền | “Chỉ cần gọi rewrite liên tục” |
| Không thấy một file appendonly.aof duy nhất | Redis 7 multi-part AOF, manifest | “Không có AOF” |
| Đã có replica nhưng mất giao dịch sau failover | Replication lag, policy failover, fsync replica | “`WAIT` là bảo đảm fsync” |
| Backup AOF không tải được | Thiếu file/manifest, version/module, corruption | “Chỉ cần copy một file .aof” |
| Java timeout khi `INCR` | Side effect đã chạy hay chưa không rõ | “Retry ngay chắc chắn an toàn” |
| Disk đầy hoặc chỉ đọc | Lỗi ghi AOF, fsync, filesystem | “Dữ liệu mới vẫn luôn bền vững” |

**Checklist trước production:**

1. Định nghĩa RPO/RTO cho từng loại key và nguồn dữ liệu có thẩm quyền.
2. Chọn `appendonly` và `appendfsync` dựa vào rủi ro nghiệp vụ, không chỉ benchmark throughput.
3. Kiểm tra thật `CONFIG GET` và `INFO persistence` sau deployment/restart.
4. Đảm bảo volume AOF tồn tại ngoài vòng đời container/process và có dung lượng dự phòng.
5. Giám sát `aof_last_write_status`, rewrite, fsync delay, disk free và độ trễ p95/p99.
6. Tính chi phí copy-on-write, không gian đĩa tạm và thời gian rewrite trong giờ cao điểm.
7. Đánh giá riêng `no-appendfsync-on-rewrite` nếu muốn thay đổi.
8. Có replica/failover phù hợp, nhưng **không** coi replica là backup hoặc AOF là giao dịch đa node.
9. Nếu cần, kiểm tra hỗ trợ `WAITAOF` và thứ tự command trên **cùng connection**.
10. Giữ backup độc lập, mã hóa/quyền truy cập phù hợp và **thử phục hồi thật**.
11. Kiểm tra chiến lược retry/idempotency khi client mất phản hồi.
12. Có runbook phục hồi AOF/manifest bị lỗi mà không làm hỏng bằng chứng/dữ liệu gốc.

## 20. Câu hỏi tự kiểm tra

1. AOF nhằm giải quyết rủi ro gì khi Redis lưu phần lớn dữ liệu trong RAM?
2. Phân biệt dữ liệu đã nằm trong RAM, đã được ghi vào page cache, đã fsync và đã được backup.
3. Tại sao `SET key value` trả `OK` không chứng minh dữ liệu đã tồn tại sau sự cố mất điện?
4. `appendfsync always`, `everysec` và `no` khác nhau ở hành vi đồng bộ và chi phí độ trễ như thế nào?
5. Vì sao với `everysec` không được cam kết RPO tối đa đúng một giây trong mọi tình huống?
6. Khi `no-appendfsync-on-rewrite yes`, đánh đổi quan trọng nhất là gì?
7. AOF rewrite có phải xóa các lệnh lịch sử để Redis “quên” giá trị cuối không? Redis 7 xử lý base/incremental/manifest ra sao?
8. Vì sao không được chỉ copy một file `.base.rdb` mà bỏ incremental AOF và manifest?
9. AOF khác snapshot RDB như thế nào về cách ghi, chi phí và phục hồi?
10. Tại sao restart bình thường bằng `docker stop` không thể dùng làm bằng chứng về khả năng chịu power loss?
11. `WAIT` khác `WAITAOF` thế nào? Một lệnh nào bảo đảm đã có backup ngoài máy chủ không?
12. Vì sao `INCR` được fsync rồi nhưng retry sau timeout vẫn có thể gây tăng counter hai lần?
13. `aof_delayed_fsync` tăng trong rewrite là dấu hiệu để điều tra những thông số OS/đĩa nào?
14. Khi AOF cuối file bị cắt, vì sao bước đầu tiên không nên là sửa trực tiếp file duy nhất?
15. Khi Redis là cache có thể dựng lại từ PostgreSQL, nên cân nhắc AOF và cache stampede ra sao?
16. Nếu Redis đang giữ Streams của job có tác dụng ngoài hệ thống, persistence có thay thế idempotency và đối soát không?

**Ghi nhớ:** **AOF ghi lại thay đổi dữ liệu để Redis có thể khôi phục sau restart**; `appendfsync` quyết định nhịp yêu cầu đồng bộ AOF xuống đĩa và do đó ảnh hưởng trực tiếp tới **độ trễ ghi–cửa sổ mất dữ liệu**. `always` ưu tiên độ bền với chi phí I/O cao; `everysec` thường là điểm cân bằng nhưng **không cam kết mất tối đa đúng một giây**; `no` phụ thuộc nhiều hơn vào hệ điều hành. Redis 7+ có **multi-part AOF** gồm base, incremental và manifest; `BGREWRITEAOF` giúp gom trạng thái nhưng tạo tải fork/COW/đĩa. Phải phân biệt **ACK, fsync, replication, backup và tính đúng nghiệp vụ**, theo dõi lỗi I/O, thử khôi phục và không retry những lệnh có side effect sau timeout một cách mù quáng.

### Tài liệu tham khảo chính thức

- [Redis persistence — AOF, RDB và rewrite](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).
- [BGREWRITEAOF — rewrite AOF ở nền](https://redis.io/docs/latest/commands/bgrewriteaof/).
- [CONFIG GET — kiểm tra cấu hình Redis đang chạy](https://redis.io/docs/latest/commands/config-get/).
- [INFO — chỉ số persistence và giám sát](https://redis.io/docs/latest/commands/info/).
- [WAITAOF — chờ fsync trong các phiên bản hỗ trợ](https://redis.io/docs/latest/commands/waitaof/).
- [WAIT — xác nhận replication, không đồng nghĩa fsync](https://redis.io/docs/latest/commands/wait/).
