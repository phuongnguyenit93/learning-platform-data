# Vòng lặp sự kiện, hàng đợi và thứ tự xử lý công việc

Một chương trình có thể theo dõi nhiều kết nối mạng, timer, tác vụ nền và thông điệp cùng lúc. Thay vì dành một luồng hệ điều hành riêng để chờ từng sự kiện, runtime có thể dùng **vòng lặp sự kiện (event loop)** để nhận biết sự kiện nào đã sẵn sàng, đưa công việc tương ứng vào hàng đợi rồi lần lượt điều phối chúng. Cách tổ chức này giúp quản lý nhiều hoạt động bất đồng bộ, nhưng cũng đặt ra câu hỏi quan trọng: công việc nào được chạy trước, thứ tự nào được bảo đảm và điều gì xảy ra khi hàng đợi tăng nhanh hơn khả năng xử lý?

Bài thuộc chương **Bất đồng bộ** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là các cơ chế hỗ trợ chương trình và phần mềm nói chung khi thực thi, không thuộc riêng một ngôn ngữ lập trình. Vì vậy, bài trình bày nguyên lý chung của event loop, event source, queue, callback, continuation và scheduler; tên pha, loại queue và quy tắc ưu tiên cụ thể phụ thuộc runtime, thư viện I/O và hệ điều hành.

Sau bài học, bạn có thể:

- Giải thích event loop nhận sự kiện, đưa công việc vào queue và điều phối xử lý như thế nào.
- Phân biệt event source, event notification, task queue, callback queue và worker queue.
- Hiểu thứ tự FIFO, priority, thứ tự theo nguồn và giới hạn của bảo đảm ordering.
- Phân biệt mô hình I/O readiness với I/O completion.
- Giải thích run-to-completion, yield và vì sao callback dài làm loop phản hồi chậm.
- Nhận diện starvation, queue overload, timer drift và blocking trong event loop.
- Thiết kế backpressure, queue limit, fairness và chính sách shutdown.
- Đo queue delay, event-loop lag, callback duration và throughput để chẩn đoán.

## 1. Vòng lặp sự kiện là gì?

**Event loop** là một cơ chế điều phối lặp đi lặp lại: chờ hoặc nhận sự kiện, xác định công việc cần thực hiện, đưa công việc vào hàng đợi phù hợp và chạy công việc khi đến lượt.

Một vòng lặp khái niệm:

~~~text
while runtime_is_active:
    collect_ready_events()
    enqueue_corresponding_work()
    run_next_available_work()
    process_runtime_maintenance()
~~~

Đây là mô hình giải thích, không phải một API hay thuật toán bắt buộc. Runtime có thể có nhiều pha hơn, nhiều queue, nhiều event loop hoặc phối hợp event loop với worker pool.

### 1.1. Event loop làm gì?

Một event loop thường đảm nhiệm một số việc:

- Nhận thông báo từ hệ điều hành hoặc thành phần I/O.
- Nhận timer đã tới hạn.
- Nhận thông điệp nội bộ, tín hiệu hoặc completion notification.
- Đưa callback, task hoặc continuation vào hàng đợi.
- Chọn công việc tiếp theo theo chính sách.
- Gọi công việc và ghi nhận kết quả/lỗi.
- Tiếp tục chờ sự kiện mới khi không còn việc có thể chạy.

Event loop là cơ chế điều phối. Nó không nhất thiết tự thực hiện I/O vật lý hoặc chọn CPU logic; các thao tác đó có thể do kernel, thiết bị, worker thread hoặc dịch vụ khác đảm nhiệm.

### 1.2. Event loop không đồng nghĩa với một thread

Nhiều event loop chạy trên một OS thread, nhưng không phải mọi kiến trúc đều như vậy. Một hệ thống có thể có:

- Một loop đơn luồng cho một miền sự kiện.
- Nhiều loop, mỗi loop gắn với một worker.
- Loop điều phối task lên một thread pool.
- Nhiều loop phối hợp qua message queue.

Do đó, cần xác định event loop cụ thể đang chạy ở đâu và queue nào thuộc quyền sở hữu của loop đó.

## 2. Event source và event notification

**Event source** là nơi phát sinh sự kiện hoặc trạng thái cần được xử lý. **Event notification** là thông tin cho biết sự kiện đã xảy ra hoặc một thao tác đã đạt trạng thái cần quan tâm.

Các nguồn sự kiện thường gặp:

- Socket có dữ liệu để đọc hoặc có thể ghi.
- Thao tác đọc/ghi bất đồng bộ đã hoàn tất.
- Timer tới hạn.
- Thông điệp đến từ queue hoặc process khác.
- Tác vụ nền hoàn tất.
- Tín hiệu hệ thống hoặc thay đổi trạng thái thiết bị.
- Yêu cầu hủy hoặc shutdown.

Thông báo sự kiện không nhất thiết chứa toàn bộ dữ liệu. Có trường hợp nó chỉ báo rằng ứng dụng nên thử đọc socket; có trường hợp nó mang theo kết quả I/O đã hoàn tất.

### 2.1. Sự kiện và công việc xử lý là hai thứ khác nhau

Một socket có dữ liệu có thể phát sinh notification. Runtime sau đó tạo hoặc đánh thức task xử lý dữ liệu. Task đó mới là công việc được thực thi.

~~~mermaid
flowchart LR
    A["Event source: socket"] --> B["Event notification"]
    B --> C["Event loop / dispatcher"]
    C --> D["Queue callback hoặc task"]
    D --> E["Worker thực thi công việc"]
~~~

Một notification có thể dẫn tới nhiều bước xử lý; nhiều notification cũng có thể được gộp hoặc cùng đánh thức một task. Chi tiết phụ thuộc API và cách runtime quản lý trạng thái.

### 2.2. Notification có thể bị gộp hoặc lặp

Không phải mọi event API đều cung cấp một thông báo riêng cho từng thay đổi nhỏ. Một số API báo trạng thái hiện tại, có thể gộp nhiều lần thay đổi thành một notification. Một số API completion cung cấp một kết quả cho mỗi thao tác đã gửi.

Ứng dụng cần theo hợp đồng của nguồn sự kiện:

- Có cần đọc hết dữ liệu hiện có trước khi chờ tiếp không?
- Một notification có thể đại diện cho nhiều sự kiện không?
- Có thể nhận notification lặp không?
- Có cần xác nhận hoặc acknowledge sau khi xử lý không?

Không nên giả định số notification luôn bằng số thao tác hoặc số đơn vị dữ liệu.

## 3. Hàng đợi trong event loop

**Queue** lưu các đơn vị công việc đang chờ được xử lý. Runtime có thể dùng một queue chung hoặc nhiều queue cho từng loại công việc.

Một số loại queue thường gặp:

- **I/O event queue:** thông báo về trạng thái hoặc kết quả I/O.
- **Task/callback queue:** công việc đã sẵn sàng để chạy.
- **Timer queue:** timer đang chờ tới hạn.
- **Completion queue:** kết quả của thao tác bất đồng bộ đã hoàn tất.
- **Microtask/deferred queue:** công việc ngắn được xử lý ở một điểm ưu tiên hoặc pha cụ thể trong một số runtime.
- **Worker queue:** task chờ thread pool hoặc executor.

Đây là các vai trò khái niệm; một runtime có thể dùng cấu trúc dữ liệu khác hoặc gộp nhiều loại vào cùng một queue.

### 3.1. Queue và scheduler

Queue giữ công việc đang chờ; scheduler/dispatcher quyết định công việc nào được lấy ra và chạy tiếp. Một queue FIFO có thể vẫn chịu chính sách ưu tiên ở tầng khác. Ngược lại, một scheduler có thể chọn từ nhiều queue theo trọng số hoặc mức ưu tiên.

### 3.2. Một queue hay nhiều queue?

Một queue chung dễ hiểu và có thể giữ thứ tự FIFO toàn cục, nhưng nhiều producer có thể tranh chấp khi thêm/lấy phần tử. Nhiều queue theo loại sự kiện hoặc theo worker có thể giảm contention và hỗ trợ ưu tiên, nhưng thứ tự toàn cục khó xác định hơn.

| Cách tổ chức | Lợi ích | Đánh đổi |
|---|---|---|
| Một queue chung | Quy tắc lấy việc đơn giản; có thể giữ FIFO chung | Có thể thành điểm tranh chấp; khó phân biệt loại công việc |
| Nhiều queue theo loại | Có thể ưu tiên I/O, timer hoặc task cụ thể | Cần chính sách chọn giữa các queue |
| Queue cục bộ theo worker | Giảm tranh chấp và tăng locality | Thứ tự toàn cục không còn đơn giản |
| Priority queue | Xử lý công việc quan trọng sớm | Có nguy cơ starvation cho mức ưu tiên thấp |

## 4. Một chu kỳ event loop

Một event loop có thể được mô tả bằng các pha khái niệm:

