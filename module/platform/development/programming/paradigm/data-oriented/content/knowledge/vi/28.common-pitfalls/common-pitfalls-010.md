# Đo bằng dữ liệu quá nhỏ, thiếu làm nóng hoặc sai mẫu truy cập

Một lập trình viên muốn chứng minh **Structure of Arrays (SoA)** nhanh hơn **Array of Structures (AoS)** nên tạo 100 phần tử, lặp lại một vòng quét 100.000 lần và đo `System.nanoTime()`. Kết quả trên laptop là: “AoS nhanh hơn SoA 12%”. Sau khi đổi thành 2 triệu phần tử, kết quả đảo chiều. Đưa phép tính vào service thật, nơi phần lớn request chỉ đọc một vài entity ngẫu nhiên, cả hai cách lại gần như không khác.

Lần khác, một benchmark thực hiện thao tác lần đầu ngay sau khi khởi động JVM. Thời gian đo bao gồm class loading, khởi tạo dữ liệu và trình biên dịch JIT. Kết quả được dùng để suy ra tốc độ **steady-state** của một server chạy liên tục nhiều giờ. Một bài đo khác dùng truy cập tuần tự trong khi production phải dò tìm qua ID ngẫu nhiên và nhiều bảng liên kết.

Ba lỗi ấy có điểm chung: **benchmark đo một workload khác workload mà kết luận muốn áp dụng**.

Bài học **“Đo bằng dữ liệu quá nhỏ, thiếu làm nóng hoặc sai mẫu truy cập”** thuộc chương **Lỗi thường gặp** của module **DATA_ORIENTED_PROGRAMMING**. Module này khám phá cách biểu diễn dữ liệu rõ hợp đồng, giảm trạng thái biến đổi, tách thuật toán khỏi mô hình dữ liệu, và cân nhắc bộ nhớ, locality, ECS, batch, SIMD. Ở đây, trọng tâm không phải tuyên bố layout nào luôn thắng, mà là **thiết kế phép đo đủ trung thực để chọn giải pháp phù hợp**.

Xuyên suốt bài, ta dùng một tập entity có các trường `id`, `hotValue` và vài trường ít dùng. Hai representation AoS và SoA chứa **cùng dữ liệu logic**. Sau đó thay đổi có kiểm soát:

- Kích thước dữ liệu **nhỏ, vừa và lớn**.
- Trạng thái **cold/warm** hoặc **startup/steady-state**.
- Mẫu truy cập **tuần tự, theo bước nhảy, hoán vị ngẫu nhiên**.
- Ranh giới đo **kernel** so với **toàn pipeline**.

Một chương trình Java 17 chạy độc lập sẽ tạo dữ liệu bằng seed cố định, kiểm tra kết quả, đo các biến thể theo cặp và ghi raw samples. Chúng ta cũng xem cách dùng JMH, quy tắc diễn giải nhiễu, và các phản ví dụ trong SoA, ECS, SIMD, truy vấn và xử lý theo lô.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện **ba bẫy cốt lõi**: dữ liệu quá nhỏ, không warmup đúng mục tiêu, và sai access pattern.
2. Phát biểu workload bằng **phân bố kích thước, hình dạng dữ liệu, cách truy cập, read/write mix, concurrency và độ mới của dữ liệu**.
3. Giải thích vì sao working set nằm gọn trong cache có thể che giấu chi phí khi tải thật vượt cache.
4. Phân biệt **data set size**, **working-set size**, **footprint**, **bytes touched**, **reuse distance** và **data skew**.
5. Phân biệt benchmark **cold-start**, **first-use**, **warm steady-state** và **long-running load**.
6. Nhận ra tác động của JIT, class loading, GC, allocation, page faults, OS page cache và CPU frequency.
7. Thiết kế các trường hợp truy cập tuần tự, strided, shuffled, pointer-chasing, sparse, mixed read/write và hot-key skew.
8. Tránh dead-code elimination, constant folding, đo cả preparation ngoài ý muốn hoặc bỏ preparation khi production thực sự cần nó.
9. Đối chiếu AoS và SoA **trên cùng input và cùng phép biến đổi**, kiểm tra correctness trước speedup.
10. Xây một ma trận thí nghiệm kích thước × access pattern × warmup với mức tài nguyên hữu hạn.
11. Viết/chạy Java 17 tạo raw paired samples và giải thích giới hạn của một harness thủ công.
12. Hiểu các annotation JMH thiết yếu, cách dùng forks, warmup, parameters và state.
13. Đọc kết quả có độ biến động, nhận diện **sự đảo chiều theo quy mô** mà không bịa speedup cố định.
14. Liên hệ lỗi benchmark với SoA/ECS, SIMD, batch sizing, cache, database queries và các chỉ số P95/P99.
15. Viết báo cáo kết luận có **điều kiện áp dụng**, chứ không khẳng định một cấu trúc luôn nhanh hơn.

## 2. Ba lỗi, ba cơ chế và ba phép kiểm tra

| Lỗi thiết kế thí nghiệm | Kết quả dễ gây hiểu nhầm | Cách kiểm tra |
| --- | --- | --- |
| Dữ liệu quá nhỏ | Vừa cache, không có GC/DRAM pressure, chi phí setup lấn át | Chạy nhiều quy mô qua các ngưỡng working set |
| Thiếu/đặt sai warmup | Trộn JIT startup, class loading, first-touch với steady state | Đo riêng cold path, warmup phù hợp và nhiều JVM forks |
| Sai mẫu truy cập | Quét tuần tự trong khi production đọc ID ngẫu nhiên hoặc ngược lại | Thu/định nghĩa access distribution, test nhiều pattern đại diện |

**Ba lỗi có thể xảy ra cùng lúc.** Ví dụ: benchmark 100 rows, chạy ngay sau startup, dùng vòng lặp tuyến tính trong khi hệ thật xử lý 10 triệu rows bằng random joins. Một số đo duy nhất không thể tách được nguyên nhân.

### 2.1. Từ kết luận tuyệt đối sang kết luận có điều kiện

Không nên viết:

> “SoA luôn nhanh hơn AoS.”

Nên viết:

> “Trên JDK và máy X, với N lớn và kernel chỉ đọc một cột theo thứ tự tuyến tính, SoA có tốc độ khác baseline theo số liệu đã ghi. Hiệu ứng này chưa được xác minh cho truy cập ngẫu nhiên, startup hoặc pipeline có chi phí chuyển đổi.”

Kết luận thứ hai cho biết **phạm vi được kiểm tra** và **nơi không nên ngoại suy**.

### 2.2. Không có kết quả giả định được xem là benchmark thực

Mọi số đo ví dụ trong bài đều được ghi là **giả định minh họa**. Chương trình sẽ in số đo từ môi trường người học chạy; chúng ta không tuyên bố đã đo tốc độ trên một CPU cụ thể.

## 3. Workload là tập dữ liệu *và* hành vi truy cập

Một mô tả chưa đủ:

```text
Có 1 triệu entity.
```

Một mô tả có ích hơn:

```text
N entity:                  1.000.000
Hot fields/entity:         2 trong 10
Truy cập:                  75% sequential scans,
                           20% random by ID,
                            5% updates
Hot-key skew:              top 1% IDs nhận 40% queries
Batch size:                128
Worker count:              4
Data refresh:              mỗi 5 giây
Request mix:               dashboard + compute
Output:                    cùng kết quả theo entity ID
```

Các tỷ lệ là ví dụ. Trên thực tế chúng phải đến từ log/trace hoặc yêu cầu thiết kế, không lấy ngẫu nhiên rồi gọi là production representative.

### 3.1. Những chiều cần ghi

| Chiều | Câu hỏi cần trả lời |
| --- | --- |
| Cardinality | Có bao nhiêu entity và cạnh? |
| Record width | Một entity có những fields gì, kích thước thay đổi không? |
| Working set | Bao nhiêu byte được truy cập trong khoảng thời gian xét? |
| Access pattern | Sequential, random, stride, sparse, joins, graph walk? |
| Field projection | Đọc 1 cột hay toàn bộ record? |
| Read/write ratio | Bao nhiêu đọc, bao nhiêu cập nhật? |
| Temporal locality | Một ID có được đọc lại sớm không? |
| Spatial locality | Những địa chỉ truy cập có nằm gần nhau không? |
| Key skew | Có vài hot IDs nhận phần lớn traffic không? |
| Concurrency | Bao nhiêu worker cùng tranh cache/memory/locks? |
| Data lifetime | Dữ liệu mới mỗi request, mỗi batch hay tồn tại lâu? |
| Cold/warm ratio | Người dùng thực thấy startup hay steady state? |
| Validation/serialization | Có cần encode, join, check contract không? |

Khi thiếu những chiều này, một benchmark có thể rất chính xác về một phép tính **không liên quan tới quyết định thiết kế**.

## 4. Bẫy thứ nhất: dữ liệu quá nhỏ

Giả sử hai phiên bản đọc trường `hotValue`:

```text
AoS:
  Row[] references -> Row objects -> hotValue

SoA:
  int[] hotValues
```

Với N=64, cả hai có thể nằm trong các vùng cache tốc độ cao sau vài lượt quét. Độ trễ do memory hierarchy ở data lớn **không lộ ra đầy đủ**.

Với N=1.000.000, object headers, references, layout alignment và các cột không dùng có thể làm AoS chiếm nhiều bộ nhớ; nhưng mức độ chênh lệch còn phụ thuộc JVM, compressed references, object layout, GC và chính work performed.

### 4.1. Cache hierarchy là nguyên nhân thường gặp, không phải chứng minh

Một CPU hiện đại có nhiều tầng cache và DRAM; giá trị dung lượng/latency cụ thể khác nhau giữa máy. Nếu working set của bài đo vừa L1/L2/LLC, chi phí đọc từ DRAM có thể chưa xuất hiện theo cách production gặp.

Không suy:

```text
N=1000 => chắc chắn L1
N=1000000 => chắc chắn DRAM
```

vì mỗi record có kích thước khác, dữ liệu còn chia sẻ cache với code/OS/worker và access patterns làm tỷ lệ cache misses thay đổi.

### 4.2. Data size và working set khác nhau

Một dataset 10 GiB có thể có working set vài MiB nếu 99% truy vấn dùng cùng tập hot IDs. Ngược lại dataset 50 MiB có thể gây nhiều cache misses nếu truy cập ngẫu nhiên, thiếu locality và nhiều thread tranh chấp.

**Working set** thường được hiểu là tập địa chỉ/page/cache lines được dùng trong một cửa sổ thời gian nhất định. Nó không đồng nghĩa tổng byte của dataset.

### 4.3. Bài đo nhỏ có thể vô tình đo *overhead* thay vì thuật toán

Một kernel 100 ns nhưng:

- Gọi hàm/đồng hồ tốn đáng kể.
- Tạo `Random` mỗi lần.
- Khởi tạo `ArrayList` mỗi lần.
- Tạo index từ source mỗi lần.
- Truy cập logger.
- Tạo thread pool mỗi operation.

Nếu đối tượng nghiên cứu là **kernel trên dữ liệu đã chuẩn bị**, những chi phí setup này sẽ che mất khác biệt. Nếu production thực sự phải làm setup mỗi request, loại setup khỏi end-to-end benchmark lại là một lỗi khác.

### 4.4. Input nhỏ che khuất độ phức tạp thuật toán

Ví dụ:

```text
Algorithm A: O(N), constant factor lớn
Algorithm B: O(N log N), constant factor nhỏ
```

Ở N nhỏ, B có thể thắng; khi N tăng, A có thể thắng. Tương tự, hash join và nested-loop join có thể có điểm giao tùy cardinality/selectivity.

Không định kết luận về asymptotic behavior từ một N duy nhất. Cũng không suy complexity chỉ từ tỷ số thời gian nếu còn JIT/GC/cache effects.

## 5. Mô hình footprint: ước lượng, đừng giả định

Với SoA gồm năm cột `int`:

```text
ids[] 4 bytes/entity
hot[] 4 bytes/entity
a[]   4 bytes/entity
b[]   4 bytes/entity
c[]   4 bytes/entity
```

Dung lượng **payload của các mảng** xấp xỉ:

\[
S_{\text{SoA payload}} = 5 \times 4 \times N = 20N\text{ bytes}
\]

Đây chỉ là payload; còn array headers/alignment/indexes.

Với AoS Java:

```java
record Row(int id, int hot, int a, int b, int c) {}
Row[] rows;
```

Một record object và một phần tử của array references có thể có object headers, padding/alignment và kích thước reference phụ thuộc cấu hình JVM. Không sử dụng công thức bất biến kiểu “AoS = 24N bytes” cho mọi JDK/CPU.

### 5.1. Tính footprint của phần thực sự quét

Nếu kernel chỉ đọc `hot`, lượng **logic data hữu ích** là khoảng \(4N\) byte. Nhưng CPU có thể fetch cả cache lines và AoS còn cần load pointers/metadata; số bytes thực qua cache/bus phụ thuộc layout và truy cập.

Với kernel đọc **tất cả năm fields** của mỗi entity, các cache lines được tải có thể được dùng hiệu quả hơn; lợi ích của SoA có thể nhỏ đi hoặc đổi chiều.

### 5.2. Thử các quy mô qua ngưỡng

Một ma trận khởi đầu:

```text
N = 256
N = 16.384
N = 262.144
N = 1.048.576
```

Các con số là gợi ý để **tạo nhiều working-set regimes**, không khẳng định tương ứng L1/L2/LLC của mọi máy. Trước mỗi thí nghiệm, ước lượng/cập nhật footprint của representation và xác nhận giới hạn RAM/JVM heap.

Không nhất thiết luôn dùng dataset càng lớn càng tốt: nếu production thường chỉ có 200 rows, benchmark 10 triệu rows **cũng sai mẫu**.

## 6. Bẫy thứ hai: thiếu làm nóng JVM

Khi chạy Java, thời gian đầu có thể bao gồm:

- Loading và linking classes.
- Khởi tạo static state.
- Interpreter và tiered compilation/JIT.
- Profile collection cho hot methods.
- Allocation đầu tiên và GC initialization.
- First-touch của pages và TLB/cache.
- CPU frequency/power ramp-up.
- Nạp code/data vào file-system page cache nếu có I/O.

Một phép đo ngay lần đầu:

```java
long start = System.nanoTime();
process(data);
long ns = System.nanoTime() - start;
```

không nhất thiết mô tả tốc độ một JVM đã chạy liên tục.

### 6.1. Phải xác định warmup có đúng mục tiêu không

**Steady-state server:** cần đo sau khi hệ đã đạt trạng thái runtime tương đối ổn định đối với workload đại diện.

