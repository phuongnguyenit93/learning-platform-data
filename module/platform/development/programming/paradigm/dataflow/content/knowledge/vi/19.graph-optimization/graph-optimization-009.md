# Lựa chọn chiến lược nối và phân vùng

Trong một đồ thị dataflow, join thường là một trong những operator tốn tài nguyên nhất. Nó phải tìm các bản ghi có khóa liên quan ở hai luồng hoặc hai tập dữ liệu, có thể cần giữ state, sắp xếp dữ liệu hoặc chuyển dữ liệu qua network. Cùng một phép join về mặt logic có thể được thực hiện bằng nhiều chiến lược vật lý khác nhau; lựa chọn sai có thể làm tăng shuffle, memory pressure, latency và độ lệch tải giữa các worker.

Hai quyết định cần được phối hợp:

- **Join strategy** quyết định thuật toán ghép dữ liệu, ví dụ nested-loop, hash join, sort-merge hoặc broadcast join.
- **Partitioning strategy** quyết định bản ghi được phân phối tới worker/partition nào, ví dụ hash partitioning, range partitioning, broadcast hoặc co-partitioning.

Join strategy tốt nhưng partitioning không phù hợp vẫn có thể tạo network shuffle lớn hoặc hot partition. Ngược lại, dữ liệu đã được phân vùng hợp lý nhưng dùng thuật toán join không phù hợp có thể lãng phí CPU và bộ nhớ.

Bài học thuộc chương **Tối ưu đồ thị** của module **DATAFLOW_PROGRAMMING**. Nội dung trình bày cách đọc đặc điểm dữ liệu, chọn thuật toán join, phân vùng theo khóa, xử lý skew, tối ưu join trong stream và kiểm chứng quyết định bằng execution plan cùng metric vận hành.

## 1. Join trong đồ thị dataflow

Join kết hợp hai input dựa trên điều kiện liên hệ giữa các bản ghi. Ví dụ ghép đơn hàng với khách hàng theo customerId:

```mermaid
flowchart LR
    O["Orders"] --> J["Join on customerId"]
    C["Customers"] --> J
    J --> R["Order with customer details"]
```

Với quan hệ:

```text
Orders(orderId, customerId, amount)
Customers(customerId, name, tier)
```

Kết quả join chứa các cặp bản ghi có cùng customerId. Nếu một khách hàng có 100 đơn hàng, một bản ghi customer có thể ghép với 100 bản ghi order. Nếu cả hai phía có nhiều bản ghi cùng khóa, join có thể tạo tích Descartes trong từng nhóm khóa.

### Join cardinality

Giả sử khóa K có m bản ghi ở phía trái và n bản ghi ở phía phải. Equi-join cho khóa đó tạo tối đa:

\[
output_K = m \times n
\]

Ví dụ:

```text
Left:
  (K1, L1)
  (K1, L2)
  (K1, L3)

Right:
  (K1, R1)
  (K1, R2)

Join output for K1 = 3 x 2 = 6 rows
```

Do đó, số dòng output có thể lớn hơn rất nhiều số dòng input. Khi tối ưu join, cần quan sát cả số bản ghi, số khóa distinct, phân bố tần suất theo khóa và cardinality dự kiến của kết quả.

### Phân biệt logic join

| Loại join | Kết quả |
| --- | --- |
| Inner join | Chỉ giữ cặp bản ghi khớp điều kiện |
| Left outer join | Giữ mọi bản ghi bên trái; phía phải null nếu không khớp |
| Right outer join | Giữ mọi bản ghi bên phải; phía trái null nếu không khớp |
| Full outer join | Giữ cả hai phía, kể cả bản ghi không khớp |
| Semi join | Giữ bản ghi bên trái nếu tồn tại ít nhất một bản ghi khớp bên phải |
| Anti join | Giữ bản ghi bên trái nếu không có bản ghi khớp bên phải |

Semi join có thể tránh materialize toàn bộ cặp output nếu chỉ cần kiểm tra tồn tại. Anti join thường cần biết khi nào chắc chắn không còn bản ghi khớp; với stream vô hạn, điều này đòi hỏi giới hạn thời gian hoặc watermark.

## 2. Những yếu tố quyết định chiến lược join

Trước khi chọn thuật toán, cần hiểu:

| Yếu tố | Câu hỏi |
| --- | --- |
| Kích thước hai phía | Bên nào nhỏ hơn? Tổng dữ liệu có vừa memory không? |
| Join key | Có phải equi-join? Khóa có null, composite hoặc skew không? |
| Cardinality | Có bao nhiêu khóa distinct? Một khóa có bao nhiêu bản ghi? |
| Selectivity | Filter trước join loại được bao nhiêu dữ liệu? |
| Ordering | Input đã được sắp xếp theo join key chưa? |
| Partitioning | Hai input đã cùng partitioning scheme chưa? |
| Network | Shuffle hoặc broadcast truyền bao nhiêu byte? |
| State | Join cần giữ index/buffer trong bao lâu? |
| Output size | Join tạo bao nhiêu bản ghi và payload rộng đến đâu? |
| Latency/SLA | Ưu tiên throughput, latency hay chi phí tài nguyên? |

Kích thước phải được đo sau filter và projection có thể push xuống trước join. Một bảng lớn trên storage có thể trở thành input nhỏ sau khi chỉ lấy một ngày dữ liệu và vài cột cần thiết.

### Cost model ở mức khái niệm

Tổng chi phí join có thể nhìn như:

\[
C_{join} =
C_{cpu} + C_{memory} + C_{network} + C_{spill} + C_{state}
\]

- CPU: hash, compare key, sort và tạo output;
- Memory: hash table, sort buffer, join state;
- Network: broadcast hoặc shuffle giữa worker;
- Spill: đọc/ghi dữ liệu tạm khi không đủ memory;
- State: giữ dữ liệu để join stream hoặc xử lý late event.

Không có một công thức duy nhất cho mọi runtime. Cost-based optimizer thường dùng statistics, cardinality estimate và cost constants để xếp hạng các plan. Khi statistics sai hoặc dữ liệu skew, plan được chọn có thể không phù hợp thực tế.

## 3. Nested-loop join

Nested-loop join so sánh mỗi bản ghi của một input với các bản ghi ở input còn lại:

```text
for each left row:
    for each right row:
        if joinCondition(left, right):
            emit joined row
```

Nếu không có index hay filter hiệu quả, độ phức tạp so sánh có thể gần:

\[
O(|L| \times |R|)
\]

### Khi nào phù hợp?

