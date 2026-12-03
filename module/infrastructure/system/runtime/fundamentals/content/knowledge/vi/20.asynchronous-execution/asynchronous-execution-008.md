# Hủy, timeout và các cuộc đua giữa hoàn thành với hủy

## 1. Vì sao hủy một tác vụ bất đồng bộ không đơn giản?

Một thao tác bất đồng bộ có thể bắt đầu ở một luồng, chờ I/O trong khi worker khác làm việc, rồi hoàn tất qua callback hoặc continuation. Trong khoảng thời gian đó, người gọi có thể không còn cần kết quả, yêu cầu có thể vượt quá thời hạn, hoặc một tác vụ cha có thể bị hủy. Nhưng thao tác vẫn có thể đang chạy, đang chờ hệ thống, hoặc đã hoàn thành ở một nơi mà caller chưa nhận được thông báo.

**Cancellation (hủy)** là giao thức yêu cầu một công việc dừng hoặc không tiếp tục thực hiện phần việc còn lại. **Timeout (hết thời gian chờ)** là việc một giới hạn thời gian đã bị vượt qua. **Completion (hoàn thành)** là thời điểm tác vụ tạo ra kết quả cuối cùng theo hợp đồng của nó. Ba sự kiện này có thể xảy ra gần như đồng thời và tạo ra các cuộc đua.

Một yêu cầu hủy không nhất thiết dừng tác vụ ngay lập tức. Tác vụ có thể chỉ quan sát yêu cầu tại cancellation point tiếp theo, cần thời gian cleanup, hoặc đã thực hiện một hiệu ứng bên ngoài không thể đảo ngược. Tương tự, timeout của thao tác chờ kết quả không nhất thiết đồng nghĩa công việc nền đã dừng.

Bài thuộc chương **Bất đồng bộ** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho thread, task, coroutine, future, I/O bất đồng bộ, dịch vụ và hệ thống phân tán; chi tiết API phụ thuộc nền tảng.

Sau bài này, người học có thể:

- Phân biệt yêu cầu hủy, trạng thái đã hủy, timeout và deadline.
- Mô tả vòng đời của tác vụ có thể bị hủy.
- Phân tích cuộc đua giữa completion và cancellation.
- Xác định điểm quyết định kết quả (linearization/commit point).
- Thiết kế cleanup an toàn, idempotent và chạy trên mọi đường thoát.
- Hiểu cancellation propagation, cancellation token và structured concurrency.
- Phân biệt timeout của caller với timeout thực sự của operation.
- Xử lý kết quả đến muộn, side effect một phần và hủy từ xa.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Cancellation request** | Yêu cầu tác vụ dừng hoặc ngừng phần việc còn lại. |
| **Cancellation observed** | Tác vụ đã kiểm tra và nhận biết yêu cầu hủy. |
| **Cancelled** | Tác vụ đã kết thúc theo trạng thái hủy và hoàn tất cleanup cần thiết theo hợp đồng. |
| **Timeout** | Một khoảng thời gian chờ hoặc thời hạn đã hết. |
| **Deadline** | Thời điểm tuyệt đối mà công việc cần hoàn tất hoặc không còn được xem là hữu ích. |
| **Completion** | Tác vụ đã chốt một kết quả cuối cùng: thành công, lỗi hoặc trạng thái kết thúc khác. |
| **Abort/force stop** | Cơ chế dừng cưỡng bức; có thể bỏ qua cleanup và để lại trạng thái không nhất quán. |

Cancellation thường là một giao thức hợp tác giữa caller, runtime và operation. Caller báo ý định; operation quyết định thời điểm an toàn để dừng và trả kết quả hủy. Một số API có thể yêu cầu hủy I/O ở tầng hệ điều hành, nhưng thao tác đó vẫn có semantics riêng.

**Cancelled không chỉ có nghĩa là caller đã gọi hàm cancel.** Cần phân biệt thời điểm gửi yêu cầu với thời điểm operation thực sự dừng và hoàn tất cleanup.

## 3. Vòng đời của một tác vụ có thể bị hủy

Một state machine khái niệm có thể gồm:

- **Created:** tác vụ đã được tạo nhưng chưa chạy.
- **Running:** tác vụ đang thực hiện hoặc đang chờ một bước bất đồng bộ.
- **CancelRequested:** có yêu cầu hủy nhưng tác vụ chưa kết thúc.
- **Completing:** tác vụ đang chốt kết quả hoặc cleanup.
- **Completed:** tác vụ đã kết thúc thành công.
- **Failed:** tác vụ kết thúc do lỗi.
- **Cancelled:** tác vụ kết thúc theo giao thức hủy.
- **TimedOut:** deadline/timeout được chọn làm kết quả cuối theo hợp đồng.

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Running: bắt đầu
    Created --> Cancelled: hủy trước khi chạy
    Running --> CancelRequested: nhận yêu cầu hủy
    Running --> Completing: công việc xong
    CancelRequested --> Completing: tới cancellation point
    Completing --> Completed: chốt thành công
    Completing --> Failed: chốt lỗi
    Completing --> Cancelled: cleanup xong sau hủy
    Running --> TimedOut: timeout là kết quả cuối
    CancelRequested --> TimedOut: chính sách chọn timeout
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
    TimedOut --> [*]
~~~

