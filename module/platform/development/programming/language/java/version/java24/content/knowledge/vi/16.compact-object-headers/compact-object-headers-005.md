# Đánh giá tác động tới heap, cache locality và mật độ triển khai

## 1. Mục tiêu: đo lợi ích thật của Compact Object Headers

**Compact Object Headers (COH)** là cải tiến bố cục bộ nhớ của **HotSpot JVM**: giảm metadata ở đầu mỗi đối tượng Java thông thường trên kiến trúc 64-bit từ **12 byte (96 bit)** trong cấu hình có compressed class pointers, hoặc **16 byte (128 bit)** ở một số cấu hình khác, xuống còn **8 byte (64 bit)**. Bớt overhead trên nhiều đối tượng có thể làm giảm kích thước tập dữ liệu sống (**live set**), giảm dữ liệu phải quét/copy khi GC và giúp nhiều đối tượng nằm gần nhau hơn trong CPU caches.

Bài thuộc chương **Object header nhỏ gọn** trong module **JAVA_VERSION_JAVA24**, tập trung đúng đề mục **“Đánh giá tác động tới heap, cache locality và mật độ triển khai”**. Ta không chỉ học cách bật cờ, mà quan trọng hơn là **ước lượng được lợi ích có thể có, đo có kiểm soát và quyết định năng lực triển khai của hệ thống**.

> **Trạng thái cập nhật đến 29/11/2026:** **JEP 450** đưa compact object headers vào **JDK 24 ở mức experimental**; **JEP 519** biến chúng thành **product feature tùy chọn ở JDK 25** (JDK 26 tiếp tục opt-in); **JEP 534** đã **bật compact headers mặc định từ JDK 27**. Đây là tính năng **triển khai JVM**, không phải preview language feature và không dùng `--enable-preview`. Với JDK 27, cách vận hành bình thường là **không cần thêm cờ bật**; cờ tắt `-XX:-UseCompactObjectHeaders` hiện còn để so sánh/hồi quy nhưng được Oracle dự kiến deprecate rồi loại bỏ ở bản tương lai. **Không hướng dẫn hệ thống mới sao chép cặp cờ experimental của JDK 24**.

| JDK / trạng thái | Cách dùng đúng với HotSpot 64-bit | Lưu ý |
| --- | --- | --- |
| **Java 24 — JEP 450, experimental** | `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders` | Mặc định **tắt**; nên dùng để tái hiện lịch sử, đánh giá có kiểm soát |
| **Java 25 — JEP 519, product** | `-XX:+UseCompactObjectHeaders` | Không cần unlock; mặc định **tắt** |
| **Java 26 — product** | `-XX:+UseCompactObjectHeaders` | Vẫn **opt-in** theo `java` manual JDK 26 |
| **Java 27 — JEP 534** | **Bật mặc định**; so sánh bằng `-XX:-UseCompactObjectHeaders` | Không dùng `UseCompressedClassPointers` cũ để điều chỉnh layout; option đã **obsolete** từ Java 27 |

