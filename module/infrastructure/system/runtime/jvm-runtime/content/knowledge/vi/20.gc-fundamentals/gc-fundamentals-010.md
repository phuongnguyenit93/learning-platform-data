# Chi phí GC theo tốc độ cấp phát, tập dữ liệu sống và tài nguyên

## 1. GC có chi phí ở đâu?

Garbage collection (GC) tự động thu hồi vùng nhớ của object không còn reachable, giúp ứng dụng không phải tự quản lý từng lần giải phóng heap. Tuy nhiên, GC không miễn phí. Collector phải phối hợp với application thread, xác định object còn sống, theo dõi reference, tái sử dụng hoặc di chuyển vùng nhớ và duy trì các invariant cần thiết khi ứng dụng vẫn chạy.

Để hiểu chi phí GC, cần xem đồng thời ba yếu tố:

- **Tốc độ cấp phát (allocation rate):** ứng dụng tạo bao nhiêu byte object mới trong một đơn vị thời gian.
- **Tập dữ liệu sống (live set):** bao nhiêu dữ liệu vẫn còn reachable và cần được giữ lại tại một thời điểm.
- **Tài nguyên sẵn có:** heap headroom, CPU, memory bandwidth, native memory, số core được cấp và giới hạn của container/host.

Allocation rate cao có thể khiến GC chạy thường xuyên ngay cả khi phần lớn object chết rất nhanh. Live set lớn có thể làm mỗi chu kỳ marking, scanning, copying hoặc compaction tốn nhiều công việc dù allocation rate không cao. CPU hoặc memory bandwidth hạn chế có thể khiến collector mất nhiều thời gian hơn hoặc tranh chấp tài nguyên với application thread.

Không có một chỉ số đơn lẻ như heap used, GC count hay pause time đủ để mô tả toàn bộ chi phí. Cần nhìn cả tần suất collection, lượng dữ liệu sống, công việc collector thực hiện, tài nguyên tiêu thụ và tác động lên latency/throughput.

## 2. Mô hình chi phí tổng quát

### 2.1. Các thành phần công việc của collector

Tùy thuật toán và collector, một chu kỳ GC có thể bao gồm một số công việc:

| Thành phần | Collector phải làm gì? | Yếu tố làm chi phí tăng |
|---|---|---|
| Root scanning | Xem reference từ thread stack, register/handle và runtime roots | Nhiều thread, nhiều root, stack sâu hoặc nhiều handle |
| Marking | Duyệt object graph để xác định object sống | Live set lớn, graph nhiều reference, object có nhiều field reference |
| Remembered-set/card processing | Tìm reference đi qua ranh giới region/generation | Nhiều ghi reference, nhiều dirty card, cấu trúc heap phức tạp |
| Reference processing | Xử lý weak/soft/phantom reference và một số cơ chế liên quan | Nhiều reference đặc biệt, queue xử lý lớn |
| Copying/evacuation | Di chuyển object sống sang vùng khác | Nhiều byte sống cần copy, object lớn, thiếu vùng đích |
| Sweeping | Quét và thu hồi vùng chứa object chết | Số vùng và metadata cần xử lý |
| Compaction/relocation | Gom dữ liệu sống để tạo vùng trống liên tục hoặc tái bố trí heap | Live data lớn, graph phức tạp, yêu cầu cập nhật reference |
| Barrier work | Thực hiện read/write barrier do collector yêu cầu | Nhiều reference load/store, nhiều mutator thread |
| Coordination/pause | Đồng bộ thread, đạt safepoint hoặc handshake | Nhiều thread, thread khó đạt safepoint, CPU bị throttling |

Không phải collector nào cũng thực hiện các bước này theo cùng thứ tự hoặc dùng cùng tên. Ví dụ, collector copying có thể thu hồi vùng bằng cách copy object sống; collector mark-sweep có thể quét vùng; concurrent compacting collector có thể phối hợp marking và relocation với application thread. Bảng này là mô hình phân tích, không phải mô tả một thuật toán cụ thể.

### 2.2. Hai đại lượng độc lập: allocation rate và live set

Allocation rate là một dòng dữ liệu theo thời gian, còn live set là lượng dữ liệu đang được giữ tại một thời điểm.

| Allocation rate | Live set | Dạng workload thường gặp |
|---|---|---|
| Thấp | Thấp | Tác vụ nhỏ, ít object và ít dữ liệu được giữ |
| Cao | Thấp | Allocation churn: tạo nhiều object ngắn hạn |
| Thấp | Cao | Cache, session hoặc object graph lớn tồn tại lâu |
| Cao | Cao | Throughput tạo object lớn đồng thời queue/cache/batch giữ nhiều dữ liệu |

Ví dụ:

- API giải mã request, tạo DTO và response object trung gian rồi bỏ chúng sau mỗi request có thể có allocation rate cao nhưng live set thấp.
- Dịch vụ tải catalog vào cache lúc khởi động rồi giữ hàng GiB có thể có allocation rate thấp nhưng live set cao.
- Pipeline có producer nhanh hơn consumer có thể vừa tạo nhiều object vừa giữ backlog lớn, khiến cả allocation rate và live set tăng.

Không nên kết luận memory leak chỉ từ allocation rate cao. Cũng không nên kết luận GC hoạt động tốt chỉ vì live set thấp; allocation churn vẫn có thể tiêu tốn CPU và memory bandwidth đáng kể.

### 2.3. Lifetime liên kết allocation với live set

Trong workload tương đối ổn định, có thể dùng một ước lượng:

~~~text
average live bytes ≈ allocation rate × average byte-weighted lifetime
~~~

Ví dụ, nếu ứng dụng cấp phát trung bình 80 MiB/s và byte-weighted lifetime trung bình khoảng 4 giây, lượng dữ liệu sống trung bình do nhóm allocation đó tạo ra có thể vào khoảng 320 MiB.

Đây là ước lượng dựa trên workload ổn định, không phải công thức chính xác cho mọi collector. Lifetime cần được hiểu theo trọng số byte: object 1 MiB tồn tại 10 giây đóng góp khác object 32 byte tồn tại 10 giây. Cache, queue, session và task backlog có thể làm lifetime tăng đáng kể.

### 2.4. Tần suất collection phụ thuộc headroom

Khi vùng cấp phát còn nhiều chỗ, ứng dụng có thể tiếp tục cấp phát mà chưa cần collection. Khi headroom giảm, GC phải chạy thường xuyên hơn hoặc bắt đầu chu kỳ concurrent để chuẩn bị vùng nhớ.

Một ước lượng trực giác cho thời gian tiêu thụ headroom là:

~~~text
time to consume headroom ≈ usable allocation headroom / allocation rate
~~~

Ví dụ, nếu còn khoảng 1.200 MiB vùng cấp phát hữu dụng và workload cấp phát 100 MiB/s, lượng headroom đó tương đương khoảng 12 giây cấp phát ở tốc độ hiện tại.

Con số này không dự báo chính xác thời điểm GC. Collector có thể thu gom từng vùng, cấp phát vào nhiều pool, bắt đầu concurrent cycle sớm, thay đổi kích thước generation/region hoặc chịu ảnh hưởng của object sống sót. Hãy dùng nó để hiểu xu hướng, rồi xác nhận bằng GC log.

## 3. Chi phí do allocation rate cao

### 3.1. Allocation path thường nhanh nhưng không miễn phí

Trên HotSpot, nhiều object nhỏ được cấp phát qua Thread-Local Allocation Buffer (TLAB). Thread thường có thể cấp phát bằng cách tăng con trỏ trong vùng riêng, giúp giảm đồng bộ trên đường fast path.

Tuy nhiên, allocation vẫn cần:

- Cung cấp vùng nhớ đủ kích thước.
- Khởi tạo header và trạng thái object theo yêu cầu runtime.
- Khởi tạo field theo ngữ nghĩa Java.
- Duy trì TLAB và xử lý khi TLAB hết chỗ.
- Đi qua slow path khi object lớn hoặc không phù hợp với TLAB.
- Tạo thêm object mà GC sẽ phải phân loại và thu hồi về sau.

Allocation rate cao có thể tiêu thụ CPU và memory bandwidth ngay cả khi object chỉ sống vài microsecond hoặc vài millisecond.

### 3.2. Allocation churn làm GC chạy dày

Ví dụ một endpoint tạo nhiều object trung gian:

~~~java
import java.util.Arrays;

public final class PayloadTransformer {
    public static byte[] transform(byte[] input) {
        byte[] output = Arrays.copyOf(input, input.length);
        for (int i = 0; i < output.length; i++) {
            output[i] = (byte) (output[i] ^ 0x5A);
        }
        return output;
    }
}
~~~

Mỗi lần gọi tạo một array mới và trả nó cho caller. Nếu caller xử lý rồi bỏ reference, array sẽ trở thành eligible for collection sau khi không còn reachable.

Nếu hệ thống xử lý 50.000 request/s và mỗi request tạo trung bình 16 KiB dữ liệu tạm, riêng nhóm đó tạo ra khoảng 781,25 MiB/s allocation. Đây là ví dụ tính toán; cần đo kích thước object thực tế và số request đã hoàn tất, không chỉ dựa vào source.

Khi object chết trẻ, young collection có thể thu hồi phần lớn dữ liệu. Dù vậy, GC count, pause hoặc concurrent work có thể tăng vì vùng cấp phát bị lấp nhanh.

