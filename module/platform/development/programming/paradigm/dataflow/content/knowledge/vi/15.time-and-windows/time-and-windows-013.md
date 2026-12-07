# Ảnh hưởng của nguồn nhàn rỗi hoặc chậm đến tiến độ toàn đồ thị

## 1. Vì sao một nguồn chậm có thể giữ cả graph lại?

Trong **Dataflow Programming**, nhiều nhánh có thể xử lý độc lập rồi gặp nhau tại một phép join, phép tổng hợp hoặc operator cửa sổ. Một nhánh có thể nhận dữ liệu liên tục, trong khi nhánh khác phát rất ít event hoặc tạm thời không phát event nào. Dù worker của nhánh thứ nhất vẫn xử lý tốt, phần graph phía sau điểm hợp nhất có thể phải chờ nhánh còn lại.

Ví dụ một pipeline phân tích giao dịch nhận hai luồng: event thanh toán và event vận chuyển. Luồng thanh toán đang phát dữ liệu đến 10:15, nhưng luồng vận chuyển mới xác nhận tiến độ đến 10:02. Nếu phép tổng hợp cần cả hai luồng và dùng event time, hệ thống không thể mặc nhiên kết luận rằng khoảng thời gian sau 10:02 đã hoàn tất. Một event vận chuyển đến muộn có thể vẫn thuộc cửa sổ đang chờ đóng.

Một nguồn **nhàn rỗi (idle)** không phát record trong một khoảng thời gian. Một nguồn **chậm (slow)** vẫn phát record hoặc watermark nhưng tiến độ thấp hơn các nguồn khác. Hai trạng thái này có thể làm giảm throughput, trì hoãn watermark, giữ state của join/window lâu hơn và làm checkpoint hoàn tất chậm.

Bài này thuộc chương **Thời gian và cửa sổ** của module **DATAFLOW_PROGRAMMING**. Ta sẽ phân tích cách tiến độ của một input ảnh hưởng đến toàn đồ thị, cách tổng hợp watermark qua nhiều input, cách nhận diện nguồn idle/slow, và các quyết định khi nguồn hoạt động trở lại.

Sau bài học, bạn có thể:

1. Phân biệt nguồn idle, nguồn slow, nguồn bị treo và nguồn đã kết thúc.
2. Giải thích vì sao watermark ở một điểm hợp nhất thường bị giới hạn bởi input chậm nhất còn hoạt động.
3. Thiết kế idle detection với heartbeat, timeout và hysteresis.
4. Đánh giá tác động của việc loại input idle khỏi phép tính watermark.
5. Quản lý late event khi nguồn hoạt động trở lại.
6. Phân biệt chậm do upstream với backpressure do downstream.
7. Quan sát source lag, watermark lag, queue, state và checkpoint để tìm đúng điểm nghẽn.

## 2. Ba khái niệm thời gian cần phân biệt

Một pipeline stream thường quan sát ít nhất ba loại thời gian:

| Loại thời gian | Ý nghĩa | Ví dụ |
|---|---|---|
| Event time | Thời điểm sự kiện xảy ra trong thế giới nghiệp vụ | Cảm biến đo lúc 10:04 |
| Ingestion time | Thời điểm hệ thống nhận event | Gateway nhận lúc 10:05 |
| Processing time | Thời điểm worker xử lý event | Operator xử lý lúc 10:06 |

Nguồn chậm có thể làm khoảng cách giữa event time và processing time tăng lên. Nguồn gửi lại dữ liệu lịch sử có thể có event time cũ nhưng ingestion/processing time mới. Nếu pipeline chỉ dựa vào processing time, nó có thể đóng cửa sổ theo thời điểm máy chạy và không phản ánh đúng thời điểm sự kiện xảy ra.

### 2.1. Watermark biểu diễn tiến độ event time

Watermark \(W\) là tín hiệu tiến độ cho biết runtime có thể xem các event có event time trước một mốc là đã đến đủ theo giả định của nguồn. Đây là một cam kết tiến độ theo hợp đồng, không phải bằng chứng tuyệt đối rằng sẽ không bao giờ có event cũ hơn.

Với cửa sổ thời gian \([T,T+\Delta)\), nhiều engine phát kết quả chính khi watermark đạt hoặc vượt cuối cửa sổ \(T+\Delta\). Nếu cấu hình allowed lateness, engine có thể giữ state thêm một khoảng để nhận late event và cập nhật kết quả. Chi tiết thời điểm firing, cleanup và cách biểu diễn late event tùy engine.

Watermark thường được tạo từ event timestamp, source sequence, heartbeat hoặc một chính sách ước lượng độ trễ. Một nguồn không phát record không đồng nghĩa watermark tự động tiến lên. Nếu generator chỉ cập nhật watermark khi có record, nguồn im lặng có thể giữ nguyên watermark vô thời hạn.

### 2.2. Watermark khác với source offset và processing progress

Một nguồn có thể đã đọc hết các record hiện có nhưng watermark vẫn chưa tiến vì chưa có bằng chứng event time đã hoàn tất. Ngược lại, watermark có thể tiến trong lúc không có record mới nếu nguồn phát heartbeat/watermark riêng.

Hãy theo dõi riêng:

- **Offset/sequence:** nguồn đã đọc đến vị trí nào?
- **Event-time watermark:** nguồn tuyên bố đã tiến đến mốc event time nào?
- **Processing progress:** worker đã xử lý bao nhiêu record hoặc task?
- **Output progress:** sink đã commit đến đâu?
- **Checkpoint progress:** state và input position đã được lưu nhất quán đến mốc nào?

Không nên dùng một metric “lag” duy nhất để kết luận toàn graph đang chậm.

## 3. Idle, slow, stalled và completed khác nhau thế nào?

| Trạng thái nguồn | Dấu hiệu | Cách diễn giải |
|---|---|---|
| Active | Có record hoặc watermark tiến đều | Nguồn đang tạo tiến độ |
| Idle | Không có record trong một khoảng đã định | Có thể bình thường hoặc tạm ngừng |
| Slow | Vẫn có tiến độ nhưng thấp hơn kỳ vọng/nguồn khác | Có thể là bottleneck |
| Stalled | Không có record, heartbeat hoặc watermark ngoài ngưỡng | Có thể là lỗi kết nối hoặc nguồn bị treo |
| Completed | Nguồn đã báo kết thúc theo giao thức | Không còn dữ liệu mới theo hợp đồng |
| Failed | Nguồn báo lỗi hoặc mất khả năng tiếp tục | Cần retry, failover hoặc xử lý lỗi |

**Idle không đồng nghĩa failed.** Một nguồn cảm biến có thể chỉ phát khi nhiệt độ thay đổi; một nguồn giao dịch có thể không có đơn hàng vào ban đêm. Nếu runtime coi mọi khoảng im lặng là lỗi, hệ thống sẽ tạo cảnh báo giả và reconnect không cần thiết.

**Slow không đồng nghĩa idle.** Một partition vẫn phát một record mỗi phút có thể đang hoạt động, nhưng watermark của nó có thể chậm hơn nhiều so với các partition khác. Nếu đây là input bắt buộc của một join/window, nó vẫn có thể giữ tiến độ downstream.

**Completed khác idle.** Nguồn đã hoàn tất có thể được loại khỏi phép tính tiến độ theo semantics của graph, nhưng không có nghĩa nguồn chỉ tạm ngừng. Khi nguồn completed không thể phát lại, runtime cũng không nên chờ thêm event từ nó.

## 4. Vì sao input chậm giữ watermark của điểm hợp nhất?

Khi một operator nhận dữ liệu từ nhiều input, watermark đầu ra thường dựa trên watermark nhỏ nhất của các input còn hoạt động:

\[
W_{out}=\min(W_1,W_2,\ldots,W_n)
\]

Công thức này biểu diễn quy tắc phổ biến cho operator nhiều input. Một số runtime tính theo từng channel hoặc partition, có thêm trạng thái idle và quy tắc watermark alignment; cần kiểm tra semantics cụ thể của engine đang dùng.

Giả sử hai input:

- Input A có watermark 10:15.
- Input B có watermark 10:02.

Khi cả hai còn active:

\[
W_{out}=\min(10{:}15,10{:}02)=10{:}02
\]

Dù A đã tiến đến 10:15, operator không thể kết luận các cửa sổ đến 10:15 đã hoàn tất vì B mới cam kết đến 10:02.

```mermaid
flowchart LR
    A["Input A<br/>watermark 10:15"] --> J["Two-input operator<br/>output watermark = min"]
    B["Input B<br/>watermark 10:02"] --> J
    J --> O["Downstream<br/>watermark 10:02"]
```

Nếu B không phát record nhưng vẫn được xem là active, watermark của B có thể đứng yên và giữ toàn bộ downstream. Đây là **watermark stall** do input chậm/idle.

### 4.1. Ví dụ cửa sổ bị giữ lại

Giả sử operator tổng hợp cửa sổ 5 phút:

- Cửa sổ 10:00–10:05.
- Input A đã phát watermark 10:12.
- Input B vẫn ở watermark 10:01.

Output watermark vẫn là 10:01, nên operator chưa thể đóng cửa sổ 10:00–10:05 theo quy tắc watermark. State của cửa sổ tiếp tục được giữ để nhận event từ B.

Khi B tiến đến 10:05, output watermark mới có thể đạt 10:05 và cửa sổ được phát kết quả chính. Nếu B tiến rất chậm, state của nhiều cửa sổ có thể cùng tồn tại và chiếm bộ nhớ.

### 4.2. Partition chậm có thể giữ cả source

Một source logic có thể gồm nhiều partition. Nếu operator tổng hợp watermark bằng minimum của các partition active, một partition bị kẹt có thể giữ watermark của cả source.

Ví dụ partition 0 đã đến 10:20, partition 1 đến 10:18, nhưng partition 2 chỉ đến 10:03. Watermark tổng hợp có thể bị giữ ở 10:03. Vì vậy, cần quan sát tiến độ ở cấp partition/key, không chỉ ở cấp connector.

## 5. Idle detection: khi nào được phép coi input là nhàn rỗi?

Idle detection xác định một input không còn tạo tiến độ trong khoảng thời gian đủ dài để runtime tạm loại nó khỏi phép tính watermark hoặc khỏi một chính sách điều phối cụ thể.

Một cách phổ biến là đặt timeout:

\[
idle \iff now-lastActivity \geq T_{idle}
\]

Trong đó `lastActivity` có thể là thời điểm nhận record, heartbeat hoặc watermark tùy contract. Không nên dùng processing time của một thread bất kỳ làm bằng chứng duy nhất nếu nguồn có heartbeat độc lập.

