# Trật tự cục bộ, trật tự theo khóa và giới hạn trật tự toàn cục

Trong một pipeline dataflow, các node có thể chạy đồng thời trên nhiều thread, process hoặc máy. Song song hóa tăng throughput nhưng đặt ra câu hỏi: khi nhiều event cùng cập nhật dữ liệu, thứ tự nào phải được giữ?

Một hệ thống có thể giữ thứ tự trong một worker nhưng không giữ thứ tự giữa các worker. Nó cũng có thể bảo đảm các event của cùng một tài khoản đi theo đúng thứ tự, trong khi event của hai tài khoản khác nhau được xử lý song song. Nếu nghiệp vụ yêu cầu mọi event trong toàn hệ thống có một thứ tự duy nhất, hệ thống cần cơ chế phối hợp mạnh hơn và thường phải trả giá bằng độ trễ, throughput hoặc tính sẵn sàng.

Ba phạm vi cần phân biệt:

- **Trật tự cục bộ (local order):** thứ tự được giữ trong một thread, process, queue hoặc partition cụ thể.
- **Trật tự theo khóa (per-key order):** các event có cùng key được xử lý theo một thứ tự xác định; các key khác nhau có thể chạy song song.
- **Trật tự toàn cục (global order):** mọi event trong phạm vi đã định đều có một thứ tự tổng duy nhất, kể cả khi chúng đến từ nhiều nguồn và nhiều node.

Bài học thuộc chương **Thực thi phân tán** của module DATAFLOW_PROGRAMMING. Trọng tâm là hiểu phạm vi bảo đảm thứ tự, mô hình hóa quan hệ nhân quả, chọn partition key, xử lý sequence/retry/rebalance và xác định khi nào cần sequencer hoặc log có thứ tự toàn cục.

## 1. Vì sao thứ tự quan trọng trong dataflow?

Giả sử một tài khoản có số dư ban đầu 100.000 đồng. Hai event được gửi tới pipeline: E1 cộng 50.000 đồng, E2 trừ 30.000 đồng. Với phép cộng/trừ đơn giản, số dư cuối là 120.000 đồng dù thứ tự nào được áp dụng.

Nhưng nhiều nghiệp vụ có điều kiện phụ thuộc trạng thái:
- E1 khóa tài khoản.
- E2 chuyển tiền từ tài khoản.
- E3 mở khóa tài khoản.

Nếu E2 chạy trước E1, giao dịch có thể được chấp nhận dù thứ tự nghiệp vụ yêu cầu tài khoản đã bị khóa. Nếu E1 chạy sau E2, hệ thống đã tạo một hiệu ứng không thể chỉ sửa bằng cách sắp xếp lại output.

| Nghiệp vụ | Vì sao cần thứ tự? |
|---|---|
| Số dư tài khoản | Debit/credit phải tuân theo quy tắc giao dịch và kiểm tra số dư |
| Trạng thái đơn hàng | Không được chuyển từ SHIPPED về PAID do event cũ đến muộn |
| Inventory | Đặt hàng và hoàn kho cần phối hợp theo SKU hoặc kho |
| User session | Login, logout và refresh token có quan hệ trước/sau |
| CDC từ database | Thay đổi cùng row cần được áp dụng đúng thứ tự commit |
| State machine | Chuyển trạng thái chỉ hợp lệ từ một số trạng thái trước đó |

Không phải mọi event đều cần thứ tự toàn cục. Cần xác định chính xác phạm vi dữ liệu mà thứ tự ảnh hưởng tới correctness.

## 2. Ba phạm vi trật tự

~~~mermaid
flowchart TD
    I["Incoming events"] --> L["Local queue / worker"]
    I --> P["Partition by key"]
    P --> K1["Key A: ordered"]
    P --> K2["Key B: ordered"]
    K1 --> G["Global sequencer / ordered log"]
    K2 --> G
    G --> O["One total order"]
~~~

| Phạm vi | Bảo đảm | Có thể song song ở đâu? |
|---|---|---|
| **Cục bộ** | Một execution context xử lý theo thứ tự đã nhận | Giữa các queue/process độc lập |
| **Theo khóa** | Cùng key có thứ tự; key khác nhau độc lập | Giữa các key hoặc partition |
| **Toàn cục** | Mọi event trong phạm vi có một thứ tự tổng | Có thể chạy song song một số bước, nhưng commit/visibility phải được phối hợp |

