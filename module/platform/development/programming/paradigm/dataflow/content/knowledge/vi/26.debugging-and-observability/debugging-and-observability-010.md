# Tạo dữ liệu tái hiện nhỏ mà vẫn giữ cấu trúc lỗi

## 1. Vì sao cần thu nhỏ dữ liệu tái hiện?

Trong **Dataflow Programming**, một lỗi thường chỉ xuất hiện khi nhiều điều kiện cùng xảy ra: một chuỗi event cụ thể, thứ tự đến khác nhau, một key nóng, state đã tích lũy, watermark vừa vượt ngưỡng hoặc một downstream chậm hơn upstream. Bộ dữ liệu production có thể chứa hàng triệu record, nhiều partition và nhiều giờ lịch sử. Chạy lại toàn bộ dữ liệu khiến việc điều tra chậm, khó lặp lại và khó xác định điều kiện thực sự gây lỗi.

**Dữ liệu tái hiện nhỏ (minimal reproduction dataset)** là tập dữ liệu nhỏ nhất hoặc đủ nhỏ để tái tạo ổn định lỗi, đồng thời giữ lại những thuộc tính cấu trúc có liên quan tới lỗi.

Mục tiêu không phải chỉ giảm số dòng. Mục tiêu là giữ được nguyên nhân:

- Nếu lỗi phụ thuộc thứ tự, phải giữ quan hệ thứ tự đó.
- Nếu lỗi phụ thuộc key/partition, phải giữ phân bố key hoặc quan hệ định tuyến.
- Nếu lỗi phụ thuộc state, phải giữ prefix tạo ra state và event kích hoạt.
- Nếu lỗi phụ thuộc event time, phải giữ timestamp, watermark và độ trễ.
- Nếu lỗi phụ thuộc concurrency/backpressure, phải giữ quan hệ thời gian và áp lực tài nguyên.
- Nếu lỗi phụ thuộc graph topology, phải giữ các node/edge cần thiết để lỗi vẫn xảy ra.

```mermaid
flowchart TB
    P["Production failure"] --> C["Capture input + context"]
    C --> O["Define failure oracle"]
    O --> R["Reduce data and structure"]
    R --> V{"Failure still reproduces?"}
    V -->|"Yes"| R
    V -->|"No"| B["Restore removed condition"]
    B --> R
    R --> M["Minimal reproducible fixture"]
    M --> T["Regression test"]
```

Một fixture nhỏ nhưng đã xóa mất ordering, key distribution hoặc state prefix có thể chạy nhanh nhưng không còn tái hiện lỗi ban đầu. Vì vậy phải phân biệt **giảm kích thước** với **làm biến dạng điều kiện lỗi**.

## 2. Xác định chính xác lỗi cần tái hiện

Trước khi thu nhỏ dữ liệu, hãy viết một mô tả có thể kiểm chứng:

1. Điều gì sai: mất record, duplicate, giá trị sai, timeout, deadlock hay latency vượt ngưỡng?
2. Lỗi quan sát được ở boundary nào: source, operator, exchange, state backend hay sink?
3. Điều kiện kích hoạt: key, sequence, timestamp, partition, retry hay concurrency?
4. Oracle nào xác định lần chạy có lỗi?
5. Lỗi có tái hiện ổn định không hay chỉ xuất hiện theo xác suất?

Ví dụ mô tả tốt:

> Khi event DEBIT của account A được xử lý sau khi watermark vượt 10:00 nhưng event time của nó là 09:59, operator phát kết quả window cuối cùng mà không phát correction. Lỗi được xác định khi tổng cuối ở sink thiếu khoản debit.

Mô tả này có thể chuyển thành predicate kiểm tra. Mô tả chung như "job thỉnh thoảng tính sai" chưa đủ để giảm dữ liệu có hệ thống.

### 2.1. Phân biệt symptom và root condition

Symptom là biểu hiện nhìn thấy, ví dụ sink thiếu một row. Root condition có thể là filter loại record, checkpoint replay, key skew, event đến muộn hoặc sink commit thất bại.

Fixture nên tái hiện root condition. Nếu chỉ giữ output sai mà không giữ input/metadata dẫn tới nó, fixture không giúp xác minh bản sửa.

### 2.2. Chọn failure oracle

Failure oracle là phép kiểm tra trả lời "lần chạy này có còn tái hiện lỗi không?" Ví dụ:

- Output thiếu event ID bắt buộc.
- Một key có sequence giảm.
- Tổng aggregate khác giá trị mong đợi.
- Một exception class cụ thể xuất hiện.
- Deadlock được phát hiện bằng timeout và thread dump.
- Số request in-flight vượt capacity.
- Một record được commit nhiều hơn một lần.

Oracle phải đủ cụ thể để không nhầm lỗi gốc với một lỗi mới do fixture bị thu nhỏ.

## 3. Cấu trúc dữ liệu cần giữ

Một record dùng để debug pipeline có thể chứa nhiều thành phần ngoài payload:

| Thành phần | Vì sao có thể quan trọng |
| --- | --- |
| Event ID | Nhận diện cùng event qua retry/replay. |
| Business key | Quyết định keyed state và partition. |
| Partition/shard | Giữ topology định tuyến. |
| Offset/sequence | Giữ vị trí và thứ tự nguồn. |
| Event time | Tái hiện window và late event. |
| Arrival/processing time | Tái hiện scheduling và latency. |
| Causation/parent ID | Giữ quan hệ phụ thuộc giữa record. |
| Schema version | Tái hiện parse/serialization behavior. |
| Payload | Giá trị thực sự được operator xử lý. |
| Attempt/retry metadata | Tái hiện duplicate hoặc replay. |

### 3.1. Không chỉ giữ payload

Hai record có cùng payload nhưng khác partition, offset hoặc event time có thể đi qua graph khác nhau. Nếu chỉ xuất payload ra CSV rồi import lại, test có thể mất điều kiện gây lỗi.

### 3.2. Giữ metadata tối thiểu nhưng đủ

Không cần lưu mọi field production. Chỉ giữ metadata có ảnh hưởng tới failure oracle. Tuy nhiên, trước khi loại một field, phải xác minh field đó không tham gia routing, ordering, state key, serializer, watermark hoặc retry policy.

### 3.3. Giữ schema và encoding

Lỗi có thể xuất hiện do schema evolution, nullability, decimal scale, timezone hoặc encoding. Fixture cần giữ schema version và cách serialize tương ứng nếu lỗi nằm ở boundary đó.

## 4. Phân biệt giảm dữ liệu với giảm cấu trúc

Có hai hướng thu nhỏ:

- **Data reduction:** giảm số record hoặc kích thước payload trong khi giữ graph/topology và metadata quan trọng.
- **Structural reduction:** giảm node, edge, partition, field hoặc concurrency dimension khi chứng minh chúng không cần cho lỗi.

Nên bắt đầu bằng data reduction. Structural reduction có rủi ro cao hơn vì có thể loại bỏ chính quan hệ tạo ra lỗi.

| Thao tác | Mức rủi ro | Điều phải xác minh |
| --- | --- | --- |
| Xóa record không liên quan | Thấp đến trung bình | Failure oracle vẫn đúng. |
| Rút ngắn chuỗi event | Trung bình | Giữ prefix/state và thứ tự kích hoạt. |
| Thu nhỏ payload | Trung bình | Giữ boundary value, null và schema behavior. |
| Giảm số key | Trung bình | Giữ key nóng hoặc collision cần thiết. |
| Giảm partition | Cao | Giữ routing và cross-partition relation. |
| Xóa operator khỏi graph | Cao | Chứng minh operator không thuộc causal path. |
| Tuần tự hóa toàn bộ xử lý | Rất cao | Không làm mất race/backpressure. |

## 5. Delta debugging: thu nhỏ theo từng nhóm

Delta debugging là kỹ thuật chia input thành các phần rồi thử loại từng phần để tìm tập con vẫn làm lỗi xuất hiện.

Một quy trình cơ bản:

1. Chia dữ liệu thành N chunk.
2. Thử chạy từng complement hoặc subset.
3. Nếu một tập con vẫn tái hiện lỗi, giữ tập con đó và tiếp tục giảm.
4. Nếu không tập nào tái hiện, tăng số chunk hoặc thử chiến lược khác.
5. Dừng khi không thể loại thêm phần tử theo phép giảm đang dùng.

```mermaid
flowchart TB
    I["Input failing"] --> S["Split into chunks"]
    S --> T["Try subset / complement"]
    T --> O{"Failure remains?"}
    O -->|"Yes"| K["Keep smaller candidate"]
    O -->|"No"| N["Increase granularity"]
    K --> S
    N --> T
    K --> M["No further reduction"]
```

### 5.1. ddmin không bảo đảm tìm global minimum

Delta debugging thường tìm một 1-minimal input theo phép xóa đã chọn: không thể bỏ thêm một phần tử riêng lẻ mà vẫn giữ failure. Nó không nhất thiết tìm tập con có số record nhỏ nhất toàn cục.

### 5.2. Oracle phải ổn định

Nếu lỗi chỉ xuất hiện 1 lần trong 20 lần chạy, một candidate có thể bị loại nhầm vì lần thử đó không kích hoạt lỗi. Với flaky failure, cần lặp mỗi candidate nhiều lần, đo tỉ lệ tái hiện và đặt ngưỡng quyết định rõ.

### 5.3. Giảm theo cấu trúc thay vì xóa record ngẫu nhiên

Với event stream, chunk nên được tạo theo sequence, key, partition hoặc window. Xóa ngẫu nhiên có thể phá quan hệ causation và state prefix.

## 6. Thu nhỏ theo từng tầng

Một chiến lược hiệu quả là giảm từ ngoài vào trong:

1. Giảm thời gian quan sát hoặc số batch.
2. Giảm số partition/partition range không liên quan.
3. Giảm key nhưng giữ key gây lỗi.
4. Giảm event trong từng key.
5. Giảm field trong payload.
6. Giảm kích thước giá trị nhưng giữ boundary.
7. Giảm graph/operator chỉ sau khi đã chứng minh không cần.