Đây là mô hình khái niệm; runtime có thể dùng ít hoặc nhiều trạng thái hơn. Một số hệ thống xem timeout là nguyên nhân tạo cancellation request, sau đó trạng thái cuối là Cancelled. Hệ thống khác biểu diễn TimedOut như một kết quả riêng.

Điểm cần giữ rõ là **CancelRequested và Cancelled không giống nhau**. Trong trạng thái đầu, tác vụ vẫn có thể đang giữ tài nguyên hoặc hoàn tất công việc cleanup.

## 4. Cancellation là yêu cầu hợp tác

Nhiều runtime dùng **cooperative cancellation**: caller phát tín hiệu, còn operation tự kiểm tra tín hiệu tại những điểm an toàn. Tác vụ có thể kiểm tra trước khi bắt đầu bước mới, sau khi một I/O hoàn tất, giữa các chunk hoặc trước khi commit kết quả.

~~~text
while còn dữ liệu:
    nếu cancellation_requested:
        cleanup phần đang sở hữu
        trả trạng thái cancelled

    xử lý một chunk

nếu cancellation_requested:
    cleanup
    trả cancelled

commit kết quả
trả success
~~~

Ưu điểm của cooperative cancellation là operation có thể dừng tại điểm mà trạng thái nội bộ còn nhất quán và có thể giải phóng tài nguyên đúng cách. Đổi lại, nếu tác vụ không kiểm tra tín hiệu trong thời gian dài hoặc đang ở một lời gọi không thể hủy, thời gian phản hồi hủy có thể kéo dài.

### 4.1. Cancellation point

**Cancellation point** là điểm mà operation kiểm tra yêu cầu hủy hoặc một API có thể trả về do hủy. Những điểm thường phù hợp:

- Trước khi bắt đầu một bước tốn kém.
- Giữa các chunk dữ liệu.
- Sau khi chờ I/O hoặc sự kiện.
- Trước khi cập nhật trạng thái cuối.
- Trước khi thực hiện side effect mới.
- Khi thoát khỏi một phạm vi có cleanup.

Không nên kiểm tra cancellation ở giữa một cập nhật nhiều trường nếu dừng tại đó làm invariant bị phá vỡ. Hãy hoàn tất hoặc rollback bước nguyên tử logic trước, rồi mới xử lý yêu cầu hủy.

### 4.2. Hủy cưỡng bức có rủi ro

Force stop có thể dừng luồng ở một điểm tùy ý, kể cả khi luồng đang giữ mutex, cập nhật cấu trúc dữ liệu hoặc sở hữu tài nguyên. Điều này có thể để lại lock không được nhả, transaction dở dang hoặc dữ liệu không nhất quán.

Vì vậy, hủy hợp tác thường an toàn hơn cho operation có trạng thái. Cơ chế dừng cưỡng bức chỉ phù hợp khi runtime/OS có thể cô lập tài nguyên và phục hồi trạng thái theo một hợp đồng cụ thể.

## 5. Cancellation token và tín hiệu hủy

Một **cancellation token** là đối tượng hoặc handle cho phép operation kiểm tra xem có yêu cầu hủy hay không. Caller giữ nguồn phát tín hiệu (source/controller); operation nhận token để quan sát.

Một token thường có các đặc tính:

- Trạng thái hủy có thể được đặt từ một luồng khác.
- Tín hiệu thường là sticky/monotonic: sau khi đã yêu cầu hủy, nó không quay lại trạng thái chưa hủy.
- Nhiều operation có thể cùng quan sát một token.
- Có thể đăng ký callback hoặc được đánh thức khi token bị hủy.
- Có thể mang lý do hủy hoặc thông tin liên quan nếu API hỗ trợ.

~~~mermaid
flowchart TD
    A["Caller / controller"]
    B["Cancellation source"]
    C["Token"]
    D["Operation A"]
    E["Operation B"]
    F["Operation C"]
    A --> B --> C
    C --> D
    C --> E
    C --> F
~~~

Token không tự dừng mọi hoạt động. Operation phải truyền token tới API con hỗ trợ cancellation, đăng ký callback hoặc chủ động kiểm tra tại cancellation point.

### 5.1. Một nguồn hủy, nhiều người quan sát

Một token có thể được chia sẻ cho nhiều tác vụ con. Khi nguồn phát tín hiệu, các tác vụ con đều có thể nhận biết yêu cầu. Nhưng mỗi tác vụ có thể dừng ở thời điểm khác nhau vì đang ở trạng thái khác nhau: một tác vụ đang chờ mạng có thể phản hồi nhanh, tác vụ khác đang cleanup dữ liệu có thể cần thêm thời gian.

### 5.2. Callback hủy phải an toàn

Callback được gọi khi token bị hủy có thể chạy đồng thời với operation hoặc caller. Callback nên ngắn, tránh chặn lâu và không giả định có thể gọi lại mọi API của operation. Nếu callback đăng ký nhiều lần hoặc cancellation có thể được phát ra từ nhiều nguồn, cần bảo đảm callback không giải phóng cùng tài nguyên hai lần.

## 6. Timeout, deadline và thời gian chờ

Timeout và deadline thường bị dùng thay thế nhau, nhưng chúng biểu đạt hai điều khác nhau:

- **Timeout duration:** khoảng thời gian tối đa cho một lần chờ hoặc một thao tác, ví dụ 2 giây.
- **Deadline:** mốc thời gian tuyệt đối mà công việc cần hoàn tất, ví dụ trước thời điểm T.

