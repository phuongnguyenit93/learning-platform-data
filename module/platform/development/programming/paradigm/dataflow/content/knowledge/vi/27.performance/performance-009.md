# Ảnh hưởng của checkpoint và lưu trạng thái đến hiệu năng

## 1. Checkpoint là gì và vì sao ảnh hưởng hiệu năng?

Một dataflow job thường chạy liên tục trên dữ liệu đến từ broker, file, database hoặc API. Operator có thể giữ state theo key, window, aggregate, timer hoặc tiến độ xử lý. Nếu process hoặc worker dừng đột ngột, runtime cần biết trạng thái nào đã được lưu và source cần đọc tiếp từ vị trí nào.

**Checkpoint** là một điểm khôi phục nhất quán của job tại một ranh giới xử lý. Nó thường bao gồm operator state, source position và metadata cần thiết để tiếp tục graph. Khi checkpoint hoàn tất, runtime có thể dùng nó để phục hồi sau lỗi theo semantics mà hệ thống hỗ trợ.

Checkpoint có chi phí:

- tạo snapshot state và source position;
- serialize dữ liệu;
- ghi dữ liệu vào storage;
- đồng bộ hoặc căn chỉnh barrier giữa các input;
- cạnh tranh CPU, memory, disk và network với workload chính;
- tạo metadata và commit checkpoint;
- restore state và replay dữ liệu khi recovery.

Checkpoint quá thường xuyên có thể làm giảm throughput và tăng latency. Checkpoint quá thưa có thể giảm overhead trong lúc chạy nhưng kéo dài recovery và làm tăng lượng dữ liệu phải replay. Tối ưu cần cân bằng hiệu năng bình thường với mục tiêu RTO/RPO.

```mermaid
flowchart TD
    S["Source + offsets"] --> G["Dataflow graph"]
    G --> O["Operator state"]
    G --> K["Sink / commit"]
    G --> B["Checkpoint barrier"]
    B --> C["Capture consistent state"]
    C --> Z["Serialize / snapshot"]
    Z --> R["Remote or durable storage"]
    R --> F["Checkpoint complete"]
    F --> X["Recovery point"]
```

Bài học thuộc chương **Hiệu năng** của module **DATAFLOW_PROGRAMMING**. Module học mô hình lập trình dataflow, nơi tác vụ thực thi theo luồng dữ liệu và quan hệ phụ thuộc được biểu diễn bằng đồ thị; đồng thời học pipeline, lập lịch, backpressure, xử lý phân tán và hiện thực bằng CompletableFuture hoặc Reactive Streams. Bài này tập trung vào tác động của checkpoint và state storage tới throughput, latency, resource usage và recovery.

Sau bài học, bạn có thể:

- Mô tả vòng đời checkpoint và ranh giới nhất quán giữa state với source position.
- Phân biệt snapshot đồng bộ, snapshot bất đồng bộ và incremental checkpoint.
- Hiểu state backend, serialization, snapshot size và storage I/O.
- Phân tích barrier alignment, backpressure và in-flight data.
- Chọn checkpoint interval theo overhead, recovery time và RPO.
- Đọc checkpoint duration, size, alignment time, failure rate và restore metrics.
- Tối ưu state size, key distribution, TTL, compaction và concurrency.
- Đánh giá ảnh hưởng tới sink transaction và exactly-once semantics.

## 2. Checkpoint lifecycle

Một checkpoint thường đi qua nhiều giai đoạn. Tên và cách triển khai khác nhau theo runtime, nhưng mô hình chung gồm:

1. **Trigger:** coordinator yêu cầu tạo checkpoint theo interval hoặc lệnh vận hành.
2. **Barrier injection:** source phát checkpoint barrier cùng source position.
3. **Barrier propagation:** barrier đi qua graph tới các operator downstream.
4. **Alignment/capture:** operator chụp state tại một ranh giới nhất quán.
5. **Snapshot:** state được serialize hoặc tham chiếu tới các file/state segment.
6. **Persistence:** dữ liệu được ghi vào storage bền vững.
7. **Acknowledgement:** task xác nhận snapshot phần của mình đã sẵn sàng.
8. **Completion:** coordinator xác nhận checkpoint hoàn tất và commit metadata/transaction liên quan.

### 2.1. Checkpoint chưa hoàn tất không phải recovery point

Một snapshot có thể đã ghi một phần nhưng chưa được coordinator xác nhận hoàn tất. Runtime không được xem nó là checkpoint hợp lệ để restore nếu protocol yêu cầu tất cả task và metadata phải hoàn thành.

Nếu một task fail trong lúc checkpoint, checkpoint có thể bị abort. Hãy theo dõi cả số lần trigger, số lần complete, số lần abort và nguyên nhân.

### 2.2. Source position và operator state phải nhất quán

Giả sử source đã đọc tới offset 500 và operator state đã áp dụng event tới 499. Checkpoint cần lưu source position và state phản ánh cùng một consistent cut. Nếu lưu offset 500 nhưng state chỉ gồm tới 498, event 499 có thể bị bỏ qua. Nếu state đã gồm event 500 nhưng offset lại khiến event 500 được đọc lại, operator có thể áp dụng trùng.

### 2.3. Sink transaction

Với sink tích hợp checkpoint transaction, output có thể được prepare trong lúc checkpoint và chỉ commit khi checkpoint hoàn tất. Cơ chế này giúp phối hợp state/source với sink trong phạm vi protocol. Nó có thể làm tăng commit latency, transaction duration và tài nguyên cần giữ.

