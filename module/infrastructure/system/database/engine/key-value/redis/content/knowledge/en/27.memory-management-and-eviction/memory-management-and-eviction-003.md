# maxmemory và phần bộ nhớ ngoài ngân sách dữ liệu

## 1. Tại sao maxmemory 1 GiB mà Redis vẫn có thể bị OOM?

Redis phục vụ cache, session, String, Hash, Set, Sorted Set, Streams và các bộ đếm trong RAM. Một người vận hành đặt:

~~~conf
maxmemory 1gb
maxmemory-policy allkeys-lru
~~~

Nhưng sau đó container Redis vẫn bị hệ điều hành kết thúc do hết bộ nhớ. Điều này không nhất thiết do Redis bỏ qua cấu hình. Cần phân biệt **ngưỡng dùng để ra quyết định thu hồi key**, **bộ nhớ Redis cấp phát**, **bộ nhớ cư trú của tiến trình**, và **giới hạn bộ nhớ của host hoặc container**.

Những khoản ngoài payload key/value có thể gồm metadata, client buffers, replication/AOF buffers, phân mảnh allocator, copy-on-write (CoW) khi BGSAVE hoặc AOF rewrite, các bộ đệm kernel và ứng dụng/sidecar khác.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Đọc và giải thích `maxmemory`, `used_memory`, `used_memory_dataset`, `used_memory_rss` và `mem_not_counted_for_evict`.
2. Phân biệt ngân sách eviction của Redis với RAM thực sự được OS/cgroup hạch toán.
3. Hiểu vì sao replication, AOF, client output buffers, fork/CoW và allocator fragmentation cần headroom riêng.
4. Chọn chính sách `maxmemory-policy` phù hợp cho cache/dữ liệu nghiệp vụ và hiểu lỗi `OOM command not allowed`.
5. Đọc `INFO memory`, `MEMORY STATS`, `CLIENT LIST` và metrics host để tìm nguyên nhân memory pressure.
6. Dự toán RAM cho standalone, primary/replica, Redis Cluster và container.
7. Thiết kế client Java Lettuce với bounded pipelines, TTL/value limits và retry có kiểm soát.
8. Thực hành đo memory trên lab mà không thay cấu hình Redis production.

## 2. Hai giới hạn khác nhau: eviction và OOM của hệ điều hành

**Câu hỏi A:** Redis có cần loại bớt key trước khi cho phép thao tác mới không? Đây là vai trò của `maxmemory` cùng `maxmemory-policy`.

**Câu hỏi B:** Linux có thể OOM-kill tiến trình Redis không? Đây là vấn đề tổng RAM thực tế: RSS, các vùng memory được cgroup hạch toán, CoW, page cache, kernel và các thành phần khác.

Một ví dụ giả định:

~~~text
Configured maxmemory = 1.00 GiB
Redis đang evict key khi gần ngưỡng.
Redis process RSS   = 1.35 GiB
Container RAM limit = 1.20 GiB

=> Container vẫn có thể bị OOM-kill.
~~~

Những số trên chỉ minh họa; không thể suy từ hiệu số RSS và maxmemory rằng tất cả là AOF/replication. Cần phân tích memory accounting thực tế.

## 3. maxmemory thực sự kiểm soát điều gì?

~~~conf
maxmemory 1073741824
~~~

Giá trị trên bằng:

\[
1\,073\,741\,824\ \mathrm{bytes}=1\ \mathrm{GiB}.
\]

Khi ra quyết định eviction, Redis sử dụng mức memory đã được điều chỉnh theo các khoản được loại trừ. Mô hình giải thích gần đúng:

\[
M_{\mathrm{eviction}}
\approx
\texttt{used_memory}
-
\texttt{mem_not_counted_for_evict}.
\]

So sánh mức này với `maxmemory` giúp Redis quyết định có phải evict key hoặc từ chối một số thao tác. Đây **không phải bất đẳng thức cứng giới hạn RSS theo từng byte và mọi thời điểm**. Có thao tác tạo allocation tạm thời, burst buffer, những khoản loại trừ và thay đổi trong lúc xử lý.

### Không đồng nhất maxmemory với “dung lượng value”

- Key name, object headers, hash table, data structure encoding và TTL metadata tiêu thụ RAM.
- Redis cũng giữ trạng thái client và nhiều cấu trúc nội bộ khác.
- Một số buffer replication/AOF không tính trong ngân sách để tránh vòng phản hồi gây thêm eviction.
- `maxmemory 0` trên Redis 64-bit thông thường nghĩa là không đặt giới hạn eviction tại Redis, **không phải RAM vô hạn**; môi trường managed có thể áp policy riêng.

## 4. INFO memory và các trường cần đọc

Trên Redis có quyền quan sát:

~~~redis
INFO memory
~~~

| Trường | Ý nghĩa thực hành |
|---|---|
| `used_memory` | Byte Redis cấp phát theo allocator cho dữ liệu cùng overhead nhiều loại |
| `used_memory_human` | Dạng hiển thị dễ đọc của used_memory |
| `used_memory_dataset` | Phần Redis thống kê thuộc dataset sau khi trừ overhead theo nội bộ |
| `used_memory_overhead` | Một phần metadata/chi phí hệ thống nội bộ theo Redis |
| `used_memory_peak` | Đỉnh used_memory từng ghi nhận |
| `used_memory_rss` | Bộ nhớ cư trú do hệ điều hành báo cho process |
| `maxmemory` | Ngưỡng cấu hình phục vụ eviction |
| `maxmemory_policy` | Chính sách chọn key/từ chối thao tác khi memory pressure |
| `mem_not_counted_for_evict` | Byte được loại trừ khỏi phép hạch toán eviction |
| `mem_fragmentation_ratio` | Một ratio giúp quan sát fragmentation/overhead, không phải toàn bộ chẩn đoán |

Field và semantics chi tiết có thể thay đổi theo Redis version, allocator và bản phân phối. Không tự cộng các trường lên như những khoản độc lập tuyệt đối vì có trường là tổng và trường là thành phần.

### used_memory_dataset không phải payload trên wire

Một Hash có nhiều field nhỏ có overhead theo encoding. `used_memory_dataset` không bằng tổng độ dài JSON hoặc byte reply `HGETALL`, cũng không bảo đảm tất cả các byte đó đều có thể thu hồi tùy ý khi TTL/eviction policy giới hạn.

## 5. used_memory_rss và lý do RSS có thể cao hơn used_memory

~~~text
used_memory     = 820 MiB
used_memory_rss = 1100 MiB
chênh lệch      = 280 MiB
~~~

Chênh lệch có thể liên quan allocator fragmentation, page đã cấp nhưng chưa trả OS, code/stack hoặc thành phần RSS khác không nằm cùng cách hạch toán. `used_memory` có thể giảm sau khi xóa hàng loạt key mà RSS chưa giảm tương ứng, vì allocator tái sử dụng page và không giải phóng ngay.

**Không kết luận memory leak chỉ từ RSS > used_memory.** Hãy xem số byte tuyệt đối, xu hướng theo thời gian, heap/allocator stats, workload ghi/xóa và mức headroom cgroup.

## 6. Sơ đồ các lớp tiêu thụ RAM

~~~mermaid
flowchart TB
    H["Host / container memory limit"] --> P["Redis process + runtime"]
    H --> X["Fork child/CoW, OS, page cache, sidecars"]
    P --> A["used_memory - allocator accounting"]
    P --> R["RSS overhead / fragmentation / other"]
    A --> D["Dataset keys, values, metadata"]
    A --> B["Clients, replication, AOF and internal buffers"]
    B --> N["mem_not_counted_for_evict: selected exclusions"]
~~~

Các mũi tên cho biết quan hệ khái niệm, không phải phép cộng chính xác. Các vùng shared/private page có thể bị hạch toán theo quy tắc khác nhau giữa process, cgroup và host.

Redis eviction cố bảo vệ một phần bộ nhớ, còn hệ điều hành nhìn **mức charge toàn hệ thống**. Muốn tránh OOM phải thiết kế khoảng cách giữa hai lớp.

## 7. mem_not_counted_for_evict: vì sao có bộ nhớ bị trừ khi tính eviction?

Trong `INFO memory`:

~~~text
mem_not_counted_for_evict:...
~~~

Redis có thể không đưa một số buffer liên quan **replication và AOF** vào phép so sánh để evict key. Lý do: việc loại key tự nó có thể tạo thêm thay đổi cần được replication hoặc ghi vào AOF. Nếu mọi buffer liên quan khiến Redis tiếp tục evict nhiều key, hệ thống có thể rơi vào vòng phản hồi gây áp lực RAM.

~~~text
Memory gần ngưỡng
   -> Evict key
   -> Có thêm thông tin thay đổi gửi replica/AOF
   -> Buffer liên quan có thể tăng
   -> Nếu tất cả đều đẩy vào ngưỡng, có thể lại evict tiếp
~~~

Loại trừ một số khoản giúp hạn chế vòng phản hồi; **không làm RAM vật lý biến mất**.

### Những giới hạn của trường này

- `mem_not_counted_for_evict` phản ánh một phần bộ nhớ thực tế vẫn phải tính vào RAM headroom.
- Không giả định mọi client buffer, mọi module memory hoặc mọi fragmentation đều ở đây.
- Thành phần cụ thể có thể thay đổi theo phiên bản Redis và cách accounting buffer.
- Khi trường này tăng, giảm số key có thể không giải quyết nguyên nhân là replica/network/disk chậm.

## 8. Công thức sizing cần khoảng trống ngoài maxmemory

