# Quan sát cache miss, nhánh và băng thông khi công cụ hỗ trợ

Trong chương **Chẩn đoán** của module **DATA_ORIENTED_PROGRAMMING**, việc cải thiện cách biểu diễn dữ liệu không nên dừng ở suy luận “mảng liên tục sẽ nhanh hơn object” hoặc “bỏ `if` sẽ tránh branch miss”. Data-Oriented Programming (DOP) hướng tới hợp đồng dữ liệu rõ ràng, tách xử lý khỏi mô hình lưu trữ và giảm trạng thái biến đổi khó kiểm soát. Data-Oriented Design (DOD) bổ sung góc nhìn về **bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD**. Nhưng để biết điều gì thật sự đang giới hạn hiệu năng, cần **đo** những hiện tượng đó trong workload đích.

Một kernel quét một triệu thực thể có thể chậm vì đọc nhiều vùng nhớ phân tán, vì dự đoán nhánh kém, vì contention giữa các worker hoặc đơn giản vì tổng số phép tính quá nhiều. Khi thay AoS bằng SoA, thời gian có thể giảm dù số cache miss báo cáo không giảm; khi đổi nhánh `if` thành phép nhân mask, số branch miss có thể giảm nhưng lượng byte đọc lại tăng. Không có một counter đơn lẻ nào xác định nguyên nhân.

Bài này trình bày cách **quan sát cache miss, hành vi nhánh và băng thông bộ nhớ khi phần cứng, hệ điều hành, quyền truy cập và công cụ cho phép**. Trên những máy không có hardware performance counters (PMU) hoặc không thể truy cập chúng, ta vẫn có thể kiểm chứng giả thuyết bằng thời gian chạy, working-set sweep, thử nghiệm đối chứng và profiler phần mềm — nhưng phải **ghi rõ giới hạn suy luận**, không gọi số ước lượng là counter phần cứng đo được.

**Mục tiêu:** hiểu những counter thể hiện điều gì và không thể hiện điều gì; thiết kế workload và baseline có thể so sánh; sử dụng `perf` trên Linux một cách thận trọng; hiểu lựa chọn công cụ trên JVM/Windows/macOS; viết thí nghiệm Java 17 về AoS–SoA và mask có nhánh/ít nhánh; phân tích cache miss, IPC, branch-miss rate, MPKI và bandwidth; phân biệt bottleneck tính toán với bottleneck di chuyển dữ liệu; và tránh kết luận sai từ microbenchmark.

## 1. Ba nhóm câu hỏi chẩn đoán

| Nhóm | Câu hỏi thực tế | Dấu hiệu có thể kiểm tra | Điều không được suy ra ngay |
|---|---|---|---|
| **Cache và truy cập bộ nhớ** | CPU có phải chờ dữ liệu không? | Cache hit/miss theo cấp, stalls, latency, working set | “Miss cao” chắc chắn là nguyên nhân thời gian chậm |
| **Nhánh và điều khiển luồng** | CPU có dự đoán sai đường thực thi nhiều không? | Branch instructions, branch-misses, phân bố mask | Có `if` nghĩa là có nhiều misprediction |
| **Băng thông** | Có đang chạm trần khả năng di chuyển byte không? | Memory-controller read/write traffic, benchmark stream, throughput | Logical bytes/s bằng lưu lượng thực DRAM |

Các hiện tượng tương tác:

```text
           Thuật toán + dữ liệu + cách bố trí
                         |
            +------------+------------+
            |            |            |
         Số lệnh     Đường nhánh    Địa chỉ truy cập
            |            |            |
            v            v            v
       Pipeline CPU  Branch predictor  Cache/TLB
            |            |            |
            +------------+------------+
                         |
                   Load/store, DRAM
                         |
                         v
               Thời gian và throughput
```

Do đó nên **đo hiệu năng đầu-cuối trước**, rồi dùng counter để chẩn đoán giả thuyết. Không bắt đầu từ “tôi muốn giảm LLC misses” khi chưa biết giảm counter đó có giúp mục tiêu nghiệp vụ hay không.

## 2. CPU nhìn dữ liệu qua nhiều tầng

Một CPU hiện đại thường có các tầng bộ nhớ với độ trễ, dung lượng và phạm vi chia sẻ khác nhau:

```mermaid
flowchart TD
    C["Core đang thực thi lệnh"] --> L1["L1 instruction/data cache"]
    L1 --> L2["L2 cache"]
    L2 --> L3["Last-level cache (LLC) nếu kiến trúc có"]
    L3 --> M["Memory controller và DRAM"]
    C --> T["TLB: dịch địa chỉ ảo sang vật lý"]
    T --> W["Page walk nếu translation miss"]
```

- **L1/L2/LLC** chứa dữ liệu hoặc lệnh có thể được dùng lại. Tên gọi, tính bao hàm, dung lượng, số tầng và cách chia sẻ thay đổi theo CPU.
- **Cache line** là đơn vị truyền/đánh dấu thường gặp; nhiều CPU phổ biến dùng 64 byte, nhưng **không được hardcode 64 byte như quy luật phổ quát** khi tính traffic.
- **Prefetch** có thể đưa cache line về trước khi một load cần nó. Một cache miss đếm được không tương đương thời gian chờ DRAM của cả một core.
- **Out-of-order execution và memory-level parallelism** có thể chồng lấp nhiều miss; 100 miss không có nghĩa thời gian chờ bằng 100 lần latency DRAM cộng tuyến tính.
- **TLB miss** là vấn đề dịch địa chỉ, khác data-cache miss nhưng cũng có thể làm memory access chậm.
- Cache của các core có thể chia sẻ một tầng và chịu tác động từ thread khác, kể cả khi các thread không trực tiếp sửa cùng biến.

Trong DOP/DOD, cách lưu mảng liên tục, tách field “hot/cold” hay xử lý chunk liên tiếp có thể tác động mẫu truy cập. Nhưng thứ tự ưu tiên tối ưu vẫn phải xuất phát từ **các trường dữ liệu thật sự được đọc/ghi** và số đo runtime.

## 3. Cache miss không phải một loại sự kiện duy nhất

Một thao tác đọc có thể:

1. Hit L1: dữ liệu đang ở tầng gần core.
2. Miss L1 nhưng hit L2: không cần đến LLC/DRAM.
3. Miss L2 nhưng hit LLC: dữ liệu vẫn ở cache chia sẻ.
4. Miss LLC: có thể phải lấy từ DRAM hoặc vùng khác trong hệ thống cache coherence/NUMA; không nhất thiết mọi miss đều sinh một truy cập DRAM độc lập.

Ngoài đường load còn có write-allocate, read-for-ownership, stores, prefetch, eviction, writeback và coherence traffic. Các hardware events khác nhau có thể đếm:

- **yêu cầu** tới một cấp cache;
- **lần không được phục vụ** ở cấp đó;
- load đã retire;
- refill hay replacement;
- demand loads khác prefetch;
- lượt truy cập của riêng core, toàn socket hay một uncore controller.

Vì vậy, counter `cache-misses` tổng quát do công cụ ánh xạ sang sự kiện phần cứng **không mặc định là “số lần truy cập RAM”**, và `cache-references` không chắc là “mọi load/store mà chương trình thực hiện”.

### Ghi đủ tên sự kiện

Khi đưa số liệu vào báo cáo, hãy ghi:

```text
Không đủ:
  cache miss rate = 8%

Tốt hơn:
  CPU/kiến trúc: <loại CPU và PMU>
  Event: <đúng tên event từ công cụ>
  Scope: task/process/core/socket
  Unit: events
  Normalization: events / million retired instructions
  Measurement: event available? multiplexed? sampling?
  Workload: <dataset và số lượt>
```

Một tỷ lệ chỉ có ý nghĩa khi **tử số và mẫu số thực sự tương thích** về cấp cache, loại truy cập, phạm vi, cách multiplex và thời gian đo.

## 4. Trình tự từ số đo thời gian tới PMU

Một quy trình chẩn đoán thực dụng:

1. **Xác minh kết quả đúng** của baseline và candidate trên cùng input.
2. **Đo end-to-end:** throughput, p50/p95/p99, số lỗi và peak memory theo workload.
3. **Profile CPU/time:** xác định hàm nào thật sự chiếm thời gian, có chờ I/O/lock/GC không.
4. **Viết giả thuyết phần cứng:** ví dụ pointer chasing gây LLC misses; mask ngẫu nhiên gây branch mispredictions; quét nhiều byte khiến DRAM bandwidth chạm trần.
5. **Kiểm tra công cụ có hỗ trợ event hay không** và phạm vi đo có phù hợp không.
6. **Đo tập counter nhỏ với điều kiện kiểm soát**, chạy nhiều lần.
7. **Đổi một biến trọng tâm**, so latency/throughput **cùng với** counter chuẩn hóa.
8. **Chạy lại end-to-end**, không chốt tối ưu chỉ vì một counter đã giảm.

```mermaid
flowchart TD
    A["Correctness + end-to-end baseline"] --> B["Profile vị trí chậm"]
    B --> C{"Có PMU events phù hợp?"}
    C -->|"Có"| D["Đo event cùng thời gian + units"]
    C -->|"Không"| E["Working-set/branch-pattern sweep"]
    D --> F["Đối chứng một giả thuyết"]
    E --> F
    F --> G["Kiểm tra output và đo lại end-to-end"]
    G --> H{"Lợi ích bền vững?"}
    H -->|"Không"| B
    H -->|"Có"| I["Ghi kết quả và regression"]
```

“Khi công cụ hỗ trợ” là điều kiện quan trọng: nếu hệ thống bị khóa PMU, chạy trong VM không expose counters hoặc hardware không cung cấp event mong muốn, **không được bịa số cache misses**. Chọn bằng chứng thay thế yếu hơn, ghi rõ đó là **suy luận gián tiếp**.

## 5. Các chỉ số từ counter: IPC, miss rate và MPKI

Một số công thức thường dùng, **chỉ khi event cùng phạm vi và tương thích**:

\[
\mathrm{IPC}
=\frac{\mathrm{retired\ instructions}}{\mathrm{CPU\ cycles}}.
\]

\[
\mathrm{BranchMissRate}
=\frac{\mathrm{branch\ misses}}{\mathrm{branch\ instructions}}.
\]

\[
\mathrm{MPKI}_{X}
=1000\cdot\frac{\mathrm{misses}_{X}}
{\mathrm{retired\ instructions}}.
\]

`X` ở đây phải được ghi rõ, chẳng hạn L1D load misses hay LLC demand load misses. **MPKI** nghĩa là *misses per thousand retired instructions*, hữu ích để so giữa các workload có số lệnh khác nhau; nhưng nó vẫn không thay thế thời gian chạy.

### Ví dụ số học minh họa, không phải đo trên máy thật

Một tác vụ có:

- 2 tỷ retired instructions;
- 1 tỷ CPU cycles;
- 40 triệu branch instructions;
- 2 triệu branch mispredictions;
- 8 triệu LLC load misses.

Khi đó:

\[
\mathrm{IPC}=\frac{2}{1}=2,
\quad
\mathrm{BranchMissRate}=\frac{2}{40}=5\%,
\]

\[
\mathrm{LLC\ MPKI}=1000\frac{8\,000\,000}{2\,000\,000\,000}=4.
\]

**Diễn giải thận trọng:** IPC=2 không chứng minh code đã “tối ưu” hoặc không bị memory-bound; IPC phụ thuộc kiến trúc, lệnh được thực thi, clock, vectorization, front-end, stalls và số core đo. Branch miss 5% chưa chắc là nút thắt: một số miss đắt hơn số khác, còn số nhánh tuyệt đối có thể thay đổi lớn giữa các thuật toán.

