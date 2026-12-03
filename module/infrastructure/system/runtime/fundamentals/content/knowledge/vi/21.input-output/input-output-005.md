# Thăm dò mức sẵn sàng và nhận sự kiện hoàn thành

## 1. Hai cách biết một thao tác I/O đã có thể tiếp tục

Chương trình thường phải chờ dữ liệu từ socket, tệp, thiết bị hoặc một nguồn I/O khác. Nếu mỗi lần chờ đều giữ một luồng riêng, số luồng có thể tăng theo số kết nối và làm phát sinh chi phí stack, chuyển ngữ cảnh và lập lịch. Các hệ thống hiện đại thường dùng cơ chế đa hợp I/O để một luồng điều phối có thể theo dõi nhiều thao tác đang chờ.

Có hai cách thông dụng để nhận biết tiến độ I/O:

- **Readiness (mức sẵn sàng):** hệ thống thông báo một handle hiện có thể thực hiện một thao tác đọc/ghi mà không phải chờ theo điều kiện hiện tại. Chương trình vẫn tự thực hiện thao tác I/O.
- **Completion (sự kiện hoàn thành):** chương trình gửi một thao tác I/O bất đồng bộ; khi thao tác đã có kết quả, hệ thống hoặc runtime phát sự kiện hoàn thành để chương trình xử lý.

Hai cách này có thể cùng xuất hiện trong một ứng dụng, nhưng chúng có ngữ nghĩa và trách nhiệm khác nhau. Nếu nhầm readiness với completion, chương trình có thể đọc thiếu dữ liệu, bỏ lỡ sự kiện, giữ buffer sai vòng đời hoặc xử lý một thao tác hai lần.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là các cơ chế và dịch vụ phục vụ việc thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Bài này trình bày cơ chế I/O readiness và completion ở mức hệ điều hành, runtime và ứng dụng; API cụ thể phụ thuộc nền tảng.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt active polling, chờ sự kiện, readiness và completion.
2. Giải thích cách selector/poller báo handle có thể đọc hoặc ghi.
3. Xử lý partial read/write, EOF và lỗi tạm thời trong mô hình readiness.
4. Mô tả vòng đời của một thao tác I/O bất đồng bộ và completion event.
5. Phân biệt reactor/readiness với proactor/completion.
6. Quản lý buffer, request identity, cancellation và completion đến muộn.
7. Chọn cơ chế theo loại I/O, số lượng handle, tải và yêu cầu độ trễ.

## 2. Polling, chờ sự kiện và event notification

Từ polling đôi khi được dùng cho nhiều cách hoạt động khác nhau. Cần tách hai khái niệm:

- **Active polling:** chương trình liên tục kiểm tra trạng thái trong một vòng lặp ngắn, không ngủ hoặc chờ lâu.
- **Event polling/wait:** chương trình gọi cơ chế của hệ thống để chờ một tập sự kiện; lời gọi có thể ngủ cho tới khi có sự kiện hoặc hết timeout.

Ví dụ active polling:

~~~text
while not dataIsReady():
    checkAgain()
~~~

Vòng lặp này có thể tiêu thụ CPU ngay cả khi chưa có dữ liệu.

Ví dụ chờ sự kiện:

~~~text
events = poller.wait(timeout)
process(events)
~~~

Ở đây, chương trình giao việc chờ cho poller. Poller có thể dùng cơ chế của hệ điều hành để theo dõi nhiều handle và đánh thức chương trình khi có sự kiện. Một API có tên chứa từ poll không nhất thiết là active polling.

### 2.1. Vì sao dùng poller?

Poller hoặc selector cho phép một luồng theo dõi nhiều nguồn I/O thay vì phải chờ từng nguồn theo cách tuần tự. Khi một hoặc nhiều nguồn thay đổi trạng thái, poller trả về danh sách sự kiện để runtime xử lý.

Điều này đặc biệt hữu ích với máy chủ mạng có nhiều kết nối đồng thời, công cụ giám sát, proxy, gateway và chương trình điều khiển nhiều thiết bị.

### 2.2. Poller không thực hiện toàn bộ công việc ứng dụng

Poller thường chỉ cung cấp thông tin sự kiện hoặc kết quả I/O theo hợp đồng của nền tảng. Ứng dụng vẫn phải:

- Xác định handle và request tương ứng.
- Thực hiện thao tác tiếp theo nếu dùng readiness.
- Xử lý byte đã đọc/ghi, EOF và lỗi.
- Cập nhật trạng thái và quản lý buffer.
- Quyết định có đăng ký chờ tiếp hay đóng handle.

## 3. Readiness và completion khác nhau ở đâu?

| Khía cạnh | Readiness | Completion |
| --- | --- | --- |
| Điều chương trình đăng ký | Quan tâm tới trạng thái đọc/ghi hoặc sự kiện của handle | Một thao tác I/O cụ thể cùng buffer/tham số |
| Thông báo có nghĩa | Có thể thử thực hiện thao tác ngay lúc này | Thao tác đã có kết quả theo hợp đồng API |
| Ai thực hiện thao tác I/O? | Ứng dụng/runtime sau khi nhận readiness | Hệ thống hoặc thành phần I/O thực hiện thao tác đã gửi |
| Dữ liệu trả về | Trạng thái sẵn sàng; thường chưa có số byte hoàn tất của thao tác ứng dụng định làm | Trạng thái, số byte hoặc lỗi của thao tác đã gửi |
| Bước tiếp theo | Gọi I/O non-blocking và xử lý kết quả thực tế | Xử lý completion, cập nhật trạng thái và gửi thao tác kế tiếp nếu cần |
| Vòng đời buffer | Buffer cần hợp lệ trong lúc ứng dụng thực hiện I/O | Buffer thường phải còn hợp lệ từ lúc submit tới khi completion hoặc cancellation được giải quyết |

