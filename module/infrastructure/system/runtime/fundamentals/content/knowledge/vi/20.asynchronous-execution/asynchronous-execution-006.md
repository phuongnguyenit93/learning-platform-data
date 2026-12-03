# Phối hợp giữa vòng lặp sự kiện, bộ thăm dò và nhóm luồng

## 1. Vì sao cần phối hợp nhiều cơ chế thực thi?

Một chương trình bất đồng bộ thường phải theo dõi nhiều kết nối, bộ định thời, tác vụ nền và yêu cầu đang chờ. Nếu mỗi yêu cầu đều chiếm một luồng riêng trong suốt thời gian chờ, số luồng có thể tăng nhanh, tiêu tốn stack và làm scheduler phải điều phối quá nhiều ngữ cảnh thực thi.

Một kiến trúc phổ biến kết hợp ba thành phần:

- **Event loop (vòng lặp sự kiện):** nhận và phân phối các sự kiện, chạy callback hoặc tiếp tục tác vụ đã sẵn sàng.
- **Poller (bộ thăm dò sự kiện):** chờ hoặc nhận thông báo về trạng thái I/O, timer hay sự kiện từ hệ thống.
- **Thread pool (nhóm luồng):** thực hiện những công việc cần chạy trên luồng riêng, đặc biệt là thao tác blocking hoặc tính toán có thể làm event loop bị chiếm quá lâu.

Ba thành phần này có trách nhiệm khác nhau nhưng phải phối hợp theo một giao thức rõ ràng. Poller phát hiện hoặc nhận kết quả sự kiện; event loop điều phối trạng thái và callback; thread pool thực hiện công việc được giao rồi gửi kết quả trở lại nơi quản lý tác vụ.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là các cơ chế và dịch vụ phục vụ việc thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Bài này mô tả kiến trúc phối hợp ở mức khái niệm, áp dụng cho máy chủ, ứng dụng desktop, công cụ nền, hệ thống nhúng có hỗ trợ bất đồng bộ và các phần mềm sử dụng nhiều nguồn I/O.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò và ranh giới trách nhiệm của event loop, poller và thread pool.
2. Phân biệt mô hình readiness (reactor) với mô hình completion (proactor).
3. Mô tả luồng công việc từ lúc đăng ký I/O tới khi kết quả được xử lý.
4. Giải thích cách thread pool tránh chặn event loop và cách gửi kết quả trở lại.
5. Nhận biết các vấn đề về ownership, đồng bộ, hủy tác vụ, timeout và sự kiện đến muộn.
6. Thiết kế hàng đợi có giới hạn, backpressure, fairness và shutdown an toàn.
7. Chọn cách tổ chức một hoặc nhiều event loop theo workload và tài nguyên.

## 2. Ba thành phần và trách nhiệm chính

### 2.1. Event loop

Event loop là bộ điều phối trung tâm của một vòng thực thi bất đồng bộ. Nó thường lặp qua các bước:

1. Xử lý công việc đã nằm trong hàng đợi nội bộ.
2. Chờ sự kiện mới từ poller hoặc nhận thông báo đánh thức.
3. Chuyển sự kiện thành callback, continuation hoặc tác vụ cần chạy.
4. Chạy một lượng công việc có giới hạn.
5. Cập nhật timer, trạng thái và hàng đợi rồi tiếp tục vòng kế tiếp.

Một event loop có thể chạy trên một luồng chuyên dụng. Khi callback đang chạy, event loop đó thường không thể xử lý callback khác cho tới khi callback hiện tại trả quyền điều khiển. Vì vậy, callback nên ngắn và không thực hiện thao tác blocking kéo dài.

### 2.2. Poller

Poller là thành phần chờ hoặc nhận thông báo về sự kiện từ một hay nhiều nguồn. Nguồn sự kiện có thể gồm:

- Socket hoặc kết nối mạng.
- Tệp hay thiết bị hỗ trợ cơ chế bất đồng bộ.
- Timer và deadline.
- Tín hiệu đánh thức event loop.
- Hàng đợi completion của thao tác đã gửi trước đó.

Poller có thể dựa trên cơ chế của hệ điều hành, driver, phần cứng hoặc một lớp trừu tượng của runtime. Tùy nền tảng, nó có thể báo rằng một thao tác I/O đã sẵn sàng để thực hiện, hoặc báo rằng thao tác đã hoàn tất và kèm kết quả.

### 2.3. Thread pool

Thread pool là nhóm luồng được tạo và tái sử dụng để xử lý công việc ngoài event loop. Các công việc thường được đưa vào hàng đợi, sau đó worker lấy việc khi sẵn sàng.

Thread pool thường được dùng cho:

- API thư viện chỉ có phiên bản blocking.
- Đọc hoặc ghi tệp khi nền tảng không cung cấp đường I/O bất đồng bộ phù hợp.
- Tính toán CPU-bound đủ lớn để không nên chạy trên event loop.
- Mã native hoặc thao tác có thể chặn lâu.
- Công việc tương thích cần chạy trên luồng riêng.

Thread pool có chi phí: mỗi worker tiêu thụ tài nguyên, công việc có thể phải chờ hàng đợi, và chia sẻ dữ liệu giữa worker với event loop cần đồng bộ.

## 3. Sơ đồ phối hợp tổng thể

Một luồng xử lý điển hình:

~~~text
                  Yêu cầu mới
                      |
                      v
                Event loop
             quản lý trạng thái
                      |
            +---------+----------+
            |                    |
            v                    v
      Đăng ký I/O            Gửi công việc
            |                blocking/CPU
            v                    |
          Poller                 v
       chờ sự kiện           Thread pool
            |                    |
            v                    v
      Readiness hoặc        Worker thực hiện
      completion event      công việc
            |                    |
            v                    v
       Event loop <-------- Completion queue
            |
            v
       Tiếp tục tác vụ,
       cập nhật trạng thái,
       gửi phản hồi
~~~

Đây là sơ đồ khái niệm. Một số runtime tích hợp poller vào event loop; một số có completion queue riêng; một số dùng nhiều loop hoặc nhiều pool. Điểm cốt lõi là kết quả từ các nguồn khác nhau phải quay về một nơi có thể cập nhật trạng thái theo quy tắc nhất quán.

## 4. Vì sao không chạy mọi thứ trên event loop?

Event loop có thể phục vụ rất nhiều kết nối bằng một số ít luồng điều phối, miễn là công việc trên loop không chiếm thời gian quá lâu. Nếu callback gọi thao tác blocking, loop có thể bị giữ lại:

~~~text
Event loop:
    handle request A
    call blockingRead()   # chờ lâu
    handle request B      # phải đợi A trả về
    handle request C
~~~

Trong lúc chờ, event loop không xử lý được những sự kiện khác thuộc cùng loop. Hệ quả có thể là:

- Nhiều kết nối cùng tăng độ trễ.
- Timer và timeout bị xử lý muộn.
- Hàng đợi callback tăng.
- Một yêu cầu chậm ảnh hưởng tới những yêu cầu không liên quan.
- Throughput giảm dù hệ thống còn tài nguyên ở nơi khác.

### 4.1. Đưa thao tác blocking sang thread pool

Một cách phối hợp là gửi thao tác blocking tới worker:

~~~text
Event loop:
    submit blockingRead to thread pool
    continue handling other events

Thread pool:
    worker performs blockingRead
    publish completion

Event loop:
    receive completion
    continue request
~~~

Event loop chỉ thực hiện thao tác gửi việc và đăng ký cách nhận kết quả. Worker chờ hoặc tính toán ở luồng riêng. Khi hoàn tất, worker công bố kết quả để event loop tiếp tục tác vụ.

### 4.2. Không phải mọi công việc đều cần thread pool

Thao tác I/O đã có API bất đồng bộ phù hợp thường có thể được điều phối trực tiếp bằng poller mà không cần chiếm một worker trong suốt thời gian chờ. Việc đưa mọi socket operation vào thread pool có thể làm tăng số luồng, hàng đợi và context switch không cần thiết.

Thread pool phù hợp khi cần cô lập công việc blocking hoặc tính toán; poller phù hợp để chờ sự kiện I/O theo cơ chế nền tảng. Hai cách có thể cùng tồn tại trong một request.

## 5. Poller báo readiness và completion

Không phải poller nào cũng mang cùng một ngữ nghĩa. Hai họ mô hình thường được dùng để giải thích cách runtime nhận sự kiện I/O là readiness và completion.

### 5.1. Readiness: mô hình reactor

Trong mô hình readiness, poller báo rằng một tài nguyên có thể thực hiện một thao tác mà không phải chờ theo điều kiện hiện tại. Ví dụ, socket có dữ liệu để đọc hoặc có khả năng nhận thêm dữ liệu ghi.

Luồng xử lý:

1. Event loop đăng ký quan tâm tới trạng thái đọc hoặc ghi.
2. Poller chờ tới khi trạng thái tương ứng sẵn sàng.
3. Poller trả thông báo readiness.
4. Event loop hoặc callback thực hiện thao tác I/O non-blocking.
5. Nếu thao tác chưa hoàn tất, runtime tiếp tục chờ readiness phù hợp.

Thông báo readiness không nhất thiết có nghĩa toàn bộ dữ liệu đã được đọc hoặc ghi. Thao tác có thể chỉ xử lý một phần và phải tiếp tục sau.

### 5.2. Completion: mô hình proactor

Trong mô hình completion, runtime gửi một thao tác I/O bất đồng bộ tới hệ thống. Khi thao tác hoàn tất, hệ thống đưa kết quả vào completion queue hoặc phát completion event.

Luồng xử lý:

1. Runtime gửi yêu cầu đọc hoặc ghi bất đồng bộ.
2. Hệ thống hoặc thành phần I/O thực hiện thao tác.
3. Khi hoàn tất, kết quả và thông tin liên quan được công bố.
4. Event loop nhận completion.
5. Event loop xử lý số byte, lỗi hoặc trạng thái hoàn tất rồi tiếp tục tác vụ.

Completion thường mang kết quả của thao tác đã được thực hiện. Tuy vậy, API cụ thể vẫn có thể yêu cầu xử lý thao tác một phần, lỗi tạm thời hoặc gửi yêu cầu tiếp theo.

### 5.3. So sánh khái quát

| Khía cạnh | Readiness / Reactor | Completion / Proactor |
| --- | --- | --- |
| Thông báo chính | Tài nguyên đã sẵn sàng cho thao tác | Thao tác đã hoàn tất hoặc có kết quả |
| Ai thực hiện I/O? | Ứng dụng/runtime thực hiện sau khi nhận readiness | Hệ thống hoặc bộ máy I/O thực hiện thao tác đã gửi |
| Điều event loop nhận | Trạng thái sẵn sàng | Kết quả completion |
| Trách nhiệm tiếp theo | Thực hiện I/O non-blocking, xử lý partial I/O | Xử lý kết quả, lỗi và continuation |
| Điều cần chú ý | Readiness có thể thay đổi; thao tác có thể chưa hoàn tất | Buffer và trạng thái phải còn hợp lệ tới khi completion được xử lý |

