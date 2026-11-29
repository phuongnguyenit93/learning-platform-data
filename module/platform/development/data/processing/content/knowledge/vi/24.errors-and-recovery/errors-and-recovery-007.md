# Khôi phục từ điểm kiểm tra đã xác nhận

> **Chương:** Lỗi và khôi phục  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Chỉ lựa chọn điểm kiểm tra có bằng chứng hoàn tất và có thể khôi phục; trả hệ xử lý về trạng thái nhất quán với vị trí nguồn, phát lại đúng phần chưa được bảo toàn và kiểm chứng kết quả trước khi tiếp tục hoặc công bố.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **checkpoint đang tạo**, **đã được một worker ACK**, **đã được coordinator xác nhận hoàn tất** và **đã được lưu bền vững để có thể restore**.
2. Giải thích tại sao **checkpoint có số thế hệ lớn nhất không nhất thiết là checkpoint hợp lệ để khôi phục**; cần kiểm tra manifest, metadata, state và khả năng truy xuất các thành phần.
3. Xác định điểm bắt đầu replay **theo từng nguồn/partition**, phân biệt `fetchedOffset`, `safeNextOffset` và `sourceAcknowledgedPosition`.
4. Khôi phục **keyed state, dedup history, pending events, window/timer metadata, source progress và output state** về cùng một mốc nhất quán.
5. Phân tích các cửa sổ lỗi: **crash trước khi checkpoint hoàn tất, ACK bị mất, source progress đi trước state, sink commit đi trước ACK và lỗi giữa restore/replay**.
6. Dùng **Java 17, Collections và Stream API** mô phỏng checkpoint C10 được xác nhận, C11 còn dang dở, crash, chọn C10, replay hai partition, đối soát C12 và ghi sink idempotent.
7. Lập kế hoạch recovery, kiểm thử fault injection, backpressure, checkpoint retention, source log retention và xử lý dữ liệu không thể replay trong **batch, streaming và xử lý phân tán**.

## 1. Một checkpoint mới hơn chưa chắc đáng tin hơn

Giả sử một pipeline tổng hợp doanh thu xử lý dữ liệu từ hai partition `P0`, `P1`:

~~~text
Checkpoint C10:
  P0 đã an toàn đến trước offset 2
  P1 đã an toàn đến trước offset 1
  State: BOOK=120, PEN=65
  Coordinator: COMPLETED / CONFIRMED

Checkpoint C11:
  P0 đã chạy đến trước offset 3
  P1 đã chạy đến trước offset 3
  Một số worker đã ghi snapshot
  Coordinator: PENDING, thiếu ACK của P1

CRASH!
~~~

Sau restart, lựa chọn **C11 chỉ vì 11 lớn hơn 10** có thể sai. Snapshot của P1, các bản ghi đang bay trên mạng, dedup state hoặc bộ tổng hợp có thể chưa khớp với cursor ở C11.

**Lựa chọn an toàn trong hợp đồng ví dụ:** Chỉ dùng **C10** vì C10 đã được coordinator hoàn tất và có manifest/state hợp lệ. Những thay đổi sau C10 phải **được phát lại** từ nguồn có thể replay.

Một điểm dễ nhầm: **worker báo “tôi đã ghi state” không đồng nghĩa toàn job có checkpoint đã xác nhận**. Nếu một operator mới lưu state nhưng operator downstream chưa xử lý xong barrier, toàn bộ ảnh chụp có thể chưa tạo thành một mốc khôi phục nhất quán.

### 1.1. Chủ đề này thuộc DATA_PROCESSING như thế nào?

Một pipeline thường gồm:

~~~mermaid
flowchart LR
    A["Nguồn / broker"] --> B["Decode / normalize"]
    B --> C["Validate / filter / dedup"]
    C --> D["Keyed state / join / window"]
    D --> E["Group / aggregate"]
    E --> F["Sink / báo cáo"]
    D --> G["Checkpoint state"]
    A --> H["Checkpoint source positions"]
    G --> I["Manifest được xác nhận"]
    H --> I
    I --> J["Restore + replay sau lỗi"]
    J --> A
~~~

Khi worker lỗi, khôi phục không chỉ là “đọc lại file”. Nó phải trả toàn bộ **trạng thái tính toán và tiến độ nguồn** về cùng một điểm, sau đó bảo đảm phát lại không làm mất hoặc nhân đôi đóng góp ở sink.

## 2. Năm trạng thái của một checkpoint

Trong bài này, ta định nghĩa một vòng đời logic:

~~~text
REQUESTED
    ↓
IN_PROGRESS
    ↓
SNAPSHOTS_READY
    ↓
CONFIRMED
    ↓
RETAINED / ELIGIBLE_FOR_RESTORE
~~~

Nhánh lỗi:

~~~text
IN_PROGRESS ──timeout / thiếu snapshot──> ABORTED
SNAPSHOTS_READY ──verify fail─────────> ABORTED
CONFIRMED ──artifact hỏng/mất─────────> UNUSABLE
~~~

**Các tên trạng thái là mô hình giảng dạy**, không phải API chung cho Kafka, Flink, Spark hay một framework cụ thể.

| Trạng thái | Đã xảy ra điều gì? | Có chọn để restore ngay? |
| --- | --- | --- |
| `REQUESTED` | Coordinator đề nghị tạo checkpoint | **Không** |
| `IN_PROGRESS` | Worker đang chụp state/barrier, có thể chưa đủ input | **Không** |
| `SNAPSHOTS_READY` | Một số/tất cả thành phần đã báo xong phần mình; coordinator chưa commit manifest hoàn tất | **Không**, trừ khi giao thức có bằng chứng hoàn tất tương đương |
| `CONFIRMED` | Coordinator đã xác nhận một checkpoint nhất quán, lưu trạng thái hoàn tất theo giao thức | **Ứng viên** để restore |
| `RETAINED / ELIGIBLE_FOR_RESTORE` | Bản đã xác nhận còn đủ dữ liệu, phiên bản và quyền truy xuất để restore | **Có**, sau validation |
| `ABORTED` | Checkpoint không hoàn tất hoặc bị hủy | **Không** |
| `UNUSABLE` | Metadata nói đã hoàn tất nhưng state artifact bị thiếu/hỏng/không tương thích | **Không**, phải fallback hoặc chuyển xử lý lỗi |

### 2.1. “Đã xác nhận” là bằng chứng nào?

Với một hệ thống checkpoint phân tán, bằng chứng thường cần:

- Một **checkpoint ID/generation** duy nhất trong phạm vi job/epoch.
- Snapshot state của **mọi operator/partition bắt buộc** đã được ghi theo giao thức.
- Manifest xác định các state handles/objects, source positions và metadata.
- Coordinator hoặc backend đã **commit trạng thái hoàn tất** bằng thao tác bền vững/được bảo vệ nguyên tử.
- Có khả năng kiểm tra artifact tồn tại, checksum/schema và quyền truy xuất.
- Tính tương thích của phiên bản rule, state serializer, topology và ownership.

Không tự suy rằng “tất cả file snapshot hiện có trong folder” nghĩa checkpoint đã **được xác nhận**. Có thể vẫn thiếu output/in-flight data hoặc marker hoàn tất.

### 2.2. ACK operator khác xác nhận toàn checkpoint

~~~mermaid
sequenceDiagram
    participant CP as Checkpoint coordinator
    participant P0 as Worker P0
    participant P1 as Worker P1
    participant AGG as Aggregator
    CP->>P0: Bắt đầu C11
    CP->>P1: Bắt đầu C11
    CP->>AGG: Bắt đầu C11
    P0-->>CP: ACK snapshot P0
    AGG-->>CP: ACK snapshot AGG
    Note over P1: Crash / chưa ACK
    Note over CP: C11 KHÔNG CONFIRMED
~~~

`P0` và `AGG` đã trả ACK không giúp `P1` biến thành hoàn tất. Hệ có thể **retry checkpoint** hoặc **abort C11**, nhưng khi recovery phải nhìn vào **checkpoint hoàn tất cuối cùng có thể khôi phục**, chẳng hạn C10.

### 2.3. Metadata CONFIRMED cũng cần được xác minh

Một manifest nói `COMPLETED` nhưng một state handle đã bị xóa do retention lỗi có thể **không restore được**. Thuật toán recovery cần kiểm tra **usable**, không chỉ `status`.

Nếu C11 là `CONFIRMED` nhưng artifact hỏng, còn C10 nguyên vẹn, một engine có thể **fallback C10** khi chính sách cho phép. Nếu không còn checkpoint nào dùng được, phải báo lỗi/đọc lại nguồn chuẩn, **không tạo state rỗng rồi giữ cursor đã ack**.

## 3. Chọn checkpoint để phục hồi

Một quy trình khôi phục cần chọn **mốc vừa đủ tin cậy vừa tương thích**:

~~~mermaid
flowchart TD
    A["Worker / job khởi động lại"] --> B["Liệt kê checkpoint được xác nhận"]
    B --> C["Xét ứng viên mới nhất"]
    C --> D{"Manifest + state handles đủ?"}
    D -->|Không| E["Đánh dấu unusable + xét mốc cũ hơn"]
    D -->|Có| F{"Schema, rules, topology tương thích?"}
    F -->|Không| E
    F -->|Có| G{"Nguồn còn replay được từ vị trí đã lưu?"}
    G -->|Không| H["BLOCK / snapshot-backfill recovery"]
    G -->|Có| I["Restore state + positions + timers"]
    I --> J["Fencing owner cũ, bật replay"]
    J --> K["Đối soát rồi tiếp tục checkpoint"]
    E --> C
~~~

### 3.1. Quy tắc lựa chọn

1. Liệt kê checkpoint **đã được xác nhận hoàn tất** theo metadata của đúng `jobId/runId`.
2. Xếp theo thế hệ/mốc phục hồi được giao thức xác định, không chỉ tên file/timestamp OS.
3. Kiểm tra **manifest**, số thành phần bắt buộc, state handles, checksum và khả năng đọc.
4. Xác minh **schema/rulesVersion/serializer/topology** hoặc tồn tại cơ chế migration đã phê duyệt.
5. Kiểm tra nguồn có thể **replay từ vị trí đã lưu**; nếu retention đã hết hạn, checkpoint có state vẫn chưa đủ.
6. Chỉ sau khi xác minh mới thay working state, offset/cursor, watermark, timer, dedup và ownership epoch.
7. Nếu một ứng viên không dùng được, fallback checkpoint cũ **chỉ khi còn khả năng replay và idempotency**; không chọn thế hệ thiếu dữ liệu vì muốn giảm thời gian khôi phục.

**Lưu ý:** Một số hệ thống dùng cơ chế chọn checkpoint nội bộ và không lộ tùy chọn fallback cho ứng dụng. Quy trình trên là **cách đánh giá bảo đảm kết quả**, không yêu cầu tự viết lại recovery engine.

### 3.2. Không chọn theo “offset cao nhất”

Ví dụ:

~~~text
C10 confirmed: P0.next=2, P1.next=1
C11 pending  : P0.next=3, P1.next=3
~~~

Nếu chọn C11 vì `3 > 2`, hệ thống có thể bỏ qua bản ghi đã đọc nhưng **chưa được state snapshot hoàn tất** ở P1. **Vị trí lớn không đồng nghĩa tiến độ đã an toàn.**

Ngay cả hai partition đều có `next=3` cũng chưa tạo **một thứ tự toàn cục**. Cần một cut/source snapshot nhất quán với operator state, không phải phép `max` qua các offset.

## 4. Checkpoint phải phục hồi cùng trạng thái và cùng vị trí

Ở mức logic:

\[
Checkpoint_C =
\bigl(
Positions_C,\ State_C,\ Metadata_C
\bigr)
\]

Trong trường hợp đơn giản mà `Positions_C` là **prefix an toàn** theo từng partition:

\[
State_C =
Fold\Bigl(\bigcup_p InputPrefix(p,Positions_C[p])\Bigr)
\]

với chuẩn hóa, filter, dedup, business rules và thứ tự được định nghĩa. Nếu có dữ liệu in-flight hoặc operator không tái lập state chỉ từ prefix, checkpoint còn phải lưu **thông tin in-flight** hoặc dùng giao thức snapshot phù hợp.

### 4.1. `nextOffset` là vị trí sẽ đọc tiếp

Theo hợp đồng của ví dụ:

~~~text
P0 xử lý an toàn offsets 0,1
P0.nextOffset=2

