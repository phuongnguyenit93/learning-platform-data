# Ảnh hưởng của tính cục bộ dữ liệu, cache và cấp phát

Hai chương trình thực hiện cùng một phép tính và đọc cùng một lượng dữ liệu vẫn có thể có hiệu năng rất khác nhau. Một chương trình có thể truy cập dữ liệu theo thứ tự liên tục, tái sử dụng vùng nhớ vừa đọc và cấp phát ít đối tượng ngắn hạn; chương trình khác có thể nhảy qua nhiều vùng nhớ, tạo nhiều đối tượng nhỏ rồi bỏ chúng ngay sau đó. Khác biệt không nằm ở số phép toán nhìn thấy trong mã nguồn mà ở cách dữ liệu được bố trí, di chuyển, lưu giữ và thu hồi trong lúc chạy.

**Data locality** (tính cục bộ dữ liệu) mô tả mức độ các lần truy cập tập trung vào dữ liệu gần nhau về thời gian hoặc vị trí. **Cache** giữ bản sao dữ liệu hoặc kết quả ở nơi truy cập nhanh hơn để giảm chi phí lấy lại. **Memory allocation** cấp phát vùng nhớ cho dữ liệu và quản lý vòng đời của vùng nhớ đó. Ba yếu tố liên quan chặt chẽ: layout dữ liệu ảnh hưởng cache behavior; cache và buffer làm thay đổi working set; allocation pattern ảnh hưởng vị trí, lifetime và khả năng tái sử dụng memory.

Trong module **RUNTIME_FUNDAMENTALS**, bài này xem hiệu năng ở cấp chương trình và runtime nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Các runtime có thể quản lý object, heap, garbage collection hoặc allocator theo cách khác nhau, nhưng nguyên tắc về locality, hierarchy, working set, cache policy và chi phí cấp phát vẫn áp dụng cho cả native code, managed runtime và hệ thống hỗn hợp.

## 1. Data locality là gì?

### 1.1. Dữ liệu gần nhau theo vị trí

**Spatial locality** (tính cục bộ không gian) là xu hướng một chương trình truy cập các địa chỉ nằm gần địa chỉ vừa được truy cập. Ví dụ, duyệt lần lượt các phần tử trong một vùng nhớ liên tục thường có spatial locality tốt hơn việc đi theo các pointer đến những object nằm rải rác.

Khi dữ liệu nằm gần nhau, một lần tải có thể đưa vào cache cả vùng chứa nhiều dữ liệu sẽ được dùng tiếp theo. CPU có thể tận dụng cache line và prefetching để giảm số lần phải chờ bộ nhớ chính.

### 1.2. Dữ liệu được dùng lại theo thời gian

**Temporal locality** (tính cục bộ thời gian) là xu hướng một dữ liệu đã được truy cập gần đây sẽ được truy cập lại trong tương lai gần.

Ví dụ:

- Một cấu hình được đọc trong nhiều request.
- Một bảng tra cứu được dùng lặp lại trong vòng xử lý.
- Một object metadata được nhiều bước của cùng operation sử dụng.
- Một đoạn instruction được thực thi lặp lại trong loop.

Nếu dữ liệu còn nằm trong cache khi được dùng lại, lần truy cập tiếp theo có thể nhanh hơn so với việc phải lấy lại từ tầng memory chậm hơn.

### 1.3. Locality không chỉ là thuộc tính của mã

Locality hình thành từ sự kết hợp của:

- Access pattern của chương trình.
- Data layout và object layout.
- Kích thước working set.
- Cache hierarchy và memory controller.
- Scheduler, thread placement và NUMA topology.
- Allocation pattern và lifetime.
- Các workload khác cùng chia sẻ CPU/memory.

Một vòng lặp đơn giản vẫn có thể có locality kém nếu dữ liệu nằm rải rác hoặc working set vượt xa cache phù hợp.

### 1.4. Locality tốt không có nghĩa luôn nhanh hơn

Một cách bố trí tăng locality cho một thao tác có thể làm thao tác khác đắt hơn. Ví dụ, gom dữ liệu theo kiểu truy cập đọc có thể giúp scan nhanh nhưng khiến cập nhật một record phải chạm nhiều vùng nhớ. Cần tối ưu theo workload thực tế thay vì một nguyên tắc layout duy nhất.

## 2. Memory hierarchy

### 2.1. Bộ nhớ có nhiều tầng

CPU và hệ thống thường dùng nhiều tầng lưu trữ với dung lượng, độ trễ và chi phí khác nhau:

~~~text
CPU registers
     |
     v
L1 cache
     |
     v
L2 cache
     |
     v
Last-level cache (ví dụ L3)
     |
     v
Main memory (DRAM)
     |
     v
OS page cache / storage cache
     |
     v
SSD / disk / remote storage
~~~

Sơ đồ là mô hình khái quát. Một CPU cụ thể có thể có cache riêng hoặc cache chia sẻ, số tầng khác nhau và topology phức tạp hơn.

### 2.2. Registers

Registers nằm gần đơn vị thực thi nhất và giữ operand hoặc trạng thái CPU đang cần. Compiler và CPU quyết định cách dùng register. Nếu giá trị không thể giữ trong register, nó có thể được spill ra stack hoặc memory.

### 2.3. CPU caches

CPU cache giữ các cache line được lấy từ memory hierarchy. Cache có thể được chia thành L1, L2 và last-level cache; một số cache riêng cho instruction hoặc data, một số được chia sẻ giữa các core.

Cache hit xảy ra khi dữ liệu cần thiết có sẵn ở tầng cache được kiểm tra. Cache miss khiến hệ thống phải tìm dữ liệu ở tầng tiếp theo, có thể làm CPU chờ lâu hơn.

### 2.4. Main memory

DRAM cung cấp dung lượng lớn hơn cache nhưng thường có latency cao hơn và chịu giới hạn bandwidth. Khi dữ liệu không nằm trong cache, CPU phải lấy từ memory qua memory controller và interconnect.

### 2.5. OS page cache

Hệ điều hành có thể giữ các page của file trong RAM để giảm lần đọc storage tiếp theo. Đây là cache ở tầng filesystem/I/O, khác với CPU cache line.

Một file read có thể được phục vụ từ page cache nhưng dữ liệu vẫn phải được đưa qua các tầng CPU cache khi CPU xử lý. Hai loại cache có đơn vị và policy khác nhau.

