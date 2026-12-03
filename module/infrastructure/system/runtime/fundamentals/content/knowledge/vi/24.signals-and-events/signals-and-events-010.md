# Phối hợp thông báo từ bên ngoài với trạng thái đang chạy hoặc đang dừng

Một chương trình không chỉ thực hiện công việc do chính nó tạo ra. Trong lúc chạy, nó có thể nhận tín hiệu từ hệ điều hành, yêu cầu dừng từ service manager hoặc container supervisor, thao tác của người dùng, thông báo từ tiến trình khác, sự kiện thiết bị hay lệnh điều khiển qua mạng. Runtime phải tiếp nhận các thông báo này và quyết định cách phản ứng dựa trên trạng thái vòng đời hiện tại.

Một yêu cầu dừng đến khi chương trình đang chạy có thể bắt đầu quá trình graceful shutdown. Nhưng nếu yêu cầu thứ hai đến khi chương trình đã dừng nhận công việc và đang drain các request còn lại, phản ứng có thể cần khác: tiếp tục chờ, rút ngắn deadline hoặc chuyển sang dừng cưỡng bức. Tương tự, một sự kiện reload cấu hình đến trong lúc shutdown có thể cần bỏ qua, còn một sự kiện lỗi nghiêm trọng có thể yêu cầu kết thúc sớm.

Vì vậy, cần phân biệt **tín hiệu**, **sự kiện**, **yêu cầu hủy** và **trạng thái vòng đời**. Thông báo chỉ cho biết một điều kiện hoặc yêu cầu đã xuất hiện; thành phần điều phối phải kiểm tra trạng thái, áp dụng chính sách và thực hiện chuyển trạng thái hợp lệ. Trong module **RUNTIME_FUNDAMENTALS**, nội dung này giải thích runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.

## 1. Tín hiệu và sự kiện từ bên ngoài

### 1.1. Tín hiệu là thông báo bất đồng bộ

**Signal** là một dạng thông báo được gửi đến tiến trình hoặc thành phần thực thi để báo rằng một sự kiện cần được chú ý. Tín hiệu có thể đến vào thời điểm chương trình không chủ động gọi thao tác nhận tương ứng. Vì vậy, nó có thể xen vào luồng thực thi đang diễn ra.

Ví dụ:

- Người dùng nhấn tổ hợp phím yêu cầu dừng chương trình.
- Hệ điều hành báo tiến trình cần kết thúc.
- Service manager gửi yêu cầu stop hoặc reload.
- Runtime báo một điều kiện bất thường.
- Một thành phần khác yêu cầu tiến trình hủy một hoạt động.

Tín hiệu thường mang thông tin điều khiển ngắn gọn. Không nên xem nó như một message nghiệp vụ có payload lớn hoặc như một hàng đợi lưu trữ mọi sự kiện.

### 1.2. Event có phạm vi rộng hơn signal

**Event** là một thông báo biểu diễn điều gì đó đã xảy ra hoặc một điều kiện đã thay đổi. Event có thể đến từ bên ngoài hoặc được tạo bên trong chương trình:

- Socket trở nên sẵn sàng để đọc.
- Timer đến hạn.
- Thiết bị được kết nối hoặc ngắt kết nối.
- Có message mới trong queue.
- Một task hoàn tất hoặc thất bại.
- Người dùng yêu cầu đóng cửa sổ.
- Service manager thay đổi trạng thái mong muốn của dịch vụ.

Một event có thể được lưu trong queue, có ID, payload, timestamp hoặc sequence number. Signal ở cấp hệ điều hành thường có ngữ nghĩa đơn giản hơn và có thể không giữ được mọi lần phát sinh.

### 1.3. Cancellation request là một yêu cầu có chủ đích

**Cancellation** yêu cầu một thao tác, task hoặc nhóm công việc dừng lại. Đây thường là cơ chế hợp tác: thành phần đang làm việc kiểm tra cancellation state tại các điểm an toàn, giải phóng tài nguyên và kết thúc theo quy tắc.

Một signal dừng tiến trình có thể khiến runtime phát cancellation request đến các task con. Nhưng hai khái niệm không đồng nhất:

- Signal là thông báo đến tiến trình hoặc runtime.
- Cancellation token/event biểu diễn yêu cầu dừng một phạm vi công việc.
- Shutdown state biểu diễn tiến trình đang ở giai đoạn vòng đời nào.

### 1.4. So sánh khái niệm

| Khái niệm | Vai trò | Đặc điểm thường gặp |
|---|---|---|
| Signal | Thông báo điều khiển đến tiến trình/thành phần | Bất đồng bộ, payload hạn chế, quy tắc phụ thuộc nền tảng |
| Event | Biểu diễn một sự kiện hoặc thay đổi trạng thái | Có thể được queue, có payload, có ID và thứ tự |
| Cancellation request | Yêu cầu một công việc dừng | Thường cần hợp tác và cleanup |
| Lifecycle state | Trạng thái hiện tại của chương trình | Dùng để quyết định thông báo nào còn được chấp nhận |

## 2. Nguồn thông báo bên ngoài

### 2.1. Hệ điều hành và môi trường tiến trình

Hệ điều hành có thể thông báo các điều kiện như:

- Yêu cầu kết thúc tiến trình.
- Người dùng ngắt chương trình từ terminal hoặc console.
- Tiến trình con kết thúc.
- Tài nguyên hoặc thiết bị thay đổi trạng thái.
- Một số điều kiện bất thường cần xử lý theo hợp đồng của nền tảng.

Trên một số hệ điều hành kiểu Unix, các signal như SIGINT, SIGTERM hoặc SIGHUP thường được dùng cho ngắt, kết thúc hoặc một quy ước điều khiển khác. Ý nghĩa cụ thể của signal phụ thuộc nền tảng và cấu hình tiến trình; không nên giả định mọi môi trường đều có cùng tập signal hoặc cùng hành vi mặc định.

### 2.2. Service manager và container supervisor

Một dịch vụ có thể nhận yêu cầu từ bộ quản lý dịch vụ hoặc nền tảng điều phối:

- Start.
- Stop.
- Restart.
- Reload configuration.
- Health/liveness probe.
- Readiness thay đổi.
- Shutdown do deploy hoặc scale-in.