Một checklist ngân sách khái niệm:

\[
\begin{aligned}
M_{\mathrm{RAMLimit}}\gtrsim&
\ M_{\mathrm{maxmemory}}\\
&+M_{\mathrm{buffers\ excluded}}\\
&+M_{\mathrm{RSS\ overhead/fragmentation}}\\
&+M_{\mathrm{fork/CoW\ headroom}}\\
&+M_{\mathrm{OS/other}}+M_{\mathrm{safety}}.
\end{aligned}
\]

Đây **không phải đẳng thức accounting chính thức**, bởi nhiều trường có thể chồng lấn và ở các lớp đo khác nhau. Mục đích là không quên các khoản còn lại khi chọn maxmemory.

Ví dụ container có RAM limit 4 GiB nhưng đặt maxmemory 3,7 GiB: khoảng headroom nominal chưa tới 0,3 GiB, có thể không chịu nổi write-heavy BGSAVE hoặc client response burst. Cách tốt hơn là:

1. Đo `used_memory` và `mem_not_counted_for_evict` trên tải giống thật.
2. Đo RSS/cgroup memory charge lúc bình thường và lúc BGSAVE/AOF rewrite.
3. Đo replication reconnect, slow clients và traffic spike.
4. Dự trữ headroom có tính tới mức cao nhất đã quan sát và safety margin.
5. Benchmark lại sau khi tăng dataset, đổi Redis version hoặc thay persistence.

Không đưa một tỷ lệ “luôn để 20%” thành định luật: workload với dataset lớn và CoW cao có thể cần headroom lớn hơn; cache read-heavy nhỏ có thể có profile khác.

## 9. Replication backlog và client replication chậm

Primary ghi dữ liệu liên tục; replica nhận replication stream. Khi replica bị chậm hoặc network có vấn đề, các buffer/queue liên quan replication và backlog có thể chiếm RAM:

~~~text
Java writes -> Primary
                  +--> Replica A (theo kịp)
                  +--> Replica B (chậm)
                  +--> Replication backlog (để hỗ trợ PSYNC)
~~~

Redis có giới hạn và chính sách xử lý client/replica không theo kịp; **không có bảo đảm giữ buffer vô hạn**.

~~~conf
repl-backlog-size 64mb
~~~

Backlog lớn giúp tăng cơ hội **partial synchronization** sau mất link, nhưng có chi phí RAM. Redis 7+ có những thay đổi về cách dùng/chia sẻ buffer replication; tránh cộng trùng bộ nhớ backlog vào các trường đã tính nó.

### Ví dụ theo tốc độ replication

Nếu stream trung bình 20 MiB/s, một replica mất link 10 giây có gap khoảng 200 MiB nội dung truyền. Điều đó **không có nghĩa Redis chắc chắn giữ 200 MiB ở một output buffer**; nó là số liệu sơ bộ để đánh giá backlog, PSYNC, link bandwidth và headroom.

## 10. AOF buffers và fsync chậm

~~~conf
appendonly yes
appendfsync everysec
~~~

AOF ghi thao tác để phục hồi dataset. Đường đi dữ liệu:

~~~text
Redis AOF buffers -> filesystem/OS page cache -> storage/fsync
~~~

Nếu disk chậm, fsync hoặc rewrite bị trì hoãn, I/O và memory pressure có thể gia tăng. Một số buffer liên quan AOF nằm ngoài phép hạch toán eviction; bộ nhớ kernel page cache không nhất thiết xuất hiện trong `used_memory` của Redis.

### Phân biệt rủi ro

- `appendfsync everysec` là lựa chọn đánh đổi durability/I/O, không giới hạn cứng rằng luôn chỉ giữ đúng một giây buffer.
- `BGREWRITEAOF` có thể làm phát sinh child process, copy-on-write và nhiều I/O.
- `mem_not_counted_for_evict` tăng không chứng minh toàn bộ do AOF; phải xem replication và các trường memory liên quan.
- `INFO persistence`, latency fsync và disk metrics giúp chẩn đoán nguyên nhân.

Không giải quyết disk saturation bằng retry không giới hạn từ Java hoặc chỉ nâng `maxmemory`.

## 11. Client output buffers cũng có thể lớn

Ứng dụng Java gửi pipeline:

~~~text
1000 GET, mỗi key trả 64 KiB
~~~

Chỉ riêng payload reply:

\[
1000\times64\ \mathrm{KiB}=62.5\ \mathrm{MiB}.
\]

Nếu Java nhận/giải mã chậm, Redis có thể phải giữ một số reply trong client output buffers. Tương tự, producer gửi nhanh hơn Redis xử lý có thể tạo input/query buffers và hàng đợi ở client.

Các thành phần liên quan:

- Redis query/input buffers và output buffers.
- Netty/TCP send-receive buffers trong Java client.
- Futures, decoded String/byte[], parsed JSON/DTO trong JVM.
- Pub/Sub fan-out tới nhiều subscriber đang đọc chậm.

**Không giả định tất cả client buffers được loại khỏi eviction accounting.** Phải xem phạm vi thống kê và giới hạn tương ứng của phiên bản Redis, đồng thời đặt backpressure ở ứng dụng.

## 12. CLIENT LIST và INFO clients giúp tìm client gây áp lực

~~~redis
CLIENT LIST
INFO clients
~~~

| Trường phổ biến | Gợi ý chẩn đoán |
|---|---|
| `omem` | Output buffer memory của client |
| `obl` | Output buffer length theo cách Redis thống kê |
| `oll` | Số phần tử output buffer list ở phiên bản liên quan |
| `qbuf` | Query/input buffer memory |
| `age` | Tuổi của connection |
| `idle` | Khoảng idle |
| `cmd` | Lệnh gần đây |
| `name` | Tên connection nếu được đặt |

Một client có `omem` tăng bất thường có thể là subscriber Pub/Sub chậm, pipeline GET trả dữ liệu lớn hoặc kết nối gặp network backpressure. Đừng vội kết luận tăng `maxmemory` sẽ chữa được.

Khi lấy `CLIENT LIST` production, hạn chế chia sẻ IP/hostname hoặc metadata nhạy cảm. Một số lệnh quan sát có thể bị ACL/managed service giới hạn.

## 13. Giới hạn client buffers và client memory

Redis có cơ chế bảo vệ tài nguyên cho các kết nối:

~~~redis
CONFIG GET client-output-buffer-limit
CONFIG GET maxmemory-clients
~~~

Tùy version, `client-output-buffer-limit` cho phép cấu hình hard/soft output buffer limits theo loại client. Khi client quá chậm và vượt ngưỡng phù hợp, Redis có thể **đóng kết nối** để giảm áp lực RAM.

Các Redis version hỗ trợ `maxmemory-clients` còn có cơ chế kiểm soát **tổng bộ nhớ dành cho client connections**; nếu vượt giới hạn, Redis có thể thực hiện *client eviction*, tức ngắt các client theo chính sách. Đây không phải loại bỏ các key cache.

| Cơ chế | Đối tượng chịu ảnh hưởng | Mục tiêu |
|---|---|---|
| `maxmemory` + policy | Key đủ điều kiện hoặc từ chối thao tác gây tăng RAM | Ngân sách eviction của Redis |
| `client-output-buffer-limit` | Connection có output buffer quá lớn | Bảo vệ RAM khỏi client đọc chậm |
| `maxmemory-clients` | Client connections | Giới hạn memory client ở version hỗ trợ |
| Cgroup/host OOM | Tiến trình/container | Bảo vệ bộ nhớ toàn hệ điều hành |

**Đừng biến giới hạn output buffer thành backpressure duy nhất**: việc ngắt kết nối hàng loạt có thể làm ứng dụng retry, tăng tải và phát sinh unknown outcome. Ứng dụng phải giới hạn command in-flight và byte trả về ngay từ nguồn.

## 14. BGSAVE và BGREWRITEAOF gây copy-on-write (CoW)

Khi Redis fork child để tạo RDB snapshot hoặc AOF rewrite, OS có thể chia sẻ nhiều memory pages giữa parent và child theo CoW. Parent vẫn nhận write; những page nó sửa trong lúc child cần trạng thái cũ có thể bị copy, tăng RAM vật lý.

~~~mermaid
flowchart TD
  A["Redis parent: data in RAM"] --> F["fork child"]
  F --> B["RDB snapshot / AOF rewrite"]
  A --> W["Writes tiếp tục"]
  W --> C["Copy-on-write: private pages tăng"]
  C --> M["RAM/cgroup pressure"]
  B --> D["Disk I/O"]
~~~

Đó là lý do giới hạn `maxmemory` **không kiểm soát trực tiếp mức RAM tăng do CoW**. Một hệ có used_memory khá ổn định vẫn có thể chạm cgroup limit khi snapshot/write load tăng.

Theo dõi:

~~~redis
INFO persistence
~~~

Các phiên bản có thể báo `rdb_last_cow_size`, `aof_last_cow_size` hoặc `current_cow_size`. Không nhất thiết mọi field đều xuất hiện trong môi trường cụ thể.

## 15. CoW không phải cứ fork là nhân đôi toàn bộ dataset

Ví dụ dataset 5 GiB:

~~~text
BGSAVE bắt đầu.
Parent gần như chỉ đọc -> CoW có thể nhỏ.
Parent cập nhật nhiều vùng RAM -> CoW có thể tăng mạnh.
~~~

CoW phụ thuộc tốc độ ghi, các memory pages bị sửa, allocator, kích thước database, thời gian child hoạt động và cơ chế OS. Không dự toán CoW bằng cách nhân số key được sửa với độ dài value: một update rất nhỏ vẫn có thể làm cả memory page được copy.