Một timeout mới có thể được tính cho mỗi bước; deadline chung được truyền qua các bước để tổng thời gian không vượt quá ngân sách ban đầu.

### 6.1. Timeout của caller không nhất thiết dừng operation

Ví dụ, caller chờ một future tối đa 2 giây. Hết 2 giây, thao tác chờ của caller có thể trả về timeout, nhưng operation nền vẫn tiếp tục chạy nếu không có cancellation được truyền tới nó.

~~~text
caller:
    result = wait(operation, timeout = 2s)
    nếu timeout:
        trả lỗi timeout cho người gọi

operation:
    vẫn có thể tiếp tục xử lý
    và hoàn tất sau đó
~~~

Đây là khác biệt rất quan trọng. Một API timeout có thể chỉ giới hạn thời gian chờ kết quả, không đảm bảo dừng công việc nền. Nếu muốn operation dừng, phải dùng cơ chế cancellation và kiểm tra semantics của API.

### 6.2. Timeout ở tầng operation

Một operation có thể tự theo dõi thời hạn và dừng khi hết ngân sách. Khi timeout xảy ra, nó có thể:

1. Đánh dấu timeout.
2. Yêu cầu hủy các thao tác con.
3. Chờ hoặc thực hiện cleanup cần thiết.
4. Chốt kết quả TimedOut theo hợp đồng.

Ngay cả ở mô hình này, operation có thể không dừng tức thời nếu một API con không hỗ trợ hủy hoặc đang thực hiện side effect không thể đảo ngược.

## 7. Dùng deadline thay vì cộng dồn timeout mới

Giả sử một yêu cầu đi qua ba bước: gọi dịch vụ A, xử lý dữ liệu, rồi ghi vào dịch vụ B. Nếu mỗi bước được cấp timeout 2 giây độc lập, tổng thời gian có thể lên tới 6 giây hoặc hơn do cleanup và overhead.

Nếu yêu cầu có deadline chung, mỗi bước cần tính thời gian còn lại:

\[
remaining = deadline - now
\]

~~~text
deadline = monotonic_now() + total_budget

cho mỗi bước:
    remaining = deadline - monotonic_now()
    nếu remaining <= 0:
        xử lý timeout
    thực hiện bước với timeout tối đa remaining
~~~

Đồng hồ monotonic phù hợp để đo thời lượng vì không bị nhảy lùi/tiến do đồng bộ giờ hệ thống hoặc thay đổi múi giờ. Thời gian wall-clock có thể cần cho timestamp nghiệp vụ, nhưng không nên dùng tùy tiện để tính elapsed time.

### 7.1. Timeout từng bước và deadline tổng

Một bước có thể có giới hạn riêng ngắn hơn deadline tổng. Khi đó, timeout bước có thể được xử lý theo chính sách retry/fallback, nhưng vẫn phải bảo đảm tổng yêu cầu không vượt deadline.

Không nên reset deadline ở mỗi lần retry nếu mục tiêu là giới hạn thời gian end-to-end. Nếu reset, một yêu cầu lỗi có thể retry mãi và giữ tài nguyên vượt ngân sách dự kiến.

## 8. Cuộc đua giữa completion và cancellation

Một cuộc đua phổ biến:

- Operation gần hoàn tất và chuẩn bị công bố kết quả.
- Caller gửi cancellation request gần như cùng thời điểm.
- Hai phía cạnh tranh để quyết định trạng thái cuối.

Nếu không có quy tắc phân xử, có thể xảy ra các lỗi:

- Caller nhận Cancelled nhưng kết quả thành công vẫn được công bố.
- Promise/future bị settle hai lần.
- Cleanup chạy hai lần.
- Kết quả đến muộn ghi đè trạng thái timeout.
- Side effect đã commit nhưng caller tưởng operation chưa thực hiện.

~~~mermaid
sequenceDiagram
    participant O as Operation
    participant S as Trạng thái dùng chung
    participant C as Caller
    O->>S: Chuẩn bị chốt success
    C->>S: Gửi cancellation request
    Note over O,C: Hai sự kiện xảy ra gần như đồng thời
    S-->>O: Kết quả phân xử trạng thái
    S-->>C: Kết quả phân xử trạng thái
    O->>O: Hoàn tất cleanup phù hợp
~~~

Không thể giải quyết cuộc đua chỉ bằng cách kiểm tra token ở đầu hàm. Cancellation có thể đến sau lần kiểm tra cuối nhưng trước khi kết quả được chốt. Cần một điểm phân xử rõ ràng.

## 9. Linearization point: điểm quyết định kết quả cuối

**Linearization point** là thời điểm logic mà một thao tác cạnh tranh được xem như đã xảy ra nguyên tử. Với completion và cancellation, hệ thống cần một quy tắc xác định bên nào thắng.

Một cách triển khai khái niệm là dùng trạng thái atomic:

~~~text
state = Pending

completion:
    nếu compare_exchange(state, Pending, Completed) thành công:
        công bố kết quả
    ngược lại:
        xử lý như completion đến muộn

cancellation:
    nếu compare_exchange(state, Pending, CancelRequested) thành công:
        yêu cầu operation cleanup và dừng
    ngược lại:
        completion hoặc trạng thái khác đã thắng
~~~

