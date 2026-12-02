# Giới hạn băng thông bộ nhớ và giới hạn năng lực tính toán

Một chương trình song song có thể dùng nhiều lõi CPU hoặc GPU nhưng tốc độ vẫn không tăng tương ứng. Nguyên nhân thường là các đơn vị tính toán phải chờ dữ liệu, hoặc bộ nhớ không thể cung cấp dữ liệu đủ nhanh. Ngược lại, một kernel có nhiều phép toán trên mỗi byte dữ liệu có thể đạt giới hạn của năng lực tính toán trước khi bão hòa băng thông bộ nhớ.

Hai giới hạn quan trọng là **compute throughput** (năng lực thực hiện phép toán mỗi giây) và **memory bandwidth** (lượng dữ liệu có thể chuyển giữa bộ nhớ và bộ xử lý mỗi giây). Mô hình **Roofline** kết hợp hai đại lượng này với *arithmetic intensity* để dự đoán trần hiệu năng của kernel. Mô hình giúp trả lời nên tối ưu phép toán hay giảm lượng dữ liệu phải di chuyển.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt FLOP/s, memory bandwidth, memory latency và throughput.
- Ước lượng năng lực tính toán đỉnh từ số lõi, tần số, SIMD và FMA.
- Ước lượng băng thông lý thuyết từ tốc độ truyền và số kênh bộ nhớ.
- Giải thích vì sao băng thông đo được thường thấp hơn giới hạn lý thuyết.
- Tính arithmetic intensity từ số phép toán và lượng byte di chuyển.
- Dùng Roofline và ridge point để phân loại kernel compute-bound hoặc bandwidth-bound.
- Phân biệt bandwidth-bound với latency-bound.
- Giải thích tác động của cache, NUMA, false sharing và memory-level parallelism.
- Phân tích vì sao tăng số luồng có thể làm hiệu năng dừng tăng khi băng thông bão hòa.
- Chọn kỹ thuật tối ưu như tiling, blocking, fusion, SIMD và data reuse.
- Đo hiệu năng bằng benchmark và hardware counters một cách có kiểm soát.
- Đánh giá giới hạn của Roofline khi có dependency, đồng bộ hoặc chi phí hệ thống khác.

## 1. Hai nguồn giới hạn hiệu năng

Một bộ xử lý chỉ thực hiện được phép toán khi toán hạng đã sẵn sàng. Nếu dữ liệu nằm trong register hoặc cache gần lõi, việc cung cấp dữ liệu có thể rất nhanh. Nếu dữ liệu phải lấy từ DRAM, bộ xử lý có thể phải chờ lâu hơn và tiêu thụ năng lượng đáng kể cho việc di chuyển dữ liệu.

Hai câu hỏi cần đặt ra khi phân tích một kernel:

- Bộ xử lý có thể thực hiện tối đa bao nhiêu phép toán mỗi giây?
- Hệ thống bộ nhớ có thể cung cấp tối đa bao nhiêu byte mỗi giây cho kernel?

Ví dụ:

- Nhân ma trận được blocking tốt có thể tái sử dụng dữ liệu nhiều lần trong cache; số phép toán trên mỗi byte đọc từ DRAM cao và kernel có thể bị giới hạn bởi năng lực tính toán.
- Cộng hai vector rồi ghi kết quả đọc nhiều byte nhưng chỉ thực hiện vài phép toán; kernel thường bị giới hạn bởi băng thông bộ nhớ.
- Duyệt linked list theo pointer phụ thuộc tuần tự có thể chờ từng lần đọc cache miss; băng thông DRAM chưa chắc bão hòa, nhưng độ trễ vẫn giới hạn tốc độ.

```mermaid
flowchart TD
    K[Kernel song song] --> W{Nút thắt chính?}
    W -->|Nhiều phép toán trên mỗi byte| C[Compute-bound<br/>Giới hạn FLOP/s]
    W -->|Nhiều byte, ít phép toán| B[Bandwidth-bound<br/>Giới hạn byte/s]
    W -->|Truy cập phụ thuộc, khó chồng lấp| L[Latency-bound<br/>Giới hạn thời gian chờ]
    C --> O1[Tối ưu SIMD, FMA, instruction mix]
    B --> O2[Giảm data movement, tăng reuse]
    L --> O3[Tăng locality, prefetch, memory-level parallelism]
```

Không nên kết luận kernel là memory-bound chỉ vì nó đọc dữ liệu từ RAM. Cần xác định bộ nhớ có thực sự bão hòa băng thông hay kernel đang bị giới hạn bởi latency, cache miss, dependency hoặc đồng bộ.

## 2. Các đại lượng hiệu năng cơ bản

### FLOP/s

FLOP/s (*floating-point operations per second*) đo số phép toán dấu phẩy động mỗi giây. Các đơn vị thường gặp:

- GFLOP/s = \(10^9\) FLOP/s.
- TFLOP/s = \(10^{12}\) FLOP/s.
- PFLOP/s = \(10^{15}\) FLOP/s.

Một phép fused multiply-add (FMA) thực hiện \(a \times b + c\) trong một instruction nhưng thường được tính là **2 FLOP**: một phép nhân và một phép cộng. Cách đếm này quan trọng khi so sánh benchmark với peak FLOP/s.

FLOP/s không đo trực tiếp số instruction. Một instruction SIMD có thể thực hiện nhiều phép toán trên nhiều lane dữ liệu; một FMA vector có thể tính nhiều phép nhân-cộng trong một chu kỳ.

### Memory bandwidth

Memory bandwidth là lượng dữ liệu được truyền qua một ranh giới bộ nhớ trong một đơn vị thời gian, thường dùng GB/s hoặc TB/s.

Theo quy ước SI:

- 1 GB/s = \(10^9\) byte/s.
- 1 TB/s = \(10^{12}\) byte/s.

Một số công cụ hiển thị GiB/s hoặc TiB/s theo cơ số 2. Khi so sánh số liệu, cần kiểm tra đơn vị để tránh chênh lệch do cách quy đổi.

### Latency và throughput

- **Latency:** thời gian từ khi phát sinh một yêu cầu đến khi có kết quả hoặc dữ liệu.
- **Throughput:** số yêu cầu hoặc lượng công việc hoàn thành trong một đơn vị thời gian.
- **Bandwidth:** throughput đo theo lượng dữ liệu truyền mỗi giây.

