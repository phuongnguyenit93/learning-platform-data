# Vai trò của vị trí đọc, điểm kiểm tra (checkpoint) và trạng thái xử lý

> **Chương:** Bảo đảm kết quả  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Hiểu mối quan hệ giữa vị trí đọc ở nguồn dữ liệu, snapshot/checkpoint của trạng thái xử lý và việc công bố kết quả ở sink; thiết kế khôi phục để không mất, bỏ sót hoặc tính trùng tác động nghiệp vụ khi worker hay coordinator gặp lỗi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **vị trí đã đọc**, **đã bắt đầu xử lý**, **đã áp dụng vào state**, **đã checkpoint**, **đã xác nhận với nguồn**, **đã ghi sink** và **đã công bố hoàn tất**.
2. Định nghĩa rõ cursor/offset theo **nguồn và partition**; phân biệt `lastProcessedOffset` với **`nextOffset` (vị trí đọc tiếp)** và biết vì sao không thể so offset của hai partition khác nhau.
3. Giải thích checkpoint cần chụp những gì: **keyed/window state, dedup, pending, timer, phiên bản quy tắc, tiến độ nguồn và thông tin output/commit** theo bảo đảm hệ thống.
4. Phân tích các cửa sổ lỗi **trước/sau cập nhật state, trước/sau checkpoint, trước/sau sink commit và khi mất ACK**; xác định lúc nào có thể replay và cần idempotency.
5. Phân biệt **at-most-once**, **at-least-once**, **exactly-once state processing** và **end-to-end exactly-once effects**, không suy bảo đảm của toàn pipeline từ một thành phần riêng lẻ.
6. Viết ví dụ **Java 17 + Collections/Stream API** cho hai partition: lưu checkpoint chứa cả trạng thái và vị trí đọc, mô phỏng crash/restart, phát lại, đối soát, và ghi báo cáo vào sink idempotent.
7. Lập kế hoạch kiểm thử lỗi, đối soát nguồn/sink, giám sát độ mới checkpoint và xử lý backpressure trong **batch, streaming và hệ thống phân tán**.

## 1. Vấn đề: “Đã đọc đến đây” không có nghĩa “đã làm xong đến đây”

Giả sử worker đọc nguồn sự kiện theo một partition:

~~~text
offset 100: E-100, ADD 10
offset 101: E-101, ADD 20
offset 102: E-102, ADD 30
~~~

Worker đọc cả ba bản ghi, tính tổng vào RAM thành **60**, rồi crash trước khi lưu trạng thái xử lý ra một nơi khôi phục được.

Nếu hệ thống ghi rằng **offset 102 đã xử lý xong** và sau restart bắt đầu từ offset 103, cả ba khoản đóng góp có thể **biến mất khỏi kết quả**: cursor đã tiến nhưng state 60 không tồn tại.

Nếu hệ thống **không xác nhận tiến độ đọc** và cho phát lại từ offset 100, ba sự kiện sẽ xuất hiện một lần nữa. Đây là cơ hội để **tính lại đúng**, nhưng nếu sink đã cộng 60 trước crash thì việc cộng thêm 60 sẽ khiến báo cáo thành **120**.

Vì vậy, bài toán bảo đảm kết quả không nằm ở một biến offset đơn lẻ:

~~~mermaid
flowchart LR
    A["Nguồn có thể replay"] --> B["Vị trí đọc theo partition"]
    B --> C["Normalize / validate / dedup"]
    C --> D["Keyed state / window state"]
    D --> E["Checkpoint: state + cursor"]
    D --> F["Sink: snapshot / delta / transaction"]
    E --> G["Recovery / replay"]
    F --> H["Commit/readback + trạng thái công việc"]
    G --> B
~~~

**Nguyên tắc cốt lõi:** Tiến độ nguồn, trạng thái tính toán và tác động đầu ra phải liên hệ theo **một giao thức khôi phục nhất quán**. Không được gọi một offset là “đã xử lý an toàn” khi chưa xác định phần state/output tương ứng có thể phục hồi ở đâu.

### 1.1. Trong DATA_PROCESSING, checkpoint bảo vệ những gì?

Pipeline có thể trải qua:

~~~text
đọc → decode → chuẩn hóa → lọc → khử trùng lặp
    → biến đổi → join / group / aggregate → sink
~~~

Một sự kiện có thể:

- Đã qua decode nhưng **chưa validate**.
- Đã được validate nhưng **chưa dedup**.
- Đã thêm vào một **window accumulator** nhưng **chưa phát revision**.
- Đã được đưa vào **pending buffer** vì thiếu một version trước đó.
- Đã gửi tới sink nhưng **chưa biết sink commit thành công hay không**.

Vì vậy cần xác định **mốc hoàn thành nghiệp vụ** của từng stage. Một checkpoint hợp lệ với một phép `map` thuần hàm có thể chưa đủ cho pipeline có state, join hoặc transaction bên ngoài.

## 2. Phân biệt sáu mốc tiến độ

Một sự kiện đi qua các mốc sau, **không nhất thiết mốc nào cũng được ghi tại cùng hệ thống**:

| Mốc | Câu hỏi trả lời được | Chưa chứng minh điều gì? |
| --- | --- | --- |
| **Fetched/read** | Consumer đã nhìn thấy bản ghi chưa? | State/side effect đã tồn tại bền vững |
| **Dispatched/started** | Task đã nhận việc và bắt đầu chưa? | Task hoàn thành thành công |
| **Applied to working state** | Phép tính trong RAM/backend đang chạy đã được cập nhật chưa? | State đã checkpoint bền vững |
| **Checkpoint completed** | Một snapshot nhất quán của state + source progress đã lưu thành công chưa? | Sink bên ngoài đã commit tác động theo cùng mốc |
| **Source acknowledgment/commit** | Nguồn có thể coi phần tiến độ đó đã được consumer xử lý theo giao thức chưa? | Output của một sink khác đã được commit |
| **Sink committed/verified** | Sink đã nhận kết quả/version có thể xác minh chưa? | Tất cả input/partition đã đầy đủ nếu thiếu manifest |

**“Đọc xong”**, **“checkpoint xong”** và **“sink đã xác nhận”** là những mệnh đề khác nhau. Thậm chí trạng thái `SUCCEEDED` của job thường chỉ được công bố khi những điều kiện cần thiết của cả ba đã được kiểm tra theo hợp đồng.

### 2.1. Khi nào được gọi một record là completed?

Không có định nghĩa duy nhất áp dụng cho mọi engine. Hãy ghi rõ trong thiết kế:

> Một record hoàn tất trong phạm vi xử lý X khi phép biến đổi và tất cả side effects bắt buộc của X đã được thực hiện hoặc được bảo đảm có thể khôi phục theo giao thức, và việc xác nhận tiến độ nguồn không làm nó biến mất khỏi hệ thống sau crash.

Nếu kết quả phải được ghi vào database bên ngoài, **cập nhật một `HashMap` trong RAM chưa phải completed end-to-end**.

## 3. Vị trí đọc: offset, cursor, sequence và phạm vi so sánh

### 3.1. `lastProcessedOffset` và `nextOffset`

Trong một log mà offset tăng lần lượt 0, 1, 2, ...:

~~~text
đã xử lý an toàn: offset 0, 1, 2
lastProcessedOffset = 2
nextOffset          = 3
~~~

Bài này dùng hợp đồng:

\[
nextOffset=\text{vị trí đầu tiên chưa thuộc prefix an toàn}
\]

Nghĩa là checkpoint `nextOffset=3` đại diện cho **prefix [0,3)** đã được tính vào state của checkpoint, không phải “đã bỏ qua offset 3”.

Với hệ thống broker thực tế, API có thể gọi “committed offset”, “acknowledgment cursor” hoặc “resume token” theo ngữ nghĩa riêng. Không thay `nextOffset` tự định nghĩa của ví dụ cho mọi loại connector mà không đọc hợp đồng.

### 3.2. Vị trí theo từng partition

Một luồng có hai partition:

~~~text
P0: offset 0,1,2,3
P1: offset 0,1,2,3
~~~

Một checkpoint có thể chứa:

~~~json
{
  "nextOffsets": {
    "P0": 2,
    "P1": 1
  }
}
~~~

Có nghĩa **P0 [0,2)** và **P1 [0,1)** đã được phản ánh trong state đi cùng snapshot ấy.

**Không so trực tiếp `P0 offset 2` với `P1 offset 1` để xác định sự kiện nào diễn ra trước trên toàn hệ thống.** Offset có ý nghĩa **trong phạm vi log/partition mà nó thuộc về**.

### 3.3. Source offset không phải business sequence

| Trường | Phạm vi | Dùng đúng mục đích |
| --- | --- | --- |
| `brokerPartition+offset` | Một log partition | Tiến độ consume/replay |
| `sourceLogPosition`/LSN | Một nguồn commit log cụ thể | Theo dõi vị trí thay đổi nguồn |
| `resumeToken` | Contract của một connector/stream | Resume theo vị trí có thể phát lại |
| `eventId` | Namespace định danh event | Idempotency/dedup theo phạm vi |
| `entityVersion` | Một entity/key | Thứ tự cập nhật nghiệp vụ nếu nguồn cam kết |
| `eventTime` | Thời điểm nghiệp vụ | Window assignment, lateness |
| `checkpointId` | Một snapshot/epoch xử lý | Recovery và đối soát tiến độ |

Nếu `eventId=E-01` được đọc ở P0 offset 0 và sau đó **gửi lại ở P1 offset 1**, hai vị trí đọc khác nhau vẫn có thể tương ứng **một sự kiện logic**. Offset tăng đúng **không loại bỏ nhu cầu dedup**.

### 3.4. Prefix an toàn và xử lý song song trong một partition

Một worker có thể fetch offset 10, 11, 12 và cho xử lý song song:

~~~text
offset 10: hoàn thành
offset 11: đang xử lý
offset 12: hoàn thành
~~~

**Không được tự nhận checkpoint `nextOffset=13`** nếu việc khôi phục sẽ chỉ replay từ 13 trong khi output của offset 11 chưa được bảo toàn.

Một hệ thống có thể:

- Giữ cursor theo **prefix liên tiếp** và chỉ tiến tới 11.
- Chụp thêm state/in-flight metadata đủ để khôi phục các bản ghi đã vượt/đang xử lý.
- Dùng giao thức checkpoint của engine quản lý barriers, input/output và asynchronous tasks.

Không dùng `max(seenOffset)+1` làm tiến độ an toàn của mọi ứng dụng concurrent.

