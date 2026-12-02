# Độ bền dữ liệu khi tiến trình, hệ điều hành hoặc máy chủ gặp sự cố

## 1. Tại sao Redis trả OK nhưng dữ liệu vẫn có thể mất?

Redis là hệ thống dữ liệu khóa–giá trị chủ yếu thao tác trong bộ nhớ, với String, Hash, Set, Sorted Set, Streams và các cơ chế TTL, replication, clustering. Một ứng dụng Java có thể gọi:

~~~redis
SET order:42:status paid
# OK
~~~

Rồi Redis gặp sự cố sau vài mili giây. Khi dịch vụ khởi động lại hoặc failover sang một node khác, trạng thái `paid` **không chắc còn tồn tại**. Phản hồi `OK` chứng tỏ lệnh đã được xử lý thành công theo hợp đồng lệnh Redis; nó **không mặc nhiên** chứng minh rằng:

- Dữ liệu đã được ghi an toàn trên đĩa vật lý.
- Hệ điều hành đã flush dữ liệu từ page cache xuống thiết bị lưu trữ.
- Replica dự phòng đã nhận và lưu dữ liệu đó.
- Bản backup độc lập đã chứa bản ghi mới.
- Trong failover, node được chọn lên primary có state mới nhất.
- Ứng dụng có thể retry sau timeout mà không tạo side effect lặp.

Tính **bền vững** (*durability*) cần được hiểu gắn với **loại sự cố**, **cơ chế persistence**, **chính sách fsync**, **replication/failover**, **môi trường đĩa** và **nguồn dữ liệu có thẩm quyền**. Đây là chủ đề trực tiếp của bài học thuộc chương *Lưu trữ bền vững* trong module Redis.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt sự cố tiến trình Redis, sự cố hệ điều hành, mất điện, mất ổ đĩa và mất cả máy chủ.
2. Giải thích RDB snapshot, AOF append-only log, `appendfsync` và các mức rủi ro mất dữ liệu.
3. Hiểu vì sao replication/Redis Sentinel/Redis Cluster cải thiện sẵn sàng nhưng không tự bảo đảm mọi ghi đã được durable.
4. Phân biệt phản hồi ghi thành công với xác nhận sao chép `WAIT` và xác nhận AOF `WAITAOF` (khi phiên bản hỗ trợ).
5. Chẩn đoán các lỗi persistence, disk full, cấu hình container volume và cơ chế khởi động khôi phục.
6. Thiết kế backup/restore, thử nghiệm RPO/RTO, monitoring và runbook sự cố.
7. Tích hợp Java client đúng ngữ nghĩa timeout, retry, idempotency và phân loại dữ liệu cache/dữ liệu có thẩm quyền.

## 2. Khái niệm cốt lõi: durability, availability, consistency

Ba khái niệm liên quan nhưng không đồng nghĩa:

| Thuộc tính | Câu hỏi |
|---|---|
| **Durability** – độ bền dữ liệu | Sau sự cố, những thay đổi nào còn phục hồi được? |
| **Availability** – tính sẵn sàng | Hệ thống có tiếp tục nhận request/ghi trong thời gian lỗi không? |
| **Consistency** – tính nhất quán | Những node và client đang nhìn thấy phiên bản dữ liệu nào? |

Ví dụ một hệ Redis có primary và replica:

~~~text
Java client ---- SET x 42 ---> Primary A
                                  |
                                  +---- replication ---> Replica B
~~~

Nếu A trả `OK` trước khi B nhận được ghi, rồi A hỏng, B có thể trở thành primary nhưng chưa có `x=42`. Hệ thống **khôi phục khả năng phục vụ** bằng replica, song **mất một ghi đã được ứng dụng thấy thành công**.

### Sự cố phải được định nghĩa

Một lời hứa “dữ liệu không mất khi Redis crash” là chưa đủ rõ. “Crash” có thể là:

- Tiến trình Redis bị dừng đột ngột nhưng hệ điều hành vẫn hoạt động.
- Kernel panic hoặc server phải reboot.
- Máy mất điện, RAM và page cache mất.
- SSD/HDD hỏng vật lý hoặc filesystem bị lỗi.
- Container bị hủy và volume không còn.
- Cả node/availability zone không truy cập được.
- Primary mất kết nối, cluster/Sentinel failover sang replica chậm.

Mỗi trường hợp tác động lên những lớp trạng thái khác nhau và cần chiến lược khôi phục riêng.

## 3. Sơ đồ đường đi của một lệnh ghi

~~~mermaid
flowchart TD
    A["Java gửi lệnh ghi"] --> B["Redis xử lý trong RAM"]
    B --> C["Redis gửi phản hồi thành công"]
    B --> D["Persistence: RDB / AOF"]
    D --> E["Bộ đệm hệ điều hành"]
    E --> F["fsync / đồng bộ dữ liệu"]
    F --> G["Thiết bị lưu trữ"]
    B --> H["Replication bất đồng bộ"]
    H --> I["Replica nhận và áp dụng"]
    I --> J["Persistence độc lập trên replica"]
    G --> K["Khả năng khôi phục cục bộ"]
    J --> L["Khả năng khôi phục từ replica"]
~~~

Sơ đồ là mô hình khái niệm. Redis có các bước I/O, buffering và persistence tùy phiên bản/cấu hình; chúng **không** nhất thiết diễn ra theo cùng một thứ tự tuyến tính cho mọi lần ghi. Đặc biệt:

- `OK` **không nằm sau mọi mũi tên fsync/replication**.
- Một lần ghi đã vào page cache OS có thể chưa xuống thiết bị vật lý.
- Replica đã áp dụng ghi có thể vẫn chỉ giữ nó trong RAM.
- Đã fsync trên một máy không bảo đảm một máy khác được chọn khi failover cũng có ghi đó.

### Câu hỏi cần hỏi khi có sự cố

Thay vì chỉ hỏi “Redis đã trả OK chưa?”, hãy hỏi: **Lệnh đã đến đâu trên đường ghi? Nút nào còn tồn tại? Bản sao nào sẽ được phục hồi hoặc được chọn phục vụ?**

## 4. Bảng failure domain: tiến trình, OS, ổ đĩa và trung tâm dữ liệu

| Loại sự cố | Bộ nhớ Redis | OS page cache | Đĩa/volume | Rủi ro chính |
|---|---|---|---|---|
| Tiến trình Redis chết, OS còn chạy | Mất | Có thể còn | Thường còn nếu không có lỗi lưu trữ | Ghi chưa đi vào file hoặc đang buffer trong tiến trình |
| OS crash/reboot | Mất | Không bảo đảm còn | Chỉ tin dữ liệu đã được đồng bộ phù hợp | Dữ liệu chưa fsync có thể mất |
| Mất điện đột ngột | Mất | Mất | Tùy thiết bị, filesystem và flush | Ghi chưa bền, write cache, corruption |
| Mất ổ đĩa/volume | Mất nếu máy ngừng | Không dùng được | Không còn hoặc hỏng | Cần replica/backup độc lập |
| Mất node/zone | Node không còn phục vụ | Không liên quan | Có thể mất khả năng truy cập | Failover và bản sao ở failure domain khác |
| Failover sang replica chậm | Primary cũ có thể còn bản mới | Tùy tình huống | Không bảo đảm state mới trên replica | Mất các ghi cuối đã ACK |

Không thể lấy một dòng của bảng rồi suy ra cơ chế khác cũng tương đương: **sự cố tiến trình** và **sự cố mất điện** có mức bảo vệ khác nhau dù cùng gọi chung là “crash”.

## 5. Redis không bật persistence: đúng cho cache, rủi ro cho dữ liệu chính

Trong một số kiến trúc cache, Redis có thể chạy mà **không lưu RDB lẫn AOF**. Điều này có thể chấp nhận được nếu ứng dụng lấy lại toàn bộ dữ liệu từ SQL, object storage hoặc nguồn khác.

Khái niệm cấu hình:

~~~conf
# Không bật các quy tắc save RDB.
save ""

# Không bật AOF.
appendonly no
~~~

Đây là **ví dụ giải thích cấu hình**, không phải chỉ dẫn sửa Redis production. Với cả RDB và AOF đều tắt, khi Redis dừng đột ngột rồi khởi động lại:

- Dữ liệu trong RAM thường không có persistence để nạp lại.
- Redis có thể cần tái tạo cache thông qua cache-aside, warm-up hay preloading.
- Nếu ứng dụng dùng Redis làm **nguồn dữ liệu duy nhất**, mất dữ liệu là hậu quả có thể nghiêm trọng.

### Không phải mọi cache đều vô hại

Một cache chứa session, rate limiter, lock, dedup marker hoặc trạng thái idempotency có thể ảnh hưởng hành vi nghiệp vụ sau restart. Cần ghi rõ **nếu cache mất thì hệ thống làm gì**, dù dữ liệu có thể được tính là “không phải nguồn chính”.

## 6. RDB: ảnh chụp dữ liệu ở một thời điểm

RDB (*Redis Database snapshot*) ghi trạng thái bộ dữ liệu tại một điểm thời gian vào file snapshot, thường có tên `dump.rdb` tùy cấu hình.

Một mô hình:

~~~text
T0 -- ghi A -- ghi B -- [RDB snapshot S1] -- ghi C -- ghi D -- crash
                       ^
                       |
                 dữ liệu đến mốc S1
~~~

Nếu chỉ có RDB S1 để khôi phục, các ghi `C` và `D` sau thời điểm chụp có thể mất, dù ứng dụng đã nhận `OK`.

### BGSAVE và SAVE