## 6. Vì sao tỷ lệ miss có thể giảm nhưng chương trình chậm hơn?

Xét hai phiên bản giả định:

| Chỉ số | A | B |
|---|---:|---:|
| Tổng retired instructions | 1,0 tỷ | 2,5 tỷ |
| LLC load misses | 10 triệu | 8 triệu |
| LLC MPKI | 10 | 3,2 |
| Wall time | 200 ms | 260 ms |

B giảm LLC misses và MPKI, nhưng có thể chạy nhiều lệnh hơn, tăng tính toán, contention hoặc các loại truy cập khác. **Tổng thời gian mới là kết quả cuối cùng**; counter là dấu hiệu giúp giải thích.

Ngược lại, một thuật toán vector hóa có thể tăng số byte đọc hoặc cache-line transactions trong khi giảm mạnh tổng số lệnh và thời gian. Vì thế:

- So **absolute event counts** và **event per work unit** bên cạnh tỷ lệ.
- Khi đổi loại thuật toán, so `misses/record`, `instructions/record` và `time/record`.
- Đảm bảo input/output cùng nghĩa, nếu không event count giảm chỉ vì code bỏ công việc.
- Tách phép đo cold start, warm steady-state và end-to-end để khỏi giải thích nhầm.
- Đừng so một process chạy 10 lần input với process chạy 100 lần input bằng raw event count.

## 7. Nhánh: dự đoán đúng đôi khi gần như miễn phí, sai đôi khi rất đắt

Các bộ dự đoán nhánh hiện đại cố đoán kết quả điều kiện trước khi biết chắc. Nếu đoán đúng, pipeline có thể thực thi hiệu quả; đoán sai có thể phải hủy công việc đầu cơ và nạp lại đường thực thi đúng. Chi phí phụ thuộc kiến trúc, độ sâu pipeline, nội dung hai nhánh và việc có thể che latency hay không.

So hai mask:

```text
Gần như luôn active:
  1 1 1 1 1 1 1 1 1 1 1 1 ...

Xen kẽ đều:
  1 0 1 0 1 0 1 0 1 0 1 0 ...

Ngẫu nhiên theo seed:
  1 0 0 1 1 0 1 0 0 0 1 1 ...
```

Một nhánh với xác suất true 50% **không bắt buộc** có miss rate cao nếu kết quả có quy luật dễ học; một pattern 50% ngẫu nhiên thường khó dự đoán hơn. Vì vậy chỉ báo **mật độ active** không đủ; cần mô tả **phân bố và tương quan theo thứ tự**.

### Branchy và masked không giống nhau về chi phí

Một cách viết có nhánh:

```java
if (active[i] == 1) {
    sum += values[i];
}
```

Một cách viết giảm nhánh điều kiện trong mã nguồn:

```java
sum += (long) values[i] * active[i];
```

Trong ví dụ này, `active[i]` chỉ chứa 0 hoặc 1 và `values[i]` là số nguyên trong miền giới hạn; kết quả toán học có thể tương đương. Nhưng:

- Phiên bản masked **luôn đọc `values[i]`** kể cả khi inactive, có thể tăng memory traffic.
- Nó thêm phép nhân/chuyển kiểu.
- Nó có thể vector hóa tốt hơn, nhưng **không đảm bảo** compiler sinh branchless machine code.
- Nếu giá trị inactive là NaN, sentinel hoặc dữ liệu chưa khởi tạo ở kiểu khác, việc đọc nó có thể vi phạm hợp đồng.
- Với float, phép nhân zero, NaN, infinity và `-0` có semantics khác điều kiện bỏ qua; phải kiểm tra riêng.

**Đừng xóa nhánh chỉ vì nghĩ “nhánh là chậm”.** Đo với mask dễ đoán, khó đoán, sparse/dense và cùng semantic contract.

## 8. Đọc branch-misses không tách rời code thực thi

Counter nhánh có thể gồm nhiều loại nhánh tùy PMU: conditional/unconditional, direct/indirect, taken/not taken, retired/speculative. Tên event tổng quát `branches` và `branch-misses` do công cụ ánh xạ có thể không đúng loại “conditional branch misprediction” mà bạn đang nghiên cứu.

Trên JVM:

- JIT có thể thay `if` bằng conditional move, predication hoặc phép biến đổi khác.
- Inlining và vectorization có thể đổi số lệnh nhánh.
- Warm-up, GC, runtime safepoint và tiered compilation có thể ảnh hưởng counter của cả process.
- Khi code được đo trong một VM/container, event có thể không được expose hoặc có virtualization overhead.

**Nếu muốn quy trách nhiệm cho một đoạn code**, cần kết hợp event counts với profile/sampling có call stack và, khi khả thi, xem **assembly/machine code** do compiler thực sự tạo ra. Một câu lệnh `if` trong Java/TypeScript **không tương ứng một-một** với một branch instruction trong CPU.

## 9. Băng thông: logical bytes/s khác DRAM bytes/s

Thuật ngữ **băng thông bộ nhớ** có thể chỉ nhiều loại:

1. **Logical payload throughput:** số byte có nghĩa mà thuật toán xử lý mỗi giây.
2. **Cache-level traffic:** bytes/cache lines trao đổi giữa các tầng cache.
3. **DRAM read/write bandwidth:** lưu lượng thực qua memory controller vào/ra DRAM.
4. **Inter-socket/NUMA traffic:** dữ liệu đi qua liên kết giữa socket/nút NUMA.
5. **Network/storage throughput:** bytes trên đường I/O, không phải DRAM bandwidth.

Ví dụ kernel quét tuần tự hai mảng 8-byte mỗi phần tử, với `N` phần tử và thời gian `t`:

\[
B_{\mathrm{logical-read}}
=16N\;\text{bytes},
\qquad
BW_{\mathrm{effective}}
=\frac{16N}{t}.
\]

Đây là một **ước lượng lưu lượng logic** giả định mỗi phần tử được đọc một lần. CPU có thể đọc thêm metadata, đọc lại cache lines, prefetch, write-allocate hoặc giữ dữ liệu trong cache. `BW_effective` có thể **lớn hơn bandwidth DRAM thật** nếu dữ liệu đã nằm trong cache.

Để đo **DRAM bandwidth thực**, cần counter của memory controller/uncore hoặc công cụ đã xác định rõ nguồn số liệu. Event và cách quy đổi phụ thuộc CPU, socket, channel, thời gian và loại truy cập; không thể mặc định lấy `cache-misses × 64 bytes / second` là DRAM bandwidth.

### Câu hỏi cần gắn với con số bandwidth

| Câu hỏi | Phải xác định |
|---|---|
| Đang đo bytes nào? | Payload, L1/L2/LLC traffic hay DRAM? |
| Phạm vi? | Core, process, socket, toàn máy? |
| Chiều? | Read, write hay cả hai? |
| Thời gian? | Wall-clock hay thời gian counter được bật? |
| Quy đổi? | Events × bytes/event theo đặc tả PMU nào? |
| Hỗ trợ? | Tool/CPU có uncore event không, có root/admin rights không? |

**Bandwidth cao cũng không luôn là điều xấu**: nếu mục tiêu quét nhiều dữ liệu và thời gian nhỏ, tận dụng tốt băng thông là một đặc tính tích cực. Mục tiêu là hiểu pipeline có bị giới hạn bởi byte di chuyển hay không, chứ không tối thiểu mọi con số.

## 10. Tư duy Roofline và arithmetic intensity

Một mô hình định hướng thường gặp là **Roofline**:

\[
\mathrm{Performance}
\le\min\left(
\mathrm{PeakCompute},
\mathrm{PeakBandwidth}\times
\mathrm{ArithmeticIntensity}
\right).
\]

Trong đó:

- **Performance:** throughput phép toán của kernel theo đơn vị đã xác định (ví dụ FLOP/s).
- **PeakCompute:** giới hạn tính toán ứng với phần cứng và loại phép toán được dùng.
- **PeakBandwidth:** bandwidth đo/ước lượng ở **cấp bộ nhớ cụ thể**.
- **ArithmeticIntensity:** số phép toán hữu ích trên mỗi byte **di chuyển ở cùng cấp bộ nhớ**.

Ví dụ một kernel đọc 16 byte, tính hai phép cộng/nhân trên mỗi phần tử, có arithmetic intensity mô hình khoảng `2/16 = 0,125 op/byte`; nhưng phép tính phải đếm đúng operation và bytes cho **cấp cần phân tích**.

Nếu working set nằm ở L1, dùng peak DRAM bandwidth để suy bottleneck sẽ sai phạm vi. Nếu kernel có nhiều nhánh, pointer chasing hoặc phụ thuộc lệnh, Roofline cơ bản có thể không mô tả hết giới hạn thực. **Nó là mô hình để đặt giả thuyết**, không phải công thức đảm bảo thời gian chạy.

Trong DOD, tách các trường không cần dùng, hoán đổi AoS/SoA hoặc batch nhiều phần tử có thể làm giảm bytes hữu ích phải di chuyển. Nhưng nếu code thay layout đồng thời tăng số phép tính/chuyển đổi, phải đo lại cả hai phía.

## 11. Thiết kế thí nghiệm phải cô lập được biến

Hãy xác định các trục độc lập:

| Trục | Giá trị nên thử | Vì sao |
|---|---|---|
| Layout | AoS, SoA | Thử locality và chi phí object/reference |
| Quy tắc quét | Branchy, masked | Thử điều khiển luồng và lượng load |
| Mật độ active | 0%, 1%, 25%, 50%, 99%, 100% | Phân biệt ít/đa phần tử được xử lý |
| Pattern | All, alternating, clustered, random seeded | Phân biệt branch predictability |
| Working set | Dưới/giáp/vượt L1/L2/LLC | Tìm thay đổi khi không còn cache resident |
| Phần tử | N=0,1, vài nghìn, hàng triệu | Correctness ở biên và scaling |
| Reuse | Quét lại cùng buffer, đổi batch | Hot-cache vs streaming |
| Thread count | 1,2,4,... khi cần | Memory bandwidth/contended resources |
| Runtime | JDK/JVM flags/JIT/GC | Mã máy và memory profile thay đổi |

**Không thay AoS→SoA đồng thời đổi random mask thành all-active rồi quy thay đổi branch-misses cho layout.** Phải giữ cùng dữ liệu có nghĩa hoặc xây một ma trận có chủ đích để quan sát tương tác giữa các yếu tố.

### Thiết kế hai pha

**Pha A — correctness và microbenchmark:** đơn luồng, một process, input cố định, đo thời gian và vài event chính. **Pha B — workload hệ thống:** nhiều worker, queuing, data conversion, allocation, GC và end-to-end latency. Kết quả Pha A giải thích cơ chế; Pha B quyết định liệu tối ưu có đáng triển khai hay không.

## 12. Ví dụ Java 17: dữ liệu và kết quả đồng nhất giữa AoS/SoA

Để không phụ thuộc thư viện benchmark khi học cơ chế, ta dùng một chương trình Java 17 độc lập. Mỗi lần chạy chỉ tạo **một layout** (AoS hoặc SoA), giúp so memory footprint không bị ảnh hưởng bởi việc cùng lúc giữ cả hai representation. Program còn có một đường masked để thử tính dự đoán nhánh.

### Hợp đồng thí nghiệm