## 4. Checkpoint là gì và không phải là gì?

**Checkpoint** là ảnh chụp trạng thái có thể khôi phục ở **một mốc xử lý nhất quán**, theo bảo đảm của engine. Với pipeline có state, một checkpoint hữu ích thường lưu **nhiều thành phần liên kết**, chứ không chỉ một số offset.

Ví dụ cấu trúc logic:

~~~yaml
checkpointId: 42
jobId: sales-2026-11-01
inputSnapshot: orders-v5
rulesVersion: normalize-v3
nextOffsets:
  P0: 2
  P1: 1
state:
  amountBySku:
    BOOK: 40000
    PEN: 120000
  seenEventIds:
    - E-001
    - E-002
    - E-003
watermark: "2026-11-01T10:05:00Z"
outputVersion: 7
~~~

Đây là **mẫu minh họa**, không phải format checkpoint mặc định của một công cụ cụ thể.

### 4.1. Những thành phần có thể phải checkpoint cùng nhau

| Thành phần | Vì sao cần? | Lỗi khi phục hồi thiếu |
| --- | --- | --- |
| **Source positions** theo partition | Biết phát lại từ mốc nào | Mất hoặc lặp đoạn input |
| **Keyed aggregates/state** | Giữ kết quả đã tính | Khởi tạo từ 0 nhưng cursor đã tiến |
| **Dedup signatures/IDs** | Nhận replay và conflict | Một event được cộng lần hai |
| **Pending out-of-order state** | Giữ event đã nhận nhưng chờ version | ACK xong rồi crash làm mất event chờ |
| **Window accumulators** | Phát sửa đúng cho event-time windows | Late event mở lại window rỗng |
| **Watermark và timer state** | Khôi phục các mốc on-time/final/cleanup | Phát final trùng hoặc xóa quá sớm |
| **Join/reference state** | Phục hồi các bản ghi đang chờ join | Thiếu kết quả join sau restart |
| **Rules/schema/partition epoch** | Giữ cùng ngữ nghĩa xử lý | Trộn state của hai phiên bản quy tắc |
| **Output version/commit metadata** | Retry ghi sink an toàn | Append trùng hoặc ghi đè snapshot mới |

Không phải mọi ứng dụng đều cần giữ tất cả những trường này **bên trong một tệp checkpoint**. Nhưng phải có **đường khôi phục nhất quán** cho từng loại state còn cần thiết.

### 4.2. Checkpoint và savepoint

Trong một số hệ xử lý, **checkpoint** được tạo tự động để phục hồi lỗi, còn **savepoint** được tạo có chủ đích khi nâng cấp/di chuyển job. Hợp đồng, lifetime và portability có thể khác theo framework.

Đừng dùng thuật ngữ thay nhau chỉ vì cả hai đều là “snapshot state”. Bài này tập trung vào **điểm khôi phục nhất quán**, không giả định một API cụ thể của framework.

### 4.3. Checkpoint nhất quán theo trạng thái và vị trí

Nếu checkpoint lưu:

~~~text
nextOffset = 3
sum        = 10  (chỉ phản ánh offset 0)
~~~

thì replay từ offset 3 sẽ bỏ qua các đóng góp offset 1 và 2. Đây là **checkpoint không nhất quán**.

Nếu checkpoint lưu:

~~~text
nextOffset = 1
sum        = 60  (đã phản ánh offset 0,1,2)
~~~

thì replay từ 1 sẽ cộng lại offset 1,2 nếu không có dedup/idempotency; checkpoint cũng không biểu diễn một prefix đơn giản.

Một snapshot logic đúng phải liên kết:

\[
State(C)=
\operatorname{fold}(\text{input prefixes specified by }Positions(C))
\]

với quy tắc, dedup scope và các nhánh phân loại được định nghĩa. Nếu engine cho phép dữ liệu **in-flight** hoặc state phức tạp hơn prefix, checkpoint phải ghi đủ metadata để tái lập đúng những trường hợp đó.

## 5. Ba loại bảo đảm thường được nhắc đến

| Bảo đảm | Ý nghĩa trong phạm vi đã nêu | Rủi ro cần hiểu |
| --- | --- | --- |
| **At-most-once** | Một đơn vị công việc không được áp dụng quá một lần theo giao thức đó | Có thể **mất** sự kiện khi lỗi |
| **At-least-once** | Khi nguồn và điều kiện phục hồi đáp ứng contract, sự kiện hợp lệ sẽ được xử lý ít nhất một lần | Có thể **lặp** do replay/retry |
| **Exactly-once** | Tác động logic được quan sát một lần trong phạm vi được cam kết | Cần xác định phạm vi: state, output, transaction, sink |

### 5.1. At-most-once: xác nhận tiến độ quá sớm

~~~mermaid
sequenceDiagram
    participant Src as Source
    participant W as Worker
    Src->>W: offset 10
    W->>Src: ACK offset 10
    Note over W: Crash trước khi state/sink an toàn
    Note over Src: Không replay offset 10 theo contract
~~~

Nếu offset đã ack không còn được phát lại mà phép tính chưa commit, event có thể mất. Đổi lại, không phát lại có thể tránh một số duplicate attempt.

### 5.2. At-least-once: replay làm tăng khả năng hoàn thành

~~~mermaid
sequenceDiagram
    participant Src as Source
    participant W as Worker
    participant Out as Sink
    Src->>W: offset 10
    W->>Out: Ghi kết quả
    Out-->>W: Commit thành công
    Note over W: Crash trước ACK offset
    Src->>W: Replay offset 10
    W->>Out: Gửi lại kết quả
~~~

Nếu sink chỉ nhận `ADD amount=10` rồi cộng một lần mỗi request, replay có thể tính trùng. **At-least-once delivery không đồng nghĩa at-least-once correctness** khi sink không hỗ trợ idempotency/transaction.

### 5.3. Exactly-once phải luôn kèm phạm vi

Một hệ có thể bảo đảm **exactly-once state update khi checkpoint/replay** nhưng vẫn ghi ra một HTTP endpoint hoặc database theo **at-least-once**. Nếu endpoint không dedup, tác động bên ngoài có thể lặp.

Có thể đạt **effectively-once business effect** khi:

- Event có idempotency key đủ ổn định.
- Sink thực hiện upsert/unique constraint/transaction thích hợp.
- Retry cùng kết quả không tạo tác động mới.
- Conflict giữa cùng key/version nhưng payload khác bị từ chối.
- Nguồn, state và sink có giao thức khôi phục không làm bỏ dữ liệu.

**Không tuyên bố “exactly-once toàn hệ thống” chỉ vì dùng Kafka, checkpoint, `ConcurrentHashMap`, transaction trong một database hoặc `parallelStream()`.** Phải mô tả **nguồn nào, toán tử nào, sink nào và ranh giới commit nào**.

## 6. Cửa sổ lỗi: crash xảy ra ở đâu?

Xét một event `E-01` làm tăng doanh thu 100 VND:

| Điểm xảy ra lỗi | Trạng thái có thể còn | Cần làm gì khi phục hồi |
| --- | --- | --- |
| Trước khi đọc | Chưa có gì thay đổi | Đọc từ vị trí checkpoint |
| Đã đọc, chưa cập nhật state | Có event ở RAM/in-flight | Replay hoặc khôi phục pending |
| Đã cập nhật state trong RAM, chưa checkpoint | Working state mới có thể mất | Khôi phục checkpoint cũ và replay đúng prefix |
| Đã checkpoint state + cursor, chưa gửi sink | State phục hồi đã bao gồm event | Tiếp tục/retry publish theo version |
| Sink commit, ACK thất lạc | Sink có thể đã có tác động | Kiểm tra sink theo idempotency key/transaction |
| Source ACK sớm, checkpoint chưa bền vững | Có nguy cơ không replay được | Đây là cửa sổ **mất dữ liệu** phải tránh |
| Checkpoint mới, sink vẫn là phiên bản cũ | State và output tạm lệch | Giao thức publish phục hồi/reconcile |
| Sink đã có final nhưng job status chưa ghi | Output có thể đúng, status chưa cuối | Đọc lại sink rồi mới công bố `SUCCEEDED` |

### 6.1. “Checkpoint thành công” không tự nói sink đã thành công

Khi checkpoint hoàn tất, nó có thể chứng minh trạng thái và vị trí đọc **có thể khôi phục** ở một mốc. Nhưng:

- Sink có thể chưa nhận snapshot từ mốc đó.
- Sink có thể đang ghi dở nhiều file/transaction.
- ACK về coordinator có thể thất lạc.
- Downstream có thể nhìn thấy một output version cũ.

Do đó, trạng thái của công việc thường cần phân biệt:

~~~text
PROCESSING
CHECKPOINTED
PUBLISHING
COMMIT_UNKNOWN / RECOVERING
SUCCEEDED
FAILED
~~~

**Checkpoint là một phần của giao thức bảo đảm kết quả, không phải kết quả cuối.**

### 6.2. Hai câu hỏi trước khi ACK

1. Nếu ACK này làm nguồn **không phát lại** phần input tương ứng, có dữ liệu nào chưa được lưu bền vững hoặc chưa thể tái lập không?
2. Nếu ACK **không được ghi nhận** và nguồn phát lại, state và sink có thể xử lý replay mà không nhân đôi tác động không?

Một thiết kế chỉ trả lời câu 1 mà bỏ câu 2 dễ mắc lỗi double counting; chỉ trả lời câu 2 mà bỏ câu 1 có thể để mất dữ liệu.

## 7. Vị trí, state và sink cần liên kết bằng giao thức nào?

### 7.1. Giao thức checkpoint state + progress

Một mô hình:

~~~text
Process input prefix
  → update keyed/window/dedup state
  → checkpoint snapshot(state, nextOffsets, rulesVersion)
  → xác nhận checkpoint bền vững
  → ACK/commit source position theo contract
~~~

Đây là **mẫu khái niệm**, không phải thứ tự callback bắt buộc của mọi stream engine. Với các framework có checkpoint barrier, tiến độ input và state thường được phối hợp qua một cơ chế riêng.

**Không lưu offset mới vào một nơi và state cũ vào nơi khác một cách không giao dịch** rồi coi đó là cùng checkpoint.

### 7.2. Sink transaction/commit protocol

Một kiến trúc có transaction sink:

~~~text
1. Ghi kết quả tạm theo checkpoint/epoch
2. Chờ barrier và snapshot state nhất quán
3. Commit hoặc hủy kết quả tạm theo giao thức
4. Chỉ công bố version đã commit
5. Khi retry, nhận diện epoch/version cũ
~~~