Trong một bài kiểm thử capacity, phải đo **peak RAM charge trong BGSAVE/BGREWRITEAOF trên tải write-heavy**, không chỉ đo used_memory khi không có fork.

## 16. Allocator fragmentation khiến RSS khó giảm ngay

Redis thường dùng memory allocator như jemalloc, tùy build và hệ điều hành. Tạo/xóa nhiều objects kích thước khác nhau có thể để lại những vùng memory không trả ngay về OS, mặc dù Redis có thể tái sử dụng.

~~~text
Tạo 1 triệu key với kích thước thay đổi.
Xóa một phần key xen kẽ.
used_memory giảm.
used_memory_rss giảm ít hoặc giảm chậm.
~~~

Kiểm tra:

~~~redis
INFO memory
MEMORY STATS
~~~

Một số chỉ số có thể gồm `allocator_frag_ratio`, `allocator_rss_ratio`, `mem_fragmentation_ratio` và `rss_overhead_ratio`.

### Không đọc ratio một cách máy móc

Khi dataset rất nhỏ, vài MiB overhead cố định có thể tạo fragmentation ratio cao nhưng không phải vấn đề. Ngược lại, chênh lệch vài GiB giữa RSS và used_memory có thể rất đáng lo dù ratio chưa vượt một ngưỡng cảnh báo chung.

Đánh giá **byte tuyệt đối + xu hướng + memory limit + workload**, không chỉ một tỷ số.

## 17. Active defragmentation và MEMORY PURGE

Tùy Redis build/version và allocator, một số hệ hỗ trợ active defragmentation:

~~~redis
CONFIG GET activedefrag
MEMORY DOCTOR
~~~

Với allocator hỗ trợ, `MEMORY PURGE` có thể yêu cầu allocator cố gắng trả memory không dùng về OS:

~~~redis
MEMORY PURGE
~~~

Tuy nhiên:

- Không có cam kết `MEMORY PURGE` sẽ giảm RSS bằng một con số nhất định.
- Active defrag tốn CPU và có thể ảnh hưởng latency.
- Các thao tác này không giải quyết CoW quá cao, client output buffer đang tăng, disk fsync bị kẹt hay dataset thực sự quá lớn.
- Không bật/tăng cấu hình defrag hoặc chạy tác vụ sửa memory trên production nếu chưa hiểu version, allocator và tải.

## 18. Kernel, page cache và các tiến trình khác

Ngoài Redis allocator và RSS, một server có thể tiêu thụ RAM vì:

- Linux kernel networking buffers.
- Filesystem page cache khi đọc/ghi AOF/RDB.
- OS/kernel overhead, cgroup bookkeeping.
- Log collector, metrics exporter, sidecar, agent.
- Những tiến trình khác trên host.

Không tự cộng mọi trường RSS/cache thành một tổng như những khoản hoàn toàn độc lập: hạch toán shared pages và reclaimable cache có quy tắc riêng. Nhưng khi sizing, phải theo dõi memory pressure ở **cấp container và host**, không chỉ lệnh `INFO memory`.

### Redis eviction không thay thế OOM protection của OS

~~~text
Redis maxmemory/eviction
     |
     +-- client buffers limits + ứng dụng backpressure
     |
     +-- headroom cho fragmentation/CoW/page cache
     |
     +-- cgroup/host OOM: hàng rào cuối, không phải cơ chế điều tiết chính
~~~

Nếu `maxmemory` sát giới hạn RAM container, Redis có thể bị kết thúc trước khi cơ chế eviction kịp ổn định tình hình.

## 19. Redis Cluster: maxmemory là giới hạn trên từng node

Với Cluster ba primary:

~~~text
Primary A: maxmemory 2 GiB
Primary B: maxmemory 2 GiB
Primary C: maxmemory 2 GiB
~~~

Không đồng nghĩa cluster có thể lưu an toàn đúng 6 GiB payload, bởi mỗi node có chi phí dữ liệu/overhead riêng, primary có thể lệch số key, hash tags gây hot slot, và mỗi instance có memory limit độc lập.

Một primary hết ngân sách sớm khi hai primary khác dư RAM vẫn có thể evict key của **chính nó** hoặc báo OOM. Redis không tự chuyển ngẫu nhiên một key trong một slot sang primary khác vì RAM A đầy. Muốn thay phân bố load phải **reshard slot hoặc thay key schema** theo quy trình có kiểm soát.

### Replica không phải dung lượng dữ liệu logic bổ sung

Replica giữ một bản sao cho HA, không tạo một tập slot độc lập có thể cộng vào capacity của primaries. Nhưng khi tính **phần cứng**, RAM cho replicas, replication buffers, persistence và headroom cần tính đầy đủ.

## 20. Replica và maxmemory cần xem chính sách riêng

Trong các Redis version/config phù hợp:

~~~conf
replica-ignore-maxmemory yes
~~~

Replica thường không chủ động thực hiện eviction riêng do `maxmemory` khi đang theo primary, để tránh trạng thái replica lệch khỏi primary. Điều đó **không bảo vệ** replica khỏi Linux OOM-kill khi dataset hoặc full sync vượt RAM thật.

Vì vậy:

- Cấp RAM replica đủ cho dataset tương đương primary, buffers, persistence và sync.
- Theo dõi `INFO memory` / `INFO replication` trên **từng replica**.
- Tránh để replica memory limit quá nhỏ chỉ vì không trực tiếp nhận API writes.
- Kiểm tra hành vi config theo Redis version/managed service; không giả định mọi sản phẩm áp cùng policy.

## 21. Khi gần maxmemory, Redis xử lý thao tác ghi thế nào?

Ở mức khái niệm:

~~~mermaid
flowchart TD
  A["Command có thể tăng bộ nhớ"] --> B{"Mức eviction-accounted gần/vượt maxmemory?"}
  B -->|"Không"| C["Thực hiện bình thường"]
  B -->|"Có"| D{"Chính sách cho phép evict key đủ điều kiện?"}
  D -->|"Có"| E["Chọn và evict candidate"]
  E --> F{"Thu hồi đủ theo xử lý Redis?"}
  F -->|"Có"| C
  F -->|"Không"| G["Một số write có thể bị từ chối/OOM"]
  D -->|"Không"| G
~~~

Đây là mô hình giáo dục: Redis kiểm tra bộ nhớ theo thời điểm/loại lệnh và có nhiều chi tiết nội bộ. Không phải mọi command đều nhất thiết thất bại khi memory cao: nhiều lệnh đọc hay lệnh giúp giảm memory vẫn có thể chạy; lệnh nào bị chặn còn tùy implementation/version và command flags.

### maxmemory không phải quota từng tenant

Nếu nhiều tenant dùng chung Redis, một tenant ghi dồn có thể khiến key của tenant khác bị evict trong policy `allkeys-*`. `maxmemory` là **ngân sách chung của instance**, không tự tạo quota bảo vệ từng namespace.

## 22. Các chính sách maxmemory-policy phổ biến

| Policy | Nhóm key ứng viên | Cách chọn gần đúng |
|---|---|---|
| `noeviction` | Không chủ động evict để nhường RAM | Từ chối một số thao tác cần cấp thêm memory |
| `allkeys-lru` | Mọi key đủ điều kiện | Ưu tiên gần đúng key ít được dùng gần đây |
| `allkeys-lfu` | Mọi key đủ điều kiện | Ưu tiên gần đúng key ít được truy cập thường xuyên |
| `allkeys-random` | Mọi key | Chọn ngẫu nhiên |
| `volatile-lru` | Key có TTL | LRU gần đúng trong nhóm có TTL |
| `volatile-lfu` | Key có TTL | LFU gần đúng trong nhóm có TTL |
| `volatile-random` | Key có TTL | Chọn ngẫu nhiên trong nhóm có TTL |
| `volatile-ttl` | Key có TTL | Ưu tiên key có thời gian hết hạn gần |

Danh sách phản ánh những chính sách Redis phổ biến; kiểm tra `CONFIG GET maxmemory-policy` và tài liệu version đang sử dụng vì Redis có thể mở rộng khả năng theo phiên bản.

**Eviction không phải expiration.** `EXPIRE` quyết định một key không còn hợp lệ theo deadline; eviction loại key vì memory pressure dù TTL chưa hết.

## 23. noeviction: phù hợp khi không được phép âm thầm mất key?

~~~conf
maxmemory 512mb
maxmemory-policy noeviction
~~~

Khi không còn ngân sách theo memory accounting, Redis không chọn key để evict nhằm giảm RAM cho lệnh ghi mới; những lệnh bị đánh dấu có thể cần thêm memory có thể trả lỗi kiểu:

~~~text
OOM command not allowed when used memory > 'maxmemory'.
~~~

Lỗi thực tế tùy phiên bản và command.

### Ưu điểm

- Không âm thầm loại các key còn hợp lệ để nhường RAM cho key khác.
- Hữu ích cho một số trạng thái cần kiểm soát sự từ chối ghi thay vì mất dữ liệu bất ngờ.

### Giới hạn

- Không bảo đảm Redis không bị OOM bởi OS vì RSS/CoW/buffers vẫn có thể tăng.
- Không có nghĩa mọi lệnh bị từ chối; read và một số thao tác khác còn có thể chạy.
- Không thay thế persistence, replication hoặc business transaction.
- Khi ứng dụng retry lỗi OOM vô hạn, hệ thống có thể bị request storm.

