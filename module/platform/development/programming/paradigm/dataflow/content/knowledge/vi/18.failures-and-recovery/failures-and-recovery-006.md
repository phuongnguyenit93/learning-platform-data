# Nguồn phát lại, vị trí đọc và điểm khôi phục

Một pipeline dataflow phân tán cần biết không chỉ đang xử lý dữ liệu nào, mà còn phải biết **có thể đọc lại dữ liệu từ đâu sau sự cố**. Khi worker chết giữa chừng, một node restart hoặc cluster được triển khai lại, hệ thống phải khôi phục state và tiếp tục từ một vị trí nguồn phù hợp. Nếu vị trí đọc tiến quá xa so với state đã lưu, một số event sẽ bị bỏ qua. Nếu vị trí đọc lùi quá xa nhưng state không được khôi phục tương ứng, event có thể bị áp dụng hai lần.

Ba khái niệm liên kết với nhau:

- **Nguồn phát lại (replayable source):** nguồn giữ dữ liệu đủ lâu và cho phép consumer đọc lại từ một vị trí đã biết.
- **Vị trí đọc (read position/cursor/offset):** mốc xác định record tiếp theo cần đọc trong nguồn.
- **Điểm khôi phục (recovery point/checkpoint):** snapshot nhất quán của vị trí nguồn cùng state và tiến độ xử lý cần thiết để tiếp tục computation.

Một checkpoint hữu ích phải mô tả được một ranh giới nhất quán: state trong snapshot phản ánh chính xác những input đã được áp dụng trước ranh giới đó. Khi phục hồi, source position phải dẫn tới phần input tiếp theo tương ứng với state này.

Bài học thuộc chương **Lỗi và khôi phục** của module DATAFLOW_PROGRAMMING. Trọng tâm là hiểu khả năng replay của các loại nguồn, quản lý offset/cursor, tạo checkpoint nhất quán, khôi phục nhiều partition và phối hợp source với sink để tránh mất hoặc nhân đôi kết quả.

## 1. Vì sao nguồn phát lại và checkpoint phải đi cùng nhau?

Giả sử một pipeline đọc event thanh toán, cộng tổng theo tài khoản và ghi kết quả xuống sink.

~~~mermaid
flowchart LR
    S["Replayable source"] --> P["Dataflow operators"]
    P --> ST["Operator state"]
    P --> O["Sink"]
    S --> CP["Checkpoint"]
    ST --> CP
    O --> CP
    CP --> R["Recovery"]
    R --> S
~~~

Nếu worker xử lý xong event E10, cập nhật tổng trong state rồi crash trước khi ghi checkpoint, hệ thống không thể chỉ đoán vị trí tiếp theo. Nó cần biết state durable gần nhất phản ánh đến event nào.

Có hai trường hợp:
- State snapshot phản ánh E10 nhưng source position lại trỏ về E10: replay E10 có thể cộng tiền lần nữa.
- Source position đã tiến qua E10 nhưng state snapshot chỉ phản ánh đến E9: recovery bỏ qua E10 và làm mất dữ liệu.

Do đó, vị trí đọc và state phải được lưu trong cùng một checkpoint logic hoặc một giao thức commit bảo đảm chúng tương ứng.

## 2. Nguồn phát lại là gì?

Một source có khả năng replay cho phép consumer yêu cầu đọc lại dữ liệu từ một cursor, offset, sequence hoặc vị trí đã lưu.

| Loại nguồn | Vị trí đọc thường gặp | Khả năng replay |
|---|---|---|
| Partitioned event log | Partition + offset | Đọc lại trong thời hạn retention và theo chính sách compaction |
| File tuần tự | File identity + byte/record offset | Đọc lại nếu file còn nguyên và không bị thay thế |
| Object storage | Object version + row/block cursor | Đọc lại nếu object/version còn tồn tại |
| Database CDC | LSN/binlog position/SCN hoặc token tương đương | Đọc lại trong thời hạn lưu transaction log |
| API phân trang | Continuation token/page cursor | Phụ thuộc API có giữ snapshot và token còn hiệu lực |
| Message queue không lưu bền | Queue delivery state | Có thể không replay được sau khi message đã ACK hoặc bị xóa |
| Socket/live feed | Connection/session sequence | Thường cần buffer hoặc durable log bên ngoài để replay |

Không phải mọi source đều replay được. Một API chỉ trả dữ liệu mới tại thời điểm gọi có thể không cho phép quay lại. Một file bị ghi đè tại cùng path không còn là cùng một nguồn dù tên file giống nhau. Một CDC log có thể xóa LSN cũ sau khi retention hết hạn.

Khi thiết kế recovery, cần xác định:
- Source giữ dữ liệu bao lâu.
- Cursor có ổn định qua restart không.
- Có thể đọc lại cùng một record hay không.
- Dữ liệu có thể bị compact, mutate hoặc xóa không.
- Có thể đọc một snapshot nhất quán tại vị trí đã lưu không.
- Điều gì xảy ra nếu cursor đã hết hạn.