### 3.3. Object sống sót làm tăng chi phí

Nếu nhiều object vượt qua một hoặc nhiều young collection, collector cần giữ lại, quét hoặc di chuyển chúng tùy thuật toán. Object sống sót có thể được promote sang vùng long-lived/old, làm tăng promotion pressure và old-region occupancy.

Các yếu tố quan trọng:

- **Survival rate:** tỷ lệ byte/object còn sống sau collection.
- **Promotion rate:** tốc độ dữ liệu được chuyển sang vùng long-lived.
- **Allocation rate:** tốc độ tạo object mới.
- **Old occupancy:** lượng dữ liệu đang chiếm vùng old/long-lived.
- **Evacuation reserve/headroom:** dung lượng trống collector cần để di chuyển object sống.

Allocation rate cao cộng survival rate cao có thể làm tăng cả tần suất young collection lẫn công việc xử lý dữ liệu sống lâu.

### 3.4. Giảm allocation có thể giúp, nhưng không phải mọi object đều cần pool

Các hướng giảm churn:

- Tránh tạo bản sao dữ liệu không cần thiết.
- Giảm String/collection/object trung gian trong hot path.
- Tránh boxing/unboxing lặp lại khi API primitive phù hợp.
- Dùng streaming hoặc xử lý theo chunk thay vì giữ toàn bộ payload.
- Chỉ cache kết quả khi lifetime và eviction được kiểm soát.
- Để JIT tận dụng inlining, escape analysis và scalar replacement khi phù hợp.

Object pool không tự động làm GC rẻ hơn. Pool có thể kéo dài lifetime, tăng live set, giữ object graph lớn và thêm synchronization. Chỉ dùng pooling khi profile cho thấy allocation cụ thể là bottleneck và lợi ích vượt chi phí quản lý pool.

## 4. Chi phí do live set lớn

### 4.1. Object sống phải được giữ và thường phải được quét

GC không thể thu hồi object còn reachable. Collector phải bảo toàn object đó và các reference cần thiết. Với thuật toán tracing, collector cần đi qua graph object sống; với collector moving, object sống có thể cần được copy hoặc relocate.

Live set càng lớn, công việc marking/scanning hoặc relocation thường càng lớn. Tuy nhiên, chi phí không chỉ phụ thuộc tổng byte:

- Một vùng byte array lớn có thể có ít reference field.
- Một graph gồm hàng triệu object nhỏ có thể có nhiều header và reference cần duyệt.
- Collection chứa nhiều node/map/list có thể tạo nhiều pointer chasing.
- Object lớn có thể cần đường xử lý riêng hoặc vùng đặc biệt tùy collector.

Do đó, hai heap có cùng live bytes có thể tạo GC cost khác nhau.

### 4.2. Pointer density và object graph shape

Một object graph nhiều reference có thể tốn công duyệt hơn một vùng dữ liệu primitive liên tục. Pointer chasing cũng có thể làm cache locality kém: collector phải tải object ở nhiều vị trí khác nhau, gây cache miss và memory latency.

Ví dụ:

- Một byte array lớn chứa payload thường có dữ liệu liên tục và không chứa reference tới hàng nghìn object khác.
- Một HashMap lớn có thể chứa table, node, key, value và nhiều reference.
- Một graph entity liên kết hai chiều có thể có nhiều cạnh và locality không tốt.
- Một cache giữ nhiều String/key/value object có thể có retained graph lớn hơn nhiều so với payload nghiệp vụ nhìn thấy.

Khi live set cao, histogram và heap dump giúp xác định class nào chiếm shallow bytes; dominator tree và retained size giúp tìm object giữ graph lớn. Chúng bổ sung cho GC log chứ không thay thế số liệu thời gian.

### 4.3. Live set lớn làm giảm heap headroom

Giả sử heap max là 4 GiB và live set ổn định khoảng 3 GiB. Phần còn lại dành cho object mới, vùng evacuation, fragmentation, metadata/overhead theo collector và biến động workload sẽ hạn chế.

Khi headroom nhỏ:

- Allocation có thể chạm ngưỡng collection nhanh hơn.
- Collector có ít vùng trống để copy/evacuate object.
- Concurrent cycle có thể khó hoàn tất trước khi cần thêm memory.
- Promotion/evacuation failure có thể xảy ra tùy collector.
- Full/degenerate collection hoặc allocation stall có thể xuất hiện trong tình huống thiếu vùng nhớ.

Tăng heap max có thể tăng headroom và giảm tần suất collection, nhưng cũng có thể tăng RSS/commit và làm tăng lượng dữ liệu tối đa collector phải quản lý. Nếu live set tăng do retention leak, tăng heap chỉ trì hoãn sự cố.

### 4.4. Heap used sau GC là chỉ báo, không phải toàn bộ retained graph

