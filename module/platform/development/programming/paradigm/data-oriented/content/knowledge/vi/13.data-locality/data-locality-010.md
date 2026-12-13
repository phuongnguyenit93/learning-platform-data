# Đo tỉ lệ trượt bộ nhớ đệm và kiểm chứng giả thuyết về tính cục bộ

Khi một vòng lặp xử lý dữ liệu chậm, ta dễ kết luận rằng nguyên nhân là “CPU cache miss nhiều” hoặc “đối tượng nằm rải rác trong bộ nhớ”. Đó mới chỉ là **giả thuyết**. Cùng một chương trình có thể bị giới hạn bởi độ trễ bộ nhớ, băng thông, tính toán số học, nhánh, khóa đồng bộ hoặc chi phí cấp phát/GC. Để quyết định có nên chuyển từ object sang mảng, từ AoS sang SoA, hoặc xử lý theo batch, ta cần **đo đúng đại lượng và kiểm chứng trên cùng một khối lượng công việc**.

Bài thuộc chương **Tính cục bộ** của module `DATA_ORIENTED_PROGRAMMING`. Cách tiếp cận Data-Oriented Programming trước hết làm rõ **đầu vào, hợp đồng dữ liệu, quyền sở hữu và các phép biến đổi**, giảm trạng thái biến đổi chia sẻ. Khi đã có mô hình đúng, ta tìm hiểu cách bố trí bộ nhớ, locality, ECS, batch và SIMD để cân nhắc giữa tính dễ hiểu và hiệu năng. Bài này tập trung vào **đo tỉ lệ trượt bộ nhớ đệm** (*cache miss rate*) và **kiểm chứng giả thuyết về tính cục bộ bằng thí nghiệm có đối chứng**.

Sau bài học, bạn có thể:

1. Phân biệt cache hit, cache miss, miss rate, MPKI, latency và bandwidth; tránh dùng sai mẫu số.
2. Hiểu vì sao L1, L2 và LLC có cách đếm miss khác nhau, và vì sao các counter phụ thuộc CPU/nền tảng.
3. Đặt giả thuyết có thể bác bỏ về spatial/temporal locality, pointer chasing và working set.
4. Viết một benchmark Java 17/JMH kiểm tra hai thứ tự truy cập **cùng một dữ liệu và phép tính**.
5. Thiết kế phép đo thời gian, throughput, cache/TLB misses, allocation/GC, rồi diễn giải kết quả có giới hạn.
6. Dùng bằng chứng để quyết định khi nào tối ưu SoA, ECS, batch hoặc SIMD là đáng làm.

## 1. Tính cục bộ là gì và tại sao phải đo?

**Tính cục bộ không gian** (*spatial locality*) là xu hướng chương trình đọc các địa chỉ gần nhau trong một khoảng thời gian ngắn. Ví dụ, duyệt `int[]` theo chỉ số tăng dần thường tận dụng được nhiều giá trị nằm trong cùng một cache line.

**Tính cục bộ thời gian** (*temporal locality*) là xu hướng truy cập lại cùng dữ liệu trước khi nó bị đẩy khỏi cache. Ví dụ, dùng lại một khối ma trận nhiều lần thay vì quét hết ma trận rất lớn rồi mới quay lại khối đầu.

```mermaid
flowchart TD
    A["Giả thuyết: truy cập dữ liệu chưa có tính cục bộ"] --> B["Chọn workload và bất biến đầu ra"]
    B --> C["Đo baseline thời gian + bộ đếm liên quan"]
    C --> D["Chỉ thay một yếu tố: thứ tự hoặc layout"]
    D --> E["Đo cùng điều kiện, lặp lại nhiều lần"]
    E --> F{"Kết quả và counter ủng hộ giả thuyết?"}
    F -->|"Có"| G["Kiểm tra toàn pipeline và chi phí đánh đổi"]
    F -->|"Chưa rõ hoặc không"| H["Sửa giả thuyết / tìm nút thắt khác"]
    H --> B
```

**Vì sao cần cả phép đo và giả thuyết?** Nếu vòng lặp nhanh hơn 30% sau khi đổi cấu trúc, có thể do ít boxing, ít cấp phát, nhánh đơn giản hơn hoặc vòng lặp được JIT vector hóa — không nhất thiết chỉ vì cache miss giảm. Thời gian chạy cho biết **mức cải thiện**; các chỉ số bổ sung giúp tìm hiểu **nguyên nhân khả dĩ**.

### 1.1. Cache line và các cấp cache

CPU thường làm việc với những khối bộ nhớ gọi là **cache line**. Kích thước 64 byte thường gặp trên nhiều bộ xử lý nhưng không phải quy định chung của mọi CPU. Một `int[]` Java chứa trực tiếp các giá trị `int` 4 byte; nếu căn chỉnh thuận lợi, một line 64 byte có thể chứa khoảng **16 phần tử**.

```text
Mảng int[] (mỗi số 4 byte)
index:   0  1  2 ... 15 | 16 17 ... 31 | 32 ...
line:       line A      |     line B     | ...

Quét tuần tự:  0, 1, 2, 3, ...    -> tái sử dụng byte trong line.
Lấy stride 16: 0, 16, 32, 48 ... -> mỗi lần có thể sang line khác.
```

Mỗi cấp cache có kích thước, độ trễ và chính sách thay thế khác nhau. Cách diễn giải khái niệm:

| Cấp | Tính chất thường gặp | Điều cần hiểu khi đo |
| --- | --- | --- |
| **L1D** | Gần lõi CPU, nhỏ và nhanh | L1D miss không đồng nghĩa phải đọc DRAM; dữ liệu có thể ở L2. |
| **L2** | Thường lớn hơn và chậm hơn L1 | L2 miss có thể được phục vụ bởi cache cấp cuối hoặc cấp khác. |
| **LLC** (*last-level cache*) | Thường là cấp cache cuối gần DRAM | LLC miss không tự bảo đảm một lần tải DRAM: dữ liệu có thể từ cache lõi khác hoặc ảnh hưởng chính sách coherence. |
| **DRAM** | Dung lượng lớn, độ trễ cao hơn cache | Cần đo băng thông/độ trễ theo workload; không phải mọi request đều cùng chi phí. |