- Một phía rất nhỏ;
- Dữ liệu đã được giới hạn mạnh;
- Join condition không phải equi-join hoặc có predicate phức tạp;
- Input nhỏ đến mức xây hash table/sort không đáng chi phí;
- Có index ở phía được tra cứu.

### Index nested-loop join

Nếu phía phải có index theo join key, mỗi bản ghi bên trái có thể tra cứu các bản ghi khớp mà không quét toàn bộ phía phải:

```text
for each left row:
    matches = rightIndex.lookup(left.key)
    emit matches
```

Chi phí phụ thuộc số lần tra cứu, cấu trúc index và số bản ghi khớp. Đây là lựa chọn tốt khi outer input nhỏ và inner input có index hiệu quả. Nếu outer input lớn, số lần lookup có thể trở thành bottleneck.

## 4. Hash join

Hash join phù hợp với equi-join. Thuật toán xây hash table từ một phía, sau đó dùng hash của join key để tìm bản ghi khớp ở phía còn lại.

```mermaid
flowchart TD
    B["Build input"] --> H["Build hash table by key"]
    P["Probe input"] --> Q["Hash probe key"]
    H --> J["Find matching bucket"]
    Q --> J
    J --> O["Emit joined rows"]
```

Quy trình:

1. Chọn phía build, thường là phía nhỏ hơn sau filter/projection.
2. Đọc build input và tạo hash table theo join key.
3. Đọc probe input.
4. Tính hash cho mỗi probe key và tìm bucket tương ứng.
5. So sánh key thật để xử lý collision.
6. Phát tất cả cặp bản ghi khớp.

### Độ phức tạp và giới hạn

Với hash phân bố tốt và hash table nằm trong memory, chi phí kỳ vọng gần:

\[
O(|L| + |R| + |output|)
\]

Thành phần output không thể bỏ qua vì một khóa có nhiều bản ghi ở cả hai phía có thể tạo nhiều cặp. Hash join cũng cần memory cho build side và các bucket.

Nếu build side quá lớn, hash table gây memory pressure; runtime có thể spill partition ra disk, làm tăng I/O và latency.

### Grace hash join và partitioned hash join

Khi không thể giữ toàn bộ build side trong memory, runtime có thể hash-partition cả hai input thành các bucket. Các bucket tương ứng được xử lý từng phần:

```mermaid
flowchart LR
    L["Left input"] --> PL["Hash partition"]
    R["Right input"] --> PR["Hash partition"]
    PL --> L0["L0"]
    PL --> L1["L1"]
    PR --> R0["R0"]
    PR --> R1["R1"]
    L0 --> J0["Hash join 0"]
    R0 --> J0
    L1 --> J1["Hash join 1"]
    R1 --> J1
```

Các bucket được chọn sao cho từng phần có thể xử lý trong memory. Nếu một bucket vẫn quá lớn do skew, cần xử lý riêng bucket nóng hoặc spill tiếp.

### Bloom filter hỗ trợ hash join

Bloom filter có thể biểu diễn tập key của build side bằng cấu trúc xác suất gọn. Probe side dùng nó để loại nhanh các key chắc chắn không tồn tại. Bloom filter có false positive nhưng không có false negative nếu được xây và dùng đúng; false positive chỉ khiến một số key không khớp tiếp tục được tra cứu.

Bloom filter hữu ích khi probe side rất lớn và tỷ lệ key không khớp cao. Nó không thay thế hash table và không giảm output của các key thực sự khớp.

## 5. Sort-merge join

Sort-merge join sắp xếp hai input theo join key rồi quét đồng thời để tìm các nhóm key bằng nhau:

```mermaid
flowchart TD
    L["Left input"] --> SL["Sort by key"]
    R["Right input"] --> SR["Sort by key"]
    SL --> M["Merge sorted streams"]
    SR --> M
    M --> O["Emit matching groups"]
```

Nếu hai input chưa được sắp xếp, chi phí thường gồm:

\[
O(|L|\log|L| + |R|\log|R| + |L| + |R|)
\]

Nếu input đã được sắp xếp đúng key order, phần merge có thể gần tuyến tính:

\[
O(|L| + |R| + |output|)
\]

### Khi nào phù hợp?

- Input lớn và không thể giữ một phía trong memory;
- Dữ liệu đã sorted hoặc có thể sort hiệu quả;
- Cần xử lý range/order semantics;
- Partitioning theo range đã đưa các key tương ứng về cùng worker;
- Hash join bị giới hạn bởi memory hoặc hash skew.

Sort-merge vẫn cần xử lý nhóm key có nhiều bản ghi. Với m bản ghi ở phía trái và n bản ghi ở phía phải cho cùng key, operator vẫn phải phát m×n cặp nếu semantics yêu cầu đầy đủ.

### Chi phí sort

Sort có thể spill ra disk khi dữ liệu lớn. Nếu mỗi lần chạy lại phải sort cùng dữ liệu, có thể nên duy trì sorted storage hoặc reuse ordering từ upstream. Tuy nhiên, sort order cần tương thích chính xác với collation, null ordering và cách chuẩn hóa key của join.

## 6. Broadcast join

Broadcast join gửi toàn bộ một phía nhỏ tới mọi worker đang xử lý phía lớn. Mỗi worker giữ bản sao build side và join cục bộ với partition lớn mà nó sở hữu.

```mermaid
flowchart TD
    S["Small relation"] --> B["Broadcast to workers"]
    B --> W1["Worker 1 + large partition 1"]
    B --> W2["Worker 2 + large partition 2"]
    B --> W3["Worker 3 + large partition 3"]
    W1 --> O["Local join outputs"]
    W2 --> O
    W3 --> O
```

Ví dụ, bảng country có vài trăm dòng được broadcast tới các worker xử lý hàng trăm triệu bản ghi giao dịch để ghép countryName.

### Lợi ích

- Tránh shuffle input lớn;
- Join được thực hiện cục bộ trên mỗi worker;
- Phù hợp với dimension table nhỏ;
- Có thể giảm latency đáng kể so với repartition cả hai phía.

### Rủi ro

- Mỗi worker phải giữ bản sao build side trong memory;
- Broadcast network traffic tăng theo số worker;
- Một bảng tưởng nhỏ có thể phình lên sau filter bị bỏ qua hoặc do dữ liệu thay đổi;
- Nếu số worker tăng, tổng chi phí phân phối và memory tăng;
- Broadcast dữ liệu lớn có thể làm nghẽn network và làm worker OOM.

Không chọn broadcast chỉ dựa trên số dòng. Cần xem kích thước byte sau serialization, số cột cần thiết, số worker, memory khả dụng và giới hạn broadcast của runtime.