Một bộ nhớ có thể có bandwidth cao nhưng latency của một lần truy cập vẫn đáng kể. Khi nhiều request độc lập được xử lý đồng thời, hệ thống có thể đạt throughput lớn dù mỗi request riêng lẻ phải chờ một khoảng thời gian.

### Ví dụ về latency và bandwidth

Giả sử một kênh có thể truyền 100 GB/s nhưng một lần đọc DRAM có latency 80 ns. Nếu chương trình chỉ phát một yêu cầu đọc rồi chờ kết quả trước khi phát yêu cầu tiếp theo, nó không tận dụng được toàn bộ băng thông. Nếu chương trình có nhiều yêu cầu độc lập đang chờ, memory controller có thể phục vụ chúng xen kẽ và tăng throughput.

## 3. Năng lực tính toán đỉnh của CPU

Năng lực tính toán đỉnh lý thuyết phụ thuộc vào số lõi, tần số, số lane SIMD, số đơn vị thực thi và số phép toán mỗi instruction.

Một cách ước lượng đơn giản:

\[
P_{peak}=N_{core}\times f\times N_{unit}\times N_{lane}\times FLOP_{lane/cycle}
\]

Trong đó:

- \(N_{core}\): số lõi có thể thực hiện workload.
- \(f\): tần số hoạt động, tính bằng chu kỳ/giây.
- \(N_{unit}\): số đơn vị thực thi phù hợp trên mỗi lõi.
- \(N_{lane}\): số phần tử dữ liệu trong một vector instruction.
- \(FLOP_{lane/cycle}\): số phép toán được tính cho mỗi lane trong một chu kỳ.

Đây là mô hình ước lượng. CPU thực tế có thể bị giới hạn bởi instruction mix, dependency, power limit, thermal throttling, tần số turbo, số lõi đang hoạt động và khả năng phát lệnh của front end.

### Ví dụ: CPU 8 lõi với hai đơn vị FMA vector

Giả sử một CPU có:

- 8 lõi.
- Tần số duy trì 2,5 GHz.
- Mỗi lõi có thể phát 2 lệnh FMA 256-bit mỗi chu kỳ cho workload phù hợp.
- Vector 256-bit chứa 4 số double 64-bit.
- Mỗi lane FMA được tính là 2 FLOP.

Số FLOP mỗi chu kỳ trên một lõi:

\[
2\ units\times4\ lanes\times2\ FLOP=16\ FLOP/cycle
\]

Năng lực đỉnh ước lượng:

\[
8\times2.5\times10^9\times16=320\times10^9\ FLOP/s
\]

Tức khoảng **320 GFLOP/s FP64** theo các giả định trên. Đây không phải lời hứa rằng mọi chương trình sẽ đạt được con số đó. Kernel phải có đủ phép FMA độc lập, dữ liệu sẵn sàng và không bị giới hạn bởi băng thông hoặc các tài nguyên khác.

### SIMD và FMA làm thay đổi peak như thế nào?

SIMD (*Single Instruction, Multiple Data*) áp dụng cùng một instruction lên nhiều phần tử. Với vector rộng hơn, một instruction có thể xử lý nhiều lane hơn. FMA gộp phép nhân và cộng thành một instruction, thường cho kết quả chính xác hơn so với hai phép làm tròn riêng và tăng throughput phép toán.

Peak FLOP/s thường được công bố theo kiểu dữ liệu cụ thể, chẳng hạn FP64, FP32, FP16 hoặc số nguyên. Không thể so sánh trực tiếp peak FP16 với hiệu năng FP64 nếu không xét yêu cầu chính xác của workload.

## 4. Ước lượng băng thông bộ nhớ lý thuyết

Với bộ nhớ DDR, dữ liệu được truyền ở cả cạnh lên và cạnh xuống hoặc theo tốc độ transfer đã công bố. Thông số thường dùng là MT/s (*mega-transfers per second*), không phải MHz của clock cơ bản.

Với một kênh có bus dữ liệu rộng 64 bit (8 byte):

\[
B_{channel}=TransferRate\times8\ bytes
\]

Nếu DDR có tốc độ 5600 MT/s:

\[
5600\times10^6\ transfers/s\times8\ bytes=44.8\ GB/s
\]

Với 4 kênh giống nhau, giới hạn lý thuyết tổng là:

\[
B_{peak}=4\times44.8=179.2\ GB/s
\]

### Băng thông lý thuyết không phải băng thông ứng dụng đạt được

Hệ thống thực tế còn có chi phí và giới hạn:

- Refresh DRAM và các chu kỳ activate/precharge.
- Chuyển hướng giữa đọc và ghi.
- Hàng đợi và lịch truy cập bank/row.
- Địa chỉ truy cập không liên tục hoặc không đủ request song song.
- Cạnh tranh giữa các core, thiết bị và tác nhân DMA.
- Giới hạn bộ điều khiển, socket, NUMA link hoặc cấu hình BIOS.
- Giới hạn công suất, nhiệt độ và tần số.

Vì vậy, cần đo **sustainable bandwidth** của chính nền tảng và workload thay vì lấy thông số lý thuyết làm số đo thực tế.

## 5. Phân cấp bộ nhớ và ranh giới băng thông

CPU không chỉ truy cập một loại bộ nhớ. Dữ liệu có thể đi qua nhiều tầng:

```mermaid
flowchart TD
    R[Registers] --> L1[L1 cache]
    L1 --> L2[L2 cache]
    L2 --> L3[L3 / LLC]
    L3 --> M[Local DRAM]
    L3 --> I[Inter-socket link]
    I --> N[Remote NUMA DRAM]
```

Thông thường:

- Register có latency thấp nhất và được instruction truy cập trực tiếp.
- L1 cache rất gần lõi, nhỏ và có bandwidth cao.
- L2 lớn hơn L1 nhưng thường có latency cao hơn.
- L3/LLC có thể được chia sẻ giữa nhiều lõi.
- DRAM có dung lượng lớn hơn nhưng latency cao hơn cache.
- Trên hệ NUMA, bộ nhớ ở node khác có thể cần đi qua interconnect và có latency/bandwidth khác bộ nhớ local.

