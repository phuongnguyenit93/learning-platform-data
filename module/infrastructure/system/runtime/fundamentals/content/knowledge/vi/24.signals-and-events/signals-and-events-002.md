# Cách hệ điều hành chuyển một số điều kiện thành thông báo cho tiến trình

## 1. Từ một điều kiện trong hệ thống tới thông báo cho chương trình

Trong khi chương trình chạy, nhiều điều kiện có thể xuất hiện bên ngoài luồng lệnh hiện tại: một tiến trình con kết thúc, bộ định thời tới hạn, dữ liệu mạng đến, thiết bị báo lỗi, người dùng yêu cầu dừng hoặc hệ điều hành phát hiện một tình trạng cần xử lý. Chương trình cần một cách nhận biết những điều kiện đó mà không phải liên tục kiểm tra mọi nguồn.

Hệ điều hành cung cấp nhiều cơ chế để chuyển một điều kiện thành thông báo mà tiến trình có thể quan sát:

- **Signal (tín hiệu):** một dạng thông báo có ý nghĩa được hệ điều hành chuyển tới tiến trình hoặc luồng, thường để báo một sự kiện như yêu cầu kết thúc, lỗi hoặc thay đổi trạng thái.
- **Event notification (thông báo sự kiện):** một cơ chế báo rằng một đối tượng hoặc nguồn đã chuyển trạng thái, hoặc một thao tác đã có kết quả. Thông báo có thể được biểu diễn bằng trạng thái có thể chờ, một bản ghi trong hàng đợi hoặc một completion record.
- **Waitable object (đối tượng có thể chờ):** một đối tượng hệ thống có trạng thái mà luồng có thể đợi cho tới khi điều kiện trở thành đúng, ví dụ event, semaphore, timer hoặc tiến trình kết thúc trên các nền tảng hỗ trợ.

Các cơ chế này giúp chương trình phản ứng với môi trường, phối hợp luồng và quản lý vòng đời tiến trình. Tuy nhiên, một thông báo không phải lúc nào cũng chứa đầy đủ dữ liệu của sự kiện; đôi khi nó chỉ báo rằng chương trình cần kiểm tra trạng thái thật.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là các cơ chế và dịch vụ phục vụ việc thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Bài này giải thích cách hệ điều hành phát sinh, lưu giữ, chuyển và tiêu thụ tín hiệu/sự kiện ở mức tiến trình và runtime; ví dụ cụ thể có thể khác nhau theo nền tảng.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt condition, event, signal và event notification.
2. Mô tả vòng đời từ lúc điều kiện xuất hiện tới lúc tiến trình xử lý thông báo.
3. Giải thích signal pending, signal mask, delivery và các giới hạn của signal handler.
4. Phân biệt thông báo dạng trạng thái với thông báo dạng bản ghi trong hàng đợi.
5. Nhận diện lost wakeup, event coalescing, queue overflow và race condition.
6. Tích hợp thông báo hệ điều hành với event loop và vòng đời tiến trình.
7. Thiết kế xử lý shutdown, timer, child process và I/O event an toàn.

## 2. Condition, event và notification là gì?

Ba từ này thường được dùng gần nhau nhưng mô tả ba khía cạnh khác nhau:

- **Condition (điều kiện):** một sự thật hoặc trạng thái trong hệ thống, ví dụ socket có dữ liệu, timer đã hết hạn hoặc tiến trình con đã kết thúc.
- **Event (sự kiện):** việc một điều kiện xảy ra hoặc chuyển trạng thái tại một thời điểm, ví dụ một gói tin đến hoặc một tiến trình kết thúc.
- **Notification (thông báo):** cơ chế giúp một thành phần khác biết rằng sự kiện đã xảy ra hoặc điều kiện cần được kiểm tra.

Ví dụ, khi một tiến trình con kết thúc:

1. Kernel ghi nhận trạng thái kết thúc của tiến trình con.
2. Hệ thống làm cho điều kiện “có tiến trình con cần được thu thập trạng thái” trở thành đúng.
3. Cơ chế notification có thể đánh thức tiến trình cha hoặc làm một signal trở thành pending.
4. Tiến trình cha được chạy và gọi API phù hợp để lấy exit status.

Signal trong ví dụ này là thông báo; trạng thái kết thúc thực tế vẫn được lấy qua API quản lý tiến trình. Không nên giả định signal tự chứa toàn bộ thông tin về tiến trình con.

### 2.1. Thông báo không nhất thiết là dữ liệu

Một thông báo có thể chỉ nói “có việc cần kiểm tra”. Ví dụ, một readiness event báo socket có thể đọc; ứng dụng vẫn phải gọi thao tác đọc và kiểm tra số byte thực tế. Một signal báo tiến trình cần xử lý yêu cầu dừng; ứng dụng cần chuyển sang trạng thái shutdown phù hợp.

### 2.2. Trạng thái có thể tồn tại lâu hơn thông báo

Một số cơ chế giữ trạng thái cho tới khi được reset hoặc tiêu thụ. Ví dụ, một event object có thể vẫn ở trạng thái signaled cho tới khi được reset. Một signal có thể ở trạng thái pending nếu chưa được phép giao. Ngược lại, một notification dạng xung hoặc một bản ghi queue có thể chỉ tồn tại trong thời gian ngắn.

Hiểu được thông báo là trạng thái bền trong một khoảng thời gian hay một sự kiện thoáng qua là điều quan trọng để tránh bỏ lỡ.

## 3. Vòng đời tổng quát của một notification

Một điều kiện hệ thống có thể đi qua các bước khái niệm:

~~~text
Điều kiện xuất hiện
        |
        v
Kernel / hệ điều hành ghi nhận
        |
        v
Tạo hoặc cập nhật trạng thái thông báo
        |
        v