Một runtime có thể dùng nhiều kiểu poller hoặc trừu tượng hóa cả hai dưới cùng một giao diện. Không nên suy luận chỉ từ tên API; cần đọc rõ hợp đồng của nền tảng.

## 6. Đăng ký và xử lý sự kiện readiness

Với readiness poller, event loop thường đăng ký một loại quan tâm như đọc, ghi hoặc lỗi trên một handle. Poller chờ cho tới khi có sự kiện hoặc tới hạn timer.

Ví dụ khái niệm:

~~~text
registerInterest(socket, READABLE)

while running:
    events = poller.wait(timeout)

    for event in events:
        if event.readable:
            handleReadable(socket)
~~~

### 6.1. I/O non-blocking vẫn có thể chỉ xử lý một phần

Một lần đọc có thể trả ít byte hơn lượng ứng dụng yêu cầu; một lần ghi có thể chỉ gửi được một phần buffer. Runtime phải lưu offset và tiếp tục khi tài nguyên sẵn sàng trở lại.

~~~text
onWritable(connection):
    bytesSent = tryWrite(connection.output, connection.offset)
    connection.offset += bytesSent

    if connection.offset == connection.output.length:
        disableWriteInterest(connection)
    else:
        keepWriteInterest(connection)
~~~

Nếu luôn đăng ký quan tâm ghi dù không có dữ liệu cần gửi, poller có thể liên tục báo writable và làm event loop bận xử lý sự kiện không tạo tiến triển.

### 6.2. Readiness không phải lời hứa vô thời hạn

Trạng thái sẵn sàng có thể thay đổi trước khi ứng dụng thực hiện thao tác, nhất là khi nhiều thành phần cùng sử dụng một tài nguyên. Vì vậy, thao tác sau readiness vẫn cần xử lý kết quả như would-block, partial read/write, đóng kết nối hoặc lỗi.

### 6.3. Level-triggered và edge-triggered

Một số poller cung cấp kiểu thông báo:

- **Level-triggered:** tiếp tục báo khi điều kiện sẵn sàng vẫn còn đúng.
- **Edge-triggered:** báo khi trạng thái chuyển đổi theo quy tắc của API; ứng dụng thường phải xử lý đủ dữ liệu sẵn có trước khi chờ cạnh tiếp theo.

Với edge-triggered, nếu ứng dụng chỉ đọc một phần rồi dừng mà không tiếp tục tới trạng thái không còn sẵn sàng, có thể không nhận được thông báo mới như mong đợi. Với level-triggered, sự kiện lặp có thể xuất hiện nếu ứng dụng không xử lý hoặc không điều chỉnh đăng ký quan tâm.

Không phải mọi nền tảng đều cung cấp cả hai kiểu hoặc cùng cách định nghĩa. Cần tuân thủ API poller cụ thể.

## 7. Gửi công việc vào thread pool

Khi event loop gặp một thao tác blocking hoặc tính toán dài, nó có thể tạo một work item chứa dữ liệu đầu vào, ngữ cảnh và cách công bố kết quả.

~~~text
workItem = {
    operation: PROCESS_FILE,
    input: fileReference,
    requestId: requestId,
    completionTarget: eventLoopQueue
}

threadPool.submit(workItem)
~~~

Worker lấy work item, thực hiện công việc rồi công bố kết quả. Event loop tiếp tục xử lý các sự kiện khác trong lúc worker hoạt động.

### 7.1. Dữ liệu đầu vào phải có vòng đời đủ dài

Nếu worker sử dụng buffer hoặc đối tượng do event loop sở hữu, dữ liệu đó phải còn hợp lệ trong suốt thời gian worker truy cập. Không được tái sử dụng hoặc giải phóng buffer ngay sau khi submit nếu worker chưa hoàn tất.

Có thể bảo đảm vòng đời bằng:

- Chuyển quyền sở hữu dữ liệu cho work item.
- Dùng tham chiếu có vòng đời được theo dõi.
- Sao chép phần dữ liệu nhỏ cần thiết.
- Dùng pool với trạng thái mượn/trả rõ ràng.
- Chờ completion trước khi tái sử dụng vùng nhớ.

Lựa chọn phụ thuộc chi phí sao chép, kích thước dữ liệu và mô hình ownership của runtime.

### 7.2. Worker không nên tự ý sửa trạng thái chỉ thuộc event loop

Một thiết kế dễ suy luận là event loop sở hữu trạng thái kết nối hoặc request; worker chỉ nhận dữ liệu đầu vào và trả kết quả bất biến qua completion queue. Event loop áp dụng kết quả và cập nhật trạng thái.

Nếu worker trực tiếp sửa cấu trúc đang được event loop sử dụng, cần khóa hoặc giao thức atomic phù hợp. Chia sẻ tùy tiện làm tăng nguy cơ data race, hỏng trạng thái và lỗi khó tái hiện.

### 7.3. Công việc CPU-bound và blocking khác nhau

Một công việc CPU-bound dùng nhiều thời gian tính toán; một công việc blocking có thể chiếm worker trong khi chờ tài nguyên. Cả hai có thể được chuyển khỏi event loop, nhưng chính sách pool có thể khác:

- Pool CPU thường có kích thước gần số lõi khả dụng làm điểm khởi đầu để đo.
- Pool blocking có thể cần nhiều worker hơn số lõi vì một số worker đang chờ, nhưng phải có giới hạn.
- Tách pool theo loại công việc giúp một nhóm tác vụ chậm không chiếm hết worker của nhóm khác.

## 8. Completion queue và đánh thức event loop

Worker hoàn tất công việc cần đưa kết quả tới event loop. Một cách phổ biến là ghi completion vào hàng đợi an toàn giữa các luồng rồi đánh thức loop nếu nó đang ngủ trong poller.

~~~text
Worker:
    result = performWork()
    completionQueue.push(result)
    wakeup(eventLoop)

Event loop:
    wait for poller event or wakeup
    drain completionQueue
    apply result to request state
~~~

### 8.1. Vì sao cần wakeup?

Event loop có thể đang chờ poller với thời gian chờ dài hoặc vô hạn. Nếu worker chỉ ghi kết quả vào hàng đợi mà không đánh thức loop, kết quả có thể nằm đó cho tới khi một sự kiện khác đánh thức loop.

Một wakeup mechanism cho phép worker thông báo rằng có công việc nội bộ cần được xử lý. Cơ chế có thể là event descriptor, pipe, semaphore, condition variable hoặc API nền tảng tương đương.

### 8.2. Tránh đánh thức quá nhiều lần

Nếu mỗi completion đều phát một wakeup riêng, hệ thống có thể tạo nhiều thông báo dư thừa khi hàng đợi đã có công việc. Một số thiết kế dùng cờ trạng thái để chỉ đánh thức khi hàng đợi chuyển từ rỗng sang không rỗng, hoặc gộp nhiều completion trong một lần drain.

Cơ chế gộp phải tránh tình huống mất wakeup: event loop vừa kiểm tra hàng đợi rỗng, worker vừa thêm completion nhưng loop lại đi ngủ mà không có tín hiệu đánh thức còn hiệu lực. Việc cập nhật cờ và hàng đợi cần theo giao thức đồng bộ đúng.

### 8.3. Drain hàng đợi có giới hạn

Event loop có thể lấy nhiều completion trong một lần thức dậy. Nếu drain vô hạn trong khi worker liên tục thêm việc, loop có thể không quay lại poller để phục vụ I/O hoặc timer khác.

Có thể đặt giới hạn số completion hoặc thời gian xử lý trong mỗi vòng, sau đó đưa phần còn lại sang vòng kế tiếp. Cách này cân bằng giữa thông lượng và độ phản hồi.

## 9. Timer, timeout và deadline

Event loop thường quản lý timer cùng với I/O. Poller có thể nhận timeout để thức dậy gần thời điểm timer kế tiếp, hoặc runtime có thể dùng cấu trúc timer riêng.

Timer có thể phục vụ:

- Timeout kết nối hoặc yêu cầu.
- Retry sau khoảng chờ.
- Deadline của tác vụ.
- Heartbeat và lịch công việc định kỳ.
- Hủy công việc đã chờ quá lâu.

### 9.1. Timer không bảo đảm callback chạy chính xác tại thời điểm đặt

Timer thường chỉ làm cho event loop đủ điều kiện xử lý callback sau thời điểm đã định. Nếu loop đang chạy callback dài hoặc quá nhiều completion, callback timer có thể bị trễ.

Vì vậy, cần phân biệt thời điểm hết hạn logic với thời điểm callback thực sự được thực thi. Với deadline nghiêm ngặt, cần đo độ trễ timer và giữ callback ngắn.

### 9.2. Timeout và completion có thể cạnh tranh

Một yêu cầu có thể hoàn tất đúng lúc timeout được kích hoạt. Cả hai sự kiện có thể được đưa vào hàng đợi gần như đồng thời. Runtime hoặc ứng dụng phải có quy tắc chuyển trạng thái chỉ cho phép một kết quả thắng:

~~~text
PENDING -> COMPLETED
PENDING -> TIMED_OUT
PENDING -> CANCELLED
~~~

Chỉ một chuyển trạng thái hợp lệ từ PENDING được chấp nhận. Sự kiện đến sau phải được nhận diện là stale hoặc duplicate và không được hoàn tất request lần thứ hai.

## 10. Hủy tác vụ và sự kiện đến muộn

Hủy một tác vụ bất đồng bộ không nhất thiết có nghĩa công việc nền dừng ngay. Có thể:

- Thao tác I/O đã được gửi và không thể hủy hoàn toàn.
- Worker đang chạy hàm blocking không hỗ trợ interruption.
- Completion đã được tạo nhưng chưa được event loop xử lý.
- Timer hoặc callback đã nằm trong hàng đợi.
- Tác vụ con vẫn đang thực hiện sau khi request cha bị hủy.

### 10.1. Hủy là một chuyển trạng thái

Một request có thể có trạng thái:

~~~text
CREATED -> QUEUED -> RUNNING -> COMPLETED
                    |       |
                    v       v
                 CANCELLED  FAILED
~~~

Sơ đồ này chỉ minh họa. Hệ thống thực tế có thể có trạng thái CANCELLING, TIMED_OUT hoặc CLEANING_UP để thể hiện công việc đang dừng dần.

### 10.2. Generation hoặc token để nhận diện completion cũ

Nếu một đối tượng kết nối hoặc slot request được tái sử dụng, completion cũ có thể đến sau khi slot đã thuộc về yêu cầu mới. Nếu chỉ dùng ID hoặc địa chỉ tái sử dụng, event loop có thể áp dụng kết quả cũ vào trạng thái mới.

