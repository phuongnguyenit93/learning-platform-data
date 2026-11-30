# Tần số, số lệnh, CPI và cách ước lượng thời gian xử lý

Một CPU có tần số 4 GHz chưa chắc chạy mọi chương trình nhanh hơn CPU 3 GHz. Thời gian thực thi còn phụ thuộc chương trình cần bao nhiêu lệnh máy và trung bình mỗi lệnh tiêu tốn bao nhiêu chu kỳ. Ba đại lượng **Instruction Count (IC)**, **Cycles Per Instruction (CPI)** và **clock rate** kết hợp thành phương trình cơ bản để ước lượng thời gian CPU xử lý một chương trình.

\[
T_{\text{CPU}}=\frac{IC\times CPI}{f}
\]

Trong đó \(IC\) là số lệnh được thực thi, \(CPI\) là số chu kỳ trung bình trên mỗi lệnh và \(f\) là tần số clock tính bằng chu kỳ/giây. Phương trình giúp giải thích vì sao tăng xung nhịp, giảm số lệnh hoặc cải thiện CPI có thể rút ngắn thời gian chạy, đồng thời cho thấy vì sao chỉ nhìn GHz không đủ để so sánh hiệu năng.

Bài này thuộc chương **Tổ chức bộ xử lý** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ xác định đúng các đại lượng và đơn vị, tính CPI trung bình có trọng số, so sánh hai bộ xử lý, phân tích ảnh hưởng của pipeline, cache, branch prediction và compiler, rồi thực hành đo cycles/instructions bằng công cụ Linux.

## 1. Thời gian CPU và hiệu năng chương trình

Khi đánh giá một chương trình, cần phân biệt:

- **CPU execution time:** thời gian CPU thực sự dùng để thực thi chương trình hoặc phần công việc đang đo.
- **Elapsed time (wall-clock time):** thời gian thực tế trôi qua từ lúc bắt đầu tới lúc kết thúc, gồm cả thời gian chờ I/O, chờ lập lịch và các khoảng không chạy trên CPU.

Với một chương trình đơn luồng chạy trên một CPU, CPU time và elapsed time có thể gần nhau nếu chương trình chủ yếu tính toán và không bị chờ. Nếu chương trình chờ đĩa, mạng hoặc bị preempt, elapsed time có thể lớn hơn đáng kể.

Trong phần này, phương trình hiệu năng CPU mô tả thời gian CPU cần để thực thi số lệnh đã xác định. Khi so sánh hai CPU, phải dùng cùng workload, cùng đầu vào và cùng định nghĩa thời gian.

## 2. Phương trình hiệu năng CPU

Thời gian CPU có thể được tách thành hai bước:

\[
T_{\text{CPU}}=
\frac{\text{CPU clock cycles}}{\text{clock cycles per second}}
\]

Mặt khác:

\[
\text{CPU clock cycles}=IC\times CPI
\]

Kết hợp hai biểu thức:

\[
\boxed{T_{\text{CPU}}=\frac{IC\times CPI}{f}}
\]

Ba yếu tố:

1. **Instruction Count (IC):** tổng số lệnh máy được CPU thực thi cho workload.
2. **Cycles Per Instruction (CPI):** số chu kỳ clock trung bình cần cho mỗi lệnh.
3. **Clock rate (f):** số chu kỳ clock trong một giây.

~~~mermaid
flowchart TD
    IC["Instruction Count (IC)"] --> MUL["IC × CPI = tổng chu kỳ"]
    CPI["Average CPI"] --> MUL
    MUL --> DIV["Chia cho clock rate f"]
    F["Clock rate (cycles/second)"] --> DIV
    DIV --> TIME["CPU execution time"]
~~~

Muốn giảm thời gian CPU, có thể giảm IC, giảm CPI hoặc tăng f. Tuy nhiên, các yếu tố không độc lập hoàn toàn: thay đổi kiến trúc hoặc compiler có thể làm IC và CPI đổi cùng lúc; tăng tần số có thể làm tăng điện áp, công suất và nhiệt độ.

## 3. Clock cycle và clock rate

