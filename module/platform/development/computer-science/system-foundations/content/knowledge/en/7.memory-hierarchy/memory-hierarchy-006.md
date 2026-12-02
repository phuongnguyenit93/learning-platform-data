# Cache nhiều cấp và thời gian truy cập bộ nhớ trung bình

Trong module **Computer Science System Foundations**, phân cấp bộ nhớ giải thích vì sao CPU có thể xử lý một số dữ liệu rất nhanh nhưng phải chờ lâu khi dữ liệu nằm ở RAM. CPU thường có nhiều cấp cache như L1, L2 và L3/LLC (*Last-Level Cache*). Các cấp này giữ bản sao của những cache line được truy cập gần đây hoặc có khả năng sớm được dùng lại. Khi cache hit, CPU lấy dữ liệu từ cấp cache phù hợp; khi miss, yêu cầu được tìm ở cấp thấp hơn và cuối cùng có thể đi đến DRAM.

**Average Memory Access Time (AMAT)** là mô hình ước lượng thời gian truy cập bộ nhớ trung bình, kết hợp hit time, miss rate và miss penalty. Công thức giúp định lượng lợi ích của cache nhiều cấp, nhưng cần đọc đúng khái niệm *local miss rate* và *global miss rate*. AMAT cũng chỉ mô tả một phần hiệu năng: CPU hiện đại có thể chồng lấp nhiều lần truy cập, dùng prefetching, out-of-order execution và nhiều kênh bộ nhớ, nên thời gian thực tế còn phụ thuộc memory-level parallelism và bandwidth.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích locality theo thời gian và không gian, và vì sao cache tận dụng được hai tính chất này.
- Mô tả vai trò của L1, L2, L3/LLC và quan hệ giữa cache với DRAM.
- Giải thích cache line, tag, index, offset, set và associativity.
- Phân biệt cache hit, cache miss, hit time và miss penalty.
- Nhận diện compulsory, capacity, conflict và coherence miss.
- Tính AMAT cho cache một cấp và nhiều cấp bằng local miss rate.
- Chuyển đổi local miss rate sang global miss rate khi cần.
- Giải thích tác động của cache miss đến CPI và thời gian chạy.
- Mô tả write-through, write-back, write-allocate và cache coherence.
- Nhận diện false sharing và tác động của truy cập tuần tự, stride và pointer chasing.
- Đo cache references/misses bằng công cụ phần cứng và diễn giải giới hạn của số đo.

## 1. Vì sao cần cache nhiều cấp?

CPU có thể thực hiện nhiều phép tính trong một chu kỳ hoặc vài chu kỳ, trong khi truy cập DRAM thường cần nhiều chu kỳ hơn đáng kể. Nếu CPU phải chờ DRAM cho mọi lần đọc/ghi, pipeline thường xuyên bị stall và năng lực tính toán bị lãng phí.

Cache đặt một lượng nhỏ bộ nhớ SRAM có độ trễ thấp gần lõi CPU để giữ dữ liệu và lệnh có khả năng được truy cập lại. Vì SRAM nhanh nhưng tốn diện tích và chi phí hơn DRAM, hệ thống dùng nhiều cấp:

- **L1 cache:** nhỏ và rất nhanh, thường riêng cho từng core; nhiều CPU tách L1 instruction cache và L1 data cache.
- **L2 cache:** lớn hơn L1 và thường chậm hơn; có thể riêng từng core hoặc được tổ chức theo cụm core.
- **L3/LLC:** thường lớn hơn và có thể được nhiều core chia sẻ; chi tiết phụ thuộc vi kiến trúc.
- **DRAM:** dung lượng lớn hơn nhiều nhưng độ trễ cao hơn cache trên chip.

```mermaid
flowchart TD
    CPU[Core CPU] --> L1[L1 Instruction / Data]
    L1 -->|Miss| L2[L2 Cache]
    L2 -->|Miss| L3[L3 / Last-Level Cache]
    L3 -->|Miss| RAM[DRAM]
    RAM -->|Fill cache line| L3
    L3 -->|Fill cache line| L2
    L2 -->|Fill cache line| L1
```

Sơ đồ mô tả đường tìm dữ liệu khái quát. Một số bộ xử lý không có L3, có LLC dùng chung theo tile, hoặc có cache victim/exclusive. Cache có thể inclusive, exclusive hoặc non-inclusive; không nên giả định mọi CPU tổ chức giống nhau.

### Cache hit và cache miss

