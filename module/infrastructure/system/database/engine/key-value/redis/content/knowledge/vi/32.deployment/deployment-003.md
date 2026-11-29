# Cấp phát CPU, RAM, ổ đĩa và ngân sách dự phòng cho Redis

Redis là hệ thống dữ liệu khóa–giá trị chủ yếu xử lý dữ liệu trong bộ nhớ. Khi triển khai Redis, quyết định cấp phát tài nguyên ảnh hưởng trực tiếp đến độ trễ truy vấn, khả năng lưu bền, chi phí vận hành và khả năng phục hồi sau lỗi. Một cấu hình chạy tốt trong điều kiện bình thường vẫn có thể bị hệ điều hành kết thúc vì thiếu RAM khi Redis tạo bản RDB, viết lại AOF hoặc đồng bộ lại replica. Vì vậy, cần lập ngân sách cho **dữ liệu đang phục vụ**, **tác vụ nền** và **tình huống bất thường**.

Bài này thuộc chủ đề **Triển khai** của module Redis. Các nguyên tắc áp dụng cho cache, kho dữ liệu tạm, hệ thống dùng Redis làm nơi lưu dữ liệu cần lưu bền, cũng như kiến trúc có replication hoặc Redis Cluster. Các con số trong bài là **ví dụ tính toán**, phải được hiệu chỉnh bằng phép đo trên ứng dụng thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Thu thập dữ liệu cần thiết để ước lượng tài nguyên cho một Redis instance, một shard và toàn bộ cụm.
2. Phân biệt dung lượng dữ liệu, bộ nhớ do Redis quản lý, bộ nhớ cư trú thực tế và giới hạn RAM của máy/container.
3. Ước lượng CPU theo loại lệnh, lưu lượng, độ trễ và tác vụ lưu bền; nhận biết giới hạn của một shard nóng.
4. Tính dung lượng đĩa và hiệu năng I/O cần có cho RDB, AOF, quá trình viết lại và sao lưu.
5. Dành ngân sách dự phòng cho tăng trưởng, đột biến tải, fork/copy-on-write, replication và sự cố một nút.
6. Thiết lập giới hạn, quan sát chỉ số, kiểm thử tải và điều chỉnh định kỳ.

## 2. Phân ranh giới tài nguyên trước khi tính

Redis có thể xuất hiện dưới nhiều mô hình triển khai. Cần xác định tài nguyên **cho từng instance** rồi mới cộng lên thành cụm.

| Mô hình | Dữ liệu và tài nguyên cần tính | Lưu ý |
| --- | --- | --- |
| Standalone | Một bản dữ liệu trên một Redis instance | Không có khả năng tự chuyển vai trò khi instance hỏng |
| Primary + replica | Mỗi replica giữ bản sao dữ liệu của primary | RAM cho bản sao là chi phí thật; replica còn có thể được thăng vai trò khi failover |
| Redis Cluster | Dữ liệu phân bổ trên các master shard; replica giữ bản sao từng shard | Dung lượng dữ liệu phân tán, nhưng phải kiểm tra shard nóng và phân bổ slot |
| Redis trong container/Kubernetes | Mỗi container có giới hạn RAM/CPU; volume phục vụ dữ liệu lưu bền | Phải tính cả giới hạn cgroup, nhu cầu của node vật lý và tài nguyên được scheduler đặt chỗ |

**Hai câu hỏi đầu tiên** là: Redis đang dùng như cache có thể tái tạo hay là kho dữ liệu cần giữ an toàn? Và nếu một primary hoặc host hỏng, các instance còn lại phải tiếp nhận bao nhiêu tải? Trả lời hai câu hỏi này quyết định chính sách eviction, loại lưu bền, số replica và mức dự phòng.

Trong tài liệu, *RAM của máy* nghĩa là tài nguyên hệ điều hành có thể cấp cho tiến trình Redis và các tiến trình liên quan; *dung lượng dataset* là lượng bộ nhớ cần để biểu diễn khóa và giá trị; *dung lượng đĩa* là dung lượng filesystem chứa dữ liệu RDB/AOF. Không đánh đồng ba con số này.

## 3. Dữ liệu đầu vào cho bài toán sizing

Trước khi chọn số vCPU hoặc kích thước máy, hãy lập bảng đo và dự báo:

| Đầu vào | Cần thu thập | Vì sao quan trọng |
| --- | --- | --- |
| Số khóa và loại dữ liệu | String, Hash, Set, Sorted Set, Stream; kích thước field/member/entry; số khóa hết hạn | Cùng một số khóa nhưng chi phí RAM có thể chênh lệch lớn |
| Kích thước đo thực tế | Mẫu <code>MEMORY USAGE</code>, tổng <code>used_memory</code>, <code>used_memory_dataset</code> | Redis lưu metadata, cấu trúc dữ liệu và chi phí allocator ngoài payload |
| Tốc độ tăng trưởng | Khóa mới/ngày, tỷ lệ ghi đè, xóa, TTL, thời hạn lưu dữ liệu | Dự báo được dung lượng ở mốc 3, 6, 12 tháng |
| Truy cập | QPS trung bình/đỉnh, read/write, kích thước request/response, lệnh phổ biến | Dự toán CPU, network, client buffer |
| Lệnh tốn chi phí | Lua/function, pipeline lớn, lệnh xử lý tập hợp lớn, scan, thao tác hàng loạt | Có thể làm nghẽn một shard dù QPS thấp |
| Lưu bền | Không lưu bền, RDB, AOF hoặc kết hợp; yêu cầu mất dữ liệu chấp nhận được | Chi phối dung lượng, fsync, fork và đĩa |
| HA | Số master, replica/shard, vùng lỗi, hành vi failover | Chi phối số bản dữ liệu và khả năng chịu lỗi |
| Cam kết hiệu năng | p95/p99 latency, thời gian khôi phục, ngưỡng trễ chấp nhận được | Là tiêu chí để kết luận cấu hình đủ tài nguyên |

Để đo trên hệ thống đang chạy, có thể bắt đầu từ các lệnh sau trong môi trường có quyền truy cập hợp lệ:

~~~bash
redis-cli INFO memory
redis-cli INFO cpu
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli INFO persistence
redis-cli INFO replication
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli MEMORY USAGE some:representative:key
~~~

<code>MEMORY USAGE</code> cho biết bộ nhớ Redis ước tính cho **một khóa**, bao gồm chi phí lưu trữ liên quan; không phản ánh đầy đủ RSS của tiến trình hay phần RAM OS cần. Nên lấy mẫu theo từng nhóm cấu trúc dữ liệu và dải kích thước, tính phân vị, rồi đối chiếu với <code>INFO memory</code>. Khi cần duyệt khóa để lấy mẫu, dùng <code>SCAN</code> có giới hạn tốc độ; tránh quét ồ ạt hoặc dùng <code>KEYS *</code> trong môi trường sản xuất.

Một phép đo chỉ có giá trị khi ghi kèm thời điểm, đỉnh tải, phiên bản Redis, cấu hình persistence, số client, số replica và trạng thái background save/rewrite. Những yếu tố đó làm biến động mạnh mức sử dụng tài nguyên.

## 4. Cấp phát RAM: ngân sách bắt buộc phải tính kỹ

### 4.1. Hiểu các lớp bộ nhớ

| Chỉ số hoặc thành phần | Ý nghĩa thực tế |
| --- | --- |
| <code>used_memory</code> | Số byte Redis đã cấp phát qua bộ cấp phát của nó; bao gồm nhiều khoản overhead của Redis |
| <code>used_memory_dataset</code> | Phần Redis ước tính dành cho dữ liệu, sau khi trừ một phần overhead nội bộ |
| <code>used_memory_peak</code> | Đỉnh sử dụng bộ nhớ do Redis ghi nhận |
| <code>used_memory_rss</code> | Dung lượng bộ nhớ cư trú (resident set size) của tiến trình theo hệ điều hành |
| <code>mem_fragmentation_ratio</code> | Tỷ lệ cho cái nhìn ban đầu về RSS so với bộ nhớ Redis quản lý; cần xem cùng các chỉ số allocator/RSS khác để kết luận nguyên nhân |
| <code>mem_not_counted_for_evict</code> | Một số vùng buffer không tính vào phép kiểm tra ngưỡng eviction; có thể khiến RSS tiếp tục tăng dù <code>maxmemory</code> đã đạt |
| Copy-on-write (COW) | Các trang nhớ bổ sung do tiến trình cha và tiến trình con tách trang khi đang thực hiện snapshot/rewrite |
| OS, page cache và tiến trình khác | RAM sử dụng ngoài bộ cấp phát của Redis; đặc biệt cần nhớ khi đĩa hoạt động mạnh |

<code>maxmemory</code> là cơ chế kiểm soát bộ nhớ của Redis theo quy tắc riêng của Redis; **nó không phải giới hạn RSS hay giới hạn tổng RAM máy**. Với chính sách <code>noeviction</code>, lệnh ghi cần cấp phát bộ nhớ có thể bị từ chối khi chạm ngưỡng. Với chính sách eviction, Redis cố gắng loại bỏ khóa phù hợp để tiếp tục ghi, nhưng vẫn cần chừa RAM cho các vùng ngoài hạn mức, phân mảnh và tác vụ nền.

### 4.2. Công thức lập ngân sách cho mỗi instance

Có thể bắt đầu bằng ngân sách bảo thủ:

\[
R_{\text{required}} \approx
M_{\text{budget}} +
M_{\text{RSS-extra}} +
M_{\text{buffers-extra}} +
M_{\text{COW-peak}} +
M_{\text{OS}} +
M_{\text{reserve}}
\]

Trong đó:

- \(M_{\text{budget}}\): ngân sách bộ nhớ Redis, thường liên hệ với ngưỡng <code>maxmemory</code>; dữ liệu, metadata và overhead **đã có trong ngân sách này không được cộng lại**.
- \(M_{\text{RSS-extra}}\): chênh lệch RSS so với bộ nhớ Redis quản lý, chẳng hạn do phân mảnh hoặc allocator giữ trang.
- \(M_{\text{buffers-extra}}\): phần buffer/chi phí phát sinh nằm ngoài ngân sách đã tính. Kiểm tra để tránh đếm trùng những buffer đã được phản ánh trong <code>used_memory</code>.
- \(M_{\text{COW-peak}}\): mức tăng RAM lúc fork phục vụ RDB, AOF rewrite hoặc đồng bộ toàn phần cho replica.
- \(M_{\text{OS}}\): kernel, page cache cần thiết, agent giám sát và dịch vụ khác trên cùng host.
- \(M_{\text{reserve}}\): phần chưa phân bổ để chịu sai lệch phép đo và đột biến tải.

**Ví dụ ngân sách RAM cho một instance:** host có 16 GiB RAM, giới hạn Redis ở khoảng 9 GiB; dự phòng 1 GiB RSS vượt ngân sách, 0,5 GiB buffer phát sinh, 2 GiB COW lúc tải ghi lớn, 1 GiB cho hệ điều hành và 2 GiB dự phòng chủ động. Tổng là 15,5 GiB, còn khoảng 0,5 GiB chưa sử dụng trong mô hình. Đây là phép chia ngân sách **minh họa**. Nếu phép đo COW thực tế lên đến 4 GiB hoặc có nhiều tiến trình khác trên host, cấu hình sẽ không còn an toàn.

Đặc biệt, không cố gắng suy ra COW từ kích thước RDB theo một tỷ lệ cố định: phần phát sinh phụ thuộc số trang nhớ bị sửa trong suốt thời gian tiến trình con chạy, tốc độ ghi, thời gian ghi đĩa và cấu trúc workload. Theo dõi <code>rdb_last_cow_size</code>, <code>aof_last_cow_size</code> nếu phiên bản cung cấp, cũng như RSS cao nhất khi thực hiện sao lưu/viết lại.

### 4.3. Chọn <code>maxmemory</code> và chính sách eviction

Quyết định phụ thuộc vai trò của Redis:

| Tình huống | Cấu hình hướng tới | Hệ quả cần đánh giá |
| --- | --- | --- |
| Cache có thể tái tạo, chấp nhận mất khóa cũ | <code>maxmemory</code> + chính sách như <code>allkeys-lru</code> hoặc <code>allkeys-lfu</code> | Khi đầy RAM, hệ thống mất hit cache; phải chịu được tải chuyển sang nguồn dữ liệu gốc |
| Dữ liệu quan trọng, không cho tự loại khóa | <code>noeviction</code> + cảnh báo sớm + mở rộng trước khi đầy | Ghi mới có thể gặp lỗi OOM; ứng dụng cần xử lý lỗi và có kế hoạch tăng dung lượng |
| Chỉ muốn loại các khóa có TTL | Chính sách nhóm <code>volatile-*</code> với kiểm soát TTL | Nếu quá ít khóa có TTL, Redis có thể không giải phóng đủ bộ nhớ |

Chính sách LRU/LFU của Redis là các cơ chế xấp xỉ, không nhất thiết giữ đúng thứ tự lý tưởng. Đặt TTL cho cache theo yêu cầu nghiệp vụ, tránh đặt thời điểm hết hạn trùng nhau cho số lượng lớn khóa và theo dõi tỷ lệ eviction, keyspace hit/miss. Với replica, xác minh hành vi giới hạn bộ nhớ và eviction trong **phiên bản/cấu hình đang dùng**; không giả định rằng tất cả replica sẽ xử lý <code>maxmemory</code> giống primary.

Các rủi ro vận hành cần xử lý trước khi đưa vào production:

- **Swap:** khi Redis bị swap, độ trễ có thể tăng nghiêm trọng. Theo dõi swap-in/swap-out và tránh để tiến trình Redis phụ thuộc vào swap.
- **Fork và Linux memory overcommit:** nền tảng Linux thường cần cấu hình <code>vm.overcommit_memory</code> phù hợp (Redis thường khuyến nghị <code>1</code>) để fork không bị từ chối vì ước lượng cấp phát. Điều này không tạo ra RAM thật; vẫn phải cấp đủ ngân sách COW.
- **Transparent Huge Pages (THP):** cần kiểm tra hướng dẫn của phiên bản Redis/hệ điều hành đang triển khai; THP có thể làm tăng độ trễ và chi phí COW cho workload của Redis.
- **Container OOM:** giới hạn memory của container phải lớn hơn nhu cầu RSS đỉnh và chi phí phụ trợ; <code>maxmemory</code> không ngăn kernel/cgroup OOM killer.

## 5. Cấp phát CPU: chú ý shard nóng và độ trễ

