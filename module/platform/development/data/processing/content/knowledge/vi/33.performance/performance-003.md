# Khoanh vùng nút thắt CPU, bộ nhớ, I/O và mạng

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **triệu chứng hiệu năng** với **tài nguyên hoặc công đoạn thực sự giới hạn thông lượng** của pipeline.
2. Thiết lập phép đo có thể lặp lại cho thông lượng, độ trễ, hàng đợi, CPU, bộ nhớ, GC, I/O và mạng.
3. Khoanh vùng công đoạn chậm trong luồng chuẩn hóa, lọc, biến đổi, join, gom nhóm, tổng hợp và xuất bản dữ liệu.
4. Diễn giải bằng chứng từ Java Flight Recorder (JFR), thread dump, số liệu JVM và hệ điều hành mà không nhầm “thời gian chờ” với “thời gian tính toán”.
5. Thiết kế phép thử thay đổi **một biến tại một thời điểm**, chứng minh nút thắt đã dịch chuyển và kiểm tra tính đúng đắn của kết quả sau tối ưu.
6. Áp dụng cách chẩn đoán cho Java Collections và Stream API, rồi mở rộng sang batch, streaming và xử lý phân tán.

## 1. Vấn đề thực tế: pipeline chậm chưa chắc vì CPU

Trong module **DATA_PROCESSING**, một pipeline có thể đọc dữ liệu, chuẩn hóa kiểu, lọc và loại trùng, join với thông tin tham chiếu, nhóm/tổng hợp bằng Java Collections hoặc Stream API, rồi ghi kết quả. Khi độ trễ tăng, dễ kết luận ngay rằng “Java chậm” và thử tăng số thread, thêm `parallelStream()` hoặc nâng bộ nhớ JVM. Những điều chỉnh này đôi khi không có tác dụng, thậm chí làm hàng đợi, retry và áp lực GC lớn hơn.

Giả sử pipeline nhận 8.000 sự kiện/giây nhưng chỉ công bố được 4.500 sự kiện/giây. Có ít nhất bốn giả thuyết khác nhau:

- **CPU:** bước phân tích JSON, regex, chuẩn hóa thời gian hoặc phép biến đổi sử dụng hết năng lực tính toán hiện có.
- **Bộ nhớ:** tốc độ cấp phát lớn, nhiều đối tượng sống lâu, GC hoặc paging làm giảm thời gian xử lý hữu ích.
- **I/O lưu trữ:** đọc file, truy vấn cơ sở dữ liệu, ghi batch hoặc `fsync` khiến công đoạn chờ lâu.
- **Mạng:** dịch vụ enrichment, kết nối tới broker/sink, DNS, TCP hoặc giới hạn kết nối làm request chậm.

Các giả thuyết có thể đồng thời đúng. **Nút thắt** là giới hạn đang chi phối kết quả ở tải và cấu hình hiện tại. Tài nguyên có mức sử dụng cao chỉ là một dấu hiệu; cần nối dấu hiệu đó với hàng đợi, thời gian chờ và năng lực hoàn tất của công đoạn.

### 1.1. Bốn khái niệm cần tách biệt

| Khái niệm | Nghĩa | Ví dụ |
| --- | --- | --- |
| **Triệu chứng** | Điều người dùng/hệ thống nhận thấy | `p99` độ trễ tăng lên 3 giây. |
| **Chỉ báo** | Số đo cho thấy điểm bất thường | Hàng đợi trước bước join tăng liên tục. |
| **Giả thuyết** | Nguyên nhân cần kiểm chứng | Pool kết nối tới kho tham chiếu bị bão hòa. |
| **Nút thắt đã xác nhận** | Tăng khả năng phục vụ tại đây làm cải thiện chỉ tiêu đích dưới phép thử có kiểm soát | Batching 100 khóa/lượt giảm số request và làm hàng đợi ngừng tăng. |

Không đồng nhất “stage có thời gian lớn nhất” với “stage giới hạn thông lượng” khi các stage chạy song song hoặc chồng lấp. Phải quan sát **mức sử dụng năng lực, nhịp nhập/xuất và sự hình thành hàng đợi** theo cùng khoảng thời gian.

## 2. Phác họa đường đi và ranh giới đo

Một sơ đồ tối thiểu giúp định vị nơi phát sinh hàng đợi:

```text
                  nguồn dữ liệu
                       |
                       v
           [đọc / giải mã]          (CPU + file/network I/O)
                       | q1
                       v
           [chuẩn hóa / lọc]        (CPU + cấp phát bộ nhớ)
                       | q2
                       v
           [khử trùng / join]       (CPU + state + database/network)
                       | q3
                       v
           [gom nhóm / tổng hợp]    (CPU + heap + state)
                       | q4
                       v
           [batch ghi / xuất bản]   (file/network I/O + ACK/commit)
                       |
                       v
                     đích
```

`q1`–`q4` tượng trưng cho hàng đợi hoặc ranh giới bàn giao; không phải pipeline nào cũng có hàng đợi thật giữa mọi bước. Với `stream().map(...).filter(...).collect(...)` chạy tuần tự, các phép toán trung gian thường được thực hiện *lazy* và hợp nhất trong một lần duyệt; cần tự đặt mốc đo hoặc tách workload khi muốn đo chi phí của từng biến đổi.

Ở mỗi ranh giới nên thống nhất:

- **Input:** số bản ghi, số byte, lô/partition/cửa sổ, phiên bản schema.
- **Output:** accepted, filtered, rejected, duplicate, số bản ghi được commit; định nghĩa đơn vị đếm.
- **Thời gian:** thời gian xếp hàng, thời gian xử lý công đoạn, thời gian chờ I/O, thời gian từ nguồn đến kết quả.
- **Tài nguyên:** CPU core/quota, heap và GC, RSS/native memory, đọc/ghi file, network RTT/throughput, số kết nối.
- **Trạng thái:** queue depth, in-flight requests, retry, checkpoint age, watermark lag, số key đang giữ.
- **Tính đúng:** đối soát số lượng, khóa, tổng theo nhóm và chính sách khử trùng/idempotency.

Nếu mỗi stage biến đổi số lượng bản ghi, **thông lượng đầu vào và thông lượng đầu ra cần được ghi riêng**. Bước lọc có thể nhận 10.000 bản ghi/giây và chỉ xuất 2.000 bản ghi/giây mà vẫn hoạt động hoàn toàn đúng.

## 3. Chọn chỉ tiêu đích trước khi tối ưu

### 3.1. Throughput, latency và độ trễ backlog

- **Throughput đầu vào:** bản ghi hoặc byte đọc được mỗi giây, thường ghi kèm `source`.
- **Throughput đầu ra:** bản ghi/nhóm/lô được công bố thành công mỗi giây, không tính retry như kết quả mới.
- **Latency công đoạn:** thời gian từ lúc bắt đầu đến lúc hoàn tất stage; có thể gồm cả chờ I/O.
- **Queueing delay:** thời gian nằm trong hàng đợi trước khi được một worker nhận xử lý.
- **End-to-end latency:** thời gian từ một mốc nguồn xác định (ví dụ ingest) đến lúc đích commit. Cần ghi rõ đó là event-time-to-commit hay ingest-time-to-commit.
- **Lag/backlog:** phần công việc chưa hoàn tất; hữu ích với streaming và batch job có lịch chạy.

