# Mất sự kiện, gộp sự kiện và thứ tự thông báo

Một chương trình thường phản ứng với những thay đổi xảy ra bên ngoài nó: socket có dữ liệu, file thay đổi, timer hết hạn, process nhận signal, thiết bị phát interrupt, người dùng nhấn nút hoặc một service phát event. Các cơ chế thông báo giúp runtime đánh thức thành phần đang chờ để xử lý công việc.

Tuy nhiên, **một thông báo không nhất thiết tương ứng với đúng một sự kiện đã xảy ra**. Nhiều thông báo cùng loại có thể được gộp thành một; queue có thể đầy và làm mất thông báo; nhiều worker có thể xử lý theo thứ tự khác với thứ tự nhận; một notification có thể đến nhưng trạng thái nguồn đã thay đổi trước khi consumer kiểm tra.

Để thiết kế đúng, cần phân biệt:

- **Event occurrence:** sự việc hoặc chuyển đổi trạng thái đã xảy ra.
- **Event record:** bản ghi mô tả occurrence, có thể được lưu bền vững.
- **Signal/notification:** tín hiệu báo rằng consumer nên kiểm tra hoặc xử lý điều gì đó.
- **Current state:** trạng thái hiện tại của tài nguyên hoặc hệ thống.
- **Delivery/processing order:** thứ tự thông báo được chuyển tới và được xử lý.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các khái niệm áp dụng cho OS signal, interrupt, event loop, queue, timer, file watcher, message broker và hệ thống phân tán; semantics chính xác phụ thuộc nguồn thông báo và API.

## 1. Event, signal và notification khác nhau thế nào?

Các từ event, signal và notification đôi khi được dùng thay thế nhau trong tài liệu, nhưng nên phân biệt theo vai trò:

- **Event:** mô tả một điều đã xảy ra hoặc một thay đổi cần được xử lý. Event có thể là dữ liệu nghiệp vụ như OrderPaid, hoặc một thay đổi kỹ thuật như SocketReadable.
- **Signal:** một cơ chế báo hiệu hoặc yêu cầu xử lý. Trong OS, signal có thể là một loại thông báo bất đồng bộ gửi tới process/thread.
- **Notification:** lời báo cho consumer biết một điều kiện có thể đã thay đổi. Nó có thể chỉ là lời nhắc để đọc lại trạng thái nguồn.
- **Interrupt:** cơ chế phần cứng hoặc kiến trúc dùng để báo CPU/OS về một điều kiện cần chú ý. Driver thường xử lý interrupt rồi đưa công việc tiếp theo vào queue hoặc deferred work.

Một notification có thể đại diện cho nhiều event occurrence. Ngược lại, một event có thể tạo ra nhiều notification ở các tầng khác nhau.

Ví dụ: card mạng nhận nhiều packet. Phần cứng có thể gộp interrupt trong một khoảng ngắn; driver thức dậy rồi đọc nhiều packet từ receive ring. Ứng dụng không nhận một notification riêng cho từng packet ở tầng interrupt, nhưng packet vẫn được lưu trong buffer của thiết bị/driver theo cơ chế tương ứng.

## 2. Notification không phải lúc nào cũng là event record

Một thiết kế cần xác định notification mang thông tin đầy đủ hay chỉ báo có việc cần làm.

| Loại | Nội dung | Consumer cần làm gì? |
| --- | --- | --- |
| **Event record** | Mô tả occurrence cụ thể, có thể có ID, payload, timestamp và version. | Xử lý bản ghi đó; có thể lưu hoặc replay. |
| **Wake-up notification** | Báo rằng một điều kiện có thể đã thay đổi. | Đọc lại state hoặc queue nguồn. |
| **State snapshot** | Mô tả trạng thái tại một thời điểm. | Thay thế hoặc đối chiếu trạng thái cục bộ. |
| **Counter/aggregate** | Số lượng hoặc kết quả gộp nhiều occurrence. | Xử lý tổng hợp; không thể tái tạo mọi occurrence riêng lẻ. |

Ví dụ, thông báo “socket readable” thường không chứa toàn bộ byte đã đến. Nó báo rằng thao tác đọc có thể tiến triển. Consumer phải đọc socket cho tới khi không còn dữ liệu hoặc API báo cần chờ thêm.

Nếu coi wake-up notification là một event record độc lập, chương trình có thể giả định sai rằng mỗi lần nhận notification tương ứng một đơn vị dữ liệu.

## 3. Vì sao có thể mất thông báo?

Thông báo có thể bị mất ở nhiều tầng:

- Nguồn phát không lưu event, chỉ phát tín hiệu tạm thời.
- Queue có capacity hữu hạn và overflow policy loại bỏ message.
- Consumer chưa đăng ký hoặc đang bị dừng khi event xảy ra.
- Consumer crash sau khi nhận nhưng trước khi xử lý xong.
- Middleware hết thời gian lưu hoặc xóa message sau acknowledgement.
- OS coalesce các signal hoặc notification trùng loại.
- Buffer phần cứng/driver bị tràn.
- Network partition làm mất notification hoặc acknowledgement.
- Ứng dụng bỏ qua lỗi, timeout hoặc trạng thái overflow.

~~~mermaid
flowchart LR
    S["Event source"] --> N["Notification / queue"]
    N --> C["Consumer"]
    N --> X["Overflow / coalescing"]
    C --> F["Crash / timeout"]
    X --> L["Occurrence không được consumer thấy riêng lẻ"]
    F --> R["Cần retry, replay hoặc reconcile"]
~~~

“Mất notification” và “mất event occurrence” không luôn giống nhau. Nếu notification chỉ đánh thức consumer để đọc state, notification mất có thể không làm mất dữ liệu. Nếu queue chứa event record duy nhất và không có durable copy, overflow có thể làm mất chính event cần xử lý.

## 4. Coalescing: gộp nhiều thông báo thành một

**Coalescing** là việc kết hợp nhiều notification hoặc event cùng loại thành một đơn vị thông báo, thường nhằm giảm số lần wake-up, giảm queue pressure hoặc giữ lại trạng thái mới nhất.

Ví dụ:

- Nhiều thay đổi kích thước cửa sổ được gộp thành một notification resize.
- Nhiều cập nhật vị trí con trỏ được gộp để consumer chỉ nhận tọa độ mới nhất.
- Nhiều lần đánh thức timer gần nhau được gộp thành một lần xử lý.
- Nhiều lần báo socket readable được gộp thành một readiness notification.
- Nhiều signal chuẩn cùng loại đang pending có thể chỉ được biểu diễn bằng một trạng thái pending.

Coalescing có thể là đặc tính chủ ý của API, không phải lỗi. Nhưng nếu mỗi occurrence mang ý nghĩa nghiệp vụ riêng, gộp mà không lưu thông tin có thể làm mất dữ liệu.

~~~mermaid
flowchart TD
    A["Event A1"]
    B["Event A2"]
    C["Event A3"]
    A --> G["Coalescer"]
    B --> G
    C --> G
    G --> O["Một notification / aggregate"]
~~~

## 5. Các kiểu coalescing

Không phải mọi cách gộp đều giữ cùng loại thông tin.

| Kiểu gộp | Cách xử lý | Thông tin còn lại | Ví dụ |
| --- | --- | --- | --- |
| **Latest wins** | Giữ giá trị mới nhất. | State cuối cùng. | Tọa độ chuột, kích thước cửa sổ. |
| **Count aggregation** | Cộng số occurrence. | Tổng số lần. | Số packet hoặc số lần retry. |
| **Set union** | Hợp nhất các phần tử bị ảnh hưởng. | Tập đối tượng cần refresh. | Các file đã thay đổi. |
| **Range merge** | Gộp các khoảng liền kề/chồng lấn. | Phạm vi thay đổi. | Dirty memory ranges. |
| **Debounce** | Chờ một khoảng yên lặng rồi phát một lần. | Kết quả sau chuỗi cập nhật. | Tìm kiếm khi người dùng ngừng gõ. |
| **Throttle/sample** | Giới hạn tần suất phát. | Một phần mẫu theo thời gian. | Telemetry hoặc progress update. |
| **Logical aggregate** | Gộp theo quy tắc nghiệp vụ. | Kết quả tổng hợp. | Tổng số thay đổi theo entity. |

Chọn kiểu gộp phải dựa trên điều consumer cần biết. Nếu chỉ cần trạng thái mới nhất, latest-wins có thể phù hợp. Nếu cần biết đã xảy ra bao nhiêu lần, cần counter hoặc event log. Nếu cần xử lý mọi occurrence theo thứ tự, không được chỉ giữ giá trị cuối cùng.

## 6. Gộp event và gộp state có thể cho kết quả khác nhau

Giả sử một file thay đổi ba lần:

~~~text
size: 100 -> 120
size: 120 -> 80
size: 80  -> 140
~~~

Nếu consumer chỉ cần biết kích thước hiện tại, notification cuối cùng size = 140 có thể đủ. Nhưng nếu consumer cần tính tổng số byte được ghi, phân tích lịch sử hoặc audit, ba occurrence riêng biệt có ý nghĩa.

Tương tự, ba sự kiện tăng bộ đếm có thể được gộp thành count += 3 nếu phép toán cộng là phù hợp và không cần thứ tự từng lần. Nhưng nếu mỗi event có ID, actor hoặc side effect riêng, một tổng số không thể thay thế event records.

**Gộp state** thường giữ kết quả cuối hoặc tổng hợp có thể tính lại. **Gộp event** có thể loại bỏ thông tin về từng occurrence. Hãy xác định rõ thông tin nào được phép mất.