- Mỗi bản ghi có `id`, `value`, hai trường phụ và cờ `active`.
- `value` là số nguyên không âm, nhỏ, không overflow trong cấu hình test.
- Chỉ bản ghi active đóng góp vào tổng; output là tổng kiểu `long`.
- Các trường phụ tồn tại ở cả hai layout nhưng kernel **không đọc**.
- ID là logical ID; thứ tự input và active pattern giống nhau giữa các chế độ.
- `mode=aos` quét object; `mode=soa` quét hai cột có nhánh; `mode=masked` quét hai cột và nhân 0/1.
- Số đo thời gian là **tham khảo trong process**, không tự thay thế JMH hoặc load test độc lập.

```java
import java.util.Locale;

public final class LocalityProbe {
    private static volatile long sink;

    static final class Reading {
        final int id;
        final int value;
        final int auxA;
        final int auxB;
        final boolean active;

        Reading(int id, int value, boolean active) {
            this.id = id;
            this.value = value;
            this.auxA = id ^ 0x1234;
            this.auxB = value * 3;
            this.active = active;
        }
    }

    static final class Data {
        Reading[] rows;
        int[] ids;
        int[] values;
        int[] auxA;
        int[] auxB;
        byte[] active;
        long expectedSum;
    }

    static int mixed(int x) {
        x ^= x >>> 16;
        x *= 0x7feb352d;
        x ^= x >>> 15;
        x *= 0x846ca68b;
        x ^= x >>> 16;
        return x;
    }

    static boolean activeAt(int i, String pattern) {
        return switch (pattern) {
            case "all" -> true;
            case "none" -> false;
            case "alternating" -> (i & 1) == 0;
            case "clustered" -> (i % 128) < 64;
            case "random" -> (mixed(i + 12345) & 1) == 1;
            default -> throw new IllegalArgumentException("pattern");
        };
    }

    static Data build(int n, String mode, String pattern) {
        Data d = new Data();
        boolean aos = mode.equals("aos");
        if (aos) {
            d.rows = new Reading[n];
        } else {
            d.ids = new int[n];
            d.values = new int[n];
            d.auxA = new int[n];
            d.auxB = new int[n];
            d.active = new byte[n];
        }

        for (int i = 0; i < n; i++) {
            int value = (i % 101) + 1;
            boolean active = activeAt(i, pattern);
            if (active) d.expectedSum += value;

            if (aos) {
                d.rows[i] = new Reading(i, value, active);
            } else {
                d.ids[i] = i;
                d.values[i] = value;
                d.auxA[i] = i ^ 0x1234;
                d.auxB[i] = value * 3;
                d.active[i] = (byte) (active ? 1 : 0);
            }
        }
        return d;
    }

    static long scanAoS(Data d) {
        long sum = 0L;
        for (Reading r : d.rows) {
            if (r.active) sum += r.value;
        }
        return sum;
    }

    static long scanSoA(Data d) {
        long sum = 0L;
        for (int i = 0; i < d.values.length; i++) {
            if (d.active[i] == 1) sum += d.values[i];
        }
        return sum;
    }

    static long scanMasked(Data d) {
        long sum = 0L;
        for (int i = 0; i < d.values.length; i++) {
            sum += (long) d.values[i] * d.active[i];
        }
        return sum;
    }

    public static void main(String[] args) {
        if (args.length != 4) {
            throw new IllegalArgumentException(
                "Usage: <aos|soa|masked> <N> <rounds> " +
                "<all|none|alternating|clustered|random>"
            );
        }
        String mode = args[0];
        int n = Integer.parseInt(args[1]);
        int rounds = Integer.parseInt(args[2]);
        String pattern = args[3];
        if (!(mode.equals("aos") || mode.equals("soa") ||
              mode.equals("masked")) ||
            n < 0 || n > 2_000_000 ||
            rounds <= 0 || rounds > 100_000) {
            throw new IllegalArgumentException("Out of range");
        }

        Data d = build(n, mode, pattern);
        java.util.function.LongSupplier scan = switch (mode) {
            case "aos" -> () -> scanAoS(d);
            case "soa" -> () -> scanSoA(d);
            default -> () -> scanMasked(d);
        };

        long first = scan.getAsLong();
        if (first != d.expectedSum) {
            throw new AssertionError("Incorrect result");
        }

        for (int i = 0; i < 50; i++) sink = scan.getAsLong();

        long start = System.nanoTime();
        long answer = 0L;
        for (int i = 0; i < rounds; i++) {
            answer += scan.getAsLong();
        }
        long elapsedNs = System.nanoTime() - start;
        sink = answer; // Kết quả được quan sát qua volatile.

        if (answer != first * (long) rounds) {
            throw new AssertionError("Incorrect repeated result");
        }
        double nsPerScan = (double) elapsedNs / rounds;
        double elementsPerSecond = elapsedNs == 0
            ? Double.NaN
            : (double) n * rounds * 1e9 / elapsedNs;

        System.out.printf(Locale.ROOT,
            "mode=%s pattern=%s n=%d rounds=%d sum=%d " +
            "ns/scan=%.1f elements/s=%.0f%n",
            mode, pattern, n, rounds, first,
            nsPerScan, elementsPerSecond);
    }
}
```

### Vì sao code minh họa chỉ dùng số nguyên?

Số nguyên nhỏ giúp phép tính `scanSoA` và `scanMasked` có kết quả **chính xác và giống nhau** mà không bị các vấn đề `NaN`, `-0`, infinity hoặc thứ tự cộng float. Với dữ liệu thực, việc biến một phép lọc thành phép nhân mask có thể **thay đổi ngữ nghĩa**; phải kiểm tra contract trước khi dùng benchmark branchless. Tổng `long` còn có miền hữu hạn; ví dụ giới hạn N và rounds để tránh overflow của `answer` trong cấu hình đã thiết kế.

### Một giới hạn không được giấu

JIT có thể tạo machine code rất khác với mã Java nguồn, và chương trình vẫn có chi phí khởi động JVM, allocation/GC khi xây dữ liệu, warm-up và báo cáo kết quả. **Các hardware events thu cho toàn process không đồng nhất với hardware events của riêng vòng scan**. Để định vị chính xác, dùng công cụ profile/sampling, JMH/perf integration hoặc cách đo theo khoảng sau warm-up khi môi trường hỗ trợ.

## 13. Kiểm tra đúng trước: N=0, singleton và nhiều pattern

Biên dịch trên JDK 17 trở lên (ví dụ dùng thư mục làm việc chứa tệp `LocalityProbe.java`):

```bash
javac LocalityProbe.java

java LocalityProbe aos 0 100 random
java LocalityProbe soa 0 100 random
java LocalityProbe masked 0 100 random

java LocalityProbe aos 1 100 all
java LocalityProbe soa 1 100 all
java LocalityProbe masked 1 100 all

java LocalityProbe aos 1 100 none
java LocalityProbe soa 1 100 none
java LocalityProbe masked 1 100 none
```

Thử thêm `n=31,32,33`, các pattern `alternating`, `clustered`, `random` và cả `none/all`. Vì `build` tính expected sum từ cùng dữ liệu, chương trình bắt một số lỗi thuật toán, nhưng đó **chưa phải oracle độc lập hoàn toàn** cho phép sinh mask. Bộ test mạnh hơn cần golden cases xác định thủ công hoặc implementation khác.

Ví dụ expected sum ở trường hợp N=1:

- `all`: phần tử duy nhất `value=1`, tổng bằng 1.
- `none`: tổng bằng 0.
- `alternating`: index 0 active, tổng bằng 1.

**Đơn vị đúng quan trọng:** output `elements/s` ở chương trình là số slot được **duyệt** mỗi giây, không phải số active records/giây hay request/s. Nếu muốn báo số bản ghi active thực sự xử lý, cần thêm active count và mô tả rõ denominator.

## 14. Chạy benchmark ban đầu mà không có hardware counters

Ví dụ dùng cùng dung lượng, cùng thời gian warm-up và một biến thay đổi:

```bash
java -Xms512m -Xmx512m LocalityProbe aos    200000 300 random
java -Xms512m -Xmx512m LocalityProbe soa    200000 300 random
java -Xms512m -Xmx512m LocalityProbe masked 200000 300 random

java -Xms512m -Xmx512m LocalityProbe soa    200000 300 all
java -Xms512m -Xmx512m LocalityProbe soa    200000 300 clustered
java -Xms512m -Xmx512m LocalityProbe soa    200000 300 random
```

**Đây là các lệnh ví dụ, không phải kết quả đã chạy.** Hãy lặp lại từng phương án trên nhiều process/fork, đảo thứ tự A/B và ghi JDK/CPU/OS. `-Xms512m -Xmx512m` chỉ đặt cấu hình heap JVM, **không giới hạn tổng RSS của process**; với N lớn hơn hoặc máy ít RAM phải điều chỉnh theo ngân sách. Giá trị round và N trong ví dụ cũng chỉ có tính minh họa, không phải lựa chọn tối ưu cho mọi máy.

Những câu hỏi từ phép đo này:

1. AoS/SoA có trả **cùng tổng** không?
2. Với working set lớn hơn, throughput từng variant thay đổi thế nào?
3. Với `random`, phiên bản masked có cải thiện so với branchy không?
4. Với `all` hoặc `clustered` dễ dự đoán, lợi ích masked còn không?
5. Khi tăng N, sự khác biệt có ổn định hay chỉ là nhiễu?
6. Nếu ứng dụng ban đầu dùng AoS, thời gian chuyển đổi sang SoA có vượt lợi ích của mỗi lượt scan không?

Để đo **đường ứng dụng thật**, phải cộng parsing, validation, chuyển layout, xử lý và xuất kết quả. Phép đo này chỉ tách một giả thuyết phần cứng.

## 15. Linux perf: kiểm tra sự kiện trước khi dùng

Trên Linux, `perf` có thể dùng CPU PMU để đếm/sampling sự kiện **nếu phần cứng, kernel và chính sách quyền cho phép**. Trước khi chạy:

```bash
perf --version
perf list
perf list | grep -E 'cycles|instructions|branches|cache|LLC'
```

`perf list` cho biết những event mà môi trường đang nhận diện, nhưng **có tên trong danh sách chưa chắc có quyền đo hoặc có chất lượng dữ liệu mong muốn**. Nhiều sự kiện là kiến trúc cụ thể, không xuất hiện trên mọi CPU.

### Bước 1: đo ít event tổng quát

```bash
perf stat -r 5 \
  -e cycles,instructions,branches,branch-misses \
  -- java -Xms512m -Xmx512m \
       LocalityProbe soa 200000 300 random
```

`-r 5` thực hiện nhiều lần (mỗi lần là một process mới), giúp thấy độ biến thiên giữa các run. Tuy nhiên, cả startup/warm-up của JVM và phần tạo input vẫn có mặt trong counter của **toàn process**. Nếu startup đáng kể so với vòng đo, tăng thời gian xử lý ổn định hoặc dùng harness/công cụ hỗ trợ bắt đầu đo **sau warm-up**; không giải thích counter tổng như counter của riêng kernel.

### Bước 2: thêm một số sự kiện cache phổ biến

```bash
perf stat -r 5 \
  -e cycles,instructions,cache-references,cache-misses \
  -- java -Xms512m -Xmx512m \
       LocalityProbe soa 200000 300 random
```

Tập event này có thể không hoạt động trong container/VM. Trên một số CPU, `cache-references` và `cache-misses` là các event PMU tổng quát do kernel ánh xạ; **không biết chính xác chúng đếm cấp cache nào** nếu chưa kiểm tra định nghĩa event trên hệ thống. Khi thiếu hỗ trợ hoặc tool trả `not supported`/`not counted`, ghi **không có số liệu**, không thay bằng số 0.

**Không cần chạy mọi event trong một invocation.** PMU có số physical counters hữu hạn; đo quá nhiều cùng lúc có thể gây multiplexing, scaling hoặc sai số. Chọn nhóm nhỏ theo giả thuyết và so sánh độ ổn định.