Thiết kế tốt phải báo lỗi đúng loại và dùng backpressure/circuit breaker, không coi `noeviction` là bảo hiểm tuyệt đối cho nguồn dữ liệu quan trọng.

## 24. allkeys và volatile: khác nhau ở tập ứng viên

~~~conf
maxmemory-policy allkeys-lru
~~~

Với nhóm `allkeys-*`, Redis có thể chọn từ **mọi key** trong phạm vi chính sách. Nếu vừa lưu cache có thể tái tạo vừa lưu state nghiệp vụ không nên mất, key state cũng có nguy cơ bị loại.

~~~conf
maxmemory-policy volatile-lru
~~~

Với nhóm `volatile-*`, chỉ những key **có TTL** mới là ứng viên. Key không có TTL có thể không bị chọn bởi policy này, nhưng:

- Nếu không có key có TTL đủ điều kiện, Redis có thể không evict được và trả OOM cho một số thao tác ghi.
- Key có TTL 24 giờ vẫn có thể bị evict **trước 24 giờ** khi memory pressure.
- Việc không có TTL không biến key thành durable trước process/OS crash.

### Đánh đổi thiết kế

Redis trộn cache và state quan trọng thường khó chọn eviction policy đúng cho cả hai. Có thể tách Redis instance/cluster theo loại dữ liệu và SLA thay vì đặt chung rồi dựa vào prefix key để “bảo vệ”.

## 25. LRU và LFU trong Redis là ước lượng, không phải thuật toán toàn cục tuyệt đối

Redis sử dụng những cơ chế gần đúng/sampling để chọn candidate cho LRU/LFU, thay vì nhất thiết sắp xếp mọi key theo một danh sách chính xác toàn cluster.

~~~conf
maxmemory-policy allkeys-lru
maxmemory-samples 5
~~~

Tăng `maxmemory-samples` có thể cải thiện chất lượng lựa chọn trong một số workload nhưng cũng làm tăng công việc CPU khi eviction. Tham số và thuật toán có thể khác theo phiên bản Redis.

### LRU so với LFU

- **LRU (Least Recently Used)** ưu tiên key ít truy cập gần đây; hợp cache có locality theo thời gian.
- **LFU (Least Frequently Used)** ưu tiên key có tần suất truy cập thấp theo thống kê/decay nội bộ; phù hợp khi có hot keys bền vững.
- **Random** có overhead lựa chọn đơn giản nhưng không tận dụng thông tin truy cập.
- **volatile-ttl** chú trọng thời gian hết hạn của nhóm có TTL, không phải giá trị business.

LFU không bảo đảm đếm chính xác mọi lượt truy cập cho mỗi key; Redis dùng đại diện tần suất và decay để giữ overhead thấp.

## 26. Expiration và eviction phát sự kiện khác nhau

Redis có thể loại một key vì:

1. **Expiration:** key đã quá deadline `EXPIRE`/`PEXPIRE`/`SET EX`.
2. **Eviction:** Redis cần giải phóng memory theo `maxmemory-policy`.
3. **Application deletion:** `DEL`/`UNLINK` hoặc thao tác khác.

Nếu bật keyspace notifications phù hợp, các nguyên nhân có event riêng:

~~~text
expired -> Redis xóa key do TTL
evicted -> Redis thu hồi key do memory pressure
del     -> thao tác xóa key tương ứng
~~~

Một cache có TTL 10 phút **không hứa** key tồn tại đủ 10 phút: với eviction policy, key có thể bị loại chỉ sau 2 giây do áp lực RAM. Vì vậy code cache-aside luôn phải xử lý **cache miss**, không được coi TTL là cam kết dữ liệu sẽ có mặt.

## 27. Eviction tạo thêm tải: không chỉ giải phóng RAM

Khi Redis chọn một key để evict, nó phải xử lý việc loại bỏ dữ liệu. Với workload có persistence/replication, thay đổi keyspace liên quan có thể khiến Redis phát sinh công việc bổ sung. Redis còn có thể phát `evicted` notification nếu keyspace notifications được bật tương ứng.

Những hệ quả có thể thấy:

- Chỉ số `evicted_keys` tăng.
- Cache hit ratio giảm; database nguồn nhận thêm cache miss.
- CPU tăng vì cấp phát/xóa và chọn key.
- Network/AOF/replication chịu thêm thay đổi.
- Nếu cache miss tạo lại dữ liệu nhanh, **cache churn** khiến nhiều key được thêm rồi lại evict.

### Vòng lặp cache churn

~~~text
Tải ứng dụng tăng
    -> Redis gần maxmemory
    -> Evict hot/warm keys
    -> Cache misses tăng
    -> Client đọc database và SET cache trở lại
    -> Memory pressure tiếp tục
~~~

Giải pháp không nhất thiết là thay `allkeys-lru` bằng `allkeys-lfu` ngay lập tức. Trước hết cần đo hit rate, working set, payload size, TTL, hot keys và tổng memory headroom.

## 28. MEMORY USAGE: chi phí một key không bằng độ dài value

Trên lab:

~~~redis
SET lab:mem:small abc
MEMORY USAGE lab:mem:small
STRLEN lab:mem:small
~~~

`STRLEN` phản ánh độ dài String value theo byte; `MEMORY USAGE` ước tính số byte RAM của **key và value/cấu trúc dữ liệu liên quan** theo hạch toán Redis. Kết quả thường khác vì metadata, encoding, allocator và bố trí object.

Với cấu trúc lớn:

~~~redis
HSET lab:mem:hash name An city Hue
MEMORY USAGE lab:mem:hash
OBJECT ENCODING lab:mem:hash
~~~

Lệnh `MEMORY USAGE` có tham số `SAMPLES` hữu ích với nested structures:

~~~redis
MEMORY USAGE lab:mem:hash SAMPLES 0
~~~

Ở những kiểu cấu trúc được hỗ trợ, `SAMPLES 0` yêu cầu lấy mẫu đầy đủ thay vì giới hạn mẫu; chi phí chạy có thể cao với key lớn. **Không** dùng `MEMORY USAGE ... SAMPLES 0` cho mọi request online trên hệ production tải nặng.

### Bộ nhớ của một key có thể thay đổi phi tuyến

Một Hash có thể thay đổi internal encoding khi vượt ngưỡng kích thước/độ dài field; một Set/Sorted Set cũng có encoding và overhead khác nhau theo quy mô. Do đó đừng tính capacity bằng cách lấy đúng số byte mẫu của một key nhỏ rồi nhân lên vô hạn.

## 29. MEMORY STATS, MEMORY DOCTOR và chỉ số phụ trợ

Ngoài `INFO memory`, Redis có:

~~~redis
MEMORY STATS
MEMORY DOCTOR
~~~

`MEMORY STATS` cung cấp nhiều chỉ số phân rã hơn, có thể liên quan:

- Memory overhead theo cấu trúc dữ liệu nội bộ.
- Memory của clients.
- Memory của replication hoặc AOF buffers.
- Dataset bytes, fragmentation và allocator.
- Overhead dành cho keyspace metadata.

`MEMORY DOCTOR` cung cấp nhận xét chẩn đoán dựa trên các heuristic; nó **không phải một công cụ chứng minh memory leak hoặc tự sửa cấu hình**.

### Cách đọc có kiểm chứng

1. Ghi Redis version và allocator.
2. Lấy snapshot metrics ở trạng thái ổn định.
3. Lấy lại khi memory tăng hoặc xuất hiện OOM.
4. So sánh sự thay đổi theo cùng workload/time window.
5. Đối chiếu với RSS/cgroup, client buffers, CoW và replication lag.

Không cộng mọi trường `MEMORY STATS` theo giả định chúng không trùng lặp; một số chỉ số là tổng hoặc subset.

## 30. Ví dụ ngân sách RAM theo lớp cho một instance Redis

Giả sử một Redis primary có container limit **8 GiB**. Đội vận hành đo trên workload gần production:

| Khoản cần dự trù | Giá trị giả định |
|---|---:|
| `maxmemory` dự kiến | 5,0 GiB |
| Đỉnh buffers ngoài eviction accounting | 0,5 GiB |
| RSS overhead/fragmentation so với allocator | 0,7 GiB |
| Headroom cho fork/CoW trong BGSAVE | 1,0 GiB |
| Dự phòng khác ở container/host | 0,5 GiB |
| Tổng ngân sách sơ bộ | **7,7 GiB** |

Phần trống:

\[
8.0-7.7=0.3\text{ GiB}.
\]

Đây là **bài toán capacity giả lập**, không phải cấu hình mặc định hoặc kết quả đo ở một Redis thật. Một số số đo có thể chồng lấn theo thời điểm và cách accounting. Mục tiêu là tách các rủi ro thành **ngân sách có thể kiểm tra** thay vì đặt `maxmemory 7.9gb` chỉ vì container có 8 GiB.

### Điều gì nếu workload thay đổi?

Nếu write throughput tăng gấp ba, CoW và replication buffer peaks có thể thay đổi nhiều hơn tỷ lệ tăng số key. Nếu client triển khai pipeline GET lớn, output buffers cũng có thể tăng đột ngột. Vì vậy sizing cần lấy **peak và stress test**, không chỉ số đo lúc không có traffic.

## 31. Ví dụ: used_memory dưới maxmemory nhưng RSS vượt giới hạn

Giả sử trên một instance:

~~~text
maxmemory                 = 4,000 MiB
used_memory               = 3,600 MiB
mem_not_counted_for_evict =   300 MiB
used_memory_rss           = 4,700 MiB
container limit           = 4,500 MiB
~~~