Các yêu cầu này thường đi kèm một thời hạn để dịch vụ hoàn tất graceful shutdown. Nếu quá hạn, supervisor có thể gửi yêu cầu kết thúc mạnh hơn hoặc chấm dứt tiến trình.

### 2.3. Người dùng và giao diện

Ứng dụng desktop hoặc công cụ tương tác có thể nhận:

- Người dùng đóng cửa sổ.
- Người dùng nhấn Cancel.
- Người dùng chọn Exit.
- Hệ thống thông báo phiên đăng xuất hoặc tắt máy.

Đóng cửa sổ có thể chỉ là yêu cầu đóng giao diện; ứng dụng cần xác định có công việc chưa lưu, upload đang chạy hoặc tác vụ nền cần hỏi xác nhận hay không.

### 2.4. Tiến trình khác, thiết bị và mạng

Thông báo có thể đến từ IPC, message broker, socket điều khiển, thiết bị phần cứng hoặc dịch vụ khác. Ví dụ:

- Một tiến trình quản trị yêu cầu worker dừng một job.
- Thiết bị báo mất nguồn hoặc kết nối.
- Dịch vụ điều phối yêu cầu instance ngừng nhận traffic.
- Hệ thống điều khiển gửi lệnh pause, resume hoặc reload.

Với các nguồn này, thông báo thường có thể chứa payload nghiệp vụ và cần xác thực nguồn gửi, quyền thực hiện, định dạng, sequence và khả năng chống lặp.

### 2.5. Không phải mọi thông báo đều đáng tin như nhau

Runtime cần xác định:

- Ai gửi thông báo?
- Thông báo có được xác thực và cấp quyền không?
- Có thể bị gửi trùng hoặc gửi sai thứ tự không?
- Có thể bị mất khi tiến trình bận hoặc ngừng không?
- Có cần phản hồi xác nhận không?
- Thông báo có hiệu lực một lần hay duy trì đến khi được xử lý?

Một signal hệ điều hành và một command qua mạng có mô hình tin cậy, payload và bảo mật khác nhau. Không nên đưa tất cả vào cùng một handler mà bỏ qua nguồn gốc và hợp đồng.

## 3. Delivery semantics: thông báo được giao như thế nào?

### 3.1. Một lần phát không bảo đảm một lần xử lý

Một event có thể được phát nhưng chương trình không xử lý được vì tiến trình kết thúc, queue đầy, handler chưa đăng ký hoặc lỗi xảy ra. Ngược lại, một event có thể được giao lại nếu bên gửi không nhận ACK.

Do đó cần phân biệt:

- **Produced:** nguồn đã phát thông báo.
- **Delivered:** thông báo đã đến thành phần nhận.
- **Accepted:** thành phần nhận đã chấp nhận đưa vào xử lý.
- **Processed:** logic xử lý đã chạy.
- **Committed:** tác dụng phụ đã được lưu hoặc xác nhận theo hợp đồng.

Các mốc này không đồng nghĩa.

### 3.2. Signal có thể bị gộp hoặc không được xếp hàng đầy đủ

Một số loại signal tiêu chuẩn có thể được coalesce: nhiều lần phát cùng loại trong khi signal đang pending có thể chỉ được quan sát như một tín hiệu chờ. Một số cơ chế khác hỗ trợ queue hoặc payload tốt hơn. Hành vi phụ thuộc hệ điều hành và loại signal.

Vì vậy, signal phù hợp để thông báo một điều kiện hoặc yêu cầu như “có yêu cầu reload” hay “hãy bắt đầu dừng”, nhưng không phù hợp để đếm chính xác mọi sự kiện nghiệp vụ nếu mỗi lần đều phải được xử lý.

Nếu không được phép mất sự kiện, dùng message queue, durable log, sequence number hoặc cơ chế lưu trạng thái có xác nhận.

### 3.3. Edge-triggered và level-triggered

Một số cơ chế thông báo sự kiện hoạt động theo hai cách khái niệm:

- **Edge-triggered:** báo khi trạng thái thay đổi, ví dụ từ chưa sẵn sàng sang sẵn sàng.
- **Level-triggered:** báo trong khi điều kiện vẫn đang đúng, ví dụ nguồn vẫn còn dữ liệu để đọc.

Với edge-triggered, nếu bên nhận không xử lý hết công việc hoặc bỏ lỡ chuyển trạng thái theo hợp đồng, nó có thể không nhận một thông báo mới cho đến khi trạng thái thay đổi lần nữa. Với level-triggered, điều kiện còn đúng có thể tiếp tục được báo.

Không phải mọi signal/event API đều dùng chính xác hai thuật ngữ này, nhưng sự khác biệt giúp hiểu vì sao một thông báo là “có thay đổi” hay “điều kiện hiện vẫn đang đúng”.

### 3.4. Event queue có thể đầy

Queue hữu hạn có thể từ chối, trì hoãn hoặc làm mất event khi vượt dung lượng tùy API. Runtime cần quy tắc backpressure:

- Giới hạn số event pending.
- Gom các event có thể coalesce, ví dụ nhiều yêu cầu reload thành một lần reload.
- Từ chối command mới khi đang shutdown.
- Dùng durable queue nếu phải giữ sự kiện qua restart.
- Ghi nhận overflow và cung cấp cơ chế khôi phục trạng thái.

## 4. Vòng đời tiến trình và state machine

### 4.1. Trạng thái cần được biểu diễn tường minh

Nếu chỉ dùng một biến boolean như running, chương trình khó phân biệt đang ngừng nhận việc, đang drain, đang cleanup hay đã kết thúc. Một state machine rõ ràng giúp xác định thông báo nào hợp lệ ở từng giai đoạn.

Một mô hình khái niệm:

~~~text
             khởi tạo thành công
        STARTING ───────────────► RUNNING
                                      │
                           stop request / signal
                                      ▼
                                  QUIESCING
                                      │
                           ngừng nhận công việc mới
                                      ▼
                                   DRAINING
                                      │
                         hoàn tất hoặc hết deadline
                                      ▼
                                   STOPPING
                                      │
                           đóng tài nguyên, cleanup
                                      ▼
                                 TERMINATED
