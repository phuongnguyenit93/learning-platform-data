# Tối ưu theo thống kê, độ chọn lọc và phân bố khóa

## 1. Vì sao cần thống kê trước khi tối ưu graph?

Trong **Dataflow Programming**, graph biểu diễn các operator và quan hệ phụ thuộc giữa chúng. Cùng một kết quả nghiệp vụ có thể được tạo bởi nhiều cách tổ chức graph khác nhau. Một pipeline có thể lọc dữ liệu trước khi join, join trước rồi mới lọc, hoặc phân vùng lại dữ liệu trước khi aggregate. Những graph này có thể tương đương về kết quả nhưng khác rất nhiều về CPU, bộ nhớ, lưu lượng mạng và độ trễ.

Tối ưu graph cần trả lời ba câu hỏi:

- **Có bao nhiêu dữ liệu đi qua mỗi cạnh?** Đây là vấn đề cardinality và selectivity.
- **Dữ liệu được phân bố ra sao?** Đây là vấn đề key cardinality, skew và heavy hitters.
- **Chi phí nằm ở đâu?** Đây là vấn đề profiling, operator cost và exchange cost.

Không có thống kê, ta dễ tối ưu theo cảm giác: tăng worker ở một operator không phải bottleneck, broadcast một bảng quá lớn, hoặc đẩy filter xuống một nguồn không thể thực hiện predicate. Thống kê biến quyết định tối ưu thành giả thuyết có thể kiểm tra.

```mermaid
flowchart LR
    S["Source"] --> F["Filter"]
    F --> J["Join"]
    J --> A["Aggregate"]
    A --> O["Sink"]
    ST["Statistics<br/>count, size, keys, selectivity"] -.-> F
    ST -.-> J
    ST -.-> A
```

Một optimizer tốt dùng thống kê để ước lượng graph, nhưng vẫn cần đo thực tế sau khi chạy. Ước lượng sai có thể làm chọn nhầm join order, partition strategy hoặc parallelism.

## 2. Cardinality, selectivity và key distribution

Ba khái niệm này có liên hệ nhưng không thể thay thế cho nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Cardinality** | Số record hoặc số giá trị phân biệt, tùy ngữ cảnh. | 1 triệu record; 20.000 customer khác nhau. |
| **Selectivity** | Tỷ lệ record thỏa một predicate hoặc tỷ lệ đầu ra so với đầu vào. | Filter giữ 5% record, selectivity = 0,05. |
| **Key distribution** | Cách record được phân bố giữa các key. | 90% record thuộc 10 key phổ biến nhất. |

Trong tài liệu này, cần phân biệt:

- **Row cardinality:** số record trong một stream/table.
- **Distinct count (NDV):** số giá trị key khác nhau.
- **Predicate selectivity:** tỷ lệ record vượt qua một filter.
- **Join selectivity:** tỷ lệ cặp record đầu vào tạo thành cặp join hợp lệ.
- **Frequency distribution:** tần suất của từng key hoặc nhóm key.

Một stream có 1 triệu record và 1 triệu key khác nhau có phân bố khác hẳn stream có 1 triệu record nhưng chỉ 10 key. Cùng số record, stream thứ hai có thể tạo hot partition nếu partition theo key.

## 3. Selectivity của filter

Với input có `N` record và predicate có selectivity `s`:

\[
N_{out}\approx N_{in}\times s
\]

Ví dụ:

- Input có 2.000.000 record.
- Filter `status = 'ACTIVE'` giữ khoảng 8%.
- Output ước lượng: 160.000 record.

Filter có selectivity thấp thường giảm đáng kể lượng dữ liệu phải xử lý ở downstream. Nếu predicate có thể được áp dụng sớm mà không thay đổi semantics, đẩy filter về gần source thường giảm CPU, memory và network.

### 3.1. Selectivity không phải lúc nào cũng cố định

Selectivity có thể thay đổi theo:

- Thời gian trong ngày hoặc mùa vụ.
- Tenant hoặc customer segment.
- Phiên bản schema và logic nghiệp vụ.
- Khoảng thời gian truy vấn.
- Sự kiện bất thường hoặc chiến dịch lớn.

Ví dụ `country = 'VN'` có thể giữ 60% record trong một ngày nhưng chỉ 10% trong một khoảng dữ liệu lịch sử khác. Optimizer cần biết phạm vi mà thống kê đại diện.

### 3.2. Predicate đơn và predicate kết hợp

Giả sử:

- `status = 'ACTIVE'` có selectivity 0,2.
- `region = 'SOUTH'` có selectivity 0,3.

Nếu hai điều kiện độc lập, selectivity kết hợp ước lượng là:

\[
s_{combined}\approx 0,2\times0,3=0,06
\]

Nhưng nếu `status` và `region` tương quan, kết quả có thể khác xa 6%. Ví dụ toàn bộ record ở miền Nam đều active, khi đó selectivity kết hợp không bằng tích hai selectivity riêng.