### 5.1. Chọn tín hiệu activity phù hợp

| Tín hiệu | Ưu điểm | Hạn chế |
|---|---|---|
| Record đến | Dễ đo, phản ánh dữ liệu thật | Nguồn hợp lệ nhưng không có event sẽ bị coi idle |
| Heartbeat | Tách trạng thái sống khỏi lưu lượng nghiệp vụ | Heartbeat không chứng minh event time đã tiến |
| Watermark tiến | Cho biết tiến độ event time | Generator có thể không phát watermark khi không có record |
| Sequence/offset tiến | Thể hiện nguồn đang đọc dữ liệu | Không trực tiếp biểu diễn event-time completeness |
| Health probe | Phát hiện kết nối/tiến trình còn sống | Nguồn sống nhưng upstream data vẫn có thể bị kẹt |

Một nguồn có thể gửi heartbeat đều nhưng watermark không tiến vì dữ liệu bị trễ hoặc timestamp bất thường. Ngược lại, nguồn có thể im lặng về record nhưng gửi watermark chứng minh không còn event cũ hơn một mốc.

### 5.2. Timeout phải phù hợp với đặc tính nguồn

Nếu `T_idle` quá ngắn, nguồn tạm ngừng có thể bị đánh dấu idle liên tục. Nếu quá dài, watermark stall kéo dài và cửa sổ bị giữ lâu.

Nên chọn timeout dựa trên:

- Tần suất event bình thường và khoảng im lặng tự nhiên.
- Chu kỳ heartbeat.
- Độ trễ mạng và thời gian reconnect.
- SLA của nguồn.
- Mức allowed lateness và hậu quả khi phát event trễ.
- Chi phí state/window phải giữ trong thời gian chờ.

Có thể dùng hysteresis: cần nhiều tín hiệu hoặc một khoảng ổn định để chuyển sang idle, và có quy tắc riêng khi chuyển lại active. Điều này giảm trạng thái chập chờn khi nguồn phát dữ liệu không đều.

### 5.3. Idle là quyết định theo semantics, không chỉ theo timer

Trước khi loại một input khỏi watermark calculation, hãy hỏi:

- Input này có bắt buộc cho mọi kết quả không?
- Nguồn có cam kết phát heartbeat hoặc watermark khi không có record không?
- Có event đến muộn sau khi nguồn idle không?
- Nếu event đến muộn, có thể cập nhật kết quả cũ hay phải đưa vào side output?
- Việc đánh dấu idle có làm cửa sổ đóng sớm và ảnh hưởng nghiệp vụ không?

Nếu một nhánh là optional enrichment, có thể dùng timeout để phát kết quả với thông tin hiện có. Nếu nhánh là xác nhận thanh toán bắt buộc, đánh dấu idle không thể biến một đơn hàng chưa thanh toán thành đã thanh toán.

## 6. Điều gì xảy ra khi nguồn idle hoạt động trở lại?

Khi runtime tạm loại input idle khỏi phép tính watermark, watermark downstream có thể tiến nhanh hơn. Nếu nguồn đó hoạt động lại và gửi event có event time cũ hơn watermark đã phát, event có thể bị xem là **late event**.

Ví dụ:

1. Input A có watermark 10:15.
2. Input B đứng ở 10:02 và bị đánh dấu idle.
3. Output watermark tiến từ 10:02 lên 10:15.
4. B hoạt động lại và gửi event có event time 10:04.
5. Event 10:04 đến sau khi watermark đã qua mốc đó; window tương ứng có thể đã phát kết quả chính.

```mermaid
sequenceDiagram
    participant A as Input A
    participant B as Input B
    participant O as Window operator
    A->>O: Watermark 10:15
    B->>O: Watermark 10:02
    Note over O: Output watermark = 10:02
    Note over B,O: B becomes idle
    O->>O: Advance output watermark to 10:15
    B->>O: Resume with event time 10:04
    Note over O: Event is late relative to current watermark
```

### 6.1. Các chính sách xử lý late event

| Chính sách | Hành vi | Khi phù hợp |
|---|---|---|
| Drop | Bỏ event quá muộn | Dữ liệu best-effort, có metric drop |
| Side output / DLQ | Tách event muộn để xử lý riêng | Cần audit hoặc backfill |
| Allowed lateness | Giữ state cửa sổ thêm một khoảng | Có thể chấp nhận kết quả cập nhật |
| Update/retraction | Phát correction cho kết quả đã gửi | Sink hỗ trợ cập nhật hoặc bù trừ |
| Rebuild/replay | Chạy lại phạm vi dữ liệu liên quan | Cần kết quả chính xác và có nguồn replay |

Allowed lateness không phải cách bảo đảm mọi event đều được nhận mãi mãi. Sau thời hạn giữ state, event vẫn có thể bị drop hoặc route riêng theo cấu hình engine.

### 6.2. Watermark không được lùi

Watermark đầu ra thường được giữ đơn điệu. Khi B hoạt động trở lại với watermark thấp hơn watermark output đã phát, operator không thể đơn giản kéo watermark ngược lại mà không phá hợp đồng tiến độ downstream.