Một queue FIFO trong một process chỉ bảo đảm thứ tự lấy phần tử khỏi queue đó. Nó không tự bảo đảm thứ tự giữa hai queue, hai process hoặc hai broker partition. Một partitioned log có thể bảo đảm thứ tự trong từng partition nhưng không mặc nhiên tạo ra thứ tự tổng giữa tất cả partition.

## 3. Thứ tự nhận, xử lý và hoàn tất

Cần phân biệt ba mốc:

1. **Arrival/ingestion order:** thứ tự event được nhận ở một ranh giới cụ thể.
2. **Processing/start order:** thứ tự worker bắt đầu xử lý.
3. **Completion/commit order:** thứ tự xử lý hoàn tất hoặc kết quả được commit.

~~~mermaid
sequenceDiagram
    participant Q as Queue
    participant W1 as Worker 1
    participant W2 as Worker 2
    Q->>W1: E1
    Q->>W2: E2
    W2-->>Q: E2 hoàn tất trước
    W1-->>Q: E1 hoàn tất sau
~~~

Queue có thể giao E1 trước E2 nhưng nếu hai worker xử lý đồng thời, E2 vẫn có thể hoàn tất trước E1. Nếu downstream chỉ quan sát output sau khi hoàn tất, nó có thể thấy thứ tự ngược.

Nếu cần giữ completion order, FIFO ở đầu vào là chưa đủ. Có thể cần một worker tuần tự, sequence number và reorder buffer, commit coordinator chờ các sequence trước hoặc một log có thứ tự commit.

Một hệ thống có thể cho phép xử lý song song nhưng chỉ công bố kết quả theo sequence; hoặc bắt buộc cả xử lý và commit tuần tự. Hãy xác định thứ tự nghiệp vụ thực sự cần.

## 4. Event time không tự tạo ra thứ tự xử lý đúng

Timestamp trong event thường biểu thị lúc sự kiện xảy ra, không nhất thiết là thứ tự event được nhận hoặc commit.

Ví dụ E1 có event time 10:00:01 nhưng bị trễ mạng; E2 có event time 10:00:02 và đến trước. Worker nhận E2 trước E1. Nếu pipeline xử lý ngay theo arrival order, E2 có thể được áp dụng trước. Nếu nghiệp vụ cần event-time order, hệ thống phải buffer và sắp xếp trong một phạm vi/window, chờ watermark hoặc áp dụng chính sách late event.

Timestamp cũng có giới hạn:
- Đồng hồ giữa các máy có thể lệch.
- Hai event có thể có timestamp bằng nhau.
- Timestamp nguồn có thể được ghi trước khi event thực sự commit.
- Nguồn có thể retry event cũ sau event mới.
- Clock có thể bị điều chỉnh.

Timestamp đơn lẻ không phải bằng chứng đủ để xác lập thứ tự nhân quả hoặc thứ tự commit toàn cục.

## 5. Quan hệ nhân quả và partial order

Trong hệ phân tán, không phải mọi cặp event đều có quan hệ trước/sau. Nếu E2 được tạo ra vì E1, ta nói E1 xảy ra trước E2 theo quan hệ nhân quả (happens-before).

Một số quy tắc thường dùng:
- Hai thao tác trên cùng một thread có thứ tự chương trình.
- Gửi message xảy ra trước khi message đó được nhận.
- Quan hệ trước/sau có tính bắc cầu.
- Hai event độc lập có thể không so sánh được theo nhân quả.

~~~mermaid
flowchart LR
    A["E1: tạo đơn"] --> B["E2: xác nhận đơn"]
    A --> C["E3: gửi email"]
    B --> D["E4: xuất kho"]
    C -.->|"Không có quan hệ bắt buộc"| D
~~~

E2 và E3 đều phụ thuộc E1 nhưng có thể độc lập. E4 phụ thuộc E2. Hệ thống có thể chạy E2 và E3 song song, miễn E1 xảy ra trước cả hai và E4 chỉ chạy sau E2.

Đây là **partial order**: chỉ một số cặp event bị ràng buộc. **Total order** đặt mọi cặp event vào một thứ tự, kể cả khi chúng độc lập về nhân quả. Thêm thứ tự tổng có thể đơn giản hóa consumer nhưng tạo phối hợp không cần thiết.

## 6. Trật tự cục bộ: FIFO và single-thread execution

Cách đơn giản để giữ thứ tự trong một phạm vi là đưa event vào queue FIFO và dùng một consumer tuần tự.

~~~mermaid
flowchart LR
    P["Producer"] --> Q["FIFO queue"]
    Q --> W["Single worker"]
    W --> O["Ordered output"]
~~~

