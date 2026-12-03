# Hủy công việc, lan truyền lỗi và chờ các công việc liên quan

Một yêu cầu có thể được chia thành nhiều công việc chạy đồng thời: tải dữ liệu, đọc tệp, gọi dịch vụ bên ngoài và xử lý kết quả. Nếu người dùng hủy yêu cầu, một công việc con thất bại hoặc hết thời hạn, hệ thống phải quyết định những công việc còn lại sẽ tiếp tục, dừng hay được chờ hoàn tất. Chỉ gửi một tín hiệu hủy là chưa đủ: chương trình còn phải xử lý lỗi, giải phóng tài nguyên, thu thập kết quả và bảo đảm không để công việc chạy nền ngoài ý muốn.

Bài thuộc chương **Đồng thời và song song** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là các cơ chế hỗ trợ chương trình và phần mềm nói chung khi thực thi, không thuộc riêng một ngôn ngữ lập trình. Bài tập trung vào những nguyên tắc chung để điều phối vòng đời các công việc liên quan: yêu cầu hủy, lan truyền lỗi, chờ hoàn tất và xử lý phần việc dở dang. Tên API và semantics cụ thể có thể khác nhau giữa runtime, thư viện và hệ điều hành.

Sau bài học, bạn có thể:

- Phân biệt yêu cầu hủy, trạng thái đã hủy và việc cưỡng chế kết thúc.
- Giải thích hủy hợp tác, cancellation token, điểm kiểm tra và lan truyền hủy.
- Hiểu cách task cha, task con và task cùng scope liên hệ với nhau.
- So sánh join, wait-all, wait-any và race giữa nhiều công việc.
- Phân biệt lỗi, timeout và cancellation; chọn chính sách fail-fast hoặc supervisor.
- Thiết kế cleanup an toàn khi công việc bị hủy giữa chừng.
- Xử lý race giữa hoàn tất và hủy, kết quả một phần và side effect đã xảy ra.
- Quan sát và chẩn đoán công việc bị treo, lỗi bị bỏ sót hoặc task còn chạy sau khi yêu cầu đã kết thúc.

## 1. Vì sao cần quản lý vòng đời các công việc liên quan?

Một công việc logic thường tạo ra nhiều task con. Ví dụ, dịch vụ tổng hợp báo cáo có thể đồng thời đọc dữ liệu từ ba nguồn rồi kết hợp kết quả. Nếu một nguồn không phản hồi, ứng dụng có thể cần hủy các nguồn còn lại. Nếu một nguồn trả lỗi không thể phục hồi, scope có thể dừng cả nhóm. Nếu người dùng rời trang, yêu cầu có thể không còn giá trị và cần dừng các thao tác đang chạy.

Nếu không có quy tắc vòng đời rõ ràng, hệ thống có thể gặp:

- Task tiếp tục chạy sau khi request cha đã trả kết quả.
- Lỗi trong task con không được quan sát.
- Worker bị giữ bởi công việc không còn cần thiết.
- Tệp, socket, khóa hoặc giao dịch không được giải phóng.
- Kết quả một phần bị công bố như thể toàn bộ công việc thành công.
- Retry tiếp tục tạo tải dù yêu cầu đã bị hủy.
- Tiến trình shutdown nhưng vẫn còn task đang truy cập tài nguyên dùng chung.

Vì vậy, mỗi nhóm công việc cần xác định **ai sở hữu vòng đời**, **điều kiện dừng**, **cách nhận lỗi** và **ai chịu trách nhiệm chờ kết thúc**.

## 2. Các trạng thái và khái niệm cơ bản

Một task có thể trải qua các trạng thái khái niệm sau:

| Trạng thái | Ý nghĩa |
|---|---|
| **Created/Submitted** | Task đã được tạo hoặc gửi vào scheduler |
| **Queued/Ready** | Task sẵn sàng nhưng đang chờ worker |
| **Running** | Task đang thực thi |
| **Waiting/Blocked** | Task chờ I/O, khóa, sự kiện hoặc task khác |
| **Cancel requested** | Đã có yêu cầu hủy nhưng task chưa chắc đã dừng |
| **Completed** | Task hoàn tất bình thường |
| **Failed** | Task kết thúc do lỗi |
| **Cancelled** | Task kết thúc theo cơ chế hủy được runtime công nhận |

Đây là mô hình khái niệm. Runtime có thể gộp, thêm hoặc đặt tên trạng thái khác.

### 2.1. Yêu cầu hủy không phải trạng thái đã hủy

Một lời gọi yêu cầu hủy thường chỉ thông báo rằng công việc không còn cần tiếp tục. Task có thể cần thời gian để:

- Nhận biết tín hiệu.
- Dừng tại một điểm an toàn.
- Hủy thao tác I/O đang chờ nếu API hỗ trợ.
- Hoàn tác hoặc hoàn tất đơn vị công việc hiện tại.
- Giải phóng tài nguyên.

Vì vậy, `cancel requested` và `cancelled` là hai sự kiện khác nhau. Bên yêu cầu hủy không nên giả định task đã dừng chỉ vì API gửi yêu cầu trả về.

### 2.2. Lỗi, hủy và hoàn tất bình thường là các kết quả khác nhau

Một task có thể:

- Hoàn tất và trả kết quả.
- Thất bại do lỗi.
- Dừng vì yêu cầu hủy.
- Hết thời hạn và được runtime biểu diễn thành timeout hoặc một kết quả khác.

Không nên gộp mọi trường hợp không có kết quả thành “lỗi chung”. Chính sách retry, log, báo cáo cho người dùng và cleanup có thể khác nhau theo từng kết quả.

## 3. Hủy hợp tác (cooperative cancellation)

Trong **hủy hợp tác**, bên điều phối gửi tín hiệu; task tự kiểm tra tín hiệu và dừng tại điểm phù hợp. Task vẫn có trách nhiệm giữ bất biến dữ liệu và xử lý tài nguyên mà nó đang sở hữu.

Một tín hiệu hủy có thể được biểu diễn bằng:

- Cancellation token hoặc cờ trạng thái.
- Event/semaphore được phát khi cần dừng.
- Trạng thái scope chuyển sang cancelling.
- Cơ chế interrupt hoặc cancellation point do runtime cung cấp.
- Hợp đồng hủy của API I/O bất đồng bộ.

### 3.1. Mã giả kiểm tra tín hiệu

~~~text
process_items(items, cancellation):
    for item in items:
        if cancellation.is_requested():
            return cancelled

        process_one_item(item)

    return success
~~~

Đây là mã giả độc lập với ngôn ngữ. Trong hệ thống thật, cần dùng primitive có quy tắc đồng bộ phù hợp nếu nhiều luồng cùng đọc/ghi tín hiệu.

### 3.2. Điểm kiểm tra hủy

Task nên kiểm tra tín hiệu ở những vị trí mà nó có thể dừng an toàn, ví dụ:

- Giữa các đơn vị công việc độc lập.
- Trước khi bắt đầu một thao tác tốn kém.
- Sau khi hoàn tất một lần I/O.
- Khi quay lại từ một lời gọi có thể chờ lâu.
- Trước khi công bố kết quả hoặc thực hiện side effect tiếp theo.

Kiểm tra quá thưa làm task phản hồi hủy chậm. Kiểm tra quá dày có thể tạo overhead không cần thiết. Vị trí phù hợp phụ thuộc kích thước đơn vị công việc và yêu cầu độ trễ.

### 3.3. Hủy tại điểm chờ

Một task đang chờ I/O hoặc event có thể không quay lại mã kiểm tra token trong thời gian dài. Để hủy kịp thời, cần API chờ có hỗ trợ cancellation, timeout hoặc cơ chế đánh thức.

Nếu thư viện chỉ cung cấp thao tác blocking không thể hủy, có thể cần:

- Dùng timeout ở tầng thao tác.
- Chạy thao tác trên pool riêng có giới hạn.
- Đóng hoặc hủy handle theo hợp đồng thư viện.
- Chấp nhận rằng task chỉ dừng sau khi thao tác hoàn tất.

Không nên cưỡng chế kết thúc thread tùy tiện chỉ để làm cho thao tác chờ biến mất.

## 4. Hủy hợp tác và kết thúc cưỡng chế

Hai cách dừng có mức bảo đảm rất khác nhau.

| Cách dừng | Cơ chế | Rủi ro/giới hạn |
|---|---|---|
| **Cooperative cancellation** | Gửi yêu cầu; task tự dừng ở điểm hỗ trợ | Có thể chậm nếu task không kiểm tra hoặc đang ở API không thể hủy |
| **Forced termination** | Cưỡng chế kết thúc thread/process theo cơ chế nền tảng | Có thể để lại khóa, dữ liệu và tài nguyên ở trạng thái dở dang |

Khi cưỡng chế dừng một thread giữa thao tác cập nhật, nó có thể không chạy phần cleanup, không nhả khóa hoặc để giao dịch chưa hoàn tất. Vì thế, trong phần lớn ứng dụng, nên thiết kế hủy hợp tác và dùng timeout/giám sát để phát hiện task không phản hồi.

