# Giới hạn của đo hiệu năng khi bỏ qua tranh chấp hoặc cấp phát

## 1. Một benchmark nhanh chưa chắc phản ánh hệ thống thật

Một cấu trúc dữ liệu có thể chạy rất nhanh khi chỉ có một luồng, dùng dữ liệu đã nằm trong cache và không phải cấp phát object mới. Nhưng khi nhiều luồng cùng truy cập, chúng có thể tranh chấp lock, ghi lên cùng cache line hoặc chờ allocator. Khi workload tạo nhiều object ngắn hạn, garbage collector cũng có thể làm độ trễ tăng đột biến.

Nếu benchmark bỏ qua các yếu tố này, kết quả dễ dẫn tới quyết định sai:

- Chọn cấu trúc có throughput đơn luồng cao nhưng sụt mạnh khi tăng số worker.
- Kết luận một thuật toán lock-free luôn nhanh hơn thuật toán có lock.
- Đánh giá thấp chi phí cấp phát vì benchmark tái sử dụng object.
- Không phát hiện p99 latency tăng do lock convoy hoặc garbage collection.
- Dự đoán sai khả năng mở rộng vì chỉ đo tổng thời gian, không đo độ trễ từng thao tác.

Đo hiệu năng đồng thời cần mô phỏng đúng số luồng, phân bố dữ liệu, vòng đời object và mức độ chia sẻ của workload.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Truy cập đồng thời** này giải thích giới hạn của đo hiệu năng khi bỏ qua tranh chấp hoặc cấp phát.

Sau bài học, bạn có thể:

1. Phân biệt throughput, latency và scalability.
2. Nhận diện lock contention, lock convoy và false sharing.
3. Giải thích cách allocator, object lifetime và garbage collection ảnh hưởng kết quả.
4. Hiểu queueing, Amdahl's Law và Little's Law trong benchmark.
5. Thiết kế benchmark thay đổi concurrency, contention và allocation rate.
6. Phân tích vì sao kết quả đơn luồng không dự đoán được hiệu năng nhiều luồng.
7. Báo cáo kết quả cùng p50/p95/p99, CPU, memory và allocation metrics.

## 2. Những chỉ số cần đo

Không có một con số duy nhất mô tả hiệu năng.

### 2.1. Throughput

Throughput là số thao tác hoàn thành trong một đơn vị thời gian:

\[
Throughput=\frac{\text{completed operations}}{\text{elapsed time}}.
\]

Ví dụ hệ thống hoàn thành 12 triệu thao tác trong 4 giây có throughput trung bình 3 triệu thao tác/giây.

Throughput cho biết năng lực xử lý tổng thể, nhưng không cho biết một request riêng lẻ phải chờ bao lâu.

### 2.2. Latency

Latency là thời gian từ khi một thao tác được gửi tới khi nó hoàn tất. Cần đo phân bố, không chỉ trung bình:

- p50: một nửa thao tác hoàn tất nhanh hơn hoặc bằng giá trị này.
- p95: 95% thao tác hoàn tất nhanh hơn hoặc bằng giá trị này.
- p99: 99% thao tác hoàn tất nhanh hơn hoặc bằng giá trị này.
- Maximum: độ trễ lớn nhất quan sát được trong khoảng đo.

Một benchmark có throughput cao nhưng p99 rất lớn có thể không phù hợp với dịch vụ tương tác.

### 2.3. Scalability

Scalability mô tả throughput và latency thay đổi thế nào khi tăng tài nguyên, chẳng hạn số worker hoặc CPU core.

Speedup tại p worker:

\[
Speedup(p)=\frac{Throughput(p)}{Throughput(1)}.
\]

Efficiency:

\[
Efficiency(p)=\frac{Speedup(p)}{p}.
\]

Nếu tăng từ 1 lên 8 worker mà throughput chỉ tăng 2 lần, speedup là 2 và efficiency là 25%. Phần công việc song song không tận dụng hết tài nguyên do contention, phần tuần tự hoặc giới hạn khác.

## 3. Vì sao benchmark đơn luồng gây hiểu lầm?

Benchmark đơn luồng thường không có:

- Hai worker cùng giữ một lock.
- Nhiều core cùng ghi dữ liệu gần nhau.
- Hàng đợi chờ critical section.
- Cạnh tranh bộ nhớ và cache coherence.
- Cạnh tranh allocator khi nhiều worker tạo object.
- Stop-the-world hoặc concurrent GC hoạt động dưới tải.

Một hash table có thể xử lý rất nhanh khi chỉ một worker ghi. Nhưng nếu mọi worker cùng cập nhật một bucket hoặc một counter, lock và cache line có thể trở thành điểm nghẽn.

Tương tự, một linked list có thao tác cấp phát node O(1) về mặt thuật toán, nhưng chi phí allocator, cache miss và thu hồi node có thể lớn hơn phần thao tác con trỏ.

### 3.1. Complexity không phải benchmark

Big-O mô tả tốc độ tăng theo kích thước đầu vào, không mô tả đầy đủ:

- Số cache miss.
- Số lần chờ lock.
- Số byte cấp phát.
- Chi phí đồng bộ.
- Chi phí garbage collection.
- Độ phân tán của truy cập bộ nhớ.

Hai cấu trúc đều có thao tác O(1) nhưng có thể khác nhau đáng kể khi chạy đồng thời.

