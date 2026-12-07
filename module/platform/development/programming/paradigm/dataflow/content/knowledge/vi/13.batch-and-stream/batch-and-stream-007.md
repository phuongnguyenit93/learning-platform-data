# Nguồn có thể phát lại và nguồn không thể phát lại

## 1. Vì sao khả năng phát lại quan trọng?

Trong **Dataflow Programming**, dữ liệu đi qua các node xử lý theo quan hệ phụ thuộc. Khi một node lỗi, worker khởi động lại hoặc thuật toán cần được sửa, hệ thống thường phải xử lý lại dữ liệu đã nhận. Khả năng lấy lại cùng một dữ liệu đầu vào được gọi là **replayability** (khả năng phát lại).

Một nguồn có thể phát lại cho phép consumer đọc lại dữ liệu từ một vị trí hoặc phiên bản đã xác định. Nguồn không thể phát lại chỉ cung cấp dữ liệu tại thời điểm nó xuất hiện; nếu runtime bỏ lỡ dữ liệu hoặc đã tiêu thụ nó mà không lưu lại, dữ liệu có thể không còn truy cập được.

Hãy hình dung một pipeline tính doanh thu từ đơn hàng. Nếu chương trình tính sai thuế và cần chạy lại dữ liệu của ngày hôm qua, một snapshot batch bất biến hoặc một event log còn thời hạn lưu trữ có thể cung cấp lại các bản ghi. Một kết nối socket nhận tín hiệu cảm biến trực tiếp có thể không có bản sao để đọc lại. Khi đó, việc sửa lỗi code không tự khôi phục được những tín hiệu đã mất.

Bài này thuộc chương **Lô và luồng** của module **DATAFLOW_PROGRAMMING**. Ta sẽ tìm hiểu hợp đồng replay của nguồn, offset và checkpoint, snapshot batch, log sự kiện, nguồn trực tiếp không lưu trữ, cách thu nhận dữ liệu để tạo khả năng phát lại, cùng tác động của replay tới duplicate, thứ tự và side effect.

Sau bài học, bạn có thể:

1. Phân loại nguồn dữ liệu theo khả năng phát lại và giới hạn của khả năng đó.
2. Xác định replay boundary bằng snapshot, offset, partition và retention.
3. Thiết kế checkpoint để khôi phục pipeline mà không bỏ sót hoặc xử lý trùng ngoài ý muốn.
4. Phân biệt replay dữ liệu với retry một tác vụ và với việc gọi lại API.
5. Bảo vệ sink trước duplicate bằng idempotency hoặc transaction.
6. Thu nhận nguồn không thể phát lại vào một log bền vững khi nghiệp vụ cần khả năng phục hồi.
7. Lập kế hoạch replay có kiểm soát để không gây quá tải hoặc lặp side effect.

## 2. Replayability là một hợp đồng của nguồn

Một nguồn có khả năng phát lại cần trả lời được các câu hỏi:

- Có thể đọc lại từ vị trí nào?
- Vị trí đó có ổn định qua lần chạy lại không?
- Dữ liệu có giữ nguyên nội dung và thứ tự không?
- Trong bao lâu dữ liệu còn được lưu?
- Consumer có thể đọc song song theo partition không?
- Có thể xác định chính xác phiên bản dữ liệu đã dùng cho một lần chạy trước không?
- Điều gì xảy ra khi vị trí cần đọc đã hết retention hoặc snapshot bị thay thế?

Một nguồn chỉ được xem là replayable trong **phạm vi hợp đồng cụ thể**. Ví dụ, một event log có thể phát lại trong 7 ngày; sau thời hạn đó, consumer không thể quay lại các offset cũ nếu không có archive khác. Một file có thể đọc lại, nhưng nếu nội dung file thay đổi giữa hai lần chạy thì hai lần đọc không còn là cùng một input.

### 2.1. Những mức replay thường gặp

| Mức | Hành vi | Giới hạn |
|---|---|---|
| Không replay | Chỉ nhận dữ liệu tại thời điểm nó đến | Mất dữ liệu nếu không có capture |
| Replay trong bộ nhớ | Có thể đọc lại khi process còn giữ dữ liệu | Mất khi restart hoặc hết bộ nhớ |
| Replay có thời hạn | Đọc lại trong khoảng retention | Offset cũ có thể hết hạn |
| Replay từ snapshot | Đọc lại một phiên bản dữ liệu cố định | Phải giữ snapshot và metadata |
| Replay dài hạn/archive | Có thể đọc lại từ kho lưu trữ lâu dài | Tốn storage và thời gian khôi phục |
| Replay chọn lọc | Đọc lại theo partition, key, range hoặc event ID | Cần chỉ mục và quy tắc chọn chính xác |

Không nên chỉ gắn nhãn một nguồn là “có replay” hoặc “không có replay”. Cần ghi rõ thời hạn, phạm vi, tính ổn định của dữ liệu và khả năng xác định vị trí đọc.

### 2.2. Replay khác retry