Những hệ không hỗ trợ distributed transaction có thể dùng **idempotent upsert** kết hợp readback và nguồn replay, hoặc **outbox pattern** với một nguồn sự thật giao dịch. Lựa chọn phụ thuộc mức bảo đảm nghiệp vụ và loại sink.

### 7.3. Không dùng append cho snapshot báo cáo

Giả sử snapshot cuối cùng là:

~~~text
jobId=sales-01
reportVersion=2
amountBySku={PEN:100,BOOK:200}
~~~

Nếu retry cùng snapshot, sink theo khóa `(jobId,reportVersion)` nên:

- Trả thành công/idempotent nếu nội dung **giống hệt**.
- Báo `CONFLICT` nếu cùng khóa version nhưng nội dung khác.
- Không cộng 300 thêm vào tổng chỉ vì client gửi lại.

Ngược lại, **delta append** cần idempotency key theo từng delta và cơ chế đảm bảo mỗi delta được áp dụng đúng một lần. Snapshot và delta **không thể dùng chung quy tắc commit** nếu downstream không biết loại bản ghi.

## 8. Checkpoint, state và output cần đồng nhất cả version

Một checkpoint không thể được khôi phục tùy ý với phiên bản rule mới mà không có kế hoạch migration:

~~~text
Checkpoint C17:
    rulesVersion = normalize-v1
    dedupKey = eventId
    amountBySku[PEN] = 100
    nextOffsets[P0] = 50

Phiên bản job mới:
    rulesVersion = normalize-v2
    dedupKey = (source,eventId)
~~~

Nếu thuật toán dedup key hoặc cách phân loại valid/invalid thay đổi, **state cũ có thể không còn diễn giải đúng** trong luật mới. Tiếp tục cộng vào state đó mà không tính lại có thể làm kết quả khó kiểm chứng.

### 8.1. Những metadata thường cần đối chiếu

- `jobId`/`runId` và input snapshot.
- `schemaVersion`, `rulesVersion`, `serializationVersion`.
- Partition/ownership epoch.
- Dedup key namespace và retention.
- `checkpointId`, per-source/partition positions.
- Window definition, timezone, watermark/allowed lateness.
- Sink output version, commit marker hoặc transaction ID.

Khi migration:

1. Xác nhận schema state cũ → mới tương thích.
2. Nếu đổi partitioning, chuyển cả keyed state, dedup history và pending.
3. Dùng epoch/lease/fencing tránh owner cũ ghi sau owner mới.
4. So kết quả với nguồn chuẩn ở một mốc có thể tái lập.
5. Chỉ công bố phiên bản mới sau khi đủ điều kiện chấp nhận.

### 8.2. Các loại cursor không phải luôn liên tiếp

Một consumer có thể đọc offset 100 rồi 105 do compaction, filtering hoặc đặc tính nguồn. Không được mặc định có bản ghi ở tất cả offset trung gian.

Ví dụ Java ở phần sau sử dụng offsets **0,1,2,3 liên tiếp** trên một log mô phỏng bất biến. Đây là **giả định đơn giản hóa cho bài học**, không phải đặc tính bắt buộc của mọi source.

## 9. Ví dụ thực hành: hai partition, checkpoint và crash

Ta thiết kế batch giả lập cho báo cáo doanh thu **VND nguyên**. Nguồn đã là các record Java sau decode, mỗi record có:

~~~text
SourceRecord(
    offset,                         // vị trí trong một partition
    Payload(eventId, sku, amount)   // nội dung nghiệp vụ
)
~~~

Mỗi `eventId` hợp lệ được cộng **một lần trên toàn job**, kể cả khi được giao từ hai partition. `amount>0` và `sku∈{A,B}`; ví dụ đơn giản hóa bỏ qua những khâu định giá/tiền tệ khác. Record invalid vẫn làm tiến độ đọc tiến khi đã được **phân loại và tính đếm** theo hợp đồng.

### 9.1. Nguồn dữ liệu đóng băng

| Partition | Offset | Event ID | SKU | Amount (VND) | Kết quả logic |
| --- | ---: | --- | --- | ---: | --- |
| P0 | 0 | E-01 | A | 100 | ACCEPTED |
| P0 | 1 | E-02 | B | 40 | ACCEPTED |
| P0 | 2 | E-03 | A | 30 | ACCEPTED |
| P0 | 3 | E-04 | B | 60 | ACCEPTED |
| P1 | 0 | E-05 | A | 20 | ACCEPTED |
| P1 | 1 | E-01 | A | 100 | DUPLICATE **xuyên partition** |
| P1 | 2 | E-06 | A | −7 | INVALID |
| P1 | 3 | E-07 | B | 10 | ACCEPTED |

Đáp án cuối nếu xử lý đúng:

\[
8_{\mathrm{read}}=
6_{\mathrm{accepted}}+
1_{\mathrm{duplicate}}+
1_{\mathrm{invalid}}
\]

\[
amount_A=100+30+20=150
\]

\[
amount_B=40+60+10=110
\]

\[
grandTotal=260\ \text{VND}
\]

Điều quan trọng: `P1 offset 1` chứa E-01 là **một delivery khác của cùng sự kiện logic** đã có ở `P0 offset 0`. Vì thế state khử trùng lặp của ví dụ cần **phạm vi toàn job**, không phải mỗi partition một `HashSet` riêng.

### 9.2. Checkpoint C1

Theo lịch minh họa:

~~~text
P0 offset 0: E-01 A+100
P1 offset 0: E-05 A+20
P0 offset 1: E-02 B+40
CHECKPOINT C1
~~~

Snapshot đúng:

~~~json
{
  "checkpointId": 1,
  "nextOffsets": {"P0": 2, "P1": 1},
  "totals": {"A": 120, "B": 40},
  "seenEventIds": ["E-01", "E-05", "E-02"],
  "received": 3,
  "accepted": 3,
  "duplicate": 0,
  "invalid": 0
}
~~~

**C1 không phải kết quả cuối**: mới phản ánh **3/8 deliveries** và hai partition còn dữ liệu.

### 9.3. Crash trước checkpoint tiếp theo

Sau C1, worker xử lý thêm:

~~~text
P0 offset 2: E-03 A+30
P1 offset 1: E-01 replay → DUPLICATE
P1 offset 2: E-06 amount -7 → INVALID
CRASH (không kịp checkpoint C2)
~~~

Trạng thái RAM ngay trước crash có thể là:

~~~text
nextOffsets={P0=3,P1=3}
totals={A=150,B=40}
received=6,accepted=4,duplicate=1,invalid=1
~~~

Nếu chỉ khôi phục từ checkpoint **C1**, kết quả đúng là **quay về**:

~~~text
nextOffsets={P0=2,P1=1}
totals={A=120,B=40}
received=3,accepted=3,duplicate=0,invalid=0
~~~

Ba sự kiện đã chạy sau C1 được **phát lại theo vị trí trong log**. Không tự cộng `totals` của trạng thái trước crash vào `totals` của C1; RAM cũ không còn là nguồn sự thật của recovery.

### 9.4. Tiếp tục từ C1 rồi checkpoint C2

Sau restart, chương trình đọc lại đúng **suffix của mỗi partition**:

~~~text
P0: offset 2,3
P1: offset 1,2,3
~~~

Kết quả sau khi xử lý:

~~~text
nextOffsets={P0=4,P1=4}
totals={A=150,B=110}
received=8,accepted=6,duplicate=1,invalid=1
~~~

Sau đó lưu checkpoint C2 với state và positions. Chỉ sau khi đối soát đủ manifest, chương trình gửi **báo cáo snapshot theo runId/version** tới sink idempotent.

### 9.5. Mất ACK sink vẫn không được cộng hai lần

Giả sử sink đã ghi báo cáo `grandTotal=260`, nhưng ACK về coordinator bị thất lạc. Coordinator gửi lại **đúng report version**:

~~~text
publish runId=sales-2026-11-01/v1 → STORED
ACK bị thất lạc
publish runId=sales-2026-11-01/v1 → SAME_REPORT_REPLAY_IGNORED
readback → total=260, version=v1
mark job SUCCEEDED
~~~

Đây là **mô phỏng idempotency bằng RAM**. Production cần sink bền vững và giao thức commit/transaction/unique key thực sự; không thể suy độ bền từ `HashMap` minh họa.

## 10. Java 17: checkpoint, phục hồi và ghi kết quả idempotent

Chương trình sau minh họa **tính nhất quán của ba thành phần**:

1. **Vị trí đọc tiếp** cho P0, P1, lưu dạng `Map<String,Long>`.
2. **State xử lý** gồm tổng theo SKU, tập payload của ID đã thấy, và số dòng được phân loại.
3. **Bản kết quả cuối** ghi theo `(jobId,reportVersion)` với chính sách retry idempotent.

Các mục đích kỹ thuật:

- `nextOffsets[partition]` biểu diễn **vị trí chưa thuộc prefix được checkpoint**.
- `State.consume()` từ chối offset sai thứ tự để tránh đọc nhảy qua lỗ hổng.
- `Checkpoint` dùng `Map.copyOf` nên ảnh chụp không chia sẻ mutable map với `State`.
- `State.restore(...)` dựng map mới, đảm bảo xử lý sau crash không làm thay đổi bản checkpoint cũ.
- `seenEventIds` có phạm vi **toàn job** để loại replay E-01 xuất hiện trên hai partition.
- `Math.addExact` kiểm tra tràn số, không cho tổng kết quả âm thầm wraparound.
- `Report` chứa provenance của nguồn và state đối soát.
- `InMemorySink` không cộng snapshot lặp, báo conflict nếu cùng khóa version có nội dung khác.

**Giới hạn:** Cả checkpoint store và sink trong ví dụ đều ở RAM và không có transaction giữa chúng; biến `crash` chỉ mô phỏng bằng cách **bỏ working state** rồi khôi phục bản checkpoint. Không được dùng ví dụ này để tuyên bố độ bền hay exactly-once thật dưới mất điện hoặc lỗi mạng.

### 10.1. Mã nguồn hoàn chỉnh

Lưu thành **`CheckpointAndPositionDemo.java`**, dùng Java 17 trở lên:

~~~java
import java.util.*;
import java.util.stream.Collectors;

public class CheckpointAndPositionDemo {
    record Payload(String eventId, String sku, long amount) {}

    record SourceRecord(long offset, Payload payload) {}