## 7. Repartition join và shuffle theo khóa

Nếu hai input nằm ở các partition khác nhau, runtime có thể shuffle cả hai theo cùng join key. Mọi bản ghi có cùng key được chuyển tới cùng partition logic, sau đó join cục bộ:

```mermaid
flowchart LR
    L["Left input"] --> HL["Partition by join key"]
    R["Right input"] --> HR["Partition by join key"]
    HL --> P1["Partition 1"]
    HR --> P1
    HL --> P2["Partition 2"]
    HR --> P2
    P1 --> J1["Local join"]
    P2 --> J2["Local join"]
```

Đây là chiến lược phổ biến cho distributed hash join khi không có phía nhỏ đủ để broadcast.

### Chi phí shuffle

Shuffle thường cần serialize bản ghi, tính partition ID, buffer và ghi network frame, truyền qua network, deserialize ở worker đích và spill/backpressure nếu downstream chậm.

Chi phí network có thể lớn hơn CPU join. Vì vậy, trước khi shuffle:

1. Push filter xuống gần source để loại bản ghi không cần thiết.
2. Project chỉ các cột cần cho join và output.
3. Loại duplicate nếu semantics cho phép.
4. Chọn join key có phân bố tốt.
5. Reuse partitioning đã có nếu tương thích.

### Khi nào repartition cả hai phía?

- Cả hai input lớn;
- Không thể broadcast an toàn;
- Hai phía chưa co-partitioned;
- Join key là equi-join;
- Có thể phân bố dữ liệu tương đối đều theo key.

Nếu join condition là range hoặc inequality, hash repartition theo equality key có thể không phù hợp; có thể cần range partitioning, sort-merge hoặc thuật toán chuyên biệt.

## 8. Co-partitioning và local join

Hai input được co-partitioned khi cùng một giá trị join key luôn được đặt tại cùng partition logic ở cả hai phía. Khi đó runtime có thể join local mà không shuffle lại toàn bộ dữ liệu.

Để co-partitioning thực sự tương thích, cần cùng:

- Join key hoặc biểu thức key tương đương;
- Quy tắc chuẩn hóa/serialization key;
- Hash function hoặc partitioner semantics;
- Số partition và mapping key-to-partition;
- Null handling và collation nếu có;
- Phiên bản partitioning metadata tương thích.

Chỉ cùng số partition chưa đủ. Nếu hai phía dùng hash function hoặc key encoding khác nhau, key giống nhau vẫn có thể nằm ở hai worker khác nhau.

### Ví dụ

```text
Orders partitioned by hash(customerId), 64 partitions
Payments partitioned by hash(customerId), 64 partitions

For customerId = C-17:
  Orders -> partition 12
  Payments -> partition 12

Join can run locally on partition 12
```

Nếu Payments được partition theo paymentId, hai bản ghi liên quan có thể nằm ở partition khác nhau. Runtime cần repartition Payments theo customerId trước khi join.

### Reuse partitioning có điều kiện

Partitioning có thể được giữ qua map/filter nếu operator không thay đổi join key và runtime bảo đảm partition metadata được bảo toàn. Nếu map biến đổi key, repartitioning cũ không còn hợp lệ. Nếu filter chỉ bỏ bản ghi, partitioning theo key thường vẫn còn đúng.

Một optimizer tốt nên ghi nhận partitioning property của từng node và tránh shuffle không cần thiết. Nhưng metadata partitioning chỉ có giá trị khi mọi operator thực sự giữ đúng hợp đồng đó.

## 9. Các chiến lược phân vùng

| Chiến lược | Cách phân phối | Phù hợp với | Hạn chế |
| --- | --- | --- | --- |
| Hash partitioning | Hash key để chọn partition | Equi-join, group-by, keyed state | Hot key gây skew; không giữ thứ tự |
| Range partitioning | Chia miền giá trị thành các khoảng | Sort-merge, range query, ordered processing | Ranh giới lệch có thể tạo partition không đều |
| Round-robin | Luân phiên record qua partition | Cân bằng tải khi không cần co-location theo key | Cùng key có thể nằm ở nhiều partition |
| Random | Chọn partition ngẫu nhiên | Phân phối tải không yêu cầu deterministic key placement | Không bảo đảm cùng key về cùng nơi |
| Broadcast | Sao chép dữ liệu tới mọi partition | Dimension/build side nhỏ | Tốn memory và network khi dữ liệu lớn |
| Custom partitioning | Quy tắc nghiệp vụ hoặc routing riêng | Multi-tenant, locality, hot-key handling | Phức tạp, cần giữ tương thích và tránh skew |

### Hash partitioning

Với N partition:

\[
partition = floorMod(hash(key), N)
\]

Hash partitioning giữ các bản ghi cùng key ở cùng partition, phù hợp cho equi-join và aggregation theo key. Chất lượng hash và phân bố key quyết định mức cân bằng tải.

### Range partitioning

Range partitioning chia key theo ranh giới, ví dụ:

```text
Partition 0: customerId < "D"
Partition 1: "D" <= customerId < "M"
Partition 2: "M" <= customerId < "T"
Partition 3: customerId >= "T"
```

Range partitioning hữu ích khi cần giữ thứ tự hoặc merge các dải dữ liệu. Nhưng ranh giới theo alphabet không nhất thiết tạo lượng dữ liệu bằng nhau. Nên chọn boundaries từ histogram/sample hoặc statistics thực tế.

### Round-robin và random

Hai chiến lược này phân phối tải mà không giữ locality theo key. Chúng phù hợp cho bước xử lý stateless hoặc trước khi một bước repartition tiếp theo. Không dùng chúng làm partitioning cuối cho keyed join nếu không có cơ chế trao đổi dữ liệu giữa partition.

## 10. Chọn partition key và số partition

Partition key nên phản ánh đơn vị dữ liệu cần xử lý cùng nhau. Với join orders-payments theo customerId, partition theo customerId thường hợp lý. Nếu chọn orderId, các payment liên quan tới một customer có thể bị phân tán và join phải shuffle thêm.

### Tiêu chí chọn key

- Xuất hiện trong điều kiện join hoặc group-by;
- Có cardinality đủ lớn để phân tán tải;
- Phân bố tương đối đều;
- Ổn định qua thời gian và có cách serialize nhất quán;
- Không làm lộ hoặc gom dữ liệu nhạy cảm ngoài ý muốn;
- Phù hợp với locality của source/storage nếu có lợi ích đáng kể.