Mức memory eviction theo công thức gần đúng:

\[
3600-300=3300\text{ MiB}<4000\text{ MiB}.
\]

**Redis có thể chưa thấy cần evict**, nhưng RSS đã lớn hơn giới hạn container giả định. Lý do có thể gồm fragmentation, bộ nhớ vùng khác hoặc hệ thống đã trải qua áp lực memory; đây là ví dụ để giải thích cách các thước đo khác nhau.

### Hướng điều tra

1. Đọc `INFO memory` và `MEMORY STATS` để phân tách allocator/data/buffers.
2. Kiểm tra `CLIENT LIST` xem output buffers có tăng không.
3. Kiểm tra `INFO persistence` có BGSAVE/AOF rewrite và CoW peak không.
4. Kiểm tra `INFO replication` xem replica link lag và backlog.
5. Quan sát cgroup memory charge và OOM events.
6. Đánh giá có nên giảm `maxmemory`, điều chỉnh buffers, tối ưu workload hay tăng RAM.

**Không đổi `maxmemory` liên tục để ép RSS giảm ngay**; điều đó có thể gây eviction storm mà không giải quyết fragmentation hoặc buffer chậm.

## 32. Ví dụ: vượt maxmemory nhưng không có key để evict

Giả sử:

~~~conf
maxmemory 256mb
maxmemory-policy volatile-lru
~~~

Ứng dụng chỉ lưu key không có TTL:

~~~redis
SET lab:mem:persistent:1 data
SET lab:mem:persistent:2 data
~~~

Khi memory vượt ngưỡng, `volatile-lru` chỉ xét key **có TTL**, vì vậy không có ứng viên hợp lệ nếu mọi key đều không expire. Redis có thể từ chối những lệnh ghi được đánh dấu cần thêm RAM.

### Giải pháp đúng phụ thuộc business

- Cache vốn có thể bị thu hồi: thêm TTL nhất quán hoặc chọn chính sách `allkeys-*` nếu mọi key đều có thể mất.
- Dữ liệu không được evict: tách instance, dùng `noeviction` với capacity/alerts, persistence/replication và nguồn có thẩm quyền.
- Dataset đã quá lớn: tăng RAM, giảm dữ liệu hoặc sửa data model.

**Không** đặt TTL giả cho dữ liệu cần bền chỉ để làm Redis có ứng viên eviction.

## 33. Ví dụ: maxmemory của Redis Cluster và hot slot

Giả sử ba primary, mỗi primary 2 GiB:

~~~text
Primary A: used_memory 1.95 GiB -> gần maxmemory
Primary B: used_memory 0.60 GiB
Primary C: used_memory 0.55 GiB
~~~

Nếu ứng dụng dùng hash tag:

~~~text
session:{all}:user1
session:{all}:user2
session:{all}:user3
~~~

thì tất cả key cùng tag có thể dồn vào một slot và một primary. Thêm replica không làm những write của slot được chia ra các primary khác.

### Lối ra

- Đổi key naming/hashing theo entity thay vì tag chung nếu không cần atomic multi-key.
- Reshard các slot khi phân phối key đủ rộng.
- Phân tách dữ liệu quá lớn, hot keys, hoặc cache theo mô hình sharding application phù hợp.
- Đo memory/CPU/ops theo **primary**, không chỉ tổng Cluster.

Một hoạt động “rebalance 16.384 slot đều số lượng” không bảo đảm RAM cân bằng nếu key sizes và hot slots không đồng nhất.

## 34. Redis maxmemory và TTL: mỗi cơ chế trả lời một câu hỏi

| Cơ chế | Câu hỏi | Có bảo đảm key tồn tại hết TTL? |
|---|---|---|
| `EXPIRE key 600` | Key sẽ trở nên không hợp lệ khi qua deadline nào? | Không, vì có thể DEL/evict trước |
| `maxmemory` | Khi gần ngưỡng, Redis xử lý memory pressure thế nào? | Không |
| `maxmemory-policy allkeys-lru` | Key nào có thể được chọn để evict? | Không |
| `PERSIST key` | Gỡ TTL khỏi key | Không chống eviction allkeys hoặc crash |
| RDB/AOF | Redis có thể phục hồi data nào sau restart? | Không ngăn cache miss/eviction trên runtime |
| Replication | Replica có thể đồng bộ từ primary không? | Không bảo đảm mọi write cuối trong failover |

Một key có TTL dài vẫn có thể bị loại sớm nếu evict theo memory policy. Một key không TTL vẫn có thể bị loại trong policy `allkeys-*`. Và một key không bị evict cũng có thể mất sau crash nếu persistence không phù hợp.

## 35. Chọn maxmemory-policy theo workload và SLA

### Cache-aside chỉ chứa dữ liệu tái tạo được

`allkeys-lru` hoặc `allkeys-lfu` thường là lựa chọn cần benchmark. Khi cache miss, ứng dụng đọc nguồn và nạp lại:

~~~text
GET cache:key
  -> miss
  -> read authoritative database
  -> SET cache:key EX ...
~~~

Cần chống cache stampede, giới hạn bytes mỗi value và đo hit rate.

### Session, rate limiter, idempotency markers

Đây là dữ liệu trạng thái dù nằm trong Redis; mất key sớm có thể ảnh hưởng bảo mật, quota hoặc xử lý trùng. **Không tự giả định evict là vô hại**. Có thể dùng Redis riêng, policy, TTL và business fallback phù hợp.

### Queue, Streams hoặc state không được tự ý biến mất

Evict key Streams/List/Sorted Set khi memory pressure có thể phá vỡ semantics của hàng đợi, nhất là khi app không có source-of-truth khác. Cân nhắc `noeviction`, giới hạn producer, persistence/durability và lưu trạng thái quan trọng ở hệ thống có transaction thích hợp.

Không giải quyết tất cả vấn đề với một policy duy nhất trên Redis hỗn hợp nhiều workload khác SLA.

## 36. Quan sát memory pressure trên ứng dụng Java

Một Java service có thể khiến Redis mất ổn định bằng:

- Pipeline `GET` khối lượng lớn nhưng không tiêu thụ response kịp.
- Gửi `SET` payload lớn hoặc JSON rất lớn.
- Tạo key tạm không TTL, khiến dataset tăng liên tục.
- Retry `SET`/`INCR` khi Redis trả OOM, tạo request storm.
- Dùng Pub/Sub với subscriber chậm và queue không giới hạn.
- Mỗi HTTP request tạo Redis connection mới rồi không đóng.
- Chạy script tạo nhiều objects hoặc trả response khổng lồ.

### Giới hạn ở nguồn

1. Hạn mức key/value size theo schema.
2. Giới hạn số lệnh, request/reply bytes và in-flight batches.
3. Dùng bounded queues và backpressure.
4. Giới hạn connections, timeouts và retry.
5. Đặt TTL có chủ đích cho cache; không gắn TTL tùy ý vào state quan trọng.
6. Tạo metrics về bytes/request, pending futures, cache hit/miss, OOM replies.

Một Redis được cấp nhiều RAM vẫn có thể bị tạo áp lực không kiểm soát nếu ứng dụng phát sinh dữ liệu nhanh hơn khả năng phục vụ.

## 37. Java Lettuce: đọc INFO memory để phân tích

Ví dụ Java 17+ dùng Lettuce trên Redis lab cục bộ:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.Map;

public final class RedisMemoryInfoDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            Map<String, String> info = redis.info("memory")
                .lines()
                .filter(line -> line.contains(":"))
                .map(line -> line.split(":", 2))
                .collect(
                    java.util.stream.Collectors.toMap(
                        parts -> parts[0],
                        parts -> parts[1].trim(),
                        (first, second) -> first
                    )
                );

            String[] keys = {
                "maxmemory",
                "maxmemory_policy",
                "used_memory",
                "used_memory_rss",
                "used_memory_dataset",
                "mem_not_counted_for_evict"
            };

            for (String key : keys) {
                System.out.println(key + "=" +
                    info.getOrDefault(key, "not exposed"));
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

Đây là ví dụ phân tích văn bản `INFO` để học cách đọc metrics. Trong production có thể dùng Redis exporter/telemetry library, xác nhận version và tránh parse text không cần thiết trên hot path. Không ghi các trường có thông tin nhạy cảm vào log công khai.

### Cách phân tích được khuyến nghị

Lưu ba khoảng thời gian: **normal**, **peak traffic**, **during BGSAVE/rewrite**. So sánh `mem_not_counted_for_evict`, RSS/used_memory và cgroup charge ở cùng thời điểm. Không dùng một snapshot INFO duy nhất để kết luận nguyên nhân OOM.

## 38. Java Lettuce: cache-aside có TTL và size guard

Ví dụ nghiệp vụ dữ liệu cache nhỏ:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.nio.charset.StandardCharsets;

public final class BoundedCacheWriteDemo {
    private static final int MAX_VALUE_BYTES = 16 * 1024;
    private static final int TTL_SECONDS = 300;

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String key = "lab:cache:product:42";
            String json = "{\"name\":\"Bàn làm việc\",\"inStock\":true}";

            int bytes = json.getBytes(StandardCharsets.UTF_8).length;
            if (bytes > MAX_VALUE_BYTES) {
                throw new IllegalArgumentException("Value too large");
            }

            // Chỉ là cache tái tạo được; EX kiểm soát TTL.
            String reply = redis.set(
                key, json, SetArgs.Builder.ex(TTL_SECONDS)
            );
            System.out.println(reply);

            String value = redis.get(key);
            System.out.println(value);
        } finally {
            client.shutdown();
        }
    }
}
~~~

