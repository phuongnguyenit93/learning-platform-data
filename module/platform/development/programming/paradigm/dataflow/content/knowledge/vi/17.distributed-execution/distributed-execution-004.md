# Shuffle và trao đổi dữ liệu qua mạng

Trong một pipeline dataflow phân tán, các tác vụ có thể chạy trên nhiều worker khác nhau. Khi một bước cần dữ liệu từ nhiều worker trước đó, hệ thống phải **phân vùng lại dữ liệu và chuyển các record tới đúng worker đích**. Quá trình này thường được gọi là **shuffle**. Đây là ranh giới quan trọng giữa các stage vì dữ liệu có thể phải được serialize, ghi ra bộ nhớ/đĩa, truyền qua mạng, nhận ở worker khác rồi sắp xếp hoặc nhóm lại.

Ví dụ, một tập giao dịch được đọc và map song song trên nhiều máy. Nếu cần tính tổng doanh thu theo `customerId`, tất cả giao dịch của cùng một khách hàng phải được đưa tới cùng partition đích để reduce. Những giao dịch này có thể ban đầu nằm rải rác ở nhiều worker, nên hệ thống cần trao đổi dữ liệu qua mạng.

Shuffle thường là một trong các chi phí lớn nhất của xử lý phân tán. Nó tiêu thụ network bandwidth, CPU cho serialization/deserialization, bộ nhớ cho buffer và đĩa cho spill/intermediate data. Nếu partition bị lệch, một worker có thể nhận quá nhiều dữ liệu và trở thành bottleneck dù các worker khác đã hoàn thành.

Bài này thuộc chương **Thực thi phân tán** của module `DATAFLOW_PROGRAMMING`. Chúng ta sẽ tìm hiểu shuffle boundary, map-side partitioning, all-to-all exchange, hash/range partitioning, serialization, skew, spill, backpressure, retry/checkpoint và hiện thực một shuffle nhỏ bằng Java.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một dependency giữa hai stage cần shuffle khi dữ liệu phải đổi partition theo key.
2. Mô tả vòng đời map output, partition block, network fetch và reduce-side merge.
3. Phân biệt hash partitioning, range partitioning và broadcast exchange.
4. Ước lượng chi phí shuffle theo bytes, số partition, số block và fan-out.
5. Nhận diện data skew, hot key, small files và cách giảm tác động.
6. Giải thích serialization, compression, spill-to-disk và map-side combine.
7. Thiết kế backpressure, retry, checkpoint và xử lý duplicate cho network exchange.
8. Hiện thực partition/shuffle/reduce trên một tập dữ liệu mẫu và hiểu giới hạn của mô phỏng local.

## 1. Shuffle là gì?

Shuffle là quá trình **trao đổi và phân phối lại record giữa các partition** để thỏa mãn yêu cầu dữ liệu của bước downstream. Trước shuffle, record thường được phân bố theo cách đọc nguồn hoặc theo partition của upstream. Sau shuffle, các record được nhóm theo partition đích, thường dựa trên key.

```mermaid
flowchart LR
    subgraph M["Map workers"]
        M1["Mapper 1"]
        M2["Mapper 2"]
        M3["Mapper 3"]
    end
    M1 --> S["Shuffle exchange"]
    M2 --> S
    M3 --> S
    S --> R1["Reducer 1: keys A, D"]
    S --> R2["Reducer 2: keys B, E"]
    S --> R3["Reducer 3: keys C, F"]
```

Ví dụ group-by `customerId`: mapper nào đọc record của khách hàng `C42` cũng tính cùng partition đích cho key đó. Vì vậy, mọi record `C42` được chuyển về cùng reducer, nơi có thể tính aggregate cho khách hàng.

### Shuffle thường xuất hiện khi nào?

- `groupByKey` hoặc `reduceByKey`: gom record theo key trên nhiều partition.
- Join hai dataset theo key: các record có cùng join key cần được colocate hoặc trao đổi để ghép.
- Global sort/range sort: record phải được phân phối theo miền giá trị đích.
- Repartition/coalesce có trao đổi dữ liệu: thay đổi cách chia partition trên worker.
- Một số aggregate hoặc window phân tán: state theo key/window phải được chuyển tới partition sở hữu state.

Không phải mọi bước giữa hai actor đều cần shuffle. `map` độc lập trên từng record thường giữ nguyên partition và chỉ tạo **narrow dependency**. Shuffle thường tương ứng với **wide dependency**: một partition downstream có thể cần dữ liệu từ nhiều partition upstream.

### Narrow dependency và wide dependency

| Loại dependency | Quan hệ dữ liệu | Ví dụ | Hệ quả lập lịch |
| --- | --- | --- | --- |
| **Narrow** | Mỗi partition downstream chỉ cần một hoặc một số ít partition upstream xác định | `map`, `filter`, `mapPartitions` | Có thể pipelining trong cùng stage, ít trao đổi mạng. |
| **Wide** | Partition downstream cần dữ liệu từ nhiều partition upstream | `groupByKey`, repartition, join theo key | Thường tạo stage boundary và shuffle exchange. |

Ranh giới stage cho phép runtime hoàn thành các map task, công bố metadata của output rồi mới cho reduce task fetch dữ liệu. Một số engine hỗ trợ pipelined/batched exchange hoặc streaming shuffle, nhưng dependency rộng vẫn cần cơ chế phân phối dữ liệu giữa partition.

## 2. Vòng đời của một shuffle

Một triển khai phổ biến có hai phía: **shuffle write** ở upstream và **shuffle read** ở downstream.

```mermaid
sequenceDiagram
    participant M as Map task
    participant L as Local storage
    participant N as Network
    participant R as Reduce task
    M->>M: Map record thành key/value
    M->>M: Chọn partition đích
    M->>L: Buffer / sort / spill partition blocks
    M->>L: Ghi data và index/metadata
    R->>L: Lấy metadata map outputs
    R->>N: Fetch block từ các map worker
    N-->>R: Trả partition blocks
    R->>R: Merge / sort / group / reduce
```