### 2.6. Storage và remote cache

SSD, disk, network filesystem, object store hoặc remote cache có thể tạo thêm tầng lưu trữ. Chi phí truy cập phụ thuộc thiết bị, network, queue, protocol và cache ở các tầng trung gian.

Không nên gom mọi độ trễ thành “cache miss”: CPU cache miss, page cache miss và application cache miss là các sự kiện khác nhau.

## 3. Cache line, cache hit và cache miss

### 3.1. Cache line

CPU cache thường truyền dữ liệu theo đơn vị **cache line**, tức một khối byte liên tiếp, thay vì chỉ tải đúng một field nhỏ. Kích thước cache line phụ thuộc kiến trúc; không nên hard-code một kích thước phổ quát nếu phần mềm cần chạy trên nhiều target.

Khi chương trình đọc một địa chỉ, cache line chứa địa chỉ đó có thể được đưa vào cache. Các byte lân cận sau đó có thể được truy cập mà không cần một lần lấy dữ liệu độc lập từ memory.

### 3.2. Cache hit

Cache hit xảy ra khi dữ liệu được yêu cầu có trong cache phù hợp. Hit thường giảm latency và traffic đến tầng memory chậm hơn.

### 3.3. Cache miss

Cache miss xảy ra khi cache không có cache line cần thiết. Hệ thống phải lấy dữ liệu từ tầng tiếp theo. Một miss có thể kéo theo:

- Độ trễ chờ memory.
- Memory bandwidth tiêu thụ.
- Cache line khác bị thay thế.
- Các request memory khác phải xếp hàng.

### 3.4. Cache miss không phải lúc nào cũng gây cùng chi phí

Một miss có thể được che giấu phần nào nếu CPU có thể thực thi instruction độc lập trong khi chờ. Nhiều miss độc lập có thể được xử lý song song ở một mức độ nhất định. Pointer chasing tuần tự thường khó che giấu hơn vì địa chỉ tiếp theo chỉ biết sau khi đọc xong pointer hiện tại.

### 3.5. Sequential access và random access

Truy cập tuần tự trên vùng nhớ liên tục thường tận dụng spatial locality và prefetching tốt. Truy cập ngẫu nhiên vào nhiều vùng nhỏ có thể gây cache miss và TLB miss nhiều hơn, đặc biệt khi working set lớn.

Điều này không có nghĩa random access luôn sai: index, hash table hoặc graph algorithm có thể cần nó. Mục tiêu là hiểu chi phí truy cập và chọn representation phù hợp.

## 4. Translation Lookaside Buffer và page locality

### 4.1. Virtual address cần được dịch

Process thường truy cập virtual address. Phần cứng memory management unit (MMU) dịch virtual address sang physical address theo page table.

### 4.2. TLB

**Translation Lookaside Buffer (TLB)** là cache các kết quả dịch địa chỉ. TLB hit giúp tránh phải tra page table nhiều bước; TLB miss có thể cần page-table walk.

### 4.3. Working set và số page

Một workload chạm vào nhiều page khác nhau có thể tạo áp lực TLB. Dữ liệu rải rác trên nhiều page có thể kém hiệu quả hơn dữ liệu có cùng lượng byte nhưng được bố trí tập trung.

### 4.4. Page fault

Page fault xảy ra khi truy cập page cần xử lý mapping hoặc trạng thái page. Một số page fault được xử lý nhanh nếu page đã có trong RAM nhưng mapping cần cập nhật; một số có thể phải đọc từ storage hoặc thực hiện công việc khác.

Page fault không đồng nghĩa luôn phải đọc disk. Cần phân biệt minor/soft fault với major fault theo công cụ và OS.

### 4.5. Huge pages

Một số hệ thống hỗ trợ page lớn để giảm số entry TLB cho vùng nhớ lớn. Tuy nhiên, page lớn có thể làm tăng internal fragmentation hoặc ảnh hưởng cấp phát/NUMA. Chỉ nên cân nhắc khi workload và platform measurement cho thấy lợi ích.

## 5. Working set và memory footprint

### 5.1. Working set

**Working set** là tập dữ liệu mà workload đang truy cập tích cực trong một khoảng thời gian. Working set có thể gồm code, object, index, buffer, metadata và file page.

Nếu working set phù hợp với cache hoặc memory capacity hữu hiệu, locality có thể tốt. Nếu working set lớn hơn nhiều, dữ liệu liên tục bị thay thế và phải nạp lại.

### 5.2. Working set thay đổi theo phase

Một chương trình có thể có các phase:

- Startup và load metadata.
- Warm-up và tạo cache.
- Xử lý request thông thường.
- Batch scan dữ liệu lớn.
- Cleanup hoặc compaction.

Mỗi phase có working set khác nhau. Một cache tốt cho steady state có thể gây áp lực memory trong startup hoặc batch job.

### 5.3. Memory footprint không chỉ là heap

Process footprint có thể gồm:

- Heap hoặc managed objects.
- Native allocations.
- Thread stacks.
- Code và JIT code cache.
- Memory-mapped files.
- Shared memory.
- Runtime metadata.
- Buffers và caches.

Chỉ nhìn heap size có thể bỏ qua phần memory làm working set vượt capacity.

### 5.4. Cache pollution

Một tác vụ scan dữ liệu lớn có thể đưa nhiều cache line ít được dùng lại vào cache, thay thế dữ liệu nóng của workload khác. Đây là một dạng cache pollution.

Có thể giảm tác động bằng cách thay đổi thứ tự xử lý, chia phase, dùng streaming, giới hạn prefetch hoặc áp dụng cache policy phù hợp nếu nền tảng hỗ trợ.

### 5.5. Locality ở cấp process và host

Một process có locality tốt khi chạy một mình vẫn có thể bị ảnh hưởng khi host chạy nhiều process cạnh tranh cache, memory bandwidth hoặc TLB. Performance cần được đo trong môi trường gần production.

## 6. Pointer chasing và indirection

### 6.1. Pointer chasing

Pointer chasing là truy cập dữ liệu bằng cách đọc pointer hiện tại để tìm địa chỉ của phần tử tiếp theo. Nếu các phần tử nằm rải rác, mỗi bước có thể cần một cache miss và bước tiếp theo phụ thuộc vào kết quả vừa đọc.

~~~text
Node A -> Node F -> Node C -> Node K -> Node B
  |        |        |        |        |