Redis thực hiện phần lớn logic lệnh theo luồng xử lý chính; một số công việc I/O và tác vụ nền có thể dùng luồng hay tiến trình khác tùy phiên bản, cấu hình và chức năng. Do đó, nhiều vCPU giúp xử lý network/TLS, tác vụ nền và hệ điều hành, nhưng **không làm một lệnh nặng tự động chạy nhanh theo số core**. Một shard có một luồng xử lý lệnh bị bão hòa vẫn có thể tăng p99 latency dù mức CPU tổng của máy nhìn còn thấp.

### 5.1. Ước lượng theo workload, không theo số khóa

Các nhóm tải có đặc điểm khác nhau:

| Tác vụ | Ảnh hưởng đến CPU |
| --- | --- |
| GET/SET giá trị nhỏ, truy cập khóa độc lập | Thường dễ mở rộng theo nhiều instance, nhưng giới hạn theo tốc độ xử lý từng shard và network |
| Xử lý cấu trúc lớn, sắp xếp, tính tập hợp, script/function | Có thể chiếm lâu luồng xử lý chính, tăng độ trễ lệnh khác |
| Gửi/nhận payload lớn, nhiều kết nối hoặc TLS | Tăng chi phí copy dữ liệu, mã hóa, network và client buffer |
| RDB snapshot, AOF rewrite, nén hay đồng bộ replication | Tăng CPU nền và cạnh tranh tài nguyên với luồng phục vụ |
| Key hết hạn hàng loạt hoặc eviction dày đặc | Tăng công việc nền và khiến độ trễ biến động |

Một cách kiểm tra bậc lớn, **chỉ để phát hiện rủi ro**, là:

\[
\text{CPU-seconds mỗi giây} \approx
\text{commands/giây} \times
\text{CPU-seconds trung bình mỗi command}
\]

Nếu đo được một nhóm lệnh cần trung bình 20 µs thời gian CPU và thực hiện 50.000 lệnh/giây, riêng phần đó đã tiêu thụ xấp xỉ 1 CPU-second mỗi giây. Đây **không** phải công thức dự đoán throughput chính xác: pipeline, phân bố lệnh, cache CPU, network, tranh chấp và thời gian thực thi nền có thể thay đổi kết quả. Muốn biết instance đạt SLO cần đo thực tế.

### 5.2. Quy trình chọn vCPU

1. Chạy benchmark có bộ khóa, tỷ lệ đọc/ghi, phân bố kích thước giá trị và mức song song tương tự production. Có thể dùng <code>redis-benchmark</code> cho phép đo cơ bản hoặc công cụ tạo tải đại diện cho ứng dụng.
2. Tăng dần lưu lượng, ghi p50/p95/p99 latency, throughput, CPU theo core, CPU của tiến trình Redis, context switch và tỷ lệ timeout.
3. Kiểm tra riêng các thời điểm fork, RDB save, AOF rewrite và replica full sync; số vCPU cần đủ cho cả giai đoạn này.
4. Chọn mức sử dụng CPU có khoảng trống cho đỉnh tải và failover. Không quy ước rằng mọi workload đều phải có 2, 4 hay 8 vCPU.
5. Nếu giới hạn nằm ở một shard nóng, xem lại phân bố khóa, hash tag, lệnh nặng hoặc tăng số shard; chỉ nâng số vCPU trên một máy có thể không giải quyết được nút cổ chai.

Với Kubernetes, xem **CPU request**, **CPU limit** và biểu đồ throttling. Một Redis container dùng gần hết CPU quota có thể bị throttling làm p99 tăng, ngay cả khi node vật lý còn CPU trống. CPU dành cho replica sau khi được thăng primary phải tính theo tải **primary**, không chỉ theo lượng CPU replica tiêu thụ lúc đồng bộ.

## 6. Cấp phát ổ đĩa: sức chứa và tốc độ I/O

Redis có thể giữ dataset trong RAM nhưng yêu cầu lưu bền biến đổi hoàn toàn nhu cầu đĩa:

| Chế độ | Tệp/hoạt động chính | Hệ quả |
| --- | --- | --- |
| Chỉ RAM, không persistence | Không cần RDB/AOF cho dữ liệu Redis | Phù hợp khi dữ liệu có thể tái tạo; mất instance có thể mất dữ liệu |
| RDB | Ảnh chụp dataset ghi ra đĩa, thường qua tiến trình con | Cần chỗ cho snapshot và tệp tạm; thời gian tạo snapshot phụ thuộc dataset và I/O |
| AOF | Nhật ký các thao tác ghi; fsync theo cấu hình; có rewrite | Cần chỗ cho AOF hiện có, tệp sinh khi rewrite và phần ghi mới trong quá trình rewrite |
| RDB + AOF | Cả snapshot và nhật ký ghi | Phải tính đỉnh dung lượng khi hai loại tệp cùng tồn tại |