### Những giới hạn của ví dụ

- Giới hạn byte được kiểm tra ở **tầng ghi này**, cần bảo đảm mọi writer dùng cùng schema.
- TTL không ngăn eviction sớm khi maxmemory policy cho phép.
- Redis `SET` thành công không mặc nhiên chứng minh AOF fsync hoặc replica durable.
- `SetArgs` API/cú pháp cần kiểm tra với Lettuce version dùng thực tế.
- Không tự retry vô hạn `SET` nếu server trả OOM; phải ghi telemetry và fallback phù hợp.
- Lab dùng String JSON nhỏ; production còn cần key limits, compression/tracing và phân loại dữ liệu có thẩm quyền.

## 39. Java: xử lý OOM reply và trạng thái không rõ

Có hai trường hợp cần phân biệt:

**Redis trả lỗi OOM rõ ràng:** câu lệnh cụ thể đã bị từ chối theo điều kiện memory policy. Java nên phân loại lỗi, không retry liên tục để gây tải.

**Java timeout/mất kết nối:** kết quả write có thể **không rõ**. Redis có thể đã thực hiện một phần việc trước khi connection lỗi. Retry `INCR`, `LPUSH`, `XADD *` hoặc script không idempotent có thể tạo side effect lặp.

Pseudocode:

~~~text
try:
    write(requestId, payload)
catch Redis OOM response:
    record memory-pressure metric
    backpressure / reject / route fallback as business policy
catch network timeout:
    reconcile outcome by requestId
    retry only if operation is idempotent or deduplicated
~~~

Đây không phải cú pháp API Lettuce trực tiếp; phải map vào exception hierarchy của client đang dùng. `maxmemory` là tín hiệu sức chứa, **không** thay thế idempotency và tính đúng đắn nghiệp vụ.

## 40. Đo used_memory, RSS và container memory đồng thời

Một benchmark đủ tốt có ba góc nhìn:

**Tại Redis:**

~~~redis
INFO memory
MEMORY STATS
INFO persistence
INFO replication
INFO stats
~~~

**Tại OS/container:** resident set size, cgroup memory usage/limit, OOM events, swap, page cache, memory pressure metrics.

**Tại Java:** số request/second, bytes/value, in-flight commands, pending futures, client timeouts, cache hit rate và Redis OOM errors.

### Vì sao Redis INFO không đủ?

`INFO memory` không thay thế toàn bộ số đo cgroup/OS và child process; một BGSAVE có thể làm tăng memory charge do CoW mà không hiện thành một mức tăng tương ứng trong `used_memory` parent.

### Vì sao OS RSS không đủ?

RSS không nói key nào chiếm nhiều RAM, hay buffer nào nằm ngoài eviction. Phải đối chiếu Redis stats, object encoding, clients và persistence state.

## 41. Alert nên theo ngưỡng nào?

Một bộ chỉ số hữu ích:

~~~text
redis_eviction_accounted_bytes ~= used_memory - mem_not_counted_for_evict
redis_maxmemory_bytes
redis_used_memory_bytes
redis_used_memory_rss_bytes
redis_mem_not_counted_for_evict_bytes
redis_allocator_fragmentation_bytes
redis_evicted_keys_total
redis_expired_keys_total
redis_rejected_write_errors_total
redis_connected_clients
redis_client_output_memory_bytes
redis_replication_backlog_bytes
redis_aof_delayed_fsync_total
redis_cow_memory_bytes
container_memory_usage_bytes
container_memory_limit_bytes
container_oom_events_total
~~~

Tên metric là **đề xuất**, không phải tên mặc định bắt buộc của Redis exporter. Đặt cảnh báo theo:

- Tỷ lệ bộ nhớ được tính eviction so với maxmemory.
- RSS/cgroup charge so với hard limit.
- **Tốc độ tăng** mem_not_counted_for_evict và client output buffers.
- CoW peak khi snapshot/rewrite.
- Eviction rate tăng cùng cache miss.
- OOM errors hoặc OOM kills.
- Replication lag/full resync và AOF fsync delays.

Một cảnh báo chỉ dựa vào `used_memory/maxmemory > 90%` có thể bỏ sót tình huống RSS/cgroup sắp hết và cũng có thể báo sai ý nghĩa khi memory excluded tăng.

## 42. Rủi ro dùng memory percent với maxmemory = 0

Nếu `maxmemory=0`, tính:

~~~text
used_memory / maxmemory
~~~

không có nghĩa; việc chia cho 0 làm phần trăm vô nghĩa hoặc gây lỗi.

Trong trường hợp không đặt Redis maxmemory, các ngưỡng vận hành phải dựa vào **RAM host/cgroup** và nhu cầu workload thực tế. Không coi một Redis không giới hạn maxmemory là hợp lý chỉ vì host vẫn còn vài GiB RAM tại một thời điểm.

### Nguyên tắc tốt

Dashboard phải thể hiện **đang có giới hạn maxmemory hay không**, rồi chọn cách tính metric thích hợp. Khi maxmemory là 0, cảnh báo theo cgroup/RSS, dự báo tăng trưởng và các bộ đệm liên quan; không hiển thị “0% Redis memory used” như thể hệ thống còn vô hạn capacity.

## 43. Thực hành A — đọc trạng thái memory trên Redis lab

Chạy trên **Redis thử nghiệm**, không tự thay đổi cấu hình production:

~~~redis
INFO memory
MEMORY STATS
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
~~~

**Ghi lại:**

1. `maxmemory` có phải 0 không?
2. `maxmemory_policy` là gì?
3. `used_memory` và `used_memory_rss` lệch bao nhiêu byte?
4. `mem_not_counted_for_evict` có được Redis version của bạn báo không?
5. Có đang chạy background save/AOF rewrite không?

**Đáp án:** phụ thuộc máy lab thực tế. Không được tự gán `mem_not_counted_for_evict=0` chỉ vì output không chứa field: cần xác minh version/metric schema. `maxmemory=0` trên Redis 64-bit thông thường nghĩa là không có Redis eviction cap, nhưng RAM host vẫn hữu hạn.

## 44. Thực hành B — tính memory được hạch toán cho eviction

Giả định:

~~~text
maxmemory                 = 1024 MiB
used_memory               = 1090 MiB
mem_not_counted_for_evict =  120 MiB
~~~

**Câu hỏi:** mức eviction-accounted gần đúng là bao nhiêu?

\[
1090-120=970\text{ MiB}.
\]

Vì `970 < 1024`, Redis có thể chưa cần eviction chỉ theo phép hạch toán này, dù `used_memory` đang lớn hơn maxmemory.

**Giới hạn đáp án:** đây là mô hình giải thích. Không suy RSS=1090 MiB, bởi `used_memory_rss` có thể khác. Việc Redis chính xác có evict ở một thời điểm còn phụ thuộc các cơ chế thực thi và phiên bản.

## 45. Thực hành C — tính khoảng trống RAM của container

Một container limit 2 GiB, các dự toán:

~~~text
maxmemory               = 1.50 GiB
peak excluded buffers   = 0.18 GiB
allocator/RSS headroom  = 0.16 GiB
CoW headroom            = 0.25 GiB
other/safety            = 0.12 GiB
~~~

**Câu hỏi:** tổng sơ bộ có vượt 2 GiB không?

\[
1.50+0.18+0.16+0.25+0.12=2.21\text{ GiB}.
\]

**Đáp án:** vượt **0,21 GiB** so với giới hạn theo giả định. Cần giảm data budget, giảm áp lực buffer/CoW hoặc cấp thêm memory; không hứa Redis sẽ tự evict để giải quyết tất cả khoản bên ngoài.

**Lưu ý:** số đo không nhất thiết cộng tuyến tính theo thời điểm. Dù vậy, bài toán minh họa việc phải tính những đỉnh có thể xảy ra đồng thời và tránh thiếu headroom.

## 46. Thực hành D — policy volatile nhưng key không có TTL

Đặt tình huống:

~~~conf
maxmemory 64mb
maxmemory-policy volatile-lru
~~~

Keyspace chỉ có các key không TTL:

~~~redis
SET lab:mem:never:1 value
SET lab:mem:never:2 value
TTL lab:mem:never:1
~~~

**Câu hỏi:** nếu memory pressure tăng và không có key TTL, `volatile-lru` có thể evict các key trên không?

**Đáp án:** không; key không TTL không nằm trong tập ứng viên của policy volatile. Một số lệnh ghi có thể bị từ chối OOM khi không thu hồi đủ. Đừng giải quyết bằng cách gắn TTL giả cho dữ liệu cần bảo tồn.

Nếu thử áp cấu hình trên lab thật, phải kiểm tra dataset và RAM cơ sở trước khi giảm maxmemory; không chạy test tạo hàng nghìn key trên một Redis khác phục vụ chung.

## 47. Thực hành E — phân biệt TTL expiration với eviction

Giả sử một key cache:

~~~redis
SET lab:cache:lesson:value hello EX 600
~~~

Sau 20 giây, Redis đang thiếu RAM và policy `allkeys-lru` quyết định loại key.

**Câu hỏi:**

1. Key có bắt buộc tồn tại 10 phút không?
2. Sự kiện tương ứng là `expired` hay `evicted` nếu notifications được bật?
3. Ứng dụng Java GET phải làm gì?

**Đáp án:** không; TTL là deadline tối đa về mặt hợp lệ, không phải thời gian lưu trữ tối thiểu. Vì key bị loại do memory pressure, sự kiện tương ứng là `evicted`. Ứng dụng cache-aside phải xử lý miss và đọc lại từ nguồn có thẩm quyền.