Ưu điểm:
- Dễ hiểu và dễ kiểm thử.
- Thứ tự xử lý theo thứ tự queue giao event.
- Không cần lock quanh state nếu chỉ worker đó sở hữu state.
- Phù hợp với state machine hoặc một partition nhỏ.

Giới hạn:
- Throughput của một queue bị giới hạn bởi một consumer tuần tự.
- Một event chậm làm các event sau chờ (head-of-line blocking).
- Nhiều queue độc lập không có thứ tự chung.
- Nếu producer đồng thời, thứ tự enqueue giữa các producer phải được xác định tại điểm đồng bộ; không thể suy ra từ thời điểm gọi hàm ở các thread khác nhau.

FIFO chỉ có nghĩa khi xác định rõ điểm ghi nhận thứ tự. Queue có thể bảo đảm thứ tự enqueue thành công; nó không thể biết hai producer nào “thực sự gửi trước” nếu không có sequence hoặc coordinator chung.

## 7. Trật tự theo khóa: song song giữa key, tuần tự trong cùng key

Trong nhiều dataflow, key là tài khoản, đơn hàng, thiết bị, user hoặc SKU. Ta phân phối event theo key để mọi event cùng key đi đến cùng owner.

~~~mermaid
flowchart TD
    I["Events"] --> K["Extract key"]
    K --> H["Partition / route"]
    H --> P0["Partition 0<br/>Key A, C"]
    H --> P1["Partition 1<br/>Key B, D"]
    P0 --> W0["Sequential worker"]
    P1 --> W1["Sequential worker"]
~~~

Nếu tất cả event của key A đi vào cùng một partition và partition xử lý tuần tự, thứ tự của A được giữ. Key B có thể chạy ở partition khác cùng lúc.

Ví dụ:
- AC-7: E1, E2, E3.
- AC-8: F1, F2.

Hệ thống cần giữ E1 → E2 → E3 và F1 → F2. Không nhất thiết phải xác định E1 xảy ra trước hay F1 xảy ra trước nếu hai tài khoản độc lập.

### 7.1. Chọn partition key

Key phải đại diện cho phạm vi state hoặc invariant cần bảo vệ:

| Dữ liệu | Key thường dùng |
|---|---|
| Số dư | accountId |
| Trạng thái đơn | orderId |
| Tồn kho | (warehouseId, sku) |
| Session | sessionId/userId tùy mô hình |
| Thiết bị IoT | deviceId |
| Counter theo tenant | tenantId |

Chọn key quá rộng làm giảm song song. Dùng một key cố định cho mọi giao dịch sẽ tuần tự hóa toàn hệ thống. Chọn key quá hẹp có thể chia một invariant thành nhiều owner và làm mất khả năng bảo vệ nó.

### 7.2. Hash partitioning và thứ tự

Một cách định tuyến:

~~~text
partition = hash(key) mod partitionCount
~~~

Mọi event cùng key phải dùng cùng quy tắc canonicalization, hash và partition mapping. Nếu một phiên bản producer chuẩn hóa key khác phiên bản còn lại, cùng một entity có thể đi tới hai partition.

Thay đổi số partition cũng có thể làm một key chuyển owner. Khi đó cần quy trình rebalance/handoff để không có hai owner cùng cập nhật state hoặc event mới vượt qua event cũ.

## 8. Per-key order cần sequence khi có nhiều producer

Định tuyến cùng key tới một partition chưa chắc đủ nếu nhiều producer gửi event đồng thời hoặc retry qua nhiều đường.

Một hợp đồng có thể gắn sequence tăng dần cho từng key:

~~~text
(accountId=AC-7, sequence=41, event=Debit)
(accountId=AC-7, sequence=42, event=Credit)
(accountId=AC-7, sequence=43, event=Freeze)
~~~

Consumer theo dõi nextExpectedSequence:
- Sequence bằng giá trị mong đợi: xử lý và tăng expected.
- Sequence nhỏ hơn expected: duplicate hoặc replay; deduplicate theo hợp đồng.
- Sequence lớn hơn expected: có gap; buffer hoặc yêu cầu replay sequence còn thiếu.

Sequence phải được cấp bởi một authority duy nhất cho phạm vi key hoặc cơ chế phối hợp tương đương. Nếu hai producer tự tăng counter cục bộ, cả hai có thể phát sequence 42.

Cần xác định sequence đại diện cho thứ tự producer tạo event, thứ tự server chấp nhận, thứ tự commit vào log hay thứ tự nghiệp vụ do coordinator quyết định. Đây là các mốc khác nhau; hãy chọn một mốc làm hợp đồng.