Redis ở các phiên bản hiện đại có thể dùng nhiều tệp AOF (base/incremental/manifest); cấu trúc thư mục và hành vi rewrite phụ thuộc phiên bản. Không nên giả định luôn có đúng một tệp <code>appendonly.aof</code> duy nhất. <code>appendfsync everysec</code> thường được dùng để cân bằng tốc độ với độ bền, nhưng vẫn tồn tại cửa sổ mất ghi gần thời điểm xảy ra sự cố. <code>always</code> tăng tần suất đồng bộ đĩa và có thể ảnh hưởng latency; <code>no</code> giao nhiều quyết định flush cho hệ điều hành. Chọn theo RPO/SLO và thử nghiệm thực tế.

### 6.1. Tính dung lượng đỉnh, không chỉ kích thước file hiện tại

Ngân sách dung lượng nên được lập theo:

\[
D_{\text{required}} \ge
D_{\text{live}} +
D_{\text{temporary-peak}} +
D_{\text{logs/other}} +
D_{\text{free-reserve}}
\]

Trong đó:

- \(D_{\text{live}}\): tổng tệp RDB/AOF đang cần được giữ trên volume, tính theo dữ liệu ở cuối chu kỳ dự báo.
- \(D_{\text{temporary-peak}}\): tệp tạm khi bgsave/rewrite, các phần AOF phát sinh thêm trong lúc rewrite, và tệp tồn tại trước khi được dọn dẹp. Không nhất thiết bằng đúng kích thước dataset RAM.
- \(D_{\text{logs/other}}\): log, manifest, metadata hoặc thành phần khác nếu dùng chung volume.
- \(D_{\text{free-reserve}}\): phần trống để chịu tăng trưởng, chậm dọn tệp, snapshot kéo dài hoặc sự cố I/O.

Ví dụ đã đo tại quy mô mục tiêu cho **một instance**: tệp AOF đang hoạt động chiếm 4 GiB, RDB giữ lại chiếm 3 GiB; tại thời điểm viết lại có thể phát sinh thêm khoảng 4 GiB tệp tạm/gia tăng, và các file/log khác 1 GiB. Đỉnh tạm tính là **12 GiB**. Nếu dành khoảng 25% phần trống so với dung lượng volume, chọn volume **ít nhất 16 GiB** theo phép tính 12 / 0,75; trên thực tế nên chọn bậc dung lượng lớn hơn, chẳng hạn 20–25 GiB, sau khi thử rewrite và tăng trưởng. Các thành phần 4/3/4/1 GiB là số đo giả định; phải thay bằng số đo tại chính phiên bản/cấu hình Redis của bạn.

**Dung lượng không thay cho hiệu năng:** đĩa SSD có độ trễ fsync ổn định thường phù hợp hơn thiết bị có độ trễ ghi thất thường. Theo dõi throughput, IOPS, queue depth, latency p99 của đĩa, <code>aof_delayed_fsync</code> (khi được hỗ trợ), thời gian bgsave và bgrewrite. Volume đủ dung lượng nhưng bị giới hạn throughput/IOPS vẫn có thể làm rewrite kéo dài, tăng COW trong RAM và gây lỗi lưu bền.

Khi dùng volume trong Kubernetes, cần kiểm tra storage class, giới hạn IOPS/throughput theo kích thước volume, độ bền volume, quyền ghi và hành vi khi pod được chuyển host. Với Redis cần persistence, một filesystem nằm hoàn toàn trong lớp lưu trữ tạm của container có thể không đáp ứng yêu cầu khôi phục sau khi pod bị xóa hoặc chuyển node.

### 6.2. Disk và backup là hai bài toán riêng

Replication mang lại bản sao hoạt động nhưng **không thay thế backup**: xóa nhầm, ghi lỗi hoặc dữ liệu hỏng có thể lan sang replica. Thiết kế backup gồm lịch chụp bản lưu, nơi lưu ngoài phạm vi lỗi của Redis cluster, retention, quyền truy cập, kiểm tra tính nhất quán và diễn tập restore. Dung lượng backup ở kho lưu trữ riêng phải được tính thêm vào ngân sách hạ tầng, không che giấu trong con số volume Redis.

## 7. Ngân sách dự phòng: tăng trưởng, đỉnh tải và khi nút hỏng

Nên có **ít nhất ba dự toán**: bình thường, đỉnh có background job, và suy giảm khi mất một instance/host hoặc AZ.

| Loại dự phòng | Câu hỏi đánh giá | Hành động |
| --- | --- | --- |
| Tăng trưởng | Dataset tăng bao nhiêu trước lần nâng cấp tiếp theo? | Dự báo 3–12 tháng theo tốc độ ghi/xóa/TTL; giữ chỗ cho dữ liệu tương lai |
| Đột biến ứng dụng | Peak QPS, payload và số client cao hơn trung bình bao nhiêu? | Benchmark ở tải đỉnh, đo client output buffer và tail latency |
| Persistence | RDB, AOF rewrite hoặc full sync có thể xảy ra khi tải ghi cao không? | Đo RSS/COW, CPU, I/O trong các đợt tác vụ này |
| Failover | Replica có đủ CPU, RAM, network để trở thành primary không? | Chạy thử failover dưới tải, xác minh vai trò và SLO |
| Thay host/replica | Có chỗ tạo bản sao mới sau khi mất một host không? | Chừa năng lực RAM, CPU, đĩa và network hoặc bảo đảm mở rộng kịp thời |
| Sai lệch đo lường | Dữ liệu hiếm, key lớn, fragmentation hoặc workload mới đã được tính chưa? | Giữ biên an toàn và cập nhật mô hình sau mỗi thay đổi đáng kể |