memory regions scattered across address space
~~~

### 6.2. Vì sao indirection tốn chi phí?

Một cấu trúc nhiều lớp tham chiếu có thể tạo:

- Nhiều lần tải pointer.
- Cache miss do object nằm xa nhau.
- TLB pressure do chạm nhiều page.
- Branch khó dự đoán.
- Allocation overhead cho object nhỏ.
- Memory footprint lớn do header và alignment.

### 6.3. Contiguous representation

Lưu dữ liệu liên tục trong array hoặc block có thể giảm pointer chasing và tận dụng prefetching. Tuy nhiên, cần cân nhắc chi phí resize, insert/delete, copy và cập nhật.

### 6.4. Index thay cho chuỗi object

Một cấu trúc có thể dùng index số nguyên vào một vùng dữ liệu liên tục thay vì pointer đến object phân tán. Index có thể nhỏ hơn pointer và dễ serialize hơn, nhưng cần quản lý tính hợp lệ khi vùng dữ liệu thay đổi.

### 6.5. Không phải mọi pointer đều xấu

Pointer và reference giúp biểu diễn graph, cây, object có lifetime khác nhau và cấu trúc động. Chúng phù hợp khi truy cập thực sự cần quan hệ đó. Vấn đề là chi phí locality/indirection phải tương xứng với lợi ích mô hình.

## 7. Data layout: AoS, SoA và AoSoA

### 7.1. Array of Structures (AoS)

AoS lưu từng record đầy đủ rồi đến record tiếp theo:

~~~text
Record 0: [x0, y0, z0, flag0]
Record 1: [x1, y1, z1, flag1]
Record 2: [x2, y2, z2, flag2]
~~~

AoS phù hợp khi mỗi thao tác thường đọc hoặc cập nhật nhiều field của cùng một record.

### 7.2. Structure of Arrays (SoA)

SoA lưu từng field thành một vùng liên tục:

~~~text
x:    [x0, x1, x2, x3, ...]
y:    [y0, y1, y2, y3, ...]
z:    [z0, z1, z2, z3, ...]
flag: [f0, f1, f2, f3, ...]
~~~

SoA phù hợp khi thao tác quét một field trên nhiều record, hoặc khi vectorization cần dữ liệu cùng loại liên tục.

### 7.3. AoSoA

Array of Structures of Arrays chia dữ liệu thành block; trong mỗi block, các field được tổ chức thành array. Cách này có thể cân bằng truy cập theo record với xử lý vector theo field, nhưng layout phức tạp hơn.

### 7.4. So sánh

| Layout | Điểm mạnh | Giới hạn |
|---|---|---|
| AoS | Dễ xử lý nhiều field của một record | Scan một field có thể tải thêm field không cần |
| SoA | Tốt cho scan theo field và vectorization | Ghép nhiều field của một record cần truy cập nhiều vùng |
| AoSoA | Có thể cân bằng block và vector access | Tăng complexity, cần chọn block size |

### 7.5. Chọn theo access pattern

Nếu workload thường tính một phép toán trên tất cả giá trị của một field, SoA có thể giảm lượng dữ liệu không cần tải. Nếu mỗi operation cần toàn bộ record, AoS có thể phù hợp hơn.

Không nên đổi layout chỉ dựa trên tên kỹ thuật. Hãy đo workload đại diện, kể cả update, serialization và memory usage.

## 8. Alignment, padding và false sharing

### 8.1. Alignment

Một số loại dữ liệu hoặc instruction hoạt động hiệu quả hơn khi địa chỉ đáp ứng alignment nhất định. Compiler và allocator thường xử lý alignment theo ABI và target, nhưng layout tùy chỉnh có thể cần chú ý.

### 8.2. Padding

Padding là byte đệm được thêm vào để đáp ứng alignment hoặc tách vùng dữ liệu. Padding có thể giúp tránh một số vấn đề truy cập, nhưng làm tăng footprint.

### 8.3. False sharing

False sharing xảy ra khi các thread cập nhật những biến logic độc lập nhưng các biến nằm trên cùng cache line. Cache coherence protocol có thể phải chuyển quyền sở hữu cache line giữa các core, làm giảm hiệu năng.

~~~text
Cache line
  [ counter_thread_A | counter_thread_B ]
       core A writes      core B writes
       cache line may bounce between cores
~~~

### 8.4. Phân biệt false sharing với data race

False sharing không nhất thiết là data race. Hai thread có thể cập nhật các biến khác nhau một cách đúng đắn nhưng vẫn gây traffic coherence. Data race là vấn đề đồng bộ và correctness; false sharing là vấn đề hiệu năng.

### 8.5. Cách giảm false sharing

Có thể cân nhắc:

- Tách dữ liệu ghi thường xuyên của các thread.
- Padding hoặc alignment theo target khi có bằng chứng.
- Dùng per-thread/per-core counters rồi tổng hợp.
- Giảm tần suất cập nhật shared metadata.
- Thay đổi ownership để mỗi thread ghi vùng riêng.

Padding không phải giải pháp miễn phí; nó tăng memory footprint và phụ thuộc cache line/architecture. Cần đo trước và sau.

## 9. NUMA và memory locality theo phần cứng

### 9.1. NUMA

**Non-Uniform Memory Access (NUMA)** là kiến trúc trong đó thời gian hoặc bandwidth truy cập memory phụ thuộc node/CPU socket mà memory được gắn với.

Một thread có thể truy cập memory local nhanh hơn memory thuộc node khác, tùy topology.

### 9.2. First-touch và placement

Một số hệ thống dùng chính sách placement dựa trên node đầu tiên chạm vào page. Nếu thread trên node A khởi tạo dữ liệu nhưng thread node B xử lý chính, workload có thể truy cập remote memory nhiều hơn.

Semantics cụ thể phụ thuộc OS và memory policy.

### 9.3. NUMA-aware allocation

Một số allocator và OS API cho phép đặt memory gần CPU/node dự kiến sử dụng. Đây là tối ưu chuyên sâu, có thể gây mất cân bằng nếu workload di chuyển hoặc nhiều thread cùng dùng dữ liệu.

### 9.4. Thread placement và data placement

Locality tốt thường cần cân nhắc cả nơi thread chạy và nơi dữ liệu nằm. Pin thread vào CPU nhưng để dữ liệu ở remote node có thể không cải thiện hiệu năng.