Không lấy trung bình làm đại diện cho đuôi độ trễ. Cần xem ít nhất `p50`, `p95`, `p99`, tỷ lệ timeout và độ lớn mẫu; `p99` chỉ có ý nghĩa khi số quan sát đủ nhiều và cách đo không làm rơi các request thất bại.

Ví dụ mục tiêu được đội vận hành thống nhất:

```text
Nguồn:          8.000 sự kiện/giây (bao gồm cả bản ghi lỗi)
Đầu ra:         >= 7.800 quyết định xử lý/giây (accepted + rejected)
p99 ingest->ACK: < 800 ms ở tải đã cam kết
Backlog:        không tăng liên tục sau giai đoạn khởi động
Đúng đắn:       đủ số đếm, không ghi trùng, tổng và khóa đúng
```

Các ngưỡng này chỉ để minh họa. **SLO cần đo trên cùng môi trường, tải, phiên bản và định nghĩa kết quả**; nếu không, so sánh trước/sau không có giá trị.

### 3.2. Công thức định hướng, không thay thế phép đo

Với hệ thống đủ ổn định, định luật Little cho quan hệ xấp xỉ:

\[
L = \lambda W
\]

Trong đó `L` là số công việc trung bình đang nằm trong hệ thống, `λ` là tốc độ hoàn tất trung bình và `W` là thời gian trung bình trong hệ thống. Nếu hệ thống có tải đến cao hơn năng lực phục vụ trong thời gian dài, queue sẽ tăng và độ trễ cũng có xu hướng tăng.

Ví dụ khi thông lượng ổn định `λ = 1.000 request/s`, thời gian trung bình `W = 0,2 s` thì số request trung bình trong hệ thống khoảng `200`. Công thức này **không xác định trực tiếp nguyên nhân chậm** và không được áp dụng như một đẳng thức tĩnh khi backlog tăng mãi, sample bị mất hoặc dùng sai phạm vi.

Với một pipeline tuần tự, thời gian trên đường đi của **một bản ghi** có thể phân rã gần đúng:

\[
T_{e2e} \approx T_{queue} + T_{CPU} + T_{I/O-wait} + T_{network-wait} + T_{commit}
\]

Phân rã chỉ để nhận diện các nhóm thời gian. Với pipeline đa luồng, async hoặc nhiều nhánh xử lý song song, tổng thời gian của mọi stage **không bằng** thời gian e2e; một phần thời gian trùng nhau. Hãy đo critical path hoặc trace theo bản ghi/lô.

## 4. Ma trận nhận diện CPU, bộ nhớ, I/O và mạng

| Giới hạn nghi vấn | Dấu hiệu hỗ trợ | Phép đo/xác nhận | Cách hiểu sai thường gặp |
| --- | --- | --- | --- |
| **CPU** | CPU tiến sát quota/khả năng cấp phát, run queue tăng; JFR có nhiều execution samples ở parse/regex/aggregation. | CPU time/thread, JFR CPU profile, throughput theo số core, CPU throttling. | Tổng CPU thấp nghĩa là không có thread nào bị nghẽn CPU: có thể chỉ một core nóng. |
| **Heap/GC** | Allocation rate cao, GC pause hoặc GC CPU lớn, old-gen tăng, throughput giảm theo thời gian. | JFR allocation/GC, heap usage after GC, GC logs, live-set, số đối tượng, RSS. | Heap dùng nhiều là memory leak; cache hoạt động bình thường cũng dùng nhiều heap. |
| **Native memory/paging** | RSS cao dù heap nhỏ, page fault/swap, direct buffers, thread stacks hoặc metaspace lớn. | RSS/cgroup, Native Memory Tracking nếu đã bật, direct buffer metrics, swap. | Chỉ tăng `-Xmx` là giải quyết mọi lỗi OOM. |
| **I/O lưu trữ** | Thời gian đọc/ghi hoặc fsync cao, throughput disk chạm ngưỡng, nhiều task chờ DB/file. | Latency I/O, số byte, IOPS, `iostat`, JFR FileRead/FileWrite, pool DB. | CPU `iowait` cao tự nó chứng minh disk của tiến trình Java là nút thắt. |
| **Mạng/dịch vụ ngoài** | Socket read/connect chậm, timeout/retry tăng, connection pool bão hòa, RTT hoặc retransmit tăng. | JFR SocketRead/SocketWrite, tracing RPC, pool, network bytes, RTT, status code. | Network interface chưa đầy băng thông nên dịch vụ ngoài không thể chậm. |

Một số tài nguyên liên quan chặt chẽ: trả JSON lớn làm **mạng**, **cấp phát**, **GC** và **CPU parse** cùng tăng. Cần đo theo request/bản ghi và thử từng giả thuyết.

### 4.1. Dấu hiệu quan sát khác bằng chứng nhân quả

Một thread `WAITING` có thể đang đợi công việc mới, khóa, `Future` hoặc mạng; không mặc định đó là nút thắt. Một thread `RUNNABLE` trong thread dump cũng không đảm bảo đang tiêu thụ CPU vì có thể ở lời gọi native. Tập hợp **CPU samples + wall-clock waits + queue + lưu lượng** mới cho nhận định vững hơn.

## 5. Quy trình khoanh vùng theo từng vòng thực nghiệm

### Bước 1. Cố định mục tiêu và điều kiện thử

Ghi phiên bản ứng dụng và JDK, cấu hình heap/GC, số worker, CPU quota, dataset, dữ liệu tham chiếu, mức concurrency, batch size, cấu hình sink và môi trường mạng.

- Có giai đoạn khởi động đủ để JIT, connection pool và cache ổn định nếu định đo trạng thái chạy lâu.
- Có lần đo cold-start riêng nếu khởi động nhanh là yêu cầu.
- Tải thử phản ánh phân phối thực: tỷ lệ bản ghi sai, trùng khóa, hot key, kích thước payload và tỷ lệ join miss.
- Ghi cả tỷ lệ lỗi và timeout; bỏ các request lỗi khỏi phép đo sẽ làm latency trông đẹp giả.

### Bước 2. Lập baseline đầu cuối

Trong cùng khoảng thời gian, ghi throughput, p50/p95/p99, queue depth, CPU, heap/GC, disk và network. Ghi **input và committed output**. Nếu tải đầu vào thay đổi, dùng đơn vị bản ghi/giây cùng kích thước payload thay vì chỉ so tổng thời gian.

### Bước 3. Tìm hàng đợi đang tăng hoặc công đoạn cạn năng lực

Nếu đầu vào của stage lớn hơn đầu ra trong nhiều khoảng thời gian liên tiếp, backlog phía trước stage có thể tăng. Theo dõi hàng đợi **trước và sau** stage để xác định điểm bắt đầu tăng trễ. Với pipeline không có hàng đợi riêng, đo thời gian từng stage và thời gian toàn lô; xem biến động theo kích thước input.