~~~redis
BGSAVE
~~~

Yêu cầu Redis tạo snapshot nền (thường thông qua child process/fork trên nền tảng phù hợp), cho phép phục vụ nhiều lệnh trong khi tiến hành snapshot. Snapshot phản ánh trạng thái ở thời điểm logic liên quan đến lúc bắt đầu quá trình, không phải mọi thay đổi xảy ra trong suốt thời gian ghi file.

~~~redis
SAVE
~~~

Lệnh `SAVE` tạo snapshot đồng bộ và có thể **chặn server** trong thời gian thực hiện; thông thường không dùng nó trong luồng request production. Redis còn hỗ trợ quy tắc tự động chụp qua `save` trong cấu hình.

### RDB tốt cho điều gì?

- Khởi động phục hồi từ một snapshot gọn.
- Tạo điểm sao lưu theo kỳ.
- Hỗ trợ backup/copy snapshot theo quy trình an toàn.
- Giảm overhead ghi liên tục so với một số chiến lược AOF.

**Nhược điểm chủ đạo:** khi crash, RDB có nguy cơ mất mọi thay đổi từ snapshot khôi phục cuối tới thời điểm sự cố.

## 7. Lập lịch RDB và khoảng mất dữ liệu

Một cấu hình có thể mô tả điều kiện tạo snapshot:

~~~conf
save 900 1
save 300 10
save 60 10000
~~~

Đây là **ví dụ các quy tắc**: nếu có đủ thay đổi trong một số giây tương ứng, Redis có thể bắt đầu một lần lưu RDB. Không suy những dòng này là mặc định ở **mọi bản Redis** hoặc mọi dịch vụ managed.

### Snapshot interval không phải bảo đảm RPO cứng

Nếu chọn snapshot theo phút, điều đó không có nghĩa tối đa chỉ mất đúng 60 giây dữ liệu:

- Một lần BGSAVE có thể mất nhiều thời gian.
- Snapshot có thể không bắt đầu do điều kiện số lượng thay đổi.
- Tác vụ BGSAVE có thể thất bại vì disk full, fork, filesystem hoặc thiếu RAM.
- Phần mềm/OS/ổ đĩa có thể xảy ra lỗi trong quá trình ghi.
- Snapshot gần nhất có thể không sẵn có trong failure domain còn sống.

Vì vậy, RPO thực tế phải được đo và kiểm chứng trên **sự cố mô phỏng**, không đơn giản suy từ một dòng cấu hình `save`.

## 8. BGSAVE, fork và Copy-on-Write

Trong nhiều hệ điều hành kiểu Unix, Redis dùng `fork` để tạo tiến trình con phục vụ snapshot. Ban đầu bộ nhớ cha/con có thể chia sẻ các page theo cơ chế **Copy-on-Write (CoW)**. Khi parent tiếp tục sửa dữ liệu, các page liên quan có thể được copy để snapshot child thấy trạng thái nhất quán.

~~~text
Redis parent (tiếp tục xử lý request)
      |
      +-- fork --> RDB child (đọc snapshot logic)
      |
      +-- ghi dữ liệu mới --> CoW tạo thêm page khi cần
~~~

Hệ quả:

- Snapshot lớn có thể tiêu tốn I/O đĩa và thời gian.
- Nhiều write trong lúc BGSAVE có thể làm **tăng RAM CoW**.
- Nếu container/host thiếu memory headroom, fork/BGSAVE có thể thất bại hoặc gây OOM.
- Snapshot thành công không có nghĩa dữ liệu ghi sau snapshot cũng đã bền.

### Theo dõi trạng thái RDB

~~~redis
INFO persistence
LASTSAVE
~~~

Các trường quan trọng trong `INFO persistence` trên phiên bản phù hợp có thể gồm `rdb_bgsave_in_progress`, `rdb_last_bgsave_status`, `rdb_last_save_time`, `rdb_last_cow_size` và các số đo liên quan. `LASTSAVE` cho biết thời điểm Redis lưu RDB thành công gần nhất, **không** thể được coi một mình là bằng chứng toàn bộ write mới đã durable.

## 9. AOF: append-only file ghi lại những thay đổi

AOF (*Append Only File*) lưu một chuỗi thao tác ghi có thể phát lại để dựng lại dataset. Thay vì thỉnh thoảng chụp ảnh toàn bộ trạng thái, Redis có thể ghi các thay đổi dạng log.

~~~text
SET user:42:name "An"
HSET user:42:profile city Hue
INCR counter:views
EXPIRE user:42:name 3600
...
~~~

Đây là ví dụ ngữ nghĩa các lệnh được phát lại, **không** phải trích dẫn byte định dạng nội bộ của một file AOF cụ thể.

Kích hoạt AOF bằng cấu hình khái niệm:

~~~conf
appendonly yes
appendfsync everysec
~~~

AOF có khả năng giảm khoảng mất dữ liệu so với RDB định kỳ, nhưng vẫn phụ thuộc **chính sách fsync, OS, ổ đĩa, sự cố và recovery**.

### AOF không phải business audit log

Một file AOF là cơ chế phục hồi **trạng thái Redis**, không phải nhật ký giao dịch nghiệp vụ có schema, quyền truy cập, kiểm toán theo người dùng và giữ lịch sử lâu dài. AOF có thể rewrite/rút gọn để tái tạo cùng state cuối, nên đừng trích AOF để kết luận mọi sự kiện business đã xảy ra đúng một lần.

## 10. Ba chế độ appendfsync: always, everysec, no

Một phần quan trọng trong độ bền AOF:

| Cấu hình | Ý nghĩa thực hành | Rủi ro/đánh đổi |
|---|---|---|
| `appendfsync always` | Yêu cầu đồng bộ AOF sau mỗi lần ghi theo cơ chế Redis | Thường tăng latency và I/O; không cam kết chống mọi sự cố phần cứng |
| `appendfsync everysec` | Redis thường yêu cầu fsync theo nhịp khoảng mỗi giây | Có thể mất phần ghi mới nhất, và trễ fsync có thể kéo dài dưới áp lực I/O |
| `appendfsync no` | Giao việc đồng bộ file cho hệ điều hành theo chính sách của nó | RPO kém kiểm soát hơn, có thể mất nhiều hơn |

**Quan trọng:** `everysec` không phải hợp đồng “tối đa mất đúng 1 giây trong mọi tình huống”. Nếu ổ đĩa hoặc I/O bận, fsync bị trễ, sự cố xảy ra vào thời điểm không thuận lợi, khoảng dữ liệu chưa an toàn có thể lớn hơn con số tròn một giây.

### appendfsync always có bảo đảm tuyệt đối?

Không. Redis và OS yêu cầu đồng bộ xuống hệ thống file theo cơ chế phù hợp, nhưng độ bền cuối cùng còn phụ thuộc:

- Thiết bị có thực thi đúng flush/fsync hay không.
- RAID/controller write cache và nguồn điện bảo vệ cache.
- Lỗi thiết bị, firmware, filesystem và corruption.
- Khả năng truy cập volume sau khi máy hoặc zone hỏng.
- Hành vi ứng dụng khi failover sang replica không có ghi mới nhất.

`always` thường chọn khi chấp nhận thêm chi phí latency/I/O để tăng mức bảo vệ cục bộ; vẫn cần backup và replication có thiết kế.

## 11. Process crash khác OS crash vì bộ đệm nằm ở nhiều lớp

Hãy tách ba lớp:

~~~text
Lớp 1: Redis process RAM / AOF buffer
Lớp 2: kernel page cache / filesystem buffers
Lớp 3: storage device và cơ chế durable flush
~~~

Khi **chỉ Redis process crash**, dữ liệu đã đi vào kernel page cache có thể vẫn ở đó vì hệ điều hành còn sống. Nhưng data chưa kịp được Redis ghi ra file, hoặc file có phần đuôi chưa hoàn chỉnh, vẫn có thể mất/hỏng.

Khi **OS crash hoặc mất điện**, page cache thường không còn, nên độ bền phụ thuộc trạng thái đã đồng bộ xuống storage an toàn và chất lượng hạ tầng.

### Không suy từ một thử nghiệm nhẹ

Nếu bạn `kill -9` Redis trong lab với `appendfsync everysec` rồi restart và thấy mọi write còn nguyên, đó **không chứng minh** cấu hình chống mất điện hoặc kernel panic tuyệt đối. Process chết mà OS còn hoạt động thường nhẹ hơn failure domain “mất máy”.

## 12. AOF và RDB cùng bật: khởi động dùng nguồn nào?

Redis có thể đồng thời cấu hình RDB và AOF:

~~~conf
appendonly yes
appendfsync everysec
save 300 10
~~~

Khi cả hai nguồn persistence hợp lệ đều tồn tại và AOF được bật, Redis thông thường ưu tiên **tải AOF** khi khởi động vì AOF có thể chứa nhiều thay đổi mới hơn snapshot RDB.

Không kết luận “có file RDB mới” nghĩa là Redis chắc chắn dùng file đó để khởi động. Cần kiểm tra:

- Trạng thái `appendonly`/`save`.
- Thư mục persistence và các tệp hợp lệ.
- Log startup và trạng thái nạp dữ liệu.
- Phiên bản Redis và cấu trúc AOF theo phiên bản.

Không xóa AOF để ép Redis dùng RDB khi chưa có **backup, kế hoạch restore và hiểu hệ quả dữ liệu**.

## 13. Redis 7 và multi-part AOF

Từ Redis 7, AOF có thể sử dụng mô hình **nhiều file** (*multi-part AOF*):

