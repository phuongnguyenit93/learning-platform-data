# RDB, AOF và đánh đổi giữa thời gian phục hồi với độ bền

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java học cách dùng bốn mô hình lưu trữ NoSQL: document với MongoDB, key-value với Redis, wide-column với Cassandra và graph với Neo4j. Redis hấp dẫn vì các thao tác trên key, hash, list, set, sorted set và stream thường có độ trễ thấp; tuy nhiên **phản hồi thành công của lệnh Redis không tự đồng nghĩa dữ liệu đã được lưu bền trước mọi sự cố**.

Ở chương **Redis lưu trữ**, cần trả lời một câu hỏi thiết kế thực tế: *Nếu JVM vừa ghi một giỏ hàng hoặc lệnh giữ chỗ vào Redis rồi Redis mất điện, dữ liệu nào còn lại? Nếu phải khôi phục hàng chục gigabyte, dịch vụ sẽ ngừng ghi/đọc bao lâu?* Hai cơ chế persistence chủ đạo **RDB (Redis Database snapshot)** và **AOF (Append Only File)** tiếp cận khác nhau: một bên chụp trạng thái theo thời điểm, bên kia ghi lịch sử các lệnh làm thay đổi dữ liệu. Có thể cấu hình dùng một cơ chế, cả hai hoặc không dùng persistence, tùy loại dữ liệu và mức mất mát chấp nhận được.

Bài học giải thích **ngữ nghĩa xác nhận ghi, RPO/RTO, cơ chế RDB/AOF, fsync, AOF rewrite và quy trình restore**; sau đó kết nối với Redis replication/failover và Java Lettuce. Các ví dụ cấu hình dựa trên thuật ngữ Redis phổ biến; chi tiết file layout, thời điểm fsync, command và giới hạn phải đối chiếu với **phiên bản Redis/Redis-compatible server hoặc managed service đang chạy**.

## 1. Bốn câu hỏi trước khi chọn cơ chế persistence

Giả sử Java xử lý `POST /cart/items`:

~~~text
Java Service                    Redis primary
     |   HSET cart:91 sku-A 2        |
     | ----------------------------> |
     |                               | thay đổi dữ liệu trong bộ nhớ
     |        integer reply          |
     | <---------------------------- |
     |                               |
     |                 ... process crash / host mất điện ...
     v
HTTP báo cập nhật giỏ thành công; khi Redis trở lại, sku-A còn không?
~~~

Trước khi chọn cấu hình, hãy làm rõ:

1. **Dữ liệu này là gì?** Cache có thể tái tạo, giỏ hàng tạm, phiên đăng nhập, queue xử lý hay nguồn gốc của một quyết định thanh toán? Redis có thể phù hợp với các nhóm dữ liệu có hậu quả mất khác nhau, nhưng yêu cầu độ bền phải đi từ **nghiệp vụ**.
2. **Phải chịu loại lỗi nào?** Restart Redis có kiểm soát, crash tiến trình, mất điện/ổ đĩa, mất máy, mất availability zone, thao tác `FLUSHALL` nhầm, hoặc mất toàn bộ cluster? Cơ chế bảo vệ trước lỗi này chưa chắc bảo vệ trước lỗi kia.
3. **Chấp nhận mất bao nhiêu ghi?** Có thể chịu mất các lệnh đã ACK gần thời điểm crash hay mọi quyết định đã xác nhận phải khôi phục được? Đó là bài toán **RPO**.
4. **Cần phục vụ trở lại khi nào?** File backup có thể rất lớn, phải tải lại trạng thái hoặc replay lệnh; hạ tầng có đủ thời gian và dung lượng để restart/restore? Đó là bài toán **RTO**.

Nếu không có câu trả lời, chọn `appendfsync always` hoặc `save 60 1000` chỉ vì “mạnh hơn” có thể tăng chi phí mà vẫn không đáp ứng nhu cầu thật.

### 1.1. Không có persistence là một lựa chọn có điều kiện

Redis có thể chạy hoàn toàn như **cache tái tạo được**, không cần giữ trạng thái khi restart. Điều này chỉ chấp nhận được nếu:

- Có **nguồn dữ liệu có thẩm quyền** bên ngoài để tái tạo cache và đã kiểm thử quá trình nạp lại.
- Cold start, cache stampede và tải tăng lên MongoDB/Cassandra/Neo4j hoặc dịch vụ nguồn vẫn nằm trong SLO.
- Dữ liệu mất không chứa quyết định nghiệp vụ duy nhất, ví dụ số dư hoặc thao tác giao dịch đã được thông báo hoàn tất.

Nếu Redis đang giữ dữ liệu **duy nhất**, tắt persistence mà không có giải pháp phục hồi khác không phải là tối ưu hiệu năng đơn thuần; đó là **quyết định chấp nhận mất dữ liệu**.

## 2. RDB và AOF khác nhau ở đơn vị được lưu

**Bảng so sánh khái niệm:**

| Khía cạnh | RDB snapshot | AOF append-only log |
| --- | --- | --- |
| **Nội dung lưu** | Ảnh trạng thái dữ liệu tại một mốc chụp nhất quán theo cơ chế snapshot | Chuỗi thao tác ghi đủ để tái dựng trạng thái, có thể kết hợp phần base snapshot sau rewrite |
| **Khi có thay đổi** | Không ghi thành một snapshot mới cho từng lệnh; phụ thuộc lịch/triggers snapshot | Các lệnh ghi được ghi vào AOF theo cơ chế buffering và flush |
| **Khoảng mất dữ liệu sau crash** | Có thể mất các thay đổi từ snapshot cuối cùng đến lúc sự cố | Phụ thuộc `appendfsync`, trạng thái I/O, loại sự cố và replication; không có con số tuyệt đối cho mọi lỗi |
| **Khôi phục sau restart** | Nạp snapshot vào bộ nhớ | Replay thao tác AOF và/hoặc nạp phần base; thời gian tùy kích thước/log và cấu trúc AOF |
| **Tệp/dung lượng** | Thường compact hơn so với lịch sử lệnh dài; thuận tiện làm bản backup theo mốc | Có thể lớn dần, cần rewrite để giảm các thao tác không còn cần cho trạng thái hiện tại |
| **Chi phí vận hành** | `BGSAVE`/fork, copy-on-write, I/O khi snapshot | fsync, ghi liên tục, rewrite, I/O/disk và thời gian tải file |
| **Phù hợp điển hình** | Backup/recovery theo checkpoint, cache chịu được một khoảng mất dữ liệu | Cần giảm cửa sổ mất ghi so với snapshot thưa; vẫn cần tính durability/latency |

Hai cơ chế không phải hai “mức consistency” của Redis. Chúng liên quan đến **độ bền khi hỏng/khôi phục**. `GET` thấy dữ liệu mới trên primary không chứng minh bản AOF đã được fsync; replica đã nhận dữ liệu không chứng minh có bản backup độc lập.

### 2.1. Ví dụ một key được sửa nhiều lần

~~~text
10:00 RDB snapshot: counter = 10
10:01 INCR counter -> 11
10:02 INCR counter -> 12
10:03 SET counter 20
10:04 INCR counter -> 21
10:05 process crash
~~~

Nếu chỉ có **RDB tại 10:00** và không có checkpoint mới, restore trở lại `counter=10`. Nếu AOF ghi đủ và lưu bền các thao tác sau 10:00, replay có thể đưa counter về `21`. Nếu AOF chưa ghi bền một số lệnh cuối, trạng thái có thể nằm giữa các mốc.

**Không áp dụng máy móc câu “AOF không bao giờ mất dữ liệu”**: ACK của `INCR` có thể trở về trước khi phần ghi tương ứng trở thành durable, tùy fsync policy và sự cố. Ngược lại, một AOF có thể replay rất nhiều lệnh để đạt trạng thái cuối nên phục hồi chậm hơn một snapshot nhỏ gọn.

## 3. RDB: snapshot theo thời điểm và cơ chế tạo file

RDB (thường có filename như `dump.rdb`, tùy `dbfilename`/`dir`) là ảnh trạng thái Redis có thể được nạp lại. Nó phù hợp cho **checkpoint định kỳ, sao lưu để di chuyển dữ liệu và khởi động lại từ một trạng thái đã ghi**.

Redis có các đường tạo snapshot như:

- `BGSAVE`: yêu cầu snapshot nền để server tiếp tục phục vụ phần lớn traffic trong khi tiến trình con ghi ảnh dữ liệu.
- `SAVE`: chạy snapshot đồng bộ/chặn xử lý lệnh trong quá trình thực hiện; thông thường **không phù hợp để chạy tùy tiện trên production có lưu lượng**.
- Các **save rules** trong cấu hình: điều kiện theo thời gian và số lần thay đổi để Redis yêu cầu snapshot, tùy phiên bản/cấu hình.
- Snapshot khi shutdown theo một số cách dừng và cấu hình; **không** giả định crash/mất điện sẽ có bước shutdown sạch.

Ví dụ cấu hình minh họa:

~~~conf
# Kiểm tra lại syntax và giá trị mặc định theo Redis version.
save 900 1
save 300 10
save 60 10000

dbfilename dump.rdb
dir /var/lib/redis
~~~