Có thể gắn generation number hoặc token duy nhất vào mỗi lần sử dụng. Khi nhận completion, event loop so sánh token với generation hiện tại; nếu không khớp, bỏ qua hoặc xử lý theo quy tắc thu hồi.

### 10.3. Hủy không thay thế cleanup

Khi request bị hủy, vẫn cần xác định ai giải phóng buffer, ai đóng tài nguyên và ai chịu trách nhiệm nhận completion cuối cùng. Nếu event loop xóa toàn bộ trạng thái ngay trong khi worker còn truy cập dữ liệu, có thể tạo use-after-free.

## 11. Backpressure và giới hạn hàng đợi

Event loop, poller và thread pool đều có thể tạo ra hàng đợi. Nếu tốc độ tạo công việc lớn hơn tốc độ xử lý, hàng đợi tăng và giữ thêm dữ liệu, làm bộ nhớ tăng theo.

Các điểm cần giới hạn:

- Số request đang hoạt động.
- Số work item chờ trong thread pool.
- Dung lượng completion queue.
- Số thao tác I/O đang chờ.
- Số buffer hoặc byte dữ liệu được giữ.
- Số callback chờ event loop xử lý.

### 11.1. Backpressure

Backpressure điều chỉnh tốc độ nhận hoặc tạo công việc theo khả năng tiêu thụ:

- Tạm ngừng đọc thêm dữ liệu từ nguồn.
- Giới hạn số request đồng thời.
- Từ chối yêu cầu mới khi queue đầy.
- Trả trạng thái bận hoặc retry-after.
- Giảm kích thước batch.
- Chuyển sang xử lý theo luồng thay vì giữ toàn bộ payload.

### 11.2. Thread pool queue đầy

Nếu event loop gửi công việc vào một pool có hàng đợi đầy, nó cần có chính sách rõ:

- Từ chối submit và trả lỗi về request.
- Chờ có giới hạn nếu việc chờ không làm loop bị block.
- Dùng admission control trước khi nhận request.
- Gộp hoặc loại bỏ công việc tùy chọn nếu hợp đồng cho phép.

Không nên để event loop chờ đồng bộ cho tới khi worker rảnh, vì chính loop có thể là nơi cần xử lý completion để worker giải phóng tài nguyên hoặc tiến trình tiếp tục.

### 11.3. Giới hạn theo byte quan trọng hơn chỉ đếm item

Một work item có thể chứa vài byte metadata hoặc một buffer hàng chục megabyte. Giới hạn số phần tử queue không luôn giới hạn được bộ nhớ. Nên cân nhắc cả số item và tổng dung lượng dữ liệu đang được giữ.

## 12. Fairness và tránh một loại sự kiện chiếm event loop

Event loop có thể nhận nhiều nhóm công việc: readiness, completion, timer, callback nội bộ và tín hiệu hủy. Nếu luôn xử lý một nhóm tới khi hết, nhóm khác có thể bị trì hoãn.

Ví dụ, completion queue liên tục có phần tử mới. Nếu loop drain không giới hạn, timer hết hạn hoặc socket mới sẵn sàng có thể phải chờ lâu.

### 12.1. Ngân sách mỗi vòng lặp

Có thể đặt ngân sách theo số sự kiện hoặc thời gian:

~~~text
while running:
    process up to N internal callbacks
    process up to M completions
    process due timers
    poll for I/O using suitable timeout
    dispatch up to K I/O events
~~~

Đây chỉ là một ví dụ. Thứ tự chính xác phụ thuộc yêu cầu của runtime; mục tiêu là tránh một nguồn công việc làm các nguồn khác bị đói.

### 12.2. Callback dài cần được chia nhỏ hoặc offload

Một callback có thể không blocking nhưng vẫn dùng CPU quá lâu. Nếu có thể, chia nó thành các bước nhỏ và đưa continuation về cuối hàng đợi, hoặc chuyển phần tính toán nặng sang pool CPU.

### 12.3. Timer và I/O có độ ưu tiên khác nhau

Một số hệ thống cần ưu tiên timeout, tín hiệu hủy hoặc I/O điều khiển. Chính sách ưu tiên phải tránh starvation cho sự kiện thông thường. Có thể dùng hàng đợi riêng, ngân sách và aging để cân bằng.

## 13. Ownership và đồng bộ giữa event loop với worker

Một trong những quy tắc thiết kế quan trọng là xác định ai được phép thay đổi trạng thái nào.

Một mô hình dễ suy luận:

- Event loop sở hữu trạng thái request, kết nối và đăng ký poller.
- Worker nhận dữ liệu đầu vào hoặc quyền sở hữu một buffer cụ thể.
- Worker không trực tiếp gọi các thao tác chỉ được phép từ event loop.
- Worker gửi kết quả bất biến qua completion queue.
- Event loop kiểm tra token, trạng thái và áp dụng kết quả.

### 13.1. Vì sao ownership giúp giảm lỗi?

Nếu nhiều luồng cùng sửa một cấu trúc, mọi thao tác cần quy tắc khóa hoặc atomic chính xác. Nếu chỉ một event loop sở hữu cấu trúc đó, worker có thể gửi message yêu cầu cập nhật thay vì ghi trực tiếp. Điều này chuyển bài toán từ chia sẻ bộ nhớ sang trao đổi thông điệp có thứ tự.

### 13.2. Khi nào vẫn cần khóa?