Mã giả chỉ minh họa một cách phân xử. Thực tế có thể cần trạng thái trung gian, khóa, promise state hoặc giao thức khác để không công bố Completed trước khi dữ liệu kết quả sẵn sàng.

### 9.1. Completion thắng

Nếu completion chuyển trạng thái từ Pending sang Completed trước:

- Kết quả thành công là kết quả cuối.
- Cancellation đến sau có thể được báo là quá muộn hoặc không còn tác dụng.
- Caller không nên nhận Cancelled cho một operation đã commit thành công theo điểm quyết định đã định.

### 9.2. Cancellation thắng

Nếu cancellation giành được trạng thái trước:

- Operation không được công bố success như thể chưa có hủy.
- Nó đi tới cancellation point và cleanup.
- Kết quả đến muộn phải được bỏ qua hoặc xử lý riêng.
- Nếu side effect đã xảy ra, cần báo đúng trạng thái thực tế hoặc thực hiện compensation theo hợp đồng.

### 9.3. Không phải mọi API đều chọn cùng chính sách

Một số API coi cancellation chỉ là yêu cầu và vẫn cho phép operation trả về success nếu hoàn tất trước khi quan sát yêu cầu. API khác phân xử tại promise/future state. Một số API timeout chỉ kết thúc việc chờ của caller. Vì vậy, cần đọc hợp đồng cụ thể thay vì giả định cancellation luôn thắng hoặc completion luôn thắng.

## 10. Exactly-once settlement và xử lý kết quả đến muộn

Một future/promise thường chỉ được chuyển sang trạng thái terminal một lần. Những lần thử set success, failure hoặc cancelled sau đó phải bị từ chối, bỏ qua hoặc xử lý theo quy tắc API.

**Exactly-once settlement** là bảo đảm một kết quả cuối cùng được công bố đúng một lần ở abstraction đó. Nó không có nghĩa side effect bên ngoài chỉ xảy ra đúng một lần. Một yêu cầu mạng có thể đã được server xử lý dù client timeout và retry.

### 10.1. Late completion

Khi caller timeout hoặc cancellation thắng, operation nền có thể vẫn hoàn tất sau đó. Hệ thống cần:

- Không ghi đè kết quả terminal đã công bố.
- Giải phóng buffer/handle mà kết quả muộn sở hữu.
- Không gọi callback completion lần thứ hai nếu hợp đồng cấm.
- Ghi nhận late completion để chẩn đoán.
- Xử lý side effect đã xảy ra theo giao thức nghiệp vụ.

~~~text
on_completion(result):
    nếu state chuyển Pending -> Completed thành công:
        publish(result)
    ngược lại:
        không publish lần hai
        cleanup tài nguyên của result nếu cần
        ghi nhận late completion
~~~

Một lỗi thường gặp là chỉ bỏ qua kết quả muộn mà quên giải phóng tài nguyên được tạo trong quá trình hoàn tất.

## 11. Cleanup khi bị hủy

Cancellation thường yêu cầu operation giải phóng tài nguyên đã nhận:

- Buffer và vùng nhớ tạm.
- File/socket/handle.
- Mutex hoặc semaphore đã acquire.
- Registration callback hoặc subscription.
- Timer và task con.
- Temporary file hoặc transaction chưa commit.

Cleanup phải chạy khi operation còn đủ trạng thái để thực hiện và theo thứ tự ngược với phụ thuộc tài nguyên. Ví dụ, dừng callback có thể truy cập buffer trước khi release buffer.

### 11.1. Cleanup không được phụ thuộc duy nhất vào đường success

~~~text
resource = acquire()
try:
    thực hiện các bước bất đồng bộ
finally:
    release(resource)
~~~

Đây là mẫu khái niệm. Với async cleanup, phần cleanup có thể cần await hoặc chờ một thao tác đóng hoàn tất. Runtime và API phải hỗ trợ việc đó; nếu cleanup bị bỏ qua khi task bị hủy, tài nguyên có thể rò rỉ.

### 11.2. Cleanup có thể mất thời gian

Một thao tác hủy có thể trả về ngay sau khi ghi nhận yêu cầu, trong khi operation vẫn đang đóng socket hoặc chờ worker kết thúc. Nếu caller cần bảo đảm không còn tài nguyên nào được sử dụng, cần một bước join/wait-for-cancellation-completion theo hợp đồng.

Đừng đánh đồng “đã gửi cancel” với “đã dừng hoàn toàn”. Điều này đặc biệt quan trọng trước khi tái sử dụng buffer, xóa tệp tạm hoặc giải phóng object mà tác vụ con còn tham chiếu.

## 12. Cleanup phải idempotent

Cancellation có thể được yêu cầu nhiều lần: caller timeout, parent bị hủy và người dùng bấm cancel gần nhau. Một callback cũng có thể được kích hoạt qua nhiều đường. Vì vậy cleanup nên **idempotent**: gọi lặp không tạo ra tác dụng phụ sai.

Ví dụ khái niệm:

~~~text
cleanup():
    nếu resource_state == Released:
        return

    resource_state = Releasing
    đóng resource
    resource_state = Released
~~~

Trong môi trường đa luồng, kiểm tra và đổi trạng thái cần được bảo vệ bằng atomic hoặc lock phù hợp. Nếu hai luồng cùng thấy trạng thái chưa release rồi cùng đóng tài nguyên, cleanup vẫn có thể chạy hai lần.