Kiểm tra CPU có bị giới hạn bởi core/quota, hay worker bị chặn bởi pool kết nối, semaphore, disk hoặc broker. Trong pipeline phân tán, đo per-partition/per-worker để tránh số trung bình che một partition nóng.

### Bước 4. Dùng bằng chứng cấp thấp theo giả thuyết

- Nghi CPU → JFR ExecutionSample, CPU time theo thread, flame graph.
- Nghi heap/GC → allocation profile, GC logs, retained heap và kích thước cấu trúc dữ liệu.
- Nghi disk/DB → FileRead/FileWrite, I/O latency histogram, connection pool, truy vấn chậm.
- Nghi mạng → socket latency, network bytes/RTT, pool chờ kết nối, response từ downstream.

### Bước 5. Thử một thay đổi có giới hạn

Chẳng hạn: tăng batch size **một mức**, bật cache reference với TTL, thêm index DB, giảm tạo đối tượng tạm, giới hạn số request concurrent, hay thay cấu trúc dữ liệu. Đo lại trong cùng điều kiện. Khi tối ưu một stage, nút thắt có thể chuyển sang stage khác.

### Bước 6. Kiểm tra đúng đắn và khả năng phục hồi

Đảm bảo accepted/filtered/rejected, số nhóm, tổng, tính duy nhất, watermark, số commit, retry và idempotency không đổi ngoài chủ ý nghiệp vụ. Giải pháp “nhanh hơn” nhờ bỏ kiểm tra dữ liệu hoặc ghi thiếu bản ghi không phải tối ưu hợp lệ.

## 6. Khoanh vùng nút thắt CPU

CPU-bound có nghĩa là **tốc độ hoàn thành bị giới hạn bởi khả năng tính toán sẵn có** dưới tải đang xét.

### 6.1. Thao tác thường ăn CPU trong DATA_PROCESSING

- Phân tích và chuẩn hóa hàng triệu chuỗi, ngày/giờ, số thập phân, JSON/CSV.
- Sắp xếp toàn bộ `sorted()` hoặc `distinct()` với số lượng lớn, đặc biệt khi comparator phức tạp.
- Băm, so sánh khóa trong `HashMap`, `groupingBy`, `toMap`; khóa có `equals/hashCode` tốn kém.
- Regex áp dụng nhiều lần, nhất là regex có rủi ro backtracking.
- Nén, mã hóa, ký số, serialization/deserialization cho dữ liệu lớn.
- Join bằng vòng lặp lồng nhau độ phức tạp gần `O(N×M)` thay vì dùng chỉ mục băm cho quan hệ phù hợp.
- Tính lại dữ liệu giống nhau, ví dụ parse timestamp hai lần ở hai stage.

### 6.2. Bằng chứng cần ghép

1. Throughput không tăng khi tải vào tăng, CPU theo **quota** đã chạm giới hạn hoặc có một core/thread nóng.
2. JFR CPU profile cho thấy phần lớn samples tập trung vào một số stack của pipeline.
3. Ít thời gian chờ kết nối/disk hơn so với thời gian CPU ở critical path.
4. Cải thiện phép tính nóng làm giảm CPU time mỗi bản ghi và tăng output hợp lệ trong cùng tải.

Ví dụ: container được cấp **2 vCPU**; dashboard host hiển thị 15% CPU trên máy 16 core không có nghĩa là ứng dụng rảnh. Cần xem giới hạn CPU cgroup và tỷ lệ bị throttling. Với workload một luồng, dù máy có 32 core, chỉ một luồng tính toán nóng vẫn có thể giới hạn năng lực.

### 6.3. Tối ưu theo chứng cứ

- Dùng `Map` được xây trước cho join theo khóa khi phù hợp cardinality và bộ nhớ, thay vì quét danh sách tham chiếu cho từng bản ghi.
- Tránh `sorted()` trên toàn bộ đầu vào khi chỉ cần top-K; dùng cấu trúc bounded heap nếu được phép về nghiệp vụ.
- Tránh parse/chuyển đổi lặp, cache dữ liệu bất biến có giới hạn; không cache vô thời hạn cho dữ liệu có phiên bản.
- Xem xét vòng lặp có biến cục bộ và primitive streams khi boxing, lambda allocation hoặc collector thực sự xuất hiện trong profile.
- Chỉ thử `parallelStream()` khi phép biến đổi độc lập, CPU đủ core, chi phí phân chia đáng kể và kết quả hợp nhất đúng. Parallelism có thể tăng contention, memory và I/O load; không phải nút chữa chung.

## 7. Khoanh vùng nút thắt heap, GC và native memory

Bộ nhớ có hai vai trò: **dung lượng chứa trạng thái** và **chi phí cấp phát/thu gom**. Heap cao không tự động là lỗi; phải xem heap sau GC, allocation rate, thời gian GC và ảnh hưởng tới thông lượng.

### 7.1. Những điểm gây áp lực bộ nhớ

| Cấu trúc/thói quen | Rủi ro |
| --- | --- |
| `Files.readAllLines(...)` với file lớn | Toàn bộ dữ liệu và các chuỗi nằm trong heap cùng lúc. |
| `stream().toList()` qua nhiều stage | Giữ nhiều danh sách trung gian sống đồng thời. |
| `groupingBy` trên khóa cardinality rất lớn | Bản đồ nhóm lớn, áp lực heap và GC. |
| `distinct()`/join giữ tất cả key | State tăng theo số lượng khóa khác nhau. |
| Cache tham chiếu không giới hạn | Giữ bản ghi cũ làm live-set tăng. |
| Executor queue không giới hạn | Công việc đến nhanh hơn khả năng xử lý, giữ payload trong RAM. |
| Batch gom quá lớn | Tăng peak heap, payload serialization và retry cost. |
| Direct buffers, thread stacks, native libraries | RSS tăng ngoài `-Xmx`. |

### 7.2. Phân biệt allocation pressure với memory leak

- **Allocation pressure:** cấp phát đối tượng tạm rất nhiều, sau GC live-set có thể ổn định; CPU/GC vẫn cao.
- **Live-set lớn hợp lệ:** trạng thái dedup/window hoặc cache thực sự cần thiết; dữ liệu sau GC lớn nhưng tương ứng số khóa và TTL đã công bố.
- **Memory leak:** live-set/retained objects tăng không giải thích được bởi workload hoặc không giảm sau khi dữ liệu hết vòng đời; cần so sánh ở tải và trạng thái tương đương.
- **Native memory/RSS:** `-Xmx=2g` không có nghĩa tiến trình chỉ dùng 2 GiB. Còn metaspace, code cache, buffer trực tiếp, thread stacks và vùng native khác.

Với streaming, kiểm tra TTL, cleanup state, watermark tiến, số cửa sổ đang mở, số key duy nhất và kích thước checkpoint. Nếu watermark dừng, state có thể không được giải phóng dù tốc độ nhận sự kiện không tăng.

### 7.3. Kiểm chứng đúng cách