**Clock cycle** là một chu kỳ của tín hiệu clock điều khiển hoạt động đồng bộ trong bộ xử lý. **Clock rate** là số chu kỳ mỗi giây, thường biểu diễn bằng hertz:

| Đơn vị | Số chu kỳ mỗi giây |
|---|---:|
| 1 kHz | \(10^3\) |
| 1 MHz | \(10^6\) |
| 1 GHz | \(10^9\) |

CPU có tần số 3 GHz có clock period xấp xỉ:

\[
\text{Clock period}=\frac{1}{3\times10^9}
\approx 0,333\text{ ns}.
\]

Một chu kỳ clock không đồng nghĩa một lệnh máy được hoàn tất. Lệnh có thể cần nhiều chu kỳ; pipeline có thể xử lý các giai đoạn của nhiều lệnh cùng lúc; CPU superscalar có thể phát hành hoặc hoàn tất nhiều lệnh trong một chu kỳ.

**3 GHz không có nghĩa CPU thực thi đúng 3 tỷ lệnh mỗi giây.** Số lệnh hoàn tất còn phụ thuộc CPI/IPC, pipeline, mức song song và workload.

## 4. Instruction Count — số lệnh được thực thi

Instruction Count là tổng số lệnh máy thực sự được thực thi trong một lần chạy, không phải số dòng mã nguồn hay số câu lệnh C.

IC phụ thuộc vào:

- Thuật toán và cấu trúc dữ liệu.
- Kích thước, nội dung đầu vào và đường đi thực thi.
- Instruction Set Architecture (ISA).
- Compiler, phiên bản compiler và các tùy chọn tối ưu.
- Thư viện được gọi và cách chúng được biên dịch.
- Các nhánh điều kiện, vòng lặp và số lần lặp thực tế.

Ví dụ hai cách viết cùng tính tổng một mảng có thể tạo số lệnh khác nhau sau tối ưu. Compiler có thể vectorize vòng lặp, unroll, inline hàm hoặc loại bỏ phép tính không cần thiết. Một chương trình chạy trên hai ISA khác nhau cũng có thể cần số lệnh khác nhau để thực hiện cùng công việc.

IC là đại lượng của **một workload cụ thể trên một bản build cụ thể**. Không nên xem nó là hằng số của mã nguồn.

## 5. CPI — số chu kỳ trung bình trên mỗi lệnh

CPI được định nghĩa:

\[
CPI=\frac{\text{Total CPU clock cycles}}{\text{Instruction Count}}
\]

Ví dụ CPU dùng 6 tỷ chu kỳ để thực thi 4 tỷ lệnh:

\[
CPI=\frac{6\times10^9}{4\times10^9}=1,5.
\]

Điều đó có nghĩa trung bình mỗi lệnh tương ứng 1,5 chu kỳ trong khoảng đo. Nó **không** có nghĩa mỗi lệnh riêng lẻ đều cần đúng 1,5 chu kỳ.

Một số lệnh có thể hoàn tất trong ít chu kỳ, một số lệnh khác phải chờ dữ liệu, cache miss, branch misprediction hoặc phụ thuộc kết quả lệnh trước. CPI là giá trị trung bình của toàn bộ instruction mix và trạng thái thực thi trong khoảng đo.

Với CPU superscalar, nhiều lệnh có thể được hoàn tất trong một chu kỳ; khi đó CPI trung bình có thể nhỏ hơn 1. IPC (Instructions Per Cycle) thường được tính là:

\[
IPC=\frac{IC}{\text{CPU clock cycles}}.
\]

Trong cùng một phép đo và cùng cách đếm, \(IPC=1/CPI\). CPI thấp hơn thường tốt hơn khi các điều kiện khác tương đương; nhưng không thể so sánh CPI của hai workload khác nhau mà bỏ qua IC và thời gian hoàn tất.

## 6. CPI trung bình có trọng số

Chương trình thực thi nhiều loại lệnh: số học, load/store, nhánh, phép nhân/chia và lệnh vector. Mỗi nhóm có thể có CPI khác nhau. CPI toàn chương trình là trung bình có trọng số theo số lệnh của từng nhóm:

\[
CPI_{\text{avg}}=
\frac{\sum_i IC_i\times CPI_i}{\sum_i IC_i}
\]