Không phải lỗi nào cũng theo thứ tự này. Nếu failure do global barrier hoặc cross-partition ordering, không giảm partition trước khi hiểu điều kiện.

### 6.1. Giữ causal prefix

Stateful operator thường cần một prefix tạo state trước khi event lỗi xuất hiện. Nếu xóa prefix, event kích hoạt có thể trở thành input hợp lệ và lỗi biến mất.

Ví dụ:

```text
1. AccountOpened(A)
2. Credit(A, 100)
3. Debit(A, 150)   <- failure

Minimal fixture phải giữ event mở account và credit nếu lỗi phụ thuộc balance trước debit.
```

### 6.2. Giữ event kích hoạt và context tối thiểu

Một fixture tốt thường gồm:

- Setup event tạo trạng thái ban đầu.
- Event kích hoạt.
- Event cạnh tranh hoặc đối chiếu nếu có.
- Watermark/checkpoint/timer hoặc control signal liên quan.

Không cần giữ lịch sử không ảnh hưởng tới state tại thời điểm kích hoạt.

## 7. Giữ thứ tự và quan hệ nhân quả

Nếu lỗi phụ thuộc ordering, không được sort fixture chỉ để output dễ đọc.

Các thuộc tính cần xem xét:

- Encounter order từ source.
- Offset trong cùng partition.
- Per-key sequence.
- Quan hệ parent/child.
- Thứ tự arrival giữa nhiều source.
- Completion order của async task.
- Thứ tự commit tại sink.

### 7.1. Giữ partial order

Nếu chỉ có quan hệ A trước C và B trước C, không cần ép A trước B. Fixture có thể giữ các dependency bắt buộc và cho phép nhánh độc lập thay đổi lịch.

### 7.2. Giữ cross-partition interleaving

Một lỗi race có thể cần event A từ partition 0 xen giữa event B và C từ partition 1. Nếu gom tất cả event thành một list tuần tự rồi phát theo thứ tự khác, lỗi có thể biến mất.

### 7.3. Lưu arrival order riêng với event time

Đừng sắp xếp record theo event time nếu lỗi ban đầu do arrival order. Hãy lưu cả arrival sequence và event timestamp để replay đúng.

## 8. Giữ state và lịch sử checkpoint

Với lỗi stateful, chỉ giữ event cuối thường không đủ.

Hãy xác định:

- State ban đầu hoặc checkpoint snapshot.
- Prefix đã tạo state.
- Event kích hoạt lỗi.
- Timer/watermark cần thiết.
- State TTL hoặc cleanup policy.
- Serializer/schema version của state.

### 8.1. Snapshot hay replay prefix?

Hai cách thường dùng:

| Cách | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Replay prefix từ source | Dễ kiểm tra toàn bộ transition. | Có thể cần nhiều event hơn. |
| Khôi phục snapshot state | Fixture ngắn, nhanh. | Phụ thuộc state format/version và khó tạo snapshot sạch. |

Snapshot cần kèm metadata về operator version, serializer, key group và runtime compatibility. Một file state không có manifest sẽ khó tái sử dụng.

### 8.2. Không loại bỏ state transition trung gian tùy tiện

Nếu state được cập nhật bằng accumulator không associative hoặc có side effect, thay nhiều event bằng một event tổng hợp có thể thay đổi semantics. Chỉ gộp prefix khi phép gộp tương đương theo contract.

### 8.3. Giữ TTL và cleanup timing

Nếu lỗi xuất hiện khi state hết TTL, fixture phải giữ thời điểm cập nhật, thời điểm truy cập và clock semantics liên quan. Chỉ giữ payload mà bỏ processing time có thể khiến state không expire trong replay.

## 9. Giữ event time, watermark và window boundary

Với lỗi window, fixture phải giữ:

- Timestamp của event.
- Thứ tự arrival.
- Watermark phát ra và thời điểm phát.
- Window size/slide/session gap.
- Allowed lateness.
- Trigger và cleanup policy.
- Late event side output nếu có.

Ví dụ:

```text
Arrival 1: Event(time=10:02, value=5)
Watermark: 10:03
Arrival 2: Event(time=10:01, value=7)  <- late event

window=[10:00,10:03)
allowedLateness=0
Failure: output window đã phát nhưng không có correction cho event đến muộn.
```

Nếu sort hai event theo event time trước khi replay, fixture sẽ không còn tái hiện late arrival.

### 9.1. Rút ngắn timestamp nhưng giữ quan hệ

Có thể thay timestamp tuyệt đối bằng thời điểm tương đối, ví dụ 0 ms, 100 ms, 200 ms, miễn là giữ:

- Event nào trước/sau.
- Khoảng cách so với watermark.
- Khoảng cách tới window boundary.
- Timeout/TTL threshold.

Không thay tất cả timestamp bằng 0 nếu lỗi phụ thuộc timer.

### 9.2. Virtual clock

Dùng clock giả lập để điều khiển processing time giúp test không phụ thuộc tốc độ máy. Advance clock có chủ đích tới trước/sau deadline, TTL hoặc timer boundary.