Theo dõi heap sau GC, số lượng/lượng dữ liệu trong state, allocation rate theo class/stage, pause distribution và RSS/container limit. Nếu thay `toList()` bằng xử lý từng chunk giảm đỉnh heap nhưng throughput không đổi, đó vẫn là cải thiện quan trọng cho độ ổn định; không nên tự báo rằng CPU đã nhanh hơn.

Với heap dump, chú ý kích thước, ảnh hưởng lên tiến trình, quyền truy cập vì có thể chứa dữ liệu khách hàng. Trên môi trường production, cân nhắc snapshot có kiểm soát và các công cụ ít xâm lấn trước.

## 8. Khoanh vùng nút thắt I/O lưu trữ và cơ sở dữ liệu

I/O-bound có nghĩa là thời gian hoàn tất bị chi phối bởi **đọc/ghi hoặc chờ hệ thống lưu trữ** hơn là tính toán.

### 8.1. Những vị trí cần kiểm tra

- Đọc file nhỏ lẻ so với đọc tuần tự theo block; số lần gọi hệ thống và kích thước mỗi lần.
- Ghi lẻ từng bản ghi so với ghi batch; thời gian `flush`, commit, `fsync` và độ bền mong đợi.
- Truy vấn N+1 khi enrich từng record; số lượng query và pool connection.
- Thiếu index hoặc query scan toàn bảng; chờ khóa, transaction, I/O của database.
- Checkpoint/state snapshot quá lớn và chồng lấp với hoạt động xử lý chính.
- Mức độ concurrency vượt IOPS/dịch vụ, gây hàng đợi và tăng tail latency.

### 8.2. Quan sát

| Dấu hiệu | Bằng chứng cần tìm |
| --- | --- |
| Read latency tăng | Histogram read p95/p99, bytes và request size, JFR file read hoặc DB trace. |
| Write throughput thấp | Bytes written/s, số batch/s, commit latency, số lần flush/fsync. |
| Nhiều task đang chờ connection | Pool active/idle/waiting và wait duration, không chỉ nhìn CPU thấp. |
| Disk queue dài | IOPS, latency, `%util` theo thiết bị, giới hạn storage của container/VM. |
| DB CPU cao và query chậm | Query plan, rows scanned, lock wait; không gọi tất cả là “disk”. |

`iowait` phản ánh thời gian CPU chờ I/O trong một số bối cảnh hệ điều hành; nó không gắn riêng cho tiến trình Java và không đủ để chứng minh disk của ứng dụng là nút thắt. Dùng thêm metrics từ filesystem, database và instrumentation của stage.

### 8.3. Thử nghiệm xác nhận

Đo khi tăng batch size từ 1 lên 50, trong giới hạn transaction và bộ nhớ. Nếu số round-trip giảm, output throughput tăng, latency commit giảm và số đếm/độ bền không đổi, giả thuyết chi phí gọi I/O lặp lại được ủng hộ. Nếu batch lớn gây p99 tăng hoặc mất nhiều dữ liệu khi retry, cần xác định tradeoff dựa trên SLO.

## 9. Khoanh vùng nút thắt mạng và downstream

Mạng có thể giới hạn do **băng thông**, **độ trễ mỗi round-trip**, **kết nối**, **dịch vụ bên nhận** hoặc **chính sách giới hạn**. Các nguyên nhân này dẫn đến giải pháp khác nhau.

### 9.1. Các trường hợp hay gặp

1. Enrichment gọi REST cho từng sự kiện: 10.000 sự kiện tạo 10.000 request, chi phí RTT áp đảo.
2. Pool HTTP/JDBC tối đa 8 kết nối: thêm 100 thread chỉ làm hàng đợi chờ pool tăng.
3. Broker/sink trả ACK chậm hoặc bị rate limit: in-flight đạt trần, retry/backoff chiếm thời gian.
4. DNS/TLS handshake lặp do không tái sử dụng kết nối.
5. Payload lớn và serialization nặng: tốn network bytes lẫn CPU và heap.
6. Mạng giữa node khi shuffle/join phân tán: serialization và data skew làm một số partition chậm.

### 9.2. Phân biệt nguyên nhân

| Quan sát | Giả thuyết tiếp theo |
| --- | --- |
| Latency trước khi lấy connection cao | Pool quá nhỏ, rò rỉ connection, giới hạn admission hoặc request quá chậm. |
| Connection có sẵn nhưng chờ phản hồi lâu | RTT, server downstream, query chậm, rate limit hoặc lỗi mạng. |
| Throughput mạng tiến sát giới hạn NIC | Bandwidth, payload size, compression tradeoff. |
| Nhiều retransmission/timeouts | Loss/congestion hoặc sức khỏe đường truyền; đối chiếu cả hai đầu. |
| HTTP 429/503 tăng | Rate limit/overload; kiểm tra retry có giới hạn, backoff và circuit breaker. |
| SocketRead dài nhưng CPU Java thấp | Thời gian chờ nhận dữ liệu; đo service bên nhận và pool. |

Một server có RTT 50 ms, xử lý tuần tự một request/lần có trần lý thuyết khoảng 20 request/s (chưa tính server time); tăng concurrency có thể che latency nhưng phải tôn trọng giới hạn server/pool và bộ nhớ. Con số này chỉ là mô hình đơn giản; HTTP multiplexing, batching và concurrency thay đổi bài toán.

**Cảnh báo đo lường:** thời gian `HttpClient.send()` trong một thread bao gồm đợi connection, DNS/TLS, network và server. Không gọi toàn bộ đó là “network transit”. Để phân rã, cần tracing và metric từ client, pool, gateway và downstream.

## 10. Công cụ điều tra Java/JVM và hệ điều hành

Các lệnh dưới đây là ví dụ thao tác trên một môi trường có quyền tương ứng. Không cần chạy tất cả cho mỗi sự cố; bắt đầu từ giả thuyết cụ thể. Tên event, cách bật JFR và quyền attach phụ thuộc phiên bản JDK/cấu hình runtime.

### 10.1. Java Flight Recorder

JFR giúp liên hệ CPU samples, allocation, GC, thread park và những sự kiện I/O hỗ trợ trên runtime:

```bash
# Bắt đầu ghi 120 giây cho một tiến trình Java đang chạy.
jcmd <PID> JFR.start name=DataProcessingDiag settings=profile \
    duration=120s filename=processing-diag.jfr

# Xem danh sách/bản ghi đã tạo sau khi hoàn tất.
jfr summary processing-diag.jfr

# Chỉ in những loại event đã được ghi trong file.
jfr print --events jdk.ExecutionSample,jdk.GarbageCollection,jdk.SocketRead,jdk.FileRead \
    processing-diag.jfr
```

`settings=profile` thường thu nhiều thông tin hơn `default`, cũng có thêm overhead. Không phải mọi event đều được bật hoặc có mẫu trong một file; `jfr summary` cho biết dữ liệu thực sự hiện diện. Có thể dùng **Java Mission Control (JMC)** hoặc công cụ phân tích JFR thích hợp để xem hot methods, allocation và call stacks.