### 3.1. Readiness là tín hiệu để thử

Readiness không phải lời hứa rằng toàn bộ dữ liệu đã có hoặc toàn bộ buffer sẽ được ghi. Nó cho biết điều kiện hiện tại cho phép thử một thao tác mà không phải chờ theo cách blocking. Trạng thái có thể thay đổi trước khi ứng dụng thực hiện thao tác.

### 3.2. Completion là kết quả của một thao tác đã gửi

Completion gắn với một yêu cầu I/O cụ thể. Kết quả có thể cho biết thao tác thành công, số byte đã chuyển, EOF, cancellation hoặc lỗi. Ứng dụng cần đối chiếu completion với đúng thao tác và đúng request.

### 3.3. Không phải nền tảng nào cũng cung cấp cả hai mô hình cho mọi loại handle

Socket, tệp thường, thiết bị và vùng nhớ chia sẻ có thể có khả năng I/O khác nhau. Một runtime có thể dùng readiness cho socket, thread pool cho một số thao tác tệp blocking và completion API cho loại I/O khác. Cần xem khả năng thực tế của nền tảng thay vì giả định một mô hình dùng được cho mọi nguồn.

## 4. Readiness: đăng ký quan tâm tới trạng thái của handle

Trong mô hình readiness, ứng dụng thường đặt handle ở chế độ non-blocking rồi đăng ký loại sự kiện muốn theo dõi:

- Readable: có thể thử đọc.
- Writable: có thể thử ghi.
- Error hoặc hangup: có trạng thái lỗi hoặc thay đổi kết nối cần xử lý.
- Một số nền tảng còn có sự kiện ưu tiên hoặc trạng thái riêng.

Mã giả:

~~~text
setNonBlocking(socket)
poller.register(socket, READABLE)

while running:
    events = poller.wait(timeout)

    for event in events:
        if event.readable:
            handleReadable(event.handle)
~~~

### 4.1. Vì sao cần non-blocking?

Thông báo readiness chỉ là một quan sát tại một thời điểm. Nếu chương trình dùng thao tác blocking, trạng thái có thể thay đổi trước khi gọi; thao tác có thể lại phải chờ và làm treo luồng điều phối.

Với non-blocking I/O, thao tác trả kết quả ngay: có thể chuyển được một phần dữ liệu, không có dữ liệu ở thời điểm đó, hoặc gặp lỗi. Runtime có thể xử lý kết quả rồi quay lại poller mà không giữ luồng trong một lần chờ dài.

### 4.2. Readiness không dành riêng cho đọc và ghi

Một poller có thể báo kết nối đóng, lỗi, trạng thái chấp nhận kết nối mới hoặc sự kiện của thiết bị. Ý nghĩa chính xác phụ thuộc loại handle và API. Không nên diễn giải mọi sự kiện trả về như một lần đọc thành công.

## 5. Đọc dữ liệu: partial read, would-block và EOF

Khi socket báo readable, một lần đọc có thể:

- Trả về một số byte nhỏ hơn kích thước buffer.
- Trả về không có dữ liệu tạm thời theo quy tắc non-blocking.
- Báo EOF khi phía gửi đã đóng hướng gửi dữ liệu.
- Báo lỗi kết nối hoặc lỗi hệ thống.

Mã giả:

~~~text
onReadable(socket):
    while true:
        result = tryReadNonBlocking(socket, buffer)

        if result.bytes > 0:
            appendToInputState(result.bytes)
            continue

        if result.wouldBlock:
            return

        if result.eof:
            closeOrFinishReadSide(socket)
            return

        if result.error:
            handleReadError(result.error)
            return
~~~

### 5.1. Partial read là kết quả bình thường

Một lần đọc không nhất thiết lấp đầy buffer. Nếu giao thức ứng dụng cần một thông điệp có độ dài xác định, runtime phải lưu phần đã nhận và tiếp tục đọc cho tới khi:

- Đủ dữ liệu cho một thông điệp.
- Gặp EOF trước khi đủ dữ liệu.
- Hết thời gian chờ.
- Bị hủy.
- Gặp lỗi không thể tiếp tục.

Không được coi một lần đọc trả về ít byte là lỗi nếu API cho phép partial read.

### 5.2. Would-block không phải lỗi nghiêm trọng

Với non-blocking I/O, thao tác có thể báo rằng hiện tại chưa thể tiến hành thêm mà không chờ. Đây là trạng thái bình thường. Ứng dụng thường dừng vòng đọc và chờ poller báo readiness tiếp theo.

### 5.3. EOF không giống would-block

Would-block nghĩa là chưa thể đọc thêm ngay lúc này; kết nối có thể vẫn mở. EOF nghĩa là phía gửi đã kết thúc luồng dữ liệu theo ngữ nghĩa của handle. Với socket hướng dòng, EOF ở chiều đọc không nhất thiết đồng nghĩa chiều ghi cũng đã đóng.

### 5.4. Đọc tới khi nào?

Với edge-triggered readiness, một cách xử lý phổ biến là tiếp tục đọc non-blocking cho tới khi nhận would-block, EOF hoặc lỗi. Nếu dừng khi vẫn còn dữ liệu sẵn sàng, ứng dụng có thể không nhận được cạnh mới như mong đợi.

Với level-triggered, poller thường tiếp tục báo khi điều kiện readable còn tồn tại, nhưng ứng dụng vẫn cần xử lý hợp đồng và tránh vòng lặp bận.

