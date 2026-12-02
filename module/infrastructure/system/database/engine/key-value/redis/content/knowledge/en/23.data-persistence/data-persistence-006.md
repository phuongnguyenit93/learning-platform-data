# Fork, copy-on-write và nhu cầu bộ nhớ khi lưu

Redis là hệ thống dữ liệu trong bộ nhớ, nhưng nhiều ứng dụng vẫn cần khôi phục trạng thái sau khi process hoặc máy chủ khởi động lại. Redis hỗ trợ **RDB snapshot**, **Append Only File (AOF)** và các cấu hình kết hợp. Để tạo một bản sao dữ liệu trên đĩa trong khi tiếp tục phục vụ các lệnh, Redis trên hệ điều hành kiểu Unix thường sử dụng **`fork()`** cùng cơ chế **copy-on-write (COW)** của hệ điều hành.

Cơ chế này có một lợi ích lớn: sau `fork()`, process con ban đầu **không sao chép toàn bộ dataset sang một vùng RAM khác**. Cha và con chia sẻ nhiều trang bộ nhớ vật lý cho tới khi có thao tác ghi khiến trang phải được sao chép. Nhưng điều đó **không đồng nghĩa snapshot luôn rẻ**, cũng không có nghĩa một Redis đang dùng 8 GiB RAM chỉ cần máy có 8 GiB RAM để lưu bền an toàn. Khi workload ghi dữ liệu với tốc độ cao trong thời gian snapshot hoặc AOF rewrite, bộ nhớ tăng thêm do COW, bảng trang, allocator, buffers và các process khác có thể đẩy hệ thống tới giới hạn RAM hoặc container.

Bài học thuộc chương **Lưu trữ bền vững** của mô-đun Redis, liên hệ đến TTL, AOF/RDB, replication, clustering, Java client và giám sát hiệu năng. Trọng tâm là giải thích **fork, COW, nhu cầu bộ nhớ lúc lưu, cách đọc Redis metrics và lựa chọn cấu hình an toàn**; đây không phải bài cài đặt Redis hay tổng quan mọi chiến lược backup.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của parent process, child process, page table và copy-on-write khi Redis tạo bản lưu.
- Vẽ được dòng thời gian của `BGSAVE` và `BGREWRITEAOF` khi hệ thống vẫn nhận ghi.
- Phân biệt **fork latency** với **thời gian ghi snapshot xuống đĩa**.
- Hiểu vì sao một page bị sửa mới được sao chép; page size và Transparent Huge Pages ảnh hưởng thế nào.
- Phân biệt `used_memory`, `used_memory_rss`, PSS, RSS của child và dung lượng COW thực tế.
- Đọc `INFO memory`, `INFO persistence`, `INFO stats` và những trường như `latest_fork_usec`, `current_cow_size`, `rdb_last_cow_size`, `aof_last_cow_size`.
- Xây mô hình **RAM headroom** xét dataset, workload ghi, thời gian lưu, allocator, replication buffers và giới hạn container.
- Phân tích nguyên nhân `fork: Cannot allocate memory`, OOM killer, snapshot chậm và độ trễ tăng.
- Thiết kế một bài thử nghiệm định lượng để quan sát COW trên Redis test, không gây nguy hiểm cho production.
- Đưa ra chính sách backup, sức chứa, monitoring và xử lý sự cố phù hợp.

## 2. Bức tranh tổng thể: lưu dữ liệu và bộ nhớ

Giả sử Redis đang có một tập dữ liệu lớn trong RAM. Khi chạy `BGSAVE`:

1. Process Redis đang phục vụ request (parent) gọi hệ điều hành tạo process con bằng `fork()`.
2. Child nhìn thấy một ảnh trạng thái bộ nhớ nhất quán gần thời điểm fork.
3. Child tuần tự đọc ảnh dữ liệu ấy và ghi một **tệp RDB tạm**.
4. Parent tiếp tục xử lý `SET`, `HSET`, `INCR`, `XADD`… từ client.
5. Khi parent sửa một trang đang được chia sẻ, hệ điều hành có thể tạo **bản sao riêng của trang** để child tiếp tục đọc ảnh cũ.
6. Child hoàn tất bản lưu, Redis thay thế bản RDB đích theo quy trình của nó rồi child thoát; các page chỉ phục vụ ảnh cũ được giải phóng khi không còn tham chiếu.

```mermaid
flowchart TD
    A["Redis parent: dataset trong RAM"] -->|"fork()"| B["Parent tiếp tục nhận lệnh"]
    A -->|"fork()"| C["Child đọc ảnh snapshot"]
    B -->|"SET / HSET / INCR"| D["Một số trang bị ghi"]
    D -->|"Copy-on-write"| E["Trang riêng cho phiên bản mới"]
    C -->|"Ghi dữ liệu đã thấy tại fork"| F["RDB tạm trên đĩa"]
    F --> G["Hoàn tất và thay bản RDB đích"]
    C --> H["Child kết thúc; giải phóng trang còn giữ"]
```

Điểm cần lưu ý:

- **Page COW nằm trong RAM** trong lúc parent và child cần hai phiên bản khác nhau; bản lưu RDB nằm trên **đĩa**. Đây là hai loại tài nguyên riêng biệt.
- Child không phải một bản Redis thứ hai phục vụ client thông thường; nhiệm vụ chủ yếu của nó là tạo artifact lưu bền.
- Ảnh dữ liệu của child được giữ gần thời điểm fork, còn lệnh mới của parent tiếp tục thay đổi trạng thái sống trong RAM.
- Một lần fork thành công **không chứng minh lần lưu đã hoàn tất**: child vẫn có thể gặp lỗi ghi file hoặc hết tài nguyên.
- Mặc dù parent tiếp tục phục vụ workload sau khi fork, **chính thao tác fork có thể tạm làm chậm vòng xử lý lệnh**.

## 3. Fork là gì?

Trong Linux/POSIX, `fork()` tạo một process con bắt nguồn từ trạng thái của process cha. Child thừa hưởng không gian địa chỉ ảo và nhiều thông tin process tại thời điểm fork, nhưng có PID riêng, luồng thực thi riêng và bảng trang tương ứng.

Một nhầm lẫn phổ biến là “fork một Redis 20 GiB lập tức copy 20 GiB dữ liệu sang RAM”. Trên Linux với cơ chế COW, điều đó **không đúng**.

### 3.1. Virtual memory và physical memory

Hệ điều hành ánh xạ **địa chỉ ảo** của process tới **trang bộ nhớ vật lý** (*physical pages*). Hai process có thể có vùng địa chỉ ảo trông giống nhau nhưng cùng tham chiếu tới một page vật lý trong RAM.

Ví dụ minh họa (page size thường là 4 KiB trên Linux x86-64, không phải mọi môi trường đều vậy):

```text
Trước fork:
  Redis parent:
    virtual 0x1000 -> physical page P1 ("value=100")
    virtual 0x2000 -> physical page P2 ("status=active")

Ngay sau fork:
  Redis parent:
    virtual 0x1000 -> P1
    virtual 0x2000 -> P2
  RDB child:
    virtual 0x1000 -> P1
    virtual 0x2000 -> P2

  P1, P2 được chia sẻ; chưa có P1-copy hoặc P2-copy.
```

**Bảng trang** (*page table*) và metadata process vẫn cần tài nguyên riêng. Vì vậy fork không miễn phí, ngay cả khi parent chưa sửa một byte dữ liệu nào.

### 3.2. Khi nào child giữ ảnh cũ?

Nếu parent sửa `value=100` thành `value=101` sau fork:

```text
Trước ghi:
  Parent  -> P1 ("value=100")
  Child   -> P1 ("value=100")

Sau parent ghi:
  Parent  -> P1' ("value=101")   # phiên bản mới
  Child   -> P1  ("value=100")   # ảnh cũ để lưu RDB
```

Hệ điều hành bảo vệ trang chia sẻ và tạo bản sao vật lý khi một bên ghi; đây là **copy-on-write**. Child tiếp tục đọc nội dung trước thay đổi, nên snapshot không bị “nửa cũ nửa mới” chỉ vì parent vẫn nhận lệnh từ client.

### 3.3. Copy xảy ra theo page, không theo Redis key

Nếu một lệnh chỉ sửa 16 byte của một page 4 KiB đang được chia sẻ, COW thường cần tách **toàn bộ page**. Ngược lại, một key chứa nhiều megabyte có thể trải qua nhiều page; chỉ một số page bị ghi sẽ cần tạo bản sao.

Không có công thức đúng trong mọi trường hợp kiểu “mỗi `HSET` = thêm chính xác kích thước field vào RAM COW”. Điều quan trọng là **phân bố trang bộ nhớ bị sửa**, cách allocator sắp xếp object và thời gian child còn chạy.

## 4. Fork latency khác copy-on-write growth

Hai vấn đề thường bị gọi chung là “Redis chậm khi save”, nhưng có nguyên nhân khác nhau.

### 4.1. Latency ngay lúc fork

Hệ điều hành phải tạo process, chuẩn bị metadata và sao chép/cấu hình page tables. Với dataset rất lớn, công việc này có thể làm parent chậm phục vụ request trong một khoảng ngắn.

Ví dụ page table ước lượng:

\[
\text{Số page} = \frac{24\ \mathrm{GiB}}{4\ \mathrm{KiB}}
= 6{,}291{,}456\ \text{page}
\]