Mỗi ranh giới có một bandwidth riêng. Một kernel có thể bị giới hạn bởi băng thông L1 khi dữ liệu nằm trong cache, nhưng bị giới hạn bởi DRAM khi working set lớn hơn LLC. Vì vậy khi nói arithmetic intensity hoặc Roofline, cần nói rõ đang xét dữ liệu di chuyển qua ranh giới nào.

### Cache reuse làm giảm byte đi từ DRAM

Một giá trị được tải từ DRAM vào cache có thể được dùng nhiều lần mà không phải đọc lại từ DRAM. Nếu thuật toán giữ dữ liệu trong cache đủ lâu, lượng byte qua ranh giới DRAM giảm và arithmetic intensity tính theo DRAM tăng.

Ngược lại, truy cập tuần tự qua một mảng lớn có thể đưa gần như mọi cache line từ DRAM vào cache đúng một lần. Nếu mỗi byte chỉ dùng một lần, cache không tạo được nhiều reuse ở cấp DRAM.

## 6. Arithmetic intensity

**Arithmetic intensity (AI)** là số phép toán thực hiện trên mỗi byte dữ liệu được di chuyển qua một ranh giới bộ nhớ cụ thể:

\[
AI=\frac{FLOPs}{Bytes\ transferred}
\]

Đơn vị thường là FLOP/byte.

AI cao nghĩa là mỗi byte được đưa đến bộ xử lý phục vụ nhiều phép toán. AI thấp nghĩa là hệ thống phải chuyển nhiều dữ liệu cho một lượng phép toán nhỏ.

### Ví dụ: cộng hai vector và ghi vector kết quả

Kernel:

```c
for (size_t i = 0; i < n; ++i) {
    c[i] = a[i] + b[i];
}
```

Với mảng `double` 8 byte, mỗi phần tử cần:

- Đọc `a[i]`: 8 byte.
- Đọc `b[i]`: 8 byte.
- Ghi `c[i]`: 8 byte.
- Thực hiện một phép cộng: 1 FLOP.

Theo lượng dữ liệu logic của thuật toán:

\[
AI=\frac{1}{8+8+8}=0.0417\ FLOP/byte
\]

AI rất thấp; kernel thường bị giới hạn bởi băng thông khi các mảng lớn hơn cache và dữ liệu được stream từ DRAM.

### Ví dụ: STREAM Triad

Một kernel thường dùng để đo băng thông là:

```c
for (size_t i = 0; i < n; ++i) {
    a[i] = b[i] + scalar * c[i];
}
```

Mỗi phần tử double có:

- Đọc `b[i]`: 8 byte.
- Đọc `c[i]`: 8 byte.
- Ghi `a[i]`: 8 byte.
- Một phép nhân và một phép cộng: 2 FLOP.

Theo quy ước byte logic của STREAM, lượng dữ liệu là 24 byte/phần tử:

\[
AI=\frac{2}{24}=0.0833\ FLOP/byte
\]

Lưu ý: traffic DRAM thực tế có thể cao hơn 24 byte do write allocate/read-for-ownership, writeback cache line, write combining hoặc chính sách store. Các benchmark STREAM thường báo băng thông theo quy ước byte của ba mảng; khi so sánh với hardware counters cần hiểu cách tính traffic.

### Arithmetic intensity phụ thuộc ranh giới

Nếu một kernel tải dữ liệu từ DRAM một lần rồi tái sử dụng nhiều lần trong cache, AI theo DRAM có thể cao hơn AI tính theo tổng số load/store trong mã nguồn. Khi phân tích Roofline, hãy xác định bytes được tính là:

- Byte từ DRAM đến LLC.
- Byte giữa LLC và L2.
- Byte giữa L2 và L1.
- Byte qua cache line hoặc interconnect của accelerator.

Không có một con số AI duy nhất có ý nghĩa nếu chưa nói rõ ranh giới bộ nhớ và cách đếm traffic.

## 7. Roofline model

Roofline kết hợp năng lực tính toán đỉnh và băng thông bộ nhớ để xác định trần hiệu năng của kernel.

\[
P_{attainable}\leq\min(P_{peak}, B_{memory}\times AI)
\]

Trong đó:

- \(P_{attainable}\): hiệu năng FLOP/s tối đa ước lượng cho kernel.
- \(P_{peak}\): năng lực tính toán đỉnh của CPU/GPU cho kiểu dữ liệu đang xét.
- \(B_{memory}\): băng thông bền vững qua ranh giới bộ nhớ đang xét, byte/s.
- \(AI\): arithmetic intensity, FLOP/byte qua cùng ranh giới.

Một phía của Roofline là đường xiên do giới hạn bandwidth; phía còn lại là trần ngang do giới hạn compute.

```mermaid
flowchart TD
    A[Arithmetic intensity thấp] --> B[Trần hiệu năng = B × AI]
    C[Arithmetic intensity cao] --> D[Trần hiệu năng = Ppeak]
    B --> E[Roofline: min(Ppeak, B × AI)]
    D --> E
```

### Ridge point

Điểm giao giữa đường băng thông và trần compute được gọi là **ridge point**:

\[
AI_{ridge}=\frac{P_{peak}}{B_{memory}}
\]

- Nếu \(AI < AI_{ridge}\), trần theo băng thông thấp hơn peak compute; kernel có xu hướng bandwidth-bound.
- Nếu \(AI > AI_{ridge}\), trần compute thấp hơn giới hạn theo băng thông; kernel có xu hướng compute-bound.

Đây là phân loại theo mô hình. Latency, dependency, instruction throughput, cache conflict và đồng bộ có thể khiến hiệu năng thực thấp hơn cả hai trần.

## 8. Ví dụ tính Roofline

Giả sử hệ thống có:

- Peak compute FP64: 320 GFLOP/s.
- Sustainable DRAM bandwidth: 160 GB/s.

Ridge point:

\[
AI_{ridge}=\frac{320\ GFLOP/s}{160\ GB/s}=2\ FLOP/byte
\]

### Kernel A: AI = 0,25 FLOP/byte

Trần theo băng thông:

\[
P_{memory}=160\ GB/s\times0.25\ FLOP/byte=40\ GFLOP/s
\]