Nếu \(p_i\) là tỷ lệ số lệnh thuộc nhóm \(i\), có thể viết:

\[
CPI_{\text{avg}}=\sum_i p_i\times CPI_i,
\qquad \sum_i p_i=1.
\]

Ví dụ:

| Nhóm lệnh | Tỷ lệ lệnh | CPI giả định | Đóng góp vào CPI |
|---|---:|---:|---:|
| ALU | 60% | 1,0 | 0,60 |
| Load/store | 25% | 2,0 | 0,50 |
| Branch | 10% | 3,0 | 0,30 |
| Multiply/divide | 5% | 5,0 | 0,25 |
| **Tổng** | **100%** | | **1,65** |

Vậy:

\[
CPI_{\text{avg}}=0,60+0,50+0,30+0,25=1,65.
\]

Nếu dùng trung bình cộng đơn giản \((1+2+3+5)/4=2,75\), kết quả sai vì mỗi nhóm không xuất hiện với tần suất bằng nhau.

## 7. Ví dụ tính thời gian CPU

Một chương trình thực thi \(2,4\times10^9\) lệnh. CPI trung bình là 1,5 và CPU chạy ở tần số 3 GHz.

**Bước 1 — Tính tổng số chu kỳ:**

\[
Cycles=2,4\times10^9\times1,5
=3,6\times10^9\text{ cycles}.
\]

**Bước 2 — Đổi tần số:**

\[
f=3\text{ GHz}=3\times10^9\text{ cycles/s}.
\]

**Bước 3 — Tính thời gian:**

\[
T_{\text{CPU}}=
\frac{3,6\times10^9}{3\times10^9}
=1,2\text{ s}.
\]

Kết quả: CPU cần khoảng 1,2 giây thời gian xử lý theo các giả định đã cho.

## 8. So sánh hai bộ xử lý

Giả sử cùng một workload có số lệnh khác nhau do compiler/ISA hoặc cách thực thi khác nhau:

| Đại lượng | CPU A | CPU B |
|---|---:|---:|
| Instruction Count | \(2,0\times10^9\) | \(1,6\times10^9\) |
| CPI trung bình | 1,2 | 1,8 |
| Clock rate | 2,5 GHz | 3,2 GHz |

CPU A:

\[
T_A=\frac{2,0\times10^9\times1,2}{2,5\times10^9}
=0,96\text{ s}.
\]

CPU B:

\[
T_B=\frac{1,6\times10^9\times1,8}{3,2\times10^9}
=0,90\text{ s}.
\]

CPU B có CPI cao hơn nhưng thực thi ít lệnh hơn và có tần số cao hơn, nên thời gian tính được thấp hơn. Không thể kết luận CPU A nhanh hơn chỉ vì CPI của A thấp hơn, cũng không thể kết luận CPU B nhanh hơn chỉ vì clock rate cao hơn. Cần tính tích \(IC\times CPI\) rồi chia cho \(f\).

## 9. Tần số cao không luôn đồng nghĩa hiệu năng cao

Tăng clock rate có thể giảm thời gian thực thi nếu IC và CPI giữ nguyên. Nhưng trong thực tế:

- Tăng tần số có thể làm pipeline khó đạt timing hơn.
- Một số thiết kế phải tăng số giai đoạn pipeline, làm tăng penalty khi branch misprediction.
- Tăng tần số thường làm tăng công suất động; hệ thống có thể cần tăng điện áp.
- Nhiệt độ và giới hạn công suất có thể khiến CPU giảm xung khi tải kéo dài.
- Bộ nhớ và I/O có thể không tăng tốc cùng tỷ lệ với core clock.

Do đó, CPU có tần số turbo cao có thể chỉ duy trì mức đó trong thời gian hoặc số lõi nhất định. Khi benchmark đa lõi, tần số thực tế có thể thấp hơn mức turbo tối đa quảng cáo.

## 10. Vì sao CPI thay đổi?

CPI chịu ảnh hưởng của microarchitecture và workload. Các nguyên nhân thường gặp:

- Data dependency: lệnh sau phải chờ kết quả lệnh trước.
- Structural hazard: nhiều lệnh cần cùng một tài nguyên phần cứng.
- Control hazard: CPU chưa biết nhánh sẽ đi theo hướng nào.
- Cache miss: dữ liệu chưa có trong cache nên phải chờ tầng bộ nhớ chậm hơn.
- TLB miss/page walk: cần dịch địa chỉ ảo qua nhiều cấp bảng trang.
- Pipeline flush: lệnh đã được đưa vào pipeline phải bị loại bỏ sau dự đoán sai.
- Memory ordering và synchronization: một số thao tác phải chờ hoặc hạn chế thực thi ngoài thứ tự.

Một workload tính toán trong thanh ghi có thể có CPI thấp; workload truy cập bộ nhớ ngẫu nhiên có thể bị memory stall và CPI cao hơn dù số lệnh tương tự.

## 11. Pipeline và CPI

Pipeline chia việc thực thi lệnh thành các giai đoạn như fetch, decode, execute, memory và write-back. Khi pipeline hoạt động ổn định, các giai đoạn của nhiều lệnh có thể chồng lấp.

~~~mermaid
flowchart LR
    subgraph C1["Chu kỳ 1"]
        A1["I1: IF"]
    end
    subgraph C2["Chu kỳ 2"]
        A2["I1: ID"]
        B2["I2: IF"]
    end
    subgraph C3["Chu kỳ 3"]
        A3["I1: EX"]
        B3["I2: ID"]
        C3I["I3: IF"]
    end
    subgraph C4["Chu kỳ 4"]
        A4["I1: MEM"]
        B4["I2: EX"]
        C4I["I3: ID"]
    end
    subgraph C5["Chu kỳ 5"]
        A5["I1: WB"]
        B5["I2: MEM"]
        C5I["I3: EX"]
    end
    subgraph C6["Chu kỳ 6"]
        B6["I2: WB"]
        C6I["I3: MEM"]
    end
    subgraph C7["Chu kỳ 7"]
        C7I["I3: WB"]
    end
    A1 --> A2 --> A3 --> A4 --> A5 --> B6 --> C7I
    B2 --> B3 --> B4 --> B5 --> B6
    C3I --> C4I --> C5I --> C6I --> C7I
~~~

Pipeline không làm một lệnh đơn lẻ hoàn tất trong một chu kỳ nếu lệnh đi qua nhiều giai đoạn. Nó tăng throughput bằng cách chồng lấp công việc. Trong pipeline lý tưởng, sau khi lấp đầy, có thể hoàn tất xấp xỉ một lệnh mỗi chu kỳ; khi đó CPI gần 1. Stall, hazard và flush làm CPI tăng.

CPU superscalar có thể phát hành nhiều lệnh mỗi chu kỳ, nên throughput lý tưởng có thể lớn hơn một lệnh mỗi chu kỳ và CPI nhỏ hơn 1. CPI đo kết quả thực tế của toàn bộ thiết kế, không chỉ số giai đoạn pipeline.

## 12. Data hazard và phụ thuộc dữ liệu

Data hazard xảy ra khi một lệnh cần kết quả do lệnh trước tạo ra nhưng kết quả chưa sẵn sàng.

Ví dụ:

~~~text
I1: R1 = R2 + R3
I2: R4 = R1 + R5
~~~

I2 cần giá trị R1 do I1 tạo ra. CPU có thể dùng forwarding/bypassing để chuyển kết quả trực tiếp giữa các giai đoạn; nếu vẫn chưa sẵn sàng, pipeline phải stall.

~~~mermaid
flowchart LR
    I1["I1 tính R1"] --> DEP["Phụ thuộc R1"]
    DEP --> I2["I2 cần R1"]
    DEP --> STALL["Nếu chưa có forwarding phù hợp: stall"]
~~~

Compiler có thể sắp xếp lại các lệnh độc lập để giảm stall, nhưng phải giữ nguyên semantics của chương trình. Các phụ thuộc dữ liệu thật không thể bị loại bỏ chỉ bằng đổi thứ tự lệnh.

## 13. Branch hazard và branch prediction

Lệnh branch làm thay đổi luồng điều khiển. Trong khi chưa biết kết quả điều kiện, CPU có thể dự đoán nhánh để tiếp tục fetch lệnh. Nếu dự đoán đúng, pipeline ít bị gián đoạn; nếu sai, CPU phải loại bỏ một số lệnh đã thực thi suy đoán và fetch từ địa chỉ đúng.