### Bước 1: Map và partition

Map task đọc input partition, biến đổi record thành cặp key/value hoặc cấu trúc trung gian. Với mỗi output, partitioner xác định reducer/partition đích. Mapper thường có thể tạo dữ liệu cho nhiều reducer.

### Bước 2: Buffer và ghi map output

Runtime gom output theo partition đích. Tùy engine, dữ liệu có thể được buffer trong memory, sort theo partition/key, serialize và ghi thành một hoặc nhiều segment. Khi buffer đầy, dữ liệu có thể được spill ra local disk. Metadata ghi lại vị trí, kích thước và checksum của block.

### Bước 3: Công bố metadata

Khi map task hoàn tất, runtime công bố thông tin về output để reducer biết block nào nằm ở worker nào. Metadata này có thể được lưu trong driver/coordinator, shuffle service hoặc một hệ thống quản lý riêng.

### Bước 4: Fetch qua mạng

Reducer yêu cầu các block thuộc partition của mình từ nhiều map worker. Các block có thể được fetch song song, theo batch, có retry và giới hạn số request đang in-flight. Nếu mapper và reducer ở cùng host, runtime có thể đọc local thay vì truyền qua network.

### Bước 5: Merge và xử lý

Reducer merge các segment, giải nén/deserialise, có thể merge-sort theo key, group các value cùng key rồi thực hiện reduce/aggregate. Kết quả được phát tới stage tiếp theo hoặc sink.

### Map output có thể là intermediate data

Map output thường có thể được tái tạo bằng cách chạy lại map task từ input gốc nếu worker mất dữ liệu cục bộ. Vì vậy, local shuffle file không nhất thiết là dữ liệu bền vững. Nếu runtime dùng remote shuffle service hoặc durable storage, semantics phục hồi sẽ khác; cần xác định rõ thời gian giữ block và cách xử lý khi worker/host mất.

## 3. Chọn partition đích

Partitioner quyết định record thuộc partition downstream nào. Một partitioner tốt cần nhất quán giữa các worker, phân bố tải hợp lý và tương thích với semantics của phép join/group.

### Hash partitioning

Với `P` partition, hash partitioner thường tính:

\[
partition(key)=hash(key)\ mod\ P
\]

Trong code, dùng phép modulo có xử lý số âm, chẳng hạn `Math.floorMod(hash, P)`. Mọi record có cùng key phải cho cùng partition. Vì vậy, hash function và quy tắc chuẩn hóa key phải nhất quán giữa các task, phiên bản ứng dụng và lần chạy cần tương thích.

Ưu điểm của hash partitioning là tính toán nhanh, không cần biết trước phân phối giá trị và thường phân tán key tương đối đều nếu hash tốt. Nhược điểm là không giữ thứ tự toàn cục; các key gần nhau không nhất thiết ở cùng partition.

**Lưu ý khi triển khai phân tán:** không dùng identity hash hoặc hash phụ thuộc địa chỉ object. Với key phức tạp, định nghĩa canonical representation và hash ổn định; nếu đổi thuật toán hash hoặc số partition, record có thể chuyển partition và cần shuffle lại.

### Range partitioning

Range partitioner chia miền key theo các boundary có thứ tự. Ví dụ với key số và ba partition:

```text
P0: key < 100
P1: 100 <= key < 500
P2: key >= 500
```

Ưu điểm là có thể giữ thứ tự giữa các partition và hỗ trợ range query/global sort. Nhược điểm là cần chọn boundary; nếu dữ liệu tập trung ở một vùng, một partition sẽ nhận quá nhiều record. Nhiều engine lấy sample để ước lượng boundary, nhưng sample có thể không phản ánh chính xác dữ liệu thật hoặc thay đổi theo thời gian.

### Broadcast exchange

Nếu một phía của join nhỏ, runtime có thể broadcast toàn bộ dataset nhỏ tới mọi worker xử lý phía lớn, thay vì shuffle cả hai phía theo key. Cách này tránh repartition dữ liệu lớn nhưng nhân bản dữ liệu nhỏ trên nhiều worker và tăng network/memory theo số worker.

```mermaid
flowchart TD
    S["Small table"] --> B["Broadcast to workers"]
    B --> W1["Worker 1 joins local big partition"]
    B --> W2["Worker 2 joins local big partition"]
    B --> W3["Worker 3 joins local big partition"]
    L["Large table partitions"] --> W1
    L --> W2
    L --> W3
```

Broadcast phù hợp khi kích thước phía nhỏ nằm trong memory budget của từng worker và có thể truyền tới các worker trong thời hạn hợp lý. Nếu ước lượng sai, bảng broadcast có thể làm worker hết memory.

### So sánh các chiến lược

| Chiến lược | Mục tiêu | Điểm mạnh | Rủi ro/chi phí |
| --- | --- | --- | --- |
| **Hash partitioning** | Phân phối key theo hash | Đơn giản, phân bố tương đối đều khi hash tốt | Không giữ thứ tự; hot key vẫn skew. |
| **Range partitioning** | Phân phối theo khoảng key | Hỗ trợ sort/range scan | Boundary lệch làm partition không đều. |
| **Broadcast** | Sao chép phía nhỏ tới mọi worker | Tránh shuffle phía lớn | Tăng network và memory theo số worker. |
| **Round-robin** | Phân phối đều record không theo key | Cân bằng số record đơn giản | Không colocate cùng key; không phù hợp trực tiếp cho keyed reduce/join. |

## 4. All-to-all exchange và số lượng block

Giả sử có `M` map task và `R` reduce partition. Trong mô hình shuffle block phổ biến, mỗi mapper có thể tạo tối đa một block cho mỗi reducer. Số block tiềm năng xấp xỉ:

\[
B_{max}=M\times R
\]

Ví dụ `M=200` và `R=100` có thể tạo tới `20.000` block, kể cả nhiều block rất nhỏ hoặc rỗng tùy engine. Vì vậy, tăng số partition không miễn phí: metadata, file/segment count, connection, request scheduling và merge overhead đều có thể tăng.

### Fan-out và fan-in

- **Fan-out:** một map task có thể gửi dữ liệu tới nhiều reduce partition.
- **Fan-in:** một reduce task có thể fetch dữ liệu từ nhiều map task.
- **All-to-all:** về mặt topology, mọi mapper có thể có output cho mọi reducer; thực tế một số block có thể rỗng và runtime có thể gộp/đóng gói nhiều block.

Một reducer phải thu thập block từ nhiều nguồn. Nếu mỗi block quá nhỏ, overhead request/metadata lớn so với payload. Nếu block quá lớn, memory pressure và thời gian retry một block lỗi có thể cao.

### Chọn số partition

Số partition ảnh hưởng song song, kích thước mỗi task và overhead. Không có một con số tối ưu cho mọi workload.

| Số partition quá ít | Số partition quá nhiều |
| --- | --- |
| Ít reducer chạy đồng thời; mỗi partition lớn; dễ spill và tạo straggler. | Nhiều task/block nhỏ; tăng scheduling, metadata và connection overhead. |
| Có thể không tận dụng hết CPU/worker. | Có thể tốn thời gian khởi tạo và merge nhiều segment. |

Khi chọn, xem xét tổng bytes sau map-side combine/compression, số core/worker, memory mỗi task, kích thước block mục tiêu, số key và phân phối skew. Đo runtime thực tế rồi điều chỉnh thay vì chỉ dựa vào số record.

## 5. Serialization và định dạng dữ liệu trung gian

Record trong memory thường là object hoặc cấu trúc native của ngôn ngữ. Để gửi qua network hoặc ghi thành block, runtime phải chuyển chúng thành chuỗi byte (**serialization**). Worker nhận dữ liệu rồi giải mã (**deserialization**) trước khi xử lý.

Một định dạng shuffle cần cân bằng:

- **CPU cost:** encode/decode nhanh hay chậm.
- **Encoded size:** kích thước byte sau serialize.
- **Schema:** kiểu dữ liệu, field, nullability và version.
- **Compatibility:** worker khác phiên bản có đọc được payload không.
- **Memory allocation:** số object tạm và copy phát sinh.
- **Random access/sort:** có hỗ trợ so sánh key, index và đọc theo segment hiệu quả không.

### Row format và columnar format

| Định dạng | Đặc điểm | Trường hợp phù hợp |
| --- | --- | --- |
| **Row-oriented** | Field của một record nằm gần nhau | Shuffle record cần deserialize toàn bộ hoặc xử lý từng record. |
| **Columnar** | Giá trị cùng cột được lưu theo nhóm | Analytics, projection một số cột, compression theo kiểu dữ liệu. |
| **Binary key/value** | Key và value có encoding rõ, có thể sort/index theo key | Group-by, reduce, join và partition exchange. |

Không có định dạng nào luôn nhanh nhất. Nếu downstream chỉ cần `customerId` và `amount`, columnar/projection pushdown có thể tránh chuyển nhiều field không cần thiết. Nếu cần xử lý từng object đầy đủ, row/binary record có thể đơn giản hơn.

### Schema evolution

Nếu producer và consumer deploy khác phiên bản, payload cần có schema ID/version hoặc một hợp đồng tương thích. Thay đổi kiểu field, thêm field bắt buộc hoặc đổi encoding mà không phối hợp có thể khiến reduce task không đọc được map output. Intermediate data tồn tại qua ranh giới stage nên schema phải ổn định ít nhất trong thời gian shuffle còn được sử dụng.

### Compression

Compression giảm bytes qua network và disk nhưng tốn CPU để nén/giải nén. Lợi ích phụ thuộc dữ liệu có lặp, entropy, kích thước block và tốc độ CPU/network. Nén block lớn thường hiệu quả hơn nén từng record nhỏ, nhưng tăng latency trước khi block sẵn sàng và có thể cần thêm memory.

Cần đo cả `bytes_before_compression`, `bytes_after_compression`, CPU time và end-to-end shuffle duration. Compression ratio cao không chắc làm job nhanh hơn nếu CPU đã là bottleneck.

### Bảo vệ dữ liệu trên đường truyền

Trong môi trường nhiều tenant hoặc qua network không tin cậy, cần xác thực peer, phân quyền đọc block và mã hóa transport (ví dụ TLS). Nếu intermediate data có dữ liệu nhạy cảm, cần xác định encryption at rest, thời gian lưu và cleanup trên local disk/remote shuffle storage. Metadata block cũng cần kiểm soát truy cập vì nó tiết lộ vị trí và cấu trúc workload.

## 6. Map-side combine và giảm network traffic

Với phép tổng hợp có tính kết hợp và giao hoán, mapper có thể gộp các giá trị cùng key ngay tại worker trước khi shuffle. Đây là **map-side combine**.

Ví dụ cần tính tổng số lượng theo `productId`. Nếu một mapper đọc 10.000 record nhưng chỉ có 100 product khác nhau, thay vì gửi 10.000 cặp `(productId, quantity)`, mapper có thể gửi tối đa khoảng 100 cặp partial sum cho partition đích.

```mermaid
flowchart LR
    A["Mapper input records"] --> G["Local combine by key"]
    G --> P["Partition partial aggregates"]
    P --> N["Network shuffle"]
    N --> R["Reducer combines partials"]
    R --> O["Final aggregate"]
```

### Điều kiện áp dụng

Map-side combine phù hợp khi phép toán có thể kết hợp theo nhóm và kết quả trung gian có thể được gộp tiếp:

- Sum: cộng các partial sum.
- Count: cộng partial count.
- Min/max: lấy min/max của các partial.
- Average: không lấy trung bình của các average con; cần truyền `(sum,count)` rồi tính `sum/count` ở cuối.

Với phép toán không associative, không thể tùy tiện đổi thứ tự nhóm. Ví dụ phép trừ hoặc phép nối chuỗi có thứ tự có thể cho kết quả khác khi combine theo partition. Cần xác định rõ semantics trước khi bật combiner.

### Combine khác với reduce

Combiner là tối ưu cục bộ; runtime có thể chạy zero, one hoặc nhiều lần tùy engine. Do đó, combiner phải an toàn khi áp dụng lặp và không được phụ thuộc vào việc nó chạy đúng một lần. Reducer cuối vẫn phải hợp nhất mọi partial result từ các mapper.

### Ví dụ average đúng

Giả sử mapper 1 có `[10, 20]`, mapper 2 có `[100]`. Average cục bộ lần lượt là `15` và `100`; trung bình của hai số đó là `57.5`, sai so với average toàn cục `130/3 ≈ 43.33`. Nếu gửi partial `(sum,count)`, ta có `(30,2)` và `(100,1)`; reducer tính `(30+100)/(2+1)` và cho kết quả đúng.

## 7. Data skew và hot key

**Data skew** xảy ra khi dữ liệu hoặc công việc phân bố không đều giữa các partition. Tổng workload có thể vừa phải nhưng một reducer nhận phần lớn dữ liệu, chạy lâu hơn các reducer khác và giữ stage chưa hoàn tất. Partition có một key xuất hiện quá nhiều lần thường được gọi là **hot key**.

Ví dụ, nếu 40% giao dịch có `customerId = UNKNOWN`, hash partitioner sẽ gửi gần như toàn bộ record đó về một reducer. Hash partitioning không tự khắc phục hot key vì cùng key phải được định tuyến nhất quán tới cùng partition để group/reduce đúng.

### Dấu hiệu skew

- Một vài reduce task có input bytes/records lớn hơn nhiều median.
- Một số task hoàn tất nhanh nhưng stage chờ một hoặc hai straggler.
- Spill, GC hoặc peak memory tập trung ở một số worker.
- Thời gian fetch/merge của reducer lệch lớn.
- Một key hoặc một range chiếm tỷ lệ lớn trong phân phối.

### Cách xử lý

| Kỹ thuật | Cách làm | Điều kiện/đánh đổi |
| --- | --- | --- |
| **Salting hot key** | Thêm salt để chia một key nóng thành nhiều sub-key, aggregate một phần rồi gộp lần hai | Cần phép aggregate kết hợp được; output cuối vẫn phải merge partial. |
| **Adaptive partitioning** | Quan sát kích thước thực tế rồi chia/gộp partition hoặc tách skew partition | Cần runtime hỗ trợ và có thể thêm stage/metadata. |
| **Range boundary tuning** | Chọn boundary dựa trên sample/phân phối | Sample lệch hoặc dữ liệu thay đổi có thể làm skew trở lại. |
| **Map-side combine** | Gộp local trước khi gửi | Giảm traffic khi nhiều record cùng key trên một mapper; không loại bỏ hot key nếu partial output vẫn quá lớn. |
| **Broadcast small side** | Broadcast phía nhỏ để tránh shuffle cả hai phía | Chỉ phù hợp nếu phía broadcast vừa memory của từng worker. |
| **Isolate exceptional keys** | Xử lý hot key bằng nhánh riêng | Tăng độ phức tạp và cần bảo đảm merge kết quả đúng. |

### Ví dụ salting cho sum

Thay vì gửi mọi record của key `UNKNOWN` tới một reducer, mapper tạo sub-key `(UNKNOWN, salt)` với salt thuộc một miền hữu hạn. Reducer giai đoạn một tính partial sum theo sub-key; giai đoạn hai bỏ salt và cộng các partial sum theo key gốc.

Không áp dụng salting một cách máy móc cho mọi phép toán. Với average, partial phải là `(sum,count)`; với distinct count, median hoặc aggregate có state phức tạp, cần thuật toán merge phù hợp. Nếu output của giai đoạn hai vẫn quá lớn, bottleneck có thể chỉ chuyển sang stage cuối.

## 8. Spill-to-disk và quản lý memory

Shuffle có thể tạo nhiều intermediate data hơn memory một task có thể giữ. Khi buffer/sort state vượt ngưỡng, runtime thường **spill** một phần dữ liệu ra local disk, sau đó merge các segment khi reduce.

```mermaid
flowchart TD
    I["Incoming map records"] --> B["In-memory shuffle buffer"]
    B --> C{"Memory threshold reached?"}
    C -->|"No"| B
    C -->|"Yes"| S["Sort/encode and spill segment"]
    S --> B
    B --> F["Map task finish"]
    F --> M["Merge spill segments / final output"]
```

Spill giúp xử lý dataset lớn hơn memory nhưng có chi phí:

- Disk write/read và merge I/O.
- Nhiều segment nhỏ làm tăng file handle và merge overhead.
- Deserialize/decompress có thể tạo allocation lớn.
- Local disk đầy hoặc chậm có thể làm task thất bại.
- Spill quá nhiều có thể kéo dài stage và tạo contention với workload khác trên cùng host.

### Giảm memory pressure

1. Dùng map-side combine để giảm số record cần shuffle khi semantics cho phép.
2. Chỉ giữ các field downstream cần; tránh serialize payload lớn không sử dụng.
3. Điều chỉnh số partition và kích thước block theo memory budget.
4. Giới hạn số block fetch đồng thời và số buffer in-flight.
5. Dùng compression phù hợp, đo cả CPU và network.
6. Tránh giữ toàn bộ group trong memory nếu có thể xử lý streaming theo key hoặc spill.
7. Theo dõi local disk capacity và cleanup intermediate data sau khi không còn cần.