Composite key có thể cần thiết, ví dụ (tenantId, customerId) nếu customerId chỉ duy nhất trong tenant. Nhưng thêm tenantId cũng có thể làm các luồng liên quan không còn co-partitioned nếu một phía chỉ biết customerId; cần thống nhất định nghĩa key ở cả hai phía.

### Số partition

Quá ít partition:

- Không tận dụng đủ worker/core;
- Một partition lớn tạo memory pressure;
- Một task chậm kéo dài thời gian toàn job.

Quá nhiều partition:

- Tăng metadata, scheduler và network connection overhead;
- Tạo nhiều task nhỏ, chi phí khởi tạo cao;
- Làm tăng số file/bucket và chi phí merge;
- Có thể tạo nhiều partition rỗng.

Chọn số partition dựa trên parallelism thực tế, kích thước dữ liệu, memory mỗi task, throughput network, số core và mức độ skew. Không có một con số tối ưu cho mọi workload.

### Thay đổi số partition

Với hash partitioning đơn giản, thay N làm thay đổi mapping của phần lớn key:

\[
hash(key) \bmod N_{old}
\ne
hash(key) \bmod N_{new}
\]

Do đó, rescale có thể cần shuffle hoặc migrate state. Nếu hệ thống dùng consistent hashing, virtual buckets hoặc key groups, runtime có thể giảm lượng state phải di chuyển, nhưng vẫn cần metadata và giao thức chuyển ownership.

## 11. Data skew và hot key

Data skew xảy ra khi số bản ghi hoặc kích thước dữ liệu giữa các partition chênh lệch lớn. Hot key là một hoặc vài key có tần suất vượt xa phần còn lại.

Ví dụ:

```text
Partition 0: 1.2 million rows
Partition 1: 1.1 million rows
Partition 2: 1.3 million rows
Partition 3: 28 million rows  <- hot key concentration
```

Ngay cả khi có 64 worker, một key rất nóng vẫn có thể tập trung vào một partition vì semantics yêu cầu các bản ghi cùng key được ghép hoặc cập nhật cùng nhau.

### Dấu hiệu skew

- Một task có input bytes/records cao hơn nhiều task khác;
- Một partition hoàn thành chậm trong khi các partition khác idle;
- Hash bucket hoặc state size lệch mạnh;
- Join output tập trung ở một số key;
- Shuffle read/write distribution không đều;
- Một key chiếm tỷ lệ lớn trong histogram.

### Salting cho hot key

Salting thêm một thành phần phụ vào key để chia dữ liệu nóng thành nhiều bucket:

```text
Original key: customerId = C-1
Salted keys:
  (C-1, 0)
  (C-1, 1)
  (C-1, 2)
  (C-1, 3)
```

Với join, chỉ thêm salt vào cả hai phía sẽ làm các bản ghi có salt khác nhau không khớp. Một cách phổ biến là chia phía lớn có hot key thành nhiều salt bucket, replicate các bản ghi tương ứng ở phía nhỏ sang tất cả bucket salt cần thiết, rồi join theo (key, salt). Cần kiểm tra duplicate và giữ nguyên semantics output.

Salting giảm tải cho một partition nhưng tăng dữ liệu replicate và có thể làm output duplicate nếu áp dụng sai. Nó cần được giới hạn cho các key nóng đã được phát hiện, không nên bật đại trà.

### Hai giai đoạn aggregate

Với phép sum/count, có thể tính partial aggregate theo (key, salt) trước rồi gộp lại theo key gốc:

```mermaid
flowchart LR
    I["Events"] --> P["Partial aggregate by key + salt"]
    P --> R["Repartition by original key"]
    R --> F["Final aggregate by key"]
```

Kỹ thuật này phù hợp với aggregate có thể kết hợp như sum, count, min/max (nếu state đủ) và một số sketch. Nó không áp dụng trực tiếp cho mọi phép tính, đặc biệt khi cần giữ từng tuple hoặc thứ tự toàn cục.

### Range skew

Range partitioning cũng có thể skew nếu boundaries không phản ánh phân bố dữ liệu. Có thể dùng histogram, quantile boundaries, sampling hoặc adaptive repartition để chọn ranh giới mới. Nếu dữ liệu thay đổi mạnh theo thời gian, boundaries cần được cập nhật có kiểm soát.

## 12. Join trong streaming dataflow

Batch join thường có input hữu hạn và kết thúc khi đọc xong. Stream join có input liên tục, vì vậy operator phải giữ state và quyết định khi nào một bản ghi còn có thể khớp với dữ liệu tương lai.

### Keyed stream join

Hai stream được partition theo cùng join key để các event cùng key tới cùng operator instance. Operator lưu state của cả hai phía:

```mermaid
flowchart LR
    L["Left stream"] --> P1["Partition by key"]
    R["Right stream"] --> P2["Partition by key"]
    P1 --> J["Stateful join"]
    P2 --> J
    J --> O["Joined stream"]
    J <--> S[("Per-key join state")]
```

Khi event mới đến ở một phía, operator tìm các event khớp trong state phía còn lại, phát output và cập nhật state.

### Windowed join và time bound

Nếu join theo key và thời gian, có thể đặt điều kiện:

\[
left.time \in [right.time - \Delta_1,\ right.time + \Delta_2]
\]

Ví dụ ghép click với impression trong khoảng 5 phút. Time bound giới hạn lượng state cần giữ và định nghĩa event nào được phép match.

Watermark và allowed lateness giúp xác định khi nào có thể cleanup state. Nếu cleanup quá sớm, late event có thể không còn tìm được đối tác; nếu giữ quá lâu, state tăng liên tục.

### Stream-stream và stream-table join

| Kiểu join | State thường cần | Lưu ý |
| --- | --- | --- |
| Stream-stream | State của cả hai stream theo key/window | Cần time bound, watermark và cleanup |
| Stream-table | Bảng/reference state hoặc lookup service | Cần xác định version/as-of semantics |
| Table-table changelog join | State của hai bảng và retraction/update | Cần xử lý update/delete và consistency giữa changelog |

Với stream-table join, nếu bảng dimension thay đổi, cần xác định event dùng phiên bản dimension tại thời điểm nào: latest value, event-time as-of hoặc version được đồng bộ. Nếu không, replay cùng event ở thời điểm khác có thể tạo output khác.

## 13. Tối ưu hóa đồ thị trước và sau join

Join thường là ranh giới đắt đỏ do shuffle, state và output amplification. Các phép biến đổi trước join có thể làm giảm đáng kể chi phí:

### Filter pushdown

Đưa filter gần source để giảm số bản ghi phải shuffle hoặc build hash table:

```text
Less efficient:
  Orders -> Join -> Filter(status = "PAID")

Usually better:
  Orders -> Filter(status = "PAID") -> Join
```

Chỉ đẩy filter qua join nếu phép biến đổi bảo toàn semantics. Với outer join, chuyển filter từ sau join xuống một input có thể thay đổi cách giữ unmatched row.

### Projection pushdown

Chỉ giữ cột cần cho join và output:

```text
Before:
  orderId, customerId, amount, address, note, rawPayload, auditBlob

After projection:
  customerId, amount
```

Payload hẹp hơn giảm network, memory và hash table size. Nếu output cần cột khác, giữ chúng ở nhánh phù hợp hoặc tra cứu sau join.

### Join reordering

Với nhiều inner join, optimizer có thể đổi thứ tự ghép để giảm intermediate result. Ví dụ:

```text
(A join B) join C

may be cheaper as:

(B join C) join A
```

Lựa chọn dựa trên cardinality, selectivity và cost. Với outer join, semi/anti join hoặc phép có side effect, không thể tùy ý đổi thứ tự vì semantics có thể thay đổi.

### Bloom filter và runtime filtering

Nếu một phía nhỏ có tập key hạn chế, runtime có thể tạo bloom filter và gửi sang source/scan của phía lớn để loại sớm các key chắc chắn không match. Điều này giảm bytes đọc và shuffle. Hiệu quả phụ thuộc source connector có thể áp dụng filter và chi phí truyền filter.

## 14. Cost-based và adaptive join planning

Optimizer có thể chọn chiến lược dựa trên statistics:

- Row count và byte size;
- Distinct count của join key;
- Null fraction;
- Histogram hoặc frequency distribution;
- Filter selectivity;
- Ordering/partitioning hiện có;
- Memory và parallelism;
- Network/shuffle cost.

Ví dụ:

| Điều kiện | Chiến lược thường cân nhắc |
| --- | --- |
| Một phía rất nhỏ sau filter | Broadcast hash join |
| Cả hai phía lớn, equi-join | Repartitioned hash join |
| Input lớn đã sorted/co-range-partitioned | Sort-merge join |
| Một phía nhỏ, phía kia có index | Index nested-loop join |
| Input nhỏ hoặc predicate đặc biệt | Nested-loop join |
| Stream liên tục theo key/window | Stateful keyed/window join |

### Statistics có thể sai

Statistics cũ có thể không phản ánh dữ liệu mới có phân bố khác, một tenant/key tăng đột biến, filter selectivity thay đổi, kích thước row thay đổi do schema/payload hoặc skew mới xuất hiện sau backfill.

Plan được tối ưu trên estimate sai có thể broadcast một bảng quá lớn hoặc chọn build side không phù hợp.

### Adaptive query execution

Một số runtime có thể điều chỉnh plan khi đã quan sát dữ liệu thực tế:

- Đo kích thước partition sau shuffle;
- Chuyển strategy nếu build side vượt ngưỡng;
- Gộp partition nhỏ;
- Chia partition skew;
- Tối ưu join dựa trên runtime statistics.

Adaptive planning không miễn phí. Nó có thể thêm stage/materialization và không phải runtime nào cũng hỗ trợ thay đổi mọi loại join trong khi chạy.

## 15. Ví dụ chọn chiến lược theo dữ liệu

Giả sử có:

```text
Orders after filter:
  80 million rows, 12 GB

Customers after projection:
  200 thousand rows, 18 MB

Workers:
  16

Join:
  Orders.customerId = Customers.customerId
```

Broadcast hash join là ứng viên tốt nếu 18 MB sau serialization vẫn nằm trong memory budget của từng worker và network đủ khả năng phân phối. Mỗi worker nhận bản copy Customers, build hash table và probe partition Orders cục bộ. Không cần shuffle 12 GB Orders.

Nếu Customers tăng lên 8 GB, broadcast có thể không còn phù hợp. Repartitioned hash join sẽ shuffle cả hai phía theo customerId, hoặc sort-merge join nếu input đã được sắp xếp/phân vùng phù hợp. Cần so sánh network cost, memory, spill và latency thay vì chọn theo tên thuật toán.

Nếu customerId có một key chiếm 30% Orders, hash partitioning có thể tạo hot partition. Khi đó cần xử lý skew riêng: salting có replication ở phía dimension, hoặc một plan skew-aware có thể chia key nóng. Broadcast dimension nhỏ không tự giải quyết hot key nếu mọi order của key đó vẫn được xử lý trên một partition duy nhất.

## 16. Ví dụ Java: partition key và hash join cục bộ

Ví dụ dưới đây minh họa cách gán partition cho một string key và cách thực hiện hash join trong một partition. Nó không triển khai network shuffle hay distributed scheduler.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Locale;

record Order(String orderId, String customerId, long amount) {}
record Customer(String customerId, String name) {}
record JoinedOrder(String orderId, String customerName, long amount) {}

final class JoinPartitioning {
    static String normalizeKey(String customerId) {
        return customerId == null
            ? null
            : customerId.trim().toLowerCase(Locale.ROOT);
    }

    static int partitionFor(String customerId, int partitionCount) {
        if (partitionCount <= 0) {
            throw new IllegalArgumentException("partitionCount must be positive");
        }
        String key = normalizeKey(customerId);
        if (key == null) {
            return 0; // Routing only; SQL equi-join still treats NULL as non-matching.
        }
        return Math.floorMod(key.hashCode(), partitionCount);
    }

