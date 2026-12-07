# Phát hiện tiến độ và kết thúc trong đồ thị phân tán

## 1. Vì sao kết thúc một graph phân tán khó xác định?

Trong một chương trình tuần tự, ta thường biết công việc đã kết thúc khi hàm cuối cùng trả về. Trong **Dataflow Programming** phân tán, các node chạy trên nhiều worker, message đi qua network, task có thể tạo thêm task và một nhánh có thể tạm thời không có dữ liệu trong khi nhánh khác vẫn đang hoạt động. Không có một nơi nào luôn nhìn thấy đồng thời toàn bộ trạng thái của graph.

Một worker đang rảnh không chứng minh graph đã kết thúc. Nó có thể đang chờ message trên network, chờ callback bất đồng bộ, chờ input từ một partition chậm hoặc chờ một task khác phát dữ liệu. Một queue cục bộ rỗng cũng chưa đủ: message có thể đang trên đường truyền hoặc một task đang chạy có thể tạo thêm message sau đó.

Hãy hình dung graph xử lý đơn hàng được phân tán trên ba worker. Worker A đọc order và gửi task kiểm tra rủi ro đến B. B gọi dịch vụ bên ngoài rồi phát kết quả đến C. C cập nhật trạng thái đơn hàng và có thể tạo task gửi thông báo. Khi A đã đọc hết input, A có thể dừng; nhưng B, C và network vẫn còn công việc. Nếu hệ thống báo hoàn tất ngay khi A đóng source, kết quả cuối có thể bị thiếu.

Bài này thuộc chương **Thực thi phân tán** của module **DATAFLOW_PROGRAMMING**. Ta sẽ tìm hiểu cách biểu diễn tiến độ, điều kiện kết thúc, message đang truyền, task đang chạy, thuật toán phát hiện termination, checkpoint, epoch, feedback cycle và cách xử lý lỗi worker.

Sau bài học, bạn có thể:

1. Phân biệt worker idle, operator quiescent, source completed và graph terminated.
2. Xác định đầy đủ các loại công việc còn tồn tại trong một graph phân tán.
3. Giải thích vì sao queue rỗng hoặc mọi worker đang rảnh không chứng minh termination.
4. Thiết kế bộ đếm công việc, credit tracking hoặc acknowledgment để phát hiện kết thúc.
5. Hiểu nguyên lý Dijkstra–Scholten, token-based detection và consistent snapshot.
6. Theo dõi progress frontier/watermark và phân biệt progress với termination.
7. Xử lý graph có feedback, async callback, retry và worker failure.
8. Thiết kế termination theo batch, epoch, partition hoặc window cho stream vô hạn.

## 2. Những trạng thái cần phân biệt

Một hệ thống phân tán cần phân biệt trạng thái của từng thành phần với trạng thái của toàn graph.

| Trạng thái | Ý nghĩa | Có thể còn công việc không? |
|---|---|---|
| Worker idle | Worker hiện không thực thi task | Có; message có thể đang truyền hoặc task có thể đến |
| Operator quiescent | Operator không có task cục bộ đang chạy và không có input đang xử lý | Có; upstream hoặc network vẫn có thể gửi dữ liệu |
| Source completed | Source hữu hạn đã báo hết input theo hợp đồng | Có; downstream vẫn cần drain |
| Epoch complete | Mọi công việc thuộc epoch đã hoàn thành theo protocol | Có; epoch sau có thể tiếp tục |
| Window final | Phạm vi event-time của window đã đủ điều kiện chốt | Có; graph tiếp tục với window khác |
| Graph terminated | Không còn nguồn được phép tạo công việc và toàn bộ công việc phát sinh đã kết thúc | Không, trong phạm vi termination contract |

### 2.1. Idle không phải termination

Một worker có thể idle vì:
- Chưa nhận message từ upstream.
- Đang chờ phản hồi network hoặc database.
- Input partition của nó tạm thời không có dữ liệu.
- Scheduler chưa dispatch task.
- Nó đã xử lý xong phần việc hiện tại nhưng task khác có thể tạo thêm việc.

Do đó, trạng thái idle chỉ là quan sát cục bộ tại một thời điểm. Termination là một kết luận toàn cục về nguồn tạo việc, task, message và dependency.

### 2.2. Quiescence và termination

**Quiescence** thường mô tả trạng thái không có hoạt động đang diễn ra tại một phạm vi quan sát. Một operator có thể quiescent trong khi graph vẫn hoạt động.

**Termination** yêu cầu hệ thống không còn khả năng tạo thêm công việc trong phạm vi đang xét, đồng thời mọi công việc đã phát sinh đã được xử lý hoặc kết thúc theo policy.

Có thể diễn đạt điều kiện khái niệm:

\[
Terminated =
SourcesClosed
\land ActiveTasks=0
\land InFlightMessages=0
\land PendingAsyncWork=0
\]

Đây là mô hình dễ hiểu cho graph hữu hạn. Runtime thực tế còn phải tính đến timer, retry, feedback edge, transaction chưa commit và cơ chế tạo task động.

## 3. Theo dõi vòng đời của một đơn vị công việc

Muốn phát hiện termination, trước hết cần định nghĩa một đơn vị công việc và vòng đời của nó.

Một task có thể đi qua các trạng thái:

```mermaid
flowchart TD
    A[Created] --> B[Queued]
    B --> C[Dispatched]
    C --> D[Running]
    D --> E{Outcome}
    E -->|Success| F[Outputs created]
    E -->|Retry| G[Retry scheduled]
    E -->|Failure terminal| H[Failed / dead-letter]
    F --> I[Completed]
    G --> B
```