~~~

Có thể bổ sung FAILED, RESTARTING hoặc FORCING tùy hệ thống. Trạng thái phải phản ánh điều gì đang được phép xảy ra, không chỉ là nhãn để log.

### 4.2. STARTING

Trong STARTING, chương trình đang:

- Khởi tạo cấu hình.
- Mở tài nguyên.
- Đăng ký handler hoặc event source.
- Tạo worker và queue.
- Kiểm tra dependency.

Chương trình chưa nên báo READY trước khi các thành phần bắt buộc có thể phục vụ yêu cầu. Nếu stop request đến trong giai đoạn này, startup cần có khả năng dừng an toàn và cleanup phần đã khởi tạo.

### 4.3. RUNNING

RUNNING là trạng thái nhận và xử lý công việc bình thường. Runtime có thể:

- Nhận request mới.
- Lên lịch task.
- Xử lý event.
- Thực hiện background work.
- Phản hồi health/readiness theo trạng thái thực tế.

Một signal hoặc stop command hợp lệ thường yêu cầu chuyển khỏi RUNNING.

### 4.4. QUIESCING

QUIESCING là giai đoạn ngừng nhận công việc mới hoặc thông báo với bên điều phối rằng instance không còn nhận traffic. Công việc đang chạy vẫn có thể tiếp tục.

Ví dụ:

- Đánh dấu readiness là false.
- Ngừng accept kết nối mới.
- Ngừng lấy message mới từ queue.
- Ngừng tạo batch hoặc task định kỳ mới.
- Từ chối command mới theo hợp đồng.

Quiescing tách thời điểm ngừng nhận việc khỏi thời điểm mọi việc đã hoàn tất.

### 4.5. DRAINING

DRAINING là giai đoạn chờ công việc đã nhận hoàn tất hoặc được hủy theo chính sách:

- Request đang xử lý.
- Transaction đang mở.
- Message đã nhận nhưng chưa commit.
- Task con và background job.
- Dữ liệu đang ghi hoặc stream đang flush.

Runtime cần theo dõi số lượng công việc còn lại hoặc trạng thái của từng nhóm. Chờ vô hạn có thể khiến shutdown không bao giờ hoàn tất.

### 4.6. STOPPING và TERMINATED

STOPPING thực hiện cleanup cuối:

- Đóng listener và kết nối.
- Dừng timer và scheduler.
- Đóng worker pool.
- Flush dữ liệu cần giữ.
- Đóng file và handle.
- Giải phóng tài nguyên.

TERMINATED là trạng thái tiến trình hoặc thành phần đã kết thúc theo hợp đồng. Sau trạng thái này, event không còn được xử lý bởi instance cũ.

## 5. Tiếp nhận signal an toàn

### 5.1. Vì sao không nên làm nhiều việc ngay trong signal handler?

Một signal có thể đến khi thread đang ở giữa một thao tác thư viện hoặc đang giữ lock. Nếu handler gọi lại thư viện dùng cùng lock, cấp phát bộ nhớ, ghi log phức tạp hoặc gọi callback tùy ý, nó có thể gây deadlock, reentrancy hoặc làm hỏng trạng thái nội bộ.

Trên các hệ thống hỗ trợ asynchronous signal handler kiểu POSIX, chỉ một tập thao tác được quy định là async-signal-safe. Nhiều hàm thông thường như logging, allocation, lock hoặc thao tác thư viện phức tạp không an toàn để gọi trực tiếp trong handler.

Các nền tảng khác có mô hình callback/control handler riêng; vẫn cần tuân theo giới hạn về thời gian, thread context và thao tác được phép trong callback đó.

### 5.2. Handler nên làm tối thiểu

Một chiến lược thường dùng:

1. Ghi nhận một cờ hoặc trạng thái nguyên tử đơn giản.
2. Phát một tín hiệu đánh thức đến event loop hoặc thread điều phối bằng cơ chế an toàn theo nền tảng.
3. Trả khỏi handler nhanh chóng.
4. Để thành phần điều phối xử lý chính sách ở ngữ cảnh bình thường.

~~~text
External signal
      │
      ▼
Minimal signal handler
      │
      ├── set stop_requested
      └── notify coordinator
                │
                ▼
          Event loop / coordinator
                │
                ▼
          Kiểm tra lifecycle state
                │
                ▼
          Bắt đầu shutdown phù hợp
~~~

Các cách đánh thức có thể là event object, self-pipe, wakeup descriptor, eventfd hoặc cơ chế tích hợp signal của runtime. Đây là ví dụ triển khai theo nền tảng, không phải yêu cầu dùng một API cụ thể.

### 5.3. Không lấy lock hoặc gọi callback tùy ý trong handler

Handler không nên:

- Lấy mutex có thể đang được thread bị ngắt giữ.
- Cấp phát hoặc giải phóng bộ nhớ nếu API không bảo đảm an toàn.
- Ghi log qua logger phức tạp.
- Thực hiện I/O tùy ý.
- Gọi callback của ứng dụng có thể tái nhập.
- Thực hiện cleanup dài hoặc chờ worker.

Những việc đó nên chuyển sang coordinator/event loop. Handler càng nhỏ thì càng dễ phân tích tính an toàn.

### 5.4. Thread nào nhận signal?

Quy tắc phân phối signal khác nhau giữa nền tảng và cách cấu hình tiến trình. Một signal có thể được xử lý bởi handler ở thread được chọn theo quy tắc hệ điều hành, hoặc được runtime chuyển thành event trên một thread chuyên trách.

Không nên giả định handler luôn chạy trên main thread. Nếu ứng dụng cần một coordinator duy nhất, hãy thiết kế cơ chế chuyển thông báo đến đúng thread thay vì phụ thuộc thread nhận signal.

## 6. Chuyển signal thành event nội bộ

### 6.1. Một coordinator sở hữu chuyển trạng thái

Thay vì để nhiều handler hoặc worker tự thay đổi lifecycle state, nên có một thành phần điều phối chịu trách nhiệm áp dụng chuyển trạng thái. Các nguồn bên ngoài chỉ gửi yêu cầu vào coordinator.