1. **Collect:** thu thập notification đã sẵn sàng hoặc completion đã tới.
2. **Enqueue:** chuyển notification thành task/callback hoặc đánh thức continuation.
3. **Dispatch:** chọn công việc theo chính sách queue và scheduler.
4. **Execute:** chạy callback/task trong giới hạn được phép.
5. **Maintenance:** cập nhật timer, timeout, trạng thái và công việc nội bộ.
6. **Wait:** nếu không còn công việc chạy được, chờ event tiếp theo.

~~~mermaid
flowchart TD
    A["Bắt đầu vòng lặp"] --> B["Thu thập sự kiện"]
    B --> C["Đưa công việc vào queue"]
    C --> D{"Có công việc runnable?"}
    D -- "Có" --> E["Chọn theo chính sách scheduler"]
    E --> F["Chạy callback / task"]
    F --> G["Cập nhật trạng thái và kết quả"]
    G --> B
    D -- "Không" --> H["Chờ I/O, timer hoặc notification"]
    H --> B
~~~

Không có một thứ tự pha chung cho mọi runtime. Ví dụ, một số runtime xử lý timer trước I/O, một số có pha riêng cho deferred callback, và một số dùng nhiều queue ưu tiên. Khi cần bảo đảm ordering, phải đọc hợp đồng của runtime cụ thể.

### 4.1. Không phải mọi event đều chạy ngay khi đến

Notification có thể đã sẵn sàng nhưng event loop đang chạy callback khác. Công việc mới phải đợi callback hiện tại kết thúc hoặc tới điểm yield. Vì vậy, “event đã xảy ra” không đồng nghĩa “callback đã bắt đầu chạy”.

## 5. FIFO và các quy tắc thứ tự

**FIFO (First In, First Out)** nghĩa là phần tử được đưa vào trước sẽ được lấy ra trước trong cùng một hàng đợi FIFO, theo cách queue xác định thứ tự enqueue.

Tuy nhiên, FIFO chỉ bảo đảm thứ tự trong phạm vi của queue và theo quy tắc enqueue. Nó không tự tạo ra thứ tự toàn cục giữa nhiều nguồn sự kiện.

### 5.1. FIFO trong một queue

~~~text
Enqueue: A → B → C
Dequeue: A → B → C
~~~

Nếu queue có một producer và một consumer, thứ tự có thể dễ quan sát. Với nhiều producer đồng thời, thứ tự enqueue được xác định theo điểm đồng bộ của queue; không nhất thiết trùng với thời điểm producer bắt đầu gửi.

### 5.2. Nhiều queue không có thứ tự toàn cục mặc định

Giả sử có queue timer, queue I/O và queue callback. Một timer và một I/O notification có thể cùng sẵn sàng. Runtime chọn cái nào trước phụ thuộc chính sách của loop; FIFO riêng trong từng queue không xác định thứ tự giữa chúng.

### 5.3. Thứ tự gửi và thứ tự hoàn tất

Nếu hai thao tác I/O được gửi theo thứ tự A rồi B, không có nghĩa B luôn hoàn tất sau A. Thời gian xử lý phụ thuộc mạng, thiết bị, server và scheduler. Nếu ứng dụng cần thứ tự kết quả, nó phải tự đồng bộ hoặc đánh số phiên bản.

### 5.4. Ordering guarantee cần được phát biểu chính xác

Một hệ thống có thể bảo đảm:

- Thứ tự FIFO trong cùng một queue.
- Thứ tự xử lý theo một producer hoặc một partition.
- Thứ tự phát thông điệp của một kết nối.
- Thứ tự hoàn tất theo sequence number do ứng dụng kiểm soát.
- Một quan hệ happens-before giữa hai thao tác đã được đồng bộ.

Không nên suy ra:

- Mọi callback đều chạy theo thứ tự thời gian event phát sinh.
- Các event từ nhiều nguồn có một thứ tự toàn cục.
- Task được submit trước sẽ hoàn tất trước.
- Hai callback trên hai worker không thể chạy song song.

## 6. Happens-before và thứ tự quan sát được

Trong hệ thống đồng thời, **happens-before** mô tả quan hệ thứ tự được bảo đảm giữa các thao tác. Nếu thao tác B phụ thuộc vào kết quả A, ứng dụng cần một cơ chế tạo quan hệ đồng bộ hoặc truyền thông điệp để B quan sát được kết quả đã công bố.

Ví dụ:

~~~text
Producer:
    ghi dữ liệu
    gửi message M

Consumer:
    nhận message M
    đọc dữ liệu đã công bố
~~~