**Retry** chạy lại một thao tác hoặc task bị lỗi. **Replay** đọc lại dữ liệu đầu vào từ nguồn để tái tạo quá trình xử lý. Hai hành vi có thể kết hợp nhưng không đồng nghĩa.

Ví dụ:

- Một HTTP request tới dịch vụ định giá bị timeout và được retry là retry một lời gọi.
- Consumer đọc lại event từ offset 1200 sau khi restart là replay.
- Chạy lại toàn bộ file giao dịch tháng trước là replay batch.
- Chạy lại riêng hàm tính thuế với cùng input đã lưu là retry hoặc re-execution ở cấp task.

Replay thường tạo lại nhiều task downstream. Vì vậy, hệ thống phải quản lý checkpoint, duplicate và side effect ở quy mô lớn hơn một lần retry.

## 3. Nguồn có thể phát lại

### 3.1. File batch bất biến và snapshot

File batch có thể replay nếu nội dung và danh tính dataset được cố định. Ví dụ một file Parquet đã được ghi hoàn chỉnh vào object storage, không bị sửa tại chỗ, có thể được đọc lại nhiều lần.

Để xác định đúng input, nên lưu metadata:

| Metadata | Mục đích |
|---|---|
| Dataset ID / batch ID | Nhận diện lần xuất dữ liệu |
| Object URI và version | Trỏ tới đúng object/version |
| Checksum | Phát hiện nội dung bị thay đổi hoặc hỏng |
| Schema version | Biết cách diễn giải record |
| Partition/date range | Xác định phạm vi dữ liệu |
| Row count hoặc manifest | Kiểm tra tính đầy đủ |
| CreatedAt / source watermark | Biết mốc dữ liệu được chốt |

Một đường dẫn như **daily/orders.parquet** không đủ làm định danh replay nếu file tại đường dẫn đó có thể bị ghi đè. Dùng version ID, content hash hoặc manifest bất biến để cố định snapshot.

### 3.2. Event log có retention

Một append-only log lưu các event theo thứ tự trong từng partition. Consumer có thể bắt đầu từ offset đã lưu và đọc tiếp các event sau đó.

Ví dụ:

```text
Partition 0:
offset 100 -> OrderCreated
offset 101 -> PaymentAuthorized
offset 102 -> OrderPacked
offset 103 -> OrderShipped

Consumer checkpoint: next offset = 102
Replay: đọc lại offset 102 và các offset tiếp theo
```

Offset là vị trí trong log, không nhất thiết là timestamp hoặc ID toàn cục. Với log phân vùng, mỗi partition có offset riêng; một checkpoint tổng thể cần lưu vị trí của từng partition.

Retention là một phần của hợp đồng. Nếu log chỉ giữ dữ liệu 7 ngày, replay sau 10 ngày có thể không thực hiện được. Hệ thống cần cảnh báo trước khi consumer lag vượt retention và có kế hoạch archive nếu yêu cầu khôi phục dài hơn.

### 3.3. Database snapshot và change log

Database có thể hỗ trợ replay thông qua snapshot nhất quán, transaction log hoặc change data capture (CDC). Nhưng một truy vấn SQL chạy lại vào ngày hôm sau không tự động trả cùng kết quả: dữ liệu bảng có thể đã thay đổi.

Muốn tái lập một lần chạy, cần một mốc dữ liệu xác định, ví dụ:

- Snapshot hoặc transaction-consistent export.
- CDC offset/LSN được lưu cùng checkpoint.
- Thời điểm đọc có semantics nhất quán do database hỗ trợ.
- Bản sao dữ liệu đã version hóa.

Cần tránh kết hợp snapshot ở một thời điểm với CDC offset không tương ứng. Nếu hai mốc không nhất quán, pipeline có thể bỏ sót hoặc đọc trùng các thay đổi ở ranh giới.

### 3.4. API có cursor hoặc snapshot token

Một API hỗ trợ cursor ổn định hoặc snapshot token có thể cho phép tiếp tục đọc từ trang đã xác định. Tuy nhiên, pagination thông thường không đảm bảo replay: record có thể được thêm, xóa hoặc sắp xếp lại giữa các lần gọi.

Hợp đồng API nên nêu rõ:

- Cursor có hết hạn không?
- Cursor gắn với snapshot cố định hay dữ liệu hiện tại?
- Có bảo đảm thứ tự và không bỏ sót record không?
- Retry cùng cursor có trả cùng trang không?
- API có giới hạn rate hoặc quota khi backfill không?

Nếu API chỉ trả dữ liệu mới nhất, gọi lại sau lỗi có thể lấy dữ liệu khác với lần đầu.

## 4. Nguồn không thể phát lại

Một nguồn không replayable không lưu trữ đủ dữ liệu hoặc không cung cấp cơ chế đọc lại từ vị trí cũ. Khi dữ liệu đã đi qua, consumer không thể yêu cầu nguồn gửi lại một cách đáng tin cậy.

Ví dụ:

- Kết nối TCP/socket trực tiếp mà ứng dụng không ghi lại payload.
- WebSocket live feed không có server-side history.
- Tín hiệu cảm biến thời gian thực chỉ phát một lần.
- Callback hoặc webhook từ hệ thống không có hợp đồng redelivery đáng tin cậy.
- Event nội bộ chỉ nằm trong queue RAM và mất khi process chết.
- Một luồng tương tác trực tiếp không có log hoặc bản ghi.

### 4.1. Không phải mọi webhook đều không replayable

Một số nhà cung cấp webhook có retry khi endpoint không phản hồi; một số có event history hoặc API backfill. Nhưng retry thường có thời hạn và số lần giới hạn, còn event history có thể yêu cầu quyền truy cập hoặc cursor riêng.

Vì vậy, hãy xem webhook là **không thể phát lại theo mặc định** cho tới khi tài liệu nguồn xác nhận cơ chế redelivery/history và giới hạn của nó. Ngay cả khi có redelivery, consumer vẫn phải xử lý duplicate vì cùng một event có thể được gửi nhiều lần.

### 4.2. Rủi ro khi pipeline phụ thuộc nguồn không replayable

Nếu pipeline nhận một event rồi lỗi trước khi lưu dữ liệu, có thể không còn bản sao để khôi phục. Một số tình huống:

1. Worker nhận tín hiệu từ socket, process dừng trước khi ghi xuống storage.
2. Consumer cập nhật state trong RAM, sau đó crash trước khi publish output.
3. Callback được xác nhận thành công nhưng event chưa được lưu bền vững.
4. Một bug trong transformation làm mất record; sau khi deploy bản sửa, nguồn không còn gửi lại event cũ.
5. Queue chỉ giữ dữ liệu trong bộ nhớ bị mất khi node restart.

Hậu quả không chỉ là thiếu dữ liệu. Pipeline còn có thể tạo một chuỗi downstream không đầy đủ mà không biết rằng đã mất input.

### 4.3. Chỉ ghi kết quả không đủ để replay

Giả sử hệ thống chỉ lưu tổng doanh thu mỗi giờ. Khi công thức thuế thay đổi, tổng đã lưu không chứa đủ thông tin để tính lại từng đơn hàng. Muốn replay transformation, cần giữ input gốc hoặc một dạng dữ liệu đã chuẩn hóa nhưng vẫn đủ thông tin để tái tạo phép tính.

Hãy xác định rõ thứ cần replay là:
- Raw input để có thể thay đổi parser/normalizer.
- Canonical event sau khi xác thực schema.
- Output của một stage để chạy lại stage downstream.
- Toàn bộ graph từ đầu để tái tạo state.

Giữ raw input linh hoạt hơn nhưng có thể tốn storage và chứa dữ liệu nhạy cảm. Giữ canonical event giúp giảm chi phí nhưng parser ban đầu không thể được chạy lại nếu raw payload đã bỏ đi.

## 5. Biến nguồn không replayable thành nguồn có thể phát lại

Một mẫu kiến trúc phổ biến là đặt **capture gateway** giữa nguồn trực tiếp và dataflow graph. Gateway ghi event vào durable log trước khi downstream xử lý.

```mermaid
flowchart LR
    S[Live source] --> G[Capture gateway]
    G --> D[Durable append-only log]
    D --> C[Consumer / dataflow graph]
    C --> O[Output sink]
    D -. Replay from offset .-> C
```

Luồng xử lý đề xuất:

1. Nhận dữ liệu từ nguồn trực tiếp.
2. Gán event ID hoặc giữ source sequence nếu có.
3. Xác thực envelope và schema.
4. Ghi raw/canonical event vào durable storage.
5. Chỉ xác nhận với nguồn sau khi dữ liệu đã được lưu theo durability contract.
6. Consumer đọc từ log bằng offset và checkpoint tiến độ.
7. Khi cần sửa lỗi, tạo consumer/replay run mới từ offset hoặc snapshot đã chọn.

**Thứ tự xác nhận rất quan trọng.** Nếu gateway trả ACK cho nguồn trước khi ghi bền vững rồi crash, nguồn có thể không gửi lại và event bị mất. Nếu gateway ghi bền vững nhưng crash trước khi ACK, nguồn có thể gửi lại; lúc đó event ID/idempotency key giúp loại duplicate.

### 5.1. Capture không tự tạo ra bảo đảm tuyệt đối

Gateway chỉ cải thiện replayability nếu dữ liệu được lưu bền vững và có thể truy xuất. Cần xác định:

- Storage có chịu được process/node failure không?
- Append có atomic không?
- Khi storage đầy hoặc mất kết nối thì gateway block, từ chối hay drop?
- Có giới hạn retention và archive không?
- Có xác minh checksum và schema không?
- Event có thể được truy vấn theo offset, key hoặc event ID không?
- Ai được phép đọc raw payload và replay dữ liệu nhạy cảm?

Nếu nguồn không hỗ trợ redelivery và gateway không thể ghi log, không có cách phần mềm nào bảo đảm giữ lại event đã mất. Hệ thống cần báo lỗi hoặc chuyển sang chế độ degraded có kiểm soát.

### 5.2. Raw log và canonical log