## 4. Lock contention

Lock bảo vệ invariant khi nhiều worker cùng truy cập trạng thái mutable. Nhưng nếu nhiều worker cần cùng một lock, chỉ một worker có thể vào critical section tại một thời điểm.

~~~text
Worker A ----\
Worker B -----+----> [ shared lock ] ----> critical section
Worker C -----+          |
Worker D ----/           +-- chỉ một worker đi qua mỗi lần
~~~

### 4.1. Contention tăng như thế nào?

Khi số worker tăng:

1. Nhiều worker cùng yêu cầu lock.
2. Một worker vào critical section.
3. Worker còn lại phải chờ hoặc spin.
4. Khi lock được nhả, worker khác tranh quyền lấy lock.
5. Thời gian chờ có thể lớn hơn thời gian thực hiện thao tác.

Nếu critical section dài hoặc lock được dùng bởi nhiều thao tác, queue chờ tăng nhanh.

### 4.2. Một lock toàn cục

Ví dụ một hash table có một mutex bảo vệ toàn bộ map. Các thao tác trên key khác nhau vẫn phải xếp hàng qua cùng lock. Throughput có thể gần như không tăng khi thêm worker.

### 4.3. Fine-grained locking

Có thể chia lock theo bucket, shard hoặc node để worker trên vùng độc lập không chặn nhau. Nhưng số lock tăng làm phức tạp:

- Thứ tự lấy nhiều lock.
- Deadlock avoidance.
- Memory overhead.
- Rebalancing hoặc resize.
- Độ phức tạp khi snapshot toàn cấu trúc.

Fine-grained locking chỉ giúp khi workload thực sự phân tán trên nhiều vùng độc lập.

## 5. Lock convoy và thời gian chờ

Lock convoy xảy ra khi nhiều worker xếp hàng chờ cùng lock. Nếu worker giữ lock bị preempt, bị page fault hoặc làm một thao tác chậm, các worker phía sau cũng bị trì hoãn.

~~~text
Thời gian ---->

Lock owner:  [---------- critical section dài ----------]
Worker B:    [wait................................][run]
Worker C:    [wait....................................][run]
Worker D:    [wait........................................][run]
~~~

Một lần giữ lock lâu có thể tạo ra nhiều latency outlier dù phần code bình thường rất nhanh.

### 5.1. Các nguyên nhân thường gặp

- Critical section làm I/O hoặc gọi callback.
- Lock owner bị scheduler tạm dừng.
- Một thao tác resize/rebalance làm việc nhiều hơn bình thường.
- Worker giữ nhiều lock và chờ lock khác.
- Priority inversion: worker ưu tiên cao phải chờ worker ưu tiên thấp đang giữ lock.

### 5.2. Cách phát hiện

Đo:

- Thời gian chờ lấy lock.
- Thời gian giữ lock.
- Số lần lock contention.
- Số lần context switch.
- p95/p99 latency của thao tác.

Không nên chỉ đo tổng thời gian chạy benchmark. Một lock có thể có thời gian giữ trung bình thấp nhưng một vài lần giữ rất lâu làm p99 tăng mạnh.

## 6. False sharing và cache coherence

CPU cache thường truyền dữ liệu theo cache line, thường lớn hơn một biến đơn lẻ. Hai worker có thể cập nhật hai biến khác nhau nhưng các biến nằm trên cùng cache line.

Khi một core ghi vào cache line, giao thức coherence phải làm các bản sao cache line trên core khác mất hiệu lực hoặc chuyển quyền sở hữu. Các core liên tục tranh quyền ghi cùng line có thể làm throughput giảm dù không có data race logic.

~~~text
Một cache line:
+----------------------+----------------------+
| counter của worker A | counter của worker B |
+----------------------+----------------------+
       Core A                  Core B
          \                    /
           +-- cùng ghi cache line --+
~~~

Đây là **false sharing**: hai biến độc lập về mặt logic nhưng chia sẻ một cache line vật lý.

### 6.1. Khác với lock contention

- Lock contention: worker chờ quyền vào vùng được khóa.
- False sharing: worker có thể chạy song song nhưng cache line bị chuyển quyền sở hữu qua lại.

Hai hiện tượng có thể cùng xuất hiện, nhưng cách chẩn đoán và xử lý khác nhau.

### 6.2. Cách giảm false sharing

- Padding hoặc align counter để tách cache line.
- Dùng per-thread counters rồi gộp sau benchmark.
- Tránh nhiều worker ghi các field nằm sát nhau trong một array of structs.
- Dùng layout phù hợp như struct of arrays khi workload truy cập theo field.

Padding làm tăng bộ nhớ và có thể không cần thiết nếu cache line không bị tranh chấp. Hãy xác nhận bằng profiler/cache-coherence counters trước khi thay layout.

## 7. Contention không chỉ đến từ lock

Ngay cả cấu trúc lock-free hoặc wait-free vẫn có thể tranh chấp tài nguyên:

- Atomic compare-and-swap trên cùng một biến.
- Cache line bị ghi liên tục.
- Memory bandwidth dùng chung.
- Allocator lock hoặc central free list.
- Queue nóng hoặc bucket nóng.
- NUMA remote memory access.

Lock-free mô tả tiến triển của thuật toán dưới một số giả định; nó không có nghĩa không có contention hoặc mọi thread đều hoàn tất trong thời gian giới hạn.