Đánh dấu pending / signal object / queue record
        |
        v
Đánh thức hoặc cho phép tiến trình nhận thông báo
        |
        v
Runtime dispatch tới handler / event loop / waiter
        |
        v
Ứng dụng kiểm tra trạng thái và xử lý
        |
        v
Consume / acknowledge / reset / rearm
~~~

Đây là mô hình khái niệm. Không phải mọi API đều có một bước acknowledge riêng; có cơ chế tự tiêu thụ khi wait thành công, có cơ chế cần reset, có cơ chế chỉ đọc bản ghi rồi tiếp tục chờ.

### 3.1. Điều kiện và notification có thể tách thời điểm

Điều kiện có thể xuất hiện khi tiến trình đang chạy một đoạn mã khác. Kernel có thể ghi nhận điều kiện ngay, nhưng tiến trình chỉ xử lý notification sau khi được scheduler cấp CPU và cơ chế giao thông báo cho phép.

Do đó, thời điểm sự kiện xảy ra và thời điểm callback hoặc handler chạy thường khác nhau.

### 3.2. Notification có thể gộp nhiều lần xuất hiện

Một số cơ chế chỉ lưu trạng thái “đang có việc cần xử lý”. Nếu điều kiện xảy ra nhiều lần trước khi ứng dụng tiêu thụ thông báo, hệ thống có thể gộp các lần đó thành một trạng thái pending. Khi cần đếm từng lần hoặc giữ từng payload, phải dùng cơ chế có hàng đợi hoặc bộ đếm phù hợp.

## 4. Signal là gì?

Signal là một cơ chế thông báo của hệ điều hành. Signal thường có một định danh hoặc ý nghĩa đã quy ước, và có thể được gửi bởi kernel, một tiến trình khác hoặc chính tiến trình đang chạy.

Các tình huống thường gặp:

- Người dùng yêu cầu tiến trình dừng hoặc tạm dừng.
- Một tiến trình con thay đổi trạng thái.
- Một lỗi hoặc điều kiện đặc biệt được phát hiện.
- Bộ định thời phát sinh tín hiệu.
- Một tiến trình khác gửi yêu cầu điều khiển.

### 4.1. Signal không phải lời gọi hàm thông thường

Signal có thể được giao tại một thời điểm không do chương trình chọn. Vì vậy, signal handler phải tuân thủ những giới hạn đặc biệt. Nó không giống callback thông thường được event loop gọi tại một điểm do ứng dụng chủ động điều phối.

### 4.2. Signal không nhất thiết mang payload tùy ý

Một signal cơ bản thường mang định danh và một ý nghĩa đã quy ước. Một số nền tảng có dạng signal mở rộng hoặc real-time signal với dữ liệu bổ sung và khả năng xếp hàng, nhưng không nên giả định mọi signal đều mang payload hoặc được xếp hàng riêng lẻ.

### 4.3. Signal không thay thế giao thức ứng dụng

Signal phù hợp với thông báo điều khiển ngắn, lỗi hoặc trạng thái hệ thống. Nó không phải kênh truyền dữ liệu lớn, không bảo đảm xác nhận nghiệp vụ và không thay thế IPC/message queue khi cần payload, thứ tự hoặc lưu trữ bền vững.

## 5. Signal được gửi tới tiến trình hoặc luồng

Tùy hệ điều hành, signal có thể được gửi theo hướng tiến trình hoặc hướng một luồng cụ thể. Trong mô hình POSIX:

- Một số signal được gửi tới tiến trình; kernel chọn một luồng phù hợp để giao theo mask và quy tắc của hệ thống.
- Một số signal có thể được gửi trực tiếp tới một luồng.
- Signal mask được quản lý theo từng luồng; signal bị chặn có thể vẫn ở trạng thái pending.
- Disposition/handler của signal là thuộc tính được chia sẻ ở cấp tiến trình theo mô hình POSIX.

Không nên áp dụng nguyên xi các quy tắc POSIX cho mọi hệ điều hành. Các nền tảng khác có mô hình signal, exception, console control hoặc event object riêng.

### 5.1. Signal mask

Signal mask xác định những signal nào hiện không được phép giao tới luồng. Việc chặn signal không nhất thiết loại bỏ signal; signal có thể trở thành pending cho tới khi được bỏ chặn hoặc được xử lý theo quy tắc nền tảng.

### 5.2. Pending signal

Pending mô tả signal đã được phát sinh nhưng chưa được giao/tiêu thụ. Signal có thể pending vì bị chặn hoặc vì tiến trình/luồng chưa tới thời điểm xử lý.

### 5.3. Nhiều luồng và nơi nhận signal

Trong chương trình đa luồng, cần có chính sách rõ về signal nào được phép giao tới luồng nào. Nếu mọi luồng đều có thể nhận cùng loại signal, hành vi xử lý có thể khó suy luận. Một thiết kế phổ biến là chặn một số signal ở các worker và dành một luồng chuyên trách chờ/nhận chúng, nếu nền tảng hỗ trợ mô hình đó.

### 5.4. Không giả định signal process-directed luôn tới main thread

Trong mô hình POSIX, signal hướng tiến trình thường được giao cho một luồng không chặn signal đó theo các quy tắc lựa chọn của kernel. Không có bảo đảm đơn giản rằng nó luôn chạy trên luồng main. Nếu ứng dụng cần xử lý tập trung, phải thiết kế mask và cơ chế nhận phù hợp.

## 6. Disposition và cách xử lý signal

Một signal có thể có cách xử lý mặc định do hệ điều hành quy định. Ứng dụng thường có thể:

- Giữ hành vi mặc định.
- Bỏ qua signal nếu loại signal cho phép.
- Đăng ký handler để nhận và phản ứng.
- Chặn signal trong một khoảng thời gian hoặc ở một số luồng.