## 3. Read position: offset không phải lúc nào cũng có cùng ngữ nghĩa

Một vị trí đọc có thể là:
- Offset của record cuối cùng đã xử lý.
- Offset của record tiếp theo cần đọc.
- Byte position tiếp theo trong file.
- Sequence number.
- Database log sequence number.
- Continuation token do API cấp.
- Tập vị trí cho nhiều partition hoặc source split.

Cần ghi rõ quy ước. Trong bài này, ví dụ dùng **next offset**: giá trị 12 nghĩa là record có offset 12 là record tiếp theo cần đọc.

Một số broker đánh offset từ 0, một số API trả cursor opaque không thể cộng/trừ. Không được mặc định mọi offset đều là số nguyên có thể tăng một đơn vị.

~~~text
lastProcessedOffset = 11
nextOffset          = 12
~~~

Nếu checkpoint lưu last processed offset, khi restore có thể cần seek tới offset đó rồi bỏ qua record đã xử lý, hoặc seek tới offset kế tiếp. Nếu checkpoint lưu next offset, restore thường seek thẳng tới vị trí đó. Cả hai cách đều có thể đúng nếu semantics nhất quán.

### 3.1. Vị trí đọc phải gắn với identity của nguồn

Offset 120 chỉ có ý nghĩa trong một partition/log cụ thể. Nó không đủ nếu thiếu source identity và partition identity.

Một checkpoint source position có thể được biểu diễn:

~~~json
{
  "sourceId": "payments-log",
  "topic": "payments",
  "partition": 3,
  "nextOffset": 120,
  "sourceEpoch": "log-generation-8"
}
~~~

Source epoch/version giúp phát hiện trường hợp log được tạo lại, file bị thay thế hoặc cursor thuộc một generation cũ. Với API opaque token, hãy lưu token nguyên vẹn cùng source/version metadata thay vì tự diễn giải token.

## 4. Một partition hay nhiều partition?

Trong hệ phân tán, source thường được chia thành nhiều partition hoặc split. Mỗi partition có vị trí đọc riêng.

~~~mermaid
flowchart TD
    S["Partitioned source"] --> P0["Partition 0<br/>next offset 120"]
    S --> P1["Partition 1<br/>next offset 88"]
    S --> P2["Partition 2<br/>next offset 205"]
    P0 --> C["Checkpoint source positions"]
    P1 --> C
    P2 --> C
    C --> R["Restore each partition"]
~~~

Checkpoint không nên chỉ lưu một con số offset toàn cục nếu source có nhiều partition độc lập. Nó thường cần một map:

~~~text
sourcePosition = {
  partition-0: nextOffset 120,
  partition-1: nextOffset 88,
  partition-2: nextOffset 205
}
~~~

Offset 120 ở partition 0 không nhất thiết xảy ra trước offset 88 ở partition 1. Không thể so sánh các offset thuộc hai log độc lập để tạo global order. Chúng tạo thành một vector vị trí đọc, không phải một scalar toàn cục.

Nếu một split được chia hoặc gộp khi rebalance, source connector cần quy tắc ánh xạ vị trí cũ sang split mới. Việc thay đổi partition count hoặc source topology phải được ghi nhận trong checkpoint metadata.

## 5. Checkpoint là snapshot của một computation, không chỉ là offset

Một checkpoint đầy đủ có thể bao gồm:
- Vị trí đọc của từng source partition/split.
- State của từng operator, keyed state và window state.
- Watermark, timer và trigger state.
- Version/schema của state.
- Tiến độ hoặc transaction metadata của sink.
- Topology/operator identity và metadata phục hồi.
- Buffer/in-flight data nếu dùng snapshot mode có lưu dữ liệu đang truyền.

~~~mermaid
flowchart TD
    subgraph Sources
      S1["Source A positions"]
      S2["Source B positions"]
    end
    subgraph Operators
      O1["Operator 1 state"]
      O2["Operator 2 state"]
      W["Watermark / timers"]
    end
    K["Checkpoint coordinator"]
    S1 --> K
    S2 --> K
    O1 --> K
    O2 --> K
    W --> K
    K --> CP["Durable checkpoint"]
~~~

Nếu chỉ lưu offset mà không lưu state, hệ thống có thể phải replay từ đầu hoặc một mốc xa hơn và dựng lại state. Nếu chỉ lưu state mà không lưu source position tương ứng, recovery không biết nên tiếp tục từ đâu.

Checkpoint cũng cần nhận diện graph/operator version. Nếu code mới đổi semantics hoặc state schema, restore cần compatibility hoặc migration rõ ràng.

## 6. Consistent cut: state và source position phải phản ánh cùng ranh giới

Một distributed dataflow có nhiều operator chạy đồng thời. Khi checkpoint bắt đầu, một số record có thể đang nằm trên network channel hoặc queue giữa các operator.