Với truy vấn theo thời điểm, đồng bộ timestamp và cửa sổ lấy mẫu với biểu đồ throughput/lag để tránh so dữ liệu ở hai đợt tải khác nhau.

### 10.2. Thread dump, heap và GC

```bash
# Xem thread stack và trạng thái.
jcmd <PID> Thread.print

# Thông tin heap (tùy collector/JDK).
jcmd <PID> GC.heap_info

# Tóm tắt GC định kỳ trong 10 lần, mỗi lần cách 1 giây.
jstat -gcutil <PID> 1000 10
```

Nếu cần theo dõi GC lâu dài, có thể bật unified GC logging khi khởi động, ví dụ Java 17:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags \
     -jar data-processing.jar
```

Lệnh khởi động này là ví dụ cấu hình logging, không chỉ dẫn thay thế lệnh chạy của dự án. Thread dump là một **ảnh chụp**; muốn kết luận thread nóng hoặc đang chờ kéo dài phải đối chiếu nhiều mẫu và CPU/time metrics.

### 10.3. Chỉ số hệ điều hành

Ví dụ trên Linux khi có các tiện ích tương ứng:

```bash
# Theo dõi CPU, bộ nhớ, đĩa của tiến trình.
pidstat -u -r -d -p <PID> 1

# Độ trễ/độ bận thiết bị lưu trữ.
iostat -xz 1

# CPU run queue, bộ nhớ, swap, block I/O toàn máy.
vmstat 1

# Trạng thái TCP và thông tin RTT nếu hệ thống cung cấp.
ss -tin
```

`pidstat`, `iostat` thường thuộc gói `sysstat`; chúng có thể chưa được cài. Trong Kubernetes/container, đối chiếu thêm `cpu.max`, `cpu.stat`, `memory.current`/`memory.events` của cgroup tương ứng, dashboard container và giới hạn pod. Cấu trúc tệp phụ thuộc phiên bản cgroup/host.

### 10.4. Cần quan sát cả thứ bị giới hạn trước JVM

Dù stack profiler không có điểm CPU nóng, ứng dụng vẫn có thể bị chặn bởi:

- Semaphore/limiter hoặc `ThreadPoolExecutor` max active tasks.
- HTTP connection pool, JDBC pool.
- Queue capacity và cơ chế backpressure.
- Rate-limit từ broker, database, API.
- Thread bị chờ `Future.get()`/`join()`, lock, condition.
- CPU throttling trong container dù CPU tổng của host thấp.

Phép đo thời gian chờ admission/pool/queue phải có nhãn riêng, nếu không sẽ đổ nhầm mọi latency vào stage nghiệp vụ.

## 11. Java 17: đo từng stage và đối soát kết quả

Một cách bắt đầu đơn giản là đo **wall-clock thời gian một công đoạn batch** bằng `System.nanoTime()`, đồng thời ghi kích thước đầu vào/đầu ra. Ví dụ dưới đây thực hiện một pipeline dữ liệu trong bộ nhớ:

- Chuẩn hóa số tiền và mã vùng.
- Lọc chỉ đơn hàng `PAID`.
- Join với danh sách vùng tham chiếu bằng `Map`.
- Tổng hợp doanh thu theo nhóm vùng bằng Stream API.
- Kiểm tra kết quả trước khi diễn giải số liệu hiệu năng.

Các mốc đo này **chưa tách CPU time khỏi GC hay wait time**; chúng là bằng chứng ở tầng stage. Ví dụ không giả lập disk/network để tránh đánh đồng thời gian `sleep` với hiệu năng thực.

Lưu thành `PipelineStageProbeDemo.java` trong môi trường thực hành Java 17.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Supplier;
import java.util.function.ToIntFunction;
import java.util.stream.Collectors;

public class PipelineStageProbeDemo {

    record RawOrder(
            String eventId,
            String customerId,
            String regionCode,
            String amountText,
            String status
    ) {}

    record Order(
            String eventId,
            String customerId,
            String regionCode,
            BigDecimal amount,
            String status
    ) {}

    record EnrichedOrder(Order order, String regionName) {}

    record StageResult(
            String name,
            int inputUnits,
            int outputUnits,
            long elapsedNanos
    ) {}

    private static final List<StageResult> measures = new ArrayList<>();

    static <T> T measure(
            String name,
            int inputUnits,
            Supplier<T> work,
            ToIntFunction<T> outputSize
    ) {
        long started = System.nanoTime();
        T result = work.get();
        long elapsed = System.nanoTime() - started;
        measures.add(new StageResult(
                name, inputUnits, outputSize.applyAsInt(result), elapsed
        ));
        return result;
    }

    static List<RawOrder> fixture(int count) {
        List<RawOrder> rows = new ArrayList<>(count);
        for (int i = 0; i < count; i++) {
            String amount = String.format(
                    Locale.ROOT, "%d.%02d", 1 + (i % 20), i % 100
            );
            rows.add(new RawOrder(
                    "e-" + i,
                    "c-" + (i % 100),
                    " R" + (i % 4) + " ",
                    amount,
                    i % 4 == 0 ? "CANCELLED" : "PAID"
            ));
        }
        return rows;
    }

    static Order normalize(RawOrder raw) {
        return new Order(
                raw.eventId().trim(),
                raw.customerId().trim(),
                raw.regionCode().trim(),
                new BigDecimal(raw.amountText().trim()),
                raw.status().trim()
        );
    }

    private static void check(boolean value, String label) {
        if (!value) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        // Fixture được tạo ngoài thời gian các stage; không tính là I/O nguồn.
        List<RawOrder> input = fixture(20_000);

        Map<String, String> regionCatalog = Map.of(
                "R0", "Bac",
                "R1", "Nam",
                "R2", "Dong",
                "R3", "Tay"
        );

        List<Order> normalized = measure(
                "normalize",
                input.size(),
                () -> input.stream()
                        .map(PipelineStageProbeDemo::normalize)
                        .toList(),
                List::size
        );

        List<Order> selected = measure(
                "filter",
                normalized.size(),
                () -> normalized.stream()
                        .filter(order -> order.status().equals("PAID"))
                        .toList(),
                List::size
        );

        List<EnrichedOrder> joined = measure(
                "join",
                selected.size(),
                () -> selected.stream()
                        .map(order -> new EnrichedOrder(
                                order, regionCatalog.get(order.regionCode())
                        ))
                        .toList(),
                List::size
        );

        check(joined.stream().noneMatch(e -> e.regionName() == null),
                "reference join must be complete");

        Map<String, BigDecimal> totals = measure(
                "aggregate",
                joined.size(),
                () -> joined.stream()
                        .collect(Collectors.groupingBy(
                                EnrichedOrder::regionName,
                                TreeMap::new,
                                Collectors.mapping(
                                        e -> e.order().amount(),
                                        Collectors.reducing(
                                                BigDecimal.ZERO,
                                                BigDecimal::add
                                        )
                                )
                        )),
                Map::size
        );

        BigDecimal sumFromRows = joined.stream()
                .map(e -> e.order().amount())
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal sumFromGroups = totals.values().stream()
                .reduce(BigDecimal.ZERO, BigDecimal::add);

        check(normalized.size() == input.size(),
                "normalization count");
        check(selected.size() == 15_000, "filter count");
        check(joined.size() == selected.size(), "join count");
        check(totals.size() == 3, "group count");
        check(sumFromRows.compareTo(sumFromGroups) == 0,
                "reconciliation");
        check(sumFromGroups.compareTo(new BigDecimal("172500.00")) == 0,
                "expected aggregate total");

        System.out.println("accepted=" + joined.size());
        System.out.println("groups=" + totals.size());
        System.out.println("sum=" + sumFromGroups.toPlainString());

        for (StageResult stage : measures) {
            System.out.printf(
                    Locale.ROOT,
                    "%-10s input=%6d output=%6d wallMs=%9.3f%n",
                    stage.name(),
                    stage.inputUnits(),
                    stage.outputUnits(),
                    stage.elapsedNanos() / 1_000_000.0
            );
        }
        System.out.println("CHECKS=PASS");
    }
}
```