- **Cache hit:** dữ liệu cần thiết có trong cấp cache đang được kiểm tra; CPU có thể tiếp tục với độ trễ của cấp đó.
- **Cache miss:** dữ liệu không có ở cấp đang kiểm tra; yêu cầu phải được phục vụ từ cấp thấp hơn hoặc DRAM.
- **Hit time:** thời gian cần để kiểm tra cấp cache và cung cấp dữ liệu khi hit.
- **Miss penalty:** chi phí bổ sung khi miss, gồm tìm cấp thấp hơn, truyền cache line, cập nhật cache và các chi phí liên quan.

Với cache nhiều cấp, miss ở L1 chưa có nghĩa phải truy cập DRAM. L2 hoặc L3 có thể đáp ứng yêu cầu với chi phí thấp hơn nhiều.

## 2. Locality: lý do cache có thể dự đoán dữ liệu

Cache hiệu quả nhờ chương trình thường có **locality**:

### Temporal locality — tính cục bộ theo thời gian

Dữ liệu hoặc lệnh vừa được truy cập có khả năng được truy cập lại trong thời gian gần. Ví dụ:

```c
for (int i = 0; i < 1000000; i++) {
    sum += counter;
}
```

Biến `counter` được dùng lặp lại; sau lần truy cập đầu, dữ liệu có thể còn trong cache.

### Spatial locality — tính cục bộ theo không gian

Khi một địa chỉ được truy cập, các địa chỉ gần nó có khả năng sớm được truy cập. Ví dụ duyệt mảng liên tiếp:

```c
for (size_t i = 0; i < n; i++) {
    sum += array[i];
}
```

Cache thường nạp theo **cache line**, không chỉ một byte. Khi một phần tử được nạp, các phần tử lân cận nằm cùng line cũng có sẵn.

### Sequential access và pointer chasing

Duyệt mảng liên tiếp tận dụng spatial locality và thường dễ được hardware prefetcher dự đoán. Ngược lại, pointer chasing đi theo địa chỉ được lưu trong node hiện tại:

```c
node = node->next;
```

Địa chỉ tiếp theo chỉ biết sau khi đọc node hiện tại. Chuỗi phụ thuộc này hạn chế khả năng CPU chồng lấp nhiều lần truy cập bộ nhớ và có thể tạo latency cao nếu các node nằm rải rác.

Locality là thuộc tính của workload và cách bố trí dữ liệu, không phải một bảo đảm rằng cache luôn hit. Một chương trình có working set lớn hơn cache hoặc truy cập ngẫu nhiên có thể có miss rate cao.

## 3. Cache line và cấu trúc địa chỉ

Cache trao đổi dữ liệu theo đơn vị **cache line**. Kích thước thường gặp trên nhiều CPU desktop/server hiện đại là 64 byte, nhưng phải kiểm tra kiến trúc cụ thể thay vì coi đây là hằng số phổ quát.

Một địa chỉ được chia thành các phần khái niệm:

- **Block/byte offset:** chọn byte bên trong cache line.
- **Index:** chọn set trong cache.
- **Tag:** xác định line đang lưu có đúng block địa chỉ yêu cầu hay không.

Ví dụ, giả sử cache dữ liệu có dung lượng 32 KiB, cache line 64 byte và 8-way set associative:

\[
\text{Số set} = \frac{32\times 1024}{64\times 8}=64
\]

Do đó:

- Offset cần \(\log_2 64=6\) bit.
- Index cần \(\log_2 64=6\) bit.
- Các bit còn lại được dùng làm tag theo độ rộng địa chỉ vật lý mà cache triển khai.

```text
|              Tag              | Index | Offset |
|     nhận diện block            | set   | byte   |
```

CPU tra set theo index, so sánh tag của các way trong set, rồi kiểm tra valid bit và quyền truy cập phù hợp. Nếu có tag khớp và line hợp lệ, truy cập là hit.

## 4. Direct-mapped, set-associative và fully associative

**Associativity** cho biết một block bộ nhớ có thể được đặt ở bao nhiêu vị trí trong cache.

| Tổ chức | Vị trí một block có thể vào | Đánh đổi |
|---|---|---|
| Direct-mapped | Chính xác một line trong set tương ứng | Đơn giản, nhanh, nhưng dễ conflict miss |
| N-way set-associative | Một trong N way của set | Giảm conflict miss, cần chọn way thay thế |
| Fully associative | Bất kỳ line nào trong cache | Linh hoạt nhất, tìm kiếm/triển khai phức tạp hơn |