**CLI/serverless cold-start:** startup là một phần trải nghiệm; loại class loading/JIT khỏi timing sẽ đo sai.

**Ứng dụng vừa cold vừa warm:** đo hai phân phối hoặc một weighted workload có tỷ lệ cold/warm thực tế. Không gộp thành một số mà mất ngữ nghĩa.

### 6.2. Warmup không phải một con số cố định

Một hướng dẫn kiểu:

```text
Warmup đúng 3 lần là đủ.
```

không đúng cho mọi method. Một workload có nhiều nhánh hiếm, nhiều kích thước và JIT thresholds khác nhau cần warmup được xem xét theo metric, JIT logs, stability hoặc harness chính quy.

Ngược lại, warmup rất lâu có thể làm CPU quá nóng và đánh mất tình trạng runtime mà production thường gặp. **Warmup là một phần thiết kế thí nghiệm**.

### 6.3. Warmup phải dùng workload phù hợp

Nếu đo random access nhưng warmup chỉ thực hiện sequential scans:

```text
warmup: sequential
measure: random
```

thì branch/index access và code paths cần đo có thể chưa được profile đầy đủ. Dùng cùng workload family cho warmup; nếu benchmark nhiều variants, phải xem xét **cross-contamination** và chia forks theo cần thiết.

### 6.4. Warmup không xóa được mọi nhiễu

Ngay sau warmup:

- GC vẫn có thể xảy ra.
- JIT có thể deoptimize hoặc compile thêm.
- CPU có thể thay clock do nhiệt độ.
- OS có thể scheduling/preempt.
- Memory footprint có thể thay đổi.
- Những request hiếm có thể vào đường chưa nóng.

Do đó vẫn cần **nhiều measurement windows**, raw samples, kiểm tra drift và nhiều forks nếu quyết định quan trọng.

## 7. Ba khái niệm “cold” thường bị nhập nhằng

**Cold process:** JVM/process mới khởi động, classes chưa load và JIT chưa nóng.

**Cold cache:** dữ liệu/các cache lines chưa nằm trong CPU caches theo workload. Đây là trạng thái khó tạo ra **chính xác** bằng vài vòng code Java, vì nhiều tầng cache và hoạt động nền.

**Cold storage/page cache:** dữ liệu chưa nằm trong OS page cache hoặc buffer cache liên quan tới I/O, có thể gây disk/network reads.

Ba thứ khác nhau. Khởi động JVM mới không bảo đảm CPU caches trống hoàn toàn. Tạo `byte[]` mới không chứng minh disk cache lạnh. Gọi `System.gc()` không phải lệnh “xóa cache CPU”.

### 7.1. First-touch và NUMA

Trên hệ NUMA, nơi thread đầu tiên chạm và cấp phát pages có thể ảnh hưởng memory locality sau đó. Nếu benchmark khởi tạo data bằng thread A nhưng workload đọc bằng thread B trên node khác, kết quả có thể khác.

Nếu production có thread pinning/NUMA policy, benchmark cần phản ánh; nếu không, ít nhất ghi environment và không suy một kết quả laptop cho mọi server.

### 7.2. Cache flush giả tạo có thể làm workload không thực

Một kỹ thuật là quét một buffer rất lớn giữa các samples để đẩy dữ liệu ra khỏi cache. Nhưng nó cũng tiêu tốn bandwidth, thay CPU frequency/TLB, gây heap/GC effects và **không bảo đảm flush đúng mọi cache line**.

Không áp dụng “flush cache” như nghi thức mặc định. Nếu nghiên cứu cold-cache access, phải mô tả rõ phương pháp và giới hạn.

### 7.3. Warmup của dữ liệu khác warmup của JIT

Một phương pháp có thể chạy code nóng nhưng dùng **dataset mới** cho measurement, hoặc dùng cùng data từ warmup. Hai thiết kế trả lời hai câu hỏi khác:

- Hot code + hot data.
- Hot code + freshly prepared data.

**Phải nói rõ kết luận áp dụng cho cái nào.**

## 8. Bẫy thứ ba: sai mẫu truy cập

Một dataset không tự chứa thông tin về cách CPU chạm vào nó. Cùng `int[] hotValues`, các đường đọc có thể khác nhau:

**Tuần tự:**

```java
for (int i = 0; i < hot.length; i++) {
    sum += hot[i];
}
```

**Hoán vị ngẫu nhiên theo index:**

```java
for (int id : shuffledIndices) {
    sum += hot[id];
}
```

**Theo bước nhảy:**

```java
for (int id : strideIndices) {
    sum += hot[id];
}
```

**Phụ thuộc dữ liệu (*pointer chasing*):**

```java
int cursor = start;
for (int i = 0; i < steps; i++) {
    cursor = next[cursor];
    sum += values[cursor];
}
```

Hai loop đầu có thể nạp trước nhiều vị trí hơn (memory-level parallelism) so với vòng phụ thuộc `next[cursor]` vì địa chỉ lần sau phụ thuộc lần trước. “Random indexed access” và “pointer chasing” **không tương đương**.

### 8.1. Tuần tự

Truy cập liên tiếp thuận lợi cho spatial locality và nhiều cơ chế prefetch của CPU, nhưng hiệu quả thực tùy architecture/JVM/runtime.

Phù hợp để đo:

- Quét cột SoA.
- Vectorizable kernels.
- Export/analytics.
- Duyệt chunks ECS theo entity order.

Không đại diện cho point lookups ngẫu nhiên.

### 8.2. Strided access

Truy cập theo khoảng cách đều:

```text
0, 67, 134, 201, ...
```

Nếu dùng modulo tập N có dạng lũy thừa 2 và stride **lẻ**, có thể tạo một hoán vị chạm đủ mọi index. Nhưng stride 67 có thể tạo cấu trúc prefetch/cache-set khác với random permutation thật.

Cần phân biệt:

- **Stride through all elements**: tổng cuối cùng có thể như sequential khi phép cộng exact.
- **Sparse sampling**: chỉ chạm mỗi K-th element, lượng việc **ít hơn**.
- **Strided working set**: bước nhảy làm footprint các cache lines khác.

Không so “sequential 1 triệu elements” với “stride mỗi 64 elements” nếu stride chỉ đọc 15.625 elements mà vẫn gọi cùng một operation.

### 8.3. Random permutation

Một hoán vị của `[0..N-1]` cho mỗi entity được đọc **đúng một lần** nhưng thứ tự ngẫu nhiên.

Đây là một thí nghiệm kiểm tra locality tốt vì **cùng số phép đọc, cùng dữ liệu**, nhưng vẫn khác production nếu production random with replacement, hot-key skew hoặc mix writes.

### 8.4. Random with replacement

Nếu request chọn ngẫu nhiên một ID mỗi lần:

```text
id = random.nextInt(N)
```

một số ID được đọc nhiều lần, một số không được chạm. Điều này làm temporal locality khác **hoán vị không lặp**.

Để mô phỏng một service có truy vấn ngẫu nhiên, bạn có thể cần một trace gồm ID có lặp theo distribution đo được.

### 8.5. Skew và hot keys

Ví dụ 1% IDs nhận 50% truy vấn, còn 99% IDs chia phần còn lại. Dữ liệu có thể có effective hot working set nhỏ hơn toàn dataset.

Một benchmark uniform random có thể **đánh giá thấp** cache reuse; ngược lại, chỉ dùng một hot key có thể **đánh giá quá cao** hiệu năng so với long tail.

### 8.6. Graph walks và joins

DOP có thể biểu diễn relationships bằng IDs. Một truy vấn:

```text
enrollment -> learner ID -> learner row
           -> course ID -> course row
           -> prerequisite graph
```

có các index lookups và branching. Quét `CourseRow[]` tuần tự không đại diện cho đường này.

Nếu workload chủ yếu graph traversal, benchmark **đường đi qua các cạnh/joins**, không chỉ một field projection.

## 9. “Cùng số record” chưa chắc “cùng công việc”

So hai phiên bản:

```text
A: tính SUM(hot) trên tất cả N entity
B: tra 100 ID trong N entity
```

Với N giống nhau, số thao tác khác nhau. Không thể so ns/op mà chưa định nghĩa `op`.

Đúng hơn, với mỗi access pattern, cả AoS và SoA phải:

- Dùng cùng **dãy ID truy cập**.
- Thực hiện cùng phép biến đổi.
- Có cùng số lần đọc/ghi logic.
- Trả cùng kết quả theo phép so phù hợp.
- Có scope setup và output consumption giống nhau.

### 9.1. Một hoán vị có thể là oracle tốt

Nếu giá trị không âm và tổng dùng `long` không overflow:

```text
sum(hot[i] theo sequential)
=
sum(hot[i] theo shuffled permutation)
```

Điều này giúp kiểm tra hoán vị đã ghé mỗi phần tử **đúng một lần**.

Nhưng với `double`, phép cộng theo thứ tự khác có thể tạo sai số làm tròn khác. Để cô lập **cache/locality** khỏi **numerical reordering**, một bài đo dùng integer exact có thể dễ giải thích hơn.

### 9.2. Không cố lấy một benchmark để kết luận về mọi pattern

Một kết quả hợp lệ có thể là:

```text
Sequential large N: SoA có lợi.
Random ID lookup: hai layout gần nhau.
Full-record scan: AoS có lợi trong một workload khác.
```

Không có mâu thuẫn. **Access pattern là một phần của đặc tả hàm đo**, không phải “noise” để bỏ qua.

## 10. Read/write mix: benchmark chỉ đọc là một nửa câu chuyện

Một hệ không chỉ đọc state. Ví dụ:

```text
90% lookup
5% update progress
5% insert/delete entity
```

Nếu SoA cần:

- Di chuyển cột khi insert.
- Cập nhật `idToSlot` khi sort/swap-remove.
- Copy-on-write nhiều arrays khi publish snapshot.
- Rebuild secondary indexes.
- Phối hợp mutation của nhiều columns.

thì chi phí ghi và snapshot có thể lớn hơn một hot read kernel.

### 10.1. Đo update với cùng invariant

So sánh:

```text
AoS: row.progress++
SoA: progress[i]++
```

không công bằng nếu production còn phải cập nhật enrollment totals và version/transaction. **Đường update nào cũng phải giữ cùng correctness contract**.

### 10.2. Chia đọc/ghi theo thực tế

Nếu production 99% đọc, benchmark read-heavy hợp lý; nếu ingestion batch ghi 70%, chỉ đo sequential reads sẽ không dự báo hệ thật.

Nên ghi operation mix, key distribution và concurrency. Khi thay đổi workload distribution, báo kết quả theo từng scenario thay vì một mean trộn không có nhãn.

## 11. Chú ý khi so AoS và SoA

Một test dễ sai:

```java
record Row(int hot, int cold) {}
Row[] aos;

int[] soaHot;
```

`aos` giữ cả hai fields; `soaHot` chỉ giữ một field. Nếu ứng dụng thật vẫn phải lưu `cold`, SoA benchmark đã **bỏ dữ liệu** và giảm footprint không công bằng.

Trong ví dụ Java của bài, SoA vẫn giữ `id`, `hot`, `coldA`, `coldB`, `coldC` ở các arrays riêng. Kernel chỉ đọc `hot` vì đó là access pattern đang được điều tra. Như vậy **dữ liệu logic đầy đủ vẫn tồn tại**.

### 11.1. AoS Java không giống `struct[]` của C

Một `Row[]` trong Java là array chứa **references tới Row objects**, không phải một vùng memory chứa các records inline theo kiểu native `struct[]` truyền thống.

Với `record Row(...)`, object layout còn chịu JVM implementation. Không suy kết quả Java sang C/C++/Rust chỉ vì đều được gọi “AoS”.

### 11.2. Đừng dùng một dataset khác cho mỗi layout

Sai:

```text
AoS dùng randomSeed=1
SoA dùng randomSeed=2
```

Nếu distribution hoặc value-dependent branches khác, kết luận bị nhiễu.

Tốt hơn:

```text
Generate one canonical logical dataset.
Materialize AoS and SoA from the same values.
Verify field equality.
Benchmark each with same access order.
```

### 11.3. Không gộp conversion cost sai ranh giới

Nếu production nhận AoS rồi convert sang SoA mỗi request, end-to-end candidate phải tính:

```text
conversion + SoA processing
```

Nếu SoA là storage chính và mỗi request quét nhiều lần, đo riêng scan kernel có thể hữu ích. Nhưng không đưa ra kết luận toàn pipeline chỉ từ kernel.

### 11.4. Một layout có thể thắng ở N nhỏ vì lý do không liên quan locality

JIT inlining, loop bounds, branch prediction và cách code viết có thể làm constant factors khác. Khi đo thấy kết quả, dùng profiler hoặc thí nghiệm phụ để kiểm tra **nguyên nhân**, không suy ngay từ tên AoS/SoA.

## 12. Những bẫy microbenchmark khác làm ba lỗi nặng hơn

### 12.1. Dead-code elimination

Sai:

```java
for (int i = 0; i < repeats; i++) {
    calculate(data); // Kết quả không được dùng.
}
```

Nếu compiler chứng minh phép tính không có observable effect, nó có thể bỏ một phần hoặc toàn bộ việc tính.

Trong JMH, có thể return result hoặc dùng `Blackhole` đúng cách. Trong harness thủ công của bài, tổng được đưa vào một `volatile` sink **ngoài measurement window**.

Cách này giảm một số nguy cơ tối ưu hóa nhưng **không bảo đảm code máy thực hiện đúng số phép toán ta hình dung**.

### 12.2. Constant folding

Một loop trên dữ liệu hằng `0` hoặc input biết được ở compile time có thể bị optimizer rút gọn. Dùng input tạo lúc runtime theo seed, nhưng seed cố định **không tự đảm bảo benchmark không bị optimize**.

### 12.3. Đo mỗi operation nhỏ hơn overhead clock

```java
long start = System.nanoTime();
int value = data[index];
long elapsed = System.nanoTime() - start;
```

Một sample như vậy chịu ảnh hưởng lớn của overhead đo và độ phân giải clock.

Đo nhiều operation trong một **measurement window** và chia theo số operation, nhưng **không coi những operation cùng window là các mẫu độc lập**.

### 12.4. Setup bị đặt nhầm trong vòng timing

```java
long start = System.nanoTime();
int[] order = makePermutation(N);
long result = scan(order);
long elapsed = System.nanoTime() - start;
```

Nếu chỉ muốn đo **scan trên một order đã chuẩn bị**, nên tạo order ngoài timing. Nếu production **mỗi request phải tạo order**, hãy đo end-to-end riêng bao gồm bước đó.