Dạng đầu ra mong đợi (**thời gian đo thay đổi theo máy và lần chạy**):

```text
accepted=15000
groups=3
sum=172500.00
normalize  input= 20000 output= 20000 wallMs= ...
filter     input= 20000 output= 15000 wallMs= ...
join       input= 15000 output= 15000 wallMs= ...
aggregate  input= 15000 output=     3 wallMs= ...
CHECKS=PASS
```

Lưu ý các số `input`/`output` trong stage `aggregate` có **đơn vị khác nhau**: input là số bản ghi, output là số nhóm. `elapsedNanos` là thời gian đồng hồ bao gồm cả khả năng bị scheduler tạm dừng, JIT và GC. Ví dụ này chỉ có một lần đo, nên **không thể dùng để tuyên bố stage nào chắc chắn nhanh/chậm hơn**. Để benchmark cần warmup, nhiều lần lặp, kiểm soát workload và profiler/JMH phù hợp.

Trong sản phẩm thực, nên đóng gói phép đo thành abstraction stage riêng, xử lý cả trường hợp stage ném lỗi và thống kê phân vị latency nếu các batch có kích thước đa dạng. Không giữ vô hạn toàn bộ trace hay nhãn `eventId` trên metrics.

### 11.1. Cách biến số đo thành giả thuyết

Giả sử sau nhiều lần đo với dataset tương đương, thời gian `normalize` tăng gần tuyến tính theo số dòng, CPU quota luôn đầy và JFR cho thấy nhiều sample tại `BigDecimal(String)`. Có cơ sở thử tối ưu input schema/parse hoặc giảm chuyển đổi lặp.

Nếu `join` tăng mạnh nhưng CPU thấp, trong ví dụ trên nó chỉ tra `Map` nội bộ; cần kiểm tra GC và dữ liệu/`HashMap` hơn là kết luận “network”. Trong pipeline thật nếu join gọi API/DB, phải đo riêng **queue chờ pool**, **thời gian request**, **thời gian xử lý phản hồi**.

## 12. Đo I/O và network theo cùng khung thời gian

Khi stage có thao tác bất đồng bộ, thời gian bắt đầu gọi API chưa phải thời gian hoàn tất request. Cần đặt dấu thời gian ở **thời điểm hoàn tất thành công/thất bại**, đồng thời ghi queue/admission riêng nếu có.

Ví dụ ý tưởng instrument với `HttpClient.sendAsync`:

```java
long start = System.nanoTime();

java.util.concurrent.CompletableFuture<
        java.net.http.HttpResponse<String>> future =
        client.sendAsync(
                request,
                java.net.http.HttpResponse.BodyHandlers.ofString()
        );

future.whenComplete((response, error) -> {
    long elapsedNanos = System.nanoTime() - start;
    // Ghi elapsedNanos + status/exception + request type.
    // Không đặt event ID làm nhãn metric cardinality cao.
    // Không đồng nhất tổng thời gian này với TCP transit time.
});
```

Các biến `client`, `request` ở đây đại diện đối tượng đã khởi tạo trong ứng dụng thực, nên đây là **mẫu instrument**, không phải chương trình độc lập. Tùy định nghĩa, phải tách thời gian từ enqueue đến khi request bắt đầu, từ request đến response, và từ response đến commit. Với API có retry, ghi cả `attempt` và `logicalRequestId` theo hệ thống truy vết (tránh đưa ID vào nhãn metric).

Với file đọc/ghi: ghi byte count, thời gian open/read/write/flush/close nếu cần; với database: ghi `connectionAcquireMs`, `queryMs`, `rowsReturned`, transaction/commit time. Tracing distributed nên dùng span cho ranh giới gọi service, propagation context và sampling phù hợp.

## 13. Phân tích tình huống: throughput giảm vì enrichment

Giả sử kết quả quan sát sau khi hệ thống ổn định ở tải cao là:

| Số đo (minh họa) | Quan sát |
| --- | --- |
| Ingest | 8.000 event/s |
| Committed output | 4.500 event/s |
| CPU theo quota | 35% |
| GC CPU | Khoảng 2% |
| Hàng đợi trước enrichment | Tăng liên tục |
| Hàng đợi sau enrichment | Gần như trống |
| HTTP connection pool | 8/8 kết nối bận, nhiều request chờ |
| p95 enrichment request | 110 ms |
| Tỷ lệ lỗi từ downstream | Thấp, nhưng tail latency tăng khi tải cao |

**Phân tích:**

1. Hàng đợi tăng trước enrichment cho thấy stage này chưa tiêu thụ kịp tải đến.
2. CPU/GC còn dư năng lực, nên không có bằng chứng CPU/heap là giới hạn chính ở thời điểm đo.
3. Pool 8/8 bận cùng độ trễ request cao làm nổi bật khả năng giới hạn ở pool hoặc dịch vụ từ xa.
4. Cần đo riêng `connectionAcquireMs` và request time. Nếu thời gian đợi pool lớn, tăng pool có thể giúp **nếu downstream còn năng lực**. Nếu request bên nhận đã chậm, tăng kết nối có thể làm tình hình xấu thêm.
5. Một giả thuyết tối ưu khác là cache kết quả tham chiếu theo phiên bản, batch nhiều khóa/lượt và giảm số request. Kiểm tra tỷ lệ hit/miss, TTL, tính đúng của join, backlog và p99 sau thay đổi.

Không được kết luận “network bandwidth bị nghẽn” chỉ vì HTTP chậm. Nút thắt có thể là mức concurrency, database của downstream hoặc rate limit.

### 13.1. Phản chứng quan trọng

Nếu thay downstream bằng mock có độ trễ rất thấp khiến throughput tăng rõ trong cùng tải, giả thuyết giới hạn ở đường enrichment được củng cố; tuy nhiên kết quả **chưa phân biệt** hạn chế pool, network, gateway hoặc service. Cần quan sát thêm từng thành phần trước khi chọn giải pháp production.

Sau tối ưu enrichment, CPU chuẩn hóa có thể lên 90% quota và trở thành nút thắt mới. Việc nút thắt **dịch chuyển** là điều bình thường.

