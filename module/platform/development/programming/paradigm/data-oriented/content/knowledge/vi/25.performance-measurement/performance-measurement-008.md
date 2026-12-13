# Đo dữ liệu lệch phân bố, nhiều biến thể và truy cập ngẫu nhiên

Một phép đo hiệu năng có thể cho kết quả rất đẹp khi dữ liệu đầu vào được sắp liên tục, hầu hết bản ghi có cùng loại và mọi khóa được truy cập với tần suất như nhau. Tuy nhiên, trong hệ thống thực tế, một số khóa xuất hiện rất nhiều, các bản ghi có nhiều biến thể nghiệp vụ, còn phép truy cập có thể nhảy đến những vị trí xa nhau trong bộ nhớ. Một vòng lặp hoặc cấu trúc dữ liệu nhanh với input đều (*uniform*) chưa chắc nhanh với input lệch (*skewed*); một phép đọc tuần tự dễ prefetch chưa chắc đại diện cho chuỗi tra cứu theo ID ngẫu nhiên.

Bài học này thuộc chương **Đo hiệu năng** của module `DATA_ORIENTED_PROGRAMMING`. Tư duy lập trình lấy dữ liệu làm trung tâm giúp ta xác định hợp đồng, giảm trạng thái biến đổi, tách xử lý khỏi cách biểu diễn và đánh giá các lựa chọn như AoS/SoA, tính cục bộ, ECS, batch và SIMD. Ở bước đo đạc, mục tiêu không phải chứng minh một tối ưu “luôn nhanh”, mà là **xây dựng workload có phân bố và thứ tự truy cập phản ánh bài toán thực, kiểm tra tính đúng rồi diễn giải số đo có điều kiện**.

Sau bài học, bạn có thể:

1. Phân biệt **phân bố khóa**, **phân bố biến thể bản ghi** và **thứ tự/vị trí truy cập**.
2. Tạo dữ liệu thử uniform, hotspot và gần Zipf bằng seed cố định; kiểm tra thực tế dữ liệu đã sinh.
3. So sánh các cách truy cập tuần tự, gather theo chỉ số, truy cập ngẫu nhiên độc lập và pointer chasing có phụ thuộc.
4. Nhận diện tác động của cache locality, branch predictor, JIT polymorphism, allocation, GC và memory bandwidth.
5. Thiết kế ma trận benchmark nhiều kích thước, nhiều tỷ lệ biến thể và nhiều kiểu dữ liệu mà không đánh đồng các câu hỏi thực nghiệm.
6. Dùng JMH trên Java 17 để đo các truy cập đã chuẩn bị sẵn, phân biệt chi phí setup với hot path, và đối chiếu kết quả trước khi đo.
7. Đọc kết quả dưới dạng throughput/latency kèm sai số, phân bố workload và các giới hạn của phép đo.

## 1. Trước khi đo: mô tả workload, không chỉ mô tả code

Giả sử một dịch vụ telemetry có một triệu cảm biến. Mỗi truy vấn nhận một `sensorId` và đọc giá trị đo mới nhất. Hai ứng viên lưu trữ là:

- Một mảng `int[] latestReading`, nếu ID có thể ánh xạ an toàn sang chỉ số dày đặc.
- Một bảng băm `Map<Integer, Integer>`, nếu ID thưa, biến động hoặc cần lưu metadata khác.

Đoạn code `latestReading[id]` và `map.get(id)` trông đơn giản, nhưng **thời gian thực thi còn phụ thuộc thứ tự các ID được hỏi**:

- 90–95% lượt hỏi nhắm vào một nhóm cảm biến rất nhỏ.
- Phần còn lại trải trên hàng trăm nghìn cảm biến khác.
- Các ID được gửi theo từng nhóm khách hàng hay bị xáo trộn.
- Bản ghi có thuộc nhiều kiểu xử lý khác nhau hay không.
- Có bao nhiêu thread cùng truy cập, dữ liệu có bị sửa và cache được giữ nóng không.

**Câu hỏi đo đúng** không phải “array có nhanh hơn map không?” một cách tuyệt đối, mà là:

> Với tập ID, phân bố yêu cầu, tần suất cập nhật và giới hạn bộ nhớ xác định, representation nào cho đúng kết quả với chi phí CPU, memory, GC và độ trễ chấp nhận được?

### 1.1. Ba trục độc lập dễ bị trộn lẫn

| Trục | Thay đổi gì? | Ví dụ | Vì sao ảnh hưởng |
| --- | --- | --- | --- |
| **Tần suất khóa** | Khóa nào được hỏi nhiều hơn | Uniform, 95% vào 1% khóa, Zipf | Hot set có thể nằm trong cache; khóa phổ biến gây contention/skew. |
| **Biến thể dữ liệu/xử lý** | Các hàng đi qua nhánh hoặc loại logic nào | 100% type A; A/B/C cân bằng; 95% A | Nhánh, inline cache, dispatch, layout, kích thước payload. |
| **Thứ tự và quan hệ giữa địa chỉ truy cập** | Lần đọc kế tiếp có liên quan lần trước không | Sequential, permuted, random gather, pointer chase | Prefetch, cache/TLB miss, memory-level parallelism. |

Một benchmark có thể phối hợp nhiều trục, nhưng khi phân tích phải biết **trục nào là biến độc lập** và điều gì được giữ cố định.

### 1.2. Phân biệt input, truy cập và tác vụ

Giữa hai bài toán sau có sự khác biệt:

1. **Đọc đúng 65.536 giá trị theo các khóa đã cho:** chỉ thay thứ tự xử lý các khóa, không thay tập truy vấn. Nếu phép tổng hợp giao hoán và hợp đồng cho phép reorder, kết quả tổng không đổi.
2. **Phục vụ 65.536 request theo thứ tự đến:** không phải lúc nào cũng được phép sort request theo khóa, vì SLA, thứ tự sự kiện hoặc side effect có thể thay đổi.

Do đó, việc sort chỉ số để cải thiện locality có thể là một **benchmark về tiềm năng batching**, không nhất thiết là phương án hợp lệ của API đang trả kết quả theo thời gian thực.

## 2. Phân bố đồng đều, hotspot và Zipf-like

### 2.1. Uniform: mọi khóa có cơ hội bằng nhau

Với `N` khóa và các lượt lấy mẫu độc lập:

\[
P(X=i)=\frac{1}{N},\quad i\in\{0,\ldots,N-1\}.
\]

Uniform là baseline dễ hiểu và hữu ích khi đo thuật toán truy cập. Nhưng dữ liệu thực thường có **long tail**: phần lớn khóa chỉ được dùng ít lần, số ít khóa chiếm phần lớn lưu lượng.

### 2.2. Hotspot: phần nhỏ khóa nhận phần lớn truy vấn

Ví dụ **HOT95**:

- 95% lượt truy cập chọn trong nhóm 1% khóa “nóng”.
- 5% lượt còn lại chọn trên toàn bộ `N` khóa.

Nếu nhóm nóng cũng nằm trong phần lựa chọn 5% còn lại, tỷ lệ thực tế vào nhóm nóng sẽ **hơi lớn hơn 95%**, không phải đúng 95%. Tên HOT95 mô tả cơ chế sinh, còn tỷ lệ thật phải được đo bằng histogram.

Với `N=100.000`, nhóm nóng gồm khoảng 1.000 khóa. Nếu mỗi giá trị chiếm 4 byte, chỉ payload nhóm nóng là khoảng 4 KB; nhưng **chi phí cache thực tế còn có cache-line footprint, metadata, bảng tra, cách sắp khóa và truy cập đồng thời**.

### 2.3. Zipf-like: xác suất giảm theo thứ hạng

Một mô hình truy cập lệch thường dùng phân bố Zipf:

\[
P(\text{rank}=r)=\frac{r^{-s}}{H_{N,s}},
\quad H_{N,s}=\sum_{j=1}^{N}j^{-s},
\quad 1\le r\le N.
\]

Tham số `s` kiểm soát mức lệch: `s=0` là uniform theo rank; `s` lớn hơn tạo nhóm top-rank phổ biến hơn. Ví dụ benchmark dùng `s=1` như một **kịch bản Zipf-like**, không khẳng định mọi workload sản xuất tuân theo Zipf.

Điểm quan trọng: **rank phổ biến không nhất thiết trùng vị trí bộ nhớ gần đầu mảng**. Nếu tự sinh rank 0,1,2,... và dùng trực tiếp làm chỉ số array, các khóa nóng sẽ vô tình nằm cạnh nhau, khiến thử nghiệm đo cả **phân bố lệch** lẫn **bố trí vật lý được tối ưu theo độ nóng**.

Để phân biệt hai hiệu ứng, có thể:

1. Sinh một permutation ngẫu nhiên `rankToKey[rank]`.
2. Lấy mẫu rank theo phân bố mong muốn.
3. Ánh xạ rank thành khóa vật lý thông qua `rankToKey`.

Sau đó, tạo một kịch bản khác cố ý **cluster hot keys** để đo riêng lợi ích sắp xếp dữ liệu theo độ nóng.

### 2.4. Không chỉ đếm số khóa: đo độ lệch đã sinh

Trước khi benchmark, cần thống kê input:

- `totalAccesses` và `uniqueKeys`.
- Phần trăm lượt truy cập dành cho **top 1%**, top 5% hoặc top 100 khóa.
- Tỷ lệ `NULL`/missing và miss lookup.
- Phần trăm khóa có fan-out lớn hoặc payload lớn.
- Phân bố số lần xuất hiện theo rank (rank-frequency plot).
- Nếu cần, chỉ số tập trung `HHI = sum(p_i^2)` với `p_i` là tỷ lệ truy cập của khóa `i`.

**Không đánh đồng “đặt tên ZIPF1” với việc workload thực đã có phân bố đúng**. Lấy mẫu hữu hạn có dao động; ghi seed, thuật toán sinh và kết quả histogram, đặc biệt khi benchmark gần điểm hòa vốn.

### 2.5. Skew tác động khác nhau đến từng thuật toán

| Cơ chế | Tác động có thể có khi lệch phân bố |
| --- | --- |
| Tra mảng dày đặc | Lặp lại hot keys giúp một phần working set có thể ở cache. |
| HashMap/hash join | Bucket/key nóng có thể được cache tốt, nhưng payload/indirection và va chạm vẫn ảnh hưởng. |
| Cache ứng dụng | Hit rate có thể cao hơn nếu hot set vừa cache; eviction policy quan trọng. |
| ECS/SoA quét hàng | Nếu quét toàn bộ mỗi frame, phân bố **truy cập theo ID** có thể ít quan trọng hơn thứ tự hàng/cột. |
| Hàng đợi/worker phân tán | Khóa rất nóng có thể gây mất cân bằng partition hoặc lock contention. |
| B-tree/DB index | Lookup lặp có thể tận dụng cache; truy cập khóa hiếm vẫn gây I/O khác nhau. |

**Độ lệch không mặc định làm nhanh hay chậm**. Nó có thể làm tập nóng nhỏ hơn (có lợi cho cache) nhưng cũng tạo contention, phân mảnh tải hoặc đầu ra lớn (bất lợi).

## 3. Nhiều biến thể: tỷ lệ và thứ tự cùng ảnh hưởng

“Nhiều biến thể” có ít nhất hai nghĩa cần kiểm soát khi đo:

1. **Nhiều biến thể dữ liệu/nghiệp vụ:** bản ghi thuộc loại A/B/C, cần các đường xử lý khác nhau; có thể là tag, enum, sealed hierarchy hoặc component trong ECS.
2. **Nhiều biến thể triển khai:** AoS so với SoA, switch so với polymorphic dispatch, array so với map, vòng lặp scalar so với batch.

Nếu cùng lúc thay cả dữ liệu, thuật toán, số object và số lần xử lý, ta không biết yếu tố nào tạo ra chênh lệch. Hãy thiết kế benchmark theo các trục độc lập.

### 3.1. Cùng ba loại, phân bố khác nhau

| Dataset | Tỷ lệ A/B/C | Thứ tự | Giả thuyết cần đo |
| --- | --- | --- | --- |
| ONE | 100/0/0 | Một loại | Ít đường xử lý, dễ dự đoán; không đại diện cho dữ liệu đa loại. |
| HOT95 | 95/≈2,5/≈2,5 | Xáo trộn | Nhánh chủ đạo có thể dễ dự đoán; nhánh hiếm vẫn phát sinh. |
| BALANCED_SHUFFLED | ≈33/33/34 | Xáo trộn | Chuyển loại thường xuyên; ảnh hưởng branch prediction/dispatch. |
| BALANCED_GROUPED | Cùng tập bản ghi với BALANCED_SHUFFLED | Gom thành ba block | Giữ nguyên tần suất và payload; thay **chỉ thứ tự**. |

Hai tập balanced nên chứa **cùng đa tập cặp (variant, payload)**, chỉ có thứ tự khác. Đó là phép so sánh hữu ích để cô lập phần ảnh hưởng của locality/branch order.

### 3.2. Branch predictability và switch

```java
for (int i = 0; i < count; i++) {
    switch (kind[i]) {
        case 0 -> result[i] = payload[i] * 3 + 1;
        case 1 -> result[i] = payload[i] * 5 - 2;
        case 2 -> result[i] = payload[i] * 7 + 3;
        default -> throw new IllegalArgumentException();
    }
}
```

CPU có thể dự đoán nhánh tốt hơn khi hàng được gom theo loại; nhưng JIT có thể tối ưu theo profile, chuyển nhánh thành tính toán có điều kiện hoặc dùng mã máy khác trên từng kiến trúc. Vì vậy, **không thể suy luận thời gian hay số branch misses chỉ từ tỷ lệ A/B/C**.

Nếu các nhánh tính công thức khác nhau, khi đổi tỷ lệ A/B/C ta còn thay **hỗn hợp công việc**. Muốn cô lập tính dự đoán của nhánh, hãy giữ cùng tỷ lệ/cùng payload và chỉ thay thứ tự: `BALANCED_GROUPED` so với `BALANCED_SHUFFLED`.

### 3.3. Monomorphic, bimorphic và megamorphic call sites

Trong Java, một điểm gọi method ảo có thể gặp một kiểu thực tế, hai kiểu hoặc nhiều kiểu. JIT có thể inline và tối ưu khác nhau theo profile:

- **Monomorphic:** điểm gọi chủ yếu thấy một implementation.
- **Bimorphic:** hai kiểu phổ biến, compiler có thể tạo nhánh kiểm tra kiểu và inline khi phù hợp.
- **Megamorphic:** nhiều kiểu hơn, việc chọn và inline implementation có thể khó hơn.

Những nhãn này mô tả **đặc trưng workload tại call site**, không phải cam kết thời gian. Một `switch` theo tag, một sealed hierarchy và nhiều class kế thừa có thể sinh các đường máy rất khác; benchmark phải kiểm tra thực tế trên JDK/JVM đích.

Khi đo đa hình:

- Không tạo mới object ở hot loop nếu mục tiêu là chi phí dispatch; chuẩn bị data trước.
- Dùng cùng công việc nghiệp vụ với cùng số lần gọi giữa các biến thể.
- Đo riêng allocation nếu một representation đòi hỏi cấp phát nhiều hơn.
- Tránh JIT loại bỏ/constant-fold đường không được dùng.
- Kiểm tra có bao nhiêu kiểu thực tế được thấy trong warmup và measurement.

### 3.4. Tối ưu theo variant có thể đổi bố trí dữ liệu

Trong SoA/ECS, dữ liệu có thể được chia theo archetype hoặc nhóm component, để mỗi batch xử lý một kiểu đồng nhất. Khi đó:

- Ít nhánh tag hơn trong vòng nóng.
- Các cột chỉ gồm trường cần thiết; cache locality có thể tăng.
- Nhưng việc phân nhóm, chuyển entity giữa archetype và gom output có chi phí.
- Thứ tự bản ghi có thể bị thay đổi, cần giữ entity ID/row mapping và tính đúng.

**Không báo cáo chỉ thời gian vòng xử lý sau khi đã nhóm** nếu ứng dụng thật phải trả chi phí phân nhóm mỗi lần.

## 4. Truy cập tuần tự, ngẫu nhiên và phụ thuộc chuỗi

### 4.1. Sequential scan

```java
long sum = 0;
for (int i = 0; i < values.length; i++) {
    sum += values[i];
}
```

Đây là mẫu đơn giản: địa chỉ liên tục, CPU có cơ hội prefetch, mỗi cache line được tận dụng nhiều phần tử. Với mảng primitive, JIT còn có cơ hội dùng tối ưu vòng lặp hay vectorization nếu phù hợp.

### 4.2. Random gather: các địa chỉ đọc biết trước và độc lập

```java
long sum = 0;
for (int i = 0; i < lookups.length; i++) {
    sum += values[lookups[i]];
}
```

`lookups[]` chứa chỉ số đã chuẩn bị. Mỗi địa chỉ được biết từ mảng index, nên CPU/JIT có thể có nhiều yêu cầu đọc độc lập đang chờ, tùy cách tối ưu. Kết quả chịu ảnh hưởng:

- Số cache line khác nhau được chạm.
- Working set so với các tầng cache/LLC/DRAM.
- TLB reach và page-table walks.
- Địa chỉ lặp lại (hotspot) và mức độ tách biệt giữa các lần đọc.
- Khả năng prefetch từ index stream.