Một **consistent cut** là snapshot không tạo ra trạng thái mâu thuẫn với quan hệ nhân quả của các message. Ví dụ, snapshot không thể ghi nhận downstream đã áp dụng một message nhưng lại ghi upstream như thể message đó chưa được phát mà không lưu message đang bay tương ứng.

Cách đơn giản để hình dung:
- Source position cho biết input nào đã được đưa qua ranh giới checkpoint.
- Operator state phản ánh đúng các input trước ranh giới đó.
- Message đã phát nhưng chưa được downstream xử lý phải được xử lý theo quy tắc snapshot của engine.
- Sink commit phải tương ứng với checkpoint được xác nhận.

Nếu mỗi operator tự ghi state và source tự ghi offset vào thời điểm tùy ý, các snapshot có thể không khớp nhau.

## 7. Checkpoint barrier và alignment

Nhiều stream engine dùng barrier hoặc marker để tạo ranh giới checkpoint. Source chèn barrier sau một vị trí input; barrier đi theo dataflow graph và được operator chuyển tiếp sau khi đã xử lý dữ liệu trước barrier.

Với operator có nhiều input, **aligned checkpoint** thường đợi barrier từ tất cả input trước khi snapshot state; trong lúc chờ, một số input có thể bị tạm dừng hoặc buffer.

~~~mermaid
flowchart LR
    A["Input A"] --> BA["Barrier A"]
    B["Input B"] --> BB["Barrier B"]
    BA --> W["Two-input operator"]
    BB --> W
    W --> CP["Snapshot state"]
~~~

Alignment giúp xác định ranh giới nhất quán, nhưng có thể làm tăng thời gian checkpoint khi một input bị chậm hoặc backpressure.

Một số engine hỗ trợ **unaligned checkpoint** bằng cách snapshot cả in-flight buffers để giảm thời gian chờ barrier alignment. Đổi lại, checkpoint có thể lớn hơn vì chứa dữ liệu đang nằm trong channel/queue.

Cơ chế chính xác phụ thuộc engine. Điều cần kiểm tra là checkpoint có bao gồm in-flight data không và source positions được chốt ở ranh giới nào.

## 8. Checkpoint barrier không phải một event nghiệp vụ

Barrier là control marker của runtime. Nó không phải record thanh toán, đơn hàng hay event domain. Operator phải xử lý barrier theo giao thức checkpoint, không đưa nó vào aggregate nghiệp vụ.

Nếu một node tự lọc hoặc reorder barrier sai cách, checkpoint có thể không hoàn tất hoặc state có thể không nhất quán. Custom operator cần tuân theo API checkpoint của framework thay vì coi barrier như message thông thường.

Tương tự, watermark và barrier có vai trò khác nhau:
- Watermark biểu thị tiến độ event time.
- Checkpoint barrier xác định ranh giới snapshot của computation.
- Source offset biểu thị vị trí trong log/source.
- ACK/commit biểu thị một mốc xác nhận theo giao thức nguồn hoặc sink.

Không thay thế lẫn nhau.

## 9. Chu kỳ checkpoint và điểm khôi phục

Một hệ thống thường tạo checkpoint định kỳ. Nếu checkpoint thành công gần nhất là C10, worker crash sau đó, recovery thường quay về C10 rồi replay input kể từ vị trí source đã lưu tại C10.

~~~mermaid
flowchart LR
    C9["Checkpoint C9"] --> E["Process more events"]
    E --> C10["Checkpoint C10"]
    C10 --> X["Crash"]
    X --> R["Restore C10"]
    R --> P["Replay from saved positions"]
    P --> C11["Next checkpoint C11"]
~~~

Khoảng cách giữa các checkpoint ảnh hưởng:
- Lượng input phải replay sau crash.
- Chi phí snapshot và storage.
- Thời gian recovery.
- Mức độ mất tiến độ chưa checkpoint.
- Áp lực lên source retention.

Checkpoint quá thường xuyên làm tăng I/O, serialization và coordination overhead. Checkpoint quá thưa làm tăng lượng replay và thời gian khôi phục. Chọn interval theo throughput, state size, source retention và recovery objective.

## 10. Recovery sequence: phục hồi theo đúng thứ tự

Một quy trình recovery điển hình:

1. Phát hiện task/worker/job thất bại.
2. Chọn checkpoint hoàn tất gần nhất còn hợp lệ.
3. Khôi phục topology và mapping operator/partition.
4. Restore operator state, timers, watermark và metadata.
5. Khôi phục source positions cho từng split.
6. Khôi phục hoặc hoàn tất giao dịch sink liên quan tới checkpoint.
7. Khởi động source từ next position đã lưu.
8. Replay dữ liệu sau checkpoint.
9. Tiếp tục tạo checkpoint mới và theo dõi tiến độ.