Đây là giả định độc lập thường gặp trong cost-based optimizer. Nó hữu ích khi thiếu thông tin, nhưng cần được xem là ước lượng chứ không phải sự thật.

## 4. Thống kê nào hữu ích cho một dataflow?

Không nhất thiết phải thu thập mọi thông tin. Hãy bắt đầu bằng các thống kê ảnh hưởng trực tiếp tới quyết định tối ưu.

| Thống kê | Mục đích | Nơi sử dụng |
| --- | --- | --- |
| Record count | Ước lượng cardinality. | Filter, join, aggregate. |
| Byte size / average row size | Ước lượng memory và network. | Shuffle, broadcast, buffer. |
| Distinct key count (NDV) | Ước lượng số nhóm và partition occupancy. | GroupBy, keyed state, join. |
| Min/max | Nhận biết range và khả năng pruning. | Source scan, range filter. |
| Null fraction | Ước lượng predicate/join behavior. | Filter, join key. |
| Histogram | Mô tả tần suất theo bucket. | Range predicate, skew. |
| Top-K / heavy hitters | Phát hiện key phổ biến. | Hot partition, salting. |
| Per-partition records/bytes | Đo skew thực tế. | Rebalance, rescale. |
| Processing time / CPU time | Đo cost operator. | Scheduling, parallelism. |
| Queue depth / wait time | Nhận biết backpressure. | Exchange, async boundary. |

### 4.1. Thống kê tại source

Source có thể cung cấp record count, byte size, partition count, min/max timestamp và metadata về key. Với file columnar, metadata row group hoặc statistics theo column có thể giúp bỏ qua vùng dữ liệu không thỏa predicate.

### 4.2. Thống kê runtime

Runtime có thể đo số record thực đi qua từng operator, thời gian xử lý, queue depth, output/input ratio, state bytes và số lần retry. Những số liệu này phản ánh workload hiện tại, hữu ích khi dữ liệu biến động theo thời gian.

### 4.3. Thống kê ước lượng và thống kê thực đo

Ước lượng trước khi chạy giúp optimizer chọn plan ban đầu. Runtime metrics cho biết plan có hoạt động như dự kiến không. Có thể kết hợp cả hai:

1. Lấy metadata/statistics từ source.
2. Ước lượng cardinality/selectivity.
3. Chọn plan.
4. Đo record/byte/time thực tế.
5. So sánh estimate với actual.
6. Cập nhật statistics hoặc dùng adaptive optimization cho phần graph chưa chạy.

## 5. Chất lượng, độ mới và phạm vi thống kê

Thống kê sai hoặc cũ có thể làm plan tệ hơn việc không dùng thống kê.

Một bộ statistics nên ghi:

- Thời điểm thu thập.
- Phạm vi dữ liệu (toàn dataset, partition hay time range).
- Số record và byte đã quan sát.
- Cách lấy mẫu và tỷ lệ sample.
- Schema/key version.
- Độ tin cậy hoặc sai số ước lượng.
- Những partition chưa được quan sát.

### 5.1. Stale statistics

Giả sử optimizer từng đo `status = 'ACTIVE'` có selectivity 0,1. Sau một đợt nhập dữ liệu, 80% record là active. Optimizer vẫn ước lượng output chỉ bằng 10% và có thể chọn một join order hoặc broadcast strategy không còn phù hợp.

Có thể làm mới statistics:

- Theo lịch.
- Khi số record thay đổi vượt ngưỡng.
- Khi phân bố key thay đổi mạnh.
- Sau backfill hoặc schema migration.
- Khi estimate/actual error tăng kéo dài.

### 5.2. Global statistics có thể che mất skew

Một thống kê toàn cục có thể cho thấy key phân bố đều trong khi một partition hoặc một tenant bị skew nghiêm trọng. Nên giữ được ít nhất một số thống kê theo partition, tenant group hoặc top key khi workload yêu cầu.

### 5.3. Sampling

Lấy mẫu giúp giảm chi phí quét toàn bộ dữ liệu, nhưng sample nhỏ có thể bỏ sót key hiếm hoặc heavy hitter. Với dữ liệu lệch, random sample đơn giản có thể không đại diện cho partition nhỏ hoặc tenant ít record.

Có thể dùng stratified sampling theo partition/tenant hoặc thuật toán ước lượng top-K. Cần ghi rõ sample method khi dùng số liệu để quyết định plan.

### 5.4. Đo sai số giữa estimate và actual

Sau khi operator chạy, so sánh cardinality dự đoán với số record thực tế. Một chỉ số đơn giản là Q-error:

\[
Q=\max\left(\frac{actual}{estimate},\frac{estimate}{actual}\right)
\]

Q-error bằng 1 nghĩa là estimate khớp actual; Q-error càng lớn thì sai số tương đối càng cao. Khi estimate hoặc actual bằng 0, cần quy định cách xử lý riêng (ví dụ dùng epsilon hoặc phân loại zero-estimate/zero-actual) thay vì chia cho 0.

Nên theo dõi Q-error theo operator, predicate và khoảng thời gian. Sai số lớn lặp lại ở cùng loại key/predicate là dấu hiệu cần refresh statistics, bổ sung histogram/multi-column stats hoặc sửa giả định độc lập.