Nếu queue và API message có hợp đồng đồng bộ phù hợp, thao tác gửi/nhận có thể tạo quan hệ công bố dữ liệu. Nhưng nếu hai task chỉ cùng truy cập một biến mà không đồng bộ, thứ tự callback không tự bảo đảm dữ liệu nhìn thấy nhất quán.

### 6.1. Event ordering không thay thế đồng bộ dữ liệu

Một event loop đơn luồng có thể tuần tự chạy callback, nhưng dữ liệu vẫn có thể được thay đổi bởi worker thread hoặc process khác. Khi nhiều luồng cùng truy cập dữ liệu, cần khóa, atomic, message passing hoặc primitive đồng bộ phù hợp.

### 6.2. Sequence number và reorder buffer

Nếu kết quả cần được phát theo thứ tự yêu cầu ban đầu nhưng xử lý có thể hoàn tất không theo thứ tự, ứng dụng có thể:

1. Gán sequence number khi nhận công việc.
2. Cho phép xử lý đồng thời.
3. Lưu kết quả theo sequence number khi hoàn tất.
4. Chỉ phát các kết quả liên tiếp tiếp theo đang sẵn sàng.

Cách này giữ thứ tự đầu ra nhưng có thể làm kết quả sau phải chờ một công việc trước bị chậm. Đây là đánh đổi giữa ordering và latency.

## 7. Run-to-completion và callback ngắn

Trong nhiều event loop, một callback được chạy đến khi kết thúc hoặc chủ động yield. Loop không chen một callback khác vào giữa một đoạn callback đồng bộ thông thường.

Đặc tính này thường được gọi là **run-to-completion**.

### 7.1. Lợi ích

- Callback có thể xử lý một đoạn logic liên tục mà không bị callback khác của cùng loop xen vào.
- Giảm một số dạng race trong trạng thái chỉ được truy cập bởi loop đó.
- Dễ tổ chức state machine và xử lý message tuần tự.

### 7.2. Giới hạn

Run-to-completion không có nghĩa callback không thể bị OS preempt ở cấp thread. Nó chỉ mô tả quy tắc dispatch của event loop: loop không tự chuyển sang callback khác trong khi callback hiện tại chưa nhường quyền hoặc kết thúc.

Nếu callback chạy quá lâu:

- Event khác không được dispatch.
- Timer có thể bị trễ.
- I/O notification có thể chờ trong queue.
- Latency của mọi công việc dùng chung loop tăng.

### 7.3. Chia nhỏ công việc dài

Một phép tính CPU dài có thể được chia thành nhiều đơn vị nhỏ và đưa phần tiếp theo về queue sau mỗi đơn vị. Hoặc chuyển phần tính toán sang worker pool rồi gửi kết quả về loop.

~~~text
process_large_input(input):
    while has_more_chunks(input):
        process_one_chunk(input)
        if should_yield():
            enqueue_continuation()
            return
    publish_result()
~~~

Việc chia nhỏ cải thiện khả năng phản hồi nhưng tăng chi phí scheduling và có thể làm phức tạp trạng thái tiếp tục. Kích thước chunk cần được đo theo workload.

## 8. Microtask, deferred work và queue ưu tiên

Một số runtime phân biệt queue công việc thông thường với queue dành cho công việc ngắn cần xử lý ở một điểm cụ thể sau callback hiện tại. Nhóm này có thể được gọi là microtask, deferred callback hoặc tên tương tự.

Điểm quan trọng không phải tên gọi mà là **quy tắc khi nào queue đó được xử lý so với các queue khác**.

### 8.1. Vì sao có queue ưu tiên?

Runtime có thể cần xử lý một số công việc trước khi nhận callback tiếp theo, ví dụ:

- Tiếp tục một chuỗi promise/future.
- Hoàn tất cập nhật trạng thái nội bộ.
- Chạy continuation sau khi thao tác bất đồng bộ hoàn tất.
- Xử lý callback có quan hệ phụ thuộc gần với công việc vừa kết thúc.

### 8.2. Ưu tiên cao có thể gây starvation

Nếu runtime luôn làm rỗng queue ưu tiên cao trước khi xử lý queue thường, một luồng công việc liên tục tạo thêm việc ưu tiên cao có thể khiến callback thường bị trì hoãn rất lâu.

Một runtime có thể giới hạn số công việc ưu tiên xử lý trong một lượt, xen kẽ các queue hoặc dùng ngân sách thời gian. Nhưng không có chính sách chung cho mọi hệ thống.

### 8.3. Không nên giả định semantics giữa runtime giống nhau