L1 miss có thể tương đối nhiều mà chương trình vẫn nhanh nếu L2 phục vụ tốt và các lần đọc độc lập có thể chạy song song. Ngược lại, một chuỗi con trỏ dài với ít miss nhưng **mỗi miss phụ thuộc kết quả của miss trước** vẫn có thể bị giới hạn bởi latency.

## 2. Tỉ lệ cache miss: tử số và mẫu số phải khớp

Một cách định nghĩa cơ bản:

\[
\text{Miss rate}=\frac{\text{số truy cập cache bị miss}}{\text{tổng số truy cập cache cùng phạm vi}}
\]

Ví dụ: nếu một loại truy cập được đếm **50 triệu lần**, có **5 triệu miss theo chính loại truy cập đó**, thì:

\[
m=\frac{5\,000\,000}{50\,000\,000}=0{,}10=10\%.
\]

**Điểm then chốt:** công thức chỉ có ý nghĩa khi ta biết rõ phạm vi của **cả tử số lẫn mẫu số**. L1D demand-load misses không được chia tùy tiện cho tổng lệnh CPU, tổng cache references của cấp khác hoặc tất cả lời gọi hàm rồi gọi kết quả là “L1 miss rate”.

### 2.1. Local miss rate và global miss rate

Trong hệ thống cache nhiều cấp, cách trình bày lý tưởng hóa:

- **L1 local miss rate:** số L1 miss / số truy cập L1 thuộc cùng loại.
- **L2 local miss rate:** số L2 miss / số truy cập đến L2 thuộc cùng loại.
- **Global miss rate đến L2:** số L2 miss / số truy cập ban đầu vào hệ phân cấp, với điều kiện định nghĩa được tuyến truy cập nhất quán.

**Ví dụ số học giả định, không phải kết quả đo phần cứng:**

| Đại lượng | Số lượt minh họa |
| --- | ---: |
| Nhu cầu tải dữ liệu đi vào L1 | 100.000.000 |
| L1 miss, chuyển tiếp xuống L2 | 10.000.000 |
| L2 miss, chuyển tiếp xuống LLC | 2.000.000 |
| LLC miss, tiếp tục đi xa hơn | 500.000 |

Theo mô hình đơn giản này: L1 local miss = **10%**; L2 local miss = **20%**; LLC local miss = **25%**; tỉ lệ yêu cầu ban đầu đi qua cả ba cấp = **0,5%**.

Trong CPU thực tế, prefetch, write-allocate/read-for-ownership, victim caches, cache coherence và bộ đếm vi kiến trúc khiến các con số **không nhất thiết khớp một chuỗi lọc 1:1**. Không nên lấy tích các tỉ lệ chỉ vì các counter có tên giống những cấp cache trong sơ đồ.

### 2.2. MPKI: số miss trên mỗi nghìn lệnh

Để so sánh một số workload, dùng chỉ số **misses per kilo-instructions**:

\[
\text{MPKI}=\frac{\text{cache misses}}{\text{retired instructions}}\times1000.
\]

Ví dụ nếu counter ghi **2 triệu LLC misses** và **400 triệu retired instructions**, ta có **LLC MPKI = 5**.

MPKI khác miss rate: **mẫu số là số lệnh đã hoàn tất**, không phải số lần truy cập cache. Nó hữu ích khi hai bản thuật toán có số lệnh hoặc mật độ tải khác nhau, nhưng vẫn không tự xác định thời gian chương trình phải chờ bộ nhớ.

| Chỉ số | Mẫu số | Giúp trả lời |
| --- | --- | --- |
| L1D miss rate | Các yêu cầu L1D phù hợp counter miss | Trong yêu cầu loại này, bao nhiêu phần trăm không có sẵn ở L1D? |
| LLC miss rate | Các yêu cầu LLC tương ứng | Trong yêu cầu đến LLC, bao nhiêu phần trăm trượt? |
| MPKI | Retired instructions / 1000 | Mỗi nghìn lệnh phải chịu bao nhiêu sự kiện miss loại đã chọn? |
| Misses/element | Số phần tử thực sự xử lý | Mỗi phần tử nghiệp vụ tạo ra bao nhiêu sự kiện miss? |
| Bytes/element | Số phần tử thực sự xử lý | Pipeline chuyển bao nhiêu byte dữ liệu cho mỗi phần tử? |
| ns/element | Số phần tử xử lý | Thời gian trung bình trên mỗi phần tử là bao nhiêu? |

**Không lấy các chỉ số này làm mục tiêu tuyệt đối.** Một thuật toán có MPKI cao hơn nhưng ít lệnh hơn vẫn có thể nhanh hơn; một thuật toán có ít miss hơn nhưng thực hiện nhiều công việc hơn vẫn có thể chậm hơn.

### 2.3. Độ trễ trung bình và các mức cache

Để luyện trực giác, một mô hình đơn giản có thể viết:

\[
AMAT=T_{L1}+m_{L1}\bigl(T_{L2}+m_{L2}T_{\text{far}}\bigr).
\]

Trong đó `T` là chi phí xấp xỉ để phục vụ tại một cấp và `m` là **local miss rate** tại cấp tương ứng. Đây chỉ là **mô hình dạy học** cho một dòng truy cập tuần tự qua các cấp; nó bỏ qua MLP, prefetch, hiệu ứng băng thông, cache coherence, writeback, hit dưới miss và nhiều chi tiết khác.

Vì vậy, **AMAT lý thuyết không phải latency thực đo của vòng lặp**. Khi các yêu cầu bộ nhớ cùng thực thi song song, thời gian trên mỗi phần tử có thể thấp hơn tổng độ trễ từng request; khi băng thông bão hòa, công thức AMAT có thể không mô tả nút thắt chính.

## 3. Bộ đếm phần cứng: cần biết đang đếm sự kiện nào