## 14. Phân tích tình huống: memory và GC che khuất CPU

Một batch đọc 2 triệu bản ghi bằng `readAllLines()`, tạo nhiều danh sách `toList()`, rồi `groupingBy` trên hàng trăm nghìn khóa. Ban đầu thông lượng cao; cuối batch chậm rõ, heap sau GC tăng và có những đợt GC dài.

Các giả thuyết nên kiểm tra:

- Có phải dữ liệu gốc và nhiều bản sao trung gian cùng sống tới cuối batch?
- `groupingBy` giữ quá nhiều nhóm vì khóa có cardinality lớn?
- Checkpoint hoặc cache giữ reference sau khi batch kết thúc?
- `-Xmx` và RSS có sát giới hạn container, có paging/OOM kill?
- CPU profiler thực sự cho thấy CPU do thuật toán hay GC chiếm chủ yếu?

Hướng thử: xử lý dữ liệu theo chunk, tổng hợp tăng dần vào map (nếu hợp đồng cho phép), giải phóng các danh sách trung gian, dùng streaming I/O và giới hạn số task chờ. Nhưng chunking có thể ảnh hưởng thứ tự, khử trùng và tổng chính xác nếu gộp không đúng; phải kiểm tra **partial aggregate có tính kết hợp**, chính sách làm tròn và dữ liệu trùng qua ranh giới chunk.

Một heap nhỏ có thể làm GC nhiều hơn nhưng ổn định hơn về RSS, còn heap lớn có thể giảm GC nhưng tăng rủi ro OOM trong container. Lựa chọn phải dựa trên throughput, p99, GC pauses, giới hạn bộ nhớ và dữ liệu thực.

## 15. Tối ưu ở cấp Java Collections và Stream API

| Tình huống | Điều cần đo | Can thiệp có thể thử | Rủi ro cần kiểm tra |
| --- | --- | --- | --- |
| `sorted()` toàn bộ để chọn top-K | CPU time, peak heap, input N | Bounded heap `O(N log K)` khi hợp đồng cho phép | Tie-breaker, ổn định thứ tự, dữ liệu bằng nhau. |
| `distinct()` trên đối tượng lớn | Số khóa duy nhất, heap state, `equals/hashCode` | Dùng khóa nghiệp vụ và state dedup có phạm vi rõ | Va chạm phiên bản, cập nhật/replay. |
| Join lồng nhau | CPU và độ phức tạp theo N/M | Index tham chiếu bằng `Map` nếu cardinality đúng | Thiếu/trùng khóa, memory của index. |
| `groupingBy` nhiều nhóm | Heap, allocation, thời gian merge | Incremental aggregate, pre-size khi có cơ sở | Merge associativity, hot key, đơn vị tiền tệ. |
| Boxing trong stream | Allocation samples, CPU hotspot | Primitive stream hoặc vòng lặp | Độ rõ ràng, overflow và khác biệt ngữ nghĩa. |
| `parallelStream()` | CPU utilization, merge contention, output order | Chỉ tăng parallelism với workload CPU-bound phù hợp | ForkJoinPool chung, I/O blocking, state dùng chung. |
| Đọc toàn bộ file | RSS, GC, I/O latency | Stream/chunk input, đóng resource đúng | File handle, backpressure, thứ tự, replay. |
| Quá nhiều request remote | In-flight, RTT, p99, pool wait | Cache có hạn, batch, concurrency bounded | Dữ liệu stale, quota, fail/retry/idempotency. |
| Ghi từng hàng | Số transaction, commit p99 | Batch insert/write | Khối lượng rollback, memory, durability. |

Đừng so một phiên bản Java Stream với một vòng lặp chỉ bằng thời gian một lần chạy. Khi chênh lệch nhỏ, noise do JIT, GC, hệ điều hành hoặc cache thường lớn hơn lợi ích giả định. Dùng JMH cho microbenchmark và đo end-to-end riêng để tránh tối ưu một hàm ít ảnh hưởng tới mục tiêu tổng thể.

## 16. Hiệu năng trong batch, streaming và xử lý phân tán

### 16.1. Batch

Batch thường bị giới hạn bởi tổng thời gian hoàn thành và mức tài nguyên cao nhất trong lô. Cần tách **thời gian đọc**, **chuẩn hóa**, **join**, **grouping**, **ghi** và **checkpoint**. Test file nhỏ và file lớn, tệp rỗng, bản ghi lỗi, số khóa duy nhất tăng và giới hạn heap.

Nếu nhiều stage được thực hiện nối tiếp, tổng thời gian gần tổng stage times; nếu đọc trước, xử lý và ghi chồng lấp theo chunk, cần phân biệt throughput pipeline với tổng latency của từng chunk.

### 16.2. Streaming

Stream xử lý liên tục có vấn đề riêng:

- **Arrival rate** biến động và burst; queue tăng dù mức trung bình cả giờ vẫn thấp.
- **Backpressure** làm upstream chậm lại; xác định stage gây áp lực trước khi tăng buffer.
- **Window/state** có thể chiếm heap/RocksDB/disk; watermark và TTL ảnh hưởng giải phóng state.
- **Late events** và update/retraction làm thay đổi số output, không thể chỉ đếm emitted records.
- **Checkpoint duration** tăng có thể làm lag, gián đoạn hoặc tăng thời gian phục hồi.
- **Retry/duplicates** làm số lần xử lý khác số bản ghi logic và số commit.

Với xử lý bất đồng bộ, đo `inFlight`, queue, timeouts, completion latency và concurrency. Không gọi `future.join()` sớm trên thread cần giải phóng năng lực tiếp nhận khi chưa cân nhắc thiết kế.

### 16.3. Phân tán

Bottleneck có thể nằm trên **một partition** dù cluster còn nhiều CPU nhàn rỗi. Theo dõi:

- Throughput, lag, CPU, heap, state bytes và shuffle bytes **theo partition/task**.
- Khóa nóng (*hot key*), dữ liệu lệch, độ lớn nhóm không đồng đều.
- Network shuffle và serialization giữa node; số request tới remote state store.
- Số lần rebalance/recovery, task retry và tác động lên tính đúng của kết quả.
- Độ trễ từng task, đặc biệt straggler ở bước cuối batch.

Tăng số worker không tự giải quyết hot key không thể chia nhỏ theo hợp đồng. Có thể phải thiết kế partial aggregation theo key có phép gộp kết hợp, song phải giữ đúng thứ tự/phiên bản/trạng thái và idempotency.

## 17. Đo hiệu năng đáng tin cậy và tránh ngụy kết luận

### 17.1. Phân biệt microbenchmark và thử nghiệm hệ thống

- **Microbenchmark:** đo một thao tác nhỏ, ví dụ `BigDecimal` parse, comparator hay lookup `Map`. Dùng JMH khi phù hợp, có warmup, nhiều lần đo/fork và kiểm soát tối ưu hóa của JIT.
- **Stage benchmark:** đo một công đoạn với input/metadata đại diện; bao gồm thời gian chuẩn bị cần thiết nếu xuất hiện trong hệ thống thật.
- **End-to-end test:** đo từ ingest tới commit, chịu ảnh hưởng network, DB, queue, GC, checkpoint và policy lỗi.
- **Load/soak test:** giữ tải đủ lâu để phát hiện tăng state, leak, backlog và tail latency.