~~~text
OS signal ──────────┐
Service stop ───────┤
User close ─────────┼──► Control event queue
Admin command ──────┤            │
Device event ───────┘            ▼
                             Coordinator
                                  │
                                  ▼
                            Lifecycle state
~~~

Coordinator có thể chạy trên main loop, control thread hoặc một actor chuyên trách. Việc gom chuyển trạng thái vào một nơi giúp tránh hai nguồn đồng thời khởi động cleanup hoặc đóng cùng tài nguyên.

### 6.2. Gộp thông báo tương đương

Nhiều stop request liên tiếp thường không cần tạo nhiều lần shutdown. Coordinator có thể coalesce chúng thành một yêu cầu dừng duy nhất, đồng thời ghi nhận nguồn và thời điểm đầu tiên/cuối cùng.

Ví dụ, ba signal stop trong vài mili giây không có nghĩa cần chạy cleanup ba lần. Chúng có thể biểu diễn cùng một ý định “dừng tiến trình”.

### 6.3. Không gộp các event nghiệp vụ cần đếm

Ngược lại, nếu mỗi event đại diện một giao dịch, một lệnh thiết bị hoặc một message nghiệp vụ, coalesce có thể làm mất công việc. Cần phân loại:

- **State notification:** báo điều kiện hiện đã thay đổi; có thể đọc lại trạng thái mới nhất và gộp.
- **Command/event requiring processing:** mỗi thông báo cần được xử lý; phải queue, deduplicate hoặc lưu bền vững theo hợp đồng.

### 6.4. Thứ tự và ưu tiên

Coordinator cần quy tắc khi nhiều thông báo đến gần nhau:

- Stop thường có thể ưu tiên hơn reload.
- Fatal condition có thể yêu cầu chuyển sang FAILED hoặc FORCING.
- Reload đến sau khi đã QUIESCING có thể bị bỏ qua.
- Event phục vụ cleanup vẫn cần được chấp nhận trong STOPPING nếu nó là một phần của quy trình dừng.

Thứ tự nhận thông báo không nhất thiết là thứ tự phát sinh ở các nguồn khác nhau. Nếu thứ tự nghiệp vụ quan trọng, cần sequence number hoặc giao thức điều phối rõ ràng.

## 7. Xử lý thông báo theo lifecycle state

### 7.1. Cùng một thông báo có thể có ý nghĩa khác nhau

Một yêu cầu stop đến khi RUNNING sẽ khởi động shutdown. Cùng yêu cầu đó đến khi DRAINING có thể chỉ cập nhật deadline hoặc không làm gì thêm. Một yêu cầu reload đến khi RUNNING có thể được xử lý, nhưng đến khi STOPPING có thể bị từ chối.

| Trạng thái hiện tại | Stop request | Reload/config event | Work request mới |
|---|---|---|---|
| STARTING | Hủy startup và cleanup phần đã tạo | Có thể lưu hoặc bỏ tùy chính sách | Chưa nhận |
| RUNNING | Chuyển sang QUIESCING | Có thể xử lý | Chấp nhận |
| QUIESCING | Idempotent; có thể cập nhật deadline | Thường bỏ qua hoặc trì hoãn | Từ chối/ngừng nhận |
| DRAINING | Tiếp tục drain hoặc rút ngắn thời hạn | Thường bỏ qua | Từ chối |
| STOPPING | Có thể chuyển sang force theo chính sách | Bỏ qua | Từ chối |
| TERMINATED | Không xử lý trong instance đã kết thúc | Không xử lý | Không chấp nhận |

Đây là một chính sách minh họa. Ứng dụng cần xác định cụ thể thông báo nào được xử lý ở mỗi trạng thái.

### 7.2. Chuyển trạng thái phải idempotent

Nếu nhiều nguồn cùng gửi stop request, hàm begin_shutdown nên an toàn khi gọi lặp. Chỉ một lần chuyển RUNNING sang QUIESCING được thực hiện; các lần sau quan sát state hiện tại và áp dụng chính sách cập nhật phù hợp.

Tương tự, cleanup cần có owner và trạng thái để không đóng cùng handle hai lần hoặc giải phóng tài nguyên khi worker vẫn dùng.

### 7.3. Kiểm tra state tại thời điểm thực hiện

Một event được đưa vào queue khi RUNNING có thể chỉ được xử lý sau khi chương trình đã chuyển sang QUIESCING. Vì vậy, kiểm tra state lúc enqueue chưa đủ; coordinator cần kiểm tra lại lúc dequeue/dispatch.

Điều này đặc biệt quan trọng với event queue bất đồng bộ và nhiều worker.

### 7.4. Đóng queue và race với producer

Trong lúc shutdown, producer có thể đang cố enqueue event mới. Nếu coordinator đóng queue đồng thời với producer mà không có giao thức, event có thể bị mất, enqueue vào queue đã đóng hoặc giữ tài nguyên mãi.

Một giao thức an toàn cần xác định:

- Thời điểm ngừng producer.
- Thời điểm queue ngừng nhận event mới.
- Event nào được phép đi vào trong giai đoạn drain.
- Cách đánh thức consumer đang chờ.
- Cách xử lý enqueue thất bại.

## 8. Startup và đăng ký handler

### 8.1. Đăng ký quá muộn có thể bỏ lỡ thông báo

Nếu chương trình chỉ đăng ký handler sau khi khởi tạo xong, một signal hoặc stop request có thể đến trước thời điểm đăng ký. Hành vi khi đó phụ thuộc mặc định của hệ điều hành và runtime.

Với tín hiệu có thể kết thúc tiến trình theo mặc định, chương trình có thể dừng trước khi hoàn tất initialization. Vì vậy, handler hoặc cơ chế nhận thông báo cần được thiết lập sớm theo quy tắc nền tảng, trước khi ứng dụng báo READY.

### 8.2. Khởi tạo handler và coordinator theo thứ tự

Một thứ tự khái niệm:

1. Thiết lập cơ chế tiếp nhận control notification.
2. Tạo coordinator và wakeup mechanism.
3. Khởi tạo tài nguyên cần thiết.
4. Đăng ký event sources.
5. Kiểm tra có stop request pending không.
6. Chỉ báo READY nếu state vẫn cho phép chạy.