Các ranh giới quan trọng:

1. **Created:** task đã được tạo bởi source hoặc task cha.
2. **Queued:** task đã được đưa vào queue bền vững hoặc queue runtime.
3. **Dispatched:** worker đã nhận quyền xử lý.
4. **Running:** task đang thực thi, có thể chờ I/O.
5. **Outputs created:** task đã phát thêm message hoặc task con.
6. **Completed:** task đã kết thúc theo hợp đồng; các output cần thiết đã được đăng ký.
7. **Failed terminal:** task không tiếp tục retry và lỗi đã được ghi nhận theo policy.

Một task cha không được tính là hoàn tất trước khi các task con mà nó tạo ra đã được đăng ký vào cơ chế theo dõi. Nếu task cha giảm bộ đếm trước rồi mới tăng bộ đếm cho child, hệ thống có thể nhìn thấy số công việc bằng 0 trong một khoảng ngắn và kết luận termination sai.

### 3.1. Message đang truyền cũng là công việc

Trong graph phân tán, message có thể:
- Đang nằm trong queue của producer.
- Đang được gửi qua network.
- Đã đến broker nhưng chưa được consumer nhận.
- Đang nằm trong queue của consumer.
- Đang được xử lý và có thể tạo thêm output.

Một message chưa được xử lý vẫn đại diện cho công việc tương lai. Termination detector phải tính nó vào trạng thái outstanding, dù chưa có worker nào chạy nó.

### 3.2. Async operation và timer cũng phải được tính

Một task có thể gọi API bất đồng bộ rồi trả thread về pool. Nếu bộ đếm task giảm ngay khi method trả về, nhưng callback sẽ phát message sau vài giây, detector có thể báo kết thúc sớm.

Tương tự, timer event-time, scheduled retry, delayed queue và callback của Future có thể tạo thêm việc. Chúng cần giữ một **lease/credit** hoặc một trạng thái pending cho đến khi hoàn tất, bị hủy hoặc hết hạn theo hợp đồng.

## 4. Điều kiện termination của graph hữu hạn

Với một graph xử lý batch hữu hạn, có thể định nghĩa termination khi tất cả điều kiện sau được thỏa:

- Mọi source hữu hạn đã phát tín hiệu end-of-input.
- Không còn task đang chạy hoặc đang chờ dispatch.
- Không còn message đang truyền hoặc nằm trong queue.
- Không còn async operation/callback có quyền tạo output.
- Không còn retry/timer thuộc phạm vi cần xử lý.
- Mọi operator đã flush buffer và phát output cuối.
- Sink đã commit output cuối theo durability contract.
- Lỗi terminal đã được ghi nhận và xử lý theo policy.

### 4.1. Nguồn đóng trước, graph kết thúc sau

End-of-input chỉ nói rằng source không phát thêm input mới. Các node downstream vẫn có thể:
- Drain queue.
- Hoàn thành join với record đã nhận.
- Flush batch buffer.
- Phát output cuối của window.
- Commit transaction.
- Ghi checkpoint cuối.

Vì vậy, sự kiện source completed thường bắt đầu giai đoạn drain chứ không kết thúc graph ngay lập tức.

### 4.2. Kết thúc thành công và kết thúc có lỗi

Termination chỉ nói rằng không còn công việc trong phạm vi. Nó không tự nói kết quả có thành công hay không.

Một graph có thể kết thúc với:

- **SUCCEEDED:** mọi công việc hoàn tất đúng hợp đồng.
- **FAILED:** có task lỗi terminal hoặc sink commit thất bại.
- **PARTIAL:** một số partition/record được xử lý, phần còn lại được cách ly hoặc từ chối.
- **CANCELLED:** graph bị hủy và mọi công việc được dừng/đánh dấu theo policy.

Không được đổi lỗi thành success chỉ vì bộ đếm outstanding đã về 0.

## 5. Vì sao đếm task cục bộ không đủ?

Giả sử ba worker đều báo `activeTasks = 0`. Có thể vẫn tồn tại:
- Message đang trên đường từ A đến B.
- Request gửi tới database đang chờ phản hồi.
- Retry timer sẽ kích hoạt trong 30 giây.
- Broker đã nhận message nhưng consumer chưa poll.
- Task đang chạy ở worker chưa gửi heartbeat trạng thái mới.
- Source discovery có thể đăng ký thêm partition.

Một snapshot cục bộ từ từng worker không nhất thiết đại diện cho cùng một thời điểm. Worker A có thể báo idle trước khi message mới tới; worker B báo idle sau khi đã xử lý message cũ. Ghép hai báo cáo không đồng bộ có thể tạo ra một trạng thái “tất cả idle” chưa từng tồn tại đồng thời.

### 5.1. Distributed termination là bài toán toàn cục

Một detector phải trả lời hai câu hỏi:

1. **Không còn nguồn tạo việc mới?** Tất cả source/producer trong phạm vi đã đóng hoặc bị fencing.
2. **Không còn việc đang tồn tại?** Task, message, callback, timer và dependency outstanding đều đã kết thúc.

Chỉ khi cả hai đúng, graph hữu hạn mới có thể được xác nhận terminated.

### 5.2. Không thể suy ra từ throughput bằng 0

Throughput bằng 0 trong vài giây chỉ cho biết không có record được xử lý trong khoảng quan sát. Nó không chứng minh source đã hoàn tất. Một stream có thể tạm ngừng rồi tiếp tục; network có thể bị partition; worker có thể bị pause dài.

Timeout là một tín hiệu vận hành hữu ích để nghi ngờ worker bị lỗi, nhưng không phải bằng chứng toán học rằng worker đã chết hoặc không còn message.