## 16. Chuyển output perf thành so sánh có ý nghĩa

Giả sử công cụ xuất:

```text
cycles              <số đo>
instructions        <số đo>
branches            <số đo>
branch-misses       <số đo>
cache-references    <số đo>
cache-misses        <số đo>
elapsed time        <số đo>
```

Tính toán:

- `IPC = instructions / cycles`, cùng phạm vi đo.
- `BranchMissRate = branch-misses / branches`, nếu `branches > 0`.
- `Branch MPKI = 1000 × branch-misses / instructions`.
- `GenericCacheMissRate = cache-misses / cache-references` **chỉ khi event tương thích và mẫu số khác 0**.
- `TimePerRecord = elapsed / số record có nghĩa đã xử lý`.
- `MissesPerRecord = cache-misses / số record có nghĩa đã xử lý`.

### Thí dụ minh họa, không phải log perf thật

| Metric | AoS | SoA |
|---|---:|---:|
| Tổng phần tử được duyệt | 60 triệu | 60 triệu |
| Thời gian ổn định | 240 ms | 150 ms |
| Generic cache misses | 12 triệu | 5 triệu |
| Retired instructions | 1,2 tỷ | 0,9 tỷ |
| Branch misses | 3 triệu | 3 triệu |

SoA có **ít cache misses hơn** và chạy nhanh hơn trong bảng giả định, phù hợp với giả thuyết locality. Nhưng đây **không chứng minh quan hệ nhân quả** nếu phép đo đồng thời thay runtime, số core, JIT hoặc input. Để khẳng định đóng góp của cache, cần kiểm soát biến và kiểm tra sự thay đổi cùng working-set size, memory stalls/traffic và profile.

Một bản báo cáo phải ghi cả **event được hỗ trợ**, số lần chạy, khoảng biến thiên và cách thu thập; không chỉ chụp ảnh một dòng `cache-misses`.

## 17. Đo L1D, LLC và các event có tên riêng

Khi phần cứng hỗ trợ, có thể thu event ở cấp cache cụ thể thay vì dựa vào `cache-misses` tổng quát:

```bash
perf list | grep -E 'L1-dcache|LLC|dTLB'

# Chỉ dùng các tên đã xuất hiện và được hỗ trợ trên máy.
perf stat -e \
  L1-dcache-loads,L1-dcache-load-misses,LLC-loads,LLC-load-misses \
  -- java LocalityProbe soa 200000 300 random
```

**Không phải lệnh bảo đảm chạy trên mọi máy.** Các event `L1-dcache-load-misses`, `LLC-load-misses` hoặc `dTLB-load-misses` có thể không được kernel/PMU expose, chỉ hỗ trợ một tập con, hoặc có định nghĩa không đúng với câu hỏi “demand loads của code đã retire”. Khi có sự kiện chuyên biệt, **đọc hướng dẫn PMU của CPU** để phân biệt refill/replacement/requests, retired/speculative và prefetch.

### Ví dụ phân tích có điều kiện

Giả sử đo chính xác **demand L1D load requests** và **L1D demand load misses** trên một CPU:

\[
\mathrm{L1D\ MissRate}
=\frac{\mathrm{L1D\ demand\ load\ misses}}
{\mathrm{L1D\ demand\ load\ requests}}.
\]

Đây là tỷ lệ trên đường demand load ở L1D. Nó **không phải** tỷ lệ tất cả memory accesses, không trực tiếp là LLC miss rate và không là DRAM miss rate.

Nếu event chỉ đếm `L1D_REPLACEMENT`, nó có thể liên quan replacement policy và nhiều nguyên nhân thay line, không dùng ngay làm tử số cùng mẫu số `L1D load requests`. **Tên gần giống không bảo đảm công thức tương thích.**

### Tại sao không lấy `LLC misses × cacheLineBytes` làm traffic chính xác?

- Một số miss có thể được phục vụ bằng cache khác hoặc qua coherence.
- Store miss và read-for-ownership có thể tạo traffic khác.
- Hardware prefetch gây thêm traffic không nhất thiết được tính như demand miss.
- Dirty eviction/writeback tạo bytes ghi về tầng xa hơn.
- Cache line size và event scope phải được xác định cho kiến trúc.
- Memory controller có thể thấy traffic của nhiều core/process chung socket.

Phép nhân ấy có thể là **ước lượng thô** trong một giả thuyết giới hạn được nêu rõ, **không phải số băng thông DRAM đo trực tiếp**.

## 18. Lấy mẫu vị trí chậm với perf record

`perf stat` cho **tổng số sự kiện trên phạm vi đo**. `perf record` là một đường khác: **lấy mẫu** để biết những vùng code/call stack có tương quan với event hoặc CPU cycles, nếu công cụ có thể ghi mẫu và giải mã stack.

Ví dụ Linux:

```bash
# Profile chu kỳ CPU; cần cấu hình quyền thích hợp.
perf record -g -- \
  java -XX:+PreserveFramePointer \
       LocalityProbe soa 200000 300 random

# Đọc report trong môi trường chạy lệnh.
perf report
```

Trên một số cấu hình Linux/JVM, `-XX:+PreserveFramePointer` hỗ trợ call stack dễ giải mã hơn, nhưng **không bảo đảm** tất cả frame JIT/inlined Java method đều có tên đúng. Để phân tích mã JIT, có thể cần hỗ trợ symbolization/agent/perf map/async-profiler được thiết lập đúng cho JDK hiện tại.

### Sampling có thể bỏ sót chi tiết

- `perf record` lấy mẫu **theo chu kỳ/sự kiện**, không ghi đầy đủ mọi lần miss.
- Với kernel rất ngắn, số mẫu có thể quá ít để quy trách nhiệm.
- Stack unwinding có thể thiếu frame; JIT inlining làm tên source không khớp một-một.
- Sampling rate quá cao tạo overhead và ảnh hưởng hành vi cache/CPU.
- Một hotspot đứng đầu trong sample không nhất thiết là nơi **sửa layout sẽ mang lại lợi ích lớn nhất**.

Nếu event cache-miss được hỗ trợ cho sampling, có thể thử lấy mẫu theo event cụ thể sau khi xác minh `perf list` và quyền sử dụng. **Không lấy sample count làm total event count** hoặc làm phần trăm latency khi thiếu phương pháp quy đổi.

## 19. Băng thông DRAM: cần memory-controller events phù hợp

Counter `cycles`, `instructions`, `cache-misses` có thể đo tại core. Để đo **lưu lượng DRAM thực**, nhiều công cụ phải đọc bộ đếm **uncore / integrated memory controller (IMC)**, có thể chịu quyền và phạm vi khác.

Một quy trình gợi ý trên Linux:

```bash
# Xem công cụ/kiến trúc có expose sự kiện controller không.
perf list | grep -Ei 'uncore|imc|dram|memory'

# Không có lệnh -e "chung cho mọi CPU" ở đây.
# Hãy chọn event read/write thực tế mà PMU của CPU cung cấp,
# tra đúng đơn vị đếm và phạm vi trước khi tính bytes/s.
```

Nếu công cụ báo sự kiện kiểu **CAS read/write** hoặc **byte count**, cách quy đổi phải lấy từ tài liệu CPU/công cụ. Một số event đếm transaction, số khác đếm bytes trực tiếp, số khác tính tổng theo channel. **Không mặc định mọi event tương ứng 64 byte**, cũng không cộng nhiều channel/socket khi chúng chồng phạm vi.

### Công thức khi có counter đáng tin

Giả sử PMU cung cấp số bytes đọc/ghi DRAM **đúng nghĩa** trên một socket:

\[
BW_{\mathrm{DRAM,read}}
=\frac{\mathrm{DRAMReadBytes}}{\Delta t},
\]

\[
BW_{\mathrm{DRAM,total}}
=\frac{\mathrm{DRAMReadBytes}+\mathrm{DRAMWriteBytes}}{\Delta t}.
\]

Tính bằng `byte/s` hoặc chia `10^9` để được **GB/s thập phân**. Nếu chia `2^{30}` thì dùng **GiB/s**; hai đơn vị không cùng trị số.

### Attribution và nhiễu

Các counter memory controller thường thuộc **toàn socket/channels**, nên có thể gồm hoạt động của OS, core khác và process khác. Muốn suy ra traffic của một workload:

1. Chạy ở môi trường cô lập hoặc kiểm soát tải nền.
2. Ghi scope: socket, node NUMA, channel và khoảng đo.
3. Chụp nền/idle với cùng cấu hình, nhưng đừng trừ số nền như thể kết quả luôn chính xác khi workload và hệ thống tương tác.
4. So nhiều run và mức tải.
5. Với nhiều socket, xác định vị trí memory allocation và CPU affinity.

**Một giá trị DRAM GB/s ở mức socket không tự là GB/s của riêng hàm Java đang chạy.** Nếu cần quy trách nhiệm rất chi tiết cho một request, phải có instrumentation/phương pháp attribution bổ sung và công bố sai số.

## 20. So bandwidth quan sát được với giới hạn của máy

Có ít nhất ba mốc cần phân biệt:

- **Thông số lý thuyết** của DRAM theo bus width, channel, transfer rate.
- **Bandwidth bền vững đo bằng benchmark stream** trên cấu hình máy cụ thể.
- **Bandwidth quan sát được của workload** tại thời điểm đo.

Benchmark dạng STREAM thường được dùng để ước lượng **sustained memory bandwidth** của các phép đọc/ghi tuyến tính với dataset đủ lớn; kết quả phụ thuộc số thread, NUMA, compiler, memory placement và kích thước dữ liệu. Nó **không tự là bandwidth cao nhất mà mọi thuật toán có thể dùng**.

### Ví dụ diễn giải

Giả sử một phép đo được xác thực cho thấy memory controller đạt 55 GB/s trong lúc một kernel hoạt động; phép STREAM trên cùng cấu hình cho 60 GB/s. Điều đó **có thể** gợi ý kernel đã gần trần memory bandwidth của cấu hình ấy. Nhưng còn phải kiểm tra:

- Hai số đo có cùng phạm vi socket/channel và đơn vị không?
- Workload có cùng số thread, memory placement và read/write mix không?
- 55 GB/s có bao gồm background traffic không?
- Kernel có đang làm phép tính hoặc branch gây stalls không?
- Thời gian end-to-end còn bị I/O/queue không?

Đây là **ví dụ số học giả định**. Không nên kết luận “memory-bound 92%” chỉ từ phép chia `55/60`; đó là một chỉ dấu cần thử thêm bằng thay đổi bytes/operation hoặc memory access pattern.

### Nếu không đo được DRAM counters

Có thể:

1. Ước lượng **logical bytes accessed** từ schema và thuật toán.
2. Đo `effective payload GB/s` từ bytes logic và thời gian kernel.
3. So scaling với working-set size, thread count và một benchmark stream phù hợp.
4. Báo rõ: **“effective logical throughput”**, không gọi **“measured DRAM bandwidth”**.

Sự khác biệt về tên rất quan trọng để người đọc không nhầm một mô hình với một quan sát phần cứng.

## 21. Khi PMU không hỗ trợ: chẩn đoán bằng thí nghiệm gián tiếp

Không truy cập được PMU không có nghĩa phải dừng mọi chẩn đoán. Có thể xây những phép thử đối chứng:

| Giả thuyết | Phép thử không cần PMU | Dữ liệu có thể thu | Giới hạn |
|---|---|---|---|
| Working set vượt cache | Quét nhiều kích thước N, giữ cùng kernel | Time/element theo N | Kết quả còn chịu GC/JIT/prefetch |
| Pointer chasing gây độ trễ | So traversal theo liên kết và theo mảng | Latency/lookup | Tập dữ liệu và branch khác nhau |
| Mask khó dự đoán | So all/alternating/clustered/random cùng density | Time/record, output | Không đo trực tiếp branch miss |
| Memory bandwidth bão hòa | Tăng số thread, tăng bytes per item | Throughput và saturation curve | Có thể bị scheduler/NUMA/lock giới hạn |
| Sao chép quá nhiều | Bật/tắt bước copy với cùng output | Time/copy, allocation profile | Cache warmth thay đổi |
| Sparse layout quá tốn | So dense+mask với compacted K elements | End-to-end time, memory | Compaction/conversion cũng tốn |

### Working-set sweep

```bash
java -Xms512m -Xmx512m LocalityProbe soa 1024    1000 all
java -Xms512m -Xmx512m LocalityProbe soa 16384   1000 all
java -Xms512m -Xmx512m LocalityProbe soa 131072   500 all
java -Xms512m -Xmx512m LocalityProbe soa 1000000  200 all
```

**Đừng so raw wall time giữa các N khác nhau** rồi kết luận cache miss. Chuẩn hóa theo element, ghi số lượt, đảm bảo mỗi run đủ dài để giảm noise, cân nhắc GC và chi phí setup. Khi thời gian/element tăng đáng kể sau một ngưỡng working set, nó **gợi ý** thay đổi memory hierarchy, chứ chưa xác định cấp cache nào bằng phần cứng.

**Một biến thể quan trọng:** quét lặp lại **cùng buffer** sẽ tạo điều kiện cache-hot khác với xử lý liên tục các buffer mới. Nếu production thực sự tái sử dụng chunk trong nhiều tick, cache-hot có thể đúng. Nếu production là streaming dữ liệu mới, benchmark lặp cùng 1.024 phần tử có thể quá lạc quan.

## 22. Quan sát nhánh theo phân bố mask

Một phép thử đơn giản:

```bash
java LocalityProbe soa    300000 300 all
java LocalityProbe soa    300000 300 none
java LocalityProbe soa    300000 300 alternating
java LocalityProbe soa    300000 300 clustered
java LocalityProbe soa    300000 300 random

java LocalityProbe masked 300000 300 all
java LocalityProbe masked 300000 300 none
java LocalityProbe masked 300000 300 alternating
java LocalityProbe masked 300000 300 clustered
java LocalityProbe masked 300000 300 random
```

**Đây không phải phép thử chỉ thay branch predictability.** Với `all` và `none`, số phần tử thực sự được cộng khác nhau. Với `masked`, mọi giá trị được đọc. Muốn nghiên cứu riêng branch predictor, phải so **các pattern có cùng active count** và càng giống nhau càng tốt về locality, số operations và output. `alternating`, `clustered` và `random` trong code mẫu đều có xấp xỉ 50% active, nhưng không được khẳng định đúng bằng nhau trên mọi N; có thể tính count thực và chọn/điều chỉnh pattern để khớp.

Nếu PMU cho phép:

```bash
perf stat -r 5 -e branches,branch-misses \
  -- java LocalityProbe soa 300000 300 random

perf stat -r 5 -e branches,branch-misses \
  -- java LocalityProbe soa 300000 300 alternating
```

So **branch misses per scan**, **branch misses per million elements**, và **thời gian/element** với các vòng warm-up tương đương. Nếu mask ngẫu nhiên chậm hơn và branch miss counter cũng tăng, đó là **bằng chứng phù hợp với giả thuyết**; chưa đủ để kết luận nguyên nhân duy nhất, vì layout, instruction mix, cache và compiler optimization vẫn có thể thay đổi.

## 23. AoS và SoA: đo locality nhưng giữ cùng hợp đồng dữ liệu

AoS có một record chứa nhiều field; SoA tách từng field ra mảng. Với kernel chỉ đọc `value` và `active`:

```text
AoS:
  [id,value,auxA,auxB,active]
  [id,value,auxA,auxB,active]
  [id,value,auxA,auxB,active]
  (đối tượng có thể nằm rời rạc trên heap)

SoA:
  ids:    [id,id,id,...]
  values: [v,v,v,...]        ← đọc liên tiếp
  auxA:   [a,a,a,...]
  auxB:   [b,b,b,...]
  active: [0,1,1,...]        ← đọc liên tiếp
```

### Những gì sẽ có thể thay đổi

| Khía cạnh | AoS | SoA |
|---|---|---|
| Truy cập field cần thiết | Qua object/reference, có thể kéo cả field lạnh | Quét các cột hot |
| Object overhead | Có thể nhiều object, reference và header | Ít object, mảng nguyên thủy |
| Locality | Phụ thuộc bố trí object và trường đọc cùng nhau | Có cơ hội spatial locality khi đọc cùng field |
| Thao tác trên cả record | Thuận tiện hơn khi dùng đủ field | Phải truy cập nhiều cột |
| Structural mutation | Thường dễ sửa object riêng | Cần giữ các cột đồng bộ |
| Conversion | Không có nếu input đã AoS | Có nếu input phải import sang SoA |
| JVM GC | Nhiều object có thể tăng footprint/live set | Backing arrays lớn, có thể khác GC |

**Không suy ra từ bảng rằng SoA luôn nhanh.** AoS có thể tốt khi thuật toán đọc nhiều trường của mỗi record và object có bố trí thuận lợi; SoA có thể mất lợi ích nếu import/export diễn ra mỗi request. Hãy đo **một lần scan** và **toàn pipeline**, rồi so tradeoff.

### Thiết kế phép so có cơ sở

1. Build AoS và SoA từ **cùng quy tắc sinh dữ liệu/seed**; test output bằng nhau.
2. Chạy mỗi layout trong process riêng để số memory không bị cộng của cả hai.
3. Đo kernel-only; ghi N, số lượt, branch pattern và toàn bộ field thật sự được đọc.
4. Đo allocation/import/export nếu pipeline cần chuyển dữ liệu.
5. Nếu PMU khả dụng, xem `instructions/record`, `misses/record`, `branches/record` cùng thời gian.
6. Tăng N qua các ngưỡng working set, thử cả cache-hot và streaming.
7. Báo kết quả trên nhiều run, không chỉ một đường chạy.

**Chú ý về chương trình Java minh họa:** các mảng `ids/auxA/auxB` có thể không được kernel đụng tới. Khi báo bytes logic của **hot scan**, chỉ tính các trường đang đọc, không tính cả dataset; khi báo memory footprint, cần tính cả những cột được giữ trong `Data`.

## 24. Những bẫy hệ thống làm méo hardware counters

### CPU frequency, turbo và thermal throttling

Hai run có số cycles khác nhau không nhất thiết có wall time cùng tỷ lệ: tần số CPU có thể đổi. Ghi elapsed time, cycles và môi trường power/thermal khi chúng ảnh hưởng so sánh. Đừng mặc định `cycles / nominal GHz` bằng thời gian thực tế.

### Scheduler và migration giữa core

Nếu thread di chuyển giữa các core, dữ liệu private cache có thể phải nạp lại; warm-up trên core A không giống chạy thực trên core B. **CPU affinity** có thể giúp giảm nhiễu khi được phép, nhưng pin sai có thể gây contention hoặc làm workload không đại diện.

### NUMA

Trên máy nhiều node NUMA, CPU có thể truy cập memory local hoặc remote với độ trễ/bandwidth khác. Dùng allocation/first-touch và affinity phù hợp nếu muốn phân tích NUMA; không suy ra cache miss chỉ từ việc latency tăng khi di chuyển thread.

### SMT/hyperthreading và tải nền

Các logical threads có thể chia sẻ execution resources hoặc cache. Khi so thread count, ghi rõ **physical core vs logical CPU**. Counter toàn socket có thể bị process nền ảnh hưởng; container không có quyền độc quyền CPU làm kết quả nhiễu.

### Virtualization và containers

Hypervisor có thể không expose PMU; kernel có thể chặn `perf_event_open` theo security policy. Một số event chỉ được expose khi có quyền đặc biệt. Khi gặp lỗi quyền, cần trao đổi với quản trị môi trường hoặc dùng công cụ được cấp quyền. **Không tự yêu cầu mở PMU toàn hệ thống theo cách làm yếu chính sách bảo mật** chỉ để chạy benchmark.

### PMU multiplexing/scaling

Nhiều event hơn số hardware counters có thể khiến công cụ **time-share/multiplex** và scale số lượng. Kiểm tra `time enabled/time running` và cảnh báo của công cụ; nếu thời gian chạy event thấp, số scaled có thể kém tin cậy, nhất là workload ngắn hoặc thay đổi theo pha. Thử đo theo nhóm event nhỏ trong các run đối chứng.

### User/kernel scope

Một event có thể đếm ở user space, kernel space, hypervisor hay phạm vi khác, tùy syntax và quyền. Khi so hai phiên bản có syscall/I/O khác nhau, đếm chỉ user instructions không nói toàn bộ chi phí hệ thống. **Ghi scope và privilege filters** trong báo cáo.

## 25. JIT, GC và stack visibility trên JVM

Đo Java khác chương trình native đã được biên dịch sẵn:

1. **JIT tiering:** bytecode có thể chạy ở nhiều mức tối ưu qua thời gian.
2. **Inlining/escape analysis:** lệnh source không tương ứng 1:1 instruction CPU.
3. **GC/safepoints:** thời gian, CPU và memory activity nằm ngoài kernel.
4. **Class loading:** startup làm nhiễu process-level counters.
5. **Allocation:** AoS có nhiều object, có thể kích hoạt GC khi chuẩn bị input.
6. **Code cache/JIT code:** memory footprint không chỉ là Java heap used.

Một cách kết hợp công cụ:

| Công cụ | Vai trò | Không tự cung cấp |
|---|---|---|
| **JMH** | Warm-up, forks, microbenchmark và benchmark score | Bằng chứng chính xác về cache miss nếu thiếu profiler PMU |
| **JFR** | CPU/GC/allocation/lock/latency theo event hỗ trợ | Số L1/LLC misses phổ quát trên mọi CPU |
| **async-profiler** | CPU/wall/alloc/lock hoặc hardware events **khi được hỗ trợ** | Quyền PMU hoặc event không tồn tại |
| **Linux perf** | PMU stat/sampling, stack khi cấu hình được | Tự động attribution chính xác cho mọi Java method |
| **Disassembler/JIT tools** | Mã máy do JIT sinh ra | Kết luận performance nếu không đo |

Nếu một profiler hỗ trợ hardware PMU event, **phải kiểm tra phiên bản và tài liệu chính xác của tool** trước khi dùng command-line flags; không mặc định mọi chế độ hỗ trợ trên mọi OS/JDK. Trên JVM, JMH `-prof gc` giúp hiểu allocation theo benchmark; output này **không tương đương số DRAM traffic**.

### Hai điều kiện nên so với nhau

- **Kernel-only sau warm-up:** giúp tách branch/locality ở vòng lặp.
- **End-to-end request/tick:** tính setup, conversion, worker, GC, memory retention, serialization và I/O.

Nếu thay AoS bằng SoA làm giảm `L1D misses` trong kernel nhưng tăng allocation và p99 ở phần import mỗi request, một tối ưu **có thể không có lợi ở mức sản phẩm**.

## 26. Công cụ ngoài Linux: Windows, macOS và CPU vendor tools

Khả năng thu PMU tùy **CPU, hệ điều hành, driver, tool version, quyền và chính sách tổ chức**. Một số hướng:

| Môi trường | Hướng công cụ có thể xem xét | Lưu ý |
|---|---|---|
| Linux | `perf`, PMU event documentation, `perf record/stat` | `perf_event_paranoid`, VM/container, architecture-specific events |
| Windows | Windows Performance Recorder/Analyzer (WPR/WPA), CPU profiling tools | ETW CPU sampling không tự đồng nghĩa hardware cache-miss counters |
| Intel CPU | Intel VTune Profiler và công cụ phần cứng tương thích | Tập counter/phạm vi phép đo khác theo CPU/version |
| AMD CPU | AMD uProf và counters được hỗ trợ | Event tên/ý nghĩa khác Intel |
| Một số hệ Linux/HPC | LIKWID, PAPI hoặc perf wrapper | Phụ thuộc PMU, quyền và cách mapping event |
| macOS/Apple Silicon | Instruments và bộ công cụ profiling được hệ điều hành hỗ trợ | Không giả định có quyền truy cập trực tiếp mọi PMU event |

**Không phải công cụ được liệt kê là luôn sẵn có hoặc luôn thu được counter yêu cầu.** Trước khi lập kế hoạch số liệu, xem tài liệu phiên bản đang dùng và thử một event nhỏ. Nếu chỉ có CPU time, sampled call stacks hoặc memory allocation, hãy dùng chúng để khoanh vùng, kết hợp working-set/branch-pattern tests, và ghi rằng cache/DRAM metrics **không được quan sát trực tiếp**.

### Cross-platform comparison

Không nên so `cache-misses` của một CPU Intel với event “tên gần giống” trên CPU AMD hoặc Apple Silicon như thể cùng loại. PMU có thể khác:

- tầng cache được đo;
- demand hay prefetch;
- retired hay speculative;
- load-only hay load/store;
- địa chỉ local/remote;
- số hardware counters và multiplexing;
- privilege domain và cách attribution.

Hãy so **thời gian và kết quả đúng** trước, rồi dùng hardware events theo từng nền tảng để giải thích nội bộ. Counter khác kiến trúc chỉ nên đặt cạnh nhau nếu định nghĩa đã được chuẩn hóa và được xác minh.

## 27. Helper tính counter: tránh coi thiếu event là 0

Đôi khi một báo cáo benchmark cần tính các tỷ lệ đơn giản từ kết quả `perf stat`. Nên giữ **raw event name, số đếm, unit, phạm vi và ghi chú multiplex** ở tầng dữ liệu đầu vào, rồi mới tính metric. Ví dụ TypeScript sau **không đọc hay giả định cú pháp output perf**; nó chỉ tính từ các số đã được công cụ xác minh.

```ts
type PmuCounters = Readonly<{
  cycles?: bigint;
  retiredInstructions?: bigint;
  branches?: bigint;
  branchMisses?: bigint;
  llcLoadMisses?: bigint;
}>;

type DerivedCounters = Readonly<{
  ipc: number | null;
  branchMissRate: number | null;
  branchMissesPerKInstructions: number | null;
  llcLoadMpki: number | null;
}>;

function ratio(
  numerator: bigint | undefined,
  denominator: bigint | undefined
): number | null {
  if (numerator === undefined || denominator === undefined ||
      numerator < 0n || denominator <= 0n) {
    return null;
  }
  // Phép đổi bigint → number có thể làm tròn với counter rất lớn;
  // tỷ lệ dạng number là ước lượng, không phải đếm exact.
  return Number(numerator) / Number(denominator);
}

function derivedCounters(c: PmuCounters): DerivedCounters {
  const branchRate = ratio(c.branchMisses, c.branches);
  const branchMissPerIns = ratio(
    c.branchMisses, c.retiredInstructions
  );
  const llcMissPerIns = ratio(
    c.llcLoadMisses, c.retiredInstructions
  );
  return {
    ipc: ratio(c.retiredInstructions, c.cycles),
    branchMissRate: branchRate,
    branchMissesPerKInstructions:
      branchMissPerIns === null ? null : 1000 * branchMissPerIns,
    llcLoadMpki:
      llcMissPerIns === null ? null : 1000 * llcMissPerIns
  };
}

import assert from "node:assert/strict";

assert.deepStrictEqual(derivedCounters({}), {
  ipc: null,
  branchMissRate: null,
  branchMissesPerKInstructions: null,
  llcLoadMpki: null
});

const example = derivedCounters({
  cycles: 1_000_000_000n,
  retiredInstructions: 2_000_000_000n,
  branches: 40_000_000n,
  branchMisses: 2_000_000n,
  llcLoadMisses: 8_000_000n
});

assert.equal(example.ipc, 2);
assert.equal(example.branchMissRate, 0.05);
assert.equal(example.branchMissesPerKInstructions, 1);
assert.equal(example.llcLoadMpki, 4);
```

**Lưu ý:** helper này giả định các events có cùng khoảng đo, cùng scope, đã được xác minh tính tương thích và có thể tin vào raw/scaled counts. Nó **không** kiểm tra `time enabled`, `time running`, event mapping, sample bias hoặc counter overflow; những điều đó cần kiểm tra **trước** khi nhập số. Nếu event không có, hãy để `undefined` và nhận `null`, **không tự gán 0**. Nếu event từ một PMU khác kiến trúc, hàm tính số vẫn chạy nhưng kết luận có thể sai.

## 28. Branchless và SIMD: tránh thay thế một nút thắt bằng nút thắt khác

SoA, batch và SIMD thường được nhắc cùng nhau vì dữ liệu liên tục giúp compiler có cơ hội vector hóa. Nhưng:

- **Có SoA không nghĩa là compiler chắc chắn dùng SIMD**.
- **Dùng SIMD không đồng nghĩa mọi load đều cache hit**.
- **Branchless không bảo đảm nhanh hơn branchy**.
- **Một vòng SIMD vẫn có tail** khi `N` không chia hết vector width.
- **Gather/scatter** tới địa chỉ rời rạc có thể đắt hơn đọc/ghi tuần tự.
- **Masking/predication** có thể vẫn tạo load/compute không cần thiết.

### Kiểm thử tính đúng trước khi xem tốc độ

Nếu kernel chuyển từ vòng scalar sang vector hóa, nên thử:

| Số phần tử | Lỗi có thể lộ |
|---|---|
| 0 | Truy cập vector khi input rỗng |
| 1 | Không xử lý scalar tail |
| `W-1` | Tail trước đủ một vector |
| `W` | Đúng một vector |
| `W+1` | Vector + một phần tử |
| `2W-1` | Tail ở vòng thứ hai |
| Dữ liệu thưa, mask=0 | Không đụng giá trị inactive ngoài contract |

`W` là chiều rộng số phần tử trong vector của code thực tế, **không mặc định 4, 8 hay 16** cho mọi kiểu dữ liệu/CPU. Nếu dùng API vector hoặc auto-vectorization, chiều rộng có thể phụ thuộc compiler, runtime và ISA.

### Khi đo SIMD nên hỏi

1. CPU profiler hoặc disassembly có xác nhận vector instructions trên hot loop không?
2. IPC thay đổi vì instruction mix hay vì giảm stalls?
3. Logical bytes/element và PMU cache miss thay đổi không?
4. Thời gian có giảm ở **N lớn**, hay chỉ cải thiện ở kích thước cache-hot?
5. Có phát sinh copy/alignment/conversion không?
6. Kernel có làm ra **cùng kết quả** với scalar reference không?

Ví dụ Java `scanMasked` ở mục 12 có thể cho phép compiler tối ưu một số thao tác, nhưng **đừng gọi nó là “SIMD benchmark”** cho đến khi có bằng chứng mã máy thực thi SIMD.

## 29. Bộ nhớ không chỉ có cache: TLB, NUMA và false sharing

Ba hiện tượng có thể làm chậm code dù cache-miss counter không giải thích trọn vẹn.

### 29.1. TLB và page walks

CPU phải dịch địa chỉ ảo sang vật lý; **Translation Lookaside Buffer (TLB)** cache các bản dịch. Nếu dữ liệu trải rộng trên nhiều trang, TLB misses/page walks có thể tăng. Pointer chasing hoặc quét thưa theo stride lớn có thể chạm nhiều trang hơn quét tuần tự.

Nếu PMU hỗ trợ `dTLB-load-misses` hoặc event page-walk tương ứng, dùng theo đúng ngữ nghĩa CPU. Một sự kiện `dTLB-load-misses` **không tương đương trực tiếp** số lần trang được đọc từ đĩa: page fault/storage I/O là một tầng khác.

**Giả thuyết có thể thử:** giữ tổng byte logic gần nhau nhưng tăng stride địa chỉ để truy cập nhiều page. Đo time/access và event TLB khi có; nếu chỉ có thời gian, nêu kết luận như một **khả năng**, không khẳng định đã đo TLB misses.

### 29.2. NUMA

Trên hệ nhiều node, memory đặt trên node khác có thể làm tăng latency và giảm bandwidth mà một core quan sát. Hai vòng quét cùng layout có thể khác nhau vì thread và memory placement thay đổi.

Một thí nghiệm NUMA cần giữ rõ:

- core/socket mà worker chạy;
- node mà các trang được cấp phát/first-touch;
- số thread và memory controller được theo dõi;
- background traffic;
- công cụ/hỗ trợ OS để pin CPU và phân bổ memory phù hợp.

Nếu không kiểm soát được placement, hãy ghi **NUMA confounding** vào báo cáo thay vì giải thích chênh lệch bằng locality của object.

### 29.3. False sharing

Hai worker ghi **hai biến khác nhau** nhưng cùng nằm trên một cache line có thể làm cache coherence phải chuyển ownership của line liên tục. Tình huống này gọi là *false sharing*; nó không phải “hai thread ghi cùng một biến”, nhưng vẫn có thể tăng chi phí.

```text
Cache line L:
  [counterThreadA | counterThreadB | padding ...]

Core A ghi counterThreadA.
Core B ghi counterThreadB.
Hai field khác nhau nhưng có thể cùng line L
→ cache-line ownership chuyển qua lại.
```

**Phương án đối chứng:** cho mỗi worker ghi một vùng riêng, hoặc dùng padding/alignment theo thiết kế, rồi so time/op và PMU coherence events nếu công cụ hỗ trợ. Không mặc định một counter `cache-misses` tổng quát đủ phát hiện false sharing; cần metric phù hợp với coherence hoặc profiling chuyên biệt.

### Liên hệ ECS và chunk scheduling

Trong ECS, hai system viết hai cột component khác nhau có thể không tranh cùng field, nhưng vẫn:

- cùng cache line metadata/chunk header;
- cùng allocator hoặc shared free list;
- cùng memory controller/LLC;
- chờ structural-change barrier;
- làm tăng memory footprint do double buffering.

**Quy tắc đúng đắn và ownership vẫn là điều kiện tiên quyết.** Padding để tránh false sharing không thể sửa race thật do hai worker ghi cùng entity/component.

## 30. Từ counter sang giả thuyết nguyên nhân

Những diễn giải sau **chỉ là dấu hiệu**, không phải định luật:

| Quan sát | Giả thuyết cần thử | Phép đối chứng |
|---|---|---|
| Time/element tăng khi N vượt một ngưỡng | Working set vượt cấp cache nào đó | Sweep N, giữ cùng algorithm, xem miss theo cấp nếu có |
| AoS chậm hơn, misses/record cao hơn | Object/reference làm locality kém | So cùng fields, data, warm-up; bỏ conversion ngoài vòng |
| Random mask chậm, branch misses tăng | Branch predictor khó học pattern | So với cùng mật độ nhưng pattern dễ học |
| Branchless có ít misses nhưng chậm hơn | Thêm load, phép nhân hoặc memory bandwidth | Đo instructions/element, bytes/element, time |
| Thêm worker không tăng throughput | Bandwidth/lock/CPU/NUMA bão hòa | Đo queue, controller BW, lock/CPU utilization |
| IPC thấp, cache misses không tăng | Có thể front-end, instruction dependency hoặc stalls khác | Profile/top-down events theo PMU nếu hỗ trợ |
| RSS tăng nhưng time/element giảm | Cache/pool/batch giữ nhiều memory | So end-to-end latency, peak/idle memory, GC |
| CPU time thấp nhưng wall time cao | Chờ I/O, queue, lock hoặc scheduler | Trace queue/service, lock/wait profiling |