Tên microtask, deferred task hay immediate callback có thể mang semantics khác nhau giữa các nền tảng. Cần tìm hiểu:

- Queue được xử lý ở pha nào?
- Có được drain toàn bộ queue trước khi quay lại I/O không?
- Task mới thêm vào queue có được chạy trong cùng lượt không?
- Có giới hạn số lượng hoặc thời gian không?
- Queue đó có thể làm timer/I/O bị đói không?

## 9. Readiness-based và completion-based I/O

Event loop có thể phối hợp I/O theo hai mô hình phổ biến. Chúng khác nhau ở nội dung notification.

### 9.1. Readiness-based

Notification báo rằng một tài nguyên I/O đang ở trạng thái có thể thực hiện thao tác mà không phải chờ theo điều kiện hiện tại. Ví dụ, socket có dữ liệu để đọc hoặc có thể ghi thêm.

Ứng dụng vẫn phải thực hiện thao tác đọc/ghi và kiểm tra kết quả. Một lần đọc có thể chỉ lấy được một phần dữ liệu; socket có thể lại trở thành trạng thái cần chờ.

### 9.2. Completion-based

Notification báo rằng thao tác I/O đã hoàn tất và cung cấp kết quả hoặc trạng thái hoàn tất. Ứng dụng xử lý kết quả đó, thay vì chỉ nhận tín hiệu “có thể thử”.

### 9.3. So sánh

| Khía cạnh | Readiness-based | Completion-based |
|---|---|---|
| Notification có nghĩa | Có thể thực hiện I/O | I/O đã hoàn tất |
| Bước tiếp theo | Ứng dụng gọi read/write | Ứng dụng xử lý kết quả completion |
| Trạng thái dữ liệu | Có thể chỉ sẵn sàng một phần | Có kết quả của thao tác đã gửi |
| Cần chú ý | Đọc/ghi một phần, thử lại, edge/level semantics | Ownership buffer, lifetime request, completion đúng một lần |

Không nên dùng chung một cách xử lý cho cả hai mô hình. Runtime và API hệ điều hành quyết định notification biểu diễn readiness hay completion.

## 10. Timer và độ chính xác thời gian

Event loop thường quản lý timer bằng một cấu trúc theo thời hạn như heap, wheel hoặc queue. Khi thời hạn tới, callback timer được đưa vào queue runnable.

**Timer tới hạn không có nghĩa callback bắt đầu chạy chính xác tại thời điểm đó.** Nếu loop đang chạy callback dài hoặc queue đang đông, timer có thể bị trễ.

### 10.1. Timer delay và timer deadline

- **Delay:** yêu cầu chạy sau một khoảng thời gian tối thiểu tính từ lúc đăng ký.
- **Deadline:** thời điểm tuyệt đối mà công việc cần được xử lý hoặc hết giá trị.

Nếu callback bị trễ, runtime có thể chạy ngay khi có cơ hội hoặc áp dụng chính sách bỏ qua/gộp lần timer tùy loại timer.

### 10.2. Repeating timer

Timer lặp có thể được lên lịch theo:

- Thời điểm callback trước bắt đầu.
- Thời điểm callback trước kết thúc.
- Mốc thời gian cố định độc lập với thời gian xử lý.

Ba cách này tạo hành vi khác nhau. Nếu callback lâu hơn chu kỳ timer, có thể xảy ra drift, bỏ lượt hoặc nhiều lần đến hạn dồn lại, tùy chính sách.

### 10.3. Monotonic clock

Đo khoảng thời gian và deadline thường cần đồng hồ monotonic, không bị nhảy lùi/tiến do đồng bộ giờ hệ thống. Đồng hồ lịch (wall clock) phù hợp cho thời điểm ngày giờ nhưng có thể thay đổi theo điều chỉnh thời gian.

Runtime/API cụ thể quyết định clock nào được dùng. Khi tính timeout, nên dùng cùng một miền thời gian theo hợp đồng của nền tảng.

## 11. Fairness, starvation và event-loop lag

Một event loop có thể có nhiều queue và nhiều nguồn công việc. Nếu một queue hoặc callback liên tục chiếm lượt, công việc khác có thể phải chờ lâu.

### 11.1. Fairness

**Fairness** là mức độ các công việc có cơ hội được xử lý theo chính sách. Công bằng không nhất thiết có nghĩa mọi queue nhận số lượt bằng nhau; hệ thống có thể ưu tiên I/O quan trọng hoặc deadline gần.

### 11.2. Starvation

**Starvation** xảy ra khi một công việc liên tục không được chọn hoặc không có cơ hội tiến triển vì queue khác, callback dài hoặc mức ưu tiên cao hơn chiếm tài nguyên.