~~~mermaid
flowchart TD
    BR["Gặp branch"] --> PRED["Branch predictor dự đoán"]
    PRED --> SPEC["Fetch/execute theo hướng dự đoán"]
    SPEC --> CHECK{"Dự đoán đúng?"}
    CHECK -->|"Đúng"| KEEP["Giữ kết quả"]
    CHECK -->|"Sai"| FLUSH["Flush lệnh sai đường"]
    FLUSH --> REFETCH["Fetch từ đường đúng"]
~~~

Branch misprediction làm mất chu kỳ hữu ích và tăng CPI. Workload có nhánh khó dự đoán có thể chậm hơn workload có cùng IC nhưng nhánh dễ dự đoán. Tối ưu hóa thuật toán và dữ liệu đôi khi giúp branch predictor hoạt động tốt hơn, nhưng không nên giả định một cách viết mã luôn nhanh hơn trên mọi CPU.

## 14. Cache miss và memory stall

CPU thường nhanh hơn nhiều so với DRAM. Cache L1, L2 và LLC giảm độ trễ trung bình bằng cách giữ dữ liệu gần lõi. Khi load cần dữ liệu không có trong cache, CPU có thể phải chờ dữ liệu từ tầng thấp hơn.

~~~mermaid
flowchart TB
    CPU["CPU core"] --> L1["L1 cache"]
    L1 -->|"miss"| L2["L2 cache"]
    L2 -->|"miss"| LLC["Last-level cache"]
    LLC -->|"miss"| DRAM["Main memory"]
    DRAM -->|"dữ liệu quay về"| CPU
~~~

Cache miss không nhất thiết làm CPU dừng hoàn toàn: out-of-order execution có thể thực thi các lệnh độc lập trong lúc chờ. Nhưng nếu chương trình có nhiều phụ thuộc tới dữ liệu bị miss hoặc memory-level parallelism thấp, thời gian chờ có thể làm CPI tăng mạnh.

Ví dụ hai vòng lặp có cùng số phép toán có thể có thời gian rất khác nếu một vòng lặp truy cập mảng tuần tự còn vòng kia truy cập ngẫu nhiên. Vòng lặp tuần tự thường tận dụng spatial locality và cache line tốt hơn.

## 15. CPI và instruction mix

Hai chương trình có cùng IC vẫn có thể có CPI khác nhau vì tỷ lệ nhóm lệnh và hành vi thực thi khác nhau. Một workload có nhiều phép tính số học độc lập có thể khai thác execution unit song song; workload có nhiều load phụ thuộc hoặc branch khó dự đoán có thể stall thường xuyên.

Ngược lại, hai chương trình có CPI bằng nhau vẫn có thể có thời gian khác nhau vì IC hoặc clock rate khác nhau. Vì vậy, luôn xét đủ ba thành phần trong phương trình.

## 16. Compiler ảnh hưởng IC và CPI

Compiler có thể tác động đồng thời tới IC và CPI:

- **Optimization:** loại bỏ phép tính thừa, constant folding, dead-code elimination.
- **Inlining:** giảm overhead lời gọi hàm nhưng có thể làm mã lớn hơn.
- **Loop unrolling:** giảm overhead branch nhưng tăng code size và áp lực instruction cache.
- **Vectorization:** thay nhiều phép toán scalar bằng lệnh SIMD; IC có thể giảm, nhưng CPI và tài nguyên vector thay đổi.
- **Register allocation:** giảm load/store nếu giữ được giá trị trong thanh ghi.
- **Instruction selection:** chọn lệnh ISA phù hợp cho biểu thức.

Không phải tối ưu hóa nào cũng cải thiện mọi workload. Ví dụ unrolling có thể giảm số branch nhưng làm tăng instruction-cache miss. Cần đo thời gian thực tế và counters sau khi build với đúng compiler flags.

## 17. Tần số động, turbo và giới hạn nhiệt

Clock rate của CPU hiện đại có thể thay đổi theo:

- Số lõi đang hoạt động.
- Nhiệt độ và giới hạn công suất.
- Loại workload và vector instruction đang chạy.
- Chính sách năng lượng của hệ điều hành/firmware.
- Điện áp, trạng thái idle và cơ chế boost.

Một CPU có base frequency 2,5 GHz và turbo tối đa 5 GHz không có nghĩa mọi chương trình chạy ổn định ở 5 GHz. Tần số có thể giảm khi tất cả lõi hoạt động hoặc khi CPU đạt giới hạn nhiệt/công suất.

Phương trình \(T=IC\times CPI/f\) vẫn hữu ích, nhưng nếu f thay đổi theo thời gian, nên dùng số chu kỳ và số đo thời gian thực tế hoặc tần số hiệu dụng phù hợp thay vì lấy một con số quảng cáo cố định.

## 18. Quan hệ giữa hiệu năng và thời gian

Với cùng một workload và cùng điều kiện đo, hiệu năng thường được xem tỷ lệ nghịch với thời gian hoàn tất:

\[
Performance\propto\frac{1}{Execution\ Time}.
\]

Nếu chương trình B chạy trong 0,8 giây còn chương trình A chạy trong 1,0 giây:

\[
Speedup_{B/A}=\frac{T_A}{T_B}=\frac{1,0}{0,8}=1,25.
\]

B nhanh hơn A 1,25 lần, tương đương thời gian giảm 20%. Không nên diễn giải speedup 1,25 là giảm 25% thời gian; phần trăm giảm thời gian và hệ số speedup là hai cách biểu diễn khác nhau.

## 19. Định luật Amdahl và phần không thể tăng tốc

Khi tối ưu một phần chương trình, phần còn lại vẫn giới hạn speedup tổng thể. Nếu phần được cải thiện chiếm tỷ lệ \(P\) thời gian ban đầu và được tăng tốc \(S\) lần, speedup tổng thể theo Amdahl:

\[
Speedup=\frac{1}{(1-P)+\frac{P}{S}}.
\]

Ví dụ tối ưu được 80% thời gian ban đầu lên nhanh gấp 4 lần:

\[
Speedup=\frac{1}{0,2+\frac{0,8}{4}}
=\frac{1}{0,4}=2,5.
\]

Mặc dù phần được tối ưu nhanh gấp 4, toàn chương trình chỉ nhanh gấp 2,5 lần vì 20% còn lại không đổi. Điều này nhắc rằng cần xác định bottleneck trước khi tối ưu.

## 20. CPU time, elapsed time và chương trình đa luồng

Trong chương trình đa luồng:

- **Elapsed time** đo thời gian từ lúc bắt đầu tới lúc kết thúc.
- **Process CPU time** thường là tổng thời gian CPU của các luồng thuộc tiến trình.
- Một tiến trình dùng nhiều lõi có thể có tổng CPU time lớn hơn elapsed time.

Ví dụ hai luồng chạy song song trong khoảng 2 giây và mỗi luồng sử dụng một lõi gần như liên tục. Tổng CPU time có thể xấp xỉ 4 giây trong khi elapsed time khoảng 2 giây.

Với nhiều lõi, không nên lấy tổng cycles của tất cả lõi chia cho một clock rate duy nhất để suy ra wall-clock time nếu tần số và mức chạy của từng lõi khác nhau. Phương trình IC × CPI / f áp dụng trực tiếp nhất cho một luồng hoặc một bộ xử lý với tần số tương ứng; phân tích đa luồng cần thêm elapsed time, per-core counters và thông tin scheduling.

## 21. Đo IC, cycles và CPI trên Linux

Trên Linux, perf stat có thể thu thập các bộ đếm phần cứng nếu CPU, kernel và quyền hệ thống hỗ trợ:

~~~bash
perf stat -e cycles,instructions,branches,branch-misses,cache-misses ./program
~~~

Các chỉ số:

- cycles: số chu kỳ CPU được bộ đếm ghi nhận.
- instructions: số lệnh được ghi nhận là đã thực thi/retire theo semantics của event trên CPU.
- branches: số branch.
- branch-misses: số branch misprediction.
- cache-misses: số sự kiện cache miss theo event tổng quát mà nền tảng cung cấp.

