# Lựa chọn không lưu bền, RDB, AOF hoặc kết hợp

## 1. Vì sao phải chọn chính sách lưu bền cho Redis?

Redis thường được sử dụng để lưu cache, session, counter, Sorted Set xếp hạng, Stream sự kiện, dữ liệu ứng dụng cần truy cập nhanh và những cấu trúc khóa–giá trị khác. Dữ liệu được thao tác chủ yếu trong bộ nhớ, giúp thời gian đáp ứng thấp. Tuy nhiên, **một lệnh ghi thành công trên Redis không tự đồng nghĩa dữ liệu đã an toàn trên đĩa hoặc sẽ tồn tại sau khi node mất điện**.

Với hệ thống Java có nhiều instance và Redis replication/Cluster, câu hỏi cần trả lời không chỉ là “có bật persistence không?”, mà còn là:

- Nếu tiến trình Redis crash ngay sau khi trả OK, **được phép mất bao nhiêu dữ liệu**?
- Nếu máy chủ hoặc volume hỏng, **mất bao lâu để khôi phục dịch vụ và dữ liệu**?
- Dữ liệu nào **có thể dựng lại** từ database, message broker hoặc API khác?
- Disk I/O, RAM, CPU và tốc độ ghi của workload có chịu được snapshot hay ghi log liên tục không?
- Khi replica được promote, Redis đã ghi AOF/RDB có bảo đảm **không mất một bản ghi đã xác nhận** không?
- Ai sao lưu, thử khôi phục và kiểm chứng kết quả sau khi khởi động lại?

Redis có những lựa chọn phổ biến:

1. **Không lưu bền tự động**: dùng dữ liệu như cache có thể tạo lại.
2. **RDB**: ghi ảnh chụp (*snapshot*) dữ liệu vào file theo lịch hoặc theo yêu cầu.
3. **AOF**: ghi nhật ký những thao tác làm thay đổi dữ liệu để phục hồi bằng replay.
4. **RDB + AOF**: bật đồng thời hai cơ chế, tận dụng ưu điểm và chấp nhận chi phí của cả hai.

~~~mermaid
flowchart TD
    A["Workload Redis: cache, session, queue, state"] --> B{"Có nguồn dữ liệu khác để dựng lại?"}
    B -- "Có, mất cache chấp nhận được" --> C["Cân nhắc không persistence"]
    B -- "Không / cần giữ state" --> D{"RPO chấp nhận được?"}
    D -- "Có thể mất từ snapshot gần nhất" --> E["Cân nhắc RDB"]
    D -- "Muốn giảm cửa sổ mất dữ liệu" --> F["Cân nhắc AOF"]
    F --> G{"Cần thêm snapshot/backup tiện lợi?"}
    G -- "Có" --> H["AOF + RDB"]
    G -- "Không" --> I["AOF với fsync policy phù hợp"]
    E --> J["Backup + diễn tập restore + đo RPO/RTO"]
    H --> J
    I --> J
    C --> K["Kế hoạch warm-up + fallback"]
~~~

**Lưu ý:** sơ đồ giúp định hướng, không thay thế bài kiểm tra sự cố thực tế. Một yêu cầu **không được mất bất kỳ giao dịch nào** có thể cần nguồn ghi bền vững/đồng thuận khác Redis hoặc giao thức ứng dụng bổ sung; không có lựa chọn persistence nào tự bảo đảm mọi ghi đã được client nhận ACK đều tồn tại sau mọi kiểu failover.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **dữ liệu trong RAM**, **snapshot RDB**, **nhật ký AOF**, **replication** và **backup**.
2. Giải thích chính sách **save**, **BGSAVE**, **appendonly**, **appendfsync**, **BGREWRITEAOF** và tác động hiệu năng.
3. Chọn giữa bốn chế độ theo **RPO, RTO, write rate, disk, RAM, khả năng dựng lại và mức độ quan trọng của dữ liệu**.
4. Hiểu vì sao **bật cả RDB và AOF** không có nghĩa Redis thực hiện commit bền vững kiểu giao dịch SQL.
5. Đọc **INFO persistence**, kiểm tra cấu hình thật và xây quy trình backup/restore an toàn.
6. Thiết kế Redis cho ứng dụng Java có retry, idempotency, replication và Cluster, biết phải đối soát khi kết quả ghi chưa chắc chắn.

## 2. Khái niệm nền tảng: durability, RPO, RTO và phạm vi sự cố

### 2.1. Redis xử lý ghi trong RAM trước khi nói đến khôi phục

Một câu lệnh như:

~~~bash
redis-cli -p 6379 SET lab:persistence:cart:42 "2-items"
redis-cli -p 6379 GET lab:persistence:cart:42
~~~

có thể trả **OK** và giá trị vừa ghi. Điều đó chứng minh Redis primary hiện tại đang phục vụ trạng thái tương ứng, **không chứng minh file snapshot đã chứa key hoặc log AOF đã được fsync xuống thiết bị lưu trữ**.

Tính nguyên tử của lệnh, thứ tự xử lý trên một primary, tính bền vững của file và khả năng không mất cập nhật sau failover là **những tính chất khác nhau**.

### 2.2. RPO và RTO đo hai loại thiệt hại khác nhau

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **RPO — Recovery Point Objective** | Chấp nhận mất tối đa bao nhiêu dữ liệu sau sự cố? | Mất không quá 30 giây cập nhật |
| **RTO — Recovery Time Objective** | Cho phép mất bao lâu để dịch vụ/dữ liệu hoạt động trở lại? | Khôi phục trong vòng 5 phút |
| **Durability** | Sau khi ghi được chấp nhận, dữ liệu có còn tồn tại qua dạng lỗi đang xét không? | Crash tiến trình, mất nguồn, hỏng ổ |
| **Availability** | Hệ thống có thể tiếp tục phục vụ khi một node hỏng không? | Replica được promote |
| **Consistency sau khôi phục** | Dữ liệu phục hồi có phù hợp với trạng thái các hệ thống liên quan không? | Đơn hàng SQL và cache Redis khớp nhau |

RPO/RTO là **mục tiêu cần kiểm chứng**, không phải giá trị Redis tự cấp bằng một tùy chọn cấu hình. Ví dụ, RDB snapshot gần nhất cách thời điểm sự cố 8 phút có thể khiến các thay đổi sau snapshot mất nếu không còn nguồn khác. AOF với fsync mỗi giây thường cho cửa sổ mất dữ liệu nhỏ hơn khi crash thông thường, nhưng không bảo đảm một ngưỡng tuyệt đối dưới mọi tình huống I/O/failover.

### 2.3. Xác định mô hình lỗi trước khi chọn chế độ

| Sự cố | Không persistence | RDB | AOF | RDB + AOF |
| --- | --- | --- | --- | --- |
| Khởi động lại tiến trình, RAM mất | Dữ liệu chỉ có trong RAM không được tự phục hồi | Nạp snapshot có sẵn | Replay log hợp lệ | Thường ưu tiên dữ liệu AOF khi AOF bật và dùng được |
| Crash giữa hai kỳ snapshot | Mất trạng thái nếu không có nguồn khác | Mất thay đổi sau snapshot thành công gần nhất | Phụ thuộc mức log đã được ghi/fsync | AOF vẫn là đường khôi phục gần nhất nếu hợp lệ |
| Mất cả disk/volume | Không có file để nạp | File tại volume đó cũng mất | File tại volume đó cũng mất | Cả hai cũng mất nếu cùng vị trí |
| Replication/failover bất đồng bộ | Có thể mất ghi chưa nhân bản | Vẫn có thể mất ghi chưa nhân bản | Vẫn có thể mất ghi chưa nhân bản | Vẫn có thể mất ghi chưa nhân bản |
| Xóa nhầm key hợp lệ rồi persistence ghi nhận | Dữ liệu đã bị xóa khỏi RAM | Snapshot mới có thể không còn key | Log có thể replay thao tác DEL | Hai cơ chế không ngăn xóa nhầm |

**Persistence không thay thế backup**, và **replica không thay thế backup**: một lệnh DEL nhầm hoặc lỗi ứng dụng có thể lan sang replica và được đưa vào cả RDB/AOF. Muốn khôi phục phiên bản dữ liệu trước sự cố logic phải có bản sao lưu được lưu tách biệt, retention và kiểm thử restore.

### 2.4. Tính chất mà một lựa chọn không cung cấp

Không nên đồng nhất:

- **Atomicity**: một INCR đã thực thi nguyên tử trên primary.
- **Replication**: một replica đã nhận cùng thay đổi tại một thời điểm nào đó.
- **Persistence**: Redis đã ghi dữ liệu/log ra nơi lưu trữ.
- **Backup**: có bản sao độc lập có thể phục hồi sau xóa nhầm/hỏng volume.
- **Cross-system transaction**: Redis và database SQL cùng commit hoặc rollback; Redis persistence không cung cấp điều này.

Một hệ thống đòi hỏi chính xác số dư tài khoản hoặc trạng thái thanh toán phải quản lý idempotency, transaction và nguồn dữ liệu có thẩm quyền tương ứng; không thể thay thế chỉ bằng cách bật appendonly.

## 3. Chế độ không lưu bền: nhanh, đơn giản, nhưng chỉ dùng khi mất dữ liệu được phép

### 3.1. Khi nào nên cân nhắc?

Phù hợp khi Redis chỉ là **lớp cache có thể tạo lại**:

- Cache HTTP/API, kết quả truy vấn database, feature flag được nạp từ cấu hình nguồn.
- Dữ liệu tạm thời có TTL ngắn, người dùng chấp nhận cache miss sau restart.
- Job trạng thái được ghi ở nơi khác, Redis chỉ giữ một bản tăng tốc truy cập.
- Môi trường test/lab cần khởi động sạch và không dựa vào trạng thái cũ.

Không phù hợp nếu Redis là **nguồn duy nhất** của session không thể làm mới, transaction chưa được ghi nơi khác, hàng đợi công việc chưa có bản sao, hoặc counter dùng để tính tiền.

### 3.2. Cấu hình minh họa

~~~conf
# redis.conf: vô hiệu snapshot tự động và AOF
save ""
appendonly no
~~~

**save ""** loại bỏ các quy tắc snapshot tự động, còn **appendonly no** tắt AOF. Không nhầm với việc Redis không thể được yêu cầu chụp RDB thủ công: lệnh **SAVE/BGSAVE** hoặc một số thao tác shutdown vẫn có thể tạo snapshot khi được gọi/chỉ định. Một bản RDB cũ nằm sẵn trong thư mục dữ liệu cũng có thể ảnh hưởng việc nạp khi khởi động; cần quản lý file, volume và lifecycle thay vì chỉ nhìn hai dòng config.