### 12.5. Không kiểm tra kết quả

Một phiên bản có thể nhanh vì:

- Bỏ qua 10% phần tử.
- Dùng stale index.
- Không xử lý tail khi N không chia hết SIMD width.
- Không làm đủ validation.
- Overflow rồi mất dữ liệu.
- Dùng cache cũ.
- Không commit kết quả.

**Correctness là cổng trước benchmark**, không phải optional hậu xử lý.

### 12.6. Sai sample units

Một window chạy 1000 scans cho một sample ns/scan. Đó là **một observation cấp window**, không phải 1000 observations độc lập.

Nhiều windows trong một JVM cũng có thể tương quan. Muốn đánh giá run-to-run reproducibility, cần **nhiều JVM forks** và phân tích theo cấp mẫu phù hợp.

## 13. Đặt thí nghiệm như ma trận, không như một cuộc đua

Đề xuất:

| N | Pattern | Warmup/measurement | Câu hỏi |
| ---: | --- | --- | --- |
| 256 | Sequential | Warm | Overhead/JIT ở data nhỏ? |
| 16.384 | Sequential | Warm | Khi dữ liệu vừa/đang cache, tốc độ ra sao? |
| 262.144 | Sequential | Warm | Khi footprint lớn hơn, ranking có đổi? |
| 262.144 | Stride permutation | Warm | Bước nhảy làm locality thay đổi? |
| 262.144 | Random permutation | Warm | Lookup ID khác quét tuyến tính thế nào? |
| 262.144 | Sequential | Cold process | Startup/cold path có khác steady state? |
| 262.144 | Mixed workload | End-to-end | Conversion/update làm thay đổi lợi ích? |

**Những con số N chỉ minh họa.** Tăng/giảm theo RAM, heap và working set trên máy thực. Không giả định 262.144 là “DRAM regime” ở mọi phần cứng.

### 13.1. Chỉ thay một chiều khi cần nguyên nhân

Nếu đồng thời đổi:

```text
N: 256 -> 1.000.000
pattern: sequential -> random
workers: 1 -> 16
JDK: version X -> Y
```

mà speedup đổi, không biết nguyên nhân do đâu.

Tách một chiều khi muốn hiểu causal effect; khi muốn biết hiệu quả tổ hợp, dùng một thiết kế đo các **tương tác** và báo rõ scope.

### 13.2. Không cần nhân tất cả chiều thành vô số ca

Nếu có nhiều kích thước, pattern, số worker, JDK và GC, ma trận đầy đủ có thể quá lớn. Chọn cases đại diện cho:

- Small/hot.
- Typical production.
- Large/cold.
- Skew/high contention.
- Critical tail path.

Sau đó mở rộng ở nơi số liệu cho thấy điểm gãy hoặc bất định cao.

## 14. Quy tắc so sánh có kiểm soát

Để so AoS=A và SoA=B trong một environment:

1. Cùng logical dataset và access order.
2. Cùng N, số lượt quét, phép tính và kết quả.
3. Chuẩn bị dữ liệu trước timing nếu đo kernel.
4. Warmup cả hai paths với workload tương ứng.
5. Chạy **cặp A/B** trong khoảng thời gian gần nhau.
6. Cân bằng thứ tự `AB` và `BA` để giảm order bias.
7. Ghi raw times từng pair, seed, size, pattern.
8. Kiểm tra drift theo thời gian, JIT/GC/thermal effects.
9. Tính ratio cùng chiều (`time_A/time_B`) và phân bố hiệu ứng.
10. Lặp nhiều JVM forks nếu kết luận quan trọng.
11. Đo thêm end-to-end nếu quyết định triển khai phụ thuộc conversion/queue/DB.
12. Chỉ kết luận cho miền workload đã thử.

### 14.1. Vì sao paired measurements?

Nếu cùng một paired block máy nóng hơn một chút, cả A lẫn B có thể chậm. So tỷ số trong block giảm một phần **common-mode noise**, nhưng không xóa hoàn toàn carryover như “A làm nóng cache cho B”.

### 14.2. Tỷ số latency phải có hướng

Định nghĩa:

\[
r_i=\frac{T_{\text{AoS},i}}{T_{\text{SoA},i}}
\]

Với latency, \(r_i>1\) nghĩa là SoA **nhanh hơn trong cặp i**.

Nếu đo throughput thì cần ratio theo chiều ngược thích hợp:

\[
r_i=\frac{\mathrm{throughput}_{\text{SoA},i}}
{\mathrm{throughput}_{\text{AoS},i}}
\]

Không ghi “speedup” mà bỏ đơn vị/mẫu số.

### 14.3. Geometric speedup mô tả nhiều cặp

\[
G = \exp\left(\frac{1}{m}\sum_{i=1}^{m}\ln(r_i)\right)
\]

Công thức này tóm tắt **hiệu ứng nhân trung tâm** của m cặp khi times dương. Nó không tự cung cấp confidence interval hay bằng chứng cho mọi máy. Các cặp trong cùng JVM có thể tương quan.

## 15. Kiểm tra warmup bằng dữ liệu, không bằng niềm tin

Một phép đo có thể in series:

```text
window 0:  800 µs
window 1:  500 µs
window 2:  230 µs
window 3:  210 µs
window 4:  207 µs
window 5:  350 µs
window 6:  208 µs
```

Đây là **chuỗi giả định**. Có thể nhìn thấy giai đoạn giảm, outlier và giai đoạn ổn định tương đối.

Nhưng không được suy từ một chuỗi mẫu rằng JIT đã tối ưu hoàn toàn hoặc mọi nhiễu đã hết.

### 15.1. Warmup và measurement phases phải tách rõ

```text
setup:
    allocate/load data
    generate access order
warmup:
    exercise both kernels
measurement:
    timed windows
post:
    consume result, analyze samples
```

Với benchmark cold-start, setup/startup **phải là một phần scope đo** của thí nghiệm khác, không bị loại vô thức.

### 15.2. Đánh dấu compiler/GC events nếu có

Các công cụ quan sát JDK/JVM như JFR, JIT logs và GC logs có thể giúp giải thích thay đổi hiệu năng. Thu thập quá nhiều diagnostics có thể tăng overhead; nên chạy profiling riêng hoặc ghi rõ instrumentation.

Không được kết luận “window 4 là JIT” chỉ vì nó nhanh hơn window 3 mà chưa có bằng chứng.

### 15.3. Không gọi `System.gc()` trước mỗi sample như một quy tắc

`System.gc()` không nhất thiết thực hiện GC theo cách bạn muốn và có thể tạo workload không giống production. Nếu bạn chủ động nghiên cứu GC-heavy hoặc post-GC state, hãy định nghĩa **thí nghiệm chuyên biệt** và nói rõ giới hạn.

## 16. Chuẩn bị ví dụ Java 17: đo đúng ba chiều

Ta sẽ xây **`SmallDataWarmupPatternDemo.java`** bằng JDK 17, không cần thư viện ngoài.

Dữ liệu logic cho mỗi entity:

```text
Row(id, hot, coldA, coldB, coldC)
```

Có hai layout:

**AoS:** array của các `Row` bất biến (Java record objects).

**SoA:** năm primitive arrays `id[]`, `hot[]`, `coldA[]`, `coldB[]`, `coldC[]`. Các cột lạnh tồn tại đầy đủ dù hot kernel không đọc chúng.

Mẫu truy cập:

1. `SEQUENTIAL`: `i=0..N-1`, truy cập trực tiếp không qua index array.
2. `STRIDE_67`: thứ tự `(i * 67) mod N` cho N là lũy thừa 2, chạm mỗi phần tử đúng một lần.
3. `SHUFFLED`: một hoán vị Fisher–Yates từ seed cố định, chạm mỗi phần tử đúng một lần.

Kernel tính:

```text
sum += hotValue ^ salt
```

bằng `long`, với `hotValue >= 0` và `salt` nhỏ. Kết quả exact không phụ thuộc order trong miền thí nghiệm, giúp so cùng semantics giữa các access patterns.

### 16.1. Các size

```text
256      -> rất nhỏ
16.384   -> trung bình
262.144  -> lớn hơn đáng kể
```

**Đây là các cỡ mẫu minh họa, không phải các ranh giới cache đã được xác minh.** Người học có thể mở rộng lên `1.048.576` hoặc cao hơn khi ngân sách RAM/thời gian cho phép.

### 16.2. Các đường đo

Mỗi cặp A/B:

```text
cùng N
cùng data seed
cùng access order
cùng salt sequence
cùng số lượt quét
cùng kết quả exact
```

Ta ghi thời gian **ns/full scan**, không phải ns/entity. Nếu muốn quy đổi thành ns/entity, chia thêm cho N và ghi rõ việc quy đổi.

### 16.3. Giới hạn mà ví dụ sẽ thẳng thắn công bố

- Dùng một JVM, không có many-fork statistical inference.
- Đo kernel sau setup; không gồm conversion từ AoS sang SoA.
- Không mô phỏng hot-key skew, pointer-chasing phụ thuộc dữ liệu hoặc concurrent writes.
- Warmup là một số cửa sổ có cấu hình, không chứng minh hoàn toàn steady-state.
- Thứ tự A/B cân bằng nhưng có thể còn cache carryover.
- `volatile` sink không bảo đảm loại bỏ mọi compiler optimization.
- Không dùng kết quả để tuyên bố SoA thắng trên production nếu chưa đo workload thật.

**Mục tiêu của chương trình là cho thấy vì sao cả kích thước, warmup và pattern cần được công bố và thử đúng.**

## 17. Chương trình Java 17 hoàn chỉnh

Lưu mã sau thành **`SmallDataWarmupPatternDemo.java`**. Chương trình chỉ dùng JDK 17 trở lên.