## 6. Bộ đếm outstanding work và credit tracking

Một cách tiếp cận dễ hiểu là theo dõi số đơn vị công việc chưa hoàn tất. Khi source tạo task, bộ đếm tăng. Khi task kết thúc sau khi đã đăng ký mọi task con, bộ đếm giảm. Graph có thể kết thúc khi tất cả source đóng và outstanding count bằng 0.

\[
Outstanding_{next}
=
Outstanding_{current}
+
Created
-
Completed
\]

Điều kiện kết thúc đơn giản:

\[
AllSourcesClosed \land Outstanding=0
\]

### 6.1. Quy tắc cập nhật phải nguyên tử theo logic

Ví dụ task cha đang xử lý và muốn tạo task con:

1. Đăng ký task con, tăng outstanding.
2. Đưa task con vào queue.
3. Task cha hoàn tất, giảm outstanding.

Không được làm ngược thứ tự:
1. Task cha giảm outstanding về 0.
2. Detector kết luận termination.
3. Task cha mới tăng outstanding để tạo child.

Thứ tự đăng ký trước khi publish/hoàn tất cha là một invariant của detector.

### 6.2. Credit conservation

Trong mô hình credit, quyền tạo công việc được biểu diễn bằng credit. Khi một task gửi message sang worker khác, nó chuyển hoặc chia credit cho message đó. Credit chỉ quay về khi công việc tương ứng hoàn tất.

Termination được xác nhận khi:
- Mọi nguồn đã ngừng phát công việc mới.
- Toàn bộ credit đã quay về initiator/coordinator.
- Không còn task hoặc message giữ credit.

Credit giúp biểu diễn công việc đang nằm ở nhiều nơi mà không cần đọc trạng thái tất cả queue cùng một thời điểm. Triển khai thực tế cần xử lý chính xác việc chia/ghép credit, duplicate acknowledgment và worker recovery.

### 6.3. Bộ đếm trung tâm có giới hạn mở rộng

Một atomic counter trung tâm dễ triển khai nhưng có thể trở thành bottleneck khi throughput cao. Nếu tăng/giảm counter qua network cho mọi message, coordinator có thể bị quá tải hoặc thành single point of failure.

Có thể giảm chi phí bằng:
- Credit theo worker/partition rồi tổng hợp theo epoch.
- Batch nhiều lần cập nhật counter.
- Hierarchical coordinator.
- Durable task ledger hoặc broker offset.
- Thuật toán termination phân tán không yêu cầu một counter toàn cục cho mọi event.

Tối ưu hiệu năng không được làm mất invariant “mọi task outstanding đều được đại diện trong detector”.

## 7. Dijkstra–Scholten: phát hiện kết thúc trong computation lan truyền

**Dijkstra–Scholten** là thuật toán phát hiện termination cho một computation phân tán bắt đầu từ một initiator và lan truyền qua message. Ý tưởng là xây dựng quan hệ cha-con ngầm giữa process đã gửi công việc và process nhận công việc.

Ở mức khái niệm:

1. Initiator bắt đầu computation.
2. Khi một process thụ động nhận message đầu tiên làm nó tham gia computation, nó ghi nhận process gửi như một dependency/parent.
3. Process có thể gửi message tạo thêm dependency cho các process khác.
4. Một process chỉ gửi acknowledgment về parent khi nó thụ động và mọi dependency con đã được giải quyết.
5. Initiator kết luận termination khi bản thân thụ động và không còn dependency outstanding.

```mermaid
flowchart TD
    R[Initiator / root] -->|work| A[Process A]
    A -->|work| B[Process B]
    A -->|work| C[Process C]
    B -->|work| D[Process D]
    D -->|ack| B
    B -->|ack| A
    C -->|ack| A
    A -->|ack| R
    R --> T[Termination detected]
```

### 7.1. Vì sao acknowledgment không được gửi quá sớm?

Process B có thể hoàn tất phần việc trực tiếp nhưng đã gửi task đến D. Nếu B ack A ngay, A có thể nghĩ nhánh B đã kết thúc trong khi D vẫn đang chạy.

B phải đợi:
- Không còn task cục bộ đang chạy.
- Không còn message con outstanding.
- Không còn async operation có thể phát message.
- Các acknowledgment từ dependency con đã nhận đủ.

Sau đó B mới có thể trả acknowledgment về parent.

### 7.2. Khi nào thuật toán phù hợp?

Thuật toán này phù hợp với computation lan truyền có initiator và message tạo dependency rõ. Nó hữu ích cho graph task hữu hạn hoặc các pha computation có điểm bắt đầu xác định.

Nó không tự giải quyết:
- Source vô hạn luôn có thể phát message mới.
- Worker crash làm mất trạng thái dependency.
- Message duplicate hoặc acknowledgment duplicate nếu transport không được kiểm soát.
- Timer/retry không được đăng ký thành dependency.
- Nhiều initiator hoặc graph thay đổi topology nếu protocol không mở rộng tương ứng.

Production implementation cần sequence/identity cho message và ack, state bền vững hoặc recovery protocol, timeout/fencing và quy tắc xử lý duplicate.

## 8. Token-based termination detection

Một nhóm thuật toán khác dùng token đi qua các process/worker. Worker tham gia vòng token chỉ trả token khi nó thụ động và đã xử lý mọi message liên quan đến vòng đó.

### 8.1. Ý tưởng token ring