Các quy tắc `save <seconds> <changes>` có nghĩa: sau khoảng thời gian thỏa điều kiện và đã xảy ra đủ số thay đổi theo rule, Redis có thể kích hoạt snapshot. **Đây không phải lịch đảm bảo cứ đúng mỗi 60/300/900 giây đều có checkpoint mới**, vì còn phụ thuộc số lệnh ghi, trạng thái snapshot đang chạy, cấu hình và I/O.

Không sao chép các giá trị này vào production mà không đánh giá dữ liệu, CPU/RAM/disk, đường dẫn persistent volume và nhu cầu RPO.

### 3.1. Vì sao BGSAVE có thể gây áp lực RAM?

Ở các hệ điều hành dùng cơ chế `fork`, Redis thường tạo process con cho snapshot; hệ điều hành ban đầu chia sẻ các trang bộ nhớ và dùng **copy-on-write (CoW)** khi parent tiếp tục sửa dữ liệu:

~~~text
                    BGSAVE
Redis parent --------------------> child snapshot writer
     |                                  |
     | tiếp tục xử lý command            | ghi ảnh trạng thái tại mốc fork
     | cập nhật page                     |
     v                                  v
copy-on-write pages                  dump.rdb tạm
     |                                  |
     +------- áp lực RAM/I/O -----------+
                                        |
                                  rename/publish sau thành công
~~~

Nếu workload ghi rất nhiều trong lúc snapshot, các trang cũ có thể phải được giữ cho child, làm tăng **memory overhead**. Cùng lúc, fork trên dataset lớn có thể gây độ trễ và disk phải xử lý lượng dữ liệu snapshot đáng kể. Không nên chỉ nhìn `used_memory` mà kết luận máy đủ RAM cho `BGSAVE`.

Cần theo dõi độ dài snapshot, `latest_fork_usec` (nếu phiên bản có metric này), CPU, RSS/CoW, free memory, disk usage và I/O latency.

### 3.2. Khi BGSAVE lỗi thì sao?

Các tình huống:

- Hết dung lượng hoặc volume bị mount read-only.
- Không đủ RAM/headroom để fork và xử lý CoW.
- Hệ điều hành từ chối fork theo overcommit/resource policy.
- Process con ghi file bị lỗi hoặc bị kết thúc.
- Snapshot mới không hoàn tất, chỉ snapshot thành công trước đó còn dùng được.

Một số cấu hình Redis có `stop-writes-on-bgsave-error yes`: trong điều kiện liên quan, Redis có thể **ngừng chấp nhận những lệnh thay đổi dữ liệu** khi persistence snapshot bị lỗi, tránh tiếp tục ACK ghi trong khi bảo đảm snapshot đã không hoạt động như mong đợi. Điều này bảo vệ khỏi một số tình huống mất dữ liệu nhưng cũng ảnh hưởng availability.

**Không tự tắt cơ chế chặn ghi này chỉ để “cho hệ thống chạy lại”** khi chưa hiểu nguyên nhân lỗi snapshot và rủi ro mất dữ liệu.

### 3.3. Giới hạn RPO của RDB

Giả sử có snapshot thành công lúc 10:00 và crash lúc 10:04, không có cơ chế khác. Những lệnh ghi được ACK sau 10:00 **có nguy cơ không hiện diện sau restore**. Nếu snapshot cuối bị lỗi mà không có cảnh báo, cửa sổ mất dữ liệu có thể kéo dài hơn dự kiến.

Do đó RPO của RDB không chỉ là “interval cấu hình”, mà còn phụ thuộc:

- Snapshot cuối **thành công** lúc nào.
- Mức thay đổi dữ liệu trong khoảng đó.
- Snapshot mới đã hoàn tất/publish an toàn chưa.
- File snapshot nằm trên volume nào và volume có còn sau hỏng máy không.
- Có backup ra nơi độc lập và có điểm phục hồi mới hơn không.

Nếu ứng dụng phải giữ mọi order đã xác nhận, RDB-only với checkpoint thưa thường không đáp ứng mục tiêu đó **khi không có nguồn gốc/replica/log có bảo đảm bổ sung**.

## 4. AOF: lưu lệnh thay đổi và phục hồi bằng replay

Khi bật **AOF**, Redis ghi thông tin về các thao tác làm thay đổi dữ liệu để có thể dựng lại trạng thái sau restart. Thay vì một ảnh trạng thái sau mỗi command, AOF ghi các thao tác và dùng **`fsync` policy** để quyết định tần suất yêu cầu đồng bộ nội dung xuống thiết bị lưu trữ.

Ví dụ cấu hình:

~~~conf
appendonly yes
appendfsync everysec

# Tên và thư mục thật có thể phụ thuộc Redis version.
# Với Redis 7+, AOF thường dùng nhiều file và manifest.
appendfilename "appendonly.aof"
appenddirname "appendonlydir"
~~~

**Lưu ý:** lệnh đã được Redis thực thi không nhất thiết đã có AOF durable ngay lập tức. Quá trình append, buffering, OS page cache và fsync có các ranh giới khác nhau; muốn hiểu “sẽ mất gì khi mất điện”, phải biết chính sách fsync và trạng thái I/O.

### 4.1. Ba mức `appendfsync` phổ biến

| Cấu hình | Ý nghĩa thực hành | Đánh đổi |
| --- | --- | --- |
| `appendfsync always` | Yêu cầu fsync thường xuyên cho mỗi nhóm thao tác ghi theo cơ chế Redis | Giảm cửa sổ mất dữ liệu do crash nhưng có chi phí latency/I/O lớn hơn; không loại bỏ mọi rủi ro |
| `appendfsync everysec` | Yêu cầu fsync theo nhịp khoảng một giây khi điều kiện cho phép | Cân bằng hiệu năng và độ bền; **có thể mất hơn một giây trong một số điều kiện bất lợi** |
| `appendfsync no` | Không chủ động fsync theo nhịp của Redis; để OS quyết định khi đồng bộ | Thường nhẹ hơn nhưng cửa sổ mất dữ liệu khó kiểm soát hơn |

**`everysec` không phải SLA “mất tối đa đúng 1 giây”**. Khi I/O bị kẹt, fsync bị trì hoãn hoặc máy/storage gặp lỗi không nằm trong giả định, thời gian mất dữ liệu có thể vượt nhịp danh nghĩa. **`always` cũng không bảo đảm dữ liệu an toàn trước xóa nhầm, lỗi firmware/hardware, mất cả vùng hoặc failover sang replica chưa nhận lệnh**.

Các lựa chọn cần được đo trên **thiết bị và workload thật**; ghi 100.000 lệnh/giây vào key nhỏ có đặc điểm I/O khác với cập nhật hash/list lớn, hoặc khi AOF rewrite đang diễn ra.

### 4.2. Timeline ACK, page cache và fsync

~~~text
Client               Redis primary       OS / storage
   |    SET k v            |                   |
   | ------------------->  |                   |
   |                       | append/buffer      |
   |                       | ---------------->  | page cache
   |      OK               |                   |
   | <-------------------  |                   |
   |                       | ... fsync policy   |
   |                       | ---------------->  | persistent media*
   |
   +-- nếu crash trước ranh giới lưu bền phù hợp,
       ACK có thể không còn trong dữ liệu được phục hồi
~~~

Ký hiệu * nhắc rằng kết quả cuối cùng còn phụ thuộc OS, filesystem, thiết bị, caching của controller và failure model. Ví dụ chỉ mô tả **khoảng mơ hồ có thể tồn tại**; cách thực thi đồng bộ và thứ tự chính xác thay đổi theo phiên bản Redis và cấu hình.

### 4.3. AOF và những lệnh phụ thuộc thời gian

Redis có cơ chế lưu/khôi phục để giữ ngữ nghĩa dữ liệu, bao gồm những thông tin liên quan đến expiry. Một key đã hết hạn hoặc bị xóa không nhất thiết “tồn tại mãi vì lệnh SET còn nằm trong log”; khi replay, phải xét **lệnh hết hạn, rewrite và trạng thái tại thời điểm phục hồi**.

Nếu cần chứng minh người dùng có phiên đăng nhập còn sống sau restart, test phải kiểm tra cả **TTL còn lại**, không chỉ `GET` trả một giá trị. Nếu session đã hết hạn theo thời gian thực, khôi phục đúng có thể là key **không còn**.

## 5. AOF rewrite: nén lịch sử thao tác về trạng thái hiện hành

Nếu một key được cập nhật hàng triệu lần, AOF ghi lại chuỗi thao tác có thể lớn hơn nhiều so với trạng thái cuối. Redis có **AOF rewrite** để tạo biểu diễn ngắn hơn của dữ liệu hiện tại, từ đó giảm dung lượng và lượng công việc replay cần thiết.

~~~text
Không rewrite:
  SET counter 1
  SET counter 2
  SET counter 3
  ...
  SET counter 999999

Sau rewrite (minh họa logic):
  trạng thái counter = 999999
  + các ghi mới phát sinh trong thời gian rewrite
~~~

Lệnh vận hành thường gặp:

~~~redis
BGREWRITEAOF
~~~