P1 xử lý an toàn offset 0
P1.nextOffset=1
~~~

Khôi phục sẽ đọc từ **P0 offset 2** và **P1 offset 1**, không đọc từ `max(2,1)` cho cả hai. Trong Kafka và một số log, offset có thể không liên tiếp vì compaction hoặc control records; khi đó phải theo **hợp đồng source connector**, không mặc định `next=last+1`.

### 4.2. Bốn loại progress dễ bị nhầm

| Tên | Ý nghĩa | Có đủ để restore? |
| --- | --- | --- |
| `lastFetched` | Đã thấy một message ở vị trí đó | Không |
| `lastDispatched` | Đã giao task xử lý | Không |
| `lastApplied` | Đã cập nhật state đang chạy | Chưa chắc bền vững |
| `safeCheckpointedNext` | Prefix đã được checkpoint cùng state | Có thể, nếu checkpoint được **xác nhận và usable** |
| `sourceAckedNext` | Nguồn tin consumer đã hoàn tất prefix nào theo contract | Không thay thế checkpoint/sink |

Một hệ có thể fetched đến 100, applied đến 95, checkpointed đến 80 và source ack ở 80. Sau crash, worker nên restore **state ở 80 và replay từ 80** (theo kiểu `nextOffset` trong ví dụ), chứ không tiếp tục từ 101.

### 4.3. State nào cần trở về cùng mốc?

| State | Vì sao cần? | Hậu quả nếu khôi phục sai |
| --- | --- | --- |
| Accumulator/count/sum theo key | Có kết quả của prefix đã đọc | Mất hoặc đếm trùng aggregate |
| Dedup signatures/IDs | Phân biệt replay và same-ID conflict | Tính trùng cùng sự kiện |
| Pending out-of-order/gap | Chứa event đang chờ phiên bản | ACK xong rồi mất event chờ |
| Window state + watermark + timers | Ghi đúng ON_TIME/FINAL/cleanup | Phát final lặp hoặc bỏ late event |
| Join/reference state | Chứa record chờ bên nguồn khác | Mất kết quả join |
| Source positions/epochs | Xác định replay và ownership | Bỏ sót hoặc đọc trùng prefix |
| Output version / pending commits | Phân biệt report snapshot/delta và retry | Ghi trùng sink |
| Rules/schema/serializer version | Giải nghĩa state khi restore | Fold khác quy tắc gốc |

Không nhất thiết mọi trường trên nằm trong **một file**. Nhưng một recovery có bảo đảm phải giải thích được các thành phần được **bảo toàn, liên hệ và phục hồi nhất quán** như thế nào.

## 5. Sau restore: replay không phải tính lại mọi thứ từ đầu

Giả sử C10 chứa:

~~~text
nextOffsets = {P0:2, P1:1}
totals      = {BOOK:120, PEN:65}
seen IDs    = {E-100,E-101,E-104}
~~~

Nếu C11 chưa xác nhận, mọi thao tác sau C10 là **working progress chưa an toàn cho recovery**. Sau restart:

1. **Bỏ working state** của lượt chạy hỏng, không gộp nó với C10.
2. Restore `totals`, `seen IDs` và `nextOffsets` từ **cùng C10**.
3. Từ P0 đọc lại offset `2,3,...`; từ P1 đọc lại offset `1,2,...`.
4. Với mỗi record, chạy lại validation/dedup/transform/aggregate đúng rules version.
5. Chỉ nâng source safe position **sau một checkpoint tiếp theo được xác nhận** theo giao thức.
6. Kiểm tra source range/manifest và report ở sink trước khi công bố công việc hoàn tất.

**Không dùng “chênh lệch giữa RAM trước crash và C10” như một delta để cộng**. RAM trước crash có thể chứa cập nhật chưa đến sink, retry, partial hoặc trạng thái bất nhất.

### 5.1. Replay có thể đếm trùng attempt nhưng không được đếm trùng nghiệp vụ

Một event có thể được xử lý trong lượt chạy hỏng rồi **đọc lại** sau restart. Những lần thử đọc/áp dụng **không phải** đều là một đóng góp nghiệp vụ cuối.

Ví dụ:

~~~text
C10: state chưa có E-102
Working attempt trước crash: đã cộng E-102
Crash: bỏ working state chưa checkpoint
Replay E-102 từ source: cộng E-102 đúng một lần vào state mới
~~~

Trong khi đó, nếu event `E-100` đã thuộc C10 rồi xuất hiện lần nữa ở partition khác, **dedup state phục hồi từ C10** phải loại duplicate. Đó là hai hiện tượng replay khác nhau: **replay sau crash chưa có trong checkpoint** và **duplicate nghiệp vụ đã có trong checkpoint**.

### 5.2. Sink có thể đã commit trước crash

Nếu producer đã phát **delta** `ADD(30)` sang sink rồi crash trước checkpoint, replay delta một lần nữa có thể nhân đôi tác động.

Một số lựa chọn:

- Transaction/output commit phối hợp với checkpoint.
- Idempotency key theo `(source,eventId)` hoặc một namespace phù hợp.
- Snapshot/upsert theo `(key,version)` có conflict check.
- Outbox/transactional state store khi phù hợp kiến trúc.
- Nếu không có cơ chế đó, công bố guarantee **at-least-once delivery** và rủi ro duplicate rõ ràng.

**Checkpoint được xác nhận chưa đủ để chứng minh sink bên ngoài cũng exactly-once.** Phải xác định phạm vi commit và tác động có thể lặp.

## 6. Cửa sổ lỗi: xác nhận checkpoint không phải mọi ACK

| Điểm xảy ra lỗi | Những gì còn có thể tin | Hành vi phục hồi |
| --- | --- | --- |
| Trước khi yêu cầu checkpoint | Mốc completed cũ nhất còn usable | Restore mốc đó và replay |
| Trong lúc worker chụp state | Snapshot có thể dang dở | Bỏ checkpoint chưa xác nhận |
| Một số operator đã ACK, một số chưa | Chưa có manifest completed | Không chọn snapshot riêng lẻ |
| Mọi worker ACK nhưng coordinator chưa ghi completion marker | Phụ thuộc giao thức; chưa có bằng chứng hoàn tất bền vững | Không tự tuyên bố completed |
| Sau confirmed marker, trước source ACK | State/cursor snapshot an toàn; nguồn có thể replay | Restore snapshot và xử lý replay/ack đúng |
| Sau source ACK, trước sink commit | Chỉ an toàn nếu checkpoint còn đủ state để retry publish | Khôi phục commit output từ snapshot |
| Sink commit, ACK về coordinator mất | Sink có thể đã lưu kết quả | Readback/idempotent retry |
| Checkpoint confirmed nhưng object state bị xóa/hỏng | Manifest không còn usable | Fallback hoặc BLOCK |
| Source log hết retention trước safe nextOffset | Không còn replay được prefix | BLOCK/đọc snapshot chuẩn và đối soát |
| Crash khi restore dở | State mới có thể mới nạp một phần | Bỏ phiên restore dở, bắt đầu lại từ confirmed checkpoint |

### 6.1. “Mọi worker ACK” chưa chắc đã bền vững

Trong một số giao thức, ACK được gửi trước khi coordinator persist completion marker. Nếu coordinator crash sau khi nhận ACK nhưng **trước** việc ghi marker, sau restart có thể không có bằng chứng checkpoint hoàn tất.

Không nên ghép ACK rời từ nhiều worker thành một checkpoint “tự xác nhận”. **Mốc xác nhận hoàn tất phải do giao thức checkpoint định nghĩa**.

### 6.2. “Đã có checkpoint C11 trên đĩa” chưa chắc đã đủ

State files có thể được ghi lên object storage trước khi coordinator xác nhận. Nếu job hủy C11 vì thiếu một operator, các file ấy chỉ là **orphan/prepared artifacts**.

Quét folder lấy file có số generation lớn nhất rồi restore là hành vi rủi ro. Phải dựa vào **manifest confirmed**; khi cleanup orphan cần tránh xóa nhầm state handles vẫn được checkpoint khác tham chiếu.

### 6.3. Checkpoint cần kiểm tra được tính toàn vẹn

Một ứng viên dùng được có thể cần:

- Tất cả artifact được tham chiếu còn tồn tại.
- Checksum/hash xác nhận không bị hỏng trong truyền/lưu, nếu backend hỗ trợ.
- Schema/serializer tương thích.
- Encryption key/quyền truy cập còn hợp lệ.
- Đủ base snapshot + incremental delta phụ thuộc.
- Source positions còn nằm trong vùng có thể replay.

Một `CONFIRMED` nhưng không đọc được **không phải** điểm khôi phục khả dụng. Hệ thống phải có đường fallback/khôi phục khác hoặc dừng rõ ràng.

## 7. Checkpoint được xác nhận không giống savepoint hay output commit

| Khái niệm | Mục đích chính | Không tự bảo đảm |
| --- | --- | --- |
| **Completed checkpoint** | Một mốc state/input progress có thể recovery theo giao thức | Output sink ngoài đã commit |
| **Savepoint** | Điểm lưu state có chủ đích cho migration/nâng cấp ở một số framework | Cùng retention/semantics với checkpoint tự động |
| **Source ACK/commit** | Nguồn biết phần progress nào đã được xử lý theo contract | State của worker còn có thể restore |
| **Sink commit** | Kết quả bên đích được ghi/hiển thị | Mọi partition của nguồn đã đủ |
| **Job SUCCEEDED** | Phạm vi công việc hữu hạn và yêu cầu publish đã được xác minh | Một stream vô hạn đã kết thúc |

Ví dụ một streaming job có thể tạo **hàng nghìn checkpoint hoàn tất** nhưng vẫn đang nhận sự kiện liên tục. Không gắn `SUCCEEDED` cho toàn luồng chỉ vì checkpoint mới nhất được xác nhận.

Trong batch, một checkpoint giúp **tiếp tục từ giữa job**, nhưng job chỉ được hoàn tất khi **manifest, quality, partial aggregates và sink commit** đáp ứng hợp đồng.

## 8. Hợp đồng khôi phục minh họa cho hai partition

Ta dùng một ví dụ **hữu hạn** có source snapshot bất biến. Các trường:

~~~text
SourceRecord(partitionId, offset, eventId, sku, amountVnd)
~~~

Hợp đồng:

1. `partitionId` thuộc `{P0,P1}`, offset trong từng partition **liên tiếp 0..3**; đây là giả định của source mô phỏng, không phải thuộc tính chung của mọi broker.
2. `sku` chỉ nhận `BOOK` hoặc `PEN`; `amountVnd` phải **lớn hơn 0**, integer `long`, tổng dùng `Math.addExact`.
3. `eventId` duy nhất **toàn job**; cùng ID/payload được xem duplicate dù nằm khác partition, cùng ID khác payload là **CONFLICT và fail-closed**.
4. Mỗi bản ghi được phân loại `ACCEPTED`, `DUPLICATE` hoặc `INVALID`; invalid vẫn được **đếm/advance source prefix** theo chính sách bài, không im lặng bỏ.
5. Một checkpoint phải chụp **đồng thời** `nextOffsets`, `totals`, `seenEventIds`, các counters và `rulesVersion/inputSnapshot`.
6. Coordinator chỉ xác nhận checkpoint sau ACK của **`P0`,`P1`,`AGGREGATOR`** và sau một thao tác lưu completion marker mô phỏng.
7. Không ACK source progress theo candidate **chưa confirmed**.
8. Khi khôi phục, chọn checkpoint confirmed mới nhất hợp lệ, replay tới manifest cuối, đối soát theo SKU và công bố **snapshot** vào sink bằng `(jobId,reportVersion)`.

### 8.1. Dữ liệu nguồn

| Partition | Offset | Event ID | SKU | Amount (VND) | Kết quả theo hợp đồng |
| --- | ---: | --- | --- | ---: | --- |
| P0 | 0 | E-100 | BOOK | 120 | `ACCEPTED` |
| P0 | 1 | E-101 | PEN | 40 | `ACCEPTED` |
| P0 | 2 | E-102 | BOOK | 30 | `ACCEPTED` |
| P0 | 3 | E-103 | PEN | 50 | `ACCEPTED` |
| P1 | 0 | E-104 | PEN | 25 | `ACCEPTED` |
| P1 | 1 | E-100 | BOOK | 120 | `DUPLICATE` xuyên partition |
| P1 | 2 | E-105 | PEN | −9 | `INVALID` |
| P1 | 3 | E-106 | BOOK | 80 | `ACCEPTED` |