## 10. Giữ partitioning, key skew và routing

Nếu lỗi phụ thuộc keyed state hoặc hot key, fixture phải giữ key gây lỗi và cách key được định tuyến.

### 10.1. Không đổi key gây collision

Lỗi hash collision, key normalization hoặc case sensitivity có thể biến mất nếu thay key bằng giá trị đơn giản. Giữ các key có cùng normalized form hoặc hash behavior cần thiết.

### 10.2. Giữ phân bố skew

Nếu một key chiếm 90% dữ liệu, thu nhỏ 1.000.000 record xuống 10 record nhưng chia đều key sẽ xóa mất skew. Có thể giảm xuống 10 record nhưng giữ tỷ lệ tập trung cần thiết, hoặc dùng workload profile riêng cho load test.

### 10.3. Giữ partition count khi có cross-partition bug

Giảm số partition có thể thay đổi hash mapping, task assignment, barrier alignment và interleaving. Nếu cần thu nhỏ, giữ partition IDs liên quan và map key vào đúng partition như fixture gốc.

### 10.4. Giữ routing metadata

Ghi lại partitioner, key serializer, hash function/version và parallelism nếu chúng ảnh hưởng routing. Cùng key string nhưng serializer khác có thể tạo kết quả partition khác.

## 11. Giữ concurrency, backpressure và timing

Một số lỗi chỉ xuất hiện khi hai tác vụ overlap hoặc khi buffer đầy.

Các thuộc tính có thể cần giữ:

- Số worker tối thiểu tạo race.
- Barrier/latch nào điều khiển interleaving.
- Số request in-flight.
- Producer rate và consumer rate tương đối.
- Buffer capacity và occupancy.
- Thời gian blocking hoặc timeout.
- Thứ tự callback và cancellation.

### 11.1. Giảm dữ liệu nhưng giữ concurrency shape

Nếu lỗi cần hai task cùng cập nhật state, fixture có thể chỉ cần hai key hoặc hai event, nhưng phải giữ overlap. Chạy tuần tự sẽ không còn là cùng một điều kiện.

### 11.2. Giữ tỷ lệ thay vì thời lượng thực

Một backpressure bug có thể được tái hiện bằng 100 record thay vì 1 triệu nếu vẫn giữ burst pattern, producer/consumer ratio và buffer capacity tương ứng.

### 11.3. Deterministic scheduling

Khi có thể, thay timing ngẫu nhiên bằng barrier/latch hoặc scheduler test. Điều này biến race khó tái hiện thành interleaving được điều khiển.

Nếu bug chỉ xảy ra dưới scheduler thật, vẫn giữ một stress test bổ sung; deterministic test không thay thế hoàn toàn stress test.

## 12. Thu nhỏ graph mà không xóa đường gây lỗi

Graph lớn có thể chứa nhiều operator không liên quan. Hãy xác định causal path từ source tới boundary lỗi:

```mermaid
flowchart LR
    S["Source"] --> P["Parse"]
    P --> F["Filter"]
    F --> K["KeyBy"]
    K --> A["Stateful aggregate"]
    A --> E["Enrich"]
    E --> W["Window"]
    W --> O["Sink"]
    S -. "unrelated branch" .-> U["Audit sink"]
```

Nếu lỗi xảy ra ở Window/Sink và nhánh Audit không tác động tới backpressure hoặc shared state, có thể loại nhánh Audit khỏi fixture. Nhưng nếu hai nhánh chia sẻ executor hoặc resource, việc xóa nó có thể thay đổi lịch chạy.

### 12.1. Giữ operator identity và configuration

Một lỗi có thể phụ thuộc operator UID, parallelism, chaining, serializer hoặc config. Khi thu nhỏ graph, lưu lại các cấu hình đó trong manifest.

### 12.2. Không bỏ operator chỉ vì output hiện tại giống nhau

Hai operator có thể tạo cùng output cho fixture nhỏ nhưng khác state, scheduling hoặc side effect ở production. Cần chứng minh operator không nằm trên causal path trước khi xóa.

### 12.3. Minimal graph và minimal data là hai kết quả khác nhau

Có thể giữ graph production và chỉ giảm input để cô lập data bug. Hoặc tạo graph nhỏ hơn để test operator. Nên lưu cả fixture data và graph/config cần thiết để tái hiện đúng môi trường.

## 13. Xây dựng failure oracle có thể lặp lại

Oracle phải kiểm tra lỗi gốc, không chỉ kiểm tra chương trình exit code khác 0.

Ví dụ oracle:

| Loại lỗi | Oracle |
| --- | --- |
| Mất record | Tập event ID output thiếu ID bắt buộc. |
| Duplicate | Count theo event ID lớn hơn 1. |
| Sai aggregate | Giá trị khác expected theo tolerance/scale. |
| Sai order | Sequence theo key không tăng. |
| Late event bị mất | Không có correction/side output theo policy. |
| Backpressure | Buffer vượt capacity hoặc in-flight vượt giới hạn. |
| Deadlock | Completion không xảy ra trong deadline và thread dump phù hợp. |
| State corruption | State sau replay khác expected snapshot/result. |