Không nên cho source chạy tiếp từ vị trí hiện tại của broker trong khi operator state đã restore từ checkpoint cũ. Làm vậy có thể bỏ qua đoạn input giữa checkpoint và vị trí hiện tại.

Cũng không nên replay từ đầu vào state mới nhất mà không reset/restore state. Điều này có thể cộng lại toàn bộ lịch sử vào state đã chứa kết quả trước đó.

## 11. Offset commit ở source và checkpoint offset của engine

Một số source có khái niệm commit offset bên ngoài, ví dụ consumer group offset. Nhưng trong một stream engine, offset được lưu trong checkpoint có thể là nguồn sự thật cho recovery.

Cần phân biệt:
- **Fetched position:** source đã đọc tới đâu.
- **Processed position:** operator đã xử lý tới đâu.
- **Checkpointed position:** vị trí được lưu trong checkpoint hoàn tất.
- **Externally committed position:** vị trí đã được ghi vào metadata bên ngoài source.

Không được commit externally committed position vượt qua state/checkpoint bền vững nếu recovery dựa vào external offset đó; nếu crash, source có thể không phát lại phần input mà state chưa lưu.

Một framework có thể quản lý offset trong checkpoint và không cần commit consumer offset theo cùng cách của một consumer thủ công. Hãy theo semantics connector, không tự thêm commit logic ngoài framework.

## 12. Replay từ đầu, từ checkpoint hay từ vị trí tùy chọn?

Các chiến lược thường gặp:

| Chiến lược | Điểm bắt đầu | Mục đích |
|---|---|---|
| **Restore latest checkpoint** | Checkpoint hoàn tất gần nhất | Recovery sau lỗi |
| **Restore named savepoint** | Snapshot do operator chọn | Upgrade, rollback hoặc fork job |
| **Replay from beginning** | Vị trí đầu tiên còn lưu | Rebuild state hoặc kiểm tra logic |
| **Replay from timestamp** | Vị trí tương ứng timestamp nếu source hỗ trợ | Phân tích một khoảng dữ liệu |
| **Replay from explicit offset** | Cursor do operator chỉ định | Debug hoặc backfill có kiểm soát |
| **Start from latest** | Cuối log tại thời điểm khởi chạy | Bắt đầu nhận dữ liệu mới, bỏ qua lịch sử theo chủ đích |

Replay từ đầu không có nghĩa source còn giữ toàn bộ lịch sử. Retention, compaction, file deletion hoặc CDC log cleanup có thể làm vị trí đầu tiên không còn tồn tại.

Khi chạy backfill song song với job live, cần tách output namespace/version hoặc có cơ chế merge và deduplicate. Nếu cả hai job cùng ghi vào sink nghiệp vụ, có thể tạo duplicate hoặc ghi đè kết quả không đúng.

## 13. Retention của source giới hạn khả năng recovery

Checkpoint chỉ hữu ích nếu source còn giữ dữ liệu cần replay, hoặc hệ thống có một bản sao durable khác.

Giả sử checkpoint C10 được tạo lúc 10:00. Job lỗi lúc 15:00 nhưng source chỉ giữ log trong 3 giờ. Nếu recovery cần replay từ 09:55, vị trí đó đã bị xóa. Khi đó:
- Có thể không thể restore từ C10 theo đường replay thông thường.
- Cần một checkpoint mới hơn còn nằm trong retention.
- Có thể rebuild từ archive/backup nếu có.
- Có thể cần khởi tạo state mới và chạy backfill từ một nguồn lịch sử khác.
- Nếu không còn dữ liệu tương ứng, cần xác định rõ khoảng dữ liệu không thể khôi phục.

Retention nên lớn hơn tổng thời gian có thể cần cho outage, phát hiện, xử lý sự cố, restore và replay, có thêm biên dự phòng. Với CDC, cần phối hợp retention của transaction log với lịch checkpoint và thời gian bảo trì.

Không được giả định offset cũ luôn tồn tại chỉ vì checkpoint file vẫn còn.

## 14. Compaction và log không còn giữ mọi record

Một log có thể dùng compaction để giữ giá trị mới nhất theo key thay vì toàn bộ lịch sử. Khi đó, replay từ offset cũ có thể không trả lại đúng chuỗi record ban đầu.

Compaction phù hợp để tái tạo trạng thái hiện tại theo key trong một số mô hình, nhưng không thay thế event history nếu cần audit hoặc replay mọi chuyển đổi. Cần phân biệt:
- Append-only event log: giữ các event theo retention.
- Compacted changelog: có thể bỏ record cũ khi đã có record mới cho cùng key.
- Snapshot + changelog: dựng state từ snapshot rồi áp dụng log tiếp theo.
- Archive: giữ lịch sử lâu dài ở storage khác.

Một source connector cần biết semantics của log và loại replay được hỗ trợ. Nếu yêu cầu tái tạo chính xác mọi side effect, compacted topic có thể không đủ.