Nếu mỗi mục ánh xạ tương ứng với một entry 8 byte trong mô hình đơn giản:

\[
6{,}291{,}456\times8\ \mathrm{byte}
=48\ \mathrm{MiB}
\]

Con số **48 MiB** chỉ là ước lượng lớp entry ở ví dụ, **không phải tổng RAM page table thực tế** và không thể suy ra thời gian fork chính xác. Hệ điều hành có page table đa cấp, ánh xạ memory không đều, shared mappings và các cấu trúc bổ sung.

Redis có chỉ số:

```redis
INFO stats
```

Trong đó:

```text
latest_fork_usec:...
total_forks:...
```

`latest_fork_usec` là thời gian lần fork gần nhất tính theo **microseconds**. Đổi sang milliseconds bằng cách chia cho **1.000**, không phải chia cho 1.000.000.

### 4.2. Bộ nhớ COW tăng trong lúc child hoạt động

Sau khi fork hoàn tất, parent có thể tiếp tục xử lý lệnh với tốc độ cao. Những lần ghi làm thay đổi các page còn được child tham chiếu sẽ tăng phần bộ nhớ riêng.

Nếu child cần vài chục giây ghi RDB, một ứng dụng sửa rất nhiều phần của dataset trong khoảng này có thể làm hàng gigabyte trang bị copy.

Như vậy:

- **Fork latency:** chi phí khởi tạo child và page tables, xuất hiện gần lúc bắt đầu.
- **COW growth:** bộ nhớ thêm vì page bị ghi trong suốt thời gian child hoạt động.
- **I/O duration:** thời gian child tạo file trên đĩa.

Ba yếu tố liên quan nhau nhưng không phải một metric.

## 5. BGSAVE: snapshot RDB trong nền

Lệnh:

```redis
BGSAVE
```

`BGSAVE` yêu cầu Redis khởi tạo công việc lưu RDB trong nền. Khi được chấp nhận, Redis thường phản hồi sớm để parent tiếp tục phục vụ, **không có nghĩa file đã được tạo xong**.

### 5.1. Trình tự

```mermaid
sequenceDiagram
    participant C as Redis client
    participant P as Redis parent
    participant K as Linux kernel
    participant B as RDB child
    participant D as Disk
    C->>P: BGSAVE
    P->>K: fork()
    K-->>P: Parent tiếp tục
    K-->>B: Child có ảnh bộ nhớ ban đầu
    P-->>C: Background saving started
    B->>D: Ghi RDB tạm
    C->>P: HSET key field newValue
    P->>K: Ghi page đang chia sẻ
    K-->>P: COW page phiên bản mới
    B->>D: Tiếp tục ghi ảnh cũ
    B->>D: Hoàn tất và chuyển file đích
    B-->>P: Child exit + trạng thái
```

Trong thao tác RDB bình thường:

1. Redis kiểm tra có background save hoặc tác vụ child khác gây xung đột không.
2. Tạo child và bắt đầu công việc ghi bản snapshot.
3. Child ghi vào file tạm, hoàn thành và thay file RDB hiện tại theo cơ chế an toàn.
4. Parent theo dõi trạng thái child, cập nhật metric thời gian, số lần lưu và kết quả.

Không tự giả định **hai BGSAVE độc lập** có thể chạy song song trên một Redis process. Nếu một AOF rewrite đang diễn ra, `BGSAVE` có thể bị từ chối; có thể dùng `BGSAVE SCHEDULE` trên phiên bản hỗ trợ để đặt lịch thực hiện vào thời điểm phù hợp.

### 5.2. Kiểm tra sau BGSAVE

```redis
INFO persistence
LASTSAVE
```

Các tín hiệu:

```text
rdb_bgsave_in_progress:0|1
rdb_last_bgsave_status:ok|err
rdb_last_bgsave_time_sec:<seconds>
rdb_last_save_time:<unix-timestamp>
rdb_last_cow_size:<bytes>
```

**Không chỉ nhìn phản hồi `BGSAVE` để đánh dấu backup thành công.** Cần đợi background save kết thúc, kiểm tra trạng thái `ok`, theo dõi lỗi đĩa/quyền ghi, và nếu quan trọng phải thử restore bản lưu ở môi trường khác.

### 5.3. SAVE đồng bộ khác BGSAVE

`SAVE` cũng tạo RDB nhưng **thực hiện đồng bộ**, làm Redis server không phục vụ request thông thường trong lúc lưu; nó không phải giải pháp “khỏi lo fork” có thể dùng vô tư trên production.

`BGSAVE` tránh chặn server trong toàn bộ thời gian ghi snapshot, đổi lại phải cấp RAM headroom cho fork/COW và xem xét độ trễ ngắn tại thời điểm fork.

## 6. BGREWRITEAOF: AOF rewrite cũng cần bộ nhớ COW

Redis AOF ghi lại các thao tác thay đổi dữ liệu, cho phép rebuild dataset khi khởi động. Khi log tích tụ nhiều thao tác dư thừa, Redis có thể **rewrite** để tạo dạng biểu diễn gọn hơn.

```redis
BGREWRITEAOF
```

Lệnh bắt đầu quá trình AOF rewrite trong nền và thường dùng **fork child** theo cơ chế Unix giống RDB.

### 6.1. Tại sao AOF rewrite không đồng nghĩa fsync?

| Cơ chế | Ý nghĩa | Tác động fork/COW |
| --- | --- | --- |
| **AOF append** | Ghi thay đổi mới vào AOF theo luồng vận hành | Không cần fork cho từng `SET` |
| **AOF fsync policy** | Quy định lúc dữ liệu đã append được đồng bộ tới storage | Không cần fork cho từng fsync |
| **`BGREWRITEAOF`** | Tạo dạng AOF gọn, bỏ phần log không cần để tái tạo state | **Có thể fork và gây COW** |
| **`BGSAVE`** | Tạo snapshot RDB | **Có thể fork và gây COW** |

Một thiết lập `appendfsync everysec` không có nghĩa Redis fork mỗi giây. Fork là một sự kiện khác, thường phát sinh khi snapshot/rewrite hoặc các tác vụ nền tương tự.

### 6.2. Redis 7.0+ sử dụng multi-part AOF

Từ **Redis 7.0**, AOF hỗ trợ cấu trúc **multi-part**:

- **Base file:** ảnh nền của dữ liệu ở thời điểm tạo base (có thể có định dạng RDB hoặc AOF).
- **Incremental AOF:** ghi những thay đổi phát sinh tiếp theo.
- **Manifest:** danh sách các file thuộc tập AOF hiện hành và phiên bản liên quan.

Khi rewrite, child tạo phần base mới theo ảnh dữ liệu phù hợp; parent vẫn phục vụ lệnh mới và ghi vào incremental AOF theo cơ chế Redis. Khi hoàn tất, Redis chuyển sang tập file/manifest phù hợp.

Không suy rằng “AOF mới có ít byte nên không cần RAM COW”: phần **ghi base** vẫn có thể cần child đọc dataset trong khi parent tiếp tục ghi.

### 6.3. Phân biệt bộ nhớ và dung lượng đĩa

Trong lúc AOF rewrite cần tính riêng:

- RAM của parent và COW.
- Bộ nhớ AOF buffers/replication.
- **Dung lượng đĩa cho AOF hiện tại, base mới và incremental AOF**, có thể tồn tại đồng thời trong giai đoạn chuyển đổi.
- I/O bandwidth và fsync latency.

Một máy có nhiều RAM nhưng thiếu đĩa có thể rewrite lỗi. Một máy còn đĩa nhưng thiếu RAM có thể không fork được hoặc bị OOM. Cả hai cần giám sát.

## 7. Copy-on-write tăng theo trang bị ghi, không theo tổng command

Xét ba workload trên cùng Redis:

| Workload trong lúc child save | Kỳ vọng COW | Giải thích |
| --- | --- | --- |
| Hầu hết chỉ `GET`/`HGET` | Thường thấp hơn | Ít thay đổi trang dữ liệu, nhưng vẫn có metadata/bộ nhớ runtime |
| Nhiều `HSET` vào cùng nhóm object nhỏ | Phụ thuộc page locality/allocator | Một số page bị sửa; COW không nhất thiết tăng theo mỗi lệnh |
| Nhiều `SET`, thay đổi đa dạng key phân bố toàn dataset | Có thể rất cao | Nhiều page khác nhau bị sửa khi child còn sống |
| Xóa nhiều key và allocator tái sử dụng vùng nhớ | Có thể cao | Xóa/free/tái dùng cũng thay đổi metadata/page |
| Child save lâu vì I/O chậm | Thường tăng cơ hội COW | Parent có thêm thời gian ghi vào những page chưa tách |

### 7.1. Một page bị COW nhiều lần không?

Đối với một cặp snapshot parent/child và một page ban đầu được chia sẻ, lần ghi đầu tiên thường tạo trang riêng. Sau đó parent có thể viết lại trang riêng ấy mà **không phải mỗi lần lại copy chính page ban đầu** cho child.

Vì vậy với một trang 4 KiB và nhiều lệnh sửa cùng vài byte, chi phí COW không nhất thiết là `số lệnh × 4 KiB`. Nhưng dữ liệu/allocator có thể di chuyển hoặc cấp phát page mới; không áp mô hình này như giới hạn cứng cho mọi trường hợp.

### 7.2. Vì sao workload xóa key cũng có thể làm tăng COW?