Không thay đổi những tùy chọn trên trên Redis production khi chưa hiểu dữ liệu hiện tại, vai trò của node và đường phục hồi. Những ví dụ config trong bài chỉ dành cho một instance lab đã được phép quản trị.

### 3.3. Rủi ro lớn nhất không chỉ là mất RAM

Nếu một node không persistence restart:

~~~text
Redis restart -> key cache biến mất
        |
        v
Hàng nghìn request đồng thời cache miss
        |
        v
Database/source-of-truth tăng tải đột biến
~~~

Do đó, dù không cần file để phục hồi trạng thái Redis, hệ thống vẫn phải có **kế hoạch warm-up**:

1. Giới hạn số request đồng thời đi xuống database trong thời gian cache rỗng.
2. Sử dụng cache-aside, TTL với jitter, request coalescing/single-flight để tránh nhiều client đồng thời rebuild cùng một key.
3. Đặt timeout/circuit breaker và chính sách phục vụ kết quả thay thế nếu nguồn dữ liệu quá tải.
4. Theo dõi cache hit ratio, miss spike, DB p95/p99 và thời gian warm-up.

**Đổi lấy hiệu năng vận hành bằng cách tắt persistence chỉ đúng khi chi phí dựng lại cache thực sự chấp nhận được.**

### 3.4. Một replica không làm chế độ này trở nên bền vững

Nếu primary/replica đều không persistence nhưng replication vẫn hoạt động, replica có thể phục vụ failover khi một node chết. Tuy vậy, nếu tất cả node restart hoặc replica được promote khi chưa nhận đủ ghi, dữ liệu không được bảo đảm giữ nguyên. Replication là cơ chế **sao chép trạng thái đang sống**, không phải bản sao lưu độc lập theo thời gian.

## 4. RDB: snapshot định kỳ của tập dữ liệu

### 4.1. RDB lưu những gì?

**RDB (Redis Database)** là file ảnh chụp trạng thái dữ liệu Redis tại một thời điểm, thường có tên **dump.rdb** tùy **dbfilename**. Redis có thể tạo snapshot khi đạt những điều kiện **save** được cấu hình hoặc khi quản trị viên chủ động yêu cầu.

~~~mermaid
sequenceDiagram
    participant W as Java writers
    participant P as Redis primary
    participant C as Tiến trình nền tạo RDB
    participant D as Disk
    W->>P: SET/HSET/ZADD...
    P->>C: BGSAVE (fork/chụp trạng thái)
    C->>D: Ghi ảnh chụp vào file tạm
    W->>P: Ghi dữ liệu mới trong lúc BGSAVE
    C->>D: Hoàn thành và thay file RDB theo cơ chế an toàn
    Note over P,D: RDB phản ánh snapshot, không gồm mọi ghi sau mốc bắt đầu
~~~

Khi dùng **BGSAVE**, Redis fork một child để thực hiện lưu snapshot. Parent thường tiếp tục phục vụ request. Cơ chế **copy-on-write (CoW)** của hệ điều hành giúp hai tiến trình chia sẻ trang bộ nhớ cho đến khi có ghi thay đổi. Vì thế, snapshot không đòi hỏi dừng mọi request trong suốt quá trình ghi file, nhưng vẫn có chi phí CPU, RAM, disk I/O và thời gian fork.

### 4.2. Cấu hình save theo thời gian và số thay đổi

~~~conf
# Các con số dưới đây chỉ là ví dụ cho instance lab.
save 900 1
save 300 100
save 60 10000
dbfilename dump.rdb
dir /var/lib/redis
~~~

Một dòng **save seconds changes** có ý nghĩa: nếu ít nhất **changes** lần thay đổi được ghi nhận trong khoảng ít nhất **seconds**, Redis có thể kích hoạt snapshot nền theo điều kiện save. Các dòng khác nhau là **những điều kiện thay thế**, không phải phải đồng thời thỏa tất cả. Việc snapshot thực tế còn phụ thuộc khả năng chạy background save, tình trạng lỗi, cấu hình và tải.

Đây **không phải** cam kết “snapshot chính xác cứ 60 giây một lần”; khi không đủ số thay đổi hoặc BGSAVE gặp sự cố, khoảng cách giữa các snapshot có thể dài hơn.

### 4.3. BGSAVE, SAVE và LASTSAVE

~~~bash
redis-cli -p 6379 BGSAVE
redis-cli -p 6379 LASTSAVE
redis-cli -p 6379 INFO persistence
~~~

- **BGSAVE** yêu cầu lưu ảnh chụp ở tiến trình nền và trả kết quả chấp nhận yêu cầu; **không chứng minh snapshot đã hoàn tất ngay khi lệnh trả về**.
- **LASTSAVE** cho timestamp Unix của lần snapshot thành công gần nhất; so sánh trước/sau BGSAVE và kiểm tra **rdb_bgsave_in_progress**, **rdb_last_bgsave_status** để xác nhận.
- **SAVE** thực hiện lưu theo cách đồng bộ và có thể **chặn các client khác trong lúc ghi**; thường tránh dùng trên production, đặc biệt tập dữ liệu lớn.

Không chạy BGSAVE lặp liên tục chỉ để “tăng độ an toàn”; việc tạo snapshot quá dày có thể gây disk contention, CoW tăng mạnh và giảm hiệu năng.

### 4.4. Ưu điểm RDB

| Lợi ích | Vì sao có ích |
| --- | --- |
| File snapshot tương đối gọn | Phù hợp sao lưu định kỳ và chuyển file |
| Khôi phục một ảnh dữ liệu tại thời điểm xác định | Thuận lợi cho DR/seed replica nếu snapshot hợp lệ |
| Không phải fsync từng lệnh ghi ở mô hình chỉ RDB | Overhead ghi thường thấp hơn AOF fsync thường xuyên |
| Có mốc dữ liệu rõ ràng | Dễ diễn tập restore một trạng thái kiểm thử |

### 4.5. Hạn chế RDB

- **RPO phụ thuộc thời điểm snapshot cuối**: các ghi xảy ra sau snapshot có thể mất nếu node crash và không còn nguồn khác.
- Fork có thể tạo **độ trễ đột biến** khi vùng nhớ lớn hoặc hạ tầng thiếu tài nguyên.
- **CoW** có thể làm RAM tăng trong lúc snapshot, nhất là workload ghi cập nhật liên tục.
- Ghi file snapshot cần đủ **dung lượng và băng thông disk**.
- Nếu disk đầy hoặc quyền file sai, BGSAVE có thể thất bại; cần cảnh báo và hiểu chính sách chặn ghi khi snapshot lỗi.

**RDB phù hợp khi chấp nhận phục hồi từ mốc snapshot, cần file backup gọn và hiểu rõ cửa sổ mất dữ liệu.**

## 5. AOF: nhật ký ghi và chính sách đồng bộ xuống đĩa

### 5.1. Append Only File khác RDB ở đâu?

**AOF (Append Only File)** ghi lại các thao tác làm thay đổi trạng thái dữ liệu theo dạng nhật ký mà Redis có thể dùng để xây lại dữ liệu khi khởi động. Thay vì chỉ dựa vào snapshot ở các mốc, Redis có thể ghi những thay đổi liên tục vào AOF.

~~~text
Client --> Redis primary (RAM)
                |
                +--> Append lệnh ghi vào AOF
                           |
                           +--> fsync theo chính sách cấu hình
                                      |
                                      +--> Restart: load/replay dữ liệu hợp lệ
~~~

Không hiểu cơ chế này thành việc Redis append **mọi dòng lệnh người dùng nhập** nguyên xi: Redis cần tạo log ở định dạng và thứ tự hợp lệ phục vụ phục hồi. Một số thao tác có thể được biểu diễn lại hoặc ghi theo cách tương thích với cơ chế AOF. AOF không phải audit log dành cho người đọc, và không nên dùng để dựng danh sách chính xác “ai đã thao tác gì, khi nào”.

### 5.2. Các cấu hình AOF quan trọng

~~~conf
appendonly yes
appendfsync everysec
~~~

**appendonly yes** bật nhật ký AOF. **appendfsync** quyết định mức độ thường xuyên Redis yêu cầu hệ điều hành đồng bộ dữ liệu đã ghi xuống nơi lưu trữ bền vững.

| Chính sách | Hành vi gần đúng | Ưu điểm | Rủi ro/chi phí |
| --- | --- | --- | --- |
| **appendfsync always** | Yêu cầu fsync thường xuyên cho dữ liệu mới ghi theo chính sách | Giảm cửa sổ mất dữ liệu do crash thông thường | Latency ghi và I/O cao; không phải bảo đảm tuyệt đối qua mọi hỏng hóc |
| **appendfsync everysec** | Thực hiện fsync định kỳ, thường khoảng mỗi giây | Điểm cân bằng phổ biến giữa hiệu năng và tính bền | Có thể mất phần log chưa fsync khi crash; I/O chậm có thể làm cửa sổ dài hơn |
| **appendfsync no** | Để hệ điều hành quyết định thời điểm đồng bộ | Giảm ép fsync từ Redis | Có thể mất nhiều cập nhật hơn nếu crash/mất nguồn |

**Ghi nhận trong page cache của OS khác với fsync xuống thiết bị.** Khi tiến trình Redis crash nhưng kernel và disk còn tốt, một số dữ liệu đã write vẫn có thể được flush sau đó; khi mất nguồn/OS crash, những byte chưa bền có thể biến mất. RPO không thể suy ra chỉ từ tên tùy chọn mà cần xét **kiểu sự cố**.

### 5.3. Không nên diễn đạt everysec là “mất tối đa đúng một giây”

Với **appendfsync everysec**, Redis thường đồng bộ định kỳ để giảm cửa sổ mất dữ liệu. Tuy vậy:

- Disk hoặc hệ điều hành có thể chậm/đang bị tắc I/O.
- Quá trình AOF rewrite/backup, tải ghi cao và độ trễ fsync có thể tác động thời gian.
- Mất nguồn, filesystem, controller hoặc ổ đĩa có thể thất bại ngoài giả định lý tưởng.
- Failover có thể promote replica chưa nhận một số ghi, bất kể primary trước đó dùng everysec.