Heap used trước collection có thể bao gồm object đã chết nhưng chưa được thu hồi. Heap used sau collection thường là chỉ báo tốt hơn về dữ liệu còn lại theo collector tại thời điểm đó, nhưng không đồng nghĩa chính xác với tổng retained size của heap dump.

Các collector có region, concurrent phase, humongous allocation hoặc cách thu hồi khác nhau. Hãy so sánh các lần collection tương đương trong cùng workload và xem xu hướng qua thời gian.

## 5. Tài nguyên CPU và memory bandwidth

### 5.1. GC tiêu thụ CPU

GC có thể dùng CPU cho root scanning, marking, copying, reference processing, card scanning, sweeping và coordination. Một số collector chạy nhiều GC worker song song; concurrent collector còn dùng CPU trong lúc application thread vẫn hoạt động.

Tăng số GC worker có thể giảm thời gian hoàn tất một pha khi có đủ CPU, nhưng cũng làm application thread có ít CPU hơn. Trên máy nhiều core, đây có thể là trade-off throughput; trong container có CPU quota thấp, quá nhiều worker có thể làm cả GC lẫn application bị throttling.

### 5.2. Pause time không phải GC CPU time

Cần phân biệt:

- **Pause time:** thời gian application thread bị dừng trong một pha stop-the-world.
- **Concurrent GC time:** thời gian collector làm việc đồng thời với application thread.
- **GC CPU time:** tổng CPU time tiêu thụ bởi GC worker/concurrent thread.
- **Wall-clock cycle duration:** thời gian thực từ lúc chu kỳ bắt đầu đến lúc hoàn tất.
- **Application CPU time:** CPU còn lại cho workload nghiệp vụ.

Một concurrent cycle kéo dài 2 giây không có nghĩa ứng dụng bị pause 2 giây. Ngược lại, pause 50 ms có thể xảy ra sau khi collector đã tiêu thụ nhiều CPU trong pha concurrent trước đó.

Hai tỷ lệ thường dùng cũng trả lời hai câu hỏi khác nhau:

~~~text
STW pause fraction = total stop-the-world pause / observation wall time
GC CPU share = CPU time used by GC threads / total process CPU time
~~~

Pause fraction xấp xỉ phần thời gian quan sát mà application thread bị dừng ở các pha STW. GC CPU share phản ánh phần năng lực CPU process dành cho collector; tổng CPU time của nhiều GC worker có thể lớn hơn wall-clock duration của chu kỳ. Không lấy collection time từ GarbageCollectorMXBean làm GC CPU time nếu chưa xác nhận semantics của runtime.

### 5.3. Memory bandwidth và cache

Marking/copying có thể đọc và ghi lượng dữ liệu lớn. Khi memory bandwidth bão hòa, thêm GC worker không nhất thiết tăng throughput. Các worker còn có thể tranh chấp cache, memory controller và NUMA locality với application thread.

Dấu hiệu có thể gồm CPU cao nhưng tốc độ xử lý không tăng tương ứng, memory bandwidth cao, cache miss hoặc latency truy cập memory tăng. Dùng profiler/hardware counters khi môi trường hỗ trợ; GC log đơn thuần thường không đủ để xác nhận bandwidth bottleneck.

### 5.4. False sharing và write traffic

GC barrier, card table và các metadata collector có thể tạo thêm ghi bộ nhớ. Nếu nhiều thread cập nhật các vùng metadata gần nhau, có thể xuất hiện contention hoặc cache-line traffic tùy implementation.

Đây là chi tiết hiệu năng phụ thuộc collector/JVM/CPU. Không nên quy mọi CPU overhead thành “GC scan live set”; allocation fast path, write barrier, synchronization và runtime coordination cũng có thể góp phần.

## 6. Tài nguyên bộ nhớ ngoài heap

### 6.1. Heap không phải toàn bộ memory của process

Process Java còn sử dụng:

- Metaspace và class metadata.
- JIT code cache.
- Thread stack cho platform thread.
- Direct byte buffer và native allocation.
- JNI/native library allocation.
- GC data structures và compiler/runtime structures.
- Memory-mapped file và các mapping khác.

Vì vậy, heap max 4 GiB không có nghĩa process chỉ cần 4 GiB RAM. Trong container, cần giữ headroom cho native memory và OS overhead.

### 6.2. GC không thu hồi mọi native memory như object heap

Direct buffer có Java wrapper object nhưng phần payload có thể nằm ngoài heap. Khi wrapper không còn reachable, việc giải phóng native memory phụ thuộc cơ chế quản lý/cleaner và thời điểm xử lý tương ứng; nó không giống việc GC thu hồi byte array trên heap ngay trong cùng một bước.