Khi một set đầy và cần nạp block mới, cache phải chọn line để thay thế. Các chính sách có thể gồm pseudo-LRU, tree-PLRU, random hoặc chính sách đặc thù của vi kiến trúc. Không nên giả định CPU luôn dùng LRU chính xác.

### Ví dụ conflict miss

Nếu hai vùng dữ liệu có địa chỉ ánh xạ vào cùng một set trong cache direct-mapped, chúng có thể liên tục đẩy nhau ra dù tổng working set vẫn nhỏ hơn dung lượng cache. Tăng associativity hoặc thay đổi cách bố trí dữ liệu có thể giảm xung đột này.

## 5. Các loại cache miss

Một phân loại thường dùng là mô hình ba loại miss:

- **Compulsory/cold miss:** lần đầu tiên block được truy cập; cache chưa thể có dữ liệu đó.
- **Capacity miss:** working set cần dùng vượt dung lượng cache hữu hiệu, khiến block bị đẩy ra trước khi được dùng lại.
- **Conflict miss:** nhiều block cạnh tranh cùng set do cách ánh xạ, dù tổng dung lượng dữ liệu có thể chưa vượt cache.

Trong hệ thống đa lõi còn có **coherence miss** hoặc miss do invalidation: một core mất bản sao cache vì core khác ghi vào cùng cache line theo giao thức coherence.

Các loại miss giúp phân tích nguyên nhân. Tăng dung lượng cache có thể giảm capacity miss nhưng không chắc giải quyết được conflict miss, pointer chasing hoặc false sharing.

## 6. Cache nhiều cấp và các kiểu tổ chức

Các cấp cache khác nhau về dung lượng, độ trễ, quyền sở hữu và quan hệ bao hàm:

- **Private cache:** chỉ một core sử dụng; giảm tranh chấp và hỗ trợ hit nhanh.
- **Shared cache:** nhiều core dùng chung LLC; dữ liệu được chia sẻ dễ hơn nhưng có thể phát sinh tranh chấp dung lượng/bandwidth.
- **Inclusive hierarchy:** LLC chứa bản sao của các line đang có trong những cache gần CPU hơn, chẳng hạn L1/L2; một line ở L1/L2 cũng hiện diện trong LLC.
- **Exclusive hierarchy:** một block thường chỉ nằm ở một cấp trong nhóm cache được xét, tăng tổng dung lượng hữu hiệu nhưng cần di chuyển line giữa các cấp.
- **Non-inclusive/non-exclusive:** không bảo đảm quan hệ bao hàm theo hai hướng.

Một số CPU dùng L1/L2 private và L3 shared; CPU khác có cấu trúc khác. Hãy đọc tài liệu vi kiến trúc hoặc kiểm tra sysfs thay vì suy luận từ tên cấp cache.

### Inclusive cache có thể hỗ trợ coherence

Trong một số thiết kế, LLC inclusive có thể giúp theo dõi các bản sao ở cache riêng của core. Khi line bị loại khỏi LLC, hệ thống có thể cần invalidation ở cache con. Tuy nhiên, đây là lựa chọn kiến trúc có đánh đổi; không phải mọi LLC đều inclusive.

## 7. AMAT cho cache một cấp

**Average Memory Access Time** là thời gian trung bình cho một lần truy cập, dựa trên hit time và xác suất miss.

Với một cache trước DRAM:

\[
\boxed{AMAT = Hit\ Time + Miss\ Rate \times Miss\ Penalty}
\]

Trong đó:

- `Hit Time`: thời gian lấy dữ liệu khi cache hit.
- `Miss Rate`: tỷ lệ truy cập không tìm thấy dữ liệu trong cache.
- `Miss Penalty`: thời gian bổ sung khi miss, ngoài hit time đã tính.

Ví dụ: hit time là 1 ns, miss rate là 5% và miss penalty là 60 ns:

\[
AMAT = 1 + 0.05\times 60 = 4\ ns
\]

Mỗi lần truy cập trung bình mất 4 ns theo mô hình đơn giản. Không phải mọi lần truy cập đều mất đúng 4 ns; một số hit nhanh, một số miss chậm.

### Tác động của hit time và miss rate

Giảm miss rate không phải mục tiêu duy nhất. Một cache lớn hơn hoặc associativity cao hơn có thể giảm miss rate nhưng làm tăng hit time, điện năng hoặc độ phức tạp. AMAT cho phép đánh giá cả hai yếu tố trong cùng một mô hình.

Ví dụ hai thiết kế:

| Thiết kế | Hit time | Miss rate | Miss penalty | AMAT |
|---|---:|---:|---:|---:|
| A | 1 ns | 8% | 50 ns | 5 ns |
| B | 1.5 ns | 4% | 50 ns | 3.5 ns |

Thiết kế B có hit time cao hơn nhưng miss rate thấp hơn đủ nhiều để AMAT giảm.

## 8. AMAT cho cache nhiều cấp

Khi có L1, L2 và DRAM, một truy cập có thể hit ở L1, miss L1 nhưng hit L2, hoặc miss cả hai rồi đến DRAM.

Với hai cấp cache:

\[
AMAT = T_{L1} + MR_{L1}\times (T_{L2}+MR_{L2,local}\times P_{mem})
\]

Trong đó:

- \(T_{L1}\): thời gian tra và hit ở L1.
- \(MR_{L1}\): tỷ lệ truy cập miss ở L1.
- \(T_{L2}\): thời gian tra L2 khi đã miss L1.
- \(MR_{L2,local}\): tỷ lệ miss của L2 trong số những truy cập đã đến L2.
- \(P_{mem}\): penalty để lấy dữ liệu từ DRAM, ngoài thời gian tra L2.

Với ba cấp cache:

\[
AMAT = T_{L1} + MR_{L1}\left(T_{L2}+MR_{L2,local}\left(T_{L3}+MR_{L3,local}P_{mem}\right)\right)
\]

Mỗi miss rate trong biểu thức lồng nhau là **local miss rate**: tỷ lệ miss có điều kiện trên số yêu cầu đã đi đến cấp đó.

### Ví dụ tính AMAT ba cấp

Giả sử các giá trị minh họa:

- L1 hit time: 1 ns; L1 local miss rate: 5%.
- L2 hit time: 4 ns; L2 local miss rate: 20%.
- L3 hit time: 12 ns; L3 local miss rate: 25%.
- DRAM miss penalty sau L3: 80 ns.

Thay vào công thức:

\[
\begin{aligned}
AMAT &= 1 + 0.05\left(4+0.20\left(12+0.25\times80\right)\right)\\
     &= 1 + 0.05(4+0.20\times32)\\
     &= 1 + 0.05(10.4)\\
     &= 1.52\ ns
\end{aligned}
\]

Các con số là giả định để minh họa phép tính, không phải độ trễ chuẩn của một CPU cụ thể. Trên phần cứng thật, hit time và miss penalty phụ thuộc tần số, topology, số core, trạng thái cache, NUMA và loại truy cập.

## 9. Local miss rate và global miss rate

Đây là điểm dễ gây sai khi tính AMAT.

- **L1 local miss rate:** số miss L1 chia cho tổng số yêu cầu được gửi đến L1.
- **L2 local miss rate:** số miss L2 chia cho số yêu cầu thực sự đến L2, tức các yêu cầu đã miss L1.
- **L2 global miss rate:** số miss L2 chia cho tổng số yêu cầu ban đầu ở L1.

Nếu L1 local miss rate là 5% và L2 local miss rate là 20%, thì tỷ lệ truy cập ban đầu đi đến DRAM sau khi miss cả L1 và L2 là:

\[
MR_{global,DRAM}=0.05\times0.20=0.01=1\%
\]

Không được nhân L1 miss rate với một L2 miss rate đã là global; điều đó sẽ nhân xác suất hai lần và làm kết quả sai.

### Dùng global miss rate trong công thức

Nếu dùng global miss rate, có thể viết theo từng penalty có điều kiện:

\[
AMAT = T_{L1} + MR_{L1}T_{L2} + MR_{global,L2}P_{mem}
\]

Với \(MR_{global,L2}=MR_{L1}\times MR_{L2,local}\). Công thức này tương đương với công thức lồng nhau hai cấp khi các đại lượng được định nghĩa nhất quán.

## 10. AMAT không phải toàn bộ thời gian thực thi

AMAT mô hình hóa thời gian trung bình của một lần truy cập bộ nhớ theo giả định đã chọn. CPU hiện đại có thể phát nhiều yêu cầu cùng lúc và chồng lấp thời gian chờ. Vì vậy, tổng thời gian stall không luôn bằng số lần miss nhân miss penalty.

Một số yếu tố ảnh hưởng:

- **Memory-level parallelism (MLP):** nhiều cache miss độc lập có thể cùng chờ; latency của chúng có thể được chồng lấp.
- **Out-of-order execution:** CPU có thể thực thi các lệnh độc lập trong khi chờ dữ liệu.
- **Hardware prefetching:** dự đoán và nạp cache line trước khi chương trình yêu cầu.
- **Write buffer:** cho phép CPU tiếp tục sau một số store mà không chờ ghi ngay đến DRAM.
- **Memory bandwidth:** nhiều yêu cầu đồng thời có thể bão hòa băng thông dù latency riêng lẻ không đổi.
- **NUMA:** thời gian truy cập phụ thuộc trang nằm ở node bộ nhớ nào so với core.

Do đó, AMAT hữu ích để so sánh và giải thích xu hướng, còn đánh giá hiệu năng thực tế cần đo cycles, CPI, throughput, latency và các counter phù hợp.

## 11. Cache miss ảnh hưởng CPI như thế nào?

Khi CPU chờ dữ liệu, pipeline có thể stall. Một mô hình đơn giản:

\[
CPI = CPI_{base}+Memory\ Stall\ Cycles\ per\ Instruction
\]

Nếu chương trình thực hiện trung bình 0,4 lần truy cập dữ liệu mỗi instruction, L1 miss rate là 5%, và mỗi L1 miss tạo ra 20 chu kỳ stall không chồng lấp, phần stall ước lượng là:

\[
0.4\times0.05\times20=0.4\ cycles/instruction
\]

Nếu CPI nền là 1,0 thì CPI tổng đơn giản ước lượng là 1,4. Ví dụ bỏ qua instruction-cache miss, TLB miss, overlap, prefetch và các stall khác. Trên CPU out-of-order, số chu kỳ stall thực tế có thể thấp hơn phép nhân thẳng này vì một phần miss được chồng lấp.

## 12. Chính sách ghi: write-through và write-back

Cache cần xác định khi CPU ghi dữ liệu thì cập nhật cấp cache và bộ nhớ thấp hơn như thế nào.

### Write-through

Khi ghi, cache cập nhật line và chuyển ghi xuống cấp thấp hơn theo chính sách. Dữ liệu ở cấp thấp được cập nhật sớm hơn, nhưng cách này tạo nhiều traffic ghi; write buffer thường giúp giảm thời gian CPU phải chờ.

### Write-back

Cache chỉ cập nhật line trong cache và đánh dấu **dirty**. Dữ liệu được ghi xuống cấp thấp hơn khi line bị thay thế hoặc theo cơ chế flush/eviction. Cách này giảm traffic ghi nhưng cần quản lý dirty bit và bảo đảm coherence.

### Write-allocate và no-write-allocate

- **Write-allocate:** khi store miss, nạp line vào cache rồi cập nhật; thường đi cùng write-back.
- **No-write-allocate:** khi store miss, ghi xuống cấp thấp hơn mà không nhất thiết nạp line vào cache; thường đi cùng write-through.

Đây là các chính sách phổ biến, không phải mọi CPU áp dụng đúng một cặp cố định cho mọi loại truy cập. Store buffer, non-temporal store và lệnh cache-control có thể thay đổi hành vi.

## 13. Cache coherence trên hệ thống đa lõi

Khi nhiều core có bản sao cùng một cache line, một core ghi dữ liệu có thể làm bản sao ở core khác trở nên stale. Giao thức **cache coherence** phối hợp trạng thái line để các core nhìn thấy thứ tự cập nhật phù hợp với mô hình bộ nhớ của kiến trúc.

Một giao thức phổ biến để minh họa là MESI:

- **Modified (M):** line chỉ có bản sửa đổi trong cache này; bộ nhớ thấp hơn có thể chưa cập nhật.
- **Exclusive (E):** line chỉ có trong cache này và sạch so với bộ nhớ thấp hơn.
- **Shared (S):** line có thể được chia sẻ ở nhiều cache và sạch.
- **Invalid (I):** bản sao trong cache này không hợp lệ.

Khi một core muốn ghi line đang shared, hệ thống cần quyền sở hữu độc quyền và có thể gửi invalidation đến cache khác. Các giao thức thực tế có thể có trạng thái bổ sung như MOESI hoặc biến thể khác.

Coherence bảo đảm các bản sao của cùng một địa chỉ không mâu thuẫn theo quy tắc giao thức. Nó không thay thế memory ordering/fence: thứ tự quan sát giữa các thao tác trên những địa chỉ khác nhau còn phụ thuộc mô hình bộ nhớ và đồng bộ của chương trình.

## 14. False sharing

**False sharing** xảy ra khi hai core cập nhật các biến độc lập nhưng những biến đó nằm trên cùng một cache line. Dù chương trình không chia sẻ cùng biến logic, coherence vẫn phải chuyển quyền sở hữu cả line giữa các core.