Thread pool có thể có cache dùng chung, thống kê toàn cục hoặc tài nguyên dùng chung. Nếu nhiều worker cùng cập nhật chúng, vẫn cần atomic hoặc khóa. Completion queue cũng cần cơ chế thread-safe vì producer và consumer chạy ở các luồng khác nhau.

### 13.3. Không giữ khóa khi gọi callback tùy ý

Event loop hoặc worker không nên giữ khóa nội bộ trong lúc gọi callback do thành phần khác cung cấp nếu callback có thể gọi ngược vào runtime. Điều đó có thể tạo deadlock, tái nhập không an toàn hoặc giữ khóa quá lâu.

## 14. Một hay nhiều event loop?

Một event loop duy nhất giúp quản lý trạng thái tập trung và giảm đồng bộ giữa các loop. Nhưng khi số kết nối, sự kiện hoặc callback tăng cao, một loop có thể trở thành nút thắt.

Một runtime có thể chạy nhiều event loop, mỗi loop trên một luồng hoặc nhóm lõi riêng. Kết nối hoặc công việc được gán cho một loop để giảm chia sẻ trạng thái.

~~~text
                  Bộ phân phối
                       |
          +------------+------------+
          |            |            |
          v            v            v
       Event loop 0 Event loop 1 Event loop 2
          |            |            |
        Poller 0     Poller 1     Poller 2
          |            |            |
       Connections  Connections  Connections

              Thread pool dùng chung
                hoặc pool riêng
~~~

### 14.1. Sharding theo loop

Có thể phân vùng kết nối hoặc tài nguyên theo loop. Mỗi loop quản lý trạng thái thuộc shard của nó. Điều này giảm nhu cầu khóa trên trạng thái kết nối và tăng khả năng tận dụng nhiều lõi.

### 14.2. Chi phí của nhiều loop

- Cần phân phối kết nối và công việc giữa các loop.
- Có thể phải chuyển message giữa loop.
- Trạng thái dùng chung vẫn cần đồng bộ.
- Một loop có thể nóng hơn các loop khác nếu phân vùng lệch.
- Shutdown và timer cần phối hợp trên nhiều loop.

### 14.3. Affinity và locality

Giữ một kết nối hoặc nhóm dữ liệu trên cùng loop có thể tăng cache locality và đơn giản hóa ownership. Nhưng affinity quá cứng có thể gây mất cân bằng nếu một shard nhận tải lớn. Cần cân bằng giữa locality và khả năng phân phối lại.

## 15. Shutdown và vòng đời của các thành phần

Shutdown là một quy trình phối hợp, không chỉ là dừng event loop. Nếu loop dừng trước khi worker hoàn tất, completion có thể không được xử lý; nếu pool dừng trước khi nhận hết công việc, request có thể bị treo.

Một trình tự khái niệm:

1. Ngừng nhận request mới.
2. Ngừng đăng ký công việc mới hoặc chuyển sang chế độ draining.
3. Hủy hoặc chờ các tác vụ đang hoạt động theo deadline.
4. Thu thập completion còn lại và xử lý trạng thái cuối.
5. Đóng hoặc hủy đăng ký I/O và timer.
6. Dừng thread pool sau khi công việc cần thiết đã hoàn tất hoặc bị hủy.
7. Giải phóng poller, queue và tài nguyên runtime.

Thứ tự cụ thể phụ thuộc kiến trúc. Một số hệ thống cần giữ event loop hoạt động cho tới khi toàn bộ worker đã gửi completion cuối cùng.

### 15.1. Graceful shutdown và deadline

Nếu chờ vô hạn cho worker bị chặn, shutdown có thể không bao giờ hoàn tất. Cần có deadline, timeout hoặc chính sách force stop. Với thao tác không thể hủy, phải xác định tiến trình có thể tiếp tục chờ, bỏ kết quả hay kết thúc toàn bộ process.

### 15.2. Completion sau shutdown

Worker có thể hoàn tất sau khi request hoặc loop đã chuyển sang trạng thái dừng. Completion handler phải kiểm tra trạng thái và xử lý kết quả muộn mà không truy cập đối tượng đã giải phóng.

## 16. Ví dụ tổng hợp: máy chủ xử lý yêu cầu

Giả sử một máy chủ nhận yêu cầu mạng, đọc dữ liệu, thực hiện một thao tác tệp blocking, tính toán và gửi phản hồi.

### 16.1. Luồng xử lý

~~~text
1. Poller báo socket readable
2. Event loop đọc dữ liệu non-blocking
3. Event loop tạo request state
4. Thao tác tệp blocking được submit tới thread pool
5. Event loop tiếp tục phục vụ kết nối khác
6. Worker đọc tệp và tạo kết quả
7. Worker đẩy completion và đánh thức event loop
8. Event loop kiểm tra request token và trạng thái
9. Event loop tiếp tục xử lý hoặc gửi phản hồi
10. Poller báo socket writable khi có thể gửi
11. Event loop ghi dữ liệu, xử lý partial write nếu cần
12. Request hoàn tất và giải phóng trạng thái
~~~

### 16.2. Mã giả

~~~text
onSocketReadable(connection):
    requestData = readNonBlocking(connection)

    if requestData is incomplete:
        keepReadInterest(connection)
        return

    request = createRequestState(requestData)
    token = request.generation

    if not threadPool.submitWithCompletion(
        readBlockingFile,
        request.file,
        result => completionQueue.push(token, result)
    ):
        rejectOrQueueWithinLimit(request)

onCompletion(token, result):
    request = findRequest(token)

    if request is missing or request.isCancelled:
        discardOrRelease(result)
        return

    request.fileResult = result
    continueRequestOnEventLoop(request)