Do đó, event cũ từ B có thể đến sau khi cửa sổ đã đóng. Nếu nguồn thường xuyên ngừng rồi hoạt động lại với dữ liệu lịch sử, cần thiết kế heartbeat/watermark, idle timeout và late-event policy cùng nhau. Chỉ bật idle detection mà không định nghĩa late-event handling là thiết kế chưa đầy đủ.

### 6.3. Phân biệt idle source với completed source

Một source completed sẽ không gửi thêm dữ liệu theo hợp đồng. Một source idle có thể hoạt động lại. Nếu runtime dùng cùng một trạng thái cho hai trường hợp, khi source quay lại có thể không biết cần tái gia nhập phép tính watermark hay phải từ chối vì graph đã kết thúc.

Mô hình trạng thái nên phân biệt rõ `ACTIVE`, `IDLE`, `COMPLETED` và `FAILED`, cùng quy tắc chuyển trạng thái hợp lệ.

## 7. Nguồn chậm ảnh hưởng đến join và state như thế nào?

Một join nhiều input thường phải giữ record từ một phía cho tới khi có record tương ứng từ phía kia hoặc khi một điều kiện timeout/window cho phép kết luận không có match.

Ví dụ:

```text
Payments:   P1  P2  P3  P4  P5  P6
Shipments:  S1      S2
Join state: pending payment/shipment matches accumulate
```

Nếu shipment source chậm, payment records có thể nằm trong state chờ ghép. Nếu join theo key và không có giới hạn retention, state có thể tăng liên tục.

Các hệ quả thường gặp:

- Join state tăng vì record một phía chưa có counterpart.
- Window state không được cleanup vì watermark bị giữ.
- Timer event-time không firing đúng lúc.
- Output downstream phát chậm dù một input vẫn xử lý nhanh.
- Checkpoint phải lưu lượng state lớn hơn, làm thời gian snapshot tăng.

### 7.1. Chậm ở input bắt buộc và input tùy chọn

Với join yêu cầu cả hai input, input chậm có thể trực tiếp giới hạn tiến độ. Với enrichment tùy chọn, hệ thống có thể cho phép timeout rồi phát kết quả với trạng thái thiếu enrichment, nhưng cần ghi rõ trạng thái như `ENRICHMENT_MISSING` thay vì giả định dữ liệu đã tồn tại.

Không được áp dụng timeout chung cho mọi join. Timeout phải theo ý nghĩa nghiệp vụ, ví dụ chờ xác nhận vận chuyển tối đa 30 phút có thể hợp lý cho báo cáo vận hành nhưng không phù hợp để quyết định thanh toán.

### 7.2. State retention và cleanup

State cần có chính sách cleanup dựa trên watermark, processing-time TTL hoặc business timeout. Mỗi lựa chọn có trade-off:

- Watermark-based cleanup gắn với event-time completeness nhưng có thể bị input chậm giữ lại.
- Processing-time TTL dọn state sau thời gian thực, nhưng có thể xóa state trước khi event lịch sử đến.
- Business timeout dựa trên quy tắc nghiệp vụ, cần định nghĩa chính xác và quan sát riêng.

TTL không tự giải quyết tính đúng đắn. Nếu xóa state của join quá sớm, counterpart đến muộn sẽ không còn dữ liệu để ghép.

## 8. Nguồn chậm có tạo backpressure không?

Cần phân biệt hướng gây chậm:

- **Slow source:** upstream phát dữ liệu chậm; worker downstream có thể rảnh hoặc chờ input.
- **Slow operator/sink:** downstream xử lý không kịp; queue upstream tăng và backpressure truyền ngược về producer.
- **Watermark stall:** event-time progress bị giữ bởi một input chưa tiến.
- **State pressure:** state chờ join/window tăng và làm giảm memory/throughput.

Backpressure thường truyền từ downstream thiếu capacity về upstream. Một source chậm tự nó không nhất thiết tạo backpressure; nó có thể làm downstream thiếu dữ liệu. Nhưng nếu một input khác tiếp tục phát nhanh vào phép hợp nhất đang chờ source chậm, queue/state của nhánh nhanh có thể đầy và runtime phải điều tiết nhánh đó.

```mermaid
flowchart LR
    F[Fast source] --> Q[Bounded input queue]
    S[Slow source] --> J[Join / window]
    Q --> J
    J --> D[Slow downstream sink]
    D -. Backpressure .-> J
    J -. Backpressure .-> F
```

### 8.1. Queue hữu hạn và hành vi khi đầy

Nếu nhánh nhanh tiếp tục phát trong khi join chờ nhánh chậm, buffer phải có giới hạn. Khi đầy, runtime có thể:

- Tạm dừng đọc từ source/partition nếu giao thức hỗ trợ.
- Giảm demand hoặc concurrency upstream.
- Spill state/buffer xuống storage nếu engine hỗ trợ.
- Từ chối hoặc drop dữ liệu theo hợp đồng cho phép.
- Báo lỗi nếu không thể bảo đảm tiếp tục.

Queue vô hạn chỉ trì hoãn sự cố bằng cách tiêu thụ thêm bộ nhớ. Với dữ liệu giao dịch, drop âm thầm thường không chấp nhận được.

### 8.2. Watermark alignment

Một số runtime hỗ trợ watermark alignment để hạn chế một input chạy quá xa so với input khác. Runtime có thể tạm điều tiết source nhanh khi chênh lệch watermark vượt ngưỡng, nhờ đó tránh tích lũy quá nhiều state ở operator hợp nhất.