Hardware performance counters được phần cứng cung cấp và công cụ giám sát đọc/diễn giải. Tên sự kiện, khả năng lọc, cách đếm và mức hỗ trợ **phụ thuộc CPU, hệ điều hành và công cụ**. Một nhãn chung “cache misses” không đảm bảo chính là L1D demand-load misses hoặc LLC demand-load misses.

Các nhóm sự kiện thường hữu ích:

- **Cycles, instructions retired:** ước lượng CPI/IPC và quy mô thực thi.
- **L1D demand loads/misses:** khả năng nhận diện mức độ trượt cache dữ liệu L1 cho một loại tải.
- **L2/LLC references/misses:** quan sát cách tập dữ liệu tương tác với các cấp cache sâu hơn.
- **DTLB misses/page walks:** dấu hiệu phải dịch địa chỉ khi TLB không có entry.
- **Memory stalls, offcore requests, memory bandwidth:** dấu hiệu bị giới hạn bởi truy cập bộ nhớ, nếu CPU hỗ trợ.
- **Branches/branch misses:** kiểm soát giả thuyết đối lập rằng nhánh mới là nút thắt.
- **Allocation/GC/JIT activity:** quan sát chi phí của runtime Java; đây không phải PMU cache counter thuần túy.

### 3.1. Ví dụ đọc counter trên Linux

Trên Linux, có thể bắt đầu khám phá sự kiện bằng:

```bash
perf list

# Ví dụ thu số liệu tổng quát, không phải L1D miss rate chính xác:
perf stat -e cycles,instructions,cache-references,cache-misses \
  -- java -jar target/benchmarks.jar '.*LocalityBench.sequentialIndexed' -f 1
```

**Giới hạn quan trọng:**

- `cache-references` và `cache-misses` là các **sự kiện generic**; tầng cache và loại hoạt động mà chúng phản ánh không đồng nhất trên mọi CPU. Không tự nhãn chúng là “L1D hit/miss”.
- Một lần chạy `perf stat` bọc toàn bộ tiến trình JMH có thể tính cả JVM startup, warmup, GC và phần harness, **không chỉ thời gian phương thức `@Benchmark`**. Muốn đối chiếu chặt hơn cần profile trong giai đoạn đo, chọn counter theo CPU và đồng nhất cách lấy mẫu.
- `perf` có thể bị hạn chế quyền truy cập PMU, thiếu event hoặc **multiplex** nhiều bộ đếm hơn phần cứng hỗ trợ; phần mềm có thể báo giá trị đã scale. Kiểm tra output về lỗi, thời gian chạy thực và phần trăm hoạt động của event.
- Nếu cần LLC demand-load misses trên CPU cụ thể, tra cứu tên và ý nghĩa sự kiện **của CPU đó**, ví dụ qua `perf list` hoặc công cụ vendor; phải ghép đúng tử số–mẫu số.

Trên Windows, có thể sử dụng profiler/hardware-counter tools phù hợp phần cứng như Intel VTune hoặc AMD uProf khi khả dụng; các công cụ ETW/WPA và JFR thường hữu ích cho tổng quan hệ thống/runtime, nhưng **không mặc định mọi trace đều có counter L1/L2/LLC**.

### 3.2. Có cache miss thì chắc chắn CPU đang chờ?

**Không.** CPU có thể bắt đầu nhiều yêu cầu nhớ độc lập, sử dụng hardware prefetch hoặc làm việc khác khi chờ. Do đó, miss count cần được diễn giải cùng **tốc độ thực thi, memory stalls, băng thông và khả năng song song ở mức truy cập nhớ (MLP)**.

Ngược lại, một chuỗi `node.next` phụ thuộc địa chỉ có thể tạo rất nhiều thời gian chờ do **pointer chasing** dù tổng số miss không lớn bằng một vòng stream xử lý hàng triệu phần tử. Để đưa ra quyết định tối ưu, hãy tìm **điểm nghẽn chi phối thời gian**, không chỉ counter có số lớn nhất.

## 4. Đặt một giả thuyết có thể bác bỏ

Một giả thuyết hữu ích cần có **đối tượng, điều kiện, thay đổi, chỉ số và tiêu chí bác bỏ**.

Ví dụ chưa đủ:

> “SoA nhanh hơn vì locality tốt.”

Phiên bản kiểm chứng được:

> “Với 4 triệu phần tử và một vòng tính chỉ đọc `quantity` và `unitPrice`, bố trí hai mảng primitive và duyệt tuần tự sẽ có thời gian mỗi phần tử thấp hơn bản truy cập theo hoán vị ngẫu nhiên trên **chính hai mảng đó**; đồng thời chỉ số cache/TLB miss phù hợp workload sẽ thấp hơn hoặc có dấu hiệu memory stalls giảm. Nếu cả hai không khác đáng kể hoặc chênh lệch biến mất khi loại chi phí khác, giả thuyết không được dữ liệu hỗ trợ.”

Khi muốn kiểm chứng **SoA so với AoS**, lại phải thay *bố trí dữ liệu*, không đồng thời thay cả bố trí, thuật toán, số phần tử và kiểu số. Mỗi thí nghiệm nên chỉ thay **một yếu tố chủ đích**, hoặc dùng thiết kế thí nghiệm phân tích riêng tác động từng yếu tố.

### 4.1. Chọn ba loại workload làm đối chứng

| Workload | Mẫu truy cập | Giả thuyết có thể kiểm chứng |
| --- | --- | --- |
| **Quét tuần tự** | `a[0], a[1], a[2], ...` | Tận dụng cache line, phần cứng có thể prefetch dễ hơn. |
| **Truy cập theo hoán vị** | `a[index[i]]` với `index[]` được xáo trộn | Với working set lớn, có thể giảm spatial locality. |
| **Dùng lại theo khối** | Lặp xử lý nhiều lần một tile nhỏ | Có thể tăng temporal locality nếu working set vừa cache. |

Đặc biệt, truy cập theo hoán vị **không tự tạo thêm hoặc bớt giá trị**: nó đổi thứ tự đọc nhưng vẫn đọc mỗi phần tử đúng một lần. Điều này giúp kiểm tra tính đúng của phép tổng số nguyên.