Nếu một thành phần thực sự cần cưỡng chế dừng, thường an toàn hơn khi cô lập nó trong process hoặc worker boundary có thể kết thúc và khởi động lại, đồng thời dùng giao thức phục hồi dữ liệu.

## 5. Lan truyền hủy trong nhóm task

Khi một công việc tạo ra các công việc con, cần định nghĩa tín hiệu hủy sẽ lan theo hướng nào.

### 5.1. Parent hủy thì child dừng

Một scope cha có thể sở hữu các task con. Khi scope cha bị hủy, nó gửi yêu cầu tới các task con còn hoạt động:

~~~mermaid
flowchart TD
    P["Task cha / scope"] --> A["Task con A"]
    P --> B["Task con B"]
    P --> C["Task con C"]
    X["Yêu cầu hủy cha"] --> P
    P -. "lan truyền hủy" .-> A
    P -. "lan truyền hủy" .-> B
    P -. "lan truyền hủy" .-> C
~~~

Task con vẫn cần hợp tác để dừng và cleanup. Scope cha thường phải chờ các task con kết thúc trước khi hoàn tất shutdown của scope.

### 5.2. Child thất bại thì xử lý nhóm ra sao?

Có nhiều chính sách:

- **Fail-fast:** lỗi không thể chấp nhận ở một child làm scope yêu cầu hủy các child còn lại.
- **Collect-all:** cho các child tiếp tục, thu thập tất cả kết quả/lỗi rồi quyết định.
- **Supervisor:** một child lỗi không tự động làm các child khác dừng; tầng giám sát quyết định restart, bỏ qua hoặc chuyển trạng thái.

Không có một chính sách đúng cho mọi nhóm công việc. Nếu các kết quả phụ thuộc lẫn nhau và chỉ có ý nghĩa khi đầy đủ, fail-fast có thể phù hợp. Nếu mỗi tác vụ độc lập, collect-all hoặc supervisor có thể phù hợp hơn.

### 5.3. Hủy không nhất thiết lan ngược mọi nơi

Một task con có thể được dùng chung bởi nhiều yêu cầu. Nếu request A hủy, không nên tự động hủy một công việc dùng chung mà request B vẫn cần.

Phải xác định rõ quyền sở hữu:

- Task riêng của một request: có thể gắn với scope request.
- Task dùng chung: cần quản lý số bên quan tâm hoặc một owner độc lập.
- Task nền có vòng đời dài: cần scope/service owner riêng.

Một cancellation token dùng chung cho nhiều bên có thể khiến một bên vô tình hủy công việc của bên khác nếu ownership không rõ.

## 6. Structured concurrency và vòng đời có cấu trúc

**Structured concurrency** là cách tổ chức công việc đồng thời theo các scope có vòng đời rõ ràng. Một scope tạo task con, theo dõi kết quả và không hoàn tất trước khi các task con được xử lý theo chính sách đã định.

~~~mermaid
flowchart TD
    A["Mở scope"] --> B["Tạo task A"]
    A --> C["Tạo task B"]
    A --> D["Tạo task C"]
    B --> E["Task A hoàn tất/lỗi/hủy"]
    C --> F["Task B hoàn tất/lỗi/hủy"]
    D --> G["Task C hoàn tất/lỗi/hủy"]
    E --> H["Scope thu thập kết quả"]
    F --> H
    G --> H
    H --> I["Đóng scope"]
~~~

### 6.1. Lợi ích của scope

- Biết ai sở hữu task.
- Biết task nào cần được chờ.
- Có nơi tập trung thu thập lỗi.
- Có quy tắc lan truyền hủy.
- Tránh task con sống lâu hơn tài nguyên mà nó phụ thuộc.
- Giúp shutdown và kiểm thử dễ dự đoán hơn.

### 6.2. Scope không tự giải quyết mọi lỗi

Structured concurrency cung cấp cấu trúc và quy tắc ownership, nhưng task vẫn cần:

- Hợp tác với hủy.
- Xử lý lỗi theo hợp đồng.
- Cleanup tài nguyên.
- Đặt timeout cho thao tác có thể treo.
- Không công bố kết quả dở dang như thành công.

### 6.3. Detached/background task

Một task detached có thể tiếp tục sau khi scope tạo nó đã kết thúc. Điều này đôi khi cần cho công việc nền thật sự, nhưng ownership phải được chuyển rõ ràng sang một service/scheduler sống lâu hơn.

Nếu detached task vẫn dùng request context, socket, transaction hoặc buffer đã bị giải phóng, có thể xảy ra lỗi vòng đời. Nếu task thất bại mà không có nơi quan sát, lỗi sẽ bị bỏ sót.