## 48. Thực hành F — vì sao DEL nhiều key không làm RSS giảm ngay

Trên lab:

1. Lấy `INFO memory` trước khi thêm dữ liệu mẫu.
2. Thêm một tập key có prefix `lab:memory:temp:`.
3. Quan sát `used_memory` và `used_memory_rss`.
4. Xóa **chỉ các key lab** theo danh sách/kiểm tra chính xác.
5. Đọc lại `INFO memory`.

**Câu hỏi:** nếu `used_memory` giảm nhưng RSS vẫn cao, có chắc Redis bị memory leak không?

**Đáp án:** không. Allocator có thể giữ pages để tái sử dụng, fragmentation và OS accounting có thể khiến RSS giảm chậm. Theo dõi lại theo thời gian, nhìn byte absolute, allocator stats và xem memory có được tái sử dụng trong workload sau đó không.

**Không** dùng `FLUSHALL` để làm sạch một lab nằm chung Redis với người khác; chỉ xóa key thuộc đúng prefix test do bạn sở hữu.

## 49. Thực hành G — nhận biết client output buffer tăng

Tình huống:

~~~text
Java gửi 2000 GET trong một pipeline.
Mỗi GET có reply 64 KiB.
Java bận GC/parse, nhận chậm.
~~~

Payload reply dự kiến:

\[
2000\times64\ \mathrm{KiB}=125\ \mathrm{MiB}.
\]

**Câu hỏi:** vì sao Redis có thể giữ thêm memory dù số key không đổi?

**Đáp án:** dữ liệu phản hồi có thể bị giữ trong output buffers/socket path khi client chậm, cộng thêm buffers/futures ở Java. Điều tra `CLIENT LIST` `omem`, `INFO clients` và queue/in-flight của client; áp giới hạn **reply bytes, count và concurrency**, không chỉ thay `maxmemory-policy`.

## 50. Thực hành H — replica chậm và mem_not_counted_for_evict

Tình huống giả định:

~~~text
Primary Redis có 2 replicas.
Replica B bị giảm băng thông.
Write throughput tăng mạnh.
mem_not_counted_for_evict tăng theo thời gian.
~~~

**Câu hỏi:**

1. Có thể kết luận toàn bộ byte tăng là do replica B không?
2. Giảm maxmemory có chắc giải quyết kết nối replica chậm?
3. Cần đo gì?

**Đáp án:** không thể kết luận nguyên nhân duy nhất từ một field. Kiểm tra `INFO replication`, `INFO memory`, `CLIENT LIST`, AOF/disk metrics, write throughput và network. Giảm maxmemory có thể tạo eviction churn; giải pháp gốc có thể là tăng băng thông, sửa link/replica, hạn chế producer hoặc thay replication topology.

## 51. Thực hành I — BGSAVE tăng CoW

Một Redis:

~~~text
Dataset lớn, write-heavy.
maxmemory = 3 GiB
container limit = 3.4 GiB
BGSAVE được kích hoạt.
~~~

**Câu hỏi:** vì sao dùng `used_memory` làm chỉ số duy nhất có thể bỏ sót nguy cơ?

**Đáp án:** fork child và copy-on-write có thể tăng lượng RAM thực tế trong lúc parent tiếp tục ghi. Phải đo peak memory ở cgroup/host và các chỉ số CoW/persistence, chừa headroom hoặc thay lịch hoạt động/volume và capacity phù hợp.

**Không** dùng kill -9 hoặc thử OOM trên production để chứng minh; bài lab chỉ cần quan sát BGSAVE có kiểm soát trên instance test.

## 52. Thực hành J — chọn eviction policy cho ba loại dữ liệu

| Workload | Khi bị loại key, điều gì xảy ra? |
|---|---|
| Cache ảnh thumbnail tái tạo được | Tăng cache miss và tải nguồn |
| Marker chống thanh toán trùng | Có thể gây xử lý giao dịch lặp |
| Hàng đợi Redis Streams không có backup | Có thể mất công việc |

**Câu hỏi:** có nên đặt cả ba trong một Redis `allkeys-lru` không?

**Đáp án:** thường không phù hợp nếu hai loại sau cần bảo đảm mạnh. Tách workload theo SLA/độ bền, thiết kế nguồn dữ liệu có thẩm quyền, `noeviction`/capacity và backpressure khi cần. Chính sách của cache có thể chọn `allkeys-lru` hoặc `allkeys-lfu` sau benchmark; việc chuyển policy không giải quyết durable business semantics.

## 53. Thực hành K — Redis Cluster hot primary

Giả sử:

~~~text
Primary A: used_memory = 1.9 GiB, maxmemory = 2.0 GiB
Primary B: used_memory = 0.6 GiB, maxmemory = 2.0 GiB
Primary C: used_memory = 0.5 GiB, maxmemory = 2.0 GiB
~~~

**Câu hỏi:** A có thể mượn 1,4 GiB headroom của B/C theo maxmemory mặc định không?

**Đáp án:** không. Maxmemory là per-instance. Redis Cluster chia slot; nếu có data skew/hot tag, phải thay key schema hoặc reallocate slot có kiểm soát, không giả định tổng RAM ba node là một pool chia sẻ cho mọi key.

## 54. Thực hành L — đánh giá noeviction và lỗi OOM

Cho policy:

~~~conf
maxmemory-policy noeviction
~~~

Ứng dụng liên tục thêm vào Sorted Set với:

~~~redis
ZADD lab:ranking 100 user:1
ZADD lab:ranking 200 user:2
~~~

**Câu hỏi:** khi vượt ngưỡng, Redis có tự loại một user khỏi Sorted Set để nhận user mới không?

**Đáp án:** không dựa trên key eviction policy, vì `noeviction` không chọn key để dọn. Những write cần thêm memory có thể trả lỗi, cần được xử lý ở ứng dụng. Nhưng policy này không cấm TTL expiration hoặc các lệnh xóa chủ động; cũng không cam kết mọi thao tác của Redis sẽ có behavior OOM giống nhau.

## 55. Thực hành M — đo memory của một Hash

Trong Redis lab:

~~~redis
HSET lab:mem:profile:42 name An city Hue role dev
MEMORY USAGE lab:mem:profile:42
OBJECT ENCODING lab:mem:profile:42
HLEN lab:mem:profile:42
~~~

**Câu hỏi:** tại sao RAM không bằng tổng byte của ba String values?

**Đáp án:** còn tên key, field names, metadata, encoding, allocator overhead và cách các phần tử được lưu. Nếu Hash lớn và lệnh `MEMORY USAGE ... SAMPLES 0` được dùng, chi phí chẩn đoán có thể cao hơn. Không lấy một Hash nhỏ làm đại diện đủ cho hàng triệu Hash ở kích thước khác nhau.

## 56. Thực hành N — chọn alert khi maxmemory = 0

Tình huống:

~~~text
maxmemory = 0
used_memory = 2 GiB
RSS = 2.5 GiB
container limit = 3 GiB
~~~

**Câu hỏi:** có thể báo “Redis dùng 0% ngân sách maxmemory” được không?

**Đáp án:** không; phần trăm dựa vào maxmemory không xác định khi mẫu số bằng 0. Quan sát RSS/cgroup headroom, tốc độ tăng dữ liệu, CoW và buffers; đặt giới hạn/điều tiết phù hợp nếu workload có thể tăng tiếp.

## 57. Thực hành O — đọc metrics trước khi giảm maxmemory

Ứng dụng nhận OOM event từ Kubernetes, nhưng Redis báo:

~~~text
used_memory = 2.0 GiB
maxmemory   = 2.5 GiB
RSS         = 3.0 GiB
container memory limit = 2.8 GiB
~~~

**Nhiệm vụ:** đề xuất ít nhất năm kiểm tra trước khi quyết định đổi config.

**Đáp án gợi ý:**

1. Cgroup OOM event có thực sự thuộc Redis hay sidecar?
2. `mem_not_counted_for_evict` và `MEMORY STATS` ra sao?
3. Có BGSAVE/BGREWRITEAOF và CoW peak không?
4. Client output buffers, Pub/Sub fan-out hoặc pipeline pending có tăng?
5. Replication lag, backlog, AOF fsync và disk health có bất thường?
6. Allocator fragmentation/RSS overhead tăng từ lúc nào?
7. Có thay đổi Redis build/OS/kernel hoặc traffic/key schema gần đây?

**Không** lấy việc `used_memory < maxmemory` để kết luận không có memory pressure; đó là hai lớp giới hạn khác nhau.

## 58. Runbook: Redis memory pressure hoặc OOM

**Bước 1 – Phân loại sự cố.** Redis trả OOM command error, client bị ngắt hay container/process OOM-kill? Đây là ba cơ chế khác nhau.

**Bước 2 – Giữ dữ liệu và chứng cứ.** Không `FLUSHALL`/`CONFIG RESETSTAT` tùy ý. Giữ logs, metrics và trạng thái persistence, replication.

**Bước 3 – Đọc Redis metrics.**

~~~redis
INFO memory
MEMORY STATS
INFO clients
INFO persistence
INFO replication
INFO stats
~~~

**Bước 4 – Kiểm tra cấp OS.** RSS, cgroup memory usage/limit, OOM events, kernel logs, disk/page cache, child processes và sidecars.

**Bước 5 – Tìm yếu tố tăng đột biến.** Dataset mới, big key, replica reconnect, AOF rewrite, slow clients, pipeline GET lớn hoặc hot hash tags.