## 6. Ghi dữ liệu: partial write và writable

Một handle writable cho biết có thể thử ghi mà không phải chờ theo điều kiện hiện tại. Nó không bảo đảm toàn bộ buffer sẽ được ghi.

~~~text
onWritable(connection):
    while outputQueue.hasData():
        chunk = outputQueue.currentChunk()
        result = tryWriteNonBlocking(connection, chunk.remaining)

        if result.bytes > 0:
            chunk.advance(result.bytes)
            continue

        if result.wouldBlock:
            keepWriteInterest(connection)
            return

        if result.error:
            handleWriteError(result.error)
            return

    disableWriteInterest(connection)
~~~

### 6.1. Theo dõi offset

Nếu chỉ ghi được một phần buffer, ứng dụng phải lưu offset để lần sau tiếp tục từ byte chưa gửi. Gửi lại toàn bộ buffer sẽ tạo dữ liệu trùng lặp ở phía nhận.

### 6.2. Chỉ đăng ký writable khi có dữ liệu cần ghi

Nhiều socket thường ở trạng thái writable phần lớn thời gian. Nếu luôn đăng ký sự kiện ghi dù hàng đợi đầu ra rỗng, poller có thể liên tục trả sự kiện và làm event loop tiêu thụ CPU mà không tạo tiến triển.

Một chiến lược phổ biến là chỉ bật write interest khi có dữ liệu cần gửi và tắt khi hàng đợi đã rỗng.

### 6.3. Lỗi ghi và kết nối đóng

Writable không bảo đảm lần ghi sẽ thành công. Đầu bên kia có thể đóng kết nối, giới hạn tài nguyên có thể thay đổi hoặc thao tác có thể gặp lỗi. Chương trình phải xử lý kết quả của lần ghi thay vì suy ra thành công chỉ từ sự kiện readiness.

## 7. Level-triggered và edge-triggered readiness

Một số poller cung cấp hai kiểu thông báo phổ biến:

- **Level-triggered:** poller tiếp tục báo khi điều kiện sẵn sàng vẫn còn đúng.
- **Edge-triggered:** poller báo khi trạng thái chuyển sang sẵn sàng theo quy tắc của API; ứng dụng thường cần xử lý hết phần công việc hiện có trước khi chờ cạnh tiếp theo.

~~~text
Level-triggered:
Readable vẫn đúng
     |       |       |
     v       v       v
   Event   Event   Event

Edge-triggered:
Not ready -> Ready
                |
                v
              Event
~~~

### 7.1. Level-triggered

Ưu điểm là cách sử dụng thường đơn giản hơn: nếu ứng dụng chưa xử lý hết dữ liệu, điều kiện vẫn còn đúng và poller có thể tiếp tục báo. Nhược điểm là một handle chưa được xử lý có thể xuất hiện lặp lại, làm tăng số sự kiện.

### 7.2. Edge-triggered

Edge-triggered có thể giảm thông báo lặp và phù hợp với hệ thống cần xử lý nhiều handle. Nhưng ứng dụng phải tuân thủ quy tắc đọc/ghi tới khi không thể tiến hành thêm hoặc tới giới hạn đã thiết kế. Nếu bỏ dở dữ liệu mà không có cơ chế tiếp tục phù hợp, chương trình có thể chờ mãi vì không nhận thêm cạnh.

### 7.3. Công việc dài và ngân sách xử lý

Trong một event loop, xử lý một handle tới khi would-block có thể kéo dài nếu dữ liệu liên tục đến. Runtime có thể cần ngân sách byte hoặc thời gian để giữ fairness. Khi giới hạn xử lý trước khi drain hết, phải lưu trạng thái và tự lên lịch tiếp tục; không thể chỉ quay lại chờ cạnh mới nếu API không bảo đảm cạnh khác sẽ xuất hiện.

### 7.4. One-shot và rearm

Một số API hỗ trợ one-shot notification: sau khi một sự kiện được báo, đăng ký có thể bị vô hiệu hóa cho tới khi ứng dụng đăng ký lại. Cơ chế này giúp tránh nhiều worker cùng xử lý một handle và cho phép runtime kiểm soát thời điểm tái kích hoạt.

Rearm quá sớm có thể tạo xử lý chồng lấp; rearm quá muộn có thể làm giảm thông lượng. Cần tuân thủ quy tắc của poller và xác định rõ handle đang được worker hay event loop sở hữu.

## 8. Completion: gửi thao tác và nhận kết quả

Trong mô hình completion, chương trình không chỉ đăng ký quan tâm tới trạng thái handle. Nó gửi một thao tác I/O cụ thể, chẳng hạn đọc N byte vào buffer hoặc ghi một vùng dữ liệu, rồi nhận kết quả khi thao tác hoàn tất.

~~~text
operation = {
    kind: READ,
    handle: socket,
    buffer: receiveBuffer,
    requestId: requestId
}

submitAsync(operation)

while running:
    completions = completionQueue.wait(timeout)
    for completion in completions:
        handleCompletion(completion)
~~~

### 8.1. Completion event chứa gì?

Tùy API, một completion có thể mang:

- Định danh thao tác hoặc khóa ngữ cảnh.
- Handle hoặc request liên quan.
- Số byte đã đọc/ghi.
- Mã trạng thái hoặc lỗi.
- Thông tin buffer hoặc vùng dữ liệu.
- Thời điểm hoặc metadata phục vụ chẩn đoán.

Không nên giả định mọi API có cùng cấu trúc sự kiện. Ứng dụng cần ánh xạ completion về đúng thao tác đã gửi.

### 8.2. Một thao tác có thể hoàn tất một phần