```java
import java.lang.management.ManagementFactory;
import java.util.Arrays;
import java.util.Locale;
import java.util.SplittableRandom;

public final class SmallDataWarmupPatternDemo {
    private SmallDataWarmupPatternDemo() {}

    private static final long SEED = 20261213L;

    private static final int[] SIZES = {
            256, 16_384, 262_144
    };

    private static final int WARMUP_WINDOWS = 6;
    private static final int PAIRED_BLOCKS = 12;

    // Kết quả có đường sử dụng quan sát được.
    // Không khẳng định volatile một mình đã ngăn
    // được mọi dạng compiler optimization.
    private static volatile long observed;

    private enum Pattern {
        SEQUENTIAL,
        STRIDE_67,
        SHUFFLED
    }

    // AoS: mỗi Row là một Java object.
    private record Row(
            int id,
            int hot,
            int coldA,
            int coldB,
            int coldC
    ) {}

    // SoA chứa ĐẦY ĐỦ các trường logic.
    // Những cột lạnh không được scan trong kernel.
    private record Dataset(
            Row[] aos,
            int[] ids,
            int[] hot,
            int[] coldA,
            int[] coldB,
            int[] coldC,
            int[] strideOrder,
            int[] shuffledOrder
    ) {}

    private record Summary(
            double medianA,
            double medianB,
            double geometricSpeedup,
            double minimumSpeedup,
            double maximumSpeedup
    ) {}

    private static void check(
            boolean condition, String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static Dataset build(
            int n, long seed
    ) {
        // Các trường hợp mẫu đều là lũy thừa 2,
        // để stride=67 (số lẻ) thăm đủ n vị trí.
        if (n <= 0 || Integer.bitCount(n) != 1) {
            throw new IllegalArgumentException(
                    "n phải là lũy thừa của hai"
            );
        }

        Row[] aos = new Row[n];
        int[] ids = new int[n];
        int[] hot = new int[n];
        int[] coldA = new int[n];
        int[] coldB = new int[n];
        int[] coldC = new int[n];

        SplittableRandom random =
                new SplittableRandom(seed);

        for (int i = 0; i < n; i++) {
            int v = random.nextInt(1_000_000);
            int a = random.nextInt();
            int b = random.nextInt();
            int c = random.nextInt();

            ids[i] = i;
            hot[i] = v;
            coldA[i] = a;
            coldB[i] = b;
            coldC[i] = c;

            aos[i] = new Row(i, v, a, b, c);
        }

        int[] stride = new int[n];
        int[] shuffled = new int[n];

        for (int i = 0; i < n; i++) {
            // Với n = 2^k, phép & tương ứng
            // modulo n cho số không âm.
            stride[i] = (int) (
                    ((long) i * 67L) & (n - 1L)
            );

            shuffled[i] = i;
        }

        SplittableRandom orderRandom =
                new SplittableRandom(seed ^ 0x5A5A5A5AL);

        // Fisher-Yates: một hoán vị thật sự,
        // không phải random with replacement.
        for (int i = n - 1; i > 0; i--) {
            int j = orderRandom.nextInt(i + 1);

            int temp = shuffled[i];
            shuffled[i] = shuffled[j];
            shuffled[j] = temp;
        }

        return new Dataset(
                aos,
                ids, hot, coldA, coldB, coldC,
                stride, shuffled
        );
    }

    private static int[] indices(
            Dataset data, Pattern pattern
    ) {
        return switch (pattern) {
            case SEQUENTIAL -> null;
            case STRIDE_67 -> data.strideOrder();
            case SHUFFLED -> data.shuffledOrder();
        };
    }

    private static void verifyPermutation(
            int[] order, int n
    ) {
        check(order.length == n, "Sai length");

        boolean[] visited = new boolean[n];

        for (int index : order) {
            check(
                    index >= 0 && index < n,
                    "Index ngoài miền"
            );
            check(
                    !visited[index],
                    "Hoán vị chứa index trùng"
            );
            visited[index] = true;
        }

        for (boolean flag : visited) {
            check(flag, "Thiếu index");
        }
    }

    private static long scanAos(
            Row[] rows,
            int[] order,
            int salt
    ) {
        long sum = 0L;

        if (order == null) {
            // Không tải thêm index array cho
            // sequential access.
            for (Row row : rows) {
                sum += (row.hot() ^ salt);
            }
        } else {
            for (int index : order) {
                sum += (rows[index].hot() ^ salt);
            }
        }

        return sum;
    }

    private static long scanSoa(
            int[] hot,
            int[] order,
            int salt
    ) {
        long sum = 0L;

        if (order == null) {
            for (int value : hot) {
                sum += (value ^ salt);
            }
        } else {
            for (int index : order) {
                sum += (hot[index] ^ salt);
            }
        }

        return sum;
    }

    // Cố tình kiểm tra đúng dữ liệu trước timing.
    private static void verify(Dataset data) {
        int n = data.aos().length;

        check(
                data.ids().length == n
                && data.hot().length == n
                && data.coldA().length == n
                && data.coldB().length == n
                && data.coldC().length == n,
                "Các cột SoA không đồng bộ độ dài"
        );

        for (int i = 0; i < n; i++) {
            Row row = data.aos()[i];

            check(
                    row.id() == data.ids()[i],
                    "Sai id-to-index"
            );
            check(
                    row.hot() == data.hot()[i]
                    && row.coldA() == data.coldA()[i]
                    && row.coldB() == data.coldB()[i]
                    && row.coldC() == data.coldC()[i],
                    "AoS và SoA chứa dữ liệu khác nhau"
            );
        }

        verifyPermutation(data.strideOrder(), n);
        verifyPermutation(data.shuffledOrder(), n);

        for (int salt = 0; salt < 8; salt++) {
            long expected = 0L;

            for (int value : data.hot()) {
                expected += (value ^ salt);
            }

            for (Pattern pattern : Pattern.values()) {
                int[] order = indices(data, pattern);

                long fromAos = scanAos(
                        data.aos(), order, salt
                );

                long fromSoa = scanSoa(
                        data.hot(), order, salt
                );

                check(
                        fromAos == expected,
                        "AoS không đúng oracle"
                );
                check(
                        fromSoa == expected,
                        "SoA không đúng oracle"
                );
            }
        }
    }

    private static int repeatsFor(int n) {
        // Cố gắng có đủ việc trong mỗi window
        // nhưng tránh lặp quá nhiều ở n lớn.
        return Math.max(
                4,
                Math.min(512, 1_048_576 / n)
        );
    }

    private static double measure(
            Dataset data,
            Pattern pattern,
            boolean useAos,
            int repetitions
    ) {
        if (repetitions <= 0) {
            throw new IllegalArgumentException(
                    "repetitions phải dương"
            );
        }

        int[] order = indices(data, pattern);

        long result = 0L;
        long start = System.nanoTime();

        if (useAos) {
            for (int i = 0; i < repetitions; i++) {
                result += scanAos(
                        data.aos(), order, i & 7
                );
            }
        } else {
            for (int i = 0; i < repetitions; i++) {
                result += scanSoa(
                        data.hot(), order, i & 7
                );
            }
        }

        long elapsed = System.nanoTime() - start;

        // Không tính phần ghi sink vào timing.
        observed = result;

        check(elapsed > 0, "Clock window không hợp lệ");

        return (double) elapsed / repetitions;
    }

    private static boolean[] balancedAFirst(
            int blocks, long seed
    ) {
        if (blocks < 2 || blocks % 2 != 0) {
            throw new IllegalArgumentException(
                    "blocks phải chẵn và >= 2"
            );
        }

        boolean[] aosFirst = new boolean[blocks];

        for (int i = 0; i < blocks / 2; i++) {
            aosFirst[i] = true;
        }

        SplittableRandom random =
                new SplittableRandom(seed);

        for (int i = blocks - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);
            boolean temp = aosFirst[i];
            aosFirst[i] = aosFirst[j];
            aosFirst[j] = temp;
        }

        return aosFirst;
    }

    private static double median(double[] values) {
        if (values.length == 0) {
            throw new IllegalArgumentException(
                    "Không có sample"
            );
        }

        double[] sorted = values.clone();
        Arrays.sort(sorted);

        int middle = sorted.length / 2;

        return sorted.length % 2 == 0
                ? (sorted[middle - 1] + sorted[middle]) / 2
                : sorted[middle];
    }

    private static Summary summarize(
            double[] aos,
            double[] soa
    ) {
        check(
                aos.length == soa.length
                && aos.length > 0,
                "Sai số cặp"
        );

        double sumLogs = 0.0;
        double minRatio = Double.POSITIVE_INFINITY;
        double maxRatio = Double.NEGATIVE_INFINITY;

        for (int i = 0; i < aos.length; i++) {
            check(
                    Double.isFinite(aos[i])
                    && Double.isFinite(soa[i])
                    && aos[i] > 0.0
                    && soa[i] > 0.0,
                    "Elapsed times không hợp lệ"
            );

            double ratio = aos[i] / soa[i];
            sumLogs += Math.log(ratio);

            minRatio = Math.min(minRatio, ratio);
            maxRatio = Math.max(maxRatio, ratio);
        }

        return new Summary(
                median(aos),
                median(soa),
                Math.exp(sumLogs / aos.length),
                minRatio,
                maxRatio
        );
    }

    private static void runCase(
            Dataset data,
            Pattern pattern,
            int repetitions
    ) {
        int n = data.aos().length;

        // Warmup hai đường với cùng pattern,
        // không tính vào mẫu đo.
        for (int w = 0; w < WARMUP_WINDOWS; w++) {
            measure(data, pattern, true, repetitions);
            measure(data, pattern, false, repetitions);
        }

        boolean[] aosFirst = balancedAFirst(
                PAIRED_BLOCKS,
                SEED + (long) n * 31L
                        + (long) pattern.ordinal()
                                * 1_000_003L
        );

        double[] aosNs = new double[PAIRED_BLOCKS];
        double[] soaNs = new double[PAIRED_BLOCKS];

        for (int block = 0;
                block < PAIRED_BLOCKS; block++) {
            if (aosFirst[block]) {
                aosNs[block] = measure(
                        data, pattern, true, repetitions
                );
                soaNs[block] = measure(
                        data, pattern, false, repetitions
                );
            } else {
                soaNs[block] = measure(
                        data, pattern, false, repetitions
                );
                aosNs[block] = measure(
                        data, pattern, true, repetitions
                );
            }

            System.out.printf(
                    Locale.ROOT,
                    "RAW,%d,%s,%d,%s,%.3f,%.3f%n",
                    n,
                    pattern,
                    block,
                    aosFirst[block] ? "AB" : "BA",
                    aosNs[block],
                    soaNs[block]
            );
        }

        Summary summary = summarize(aosNs, soaNs);

        System.out.printf(
                Locale.ROOT,
                "SUMMARY,n=%d,pattern=%s,repeats=%d,"
                + "medianAoS=%.3f ns/full-scan,"
                + "medianSoA=%.3f ns/full-scan,"
                + "geometricSpeedup=%.4fx,"
                + "minPair=%.4fx,maxPair=%.4fx%n",
                n,
                pattern,
                repetitions,
                summary.medianA(),
                summary.medianB(),
                summary.geometricSpeedup(),
                summary.minimumSpeedup(),
                summary.maximumSpeedup()
        );
    }

    public static void main(String[] args) {
        System.out.println(
                "RAW,n,pattern,block,order,"
                + "aos_ns_per_full_scan,"
                + "soa_ns_per_full_scan"
        );

        for (int n : SIZES) {
            Dataset data = build(n, SEED + n);

            // Gồm cả cold columns và order arrays.
            // Vẫn được giữ trong memory ở cả hai layout:
            // có thể ảnh hưởng cache competition.
            verify(data);

            int repetitions = repeatsFor(n);

            for (Pattern pattern : Pattern.values()) {
                runCase(data, pattern, repetitions);
            }
        }

        System.out.println(
                "java=" + System.getProperty(
                        "java.version"
                )
                + ",vm=" + System.getProperty(
                        "java.vm.name"
                )
                + ",os=" + System.getProperty(
                        "os.name"
                )
                + ",cpus="
                + Runtime.getRuntime()
                        .availableProcessors()
        );

        System.out.println(
                "jvmFlags="
                + ManagementFactory.getRuntimeMXBean()
                        .getInputArguments()
        );

        System.out.println("seed=" + SEED);
        System.out.println("observed=" + observed);
        System.out.println(
                "Kernel correctness and pattern checks: passed"
        );
    }
}
```

## 18. Chạy và đọc kết quả chương trình

Biên dịch và chạy với JDK 17 trở lên:

```bash
javac SmallDataWarmupPatternDemo.java
java SmallDataWarmupPatternDemo
```

Chương trình sẽ in các dòng có dạng:

```text
RAW,n,pattern,block,order,aos_ns_per_full_scan,soa_ns_per_full_scan
RAW,256,SEQUENTIAL,0,AB,...,...
RAW,256,SEQUENTIAL,1,BA,...,...
...
SUMMARY,n=256,pattern=SEQUENTIAL,repeats=512,medianAoS=... ns/full-scan,medianSoA=... ns/full-scan,geometricSpeedup=...x,minPair=...x,maxPair=...x
...
java=...,vm=...,os=...,cpus=...
jvmFlags=[...]
seed=20261213
observed=...
Kernel correctness and pattern checks: passed
```

Dấu `...` là những giá trị phải được **đo trên máy chạy**, không phải kết quả dự kiến đã được chứng thực.

### 18.1. Các kết quả phải đọc theo tổ hợp `(N, pattern)`

Bảng diễn giải:

| Tổ hợp | Câu hỏi | Không được suy ngay |
| --- | --- | --- |
| `256, SEQUENTIAL` | Đường quét nhỏ diễn ra thế nào? | “Layout này tốt với mọi N” |
| `16384, SEQUENTIAL` | Khi working set tăng, điều gì đổi? | “Đã chắc vượt L2 cache” |
| `262144, SEQUENTIAL` | Quét data lớn hơn khác bao nhiêu? | “Đã đo đúng production” |
| `262144, STRIDE_67` | Duyệt lệch địa chỉ có ảnh hưởng? | “Tương đương random lookups” |
| `262144, SHUFFLED` | Random permutation ảnh hưởng thế nào? | “Tương đương Zipf hot-key queries” |

### 18.2. Quy tắc tính speedup

Mỗi cặp:

```text
AoS time = A_i
SoA time = B_i
ratio = A_i / B_i
```

- `ratio > 1`: SoA nhanh hơn AoS trong cặp đó.
- `ratio < 1`: AoS nhanh hơn SoA trong cặp đó.
- `ratio ≈ 1`: hiệu ứng nhỏ so với tỷ lệ thời gian; cần xét biến động.

**Geometric mean** được tính trên các paired ratios, không phải tỷ lệ giữa hai median in ra. Hai cách tóm tắt phục vụ những câu hỏi khác và có thể không trùng.

### 18.3. Vì sao cùng `salt` qua hai layout?

Mỗi scan của hai layout xử lý cùng biểu thức:

```text
hotValue XOR salt
```

và dùng `long` để cộng các giá trị không âm trong miền mẫu. `salt` thay từ 0 đến 7 theo lượt quét, giúp tránh một số tình huống compiler chỉ thấy một kết quả bất biến.

Việc dùng phép cộng số nguyên thay `double` ở đây giúp cô lập **thứ tự truy cập và layout** khỏi sai khác floating-point reduction order. Nó **không chứng minh** rằng kernel floating-point thực tế sẽ có cùng ranking.

### 18.4. Vì sao kiểm tra hoán vị?

Hai arrays `strideOrder` và `shuffledOrder` phải là những hoán vị đầy đủ `[0,N-1]`. Nếu thiếu index hoặc đọc trùng, tổng có thể khác baseline; phép đo không còn cùng lượng công việc.

`verifyPermutation` dùng `boolean[] visited` và chạy **ngoài timing**. Nếu workload thật phải validate mọi request, cần benchmark **pipeline có validation** ở một phép đo riêng.

### 18.5. Vì sao giữ các cột lạnh?

AoS có năm trường cho mỗi entity. Để không so một representation giữ đầy đủ state với một representation đã bỏ dữ liệu, SoA cũng có năm arrays.

Chúng ta cố ý chỉ quét một hot field trong timed kernel vì đang kiểm tra **field projection**. Nhưng cả hai layouts cùng nằm trong memory của process; điều này tạo **cache competition và retained memory** không giống một deployment chỉ dùng một layout. Đó là một hạn chế được công bố, không nên bỏ qua.

### 18.6. Vì sao `STRIDE_67` không phải random?

Với `N=2^k` và 67 lẻ, thứ tự:

```text
(i * 67) mod N
```

là một hoán vị: mọi index được thăm đúng một lần. Tuy nhiên nó có cấu trúc toán học khác hoán vị ngẫu nhiên và khác truy cập pointer-chasing phụ thuộc dữ liệu.

Dùng ba patterns không phải để tuyên bố đã bao phủ mọi workload, mà để **làm lộ nguy cơ kết luận từ một kiểu truy cập duy nhất**.

### 18.7. Những chỗ dễ gây hiểu nhầm của harness

1. `WARMUP_WINDOWS=6` là một thiết kế học tập; không tự chứng minh JIT đã steady-state.
2. `PAIRED_BLOCKS=12` đều nằm trong một JVM; đây không phải 12 thí nghiệm độc lập trên 12 máy.
3. `repeatsFor(N)` làm số scan/window khác theo size; vì vậy **mỗi window có lượng việc xấp xỉ khác nhau nhưng đã chuẩn hóa ns/full-scan**. Không so raw window elapsed mà không chuẩn hóa.
4. `System.nanoTime()` có overhead, resolution và chịu nhiễu scheduler.
5. Các results có thể chịu GC và JIT dù đã warmup.
6. Thứ tự các patterns chạy theo enum; có thể có drift/carryover giữa các patterns.
7. Giữ AoS và SoA cùng lúc có thể làm cache pressure tăng.
8. `volatile` sink không bảo đảm compiler thực hiện code chính xác như source.
9. Mẫu N lớn nhất vẫn có thể không vượt working set của production.
10. Test chỉ đọc hot field; nếu production đọc tất cả fields, kết quả không áp dụng trực tiếp.

**Chương trình dùng để phát hiện sai lầm về phương pháp**, không phải bộ benchmark thay thế JMH/profiler/end-to-end load test.

## 19. Đừng rút kết luận từ một lần chạy

Tình huống giả định:

```text
run 1:
  N=256, sequential: AoS nhanh hơn 8%
  N=262144, sequential: SoA nhanh hơn 24%

run 2:
  N=256, sequential: SoA nhanh hơn 3%
  N=262144, sequential: SoA nhanh hơn 18%
```

Không có dữ liệu thực nào được tuyên bố ở đây; mục đích là **minh họa sự thay đổi kết luận**.

### 19.1. Khi thấy ranking đảo chiều

Đừng vội kết luận benchmark bị lỗi. Hỏi:

- Working set có vượt cache-level boundary không?
- Chi phí pointer chasing của AoS có tăng?
- Cả hai layout có cùng số reads và cùng output không?
- Cold/JIT phases có bị trộn?
- GC/CPU frequency có khác?
- Có outlier trong paired blocks không?
- Có sự khác biệt do indexed vs sequential dispatch không?
- Các input distribution có giống nhau không?