Với N máy chia tải tương đối đều và có khả năng phân phối lại được, một kiểm tra sơ bộ cho mức dự phòng N+1 là:

\[
\text{Tải đỉnh toàn cụm} \le (N-1) \times
\text{năng lực an toàn của mỗi máy}
\]

Tuy nhiên, Redis Cluster **không tự động chia lại mọi khóa và tải của một shard nóng** chỉ vì một host hỏng. Replica của shard có thể được thăng primary để tiếp tục phục vụ **chính shard đó**. Vì thế ngoài kiểm tra tổng cụm, phải kiểm tra **từng cặp primary–replica**, sự phân tán giữa host/AZ và nguồn lực để tái tạo replica mới.

Ví dụ Redis Cluster có 2 master shard, mỗi master có 1 replica: dataset logic 6 GiB chia đều thành khoảng 3 GiB/shard thì cụm giữ khoảng **12 GiB bản sao dữ liệu trong Redis**, trước các overhead. Nếu mỗi instance dự định chạy trên host riêng, phải tính tài nguyên cho **bốn instance**, và replica phải chịu được tải primary sau failover. Nếu các instance chia sẻ host, kiểm tra kịch bản một host mất làm mất **những shard nào**; không đặt master và replica của cùng shard chung một vùng lỗi.

Không nên cộng tất cả dataset rồi chia máy một cách cơ học nếu phân bố khóa lệch, dùng hash tag buộc nhiều khóa vào một slot, hoặc có lệnh xử lý một key lớn. Chỉ số của shard bận nhất thường quyết định khả năng mở rộng.

## 8. Ví dụ tính toán từ dữ liệu ứng dụng đến cấu hình

Giả sử xây dựng dịch vụ lưu dữ liệu phiên và chỉ mục truy cập bằng Redis, có TTL, cần AOF và một replica cho mỗi master. Nhóm vận hành đo mẫu đại diện và thu được các giả định:

| Tham số | Giả định |
| --- | ---: |
| Số khóa hiện tại | 8.000.000 |
| RAM trung bình mỗi khóa, đã tính metadata của khóa theo mẫu đo | 600 byte |
| Tăng trưởng dự kiến trước lần nâng cấp tiếp | 50% |
| Số master shard | 2 |
| Replica của mỗi master | 1 |
| Tài nguyên host thử nghiệm ban đầu | 16 GiB RAM và CPU được quyết định qua benchmark |

**Bước 1 — ước lượng dữ liệu.**

\[
8{,}000{,}000 \times 600 = 4{,}800{,}000{,}000\ \text{byte}
\approx 4{,}47\ \text{GiB}
\]

Tại mốc tăng trưởng 50%: khoảng \(4{,}47\times1{,}5=6{,}71\) GiB cho dataset logic. Nếu chia đều thành 2 shard thì mỗi master và mỗi replica giữ khoảng **3,35 GiB** dữ liệu theo mô hình mẫu. Đây chưa phải RSS đỉnh.

**Bước 2 — ngân sách bộ nhớ.** Chọn thử ngưỡng <code>maxmemory</code> khoảng 5 GiB mỗi instance, đủ cho dataset 3,35 GiB dự tính và một phần overhead/dao động **nếu phép đo thực tế xác nhận còn chỗ**. Trên host 16 GiB, chạy thử tải ghi và rewrite để xác định thêm chi phí phân mảnh, buffer, COW và OS. Nếu peak RSS + chi phí hệ điều hành vượt ngưỡng an toàn, phải giảm <code>maxmemory</code> hoặc tăng RAM. Không coi 5 GiB và 16 GiB là các hằng số chung cho Redis.

**Bước 3 — CPU.** Chạy benchmark ở QPS đỉnh và nhân mức tải của replica lên tải primary sau failover. Nếu một shard đạt giới hạn luồng xử lý chính trước khi thỏa SLO, xem xét chia shard lại, phân bố key hoặc tối ưu lệnh. Chỉ từ dữ liệu 8 triệu khóa **không thể suy ra số vCPU đúng**.

**Bước 4 — đĩa.** Đo kích thước AOF, RDB và tệp tạm tại dữ liệu mục tiêu; áp dụng công thức ở mục 6. Nếu mỗi instance cần 12 GiB ở đỉnh, volume 20–25 GiB là mức thử nghiệm hợp lý trong ví dụ, sau đó kiểm tra throughput/IOPS và thời gian rewrite.