Ví dụ:

- Queue ưu tiên cao luôn có việc mới nên queue thường không được xử lý.
- Một callback đồng bộ dài giữ loop trong nhiều giây.
- Worker pool dùng chung cho loop bị chiếm bởi blocking task.
- Một producer liên tục thêm việc nhanh hơn consumer có thể xử lý.

### 11.3. Event-loop lag

Event-loop lag là độ trễ giữa thời điểm loop đáng lẽ có thể xử lý một việc và thời điểm thực tế nó được xử lý, theo cách đo của công cụ. Có thể đo bằng timer định kỳ hoặc timestamp tại các điểm enqueue/dispatch.

Lag tăng có thể do:

- Callback CPU dài.
- Blocking I/O trên loop.
- Queue backlog.
- Garbage collection hoặc công việc runtime tạm dừng.
- CPU quota/throttling hoặc host contention.
- Ưu tiên queue không cân bằng.

Không nên quy mọi event-loop lag cho GC hoặc CPU; cần đối chiếu trace và trạng thái worker.

## 12. Blocking trong event loop

Một thao tác blocking giữ OS thread của loop cho đến khi thao tác hoàn tất. Trong thời gian đó, loop không thể dispatch callback khác trên cùng thread.

Các thao tác dễ gây vấn đề:

- Đọc tệp đồng bộ hoặc truy vấn mạng blocking.
- Chờ khóa hoặc semaphore.
- Chạy phép tính CPU dài.
- Chờ task khác bằng join đồng bộ.
- Gọi thư viện native có thời gian chờ không giới hạn.

### 12.1. Đưa blocking work ra worker pool

Một mô hình thường dùng:

~~~mermaid
flowchart TD
    A["Event loop nhận request"] --> B["Gửi blocking work tới worker pool"]
    B --> C["Worker thực hiện thao tác"]
    C --> D["Worker công bố completion"]
    D --> E["Event loop nhận kết quả"]
    E --> F["Tiếp tục callback/task"]
~~~

Việc này giữ loop phản hồi tốt hơn, nhưng worker pool có giới hạn. Nếu tất cả worker đều bị block, task mới vẫn có thể chờ lâu. Cần giới hạn concurrency và theo dõi queue worker.

### 12.2. Không phải async luôn không dùng thread

API bất đồng bộ có thể được triển khai bằng notification kernel, completion port, thread pool hoặc một kết hợp. Ứng dụng cần quan tâm hợp đồng: thao tác có block caller không, cancellation ra sao, kết quả được công bố ở đâu và buffer được giữ trong bao lâu.

## 13. Backpressure và queue có giới hạn

Nếu producer tạo công việc nhanh hơn consumer xử lý, queue tăng. Một queue không giới hạn có thể biến quá tải tạm thời thành vấn đề bộ nhớ và latency kéo dài.

### 13.1. Queue bounded

Queue bounded đặt giới hạn số phần tử hoặc tổng dung lượng. Khi queue đầy, hệ thống cần chính sách:

- Producer chờ đến khi có chỗ.
- Từ chối công việc mới.
- Bỏ công việc cũ hoặc mới theo chính sách được định nghĩa.
- Gộp nhiều công việc thành một.
- Chuyển sang một vùng lưu trữ bền vững nếu workload yêu cầu.

### 13.2. Backpressure

Backpressure truyền tín hiệu từ consumer về producer để giảm tốc hoặc ngừng gửi thêm công việc. Nó giúp tốc độ nhận việc phù hợp hơn với năng lực xử lý.

### 13.3. Load shedding

Khi hệ thống quá tải, load shedding có thể từ chối công việc không quan trọng hoặc đã quá deadline để bảo vệ công việc còn có thể hoàn tất đúng hạn.

Không nên bỏ message tùy tiện nếu message đại diện cho giao dịch đã cam kết. Cần có acknowledgement, retry, dead-letter hoặc cơ chế phục hồi phù hợp với semantics dữ liệu.

### 13.4. Queue depth và queue age

Queue depth cho biết số công việc đang chờ; queue age cho biết công việc đã chờ bao lâu. Hai chỉ số bổ sung cho nhau: queue có thể không lớn nhưng có một task bị kẹt lâu, hoặc queue lớn nhưng consumer xử lý rất nhanh.

## 14. Ordering khi xử lý song song

Event loop đơn luồng có thể chạy callback tuần tự, nhưng nhiều event loop hoặc worker pool có thể xử lý task đồng thời. Khi đó, thứ tự bắt đầu và hoàn tất có thể khác nhau.