**Raw log** giữ payload gần với dữ liệu nguồn nhất. Nó hữu ích khi parser hoặc schema mapping cần sửa.

**Canonical log** giữ event đã được chuẩn hóa thành schema nội bộ. Nó hữu ích cho downstream vì giảm sự phụ thuộc vào format từng nhà cung cấp.

Một thiết kế có thể giữ cả hai: raw payload trong vùng lưu trữ có kiểm soát và canonical event trong log vận hành. Hai bản ghi cần cùng event ID hoặc lineage để truy ngược. Việc lưu raw data phải tuân thủ retention, phân quyền và quy định bảo vệ dữ liệu của hệ thống.

## 6. Offset, sequence và checkpoint

Replay cần một vị trí bắt đầu có thể xác định. Tùy nguồn, vị trí đó có thể là:

- Byte offset trong file.
- Record index hoặc page cursor.
- Log offset trong partition.
- LSN hoặc transaction ID trong database log.
- Event sequence theo thiết bị hoặc stream.
- Watermark/time range, nếu nguồn có semantics thời gian phù hợp.

Không nên dùng timestamp làm offset mặc định. Nhiều event có thể cùng timestamp, đồng hồ nguồn có thể lệch và event đến muộn có thể có event time cũ hơn.

### 6.1. Checkpoint là tiến độ đã xử lý bền vững

Giả sử consumer đọc offset 100, 101, 102. Sau khi xử lý 100 và 101 thành công, checkpoint có thể ghi **next offset = 102**. Khi restart, consumer bắt đầu lại từ 102.

Một checkpoint thường cần lưu:

| Trường | Mục đích |
|---|---|
| Pipeline/run ID | Phân biệt lần chạy |
| Source ID | Nhận diện nguồn |
| Partition | Xác định luồng con |
| Next offset / sequence | Vị trí sẽ đọc tiếp |
| Snapshot/version | Gắn checkpoint với đúng dữ liệu |
| Schema/transform version | Tái lập logic diễn giải |
| State version | Liên kết với state của operator |
| UpdatedAt | Theo dõi tiến độ và recovery |

Với graph nhiều stage, checkpoint có thể bao gồm trạng thái nội bộ của operator và vị trí input tương ứng. Chỉ lưu offset mà không lưu state tương ứng có thể làm state và vị trí dữ liệu lệch nhau.

### 6.2. Commit offset trước hay sau khi xử lý?

Nếu commit offset **trước** khi output được lưu bền vững, crash có thể làm mất record vì khi restart consumer bắt đầu sau vị trí đã commit.

Nếu commit offset **sau** khi output được lưu, crash giữa hai bước có thể làm record được xử lý lại. Đây thường là hành vi at-least-once và yêu cầu sink idempotent hoặc có transaction.

```mermaid
sequenceDiagram
    participant S as Source log
    participant C as Consumer
    participant K as Sink
    participant P as Checkpoint

    S->>C: Read offset 100
    C->>K: Write result for event 100
    K-->>C: Durable success
    C->>P: Commit next offset 101
    P-->>C: Checkpoint durable
```

Nếu process crash sau khi sink ghi thành công nhưng trước checkpoint, offset 100 sẽ được đọc lại. Sink cần nhận diện cùng logical operation để không tạo side effect lần hai.

### 6.3. Checkpoint nhất quán với state

Với operator có state, ví dụ cửa sổ tổng hợp hoặc bộ đếm, checkpoint phải liên kết:
- Input offsets đã được xử lý.
- State sau khi xử lý các offsets đó.
- Output đã được phát hoặc vị trí output tương ứng.

Một snapshot state mới cùng offset cũ có thể bỏ sót event. Snapshot state cũ cùng offset mới có thể làm mất tác động của event. Cần barrier/checkpoint protocol hoặc transaction phù hợp để lưu một trạng thái nhất quán.

## 7. Replay và duplicate: xử lý lại không có nghĩa là lỗi

Replay có thể cố ý gửi cùng event qua graph lần nữa. Vì vậy, downstream phải biết cách phân biệt:

- Event mới chưa từng được xử lý.
- Event được gửi lại do retry/redelivery.
- Event được replay trong một run sửa lỗi.
- Event trùng về payload nhưng là hai nghiệp vụ độc lập.

Dùng **event ID** để nhận diện một event cụ thể và **idempotency key** để nhận diện một thao tác có thể được thử lại. Hai khóa này có thể giống nhau nhưng không bắt buộc.

Ví dụ, event OrderPaid có event ID ổn định. Sink ghi ledger có thể lưu event ID đã áp dụng để bỏ qua lần giao lại. Nhưng nếu replay được dùng để xây dựng một bảng phân tích phiên bản mới, ta có thể muốn tính lại output vào một namespace mới thay vì bỏ event vì nó đã tồn tại trong bảng cũ.

### 7.1. Idempotent sink

Một thao tác idempotent cho kết quả cuối cùng giống nhau khi áp dụng lặp lại cùng logical operation. Ví dụ upsert theo khóa nghiệp vụ và version có thể an toàn hơn insert vô điều kiện.