    record Checkpoint(
        int generation,
        String jobId,
        String inputSnapshot,
        String rulesVersion,
        Map<String, Long> nextOffsets,
        Map<String, Long> totals,
        Map<String, Payload> seenEventIds,
        long received,
        long accepted,
        long duplicate,
        long invalid
    ) {
        Checkpoint {
            nextOffsets = Map.copyOf(nextOffsets);
            totals = Map.copyOf(totals);
            seenEventIds = Map.copyOf(seenEventIds);
        }
    }

    static final class State {
        final Map<String, Long> nextOffsets = new TreeMap<>();
        final Map<String, Long> totals = new TreeMap<>();
        final Map<String, Payload> seen = new HashMap<>();

        long received;
        long accepted;
        long duplicate;
        long invalid;

        State(Collection<String> partitionIds) {
            for (String partition : partitionIds) {
                nextOffsets.put(partition, 0L);
            }
        }

        static State restore(Checkpoint checkpoint) {
            State state = new State(
                checkpoint.nextOffsets().keySet());
            state.nextOffsets.clear();
            state.nextOffsets.putAll(checkpoint.nextOffsets());
            state.totals.putAll(checkpoint.totals());
            state.seen.putAll(checkpoint.seenEventIds());
            state.received = checkpoint.received();
            state.accepted = checkpoint.accepted();
            state.duplicate = checkpoint.duplicate();
            state.invalid = checkpoint.invalid();
            return state;
        }

        Checkpoint snapshot(
            int generation, String jobId,
            String inputSnapshot, String rulesVersion
        ) {
            return new Checkpoint(
                generation, jobId, inputSnapshot,
                rulesVersion, nextOffsets, totals, seen,
                received, accepted, duplicate, invalid);
        }

        void consume(String partition, SourceRecord record) {
            Long next = nextOffsets.get(partition);
            if (next == null || record == null
                || record.offset() != next.longValue()) {
                throw new IllegalStateException(
                    "SOURCE_POSITION_MISMATCH");
            }
            long advanced = Math.addExact(next, 1L);
            long nextReceived = Math.addExact(received, 1L);
            Payload payload = record.payload();

            if (payload == null
                || payload.eventId() == null
                || payload.eventId().isBlank()
                || payload.sku() == null
                || !Set.of("A", "B").contains(payload.sku())
                || payload.amount() <= 0L) {
                // Minh hoa quy tac: dem invalid roi tien cursor.
                // Production phai co quality/quarantine policy.
                long nextInvalid = Math.addExact(invalid, 1L);
                invalid = nextInvalid;
                received = nextReceived;
                nextOffsets.put(partition, advanced);
                return;
            }

            Payload prior = seen.get(payload.eventId());
            if (prior != null) {
                if (!prior.equals(payload)) {
                    // Phat hien cung ID nhung payload khac.
                    // KHONG tien cursor/khong publish state.
                    throw new IllegalStateException(
                        "DUPLICATE_PAYLOAD_CONFLICT");
                }
                long nextDuplicate = Math.addExact(
                    duplicate, 1L);
                duplicate = nextDuplicate;
                received = nextReceived;
                nextOffsets.put(partition, advanced);
                return;
            }

            long nextAmount = Math.addExact(
                totals.getOrDefault(payload.sku(), 0L),
                payload.amount());
            long nextAccepted = Math.addExact(accepted, 1L);

            // Moi phep tinh co the loi da duoc kiem tra
            // truoc khi mutate local state.
            totals.put(payload.sku(), nextAmount);
            seen.put(payload.eventId(), payload);
            accepted = nextAccepted;
            received = nextReceived;
            nextOffsets.put(partition, advanced);
        }

        long grandTotal() {
            return totals.values().stream()
                .mapToLong(Long::longValue)
                .reduce(0L, Math::addExact);
        }
    }

    static final class InMemoryCheckpointStore {
        private Checkpoint latest;

        void save(Checkpoint checkpoint) {
            if (latest != null
                && checkpoint.generation()
                    <= latest.generation()) {
                throw new IllegalStateException(
                    "STALE_CHECKPOINT_GENERATION");
            }
            latest = checkpoint;
        }

        Checkpoint readLatest() {
            if (latest == null) {
                throw new IllegalStateException(
                    "NO_CHECKPOINT_AVAILABLE");
            }
            return latest;
        }
    }

    record Report(
        String jobId,
        int reportVersion,
        String inputSnapshot,
        String rulesVersion,
        Map<String, Long> nextOffsets,
        Map<String, Long> totals,
        long received,
        long accepted,
        long duplicate,
        long invalid,
        long grandTotal
    ) {
        Report {
            nextOffsets = Map.copyOf(nextOffsets);
            totals = Map.copyOf(totals);
        }
    }

    enum PublishResult {
        STORED,
        SAME_REPORT_REPLAY_IGNORED
    }

    static final class InMemorySink {
        private final Map<String, Report> reports =
            new HashMap<>();

        static String key(Report report) {
            return report.jobId() + "/v"
                + report.reportVersion();
        }

        PublishResult publish(Report report) {
            String idempotencyKey = key(report);
            Report prior = reports.putIfAbsent(
                idempotencyKey, report);
            if (prior == null) {
                return PublishResult.STORED;
            }
            if (!prior.equals(report)) {
                throw new IllegalStateException(
                    "REPORT_VERSION_CONFLICT");
            }
            return PublishResult.SAME_REPORT_REPLAY_IGNORED;
        }

        Report read(String idempotencyKey) {
            return reports.get(idempotencyKey);
        }

        int count() {
            return reports.size();
        }
    }

    static SourceRecord row(
        long offset, String eventId,
        String sku, long amount
    ) {
        return new SourceRecord(
            offset, new Payload(eventId, sku, amount));
    }

    static void consumeAt(
        State state,
        Map<String, List<SourceRecord>> source,
        String partition, int index
    ) {
        state.consume(partition, source.get(partition).get(index));
    }

    static String sorted(Map<String, Long> map) {
        return new TreeMap<>(map).toString();
    }

    static void assertEqualState(
        State state, Map<String, Long> expectedPositions,
        Map<String, Long> expectedTotals,
        long received, long accepted,
        long duplicate, long invalid
    ) {
        if (!state.nextOffsets.equals(expectedPositions)
            || !state.totals.equals(expectedTotals)
            || state.received != received
            || state.accepted != accepted
            || state.duplicate != duplicate
            || state.invalid != invalid
            || state.received
                != state.accepted + state.duplicate
                    + state.invalid) {
            throw new IllegalStateException(
                "STATE_RECONCILIATION_FAILED");
        }
    }

    public static void main(String[] args) {
        String jobId = "sales-2026-11-01";
        String snapshotId = "snapshot-sales-v1";
        String rulesVersion = "normalize-v1";

        Map<String, List<SourceRecord>> source = Map.of(
            "P0", List.of(
                row(0, "E-01", "A", 100),
                row(1, "E-02", "B", 40),
                row(2, "E-03", "A", 30),
                row(3, "E-04", "B", 60)
            ),
            "P1", List.of(
                row(0, "E-05", "A", 20),
                row(1, "E-01", "A", 100),
                row(2, "E-06", "A", -7),
                row(3, "E-07", "B", 10)
            )
        );

        InMemoryCheckpointStore checkpoints =
            new InMemoryCheckpointStore();
        State state = new State(source.keySet());

        // Xu ly 3 event va luu C1:
        consumeAt(state, source, "P0", 0);
        consumeAt(state, source, "P1", 0);
        consumeAt(state, source, "P0", 1);

        Checkpoint c1 = state.snapshot(
            1, jobId, snapshotId, rulesVersion);
        checkpoints.save(c1);
        assertEqualState(
            state, Map.of("P0", 2L, "P1", 1L),
            Map.of("A", 120L, "B", 40L),
            3L, 3L, 0L, 0L);
        System.out.println(
            "checkpoint1 positions="
                + sorted(c1.nextOffsets())
                + " totals=" + sorted(c1.totals()));

        // Sau C1, dang lam thi crash truoc C2.
        consumeAt(state, source, "P0", 2);
        consumeAt(state, source, "P1", 1);
        consumeAt(state, source, "P1", 2);
        System.out.println(
            "beforeCrash positions="
                + sorted(state.nextOffsets)
                + " totals=" + sorted(state.totals));

        // Mat working state; chi khoi phuc tu C1 da luu.
        Checkpoint durableReference =
            checkpoints.readLatest();
        if (durableReference.generation() != 1
            || !durableReference.jobId().equals(jobId)
            || !durableReference.inputSnapshot()
                .equals(snapshotId)
            || !durableReference.rulesVersion()
                .equals(rulesVersion)) {
            throw new IllegalStateException(
                "CHECKPOINT_METADATA_MISMATCH");
        }

        state = State.restore(durableReference);
        assertEqualState(
            state, Map.of("P0", 2L, "P1", 1L),
            Map.of("A", 120L, "B", 40L),
            3L, 3L, 0L, 0L);
        System.out.println(
            "restored positions="
                + sorted(state.nextOffsets)
                + " totals=" + sorted(state.totals));

        // Phat lai dung prefix con thieu cua TUNG partition.
        for (String partition : List.of("P0", "P1")) {
            List<SourceRecord> log = source.get(partition);
            long next = state.nextOffsets.get(partition);
            while (next < log.size()) {
                state.consume(
                    partition, log.get(Math.toIntExact(next)));
                next++;
            }
        }

        assertEqualState(
            state, Map.of("P0", 4L, "P1", 4L),
            Map.of("A", 150L, "B", 110L),
            8L, 6L, 1L, 1L);

        // Mot record cung eventId nhung payload khac:
        // phai fail-closed, khong tien cursor cua source.
        State conflictProbe = State.restore(c1);
        boolean conflictRejected = false;
        try {
            conflictProbe.consume(
                "P0", row(2, "E-01", "A", 999));
        } catch (IllegalStateException ex) {
            conflictRejected =
                "DUPLICATE_PAYLOAD_CONFLICT"
                    .equals(ex.getMessage());
        }
        if (!conflictRejected) {
            throw new IllegalStateException(
                "CONFLICT_NOT_REJECTED");
        }
        assertEqualState(
            conflictProbe,
            Map.of("P0", 2L, "P1", 1L),
            Map.of("A", 120L, "B", 40L),
            3L, 3L, 0L, 0L);

        // C2: gan state VÀ vi tri doc trong cung snapshot.
        Checkpoint c2 = state.snapshot(
            2, jobId, snapshotId, rulesVersion);
        checkpoints.save(c2);
        if (checkpoints.readLatest() != c2) {
            throw new IllegalStateException(
                "CHECKPOINT_READBACK_FAILED");
        }

        // Kiem tra MANIFEST coverage va business result.
        long expectedDeliveries = source.values().stream()
            .mapToLong(List::size)
            .sum();
        long grandTotal = state.grandTotal();
        if (state.received != expectedDeliveries
            || state.seen.size() != 6
            || grandTotal != 260L) {
            throw new IllegalStateException(
                "FINAL_COVERAGE_FAILED");
        }

        Report report = new Report(
            jobId, 1, snapshotId, rulesVersion,
            c2.nextOffsets(), c2.totals(),
            c2.received(), c2.accepted(),
            c2.duplicate(), c2.invalid(), grandTotal);

        InMemorySink sink = new InMemorySink();
        PublishResult first = sink.publish(report);

        // Gia lap ACK cua lan ghi thu nhat bi that lac.
        PublishResult replay = sink.publish(report);
        Report readback = sink.read(InMemorySink.key(report));

        // Cung key phien ban, khac noi dung: khong ghi de.
        boolean reportConflictRejected = false;
        try {
            Report inconsistent = new Report(
                jobId, 1, snapshotId, rulesVersion,
                c2.nextOffsets(),
                Map.of("A", 151L, "B", 110L),
                c2.received(), c2.accepted(),
                c2.duplicate(), c2.invalid(), 261L);
            sink.publish(inconsistent);
        } catch (IllegalStateException ex) {
            reportConflictRejected =
                "REPORT_VERSION_CONFLICT"
                    .equals(ex.getMessage());
        }

        if (first != PublishResult.STORED
            || replay
                != PublishResult.SAME_REPORT_REPLAY_IGNORED
            || !reportConflictRejected
            || !report.equals(readback)
            || sink.count() != 1) {
            throw new IllegalStateException(
                "SINK_IDEMPOTENCY_FAILED");
        }

        System.out.println(
            "checkpoint2 positions="
                + sorted(c2.nextOffsets())
                + " totals=" + sorted(c2.totals()));
        System.out.printf(Locale.ROOT,
            "received=%d accepted=%d duplicate=%d"
                + " invalid=%d grandTotal=%d%n",
            state.received, state.accepted,
            state.duplicate, state.invalid, grandTotal);
        System.out.println("conflictRejected=true");
        System.out.println("publishFirst=" + first);
        System.out.println("publishReplay=" + replay);
        System.out.println("reportConflictRejected=true");
        System.out.println("sinkReadback=PASS");
        System.out.println("status=SUCCEEDED");
    }
}
~~~