### 14.1. Thứ tự nhận, bắt đầu và hoàn tất

Ba mốc cần phân biệt:

1. **Arrival/enqueue order:** thứ tự công việc được ghi nhận vào queue.
2. **Start order:** thứ tự worker bắt đầu xử lý.
3. **Completion order:** thứ tự công việc hoàn tất.

Với một FIFO queue và một consumer tuần tự, ba thứ tự có thể trùng nhau trong phạm vi queue đó. Với nhiều consumer, completion order thường có thể khác start order.

### 14.2. Giữ thứ tự theo key hoặc partition

Một hệ thống có thể phân công các công việc cùng key vào cùng partition/consumer để giữ thứ tự tương đối trong một nhóm, đồng thời xử lý các nhóm khác song song.

Ví dụ, cập nhật cùng một tài khoản được xử lý tuần tự, nhưng các tài khoản khác nhau được xử lý song song. Cách này cần bảo đảm mọi công việc cùng key thực sự đi qua cùng miền tuần tự.

### 14.3. Ordered output có chi phí

Nếu kết quả phải phát theo thứ tự đầu vào, hệ thống có thể giữ các kết quả hoàn tất sớm trong buffer cho tới khi kết quả trước đó sẵn sàng. Một task chậm có thể làm các kết quả sau bị giữ lại, tạo head-of-line blocking và tăng memory usage.

Chỉ nên giữ thứ tự toàn cục khi nghiệp vụ yêu cầu. Nếu kết quả độc lập, cho phép hoàn tất không theo thứ tự có thể cải thiện latency và throughput.

## 15. Hủy, lỗi và shutdown của event loop

Event loop cũng cần quản lý task đã xếp hàng, task đang chạy và event source đang đăng ký khi ứng dụng dừng.

### 15.1. Hủy task còn trong queue

Task chưa bắt đầu có thể được đánh dấu cancelled hoặc loại khỏi queue nếu cấu trúc cho phép. Nếu không thể xóa trực tiếp, dispatcher có thể kiểm tra trạng thái khi lấy task ra và bỏ qua công việc đã hủy.

### 15.2. Lỗi trong callback

Runtime cần quy định lỗi callback được xử lý thế nào:

- Gửi tới error handler của loop.
- Gắn với task/future để caller nhận khi await/join.
- Ghi log và tiếp tục loop.
- Làm scope hoặc process chuyển sang trạng thái lỗi.

Một callback lỗi không nên âm thầm làm loop ngừng hoạt động trừ khi đó là chính sách được thiết kế.

### 15.3. Shutdown có trật tự

Một trình tự shutdown khái niệm:

1. Ngừng nhận công việc mới.
2. Ngừng đăng ký hoặc đóng event source phù hợp.
3. Quyết định drain queue hay hủy công việc đang chờ.
4. Gửi tín hiệu hủy cho task đang chạy nếu cần.
5. Chờ worker và callback cleanup trong grace period.
6. Thu thập lỗi/kết quả còn lại.
7. Đóng tài nguyên runtime và kết thúc loop.

Nếu loop dừng trước khi xử lý completion cần thiết, task có thể bị bỏ dở hoặc tài nguyên không được giải phóng. Shutdown cần phối hợp với ownership và cancellation của task.

## 16. Ví dụ tổng hợp: máy chủ xử lý kết nối

Một máy chủ nhận kết nối từ nhiều client. Event loop theo dõi socket; khi có dữ liệu, nó tạo task xử lý request. Một số bước cần đọc tệp hoặc gọi dịch vụ bên ngoài.

~~~mermaid
flowchart TD
    A["Socket có dữ liệu / completion"] --> B["Event loop nhận notification"]
    B --> C["Enqueue request task"]
    C --> D["Dispatcher chọn task"]
    D --> E["Parse và validate"]
    E --> F{"Có blocking work?"}
    F -- "Có" --> G["Gửi sang worker pool"]
    G --> H["Worker thực hiện I/O hoặc CPU work"]
    H --> I["Completion được đưa về loop"]
    F -- "Không" --> I
    I --> J["Tạo response"]
    J --> K["Queue write / gửi dữ liệu"]
~~~

### 16.1. Khi tải tăng

Nếu request đến nhanh hơn khả năng xử lý:

- Queue request tăng.
- Worker pool có thể đầy.
- Event loop có thể mất thời gian dispatch callback.
- Buffer socket và buffer ứng dụng có thể tăng.
- Client timeout rồi retry, làm tải tiếp tục tăng.