### 4.2. Các yếu tố gây nhiễu cần giữ ổn định

- **Khối lượng dữ liệu:** cùng số dòng và cùng tập giá trị nghiệp vụ.
- **Kiểu dữ liệu:** không cùng lúc đổi `Integer` sang `int` nếu chỉ muốn kiểm tra thứ tự đọc.
- **Phép tính:** giữ cùng vòng tính, cùng điều kiện nhánh, cùng cách xử lý overflow.
- **Cấp phát:** tạo mảng và hoán vị **trước vùng benchmark** nếu muốn đo lõi truy cập.
- **JIT và CPU:** đủ warmup; theo dõi JDK, phiên bản, CPU frequency, power state, số luồng.
- **Cache nóng/lạnh:** biết thí nghiệm có lặp lại trên cùng vùng nhớ hay không; đo nhiều kích thước.
- **GC và đồng bộ:** không so sánh phiên bản có GC/lock khác nhau rồi quy hết khác biệt cho locality.
- **Kết quả:** buộc máy dùng giá trị tổng, tránh dead-code elimination.

## 5. Ví dụ Java 17: cùng dữ liệu, hai thứ tự duyệt

Ta giả định cần tính tổng một cột số lượng đã chuẩn hóa, mỗi giá trị là số nguyên không âm. Với `int[]`, giá trị nằm liên tục trong một mảng. Một mảng `order[]` xác định thứ tự duyệt.

Hợp đồng:

1. Mỗi phần tử `values[i]` mang **cùng đơn vị và miền giá trị**; ví dụ số lượng sản phẩm không âm.
2. `order` là hoán vị của mọi chỉ số từ `0` đến `N-1`, không lặp/thiếu dòng.
3. Sử dụng `long` để tránh tràn `int` trong ví dụ; với bài toán thực, phải kiểm tra miền `long`.
4. Một thread giữ quyền sở hữu dữ liệu trong khi chạy, không có thao tác sửa mảng đồng thời.
5. Hai cách duyệt cho **cùng tổng**, nhưng có thể khác đặc tính truy cập và thời gian.

### 5.1. Chương trình Java 17 độc lập

```java
import java.util.Random;

public final class LocalityExperiment {
    static int[] sequentialOrder(int size) {
        int[] order = new int[size];
        for (int i = 0; i < size; i++) {
            order[i] = i;
        }
        return order;
    }

    static int[] shuffledOrder(int size, long seed) {
        int[] order = sequentialOrder(size);
        Random rng = new Random(seed);
        for (int i = size - 1; i > 0; i--) {
            int j = rng.nextInt(i + 1);
            int tmp = order[i];
            order[i] = order[j];
            order[j] = tmp;
        }
        return order;
    }

    static void verifyPermutation(int[] order, int size) {
        if (order.length != size) {
            throw new IllegalArgumentException("Sai số phần tử của order");
        }
        boolean[] seen = new boolean[size];
        for (int index : order) {
            if (index < 0 || index >= size || seen[index]) {
                throw new IllegalArgumentException(
                    "Chỉ số sai hoặc trùng: " + index);
            }
            seen[index] = true;
        }
    }

    static long sumByOrder(int[] values, int[] order) {
        long sum = 0L;
        for (int i = 0; i < order.length; i++) {
            sum += values[order[i]];
        }
        return sum;
    }

    public static void main(String[] args) {
        final int size = 1_000_000;
        int[] values = new int[size];
        for (int i = 0; i < size; i++) {
            values[i] = (i * 31) & 1023;
        }

        int[] sequential = sequentialOrder(size);
        int[] shuffled = shuffledOrder(size, 2026L);
        verifyPermutation(sequential, size);
        verifyPermutation(shuffled, size);

        long seqSum = sumByOrder(values, sequential);
        long shuffledSum = sumByOrder(values, shuffled);
        if (seqSum != shuffledSum) {
            throw new AssertionError("Đổi thứ tự làm thay đổi kết quả");
        }
        System.out.println("Same sum: " + seqSum);
    }
}
```

Trong chương trình này, các chỉ số của `sequential` và `shuffled` đều dùng cùng `int[] values`. Không có boxing theo phần tử, object node hoặc tạo dữ liệu mới bên trong `sumByOrder`. Duyệt `sequential` có xu hướng đọc các địa chỉ gần nhau; duyệt `shuffled` sẽ rải các địa chỉ theo một hoán vị, đặc biệt đáng chú ý khi mảng lớn hơn cache.

**Đây chưa phải phép đo hiệu năng.** Chương trình chỉ xác minh đầu ra giống nhau. Không nên thêm một lần đo `System.nanoTime()` ở `main` rồi công bố kết quả ổn định: thời gian một vòng có thể bị ảnh hưởng bởi JIT warmup, tần số CPU, bộ nhớ đã có trong cache, GC và tải nền.

### 5.2. Vì sao dùng hoán vị chứ không lấy chỉ số ngẫu nhiên độc lập?

Nếu viết `values[rng.nextInt(size)]` cho mỗi vòng, một số vị trí sẽ bị đọc nhiều lần còn một số không được đọc. Khi đó hai cách duyệt **không còn cùng khối lượng dữ liệu nghiệp vụ** và tổng cũng có thể khác. Hoán vị Fisher–Yates đảm bảo mỗi vị trí xuất hiện **đúng một lần**; đây là điều kiện đối chứng quan trọng.

Với số thực dấu phẩy động, đổi thứ tự cộng có thể làm kết quả bị làm tròn khác nhau. Ví dụ dùng số nguyên `int` và tổng `long` nhằm giữ tính xác định; không được chuyển tính chất này sang mọi nghiệp vụ.

## 6. JMH: đo vòng lặp đã warmup thay vì dựa vào một lần chạy

**JMH (Java Microbenchmark Harness)** là một công cụ đo microbenchmark JVM. Nó quản lý warmup, iteration, fork và việc tiêu thụ đầu ra để giảm một số lỗi đo phổ biến. Đây là **thư viện ngoài JDK**, cần cấu hình dependency/plugin JMH cho dự án trước khi chạy; code sau minh họa cấu trúc một benchmark Java.