Completion không nhất thiết có nghĩa toàn bộ thông điệp ứng dụng đã hoàn tất. Nó thường báo kết quả của một thao tác I/O cụ thể. Nếu thao tác chỉ chuyển được một phần dữ liệu, ứng dụng có thể cần gửi thao tác kế tiếp với offset và phần buffer còn lại.

### 8.3. Thành công và lỗi đều là kết quả cần xử lý

Completion có thể báo thành công, EOF, cancellation hoặc lỗi. Một thao tác đã hoàn tất với lỗi vẫn là một sự kiện cần được xử lý để giải phóng trạng thái và quyết định bước tiếp theo.

### 8.4. Không chờ completion bằng cách đọc lại readiness

Trong mô hình completion, thao tác đã được gửi và hệ thống sẽ công bố kết quả theo hợp đồng. Chương trình cần chờ completion queue hoặc cơ chế notification tương ứng. Việc tiếp tục thăm dò readiness của handle không thay thế việc nhận kết quả của thao tác đã gửi.

## 9. Reactor và proactor

Hai mô hình kiến trúc thường được dùng để mô tả readiness và completion:

- **Reactor:** chờ readiness event rồi gọi handler để ứng dụng thực hiện thao tác I/O non-blocking.
- **Proactor:** gửi thao tác bất đồng bộ; khi thao tác hoàn tất, hệ thống gọi handler hoặc đưa completion event tới runtime.

~~~text
REACTOR / READINESS
Ứng dụng đăng ký READ
        |
        v
Poller báo READABLE
        |
        v
Ứng dụng gọi read()
        |
        v
Xử lý byte thực tế

PROACTOR / COMPLETION
Ứng dụng submit READ operation
        |
        v
Hệ thống thực hiện I/O
        |
        v
Completion event + kết quả
        |
        v
Ứng dụng xử lý kết quả
~~~

### 9.1. Không phải mọi runtime đều thuần reactor hoặc thuần proactor

Một ứng dụng có thể dùng readiness cho socket, completion cho một loại I/O khác và thread pool để chạy API blocking. Runtime có thể che các khác biệt này sau một giao diện bất đồng bộ thống nhất.

### 9.2. Completion được mô phỏng bằng worker

Nếu hệ điều hành không cung cấp completion API phù hợp cho một loại thao tác, runtime có thể gửi thao tác blocking vào thread pool. Khi worker hoàn tất, runtime phát completion nội bộ. Ở phía ứng dụng, kết quả có thể trông giống completion, nhưng cơ chế bên dưới là worker thực hiện thao tác đồng bộ trên luồng riêng.

Điều này có ý nghĩa khi phân tích giới hạn: số worker, queue và thời gian chờ trong pool có thể trở thành nút thắt.

## 10. Vòng đời của một thao tác I/O completion

Một thao tác completion thường đi qua các trạng thái:

~~~text
CREATED
   |
   v
SUBMITTED
   |
   +------> COMPLETED
   |
   +------> FAILED
   |
   +------> CANCELLATION_REQUESTED
                    |
                    v
             COMPLETED_OR_CANCELLED
~~~

Đây là sơ đồ khái niệm; trạng thái chính xác phụ thuộc API.

### 10.1. Buffer phải còn hợp lệ

Khi submit một thao tác đọc/ghi bất đồng bộ, hệ thống có thể tiếp tục truy cập buffer sau khi hàm submit đã trả về. Vì vậy, buffer phải còn tồn tại, không bị di chuyển hoặc tái sử dụng cho mục đích khác cho tới khi API xác nhận thao tác không còn sử dụng nó.

### 10.2. Request context phải còn hợp lệ

Thông tin liên kết thao tác với request cũng cần sống đủ lâu. Có thể dùng một operation object, token hoặc ID duy nhất. Không nên truyền một con trỏ tới biến tạm trên stack rồi để thao tác bất đồng bộ dùng sau khi hàm chứa biến đó đã kết thúc.

### 10.3. Một completion phải được ghép đúng operation

Nhiều thao tác trên cùng handle có thể hoàn tất theo thứ tự khác thứ tự submit, trừ khi API hoặc giao thức của ứng dụng quy định khác. Completion cần mang operation ID hoặc context để xác định kết quả thuộc thao tác nào.

### 10.4. Không giả định completion queue giữ thứ tự nghiệp vụ

Completion phản ánh tiến độ của thao tác, không tự động bảo đảm thứ tự thông điệp hay thứ tự request theo ý ứng dụng. Nếu cần giữ thứ tự, ứng dụng phải quản lý sequence number hoặc chỉ cho phép một thao tác phù hợp hoạt động tại một thời điểm.

## 11. Cancellation và completion đến muộn

Hủy một thao tác bất đồng bộ thường là một yêu cầu gửi tới hệ thống, không phải bằng chứng rằng thao tác đã dừng ngay lập tức.

Có thể xảy ra:

- Thao tác hoàn tất trước khi yêu cầu hủy được xử lý.
- Hủy thành công và completion báo trạng thái đã hủy.
- Hủy không được hỗ trợ hoặc không còn hiệu lực.
- Completion thành công đã nằm trong queue trước khi ứng dụng xử lý cancellation.
- Một completion đến sau khi request ở tầng ứng dụng đã timeout.

### 11.1. Hủy và hoàn tất là hai sự kiện có thể cạnh tranh

Ứng dụng nên mô hình hóa trạng thái request để chỉ một kết quả cuối cùng được chấp nhận:

~~~text
PENDING -> COMPLETED
PENDING -> CANCELLED
PENDING -> TIMED_OUT
PENDING -> FAILED
~~~