Sau đó thiết kế **thí nghiệm phụ** thay một yếu tố.

### 19.2. Khi kết quả gần nhau

Nếu paired ratios nằm quanh `1.00x` và thay đổi hướng, có thể hiệu ứng nhỏ hơn noise hoặc hai kernels thật sự có tốc độ gần nhau trong workload đó.

Cần nhiều forks/measurement time, kiểm tra đúng scope và đặt **ngưỡng cải thiện có ý nghĩa**. Không tuyên bố tương đương chỉ vì chưa tìm thấy khác biệt.

### 19.3. Khi kết quả rất đẹp

Một speedup 10x từ một thay đổi layout có thể là thực, nhưng cũng có thể do:

- Candidate đọc ít phần tử hơn.
- Kết quả bị tối ưu hóa bỏ.
- Baseline bao gồm conversion/I/O, candidate không.
- Một variant rơi vào slow-path do exception.
- Cache mới nóng và baseline chạy cold.
- Một implementation được đo qua debug logging.
- Dữ liệu đã được precomputed ở candidate.

**Speedup càng lớn càng cần xác minh rằng công việc thật sự tương đương.**

## 20. Đo cold start và steady state như hai phép thử riêng

Harness ở mục 17 cố tình đo sau warmup. Nếu ứng dụng thật là batch process ngắn, cần một bài đo khác cho process startup:

```text
Repeat several times:
  start fresh JVM
  initialize dataset
  execute command once
  produce observable output
  exit process
Measure wall-clock duration for entire run.
```

Không gọi các lần đo trong cùng JVM là cold process.

### 20.1. Định nghĩa cold-start scope

Có thể đo:

**Process cold start:** launch JVM → first useful result.

**First query:** process đã chạy, dataset chưa load, query đầu tiên bao gồm setup.

**First access after inactivity:** JIT có thể vẫn nóng nhưng caches/pages khác.

**Warm steady-state:** service đã hoạt động và xử lý workload liên tục.

Mỗi metric cần một tên riêng trong report; không gọi chung là `latency`.

### 20.2. Nếu một request khởi tạo data mỗi lần

Tránh chuyển dữ liệu sang global singleton giữa benchmark mà production không có. Một cache hoặc warm data mới được tạo trong candidate **thay đổi ngữ nghĩa tài nguyên/scope** và có thể làm so sánh không công bằng.

### 20.3. Startup và peak memory

Một bản SoA có thể nhanh khi đã được nạp nhưng chậm lúc build indexes. Đo:

```text
process start
classload/JIT
source load
transform to SoA
index build
first response
```

cùng peak memory/RSS nếu quyết định triển khai phụ thuộc memory budget.

## 21. JMH: đo JVM đúng cơ chế hơn

Để có microbenchmark nghiêm túc, **Java Microbenchmark Harness (JMH)** thường phù hợp hơn harness tự viết. Nó cung cấp quy trình warmup, measurement, JVM forks, tham số và output.

JMH không tự lựa chọn workload đại diện và không tự kết luận nguyên nhân. Việc viết JMH nhưng chỉ dùng N=16 và một pattern vẫn phạm đúng ba bẫy của bài.

### 21.1. Ví dụ JMH có tham số kích thước và mẫu truy cập

Mã sau là **ví dụ cần thư viện ngoài JDK**: JMH Core và annotation processor tương thích, đặt trong một dự án đã cấu hình Maven/Gradle theo hướng dẫn JMH. Chỉ gọi `javac` trên file này mà không có JMH dependencies sẽ không biên dịch.

```java
package demo;

import java.util.SplittableRandom;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 10, time = 1)
@Fork(3)
public class AccessPatternJmh {
    @Param({"256", "16384", "262144"})
    public int n;

    @Param({"SEQUENTIAL", "SHUFFLED"})
    public String pattern;

    private record Row(
            int hot, int coldA, int coldB
    ) {}

    private Row[] rows;
    private int[] hot;
    private int[] order;

    @Setup(Level.Trial)
    public void setup() {
        SplittableRandom random =
                new SplittableRandom(20261213L + n);

        rows = new Row[n];
        hot = new int[n];
        order = new int[n];

        for (int i = 0; i < n; i++) {
            int value = random.nextInt(1_000_000);
            int a = random.nextInt();
            int b = random.nextInt();

            rows[i] = new Row(value, a, b);
            hot[i] = value;
            order[i] = i;
        }

        if (pattern.equals("SHUFFLED")) {
            SplittableRandom indexRandom =
                    new SplittableRandom(
                            20261213L + n * 37L
                    );

            for (int i = n - 1; i > 0; i--) {
                int j = indexRandom.nextInt(i + 1);
                int temp = order[i];
                order[i] = order[j];
                order[j] = temp;
            }
        } else if (!pattern.equals("SEQUENTIAL")) {
            throw new IllegalArgumentException(
                    "Unknown pattern"
            );
        }
    }

    @Benchmark
    public long aos() {
        long sum = 0L;

        if (pattern.equals("SEQUENTIAL")) {
            for (Row row : rows) {
                sum += row.hot();
            }
        } else {
            for (int i : order) {
                sum += rows[i].hot();
            }
        }

        return sum;
    }

    @Benchmark
    public long soa() {
        long sum = 0L;

        if (pattern.equals("SEQUENTIAL")) {
            for (int v : hot) {
                sum += v;
            }
        } else {
            for (int i : order) {
                sum += hot[i];
            }
        }

        return sum;
    }
}
```

### 21.2. Những điều cần hiểu khi dùng JMH

- Mỗi JMH operation trong ví dụ là **một lần quét đủ N phần tử**.
- `@Setup(Level.Trial)` loại dữ liệu preparation khỏi timing; nếu cần đo data build/conversion thì phải thiết kế benchmark khác.
- `@Param` tạo nhiều ca đo: **size và pattern phải được xem là một phần kết quả**.
- `@Fork(3)` tạo các JVM forks cho thí nghiệm JMH; chúng chưa đủ để ngoại suy sang mọi máy/JDK.
- `@Warmup` giúp giảm trộn giai đoạn runtime, nhưng số iteration phải phù hợp workload.
- Trả về `long` giúp harness dùng kết quả, thay vì một vòng tính toán bị bỏ.
- `@State(Scope.Thread)` tránh shared mutable state giữa benchmark threads trong ví dụ này; nếu muốn đo contention thực, phải dùng thiết kế state khác.
- Đo `AverageTime` không tương đương đo P99 request latency của service.

### 21.3. Một điểm chưa công bằng nếu chỉ dùng JMH này

Ví dụ JMH chỉ giữ `Row.hot`, `coldA`, `coldB` và array `hot[]`. Trong production, SoA có thể còn lưu các cold columns. Vì vậy **nếu muốn so footprint đầy đủ**, hãy thêm những cột cold tương ứng hoặc đo memory/GC riêng. Chương trình standalone mục 17 đã giữ đủ 5 cột để nhấn mạnh nguyên tắc này.

### 21.4. JMH không tự tạo cặp AB/BA

Hai benchmark methods có thể chạy ở các forks/trial khác nhau theo runner configuration. Chúng không mặc nhiên là **paired samples** như trong chương trình minh họa.

Khi cần suy luận thống kê về speedup, chọn đúng cấp mẫu và thiết kế đối chiếu; không lấy tất cả iteration samples như những lần tái lập độc lập.

## 22. Khi JMH đúng mà câu hỏi vẫn sai

Có thể cấu hình:

```text
5 JVM forks
10 warmup iterations
20 measurement iterations
N = 32
pattern = sequential
```

và nhận kết quả rất ổn định. Nhưng nếu production có 3 triệu entities và random ID joins, phép đo vẫn **không đại diện**.

**Độ ổn định của một phép đo sai workload chỉ giúp ta tự tin hơn vào một con số không liên quan.**

### 22.1. External validity

Hỏi:

- Workload được chọn có giống traffic thật?
- Dataset size/distribution có giống?
- Cách truy cập có giống?
- Hot/cold ratio có giống?
- JDK/GC/CPU/concurrency có giống?
- Production có data conversion/serialization/DB?
- Operation có cùng correctness semantics?

Một kết quả micro chỉ có hiệu lực với **các điều kiện nó thật sự đo**. Muốn quyết định kiến trúc, cần kiểm tra ảnh hưởng ở cấp pipeline.

## 23. Tách data preparation, index build và query

Một pipeline có thể:

```text
load object graph
    |
    v
normalize IDs
    |
    v
build SoA/indexes
    |
    v
compute 20 scans
    |
    v
serialize result
```

Đo riêng từng giai đoạn:

```text
T_load
T_normalize
T_build
T_compute
T_serialize
```

Tổng end-to-end **không luôn bằng cộng các mean** nếu phases chồng lấn/pipeline/concurrency; với công việc tuần tự hoàn toàn, tổng elapsed theo một execution có thể xấp xỉ tổng các phases.

### 23.1. Điểm hòa vốn chuyển layout

Giả sử số liệu **minh họa**:

```text
AoS scan:               5 ms/lượt
SoA scan:               2 ms/lượt
AoS -> SoA conversion: 18 ms
```

Nếu cùng data được quét K lần:

\[
T_A(K)=5K
\]

\[
T_B(K)=18+2K
\]

SoA thắng khi:

\[
18+2K<5K \Rightarrow K>6
\]

Tức từ **7 lượt scan** theo mô hình đơn giản này. Nếu thực tế chỉ dùng một scan/request, việc bỏ conversion khỏi benchmark làm kết luận sai.

### 23.2. Nếu SoA là nguồn lưu trữ chính

Khi data được sinh/nạp trực tiếp vào SoA và dùng nhiều lần, conversion từ AoS có thể không tồn tại trong path. Trong thiết kế ấy, kernel benchmark có liên quan hơn. Cần kiểm tra chi phí cập nhật, snapshots, indexes và API serialization.

### 23.3. Nếu data có vòng đời ngắn

Một batch mới được tạo rồi xử lý một lần có thể không thu hồi được chi phí convert. Đo full batch processing với dữ liệu mới theo đúng phân bố, không chỉ hot data được scan lặp hàng nghìn lần.

## 24. Lấy mẫu truy cập từ production một cách có trách nhiệm

Nếu không biết pattern thật, không thể chỉ đoán từ tên API. Nên thu thập những chỉ số **tổng hợp và không nhạy cảm** khi có quyền:

```text
N entities ở từng phiên làm việc
number of distinct IDs touched / time window
sequential-run lengths
random point lookups / request
hot-key concentration
read/write ratio
field projection
batch sizes và bytes/batch
query selectivity
concurrency và queue depth
cold-start frequency
```

### 24.1. Phân phối quan trọng hơn một giá trị trung bình

Nếu kích thước requests là:

```text
P50:   20 entities
P95:  800 entities
P99: 8000 entities
```

một benchmark chỉ đo N=100 có thể phản ánh gần median nhưng bỏ qua tail. Khi P99 liên quan SLA, test cần có workload cỡ lớn và phân bố đúng.

Các số chỉ là **ví dụ minh họa**, không phải dữ liệu lấy từ một hệ thật.

### 24.2. Trace replay

Một phương pháp:

1. Lấy trace đã **ẩn danh và có quyền sử dụng** hoặc chỉ giữ IDs giả được ánh xạ.
2. Ghi sequence truy cập theo khoảng thời gian.
3. Ghi các operation types/weights.
4. Tái tạo một snapshot logic cùng cardinality và distribution.
5. Replay trace trên các representations.
6. Kiểm tra output và số operation được phục vụ.
7. Lặp ở nhiều mức tải.

Trace replay có thể gần thực tế hơn uniform-random test, nhưng vẫn phải giữ timing, hot/cold state và concurrency nếu chúng ảnh hưởng kết quả.

### 24.3. Privacy và bảo mật của traces

Không xuất thẳng học viên ID, token hoặc nội dung riêng tư vào thư mục benchmark. Có thể dùng thống kê tổng hợp, synthetic distribution hoặc pseudonymization phù hợp; cách tái tạo cần không làm lộ identities hoặc khóa bí mật.

Nếu buộc lưu raw trace để điều tra, dùng access control, retention và audit đúng quy định.

### 24.4. Khi không có telemetry

Viết rõ assumption:

```text
Assumption A:
  80% sequential scans.

Assumption B:
  80% random ID lookup.

Assumption C:
  95% operations trên 1% hot keys.
```

Chạy ba scenarios rồi báo độ nhạy của kết luận. Đó là cách trung thực hơn việc chọn một pattern và gọi nó là production.

## 25. Sai mẫu truy cập trong database và index

Tư duy DOP không dừng ở arrays trong JVM. Một migration từ object graph sang ID-keyed records có thể đổi pattern từ:

```text
course.lessons (references đã có)
```

thành:

```text
SELECT lesson WHERE course_id = ?
```

Nếu benchmark chỉ chạy **point lookup theo primary key** nhưng production phải lấy tất cả lessons theo course và sort position, nó đang đo sai query.

### 25.1. Bốn access patterns trong storage

**Point lookup:**

```sql
SELECT *
FROM lessons
WHERE lesson_id = :id;
```

**Range/ordered lookup:**

```sql
SELECT *
FROM lessons
WHERE course_id = :course_id
ORDER BY position;
```

**Aggregate scan:**

```sql
SELECT course_id, COUNT(*)
FROM lessons
GROUP BY course_id;
```

**Join:**

```sql
SELECT e.learner_id, c.title
FROM enrollments e
JOIN courses c ON c.course_id = e.course_id
WHERE e.learner_id = :learner_id;
```

Các truy vấn có **index/selectivity/IO patterns khác nhau**. Một schema/index thắng truy vấn thứ nhất chưa chắc thắng ba truy vấn còn lại.

### 25.2. Cache của database cũng có cold/warm state

Một query lặp cùng ID nhiều lần có thể trở nên rất nhanh vì:

- Index/data pages đã trong buffer pool.
- OS page cache nóng.
- Query plan hoặc prepared statement reuse.
- Connection pool đã khởi tạo.

Nếu production truy vấn hàng triệu IDs khác nhau, lặp một ID không phải workload đại diện.

### 25.3. Data cardinality và query plan

Một optimizer có thể chọn plan khác giữa 100 rows và 100 triệu rows:

```text
full scan
index seek
hash join
nested-loop join
sort
aggregate
```

Vì vậy benchmark database với 100 rows không chỉ thiếu cache pressure; nó có thể **đo một thuật toán truy vấn khác**. Khi cần giải thích, kiểm tra execution plan trên environment được đo thay vì đoán.

### 25.4. Benchmark không được vô tình đổi consistency