Nguồn: [JEP 450](https://openjdk.org/jeps/450), [JEP 519](https://openjdk.org/jeps/519), [JEP 534](https://openjdk.org/jeps/534), [Oracle JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html), [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html).

**Kết quả cần đạt:** Bạn có thể phân biệt **header bytes** với **object bytes**, xác định workload nào phù hợp, xây thí nghiệm A/B kiểm tra heap/GC/CPU/RSS, đọc kết quả cho container và cân nhắc tương thích khi nâng JDK.

## 2. Những byte nào thực sự được thu gọn?

### 2.1. Header truyền thống và header 64-bit

Trong HotSpot 64-bit ở cấu hình thường gặp trước JDK 27, mỗi object có:

1. **Mark word** (thường 8 byte): mang thông tin nội bộ như trạng thái khóa, `identityHashCode`, tuổi đối tượng cho GC và một số bit điều khiển.
2. **Class pointer** (thường 4 byte khi nén): cho JVM biết loại class mà object thuộc về.
3. **Instance fields**: dữ liệu chương trình, nằm sau header và có thể bị padding/alignment.

Compact headers gộp **compressed class pointer** cùng metadata mark word trong **một word 64-bit**. Thay đổi cách mã hóa thông tin của runtime, **không** đổi chữ ký Java, `equals`/`hashCode`, các quy tắc `synchronized` hay contract của `Object.getClass()`.

```text
64-bit HotSpot (minh họa, không phải JVM layout chuẩn hóa bởi JLS)

Truyền thống, có compressed class pointer:
┌──────────────────────────────────────────────────────────┐
│ mark word: 8 bytes │ klass pointer: 4 bytes │ fields ... │
└──────────────────────────────────────────────────────────┘
         header = 12 bytes, chưa tính alignment/padding

Compact object headers:
┌─────────────────────────────────────────────────┐
│ combined header: 8 bytes │ fields ...            │
└─────────────────────────────────────────────────┘
         header = 8 bytes, chưa tính alignment/padding
```

Một header compact gồm các bit class ID nén, hash/age, locking/GC flags và bit dự phòng. Việc class pointer được mã hóa gọn hơn khiến runtime có giới hạn về số class có thể load: **tối đa khoảng 4 triệu class khác nhau** theo [Oracle GC Tuning Guide Java 27](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html). Đây không phải giới hạn số lượng *instances*: ứng dụng vẫn có thể tạo hàng triệu/hàng tỷ objects của một class nếu heap cho phép.

**Giới hạn phạm vi:** Số byte và cấu trúc bit là chi tiết **HotSpot 64-bit**, không phải cam kết mọi JVM vendor, mọi kiến trúc hoặc mọi cấu hình object alignment đều giống nhau. Header của array còn có **length**, nên một array không có nghĩa tổng header vật lý chỉ còn đúng 8 byte. Các yếu tố khác như compressed ordinary object pointers (`UseCompressedOops`), `@Contended`, loại GC, bố cục trường và object alignment cũng ảnh hưởng kích thước instance cuối cùng.

### 2.2. Vì sao “giảm 4 byte header” không đồng nghĩa mọi object nhỏ đi đúng 4 byte?

HotSpot căn chỉnh object size theo **object alignment**, mặc định phổ biến là **8 byte**. Thước đo thật là:

```text
shallow object size ≈ alignUp(header bytes + field layout bytes, alignment)
```

Công thức trên chỉ là **xấp xỉ giảng dạy**: thực tế có padding xen giữa fields, inherited fields, array length, `@Contended` và cách sắp xếp fields. Với một object có header giảm 4 byte, khoảng tiết kiệm cuối cùng có thể là **0 hoặc 8 byte** do làm tròn alignment; không nhất thiết là 4.

Giả sử một JVM 64-bit, compressed ordinary references, alignment 8 byte, **không có overhead bất thường** và classes đơn giản:

| Instance mẫu | Header cũ + dữ liệu | Shallow size cũ | Header mới + dữ liệu | Shallow size mới | Chênh lệch |
| --- | --- | ---: | --- | ---: | ---: |
| `class Empty {}` | 12 + 0 | 16 B | 8 + 0 | 8 B | **8 B** |
| `class Single { int x; }` | 12 + 4 | 16 B | 8 + 4 | 16 B | **0 B** |
| `record Pair(int x, int y) {}` | 12 + 8 | 24 B | 8 + 8 | 16 B | **8 B** |
| `class Wide { long value; }` | 12 + 8 | 24 B | 8 + 8 | 16 B | **8 B** |
| Object array rỗng | 12 + 4-byte length | 16 B | 8 + 4-byte length | 16 B | **0 B** |

Các số này là **ước lượng có điều kiện**, không phải một “bảng kích thước chuẩn” cho mọi JVM. Muốn biết instance thực tế, dùng **Java Object Layout (JOL)** hoặc quan sát GC/class histogram trên **đúng JVM và options**. Không viết unit test sản phẩm bắt buộc một object luôn có shallow size 16 byte.

Với `Pair`, 2 triệu đối tượng còn sống có thể giảm **khoảng 16 triệu byte** riêng ở shallow sizes; với 2 triệu `Single`, mức giảm trực tiếp do alignment có thể bằng **0**. Vì thế **số object lớn chưa đủ để khẳng định sẽ tiết kiệm nhiều**: cần biết phân bố kích thước từng nhóm class.

## 3. Tác động tới heap: từ một object đến live set

### 3.1. Ước lượng đúng tổng lợi ích

Giả sử heap chứa các nhóm object có số lượng `N₁, N₂, …`; các shallow sizes của nhóm i trước/sau lần lượt là `S_old(i)` và `S_compact(i)`:

```text
estimated_saved_bytes = Σ Nᵢ × [S_old(i) - S_compact(i)]
estimated_saved_ratio = estimated_saved_bytes / total_live_heap_bytes_before
```

**Đây là ước lượng trên tập dữ liệu sống**, chưa bao gồm ảnh hưởng đến fragmentation, promotion, GC policies, TLABs, metaspace, code cache, direct/off-heap buffers và native stacks. Không lấy “4 byte × mọi object từng tạo trong 1 giây” để báo giảm heap thường trú: những object đã chết rất nhanh và được thu gom không nhất thiết nằm trong **live set** tại thời điểm đo.

Ví dụ một cache giữ 8 triệu node `Pair(int,int)` thì riêng node instances có thể giảm tới **khoảng 64 MB** (8 triệu × 8 byte), trong cấu hình ví dụ của mục 2. Nhưng nếu cùng hệ thống chứa 1 GB payload dạng `byte[]`/`ByteBuffer`, tỷ lệ giảm của **tổng ứng dụng** sẽ thấp hơn nhiều. Một workload giữ nhiều bản ghi nhỏ, entries của map hoặc nodes của đồ thị thường có tiềm năng tốt hơn workload chủ yếu là vài primitive arrays lớn.

### 3.2. Những nhóm thường hưởng lợi nhiều/ít

| Dạng workload | Lý do | Kỳ vọng có điều kiện |
| --- | --- | --- |
| Hàng triệu DTO/records nhỏ, linked nodes, AST nodes, object wrappers | Header chiếm tỷ lệ lớn của mỗi instance | **Có tiềm năng cao** nếu alignment thật sự giảm shallow size |
| Cache với `HashMap`/`ConcurrentHashMap` chứa nhiều entries, domain objects | Nhiều instances nhỏ được giữ sống lâu | Có thể giảm retained heap, GC scanning và pointer chasing |
| Pipeline deserialization tạo nhiều message objects | Mỗi message có nhiều instances và transient nodes | Có thể giảm allocation rate (bytes/sec) lẫn GC workload |
| Chủ yếu một số `byte[]`, `int[]`, `double[]` rất lớn | Header chỉ là phần rất nhỏ so với payload | **Tác động tỷ lệ thấp** |
| Nhiều dữ liệu off-heap như `ByteBuffer.allocateDirect`/FFM `MemorySegment` | Payload không nằm trong Java object headers của heap | Chỉ giảm phần wrapper/metadata Java trên heap, không giảm trực tiếp native payload |
| Ứng dụng bị chi phối bởi network, database, logging I/O | Bottleneck không nằm ở kích thước object | Không thể kỳ vọng latency nghiệp vụ giảm tự động |
| Native-image/runtime khác HotSpot | Bố cục object tùy implementation | Phải đo riêng; cờ `UseCompactObjectHeaders` có thể không tồn tại |

COH không làm object có ít Java fields hơn; nó chỉ giảm **metadata**. Với app đã dùng primitive arrays, columnar memory layout hoặc off-heap để tránh tạo nhiều objects nhỏ, **lợi ích biên có thể ít**. Không khuyến cáo đổi thiết kế dữ liệu một cách mù quáng khi chưa kiểm tra heap histogram.

### 3.3. Nhìn vào GC, không chỉ tổng heap

Khi số byte live-set và allocation giảm, JVM có thể:

- Giữ **nhiều object hơn** trong cùng heap limit, giảm áp lực thu gom.
- Copy/scan **ít byte hơn** trong một số pha GC và tăng tỉ lệ dữ liệu hữu ích trên memory pages.
- Có thể giảm **GC frequency, total GC CPU** hoặc cải thiện pause times trong workload phù hợp.

Nhưng không có bảo đảm mọi metric cùng cải thiện. GC phụ thuộc **collector** (G1, ZGC, Parallel…), heap sizing, object ages, allocation churn, remembered sets, pause targets và CPU. Một số GC phases chủ yếu theo **số object hoặc số references** chứ không chỉ số byte. Vì vậy, **đo heap used, live set, allocated bytes/sec, GC count, pause P95/P99 và CPU GC** trên cùng cấu hình.

## 4. Cache locality: vì sao dữ liệu nhỏ có thể nhanh hơn?

**Cache locality** ở đây là khả năng dữ liệu các object Java nằm gọn trong **CPU cache lines** (thường 64 byte trên nhiều hệ thống), hoặc gần nhau trên memory pages. Nó **không phải** ứng dụng cache Redis, cache business objects, **CDS archive** hay **AOT class-loading cache** của Java 24.

### 4.1. Mô hình cơ bản

Giả sử nhiều `Pair` được đặt liên tiếp trong vùng nhớ hoặc allocator thường xuyên truy cập các object cùng nhau:

```text
Ví dụ lý tưởng, chỉ xem shallow sizes, bỏ qua con trỏ tham chiếu:

64-byte vùng nhớ:
  Pair cũ 24 B: [Pair 24] [Pair 24] [16 byte còn lại]
  Pair mới 16 B: [Pair 16] [Pair 16] [Pair 16] [Pair 16]
```

Trong minh họa lý tưởng, 4 object compact có thể “nằm” trong 64 byte thay vì 2 object cũ nguyên vẹn. **Đây không phải cam kết** JVM đặt các objects cùng cache line: Java heap có fragmentation, page boundaries, GC relocation, TLABs, references đi qua nhiều vùng nhớ và nhu cầu căn chỉnh khác nhau.

Khi một thuật toán duyệt hàng triệu object nodes, bộ nhớ nhỏ hơn **có thể**:

- Giảm lượng dữ liệu tải vào L1/L2/L3 cache và DRAM.
- Giảm CPU cache misses, TLB pressure hoặc memory bandwidth cần thiết.
- Cải thiện throughput của một số bài toán **memory-bound** và khả năng dùng chung CPU của nhiều workloads.

Nhưng có tradeoff: JVM phải giải mã class identity từ header compact, các thao tác locking/GC forwarding thay đổi, và lợi ích có thể bị che lấp bởi branch prediction, JIT inlining, CPU-bound arithmetic hoặc I/O. Tập dữ liệu cũng có thể đã nằm trọn trong cache trước khi bật COH, khi đó lợi ích locality nhỏ. Kết luận phải dựa trên **throughput, CPU, hardware counters (nếu có)** và kiểm thử chức năng thực tế.

### 4.2. Không đánh đồng cache locality với cache hit ratio ứng dụng

Nếu cache dữ liệu nghiệp vụ có 10 triệu entries, dùng header compact **không tự tăng tỷ lệ hit** của thuật toán caching. Nó có thể giảm RAM tiêu thụ cho cùng 10 triệu entries; sau đó hệ thống *có thể* giữ được nhiều entries hơn trong cùng heap và nhờ vậy tăng cache hit ratio **nếu** chính sách evict/heap budget được điều chỉnh. Đây là hai tầng tác động khác nhau, cần đo riêng.

## 5. Mật độ triển khai: chuyển heap savings thành năng lực máy/container

**Deployment density** trả lời: *“Trên cùng một node/VM, có thể chạy an toàn bao nhiêu replica?”* hoặc *“Với cùng số replicas, ta có thể hạ memory limit mà không tăng lỗi?”*

### 5.1. Heap nhỏ hơn không đồng nghĩa RSS/container memory giảm tương ứng

Memory của tiến trình Java gồm nhiều phần:

```text
Process memory / container charge (giản lược)
  ├── Java heap: live objects, free/committed heap, fragmentation
  ├── Metaspace và class metadata
  ├── Code cache, JIT, CDS mapping
  ├── Thread stacks, direct buffers, FFM/native allocations
  ├── GC native structures, libraries, memory mapped files
  └── Cấu trúc và overhead khác của hệ điều hành/container
```

Với `-Xmx` **cố định**, live heap giảm có thể dẫn đến **thêm headroom** và bớt GC nhưng **không nhất thiết** ngay lập tức hạ RSS, vì JVM có thể vẫn giữ heap pages đã commit. Với heap sizing động, GC và container configuration phù hợp, HotSpot có thể trả lại một số pages cho hệ điều hành, nhưng mức độ/tốc độ phụ thuộc collector và workload.

Do vậy, phải phân biệt:

- **Heap used**: số byte Java heap đang được tính là sử dụng.
- **Heap committed/capacity**: không gian heap JVM đã cam kết, có thể lớn hơn live set.
- **RSS / container working set**: RAM thực tế được OS/container tính cho tiến trình, gồm nhiều thành phần ngoài heap.
- **Memory limit** (`-Xmx` và cgroup/container limit): hai cơ chế khác nhau; container OOM kill xảy ra theo **tổng charge**, không chỉ live heap.

Giảm `-Xmx`/container limit quá sớm có thể tăng GC pressure hoặc làm tăng tail latency, thậm chí OOM, dù object headers đã nhỏ hơn.

### 5.2. Ví dụ tính công suất node — chỉ là số giả định

Giả sử một node dành **4 GiB** RAM thực cho các replica ứng dụng *sau khi* trừ phần OS/kubelet/daemon và safety buffer. Trước khi bật COH, mỗi replica sử dụng **420 MiB** RSS ổn định; sau khi bật và đo lại **380 MiB** RSS ở cùng throughput, GC và latency mục tiêu.

```text
Năng lực lý thuyết trước: floor(4096 / 420) = 9 replicas
Năng lực lý thuyết sau:   floor(4096 / 380) = 10 replicas
```

Các con số **420/380 MiB là giả định để minh họa phép tính**, không phải số đo JEP hay cam kết tiết kiệm 40 MiB cho một service. **Thực tế phải giữ headroom** cho burst, rolling deployments, sidecars, network/native buffers và CPU. Một node có thể đủ memory cho 10 replicas nhưng không đủ CPU hoặc kết nối DB cho 10 replicas. Việc tăng deployment density chỉ hợp lệ sau **load test và quan sát RSS/container OOM, GC, CPU, P99 latency** ở mật độ mới.

### 5.3. Hai chiến lược triển khai

| Chiến lược | Khi nào phù hợp | Cần kiểm tra |
| --- | --- | --- |
| **Giữ `-Xmx` và container limit**, nhận thêm headroom | Dịch vụ nhạy cảm với spike/GC, ưu tiên an toàn | Live heap, GC pauses, failover, OOM và p99 under load |
| **Giảm dần `-Xmx`/memory requests/limits** | Có đo RSS giảm đáng kể và cần giảm chi phí node | GC frequency, allocation peaks, native headroom, OOM kills, density thực tế |

Không xem “bật compact headers” là thay thế cho memory leak investigation. Một cache không giới hạn vẫn sẽ ăn hết heap, chỉ có thể mất **lâu hơn một chút** để chạm giới hạn.

## 6. Thí nghiệm tái lập: giữ hàng triệu object nhỏ

Để thấy hiệu ứng alignment rõ hơn, tạo một chương trình **chỉ sử dụng Java chuẩn**, không phụ thuộc API preview. Ta giữ các instances trong một array để JIT không thể loại bỏ toàn bộ objects như các allocations không escape.

Tạo file `HeaderDensityLab.java`:

```java
public class HeaderDensityLab {
    record Pair(int left, int right) { }

    // Giữ strong references sau khi vòng tạo object đã kết thúc.
    private static volatile Object[] retained;

    public static void main(String[] args) throws Exception {
        int count = args.length == 0 ? 2_000_000 : Integer.parseInt(args[0]);
        if (count < 1) {
            throw new IllegalArgumentException("count must be positive");
        }

        Object[] items = new Object[count];
        long checksum = 0;
        for (int i = 0; i < count; i++) {
            Pair pair = new Pair(i, i + 1);
            items[i] = pair;
            checksum += pair.left();
        }
        retained = items;

        System.out.printf("count=%d, checksum=%d, pid=%d%n",
                count, checksum, ProcessHandle.current().pid());
        System.out.println("Objects are retained. Press Enter to exit.");
        System.in.read();

        // Giữ việc sử dụng dữ liệu, không dựa vào System.gc() để đo.
        System.out.println(((Pair) retained[count - 1]).right());
    }
}
```

`HeaderDensityLab` không phải benchmark throughput hay một ứng dụng thực tế: nó chỉ tạo **cùng một live set** để dễ xem shallow sizes, số instance, heap occupancy và các flags JVM. Một ví dụ có array lớn cũng tiêu thụ bộ nhớ cho references; mức lợi ích **của riêng các Pair objects** không giống mức thay đổi **của toàn heap**.

### 6.1. Chạy đối chứng trên JDK 24

Biên dịch:

```bash
javac --release 24 HeaderDensityLab.java
```

Mở hai tiến trình **lần lượt**, không chạy cùng lúc nếu máy ít RAM. Trong terminal thứ nhất:

```bash
# Baseline: JDK 24 compact headers tắt theo mặc định;
# không cần nêu đích danh experimental option đang bị khóa.
java -Xms256m -Xmx256m HeaderDensityLab
```

Sau khi ghi nhận số đo và nhấn Enter để dừng, mở terminal khác:

```bash
# Treatment: JDK 24 experimental compact headers
java -Xms256m -Xmx256m -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders HeaderDensityLab
```

Sử dụng **cùng binary `.class`, cùng JDK 24 build, heap, GC, dữ liệu đầu vào và môi trường**. Hai tiến trình phải được đo ở cùng thời điểm vòng đời (sau khi in dòng “Press Enter”), bởi nếu đo một bên lúc đang khởi tạo và bên kia sau GC thì phép so sánh không có ý nghĩa.

**Kỳ vọng lý thuyết** với 2 triệu `Pair(int,int)`, alignment và compressed pointers theo ví dụ ở mục 2:

```text
Pair cũ: 2,000,000 × 24 byte = 48,000,000 byte
Pair mới: 2,000,000 × 16 byte = 32,000,000 byte
Tiết kiệm shallow instances ≈ 16,000,000 byte (~15.3 MiB)
```

Đây **không phải đầu ra cố định của chương trình** và **không phải khẳng định 256 MiB heap giảm 15.3 MiB RSS**. Array giữ references, một số object khác của runtime, object alignment/GC cũng tác động.

### 6.2. Chạy A/B trên JDK hiện nay (Java 27)

Java 27 bật compact headers **mặc định**, nên phép đối chứng phải đảo lại:

```bash
javac --release 27 HeaderDensityLab.java

# Mặc định JDK 27: compact headers bật
java -Xms256m -Xmx256m HeaderDensityLab

# Cùng JDK 27, tắt tạm thời để so sánh/hồi quy
java -Xms256m -Xmx256m -XX:-UseCompactObjectHeaders HeaderDensityLab
```

**Không cần `-XX:+UnlockExperimentalVMOptions` ở JDK 27**, không cần `--enable-preview` ở bất kỳ bản nào chỉ để dùng COH. Cờ tắt chỉ là hỗ trợ tạm thời của HotSpot, **đã được Oracle thông báo sẽ deprecate và có thể gỡ bỏ ở bản sau**. Với CI chạy JDK 27, đừng đặt cờ tắt như một mặc định lâu dài chỉ vì nó từng là baseline thời Java 24.

### 6.3. Quan sát class histogram và JVM flags

Vì chương trình chờ input, có thể mở terminal khác và chạy các lệnh **JDK tools** sau với PID mà chương trình đã in:

```bash
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
jcmd <PID> GC.class_histogram
```

Tìm số instance và tổng shallow bytes của `HeaderDensityLab$Pair` trong histogram (tên class nested có thể được in theo cú pháp nội bộ). So sánh **bytes/count** khi count tương đương; có thể quan sát chênh lệch khoảng 24 B → 16 B mỗi `Pair` trong cấu hình minh họa. `GC.class_histogram` là **diagnostic operation có thể gây safepoint hoặc GC**, nên chỉ dùng khi thử nghiệm; đừng gọi liên tục trên production chỉ để lấy metric.

Kiểm tra cờ ở đầu tiến trình hoặc tạo một invocation kiểm tra riêng:

```bash
java -XX:+PrintFlagsFinal -version
```

Tìm `UseCompactObjectHeaders` trong output (trên Linux/macOS có thể pipe qua `grep UseCompactObjectHeaders`; PowerShell dùng `Select-String UseCompactObjectHeaders`). **Phải cung cấp cùng flags** như workload nếu muốn kết luận cờ được bật/tắt, và tốt hơn là đọc `jcmd <PID> VM.flags -all` từ **chính tiến trình** đang đo. Đừng dùng `Runtime.totalMemory()-freeMemory()` đơn lẻ để chứng minh object header tiết kiệm bao nhiêu byte: phép đo đó chịu nhiều tác động từ GC và heap ergonomics.

## 7. Benchmark hiệu năng có kiểm soát

### 7.1. Hai loại thí nghiệm khác nhau

1. **Micro/memory-layout experiment:** xác nhận kích thước instance, số object giữ sống, heap used và allocation bytes. `HeaderDensityLab` phục vụ việc này.
2. **Load test / production-like benchmark:** xác nhận **cache locality, throughput, CPU, GC, tail latency và RSS/container density** với workload thật.

Không dùng kết quả “giảm 16 MB shallow bytes” để suy ra tự động “tăng 16% throughput”. Nếu muốn đánh giá CPU/microbenchmark, dùng **JMH** và một workload có tác vụ đọc/duyệt thực sự, kèm warmup và kiểm soát dead-code elimination. Khi có công cụ hệ điều hành phù hợp, có thể ghi **hardware counters** (LLC misses, cycles, instructions, memory bandwidth), nhưng **không bắt buộc** và không tự suy diễn nguyên nhân từ một counter.

### 7.2. Quy trình A/B khuyến nghị

| Thành phần | Yêu cầu công bằng |
| --- | --- |
| **JDK** | Cùng vendor/release/build/architecture **trong từng lần A/B**; chỉ đổi `UseCompactObjectHeaders` |
| **Ứng dụng** | Cùng artifact/JAR/dependencies, input data, số bản ghi, seed nếu dùng random |
| **GC/heap** | Cùng collector, `-Xms`/`-Xmx`, object alignment, CPU quotas, container limits |
| **JIT/warmup** | Warmup đủ lâu, cùng thời gian chạy đo và số lần chạy |
| **Đối chứng** | A/B tách tiến trình, đổi thứ tự nhiều lần, tránh warm page-cache bias |
| **Chỉ số** | Live heap, allocated MB/s, GC events/pauses, throughput, p95/p99, CPU, RSS/PSS, container working set |
| **Giá trị báo cáo** | Median/percentiles, độ biến thiên giữa các lần chạy, hardware/JDK/flags; không chỉ một ảnh chụp heap |

**GC logging ví dụ:**

```bash
# Thêm vào cả A và B; chỉ thay tên file và UseCompactObjectHeaders
java -Xms512m -Xmx512m -Xlog:gc*,safepoint=info:file=gc.log:time,uptime,level,tags -jar app.jar
```

Lưu ý lệnh trên **minh họa cách bật log**; muốn kiểm tra COH, thêm đúng cờ của JDK đang sử dụng từ mục 1 và chạy cùng bài test. Với JVM thực tế có thể dùng JFR để ghi các sự kiện GC/allocation và phân tích bằng JDK Mission Control. **Không** xem log đầy đủ GC ở chế độ verbose là không tốn overhead; đánh giá cấu hình ghi phù hợp production.

**Native Memory Tracking** (NMT) có thể hỗ trợ giải thích tại sao heap cải thiện mà tổng memory không giảm tương ứng:

```bash
# NMT là lựa chọn riêng của HotSpot, cần bật khi khởi động JVM
java -XX:NativeMemoryTracking=summary -jar app.jar

# Khi tiến trình còn chạy:
jcmd <PID> VM.native_memory summary
```

NMT báo nhiều nhóm **native allocations**, không phải công cụ thay thế **RSS/PSS** và không báo chi tiết shallow size từng Java object. Để đo container, xem metrics từ cgroup/OS và tài nguyên orchestrator với cùng workload/limit.

### 7.3. Bẫy thực nghiệm: CDS archive của JDK 24

Oracle JDK 24 release notes nêu **CDS archives dành cho compact headers không được đóng sẵn trong bản phát hành Oracle JDK 24**. Do đó, nếu so sánh startup của JDK 24 với/không COH, có thể đang so sánh **cả chế độ CDS khác nhau** chứ không chỉ header layout.

Khi mục tiêu là **phân lập tác động của header layout** ở thử nghiệm ngắn, cân nhắc tắt CDS cho **cả hai** tiến trình bằng `-Xshare:off` rồi ghi rõ điều kiện đó. Khi mục tiêu là **đánh giá production startup**, hãy dùng đúng các CDS archives/layout mà vendor hỗ trợ (có thể tạo archives trong môi trường JDK thử nghiệm tách biệt) và đo đường khởi động thật. **Đừng ghi đè CDS archive trong JDK production chỉ để chạy lab**.

Đây là một ví dụ rõ tại sao **“cùng phiên bản JDK” chưa chắc là phép thử A/B công bằng**, nếu cờ mới thay đổi một feature khác cùng lúc.

## 8. Tương thích, giới hạn và rủi ro vận hành

### 8.1. Giới hạn số classes

Compact headers sử dụng class identifier nén trong object header. Tài liệu [Oracle GC Tuning Guide JDK 27](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html) nêu giới hạn **4 triệu class khác nhau đã load** trong chế độ compact. Đa số ứng dụng bình thường khó chạm tới mức này; tuy nhiên agent/tooling/sinh class động liên tục, polyglot runtime hoặc hệ thống nhiều class loaders có thể cần đánh giá. **Không nhầm với giới hạn 4 triệu objects**.

### 8.2. Synchronization, identity hash và tools đọc layout

COH thay đổi cách **đặt metadata trong header**, không đổi contract Java:

- `System.identityHashCode(object)` và `Object.hashCode` tiếp tục tuân theo ngữ nghĩa Java; giá trị hash không có nghĩa một offset byte cố định trong object.
- `synchronized`/monitor, `wait` và `notify` vẫn có semantics của Java Memory Model. **JEP 491 — virtual threads không bị pinning vì monitor từ JDK 24** là thay đổi khác, không phải điều kiện của COH.
- Các công cụ dựa vào **internal offsets, unsafe object-header layout**, SA/JVMTI và những assumptions ở native code có thể cần cập nhật. Không cố đọc `mark word`/klass pointer bằng một hard-coded offset, hay dùng reflection/`Unsafe` để sửa headers.

COH không phải một tính năng dùng bằng `import` hoặc API Java riêng; nguồn Java thông thường không cần sửa. Nếu thư viện phụ thuộc bố cục object nội bộ, phải kiểm thử lại trên JDK cụ thể.

### 8.3. Garbage collectors, pointer flags và AOT/CDS

- **GC:** khả năng kết hợp với G1, Parallel, ZGC hay collectors khác **phụ thuộc release/build**. Không copy nguyên cảnh báo thử nghiệm Java 24 sang JDK 27. Chạy `java -XX:+PrintFlagsFinal -version` và load test trên collector/flags thực tế.
- **Compressed class pointers:** `-XX:+UseCompressedClassPointers` đã bị deprecate ở Java 25 và là **obsolete ở Java 27**; JVM 27 luôn compress class pointers trong Java objects. **Không** đề xuất dùng cờ này để bật/tắt compact headers; dùng `UseCompactObjectHeaders` khi bản JDK còn hỗ trợ.
- **CDS/AOT:** CDS archives phụ thuộc header layout; cache class-loading/linking JEP 483 cũng có thể có ràng buộc phiên bản/cấu hình riêng. Khi đổi JDK hoặc bố cục header, hãy tạo/kiểm tra lại artifacts phù hợp, không mặc nhiên tái sử dụng cache/archives cũ.
- **Các VM khác:** những flags cụ thể của HotSpot có thể không được hỗ trợ trên OpenJ9 hoặc runtime khác. Kiểm tra vendor/VM trên môi trường đích.

### 8.4. Rollout hợp lý từ Java 24 đến 27

| Tình huống | Quyết định nên cân nhắc |
| --- | --- |
| Ứng dụng đang chạy trên **JDK 24** và muốn đo tác động lịch sử | A/B với `UnlockExperimentalVMOptions + UseCompactObjectHeaders`, lưu dữ liệu và không coi JDK 24 là release production lâu dài |
| Ứng dụng chạy **JDK 25/26** | Có thể chọn bật product flag sau benchmark, đo từng GC và đường code quan trọng |
| Đang **nâng lên JDK 27** | **Compact là mặc định**; kiểm thử rollout. Nếu có hồi quy rõ và cần cô lập nguyên nhân, tạm A/B với `-XX:-UseCompactObjectHeaders`; không giữ workaround lâu dài mà không có kế hoạch |
| Ứng dụng nhiều objects nhỏ, bị áp lực RAM/GC | Ưu tiên đo heap histogram, live set, allocation và RSS; thường là ứng viên tốt |
| Ứng dụng chủ yếu CPU arithmetic, native buffers hoặc large arrays | Hiệu quả giảm header có thể nhỏ; ưu tiên tối ưu đúng bottleneck |
| Hệ thống sinh hàng triệu class động hoặc phụ thuộc VM layout | Thẩm định giới hạn class ID và tương thích native/profiling tooling trước rollout |

**Đặc biệt với JDK 27:** Release notes Oracle cũng thông báo G1 trở thành GC mặc định cho mọi environment (JEP 523). Nếu bạn nâng **cả JDK**, kết quả giữa Java 24 và Java 27 không thể tự quy cho JEP 534: có nhiều thay đổi khác về GC, JIT, runtime và thư viện. Để đo **tác động riêng của COH**, hãy **A/B trong chính JDK 27** thay vì so toàn bộ Java 24 vs Java 27.

## 9. Bài tập phân tích: ba hệ thống khác nhau

### 9.1. Dịch vụ A — cache domain entities

Một service giữ **5 triệu objects nhỏ** trong các map/graphs và có heap live-set cao. Histogram cho thấy nhiều classes mỗi object khoảng 16–32 B. Bạn nên:

1. Đo tổng shallow bytes/count theo các nhóm class lớn nhất.
2. Dùng JOL hoặc phép đo A/B của cùng JDK để biết **class nào giảm 0 B, class nào giảm 8 B**.
3. Đo GC CPU, allocation bytes/sec, latency dưới tải và container RSS.
4. Nếu lợi ích ổn định, cân nhắc giữ heap limit làm headroom trước khi giảm memory requests.

### 9.2. Dịch vụ B — xử lý video/binary

Một ứng dụng giữ nhiều `byte[]` lớn, `DirectByteBuffer` hoặc `MemorySegment`. Mặc dù số lượng requests cao, payload chủ yếu là raw data. COH có thể làm nhỏ **wrapper objects** nhưng hầu như không thay đổi bytes payload. Đánh giá ROI trước khi giảm memory limit; **không** suy từ benchmark object-dense sang workload native/binary.

### 9.3. Dịch vụ C — backend nhạy cảm P99

Một API có p99 response time bị chi phối bởi database. Heap sau COH giảm được 10%, nhưng p99 không đổi. Đó **không phải thất bại** nếu mục tiêu ban đầu là RAM hoặc deployment density; cũng không đủ để khẳng định “COH giúp throughput”. Nếu quyết định tăng replicas/node, test thêm concurrency, CPU, network và connection pool; tuyệt đối không vượt sức chịu tải của downstream.

## 10. Checklist đánh giá và đưa vào vận hành

1. **Xác định đúng phiên bản:** JDK 24 experimental, 25/26 opt-in product, JDK 27 **default on**. Không dùng `--enable-preview` chỉ vì COH.
2. **Đọc bố cục object:** phân biệt 12/16-byte legacy header, 8-byte compact header, array length, instance fields và 8-byte alignment.
3. **Chọn workload đại diện:** object-dense vs arrays/off-heap, long-lived vs short-lived, benchmark không để allocations bị JIT loại bỏ.
4. **Đo ở cùng JDK:** thay đúng một cờ header, cố định GC/heap/container limits và các JVM options khác.
5. **Kiểm tra shallow sizes:** dùng JOL/histogram và tính tổng thay vì `4 B × số object`.
6. **Đo memory ở nhiều tầng:** live heap, allocation rate, GC, RSS/PSS/container working set, native memory và OOM events.
7. **Kiểm tra locality có căn cứ:** throughput/CPU/hardware counters khi workload memory-bound; không suy cache misses trực tiếp từ kích thước header.
8. **Đánh giá deployment density thực:** dành headroom cho peak, sidecars, CPU và downstream; rollout từng bước.
9. **Rà soát tương thích:** generated classes, native tooling, layout/identity assumptions, collector, CDS/AOT caches; test cùng JDK build/vendor.
10. **Tôn trọng lộ trình JDK mới:** ở Java 27 không cần cờ bật; chỉ dùng cờ tắt tạm thời để đo hồi quy vì kế hoạch deprecate/remove của Oracle.

## 11. Nguồn tham khảo chính thức theo phiên bản

1. [OpenJDK — JEP 450: Compact Object Headers (Experimental)](https://openjdk.org/jeps/450): thiết kế header 64 bit và trạng thái **thử nghiệm của JDK 24**.
2. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) và [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): flags experimental, kích thước header, lưu ý CDS archives trong JDK 24.
3. [OpenJDK — JEP 519: Compact Object Headers](https://openjdk.org/jeps/519): **product feature từ JDK 25**; opt-in nhưng không cần unlock experimental.
4. [Oracle Java 25 — GC Tuning: Compact Object Headers](https://docs.oracle.com/en/java/javase/25/gctuning/other-considerations.html) và [Oracle `java` manual JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): cách bật product flag và giới hạn classes.
5. [OpenJDK — JEP 534: Compact Object Headers by Default](https://openjdk.org/jeps/534): **bật mặc định trên JDK 27**.
6. [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): `UseCompactObjectHeaders` mặc định bật, flag tắt sẽ bị deprecate trong tương lai, `UseCompressedClassPointers` obsolete.
7. [Oracle JDK 27 — GC Tuning: Other Considerations](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html): compact headers và giới hạn **4 triệu loaded classes**.
8. [Inside Java — JDK 27 Runtime Updates](https://inside.java/2026/09/12/jdk-27-runtime-updates/) và [Performance Improvements in JDK 27](https://inside.java/2026/09/28/performance-update-jdk27/): hướng đánh giá memory/GC/CPU và cách hiểu benchmark.
9. [OpenJDK — JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) và [JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): hai cải tiến riêng của Java 24, **không** đồng nghĩa với Compact Object Headers.