Do đó, nói “thường chỉ có thể mất khoảng một giây cập nhật trong crash thông thường khi mọi thứ vận hành như thiết kế” thận trọng hơn một **SLA RPO ≤ 1 giây tuyệt đối**. Nếu doanh nghiệp yêu cầu RPO 0 cho tiền tệ, phải xem xét cơ chế giao dịch/durability chặt hơn và nguồn sự thật ở lớp khác.

### 5.4. AOF tăng kích thước theo lịch sử ghi

Ví dụ:

~~~bash
redis-cli -p 6379 SET lab:persistence:counter 0
redis-cli -p 6379 INCR lab:persistence:counter
redis-cli -p 6379 INCR lab:persistence:counter
redis-cli -p 6379 INCR lab:persistence:counter
~~~

Giá trị logic cuối là 3, nhưng log có thể biểu diễn nhiều thao tác thay đổi theo thời gian. Nếu chỉ append mãi mà không tái tổ chức, kích thước AOF có thể lớn hơn đáng kể trạng thái dữ liệu hiện tại.

Vì vậy Redis hỗ trợ **AOF rewrite** để tái tạo biểu diễn gọn hơn của trạng thái đã tích lũy, không phải bằng cách xóa những lệnh ngay trong luồng ghi đang hoạt động một cách tùy tiện.

### 5.5. Lợi ích và hạn chế của AOF

**Ưu điểm:** ghi nhật ký gần liên tục; thường giảm cửa sổ mất dữ liệu so với RDB định kỳ; điều chỉnh mức fsync; có thể phục hồi bằng replay từ log hợp lệ.

**Hạn chế:** tăng disk write và latency, log cần rewrite để quản lý dung lượng, replay có thể tốn thời gian, AOF có thể bị **truncated/corrupted**, và file trên cùng volume không bảo vệ trước mất volume/xóa nhầm.

## 6. AOF rewrite và định dạng nhiều phần: cần hiểu trước khi backup

### 6.1. Rewrite không có nghĩa “chạy lại mọi lệnh trên production”

**BGREWRITEAOF** yêu cầu Redis tái tạo AOF ở chế độ nền, dựa trên trạng thái dữ liệu để rút gọn log cần thiết cho lần khởi động kế tiếp. Ví dụ, một key đã được INCR hàng triệu lần nhưng hiện chỉ có một giá trị có thể được diễn đạt bằng trạng thái cuối tương ứng khi xây lại base.

~~~bash
# Chỉ chạy trên Redis lab hoặc instance đã được phép quản trị.
redis-cli -p 6379 BGREWRITEAOF
redis-cli -p 6379 INFO persistence
~~~

Lệnh trả về việc rewrite đã được lên lịch/bắt đầu **không chứng minh rewrite đã hoàn thành thành công**. Theo dõi **aof_rewrite_in_progress**, **aof_last_bgrewrite_status**, kích thước AOF và disk free sau khi xử lý xong.

### 6.2. Redis 7+ và multi-part AOF

Với những phiên bản Redis hiện đại, đặc biệt từ **Redis 7**, AOF thường được quản lý dưới dạng nhiều thành phần:

- **Base AOF**: biểu diễn trạng thái dữ liệu nền tại một mốc. Có thể dùng dạng lệnh hoặc phần mở đầu **RDB preamble** theo cấu hình.
- **Incremental AOF**: ghi các cập nhật mới phát sinh sau mốc base tương ứng.
- **Manifest**: ghi danh sách/quan hệ các phần file cần nạp đúng thứ tự.

~~~text
data directory
  appendonlydir/
    appendonly.aof.manifest           <- khai báo thành phần AOF đang hoạt động
    appendonly.aof.<generation>.base.rdb
    appendonly.aof.<generation>.incr.aof
    ... (tên file/extension tùy phiên bản, cấu hình)
~~~

Đây là **sơ đồ tên file minh họa**, không phải hợp đồng mọi Redis 7/8 đều dùng chính xác những tên hoặc extension đó. Các phiên bản cũ có thể dùng một file AOF đơn; Redis mới có thể thay đổi cách tổ chức file khi rewrite hoặc khi phục hồi.

**Hệ quả vận hành:** không copy duy nhất “appendonly.aof” theo thói quen cũ khi server đang dùng multi-part AOF. Muốn backup nhất quán phải xem xét **manifest và các file base/incremental tương ứng**, thời điểm rewrite đang diễn ra và khả năng snapshot volume/filesystem đúng cách.

### 6.3. RDB preamble trong AOF không đồng nghĩa bật snapshot RDB riêng

Một cấu hình quen thuộc:

~~~conf
appendonly yes
appendfsync everysec
aof-use-rdb-preamble yes
~~~

Khi AOF rewrite sử dụng RDB preamble, phần base có thể được lưu ở **định dạng RDB** để tăng hiệu quả lưu/nạp, trong khi các phần incremental vẫn thể hiện những thay đổi sau đó. Điều này **không có nghĩa** instance đã bật **các quy tắc save RDB định kỳ**.

Phân biệt:

- **Snapshot RDB độc lập** theo lệnh BGSAVE hoặc điều kiện save.
- **Base AOF dạng RDB preamble** như một phần của cơ chế AOF rewrite.

Cả hai đều có thể dùng định dạng RDB ở một điểm, nhưng mục tiêu, lịch, filename và cách khôi phục không hoàn toàn giống nhau.

### 6.4. Chi phí rewrite

BGREWRITEAOF thường sử dụng công việc nền/fork và có thể dẫn tới **CoW memory**, I/O lớn, thay đổi bộ nhớ đệm và độ trễ. Khi workload ghi cao, incremental AOF trong lúc rewrite vẫn tăng, nên tổng disk I/O và dung lượng tạm thời có thể lớn hơn trạng thái ổn định.

Không đặt rewrite dày đặc để cố giảm vài MB AOF; phải quan sát **aof_current_size**, **aof_base_size**, rewrite progress, disk utilization và latency trước khi điều chỉnh ngưỡng tự động.

### 6.5. Khi AOF bị truncated hoặc hỏng

Một sự cố nguồn/disk có thể khiến phần cuối AOF chưa hoàn chỉnh. Redis có cơ chế khởi động và những tùy chọn xử lý AOF bị cắt cụt tùy phiên bản/config (ví dụ **aof-load-truncated**), nhưng **không nên dựa vào đó như bằng chứng không mất dữ liệu**.

Quy trình an toàn khi gặp lỗi:

1. **Dừng thao tác ghi vào bản dữ liệu đang lỗi**, giữ log và file gốc.
2. Tạo **bản sao nguyên trạng** của cả tập AOF liên quan trước khi sửa chữa.
3. Xác định phiên bản Redis, cơ chế single/multi-part, manifest và lỗi được báo.
4. Chỉ dùng công cụ kiểm tra/sửa AOF như **redis-check-aof** theo hướng dẫn phù hợp với đúng phiên bản và sau khi có backup; thao tác sửa có thể **cắt bỏ dữ liệu cuối log**.
5. Khởi động thử trong môi trường cô lập và đối soát với nguồn dữ liệu/backup.
6. Chỉ đưa kết quả phục hồi vào production sau khi chấp nhận rõ mức mất dữ liệu.

Không sửa manifest, xóa file incremental hoặc chạy lệnh fix trên file duy nhất chưa sao lưu chỉ vì Redis không khởi động được.

## 7. Bật kết hợp RDB và AOF: tăng lựa chọn phục hồi, không phải hai bản copy độc lập

### 7.1. Cấu hình minh họa

~~~conf
# Ví dụ cấu hình, không áp dụng mù lên instance đang có dữ liệu quan trọng.
save 900 1
save 300 100
save 60 10000

appendonly yes
appendfsync everysec
aof-use-rdb-preamble yes
~~~

Redis có thể duy trì **các snapshot RDB riêng** và **dữ liệu AOF** trên cùng instance. Khi Redis khởi động với AOF bật và tập file AOF hợp lệ, Redis thường ưu tiên **nạp từ AOF** vì nó có thể chứa những cập nhật mới hơn snapshot RDB; không nên đoán Redis sẽ tự động hợp nhất mọi thứ bằng cách “nạp RDB rồi replay AOF bất kỳ”.

Với multi-part AOF, phần base và incremental của chính tập AOF được nạp theo **manifest** của cơ chế đó. Không trộn một file RDB tự chọn với một incremental AOF không cùng thế hệ rồi coi là một quy trình restore hợp lệ.

### 7.2. Vì sao vẫn cần RDB khi đã dùng AOF?

Một số lý do thực tế:

- Có **snapshot độc lập** dễ lưu trữ, vận chuyển và thử khôi phục.
- Có thể xây chính sách backup theo mốc, giữ nhiều phiên bản RDB để khôi phục lỗi logic.
- Có thêm phương án phục hồi hoặc điều tra khi AOF gặp sự cố, dù dữ liệu trong snapshot có thể cũ hơn.
- Có thể phục vụ yêu cầu DR và kiểm toán backup theo mốc thời gian.

Nhưng mỗi lần BGSAVE và BGREWRITEAOF đều tiêu thụ tài nguyên; chạy cả hai trên node tải cao cần **dự phòng RAM/IO/CPU** và lịch phối hợp phù hợp.

### 7.3. Khi bật cả hai, cửa sổ mất dữ liệu phụ thuộc đường restore

Ví dụ:

~~~text
10:00:00  RDB snapshot thành công
10:04:00  AOF chứa các ghi đến 10:04:00
10:04:01  Server mất điện
~~~

Nếu tập AOF phục hồi được, dữ liệu thường gần 10:04 hơn RDB 10:00. Nếu AOF không dùng được và phải khôi phục từ RDB 10:00, có thể mất thêm nhiều phút cập nhật. **Bật RDB không cải thiện tần suất fsync AOF**, mà bổ sung một điểm phục hồi độc lập theo chính sách snapshot.

Tất cả những mốc trên là ví dụ; trên hệ thật phải xét AOF đã fsync đến đâu, timestamp của RDB, tính hợp lệ của file và thời điểm node/replica được phục hồi.

### 7.4. Kết hợp không thay cho backup tách biệt

Nếu RDB và AOF đều được lưu trên cùng một ổ bị phá hủy, cả hai đều biến mất. Nếu hacker có quyền xóa toàn bộ volume, hoặc người vận hành nhầm lệnh phá dữ liệu và Redis ghi lại thao tác đó, hai file trên cùng máy không thể cung cấp lịch sử độc lập đáng tin cậy.