**Không hiểu rewrite là “xóa những ghi mới rồi lưu lại sau”**. Redis dùng cơ chế tạo file/base và theo dõi các thao tác phát sinh trong lúc rewrite, sau đó chuyển sang bộ file AOF mới theo quy trình của phiên bản. Phải bảo đảm **các ghi mới** không bị bỏ qua khi đổi tập file; nếu rewrite thất bại, cần kiểm tra persistence status và không tự xóa file cũ.

### 5.1. Redis 7 và AOF nhiều thành phần

Trong các Redis server từ dòng 7, AOF thường là **multi-part AOF** thay vì giả định chỉ có một `appendonly.aof` đơn:

~~~text
appendonlydir/
  appendonly.aof.manifest       # liệt kê các thành phần active
  appendonly.aof.<n>.base.rdb   # base có thể ở định dạng RDB
  appendonly.aof.<m>.incr.aof   # các lệnh tăng dần
  ...                          # có thể còn file khác theo trạng thái rewrite
~~~

Tên file `<n>`/`<m>` là ký hiệu minh họa; không dựa vào tên cụ thể để viết backup script. **Manifest xác định những file thuộc bộ AOF đang có hiệu lực.** Một base file có thể là dữ liệu dạng RDB (*RDB preamble/base*) để phục hồi nhanh hơn, còn incremental AOF chứa các ghi sau mốc base.

Hệ quả vận hành: **không copy mỗi file có đuôi `.aof` rồi kết luận đã backup đầy đủ**. Với multi-part AOF phải lấy **một tập file nhất quán** với manifest và trạng thái rewrite/rotation. Dùng công cụ và quy trình backup hỗ trợ phiên bản đang chạy; khi sao chép offline, dừng Redis đúng cách và xác minh bộ file trước khi bật server phục hồi.

### 5.2. Chi phí của rewrite

Rewrite có thể dùng:

- **Fork/CoW memory overhead** khi tiến trình con ghi base.
- **Disk I/O và CPU** để dựng biểu diễn mới, cùng lúc main process vẫn nhận lệnh.
- **Dung lượng đĩa tạm thời** vì file AOF cũ, phần đang rewrite và file mới có thể cùng tồn tại.
- **Latency spikes** do áp lực I/O, fork hoặc fsync cạnh tranh.

Nếu bộ nhớ hoặc disk sát ngưỡng, rewrite có thể thất bại hoặc làm ứng dụng chậm nghiêm trọng. Lập capacity plan cho **trạng thái ổn định + headroom snapshot/rewrite**, không chỉ cho kích thước database trong Redis.

## 6. RPO và RTO: hai mục tiêu phải đo riêng

**RPO (Recovery Point Objective)** là mức mất dữ liệu có thể chấp nhận, thường biểu diễn bằng khoảng cách thời gian từ điểm phục hồi được tới sự cố. **RTO (Recovery Time Objective)** là thời gian mục tiêu để dịch vụ phục hồi khả năng phục vụ.

~~~text
09:00       09:08          09:10                09:13
Snapshot    AOF fsync?     Redis crash          service ready
   |            |              |                      |
   +------ cửa sổ mất mát ------+                      |
                               +------ downtime ------+

RPO phụ thuộc điểm dữ liệu bền thực tế.
RTO phụ thuộc thời gian phát hiện, khởi động, load/replay,
kiểm tra dữ liệu, kết nối client và warming cache.
~~~

Không suy ra RPO/RTO từ tên cơ chế **RDB/AOF**. Cùng chế độ `everysec`, một dataset 50 MB và 50 GB có thời gian phục hồi khác nhau; cùng dataset, SSD nhanh và disk nghẽn có hành vi khác nhau.

### 6.1. RPO của RDB và AOF không là số cố định

Ví dụ **không phải cam kết của Redis**:

| Cấu hình giả định | RPO có thể gặp khi host crash | Điều cần đo |
| --- | --- | --- |
| Không persistence, không nguồn phục hồi | Có thể mất toàn bộ dataset | Có tái dựng được từ nguồn khác không? |
| RDB mỗi khi rule kích hoạt thành công | Mất các ghi sau snapshot cuối | Mốc `lastsave` và số ghi sau đó, thành công snapshot |
| AOF `everysec` | Thường nhằm giảm mất các ghi gần thời điểm crash | Thực tế độ trễ fsync, pending writes và điều kiện I/O |
| AOF `always` | Mức fsync thường xuyên hơn | Latency, bền trước loại crash được test và rủi ro hạ tầng còn lại |
| RDB + AOF | Có cả checkpoint và log theo cấu hình | Bộ file được chọn khi restart, cách backup nhất quán và thời gian load |

Một cơ chế có thể làm RPO tốt hơn nhưng **RTO tệ hơn** nếu file lớn và replay lâu. Ngược lại, snapshot compact có thể nạp nhanh nhưng mất nhiều ghi hơn nếu chụp quá thưa.

### 6.2. Thời gian khôi phục có nhiều thành phần

\[
RTO_{observed} =
T_{detect} + T_{provision} + T_{load} + T_{reconcile} + T_{warmup}
\]

Đây là **mô hình phân rã**, không phải thời gian Redis báo qua một metric duy nhất. Trong thực tế có thể còn thời gian failover, mở mạng, DNS/routing, xác thực, health checks và khôi phục ứng dụng.

- `T_detect`: phát hiện process/host bị lỗi.
- `T_provision`: có máy, volume, cấu hình và quyền truy cập.
- `T_load`: đọc RDB, replay AOF/base+incr, khởi tạo cấu trúc dữ liệu.
- `T_reconcile`: đối chiếu những lệnh có outcome chưa rõ, dựng lại các projection liên quan.
- `T_warmup`: pool/connection hoạt động, key nóng được nạp (nếu cần), cache và dependency khỏe.

**Hệ thống trả PING không đồng nghĩa nghiệp vụ đã đạt RTO**: phải kiểm tra những endpoint thực sự phục vụ được yêu cầu với dữ liệu đúng và latency chấp nhận được.

## 7. Redis khởi động lại sẽ nạp dữ liệu nào?

Một điểm dễ hiểu nhầm là “bật cả RDB và AOF thì Redis tự chọn bản nào mới nhất theo timestamp”. Thông thường khi **AOF persistence được bật và có dữ liệu AOF hợp lệ**, Redis ưu tiên **tái dựng dữ liệu từ AOF** khi khởi động, vì AOF thường có thể chứa các cập nhật mới hơn snapshot RDB đơn lẻ. Nếu AOF không bật, Redis dùng RDB khi có bản snapshot phù hợp. Chi tiết cách phát hiện và load file cần xem phiên bản/cấu hình server.

~~~text
Redis khởi động
      |
      +--> AOF được bật và bộ AOF hợp lệ?
      |          |
      |          +--> tải AOF/base + replay incremental
      |
      +--> không dùng AOF
                 |
                 +--> tải RDB snapshot nếu tồn tại
      |
      v
Redis sẵn sàng theo trạng thái startup thực tế
~~~

Đây là sơ đồ định hướng, **không phải mã khởi động hoàn chỉnh**. Ví dụ AOF hỏng, manifest thiếu file, RDB không đúng version, file bị truncate hoặc Redis đang chạy với cấu hình khác có thể khiến startup thất bại hoặc rơi vào quy trình phục hồi dữ liệu; đừng dựa vào một sơ đồ để tự bỏ qua kiểm tra.

### 7.1. Bật AOF từ một hệ trước đó chỉ dùng RDB

Giả sử Redis đang có dữ liệu trong bộ nhớ và chỉ lưu RDB. Việc chuyển sang AOF cần **quy trình chuyển đổi được tài liệu hóa cho phiên bản hiện hành**, thường bao gồm tạo AOF base từ dữ liệu hiện hữu, kiểm tra rewrite/initialization và bảo đảm bộ file mới hợp lệ. Không nên:

1. Tắt Redis một cách tùy tiện.
2. Chuyển `appendonly no` thành `appendonly yes` chỉ trong một file cấu hình.
3. Khởi động và giả định Redis chắc chắn nạp đầy đủ dữ liệu từ snapshot cũ trong mọi topology/version.

Khi thay đổi chế độ persistence, **thử trên staging/copy trước, có bản backup độc lập, dùng runbook chính thức và xác minh key counts/checksums**. Một thay đổi làm Redis load từ tập AOF khác có thể làm dữ liệu trong bộ nhớ không giống trạng thái trước khi restart.

### 7.2. Hai chế độ cùng bật không phải hai giao thức “cam kết độc lập”

Nếu cấu hình đồng thời `save ...` và `appendonly yes`, Redis có thể duy trì cả snapshot RDB và AOF. Điều đó mang lại các **đường backup/recovery bổ sung**, nhưng không có nghĩa:

- Mọi lệnh đã ACK đều được fsync đồng thời vào **cả** RDB và AOF.
- Khi một cơ chế lỗi, cơ chế kia luôn có dữ liệu mới nhất.
- Chỉ cần copy một file bất kỳ từ thư mục dữ liệu là có bộ backup nhất quán.
- Việc bật hai cơ chế tự làm Redis chịu được lỗi mất toàn bộ volume.

**Độ bền của dữ liệu vừa ghi** vẫn phụ thuộc policy AOF, mốc RDB cuối, thiết bị và sự cố. **Tính khôi phục** còn phụ thuộc bạn có backup ở failure domain khác và đã thử restore hay chưa.