Đáp án nguồn hoàn chỉnh:

\[
8_{\mathrm{received}}=6_{\mathrm{accepted}}+
1_{\mathrm{duplicate}}+1_{\mathrm{invalid}}
\]

\[
BOOK=120+30+80=230\;\mathrm{VND}
\]

\[
PEN=40+50+25=115\;\mathrm{VND}
\]

\[
GrandTotal=345\;\mathrm{VND}
\]

### 8.2. Hai checkpoint và một crash

Lịch xử lý:

~~~text
P0 offset 0: E-100 BOOK+120
P1 offset 0: E-104 PEN+25
P0 offset 1: E-101 PEN+40

C10 PREPARED → mọi operator ACK → C10 CONFIRMED
C10 nextOffsets={P0:2,P1:1}
C10 totals={BOOK:120,PEN:65}
C10 received=3,accepted=3,duplicate=0,invalid=0

P0 offset 2: E-102 BOOK+30
P1 offset 1: E-100 DUPLICATE
P1 offset 2: E-105 INVALID

C11 PREPARED → P0 ACK, AGGREGATOR ACK, P1 chưa ACK
C11 PENDING (không được chọn)

CRASH!
~~~

Trước crash, working state đã có:

~~~text
nextOffsets={P0:3,P1:3}
totals={BOOK:150,PEN:65}
received=6,accepted=4,duplicate=1,invalid=1
~~~

Nhưng checkpoint gần nhất **được xác nhận** vẫn là C10. Sau khôi phục từ C10:

~~~text
nextOffsets={P0:2,P1:1}
totals={BOOK:120,PEN:65}
received=3,accepted=3,duplicate=0,invalid=0
~~~

### 8.3. Replay và checkpoint C12

Sau restore:

~~~text
P0 replay offsets 2,3
P1 replay offsets 1,2,3
~~~

Tập ID `E-100` trong C10 giúp nhận duplicate ở P1 offset 1. Sau khi xử lý hết các vị trí:

~~~text
nextOffsets={P0:4,P1:4}
totals={BOOK:230,PEN:115}
received=8,accepted=6,duplicate=1,invalid=1
~~~

C12 được **xác nhận** và nguồn được ACK theo trạng thái an toàn. Chỉ sau đối soát đủ nguồn và snapshot, pipeline mới gửi report version 1 tới sink.

### 8.4. Sink ACK bị mất

~~~text
publish run=sales-recovery-01/v1 → STORED
ACK của lượt publish đầu tiên bị mất
publish lại đúng nội dung       → REPLAY_IGNORED
readback                        → BOOK=230, PEN=115, total=345
~~~

Gửi lại **snapshot** cùng `(jobId,version)` phải không tạo bản đóng góp mới. Nếu cùng khóa version nhưng nội dung khác, đó là **CONFLICT**, không được tự chọn bản sau.

Trong mô phỏng, state và checkpoint/sink chỉ nằm trong RAM của chương trình Java để học cơ chế. **Chưa có bảo đảm durability hay transaction khi mất điện**, và source ACK mô phỏng không phải API broker thật.

## 9. Java 17: chỉ restore checkpoint đã xác nhận

Ví dụ sau xây một pipeline tối giản với các thành phần:

| Thành phần | Vai trò | Điều được mô phỏng |
| --- | --- | --- |
| `State` | Cộng doanh thu, kiểm tra bản ghi, dedup xuyên partition | Working state trong RAM |
| `Snapshot` | Bản sao bất biến của state và `nextOffsets` | Nội dung một checkpoint candidate |
| `Catalog` | Nhận snapshot và ACK của các thành phần, tạo `CONFIRMED` | Coordinator + completion marker **trong RAM** |
| `SourceAcks` | Chỉ cho ack các position thuộc snapshot đã xác nhận | Rào chắn source progress |
| `InMemorySink` | Lưu báo cáo theo `(jobId,version)` | Upsert/idempotency trong RAM |
| `main` | Mô phỏng C10, C11 pending, crash, replay, C12 và sink retry | Bài kiểm tra các bất biến |

**Chương trình không tạo file Java trên đĩa trong STEP 4**; đoạn code là nội dung kiến thức để người học có thể tự lưu thành file riêng khi thực hành.

### 9.1. Mã nguồn hoàn chỉnh: `ConfirmedCheckpointRecoveryDemo.java`

~~~java
import java.util.*;
import java.util.stream.Collectors;

public class ConfirmedCheckpointRecoveryDemo {
    record Event(String id, String sku, long amountVnd) {}

    record SourceRow(int offset, Event event) {}

    record Snapshot(
        int generation, String jobId,
        String inputSnapshot, String rulesVersion,
        Map<String, Integer> nextOffsets,
        Map<String, Long> totals,
        Map<String, Event> seenEventIds,
        long received, long accepted,
        long duplicate, long invalid
    ) {
        Snapshot {
            // Event la record chi gom String va long.
            // Snapshot KHONG chia se mutable Map voi State.
            nextOffsets = Map.copyOf(nextOffsets);
            totals = Map.copyOf(totals);
            seenEventIds = Map.copyOf(seenEventIds);
        }
    }

    static final class State {
        final Map<String, Integer> nextOffsets =
            new TreeMap<>();
        final Map<String, Long> totals =
            new TreeMap<>();
        final Map<String, Event> seenEventIds =
            new HashMap<>();

        long received;
        long accepted;
        long duplicate;
        long invalid;

        State(Collection<String> partitions) {
            for (String partition : partitions) {
                nextOffsets.put(partition, 0);
            }
        }

        static State restore(Snapshot snapshot) {
            State result = new State(
                snapshot.nextOffsets().keySet());
            result.nextOffsets.clear();
            result.nextOffsets.putAll(snapshot.nextOffsets());
            result.totals.putAll(snapshot.totals());
            result.seenEventIds.putAll(
                snapshot.seenEventIds());
            result.received = snapshot.received();
            result.accepted = snapshot.accepted();
            result.duplicate = snapshot.duplicate();
            result.invalid = snapshot.invalid();
            return result;
        }

        Snapshot snapshot(
            int generation, String jobId,
            String inputSnapshot, String rulesVersion
        ) {
            return new Snapshot(
                generation, jobId, inputSnapshot,
                rulesVersion, nextOffsets, totals,
                seenEventIds, received, accepted,
                duplicate, invalid);
        }

        void consume(String partition, SourceRow row) {
            Integer expected = nextOffsets.get(partition);
            if (expected == null || row == null
                || row.offset() != expected) {
                throw new IllegalStateException(
                    "SOURCE_POSITION_MISMATCH");
            }

            int nextPosition = Math.addExact(expected, 1);
            long nextReceived = Math.addExact(
                received, 1L);
            Event event = row.event();

            if (event == null
                || event.id() == null
                || event.id().isBlank()
                || event.sku() == null
                || !Set.of("BOOK", "PEN")
                    .contains(event.sku())
                || event.amountVnd() <= 0L) {
                long nextInvalid = Math.addExact(
                    invalid, 1L);
                // Policy demo: invalid da duoc phan loai
                // va dem, nen cho phep advance prefix.
                invalid = nextInvalid;
                received = nextReceived;
                nextOffsets.put(partition, nextPosition);
                return;
            }

            Event old = seenEventIds.get(event.id());
            if (old != null) {
                if (!old.equals(event)) {
                    // Khong advance offset voi conflict:
                    // phai cho nguon/quarantine quyet dinh.
                    throw new IllegalStateException(
                        "SAME_ID_PAYLOAD_CONFLICT");
                }
                long nextDuplicate = Math.addExact(
                    duplicate, 1L);
                duplicate = nextDuplicate;
                received = nextReceived;
                nextOffsets.put(partition, nextPosition);
                return;
            }

            long nextSkuTotal = Math.addExact(
                totals.getOrDefault(event.sku(), 0L),
                event.amountVnd());
            long nextAccepted = Math.addExact(
                accepted, 1L);

            // Tinh truoc, mutate sau; don luong trong demo.
            totals.put(event.sku(), nextSkuTotal);
            seenEventIds.put(event.id(), event);
            accepted = nextAccepted;
            received = nextReceived;
            nextOffsets.put(partition, nextPosition);
        }

        long grandTotal() {
            return totals.values().stream()
                .mapToLong(Long::longValue)
                .reduce(0L, Math::addExact);
        }
    }

    static final class Catalog {
        private static final Set<String> REQUIRED =
            Set.of("P0", "P1", "AGGREGATOR");

        private final NavigableMap<Integer, Snapshot> staged =
            new TreeMap<>();
        private final Map<Integer, Set<String>> acks =
            new HashMap<>();
        private final NavigableMap<Integer, Snapshot> confirmed =
            new TreeMap<>();

        void prepare(Snapshot snapshot) {
            if (snapshot.generation() <= 0
                || staged.containsKey(snapshot.generation())
                || (!staged.isEmpty()
                    && snapshot.generation()
                        <= staged.lastKey())) {
                throw new IllegalStateException(
                    "INVALID_CHECKPOINT_GENERATION");
            }
            staged.put(snapshot.generation(), snapshot);
            acks.put(
                snapshot.generation(), new HashSet<>());
        }

        void ack(int generation, String component) {
            Set<String> recorded = acks.get(generation);
            if (recorded == null
                || !REQUIRED.contains(component)) {
                throw new IllegalStateException(
                    "UNKNOWN_CHECKPOINT_COMPONENT");
            }
            recorded.add(component);
        }

        int ackCount(int generation) {
            Set<String> recorded = acks.get(generation);
            if (recorded == null) {
                throw new IllegalStateException(
                    "UNKNOWN_CHECKPOINT");
            }
            return recorded.size();
        }

        void confirm(int generation) {
            Snapshot candidate = staged.get(generation);
            Set<String> recorded = acks.get(generation);
            if (candidate == null
                || recorded == null
                || !recorded.containsAll(REQUIRED)) {
                throw new IllegalStateException(
                    "CHECKPOINT_NOT_FULLY_ACKED");
            }
            if (!confirmed.isEmpty()
                && generation <= confirmed.lastKey()) {
                throw new IllegalStateException(
                    "CHECKPOINT_CONFIRMATION_OUT_OF_ORDER");
            }

            // Production: marker nay phai DURABLE, co giao
            // thuc consistent snapshot va state handles.
            confirmed.put(generation, candidate);
        }

        boolean isConfirmed(Snapshot candidate) {
            Snapshot saved = confirmed.get(
                candidate.generation());
            return candidate.equals(saved);
        }

        Snapshot latestConfirmed() {
            if (confirmed.isEmpty()) {
                throw new IllegalStateException(
                    "NO_CONFIRMED_CHECKPOINT");
            }
            return confirmed.lastEntry().getValue();
        }
    }

    static final class SourceAcks {
        private final Map<String, Integer> acknowledgedNext =
            new TreeMap<>(
                Map.of("P0", 0, "P1", 0));

        void advance(Snapshot checkpoint, Catalog catalog) {
            if (!catalog.isConfirmed(checkpoint)) {
                throw new IllegalStateException(
                    "ACK_REQUIRES_CONFIRMED_CHECKPOINT");
            }
            if (!acknowledgedNext.keySet().equals(
                    checkpoint.nextOffsets().keySet())) {
                throw new IllegalStateException(
                    "PARTITION_SET_CHANGED");
            }
            for (Map.Entry<String, Integer> entry
                    : checkpoint.nextOffsets().entrySet()) {
                int before = acknowledgedNext.get(
                    entry.getKey());
                if (entry.getValue() < before) {
                    throw new IllegalStateException(
                        "SOURCE_ACK_MUST_NOT_REWIND");
                }
            }
            acknowledgedNext.putAll(
                checkpoint.nextOffsets());
        }

        Map<String, Integer> view() {
            return Map.copyOf(acknowledgedNext);
        }
    }

    record Report(
        String jobId, int reportVersion,
        String inputSnapshot, String rulesVersion,
        Map<String, Integer> nextOffsets,
        Map<String, Long> totals,
        long received, long accepted,
        long duplicate, long invalid,
        long grandTotal
    ) {
        Report {
            nextOffsets = Map.copyOf(nextOffsets);
            totals = Map.copyOf(totals);
        }
    }

    enum PublishResult {
        STORED, REPLAY_IGNORED
    }

    static final class InMemorySink {
        private final Map<String, Report> reports =
            new HashMap<>();