## 6. Đẩy filter xuống sớm (predicate pushdown)

Nếu filter chỉ dùng các trường có sẵn ở source và không phụ thuộc vào kết quả operator phía trước, có thể đẩy predicate xuống source để giảm lượng dữ liệu đọc và truyền qua graph.

Graph ban đầu:

```mermaid
flowchart LR
    S["Read all records"] --> D["Decode"]
    D --> F["Filter status=ACTIVE"]
    F --> A["Aggregate"]
```

Sau khi pushdown:

```mermaid
flowchart LR
    S["Read matching rows only"] --> D["Decode selected rows"]
    D --> A["Aggregate"]
```

Lợi ích:

- Ít record phải deserialize.
- Giảm bytes qua network.
- Giảm state và CPU ở downstream.
- Có thể dùng index, partition pruning hoặc columnar scan.

### 6.1. Điều kiện để pushdown đúng

Không phải predicate nào cũng có thể đẩy xuống tùy ý. Cần bảo đảm:

- Source có thể đánh giá predicate với semantics tương đương.
- Kiểu dữ liệu, timezone, collation và null semantics giống nhau.
- Predicate không phụ thuộc vào output của operator bị bỏ qua.
- Việc đẩy predicate không làm thay đổi thứ tự hoặc side effect quan sát được.
- Nếu operator có state/window, filter không loại bỏ event cần thiết để duy trì semantics.

Ví dụ, đẩy filter `status = 'ACTIVE'` qua một source SQL thường hợp lý. Đẩy filter qua một operator cập nhật state mà không xem xét event chuyển trạng thái có thể làm sai kết quả.

### 6.2. Projection pushdown

Nếu downstream chỉ cần `customerId`, `amount`, `eventTime`, source có thể chỉ đọc ba cột thay vì toàn bộ payload. Đây là projection pushdown. Nó giảm I/O và byte, đặc biệt với file columnar hoặc row rộng.

## 7. Reorder filter và transform

Hai filter độc lập có thể được đổi thứ tự nếu không có side effect và semantics giống nhau. Nếu filter A giữ 10%, filter B giữ 50%, thực hiện A trước có thể giảm số record B phải kiểm tra.

Ví dụ:

```text
Input: 1,000,000 records
Filter A selectivity = 0.10
Filter B selectivity = 0.50

A then B:
  A sees 1,000,000 -> 100,000
  B sees   100,000 ->  50,000

B then A:
  B sees 1,000,000 -> 500,000
  A sees   500,000 ->  50,000
```

Kết quả cuối cùng giống nhau nếu hai predicate độc lập về side effect và không có phụ thuộc thứ tự. Nhưng tổng số lần đánh giá predicate khác nhau.

### 7.1. Predicate đắt và predicate rẻ

Một predicate rẻ có thể kiểm tra trường số nguyên. Predicate đắt có thể gọi regex phức tạp, parse JSON lớn hoặc truy vấn lookup. Optimizer cần xét cả selectivity lẫn cost:

\[
cost(filter)\approx N_{in}\times cost_{per\_record}
\]

Predicate rẻ nhưng selectivity thấp thường nên chạy sớm. Predicate đắt nhưng loại bỏ rất nhiều record có thể đáng chạy trước một bước downstream rất tốn kém. Quyết định cần so sánh tổng cost, không chỉ sắp xếp theo selectivity.

### 7.2. Không reorder qua side effect tùy tiện

Nếu operator gửi notification, ghi audit, tăng counter hoặc thay đổi external state, đổi thứ tự có thể thay đổi hành vi quan sát được. Optimizer chỉ được reorder operator khi có quy tắc purity/determinism và equivalence rõ ràng.

## 8. Ước lượng cardinality sau join

Join thường là nơi cardinality tăng mạnh. Với hai tập A và B, equi-join theo key có thể ước lượng dưới giả định phân bố độc lập và uniform:

\[
|A\bowtie B|\approx \frac{|A|\times|B|}{\max(NDV_A,NDV_B)}
\]

Đây chỉ là công thức xấp xỉ. Nó không phản ánh tốt khi:

- Key phân bố lệch.
- Hai phía có key domain khác nhau.
- Key có tương quan với filter.
- Null được xử lý đặc biệt.
- Có duplicate nhiều ở một key.
- Join predicate có range hoặc điều kiện phức tạp.

### 8.1. Ví dụ

Giả sử:

- A có 1.000.000 record và 100.000 distinct customer.
- B có 200.000 record và 100.000 distinct customer.

Ước lượng đơn giản:

\[
\frac{1.000.000\times200.000}{100.000}=2.000.000
\]

Optimizer có thể dự đoán khoảng 2 triệu cặp. Nếu một customer xuất hiện 100.000 lần ở A và 50.000 lần ở B, riêng key đó đã tạo ra 5 tỷ cặp. Thống kê NDV toàn cục không đủ để nhìn thấy rủi ro này; cần histogram hoặc heavy hitter information.