~~~

Đây là mã giả minh họa ranh giới trách nhiệm. Trong triển khai thực tế, cần tránh submit cùng một công việc hai lần; cần xử lý việc pool đầy; và phải bảo đảm dữ liệu đầu vào còn sống tới khi worker hoàn tất.

### 16.3. Những tình huống lỗi cần xét

- Client đóng kết nối trước khi worker hoàn tất.
- Request timeout trong khi worker vẫn đang đọc tệp.
- Worker trả lỗi sau khi request đã bị hủy.
- Completion queue đầy hoặc event loop đang shutdown.
- Một callback CPU-bound chiếm loop quá lâu.
- Thread pool bị cạn worker do nhiều thao tác blocking.
- Nhiều request cùng giữ buffer lớn làm áp lực bộ nhớ tăng.

Thiết kế cần có trạng thái, ownership, giới hạn và quy tắc xử lý cho từng trường hợp.

## 17. Quan sát và chẩn đoán

Để biết thành phần nào đang làm hệ thống chậm, cần đo từng giai đoạn thay vì chỉ nhìn CPU tổng.

| Chỉ số | Điều cần quan sát |
| --- | --- |
| **Event loop lag** | Mức trễ giữa thời điểm loop nên xử lý và lúc callback thực sự chạy |
| **Callback duration** | Callback nào chiếm loop lâu |
| **Poller wait time** | Loop chờ sự kiện bao lâu và thức dậy vì lý do nào |
| **Ready/completion count** | Số sự kiện I/O hoặc completion được nhận |
| **Thread pool queue depth** | Số công việc đang chờ worker |
| **Worker utilization** | Worker đang chạy, chờ hay nhàn rỗi |
| **Task duration** | Thời gian thực hiện công việc trong pool |
| **Completion delay** | Khoảng thời gian từ worker hoàn tất tới khi loop xử lý kết quả |
| **Queue memory** | Dung lượng payload đang bị giữ trong các hàng đợi |
| **Cancellation/timeout count** | Số tác vụ bị hủy hoặc hết hạn |
| **Rejected submissions** | Số công việc bị từ chối vì pool hoặc queue đầy |
| **Context switches/contention** | Chi phí điều phối và tranh chấp giữa các luồng |

### 17.1. Phân biệt poller chậm với event loop bận

Nếu poller trả sự kiện kịp thời nhưng event loop xử lý callback muộn, vấn đề có thể nằm ở callback dài hoặc hàng đợi nội bộ lớn. Nếu loop chờ quá lâu vì không được đánh thức khi completion xuất hiện, cần kiểm tra wakeup protocol. Nếu worker hoàn tất chậm, cần xem thời gian chờ trong pool, blocking I/O hoặc CPU saturation.

### 17.2. Theo dõi theo request

Gắn request ID hoặc trace ID xuyên suốt:

- Thời điểm nhận sự kiện.
- Thời điểm event loop dispatch.
- Thời điểm submit vào pool.
- Thời điểm worker bắt đầu và kết thúc.
- Thời điểm completion được publish.
- Thời điểm event loop áp dụng kết quả.
- Thời điểm gửi phản hồi.

Các mốc này giúp phân biệt thời gian chờ queue, thời gian thực hiện và độ trễ dispatch.

## 18. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chạy thao tác blocking trên event loop | Toàn bộ loop bị chậm | Dùng I/O bất đồng bộ hoặc offload sang pool |
| Thread pool không giới hạn | Quá nhiều worker và bộ nhớ | Giới hạn worker, queue và admission |
| Queue không giới hạn | Bộ nhớ tăng theo tải chờ | Bounded queue và backpressure |
| Worker sửa trực tiếp trạng thái loop | Data race và trạng thái không nhất quán | Ownership và completion message |
| Buffer bị giải phóng trước completion | Use-after-free hoặc dữ liệu hỏng | Quy định vòng đời và chuyển ownership |
| Không wakeup loop sau completion | Kết quả bị giữ trong queue | Dùng wakeup protocol an toàn |
| Drain queue vô hạn | Timer và I/O khác bị đói | Đặt ngân sách mỗi vòng |
| Không xử lý partial I/O | Mất hoặc thiếu dữ liệu | Theo dõi offset và tiếp tục đúng cách |
| Completion cũ áp dụng vào request mới | Hỏng trạng thái do tái sử dụng ID/slot | Generation token và kiểm tra trạng thái |
| Shutdown loop quá sớm | Completion không được xử lý | Draining và trình tự dừng rõ |
| Dùng pool CPU cho mọi loại việc | Blocking task chiếm worker tính toán | Tách pool theo loại workload |
| Quá nhiều event loop hoặc shard lệch | Điều phối phức tạp, một loop nóng | Đo tải và phân vùng phù hợp |

## 19. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Event loop và poller là cùng một thành phần.”**  
Event loop điều phối callback và trạng thái; poller chờ hoặc nhận thông báo sự kiện. Runtime có thể tích hợp chúng nhưng trách nhiệm khái niệm khác nhau.

**Nhầm lẫn 2 — “Poller báo readable nghĩa là toàn bộ dữ liệu đã sẵn sàng.”**  
Readiness chỉ cho biết có thể thực hiện thao tác theo điều kiện hiện tại; thao tác vẫn có thể chỉ xử lý một phần.

**Nhầm lẫn 3 — “Mọi I/O bất đồng bộ đều cần thread pool.”**  
Readiness hoặc completion API có thể cho phép runtime chờ I/O mà không chiếm worker trong suốt thời gian chờ.