Khi một trạng thái cuối đã được chấp nhận, sự kiện đến sau cần được xử lý như kết quả muộn, duplicate hoặc thông tin cleanup. Không được công bố kết quả lần thứ hai.

### 11.2. Không giải phóng buffer ngay sau khi gửi yêu cầu hủy

Yêu cầu hủy có thể chưa hoàn tất. Buffer và operation context chỉ được giải phóng khi hợp đồng API xác nhận hệ thống không còn truy cập chúng, thường qua completion hoặc một tín hiệu kết thúc tương ứng.

### 11.3. Generation token chống completion cũ

Nếu slot request hoặc handle được tái sử dụng, một completion cũ có thể đến sau và trỏ tới slot hiện đang thuộc request mới. Gắn generation number vào operation context giúp event loop kiểm tra completion có còn thuộc phiên sử dụng hiện tại không.

## 12. Nhiều thao tác đồng thời trên cùng một handle

Một kết nối có thể có thao tác đọc và ghi đang chờ cùng lúc. Một số API cho phép nhiều thao tác cùng loại; một số yêu cầu ứng dụng giới hạn số thao tác outstanding hoặc tuân theo quy tắc cụ thể.

Các câu hỏi cần trả lời:

- Có được submit nhiều read cùng lúc không?
- Các write có giữ thứ tự submit không?
- Buffer nào thuộc thao tác nào?
- Khi đóng handle, các thao tác đang chờ nhận trạng thái gì?
- Có thể hủy riêng một operation hay chỉ hủy toàn bộ handle?
- Completion được dispatch tới loop nào?

### 12.1. Thứ tự byte và thứ tự operation

Với giao thức dạng stream, thứ tự byte trên kết nối có ý nghĩa. Dù runtime có thể xử lý nhiều request nội bộ đồng thời, nó cần một chiến lược để ghép và phát dữ liệu đúng thứ tự giao thức. Không nên suy ra thứ tự hoàn tất của callback đồng nghĩa thứ tự byte được gửi.

### 12.2. Tránh nhiều reader tranh cùng luồng dữ liệu

Nếu nhiều thao tác đọc cùng một socket, dữ liệu có thể được phân chia giữa các thao tác theo cách không phù hợp với parser của ứng dụng. Nhiều thiết kế chọn một reader sở hữu luồng đầu vào, sau đó phân phối các thông điệp đã tách thành task riêng.

## 13. Khác biệt giữa socket, tệp và thiết bị

Không phải mọi loại I/O có cùng khả năng readiness hoặc completion.

| Nguồn I/O | Đặc điểm cần lưu ý |
| --- | --- |
| **Socket mạng** | Thường hỗ trợ readiness multiplexing; đọc/ghi có thể partial; kết nối có thể đóng hoặc lỗi giữa các lần readiness |
| **Tệp thông thường** | Có thể không cung cấp readiness hữu ích giống socket; thao tác tệp bất đồng bộ phụ thuộc hệ điều hành và runtime |
| **Thiết bị** | Sự kiện có thể đến qua interrupt, event queue hoặc driver; quy tắc truy cập phụ thuộc thiết bị |
| **Pipe hoặc channel** | Có thể hỗ trợ readiness; cần xử lý EOF, đóng đầu ghi và giới hạn buffer |
| **Timer** | Không truyền payload I/O; tạo sự kiện khi tới hạn, nhưng callback có thể chạy trễ |

### 13.1. Readiness của tệp thông thường

Một tệp đã nằm trong cache hệ thống có thể đọc ngay, nhưng điều đó không bảo đảm mọi thao tác tệp sẽ không block. Một số poller không cung cấp readiness có ích cho tệp thông thường hoặc xử lý chúng khác socket.

Nếu cần tránh chặn event loop khi đọc tệp, runtime có thể dùng API I/O bất đồng bộ thực sự hoặc offload thao tác sang thread pool.

### 13.2. I/O thiết bị và memory-mapped I/O

Thiết bị có thể yêu cầu thứ tự truy cập, căn chỉnh, cache policy và memory barrier riêng. Không nên coi thao tác đọc/ghi vùng nhớ ánh xạ thiết bị giống một socket readiness event. Cần theo tài liệu driver và API nền tảng.

## 14. Đăng ký, hủy đăng ký và vòng đời handle

Poller thường giữ một liên kết giữa handle và loại sự kiện cần theo dõi. Khi handle đóng hoặc được tái sử dụng, runtime phải cập nhật đăng ký để sự kiện cũ không bị áp dụng nhầm.

### 14.1. Stale event

Một sự kiện có thể đã được poller trả về nhưng chưa được event loop xử lý thì handle đã bị đóng. Nếu ID hoặc descriptor được hệ thống tái sử dụng cho một handle mới, sự kiện cũ có thể bị nhầm với handle mới.

Có thể dùng:

- Token hoặc generation gắn với lần đăng ký.
- Trạng thái đóng được kiểm tra trước khi xử lý.
- Quy tắc ownership bảo đảm chỉ một thành phần đóng handle.
- Hủy đăng ký và drain sự kiện theo hợp đồng của poller.

### 14.2. Hủy đăng ký không nhất thiết xóa sự kiện đã được trả về

Nếu poller đã tạo một batch sự kiện, thao tác unregister có thể không loại bỏ một sự kiện đã nằm trong batch đó. Handler cần kiểm tra trạng thái và token trước khi truy cập tài nguyên.

### 14.3. Đóng handle trong khi I/O đang chờ

Khi đóng socket hoặc tệp, thao tác đang chờ có thể thất bại, bị hủy hoặc hoàn tất tùy API. Phải xử lý kết quả cuối cùng và bảo đảm buffer không bị giải phóng quá sớm.