## 7. OS signal: signal chuẩn có thể bị coalesce

Trên hệ POSIX, **standard signals** có trạng thái pending theo từng loại signal. Nếu cùng một standard signal được phát nhiều lần trong lúc signal đó đang pending, các lần phát có thể được gộp; process không được bảo đảm nhận một lần handler invocation cho mỗi lần phát.

Ví dụ khái niệm:

~~~text
signal X arrives
signal X arrives again while X is pending
signal X arrives again while X is pending

pending state may still represent only: X is pending
~~~

Vì vậy, standard signal thường phù hợp để báo một điều kiện như “có yêu cầu reload” hoặc “hãy kiểm tra trạng thái”, không phù hợp để đếm chính xác mọi occurrence chỉ bằng số lần handler chạy.

Một số signal có semantics đặc biệt, và quy tắc cụ thể phụ thuộc POSIX cùng hệ điều hành. Không nên suy ra mọi signal trên mọi nền tảng đều có cùng hành vi coalescing.

## 8. Real-time signals và tín hiệu được queue

POSIX cung cấp **real-time signals** với semantics queueing khác standard signals. Nhiều instance của real-time signal có thể pending riêng biệt; chúng có thể mang payload nhỏ theo API và có quy tắc thứ tự giao nhận được tiêu chuẩn quy định.

Tuy nhiên, điều đó không có nghĩa signal queue là vô hạn:

- Hệ thống có giới hạn số signal pending hoặc tài nguyên liên quan.
- Việc gửi có thể thất bại khi vượt giới hạn.
- Thứ tự giữa các signal khác số hiệu có quy tắc riêng.
- Signal handler vẫn phải tuân thủ giới hạn thao tác an toàn trong ngữ cảnh bất đồng bộ.
- Một process cần xử lý việc signal đến dồn dập hoặc consumer chậm.

Nếu cần truyền một lượng lớn event có payload, queue hoặc IPC chuyên dụng thường dễ quản lý hơn signal. Signal thích hợp hơn cho notification nhỏ hoặc điều khiển process.

## 9. Event loop và readiness notification

Event loop thường chờ nhiều nguồn I/O hoặc timer rồi dispatch callback/task tương ứng. Một notification readiness có thể báo socket đọc được, ghi được hoặc có lỗi.

Readiness notification thường không đếm số byte hay số request. Nó chỉ báo rằng một thao tác có thể tiến triển tại thời điểm kiểm tra.

Ví dụ:

1. Socket nhận nhiều byte.
2. Runtime nhận một notification readable.
3. Callback đọc một phần dữ liệu.
4. Nếu vẫn còn dữ liệu, socket vẫn readable.
5. Event loop có thể báo lại hoặc callback phải tiếp tục đọc tùy mô hình API.

Nếu consumer giả định một notification chỉ có một message, dữ liệu có thể bị bỏ sót hoặc xử lý không hết.

## 10. Level-triggered và edge-triggered notification

Hai mô hình readiness phổ biến là **level-triggered** và **edge-triggered**.

- **Level-triggered:** notification tiếp tục được báo khi điều kiện vẫn đúng, ví dụ socket còn dữ liệu chưa đọc.
- **Edge-triggered:** notification chủ yếu báo khi trạng thái chuyển từ chưa sẵn sàng sang sẵn sàng. Consumer thường phải xử lý hết dữ liệu hiện có trước khi chờ edge tiếp theo.

~~~mermaid
flowchart TD
    A["Socket có dữ liệu"]
    A --> L["Level-triggered"]
    A --> E["Edge-triggered"]
    L --> L1["Còn dữ liệu: tiếp tục báo readiness"]
    E --> E1["Báo khi có chuyển trạng thái"]
    E1 --> E2["Consumer phải drain tới EAGAIN"]
~~~

Với edge-triggered API, nếu consumer chỉ đọc một phần rồi quay lại chờ mà không drain đến trạng thái would-block, phần dữ liệu còn lại có thể không tạo edge mới. Consumer có thể ngủ trong khi socket vẫn có dữ liệu.

Với level-triggered, notification lặp có thể xảy ra cho tới khi consumer xử lý hết điều kiện. Điều này đơn giản hơn ở một số trường hợp nhưng có thể tạo nhiều lần wake-up nếu consumer không tiến triển.

## 11. Lost wake-up: notification đến sai thời điểm

**Lost wake-up** xảy ra khi consumer kiểm tra điều kiện, nguồn thay đổi, notification được phát ở thời điểm không được quan sát đúng, rồi consumer đi ngủ dù điều kiện đã cần xử lý.

Một mẫu lỗi khái niệm:

~~~text
consumer:
    if queue_is_empty():
        sleep()

producer:
    enqueue(item)
    notify()