Truy cập “random” không có nghĩa **mỗi lần đều cache miss**. Một trace random cố định được lặp nhiều lần có thể trở thành rất nóng trong cache.

### 4.3. Pointer chasing: địa chỉ sau phụ thuộc kết quả trước

```java
int cursor = start;
long sum = 0;
for (int i = 0; i < steps; i++) {
    sum += values[cursor];
    cursor = next[cursor];
}
```

Khác random gather: muốn biết chỉ số kế tiếp phải đọc xong `next[cursor]`. Đó là **phụ thuộc giữa các lượt lặp** (*loop-carried data dependency*), có thể hạn chế memory-level parallelism và làm latency mỗi miss nổi bật hơn.

Một `next[]` tổ chức thành chu trình hoán vị ngẫu nhiên giúp giảm khả năng compiler/CPU tự đoán địa chỉ tương lai. Tuy vậy, nếu chu trình ngắn hoặc lặp lại, nhiều nút vẫn ở cache.

**Không so thời gian gather và chase rồi kết luận khác biệt chỉ do độ ngẫu nhiên**. Chúng còn khác mức phụ thuộc và cơ hội song song hóa bộ nhớ. Đây là hai workload có mục đích đo khác nhau.

### 4.4. Sorted vs shuffled: cùng khóa nhưng thứ tự khác

Để cô lập thứ tự, lấy một trace:

```text
randomIndices = [9, 2, 9, 7, 2, 5, 9]
sortedIndices = [2, 2, 5, 7, 9, 9, 9]
```

Hai trace có cùng số lượt, cùng các khóa và tần suất, nên phép cộng trên `int` vào accumulator `long` cho cùng tổng nếu không tràn `long`. Chỉ **thứ tự đọc** khác nhau. `sortedIndices` có thể tăng locality và giúp prefetch nhưng cũng phải tính chi phí sort/group nếu thao tác xảy ra mỗi batch.

### 4.5. Cache line minh họa

Giả sử một CPU có cache line 64 byte và mỗi `int` là 4 byte, một cache line chứa **16 phần tử int liên tiếp** (bỏ qua alignment ở ranh giới). Quét tuần tự có thể dùng nhiều phần tử từ cùng line; tra ngẫu nhiên có thể tải 64 byte nhưng chỉ dùng 4 byte.

Đây là ví dụ để hiểu khái niệm, **không phải thông số đúng cho mọi CPU**. Cache associativity, prefetch, TLB, NUMA, hàng chia sẻ và layout thực tế cũng ảnh hưởng. `HashMap<Integer,Integer>` có object/reference overhead, nên tổng bytes tải mỗi lookup khác hẳn một `int[]`.

### 4.6. Kết quả đo có thể bị giới hạn bởi bandwidth hoặc latency

Hai nút thắt khác nhau:

- **Memory bandwidth-bound:** nhiều dữ liệu chảy liên tục; thêm SIMD/CPU không tự tăng tốc nếu hệ thống nhớ đã bão hòa.
- **Memory latency-bound:** mỗi lần truy cập phải đợi dữ liệu và ít phép truy cập độc lập che giấu độ trễ (đặc biệt pointer chasing).

Đây không phải hai nhãn loại trừ tuyệt đối; một workload có thể chuyển nút thắt khi thay kích thước, số thread, phân bố và placement.

## 5. Định nghĩa câu hỏi thí nghiệm và các biến kiểm soát

Một thử nghiệm tốt tách **đầu ra phải đúng**, **biến chủ động thay đổi** và **yếu tố phải giữ cố định**.

| Câu hỏi | Thay đổi chủ yếu | Giữ cố định |
| --- | --- | --- |
| Hotset ảnh hưởng cache thế nào? | Uniform vs HOT95 vs ZIPF1 | N, kiểu value, số lookup, code kernel, seed policy. |
| Sắp thứ tự lookup có lợi không? | Same keys: shuffled vs sorted | Cùng đa tập chỉ số, giá trị, tổng kết quả. |
| Array dense so với HashMap? | Representation | Cùng cặp key-value, trace và output; ghi riêng boxing/memory. |
| Pointer chasing khác gather thế nào? | Phụ thuộc địa chỉ | Tương đồng kích thước và số bước, nhưng diễn giải đây là **hai kiểu workload**. |
| Cách sắp variant ảnh hưởng branch không? | Balanced grouped vs balanced shuffled | Cùng đa tập (variant,payload), cùng phép toán. |
| Tỷ lệ variant thay đổi ra sao? | ONE/HOT95/BALANCED | Cùng N, code, cỡ payload; ghi nhận hỗn hợp phép tính cũng đổi. |
| AoS và SoA ảnh hưởng locality? | Layout | Cùng logical records, số field đọc và phép tính; tính cả conversion nếu có. |

### 5.1. Ma trận benchmark và số tổ hợp

Ví dụ:

- 2 kích thước: 16.384 và 262.144 phần tử.
- 3 phân bố: UNIFORM, HOT95, ZIPF1.
- 2 thứ tự: shuffled, sorted.
- 2 representation: `int[]`, `HashMap<Integer,Integer>`.
- 4 kiểu hỗn hợp variant: ONE, HOT95, BALANCED_GROUPED, BALANCED_SHUFFLED.

Đây không nhất thiết là một tích Descartes đầy đủ `2×3×2×2×4=96` cấu hình. Nếu câu hỏi là ảnh hưởng của phân bố lên lookup, không cần trộn thêm variant ngay. Cấu hình factorial rộng giúp phát hiện interaction nhưng tốn thời gian, tài nguyên và tạo rủi ro diễn giải sai nếu không có giả thuyết.

**Đề xuất:** bắt đầu bằng các thí nghiệm có một biến chính, kiểm tra correctness và độ ổn định, rồi mở rộng sang các interaction có lý do nghiệp vụ.

### 5.2. Cần báo cáo khối lượng thực đã thực thi

Số dòng trong input không đồng nghĩa số lượt đọc:

```text
logicalRows        = 262144
lookupOperations   = 65536
distinctLookups    = phụ thuộc phân bố/seed
hotKeys            = khoảng 1% số khóa theo HOT95
materializedOutput = có/không
threads            = 1 hoặc nhiều
```

Nếu benchmark A làm 65.536 lookup nhưng benchmark B làm 8.192, so trực tiếp thời gian một lần gọi là sai. Sử dụng cùng số thao tác, hoặc chuẩn hóa rõ ràng theo `ns/lookup` và kiểm tra overhead của phép chuẩn hóa.

## 6. Java 17 và JMH: benchmark có phân bố kiểm soát

Để đo workload JVM, **Java Microbenchmark Harness (JMH)** giúp quản lý warmup, measurement iterations, forks và cơ chế tránh tối ưu bỏ kết quả tốt hơn việc tự dùng `System.nanoTime()` quanh vài dòng code. JMH không tự đảm bảo benchmark phản ánh production: chất lượng input, cách dùng state và cách giải thích kết quả vẫn do người thiết kế chịu trách nhiệm.

Ví dụ sau đặt ba câu hỏi khác nhau trong **một fixture Java 17**:

1. `arrayRandom` vs `arraySorted`: cùng đa tập chỉ số, chỉ đổi thứ tự truy cập.
2. `arrayRandom` vs `hashMapRandom`: cùng trace và cùng cặp key-value, đổi representation.
3. `pointerChase`: đo mẫu truy cập có phụ thuộc vào phép đọc `next[]` trước đó.
4. `variantSwitch`: thay tỷ lệ và thứ tự của các tag điều khiển nhánh.

Các phép đo này **không nằm chung một bảng xếp hạng tuyệt đối**: `pointerChase` không trả về cùng tập giá trị như random gather, còn `variantSwitch` làm công việc khác lookup. Mỗi phép so sánh cần được diễn giải theo câu hỏi của nó.

### 6.1. File minh họa `SkewAccessBenchmark.java`