- **Base file**: dữ liệu nền, có thể ở định dạng AOF hoặc RDB tùy cấu hình rewrite.
- **Incremental AOF**: những thay đổi ghi thêm sau mốc base.
- **Manifest**: metadata mô tả các file AOF đang cấu thành một bộ hợp lệ.

~~~text
appendonlydir/
    manifest
    base snapshot/log
    incremental append-only segments
~~~

Tên thực tế phụ thuộc tên AOF, version và cấu hình. Đây là mô hình **khái niệm**, không phải nội dung thư mục chính xác để sao chép theo ví dụ.

### Vì sao manifest quan trọng?

Một bộ AOF phục hồi không còn nhất thiết là **một file `appendonly.aof` đơn lẻ**. Nếu sao lưu thủ công chỉ một segment hoặc chỉ base mà không có các incremental file/manifest cần thiết, dữ liệu backup có thể thiếu thay đổi hoặc không khôi phục được.

Vì vậy, công cụ backup phải hiểu cách Redis phiên bản mục tiêu quản lý persistence, dùng snapshot/backup nhất quán và kiểm tra restore. Không copy tùy tiện các file đang được thay đổi trong quá trình rewrite.

## 14. BGREWRITEAOF: giảm kích thước log, không làm mất lịch sử state cần thiết

AOF có thể tăng dài theo thời gian. Ví dụ:

~~~redis
SET counter 1
SET counter 2
SET counter 3
~~~

Khi khôi phục state cuối, có thể chỉ cần đại diện logic của `counter=3` thay vì lặp tất cả thay đổi trung gian. `BGREWRITEAOF` yêu cầu Redis tổ chức lại AOF theo trạng thái hiện tại, đồng thời tiếp nhận những ghi mới qua cơ chế phù hợp của phiên bản.

~~~redis
BGREWRITEAOF
~~~

Không xem rewrite là cách cung cấp **transaction audit trail** hoặc công cụ phân tích event gốc. Rewrite giữ khả năng phục hồi dataset theo cơ chế Redis, không hứa giữ từng command lịch sử.

### Các rủi ro trong lúc rewrite

- Cần I/O và CPU để tạo base file mới.
- Có thể tăng CoW memory do child/fork.
- Đòi hỏi dung lượng đĩa bổ sung trong một khoảng thời gian.
- Disk full hoặc lỗi write/fsync có thể khiến rewrite thất bại.
- Cấu hình như `no-appendfsync-on-rewrite` tác động đánh đổi hiệu năng và durability khi rewrite diễn ra; không bật tùy tiện.

Trong cơ chế Redis đúng và storage hoạt động bình thường, rewrite được thiết kế tránh việc chuyển sang bộ file mới không hợp lệ. Nhưng điều này **không thay thế backup** hoặc bảo đảm chống corruption mọi tầng.

## 15. RDB snapshot, AOF và backup độc lập khác nhau

| Cơ chế | Dữ liệu được bảo vệ | Thường phục hồi khi | Giới hạn |
|---|---|---|---|
| RDB hiện hành | Dataset tại mốc snapshot | Redis restart và file còn tốt | Có thể mất thay đổi sau snapshot |
| AOF hiện hành | Những thay đổi đã được ghi và còn có thể phát lại | Redis restart từ log hợp lệ | Phụ thuộc fsync, file integrity, disk |
| Replica | Bản sao tương đối mới của dataset | Primary lỗi, replica còn sống | Replication async, có thể thiếu ghi cuối |
| Backup độc lập | Một mốc dữ liệu được sao lưu ra failure domain khác | Disk hỏng, xóa nhầm, disaster recovery | Có RPO theo lịch backup; phải thử restore |
| Nguồn dữ liệu nghiệp vụ khác | Đơn hàng/ledger có transaction riêng | Cần tái dựng Redis cache hoặc đối soát | Cần logic khôi phục và đảm bảo consistency |

Một replica **không phải backup bất biến**. Nếu ứng dụng xóa nhầm một key và xóa đó được replication, replica cũng có thể mất key. Nếu ransomware hoặc thao tác vận hành xóa tất cả volume cùng vùng, replication trong vùng đó cũng không bảo đảm phục hồi.

## 16. Độ bền và tính sẵn sàng không thể thay cho nhau

~~~mermaid
flowchart LR
    A["Client: write OK"] --> B["Primary Redis"]
    B -->|"Async replication"| C["Replica Redis"]
    B --> D["AOF/RDB trên đĩa primary"]
    C --> E["AOF/RDB trên đĩa replica"]
    B -->|"Primary mất"| F["Failover"]
    C --> F
    F --> G["Replica được promote"]
    G --> H{"Replica đã có ghi mới?"}
    H -->|"Có"| I["Ghi có thể còn"]
    H -->|"Chưa"| J["Ghi đã ACK có thể mất"]
~~~

Redis Sentinel và Redis Cluster giúp phát hiện node lỗi và tổ chức failover theo mô hình của từng hệ thống. Chúng **không tự biến replication bất đồng bộ thành một giao thức commit đồng bộ không mất dữ liệu**.

Một primary có AOF `appendfsync always` vẫn có thể có một ghi mới **đã durable tại ổ đĩa của nó** nhưng **không tồn tại trên replica được promote**, nếu replication chưa bắt kịp và primary cũ tạm thời không truy cập được. Kết quả nhìn thấy sau failover có thể **thiếu ghi đó**, dù file cũ sau này được tìm lại.

## 17. RPO và RTO: hai mục tiêu phải được viết thành số

**RPO (Recovery Point Objective)**: mức mất dữ liệu theo thời gian hoặc phiên bản có thể chấp nhận trong sự cố.

**RTO (Recovery Time Objective)**: thời gian hệ thống cần để khôi phục dịch vụ sau sự cố.

Ví dụ yêu cầu:

~~~text
Cache catalog:
  RPO: có thể làm mới từ nguồn chính
  RTO: vài phút

Số dư ví:
  RPO: không chấp nhận mất ghi đã commit theo hợp đồng ledger
  RTO: theo cam kết nghiệp vụ
~~~

RPO “0” là yêu cầu rất mạnh và **không thể được khẳng định chỉ nhờ bật RDB/AOF/replica**. Với nghiệp vụ tiền/tồn kho có thẩm quyền, cần nguồn transaction và thiết kế durability/consensus phù hợp.

### RPO đo được khác RPO mong muốn

Một đội có thể cấu hình `appendfsync everysec` vì mong mất ít dữ liệu, nhưng RPO đo thực tế sau failover phải dựa vào:

- Độ trễ replication ở thời điểm crash.
- Ghi chưa fsync.
- Bản sao được chọn phục hồi.
- Tình trạng volume/backup.
- Khả năng đối soát và tái phát các sự kiện.

Đo RPO trên *failure injection* phù hợp thay vì chỉ đọc tên config.

## 18. WAIT: xác nhận replication không phải xác nhận fsync

Redis có lệnh:

~~~text
WAIT numreplicas timeout
~~~

Ví dụ trên một connection đã thực hiện write:

~~~redis
SET lab:durable:wait-demo 123
WAIT 1 1000
~~~

`WAIT 1 1000` yêu cầu đợi tối đa 1.000 ms để **ít nhất một replica** xác nhận đã xử lý offset replication phù hợp với những write trước đó trên connection, rồi trả số replica đã xác nhận tại thời điểm kết thúc đợi.

### Điều WAIT không bảo đảm

- Replica xác nhận có thể **chưa fsync** dữ liệu xuống đĩa.
- Replica có thể gặp sự cố ngay sau ACK.
- Cơ chế failover không nhất thiết chọn replica bạn dự tính.
- `WAIT` trả ít hơn mục tiêu sau timeout; **client phải kiểm tra kết quả**.
- `WAIT` không biến Redis thành consensus store hay transaction bền vững giữa các hệ thống.

**Quan trọng:** sử dụng `WAIT` trên **cùng logical connection** sau thao tác ghi cần xác nhận. Trộn ngẫu nhiên các connection trong pool có thể khiến việc chờ offset không phản ánh những write mà ứng dụng tưởng rằng vừa gửi.

## 19. WAITAOF: đợi xác nhận ghi AOF khi phiên bản hỗ trợ

Redis **7.2+** có lệnh `WAITAOF` ở những triển khai tương thích, để đợi các write trước đó trên connection được **fsync vào AOF** ở local và/hoặc số replica mong muốn.

Cú pháp:

~~~text
WAITAOF numlocal numreplicas timeout
~~~

Trong đó:

- `numlocal`: yêu cầu mức xác nhận AOF local theo giao diện lệnh; thường chọn `0` hoặc `1`.
- `numreplicas`: số replica mong muốn xác nhận ghi AOF.
- `timeout`: thời gian đợi theo mili giây; giá trị và hành vi timeout cần tuân theo hợp đồng phiên bản.

Ví dụ khái niệm trên Redis 7.2+ có AOF phù hợp:

~~~redis
SET lab:durable:await-demo 456
WAITAOF 1 0 1000
~~~

Nếu server hỗ trợ và persistence được cấu hình phù hợp, `WAITAOF 1 0 1000` đợi xác nhận local AOF theo cơ chế lệnh. Kết quả bao gồm thông tin số local/replica đã đáp ứng; ứng dụng phải **kiểm tra phản hồi thực**, không giả định gọi lệnh là chắc chắn đạt mục tiêu.

### WAITAOF cũng không phải bảo đảm tuyệt đối

Ngay cả khi fsync được ACK:

- Thiết bị lưu trữ có thể lỗi, corruption hoặc mất hoàn toàn.
- Failover có thể chọn node không chứa bản ghi mới nhất.
- Các thao tác không được chấp nhận trong mọi ngữ cảnh như transaction/script hoặc một số topology.
- Không có bảo đảm transaction với SQL/payment/API bên ngoài.

`WAITAOF` cải thiện khả năng chờ xác nhận persistence ở những phiên bản hỗ trợ, **không tự thay thế backup, replica, nguồn dữ liệu có thẩm quyền và DR testing**.

## 20. WAIT và WAITAOF khác nhau ở tầng xác nhận

| Câu hỏi | `WAIT` | `WAITAOF` |
|---|---|---|
| Có đợi replica ghi nhận replication offset? | Có | Có thể xét replica AOF fsync |
| Có xác nhận AOF fsync? | **Không** | **Có theo hợp đồng lệnh và các node được xác nhận** |
| Có yêu cầu bật tính năng AOF thích hợp? | Không phải điều kiện cốt lõi | Có |
| Có phù hợp mọi Redis version? | Có trên các version hỗ trợ WAIT | Cần Redis 7.2+ và sản phẩm hỗ trợ |
| Có bảo đảm mọi primary/replica khi failover luôn giữ ghi? | **Không** | **Không** |
| Có thay thế distributed transaction? | **Không** | **Không** |

Một cách hiểu lớp xác nhận:

~~~text
Redis write OK
  |
  +-- WAIT: các replica ACK replication offset?
  |
  +-- WAITAOF: các local/replica cần thiết ACK AOF fsync?
  |
  +-- BACKUP: một bản sao độc lập có thể restore?
  |
  +-- BUSINESS COMMIT: trạng thái nghiệp vụ đã được ghi ở nơi có thẩm quyền?
~~~

Những câu hỏi này **bổ sung nhau**; không có một lệnh đơn lẻ tự đáp ứng mọi tầng.

## 21. min-replicas-to-write và min-replicas-max-lag

Redis có các cấu hình để primary từ chối write khi không có đủ replica được coi là đáp ứng điều kiện kết nối/độ trễ:

~~~conf
min-replicas-to-write 1
min-replicas-max-lag 10
~~~

Đây là **mẫu minh họa**, không phải chỉ dẫn cấu hình production. Ý tưởng là hạn chế thời gian primary tiếp nhận write khi replication không đáp ứng một số điều kiện.

### Giới hạn của cấu hình

- Replica được đánh giá theo điều kiện và khoảng lag, không chứng minh nó đã **fsync từng write cụ thể**.
- Trong lúc bất đồng bộ, một write vẫn có thể được ACK trước khi replica có bản đó.
- Điều kiện không biến hệ thống thành ghi synchronous consensus.
- Cấu hình quá chặt có thể gây từ chối write ngay cả khi primary vẫn khỏe, làm giảm availability.

Nếu sử dụng, phải cân bằng mục tiêu **giảm cửa sổ mất dữ liệu** với khả năng ghi khi network partition, replica tạm chậm và quá trình failover.

## 22. TTL và persistence: không phục hồi key đã hết hạn như một value còn hiệu lực

Redis lưu thông tin expiration theo thời hạn, không chỉ giữ một bộ đếm thời gian giảm dần trong RAM. Ví dụ:

~~~redis
SET lab:persist:session active EX 60
~~~

Nếu Redis dừng, sau đó khởi động lại **sau deadline**, không nên kỳ vọng key sẽ sống thêm 60 giây từ lúc restart. Trên quá trình load/access, Redis xử lý expiry theo ngữ nghĩa thời gian của key.

### Điều cần kiểm tra

- Đồng hồ hệ thống của host có được đồng bộ?
- Deadline tuyệt đối có còn hợp lý khi backup/restore sang máy khác?
- Ứng dụng có vô tình kéo dài session bằng cách tái tạo key thiếu không?
- Có phụ thuộc expired Pub/Sub notifications như một job đáng tin hay không?

**Đừng giả định sự kiện expired đã xảy ra trong downtime sẽ được replay** khi Redis trở lại. Persistence bảo vệ trạng thái, không biến Pub/Sub thành event log bền vững.

## 23. Disk full và lỗi I/O: có thể xảy ra trước cả khi máy crash

Persistence có thể gặp lỗi **khi Redis vẫn đang chạy**:

- Ổ đĩa hết chỗ cho RDB snapshot mới.
- Thư mục AOF không thể tạo incremental file hoặc rewrite base.
- Filesystem chuyển sang chế độ chỉ đọc.
- Permission của Redis process không cho ghi/rename file.
- Thiết bị trả lỗi I/O hoặc fsync.
- Volume bị unmount hoặc không truy cập được.
- Inode/file descriptor hay quota storage hết giới hạn.

Trong trường hợp này, lệnh ghi có thể bị từ chối, persistence bị lỗi hoặc tình trạng không an toàn kéo dài tùy **chế độ persistence, Redis version và chính sách bảo vệ lỗi**.

### Không xử lý bằng cách xóa file AOF đang hoạt động

Xóa/truncate AOF để giải phóng disk mà không hiểu trạng thái Redis có thể phá hủy khả năng phục hồi. Khi volume đầy:

1. Xác minh mức sử dụng và lỗi I/O.
2. Kiểm tra `INFO persistence` và server logs.
3. Xem xét khả năng mở rộng volume hoặc dọn những file **được xác định an toàn**, không xóa bộ manifest/segments đang sử dụng.
4. Cô lập workload ghi khi cần.
5. Backup trạng thái hiện có nếu còn đọc được.
6. Thực hiện quy trình recovery có kiểm soát, thử restore trước khi thay đổi dữ liệu gốc.

Một hệ thống vận hành tốt phải có **cảnh báo disk headroom trước lúc full**, thay vì đợi `MISCONF` hoặc lỗi ghi mới bắt đầu xử lý.

## 24. stop-writes-on-bgsave-error: vì sao Redis có thể từ chối ghi

Redis có tùy chọn:

~~~conf
stop-writes-on-bgsave-error yes
~~~

Khi các điều kiện áp dụng được thỏa và background RDB save đã thất bại, Redis có thể từ chối những lệnh ghi để **tránh tiếp tục nhận thay đổi trong khi cơ chế persistence mong muốn đang hỏng**.

Ví dụ client có thể thấy thông báo lỗi `MISCONF` gắn với RDB snapshot failure, tùy phiên bản và cấu hình. Đây là **tín hiệu sự cố vận hành**, không phải lỗi dữ liệu business thông thường.

### Vì sao không nên tắt cờ ngay để “chữa nhanh”

~~~conf
stop-writes-on-bgsave-error no
~~~

Tắt bảo vệ có thể giúp Redis tiếp tục nhận write trong một số tình huống, nhưng dữ liệu mới vẫn có nguy cơ không được snapshot như mong đợi. Đây là **quyết định về độ bền và mức chấp nhận rủi ro**, không phải thao tác mặc định dành cho ứng dụng Java.

Quy trình đúng:

- Xem nguyên nhân `rdb_last_bgsave_status` và log.
- Kiểm tra disk, permissions, fork/CoW memory, cgroup/container constraints.
- Ưu tiên sửa nguyên nhân rồi xác nhận BGSAVE thành công.
- Chỉ thay đổi chính sách từ chối ghi khi có quyền, phương án dự phòng và hiểu RPO.

Một deployment chỉ dùng AOF hoặc managed service có cơ chế khác cần được đánh giá **theo cấu hình thực tế**, không suy từ một lệnh lỗi của môi trường khác.

## 25. Quá trình Redis khởi động khôi phục phải được quan sát

Khi Redis khởi động, tùy cấu hình nó có thể:

1. Khởi tạo dịch vụ và đọc cấu hình.
2. Xác định file persistence hợp lệ được chọn, AOF hoặc RDB.
3. Nạp dữ liệu vào bộ nhớ, xử lý expiration theo ngữ nghĩa.
4. Kiểm tra/khôi phục metadata liên quan, tùy version và kiểu dữ liệu.
5. Trở thành node có thể phục vụ, hoặc tham gia replication/Cluster theo topology.

Không đồng nghĩa “process running” với “data recovery completed”. Trong một số triển khai, Redis có thể chưa sẵn sàng xử lý lệnh thông thường trong giai đoạn loading.

### Bộ ba cần kiểm tra sau restart

**1. Tình trạng tiến trình:** Redis đã chạy ổn định chưa, port và auth hoạt động chưa?

**2. Tình trạng dữ liệu:** Redis nạp loại persistence nào, có lỗi loader hoặc recovery không, một số key kiểm chứng có tồn tại?

**3. Tình trạng vai trò:** node đang là primary/replica, topology có ổn định, client có gửi đúng node không?

~~~redis
PING
INFO persistence
INFO replication
ROLE
~~~

Trong Redis Cluster, kiểm tra thêm topology/slot với các lệnh thích hợp được cấp quyền. Đừng tự kết luận dữ liệu “mất khỏi Redis” chỉ vì một ứng dụng đang gửi GET tới **replica lagging**, database index khác hoặc node sai.

## 26. AOF bị cắt cụt và dữ liệu chưa đồng bộ

Nếu Redis hoặc máy crash trong lúc ghi AOF, phần cuối của file có thể chứa một command chưa hoàn chỉnh. Redis có cơ chế nhận biết và xử lý một số trường hợp truncated tail khi load.

Tùy version, có cấu hình như:

~~~conf
aof-load-truncated yes
~~~