### 13.1. Oracle cần phân biệt lỗi gốc và lỗi phụ

Một fixture thu nhỏ có thể gây NullPointerException vì bỏ mất setup record, trong khi lỗi ban đầu là sai aggregate. Đừng xem mọi failure là "vẫn tái hiện". Hãy kiểm tra error signature, output symptom và causal boundary.

### 13.2. Lặp lại với flaky failure

Định nghĩa ngưỡng, ví dụ candidate phải tái hiện ít nhất 8/10 lần. Lưu tỉ lệ và seed. Nếu tỉ lệ thay đổi mạnh khi giảm dữ liệu, candidate có thể đã thay đổi xác suất interleaving.

## 14. Deterministic replay và ghi nhận nondeterminism

Một replay đáng tin cậy cần ghi lại các yếu tố không được suy ra từ payload:

- Random seed.
- Clock/timestamp và timer trigger.
- Arrival sequence.
- Scheduler/executor configuration.
- Partition assignment.
- Retry attempt và backoff.
- Fault injection point.
- Checkpoint/savepoint reference.
- External response hoặc stub result.

### 14.1. Record/replay boundary

Ghi input ở boundary source và output ở boundary operator/sink cần điều tra. Không nhất thiết capture mọi object nội bộ. Chọn boundary đủ để tái tạo lỗi và đối chiếu output.

### 14.2. Mock external dependencies

Remote API, database và broker có thể thay đổi giữa lần chạy. Dùng recorded response hoặc deterministic stub để giữ behavior cần thiết. Nếu lỗi nằm ở connector/network, cần integration test với dependency tương ứng thay vì mock hết.

### 14.3. Replay không được gây side effect production

Chạy fixture vào sink sandbox hoặc fake sink. Không replay event tạo thanh toán, gửi email hoặc cập nhật production state nếu chưa có idempotency/isolation rõ ràng.

## 15. Synthetic data và bảo vệ dữ liệu

Không nên chia sẻ production payload thô nếu chứa thông tin cá nhân, bí mật hoặc dữ liệu khách hàng.

Các cách tạo fixture an toàn:

- Thay giá trị định danh bằng token ổn định.
- Giữ quan hệ equality/duplicate giữa các record.
- Giữ format, length và boundary value cần thiết.
- Giữ null, empty, malformed và Unicode nếu chúng liên quan.
- Giữ phân bố key/skew và timestamp relation.
- Thay payload nhạy cảm bằng dữ liệu tổng hợp có cùng cấu trúc.

### 15.1. Masking phải bảo toàn thuộc tính lỗi

Nếu lỗi do hai record cùng customer ID, masking độc lập mỗi dòng sẽ làm mất equality. Dùng tokenization nhất quán để cùng giá trị gốc được thay bằng cùng token.

Nếu lỗi do collation/case folding, hãy giữ các biến thể hoa/thường tương ứng. Nếu lỗi do decimal precision, giữ scale và magnitude gần boundary.

### 15.2. Không nhầm dữ liệu synthetic với dữ liệu production

Đánh dấu rõ fixture là synthetic, đã mask hay đã sanitize. Ghi phương pháp biến đổi và phiên bản generator để người khác hiểu giới hạn của reproduction.

### 15.3. Không đưa secret vào manifest

Manifest chỉ chứa tên cấu hình và reference an toàn. Không lưu credential, access token, private key hoặc connection string có password.

## 16. Manifest cho reproduction fixture

Fixture nên đi cùng manifest mô tả cách chạy:

```yaml
fixture:
  id: late-event-window-001
  description: "Late event arrives after the window watermark"
  synthetic: true
  schema_version: 2

source:
  name: orders-test-source
  partitions: [0]
  preserve_arrival_order: true

runtime:
  parallelism: 1
  operator_version: window-processor-v3
  clock_mode: virtual
  random_seed: 4172

semantics:
  event_time_field: eventTimeMillis
  watermark_millis: 11000
  allowed_lateness_millis: 0

oracle:
  type: missing-correction
  expected_event_ids: [evt-late-2]
```

Đây là manifest minh họa, không phải schema cấu hình bắt buộc của Flink hay Reactive Streams.

Manifest nên có:

- Fixture ID và mô tả lỗi.
- Schema/serializer version.
- Source position và arrival order.
- Graph/operator version.
- Parallelism/partition configuration.
- Clock/random seed.
- Checkpoint/state reference nếu cần.
- Failure oracle và expected result.
- Data classification/sanitization.

## 17. Ví dụ: thu nhỏ lỗi late event

Giả sử production job có lỗi: một event đến muộn sau khi watermark vượt window end, nhưng sink không nhận correction.

### 17.1. Dữ liệu ban đầu

Một capture lớn có nhiều account, nhiều giờ event và hàng nghìn record. Điều tra cho thấy chỉ cần giữ:

1. Một event bình thường trong window.
2. Một event tiến watermark qua window boundary.
3. Một event có event time cũ nhưng arrival sau watermark.

Fixture nhỏ:

```text
arrival=1, eventId=evt-1, key=A, eventTime=9000, value=10
arrival=2, eventId=evt-2, key=A, eventTime=11000, value=20
watermark=11000
arrival=3, eventId=evt-late-2, key=A, eventTime=9500, value=7

window=[0,10000)
allowedLateness=0
expected: late event follows the configured late-data policy
```

Điểm quan trọng là event evt-late-2 vẫn đến sau watermark dù event time của nó nằm trong window đã đóng. Nếu sort theo eventTime trước khi replay, lỗi có thể biến mất.

### 17.2. Failure oracle

Oracle có thể xác minh:

- Event late được phát vào side output theo policy; hoặc
- Sink nhận correction; hoặc
- Counter late-dropped tăng đúng nếu policy là drop.

Không nên chỉ kiểm tra số output tổng quát. Cần kiểm tra đúng policy đã cấu hình.

### 17.3. Thu nhỏ tiếp

Nếu bỏ evt-1 mà lỗi vẫn xảy ra, record này không cần cho failure. Nếu bỏ evt-2, watermark không vượt boundary và lỗi biến mất. Nếu đổi arrival order, lỗi biến mất. Như vậy fixture tối thiểu phải giữ event tiến watermark và event late tới sau.

## 18. Ví dụ Java 17: mô hình hóa fixture và failure oracle

Ví dụ sau giữ arrival order, event time, key và watermark riêng biệt. Oracle chỉ trả true khi event late xuất hiện sau watermark đã đóng window.

Lưu thành LateEventReproduction.java:

```java
import java.util.List;

public final class LateEventReproduction {
    record Event(
            String eventId,
            String key,
            long eventTime,
            long value) {}

    record Signal(
            int arrivalOrder,
            Event event,
            Long watermark) {}

    record Fixture(
            List<Signal> signals,
            long windowStart,
            long windowEnd,
            long allowedLateness) {
        Fixture {
            signals = List.copyOf(signals);
        }
    }

    static boolean hasLateEventAfterWindowClose(Fixture fixture) {
        long currentWatermark = Long.MIN_VALUE;
        boolean lateEventSeen = false;

        for (Signal signal : fixture.signals().stream()
                .sorted(java.util.Comparator.comparingInt(
                        Signal::arrivalOrder))
                .toList()) {
            if (signal.watermark() != null) {
                currentWatermark = Math.max(
                        currentWatermark, signal.watermark());
                continue;
            }

            Event event = signal.event();
            boolean belongsToWindow =
                    event.eventTime() >= fixture.windowStart()
                    && event.eventTime() < fixture.windowEnd();
            boolean beyondAllowedLateness =
                    currentWatermark
                    > fixture.windowEnd() + fixture.allowedLateness();

            if (belongsToWindow && beyondAllowedLateness) {
                lateEventSeen = true;
            }
        }
        return lateEventSeen;
    }

    public static void main(String[] args) {
        Fixture fixture = new Fixture(
                List.of(
                        new Signal(1,
                                new Event("evt-1", "A", 9_000, 10),
                                null),
                        new Signal(2,
                                new Event("evt-2", "A", 11_000, 20),
                                null),
                        new Signal(3, null, 11_000L),
                        new Signal(4,
                                new Event("evt-late-2", "A", 9_500, 7),
                                null)
                ),
                0,
                10_000,
                0
        );

        if (!hasLateEventAfterWindowClose(fixture)) {
            throw new AssertionError("Late-event condition was not reproduced");
        }
        System.out.println("Late-event condition reproduced");
    }
}
```

### 18.1. Giới hạn của ví dụ

- Oracle chỉ mô hình hóa điều kiện late event để minh họa fixture; nó chưa triển khai window engine hoặc sink correction thực.
- Trong runtime thật, watermark là signal riêng, không nhất thiết suy ra chỉ từ một event timestamp như đoạn code rút gọn.
- Nếu lỗi phụ thuộc partition watermark, idle partition hoặc checkpoint, fixture cần thêm các metadata đó.
- Test integration phải chạy operator/window implementation thật với cùng allowed lateness và trigger policy.

## 19. Thu nhỏ dữ liệu cho các nhóm lỗi khác

### 19.1. Duplicate hoặc replay

Giữ:

- Một event ID.
- Source position/offset.
- Hai lần delivery hoặc replay.
- Checkpoint/commit boundary liên quan.
- Sink idempotency key và trạng thái dedup.

Có thể bỏ các event khác nếu không ảnh hưởng offset progression hoặc checkpoint.

### 19.2. Sai thứ tự theo key

Giữ:

- Hai hoặc nhiều event cùng key.
- Sequence gốc.
- Partition mapping.
- Arrival/completion order gây lỗi.
- State trước event đầu tiên nếu cần.

Không cần giữ event của key độc lập trừ khi chúng tạo contention hoặc ảnh hưởng scheduler.

### 19.3. Hot key và backpressure

Giữ:

- Key chiếm tỷ lệ lớn.
- Producer/consumer rate ratio.
- Burst size.
- Buffer capacity.
- Parallelism và partition mapping.
- Sink latency hoặc blocking behavior.

Có thể giảm tổng record nhưng không làm mất tỷ lệ skew và burst pattern.