```java
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(2)
public class SkewAccessBenchmark {
    // Mỗi lần gọi benchmark thực hiện đúng OPS lượt xử lý.
    static final int OPS = 65_536;

    private static int[] randomPermutation(int size, long seed) {
        int[] order = new int[size];
        for (int i = 0; i < size; i++) {
            order[i] = i;
        }
        Random random = new Random(seed);
        for (int i = size - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);
            int temp = order[i];
            order[i] = order[j];
            order[j] = temp;
        }
        return order;
    }

    @State(Scope.Thread)
    public static class LookupState {
        @Param({"16384", "262144"})
        public int size;

        @Param({"UNIFORM", "HOT95", "ZIPF1"})
        public String distribution;

        int[] values;
        int[] randomIndices;
        int[] sortedIndices;
        Map<Integer, Integer> boxedMap;

        @Setup(Level.Trial)
        public void setup() {
            // Phân tán rank phổ biến đến khóa vật lý ngẫu nhiên.
            int[] rankToKey = randomPermutation(size, 0xC0FFEE);

            values = new int[size];
            boxedMap = new HashMap<>(
                Math.max(16, (int) (size / 0.75) + 1));
            for (int key = 0; key < size; key++) {
                values[key] = (key * 31) ^ (key >>> 3);
                boxedMap.put(key, values[key]);
            }

            double[] cumulative = null;
            double totalWeight = 0.0;
            if ("ZIPF1".equals(distribution)) {
                cumulative = new double[size];
                for (int rank = 0; rank < size; rank++) {
                    totalWeight += 1.0 / (rank + 1);
                    cumulative[rank] = totalWeight;
                }
            }

            Random random = new Random(0x5EED_2026L);
            int hotCount = Math.max(1, size / 100);
            randomIndices = new int[OPS];
            for (int op = 0; op < OPS; op++) {
                int rank;
                switch (distribution) {
                    case "UNIFORM" -> rank = random.nextInt(size);
                    case "HOT95" -> rank =
                        random.nextDouble() < 0.95
                            ? random.nextInt(hotCount)
                            : random.nextInt(size);
                    case "ZIPF1" -> {
                        double target = random.nextDouble() * totalWeight;
                        int location =
                            Arrays.binarySearch(cumulative, target);
                        rank = location >= 0
                            ? location : -location - 1;
                    }
                    default -> throw new IllegalArgumentException(
                        "Phân bố không hỗ trợ: " + distribution);
                }
                randomIndices[op] = rankToKey[rank];
            }

            sortedIndices = randomIndices.clone();
            Arrays.sort(sortedIndices);

            // Sanity check tổng; kiểm tra đa tập key riêng ở mục 8.
            long fromRandom = 0L;
            long fromSorted = 0L;
            for (int i = 0; i < OPS; i++) {
                fromRandom += values[randomIndices[i]];
                fromSorted += values[sortedIndices[i]];
            }
            if (fromRandom != fromSorted) {
                throw new AssertionError("Mất khóa khi reorder");
            }
        }
    }

    @State(Scope.Thread)
    public static class ChainState {
        @Param({"16384", "262144"})
        public int size;

        int[] values;
        int[] next;
        int start;

        @Setup(Level.Trial)
        public void setup() {
            int[] order = randomPermutation(size, 0xABCDEF);
            values = new int[size];
            next = new int[size];
            for (int i = 0; i < size; i++) {
                values[i] = (i * 31) ^ (i >>> 3);
                // Một chu trình qua tất cả các chỉ số theo thứ tự xáo.
                next[order[i]] = order[(i + 1) % size];
            }
            start = order[0];
        }
    }

    @State(Scope.Thread)
    public static class VariantState {
        @Param({
            "ONE", "HOT95",
            "BALANCED_GROUPED", "BALANCED_SHUFFLED"
        })
        public String mix;

        int[] kind;
        int[] payload;

        @Setup(Level.Trial)
        public void setup() {
            kind = new int[OPS];
            payload = new int[OPS];
            for (int i = 0; i < OPS; i++) {
                payload[i] = 1 + (i % 101);
                switch (mix) {
                    case "ONE" -> kind[i] = 0;
                    case "HOT95" -> kind[i] =
                        i < OPS * 95 / 100 ? 0 : 1 + (i % 2);
                    case "BALANCED_GROUPED",
                         "BALANCED_SHUFFLED" ->
                        kind[i] = (int) (3L * i / OPS);
                    default -> throw new IllegalArgumentException(mix);
                }
            }

            if ("HOT95".equals(mix) ||
                "BALANCED_SHUFFLED".equals(mix)) {
                Random random = new Random(0xBADC0DEL);
                for (int i = OPS - 1; i > 0; i--) {
                    int j = random.nextInt(i + 1);
                    // Xáo cùng một phép hoán vị cho tag và payload.
                    int k = kind[i];
                    kind[i] = kind[j];
                    kind[j] = k;
                    int x = payload[i];
                    payload[i] = payload[j];
                    payload[j] = x;
                }
            }
        }
    }

    @Benchmark
    @OperationsPerInvocation(OPS)
    public long arrayRandom(LookupState state) {
        long sum = 0L;
        for (int i = 0; i < OPS; i++) {
            sum += state.values[state.randomIndices[i]];
        }
        return sum;
    }

    @Benchmark
    @OperationsPerInvocation(OPS)
    public long arraySorted(LookupState state) {
        long sum = 0L;
        for (int i = 0; i < OPS; i++) {
            sum += state.values[state.sortedIndices[i]];
        }
        return sum;
    }

    @Benchmark
    @OperationsPerInvocation(OPS)
    public long hashMapRandom(LookupState state) {
        long sum = 0L;
        for (int i = 0; i < OPS; i++) {
            int key = state.randomIndices[i];
            sum += state.boxedMap.get(key);
        }
        return sum;
    }

    @Benchmark
    @OperationsPerInvocation(OPS)
    public long pointerChase(ChainState state) {
        long sum = 0L;
        int cursor = state.start;
        for (int i = 0; i < OPS; i++) {
            sum += state.values[cursor];
            cursor = state.next[cursor];
        }
        return sum;
    }

    @Benchmark
    @OperationsPerInvocation(OPS)
    public long variantSwitch(VariantState state) {
        long sum = 0L;
        for (int i = 0; i < OPS; i++) {
            int value = state.payload[i];
            switch (state.kind[i]) {
                case 0 -> sum += (long) value * 3 + 1;
                case 1 -> sum += (long) value * 5 - 2;
                case 2 -> sum += (long) value * 7 + 3;
                default -> throw new IllegalStateException(
                    "Tag ngoài miền");
            }
        }
        return sum;
    }
}
```

### 6.2. Tại sao không gọi `Random.nextInt()` trong method đo?

Các `LookupState`, `ChainState` và `VariantState` tạo trace bằng seed cố định trong `@Setup(Level.Trial)`. Hot loop chỉ đo lookup/đọc/tính chứ không tính chi phí tạo số ngẫu nhiên.

Đây là cách phù hợp nếu workload thực nhận **một tập khóa đã được tạo ở bên ngoài** và ta muốn cô lập chi phí xử lý khóa. Nếu ứng dụng thực phải sinh/chọn khóa trong đường nóng, hãy thiết kế benchmark **riêng** gồm chi phí sinh; không lấy kết quả cô lập để thay cho end-to-end.

Trong `@Setup`, `ZIPF1` dùng CDF cộng dồn và `Arrays.binarySearch` để lấy mẫu. Cả chi phí xây CDF lẫn lấy mẫu nằm **ngoài thời gian benchmark**. Nó cho phép tập trung vào phép truy cập, nhưng không đo thuật toán sinh Zipf.

### 6.3. Vì sao xáo `rankToKey`?

Nếu Zipf rank 0 luôn tương ứng địa chỉ mảng 0, các khóa nóng mặc định được đặt gần nhau. `rankToKey` tạo permutation ngẫu nhiên để **phân bố tần suất truy cập** không bị buộc vào **địa chỉ vật lý**. Nhờ đó, khi so `UNIFORM`/`HOT95`/`ZIPF1`, ta biết đặc tính vị trí đã được cố định theo một quy tắc xáo chung.

Đây vẫn chỉ là một mô hình: thực tế có thể có ID liên tiếp theo khách hàng, cùng cache line, cùng NUMA node hoặc cùng shard. Một bộ benchmark đầy đủ nên đo **cả placement ngẫu nhiên và placement được nhóm theo độ nóng**.

### 6.4. Vì sao `arrayRandom` và `arraySorted` có cùng kết quả?

`sortedIndices` là bản clone rồi sort của `randomIndices`. Số lần xuất hiện của mỗi chỉ số không thay đổi. Tất cả phần tử `values[]` cũng giữ nguyên; mỗi method cộng `OPS` giá trị `int` vào `long`. `@Setup` kiểm tra hai tổng bằng nhau.

Nhờ đó, chênh lệch giữa hai method phản ánh **thứ tự đọc trong kernel** (cộng với khả năng tối ưu khác nhau của compiler). Nhưng **chi phí sort không nằm trong kernel**. Nếu hệ thống cần sắp từng batch, phải thêm phép đo bao gồm sort để biết lợi ích ròng.

### 6.5. Vì sao `HashMap` là một phép so sánh có giới hạn?

`hashMapRandom` và `arrayRandom` dùng cùng khóa và cùng giá trị. Tuy nhiên:

- Mảng `int[]` chứa dữ liệu primitive dày đặc.
- `HashMap<Integer,Integer>` cần bucket/node/table và khóa/giá trị boxed.
- Trong vòng `map.get(key)`, thao tác autoboxing khóa có thể tạo allocation nếu JIT không khử được; việc lookup và unboxing cũng tốn công.
- Array chỉ dùng được nếu key có thể ánh xạ chính xác sang chỉ số trong miền hợp lệ; `HashMap` xử lý khóa thưa/tùy ý linh hoạt hơn.