Trong mô hình vòng:
1. Một token được gửi qua các worker theo thứ tự.
2. Worker nhận token kiểm tra trạng thái active/passive và số message đã gửi/nhận.
3. Worker có thể đổi màu token hoặc cập nhật bộ đếm để báo rằng computation vẫn còn hoạt động.
4. Initiator chỉ kết luận termination khi token quay lại với điều kiện màu/bộ đếm phù hợp và initiator vẫn thụ động.

**Safra's algorithm** là một ví dụ nổi tiếng dùng token, màu và bộ đếm trong hệ thống message-passing. Chi tiết chính xác phụ thuộc cách đánh số process, hướng vòng và định nghĩa message balance; không nên triển khai từ một mô tả rút gọn mà không đọc protocol đầy đủ.

### 8.2. Token không phải heartbeat

Heartbeat cho biết worker còn phản hồi hoặc còn sống theo timeout. Token termination detector thu thập thông tin về trạng thái computation và message balance. Một worker phản hồi heartbeat vẫn có thể đang giữ task; một worker không trả lời có thể chỉ bị network chậm.

Token algorithm cần bảo đảm message gửi trước/sau token được phân biệt đúng theo protocol, thường dựa trên thứ tự channel hoặc bộ đếm gửi/nhận.

## 9. Consistent snapshot và phát hiện termination

Một **consistent snapshot** ghi lại trạng thái process và channel sao cho kết quả tương ứng với một consistent cut của hệ thống phân tán.

Snapshot có thể gồm:
- State của từng worker/operator.
- Message đang nằm trong channel/queue.
- Source offsets và partition assignment.
- Task đang chạy hoặc trạng thái pending.
- Operator state, timer và dependency metadata.

```mermaid
flowchart LR
    W1[Worker 1 state] --> S[Consistent snapshot]
    W2[Worker 2 state] --> S
    C1[Channel 1 messages] --> S
    C2[Channel 2 messages] --> S
    S --> V[Evaluate global condition]
```

### 9.1. Snapshot không tự động đồng nghĩa termination

Một snapshot có thể cho thấy mọi worker passive và channel rỗng tại consistent cut. Nếu mọi source đã đóng và không còn timer/async work có thể tạo message, điều đó có thể chứng minh termination trong phạm vi protocol.

Nhưng snapshot được tạo khi stream vẫn mở chỉ là một ảnh chụp tiến độ. Ngay sau snapshot, source có thể phát event mới. Snapshot phục vụ checkpoint/recovery; termination cần thêm điều kiện nguồn đã đóng hoặc epoch đã được giới hạn.

### 9.2. Chandy–Lamport và channel state

Thuật toán Chandy–Lamport xây consistent global snapshot bằng marker trên các channel FIFO trong mô hình giả định phù hợp. Nó giúp ghi lại message đang truyền mà không cần dừng toàn bộ hệ thống.

Cần phân biệt:
- **Checkpoint:** lưu trạng thái nhất quán để khôi phục.
- **Snapshot:** một ảnh chụp consistent của state/channel.
- **Termination detection:** xác định không còn computation trong phạm vi.
- **Final output commit:** xác nhận kết quả đã được sink lưu bền vững.

Một hệ thống có thể checkpoint thành công nhiều lần trong khi graph tiếp tục chạy vô hạn.

## 10. Progress frontier, watermark và epoch

Trong dataflow, progress có thể biểu diễn bằng watermark hoặc frontier. Nó trả lời câu hỏi: hệ thống còn có thể tạo dữ liệu thuộc mốc thời gian/logical time nào?

Với một trục thời gian đơn giản, watermark output thường là minimum của các input active:

\[
W_{out}=\min(W_1,W_2,\ldots,W_n)
\]

Với graph phân tán có nhiều chiều logical time, frontier có thể là một tập mốc tối thiểu (antichain). Khi frontier tiến qua một timestamp, hệ thống có thể kết luận không còn output hợp lệ ở timestamp đó theo progress contract.

### 10.1. Progress không giống termination

Một frontier có thể tiến đều trong khi graph vẫn hoạt động. Nó có thể cho phép chốt một window hoặc một epoch mà không kết thúc graph.

Ví dụ:
- Window 10:00–10:05 đã final.
- Window 10:05–10:10 vẫn provisional.
- Stream vẫn nhận event cho các window sau.

Do đó, finality của một phạm vi không phải termination của graph.

### 10.2. Epoch-based completion

Một graph có thể chia công việc thành epoch hoặc batch ID. Mỗi epoch có:
- Input range/offset xác định.
- Tập task được phép tạo.
- Barrier hoặc marker kết thúc input epoch.
- Danh sách task/message outstanding.
- Output commit marker.

Epoch chỉ complete khi input của epoch đã đóng, task/message thuộc epoch đã drain và output commit đã hoàn tất. Epoch tiếp theo có thể bắt đầu ngay sau đó.

### 10.3. Feedback cycle làm progress phức tạp

Trong graph có vòng lặp, một task có thể tạo message quay lại node trước. Nếu không có điều kiện dừng hoặc epoch boundary, graph có thể tiếp tục tạo công việc vô hạn.

Ví dụ iterative algorithm:
- Mỗi vòng cập nhật trạng thái.
- Nếu sai số lớn hơn epsilon, phát message cho vòng tiếp theo.
- Nếu sai số đủ nhỏ, phát convergence marker.

Termination của vòng lặp cần điều kiện hội tụ rõ, giới hạn iteration hoặc cancellation policy. Queue tạm rỗng giữa hai vòng không chứng minh algorithm đã hội tụ.

## 11. Nguồn mở, nguồn đóng và stream vô hạn

Termination detector chỉ có thể chốt graph hữu hạn nếu biết không còn source nào được phép tạo input trong phạm vi đó.