Alignment có thể giảm memory pressure nhưng cũng giảm tốc source nhanh. Cần chọn nhóm input cần alignment, độ lệch tối đa và cách xử lý partition idle theo semantics của engine.

## 9. Nguồn chậm ảnh hưởng checkpoint và recovery

Checkpoint của graph nhiều input cần lưu tiến độ input cùng state operator tại một ranh giới nhất quán. Khi một input chậm, thời gian checkpoint có thể tăng vì:

- Barrier hoặc marker checkpoint đến các input ở thời điểm khác nhau.
- Operator phải chờ các input tham gia checkpoint alignment theo cơ chế engine.
- State của join/window lớn hơn vì watermark chưa cleanup.
- Source connector mất thời gian ghi offset hoặc snapshot.
- Sink chậm commit transaction/output.

Không phải cứ một input không phát record là checkpoint chắc chắn bị kẹt. Một source connector có thể chuyển barrier dù không có record nghiệp vụ; hành vi phụ thuộc giao thức và runtime. Cần quan sát barrier alignment time, snapshot duration và source checkpoint completion thay vì suy đoán từ số record.

### 9.1. Alignment và unaligned checkpoint

Với aligned checkpoint, operator nhiều input có thể phải đợi barrier đến từ các input trước khi snapshot state; dữ liệu đến sớm từ một input có thể được giữ trong buffer trong lúc chờ input khác.

Unaligned checkpoint có thể snapshot cả dữ liệu đang nằm trong channel để giảm thời gian chờ alignment trong một số tình huống backpressure. Đổi lại, checkpoint có thể lớn hơn vì bao gồm in-flight data. Đây là lựa chọn triển khai của runtime, không phải cách sửa watermark stall hoặc thay thế replay contract.

### 9.2. Đo recovery time thực tế

Một nguồn chậm có thể làm checkpoint lâu và recovery point cũ hơn. Nếu hệ thống restart, nó có thể phải replay nhiều dữ liệu hơn. Hãy đo:
- Checkpoint interval và duration.
- Alignment duration theo operator/input.
- Bytes state và channel được snapshot.
- Source offset/sequence tại checkpoint.
- Recovery duration và số record replay.
- Sink commit latency.

Mục tiêu RPO/RTO cần tính cả độ chậm của input và thời gian khôi phục state, không chỉ thời gian khởi động worker.

## 10. Chiến lược giữ tiến độ toàn graph

Không có một cách xử lý chung cho mọi nguồn idle/slow. Hãy chọn dựa trên semantics của input.

### 10.1. Phát heartbeat hoặc watermark khi không có record

Nếu nguồn có thể xác nhận rằng event time đã tiến dù không có event nghiệp vụ, heartbeat/watermark giúp downstream tiếp tục đóng cửa sổ. Heartbeat chỉ nên tiến watermark khi nguồn có cơ sở để cam kết không còn event cũ hơn mốc đó.

Không tạo watermark từ wall clock tùy tiện nếu event có thể đến muộn không giới hạn. Điều đó sẽ làm hệ thống đóng cửa sổ sớm và biến nhiều event hợp lệ thành late event.

### 10.2. Đánh dấu idle theo input/partition

Dùng idle timeout có cấu hình, quan sát trạng thái idle/active và chỉ loại input đã xác định khỏi watermark aggregation. Khi input hoạt động lại, cập nhật trạng thái và áp dụng late-event policy.

Nếu source có nhiều partition, đánh dấu idle ở đúng cấp partition. Một partition có lưu lượng thấp không nên làm cả source bị loại nếu các partition khác vẫn hoạt động, trừ khi semantics của connector yêu cầu như vậy.

### 10.3. Tách nhánh bắt buộc và nhánh tùy chọn

Nếu một nguồn chỉ cung cấp enrichment, có thể đặt timeout và phát kết quả với trạng thái thiếu dữ liệu. Nếu nguồn là một phần bắt buộc của phép tính, phải chờ, báo lỗi hoặc dùng một nguồn dự phòng có hợp đồng tương đương.

Tách hai loại dependency giúp một API enrichment chậm không giữ mọi output giao dịch, trong khi các điều kiện nghiệp vụ quan trọng vẫn được bảo toàn.

### 10.4. Giới hạn state và buffer

Đặt giới hạn:
- Số record chờ match theo key.
- Thời gian giữ unmatched record.
- Kích thước cửa sổ và allowed lateness.
- Queue capacity theo record/byte.
- Số request in-flight đến source/sink.
- Tốc độ replay/backfill.

Khi vượt giới hạn, phát metric và áp dụng policy đã công bố. Không âm thầm xóa state mà không ghi nhận gap.

### 10.5. Phân vùng và cân bằng tải

Nếu chỉ một partition chậm do hot key hoặc skew, tăng worker toàn cục có thể không giúp. Cần xác định:
- Partition nào có lag cao.
- Key nào tạo nhiều event hoặc xử lý tốn thời gian.
- Worker nào giữ state lớn.
- Có thể thay đổi partitioning mà vẫn giữ ordering không.
- Có thể cô lập key nóng hoặc tách workload read/write không.

Không chia một key stateful thành nhiều partition nếu điều đó làm mất thứ tự hoặc tạo concurrent update sai.

## 11. Quan sát tiến độ từ source đến sink