Do đó, phép so này đo **chi phí representation + lookup trong bài toán khóa dày đặc**, **không** chỉ đo một khái niệm “cache locality” thuần túy. Nếu muốn so các hash table khác nhau, thêm một primitive-key map chuyên dụng và đo cả memory footprint, allocations và chi phí rebuild/update.

### 6.6. Vì sao pointer chasing là thí nghiệm khác?

`ChainState` tạo một vòng liên kết qua mọi chỉ số theo thứ tự xáo; `next[cursor]` xác định bước tiếp theo. Với `size = 16.384` và `OPS = 65.536`, một invocation có thể đi qua chu trình nhiều vòng; với `size = 262.144`, nó chỉ thăm một phần chu trình trong một invocation. Vì vậy, phải ghi rõ **số node thực sự chạm** và mức tái sử dụng khi diễn giải cache behavior.

Không lấy `pointerChase / arrayRandom` làm một “hệ số latency của DRAM” tuyệt đối: hai method còn khác số mảng đọc, mức phụ thuộc dữ liệu, khả năng compiler tối ưu và working set hiệu dụng. Đó là một **thí nghiệm phản ánh memory-level parallelism**, không phải đồng hồ đo latency phần cứng chuyên biệt.

### 6.7. Giải thích `@OperationsPerInvocation`

Mỗi method xử lý `OPS=65.536` phần tử trong một lần gọi. Annotation `@OperationsPerInvocation(OPS)` cho JMH biết số **thao tác logic** trong một invocation, giúp báo cáo chỉ số per-operation khi phù hợp. Phải áp dụng cùng quy ước cho mọi method trước khi so `ns/op`.

Nếu loại bỏ annotation, `ns/op` thường được hiểu là **nanosecond mỗi lần gọi phương thức benchmark**, không phải mỗi lookup riêng. Không được nhầm một batch 65.536 lookup với một lookup. Với mode average time, JMH chủ yếu đo trung bình; nó không tự đo p99 của request sản xuất.

### 6.8. Các giới hạn cố ý của fixture

- `LookupState` chỉ dùng `int` key/value, không biểu diễn `NULL`, dữ liệu thiếu hoặc chi phí parse.
- Dữ liệu không bị ghi đồng thời trong hot loop.
- `Map` được xây trước, không tính chi phí thêm/xóa key, resize hoặc duy trì index.
- Trace được dùng lặp lại trong warmup/measurement, vì vậy nhiều cache line có thể trở thành **nóng** dù trace được sinh “ngẫu nhiên”.
- `VariantState` chỉ dùng `switch` theo tag; nó không đo polymorphic virtual dispatch. Muốn đo đa hình cần benchmark riêng với các implementation thực tế.
- `variantSwitch` trả tổng, không ghi output array; nếu sản phẩm cần ghi kết quả từng hàng, chi phí ghi và footprint output phải được thêm vào benchmark.
- Các state dùng `Scope.Thread`; kết quả mặc định không mô tả lock contention hay shared hot keys giữa nhiều thread.

Mục tiêu của fixture là **một phép đo có kiểm soát và giải thích được**, không phải giả lập toàn bộ một hệ thống telemetry.

## 7. Cách biên dịch/chạy JMH đúng trên Java 17

JMH là thư viện bên ngoài Java SE. Để build, cần cấu hình dependency **JMH core** và **annotation processor JMH generator** trong Maven/Gradle; nên bắt đầu bằng archetype hoặc dự án mẫu JMH phù hợp JDK đang dùng, rồi thêm lớp benchmark trên. Không dùng `javac SkewAccessBenchmark.java` một mình khi chưa có classpath/annotation processor.

Một command minh họa cho **executable JMH jar đã được build thành công**:

```bash
java -jar target/benchmarks.jar SkewAccessBenchmark \
  -wi 5 -i 8 -f 2 -t 1 \
  -rf json -rff results.json
```

Trên Windows PowerShell, viết trên **một dòng** hoặc dùng dấu nối dòng của PowerShell thay cho `\` của shell Unix:

```powershell
java -jar target/benchmarks.jar SkewAccessBenchmark -wi 5 -i 8 -f 2 -t 1 -rf json -rff results.json
```

Giải thích:

- `-wi 5`: năm warmup iteration; `-i 8`: tám measurement iteration.
- `-f 2`: chạy hai JVM fork riêng giúp thấy phần nào khác biệt giữa các lần khởi động.
- `-t 1`: đo một benchmark thread, tránh trộn concurrency vào câu hỏi single-thread.
- `-rf json -rff results.json`: lưu cấu trúc kết quả để phân tích, không chỉ copy số từ terminal.

Các annotation ở class đã cấu hình warmup, measurement và forks; CLI có thể ghi đè các giá trị khi chạy. **Không** so kết quả từ hai cấu hình JMH khác nhau mà không ghi lại điều đó.

### 7.1. Giới hạn kích thước và memory footprint

Ví dụ `size=262144` có `int[] values` khoảng 1 MiB payload (chưa tính object header), thêm trace `randomIndices`/`sortedIndices` và `HashMap` boxed. Một map có thể chiếm nhiều hơn mảng primitive đáng kể; độ lớn thực tế phụ thuộc JDK, object layout, compressed references, alignment và load factor.

Khi mở rộng lên hàng triệu khóa, cần cân nhắc heap, GC và thời gian `@Setup`. Nếu bạn vô tình đo hệ thống đang swap hoặc bị giới hạn RAM máy, kết quả phản ánh **áp lực tài nguyên tổng thể**, không còn là so sánh lookup thuần.

### 7.2. Khi nào đo nhiều thread?

Sau baseline một thread, có thể chạy một ma trận throughput đa luồng **riêng**:

- `-t 1`, `-t 2`, `-t 4`, `-t 8` (tùy số core thật).
- `Scope.Thread` có state riêng mỗi thread: đo tổng throughput khi mỗi thread sở hữu dữ liệu riêng.
- `Scope.Benchmark` hoặc một cấu trúc shared state có đồng bộ rõ: đo cạnh tranh trên dữ liệu chung nếu đó là production scenario.
- Ghi CPU utilization, GC, memory bandwidth, NUMA placement và mức độ tái sử dụng hot keys.

Hai kiểu state trên trả lời **hai bài toán khác nhau**. Không kết luận hotspot shared cache sẽ nhanh hơn từ benchmark mà mỗi thread có một bản sao map riêng.

## 8. Xác minh dữ liệu sinh trước khi tin kết quả

Benchmark có seed cố định vẫn có thể **sinh sai phân bố** nếu thuật toán bị lỗi. Một cách kiểm tra độc lập là đếm số lần xuất hiện của mỗi key trong trace.

### 8.1. Hàm Java 17 đo tỷ trọng các khóa phổ biến

```java
import java.util.Arrays;

public final class DistributionDiagnostics {
    // indices chứa các key từ 0 đến keySpace-1.
    public static double topOnePercentShare(
            int[] indices, int keySpace) {
        if (indices.length == 0 || keySpace <= 0) {
            throw new IllegalArgumentException("Input rỗng/sai miền");
        }
        int[] frequency = new int[keySpace];
        for (int key : indices) {
            if (key < 0 || key >= keySpace) {
                throw new IllegalArgumentException("Key ngoài miền");
            }
            frequency[key]++;
        }
        Arrays.sort(frequency);
        int topCount = Math.max(
            1, (int) (((long) keySpace + 99L) / 100L));
        long topAccesses = 0;
        for (int i = keySpace - topCount; i < keySpace; i++) {
            topAccesses += frequency[i];
        }
        return (double) topAccesses / indices.length;
    }