**Nguyên tắc:** mỗi giả thuyết phải dẫn tới một **thử nghiệm có kết quả phản chứng**. “Cache miss cao vì code chậm” chỉ lặp lại quan sát; “nếu locality chi phối, tăng N qua working set và đổi thứ tự truy cập sẽ thay time/element cùng event cache theo cách dự đoán” mới có thể kiểm tra.

### Top-down microarchitecture analysis

Một số CPU và công cụ hỗ trợ **Top-down Microarchitecture Analysis Method** hoặc metric tương tự: phân loại khoảng giới hạn thành front-end bound, bad speculation, back-end bound, retiring; back-end có thể chia memory bound và core bound. Các tỷ lệ ấy **phụ thuộc kiến trúc, công cụ và định nghĩa slots**; không phải mọi CPU cung cấp cùng bộ event.

Nếu có công cụ chuyên biệt, dùng breakdown theo tài liệu CPU hiện tại để định hướng. Nếu không có, **không tự gán** một kernel là “80% memory-bound” từ `LLC MPKI` đơn lẻ. Một kernel có miss ít nhưng miss nằm trên đường phụ thuộc tuần tự có thể chậm nhiều; kernel có miss nhiều nhưng chồng lấp tốt có thể vẫn chạy nhanh.

## 31. Một ca chẩn đoán hoàn chỉnh (số liệu giả định)

Một hệ thống mô phỏng quét 400.000 thực thể mỗi tick. Kernel chỉ cần cờ active và vị trí; model AoS lại giữ thêm hàng chục field ít sử dụng. Nhóm phát biểu giả thuyết: **tách hot fields sang SoA giảm cache pressure và thời gian tick**.

### 31.1. Thiết kế thí nghiệm

| Quyết định | Cách làm |
|---|---|
| Đầu vào | 400.000 entity, active 50%, cùng ID/value và seed |
| Chức năng | Cùng cập nhật/snapshot, test so kết quả theo entity ID |
| So sánh | AoS baseline vs SoA candidate |
| Đường kernel | Quét hot fields, không import/export |
| Đường end-to-end | Parse → chuyển layout → kernel → xuất kết quả |
| Thời gian | Warm-up cố định, nhiều fork độc lập |
| Counters | Instructions, cycles, cache events **nếu hỗ trợ** |
| Ràng buộc | p99 tick không tăng, memory trong budget |

### 31.2. Kết quả minh họa, không phải benchmark thực

| Metric | AoS | SoA |
|---|---:|---:|
| Kernel time/tick | 8,0 ms | 4,6 ms |
| LLC load misses / tick | 1,0 triệu | 0,35 triệu |
| Retired instructions / tick | 100 triệu | 82 triệu |
| Import + export / request | 0 ms | 5,0 ms |
| End-to-end time với 1 tick/request | 8,0 ms | 9,6 ms |
| End-to-end time với 10 ticks/request | 80 ms | 51 ms |
| Peak RSS | 420 MiB | 490 MiB |

**Giải thích:** số liệu giả định phù hợp với khả năng SoA cải thiện kernel locality, nhưng **nếu mỗi request chỉ chạy một tick**, chi phí conversion khiến SoA chậm hơn. Nếu dữ liệu được tái sử dụng qua 10 tick, conversion được khấu hao và có thể đáng giá — **miễn** peak RSS nằm trong ngân sách và p99/GC ổn.

### 31.3. Những việc cần kiểm trước khi chốt

1. Tính kết quả có đúng theo **entity ID**, không chỉ tổng?
2. Các field nào đã được chuyển/giữ lại, có tạo double memory tạm?
3. Counter LLC có đúng loại load/đúng phạm vi và được đo sau warm-up không?
4. Khả năng cải thiện có lặp lại qua nhiều process?
5. Nếu data cập nhật liên tục, conversion có phải làm lại mỗi tick không?
6. Với active density 1%/99% và mask phân bố khác, kết quả có giữ không?
7. Có thay đổi time ở `CollisionSystem`, barrier hay serialize không?
8. Lợi ích vẫn tồn tại khi tăng số worker hoặc working set vượt LLC không?

**Kết luận đúng của ca minh họa:** SoA là ứng viên tốt cho **dữ liệu hot được tái sử dụng nhiều lượt**, không có bằng chứng để áp đặt SoA cho mọi request và mọi hệ thống. Hardware counters giúp giải thích thay đổi thời gian, nhưng điều kiện triển khai vẫn là correctness, end-to-end performance và memory budget.

## 32. Những ngộ nhận thường gặp khi đọc hardware counters

**“Cache miss càng ít thì chương trình chắc chắn càng nhanh.”** Không. Instruction count, branch stalls, CPU frequency, synchronization và overhead khác vẫn có thể chi phối.

**“`cache-misses` là số lần đọc DRAM.”** Không. Event generic có thể được PMU ánh xạ sang một loại truy cập/cache khác; cache coherence và prefetch làm mối liên hệ với DRAM phức tạp.

**“`cache-misses × 64 byte` bằng DRAM bandwidth.”** Không. Cần xác định event, line size, prefetch, writeback, RFO và memory-controller traffic; đây không phải phép đo trực tiếp.

**“Một L1 miss nghĩa là phải chờ DRAM.”** Không. Dữ liệu có thể hit L2/LLC hoặc từ một cache khác.

**“Thấy nhiều cache misses chứng tỏ CPU hoàn toàn memory-bound.”** Không. Miss có thể chồng lấp; cần xem stall, throughput, latency và các giới hạn khác.

**“MPKI thấp nghĩa là kernel nhanh.”** Không. Một thuật toán chạy nhiều lệnh hơn có thể có MPKI thấp nhưng chậm hơn.

**“IPC cao nghĩa là không còn điểm nghẽn.”** Không. IPC phụ thuộc ISA và instruction mix; kernel có thể tận dụng nhiều tài nguyên nhưng vẫn không đạt throughput mong muốn.

**“Có `if` trong code nghĩa là có branch misprediction.”** Không. Compiler có thể loại/biến đổi nhánh; predictor có thể đoán đúng gần như toàn bộ.

**“Mask có 50% active luôn khó dự đoán.”** Không. Pattern xen kẽ/chu kỳ khác mask ngẫu nhiên và có thể dễ học.

**“Code branchless luôn nhanh hơn code có nhánh.”** Không. Nó có thể đọc dữ liệu inactive và tăng phép toán/băng thông.

**“SoA hoặc SIMD chắc chắn làm giảm cache miss.”** Không. Mẫu truy cập và workload cụ thể quyết định; gather/scatter và conversion có thể tăng chi phí.

**“L1D miss rate, LLC miss rate và TLB miss rate cùng một metric.”** Không. Chúng đo các tầng/cơ chế khác nhau.

**“Băng thông logic 100 GB/s chứng minh DRAM chạy 100 GB/s.”** Không. Dữ liệu có thể nằm trong cache; phải phân biệt logical throughput và controller traffic.

**“DRAM bandwidth cao luôn là lỗi.”** Không. Một kernel streaming có thể dùng tốt băng thông và đạt mục tiêu.

**“`perf list` có event thì perf chắc chắn đếm được.”** Không. Quyền, virtualization, CPU model và PMU constraints có thể ngăn đo.

**“`not supported` nghĩa số event bằng 0.”** Không. Đó là **missing data**, không phải zero.

**“Có thể thu mọi event cùng lúc mà không ảnh hưởng kết quả.”** Không. PMU hữu hạn, multiplexing/scaling và instrumentation overhead có thể tạo sai số.

**“Counter của toàn JVM chính là counter của method hot.”** Không. Class loading, JIT, GC, build dataset và các thread khác có thể được tính chung.

**“Một sampling stack là số đếm chính xác mọi miss.”** Không. Sampling chỉ ước lượng vị trí và phân bố của event.

**“Counter tên giống nhau trên Intel/AMD/Apple đo cùng thứ.”** Không mặc định. Cần kiểm tra định nghĩa/đơn vị và phạm vi.

**“Không có PMU thì không thể nghiên cứu locality.”** Không. Có thể thử working-set sweep, input pattern và time/element, nhưng cần gọi đó là bằng chứng gián tiếp.

**“Đã tối ưu kernel thì hiệu năng đầu-cuối chắc chắn tăng.”** Không. Conversion, queue, GC, memory retention, scheduler và I/O có thể xóa lợi ích.

**“Chỉ cần benchmark một lần với số đẹp.”** Không. Cần nhiều run, kiểm soát môi trường, warm-up và báo biến thiên.

**“Giảm branch miss bằng cách bỏ validation là tối ưu.”** Không. Thay đổi hợp đồng an toàn là thay đổi bài toán; phải so cùng chức năng đúng.

## 33. Bài tập và tình huống áp dụng

### Tình huống A — LLC miss giảm nhưng latency tăng

Phiên bản B có LLC load misses thấp hơn A 30%, nhưng thời gian kernel tăng 15%. Một đồng nghiệp tuyên bố counter “bị lỗi” vì chương trình phải nhanh hơn nếu miss giảm.

> **Gợi ý:** Counter có thể đúng nhưng không giải thích toàn bộ: xem retired instructions, branch miss, memory stalls, bandwidth, GC/JIT và số phép toán. So cùng work unit và lấy time/element làm mục tiêu chính.

### Tình huống B — Mask ngẫu nhiên và xen kẽ

Hai mask đều có xấp xỉ 50% phần tử active. Mask A xen kẽ `1010...`, mask B được sinh ngẫu nhiên với seed. Vì sao thời gian branchy có thể khác?

> **Gợi ý:** Predictor có thể học quy luật xen kẽ và gặp khó với pattern ít có tương quan. Cần giữ input size, active count, giá trị và compiler code tương đương; đo branch misses **nếu** event hỗ trợ.

### Tình huống C — Đổi `if` thành phép nhân mask

Kernel masked nhanh hơn với mask random nhưng chậm hơn với mask all-inactive. Vì sao?

> **Gợi ý:** Branchy có thể bỏ hầu hết đọc `values` khi inactive và predictor đoán rất tốt; masked vẫn đọc/phép nhân mọi phần tử. So instructions/element, bytes logic, time và bộ counter có sẵn.

### Tình huống D — SoA dùng ít miss nhưng import quá đắt

SoA kernel giảm thời gian scan từ 5 ms xuống 2 ms; mỗi request phải chuyển AoS→SoA hết 6 ms rồi chỉ quét một lần.

> **Gợi ý:** So tổng 8 ms với 5 ms trước khi kết luận; đo thêm export nếu có. Nếu dùng lại dữ liệu trong nhiều tick, tính điểm hòa vốn và đo end-to-end.

### Tình huống E — Working set nằm trong cache

Benchmark chỉ quét đi quét lại 1.024 phần tử, rồi công bố toàn pipeline streaming 10 triệu phần tử sẽ có cùng throughput/element.

> **Gợi ý:** Sai phạm vi workload. Thử nhiều N qua ranh giới cache, thay batch, đo cache-hot và streaming; ghi rõ có/không có PMU.

### Tình huống F — Event perf không được hỗ trợ