**Bước 5 — toàn cụm.** Cần 2 master + 2 replica = **4 instance**. Dataset logic khoảng 6,71 GiB nhưng RAM cho các bản copy riêng của master/replica đã khoảng 13,42 GiB trước overhead. Nếu mỗi instance chạy trên host 16 GiB riêng, tổng RAM cấp phát của 4 host là 64 GiB; phần lớn là ngân sách cho hoạt động hệ thống, nền và dự phòng, không phải 64 GiB dữ liệu hữu ích. Có thể tối ưu mật độ host sau khi mô hình tải, vùng lỗi và recovery đã được xác minh.

Ví dụ cấu hình Redis dưới đây thể hiện **ý tưởng**, không phải cấu hình có thể dán nguyên xi vào mọi môi trường:

~~~conf
# Giá trị này phải được chọn theo phép đo RSS/COW của instance.
maxmemory 5gb

# Dành cho dữ liệu không được tự loại khi đầy bộ nhớ.
maxmemory-policy noeviction

# AOF và cách đồng bộ đĩa phải phù hợp RPO của ứng dụng.
appendonly yes
appendfsync everysec

# Nếu sử dụng RDB, thiết kế lịch snapshot theo yêu cầu khôi phục.
save 900 1

# Đường dẫn phải gắn với volume lưu bền phù hợp.
dir /data
~~~

Đơn vị của cấu hình <code>maxmemory</code> do Redis diễn giải theo quy tắc cú pháp bộ nhớ của phiên bản; nên đối chiếu giá trị byte thực tế trả về từ <code>CONFIG GET maxmemory</code>. Khi dùng cache có thể loại khóa, lựa chọn eviction sẽ khác ví dụ trên. Các tham số lưu bền trên primary và replica cũng cần khớp chiến lược khôi phục đã thiết kế.

## 9. Quan sát và xác minh sau triển khai

Một bài sizing chỉ hoàn chỉnh khi có cơ chế nhận biết tài nguyên sắp thiếu:

| Quan sát | Chỉ số/công cụ gợi ý | Dấu hiệu cần hành động |
| --- | --- | --- |
| RAM Redis | <code>used_memory</code>, <code>used_memory_peak</code>, <code>used_memory_rss</code>, <code>maxmemory</code> | Bộ nhớ tăng đều đến sát ngân sách; RSS vượt xa used memory; không còn khoảng trống cho COW |
| Eviction/OOM | <code>evicted_keys</code>, <code>rejected_connections</code>, lỗi ghi OOM phía client | Eviction hoặc lỗi từ chối ghi tăng trái kỳ vọng |
| CPU | <code>INFO cpu</code>, CPU theo core, cgroup throttling | Luồng xử lý chính gần bão hòa, p99 tăng cùng lúc CPU/throttling |
| Độ trễ lệnh | Client-side latency, <code>SLOWLOG GET</code>, <code>LATENCY DOCTOR</code> | p95/p99 vượt SLO, xuất hiện lệnh chặn lâu hoặc spike khi fork |
| Lưu bền | <code>INFO persistence</code>, trạng thái last save/rewrite, thời gian xử lý, COW | Save/rewrite lỗi, quá lâu hoặc gây tăng RAM/I/O mạnh |
| Dung lượng/I/O | Dung lượng còn trống, inode, disk latency, IOPS, throughput | Volume gần đầy; fsync chậm; quá trình rewrite liên tục kéo dài |
| Replication/failover | <code>INFO replication</code>, replication lag, thời gian full resync | Replica tụt hậu, sync thường xuyên, không đạt yêu cầu chuyển vai trò |
| Network/client | Bytes in/out, số client, output buffer, timeouts | Network đầy, buffer tăng hoặc client nhận dữ liệu không kịp |

Ví dụ kiểm tra nhanh:

~~~bash
redis-cli INFO memory
redis-cli INFO persistence
redis-cli INFO replication
redis-cli INFO stats
redis-cli SLOWLOG GET 10
redis-cli LATENCY DOCTOR
~~~

Các chỉ số và tên field của <code>INFO</code> có thể thay đổi theo phiên bản; chỉ cấu hình cảnh báo cho field thực sự được export. Cần theo dõi cả số liệu từ **máy/container, filesystem và client**, vì chỉ số nội bộ Redis không thấy hết CPU throttling, OOM kill, lỗi volume hay độ trễ đường mạng.

Ngưỡng cảnh báo nên lấy từ headroom đã tính và kết quả kiểm thử, chẳng hạn cảnh báo khi RSS còn cách ngân sách đỉnh một khoảng nhỏ hơn mức COW đã quan sát, khi dung lượng trống thấp hơn dung lượng rewrite cực đại hoặc khi độ trễ vượt SLO. Ngưỡng cố định như “RAM 80%” chỉ là tín hiệu khởi đầu; ngưỡng thực sự phải phản ánh rủi ro của từng dịch vụ.

## 10. Quy trình kiểm thử trước production