### 9.5. Khi nào cần quan tâm NUMA?

NUMA thường đáng chú ý ở server nhiều socket, workload memory-intensive, database, analytics hoặc process có working set lớn. Với workload nhỏ, lợi ích có thể không đáng với complexity.

## 10. Các loại cache cần phân biệt

### 10.1. CPU cache

CPU cache do phần cứng quản lý, thường theo cache line và cache coherence policy. Ứng dụng ảnh hưởng đến nó gián tiếp qua access pattern, layout, working set và concurrency.

### 10.2. TLB cache

TLB cache kết quả dịch địa chỉ virtual-to-physical. Page locality và working set theo page ảnh hưởng TLB behavior.

### 10.3. OS page cache

Page cache giữ nội dung file trong RAM để giảm storage I/O. OS quản lý eviction và dirty page writeback theo policy riêng.

### 10.4. Application cache

Application cache lưu kết quả hoặc dữ liệu theo key, ví dụ config, query result, object metadata hoặc response. Ứng dụng/runtime thường kiểm soát key, TTL, invalidation và eviction.

### 10.5. Runtime cache

Runtime có thể cache metadata, method lookup, class/module resolution, compiled code, reflection result hoặc JIT profile. Những cache này thuộc runtime implementation và có lifecycle riêng.

### 10.6. Remote/distributed cache

Distributed cache lưu dữ liệu ngoài process, truy cập qua network. Nó có thể giảm tải database nhưng thêm network latency, serialization, consistency và availability concerns.

### 10.7. Bảng phân biệt

| Cache | Đơn vị thường lưu | Quản lý chính | Nguyên nhân miss thường gặp |
|---|---|---|---|
| CPU cache | Cache line | CPU hardware | Line chưa có hoặc bị thay thế |
| TLB | Address translation | MMU/hardware + OS | Translation chưa có trong TLB |
| OS page cache | File page | OS | Page chưa resident hoặc bị evict |
| Runtime cache | Metadata/code/profile | Runtime | Chưa tạo, invalidated hoặc evicted |
| Application cache | Value theo key | Application/cache service | Key chưa có, hết hạn hoặc invalidated |
| Distributed cache | Value theo key qua network | Cache cluster/service | Miss, eviction, timeout hoặc node failure |

## 11. Application cache: hit, miss và eviction

### 11.1. Cache hit

Cache hit xảy ra khi key được yêu cầu có entry hợp lệ. Lợi ích phụ thuộc:

- Chi phí lookup.
- Chi phí lấy dữ liệu từ nguồn gốc.
- Hit rate.
- Serialization/deserialization.
- Network latency nếu cache ở xa.
- Memory và CPU dùng để duy trì cache.

### 11.2. Cache miss

Cache miss khiến ứng dụng phải lấy dữ liệu từ nguồn khác hoặc tính lại. Nếu miss rate cao, cache có thể thêm overhead mà không giảm đáng kể công việc.

### 11.3. Eviction

Cache có capacity hữu hạn nên cần loại bỏ entry. Policy có thể dựa trên LRU, LFU, FIFO, TTL, size hoặc chính sách tùy workload.

Không có eviction policy tốt nhất cho mọi phân phối truy cập. Một cache với working set thay đổi nhanh có thể hoạt động kém dưới policy phù hợp với workload ổn định.

### 11.4. TTL

Time-to-live giới hạn thời gian entry được coi là hợp lệ. TTL đơn giản nhưng không bảo đảm dữ liệu luôn mới giữa các lần cập nhật; nó tạo một cửa sổ stale data theo policy.

### 11.5. Invalidation

Invalidation loại bỏ hoặc đánh dấu entry không còn hợp lệ khi dữ liệu nguồn thay đổi. Các cách thường gặp:

- Explicit invalidation khi write.
- Version/generation key.
- TTL hoặc time-based refresh.
- Event-driven invalidation.
- Revalidation với source.

Cache invalidation sai có thể gây lỗi correctness, không chỉ làm cache hit rate giảm.

### 11.6. Cache key

Cache key phải bao gồm mọi input ảnh hưởng đến kết quả. Nếu kết quả phụ thuộc tenant, authorization scope, locale hoặc version nhưng key bỏ qua các yếu tố đó, cache có thể trả dữ liệu của context khác.

### 11.7. Cache stampede

Khi entry phổ biến hết hạn, nhiều request có thể đồng thời tính lại hoặc truy vấn nguồn. Có thể dùng single-flight, request coalescing, refresh trước hạn, jitter TTL hoặc giới hạn concurrency.

### 11.8. Cache pollution

Một workload quét nhiều key chỉ dùng một lần có thể đẩy các entry nóng ra khỏi cache. Có thể tách cache theo workload, dùng admission policy hoặc không cache các item có xác suất tái sử dụng thấp.

## 12. Allocation là gì?

### 12.1. Cấp phát bộ nhớ

**Memory allocation** là quá trình yêu cầu một vùng nhớ để giữ dữ liệu. Vùng nhớ có thể được cấp từ:

- Stack hoặc execution frame theo cơ chế runtime/compiler.
- Heap do allocator quản lý.
- Managed heap có garbage collector.
- Native allocator.
- Arena, region hoặc memory pool.
- Memory mapping do OS cung cấp.
- Shared memory hoặc buffer chuyên dụng.

Không phải mọi runtime đều dùng cùng mô hình; một process có thể kết hợp nhiều allocator và nhiều loại vùng nhớ.

### 12.2. Allocation có chi phí

Một allocation có thể cần:

- Tìm block phù hợp.
- Cập nhật allocator metadata.
- Đồng bộ giữa thread.
- Lấy thêm page từ OS.
- Zero hoặc initialize vùng nhớ theo contract.
- Cập nhật GC metadata hoặc reference tracking.
- Căn chỉnh và quản lý lifetime.

Chi phí phụ thuộc kích thước, allocator, contention, reuse và trạng thái memory.

### 12.3. Deallocation và reclamation

Giải phóng bộ nhớ có thể là:

- Explicit free/release.
- Trả object về pool.
- Thu hồi theo region/arena.
- Garbage collection.
- Reference counting.
- Unmap hoặc trả page về OS.

Việc object không còn được dùng ở mức logic không đồng nghĩa memory lập tức được trả về OS. Runtime/allocator có thể giữ vùng nhớ để tái sử dụng.

### 12.4. Allocation rate và retained memory