`DEL`, `UNLINK`, TTL expiration và eviction có thể thay đổi cấu trúc keyspace, dictionary, allocator metadata hoặc tái sử dụng bộ nhớ. Dù người vận hành nghĩ “chỉ đang giải phóng RAM”, hệ điều hành vẫn có thể thấy ghi vào các page dùng chung và tạo bản sao để child giữ ảnh cũ.

Điều này lý giải vì sao **bulk delete trong lúc BGSAVE không nhất thiết giúp giảm RAM tức thì**. Ngược lại, nó có thể làm COW tăng trước khi bộ nhớ được trả lại sau khi child kết thúc.

### 7.3. Mức COW phụ thuộc thời gian chứ không chỉ throughput

Có thể hiểu:

\[
\text{COW pages}\approx
\#\{\text{trang được ghi ít nhất một lần trong thời gian child còn sống}\}
\]

Đây là **mô hình khái niệm**, không phải công thức chính xác được Redis bảo đảm. Một snapshot diễn ra trong 5 giây thường có ít cơ hội tích tụ write churn hơn snapshot kéo dài 5 phút với cùng QPS; nhưng việc ghi nhiều lần lên cùng page cũng có thể giữ COW tương đối thấp hơn workload chạm page phân tán.

## 8. RSS, PSS và cạm bẫy “Redis dùng gấp đôi RAM”

Các từ ngữ bộ nhớ hay bị hiểu sai:

| Chỉ số | Định nghĩa thực hành | Có phải RAM vật lý mới cấp thêm khi fork? |
| --- | --- | --- |
| **Virtual size / VIRT** | Không gian địa chỉ ảo process nhìn thấy | Không |
| **RSS** (*Resident Set Size*) | Số byte các trang resident được ánh xạ trong một process | **Không thể cộng trực tiếp** RSS của hai process vì có trang dùng chung |
| **PSS** (*Proportional Set Size*) | Chia tỷ lệ phần bộ nhớ chia sẻ theo số process | Gần hơn cho phân bổ chi phí theo process |
| **USS/private pages** | Các page riêng không chia sẻ với process khác | Thích hợp hơn khi khảo sát phần riêng tăng thêm |
| **`used_memory`** | Số byte cấp qua Redis allocator | Không bao gồm mọi loại RAM/OS overhead |
| **`used_memory_rss`** | RSS của Redis process theo OS | Không nhất thiết bằng `used_memory` |
| **`current_cow_size`** | Redis thống kê COW khi child đang chạy | Chỉ phản ánh thành phần COW, không phải toàn bộ RAM host |

### 8.1. Vì sao cộng parent RSS + child RSS có thể sai?

Giả sử trước fork Redis parent có 8 GiB RSS. Ngay sau fork:

```text
Parent RSS:  ~8 GiB
Child RSS:   ~8 GiB
Sum RSS:     ~16 GiB

Nhưng nhiều page là cùng một vùng RAM vật lý đang được chia sẻ.
RAM thực mới cấp cho bản sao dữ liệu có thể còn rất nhỏ ngay sau fork.
```

Tổng `16 GiB` ở trên **không chứng minh hệ điều hành đã dùng thêm đúng 8 GiB RAM**. Khi dùng công cụ OS, cần xem shared/private/PSS hoặc số bộ nhớ thực được charge ở cgroup để hiểu áp lực vật lý.

Ngược lại, **không được kết luận chỉ cần 8 GiB RAM**: sau đó parent ghi nhiều page, một phần có thể thành bản riêng và áp lực bộ nhớ tăng đáng kể.

### 8.2. COW không phải fragmentation

Redis allocator có thể giữ các memory pages đã từng được cấp phát. Khi xóa nhiều key, `used_memory` giảm nhưng `used_memory_rss` có thể chưa giảm ngay do bộ nhớ chưa được trả về OS. Điều này là **allocator behavior/fragmentation**, khác với phần bộ nhớ COW xuất hiện khi parent và child cần giữ phiên bản cũ/mới của page.

Khi xem `mem_fragmentation_ratio`, phải biết nó bao gồm các khoản overhead khác, không phải một chỉ số đo COW độc lập.

## 9. Transparent Huge Pages có thể làm COW đắt hơn

Linux có cơ chế **Transparent Huge Pages (THP)**, có thể dùng các trang lớn (thường 2 MiB trong nhiều cấu hình) thay vì các trang thường 4 KiB nhằm giảm chi phí quản lý bảng trang.

Đối với Redis, THP có thể gây vấn đề khi fork:

1. Parent/child bắt đầu chia sẻ các huge page.
2. Các lệnh ghi sau fork tác động tới nhiều vùng được ánh xạ bởi THP.
3. Quản lý/sao chép/tách huge page gây **latency và RAM overhead lớn** ở một số kernel/workload.

Tài liệu Redis khuyến cáo **tắt THP cho workload Redis** để tránh các spike sau fork.

### 9.1. Kiểm tra trạng thái trên Linux

Ví dụ trong shell của host có quyền:

```bash
cat /sys/kernel/mm/transparent_hugepage/enabled
cat /sys/kernel/mm/transparent_hugepage/defrag
```

Đường dẫn, option và cách thay đổi bền vững có thể khác giữa bản phân phối Linux/kernel và môi trường container. Không chỉnh hệ thống vận hành chỉ từ một ví dụ trong tài liệu học; phải tuân thủ chính sách host và thực hiện qua cấu hình quản trị đã duyệt.

### 9.2. Khi nào không nên suy từ THP?

Không phải mọi trường hợp fork chậm đều do THP. Fork latency còn phụ thuộc:

- Kích thước vùng ánh xạ bộ nhớ/page tables.
- CPU, hypervisor/virtualization và NUMA.
- Tải host, contention và kernel.
- Tình trạng thiếu memory, swap và allocator.

Đo `latest_fork_usec`, hệ điều hành và workload cùng lúc thay vì mặc định THP là nguyên nhân duy nhất.

## 10. Linux vm.overcommit_memory và lỗi không tạo được child

Khi Redis gọi `fork()`, kernel phải xét các quy tắc **memory commitment** của hệ thống. Trong Linux, setting:

```bash
sysctl vm.overcommit_memory
```

có thể trả:

```text
vm.overcommit_memory = 0
```

Các chế độ khái quát:

| Giá trị | Ý nghĩa | Tác động có thể gặp với Redis |
| --- | --- | --- |
| `0` | Kernel dùng cơ chế overcommit heuristic | Có thể từ chối fork khi ước lượng không đủ committed memory |
| `1` | Cho phép overcommit theo chính sách always overcommit | Giảm nguy cơ fork bị từ chối do reservation heuristic |
| `2` | Chính sách overcommit nghiêm ngặt theo commit limit | Có thể từ chối fork nếu vượt giới hạn commit |

Redis thường khuyến nghị Linux `vm.overcommit_memory=1` cho workload cần fork để lưu bền. **Nhưng đây không phải lệnh cấp thêm RAM vật lý**.

### 10.1. Tại sao overcommit có ý nghĩa với COW?

Ngay sau fork, nhiều page vẫn được chia sẻ. Tuy vậy, về lý thuyết, parent có thể sửa tất cả những page trước khi child xong; kernel có thể phải cấp phát thêm rất nhiều RAM.

Ở các chế độ kiểm tra commit thận trọng, hệ điều hành có thể từ chối fork dù **RAM vật lý lúc đó vẫn còn một phần trống**, vì nó xét khả năng phải cấp phát thêm sau này. Lỗi thường thấy:

```text
Can't save in background: fork: Cannot allocate memory
```

`vm.overcommit_memory=1` giúp fork không bị từ chối **chỉ vì quy tắc dự phòng commit** trong nhiều trường hợp, nhưng nếu các page thực sự bị COW quá nhiều trong lúc lưu, máy vẫn có thể hết RAM và kích hoạt OOM killer.

### 10.2. Cấu hình phải thuộc quy trình vận hành

Ví dụ câu lệnh quản trị trên host Linux (không thực thi trong bài học):

```bash
sudo sysctl -w vm.overcommit_memory=1
```

Thiết lập runtime này có thể mất khi reboot nếu không được cấu hình bền vững theo cách của distribution hoặc hệ thống quản lý host. Trong môi trường container/Kubernetes, sysctl có thể là cài đặt **cấp node**, không được phép đổi từ container thường.

**Không tự đổi sysctl trên production khi chưa có quyền và kế hoạch thay đổi.** Cần phối hợp với đội vận hành, đo memory thực tế, xác minh limit và test failover. Nếu hệ thống hoàn toàn thiếu RAM, đổi overcommit không sửa được thiếu tài nguyên.

### 10.3. Phân biệt fork failure và child save failure

- **Fork failure:** child không được tạo; snapshot/rewrite chưa bắt đầu.
- **Child save failure:** fork thành công, nhưng child gặp lỗi đĩa, permission, filesystem, I/O hoặc tài nguyên trong lúc ghi.
- **OOM kill:** kernel/container chấm dứt parent hoặc child vì vượt memory pressure thực tế.

Chúng cần cách xử lý khác nhau. Một lỗi `rdb_last_bgsave_status:err` không đủ để kết luận thiếu RAM; phải xem Redis logs, metrics và host events.

## 11. maxmemory không phải giới hạn tổng RSS của Redis

Redis cho phép cấu hình:

```redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

`maxmemory` hướng tới kiểm soát lượng memory mà Redis tính cho cơ chế giới hạn dữ liệu/eviction. Nó **không phải trần cứng cho toàn bộ bộ nhớ vật lý** mà process, child, memory-mapped pages và các buffer liên quan có thể làm tiêu thụ.

Các khoản chi phí cần xét thêm:

- **COW** của các trang bị sửa khi child còn lưu.
- Bảng trang, kernel metadata và bộ nhớ riêng của child.
- Redis allocator/fragmentation, bộ nhớ được giữ sau đỉnh tải.
- Client output buffers, replication backlog/buffers và AOF buffers.
- Stack, code, libraries, memory của kernel/cgroup.
- Các process/container khác cùng host.

### 11.1. Vì sao không đặt maxmemory bằng đúng RAM?

Giả sử host/cgroup cho Redis tối đa 10 GiB RAM. Đặt:

```redis
CONFIG SET maxmemory 10gb
```

sẽ bỏ qua headroom cho overhead và COW. Khi Redis tiến sát giới hạn mà RDB save bắt đầu, máy có thể gặp OOM ngay cả khi Redis chưa vượt ngưỡng tính toán của `maxmemory`.

Đối với hệ thống quan trọng, hãy tính **memory budget theo peak workload** và đặt `maxmemory` thấp hơn giới hạn RAM thực theo khoảng dự phòng đã đo được. Không có một tỷ lệ cố định như “80% là luôn đúng” cho mọi dataset và mức write churn.

### 11.2. Eviction không giải quyết mọi vấn đề

Khi `maxmemory-policy` cho phép eviction, Redis có thể loại key để lấy lại không gian logic. Tuy nhiên:

- Xóa key khi child còn tham chiếu memory có thể phát sinh COW.
- Eviction có thể ảnh hưởng nghiệp vụ nếu dữ liệu không được phép mất.
- Buffer và child memory không nhất thiết được tính giống dataset cho quyết định eviction.
- Một write có thể tốn tài nguyên tạm trước khi memory accounting và eviction đưa dataset về trạng thái mong muốn.

Nếu dùng Redis làm kho dữ liệu cần lưu bền, việc bật eviction để “cứu RAM” phải có chính sách dữ liệu rõ ràng. `noeviction` có thể làm lệnh ghi bị từ chối khi đạt ngưỡng; đó là một loại failure cũng cần được ứng dụng xử lý.

### 11.3. Độ phân mảnh và peak đã qua

Redis có thể hiển thị `used_memory=5 GiB` nhưng `used_memory_rss=7 GiB` do allocator chưa trả bộ nhớ về kernel sau đỉnh tải. Nếu chỉ lấy `used_memory` làm điểm bắt đầu tính headroom, số liệu sẽ lạc quan.

Để xây budget, thường nên lấy **RSS quan sát ở thời điểm cao điểm**, kết hợp metric COW và giới hạn host/cgroup, không chỉ lấy logic dataset size.

## 12. Cách tính ngân sách RAM cho một lần save

Một mô hình vận hành thực dụng:

\[
\begin{aligned}
\text{RAM yêu cầu xấp xỉ} \approx\;&
\text{RAM resident cơ sở của parent}\\
&+ \text{COW tăng thêm khi child hoạt động}\\
&+ \text{page tables / child-private overhead}\\
&+ \text{buffers và memory tăng thêm}\\
&+ \text{OS, process khác và safety margin}.
\end{aligned}
\]

Đây là **cách phân nhóm khoản chi phí**, không phải công thức kernel cam kết. Phần resident cơ sở của parent và COW phải đo theo cùng kiểu kế toán; không lấy tổng RSS của hai process rồi **cộng COW thêm lần nữa**, vì sẽ double-count nhiều trang.

### 12.1. Ước lượng thử trên host 12 GiB

Giả sử quan sát Redis trong giờ cao điểm:

| Khoản mục | Giả định lập kế hoạch |
| --- | ---: |
| Redis parent resident cơ sở | 6,0 GiB |
| COW peak kỳ vọng lúc BGSAVE dưới write churn | 1,8 GiB |
| Child/page-table/temporary overhead tăng thêm | 0,4 GiB |
| Buffer tăng thêm và các khoản runtime | 0,5 GiB |
| Hệ điều hành và process khác | 0,8 GiB |
| Safety margin mục tiêu | 1,0 GiB |
| **Tổng dự phòng** | **10,5 GiB** |

Nếu host thực sự có **12 GiB RAM có thể dùng**, giả định trên để lại khoảng **1,5 GiB** ngoài budget đã lập. Tuy nhiên:

- Các con số đều là **giả định minh họa**, không phải benchmark Redis.
- Nếu peak COW thực tế là 3,5 GiB thay vì 1,8 GiB, phần dư giảm 1,7 GiB và kế hoạch có thể không còn an toàn.
- Nếu Redis chạy trong container giới hạn **8 GiB**, host 12 GiB không cứu được container khỏi cgroup OOM.
- Nếu page size, THP, allocator, disk latency hay workload đổi, phải đo lại.

Không dùng đúng bảng này để cấu hình production mà chưa có dữ liệu môi trường thực.

### 12.2. Trường hợp tải ghi gần như toàn dataset

Giả sử Redis parent có khoảng 8 GiB memory resident chủ yếu là dataset và child tồn tại đủ lâu để parent sửa rất nhiều page ban đầu. Khi ấy COW có thể tiến tới **mức tương đương một phần lớn dataset**, khiến nhu cầu RAM tăng mạnh.

Tài liệu Redis từng lưu ý hệ thống write-heavy khi lưu RDB/rewrite AOF có thể cần mức bộ nhớ **gần gấp đôi mức thông thường**. Đây là một *cảnh báo để lập kế hoạch*, **không phải trần toán học 2×**: page tables, process khác, buffers, fragmentation, memory growth và overhead vẫn có thể làm tổng cao hơn.

### 12.3. COW peak và memory limit

Với container/Kubernetes cần xét:

```text
Host RAM usable
    └─ Node / OS / nhiều workloads
        └─ Pod memory limit
            └─ Redis parent + child + memory charge theo cgroup