## 9. Reorder buffer và xử lý sequence gap

Nếu message đến sai thứ tự, consumer có thể tạm giữ message có sequence lớn hơn sequence mong đợi.

Ví dụ expected = 10:
- Nhận 11: buffer, chưa áp dụng.
- Nhận 10: xử lý 10, sau đó lấy 11 ra xử lý.
- Nhận 12: xử lý tiếp nếu expected đã là 12.

~~~mermaid
flowchart TD
    M["Receive message(seq)"] --> C{"seq == expected?"}
    C -->|Yes| A["Apply message"]
    A --> I["expected = expected + 1"]
    I --> B["Drain buffered next sequence"]
    C -->|seq > expected| Q["Buffer / request missing"]
    C -->|seq < expected| D["Duplicate / stale"]
~~~

Reorder buffer cần giới hạn:
- Max số message và max bytes.
- Max gap hoặc thời gian chờ.
- Timeout cho sequence bị thiếu.
- Chính sách khi gap không thể lấp đầy.
- Cách khôi phục từ durable log hoặc source.

Không buffer vô hạn để chờ một sequence bị mất. Nếu gap kéo dài, hệ thống cần retry, replay, báo lỗi partition hoặc chuyển sang trạng thái cần reconciliation.

## 10. Trật tự trong broker và log phân vùng

Nhiều broker phân phối message vào partition. Thứ tự thường được bảo đảm trong phạm vi một partition theo quy tắc broker, còn các partition khác xử lý độc lập.

Khi producer gửi cùng key, partitioner thường đưa chúng vào cùng partition. Consumer group giao mỗi partition cho một consumer tại một thời điểm theo mô hình phổ biến; tuy nhiên, ứng dụng vẫn có thể phá thứ tự nếu dispatch message của partition sang nhiều worker bất đồng bộ rồi commit offset không đúng cách.

Cần kiểm tra:
- Producer retry có giữ idempotence và ordering theo cấu hình broker không?
- Key có được partition ổn định không?
- Có nhiều in-flight request làm thay đổi thứ tự gửi không?
- Consumer có xử lý tuần tự theo partition không?
- Offset được commit sau khi xử lý xong hay ngay khi nhận?
- Rebalance có drain/commit state trước khi chuyển ownership không?

**Offset của hai partition không phải một global sequence.** Offset 100 ở partition 0 và offset 100 ở partition 1 không cho biết event nào xảy ra trước trên toàn hệ thống.

## 11. Trật tự toàn cục: khi nào thực sự cần?

Global order nghĩa là mọi event thuộc một phạm vi đều có một thứ tự tổng duy nhất. Ví dụ một sổ cái đơn nhất có thể cần thứ tự commit để tạo một chuỗi giao dịch có thể kiểm toán. Nhưng nhiều nghiệp vụ chỉ cần thứ tự theo tài khoản hoặc theo đơn hàng.

Một global order thường cần:
- Một sequencer nhận mọi event và cấp global sequence.
- Một leader ghi vào ordered log duy nhất.
- Một replicated log dùng consensus để thống nhất thứ tự commit.
- Một transaction coordinator cung cấp serialization cho các giao dịch xung đột.
- Một dịch vụ trung tâm làm điểm quyết định thứ tự nghiệp vụ.

~~~mermaid
flowchart LR
    A["Producer A"] --> S["Global sequencer"]
    B["Producer B"] --> S
    C["Producer C"] --> S
    S --> L["Ordered log<br/>seq 1, 2, 3..."]
    L --> W["Consumers"]
~~~

Ưu điểm:
- Có một thứ tự tổng để replay và audit.
- Consumer không cần tự hòa giải thứ tự giữa nhiều partition.
- Dễ xác định một commit order duy nhất trong phạm vi được quản lý.

Đánh đổi:
- Sequencer hoặc log có thể trở thành bottleneck.
- Mọi event phải phối hợp qua cùng điểm thứ tự.
- Replication/consensus thêm network round trips.
- Khi leader mất, cần bầu/chọn leader mới và fencing leader cũ.
- Partition/network failure có thể ảnh hưởng availability tùy consistency model.

Global order không tự làm cho mọi side effect exactly-once. Vẫn cần transaction, idempotency, offset/commit protocol và xử lý retry.

## 12. Total order khác với causal order và linearizability

Ba khái niệm này liên quan nhưng không đồng nghĩa:

- **Causal order:** giữ quan hệ nhân quả; event độc lập có thể không có thứ tự bắt buộc.
- **Total order:** mọi event trong phạm vi đều được xếp vào một chuỗi, kể cả các event độc lập.
- **Linearizability:** mỗi thao tác có thể được xem như xảy ra tại một thời điểm duy nhất nằm giữa lúc gọi và lúc trả kết quả, đồng thời tôn trọng real-time order của các thao tác không chồng lấn.

Một ordered log có total order cho các record được commit vào log. Điều đó không tự bảo đảm một API đọc/ghi state bên ngoài là linearizable. Cần bảo đảm việc thực thi và công bố kết quả tuân theo cùng thứ tự/transaction semantics.

Nếu yêu cầu chỉ là các thao tác có quan hệ nhân quả không bị đảo, causal ordering có thể đủ và ít phối hợp hơn global total order.

## 13. Lamport clock và vector clock

### 13.1. Lamport clock

Lamport logical clock gắn một counter vào event. Khi process tạo event nội bộ, nó tăng counter. Khi gửi message, nó gửi kèm timestamp. Khi nhận message có timestamp T, process cập nhật:

~~~text
L = max(localClock, receivedTimestamp) + 1
~~~

Nếu A xảy ra trước B theo happens-before thì L(A) < L(B). Nhưng chiều ngược lại không đúng: L(A) < L(B) không chứng minh A gây ra B.

Nếu cần tạo thứ tự tổng xác định từ Lamport timestamp, có thể ghép thêm process ID để tie-break. Thứ tự đó là một total extension có tính xác định, nhưng không tự thay thế consensus hoặc xác nhận thứ tự commit nghiệp vụ.

### 13.2. Vector clock

Vector clock lưu một counter cho mỗi process/actor liên quan. So sánh hai vector có thể xác định:
- A trước B nếu mọi thành phần của A không lớn hơn B và ít nhất một thành phần nhỏ hơn.
- B trước A theo quy tắc đối xứng.
- Hai vector không so sánh được: event concurrent theo thông tin nhân quả đã quan sát.

Vector clock hữu ích để phát hiện concurrent updates và conflict. Nhưng kích thước vector tăng theo số actor, việc membership thay đổi phức tạp, và nó không tự tạo một global order duy nhất.

| Cơ chế | Thể hiện | Tự tạo global total order? |
|---|---|---|
| Wall-clock timestamp | Thời điểm theo đồng hồ | Không |
| Lamport clock | Một thứ tự phù hợp với happens-before | Không; cần tie-break và vẫn không quyết định commit |
| Vector clock | Quan hệ nhân quả và concurrency | Không |
| Partition offset | Thứ tự trong một partition | Không |
| Consensus-backed ordered log | Thứ tự commit trong phạm vi log | Có, trong phạm vi log |

## 14. Thứ tự và throughput: tuần tự hóa đúng phạm vi

Một node xử lý tuần tự có throughput tối đa bị giới hạn bởi thời gian xử lý trung bình mỗi event. Nếu một worker xử lý 2 ms/event, giới hạn lý thuyết đơn giản khoảng 500 event/giây trước khi tính overhead.

Nếu có 100 key độc lập và mỗi key được xử lý tuần tự trên owner riêng, hệ thống có thể xử lý song song giữa các key. Nhưng một hot key nhận 20.000 event/giây vẫn có thể nghẽn dù toàn cluster còn CPU.

Các chiến lược:
- Partition theo key để giữ thứ tự và scale giữa key.
- Tách bước stateless trước/sau phần stateful.
- Batch các event cùng key khi semantics cho phép.
- Dùng sharding nội bộ cho phép tính có thể kết hợp bằng associative aggregation.
- Giảm fan-out và tránh global lock.
- Chỉ yêu cầu global ordering ở ranh giới commit thật sự cần thiết.

Không chia một key nóng thành nhiều partition nếu invariant cần một thứ tự duy nhất cho key đó, trừ khi có thể đổi mô hình nghiệp vụ hoặc dùng hai giai đoạn tổng hợp có semantics rõ.

## 15. Fan-in: hợp nhất nhiều nhánh có thứ tự như thế nào?

Một node downstream có thể nhận event từ nhiều upstream partition. Mỗi partition có thứ tự riêng, nhưng khi merge, hệ thống cần quyết định cách xen kẽ event.

Các lựa chọn:
- **Arrival order:** xử lý theo thứ tự message tới node merge; đơn giản nhưng phụ thuộc network/scheduling.
- **Timestamp order:** sắp theo event time; cần xử lý clock skew, timestamp trùng và late data.
- **Per-key sequence:** giữ thứ tự theo key sau merge; cần sequence authority và reorder buffer.
- **Global sequence:** merge theo một sequencer/log chung.
- **Causal merge:** chỉ bắt buộc quan hệ nhân quả, cho phép event concurrent theo nhiều thứ tự hợp lệ.