### 19.4. Race condition

Giữ:

- Tối thiểu các thread/task cạnh tranh.
- Shared state/resource.
- Interleaving gây lỗi.
- Barrier hoặc synchronization state.
- Executor/thread count tối thiểu làm lỗi xuất hiện.

Không tuần tự hóa test chỉ để đơn giản hóa fixture.

### 19.5. Schema/serialization

Giữ:

- Schema version.
- Field bị thiếu/null.
- Numeric boundary, decimal scale hoặc Unicode.
- Serializer configuration.
- Payload byte representation nếu lỗi ở binary encoding.

Rút gọn field không liên quan nhưng giữ nguyên field order/encoding nếu serializer phụ thuộc.

### 19.6. Memory leak/state growth

Giữ:

- Chuỗi event làm state tăng.
- TTL/cleanup configuration.
- Số key/cardinality.
- Kích thước state entry.
- Thời gian hoặc số chu kỳ cần để vượt ngưỡng.

Một fixture chỉ có ba record có thể không tái hiện memory leak tích lũy. Với lỗi loại này, cần workload nhỏ nhưng đủ dài hoặc mô hình state-growth test.

## 20. Đánh giá một fixture đã đủ nhỏ chưa

Fixture tốt không nhất thiết có ít record tuyệt đối nhất. Nó phải đạt các tiêu chí:

| Tiêu chí | Câu hỏi kiểm tra |
| --- | --- |
| Reproducibility | Có tái hiện lỗi ổn định không? |
| Causality | Có giữ điều kiện gây lỗi không? |
| Minimality | Có bỏ được record/field nào mà lỗi vẫn còn không? |
| Fidelity | Có giữ graph/config/metadata cần thiết không? |
| Determinism | Có kiểm soát clock, seed, arrival và scheduling không? |
| Isolation | Có chạy không gây side effect production không? |
| Privacy | Có thể chia sẻ an toàn không? |
| Portability | Người khác có thể chạy lại bằng manifest không? |
| Oracle quality | Có xác định đúng lỗi gốc không? |

### 20.1. 1-minimal và practical minimal

Một fixture 1-minimal là không thể xóa thêm một đơn vị theo phép giảm đã chọn mà vẫn tái hiện lỗi. Practical minimal có thể lớn hơn nhưng dễ hiểu, ổn định và dễ chạy hơn.

Trong dự án thực tế, fixture dễ đọc và ổn định thường có giá trị hơn một tập dữ liệu nhỏ hơn vài byte nhưng phụ thuộc lịch chạy mong manh.

### 20.2. Lưu cả fixture và cách tạo fixture

Nếu fixture được tạo bằng script, lưu generator/version/seed và manifest. Nếu fixture được sanitize từ production, lưu mô tả sanitization và các invariant cần bảo toàn.

## 21. Tích hợp fixture vào regression test

Khi đã tìm được fixture:

1. Lưu dữ liệu và manifest trong vị trí test fixture được quản lý.
2. Tạo test chạy graph/operator thật ở mức phù hợp.
3. Gắn failure oracle đã dùng trong quá trình thu nhỏ.
4. Xác minh test fail trước khi fix và pass sau khi fix.
5. Giữ test độc lập với network/production credentials.
6. Đặt timeout đủ rộng và điều khiển nondeterminism.
7. Ghi lại graph/operator version cần thiết.

### 21.1. Test phải chứng minh bản sửa

Một regression test hữu ích cần tái hiện lỗi trước bản sửa. Nếu test chỉ chạy qua với fixture mới mà chưa chứng minh nó fail trên implementation lỗi, có thể fixture không còn giữ điều kiện ban đầu.

### 21.2. Tránh fixture quá opaque

Đặt tên event có ý nghĩa, giải thích từng record cần thiết và ghi chú vì sao không thể bỏ. Fixture là tài liệu kỹ thuật cho người điều tra sau này.

### 21.3. Tách unit, operator và integration fixture

- Unit fixture kiểm tra predicate/transform logic.
- Operator fixture kiểm tra state, timer, ordering và backpressure ở một operator.
- Integration fixture kiểm tra connector, checkpoint, network và sink behavior.

Không cần chạy cluster đầy đủ cho mọi lỗi nếu unit/operator test đã đủ. Nhưng không thể dùng unit test thay cho connector/checkpoint bug.