để cho phép Redis xử lý một số tình huống AOF bị cắt ở cuối theo chính sách được đặt. Điều này **không** là phép màu khôi phục toàn bộ write đã mất và cũng không bảo đảm xử lý mọi loại corruption.

### Truncated tail khác corruption ở giữa file

- **Đuôi chưa hoàn chỉnh**: có thể phát hiện và bỏ phần cuối không đủ dữ liệu.
- **Corruption ở giữa**: có thể không dựng lại được state đúng; cần công cụ/backup/quy trình hỗ trợ.
- **Thiếu một incremental file hoặc manifest sai** trong multi-part AOF: có thể làm bộ AOF không còn đủ điều kiện khôi phục.

Redis có công cụ như `redis-check-aof` và `redis-check-rdb`, nhưng **không chạy chế độ sửa trực tiếp trên file gốc khi chưa sao lưu**. Việc cắt file log để nạp được Redis có thể làm mất thêm những thao tác cuối; cần lưu bằng chứng và đánh giá ảnh hưởng nghiệp vụ trước khi quyết định repair.

## 27. RDB corruption và snapshot có tồn tại nhưng không dùng được

Một file `dump.rdb` có mặt trên ổ đĩa chưa đủ chứng minh có thể restore:

- Snapshot có thể chưa được hoàn tất đúng cách.
- File copy ra backup có thể bị cắt/thiếu.
- Storage có thể có bit rot hoặc corruption.
- Version Redis/kiểu dữ liệu/module liên quan không tương thích với môi trường restore.
- Encryption/permissions/ownership của volume có thể khiến Redis không đọc được file.

### Quy trình bảo đảm khả năng restore

1. Tạo snapshot/backup bằng quy trình được hỗ trợ.
2. Sao lưu metadata: Redis version, cấu hình, module/tính năng, topology.
3. Kiểm tra checksum/size và bảo quản file theo chính sách.
4. Khôi phục vào **môi trường cách ly**, không ghi đè production.
5. Đọc một tập key kiểm chứng gồm String, Hash, Streams, TTL và dữ liệu nghiệp vụ quan trọng.
6. Đo thời gian restore và thống kê những ghi không có trong bản khôi phục.

Một cơ chế backup không được **thử restore định kỳ** vẫn có nguy cơ chỉ tồn tại trên giấy.

## 28. Container và Kubernetes: Redis process còn hay mất không quyết định volume

Trong Docker/Kubernetes, phải phân biệt:

~~~text
Container filesystem layer  !=  persistent volume
Redis process RAM            !=  durable host disk
Pod restart                  !=  persistent data restored
~~~

Nếu Redis ghi `dump.rdb` hoặc AOF vào lớp filesystem của container không được mount bền vững, việc **recreate container** có thể khiến file biến mất, dù Redis đã `fsync` thành công trong vòng đời container trước.

### Các câu hỏi thiết kế tối thiểu

- Đường dẫn `dir` của Redis trỏ tới đâu?
- RDB/AOF và multi-part AOF directory có nằm trên PersistentVolume thực không?
- Volume có tồn tại sau pod reschedule hoặc node hỏng?
- StorageClass và reclaim policy là gì?
- Có đủ IOPS, throughput, latency ổn định cho `appendfsync`?
- Có giới hạn dung lượng, quota/inode, snapshot capability và backup ra nơi khác?
- Có quyền ghi/đọc của UID/GID Redis và chính sách bảo mật container?

Nếu volume loại `emptyDir` hoặc ephemeral phù hợp cache, hãy ghi rõ đây **không phải bảo đảm độ bền qua mọi loại sự cố node/pod**.

### StatefulSet không tự là backup

StatefulSet thường hỗ trợ identity ổn định và volume riêng cho pod, nhưng không thay thế **replication, backup ngoài cluster, snapshot consistency và restore drill**. Nếu volume mất, StatefulSet không thể tái tạo những dữ liệu chưa được sao lưu ở nơi khác.

## 29. Độ bền storage: SSD, RAID và lớp cache của controller

`fsync` là một phần cần thiết khi muốn đưa dữ liệu vượt qua OS page cache, nhưng độ bền vật lý còn phụ thuộc:

- Thiết bị có hỗ trợ và thực thi đúng thao tác flush.
- Có cache volatile ở controller/thiết bị hay không.
- Có nguồn dự phòng/battery-backed cache phù hợp không.
- RAID/replication ở tầng storage có bao phủ tình huống một đĩa chết không.
- Filesystem và mount options có đáp ứng thứ tự ghi/metadata cần thiết không.
- Storage cloud trả thông báo hoàn tất với semantics nào.

**Không đồng nhất RAID với backup**. RAID có thể tăng khả năng tiếp tục hoạt động khi một ổ lỗi, nhưng không bảo vệ khỏi xóa nhầm toàn bộ dataset, corruption được ghi tới tất cả member, ransomware hoặc mất hẳn volume/domain.

Khi yêu cầu RPO/RTO cao, cần kiểm tra hợp đồng durability của chính nhà cung cấp storage và thử khôi phục trong failure domain thực tế.

## 30. Backup Redis trong Cluster cần tính nhất quán giữa shard

Một Redis Cluster phân bố key trên nhiều primary. Sao lưu từng node vào những thời điểm khác nhau có thể cho một **tập backup không cùng mốc logic**:

~~~text
10:00:00  snapshot shard A
10:00:05  ứng dụng cập nhật A và B
10:00:10  snapshot shard B
~~~

Nếu trạng thái business có quan hệ xuyên shard, bản backup kết hợp có thể chứa A từ trước cập nhật và B sau cập nhật. Không thể mặc định đây là **snapshot nhất quán toàn cluster** chỉ vì mỗi RDB riêng lẻ hợp lệ.

### Giải pháp tùy yêu cầu

- Thiết kế dữ liệu độc lập theo shard; chấp nhận và đối soát inconsistency khi restore.
- Dùng backup orchestration có hỗ trợ snapshot nhất quán theo sản phẩm Redis đang chạy.
- Tạo quiesce/maintenance window nếu yêu cầu và SLA cho phép.
- Lưu event/transaction ở nguồn ngoài Redis rồi tái dựng derived state.
- Ghi lại backup timestamp, offset/topology và có runbook tái đối soát.

Không hứa “backup Redis Cluster của ba node là một giao dịch nguyên tử toàn cụm” nếu nền tảng không có cơ chế phù hợp.

## 31. Một bản backup tốt phải có failure domain độc lập

Nếu Redis và bản backup đều ở cùng ổ đĩa, cùng volume hoặc cùng vùng có thể mất:

~~~text
Primary Redis : /data
Backup tar    : /data/backup.tar
~~~

thì lỗi ổ đĩa vẫn có thể phá hủy cả hai.

Một thiết kế tốt hơn tùy tổ chức:

- Backup sang storage độc lập node/zone hoặc region theo yêu cầu.
- Bật checksum, encryption at rest và kiểm soát quyền đọc.
- Duy trì retention nhiều phiên bản; không chỉ giữ một bản gần nhất.
- Xem xét backup immutable/khó bị xóa cùng tài khoản production.
- Theo dõi backup success, duration và size.
- Định kỳ restore vào môi trường cô lập và chạy integrity/business checks.

### Mục tiêu không phải chỉ có file

Một bản backup hữu ích phải trả lời được: **Làm thế nào để restore, mất bao nhiêu thời gian, mất tối đa bao nhiêu dữ liệu, và phiên bản Redis/metadata nào phải đi kèm?**

## 32. Sao chép file persistence đang được ghi cần cẩn thận

Tránh làm:

~~~text
cp /data/appendonly.aof /backup/
~~~

như thể file AOF luôn là bất biến, đặc biệt với Redis phiên bản dùng multi-part AOF/manifest. Khi quá trình rewrite, append hoặc snapshot diễn ra, copy các file rời rạc có thể không tương ứng một bộ manifest/base/incremental thống nhất.

### Hướng an toàn hơn

1. Dùng cơ chế snapshot/backup chính thức của sản phẩm hoặc hạ tầng storage.
2. Nếu cần RDB backup, lựa chọn thời điểm/snapshot **đã hoàn tất** và cách sao chép an toàn.
3. Đối với AOF, hiểu multi-part manifest và cách chụp tập file nhất quán.
4. Kiểm tra restore thành công trước khi coi bản copy có giá trị.
5. Không đổi quyền/tên/move file đang được Redis dùng khi không có kế hoạch dừng/khôi phục.

Không đưa ví dụ `cp` đơn giản thành runbook production cho mọi Redis version.

## 33. Quan sát persistence: dữ liệu đo nào hữu ích?

Trên Redis được cấp quyền:

~~~redis
INFO persistence
INFO memory
INFO replication
INFO stats
LASTSAVE
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET save
CONFIG GET dir
~~~

Các trường cụ thể của `INFO persistence` thay đổi theo version, nhưng thường cần chú ý:

| Loại thông tin | Ý nghĩa |
|---|---|
| `aof_enabled` | AOF có bật không |
| `aof_last_write_status` | Tình trạng ghi AOF gần đây |
| `aof_last_bgrewrite_status` | Rewrite AOF gần đây thành công không |
| `aof_rewrite_in_progress` | Có rewrite đang chạy không |
| `aof_pending_bio_fsync` | Có yêu cầu fsync đang chờ ở chế độ phù hợp không |
| `aof_delayed_fsync` | Số lần fsync bị trì hoãn theo thống kê Redis |
| `rdb_last_bgsave_status` | Tình trạng BGSAVE gần đây |
| `rdb_bgsave_in_progress` | Đang snapshot không |
| `rdb_last_save_time` | Thời điểm snapshot thành công gần nhất |
| `rdb_last_cow_size` | CoW memory của snapshot gần đây |
| `role`/replication offsets | Node là primary/replica và độ trễ sao chép |