## 8. Chi phí cấp phát bộ nhớ

Một thao tác có thể có độ phức tạp O(1) nhưng mỗi lần gọi lại tạo object mới. Tổng chi phí phụ thuộc số byte cấp phát và vòng đời object.

Ví dụ:

~~~python
def allocate_per_operation(count):
    total = 0
    for i in range(count):
        node = {"key": i, "value": i * 2}
        total += node["value"]
    return total


def reuse_one_buffer(count):
    record = {"key": 0, "value": 0}
    total = 0
    for i in range(count):
        record["key"] = i
        record["value"] = i * 2
        total += record["value"]
    return total
~~~

Hai hàm làm cùng phép tính nhưng khác allocation pattern. Hàm đầu tạo count dictionary; hàm sau tái sử dụng một dictionary. Benchmark chỉ dùng hàm thứ hai không phản ánh workload tạo node mới.

## 9. Allocator contention

Allocator cấp phát và thu hồi vùng nhớ. Nhiều runtime dùng thread-local allocation buffer hoặc arena để giảm đồng bộ, nhưng khi hết vùng local hoặc cần xử lý free list chung, worker có thể tranh chấp metadata allocator.

Các yếu tố ảnh hưởng:

- Kích thước object.
- Số lượng object được tạo mỗi giây.
- Vòng đời ngắn hay dài.
- Phân bố kích thước.
- Số thread/arena.
- Tần suất free và reuse.
- Fragmentation và peak live set.

Một benchmark tái sử dụng object có thể bỏ qua chi phí allocator. Ngược lại, benchmark tạo hàng triệu object nhưng không bao giờ giải phóng cũng có thể làm memory pressure không giống production.

### 9.1. Allocation rate và live set

- **Allocation rate:** số byte mới cấp phát trong một đơn vị thời gian.
- **Live set:** lượng object còn được tham chiếu tại một thời điểm.
- **Peak memory:** bộ nhớ cao nhất trong khoảng đo.
- **Retained memory:** bộ nhớ tiếp tục sống do object còn được tham chiếu.

Allocation rate cao không nhất thiết đồng nghĩa live set cao. Một workload tạo nhiều object ngắn hạn có allocation rate lớn nhưng live set nhỏ; workload giữ cache lớn có thể allocation rate thấp nhưng live set lớn.

## 10. Garbage collection và độ trễ đuôi

Trong runtime có garbage collector, object hết reachable có thể được thu hồi sau đó. Việc thu gom có thể dùng CPU và đôi khi tạm dừng một phần hoặc toàn bộ ứng dụng tùy runtime/collector.

Các ảnh hưởng có thể thấy:

- Throughput giảm trong lúc collector hoạt động.
- Latency p99 tăng do pause hoặc cạnh tranh CPU.
- Allocation burst kích hoạt collection thường xuyên.
- Object sống lâu được promote sang generation/region khác.
- Fragmentation làm tăng áp lực bộ nhớ.

Không phải mọi runtime đều dùng stop-the-world collector; concurrent/parallel collector cũng tiêu thụ CPU và memory bandwidth. Cần hiểu collector cụ thể thay vì mặc định mọi GC đều có cùng hành vi.

### 10.1. Vì sao đo trung bình không đủ?

Giả sử 99 thao tác mất 1 ms và một thao tác mất 100 ms. Mean là gần 1,99 ms nhưng p99 có thể lên tới 100 ms tùy quy tắc percentile và cỡ mẫu. Một số ít pause dài có thể không làm throughput trung bình giảm nhiều nhưng ảnh hưởng mạnh trải nghiệm request.

### 10.2. Đo GC

Thu thập:

- Thời gian và số lần collection.
- Pause duration và concurrent GC CPU.
- Bytes allocated per operation.
- Object count theo loại/kích thước nếu runtime hỗ trợ.
- Heap size trước/sau collection.
- p95/p99 latency tương ứng với thời điểm GC.

## 11. Object pooling: tối ưu có điều kiện

Object pool giữ sẵn các object để tái sử dụng thay vì cấp phát object mới mỗi lần. Nó có thể giảm allocator work và GC pressure trong workload tạo/hủy object thường xuyên.

Nhưng pooling cũng có chi phí:

- Pool cần đồng bộ khi nhiều worker lấy/trả object.
- Pool có thể giữ object lâu hơn cần thiết, làm live set tăng.
- Object phải được reset đúng; trạng thái cũ có thể rò sang lần sử dụng mới.
- Pool có thể giữ nhiều object không còn phù hợp với workload.
- Một pool toàn cục có thể trở thành điểm contention mới.

### 11.1. Khi nào pooling có lợi?

- Object có chi phí khởi tạo đáng kể.
- Kích thước object tương đối ổn định.
- Tần suất tái sử dụng cao.
- Có thể chia pool theo worker hoặc shard.
- Việc reset object đơn giản và được kiểm thử.

### 11.2. Khi nào không nên pool?

- Object nhỏ, allocator đã tối ưu.
- Object sống lâu và không được tái sử dụng nhiều.
- Pool giữ bộ nhớ quá lâu.
- Reset object phức tạp hoặc dễ bỏ sót field.
- Pool contention lớn hơn chi phí cấp phát ban đầu.