Không nên detach chỉ để tránh chờ task con. Hãy xác định owner, nơi nhận lỗi, chính sách retry và cách shutdown.

## 7. Chờ một task: join và lấy kết quả

**Join** hoặc wait-for-completion cho phép một bên đợi task/thread khác kết thúc. Sau khi chờ, bên gọi có thể lấy kết quả, trạng thái hủy hoặc lỗi theo hợp đồng của API.

Mã giả:

~~~text
task = start_work()

do_other_independent_work()

outcome = await_completion(task)

if outcome is success:
    use(outcome.value)
else if outcome is cancelled:
    handle_cancellation()
else:
    handle_error(outcome.error)
~~~

Join không tự yêu cầu task dừng. Nếu task treo, join không có timeout có thể chờ vô hạn. Nếu task cần một khóa mà bên đang join giữ, có thể xảy ra deadlock.

## 8. Chờ nhiều task: all, any và race

Khi có nhiều công việc liên quan, cách chờ ảnh hưởng trực tiếp tới kết quả và vòng đời task.

### 8.1. Wait-all

Wait-all chờ mọi task trong nhóm đạt trạng thái kết thúc. Sau đó, caller có thể thu thập kết quả và lỗi của từng task.

Phù hợp khi cần tất cả kết quả, ví dụ tổng hợp dữ liệu từ nhiều nguồn độc lập.

Lưu ý:

- Nếu một task treo, cả nhóm có thể chờ mãi.
- Cần timeout hoặc cancellation policy.
- Phải quyết định có tiếp tục chờ các task còn lại sau lỗi đầu tiên hay không.

### 8.2. Wait-any

Wait-any trả về khi ít nhất một task hoàn tất hoặc đạt điều kiện được chọn. Nó hữu ích khi có nhiều nguồn thay thế hoặc cần xử lý kết quả đến trước.

Nhưng task hoàn tất đầu tiên có thể thất bại hoặc bị hủy. Caller phải kiểm tra outcome thay vì giả định đó là thành công.

### 8.3. Race

Race chạy nhiều phương án và chọn kết quả theo điều kiện, chẳng hạn phản hồi hợp lệ đầu tiên hoặc kết quả nhanh nhất. Khi đã có kết quả thắng, những task thua thường cần được yêu cầu hủy và được chờ cleanup.

~~~mermaid
flowchart TD
    A["Bắt đầu các phương án A, B, C"] --> B["Chờ outcome đầu tiên phù hợp"]
    B --> C{"Có kết quả thắng?"}
    C -- "Chưa" --> B
    C -- "Có" --> D["Chọn kết quả"]
    D --> E["Yêu cầu hủy các task còn lại"]
    E --> F["Chờ task thua dừng và cleanup"]
    F --> G["Trả kết quả"]
~~~

Nếu chỉ trả kết quả thắng rồi bỏ mặc các task còn lại, chúng có thể tiếp tục tiêu thụ CPU, kết nối và quota sau khi request đã hoàn tất.

### 8.4. Chờ theo nhóm nhỏ hoặc quorum

Một số công việc cần một số lượng kết quả tối thiểu, chẳng hạn 2 trong 3 bản sao. Khi đạt quorum, hệ thống có thể hủy phần việc còn lại hoặc tiếp tục chờ để thu thập thêm dữ liệu. Điều kiện này phải được định nghĩa rõ; “đủ kết quả” không luôn đồng nghĩa “các task khác không còn tác dụng”.

## 9. Lan truyền lỗi và thu thập nhiều lỗi

Lỗi trong task con cần có đường truyền về nơi chịu trách nhiệm. Có nhiều mô hình:

- Task giữ outcome và caller nhận lỗi khi join.
- Scope thu thập lỗi của tất cả child khi đóng.
- Một callback/error channel nhận lỗi bất đồng bộ.
- Supervisor quan sát lỗi rồi quyết định restart hoặc tiếp tục.

### 9.1. Fail-fast

Trong mô hình fail-fast, một lỗi quan trọng làm scope chuyển sang trạng thái thất bại và gửi yêu cầu hủy cho các task liên quan.

Ưu điểm:

- Không tiếp tục tiêu tốn tài nguyên cho kết quả đã không còn dùng được.
- Giảm thời gian phát hiện lỗi đầu-cuối.
- Phù hợp khi các bước cần thành công cùng nhau.

Đánh đổi:

- Các task khác có thể đã tạo side effect trước khi nhận hủy.
- Có thể mất thêm lỗi thứ cấp nếu không chờ và thu thập outcome.
- Cần cleanup và xử lý phần việc đã hoàn thành một phần.