Nếu downstream chỉ tính tổng bằng phép cộng giao hoán và kết hợp được, thứ tự xen kẽ có thể không ảnh hưởng kết quả cuối. Nhưng nếu downstream là state machine, kiểm tra điều kiện hoặc phát side effect, thứ tự có thể thay đổi kết quả.

Khi cần tie-break timestamp, hãy chọn quy tắc ổn định như (eventTime, sourceId, sourceSequence). Quy tắc này tạo thứ tự xác định để replay; nó không chứng minh thứ tự đó là thứ tự xảy ra thật ngoài đời.

## 16. Retry, duplicate và idempotency dưới yêu cầu ordering

Ordering không loại bỏ duplicate. Một event có thể được xử lý, nhưng ACK bị mất; producer hoặc broker gửi lại event đó.

Một consumer theo key có thể giữ:
- lastAppliedSequence.
- Event ID đã xử lý trong retry horizon.
- Version state đã commit.
- Offset/sequence đã xác nhận.

Khi nhận event:
- Sequence nhỏ hơn hoặc bằng last applied có thể là duplicate/stale; kiểm tra event ID và hợp đồng.
- Sequence đúng kế tiếp có thể được áp dụng.
- Sequence lớn hơn expected cho thấy gap.
- Cùng sequence nhưng payload khác là conflict cần báo lỗi, không nên âm thầm bỏ qua.

Idempotency nên được bảo vệ cùng transaction với state update hoặc bằng một cơ chế commit tương đương. Nếu lưu dedup marker riêng rồi cập nhật business state ở bước khác, crash giữa hai bước vẫn có thể tạo sai lệch.

## 17. Rebalance, failover và fencing owner

Per-key ordering thường dựa trên giả định chỉ có một owner ghi state của key tại một thời điểm. Khi worker chết hoặc partition được chuyển, có thể xuất hiện owner cũ và owner mới cùng hoạt động trong thời gian ngắn.

Một cơ chế fencing có thể gắn epoch/generation vào ownership:
- Mỗi lần partition được cấp cho owner mới, epoch tăng.
- Write phải mang epoch hiện tại.
- Storage hoặc coordinator từ chối write từ epoch cũ.
- Owner mới restore state và input progress trước khi tiếp tục.

Nếu không fencing, owner cũ bị partition khỏi coordinator nhưng vẫn ghi được vào storage; owner mới cũng ghi, tạo split-brain và phá thứ tự.

Quy trình handoff cần xác định:
1. Điểm dừng nhận input mới.
2. Drain hoặc checkpoint event đang xử lý.
3. Commit offset/state nhất quán.
4. Tăng ownership epoch.
5. Restore tại owner mới.
6. Bắt đầu nhận event tiếp theo.
7. Từ chối write của owner cũ.

## 18. Ví dụ Java 17: giữ thứ tự theo key, chạy song song giữa partition

Ví dụ dưới đây định tuyến event theo key vào một trong hai single-thread executor. Các event của cùng key luôn đi tới cùng partition và được thực thi tuần tự. Hai partition có thể chạy song song.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class PerKeyOrderingDemo {
    record Event(String key, int sequence, String action) {}

    public static void main(String[] args) throws InterruptedException {
        int partitionCount = 2;
        ExecutorService[] partitions = new ExecutorService[partitionCount];

        for (int i = 0; i < partitionCount; i++) {
            partitions[i] = Executors.newSingleThreadExecutor();
        }

        Event[] events = {
                new Event("A", 1, "create"),
                new Event("B", 1, "create"),
                new Event("A", 2, "update"),
                new Event("B", 2, "update"),
                new Event("A", 3, "close")
        };

        CountDownLatch completed = new CountDownLatch(events.length);

        try {
            for (Event event : events) {
                int partition = Math.floorMod(
                        event.key().hashCode(), partitionCount);

                partitions[partition].submit(() -> {
                    try {
                        System.out.printf(
                                "key=%s seq=%d action=%s thread=%s%n",
                                event.key(),
                                event.sequence(),
                                event.action(),
                                Thread.currentThread().getName()
                        );
                    } finally {
                        completed.countDown();
                    }
                });
            }

            completed.await();
        } finally {
            for (ExecutorService partition : partitions) {
                partition.shutdown();
            }
        }
    }
}
~~~