Benchmark phải so sánh ít nhất ba trường hợp: cấp phát mới, pool dùng chung và pool theo worker. Đo cả throughput, allocation rate, live set và p99 latency.

## 12. Queueing: vì sao chờ đợi tăng nhanh?

Khi tốc độ yêu cầu tiến gần hoặc vượt khả năng phục vụ của một tài nguyên, hàng đợi có thể tăng nhanh. Tài nguyên đó có thể là lock, allocator, queue, disk hoặc một core xử lý.

Little's Law:

\[
L=\lambda W
\]

Trong đó:

- L: số request trung bình đang ở trong hệ thống (đang xử lý hoặc chờ).
- \(\lambda\): throughput trung bình, request/giây.
- W: thời gian trung bình một request ở trong hệ thống.

Ví dụ hệ thống xử lý 2.000 request/giây và mỗi request ở trong hệ thống trung bình 10 ms:

\[
L=2000\times0.010=20
\]

Trung bình có 20 request đang xử lý hoặc chờ.

Little's Law là quan hệ ổn định ở mức trung bình; nó không tự dự đoán p99 hay phân bố latency.

### 12.1. Utilization và thời gian chờ

Khi một server/resource gần bão hòa, chỉ một lượng nhỏ burst cũng có thể tạo queue dài. Với lock, critical section là server; worker còn lại là khách đang chờ. Khi utilization tiến gần 100%, thời gian chờ thường tăng mạnh.

### 12.2. Open-loop và closed-loop benchmark

- **Closed-loop:** worker gửi request tiếp theo sau khi request trước hoàn tất. Khi hệ thống chậm, tốc độ gửi tự giảm.
- **Open-loop:** generator gửi theo lịch cố định, độc lập với latency phản hồi. Khi hệ thống chậm, request có thể tích tụ.

Closed-loop có thể che khuất overload vì khi latency tăng, load generator vô tình giảm offered load. Open-loop thể hiện rõ queue buildup hơn, nhưng phải giới hạn queue và đo request bị trễ/dropped.

### 12.3. Coordinated omission

Nếu benchmark chỉ gửi request mới sau khi request trước hoàn tất, một pause dài khiến benchmark không tạo các request vốn lẽ ra được gửi trong thời gian pause. Histogram latency vì thế bỏ sót một phần độ trễ mà client thực tế sẽ trải qua. Đây là coordinated omission.

Để tránh:

- Dùng scheduled send time trong open-loop test.
- Ghi cả thời điểm dự kiến gửi và thời điểm hoàn tất.
- Báo cáo queueing delay và dropped/late requests.
- Không chỉ dựa vào closed-loop latency histogram.

## 13. Amdahl's Law và giới hạn mở rộng

Nếu một phần s của workload bắt buộc chạy tuần tự, phần còn lại có thể song song hóa lý tưởng. Speedup tối đa với p worker:

\[
Speedup(p)=\frac{1}{s+\frac{1-s}{p}}.
\]

Khi p tiến tới vô hạn:

\[
Speedup_{max}=\frac{1}{s}.
\]

Ví dụ nếu 10% thời gian là phần tuần tự do cập nhật một global counter hoặc lấy lock chung, speedup tối đa lý tưởng chỉ là 10 lần dù có vô hạn worker.

Trong thực tế, contention, scheduling, cache coherence, allocator và GC làm speedup thấp hơn mô hình Amdahl lý tưởng.

### 13.1. Lock là phần tuần tự tiềm ẩn

Nếu mọi worker phải đi qua một critical section bảo vệ queue head, throughput của cả hệ thống bị giới hạn bởi tốc độ xử lý critical section đó. Tăng số worker chỉ tăng số người chờ.

### 13.2. Chia shard

Chia dữ liệu thành S shard có lock riêng có thể giảm phần tuần tự nếu key phân bố đều. Nhưng nếu một key nóng chiếm phần lớn traffic, shard đó vẫn bão hòa. Benchmark phải giữ đúng skew của key distribution.

## 14. Thiết kế benchmark đồng thời có kiểm soát

Một benchmark tốt phải thay đổi từng yếu tố để biết nguyên nhân hiệu năng.

### 14.1. Ma trận thử nghiệm

| Trục | Các mức nên thử |
| --- | --- |
| Worker count | 1, 2, 4, 8, 16, 32 hoặc theo số core |
| Contention | Không chia sẻ, shard, một lock toàn cục |
| Key distribution | Uniform, Zipf/skewed, một hot key |
| Allocation | Không cấp phát, cấp phát ngắn hạn, giữ object lâu |
| Data size | Nằm trong L1/L2/L3, vừa RAM, lớn hơn RAM nếu có I/O |
| Operation mix | 100% read, 100% write, hỗn hợp |
| Critical section | Ngắn, vừa, có thao tác phụ |
| Runtime | Warm-up, steady state, GC/cleanup phase |

Không cần chạy mọi tổ hợp nếu quá lớn. Chọn ma trận có chủ đích và ghi rõ giả thuyết của mỗi phép thử.

### 14.2. Baseline

Đo lần lượt:

1. Một worker, không lock.
2. Một worker, có lock.
3. Nhiều worker, dữ liệu riêng cho từng worker.
4. Nhiều worker, dữ liệu chia shard.
5. Nhiều worker, cùng một vùng dữ liệu.
6. Các trường hợp trên với allocation bật/tắt hoặc thay đổi.