## 15. Nhiều source: checkpoint là vector của các vị trí

Một job có thể đọc payment log, customer CDC và exchange-rate feed. Không có một offset duy nhất đại diện cho tất cả.

~~~text
checkpoint = {
  paymentPartition0: nextOffset 120,
  paymentPartition1: nextOffset 88,
  customerCdc: LSN 0/16B6C50,
  rateFeed: sequence 9021,
  operatorState: ...,
  watermarks: ...
}
~~~

Các vị trí này tạo thành một vector tiến độ. Một checkpoint nhất quán phải bảo đảm state được tính từ đúng prefix của từng nguồn theo ranh giới snapshot.

Nếu các nguồn có quan hệ nghiệp vụ với nhau, có thể cần coordinated snapshot hoặc transaction boundary chung. Ví dụ payment event tham chiếu customer version; nếu snapshot payment ở thời điểm mới hơn nhưng customer CDC ở thời điểm cũ hơn, phép join có thể thấy một tổ hợp dữ liệu chưa từng tồn tại cùng lúc.

Không phải lúc nào các source cũng hỗ trợ một global snapshot. Khi không có, cần xác định semantics: eventual consistency, versioned join, event-time alignment hoặc một nguồn làm authority.

## 16. Database CDC: snapshot và log position phải nối liền

Một connector CDC thường khởi đầu bằng snapshot các row hiện tại rồi tiếp tục đọc transaction log. Ranh giới giữa snapshot và log phải nhất quán để không bỏ sót hoặc nhân đôi thay đổi.

Một quy trình khái niệm:
1. Xác định database log position/LSN làm mốc.
2. Đọc snapshot tương ứng với mốc đó theo semantics của database.
3. Phát các thay đổi từ log sau mốc snapshot.
4. Duy trì source position trong checkpoint.
5. Khi recovery, khôi phục snapshot/state và tiếp tục log từ vị trí đã lưu.

Nếu snapshot đọc row ở thời điểm khác với log boundary mà không có giao thức nối chính xác, một transaction có thể bị thiếu hoặc xuất hiện hai lần.

CDC connector cần tuân theo cơ chế snapshot/stream của database cụ thể. Không tự lấy timestamp của row rồi suy ra LSN.

## 17. Replay có thể tạo duplicate: source position chưa đủ bảo đảm exactly-once

Replay có chủ đích nghĩa là một số input có thể được xử lý lại. Nếu sink đã nhận output trước khi checkpoint được xác nhận, recovery có thể phát lại output tương ứng.

Ví dụ:
1. Operator xử lý E5.
2. Sink ghi output O5 thành công.
3. Worker crash trước khi checkpoint chứa vị trí sau E5 hoàn tất.
4. Recovery restore checkpoint cũ và đọc lại E5.
5. Sink có thể nhận O5 lần thứ hai.

Để đạt end-to-end exactly-once, cần phối hợp source, state và sink. Các hướng phổ biến:
- Transactional sink gắn commit với checkpoint.
- Two-phase commit: prepare trước, commit khi checkpoint được xác nhận.
- Idempotent upsert theo key/version hoặc event ID.
- Dedup state được checkpoint cùng computation.
- Transactional outbox/inbox cho side effect bên ngoài.

Checkpoint của engine không tự biến một API gửi email, gọi HTTP hoặc ghi database tùy ý thành exactly-once.

## 18. At-least-once, at-most-once và exactly-once trong recovery

| Guarantee | Hành vi khi lỗi | Điều kiện/đánh đổi |
|---|---|---|
| **At-most-once** | Không phát lại input đã xác nhận; có thể mất output nếu commit sớm | Latency thấp hơn nhưng có nguy cơ mất dữ liệu |
| **At-least-once** | Replay input chưa được checkpoint/ack chắc chắn; có thể lặp output | Consumer/sink cần idempotency hoặc dedup |
| **Exactly-once** | Mỗi effect logic được commit một lần trong phạm vi guarantee | Cần transaction hoặc idempotent state/sink protocol và recovery đúng |

Cần nói rõ exactly-once áp dụng ở đâu:
- Source record được đọc một lần về mặt state transition?
- Operator state được cập nhật một lần?
- Sink transaction được commit một lần?
- External side effect được thực hiện một lần?

Một engine có thể cung cấp exactly-once state processing nhưng sink tự viết không tham gia transaction vẫn có duplicate. Hãy mô tả guarantee theo ranh giới thực tế, không chỉ dùng nhãn chung.

## 19. Replay phải có tính tái lập hoặc được kiểm soát

Nếu computation dùng random, wall clock, gọi service ngoài hoặc đọc cấu hình mutable, replay cùng event có thể tạo kết quả khác.

Ví dụ:
- Giá chuyển đổi tiền tệ được lấy từ API hiện tại thay vì version tại event time.
- Công thức dùng thời điểm chạy lại thay vì timestamp nguồn.
- Random ID được sinh lại sau crash.
- Một lookup database đã thay đổi kể từ lần xử lý đầu.