Không phụ thuộc mù quáng vào một tên field nếu sản phẩm/version thực tế có schema INFO khác. Với managed Redis, một số dữ liệu có thể được cung cấp qua dashboard thay vì lệnh `CONFIG GET`.

### Những câu hỏi metric phải trả lời được

- Có đang nhận write nhưng persistence lỗi kéo dài không?
- AOF fsync có bị trễ/đọng hàng không?
- Disk còn đủ capacity cho một lần rewrite mới không?
- RAM có đủ headroom cho CoW khi BGSAVE/BGREWRITEAOF không?
- Replica offset/lag có vượt ngân sách mất dữ liệu không?
- Backup gần nhất hoàn tất khi nào, và restore drill gần nhất có thành công không?
- Sau failover, dữ liệu có lệch bao nhiêu so với write log của ứng dụng?

## 34. Redis trả lỗi ghi khi persistence gặp sự cố: Java xử lý ra sao?

Ví dụ Redis có thể trả lỗi trong các tình huống:

~~~text
MISCONF ... RDB persistence failure ...
ERR ... AOF or disk I/O problem ...
READONLY ... replica does not accept writes ...
OOM command not allowed ...
~~~

Thông báo thực tế phụ thuộc server, phiên bản, ACL và chính sách. **Không** phân loại tất cả thành “lỗi validation request HTTP”.

Các hướng xử lý:

1. **Lỗi vĩnh viễn do schema/command**: không retry mù quáng; cần sửa dữ liệu/code.
2. **Lỗi I/O/persistence**: báo vận hành, cân nhắc giảm tải hoặc chuyển hệ thống sang chế độ degraded.
3. **Failover/read-only**: client cần cập nhật topology, reconnect đến primary đúng.
4. **Timeout không rõ trạng thái**: không suy lệnh đã thất bại; xử lý idempotency/reconciliation.
5. **Disk/OOM**: giải quyết tài nguyên gốc thay vì tăng retry gây khuếch đại tải.

Với dữ liệu không thể mất, business API cần có cơ chế **không trả “đã commit” trước khi nguồn có thẩm quyền xác nhận** theo hợp đồng durability của nguồn đó.

## 35. Timeout không rõ kết quả: nguy cơ double-write

Giả sử Java gửi:

~~~redis
INCR payment:attempts
~~~

Diễn biến:

~~~text
T0: Java gửi INCR.
T1: Redis thực hiện INCR -> tăng 1.
T2: Kết nối rớt trước khi Java nhận reply.
T3: Java timeout.
T4: Java retry INCR.
T5: Redis tăng thêm 1 lần.
~~~

Nguyên nhân không phải Redis “không bền”, mà vì kết quả của thao tác đầu tiên **không rõ với client**. Persistence/replication còn thêm biến thể: một ghi có thể được ACK nhưng biến mất khi failover, hoặc client timeout nhưng ghi lại vẫn tồn tại.

### Thiết kế idempotent

- Dùng **requestId/operationId** gắn với thao tác nghiệp vụ.
- Lưu marker kết quả và cập nhật liên quan trong một giao dịch có điều kiện phù hợp.
- Không phụ thuộc marker Redis có TTL ngắn nếu dedup cần bền qua nhiều ngày.
- Đối với thanh toán/đơn hàng, dùng database ledger/outbox có transaction chính.
- Khi trạng thái không rõ, **query/đối soát** nguồn có thẩm quyền trước retry side effect.

`SET key fixedValue` có vẻ dễ retry hơn `INCR`, nhưng còn phụ thuộc version, TTL, thời điểm ghi và các thao tác cạnh tranh. Idempotency là **thuộc tính của operation nghiệp vụ**, không chỉ của tên lệnh.

## 36. Java Lettuce: write rồi WAIT trên cùng connection

Ví dụ Java dùng Lettuce để minh họa độ khác biệt giữa **Redis write ACK** và **replication acknowledgement**. Code không tự tạo replica; cần một Redis lab đã có primary/replica, và dependency Lettuce hỗ trợ custom command dispatch.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.codec.StringCodec;
import io.lettuce.core.output.IntegerOutput;
import io.lettuce.core.protocol.CommandArgs;
import io.lettuce.core.protocol.ProtocolKeyword;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.nio.charset.StandardCharsets;

public final class RedisDurabilityWaitDemo {
    enum WaitKeyword implements ProtocolKeyword {
        WAIT;

        @Override
        public byte[] getBytes() {
            return "WAIT".getBytes(StandardCharsets.US_ASCII);
        }
    }

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            StringCodec codec = StringCodec.UTF8;
            String key = "lab:durable:java:demo";

            String result = redis.set(key, "v1");
            System.out.println("SET reply: " + result); // OK

            // WAIT theo offset của các write trước đó TRÊN CÙNG CONNECTION.
            Long acknowledgedReplicas = redis.dispatch(
                WaitKeyword.WAIT,
                new IntegerOutput<>(codec),
                new CommandArgs<>(codec).add(1).add(1000)
            );

            if (acknowledgedReplicas == null ||
                    acknowledgedReplicas < 1) {
                System.err.println(
                    "Replication target not reached within budget");
            } else {
                System.out.println(
                    "Replicas acknowledged: " + acknowledgedReplicas);
            }

            // Chưa có kết luận rằng AOF đã fsync hoặc failover không mất ghi.
        } finally {
            client.shutdown();
        }
    }
}
~~~

### Giải thích

- `redis.set` gửi write, nhận `OK` khi lệnh được xử lý.
- `WAIT 1 1000` yêu cầu chờ một replica xác nhận replication offset trong tối đa 1.000 ms.
- `dispatch` dùng cùng `connection.sync()` để giữ ngữ nghĩa **same connection** của WAIT.
- Nếu không có replica, kết quả có thể là `0` sau timeout; việc đó không làm `SET` được rollback.
- Nếu client bị timeout, phải phân loại trạng thái thay vì tự động retry mọi side effect.
- `WAIT` **không xác nhận fsync**; vẫn cần cấu hình persistence và/hoặc `WAITAOF` nếu phù hợp.

API có thể khác giữa các phiên bản Lettuce; kiểm tra dependency đang dùng. Đây là minh họa cho Redis standalone, không thay thế client topology-aware và quy trình failover trên Redis Cluster. Không hard-code password/TLS credential trong ví dụ production.

## 37. Khi nào mới dùng WAITAOF từ Java?

Một service có Redis hỗ trợ `WAITAOF` có thể gọi:

~~~text
WRITE key/value
WAITAOF 1 N timeout
CHECK response local/replica confirmations
~~~

Yêu cầu:

1. Gọi trên connection/ngữ cảnh hỗ trợ để gắn với các ghi trước đó.
2. Xác nhận Redis version, AOF được cấu hình đúng tại các node liên quan.
3. Parse chính xác phản hồi của `WAITAOF`, không dùng `IntegerOutput` nếu lệnh trả **nhiều phần tử**.
4. Chỉ báo đạt chính sách khi response đáp ứng **cả mục tiêu local và replica**.
5. Không dùng lệnh làm thay thế một hệ thống commit bền vững xuyên SQL/Redis.

Ví dụ điều kiện:

~~~text
Policy:
  local AOF confirmations >= 1
  replica AOF confirmations >= 1

Actual reply:
  local = 1
  replicas = 0

Result:
  CHƯA ĐẠT chính sách, dù lệnh đã trả bình thường sau timeout.
~~~

**Chờ fsync có chi phí latency** và làm giảm throughput trên một số loại storage. Với một cache tái tạo được, thêm WAITAOF cho mọi GET/SET có thể vừa không cần thiết vừa tốn tài nguyên.

## 38. Case study: Redis làm cache catalog so với ledger thanh toán

### Trường hợp A – Cache catalog

~~~text
Database/Service nguồn: catalog sản phẩm
Redis: cache sản phẩm, TTL 10 phút
Java: cache-aside, khi miss thì đọc nguồn chính
~~~

Nếu Redis crash và mất toàn bộ cache:

- Số request tới database tăng đột ngột (*cache stampede*).
- Hệ thống cần warm-up, rate limiting hoặc request coalescing.
- Nhưng giá sản phẩm có thể tái tạo từ nguồn có thẩm quyền.

**Lựa chọn:** persistence có thể không cần, hoặc dùng snapshot để tăng tốc warm-up tùy RTO; điều quan trọng là kiến trúc chịu được cache miss trên diện rộng.

### Trường hợp B – Thanh toán đã ghi nhận

~~~text
API trả "thanh toán thành công"
Redis SET payment:42=paid
Redis crash / failover mất ghi cuối
~~~

Nếu Redis là nơi duy nhất quyết định “đã thu tiền”, mất ghi tạo sai lệch nghiêm trọng. Thông thường nên để ledger/database có transaction làm nguồn có thẩm quyền; Redis chỉ cache trạng thái/đồng bộ thông báo và có thể rebuild.

**Không tuyên bố bật appendfsync always biến Redis thành ledger tài chính hoàn chỉnh.** Ngữ nghĩa commit nghiệp vụ, tính nhất quán đa hệ thống, backup/DR và chống xử lý lặp cần một thiết kế rộng hơn.

## 39. Case study: Redis Streams làm hàng đợi công việc

Giả sử ứng dụng:

~~~redis
XADD jobs:events * type email userId 42
~~~