Lưu thành **PerKeyOrderingDemo.java**, biên dịch bằng **javac PerKeyOrderingDemo.java** rồi chạy **java PerKeyOrderingDemo** (Java 17 trở lên). Thứ tự log giữa key A và B có thể xen kẽ khác nhau, nhưng trong mỗi key, sequence được xử lý theo thứ tự submit: A là 1 → 2 → 3; B là 1 → 2.

**Điều ví dụ bảo đảm:**
- Mỗi key luôn được định tuyến theo cùng một hàm partition.
- Một single-thread executor xử lý tuần tự các task đã submit vào partition.
- Các key ở hai partition khác nhau có thể chạy đồng thời.
- Một partition có thể chứa nhiều key; các key đó cũng bị tuần tự hóa với nhau.

**Giới hạn quan trọng:**
- Thứ tự được bảo đảm là thứ tự submit vào executor từ vòng lặp producer đơn này. Nếu nhiều producer submit đồng thời, thứ tự giữa chúng cần được xác lập bằng sequence hoặc coordinator.
- Đây là một JVM, không phải cơ chế ordering phân tán.
- Ví dụ không xử lý duplicate, sequence gap, persistence, rebalance hoặc fencing.
- Tăng/giảm partition count có thể đổi mapping key; hệ thống thật cần handoff state và ownership an toàn.

## 19. Kiểm thử ordering

Kiểm thử nên xác nhận phạm vi bảo đảm, không chỉ kiểm tra một output cuối.

Các tình huống cần thử:
1. **Local FIFO:** một producer gửi E1, E2, E3; xác nhận consumer xử lý theo thứ tự queue.
2. **Concurrent producers:** nhiều producer cùng gửi một key; xác nhận sequence authority quyết định thứ tự.
3. **Per-key isolation:** key A giữ thứ tự dù key B chạy chậm hoặc nhanh.
4. **Completion reordering:** task E2 hoàn tất trước E1; xác nhận publish/commit vẫn theo hợp đồng nếu cần.
5. **Sequence gap:** nhận 12 trước 11; buffer và timeout hoạt động đúng.
6. **Duplicate:** gửi lại sequence đã commit; state không bị áp dụng lần hai.
7. **Conflicting duplicate:** cùng sequence nhưng payload khác phải được phát hiện.
8. **Partition rebalance:** chuyển key sang owner mới không có hai writer hợp lệ đồng thời.
9. **Stale owner:** write mang epoch cũ bị fencing.
10. **Cross-partition merge:** kiểm tra quy tắc arrival, timestamp, causal hoặc global order.
11. **Clock skew/late event:** timestamp không được coi là thứ tự nhân quả tuyệt đối.
12. **Recovery:** restart từ offset/checkpoint không bỏ sót hoặc đảo event.

## 20. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Cho rằng FIFO ở một queue là global order | Các queue/partition khác vẫn chạy độc lập | Ghi rõ phạm vi ordering |
| Cho rằng arrival order là completion order | Worker song song hoàn tất đảo thứ tự | Reorder buffer hoặc ordered commit |
| Dùng timestamp làm sequence duy nhất | Clock skew và timestamp trùng gây đảo/conflict | Sequence/offset theo authority |
| Partition theo key không ổn định | Cùng entity đi tới nhiều owner | Canonical key và partitioner nhất quán |
| Nhiều producer tự cấp sequence | Trùng sequence hoặc xung đột | Sequence authority theo key |
| Dispatch một partition sang nhiều worker không kiểm soát | Output cùng key có thể hoàn tất sai thứ tự | Serial executor hoặc ordered commit |
| Commit offset trước khi xử lý xong | Crash có thể làm mất event | Commit theo tiến độ đã xử lý |
| Buffer sequence gap không giới hạn | Memory tăng vô hạn | Giới hạn bytes/count và timeout |
| Rebalance không drain/fence owner cũ | Hai worker cùng ghi state | Epoch/fencing và handoff |
| Dùng global order cho mọi dữ liệu | Bottleneck và phối hợp không cần thiết | Chỉ tuần tự hóa phạm vi invariant |
| Dùng Lamport/vector clock như consensus | Nhầm causality với thứ tự commit | Dùng log/consensus khi cần total commit order |
| Retry không idempotent | Event đúng thứ tự nhưng side effect lặp | Event ID, dedup và transaction |

## 21. Quy trình chọn mức ordering

Trước khi triển khai pipeline phân tán, hãy trả lời:

1. **Invariant nào cần bảo vệ?** Tài khoản, đơn hàng, SKU, tenant hay toàn hệ thống?
2. **Thứ tự nào cần giữ?** Arrival, start, completion, commit, event time hay causal order?
3. **Phạm vi nhỏ nhất đủ đúng là gì?** Một queue, key, partition, tenant hay global log?
4. **Ai cấp sequence?** Producer, partition leader, broker hay coordinator?
5. **Partition key có ổn định không?** Canonicalization, hash và partition mapping ra sao?
6. **Nhiều producer cùng key thì sao?** Sequence authority và conflict resolution là gì?
7. **Gap và duplicate xử lý thế nào?** Buffer, replay, timeout và idempotency ra sao?
8. **Fan-in merge theo quy tắc nào?** Arrival, timestamp, causal hay global sequence?
9. **Failover/rebalance có fencing không?** Owner cũ có thể tiếp tục ghi không?
10. **Có thực sự cần global total order không?** Chi phí sequencer/consensus có phù hợp SLA?
11. **State và offset commit ra sao?** Recovery có giữ đúng thứ tự và không xử lý lặp ngoài hợp đồng?
12. **Metrics nào chứng minh ordering?** Sequence gap, reorder depth, stale owner writes, duplicate và commit lag.

Một thiết kế tốt giữ thứ tự đúng nơi có invariant, đồng thời cho phép các phần độc lập chạy song song.

## 22. Bài tập vận dụng

Một hệ thống xử lý giao dịch có hai tài khoản AC-1 và AC-2. Event được gửi từ ba producer và đi vào hai broker partition. Yêu cầu nghiệp vụ:

- Event của cùng tài khoản phải được áp dụng theo sequence.
- Hai tài khoản có thể xử lý song song.
- Dashboard chỉ cần số dư mới nhất.
- Sổ cái kiểm toán cần một thứ tự commit duy nhất cho toàn bộ giao dịch.
- Producer có thể retry khi ACK bị mất.

**Câu hỏi:**

1. Nên chọn key nào để partition nhằm giữ thứ tự theo tài khoản?
2. Vì sao offset của hai partition không tạo ra một global order?
3. Cơ chế nào phát hiện event cùng tài khoản bị đến sai thứ tự?
4. Nếu sequence 12 đến trước 11, consumer nên làm gì?
5. Dashboard có nhất thiết cần global order không?
6. Nếu sổ cái bắt buộc một thứ tự commit duy nhất, cần bổ sung cơ chế nào?
7. Vì sao Lamport clock ghép với producer ID chưa đủ để bảo đảm thứ tự commit toàn cục?
8. Nếu partition được chuyển owner, cần bảo vệ thế nào để owner cũ không ghi tiếp?
9. Producer retry sequence đã commit cần được xử lý ra sao?

**Đáp án gợi ý:**

1. Dùng accountId làm partition key để event cùng tài khoản đi tới cùng partition/owner.
2. Offset chỉ có thứ tự trong từng partition; không có quan hệ tổng giữa offset ở partition khác nhau.
3. Gắn sequence tăng dần theo accountId và lưu next expected/last applied ở consumer.
4. Buffer sequence 12 trong giới hạn; chờ 11, yêu cầu replay hoặc báo lỗi khi gap timeout.
5. Không. Dashboard có thể materialize số dư mới nhất theo từng tài khoản; hai tài khoản độc lập không cần một thứ tự xen kẽ toàn cục nếu hợp đồng cho phép.
6. Dùng global sequencer hoặc replicated ordered log/consensus-backed commit order cho phạm vi sổ cái.
7. Lamport clock thể hiện quan hệ happens-before; tie-break tạo thứ tự xác định nhưng không điều phối commit, không giải quyết leader failure và không bảo đảm linearizability.
8. Dùng ownership epoch/fencing token, drain/checkpoint và từ chối write từ owner cũ.
9. Deduplicate theo event ID/sequence và bảo đảm state update cùng dedup marker được commit nhất quán.

### Ghi nhớ

**Trật tự cục bộ, trật tự theo khóa và trật tự toàn cục là ba phạm vi bảo đảm khác nhau.** FIFO chỉ giữ thứ tự trong queue/worker; partition theo key giữ thứ tự cho cùng entity và cho phép key khác chạy song song; global order cần sequencer hoặc ordered log có phối hợp. Timestamp không thay thế sequence hay quan hệ nhân quả. Hãy chọn phạm vi nhỏ nhất đáp ứng invariant, rồi bổ sung sequence, reorder buffer, idempotency, fencing và recovery để giữ thứ tự qua retry và failover.