| Loại source | Điều kiện kết thúc |
|---|---|
| File/batch | Đọc hết manifest/range và xác nhận EOF |
| Database snapshot | Đọc hết snapshot/partition đã cố định |
| Bounded event log range | Đạt end offset đã xác định |
| Live stream | Không có termination tự nhiên nếu không có control signal |
| WebSocket/socket | Đóng kết nối chưa chắc đồng nghĩa dữ liệu đã được drain |
| Dynamic partition discovery | Phải đóng discovery hoặc chốt danh sách partition |
| Feedback producer | Cần convergence/stop condition hoặc giới hạn iteration |

### 11.1. Stream vô hạn không có termination toàn cục

Một stream liên tục không có end-of-input toàn cục. Thay vào đó, hệ thống có thể xác định:
- Một window đã final.
- Một partition/range đã hoàn tất.
- Một epoch đã drain.
- Một truy vấn bounded đã xong.
- Một phiên làm việc đã bị đóng theo control plane.

Đây là **scoped termination**: kết thúc trong phạm vi được định nghĩa, trong khi graph tổng thể vẫn chạy.

### 11.2. Đóng source cần fencing

Nếu source có thể reconnect hoặc một coordinator khác có thể tiếp quản, tín hiệu close cần gắn với generation/epoch. Nếu không, một source instance cũ có thể tiếp tục phát message sau khi graph đã coi input đóng.

Dùng generation ID, lease hoặc fencing token để từ chối producer cũ. Khi chuyển ownership partition, cần bảo đảm worker cũ không còn quyền commit output.

## 12. Failure detection không phải termination detection

Trong hệ phân tán, timeout không chứng minh một worker đã chết. Nó chỉ cho biết worker chưa phản hồi trong khoảng thời gian quan sát. Network partition, GC pause, overload hoặc scheduler pause đều có thể tạo cùng dấu hiệu.

### 12.1. Failure detector và false suspicion

| Quan sát | Có thể là |
|---|---|
| Heartbeat trễ | Worker chết, network chậm hoặc process pause |
| Queue không giảm | Worker lỗi, task dài hoặc dependency chậm |
| Không có output | Input rỗng, task block hoặc lỗi |
| Coordinator mất kết nối | Coordinator chết hoặc network partition |
| Lease hết hạn | Worker cũ có thể vẫn chạy nhưng không còn quyền sở hữu |

Một failure detector có thể đánh dấu worker suspected/failed để kích hoạt recovery. Termination detector phải xử lý trạng thái này theo policy: phục hồi task, replay message, fence worker cũ hoặc kết thúc graph với lỗi.

### 12.2. Fencing token ngăn worker cũ ghi tiếp

Khi partition được giao cho worker mới, coordinator cấp epoch/generation tăng dần. Sink hoặc state store chỉ chấp nhận commit từ generation hiện hành. Worker cũ dù thức dậy sau network partition cũng không thể ghi đè state mới.

Fencing bảo vệ quyền ghi; nó không tự phục hồi task đang mất. Cần checkpoint/queue bền vững và idempotency để worker mới tiếp tục an toàn.

### 12.3. Worker failure trong lúc có outstanding work

Cần biết task đã:
- Chưa dispatch.
- Đã dispatch nhưng chưa bắt đầu.
- Đang chạy.
- Đã ghi output nhưng chưa ack.
- Đã ack nhưng checkpoint chưa commit.

Mỗi trường hợp có recovery khác nhau. Nếu task có thể chạy lại, dùng task ID/idempotency key và sink transaction/upsert để tránh duplicate. Chỉ xóa outstanding credit sau khi task hoàn tất hoặc được chuyển giao có xác nhận.

## 13. Retry, duplicate và acknowledgment

Termination detector dựa trên message/task accounting phải chịu được retry và duplicate.

### 13.1. Ack có ý nghĩa gì?

Một acknowledgment có thể có nghĩa:
- Broker đã nhận message.
- Consumer đã nhận message.
- Task đã xử lý xong.
- Output đã commit bền vững.
- Checkpoint đã ghi.

Các mốc này không tương đương. Detector cần dùng đúng acknowledgment tương ứng với định nghĩa completion.

### 13.2. Đừng giảm outstanding khi chỉ mới nhận message

Nếu consumer ack message ngay khi nhận rồi crash trước khi xử lý, broker có thể không gửi lại. Nếu detector cũng coi ack nhận message là completion, graph có thể báo kết thúc dù output bị mất.

Một task nên được xem là complete theo contract sau khi output/state cần thiết đã commit hoặc message đã được chuyển giao sang một trạng thái durable khác có thể recovery.

### 13.3. Duplicate acknowledgment

Nếu message hoặc ack có thể được gửi nhiều lần, cần định danh:
- Task ID.
- Message ID.
- Attempt ID.
- Parent/child dependency ID.
- Epoch/generation.

Completion chỉ được áp dụng một lần cho logical task hoặc một attempt được công nhận. Dùng unique constraint, durable task ledger hoặc state transition có version để tránh decrement counter hai lần.

## 14. Java 17: bộ theo dõi công việc outstanding cho graph hữu hạn

Ví dụ sau mô phỏng một source hữu hạn và các task có thể tạo task con. Bộ theo dõi giữ số source còn mở và số task outstanding. Task con được đăng ký trước khi task cha hoàn tất, nên bộ đếm không tạm về 0 giữa quá trình mở rộng graph.

Đây là ví dụ học tập trong một process, dùng synchronized để làm rõ atomicity của bookkeeping. Hệ thống phân tán thật cần lưu trạng thái bền vững, message identity, worker recovery và giao thức phối hợp qua network.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;