Nếu baseline đọc từ database primary nhưng candidate đọc cache trễ, kết quả nhanh hơn có thể đi cùng **freshness contract yếu hơn**.

Trước khi so latency, kiểm tra:

- Cùng dataset version hợp lệ.
- Cùng authorization/tenant filters.
- Cùng result set.
- Cùng sort/pagination semantics.
- Cùng consistency requirement.

**Nhanh hơn nhưng trả dữ liệu cũ không phải một tối ưu tương đương** nếu API hứa read-after-write/strong read.

## 26. ECS: đo quét component khác đo vòng đời entity

Trong Entity–Component–System (ECS), một kernel có thể chạy qua các chunks đang chứa `Position` và `Velocity`.

Một benchmark đẹp:

```text
1 triệu entities
tất cả đã có Position + Velocity
không thêm/xóa entity
một system quét liên tục
```

Nhưng production có thể:

- Thêm/xóa entities liên tục.
- Chuyển archetype khi component được thêm/bỏ.
- Swap-remove làm thay đổi slot.
- Query entities theo ID.
- Chạy nhiều systems đọc/ghi khác component.
- Thực hiện synchronization giữa ticks.
- Tạo snapshots cho renderer.

### 26.1. “Quét nhanh” có thể che write amplification

Một layout chunked/archetype thắng khi scan nhưng trả giá khi component membership thay đổi. Benchmark phải có:

```text
scan throughput
archetype move latency
entity create/delete cost
ID-to-slot index update
snapshot publish cost
memory fragmentation
```

### 26.2. Nhầm pattern vì benchmark chỉ một archetype

Nếu test ECS có một archetype chứa mọi components, trong khi production có hàng trăm archetypes nhỏ, tính cục bộ và chunk utilization khác đáng kể.

Mô phỏng **cardinality và component sparsity** phù hợp, không chỉ tổng số entity.

### 26.3. Correctness gate cho ECS

Mỗi query phải giữ:

```text
entity ID đúng
component cùng entity
slot mapping đồng bộ
tick/version hợp lệ
```

Không được chấp nhận throughput cao nếu `Position[i]` bị ghép với `Velocity[j]` sau sort/swap-remove.

## 27. SIMD: dễ nhanh trên data nhỏ nhưng không phải lúc nào cũng nhanh

SIMD giúp xử lý nhiều phần tử trong một lệnh hoặc vector operation phù hợp. Nhưng tốc độ còn phụ thuộc:

- Kích thước vector và phần dư cuối.
- Alignment và array bounds.
- JIT vectorization/intrinsics.
- Branches/masks.
- Gather/scatter vs contiguous loads.
- Memory bandwidth.
- Dữ liệu quá nhỏ để bù vector setup.
- Thứ tự reduction số thực.
- Runtime/CPU ISA được hỗ trợ.

### 27.1. Trường hợp nhỏ

Nếu N=3, một kernel SIMD có thể chịu nhiều overhead setup hơn lợi ích thực. Nếu N lớn nhưng toàn dữ liệu đã ở cache, hiệu quả lại khác khi vượt memory bandwidth.

Benchmark cần ít nhất:

```text
N < vector width
N = vector width
N = vector width + 1
N không chia hết vector width
N rất lớn
```

Không chỉ đo N là bội hoàn hảo của vector width rồi kết luận.

### 27.2. Random gather khác sequential load

Một SIMD kernel dùng contiguous loads có thể rất nhanh; một kernel phải gather nhiều địa chỉ ngẫu nhiên có trade-offs khác. Nếu production là graph traversal theo ID, benchmark quét `float[]` tuần tự có thể đo nhầm kernel.

### 27.3. Sai khác số thực là một vấn đề khác

Với `double`, phép cộng thay order có thể tạo kết quả bitwise khác vì floating-point không kết hợp tuyệt đối.

Phải chọn:

- Bitwise reproducibility khi replay/hash yêu cầu.
- Fixed reduction tree nếu cần kết quả tái lập.
- Absolute/relative tolerance phù hợp miền số nếu chấp nhận sai số.
- Exact integer/decimal types nếu nghiệp vụ không được làm tròn theo cách ấy.

Không dùng “SoA/SIMD nhanh” để hợp thức hóa việc bỏ qua correctness.

## 28. Batch processing: N nhỏ có thể che overhead cố định

Một batch có chi phí cố định `F` và chi phí mỗi item `c`:

\[
T(B)\approx F + Bc
\]

\[
T(B)/B \approx F/B+c
\]

Với batch size lớn, chi phí cố định được chia cho nhiều items hơn. Nhưng latency từng item còn chịu **thời gian chờ gom batch**, queue và retry.

### 28.1. Benchmarks khác nhau

**Batch kernel benchmark:**

```text
batches đã có sẵn
đo transform per batch
```

**Pipeline benchmark:**

```text
input arrives -> wait/flush -> transform
-> serialize -> commit -> acknowledge
```

Hai phép đo cần được tách tên. Một batch size thắng kernel throughput có thể thua P99 item latency.

### 28.2. Kích thước lô không chỉ là số item

Một batch 1.000 items có thể chứa 1 MiB hoặc 500 MiB tùy item size.

Cần thử:

```text
maxItems
maxBytes
maxWait
in-flight batches
item size distribution
```

Nếu production có nhiều item lớn, benchmark toàn tiny records không phản ánh peak memory và GC.

### 28.3. Retry và partial failures

Nếu một batch 10.000 items phải retry toàn bộ khi một item fail, throughput trong benchmark không lỗi có thể quá lạc quan.

Đo cùng failure rate/distribution, kiểm tra idempotency, partial success và checkpoint semantics trước khi so speed.

### 28.4. Một size không tìm được “điểm tối ưu”

Benchmark 64 items nhanh hơn 16 items không chứng minh 1024 items nhanh hơn 64. Khi working set vượt cache, memory pressure hoặc lock duration tăng, hiệu quả có thể có điểm gãy.

**Thử một dải size bao quanh workload thật**, không chỉ hai điểm thuận lợi.

## 29. Concurrency: pattern thay đổi khi nhiều worker cùng chạy

Một process một thread quét một SoA array có thể được prefetch tốt. Nhưng nhiều workers có thể:

- Tranh LLC/memory bandwidth.
- Ghi vào các cache lines gần nhau (false sharing).
- Tranh lock, atomic counters hoặc allocators.
- Làm nhiều dataset nóng cùng lúc.
- Thay đổi CPU frequency/turbo.
- Gây nhiều GC hoặc native allocations.
- Tạo queue backlog.

### 29.1. Nhiều thread không có nghĩa là nhiều work đúng

Nếu mỗi worker quét **cùng 100 rows**, đó không giống 16 workers quét **16 shards độc lập của 10 triệu rows**.

Cần ghi:

```text
shared data vs partitioned data
total unique working set
threads per core
read/write ratio
access overlap
hot-key distribution
```

### 29.2. Throughput/latency curve

Một tập số **giả định**:

| Workers | Throughput (records/s) | P99 item latency | Nhận xét |
| ---: | ---: | ---: | --- |
| 1 | 10.000 | 10 ms | Ít contention |
| 2 | 19.000 | 12 ms | Tăng throughput |
| 4 | 32.000 | 35 ms | Queue/lock bắt đầu tăng |
| 8 | 30.000 | 150 ms | Saturation/contention |

Tại sao throughput giảm sau mức nào đó? Không suy ngay do false sharing; cần đo CPU, locks, GC, queue và bandwidth.

### 29.3. Correctness vẫn đi trước speed

Nếu parallel sum bị lost update hoặc bỏ sót một entity, throughput cao không hợp lệ.

Cần asserts:

```text
every entity visited exactly as required
no duplicate work unless specified
same final result / allowed numeric tolerance
no cross-entity corruption
bounded retries
```

Một benchmark mà chỉ kiểm tra elapsed time có thể khen một bug.

## 30. Warm data có thể tự tạo carryover bias

Trong paired benchmark:

```text
Block 1: AoS -> SoA
```

AoS chạy trước có thể làm nóng một số cache lines, JIT code paths hoặc CPU frequency giúp SoA. Ngược lại, SoA có thể evict cache của AoS ở block `BA`.

### 30.1. Counterbalancing giúp nhưng không xóa hết

Đổi AB/BA cân bằng có thể giảm order effect, nhưng không chứng minh không có carryover.

Theo dõi:

```text
AoS time khi chạy trước
AoS time khi chạy sau
SoA time khi chạy trước
SoA time khi chạy sau
```

Nếu một layout chỉ thắng khi chạy thứ hai, đó là dấu hiệu nên thí nghiệm thêm.

### 30.2. Khi nào đo trong forks tách biệt?

Tách benchmark cases thành JVM forks có thể giảm influence của JIT profiles/heap state từ case khác. Nhưng nếu muốn so cặp trong cùng thời gian, lại có trade-off do forks không cùng conditions.

Không có một recipe áp dụng cho mọi câu hỏi. Điều quan trọng là **ghi phương pháp, phát hiện và giới hạn bias**.

### 30.3. Khởi tạo dữ liệu trong cùng process có thể làm benchmark “quá nóng”

Vừa tạo arrays rồi lập tức đo có thể làm một phần data trong CPU cache. Nếu production load dataset một lần rồi query lâu dài, điều đó có thể phù hợp. Nếu production stream dữ liệu mới từ disk/network liên tục, nó quá lạc quan.

### 30.4. Không dùng việc đổi seed như một cách “làm cache lạnh”

Đổi seed nhưng reuse cùng arrays có thể vẫn sử dụng cùng addresses/cache lines. Tạo data mới có thể làm thêm allocation/GC. Cần thiết kế workload/lifetime cụ thể, không đồng nhất “khác giá trị” với “khác cache state”.

## 31. P95/P99 và sai kiểu mẫu tải

Một kernel `ns/full-scan` không cho biết P99 request latency khi có queue, I/O hoặc deadlines.

### 31.1. Closed-loop và coordinated omission

Một load generator:

```text
send request
wait for response
send next request
```

có thể gửi **ít request hơn khi service chậm**. Nó không thấy đúng độ trễ hàng đợi nếu production tiếp tục nhận arrivals độc lập service completion.

Dùng **open-loop arrival pattern** khi phù hợp, nhưng phải giới hạn test để không gây overload không kiểm soát. Báo rõ offered rate, achieved rate và outstanding requests.

### 31.2. Thành công và timeout

Nếu chỉ ghi request hoàn tất thành công, 5% request timeout có thể bị loại khỏi latency histogram, làm P99 còn lại “đẹp” hơn.

Báo:

```text
completed success
error rate
timeout rate
dropped/rejected rate
queue depth
in-flight requests
latency distribution theo outcome hợp lệ
```

### 31.3. Percentile từ những window đã average

Mục 17 đo average time per window. Lấy P95 của những window averages **không phải P95 của mỗi scan**, và càng không phải P95 từng request.

Muốn request-level P99, thu/cấu trúc request latency bằng một harness phù hợp và đủ tail samples.

### 31.4. Không lấy trung bình P99 của nhiều nodes

Hai server có P99 riêng; mean của hai số ấy không tạo P99 của traffic gộp. Cần raw observations hoặc histograms merge được, trọng số theo request count và cùng measurement definition.

## 32. Phân tích thống kê: đừng biến nhiều vòng lặp thành nhiều mẫu độc lập

Một sample đo:

```text
200 scans trong một window
```

cho một elapsed time và một `ns/scan` average. Nhiều scans **chia sẻ cùng JVM, cache, clock và điều kiện CPU**, nên không được mặc định là 200 observations độc lập của effect size.

### 32.1. Mean và median

Trung bình:

\[
\bar x=\frac{1}{n}\sum x_i
\]

Trung vị mô tả điểm 50% của phân phối. Nếu có outliers vì GC/OS scheduling, mean và median có thể khác; cả hai đáng báo tùy mục tiêu.

### 32.2. Độ lệch chuẩn và độ bất định

Sample standard deviation:

\[
s=\sqrt{\frac{\sum_i(x_i-\bar x)^2}{n-1}}
\]

Nó mô tả spread. Một confidence interval cho mean hoặc log-speedup cần **giả định về các mẫu/đơn vị độc lập**, không tự có chỉ vì đã tính SD.

### 32.3. Paired log-ratio

Với times dương:

\[
d_i=\ln(T_{\mathrm{AoS},i}/T_{\mathrm{SoA},i})
\]

\[
G=e^{\bar d}
\]

Nếu các paired blocks tương quan vì cùng JVM/thermal state, dùng công thức t độc lập không kiểm tra assumptions có thể cho CI quá hẹp. Có thể dùng **fork-level summaries**, phân tích phân cấp hoặc bootstrap theo block/fork phù hợp; không có một phương pháp mặc định chính xác cho mọi setup.

### 32.4. Không dùng “p < 0.05” thay effect size

Nếu một cải thiện chỉ 0,2% nhưng mức biến động nhỏ, có thể có statistical significance mà không có engineering value.

Chốt trước:

```text
Minimum meaningful speedup: ví dụ 1.10x
Maximum allowed P99 regression: 0%
Maximum peak memory: 512 MiB
Correctness: exact or specified tolerance
```

Đây là ví dụ contract; threshold thực phải do sản phẩm quyết định.

### 32.5. Không xóa sample chậm vì “trông sai”

Một outlier có thể là GC pause, OS preemption, input lớn thật hoặc bug retry. Nếu sample đại diện request thật, xóa nó có thể che SLA risk.

Ghi raw samples, timestamp, cùng event logs; áp chính sách loại sample **định trước và dựa trên nguyên nhân có bằng chứng**, không theo việc phương án nào thắng.

## 33. Quy trình điều tra khi benchmark không ổn định

### 33.1. Tình huống A — Kết quả đảo chiều khi tăng N

```text
small N: AoS thắng
large N: SoA thắng
```

Kiểm tra:

1. Có cùng algorithm và số reads không?
2. Dữ liệu vừa cache ở N nhỏ nhưng vượt ngưỡng ở N lớn?
3. JIT inlining/loop form khác nhau?
4. GC/object count và heap placement khác?
5. Đã tính conversion, index và peak memory chưa?
6. Có thể lặp lại trên nhiều JVM forks không?

**Không kết luận tự động là “do cache”.** Đó là một giả thuyết cần profiling/hardware counters nếu muốn nói về cơ chế.

### 33.2. Tình huống B — Chạy lần đầu rất chậm

```text
first operation = 100 ms
later operation = 3 ms
```

Kiểm tra:

- Class loading/static init?
- JIT compilation?
- Data allocation/index build?
- Disk/OS page cache first read?
- First-touch/GC/CPU frequency?
- Có đo cold-start hay steady-state thật sự cần cho sản phẩm?