```

Cgroup memory limit thường quan trọng hơn tổng RAM còn trống của host. Theo dõi `memory.current`, `memory.max` hoặc công cụ monitoring tương ứng với **cgroup version và môi trường**, đồng thời so cùng thời điểm với Redis `INFO persistence`.

Page cache/file I/O khi ghi RDB/AOF cũng có thể ảnh hưởng memory accounting của cgroup; đừng chỉ nhìn heap Redis rồi kết luận cgroup còn đủ chỗ.

## 13. Đọc INFO memory để không chẩn đoán nhầm

Lệnh đọc:

```redis
INFO memory
MEMORY STATS
```

Một số trường có ích:

| Redis field | Ý nghĩa | Lưu ý diễn giải |
| --- | --- | --- |
| `used_memory` | Số byte Redis cấp qua allocator | Khác resident OS |
| `used_memory_human` | Hiển thị có đơn vị | Đọc để tham khảo, tính toán nên dùng byte |
| `used_memory_rss` | RSS của parent process theo OS | Chưa phải tổng RAM parent+child theo accounting |
| `used_memory_peak` | Đỉnh `used_memory` từng ghi nhận | Hữu ích khi RSS cao sau một peak |
| `used_memory_overhead` | Overhead cấu trúc Redis | Không đồng nghĩa tổng OS overhead |
| `mem_fragmentation_ratio` | Tỷ số RSS và used memory | Bao gồm overhead, không là COW |
| `allocator_frag_ratio` | Độ phân mảnh allocator từ active/allocated | Phù hợp hơn khi phân tích allocator |
| `allocator_rss_ratio` | Resident/active của allocator | Giúp nhìn vùng allocator chưa trả OS |
| `mem_not_counted_for_evict` | Bộ nhớ không tính trong eviction | Thường gồm AOF/replication buffers |
| `mem_clients_normal` | Memory của client thông thường | Tăng khi client đọc chậm |
| `mem_aof_buffer` | Memory liên quan AOF buffer | Tăng theo workload và cơ chế AOF |
| `maxmemory` | Giới hạn cấu hình | Không phải trần OS RSS |

### 13.1. Ví dụ so sánh ba thời điểm

Số liệu **minh họa**, không phải output thật:

| Thời điểm | used_memory | used_memory_rss | current_cow_size |
| --- | ---: | ---: | ---: |
| Trước BGSAVE | 4,8 GiB | 5,5 GiB | 0 |
| Child đang save và parent ghi nhiều | 5,0 GiB | 5,8 GiB | 1,2 GiB |
| Sau child exit | 5,0 GiB | 5,8 GiB | 0 |

Ở giữa thời gian save, `current_cow_size=1,2 GiB` là phần COW được Redis quan sát; parent RSS **không nhất thiết tăng thêm đúng 1,2 GiB**, bởi một số page bản cũ có thể vẫn được child giữ, và những page resident chia sẻ được hệ điều hành tính khác nhau theo process.

**Không cộng `used_memory_rss` với `current_cow_size` rồi coi đó là phép đo tuyệt đối của total host RAM.** Nó có thể hữu ích làm cảnh báo xấp xỉ, nhưng phải đối chiếu cgroup/OS và thành phần bộ nhớ để tránh double-count.

### 13.2. Khi RSS cao nhưng used_memory thấp

Một tình huống hay gặp sau peak:

```text
used_memory      = 3.0 GiB
used_memory_rss  = 5.0 GiB
```

Nguyên nhân có thể là allocator giữ vùng nhớ đã được giải phóng về mặt logic hoặc fragmentation/OS overhead. Không được kết luận “Redis đang có thêm 2 GiB COW” nếu **không có child save/rewrite đang chạy**.

Có thể xem `allocator_frag_bytes`, `allocator_rss_bytes`, `used_memory_peak` và tình trạng host trước khi quyết định restart hoặc thay allocator policy.

## 14. INFO persistence: đo COW theo từng phiên lưu

Lệnh:

```redis
INFO persistence
```

Các trường trọng tâm:

| Trường | Ý nghĩa |
| --- | --- |
| `rdb_bgsave_in_progress` | Có snapshot RDB đang diễn ra |
| `rdb_last_bgsave_status` | Kết quả RDB save gần nhất |
| `rdb_last_bgsave_time_sec` | Số giây của lần save RDB trước |
| `rdb_current_bgsave_time_sec` | Thời gian save RDB đang chạy |
| `rdb_last_cow_size` | Bộ nhớ COW của RDB save gần nhất |
| `aof_rewrite_in_progress` | Có AOF rewrite đang diễn ra |
| `aof_last_bgrewrite_status` | Kết quả AOF rewrite gần nhất |
| `aof_last_rewrite_time_sec` | Số giây của lần rewrite gần nhất |
| `aof_current_rewrite_time_sec` | Thời gian rewrite đang chạy |
| `aof_last_cow_size` | Bộ nhớ COW của AOF rewrite gần nhất |
| `current_cow_size` | Bộ nhớ COW trong lúc child đang chạy |
| `current_cow_peak` | Giá trị peak COW trong thời gian child hiện tại |
| `current_cow_size_age` | Số giây kể từ khi mẫu current_cow_size được cập nhật |
| `current_fork_perc` | Tiến độ tác vụ child hiện tại theo cơ chế Redis |
| `rdb_changes_since_last_save` | Số thay đổi kể từ lần lưu RDB gần nhất |
| `aof_last_write_status` | Trạng thái ghi AOF gần nhất |

Một số field có thể chỉ xuất hiện hoặc thay đổi theo phiên bản Redis và trạng thái tác vụ; không giả định mọi bản Redis đều trả đúng một danh sách bất biến.

### 14.1. Cần đo cả latest_fork_usec

`latest_fork_usec` và `total_forks` nằm trong `INFO stats`:

```redis
INFO stats
```

Đối chiếu:

- `latest_fork_usec` cao → fork tạo latency đáng kể.
- `rdb_last_bgsave_time_sec` cao → tác vụ snapshot kéo dài.
- `rdb_last_cow_size` cao → nhiều page bị COW hoặc workload/allocator gây tăng overhead trong lúc snapshot.
- `aof_last_cow_size` cao → bài toán tương tự với AOF rewrite.

Một lần save có thể **fork nhanh nhưng COW cao**, hoặc **fork chậm nhưng COW thấp**, tùy dữ liệu và workload.

### 14.2. current_cow_size_age quan trọng

Khi nhìn `current_cow_size`, hãy kiểm tra `current_cow_size_age` để biết giá trị có **cập nhật gần đây** hay đã cũ. Nếu sampling interval của Redis hoặc công cụ giám sát trễ, bạn có thể bỏ qua đỉnh ngắn xảy ra giữa hai lần scrape.

Trong giám sát dài hạn, lưu cả `rdb_last_cow_size`, `aof_last_cow_size` và số lần fork; chỉ nhìn một lần snapshot metric lúc yên tĩnh sẽ dễ đánh giá thấp peak.

### 14.3. Trường hợp replication/module cũng có fork

`fork()` không chỉ phục vụ RDB/AOF. Redis có thể tạo child cho một số trường hợp **replication full synchronization**, hoặc cơ chế module cần fork. `INFO persistence` còn có field như `module_fork_in_progress`, `module_fork_last_cow_size` (nếu hỗ trợ).

Khi `latest_fork_usec` tăng mà không thấy `BGSAVE` thủ công, kiểm tra cả replication và các tác vụ module, không kết luận ngay có người lạ chạy lệnh lưu.

## 15. Theo dõi ở hệ điều hành và container

Redis metrics giúp biết hoạt động của Redis, nhưng điều tra OOM phải nhìn cả hệ điều hành.

### 15.1. Các lệnh quan sát an toàn

Trên Linux host hoặc container có quyền:

```bash
free -h
vmstat 1
ps -eo pid,ppid,rss,vsz,stat,comm | grep redis
cat /proc/meminfo
```

Để xem memory mapping của process cụ thể (thay `<redis-pid>` bằng PID được phép kiểm tra):

```bash
cat /proc/<redis-pid>/smaps_rollup
```

Các trường **Rss, Pss, Private_Clean, Private_Dirty, Shared_Clean, Shared_Dirty** giúp hiểu trang chia sẻ/riêng. Tuy nhiên, công cụ `smaps`/`smaps_rollup` trên một process lớn có thể tốn CPU; dùng có kiểm soát, không scrape ở tần suất quá cao mà chưa benchmark.

### 15.2. Kiểm tra Cgroup v2

Ví dụ nếu host dùng cgroup v2:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
```

Đường dẫn thực tế phụ thuộc namespace/mount của container, cgroup version và môi trường orchestrator. `memory.events` có thể cho biết số lần chạm giới hạn hoặc OOM; cần đối chiếu `kubectl describe pod`, node metrics, Docker events và logs tương ứng.

### 15.3. OS memory và Redis RSS không thể đối chiếu bằng một phép trừ đơn giản

Host còn sử dụng RAM cho:

- Kernel slab/page tables.
- Page cache khi ghi RDB/AOF.
- Container/process khác.
- File mappings, networking buffers, filesystem.
- Redis parent, child và các memory pages chia sẻ.

Đừng diễn giải toàn bộ `MemFree` hoặc `used_memory_rss` làm lượng RAM còn “có thể dùng để COW”. Linux tái sử dụng page cache và có nhiều khái niệm `MemAvailable`/memory pressure; trong container, cgroup limit và memory accounting có thể mới là nút thắt.

## 16. Vì sao RDB/AOF rewrite kéo dài làm RAM dễ tăng?

Child cần thời gian để:

1. Duyệt trạng thái dataset lúc fork.
2. Serialize dữ liệu thành format RDB hoặc AOF base.
3. Ghi xuống filesystem, có thể chịu I/O throttling.
4. Hoàn tất file và phối hợp với parent.

Trong toàn thời gian đó, parent có thể thay đổi nhiều key. Nếu storage chậm, child tồn tại lâu, làm **cửa sổ COW rộng hơn**.

### 16.1. Một ví dụ gần đúng

Hai hệ thống có dataset như nhau:

| Giả định | Hệ thống A | Hệ thống B |
| --- | ---: | ---: |
| RDB save duration | 8 giây | 90 giây |
| Redis writes/s | 15.000 | 15.000 |
| Tổng lần ghi trong khi child chạy | 120.000 | 1.350.000 |
| Khả năng chạm nhiều page khác nhau | Thấp hơn | Thường cao hơn |

Không thể lấy số lệnh để suy ra chính xác COW, nhưng thời gian tăng hơn **11 lần** làm cơ hội sửa nhiều page khác nhau lớn hơn đáng kể.

Giải pháp có thể gồm:

- Tăng thông lượng storage và giảm I/O contention.
- Giảm kích thước dataset hoặc dùng shard/instance phù hợp.
- Điều chỉnh lịch save/rewrite để tránh peak workload nếu SLA cho phép.
- Giảm write churn không cần thiết hoặc sắp xếp lại dữ liệu.
- Cấp đủ RAM headroom cho trường hợp vẫn phải save lúc tải cao.

**Không được đánh đổi bảo vệ dữ liệu bằng cách tắt persistence mù quáng.** Khi thay đổi RDB/AOF frequency, phải tính lại khả năng mất dữ liệu và thời gian phục hồi.

### 16.2. Disk I/O có thể là nguyên nhân gốc, RAM là triệu chứng

Nếu child bị kẹt vì đĩa chậm, COW vẫn tích tụ do parent tiếp tục ghi. Một alert “COW memory tăng” có thể cần điều tra **disk latency**, không chỉ tăng `maxmemory` hoặc giảm dataset.

Đo song song:

- Thời gian `rdb_current_bgsave_time_sec` / `aof_current_rewrite_time_sec`.
- IOPS, throughput và latency thiết bị đĩa.
- Giới hạn I/O của container/VM.
- Dung lượng trống ở thư mục lưu.
- Thời gian và tần suất fork.
- QPS viết và loại lệnh cập nhật.

## 17. Chẩn đoán khi BGSAVE bị lỗi hoặc Redis dừng ghi

Một kịch bản thường gặp:

```text
Redis log:
  Can't save in background: fork: Cannot allocate memory

Client:
  MISCONF Redis is configured to save RDB snapshots,
  but it's currently unable to persist to disk...
```

Lỗi thứ nhất nói về **không tạo được process con**. Lỗi `MISCONF` có thể xuất hiện khi Redis được cấu hình dừng ghi sau khi lưu RDB thất bại (`stop-writes-on-bgsave-error`, tùy trạng thái và cấu hình).

### 17.1. Quy trình phân loại sự cố