### 9.2. Collect-all

Collect-all cho các task độc lập tiếp tục chạy và thu thập mọi kết quả/lỗi. Phù hợp khi muốn báo cáo đầy đủ lỗi của nhiều nguồn hoặc thực hiện best-effort.

Không nên dùng collect-all nếu các task còn lại có chi phí lớn và kết quả không còn ý nghĩa sau lỗi đầu tiên.

### 9.3. Supervisor

Supervisor tách lỗi của child khỏi vòng đời các child khác. Nó có thể:

- Ghi nhận lỗi và tiếp tục các task còn lại.
- Restart một worker bị lỗi.
- Tạm ngừng nhận task mới.
- Đưa task lỗi vào dead-letter queue.
- Chuyển service sang trạng thái degraded.

Supervisor cần giới hạn số lần restart và có backoff; nếu restart vô hạn một task luôn lỗi, hệ thống có thể tạo vòng lặp tiêu tốn tài nguyên.

### 9.4. Nhiều lỗi xảy ra gần nhau

Khi nhiều task cùng thất bại, runtime có thể trả một lỗi tổng hợp, lỗi đầu tiên, hoặc một outcome theo chính sách. Ứng dụng nên giữ đủ thông tin:

- Task nào lỗi.
- Nguyên nhân gốc và chuỗi lỗi liên quan.
- Lỗi xảy ra trước hay sau khi scope bắt đầu hủy.
- Task nào đã hoàn tất thành công.
- Task nào bị hủy do lỗi của task khác.

Cancellation do fail-fast thường là hậu quả của lỗi gốc, không nên che khuất lỗi gốc bằng một thông báo “cancelled” chung.

## 10. Timeout, deadline và cancellation

Timeout và deadline thường kích hoạt hoặc giới hạn việc chờ, nhưng không tự có cùng semantics ở mọi API.

### 10.1. Timeout của thao tác chờ

Một thao tác wait có timeout có thể trả về khi hết thời gian mà task chưa hoàn tất. Điều đó **không chứng minh task đã bị hủy**. Task có thể tiếp tục chạy nếu caller không gửi yêu cầu hủy hoặc API không tự động hủy.

Sau timeout, cần quyết định:

- Tiếp tục chờ.
- Gửi yêu cầu hủy.
- Trả trạng thái timeout nhưng để task tiếp tục dưới owner khác.
- Thực hiện fallback.

### 10.2. Deadline

Deadline là thời điểm tuyệt đối mà công việc cần hoàn tất hoặc không còn giá trị. Khi truyền deadline xuống các task con, chúng có thể tính thời gian còn lại và tránh mỗi tầng tự đặt timeout dài hơn tổng thời hạn.

Nếu mỗi tầng đặt timeout riêng mà không chia sẻ deadline, tổng thời gian có thể vượt xa kỳ vọng đầu-cuối.

### 10.3. Hết deadline có tự động hủy không?

Tùy runtime/API. Một số scope gắn deadline với cancellation và tự gửi yêu cầu hủy khi hết hạn; một số thao tác chỉ trả timeout cho bên chờ. Cần đọc hợp đồng cụ thể.

Ngay cả khi deadline kích hoạt cancellation, task vẫn cần thời gian để nhận tín hiệu và cleanup. Deadline không bảo đảm cưỡng chế kết thúc ngay tại thời điểm đó.

## 11. Cleanup và tính an toàn khi bị hủy

Task có thể đang giữ tệp, socket, khóa, buffer, transaction hoặc tài nguyên khác khi nhận yêu cầu hủy. Cleanup cần được thiết kế như một phần bình thường của luồng điều khiển.

### 11.1. Cleanup theo phạm vi sở hữu

Nguyên tắc:

- Tài nguyên được tạo ở đâu thì phải có owner chịu trách nhiệm đóng/giải phóng.
- Cleanup cần chạy cả khi thành công, lỗi hoặc hủy nếu hợp đồng yêu cầu.
- Không giải phóng tài nguyên dùng chung khi task khác vẫn đang sử dụng.
- Thao tác cleanup nên idempotent nếu có khả năng được gọi nhiều lần.

Mã giả:

~~~text
worker():
    resource = acquire_resource()
    try:
        perform_work(resource)
    finally:
        release_resource(resource)
~~~

Đây là mô hình khái niệm. Cách bảo đảm cleanup khi cancellation xảy ra phụ thuộc semantics của runtime và API.

### 11.2. Cleanup bất đồng bộ

Một số tài nguyên cần thao tác bất đồng bộ để đóng, flush hoặc gửi lệnh kết thúc. Khi đó, cancellation có thể xảy ra trong chính quá trình cleanup.