Nếu sản phẩm là short-lived CLI, first-run latency có thể **chính là metric quan trọng nhất**, không nên bỏ nó đi.

### 33.3. Tình huống C — Sequential nhanh, random chậm

Kiểm tra:

- Có cùng tập IDs và số lần đọc?
- Random permutation hay random with replacement?
- Index array overhead đã được đưa vào cả A/B?
- Độ phân tán memory của object refs?
- Hot-key skew trong production?
- Access dependency như pointer chasing?
- CPU cache misses/TLB/prefetch có bằng chứng không?

Không chỉ đổi access order để có số đẹp; chọn pattern đúng với API.

### 33.4. Tình huống D — JMH nhanh nhưng service không tốt hơn

Kiểm tra:

- Kernel chiếm bao nhiêu % end-to-end?
- Có conversion/serialization/DB I/O?
- Batch fill wait, lock, queue hoặc GC thay đổi?
- P99/error rate/concurrency có khác?
- Có path khác chiếm phần lớn cost (Amdahl)?
- Input JMH có giống actual traffic?

Nếu kernel chỉ chiếm 5% thời gian service, tăng tốc kernel 2x có mức ảnh hưởng tổng thể giới hạn. Không lấy một hot-loop speedup làm chỉ số rollout duy nhất.

### 33.5. Tình huống E — CI rất hẹp nhưng production sai

Hỏi:

- Các samples có thực sự độc lập?
- Có đang đo cùng một dữ liệu tí hon lặp lại không?
- Workload có đại diện request mix/payload/tail không?
- Có selection bias vì chỉ báo những N/pattern thắng?
- Có thay đổi semantics như stale cache hoặc bỏ validation không?

**Tính đúng của câu hỏi quan trọng hơn độ chính xác của câu trả lời về một câu hỏi sai.**

## 34. Mẫu báo cáo dành riêng cho ba bẫy

Một báo cáo có thể bắt đầu:

```yaml
experiment: aos-vs-soa-access-patterns
goal: compare one-hot-field scan
codeRevision: <record actual revision>
jdk: <record vendor and exact build>
jvmFlags: <record actual flags>
cpuOsGc: <record actual CPU/OS/GC>
datasetSeed: 20261213
datasetGeneratorVersion: 1
logicalFields: [id, hot, coldA, coldB, coldC]
sizes: [256, 16384, 262144]
accessPatterns: [SEQUENTIAL, STRIDE_67, SHUFFLED]
accessDistributionSource: synthetic / trace-derived
workloadScope: kernel-only
includesConversion: false
warmupWindows: 6
pairedBlocksPerCase: 12
order: seeded balanced AB/BA
repetitionsPerWindow: adaptive by N
statisticalUnit: paired-block (same-JVM dependence noted)
primaryMetric: ns/full-scan
correctness: exact long sums and field equality
rawSamples: <data location or artifact ID>
result: <measured, not predetermined>
limits:
  - same JVM, same machine
  - both layouts coexist in memory
  - no concurrent writes or pointer chasing
  - no end-to-end network/DB costs
```

Đây là **mẫu mô tả**: những trường `<...>` phải thay bằng dữ liệu đo được; không coi placeholder là metadata thật.

### 34.1. Quy tắc diễn giải

Một kết luận kỹ thuật nên nói:

1. **Cái gì được đo**: N, pattern, query/update mix, warmup.
2. **Đo ở đâu**: JDK/CPU/GC/OS.
3. **Cách đo**: operation, windows, forks, raw samples.
4. **Correctness**: hai variants có làm cùng việc?
5. **Hiệu ứng**: size/direction, median/distribution, có biến động ra sao?
6. **Bất định**: giới hạn của mẫu và statistical assumptions.
7. **Khả năng áp dụng**: pattern/size có giống production?
8. **Quyết định**: triển khai, thử thêm, hay không đủ bằng chứng.

### 34.2. Kết luận “không đủ dữ liệu” là hợp lệ

Ví dụ:

> “Trên một JVM và một máy, layout B có xu hướng nhanh hơn ở N lớn trong sequential scans. Tuy nhiên, bộ mẫu nhỏ, cả hai representations cùng nằm trong heap và production chủ yếu dùng random lookups. Chưa đủ bằng chứng để đổi layout toàn hệ; cần trace-replay, nhiều forks và đo query/service P99.”

Kết luận như vậy **có giá trị** vì cho biết chính xác bước nào sẽ giảm bất định tiếp theo.

## 35. Checklist trước khi tin một benchmark

Khi nhận một pull request tuyên bố:

> “Sau khi chuyển từ AoS sang SoA, phiên bản mới nhanh hơn 40%.”

hãy yêu cầu người đo trả lời các câu hỏi sau. Bảng dùng như một **review checklist**, không phải bảng chứng minh tự động.

| Nhóm | Câu hỏi bắt buộc | Bằng chứng nên có |
| --- | --- | --- |
| Hợp đồng | Hai implementation có trả cùng dữ liệu? | Oracle/invariant tests |
| Dataset | N và footprint có đại diện? | Distribution, size matrix |
| Fields | Cùng lưu và xử lý fields cần thiết? | Schema comparison |
| Access | Sequential, random, joins, writes có đúng pattern? | Trace/workload definition |
| Warmup | Đang đo cold hay steady state? | Phases, JVM config |
| Cấu hình | JDK, GC, CPU, flags giống nhau? | Environment manifest |
| Đơn vị | “op” nghĩa là scan, record hay request? | Metric definition |
| Setup | Conversion/parse/index có tính khi cần? | Scope diagram |
| Lặp | Có windows/forks đủ để quan sát biến động? | Raw samples |
| Order | AB/BA hoặc thiết kế thay thứ tự đã rõ? | Block logs |
| Nhiễu | JIT/GC/thermal/OS interference? | Logs/profiler khi cần |
| Tail | P95/P99, errors/timeouts đã đo? | End-to-end histograms |
| Concurrency | Shared/hot-key contention có giống production? | Load/worker matrix |
| Memory | Heap, native và peak memory? | Memory metrics |
| Số học | SIMD/reduction có làm đổi ngữ nghĩa? | Numeric oracle/tolerance |
| Ra quyết định | Lợi ích có vượt ngưỡng thực tiễn? | Effect size + uncertainty |

### 35.1. Quy tắc ba câu hỏi để phát hiện nhanh bẫy

**Câu 1 — Dữ liệu đang ở đâu?**

```text
L1/L2/LLC?
RAM/NUMA?
DB buffer pool?
Disk/network?
```

Không cần đoán chính xác tầng cache từ N; cần hiểu working-set regime và dùng profiling khi phân tích cơ chế.

**Câu 2 — JVM đang ở trạng thái nào?**

```text
cold launch?
first-use?
warm code + hot data?
warm code + new data?
long-running heap/GC pressure?
```

**Câu 3 — CPU đang chạm dữ liệu theo cách nào?**

```text
sequential?
stride?
random permutation?
random with replacement?
pointer chasing?
hot-key skew?
mixed reads/writes?
```

Nếu thiếu câu trả lời cho một trong ba, câu tuyên bố “layout X nhanh hơn Y” cần có điều kiện bổ sung.

### 35.2. Quy tắc dừng một thí nghiệm sai

Có những trường hợp **không nên lấy số liệu tiếp** trước khi sửa:

- Candidate bỏ qua dữ liệu mà baseline xử lý.
- Hai variants có output khác contract.
- Benchmark chỉ tính hàm trả hằng không phụ thuộc input.
- Thứ tự truy cập khác nhau nhưng bài đo đang nhằm so layout thuần.
- Đồng hồ/operation denominator bị đặt sai.
- N quá nhỏ để phép đo vượt được noise floor của setup/clock.
- Một đường đọc cache stale, đường kia đọc authoritative state khi contract yêu cầu freshness giống nhau.

Sửa semantics và scope trước; chạy thêm 10.000 lần không cứu một phép đo vốn không công bằng.

## 36. Những sai lầm thường gặp

**1 — Dùng N=10 rồi kết luận cho hàng triệu entities.** Working set và thuật toán có thể ở regime khác hoàn toàn.

**2 — Chỉ thử một N.** Bỏ lỡ điểm gãy do cache, object allocation hoặc complexity.

**3 — Coi total dataset size là working set.** Một hot subset có thể làm cache reuse khác nhiều.

**4 — Tự suy L1/L2/DRAM từ N.** Thiếu footprint thực, CPU cache details và access traces.

**5 — Dùng data toàn số 0.** Branches/caches/JIT có thể thấy workload không đại diện.

**6 — Dùng input có compile-time constant và không quan sát output.** Dễ rơi vào dead-code elimination/constant folding.

**7 — Đo `nanoTime()` quanh một thao tác quá nhỏ.** Clock overhead có thể lấn át.

**8 — Coi một triệu iterations trong một window là một triệu independent samples.** Pseudoreplication.

**9 — Đo cùng một vài rows 1 triệu lần rồi gọi random production load.** Đã làm dữ liệu quá hot.

**10 — Khởi chạy JVM rồi đo ngay, nhưng kết luận steady state.** Trộn startup/JIT.

**11 — Warmup 3 lần cố định cho mọi workload.** Không có bằng chứng đủ.

**12 — Warmup sequential nhưng đo random access.** Các code paths/access state không tương ứng.

**13 — Warmup quá lâu để loại cold-start khi sản phẩm chỉ chạy vài giây.** Đo sai business scope.

**14 — Coi new JVM là CPU-cache flush tuyệt đối.** Các cache/page states khác nhau.

**15 — Gọi `System.gc()` trước mọi sample để “ổn định”.** Thay đổi workload và không bảo đảm điều kiện mong muốn.

**16 — Coi đổi seed là đổi cache state.** Values khác không đồng nghĩa addresses khác.

**17 — Benchmark sequential khi production là random ID lookups.** Bỏ qua indirection/index costs.

**18 — Benchmark random khi production chủ yếu quét liên tiếp.** Đánh giá thấp lợi thế locality.

**19 — Gọi random permutation là random with replacement.** Temporal locality khác nhau.

**20 — Dùng stride lấy mẫu 1/K phần tử mà gọi là quét N phần tử.** Không cùng lượng việc.

**21 — Coi pointer-chasing giống random indexed loads.** Memory dependency khác.

**22 — Cho SoA giữ 1 field còn AoS giữ 10 fields mà báo memory speedup thuần.** Khác logical representation.

**23 — Dùng seed khác cho hai variants.** Không cùng input.

**24 — So `int` sum với `double` sum mà không nói đổi semantics.** Thời gian và kết quả đều khác.

**25 — Bỏ kiểm tra hoán vị index.** Có thể đọc trùng/bỏ sót record.

**26 — Quét `HashMap` rồi gọi nó là sequential SoA scan.** Physical access pattern khác.

**27 — Chỉ đo lookup theo primary key khi production chủ yếu JOIN/GROUP BY.** Sai query plan.

**28 — Lặp một ID trong DB benchmark.** Buffer pool/hot-key cache quá thuận lợi.

**29 — Không kiểm tra execution plan ở N lớn.** Có thể đo algorithm khác.

**30 — Đo ECS chỉ một archetype, production có hàng trăm archetypes.** Component sparsity/fragmentation bị bỏ qua.

**31 — Đo SIMD chỉ với N là bội vector width.** Bỏ tail/remainder paths.

**32 — SIMD benchmark dùng contiguous loads nhưng production gather ngẫu nhiên.** Không cùng memory behavior.

**33 — Gọi optimized float reduction “đúng” mà không kiểm tra tolerance/replay.** Sai số học có thể vượt hợp đồng.

**34 — Chỉ đo batch throughput, không đo thời gian chờ gom và P99 item.** Bỏ latency.

**35 — Chỉ đo 1 worker rồi ngoại suy cho 32 workers.** Cache/memory bandwidth/lock contention khác.

**36 — Đổi cả N, pattern, JDK và số worker giữa A/B.** Confounding làm không xác định nguyên nhân.

**37 — Chạy A trước B trong mọi cặp.** Order/carryover bias.

**38 — Loại sample chậm vì “outlier”.** Có thể xóa GC/tail thật.

**39 — Chọn run tốt nhất và bỏ run xấu.** Selection bias.

**40 — Chỉ báo median mà không có raw samples/biến động.** Khó phát hiện drift/outliers.

**41 — Coi 12 blocks trong cùng JVM là 12 độc lập cross-machine runs.** Sai cấp suy luận.

**42 — Dùng p-value nhỏ thay cho mức cải thiện có ích.** Không xét SLA/chi phí.

**43 — Coi JMH tự tạo workload đại diện.** JMH giải một phần vấn đề measurement mechanics, không giải workload validity.

**44 — Coi `@Fork(3)` đủ để kết luận cho mọi CPU/JDK.** External validity chưa được kiểm chứng.

**45 — Tính P99 từ average time per window rồi gọi request P99.** Khác distribution.

**46 — Bỏ errors/timeouts khỏi histogram.** Survivorship bias.

**47 — Closed-loop load chậm theo server nhưng không báo coordinated omission.** Có thể che queueing.

**48 — Bỏ setup/conversion cost dù production phải trả.** Đánh giá sai end-to-end.

**49 — Tính conversion ở baseline nhưng không ở candidate dù cùng scope.** So sánh không công bằng.

**50 — Chỉ đo hot kernel trong khi database I/O chiếm gần hết latency.** Tối ưu sai bottleneck.

**51 — Chỉ đo heap sau GC và bỏ native/direct buffers cùng peak in-flight.** Memory budget sai.

**52 — Tự gọi một kết luận là “nhanh hơn 30%” mà không nêu N, pattern, JDK, statistical unit.** Không tái lập được.

**53 — Biến benchmark thành trò chạy đến khi speedup có lợi.** Sai stopping/selection policy.

**54 — Không kiểm tra correctness sau khi thay layout/partition.** Có thể khen implementation bỏ dữ liệu.

**55 — Tuyên bố SoA, AoS hoặc ECS luôn nhanh hơn.** Tính đúng của lựa chọn luôn phụ thuộc access pattern và workload.

## 37. Bài tập thực hành

### 37.1. Bài 1 — Chỉ ra ba bẫy trong một báo cáo

Một tác giả nói:

> “Tôi tạo 50 objects, gọi method một lần ngay sau khi mở JVM và truy cập toàn bộ fields tuần tự. Phương án mới nhanh hơn 25%, nên chắc chắn server production sẽ nhanh hơn 25%.”

Hãy phân tích:

1. Dataset size có đại diện hay không?
2. Benchmark đang đo cold hay warm?
3. Access pattern có phù hợp nếu server thực chỉ lookup một ID ngẫu nhiên?
4. Những metadata nào còn thiếu?
5. Đề xuất ma trận thí nghiệm sửa lỗi.

### 37.2. Bài 2 — Tính payload footprint

Một tập N=1.000.000 entity có năm cột `int`.

1. Tính SoA payload bytes theo \(20N\).
2. Quy đổi ra MiB (`1 MiB = 2^20 bytes`).
3. Vì sao số đó chưa bằng actual heap footprint?
4. Vì sao AoS Java `Row[]` còn reference/object overhead?
5. Vì sao không thể tự khẳng định dữ liệu vừa LLC mà không biết máy?

### 37.3. Bài 3 — Data size khác working set

Một service có 10 triệu records, 1% records nhận 80% lookups.

1. Tổng dataset size khác tập hot như thế nào?
2. Benchmark uniform random có thể lệch theo hướng nào?
3. Benchmark chỉ một key có thể lệch theo hướng nào?
4. Mô phỏng Zipf-like hoặc measured hot-key distribution ra sao?
5. Điều gì đổi khi hot keys liên tục được thay sau mỗi phút?

### 37.4. Bài 4 — Kiểm tra hoán vị stride

Với N=256, dùng:

```text
index(i) = (i * 67) mod 256
```

1. Giải thích vì sao 67 và 256 nguyên tố cùng nhau.
2. Vì sao mọi index được thăm đúng một lần?
3. Đổi stride thành 64, có bao nhiêu index distinct?
4. Vì sao không thể so cùng công việc nếu lặp một số index thay vì thăm toàn tập?
5. So tác động cache của stride đều và random permutation.

### 37.5. Bài 5 — Biên dịch và chạy Java 17

Với `SmallDataWarmupPatternDemo.java`:

1. Biên dịch bằng JDK 17.
2. Lưu output raw samples và JVM metadata.
3. So geometric speedup ở N=256 và N=262144.
4. So cùng N với `SEQUENTIAL`, `STRIDE_67`, `SHUFFLED`.
5. Quan sát liệu hiệu ứng có đổi chiều không.
6. Giải thích vì sao 12 blocks cùng JVM không cung cấp 12 independent forks.
7. Thử chạy nhiều JVM processes và ghi khác biệt run-to-run.

### 37.6. Bài 6 — Sai sample units

Một window chạy 500 scans; mỗi scan xử lý 20.000 entity.

1. Có bao nhiêu entity visits?
2. Có bao nhiêu window observations?
3. Vì sao không thể tính CI với n=10.000.000 độc lập?
4. Nếu có 20 blocks trong 5 JVM forks, cấp mẫu nào phù hợp để suy về run-to-run effect?
5. Khi nào cần block bootstrap/hierarchical analysis?

### 37.7. Bài 7 — Phân biệt cold states

Xét ba phép đo:

```text
A. JVM mới và first request.
B. JVM nóng, dataset vừa được nạp vào RAM.
C. JVM nóng, lặp cùng dataset 10.000 lần.
```

1. Phép nào có JIT startup?
2. Phép nào có hot data rõ hơn?
3. Có phép nào chắc chắn tương đương DRAM-cold không?
4. Nếu sản phẩm CLI chạy một lần rồi thoát, đo nào phù hợp?
5. Nếu sản phẩm server luôn sống, cần phép nào nữa?

### 37.8. Bài 8 — JMH parameter matrix

Mở rộng ví dụ `AccessPatternJmh`:

1. Thêm N=1.048.576 nếu RAM cho phép.
2. Thêm access pattern strided.
3. Giữ cold fields trong SoA khi cần so footprint.
4. Thêm correctness oracle ở setup/test riêng.
5. Dùng nhiều forks và lưu raw results.
6. Giải thích vì sao P99 request không suy ra từ `AverageTime`.

### 37.9. Bài 9 — SoA conversion break-even

Một pipeline:

```text
AoS scan = 5 ms
SoA scan = 2 ms
Convert = 18 ms
```

1. Tính tổng nếu chỉ quét một lần.
2. Tính tổng nếu quét 5 lần.
3. Tính K tối thiểu để SoA thắng theo mô hình.
4. Nếu dữ liệu được lưu gốc ở SoA, cost thay đổi thế nào?
5. Nếu conversion làm tăng peak memory, quyết định cần thêm metric gì?

### 37.10. Bài 10 — Trace-replay

Một endpoint truy cập:

```text
80% sequential
15% random lookup
5% updates
```

Hãy thiết kế một trace/replay synthetic:

1. Dùng cùng logical dataset và seed.
2. Sinh 100.000 operations theo mix trên.
3. Chọn số distinct IDs và skew rõ.
4. Đo mỗi loại operation riêng và tổng pipeline.
5. Kiểm tra output/invariants.
6. Thử thay hot-key distribution và quan sát hiệu ứng.

### 37.11. Bài 11 — Graph traversal

Một bài đo làm:

```text
sum over values[] sequentially
```

nhưng ứng dụng thực:

```text
startId -> nextId -> nextId -> ...
```

1. Phân biệt independent random indexing với pointer chasing.
2. Vì sao dependent load chain giảm khả năng memory-level parallelism?
3. Viết oracle giữ số bước và kết quả.
4. Chọn N và graph topology đại diện.
5. Nếu graph có cycle, cần quy tắc dừng thế nào?
6. Tại sao benchmark sequential có thể đánh giá quá cao SoA scan so với traversal?

### 37.12. Bài 12 — ECS ở nhiều archetypes

Một thế giới có:

```text
500.000 entities
80 archetypes
Position ở 95% entities
Velocity ở 60% entities
Health ở 70% entities
```

1. Vì sao benchmark mọi entity có đủ ba components bị lệch?
2. Định nghĩa query `Position && Velocity`.
3. Chọn metric scan vs archetype migration.
4. Test ID-to-slot sau swap-remove.
5. Đo hiệu ứng khi archetype count tăng nhưng tổng entity count giữ nguyên.

### 37.13. Bài 13 — SIMD và remainder

Cho vector width giả định 8:

```text
N = 3, 8, 9, 15, 16, 17, 1.000.003
```

1. Trường hợp nào có tail?
2. Viết scalar oracle.
3. Nếu dùng `double`, chọn equality contract nào?
4. Vì sao chỉ đo N=16 là thiếu?
5. Vì sao gather pattern cần test riêng contiguous loads?

### 37.14. Bài 14 — Batch size và P99

Thử `maxItems` bằng 16, 64, 256, 1024.

1. Đo records/s.
2. Đo per-item waiting time và P99.
3. Giới hạn `maxBytes`, `maxWait` và in-flight batches.
4. Thử item sizes nhỏ/lớn.
5. Inject partial failure và retry.
6. Giải thích vì sao batch nhanh nhất theo throughput chưa chắc thỏa latency SLA.

### 37.15. Bài 15 — Database benchmark

Hệ có 10 triệu lessons và một index `(course_id, position)`.

1. So point lookup theo lesson ID với ordered lookup theo course.
2. Dùng realistic `course_id` distribution.
3. Phân biệt DB buffer pool hot/cold.
4. Kiểm tra query plan và row counts.
5. Thêm JOIN tới enrollments.
6. Nếu query candidate dùng stale cache, đặt contract freshness trước khi so.

### 37.16. Bài 16 — Load và coordinated omission

Một generator closed-loop chỉ gửi tiếp sau khi response trước xong.

1. Khi service chậm, offered request rate đổi thế nào?
2. Điều này che backlog latency ra sao?
3. Một open-loop test sẽ khác thế nào?
4. Báo errors, timeouts, in-flight và queue depth ra sao?
5. Vì sao cần kiểm soát mức overload của staging environment?

### 37.17. Bài 17 — Đọc kết quả có điều kiện

Báo cáo **giả định**:

```text
Small N sequential:  AoS speedup 1.05x
Large N sequential:  SoA speedup 1.30x
Large N shuffled:    SoA speedup 1.02x
End-to-end service:  P99 không cải thiện
```

1. Có được kết luận SoA luôn nhanh không?
2. Nếu production 90% shuffled lookups, quyết định thay đổi thế nào?
3. Nếu conversion mất 5 ms/request, cần đo lại gì?
4. Nêu ít nhất ba lý do service P99 không cải thiện.
5. Viết kết luận 3–4 câu không bịa uncertainty.

### 37.18. Bài 18 — Tạo benchmark review checklist

Một pull request nói “tối ưu nhanh hơn 70%”.

Hãy yêu cầu tác giả cung cấp:

- Correctness/invariant proof bằng tests.
- Dataset sizes/working set.
- Access distribution.
- Warmup/cold-start scope.
- Operation definition.
- Raw samples/forks/AB-BA.
- JDK/GC/CPU metadata.
- Conversion/index and memory cost.
- P95/P99/error rate nếu service-facing.
- Giới hạn của kết luận và ngưỡng triển khai.

Đánh dấu `ACCEPT`, `INCONCLUSIVE` hoặc `REJECT` và giải thích khi nào cần phép đo bổ sung.

## 38. Câu hỏi tự kiểm tra

1. Tại sao một microbenchmark dùng 100 entity có thể không đại diện cho một triệu entity?
2. Dataset size và working-set size khác nhau ở đâu?
3. Cache L1/L2/LLC có dung lượng cố định giống nhau ở mọi CPU không?
4. Vì sao AoS Java có thể gồm nhiều object references thay vì packed structs?
5. Tại sao SoA chỉ giữ field hot còn AoS giữ mọi fields là so sánh không công bằng?
6. Dữ liệu nhỏ có thể che giấu điều gì về pointer chasing?
7. Tại sao vòng lặp với N nhỏ có thể chủ yếu đo overhead?
8. Phép đo steady state có cần xử lý JIT warmup không?
9. Khi nào phải đưa cold-start vào chính metric?
10. Cold process, cold CPU cache và cold OS page cache khác nhau ra sao?
11. Một JVM mới có bảo đảm mọi caches đã lạnh không?
12. Vì sao `System.gc()` không phải công cụ làm sạch CPU cache?
13. Tại sao warmup với sequential không bảo đảm đo random path đã nóng?
14. Trạng thái “warm code + new data” khác “warm code + hot data” thế nào?
15. Sequential scan thuận lợi cho cơ chế memory nào?
16. Random permutation có giống random with replacement không?
17. Hot-key skew làm thay đổi effective working set ra sao?
18. Strided full permutation khác sparse sampling ở điểm nào?
19. Vì sao stride 67 đi đủ 256 vị trí nhưng stride 64 thì không?
20. Random indexed load khác pointer chasing về dependency thế nào?
21. Tại sao một dataset N giống nhau chưa đủ để đảm bảo hai algorithms làm cùng work?
22. Vì sao bài đo dùng `long` exact giúp tránh nhiễu floating-point order?
23. Khi nào vẫn cần kiểm tra `long` overflow?
24. Một `volatile` sink có đảm bảo loại bỏ hoàn toàn JIT optimization không?
25. `System.nanoTime()` quanh một read duy nhất có vấn đề gì?
26. Vì sao mỗi timed window có nhiều scans nhưng chỉ một observation?
27. Vì sao nhiều windows trong cùng JVM có thể correlated?
28. Khi nào cần nhiều JVM forks?
29. Cân bằng AB/BA giúp giảm bias nào?
30. Vì sao AB/BA chưa triệt hết cache carryover?
31. Geometric speedup của paired ratios được tính ra sao?
32. Khi `time_A/time_B > 1`, phương án nào nhanh hơn?
33. JMH có tự chọn workload đại diện production không?
34. `@Setup(Level.Trial)` loại chi phí nào khỏi timing?
35. Benchmark `Mode.AverageTime` có cho P99 request thật không?
36. Một kernel có thể nhanh hơn nhưng toàn service không cải thiện vì sao?
37. Chi phí chuyển đổi layout ảnh hưởng break-even thế nào?
38. Tại sao database index lookup và ordered range scan cần benchmark khác nhau?
39. Vì sao dữ liệu 100 rows có thể khiến optimizer chọn query plan khác 10 triệu rows?
40. ECS có thể mất lợi thế khi archetype count và churn tăng ra sao?
41. SIMD trên `N=vectorWidth` có đại diện cho N không chia hết vector width không?
42. Random gather có cùng memory behavior với contiguous loads không?
43. Vì sao batch lớn có thể tăng throughput nhưng làm P99 xấu?
44. Một benchmark chỉ dùng 1 thread có kết luận cho 16 threads được không?
45. Nếu bỏ timeouts khỏi latency histogram, kết luận có thể lệch thế nào?
46. Coordinated omission là gì?
47. Vì sao không thể lấy trung bình P99 của hai servers?
48. Khi nào cần dùng trace-replay, và phải bảo vệ dữ liệu trace ra sao?
49. Những điều kiện nào cần để gọi một kết quả benchmark có thể tái lập?
50. Nếu speedup khác nhau theo N và pattern, nên phát biểu kết luận như thế nào?

## 39. Tổng kết

**Đo bằng dữ liệu quá nhỏ, thiếu làm nóng hoặc sai mẫu truy cập** là ba cách rất phổ biến khiến benchmark đo sai vấn đề. Dữ liệu tí hon thường không tạo working set và memory pressure tương ứng; đo ngay sau startup có thể trộn JIT/classloading/first-touch với steady-state; và một vòng quét tuần tự đẹp mắt không phản ánh random ID lookups, joins, ECS churn hoặc batch/concurrent workloads trong production.

Một phép đo đáng tin bắt đầu bằng **hợp đồng dữ liệu và hành vi truy cập**: cardinality, field projection, hot-key skew, read/write ratio, ownership, update/query boundary và correctness. Sau đó chọn ma trận **kích thước × pattern × trạng thái warmup**, kiểm tra AoS/SoA làm đúng cùng công việc, ghi các paired samples và điều kiện JVM/CPU, rồi mở rộng sang JMH nhiều forks và end-to-end load tests khi quyết định quan trọng.

Trong **Data Oriented Programming**, locality, SoA, ECS, batching và SIMD là những công cụ chọn **theo cách dữ liệu được sử dụng**, không phải những công thức luôn thắng. Khi tốc độ tăng nhưng output đổi, error rate cao hơn, P99 xấu đi hoặc phải trả thêm conversion/memory, đó chưa phải tối ưu được chứng minh. **Kết luận hiệu năng chỉ đáng tin khi kích thước đúng, trạng thái chạy đúng, mẫu truy cập đúng và phạm vi suy luận được ghi rõ.**