**Thiết kế backup vẫn phải có tách biệt về vị trí, phân quyền, retention, kiểm thử phục hồi và ít nhất một bản sao không dễ bị sửa/xóa cùng với nguồn.**

## 8. Ma trận chọn chế độ theo workload và RPO/RTO

### 8.1. So sánh thực tế

| Tiêu chí | Không persistence | Chỉ RDB | Chỉ AOF | RDB + AOF |
| --- | --- | --- | --- | --- |
| Mục tiêu chính | Cache có thể dựng lại | Snapshot theo mốc | Nhật ký thay đổi gần liên tục | Có cả log gần đây và snapshot |
| Khôi phục sau restart | Không tự phục hồi RAM đã mất | Nạp snapshot gần nhất | Nạp/replay AOF hợp lệ | Thường nạp theo AOF hợp lệ khi AOF bật |
| Cửa sổ mất cập nhật | Có thể toàn bộ trạng thái node | Sau snapshot cuối | Phụ thuộc fsync/IO | Phụ thuộc AOF khi khôi phục theo AOF; RDB là mốc dự phòng |
| I/O định kỳ | Thấp do persistence | Spike khi snapshot | Ghi log và fsync liên tục | Cộng chi phí hai cơ chế |
| RAM tạm thời cho fork/CoW | Không do RDB/AOF rewrite | Có khi BGSAVE | Có thể có khi BGREWRITEAOF | Có thể có từ cả hai loại background task |
| Khả năng backup theo thời điểm | Cần dựng lại từ nguồn | Tốt với snapshot đã kiểm tra | Cần sao lưu nhất quán tập AOF | Linh hoạt nhưng phức tạp hơn |
| Phức tạp vận hành | Thấp ở file, cao ở warm-up | Trung bình | Trung bình–cao | Cao hơn |
| Phù hợp nhất | Cache thuần, dữ liệu có nguồn thật | State chấp nhận mất vài mốc gần đây | State cần RPO nhỏ hơn và chịu được AOF | State quan trọng, cần nhiều đường phục hồi |

**Không nên đọc bảng như một hệ xếp hạng tuyệt đối.** Ví dụ AOF thường có RPO tốt hơn RDB nhưng nếu disk bị mất, không có backup nào thì kết quả cũng là mất toàn bộ. RDB có thể nạp nhanh và đơn giản, nhưng với dataset lớn hoặc bộ nhớ hạn chế vẫn có thể kéo dài RTO.

### 8.2. Bốn tình huống thiết kế điển hình

**Tình huống A — Cache catalog:** database PostgreSQL là nguồn chính xác, Redis chỉ giữ các bản ghi đọc nhiều và TTL vài phút. Chấp nhận mất toàn bộ cache sau restart, nhưng phải có cache warming/backpressure. **Không persistence** có thể là lựa chọn tốt nếu nguồn DB chịu được miss burst.

**Tình huống B — Dữ liệu phân tích tạm:** Redis giữ trạng thái đếm/aggregation đang tính, có thể tái nạp nhưng tốn chi phí. Chấp nhận mất dữ liệu từ snapshot gần nhất và có lịch backup. **RDB** có thể đủ nếu RPO/RTO được đo và sản phẩm chấp nhận rollback.

**Tình huống C — State công việc khó dựng lại:** một worker ghi nhiều thay đổi không dễ replay; cần giảm cửa sổ mất cập nhật. **AOF everysec/always tùy mục tiêu** có thể phù hợp hơn RDB-only, với chi phí I/O và giới hạn khi failover cần được đánh giá.

**Tình huống D — Redis giữ nhiều loại state quan trọng:** muốn AOF để phục hồi gần đây, thêm RDB độc lập để backup/DR và kiểm thử restore. **Kết hợp RDB + AOF** có thể là lựa chọn cân bằng, nhưng phải tính kỹ tài nguyên fork/CoW, backup consistency và quy trình khôi phục.

### 8.3. Đặt số liệu trước khi quyết định

Giả sử một hệ thống có:

~~~text
Write rate trung bình: 5.000 thao tác thay đổi/giây
RPO mục tiêu:         <= 15 giây
RTO mục tiêu:         <= 10 phút
Dung lượng RAM:       16 GiB
Số node Redis:        1 primary + 1 replica
~~~

Nếu chỉ RDB với snapshot cách nhau vài phút, **rủi ro mất dữ liệu sau snapshot** có thể không phù hợp RPO 15 giây. AOF everysec có thể giảm cửa sổ trong crash thông thường, nhưng **không tự chứng minh RPO 15 giây** trước lỗi disk, failover replica chậm hoặc vận hành backup sai. Cần thử nghiệm ghi tải, ép lỗi kiểm soát và đo dữ liệu phục hồi.

Đồng thời, cần ước lượng **AOF bytes/s** và **disk bandwidth**, không chỉ số lệnh/s: một lệnh HSET giá trị 1 KiB khác nhiều lệnh INCR chỉ vài byte. RTO 10 phút còn phụ thuộc tốc độ nạp file, CPU/disk phục hồi, kích thước dataset và warm-up kết nối Java.

### 8.4. Công thức tính chi phí mất dữ liệu sơ bộ

Nếu ghi trung bình \(W\) thay đổi/giây và một sự cố làm mất \(\Delta t\) giây ghi mới nhất, số thao tác có khả năng cần đối soát gần đúng:

\[
\text{lost operations} \approx W \times \Delta t
\]

Ví dụ **5.000 ghi/giây × 10 giây = khoảng 50.000 thao tác** cần kiểm tra sau sự cố. Đây là số thao tác, **không phải** số key duy nhất hoặc số bản ghi nghiệp vụ bị mất: nhiều thao tác có thể cùng cập nhật một key, một số lệnh idempotent, một số lệnh ảnh hưởng nhiều field.

Không suy ra lượng dữ liệu mất chính xác chỉ bằng phép tính này; phải đối soát với nguồn sự thật, event log và trạng thái đã được client nhận ACK.

## 9. Cấu hình và quan sát trạng thái persistence đúng cách

### 9.1. Không lấy file redis.conf làm bằng chứng duy nhất

Redis có thể được chạy qua container, systemd, command-line flags hoặc managed Redis với cấu hình khác file bạn đang xem. Muốn biết instance hiện hành đang hoạt động ra sao, hãy hỏi **chính endpoint Redis mà ứng dụng đang kết nối**:

~~~bash
redis-cli -p 6379 CONFIG GET save
redis-cli -p 6379 CONFIG GET appendonly
redis-cli -p 6379 CONFIG GET appendfsync
redis-cli -p 6379 CONFIG GET dir
redis-cli -p 6379 CONFIG GET dbfilename
redis-cli -p 6379 INFO persistence
~~~

Một số môi trường managed/ACL giới hạn CONFIG GET. Khi đó đọc thông số qua dashboard/provider và kiểm chứng bằng phương pháp được phép; đừng nới ACL hoặc dùng tài khoản quản trị chỉ để chạy một bài kiểm tra.

**CONFIG GET trả cấu hình hiện hành**, không tự chứng minh file disk đang ghi thành công. **INFO persistence** và log hệ thống mới giúp đánh giá các lỗi gần đây và hoạt động thực.

### 9.2. Các trường hữu ích trong INFO persistence

| Trường thường gặp | Ý nghĩa để chẩn đoán |
| --- | --- |
| **rdb_bgsave_in_progress** | Có tiến trình lưu snapshot RDB nền đang chạy hay không |
| **rdb_last_bgsave_status** | Trạng thái thành công/thất bại của lần BGSAVE gần nhất |
| **rdb_last_save_time** | Thời điểm snapshot gần nhất được ghi nhận |
| **rdb_changes_since_last_save** | Mức thay đổi được theo dõi từ snapshot gần nhất |
| **aof_enabled** | AOF có được bật hay không |
| **aof_rewrite_in_progress** | Có đang rewrite AOF hay không |
| **aof_last_bgrewrite_status** | Trạng thái của lần AOF rewrite gần nhất |
| **aof_last_write_status** | Có lỗi ghi AOF đã được ghi nhận hay không |
| **aof_current_size** | Kích thước logic/được báo cáo của AOF hiện hành |
| **aof_base_size** | Mốc tham chiếu cho đánh giá mức tăng AOF so với base |
| **aof_delayed_fsync** | Số lần fsync bị trễ theo metric phiên bản hỗ trợ |

Tên metric, đơn vị và số field có thể khác theo **phiên bản Redis, chế độ persistence và môi trường managed**. Trường bị thiếu **không** tự đồng nghĩa Redis bị lỗi; cần đọc tài liệu đúng version và so sánh trước/sau một thay đổi có kiểm soát.

Ví dụ quy trình quan sát:

~~~text
1. Kiểm tra CONFIG GET appendonly / save.
2. Đọc INFO persistence, ghi nhận rdb_last_bgsave_status và aof_last_write_status.
3. Xem disk free, disk latency, log Redis và hệ điều hành.
4. Khi thấy lỗi, kiểm tra từ thời điểm nào Redis không thể lưu bền.
5. Đối chiếu với yêu cầu RPO/RTO và đường phục hồi dự phòng.
~~~

### 9.3. stop-writes-on-bgsave-error và lỗi disk

Khi RDB được cấu hình và việc lưu snapshot gặp lỗi, Redis có tùy chọn như **stop-writes-on-bgsave-error** để ngừng nhận một số thao tác ghi theo chính sách, tránh tiếp tục tạo cảm giác an toàn khi persistence đang thất bại.

Khi gặp:

~~~text
MISCONF Redis is configured to save RDB snapshots,
but it is currently unable to persist on disk
~~~

đừng “sửa” bằng cách vội tắt cơ chế bảo vệ ghi trên production. Cần điều tra:

- Volume có đầy không, inode còn không?
- User chạy Redis có quyền ghi thư mục và file không?
- BGSAVE thất bại do fork, RAM/CoW, kernel policy hoặc lỗi I/O?
- Khi nào snapshot cuối thành công và có backup độc lập nào?
- Có cách giảm tải/tăng dung lượng hoặc chuyển traffic an toàn không?

Sau khắc phục, xác nhận snapshot/AOF hoạt động thật. **Một phản hồi ghi thành công khi cơ chế bảo vệ bị vô hiệu không chứng minh durability đã trở lại.**

### 9.4. CONFIG SET và CONFIG REWRITE không phải thao tác vô hại

Trong môi trường được phép quản trị, Redis có thể hỗ trợ đổi cấu hình runtime bằng **CONFIG SET**. Nhưng:

- Một số tham số đổi được lúc chạy, một số không hoặc có hạn chế theo version.
- Đổi runtime có thể kích hoạt công việc nền, tăng disk I/O, latency và RAM.
- **CONFIG REWRITE** có thể ghi cấu hình về file, nếu có file phù hợp và quyền ghi; môi trường container/managed có thể không hỗ trợ.
- Khi server restart hoặc được orchestration khởi tạo lại, cấu hình runtime chưa được lưu/không được quản lý trong IaC có thể **mất hiệu lực**.

**Không chạy CONFIG SET appendonly yes/no trên instance có dữ liệu quan trọng chỉ để thực hành.** Hãy tạo Redis lab riêng với cấu hình chủ động ngay từ lúc khởi động, rồi đo sự khác biệt trên node đó.

## 10. Chi phí RAM, CPU, disk và ảnh hưởng lên latency Java

### 10.1. Fork và copy-on-write

Khi Redis tạo tiến trình nền phục vụ BGSAVE hoặc một số dạng AOF rewrite, parent vẫn tiếp tục xử lý ghi. Trang bộ nhớ bị sửa sau khi fork có thể phải **sao chép theo copy-on-write**. Tác động:

~~~text
Redis dataset lớn + write rate cao
         |
         +--> fork có thể gây latency spike
         +--> parent ghi làm tăng số trang CoW
         +--> RAM thực tế có thể tăng đáng kể
         +--> child ghi RDB/AOF base dùng disk I/O
~~~

Một node có **maxmemory 8 GiB** và RAM vật lý chỉ nhỉnh hơn 8 GiB không tự chắc an toàn cho fork, CoW, client buffers, allocator overhead và page cache. Phải dự phòng headroom dựa trên workload. **maxmemory không phải giới hạn cứng cho toàn bộ RSS của Redis và child process**.

### 10.2. Disk bandwidth và fsync có thể ảnh hưởng p99

AOF appendfsync always có thể đòi hỏi độ trễ lưu bền thấp ở đường ghi. Nếu disk đang phục vụ snapshot, rewrite hoặc các container khác, p95/p99 của SET/HSET/INCR có thể tăng.

Các metric cần ghép khi phân tích:

| Nơi đo | Chỉ số |
| --- | --- |
| Java/Lettuce | Command latency p50/p95/p99, timeout, retry, connection pool wait |
| Redis | INFO persistence, INFO memory, INFO stats, SLOWLOG, LATENCY nếu bật |
| Hệ điều hành | Disk throughput, disk utilization, I/O wait, fsync latency, filesystem errors |
| Container/VM | CPU throttling, memory limit, OOM kill, volume quota |
| Ứng dụng | Tỷ lệ timeout ghi có kết quả chưa xác định, request replay/đối soát |

~~~bash
redis-cli -p 6379 INFO persistence
redis-cli -p 6379 INFO memory
redis-cli -p 6379 INFO stats
redis-cli -p 6379 SLOWLOG GET 10
redis-cli -p 6379 LATENCY LATEST
~~~

**SLOWLOG** không bao gồm toàn bộ thời gian socket/network/client queue, còn LATENCY monitor phụ thuộc cấu hình thu thập. Không thấy lệnh chậm trong SLOWLOG **không chứng minh** Java không bị latency do disk/connection ở một lớp khác.

### 10.3. Chạy snapshot và rewrite cùng thời điểm cần cân nhắc

Một RDB BGSAVE lớn và AOF rewrite cũng có thể cần công việc background, fork/CoW và dùng disk. Redis có cơ chế điều phối/trì hoãn các background job tùy phiên bản, nhưng **đừng tự giả định mọi thứ sẽ chạy song song miễn phí hoặc không ảnh hưởng throughput**.

Nếu có lịch sao lưu bên ngoài và auto rewrite, theo dõi các khoảng giao nhau và độ trễ. Có thể điều chỉnh lịch nghiệp vụ hoặc năng lực IO để tránh giờ cao điểm, sau khi đo chứ không điều chỉnh ngẫu nhiên.

### 10.4. Kiểm tra độ trễ startup

RTO không chỉ là thời gian boot tiến trình:

~~~text
Thời gian khởi động Redis
    + thời gian nạp RDB/AOF
    + thời gian bắt kịp replication / failover
    + thời gian chuyển DNS/endpoint
    + warm-up cache/client
    + kiểm tra ứng dụng sẵn sàng phục vụ
~~~

Một Redis có thể trả PING trước hoặc sau những bước vận hành khác tùy môi trường; readiness của ứng dụng cần xác định rõ mức tải, dữ liệu còn đủ và các dependency có hoạt động chưa. Nếu phải load dataset lớn từ AOF, cần diễn tập restore thay vì chỉ đo restart trên dữ liệu nhỏ.

### 10.5. Eviction và expired key không giống dữ liệu bị mất do persistence

Redis có thể tự xóa key khi TTL hết hạn và có thể evict key theo chính sách **maxmemory-policy**. Nếu sau restart một key không còn, nguyên nhân có thể là:

- Key chưa từng nằm trong snapshot/AOF đã phục hồi.
- Key **đã hết TTL**, Redis loại bỏ khi nạp/truy cập theo ngữ nghĩa expiration.
- Key đã bị DEL hoặc bị eviction trước khi lưu.
- Ứng dụng đã ghi vào **database index/endpoint** khác.

Không kết luận “RDB bị lỗi” chỉ vì một key TTL 30 giây không còn sau khi restore 10 phút. Kiểm chứng bằng key không có TTL trong lab và ghi lại timestamp/TTL của các key có thời hạn.

## 11. Backup và restore: thử khôi phục mới biết mức bền thực tế

### 11.1. Phân biệt ba lớp khôi phục

| Lớp | Công dụng | Không thay thế được gì? |
| --- | --- | --- |
| **Persistence tại node** | Nạp lại dữ liệu sau restart/crash với file còn nguyên | Không bảo vệ mất toàn bộ volume |
| **Replica / Sentinel / Cluster failover** | Tiếp tục phục vụ khi node mất | Không giữ lịch sử trước xóa nhầm hoặc bảo đảm ghi mới nhất đã replicate |
| **Backup độc lập** | Khôi phục sau mất volume, lỗi logic, ransomware, sửa nhầm | Không tự giúp traffic tiếp tục tức thời nếu chưa có DR plan |

Một kiến trúc đáng tin cần xem cả ba thay vì chọn chỉ một.

### 11.2. Sao lưu RDB theo mốc

Quy trình mẫu ở mức vận hành:

1. Xác định node nguồn, quyền truy cập, disk free và thời điểm lưu.
2. Yêu cầu **BGSAVE** trong thời gian phù hợp nếu cần snapshot mới.
3. Chờ **rdb_bgsave_in_progress=0**, kiểm tra **rdb_last_bgsave_status=ok** và **LASTSAVE** đã cập nhật nếu mong đợi.
4. Sao chép **file RDB hoàn chỉnh** đến vị trí lưu backup riêng theo công cụ được phép.
5. Ghi metadata: môi trường/cluster, Redis version, thời gian snapshot, checksum, kích thước và khoá mã hóa nếu dùng.
6. Thử phục hồi backup ở môi trường cô lập, kiểm tra dữ liệu và TTL, sau đó xác nhận backup có thể dùng.

Việc file **dump.rdb** tồn tại không chứng minh nó là snapshot mới nhất hay đủ dữ liệu. Nếu BGSAVE thất bại, file cũ có thể vẫn còn. Không gọi việc “đã copy xong” là **backup thành công** khi chưa kiểm chứng phục hồi.

### 11.3. Sao lưu AOF nhiều phần

Với Redis dùng multi-part AOF, phải lấy một bộ **base, incremental và manifest tương thích với cùng trạng thái logic**. Copy từng file trong khi BGREWRITEAOF thay đổi manifest có thể tạo một backup không nhất quán.

Hãy dùng một cơ chế hỗ trợ **quiesce, snapshot filesystem/volume nhất quán hoặc quy trình backup tương thích Redis version**; không tự gộp các phần file lấy tại những mốc khác nhau. Giữ nguyên metadata và kiểm tra file trên máy restore test.

Nếu có RDB snapshot độc lập đáng tin và nguồn log nghiệp vụ, có thể chọn backup bằng RDB và replay sự kiện theo thiết kế; nhưng **không** coi một RDB từ ngày hôm qua có khả năng tạo lại mọi cập nhật nếu event log không tồn tại.

### 11.4. Restore phải thực hiện thử ở môi trường cô lập trước

Quy trình mẫu:

~~~mermaid
flowchart TD
    A["Nhận backup + metadata"] --> B["Xác minh checksum/phiên bản/quyền"]
    B --> C["Tạo Redis instance cô lập, volume trống"]
    C --> D["Đặt đúng tập RDB hoặc AOF phù hợp"]
    D --> E["Khởi động và đọc log loading"]
    E --> F["Kiểm tra số key, loại dữ liệu, TTL và mẫu giá trị"]
    F --> G["Đối soát nghiệp vụ, đo thời gian khôi phục"]
    G --> H{"Đạt RPO/RTO và dữ liệu đúng?"}
    H -- "Có" --> I["Phê duyệt DR/cutover theo quy trình"]
    H -- "Không" --> J["Điều tra và chọn bản backup khác"]
~~~

**Không** copy file backup đè lên data directory của một Redis production đang chạy. Không đưa một bản phục hồi chưa kiểm chứng vào endpoint đang phục vụ request ghi thật. Nếu Redis cũ bật AOF mà bạn chỉ đặt RDB mới, Redis có thể vẫn nạp AOF cũ theo cấu hình; hãy khởi tạo một môi trường restore có cấu hình và tập file **phù hợp đúng dự định**.

### 11.5. Cần kiểm tra dữ liệu theo ngữ nghĩa, không chỉ DBSIZE

Sau restore có thể kiểm tra:

~~~bash
redis-cli -p 6389 PING
redis-cli -p 6389 DBSIZE
redis-cli -p 6389 TYPE lab:persistence:cart:42
redis-cli -p 6389 GET lab:persistence:cart:42
redis-cli -p 6389 TTL lab:persistence:cart:42
redis-cli -p 6389 INFO persistence
~~~

**DBSIZE** là số key trong một logical Redis database tại thời điểm đọc; không phải chứng cứ mọi bản ghi nghiệp vụ đã khớp. Trong Cluster, các database logical có giới hạn khác standalone và DBSIZE trên một node không phải tổng toàn Cluster. Kiểm tra **mẫu key**, phân phối kiểu dữ liệu, count của tập quan trọng và đối chiếu với database/event ID nếu nghiệp vụ yêu cầu.