## 15. Backpressure và giới hạn số thao tác đang chờ

Một chương trình có thể nhận I/O nhanh hơn khả năng xử lý. Nếu mỗi readiness event tạo thêm task hoặc mỗi request submit thêm operation mà không giới hạn, hàng đợi và buffer có thể tăng không kiểm soát.

Nên giới hạn:

- Số kết nối đang hoạt động.
- Số operation outstanding trên mỗi handle và toàn tiến trình.
- Tổng byte buffer đang được giữ.
- Số completion chưa được xử lý.
- Số công việc được gửi vào thread pool.
- Số request đang chờ dịch vụ phụ thuộc.

### 15.1. Ngừng đọc khi ứng dụng quá tải

Với socket stream, ứng dụng có thể tạm ngừng đăng ký read interest hoặc tạm dừng nhận thêm dữ liệu khi hàng đợi xử lý đã đầy. Điều này có thể làm áp lực truyền ngược về phía gửi thông qua cơ chế flow control của giao thức.

Khi có khả năng xử lý trở lại, ứng dụng đăng ký đọc tiếp theo quy tắc poller.

### 15.2. Giới hạn theo byte

Đếm số operation không đủ nếu mỗi operation có buffer rất lớn. Cần tính tổng dung lượng buffer, payload và dữ liệu chờ xử lý. Giới hạn theo byte giúp kiểm soát bộ nhớ sát hơn.

### 15.3. Completion queue cũng cần được tiêu thụ

Nếu worker hoặc hệ thống liên tục tạo completion nhưng event loop xử lý chậm, queue có thể tăng. Cần theo dõi queue depth, đặt ngân sách xử lý mỗi vòng và điều chỉnh tốc độ submit.

## 16. Fairness khi xử lý nhiều nguồn sự kiện

Một event loop có thể nhận readiness event, completion, timer và callback nội bộ. Nếu xử lý một loại sự kiện vô hạn trước khi chuyển sang loại khác, timer hoặc I/O khác có thể bị đói.

Một chính sách có thể giới hạn số sự kiện xử lý trong mỗi vòng:

~~~text
while running:
    process up to N completions
    process due timers
    process up to M readiness events
    run up to K internal callbacks
    wait for more events
~~~

Thứ tự và ngân sách chính xác phụ thuộc mục tiêu của runtime. Điều quan trọng là không để một nguồn sự kiện liên tục tạo việc làm các nguồn khác không có cơ hội tiến triển.

### 16.1. Sự kiện lặp và busy loop

Nếu ứng dụng không xóa write interest khi không còn dữ liệu, hoặc không xử lý đúng edge-triggered event, poller có thể trả sự kiện liên tục. Event loop lúc đó bận nhưng không tạo tiến triển hữu ích.

### 16.2. Sự kiện ưu tiên cao

Timeout, cancellation hoặc lỗi kết nối có thể cần xử lý sớm. Tuy nhiên, ưu tiên tuyệt đối cho một loại sự kiện có thể gây starvation. Có thể dùng ngân sách, aging hoặc hàng đợi riêng để cân bằng.

## 17. Ví dụ readiness: máy chủ socket

Giả sử một máy chủ xử lý nhiều kết nối TCP. Mỗi kết nối có buffer đầu vào, parser, hàng đợi đầu ra và trạng thái đóng.

~~~text
onReadable(connection):
    while true:
        result = nonBlockingRead(connection, inputBuffer)

        if result.bytes > 0:
            parser.append(inputBuffer, result.bytes)
            dispatchCompleteMessages(parser)
            continue

        if result.wouldBlock:
            return

        if result.eof:
            markPeerWriteClosed(connection)
            finishOrCloseWhenOutputDrained(connection)
            return

        handleConnectionError(connection, result.error)
        return

onWritable(connection):
    while outputQueue.hasData():
        result = nonBlockingWrite(connection, outputQueue.remaining)

        if result.bytes > 0:
            outputQueue.advance(result.bytes)
            continue

        if result.wouldBlock:
            keepWriteInterest(connection)
            return

        handleConnectionError(connection, result.error)
        return

    disableWriteInterest(connection)
~~~

### 17.1. Các điểm cần bảo đảm

- Socket ở chế độ non-blocking.
- Parser giữ phần dữ liệu chưa đủ thành thông điệp.
- Read loop dừng đúng khi would-block hoặc đạt ngân sách đã thiết kế.
- Output queue lưu offset để không gửi trùng byte.
- Write interest chỉ bật khi có dữ liệu cần gửi.
- EOF ở chiều đọc không tự động xóa dữ liệu đầu ra còn chờ.
- Đóng kết nối phải vô hiệu hóa hoặc kiểm tra sự kiện cũ.

## 18. Ví dụ completion: đọc một tệp bất đồng bộ

Giả sử chương trình cần đọc một vùng dữ liệu của tệp mà không chặn luồng điều phối. Runtime tạo operation context và gửi yêu cầu đọc:

~~~text
operation = createReadOperation(
    fileHandle,
    offset,
    buffer,
    requestedLength
)

if not submitAsync(operation):
    handleSubmissionFailure(operation)
    releaseOperationWhenSafe(operation)

onCompletion(completion):
    operation = lookupOperation(completion.operationId)

    if operation is missing:
        handleStaleCompletion(completion)
        return

    if completion.error:
        handleReadFailure(operation, completion.error)
    else if completion.eof:
        finishRead(operation)
    else:
        consumeBytes(operation.buffer, completion.bytes)
        continueIfMoreDataNeeded(operation)

    releaseOperationAfterCompletion(operation)