    static List<JoinedOrder> localHashJoin(
        List<Order> orders,
        List<Customer> customers
    ) {
        Map<String, List<Customer>> build = new HashMap<>();
        for (Customer customer : customers) {
            String key = normalizeKey(customer.customerId());
            if (key == null) {
                continue;
            }
            build.computeIfAbsent(key, ignored -> new ArrayList<>()).add(customer);
        }

        List<JoinedOrder> output = new ArrayList<>();
        for (Order order : orders) {
            String key = normalizeKey(order.customerId());
            if (key == null) {
                continue;
            }
            List<Customer> matches = build.get(key);
            if (matches == null) {
                continue;
            }
            for (Customer customer : matches) {
                output.add(new JoinedOrder(
                    order.orderId(), customer.name(), order.amount()
                ));
            }
        }
        return output;
    }
}
```

Lưu ý:

- Ví dụ chuẩn hóa key giống nhau ở cả hai input. Chỉ lowercase nếu semantics so sánh key là không phân biệt hoa/thường; nếu key phân biệt hoa/thường, việc lowercase sẽ làm thay đổi kết quả join. Mọi phép chuẩn hóa phải khớp với quy tắc equality của join.
- SQL equi-join thông thường không coi NULL bằng NULL. Ví dụ routing null vào partition 0 không có nghĩa các bản ghi null được ghép với nhau; trong code join chúng được bỏ qua.
- Nếu có nhiều null key, không nên dồn chúng vào partition 0 trong đường xử lý production; hãy loại chúng trước khi partition hoặc định tuyến sang nhánh xử lý null riêng để tránh tạo hot partition.
- String.hashCode() phù hợp cho ví dụ Java; hệ thống đa ngôn ngữ cần partitioner và key encoding ổn định, được version hóa và thống nhất giữa các runtime.
- Build side trong ví dụ là customers; nếu customers lớn hơn orders thì nên đảo vai trò hoặc chọn thuật toán khác.
- Code không xử lý memory spill, duplicate suppression, outer join hoặc network exchange.

## 17. Đọc execution plan và xác minh quyết định

Execution plan cho biết optimizer đã chọn chiến lược nào và dữ liệu sẽ di chuyển ra sao. Cần tìm:

- Join type và join algorithm;
- Build/probe side;
- Broadcast exchange hoặc hash repartition;
- Sort stage và merge;
- Filter/projection trước join;
- Estimated rows/bytes và actual rows/bytes;
- Partition count, skew và spill;
- Intermediate output cardinality.

Ví dụ plan giả lập:

```text
HashJoin (customerId)
  Build: BroadcastExchange
    Project(customerId, name)
      Filter(active = true)
        Scan(Customers)
  Probe:
    HashPartition(orders.customerId)
      Filter(status = "PAID")
        Scan(Orders)
```

Đây là cách minh họa một plan broadcast hash join; syntax thực tế khác nhau theo engine. Hãy dùng EXPLAIN/EXPLAIN ANALYZE hoặc công cụ tương ứng của runtime để đối chiếu estimate với số đo thực.

### Metric sau khi chạy

| Metric | Điều cần xem |
| --- | --- |
| Input rows/bytes mỗi phía | Kích thước thực có giống estimate? |
| Shuffle read/write bytes | Có đang di chuyển quá nhiều dữ liệu? |
| Broadcast size và time | Build side có đủ nhỏ? |
| Hash table size / memory peak | Có nguy cơ OOM hoặc spill? |
| Spill bytes | Join có vượt memory budget? |
| Rows output / input | Có output amplification bất thường? |
| Partition max/median | Có skew hoặc hot partition? |
| Task duration p50/p95/max | Một vài task có kéo dài stage? |
| State size/retention với stream join | Có cleanup và TTL hiệu quả? |

Không nên kết luận plan tốt chỉ vì thời gian một lần chạy thấp. Cần chạy với dữ liệu đại diện, concurrency thực tế và workload có skew/backfill.

## 18. Lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Broadcast bảng quá lớn | OOM, network saturation | Đo byte size sau projection/filter, đặt threshold |
| Shuffle cả hai phía dù đã co-partitioned | Network cost không cần thiết | Giữ partitioning property và kiểm tra compatibility |
| Partition theo key không phải join key | Cùng key nằm ở nhiều worker | Repartition theo join key hoặc đổi upstream layout |
| Chọn build side lớn | Hash table phình và spill | Build phía nhỏ hơn sau filter/projection |
| Bỏ qua join cardinality | Output bùng nổ | Ước lượng frequency và many-to-many matches |
| Hash key phân bố lệch | Hot partition và straggler | Histogram, salting hoặc skew-aware plan |
| Dùng round-robin trước keyed join | Mất co-location | Repartition theo key trước join |
| Chọn range boundary theo phỏng đoán | Partition không đều | Sampling/histogram và adaptive boundaries |
| Thay partition count không migrate state | Key ownership sai hoặc shuffle lặp | Rescale protocol và versioned partition mapping |
| Push filter qua outer join sai cách | Thay đổi semantics unmatched rows | Kiểm tra equivalence trước khi rewrite |
| Join stream không cleanup state | State tăng vô hạn | Time bound, watermark, TTL và late-event policy |
| Dựa vào estimated rows mà không đo actual | Plan kém khi statistics cũ | EXPLAIN ANALYZE và refresh statistics |

## 19. Bài tập tự kiểm tra

**Câu 1.** Một bảng dimension 20 MB được join với fact table 15 GB trên 12 worker. Chiến lược nào đáng cân nhắc đầu tiên?

*Đáp án:* Broadcast hash join nếu 20 MB sau serialization/filter nằm trong memory budget và broadcast network cost chấp nhận được. Nó tránh shuffle fact table lớn.

**Câu 2.** Hai input lớn, equi-join theo customerId và chưa co-partitioned. Nên cân nhắc điều gì?

*Đáp án:* Repartition/hash shuffle cả hai phía theo customerId rồi local hash join; sort-merge cũng có thể phù hợp nếu input đã sorted hoặc sort cost hợp lý.

**Câu 3.** Vì sao cùng số partition chưa đủ để hai input local join?

*Đáp án:* Chúng còn phải dùng cùng join key semantics, normalization, serialization, hash/partitioner và mapping key-to-partition.

**Câu 4.** Một customerId chiếm 40% số order. Hash partitioning có vấn đề gì?

*Đáp án:* Key nóng tập trung ở một partition và tạo straggler. Có thể salting key nóng với replication ở phía nhỏ hoặc dùng skew-aware strategy.

**Câu 5.** Khi nào sort-merge join có lợi hơn hash join?

*Đáp án:* Khi input lớn, đã được sắp xếp hoặc có thể sort hiệu quả, memory không đủ cho hash table và range/order partitioning phù hợp.

**Câu 6.** Vì sao không thể luôn đẩy filter từ sau left outer join xuống input bên phải?

*Đáp án:* Việc đó có thể thay đổi cách giữ unmatched left rows và biến semantics của outer join. Cần chứng minh phép rewrite tương đương.

## Ghi nhớ

**Join strategy quyết định cách ghép bản ghi; partitioning strategy quyết định dữ liệu được đặt ở đâu.** Nested-loop phù hợp với input nhỏ hoặc index lookup; hash join hiệu quả cho equi-join khi build side vừa memory; sort-merge phù hợp với input lớn đã sorted hoặc có thể sort; broadcast tránh shuffle phía lớn khi phía nhỏ thực sự nhỏ; repartition join đưa cả hai phía về cùng key partition; co-partitioning cho phép local join nếu partitioner tương thích.

Hãy chọn join key theo semantics nghiệp vụ, đo cardinality và phân bố key, giảm dữ liệu bằng filter/projection trước shuffle, xử lý hot key có chủ đích và kiểm tra execution plan bằng actual metrics. Với stream join, cần thêm time bound, watermark và cleanup state. Một plan tốt phải giữ đúng semantics đồng thời cân bằng CPU, memory, network, state và latency trên workload thực tế.

## 7. Repartition join và shuffle theo khóa

Nếu hai input nằm ở các partition khác nhau, runtime có thể shuffle cả hai theo cùng join key. Mọi bản ghi có cùng key được chuyển tới cùng partition logic, sau đó join cục bộ:

```mermaid
flowchart LR
    L["Left input"] --> HL["Partition by join key"]
    R["Right input"] --> HR["Partition by join key"]
    HL --> P1["Partition 1"]
    HR --> P1
    HL --> P2["Partition 2"]
    HR --> P2
    P1 --> J1["Local join"]
    P2 --> J2["Local join"]