### 6.1. Benchmark so sánh thứ tự truy cập

```java
import java.util.Random;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MILLISECONDS)
@Warmup(iterations = 4)
@Measurement(iterations = 6)
@Fork(2)
public class LocalityBench {
    @Param({"65536", "4194304"})
    public int size;

    private int[] values;
    private int[] sequential;
    private int[] shuffled;

    @Setup(Level.Trial)
    public void prepare() {
        values = new int[size];
        sequential = new int[size];
        shuffled = new int[size];

        for (int i = 0; i < size; i++) {
            values[i] = (i * 31) & 1023;
            sequential[i] = i;
            shuffled[i] = i;
        }
        Random rng = new Random(2026L);
        for (int i = size - 1; i > 0; i--) {
            int j = rng.nextInt(i + 1);
            int tmp = shuffled[i];
            shuffled[i] = shuffled[j];
            shuffled[j] = tmp;
        }
    }

    private long sum(int[] order) {
        long total = 0L;
        for (int i = 0; i < order.length; i++) {
            total += values[order[i]];
        }
        return total;
    }

    @Benchmark
    public long sequentialIndexed() {
        return sum(sequential);
    }

    @Benchmark
    public long shuffledIndexed() {
        return sum(shuffled);
    }
}
```

Thiết kế trên có vài ưu điểm:

- Hai benchmark gọi **cùng một phương thức** `sum` và xử lý đúng `size` phần tử; chỉ thay nội dung của `order`.
- `values` và hai mảng chỉ số được tạo trong `@Setup(Level.Trial)`, không cộng thời gian shuffle vào mỗi phép đo.
- `@Param` thử một trường hợp khoảng **256 KiB dữ liệu giá trị** và một trường hợp khoảng **16 MiB** (`int` 4 byte), chưa kể các mảng chỉ số và overhead. Đây không phải cách phân loại chính xác “vừa L1/vượt LLC” cho mọi CPU.
- JMH tiêu thụ kết quả trả về của `@Benchmark` theo harness, giúp tránh bị xóa toàn bộ phép tính không quan sát được. Vẫn nên kiểm thử giá trị kết quả bằng unit test riêng.
- `Scope.Thread` cấp dữ liệu riêng cho các thread benchmark, giảm nguy cơ tranh chấp mutable input. Nó **không mô phỏng** nhiều thread cùng tranh băng thông bộ nhớ của ứng dụng thật.

Nếu chỉ muốn đo **truy cập `values[]`** mà không tính cả bước đọc `order[]`, phải thiết kế thêm một benchmark vòng lặp tuần tự trực tiếp có công việc tương đương, rồi **không quy toàn bộ thời gian chênh lệch cho locality**. Bản dùng `order[]` là một đối chứng tốt hơn để giữ cùng số phép truy cập gián tiếp, nhưng còn overhead của mảng chỉ số và cách CPU xử lý hai stream khác nhau.

### 6.2. Các biến thể cần đo riêng

| Biến thể | Thay đổi chủ đích | Điều được kiểm tra |
| --- | --- | --- |
| Tuần tự chỉ số so với hoán vị | Thứ tự `order[]` | Ảnh hưởng của mẫu địa chỉ khi khối lượng tính tương đương. |
| Quét trực tiếp so với quét bằng chỉ số tuần tự | Có/không mảng chỉ số | Chi phí indirection, không chỉ cache locality. |
| `int[]` so với `List<Integer>` | Kiểu phần tử và bố trí | Boxing, tham chiếu, GC và locality kết hợp. |
| AoS so với SoA | Bố trí các trường được đọc | Tập byte sử dụng, số lần dereference, chi phí đổi layout. |
| Duyệt toàn bảng so với tile | Trật tự tái sử dụng dữ liệu | Temporal locality và working set. |
| Một luồng so với nhiều luồng | Mức tranh băng thông và coherence | Scalability, contention và nguy cơ false sharing. |

Không gộp các thử nghiệm khác nhau thành một kết luận “prefetch tốt hơn” nếu mỗi thí nghiệm đã thay nhiều yếu tố. Hãy ghi rõ cái gì là **nguyên nhân đang kiểm tra**.

## 7. Đọc kết quả đúng: thời gian, miss và băng thông

Kết quả giả định trong một báo cáo thí nghiệm cần phân biệt **đã đo** và **suy luận**. Mẫu bảng ghi chép:

| Cột báo cáo | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| CPU/JDK/JVM/flags | Cấu hình chạy | Chạy lại sau khi thay phiên bản hoặc phần cứng. |
| `size` và tổng byte/working set | Quy mô thử nghiệm | Gồm cả mảng chỉ số, kết quả, object và metadata. |
| Thời gian trên lần gọi | ms/op trong JMH | Cùng số phần tử trong cùng bộ tham số. |
| Thời gian trên phần tử | ns/element | Có thể tính `ms/op × 10^6 / size`; không so sánh khác size bằng ms/op đơn thuần. |
| L1D và LLC misses theo event | Số sự kiện ở counter đã chọn | Ghi nguyên văn tên event và phạm vi. |
| Miss rate hoặc MPKI | Tỉ lệ cùng phạm vi hoặc miss/1.000 lệnh | Không chia nhầm counter ở các cấp khác nhau. |
| Bandwidth, stalls | Chỉ dấu giới hạn bộ nhớ | Chỉ kết luận khi counter tin cậy. |
| Allocation và GC | Chi phí JVM | JFR/JMH GC profiler hỗ trợ khi cần. |
| Kiểm thử kết quả | Bằng nhau theo hợp đồng | Đầu ra đúng trước khi chấp nhận tối ưu. |

### 7.1. Một ví dụ diễn giải giả định

Giả sử một bộ đo **đáng tin cậy và cùng loại sự kiện** ghi:

| Số liệu giả định | Tuần tự | Hoán vị |
| --- | ---: | ---: |
| Số phần tử xử lý | 4.194.304 | 4.194.304 |
| Lượt truy cập L1D thuộc định nghĩa counter | 20.000.000 | 20.000.000 |
| L1D misses thuộc cùng định nghĩa | 2.000.000 | 6.000.000 |
| L1D miss rate từ hai dòng trên | 10% | 30% |

Đây là **số liệu hư cấu để tập diễn giải**, không phải dự báo benchmark `LocalityBench` trên máy bất kỳ. Nó gợi ý bản hoán vị có nhiều L1 miss hơn; nhưng **chưa chứng minh thời gian tăng do L1 miss**, vì cần kiểm tra thời gian, L2/LLC, độ trễ chờ, throughput và độ tin cậy của counter.

Để tính MPKI phải có **retired instructions** trong cùng phạm vi đo, không được dùng số lượt truy cập L1D thay cho số lệnh. Nếu CPU hoặc công cụ không cung cấp cặp event tương ứng, **không công bố miss rate đó**; có thể báo số raw event và giới hạn nguồn.

### 7.2. Một tỉ lệ miss thấp có thể đánh lừa

Giả sử thuật toán A đọc 10 triệu phần tử với mỗi phần tử làm một phép tính; thuật toán B duyệt 100 triệu phần tử, nhưng nhiều lần đọc lại cache nóng. B có thể có miss rate thấp hơn A nhờ tái sử dụng dữ liệu, **nhưng vẫn chậm hơn do xử lý lượng công việc lớn hơn**.

So sánh cần chuẩn hóa theo **đơn vị công việc nghiệp vụ**: dòng đơn đã xử lý, entity cập nhật hay byte dữ liệu phân tích; không chỉ theo tổng lệnh hoặc tổng cache reference.

### 7.3. Phân biệt bão hòa băng thông với latency

Nếu dữ liệu được đọc liên tục, prefetch hoạt động tốt và CPU có thể phát nhiều request, vòng quét có thể bị giới hạn bởi **memory bandwidth**. Khi đó giảm một số loại miss không nhất thiết làm thời gian giảm.

Nếu mỗi lần tải `next` phải chờ nút trước (pointer chasing), nhiều request không thể bắt đầu song song; chương trình có thể bị giới hạn bởi **latency** ngay cả khi băng thông DRAM tổng thể chưa cao.

Vì thế, trước khi tối ưu:

1. Xem các phép đọc có độc lập hay bị phụ thuộc địa chỉ.
2. Đo bandwidth và memory stall/MLP nếu có counter phù hợp.
3. Kiểm tra CPU đang chờ bộ nhớ hay bị giới hạn bởi phép tính/JIT.
4. Kiểm thử một thay đổi nhỏ có tính đảo ngược.

## 8. Working set, warm cache, cold cache và TLB

**Working set** là tập dữ liệu thực sự được đụng tới trong một khoảng công việc. Dung lượng dữ liệu được cấp phát **không nhất thiết** bằng working set: một mảng 1 GB có thể chỉ truy cập 1 MB, còn một thao tác join có thể nhảy giữa nhiều bảng nhỏ mà tổng tập truy cập vượt cache.

Các tình huống cần phân biệt:

- **Warm cache:** dữ liệu đã được truy cập trước đó và vẫn còn trong một số cache.
- **Cold cache:** lần truy cập cần tải từ cấp xa hơn, tùy trạng thái cache và trang nhớ.
- **Streaming:** đọc một tập lớn ít tái sử dụng, prefetch và bandwidth là các yếu tố quan trọng.
- **Temporal reuse:** xử lý nhiều phép trên một khối nhỏ để giữ dữ liệu gần CPU.

Không thể đơn giản “xóa cache CPU” bằng lệnh portable Java trước mỗi lần benchmark; các cách tạo cache-cold conditions thường có chi phí và phụ thuộc nền tảng. Hãy mô tả rõ thí nghiệm đo trạng thái nào, thay vì nói “cache cold” khi chỉ vừa tạo mảng.

### 8.1. TLB và bộ nhớ ảo

CPU phải dịch địa chỉ ảo sang địa chỉ vật lý. Bộ đệm dịch địa chỉ **TLB** có dung lượng hữu hạn. Nếu truy cập ngẫu nhiên trải trên rất nhiều trang, **DTLB miss/page walk** có thể góp phần tăng thời gian, độc lập một phần với data cache miss.

Ví dụ, với trang 4 KiB và `int` 4 byte, một trang có thể chứa tới khoảng **1.024 giá trị `int`** trong phần payload. Bước nhảy một trang mỗi lần thường làm tăng số trang đang hoạt động hơn duyệt liên tiếp. Nhưng trang thực tế còn phụ thuộc hệ điều hành, cấp phát, huge pages và cách dữ liệu được bố trí; đây là mô hình trực giác, không phải đo đếm trang đã dùng.

Nếu số liệu cho thấy DTLB misses tăng, xem xét lại working set, stride và phân vùng công việc. Không vội bật huge pages hoặc pin thread nếu chưa đánh giá chi phí, quyền hệ thống và khả năng di động.

### 8.2. Tập dữ liệu nhỏ không đủ chứng minh locality

Một bảng `N = 1024` có thể nằm trọn trong cache; kết quả không cho biết nhiều về workload thực tế có hàng triệu phần tử. Hãy đo **một dải kích thước**:

- Nhỏ hơn L1D dự kiến (bao gồm tất cả mảng liên quan).
- Lớn hơn L1D nhưng có thể nằm trong L2/LLC.
- Lớn hơn LLC dự kiến.
- Gần quy mô và phân bố thật của hệ thống sản xuất.

Đừng mặc định dung lượng cache danh nghĩa bằng “kích thước tối đa hiệu quả”: các chương trình khác, cấu trúc set-associative, chia sẻ cache giữa lõi và các vùng dữ liệu phụ đều ảnh hưởng.

## 9. Kiểm chứng một tối ưu DOP: AoS, SoA và ECS

Giả sử đầu vào là một triệu bản ghi:

```java
record SensorSample(int sensorId, long measuredAt, int value,
                    boolean valid) {}

SensorSample[] samples = new SensorSample[1_000_000];
```