### 11.6. Chiến lược bảo mật backup

RDB và AOF có thể chứa dữ liệu nhạy cảm theo schema ứng dụng, bao gồm token, session, email hoặc giá trị cache từ database. Nên:

- Dùng mã hóa backup **at rest** và bảo vệ vận chuyển qua kết nối đáng tin.
- Tách quyền đọc backup khỏi quyền quản trị Redis trực tiếp.
- Áp dụng retention, audit log, hạn chế tải bản backup xuống máy cá nhân.
- Kiểm thử restore vào môi trường có quyền phù hợp và xóa bản tạm theo chính sách.
- Giữ một bản backup không dễ bị sửa/xóa cùng với dữ liệu nguồn nếu mô hình rủi ro cần.

Không gửi file dump hoặc AOF thô lên một dịch vụ phân tích công khai khi chưa được phép, vì tên key và value có thể chứa thông tin bảo mật.

## 12. Thực hành: đối chiếu không persistence, RDB và AOF trên ba instance riêng

### 12.1. Quy tắc an toàn của bài lab

**Không** tắt persistence trên Redis production rồi restart để “kiểm chứng”. Bài lab cần ba **Redis container/instance cô lập**, không có dữ liệu thật:

| Instance | Cổng host | Chế độ |
| --- | ---: | --- |
| **redis-no-persist-lab** | 6388 | Không snapshot, không AOF |
| **redis-rdb-lab** | 6389 | Chỉ RDB, snapshot được yêu cầu thủ công |
| **redis-aof-lab** | 6390 | Chỉ AOF, appendfsync everysec |

Các ví dụ Docker dưới đây dành cho **shell kiểu Bash/WSL** có Docker và image Redis tương ứng đã được cho phép. Trên Windows PowerShell, cách truyền đối số chuỗi rỗng có thể khác; có thể dùng WSL/Git Bash hoặc tạo file config riêng trong môi trường lab. Không chạy các lệnh Docker trên server chia sẻ nếu tên container/cổng đã có người sử dụng.

Docker image **redis:7.4** là một ví dụ phiên bản đã biết hỗ trợ các cơ chế nêu trong bài; hãy thay bằng image Redis đã được đội vận hành kiểm chứng nếu môi trường không có tag đó. Container dùng **writable layer của chính container** để quan sát restart; **xóa container là xóa dữ liệu lab** nếu không mount volume riêng.

### 12.2. Khởi động ba Redis cô lập

~~~bash
# Chỉ tạo mới nếu ba tên container dưới đây chưa tồn tại.
docker run -d --name redis-no-persist-lab -p 127.0.0.1:6388:6379 redis:7.4 redis-server --save "" --appendonly no
docker run -d --name redis-rdb-lab -p 127.0.0.1:6389:6379 redis:7.4 redis-server --save 60 1 --appendonly no
docker run -d --name redis-aof-lab -p 127.0.0.1:6390:6379 redis:7.4 redis-server --save "" --appendonly yes --appendfsync everysec
~~~

Trong ví dụ Docker **không có -v volume**, việc **docker restart** cùng container giữ writable layer, khác với **docker rm** rồi tạo container mới. Nếu mục tiêu là kiểm tra mất cả volume, cần một bài DR khác có backup được lưu độc lập.

Kiểm tra:

~~~bash
docker exec redis-no-persist-lab redis-cli PING
docker exec redis-rdb-lab redis-cli PING
docker exec redis-aof-lab redis-cli PING

docker exec redis-no-persist-lab redis-cli CONFIG GET appendonly
docker exec redis-rdb-lab redis-cli CONFIG GET save
docker exec redis-aof-lab redis-cli CONFIG GET appendfsync
~~~

Mỗi PING nên trả **PONG**. Nếu không, xem log của đúng container lab; không kết luận dữ liệu bị mất khi container thực ra chưa khởi động thành công.

### 12.3. Thử chế độ không persistence

~~~bash
docker exec redis-no-persist-lab redis-cli SET lab:persistence:marker no-persist
docker exec redis-no-persist-lab redis-cli GET lab:persistence:marker
docker restart redis-no-persist-lab
docker exec redis-no-persist-lab redis-cli GET lab:persistence:marker
~~~

Trên container **vừa tạo sạch**, không bật cả RDB lẫn AOF và không gọi BGSAVE thủ công, kết quả sau restart thông thường là **nil**. Điều này chứng minh **trạng thái RAM không được tự ghi ra file** cho kịch bản lab; không phải chứng minh Redis không thể được backup bằng cách khác.

Nếu vẫn nhận giá trị cũ, kiểm tra cấu hình thực tế, dữ liệu file có sẵn từ một instance trước, volume được mount hoặc việc đang truy vấn nhầm endpoint.

### 12.4. Thử RDB sau khi BGSAVE thành công

~~~bash
docker exec redis-rdb-lab redis-cli SET lab:persistence:marker rdb-value
docker exec redis-rdb-lab redis-cli BGSAVE
docker exec redis-rdb-lab redis-cli INFO persistence
docker exec redis-rdb-lab redis-cli LASTSAVE
~~~

**Đừng restart ngay sau câu BGSAVE**: nó chỉ phát lệnh bắt đầu background save. Hãy đợi **rdb_bgsave_in_progress=0** và **rdb_last_bgsave_status=ok**, kiểm tra **LASTSAVE** đã có mốc thành công phù hợp.

Sau khi có bằng chứng BGSAVE thành công:

~~~bash
docker restart redis-rdb-lab
docker exec redis-rdb-lab redis-cli GET lab:persistence:marker
docker exec redis-rdb-lab redis-cli INFO persistence
~~~

Key **lab:persistence:marker** không đặt TTL, nên thường khôi phục thành **rdb-value** từ RDB trong container được giữ nguyên writable layer.

**Giới hạn:** vì bài lab chủ động tạo snapshot ngay trước restart, nó **không kiểm chứng rủi ro mất cập nhật** khi crash giữa các snapshot. Muốn kiểm tra RPO, cần kịch bản khởi tạo/sửa dữ liệu **sau** snapshot, ép lỗi ở môi trường test và biết chính xác loại restart/crash mô phỏng.

### 12.5. Thử AOF và quan sát trạng thái fsync/rewrite

~~~bash
docker exec redis-aof-lab redis-cli SET lab:persistence:marker aof-value
docker exec redis-aof-lab redis-cli INCR lab:persistence:counter
docker exec redis-aof-lab redis-cli INCR lab:persistence:counter
docker exec redis-aof-lab redis-cli INFO persistence
~~~

Do AOF bật và container còn nguyên writable layer, sau khi dữ liệu đã được ghi/sync theo điều kiện bình thường:

~~~bash
docker restart redis-aof-lab
docker exec redis-aof-lab redis-cli GET lab:persistence:marker
docker exec redis-aof-lab redis-cli GET lab:persistence:counter
~~~

Kết quả thường thấy là **aof-value** và **2**. Tuy nhiên, **docker restart là một shutdown tương đối có trật tự**, không mô phỏng mất điện đột ngột, controller lỗi hoặc replica promotion. Vì thế bài lab chỉ kiểm tra khởi động lại từ AOF hợp lệ, **không chứng minh fsync everysec có RPO tuyệt đối bằng không**.

Nếu muốn quan sát rewrite:

~~~bash
docker exec redis-aof-lab redis-cli BGREWRITEAOF
docker exec redis-aof-lab redis-cli INFO persistence
~~~

Đợi rewrite hoàn tất rồi kiểm tra trạng thái; không kết luận thành công ngay khi BGREWRITEAOF được chấp nhận. Không sửa file manifest trực tiếp trong container.

### 12.6. Dọn môi trường lab

~~~bash
# Lệnh này XÓA ba container đã tạo và mọi dữ liệu trong writable layer của chúng.
# Chỉ chạy sau khi bạn chắc chắn đó là container lab do chính mình sở hữu.
docker rm -f redis-no-persist-lab redis-rdb-lab redis-aof-lab
~~~

Không dùng **FLUSHALL**, không thay đổi config trên Redis cổng 6379 đang phục vụ các ứng dụng khác, và không xóa container/volume ngoài phạm vi lab.

### 12.7. Bảng kỳ vọng của bài thực hành

| Kiểm tra | Không persistence | RDB sau BGSAVE | AOF everysec |
| --- | --- | --- | --- |
| SET trước restart | Thành công trong RAM | Thành công trong RAM | Thành công trong RAM |
| Có cơ chế tự lưu trạng thái? | Không | Có snapshot được yêu cầu/tự động theo cấu hình | Có log AOF |
| Restart **cùng container** sau lưu thành công | Key thường mất | Key thường còn | Key thường còn |
| Có chứng minh mất điện không mất dữ liệu? | Không | Không | Không |
| Có backup độc lập chưa? | Chưa | Chưa | Chưa |

## 13. Ứng dụng Java: persistence thay đổi cách xử lý sự cố, không thay API SET/GET

### 13.1. Java client không “bật durability” bằng một SET

Với Lettuce, Java có thể gửi SET/HSET/INCR tương tự ở mọi chế độ Redis:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisPersistenceObservationDemo {
    private RedisPersistenceObservationDemo() {}

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6389");
        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String reply = redis.set(
                    "lab:persistence:java:marker", "created-by-java");
            System.out.println("SET reply: " + reply);
            System.out.println("GET: " +
                    redis.get("lab:persistence:java:marker"));

            // Chỉ quan sát: không tự chuyển chế độ persistence từ ứng dụng.
            System.out.println(redis.info("persistence"));
        } finally {
            client.shutdown();
        }
    }
}
~~~

Đoạn mã giả định Redis RDB lab đang chạy ở port 6389 và client có quyền lệnh INFO. **SET trả OK không đồng nghĩa BGSAVE đã thành công**. Kết quả INFO phải được đọc/giải nghĩa theo version thực tế. Ví dụ chỉ dùng key riêng lab, không cần thay đổi cấu hình server.

### 13.2. Tách “đã ghi Redis” khỏi “đã bền vững” trong hợp đồng API

Ví dụ API nhận cập nhật giỏ hàng:

~~~text
POST /cart/items
    -> validate payload
    -> HSET Redis cart
    -> Redis trả OK
    -> HTTP 200
~~~