```

Đây là chiến lược phổ biến cho distributed hash join khi không có phía nhỏ đủ để broadcast.

### Chi phí shuffle

Shuffle thường cần serialize bản ghi, tính partition ID, buffer và ghi network frame, truyền qua network, deserialize ở worker đích và spill/backpressure nếu downstream chậm.

Chi phí network có thể lớn hơn CPU join. Vì vậy, trước khi shuffle:

1. Push filter xuống gần source để loại bản ghi không cần thiết.
2. Project chỉ các cột cần cho join và output.
3. Loại duplicate nếu semantics cho phép.
4. Chọn join key có phân bố tốt.
5. Reuse partitioning đã có nếu tương thích.

### Khi nào repartition cả hai phía?

- Cả hai input lớn;
- Không thể broadcast an toàn;
- Hai phía chưa co-partitioned;
- Join key là equi-join;
- Có thể phân bố dữ liệu tương đối đều theo key.

Nếu join condition là range hoặc inequality, hash repartition theo equality key có thể không phù hợp; có thể cần range partitioning, sort-merge hoặc thuật toán chuyên biệt.

## 8. Co-partitioning và local join

Hai input được co-partitioned khi cùng một giá trị join key luôn được đặt tại cùng partition logic ở cả hai phía. Khi đó runtime có thể join local mà không shuffle lại toàn bộ dữ liệu.

Để co-partitioning thực sự tương thích, cần cùng:

- Join key hoặc biểu thức key tương đương;
- Quy tắc chuẩn hóa/serialization key;
- Hash function hoặc partitioner semantics;
- Số partition và mapping key-to-partition;
- Null handling và collation nếu có;
- Phiên bản partitioning metadata tương thích.

Chỉ cùng số partition chưa đủ. Nếu hai phía dùng hash function hoặc key encoding khác nhau, key giống nhau vẫn có thể nằm ở hai worker khác nhau.

### Ví dụ

```text
Orders partitioned by hash(customerId), 64 partitions
Payments partitioned by hash(customerId), 64 partitions

For customerId = C-17:
  Orders -> partition 12
  Payments -> partition 12

Join can run locally on partition 12
```

Nếu Payments được partition theo paymentId, hai bản ghi liên quan có thể nằm ở partition khác nhau. Runtime cần repartition Payments theo customerId trước khi join.

### Reuse partitioning có điều kiện

Partitioning có thể được giữ qua map/filter nếu operator không thay đổi join key và runtime bảo đảm partition metadata được bảo toàn. Nếu map biến đổi key, repartitioning cũ không còn hợp lệ. Nếu filter chỉ bỏ bản ghi, partitioning theo key thường vẫn còn đúng.

Một optimizer tốt nên ghi nhận partitioning property của từng node và tránh shuffle không cần thiết. Nhưng metadata partitioning chỉ có giá trị khi mọi operator thực sự giữ đúng hợp đồng đó.

## 9. Các chiến lược phân vùng

| Chiến lược | Cách phân phối | Phù hợp với | Hạn chế |
| --- | --- | --- | --- |
| Hash partitioning | Hash key để chọn partition | Equi-join, group-by, keyed state | Hot key gây skew; không giữ thứ tự |
| Range partitioning | Chia miền giá trị thành các khoảng | Sort-merge, range query, ordered processing | Ranh giới lệch có thể tạo partition không đều |
| Round-robin | Luân phiên record qua partition | Cân bằng tải khi không cần co-location theo key | Cùng key có thể nằm ở nhiều partition |
| Random | Chọn partition ngẫu nhiên | Phân phối tải không yêu cầu deterministic key placement | Không bảo đảm cùng key về cùng nơi |
| Broadcast | Sao chép dữ liệu tới mọi partition | Dimension/build side nhỏ | Tốn memory và network khi dữ liệu lớn |
| Custom partitioning | Quy tắc nghiệp vụ hoặc routing riêng | Multi-tenant, locality, hot-key handling | Phức tạp, cần giữ tương thích và tránh skew |

### Hash partitioning

Với N partition:

\[
partition = floorMod(hash(key), N)
\]

Hash partitioning giữ các bản ghi cùng key ở cùng partition, phù hợp cho equi-join và aggregation theo key. Chất lượng hash và phân bố key quyết định mức cân bằng tải.

### Range partitioning

Range partitioning chia key theo ranh giới, ví dụ:

```text
Partition 0: customerId < "D"
Partition 1: "D" <= customerId < "M"
Partition 2: "M" <= customerId < "T"
Partition 3: customerId >= "T"
```

Range partitioning hữu ích khi cần giữ thứ tự hoặc merge các dải dữ liệu. Nhưng ranh giới theo alphabet không nhất thiết tạo lượng dữ liệu bằng nhau. Nên chọn boundaries từ histogram/sample hoặc statistics thực tế.

### Round-robin và random

Hai chiến lược này phân phối tải mà không giữ locality theo key. Chúng phù hợp cho bước xử lý stateless hoặc trước khi một bước repartition tiếp theo. Không dùng chúng làm partitioning cuối cho keyed join nếu không có cơ chế trao đổi dữ liệu giữa partition.

## 10. Chọn partition key và số partition

Partition key nên phản ánh đơn vị dữ liệu cần xử lý cùng nhau. Với join orders-payments theo customerId, partition theo customerId thường hợp lý. Nếu chọn orderId, các payment liên quan tới một customer có thể bị phân tán và join phải shuffle thêm.

### Tiêu chí chọn key

- Xuất hiện trong điều kiện join hoặc group-by;
- Có cardinality đủ lớn để phân tán tải;
- Phân bố tương đối đều;
- Ổn định qua thời gian và có cách serialize nhất quán;
- Không làm lộ hoặc gom dữ liệu nhạy cảm ngoài ý muốn;
- Phù hợp với locality của source/storage nếu có lợi ích đáng kể.

Composite key có thể cần thiết, ví dụ (tenantId, customerId) nếu customerId chỉ duy nhất trong tenant. Nhưng thêm tenantId cũng có thể làm các luồng liên quan không còn co-partitioned nếu một phía chỉ biết customerId; cần thống nhất định nghĩa key ở cả hai phía.

### Số partition

Quá ít partition:

- Không tận dụng đủ worker/core;
- Một partition lớn tạo memory pressure;
- Một task chậm kéo dài thời gian toàn job.

Quá nhiều partition:

- Tăng metadata, scheduler và network connection overhead;
- Tạo nhiều task nhỏ, chi phí khởi tạo cao;
- Làm tăng số file/bucket và chi phí merge;
- Có thể tạo nhiều partition rỗng.

Chọn số partition dựa trên parallelism thực tế, kích thước dữ liệu, memory mỗi task, throughput network, số core và mức độ skew. Không có một con số tối ưu cho mọi workload.

### Thay đổi số partition

Với hash partitioning đơn giản, thay N làm thay đổi mapping của phần lớn key:

\[
hash(key) \bmod N_{old}
\ne
hash(key) \bmod N_{new}
\]

Do đó, rescale có thể cần shuffle hoặc migrate state. Nếu hệ thống dùng consistent hashing, virtual buckets hoặc key groups, runtime có thể giảm lượng state phải di chuyển, nhưng vẫn cần metadata và giao thức chuyển ownership.

## 11. Data skew và hot key

Data skew xảy ra khi số bản ghi hoặc kích thước dữ liệu giữa các partition chênh lệch lớn. Hot key là một hoặc vài key có tần suất vượt xa phần còn lại.

Ví dụ:

```text
Partition 0: 1.2 million rows
Partition 1: 1.1 million rows
Partition 2: 1.3 million rows
Partition 3: 28 million rows  <- hot key concentration
```

Ngay cả khi có 64 worker, một key rất nóng vẫn có thể tập trung vào một partition vì semantics yêu cầu các bản ghi cùng key được ghép hoặc cập nhật cùng nhau.

### Dấu hiệu skew

- Một task có input bytes/records cao hơn nhiều task khác;
- Một partition hoàn thành chậm trong khi các partition khác idle;
- Hash bucket hoặc state size lệch mạnh;
- Join output tập trung ở một số key;
- Shuffle read/write distribution không đều;
- Một key chiếm tỷ lệ lớn trong histogram.

### Salting cho hot key

Salting thêm một thành phần phụ vào key để chia dữ liệu nóng thành nhiều bucket:

```text
Original key: customerId = C-1
Salted keys:
  (C-1, 0)
  (C-1, 1)
  (C-1, 2)
  (C-1, 3)