~~~

Nếu kiểm tra queue và chuyển sang trạng thái ngủ không được phối hợp nguyên tử với thao tác enqueue/notify, producer có thể phát notification ngay giữa hai bước. Consumer bỏ lỡ wake-up và ngủ trong khi queue đã có item.

Cách xử lý phụ thuộc primitive:

- Dùng condition variable với mutex và luôn kiểm tra predicate trong vòng lặp.
- Dùng semaphore/event primitive có semantics giữ lại tín hiệu phù hợp.
- Dùng queue có thao tác wait-and-pop nguyên tử theo hợp đồng.
- Dùng sequence/counter để phát hiện thay đổi kể cả khi wake-up được gộp.
- Thiết kế notification như lời nhắc đọc lại state thay vì coi nó là dữ liệu duy nhất.

### 11.1. Condition variable phải đi cùng predicate

Một condition variable không lưu một event record cho mỗi lần notify. Notify có thể xảy ra trước khi waiter chờ và không nhất thiết được giữ lại như token.

Mẫu sử dụng khái niệm:

~~~text
lock(mutex)
while not predicate():
    condition.wait(mutex)

consume_or_update_state()
unlock(mutex)
~~~

Producer cập nhật predicate dưới cùng mutex rồi notify. Wait phải phối hợp atomically giữa nhả mutex và chuyển sang chờ theo contract của primitive. Vòng while là cần thiết vì wake-up có thể là spurious hoặc điều kiện đã thay đổi trước khi waiter lấy lại lock.

Không nên dùng condition variable như một bộ đếm event nếu cần đếm chính xác số lần phát.

## 12. Queue overflow và chính sách khi đầy

Queue hữu hạn giúp giới hạn bộ nhớ nhưng tạo ra tình huống đầy. Khi producer nhanh hơn consumer trong thời gian đủ dài, hệ thống phải quyết định cách xử lý.

Các policy phổ biến:

- **Block producer:** chờ tới khi có chỗ.
- **Reject:** từ chối event mới và trả lỗi.
- **Drop newest:** bỏ event mới nhất.
- **Drop oldest:** bỏ event cũ nhất để ưu tiên dữ liệu mới.
- **Overwrite/coalesce:** thay nhiều event cũ bằng state mới hoặc aggregate.
- **Spill to disk:** ghi sang durable storage hoặc log.
- **Load shedding:** loại bỏ một phần công việc theo ưu tiên.
- **Fail closed/open:** dừng nhận hoặc tiếp tục hoạt động theo policy của hệ thống.

~~~mermaid
flowchart TD
    P["Producer phát event"]
    Q["Bounded event queue"]
    C["Consumer xử lý"]
    F{"Queue đầy?"}
    P --> Q
    Q --> C
    Q --> F
    F -->|"Không"| Q
    F -->|"Có"| B["Block / reject / drop / coalesce / persist"]
~~~

Policy phải phù hợp với ý nghĩa dữ liệu. Drop một progress update có thể chấp nhận được; drop một audit record hoặc lệnh thanh toán có thể vi phạm yêu cầu nghiệp vụ.

## 13. Backpressure và flow control

Backpressure giúp consumer báo rằng nó không thể nhận thêm công việc với tốc độ hiện tại. Producer có thể chờ, giảm tốc, gộp notification hoặc từ chối tạo thêm event.

Một hệ thống event cần xác định queue capacity và giới hạn tổng memory, producer có thể block hay phải trả về ngay, có nhiều producer với mức ưu tiên khác nhau không, event nào được phép drop/coalesce, có durable buffer khi consumer offline không, khi nào hệ thống phục hồi sau overflow và giới hạn số event đang xử lý đồng thời.

Backpressure không chỉ là tăng queue size. Queue lớn hơn có thể trì hoãn thời điểm overflow nhưng làm message age và memory tăng. Nếu tốc độ đầu vào lâu dài cao hơn tốc độ xử lý, cần giảm tải, scale consumer hoặc thay đổi cách thu thập dữ liệu.

## 14. Ordering: event được tạo, gửi, nhận và xử lý theo thứ tự nào?

Một hệ thống có nhiều khái niệm thứ tự:

1. **Occurrence order:** thứ tự event thực sự xảy ra tại nguồn.
2. **Creation order:** thứ tự event record được tạo.
3. **Enqueue order:** thứ tự được đưa vào queue.
4. **Delivery order:** thứ tự consumer nhận.
5. **Start order:** thứ tự handler bắt đầu chạy.
6. **Completion order:** thứ tự handler hoàn tất.
7. **Commit order:** thứ tự kết quả được ghi bền vững.

Các thứ tự này có thể khác nhau. Hai worker nhận event FIFO nhưng xử lý song song có thể hoàn tất ngược thứ tự. Một event được tạo trước có thể enqueue sau do scheduling hoặc network delay.