public class DistributedTerminationDemo {
    static final class WorkTracker {
        private int openSources;
        private long outstandingTasks;
        private long failedTasks;
        private boolean terminated;

        synchronized void registerSource() {
            if (terminated) {
                throw new IllegalStateException("graph already terminated");
            }
            openSources++;
        }

        synchronized void closeSource() {
            if (openSources <= 0) {
                throw new IllegalStateException("no open source to close");
            }
            openSources--;
            notifyAll();
        }

        void submitTask(ExecutorService executor, Runnable action) {
            synchronized (this) {
                if (terminated || (openSources == 0 && outstandingTasks == 0)) {
                    throw new IllegalStateException(
                        "no active source or task may create new work");
                }
                outstandingTasks++;
            }

            try {
                executor.execute(() -> {
                    try {
                        action.run();
                    } catch (RuntimeException error) {
                        synchronized (WorkTracker.this) {
                            failedTasks++;
                        }
                        System.err.println("Task failed: " + error.getMessage());
                    } finally {
                        completeTask();
                    }
                });
            } catch (RejectedExecutionException rejected) {
                completeTask();
                throw rejected;
            }
        }

        private synchronized void completeTask() {
            if (outstandingTasks <= 0) {
                throw new IllegalStateException("outstanding count underflow");
            }
            outstandingTasks--;
            notifyAll();
        }

        synchronized boolean isTerminated() {
            if (!terminated && openSources == 0 && outstandingTasks == 0) {
                terminated = true;
                notifyAll();
            }
            return terminated;
        }

        synchronized void awaitTermination() throws InterruptedException {
            while (!isTerminated()) {
                wait();
            }
        }