Từ kết quả:

\[
CPI\approx\frac{cycles}{instructions}
\]

\[
IPC\approx\frac{instructions}{cycles}.
\]

Tên event tổng quát có thể được ánh xạ khác nhau theo CPU. Một số bộ đếm cần quyền truy cập phù hợp; virtual machine hoặc môi trường cloud có thể không cung cấp đầy đủ hardware counters.

Có thể chạy nhiều lần để giảm ảnh hưởng nhiễu:

~~~bash
perf stat -r 5 -e cycles,instructions,branches,branch-misses,cache-misses ./program
~~~

Khi đo, nên giữ cố định đầu vào, compiler flags và môi trường. Chạy warm-up nếu chương trình có JIT hoặc cache initialization; tránh tiến trình nền nặng; theo dõi turbo, nhiệt độ và CPU affinity nếu cần độ chính xác cao.

## 22. Ví dụ chương trình để benchmark

Một vòng lặp tính tổng mảng là workload nhỏ để thực hành đo:

~~~c
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <errno.h>

int main(int argc, char **argv) {
    size_t n = 10000000;
    if (argc > 1) {
        char *end = NULL;
        errno = 0;
        unsigned long long parsed = strtoull(argv[1], &end, 10);
        if (errno == ERANGE || end == argv[1] || *end != '\0' ||
            parsed == 0 || parsed > SIZE_MAX / sizeof(uint64_t)) {
            fprintf(stderr, "invalid element count\n");
            return 1;
        }
        n = (size_t)parsed;
    }

    uint64_t *values = malloc(n * sizeof(*values));
    if (values == NULL) {
        perror("malloc");
        return 1;
    }

    for (size_t i = 0; i < n; i++) {
        values[i] = (uint64_t)(i % 100);
    }

    uint64_t sum = 0;
    for (size_t i = 0; i < n; i++) {
        sum += values[i];
    }

    printf("sum=%llu\n", (unsigned long long)sum);
    free(values);
    return 0;
}
~~~

Biên dịch và đo:

~~~bash
gcc -O2 -Wall -Wextra benchmark.c -o benchmark
perf stat -r 5 -e cycles,instructions,branches,branch-misses,cache-misses ./benchmark
~~~

Đây là bài tập quan sát, không phải benchmark chuẩn để xếp hạng CPU. Kết quả chịu ảnh hưởng của compiler, vectorization, cache, memory bandwidth, tần số động và các tiến trình khác. Đảm bảo dùng cùng binary hoặc cùng quy trình build khi so sánh các lần chạy trên cùng máy.

## 23. Quy trình ước lượng thời gian xử lý

Khi được cung cấp IC, CPI và clock rate:

1. Xác định IC là số lệnh của đúng workload.
2. Xác định CPI là trung bình cho đúng instruction mix và CPU.
3. Đổi clock rate sang chu kỳ/giây.
4. Tính tổng chu kỳ: \(IC\times CPI\).
5. Chia tổng chu kỳ cho clock rate để ra giây.
6. Kiểm tra đơn vị và độ lớn kết quả.
7. Khi so sánh CPU, tính riêng từng hệ thống rồi so sánh thời gian.

Ví dụ nếu IC = \(1,2\times10^9\), CPI = 1,65 và f = 3 GHz:

\[
T=\frac{1,2\times10^9\times1,65}{3\times10^9}
=0,66\text{ s}.
\]

Nếu CPI là trung bình có trọng số, hãy tính từ tỷ lệ từng nhóm lệnh trước khi thay vào công thức. Nếu f thay đổi theo thời gian hoặc workload đa luồng, cần đo thay vì dùng một tần số cố định không đại diện.

## 24. Những nhầm lẫn thường gặp