Biên dịch và chạy trong thư mục có JDK 17 hoặc cao hơn:

~~~bash
javac CheckpointAndPositionDemo.java
java CheckpointAndPositionDemo
~~~

Đầu ra kỳ vọng:

~~~text
checkpoint1 positions={P0=2, P1=1} totals={A=120, B=40}
beforeCrash positions={P0=3, P1=3} totals={A=150, B=40}
restored positions={P0=2, P1=1} totals={A=120, B=40}
checkpoint2 positions={P0=4, P1=4} totals={A=150, B=110}
received=8 accepted=6 duplicate=1 invalid=1 grandTotal=260
conflictRejected=true
publishFirst=STORED
publishReplay=SAME_REPORT_REPLAY_IGNORED
reportConflictRejected=true
sinkReadback=PASS
status=SUCCEEDED
~~~

### 10.2. Kiểm chứng mốc C1/C2

| Mốc | `nextOffsets` | State A/B | Counters | Ý nghĩa |
| --- | --- | --- | --- | --- |
| C1 | P0=2, P1=1 | A=120, B=40 | received=3, accepted=3 | Snapshot an toàn đầu tiên |
| Trước crash | P0=3, P1=3 | A=150, B=40 | received=6, accepted=4, duplicate=1, invalid=1 | Working state **chưa checkpoint** |
| Sau restore C1 | P0=2, P1=1 | A=120, B=40 | received=3, accepted=3 | Bỏ thay đổi RAM sau checkpoint |
| C2 | P0=4, P1=4 | A=150, B=110 | received=8, accepted=6, duplicate=1, invalid=1 | Đủ source manifest và đối soát |
| Sink sau retry | Report v1 ở 1 khóa | Tổng 260 | Cùng nội dung hai lần publish | Idempotency trong mô hình |

**Không so tổng của working state trước crash với tổng của C1 rồi coi chênh lệch là một delta phải cộng khi phục hồi.** Recovery cần phát lại đúng phần nguồn chưa nằm trong checkpoint.

### 10.3. Vì sao `seen` phải đi cùng checkpoint?

E-01 đã được áp dụng khi đọc P0 offset 0. Sau C1, P1 offset 1 gửi lại E-01. Nếu khôi phục `nextOffsets` và `totals` nhưng **bỏ `seenEventIds`**, replay đó có thể bị cộng thêm 100:

~~~text
A đúng = 150
A sai nếu mất dedup state = 250
~~~

Có offset chính xác nhưng thiếu dedup state vẫn làm sai nghiệp vụ.

Trong production, việc giữ `seenEventIds` của toàn job có thể tốn bộ nhớ. Có thể dùng **idempotency store bền vững, partition theo dedup key hoặc retention horizon đủ theo hợp đồng**, nhưng không tự đổi sang `Set` cục bộ từng partition khi E-01 có thể đến từ nhiều partition.

### 10.4. Vì sao `Report` chứa vị trí đọc và rules version?

Báo cáo cuối không chỉ chứa số tiền; nó cần **provenance**:

~~~text
inputSnapshot = snapshot-sales-v1
rulesVersion  = normalize-v1
nextOffsets   = {P0:4,P1:4}
~~~

Khi đối soát với nguồn, ta biết đúng dữ liệu và phiên bản quy tắc đã tạo ra kết quả. Nếu một report cùng job/version nhưng `nextOffsets` hoặc payload thay đổi, `InMemorySink` xem là **conflict**, không âm thầm ghi đè.

### 10.5. Giới hạn quan trọng của mã minh họa

1. `InMemoryCheckpointStore` là một field `latest`; restart tiến trình thật sẽ làm mất dữ liệu. Production cần **durable backend** với atomic snapshot/commit.
2. `InMemorySink` không có transaction, disk, replication hoặc quyền truy cập; chỉ cho thấy **logic idempotency**.
3. `Checkpoint` chụp các map ở một điểm của **luồng tuần tự**. Với nhiều worker ghi state, cần barrier/consistent snapshot và đồng bộ đúng, không gọi `Map.copyOf` giữa lúc các thread đang sửa rồi mặc định có checkpoint nhất quán.
4. Offset liên tiếp và source bất biến là **giả định** của mock source. Broker có thể có holes, transaction records hoặc format vị trí khác.
5. `seen` lưu toàn bộ lịch sử ID; luồng vô hạn phải chọn horizon, store và cơ chế replay phù hợp.
6. INVALID được **đếm** rồi tiến cursor; nếu yêu cầu quarantine bền vững thì phải ghi quarantine theo transaction/idempotency trước khi coi nhánh invalid hoàn tất.
7. Code phát hiện **same-ID conflict** bằng exception nhưng không tự sửa sai nguồn; vận hành cần điều tra hoặc quarantine hợp đồng.
8. Mã không xử lý concurrent updates, source rebalances, watermark, session merging hoặc distributed sink commit.
9. `status=SUCCEEDED` được in sau kiểm tra báo cáo ở RAM; trong production cần **lưu trạng thái job bền vững** và có thể phục hồi việc commit status.
10. Không suy rằng **hai partition có thể chạy song song độc lập** nếu dedup toàn cục phụ thuộc dữ liệu hai nơi; cần keyed routing, shared transactional dedup hoặc fan-in có kiểm soát.

Chương trình chỉ minh họa **mối quan hệ giữa vị trí đọc, checkpoint và xử lý**, không phải phiên bản sản xuất của một engine.

## 11. Khi xử lý song song, chụp checkpoint nhất quán ra sao?

Trong batch một JVM, ta có thể chờ các task dừng ở **barrier**, thu result có kiểm soát rồi chụp snapshot. Trong streaming phân tán, nhiều operator có thể vẫn đang nhận message khi checkpoint bắt đầu.

### 11.1. Vấn đề “state mới, input cursor cũ” và ngược lại

~~~mermaid
sequenceDiagram
    participant Src as Partition P0
    participant A as Operator A
    participant B as Operator B
    participant Cp as Checkpoint coordinator
    Src->>A: offset 10
    A->>B: transformed(10)
    Cp->>A: Checkpoint barrier C5
    A-->>Cp: State A + source position
    Note over B: Có thể còn input in-flight từ A
    Cp->>B: Checkpoint barrier C5
    B-->>Cp: State B / pending theo protocol
    Note over Cp: Chỉ hoàn tất C5 khi toàn bộ thành phần bắt buộc đạt
~~~

Nếu checkpoint lưu state của upstream đã tính offset 10, nhưng downstream chưa lưu được output/in-flight tương ứng, hệ thống cần bảo đảm:

- Barrier được **căn chỉnh (aligned)** để tạo cut nhất quán theo giao thức, hoặc
- Các message in-flight được **ghi vào checkpoint** khi chọn cơ chế unaligned, hoặc
- Có một giao thức snapshot khác chứng minh được khôi phục không mất/tính trùng dữ liệu.

**Không thể khẳng định chỉ cần phát một tín hiệu `CHECKPOINT_NOW` tới mọi worker là đủ**. Timing và các bản ghi đang bay trên mạng ảnh hưởng tính nhất quán.

### 11.2. Checkpoint barrier khác job completion barrier

| Tiêu chí | Checkpoint barrier | Completion barrier |
| --- | --- | --- |
| Mục tiêu | Lưu một điểm khôi phục nhất quán khi job đang chạy | Biết đã hoàn thành phạm vi nguồn/việc bắt buộc |
| Thường xuất hiện | Định kỳ trong streaming hoặc theo stage/epoch | Cuối batch, cuối micro-batch, cuối window theo hợp đồng |
| Yêu cầu | State, progress, in-flight và sink protocol đúng | Coverage, quality, merge, output commit |
| Có khiến job dừng? | Không nhất thiết | Có thể đưa job hữu hạn sang terminal |
| Rủi ro khi hiểu sai | Mất/đếm trùng khi recovery | Công bố partial thành final |