Nếu stop request đến giữa bước 3 và 5, startup phải kiểm tra lại state trước khi báo READY.

### 8.3. STARTING có thể nhận event

Không phải event nào đến trong startup cũng phải bỏ. Ví dụ, thay đổi cấu hình có thể được ghi nhận rồi áp dụng sau khi resource sẵn sàng. Nhưng stop request thường cần ưu tiên để không tiếp tục khởi tạo những tài nguyên không còn cần.

### 8.4. Readiness không đồng nghĩa process tồn tại

Một process có thể đang sống nhưng chưa READY vì đang khởi tạo, đang quiesce hoặc đang gặp dependency lỗi. Health check cần phân biệt liveness với readiness để bộ điều phối không gửi traffic vào instance không còn nhận việc.

## 9. Graceful shutdown

### 9.1. Mục tiêu

**Graceful shutdown** là kết thúc có kiểm soát: ngừng nhận công việc mới, cho công việc đang chạy cơ hội hoàn tất hoặc dừng tại điểm an toàn, lưu dữ liệu cần giữ và giải phóng tài nguyên theo thứ tự.

Mục tiêu không phải chờ mọi thứ vô hạn. Graceful shutdown phải có deadline và phương án khi công việc không thể hoàn tất trong thời gian cho phép.

### 9.2. Các giai đoạn

~~~text
Stop request
     │
     ▼
1. Quiesce: readiness=false, ngừng nhận việc mới
     │
     ▼
2. Drain: chờ request/task/message đang chạy
     │
     ▼
3. Commit/flush: hoàn tất dữ liệu cần giữ
     │
     ▼
4. Close: đóng listener, worker, stream và dependency
     │
     ▼
5. Terminate: kết thúc tiến trình
~~~

Một ứng dụng có thể gộp hoặc tách các bước tùy kiến trúc. Điều quan trọng là thứ tự phụ thuộc tài nguyên được xác định rõ.

### 9.3. Ngừng nhận việc mới trước khi drain

Nếu vẫn nhận request trong khi đang drain, số công việc còn lại có thể không giảm. Cần ngừng accept kết nối mới, ngừng lấy message hoặc đánh dấu instance không còn sẵn sàng trước khi chờ công việc hiện tại.

Một số hệ thống cần trả response từ chối hoặc chuyển hướng request mới; một số cần để load balancer ngừng gửi traffic trước rồi mới đóng listener.

### 9.4. Drain có giới hạn thời gian

Gọi D là shutdown deadline. Runtime có thể chờ công việc đến D, sau đó:

- Gửi cancellation đến task còn lại.
- Đóng kết nối hoặc hủy I/O có thể hủy.
- Rollback transaction chưa commit nếu hợp đồng cho phép.
- Ghi nhận job chưa hoàn tất để tiếp tục ở instance khác.
- Chuyển sang forced termination nếu cần.

Không nên giả định đóng socket hoặc hủy task sẽ rollback side effect đã commit ở hệ thống bên ngoài.

### 9.5. Thứ tự cleanup theo dependency

Thông thường cần:

- Ngừng producer trước consumer.
- Ngừng nhận request trước khi đóng worker xử lý request.
- Chờ task dùng database trước khi đóng connection pool.
- Flush output trước khi đóng stream.
- Dừng scheduler trước khi giải phóng tài nguyên mà scheduled task dùng.

Cleanup thường đi theo thứ tự ngược với quá trình tạo dependency, nhưng phải xem quan hệ thực tế thay vì áp dụng máy móc.

## 10. Nhiều stop request và escalation

### 10.1. Stop request lặp lại

Một signal đầu tiên có thể bắt đầu graceful shutdown. Nếu signal thứ hai đến, ứng dụng có thể:

- Giữ nguyên deadline hiện tại.
- Rút ngắn thời gian drain.
- Yêu cầu cancellation sớm hơn.
- Chuyển sang chế độ force theo chính sách.

Hành vi phải được thiết kế rõ. Không nên để mỗi signal khởi động thêm một shutdown routine độc lập.

### 10.2. Graceful rồi forced shutdown

~~~text
RUNNING
   │ signal/stop lần 1
   ▼
QUIESCING ──► DRAINING
                 │
          hết deadline hoặc
          nhận force request
                 │
                 ▼
              FORCING
                 │
                 ▼
             TERMINATED
~~~

Forced shutdown có thể bỏ qua một số bước cleanup và làm mất dữ liệu chưa commit. Đây là trade-off cần ghi nhận, không phải một dạng graceful shutdown nhanh hơn.

### 10.3. Signal không thể bắt hoặc bỏ qua

Một số cơ chế kết thúc cưỡng bức của hệ điều hành không cho tiến trình chạy handler hoặc cleanup. Trên hệ thống POSIX, SIGKILL là ví dụ về signal không thể bị bắt hoặc bỏ qua. Các nền tảng khác có cơ chế terminate tương đương.

Vì vậy, tính đúng đắn và an toàn dữ liệu phải được bảo đảm bằng transaction, atomic update, journal, checkpoint hoặc khả năng phục hồi sau restart; không thể chỉ dựa vào shutdown handler.

### 10.4. Không hứa hoàn tất khi đã quá hạn

Nếu supervisor yêu cầu dừng trong một deadline, ứng dụng nên quản lý thời gian còn lại và ưu tiên cleanup quan trọng. Không nên báo shutdown hoàn tất khi worker vẫn chạy hoặc dữ liệu chưa được lưu theo hợp đồng.

## 11. Reload, pause và các control event khác

### 11.1. Reload không phải stop

Một signal hoặc command có thể yêu cầu reload cấu hình. Runtime thường cần:

1. Nhận thông báo.
2. Đọc và xác minh cấu hình mới.
3. Tạo trạng thái cấu hình mới.
4. Chuyển sang cấu hình mới tại điểm an toàn.
5. Thu hồi cấu hình cũ khi không còn task sử dụng.

Không nên cập nhật từng trường dùng chung ngay khi đọc được, vì worker có thể quan sát một cấu hình nửa cũ nửa mới.

### 11.2. Pause và resume

Pause có thể ngừng nhận hoặc thực thi một nhóm công việc nhưng vẫn giữ tiến trình sống. Resume đưa nhóm đó trở lại trạng thái hoạt động. Pause/resume cần định nghĩa rõ:

- Công việc đang chạy có bị dừng không?
- Queue có tiếp tục nhận message không?
- Timer có tiếp tục chạy không?
- Deadline có tiếp tục trôi không?
- Có cần giữ thứ tự khi resume không?

Pause không nhất thiết giống QUIESCING; nó có thể là trạng thái vận hành tạm thời thay vì bắt đầu kết thúc tiến trình.

### 11.3. Thông báo không hợp lệ trong state hiện tại

Một command hợp lệ về định dạng nhưng không hợp lệ về state cần được xử lý rõ:

- Từ chối với lý do state conflict.
- Ghi nhận nhưng trì hoãn đến khi state phù hợp.
- Coalesce nếu chỉ cần trạng thái mới nhất.
- Bỏ qua nếu command đã lỗi thời.

Không nên âm thầm thực hiện một command trái với lifecycle state.

## 12. Nhiều thread và đồng bộ trạng thái

### 12.1. Nhiều thread có thể cùng nhận yêu cầu dừng

Một service có thể có nhiều event source hoặc nhiều thread cùng phát hiện shutdown condition. Nếu mỗi thread tự đóng tài nguyên, cleanup có thể chạy lặp hoặc race với worker đang sử dụng tài nguyên.

Nên dùng một coordinator hoặc một cơ chế chuyển trạng thái nguyên tử để chỉ một bên thắng quyền khởi động shutdown.

### 12.2. Atomic state transition

Mô hình khái niệm:

~~~text
if compare_and_set(state, RUNNING, QUIESCING):
    begin_shutdown_once()
else:
    handle_repeated_or_late_stop(state)
~~~

Đây là pseudocode. Việc cập nhật state và công bố cancellation/wakeup cần có quy tắc memory visibility để các worker quan sát được yêu cầu dừng.

### 12.3. Stop flag không thay thế cleanup protocol

Một biến stop_requested chỉ báo ý định. Nó không chứng minh:

- Mọi worker đã quan sát cờ.
- Worker đã dừng.
- Queue đã ngừng nhận việc.
- Tài nguyên đã được đóng.
- Transaction đã commit hoặc rollback.

Sau khi phát stop flag, coordinator vẫn cần chờ/join, drain hoặc xác nhận trạng thái theo hợp đồng.

### 12.4. Tránh deadlock trong shutdown

Một số lỗi thường gặp:

- Main thread giữ lock rồi join worker đang cần lock đó.
- Shutdown callback chờ event loop nhưng event loop đã bị block.
- Đóng executor trước khi continuation cleanup được enqueue.
- Đóng connection pool trước khi request đang chạy hoàn tất.
- Handler signal cố lấy mutex đang bị thread bị ngắt giữ.

Shutdown path cũng cần được xem là code đồng thời và phải có thứ tự khóa/tài nguyên rõ ràng.

## 13. Tín hiệu trong runtime bất đồng bộ

### 13.1. Đánh thức event loop

Nếu runtime có event loop, signal handler hoặc control source cần đánh thức loop để nó xử lý event. Việc đánh thức chỉ báo rằng có việc cần kiểm tra; event loop vẫn phải đọc trạng thái hoặc queue để biết việc gì xảy ra.

### 13.2. Control queue riêng

Một thiết kế có thể tách control event khỏi application work queue:

~~~text
Control sources ──► Control queue ──► Lifecycle coordinator

Business sources ─► Work queue ─────► Worker pool
~~~

Khi shutdown bắt đầu, coordinator có thể đóng work queue nhưng vẫn giữ control path hoạt động để nhận force request, status query hoặc event phục vụ cleanup.

### 13.3. Không để shutdown event bị kẹt sau backlog

Nếu stop request được đưa vào cuối một work queue rất dài, runtime có thể xử lý hàng triệu task trước khi bắt đầu shutdown. Control event quan trọng nên có đường ưu tiên hoặc kênh riêng, nhưng phải tránh làm sai thứ tự các thao tác nghiệp vụ cần được drain.

### 13.4. Cancellation propagation

Khi coordinator bắt đầu shutdown, nó có thể truyền cancellation xuống:

- Request handler.
- Background task.
- Timer loop.
- Worker pool.
- Client kết nối dependency.
- Subprocess do ứng dụng quản lý.

Mỗi thành phần cần quy tắc phản hồi cancellation và cleanup riêng. Một cancellation token chung có thể giúp truyền ý định, nhưng không thay thế trạng thái hoàn tất của từng thành phần.

## 14. Event sau khi dừng và phục hồi sau restart

### 14.1. Không có handler sau TERMINATED

Sau khi tiến trình kết thúc, instance đó không thể xử lý event mới. Nếu event cần được giữ qua thời gian downtime, nguồn gửi phải có queue bền vững, retry hoặc cơ chế lưu trạng thái bên ngoài tiến trình.

### 14.2. Pending event khi restart

Khi khởi động lại, runtime có thể cần:

- Đọc message chưa ACK.
- Khôi phục cursor hoặc sequence number.
- Tái tạo timer/job định kỳ.
- Kiểm tra lease hoặc lock còn sót.
- Đối soát thao tác trước đó có kết quả chưa xác định.

Không nên giả định event trong bộ nhớ của process cũ tự xuất hiện lại trong process mới.

### 14.3. Deduplication sau restart

Nếu message được giao lại sau restart, consumer cần nhận diện message đã commit trước crash. Có thể dùng message ID, inbox record, idempotency key hoặc checkpoint lưu bền vững.

Deduplication state phải được lưu ở nơi tồn tại qua restart nếu cần bảo vệ khỏi giao trùng sau khi process kết thúc.

### 14.4. Phân biệt stop với restart

Restart thường là một chuỗi lifecycle gồm stop instance hiện tại và start instance mới. Trạng thái mong muốn của service manager có thể vẫn là RUNNING trong khi một instance cụ thể đang TERMINATING.

Không nên để instance cũ tiếp tục nhận traffic chỉ vì service tổng thể vẫn được yêu cầu hoạt động.

## 15. Quan sát và chẩn đoán lifecycle