    public static int uniqueKeys(int[] indices, int keySpace) {
        boolean[] seen = new boolean[keySpace];
        int unique = 0;
        for (int key : indices) {
            if (key < 0 || key >= keySpace) {
                throw new IllegalArgumentException("Key ngoài miền");
            }
            if (!seen[key]) {
                seen[key] = true;
                unique++;
            }
        }
        return unique;
    }
}
```

Nếu dùng fixture ở mục 6, hàm này nhận `randomIndices` và `size`. Giá trị `topOnePercentShare` đo **top 1% khóa có tần suất cao nhất trong mẫu**, không phải nhất thiết là đúng 1% khóa được chọn “nóng” lúc sinh. Với số lượt lấy mẫu hữu hạn, các khóa nóng có thể có tần suất khác nhau; đó là điều cần ghi nhận.

Ví dụ, với uniform và `OPS` chỉ 65.536:

- Nhiều khóa có thể **không được chạm lần nào**, nhất là khi `size` lớn hơn số lượt.
- Tỷ trọng top 1% quan sát được có thể lớn hơn 1% do lấy mẫu hữu hạn.
- Nếu đổi `OPS` thì mức bao phủ khóa và phân bố quan sát cũng đổi.

Không cần cố điều chỉnh kết quả về kỳ vọng lý thuyết; hãy **báo cáo cả phân bố mô hình và phân bố mẫu thực tế**.

### 8.2. Chứng minh hai trace chỉ khác thứ tự

Hai trace `randomIndices` và `sortedIndices` không chỉ cần cùng length, mà còn phải có cùng **số lần xuất hiện của từng key**. Cách kiểm tra:

```java
int[] a = randomIndices.clone();
int[] b = sortedIndices.clone();
Arrays.sort(a);
Arrays.sort(b);
if (!Arrays.equals(a, b)) {
    throw new AssertionError("Hai trace khác đa tập key");
}
```

Đây là kiểm tra mạnh hơn so tổng `values[]`, vì hai trace khác nhau đôi khi vẫn có cùng tổng do bù trừ. Nếu benchmark chỉ đo một phép tổng, đồng nhất đa tập khóa đảm bảo hai kernel thực sự làm cùng công việc logic.

### 8.3. Chứng minh hai tập balanced chỉ khác thứ tự

Với `BALANCED_GROUPED` và `BALANCED_SHUFFLED`, phải giữ nguyên các cặp `(kind, payload)`. Có thể:

1. Xây một mảng immutable record `VariantInput(kind, payload)` làm oracle.
2. Clone rồi shuffle danh sách record bằng seed cố định.
3. Ánh xạ về các cột `int[] kind` và `int[] payload` theo cùng permutation.
4. Sắp hai danh sách theo `(kind, payload)` để xác minh chúng có cùng đa tập.

Không shuffle `kind[]` một cách độc lập với `payload[]` nếu mỗi cặp là một bản ghi nghiệp vụ. Đây là cùng invariant SoA: **thay vị trí phải áp một permutation chung cho tất cả cột của hàng**.

### 8.4. Pointer chain phải tạo đúng một chu trình

Để kiểm tra builder của `next[]`:

- Mỗi chỉ số `0..size-1` xuất hiện đúng một lần trong permutation.
- Mỗi `next[index]` thuộc miền hợp lệ.
- Bắt đầu từ `start`, sau đúng `size` bước phải quay về `start`.
- Không được lặp bất kỳ chỉ số nào trước khi đi đủ `size` bước.

Nếu vô tình tạo nhiều chu trình ngắn, `pointerChase` có thể chỉ duyệt vài trăm phần tử, khiến toàn bộ working set nằm trong cache dù `size` hàng triệu. Điều đó làm phép đo mất ý nghĩa.

## 9. Đọc kết quả: tránh trung bình che giấu workload xấu

### 9.1. Không gộp uniform và hotspot thành một “điểm số chung”

Giả sử biểu đồ sau là **kết quả giả định để minh họa cách đặt câu hỏi**, không phải dữ liệu benchmark đã chạy:

| Workload | Mảng dày đặc (ns/lookup, giả định) | HashMap (ns/lookup, giả định) | Câu hỏi |
| --- | ---: | ---: | --- |
| UNIFORM, size nhỏ | 3 | 7 | Lợi thế do layout hay cache? |
| UNIFORM, size lớn | 17 | 33 | Memory footprint và TLB ảnh hưởng ra sao? |
| HOT95, size lớn | 5 | 11 | Hotset có ở cache? |
| ZIPF1, size lớn | 9 | 19 | Bao nhiêu lượt đến top keys? |

Không lấy trung bình cộng bốn hàng rồi nói một cấu trúc **“nhanh hơn X% trên production”**. Production có tỷ trọng workload riêng. Nếu có tỷ lệ `w_i` đáng tin cậy và các workload được đo tương đương, có thể ước lượng **thời gian trung bình có trọng số**:

\[
\overline{t}=\sum_i w_i\,\overline{t_i},
\qquad \sum_i w_i=1.
\]

Khi request có nhiều phép lookup, chờ I/O, cache contention hoặc tail rất dài, một trung bình có trọng số như vậy cũng chỉ là xấp xỉ. Với latency cấp request, cần đo end-to-end trên hỗn hợp thật thay vì cộng trực tiếp các phần trăm “tăng tốc”.

### 9.2. Throughput, mean latency, tail latency và allocation

| Chỉ số | Trả lời câu hỏi | Giới hạn |
| --- | --- | --- |
| `ns/lookup` hoặc `ns/element` | Một thao tác logic tốn bao nhiêu thời gian trung bình? | Phải chuẩn hóa theo đúng số thao tác. |
| `ops/s` | Hệ thống hoàn thành bao nhiêu thao tác/giây? | Cần rõ “op” là request, batch hay một key. |
| `p50/p95/p99 latency` | Độ trễ ở các phân vị quan trọng với người dùng? | Cần mẫu request thật; microbenchmark trung bình không thay thế. |
| `allocations/op` | Mỗi thao tác cấp phát bao nhiêu byte/object? | Escape analysis, boxing và GC có thể thay đổi theo JIT. |
| `GC pause/GC CPU` | Thu gom rác ảnh hưởng tới throughput/latency ra sao? | Phải xem cả heap pressure và môi trường chạy. |
| `cache/TLB misses` | Có dấu hiệu truy cập bộ nhớ kém locality? | Hardware counters phụ thuộc CPU, tool, quyền truy cập. |
| `branch misses` | Nhánh có khó dự đoán trên dữ liệu hỗn hợp? | Không tự suy ra từ số lần switch hay số biến thể. |
| `bytes shuffled/temporary I/O` | Với workload phân tán/DB, dữ liệu bị di chuyển bao nhiêu? | Không thể đo bằng JMH process đơn lẻ. |

Phân vị **không cộng được** như giá trị trung bình. Nếu p99 của A là 10 ms và p99 của B là 20 ms, p99 của pipeline A→B không mặc định là 30 ms. Phải đo phân bố của tổng và tương quan giữa các giai đoạn.

### 9.3. Với dữ liệu lệch, hãy đo hai lớp kết quả

Một hệ thống có thể có throughput tổng tốt vì hot keys được cache, nhưng request cho cold keys vẫn chậm. Nên phân tách:

- **Hot-key requests:** tỷ lệ, hit rate, latency, contention.
- **Cold-key requests:** latency, cache miss, truy cập storage/remote.
- **Mixed traffic:** p50/p95/p99 và tổng throughput.

Nếu có nhiều biến thể nghiệp vụ, phân tích thêm theo variant A/B/C và theo khu vực dữ liệu. Có thể xuất hiện **Simpson's paradox**: trung bình tổng cải thiện do tỷ trọng yêu cầu dễ tăng, trong khi mọi nhóm khó đều bị chậm hơn. Báo cáo theo nhóm giúp tránh kết luận sai.

### 9.4. Sai số và độ ổn định

JMH thường trả giá trị trung bình và số đo dao động qua các iteration/fork. Đừng chỉ chụp **điểm tốt nhất** rồi bỏ phần còn lại.

Nên ghi:

1. Giá trị trung tâm phù hợp với metric.
2. Mức dao động/ước lượng bất định do JMH báo.
3. Kết quả từng fork khi cần phát hiện vấn đề startup/JIT.
4. Kích thước hiệu ứng có ý nghĩa với workload thật.
5. Liệu chênh lệch có lớn hơn biến thiên giữa các lần đo hay không.

Một khác biệt rất nhỏ trên benchmark vài nanosecond có thể không có ý nghĩa triển khai nếu end-to-end bị chi phối bởi mạng, serialization hoặc DB. Ngược lại, tăng 5% CPU ở một hot path chạy hàng tỷ lần/ngày có thể đáng kể — vẫn cần chứng minh tính đúng và chi phí bảo trì.

## 10. JVM, cache và profiler: chẩn đoán nguyên nhân

### 10.1. Warmup và JIT profile

Java/JVM có interpreter, tiered compilation, JIT inlining và các tối ưu phụ thuộc profile. Những mẫu benchmark khác nhau có thể khiến JIT tạo mã khác:

- `ONE` có một nhánh được thấy thường xuyên.
- `BALANCED_SHUFFLED` có nhiều nhánh trong cùng call site.
- Lookup lặp có thể trở thành hot path.
- `HashMap.get` và boxing có thể được inline hoặc tối ưu theo những cách khác nhau.

Warmup phải đủ để phương thức đo ở trạng thái phù hợp với ứng dụng chạy lâu. Không mặc định một số iteration nhất định luôn đủ cho mọi JVM. Nếu mục tiêu là startup/short-lived job, thiết kế **phép đo startup riêng**, không dùng steady-state làm đại diện.

### 10.2. Dead-code elimination và constant folding

Benchmark thiếu sink cho kết quả có nguy cơ bị compiler loại bỏ công việc. Vì vậy, các method JMH trả về `long sum` để harness quan sát. Tuy nhiên, **return sum cũng không bảo đảm compiler không tối ưu mọi thứ quá mức** khi input bị hard-code hoặc vòng lặp không phụ thuộc runtime state.

Trong ví dụ:

- Dữ liệu được tạo bởi state của JMH.
- Trace được đọc trong method benchmark.
- Phép tổng phụ thuộc nội dung mảng/map.

Nếu thay bằng `for (...) sum += 1`, JIT có thể đơn giản hóa thành phép nhân; khi đó benchmark không còn đo đọc dữ liệu.

### 10.3. Cache được làm nóng bởi chính benchmark

Nếu `randomIndices[]` luôn chứa cùng 65.536 phần tử và được dùng hàng triệu lần, cả index stream và một phần `values[]` có thể nằm trong cache. Mức “ngẫu nhiên” của thứ tự không đồng nghĩa mức **coldness**.

Muốn đo tình huống cold hơn, có thể chuẩn bị nhiều trace/bộ dữ liệu với tổng working set lớn hơn LLC và luân phiên có kiểm soát, hoặc đo trên workload ứng dụng thật. Nhưng đừng cố “clear cache” bằng một vòng quét mảng lớn ngay trong method rồi so hai variant mà không tính chi phí quét ấy. Nó tạo workload khác và có thể nhiễu bandwidth.

### 10.4. Công cụ hỗ trợ

| Công cụ/hướng đo | Hữu ích để xem | Cẩn trọng |
| --- | --- | --- |
| JMH profiler `gc` | Allocation rate, GC-related metrics trong benchmark | Cần diễn giải theo JMH/JDK version và workload. |
| Java Flight Recorder (JFR) | CPU samples, allocations, GC, thread states ở ứng dụng JVM | Sampling có chi phí và độ phân giải; không phải đồng hồ chính xác mỗi lookup. |
| async-profiler | CPU/allocation/lock profiles tùy cấu hình và nền tảng | Sampling phụ thuộc quyền hệ thống và loại event. |
| Linux `perf stat` / `perf record` | Cache, TLB, branch, instructions/cycles khi phần cứng hỗ trợ | PMU event names và quyền perf khác nhau giữa máy/OS. |
| JMH `perfasm` / JIT disassembly | Quan sát instruction mix, inlining và mã hot loop | Cần cấu hình disassembler/perf thích hợp; không portable. |
| OS/hardware metrics | CPU frequency, context switches, page faults, NUMA | Thiếu kiểm soát tải nền dễ dẫn tới kết luận sai. |

Nếu thấy `arraySorted` nhanh hơn, đặt giả thuyết **ít cache/TLB miss hơn** rồi dùng profiler/counters phù hợp để kiểm chứng. Không suy “ít cache miss” chỉ từ thời gian ngắn hơn; JIT, branch và số chỉ thị cũng có thể khác.

### 10.5. Allocation và garbage collection

Với `HashMap<Integer,Integer>`, cả map nodes và boxing có thể gây cấp phát. Trong ví dụ, build map nằm ngoài method đo; boxing trong `map.get(intKey)` có thể được JIT khử hoặc không, tùy phiên bản và đường mã.

Để phân biệt:

1. Đo lookup-only đã prebuild map.
2. Đo **build + lookup** trong benchmark khác nếu index phải dựng cho từng batch.
3. Đo cấp phát/op và GC bằng profiler.
4. Thử một primitive-key map khi có lý do, giữ input/correctness tương đương.

Không nên tuyên bố **“HashMap tạo một Integer mỗi lần lookup”** hoặc **“JIT luôn khử boxing”** như định luật; cả hai đều phụ thuộc môi trường và code thực.

### 10.6. False sharing và NUMA khi tăng số thread

Khi nhiều thread ghi counter hoặc các vị trí gần nhau, cache line có thể bị chuyền qua lại giữa core dù hai biến logic khác nhau (*false sharing*). Với dữ liệu lớn trên máy nhiều NUMA node, vị trí cấp phát bộ nhớ và thread affinity ảnh hưởng latency.

Các yếu tố này không phải nguyên nhân chính của mọi phép truy cập ngẫu nhiên một thread. Chỉ thêm chúng vào thí nghiệm khi ứng dụng có concurrency/NUMA tương ứng, rồi đo có kiểm soát.

## 11. Quy trình thực nghiệm có thể tái lập

Một quy trình theo thứ tự:

```mermaid
flowchart TD
    A["Định nghĩa hợp đồng đầu ra và workload"] --> B["Chọn trục: size, skew, variants, access pattern"]
    B --> C["Tạo trace bằng seed cố định"]
    C --> D["Validate histogram, unique keys và multiset"]
    D --> E["Kiểm thử tính đúng từng implementation"]
    E --> F["JMH warmup, forks, measurements"]
    F --> G["Lưu JSON + JVM/CPU/settings"]
    G --> H["So nhóm và quan sát variance"]
    H --> I{"Kết quả đủ rõ?"}
    I -->|"Chưa"| J["Đặt giả thuyết, thay một biến, đo lại"]
    J --> F
    I -->|"Có"| K["Profile + kiểm thử end-to-end"]