Tuy nhiên, không phải mọi side effect đều idempotent:

- Gửi email có thể gửi hai lần.
- Trừ tiền có thể trừ hai lần.
- Gửi thông báo push có thể tạo duplicate.
- Tăng counter bằng phép cộng có thể cộng lặp.

Để bảo vệ, có thể dùng idempotency ledger, unique constraint, transactional outbox/inbox hoặc transaction kết hợp output và checkpoint khi công nghệ hỗ trợ.

### 7.2. Exactly-once cần nói rõ phạm vi

“Exactly-once” không tự xuất hiện chỉ vì source có offset. Cần xác định phạm vi bảo đảm:

- Một event được đọc một lần?
- Một transformation được thực hiện một lần?
- Một kết quả được ghi một lần vào sink?
- Một side effect bên ngoài được thực hiện một lần?

Trong hệ thống phân tán, consumer có thể xử lý lại sau crash. Một bảo đảm end-to-end thường cần transaction hoặc idempotency tại ranh giới side effect, cùng checkpoint nhất quán. Nếu dịch vụ bên ngoài không hỗ trợ idempotency, không thể chỉ dựa vào offset để bảo đảm gửi email hoặc thực hiện thanh toán đúng một lần.

## 8. Replay batch và replay stream

### 8.1. Replay batch

Với batch, replay thường là chạy lại cùng snapshot hoặc cùng partition/range.

```text
Run 2026-12-06:
dataset = orders-snapshot-v42
partitions = 0..15
transform = tax-v3

Replay:
dataset = orders-snapshot-v42
partitions = 0..15
transform = tax-v4
output = revenue-rebuild-v4
```

Ưu điểm là input có thể được cố định, dễ so sánh kết quả giữa các phiên bản transform. Cần giữ manifest, schema version và checksum. Nếu file nguồn đã thay đổi, phải tạo snapshot ID mới.

### 8.2. Replay stream

Với stream, replay thường bắt đầu từ offset/sequence của một hoặc nhiều partition trong log. Consumer có thể:
- Bắt đầu từ earliest offset còn retention.
- Bắt đầu từ committed offset.
- Bắt đầu từ một offset do operator chỉ định.
- Đọc một range để backfill hoặc tái tạo state.
- Chạy consumer group mới để không làm thay đổi tiến độ consumer production.

Cần chú ý retention, partition assignment, ordering và tốc độ replay. Replay quá nhanh có thể làm sink hoặc dependency quá tải. Có thể throttle replay hoặc dùng cluster/pool riêng.

### 8.3. Replay không nhất thiết dùng processing time cũ

Khi replay event lịch sử, processing time là thời điểm chạy lại, còn event time là thời điểm sự kiện thực sự xảy ra. Với window aggregation, watermark và timer, việc dùng nhầm processing time có thể tạo kết quả khác lần đầu.

Nếu cần tái lập kết quả, hãy lưu event time, sequence, schema version và các metadata ảnh hưởng tới semantics. Cũng cần quyết định timer trong replay chạy theo event time, mô phỏng thời gian cũ hay bỏ qua các timer đã hết hạn theo chính sách.

## 9. Ordering, partition và replay chọn lọc

Trong log phân vùng, thứ tự thường chỉ được bảo đảm bên trong một partition. Không có thứ tự toàn cục tự động giữa các partition.

Nếu state được tổ chức theo accountId, partition key có thể giúp mọi event của cùng tài khoản đi vào một partition. Replay cần giữ đúng partition/offset để không thay đổi thứ tự của key đó.

### 9.1. Chọn replay boundary

Replay toàn bộ graph có thể tốn kém. Có thể chọn ranh giới:

- Replay từ source qua mọi operator để tái tạo toàn bộ state.
- Replay từ raw log đến một stage để sửa parser.
- Replay từ canonical log đến downstream để sửa phép tính.
- Replay một partition hoặc key để sửa dữ liệu cục bộ.
- Replay một khoảng offset để kiểm tra hoặc backfill.

Replay từ stage giữa chỉ an toàn nếu output của stage trước đã được lưu đầy đủ và có schema/lineage phù hợp. Nếu không, cần chạy lại từ source gốc.

### 9.2. Replay chọn lọc có thể phá invariant

Chạy lại một event duy nhất có thể không đủ nếu operator phụ thuộc state hoặc thứ tự trước đó. Ví dụ tính số dư tài khoản cần chuỗi giao dịch trước event đang replay. Cần:
- Khôi phục state từ checkpoint trước ranh giới.
- Replay liên tục các event theo đúng thứ tự tới vị trí cần sửa.
- Ghi output vào namespace/version mới hoặc áp dụng correction có kiểm soát.

Không được tùy tiện replay event cũ vào state production hiện tại nếu phép toán không idempotent hoặc thứ tự nghiệp vụ bị phá vỡ.

## 10. Khi nào nên lưu lại nguồn không replayable?

Không phải mọi nguồn trực tiếp đều cần capture. Quyết định phụ thuộc giá trị dữ liệu, hậu quả khi mất và chi phí lưu trữ.