### 15.1. Ghi lại nguồn và thời điểm thông báo

Log hoặc telemetry nên ghi:

- Loại signal/event/command.
- Nguồn gửi và danh tính đã xác thực nếu có.
- Timestamp nhận và event ID/sequence.
- Lifecycle state trước và sau khi xử lý.
- Quyết định: accept, defer, coalesce, reject hoặc ignore.
- Shutdown deadline và thời gian còn lại.
- Số task/request còn đang drain.
- Lý do chuyển sang forced termination.

Không nên ghi payload nhạy cảm hoặc token xác thực vào log.

### 15.2. Các chỉ số hữu ích

| Chỉ số | Ý nghĩa |
|---|---|
| Signal/event count | Số thông báo theo loại và nguồn |
| Event queue depth | Số event đang chờ |
| Event processing latency | Thời gian từ nhận đến xử lý |
| Coalesced/dropped event count | Số event được gộp hoặc mất |
| Time in lifecycle state | Thời gian ở STARTING, RUNNING, DRAINING... |
| Shutdown duration | Thời gian từ stop request đến termination |
| In-flight work at shutdown | Số request/task còn đang chạy khi bắt đầu dừng |
| Drain timeout count | Số lần drain không xong đúng deadline |
| Forced shutdown count | Số lần phải kết thúc cưỡng bức |
| Cleanup failure count | Số lỗi đóng/xóa/flush tài nguyên |

### 15.3. Chẩn đoán theo timeline

Một timeline giúp xác định:

1. Khi nào signal được phát hoặc command được gửi?
2. Khi nào process nhận được?
3. Khi nào state chuyển sang QUIESCING?
4. Khi nào readiness tắt và ngừng nhận việc?
5. Task nào còn pending?
6. Deadline có bị vượt không?
7. Cleanup nào thất bại hoặc bị bỏ qua?

Nếu chỉ log “process exited”, khó biết shutdown chậm do event không được nhận, queue backlog, worker bị block hay dependency không đóng được.

## 16. Ví dụ tổng hợp: dịch vụ nhận stop request từ supervisor

Giả sử một dịch vụ có listener mạng, worker pool, queue message và connection pool đến database. Supervisor gửi yêu cầu stop với thời hạn hữu hạn.

~~~text
Supervisor
    │ stop request
    ▼
Control notification
    │
    ▼
Lifecycle coordinator
    │
    ▼
RUNNING -> QUIESCING
    │
    ├─ readiness = false
    ├─ ngừng accept kết nối mới
    ├─ ngừng nhận message mới
    └─ ngừng tạo scheduled work
    │
    ▼
DRAINING
    │
    ├─ chờ request đang chạy
    ├─ chờ transaction kết thúc
    ├─ commit/ack message đã xử lý
    └─ cancellation task vượt deadline
    │
    ▼
STOPPING
    │
    ├─ đóng listener
    ├─ dừng worker pool
    ├─ đóng database pool
    └─ flush log cần giữ
    │
    ▼
TERMINATED
~~~

### 16.1. Stop request thứ hai

Nếu supervisor gửi yêu cầu force hoặc deadline rút ngắn, coordinator cập nhật shutdown policy. Nó không chạy thêm một bộ cleanup song song. Worker còn lại nhận cancellation và phải kết thúc hoặc được xử lý theo giới hạn của supervisor.

### 16.2. Reload đến trong lúc DRAINING

Reload không còn cần thiết vì instance đang kết thúc. Coordinator có thể bỏ qua hoặc trả state conflict. Không nên khởi tạo một lần reload mới trong khi đang đóng các resource.

### 16.3. Message đến sau khi queue đã ngừng nhận

Message broker có thể giữ message chưa được ACK và giao lại cho instance khác sau khi consumer đóng. Nếu message đã commit nhưng ACK bị mất, consumer mới cần deduplicate bằng message ID hoặc transaction/inbox record.

### 16.4. Process bị kill trước khi cleanup xong

Cleanup hook có thể không chạy hết. Hệ thống cần transaction, durable queue, lease và startup recovery để phát hiện công việc chưa hoàn tất, tài nguyên còn sót hoặc message cần xử lý lại.

Ví dụ cho thấy shutdown an toàn là sự phối hợp giữa lifecycle state, event delivery, worker, queue, transaction và supervisor.

## 17. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Hướng xử lý |
|---|---|---|
| Làm cleanup phức tạp ngay trong signal handler | Deadlock, reentrancy hoặc runtime state corruption | Handler tối thiểu, chuyển việc sang coordinator |
| Giả định signal luôn đến main thread | Race hoặc thao tác sai thread | Dùng cơ chế handoff rõ ràng |
| Xem mỗi signal là một event cần đếm | Mất số lượng do coalescing hoặc semantics khác | Dùng queue bền vững cho event nghiệp vụ |
| Dùng một boolean running cho mọi giai đoạn | Không phân biệt quiesce, drain và cleanup | Lifecycle state machine tường minh |
| Nhiều handler cùng chạy shutdown | Double close, double cleanup, race | Một coordinator và transition idempotent |
| Vẫn nhận việc mới trong lúc drain | Shutdown không kết thúc | Quiesce trước drain |
| Chờ worker vô thời hạn | Process không dừng đúng deadline | Deadline và cancellation/escalation |
| Đóng dependency trước worker sử dụng nó | Lỗi I/O và task thất bại | Cleanup theo dependency |
| Event queue bị backlog che khuất stop request | Shutdown bắt đầu quá muộn | Control queue hoặc priority path |
| Đăng ký handler quá muộn | Mất hoặc xử lý sai stop request lúc startup | Thiết lập control path sớm |
| Bỏ qua event chỉ vì state lúc enqueue là RUNNING | Event được xử lý sau khi state đã đổi | Kiểm tra lại state khi dispatch |
| Không phân biệt reload với stop | Thực hiện thao tác không còn ý nghĩa khi shutdown | Chính sách event theo state |
| Coi force terminate sẽ chạy cleanup | Tệp/transaction có thể dang dở | Recovery và durable state |
| Đóng queue mà không phối hợp producer | Event mất hoặc enqueue vào queue đã đóng | Giao thức ngừng producer và đóng queue |
| Không ghi lifecycle timeline | Khó tìm nguyên nhân shutdown chậm | Log state transition và deadline |