**Bước 6 – Giảm tải an toàn.** Áp backpressure ở producer, hạn chế request/response bytes, chặn retry storms, mở rộng tài nguyên nếu cần và được phép.

**Bước 7 – Điều chỉnh có kiểm soát.** Thay maxmemory/policy, memory limit, buffers, schema, replication/persistence scheduling theo root cause và RPO/RTO.

**Bước 8 – Xác nhận recovery.** Used memory, RSS/cgroup memory charge, eviction/OOM rate và p95/p99 latency phải cải thiện; theo dõi tái phát trong giờ cao điểm.

**Bước 9 – Postmortem.** Lưu timeline, điểm cao nhất, data loss/cache misses, tác động tới client và cảnh báo cần bổ sung.

### Khi cần dọn big keys

Không chạy `KEYS *` hoặc xóa hàng loạt không giới hạn trên production. Dùng công cụ an toàn theo từng bước (`SCAN`, `MEMORY USAGE` có sampling), phân loại key owner và chọn `UNLINK`/TTL hoặc migration khi phù hợp. Với key có ý nghĩa nghiệp vụ, mọi thao tác dọn phải có owner/approval.

## 59. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “maxmemory = 1 GiB nghĩa Redis RSS ≤ 1 GiB.” | `maxmemory` không phải giới hạn RSS/OS/cgroup. |
| “used_memory chỉ là tổng value bytes.” | Có cả metadata, cấu trúc và nhiều loại overhead allocator. |
| “used_memory_dataset là số byte trả qua GET.” | Đây là thống kê dataset theo Redis, khác payload wire. |
| “mem_not_counted_for_evict là RAM miễn phí.” | Vẫn tiêu thụ RAM vật lý; chỉ bị loại khỏi phép so eviction. |
| “Mọi client buffers đều được trừ khỏi maxmemory.” | Phạm vi accounting thay đổi theo loại buffer/version. |
| “Redis đang evict key thì container không thể OOM-kill.” | CoW, fragmentation, buffers và OS memory có thể vượt giới hạn. |
| “DEL key thành công thì RSS chắc giảm ngay.” | Allocator có thể giữ pages để tái sử dụng. |
| “Fragmentation ratio cao chắc là memory leak.” | Phải xem byte absolute, dữ liệu nền và xu hướng. |
| “BGSAVE lập tức nhân đôi toàn bộ dataset.” | CoW phụ thuộc write và memory pages bị sửa. |
| “BGSAVE không cần RAM vì chỉ ghi disk.” | Fork/CoW có thể tăng peak memory. |
| “appendfsync everysec giúp memory không thể tăng.” | AOF/fsync có chi phí buffer và disk delay. |
| “Replica không nhận write API nên không cần RAM lớn.” | Nó sao chép dataset và vẫn có sync/persistence overhead. |
| “Ba primary mỗi cái 2 GiB tự chia thành pool 6 GiB.” | `maxmemory` áp theo từng instance, không tự cân bằng data skew. |
| “volatile-lru có thể evict tất cả key.” | Chỉ xét key có TTL. |
| “allkeys-lru bảo đảm key được dùng ít nhất bị loại chính xác.” | LRU trong Redis dùng cơ chế gần đúng/sampling. |
| “LFU đếm chính xác mọi truy cập key.” | LFU dựa trên thống kê/tần suất và decay nội bộ. |
| “noeviction đảm bảo không bao giờ mất dữ liệu.” | Redis vẫn có thể crash, hết RAM OS, TTL expire hoặc mất persistence. |
| “TTL 10 phút đảm bảo key tồn tại ít nhất 10 phút.” | Eviction hoặc DEL có thể xóa trước deadline. |
| “evicted và expired là cùng một sự kiện.” | Một cái do memory pressure, một cái do TTL. |
| “Một policy phù hợp mọi key trong Redis.” | Cache, rate limiter, session và queue có SLA khác nhau. |
| “Client output buffer chỉ tốn RAM Java.” | Redis cũng có thể giữ reply cho client chậm. |
| “Tăng maxmemory là cách chữa mọi OOM.” | Có thể làm RSS/cgroup tệ hơn nếu không xử lý buffers/fragmentation. |
| “maxmemory-clients tương đương key eviction.” | Nó là cơ chế memory của client connections. |
| “MEMORY PURGE bảo đảm giải phóng tất cả RSS dư.” | Không có cam kết giảm RSS theo giá trị cố định. |
| “maxmemory=0 nghĩa Redis tiêu thụ 0% RAM.” | Không có Redis eviction cap, nhưng RAM host vẫn hữu hạn. |

## 60. Checklist triển khai và kiểm soát headroom

- [ ] Đã xác định Redis này là cache tái tạo được hay chứa state không được mất?
- [ ] Đã chọn policy `noeviction`, `allkeys-*` hay `volatile-*` đúng dữ liệu?
- [ ] Đã hiểu `maxmemory` không phải RSS cap?
- [ ] Có đo `used_memory`, `used_memory_rss` và `mem_not_counted_for_evict`?
- [ ] Có xem `MEMORY STATS` theo Redis version/allocator thực?
- [ ] Có giới hạn bộ nhớ container/host và đủ headroom ngoài `maxmemory`?
- [ ] Có đo CoW peak khi BGSAVE/BGREWRITEAOF trên workload write-heavy?
- [ ] Có giám sát AOF fsync delays và replication backlog/lag?
- [ ] Có kiểm tra `CLIENT LIST omem`, client count, Pub/Sub slow subscribers?
- [ ] Có cân nhắc `client-output-buffer-limit` và `maxmemory-clients` nếu được hỗ trợ?
- [ ] Có giới hạn value bytes, request/reply bytes, in-flight pipeline và queue Java?
- [ ] Có tránh retry storms sau lỗi OOM hoặc timeout không rõ kết quả?
- [ ] Có định nghĩa TTL hợp lý và xử lý cache miss?
- [ ] Có hiểu `volatile-*` không evict key thiếu TTL?
- [ ] Có biết eviction không đồng nghĩa expiration, persistence hoặc durable business state?
- [ ] Có đo hit rate và `evicted_keys` để phát hiện cache churn?
- [ ] Có dùng `MEMORY USAGE`/`SCAN` có kiểm soát, không quét key tùy ý trên production?
- [ ] Có phân biệt RSS fragmentation với dataset growth?
- [ ] Nếu dùng Redis Cluster, có đo maxmemory/used_memory **từng primary**?
- [ ] Replica được cấp RAM phù hợp, không đặt cùng một failure domain khi yêu cầu HA?
- [ ] Có phân loại alert cho Redis OOM error, client eviction và cgroup OOM kill?
- [ ] Có dashboards ở cả Redis, OS/container và JVM?
- [ ] Có test stress traffic, slow clients và fork/rewrite đồng thời?
- [ ] Có quy trình thay đổi cấu hình, rollback, backup và kiểm chứng sau thay đổi?
- [ ] Có runbook cho disk I/O, memory fragmentation, full sync và OOM incident?

## 61. Tổng kết

`maxmemory` giúp Redis kiểm soát một **ngân sách bộ nhớ phục vụ key eviction hoặc từ chối thao tác**; nó không phải hàng rào RAM vật lý tuyệt đối. Những trường `used_memory`, `used_memory_rss`, `used_memory_dataset` và `mem_not_counted_for_evict` trả lời các câu hỏi khác nhau. Một số buffer liên quan **replication và AOF** được loại khỏi phép hạch toán eviction để tránh vòng lặp thu hồi gây thêm memory pressure, nhưng chúng vẫn dùng RAM thật.

Ngay cả khi Redis đã áp đúng `maxmemory-policy`, tiến trình/container vẫn có thể chịu áp lực từ **client output buffers, fragmentation, fork/copy-on-write của RDB/AOF, OS page cache và các thành phần khác**. Redis Cluster còn có maxmemory **riêng cho mỗi node**; một primary có thể chạm ngưỡng khi những primary khác còn trống.

Để vận hành bền vững, phải **chọn policy theo SLA dữ liệu, đo headroom thực tế dưới workload peak, giới hạn bytes/in-flight ở Java client, theo dõi Redis lẫn cgroup/RSS và kiểm chứng CoW khi persistence/rewrite**. Với cache, eviction tạo miss cần được ứng dụng xử lý. Với trạng thái nghiệp vụ không được mất, không dựa duy nhất vào `noeviction` hoặc TTL mà phải có durability, replication, backup và nguồn dữ liệu có thẩm quyền theo yêu cầu.

## Tài liệu tham khảo

- [Redis — Key eviction](https://redis.io/docs/latest/develop/reference/eviction/) — cấu hình maxmemory, chính sách eviction và bộ nhớ không tính vào ngưỡng.
- [Redis — INFO](https://redis.io/docs/latest/commands/info/) — nhóm memory, clients, persistence, replication, stats.
- [Redis — MEMORY STATS](https://redis.io/docs/latest/commands/memory-stats/) — thông tin bộ nhớ chi tiết.
- [Redis — MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/) — ước lượng bộ nhớ của key, tùy chọn SAMPLES.
- [Redis — MEMORY DOCTOR](https://redis.io/docs/latest/commands/memory-doctor/) — hỗ trợ chẩn đoán dựa trên heuristic.
- [Redis — CLIENT LIST](https://redis.io/docs/latest/commands/client-list/) — trạng thái client và output buffers.
- [Redis — Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — RDB, AOF, fork và copy-on-write.
- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — backlog và resynchronization.
- [Redis — Scale with Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/) — phân bổ slots, primary/replica và quản trị nhiều node.