        synchronized long failedTasks() {
            return failedTasks;
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService workers = Executors.newFixedThreadPool(3);
        WorkTracker tracker = new WorkTracker();

        tracker.registerSource();

        // The finite source discovers two initial records and submits work.
        tracker.submitTask(workers, () -> {
            System.out.println("Process order-1");

            // Child work is registered before this parent task completes.
            tracker.submitTask(workers,
                () -> System.out.println("Send notification for order-1"));
        });

        tracker.submitTask(workers,
            () -> System.out.println("Process order-2"));

        // No more source records will be created.
        tracker.closeSource();

        // Wait until source closure and all parent/child tasks are complete.
        tracker.awaitTermination();

        workers.shutdown();
        workers.awaitTermination(10, TimeUnit.SECONDS);

        System.out.println("Graph terminated. Failed tasks="
            + tracker.failedTasks());
    }
}
```

Lưu thành **DistributedTerminationDemo.java**, biên dịch bằng **javac DistributedTerminationDemo.java** và chạy **java DistributedTerminationDemo** với JDK 17 trở lên.

### 14.1. Vì sao ví dụ không báo kết thúc quá sớm?

- Source được đăng ký trước khi submit task.
- `submitTask` tăng outstanding count trong synchronized block trước khi đưa task vào executor.
- Task cha đăng ký task con trước khi method kết thúc.
- `finally` giảm count sau khi task body đã hoàn tất.
- Source chỉ đóng sau khi đã submit mọi task gốc.
- `awaitTermination` chỉ thoát khi source đóng và outstanding count bằng 0.
- Nếu executor từ chối task, count được hoàn lại để không giữ outstanding giả.

### 14.2. Giới hạn của ví dụ

- Bộ đếm nằm trong một JVM; process crash sẽ làm mất bookkeeping.
- Ví dụ giả định mọi child task được submit đồng bộ trước khi parent return.
- Callback async phát sinh sau khi task return phải giữ một lease/credit riêng; nếu không, detector có thể báo kết thúc sớm.
- Không mô phỏng message đang trên network, broker queue, retry timer hoặc partition discovery.
- Không có durable task ledger, fencing token hay recovery sau worker failure.
- `failedTasks` được ghi nhận nhưng ví dụ không tự quyết định graph result là FAILED; production phải có failure policy rõ.

## 15. Termination trong graph có feedback và async work

Graph có feedback edge có thể tiếp tục tạo task sau khi mọi queue tạm thời rỗng. Ví dụ iterative dataflow gửi kết quả quay lại node trước để tính vòng tiếp theo.

### 15.1. Điều kiện dừng cho feedback

Một vòng lặp cần có một trong các điều kiện:
- Convergence condition được kiểm tra sau mỗi iteration.
- Giới hạn số vòng.
- Deadline/cancellation.
- Input epoch đóng và không còn feedback token.
- Người điều khiển gửi stop signal có generation rõ.

Nếu condition không bao giờ đúng, graph không terminated. Runtime cần giới hạn iteration hoặc báo non-convergence thay vì tự kết luận khi worker tạm idle.

### 15.2. Async callback phải giữ quyền tạo việc

Ví dụ task gọi `CompletableFuture.supplyAsync` rồi return. Nếu tracker giảm outstanding ngay, nhưng future callback sau đó tạo task khác, termination detector sẽ bỏ sót việc.

Có hai cách:
- Giữ parent task outstanding đến khi future hoàn tất.
- Chuyển credit/lease sang async operation và chỉ trả lại khi callback hoàn tất hoặc bị hủy.

Với cancellation, phải xác định callback đã bị ngăn không thể chạy hay chỉ caller ngừng chờ. Hủy Future không phải lúc nào cũng dừng underlying I/O hoặc callback đã được dispatch.

### 15.3. Timer và retry

Retry được lên lịch trong tương lai vẫn là pending work. Nếu timer không được đăng ký vào detector, graph có thể báo termination trước khi retry chạy.

Khi cancel timer, chỉ giải phóng credit sau khi runtime xác nhận callback không còn khả năng được thực thi. Với delayed message bền vững, broker/queue cần giữ trạng thái pending cho đến khi message được xử lý hoặc hủy theo hợp đồng.

## 16. Observability: nhìn thấy tiến độ toàn graph

Termination detector cần metric và trace cho từng loại công việc. Không nên chỉ có một metric **active_workers**.

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
|---|---|---|
| **sources_open** | Số source còn được phép phát input | Source chưa đóng hoặc discovery còn mở |
| **tasks_outstanding** | Task đã tạo nhưng chưa hoàn tất | Task bị kẹt hoặc accounting sai |
| **messages_in_flight** | Message đã gửi nhưng chưa được xác nhận hoàn tất | Network/broker/consumer lag |
| **async_operations_pending** | Request/callback đang chờ | Dependency chậm hoặc callback mất |
| **retry_timers_pending** | Retry/delayed task đã lên lịch | Graph chưa thể chốt |
| **workers_active** | Worker đang chạy task | Compute đang diễn ra |
| **workers_idle** | Worker hiện không chạy task | Chỉ là trạng thái cục bộ |
| **operator_queue_depth** | Số message chờ ở operator | Backlog tăng |
| **checkpoint_epoch** | Epoch checkpoint gần nhất | Recovery progress |
| **epoch_outstanding** | Công việc chưa hoàn tất trong epoch | Epoch chưa drain |
| **termination_wait_seconds** | Thời gian chờ termination | Có dependency chưa kết thúc |
| **task_failures_total** | Task lỗi | Có thể cần retry hoặc terminal failure |
| **duplicate_acks_total** | Ack lặp | Có thể có retry hoặc protocol issue |
| **fenced_commits_total** | Commit từ generation cũ bị từ chối | Worker cũ chưa dừng hoặc failover |
| **sink_commit_pending** | Output chưa durable commit | Chưa thể báo success |

### 16.1. Trace theo task lineage

Mỗi task/message nên mang:
- Graph/run ID.
- Epoch/batch ID.
- Task ID và parent task ID.
- Message ID.
- Source/partition/offset.
- Attempt/generation.
- Timestamps created, queued, started, completed.
- Output/commit ID.

Lineage giúp tìm task cha đã tạo message nào, worker nào đang giữ dependency và acknowledgment nào còn thiếu.

### 16.2. Phân biệt stalled với slow

Một task có duration dài chưa chắc bị kẹt. So sánh:
- Task age.
- Last progress timestamp.
- Heartbeat.
- CPU/IO wait.
- Dependency call latency.
- Queue age.
- Retry count.

Một worker có heartbeat tốt nhưng task không tiến có thể đang block. Một worker mất heartbeat có thể đã chết hoặc chỉ bị network partition. Cần phối hợp metric, timeout và recovery protocol.

## 17. Các lỗi thiết kế thường gặp

**Kết luận từ mọi worker idle.** Message có thể đang truyền hoặc async operation còn pending.

**Kết luận từ queue rỗng.** Task đang chạy có thể tạo thêm output sau đó.

**Đóng source sau khi submit nhưng không theo dõi child.** Parent task có thể sinh thêm việc sau thời điểm source đã đóng.

**Giảm counter trước khi đăng ký child.** Detector có thể nhìn thấy outstanding bằng 0 trong một khoảng ngắn.

**Ack khi mới nhận message.** Consumer crash trước xử lý có thể làm mất output nhưng detector tưởng task đã xong.

**Không tính retry timer.** Graph có thể báo terminated trước khi retry được kích hoạt.

**Coi timeout là bằng chứng worker chết.** Network partition và pause có thể tạo false suspicion.

**Snapshot không ghi channel state.** Message đang truyền bị bỏ khỏi consistent cut.

**Coi checkpoint thành termination.** Checkpoint có thể thành công trong lúc stream tiếp tục.

**Không có termination condition cho feedback.** Graph có thể tạo vòng công việc vô hạn.

**Không fencing worker cũ.** Worker sau partition có thể ghi đè state của worker mới.

**Gộp FAILED vào SUCCEEDED.** Outstanding bằng 0 chỉ nói hết việc; cần xem failure ledger và sink commit.

**Chờ graph vô hạn kết thúc.** Stream vô hạn cần scoped termination theo window, epoch hoặc partition.

## 18. Kiểm thử phát hiện tiến độ và termination

| Kịch bản | Thiết lập | Điều cần chứng minh |
|---|---|---|
| Source đóng, không có task | Đóng source ngay | Graph kết thúc đúng |
| Source tạo task | Submit task rồi đóng source | Chờ task hoàn tất |
| Task tạo child | Parent submit child rồi return | Không báo kết thúc giữa parent/child |
| Message in-flight | Delay delivery giữa hai worker | Message vẫn được tính outstanding |
| Async callback | Parent return nhưng callback còn pending | Lease giữ graph chưa kết thúc |
| Retry timer | Lên lịch retry rồi worker idle | Retry pending ngăn termination |
| Duplicate ack | Gửi ack cùng ID nhiều lần | Counter không decrement hai lần |
| Worker crash | Crash khi task đang chạy | Recovery hoặc FAILED rõ ràng |
| Network partition | Worker mất kết nối nhưng còn process | Không coi timeout là termination |
| Fencing | Worker cũ commit sau failover | Commit cũ bị từ chối |
| Feedback loop | Task tạo vòng tiếp theo | Chỉ dừng khi convergence/limit đạt |
| All workers idle | Không task local nhưng message đang truyền | Không báo global termination |
| Checkpoint complete | Checkpoint thành công, source còn mở | Graph vẫn RUNNING |
| End-of-input | Tất cả source hữu hạn đóng | Bắt đầu drain downstream |
| Sink commit pending | Task tính xong nhưng sink chưa commit | Chưa báo SUCCEEDED |
| Epoch completion | Chỉ đóng một input range | Epoch hoàn tất, graph có thể tiếp tục |

### 18.1. Invariant cần kiểm tra

- Mỗi task được đăng ký trước khi có thể được thực thi.
- Mỗi logical task chỉ được hoàn tất một lần trong accounting.
- Task cha không release credit trước khi child được đăng ký.
- Message in-flight và async operation được tính là outstanding.
- Source discovery đóng trước khi xác nhận tất cả source đã đóng.
- Worker generation cũ không thể commit sau khi bị fence.
- Retry và timer được đăng ký/hủy đúng cách.
- Termination không được suy ra từ timeout hoặc trạng thái idle đơn lẻ.
- Graph chỉ báo SUCCEEDED sau khi mọi output bắt buộc đã durable commit.
- Với stream vô hạn, completion luôn gắn với phạm vi window/epoch/partition được định nghĩa.

## 19. Bài thực hành: xây termination detector cho graph xử lý đơn hàng

### Bối cảnh

Một batch nhập dữ liệu đơn hàng có ba stage phân tán:
- Worker A đọc file manifest và tạo task cho từng đơn hàng.
- Worker B kiểm tra tồn kho và có thể tạo task retry khi dịch vụ kho tạm lỗi.
- Worker C ghi kết quả và phát notification sau khi commit.

Một task kiểm tra tồn kho có thể tạo nhiều child task. Notification được gửi bất đồng bộ.

### Yêu cầu

Thiết kế termination detector để batch chỉ báo thành công khi:
- Manifest đã được đọc hết.
- Tất cả task đơn hàng và child task đã kết thúc.
- Retry timer không còn pending.
- Notification callback đã hoàn tất hoặc được ghi vào durable outbox.
- Sink đã commit kết quả.
- Không còn message in-flight.

### Các bước triển khai

1. Đăng ký source/manifest trước khi bắt đầu đọc.
2. Gán run ID, epoch, task ID và parent task ID.
3. Tăng outstanding trước khi publish task/message.
4. Khi task tạo child, đăng ký child trước khi parent complete.
5. Theo dõi request async bằng lease/credit.
6. Ghi retry timer vào pending-work ledger.
7. Đánh dấu source complete khi manifest đã đọc hết và không còn quyền tạo task gốc.
8. Drain queue, child task và async operation.
9. Commit output/outbox rồi mới release completion credit.
10. Chỉ xác nhận SUCCEEDED khi source đóng, outstanding bằng 0 và sink commit hoàn tất.
11. Thử crash/retry/duplicate ack và worker failover.
12. Lưu final manifest gồm task counts, source range, commit ID và failure summary.

### Tiêu chí nghiệm thu

- Worker idle không làm batch kết thúc sớm.
- Task cha tạo child không tạo khoảng outstanding bằng 0.
- Async notification được tính đến khi hoàn tất hoặc được chuyển sang durable outbox.
- Retry timer được theo dõi và có thể hủy an toàn.
- Duplicate acknowledgment không làm sai bộ đếm.
- Worker cũ không thể commit sau failover.
- Batch lỗi được báo FAILED/PARTIAL theo policy, không báo SUCCEEDED chỉ vì hết task.
- Final manifest có thể dùng để audit và recovery.

## 20. Checklist trước khi triển khai termination detection

1. **Scope:** cần chốt toàn graph, batch, epoch, partition, key hay window?
2. **Sources:** mọi source và dynamic discovery đã đóng chưa?
3. **Tasks:** task queued, dispatched và running được theo dõi thế nào?
4. **Messages:** message in-flight và broker backlog có được tính không?
5. **Async:** Future, callback, network request và timer có giữ lease/credit không?
6. **Child work:** task cha đăng ký child trước khi complete không?
7. **Accounting:** duplicate ack, retry và task attempt được định danh ra sao?
8. **Algorithm:** dùng counter, credit, Dijkstra–Scholten, token hay snapshot?
9. **Failure:** worker chết, network partition và coordinator failover được xử lý thế nào?
10. **Fencing:** worker cũ có thể commit sau khi ownership chuyển không?
11. **Feedback:** có convergence condition, iteration limit hoặc cancellation không?
12. **Progress:** watermark/frontier và epoch completion có được theo dõi riêng?
13. **Durability:** output đã commit trước khi báo SUCCEEDED chưa?
14. **Observability:** có outstanding task, in-flight message, pending async và termination wait không?
15. **Recovery:** detector có thể khôi phục bookkeeping sau coordinator/process crash không?

Phát hiện termination trong graph phân tán là bài toán xác định đồng thời rằng không còn nguồn nào được phép tạo việc và không còn task, message, callback hay timer outstanding trong phạm vi đang xét. Trạng thái idle, queue rỗng, checkpoint thành công hoặc throughput bằng 0 chỉ là tín hiệu cục bộ. Bộ đếm/credit, acknowledgment theo lineage, token hoặc consistent snapshot cung cấp cơ chế phối hợp để đưa ra kết luận toàn cục. Với stream vô hạn, hãy xác định completion theo window, epoch hoặc partition; với graph hữu hạn, chỉ báo thành công sau khi mọi công việc đã drain và output được commit bền vững.