## 18. Quy trình thiết kế xử lý signal và event

1. **Liệt kê nguồn thông báo.** Hệ điều hành, supervisor, người dùng, IPC, mạng hay thiết bị?
2. **Định nghĩa hợp đồng.** Signal/event có payload gì, có thể mất/trùng/coalesce không, ai được gửi?
3. **Tách control khỏi business event.** Stop/reload không nên phụ thuộc backlog công việc thông thường.
4. **Đăng ký sớm.** Thiết lập control path trước khi báo READY.
5. **Dùng handler tối thiểu.** Chỉ ghi nhận và đánh thức coordinator theo cơ chế an toàn.
6. **Tập trung state transition.** Một coordinator quyết định chuyển trạng thái và xử lý event lặp.
7. **Định nghĩa state machine.** STARTING, RUNNING, QUIESCING, DRAINING, STOPPING, TERMINATED và trạng thái lỗi/force nếu cần.
8. **Đặt chính sách event theo state.** Accept, reject, defer, coalesce hoặc ignore có lý do.
9. **Quiesce trước drain.** Ngừng nhận việc mới rồi mới chờ việc đang chạy.
10. **Đặt deadline và escalation.** Có quy tắc khi task không hoàn tất.
11. **Cleanup theo dependency.** Không đóng tài nguyên còn được worker sử dụng.
12. **Thiết kế recovery.** Chịu được crash, force termination và event replay sau restart.
13. **Quan sát timeline.** Ghi nguồn, state transition, queue, deadline và cleanup result.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Signal khác event ở điểm nào?

**Trả lời:** Signal thường là thông báo điều khiển bất đồng bộ với payload hạn chế và semantics phụ thuộc nền tảng; event là khái niệm rộng hơn, có thể chứa payload, ID và được queue.

**Câu 2.** Vì sao không nên làm cleanup phức tạp ngay trong signal handler?

**Trả lời:** Handler có thể chạy ở context bất kỳ, trong khi thread đang giữ lock hoặc thư viện đang ở trạng thái dở. Gọi lock, allocation, logging hoặc callback phức tạp có thể gây deadlock hoặc reentrancy.

**Câu 3.** Vì sao signal không phù hợp để đếm mọi sự kiện nghiệp vụ?

**Trả lời:** Một số signal có thể coalesce hoặc không được queue từng lần. Event cần xử lý đầy đủ nên dùng queue hoặc cơ chế lưu bền vững.

**Câu 4.** QUIESCING khác DRAINING thế nào?

**Trả lời:** QUIESCING ngừng nhận công việc mới; DRAINING chờ hoặc hủy công việc đã nhận trước đó.

**Câu 5.** Vì sao stop request cần được xử lý idempotent?

**Trả lời:** Nhiều nguồn hoặc lần gửi lặp có thể yêu cầu dừng cùng lúc; chỉ một lần khởi động shutdown và cleanup phải tránh chạy trùng.

**Câu 6.** Vì sao cần kiểm tra lifecycle state khi dispatch event chứ không chỉ khi enqueue?

**Trả lời:** Event có thể nằm trong queue một thời gian và được xử lý sau khi state đã chuyển từ RUNNING sang QUIESCING hoặc STOPPING.

**Câu 7.** Graceful shutdown có cần deadline không?

**Trả lời:** Có. Nếu không giới hạn, một worker hoặc dependency bị treo có thể khiến tiến trình không bao giờ kết thúc.

**Câu 8.** Signal thứ hai trong lúc shutdown có thể được xử lý thế nào?

**Trả lời:** Theo chính sách, nó có thể giữ nguyên, rút ngắn deadline, yêu cầu cancellation sớm hoặc chuyển sang forced shutdown; không nên khởi động cleanup song song.

**Câu 9.** Vì sao force termination không thể dựa vào exit hook?

**Trả lời:** Cơ chế kết thúc cưỡng bức có thể không cho handler hoặc cleanup chạy. Tính đúng đắn cần transaction, journal, checkpoint và recovery sau restart.

**Câu 10.** Vì sao control queue có thể cần tách khỏi business work queue?

**Trả lời:** Để stop hoặc force request không bị kẹt sau backlog công việc thông thường, trong khi vẫn giữ quy tắc drain cho business event.

**Câu 11.** Liveness và readiness khác nhau thế nào?

**Trả lời:** Liveness cho biết tiến trình còn sống; readiness cho biết instance có sẵn sàng nhận công việc hay không. Một process có thể sống nhưng đang STARTING hoặc QUIESCING.

**Câu 12.** Sau restart, event chưa ACK có tự xuất hiện lại không?

**Trả lời:** Chỉ khi nguồn có queue/replay bền vững hoặc cơ chế khôi phục tương ứng. Event chỉ nằm trong bộ nhớ của process cũ sẽ mất khi process kết thúc.

## 20. Tóm lược tư duy

Signal, event và cancellation request là những cách khác nhau để thông báo rằng một điều kiện hoặc yêu cầu đã xuất hiện. Runtime phải chuyển thông báo thành hành động theo lifecycle state hiện tại. Không phải mọi thông báo đều được giao đúng một lần; signal có thể bị gộp, event queue có thể đầy và command qua mạng có thể bị gửi trùng hoặc sai thứ tự.

Một thiết kế rõ ràng dùng handler tối thiểu để chuyển thông báo sang coordinator, tập trung state transition tại một nơi và xác định event nào được chấp nhận trong STARTING, RUNNING, QUIESCING, DRAINING, STOPPING hoặc TERMINATED. Graceful shutdown ngừng nhận việc mới, drain công việc đang chạy trong một deadline, rồi cleanup theo dependency. Stop request lặp cần idempotent và có chính sách escalation.

Cleanup hook không bảo đảm chạy khi process bị kill hoặc máy gặp sự cố. Dữ liệu và công việc cần tồn tại qua restart phải được bảo vệ bằng transaction, queue bền vững, checkpoint và recovery. Đây là nền tảng để phối hợp thông báo từ bên ngoài với trạng thái đang chạy hoặc đang dừng trong runtime của chương trình và phần mềm nói chung.