Để tìm đúng điểm nghẽn, cần quan sát nhiều lớp. Metric nên có label giới hạn cardinality; dùng log/tracing cho ID cụ thể.

| Metric | Câu hỏi trả lời |
|---|---|
| `source_records_in_total{source,partition}` | Source đang phát bao nhiêu record? |
| `source_last_record_age_seconds{source,partition}` | Bao lâu rồi chưa nhận record? |
| `source_heartbeat_age_seconds{source}` | Heartbeat có còn đến không? |
| `source_offset_lag{source,partition}` | Consumer còn cách đầu log bao xa? |
| `source_watermark_timestamp{source,partition}` | Event-time progress của input đến đâu? |
| `operator_input_watermark{operator,input}` | Input nào đang giữ watermark? |
| `operator_output_watermark{operator}` | Watermark downstream đang tiến thế nào? |
| `operator_busy_seconds{operator}` | Operator có đang dùng worker không? |
| `operator_backpressure_seconds{operator}` | Operator bị downstream điều tiết bao lâu? |
| `operator_state_bytes{operator}` | Join/window state tăng đến mức nào? |
| `input_queue_bytes{operator,input}` | Nhánh nhanh đang tích lũy bao nhiêu dữ liệu? |
| `checkpoint_alignment_seconds{operator}` | Barrier alignment mất bao lâu? |
| `sink_commit_seconds{sink}` | Sink commit có phải bottleneck không? |
| `late_records_total{operator,reason}` | Bao nhiêu event bị xem là late? |

### 11.1. Dấu hiệu nhận biết nhanh

| Quan sát | Khả năng cần kiểm tra |
|---|---|
| Source record rate thấp, heartbeat bình thường | Nguồn tự nhiên ít event |
| Record rate và heartbeat đều mất | Kết nối/source có thể bị treo |
| Record rate bình thường nhưng watermark đứng | Timestamp, watermark generator hoặc event-time disorder |
| Một partition watermark thấp hơn hẳn | Partition lag, hot key hoặc dữ liệu đến muộn |
| Một input watermark thấp, output watermark bằng nó | Input đó đang giữ tiến độ operator |
| Input queue tăng, operator không busy | Operator đang chờ input khác hoặc scheduler không dispatch |
| Operator busy cao, queue tăng | Operator compute-bound hoặc thiếu concurrency |
| Backpressure cao từ sink | Downstream capacity đang giới hạn upstream |
| State bytes tăng và watermark đứng | Window/join state chưa cleanup |
| Late event tăng sau khi input active lại | Idle detection/allowed lateness cần xem lại |

### 11.2. Đừng chỉ nhìn throughput tổng

Throughput toàn graph có thể vẫn cao trong khi một partition hoặc tenant bị bỏ đói. Hãy theo dõi phân vị latency, oldest event age, watermark skew giữa inputs và state theo key/partition.

Một dashboard hữu ích nên đặt source offset lag, last activity, watermark, input queue, operator state, checkpoint và sink commit cạnh nhau để thấy đường truyền của tiến độ.

## 12. Java 17: mô phỏng watermark khi input idle

Ví dụ sau mô phỏng operator nhận watermark từ nhiều input. Output watermark là minimum của các input active và không được lùi so với watermark đã phát trước đó. Khi B được đánh dấu idle, watermark của B không còn giữ input hợp nhất. Khi B hoạt động lại với watermark cũ, output vẫn giữ tính đơn điệu; event có event time thấp hơn mốc hiện tại có thể trở thành late event.

```java
import java.time.Instant;
import java.util.List;
import java.util.Optional;

public class WatermarkProgressDemo {
    record InputProgress(
        String name,
        Instant watermark,
        boolean idle
    ) {}

    static Optional<Instant> nextGlobalWatermark(
        List<InputProgress> inputs,
        Optional<Instant> previousOutput
    ) {
        Optional<Instant> minimumActive = inputs.stream()
            .filter(input -> !input.idle())
            .map(InputProgress::watermark)
            .min(Instant::compareTo);

        if (minimumActive.isEmpty()) {
            // No active input can currently advance event-time progress.
            return previousOutput;
        }

        Instant candidate = minimumActive.get();
        if (previousOutput.isPresent()
                && candidate.isBefore(previousOutput.get())) {
            return previousOutput;
        }
        return Optional.of(candidate);
    }

    static void printProgress(
        String label,
        List<InputProgress> inputs,
        Optional<Instant> previous
    ) {
        Optional<Instant> next = nextGlobalWatermark(inputs, previous);
        System.out.println(label + ": " + next.orElse(null));
    }

    public static void main(String[] args) {
        Instant ten02 = Instant.parse("2026-12-06T10:02:00Z");
        Instant ten04 = Instant.parse("2026-12-06T10:04:00Z");
        Instant ten10 = Instant.parse("2026-12-06T10:10:00Z");

        List<InputProgress> bothActive = List.of(
            new InputProgress("A", ten10, false),
            new InputProgress("B", ten02, false)
        );

        Optional<Instant> output = nextGlobalWatermark(
            bothActive, Optional.empty());
        System.out.println("Both active: " + output.orElse(null));
        // 10:02 - B is the slowest active input.

        List<InputProgress> bIdle = List.of(
            new InputProgress("A", ten10, false),
            new InputProgress("B", ten02, true)
        );

        output = nextGlobalWatermark(bIdle, output);
        System.out.println("B idle: " + output.orElse(null));
        // 10:10 - B no longer holds the active-input minimum.

        List<InputProgress> bResumed = List.of(
            new InputProgress("A", ten10, false),
            new InputProgress("B", ten04, false)
        );

        output = nextGlobalWatermark(bResumed, output);
        System.out.println("B resumed: " + output.orElse(null));
        // Still 10:10 - an emitted watermark does not move backwards.

        Instant resumedEventTime = Instant.parse("2026-12-06T10:04:00Z");
        boolean late = output.isPresent()
            && resumedEventTime.isBefore(output.get());
        System.out.println("Event at 10:04 is late: " + late);
    }
}
```