| Điều kiện | Hướng xử lý |
|---|---|
| Mất một sample không ảnh hưởng nghiệp vụ | Có thể xử lý best-effort, ghi nhận drop |
| Event ảnh hưởng giao dịch hoặc audit | Capture bền vững trước khi xác nhận |
| Dữ liệu đắt để thu thập lại | Lưu raw hoặc canonical event |
| Nguồn có API backfill đáng tin cậy | Lưu cursor/watermark và kiểm tra retention |
| Nguồn chỉ phát một lần | Đặt durable gateway/log ở ranh giới nhận |
| Dữ liệu nhạy cảm hoặc có retention nghiêm ngặt | Mã hóa, phân quyền, xóa theo chính sách |

Một capture gateway cần được sizing theo peak ingress rate, kích thước event, thời gian storage có thể unavailable và retention. Khi storage không nhận được dữ liệu, gateway cần có bounded buffer hoặc cơ chế backpressure rõ ràng. RAM buffer chỉ là vùng đệm tạm thời, không thay thế durable log.

## 11. Java 17: mô hình nguồn replayable và đọc lại theo offset

Ví dụ sau mô tả một snapshot bất biến trong bộ nhớ. Nó cho thấy contract **readFrom(nextOffset, limit)** và cách đọc lại cùng một đoạn. Đây là ví dụ học thuật; dữ liệu trong RAM sẽ mất khi process dừng. Trong production, phần triển khai nguồn cần dùng object storage, database snapshot hoặc durable log.

```java
import java.time.Instant;
import java.util.List;

public class ReplayableSourceDemo {
    record SourceRecord<T>(
        long offset,
        Instant eventTime,
        String eventId,
        T value
    ) {}

    interface ReplayableSource<T> {
        long earliestAvailableOffset();
        long nextOffset();
        List<SourceRecord<T>> readFrom(long nextOffset, int limit);
    }

    static final class SnapshotSource<T> implements ReplayableSource<T> {
        private final List<SourceRecord<T>> records;

        SnapshotSource(List<SourceRecord<T>> records) {
            this.records = List.copyOf(records);
            for (int i = 0; i < this.records.size(); i++) {
                if (this.records.get(i).offset() != i) {
                    throw new IllegalArgumentException(
                        "Snapshot offsets must be contiguous from zero");
                }
            }
        }

        @Override
        public long earliestAvailableOffset() {
            return 0;
        }

        @Override
        public long nextOffset() {
            return records.size();
        }

        @Override
        public List<SourceRecord<T>> readFrom(long offset, int limit) {
            if (limit <= 0) {
                throw new IllegalArgumentException("limit must be positive");
            }
            if (offset < earliestAvailableOffset() || offset > nextOffset()) {
                throw new IllegalArgumentException("Offset outside snapshot");
            }

            int start = Math.toIntExact(offset);
            int end = start + Math.min(limit, records.size() - start);
            return List.copyOf(records.subList(start, end));
        }
    }

    static void printRange(
        ReplayableSource<String> source,
        long startOffset,
        int limit
    ) {
        for (SourceRecord<String> record :
                source.readFrom(startOffset, limit)) {
            System.out.printf(
                "offset=%d eventId=%s value=%s%n",
                record.offset(), record.eventId(), record.value());
        }
    }

    public static void main(String[] args) {
        SnapshotSource<String> source = new SnapshotSource<>(List.of(
            new SourceRecord<>(0, Instant.parse("2026-12-06T08:00:00Z"),
                "evt-100", "OrderCreated"),
            new SourceRecord<>(1, Instant.parse("2026-12-06T08:01:00Z"),
                "evt-101", "PaymentAuthorized"),
            new SourceRecord<>(2, Instant.parse("2026-12-06T08:02:00Z"),
                "evt-102", "OrderPacked")
        ));

        System.out.println("First processing:");
        printRange(source, 0, 3);

        System.out.println("Replay from offset 1:");
        printRange(source, 1, 2);

        System.out.println("Read the same snapshot again:");
        printRange(source, 0, 3);
    }
}
```

Lưu thành **ReplayableSourceDemo.java**, biên dịch bằng **javac ReplayableSourceDemo.java** và chạy **java ReplayableSourceDemo** với JDK 17 trở lên.

### 11.1. Đọc contract của ví dụ

- SourceRecord giữ offset, event time, event ID và payload.
- SnapshotSource sao chép danh sách bằng List.copyOf, nên caller không thể thêm/xóa record qua list ban đầu. Đây là bản sao bất biến ở mức cấu trúc; payload kiểu T cũng nên là immutable hoặc được defensive-copy nếu có thể bị sửa.
- readFrom trả dữ liệu từ offset được yêu cầu và giới hạn số record.
- Cùng một offset trong cùng snapshot trả cùng các record.
- earliestAvailableOffset và nextOffset cho biết phạm vi có thể đọc.

Trong ví dụ, offset là index liên tục bắt đầu từ 0. Log phân tán thực tế có thể có offset theo partition, có khoảng trống do compaction hoặc retention và không nên giả định offset là số hàng trong một list.