- **Allocation rate** là lượng hoặc số allocation phát sinh theo thời gian.
- **Retained memory** là lượng memory còn được giữ sống hoặc giữ lại sau các thao tác thu hồi.

Allocation rate cao có thể tạo GC pressure dù retained memory ổn định. Retained memory cao có thể gây pressure dù allocation rate thấp.

### 12.5. Object size và allocator behavior

Nhiều object nhỏ có thể tạo overhead metadata và alignment đáng kể. Allocator có thể dùng size class, free list, slab hoặc arena để giảm chi phí quản lý, nhưng layout cụ thể phụ thuộc implementation.

## 13. Allocation ảnh hưởng locality như thế nào?

### 13.1. Allocation gần nhau có thể cải thiện locality

Nếu các object thường được truy cập cùng nhau được cấp phát gần nhau, chúng có thể nằm trong ít cache line/page hơn. Điều này có thể cải thiện spatial locality.

### 13.2. Allocation phân tán

Nếu các object được cấp phát ở nhiều thời điểm, nhiều vùng heap hoặc nhiều allocator arena, chúng có thể nằm xa nhau. Một lần duyệt graph có thể chạm nhiều cache line và page.

### 13.3. Lifetime ảnh hưởng layout

Object có lifetime tương tự có thể được quản lý cùng region hoặc arena để thu hồi theo nhóm. Nếu lifetime trộn lẫn, vùng nhớ có thể bị giữ lâu hoặc tạo lỗ trống khó tái sử dụng.

### 13.4. Allocation churn

**Allocation churn** là việc tạo và thu hồi nhiều object trong thời gian ngắn. Churn có thể gây:

- CPU overhead cho allocator.
- GC frequency hoặc collection work tăng.
- Cache pollution do ghi/đọc object tạm.
- Memory bandwidth tiêu thụ.
- Fragmentation hoặc metadata overhead.

### 13.5. Allocation không luôn chậm

Một allocator hiện đại có thể cấp phát object nhỏ rất nhanh bằng bump pointer hoặc thread-local arena. Vấn đề thường xuất hiện ở tổng allocation rate, lifetime, cleanup, memory pressure và contention chứ không chỉ một lần allocation riêng lẻ.

## 14. Fragmentation và memory retention

### 14.1. Internal fragmentation

Internal fragmentation là phần dung lượng bên trong block được cấp phát nhưng không được ứng dụng sử dụng, ví dụ allocator cấp một size class lớn hơn request.

### 14.2. External fragmentation

External fragmentation là memory trống bị chia thành nhiều vùng nhỏ không liền nhau, khiến một request lớn khó tìm được block liên tục dù tổng dung lượng trống có thể đủ.

### 14.3. Fragmentation phụ thuộc allocator và workload

Kích thước allocation, thứ tự allocate/free, lifetime và concurrency ảnh hưởng fragmentation. Một workload có nhiều kích thước và lifetime khác nhau có thể khó quản lý hơn workload dùng block có kích thước ổn định.

### 14.4. Retained heap

Runtime có thể giữ heap đã mở rộng để tái sử dụng thay vì trả ngay cho OS. RSS có thể vẫn cao sau khi object đã được thu hồi. Cần phân biệt live object bytes, committed/reserved heap và resident memory.

### 14.5. Fragmentation không đồng nghĩa leak

Memory usage cao có thể do leak, cache có chủ ý, heap retention, fragmentation hoặc working set lớn. Cần dùng heap profile, allocation profile và native memory diagnostics để phân biệt.

## 15. Garbage collection và allocation pressure

### 15.1. GC

Garbage collector thu hồi object không còn reachable theo mô hình runtime. GC giúp giảm nhu cầu explicit free cho managed object, nhưng vẫn có chi phí CPU, memory và pause hoặc concurrent work.

### 15.2. Allocation pressure

Allocation pressure tăng khi runtime phải quản lý nhiều allocation mới trong thời gian ngắn. Heap có thể đầy nhanh hơn, khiến collection diễn ra thường xuyên hoặc phải xử lý nhiều object.

### 15.3. Object lifetime

Object sống ngắn có thể được thu hồi nhanh trong collector có generation; object sống lâu có thể được promote hoặc giữ trong vùng khác. Cơ chế cụ thể phụ thuộc GC implementation.

### 15.4. Giảm allocation churn

Có thể:

- Tránh tạo object trung gian không cần.
- Dùng streaming thay vì materialize toàn bộ dữ liệu.
- Tái sử dụng buffer có ownership rõ.
- Batch operation để giảm wrapper/temporary object.
- Chọn representation gọn hơn.
- Rút ngắn lifetime của object lớn.

### 15.5. Đừng tối ưu bằng cách giữ mọi thứ mãi mãi

Pooling hoặc cache quá rộng có thể giảm allocation nhưng làm retained memory tăng và GC phải quét nhiều object hơn. Giảm allocation không đồng nghĩa giảm tổng chi phí memory.

### 15.6. GC pause và latency

Một collector có thể có stop-the-world pause hoặc concurrent phase. Latency chịu ảnh hưởng bởi pause, allocation rate, live set, heap size và cấu hình. Cần đo pause distribution và application latency cùng lúc.

## 16. Pool, arena, slab và buffer reuse

### 16.1. Object pool

Object pool giữ sẵn object để tái sử dụng thay vì cấp phát mới mỗi lần. Nó có thể hữu ích khi tạo object đắt hoặc tài nguyên có setup cost lớn.

Nhưng pool cũng có chi phí:

- Lock hoặc contention.
- Giữ object lâu và tăng memory footprint.
- Reset trạng thái trước khi reuse.
- Nguy cơ dùng lại object khi còn reference cũ.
- Rò rỉ dữ liệu giữa request nếu không clear đúng.

### 16.2. Buffer pool

Buffer pool thường tái sử dụng vùng nhớ cho I/O hoặc serialization. Cần giới hạn tổng dung lượng, kích thước buffer và thời gian giữ buffer.

Buffer lớn giữ trong pool có thể làm giảm headroom cho workload khác.

### 16.3. Arena/region allocation

Arena cấp phát nhiều object trong một vùng và thu hồi toàn bộ vùng khi phase/job kết thúc. Nó phù hợp khi nhiều object có lifetime gần nhau.

Nếu một object cần sống lâu hơn arena, việc giữ reference có thể gây lỗi lifetime hoặc buộc giữ cả vùng memory lớn hơn nhu cầu.