Để replay đáng tin:
- Ghi timestamp và version cần thiết vào event.
- Version hóa cấu hình/model/reference data.
- Tách pure transformation khỏi side effect.
- Ghi seed/random value nếu kết quả phải tái lập.
- Dùng event ID/idempotency key ổn định.
- Nếu cần, lưu input snapshot hoặc output quyết định quan trọng.

Replay deterministic không có nghĩa mọi nguồn bên ngoài bất biến; nó có nghĩa các dependency của phép tính được cố định hoặc version hóa đủ để tái tạo kết quả.

## 20. Poison event và vị trí đọc bị kẹt

Một record lỗi liên tục có thể khiến consumer không tiến được qua offset đó. Đây là poison event.

Các cách xử lý:
- Retry có giới hạn và backoff.
- Cách ly record vào dead-letter queue (DLQ) kèm source position, error và payload/reference.
- Tạm dừng partition để điều tra.
- Skip có kiểm soát sau khi ghi nhận quyết định và bảo đảm nghiệp vụ chấp nhận mất record.
- Sửa dữ liệu rồi replay lại từ vị trí phù hợp.

Không nên âm thầm tăng offset để bỏ qua poison event. Nếu skip, cần audit record, metric và chính sách reconciliation. Nếu một partition bị pause, các key khác trong partition có thể bị head-of-line blocking; cân nhắc partitioning và quarantine.

## 21. Watermark, timer và state thời gian cũng phải được khôi phục

Một stream operator có thể giữ window state, event-time timer, processing-time timer và watermark. Khôi phục chỉ aggregate value mà bỏ watermark/timer có thể làm trigger fire lại, fire thiếu hoặc finalization sai.

Checkpoint của time-aware operator có thể cần:
- Current watermark theo input/partition.
- Timer registration và timestamp.
- Window state và allowed-lateness metadata.
- Trigger state như count hoặc cờ đã on-time fire.
- Idle partition metadata.
- Version/sequence để phân biệt late event và duplicate.

Nếu timer dựa trên processing time, cần quy tắc khi downtime: timer được xem là đã quá hạn và fire ngay sau restore, hay được tính lại theo thời gian còn lại? Với event-time timer, watermark được khôi phục theo checkpoint và tiếp tục tiến khi source replay.

## 22. Savepoint, checkpoint và backup khác nhau

| Khái niệm | Mục đích | Vòng đời |
|---|---|---|
| **Checkpoint** | Recovery tự động từ lỗi | Thường do runtime quản lý và có thể tự dọn |
| **Savepoint** | Snapshot có chủ đích cho upgrade, migrate hoặc fork job | Thường được giữ theo chính sách operator |
| **Backup/archive** | Bảo vệ dữ liệu lâu dài hoặc disaster recovery | Theo retention/backup policy |
| **Cache** | Tăng tốc computation | Có thể tái tạo và eviction nếu an toàn |

Một savepoint có thể được dùng làm điểm khởi động job mới, nhưng cần compatibility với operator identity và state schema. Backup không nhất thiết chứa source positions hoặc metadata đủ để khôi phục computation trực tiếp. Hãy biết chính xác artifact nào có thể restore và từ phiên bản runtime nào.

## 23. Ví dụ Java 17: checkpoint next offset cùng aggregate state

Ví dụ sau mô phỏng một append-only source log và một operator cộng tổng theo tài khoản. Checkpoint lưu cả next offset và aggregate state. Worker xử lý thêm một event rồi giả lập crash trước checkpoint tiếp theo. Khi restore, worker khôi phục state cùng next offset từ checkpoint cũ và replay phần input sau checkpoint.

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class ReplayCheckpointDemo {
    record Event(String id, String account, long amount) {}

    record Checkpoint(
            int nextOffset,
            Map<String, Long> totals) {}

    static final class Worker {
        private int nextOffset;
        private final Map<String, Long> totals = new HashMap<>();

        void restore(Checkpoint checkpoint) {
            nextOffset = checkpoint.nextOffset();
            totals.clear();
            totals.putAll(checkpoint.totals());
        }

        void processUntil(List<Event> log, int exclusiveEnd) {
            while (nextOffset < exclusiveEnd && nextOffset < log.size()) {
                Event event = log.get(nextOffset);

                totals.merge(
                        event.account(),
                        event.amount(),
                        Math::addExact
                );

                System.out.println(
                        "apply offset=" + nextOffset
                                + " event=" + event.id());

                // nextOffset luôn trỏ tới record tiếp theo cần đọc.
                nextOffset++;
            }
        }

        Checkpoint snapshot() {
            return new Checkpoint(
                    nextOffset,
                    Map.copyOf(totals)
            );
        }

        Map<String, Long> totals() {
            return Map.copyOf(totals);
        }

        int nextOffset() {
            return nextOffset;
        }
    }

    public static void main(String[] args) {
        List<Event> durableLog = List.of(
                new Event("E0", "AC-7", 100),
                new Event("E1", "AC-7", 50),
                new Event("E2", "AC-8", 30),
                new Event("E3", "AC-7", -20)
        );

        Worker firstRun = new Worker();

        // Xử lý E0 và E1, sau đó checkpoint.
        firstRun.processUntil(durableLog, 2);
        Checkpoint checkpoint = firstRun.snapshot();

        System.out.println("checkpoint nextOffset="
                + checkpoint.nextOffset()
                + " state=" + checkpoint.totals());

        // E2 được xử lý nhưng worker crash trước checkpoint kế tiếp.
        firstRun.processUntil(durableLog, 3);
        System.out.println("before crash state=" + firstRun.totals());

        // Worker mới restore checkpoint đã commit.
        Worker recovered = new Worker();
        recovered.restore(checkpoint);

        System.out.println("restored nextOffset="
                + recovered.nextOffset()
                + " state=" + recovered.totals());

        // Replay từ nextOffset=2, sau đó tiếp tục tới cuối log.
        recovered.processUntil(durableLog, durableLog.size());

        System.out.println("recovered final state=" + recovered.totals());
        System.out.println("nextOffset=" + recovered.nextOffset());
    }
}
~~~