        static String key(Report r) {
            return r.jobId() + "/v"
                + r.reportVersion();
        }

        PublishResult publish(Report report) {
            String reportKey = key(report);
            Report old = reports.putIfAbsent(
                reportKey, report);
            if (old == null) return PublishResult.STORED;
            if (old.equals(report)) {
                return PublishResult.REPLAY_IGNORED;
            }
            throw new IllegalStateException(
                "REPORT_VERSION_CONFLICT");
        }

        Report read(String idempotencyKey) {
            return reports.get(idempotencyKey);
        }

        int reportCount() { return reports.size(); }
    }

    static SourceRow row(
        int offset, String id, String sku, long amount
    ) {
        return new SourceRow(
            offset, new Event(id, sku, amount));
    }

    static void apply(
        State state,
        Map<String, List<SourceRow>> source,
        String partition, int index
    ) {
        state.consume(
            partition, source.get(partition).get(index));
    }

    static String sorted(Map<String, ? extends Number> values) {
        return new TreeMap<>(values).toString();
    }

    static void verify(
        State state, Map<String, Integer> offsets,
        Map<String, Long> totals,
        long received, long accepted,
        long duplicate, long invalid
    ) {
        if (!state.nextOffsets.equals(offsets)
            || !state.totals.equals(totals)
            || state.received != received
            || state.accepted != accepted
            || state.duplicate != duplicate
            || state.invalid != invalid
            || state.received !=
                Math.addExact(
                    Math.addExact(accepted, duplicate),
                    invalid)) {
            throw new IllegalStateException(
                "STATE_RECONCILIATION_FAILED");
        }
    }

    public static void main(String[] args) {
        String jobId = "sales-recovery-01";
        String inputSnapshot = "sales-input-v1";
        String rulesVersion = "sum-dedup-v1";

        Map<String, List<SourceRow>> source = Map.of(
            "P0", List.of(
                row(0, "E-100", "BOOK", 120),
                row(1, "E-101", "PEN", 40),
                row(2, "E-102", "BOOK", 30),
                row(3, "E-103", "PEN", 50)
            ),
            "P1", List.of(
                row(0, "E-104", "PEN", 25),
                row(1, "E-100", "BOOK", 120),
                row(2, "E-105", "PEN", -9),
                row(3, "E-106", "BOOK", 80)
            )
        );

        Catalog catalog = new Catalog();
        SourceAcks sourceAcks = new SourceAcks();
        State state = new State(source.keySet());

        // P0:0, P1:0, P0:1 -> C10.
        apply(state, source, "P0", 0);
        apply(state, source, "P1", 0);
        apply(state, source, "P0", 1);
        Snapshot c10 = state.snapshot(
            10, jobId, inputSnapshot, rulesVersion);
        catalog.prepare(c10);
        for (String participant :
                List.of("P0", "P1", "AGGREGATOR")) {
            catalog.ack(10, participant);
        }
        catalog.confirm(10);
        sourceAcks.advance(c10, catalog);
        verify(
            state, Map.of("P0", 2, "P1", 1),
            Map.of("BOOK", 120L, "PEN", 65L),
            3L, 3L, 0L, 0L);
        System.out.println(
            "C10_CONFIRMED next="
                + sorted(c10.nextOffsets())
                + " totals=" + sorted(c10.totals()));

        // Tiep tuc 3 delivery, C11 chi moi PREPARED.
        apply(state, source, "P0", 2);
        apply(state, source, "P1", 1);
        apply(state, source, "P1", 2);
        Snapshot c11 = state.snapshot(
            11, jobId, inputSnapshot, rulesVersion);
        catalog.prepare(c11);
        catalog.ack(11, "P0");
        catalog.ack(11, "AGGREGATOR");

        boolean earlyConfirmRejected = false;
        try {
            catalog.confirm(11);
        } catch (IllegalStateException ex) {
            earlyConfirmRejected =
                "CHECKPOINT_NOT_FULLY_ACKED"
                    .equals(ex.getMessage());
        }
        boolean earlyAckRejected = false;
        try {
            sourceAcks.advance(c11, catalog);
        } catch (IllegalStateException ex) {
            earlyAckRejected =
                "ACK_REQUIRES_CONFIRMED_CHECKPOINT"
                    .equals(ex.getMessage());
        }
        if (!earlyConfirmRejected
            || !earlyAckRejected
            || catalog.latestConfirmed().generation() != 10
            || !sourceAcks.view().equals(
                Map.of("P0", 2, "P1", 1))) {
            throw new IllegalStateException(
                "UNCONFIRMED_C11_WAS_ACCEPTED");
        }
        System.out.printf(Locale.ROOT,
            "C11_PENDING acknowledgments=%d/3"
                + " next=%s%n",
            catalog.ackCount(11),
            sorted(c11.nextOffsets()));
        System.out.println("earlySourceAckRejected=true");
        System.out.println(
            "beforeCrash next="
                + sorted(state.nextOffsets)
                + " totals=" + sorted(state.totals));

        // CRASH: working state vung nho se bi bo.
        // Chon mốc CONFIRMED, KHONG chon C11.
        Snapshot chosen = catalog.latestConfirmed();
        if (chosen.generation() != 10
            || !chosen.jobId().equals(jobId)
            || !chosen.inputSnapshot()
                .equals(inputSnapshot)
            || !chosen.rulesVersion()
                .equals(rulesVersion)) {
            throw new IllegalStateException(
                "RESTORE_METADATA_MISMATCH");
        }
        state = State.restore(chosen);
        verify(
            state, Map.of("P0", 2, "P1", 1),
            Map.of("BOOK", 120L, "PEN", 65L),
            3L, 3L, 0L, 0L);
        System.out.println(
            "restoredFrom=C10 next="
                + sorted(state.nextOffsets)
                + " totals=" + sorted(state.totals));

        // Nhan ban ghi tu safe nextOffset cua TUNG partition.
        for (String partition : List.of("P0", "P1")) {
            List<SourceRow> log = source.get(partition);
            int next = state.nextOffsets.get(partition);
            while (next < log.size()) {
                state.consume(partition, log.get(next));
                next++;
            }
        }
        verify(
            state, Map.of("P0", 4, "P1", 4),
            Map.of("BOOK", 230L, "PEN", 115L),
            8L, 6L, 1L, 1L);

        // Them kiem tra same-ID conflict, state phai giu nguyen.
        State conflictProbe = State.restore(c10);
        boolean eventConflictRejected = false;
        try {
            conflictProbe.consume(
                "P0", row(2, "E-100", "BOOK", 999));
        } catch (IllegalStateException ex) {
            eventConflictRejected =
                "SAME_ID_PAYLOAD_CONFLICT"
                    .equals(ex.getMessage());
        }
        if (!eventConflictRejected) {
            throw new IllegalStateException(
                "EVENT_CONFLICT_NOT_REJECTED");
        }
        verify(
            conflictProbe, Map.of("P0", 2, "P1", 1),
            Map.of("BOOK", 120L, "PEN", 65L),
            3L, 3L, 0L, 0L);

        Snapshot c12 = state.snapshot(
            12, jobId, inputSnapshot, rulesVersion);
        catalog.prepare(c12);
        for (String participant :
                List.of("P0", "P1", "AGGREGATOR")) {
            catalog.ack(12, participant);
        }
        catalog.confirm(12);
        sourceAcks.advance(c12, catalog);
        if (catalog.latestConfirmed().generation() != 12
            || !sourceAcks.view().equals(
                Map.of("P0", 4, "P1", 4))) {
            throw new IllegalStateException(
                "C12_CONFIRMATION_FAILED");
        }
        System.out.println(
            "C12_CONFIRMED next="
                + sorted(c12.nextOffsets())
                + " totals=" + sorted(c12.totals()));

        // Oracle/source coverage cho batch huu han.
        long expectedDeliveries = source.values().stream()
            .mapToLong(List::size)
            .sum();
        long grandTotal = state.grandTotal();
        if (state.received != expectedDeliveries
            || state.seenEventIds.size() != 6
            || grandTotal != 345L) {
            throw new IllegalStateException(
                "SOURCE_COVERAGE_FAILED");
        }

        Report report = new Report(
            jobId, 1, inputSnapshot, rulesVersion,
            c12.nextOffsets(), c12.totals(),
            c12.received(), c12.accepted(),
            c12.duplicate(), c12.invalid(),
            grandTotal);

        InMemorySink sink = new InMemorySink();
        PublishResult first = sink.publish(report);
        // Gia lap ACK lan publish dau bi that lac.
        PublishResult retry = sink.publish(report);

        boolean reportConflictRejected = false;
        try {
            sink.publish(new Report(
                jobId, 1, inputSnapshot, rulesVersion,
                c12.nextOffsets(),
                Map.of("BOOK", 231L, "PEN", 115L),
                c12.received(), c12.accepted(),
                c12.duplicate(), c12.invalid(), 346L));
        } catch (IllegalStateException ex) {
            reportConflictRejected =
                "REPORT_VERSION_CONFLICT"
                    .equals(ex.getMessage());
        }

        Report readback = sink.read(InMemorySink.key(report));
        if (first != PublishResult.STORED
            || retry != PublishResult.REPLAY_IGNORED
            || !reportConflictRejected
            || sink.reportCount() != 1
            || !report.equals(readback)) {
            throw new IllegalStateException(
                "SINK_IDEMPOTENCY_FAILED");
        }

        System.out.printf(Locale.ROOT,
            "received=%d accepted=%d duplicate=%d"
              + " invalid=%d grandTotal=%d%n",
            state.received, state.accepted,
            state.duplicate, state.invalid, grandTotal);
        System.out.println("eventConflictRejected=true");
        System.out.println("sinkFirst=" + first);
        System.out.println("sinkReplay=" + retry);
        System.out.println("sinkConflictRejected=true");
        System.out.println("sinkReadback=PASS");
        System.out.println("recovery=PASS");
    }
}
~~~

Biên dịch và chạy trong môi trường Java 17 trở lên:

~~~bash
javac ConfirmedCheckpointRecoveryDemo.java
java ConfirmedCheckpointRecoveryDemo
~~~

### 9.2. Đầu ra dự kiến

~~~text
C10_CONFIRMED next={P0=2, P1=1} totals={BOOK=120, PEN=65}
C11_PENDING acknowledgments=2/3 next={P0=3, P1=3}
earlySourceAckRejected=true
beforeCrash next={P0=3, P1=3} totals={BOOK=150, PEN=65}
restoredFrom=C10 next={P0=2, P1=1} totals={BOOK=120, PEN=65}
C12_CONFIRMED next={P0=4, P1=4} totals={BOOK=230, PEN=115}
received=8 accepted=6 duplicate=1 invalid=1 grandTotal=345
eventConflictRejected=true
sinkFirst=STORED
sinkReplay=REPLAY_IGNORED
sinkConflictRejected=true
sinkReadback=PASS
recovery=PASS
~~~

### 9.3. Đối soát ba mốc trạng thái

| Mốc | `nextOffsets` | `totals` | Nhánh phân loại | Có thể restore? |
| --- | --- | --- | --- | --- |
| **C10 confirmed** | `{P0:2,P1:1}` | `{BOOK:120,PEN:65}` | 3 accepted | **Có** |
| **C11 staged** | `{P0:3,P1:3}` | `{BOOK:150,PEN:65}` | 4 accepted, 1 duplicate, 1 invalid | **Không** |
| **Sau crash/restore** | `{P0:2,P1:1}` | `{BOOK:120,PEN:65}` | 3 accepted | **Có**, từ C10 |
| **C12 confirmed** | `{P0:4,P1:4}` | `{BOOK:230,PEN:115}` | 6 accepted, 1 duplicate, 1 invalid | **Có** |

Kết quả `C11_PENDING` không được chọn dù nội dung staged của nó **trông có vẻ hợp lý** và nguồn đã đọc qua sáu lần nhận. Không có completion marker và ACK của đủ thành phần, nên **không có bằng chứng khôi phục nhất quán** theo giao thức mô phỏng.

### 9.4. Vì sao chương trình đặt `Catalog.confirm()` riêng?

Nếu `prepare()` tự động tương đương `confirm()`, bất cứ worker nào ghi xong snapshot đều có thể vô tình công bố một điểm khôi phục chưa hoàn chỉnh.

Ở đây:

- `Catalog.prepare` lưu **candidate**.
- `Catalog.ack` ghi ACK của từng participant.
- `Catalog.confirm` chỉ nhận candidate đã đủ `REQUIRED`.
- `Catalog.latestConfirmed` chỉ nhìn kho **confirmed**, bỏ qua C11 còn staged.
- `SourceAcks.advance` kiểm tra checkpoint có đúng trong kho confirmed trước khi tiến cursor.

Đây là **mô phỏng logic**, không phải giao thức đồng thuận bền vững: `Catalog` ở RAM, không chống được crash của chính coordinator. Trong production, completion marker và state artifacts cần được hệ thống checkpoint bảo vệ.

### 9.5. Vì sao snapshot phải chụp `seenEventIds`?

Sau C10, E-100 đã được cộng vào `BOOK=120` từ P0 offset 0. Khi replay suffix P1 offset 1, E-100 xuất hiện lần nữa với cùng payload.

Nếu khôi phục `totals` nhưng **không khôi phục `seenEventIds`**, xử lý E-100 như event mới sẽ cộng thêm 120 và có thể ra **BOOK=350** thay vì **230** sau khi đủ nguồn.

Đó là lỗi *state rollback không đầy đủ*: một phần trạng thái ở generation C10, phần dedup lại bị đặt về rỗng.

### 9.6. Vì sao không ACK nguồn theo C11?

Nếu ack source `P0:3,P1:3` từ C11 mà crash trước khi xác nhận checkpoint, sau restart nguồn có thể không phát lại phần dữ liệu từ C10 tới vị trí đó, trong khi state của C11 **không được bảo đảm tồn tại**. Kết quả có thể thiếu đóng góp từ P0 offset 2 hoặc cách phân loại duplicate/invalid của P1.

Vì vậy, `earlySourceAckRejected=true` là một **kiểm thử quan trọng**: chứng minh code không cho candidate chưa confirmed làm tiến độ nguồn an toàn.

### 9.7. Giới hạn kỹ thuật cần ghi nhớ

1. **Không có durability:** `Catalog`, `SourceAcks` và `InMemorySink` dùng `Map` trong RAM, mất điện sẽ xóa dữ liệu. Crash chỉ mô phỏng bằng cách thay `State`.
2. **Không có transaction thật:** các lời gọi `confirm`, `advance`, `publish` chưa được bao trong một giao thức phân tán; production cần xử lý crash giữa chúng.
3. **Một luồng xử lý:** `State`, `Catalog` và sink không an toàn nếu nhiều thread cùng ghi; muốn scale phải có state owner/lock/barrier/transaction phù hợp.
4. **Offset liên tiếp:** `SourceRow` được giả định có offset bằng index trong list. Broker khác có thể có gap/compaction/resume token.
5. **Không có TTL dedup:** `seenEventIds` giữ toàn job hữu hạn; streaming vô hạn cần backend và horizon replay hợp lệ.
6. **Invalid chỉ được đếm:** sản xuất có thể bắt buộc quarantine bền vững và audit trước khi advance progress.
7. **Không có window/join state thật:** bài phân tích chúng theo khái niệm nhưng demo chỉ có sum theo SKU.
8. **Không đọc checkpoint từ disk/obj store:** `latestConfirmed` chưa kiểm checksum, khả năng restore source hoặc compatibility ngoài metadata chuỗi trong `main`.
9. **Không có broker ACK/network timeout thật:** `SourceAcks` chỉ chặn một lần cập nhật map, còn `sink.publish` chỉ so equality.
10. **Một source snapshot bất biến:** ví dụ không xử lý source schema migration, rebalance, late events hay sink side effects ngoài phạm vi report.

**Phân biệt rạch ròi:** Code chứng minh cách tổ chức mô phỏng các bất biến; **chưa chứng minh** một deployment thực có end-to-end exactly-once.

## 10. Khôi phục thất bại giữa chừng thì làm gì?

Không thể giả định một lần restore luôn hoàn thành. Một checkpoint có thể có nhiều state handles, dữ liệu phục hồi hàng gigabyte, hàng triệu khóa và nhiều partition.

### 10.1. Restore phải có ranh giới commit riêng

Giả sử khôi phục C10:

~~~text
1. Đọc metadata C10
2. Khôi phục state của partition P0
3. Khôi phục 30% state của partition P1
4. Worker crash lần nữa
~~~

Sau restart tiếp theo, **không được dùng mảnh state P0 vừa khôi phục của lần cũ và mảnh P1 mới tải để tự tạo một C10 hoàn chỉnh** nếu không có giao thức chụp/phục hồi xác nhận tính nhất quán.

Một thiết kế an toàn thường:

1. Chọn thế hệ checkpoint đã xác nhận.
2. Tạo vùng state/namespace/restore attempt **riêng**.
3. Tải đủ dữ liệu, validate checksum và metadata.
4. Khôi phục timers/pending/dedup/offset/owner mapping.
5. Chỉ sau khi **tất cả thành phần sẵn sàng** mới bật xử lý nguồn và công bố owner mới.
6. Nếu restore fail, bỏ vùng state chưa hoàn tất, retry theo budget từ mốc đã xác nhận.

Các framework có thể dùng cơ chế nội bộ khác, nhưng cùng một nguyên tắc: **partial restore không trở thành checkpoint mới bằng cách suy đoán**.

### 10.2. Recovery có thể lặp đi lặp lại

Một worker có thể crash trong lúc replay sau C10. Khi đó:

- Nếu chưa có checkpoint mới hoàn tất, vẫn có thể restore lại **C10**.
- Nếu C12 đã hoàn tất và usable, lần sau có thể chọn **C12**, phù hợp retention/compatibility.
- Nếu sink đã nhận report từ lần replay trước, các lần publish lại phải **idempotent**.
- Nếu source không còn giữ dữ liệu sau mốc C10, phải **BLOCK hoặc phục hồi từ nguồn canonical khác**; không thể làm như mọi sự kiện còn tồn tại.

Điểm khôi phục được xác nhận là **mốc tham chiếu ổn định**, không phải cam kết rằng recovery chỉ chạy đúng một lần.

### 10.3. Fencing owner cũ

Trong phân tán, một worker bị mất heartbeat có thể vẫn đang chạy trong lúc coordinator khởi động owner mới. Hai worker cùng ghi sink cho một khóa là nguy cơ:

~~~text
Owner cũ epoch=5: xử lý A version 100
Owner mới epoch=6: restore C10 và tiến A version 101
Owner cũ tỉnh lại: gửi snapshot A version 100
~~~

Nếu sink chỉ nhận “last request wins”, snapshot version 100 có thể ghi đè 101. Có thể dùng **lease/epoch/fencing token**, cùng kiểm tra version của output để từ chối owner lỗi thời. `status=RECOVERING` của coordinator **không tự dừng** network request đang bay từ owner cũ.

## 11. Source ACK, checkpoint confirmation và sink commit

### 11.1. Một thứ tự khôi phục khả thi

Mô hình logic cho công việc stateful:

~~~mermaid
sequenceDiagram
    participant Src as Source
    participant W as Workers
    participant CP as Checkpoint coordinator
    participant Sink as Idempotent sink
    Src->>W: Records theo offset
    W->>W: Dedup/aggregate/window state
    CP->>W: Trigger C12
    W-->>CP: State handles + positions + ACKs
    CP->>CP: Durable completion marker C12
    CP-->>W: C12 CONFIRMED
    W->>Src: Commit source progress (theo protocol)
    W->>Sink: Publish versioned snapshot
    Sink-->>W: Stored / replay ignored
    W->>Sink: Readback nếu ACK không rõ
~~~

**Đây là sơ đồ khái niệm.** Một số engine thực hiện sink prepare/commit **đồng bộ với checkpoint** theo thứ tự khác; có hệ giữ source offsets trong checkpoint mà không thực hiện một ACK riêng như sơ đồ. Không cố chuyển sơ đồ thành thứ tự API cho mọi hệ thống.

### 11.2. Tại sao không ACK trước khi checkpoint hoàn tất?

Nếu ACK khiến nguồn xóa hoặc không cho replay prefix, một `C11` chưa được xác nhận không bảo vệ state đã tính trong prefix ấy.

~~~text
Working cursor P1=3
C11 chưa confirmed
Source ACK P1=3
Crash → restore C10 với P1=1
Source không còn replay được P1 offsets 1,2
~~~

Kết quả có thể thiếu thông tin khử trùng lặp, phân loại invalid hoặc bản ghi hợp lệ. Thiết kế phải biết **source còn khả năng replay đến đâu** chứ không chỉ biết worker đã thấy vị trí nào.

### 11.3. ACK nguồn thành công không có nghĩa sink thành công

Ngay cả khi C12 confirmed và source ACK an toàn, nếu sink đang `PUBLISHING` nhưng chưa commit, hệ thống không được ghi `SUCCEEDED`. Checkpoint state có thể giúp **phát lại snapshot report** mà không cần đọc lại toàn nguồn, nhưng phải có transaction/idempotency phù hợp.

### 11.4. Phân biệt sink snapshot và sink delta

Với báo cáo:

~~~text
SNAPSHOT run=sales-recovery-01, version=1
BOOK=230, PEN=115
~~~

Gửi lại **cùng snapshot** nên trả idempotent success. Ngược lại:

~~~text
DELTA event=E-106, BOOK += 80
~~~

Nếu sink cộng delta hai lần vì ACK thất lạc, kết quả bị nhân đôi. Dùng **idempotency key theo sự kiện hoặc transaction** nếu phải ghi delta; không dùng `(jobId,version)` cho tất cả các delta khác nhau trong một job nếu nó khiến các delta hợp lệ bị coi là một bản trùng.

### 11.5. Exactly-once phải có phạm vi

| Phạm vi được tuyên bố | Cần chứng minh |
| --- | --- |
| Một phép fold trong bộ nhớ | Không áp dụng cùng sự kiện logic hai lần trong state hiện hành |
| Checkpoint/replay của state | State và positions khôi phục nhất quán, dedup theo horizon |
| State + source ACK | Không ACK prefix chưa có cách khôi phục |
| State + external sink | Side effect có transaction/idempotency hoặc commit protocol |
| End-to-end job | Manifest nguồn đủ, error policy, checkpoint, sink và terminal status được xác minh |

Không gọi “exactly-once end-to-end” chỉ vì broker phát lại được và engine có checkpoint. Tính đúng của report còn phụ thuộc **ID, rules, lỗi nguồn, late events, source coverage, sink semantics** và sự nhất quán của các bước.

## 12. Checkpoint với event time, window và join

### 12.1. Một window có nhiều vòng đời

Với tumbling window `[10:00,10:05)`, cho allowed lateness 2 phút:

~~~text
Watermark 10:05 → phát ON_TIME
Watermark 10:06 → vẫn chấp nhận late event hợp lệ
Watermark 10:07 → FINAL theo chính sách minh họa
Watermark 10:08 → có thể cleanup nếu retention/commit cho phép
~~~

Một checkpoint ở **watermark 10:06** có thể cần giữ:

- Tổng theo `(key,window)`, count, min/max...
- Dấu `ON_TIME` đã phát.
- Phiên bản snapshot output đã công bố.
- Dedup của những event đã được tính.
- Watermark/timer metadata.
- Pending/retraction hoặc sửa số liệu do late event.

Restore **chỉ tổng số** mà không restore timer và output version có thể phát một bản ON_TIME lần hai rồi bị downstream cộng như delta, hoặc chốt window không đúng lúc.

### 12.2. Watermark không phải offset

`watermark=10:06` nói về **tiến độ event time theo hợp đồng engine**, còn `P0.nextOffset=500` nói về vị trí log đã checkpoint.

Hai dữ kiện cần phối hợp nhưng **không thể thay thế nhau**. Nếu khôi phục watermark mới nhưng positions cũ, nhiều event timestamp cũ có thể bị đánh `TOO_LATE` trong khi trước crash chúng chưa được xử lý an toàn.

### 12.3. State của join hai nguồn

Giả sử:

~~~text
Stream A: PaymentReceived(orderId=O-01)
Stream B: OrderCreated(orderId=O-01)
~~~

`PaymentReceived` có thể đã đọc, được lưu vào **pending join** nhưng chưa có order để kết hợp. Nếu checkpoint source A đã tiến nhưng không lưu pending state, recovery có thể **mất payment khỏi kết quả join**.

Checkpoint cần bao gồm trạng thái chờ từ cả hai nguồn và tiến độ `nextOffset` tương ứng, hoặc có cơ chế replay an toàn. Lỗi một nguồn chậm không phải lý do để đồng nhất offset của hai nguồn.