Baseline giúp tách chi phí của lock, sharing và allocator.

### 14.3. Giữ workload ổn định

- Dùng cùng số thao tác hoặc cùng thời gian đo.
- Giữ key distribution và read/write ratio giống nhau.
- Warm-up runtime/JIT trước khi lấy mẫu.
- Tách setup, tạo thread và teardown khỏi vùng đo steady-state.
- Dùng barrier để các worker bắt đầu gần cùng thời điểm.
- Đo thời gian monotonic.
- Chạy nhiều lần và báo median cùng phân vị.
- Không để logging hoặc console output nằm trong critical path.

## 15. Ví dụ benchmark và cảnh báo Python GIL

Python có thể minh họa lock và allocation, nhưng CPython thông thường có Global Interpreter Lock (GIL): nhiều thread Python chạy bytecode CPU-bound không thực thi song song trên nhiều core cùng lúc. Vì vậy, ví dụ dưới đây phù hợp để quan sát overhead thread/lock và I/O wait, không phải bằng chứng về scalability CPU-bound đa core.

~~~python
from concurrent.futures import ThreadPoolExecutor
from threading import Lock, Barrier
from time import perf_counter


def run_shared_counter(workers, operations_per_worker):
    counter = 0
    lock = Lock()
    barrier = Barrier(workers + 1)

    def worker():
        nonlocal counter
        barrier.wait()
        for _ in range(operations_per_worker):
            with lock:
                counter += 1

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(worker) for _ in range(workers)]
        # Main thread releases workers only after all tasks are submitted.
        start = perf_counter()
        barrier.wait()
        for future in futures:
            future.result()
    elapsed = perf_counter() - start

    expected = workers * operations_per_worker
    assert counter == expected
    return expected / elapsed
~~~

### 15.1. Cách dùng

~~~python
for workers in (1, 2, 4, 8):
    throughput = run_shared_counter(
        workers=workers,
        operations_per_worker=100_000,
    )
    print(workers, throughput)
~~~

Kết quả phụ thuộc CPU, Python build, scheduler và runtime. Không diễn giải một lần chạy thành quy luật chung. Với benchmark CPU-bound thực sự, có thể dùng multiprocessing hoặc native extension giải phóng GIL; khi đó phải tính chi phí IPC, process startup và chia sẻ dữ liệu.

Ví dụ này chỉ trả throughput và dùng barrier để loại phần lớn thời gian tạo executor/task khỏi vùng đo. Nó chưa đo latency từng increment, không kiểm soát CPU affinity và vẫn chịu ảnh hưởng của GIL/scheduler. Muốn so sánh cấu trúc production, cần benchmark harness chuyên dụng và nhiều lần chạy.

### 15.2. Benchmark allocation

~~~python
def allocate_objects(count):
    result = 0
    for i in range(count):
        item = [i, i + 1, i + 2]
        result += item[1]
    return result


def reuse_object(count):
    item = [0, 0, 0]
    result = 0
    for i in range(count):
        item[0] = i
        item[1] = i + 1
        item[2] = i + 2
        result += item[1]
    return result
~~~

Hai hàm minh họa khác biệt allocation. Chúng không thay thế benchmark allocator chuyên dụng: compiler/runtime có thể tối ưu khác nhau, object lifetime phải giống workload thật và cần đo allocation bytes cùng GC events.

## 16. Đo latency đúng cách

Đo latency từng thao tác có thể tự tạo overhead. Gọi clock, ghi timestamp và append vào một list ở mỗi operation đều tốn CPU và allocation.

### 16.1. Dùng histogram

Thay vì giữ một object timestamp cho mọi request, benchmark có thể:

- Dùng histogram có bucket theo độ trễ.
- Lấy mẫu một tỷ lệ thao tác nếu overhead đo quá lớn.
- Dùng histogram riêng mỗi worker rồi merge sau.
- Ghi nhận số request đã hoàn thành và số request bị drop.

Nếu lấy mẫu, cần ghi rõ sampling rate và cách tính percentile. Không được chỉ giữ latency của request thành công mà bỏ request timeout.

### 16.2. Monotonic clock

Đo elapsed time bằng clock monotonic, không dùng wall-clock có thể nhảy do NTP hoặc chỉnh giờ hệ thống. Trong Python, perf_counter() phù hợp cho đo khoảng thời gian ngắn.

### 16.3. Đừng đặt instrumentation trong critical section

Nếu ghi log, cấp phát object đo hoặc cập nhật một global histogram trong lock, công cụ đo có thể làm lock contention nặng hơn. Dùng per-thread counters/histograms và gộp ngoài vùng đo.

### 16.4. Phân vị cần đủ mẫu

P99 từ 100 mẫu chỉ dựa vào một mẫu ở đuôi và không ổn định. Cần đủ nhiều mẫu để mô tả tail latency; số lượng cần thiết tùy độ ổn định và mục tiêu SLA. Báo cả số mẫu, thời lượng đo và phương pháp percentile.

## 17. Cache locality và NUMA

Contiguous array thường tận dụng spatial locality tốt: một cache line chứa nhiều phần tử kế tiếp. Linked list có thể phải pointer-chase qua các node phân tán, tạo cache miss và TLB miss.

Trong môi trường NUMA, RAM được chia thành các node gần CPU socket khác nhau. Worker truy cập memory thuộc node xa có thể có latency và bandwidth khác so với local memory.