JNI hoặc thư viện native có thể cấp phát memory mà GC không tự quản lý. Nếu RSS tăng trong khi heap after-GC ổn định, cần điều tra native memory, direct buffer, thread stack, metaspace và mapping.

### 6.3. Native Memory Tracking và process metrics

Trên HotSpot, bật NMT khi khởi chạy:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Xem tổng quan:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

NMT giúp quan sát một số nhóm native memory của JVM nhưng có overhead và không bao phủ mọi allocation của thư viện bên thứ ba. Đối chiếu với RSS, cgroup memory và giới hạn container.

## 7. Heap headroom, kích thước heap và trade-off

### 7.1. Heap lớn hơn có thể giảm tần suất collection

Nếu allocation rate giữ nguyên và live set không đổi, tăng heap headroom thường cho ứng dụng thêm thời gian trước khi cần thu gom một vùng đã đầy. Điều này có thể giảm GC frequency hoặc tạo thêm thời gian cho concurrent cycle hoàn tất.

Nhưng heap lớn hơn không làm biến mất lượng object sống. Collector vẫn phải quản lý live graph; một số collector có thể tăng công việc marking/remembered set hoặc thời gian cycle khi vùng quản lý lớn hơn.

### 7.2. Heap quá nhỏ

Heap quá nhỏ so với live set và allocation rate có thể gây:

- Young collection dày.
- Promotion pressure.
- Concurrent cycle khởi động liên tục.
- Evacuation/allocation failure tùy collector.
- Full GC hoặc allocation stall.
- OOM nếu không thể đáp ứng nhu cầu cấp phát.

### 7.3. Heap quá lớn

Heap max quá lớn so với memory limit có thể:

- Để lại quá ít headroom cho native memory.
- Làm process bị cgroup OOM-kill dù Java heap chưa chạm -Xmx.
- Tăng RSS/commit theo chính sách JVM và OS.
- Làm thời gian thu gom hoặc lượng metadata tăng tùy collector và cấu hình.
- Che giấu retention leak lâu hơn trước khi vấn đề lộ ra.

Không có một tỷ lệ -Xmx so với container limit áp dụng cho mọi ứng dụng. Cần đo heap committed/used, RSS, native memory, thread count và cgroup usage trên workload thực.

### 7.4. Không tối ưu chỉ theo GC count

GC count cao có thể bình thường với workload allocation-heavy và young collection ngắn. GC count thấp cũng không bảo đảm hiệu năng tốt nếu mỗi lần collection kéo dài hoặc concurrent GC tiêu thụ nhiều CPU.

Đánh giá cùng lúc:

- Throughput và request latency (đặc biệt p95/p99).
- Pause distribution và tổng pause.
- GC CPU/worker activity.
- Allocation rate và promotion rate.
- Heap after-GC/live-set trend.
- Old occupancy và evacuation headroom.
- RSS/native memory và container limits.

## 8. Chi phí khác nhau theo loại collector

### 8.1. Serial GC

Serial collector thường dùng ít worker và thực hiện nhiều công việc GC theo kiểu tuần tự, với pause stop-the-world cho các pha tương ứng.

Ưu điểm có thể là footprint và overhead thấp trên heap nhỏ hoặc workload đơn giản. Khi heap/live set lớn hoặc yêu cầu latency nghiêm ngặt, pause có thể tăng vì công việc không được chia sẻ trên nhiều worker.

### 8.2. Parallel GC

Parallel collector dùng nhiều worker để tăng tốc các pha GC, thường hướng tới throughput. Nó có thể giảm thời gian pause so với cách tuần tự trên phần cứng nhiều core, nhưng vẫn có các pha stop-the-world đáng kể.

Chi phí cần xem là tổng CPU tiêu thụ và pause distribution. Tăng worker không luôn có lợi nếu CPU quota thấp hoặc ứng dụng đang cạnh tranh CPU.

### 8.3. G1 GC

G1 chia heap thành region và thường kết hợp young collection với mixed collection để xử lý một phần old regions. Nó theo dõi remembered set và có các pha concurrent marking, evacuation và refinement tùy chu kỳ.

Các yếu tố chi phí thường cần quan sát:

- Allocation rate và tốc độ đầy Eden regions.
- Survivor/promotion pressure.
- Remembered-set/card refinement work.
- Live bytes cần evacuation.
- Humongous object/region pressure.
- Mixed collection efficiency và old-region occupancy.
- Evacuation reserve và pause target.

G1 có thể gặp evacuation failure hoặc pause vượt dự kiến khi live data lớn, vùng trống thiếu hoặc workload biến động. Không nên suy ra chỉ từ một dòng log; đọc toàn chu kỳ và xu hướng.

### 8.4. ZGC và Shenandoah