### 2.4. Checkpoint và savepoint

Checkpoint thường được runtime tạo tự động để recovery và có retention/lifecycle do job quản lý. Savepoint thường là snapshot do người vận hành chủ động tạo để nâng cấp, di chuyển hoặc thay đổi job. Savepoint có thể yêu cầu tính portable và giữ lâu hơn, do đó chi phí lưu trữ và thao tác khác checkpoint thường.

## 3. Các thành phần tạo nên chi phí checkpoint

Không nên coi checkpoint duration là một con số duy nhất. Hãy phân rã:

| Thành phần | Công việc | Tác động hiệu năng |
|---|---|---|
| Trigger/scheduling | Điều phối checkpoint | Coordinator CPU, metadata |
| Barrier alignment | Chờ barrier từ các input | Input bị block, latency tăng |
| Synchronous snapshot | Chụp/freeze state nhất quán | Pause hoặc lock ngắn trên task |
| Serialization | Mã hóa state thành bytes/segments | CPU và allocation |
| Snapshot upload | Ghi local/remote storage | Disk/network bandwidth |
| Incremental diff | Xác định state mới/changed files | Metadata, reference tracking |
| Acknowledgement | Task báo hoàn tất | Network và coordinator load |
| Commit | Hoàn tất checkpoint/sink transaction | Commit latency, transaction resources |
| Cleanup | Xóa snapshot hết hạn | Storage I/O và metadata churn |

### 3.1. Duration không đồng nghĩa pause time

Một checkpoint kéo dài 20 giây không nhất thiết làm operator ngừng xử lý 20 giây. Với asynchronous snapshot, task có thể tiếp tục xử lý sau pha capture ngắn trong khi dữ liệu được upload ở background. Tuy vậy, upload vẫn cạnh tranh CPU, memory, disk và network với workload chính.

### 3.2. Checkpoint size và checkpoint duration

Snapshot lớn thường cần nhiều thời gian serialize và ghi hơn, nhưng quan hệ không luôn tuyến tính. Incremental snapshot, compression, parallel upload, storage latency và cache có thể làm thay đổi thời gian.

### 3.3. Tail latency

Một partition có state lớn hoặc storage chậm có thể quyết định thời điểm checkpoint hoàn tất toàn job. Average task duration có thể che giấu task chậm nhất. Theo dõi p95/p99 và max theo operator/partition.

## 4. Synchronous và asynchronous snapshot

Snapshot có thể chia thành pha đồng bộ để tạo consistent view và pha bất đồng bộ để serialize/upload dữ liệu.

### 4.1. Synchronous phase

Trong pha đồng bộ, runtime có thể:

- chặn xử lý ngắn để chụp state;
- freeze/copy cấu trúc state;
- tạo immutable handle hoặc snapshot view;
- ghi nhận source position, timer và metadata;
- thiết lập ranh giới để các update tiếp theo không làm thay đổi snapshot.

Pha này cần ngắn vì nó ảnh hưởng trực tiếp tới processing latency.

### 4.2. Asynchronous phase

Sau khi có snapshot view nhất quán, runtime có thể serialize và upload ở background. Điều này giảm thời gian operator phải dừng, nhưng có thể:

- tăng memory do giữ cả state đang chạy và snapshot;
- tăng CPU cho serialization/compression;
- chiếm disk/network bandwidth;
- tăng GC pressure;
- cạnh tranh với workload chính và các checkpoint khác.

### 4.3. Copy-on-write và snapshot isolation

Một số state backend dùng copy-on-write, immutable structure hoặc versioned pages để snapshot trong khi state tiếp tục thay đổi. Cơ chế này giảm pause nhưng có chi phí quản lý version, copy page và giữ dữ liệu cũ tới khi snapshot hoàn tất.

Nếu snapshot chỉ giữ reference tới mutable object đang được operator sửa, snapshot có thể không nhất quán. Backend phải bảo đảm snapshot isolation theo contract.

### 4.4. Khi asynchronous snapshot không giúp

Nếu bottleneck nằm ở CPU serialization hoặc remote storage bandwidth, chuyển upload sang background chỉ chuyển vị trí cạnh tranh tài nguyên. Nếu state capture phải copy một lượng dữ liệu lớn trong synchronous phase, pause vẫn có thể dài.

## 5. State backend và cách lưu trữ

State backend quyết định state được giữ ở đâu, tổ chức ra sao và snapshot như thế nào.

| Kiểu lưu trữ | Điểm mạnh | Chi phí/rủi ro |
|---|---|---|
| In-memory state | Truy cập nhanh, ít I/O khi xử lý | Memory pressure, snapshot vẫn phải persist nếu cần recovery |
| Embedded key-value store | Hỗ trợ state lớn hơn heap, keyed lookup | Serialization, compaction, disk I/O và native memory |
| Remote state service | Chia sẻ/scale storage độc lập | Network latency, quota, dependency availability |
| Local disk + remote checkpoint | Local access nhanh, remote durability | Local restore có giới hạn node; upload checkpoint vẫn tốn I/O |
| Object storage snapshot | Retention và durability phù hợp snapshot dài hạn | Upload/list/metadata latency, request cost |

### 5.1. Heap và garbage collection

State nằm trong heap có thể làm heap lớn, tăng allocation và thời gian GC. Snapshot copy có thể tạo allocation burst. Nếu GC pause tăng cùng checkpoint, cần phân biệt pause do capture/copy với pause do garbage collection.