Một container trả `not supported` cho `LLC-load-misses`. Báo cáo tự đổi thành “0 LLC misses” để bảng vẫn đủ cột.

> **Gợi ý:** Ghi `N/A (unsupported)`, không được dùng 0. Kiểm tra `perf list`, quyền và PMU của host; dùng thử nghiệm gián tiếp và thời gian khi không có counter.

### Tình huống G — Counter toàn socket bị nhiễu

Memory-controller counter báo 80 GB/s, nhưng một job đơn luồng chỉ duyệt 100 MB và máy đang chạy nhiều job nền.

> **Gợi ý:** Số controller thuộc socket, không riêng job. Ghi scope, đo nền có kiểm soát, tách workload, kiểm tra bytes/op và thử trên máy ít nhiễu.

### Tình huống H — MPKI giữa hai thuật toán

Phiên bản A có 1 tỷ lệnh và 10 triệu miss; B có 2,5 tỷ lệnh và 8 triệu miss. Tính MPKI cho mỗi phương án và giải thích vì sao B chưa chắc nhanh hơn.

> **Gợi ý:** A: 10 MPKI. B: 3,2 MPKI. B ít misses hơn nhưng chạy nhiều lệnh hơn; cần đo wall time và những bottleneck còn lại.

### Tình huống I — Event có nhiều cảnh báo multiplex

Người đo đưa 20 events vào cùng `perf stat`; công cụ báo các event chỉ được bật trong một phần thời gian và phải scale.

> **Gợi ý:** Thử ít event trong mỗi nhóm đo, chạy nhiều lần, kiểm tra time running/enabled. Với các pha hoạt động không đều, scaled counter có thể gây sai số; ưu tiên event cần thiết cho giả thuyết.

### Tình huống J — TLB miss bị nhầm thành page fault

Một đồng nghiệp thấy tăng `dTLB-load-misses` và nói ứng dụng chắc chắn đang đọc ổ đĩa nhiều hơn.

> **Gợi ý:** TLB miss có thể dẫn tới page-table walk trong bộ nhớ, không đồng nghĩa disk I/O. Kiểm tra memory mapping, stride, page faults và storage counters riêng.

### Tình huống K — False sharing khi chia theo worker

16 worker cập nhật 16 counter khác nhau, throughput giảm khi tăng số core. Mỗi counter có owner duy nhất nên nhóm khẳng định không thể có vấn đề chia sẻ.

> **Gợi ý:** Counter có thể nằm trong cùng cache line; ownership của line bị chuyển qua lại. Thử per-thread padded storage, đo coherence/CPU stalls nếu có; vẫn kiểm tra contention và scheduler khác.

### Tình huống L — Nhiều LLC miss nhưng chạy nhanh

Một kernel streaming có số LLC misses rất lớn, nhưng đạt throughput gần giới hạn đo bằng STREAM trên máy. Có nên cố giảm mọi miss bằng cache preloading?

> **Gợi ý:** Miss là tự nhiên với truy cập stream không dùng lại. Prefetch/streaming có thể đang tận dụng tốt bandwidth. Đo end-to-end và chi phí preloading, đừng tối ưu một counter không tương ứng nút thắt cần xử lý.

### Tình huống M — JVM startup làm lệch perf stat

Program Java chạy một vòng scan chỉ vài micro-giây; `perf stat` thu toàn bộ JVM startup, class loading, compilation và shutdown. Có thể coi instruction count đo được là của vòng scan không?

> **Gợi ý:** Không. Dùng JMH với warm-up/multiple forks và profiler phù hợp, tăng tỷ trọng thời gian kernel, hoặc đo theo khoảng sau warm-up nếu môi trường cho phép. Ghi rõ phạm vi.

### Tình huống N — SIMD bị lỗi tail

Kernel vector hóa xử lý tốt N chia hết vector width nhưng bỏ phần tử cuối nếu N=W+1. Benchmark vẫn nhanh hơn.

> **Gợi ý:** Đây là bug. Test N=0,1,W-1,W,W+1,2W-1, đối chiếu reference trước khi đo. Không chấp nhận mất kết quả để giảm instruction count.

### Tình huống O — So sánh khác CPU

Một báo cáo gộp cache misses của CPU Intel và một counter khác tên gần giống trên CPU AMD thành một đồ thị MPKI so sánh trực tiếp.

> **Gợi ý:** Kiểm tra event semantics, scope và architecture trước. Nếu không tương đương, báo riêng từng nền tảng và so hiệu năng người dùng ở workload tương ứng; tránh gộp PMU numbers sai nghĩa.

### Tình huống P — Cache-friendly nhưng memory vượt ngân sách

Một biến thể giữ trước nhiều buffer để tăng hit rate, giảm kernel time 20% nhưng tăng peak RSS từ 600 lên 1.200 MiB, trong khi container chỉ có 1 GiB.

> **Gợi ý:** Không đạt điều kiện triển khai; risk OOM. Cần giảm retention, chunking hoặc cache budget, đo lại throughput/p99/memory với cùng correctness. Counter hit không ưu tiên hơn giới hạn hệ thống.

## 34. Checklist chẩn đoán cache, nhánh và băng thông

1. **Xác định chức năng và invariant**: kết quả đúng trước khi đo.
2. **Ghi workload**: N, số lượt, mật độ active, mask pattern và dữ liệu.
3. **Định nghĩa work unit**: record, entity, chunk, request hay tick.
4. **Đo end-to-end**: throughput, latency, lỗi, peak memory làm baseline.
5. **Profile thời gian trước**: biết hot path là CPU, queue, GC, I/O hay lock.
6. **Nêu giả thuyết có thể phản chứng** về cache locality, branch hoặc bandwidth.
7. **Kiểm tra event hỗ trợ**: `perf list`/tài liệu CPU/tool.
8. **Không dùng event không có quyền/hỗ trợ** như thể số đếm bằng 0.
9. **Ghi CPU/JDK/OS/tool version**, PMU, môi trường và workload.
10. **Ghi event đúng tên, unit và phạm vi**, user/kernel, core/socket/uncore.
11. **Đếm đúng khoảng đo**, tránh trộn startup/JIT/setup vào kernel mà không biết.
12. **Kiểm tra PMU multiplexing/scaling** và thời gian event hoạt động.
13. **Đo nhóm event nhỏ** theo một giả thuyết.
14. **So absolute counts và per-work metrics**, không chỉ tỷ lệ.
15. **Tính IPC với đúng cycle/instruction counters** và phạm vi.
16. **Tính branch misses/branches** chỉ khi mẫu số và semantics tương thích.
17. **Tính MPKI của event xác định**, không gọi mọi miss là LLC miss.
18. **Không coi cache-misses là truy cập DRAM** hoặc số byte DRAM đo được.
19. **Phân biệt bandwidth logic, cache-level, DRAM và I/O**.
20. **Khi dùng IMC counters**, xác minh bytes/event, channels, socket và noise nền.
21. **So với workload bandwidth reference** trên cùng phạm vi khi cần.
22. **Thử N qua nhiều working-set sizes**, không chỉ một buffer cache-hot.
23. **Thử pattern dễ/khó dự đoán** với active count so được.
24. **Thử AoS/SoA với cùng field và dữ liệu**, test output theo ID.
25. **Đo conversion/import/export**, không chỉ time của một vòng `for`.
26. **Thử N=0,1 và tail vector width**, bảo đảm SIMD/scalar cùng kết quả.
27. **Không giả định source `if` là machine branch**; xem JIT/disassembly khi cần.
28. **Kiểm tra TLB/NUMA/false sharing** nếu triệu chứng phù hợp.
29. **Kiểm soát CPU frequency, affinity, background load** và thread count.
30. **Chạy warm-up và nhiều run/fork**; báo độ biến thiên, không chọn một lần đẹp.
31. **Khi thiếu PMU, dùng thí nghiệm gián tiếp** và gắn nhãn inference.
32. **Không cộng counter chồng phạm vi** hoặc so event khác kiến trúc như cùng loại.
33. **Kiểm tra tính đúng và full pipeline** sau mọi thay đổi layout.
34. **Đánh giá giới hạn RAM/GC/latency đuôi** bên cạnh cải thiện kernel.
35. **Lưu chứng cứ đo**: commands, seeds, raw counts, histograms, flags và kết luận.
36. **Thiết lập regression** cho workload và máy quan trọng sau khi triển khai.

### Mẫu báo cáo thí nghiệm nên giữ

```text
Experiment ID: diag-locality-branch-v1
Goal: kiểm chứng SoA giảm cache stalls trong hot scan.

Platform:
  CPU/model/PMU: <...>
  OS/kernel/JDK: <...>
  Tool/version: <perf/VTune/uProf/...>
  Permissions/counter support: <events khả dụng>
  Isolation/NUMA/CPU affinity: <...>

Workload:
  N=<...>, active density=<...>, pattern=<...>
  Data seed=<...>, hot/cold buffers=<...>
  Mode=AOS/SOA/MASKED, rounds=<...>
  Correctness=PASS theo expected sum và golden tests

Measurement scope:
  kernel-only / end-to-end / full process
  warm-up=<...>, run count=<...>
  event names=<...>, time enabled/running=<...>

Results:
  throughput=<...> elements/s
  mean/p95/p99=<...> với số lượng mẫu
  instructions, cycles, IPC=<...>
  branch misses/rate=<... hoặc N/A>
  L1D/LLC misses/MPKI=<... hoặc N/A>
  DRAM bandwidth=<... hoặc N/A, scope/event mapping>
  peak memory/GC=<...>

Decision:
  <ACCEPT/REJECT/INVESTIGATE>
  Evidence: <raw logs, profiles, commit, dataset version>
  Caveats: <multiplex, VM, JIT, sampling, background traffic>
```

Mẫu báo cáo cố tình cho phép **N/A**. Một phép thử có số liệu **đúng phạm vi nhưng chưa đầy đủ** hữu ích hơn một bảng đủ cột với counter tự suy đoán. Nếu bản thử nghiệm dùng `perf stat` trên toàn process Java, phải ghi rõ, không đổi nhãn thành `kernel-only PMU` dù đồng hồ trong Java chỉ đo kernel.

## Kết luận

**Quan sát cache miss, nhánh và băng thông khi công cụ hỗ trợ** giúp chuyển giả thuyết về tính cục bộ và bố trí bộ nhớ thành câu hỏi có thể kiểm chứng. Cache miss cho biết một số truy cập không được phục vụ ở tầng cache được đo; branch miss phản ánh một loại dự đoán điều khiển luồng sai theo định nghĩa PMU; bandwidth chỉ có ý nghĩa khi xác định rõ **bytes nào, đi qua tầng nào, trong phạm vi và khoảng thời gian nào**. IPC, miss rate và MPKI giúp chuẩn hóa số liệu, nhưng **không thay thế thời gian chạy, thông lượng, latency đuôi hoặc tính đúng đắn**.

Trong DOP, hãy giữ **hợp đồng dữ liệu và xử lý tường minh**, từ đó so AoS/SoA, sparse/dense layout hoặc kernel branchy/branchless trên cùng miền input. Trong DOD, hãy kiểm tra working set, truy cập tuần tự, ECS chunk, batching và cơ hội SIMD với phép đo thực, đồng thời tính chi phí chuyển đổi, đồng bộ và bộ nhớ giữ lại. **Khi PMU không khả dụng, không được bịa hardware counters**; sử dụng thí nghiệm đối chứng, profiling và phép đo end-to-end, kèm giới hạn suy luận rõ ràng. Một tối ưu tốt không phải tối ưu có ít cache misses nhất, mà là phương án **giữ đúng kết quả, đáp ứng mục tiêu hệ thống và có bằng chứng lặp lại được về lợi ích thực tế**.