## 8. Cấu hình và lệnh kiểm tra persistence trên Redis

Các tùy chọn thường thấy:

| Cấu hình | Tác động chính | Điều nên kiểm chứng |
| --- | --- | --- |
| `save` | Quy tắc kích hoạt RDB snapshots | Có snapshot thành công như mục tiêu không? |
| `dbfilename` / `dir` | Tên/đường dẫn file RDB và data directory | Đây có phải persistent volume, quyền file đúng không? |
| `appendonly` | Bật/tắt AOF | Server startup dùng AOF hay RDB, chế độ thực tế đã ổn định chưa? |
| `appendfsync` | Chính sách fsync AOF | Độ trễ và lost writes quan sát khi crash |
| `appendfilename` / `appenddirname` | Cấu trúc tên/vị trí AOF | Cách backup bộ file và manifest theo phiên bản |
| `auto-aof-rewrite-percentage` | Điều kiện kích hoạt rewrite khi AOF lớn hơn mốc trước đó theo tỷ lệ | Có rewrite quá dày/thưa hoặc disk pressure không? |
| `auto-aof-rewrite-min-size` | Ngưỡng kích thước tối thiểu cho auto rewrite | Không tự điều chỉnh chỉ vì muốn giảm file |
| `aof-use-rdb-preamble` | Cho phép phần base AOF dạng RDB ở các phiên bản hỗ trợ | Cấu trúc AOF và cách load khi restore |
| `stop-writes-on-bgsave-error` | Có thể chặn writes khi save background gặp lỗi theo điều kiện cụ thể | Availability và độ an toàn khi storage hỏng |
| `maxmemory` / `maxmemory-policy` | Giới hạn RAM và eviction behavior | Dữ liệu gốc có bị loại ngoài chủ ý không? |

Với một Redis instance tự quản lý, các lệnh **đọc trạng thái** hữu ích:

~~~redis
CONFIG GET save
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appenddirname
CONFIG GET maxmemory-policy
INFO persistence
INFO replication
LASTSAVE
~~~

`CONFIG GET` có thể bị hạn chế hoặc bị đổi interface trên dịch vụ managed/ACL bảo mật; lúc đó dùng dashboard, API quản lý hoặc metric tương đương. Những lệnh trên để **quan sát**; không chạy `CONFIG SET`, `SAVE`, `BGSAVE` hay `BGREWRITEAOF` ở production khi chưa đánh giá impact và chưa có quyền vận hành.

### 8.1. Đọc INFO persistence thế nào?

Một số trường có thể gặp (tên/trạng thái thực tế phụ thuộc phiên bản):

| Trường | Ý nghĩa cần quan tâm |
| --- | --- |
| `rdb_bgsave_in_progress` | Snapshot background đang chạy hay không |
| `rdb_last_bgsave_status` | Trạng thái lần snapshot gần nhất |
| `rdb_last_save_time` | Thời điểm snapshot thành công gần nhất |
| `rdb_changes_since_last_save` | Có bao nhiêu thay đổi từ snapshot gần nhất theo metric Redis |
| `aof_enabled` | Server đang bật AOF hay không |
| `aof_rewrite_in_progress` | Rewrite AOF đang chạy hay không |
| `aof_last_bgrewrite_status` | Rewrite gần nhất thành công hay lỗi |
| `aof_last_write_status` | Trạng thái ghi AOF theo metric được cung cấp |
| `aof_delayed_fsync` | Dấu hiệu fsync AOF bị trì hoãn trong điều kiện hệ thống cụ thể |
| `loading` / thông tin load | Trạng thái nạp dữ liệu hoặc tiến độ nếu server báo cáo |

Không chỉ nhìn `aof_enabled=1` rồi kết luận persistence đang khỏe. Cần **kết hợp trạng thái lỗi AOF/RDB, disk, fsync lag, bộ file hiện có và khả năng restore thực tế**. Một cluster có thể tiếp tục trả request dù backup jobs đang thất bại nhiều ngày.

### 8.2. Cấu hình ở file, runtime và container khác nhau

Trong môi trường container hoặc Kubernetes:

~~~text
redis.conf    --> Redis process
       |             |
       |             v
       |       /data (volume?)
       |             |
       +-------------+
~~~

Nếu `dir` trỏ vào filesystem **tạm thời của container**, file RDB/AOF có thể biến mất khi pod/container bị thay thế, dù Redis vẫn báo lần `BGSAVE` thành công. Cần xác minh volume bền, khả năng attach sau host failure, storage class, quyền file, disk capacity và kiểm thử restart/reschedule.

**Persistent volume không đồng nghĩa backup độc lập.** Nếu cả Redis và volume bị xóa nhầm hoặc quyền cloud bị thu hồi, phải có bản khôi phục ở phạm vi lỗi khác.

## 9. Backup an toàn: bản sao nhất quán quan trọng hơn thao tác copy

Một tập file persistence đang được Redis sử dụng **không phải lúc nào cũng có thể copy trực tiếp như một thư mục tĩnh**. RDB đã hoàn tất thường thuận tiện để backup, nhưng multi-part AOF có thể đang rotate/rewrite, manifest thay đổi hoặc incremental AOF tiếp tục được ghi.

### 9.1. Quy trình RDB snapshot có kiểm soát

Trong môi trường do nhóm vận hành quản lý, một luồng tham khảo:

1. Xác định Redis instance/topology chứa dữ liệu có thẩm quyền hoặc bản sao thích hợp để làm backup.
2. Yêu cầu snapshot theo runbook được phê duyệt (ví dụ `BGSAVE` khi an toàn); theo dõi quá trình cho tới khi **hoàn tất thành công**.
3. Lấy **RDB đã hoàn chỉnh**, không lấy file đang ghi tạm, rồi chuyển tới backup storage tách failure domain.
4. Ghi metadata: Redis version, configuration version, timestamp, kiểm tra checksum/hash, nguồn instance và trạng thái replication lúc snapshot.
5. Kiểm thử **restore vào Redis instance cô lập**, đối chiếu dữ liệu/TTL và các invariant nghiệp vụ.

Nếu snapshot từ **replica** để giảm tải primary, cần kiểm tra độ trễ replication; điểm phục hồi của replica có thể **cũ hơn** điểm ACK của primary. Backup bằng replica giảm tác động I/O ở một nơi nhưng không chứng minh các ghi primary mới nhất đều đã nằm trong snapshot.

### 9.2. Quy trình AOF backup có kiểm soát

Với Redis có multi-part AOF:

- Không chỉ lấy `*.aof` mà bỏ qua `*.manifest` hoặc file base `*.rdb` thuộc tập AOF.
- Không copy một tập file ở nhiều thời điểm khác nhau rồi mặc định manifest tương ứng với chúng.
- Dùng **cơ chế snapshot filesystem/storage nhất quán** hoặc quy trình backup được Redis/nhà cung cấp hỗ trợ; nếu tạo bản offline, thực hiện shutdown sạch trên môi trường phù hợp rồi copy **cả tập AOF**.
- Ghi lại cấu hình `appendonly`, `appenddirname`, `dir`, phiên bản và cách tạo bộ file.
- Khôi phục thử trên instance mới, kiểm tra log, trạng thái load và checksum/business IDs.

Một AOF có incremental log rất mới nhưng thiếu base file hoặc manifest có thể **không nạp lại được**. Vì vậy tự viết script copy một phần thư mục mỗi phút chưa phải giải pháp backup đúng.

### 9.3. RDB/AOF không bảo vệ khỏi lỗi logic nếu không có lịch sử phục hồi

Một lệnh `FLUSHALL` hoặc `DEL` sai có thể được:

- Áp dụng ngay vào Redis memory.
- Ghi vào AOF.
- Nhân bản sang replicas.
- Xuất hiện trong RDB snapshot tiếp theo.

Khi đó **file persistence mới nhất có thể phản ánh chính trạng thái đã bị xóa sai**. Nếu cần khôi phục trước lỗi logic, phải có **chuỗi bản sao lưu theo mốc**, cơ chế bảo vệ xóa/immutability khi phù hợp và đủ retention để tìm điểm trước sự cố.

Không dùng replica đang phục vụ làm “backup lịch sử”; nó thường đang đồng bộ cùng trạng thái hiện hành, bao gồm cả lỗi logic.

## 10. Khôi phục từ RDB, AOF và bản sao lưu: runbook tối thiểu

Một quy trình restore cần dựa trên **bản copy trong môi trường cô lập** trước khi thay dữ liệu production. Những bước khái niệm:

~~~text
[1] Xác định sự cố và mục tiêu phục hồi
          |
          v
[2] Chọn recovery point và nguồn backup phù hợp
          |
          v
[3] Dựng Redis instance/volume cô lập đúng version/config
          |
          v
[4] Phục hồi bộ RDB hoặc AOF đầy đủ + metadata
          |
          v
[5] Start Redis, theo dõi load và lỗi trong log
          |
          v
[6] Kiểm tra keys, TTL, checksum, command IDs và invariant
          |
          v
[7] Cutover an toàn, theo dõi cache/consumers/clients
          |
          v
[8] Ghi lại RPO/RTO thực tế và tình trạng lost writes
~~~