Lưu thành **ReplayCheckpointDemo.java**, biên dịch bằng **javac ReplayCheckpointDemo.java** rồi chạy **java ReplayCheckpointDemo** (Java 17 trở lên). Output dự kiến:

~~~text
apply offset=0 event=E0
apply offset=1 event=E1
checkpoint nextOffset=2 state={AC-7=150}
apply offset=2 event=E2
before crash state={AC-7=150, AC-8=30}
restored nextOffset=2 state={AC-7=150}
apply offset=2 event=E2
apply offset=3 event=E3
recovered final state={AC-7=130, AC-8=30}
nextOffset=4
~~~

**Cách đọc ví dụ:**
- Checkpoint được tạo sau E1; state có AC-7 = 150 và nextOffset = 2.
- Lần chạy đầu áp dụng E2 nhưng crash trước checkpoint tiếp theo.
- Worker mới restore snapshot cũ nên state chưa chứa E2 và nextOffset vẫn là 2.
- E2 được replay đúng một lần vào state đã restore, sau đó E3 được xử lý.
- Kết quả cuối AC-7 = 130 và AC-8 = 30.

**Giới hạn:** ví dụ mô phỏng một source log duy nhất, một worker và snapshot trong memory. Nó không mô phỏng broker retention, checkpoint barrier, concurrent channel, transaction sink hoặc crash trong lúc ghi checkpoint. Trong hệ thống thật, checkpoint phải được ghi bền vững và publish như một đơn vị hoàn tất; không được restore một nửa state và một nửa offset.

Nếu sink đã nhận side effect từ E2 trước crash, replay E2 có thể tạo side effect lặp. Ví dụ chỉ bảo đảm aggregate state được khôi phục nhất quán trong bộ nhớ; sink production cần transaction hoặc idempotency.

## 24. Kiểm thử replay và recovery

Một test recovery tốt cần cố ý tạo lỗi ở nhiều ranh giới:

1. Crash trước khi xử lý record.
2. Crash sau khi đọc nhưng trước khi cập nhật operator state.
3. Crash sau khi cập nhật state nhưng trước khi snapshot.
4. Crash trong lúc checkpoint đang ghi.
5. Crash sau khi checkpoint hoàn tất nhưng trước khi source external offset được commit.
6. Crash sau khi sink ghi output nhưng trước khi checkpoint được xác nhận.
7. Restore khi source retention đã gần hết.
8. Restore với một partition không còn owner cũ.
9. Restore sau khi topology hoặc schema thay đổi.
10. Replay poison event và xác nhận DLQ/skip policy.
11. Replay event có timestamp cũ và kiểm tra watermark/timer.
12. Kiểm tra output cuối không mất hoặc nhân đôi theo guarantee đã công bố.

So sánh:
- Tổng số input được source phát.
- Vị trí source checkpointed.
- Số event operator đã áp dụng.
- State sau restore.
- Output sink đã commit.
- Duplicate/retry count.
- Thời gian recovery và lượng dữ liệu replay.

## 25. Quan sát checkpoint và khả năng replay

Các metric nên theo dõi:

| Metric | Ý nghĩa |
|---|---|
| Checkpoint duration | Thời gian tạo snapshot |
| Checkpoint size | Dung lượng state/metadata đã lưu |
| Checkpoint success/failure | Tình trạng snapshot |
| Time since last completed checkpoint | Tuổi điểm khôi phục gần nhất |
| Source lag | Khoảng cách giữa source head và vị trí xử lý |
| Replay distance | Số record/byte cần đọc lại sau recovery |
| Replay throughput | Tốc độ dựng lại state |
| Recovery duration | Thời gian từ restart đến trạng thái hoạt động |
| Offset expired count | Số lần cursor không còn trong retention |
| Alignment time | Thời gian chờ barrier ở multi-input operator |
| In-flight bytes | Dữ liệu đang nằm trong channel/queue |
| Sink transaction status | Transaction đã prepare/commit/abort |
| Duplicate/retry count | Dấu hiệu replay hoặc delivery lặp |
| DLQ/poison event count | Record chặn tiến độ |

Cảnh báo khi thời gian từ checkpoint thành công gần nhất tiến gần source retention horizon. Nếu source chỉ giữ 24 giờ mà checkpoint gần nhất đã cũ 20 giờ, một outage kéo dài có thể khiến recovery không còn replay được dữ liệu.

## 26. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ checkpoint offset, không checkpoint state | State không khớp input đã đọc | Snapshot source position cùng operator state |
| Chỉ checkpoint state, không lưu source position | Không biết replay từ đâu | Lưu cursor cho từng source split |
| Nhầm last processed với next offset | Bỏ sót hoặc xử lý lặp record biên | Ghi rõ semantics cursor |
| Commit source offset trước checkpoint bền vững | Crash có thể làm mất input chưa được lưu state | Commit theo checkpoint protocol |
| Restore state cũ nhưng đọc source latest | Bỏ qua dữ liệu sau checkpoint | Seek về source positions trong checkpoint |
| Replay vào state chưa restore/reset | Aggregate bị cộng lặp | Restore consistent snapshot trước replay |
| Giả định offset luôn tồn tại | Recovery thất bại sau retention | Thiết kế retention, archive và fallback |
| Coi offset giữa partition là global order | Tạo thứ tự sai | Lưu vector position theo partition |
| Bỏ in-flight data khỏi snapshot không đúng cách | Mất hoặc lặp message giữa operator | Dùng checkpoint alignment/protocol của engine |
| Coi checkpoint là exactly-once cho mọi sink | Side effect bên ngoài bị lặp | Transactional sink hoặc idempotency |
| Không lưu watermark/timer | Window finalization và trigger sai sau restore | Checkpoint time-related state |
| Bỏ qua source generation/schema | Cursor hoặc state không còn tương thích | Version hóa source và snapshot |
| Skip poison event không audit | Mất dữ liệu âm thầm | DLQ, reason, source position và reconciliation |
| Backfill cùng live job vào một sink không phối hợp | Duplicate hoặc overwrite | Tách namespace/version và merge có kiểm soát |

## 27. Quy trình thiết kế nguồn phát lại và điểm khôi phục

Trước khi đưa pipeline vào production, hãy xác định:

1. **Source contract:** nguồn có replay được không, retention bao lâu, cursor có ổn định không?
2. **Cursor semantics:** lưu last processed hay next to read; cursor có opaque/versioned không?
3. **Partition map:** mỗi split có vị trí riêng nào; rebalance ánh xạ ra sao?
4. **Checkpoint contents:** source positions, operator state, timers, watermarks, topology và sink metadata nào cần lưu?
5. **Consistency protocol:** barrier/alignment hoặc snapshot protocol tạo consistent cut thế nào?
6. **Checkpoint cadence:** interval, timeout, concurrency và retention snapshot là gì?
7. **Commit protocol:** source offset và sink transaction được commit tại mốc nào?
8. **Recovery sequence:** restore state, source, timers và sink theo thứ tự nào?
9. **Replay horizon:** nguồn còn giữ dữ liệu đủ lâu cho outage/recovery/backfill không?
10. **Data mutation:** compaction, file replacement hoặc CDC cleanup ảnh hưởng replay ra sao?
11. **Determinism:** input/config/model/time/random có version để replay không?
12. **Failure policy:** poison event, expired cursor và partial checkpoint được xử lý thế nào?
13. **Observability:** replay distance, checkpoint age, source lag và recovery duration được cảnh báo ra sao?
14. **Testing:** đã thử crash tại các ranh giới read/state/sink/checkpoint chưa?

Một điểm khôi phục đáng tin không chỉ là một offset. Nó là hợp đồng giữa source, operator state, runtime topology và sink commit.

### Ghi nhớ

**Nguồn phát lại cho phép đọc lại input; read position xác định record tiếp theo; checkpoint ghép vị trí đó với state tại cùng một ranh giới nhất quán.** Trong hệ nhiều partition, lưu vector offset riêng cho từng split. Khi recovery, restore state và metadata trước rồi replay từ next position đã checkpoint. Retention của source phải đủ dài, còn sink cần transaction hoặc idempotency để replay không tạo side effect lặp. Checkpoint giúp khôi phục computation; nó không tự bảo đảm exactly-once cho mọi hệ thống bên ngoài.