### 8.2. Filter trước join

Nếu filter trên A giảm A từ 1 triệu xuống 100.000 record và không loại bỏ các key cần thiết, join input nhỏ hơn. Điều này thường giảm shuffle và join work. Nhưng phải kiểm tra predicate có thể pushdown/reorder an toàn và thống kê sau filter có đại diện không.

## 9. Chọn thứ tự join (join ordering)

Với nhiều stream/table, thứ tự join có thể thay đổi đáng kể intermediate cardinality. Ví dụ:

```text
A: 10,000,000 rows
B:    100,000 rows
C:      5,000 rows

Join graph:
  A JOIN B JOIN C
```

Nếu join A với B tạo 50 triệu cặp trung gian rồi mới join C, pipeline phải xử lý và có thể shuffle một intermediate lớn. Nếu B JOIN C tạo 2.000 record rồi join với A, intermediate có thể nhỏ hơn nhiều.

Không thể chỉ chọn input nhỏ nhất một cách máy móc. Join order phụ thuộc:

- Predicate và key chung giữa từng cặp.
- Cardinality ước lượng sau từng join.
- Selectivity của filter.
- Kích thước byte và schema.
- Phân bố key/skew.
- Chi phí shuffle và materialization.
- Loại join và semantics outer/semi/anti join.

### 9.1. Greedy join ordering

Một optimizer đơn giản có thể chọn cặp join có estimated output/cost thấp nhất ở mỗi bước rồi tiếp tục. Cách này nhanh nhưng có thể bỏ lỡ plan tối ưu toàn cục vì quyết định cục bộ sớm ảnh hưởng các bước sau.

### 9.2. Dynamic programming

Với số lượng input vừa phải, optimizer có thể lưu plan tốt nhất cho từng tập con relation rồi kết hợp các tập con. Số tổ hợp tăng nhanh theo số input; hệ thống thường giới hạn search space hoặc dùng heuristic khi graph lớn.

### 9.3. Giữ nguyên semantics của join

Inner join thường có nhiều phép biến đổi thứ tự hơn outer join. Với left outer join, đổi phía hoặc đổi thứ tự có thể thay đổi record unmatched. Semi/anti join và temporal join cũng có semantics riêng. Optimizer phải chứng minh rewrite hợp lệ trước khi áp dụng.

## 10. Phân bố khóa và data skew

Sau khi chọn partition key, dữ liệu thường được hash vào P partition. Nếu phân bố key gần uniform, tải có thể tương đối đều. Nếu một vài key chiếm phần lớn record, partition sở hữu các key đó trở thành hot partition.

Một số chỉ số:

\[
skew_{max/avg}=\frac{\max_i(load_i)}{avg_i(load_i)}
\]

\[
skew_{cv}=\frac{\sigma(load)}{\mu(load)}
\]

Trong đó `load` có thể là record count, byte, CPU time hoặc state size. Hãy chọn đúng loại tải cần cân bằng. Số record đều không có nghĩa CPU hoặc byte đều.

### 10.1. Ví dụ phân bố lệch

```text
Partition 0: 800,000 records
Partition 1:  70,000 records
Partition 2:  70,000 records
Partition 3:  60,000 records

Total: 1,000,000 records
Average: 250,000 records
max/avg skew = 800,000 / 250,000 = 3.2
```

Partition 0 có lượng record gấp 3,2 lần trung bình. Nếu operator có state tuần tự theo key, tăng worker không nhất thiết giúp partition này nhanh hơn.

### 10.2. Heavy hitters

Heavy hitter là key xuất hiện với tần suất rất cao. Có thể phát hiện bằng:

- Top-K frequency count.
- Histogram theo hash bucket.
- Count-Min Sketch để ước lượng tần suất với bộ nhớ giới hạn.
- Sampling và phân tích top tenant/key.
- Metrics per partition.

Không nhất thiết phải lưu mọi key và tần suất chính xác. Với dữ liệu lớn, sketch giúp phát hiện key nóng với chi phí thấp, sau đó có thể lấy mẫu chi tiết hơn.

## 11. Xử lý hot key mà không phá semantics

Không phải lúc nào cũng có thể chia một key nóng ra nhiều worker. Cần xét phép tính có thể kết hợp hay cần thứ tự/invariant tuần tự.

| Kỹ thuật | Khi phù hợp | Đánh đổi |
| --- | --- | --- |
| Local pre-aggregation | Sum/count/min/max có thể merge. | Thêm bước merge và state partial. |
| Salting key | Phép tính có thể tách theo subkey rồi reduce. | Cần biết salt và fan-out ở bước cuối. |
| Adaptive skew join | Join có heavy hitter ở một số key. | Có thể replicate phía nhỏ và tăng network. |
| Isolate hot key | Hot key ít nhưng rất nặng. | Thêm routing branch và quản trị riêng. |
| Increase partitions | Nhiều key, hash distribution chưa đủ mịn. | Không chia được một key đơn lẻ. |
| Shared atomic operation | Phép cập nhật đơn giản, storage hỗ trợ. | Storage có thể trở thành hotspot. |