Một tối ưu làm `map()` nhanh 30% không có nghĩa cả pipeline nhanh 30%. Nếu stage đó chiếm ít thời gian trong đường đi tổng thể, lợi ích e2e có thể rất nhỏ (tư duy theo định luật Amdahl).

### 17.2. Quy tắc thực nghiệm

1. Dùng cùng dữ liệu hoặc phân phối dữ liệu, cấu hình và mức tải khi so sánh.
2. Ghi cả throughput, latency phân vị, lỗi, CPU, GC, heap/RSS, queue và commit.
3. Tách warmup và đo ổn định; ghi kết quả của nhiều lần chạy thay vì một số duy nhất.
4. Thay một thông số chính mỗi vòng; nếu thay nhiều thông số, không thể quy nguyên nhân một cách tự tin.
5. Kiểm tra độ lớn tác động vượt noise đo lường; xem cả tình huống burst và dữ liệu sai.
6. Chạy lại hợp đồng chất lượng, phép đối soát và replay/idempotency sau tối ưu.
7. Nếu thử trên production, giới hạn phạm vi/canary và có điểm dừng khi p99, lỗi hoặc backlog xấu đi.

### 17.3. Những dấu hiệu “nhanh hơn” nhưng kết quả sai

- Bỏ qua validation hoặc record bị lỗi mà không ghi `rejected`.
- Loại bỏ khóa trùng bằng chính sách không phù hợp, mất cập nhật phiên bản.
- `parallelStream()` thay đổi thứ tự khi nghiệp vụ yêu cầu ổn định.
- Ghi output chưa commit nhưng đếm là đã công bố.
- Batch lớn làm tăng retry duplication hoặc thay đổi thời điểm đóng cửa sổ.
- Tối ưu join làm nhân dòng vì bảng tra cứu không unique.
- Cộng số tiền khác currency hoặc thay `BigDecimal` bằng `double` gây sai tổng.

Hiệu năng của DATA_PROCESSING phải được đánh giá cùng **độ chính xác dữ liệu, khả năng phục hồi và resource budget**.

## 18. Checklist chẩn đoán tại hiện trường

- [ ] Mục tiêu tối ưu đã rõ: throughput input/committed output, p95/p99 latency, backlog hoặc chi phí tài nguyên.
- [ ] Cùng cửa sổ đo và tải: phiên bản, dữ liệu, tỷ lệ lỗi, số lượng partition, concurrency, batch size, CPU quota.
- [ ] Phân biệt latency stage với thời gian chờ queue/pool và thời gian e2e.
- [ ] Có thông lượng theo stage và đúng đơn vị đo (`records`, `bytes`, `groups`, `commits`).
- [ ] Xác định hàng đợi đầu tiên tăng liên tục và stage không theo kịp tốc độ đến.
- [ ] Đối chiếu CPU core/quota/throttling và JFR CPU samples; không suy từ host CPU tổng.
- [ ] Đối chiếu allocation rate, heap sau GC, GC pauses, RSS/native memory và state size.
- [ ] Đo latency/throughput của disk, DB, transaction, commit và pool connection.
- [ ] Đo socket/HTTP/remote latency, in-flight, retry, downstream status và RTT khi cần.
- [ ] Kiểm tra hot key/straggler và tài nguyên từng partition trong xử lý phân tán.
- [ ] Có phép thử giả thuyết thay một biến và kết quả đo trước/sau.
- [ ] Kiểm tra bất biến accepted/filtered/rejected, tổng, dedup, window, checkpoint và idempotency.
- [ ] Ghi nhận nút thắt mới sau thay đổi, không cho rằng sửa một stage là xong toàn bộ hệ thống.
- [ ] Có kết quả runbook: nguyên nhân được xác nhận, bằng chứng, thay đổi, tác động và cách rollback nếu cần.

## Bài tập thực hành

### Bài tập 1: Bóc tách bằng chứng CPU

Chạy `PipelineStageProbeDemo` với các kích thước `2_000`, `20_000`, `200_000` bản ghi trên môi trường có đủ bộ nhớ. Ghi thời gian từng stage nhiều lần sau warmup, CPU usage và GC; giải thích vì sao không thể kết luận từ một lần đo. Khi tăng input mười lần, xem có stage nào tăng nhanh hơn tương ứng và đặt giả thuyết cho nguyên nhân.

### Bài tập 2: Đổi phép join

Tạo phép join bằng vòng lặp quét toàn bộ catalog cho mỗi đơn hàng; sau đó thay bằng `Map` lookup. Kiểm tra mọi khóa tham chiếu unique và tất cả bản ghi nối đúng. So sánh throughput, CPU time và peak heap; nêu trường hợp catalog quá lớn khiến `Map` không đủ bộ nhớ.

### Bài tập 3: Memory và chunk

Chuyển pipeline xử lý tất cả bản ghi thành pipeline chia chunk nhỏ. Sau mỗi chunk, gộp tổng theo vùng vào bản đồ chung. Kiểm tra tổng cuối và số accepted bằng phiên bản ban đầu; theo dõi heap peak, GC và tổng thời gian. Giải thích tại sao chunk không tự xử lý đúng dedup toàn cục nếu không có state liên chunk.

### Bài tập 4: HTTP enrichment

Trong một service thử nghiệm có thể kiểm soát, mô phỏng downstream với độ trễ cố định, concurrency limit và response 429 theo tỷ lệ xác định. Thêm `connectionAcquireMs`, `requestMs`, `queueDepth`, `inFlight`, `timeoutTotal`. Đo khi tăng concurrency, xác định điểm saturation và tối ưu bằng batching/cache có TTL. Đảm bảo source record IDs vẫn truy vết được khi một batch request lỗi.

### Bài tập 5: Chẩn đoán streaming và hot key

Sinh 90% sự kiện về một khóa và 10% cho nhiều khóa khác. So sánh lag, state size và throughput từng partition với dữ liệu phân bố đều. Thử partial aggregation hợp lệ nếu phép toán cho phép; kiểm tra tổng, replay sau checkpoint và xử lý sự kiện muộn.

## Kết luận

**Khoanh vùng nút thắt CPU, bộ nhớ, I/O và mạng** bắt đầu bằng việc xác định mục tiêu, đánh dấu ranh giới stage, đo thông lượng/hàng đợi/độ trễ và thu bằng chứng tại tài nguyên có khả năng giới hạn nhất. Với Java Collections và Stream API, cần quan sát cả độ phức tạp thuật toán, cấp phát, GC và cấu trúc dữ liệu. Khi pipeline mở rộng sang batch, streaming hoặc phân tán, cần tính thêm queue, backpressure, state, window, checkpoint, network shuffle và commit. Mỗi tối ưu chỉ có giá trị khi **chỉ tiêu đích thực sự cải thiện và kết quả xử lý vẫn đúng**.