So sánh 40 GFLOP/s với peak 320 GFLOP/s, trần nhỏ hơn là 40 GFLOP/s. Kernel A có xu hướng bandwidth-bound.

### Kernel B: AI = 8 FLOP/byte

Trần theo băng thông:

\[
P_{memory}=160\times8=1280\ GFLOP/s
\]

Nhưng peak compute chỉ là 320 GFLOP/s. Trần theo Roofline là 320 GFLOP/s; Kernel B có xu hướng compute-bound.

| Kernel | AI (FLOP/byte) | Trần bandwidth | Peak compute | Trần Roofline | Phân loại |
|---|---:|---:|---:|---:|---|
| A | 0,25 | 40 GFLOP/s | 320 GFLOP/s | 40 GFLOP/s | Bandwidth-bound |
| B | 8 | 1.280 GFLOP/s | 320 GFLOP/s | 320 GFLOP/s | Compute-bound |

Điều quan trọng là tối ưu đúng nút thắt. Tăng số phép toán vector hóa có thể không giúp Kernel A nếu nó đã chờ DRAM. Giảm số phép toán của Kernel B có thể làm tăng tốc, nhưng giảm byte không cần thiết hoặc cải thiện vectorization cũng có thể có ích tùy vị trí kernel so với các ceiling thực tế.

## 9. Compute-bound, bandwidth-bound và latency-bound

### Compute-bound

Kernel compute-bound bị giới hạn bởi tốc độ thực thi phép toán hoặc instruction của bộ xử lý. Dấu hiệu có thể gồm:

- AI cao so với ridge point.
- Execution units phù hợp hoạt động gần mức bão hòa.
- Tăng băng thông bộ nhớ không làm kernel nhanh hơn đáng kể.
- Tối ưu SIMD, FMA, instruction scheduling hoặc giảm phép toán có thể cải thiện hiệu năng.

Ví dụ: một kernel nhân ma trận dense được blocking tốt, tái sử dụng tile trong cache/register và thực hiện nhiều phép toán trên dữ liệu đã nạp.

### Bandwidth-bound

Kernel bandwidth-bound cần chuyển nhiều byte so với số phép toán và đã sử dụng gần hết băng thông khả dụng của tầng bộ nhớ đang xét.

Dấu hiệu:

- AI thấp hơn ridge point.
- Băng thông đo được gần sustainable bandwidth của nền tảng với access pattern tương tự.
- Tăng số luồng chỉ giúp đến khi băng thông bão hòa.
- Giảm số byte, tăng reuse hoặc cải thiện layout thường hiệu quả hơn tăng số instruction thực thi.

Ví dụ: streaming vector copy, scale, triad hoặc scan qua mảng lớn.

### Latency-bound

Kernel latency-bound bị giới hạn bởi thời gian chờ của các lần truy cập phụ thuộc nhau. Băng thông tổng có thể thấp dù mỗi lần đọc mất nhiều thời gian.

Ví dụ:

```c
node = head;
while (node != NULL) {
    sum += node->value;
    node = node->next;
}
```

Địa chỉ node tiếp theo chỉ biết sau khi đọc node hiện tại. CPU khó phát nhiều memory request độc lập trước; một cache miss có thể chặn chuỗi tiếp theo. Tối ưu locality, bố trí dữ liệu liên tục, giảm pointer chasing hoặc tạo nhiều chuỗi độc lập có thể giúp hơn việc tăng băng thông đỉnh.

### Bảng so sánh

| Loại giới hạn | Dấu hiệu | Hướng tối ưu thường gặp |
|---|---|---|
| Compute-bound | Execution units/issue throughput bão hòa | SIMD, FMA, giảm phép toán, tối ưu instruction mix |
| Bandwidth-bound | Băng thông tầng bộ nhớ gần bão hòa | Giảm byte, reuse, blocking, fusion, data layout |
| Latency-bound | Nhiều lần chờ phụ thuộc; bandwidth chưa bão hòa | Locality, prefetch, tăng memory-level parallelism, giảm pointer chasing |

## 10. Tăng số luồng và điểm bão hòa băng thông

Khi một luồng chạy kernel stream, nó có thể chưa đủ request đồng thời để sử dụng hết băng thông DRAM. Thêm luồng giúp tăng số request outstanding và tăng throughput. Nhưng đến một điểm, memory controller và các kênh DRAM đã bão hòa.

```mermaid
flowchart TD
    T1[1 thread] --> B1[Băng thông tăng]
    T2[2-4 threads] --> B2[Băng thông tăng tiếp]
    T3[Nhiều threads] --> B3[Đạt bão hòa DRAM]
    B3 --> B4[Thêm threads: ít tăng hoặc giảm hiệu năng]
```

Giả sử băng thông đạt được theo số luồng:

| Số luồng | Băng thông đo được |
|---:|---:|
| 1 | 18 GB/s |
| 2 | 35 GB/s |
| 4 | 68 GB/s |
| 8 | 112 GB/s |
| 16 | 145 GB/s |
| 32 | 148 GB/s |

Từ 16 lên 32 luồng, số luồng tăng gấp đôi nhưng băng thông chỉ tăng rất ít. Nếu workload bandwidth-bound, 16 luồng có thể đã gần điểm hiệu quả; dùng 32 luồng còn có thể tăng overhead scheduling và contention.

### Vì sao thêm luồng có thể làm chậm?

- Băng thông DRAM đã bão hòa.
- Nhiều luồng tranh chấp cache, memory controller hoặc interconnect.
- Tăng context switching và synchronization.
- Cache line bị di chuyển giữa các core do false sharing.
- Thread placement làm tăng truy cập NUMA remote.
- Tần số mỗi core giảm khi toàn bộ package chịu tải công suất cao.

## 11. Amdahl’s law và giới hạn bộ nhớ

Amdahl’s law mô tả giới hạn speedup khi một phần chương trình không thể song song hóa:

\[
Speedup(N)=\frac{1}{(1-p)+\frac{p}{N}}
\]

Trong đó \(p\) là phần công việc có thể song song và \(N\) là số worker.

Nhưng với kernel memory-bound, có thêm giới hạn băng thông. Dù \(p\) gần 1, tốc độ vẫn có thể dừng tăng khi các worker cùng dùng hết băng thông bộ nhớ.

Một mô hình trực giác cho throughput của kernel:

\[
P(N)\leq\min(P_{compute}(N), B_{memory}(N)\times AI)
\]

Compute capacity có thể tăng theo số core trong một khoảng; memory bandwidth thường tăng chậm hơn và cuối cùng đạt trần của các channel/NUMA link. Vì vậy speedup thực tế có thể thấp hơn dự đoán Amdahl chỉ xét phần serial.

### Strong scaling và weak scaling

- **Strong scaling:** giữ nguyên kích thước bài toán, tăng số worker. Thời gian lý tưởng giảm khi thêm worker, nhưng bandwidth, synchronization và serial work làm hiệu quả giảm.
- **Weak scaling:** tăng kích thước bài toán theo số worker để giữ lượng công việc mỗi worker gần như cố định. Tổng dữ liệu tăng có thể làm memory bandwidth, capacity và interconnect trở thành giới hạn.

Khi benchmark, phải nêu rõ đang đo strong scaling hay weak scaling và working set có vượt cache hay không.

## 12. Cache, locality và data reuse

Cache giảm latency và traffic đến tầng bộ nhớ xa hơn bằng cách giữ cache line gần core. Hiệu quả phụ thuộc temporal locality và spatial locality.

- **Temporal locality:** dữ liệu vừa dùng có khả năng được dùng lại sớm.
- **Spatial locality:** dữ liệu gần địa chỉ vừa truy cập có khả năng được dùng tiếp.
- **Working set:** tập dữ liệu chương trình cần trong một giai đoạn.

Nếu working set vừa cache, kernel có thể đạt băng thông L1/L2/L3 cao hơn nhiều so với DRAM. Nếu working set lớn hơn LLC và chỉ dùng mỗi byte một lần, traffic DRAM chi phối.

### Loop tiling/blocking

Tiling chia bài toán thành các khối nhỏ để dữ liệu của khối có thể nằm trong cache hoặc register trong lúc được tái sử dụng. Đoạn mã dưới đây là pseudocode kiểu C; hàm min, kích thước mảng và cách cấp phát tile được lược giản để làm rõ thứ tự vòng lặp.

Ví dụ nhân ma trận:

```c
for (int ii = 0; ii < N; ii += B) {
    for (int jj = 0; jj < N; jj += B) {
        for (int kk = 0; kk < N; kk += B) {
            for (int i = ii; i < min(ii + B, N); ++i) {
                for (int j = jj; j < min(jj + B, N); ++j) {
                    for (int k = kk; k < min(kk + B, N); ++k) {
                        C[i][j] += A[i][k] * Bmat[k][j];
                    }
                }
            }
        }
    }
}
```

Các tile của A và B được tái sử dụng cho nhiều phép nhân-cộng trước khi bị đẩy khỏi cache. Chọn kích thước tile cần cân nhắc dung lượng cache, associativity, số register, vector width và số luồng chạy đồng thời.

### Loop fusion

Nếu hai vòng lặp liên tiếp đọc/ghi cùng mảng trung gian, có thể hợp nhất chúng để tránh ghi rồi đọc lại dữ liệu:

```c
// Hai lượt: tạo tmp, sau đó đọc tmp để tạo out.
for (size_t i = 0; i < n; ++i) tmp[i] = f(a[i]);
for (size_t i = 0; i < n; ++i) out[i] = g(tmp[i]);

// Có thể hợp nhất nếu phụ thuộc và semantics cho phép.
for (size_t i = 0; i < n; ++i) out[i] = g(f(a[i]));
```

Fusion giảm traffic cho mảng trung gian, nhưng cần giữ đúng thứ tự phụ thuộc, xử lý aliasing và không làm tăng register pressure quá mức.

## 13. Data layout và cache line

Cách bố trí dữ liệu ảnh hưởng đến số cache line cần tải và khả năng vector hóa.

### Array of Structures (AoS)

```c
struct Particle {
    float x, y, z;
    float mass;
};
struct Particle particles[n];
```

Nếu kernel chỉ xử lý trường `x`, mỗi cache line còn mang theo `y`, `z`, `mass` mà kernel có thể không dùng.

### Structure of Arrays (SoA)

```c
struct Particles {
    float x[n];
    float y[n];
    float z[n];
    float mass[n];
};
```

Nếu kernel duyệt `x` của nhiều phần tử liên tiếp, SoA có thể cải thiện locality và vectorization. Tuy nhiên, nếu luôn cần tất cả trường của một particle cùng lúc, AoS có thể thuận lợi hơn. Cần chọn theo access pattern.

### False sharing

False sharing xảy ra khi hai luồng cập nhật các biến khác nhau nhưng các biến nằm trên cùng cache line. Cache coherence phải chuyển quyền sở hữu line giữa các core, gây traffic và giảm hiệu năng dù không có data race logic.

Padding, phân vùng dữ liệu theo cache line hoặc dùng per-thread accumulator có thể giảm false sharing. Padding làm tăng footprint bộ nhớ nên cũng cần cân nhắc.

## 14. NUMA và băng thông bộ nhớ đa socket

Trong hệ NUMA, mỗi socket hoặc node có bộ điều khiển và vùng DRAM local. Core truy cập local memory thường có latency thấp hơn và có thể đạt băng thông cao hơn remote memory qua interconnect.

Nếu thread chạy trên socket 0 nhưng dữ liệu được first-touch bởi thread trên socket 1, phần lớn truy cập có thể đi qua inter-socket link. Khi nhiều thread cùng đọc remote memory, interconnect có thể trở thành bottleneck trước khi các channel DRAM local bão hòa.

### First-touch policy

Trên nhiều hệ Linux NUMA, trang vật lý thường được đặt gần node của CPU gây ra lần truy cập đầu tiên làm trang được cấp phát (thường là lần ghi với anonymous memory), tùy policy và cấu hình. Nếu một thread khởi tạo toàn bộ mảng rồi nhiều thread ở các socket khác xử lý, placement có thể không cân bằng.

Các biện pháp:

- Khởi tạo song song theo đúng phân vùng dữ liệu của các thread.
- Pin thread vào CPU/node phù hợp với dữ liệu.
- Dùng memory policy như bind hoặc interleave khi workload cần.
- Đo local/remote traffic và bandwidth theo NUMA node.

Ví dụ công cụ:

```bash
numactl --hardware
numastat
numactl --cpunodebind=0 --membind=0 ./program
```

Lệnh minh họa trên Linux; lựa chọn policy phải dựa trên topology thực tế. Pin CPU và bind memory sai node có thể làm hiệu năng giảm.

## 15. Memory-level parallelism và latency hiding

Memory-level parallelism (MLP) là khả năng duy trì nhiều memory request độc lập đang chờ đồng thời. MLP cao giúp che giấu latency và tận dụng bandwidth.

Các yếu tố ảnh hưởng:

- Số miss status holding registers / miss tracking resources.
- Số request outstanding của core và memory controller.
- Mức độ độc lập giữa các load.
- Prefetcher và access pattern.
- Số bank/channel có thể phục vụ đồng thời.
- Dependency giữa địa chỉ load hiện tại và dữ liệu của load trước.

### Prefetch

Hardware/software prefetch có thể đưa dữ liệu vào cache trước khi chương trình cần. Prefetch hiệu quả khi pattern dự đoán được và dữ liệu được dùng sau khi đến cache.

Prefetch quá sớm có thể đẩy dữ liệu hữu ích ra khỏi cache; prefetch quá nhiều làm tăng traffic và cạnh tranh bandwidth. Với pointer chasing phụ thuộc, prefetch thường khó hơn vì địa chỉ tiếp theo chưa biết.

## 16. GPU: nhiều FLOP và băng thông cao vẫn có giới hạn

GPU thường có số lượng đơn vị tính toán lớn và băng thông bộ nhớ cao, nhưng vẫn phải cân bằng giữa compute throughput và data movement.

Các khái niệm tương tự CPU:

- Peak FLOP/s theo kiểu dữ liệu.
- Global memory bandwidth.
- Arithmetic intensity.
- Cache/shared memory reuse.
- Occupancy và số warp có thể chạy để che giấu latency.

### Coalesced access

Khi các thread trong warp truy cập các địa chỉ liên tiếp hoặc nằm trong ít segment bộ nhớ, phần cứng có thể gộp truy cập thành ít transaction hơn. Truy cập rời rạc khiến nhiều transaction phải được phát, làm traffic thực lớn hơn lượng byte logic của ứng dụng.

### Shared memory và tiling

Kernel GPU có thể tải tile từ global memory vào shared memory, sau đó nhiều thread tái sử dụng dữ liệu tile. Cách này tăng arithmetic intensity theo ranh giới global memory nhưng cần đồng bộ trong block và quản lý dung lượng shared memory.

### Occupancy không phải mục tiêu duy nhất

Occupancy cao giúp che giấu latency trong nhiều workload, nhưng tăng occupancy bằng cách giảm register per thread có thể tạo register spilling ra local/global memory. Kernel có thể chậm hơn dù occupancy tăng. Cần đo cả occupancy, memory throughput, register pressure và compute utilization.

## 17. STREAM và đo băng thông bền vững

STREAM là một họ benchmark dùng các kernel vector đơn giản để đo băng thông bộ nhớ. Các phép toán thường gồm Copy, Scale, Add và Triad.

Ví dụ Triad:

\[
A[i]=B[i]+scalar\times C[i]
\]

Với double, STREAM tính 24 byte logic mỗi phần tử và 2 FLOP. Nếu thời gian chạy là (t), số phần tử là (N):

\[
Bandwidth=\frac{24\times N}{t}\ bytes/s
\]

\[
Performance=\frac{2\times N}{t}\ FLOP/s
\]

### Điều kiện benchmark có ý nghĩa

- Tổng working set đủ lớn để vượt LLC nếu mục tiêu là đo DRAM bandwidth.
- Dùng compiler flags phù hợp và xác minh compiler không loại bỏ kernel.
- Chạy đủ lâu để giảm nhiễu do startup và timer resolution.
- Ghi số thread, affinity, NUMA policy, memory frequency và loại dữ liệu.
- Kiểm tra băng thông read/write được tính theo quy ước nào.
- Lặp nhiều lần và báo median hoặc phân bố, không chỉ một lần tốt nhất.
- Không chạy đồng thời workload khác gây cạnh tranh memory controller.

STREAM đo một access pattern cụ thể; kết quả không đại diện cho mọi workload. Kernel random access hoặc nhiều read/write turn-around có thể đạt bandwidth thấp hơn đáng kể.

## 18. Đo và phân tích bằng công cụ

### Đo thời gian và throughput

Đo thời gian bằng timer có độ phân giải phù hợp, warm-up trước khi lấy mẫu và lặp nhiều lần. Tính throughput từ lượng công việc hoàn thành chia thời gian.

### Hardware counters trên Linux

Một lệnh cơ bản:

```bash
perf stat -d ./program
```

Có thể xem danh sách event được hỗ trợ:

```bash
perf list
```

Một số event hữu ích tùy CPU/kernel:

- cycles, instructions và IPC.
- cache references/cache misses.
- LLC load misses.
- stalled cycles hoặc backend bound.
- memory controller read/write bytes.
- NUMA local/remote access.

Tên event và quyền truy cập khác nhau theo CPU, kernel và cấu hình hệ thống. Không nên copy một event name từ máy khác rồi giả định nó có cùng ý nghĩa.

### Roofline workflow

1. Xác định kiểu dữ liệu và FLOP count của kernel.
2. Xác định ranh giới bộ nhớ cần phân tích (DRAM, LLC, L2...).
3. Đo hoặc ước lượng bytes thực sự di chuyển qua ranh giới đó.
4. Tính arithmetic intensity.
5. Đo peak/sustainable compute và bandwidth phù hợp.
6. Tính ridge point và trần Roofline.
7. Đặt hiệu năng thực đo lên đồ thị và xem kernel cách ceiling bao xa.
8. Kiểm tra latency, dependency, synchronization và instruction mix nếu kết quả thấp hơn dự đoán nhiều.
9. Thay đổi một yếu tố mỗi lần rồi đo lại.

### Ví dụ câu hỏi từ số liệu

Nếu kernel đạt 12 GFLOP/s, AI đo được 0,1 FLOP/byte và traffic DRAM 120 GB/s:

\[
12\ GFLOP/s\div0.1\ FLOP/byte=120\ GB/s
\]