### 5.2. Off-heap và embedded storage

Off-heap hoặc embedded key-value store giảm áp lực heap nhưng vẫn dùng RAM, page cache, native memory và disk. Không nên kết luận state backend không gây memory pressure chỉ vì heap nhỏ.

### 5.3. Remote state

Remote state có thể giảm nhu cầu local storage nhưng mỗi lookup/update có thể đi qua network. Nếu operator thực hiện nhiều access nhỏ, network round trip có thể trở thành bottleneck. Batch, cache và locality có thể quan trọng hơn tăng checkpoint interval.

### 5.4. State backend phải phù hợp access pattern

Keyed lookup, append-only event state, window aggregate và large map có đặc điểm khác nhau. Chọn backend dựa trên read/write pattern, state size, snapshot mechanism, latency SLO và recovery requirement.

## 6. State size, cardinality và state growth

Chi phí checkpoint tăng khi lượng state cần snapshot tăng. State có thể lớn vì:

- số lượng key/cardinality tăng;
- mỗi key giữ nhiều field hoặc collection lớn;
- window giữ dữ liệu quá lâu;
- timer không được cleanup;
- cache/state không có TTL;
- duplicate key hoặc stale entry không được xóa;
- một hot key tích lũy state lớn;
- serializer lưu payload dư thừa.

### 6.1. State bytes quan trọng hơn key count đơn thuần

Hai partition có cùng 100.000 key nhưng state size khác nhau nếu mỗi key giữ số lượng item khác nhau. Theo dõi key count, serialized bytes, native bytes, state entry count và snapshot size.

### 6.2. State growth rate

Đo tốc độ tăng state:

\[
StateGrowthRate=\frac{StateBytes(t_2)-StateBytes(t_1)}{t_2-t_1}
\]

Nếu state tăng đều không giới hạn, checkpoint sẽ ngày càng lớn và recovery chậm dần. Dự báo thời điểm vượt memory/storage budget thay vì chỉ xử lý khi checkpoint timeout.

### 6.3. TTL và cleanup

TTL giúp xóa state hết hạn nhưng cleanup có thể tạo burst I/O hoặc CPU. Một số backend lazy cleanup khi key được truy cập; backend khác scan/compact theo batch. Chọn TTL theo semantics dữ liệu và theo dõi cleanup backlog.

### 6.4. Window và timer state

Window dài hơn hoặc allowed lateness lớn hơn thường giữ state lâu hơn. Timer count tăng có thể làm checkpoint lớn và restore tốn thời gian. Kiểm tra window cleanup, watermark progress và timer cancellation.

## 7. Serialization và schema ảnh hưởng hiệu năng

Checkpoint thường phải serialize state hoặc metadata để lưu bền và phục hồi.

Các yếu tố:

- kích thước payload;
- tốc độ serializer;
- object graph và số lượng object nhỏ;
- compression ratio và CPU cost;
- schema/version metadata;
- allocation và temporary buffer;
- compatibility khi restore.

### 7.1. Serializer hiệu quả

Ưu tiên representation gọn, tránh serialize object graph lớn hoặc field không cần thiết. Dùng schema rõ ràng và serializer có hiệu năng phù hợp. Đo CPU và bytes trước khi đổi serializer.

### 7.2. Compression

Compression giảm bytes ghi lên network/storage nhưng tăng CPU và có thể tăng latency. Nếu workload CPU-bound, compression mạnh có thể làm checkpoint chậm hơn. Nếu storage/network-bound, compression có thể cải thiện tổng thời gian.

### 7.3. Schema evolution

Thay đổi field, type hoặc serializer có thể ảnh hưởng restore. Test snapshot cũ với code mới, migration và compatibility trước khi rollout. Một snapshot nhỏ nhưng không thể restore không có giá trị vận hành.

### 7.4. Buffer và allocation

Serialize nhiều object nhỏ có thể gây allocation và GC pressure. Buffer pooling có thể giảm allocation nhưng cần giới hạn pool và tránh giữ buffer lớn lâu hơn cần thiết.

## 8. Full và incremental checkpoint

### 8.1. Full checkpoint

Full checkpoint ghi toàn bộ state cần thiết vào snapshot mới. Cách này đơn giản về mặt mô hình nhưng có thể tạo nhiều I/O và storage usage khi state lớn.

### 8.2. Incremental checkpoint

Incremental checkpoint chỉ lưu phần state thay đổi hoặc file/segment mới, đồng thời tham chiếu tới dữ liệu của checkpoint trước. Nó có thể giảm bytes upload khi phần thay đổi nhỏ so với tổng state.

### 8.3. Trade-off của incremental

- cần theo dõi reference giữa các snapshot;
- cleanup phải giữ file còn được snapshot khác tham chiếu;
- compaction có thể tạo file mới lớn dù logical change nhỏ;
- metadata và object-store request tăng;
- restore có thể cần nhiều segment/reference;
- snapshot chain hoặc manifest phức tạp hơn.

### 8.4. Khi incremental ít hiệu quả

Nếu phần lớn state thay đổi mỗi checkpoint, lượng dữ liệu phải ghi gần bằng full snapshot. Nếu compaction thường xuyên rewrite nhiều file, incremental upload có thể không nhỏ. Đo changed bytes/total state bytes và storage request count để đánh giá.

## 9. Barrier alignment và unaligned checkpoint

Trong graph có nhiều input, checkpoint barrier cần đi qua các channel. Cách runtime xử lý barrier ảnh hưởng thời gian checkpoint và lượng in-flight data.