~~~mermaid
sequenceDiagram
    participant Q as Queue
    participant A as Worker A
    participant B as Worker B
    Q->>A: Event 1
    Q->>B: Event 2
    B->>B: Xử lý nhanh
    B-->>Q: Commit Event 2
    A->>A: Xử lý chậm
    A-->>Q: Commit Event 1
    Note over A,B: Completion/commit order khác delivery order
~~~

Khi nói FIFO, phải ghi rõ FIFO ở tầng nào và phạm vi nào: một producer, một queue, một partition, một key hay toàn hệ thống.

## 15. Thứ tự giữa nhiều producer

Một queue có thể duy trì thứ tự message nhận vào, nhưng nếu nhiều producer gửi đồng thời thì không nhất thiết có một thứ tự occurrence toàn cục rõ ràng.

Ví dụ, hai process cùng phát event cho một entity. Clock của hai máy có thể lệch; network delay có thể làm event đến ngược thứ tự; producer có thể retry event cũ sau event mới.

Một số cách giải quyết:

- Một sequencer cấp sequence number cho từng entity hoặc partition.
- Single-writer ownership cho mỗi key.
- Version number do nguồn state quản lý.
- Compare-and-swap hoặc optimistic concurrency khi commit.
- Causal metadata nếu cần xác định quan hệ phụ thuộc.
- Transaction log làm nguồn thứ tự chính thức.

Timestamp có thể hữu ích cho quan sát nhưng không luôn là bằng chứng về causal order. Hai máy có clock không đồng bộ có thể gắn timestamp khiến event xảy ra sau trông như xảy ra trước.

## 16. Causal order và total order

**Causal order** giữ quan hệ nhân quả: nếu event B được tạo ra do xử lý event A, hệ thống phải bảo toàn việc A đứng trước B trong phạm vi cần thiết.

**Total order** đặt mọi event trong một thứ tự duy nhất mà tất cả consumer liên quan đều đồng ý.

Không phải hệ thống nào cũng cần total order. Ví dụ, các cập nhật độc lập theo hai customer khác nhau có thể xử lý song song; chỉ các event cùng một customer cần thứ tự.

~~~mermaid
flowchart LR
    A["Event A"] -->|"causes"| B["Event B"]
    A --> C["Event C"]
    B --> D["Event D"]
    C --> D
    D --> E["Event E"]
~~~

Khi chỉ cần causal order, có thể partition theo entity hoặc dùng version/dependency. Total order thường đòi hỏi sequencer hoặc cơ chế đồng thuận và có thể giảm throughput/availability. Không nên áp đặt thứ tự toàn cục nếu invariant chỉ yêu cầu thứ tự cục bộ.

## 17. Sequence number và version để phát hiện mất hoặc đảo thứ tự

Một event record có thể mang sequence number tăng dần trong một phạm vi xác định.

~~~text
entity = account-42

Event(seq=101, type=Debited)
Event(seq=102, type=Credited)
Event(seq=103, type=Debited)
~~~

Consumer giữ sequence đã xử lý:

- Nhận đúng sequence kế tiếp: xử lý.
- Nhận sequence lớn hơn mong đợi: có thể thiếu event; chờ, retry hoặc yêu cầu replay.
- Nhận sequence nhỏ hơn hoặc bằng sequence đã commit: có thể là duplicate hoặc event cũ.
- Nhận cùng sequence nhưng payload khác: cần báo lỗi integrity/protocol.

Sequence number chỉ có ý nghĩa nếu phạm vi và cách cấp số rõ. Một counter riêng trên từng producer không tạo total order giữa nhiều producer. Khi sequence quay vòng hoặc reset, cần epoch/generation để phân biệt.

## 18. Event ID, deduplication và xử lý lặp

Notification hoặc event có thể được giao lại do retry, reconnect, broker redelivery hoặc consumer crash. Consumer cần biết một event đã được áp dụng hay chưa.

Một **event ID** ổn định có thể được lưu cùng kết quả xử lý. Khi nhận lại cùng ID, consumer phát hiện duplicate và tránh áp dụng side effect lần nữa.

Cần xác định:

- ID duy nhất trong phạm vi nào: toàn hệ thống, tenant, topic hay producer.
- Deduplication record được lưu bao lâu.
- Ghi ID và cập nhật state có cùng transaction không.
- Duplicate đến sau khi dedup record hết hạn được xử lý ra sao.
- Hai consumer cùng nhận một event có thể cùng commit không.

Deduplication chỉ đáng tin khi nó được phối hợp nguyên tử với side effect hoặc state update cần bảo vệ. Chỉ lưu ID sau khi thực hiện side effect có thể tạo cửa sổ crash khiến event được áp dụng hai lần.

## 19. At-most-once, at-least-once và exactly-once trong event delivery