### 17.1. First-touch placement

Một số hệ thống đặt page vật lý gần CPU đầu tiên chạm vào page. Nếu một thread khởi tạo toàn bộ dữ liệu rồi worker ở socket khác truy cập, benchmark có thể đo remote NUMA access ngoài ý muốn.

### 17.2. Cách kiểm soát

- Ghi lại CPU topology và NUMA node.
- Dùng CPU affinity khi benchmark cần tái lập.
- Khởi tạo dữ liệu theo worker/node nếu workload production làm như vậy.
- So sánh local và remote access.
- Đo memory bandwidth và cache/TLB miss nếu profiler hỗ trợ.

Không nên pin thread hoặc thay NUMA policy chỉ để làm benchmark đẹp hơn. Cấu hình phải phản ánh cách triển khai thật.

## 18. Data structure và allocation pattern

Cùng một thao tác logic có thể có chi phí rất khác tùy cấu trúc:

| Cấu trúc | Allocation pattern | Rủi ro khi đồng thời |
| --- | --- | --- |
| Dynamic array | Cấp phát lớn khi resize; append thường amortized O(1) | Resize cần phối hợp; nhiều writer vào cùng array phải đồng bộ |
| Linked list | Thường cấp phát node cho mỗi insert | Allocator pressure, pointer chasing, lock trên head/tail |
| Hash table | Bucket array và resize; collision nodes tùy implementation | Hot bucket, resize pause, lock striping và false sharing |
| Binary heap | Array-backed; resize khi vượt capacity | Nhiều worker cùng push/pop tranh chấp root/array |
| Queue | Ring buffer có thể preallocate; linked queue cấp phát node | Head/tail contention, producer/consumer coordination |
| Tree | Node allocation khi insert/split | Lock coupling, rebalance, allocator và cache locality |

### 18.1. Ví dụ: array-backed queue và linked queue

Ring buffer có capacity cố định có thể tránh cấp phát node ở mỗi enqueue. Khi đầy, nó phải block, reject hoặc grow theo chính sách.

Linked queue có thể tăng kích thước linh hoạt, nhưng mỗi enqueue có thể tạo node và cập nhật tail. Nhiều producer có thể tranh chấp tail pointer và allocator.

Không thể kết luận ring buffer luôn nhanh hơn: capacity, backpressure, false sharing ở head/tail và workload burst đều ảnh hưởng.

### 18.2. Preallocation có thể che giấu vấn đề

Nếu production thường xuyên resize nhưng benchmark cấp phát array đủ lớn từ đầu, kết quả sẽ bỏ qua resize pause, copy dữ liệu và peak memory. Ngược lại, nếu production preallocate thì benchmark cố tình resize liên tục cũng không đại diện.

## 19. Atomic và lock-free structures

Atomic operation giúp cập nhật biến nguyên tử nhưng không miễn phí. Nhiều worker CAS trên cùng một memory location có thể tạo cache-line ping-pong.

### 19.1. CAS retry loop

~~~text
repeat:
    old = atomic_load(counter)
    new = old + 1
until compare_exchange(counter, old, new) succeeds
~~~

Khi nhiều worker cùng tăng counter, nhiều CAS có thể thất bại vì giá trị thay đổi giữa load và compare-exchange. Worker phải retry; số retry tăng theo contention.

### 19.2. Lock-free không có nghĩa wait-free

- **Lock-free:** hệ thống bảo đảm một số thao tác tiếp tục hoàn tất trong hữu hạn bước toàn cục; một thread riêng lẻ vẫn có thể retry lâu.
- **Wait-free:** mỗi thao tác hoàn tất trong số bước bị chặn cho từng thread.
- **Obstruction-free:** một thread chạy riêng đủ lâu có thể hoàn tất.

Các bảo đảm tiến triển này không trực tiếp nói về throughput, latency hoặc công bằng giữa thread.

### 19.3. Memory reclamation

Lock-free linked structures còn phải xử lý node đã bị remove nhưng thread khác vẫn đang đọc. Thu hồi quá sớm gây use-after-free; giữ quá lâu làm memory tăng. Hazard pointers, epoch-based reclamation và reference counting là một số cách quản lý vòng đời.

Benchmark phải tính chi phí reclamation và memory retained, không chỉ thời gian CAS.

## 20. Cách đọc kết quả benchmark

Giả sử đo được:

| Worker | Throughput (M ops/s) | p50 (µs) | p99 (µs) |
| ---: | ---: | ---: | ---: |
| 1 | 2.0 | 0.4 | 0.8 |
| 2 | 3.5 | 0.5 | 1.4 |
| 4 | 4.0 | 0.8 | 5.0 |
| 8 | 4.1 | 1.2 | 18.0 |

Đây là số liệu giả định để luyện đọc kết quả:

- Throughput tăng nhanh từ 1 lên 4 worker.
- Từ 4 lên 8 worker, throughput gần như không tăng.
- p99 tăng mạnh dù throughput gần như đứng yên.

Kết luận hợp lý là hệ thống đang tiến gần điểm bão hòa hoặc xuất hiện contention/queueing. Chỉ bảng này chưa đủ kết luận nguyên nhân là lock, allocator hay memory bandwidth; cần thêm lock wait, allocation rate, GC pause và hardware counters.

### 20.1. Không chọn theo throughput cao nhất