~~~

Đây là mã giả. Hợp đồng API có thể quy định cách biểu diễn EOF, lỗi, cancellation và thời điểm buffer được phép tái sử dụng khác nhau. Nếu thao tác submit thất bại ngay, ứng dụng phải xử lý theo quy tắc rằng operation có được nhận vào hệ thống hay chưa.

### 18.1. Submit thành công không có nghĩa I/O đã xong

Submit thành công thường chỉ có nghĩa hệ thống đã nhận yêu cầu. Buffer và operation context phải tiếp tục tồn tại cho tới khi nhận được trạng thái cuối theo hợp đồng.

### 18.2. Số byte hoàn tất có thể nhỏ hơn yêu cầu

Nếu cần đọc đủ một vùng, ứng dụng có thể submit thao tác tiếp theo với offset tăng theo số byte đã nhận. Phải có quy tắc dừng khi EOF, lỗi, cancellation hoặc đủ dữ liệu.

## 19. Quan sát và chẩn đoán

Để phân tích hiệu năng I/O, cần đo thời gian và số lượng ở từng giai đoạn.

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| **Registered handles** | Có bao nhiêu handle đang được theo dõi? |
| **Readiness events** | Có bao nhiêu sự kiện readable/writable/error được trả về? |
| **Completion count** | Có bao nhiêu operation hoàn tất trong một khoảng thời gian? |
| **Outstanding operations** | Có bao nhiêu thao tác đã submit nhưng chưa có kết quả cuối? |
| **Partial I/O rate** | Tỷ lệ thao tác chỉ đọc/ghi được một phần là bao nhiêu? |
| **Would-block rate** | Bao nhiêu lần thử I/O phải dừng và chờ tiếp? |
| **Completion latency** | Thời gian từ submit tới completion là bao lâu? |
| **Dispatch delay** | Completion đã có nhưng mất bao lâu mới được event loop xử lý? |
| **Queue depth** | Hàng đợi I/O, completion và worker đang dài tới đâu? |
| **Buffer bytes in flight** | Bao nhiêu byte đang được giữ bởi thao tác đang chờ? |
| **Timeout/cancellation count** | Có bao nhiêu thao tác hết hạn hoặc bị hủy? |
| **Event loop lag** | Loop xử lý sự kiện muộn bao nhiêu so với thời điểm dự kiến? |

### 19.1. Phân biệt I/O chậm với dispatch chậm

Nếu submit tới completion mất nhiều thời gian, nguyên nhân có thể nằm ở thiết bị, mạng, hàng đợi hệ thống hoặc tải I/O. Nếu completion được tạo đúng lúc nhưng event loop xử lý muộn, vấn đề có thể nằm ở callback dài, loop bận hoặc completion queue tăng.

### 19.2. Gắn định danh cho operation

Ghi operation ID, request ID, handle generation, thời điểm submit, completion status, byte count và cancellation state giúp nối đúng các sự kiện. Không chỉ ghi một dòng “read completed” mà thiếu thông tin xác định thao tác nào.

### 19.3. Log không thay thế việc quản lý trạng thái

Log giúp điều tra nhưng không làm cho operation an toàn. Mọi completion vẫn phải đi qua kiểm tra trạng thái, token và ownership trước khi sử dụng buffer hoặc cập nhật request.

## 20. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Coi readiness là completion | Giả định đã có đủ dữ liệu dù chưa đọc | Thực hiện I/O non-blocking và kiểm tra byte count |
| Dùng blocking I/O sau readiness | Event loop có thể bị chặn | Dùng non-blocking operation |
| Không xử lý partial read/write | Mất dữ liệu hoặc gửi trùng | Theo dõi offset và trạng thái parser |
| Coi would-block là lỗi kết nối | Đóng kết nối không cần thiết | Chờ readiness tiếp theo |
| Coi EOF là would-block | Chờ vô hạn trên kết nối đã kết thúc chiều đọc | Xử lý EOF theo ngữ nghĩa handle |
| Giữ write interest khi không có dữ liệu | Event loop có thể busy loop | Tắt write interest khi output queue rỗng |
| Không drain đúng edge-triggered event | Bỏ lỡ dữ liệu còn sẵn sàng | Tiếp tục tới would-block hoặc tự lên lịch phần còn lại |
| Giải phóng buffer trước completion | Hệ thống có thể ghi/đọc vào vùng không còn hợp lệ | Giữ buffer tới khi operation kết thúc theo hợp đồng |
| Áp dụng completion cũ vào request mới | Hỏng trạng thái do tái sử dụng slot/handle | Operation ID và generation token |
| Giả định completion theo thứ tự submit | Ghép sai kết quả hoặc sai thứ tự nghiệp vụ | Định danh từng operation và tự quản lý thứ tự |
| Hủy rồi giải phóng ngay | Use-after-free nếu I/O vẫn đang truy cập buffer | Chờ trạng thái hủy/hoàn tất cuối |
| Queue không giới hạn | Bộ nhớ tăng và latency kéo dài | Backpressure, giới hạn theo item và byte |
| Không xử lý stale event sau unregister | Truy cập handle đã đóng | Kiểm tra generation và trạng thái trước khi xử lý |

## 21. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Polling luôn là vòng lặp bận.”**  
Poller có thể chờ sự kiện và ngủ cho tới khi có thông báo; active polling mới là liên tục kiểm tra trạng thái.

**Nhầm lẫn 2 — “Readable nghĩa là đã đọc xong.”**  
Readable chỉ báo có thể thử đọc. Thao tác có thể trả một phần, would-block, EOF hoặc lỗi.