Delivery semantics mô tả số lần một event có thể được chuyển hoặc xử lý theo một phạm vi giao thức.

- **At-most-once:** event không được giao lặp theo hợp đồng, nhưng có thể mất.
- **At-least-once:** hệ thống retry cho tới acknowledgement hoặc giới hạn dừng; consumer có thể nhận duplicate.
- **Effectively-once:** ứng dụng kết hợp idempotency, deduplication và transaction để kết quả nghiệp vụ tương đương một lần trong phạm vi xác định.
- **Exactly-once:** guarantee có phạm vi cụ thể trong một hệ thống hoặc transaction boundary; không tự bao trùm mọi side effect bên ngoài.

Một consumer có thể commit database rồi crash trước khi ack. Broker giao lại event. Nếu update database và lưu processed-event ID nằm trong cùng transaction, consumer có thể nhận ra duplicate và tránh áp dụng lần nữa.

Không nên hứa “exactly once” cho toàn bộ hệ thống nếu database, email provider, payment gateway và broker không cùng nằm trong một transaction protocol.

## 20. Event log bền vững và replay

Nếu không được phép mất occurrence, event cần được lưu ở một nơi bền vững trước hoặc trong quá trình thông báo. Consumer có thể đọc từ log/queue theo offset hoặc cursor và tiếp tục sau restart.

Một durable event log thường cung cấp:

- Event ID và sequence/offset.
- Thứ tự trong một partition hoặc log.
- Retention policy.
- Consumer offset/checkpoint.
- Replay từ vị trí đã lưu.
- Cơ chế replication và durability theo cấu hình.

Notification có thể chỉ báo “log có dữ liệu mới”. Consumer đọc các record từ offset đã commit tới head hiện tại. Nếu notification bị gộp hoặc mất, consumer vẫn có thể phát hiện backlog bằng cách kiểm tra log/offset.

Điều này tách **độ tin cậy của event record** khỏi **độ tin cậy của wake-up notification**. Notification có thể mất mà event vẫn còn trong log để replay.

## 21. Snapshot và event subscription không được có khoảng trống

Một race phổ biến xảy ra khi ứng dụng đọc snapshot hiện tại rồi mới đăng ký nhận event:

1. Đọc snapshot version 10.
2. State đổi lên version 11.
3. Ứng dụng đăng ký subscriber.
4. Event version 11 đã phát trước khi subscriber được đăng ký.
5. Consumer giữ snapshot version 10 và không nhận được thay đổi.

Cách thiết kế cần có ranh giới đồng bộ giữa snapshot và subscription, ví dụ:

- Đăng ký subscription kèm offset/version rồi đọc snapshot tương ứng.
- Lấy snapshot tại một watermark và replay event sau watermark.
- Dùng transaction hoặc API snapshot-plus-watch có semantics nguyên tử.
- Sau khi subscribe, đọc lại version và reconcile nếu phát hiện khoảng trống.

Không nên giả định “đọc snapshot xong rồi subscribe” là đủ để không mất cập nhật.

## 22. File watcher và event overflow

File watcher thường báo file hoặc directory đã thay đổi. Nhiều thay đổi nhanh có thể được gộp; queue notification có thể overflow; một số API chỉ báo rằng directory cần được quét lại.

Ví dụ trên Linux, inotify có thể trả thông báo overflow (IN_Q_OVERFLOW) khi queue không giữ được toàn bộ event. Khi gặp overflow, ứng dụng không thể tái dựng đầy đủ lịch sử chỉ từ notification còn lại; cần quét lại filesystem hoặc đối chiếu state từ nguồn tin cậy.

~~~mermaid
flowchart TD
    F["Nhiều thay đổi file"]
    F --> Q["Watcher event queue"]
    Q --> O{"Queue overflow?"}
    O -->|"Không"| E["Xử lý event"]
    O -->|"Có"| R["Đánh dấu state không chắc chắn"]
    R --> S["Rescan directory / reconcile"]
    S --> V["Cập nhật snapshot mới"]
~~~

File watcher event cũng có thể phản ánh thao tác ở mức filesystem thay vì một hành động nghiệp vụ duy nhất. Một lần lưu file có thể tạo nhiều event như create, write, rename hoặc metadata change tùy editor và filesystem.

Vì vậy, consumer thường nên debounce/coalesce event theo path rồi đọc lại trạng thái file hiện tại, nếu mục tiêu là đồng bộ nội dung mới nhất.

## 23. Timer, scheduler và gộp tick

Timer có thể phát notification định kỳ, nhưng nếu consumer bị bận trong nhiều chu kỳ, runtime có thể gộp tick hoặc chỉ báo rằng deadline đã qua. Không phải mọi timer API đều đảm bảo callback chạy một lần cho mỗi chu kỳ đã bỏ lỡ.

Cần phân biệt:

- **Fixed-rate:** lịch dựa trên mốc thời gian định kỳ.
- **Fixed-delay:** chờ một khoảng sau khi lần xử lý trước hoàn tất rồi mới lập lịch tiếp.
- **One-shot timer:** phát một lần tại hoặc sau deadline.
- **Coalesced timer:** cho phép hệ thống gộp các lần đánh thức gần nhau để giảm wake-up.
- **Missed tick policy:** bỏ tick, chạy bù, gộp số tick hoặc lập lịch lại.

Nếu timer dùng để refresh UI, latest-wins hoặc coalescing có thể phù hợp. Nếu timer đại diện cho khoản thanh toán định kỳ hoặc deadline nghiệp vụ, không nên dựa vào số lần callback chạy; cần lưu deadline/period và tính số kỳ đã đến hạn từ state bền vững.

## 24. Interrupt moderation và event batching ở tầng thiết bị

Một số thiết bị và driver gộp thông báo để giảm số lần CPU phải xử lý interrupt. NIC có thể phát interrupt sau khi nhận một nhóm packet hoặc sau một khoảng thời gian, thay vì phát một interrupt cho từng packet.

Điều này giúp giảm interrupt overhead nhưng có thể tăng latency cho packet đầu tiên trong batch. Driver thường đọc nhiều descriptor từ ring buffer sau một notification.

Mẫu tương tự xuất hiện trong:

- Disk I/O completion batching.
- GPU command completion.
- Timer coalescing.
- Batch dequeue từ message queue.
- Polling kết hợp notification.

Notification báo rằng có công việc trong ring/queue; số lượng work item thực tế phải được đọc từ cấu trúc dữ liệu nguồn. Không được coi số lần interrupt là số packet.

## 25. Chọn chính sách coalescing theo yêu cầu nghiệp vụ

Trước khi gộp, hãy hỏi:

1. Consumer cần biết từng occurrence hay chỉ state cuối?
2. Có thể tính lại aggregate từ nguồn dữ liệu không?
3. Event có side effect riêng như tính tiền, gửi email hoặc ghi audit không?
4. Có cần giữ actor, timestamp, thứ tự hoặc causality không?
5. Có thể drop event khi quá tải không?
6. Nếu mất notification, có nguồn state/log để reconcile không?
7. Coalescing có làm thay đổi invariant hoặc kết quả nghiệp vụ không?

Ví dụ:

| Loại dữ liệu | Chính sách có thể phù hợp | Lý do |
| --- | --- | --- |
| Mouse movement | Latest wins | Consumer thường cần vị trí mới nhất. |
| Window resize | Coalesce/debounce | Chỉ cần layout theo kích thước cuối sau burst. |
| File change notification | Set union + rescan | Cần biết path bị ảnh hưởng, nội dung đọc từ filesystem. |
| Telemetry sample | Sampling/aggregation | Có thể chấp nhận mất một phần độ chi tiết. |
| Payment event | Durable record + deduplication | Mỗi occurrence có ý nghĩa nghiệp vụ. |
| Audit/security event | Durable queue/log, overflow alert | Không được âm thầm bỏ mất record. |
| Socket readiness | Coalesce + drain I/O | Notification báo điều kiện; dữ liệu nằm trong socket buffer. |
| Timer cho deadline nghiệp vụ | Persist deadline + reconcile | Callback có thể trễ hoặc bị gộp. |

## 26. Chẩn đoán mất, gộp hoặc đảo thứ tự event

| Triệu chứng | Nguyên nhân có thể | Cần kiểm tra |
| --- | --- | --- |
| Chỉ nhận một signal dù phát nhiều lần | Standard signal coalescing hoặc pending state | Loại signal, trạng thái pending, API gửi |
| Event queue báo overflow | Producer vượt consumer hoặc capacity quá nhỏ | Queue depth, drop counter, consumer rate |
| Chỉ thấy state cuối cùng | Latest-wins/debounce/coalescing | Coalescer policy và event source |
| Socket readable nhưng không có một event cho mỗi packet | Readiness notification không phải packet record | Byte count, socket buffer, drain logic |
| Handler hoàn tất sai thứ tự | Nhiều worker xử lý song song | Start/commit order, partition/key |
| Consumer bỏ lỡ thay đổi sau snapshot | Khoảng trống giữa snapshot và subscribe | Version, offset, subscribe handshake |
| Timer callback ít hơn số chu kỳ | Missed-tick/coalescing policy | Timer API, scheduler delay, deadline |
| File watcher không phản ánh mọi thao tác | Event coalescing hoặc queue overflow | Overflow flag, rescan/reconcile |
| Event được xử lý hai lần | Redelivery/retry hoặc ack loss | Event ID, attempt, dedup transaction |
| Consumer ngủ dù queue có dữ liệu | Lost wake-up hoặc wait protocol sai | Predicate, mutex, wait/notify sequence |