Nếu SLA yêu cầu p99 dưới 5 µs, cấu hình 8 worker không đạt dù throughput cao nhất. Nếu mục tiêu là batch throughput và chấp nhận latency cao, cấu hình đó có thể vẫn hữu ích.

### 20.2. Throughput giảm khi thêm worker

Nếu throughput giảm khi tăng worker, có thể có:

- Lock convoy hoặc CAS retries.
- Cache-line ping-pong.
- Context switching quá nhiều.
- Allocator/GC contention.
- NUMA remote access.
- Memory bandwidth bão hòa.
- Oversubscription so với số core.

Đo thêm trước khi thay thuật toán.

## 21. Quy trình benchmark từng bước

1. **Định nghĩa thao tác:** enqueue/dequeue, lookup/update, insert/delete hay traversal?
2. **Định nghĩa dữ liệu:** kích thước, key distribution, hot keys, object size và lifetime.
3. **Định nghĩa concurrency:** số worker, producer/consumer và tỷ lệ chia sẻ.
4. **Định nghĩa SLA:** throughput mục tiêu và p95/p99 latency.
5. **Tạo baseline đơn luồng:** xác định chi phí không có contention.
6. **Tăng worker:** đo scaling từ 1 tới số core và mức oversubscription.
7. **Tách contention:** private data, sharded data, shared data.
8. **Tách allocation:** reuse, preallocate, allocate/free theo workload.
9. **Đo GC và memory:** allocation rate, live set, peak memory, collection pauses.
10. **Đo hardware/runtime:** CPU utilization, context switch, cache miss, memory bandwidth và NUMA.
11. **Chạy steady state:** đủ lâu để GC, resize và background cleanup xuất hiện.
12. **Chạy burst và recovery:** quan sát queue drain, GC catch-up hoặc allocator pressure.
13. **Lặp lại:** warm-up, nhiều lần chạy và báo phân vị.
14. **Kiểm tra correctness:** xác minh kết quả và không có lost update/data race.

## 22. Mini project: benchmark concurrent queue

**Bối cảnh:** Một service nhận công việc từ nhiều producer và xử lý bởi nhiều consumer. Cần chọn queue có lock, queue sharded hoặc ring buffer.

### 22.1. Các biến thể

- Queue có một lock bảo vệ head/tail.
- Queue sharded theo producer hoặc key.
- Ring buffer có capacity cố định.
- Linked queue cấp phát node mỗi lần enqueue.

### 22.2. Workload

Chạy các tổ hợp:

1. 1 producer / 1 consumer.
2. N producer / 1 consumer.
3. 1 producer / N consumer.
4. N producer / N consumer.
5. Tải đều và tải burst.
6. Payload nhỏ và payload lớn.
7. Queue luôn gần rỗng và queue thường xuyên đầy.

### 22.3. Chỉ số

- Enqueue/dequeue throughput.
- p50/p95/p99 wait time.
- Lock wait và lock hold duration.
- Allocation bytes/op và GC pause.
- Queue depth trung bình và tối đa.
- Dropped/rejected/backpressure count.
- CPU utilization và context switches.

### 22.4. Tiêu chí hoàn thành

Project đạt yêu cầu khi xác định được điểm throughput bão hòa, mô tả nguyên nhân contention hoặc allocation bằng metric, và chọn queue phù hợp với SLA thay vì chỉ dựa vào kết quả một worker.

## 23. Bài tập tự luyện và gợi ý

### Bài 1 — Throughput

Một benchmark hoàn thành 6 triệu thao tác trong 2 giây. Throughput là bao nhiêu?

**Gợi ý:** 3 triệu thao tác/giây.

### Bài 2 — Latency percentile

P99 biểu thị điều gì?

**Gợi ý:** 99% mẫu có latency nhỏ hơn hoặc bằng giá trị p99 theo quy ước percentile.

### Bài 3 — Scalability

Throughput tăng từ 1 lên 4 worker gấp 2 lần. Speedup là bao nhiêu?

**Gợi ý:** 2; efficiency là 50%.

### Bài 4 — Lock contention

Vì sao một mutex toàn cục có thể giới hạn throughput?

**Gợi ý:** Chỉ một worker được vào critical section tại một thời điểm.

### Bài 5 — Lock convoy

Điều gì xảy ra nếu lock owner bị preempt trong lúc giữ lock?

**Gợi ý:** Worker đang chờ phía sau tiếp tục bị trì hoãn.

### Bài 6 — False sharing

Hai counter độc lập nằm trên cùng cache line có thể làm chậm nhau vì sao?

**Gợi ý:** Cache coherence phải chuyển quyền sở hữu cache line giữa các core.

### Bài 7 — Lock-free

Lock-free có bảo đảm mọi thread đều hoàn tất trong số bước bị chặn không?

**Gợi ý:** Không; đó là wait-free.

### Bài 8 — Allocation rate

Allocation rate khác live set thế nào?

**Gợi ý:** Allocation rate là byte tạo mới theo thời gian; live set là object còn reachable.

### Bài 9 — Object pooling

Vì sao pool toàn cục có thể trở thành bottleneck?

**Gợi ý:** Nhiều worker phải đồng bộ khi lấy/trả object.

### Bài 10 — Garbage collection

Vì sao GC có thể làm p99 tăng dù mean ít thay đổi?