### 9.1. Aligned checkpoint

Với aligned checkpoint, operator có thể phải chờ barrier từ tất cả input trước khi snapshot. Input đã nhận barrier có thể bị tạm giữ trong khi chờ input còn lại.

Nếu một input chậm, barrier alignment time tăng. Dữ liệu ở các input nhanh có thể phải chờ, làm tăng latency và queue.

### 9.2. Unaligned checkpoint

Unaligned checkpoint có thể chụp cả in-flight data trong channel/buffer để tránh chờ alignment lâu. Điều này giảm ảnh hưởng của backpressure lên thời gian alignment trong một số workload, nhưng snapshot có thể lớn hơn vì chứa queued/in-flight records.

### 9.3. Chọn theo workload

| Điều kiện | Hướng cân nhắc |
|---|---|
| Input cân bằng, ít backpressure | Aligned thường có snapshot nhỏ hơn |
| Một input chậm, alignment kéo dài | Xem unaligned nếu runtime hỗ trợ |
| Queue/in-flight rất lớn | Unaligned có thể làm snapshot tăng mạnh |
| Storage/network đã bão hòa | Tránh tăng snapshot bytes nếu chưa xử lý bottleneck |
| Yêu cầu latency nghiêm ngặt | Đo cả pause, alignment, snapshot size và downstream impact |

Không có chế độ luôn nhanh hơn. Phải đo trên topology, state size và backpressure thực tế.

## 10. Checkpoint interval và overhead

Checkpoint interval quyết định tần suất snapshot. Interval ngắn giảm khoảng dữ liệu có thể phải replay sau lỗi nhưng tăng số lần snapshot.

Gọi:

- T: khoảng thời gian giữa hai lần trigger;
- S: thời gian pause đồng bộ thực tế của một checkpoint;
- C: chi phí tài nguyên nền trong pha snapshot/upload.

Nếu S nhỏ hơn nhiều so với T, phần overhead pause gần đúng:

\[
Overhead_{pause}\approx\frac{S}{T}
\]

Ví dụ pause đồng bộ 100 ms mỗi 30 giây:

\[
\frac{0.1}{30}\times100\%\approx0.33\%
\]

Đây chỉ là ước lượng pause trực tiếp. Nó không bao gồm CPU, memory, disk/network contention, barrier alignment, sink transaction và cleanup.

### 10.1. Interval ngắn

Ưu điểm:

- recovery thường cần replay ít dữ liệu hơn;
- checkpoint mới phản ánh state gần hiện tại;
- có thể đáp ứng RPO chặt hơn.

Chi phí:

- snapshot/metadata/commit thường xuyên;
- storage request và network traffic tăng;
- checkpoint có thể chồng lấn hoặc gây contention;
- sink transaction có thể mở/commit thường xuyên.

### 10.2. Interval dài

Ưu điểm:

- giảm số lần snapshot;
- giảm I/O và metadata churn;
- giảm ảnh hưởng của checkpoint lên workload.

Chi phí:

- replay window lớn hơn;
- recovery lâu hơn;
- state thay đổi nhiều hơn giữa các checkpoint;
- có thể không đáp ứng RPO.

### 10.3. Recovery window

Nếu checkpoint hoàn tất đều đặn mỗi T giây và lỗi xảy ra giữa hai checkpoint, lượng dữ liệu cần replay thường có trung bình xấp xỉ T/2. Trường hợp xấu có thể gần T cộng thêm thời gian checkpoint và các yếu tố scheduling/commit. Cần dùng thời điểm checkpoint hoàn tất thực tế, không chỉ interval cấu hình.

### 10.4. Chọn interval theo SLO

Không chọn interval chỉ dựa trên throughput. Hãy đặt giới hạn:

- maximum recovery point age/RPO;
- maximum restore + replay time/RTO;
- checkpoint duration và failure rate;
- storage/network budget;
- end-to-end latency budget.

## 11. Concurrent checkpoint, timeout và minimum pause

Một số runtime cho phép checkpoint chồng lấn. Điều này có thể cải thiện tiến độ khi checkpoint trước chậm, nhưng cũng làm tăng tài nguyên sử dụng.

### 11.1. Concurrent checkpoint

Nhiều snapshot cùng lúc có thể cùng serialize state, giữ buffer, upload và ghi metadata. Nếu storage đã bão hòa, concurrency cao làm checkpoint chậm hơn và ảnh hưởng workload nhiều hơn.

### 11.2. Timeout

Checkpoint timeout cần lớn hơn thời gian bình thường có biên an toàn. Timeout quá ngắn gây abort lặp lại; timeout quá dài giữ resource và che giấu checkpoint đang treo.

### 11.3. Minimum pause

Minimum pause giữa checkpoint giúp tránh trigger mới ngay khi checkpoint trước vừa hoàn tất, tạo khoảng nghỉ cho workload. Tuy nhiên, pause quá dài có thể làm checkpoint age vượt RPO.

### 11.4. Max concurrent và queueing

Nếu runtime chỉ cho một checkpoint active, trigger tiếp theo có thể chờ hoặc bị bỏ qua tùy policy. Hãy theo dõi scheduled time, actual start, completion và skipped/declined count để biết checkpoint có thực sự chạy theo interval mong muốn không.

## 12. Storage I/O và network contention

Snapshot thường ghi vào local disk, distributed filesystem hoặc object storage. Hiệu năng phụ thuộc:

- write throughput và request latency;
- số file/object và kích thước từng object;
- network bandwidth và packet loss;
- storage throttling/quota;
- concurrent upload;
- metadata/list/delete operations;
- encryption và compression.

### 12.1. Nhiều file nhỏ

Incremental snapshot có thể tạo nhiều file/segment nhỏ. Tổng bytes thấp nhưng số request lớn có thể khiến metadata service hoặc object store thành bottleneck. Theo dõi object count, request rate và per-request latency.

### 12.2. Một file rất lớn

File lớn giảm request count nhưng có thể khó retry một phần nếu upload protocol không hỗ trợ multipart/resume tốt. Đo upload duration, retry bytes và tail latency.

### 12.3. Shared storage với workload chính

Nếu state backend và checkpoint upload dùng cùng disk/network với source/sink, snapshot có thể làm tăng I/O latency của pipeline. Cân nhắc tách storage path/bandwidth hoặc giới hạn upload concurrency.

### 12.4. Local recovery và remote durability

Local state có thể giúp restore nhanh trên cùng node nhưng không đủ khi node mất. Remote checkpoint giúp recovery trên worker khác nhưng có chi phí upload/download. Có thể dùng local recovery như tối ưu phụ, trong khi remote checkpoint vẫn là recovery point bền vững.

## 13. State cleanup, compaction và write amplification

Embedded state store thường dùng log-structured storage hoặc SSTable. Update/delete có thể tạo dữ liệu mới và để lại tombstone/obsolete file tới khi compaction chạy.

### 13.1. Compaction

Compaction hợp nhất file và dọn dữ liệu cũ, giúp read amplification giảm nhưng tạo I/O/CPU burst. Nếu compaction chạy đồng thời checkpoint, hai tác vụ có thể cạnh tranh disk bandwidth.

### 13.2. Write amplification

Một logical update có thể dẫn tới nhiều bytes ghi vật lý do WAL, flush, compaction và snapshot. Theo dõi logical bytes so với physical bytes; state update nhỏ không có nghĩa checkpoint/storage cost nhỏ.

### 13.3. TTL cleanup

TTL làm state hết hạn nhưng cleanup cần CPU và I/O. Nếu cleanup dồn vào một thời điểm, checkpoint duration có thể tăng. Chia nhỏ cleanup hoặc dùng compaction policy phù hợp, nhưng không xóa state trước khi hết hạn nghiệp vụ.

### 13.4. Hot key và partition state

Partition chứa hot key có thể có state lớn hơn, snapshot lâu hơn và restore chậm hơn. Theo dõi state size và checkpoint duration theo partition, không chỉ tổng operator.

## 14. Checkpoint và backpressure

Checkpoint có thể tạo backpressure theo nhiều hướng:

- barrier alignment chờ input chậm;
- snapshot copy/serialization tiêu thụ CPU;
- upload cạnh tranh network;
- storage slowdown làm async phase kéo dài;
- buffer giữ in-flight data làm memory tăng;
- checkpoint concurrency làm nhiều task cùng chịu tải.

### 14.1. Dấu hiệu

- queue depth/age tăng trong lúc checkpoint;
- input rate giảm hoặc source pause;
- checkpoint alignment duration tăng;
- task busy time tăng nhưng output rate giảm;
- sink commit latency tăng;
- checkpoint timeout/decline tăng.

### 14.2. Phân biệt nguyên nhân

Nếu alignment time cao nhưng async upload nhanh, nghi ngờ input skew/backpressure. Nếu alignment thấp nhưng async duration cao, nghi ngờ serialization hoặc storage. Nếu snapshot duration chỉ tăng ở một partition, kiểm tra state size và host đó.

### 14.3. Không chỉ tăng buffer

Tăng buffer có thể giảm block ngắn hạn nhưng làm in-flight snapshot lớn hơn và tăng memory. Tìm nguyên nhân upstream/downstream và đặt queue bound trước khi tăng capacity.

## 15. Metrics để quan sát checkpoint và state

Theo dõi metric theo job, operator, subtask/partition. Đưa checkpoint ID cụ thể vào log/trace hoặc exemplar để điều tra; không dùng ID tăng liên tục làm metric label vì sẽ tạo time series không giới hạn.

| Metric | Ý nghĩa | Dùng để phát hiện |
|---|---|---|
| Checkpoint duration | Từ trigger tới complete | Snapshot chậm |
| Synchronous duration | Thời gian capture/pause | Ảnh hưởng trực tiếp latency |
| Alignment duration | Thời gian chờ barrier | Input skew/backpressure |
| Async duration | Serialize/upload/commit background | CPU/storage/network bottleneck |
| Checkpoint size | Bytes snapshot | State growth hoặc in-flight data |
| Checkpoint failure/abort | Số lần không hoàn tất | Timeout, task failure, storage |
| Checkpoint age | Tuổi checkpoint hoàn tất gần nhất | RPO và recovery exposure |
| State bytes/entries | Quy mô state | State growth và partition skew |
| Restore duration | Thời gian nạp snapshot | Storage/read/deserialize bottleneck |
| Replay duration/records | Thời gian bắt kịp input | Recovery throughput |
| Storage write/read latency | Latency I/O | Backend bottleneck |
| GC pause/allocation | Áp lực memory | Snapshot copy/serialization |
| Sink commit latency | Commit transaction | Exactly-once sink overhead |

### 15.1. Đo theo percentile và partition