Hiệu năng và bandwidth tương ứng nhau. Nếu sustainable bandwidth của hệ thống khoảng 125 GB/s, kernel đang rất gần trần bandwidth. Tối ưu giảm phép toán có thể không giúp; cần giảm byte hoặc cải thiện reuse.

## 19. Ví dụ tổng hợp: từ vector kernel đến ma trận

### Vector triad

Kernel triad có AI logic khoảng 0,0833 FLOP/byte. Với DRAM bandwidth bền vững 160 GB/s:

\[
P_{memory}=160\times0.0833\approx13.3\ GFLOP/s
\]

Ngay cả khi CPU có peak 320 GFLOP/s, kernel chỉ có trần khoảng 13,3 GFLOP/s theo Roofline. Việc tăng peak compute lên 500 GFLOP/s không làm trần này tăng nếu bandwidth và AI không đổi.

### Nhân ma trận có blocking

Nhân ma trận dense thực hiện xấp xỉ \(2N^3\) FLOP. Nếu triển khai ngây thơ, dữ liệu A/B có thể được tải lặp lại nhiều lần từ bộ nhớ xa. Blocking giữ tile trong cache/register và tái sử dụng chúng cho nhiều phép nhân-cộng.

Khi tile lớn hơn theo cách vẫn vừa tài nguyên cache/register, số phép toán trên mỗi byte DRAM có thể tăng mạnh. Kernel dịch dần từ bandwidth-bound sang compute-bound. Tuy nhiên tile quá lớn có thể gây cache conflict, register spilling hoặc giảm số thread hoạt động đồng thời.

### So sánh định tính

| Kernel | AI điển hình | Tính chất thường gặp | Hướng tối ưu |
|---|---|---|---|
| Vector copy/scale | Thấp | Bandwidth-bound | Tăng streaming efficiency, giảm byte, pin thread phù hợp |
| Vector triad | Thấp | Bandwidth-bound | Giảm traffic, tránh store overhead không cần thiết |
| Pointer chasing | Có thể thấp, phụ thuộc | Latency-bound | Tăng locality, thay cấu trúc dữ liệu, tăng độc lập truy cập |
| Blocked matrix multiply | Cao hơn nhờ reuse | Compute-bound khi blocking tốt | SIMD/FMA, tile tuning, register reuse |
| GPU stencil | Phụ thuộc halo/reuse | Bandwidth hoặc compute | Coalescing, shared-memory tile, giảm halo traffic |

## 20. Tối ưu theo đúng nút thắt

### Nếu compute-bound

- Bảo đảm compiler vector hóa vòng lặp phù hợp.
- Dùng SIMD/FMA khi semantics và độ chính xác cho phép.
- Giảm instruction không cần thiết và branch khó dự đoán.
- Tăng instruction-level parallelism bằng nhiều phép toán độc lập.
- Cải thiện data layout để vector load/store hiệu quả.
- Kiểm tra tần số, thermal throttling và power limit.

### Nếu bandwidth-bound

- Giảm số byte phải đọc/ghi.
- Tăng temporal/spatial reuse bằng blocking/tiling.
- Hợp nhất vòng lặp để loại bỏ mảng trung gian.
- Dùng kiểu dữ liệu nhỏ hơn nếu độ chính xác/ngữ nghĩa cho phép.
- Tránh load lặp lại và store không cần thiết.
- Phân vùng dữ liệu để giảm NUMA remote access.
- Tránh false sharing và traffic coherence.
- Dùng non-temporal store chỉ khi dữ liệu không cần giữ trong cache và access pattern phù hợp.

### Nếu latency-bound

- Cải thiện locality và giảm pointer chasing.
- Tạo nhiều request độc lập để tăng memory-level parallelism.
- Dùng prefetch khi pattern đủ dự đoán.
- Sắp xếp dữ liệu theo thứ tự truy cập.
- Tránh dependency chain không cần thiết.
- Với workload song song, phân phối công việc để mỗi worker có đủ việc độc lập.

### Nếu bị giới hạn bởi đồng bộ hoặc contention

- Giảm số lần barrier/lock/atomic.
- Dùng per-thread accumulation rồi merge theo batch.
- Tăng kích thước công việc mỗi task để giảm scheduling overhead.
- Tránh false sharing ở counter và metadata.
- Đo thời gian chờ lock và thời gian barrier riêng với thời gian tính toán.

## 21. Những đánh đổi cần lưu ý

### Non-temporal stores

Streaming store có thể tránh một phần write-allocate traffic khi ghi vùng dữ liệu lớn không cần cache lại ngay. Nhưng nếu dữ liệu sẽ được đọc sớm, bỏ qua cache có thể làm lần đọc sau chậm hơn. Chỉ dùng khi benchmark xác nhận có lợi.

### Compression và precision

Nén dữ liệu hoặc dùng kiểu số nhỏ hơn có thể giảm bytes và tăng AI hiệu dụng, nhưng thêm chi phí giải nén, chuyển đổi và sai số số học. Phải đánh giá cả độ chính xác và throughput tổng thể.

### Tăng tile size

Tile lớn tăng reuse nhưng chiếm nhiều cache/register/shared memory. Khi quá lớn, số tile đồng thời hoặc occupancy giảm; spill và cache eviction có thể làm traffic tăng.

### Tăng số thread

Thêm thread giúp che latency và tăng request outstanding đến một mức. Sau khi bandwidth bão hòa, thêm thread chỉ tăng contention, scheduler overhead hoặc giảm tần số.

## 22. Những nhầm lẫn thường gặp

**Nhầm bandwidth với latency.** Bandwidth là lượng dữ liệu mỗi giây; latency là thời gian cho một lần truy cập. Workload có latency cao vẫn có thể có bandwidth thấp.

**Dùng peak bandwidth thay cho số đo thực tế.** Peak từ tốc độ DRAM và số kênh không tính đầy đủ refresh, access pattern, contention và controller overhead.

**Tính AI chỉ từ số load/store trong source code.** Cache reuse, write allocate, writeback, vector transaction và prefetch làm traffic thực khác số byte logic.

**Cho rằng kernel memory-bound luôn bão hòa DRAM.** Kernel latency-bound có thể chờ nhiều nhưng không phát đủ request để đạt bandwidth cao.