1. **Cho rằng GHz chính là số lệnh mỗi giây:** một chu kỳ không tương đương một lệnh.
2. **Cho rằng CPI là số chu kỳ cố định của từng lệnh:** CPI là trung bình của workload.
3. **Tính CPI bằng trung bình cộng các nhóm lệnh:** phải dùng trọng số theo số lệnh từng nhóm.
4. **Cho rằng CPI càng thấp thì CPU luôn nhanh hơn:** còn phải xét IC và clock rate.
5. **Cho rằng clock rate cao luôn thắng:** CPI, IC, memory stall và giới hạn nhiệt có thể đảo ngược kết quả.
6. **Cho rằng số dòng C bằng Instruction Count:** compiler và ISA quyết định lệnh máy thực thi.
7. **Cho rằng pipeline làm mọi lệnh hoàn tất trong một chu kỳ:** pipeline tăng throughput bằng chồng lấp giai đoạn.
8. **Cho rằng CPI không thể nhỏ hơn 1:** CPU superscalar có thể hoàn tất nhiều lệnh mỗi chu kỳ.
9. **Cho rằng cache miss luôn làm CPU dừng hoàn toàn:** out-of-order execution có thể che giấu một phần độ trễ.
10. **Đồng nhất CPU time với elapsed time:** I/O wait, scheduling và đa luồng làm hai đại lượng khác nhau.
11. **Dùng tần số turbo tối đa cho mọi phép tính:** tần số thực tế thay đổi theo tải, số lõi và nhiệt độ.
12. **So sánh perf counters mà không kiểm tra event:** semantics và hỗ trợ bộ đếm phụ thuộc CPU/kernel.

## 25. Bài tập tự kiểm tra

**Bài 1.** Một chương trình thực thi \(3\times10^9\) lệnh, CPI trung bình 2 và CPU chạy ở 3 GHz. Tính CPU time.

**Bài 2.** CPU A chạy ở 2 GHz, IC = \(1,5\times10^9\), CPI = 1,2. CPU B chạy ở 3 GHz, IC = \(1,8\times10^9\), CPI = 1,4. CPU nào hoàn tất sớm hơn?

**Bài 3.** Một chương trình có instruction mix: 50% ALU với CPI 1; 30% load/store với CPI 2; 20% branch với CPI 3. Tính CPI trung bình.

**Bài 4.** Một tối ưu hóa giảm IC 20% nhưng làm CPI tăng 10%, tần số giữ nguyên. Thời gian CPU thay đổi bao nhiêu phần trăm?

**Bài 5.** Một tiến trình đa luồng có elapsed time 3 giây và tổng process CPU time 9 giây. Giải thích vì sao hai số liệu khác nhau và điều gì có thể suy ra về mức sử dụng nhiều lõi.

### Đáp án gợi ý

1. \(T=(3\times10^9\times2)/(3\times10^9)=2\) giây.
2. A: \(1,5\times10^9\times1,2/(2\times10^9)=0,9\) giây. B: \(1,8\times10^9\times1,4/(3\times10^9)=0,84\) giây. B nhanh hơn theo mô hình đã cho.
3. \(CPI=0,5\times1+0,3\times2+0,2\times3=1,7\).
4. Tỷ lệ thời gian mới/cũ là \(0,8\times1,1=0,88\), nên thời gian giảm 12%.
5. Process CPU time cộng thời gian CPU của các luồng; tổng 9 giây trong khi wall time 3 giây cho thấy tiến trình đã dùng trung bình tương đương khoảng 3 lõi trong khoảng đo, nếu cách tính CPU time và khoảng đo tương ứng.

## 26. Ghi nhớ

Phương trình cơ bản để ước lượng thời gian CPU là:

\[
\boxed{T_{\text{CPU}}=\frac{IC\times CPI}{f}}
\]

IC là số lệnh máy thực thi; CPI là số chu kỳ trung bình trên mỗi lệnh; \(f\) là số chu kỳ mỗi giây. CPI toàn chương trình là trung bình có trọng số theo instruction mix. Pipeline, data dependency, branch misprediction, cache miss, TLB và memory stall đều có thể làm CPI thay đổi. Compiler và ISA ảnh hưởng IC; tần số thực tế chịu giới hạn công suất và nhiệt.

GHz cao không tự động có nghĩa chương trình chạy nhanh. Hãy xét cả IC, CPI và clock rate trên cùng workload, đồng thời phân biệt CPU time với elapsed time, nhất là trong chương trình đa luồng. **Muốn tối ưu đúng, hãy đo cycles và instructions, xác định bottleneck rồi cải thiện thành phần chi phối thời gian thực thi.**