Cần quy định:

- Phần cleanup nào phải được hoàn tất.
- Có cho phép một khoảng cleanup không bị hủy hay không.
- Thời gian grace period tối đa.
- Cách xử lý nếu cleanup cũng thất bại.
- Có thể retry cleanup an toàn không.

### 11.3. Cancellation shielding

Một số runtime cho phép bảo vệ một đoạn cleanup quan trọng khỏi cancellation tạm thời. Cơ chế này có thể hữu ích để nhả khóa, đóng handle hoặc hoàn tất thao tác cần thiết để không làm hỏng trạng thái.

Không nên shield toàn bộ công việc hoặc chờ vô hạn. Nếu cleanup bị treo, scope cha có thể không bao giờ đóng. Nên dùng thời hạn cleanup và phương án xử lý khi hết grace period.

### 11.4. Không nuốt tín hiệu hủy

Nếu task bắt mọi lỗi rồi bỏ qua, nó có thể vô tình coi cancellation như lỗi thường và tiếp tục chạy. Cần phân biệt cancellation với lỗi nghiệp vụ/ lỗi hệ thống và tuân theo hợp đồng runtime để truyền tiếp hoặc hoàn tất trạng thái hủy.

## 12. Race giữa hoàn tất và hủy

Một task có thể hoàn tất gần như cùng lúc với lúc caller gửi yêu cầu hủy. Ví dụ, task đã ghi kết quả nhưng chưa công bố trạng thái hoàn tất; cancellation tới trong khoảng này.

Runtime cần quy tắc xác định outcome cuối cùng:

- Nếu hoàn tất đã thắng, yêu cầu hủy đến muộn có thể không thay đổi kết quả.
- Nếu cancellation đã được chấp nhận trước điểm hoàn tất, task có thể kết thúc là cancelled.
- Nếu side effect đã xảy ra, task có thể cần trả kết quả một phần hoặc trạng thái không xác định theo hợp đồng.

Không nên giả định mọi API đều ưu tiên cancellation hoặc completion giống nhau.

### 12.1. Chỉ có một kết quả terminal

Một task không nên vừa được báo thành công vừa được báo hủy như hai kết quả cuối độc lập. Runtime thường cần một phép chuyển trạng thái đồng bộ để outcome terminal được chốt một lần.

Mã giả khái niệm:

~~~text
try_complete(result):
    atomically:
        if state is Running:
            state = Completed
            store(result)
            return accepted
        else:
            return rejected

request_cancel():
    atomically:
        if state is Running:
            state = CancelRequested
            notify_task()
~~~

Đây chỉ là minh họa. Trạng thái thực tế và thứ tự cạnh tranh phụ thuộc API; không nên tự xây dựng giao thức trạng thái bằng biến thường nếu nhiều luồng cùng thao tác.

### 12.2. Hủy sau khi side effect đã xảy ra

Một task có thể đã gửi yêu cầu thanh toán, ghi dữ liệu hoặc phát thông điệp trước khi nhận hủy. Hủy phần tính toán còn lại không tự đảo ngược side effect đã hoàn tất.

Đối với công việc có side effect, cần:

- Idempotency key hoặc mã giao dịch.
- Ghi nhận trạng thái tiến trình.
- Transaction/commit boundary phù hợp.
- Compensation hoặc bước hoàn tác nghiệp vụ nếu có thể.
- Cách truy vấn trạng thái khi kết quả từ hệ thống bên ngoài không rõ ràng.

Cancellation không phải rollback tự động.

## 13. Kết quả một phần và tính nhất quán nghiệp vụ

Khi một nhóm task bị hủy hoặc một task thất bại, một số task khác có thể đã hoàn tất. Hệ thống phải quyết định có công bố kết quả một phần hay loại bỏ toàn bộ kết quả.

### 13.1. All-or-nothing

Nếu kết quả chỉ hợp lệ khi mọi bước thành công, scope có thể không công bố kết quả cho tới khi tất cả task hoàn tất. Khi có lỗi, cần rollback hoặc compensation cho side effect đã thực hiện nếu nghiệp vụ yêu cầu.

### 13.2. Best-effort/partial success

Nếu các phần độc lập, hệ thống có thể trả kết quả thành công một phần kèm danh sách lỗi. Ví dụ, trang tổng hợp có thể hiển thị dữ liệu từ hai nguồn thành công và đánh dấu nguồn thứ ba không khả dụng.

Phải biểu diễn rõ:

- Phần nào thành công.
- Phần nào thất bại.
- Phần nào bị hủy.
- Dữ liệu có thể thiếu hoặc cũ đến mức nào.