Lưu thành **WatermarkProgressDemo.java**, biên dịch bằng **javac WatermarkProgressDemo.java** và chạy **java WatermarkProgressDemo** với JDK 17 trở lên.

### 12.1. Giới hạn của mô phỏng

- Ví dụ dùng một watermark cho mỗi input; runtime thật có thể quản lý watermark theo channel, partition hoặc split.
- Trạng thái idle được truyền vào thủ công; production cần detector dựa trên record, heartbeat, watermark hoặc health signal.
- Khi mọi input idle, ví dụ giữ watermark trước đó. Một số engine có semantics riêng cho trường hợp không còn active input.
- Late event chỉ được nhận diện bằng cách so event time với watermark hiện tại. Quy tắc firing, allowed lateness và cleanup thực tế phụ thuộc window operator.
- Ví dụ không mô phỏng checkpoint, backpressure, queue hay state của join.

## 13. Quy trình điều tra một graph bị chậm

### Bước 1 — Xác định loại tiến độ đang đứng

Kiểm tra source offset, event-time watermark, task processing, output commit và checkpoint. Không kết luận “graph bị chậm” chỉ từ throughput.

### Bước 2 — Tìm input giữ watermark

Ở từng operator nhiều input, so sánh watermark từng input với output watermark. Tìm partition có watermark thấp nhất và xác định nó active, idle, slow hay completed.

### Bước 3 — Kiểm tra activity và health

So sánh last record age, heartbeat age, connection status, source lag và sequence. Phân biệt nguồn tự nhiên ít event với nguồn bị treo.

### Bước 4 — Kiểm tra queue và state

Nếu nhánh nhanh tích lũy dữ liệu, đo queue bytes, unmatched join records, window state và state TTL. Kiểm tra giới hạn bộ nhớ và spill.

### Bước 5 — Xác định chiều backpressure

Tìm operator/sink tạo backpressure và lần theo hướng upstream. Phân biệt worker đang chờ input với worker bị downstream block.

### Bước 6 — Kiểm tra checkpoint/recovery

Đo barrier alignment, snapshot duration, source offsets và sink commit. Xác định có phải state lớn hoặc một input chậm đang kéo dài checkpoint.

### Bước 7 — Chọn chính sách tiến độ

Chọn heartbeat/watermark, idle detection, allowed lateness, timeout, source failover, queue limit hoặc tách nhánh tùy semantics. Đánh giá late-event và correctness trước khi thay đổi.

### Bước 8 — Xác minh sau điều chỉnh

Theo dõi watermark skew, late record, state size, queue, output latency và checkpoint duration. So sánh theo cùng workload và cửa sổ thời gian.

## 14. Kiểm thử idle/slow source và tiến độ toàn graph

| Kịch bản | Thiết lập | Điều cần chứng minh |
|---|---|---|
| Input tự nhiên im lặng | Không có event nhưng heartbeat còn | Không báo source failure sai |
| Idle giữ watermark | Một input active nhưng watermark đứng | Phát hiện input đang giữ output watermark |
| Slow partition | Một partition tiến chậm | Dashboard chỉ đúng partition |
| Mark idle | Loại input idle khỏi phép tính | Output watermark tiến theo active inputs |
| Resume sau idle | Input quay lại với event time cũ | Late event được xử lý theo policy |
| Watermark không lùi | Input resume có watermark thấp | Output watermark giữ tính đơn điệu |
| All inputs idle | Không input nào active | Không tạo tiến độ giả |
| Required join input chậm | Counterpart chưa đến | State/timeout phản ánh đúng hợp đồng |
| Optional enrichment chậm | Enrichment không đến trong timeout | Output ghi rõ trạng thái thiếu dữ liệu |
| Queue đầy | Nhánh nhanh phát nhanh hơn nhánh chậm | Backpressure/overflow policy hoạt động |
| Sink chậm | Downstream commit lâu | Backpressure được phân biệt với slow source |
| Checkpoint alignment | Barrier đến các input lệch thời điểm | Alignment duration và state buffer được quan sát |
| Source completed | Input kết thúc theo hợp đồng | Runtime không chờ heartbeat vô hạn |
| Late event sau cleanup | Event đến sau allowed lateness | Drop/side output/rebuild đúng chính sách |

### 14.1. Invariant cần kiểm tra

- Watermark output không giảm.
- Input idle chỉ bị loại theo chính sách và trạng thái được quan sát.
- Không đánh dấu completed chỉ vì nguồn tạm thời không phát record.
- Late event được đếm và xử lý theo hợp đồng.
- Queue và state có giới hạn hoặc cơ chế spill rõ ràng.
- Timeout của join/enrichment không làm sai business invariant.
- Không tạo watermark tiến nhanh hơn cam kết thực tế của nguồn.
- Checkpoint lưu state và input progress nhất quán.