**Không tự chép file backup đè lên thư mục dữ liệu đang được Redis production sử dụng**. Khi server đang mở AOF, viết đè file hoặc manifest có thể làm hỏng trạng thái đang hoạt động. Nên dựng/khôi phục offline rồi đưa instance đã được xác minh vào phục vụ theo quy trình vận hành.

### 10.1. Kiểm tra định dạng và xử lý file lỗi

Redis có các công cụ kiểm tra file persistence, thường gặp:

~~~text
redis-check-rdb <rdb-file>
redis-check-aof <aof-file-or-target-supported-by-version>
~~~

Đối với AOF nhiều thành phần, đối số và khả năng kiểm tra/repair **phụ thuộc phiên bản**; phải sử dụng tài liệu đúng server. Trên một số setup, AOF có thể bị truncate ở phần cuối do crash và Redis có option liên quan tới `aof-load-truncated`; việc tự sửa/cắt file bằng công cụ có thể **làm mất những lệnh cuối**.

Quy tắc an toàn:

1. **Giữ nguyên bản gốc** để có thể điều tra và thử phương án khác.
2. Chạy công cụ kiểm tra/repair **trên bản sao**, không mặc định dùng `--fix` trực tiếp trên bản duy nhất.
3. Nếu tool sửa file, ghi số byte/lệnh bị mất và đánh giá RPO theo dữ liệu nghiệp vụ, không chỉ theo tool exit code.
4. Nếu không thể xác minh tính nhất quán, ưu tiên quy trình phục hồi được nhà cung cấp hỗ trợ.

Một file qua được kiểm tra cú pháp chưa chứng minh mọi quyết định nghiệp vụ có thể phục hồi. Phải đối chiếu **operation IDs, keys, totals, TTL và trạng thái consumer**.

### 10.2. Sau restore phải kiểm tra gì?

| Kiểm tra | Tại sao cần |
| --- | --- |
| Redis server khởi động và trả `PING` | Xác nhận server đang phục vụ, nhưng chưa đủ |
| Key count và key samples/fixtures | Bắt mất một mảng dữ liệu hoặc sai database index |
| `TTL` / `PTTL` của key hết hạn | Tránh “hồi sinh” session hoặc thiếu expiry |
| Dataset checksum theo bộ key chọn | Phát hiện dữ liệu bị thay đổi/mất |
| Operation/command ID đã ACK | Xác định cửa sổ dữ liệu mất và idempotency |
| Sample set/hash/list/stream data | Kiểm tra đúng kiểu Redis và thứ tự/phần tử |
| Write test có điều kiện | Chứng minh phục hồi không chỉ đọc được mà còn ghi đúng |
| Quyền ACL/TLS và thông số client | Không để restore phá bảo mật |
| Replay events/outbox | Không tạo side effect trùng khi nạp lại |

Không dùng `KEYS *` trên một dataset lớn đang phục vụ production để kiểm đếm mọi key; thao tác này có thể tốn kém và gây chậm. Dùng `SCAN` có giới hạn/batch hoặc một tập key business IDs đã chuẩn bị trong test.

## 11. Replication, Sentinel và Redis Cluster không thay persistence

Redis hỗ trợ replication và các hình thức failover như Sentinel hoặc Redis Cluster; nhưng **replication primary–replica thông thường là bất đồng bộ**. Đây là ranh giới khác với fsync trên local disk.

~~~text
Client                 Primary Redis             Replica Redis
  |   SET order:91 v         |                           |
  | -----------------------> |                           |
  |                          | write memory              |
  |         OK               |                           |
  | <----------------------- |                           |
  |                          | --- replication ----------> |
  |                          |           X mạng đứt       |
  |                          X crash                     |

Replica có thể chưa nhận ghi dù client đã nhận OK.
~~~

Nếu failover chọn một replica chưa có thao tác vừa ACK ở primary, **ghi đó có thể mất khỏi trạng thái đang phục vụ**. Việc primary đã ghi AOF trên disk cũng **không bảo đảm replica mới có thay đổi ấy**, nếu hệ không có cơ chế phục hồi/đối soát riêng. Phải phân biệt:

- **Local persistence**: nếu Redis instance và volume sống lại, nó có thể nạp dữ liệu từ file RDB/AOF nào?
- **Replication**: các replica có nhận được lệnh kịp trước failover không?
- **Backup**: nếu cả cluster hoặc volume mất, có nguồn phục hồi độc lập không?
- **Business durability**: các thao tác Java đã trả success có được bảo toàn theo failure model hay không?

### 11.1. `WAIT` và `WAITAOF` không phải consensus

Redis có lệnh `WAIT` để đợi số replica nhất định xác nhận đã nhận tới một offset replication liên quan; một số phiên bản còn hỗ trợ `WAITAOF` để chờ mức ghi AOF theo semantics được quy định. Chúng có thể **tăng bằng chứng về việc replica nhận/ghi dữ liệu** trong phạm vi nhất định.

Tuy nhiên:

- Không biến cơ chế primary–replica bất đồng bộ thành **consensus có thể chứng minh không mất mọi ghi**.
- Có thể timeout/trả số lượng xác nhận nhỏ hơn yêu cầu, ứng dụng phải **kiểm tra kết quả thực tế**.
- Nếu ACK Redis command đến nhưng bước `WAIT` thất bại, command trước đó **có thể đã áp dụng**; không tự kết luận rollback.
- Độ bền sau failover còn phụ thuộc replica nào được bầu và ranh giới ghi bền của từng replica.

Không chỉ thêm `WAIT 1 1000` rồi tuyên bố mọi lệnh thanh toán đã đạt RPO=0. Những invariant tài chính, tồn kho hoặc quyết định duy nhất cần một nguồn có thẩm quyền/thiết kế transaction thích hợp.

### 11.2. Kịch bản nhất quán chéo kho

~~~text
MongoDB: Order committed (nguồn có thẩm quyền)
         |
         v
Event / outbox
         |
         +--> Redis cache OrderView
         +--> Cassandra read model
         +--> Neo4j graph projection
~~~

Nếu Redis mất cache sau crash, hệ thống có thể rebuild từ MongoDB hoặc event log nếu được thiết kế. Khi đó **RPO của cache Redis có thể lớn hơn RPO của Order nguồn** mà vẫn đáp ứng nghiệp vụ, nhưng **RTO cho trang đọc** có thể tăng vì cache cold start.

Nếu ngược lại Redis là nơi duy nhất xác nhận trừ tồn kho, hậu quả mất ghi/failover là vấn đề của **nguồn quyết định**, không thể đẩy trách nhiệm sang MongoDB projection. Phải xác định nguồn sự thật theo miền dữ liệu và bảo vệ invariant ở nơi đó.

## 12. Java Lettuce: đọc/ghi và quan sát persistence đúng ranh giới