Idempotency không có nghĩa bỏ qua lỗi cleanup. Nếu đóng tài nguyên thất bại, hệ thống cần quyết định retry, ghi log hoặc chuyển trạng thái lỗi theo hợp đồng.

## 13. Cancellation propagation: truyền yêu cầu hủy xuống tác vụ con

Một tác vụ có thể tạo nhiều thao tác con: gọi mạng, đọc tệp, xử lý chunk hoặc chờ queue. Khi tác vụ cha bị hủy, các tác vụ con có thể cần nhận cancellation để không tiếp tục làm việc vô ích.

~~~mermaid
flowchart TD
    P["Task cha"]
    A["Task con: gọi dịch vụ"]
    B["Task con: đọc dữ liệu"]
    C["Task con: xử lý"]
    P --> A
    P --> B
    P --> C
    X["Cancel từ caller"]
    X --> P
    P -.->|"propagate cancel"| A
    P -.->|"propagate cancel"| B
    P -.->|"propagate cancel"| C
~~~

Propagation cần quy tắc rõ:

- Hủy cha có hủy tất cả con không?
- Một task con lỗi có hủy anh em không?
- Có task con nào được phép tiếp tục nền sau khi cha kết thúc không?
- Cha có chờ con cleanup xong trước khi trả kết quả không?
- Cancellation có mang theo reason/deadline không?

Không nên để task con chạy mồ côi ngoài ý muốn. Nếu một tác vụ cần tiếp tục độc lập, ownership và lifetime của nó phải được chuyển sang một scope/manager khác rõ ràng.

## 14. Structured concurrency và phạm vi tác vụ

**Structured concurrency** tổ chức tác vụ con theo phạm vi vòng đời của tác vụ cha. Một scope tạo task con sẽ quản lý việc chờ, lỗi và cancellation của chúng. Khi scope kết thúc, các task con cần được hoàn tất hoặc hủy theo chính sách đã định.

~~~mermaid
flowchart TD
    A["Bắt đầu task scope"]
    B["Tạo task con A"]
    C["Tạo task con B"]
    D["Task cha hoàn tất / lỗi / bị hủy"]
    E["Áp dụng chính sách cho task con"]
    F["Chờ task con cleanup/kết thúc"]
    G["Đóng scope"]
    A --> B
    A --> C
    B --> D
    C --> D
    D --> E --> F --> G
~~~

Structured concurrency giúp nhìn thấy task ownership và tránh tác vụ con sống lâu hơn tài nguyên mà cha cung cấp. Tuy nhiên, chính sách cụ thể có thể khác: fail-fast, supervisor, collect-all hoặc cho phép một số child độc lập tiếp tục.

### 14.1. Parent cancellation và child failure

Khi parent bị hủy, thường cần truyền cancellation tới child. Khi một child thất bại, scope có thể hủy sibling để tránh tiếp tục công việc không còn ý nghĩa. Một supervisor scope có thể chọn giữ các child khác chạy và thu thập lỗi riêng.

Điều quan trọng là chính sách phải rõ ràng và nhất quán. Nếu child bị hủy nhưng parent không chờ cleanup, tài nguyên dùng chung có thể bị release quá sớm.

## 15. Cancellation shielding và vùng không thể hủy giữa chừng

Một số thao tác cần hoàn tất một đoạn ngắn để giữ invariant, ngay cả khi cancellation đã được yêu cầu. **Cancellation shielding** hoặc vùng không thể hủy tạm thời cho phép operation trì hoãn việc phản hồi hủy trong phạm vi được kiểm soát.

Ví dụ, sau khi ghi một phần transaction log, operation có thể cần hoàn tất commit/rollback metadata trước khi dừng. Nếu hủy giữa hai thao tác làm trạng thái không thể phục hồi, cần bảo vệ đoạn chuyển trạng thái.

~~~text
kiểm tra cancellation

enter cancellation-shielded section
    hoàn tất cập nhật invariant
    ghi trạng thái commit/rollback
leave shielded section

nếu cancellation đang chờ:
    xử lý cancellation
~~~

Shield phải ngắn và có giới hạn. Nếu che chắn toàn bộ tác vụ, cancellation có thể không bao giờ phản hồi. Nó cũng không nên dùng để che giấu thao tác I/O dài hoặc công việc có thể được chia thành điểm dừng an toàn.

## 16. Cancellation và trạng thái một phần

Một operation có thể bị hủy sau khi đã thực hiện một phần công việc:

- Đã đọc một phần tệp.
- Đã gửi một số chunk lên dịch vụ.
- Đã ghi một phần kết quả.
- Đã cập nhật một số bản ghi.
- Đã tiêu thụ một message khỏi queue.

Hủy không tự động đưa hệ thống trở về trạng thái trước khi bắt đầu. Operation cần xác định trạng thái một phần có thể giữ lại, cần rollback hay cần tiếp tục ở lần retry sau.

### 16.1. Ba chính sách phổ biến

| Chính sách | Hành vi | Trường hợp phù hợp |
| --- | --- | --- |
| **Rollback** | Hoàn tác phần thay đổi chưa commit. | Transaction có khả năng rollback và hiệu ứng còn nằm trong phạm vi kiểm soát. |
| **Compensation** | Thực hiện thao tác bù để giảm/đảo hiệu ứng đã commit một phần. | Workflow nhiều dịch vụ không có transaction nguyên tử chung. |
| **Resume/checkpoint** | Lưu tiến độ và tiếp tục từ điểm đã hoàn tất. | Tác vụ dài, dữ liệu lớn hoặc xử lý theo chunk. |