**Bước 1 — Xác định tác vụ nào đang lỗi.**

```redis
INFO persistence
INFO memory
INFO stats
```

Xem `rdb_last_bgsave_status`, `aof_last_bgrewrite_status`, `aof_last_write_status`, `rdb_bgsave_in_progress`, `aof_rewrite_in_progress`, `latest_fork_usec`.

**Bước 2 — Xem Redis log, kernel log và container events.**

- `fork: Cannot allocate memory` gợi ý giới hạn memory/commit.
- `Permission denied` khi mở file tạm gợi ý quyền thư mục.
- `No space left on device` gợi ý filesystem hết chỗ.
- OOMKilled gợi ý host/cgroup đã không còn đủ memory trong giai đoạn thực tế.
- I/O error có thể liên quan ổ đĩa, filesystem hoặc quota.

**Bước 3 — Kiểm tra tài nguyên.**

- RAM limit/usage/pressure của cgroup và host.
- `vm.overcommit_memory` và THP.
- Đĩa trống, inode, quyền ghi, I/O latency.
- Tốc độ ghi và COW của những lần save trước.
- RSS/fragmentation và background child đang chạy.

**Bước 4 — Khắc phục theo nguyên nhân.**

| Nguyên nhân | Hướng xử lý có thể cân nhắc |
| --- | --- |
| Fork bị từ chối do overcommit heuristic | Kiểm tra cấu hình `vm.overcommit_memory`, quyền hệ thống và headroom |
| Thực sự thiếu RAM/cgroup OOM | Tăng RAM/limit, giảm dataset, giảm churn, tối ưu thời gian save |
| THP gây spike sau fork | Kiểm tra/chuyển chính sách THP theo hướng dẫn vận hành |
| Disk full | Xác minh nơi lưu, giải phóng/tăng storage theo quy trình |
| Permission denied | Sửa quyền chủ sở hữu và thư mục theo least privilege |
| AOF rewrite quá lâu | Kiểm tra I/O, rewrite frequency, kích thước AOF/dataset |
| RDB save thất bại | Đọc log và thử `BGSAVE` có kiểm soát sau khi xử lý nguyên nhân |

### 17.2. Không chữa cháy bằng cách tắt lỗi lưu bền

Redis có tùy chọn `stop-writes-on-bgsave-error`. Thay đổi nó thành `no` có thể giúp ứng dụng tiếp tục ghi khi RDB save đang thất bại, **nhưng làm mất một cơ chế cảnh báo/bảo vệ quan trọng**: hệ thống có thể tiếp tục xử lý dữ liệu mà không có bản lưu mới.

Không tự động khuyến nghị:

```redis
CONFIG SET stop-writes-on-bgsave-error no
```

như cách sửa chung cho mọi lỗi `MISCONF`. Trong vận hành thực tế, chỉ đội chịu trách nhiệm durability mới quyết định trade-off sau khi xác minh RDB/AOF/backup và khả năng mất dữ liệu được chấp nhận.

### 17.3. Fork thành công nhưng child bị OOM kill

Đây là trường hợp **khác** fork fail:

1. Redis fork được, child bắt đầu ghi file.
2. Parent viết thêm nhiều page, làm COW tăng.
3. Memory charge chạm cgroup limit; kernel chọn kill một process.
4. BGSAVE/rewrite không thể hoàn thành hoặc Redis chính ngừng hoạt động.

Nếu chỉ xem lỗi fork lần sau, bạn có thể bỏ sót nguyên nhân đã gây OOM ở lần trước. Cần lưu metric trong khoảng **ngay trước khi child hoặc parent bị kill**, kèm cgroup OOM events.

## 18. RDB save và AOF rewrite có thể va chạm lịch

Redis không tùy tiện chạy nhiều background child thuộc những công việc lưu bền xung đột cùng lúc trên một server. Ví dụ khi AOF rewrite đang chạy:

```redis
BGSAVE
```

có thể trả lỗi vì Redis không chấp nhận một RDB background save đồng thời tại thời điểm đó.

Trong trường hợp phù hợp với phiên bản Redis, có thể cân nhắc:

```redis
BGSAVE SCHEDULE
```

để yêu cầu Redis thực hiện save ở cơ hội tiếp theo thay vì lập tức chạy cạnh một rewrite đang diễn ra. `SCHEDULE` **không đảm bảo việc lưu đã hoàn thành tại thời điểm trả phản hồi**.

### 18.1. Vì sao có lịch lưu theo thời điểm?

Một hệ thống có write-heavy vào giờ cao điểm có thể thấy:

```text
08:00 - peak writes 80k/s
08:05 - BGSAVE bắt đầu
08:06 - COW tăng mạnh
08:07 - Child đang ghi RDB, storage throttled
08:08 - Cgroup OOM
```

Nếu yêu cầu nghiệp vụ cho phép, có thể:

- Điều chỉnh thời điểm snapshot/rewrite sang khung giảm tải.
- Tối ưu tốc độ ghi file và chuẩn bị đủ disk throughput.
- Chuyển công việc backup sang replica thích hợp khi kiến trúc cho phép, đồng thời kiểm tra tính nhất quán và độ trễ replication.
- Cấp thêm RAM headroom cho tình huống khẩn cấp vẫn phải save đúng giờ cao điểm.

**Tránh giảm tần suất backup mà không đánh giá RPO (Recovery Point Objective).** Nếu RDB là cơ chế khôi phục duy nhất, một snapshot thưa hơn đồng nghĩa cửa sổ có thể mất dữ liệu dài hơn.

### 18.2. Chạy snapshot trên replica có hết chi phí không?

Một replica có thể được cấu hình để làm công việc snapshot/backup nhằm giảm tác động lên primary. Tuy nhiên:

- Replica **vẫn cần fork/COW** để lưu tại chính node đó.
- Replication traffic tiếp tục thay đổi dữ liệu replica, cũng có thể tạo COW.
- Replica lag làm thay đổi dữ liệu nào nằm trong snapshot.
- Failover và disk/backup policy vẫn phải được kiểm thử.

Vì vậy chuyển snapshot sang replica là **chuyển nơi chịu chi phí**, không phải phép loại bỏ chi phí COW.

## 19. Thí nghiệm kiểm chứng: read-heavy so với write-heavy

Mục tiêu thí nghiệm: chứng minh **COW liên quan đến các page bị sửa trong lúc child save**, không chỉ liên quan kích thước dataset. Chỉ thực hiện trên **Redis test cô lập**, không chạy tải nhân tạo trên production.

### 19.1. Chuẩn bị

Yêu cầu:

- Redis có RDB snapshot và quyền chạy `BGSAVE`.
- Một máy/container test đủ RAM và disk, có giám sát RAM/cgroup để tránh OOM.
- Bộ dữ liệu test có kích thước đáng kể so với page size nhưng nhỏ hơn nhiều so với RAM giới hạn.
- Công cụ tạo workload tùy chọn (ứng dụng Java test hoặc `redis-benchmark` được giới hạn QPS); **không cần chạy ngay trong bài học**.

Kiểm tra baseline:

```redis
INFO memory
INFO persistence
INFO stats
CONFIG GET save
CONFIG GET appendonly
```

Ghi lại `used_memory`, `used_memory_rss`, `latest_fork_usec` và kết quả save gần nhất. Khi chạy test, tránh có backup/rewrite khác thực hiện cùng lúc.

### 19.2. Lượt A — Hầu như chỉ đọc

1. Nạp dataset test với vài chục hoặc vài trăm nghìn key, kích thước phù hợp tài nguyên.
2. Đợi tải nạp ổn định.
3. Bắt đầu nhiều `GET`/`HGET` trên một nhóm key.
4. Gọi `BGSAVE` từ connection quản trị.
5. Trong khi child đang chạy, theo dõi `INFO persistence` và OS memory.
6. Khi save hoàn tất, ghi `rdb_last_cow_size` và `rdb_last_bgsave_time_sec`.

**Giả thuyết:** với ít ghi vào dataset, COW có thể tương đối thấp so với dataset lớn. Tuy nhiên, Redis có metadata và hoạt động nội bộ, nên không bắt buộc COW bằng **0**.

### 19.3. Lượt B — Ghi phân tán

1. Khởi tạo lại một bộ dataset test tương tự, không thay đổi kích thước quá lớn.
2. Cho nhiều client cập nhật ngẫu nhiên trên nhiều key khác nhau.
3. Bắt đầu `BGSAVE` khi luồng ghi đang chạy.
4. Ghi `current_cow_size`, `current_cow_peak`, `rdb_last_cow_size` và giới hạn memory.
5. Dừng tải khi gần ngưỡng an toàn; không cố gây OOM để “thấy thí nghiệm rõ hơn”.

**Giả thuyết:** nếu write churn chạm nhiều page chia sẻ khác nhau, COW peak có thể lớn hơn lượt A.

### 19.4. Lượt C — Ghi tập trung vào ít key

1. Chuẩn bị dataset có kích thước tương đương.
2. Chỉ cập nhật lặp lại một vài key bằng lệnh phù hợp.
3. Chạy `BGSAVE` và đo COW.

**Giả thuyết:** số lệnh ghi có thể cao nhưng số page bị tách chưa chắc cao tương ứng, đặc biệt nếu những thay đổi tập trung trong một số page đã tách. Phải đo để kết luận; không mặc định ghi cùng một key sẽ luôn chỉ sửa đúng một page.