Trên Java 17 thông thường, `SensorSample[]` chứa **tham chiếu đến object**, không phải một mảng struct nằm inline. Một vòng chỉ tính tổng `value` có thể phải đọc mảng tham chiếu rồi truy cập mỗi object, làm tăng working set và số bước dereference.

Thử biến thể SoA:

```java
int[] sensorIds = new int[count];
long[] measuredAt = new long[count];
int[] values = new int[count];
boolean[] valid = new boolean[count];

long total = 0L;
for (int i = 0; i < count; i++) {
    if (valid[i]) {
        total += values[i];
    }
}
```

SoA giúp phép tính trên hai cột `valid` và `values` không phải đụng các cột khác ở mỗi lượt. Nhưng nó cũng có các đánh đổi:

- **Tính đúng:** mọi cột phải giữ cùng ánh xạ hàng; xóa/sắp xếp một cột riêng sẽ làm hỏng dữ liệu.
- **Trạng thái thiếu:** `valid[i] = false` khác `values[i] = 0` đã đo; không đánh mất semantics.
- **Quyền sở hữu:** các buffer mutable phải nằm trong snapshot hoặc vùng độc quyền, không phát tán cho nơi khác sửa bất ngờ.
- **Chi phí chuyển đổi:** nếu mỗi request phải dựng SoA từ hàng triệu object rồi xuất lại object, allocation/copy có thể lấn át phần tính toán.
- **Không bảo đảm vectorization:** mảng primitive tạo điều kiện nhưng JIT/SIMD thực tế phải được đo.

### 9.1. Tạo kế hoạch đo riêng cho AoS → SoA

| Bước | Yêu cầu |
| --- | --- |
| Baseline | Đo vòng tính AoS, throughput và allocation trên tập dữ liệu chuẩn. |
| Biến thể | SoA với cùng trường, kiểu, số dòng, nhánh và tổng logic. |
| Kiểm thử | Kết quả như nhau với `value = 0`, thiếu, giá trị biên và mọi khóa dòng. |
| Phân tách | Đo riêng chi phí `AoS → SoA` và chi phí **quét sau chuyển đổi**. |
| Counter | L1D/LLC/TLB, memory stalls, bandwidth nếu sự kiện đáng tin. |
| Toàn pipeline | Tính cả serialization, GC, peak heap và thời gian tạo snapshot. |
| Quyết định | Chỉ áp dụng nếu cải thiện toàn pipeline phù hợp yêu cầu và không phá hợp đồng. |

### 9.2. ECS: data locality phụ thuộc cách engine lưu component

Trong **Entity Component System**, một system có thể duyệt `Position` và `Velocity` trên những entity có đủ hai component. Chunk/archetype dày đặc có thể giúp duyệt tuần tự, nhưng:

- Một system truy cập ngẫu nhiên component của entity khác bằng ID vẫn có thể tạo cache miss.
- Entity di chuyển giữa archetype làm thay đổi chỉ số vật lý; phải cập nhật bảng ánh xạ.
- Việc thêm/xóa component có thể làm chunk phân mảnh hoặc gây di chuyển dữ liệu.
- Hai system ghi chung component cần lịch chạy, phân vùng hoặc double buffering.

Vì vậy, **không thể nói “ECS cache-friendly” chỉ dựa trên tên mô hình**. Hãy xây benchmark cho **đường truy cập cụ thể**: system đọc/ghi những cột nào, tần suất bao nhiêu, qua khóa nào, và có cần join với dữ liệu bên ngoài hay không.

### 9.3. Batch, SIMD và cache miss giải quyết vấn đề khác nhau

**Batch** giảm overhead điều phối và có thể giúp giữ dữ liệu cần tính ở gần nhau. **SIMD** xử lý nhiều giá trị bằng lệnh vector khi thích hợp. **Locality** giảm số byte/địa chỉ xa phải truy cập hoặc tăng khả năng tái sử dụng; **prefetch** cố tải sớm dữ liệu dự kiến cần.

Chúng có thể hỗ trợ nhau nhưng không đồng nghĩa:

- Một phép xử lý theo batch vẫn có thể dùng truy cập ngẫu nhiên.
- Một vòng có khả năng SIMD vẫn có thể bị băng thông giới hạn.
- Một vòng có cache miss thấp vẫn có thể chậm do tính toán/nhánh/GC.
- Chia batch quá lớn có thể vượt cache và tăng peak heap.
- Dữ liệu giá tiền cần kiểu số chính xác: không chuyển bừa sang `float` chỉ vì vectorization.

## 10. Những tình huống khiến kết luận đo sai

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Chia cache misses cho retired instructions rồi gọi là miss rate | Thực chất gần MPKI/tỉ lệ mỗi lệnh, không phải tỉ lệ truy cập cùng cấp | Đặt đúng tên; dùng đúng mẫu số cho miss rate. |
| Dùng generic `cache-misses` coi là L1D misses | Ý nghĩa event phụ thuộc CPU/PMU | Tra mô tả event, lưu CPU và tên counter. |
| Đo hai bản với số phần tử khác nhau | Khác khối lượng công việc | Dùng cùng dữ liệu; chuẩn hóa ns/element. |
| So sánh tuần tự với lấy mẫu stride bỏ qua phần tử | Khác tổng và lượng công việc | Dùng hoán vị nếu cần đọc mỗi phần tử đúng một lần. |
| Cho thời gian shuffle vào một benchmark | Đo công việc chuẩn bị, không chỉ truy cập | Chuẩn bị tại `@Setup`; đo conversion riêng. |
| Chạy một vòng `System.nanoTime()` | JIT warmup, CPU frequency và cache gây nhiễu | JMH, nhiều lần/fork, ghi độ phân tán. |
| Dùng tập quá nhỏ | Dữ liệu nằm hoàn toàn trong cache | Thử nhiều size và working set thực. |
| Chỉ nhìn L1 miss, bỏ thời gian thực | Miss có thể được L2 phục vụ nhanh | Đo ns/element, LLC, stalls/bandwidth. |
| Thay object bằng primitive và thứ tự duyệt cùng lúc | Không biết cải thiện do yếu tố nào | Tách thử nghiệm layout và order. |
| Bỏ GC hoặc allocation khi chuyển sang SoA | End-to-end có thể chậm hơn | Đo chuyển đổi, peak heap và GC. |
| Coi `perf stat` bọc JMH là counter chính xác của thân `@Benchmark` | Bao gồm harness/JIT/warmup | Profile đúng giai đoạn, báo phạm vi đo. |
| Đánh đồng trượt TLB với trượt cache dữ liệu | Hai hệ thống và counter khác nhau | Ghi riêng DTLB misses và L1D/LLC. |
| Kết quả tăng tốc nhưng dữ liệu thiếu bị biến thành 0 | Sai hợp đồng nghiệp vụ | Dùng bitmap/Optional và kiểm thử bất biến. |