Trong mô hình POSIX, disposition là thuộc tính cấp tiến trình. Các signal đặc biệt không cho phép thay đổi hoặc bỏ qua theo cách thông thường.

### 6.1. Hành vi mặc định

Tùy signal, hành vi mặc định có thể là kết thúc tiến trình, dừng, tiếp tục hoặc bỏ qua. Ứng dụng cần hiểu hành vi này trước khi triển khai handler hoặc chính sách shutdown.

### 6.2. Bỏ qua signal

Bỏ qua có thể phù hợp với một signal không quan trọng đối với ứng dụng, nhưng cũng có thể làm mất cơ hội cleanup hoặc phản ứng với lỗi. Một số signal không thể bị bỏ qua hoặc chặn.

### 6.3. Handler

Handler là đoạn xử lý được hệ thống gọi khi signal được giao theo cơ chế của nền tảng. Handler cần ngắn, hạn chế thao tác và tránh gọi những API không an toàn trong ngữ cảnh bất đồng bộ.

### 6.4. Xử lý đồng bộ thay vì handler bất đồng bộ

Một số môi trường cho phép luồng chặn signal rồi chờ chúng bằng API đồng bộ, hoặc chuyển signal thành một nguồn sự kiện mà event loop có thể theo dõi. Cách này giúp logic ứng dụng chạy tại điểm điều phối có kiểm soát hơn.

## 7. Vì sao signal handler bị giới hạn?

Signal có thể ngắt luồng tại một thời điểm bất kỳ, kể cả khi luồng đang ở giữa một thao tác thư viện. Nếu handler gọi một hàm dùng cùng khóa nội bộ hoặc cập nhật cùng cấu trúc chưa hoàn tất, có thể gây deadlock hoặc làm hỏng trạng thái.

Trong môi trường POSIX, chỉ một tập API được chỉ định là async-signal-safe mới có thể được gọi an toàn từ signal handler. Các thao tác như cấp phát bộ nhớ, logging thông thường, thao tác chuỗi phức tạp hoặc dùng mutex không mặc nhiên an toàn.

### 7.1. Handler nên làm gì?

Một handler thường chỉ nên:

- Ghi một cờ đơn giản theo quy tắc an toàn của nền tảng.
- Ghi một byte hoặc thông báo nhỏ vào self-pipe/event channel nếu API được phép.
- Cập nhật trạng thái tối thiểu bằng primitive phù hợp và được tài liệu bảo đảm.
- Trở về nhanh để luồng tiếp tục hoạt động.

### 7.2. Chuyển việc nặng ra khỏi handler

Mẫu thiết kế thường dùng:

~~~text
Signal handler:
    set shutdownRequested
    notify event loop
    return

Event loop:
    observe shutdownRequested
    stop accepting new work
    drain active requests
    close resources
~~~

Phần cleanup, logging và phối hợp nhiều thành phần được thực hiện ở event loop hoặc luồng điều phối bình thường, nơi các API ứng dụng có thể được gọi theo hợp đồng thông thường.

### 7.3. Không dùng handler để thực hiện shutdown phức tạp

Đóng nhiều socket, flush log, giải phóng cấu trúc dữ liệu, chờ worker và gọi callback trong handler có thể tạo deadlock hoặc trạng thái không nhất quán. Handler nên yêu cầu shutdown; quy trình shutdown thực tế cần chạy ở ngữ cảnh an toàn.

## 8. Signal có thể bị gộp hoặc xếp hàng

Không phải mọi signal đều được lưu thành một bản ghi cho từng lần phát sinh.

### 8.1. Signal thông thường và coalescing

Trong mô hình POSIX, signal tiêu chuẩn thường không được xếp hàng thành nhiều bản ghi riêng biệt cùng loại khi signal đó đã pending. Nhiều lần phát sinh có thể được gộp thành một trạng thái pending. Vì vậy, một signal tiêu chuẩn không phải bộ đếm sự kiện đáng tin cậy.

Ví dụ, nếu một signal dùng để báo “có dữ liệu mới” được phát nhiều lần trước khi handler chạy, handler có thể chỉ nhận biết rằng có ít nhất một lần báo đang chờ. Ứng dụng phải kiểm tra hàng đợi hoặc trạng thái dữ liệu thực tế để biết còn bao nhiêu việc.

### 8.2. Real-time signal trong POSIX

POSIX có nhóm real-time signal với quy tắc xếp hàng khác signal tiêu chuẩn và có thể mang dữ liệu đi kèm. Tuy nhiên, số lượng hàng đợi bị giới hạn và việc dùng chúng vẫn phụ thuộc cấu hình, quyền và nền tảng. Không nên xem chúng như một message queue không giới hạn.

### 8.3. Nếu cần đếm mọi sự kiện

Nếu yêu cầu nghiệp vụ là không bỏ sót từng sự kiện, hãy dùng một cơ chế queue, counter hoặc IPC có hợp đồng phù hợp. Signal có thể dùng để đánh thức tiến trình rằng queue đang có dữ liệu, còn payload và số lượng sự kiện nằm trong queue.

## 9. Event object và waitable object

Ngoài signal, hệ điều hành thường cung cấp các đối tượng có thể chờ. Một luồng có thể chờ cho tới khi một hoặc nhiều đối tượng chuyển sang trạng thái signaled hoặc hoàn tất.

Ví dụ khái niệm:

- Event object được đặt sang trạng thái signaled.
- Semaphore có số lượng tài nguyên khả dụng lớn hơn 0.
- Timer tới hạn.
- Tiến trình hoặc luồng kết thúc.
- I/O completion queue có kết quả.

### 9.1. Manual-reset và auto-reset event

Một số nền tảng cung cấp event object với hai kiểu reset:

- **Manual-reset:** khi được đặt signaled, trạng thái tiếp tục giữ cho tới khi một thành phần reset tường minh. Nhiều waiter có thể được đánh thức theo quy tắc nền tảng.
- **Auto-reset:** khi một waiter được giải phóng, event tự reset về trạng thái không signaled theo quy tắc của API.

Hai kiểu này không tương đương nhau. Manual-reset phù hợp với trạng thái “điều kiện đã xảy ra, mọi waiter cần biết”; auto-reset thường dùng để đánh thức một waiter cho một đơn vị tín hiệu. Nhưng event object không nhất thiết đếm được mọi lần set liên tiếp.

### 9.2. Event object khác event queue

Event object thường biểu diễn một trạng thái signaled/not-signaled. Nếu set nhiều lần trước khi reset, các lần set có thể được gộp. Event queue lưu các bản ghi riêng biệt, có thể chứa loại sự kiện, payload, sequence hoặc timestamp.

Nếu cần biết chính xác mỗi sự kiện xảy ra bao nhiêu lần và với dữ liệu gì, queue thường phù hợp hơn một cờ event đơn lẻ.

### 9.3. Wait nhiều đối tượng

Một số API cho phép một luồng chờ một trong nhiều đối tượng hoặc chờ tất cả đối tượng. Điều này giúp phối hợp timer, process handle, event và I/O completion. Cần hiểu giới hạn số lượng đối tượng, thứ tự lựa chọn khi nhiều đối tượng cùng signaled và cách xử lý timeout.

## 10. Event notification dạng trạng thái và dạng xung

Một khác biệt quan trọng là thông báo có giữ trạng thái hay chỉ báo một chuyển tiếp.

- **State-based/level notification:** khi điều kiện vẫn đúng, thông báo tiếp tục có thể được quan sát cho tới khi điều kiện được xử lý hoặc reset.
- **Edge/pulse notification:** thông báo gắn với một lần chuyển trạng thái; nếu người nhận không quan sát đúng lúc, cần cơ chế bổ sung để không mất thông tin.

Ví dụ, một cờ “queue không rỗng” có thể giữ trạng thái cho tới khi queue được drain. Một pulse chỉ báo thời điểm queue vừa chuyển từ rỗng sang không rỗng có thể không đủ nếu người nhận bỏ lỡ pulse và không kiểm tra lại queue.

### 10.1. Level-triggered

Nếu điều kiện vẫn đúng, hệ thống tiếp tục báo hoặc đối tượng vẫn ở trạng thái signaled. Cách này thường dễ dùng vì người nhận có thể kiểm tra lại điều kiện.

### 10.2. Edge-triggered

Chỉ chuyển tiếp trạng thái mới tạo notification theo quy tắc API. Người nhận cần xử lý đủ dữ liệu hoặc tự duy trì trạng thái để biết còn việc chưa xử lý.

### 10.3. Pulse không thay thế trạng thái

Một thông báo ngắn không nên là nguồn chân lý duy nhất nếu điều kiện có thể tồn tại lâu hơn. Thông thường, notification đánh thức waiter; waiter sau đó kiểm tra trạng thái thật dưới cơ chế đồng bộ phù hợp.

## 11. Lost wakeup và cách chờ đúng

**Lost wakeup** xảy ra khi một luồng bỏ lỡ tín hiệu đánh thức trong khoảng giữa lúc kiểm tra điều kiện và lúc bắt đầu chờ. Kết quả là điều kiện đã đúng nhưng luồng vẫn ngủ.

Mẫu không an toàn về mặt khái niệm:

~~~text
if queueIsEmpty():
    waitForNotification()
~~~

Nếu producer thêm dữ liệu và phát notification ngay sau khi consumer kiểm tra queue rỗng nhưng trước khi consumer thực sự chờ, notification có thể không còn được ghi nhận theo cơ chế đã dùng.

### 11.1. Chờ bằng predicate và primitive đồng bộ

Với condition variable, mẫu thông dụng là giữ mutex, kiểm tra predicate trong vòng lặp và dùng thao tác wait có ngữ nghĩa nhả khóa nguyên tử với việc bắt đầu chờ theo hợp đồng API:

~~~text
lock(mutex)
while queueIsEmpty():
    condition.wait(mutex)
item = queue.pop()
unlock(mutex)
~~~

Producer cập nhật queue dưới cùng giao thức đồng bộ rồi notify waiter. Consumer luôn kiểm tra lại predicate sau khi thức dậy vì có thể có spurious wakeup hoặc một luồng khác đã lấy mất phần tử.

### 11.2. Notification là lời nhắc kiểm tra, predicate mới là điều kiện thật

Không nên giả định một lần wakeup luôn tương ứng một item. Queue hoặc trạng thái được bảo vệ mới là nguồn sự thật. Notification chỉ giúp waiter không phải liên tục kiểm tra.

### 11.3. Event flag và atomic

Nếu dùng atomic flag hoặc event object, cần có giao thức xác định thứ tự cập nhật cờ, đưa dữ liệu vào queue, đánh thức và reset. Đặt cờ sai thời điểm hoặc reset trước khi drain có thể làm mất wakeup hoặc để dữ liệu chờ mà không có waiter nào được đánh thức.

## 12. Các nguồn notification thường gặp

Hệ điều hành và runtime có thể chuyển nhiều loại điều kiện thành thông báo:

| Nguồn | Điều kiện được báo | Việc ứng dụng thường làm |
| --- | --- | --- |
| **Signal điều khiển** | Yêu cầu dừng, tiếp tục hoặc trạng thái đặc biệt | Chuyển sang xử lý shutdown hoặc hành động phù hợp |
| **Child process** | Tiến trình con kết thúc hoặc thay đổi trạng thái | Thu thập exit status, giải phóng trạng thái theo dõi |
| **Timer** | Timer tới hạn hoặc chu kỳ cần chạy | Kiểm tra deadline, chạy công việc đến hạn |
| **Socket readiness** | Có thể thử đọc/ghi hoặc accept | Thực hiện I/O non-blocking |
| **I/O completion** | Thao tác đã gửi có kết quả | Xử lý byte count, trạng thái hoặc lỗi |
| **Device event** | Thiết bị báo trạng thái hoặc dữ liệu | Đọc trạng thái, xử lý buffer hoặc phục hồi |
| **Process/thread handle** | Tiến trình hoặc luồng đã kết thúc | Thu thập kết quả và dọn tài nguyên |
| **Application event** | Một thành phần công bố thay đổi | Dispatch tới subscriber hoặc waiter |

Không phải mọi loại notification đều là signal. Socket readiness và I/O completion thường có API riêng; process handle có thể trở thành waitable object; timer có thể phát event hoặc làm wait kết thúc.

## 13. Signal và event trong vòng đời tiến trình

Tiến trình cần nhận biết các yêu cầu điều khiển và trạng thái hệ thống để kết thúc hoặc tiếp tục đúng cách.

### 13.1. Yêu cầu dừng

Một yêu cầu dừng có thể được chuyển tới tiến trình qua signal, console control event, service control request hoặc cơ chế nền tảng tương đương. Ứng dụng thường nên coi đây là yêu cầu bắt đầu shutdown:

1. Ngừng nhận công việc mới.
2. Đánh dấu trạng thái đang dừng.
3. Cho công việc đang chạy hoàn tất trong giới hạn thời gian.
4. Đóng kết nối và tài nguyên.
5. Ghi nhận trạng thái kết thúc.

### 13.2. Graceful shutdown và force termination

Graceful shutdown cho ứng dụng cơ hội cleanup. Force termination có thể dừng tiến trình mà không chạy đầy đủ cleanup của ứng dụng. Hệ điều hành vẫn thu hồi nhiều tài nguyên tiến trình khi kết thúc, nhưng dữ liệu ứng dụng chưa flush, giao dịch chưa commit hoặc giao thức chưa gửi thông báo đóng có thể bị bỏ dở.

### 13.3. Tiến trình con

Khi child process kết thúc, parent có thể nhận notification hoặc chờ trên process handle. Sau đó parent cần thu thập exit status theo API. Notification không nhất thiết tự thu hồi toàn bộ trạng thái tiến trình con; nếu parent không thu thập theo quy tắc hệ điều hành, có thể giữ lại tài nguyên hoặc thông tin kết thúc.

### 13.4. Một signal không nhất thiết tương ứng một lần dừng

Ứng dụng có thể nhận nhiều yêu cầu dừng hoặc yêu cầu lặp. Handler và event loop nên chuyển trạng thái theo cách idempotent: lần đầu bắt đầu shutdown, các lần sau không khởi động cleanup chồng lấp.

## 14. Tích hợp signal với event loop

Một event loop thường muốn nhận I/O, timer, completion và yêu cầu điều khiển tại cùng một điểm dispatch. Signal có thể được chuyển thành một nguồn sự kiện mà loop theo dõi, tùy nền tảng.

Các mẫu thường gặp:

- Một luồng chuyên trách chặn và chờ signal rồi gửi message tới event loop.
- Dùng self-pipe: handler ghi thông báo nhỏ vào pipe, poller theo dõi đầu đọc.
- Dùng một API hệ thống biến signal thành handle hoặc nguồn có thể chờ.
- Chuyển yêu cầu điều khiển thành event nội bộ thông qua một queue thread-safe.

### 14.1. Self-pipe pattern

Ý tưởng khái quát:

~~~text
Signal handler:
    write small notification to pipe
    return

Event loop:
    poll pipe read end
    receive notification
    process shutdown request
~~~

Trong môi trường POSIX, thao tác trong handler phải thuộc tập async-signal-safe; pipe phải được thiết lập phù hợp và cần xử lý trường hợp pipe đầy. Việc ghi có thể không thành công nếu buffer đã đầy; vì vậy pipe thường là kênh đánh thức, còn cờ trạng thái an toàn là nguồn xác định yêu cầu có tồn tại.

### 14.2. Signal-waiting thread

Một luồng có thể chặn các signal liên quan ở những luồng khác rồi chờ signal một cách đồng bộ. Khi nhận, nó gửi một event bình thường vào queue của event loop. Cách này tránh thực hiện logic phức tạp trong handler bất đồng bộ.

### 14.3. Tránh xử lý cùng một yêu cầu hai lần

Nếu signal vừa được handler nhận vừa được một luồng khác đọc qua cơ chế chờ, cấu hình mask và delivery có thể khiến hai đường xử lý cùng tồn tại ngoài ý muốn. Chỉ nên chọn một mô hình nhận signal rõ ràng cho mỗi nhóm signal.

## 15. Event queue và message queue

Khi cần giữ từng sự kiện, một event queue thường phù hợp hơn một signal hoặc event flag đơn lẻ.

Một bản ghi sự kiện có thể gồm:

- Event type.
- Nguồn phát sinh.
- Định danh đối tượng.
- Payload hoặc reference tới payload.
- Sequence number.
- Timestamp hoặc deadline.
- Trạng thái xử lý.

### 15.1. Queue giữ số lượng sự kiện

Nếu producer thêm ba bản ghi vào queue, consumer có thể lấy ba bản ghi riêng biệt theo thứ tự queue quy định. Điều này khác một cờ signaled có thể chỉ cho biết “có ít nhất một việc”.

### 15.2. Queue cũng có giới hạn

Queue có thể đầy. Nếu producer tiếp tục gửi sự kiện, hệ thống cần chính sách:

- Chặn producer trong giới hạn.
- Từ chối sự kiện mới.
- Gộp sự kiện cùng loại nếu ngữ nghĩa cho phép.
- Bỏ sự kiện có thể tái tạo từ trạng thái hiện tại.
- Ghi sự kiện vào bộ lưu trữ bền vững nếu không được phép mất.

### 15.3. Backpressure

Backpressure giúp producer biết consumer không theo kịp và giảm tốc độ phát sinh. Không nên dùng một signal để thay thế hàng đợi không giới hạn hoặc giả định hệ điều hành có thể giữ mọi thông báo mãi mãi.

### 15.4. Exactly-once không tự xuất hiện

Một event queue nội bộ có thể hỗ trợ giao nhận theo một hợp đồng cụ thể, nhưng khi sự kiện đi qua tiến trình, máy hoặc hệ thống bền vững, retry và crash có thể tạo duplicate hoặc kết quả không rõ. Exactly-once ở tầng nghiệp vụ cần định danh, deduplication, transaction hoặc giao thức xác nhận; không chỉ dựa vào notification của hệ điều hành.

## 16. Thứ tự, tính lặp và độ tin cậy

Notification có thể không bảo đảm thứ tự toàn cục giữa nhiều nguồn. Ví dụ, timer và I/O completion cùng sẵn sàng; thứ tự dispatch phụ thuộc poller, scheduler và chính sách event loop.

### 16.1. Thứ tự trong cùng một nguồn

Một số API bảo đảm thứ tự nhất định trong cùng queue hoặc cùng loại sự kiện; một số không. Cần đọc hợp đồng cụ thể. Không nên suy ra thứ tự từ thứ tự phát sinh hoặc timestamp nếu không có bảo đảm.

### 16.2. Duplicate notification

Một sự kiện có thể được báo lại, hoặc ứng dụng có thể nhận một thông báo sau khi trạng thái đã thay đổi. Handler nên kiểm tra trạng thái hiện tại và xử lý idempotent khi có thể.

### 16.3. Missed notification

Một notification dạng xung có thể bị bỏ lỡ nếu không có trạng thái hoặc queue giữ lại điều kiện. Để tránh mất thông tin, dùng state-based event, queue, sequence hoặc giao thức đồng bộ phù hợp.

### 16.4. Coalescing

Một số signal hoặc event object chỉ giữ trạng thái “đang signaled”. Nhiều lần set có thể được gộp. Nếu cần đếm, dùng counter hoặc queue thay vì suy ra số lần từ số lần thức dậy.

## 17. Timer và notification

Timer biến một điều kiện thời gian thành notification. Khi tới hạn, hệ thống có thể đánh thức waiter, đặt timer object sang trạng thái signaled hoặc đưa timer event vào queue.

### 17.1. Timer một lần và timer định kỳ

- One-shot timer tạo một lần hết hạn.
- Periodic timer tạo các lần hết hạn theo chu kỳ.

Nếu chương trình xử lý chậm hơn chu kỳ, cách hệ thống biểu diễn các lần hết hạn có thể khác nhau: có thể gộp, đếm số lần bỏ lỡ hoặc đưa nhiều event vào queue tùy API.

### 17.2. Timer callback có thể chạy trễ

Thời điểm timer hết hạn và thời điểm callback được thực thi không nhất thiết trùng nhau. Event loop bận, scheduler chưa cấp CPU hoặc queue có nhiều việc có thể làm callback chạy muộn.

### 17.3. Wall clock và monotonic clock

Wall clock biểu diễn ngày giờ và có thể được điều chỉnh. Monotonic clock phù hợp để đo khoảng thời gian và deadline vì không lùi theo cách thông thường. Khi xây dựng timeout, nên dùng clock phù hợp với hợp đồng thời gian của API.

### 17.4. Hủy timer

Hủy timer cần xác định callback đã được queue hay chưa. Một timer đã hết hạn có thể đã tạo notification trước khi lệnh hủy được xử lý. Callback đến muộn cần kiểm tra generation hoặc trạng thái để không tác động lên request đã kết thúc.

## 18. Notification về I/O và thiết bị

I/O readiness và completion là các nguồn event notification quan trọng:

- Readiness báo socket hoặc handle có thể thử thao tác.
- Completion báo một thao tác I/O đã submit có kết quả.
- Device notification báo thiết bị có dữ liệu, thay đổi trạng thái hoặc gặp lỗi.

### 18.1. Readiness không phải completion

Readiness chỉ cho biết điều kiện hiện tại cho phép thử I/O; ứng dụng phải thực hiện thao tác và kiểm tra byte count, EOF hoặc lỗi. Completion gắn với thao tác đã gửi và mang kết quả theo hợp đồng API.

### 18.2. Device event có thể yêu cầu acknowledge

Một số thiết bị hoặc driver yêu cầu đọc trạng thái, xóa cờ hoặc acknowledge interrupt/event trước khi phát sinh tiếp. Nếu ứng dụng không xử lý theo quy tắc, thiết bị có thể liên tục báo hoặc ngừng báo sự kiện mới.

### 18.3. Không coi notification là bằng chứng dữ liệu còn nguyên

Sau khi nhận notification, trạng thái nguồn có thể thay đổi. Buffer hoặc dữ liệu có thể đã bị thành phần khác tiêu thụ. Cần dùng API đồng bộ và ownership phù hợp khi đọc trạng thái thực.

## 19. Quyền gửi signal và ranh giới bảo mật

Signal hoặc event điều khiển có thể làm tiến trình dừng, tiếp tục hoặc thực hiện hành động đặc quyền. Vì vậy, hệ điều hành thường kiểm tra quyền của bên gửi và phạm vi đối tượng nhận.

Các nguyên tắc:

- Không coi signal từ tiến trình khác là dữ liệu đáng tin cậy.
- Kiểm tra quyền truy cập khi gửi yêu cầu điều khiển.
- Không để signal handler thực hiện hành động đặc quyền ngoài ý muốn.
- Phân biệt signal điều khiển với payload từ IPC.
- Ghi nhận nguồn và ngữ cảnh của sự kiện khi cần kiểm toán.
- Không để event queue có thể bị làm đầy vô hạn từ nguồn không tin cậy.

### 19.1. Signal không phải ranh giới xác thực

Nhận một signal không chứng minh một người dùng hay dịch vụ đã được xác thực ở tầng ứng dụng. Signal chỉ là thông báo của hệ điều hành theo quyền và cơ chế nền tảng. Nếu cần xác thực yêu cầu, dùng giao thức xác thực riêng.

### 19.2. Denial of service qua event flood

Một nguồn có thể phát nhiều notification làm tiến trình dành phần lớn CPU để xử lý sự kiện. Cần giới hạn tần suất, gộp sự kiện có thể gộp, giới hạn queue và giữ ngân sách cho các công việc quan trọng khác.

## 20. Quan sát và chẩn đoán

Khi tiến trình bỏ lỡ, xử lý trễ hoặc xử lý lặp một notification, cần quan sát cả nguồn phát sinh lẫn nơi tiêu thụ.

| Chỉ số/thông tin | Câu hỏi cần trả lời |
| --- | --- |
| **Signal count** | Có bao nhiêu signal được nhận hoặc xử lý? |
| **Pending duration** | Signal/event chờ bao lâu trước khi được xử lý? |
| **Signal mask** | Luồng nào đang chặn loại signal nào? |
| **Handler duration** | Handler có chạy quá lâu không? |
| **Event queue depth** | Consumer có theo kịp producer không? |
| **Queue overflow/drop count** | Có notification nào bị từ chối hoặc mất không? |
| **Wakeup count** | Luồng/event loop được đánh thức bao nhiêu lần? |
| **Spurious/duplicate handling** | Có lần thức dậy không kèm công việc hoặc sự kiện lặp không? |
| **Timer lateness** | Callback chạy muộn bao nhiêu so với deadline? |
| **Dispatch latency** | Từ lúc kernel ghi nhận tới lúc ứng dụng xử lý mất bao lâu? |
| **Source and correlation ID** | Sự kiện đến từ tiến trình, handle hay request nào? |
| **Shutdown state** | Notification tới khi tiến trình đang chạy, draining hay đã đóng? |

### 20.1. Ghi sự kiện có cấu trúc

Một bản ghi hữu ích có thể gồm event type, source ID, process/thread ID, sequence number, trạng thái trước/sau và thời điểm nhận. Timestamp giúp đo trễ nhưng không tự chứng minh quan hệ nhân quả.

### 20.2. Phân biệt không phát sinh với chưa được giao

Nếu ứng dụng không thấy signal, cần kiểm tra:

- Điều kiện nguồn có thật sự xảy ra không?
- Kernel có tạo trạng thái pending hoặc event không?
- Signal có bị mask không?
- Có waiter hoặc poller nào đang theo dõi đúng đối tượng không?
- Queue có đầy hoặc bị overflow không?
- Event loop có bị block hoặc starve không?
- Handler có chạy nhưng không công bố trạng thái đúng không?

### 20.3. Thread dump và trạng thái chờ

Thread dump hoặc công cụ hệ điều hành có thể cho biết luồng đang chờ event, mutex, process handle hay I/O. Kết hợp với queue depth và event trace giúp phân biệt tiến trình không nhận được notification với tiến trình nhận nhưng không xử lý kịp.

## 21. Ví dụ tổng hợp: xử lý yêu cầu dừng

Một dịch vụ nhận yêu cầu dừng từ hệ điều hành. Mục tiêu là cleanup ở ngữ cảnh an toàn:

~~~text
Signal handler or control callback:
    set shutdownRequested
    wake event loop
    return

Event loop:
    if shutdownRequested and state == RUNNING:
        state = DRAINING
        stopAcceptingNewRequests()
        cancelOptionalTimers()
        waitForActiveRequests(deadline)
        closeConnections()
        stopWorkerPool()
        state = STOPPED
~~~

### 21.1. Tại sao cần cờ trạng thái?

Signal hoặc control request có thể tới nhiều lần. Cờ và state machine giúp event loop chỉ bắt đầu shutdown một lần. Những notification lặp tiếp theo không tạo nhiều luồng cleanup cạnh tranh.

### 21.2. Tại sao handler không đóng mọi socket?

Handler có thể chạy ở thời điểm bất kỳ và một số API cleanup không an toàn trong ngữ cảnh đó. Event loop có thể phối hợp owner của từng socket, hủy I/O đang chờ và chờ completion trước khi giải phóng buffer.

### 21.3. Nếu deadline hết?

Ứng dụng cần chính sách force stop: hủy request còn lại, đóng kết nối và ghi nhận công việc bị gián đoạn. Không nên chờ vô hạn nếu dịch vụ có yêu cầu thời gian dừng.

## 22. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Signal, event và notification là cùng một thứ.”**  
Signal là một cơ chế thông báo cụ thể; event mô tả sự kiện/trạng thái; notification là cách chuyển thông tin tới thành phần nhận.

**Nhầm lẫn 2 — “Mỗi lần phát signal đều được lưu thành một bản ghi riêng.”**  
Signal tiêu chuẩn trong mô hình POSIX có thể bị gộp khi đang pending. Cần queue hoặc counter nếu phải đếm từng lần.

**Nhầm lẫn 3 — “Signal handler giống callback bình thường.”**  
Handler có thể chạy bất đồng bộ và bị giới hạn nghiêm ngặt về API được phép gọi.

**Nhầm lẫn 4 — “Signal hướng tiến trình luôn chạy trên main thread.”**  
Trong mô hình POSIX, kernel chọn luồng phù hợp theo signal mask và quy tắc delivery.