Sau `XADD`, producer trả HTTP 202 cho client, còn worker `XREADGROUP` đọc event và `XACK` khi xử lý xong.

Những rủi ro:

- Ghi `XADD` có thể chưa durable khi primary crash.
- Failover sang replica lagging có thể thiếu entry đã được producer ACK.
- Worker xử lý xong nhưng crash trước `XACK` → entry có thể được giao lại, cần idempotency.
- Nếu trim/retention xóa entry trước khi xử lý thì mất dữ liệu ứng dụng.
- Persistence của Stream không có nghĩa side effect email/SQL đã được commit.

**Đường đi an toàn hơn khi job bắt buộc:** nguồn transactional/outbox giữ record cần xử lý, Stream là kênh giao việc, consumer xử lý idempotent và có reconciliation nếu Redis khởi động từ dữ liệu cũ.

## 40. Thực hành A — điều tra cấu hình persistence hiện tại

Trên Redis **lab** được cấp quyền:

~~~redis
CONFIG GET appendonly
CONFIG GET appendfsync
CONFIG GET save
INFO persistence
LASTSAVE
~~~

**Câu hỏi:**

1. RDB có lịch snapshot tự động không?
2. AOF có bật không, chính sách fsync là gì?
3. BGSAVE gần đây có thành công không?
4. Nếu không có RDB và AOF, sau Redis restart dataset lấy lại từ đâu?

**Đáp án gợi ý:** đọc thông số thật; không áp giá trị mặc định của tài liệu vào hệ đang chạy. Nếu persistence đều tắt, cần nguồn dữ liệu/backup khác để tái tạo state.

## 41. Thực hành B — phân tích process crash và power failure

Một Redis có:

~~~conf
appendonly yes
appendfsync everysec
~~~

Ứng dụng ghi `SET x 1`, Redis trả `OK` rồi xảy ra sự cố.

| Kịch bản | Câu hỏi |
|---|---|
| Redis process chết, OS còn sống | Dữ liệu có thể còn trong kernel page cache không? |
| OS crash và mất page cache | Một ghi chưa fsync có chắc còn không? |
| Power failure, controller cache volatile | Chỉ gọi fsync có đủ bảo đảm tuyệt đối mọi tầng không? |
| SSD chết vật lý | AOF trên SSD đó có phục hồi được từ chính ổ đã mất không? |

**Gợi ý:** quá trình crash khác nhau tác động lên các lớp memory/cache/storage khác nhau; không thể chỉ dựa vào `everysec` để cam kết một con số RPO cứng. Không cần gây mất điện thật để hoàn thành bài này; dùng thiết kế thí nghiệm trên môi trường cô lập nếu có cơ sở hạ tầng cho phép.

## 42. Thực hành C — vì sao RDB không bảo đảm ghi mới nhất?

Timeline:

~~~text
10:00:00  RDB snapshot S1 hoàn tất
10:00:10  SET user:1 status=active -> OK
10:00:25  INCR counter -> OK
10:00:30  Redis crash
~~~

Nếu chỉ có S1 làm nguồn restore:

**Câu hỏi:** những thay đổi nào có nguy cơ mất?

**Đáp án:** cả SET và INCR sau S1 có thể mất vì snapshot đó chưa chứa chúng. Muốn giảm RPO có thể cân nhắc AOF, replication thích hợp và backup/nguồn có thẩm quyền, nhưng từng cơ chế có giới hạn riêng.

## 43. Thực hành D — WAIT có nghĩa gì sau một write?

Trên Redis lab có primary và một replica:

~~~redis
SET lab:persist:wait-a hello
WAIT 1 1000
~~~

**Câu hỏi:**

1. Vì sao lệnh WAIT phải liên quan đúng write trước đó trên cùng connection?
2. Kết quả `1` chứng minh replica đã fsync xuống ổ đĩa chưa?
3. Nếu kết quả `0`, SET trước đó có tự bị rollback không?

**Đáp án:** WAIT đợi ACK replication offset, không phải fsync; `0` không rollback SET. Chỉ kết luận mục tiêu ACK theo cơ chế WAIT đã đạt nếu response thực thỏa điều kiện.

## 44. Thực hành E — WAITAOF và khác biệt với WAIT

Trong môi trường Redis 7.2+ có AOF được cấu hình phù hợp, nghiên cứu cú pháp:

~~~text
WAITAOF numlocal numreplicas timeout
~~~

**Nhiệm vụ:**

1. Giải thích `numlocal=1` liên quan xác nhận AOF ở local.
2. Giải thích `numreplicas=1` khác với `WAIT 1` ở điểm nào.
3. Nếu response không đạt đủ xác nhận trước timeout, Java nên ghi nhận trạng thái ra sao?
4. Nếu primary đã fsync nhưng được failover sang một replica chưa có ghi, ứng dụng có thể nhìn thấy dữ liệu thế nào?

**Gợi ý:** kiểm tra cấu trúc response và phiên bản server thực tế, không coi lời gọi không lỗi là bảo đảm đáp ứng policy. Fsync trên một máy không đồng nghĩa mọi bản sao/failover luôn có ghi đó.

## 45. Thực hành F — container volume và restart

Một container Redis lưu vào `/data` nhưng Pod dùng filesystem tạm:

~~~text
Redis:
  appendonly yes
  dir /data

Container:
  /data không mount volume bền vững
~~~

**Câu hỏi:** `appendfsync always` có đủ để bảo vệ dữ liệu khi Pod bị xóa/recreate không?

**Đáp án:** không. Dữ liệu có thể đã bền trong filesystem của container cũ nhưng bị mất cùng lớp storage tạm. Cần persistent volume/backup với failure domain phù hợp; StatefulSet một mình không bảo đảm dữ liệu sau mất volume.

## 46. Thực hành G — thiết kế backup/restore drill

Cho hệ thống Redis có một primary, một replica, RDB và AOF:

**Yêu cầu:** xây quy trình backup có thể phục hồi sau mất toàn bộ primary volume.

**Đáp án gợi ý:**

1. Chọn nguồn backup và cách tạo snapshot nhất quán.
2. Copy backup đến storage độc lập, có checksum/encryption/retention.
3. Ghi Redis version, cấu hình, thông tin modules, topology.
4. Khôi phục sang instance **cách ly**, không ghi đè production.
5. Kiểm tra một tập key có mẫu String, Hash, Stream và TTL.
6. Đo RTO và RPO trên dữ liệu kiểm chứng.
7. Viết runbook failover/restore có phân quyền và phương án quay lại.

**Không coi file backup tồn tại là bằng chứng phục hồi được** nếu chưa thử load và kiểm tra nội dung.

## 47. Thực hành H — tình huống failover làm mất ghi cuối

~~~text
T0: Primary A nhận SET x 5 -> OK
T1: Replica B chưa nhận được x=5
T2: A bị cô lập
T3: B được promote thành primary
T4: Java GET x từ B
~~~

**Câu hỏi:** có thể trả lại giá trị cũ không? A có AOF `always` thì sao?

**Đáp án:** B vẫn có thể thiếu `x=5`, vì replication bất đồng bộ; fsync local của A không biến state B thành mới nhất. Khi A trở lại, quy trình tái hòa nhập phải tuân thủ topology/replication để tránh split brain. Cần nguồn có thẩm quyền hoặc giao thức durability mạnh hơn nếu business không chấp nhận mất ghi.

## 48. Thực hành I — chọn chính sách theo dữ liệu

Cho ba loại:

| Dữ liệu | Có thể tái tạo? | Mức mất ghi chấp nhận? |
|---|---|---|
| Cache giá sản phẩm | Có từ database | Có, nếu ứng dụng chịu cache miss |
| Rate limiter trong một cửa sổ | Không dễ tái tạo đầy đủ | Tùy SLA và an ninh |
| Ledger giao dịch tài chính | Không thể chấp nhận mất commit | Yêu cầu durable transaction/nguồn chính |

**Nhiệm vụ:** chọn mức sử dụng RDB, AOF, replica và nguồn dữ liệu backup.

**Đáp án:** không có một cấu hình Redis giống nhau cho cả ba. Cache có thể không cần persistence; limiter cần xác định nguy cơ mất counter sau restart; ledger nên lưu ở nguồn giao dịch đáp ứng hợp đồng nghiệp vụ và Redis chỉ làm cache/accelerator khi phù hợp.

## 49. Thực hành J — phân biệt dữ liệu mất và timeout không rõ

Tình huống 1:

~~~text
Java gửi INCR.
Redis đã INCR.
Java mất reply.
Java retry.
~~~

Tình huống 2:

~~~text
Java nhận OK.
Primary failover trước replication.
Ghi biến mất trên primary mới.
~~~

**Câu hỏi:** cả hai đều là “Redis không bền” không?

**Đáp án:** không. Tình huống 1 là vấn đề **unknown outcome và retry không idempotent**; tình huống 2 là vấn đề **ghi ACK nhưng không có trên replica được chọn sau failover**. Cả hai có thể ảnh hưởng tính đúng đắn, nhưng biện pháp xử lý khác nhau.