### 16.2. Biện pháp kiểm soát

- Giới hạn số request đang xử lý đồng thời.
- Đặt queue limit và backpressure.
- Tách CPU-bound và blocking I/O sang executor phù hợp.
- Dùng deadline xuyên suốt request.
- Giảm callback dài trên event loop.
- Theo dõi queue age, loop lag, worker saturation và dependency latency.
- Từ chối sớm request đã quá deadline hoặc không còn khả năng hoàn tất.

### 16.3. Ordering theo kết nối

Nếu giao thức yêu cầu xử lý message trong một kết nối theo thứ tự, server có thể dùng queue riêng theo connection hoặc một state machine tuần tự cho từng kết nối. Các kết nối khác vẫn có thể xử lý song song.

Không nên giả định queue toàn cục FIFO là đủ nếu nhiều worker cùng xử lý message của một kết nối.

## 17. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Event loop là một thread.” | Nhiều loop chạy trên một thread, nhưng kiến trúc cũng có thể dùng nhiều loop/worker. |
| “Event xảy ra thì callback chạy ngay.” | Callback có thể phải chờ loop kết thúc việc hiện tại và dispatch queue. |
| “FIFO bảo đảm thứ tự toàn cục.” | FIFO thường chỉ áp dụng trong cùng queue và theo thứ tự enqueue của queue. |
| “Gửi I/O trước thì hoàn tất trước.” | Thời gian hoàn tất phụ thuộc tài nguyên và hệ thống bên ngoài. |
| “Timer tới hạn là callback chạy đúng thời điểm.” | Timer chỉ trở nên đủ điều kiện; queue và callback khác có thể làm nó trễ. |
| “Run-to-completion nghĩa thread không bị preempt.” | Đây là quy tắc dispatch của loop; kernel vẫn có thể preempt OS thread. |
| “Một event notification tương ứng đúng một message.” | Notification có thể gộp, lặp hoặc chỉ báo trạng thái sẵn sàng. |
| “Async luôn không dùng thread.” | Runtime có thể dùng worker thread để triển khai một số thao tác bất đồng bộ. |
| “Queue càng lớn càng chịu tải tốt.” | Queue lớn có thể chỉ trì hoãn quá tải, tăng latency và memory usage. |
| “CPU thấp nghĩa event loop khỏe.” | Loop hoặc worker có thể bị block, chờ lock hoặc phụ thuộc ngoài. |
| “Nhiều worker vẫn giữ nguyên thứ tự callback.” | Xử lý song song có thể làm start/completion order thay đổi. |
| “Dừng event loop là mọi task tự kết thúc.” | Task và event source cần được hủy, drain hoặc cleanup theo chính sách. |

## 18. Ghi nhớ và áp dụng

Khi phân tích một hệ thống bất đồng bộ, hãy đặt sáu câu hỏi:

1. **Event đến từ đâu?** Socket, timer, completion, message, signal hay task khác?
2. **Notification được biến thành công việc thế nào?** Queue nào nhận callback/task và ai dispatch?
3. **Ordering được bảo đảm trong phạm vi nào?** FIFO một queue, thứ tự theo key, happens-before hay không có thứ tự toàn cục?
4. **Callback có nhường quyền đúng lúc không?** Có blocking call, CPU work dài hoặc queue ưu tiên gây starvation không?
5. **Hàng đợi có giới hạn không?** Có backpressure, admission control, timeout và load shedding không?
6. **Khi shutdown, ai xử lý công việc còn lại?** Drain, cancel, collect completion và cleanup được thực hiện theo thứ tự nào?

**Event loop** nhận và điều phối sự kiện; **queue** lưu công việc đang chờ; **scheduler** chọn việc được chạy tiếp. FIFO chỉ bảo đảm thứ tự trong phạm vi queue tương ứng, còn nhiều nguồn sự kiện và nhiều worker có thể tạo thứ tự bắt đầu/hoàn tất khác nhau. Run-to-completion giúp callback của cùng loop có đoạn thực thi tuần tự, nhưng callback dài hoặc blocking vẫn làm mọi công việc khác chờ.

Trong **RUNTIME_FUNDAMENTALS**, hiểu event loop và queue giúp giải thích cách runtime phục vụ nhiều hoạt động bất đồng bộ mà không cần một thread riêng cho mỗi sự kiện. Muốn hệ thống phản hồi ổn định, cần kiểm soát thời gian callback, thứ tự xử lý, fairness, queue growth, backpressure và shutdown. Những nguyên lý này áp dụng cho chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