### 11.1. Salting cho aggregate

Với count/sum:

```mermaid
flowchart LR
    E["Hot key events"] --> S["Add salt"]
    S --> P0["Partial aggregate 0"]
    S --> P1["Partial aggregate 1"]
    S --> P2["Partial aggregate 2"]
    P0 --> R["Final reduce"]
    P1 --> R
    P2 --> R
```

Ví dụ `customer-7` được tách thành `customer-7#0` đến `customer-7#7`. Mỗi shard tính partial sum, sau đó reducer cộng các partial sum thành kết quả cuối. Cách này chỉ đúng khi phép aggregate có tính kết hợp và giao hoán phù hợp.

### 11.2. Salting cho join

Nếu một key nóng xuất hiện nhiều ở cả hai phía, chỉ thêm salt độc lập có thể làm mất cặp. Một cách xử lý là replicate phía nhỏ của key nóng tới các salt bucket ở phía lớn, rồi join theo `(key, salt)`. Cách này tăng network và cần deduplicate output nếu replication tạo cặp trùng.

Không áp dụng salting nếu business semantics yêu cầu một owner tuần tự xử lý mọi event của key, như số dư tài khoản hoặc state machine của đơn hàng.

## 12. Chọn join strategy dựa trên kích thước và thống kê

Một số chiến lược phổ biến:

| Strategy | Ý tưởng | Điều kiện phù hợp | Rủi ro |
| --- | --- | --- | --- |
| Hash join | Build hash table từ một phía, probe bằng phía kia. | Một phía đủ nhỏ để giữ trong memory. | Build side quá lớn gây spill/OOM. |
| Broadcast hash join | Broadcast bảng nhỏ tới mọi worker, join cục bộ. | Dimension nhỏ và có thể replicate. | Network/state tăng theo parallelism. |
| Sort-merge join | Sort hai phía theo key rồi merge. | Input lớn, đã sorted hoặc sort được hiệu quả. | Sort và spill tốn tài nguyên. |
| Shuffle hash join | Repartition hai phía theo key rồi hash join cục bộ. | Cần co-partition và không thể broadcast. | Shuffle lớn, skew. |
| Nested-loop join | Với mỗi record một phía, quét phía kia. | Một phía cực nhỏ hoặc predicate không equi-join. | Tăng cost gần tích hai cardinality. |

### 12.1. Build side của hash join

Hash join thường xây hash table từ phía nhỏ hơn rồi probe bằng phía còn lại. "Nhỏ hơn" nên xét cả byte sau projection/filter, không chỉ row count. 100.000 record payload 2 KB có thể lớn hơn 1 triệu record payload 20 byte.

### 12.2. Broadcast threshold

Broadcast chỉ hợp lý nếu kích thước dữ liệu sau filter/projection đủ nhỏ và mỗi worker còn memory để giữ bản sao. Chi phí tổng có thể gần:

\[
network_{broadcast}\approx size(build)\times(P-1)
\]

Ước lượng này đơn giản hóa topology và protocol overhead, nhưng cho thấy network cost tăng theo số partition.

### 12.3. Shuffle cost

Shuffle thường phải serialize, gửi qua network và deserialize. Ước lượng sơ bộ:

\[
network_{shuffle}\approx bytes_{left}+bytes_{right}
\]

Có thể cao hơn do replication, retry, compression hoặc skew. Nếu dữ liệu đã co-partitioned theo cùng key/mapping, runtime có thể tránh shuffle.

## 13. Ước lượng cost cho operator và exchange

Một cost model không cần hoàn hảo để hữu ích, nhưng phải xét nhiều loại tài nguyên:

\[
Cost(plan)=\alpha CPU+\beta Memory+\gamma Network+\delta DiskIO+\epsilon Latency
\]

Các hệ số phụ thuộc mục tiêu workload. Pipeline batch có thể ưu tiên throughput và disk/network cost; pipeline tương tác có thể ưu tiên latency p95/p99.

| Thành phần | Ví dụ cost |
| --- | --- |
| Source scan | Bytes đọc, số row group, remote I/O. |
| Filter | Số record × cost predicate. |
| Map/transform | Số record × CPU/record. |
| Hash join | Build bytes, probe rows, hash lookup cost. |
| Sort | Số record, memory và spill bytes. |
| Shuffle | Bytes serialize + network + deserialize. |
| Aggregate | Input rows, number of groups, state size. |
| Sink | Write rate, batch size, commit latency. |

### 13.1. Memory pressure

Hash table, sort buffer, window state và pending join state có thể cạnh tranh cùng memory budget. Plan ít CPU hơn vẫn có thể tệ nếu tạo intermediate lớn làm spill hoặc garbage collection tăng.

### 13.2. Latency và queueing

Một operator chậm làm queue upstream tăng. Khi queue gần đầy, backpressure lan ngược graph. Cần phân biệt operator CPU-bound với operator chờ I/O hoặc chờ downstream. Chỉ tăng parallelism cho CPU-bound operator có thể không cải thiện bottleneck ở sink.