ZGC và Shenandoah là các collector hướng tới pause ngắn bằng cách thực hiện nhiều công việc concurrent và dùng cơ chế barrier/relocation riêng.

Trade-off có thể bao gồm:

- CPU overhead cho concurrent marking/relocation.
- Read/load hoặc write barrier tùy collector/version.
- Memory headroom cần để relocation.
- Tác động của allocation rate và live-set growth.
- Tài nguyên CPU còn lại cho application thread.
- Các đặc tính cụ thể theo JDK và cấu hình.

Pause ngắn không có nghĩa tổng GC cost bằng không. Hãy đo CPU, throughput, allocation stalls, memory footprint và latency cùng nhau.

### 8.5. Chọn collector theo mục tiêu hệ thống

| Mục tiêu | Điều cần ưu tiên đo |
|---|---|
| Throughput cao | Tổng CPU cho GC và application, throughput, pause |
| Tail latency thấp | p95/p99, pause, allocation stall, concurrent CPU |
| Footprint nhỏ | Heap committed, RSS, native overhead |
| Heap lớn/live set lớn | Marking/relocation cost, headroom, cycle duration |
| CPU quota thấp | GC worker contention, throttling, application CPU |
| Workload nhiều allocation ngắn hạn | Allocation rate, young GC frequency, survival rate |

Không chọn collector chỉ theo danh tiếng hoặc một con số pause được công bố. Chạy workload đại diện trên đúng JDK, CPU và memory limit.

## 9. Đọc GC log để định lượng chi phí

### 9.1. Bật unified GC logging

Với JDK 9 trở lên, có thể bắt đầu bằng:

~~~bash
java -Xlog:gc*,gc+heap=debug,safepoint=info:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Với JDK 8, cú pháp thường dùng:

~~~bash
java -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log -jar app.jar
~~~

Cú pháp và tag hỗ trợ phụ thuộc phiên bản JDK. Trước khi dùng production, kiểm tra log volume và tác động I/O.

### 9.2. Đọc heap before/after

Một dòng minh họa:

~~~text
Pause Young: 900M->260M(4096M), 0.035s
~~~

Có thể hiểu khái quát:

- Heap used trước collection khoảng 900 MiB.
- Heap used sau collection khoảng 260 MiB.
- Heap capacity được báo khoảng 4.096 MiB.
- Pause trong ví dụ khoảng 35 ms.

Độ giảm 640 MiB cho biết collector đã thu hồi hoặc giải phóng được dung lượng tương ứng theo cách báo cáo của collector. Không nên xem đây là tổng allocation rate trong khoảng thời gian trước đó.

### 9.3. Ước lượng allocation rate từ khoảng đo

Nếu có bộ đếm allocation bytes tại hai thời điểm, tính:

~~~text
allocation rate = (allocated bytes at t2 - allocated bytes at t1) / (t2 - t1)
~~~

Ví dụ, counter tăng 4.500 MiB trong 30 giây:

~~~text
4,500 MiB / 30 s = 150 MiB/s
~~~

Nếu chỉ có GC log, có thể ước lượng xu hướng từ lượng heap tăng giữa các collection, nhưng đó không phải tổng byte allocation chính xác vì có object chết, promotion, humongous allocation, concurrent activity và thay đổi vùng heap.

### 9.4. Nhìn xu hướng sau GC

So sánh heap after-GC ở các collection tương đương trong cùng điều kiện tải:

- After-GC ổn định, heap trước GC tăng nhanh: có thể là allocation churn.
- After-GC tăng dần: live set/retention hoặc workload data đang tăng.
- Old occupancy tăng và promotion cao: nhiều object sống sót qua young collection.
- Pause ngắn nhưng concurrent cycle dùng CPU cao: collector có thể chuyển chi phí từ pause sang concurrent work.
- Pause tăng cùng live bytes: công việc scan/copy/evacuate có thể tăng.

Đây là tín hiệu điều tra, không phải kết luận nguyên nhân. Cần đối chiếu throughput, traffic, cache size, queue depth và heap dump khi cần.

## 10. JFR, MXBeans và heap analysis

### 10.1. GarbageCollectorMXBean

Java Management API cung cấp số lần và thời gian collection tích lũy cho từng GC bean. Lấy hai snapshot cách nhau một khoảng thời gian để tính delta:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public final class GcCounters {
    public static void print() {
        for (GarbageCollectorMXBean bean :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.printf(
                "%s: count=%d, timeMs=%d%n",
                bean.getName(),
                bean.getCollectionCount(),
                bean.getCollectionTime()
            );
        }
    }
}
~~~

Tên bean và cách phân nhóm phụ thuộc collector. Collection time là thời gian do bean báo cáo, không phải tổng CPU time chính xác của mọi concurrent GC worker.

### 10.2. MemoryMXBean và MemoryPoolMXBean