**Gợi ý:** Một số pause hoặc cạnh tranh CPU gây outlier.

### Bài 11 — Little's Law

Throughput 500 request/s, thời gian trung bình trong hệ thống 20 ms. Số request trung bình L là bao nhiêu?

**Gợi ý:** L = 500 × 0,02 = 10.

### Bài 12 — Amdahl

Nếu 25% workload là tuần tự, speedup tối đa lý tưởng là bao nhiêu?

**Gợi ý:** 1 / 0,25 = 4 lần.

### Bài 13 — Open-loop

Vì sao open-loop có thể phát hiện overload rõ hơn closed-loop?

**Gợi ý:** Offered load không tự giảm khi response chậm.

### Bài 14 — Coordinated omission

Benchmark gửi request tiếp theo sau khi request trước xong có thể bỏ sót điều gì?

**Gợi ý:** Các request lẽ ra được gửi trong khoảng hệ thống bị pause.

### Bài 15 — Python GIL

Vì sao ThreadPoolExecutor trong CPython không chứng minh CPU-bound code scale tuyến tính theo core?

**Gợi ý:** GIL giới hạn việc thực thi bytecode Python đồng thời trên nhiều core.

### Bài 16 — Cache locality

Vì sao array thường có locality tốt hơn linked list?

**Gợi ý:** Phần tử liên tiếp nằm gần nhau trong bộ nhớ.

### Bài 17 — Preallocation

Benchmark preallocate toàn bộ array có thể bỏ qua chi phí gì?

**Gợi ý:** Resize, copy dữ liệu và peak memory khi tăng capacity.

### Bài 18 — Queue depth

Queue depth tăng liên tục dù throughput đã ổn định báo hiệu điều gì?

**Gợi ý:** Arrival rate đang vượt service rate hoặc hệ thống không theo kịp tải.

### Bài 19 — NUMA

Remote NUMA access có thể ảnh hưởng chỉ số nào?

**Gợi ý:** Memory latency và bandwidth.

### Bài 20 — Đọc benchmark

Throughput gần như không tăng từ 4 lên 8 worker nhưng p99 tăng mạnh. Cần kiểm tra gì?

**Gợi ý:** Lock wait, queue depth, allocator/GC, cache coherence và memory bandwidth.

## 24. Checklist và tổng kết

Trước khi tin vào kết quả benchmark đồng thời, hãy kiểm:

1. **Workload:** thao tác và phân bố dữ liệu có giống production?
2. **Concurrency:** đã thử nhiều mức worker và oversubscription?
3. **Sharing:** dữ liệu private, sharded hay shared?
4. **Contention:** có đo lock wait, hold time và CAS retry?
5. **False sharing:** các worker có ghi cùng cache line?
6. **Allocation:** bytes/op và allocation rate là bao nhiêu?
7. **Lifetime:** live set và retained memory có giống thực tế?
8. **GC:** collection count, pause và concurrent CPU?
9. **Queueing:** queue depth, offered load và service rate?
10. **Latency:** đã báo p50/p95/p99 và sample count?
11. **Load model:** open-loop hay closed-loop; có coordinated omission?
12. **Warm-up:** đã loại setup/JIT/warm-up khỏi steady-state?
13. **Runtime:** GIL, allocator và collector nào đang chạy?
14. **Hardware:** core topology, cache, NUMA và memory bandwidth?
15. **Instrumentation:** công cụ đo có tạo contention/allocation?
16. **Correctness:** kết quả có lost update hoặc data race?
17. **Sustained load:** đã chạy đủ lâu để resize, GC và cleanup xảy ra?
18. **Reproducibility:** đã lặp lại và ghi cấu hình?

### Những điểm cần nhớ

- Big-O không mô tả lock wait, cache coherence, allocator hay GC.
- Throughput và latency là hai chỉ số khác nhau; cần xem cả p95/p99.
- Lock contention và lock convoy làm worker chờ; false sharing làm cache line chuyển quyền giữa core.
- Lock-free vẫn có thể contention, CAS retry và chi phí reclamation.
- Allocation rate khác live set; pooling có thể giảm allocation nhưng tăng memory retention hoặc contention.
- Queueing tăng mạnh khi resource gần bão hòa; Little's Law liên hệ số request, throughput và thời gian trong hệ thống.
- Amdahl's Law cho thấy phần tuần tự giới hạn speedup.
- Open-loop giúp phát hiện overload; closed-loop có thể che khuất coordinated omission.
- Array, linked list, hash table, tree và queue có allocation/locality khác nhau.
- Benchmark phải mô phỏng concurrency, contention, object lifetime và workload thực.

**Kết luận:** Một benchmark bỏ qua tranh chấp hoặc cấp phát chỉ đo một lát cắt thuận lợi của hệ thống. Nhiều worker có thể làm lock, atomic, cache line và allocator trở thành điểm nghẽn; object ngắn hạn có thể tạo GC pressure và làm p99 tăng dù throughput trung bình vẫn cao. Muốn chọn cấu trúc dữ liệu đúng, hãy đo theo tải đồng thời thực tế, tách private/sharded/shared access, theo dõi allocation và live set, dùng open-loop khi cần đánh giá overload, và báo cả throughput, queue depth cùng latency phân vị. Kết quả benchmark chỉ có ý nghĩa khi workload và môi trường đo phản ánh cách cấu trúc sẽ được sử dụng.