### 19.5. Bảng thu thập kết quả

| Chỉ số | Read-heavy | Write phân tán | Write tập trung |
| --- | --- | --- | --- |
| Dataset/used_memory trước BGSAVE | … | … | … |
| Parent RSS trước BGSAVE | … | … | … |
| Writes/s trong thời gian child | … | … | … |
| latest_fork_usec | … | … | … |
| rdb_last_bgsave_time_sec | … | … | … |
| rdb_last_cow_size | … | … | … |
| Peak memory.current/cgroup | … | … | … |
| Latency P99 client | … | … | … |

**Lưu ý:** đây là **mẫu phiếu thí nghiệm**, các dấu ba chấm là chỗ người học ghi kết quả sau khi chạy, không phải số liệu đã đo. Đừng giả mạo giá trị benchmark.

### 19.6. Không lấy COW đơn thuần chia cho số write

Ví dụ `rdb_last_cow_size / total_commands` không tạo ra “số byte COW cho mỗi command” ổn định. COW là hệ quả của **những page khác nhau bị sửa**, page locality, allocator, THP, tuổi của child và hành vi kernel.

Muốn dự báo có ích cho production, nên chạy workload đại diện và ghi peak COW theo nhiều phiên lưu, đặc biệt khi nhiều dịch vụ/tenant cùng ghi.

## 20. Java: công cụ quan sát lưu bền từ ứng dụng

Hệ thống Java thường chỉ cần query Redis metrics và báo dashboard, **không cần tự tạo child hoặc gọi BGSAVE từ mỗi request**.

Ví dụ dùng **Jedis** ở mức đơn giản. Đây là chương trình đọc `INFO` từ Redis test/local:

```java
import redis.clients.jedis.Jedis;

public final class RedisPersistenceProbe {

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            String memory = jedis.info("memory");
            String persistence = jedis.info("persistence");
            String stats = jedis.info("stats");

            System.out.println("INFO memory:");
            System.out.println(memory);

            System.out.println("INFO persistence:");
            System.out.println(persistence);

            System.out.println("INFO stats:");
            System.out.println(stats);
        }
    }
}
```

Chương trình trên chỉ in output để minh họa. Trong production:

- Dùng Redis client đã kết nối bằng TLS/auth/ACL phù hợp.
- Không in toàn bộ `INFO` vào log liên tục; hãy parse chính xác những field cần đo.
- Theo dõi `latest_fork_usec` cùng `current_cow_peak` và trạng thái save.
- Phân biệt bytes, GiB/MiB và microseconds khi hiển thị.
- Không chạy `BGSAVE` tự động mỗi lần JVM khởi động hay mỗi lần người dùng gọi API.

### 20.1. Parse INFO an toàn

Phản hồi `INFO` là các dòng `key:value`, có comment và có thể có field mới theo phiên bản Redis:

```text
# Persistence
rdb_bgsave_in_progress:1
current_cow_size:12345678
...
```

Một parser cần:

1. Bỏ dòng trống/comment bắt đầu bằng `#`.
2. Tìm dấu `:` đầu tiên, tách key và value.
3. Không giả định mọi field luôn tồn tại.
4. Xử lý giá trị `ok`/`err` khác kiểu numeric.
5. Phát cảnh báo riêng khi thiếu metric quan trọng, thay vì âm thầm chuyển thành `0`.

### 20.2. Alert có ý nghĩa hơn ngưỡng cứng

Ví dụ chính sách giám sát (minh họa, không phải Redis defaults):

```text
Warning:
  current_cow_peak vượt 50% headroom đã được đo và cấp

Critical:
  memory.current + predicted_remaining_COW
  tiến sát memory.max trong lúc rdb_bgsave_in_progress=1

Incident:
  rdb_last_bgsave_status=err
  hoặc OOM kill trong thời gian child running
```

`predicted_remaining_COW` là một **ước lượng mô hình riêng của tổ chức** dựa trên lịch sử churn và thời gian còn lại, không phải một field Redis cung cấp. Không dùng công thức chưa được benchmark để ra quyết định dừng service ngay.

## 21. Tình huống thiết kế: Redis 8 GiB và RAM container 10 GiB

Một service dùng Redis làm cache dữ liệu sản phẩm:

```text
Container memory limit:     10 GiB
Redis parent RSS thường:     7 GiB
Write rate giờ cao điểm:    50k commands/s
RDB BGSAVE duration:       60-120 giây
RDB COW peak quan sát:      2.5 GiB
Phần dư tính đơn giản:      10 - 7 - 2.5 = 0.5 GiB
```

Con số `0.5 GiB` **chưa tính** child/page-table overhead, AOF/replication buffers, memory growth mới, page cache, kernel charges và safety margin. Vì vậy hệ thống này có nguy cơ OOM khi RDB save xảy ra trong peak writes, dù `maxmemory` có thể đang đặt thấp hơn 10 GiB.

### 21.1. Những phương án cải thiện

| Giải pháp | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Nâng cgroup memory limit nếu host đủ RAM | Có headroom trực tiếp | Tăng chi phí tài nguyên |
| Giảm `maxmemory` và dataset peak | Giảm RSS cơ sở | Có thể giảm cache hit hoặc bị noeviction |
| Tối ưu I/O để rút thời gian child | Giảm cửa sổ COW | Chi phí storage, vẫn cần dự phòng |
| Điều chỉnh giờ save/rewrite | Tránh peak writes | Phải đánh giá RPO/durability |
| Tối ưu write churn | Ít page bị sửa | Có thể cần thiết kế lại cache/update |
| Tạo backup trên replica phù hợp | Chuyển chi phí khỏi primary | Replica vẫn tốn RAM, có thể có lag |
| Cải thiện theo dõi COW và cgroup | Phát hiện sớm rủi ro | Không tự cấp thêm RAM |

### 21.2. Phương án nào không đủ?

- **Chỉ đặt `vm.overcommit_memory=1`:** giúp giảm từ chối fork do heuristic, không cấp RAM vật lý.
- **Chỉ tăng `maxmemory`:** có thể làm tình hình tệ hơn.
- **Chỉ nhìn `used_memory`:** bỏ qua RSS, COW và child overhead.
- **Chỉ chuyển `BGSAVE` sang `SAVE`:** có thể làm Redis dừng phục vụ trong thời gian ghi snapshot.
- **Chỉ tắt RDB/AOF:** có thể mất tính khôi phục dữ liệu theo yêu cầu.
- **Chỉ tăng CPU:** nếu disk I/O/cgroup memory là nút thắt, CPU không đủ giải quyết.

## 22. Những hiểu lầm thường gặp

| Nhận định sai | Giải thích đúng |
| --- | --- |
| “Fork copy ngay 100% dataset” | Parent/child ban đầu chia sẻ nhiều page qua COW |
| “Không copy toàn dataset nên không cần RAM trống” | Ghi trong lúc child chạy có thể tạo nhiều private pages |
| “BGSAVE chạy nền nên không có latency” | `fork()` có thể tạo một khoảng pause, đĩa và COW vẫn tốn tài nguyên |
| “COW tăng theo số byte field vừa ghi” | COW theo **page bị sửa**, phụ thuộc allocator và layout |
| “Tổng parent RSS + child RSS là RAM thực dùng” | Hai RSS đếm chồng shared pages; nên xét PSS/private/cgroup |
| “`used_memory` bằng RSS” | Redis allocator memory khác OS resident memory |
| “`maxmemory` đảm bảo không OOM” | COW, buffers, child và OS overhead có thể vượt budget |
| “AOF everysec sẽ fork mỗi giây” | Fsync/appending khác `BGREWRITEAOF` |
| “RDB lỗi chỉ có thể do thiếu RAM” | Có thể do fork, disk, filesystem, permission, I/O |
| “`vm.overcommit_memory=1` là tăng gấp đôi RAM” | Chỉ đổi heuristic cấp phát/commit, không tạo RAM |
| “THP luôn giúp Redis nhanh hơn” | THP có thể gây spike sau fork với COW |
| “Xóa key khi save luôn giảm memory ngay” | Xóa cũng có thể làm COW tăng; allocator có thể giữ RSS |
| “BGSAVE trả OK nghĩa backup đã sẵn sàng” | Cần xem trạng thái child sau khi hoàn tất và thử restore |
| “Tắt persistence là fix hiệu năng vô hại” | Có thể làm mất khả năng khôi phục và tăng RPO |
| “Chuyển snapshot sang replica hết chi phí” | Replica cũng fork/COW và có thể lag |

## 23. Bài tập thực hành và câu hỏi kiểm tra

### Bài 1 — Vai trò child

**Câu hỏi:** Sau `BGSAVE`, vì sao parent vẫn tiếp tục nhận `SET` mà child có thể ghi một snapshot nhất quán?

**Đáp án:** Child giữ ảnh bộ nhớ gần thời điểm fork. Khi parent sửa page dùng chung, OS dùng COW để child vẫn thấy nội dung cũ.

### Bài 2 — Bộ nhớ ngay sau fork

Redis parent có RSS 6 GiB. Ngay sau fork, child cũng hiển thị RSS gần 6 GiB. Có thể kết luận Redis lập tức tiêu thụ thêm đúng 6 GiB RAM vật lý không?

**Đáp án:** Không. RSS của hai process có thể cùng đếm những page đang chia sẻ; cần xem private pages/PSS/cgroup.

### Bài 3 — COW theo page