1. **Nạp dữ liệu đại diện:** đúng tỷ lệ String/Hash/Set/Sorted Set/Streams, TTL, phân phối kích thước và khóa lớn; tránh chỉ dùng key/value vài byte trong benchmark.
2. **Đo trạng thái bình thường:** số khóa, RAM, RSS, CPU theo core, p95/p99, request/response bytes, cache hit/miss, IOPS và disk latency.
3. **Đẩy lên tải đỉnh:** thêm client, ghi đồng thời, lệnh nặng và payload lớn; tìm shard nóng cùng điểm bắt đầu vượt SLO.
4. **Gây tải nền:** kích hoạt snapshot/rewrite trong môi trường thử, quan sát COW/RSS, thời gian hoàn thành, I/O và ảnh hưởng lên độ trễ.
5. **Thử HA:** mô phỏng hỏng primary hoặc host, đo thời gian chuyển vai trò, tải lên replica được thăng primary và khả năng tạo replica mới.
6. **Thử chạm ngưỡng:** với cache, xác minh eviction không làm sụp nguồn dữ liệu gốc; với <code>noeviction</code>, xác minh ứng dụng xử lý lỗi ghi và có cảnh báo trước khi đầy.
7. **Khôi phục từ backup:** kiểm thử tệp lưu thực tế trong môi trường tách biệt, đo thời gian restore và xác minh dữ liệu.
8. **Chốt ngân sách và lịch review:** ghi rõ phép đo nguồn, tăng trưởng dự kiến, phiên bản/config Redis, headroom và thời điểm phải mở rộng.

## 11. Lỗi sizing thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Redis bị OOM kill dù <code>maxmemory</code> chưa chạm giới hạn | COW, RSS phân mảnh, buffer, OS hoặc cgroup đã hết RAM | Đo đỉnh RSS khi snapshot/rewrite; giảm ngưỡng hoặc cấp thêm RAM |
| Host nhiều vCPU nhưng p99 vẫn cao | Một shard nóng, lệnh tốn thời gian, CPU quota hoặc latency I/O | Kiểm tra CPU theo core, slowlog, phân phối key và throttling |
| AOF rewrite thất bại khi volume vẫn còn ít chỗ trống | Thiếu chỗ cho tệp tạm và bản cũ cùng tồn tại | Tính peak disk, tăng volume hoặc điều chỉnh lịch rewrite |
| Replica full sync nhiều lần làm RAM và network tăng | Replica mất kết nối, backlog không đủ hoặc khôi phục khó khăn | Kiểm tra replication backlog, kết nối, băng thông, COW và vùng lỗi |
| Cache vẫn nhanh nhưng DB gốc bị quá tải khi đầy RAM | Eviction tăng, cache hit giảm đột ngột | Tăng dung lượng hoặc thay TTL/eviction, bảo vệ downstream bằng giới hạn tải |
| Sau failover hệ thống chậm dù vẫn còn replica | Replica trước đó chỉ được cấp đủ tài nguyên để đồng bộ | Cấp tài nguyên theo vai trò primary có thể nhận sau failover |

## 12. Bài tập áp dụng

**Bài 1 — RAM cho cache.** Một Redis cache có <code>used_memory</code> 7 GiB, RSS 8 GiB, COW đỉnh đo được 2 GiB, OS và agent khác dùng 1 GiB, dự phòng vận hành cần 2 GiB. Hãy tính RAM tối thiểu theo mô hình cộng ngân sách. **Gợi ý:** khoảng 13 GiB; nếu cấp host 16 GiB còn khoảng trống để kiểm tra bằng tải đỉnh. Trước khi cộng, xác nhận COW có phản ánh trong RSS đang đo hay là đỉnh riêng tại một thời điểm khác, tránh đếm trùng.

**Bài 2 — CPU theo shard.** Cluster có 4 master nhưng một shard nhận 65% QPS do ứng dụng gắn hash tag giống nhau cho nhiều khóa. Thêm 4 vCPU vào mỗi host có chắc giải quyết được p99 cao không? **Gợi ý:** không; phải đo mức bão hòa của luồng xử lý shard đó, phân phối slot/khóa và sửa cách đặt hash tag nếu nghiệp vụ cho phép.

**Bài 3 — disk và HA.** Một primary có AOF hiện tại 8 GiB, RDB 5 GiB; rewrite cao điểm tạo thêm 7 GiB và cần giữ 25% dung lượng volume còn trống. Replica của primary đặt cùng host. Hãy tính dung lượng tối thiểu và chỉ ra rủi ro HA. **Gợi ý:** 8 + 5 + 7 = 20 GiB; để 25% trống cần volume tối thiểu khoảng 26,7 GiB, nên chọn bậc dung lượng cao hơn. Đặt replica cùng host không chịu được lỗi toàn host.

Khi đưa kết quả vào tài liệu vận hành, ghi thêm **bằng chứng đo** (các chỉ số và biểu đồ trong giờ cao điểm), **cấu hình được kiểm chứng** và **điều kiện cần mở rộng**. Đây là cơ sở để cấp CPU, RAM và ổ đĩa theo nhu cầu thật của Redis, đồng thời giữ đủ năng lực dự phòng cho lưu bền và phục hồi.