## 14. Thống kê cho aggregate và group cardinality

Số group đầu ra thường liên quan tới NDV của key:

\[
groups\le \min(N_{rows},NDV_{key})
\]

Nếu có 10 triệu record nhưng chỉ 100 key, aggregate giữ tối đa khoảng 100 group cho một phạm vi state. Nếu có 9 triệu key khác nhau, state và metadata có thể lớn hơn nhiều.

### 14.1. Composite key

Group theo `(country, product)` có cardinality không nhất thiết bằng tích NDV của hai cột. Nếu hai trường tương quan, số cặp thực tế có thể thấp hơn. Cần multi-column statistics hoặc sample để ước lượng tốt hơn.

### 14.2. Null và key normalization

Null, empty string, giá trị mặc định và cách chuẩn hóa Unicode có thể ảnh hưởng số distinct key. Hai producer có thể coi `abc`, `ABC` và `abc ` là cùng entity hoặc ba entity khác nhau. Phải chuẩn hóa trước partitioning/grouping theo business contract.

### 14.3. State size không chỉ phụ thuộc số group

Mỗi group có thể giữ accumulator, timer, window metadata, dedup IDs và references. Một triệu group nhỏ có thể rẻ hơn một nghìn group nhưng mỗi group giữ danh sách event lớn.

## 15. Adaptive optimization trong lúc chạy

Statistics lúc lập plan có thể sai vì workload thay đổi. Adaptive optimization dùng runtime metrics để điều chỉnh những phần graph chưa thực thi hoặc có thể thay đổi an toàn.

Ví dụ:

1. Optimizer dự đoán dimension table nhỏ và chọn broadcast join.
2. Khi scan xong, số byte thực tế vượt threshold.
3. Runtime chọn shuffle join hoặc spill strategy trước khi bước join bắt đầu.

```mermaid
flowchart TB
    P["Initial plan from statistics"] --> X["Execute early stages"]
    X --> M["Collect actual rows / bytes / skew"]
    M --> D{"Estimate error or threshold exceeded?"}
    D -->|"No"| C["Continue plan"]
    D -->|"Yes"| A["Re-optimize remaining graph"]
    A --> C
```

### 15.1. Re-optimize phần chưa chạy

Một operator đã phát output không thể tùy tiện đổi plan phía trước mà không replay hoặc rollback. Adaptive optimizer thường thay đổi các stage chưa chạy, chọn partition count cho stage tiếp theo hoặc điều chỉnh strategy tại materialization boundary.

### 15.2. Hysteresis và tránh dao động

Nếu plan liên tục chuyển giữa hai strategy do metric dao động quanh threshold, throughput và latency có thể xấu đi. Có thể dùng:

- Ngưỡng khác nhau cho chuyển sang và chuyển về.
- Khoảng thời gian tối thiểu giữa hai lần đổi.
- Minimum sample size.
- Confidence interval.
- Giới hạn số lần replan.

### 15.3. Không phải mọi thay đổi đều an toàn

Đổi parallelism hoặc partition mapping của stateful operator có thể cần checkpoint/rescale. Đổi join strategy có thể thay đổi ordering output. Adaptive optimization phải bảo toàn semantics hoặc công bố rõ semantics được phép thay đổi.

## 16. Ví dụ Java 17: ước lượng selectivity và chọn thứ tự filter

Ví dụ dưới đây không phải optimizer framework. Nó minh họa cách dùng thống kê quan sát được để ước lượng số record và so sánh chi phí hai thứ tự filter.

Mã **Java 17+**, lưu thành `SelectivityPlanningDemo.java`:

```java
import java.util.List;
import java.util.Map;

public final class SelectivityPlanningDemo {
    record FilterStats(String name, double selectivity, double costPerRow) {
        FilterStats {
            if (selectivity < 0.0 || selectivity > 1.0
                    || costPerRow < 0.0) {
                throw new IllegalArgumentException("Invalid filter stats");
            }
        }
    }

    record PlanCost(
            List<String> order,
            double estimatedRowsAfterFirst,
            double estimatedRowsAfterSecond,
            double totalCost) {}

    static PlanCost estimate(
            long inputRows, FilterStats first, FilterStats second) {
        double afterFirst = inputRows * first.selectivity();
        double afterSecond = afterFirst * second.selectivity();

        double cost = inputRows * first.costPerRow()
                + afterFirst * second.costPerRow();

        return new PlanCost(
                List.of(first.name(), second.name()),
                afterFirst,
                afterSecond,
                cost);
    }

    public static void main(String[] args) {
        long inputRows = 1_000_000;
        FilterStats selectiveCheap =
                new FilterStats("status-filter", 0.10, 1.0);
        FilterStats broadExpensive =
                new FilterStats("json-regex-filter", 0.50, 8.0);

        PlanCost planA = estimate(
                inputRows, selectiveCheap, broadExpensive);
        PlanCost planB = estimate(
                inputRows, broadExpensive, selectiveCheap);

        System.out.println("A then B = " + planA);
        System.out.println("B then A = " + planB);

        Map<String, Double> observedPartitionRows = Map.of(
                "P0", 800_000.0,
                "P1", 70_000.0,
                "P2", 70_000.0,
                "P3", 60_000.0);
        double average = observedPartitionRows.values().stream()
                .mapToDouble(Double::doubleValue)
                .average()
                .orElse(0.0);
        double maximum = observedPartitionRows.values().stream()
                .mapToDouble(Double::doubleValue)
                .max()
                .orElse(0.0);

        System.out.println("max/avg skew = " + maximum / average);
    }
}
```