Ví dụ sử dụng **Lettuce** (Redis client cho Java) ở chế độ đồng bộ để minh họa. Kết nối được tạo ngoài service; trong ứng dụng production nên chia sẻ `RedisClient` và quản lý pool/connection lifecycle phù hợp. Không tạo client mới cho từng HTTP request.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisPersistenceDemo {
    public static void main(String[] args) {
        String uri = System.getenv("REDIS_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("REDIS_URI is required");
        }

        RedisClient client = RedisClient.create(uri);
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String reply = redis.set("demo:cart:91", "sku-A=2");
            System.out.println("set reply = " + reply);
            System.out.println("loaded value = " +
                redis.get("demo:cart:91"));
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Phạm vi của ví dụ:** `SET` nhận `OK` chỉ xác nhận theo semantics của Redis instance/cluster đang được kết nối; **nó không đợi một snapshot RDB mới** và cũng không tự chờ mọi replica/fsync. Nếu khóa phải tồn tại qua restart và hết hạn theo hợp đồng, cần thiết kế TTL/persistence riêng.

### 12.1. Đọc thông tin persistence từ Java

~~~java
RedisCommands<String, String> redis = connection.sync();

String persistenceInfo = redis.info("persistence");
String replicationInfo = redis.info("replication");

System.out.println(persistenceInfo);
System.out.println(replicationInfo);
~~~

Trong production, nên dùng metric parser/monitoring thay vì in toàn bộ INFO vào log mỗi request; cần hạn chế quyền truy cập và tần suất polling. `INFO persistence` hữu ích để **quan sát**, nhưng **không xác nhận riêng một operation ID đã bền**. Thời gian `rdb_last_save_time` cũng không chứng minh có bản backup độc lập ngoài cluster.

### 12.2. Đừng biến lỗi mạng thành “key không tồn tại”

~~~java
String value = redis.get("demo:cart:91");
if (value == null) {
    // GET hoàn tất nhưng không có key trong nguồn Redis được đọc.
}
~~~

Nếu Redis mất kết nối, `redis.get` có thể ném exception. Không bắt mọi exception rồi trả `null`, vì caller sẽ hiểu nhầm “key không tồn tại”. Đặc biệt với cache, một Redis miss có thể kích hoạt fallback sang MongoDB; một Redis outage cần phân loại riêng để tránh tạo **cache stampede** xuống nguồn.

### 12.3. Một lệnh ghi bị timeout có thể đã được áp dụng

~~~text
Java gửi INCRBY reservation:SKU-01 1
Redis đã tăng value nhưng ACK bị mất
Java nhận timeout
Java retry INCRBY một lần nữa -> có thể tăng hai lần
~~~

RDB/AOF giúp phục hồi **trạng thái Redis** theo cơ chế cấu hình, nhưng không tự bảo vệ một Java command khỏi tác động lặp. Nếu lệnh ảnh hưởng số lượng tồn kho, tiền hoặc quyết định nghiệp vụ, cần một cơ chế **idempotency** như operation ID + decision record được lưu và thay đổi cùng ranh giới atomic phù hợp, hoặc dùng nguồn có transaction mạnh hơn cho invariant.

Kể cả khi dùng Lua script để gộp kiểm tra và cập nhật nguyên tử trên một instance, khả năng **mất ACK sau khi script chạy** vẫn tồn tại. Redis Cluster còn ràng buộc những key của một script/multi-key operation vào hash slot phù hợp, không có một transaction Redis xuyên tất cả MongoDB/Cassandra/Neo4j.

## 13. Đọc/ghi trong phục hồi: bootstrap, cache warming và sức ép lên nguồn

RTO của Redis không chỉ nằm ở thời gian nạp RDB/AOF. Khi Redis khởi động lại:

1. **Bản dữ liệu nào được nạp?** RDB gần nhất hay AOF base/incremental; có key thiếu theo policy không?
2. **Bao lâu nạp xong?** Dataset size, AOF replay, CPU/disk tốc độ và điều kiện memory ảnh hưởng thời gian.
3. **Ứng dụng kết nối lại thế nào?** Driver phải nhận biết Redis endpoint/failover, có retry budget và backoff, tránh retry storm.
4. **Dữ liệu nóng ở đâu?** Nếu Redis chỉ là cache không persistence, lượng cache miss đầu tiên có thể dồn đọc sang MongoDB/Cassandra.
5. **Các projection khác có khớp không?** Một cache OrderView đã mất nhưng MongoDB Order còn; phải rebuild theo ID/version để không đưa trạng thái cũ vào cache.
6. **Readiness là gì?** `PING` trả lời chưa đủ để khẳng định dữ liệu nghiệp vụ và route cần thiết đã sẵn sàng.

### 13.1. Warmup có thể làm RTO dài hơn startup

~~~text
Redis process started
       |
       v
RDB/AOF loaded
       |
       v
App connections re-established
       |
       v
Hot keys/cache rebuilt từ nguồn
       |
       v
Business endpoint đáp ứng latency SLO
~~~

Một hệ có RDB nhỏ gọn có thể restart nhanh hơn AOF dài, nhưng nếu cache mất nhiều key, thời gian warmup mới là nút thắt. Với cache hoàn toàn tái tạo được, có thể **chủ động không lưu persistence** nếu đã có load shedding, warming strategy và giới hạn tải xuống nguồn.

Không bắt mọi request đổ vào database chính ngay lập tức khi Redis cold; cân nhắc request coalescing, stale-while-revalidate ở tầng thích hợp, rate limits, warmup theo key nóng và cache-negative có TTL phù hợp.

### 13.2. Không phục hồi bản sao cũ mà không đối soát

Giả sử Redis cache chứa trạng thái đơn hàng `NEW`, trong khi MongoDB nguồn đã commit `PAID`. Nếu Redis restart từ snapshot cũ và ứng dụng đọc cache trước:

~~~text
Redis restored:  Order 91 = NEW
MongoDB source:  Order 91 = PAID
Client GET /orders/91 -> Redis trả NEW nếu không kiểm freshness
~~~

Một ứng dụng phải có **policy về freshness**: invalidate/refresh, version checking, TTL hoặc chuyển sang đọc nguồn có thẩm quyền cho những quyết định quan trọng. RDB/AOF không mang lại read-your-writes xuyên hai kho và không xác định bản nào đúng; kiến trúc quyết định điều đó.

## 14. Ma trận quyết định: chọn RDB-only, AOF-only, cả hai hay không lưu?

Không nên định nghĩa một cấu hình “tốt nhất cho mọi Redis” vì loại dữ liệu, rủi ro mất lệnh và thời gian phục hồi khác nhau. Bảng sau là **định hướng thiết kế**, không phải cấu hình có thể áp dụng tự động:

| Nhóm dữ liệu hoặc yêu cầu | Phương án nên đánh giá | Vì sao | Điều kiện còn phải kiểm tra |
| --- | --- | --- | --- |
| **Cache có thể rebuild hoàn toàn** | Không persistence, hoặc RDB để giảm cold start | Có thể giảm disk I/O/độ phức tạp; không cần khôi phục mọi thay đổi cache | Sức chịu tải nguồn gốc, warmup, stampede, RTO trang đọc |
| **Giỏ hàng tạm, chịu mất một khoảng thay đổi** | RDB snapshots theo policy, hoặc AOF `everysec` nếu cần giảm khoảng mất | Cân bằng chi phí và trải nghiệm người dùng | TTL, RPO được công bố, restore và replication lag |
| **Session đăng nhập** | Chọn theo chính sách phiên: có thể chấp nhận mất toàn bộ, RDB hoặc AOF | Session mất có thể yêu cầu đăng nhập lại, nhưng liên quan an ninh | Revocation, TTL, cookie/token validity và khả năng xử lý logout |
| **Redis giữ state quan trọng trong một workflow** | AOF với chính sách fsync được đo, cộng backup độc lập và protocol idempotent; cân nhắc nguồn khác | Cần giảm mất lệnh và biết quyết định nào đã ACK | Failover async, bất biến, kết quả timeout, RPO/RTO cụ thể |
| **Nguồn duy nhất cho số dư/đơn thanh toán** | Không phê duyệt chỉ nhờ RDB/AOF; cần nguồn quyết định/thiết kế kiểm chứng được | Disk log không bảo vệ toàn bộ tính duy nhất, exactly-once, failover | Transaction semantics, đồng thuận, audit, DR, đối soát bên ngoài |
| **Backup/di chuyển dữ liệu theo mốc** | RDB snapshot và backup storage độc lập | RDB compact, thuận tiện kiểm tra/di chuyển theo snapshot | Tính nhất quán dữ liệu, encryption, version và restore thử |
| **Muốn giảm cửa sổ mất dữ liệu khi restart** | AOF `everysec`/`always` theo benchmark, có thể cùng RDB | Thường giữ nhiều thao tác gần sự cố hơn checkpoint thưa | Disk/fsync latency, rewrite overhead, failed writes, startup replay |
| **Dataset rất lớn, RTO ngắn** | Thử RDB load hoặc AOF có base dạng RDB; đánh giá sharding/parallelism và topology | Chỉ cải thiện persistence chưa chắc đủ nhanh | Dataset volume, recovery bandwidth, cache warming, benchmark restart |

### 14.1. Quy tắc chọn bằng rủi ro, không bằng tên cơ chế

Hãy đánh giá theo thứ tự:

1. **Phân loại data:** nguồn có thẩm quyền hay cache/projection? Có thể tái tạo không, và hậu quả khi mất là gì?
2. **Định nghĩa failure model:** crash process, host power loss, mất volume, mất AZ/region, lỗi người vận hành và mất phản hồi.
3. **Đặt mục tiêu RPO/RTO:** thời gian và phạm vi mất dữ liệu chấp nhận; thời gian trở lại phục vụ theo endpoint.
4. **Đo workload:** write rate, số key, kích thước dataset, phân bố key nóng, chi phí fsync, RDB save và rewrite.
5. **Chọn persistence/replication/backup:** mỗi lớp bảo vệ loại lỗi nào? Có mâu thuẫn với SLA ghi hay RAM/disk budget không?
6. **Test lỗi và restore:** chứng minh khôi phục đúng số command IDs đã được xác nhận.
7. **Ghi nhận giới hạn còn lại:** nếu không đạt mục tiêu, đổi cấu trúc dữ liệu, giảm phạm vi Redis giữ quyền quyết định hoặc chọn nguồn khác.

Nếu mục tiêu là không mất bất kỳ giao dịch tài chính nào sau mọi failure scenario được liệt kê, **một con số `appendfsync` đơn lẻ không đủ làm bằng chứng**.

## 15. Tối ưu RTO mà không làm mất dữ liệu ngoài chủ ý

Giảm thời gian phục hồi có thể bắt đầu từ ba nhóm:

### 15.1. Làm cho dữ liệu cần phục hồi nhỏ hơn và rõ vòng đời

- Đặt TTL hợp lý cho dữ liệu tạm **theo nghiệp vụ**, không dùng TTL để che lỗi thiếu bộ nhớ.
- Không giữ event/log tăng vô hạn trong list/stream mà không có retention/archival policy.
- Hạn chế những cấu trúc key/hash quá lớn gây tăng thời gian serialize, replay và warmup.
- Nếu Redis chỉ là projection từ nguồn khác, cân nhắc **rebuild theo phần** hoặc chủ động không persist những phần có thể tái tạo rẻ.
- Loại bỏ dữ liệu có thể tính lại khỏi tập backup gốc nếu không ảnh hưởng quyết định được công bố.

### 15.2. Tăng khả năng nạp và phục hồi hạ tầng

- Đo tốc độ đọc storage và CPU trong giai đoạn **RDB load** hoặc **AOF replay**; đảm bảo volume có băng thông phù hợp.
- Với multi-part AOF, đánh giá lợi ích từ base có thể nạp nhanh hơn so với replay lịch sử lệnh dài, dựa trên implementation thực.
- Lập đủ disk headroom cho **RDB BGSAVE, AOF rewrite và backup tạm**; tránh chạy cùng lúc các workload I/O nặng không cần thiết.
- Thử khởi động đúng Redis/OS/image phiên bản dự kiến, cùng bộ dữ liệu lớn nhất hợp lý chứ không chỉ dataset nhỏ trong unit test.
- Tách backup khỏi volume phục vụ chính để tránh một lần xóa hoặc mất node phá hủy cả hoạt động và phục hồi.

### 15.3. Lựa chọn rewrite cadence có kiểm chứng

Nếu AOF quá dài, khôi phục có thể mất nhiều thời gian. Rewrite giúp thu gọn nhưng phải trả giá RAM/disk/I/O trong giờ phục vụ. Điều chỉnh các ngưỡng rewrite dựa trên:

- Tốc độ tăng AOF giữa hai lần rewrite.
- Thời gian rewrite p95/p99 và ảnh hưởng tới latency.
- Disk free space ở thời điểm vừa có AOF cũ, AOF mới, base snapshot và incremental log.
- Khoảng thời gian cần để Redis tải trạng thái sau khi đã rewrite.
- Tỷ lệ rewrite lỗi và tình trạng fsync bị trì hoãn.

**Không tối ưu chỉ số file size bằng cách tăng tần suất rewrite vô hạn**; fork/CoW và I/O bổ sung có thể khiến application latency xấu đi hoặc làm hệ thống mất khả năng ghi.

## 16. Ma trận kiểm thử lỗi cho RDB, AOF và failover

Một bài thử persistence phải kiểm chứng **tập dữ liệu phục hồi được**, không chỉ Redis có khởi động lại. Tạo một workload đo được: mỗi lệnh ghi có `operationId`/sequence ổn định, server trả ACK được ghi nhận, và bộ kiểm thử biết lệnh nào bắt đầu/trả kết quả trước thời điểm fault.

| Kịch bản | Cách thử trong môi trường cách ly | Điều phải đo và xác nhận |
| --- | --- | --- |
| Restart sạch Redis | Stop/start theo runbook, không gây crash | Dữ liệu, TTL, thời gian load, trạng thái AOF/RDB |
| Crash process ngay sau một loạt ACK | Dừng tiến trình đột ngột trong môi trường test | Ghi ACK nào còn/mất, RPO quan sát, lỗi log |
| Host/power failure mô phỏng | Mất VM/volume tạm theo công cụ test an toàn | Khác biệt giữa process crash và mất storage/cache |
| Snapshot thưa và bận ghi | Tạo workload khi `BGSAVE` chạy | RDB mốc nào khôi phục, CoW RAM và latency |
| BGSAVE không đủ disk | Giới hạn volume staging, không đụng production | Lỗi persistence, cơ chế chặn ghi, alert |
| AOF `everysec` dưới tải I/O | Gây write load/latency có kiểm soát | `aof_delayed_fsync`, p99 latency, dữ liệu sau crash |
| AOF `always` cùng workload | So sánh với `everysec`/RDB | Throughput/latency, tỷ lệ durability quan sát |
| Crash giữa rewrite | Inject failure vào phase rewrite trong staging | Bộ AOF/manifest sau restart và tính toàn vẹn |
| Truncated AOF tail | Làm hỏng **bản sao test** | Có phát hiện, thông báo lỗi và phục hồi an toàn không |
| Mất một replica/partition mạng | Cắt kết nối trong cluster staging | ACK primary nào thiếu tại replica được failover, giới hạn replication |
| Xóa nhầm key/`FLUSHALL` trong môi trường test | Gửi lệnh xóa có kiểm soát | Backup nào phục hồi trước xóa, RPO/RTO logic |
| Mất volume và phục hồi ngoài máy | Restore bản backup ở failure domain khác | RTO gồm provision + load + validate + cutover |
| Tái dựng cache từ MongoDB | Mất toàn bộ Redis cache | Warmup, database load, user-facing p99, chống stampede |
| Khôi phục version khác | Restore từ file cũ trên môi trường tương thích dự kiến | Format compatibility, client serialization, TTL |

Đừng gây sự cố ngẫu nhiên trên production; cần **môi trường staging, bản copy dữ liệu không nhạy cảm, runbook và quyền được phê duyệt**. Một bài test chỉ kill Redis process không chứng minh dữ liệu bền trước **mất disk hoặc AZ**.

### 16.1. Đo RPO theo ACK, không chỉ timestamp

Một workload thử:

~~~text
operationId=1  SET test:seq:1 v1   ACK tại 10:00:00.100
operationId=2  SET test:seq:2 v2   ACK tại 10:00:00.200
operationId=3  SET test:seq:3 v3   ACK tại 10:00:00.300
operationId=4  SET test:seq:4 v4   ACK tại 10:00:00.400

fault tại 10:00:00.450

Sau restore: kiểm từng operationId đã ACK và giá trị tương ứng.
Không coi các lệnh chưa ACK trước fault là "chắc chắn thất bại".
~~~

Nếu `operationId=4` không còn sau restore, **mất một ghi đã ACK theo phép thử đó**. Nếu chưa thấy `operationId=3` nhưng `4` vẫn còn, phải điều tra thêm về batching, cách ghi/read, failure mode và test harness chứ không giả định dữ liệu luôn mất một “đoạn đuôi” theo timestamp.

Để đối chiếu chính xác, **kiểm tra cả nội dung** chứ không chỉ existence. Ví dụ với `INCRBY` hoặc hash field, số lượng cuối cùng có thể sai dù tất cả tên key vẫn còn.

### 16.2. Đo RTO khi nghiệp vụ đã sẵn sàng

Thời gian cần thống kê:

~~~text
faultDetectedAt
infrastructureReadyAt
redisProcessStartedAt
redisLoadCompletedAt
applicationConnectedAt
dataValidatedAt
businessReadWriteHealthyAt
~~~

Đo p50/p95/p99 của các lần diễn tập nếu có dữ liệu đủ, đồng thời ghi **giới hạn dataset size và failure scenario**. Một báo cáo “RTO=30 giây” không đáng tin nếu chỉ đo giữa Redis start và PING, bỏ qua provisioning, đối soát dữ liệu và việc ứng dụng chỉ phục vụ lại sau nhiều phút.

## 17. Observability: cảnh báo khi khả năng khôi phục đang suy yếu

Chính sách persistence tốt cần được **giám sát liên tục**. Các trường từ `INFO persistence`, `INFO replication` và metric OS/container phải được kết hợp:

| Nhóm | Metric/tín hiệu | Hành động khi xấu đi |
| --- | --- | --- |
| **RDB** | `rdb_last_save_time`, `rdb_last_bgsave_status`, `rdb_bgsave_in_progress` | Kiểm tra mốc backup, disk/RAM, quá hạn snapshot |
| **AOF** | `aof_enabled`, `aof_last_write_status`, `aof_delayed_fsync` | Kiểm tra fsync backlog, storage I/O, lỗi ghi |
| **Rewrite** | `aof_rewrite_in_progress`, `aof_last_bgrewrite_status`, AOF size | Capacity headroom, rewrite failed/stuck |
| **RAM/CoW** | RSS, memory fragmentation, fork time/CoW khi snapshot | Cân nhắc headroom, thời điểm snapshot, workload write |
| **Disk** | Free space, fsync latency, throughput, IOPS, mount status | Tránh hết disk làm persistence lỗi/chặn writes |
| **Replication** | Replica connected, offset/lag, failover events | Xác minh khả năng chịu lỗi và rủi ro mất ACK |
| **Backup** | Backup age, integrity check, restore drill status | Tách quyền/volume, repair process backup |
| **Nghiệp vụ** | Unknown commit, lost acknowledged commands trong test, queue backlog | Đối soát operation ID và bảo vệ invariant |
| **Phục hồi** | Actual RPO/RTO, dataset load time, warmup time | Cập nhật SLO và capacity plan |

Không tạo quá nhiều metric labels theo từng key/operation ID. Theo dõi thống kê theo instance, role, environment và loại operation; lưu correlation IDs ở trace/log được kiểm soát quyền truy cập.

### 17.1. Cảnh báo phải dựa trên mục tiêu dữ liệu

Ví dụ nếu dữ liệu cache chỉ cần restart trong 15 phút, cảnh báo nên tập trung khả năng rebuild và tải nguồn. Nếu Redis là nguồn session tạm, RPO cần mô tả hậu quả mất phiên. Nếu Redis giữ quyết định không thể tái tạo, **không có backup hoặc AOF write error** là mức nghiêm trọng cao, nhưng còn phải xem failover và protocol nghiệp vụ.

Tình trạng `aof_enabled=1` không phải dấu hiệu thành công hoàn chỉnh, giống như **đã tạo file backup hôm qua** không chứng minh có thể restore vào một máy mới hôm nay.

## 18. Những hiểu lầm cần tránh

**“Redis chạy trong RAM nên không thể lưu bền.”** Redis có RDB và AOF. Tuy nhiên phải thiết kế đúng persistence, backup và failure model; không suy ra Redis phù hợp mọi dữ liệu gốc.

**“RDB cứ 60 giây ghi một ảnh.”** Các `save rules` dựa trên cả thời gian lẫn số thay đổi và điều kiện vận hành; snapshot chỉ tính khi hoàn tất thành công. Cửa sổ mất dữ liệu có thể dài hơn cấu hình kỳ vọng khi snapshot thất bại.

**“`BGSAVE` không ảnh hưởng hiệu năng vì chạy nền.”** Fork, CoW, CPU, disk I/O và memory headroom vẫn có thể làm latency tăng.

**“AOF everysec bảo đảm tối đa đúng một giây mất dữ liệu.”** Đây là mục tiêu đồng bộ theo nhịp, không phải bảo đảm tuyệt đối trước mọi tình huống I/O và lỗi storage.

**“AOF always nghĩa là không bao giờ mất một ACK.”** Fsync có chi phí và bảo đảm theo lớp OS/storage; không bảo vệ khỏi lỗi logic, mất cả volume/region hoặc failover async sang replica trễ.

**“AOF rewrite xóa lịch sử nên sẽ bỏ lỡ các ghi trong lúc rewrite.”** Rewrite được thiết kế để giữ trạng thái hiện hành cùng ghi mới theo cơ chế file/buffer của phiên bản; điều phải đo là tính toàn vẹn, chi phí và khả năng phục hồi khi rewrite bị lỗi.

**“Một file appendonly.aof là đủ để backup Redis 7+.”** Multi-part AOF có thể bao gồm manifest, base file và incremental files. Phải lấy **bộ file nhất quán**, không chỉ file có phần mở rộng dễ nhìn.

**“Bật cả RDB và AOF thì khi restart Redis chọn file mới hơn theo timestamp.”** Redis ưu tiên AOF khi AOF được bật và hợp lệ theo semantics tương ứng; RDB độc lập không phải bộ so sánh timestamp với AOF.

**“Có replica nên không cần backup.”** Replication có thể mang theo xóa nhầm; asynchronous failover cũng có thể làm mất ghi đã ACK.

**“WAIT/WAITAOF khiến Redis thành CP transaction engine.”** Chờ một số xác nhận có ích nhưng không tự tạo consensus hoặc transaction xuyên Redis, MongoDB, Cassandra, Neo4j.

**“Service PING OK là RTO đã đạt.”** Cần nạp dữ liệu, xác minh business state, cho Java client kết nối lại và kiểm tra latency/logic nghiệp vụ.

**“SET trả OK, Java có thể gửi lại cùng command sau timeout.”** Timeout có thể xảy ra sau khi server áp dụng lệnh. Với `INCRBY`, `LPUSH` hoặc event side effect, retry mù quáng có thể nhân đôi tác động.

## 19. Bài tập thực hành: chọn chính sách và chứng minh khả năng phục hồi

Hệ thống Java có bốn nhóm dữ liệu:

- **MongoDB** giữ `Order` là nguồn quyết định đơn hàng.
- **Redis** giữ giỏ hàng, session và cache `OrderView`. Một service phụ đề xuất dùng Redis để ghi số lượt mua có điều kiện.
- **Cassandra** giữ read model lịch sử theo khách.
- **Neo4j** giữ graph liên kết khách hàng với đơn đã xác nhận.

Đội vận hành muốn khôi phục Redis nhanh sau restart, nhưng đội sản phẩm không muốn người dùng mất hết giỏ hàng khi một máy Redis crash. Đã có nguy cơ volume đầy lúc AOF rewrite và một số instance chạy trong container có thư mục dữ liệu không gắn persistent volume.

**Yêu cầu thực hiện:**

1. Phân loại cache, session, giỏ hàng và quyết định mua hàng thành **dữ liệu tái tạo được** hay **dữ liệu gốc**. Nêu hậu quả nghiệp vụ nếu mất và nơi nào chịu trách nhiệm khôi phục.
2. Viết ba cấu hình tham khảo: **RDB-only**, **AOF `everysec`**, **RDB + AOF**. Ghi ý nghĩa `save`, `appendonly`, `appendfsync`, `dbfilename`, `appenddirname`, và nêu các giả định version.
3. Vẽ timeline ba lần `SET` sau một `BGSAVE` thành công; crash trước snapshot kế tiếp. Xác định tập ghi có nguy cơ mất nếu chỉ có RDB.
4. Vẽ timeline ACK và fsync trong AOF `everysec`; giải thích tại sao một ACK có thể không được phục hồi và tại sao không được khẳng định giới hạn mất dữ liệu tuyệt đối.
5. Mô tả quy trình **AOF rewrite** và những file nào cần lưu giữ khi Redis 7+ có base/incremental/manifest. Nêu cách backup nhất quán khi rewrite đang chạy.
6. Tạo dataset kiểm thử có 1.000 operation IDs và 100 keys có TTL; chạy fault có kiểm soát trên staging, phục hồi từ RDB/AOF và đo những ID đã ACK không còn cùng TTL còn lại.
7. So sánh thời gian tải dataset từ RDB với AOF khi log dài; đo ảnh hưởng của `BGREWRITEAOF` tới p95/p99 của API Java và bộ nhớ CoW.
8. Đánh giá cấu hình container Redis khi `dir=/data` nhưng `/data` không có persistent volume; đề xuất cách chứng minh restart/reschedule giữ file phục hồi.
9. Mô tả một sự cố xóa nhầm `FLUSHALL`: tại sao cả replica, RDB/AOF mới đều không bảo vệ đủ, và cần backup theo mốc như thế nào?
10. Dùng Lettuce viết `SET`/`GET` và đọc `INFO persistence`; thiết kế logic xử lý timeout của write non-idempotent bằng operation ID thay vì retry vô điều kiện.
11. So sánh RPO/RTO kỳ vọng của **cache OrderView** với **Order nguồn tại MongoDB**; lập kế hoạch warming và đối soát sau khi Redis mất dữ liệu.
12. Thiết kế dashboard và cảnh báo cho `rdb_last_bgsave_status`, `aof_last_write_status`, `aof_delayed_fsync`, disk usage, replication lag, backup age và restore drill RPO/RTO.

Một báo cáo hoàn chỉnh phải có **kết quả đo**, file/config version đã dùng, tập lệnh đã ACK, điểm backup, bước restore, thời gian trở lại phục vụ và những điều **chưa** thể bảo đảm. Không chấp nhận kết luận “dữ liệu bền vì đã bật AOF” nếu chưa thử khôi phục sau sự cố được xác định.

## 20. Kết luận và nguyên tắc vận dụng

**RDB và AOF là hai cơ chế lưu trạng thái Redis có đánh đổi khác nhau.** RDB tạo snapshot compact theo mốc, thường thuận tiện cho backup/khởi động nhưng có thể mất những ghi sau snapshot cuối. AOF lưu các thao tác và dùng chính sách fsync để giảm cửa sổ mất ghi, đổi lại I/O, dung lượng, chi phí rewrite và thời gian replay. Ở các Redis server mới, AOF còn có thể bao gồm **base + incremental files + manifest**, nên backup phải lấy **một bộ file nhất quán**.

Một cấu hình **không thể được đánh giá chỉ bằng `save` hay `appendfsync`**. Cần biết dữ liệu là cache hay nguồn có thẩm quyền, loại sự cố phải chịu, RPO/RTO, cách replica failover, khả năng backup độc lập, chi phí CPU/RAM/disk và thời gian để Java client phục vụ lại.

Trong kiến trúc gồm MongoDB, Redis, Cassandra và Neo4j, xác định **nguồn quyết định theo từng miền**, coi Redis cache/projection là có thể trễ hoặc mất nếu đã có đường rebuild, và không dùng ACK Redis cho một ghi non-idempotent như bằng chứng cuối cùng của cả workflow. Với dữ liệu quan trọng, hãy dùng **operation ID, kiểm tra trạng thái quyết định và bài diễn tập restore** thay vì retry mù quáng.

**Độ bền là điều ta chứng minh bằng dữ liệu sau sự cố; thời gian phục hồi là điều ta đo bằng năng lực phục vụ thực tế.** Chỉ khi hai điều đó phù hợp hợp đồng nghiệp vụ, lựa chọn RDB, AOF hoặc kết hợp mới có ý nghĩa.

### Tài liệu kỹ thuật tham khảo để đối chiếu phiên bản

- [Redis persistence — RDB, AOF và cơ chế rewrite](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).
- [Redis CONFIG GET và quản lý cấu hình](https://redis.io/docs/latest/commands/config-get/).
- [Redis INFO — quan sát persistence](https://redis.io/docs/latest/commands/info/).
- [Redis replication — các giới hạn của replication bất đồng bộ](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).
- [Redis WAIT](https://redis.io/docs/latest/commands/wait/) và [WAITAOF](https://redis.io/docs/latest/commands/waitaof/): xác nhận replica/AOF và các giới hạn.
- [Redis BGSAVE](https://redis.io/docs/latest/commands/bgsave/) và [BGREWRITEAOF](https://redis.io/docs/latest/commands/bgrewriteaof/): snapshot và viết lại AOF.