### 12.4. Session và window cleanup

Với session windows, một late event có thể làm hai session **merge**; timer cleanup cho session cũ phải được quản lý theo cơ chế engine. Restore từ checkpoint cần biết **session nào còn khả năng thay đổi**, timer nào đã đăng ký và output nào cần retract/update.

Không tự đặt state TTL theo **thời điểm crash hoặc restart** nếu điều đó làm thay đổi allowed-lateness contract. Một lần restart không nên tự kéo dài thời gian chấp nhận late event của tất cả window.

## 13. Batch, micro-batch và streaming chọn mốc khôi phục khác nhau

| Khía cạnh | Batch hữu hạn | Micro-batch | Streaming liên tục |
| --- | --- | --- | --- |
| **Đầu vào** | File/snapshot/range manifest | Offset range theo epoch | Log/stream liên tục |
| **Checkpoint** | Giữa stage hoặc sau nhóm task | State và epoch progress | Barrier/state backend định kỳ |
| **Restore** | Từ checkpoint hoàn tất hoặc rerun job | Khôi phục epoch committed trước | Từ checkpoint usable gần nhất |
| **Replay** | Rerun range/task chưa commit | Rerun epoch chưa an toàn | Reconsume từ cursor khôi phục |
| **Fan-in** | Chờ tất cả task logic của manifest | Chờ mọi partition của epoch | Theo checkpoint/watermark/chặng |
| **Output** | File/report versioned/atomic publish | Sink theo epoch idempotent | Transaction/upsert/delta có semantics |
| **Đích cuối** | `SUCCEEDED` sau nguồn đủ và sink commit | Epoch succeeded từng đợt | Luồng không có final toàn cục tự nhiên |
| **Lỗi đặc biệt** | Partial attempt/straggler | Duplicate epoch output | Window state/timer/dedup lâu dài |

### 13.1. Batch: có thể rerun toàn bộ từ nguồn

Nếu nguồn hữu hạn và immutable, thay vì duy trì checkpoint trung gian, hệ có thể **rerun toàn job** rồi atomically replace report version. Chi phí là phải tính lại từ đầu, nhưng giao thức có thể đơn giản hơn.

Rerun an toàn cần:

- Manifest/snapshot nguồn không thay đổi.
- Rules/schema version đã chốt.
- Phân loại invalid/duplicate nhất quán.
- Sink không append report lần mới lên report cũ một cách làm tăng kết quả.
- Chỉ publish khi **đủ task/partition**, không nhầm task attempt với task logic.

### 13.2. Micro-batch: epoch chưa commit cần được xử lý lại

~~~text
epoch 40: COMPLETED, output version 40
epoch 41: state đã tính, checkpoint/output chưa COMMITTED
CRASH
restore epoch 40
replay input của epoch 41
commit output epoch 41 một cách idempotent
~~~

Không được nhảy từ 40 sang 42 chỉ vì input offset của 42 đã được fetched. Nếu hệ có output 41 ở sink nhưng commit marker bị mất, phải **đối soát theo epoch/version** trước khi ghi lại.

### 13.3. Streaming: checkpoint hoàn tất nhưng job tiếp tục

Một job event stream có thể có C100, C101, C102 đã hoàn tất và tiếp tục chạy nhiều năm. Recovery từ C102 chỉ đưa nó trở lại **một mốc xử lý**, không chứng minh đã xử lý hết mọi nguồn hoặc mọi cửa sổ.

Để quan sát completeness theo window, cần watermark/lateness/finalization riêng; để xem còn bao nhiêu dữ liệu chưa xử lý, cần source lag/positions theo partition. **Đừng dùng checkpoint ID lớn làm bằng chứng rằng báo cáo đã bắt kịp toàn nguồn.**

## 14. Checkpoint và điều tiết tải khi recovery

### 14.1. Chi phí phải được tính trước

Recovery có thể đồng thời gây:

- Đọc state snapshot lớn từ object store.
- Giải nén/deserialization, nạp index và timer.
- Replay hàng triệu sự kiện từ broker.
- Phát lại request tới DB/sink hoặc rehydrate cache.
- Dồn tải vào một vài hot partitions.
- Đồng bộ và checkpoint lại khi đã bắt kịp.

Nếu toàn bộ worker restart rồi cùng replay **tối đa tốc độ**, hệ thống downstream có thể lại quá tải, khiến recovery lặp đi lặp lại.

### 14.2. Recovery backpressure

Một chiến lược có thể gồm:

1. Giới hạn worker/concurrency trong lúc restore.
2. Áp dụng rate limit vào source replay nếu broker hỗ trợ.
3. Giới hạn `in-flight`, queue bytes và số request sink.
4. Chờ checkpoint/commit hợp lệ trước khi ACK tiến độ mới.
5. Theo dõi gap/backlog, hot key và retry storm.
6. Sau khi bắt kịp và đối soát, tăng dần tới tốc độ xử lý bình thường.

**Backpressure phải bảo vệ tính đúng:** không xóa state chưa checkpoint hoặc đánh dấu source offset đã xử lý chỉ để giảm hàng đợi.

### 14.3. Khoảng checkpoint và chi phí replay

| Checkpoint thường xuyên | Checkpoint thưa |
| --- | --- |
| Tốn CPU, I/O, network và storage thường xuyên hơn | Ít overhead checkpoint trong quá trình chạy |
| Recovery thường replay ít hơn | Có thể cần replay nguồn dài hơn |
| Cần dọn checkpoint cũ an toàn | Phụ thuộc retention nguồn lâu hơn |
| Có thể tạo backpressure tại barrier | Recovery time và áp lực downstream có thể cao |

Không có “checkpoint cứ mỗi 5 giây” là tối ưu mặc định. Cần đo **state size, snapshot duration, throughput, RPO/RTO, nguồn retention, sink limits và thời gian khôi phục thực tế**.

### 14.4. Retention của checkpoint

Giữ duy nhất một checkpoint mới nhất dễ gây rủi ro nếu nó **được xác nhận nhưng artifact lỗi**. Giữ nhiều thế hệ có thể hỗ trợ fallback, nhưng:

- Chúng có thể chia sẻ base snapshot/incremental artifacts; dọn sai có thể làm hỏng nhiều thế hệ.
- Checkpoint cũ hơn có thể **không còn replay được từ nguồn** do log retention.
- Rules/schema/topology mới có thể không tương thích với checkpoint quá cũ.
- Retention cũng chịu chi phí lưu trữ và quyền truy cập.

**Chính sách giữ checkpoint và chính sách giữ source log cần được thiết kế cùng nhau**, không xem là hai cấu hình độc lập.

## 15. Ma trận kiểm thử trước khi tin vào recovery

Chạy một job bình thường không lỗi đến `SUCCEEDED` **không chứng minh** quy trình recovery đúng. Cần chủ ý gây lỗi tại những điểm mà state, source progress và sink có thể lệch nhau.

### 15.1. Kiểm thử chọn checkpoint

| Tình huống | Dữ liệu của coordinator | Phản ứng đúng |
| --- | --- | --- |
| C10 confirmed, C11 chỉ prepared | Chưa đủ ACK/marker C11 | Chọn C10 |
| C11 có ACK P0 và AGGREGATOR, thiếu P1 | 2/3 ACK | Không confirm C11 |
| C11 đã nhận mọi ACK nhưng chưa commit marker | Trạng thái completion chưa bền vững | Không tự chọn C11 |
| C11 confirmed nhưng thiếu artifact P1 | Không usable | Fallback mốc usable có thể replay hoặc BLOCK |
| C11 confirmed nhưng serializer mới không tương thích | Metadata mismatch | Migration có kiểm soát hoặc fallback/BLOCK |
| C10 confirmed nhưng nguồn đã xóa phần cần replay | Không đủ retention | BLOCK, khôi phục snapshot canonical khác nếu có |
| C10 confirmed, C11 aborted, C12 chưa có | C10 vẫn là confirmed cuối | Restore C10, không trộn C11 |
| C10/C11 đều confirmed và usable | Hai mốc hợp lệ | Ưu tiên mốc phù hợp mới hơn theo giao thức |
| Không có checkpoint nào được xác nhận | Chưa có safe recovery point | Rerun từ nguồn ban đầu/snapshot nếu còn hoặc BLOCK |

### 15.2. Kiểm thử crash tại ranh giới dữ liệu

| Điểm chèn crash | Điều có thể xảy ra | Bất biến cần kiểm |
| --- | --- | --- |
| Trước khi fetch | Chưa đọc record mới | Không tự tăng state/progress |
| Sau fetch, trước validate | Event đang trong RAM | Replay được hoặc pending durable |
| Sau validate/dedup, trước mutate aggregate | Một nhánh đã được phân loại tạm | Restore/replay không mất nhánh |
| Sau mutate aggregate, trước checkpoint | State RAM mới chưa bền vững | Restore confirmed cũ và replay |
| Sau worker snapshot, trước coordinator marker | Candidate còn incomplete | Không được chọn candidate |
| Sau coordinator marker, trước source ACK | Source có thể phát lại | Restore mốc confirmed và replay an toàn |
| Sau source ACK, trước sink publish | Checkpoint còn state/report có thể tái tạo | Retry publish, không báo SUCCEEDED sớm |
| Sau sink commit, trước ACK client | Kết quả có thể đã lưu | Idempotent retry/readback |
| Trong lúc fallback checkpoint cũ | State mới có thể tải một phần | Bỏ partial restore và tải lại |
| Trong rebalance/handover | Hai owner có thể đang chạy | Fencing token/epoch chặn owner cũ |
| Khi source retention vừa hết | Không fetch được suffix | Không giả lập success hoặc bỏ qua |
| Sau window FINAL, trước cleanup checkpoint | Timer/state chưa đồng bộ | Không phát final/tính delta trùng |

### 15.3. Bất biến cần đối soát

Với batch mô phỏng tám record, khi đã hoàn tất:

\[
N_{\mathrm{read}}=
N_{\mathrm{accepted}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{invalid}}=
6+1+1=8
\]

Đồng thời:

\[
State_{\mathrm{BOOK}}=230,\quad
State_{\mathrm{PEN}}=115,\quad
Total=345
\]

**Cần so theo từng SKU**, không chỉ một tổng chung: `BOOK=240,PEN=105` cũng tổng 345 nhưng sai nghiệp vụ.

Đối với một checkpoint đã xác nhận, các thành phần trong snapshot phải cùng generation:

\[
Positions(C),\ Dedup(C),\ Aggregates(C),\
WindowState(C),\ OutputMetadata(C)
\]

Nếu state đã chụp khi chỉ có P1 offset 1, nhưng progress trong manifest lại là P1 offset 3, checkpoint **không biểu diễn một cut an toàn** theo mô hình prefix của bài.

### 15.4. Negative tests quan trọng

- Bản ghi offset 3 tới khi đang cần offset 2: **không được nhảy prefix** trong source có offsets liên tiếp.
- Cùng `eventId` nhưng amount khác: **CONFLICT**, không chọn payload tới sau.
- Sink cùng `(jobId,version)` và payload khác: **CONFLICT**, không overwrite.
- Worker cũ gửi report version thấp hơn sau failover: sink phải từ chối nếu giao thức yêu cầu phiên bản mới nhất.
- Có một record còn pending nhưng job đã gắn `SUCCEEDED`: test phải **fail**.
- Checkpoint C11 không đủ ACK nhưng source ACK theo C11: test phải **fail**.
- Checkpoint confirmed artifact hỏng: restore phải báo **unusable**, không âm thầm dùng map rỗng.
- Source không còn dữ liệu từ safe nextOffset: phải báo **unrecoverable/fallback-needed**, không tiếp tục từ fetched offset mới.
- Restore state nhưng quên dedup history: test replay E-100 phải phát hiện **BOOK tăng sai lên 350** trong ví dụ.

### 15.5. Differential và fault injection

Một bộ kiểm thử tổng quát:

~~~text
oracle = runSequentially(sourceSnapshot, rulesVersion)

for crashPoint in allRelevantBoundaries:
    runUntil(crashPoint)
    crashWorkersAndCoordinator()
    restoreLatestConfirmedUsableCheckpoint()
    replayFromRestoredPositions()
    finalizeWithIdempotentSink()
    assert perKeyState == oracle.perKeyState
    assert counters == oracle.counters
    assert sourceCoverage == manifest
    assert sinkReport == oracle.report