## 22. Các lỗi thường gặp khi thu nhỏ dữ liệu

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ giữ payload, bỏ source metadata | Mất partition/order/offset gây lỗi. | Giữ source position và routing metadata. |
| Sort record trước khi replay | Xóa mất late arrival hoặc race order. | Lưu và replay arrival order riêng. |
| Xóa causal prefix | State không còn giống lúc lỗi. | Giữ setup event hoặc snapshot state. |
| Giảm partition tùy tiện | Hash mapping và interleaving thay đổi. | Giữ partition liên quan và mapping. |
| Chia đều key khi lỗi do skew | Không còn hot key. | Giữ phân bố key tương đối. |
| Chạy tuần tự để đơn giản hóa race | Lỗi concurrency biến mất. | Điều khiển interleaving bằng barrier/latch. |
| Rút timestamp về cùng một giá trị | Mất timer/window boundary. | Giữ quan hệ thời gian tương đối. |
| Thay mọi payload bằng cùng dummy | Mất equality/collision/boundary. | Sanitize bảo toàn thuộc tính liên quan. |
| Chỉ kiểm tra exit code | Nhầm lỗi mới với lỗi gốc. | Dùng failure oracle cụ thể. |
| Tin một lần chạy không lỗi | Loại nhầm candidate flaky. | Lặp nhiều lần và lưu reproduction rate. |
| Bỏ graph config/operator version | Không tái hiện cùng execution plan. | Lưu manifest graph/runtime. |
| Replay vào production sink | Tạo side effect thật hoặc duplicate. | Dùng sandbox/fake sink và idempotency. |

## 23. Quy trình tạo minimal reproduction dataset

### Bước 1 — Capture failure

Thu input, source position, graph/operator version, runtime config, clock, seed, partition, state/checkpoint và error/output symptom.

### Bước 2 — Viết failure oracle

Xác định predicate kiểm tra lỗi gốc ở đúng boundary.

### Bước 3 — Liệt kê invariant phải giữ

Ghi rõ key, order, causality, event time, watermark, partition, state prefix, concurrency và schema.

### Bước 4 — Replay nguyên bản

Chạy capture trước khi giảm để xác nhận harness có thể tái hiện lỗi.

### Bước 5 — Giảm record theo nhóm

Dùng delta debugging hoặc loại chunk theo key/window/partition nhưng luôn chạy lại oracle.

### Bước 6 — Shrink payload và metadata

Giảm field/giá trị không liên quan, giữ boundary, nullability, encoding và source identity cần thiết.

### Bước 7 — Giảm graph có kiểm soát

Chỉ loại operator/branch sau khi chứng minh không thuộc causal path và không ảnh hưởng scheduling/resource.

### Bước 8 — Làm replay deterministic

Điều khiển clock, seed, arrival sequence, executor, fault injection và external response.

### Bước 9 — Sanitize và tạo manifest

Mask dữ liệu nhạy cảm, ghi schema, config, graph version, oracle và cách chạy.

### Bước 10 — Đưa vào regression suite

Chứng minh fixture fail trước fix, pass sau fix và chạy ổn định trong CI.

## 24. Bài tập tự đánh giá

**Bài A — Minimality.** Fixture ít record nhất có luôn là fixture tốt nhất không?

**Gợi ý:** Không. Nó phải tái hiện ổn định và giữ đúng điều kiện cấu trúc; practical minimal có thể lớn hơn 1-minimal.

**Bài B — Ordering.** Một lỗi do late event. Có nên sort fixture theo event time trước khi replay không?

**Gợi ý:** Không. Phải giữ arrival order và event time riêng để event cũ vẫn đến sau watermark.

**Bài C — State.** Vì sao một event kích hoạt lỗi có thể cần giữ thêm các event trước đó?

**Gợi ý:** Prefix có thể tạo state mà event kích hoạt phụ thuộc vào.

**Bài D — Partition.** Lỗi chỉ xảy ra với một hot key. Nếu giảm dữ liệu nhưng chia đều các key, điều gì xảy ra?

**Gợi ý:** Mất skew và có thể làm lỗi biến mất.

**Bài E — Concurrency.** Vì sao chạy lại tuần tự không đủ để tái hiện race?

**Gợi ý:** Tuần tự hóa loại bỏ interleaving giữa task cạnh tranh.

**Bài F — Oracle.** Vì sao chỉ kiểm tra process exit code khác 0 là chưa đủ?

**Gợi ý:** Fixture có thể gây lỗi khác với lỗi ban đầu. Oracle phải kiểm tra error signature hoặc symptom cụ thể.

**Bài G — Privacy.** Khi mask customer ID, vì sao cần tokenization nhất quán?

**Gợi ý:** Giữ quan hệ equality giữa record để keyBy/join/dedup vẫn hoạt động như fixture gốc.

**Bài H — Replay.** Manifest nên lưu những thông tin nào ngoài payload?

**Gợi ý:** Graph/operator version, schema, partition/offset, arrival order, clock/seed, checkpoint/state, runtime config và failure oracle.

## 25. Ghi nhớ

**Dữ liệu tái hiện tốt là dữ liệu nhỏ nhất còn giữ được điều kiện gây lỗi, không đơn thuần là dữ liệu có ít dòng nhất.** Hãy bắt đầu bằng failure oracle rõ ràng, xác định invariant cần bảo toàn rồi giảm dữ liệu theo từng nhóm.

Giữ đúng thứ tự, key/partition, state prefix, timestamp/watermark, concurrency và graph configuration nếu chúng tham gia failure. Dùng deterministic replay, virtual clock, seed và manifest để người khác chạy lại được. Sanitize payload nhưng bảo toàn quan hệ và boundary value. Cuối cùng, chứng minh fixture fail trước bản sửa và pass sau bản sửa để biến kết quả điều tra thành regression test đáng tin cậy.