Một stream vô hạn có thể hoàn thành **hàng nghìn checkpoint** mà bản thân stream vẫn **không có trạng thái `SUCCEEDED` toàn bộ nguồn**.

### 11.3. Async I/O và in-flight work

Worker có thể gửi truy vấn DB bất đồng bộ cho offset 10, 11 rồi checkpoint khi cả hai Future còn chạy.

Nếu checkpoint chỉ lưu `lastFetchedOffset=12` mà không bảo toàn các thao tác đang chờ, crash có thể làm mất kết quả của offset 10/11. Giải pháp có thể:

- Chờ toàn bộ in-flight công việc cần thiết hoàn tất ở barrier.
- Chụp thông tin in-flight để replay an toàn.
- Tách nguồn acknowledgement khỏi việc fetch, chỉ commit safe prefix.
- Dùng sink idempotency khi thao tác DB có thể đã commit trước crash.

Tăng concurrency mà không điều chỉnh checkpoint semantics là một nguồn lỗi **khó tái hiện**: chỉ xuất hiện khi crash rơi đúng khe hở.

## 12. Ảnh hưởng của state theo khóa, window và dedup

### 12.1. Keyed state phải cùng ownership và source progress

Một record `orderId=O-01, version=7` được áp dụng vào state `O-01`. Khi hệ thống scale từ 4 lên 8 worker, khóa có thể chuyển chủ sở hữu.

Cần khôi phục **đồng thời**:

- Giá trị và version đã áp dụng của `O-01`.
- Dedup history/ID cần thiết.
- Những event phiên bản cao hơn đang `PENDING` vì gap.
- Source cursor/offset và epoch phù hợp.
- Quyền ghi sink của owner hiện tại.

Nếu worker cũ còn một retry `version=6` gửi ra sau khi worker mới đã commit `version=7`, sink phải có quy tắc **fencing/version** để không bị ghi đè bằng state cũ.

**Checkpoint đúng không chỉ là chụp Map; nó còn mô tả ai được quyền tiếp tục áp dụng dữ liệu lên Map đó sau recovery/rebalance.**

### 12.2. Window state và watermark

Với cửa sổ event time `[10:00,10:05)` cho phép late event 2 phút:

~~~text
W=10:05 → có thể phát ON_TIME
W=10:06 → một late event 10:04 có thể cập nhật window
W=10:07 → chốt FINAL theo late policy minh họa
W=10:08 → dọn state nếu đã đủ retention/commit
~~~

Nếu checkpoint chỉ lưu `windowSum=150`, nhưng không lưu **watermark/timers, output version hoặc dấu FINAL**, sau restart có thể:

- Phát lại bản ON_TIME như một delta mới.
- Bỏ lỡ timer FINAL.
- Xóa state trước khi late event hợp lệ được áp dụng.
- Mở lại window sau khi đã cleanup.

Window lifecycle và nguồn phát lại phải được thiết kế cùng nhau. **Watermark không phải committed source offset**, và watermark tiến nhanh không tự chứng minh source events đã đủ theo mọi yêu cầu nghiệp vụ.

### 12.3. Dedup TTL là một phần của recovery contract

Nếu source có thể replay sự kiện sau 24 giờ nhưng dedup ID chỉ giữ 5 phút, replay muộn có thể bị tính lại khi cửa sổ vẫn còn cho phép update hoặc sink nhận delta.

Ngược lại, nếu mọi sự kiện thuộc window đã final được **từ chối** theo contract và không có đường sửa lịch sử online, một số dedup state cục bộ có thể được dọn cùng window. Điều này phụ thuộc cách xử lý correction/backfill, không phải công thức chung.

Hãy định nghĩa:

\[
H_{\mathrm{dedup}}\ge
H_{\mathrm{replay\ can\ affect\ output}}
\]

như **ràng buộc thiết kế theo nghiệp vụ**, không phải luôn đúng nguyên xi bằng một TTL trên đồng hồ tường. Nếu không thể giữ tất cả ID trong RAM, có thể cần disk-backed state, unique constraint ở sink hoặc tái tính snapshot từ nguồn.

### 12.4. Join state

Giả sử stream A chứa `PaymentReceived(orderId)` còn stream B chứa `OrderCreated(orderId)`. Một payment có thể được đọc, đưa vào pending join và đã ack nguồn, nhưng order chưa tới.

Nếu pending join chưa được checkpoint mà worker crash, payment có thể **mất khỏi kết quả join**. Checkpoint cần bảo toàn pending records, timeout/late policy và progress của **cả hai nguồn** ở mốc nhất quán.

Với join có retractions/updates, chỉ lưu tổng số bản ghi đã join có thể không đủ để sửa khi một record bên nguồn thay đổi.

## 13. Batch, micro-batch và streaming: cùng nguyên lý, khác ranh giới

| Khía cạnh | Batch hữu hạn | Micro-batch | Streaming liên tục |
| --- | --- | --- | --- |
| Nguồn | Snapshot/file/range đã chốt | Từng epoch offset/range | Log/stream liên tục |
| Vị trí đọc | Byte range/file manifest, row/partition progress | Offset đầu/cuối từng batch | Offset/checkpoint liên tục |
| Trạng thái | Aggregate trong job, staging | State giữ giữa các batch | Keyed/window/join state dài hạn |
| Điểm khôi phục | Checkpoint giữa stage hoặc rerun task | Epoch checkpoint | Barrier/snapshot định kỳ |
| Hoàn tất | Đủ manifest, quality, sink commit | Đủ epoch và commit output epoch | Không có final toàn luồng, trừ khi dừng có chủ đích |
| Replay | Rerun range/task | Chạy lại epoch chưa commit | Reconsume từ checkpoint |
| Output | Publish snapshot có version | Epoch output idempotent | Upsert/delta/transaction theo sink |
| Rủi ro nổi bật | Partial task hoặc sink ghi dở | Duplicate output khi rerun batch | State retention, late events, failure kéo dài |

### 13.1. Batch: đừng dùng mỗi offset để chứng minh completeness

Với 10 file đầu vào, job chỉ được báo hoàn tất nếu đã xử lý đúng **tập file/range trong manifest**, không đơn giản vì một worker có `nextOffset=1000`.

Một file có thể bị đổi sau khi task khác đọc, hoặc một range bị bỏ sót do phân hoạch sai. Do đó checkpoint và output nên gắn:

- `inputSnapshot` bất biến hoặc version/ETag thích hợp.
- Danh sách các range/partition được dự kiến.
- Task result đã chấp nhận, attempt identity và checksum nếu cần.
- Chính sách xử lý invalid/duplicate/conflict.
- Output staging và commit marker.

Một batch có thể bỏ checkpoint trung gian và **rerun toàn job** từ snapshot nguồn, nhưng phải bảo đảm việc rerun **không nhân đôi sink output**.

### 13.2. Micro-batch: checkpoint theo epoch

Ví dụ:

~~~text
epoch 41: consume offsets [100,120), publish version 41, commit
epoch 42: consume offsets [120,150), sink timeout
restart : rerun epoch 42 hoặc recover state/commit marker
epoch 43: chỉ tiến khi protocol đảm bảo không bỏ 42
~~~

Để retry epoch 42:

- Tập source offset/range của epoch phải được chốt.
- State của epoch trước và thay đổi epoch 42 phải tái lập được.
- Sink cần idempotency theo `(jobId,epoch,outputKey)` hoặc transaction tương đương.
- Không xem `batch #42 computation finished` là `epoch 42 output committed`.

Nếu cùng một record được gắn **hai epoch** vì overlap hoặc replay sai, cần dedup/identity rõ thay vì chỉ tin số epoch.

### 13.3. Streaming vô hạn: checkpoint không chốt toàn luồng

Khi stream còn nhận dữ liệu, `checkpointId=500` chỉ cho biết hệ thống có **mốc phục hồi** chứ không có nghĩa “đã xử lý hết dữ liệu”. Cần tiếp tục quan sát:

- Source lag/offset progress từng partition.
- Watermark lag và số window chưa final.
- Pending event gaps, join state và dedup retention.
- Checkpoint duration/age/failure.
- Sink commit/backpressure và output freshness.

Trong distributed streaming, một checkpoint có thể được **commit/ack ở các component khác nhau** theo giao thức. Không thay thế bằng việc mỗi worker tự gọi `commitOffset()` tại thời điểm bất kỳ.

## 14. Checkpoint và việc điều tiết tải

### 14.1. Checkpoint cũng tiêu tốn tài nguyên

Một checkpoint có thể phát sinh:

- CPU để serialize/snapshot state.
- Memory copy hoặc copy-on-write.
- I/O đến state backend/object store.
- Network để truyền barrier hoặc ghi incremental changes.
- Thời gian chờ task chậm khi aligned checkpoint.
- Lưu trữ cho một hoặc nhiều thế hệ snapshot để phục hồi.

Nếu checkpoint quá thường xuyên, workload có thể dành nhiều thời gian cho overhead; nếu quá thưa, replay sau crash phải đọc lại nhiều dữ liệu.

### 14.2. Đánh đổi tần suất

| Checkpoint quá thường | Checkpoint quá thưa |
| --- | --- |
| I/O và CPU checkpoint tăng | Phải replay đoạn input dài |
| Barrier/đồng bộ nhiều hơn | Thời gian recovery có thể dài |
| State snapshot hoặc metadata nhiều | Có ít điểm phục hồi gần hiện tại |
| Có thể tạo backpressure ở operator | Source retention có thể không giữ đủ dữ liệu để replay |
| Recovery point gần hơn | Khả năng phát lại sink/retry nhiều hơn |

Không chọn khoảng checkpoint chỉ từ số giây; cần đo **state size, update rate, snapshot duration, replay cost, RPO/RTO mong muốn, nguồn retention và sink guarantee**.

### 14.3. Backpressure và checkpoint alignment

Nếu một operator có hai input:

~~~text
Input A: barrier C7 đến sớm
Input B: barrier C7 đến muộn vì queue đang nghẽn
~~~

Một aligned checkpoint có thể phải đợi/điều phối các input để tạo snapshot nhất quán, khiến queue wait và latency tăng. Unaligned checkpoint có thể chụp cả dữ liệu in-flight, đổi lại kích thước checkpoint lớn hơn hoặc yêu cầu hỗ trợ đặc biệt của engine.

**Không tự tắt synchronization/checkpoint khi load cao** nếu chưa chứng minh vẫn có thể phục hồi chính xác. Giảm overhead bằng cách làm hỏng guarantee là một dạng “tối ưu” nguy hiểm.

### 14.4. Hàng đợi in-flight có cần lưu trong checkpoint không?