Ví dụ:

```c
struct Counters {
    long worker_a;
    long worker_b;
};
```

Nếu hai luồng trên hai core liên tục tăng `worker_a` và `worker_b`, hai biến có thể nằm cùng cache line. Việc ghi qua lại làm line bị invalidated và chuyển quyền sở hữu liên tục, giảm hiệu năng.

Một cách giảm false sharing là bố trí dữ liệu độc lập ở các cache line khác nhau, ví dụ padding hoặc align theo kích thước line phù hợp với nền tảng. Không nên hard-code giả định 64 byte mà không kiểm tra kiến trúc; cũng cần đo trước/sau để xác nhận đây là bottleneck thật.

## 15. Thực hành: locality, working set và AMAT

Mục tiêu của lab là quan sát thay đổi khi working set và access pattern thay đổi. Có thể dùng một chương trình duyệt mảng hoặc benchmark có sẵn, rồi chạy các biến thể:

1. **Sequential scan:** đọc các phần tử theo thứ tự liên tiếp.
2. **Strided scan:** đọc mỗi phần tử thứ 8 hoặc thứ 16.
3. **Random access:** truy cập vị trí theo thứ tự giả ngẫu nhiên.
4. **Pointer chasing:** mỗi node trỏ đến node kế tiếp ở vị trí khó dự đoán.
5. **Working set nhỏ/lớn:** thay đổi dung lượng dữ liệu để lần lượt vừa L1, L2, LLC rồi vượt LLC.

### Dự đoán trước khi đo

| Mẫu truy cập | Locality nổi bật | Xu hướng có thể quan sát |
|---|---|---|
| Sequential scan | Spatial locality cao | Prefetcher có thể giúp, bandwidth quan trọng |
| Strided scan | Spatial locality giảm khi stride lớn | Có thể lãng phí byte trong cache line |
| Random access | Spatial/temporal locality thấp | Miss rate và latency có thể tăng |
| Pointer chasing | Phụ thuộc dữ liệu tuần tự | MLP thấp do địa chỉ tiếp theo phụ thuộc lần đọc trước |
| Working set vừa L1/L2 | Có khả năng hit ở cấp gần | Latency thấp hơn khi cache warm |
| Working set vượt LLC | Nhiều truy cập phải đến DRAM hơn | Miss penalty và bandwidth trở nên quan trọng |

Không phải kết quả nào cũng giống dự đoán: prefetcher, TLB, NUMA, compiler vectorization và phần cứng có thể thay đổi kết quả.

### Ví dụ vòng lặp tuần tự và stride

```c
uint64_t sum = 0;
for (size_t i = 0; i < count; i++) {
    sum += values[i];
}
```

So sánh với:

```c
uint64_t sum = 0;
for (size_t i = 0; i < count; i += 16) {
    sum += values[i];
}
```

Vòng lặp thứ hai chạm ít phần tử hơn nhưng có thể vẫn nạp cả cache line để dùng một phần nhỏ. Cần so sánh throughput theo byte hữu ích và số cache miss, không chỉ thời gian tổng vì số phép tính và số byte đọc khác nhau.

## 16. Đo cache trên Linux

### Xem cấu hình cache

```bash
lscpu
```

Trên Linux, thông tin cache cũng thường có ở:

```bash
ls /sys/devices/system/cpu/cpu0/cache/
cat /sys/devices/system/cpu/cpu0/cache/index0/level
cat /sys/devices/system/cpu/cpu0/cache/index0/size
cat /sys/devices/system/cpu/cpu0/cache/index0/coherency_line_size
```

Các `index*` đại diện các cache được kernel công bố cho CPU đó; kiểm tra `level`, `type`, `size`, `ways_of_associativity` và `coherency_line_size` để hiểu cấu trúc. CPU khác hoặc kernel khác có thể sắp xếp index theo cách khác.

### Đếm cache references và misses

```bash
perf stat -e cycles,instructions,cache-references,cache-misses ./benchmark
```

Có thể xem các event chi tiết hơn nếu CPU hỗ trợ:

```bash
perf list | grep -i cache
perf stat -d ./benchmark
```

Các event generic `cache-references` và `cache-misses` không phải lúc nào cũng ánh xạ giống nhau giữa mọi CPU; chúng có thể đại diện cho một tập sự kiện được kernel chọn. Event L1/LLC cụ thể phụ thuộc model CPU và quyền truy cập PMU. Đọc mô tả event từ `perf list` trước khi diễn giải.

### Giảm nhiễu phép đo