Một lệnh sửa 8 byte trong page 4 KiB đang được parent và child chia sẻ. Chi phí COW có thể tương ứng 8 byte hay một page?

**Đáp án:** Thường là tách một **page** 4 KiB, không chỉ 8 byte, nếu cần giữ cả hai phiên bản.

### Bài 4 — Thời gian fork

`latest_fork_usec:35000` nghĩa là bao nhiêu millisecond?

**Đáp án:** `35 ms` vì 35.000 microseconds / 1.000 = 35 ms.

### Bài 5 — AOF

`appendfsync everysec` có khiến Redis fork mỗi giây để ghi AOF không?

**Đáp án:** Không. Fsync/appending khác với background AOF rewrite; `BGREWRITEAOF` mới là thao tác thường dùng fork child.

### Bài 6 — COW peak

Hai môi trường có cùng 5 GiB dataset nhưng môi trường B chạy writes phân tán cao hơn nhiều trong lúc save. Vì sao COW của B có thể cao hơn?

**Đáp án:** B có nhiều khả năng sửa nhiều page chia sẻ khác nhau khi child còn sống, cần giữ thêm bản sao.

### Bài 7 — Disk chậm

Thời gian BGSAVE tăng từ 15 lên 120 giây và COW cũng tăng dù write QPS giữ nguyên. Giả thuyết hợp lý?

**Đáp án:** Storage chậm khiến child tồn tại lâu, parent có thêm thời gian sửa nhiều page. Cần đo disk latency và write churn.

### Bài 8 — Overcommit

`fork: Cannot allocate memory` xảy ra khi host còn một ít RAM trống và `vm.overcommit_memory=0`. Có nên kiểm tra setting overcommit không?

**Đáp án:** Có. Nhưng nếu sau đổi setting thực tế RAM vẫn không đủ cho COW, Redis có thể bị OOM; phải bổ sung sizing.

### Bài 9 — Container limit

Host có 64 GiB nhưng Redis container giới hạn 8 GiB. Vì sao Redis vẫn có thể OOM dù host còn 30 GiB trống?

**Đáp án:** Cgroup tính và giới hạn tài nguyên của container; bộ nhớ Redis parent/child và những page/buffer liên quan có thể chạm giới hạn 8 GiB.

### Bài 10 — Chọn metric

Cần xem độ trễ fork gần nhất và COW của RDB gần nhất. Nên xem field nào?

**Đáp án:** `latest_fork_usec` trong `INFO stats` và `rdb_last_cow_size` trong `INFO persistence`.

### Bài 11 — RSS vs used memory

`used_memory=3 GiB`, `used_memory_rss=5 GiB`, hiện không có child đang save. Có thể kết luận COW là 2 GiB không?

**Đáp án:** Không. Có thể do allocator fragmentation, memory giữ lại sau peak hoặc OS overhead; phải xem các chỉ số allocator và trạng thái fork.

### Bài 12 — BGSAVE hoàn tất?

`BGSAVE` được chấp nhận, nhưng `rdb_bgsave_in_progress=1`. Có thể đánh dấu “snapshot đã hoàn thành” không?

**Đáp án:** Chưa. Phải chờ tác vụ kết thúc và kiểm tra `rdb_last_bgsave_status=ok`, thời điểm lưu và backup integrity.

### Bài 13 — RDB fail

Redis báo lỗi ghi RDB do disk full. Giải pháp đúng là tăng `vm.overcommit_memory` hay kiểm tra filesystem?

**Đáp án:** Kiểm tra filesystem/storage, quota, permission và đĩa trống trước; overcommit không giải quyết hết đĩa.

### Bài 14 — SAVE và BGSAVE

Đâu là trade-off khi thay `BGSAVE` bằng `SAVE`?

**Đáp án:** `SAVE` có thể không cần cùng tiến trình background fork, nhưng chặn phục vụ client trong lúc save; không nên thay thế trên production chỉ để tránh RAM COW mà chưa xét SLA.

### Bài 15 — Tính headroom

Giả sử parent RSS 7 GiB, COW peak dự kiến 2 GiB, overhead/buffers tăng thêm 0,5 GiB, hệ thống và safety margin 1 GiB. Nhu cầu RAM kế hoạch tối thiểu gần bao nhiêu?

**Đáp án:** Khoảng `10,5 GiB` theo mô hình cộng khoản chi phí. Nếu container chỉ 10 GiB, kế hoạch này không có đủ headroom.

### Bài 16 — Tính toán không double-count

Vì sao không cộng `RSS parent + RSS child + current_cow_size` thành “RAM Redis thật sử dụng”?

**Đáp án:** RSS parent/child cùng đếm trang shared, và COW đã góp phần vào các private pages được RSS phản ánh. Cộng như vậy có thể double-count đáng kể.

## 24. Checklist vận hành khi bật persistence

- [ ] Đã xác định chính sách RDB/AOF và **RPO/RTO** đáp ứng nhu cầu nghiệp vụ.
- [ ] Đã hiểu `BGSAVE` và `BGREWRITEAOF` có thể dùng child process qua fork/COW trên Unix.
- [ ] Đã phân biệt chi phí fork latency với thời gian child chạy và bộ nhớ COW.
- [ ] Đã xét parent RSS và peak, không chỉ `used_memory`/`maxmemory`.
- [ ] Đã đo `rdb_last_cow_size`, `aof_last_cow_size` ở giờ cao điểm và trong điều kiện đĩa chậm.
- [ ] Đã có RAM headroom cho COW, page tables, buffers, cgroup accounting và các process khác.
- [ ] Đã kiểm tra `vm.overcommit_memory`, THP và quyền thay đổi cấu hình trên host.
- [ ] Đã hiểu overcommit không cấp RAM thật và không bảo vệ khỏi OOM.
- [ ] Đã cấu hình `maxmemory` thấp hơn giới hạn memory vật lý/cgroup theo budget được đo.
- [ ] Đã cân nhắc Redis allocator/fragmentation, `used_memory_rss` và memory peak.
- [ ] Đã bảo đảm disk throughput và dung lượng trống đủ cho RDB/AOF temporary files.
- [ ] Đã quan sát `rdb_bgsave_in_progress`, `aof_rewrite_in_progress`, kết quả save/rewrite và thời gian thực hiện.
- [ ] Đã thu thập `latest_fork_usec`, client latency và các chỉ số OOM cgroup.
- [ ] Không dùng tổng RSS parent+child làm phép tính vật lý trực tiếp.
- [ ] Đã kiểm tra logic khi nhiều công việc background có thể xung đột hoặc phải chờ lịch.
- [ ] Đã có runbook cho fork failure, disk full, `MISCONF`, OOM kill và replication lag.
- [ ] Không tắt `stop-writes-on-bgsave-error` hoặc persistence tùy tiện chỉ để làm alert biến mất.
- [ ] Đã kiểm thử save trên tải read-heavy/write-heavy đại diện, tránh chỉ benchmark lúc yên tĩnh.
- [ ] Đã phân quyền chạy `BGSAVE`/`BGREWRITEAOF` và thay cấu hình qua ACL/quy trình quản trị.
- [ ] Đã thử **restore** bản RDB/AOF ở môi trường cô lập, không chỉ tin trạng thái `ok`.
- [ ] Với Redis Cluster hoặc replicas, đã đánh giá mỗi node cần headroom và chiến lược backup riêng.
- [ ] Đã ghi rõ giới hạn mất dữ liệu có thể chấp nhận, kể cả khi backup/replication thất bại.

**Ghi nhớ:** Redis dùng `fork()` để tạo process con lưu RDB hoặc rewrite AOF trong khi parent tiếp tục nhận request. **Copy-on-write** tránh copy toàn bộ dataset ngay lúc fork, nhưng **không xóa nhu cầu RAM dự phòng**: những page parent sửa khi child còn đọc snapshot phải được giữ thành các phiên bản riêng. Khi vận hành, cần đo đồng thời **RSS, COW peak, fork latency, save duration, disk I/O và giới hạn cgroup**. `maxmemory`, overcommit và việc chạy tác vụ nền không thể thay thế capacity planning, theo dõi độ tin cậy và thử khôi phục dữ liệu.

## Tài liệu tham khảo

- [Redis — Persistence: RDB snapshot, AOF rewrite, copy-on-write và multi-part AOF](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis — BGSAVE: save trong nền và tùy chọn SCHEDULE](https://redis.io/docs/latest/commands/bgsave/)
- [Redis — BGREWRITEAOF: rewrite log trong nền](https://redis.io/docs/latest/commands/bgrewriteaof/)
- [Redis — INFO: memory, persistence, stats và các trường COW](https://redis.io/docs/latest/commands/info/)
- [Redis — MEMORY STATS: allocator, fragmentation và overhead](https://redis.io/docs/latest/commands/memory-stats/)
- [Redis — Diagnosing latency: fork và Transparent Huge Pages](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)
- [Redis — Memory optimization: RSS, allocator và maxmemory](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/)
- [Redis — Administration: RAM headroom khi BGSAVE/AOF rewrite](https://redis.io/docs/latest/operate/oss_and_stack/management/admin/)
- [Redis — FAQ: fork Cannot allocate memory và overcommit](https://redis.io/docs/latest/develop/get-started/faq/)
- [Redis — MISCONF: chẩn đoán lỗi RDB/AOF](https://redis.io/docs/latest/develop/reference/errors/common/misconf/)