Câu trả lời phụ thuộc việc queue/broker có thể replay và cách tiến source cursor:

- Nếu queue nằm **sau một nguồn bền vững** và source cursor chưa vượt vùng chưa bảo toàn, restart có thể replay.
- Nếu đã ack nguồn nhưng buffer chỉ còn trong RAM, crash có thể làm mất event.
- Nếu engine chụp dữ liệu **in-flight** vào checkpoint, có thể hồi phục mà không cần replay toàn bộ khoảng đó.

Hãy theo dõi **safe committed progress**, không chỉ số lượng đã fetched, để đánh giá nguy cơ mất dữ liệu.

## 15. Kiểm thử crash/restart theo từng cửa sổ lỗi

Chỉ chạy chương trình bình thường tới `SUCCEEDED` là chưa đủ. Hãy kiểm thử **khả năng phục hồi** với một test matrix có chủ đích:

| Điểm chèn lỗi | Tình huống | Điều phải bất biến |
| --- | --- | --- |
| Trước fetch | Chưa nhận record mới | Không tự tăng output/counters |
| Sau fetch, trước apply | RAM giữ message nhưng state chưa cập nhật | Replay hoặc khôi phục pending |
| Sau apply, trước checkpoint | State mới chỉ ở RAM | Restore checkpoint và replay đúng prefix |
| Sau checkpoint, trước source ACK | Source có thể phát lại | Dedup/state recovery tránh cộng trùng |
| Sau source ACK, trước durable state | **Lỗi thiết kế** nếu mất khả năng replay | Không được chọn thứ tự commit nguy hiểm |
| Sau sink staging, trước commit | Output đang dở | Staging không được lộ như final |
| Sau sink commit, trước ACK client | Gửi lại cùng report | Sink idempotent, cùng version không nhân đôi |
| Sau sink commit, trước job terminal status | Chưa có SUCCEEDED bền vững | Readback rồi ghi terminal status |
| Trong checkpoint barrier đa input | Có message in-flight | Snapshot/replay theo protocol |
| Trong rebalance owner | Có attempt cũ và mới | Fencing ngăn owner cũ ghi đè |
| Khi source retention hết hạn | Không replay được offset cũ | Báo lỗi/khôi phục từ snapshot nguồn khác, không bịa dữ liệu |
| Khi một window đã FINAL | Late event/replay cũ | Late policy hoặc backfill, không tự mở lại |
| Khi sink trả timeout | Không biết commit đã xảy ra? | Query theo idempotency key hoặc transaction state |

### 15.1. Test cùng input với nhiều lịch và worker count

Với hai partition, thử:

1. Đọc P0 trước P1.
2. Xen kẽ P0/P1 theo nhiều lịch.
3. Cố ý replay cùng event ID xuyên partition.
4. Crash tại nhiều mốc C1/C2.
5. Restart với số worker/partition owner khác nhưng **cùng source snapshot/rules**.
6. Đối soát **state từng SKU**, không chỉ tổng toàn job.

Chỉ so `grandTotal=260` là không đủ: `A=200,B=60` cũng có tổng 260 nhưng sai state theo SKU.

### 15.2. Kiểm thử tính nhất quán của checkpoint

Một bất biến hữu ích:

\[
\forall p,\quad
positions(C)[p]=\text{safe replay boundary của }p
\]

và:

\[
State(C)=
Fold(\text{source prefixes trước boundary trong }C)
\]

Trong trường hợp input không có chồng lấn hoặc dedup đã được định nghĩa đúng, có thể đối soát count:

\[
N_{\mathrm{received}}=
N_{\mathrm{accepted}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{invalid}}+
N_{\mathrm{conflict}}+
N_{\mathrm{pending}}
\]

Đừng coi công thức này như bằng chứng đủ input từ nguồn nếu manifest/coverage sai. Cần độc lập xác minh **source snapshot, partitions và range**.

### 15.3. Test payload conflict và idempotent sink

Các ca tối thiểu:

~~~text
eventId E-01, amount=100 → ACCEPTED
eventId E-01, amount=100 → DUPLICATE
eventId E-01, amount=999 → CONFLICT, không áp dụng

report v1, total=260 → STORED
report v1, total=260 → REPLAY_IGNORED
report v1, total=261 → CONFLICT, không ghi đè
report v2, total=261 → xem là phiên bản mới theo contract
~~~

**Phiên bản output mới không phải tự động được phép xuất bản.** Cần có quyền, provenance và nguyên nhân backfill/correction phù hợp.

## 16. Quan sát vận hành: đừng chỉ báo “checkpoint OK”

| Chỉ số | Phạm vi | Câu hỏi vận hành |
| --- | --- | --- |
| `source_fetched_offset` | Từng partition | Consumer đã nhìn thấy đến đâu? |
| `safe_checkpointed_next_offset` | Từng partition | Sau crash có thể bắt đầu replay an toàn từ đâu? |
| `source_acknowledged_offset` | Theo connector | Nguồn đang coi mốc nào đã hoàn tất? |
| `checkpoint_age_seconds` | Job/operator | Checkpoint mới nhất đã cũ bao lâu? |
| `checkpoint_duration_seconds` | Job/operator | Snapshot/ghi state có tốn quá lâu không? |
| `checkpoint_failed_total` | Job/operator | Có bao nhiêu lần snapshot thất bại? |
| `state_bytes`, `dedup_entries` | Operator/partition | State và retention có tăng bất thường không? |
| `replay_events_total` | Nguồn/worker | Khôi phục có phát lại bao nhiêu? |
| `duplicate_events_total` | Theo logic dedup | Bao nhiêu lần nhận bị coi là duplicate? |
| `conflicting_event_ids_total` | Quản trị dữ liệu | ID/payload có mâu thuẫn không? |
| `pending_gap_count` | Keyed state | Có version nào chưa thể áp dụng? |
| `window_final_pending_count` | Window/sink | Có window tính xong nhưng chưa commit output? |
| `sink_commit_latency_seconds` | Sink | Output có bị nghẽn ở khâu ghi không? |
| `sink_replay_ignored_total` | Sink | Retry idempotent có đang xảy ra nhiều không? |
| `source_retention_remaining` | Nguồn (nếu đo được) | Còn đủ dữ liệu để replay từ checkpoint không? |
| `reconciliation_mismatch_total` | Job/partition | Kết quả có lệch nguồn/oracle không? |
| `job_finalization_pending_age` | Batch/micro-batch | Đã tính xong nhưng chưa publish bao lâu? |

### 16.1. Giám sát khoảng cách fetched và checkpointed

Giả sử:

~~~text
P0 fetchedNextOffset=10_000
P0 checkpointedNextOffset=7_000
~~~

Có **3.000 đơn vị vị trí offset** nằm giữa mốc fetch và checkpoint. Với nguồn có offset dày liên tiếp, đây có thể là tín hiệu **nhiều dữ liệu cần replay sau crash**.

Nhưng không tự kết luận “3.000 message chưa an toàn” nếu log có gap/compaction/control records hoặc pending snapshot; phải biết semantics của offset. Cần kết hợp **checkpoint age, source lag, count of records in flight và retention**.

### 16.2. Watchdog cho checkpoint cũ

Nếu checkpoint mới nhất đã **45 phút** trong khi nguồn chỉ giữ log có khả năng replay **30 phút** trong điều kiện tải hiện tại, recovery có nguy cơ không đọc lại được đoạn cần thiết.

Các con số là ví dụ. Cần cảnh báo sớm từ **retention thực, tốc độ log, thời gian checkpoint và estimated replay range**, không đặt ngưỡng theo cảm tính rồi gọi guarantee an toàn.

### 16.3. Nhãn metric phải có giới hạn

Đừng tạo nhãn:

~~~text
checkpoint_received{eventId="E-00000001"}
checkpoint_received{eventId="E-00000002"}
... hàng triệu event ID
~~~

Đưa `eventId`, ID tài khoản hoặc dữ liệu nhạy cảm vào metrics cardinality cao vừa làm hệ quan sát quá tải vừa có thể gây rò rỉ thông tin. Nên gắn nhãn theo `stage`, `partition`, `result` hoặc tập owner/epoch có giới hạn; bản ghi điều tra theo event ID cần một kho có quyền truy cập và retention rõ.

## 17. Runbook khi checkpoint hoặc sink gặp lỗi

### 17.1. Khi checkpoint liên tục thất bại

1. **Không tự tăng safe source progress** nếu state chưa được bảo toàn theo giao thức.
2. Kiểm tra dung lượng và lỗi state backend, serialization/schema, checkpoint timeout, áp lực I/O, barrior alignment và số state.
3. Xem nguồn có còn đủ retention để replay từ checkpoint cuối thành công không.
4. Giảm tải/điều tiết upstream đúng hợp đồng; tránh bỏ event không có đường khôi phục.
5. Sau khi hệ thống ổn, xác minh state và input progress ở **cùng checkpoint generation**.

Nếu cần khôi phục từ snapshot cũ hơn, phải tính chi phí replay và đảm bảo **sink idempotent** hoặc có cơ chế rollback/snapshot version để không nhân đôi kết quả đã công bố.

### 17.2. Khi sink timeout nhưng không rõ đã commit

1. Giữ trạng thái `COMMIT_UNKNOWN`/`RECOVERING`.
2. Tra theo **idempotency key** và version đã gửi; không chỉ tin timeout.
3. Nếu sink đã có cùng nội dung, xác nhận idempotent success.
4. Nếu có cùng khóa nhưng nội dung khác, đánh dấu **CONFLICT** và dừng tự động ghi đè.
5. Nếu chưa có artifact và giao thức cho phép, retry theo backoff/budget.
6. Khi được xác minh, mới cập nhật `SUCCEEDED` hoặc trạng thái tương đương.

Không dùng phản hồi mạng **timeout** làm bằng chứng rằng transaction chắc chắn rollback.

### 17.3. Khi dedup state không còn đủ

Nếu checkpoint cũ và dedup TTL quá ngắn dẫn đến không biết một event có được áp dụng trước đây không:

- Không tự quyết định “có lẽ chưa xử lý” rồi cộng vào tiền/tồn kho.
- Tra snapshot, source transaction ID, sink unique constraint hoặc audit log.
- Nếu không thể chứng minh, đưa vào **quy trình đối soát/thay thế snapshot/backfill** theo hợp đồng thay vì phát tác động không kiểm soát.

### 17.4. Khi phiên bản rules thay đổi

Trước khi resume:

- Kiểm tra schema state và compatibility.
- Nếu dedup key, window, giá tiền hoặc phân loại đổi: thiết kế migration/tái tính.
- Gắn output version mới và provenance.
- Không nối state cũ với stream mới khi semantics không tương thích.

## 18. Những ngộ nhận dễ dẫn đến mất hoặc trùng dữ liệu

| Ngộ nhận | Điều đúng |
| --- | --- |
| “Đọc được record là đã xử lý xong.” | Fetch không bảo đảm state/sink bền vững. |
| “Offset cao nhất đã thấy là offset an toàn để commit.” | Có thể có task/in-flight gap chưa hoàn tất. |
| “Offset là ID của event.” | Replay cùng event có thể ở nhiều vị trí/partition. |
| “Offset P0 lớn hơn offset P1 nghĩa P0 xảy ra sau.” | Offset thuộc phạm vi partition riêng. |
| “Chỉ cần lưu `lastOffset` là đủ checkpoint.” | Keyed state, dedup, pending, window và sink cũng có thể cần khôi phục. |
| “Lưu state nhưng bỏ dedup history vẫn exactly-once.” | Replay có thể nhân đôi đóng góp. |
| “Checkpoint state mới với cursor cũ cũng an toàn.” | Không tự bảo đảm nếu replay không có idempotency phù hợp. |
| “Tự `Map.copyOf` đang lúc nhiều worker ghi là snapshot nhất quán.” | Cần đồng bộ/barrier hoặc giao thức snapshot đúng. |
| “Broker ACK thành công tức sink đã commit.” | Hai hệ có ranh giới commit khác nhau. |
| “Sink timeout nghĩa chắc chắn chưa ghi.” | Commit có thể đã thành công nhưng ACK thất lạc. |
| “Retry chỉ tăng độ tin cậy, không ảnh hưởng kết quả.” | Retry thiếu idempotency có thể double count. |
| “Exactly-once ở một operator nghĩa toàn pipeline exactly-once.” | Guarantee có phạm vi, phải gồm sink/side effects. |
| “Thêm transaction cho DB sẽ giải quyết mọi queue.” | Transaction DB không tự commit source cursor ở broker khác. |
| “Checkpoints trong stream nghĩa đã xử lý hết stream.” | Stream vô hạn cần completion theo mốc/window, không final toàn luồng. |
| “Watermark là checkpointed offset.” | Một cái là tiến độ event time, cái kia là vị trí log. |
| “Chuyển partition owner chỉ cần chuyển sum.” | Cần version/dedup/pending/timer/epoch/fencing. |
| “Checkpoint càng thường xuyên càng tốt.” | Có chi phí CPU/I/O/barrier và lưu trữ. |
| “Khi RAM state đúng là đã bảo đảm end-to-end.” | Crash, checkpoint và sink semantics quyết định khả năng phục hồi. |
| “Hai output tổng bằng nhau chứng minh đúng.” | Các SKU/key/window có thể sai bù trừ. |
| “Invalid đếm rồi bỏ luôn là hợp lệ cho mọi nghiệp vụ.” | Quality/quarantine policy có thể bắt buộc lưu kiểm toán. |

## 19. Tự kiểm tra

### Câu hỏi

1. Phân biệt fetched position, applied state, checkpointed position, source ACK và sink commit.
2. Nếu đã xử lý an toàn offsets 0,1,2 thì `lastProcessedOffset` và `nextOffset` của log mô phỏng lần lượt là bao nhiêu?
3. Vì sao không lấy `maxSeenOffset+1` khi offset 10 và 12 đã xử lý nhưng offset 11 còn pending?
4. Một checkpoint chứa `nextOffset=5` nhưng state mới tính đến offset 2. Khôi phục từ 5 có rủi ro gì?
5. Một checkpoint chứa `nextOffset=2` nhưng state đã bao gồm đến offset 5. Khi replay từ 2 có rủi ro gì?
6. Tại sao vị trí đọc cần đi kèm partition ID, input snapshot và rules version?
7. Với source P0/P1 ở mục 9, checkpoint C1 lưu offset và tổng theo SKU là gì?
8. Sau C1, worker xử lý thêm P0 offset2, P1 offset1/2 rồi crash. State nào là nguồn sự thật khi restart?
9. Sau khi phát lại từ C1, số received/accepted/duplicate/invalid là bao nhiêu?
10. Vì sao E-01 xuất hiện trên hai partition không được cộng hai lần?
11. Nếu bỏ `seenEventIds` trong C1 mà vẫn khôi phục totals, A có thể bị sai thành bao nhiêu trong bộ dữ liệu mẫu?
12. Một sink đã ghi report v1 rồi ACK thất lạc. Quy trình retry an toàn là gì?
13. Cùng `jobId/reportVersion` nhưng payload tổng khác nhau nên xử lý thế nào?
14. At-most-once và at-least-once đánh đổi điều gì?
15. Tại sao một framework có exactly-once checkpoint không đồng nghĩa HTTP sink cũng exactly-once?
16. Checkpoint barrier trong stream phân tán khác completion barrier của batch như thế nào?
17. Khi checkpoint được tạo giữa lúc input in-flight, cần thêm bảo đảm gì?
18. Dedup retention ngắn hơn khả năng source replay gây rủi ro nào?
19. Watermark và offset khác nhau ra sao khi một late event thuộc window đã phát on-time?
20. Nếu checkpoint failed liên tục và nguồn sắp hết retention cần làm gì trước khi tiếp tục tăng tốc xử lý?
21. Khi tăng số worker và di chuyển keyed state, vì sao cần epoch/fencing?
22. Nêu ít nhất tám metric giúp xác định tiến độ nguồn, độ mới checkpoint, replay và tình trạng sink.

### Gợi ý trả lời

1. Fetched cho biết đã nhận; applied là state working; checkpoint là điểm recovery; source ACK xác nhận với nguồn theo contract; sink commit chứng minh output phía đích. Không đồng nhất các mốc.
2. `lastProcessedOffset=2`, `nextOffset=3`.
3. Vì offset 11 chưa an toàn; commit qua nó có thể khiến record này không được replay.
4. Bỏ qua offsets 3 và 4 khi replay, dẫn đến **mất đóng góp**.
5. Có nguy cơ **đếm trùng** offsets 2..5 nếu không có idempotency/dedup tương ứng.
6. Vì offset khác partition không so được, snapshot nguồn có thể đổi và rules version quyết định ngữ nghĩa state.
7. C1: `nextOffsets={P0:2,P1:1}`, `totals={A:120,B:40}`.
8. **C1 đã lưu**, không phải RAM mới nhưng chưa checkpoint; phát lại suffix từ C1.
9. `received=8`, `accepted=6`, `duplicate=1`, `invalid=1`; A=150, B=110, tổng=260.
10. Cùng `eventId=E-01`/payload là một sự kiện logic; dedup đúng phạm vi **toàn job**.
11. Có thể thành **A=250** vì E-01 bị cộng lại 100.
12. Tra sink bằng `(jobId,version)`, retry cùng report nếu cần; xác minh readback rồi mới báo thành công.
13. **Conflict**, không âm thầm chọn bản mới nhất hoặc cộng hai bản.
14. At-most-once tránh lặp theo phạm vi nhưng có thể mất; at-least-once hỗ trợ phục hồi bằng replay nhưng có thể lặp.
15. Vì sink ngoài có commit/side-effect riêng, không mặc nhiên nằm trong checkpoint transaction.
16. Checkpoint barrier tạo điểm recovery khi job có thể tiếp tục; completion barrier xác nhận phạm vi công việc hoàn tất và output đã commit.
17. Cần aligned consistent cut, snapshot in-flight hoặc giao thức replay không mất/trùng state/output.
18. Replay cũ có thể bị tính như event mới, gây double counting hoặc conflict không được phát hiện.
19. Offset là vị trí nguồn; watermark là tiến độ event time và quyết định window lifecycle theo policy.
20. Kiểm tra state backend/retention, hạn chế tải hoặc đảm bảo nguồn giữ dữ liệu, không advance cursor nếu state chưa an toàn.
21. Để owner cũ không ghi đè state/version mới sau failover hoặc migration.
22. Ví dụ: `fetched_offset`, `safe_next_offset`, `source_ack`, `checkpoint_age`, `checkpoint_duration`, `checkpoint_failed_total`, `replay_events_total`, `dedup_entries`, `pending_gap_count`, `sink_commit_latency`, `sink_replay_ignored_total`, `reconciliation_mismatch_total`.

## Ghi nhớ

- **Vị trí đọc**, **checkpoint** và **trạng thái xử lý** là ba góc nhìn của cùng một tiến độ logic, nhưng không tự đồng nghĩa. Chỉ khi chúng nhất quán, recovery mới có cơ sở để không mất hoặc tính trùng.
- Trong log partitioned, **`nextOffset` là boundary của prefix an toàn**, phải ghi **theo từng partition**; fetched offset cao nhất không thay được safe checkpointed position.
- **Checkpoint cần lưu state liên quan**: keyed/window aggregate, dedup, pending, watermark/timers, rules/partition epoch và output metadata khi cần, không chỉ một con số offset.
- **Crash ở mỗi mốc tạo rủi ro khác nhau**: ACK nguồn quá sớm có thể mất input; replay sau sink commit có thể nhân đôi nếu thiếu idempotency.
- **Exactly-once có phạm vi.** Exactly-once state update của engine không tự bảo đảm exactly-once tác động ở DB, API, object storage hay các nhánh side output.
- **Sink idempotent** phải phân biệt replay cùng report với conflict cùng version; snapshot báo cáo không được cộng như delta.
- Trong **batch, micro-batch, streaming và phân tán**, checkpoint barrier, completion barrier, source coverage và sink commit phải được phối hợp theo ranh giới và khả năng replay đã xác định.
- **Kiểm thử lỗi có chủ đích** (crash, timeout, lost ACK, rebalance, thiếu checkpoint và replay) cùng đối soát theo khóa/kỳ là điều kiện quan trọng trước khi công bố bảo đảm kết quả.

Trong **DATA_PROCESSING**, pipeline có thể chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp rất nhanh, nhưng chỉ đáng tin khi **mỗi bước tiến của vị trí đọc đều tương ứng với trạng thái có thể phục hồi và với một quy tắc ghi kết quả an toàn trước lỗi**. Checkpoint không chỉ giúp chạy lại; nó giúp xác định **đã xử lý an toàn tới đâu, cần đọc lại từ đâu và làm thế nào để downstream vẫn nhận đúng kết quả**.