Với các giả định trong ví dụ:

```text
A then B:
  A processes 1,000,000 rows
  B processes   100,000 rows
  estimated cost = 1,800,000 units

B then A:
  B processes 1,000,000 rows
  A processes   500,000 rows
  estimated cost = 8,500,000 units

max/avg partition skew = 3.2
```

### 16.1. Giới hạn của mô hình

- Ví dụ giả định hai filter độc lập và selectivity ổn định.
- `costPerRow` là đơn vị tương đối, không phải millisecond hay CPU cycle đo được.
- Không tính startup cost, vectorization, cache, branch prediction, I/O hoặc parallelism.
- Không tính tương quan giữa predicate; nếu có tương quan, selectivity kết hợp phải được đo/ước lượng khác.
- Ví dụ không thay đổi graph đang chạy; nó chỉ minh họa phép ước lượng.

## 17. Profiling: tìm bottleneck thực tế

Statistics giúp ước lượng số dữ liệu; profiling cho biết runtime đang tốn thời gian và tài nguyên ở đâu.

Một bộ quan sát hữu ích:

| Metric | Cách đọc |
| --- | --- |
| Input/output rows per operator | Phát hiện operator lọc ít hoặc làm tăng fan-out. |
| Bytes in/out | Phát hiện payload lớn và shuffle tốn mạng. |
| CPU time per record | Phân biệt operator tính toán đắt. |
| Wall-clock duration | Bao gồm cả thời gian chờ. |
| Queue depth and age | Nhận biết upstream bị backpressure. |
| State bytes/groups | Đo memory của keyed/window state. |
| Spill bytes | Phát hiện plan vượt memory budget. |
| GC pause/allocation rate | Phát hiện object churn hoặc heap pressure. |
| Per-partition load | Phát hiện skew và hot partition. |
| Retry/failure count | Phân biệt bottleneck với lỗi dependency. |

### 17.1. CPU time và wall-clock time

Một operator có wall-clock duration cao nhưng CPU time thấp có thể đang chờ network, disk hoặc downstream. Tăng worker cho operator đó có thể làm tăng số request in-flight mà không cải thiện throughput.

### 17.2. Throughput và latency

Throughput là số record xử lý trong một đơn vị thời gian. Latency là thời gian một record đi từ đầu tới cuối hoặc từ operator này sang operator khác. Batch lớn có thể tăng throughput nhưng làm latency tăng vì record phải chờ đủ batch.

Nên đo cả p50, p95, p99 và throughput; average latency có thể che mất tail latency do skew.

## 18. Các lỗi tối ưu thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng statistics cũ | Cardinality/selectivity estimate sai. | Refresh theo lịch và khi workload thay đổi. |
| Nhân selectivity các predicate tương quan | Ước lượng output quá thấp hoặc quá cao. | Multi-column stats hoặc runtime sampling. |
| Chỉ đo record count | Bỏ qua byte và cost xử lý khác nhau. | Theo dõi rows, bytes, CPU và state. |
| Pushdown filter không tương đương semantics | Mất event hoặc thay đổi kết quả. | Kiểm tra null, timezone, side effect và state semantics. |
| Chọn broadcast theo row count | Bảng nhiều payload có thể quá lớn. | Dùng byte size sau projection/filter. |
| Join order theo input nhỏ nhất | Intermediate result có thể rất lớn. | Ước lượng output từng join step. |
| Bỏ qua heavy hitter | Một partition thành bottleneck. | Histogram, top-K và skew-aware strategy. |
| Tăng worker để xử lý hot key | Key vẫn dồn vào một owner. | Salting/partial aggregate nếu phép tính cho phép. |
| Tối ưu CPU nhưng bỏ qua network | Shuffle trở thành bottleneck mới. | Cost model đa tài nguyên. |
| Replan quá thường xuyên | Graph dao động và mất ổn định. | Hysteresis, confidence và giới hạn replan. |
| Reorder operator có side effect | Thay đổi hành vi quan sát được. | Chỉ rewrite operator có semantics tương đương. |

## 19. Quy trình tối ưu graph dựa trên thống kê

### Bước 1 — Chụp baseline

Ghi lại throughput, latency p50/p95/p99, CPU, memory, network, state size, queue depth và lỗi. Dùng cùng workload và khoảng thời gian so sánh.

### Bước 2 — Thu thập statistics