Không phải side effect nào cũng đảo ngược được. Email đã gửi, thông báo đã phát hoặc lệnh thiết bị đã thực thi có thể không thể thu hồi. Hợp đồng operation phải mô tả kết quả một phần và khả năng retry.

## 17. Hủy I/O bất đồng bộ

I/O bất đồng bộ thường có vòng đời riêng:

1. Đăng ký/yêu cầu I/O.
2. Hệ thống nhận yêu cầu và trả handle hoặc operation ID.
3. Operation đang pending.
4. Caller có thể yêu cầu cancel.
5. Hệ thống có thể báo cancel accepted, cancel failed, completion hoặc trạng thái khác.
6. Completion notification có thể vẫn đến sau yêu cầu hủy tùy API.

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant R as Runtime / OS
    participant D as Thiết bị / dịch vụ
    A->>R: Submit I/O
    R->>D: Bắt đầu operation
    A->>R: Request cancel
    R->>D: Thử hủy theo khả năng
    D-->>R: Completion / cancel result
    R-->>A: Completion notification
    A->>A: Phân xử kết quả và cleanup
~~~

Không phải mọi thiết bị hoặc dịch vụ đều có thể hủy thao tác đã gửi. API có thể chỉ ngăn callback, chỉ hủy phần chưa bắt đầu, hoặc báo kết quả hoàn tất dù cancel đã được yêu cầu. Caller phải đọc semantics và tiếp tục xử lý completion notification nếu hợp đồng yêu cầu.

### 17.1. Không giải phóng buffer quá sớm

Nếu I/O system vẫn có thể đọc/ghi buffer, caller không được release hoặc tái sử dụng buffer ngay sau khi gửi cancel request. Cần chờ xác nhận operation đã kết thúc hoặc API bảo đảm buffer không còn được tham chiếu.

Đây là một nguyên tắc lifetime quan trọng: cancellation request không tự chứng minh thiết bị/runtime đã ngừng sử dụng vùng nhớ.

## 18. Hủy từ xa trong hệ thống phân tán

Khi client gửi yêu cầu tới server, client timeout không có nghĩa server đã dừng. Có thể:

- Request chưa tới server.
- Server đã nhận nhưng chưa bắt đầu xử lý.
- Server đang xử lý và chưa quan sát cancel.
- Server đã commit side effect nhưng response bị mất.
- Server đã hoàn tất nhưng client không nhận được phản hồi.

Vì mạng có độ trễ và lỗi, cancellation từ xa thường là **best effort**. Client có thể gửi cancel message hoặc gọi endpoint hủy theo operation ID, nhưng vẫn cần truy vấn trạng thái hoặc dùng idempotency để xử lý kết quả không chắc chắn.

### 18.1. Operation ID và idempotency key

Một giao thức có thể cấp operation ID để client tham chiếu tới công việc đã submit. Cancel request mang operation ID đó; server kiểm tra trạng thái và quyết định có thể hủy hay đã quá muộn.

Idempotency key giúp server nhận biết các lần retry cùng một yêu cầu logic, tránh lặp side effect khi client không biết request trước đã được xử lý hay chưa. Key cần có phạm vi và thời gian lưu phù hợp.

### 18.2. Cancel accepted không đồng nghĩa rollback

Server trả về “cancel accepted” có thể chỉ có nghĩa yêu cầu hủy đã được ghi nhận. Nó không nhất thiết chứng minh mọi worker đã dừng hoặc side effect đã được hoàn tác. Giao thức nên phân biệt:

- Cancel request received.
- Cancellation initiated.
- Operation stopped.
- Cleanup completed.
- Side effects committed/compensated.

## 19. Timeout và retry

Retry sau timeout có thể hữu ích cho lỗi tạm thời, nhưng nếu operation cũ vẫn chạy, retry có thể làm cùng một công việc được thực hiện hai lần.

Ví dụ:

1. Client gửi lệnh tạo giao dịch.
2. Server xử lý và commit.
3. Response bị trễ hoặc mất.
4. Client timeout và gửi lại.
5. Nếu không có idempotency, giao dịch có thể bị tạo hai lần.

Trước khi retry, cần biết timeout có nghĩa là:

- Operation chắc chắn chưa bắt đầu.
- Operation đã bị hủy hoàn toàn.
- Operation có thể vẫn đang chạy.
- Kết quả không xác định vì response mất.

Nếu không thể biết chắc, hãy dùng operation ID, idempotency key, truy vấn trạng thái hoặc compensation. Không nên xem timeout như bằng chứng operation thất bại.

### 19.1. Retry budget và exponential backoff

Retry nên có giới hạn về số lần hoặc deadline tổng. Backoff tăng dần và jitter giúp tránh nhiều client retry đồng loạt sau một sự cố.

~~~text
deadline = monotonic_now() + total_budget
attempt = 0

while còn ngân sách và attempt < max_attempts:
    remaining = deadline - monotonic_now()
    nếu remaining <= 0:
        dừng retry

    thử operation với ngân sách còn lại
    nếu thành công:
        trả kết quả

    nếu lỗi không retry được:
        trả lỗi

    chờ backoff(attempt) + jitter
    attempt += 1