Metric hữu ích gồm produced count, enqueued count, dropped/coalesced count, queue depth, oldest event age, delivered count, processed count, duplicate count, sequence gap, handler duration và commit offset.

## 27. Quy trình thiết kế event delivery

1. Xác định nguồn event và occurrence nào có ý nghĩa nghiệp vụ.
2. Phân biệt event record với wake-up notification.
3. Chọn nguồn state/log có thẩm quyền để reconcile.
4. Xác định event nào được phép coalesce, drop hoặc sample.
5. Chọn queue capacity và overflow policy.
6. Quy định backpressure và giới hạn công việc in-flight.
7. Xác định ordering cần thiết: per producer, per key, per partition hay total.
8. Dùng event ID, sequence/version và correlation ID khi cần.
9. Chọn delivery semantics và acknowledgement point.
10. Thiết kế deduplication/idempotency cùng transaction boundary.
11. Xử lý snapshot-plus-subscribe để không có khoảng trống.
12. Định nghĩa retry, replay, retention và recovery sau overflow.
13. Kiểm thử burst, consumer chậm, crash, duplicate và đảo thứ tự.
14. Theo dõi queue, drop, gap, age và processing latency trong production.

## 28. Những nhầm lẫn cần tránh

**“Mỗi notification tương ứng một event.”** Không. Notification có thể chỉ là wake-up hoặc có thể đã gộp nhiều occurrence.

**“Không nhận notification nghĩa là không có thay đổi.”** Không. Queue có thể overflow, signal có thể pending/coalesce hoặc consumer có thể bỏ lỡ wake-up.

**“Coalescing luôn làm mất dữ liệu.”** Không nhất thiết. Nếu consumer chỉ cần state cuối và nguồn state có thẩm quyền, coalescing có thể giữ đủ thông tin cần thiết.

**“Queue FIFO bảo đảm handler hoàn tất FIFO.”** Không. Worker chạy song song có thể hoàn tất hoặc commit ngược thứ tự.

**“Timestamp xác định chắc chắn causal order.”** Không. Clock có thể lệch; timestamp là dữ liệu thời gian, không tự chứng minh quan hệ nhân quả.

**“Condition variable lưu notification cho waiter tương lai.”** Không. Notify thường không phải token được lưu; cần bảo vệ predicate và wait protocol.

**“Standard signal có thể dùng làm bộ đếm event.”** Không. Nhiều signal cùng loại đang pending có thể bị coalesce.

**“Real-time signal queue là vô hạn.”** Không. Queue và tài nguyên hệ thống vẫn có giới hạn.

**“Edge-triggered notification sẽ báo lại nếu chưa đọc hết.”** Không nên giả định như vậy. Consumer thường phải drain tới trạng thái would-block theo contract API.

**“Exactly-once delivery giải quyết mọi duplicate side effect.”** Không. Guarantee có phạm vi; side effect ngoài transaction vẫn cần idempotency hoặc protocol phối hợp.

**“Tăng queue capacity giải quyết overload lâu dài.”** Không. Nếu producer nhanh hơn consumer liên tục, queue lớn chỉ trì hoãn overflow và làm tăng latency/memory.

## 29. Ghi nhớ

**Mất event**, **coalescing** và **đảo thứ tự** là những hành vi có thể xuất hiện ở bất kỳ tầng nào từ phần cứng, OS, runtime, queue tới hệ thống phân tán. Cần xác định thông báo là event record hay chỉ là lời nhắc để kiểm tra state.

Hãy nhớ:

1. **Notification không phải lúc nào cũng là record:** readiness, signal và wake-up có thể chỉ báo điều kiện đã thay đổi.
2. **Coalescing có nhiều dạng:** latest-wins, count, union, debounce và sampling giữ lại những thông tin khác nhau.
3. **Queue có thể overflow:** phải có backpressure, drop/reject policy, durable log hoặc cách reconcile.
4. **Ordering có phạm vi:** occurrence, enqueue, delivery, start, completion và commit order không giống nhau.
5. **Dùng ID và sequence:** phát hiện duplicate, gap và event cũ; đừng dựa riêng vào timestamp.
6. **Bảo vệ wait protocol:** tránh lost wake-up bằng predicate và primitive đồng bộ đúng cách.
7. **Có đường phục hồi:** replay, rescan, snapshot reconciliation và idempotency giúp khôi phục khi notification không đầy đủ.

Một hệ thống đáng tin cậy không cần giả định mọi notification đều được giao đúng một lần và đúng thứ tự. Nó cần xác định rõ thông tin nào có thể gộp hoặc mất, giữ event quan trọng ở nguồn bền vững, phát hiện khoảng trống và khôi phục state theo một giao thức có thể kiểm chứng. Những nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, không phụ thuộc ngôn ngữ lập trình.