**Nhầm lẫn 4 — “Chỉ cần có thread pool là callback không thể làm chậm event loop.”**  
Callback chạy trực tiếp trên loop vẫn có thể chiếm CPU hoặc gọi blocking; cần offload đúng phần việc.

**Nhầm lẫn 5 — “Worker hoàn tất là request đã hoàn tất.”**  
Completion còn phải được dispatch, kiểm tra trạng thái và áp dụng vào request. Request có thể đã timeout hoặc bị hủy.

**Nhầm lẫn 6 — “Hủy tác vụ nghĩa là worker dừng ngay.”**  
Một thao tác blocking hoặc I/O đã gửi có thể không hủy được ngay. Cần xử lý completion muộn và vòng đời dữ liệu.

**Nhầm lẫn 7 — “Hàng đợi lớn giúp hấp thụ mọi đợt tải.”**  
Queue lớn có thể chỉ trì hoãn quá tải và giữ nhiều bộ nhớ. Cần giới hạn và backpressure.

**Nhầm lẫn 8 — “Một event loop luôn đủ hoặc nhiều event loop luôn tốt hơn.”**  
Một loop đơn giản nhưng có thể thành nút thắt; nhiều loop tăng khả năng song song nhưng cần phân vùng và phối hợp.

**Nhầm lẫn 9 — “Timer sẽ chạy chính xác đúng thời điểm.”**  
Timer callback có thể trễ nếu event loop đang bận hoặc hệ thống chịu tải.

**Nhầm lẫn 10 — “Shutdown chỉ cần dừng vòng lặp.”**  
Cần xử lý request đang hoạt động, worker, completion, timer, I/O và tài nguyên còn giữ.

## 20. Tự kiểm tra kiến thức

### Tình huống A: event loop bị chậm

Một callback đọc tệp bằng API blocking và mất vài giây. Các kết nối khác cùng event loop tăng latency. Vì sao?

**Gợi ý:** callback giữ luồng event loop trong thời gian chờ. Đưa thao tác blocking sang thread pool hoặc dùng I/O bất đồng bộ phù hợp.

### Tình huống B: readiness

Poller báo socket readable nhưng lần đọc chỉ trả một phần dữ liệu. Đây có phải lỗi không?

**Gợi ý:** không. Readiness không bảo đảm toàn bộ dữ liệu đã có. Theo dõi phần đã đọc và tiếp tục khi có điều kiện phù hợp.

### Tình huống C: completion không được xử lý

Worker đã đẩy kết quả vào completion queue nhưng event loop vẫn ngủ. Cần kiểm tra điều gì?

**Gợi ý:** wakeup mechanism và giao thức cờ/hàng đợi. Phải bảo đảm loop được đánh thức khi có completion mới.

### Tình huống D: request đã timeout

Worker trả kết quả sau khi request bị hủy. Event loop nên làm gì?

**Gợi ý:** kiểm tra token và trạng thái request; không áp dụng kết quả vào request đã kết thúc. Giải phóng hoặc xử lý tài nguyên theo ownership.

### Tình huống E: pool đầy

Event loop submit một công việc nhưng hàng đợi pool đã đầy. Có nên chờ đồng bộ trên event loop cho tới khi có chỗ không?

**Gợi ý:** không nên block loop. Dùng admission control, từ chối có kiểm soát, bounded wait ở tầng phù hợp hoặc backpressure.

### Tình huống F: shutdown

Thread pool còn worker đang chạy khi event loop bắt đầu dừng. Vì sao cần một giai đoạn draining?

**Gợi ý:** worker có thể gửi completion sau đó. Loop cần tiếp tục nhận và xử lý completion hoặc có chính sách hủy/loại bỏ rõ trước khi dừng hẳn.

### Tình huống G: completion queue liên tục có việc

Event loop drain queue tới khi rỗng nhưng worker luôn thêm completion mới. Điều gì có thể xảy ra?

**Gợi ý:** loop có thể không quay lại poller, làm timer và I/O bị đói. Đặt ngân sách xử lý mỗi vòng.

## 21. Ghi nhớ cốt lõi

**Event loop, poller và thread pool phối hợp để chờ sự kiện, điều phối tác vụ và thực hiện công việc không nên chạy trên luồng điều phối.**

- Event loop quản lý trạng thái và phân phối callback hoặc continuation.
- Poller chờ readiness hoặc nhận completion tùy mô hình I/O của nền tảng.
- Thread pool xử lý blocking work và công việc CPU-bound được offload.
- Completion queue cùng wakeup mechanism đưa kết quả từ worker trở lại event loop.
- Readiness không đồng nghĩa I/O đã hoàn tất; completion phải được kiểm tra với trạng thái request hiện tại.
- Ownership và vòng đời buffer cần rõ ràng khi dữ liệu đi qua ranh giới luồng.
- Bounded queue, backpressure và ngân sách mỗi vòng giúp kiểm soát bộ nhớ và fairness.
- Cancellation, timeout, completion muộn và shutdown cần được mô hình hóa thành chuyển trạng thái rõ ràng.
- Nhiều event loop có thể tăng khả năng mở rộng nhưng cần phân vùng, affinity và đo tải.

Thiết kế tốt giữ event loop phản hồi nhanh, giới hạn công việc đang chờ và bảo đảm mọi kết quả quay về đúng chủ sở hữu trạng thái. Đây là nguyên tắc của **runtime chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