~~~

Đây là **pseudocode chiến lược kiểm thử**, không phải command để chạy trong STEP 4. Trên hệ thật, cần bao gồm crash khi coordinator đang ghi marker, khi object store chậm và khi network mất ACK.

**Test fault injection tăng độ tin cậy chứ không thay thế lập luận về giao thức.** Một trăm lần restart thành công không chứng minh mọi trạng thái phân tán đều an toàn nếu vẫn thiếu consistent snapshot hoặc idempotency.

## 16. Quan sát checkpoint nào thực sự an toàn

| Chỉ số/thuộc tính | Vai trò | Cảnh báo khi |
| --- | --- | --- |
| `latest_requested_checkpoint_id` | Thế hệ checkpoint vừa yêu cầu | Tăng nhưng không có thế hệ hoàn tất |
| `latest_confirmed_checkpoint_id` | Mốc đã được coordinator xác nhận | Đứng yên lâu |
| `latest_usable_checkpoint_id` | Mốc confirmed còn artifact và compatibility | Nhỏ hơn confirmed hoặc không tồn tại |
| `checkpoint_age_seconds` | Độ cũ mốc phục hồi khả dụng | Vượt ngưỡng recovery/SLO |
| `checkpoint_duration_seconds` | Thời gian tạo snapshot/confirm | Tăng cùng backpressure |
| `checkpoint_failed_total` | Số lần abort/timeout/lỗi | Có xu hướng tăng |
| `checkpoint_ack_pending` | Thành phần chưa ACK mốc hiện tại | Một partition chậm kéo dài |
| `checkpoint_state_bytes` | Kích thước state/in-flight | Lớn vượt capacity |
| `source_fetched_position` | Đã đọc tới đâu | Tiến quá xa so với safe progress |
| `source_safe_next_position` | Boundary phục hồi của từng partition | Không tăng hoặc lệch với ACK |
| `source_acked_position` | Nguồn ghi nhận tiến độ | Vượt safe checkpoint trái contract |
| `recovery_selected_generation` | Mốc được chọn sau crash | Fallback bất ngờ nhiều thế hệ |
| `recovery_replay_records_total` | Số record được đọc lại | Tăng đột biến |
| `recovery_duration_seconds` | Thời gian đạt trạng thái có thể phục vụ | Vượt RTO |
| `recovery_attempts_total` | Số lần restore/restart | Retry storm |
| `source_retention_gap` | Nguồn thiếu log cần replay | Recovery có thể bất khả thi |
| `dedup_conflict_total` | Xung đột ID/payload | Cần đối soát nguồn |
| `sink_idempotent_replay_total` | Report trùng được bỏ qua | Retry tăng |
| `sink_commit_unknown_total` | Timeout khi chưa biết kết quả commit | Cần readback |
| `reconciliation_mismatch_total` | Output khác nguồn/oracle | **BLOCK publish** |

### 16.1. Đo khoảng cách giữa fetch và checkpoint

Giả sử:

~~~text
P0 fetchedNext=10000
P0 checkpointedNext=7000
~~~

Khoảng cách `3000` ở đây là **đơn vị offset**, không mặc nhiên bằng **3000 record** nếu log có gap/compaction/control records. Nhưng đây là dấu hiệu worker có thể phải replay phần lớn tiến độ mới nhất sau crash.

Cần gắn metric theo **stage/partition**, không rút gọn thành một `maxOffset` của toàn cluster.

### 16.2. Nhận diện checkpoint pending quá lâu

Một checkpoint được yêu cầu cách đây 5 phút nhưng vẫn thiếu ACK từ operator join có thể do:

- Backpressure ở một input.
- Snapshot state lớn hoặc I/O backend chậm.
- Operator crash hoặc mạng mất kết nối.
- Barrier bị chậm vì partition lag.
- Pending async side effects chưa đến mốc an toàn.

Không giải quyết bằng cách **tự đánh dấu coordinator confirmed** khi vẫn thiếu operator. Hãy điều tra thiếu ACK, thời gian snapshot và cơ chế barrier đúng của engine.

### 16.3. Tránh bùng cardinality ở metric

Không gắn hàng triệu `eventId`, `accountId`, session ID hoặc file path đầy đủ vào nhãn metric; chúng vừa gây áp lực bộ nhớ hệ observability vừa có thể làm lộ dữ liệu không cần thiết.

Nên dùng nhãn có giới hạn như `job`, `stage`, `partition`, `result`, và lưu chi tiết audit theo sự kiện tại kho có phân quyền/retention phù hợp.

## 17. Runbook phục hồi từ checkpoint đã xác nhận

### 17.1. Giai đoạn A: dừng tác động không an toàn

1. Đánh dấu run/operator đang lỗi `RECOVERING`, không công bố output mới là final.
2. Fencing owner cũ bằng epoch/lease hoặc cách tương đương nếu xử lý phân tán.
3. Ngăn source ACK vượt mốc có thể phục hồi theo giao thức.
4. Ghi nhận `jobId`, source snapshot, rules version, attempt/epoch và nguồn sự cố.
5. Không xóa state artifacts hoặc source log đang được recovery tham chiếu.

### 17.2. Giai đoạn B: chọn mốc

1. Tra **danh sách completed checkpoints**, không lấy folder newest.
2. Kiểm tra manifest, số operator bắt buộc, checksum, state handles.
3. Xác minh tương thích serializer, rules và topology/partition layout.
4. Kiểm tra có thể replay từ mỗi source position.
5. Chọn **newest confirmed usable** và ghi rõ nguyên nhân nếu phải fallback.
6. Nếu không có mốc nào dùng được, **BLOCK** và chuyển sang recovery từ nguồn canonical/snapshot theo kế hoạch, không tự tạo dữ liệu.

### 17.3. Giai đoạn C: restore nhất quán

1. Tạo vùng restore riêng; nạp state theo đúng generation.
2. Khôi phục keyed/window/join/dedup state, pending, timers và source positions.
3. Reassign owners và chặn epoch cũ.
4. Chờ mọi thành phần đủ điều kiện phục vụ.
5. Nếu một thành phần restore lỗi, bỏ lần restore dở; không trộn với state thế hệ khác.

### 17.4. Giai đoạn D: replay và chụp mốc mới

1. Resume từ `safeNextOffset` từng partition theo checkpoint.
2. Điều tiết tốc độ replay tránh overload downstream.
3. Thực thi lại validation/dedup/business rules cùng version.
4. Theo dõi replay count, conflict, pending gaps và window lateness.
5. Chỉ tăng safe checkpointed source position khi mốc mới **được xác nhận**.
6. Nếu replay làm lộ data conflict, dừng hoặc quarantine theo policy; không tùy chọn last-arrival-wins.

### 17.5. Giai đoạn E: đối soát và công bố

1. Xác minh đủ manifest/ranges/partitions hoặc checkpoint/window boundary cần thiết.
2. So kết quả **theo key/window/version** với oracle/canonical snapshot.
3. Publish qua sink có idempotency/transaction phù hợp.
4. Nếu ACK không rõ, **readback trước khi retry gây tác động**.
5. Chỉ ghi `SUCCEEDED` sau khi kết quả và commit được xác minh.
6. Ghi thông tin recovery: mốc checkpoint, replay range, corrections, lỗi và metric.

### 17.6. Khi runbook phải dừng lại

Các trường hợp cần thông báo rõ:

- **`NO_CONFIRMED_CHECKPOINT`:** chưa từng có mốc xác nhận.
- **`CHECKPOINT_ARTIFACT_MISSING`:** manifest có nhưng state không đọc được.
- **`INCOMPATIBLE_STATE_VERSION`:** schema/rules không thể restore an toàn.
- **`SOURCE_REPLAY_UNAVAILABLE`:** log từ safeNextOffset không còn.
- **`DEDUP_SCOPE_UNKNOWN`:** không xác định replay sẽ tính trùng hay không.
- **`SINK_COMMIT_UNKNOWN`:** chưa biết sink có ghi thành công.
- **`RECONCILIATION_FAILED`:** kết quả sai hoặc thiếu input/partition.

Không tự xử lý các tình huống này bằng cách “skip record rồi tiếp tục” khi công việc có hợp đồng tính đúng tiền, tồn kho hoặc báo cáo nghiệp vụ.

## 18. Những ngộ nhận khiến recovery mất hoặc nhân đôi dữ liệu

| Ngộ nhận | Rủi ro | Cách hiểu đúng |
| --- | --- | --- |
| “Checkpoint mới nhất có ID lớn nhất là tốt nhất.” | Chọn bản chưa hoàn tất | Chọn **confirmed + usable + compatible + replayable** |
| “Worker ghi snapshot xong nghĩa cả job đã checkpoint xong.” | Thiếu state của operator khác | Cần coordinator completion theo giao thức |
| “Một số worker ACK là đủ.” | Snapshot partial | Mọi participant bắt buộc phải có bằng chứng hoàn tất |
| “Mọi ACK đã tới, không cần completion marker.” | Coordinator crash không còn mốc bền vững | Cần xác nhận durable/completion metadata |
| “File checkpoint nằm trên đĩa nghĩa có thể restore.” | File orphan/hỏng/thiếu dependency | Kiểm manifest, checksums, state handles |
| “CONFIRMED thì chắc chắn restore được.” | Artifact bị xóa, nguồn hết retention | Kiểm **usable**, fallback/BLOCK |
| “Offset lớn hơn nghĩa sự kiện cũ đã xử lý an toàn.” | Offset fetched không phải safe prefix | Dùng source progress của checkpoint |
| “P0 offset lớn hơn P1 offset nghĩa toàn hệ đã tiến xa hơn.” | Offset khác partition không so toàn cục | Giữ vector theo partition |
| “Khôi phục state mới nhất trong RAM sẽ tiết kiệm replay.” | Working state chưa được snapshot | Bỏ working state lỗi, restore checkpoint confirmed |
| “Khôi phục totals đủ rồi, dedup state không quan trọng.” | Replay E-100 nhân đôi BOOK | Restore dedup cùng generation |
| “Cộng phần RAM sau crash vào C10 sẽ ra C11.” | Double count hoặc tính nhầm partial | Replay từ nguồn theo mốc C10 |
| “C11 chưa confirmed nhưng source ACK theo C11 vẫn an toàn.” | Mất khả năng replay suffix | Chỉ ACK theo checkpoint/protocol an toàn |
| “Source ACK đồng nghĩa sink ACK.” | Output bên ngoài chưa commit | Đối soát sink và nguồn riêng |
| “Sink timeout nghĩa chắc chắn ghi thất bại.” | Retry tạo double effect | Query idempotency key/transaction status |
| “Snapshot report gửi lại phải cộng thêm.” | Nhân đôi báo cáo | Upsert theo version, không cộng snapshot |
| “Exactly-once state nghĩa exactly-once ở API ngoài.” | Side effects lặp | Có transaction/idempotency end-to-end |
| “Restore watermark mới với offset cũ không sao.” | Bỏ late event hợp lệ | Restore state/watermark/timers nhất quán |
| “Session window chỉ cần restore sum.” | Mất merge/timer/retraction | Restore toàn window lifecycle |
| “Tăng worker trong recovery không cần fencing.” | Owner cũ ghi đè kết quả mới | Epoch/lease/fencing |
| “Source log đã hết thì cứ chạy từ offset gần nhất.” | Mất dữ liệu mà không báo | BLOCK hoặc snapshot/backfill có đối soát |
| “Số tổng cuối đúng là đủ.” | Các key sai bù trừ nhau | Đối soát theo key/window/version |
| “Có checkpoint thành công là batch SUCCEEDED.” | Còn input/task/sink chưa commit | Completion barrier/manifest riêng |
| “Retry không giới hạn giúp recovery chắc chắn thành công.” | Retry storm, sink quá tải, retention hết | Budget, backoff, backpressure và giám sát |
| “Đo nhiều metric hơn thì không ảnh hưởng pipeline.” | Cardinality, logging overhead, rò dữ liệu | Metrics bounded và phân quyền audit |

## 19. Bài tập tình huống

### 19.1. Tình huống A: điểm khôi phục nào được dùng?

Một cluster ghi:

~~~text
C40: CONFIRMED, tất cả state handles còn, compatible
C41: ABORTED vì timeout operator P2
C42: PREPARED, P0/P1 ACK, P2 chưa ACK
CRASH
~~~