MemoryMXBean cho heap used/committed/max ở snapshot. MemoryPoolMXBean cho usage theo pool mà JVM công bố. Tên pool thay đổi theo collector và JDK.

Có thể lấy delta giữa các snapshot để xem heap usage và pool occupancy biến động ra sao. Không gọi System.gc() chỉ để tạo snapshot trong production; hành động đó có thể gây collection ngoài dự kiến và làm sai lệch phép đo.

### 10.3. JFR

JFR cung cấp dữ liệu runtime như GC event, GC phase, heap summary, allocation sample, CPU load và thread activity tùy JDK/recording configuration.

Bắt đầu recording:

~~~bash
jcmd <pid> JFR.start name=gc-cost settings=profile duration=120s filename=gc-cost.jfr
~~~

Xem tổng quan:

~~~bash
jfr summary gc-cost.jfr
~~~

Có thể in một số event nếu recording chứa chúng:

~~~bash
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary,jdk.ObjectAllocationSample gc-cost.jfr
~~~

Event name, field và cấu hình mặc định thay đổi theo JDK. ObjectAllocationSample là sampling, không phải bản ghi đầy đủ từng allocation. Dùng JFR để tìm xu hướng và call path, không cộng sample rồi coi đó là tổng allocation chính xác.

### 10.4. Heap histogram và heap dump

Histogram giúp xem class nào có nhiều instance hoặc shallow bytes:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Heap dump và công cụ như Eclipse MAT có thể giúp phân tích:

- Object count và shallow size.
- Retained size.
- Dominator tree.
- Paths to GC roots.
- Cache, queue, map và object graph giữ dữ liệu lâu.

Các thao tác histogram/heap dump có thể tốn thời gian, memory và pause đáng kể. Heap dump có thể chứa dữ liệu nhạy cảm; kiểm soát quyền truy cập và vị trí lưu theo quy trình vận hành.

## 11. Đo chi phí GC trong container và môi trường có giới hạn

### 11.1. CPU quota làm thay đổi thời gian collection

Nếu container chỉ được cấp một phần CPU core, GC worker và application thread phải chia sẻ quota đó. Concurrent collector có thể kéo dài cycle khi CPU bị throttling; tăng worker count có thể làm tranh chấp nặng hơn.

Theo dõi CPU throttling và quota cùng GC log. Trên cgroup v2, các file CPU thường gồm cpu.max và cpu.stat; đường dẫn thực tế phụ thuộc cgroup namespace và runtime.

### 11.2. Memory limit khác heap max

Container memory limit bao gồm nhiều thành phần process, không chỉ Java heap. Nếu -Xmx chiếm gần toàn bộ limit, thread stack, metaspace, direct buffer, code cache và native memory có thể làm cgroup vượt giới hạn trước khi heap chạm max.

Theo dõi:

- Heap used/committed/max.
- Process RSS.
- Cgroup memory current/max/events.
- Native Memory Tracking nếu đã bật.
- Direct buffer và thread count.
- GC reserve/headroom theo collector.

### 11.3. CPU thấp không nhất thiết nghĩa GC rẻ

Nếu CPU quota rất nhỏ hoặc process bị throttling, GC có thể không được cấp đủ CPU để hoàn tất nhanh. CPU utilization quan sát được có thể chạm quota, trong khi wall-clock cycle duration và latency tăng.

Đối chiếu CPU usage với throttling counters và application throughput. Không tăng GC worker chỉ dựa vào việc thấy GC cycle dài.

## 12. Quy trình điều tra khi GC tốn kém

1. **Ghi baseline:** JDK/vendor, collector, -Xms/-Xmx, container CPU/memory limit, traffic, throughput và p95/p99 latency.
2. **Đo allocation rate:** dùng JFR/allocation profiler hoặc counter phù hợp; tách theo thread/class/call path khi có thể.
3. **Đo live-set trend:** so sánh heap after-GC/old occupancy trong các khoảng tải tương đương.
4. **Đọc GC log:** phân loại young, mixed, concurrent, full/degenerate collection; xem pause, cycle duration và before/after usage.
5. **Đánh giá survival/promotion:** tìm xem object mới chết nhanh hay sống lâu và chuyển sang old.
6. **Kiểm tra object graph:** dùng histogram/heap dump khi live set cao hoặc tăng liên tục; tìm retained size và path to GC roots.
7. **Kiểm tra tài nguyên:** CPU quota/throttling, memory bandwidth nếu có số liệu, RSS, native memory và thread count.
8. **Xác định loại chi phí:** allocation churn, live-set scanning/copying, barrier/remembered-set work, pause coordination hay native memory pressure.
9. **Thử thay đổi có mục tiêu:** giảm allocation, giới hạn queue/cache, sửa retention, tăng headroom hoặc thay đổi collector/worker configuration nếu số liệu ủng hộ.
10. **Đo lại cùng workload:** so sánh throughput, p95/p99, pause distribution, GC CPU, allocation rate, after-GC occupancy và RSS.