~~~

Cancellation phải được kiểm tra trong cả thời gian backoff. Nếu caller đã hủy, không nên tiếp tục chờ rồi gửi retry mới.

## 20. Race giữa timeout, cancel và completion

Có thể có ba sự kiện cạnh tranh:

- Deadline hết.
- Caller gửi cancellation.
- Operation hoàn tất.

Một hệ thống cần quy tắc ưu tiên và điểm phân xử. Ví dụ, nếu operation commit trước deadline thì success; nếu deadline được ghi nhận trước commit thì timeout; nếu caller cancel trước khi commit thì cancelled. Nhưng thứ tự này phải được định nghĩa bằng trạng thái đồng bộ, không dựa trên thời điểm callback được xử lý ở event loop.

### 20.1. Event loop và callback đến muộn

Trong runtime event-loop, timer callback và completion callback có thể cùng nằm trong queue. Thứ tự chúng được chạy phụ thuộc event loop và trạng thái operation. Một timer có thể được xử lý trước dù I/O đã hoàn tất ở tầng OS, hoặc completion đã được enqueue nhưng callback chưa chạy.

Do đó, cần phân biệt:

- Thời điểm sự kiện thực tế xảy ra.
- Thời điểm runtime nhận/ghi nhận sự kiện.
- Thời điểm callback được thực thi.
- Thời điểm trạng thái cuối được chốt.

Chính sách nên dựa vào một điểm quyết định rõ ràng mà hệ thống có thể đồng bộ hóa.

### 20.2. Timeout wrapper và underlying operation

Một wrapper có thể race giữa timer và future:

~~~text
winner = race(operation_future, timeout_timer)

nếu operation_future thắng:
    trả kết quả operation
nếu timer thắng:
    yêu cầu cancel operation nếu được cấu hình
    trả timeout cho caller
~~~

Nếu timer thắng, underlying operation có thể vẫn tiếp tục. Wrapper cần giữ trách nhiệm quan sát completion muộn và cleanup, hoặc chuyển ownership cho một manager khác. Không được bỏ mất handle trong khi operation còn sống.

## 21. Hủy trong workflow nhiều bước

Một workflow có thể gồm nhiều bước nối tiếp:

1. Kiểm tra đầu vào.
2. Đọc dữ liệu.
3. Tính toán.
4. Gửi yêu cầu từ xa.
5. Lưu kết quả.

Cancellation có thể đến giữa bất kỳ bước nào. Thiết kế nên xác định:

- Bước nào có thể hủy ngay?
- Bước nào cần hoàn tất để giữ invariant?
- Bước nào có side effect và cần idempotency/compensation?
- Tài nguyên nào phải giữ cho tới khi child task dừng?
- Trạng thái một phần được lưu hay rollback?

Không nên chỉ đặt một lần kiểm tra cancellation ở đầu workflow. Một thao tác dài cần có điểm kiểm tra phù hợp, nhưng phải tránh hủy giữa đoạn cập nhật không nhất quán.

## 22. Quan sát và chẩn đoán cancellation

Khi tác vụ không dừng sau khi cancel hoặc timeout, hãy ghi nhận:

| Thông tin | Mục đích |
| --- | --- |
| Operation ID / task ID | Ghép sự kiện của cùng một công việc. |
| Thời điểm request cancel | Xác định lúc caller phát tín hiệu. |
| Thời điểm operation quan sát cancel | Đo độ trễ phản hồi cancellation. |
| Cancellation point hiện tại | Tìm bước đang trì hoãn việc dừng. |
| Timeout/deadline còn lại | Phân biệt timeout cục bộ và deadline tổng. |
| Trạng thái terminal | Xác định success, failure, cancelled hay timed out. |
| Cleanup start/end | Kiểm tra tài nguyên đã được giải phóng chưa. |
| Late completion | Phát hiện callback/kết quả đến sau trạng thái cuối. |
| Side effect/commit state | Biết tác vụ đã tạo thay đổi bên ngoài chưa. |
| Child task status | Phát hiện task con còn sống sau khi parent kết thúc. |

### 22.1. Các triệu chứng phổ biến

- **Cancel trả về nhanh nhưng CPU vẫn tăng:** cancel chỉ ghi nhận yêu cầu, operation chưa tới cancellation point.
- **Timeout nhưng worker vẫn chiếm tài nguyên:** caller ngừng chờ nhưng operation nền chưa bị hủy.
- **Buffer bị hỏng sau cancel I/O:** buffer được tái sử dụng trước khi I/O thật sự kết thúc.
- **Callback chạy hai lần:** completion và cancellation cùng cố settle kết quả hoặc cleanup không idempotent.
- **Side effect bị lặp:** timeout dẫn tới retry trong khi operation trước đã commit.
- **Task con còn chạy sau parent:** cancellation propagation hoặc structured scope chưa được thiết lập.
- **Hủy chậm ở một bước:** API con không hỗ trợ cancellation hoặc cleanup đang chờ tài nguyên.

## 23. Những nhầm lẫn thường gặp

**“Gọi cancel là tác vụ dừng ngay.”** Không. Đó có thể chỉ là yêu cầu; operation phải quan sát và kết thúc theo giao thức.

**“Timeout nghĩa là operation thất bại.”** Không. Caller có thể chỉ hết thời gian chờ; operation có thể vẫn chạy hoặc đã commit mà response chưa tới.