### 16.4. Slab allocator

Slab allocator quản lý các block cùng size class, có thể giảm fragmentation và chi phí cấp phát cho loại object ổn định. Cách triển khai và hiệu quả phụ thuộc allocator.

### 16.5. Ring buffer

Ring buffer dùng vùng nhớ cố định hoặc bounded để tái sử dụng theo vòng. Nó phù hợp với stream hoặc producer-consumer có giới hạn, nhưng cần synchronization và policy khi buffer đầy.

### 16.6. Pooling có thể làm locality tệ hơn

Object được lấy từ pool có thể nằm ở nhiều vị trí cũ và không còn gần nhau theo access pattern mới. Pool giảm chi phí allocation nhưng không tự đảm bảo cache locality.

### 16.7. Khi nào nên dùng?

Chỉ dùng pooling/arena/slab khi:

- Có profile chỉ ra allocation hoặc setup là bottleneck.
- Lifetime và ownership đủ rõ.
- Pool có capacity và timeout phù hợp.
- Có reset/cleanup an toàn.
- Benchmark cho thấy lợi ích trong workload đại diện.

## 17. Cấp phát theo lifetime và ownership

### 17.1. Nhóm object theo lifetime

Có thể phân loại:

- Per-operation: chỉ sống trong một thao tác.
- Per-request: sống trong request.
- Per-task/job: sống đến khi job hoàn tất.
- Per-process: metadata hoặc cache dùng lâu.
- Shared/system: được nhiều process hoặc service dùng.

Nhóm object có lifetime tương tự có thể giúp chọn allocator hoặc cleanup boundary phù hợp.

### 17.2. Ownership

Mỗi vùng nhớ hoặc object cần quy tắc ownership:

- Ai tạo?
- Ai được đọc/ghi?
- Ai được giải phóng?
- Có thể chia sẻ đồng thời không?
- Có thể escape khỏi scope ban đầu không?
- Khi cancel hoặc exception, ai cleanup?

Ownership rõ giảm leak, double free, use-after-free và giữ memory ngoài ý muốn.

### 17.3. Stack, heap và escape

Một số compiler/runtime có thể giữ dữ liệu trong stack/frame, register hoặc chuyển allocation lên heap tùy lifetime và khả năng escape. Đây là implementation detail; không nên giả định mọi local variable đều nằm trên stack hoặc mọi object đều nằm trên heap.

Escape analysis có thể giúp runtime/compiler tránh heap allocation trong một số trường hợp, nhưng hiệu quả phụ thuộc target và code.

### 17.4. Explicit lifetime boundary

Kết thúc request/task/job là thời điểm phù hợp để release buffer, temporary object hoặc context không còn cần. Không giữ reference đến payload lớn trong callback hoặc cache nếu không có nhu cầu.

### 17.5. Resource pooling và cancellation

Nếu task bị cancel, tài nguyên đã mượn từ pool cần được trả lại đúng một lần. Cleanup phải an toàn cả khi operation fail giữa chừng hoặc callback đến muộn.

## 18. Cache và allocation có quan hệ hai chiều

### 18.1. Cache làm tăng retained memory

Application cache giữ object và dữ liệu lâu hơn, làm retained memory và working set tăng. Điều này có thể cải thiện hit rate nhưng đồng thời gây cache pollution hoặc GC pressure.

### 18.2. Allocation tạo dữ liệu cho cache

Cache miss có thể tạo object mới, deserialize payload hoặc materialize record. Nếu entry được tạo quá nhiều hoặc không có eviction, allocation và retained memory tăng.

### 18.3. Cache entry layout

Cache có thể dùng một object lớn chứa nhiều field, hoặc nhiều object nhỏ liên kết bằng pointer. Layout ảnh hưởng locality khi hit và chi phí eviction/invalidation.

### 18.4. Cache value copy và reference

Copy value có thể tăng allocation và memory bandwidth nhưng giảm chia sẻ mutable state. Giữ reference có thể tiết kiệm copy nhưng kéo dài lifetime và tạo synchronization/ownership complexity.

### 18.5. Cache capacity phải tính cả overhead

Giới hạn cache theo số entry có thể không kiểm soát được memory nếu entry size thay đổi nhiều. Có thể cần budget theo bytes, weight hoặc size estimate, đồng thời tính metadata và allocator overhead.

### 18.6. Cache và locality theo tenant

Một tenant có working set lớn có thể đẩy entry của tenant khác ra khỏi cache. Partitioning hoặc quota theo tenant có thể cải thiện fairness nhưng giảm khả năng chia sẻ capacity. Cần đo hit rate và memory theo workload.

## 19. Đo lường locality, cache và allocation

### 19.1. Không suy luận chỉ từ source code

Một đoạn code nhìn tuyến tính có thể tạo nhiều allocation hoặc truy cập dữ liệu gián tiếp. Ngược lại, compiler/runtime có thể tối ưu và bố trí dữ liệu tốt hơn dự kiến. Cần đo trên artifact và workload thật.

### 19.2. Metrics về CPU và memory

Có thể quan sát:

- CPU cycles và instructions.
- Cache references và cache misses nếu hardware/tool hỗ trợ.
- Branch misprediction.
- TLB miss và page fault.
- Memory bandwidth.
- Allocation count và allocation bytes.
- Allocation rate.
- Live/retained heap.
- GC frequency, pause và total time.
- RSS, working set và native memory.

Tên và khả năng thu thập metric phụ thuộc OS, CPU, runtime và profiler.

### 19.3. Allocation profiling

Allocation profiler có thể cho biết:

- Call site tạo nhiều object.
- Kích thước và loại allocation.
- Lifetime hoặc retention.
- Object nào giữ reference đến vùng nhớ lớn.
- Native allocation nếu profiler hỗ trợ.

Profiling có overhead và có thể lấy mẫu thay vì ghi mọi allocation.

### 19.4. Heap snapshot

Heap snapshot giúp xem object đang sống và quan hệ reference. Nó hữu ích để tìm retained object, cache không giới hạn hoặc object graph giữ memory lâu.

Snapshot thường chỉ phản ánh một thời điểm và có thể tốn memory/time; cần bảo vệ vì có thể chứa dữ liệu nhạy cảm.

### 19.5. Hardware performance counters