Đo row count, byte size, NDV, null fraction, histogram/top-K, selectivity và per-partition distribution. Ghi thời điểm và phạm vi thống kê.

### Bước 3 — Vẽ cardinality flow

Với từng cạnh, ghi số record/byte dự kiến và thực tế. Xác định operator nào giảm mạnh, operator nào tạo fan-out hoặc intermediate lớn.

### Bước 4 — Kiểm tra filter và projection

Đẩy predicate/projection xuống source khi semantics cho phép. Reorder filter rẻ/selective trước operator đắt nếu các phép biến đổi tương đương.

### Bước 5 — Ước lượng join và aggregate

Tính cardinality sau join, số group và state size. Xem xét NDV, key correlation và heavy hitters.

### Bước 6 — Chọn exchange và partition strategy

Dùng key partitioning cho keyed state/join; round-robin cho stateless work; broadcast cho dimension nhỏ. Xét byte, skew, ordering và rescale.

### Bước 7 — Tính cost đa tài nguyên

So sánh CPU, memory, network, disk I/O và latency. Tránh chọn plan chỉ vì một chỉ số tốt hơn.

### Bước 8 — Áp dụng thay đổi từng bước

Mỗi lần thay đổi một yếu tố quan trọng để có thể quy nguyên nhân. Ghi lại plan, config, statistics version và workload.

### Bước 9 — Đo lại và so estimate với actual

Kiểm tra output semantics, record count, duplicate/loss, state, throughput và tail latency. Nếu estimate sai, cập nhật statistics hoặc mô hình cost.

### Bước 10 — Duy trì adaptive policy

Đặt ngưỡng refresh, skew detection, broadcast threshold, replan guard và rollback plan. Tối ưu phải ổn định khi workload thay đổi.

## 20. Bài tập tự đánh giá

**Bài A — Selectivity.** Input có 500.000 record, filter giữ 12%. Ước lượng số record đầu ra?

**Gợi ý:** `500.000 × 0,12 = 60.000` record.

**Bài B — Predicate order.** Filter A có selectivity 0,1 và cost 1 đơn vị/record; filter B có selectivity 0,5 và cost 8 đơn vị/record. Với 1 triệu record, thứ tự nào có cost ước lượng thấp hơn nếu hai predicate độc lập?

**Gợi ý:** A trước B: 1.000.000 × 1 + 100.000 × 8 = 1,8 triệu đơn vị. B trước A: 1.000.000 × 8 + 500.000 × 1 = 8,5 triệu đơn vị.

**Bài C — Join cardinality.** A có 1 triệu row, B có 100.000 row, NDV của key ở cả hai phía là 50.000. Ước lượng equi-join theo giả định uniform/independent?

**Gợi ý:** `(1.000.000 × 100.000) / 50.000 = 2.000.000` cặp. Đây chỉ là ước lượng và có thể sai lớn khi key skew.

**Bài D — Skew.** Bốn partition có tải 800.000, 70.000, 70.000 và 60.000 record. Tính max/avg skew.

**Gợi ý:** Tổng 1 triệu, trung bình 250.000, max/avg = 3,2.

**Bài E — Broadcast.** Dimension sau filter/projection có 20 MB và có 12 worker. Nêu yếu tố cần xét trước khi broadcast.

**Gợi ý:** Network fan-out xấp xỉ 20 MB × 11 bản gửi bổ sung, memory bản sao trên từng worker, update/version consistency và worker chậm.

**Bài F — Hot key.** Một key chiếm 75% event của aggregate sum. Có thể xử lý bằng salting không? Điều kiện gì?

**Gợi ý:** Có thể nếu partial sum kết hợp được và reducer cuối cộng các partial. Không áp dụng cho state cần invariant/ordering tuần tự.

**Bài G — Stale statistics.** Selectivity đo tháng trước là 5%, hiện tại thực tế là 70%. Hậu quả có thể có và cách khắc phục?

**Gợi ý:** Optimizer đánh giá thấp intermediate và chọn sai join/broadcast plan. Refresh stats, so estimate với actual và dùng adaptive optimization.

**Bài H — Filter pushdown.** Vì sao không thể đẩy mọi filter qua mọi stateful operator?

**Gợi ý:** Có thể loại event cần thiết cho state/window hoặc thay đổi side effect, ordering và semantics; chỉ pushdown khi chứng minh tương đương.

## 21. Ghi nhớ

**Tối ưu graph dựa trên ba nhóm dữ liệu: cardinality, selectivity và key distribution.** Cardinality cho biết có bao nhiêu record/nhóm; selectivity cho biết filter giữ lại bao nhiêu; key distribution cho biết tải và state được chia ra sao.

Hãy dùng statistics để ước lượng từng cạnh và intermediate result, đẩy filter/projection sớm khi semantics cho phép, chọn join/exchange theo byte và skew, đồng thời đo CPU, memory, network, queue và latency thực tế. Statistics phải có phạm vi và thời điểm; khi estimate lệch actual, refresh hoặc dùng adaptive optimization. Mọi rewrite cần bảo toàn semantics của graph trước khi được xem là tối ưu.