**“Cancelled và CancelRequested là một trạng thái.”** Không. Một trạng thái là yêu cầu đã được ghi nhận; trạng thái kia biểu thị operation đã kết thúc theo hợp đồng hủy.

**“Completion đến sau cancel thì có thể bỏ qua mọi thứ.”** Không. Kết quả không được publish lần hai nhưng tài nguyên do completion tạo ra vẫn cần cleanup và side effect cần được xử lý.

**“Chỉ cần kiểm tra cancellation ở đầu hàm.”** Không. Yêu cầu có thể đến trong khi tác vụ đang chạy; cần cancellation point ở vị trí an toàn.

**“Hủy một tác vụ cha tự động dừng mọi tác vụ con.”** Không. Cần propagation hoặc structured concurrency theo semantics của runtime.

**“Timeout của một future tự hủy I/O bên dưới.”** Không nhất thiết. Phải kiểm tra API có truyền cancellation tới underlying operation hay chỉ ngừng chờ.

**“Cancel accepted nghĩa là server đã rollback.”** Không. Nó có thể chỉ là xác nhận đã nhận yêu cầu; side effect có thể đã commit.

**“Cleanup chỉ chạy một lần vì token chỉ bị hủy một lần.”** Không. Nhiều nguồn có thể kích hoạt cleanup hoặc nhiều callback có thể cạnh tranh; cleanup cần idempotent và đồng bộ.

**“Có thể release buffer ngay sau khi gửi cancel cho I/O.”** Không. Cần xác nhận I/O không còn sử dụng buffer theo hợp đồng API.

## 24. Tình huống tự kiểm tra

**Tình huống A — Timeout của caller.** Caller chờ future 2 giây rồi trả timeout. Operation nền có chắc đã dừng không? **Không.** Timeout có thể chỉ kết thúc việc chờ của caller.

**Tình huống B — Cancellation request.** Một task nhận yêu cầu hủy nhưng đang ở giữa bước cập nhật invariant. Nên dừng ngay hay tới cancellation point an toàn? **Nên hoàn tất/rollback đoạn cập nhật nhất quán rồi xử lý hủy tại điểm an toàn.**

**Tình huống C — Completion race.** Completion và cancellation cùng thử chuyển trạng thái Pending. Vì sao cần một atomic transition hoặc cơ chế đồng bộ tương đương? **Để xác định duy nhất một bên thắng và tránh settle kết quả hai lần.**

**Tình huống D — Late completion.** Timeout đã được trả cho caller nhưng I/O callback vẫn đến. Cần làm gì? **Không publish kết quả lần hai; vẫn cleanup tài nguyên của callback và xử lý side effect theo hợp đồng.**

**Tình huống E — Cleanup hai lần.** Parent cancellation và timeout cùng gọi cleanup. Làm sao tránh double release? **Dùng trạng thái cleanup được đồng bộ và thiết kế cleanup idempotent.**

**Tình huống F — Child task.** Parent bị hủy nhưng child vẫn chạy và dùng buffer do parent sở hữu. Rủi ro gì? **Use-after-free nếu parent release buffer trước khi child dừng.** Parent cần propagate cancel và chờ child cleanup khi hợp đồng yêu cầu.

**Tình huống G — Remote timeout.** Client timeout sau khi gửi lệnh thanh toán. Có thể retry ngay mà không kiểm tra không? **Không.** Server có thể đã commit; cần idempotency key hoặc truy vấn trạng thái.

**Tình huống H — Deadline tổng.** Workflow có deadline 5 giây, bước đầu dùng 4 giây. Bước hai nên nhận timeout mới 5 giây hay ngân sách còn lại? **Ngân sách còn lại theo deadline tổng**, trừ khi có chính sách riêng được định nghĩa rõ.

**Tình huống I — Hủy I/O.** Caller gửi cancel nhưng API báo completion có thể vẫn đến. Có thể release buffer ngay không? **Không**, cho tới khi API bảo đảm operation không còn tham chiếu buffer.

**Tình huống J — Side effect một phần.** Một workflow đã gửi thông báo rồi bị hủy trước bước lưu kết quả. Có thể coi như chưa xảy ra gì không? **Không.** Cần ghi nhận trạng thái một phần và dùng compensation hoặc cơ chế tiếp tục phù hợp.

## 25. Ghi nhớ

**Cancellation request** là tín hiệu yêu cầu dừng; **Cancelled** là trạng thái cuối sau khi operation kết thúc theo hợp đồng. **Timeout** có thể chỉ giới hạn thời gian caller chờ, còn **deadline** là ngân sách thời gian chung cần truyền qua các bước. Một operation có thể hoàn tất, bị hủy hoặc hết hạn gần như cùng lúc, vì vậy phải có điểm phân xử rõ ràng để chỉ công bố một kết quả cuối.

Hãy thiết kế cancellation hợp tác với cancellation point an toàn, truyền tín hiệu tới tác vụ con, chờ cleanup khi cần và bảo đảm cleanup idempotent. Với I/O và dịch vụ từ xa, không release buffer hoặc retry chỉ dựa trên việc đã gửi cancel/đã timeout; operation có thể vẫn chạy hoặc side effect đã commit. Phân biệt thời điểm caller ngừng chờ, thời điểm operation dừng và thời điểm tài nguyên được giải phóng. Các nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