```

Với join, chỉ thêm salt vào cả hai phía sẽ làm các bản ghi có salt khác nhau không khớp. Một cách phổ biến là:

1. Chia phía lớn có hot key thành nhiều salt bucket;
2. Replicate các bản ghi tương ứng ở phía nhỏ sang tất cả bucket salt cần thiết;
3. Join theo (key, salt);
4. Kiểm tra duplicate và giữ nguyên semantics output.

Salting giảm tải cho một partition nhưng tăng dữ liệu replicate và có thể làm output duplicate nếu áp dụng sai. Nó cần được giới hạn cho các key nóng đã được phát hiện, không nên bật đại trà.

### Hai giai đoạn aggregate

Với phép sum/count, có thể tính partial aggregate theo (key, salt) trước rồi gộp lại theo key gốc:

```mermaid
flowchart LR
    I["Events"] --> P["Partial aggregate by key + salt"]
    P --> R["Repartition by original key"]
    R --> F["Final aggregate by key"]
```

Kỹ thuật này phù hợp với aggregate có thể kết hợp như sum, count, min/max (nếu state đủ) và một số sketch. Nó không áp dụng trực tiếp cho mọi phép tính, đặc biệt khi cần giữ từng tuple hoặc thứ tự toàn cục.

### Range skew

Range partitioning cũng có thể skew nếu boundaries không phản ánh phân bố dữ liệu. Có thể dùng histogram, quantile boundaries, sampling hoặc adaptive repartition để chọn ranh giới mới. Nếu dữ liệu thay đổi mạnh theo thời gian, boundaries cần được cập nhật có kiểm soát.

## 12. Join trong streaming dataflow

Batch join thường có input hữu hạn và kết thúc khi đọc xong. Stream join có input liên tục, vì vậy operator phải giữ state và quyết định khi nào một bản ghi còn có thể khớp với dữ liệu tương lai.

### Keyed stream join

Hai stream được partition theo cùng join key để các event cùng key tới cùng operator instance. Operator lưu state của cả hai phía:

```mermaid
flowchart LR
    L["Left stream"] --> P1["Partition by key"]
    R["Right stream"] --> P2["Partition by key"]
    P1 --> J["Stateful join"]
    P2 --> J
    J --> O["Joined stream"]
    J <--> S[("Per-key join state")]
```

Khi event mới đến ở một phía, operator tìm các event khớp trong state phía còn lại, phát output và cập nhật state.

### Windowed join và time bound

Nếu join theo key và thời gian, có thể đặt điều kiện:

\[
left.time \in [right.time - \Delta_1,\ right.time + \Delta_2]
\]

Ví dụ ghép click với impression trong khoảng 5 phút. Time bound giới hạn lượng state cần giữ và định nghĩa event nào được phép match.

Watermark và allowed lateness giúp xác định khi nào có thể cleanup state. Nếu cleanup quá sớm, late event có thể không còn tìm được đối tác; nếu giữ quá lâu, state tăng liên tục.

### Stream-stream và stream-table join

| Kiểu join | State thường cần | Lưu ý |
| --- | --- | --- |
| Stream-stream | State của cả hai stream theo key/window | Cần time bound, watermark và cleanup |
| Stream-table | Bảng/reference state hoặc lookup service | Cần xác định version/as-of semantics |
| Table-table changelog join | State của hai bảng và retraction/update | Cần xử lý update/delete và consistency giữa changelog |

Với stream-table join, nếu bảng dimension thay đổi, cần xác định event dùng phiên bản dimension tại thời điểm nào: latest value, event-time as-of hoặc version được đồng bộ. Nếu không, replay cùng event ở thời điểm khác có thể tạo output khác.