## 15. Các lỗi vận hành thường gặp

**Coi không có record là source failure.** Nguồn có thể hợp lệ nhưng ít dữ liệu; cần heartbeat hoặc semantics idle.

**Coi heartbeat là watermark.** Heartbeat chứng minh nguồn còn sống, không nhất thiết chứng minh event time đã hoàn tất.

**Chỉ nhìn watermark của source tổng.** Một partition chậm có thể bị che khuất bởi trung bình hoặc metric tổng hợp.

**Đánh dấu idle quá sớm.** Watermark tiến nhanh rồi event lịch sử trở thành late.

**Đánh dấu idle quá muộn.** Window/join state giữ lâu, output và cleanup bị trì hoãn.

**Cho rằng source chậm luôn tạo backpressure.** Source chậm có thể khiến downstream chờ; backpressure thường bắt nguồn từ downstream thiếu capacity.

**Dùng processing-time TTL thay cho event-time semantics mà không đánh giá.** State có thể bị xóa trước khi counterpart hợp lệ đến.

**Tăng worker để chữa hot partition.** Nếu bottleneck nằm ở một key hoặc một source, thêm worker chung có thể không cải thiện.

**Dùng watermark alignment mà không đo trade-off.** Điều tiết source nhanh giảm state pressure nhưng cũng làm giảm tốc độ đọc.

**Không định nghĩa hành vi khi source resume.** Input quay lại với dữ liệu cũ cần late-event policy và state recovery rõ.

## 16. Bài thực hành: chẩn đoán nguồn chậm trong pipeline nhiều input

### Bối cảnh

Một graph nhận ba nguồn:
- `orders`: phát event liên tục.
- `payments`: phát theo giao dịch, có thể im lặng vài phút.
- `shipping`: cập nhật chậm hơn và có thể gửi event lịch sử sau khi reconnect.

Graph join theo `orderId`, sau đó tổng hợp cửa sổ 5 phút theo event time.

### Yêu cầu

Thiết kế cách giữ tiến độ mà không làm mất tính đúng đắn của giao dịch:

1. Xác định input nào bắt buộc cho kết quả tài chính và input nào chỉ là enrichment.
2. Định nghĩa heartbeat và watermark contract cho từng source.
3. Đặt idle timeout phù hợp với khoảng im lặng bình thường.
4. Xác định khi nào partition được đánh dấu idle và điều kiện resume.
5. Chọn allowed lateness/side output cho shipping event đến muộn.
6. Đặt giới hạn unmatched join state và queue.
7. Định nghĩa timeout nghiệp vụ cho enrichment; không tự suy diễn trạng thái thanh toán.
8. Đo watermark skew, source lag, last activity, state size và late-event rate.
9. Kiểm thử source disconnect, resume, partition lag và sink chậm.
10. So sánh output trước/sau điều chỉnh bằng event ID và business invariant.

### Tiêu chí nghiệm thu

- Nguồn im lặng hợp lệ không bị báo lỗi chỉ vì không có record.
- Input thực sự bị treo được phát hiện qua heartbeat/health timeout.
- Output watermark chỉ tiến theo hợp đồng của các input active.
- Khi đánh dấu idle, hệ thống ghi nhận quyết định và theo dõi late event sau resume.
- Payment bắt buộc không bị thay bằng giả định “không có dữ liệu tức là đã hoàn tất”.
- Join/window state và queue không tăng vô hạn.
- Backpressure do sink chậm được phân biệt với chờ input.
- Checkpoint/recovery giữ đúng state và source position.

## 17. Checklist trước khi triển khai idle detection

1. **Source semantics:** nguồn phát liên tục, theo sự kiện hay theo batch?
2. **Activity signal:** dùng record, heartbeat, watermark hay sequence để nhận biết nguồn sống?
3. **Idle timeout:** khoảng im lặng bình thường và độ trễ mạng là bao nhiêu?
4. **Watermark contract:** nguồn có thể cam kết điều gì khi không có record?
5. **Aggregation:** operator dùng minimum watermark theo input, channel hay partition?
6. **Resume:** input trở lại với watermark/event time cũ được xử lý thế nào?
7. **Late data:** allowed lateness, side output, correction hay replay?
8. **Join state:** unmatched record được giữ trong bao lâu và giới hạn bao nhiêu?
9. **Backpressure:** điểm nào thực sự tạo áp lực ngược và queue nào có thể đầy?
10. **Checkpoint:** alignment, state size và recovery duration có được đo không?
11. **Observability:** có watermark skew, oldest event age, source activity và late-event metric không?
12. **Correctness:** input nào bắt buộc, input nào tùy chọn; timeout có giữ đúng business invariant không?

Nguồn idle hoặc slow ảnh hưởng tiến độ toàn graph vì nhiều operator phải đợi dữ liệu hoặc cam kết event-time từ tất cả input cần thiết. Watermark minimum giúp bảo vệ tính đúng đắn của cửa sổ, nhưng một input im lặng có thể giữ watermark và state vô thời hạn. Idle detection có thể giải phóng tiến độ, song cũng làm event khi nguồn hoạt động lại trở thành late. Vì vậy, cần thiết kế đồng thời activity signal, watermark contract, late-event policy, state/queue limit và checkpoint observability để cân bằng giữa tiến độ và tính đúng đắn.