```

### 11.1. Khóa những yếu tố gây nhiễu

Khi có thể, giữ cố định:

- Phiên bản JDK/JVM, flags, GC, heap min/max và JIT settings.
- CPU model, core/thread count, power mode, tình trạng throttling.
- Hệ điều hành, tải nền, môi trường container và giới hạn CPU/RAM.
- Dung lượng dữ liệu, loại key/value, trace seed, phiên bản generator.
- Số thread, JMH warmup/measurement/forks và ngưỡng timeout.
- Quy tắc chuẩn hóa metric, có hay không chi phí setup/sort/build.

Ghi lại git revision hoặc hash của mã benchmark **nếu đang làm trên một repository được phép**, cùng tên dataset và ngày đo. Trong bài này, worker chỉ ghi file Markdown kiến thức được giao; không tạo thêm tệp benchmark hoặc báo cáo ở vị trí khác.

### 11.2. Kiểm thử tính đúng trước benchmark

Với một mẫu nhỏ gồm khóa trùng, khóa hiếm và loại A/B/C:

- `arrayRandom` và `hashMapRandom` phải trả cùng tổng trên cùng trace, nếu map chứa đúng mọi key-value.
- `arrayRandom` và `arraySorted` phải có cùng đa tập khóa và cùng tổng.
- `BALANCED_GROUPED` và `BALANCED_SHUFFLED` phải có cùng đa tập cặp `(kind,payload)` và cùng kết quả tổng.
- `pointerChase` phải đi theo một chu trình hợp lệ; nếu cần so với oracle, tạo một bản duyệt tham chiếu trong test thay vì tái sử dụng đúng loop benchmark.
- Nếu chuyển AoS sang SoA, mọi cột của một row phải vẫn cùng ID; validity/missing phải di chuyển theo cùng permutation.

Một phép đo nhanh nhưng mất hoặc đổi bản ghi là **lỗi tính đúng**, không phải tối ưu hiệu năng.

### 11.3. Chạy benchmark đa phiên bản theo vòng có kế hoạch

Nếu so nhiều implementation A/B/C, **đừng chỉ đo A trong một buổi và B ở một buổi khác** rồi quy toàn bộ khác biệt cho code. Các phiên chạy có thể khác nhiệt độ CPU, tải nền và cấu hình.

Có thể lặp một thứ tự cân bằng như A–B–C, C–B–A qua các fork hoặc chạy lại ở nhiều thời điểm, với dữ liệu và cấu hình được ghi. JMH vốn fork JVM, nhưng người thiết kế vẫn phải lưu kết quả để xem variance và tránh chọn ngẫu nhiên một run thuận lợi.

### 11.4. Không “chọn benchmark đẹp nhất” trong nhiều cấu hình

Khi thử hàng chục cấu hình, luôn có khả năng vài kết quả nhìn rất tốt chỉ do nhiễu thống kê. Cần xác định **giả thuyết chính trước**, đánh giá kích thước hiệu ứng, phân tích bất định và xác nhận lại trên workload chưa dùng để tinh chỉnh.

Đặc biệt khi tạo các tối ưu đặc biệt cho HOT95, phải đo **UNIFORM, ZIPF1, cold key và pattern thay đổi theo thời gian** để tránh hồi quy ở trường hợp khác.

## 12. Lỗi thường gặp và cách tránh

| Sai lầm | Vì sao dẫn tới kết luận sai | Cách sửa |
| --- | --- | --- |
| Chỉ benchmark dữ liệu uniform rồi áp cho production lệch | Hotset, skew và contention có thể rất khác | Thêm hotspot/Zipf và phân bố đo được từ production. |
| “Random” nhưng dùng một danh sách 32 key lặp mãi | Tất cả dữ liệu có thể ở cache | Báo cáo distinct keys/working set và độ tái sử dụng. |
| Zipf rank trùng trực tiếp với địa chỉ đầu mảng | Trộn độ lệch tần suất với locality placement | Xáo rank-to-key hoặc đo hai placement riêng. |
| Gọi random generator trong một method mà không có ở method kia | Benchmark đo cả chi phí sinh dữ liệu | Precompute trace hoặc tách thí nghiệm. |
| So sorted vs shuffled với hai bộ key khác nhau | Kết quả do cả thứ tự và phân bố khác nhau | Cùng đa tập key, chỉ hoán vị. |
| Shuffle một cột SoA mà quên cột liên quan | Dữ liệu sai identity/semantics | Áp chung permutation cho mọi cột và validity. |
| So map và array rồi gọi chênh lệch là “chỉ do cache” | Map còn có hash/boxing/indirection | Nêu rõ representation, profile memory/allocation. |
| Benchmark một variant nhưng production đa hình | JIT/branch profile khác | Đo nhiều tỷ lệ variant và nhiều thứ tự. |
| So balanced grouped với balanced shuffled nhưng đổi payload | Không cô lập được thứ tự | Giữ nguyên cặp (variant,payload). |
| So gather và pointer chase như cùng một tác vụ | Mức phụ thuộc và số mảng đọc khác nhau | Diễn giải là hai access patterns riêng. |
| Không kiểm tra histogram | Generator có thể không tạo phân bố mong muốn | Đếm top-key share, unique keys, quantiles. |
| Chỉ đo hot loop sau khi sort/build index | Bỏ chi phí chuẩn bị mà production phải trả | Thêm benchmark end-to-end hoặc tính amortization. |
| Không warmup JVM hoặc chỉ đo lần đầu | Đo startup/JIT thay vì steady state | Warmup JMH; đo startup riêng khi cần. |
| Không consume/return kết quả | JIT có thể loại bỏ công việc | Return sum/Blackhole và validate correctness. |
| Nhầm `ns/invocation` thành `ns/lookup` | Báo cáo sai hàng nghìn lần | Chuẩn hóa theo đúng số thao tác logic. |
| Gộp mọi phân bố thành một average không có trọng số | Che giấu cold tail hoặc variant chậm | Báo cáo per-scenario, weighted mix khi có căn cứ. |
| Kết luận p99 từ average time của JMH | Không có phân bố latency request | Đo end-to-end latency dưới tải thực. |
| Chọn run nhanh nhất và bỏ biến thiên | Dễ bị nhiễu CPU/OS/GC | Nhiều fork, iteration và lưu raw results. |
| Ép SIMD/JIT mà không kiểm chứng output | Có thể tăng tốc tính sai hoặc sai layout | Correctness oracle trước, profiler sau. |

## 13. Checklist đánh giá trước khi chấp nhận tối ưu

```text
Mục tiêu: CPU, throughput, ns/lookup hay p95/p99 request?
Kết quả đúng và semantics đầu ra có được xác định chưa?
Dataset đại diện bao nhiêu hàng, bao nhiêu khóa khác nhau?
Phân bố uniform/hot/Zipf hay dữ liệu trace production?
Histogram, top 1% share, unique-key count đã đo chưa?
Key hot có bị đặt cạnh nhau một cách vô tình không?
Loại dữ liệu/variant và tỷ lệ từng loại là gì?
Có cả grouped và shuffled với cùng tập bản ghi không?
Đường truy cập tuần tự, random gather hay pointer chasing?
Các thao tác đọc phụ thuộc nhau hay có thể song song hóa?
Working set thực tế so với L1/L2/LLC/DRAM/TLB?
Cache nóng hoặc lạnh ở thời điểm đo được mô tả rõ chưa?
Cùng key-value và cùng số lượt xử lý ở các bản so sánh?
Chi phí sorting, index build, packing, allocation có tính không?
JMH @State, @Param, @Setup, warmup, forks và op-count?
JDK/JVM/CPU/OS/GC/heap/number of threads đã ghi chưa?
Kết quả trả về/Blackhole ngăn loại bỏ công việc chưa?
Bench correctness và histogram được kiểm tra trước chưa?
Variance, confidence và chênh lệch qua nhiều fork?
Profiling cache/TLB/branch/allocations có hỗ trợ giả thuyết không?
Cold-key latency, hot-key contention và tail latency?
AoS/SoA/bitmap/entityId mapping có giữ invariant không?
Nếu đổi workload theo thời gian, khi nào phải benchmark lại?
Tiêu chí quyết định: tốc độ, RAM, GC, bảo trì, tính đúng?
```

## 14. Bài tập thực hành: telemetry có skew và nhiều loại sự kiện

Một dịch vụ tiếp nhận truy vấn cho **1 triệu thiết bị**, các request có ba loại:

- **A — đọc cảm biến hiện tại:** khoảng 70% request.
- **B — kiểm tra trạng thái cảnh báo:** khoảng 20%.
- **C — đọc metadata:** khoảng 10%.

Trong dữ liệu thu thập, 90% lượt hỏi `deviceId` thuộc nhóm 1% thiết bị nóng. Một số request bắt buộc theo thứ tự đến, nhưng các job analytics theo batch có thể hoán vị thứ tự rồi khôi phục vị trí output.

### 14.1. Yêu cầu thiết kế thí nghiệm

1. Mô tả các hợp đồng về ID, loại request, dữ liệu thiếu và output; phân biệt `0` với `missing`.
2. Thiết kế ba phân bố ID: uniform, HOT90 và ZIPF1; báo cáo histogram quan sát, top 1% share và distinct keys.
3. Tạo cả hot-key placement cluster và scattered, nhưng giữ **cùng trace rank** giữa hai layout.
4. Tạo variant mix theo tỷ lệ 70/20/10, sau đó một bản **cùng các request** nhưng grouped theo variant; giải thích khi nào group là hợp lệ.
5. So sánh `int[]`, một primitive-key map phù hợp và `HashMap<Integer,Integer>` với cùng key-value; ghi rõ chi phí boxing và index build.
6. Thử random gather độc lập và pointer chase. Ghi nhận sự khác nhau về data dependency; không xếp chúng như hai implementation của cùng một API.
7. Dùng JMH đo baseline single-thread qua nhiều kích thước; chạy test correctness trước và xuất kết quả dạng JSON.
8. Đo lại với shared state/concurrency có kiểm soát; phân biệt per-thread local hotset với hotset chung và lock contention.
9. Dùng JFR/perf/async-profiler theo điều kiện máy để kiểm tra giả thuyết về GC, cache/TLB miss, branch miss hoặc memory bandwidth.
10. Đo end-to-end throughput và p95/p99 request với lưu lượng gần production. Đề xuất tiêu chí quyết định và điều kiện phải rollback tối ưu.

### 14.2. Một ví dụ cách diễn giải đúng

Giả sử (chỉ là giả định) `HOT90` trên mảng nhanh hơn uniform, nhưng `BALANCED_SHUFFLED` chậm hơn `BALANCED_GROUPED`. Cách diễn giải có trách nhiệm là:

- Hotset nhỏ **có thể** tăng cache hit rate; cần xác minh bằng dữ liệu/counters.
- Gom variant **có thể** cải thiện branch predictability và locality; cần kiểm tra cùng đa tập request và mã máy nếu cần.
- Chi phí sort/group **chưa chắc** được bù trên batch nhỏ.
- Nếu request phải trả ngay theo thứ tự, tối ưu gom nhóm có thể vi phạm latency/ordering contract.
- Kết quả single-thread **chưa nói gì chắc chắn** về contention khi nhiều worker cùng truy cập hot keys.

Không nên tuyên bố “đã chứng minh SoA nhanh gấp X lần trên mọi workload” khi chỉ có một dataset, một máy và một số đo.

**Kết luận:** Đo hiệu năng với **dữ liệu lệch phân bố, nhiều biến thể và truy cập ngẫu nhiên** đòi hỏi mô tả chính xác workload và tách các trục tác động. Uniform, hotspot và Zipf-like tạo tần suất khóa khác nhau; grouped/shuffled variants ảnh hưởng nhánh và layout; random gather khác pointer chasing vì phụ thuộc địa chỉ. Hãy sinh trace có seed, kiểm tra histogram và cùng đa tập dữ liệu, dùng JMH để đo đúng đơn vị, xem cache/JIT/GC khi cần và so kết quả theo từng nhóm trước khi tổng hợp. Trong Data-Oriented Programming, một thiết kế chỉ được gọi là tối ưu khi **giữ đúng hợp đồng dữ liệu và cải thiện workload thực**, không phải vì nó thắng một microbenchmark thuận lợi.