**Nhầm lẫn 5 — “Một lần wakeup nghĩa là có đúng một item.”**  
Notification có thể gộp nhiều lần hoặc chỉ báo trạng thái. Consumer phải kiểm tra queue/predicate thật.

**Nhầm lẫn 6 — “Event object và event queue tương đương.”**  
Event object thường giữ trạng thái signaled; queue giữ các bản ghi riêng biệt.

**Nhầm lẫn 7 — “Notification đã gửi thì không thể mất.”**  
Pulse, queue đầy, coalescing hoặc shutdown có thể làm thông tin không được tiêu thụ như mong đợi.

**Nhầm lẫn 8 — “Có thể dùng sleep để chờ một event.”**  
Sleep chỉ chờ thời gian, không bảo đảm điều kiện đã xảy ra. Dùng wait/event/condition phù hợp.

**Nhầm lẫn 9 — “Timer hết hạn nghĩa là callback chạy đúng ngay lúc đó.”**  
Scheduler và event loop có thể làm callback trễ.

**Nhầm lẫn 10 — “Nhận signal là đã cleanup xong.”**  
Signal thường chỉ khởi động quá trình xử lý; shutdown cần phối hợp worker, I/O và tài nguyên.

**Nhầm lẫn 11 — “Notification I/O luôn chứa dữ liệu hoàn chỉnh.”**  
Readiness và completion có ngữ nghĩa khác nhau; thao tác có thể partial hoặc báo lỗi.

**Nhầm lẫn 12 — “Một notification có thể thay thế hàng đợi bền vững.”**  
Nếu không được phép mất từng sự kiện, cần queue, persistence và giao thức xác nhận phù hợp.

## 23. Tự kiểm tra kiến thức

### Tình huống A: signal bị gộp

Một signal tiêu chuẩn được phát nhiều lần khi vẫn đang pending. Ứng dụng có chắc nhận được đúng số lần phát không?

**Gợi ý:** không. Trong mô hình POSIX, signal tiêu chuẩn có thể bị gộp. Dùng queue hoặc counter nếu cần đếm.

### Tình huống B: handler ghi log

Một signal handler gọi logger và đôi khi deadlock. Nguyên nhân có thể là gì?

**Gợi ý:** logger có thể dùng mutex hoặc allocator không async-signal-safe. Handler nên làm việc tối thiểu rồi đánh thức event loop để log ở ngữ cảnh bình thường.

### Tình huống C: lost wakeup

Consumer kiểm tra queue rỗng, producer thêm item và notify, rồi consumer bắt đầu wait nhưng không được đánh thức. Cần thiết kế lại thế nào?

**Gợi ý:** đồng bộ predicate và thao tác wait bằng mutex/condition variable hoặc primitive có giao thức wakeup nguyên tử; luôn kiểm tra lại predicate trong vòng lặp.

### Tình huống D: event object

Một event object được set ba lần trước khi consumer reset. Có chắc consumer nhận ba lần không?

**Gợi ý:** không. Event object dạng trạng thái có thể chỉ giữ signaled, không đếm số lần set. Dùng semaphore hoặc queue nếu cần đếm.

### Tình huống E: child process

Parent nhận notification rằng child đã kết thúc. Có cần gọi API lấy exit status không?

**Gợi ý:** có. Notification báo trạng thái thay đổi; parent vẫn cần thu thập trạng thái theo hợp đồng hệ điều hành.

### Tình huống F: shutdown lặp

Dịch vụ nhận hai yêu cầu dừng gần nhau. Làm sao tránh chạy cleanup hai lần?

**Gợi ý:** dùng state machine và chuyển trạng thái RUNNING sang DRAINING một cách nguyên tử hoặc dưới khóa; chỉ lần chuyển hợp lệ đầu tiên bắt đầu shutdown.

### Tình huống G: event queue đầy

Producer phát sự kiện nhanh hơn consumer xử lý. Có nên tiếp tục tăng queue vô hạn?

**Gợi ý:** không. Đặt giới hạn, backpressure, gộp sự kiện có thể gộp hoặc dùng persistence nếu không được phép mất.

## 24. Ghi nhớ cốt lõi

**Hệ điều hành chuyển điều kiện thành notification để tiến trình có thể phản ứng mà không phải liên tục thăm dò mọi nguồn.** Signal là một cơ chế trong số đó; event object, waitable object, event queue và I/O notification có hợp đồng riêng.

- Condition là trạng thái; event là việc xảy ra/chuyển trạng thái; notification là cách báo cho thành phần khác.
- Signal có thể pending, bị mask, được giao tới tiến trình hoặc luồng theo quy tắc nền tảng.
- Signal handler có giới hạn; nên chuyển công việc phức tạp sang event loop hoặc luồng xử lý bình thường.
- Signal tiêu chuẩn hoặc event flag có thể gộp nhiều lần; dùng queue/counter khi cần giữ từng sự kiện.
- Event object dạng trạng thái khác event queue dạng bản ghi; cần hiểu reset, consume và ordering.
- Wait phải gắn với predicate và giao thức đồng bộ để tránh lost wakeup.
- Timer, child process, I/O và thiết bị có thể phát notification với ngữ nghĩa khác nhau.
- Shutdown cần state machine, cleanup có kiểm soát và xử lý notification lặp hoặc đến muộn.
- Queue giới hạn, backpressure và quan sát dispatch latency giúp tránh event flood và xử lý trễ.

Hiểu rõ điều kiện, trạng thái pending, cách delivery và quy tắc tiêu thụ giúp tiến trình phản ứng đúng với hệ điều hành, tránh bỏ lỡ sự kiện và quản lý vòng đời an toàn. Đây là kiến thức nền tảng của **runtime chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