Checkpoint hoàn tất khi các task cần thiết đã xác nhận. Một partition chậm có thể kéo dài toàn bộ checkpoint. Theo dõi max/p95/p99 theo subtask và partition để tìm outlier.

### 15.2. Correlate với workload

Đặt checkpoint event lên cùng timeline với throughput, end-to-end latency, queue, GC, storage I/O và sink commit. Nếu latency spike chỉ xảy ra quanh checkpoint, kiểm tra synchronous pause/align. Nếu kéo dài sau checkpoint, kiểm tra background upload contention.

### 15.3. Checkpoint age quan trọng hơn số lần trigger

Có thể runtime trigger mỗi 30 giây nhưng nhiều checkpoint abort. Khi đó checkpoint hoàn tất gần nhất đã cũ. Theo dõi age của checkpoint completed gần nhất, không chỉ trigger interval.

### 15.4. Truy vấn metric minh họa

Giả sử instrumentation xuất histogram duration và gauge timestamp của checkpoint hoàn tất gần nhất:

```promql
histogram_quantile(
  0.95,
  sum by (le, job) (
    rate(dataflow_checkpoint_duration_seconds_bucket[15m])
  )
)
```

Tuổi checkpoint hoàn tất gần nhất:

```promql
time() - dataflow_checkpoint_last_completed_timestamp_seconds
```

Tốc độ tăng state:

```promql
deriv(dataflow_state_bytes[1h])
```

Các tên metric trên là quy ước minh họa. Dùng label có cardinality giới hạn như job, operator, subtask hoặc backend; không thêm event ID, checkpoint ID hay raw key vào mọi time series.

## 16. Tuning theo triệu chứng

| Triệu chứng | Hướng điều tra/tuning | Trade-off |
|---|---|---|
| Sync duration cao | Giảm state capture, tối ưu copy/serializer, phân bố state | Có thể tăng async work |
| Alignment duration cao | Xử lý input skew, backpressure, cân bằng source partition; đánh giá unaligned | Snapshot in-flight có thể lớn |
| Async duration cao | Tối ưu storage/network, compression, upload concurrency | CPU/memory contention |
| Snapshot size tăng | Kiểm tra state growth, TTL, timer, incremental snapshot | Cleanup/compaction có chi phí |
| Checkpoint abort | Xác định timeout, task failure, storage error | Tăng timeout có thể che lỗi |
| Restore chậm | Tối ưu file count, locality, parallel restore, state format | Tăng resource khi restore |
| Latency spike định kỳ | Đo sync pause, alignment và upload contention | Giảm tần suất có thể tăng RPO |
| Checkpoint age tăng | Giảm duration/failure, kiểm tra concurrency và storage | Tăng checkpoint load |
| Sink commit chậm | Kiểm tra transaction, batch và sink capacity | Transaction dài giữ resource |
| Một partition snapshot lớn | Kiểm tra hot key, state size và assignment | Repartition có thể đổi ordering |

### 16.1. Tuning từng biến

Thay đổi một yếu tố mỗi lần: interval, timeout, concurrency, backend, incremental mode, compression hoặc alignment mode. Chạy cùng workload và so sánh correctness, throughput, latency, checkpoint success và recovery.

### 16.2. Không tối ưu chỉ để checkpoint nhanh

Một snapshot nhanh nhưng không restore được, thiếu state hoặc phá semantics không phải cải thiện. Luôn thực hiện restore test và xác minh output sau recovery.

## 17. Công thức trade-off và ví dụ định lượng

### 17.1. Overhead pause

Giả sử synchronous pause trung bình S = 80 ms và interval T = 40 s:

\[
Overhead_{pause}\approx\frac{0.08}{40}\times100\%=0.2\%
\]

Đây là phần pause trực tiếp ước lượng, chưa tính tài nguyên background.

### 17.2. Replay window

Nếu checkpoint hoàn tất mỗi 40 giây, lỗi xảy ra đều ngẫu nhiên giữa các lần complete, replay window trung bình gần 20 giây. Trường hợp xấu có thể xấp xỉ 40 giây cộng phần thời gian checkpoint và scheduling/commit.

### 17.3. Recovery time

Recovery time có thể phân rã gần đúng theo các pha tuần tự:

\[
T_{recovery}\approx T_{restore}+T_{replay}+T_{catchup}
\]

Trong đó T_restore là thời gian nạp state, T_replay là thời gian xử lý record từ recovery point và T_catchup là thời gian xử lý phần live backlog còn lại. Nếu replay và input live được xử lý song song trên cùng một processing capacity C, backlog chỉ giảm theo năng lực dư C - λ_live; thời gian drain gần N_replay/(C - λ_live), với điều kiện C lớn hơn λ_live. Trong trường hợp này dùng thời gian drain ròng thay cho việc cộng riêng T_replay và T_catchup.

### 17.4. Ví dụ chọn interval

Giả sử:

- synchronous pause trung bình 80 ms;
- interval 40 s;
- recovery replay window trung bình 20 s;
- checkpoint storage contention làm throughput giảm thêm 1.5% trong lúc upload.

Nếu RPO cho phép 50 giây, interval 40 giây chỉ có thể là ứng viên khi khoảng cách giữa các checkpoint hoàn tất, cộng thời gian checkpoint/scheduling liên quan, vẫn nằm trong giới hạn đó; RTO cũng phải đủ để restore và xử lý lượng replay tối đa tương ứng. Nếu RPO là 10 giây, interval 40 giây không đáp ứng giới hạn; cần interval ngắn hơn hoặc cơ chế khác để giảm exposure. Đây là lựa chọn cần kiểm chứng bằng checkpoint completion thực tế và restore test.