- Chạy nhiều lần và so sánh median hoặc phân phối, không chỉ một lần.
- Warm-up chương trình để tách chi phí khởi động khỏi vùng đo.
- Pin tiến trình vào CPU phù hợp bằng `taskset` nếu cần giảm migration.
- Ghi rõ compiler, optimization flags, CPU model và kích thước working set.
- Tránh chạy workload cạnh tranh trên cùng máy trong lúc đo.
- Kiểm tra NUMA placement nếu máy có nhiều node bộ nhớ.
- Không diễn giải cache miss counter thành thời gian truy cập trực tiếp nếu chưa biết event và cách chồng lấp.

`valgrind --tool=cachegrind` có thể mô phỏng một số hành vi cache để so sánh access pattern, nhưng đó không phải phép đo latency trực tiếp của cache phần cứng đang chạy.

## 17. Từ miss rate đến AMAT trong bài đo

Giả sử một benchmark có:

- L1 hit time ước lượng từ tài liệu vi kiến trúc.
- L1 local miss rate đo bằng PMU hoặc simulator.
- L2 hit time và local miss rate lấy từ tài liệu hoặc counter phù hợp.
- DRAM penalty ước lượng theo phép đo latency riêng.

Có thể thay vào công thức lồng nhau để tính AMAT ước lượng. Ghi rõ nguồn của từng tham số. Counter phần cứng thường không cung cấp trực tiếp mọi hit time hoặc miss penalty; cần kết hợp tài liệu CPU, benchmark latency và mô hình.

Ví dụ minh họa hai cấp:

\[
T_{L1}=1\ ns,\quad MR_{L1}=0.04
\]

\[
T_{L2}=5\ ns,\quad MR_{L2,local}=0.15,\quad P_{mem}=70\ ns
\]

\[
AMAT=1+0.04(5+0.15\times70)=1.62\ ns
\]

Tỷ lệ truy cập ban đầu đi đến DRAM là:

\[
0.04\times0.15=0.006=0.6\%
\]

Phần lớn yêu cầu được phục vụ ở L1 hoặc L2, nên dù DRAM penalty lớn, đóng góp vào trung bình được nhân với xác suất miss qua cả hai cấp.

## 18. Những giới hạn của AMAT

AMAT hữu ích nhưng không phải mô hình đầy đủ cho mọi CPU:

- L1/L2 có thể được tra song song hoặc tuần tự tùy thiết kế; công thức cần khớp cách triển khai.
- Một miss có thể chồng lấp với miss khác; latency không cộng tuyến tính cho mọi yêu cầu.
- Prefetcher có thể biến demand miss thành hit hoặc tạo traffic không được phản ánh đầy đủ trong công thức cơ bản.
- Writeback, store buffer, write combining và cache coherence làm đường ghi khác đường đọc.
- DRAM có hàng đợi và bandwidth; tải nhiều core có thể tăng latency.
- TLB miss và page fault là các tầng khác; AMAT cache không bao gồm đầy đủ chi phí dịch địa chỉ hay page fault.
- NUMA làm thời gian DRAM phụ thuộc vị trí node và chính sách đặt trang.

Vì vậy, hãy dùng AMAT để hiểu tác động xác suất và penalty, sau đó kiểm chứng bằng benchmark và counter phù hợp.

## 19. Lỗi thường gặp khi tính và đo

**Dùng global miss rate như local miss rate.** Miss rate của L2 trong số yêu cầu đến L2 khác với tỷ lệ trên toàn bộ truy cập L1. Phải xác định mẫu số trước khi nhân xác suất.

**Cộng toàn bộ miss penalty của mọi cấp.** Một truy cập hit L2 không chịu penalty DRAM. Chỉ nhân chi phí cấp tiếp theo với xác suất miss ở cấp trước.

**Quên hit time của cấp thấp hơn.** Khi L1 miss, phải tính thời gian tra L2 trước khi xét L2 miss penalty.

**Coi cache line luôn là 64 byte.** Đây là giá trị phổ biến nhưng cần kiểm tra CPU cụ thể.

**Cho rằng cache miss luôn làm CPU chờ toàn bộ penalty.** Out-of-order execution và MLP có thể chồng lấp một phần thời gian chờ.

**Cho rằng tăng cache size luôn làm chương trình nhanh hơn.** Hit time, bandwidth, associativity, locality và workload đều ảnh hưởng.

**Đọc `cache-misses` như thể đó là mọi loại L1/LLC miss.** Event generic phụ thuộc PMU và kernel; cần kiểm tra định nghĩa.