Performance counter có thể cung cấp cache miss, TLB event, cycles hoặc memory stall. Counter phụ thuộc kiến trúc và có thể bị multiplex hoặc ảnh hưởng bởi nhiều process.

Không so sánh trực tiếp counter giữa CPU khác nhau nếu semantics không tương đương.

### 19.6. Benchmark có kiểm soát

Benchmark cần:

- Workload đại diện.
- Dữ liệu và working set được xác định.
- Warm-up/cold state rõ.
- Số lần lặp đủ để thấy biến thiên.
- CPU/memory environment tương đương.
- Đo latency, throughput và resource cùng lúc.
- Kiểm tra output correctness.

### 19.7. Đo trước và sau

Khi thay layout hoặc allocator, so sánh:

- Runtime duration.
- Cache/TLB miss nếu có.
- Allocation rate.
- Peak và retained memory.
- GC time/pause.
- CPU utilization.
- Throughput và tail latency.

Một chỉ số cải thiện không bảo đảm tổng thể tốt hơn.

## 20. Ví dụ tổng hợp: xử lý một tập bản ghi lớn

Một service đọc hàng triệu bản ghi, tính điểm cho từng bản ghi rồi tổng hợp kết quả. Phiên bản đầu tiên lưu mỗi bản ghi thành object riêng, object chứa nhiều field và một số field là reference đến object phụ.

### 20.1. Triệu chứng

CPU utilization cao, thời gian scan lớn và allocation profiler cho thấy nhiều object trung gian. Heap snapshot cho thấy cache giữ nhiều metadata; cache miss làm deserialize lại dữ liệu.

### 20.2. Phân tích locality

Vòng xử lý chỉ cần ba numeric field nhưng AoS object chứa nhiều field khác và pointer đến object phụ. CPU phải tải thêm dữ liệu không cần; pointer chasing chạm nhiều vùng nhớ.

### 20.3. Thay đổi layout

Nhóm thử SoA cho ba field thường dùng, giữ metadata hiếm dùng ở cấu trúc riêng. Scan được thực hiện trên các vùng liên tục, giảm dữ liệu không cần tải trong hot loop.

### 20.4. Giảm allocation churn

Thay vì tạo object kết quả trung gian cho từng record, service ghi kết quả vào buffer bounded và tái sử dụng theo batch. Ownership của buffer được gắn với một task và trả về pool khi hoàn tất.

### 20.5. Điều chỉnh cache

Cache metadata được giới hạn theo memory budget, key bao gồm version dữ liệu và tenant scope. Entry ít được dùng bị eviction; miss được coalesce để tránh nhiều request cùng deserialize một giá trị.

### 20.6. Kiểm tra trade-off

Nhóm đo lại:

- Throughput scan.
- P95/P99 của job.
- Allocation bytes/record.
- Retained memory và peak RSS.
- Cache hit/miss.
- CPU cache/TLB counters nếu có.
- Kết quả tính toán và thứ tự side effect.

SoA có thể tăng tốc scan nhưng làm update hoặc serialize phức tạp hơn. Buffer pool giảm allocation nhưng phải giới hạn capacity và reset state. Cache hit rate cao chỉ có ích nếu dữ liệu đúng và memory budget vẫn an toàn.

### 20.7. Kết quả cần được xác nhận

Không thể kết luận tối ưu chỉ từ một benchmark nhỏ. Cần kiểm tra workload có nhiều kích thước dữ liệu, cache cold/warm, concurrency thực tế và host có contention tương tự production.

## 21. Các lỗi tối ưu thường gặp

| Lỗi | Hậu quả | Hướng xử lý |
|---|---|---|
| Chỉ đếm số phép toán | Bỏ qua memory stall và locality | Profile cache/memory behavior |
| Cho rằng mọi cache miss đều giống nhau | Chẩn đoán sai tầng cache | Phân biệt CPU cache, TLB, page cache và app cache |
| Dùng SoA cho mọi cấu trúc | Update/record access phức tạp hơn | Chọn theo access pattern |
| Tạo nhiều object nhỏ phân tán | Pointer chasing và allocation overhead | Đo layout, cân nhắc contiguous storage |
| Cache không giới hạn | Working set và retained memory tăng | Budget theo bytes, eviction |
| Chỉ tối ưu hit rate | Cache có thể trả stale data hoặc chi phí lookup cao | Đo end-to-end và correctness |
| Cache key thiếu tenant/version | Trả dữ liệu sai context | Bao gồm mọi input ảnh hưởng kết quả |
| Pool mọi object | Giữ memory, contention và reset cost | Pool khi có evidence |
| Reuse buffer không reset | Rò dữ liệu hoặc trạng thái giữa request | Ownership và reset policy |
| Arena giữ object sống lâu | Giữ cả vùng memory lớn | Chia region theo lifetime |
| Chỉ nhìn heap size | Bỏ sót native/stack/mapped memory | Theo dõi toàn process footprint |
| Nhầm retained heap với leak | Chẩn đoán sai nguyên nhân | Heap snapshot và allocation profile |
| Padding tùy tiện | Tăng footprint, có thể không giảm false sharing | Đo và xác định cache line/target |
| Pin thread mà không xét NUMA | Remote memory access tăng | Đo thread và data placement cùng nhau |
| Benchmark một lần | Nhiễu tạo kết luận sai | Lặp lại và giữ điều kiện tương đương |
| Giảm allocation bằng cách giữ object mãi | Retained memory/GC cost tăng | Cân bằng allocation rate và lifetime |

## 22. Quy trình tối ưu locality, cache và allocation

1. **Xác định bottleneck.** CPU, memory bandwidth, cache miss, TLB, allocation, GC hay storage?
2. **Chọn workload đại diện.** Kích thước dữ liệu, access pattern, concurrency và cache state.
3. **Đo baseline.** Latency, throughput, memory footprint, allocation và counters khả dụng.
4. **Xác định working set.** Dữ liệu nóng, dữ liệu hiếm dùng và lifetime.
5. **Phân tích access pattern.** Sequential, random, repeated, pointer chasing hay scan.
6. **Kiểm tra data layout.** AoS, SoA, AoSoA, contiguous block và indirection.
7. **Phân tích allocation.** Call site, allocation rate, retained memory, fragmentation và GC.
8. **Đánh giá cache.** Hit/miss, key, invalidation, eviction, capacity và stampede.
9. **Chọn thay đổi có giả thuyết.** Một thay đổi nhỏ để biết nguyên nhân của kết quả.
10. **Giữ ownership/lifetime rõ.** Đặc biệt khi reuse buffer hoặc dùng pool/arena.
11. **Đo lại trên artifact thật.** Cùng workload và điều kiện môi trường.
12. **Kiểm tra trade-off.** Correctness, memory, tail latency, CPU và maintainability.
13. **Triển khai có kiểm soát.** Theo dõi production metrics và giữ rollback.