### 11.2. Mô hình nguồn trực tiếp không replay

Một interface cho nguồn trực tiếp có thể đơn giản như sau:

```java
import java.util.function.Consumer;

interface LiveSource<T> {
    AutoCloseable subscribe(Consumer<T> onEvent);
}
```

Interface này chỉ cho phép nhận event khi chúng được phát. Nó không cung cấp readFrom, event history hoặc offset có thể khôi phục. Nếu muốn replay, cần bổ sung durable capture ở trước consumer hoặc yêu cầu nhà cung cấp nguồn cung cấp API history.

Không nên tự thêm một biến đếm local rồi gọi nó là offset bền vững. Nếu process restart và nguồn không giữ sequence, counter có thể bắt đầu lại và không xác định được event nào đã mất.

## 12. Quy trình replay an toàn

Một quy trình replay có thể triển khai theo các bước:

### Bước 1 — Chọn mục tiêu và phạm vi

Xác định cần sửa lỗi logic, khôi phục sau crash, backfill dữ liệu mới hay tái tạo state. Ghi rõ source snapshot, partition, offset range, key và transform version.

### Bước 2 — Xác minh dữ liệu còn khả dụng

Kiểm tra retention, object version, checksum, schema và quyền truy cập. Nếu offset đã hết retention, cần archive/backfill hoặc báo rõ không thể replay từ nguồn hiện có.

### Bước 3 — Tạo run riêng và xác định output

Gắn replay run ID, transform version và output namespace. Với phép tính lại báo cáo, thường nên ghi vào bảng/version mới rồi so sánh trước khi promote.

### Bước 4 — Khôi phục state nhất quán

Nạp checkpoint trước replay boundary và đảm bảo checkpoint khớp với source offsets, operator state và output đã commit.

### Bước 5 — Chạy có giới hạn

Đặt concurrency, rate limit và queue capacity. Có thể throttle replay để không cạnh tranh toàn bộ CPU, database connection hoặc network bandwidth với luồng live.

### Bước 6 — Xử lý duplicate và side effect

Dùng event ID/idempotency key, unique constraint, transaction hoặc outbox/inbox. Tách output của replay khỏi side effect production nếu mục tiêu chỉ là rebuild.

### Bước 7 — Đối chiếu và kết thúc

So sánh record count, checksum, aggregate, missing/duplicate count và business invariant. Lưu replay manifest và checkpoint cuối để có thể kiểm toán.

## 13. Lỗi thường gặp khi thiết kế replay

**Cho rằng file path cố định đồng nghĩa snapshot cố định.** File có thể bị ghi đè; phải lưu version/checksum hoặc manifest.

**Dùng timestamp làm offset.** Timestamp có thể trùng hoặc lệch; ưu tiên sequence/offset do nguồn định nghĩa.

**Commit checkpoint trước khi output bền vững.** Crash có thể làm mất dữ liệu vì consumer đã tiến qua record.

**Cho rằng commit sau output sẽ không duplicate.** Crash giữa output và checkpoint có thể làm record được xử lý lại; sink cần idempotency/transaction.

**Replay vào production sink như một lần chạy mới.** Side effect có thể lặp. Dùng namespace/version mới hoặc cơ chế deduplication.

**Quên retention.** Consumer có thể lag vượt thời hạn lưu trữ và mất khả năng replay từ offset cần thiết.

**Chỉ lưu aggregate, bỏ raw input.** Khi logic thay đổi, không đủ dữ liệu để tính lại.

**Replay event riêng lẻ cho operator có state.** Thiếu các event trước đó có thể làm state và output sai.

**Dùng checkpoint không khớp state.** Offset và operator state phải được snapshot nhất quán.

**Replay không giới hạn tốc độ.** Backfill có thể làm quá tải sink và ảnh hưởng luồng live.

**Coi webhook redelivery là lịch sử đầy đủ.** Retry có thể hết hạn hoặc không bao phủ event bị bỏ lỡ; cần xác minh hợp đồng nguồn.

## 14. Kiểm thử khả năng phát lại

| Kịch bản | Thiết lập | Điều cần chứng minh |
|---|---|---|
| Replay cùng snapshot | Đọc cùng offset hai lần | Nội dung và thứ tự không đổi |
| Resume | Dừng sau offset N, khởi động lại | Đọc tiếp từ checkpoint đúng |
| Crash trước output | Dừng trước khi sink commit | Record được đọc lại |
| Crash sau output, trước checkpoint | Sink đã ghi, checkpoint chưa commit | Duplicate được xử lý an toàn |
| Retention expired | Yêu cầu offset cũ hơn earliest offset | Báo không khả dụng và kích hoạt archive/backfill |
| Snapshot overwritten | Thay object ở cùng path | Version/checksum phát hiện input khác |
| Partition replay | Chỉ đọc một partition | Ordering trong partition được giữ |
| Duplicate delivery | Cùng event ID đến hai lần | Sink không tạo side effect trùng |
| Poison event | Một record luôn gây lỗi | Retry có giới hạn, cách ly/DLQ |
| Replay chậm | Throttle consumer | Live traffic vẫn đạt SLA |
| Schema evolution | Replay event schema cũ | Parser/version tương thích hoặc migration rõ |
| Non-replayable loss | Mô phỏng mất kết nối trước capture | Hệ thống báo gap và không giả vờ khôi phục |