**Nhầm lẫn 3 — “Writable nghĩa là ghi được toàn bộ buffer.”**  
Một lần ghi có thể chỉ chuyển được một phần byte.

**Nhầm lẫn 4 — “Completion chỉ là một readiness event khác.”**  
Readiness báo trạng thái của handle; completion báo kết quả của một operation đã submit.

**Nhầm lẫn 5 — “Submit thành công nghĩa là thao tác đã hoàn tất.”**  
Submit thường chỉ xác nhận hệ thống đã nhận yêu cầu; cần chờ completion.

**Nhầm lẫn 6 — “Hủy operation là buffer được giải phóng ngay.”**  
Buffer có thể vẫn được hệ thống sử dụng cho tới khi trạng thái cuối được xác nhận.

**Nhầm lẫn 7 — “Completion luôn đến theo thứ tự submit.”**  
Nhiều operation có thể hoàn tất theo thứ tự khác; cần định danh và quản lý thứ tự ở tầng ứng dụng.

**Nhầm lẫn 8 — “Mọi loại tệp đều có readiness giống socket.”**  
Khả năng poll và async I/O khác nhau giữa socket, tệp thường và thiết bị.

**Nhầm lẫn 9 — “Unregister xóa mọi event cũ.”**  
Sự kiện đã được trả về hoặc nằm trong batch có thể vẫn cần được xử lý như stale event.

**Nhầm lẫn 10 — “Thêm queue lớn là giải pháp cho tải cao.”**  
Queue lớn có thể chỉ giữ nhiều buffer hơn và làm tăng thời gian chờ; cần giới hạn và backpressure.

## 22. Tự kiểm tra kiến thức

### Tình huống A: readiness nhưng chưa đủ dữ liệu

Poller báo socket readable, nhưng lần đọc chỉ nhận được 20 byte trong khi parser cần 100 byte. Chương trình nên làm gì?

**Gợi ý:** lưu 20 byte, tiếp tục chờ và đọc phần còn lại theo readiness; không coi một lần đọc là một thông điệp hoàn chỉnh.

### Tình huống B: would-block

Một socket đã báo readable nhưng thao tác non-blocking trả would-block. Đây có nhất thiết là lỗi nghiêm trọng không?

**Gợi ý:** không. Readiness là tín hiệu theo thời điểm; trạng thái có thể thay đổi. Dừng vòng đọc và chờ sự kiện tiếp theo.

### Tình huống C: edge-triggered

Ứng dụng nhận một edge readable nhưng chỉ đọc một phần dữ liệu rồi quay lại chờ. Vì sao có thể bị treo?

**Gợi ý:** nếu vẫn còn dữ liệu sẵn sàng, trạng thái không chuyển cạnh mới. Cần drain tới would-block hoặc tự lên lịch tiếp tục theo giao thức.

### Tình huống D: completion và buffer

Một thao tác đọc bất đồng bộ đã submit. Hàm submit trả về; ứng dụng muốn tái sử dụng buffer cho request khác. Có an toàn không?

**Gợi ý:** chưa. Buffer phải còn hợp lệ cho tới khi hệ thống xác nhận operation không còn truy cập nó.

### Tình huống E: timeout và completion

Request đã timeout ở tầng ứng dụng nhưng completion thành công đến sau. Nên làm gì?

**Gợi ý:** kiểm tra trạng thái và operation token; không công bố kết quả lần thứ hai. Xử lý hoặc giải phóng dữ liệu muộn theo ownership.

### Tình huống F: completion không theo thứ tự

Hai thao tác đọc/ghi đã submit theo thứ tự A rồi B nhưng completion B tới trước A. Có thể ghép kết quả theo thứ tự nhận không?

**Gợi ý:** không nếu cần nhận diện đúng operation hoặc giữ thứ tự nghiệp vụ. Dùng operation ID và sequence để ghép kết quả.

### Tình huống G: event loop bận

Completion queue liên tục có sự kiện mới và loop drain tới khi rỗng. Timer bị xử lý muộn. Có thể cải thiện thế nào?

**Gợi ý:** đặt ngân sách số completion hoặc thời gian mỗi vòng, rồi quay lại xử lý timer và readiness.

## 23. Ghi nhớ cốt lõi

**Readiness cho biết một thao tác I/O có thể được thử; completion cho biết một thao tác đã gửi có kết quả.** Đây là hai hợp đồng khác nhau và quyết định cách runtime quản lý tiến độ, buffer và trạng thái.

- Active polling liên tục kiểm tra; event polling có thể chờ poller đánh thức.
- Readiness thường đi cùng non-blocking I/O; ứng dụng phải xử lý partial read/write, would-block, EOF và lỗi.
- Level-triggered có thể tiếp tục báo khi điều kiện còn đúng; edge-triggered yêu cầu xử lý đủ hoặc tự lên lịch phần còn lại.
- Completion gắn với operation đã submit và có thể mang byte count, trạng thái hoặc lỗi.
- Buffer và operation context phải sống đủ lâu; cancellation không đồng nghĩa hệ thống đã ngừng truy cập chúng.
- Operation ID, generation token và state machine giúp xử lý completion muộn, stale event và handle tái sử dụng.
- Backpressure, giới hạn outstanding operation và ngân sách mỗi vòng bảo vệ bộ nhớ, fairness và latency.
- Socket, tệp thường và thiết bị có khả năng readiness/completion khác nhau; cần theo hợp đồng API thực tế.

Hiểu đúng readiness và completion giúp chương trình sử dụng I/O hiệu quả, tránh chặn luồng điều phối và quản lý an toàn những thao tác đang chờ. Đây là kiến thức nền tảng của **runtime chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