## 23. Checklist trước khi tối ưu

- Bottleneck đã được xác nhận bằng profiling?
- Working set và access pattern đã được mô tả?
- Dữ liệu nóng có nằm gần nhau về không gian/thời gian?
- Có pointer chasing hoặc indirection không cần thiết?
- Layout phù hợp với thao tác đọc/ghi phổ biến?
- Cache line, TLB và page cache có bị nhầm lẫn?
- Cache capacity tính theo bytes và overhead?
- Cache key có đủ tenant/version/context?
- Invalidation và eviction có bảo đảm correctness?
- Allocation rate và retained memory được đo riêng?
- Native memory và stack có được tính vào footprint?
- Object lifetime và ownership có rõ?
- Pool/arena/buffer reuse có reset và cleanup an toàn?
- Có nguy cơ false sharing hoặc NUMA remote access?
- Benchmark có cold/warm state và concurrency đại diện?
- Có đo tail latency, throughput và memory cùng lúc?
- Kết quả được kiểm tra correctness?

## 24. Câu hỏi tự kiểm tra

**Câu 1.** Spatial locality là gì?

**Trả lời:** Là xu hướng chương trình truy cập các địa chỉ gần nhau về không gian, giúp tận dụng cache line và prefetching.

**Câu 2.** Temporal locality là gì?

**Trả lời:** Là xu hướng dữ liệu vừa được truy cập sẽ được dùng lại trong tương lai gần, tạo cơ hội cache hit.

**Câu 3.** Cache line là gì?

**Trả lời:** Là khối byte mà CPU cache thường truyền và quản lý như một đơn vị, thay vì chỉ tải một field riêng lẻ.

**Câu 4.** TLB khác CPU data cache thế nào?

**Trả lời:** TLB cache kết quả dịch virtual address sang physical address; data cache giữ nội dung dữ liệu/instruction.

**Câu 5.** Vì sao pointer chasing có thể chậm?

**Trả lời:** Địa chỉ tiếp theo phụ thuộc vào pointer vừa đọc, khiến truy cập tuần tự khó che giấu latency và có thể chạm nhiều cache line/page.

**Câu 6.** Khi nào SoA có thể phù hợp hơn AoS?

**Trả lời:** Khi workload thường quét một vài field trên nhiều record hoặc cần xử lý vector trên các giá trị cùng loại.

**Câu 7.** False sharing có phải data race không?

**Trả lời:** Không nhất thiết. False sharing có thể xảy ra giữa các biến độc lập được cập nhật đúng nhưng cùng cache line, gây traffic coherence.

**Câu 8.** NUMA ảnh hưởng locality thế nào?

**Trả lời:** Memory ở node khác có thể có latency/bandwidth khác; thread placement và data placement cần được xem cùng nhau.

**Câu 9.** CPU cache khác OS page cache thế nào?

**Trả lời:** CPU cache giữ cache line phần cứng; page cache giữ nội dung file ở RAM do OS quản lý để giảm storage I/O.

**Câu 10.** Allocation rate khác retained memory thế nào?

**Trả lời:** Allocation rate đo lượng cấp phát theo thời gian; retained memory đo lượng dữ liệu còn được giữ sống hoặc giữ lại.

**Câu 11.** Vì sao pooling không luôn cải thiện hiệu năng?

**Trả lời:** Pool có thể tăng contention, giữ memory lâu, làm locality xấu và yêu cầu reset state trước khi reuse.

**Câu 12.** Arena phù hợp với loại lifetime nào?

**Trả lời:** Nhiều object có lifetime gần nhau và có thể thu hồi cùng lúc khi một phase/job kết thúc.

**Câu 13.** Cache hit rate cao có bảo đảm hệ thống nhanh không?

**Trả lời:** Không. Cache lookup, serialization, network, memory footprint và invalidation vẫn có chi phí; hit rate cũng không bảo đảm dữ liệu đúng.

**Câu 14.** Vì sao cần đo cả heap và RSS/native memory?

**Trả lời:** Process còn có stack, native allocation, code cache, mapping và buffer ngoài managed heap.

**Câu 15.** Vì sao không nên chỉ benchmark một lần?

**Trả lời:** CPU frequency, cache state, background workload và runtime warm-up tạo nhiễu; cần lặp lại và so sánh phân phối.

**Câu 16.** Làm sao biết một tối ưu locality có hiệu quả?

**Trả lời:** Đo trên workload đại diện trước/sau, gồm duration, throughput, memory, allocation và cache/TLB counters nếu có; đồng thời xác minh correctness.

## 25. Tóm lược tư duy

Data locality quyết định dữ liệu được truy cập gần nhau về vị trí hoặc được dùng lại gần nhau về thời gian đến mức nào. CPU cache, TLB, OS page cache, runtime cache và application cache là những tầng khác nhau, có đơn vị dữ liệu và cơ chế quản lý riêng. Working set, pointer chasing, data layout, cache line, false sharing và NUMA đều ảnh hưởng cách dữ liệu di chuyển qua memory hierarchy.

Allocation cũng tác động đến locality và chi phí vận hành. Allocation rate cao có thể tạo allocator overhead hoặc GC pressure; retained memory cao có thể làm working set vượt capacity; fragmentation và object lifetime ảnh hưởng khả năng tái sử dụng. Pool, arena, slab và buffer reuse chỉ có lợi khi ownership, lifetime, reset và capacity được kiểm soát.

Cache cần key đúng, capacity hữu hạn, eviction/invalidation phù hợp và đo cả hit/miss lẫn chi phí tổng thể. Tối ưu đáng tin cậy bắt đầu từ workload và profiling, sau đó thay đổi layout, access pattern hoặc allocation theo giả thuyết rõ ràng, đo lại trên môi trường tương đương và kiểm tra correctness. Đây là nền tảng để hiểu ảnh hưởng của tính cục bộ dữ liệu, cache và cấp phát trong runtime của chương trình và phần mềm nói chung.