Nếu Redis chỉ là **cache của giỏ hàng có bản chính trong database**, HTTP 200 có thể dựa trên việc **database đã commit**, còn Redis HSET chỉ là tối ưu. Nếu Redis là **nguồn duy nhất của giỏ hàng**, việc trả HTTP 200 sau HSET phải được đánh giá cùng chính sách persistence, RPO, khả năng ghi thất bại và trải nghiệm người dùng sau failover.

Nên định nghĩa trạng thái:

- **Committed to authoritative source:** nguồn ghi chính xác đã xác nhận hoàn tất theo hợp đồng của nó.
- **Cached in Redis:** Redis đã phản hồi lệnh cập nhật cache.
- **Persisted/replicated as required:** đạt thêm mức xác nhận theo chính sách kỹ thuật nếu có.

Không đặt tên một trạng thái là **DURABLE_SUCCESS** nếu chỉ kiểm tra SET trả OK.

### 13.3. WAIT và WAITAOF: xác nhận bổ sung, không phải thuốc chữa mọi loại failover

Redis có **WAIT** để đợi các replica xác nhận đã nhận đến một mức ghi tương ứng theo giao thức; điều đó giúp biết thêm về replication progress, nhưng **không tự bảo đảm mỗi replica đã fsync log bền vững**.

Một số phiên bản Redis mới có **WAITAOF** để đợi các điều kiện xác nhận AOF fsync từ local/replica tương ứng, với các yêu cầu cấu hình và hạn chế lệnh cụ thể. Khi cân nhắc dùng, phải:

1. Kiểm tra **version và mức hỗ trợ** của Redis/managed provider.
2. Biết AOF có bật trên những node cần xác nhận hay không.
3. Hiểu phản hồi là **số xác nhận** và điều kiện timeout, không chỉ một boolean.
4. Tính toán chi phí latency khi cần đợi disk/replica.
5. Không coi WAIT/WAITAOF là **giao thức đồng thuận xuyên mọi failover** hoặc transaction chung với SQL.

Không tự thêm WAIT/WAITAOF sau mọi lệnh GET hay request latency thấp mà chưa có yêu cầu durability tương ứng.

### 13.4. Retry sau timeout vẫn cần idempotency

Ví dụ Java gửi **INCR bookings:count**, Redis tăng counter thành công nhưng reply bị mất. Nếu Java retry INCR, số đếm có thể tăng hai lần. **AOF always cũng không ngăn double processing**, vì nó chỉ liên quan ghi log, không nhận diện hai request thuộc cùng một tác vụ.

Một mẫu an toàn hơn:

~~~text
Client gửi requestId cố định
    -> Java validate + kiểm tra idempotency
    -> lệnh nguyên tử/Lua cập nhật trạng thái và marker cùng Redis slot
    -> lưu kết quả theo requestId
    -> trả kết quả hoặc cho phép truy vấn lại khi timeout
~~~

Nếu database khác Redis là nguồn sự thật hoặc có thanh toán bên ngoài, cần idempotency/outbox ở đúng hệ thống có thẩm quyền. Không dùng persistence như một sự thay thế cho unique constraint hoặc transactional outbox.

### 13.5. Khi ứng dụng dùng Redis Streams

Stream entry và metadata consumer group cũng thuộc dữ liệu Redis cần được bảo vệ theo cơ chế persistence được chọn. Nếu AOF/RDB không chứa những entry/ACK gần nhất và node cần phục hồi, consumer có thể:

- Không còn một entry vừa được XADD nhưng chưa bền.
- Nhìn thấy lại pending hoặc entry tưởng đã ACK trong trạng thái trước sự cố.
- Gặp sự không khớp giữa side effect đã commit tại database và trạng thái Redis.

Do đó, thiết kế **at-least-once handler/idempotent consumer**, outbox/inbox hoặc event store bền vững phù hợp hơn là giả định bật AOF sẽ tự cho exactly-once.

### 13.6. Cache-aside với Redis không persistence

~~~mermaid
flowchart TD
    A["Java GET product"] --> B["Redis GET cache"]
    B --> C{"Cache hit?"}
    C -- "Có" --> D["Trả kết quả cache"]
    C -- "Không / Redis restart" --> E["Đọc database nguồn"]
    E --> F["SET Redis TTL + jitter"]
    F --> G["Trả kết quả từ nguồn"]
~~~

Khi Redis mất dữ liệu, đường truy cập DB vẫn tạo được kết quả đúng nhưng có thể quá tải vì miss storm. Nên thêm single-flight theo key, giới hạn concurrency và exponential backoff/circuit breaker khi upstream yếu. TTL jitter giảm hiện tượng rất nhiều key hết hạn cùng lúc.

Không cần bật AOF cho mọi cache chỉ vì lo mất hit ratio; hãy đo chi phí warm-up so với chi phí persistence và mức độ sẵn sàng của source-of-truth.

## 14. Những lỗi persistence thường gặp và cách chẩn đoán

### 14.1. Phân loại sự cố theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra/khắc phục |
| --- | --- | --- |
| Redis restart và key mất | Không persistence, snapshot quá cũ, AOF chưa bật hoặc nạp sai endpoint | CONFIG GET save/appendonly, log load, backup và mốc ghi |
| **MISCONF** về RDB | Snapshot gần nhất lỗi và có chính sách chặn ghi | INFO persistence, disk, RAM, quyền file, log fork/BGSAVE |
| **rdb_last_bgsave_status:err** | BGSAVE thất bại | Kiểm tra dung lượng disk, permission, RAM/CoW, filesystem |
| **aof_last_write_status:err** | Lỗi ghi AOF | Kiểm tra volume, quota, log, filesystem và ảnh hưởng tới write availability |
| AOF/Redis không khởi động | Log bị truncated, manifest thiếu hoặc file không tương thích | Giữ bản gốc, kiểm tra đúng phiên bản và thử restore cô lập |
| Snapshot/AOF tăng dung lượng bất thường | Write rate cao, rewrite không chạy được/đang lỗi | Theo dõi aof_current_size, rewrite status, disk free |
| Latency p99 tăng khi BGSAVE | Fork/CoW, disk contention, workload ghi mạnh | Memory headroom, disk latency, INFO, benchmark |
| OOM khi rewrite/snapshot | RAM thiếu cho CoW, buffers và child process | Dự phòng RAM, giảm tải, tăng capacity, xem cấu hình |
| Restore thành công nhưng giá trị cũ | RDB cũ, AOF được nạp thay RDB, backup nhầm mốc | Kiểm tra file/thư mục, manifest, config và timestamp |
| Key có TTL biến mất sau restore | TTL đã hết khi restore hoặc key đã bị expire/evict | Đối chiếu thời gian/TTL và chính sách eviction |
| Ghi thành công nhưng failover mất cập nhật | Replica chưa nhận đủ ghi, replication bất đồng bộ | INFO replication, xác nhận ghi, RPO và đối soát |
| Disk/volume mất | Không có backup độc lập | Khôi phục backup từ nơi lưu khác; sửa chiến lược DR |
| Xóa nhầm key rồi AOF ghi nhận lệnh DEL | Persistence faithfully lưu thay đổi sai | Restore backup tại mốc trước lỗi, đối soát và sửa ứng dụng |
| Node mới chưa nạp đầy dataset | Startup/restore/replica sync chưa hoàn tất | Readiness, log loading, replica sync và kiểm tra key |
| Chỉ có file AOF base nhưng thiếu manifest/incremental | Backup multi-part không đủ bộ | Dùng bản backup nhất quán khác; không ghép tùy tiện |

### 14.2. Chẩn đoán theo bốn lớp

**Lớp cấu hình:** xác định Redis server version, thực tế **save/appendonly/appendfsync**, vị trí thư mục data, tên file và cách container/orchestrator giữ volume.

**Lớp thực thi:** nhìn **INFO persistence**, log BGSAVE/BGREWRITEAOF/AOF fsync, timeline giữa sự cố và lần lưu cuối.

**Lớp tài nguyên:** đo RAM/CoW, disk space, I/O wait, quota, filesystem error, output buffer và OOM kill.

**Lớp nghiệp vụ:** kiểm tra các request ID đã được xác nhận, event còn thiếu, số dư/đơn hàng ở hệ thống nguồn và khả năng replay an toàn. Một server nạp file thành công **không chứng minh nghiệp vụ đã nhất quán**.

### 14.3. Không bật lại ghi một cách mù quáng khi persistence hỏng

Khi Redis đang chặn ghi do lỗi RDB, có thể người vận hành nghĩ tới việc tắt **stop-writes-on-bgsave-error** để hệ thống hết lỗi. Điều này có thể che giấu một vấn đề nghiêm trọng:

~~~text
Disk đầy
    -> BGSAVE thất bại
    -> Redis chặn một số lệnh ghi để cảnh báo
    -> Tắt bảo vệ, ứng dụng tiếp tục ghi trong RAM
    -> Node crash, không có bản lưu mới
    -> Mất nhiều dữ liệu hơn dự kiến
~~~

Đúng hơn là **khắc phục nguyên nhân lưu bền thất bại**, đánh giá mức chấp nhận rủi ro nghiệp vụ trước khi cho phép tiếp tục ghi và kiểm tra thực tế backup/DR. Không đưa ra thay đổi vận hành có khả năng mất dữ liệu chỉ vì một dashboard đang báo đỏ.

### 14.4. Thay đổi cấu hình sau khi Redis đã có dữ liệu

Chuyển từ **RDB-only sang AOF** hoặc từ **AOF sang không persistence** không đơn thuần đổi một dòng config:

- Việc bật AOF trên instance đang có dataset có thể cần tạo trạng thái AOF ban đầu và công việc nền phù hợp.
- File hiện có và cấu hình được dùng khi **restart** quyết định Redis sẽ nạp nguồn nào.
- Container volume/permission và manifest thay đổi theo version; backup phải theo đúng phiên bản/cơ chế.
- Nếu một mode bị vô hiệu nhưng file cũ còn trên disk, cần quy trình quản trị tránh nạp dữ liệu cũ ngoài ý muốn.
- Trong Sentinel/Cluster, thay đổi trên một node không đủ chứng minh toàn bộ cụm đang có cùng chính sách.

Hãy lập **migration plan** gồm backup, test trên dữ liệu sao chép, giới hạn downtime, xác minh sau restart, monitor và rollback. **Không áp dụng thẳng lệnh CONFIG SET appendonly no trên primary production chỉ để tiết kiệm disk.**

## 15. Checklist lựa chọn và câu hỏi tự kiểm tra