### 13.3. Giao dịch và compensation

Không phải mọi công việc đồng thời đều có thể nằm trong một transaction duy nhất. Với side effect phân tán, có thể cần saga hoặc các bước compensation. Một bước đã hoàn tất không tự bị đảo ngược chỉ vì task khác thất bại.

Thiết kế phải xác định ranh giới commit và cách phục hồi trước khi triển khai cancellation cho công việc có side effect.

## 14. Retry, cancellation và giới hạn tải

Retry có thể tăng khả năng phục hồi lỗi tạm thời, nhưng cũng có thể kéo dài công việc đã bị hủy hoặc khuếch đại tải khi hệ thống quá tải.

### 14.1. Cancellation phải dừng vòng retry

Trước khi bắt đầu lần thử tiếp theo, task cần kiểm tra:

- Yêu cầu hủy đã được gửi chưa?
- Deadline còn đủ thời gian không?
- Lỗi có thể retry không?
- Backoff có vượt deadline không?
- Hệ thống phụ thuộc có đang quá tải không?

### 14.2. Retry chỉ cho lỗi phù hợp

Không nên retry mọi lỗi. Lỗi cấu hình, quyền truy cập hoặc dữ liệu không hợp lệ thường không tự hết khi thử lại. Retry nên dành cho lỗi tạm thời theo hợp đồng dịch vụ.

### 14.3. Backoff và jitter

Exponential backoff cùng jitter giúp các client không đồng loạt retry theo cùng một nhịp. Cần giới hạn số lần thử và tổng thời gian, đồng thời truyền cancellation/deadline qua các lần retry.

Nếu một request đã bị hủy, không nên tiếp tục retry ở nền trừ khi công việc đã được chuyển ownership rõ ràng sang một hệ thống nền độc lập.

## 15. Hủy task trong queue, pool và khi shutdown

Task có thể đang nằm trong queue, đang chạy trên worker hoặc đang chờ một phụ thuộc. Cách hủy khác nhau theo trạng thái.

### 15.1. Task chưa bắt đầu

Nếu task còn trong queue, scheduler có thể loại bỏ hoặc đánh dấu cancelled để worker bỏ qua khi lấy ra. Cần bảo đảm task không bị dispatch đồng thời trong lúc hủy.

### 15.2. Task đang chạy

Task đang chạy thường cần cancellation signal và điểm kiểm tra. Scheduler có thể đánh dấu yêu cầu hủy, nhưng worker phải hợp tác để kết thúc an toàn.

### 15.3. Shutdown pool

Một trình tự shutdown thường gồm:

1. Ngừng nhận task mới.
2. Chọn chính sách drain queue hay hủy task đang chờ.
3. Gửi yêu cầu hủy tới task đang chạy nếu cần.
4. Đánh thức worker đang chờ.
5. Chờ worker kết thúc trong grace period.
6. Thu thập lỗi và kết quả cuối.
7. Đóng tài nguyên pool và phụ thuộc sau khi worker không còn sử dụng.

### 15.4. Graceful shutdown và forced shutdown

Graceful shutdown cho task cơ hội hoàn tất hoặc dừng hợp tác trong một thời hạn. Forced shutdown có thể kết thúc process/worker sau khi hết thời gian, nhưng phải tính đến dữ liệu chưa ghi và side effect chưa rõ trạng thái.

Nếu một task không thể dừng an toàn trong cùng process, cô lập nó ở process riêng có thể là ranh giới phục hồi tốt hơn.

## 16. Ví dụ tổng hợp: truy vấn ba nguồn dữ liệu

Một API cần lấy thông tin từ ba dịch vụ A, B và C rồi tổng hợp. Giả sử chính sách là cần cả ba nguồn; nếu một nguồn lỗi nghiêm trọng hoặc người dùng hủy, các task còn lại được yêu cầu dừng.

Mã giả:

~~~text
handle_request(request):
    scope = create_task_scope(deadline = request.deadline)

    task_a = scope.start(fetch_source_A)
    task_b = scope.start(fetch_source_B)
    task_c = scope.start(fetch_source_C)

    try:
        outcomes = scope.wait_all()
        if any outcome is failure:
            return report_failure(outcomes)

        return combine(
            outcomes[A],
            outcomes[B],
            outcomes[C]
        )
    catch cancellation:
        scope.request_cancel_children()
        scope.wait_for_cleanup(grace_period)
        return cancelled_response()
    finally:
        scope.close()
~~~

Đây là mã giả mô tả ownership và chính sách, không phải API cụ thể. Một triển khai đúng cần xác định:

- wait_all có fail-fast hay đợi mọi task.
- Lỗi đầu tiên có hủy các task còn lại không.
- Timeout có tự gửi cancellation hay chỉ kết thúc thao tác chờ.
- Các thao tác HTTP có hỗ trợ hủy và đóng kết nối không.
- Task đã gửi side effect có thể trả trạng thái không xác định hay không.
- Scope có chờ cleanup trước khi trả response không.

### 16.1. Nếu chỉ cần nguồn trả lời đầu tiên

Nếu A, B và C là các bản sao tương đương, ứng dụng có thể dùng race để chọn kết quả hợp lệ đầu tiên. Sau khi chọn:

1. Ghi nhận nguồn thắng.
2. Yêu cầu hủy các request còn lại.
3. Chờ các task thua cleanup hoặc kết thúc trong giới hạn.
4. Theo dõi task không phản hồi và không để chúng giữ tài nguyên vô hạn.

Race chỉ an toàn nếu kết quả từ các nguồn thực sự thay thế được nhau và side effect của các request không tạo ra tác động không mong muốn.

## 17. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Gọi cancel là task dừng ngay.” | Thường đó là yêu cầu; task cần nhận biết và hợp tác. |
| “Timeout của join tự hủy task.” | Timeout có thể chỉ kết thúc thao tác chờ; semantics phụ thuộc API. |
| “Hủy task cha tự động hủy mọi task con trong mọi runtime.” | Lan truyền hủy phụ thuộc ownership và cấu trúc scope. |
| “Một child lỗi thì mọi child khác phải dừng.” | Fail-fast, collect-all và supervisor là các chính sách khác nhau. |
| “Wait-any trả về nghĩa là đã có kết quả thành công.” | Task hoàn tất đầu tiên có thể thất bại hoặc bị hủy. |
| “Race xong có thể bỏ mặc các task thua.” | Task thua có thể tiếp tục dùng CPU, kết nối và tài nguyên. |
| “Cleanup luôn chạy xong dù task bị hủy.” | Cleanup phụ thuộc điểm hủy và semantics runtime; cần thiết kế và kiểm thử. |
| “Hủy có nghĩa rollback.” | Side effect đã xảy ra cần transaction, idempotency hoặc compensation riêng. |
| “Bắt mọi lỗi rồi bỏ qua giúp task ổn định.” | Có thể nuốt cancellation hoặc lỗi quan trọng và làm task tiếp tục ngoài ý muốn. |
| “Detached task không cần owner.” | Task detached vẫn cần nơi quản lý lỗi, retry, tài nguyên và shutdown. |
| “GC sẽ đóng socket ngay khi task bị hủy.” | Vòng đời bộ nhớ và tài nguyên hệ điều hành cần được quản lý riêng. |
| “Retry sẽ tự dừng khi request không còn cần.” | Retry phải kiểm tra cancellation và deadline rõ ràng. |

## 18. Ghi nhớ và áp dụng

Khi thiết kế nhóm công việc đồng thời, hãy trả lời sáu câu hỏi:

1. **Ai sở hữu task?** Task thuộc request, scope, worker pool hay service nền?
2. **Hủy được gửi và nhận thế nào?** Có token, event, cancellation point và cách đánh thức thao tác đang chờ không?
3. **Hủy lan theo hướng nào?** Parent-to-child, child failure-to-siblings hay có supervisor độc lập?
4. **Chờ và nhận lỗi ra sao?** Join, wait-all, wait-any, race, fail-fast hay collect-all?
5. **Cleanup và side effect được bảo vệ thế nào?** Có owner, idempotency, transaction, compensation và grace period không?
6. **Khi nào công việc thực sự kết thúc?** Task đã terminal, các task con đã dừng và tài nguyên đã được xử lý chưa?

**Cancellation** là một phần của giao thức vòng đời công việc, không chỉ là một lời gọi API. Hệ thống cần phân biệt yêu cầu hủy với trạng thái đã dừng, xác định cách lan truyền giữa task liên quan, chờ kết quả/lỗi và hoàn tất cleanup. Với công việc có side effect, hủy cũng cần phối hợp với transaction, idempotency hoặc compensation.

Trong **RUNTIME_FUNDAMENTALS**, quản lý task đồng thời đáng tin cậy nghĩa là mỗi công việc có owner, có đường kết thúc rõ ràng và có nơi nhận kết quả hoặc lỗi. Structured concurrency, cancellation hợp tác, deadline, wait policy và cleanup giúp tránh task mồ côi, worker bị giữ vô hạn và tài nguyên bị bỏ quên — độc lập với ngôn ngữ lập trình.