## 18. Java 17: snapshot capture và upload bất đồng bộ

Ví dụ sau minh họa cách tách capture nhất quán khỏi serialization/upload. Các interface là abstraction của ứng dụng, không phải API chuẩn của Java hoặc một dataflow framework cụ thể.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

interface SnapshotView {
    // Immutable hoặc versioned view của state tại checkpoint boundary.
}

interface StateStore {
    SnapshotView captureConsistentView(long checkpointId);
    byte[] serialize(SnapshotView view);
}

interface CheckpointStorage {
    CompletableFuture<String> upload(
            long checkpointId, byte[] snapshotBytes);
}

final class AsyncCheckpointWriter {
    private final StateStore stateStore;
    private final CheckpointStorage storage;
    private final Executor snapshotExecutor;

    AsyncCheckpointWriter(
            StateStore stateStore,
            CheckpointStorage storage,
            Executor snapshotExecutor) {
        this.stateStore = stateStore;
        this.storage = storage;
        this.snapshotExecutor = snapshotExecutor;
    }

    CompletableFuture<String> write(long checkpointId) {
        // Capture phải tạo consistent immutable/versioned view.
        SnapshotView view =
                stateStore.captureConsistentView(checkpointId);

        // Serialize/upload chạy ngoài thread xử lý chính.
        return CompletableFuture
                .supplyAsync(
                        () -> stateStore.serialize(view),
                        snapshotExecutor)
                .thenCompose(bytes ->
                        storage.upload(checkpointId, bytes));
    }
}
```

Điểm quan trọng: captureConsistentView phải hoàn tất ranh giới nhất quán trước khi state tiếp tục thay đổi. Không được trả reference tới mutable state đang bị operator cập nhật. Executor riêng giúp cô lập serialization khỏi thread xử lý, nhưng vẫn cần giới hạn concurrency và đo CPU/memory/network.

### 18.1. Không coi upload hoàn tất là checkpoint complete

Upload file thành công chưa chắc checkpoint đã complete. Runtime còn có thể cần acknowledgement từ mọi task, ghi manifest, commit source position hoặc hoàn tất sink transaction. Chỉ coordinator/protocol mới xác định checkpoint hoàn tất.

### 18.2. Giới hạn snapshot concurrency

Nếu dùng executor không giới hạn queue, snapshot backlog có thể chiếm memory. Dùng bounded executor/queue, giới hạn checkpoint active và xử lý rejection theo policy rõ ràng. Không âm thầm bỏ snapshot mà vẫn báo checkpoint success.

## 19. Java 17: đo checkpoint metrics

Ví dụ interface đo các pha và snapshot size:

```java
import java.util.function.Supplier;

interface CheckpointMetrics {
    void recordSyncNanos(long nanos);
    void recordAlignmentNanos(long nanos);
    void recordAsyncNanos(long nanos);
    void recordSnapshotBytes(long bytes);
    void recordFailure(String phase, String errorClass);
}

final class CheckpointMeasurement {
    private final CheckpointMetrics metrics;

    CheckpointMeasurement(CheckpointMetrics metrics) {
        this.metrics = metrics;
    }