Không thay đổi đồng thời nhiều biến như heap size, collector, worker count và application allocation nếu mục tiêu là xác định nguyên nhân. Thay đổi từng nhóm có kiểm soát giúp kết quả dễ diễn giải.

## 13. Ví dụ phân tích ba workload

### 13.1. Workload A: allocation cao, live set thấp

Giả sử một API cấp phát khoảng 180 MiB/s. Sau các young collection tương đương, heap used trở lại quanh 500 MiB và old occupancy ổn định. Young GC xuất hiện dày nhưng pause ngắn.

Giải thích có thể là object ngắn hạn được tạo rồi chết nhanh. Cần xem allocation profile để tìm DTO, String, array hoặc object trung gian tạo nhiều. Nếu CPU time của GC đáng kể, giảm churn có thể cải thiện throughput. Nếu pause và GC CPU rất thấp, tối ưu allocation có thể không phải ưu tiên cao nhất.

### 13.2. Workload B: allocation thấp, live set cao

Một dịch vụ tải cache khoảng 3 GiB khi warmup, sau đó chỉ cấp phát ít. Heap after-GC vẫn cao nhưng ổn định, GC không thường xuyên.

Đây có thể là cache hợp lệ chứ không phải leak. Cần xem retained size, hit rate, eviction, TTL, memory limit và thời gian warmup. Nếu cache không có giới hạn hoặc key cardinality tăng vô hạn, live set có thể tiếp tục tăng và trở thành retention problem.

### 13.3. Workload C: allocation cao, live set tăng

Một pipeline tạo event liên tục, nhưng consumer xử lý chậm hơn producer. Queue depth tăng và heap after-GC cũng tăng.

GC không thể thu hồi event còn nằm trong queue. Tăng heap có thể kéo dài thời gian trước khi cạn memory nhưng không sửa mất cân bằng producer/consumer. Cần backpressure, giới hạn queue, giảm payload, tăng năng lực consumer hoặc điều chỉnh batch/lifetime.

## 14. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
|---|---|
| Allocation rate cao đồng nghĩa memory leak | Có thể là object ngắn hạn tạo churn |
| Live set cao luôn là leak | Cache hoặc dữ liệu nghiệp vụ có thể cần được giữ |
| Heap used là live set chính xác | Heap used có thể gồm garbage chưa được thu hồi |
| GC count cao luôn xấu | Young collection ngắn và thường xuyên có thể là hành vi bình thường |
| Pause time bằng tổng GC CPU time | Concurrent work tiêu thụ CPU ngoài pause |
| Tăng heap luôn giảm mọi chi phí GC | Có thể giảm frequency nhưng tăng footprint/headroom pressure và không sửa retention |
| GC worker càng nhiều càng nhanh | CPU quota, memory bandwidth và contention có thể làm chậm application |
| Concurrent collector không có pause | Vẫn có thể có các pha STW ngắn |
| GC barrier là synchronization của ứng dụng | Barrier phục vụ invariant của collector |
| Heap dump cho biết allocation call path | Heap dump cho thấy object đang sống/được giữ; cần allocation profiler để tìm nơi tạo |
| RSS cao chứng minh heap quá lớn | RSS còn gồm native memory, stack, metaspace và mapping |
| System.gc() là cách đo GC bình thường | Nó có thể làm thay đổi workload và kích hoạt collection ngoài dự kiến |

## 15. Ghi nhớ

Chi phí GC chịu ảnh hưởng đồng thời bởi allocation rate, live set và tài nguyên. Allocation rate cao làm vùng cấp phát đầy nhanh và có thể tạo nhiều young collection; live set lớn làm tăng công việc giữ, quét, copy hoặc relocate object; CPU và memory bandwidth hạn chế làm collector cạnh tranh với application thread và kéo dài chu kỳ.

Hãy tách pause time khỏi concurrent GC time và GC CPU time. Heap used sau GC là chỉ báo về dữ liệu còn lại theo collector, không phải retained size chính xác. Heap max lớn hơn có thể tăng headroom nhưng không loại bỏ object graph lớn, retention leak hoặc native memory pressure.

Khi điều tra, kết hợp GC log, JFR, MXBeans, allocation profiler, heap histogram/dump, NMT và số liệu OS/container. Phân loại vấn đề trước khi tối ưu: allocation churn, live-set/retention, scan/copy/barrier cost, CPU quota hay native memory. Sau đó thay đổi một nhóm nguyên nhân và đo lại trên cùng workload với throughput, latency, GC CPU, pause và memory footprint.