### External merge

Nếu map task tạo nhiều run đã sort, reducer có thể merge nhiều run theo thứ tự thay vì nạp toàn bộ vào RAM. Với k run, priority queue có thể chọn phần tử kế tiếp trong `O(log k)` mỗi lần lấy, trong khi chỉ giữ một phần tử đầu của mỗi run. Merge vẫn cần buffer I/O và có thể phải thực hiện nhiều pass nếu số run vượt giới hạn file handle.

## 9. Network fetch, backpressure và flow control

Reducer thường fetch block từ nhiều mapper. Nếu fetch tất cả cùng lúc, network connection, file descriptor, memory buffer và remote worker có thể bị quá tải. Nếu fetch quá tuần tự, bandwidth không được tận dụng và stage kéo dài.

Một shuffle service cần giới hạn:

- **Concurrent fetches:** số request/block fetch đang chạy cùng lúc.
- **In-flight bytes:** tổng bytes đã yêu cầu nhưng chưa được consume/giải phóng.
- **Per-host limit:** tránh một reducer tạo quá nhiều connection tới cùng worker.
- **Retry budget:** số lần retry, backoff và deadline.
- **Buffer capacity:** giới hạn dữ liệu nhận trước khi downstream merge kịp.

```mermaid
flowchart LR
    R["Reducer fetcher"] --> Q["Bounded receive buffers"]
    Q --> D["Merge / deserialize"]
    D --> C["Consumer / aggregate"]
    C -.->|"Demand / free capacity"| R
    Q -.->|"Full: pause fetch"| R
```

Backpressure có thể truyền từ reduce operator ngược về fetcher, rồi giới hạn số request hoặc số bytes đang nhận. Nếu source không thể dừng phát map output, dữ liệu vẫn nằm trên local/remote storage; backpressure giúp kiểm soát lượng dữ liệu đưa vào reducer cùng lúc.

### Tránh head-of-line blocking

Nếu một block lớn hoặc chậm chặn toàn bộ hàng đợi fetch, các block nhỏ khác có thể bị trì hoãn. Một số runtime cho phép fetch song song, ưu tiên block phù hợp hoặc xử lý theo partition/segment. Tuy nhiên, quá nhiều request song song có thể gây contention và tăng memory. Cần đo queue wait, fetch latency, retry và in-flight bytes.

### Timeout và retry

Timeout nên phân biệt lỗi tạm thời với worker đã mất. Retry cần backoff có jitter và giới hạn tổng thời gian; nếu retry mọi block vô hạn, stage có thể treo mãi hoặc làm worker còn sống quá tải. Khi map output cục bộ bị mất cùng worker, runtime có thể chạy lại map task từ input đã checkpoint hoặc nguồn bền vững.

## 10. Reliability: retry, recompute và checkpoint

Shuffle tạo intermediate data nằm giữa các stage. Nếu worker tạo map output bị lỗi trước khi output được bảo vệ bền vững, reducer có thể không fetch được block. Runtime cần biết block thuộc map task attempt nào, worker nào đang giữ nó và có thể tái tạo bằng cách nào.

### Task retry và speculative execution

- **Map task retry:** chạy lại map task từ input partition để tạo lại block bị mất hoặc task thất bại.
- **Reduce task retry:** fetch lại block và thực hiện lại reduce partition; cần bảo đảm output của attempt cũ không bị ghi trùng vào sink.
- **Speculative execution:** chạy thêm attempt cho task chậm; coordinator chọn một attempt hợp lệ làm output chính thức và loại output của attempt thua.

Task có thể chạy nhiều lần, vì vậy side effect trong map/reduce phải được kiểm soát. Tốt nhất map/reduce chỉ tạo intermediate result xác định; việc commit ra hệ thống ngoài nên có transaction, idempotency key hoặc commit protocol.

### Block identity và metadata

Một block shuffle thường cần metadata đủ để định vị và xác minh, ví dụ:

```text
ShuffleBlockId(
    shuffleId,
    mapPartitionId,
    mapAttemptId,
    reducePartitionId,
    segmentIndex
)
```

Metadata có thể chứa host/endpoint, file/offset, compressed size, uncompressed size, checksum, schema/codec version và trạng thái commit. Nếu map task retry, attempt ID giúp phân biệt output cũ và output mới. Reducer chỉ nên fetch output đã được coordinator công nhận.

### Checkpoint và durable shuffle

Có hai hướng phổ biến:

| Cách lưu intermediate | Khi worker mất | Đánh đổi |
| --- | --- | --- |
| **Local disk của worker** | Có thể phải chạy lại map task để tạo block | Đơn giản, tận dụng disk cục bộ; phụ thuộc worker/host. |
| **Remote/durable shuffle storage** | Reducer có thể fetch lại từ dịch vụ lưu trữ còn sống | Tăng độ bền và giảm recompute; thêm network hop, storage cost và dịch vụ vận hành. |

Checkpoint input/state và shuffle metadata phải nhất quán. Lưu offset đã commit nhưng không lưu state tương ứng có thể làm mất dữ liệu; lưu state nhưng phát lại offset cũ có thể xử lý trùng. Với streaming shuffle, cần xác định checkpoint barrier bao phủ cả data in-flight và trạng thái exchange như thế nào.

### Exactly-once cần được hiểu ở đâu?

Shuffle nội bộ có thể đảm bảo một partition output được commit theo attempt được chọn, nhưng điều đó không tự bảo đảm side effect ở database, API hoặc message broker là exactly-once. Nếu reduce task retry sau khi đã ghi sink, thao tác ghi phải idempotent hoặc nằm trong transaction gắn với checkpoint/commit protocol.

## 11. Ví dụ Java 17: mô phỏng hash shuffle