**So sánh benchmark khác số byte hoặc phép tính mà không chuẩn hóa.** Sequential và stride loop có lượng công việc khác nhau; cần so sánh cùng metric như cycles/element, byte/s hoặc misses/kiB.

## 20. Quy trình phân tích cache và AMAT

1. **Xác định CPU:** ghi model, số core, cache size, line size và topology.
2. **Mô tả workload:** kích thước dữ liệu, access pattern, read/write ratio và số luồng.
3. **Dự đoán locality:** xác định temporal/spatial locality và working set.
4. **Chọn metric:** cycles, instructions, IPC/CPI, cache references/misses, bandwidth và latency.
5. **Đo có kiểm soát:** warm-up, pin CPU nếu cần, chạy nhiều lần và ghi cấu hình.
6. **Tính miss rate:** xác định rõ local hay global và mẫu số của từng cấp.
7. **Tính AMAT:** dùng hit time và miss penalty phù hợp với cấu trúc cache.
8. **Đối chiếu hiệu năng:** xem CPI, throughput, memory bandwidth và MLP để biết AMAT có giải thích được kết quả hay không.
9. **Thử thay đổi:** cải thiện locality, bố trí dữ liệu, giảm false sharing hoặc thay đổi working set rồi đo lại.

## Câu hỏi tự kiểm tra

1. Vì sao cache line tận dụng spatial locality tốt hơn việc chỉ nạp đúng một byte?
2. Cache direct-mapped dễ gặp conflict miss hơn set-associative như thế nào?
3. Nếu L1 local miss rate là 8% và L2 local miss rate là 25%, tỷ lệ truy cập ban đầu đến DRAM là bao nhiêu?
4. Với L1 hit time 1 ns, L1 miss rate 4%, L2 hit time 5 ns, L2 local miss rate 10% và DRAM penalty 60 ns, hãy tính AMAT.
5. Vì sao local miss rate của L2 có mẫu số là số yêu cầu đến L2?
6. Vì sao AMAT thấp không luôn bảo đảm throughput cao?
7. False sharing có thể xảy ra dù hai thread cập nhật hai biến khác nhau vì sao?
8. Write-back khác write-through ở thời điểm cập nhật cấp bộ nhớ thấp hơn như thế nào?
9. Vì sao pointer chasing thường khó tận dụng memory-level parallelism?
10. Khi dùng `perf`, tại sao phải kiểm tra định nghĩa event trước khi diễn giải cache miss?

### Gợi ý trả lời

- Cache line nạp các byte lân cận nên một lần miss có thể phục vụ nhiều lần truy cập gần nhau.
- Direct-mapped chỉ có một vị trí cho mỗi set; set-associative cho block nhiều way để tránh một số xung đột.
- Global DRAM miss rate là \(0.08\times0.25=2\%\).
- \(AMAT=1+0.04(5+0.10\times60)=1.44\ ns\).
- L2 chỉ được tra khi L1 miss, nên local miss rate của L2 tính trên tập yêu cầu đã đến L2.
- AMAT không mô tả đầy đủ bandwidth, MLP, overlap, coherence hoặc scheduler.
- Hai biến có thể nằm cùng cache line; coherence chuyển quyền sở hữu line dù biến logic khác nhau.
- Write-through cập nhật cấp thấp sớm; write-back giữ dirty line và ghi xuống khi flush/eviction.
- Địa chỉ node tiếp theo phụ thuộc dữ liệu vừa đọc nên khó phát nhiều yêu cầu độc lập.
- Event PMU khác nhau theo CPU; tên generic có thể không đại diện mọi cấp cache.

## Ghi nhớ

Cache nhiều cấp đặt các bộ nhớ nhỏ và nhanh giữa CPU với DRAM. Locality theo thời gian và không gian giúp cache giữ dữ liệu có khả năng được dùng lại. Cache line được ánh xạ vào set theo tag/index/offset; associativity ảnh hưởng conflict miss và chi phí tra cứu. AMAT một cấp là hit time cộng miss rate nhân miss penalty. Với nhiều cấp, mỗi local miss rate được nhân với xác suất yêu cầu đã miss ở các cấp trước; nhầm local với global miss rate sẽ làm sai kết quả. AMAT giải thích xu hướng độ trễ nhưng không bao gồm đầy đủ MLP, prefetching, bandwidth, coherence, NUMA và pipeline overlap. Hãy kết hợp phép tính với counter phần cứng, benchmark có kiểm soát và hiểu biết về vi kiến trúc để đánh giá hiệu năng.