    <T> T measureSync(Supplier<T> capture) {
        long started = System.nanoTime();
        try {
            return capture.get();
        } catch (RuntimeException failure) {
            metrics.recordFailure(
                    "sync", failure.getClass().getSimpleName());
            throw failure;
        } finally {
            metrics.recordSyncNanos(
                    System.nanoTime() - started);
        }
    }
}
```

Đây là wrapper đo một pha capture đồng bộ; cần import java.util.function.Supplier. Các pha alignment và async upload cần timer riêng tại nơi runtime thực hiện. Metric adapter phải non-blocking và không ném lỗi vào checkpoint path.

## 20. Quy trình benchmark và xác minh

Một thử nghiệm hiệu năng có thể làm theo các bước:

1. Chọn workload đại diện: input rate, key distribution, state size và window/timer.
2. Ghi baseline khi checkpoint tắt hoặc cấu hình hiện tại, nếu môi trường cho phép và semantics vẫn an toàn.
3. Bật checkpoint với interval/timeout/concurrency đã chọn.
4. Đo throughput, end-to-end p95/p99, queue/lag và resource usage.
5. Đo checkpoint trigger, completion, sync, alignment, async, size và failure rate.
6. Tăng state size/key cardinality để quan sát xu hướng.
7. Tạo backpressure hoặc storage slowdown có kiểm soát để kiểm tra tail behavior.
8. Thực hiện restore từ checkpoint đã complete.
9. Đối chiếu source offsets, operator state, output và sink side effect.
10. So sánh recovery time và replay volume với RTO/RPO.

### 20.1. Kiểm tra correctness

Không chỉ so sánh checkpoint duration. Sau restore cần xác nhận:

- state và source position nhất quán;
- không mất hoặc áp dụng trùng event ngoài delivery semantics;
- timer/window/watermark được khôi phục đúng;
- sink transaction và external side effect đúng;
- snapshot schema tương thích với phiên bản job;
- cleanup không xóa file còn được snapshot khác tham chiếu.

### 20.2. Benchmark phải kiểm soát biến

Giữ cùng input fixture, event distribution, worker count, hardware, storage class và workload. Nếu thay đổi nhiều yếu tố cùng lúc, không thể xác định cải thiện đến từ checkpoint config hay từ môi trường.

### 20.3. Đo cả steady state và failure recovery

Một cấu hình có throughput cao khi chạy bình thường nhưng restore quá chậm có thể không đạt SLO. Benchmark cần bao gồm steady-state, checkpoint under load, storage degradation và restore/replay.

## 21. Bài tập tự thực hành

**Bài 1 — Overhead pause.** Checkpoint có synchronous pause 120 ms và interval 60 giây. Ước lượng overhead pause trực tiếp theo phần trăm.

**Bài 2 — Replay window.** Checkpoint complete mỗi 30 giây. Nếu lỗi xảy ra ngẫu nhiên giữa hai lần complete, replay window trung bình gần bao nhiêu? Trường hợp xấu có thể lớn hơn vì yếu tố nào?

**Bài 3 — Async snapshot.** Vì sao chuyển upload sang background không bảo đảm checkpoint không ảnh hưởng throughput?

**Bài 4 — State growth.** Checkpoint size tăng đều 5 MB/phút. Nêu ba nguyên nhân có thể và metric cần kiểm tra.

**Bài 5 — Incremental checkpoint.** State tổng 100 GB nhưng mỗi lần chỉ đổi 2 GB. Incremental snapshot có lợi gì? Khi compaction rewrite nhiều file, lợi ích thay đổi ra sao?

**Bài 6 — Barrier alignment.** Một operator có ba input, hai barrier đến nhanh và barrier thứ ba đến chậm. Điều gì có thể xảy ra với aligned checkpoint? Unaligned checkpoint thay đổi trade-off thế nào?

**Bài 7 — Checkpoint concurrency.** Tăng max concurrent checkpoint từ 1 lên 3 nhưng async duration và storage latency cùng tăng. Hãy giải thích và đề xuất bước kiểm tra.

**Bài 8 — Recovery.** Có 900.000 record cần replay, replay throughput 15.000 record/s và input live tiếp tục đến 3.000 record/s. Ước lượng thời gian drain backlog nếu capacity giữ ổn định.

**Bài 9 — State backend.** Heap ổn định nhưng native memory và disk I/O tăng khi checkpoint. Vì sao vẫn có thể là state backend bottleneck?

**Bài 10 — Chọn interval.** RPO tối đa 10 giây nhưng checkpoint interval hiện là 60 giây. Nêu các hướng điều chỉnh và trade-off cần benchmark.

### Gợi ý đáp án

- **Bài 1:** 0,12 / 60 × 100% = 0,2% overhead pause trực tiếp, chưa tính contention nền.
- **Bài 2:** Trung bình gần 15 giây. Trường hợp xấu có thể gần 30 giây cộng checkpoint duration, scheduling và commit delay.
- **Bài 3:** Serialization/upload vẫn dùng CPU, memory, disk và network; synchronous capture và barrier alignment vẫn có thể pause/block.
- **Bài 4:** Cardinality/key tăng, TTL/window cleanup không hoạt động, timer/state entry tích lũy hoặc payload lớn hơn. Kiểm tra state bytes/entries theo partition, TTL cleanup, timer count và snapshot bytes.
- **Bài 5:** Có thể giảm upload từ gần 100 GB xuống phần changed state khoảng 2 GB cùng metadata/reference. Compaction rewrite nhiều file có thể làm changed bytes tăng và giảm lợi ích.
- **Bài 6:** Aligned checkpoint chờ barrier thứ ba và có thể tạm giữ input từ hai channel đã đến barrier. Unaligned có thể snapshot in-flight buffers để giảm alignment wait nhưng snapshot size lớn hơn.
- **Bài 7:** Nhiều snapshot cùng serialize/upload, cạnh tranh bandwidth, CPU, memory và metadata service. Kiểm tra bytes/s, request latency, queue, GC và checkpoint overlap; thử giảm concurrency hoặc giới hạn upload.
- **Bài 8:** Năng lực dư = 15.000 - 3.000 = 12.000 record/s. Thời gian drain ≈ 900.000 / 12.000 = 75 giây.
- **Bài 9:** Backend có thể dùng off-heap/native memory, page cache và disk. Heap ổn định không phản ánh native allocation, compaction, serialization hoặc disk contention.
- **Bài 10:** Giảm interval xuống dưới 10 giây với biên an toàn hoặc dùng cơ chế recovery/source phù hợp khác. Benchmark overhead, checkpoint success, storage throughput, replay window, restore time và sink commit; xác nhận checkpoint completed age thực tế đáp ứng RPO.

## 22. Tổng kết

Checkpoint bảo vệ khả năng phục hồi của dataflow job nhưng tiêu thụ CPU, memory, disk, network và thời gian đồng bộ. Chi phí đến từ barrier alignment, synchronous capture, serialization, snapshot upload, metadata/commit và cleanup. State size, cardinality, TTL, timer, serializer, backend và partition skew quyết định checkpoint lớn hay nhỏ và task nào trở thành outlier.

Trong **DATAFLOW_PROGRAMMING**, hãy tối ưu checkpoint như một phần của execution graph: chọn interval theo RPO/RTO, đo sync/alignment/async duration riêng, theo dõi snapshot bytes và checkpoint age, kiểm soát concurrency, queue và storage contention. Incremental/unaligned/asynchronous snapshot có thể giảm một loại chi phí nhưng chuyển chi phí sang metadata, in-flight data hoặc background resources. Mọi tuning phải được benchmark trên workload đại diện và kết thúc bằng restore test xác minh state, source position, sink output và semantics nghiệp vụ.