Ví dụ sau mô phỏng ba map worker tạo record bán hàng, partition theo `customerId`, rồi ba reducer nhận các record thuộc partition của mình và tính tổng doanh thu. Mỗi mapper tạo output cho từng partition đích; bước `exchange` gom các block cùng partition từ mọi mapper.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class ShuffleSimulationDemo {
    record Sale(String customerId, long amount) {}
    record KeyValue(String key, long value) {}

    static int partitionFor(String key, int partitionCount) {
        if (partitionCount <= 0) throw new IllegalArgumentException("partitionCount");
        return Math.floorMod(key.hashCode(), partitionCount);
    }

    static Map<Integer, List<KeyValue>> mapAndPartition(
            List<Sale> input, int partitionCount) {
        Map<Integer, List<KeyValue>> output = new HashMap<>();
        for (int p = 0; p < partitionCount; p++) {
            output.put(p, new ArrayList<>());
        }

        for (Sale sale : input) {
            int target = partitionFor(sale.customerId(), partitionCount);
            output.get(target).add(new KeyValue(sale.customerId(), sale.amount()));
        }
        return output;
    }

    static Map<String, Long> reducePartition(List<KeyValue> records) {
        Map<String, Long> totals = new HashMap<>();
        for (KeyValue record : records) {
            totals.merge(record.key(), record.value(), Math::addExact);
        }
        return totals;
    }

    public static void main(String[] args) {
        int reducers = 3;

        // Mỗi list đại diện input partition của một map worker.
        List<List<Sale>> mapInputs = List.of(
                List.of(new Sale("C1", 100), new Sale("C2", 50)),
                List.of(new Sale("C1", 75), new Sale("C3", 80)),
                List.of(new Sale("C2", 25), new Sale("C3", 20), new Sale("C1", 25))
        );

        List<Map<Integer, List<KeyValue>>> mapOutputs = new ArrayList<>();
        for (List<Sale> input : mapInputs) {
            mapOutputs.add(mapAndPartition(input, reducers));
        }

        // Shuffle exchange: reducer p fetch block p từ mọi map worker.
        for (int reducer = 0; reducer < reducers; reducer++) {
            List<KeyValue> received = new ArrayList<>();
            for (Map<Integer, List<KeyValue>> mapOutput : mapOutputs) {
                received.addAll(mapOutput.get(reducer));
            }

            Map<String, Long> result = reducePartition(received);
            System.out.println("reducer-" + reducer + " -> " + result);
        }
    }
}
```

Kết quả có tổng theo khách hàng `C1=200`, `C2=75`, `C3=100`. Mọi record cùng customer được gửi tới cùng reducer vì partitioner dùng cùng hàm hash và số partition.

### Mô phỏng này chưa làm gì?

- Không serialize dữ liệu thành byte và không truyền qua socket/network.
- Không có compression, block index, checksum, retry hoặc worker failure.
- Các map output vẫn nằm trong memory của một process.
- `String.hashCode()` phù hợp cho ví dụ cùng runtime Java; hệ thống đa ngôn ngữ cần canonical key encoding và hash contract ổn định.
- Không xử lý hot key hoặc adaptive partitioning.

Mục tiêu của ví dụ là làm rõ bước định tuyến: **map tạo key/value → partitioner chọn reducer → exchange gom block → reducer group/aggregate**.

## 12. Push exchange, pull exchange và shuffle service

Dữ liệu có thể được chuyển qua network theo nhiều mô hình. Khác biệt chính là bên nào chủ động gửi, bên nào yêu cầu block và ai quản lý intermediate storage.

| Mô hình | Cách hoạt động | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **Push-based** | Mapper đẩy block tới reducer hoặc exchange service ngay khi tạo | Có thể giảm thời gian chờ fetch sau map stage; phù hợp pipeline streaming exchange. | Reducer có thể bị quá tải nếu upstream push nhanh; cần flow control và buffer. |
| **Pull-based** | Reducer yêu cầu block từ mapper khi sẵn sàng xử lý | Reducer điều tiết fetch theo capacity; dễ giới hạn in-flight data. | Nhiều request/metadata; reducer có thể chờ map output hoàn tất. |
| **Hybrid** | Mapper ghi block vào storage/service; reducer pull theo batch hoặc service push notification | Tách lưu trữ khỏi worker và cân bằng fetch. | Thêm thành phần vận hành và failure mode. |

### Direct worker exchange

Mapper giữ map output trên local disk và reducer fetch trực tiếp từ worker. Cách này tận dụng tài nguyên worker, nhưng reducer phụ thuộc worker còn sống và network endpoint phải truy cập được. Nếu worker bị terminate hoặc disk lỗi, runtime cần recompute hoặc dùng replica.

### Remote shuffle service

Một shuffle service chuyên dụng nhận và lưu intermediate block ngoài vòng đời compute worker. Compute worker có thể restart mà block vẫn tồn tại trong thời gian retention. Mô hình này giảm phụ thuộc local disk/worker nhưng thêm network hop, storage quota, service availability và chi phí vận hành. Cần định nghĩa block ownership, replication, cleanup và authorization.

### Chọn mô hình theo workload

- Batch lớn, map stage hoàn tất trước reduce: pull-based fetch từ local/remote shuffle storage thường dễ kiểm soát.
- Streaming/low-latency exchange: push hoặc hybrid có thể phát block sớm, nhưng phải có backpressure.
- Worker ephemeral hoặc autoscaling thường xuyên: remote shuffle service có thể giúp tách compute lifecycle khỏi intermediate data.
- Mạng liên vùng hoặc nhiều tenant: cần giới hạn bandwidth, quota và placement để tránh một job chiếm toàn bộ network.


## 13. Ước lượng chi phí shuffle

Một mô hình chi phí đơn giản có thể tách:

\[
T_{shuffle} \approx T_{serialize} + T_{write} + T_{network} + T_{fetch} + T_{merge} + T_{spill}
\]

Các thành phần có thể chồng lấn khi pipeline bất đồng bộ, vì vậy công thức là khung phân tích chứ không phải phép cộng chính xác trong mọi runtime.

Nếu có `D` bytes intermediate sau compression và network hiệu dụng là `BW`, lower bound lý tưởng cho thời gian truyền là:

\[
T_{network} \ge \frac{D}{BW}
\]

Ví dụ, truyền 120 GB qua network hiệu dụng 2 GB/s có lower bound khoảng 60 giây, chưa tính contention, protocol overhead, retry, disk I/O và thời gian serialize/deserialize. Nếu map-side combine giảm dữ liệu xuống 30 GB, lower bound còn khoảng 15 giây ở cùng bandwidth.

### Bytes nội bộ và bytes qua mạng

Không phải mọi map output đều phải đi qua network: block cùng host với reducer có thể đọc local, tùy scheduler/runtime. Ngược lại, replication hoặc remote shuffle service có thể làm số bytes truyền/storage lớn hơn payload logic. Khi đo, phân biệt:

- Logical output bytes trước serialization.
- Serialized bytes trước compression.
- Compressed shuffle bytes.
- Remote bytes fetched qua network.
- Local bytes read.
- Spill bytes đọc/ghi trên disk.

Đừng dùng một chỉ số `shuffle bytes` mà không biết nó đo ở lớp nào; so sánh job hoặc framework khác nhau có thể sai nếu định nghĩa metric khác nhau.

## 14. Quan sát và chẩn đoán shuffle

Các metric thường hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| `shuffle_write_bytes{stage}` | Bytes map output được ghi. |
| `shuffle_read_remote_bytes{stage}` | Bytes reducer fetch qua network. |
| `shuffle_read_local_bytes{stage}` | Bytes đọc local. |
| `shuffle_blocks_total{stage}` | Số block/segment được tạo hoặc fetch. |
| `shuffle_fetch_wait_seconds{stage}` | Thời gian reducer chờ fetch block. |
| `shuffle_spill_bytes{stage}` | Bytes spill ra disk. |
| `shuffle_compression_ratio{stage}` | Tỷ lệ compressed/uncompressed theo định nghĩa metric. |
| `shuffle_partition_records{partition}` | Số record từng partition để phát hiện skew. |
| `shuffle_retry_total{stage,reason}` | Số lần retry fetch/task. |
| `shuffle_in_flight_bytes{worker}` | Bytes đang truyền/được buffer. |

### Đọc triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Map stage nhanh, reduce stage chậm | Network fetch, skew, merge hoặc spill | Remote bytes, fetch wait, partition size và spill. |
| Một reducer chậm vượt trội | Hot key hoặc range boundary lệch | Phân phối key và bytes/records theo partition. |
| Nhiều block nhỏ | Partition count quá cao hoặc map output phân mảnh | Block count, task count và metadata overhead. |
| Network cao nhưng CPU thấp | Payload lớn, compression thấp hoặc fan-out lớn | Compressed bytes, codec và map-side combine. |
| CPU cao nhưng network thấp | Serialization, compression hoặc merge CPU-bound | CPU profile, allocation và codec cost. |
| Fetch retry tăng | Worker/network/storage không ổn định | Timeout, endpoint health, disk và retry reason. |
| Spill lớn và GC tăng | Memory buffer/sort state vượt budget | Task memory, partition size, concurrency và record width. |

Giữ label metrics ở stage, worker pool và nhóm nguyên nhân hữu hạn. Không gắn `customerId`, `recordId` hoặc block ID riêng lẻ làm label vì cardinality có thể tăng theo dữ liệu.

## 15. Quy trình thiết kế một shuffle stage

Trước khi đưa shuffle vào pipeline, có thể đi theo các bước:

1. **Xác định dependency:** downstream cần group/join/sort theo key nào; có thật sự cần repartition không?
2. **Chọn partitioner:** hash cho phân bố key, range cho thứ tự/khoảng, broadcast nếu một phía nhỏ.
3. **Chọn số partition:** dựa trên bytes sau combine/compression, memory, worker/core, block size và overhead.
4. **Giảm dữ liệu trước shuffle:** projection, filter, map-side combine hoặc pre-aggregation nếu semantics cho phép.
5. **Chọn encoding/codec:** schema tương thích, serialization hiệu quả và compression cân bằng CPU/network.
6. **Đặt giới hạn:** in-flight bytes, concurrent fetch, per-host connections, buffer và spill budget.
7. **Thiết kế skew strategy:** đo key distribution; quyết định salting, adaptive partitioning hoặc nhánh xử lý hot key.
8. **Xác định recovery:** map output tái tạo hay durable; task retry, attempt commit, checkpoint và sink idempotency.
9. **Đo end-to-end:** remote bytes, fetch wait, spill, partition skew, reducer duration và network saturation.

### Khi nào nên tránh shuffle?

- Nếu downstream chỉ cần biến đổi độc lập từng record, giữ partition hiện tại và dùng narrow transformation.
- Nếu chỉ cần tổng hợp cục bộ rồi tổng hợp tiếp, dùng map-side combine để giảm bytes.
- Nếu một phía join nhỏ và vừa memory, cân nhắc broadcast.
- Nếu chỉ cần top-k, dùng thuật toán top-k thay vì global sort toàn bộ dữ liệu.
- Nếu cần giữ partitioning theo key cho nhiều phép toán tiếp theo, tái sử dụng partitioner khi semantics và số partition còn phù hợp.

Tránh shuffle không phải mục tiêu tuyệt đối. Một shuffle có chủ đích có thể cân bằng dữ liệu tốt hơn và làm nhiều phép downstream hiệu quả hơn. Quyết định cần dựa trên tổng chi phí của cả graph, không chỉ một stage.

## 16. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng partitioner khác nhau ở hai phía join | Cùng key rơi vào partition khác, join bỏ sót match hoặc cần shuffle lại | Dùng cùng partitioning contract, key normalization và partition count. |
| Dùng hash không ổn định giữa worker/ngôn ngữ | Record cùng key bị định tuyến không nhất quán | Canonical encoding và hash algorithm có version. |
| Chọn quá ít partition | Task lớn, spill, ít parallelism và straggler | Tăng partition hoặc adaptive split theo bytes thực tế. |
| Chọn quá nhiều partition | Block nhỏ, metadata và scheduling overhead tăng | Điều chỉnh theo kích thước dữ liệu và target block size. |
| Không xử lý hot key | Một reducer nhận phần lớn dữ liệu | Salting, two-stage aggregate hoặc skew-aware join. |
| Combine average bằng average cục bộ | Kết quả sai khi số record mỗi mapper khác nhau | Combine `(sum,count)` rồi tính average ở reducer cuối. |
| Buffer/fetch không giới hạn | OOM, connection exhaustion hoặc network congestion | Bounded buffer, in-flight byte limit và backpressure. |
| Retry ghi sink không idempotent | Kết quả duplicate khi reduce attempt chạy lại | Commit protocol, transaction hoặc idempotency key. |
| Xóa intermediate block quá sớm | Reducer/retry không fetch được dữ liệu | Quản lý retention theo stage completion/checkpoint. |
| Chỉ nhìn tổng shuffle bytes | Bỏ sót skew hoặc một partition straggler | Xem phân phối bytes/records, p50/p95/max và task duration. |

## 17. Bài tập tự kiểm tra

**Câu 1.** Vì sao `groupByKey` hoặc join theo key thường tạo wide dependency và shuffle?

**Đáp án:** Record cùng key có thể nằm ở nhiều upstream partition. Chúng phải được chuyển tới partition đích chung để group/join, nên một downstream partition cần dữ liệu từ nhiều upstream partition.

**Câu 2.** Có 120 map task và 80 reduce partition. Trong mô hình mỗi mapper tạo tối đa một block cho mỗi reducer, số block tiềm năng là bao nhiêu?

**Đáp án:** `120 × 80 = 9.600` block, chưa tính block rỗng hoặc việc runtime gộp nhiều block thành segment.

**Câu 3.** Khi nào hash partitioning vẫn bị skew dù hash function phân bố tốt?

**Đáp án:** Khi một key xuất hiện với tần suất rất lớn. Tất cả record của cùng key vẫn phải tới cùng partition để keyed aggregation/join đúng; hash tốt không chia một key thành nhiều reducer.

**Câu 4.** Hai mapper có average lần lượt là 10 và 100. Có thể lấy trung bình `(10+100)/2` làm average toàn cục không?

**Đáp án:** Không nếu số record của hai mapper khác nhau. Cần combine `(sum,count)` rồi tính tổng sum chia tổng count.

**Câu 5.** Vì sao tăng số reducer có thể làm shuffle chậm hơn?

**Đáp án:** Số block tiềm năng `M×R`, metadata, request và task scheduling có thể tăng; nhiều partition quá nhỏ tạo overhead lớn hơn payload.

**Câu 6.** Map output trên local disk bị mất cùng worker. Runtime có thể làm gì?

**Đáp án:** Nếu input và computation có thể replay, chạy lại map task để tái tạo block; hoặc fetch từ remote/durable shuffle storage nếu runtime đã lưu bản bền vững.

**Câu 7.** Reducer nhận dữ liệu nhanh hơn khả năng merge. Cần giới hạn điều gì?

**Đáp án:** Concurrent fetches, in-flight bytes, per-host connections và receive buffer; dùng backpressure để tạm dừng fetch khi downstream không có capacity.

**Câu 8.** Cùng key có thể được hash ở hai worker bằng `hashCode()` của object tự định nghĩa. Điều kiện nào phải bảo đảm?

**Đáp án:** `equals` và `hashCode` nhất quán, key không thay đổi sau khi hash, và implementation/encoding phải ổn định giữa worker. Hệ đa ngôn ngữ nên dùng canonical encoding và hash contract chung.

## Ghi nhớ

- **Shuffle** phân phối lại record giữa partition để đáp ứng group, join, sort hoặc state ownership ở downstream.
- **Wide dependency** thường tạo stage boundary và network exchange; narrow transformation thường có thể giữ partition và pipeline.
- **Partitioner** phải nhất quán; hash phân bố key, range giữ miền thứ tự, broadcast phù hợp khi một phía nhỏ.
- **All-to-all** có số block tiềm năng xấp xỉ `M × R`; partition quá nhiều cũng có chi phí metadata và scheduling.
- **Serialization, compression, spill và map-side combine** quyết định CPU, disk và network cost; combine chỉ đúng khi semantics phép gộp cho phép.
- **Data skew/hot key** có thể làm một reducer trở thành bottleneck; hash partitioning không tự chia cùng một key nóng.
- **Backpressure** cần giới hạn fetch, in-flight bytes và buffer để bảo vệ reducer/worker.
- **Retry/checkpoint** phải phối hợp block metadata, task attempt và sink idempotency; local map output có thể cần recompute khi worker mất.
- **Đo phân phối theo partition** quan trọng hơn chỉ nhìn tổng bytes: cần xem skew, fetch wait, spill và task duration.

Khi thiết kế trao đổi dữ liệu qua mạng, hãy xác định **record cần tới worker nào, partitioner có ổn định không, bao nhiêu bytes sẽ di chuyển và hệ thống điều tiết/recover ra sao**. Nếu tối ưu từ map-side combine tới reducer fetch và sink commit như một luồng thống nhất, shuffle sẽ dễ dự đoán hơn về hiệu năng, độ tin cậy và chi phí.