### 14.1. Invariant cần kiểm tra

- Mỗi checkpoint tham chiếu đúng source, partition, snapshot và transform version.
- Không commit tiến độ vượt qua output chưa được lưu bền vững.
- Cùng event ID không tạo side effect lặp ngoài hợp đồng.
- Replay giữ thứ tự cần thiết theo key/partition.
- Replay không đọc dữ liệu ngoài retention hoặc ngoài quyền truy cập.
- Mọi gap không thể khôi phục đều được ghi nhận.
- Replay có giới hạn tài nguyên và không làm luồng live mất capacity đã cam kết.

## 15. Bài thực hành: capture một nguồn trực tiếp để hỗ trợ replay

### Bối cảnh

Một thiết bị gửi telemetry qua socket. Thiết bị chỉ phát mẫu một lần và không có API history. Pipeline cần tính trung bình theo phút, nhưng đội vận hành muốn có thể chạy lại dữ liệu khi thay đổi thuật toán lọc nhiễu.

### Yêu cầu

Thiết kế gateway nhận telemetry, ghi dữ liệu vào durable log và cấp dữ liệu cho consumer. Envelope tối thiểu gồm:

```json
{
  "eventId": "sensor-7:sequence-1042",
  "sourceId": "sensor-7",
  "sequence": 1042,
  "eventTime": "2026-12-06T08:15:00Z",
  "schemaVersion": 2,
  "payload": {
    "temperature": 28.4
  }
}
```

### Các bước triển khai

1. Xác thực source identity và schema.
2. Giữ sequence của thiết bị để phát hiện gap/duplicate.
3. Ghi raw event hoặc canonical event vào durable log.
4. Chỉ ACK thiết bị sau khi append được xác nhận theo durability contract.
5. Consumer đọc log bằng partition/offset và ghi checkpoint.
6. Tạo replay run từ offset trước khi thay đổi thuật toán.
7. Ghi output sang namespace mới, so sánh với kết quả hiện hành.
8. Thử crash sau append nhưng trước ACK để xác minh duplicate được deduplicate.
9. Thử storage unavailable và xác định gateway backpressure hoặc báo lỗi thế nào.
10. Định nghĩa retention, archive và quyền truy cập raw telemetry.

### Tiêu chí nghiệm thu

- Event đã được ACK phải tồn tại trong durable log.
- Gap sequence của thiết bị được phát hiện và quan sát.
- Replay từ offset đã lưu trả lại cùng event trong thời hạn retention.
- Duplicate event không làm tăng số liệu hai lần ngoài chính sách.
- Crash giữa append và ACK không làm mất dữ liệu.
- Storage đầy hoặc không khả dụng có hành vi được định nghĩa.
- Replay có thể chạy bằng transform version mới mà không ghi đè output production.
- Retention và phân quyền được áp dụng cho raw/canonical data.

## 16. Checklist trước khi dựa vào replay trong production

1. **Replay contract:** nguồn có thể đọc lại từ vị trí nào và trong bao lâu?
2. **Identity:** snapshot, event ID, partition và offset có ổn định không?
3. **Immutability:** file/log version có thể thay đổi trong lúc replay không?
4. **Retention:** consumer lag và thời gian phát hiện lỗi có nằm trong retention không?
5. **Checkpoint:** offset, operator state và output commit có nhất quán không?
6. **Duplicate:** sink có idempotency, unique constraint hoặc transaction phù hợp không?
7. **Ordering:** replay có giữ thứ tự cần thiết theo key/partition không?
8. **Schema:** raw/canonical payload và transform version có được lưu không?
9. **Side effects:** replay có gửi email, thanh toán hoặc gọi dịch vụ ngoài lần nữa không?
10. **Capacity:** replay có rate limit, concurrency limit và queue hữu hạn không?
11. **Observability:** có replay run ID, offset lag, gap, duplicate và progress không?
12. **Security:** raw data có encryption, access control và retention/deletion policy không?
13. **Non-replayable gap:** khi nguồn không thể gửi lại, hệ thống báo và xử lý dữ liệu thiếu thế nào?
14. **Recovery source:** nếu log chính mất hoặc hết retention, có archive hoặc bản sao khác không?

Khả năng phát lại là thuộc tính của **dữ liệu đã được giữ lại cùng một vị trí đọc có ý nghĩa**, không chỉ là khả năng gọi lại một hàm. Snapshot bất biến và event log có offset tạo nền tảng cho replay; nguồn trực tiếp không có history cần được capture bền vững nếu dữ liệu phải khôi phục. Khi checkpoint nhất quán, sink idempotent, retention rõ ràng và replay được giới hạn tài nguyên, pipeline có thể sửa lỗi và tái tạo kết quả mà vẫn kiểm soát được duplicate, thứ tự và side effect.