## 50. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “SET trả OK nghĩa là dữ liệu đã fsync ở mọi node.” | Phản hồi lệnh không mặc nhiên xác nhận disk/replica/backup. |
| “RDB chụp đúng mọi write mới nhất.” | Snapshot chỉ phản ánh một mốc dữ liệu, có thể mất phần sau đó. |
| “BGSAVE chỉ tốn đĩa, không dùng thêm RAM.” | Fork và CoW có thể tăng RAM. |
| “appendfsync everysec bảo đảm tối đa mất đúng một giây.” | Fsync/I/O có thể chậm; đây không phải RPO cứng. |
| “appendfsync always bảo đảm không bao giờ mất dữ liệu.” | Còn rủi ro thiết bị, corruption, failover và domain storage. |
| “Nếu process crash mà không mất ghi thì mất điện cũng an toàn.” | OS cache có thể còn sau process crash nhưng mất sau power failure. |
| “AOF rewrite là giữ đầy đủ lịch sử lệnh để audit.” | Rewrite giữ state cần phục hồi, không phải business audit log. |
| “Redis 7 AOF vẫn chỉ có một file để backup.” | Multi-part AOF có base, incremental và manifest. |
| “Bật cả RDB và AOF thì Redis luôn khởi động từ RDB.” | Redis thường ưu tiên AOF khi được bật và hợp lệ. |
| “Replica là bản backup bất biến.” | Replication có thể sao chép cả xóa nhầm/corruption logic. |
| “Sentinel/Cluster failover không bao giờ mất write đã ACK.” | Replication async có thể lag khi promote. |
| “WAIT nghĩa là replica đã fsync.” | WAIT đợi replication acknowledgement, không phải AOF fsync. |
| “WAITAOF tương đương distributed transaction.” | Chờ xác nhận AOF ở một số node không thay thế consensus/transaction ngoài Redis. |
| “min-replicas-to-write biến Redis thành synchronous replication.” | Nó giới hạn tình huống nhận write theo điều kiện replica/lag, không commit từng write đồng bộ. |
| “AOF nằm trong container là chắc còn sau pod recreate.” | Cần persistent volume đúng failure domain. |
| “StatefulSet là backup.” | StatefulSet không phục hồi một volume đã mất nếu không có bản sao/backup. |
| “Có file dump.rdb là backup hoàn chỉnh.” | Cần tính hợp lệ, mốc thời gian, khả năng restore và data integrity. |
| “Repair AOF không có nguy cơ mất thêm dữ liệu.” | Việc truncate/cắt log có thể loại ghi cuối; phải backup trước. |
| “Bật stop-writes-on-bgsave-error là lỗi lập trình Java.” | Đây có thể là vấn đề disk/persistence vận hành. |
| “Timeout nghĩa là write chưa xảy ra.” | Server có thể đã ghi trước khi reply mất. |
| “Retry INCR sau lỗi mạng luôn an toàn.” | Có thể đếm trùng; cần idempotency/reconciliation. |
| “TTL reset lại toàn bộ khi Redis restart.” | Expiry dựa trên deadline; key hết hạn không tự được gia hạn. |
| “Tăng số replica là đủ để có RPO 0.” | Cần đánh giá lag, failover policy, durability và nguồn dữ liệu có thẩm quyền. |

## 51. Runbook tóm tắt khi Redis báo lỗi persistence

**Bước 1 — Xác định phạm vi ảnh hưởng.** Có phải tất cả write lỗi, một node lỗi, chỉ replica lỗi, hay client gửi nhầm endpoint?

**Bước 2 — Không phá hủy bằng chứng.** Không `FLUSHALL`, xóa AOF manifest hoặc sửa file persistence trên production khi chưa có backup/ảnh chụp bảo toàn.

**Bước 3 — Thu thập trạng thái.**

~~~redis
PING
ROLE
INFO persistence
INFO replication
INFO memory
LASTSAVE
~~~

**Bước 4 — Kiểm tra hệ thống host.** Disk capacity, inode, permissions, filesystem status, I/O error, memory/CoW pressure, container/PV mount.

**Bước 5 — Phân loại quyết định.** Có thể tiếp tục phục vụ chỉ đọc không? Cần dừng write, failover, tăng disk, restore từ backup hay rebuild cache?

**Bước 6 — Khôi phục trong kế hoạch.** Dùng bộ file persistence hợp lệ, backup và phiên bản Redis phù hợp; kiểm tra config khi khởi động.

**Bước 7 — Đối soát nghiệp vụ.** So sánh dữ liệu đã ACK với nguồn có thẩm quyền, xử lý những request không rõ kết quả và retry theo idempotency.

**Bước 8 — Xác minh sau khôi phục.** Đọc dữ liệu kiểm chứng, đo replica lag, RDB/AOF status, backup success, application health.

**Bước 9 — Ghi nhận incident.** Khoảng thời gian ảnh hưởng, RPO/RTO thực tế, số write mất/không rõ, nguyên nhân gốc và cải tiến prevention.

Runbook này là **khung kiến thức**, không phải lệnh can thiệp có thể áp ngay lên mọi Redis production. Thao tác phá hủy/restore/failover thực tế cần quyền vận hành và quy trình của tổ chức.

## 52. Checklist kiểm tra trước khi coi Redis là nguồn dữ liệu quan trọng

- [ ] Đã phân loại dữ liệu Redis là cache tái tạo được hay nguồn có thẩm quyền?
- [ ] Đã ghi rõ RPO/RTO theo **từng loại sự cố**?
- [ ] Có phân biệt process crash, OS crash, power failure, disk loss và failover?
- [ ] Redis có đang dùng RDB, AOF, cả hai hoặc không persistence?
- [ ] Nếu dùng RDB, khoảng snapshot thực tế và lần BGSAVE cuối có được giám sát?
- [ ] Nếu dùng AOF, `appendfsync` được chọn theo SLA và storage?
- [ ] Có hiểu `everysec` không phải giới hạn mất dữ liệu cứng?
- [ ] Có headroom RAM cho fork/CoW và đĩa cho AOF rewrite?
- [ ] Đã hiểu multi-part AOF/manifest của version đang chạy?
- [ ] Có cảnh báo `aof_last_write_status`, `rdb_last_bgsave_status` và disk full?
- [ ] Có xem xét hành vi `stop-writes-on-bgsave-error`?
- [ ] Container/Pod có persistent volume đúng failure domain?
- [ ] Đã xác nhận storage thật sự tuân thủ fsync/flush mong đợi?
- [ ] Replication lag và failover policy có được đo/kiểm thử?
- [ ] Ứng dụng có phân biệt `WAIT` với `WAITAOF` và kiểm tra kết quả không?
- [ ] Có tránh dùng `WAIT` trên một connection khác với write cần xác nhận?
- [ ] Có backup **ngoài node/volume/zone** theo yêu cầu DR?
- [ ] Backup đã được restore thử và kiểm tra data integrity chưa?
- [ ] Backup Cluster có xét consistency giữa nhiều shard?
- [ ] Có khả năng rebuild Redis từ nguồn dữ liệu business nếu cache mất?
- [ ] Có kiểm soát timeout unknown outcome, retry và idempotency?
- [ ] Có tách HTTP success khỏi cam kết business commit phù hợp?
- [ ] Có runbook disk error, startup loading, failover và recovery?
- [ ] Có test mất process/OS/node trên môi trường **cách ly được cấp quyền**?
- [ ] Có đo **RPO/RTO thực tế** thay vì chỉ khẳng định theo config?

## 53. Tổng kết

Độ bền của Redis không thể được suy ra chỉ từ một phản hồi `OK`. Khi **tiến trình Redis** dừng đột ngột, dữ liệu trong RAM mất; những byte đã được gửi vào cache của hệ điều hành có thể còn. Khi **OS crash hoặc mất điện**, page cache không còn an toàn và mức phục hồi phụ thuộc fsync/thiết bị. Khi **mất ổ đĩa hoặc node**, cần replica, volume/backup ở failure domain độc lập và một chiến lược restore. Trong **failover bất đồng bộ**, một replica được promote vẫn có thể thiếu những ghi đã được primary cũ ACK.

**RDB** phù hợp snapshot và backup theo mốc nhưng có thể mất các write sau snapshot. **AOF** ghi những thay đổi để phục hồi mới hơn, với đánh đổi `appendfsync always/everysec/no` và các rủi ro I/O, AOF rewrite, multi-part manifest. `WAIT` chỉ đợi xác nhận replication offset; `WAITAOF` trên môi trường hỗ trợ có thể đợi xác nhận AOF fsync, nhưng không lệnh nào tự bảo đảm mọi bản sao, mọi thiết bị và mọi workflow nghiệp vụ đều không mất dữ liệu.

Thiết kế tốt cần bắt đầu từ **phân loại dữ liệu, RPO/RTO, timeout/idempotency, cấu hình persistence thực tế, replication/failover, storage/volume, backup độc lập và restore drill**. Với cache, khả năng rebuild thường quan trọng hơn việc không mất bất cứ key nào. Với giao dịch không được phép mất commit, Redis chỉ nên đảm nhận vai trò tương thích với mức bảo đảm của toàn kiến trúc; nguồn có thẩm quyền phải có cơ chế transaction và durability được xác nhận qua kiểm thử.

## Tài liệu tham khảo

- [Redis — Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — tổng quan RDB, AOF, fsync và cách phối hợp.
- [Redis — Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — bản sao bất đồng bộ và giới hạn nhất quán.
- [Redis — WAIT](https://redis.io/docs/latest/commands/wait/) — xác nhận replication offset.
- [Redis — WAITAOF](https://redis.io/docs/latest/commands/waitaof/) — xác nhận AOF fsync theo phiên bản hỗ trợ.
- [Redis — BGSAVE](https://redis.io/docs/latest/commands/bgsave/) và [BGREWRITEAOF](https://redis.io/docs/latest/commands/bgrewriteaof/) — quá trình persistence nền.
- [Redis — INFO](https://redis.io/docs/latest/commands/info/) — quan sát trạng thái persistence/replication.
- [Redis — Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/) — failover và những giới hạn của hệ thống replication.