### 15.1. Checklist triển khai

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Dữ liệu Redis có thể dựng lại từ nguồn khác không? | Xác định source-of-truth và chi phí rebuild |
| Redis đang giữ cache hay state nghiệp vụ duy nhất? | Sơ đồ luồng đọc/ghi và tính quan trọng của từng key |
| RPO chấp nhận bao nhiêu giây/phút? | Mục tiêu được chủ nghiệp vụ đồng ý và có test lỗi |
| RTO bao lâu? | Kết quả diễn tập khởi động/nạp dataset/cutover |
| Cần RDB hay AOF theo workload? | Decision matrix và số liệu write rate/size |
| Chọn appendfsync gì? | Benchmark latency p95/p99, I/O và RPO đo được |
| Có đủ RAM khi BGSAVE/BGREWRITEAOF? | Headroom fork/CoW trong workload ghi cao |
| File AOF có multi-part/manifest không? | Phiên bản Redis và quy trình backup nhất quán |
| Có monitoring khi lưu lỗi? | INFO persistence, alert cho RDB/AOF status và disk |
| Các file persistence đặt ở đâu? | Volume bền, disk quota và chính sách quyền truy cập |
| Backup có độc lập khỏi node không? | Storage khác và retention/versioning |
| Backup đã thử restore chưa? | Restore drill, kiểm tra mẫu key và dữ liệu nghiệp vụ |
| Primary và replica đang lưu bền thế nào? | Cấu hình/kiểm tra từng node, không chỉ primary |
| Đã thử failover mất ghi chưa? | Kịch bản replication lag và đối soát |
| Java client có xử lý timeout không chắc kết quả? | Idempotency key, operation log và retry policy |
| Có kế hoạch warm-up sau restore? | Giới hạn cache miss và DB concurrency |
| Có dữ liệu nhạy cảm trong AOF/RDB? | Backup encryption, ACL, TLS và retention |

### 15.2. Những nhận định sai cần tránh

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Redis trả OK thì dữ liệu chắc chắn nằm trên SSD.” | Phản hồi lệnh và fsync là hai mức xác nhận khác nhau. |
| “Không persistence thì Redis không thể tạo file RDB.” | Vẫn có thể có snapshot thủ công/file cũ khi được yêu cầu. |
| “RDB cứ đúng 60 giây sẽ luôn lưu một lần.” | Quy tắc save dựa thời gian và số thay đổi, có thể bị hoãn/lỗi. |
| “BGSAVE trả thành công nghĩa là file đã ghi xong.” | Phải đợi background save hoàn tất và kiểm tra trạng thái. |
| “RDB không tốn RAM vì chạy nền.” | Fork và CoW có thể làm RAM tăng. |
| “AOF everysec bảo đảm mất tối đa đúng một giây trong mọi lỗi.” | I/O/failover/hạ tầng có thể làm cửa sổ khác. |
| “AOF always tạo RPO 0 tuyệt đối trong Redis Cluster.” | Còn replication, failover, lỗi thiết bị và phạm vi xác nhận. |
| “AOF mãi lớn mà không thể rút gọn.” | Redis có BGREWRITEAOF, với chi phí I/O/CoW. |
| “AOF Redis 7 chỉ cần backup một file appendonly.aof.” | Multi-part AOF có base, incremental và manifest. |
| “AOF có RDB preamble nghĩa là bật RDB snapshot định kỳ.” | Base AOF và snapshot RDB độc lập có vòng đời khác nhau. |
| “Bật RDB + AOF là hai bản backup ngoài site.” | Hai loại file trên cùng volume vẫn có thể cùng mất. |
| “Replica thay thế backup.” | Replication có thể lan truyền xóa nhầm và mất ghi chưa đồng bộ. |
| “WAIT là fsync hoặc consensus.” | WAIT xác nhận replication progress theo điều kiện, không thay mọi bảo đảm durability. |
| “Key TTL biến mất sau restore nghĩa là file lỗi.” | Key có thể hết hạn theo thời gian thực. |
| “Khôi phục DBSIZE khớp thì mọi nghiệp vụ chính xác.” | Cần đối chiếu nội dung, request ID, event và TTL. |
| “Persistence sẽ chặn mọi request gửi trùng.” | Cần idempotency ở tầng nghiệp vụ. |

### 15.3. Câu hỏi tự kiểm tra

1. Vì sao SET trả OK không đủ kết luận dữ liệu đã được fsync?
2. Khác biệt giữa **RPO** và **RTO** là gì? Hãy cho ví dụ cụ thể.
3. Khi nào **không persistence** là lựa chọn có chủ đích chứ không phải sai cấu hình?
4. Cấu hình **save ""** và **appendonly no** có ý nghĩa gì? BGSAVE thủ công còn liên quan không?
5. Vì sao RDB thường có cửa sổ mất dữ liệu từ snapshot cuối đến lúc crash?
6. BGSAVE làm Redis phục vụ request đồng thời như thế nào, và CoW gây chi phí gì?
7. **appendfsync always**, **everysec** và **no** đánh đổi những gì?
8. Vì sao không thể hứa RPO ≤ 1 giây tuyệt đối chỉ vì bật **appendfsync everysec**?
9. **BGREWRITEAOF** giải quyết vấn đề gì và có thể gây ảnh hưởng gì đến latency?
10. Redis 7 multi-part AOF gồm những thành phần logic nào? Vì sao manifest quan trọng?
11. **aof-use-rdb-preamble yes** khác việc bật RDB save rules như thế nào?
12. Khi bật RDB và AOF, Redis thường ưu tiên nguồn nào khi startup và vì sao?
13. Nếu cả RDB và AOF cùng nằm trên volume mất hoàn toàn, liệu bật kết hợp có cứu được dữ liệu không?
14. Vì sao một replica bất đồng bộ không phải bản backup và không bảo đảm mọi ghi đã ACK đều còn sau failover?
15. Redis báo **MISCONF** do lưu RDB lỗi, hướng xử lý tốt hơn việc tắt chặn ghi là gì?
16. Kết quả **LASTSAVE** và **rdb_last_bgsave_status** khác gì một phản hồi BGSAVE mới được chấp nhận?
17. Vì sao Docker restart trong bài lab không chứng minh chống mất điện hoặc failover?
18. Khi restore RDB thành công nhưng một key có TTL 30 giây biến mất, nguyên nhân nào cần kiểm tra?
19. Java gọi INCR rồi timeout; persistence có ngăn việc retry tăng counter lần hai không?
20. Hãy đề xuất kịch bản diễn tập DR để kiểm tra RPO/RTO của một Redis Cluster nhiều primary.

### 15.4. Gợi ý trả lời

1. Redis có thể xác nhận thao tác khi dữ liệu vẫn trong RAM/page cache; fsync theo chính sách riêng.
2. RPO là độ mất dữ liệu cho phép; RTO là thời gian phục hồi cho phép.
3. Cache thuần có nguồn dựng lại và chấp nhận cold start.
4. Vô hiệu snapshot tự động và AOF; snapshot thủ công vẫn có thể được tạo.
5. Các ghi sau snapshot không nằm trong ảnh dữ liệu cũ.
6. Child process ghi file trong khi parent phục vụ; những trang sửa có thể bị copy theo CoW.
7. Tần suất ép lưu xuống disk đối lại với latency, I/O và cửa sổ mất dữ liệu.
8. Disk/OS chậm, failover và lỗi thiết bị không tuân theo giả định thời gian lý tưởng.
9. Tạo lại biểu diễn AOF gọn, nhưng cần fork/CoW và disk I/O.
10. Base, incremental và manifest tương thích; manifest chỉ ra tập file được nạp.
11. RDB preamble là phần base của AOF, không phải lịch snapshot RDB riêng.
12. Thường nạp AOF hợp lệ khi AOF bật, vì có thể chứa trạng thái mới hơn RDB.
13. Không; phải có backup độc lập.
14. Replica có thể chưa nhận ghi cuối và nhận cả thao tác xóa nhầm.
15. Kiểm tra disk, permission, RAM/fork, log và trạng thái backup; sửa nguyên nhân.
16. BGSAVE trả việc chấp nhận yêu cầu; các metric cần xác nhận background save đã hoàn tất.
17. Restart có trật tự khác mất nguồn/crash bất ngờ, và không mô phỏng replica promotion.
18. TTL hết thời gian, eviction/xóa trước đó hoặc nạp nhầm dataset.
19. Không; cần idempotency và đối soát.
20. Ghi request ID/timestamp, gây lỗi kiểm soát, khôi phục từ các nguồn được hỗ trợ trên từng shard, đối soát và đo độ trễ end-to-end.

### 15.5. Bài tập thiết kế

Thiết kế persistence cho ba dịch vụ cùng dùng Redis:

**Dịch vụ A — Cache sản phẩm:** PostgreSQL là nguồn dữ liệu chuẩn, Redis TTL 5 phút, 80.000 request/giây, cho phép mất toàn bộ cache.

**Dịch vụ B — Leaderboard:** Redis Sorted Set cập nhật 500 lần/giây, mất tối đa 5 phút điểm là chấp nhận được nếu có backup và replay log ứng dụng.

**Dịch vụ C — Stream công việc quan trọng:** Redis Streams nhận 20.000 sự kiện/giây, một số worker đang xử lý đơn hàng và ghi PostgreSQL, yêu cầu không double-charge và có RTO dưới 15 phút.

Với mỗi dịch vụ, hãy chọn **không persistence / RDB / AOF / kết hợp**, giải thích RPO/RTO, dự tính chi phí RAM/disk, cách backup/restore và điều kiện fallback khi Redis gặp sự cố. Đối với C, giải thích vì sao **AOF không thay thế idempotent handler, outbox và transactional state tại nguồn có thẩm quyền**.

**Kết luận:** Lựa chọn lưu bền Redis là một **quyết định về mức mất dữ liệu có thể chấp nhận và khả năng phục hồi**, không chỉ là việc bật một tùy chọn trong redis.conf. **Không persistence** phù hợp cache có thể dựng lại; **RDB** cho ảnh chụp định kỳ và điểm backup thuận tiện; **AOF** giảm cửa sổ mất dữ liệu theo chính sách fsync; **RDB + AOF** bổ sung lựa chọn phục hồi với chi phí vận hành cao hơn. Hãy xác nhận bằng **INFO persistence, thử restore, theo dõi disk/RAM, đo RPO/RTO và đối soát nghiệp vụ**, đồng thời tách rạch ròi persistence khỏi replication, backup và idempotency trong ứng dụng Java.