## 11. Quy trình thực hành 8 bước để kiểm chứng giả thuyết

1. **Xác định phép tính và tiêu chí thành công.** Ví dụ “tổng số lượng hợp lệ của 4 triệu dòng”, kết quả đúng và p95 dưới ngưỡng mục tiêu.
2. **Viết bất biến trước.** Giữ nguyên dữ liệu, đơn vị, trạng thái `null`, ánh xạ khóa, thứ tự nghiệp vụ nếu cần.
3. **Đo baseline end-to-end.** Thời gian, throughput, peak heap, GC; dùng profiler tìm đoạn nóng.
4. **Đặt giả thuyết cụ thể.** Ví dụ “vòng đọc gián tiếp làm cache/TLB misses tăng khi working set vượt LLC”.
5. **Tạo đối chứng một biến.** Cùng kiểu, cùng phép tính, cùng kích thước, chỉ đổi thứ tự đọc hoặc chỉ đổi layout.
6. **Đo đa tầng.** JMH với warmup và size khác nhau; bộ đếm PMU thích hợp khi có hỗ trợ; ghi cùng CPU/JDK/flags.
7. **Đánh giá kết quả và giả thuyết cạnh tranh.** Misses, bandwidth, stalls, IPC, branch, allocation/GC; phân biệt tương quan và quan hệ nhân quả.
8. **Quyết định và kiểm thử lại trong hệ thống.** Kiểm tra tính đúng, chi phí copy, độ trễ toàn pipeline, độ bền sau nâng cấp JVM/phần cứng.

### Mẫu ghi chép một thí nghiệm

```text
Giả thuyết:
Phép biến đổi/đầu ra và bất biến cần giữ:
Đường truy cập nghi ngờ: sequential / stride / indexed / pointer:
Thay đổi duy nhất giữa baseline và variant:
Kích thước dữ liệu, số hàng, byte, working set:
CPU, OS, JDK/JVM, GC, flags, số thread:
Warmup, iteration, fork và cách tiêu thụ đầu ra:
Thời gian ms/op, ns/element, phân bố lần chạy:
Counter có tên event chính xác; numerator/denominator:
L1D miss rate / LLC miss rate / MPKI (nếu đo được):
Memory stalls, bandwidth, DTLB misses (nếu hỗ trợ):
Allocation, GC, peak heap, chi phí chuyển đổi:
Tính đúng kết quả; thử null, 0, overflow, dữ liệu biên:
Kết luận được hỗ trợ; điều chưa chứng minh:
Quyết định giữ/bỏ tối ưu và điều kiện đo lại:
```

**Bài tập thực hành.** Một dịch vụ telemetry nhận mỗi phút một triệu bản ghi gồm `{deviceId, timestampMillis, reading?}`, với `reading?` có thể thiếu và `0` là giá trị hợp lệ. Dữ liệu được dùng để tính tổng, đếm số phép đo hợp lệ và phát hiện thiết bị bất thường.

1. Đặt **hai giả thuyết riêng**: (a) quét tuần tự SoA tốt hơn truy cập theo hoán vị; (b) SoA giảm overhead so với `List<Sample>`. Viết rõ mỗi giả thuyết sẽ bị bác bỏ bởi kết quả nào.
2. Thiết kế đầu vào và đầu ra bảo toàn `deviceId`, thời điểm và trạng thái thiếu. Lập danh sách các kiểm thử đúng–sai trước tối ưu.
3. Viết JMH cho quét tuần tự và hoán vị, đảm bảo mỗi hàng được đọc đúng một lần. Thử nhiều kích thước sao cho có trường hợp nhỏ và lớn hơn cache dự kiến.
4. Giả sử một bộ đếm **cùng loại truy cập** cho thấy 12 triệu misses trên 80 triệu references: tính miss rate; nếu có 600 triệu retired instructions, tính MPKI. Giải thích vì sao hai chỉ số khác nhau.
5. Đề xuất cách thu thập L1D/LLC và DTLB counters trên CPU/OS triển khai. Ghi những gì **không thể kết luận** khi chỉ có `cache-misses` generic.
6. Đo riêng chi phí đổi AoS sang SoA, GC và peak heap. Nêu trường hợp SoA nhanh hơn trong vòng tính nhưng chậm hơn end-to-end.
7. Nếu hệ thống chuyển sang ECS, hãy mô tả benchmark riêng cho system chỉ đọc `Position` và system tra cứu ngẫu nhiên nhiều entity, rồi phân biệt locality với SIMD.

**Kết luận:** Tỉ lệ cache miss là **một bằng chứng**, không phải câu trả lời đầy đủ cho bài toán hiệu năng. Muốn kiểm chứng giả thuyết về tính cục bộ, cần dùng **tử số và mẫu số đúng phạm vi, workload tương đương, phép đo lặp lại và đầu ra được xác thực**. Đọc tuần tự, SoA, chunk ECS hay batch có thể cải thiện locality, nhưng mỗi tối ưu phải được đo trên CPU/JVM thực và đánh giá cùng bandwidth, latency, TLB, GC và chi phí chuyển đổi. Nguyên tắc DOP vẫn là **giữ hợp đồng dữ liệu và trạng thái rõ ràng trước, tối ưu dựa trên bằng chứng sau**.