**Cho rằng tăng thread luôn tăng tốc.** Bandwidth, cache, NUMA và synchronization có thể bão hòa trước số core.

**Cho rằng peak FLOP/s là hiệu năng thực tế.** Peak đòi hỏi instruction mix và dữ liệu phù hợp; nhiều workload không thể đạt ceiling đó.

**Cho rằng Roofline giải thích mọi nút thắt.** Mô hình cơ bản không trực tiếp mô tả dependency, branch, synchronization, I/O, launch overhead hoặc giới hạn instruction issue.

**Chọn tile lớn nhất có thể.** Tile cần vừa cache/register và cho phép đủ mức song song; lớn hơn không phải luôn tốt hơn.

**Đọc số GB/s mà không kiểm tra cách tính.** Một benchmark có thể tính byte logic của ứng dụng, công cụ khác đo traffic thực ở memory controller; hai số không nhất thiết trùng nhau.

## 23. Quy trình phân tích một kernel song song

1. **Mô tả công việc:** kernel thực hiện phép toán gì, kiểu dữ liệu nào, kích thước input bao nhiêu?
2. **Đếm FLOP:** tính phép toán thực tế, thống nhất cách tính FMA và phép toán vector.
3. **Ước lượng byte logic:** xác định dữ liệu đọc/ghi theo thuật toán.
4. **Xác định ranh giới:** traffic cần xét là DRAM, LLC, L2 hay global memory GPU?
5. **Ước lượng traffic thực:** xét cache reuse, write allocate, writeback, transaction và NUMA.
6. **Tính AI:** FLOP chia byte qua ranh giới đã chọn.
7. **Đo compute và bandwidth:** dùng benchmark và hardware counters phù hợp.
8. **Tính ridge point:** \(P_{peak}/B_{memory}\).
9. **Phân loại nút thắt:** compute, bandwidth, latency hay synchronization.
10. **Đề xuất một thay đổi:** giảm byte, tăng reuse, vector hóa hoặc giảm dependency.
11. **Đo lại:** giữ nguyên input, affinity, compiler flags và điều kiện hệ thống.
12. **Kiểm tra correctness:** bảo đảm tối ưu không thay đổi semantics hoặc độ chính xác ngoài giới hạn cho phép.

## Câu hỏi tự kiểm tra

1. Phân biệt FLOP/s, memory bandwidth và memory latency.
2. Vì sao một lệnh FMA vector có thể được tính thành nhiều FLOP?
3. Với 4 kênh DDR 5600 MT/s, mỗi kênh rộng 64 bit, băng thông lý thuyết là bao nhiêu?
4. Một kernel đọc hai mảng double và ghi một mảng double, thực hiện 2 FLOP mỗi phần tử. AI logic là bao nhiêu?
5. Roofline sử dụng công thức nào để ước lượng trần hiệu năng?
6. Ridge point là gì và dùng để phân loại kernel ra sao?
7. Vì sao pointer chasing có thể latency-bound dù băng thông DRAM còn thấp?
8. Vì sao tăng thread từ 16 lên 32 có thể không tăng hiệu năng?
9. Loop tiling làm tăng arithmetic intensity bằng cách nào?
10. False sharing tạo traffic gì dù các thread cập nhật biến khác nhau?
11. NUMA remote access có thể làm giảm bandwidth như thế nào?
12. Vì sao STREAM bandwidth và memory-controller bytes có thể khác nhau?
13. Vì sao occupancy cao hơn trên GPU chưa chắc kernel nhanh hơn?
14. Nêu một giới hạn của Roofline model cơ bản.

### Gợi ý trả lời

- FLOP/s đo phép toán dấu phẩy động mỗi giây; bandwidth đo byte mỗi giây; latency đo thời gian một truy cập.
- FMA thực hiện một phép nhân và một phép cộng trên mỗi lane; vector có nhiều lane nên tổng FLOP lớn hơn một instruction scalar.
- Mỗi kênh: \(5.6\times10^9\times8=44.8\ GB/s\); bốn kênh: 179.2 GB/s.
- Hai load và một store tạo 24 byte logic; \(AI=2/24=0.0833\ FLOP/byte\).
- \(P\leq\min(P_{peak},B\times AI)\).
- Ridge point là \(P_{peak}/B\); AI thấp hơn thường bandwidth-bound, cao hơn thường compute-bound.
- Mỗi địa chỉ tiếp theo phụ thuộc dữ liệu vừa đọc nên khó phát nhiều request độc lập; CPU phải chờ latency.
- Băng thông có thể đã bão hòa; thêm thread tăng contention và overhead.
- Tile giữ dữ liệu trong cache/register để tái sử dụng nhiều lần trước khi tải lại từ DRAM.
- Cache coherence phải chuyển quyền sở hữu cache line giữa core, gây coherence traffic.
- Dữ liệu remote đi qua interconnect, có thể có latency cao hơn và chia sẻ băng thông link.
- STREAM tính byte logic theo quy ước benchmark; memory controller có thể thấy write allocate, writeback và traffic phụ.
- Occupancy cao có thể tăng register spilling hoặc contention; cần đo toàn bộ kernel.
- Roofline cơ bản không mô tả trực tiếp dependency chain, branch, synchronization hoặc launch overhead.

## Ghi nhớ

Hiệu năng song song thường bị giới hạn bởi năng lực tính toán, băng thông bộ nhớ, độ trễ truy cập hoặc đồng bộ. Roofline ước lượng trần bằng \(P\leq\min(P_{peak},B\times AI)\), trong đó arithmetic intensity là số FLOP trên mỗi byte qua một ranh giới bộ nhớ xác định. Kernel AI thấp thường bị giới hạn bởi bandwidth; kernel có nhiều reuse có thể chuyển sang compute-bound; pointer chasing có thể latency-bound dù DRAM chưa bão hòa. Tăng thread chỉ giúp đến khi compute hoặc memory subsystem đạt trần. Tối ưu cần giảm data movement, tăng reuse bằng tiling/fusion, cải thiện locality và NUMA placement, hoặc tăng SIMD/FMA nếu compute-bound. Hãy đo sustainable bandwidth, traffic thực, FLOP count và hardware counters trên đúng nền tảng trước khi chọn cách tối ưu; peak lý thuyết và số byte trong source code không đủ để giải thích hiệu năng thực.