**Yêu cầu:** Chọn mốc để restore; nêu vì sao không dùng C42; ghi điều kiện còn phải xác minh.

**Hướng giải:** C40 là **ứng viên** mới nhất được xác nhận. Trước khi restore, phải kiểm artifact, schema/rules và **source replay availability**. Không dùng C42 vì P2 chưa ACK; file snapshot của P0/P1 không đủ tạo cut toàn cụm.

### 19.2. Tình huống B: checkpoint xác nhận nhưng nguồn thiếu dữ liệu

~~~text
C40 confirmed:
  P0.safeNext=500
Source P0 sau retention:
  earliestReadable=650
~~~

**Yêu cầu:** Có được resume ngay từ 650 không? Còn phương án nào?

**Hướng giải:** **Không**, vì có thể mất offsets 500..649 theo nguồn có offset liên tiếp. Cần giữ job `BLOCKED/RECOVERING`; kiểm tra còn checkpoint khác **phù hợp và có replay**, hoặc nguồn canonical snapshot/backfill thay thế, rồi đối soát. Điểm checkpoint mới hơn có thể giúp nếu nó **được xác nhận, usable, compatible và cho nguồn đọc lại từ vị trí phù hợp**. Không bịa dữ liệu bị mất.

### 19.3. Tình huống C: sink đã có kết quả nhưng client mất ACK

~~~text
Publish report run=J1/v3, sum=900
Sink STORED nhưng mất phản hồi
Client timeout và muốn gửi lại
~~~

**Yêu cầu:** Khi nào có thể retry an toàn?

**Hướng giải:** Nếu sink có idempotency key `(J1,v3)` với content equality, retry cùng report có thể trả “already stored” mà không cộng thêm. Nếu cùng version/payload khác phải báo conflict. Khi sink không có API readback/transaction/idempotency, không thể giả định retry là exactly-once.

### 19.4. Tình huống D: checkpoint có pending event

~~~text
Key A:
  lastAppliedVersion=5
  pending={version7: SET(100)}
Source offset của v7 đã ACK
~~~

**Yêu cầu:** State checkpoint phải giữ gì?

**Hướng giải:** Nếu source không còn replay v7, checkpoint phải giữ **pending event v7**, lastAppliedVersion và state value, cùng thông tin gap v6, dedup/offset. Nếu chỉ giữ `lastAppliedVersion=5` và source ACK đã vượt v7, một crash sẽ làm mất v7. Chưa được gắn key `COMPLETED` vì vẫn thiếu v6.

### 19.5. Tình huống E: recovery xuyên nhiều worker

~~~text
Worker cũ epoch=11 đã bị mất heartbeat
Worker mới epoch=12 đã restore và ghi A version=30
Worker cũ tiếp tục ghi A version=29 sau khi mạng phục hồi
~~~

**Yêu cầu:** Sử dụng biện pháp nào để tránh overwrite?

**Hướng giải:** Fencing token/epoch/lease ở nơi ghi, kết hợp output version monotonic và idempotency nếu phù hợp. Không chỉ dựa vào việc coordinator “đã đánh dấu worker cũ offline”.

### 19.6. Tình huống F: window và checkpoint thuộc hai mốc khác nhau

~~~text
State snapshot:
  window W0 còn OPEN tại watermark=10:04
Resume metadata sai:
  watermark=10:08 (W0 đã vượt FINAL)
~~~

**Yêu cầu:** Điều gì có thể sai?

**Hướng giải:** Bản ghi W0 còn phải replay có thể bị coi quá muộn và bị loại, trong khi trước crash W0 vẫn mở; đồng thời timer/FINAL có thể chạy sai. Watermark, window state, timer metadata và safe source position phải cùng một điểm khôi phục.

## 20. Tự kiểm tra

### Câu hỏi

1. Một checkpoint đang `IN_PROGRESS` khác gì checkpoint đã `CONFIRMED`?
2. Khi worker P0 và aggregator đã ACK nhưng P1 chưa ACK, có nên chọn checkpoint ấy để restore không? Vì sao?
3. “Tất cả worker ACK” có luôn đồng nghĩa completion marker đã bền vững không?
4. Vì sao checkpoint đã `CONFIRMED` vẫn có thể **không usable**?
5. Nêu bốn yếu tố cần kiểm tra trước khi chọn mốc khôi phục.
6. Với C10 `{P0:2,P1:1}`, worker sẽ replay từ offset nào trên từng partition?
7. C11 mới hơn C10 nhưng chưa confirmed. Khi crash, có thể giữ totals từ C11 và positions từ C10 không?
8. Tại sao source offset cần đi cùng partition ID và input snapshot?
9. Khác biệt giữa fetched position, applied position, checkpointed position và source ACK?
10. Khi P0 offset 12 đã hoàn tất nhưng offset 11 còn pending, vì sao không lấy `maxSeenOffset+1=13` làm safe cursor?
11. Trong ví dụ tám record, có bao nhiêu accepted, duplicate và invalid? Tổng BOOK/PEN là bao nhiêu?
12. Nếu restore totals của C10 nhưng không restore `seenEventIds`, E-100 tại P1 có thể làm BOOK sai thành bao nhiêu?
13. Khi C11 chưa confirmed, lệnh ACK source theo C11 phải được xử lý thế nào?
14. Sau crash trong lúc đang restore C10, có được trộn một nửa state restore cũ với lần restore mới không?
15. Nếu source retention đã hết trước `safeNextOffset`, vì sao không thể tự tiếp tục từ offset hiện có?
16. At-least-once replay có thể bảo vệ điều gì và gây rủi ro gì với sink append?
17. Sink đã STORED report v1 nhưng ACK bị mất; khi retry cùng report v1 cần kết quả nào?
18. Cùng report v1 nhưng payload khác thì sao?
19. Tại sao `status=SUCCEEDED` không được phát chỉ sau khi checkpoint C12 hoàn tất?
20. Khi restore một event-time window, những metadata nào ngoài sum nên phục hồi?
21. Tại sao một join pending event đã ACK nhưng không có trong checkpoint là lỗi nghiêm trọng?
22. Checkpoint barrier khác completion barrier thế nào?
23. Khi hai owner cùng tồn tại trong rebalance, cần cơ chế gì để worker cũ không ghi đè?
24. Checkpoint quá thưa và quá thường xuyên có những đánh đổi nào?
25. Nêu năm điểm chèn crash cần test trước khi tuyên bố pipeline recovery đúng.
26. Những metric nào giúp phân biệt checkpoint requested, confirmed và usable?
27. Một job có checkpoint mới nhất là C105 nhưng source log trước vị trí cần replay không còn. Lúc này làm gì?
28. Chương trình Java trong bài đã mô phỏng được những tính chất nào và **chưa** chứng minh được bảo đảm nào?

### Gợi ý trả lời

1. `IN_PROGRESS` chỉ là yêu cầu/chụp state dở; `CONFIRMED` là mốc hoàn tất theo giao thức coordinator.
2. **Không**, vì thiếu ACK của P1, chưa có bằng chứng toàn checkpoint nhất quán.
3. **Không.** Có thể coordinator crash trước durable completion marker.
4. Artifact thiếu/hỏng, checksum sai, schema không tương thích hoặc nguồn không replay được từ mốc ấy.
5. Trạng thái confirmed; đủ manifest/artifacts; rules/serializer compatibility; source replay availability. Có thể cần epoch/fencing và sink compatibility.
6. P0 bắt đầu **offset 2**; P1 bắt đầu **offset 1**.
7. **Không**, vì trạng thái và vị trí thuộc hai thế hệ khác nhau; có thể double count/mất dữ liệu.
8. Offset chỉ có nghĩa trong phạm vi partition/stream; snapshot nguồn cố định tập dữ liệu cần replay.
9. Fetched là đã nhận; applied là working state; checkpointed là mốc bền vững; source ACK là tiến độ nguồn ghi nhận theo contract.
10. Vì prefix có **lỗ hổng offset 11** chưa an toàn; không thể bỏ qua trong source không có snapshot in-flight đặc biệt.
11. **8 = 6 accepted + 1 duplicate + 1 invalid**; BOOK=**230**, PEN=**115**, total=**345 VND**.
12. BOOK có thể sai thành **350 VND**, do E-100 cộng thêm 120.
13. **Reject**, chỉ cho ACK theo mốc đã xác nhận/safe protocol.
14. **Không**, cần bỏ partial restore không được xác nhận rồi khôi phục lại mốc nhất quán.
15. Có thể mất phần dữ liệu nằm giữa mốc cần replay và earliest readable; cần BLOCK, nguồn canonical/backfill hoặc checkpoint khác hợp lệ.
16. Cho phép xử lý lại input chưa an toàn, nhưng delta append có thể bị **tính hai lần** nếu thiếu idempotency.
17. `REPLAY_IGNORED` hoặc idempotent success; sink chỉ giữ một report đúng nội dung.
18. **CONFLICT**, không tự overwrite/nhân đôi.
19. Vì phải kiểm source coverage, business invariants, error policy, sink commit/readback và terminal status.
20. Window state, watermark, timers, pending late events, dedup, output version/dấu ON_TIME/FINAL và source positions.
21. ACK làm nguồn có thể không replay; pending join mất sẽ làm mất output hợp lệ.
22. Checkpoint barrier tạo **điểm recovery khi job còn chạy**; completion barrier bảo đảm đã hoàn tất phạm vi input/output bắt buộc.
23. Fencing token/epoch/lease cùng output version và idempotency phù hợp.
24. Quá thưa: replay lâu/RTO cao; quá thường: overhead I/O/CPU/barrier/storage tăng. Cần đo thực tế.
25. Ví dụ: sau fetch, sau mutate trước checkpoint, sau worker ACK trước coordinator marker, sau source ACK trước sink, sau sink commit trước ACK client.
26. `requested_checkpoint_id`, `confirmed_checkpoint_id`, `usable_checkpoint_id`, checkpoint age, pending ACK và failed total.
27. Không bịa recovery. Kiểm checkpoint khác confirmed/usable với safe replay, hoặc khôi phục từ nguồn canonical; nếu không có thì BLOCK.
28. Mô phỏng confirmed-vs-pending, replay per partition, dedup, source-ACK guard, sink idempotency và đối soát; **chưa chứng minh** durability, checkpoint transaction, concurrency safety hoặc exactly-once thật.

## Ghi nhớ

- **Khôi phục từ checkpoint đã xác nhận** không phải “chọn snapshot có ID cao nhất”. Chỉ dùng mốc **confirmed, usable, compatible và có khả năng replay**.
- **ACK của một worker khác xác nhận toàn checkpoint.** Cần completion marker và đầy đủ state handles theo giao thức coordinator.
- **State, dedup, pending, watermark/timers và vị trí nguồn phải cùng một mốc**. Khôi phục chắp vá các thế hệ có thể mất hoặc nhân đôi dữ liệu.
- **Replay bắt đầu từ safe next position của từng partition**, không dùng fetched offset mới nhất hay max offset toàn hệ.
- **Không ACK nguồn theo candidate chưa confirmed** khi điều đó có thể làm mất khả năng phát lại sự kiện chưa được snapshot.
- **Sink có commit boundary riêng**. ACK bị mất không chứng minh ghi thất bại; hãy dùng idempotency/versioning và readback.
- **Recovery có thể thất bại và lặp lại**, cần partial-restore isolation, fencing worker cũ, checkpoint retention, source log retention và backpressure có kiểm soát.
- **Đúng về mặt logic phải đi kèm đối soát**: source coverage, counters, kết quả theo key/window và sink commit, không chỉ một con số grand total.
- **Batch, micro-batch, streaming và phân tán** đều cần mốc đã xác nhận, nhưng có giao thức source, checkpoint, window và completion khác nhau.

Trong **DATA_PROCESSING**, khôi phục không đơn giản là khởi động lại pipeline Java Collections/Stream API. Mục tiêu là tiếp tục từ **một sự thật đã được xác nhận**, phát lại đúng các bước chưa bền vững, bảo toàn trạng thái chuẩn hóa, lọc, join, gom nhóm và tổng hợp, đồng thời đảm bảo downstream không nhận kết quả thiếu hoặc bị nhân đôi. Trước khi tuyên bố phục hồi thành công, hãy trả lời: **“Checkpoint nào thật sự đã hoàn tất và còn dùng được, nguồn phải phát lại từ đâu, state nào được khôi phục, và bằng chứng nào xác nhận sink đã nhận đúng kết quả?”**
