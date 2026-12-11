# Giới hạn thời gian cho toàn bộ yêu cầu và ngân sách thử lại

Một yêu cầu mạng có thể đi qua nhiều bước: chờ socket trong connection pool, phân giải tên miền, mở kết nối TCP, bắt tay TLS, gửi dữ liệu, chờ phản hồi và đọc nội dung. Mỗi bước có thể mất thời gian hoặc bị treo. Nếu chỉ đặt timeout riêng cho từng lần đọc hoặc từng lần kết nối, tổng thời gian của yêu cầu có thể dài hơn nhiều so với mức mà người dùng hay hệ thống gọi chấp nhận.

Vì vậy, ứng dụng cần quản lý **deadline cho toàn bộ yêu cầu** và **ngân sách thử lại (retry budget)**. Deadline giới hạn thời gian từ lúc bắt đầu đến lúc phải trả kết quả hoặc hủy công việc. Retry budget giới hạn số lần và thời gian được phép thử lại trong phần thời gian còn lại. Hai cơ chế này giúp dịch vụ phản hồi có giới hạn, tránh giữ tài nguyên vô thời hạn và tránh tạo thêm tải khi hệ thống đang quá tải.

Bài học đặt các cơ chế này trong bối cảnh TCP và UDP: timeout ở tầng ứng dụng khác với bộ định thời retransmission của TCP; UDP không tự retransmit; và một lần thử lại ở ứng dụng có thể lặp lại thao tác dù tầng vận chuyển đã xử lý dữ liệu đúng.

## 1. Phân biệt timeout của một bước và deadline của cả yêu cầu

**Timeout** thường giới hạn thời gian chờ cho một thao tác cụ thể. Ví dụ: thời gian chờ kết nối TCP, thời gian chờ TLS handshake hoặc thời gian chờ dữ liệu tiếp theo từ socket.

**Deadline** là thời điểm muộn nhất mà toàn bộ yêu cầu còn được phép tiếp tục. Nó bao trùm mọi bước, mọi lần thử và cả thời gian backoff giữa các lần thử.

**Retry budget** là phần ngân sách mà ứng dụng dành cho các lần thử lại. Nó có thể được biểu diễn bằng số lần thử tối đa, tổng thời gian được phép thử lại, tỷ lệ retry trong một khoảng thời gian, hoặc kết hợp các giới hạn này.

| Cơ chế | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Connect timeout | Mất bao lâu để mở kết nối? | Chờ TCP connect tối đa 300 ms. |
| Read/idle timeout | Bao lâu không có dữ liệu thì coi là bất thường? | Không nhận thêm byte nào trong 500 ms. |
| Per-attempt timeout | Một lần gọi được chạy tối đa bao lâu? | Mỗi lần gọi dịch vụ tối đa 800 ms. |
| Request deadline | Toàn bộ yêu cầu phải kết thúc trước khi nào? | Từ lúc nhận yêu cầu đến lúc trả kết quả tối đa 2 giây. |
| Retry budget | Được phép tiêu tốn bao nhiêu tài nguyên cho việc thử lại? | Tối đa 2 lần thử lại và chỉ khi còn đủ thời gian. |

Một timeout cho thao tác đọc thường là **idle timeout**: đồng hồ được đặt lại khi có dữ liệu mới. Nếu server gửi một ít dữ liệu định kỳ, thao tác đọc có thể tiếp tục rất lâu. Deadline tuyệt đối không được đặt lại theo từng byte; nó vẫn hết hạn tại thời điểm đã xác định.

### Vì sao chỉ đặt timeout cho từng bước là chưa đủ?

Giả sử một yêu cầu có ba lần gọi tuần tự, mỗi lần có timeout 2 giây. Nếu mỗi lần đều gần hết timeout, tổng thời gian có thể lên đến khoảng 6 giây, chưa kể chờ connection pool, DNS và backoff. Một timeout 2 giây cho mỗi bước không có nghĩa toàn bộ yêu cầu kết thúc trong 2 giây.

Ngược lại, deadline 2 giây buộc mọi bước chia sẻ cùng một giới hạn. Khi một bước dùng nhiều thời gian, các bước sau phải dùng phần ngân sách còn lại hoặc dừng lại.

## 2. Dùng deadline tuyệt đối và thời gian còn lại

Khi bắt đầu xử lý yêu cầu, ứng dụng ghi nhận thời điểm hết hạn:

~~~text
deadline = thời điểm_bắt_đầu + tổng_ngân_sách
remaining = deadline - thời_điểm_hiện_tại
~~~

Trước mỗi thao tác có thể chờ, ứng dụng tính lại **remaining**. Timeout của thao tác không được vượt quá thời gian còn lại:

~~~text
effective_timeout = min(timeout_của_bước, remaining)
~~~

Nếu remaining nhỏ hơn hoặc bằng 0, yêu cầu đã hết hạn. Không bắt đầu kết nối mới, không gửi thêm lần thử và không tiếp tục đọc phản hồi như thể vẫn còn ngân sách.

Nên dùng **đồng hồ đơn điệu (monotonic clock)** để đo thời gian trôi qua trong một tiến trình. Đồng hồ này không nhảy lùi hoặc tiến bất thường khi đồng hồ hệ thống được đồng bộ lại. Thời gian dạng lịch (wall clock) vẫn hữu ích cho log và dấu thời gian, nhưng không phải lựa chọn tốt để đo elapsed time hoặc tính timeout trong cùng tiến trình.

### Ví dụ chia ngân sách

Một API cần trả lời trong tối đa 2.000 ms. Nhóm phát triển có thể phân bổ mục tiêu ban đầu như sau:

| Công đoạn | Ngân sách minh họa |
|---|---:|
| Chờ connection pool và chuẩn bị | 100 ms |
| Kết nối TCP | 300 ms |
| TLS handshake | 300 ms |
| Gửi yêu cầu và chờ phản hồi lần đầu | 800 ms |
| Dự phòng xử lý kết quả và trả lời | 200 ms |
| Dành cho backoff và một lần thử lại có điều kiện | 300 ms |
| **Tổng** | **2.000 ms** |

Đây chỉ là ví dụ phân bổ, không phải giá trị mặc định cho mọi hệ thống. Nếu kết nối đã dùng 500 ms thay vì 300 ms, ứng dụng phải tính lại ngân sách. Nó có thể giảm thời gian chờ phản hồi, bỏ lần retry hoặc kết thúc sớm. Không được cộng lại toàn bộ timeout từ đầu mỗi khi chuyển sang bước mới.

Một quy tắc thực tế là giữ một phần ngân sách cho việc xử lý kết quả, ghi log và trả lỗi. Nếu dùng hết deadline chỉ để chờ upstream, dịch vụ có thể không còn thời gian phản hồi caller một cách có kiểm soát.

## 3. Deadline phải đi theo yêu cầu qua nhiều dịch vụ

Trong hệ thống phân tán, một yêu cầu thường đi qua nhiều thành phần:

~~~text
Client
  |
  v
API Gateway
  |
  v
Service A -----> Service B
  |                 |
  v                 v
Cache             Database
~~~

Nếu client chờ tối đa 2 giây nhưng Service A gọi Service B với timeout 5 giây, Service B có thể tiếp tục xử lý sau khi client đã bỏ cuộc. A cũng có thể giữ socket, worker thread hoặc request context trong lúc chờ một công việc không còn giá trị.

Khi gọi dịch vụ khác, hãy truyền **deadline hoặc thời gian còn lại** cùng với ngữ cảnh yêu cầu. Dịch vụ nhận cần áp dụng giới hạn đó cho các thao tác con của nó. Mỗi tầng phải dùng phần thời gian còn lại, không cấp lại một timeout đầy đủ mới.

Ví dụ:

~~~text
Deadline ban đầu: 2.000 ms

Gateway xử lý:       150 ms
Service A xử lý:     250 ms
Ngân sách còn lại: 1.600 ms

Service A gọi Service B với giới hạn <= 1.600 ms
~~~

Khi truyền deadline giữa các máy, cần lưu ý sai lệch đồng hồ hệ thống. Một cách an toàn là giao thức RPC truyền thời gian còn lại hoặc timeout duration, rồi phía nhận tạo deadline đơn điệu cục bộ. Nếu truyền một timestamp tuyệt đối, các máy cần đồng bộ đồng hồ và vẫn phải tính đến clock skew. Dù dùng cách nào, tầng nhận không được tự kéo dài deadline của yêu cầu cha.

Deadline cũng nên gắn với cơ chế hủy (cancellation). Khi yêu cầu hết hạn, caller ngừng chờ và thông báo cho công việc con dừng nếu giao thức hoặc thư viện hỗ trợ. Hủy ở client không tự động đảm bảo server đã dừng xử lý; server cần kiểm tra cancellation/deadline và giải phóng tài nguyên của chính nó.

## 4. Ngân sách thử lại gồm những gì?

Một lần retry tiêu tốn thời gian và tài nguyên: chờ backoff, tạo hoặc lấy socket, bắt tay, gửi dữ liệu, xử lý ở server và đọc phản hồi. Nếu không giới hạn, một sự cố nhỏ có thể tạo ra nhiều yêu cầu hơn mức hệ thống chịu được.

Một chính sách retry thường có các thành phần:

- **Số lần thử tối đa:** tính rõ lần đầu có được tính là attempt hay không. Ví dụ, 3 attempts thường có nghĩa 1 lần ban đầu và tối đa 2 lần retry.
- **Per-attempt timeout:** giới hạn riêng cho một lần gọi.
- **Tổng request deadline:** giới hạn tất cả attempts cộng backoff.
- **Backoff:** khoảng nghỉ giữa các lần thử, thường tăng dần.
- **Jitter:** thêm ngẫu nhiên vào backoff để nhiều client không retry cùng một lúc.
- **Điều kiện retry:** chỉ thử lại với lỗi có khả năng tạm thời và thao tác có thể lặp an toàn.
- **Retry budget ở cấp dịch vụ:** giới hạn tổng lượng retry trong một cửa sổ thời gian hoặc theo tỷ lệ so với request gốc.

Retry budget có thể được quản lý theo từng yêu cầu và toàn dịch vụ. Giới hạn theo yêu cầu ngăn một request thử vô hạn; giới hạn theo dịch vụ ngăn hàng nghìn request đồng thời khuếch đại sự cố.

### Backoff lũy thừa và jitter

Một công thức backoff thường gặp là:

\[
d_n = \min(d_{max}, d_{base} \times 2^{n-1})
\]

Trong đó **n** là số thứ tự lần retry, **d_base** là thời gian nghỉ ban đầu và **d_max** là mức trần. Nếu mọi client đều dùng chính xác cùng lịch backoff, chúng có thể thức dậy và gửi lại cùng lúc. Jitter làm lệch thời điểm retry.

Với **full jitter**, thời gian nghỉ được chọn ngẫu nhiên trong khoảng:

\[
sleep_n \sim Uniform(0, d_n)
\]

Ví dụ d_base = 100 ms, d_max = 1.000 ms:

| Lần retry | Backoff tối đa trước jitter | Khoảng full jitter |
|---:|---:|---:|
| 1 | 100 ms | 0–100 ms |
| 2 | 200 ms | 0–200 ms |
| 3 | 400 ms | 0–400 ms |
| 4 | 800 ms | 0–800 ms |
| 5 trở đi | 1.000 ms | 0–1.000 ms |

Trước khi ngủ, cần kiểm tra thời gian còn lại. Nếu backoff cộng với thời gian tối thiểu cần cho một attempt mới vượt quá deadline, hãy dừng thay vì chờ rồi gửi một request chắc chắn không kịp hoàn tất.

### Chỉ retry khi còn đủ ngân sách

Giả sử còn 250 ms, backoff được chọn là 150 ms và một attempt cần tối thiểu khoảng 200 ms để có cơ hội hoàn tất. Không nên retry vì tổng 350 ms vượt phần ngân sách còn lại. Hãy trả lỗi timeout hoặc lỗi upstream có kiểm soát.

Pseudocode:

~~~text
deadline = monotonic_now() + request_budget
attempt = 0

while attempt < max_attempts:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        return DEADLINE_EXCEEDED

    attempt += 1
    timeout = min(per_attempt_timeout, remaining)
    result = call_once(timeout)

    if result.success:
        return result

    if not retryable(result.error):
        return result

    if not operation_is_safe_to_repeat:
        return result

    if attempt == max_attempts:
        return result

    delay = backoff_with_jitter(attempt)
    remaining = deadline - monotonic_now()
    if delay + minimum_useful_attempt_time >= remaining:
        return DEADLINE_EXCEEDED

    sleep(delay)

return LAST_ERROR
~~~

Đây là logic minh họa. Trong mã thật, call_once phải nhận cancellation/deadline, và mọi bước chờ bên trong cũng phải tuân theo cùng ngân sách.

## 5. Khi nào retry an toàn?

Retry chỉ hợp lý nếu lỗi có khả năng tạm thời và việc gửi lại không gây tác dụng phụ ngoài ý muốn.

### Lỗi có thể tạm thời

Một số tình huống có thể cân nhắc retry:

- Kết nối bị reset hoặc lỗi mạng tạm thời trước khi biết kết quả xử lý.
- Một số phản hồi quá tải hoặc lỗi tạm thời từ upstream, nếu hợp đồng API cho phép retry.
- DNS hoặc dịch vụ phụ thuộc tạm thời không phản hồi, nếu vẫn còn deadline.
- Một lần thử thất bại trước khi yêu cầu được gửi đến server.

Không nên retry mù quáng với lỗi cấu hình, xác thực, phân quyền, dữ liệu đầu vào không hợp lệ hoặc lỗi nghiệp vụ không thể tự hết. Ví dụ HTTP 401, 403 hoặc 400 thường cần sửa request hoặc thông tin xác thực, không phải gửi lại ngay.

### Idempotency và nguy cơ thực hiện trùng

Một thao tác **idempotent** là thao tác mà thực hiện nhiều lần với cùng đầu vào có hiệu quả cuối cùng tương đương thực hiện một lần. Đọc dữ liệu thường có thể retry an toàn. Ghi dữ liệu hoặc thanh toán có thể không an toàn nếu server đã xử lý nhưng phản hồi bị mất.

Ví dụ:

1. Client gửi yêu cầu tạo đơn hàng.
2. Server ghi đơn hàng thành công.
3. Phản hồi bị mất trên đường về.
4. Client hết timeout và gửi lại yêu cầu.
5. Nếu server không nhận diện yêu cầu trùng, có thể tạo đơn hàng thứ hai.

Một cách xử lý là dùng **idempotency key** duy nhất cho một thao tác logic. Client gửi cùng key trong mọi attempt; server lưu kết quả gắn với key và trả lại kết quả cũ khi nhận lại cùng thao tác. Key phải được lưu đủ lâu và được ràng buộc với nội dung yêu cầu phù hợp để tránh tái sử dụng sai.

TCP bảo đảm byte được giao đúng thứ tự trong phạm vi kết nối khi kết nối còn hoạt động, nhưng điều đó không giải quyết trường hợp ứng dụng không biết server đã commit thao tác hay chưa. Mất phản hồi sau khi server xử lý là vấn đề ở ngữ nghĩa ứng dụng, không thể khắc phục chỉ bằng retransmission của TCP.

### Tránh retry ở nhiều tầng cùng lúc

Nếu client retry 3 lần, gateway retry 3 lần và service retry database 3 lần, một request ban đầu có thể tạo ra rất nhiều lần gọi phía dưới. Nhiều tầng retry lồng nhau có thể khuếch đại tải và làm hệ thống càng chậm.

Hãy xác định rõ tầng nào chịu trách nhiệm retry, truyền deadline xuống dưới và giới hạn tổng số attempt. Với upstream đang quá tải, retry budget, circuit breaker hoặc cơ chế load shedding có thể giúp hệ thống từ chối sớm thay vì tiếp tục tạo tải.

## 6. Timeout của ứng dụng liên quan gì đến TCP retransmission?

TCP có các bộ định thời riêng để duy trì độ tin cậy của kết nối. Khi segment chưa được xác nhận, TCP có thể retransmit theo cơ chế retransmission timeout (RTO). RTO được điều chỉnh theo ước lượng thời gian khứ hồi và độ biến thiên RTT; nó không phải deadline của toàn bộ request ứng dụng.

Hai lớp thời gian giải quyết hai mục tiêu khác nhau:

| Cơ chế | Phạm vi | Mục tiêu |
|---|---|---|
| TCP RTO/retransmission | Segment và kết nối TCP | Phát hiện ACK bị trễ hoặc mất và gửi lại dữ liệu cần thiết. |
| TCP keepalive | Kết nối ít hoạt động | Phát hiện một peer có thể đã mất liên lạc sau một thời gian dài. |
| TCP_USER_TIMEOUT (nếu hệ điều hành hỗ trợ) | Dữ liệu đã gửi nhưng chưa được ACK hoặc không được chuyển giao đúng hạn | Giới hạn thời gian dữ liệu có thể còn nằm trong trạng thái chưa được xác nhận. |
| Application read/connect timeout | Một thao tác socket hoặc thư viện | Giới hạn thời gian chờ ở tầng ứng dụng. |
| Request deadline | Toàn bộ luồng xử lý | Giới hạn thời gian caller chấp nhận chờ kết quả. |

Ứng dụng có thể hết deadline trước khi TCP kết thúc các lần retransmission. Khi đó, thư viện hoặc ứng dụng nên hủy thao tác, đóng hoặc giải phóng tài nguyên phù hợp. Nếu chỉ ngừng chờ mà không hủy công việc, kết nối hoặc tác vụ nền có thể tiếp tục chiếm tài nguyên.

Ngược lại, TCP retransmission thành công không có nghĩa ứng dụng chắc chắn kịp deadline. Một kết nối có thể cuối cùng chuyển đủ byte nhưng quá muộn đối với yêu cầu thời gian thực.

Với UDP, tầng UDP không có retransmission, ACK hay RTO để bảo đảm giao hàng. Nếu ứng dụng cần retry, nó phải thiết kế timeout và retry budget của riêng mình. Việc này thường cần thêm request ID, sequence number, giới hạn trùng lặp và chính sách xử lý phản hồi đến muộn.

## 7. Các loại timeout cần cấu hình rõ

Không phải thư viện nào cũng dùng từ “timeout” theo cùng một nghĩa. Khi thiết kế hoặc đọc cấu hình, hãy phân biệt:

| Loại timeout | Điều gì bị giới hạn? | Lưu ý |
|---|---|---|
| Pool/acquire timeout | Thời gian chờ lấy kết nối có sẵn | Pool cạn có thể làm request chờ trước khi gửi byte nào. |
| DNS timeout | Thời gian chờ phân giải tên | Phải tính vào deadline chung nếu DNS chạy trong luồng request. |
| Connect timeout | Thời gian thiết lập kết nối TCP | Có thể chịu ảnh hưởng của route, firewall và retransmission SYN. |
| TLS handshake timeout | Thời gian hoàn tất bắt tay TLS | Thường diễn ra sau TCP connect và trước khi gửi dữ liệu ứng dụng. |
| Write timeout | Thời gian chờ thao tác ghi tiến triển hoặc hoàn tất | Ghi thành công vào buffer cục bộ không đồng nghĩa server đã xử lý. |
| Read timeout | Thời gian chờ dữ liệu hoặc lần đọc tiếp theo | Có thể là idle timeout, không phải giới hạn tổng thời gian phản hồi. |
| Total/request timeout | Thời gian toàn bộ thao tác | Cần bao gồm các bước, backoff và retry. |

Một số API socket cung cấp SO_RCVTIMEO hoặc SO_SNDTIMEO, nhưng ý nghĩa chi tiết phụ thuộc hệ điều hành và API: chúng thường áp dụng cho thao tác nhận/gửi ở mức socket, không tự tạo một deadline xuyên suốt nhiều lần đọc, nhiều lần ghi hoặc nhiều lời gọi RPC. Ứng dụng vẫn cần tự theo dõi deadline tổng.

## 8. Ví dụ cấu hình và kiểm tra

### Kiểm tra bằng curl

curl có thể đặt giới hạn cho thời gian kết nối và tổng thời gian thực hiện:

~~~bash
curl --connect-timeout 0.3 --max-time 2.0 https://example.com/
~~~

Trong ví dụ, --connect-timeout giới hạn giai đoạn thiết lập kết nối; --max-time giới hạn tổng thời gian cho thao tác curl. Đây là công cụ kiểm tra từ client, không thay thế việc truyền deadline qua các service nội bộ.

Khi thử retry bằng curl, cần đọc kỹ điều kiện retry và tổng thời gian. Retry tự động vẫn phải bị giới hạn bởi tổng deadline và không nên dùng cho thao tác ghi có tác dụng phụ nếu server không hỗ trợ idempotency.

### Mẫu xử lý trong ứng dụng

Một cách triển khai phổ biến là tạo deadline một lần ở ranh giới nhận request, rồi truyền context đó xuống mọi lời gọi con:

~~~text
handle_request(request):
    ctx = context_with_deadline(request.total_budget)
    return service(ctx, request)

service(ctx, request):
    if ctx.expired():
        return DEADLINE_EXCEEDED

    remaining = ctx.remaining()
    result = upstream_call(
        request,
        timeout = min(UPSTREAM_LIMIT, remaining),
        cancellation = ctx.cancellation
    )
    return result
~~~

Trong Go, mẫu thường gặp là context.WithTimeout hoặc context.WithDeadline, rồi truyền context vào các hàm gọi mạng. Trong JavaScript, AbortSignal có thể truyền tín hiệu hủy đến API hỗ trợ nó. Trong Python, thư viện HTTP/RPC có các cơ chế timeout và cancellation khác nhau; cần kiểm tra timeout áp dụng cho connect, read hay toàn bộ request. Không nên giả định một tham số có tên timeout luôn là deadline tổng.

### Quan sát khi chẩn đoán

Khi một request timeout, log nên cho biết:

- request ID và deadline hoặc ngân sách ban đầu;
- thời gian đã dùng và thời gian còn lại tại mỗi lần gọi upstream;
- số attempt, lý do retry và thời gian backoff;
- timeout xảy ra ở pool, DNS, connect, TLS, write, read hay deadline tổng;
- upstream nào đang được gọi và kết quả cuối cùng;
- thao tác đã được gửi đến server chưa, nếu có thể xác định.

Metric hữu ích gồm latency theo percentile, tỷ lệ deadline exceeded, số retry trên mỗi request gốc, retry rate toàn dịch vụ, số lần connect timeout và số request bị hủy. Nếu chỉ theo dõi latency thành công, hệ thống có thể bỏ qua việc nhiều request đang bị timeout hoặc retry nhiều lần.

## 9. Quy trình thiết kế và chẩn đoán

Khi một dịch vụ phản hồi quá chậm hoặc retry liên tục, hãy thực hiện lần lượt:

1. **Xác định yêu cầu cần bảo vệ:** caller chấp nhận chờ bao lâu? Đó là deadline từ đầu đến cuối, gồm cả queueing và các lời gọi phụ thuộc.
2. **Đặt deadline tại ranh giới đầu vào:** dùng đồng hồ đơn điệu trong tiến trình và truyền thời gian còn lại xuống các bước con.
3. **Chia timeout theo công đoạn:** pool, DNS, connect, TLS, write và read có giới hạn riêng nhưng tất cả đều không vượt deadline còn lại.
4. **Xác định điều kiện retry:** phân biệt lỗi tạm thời với lỗi cấu hình hoặc nghiệp vụ; kiểm tra thao tác có idempotent hay có idempotency key.
5. **Giới hạn retry:** đặt max attempts, backoff có jitter, tổng retry budget và retry budget cấp dịch vụ.
6. **Hủy công việc hết hạn:** ngừng chờ, gửi cancellation khi có thể và giải phóng socket, worker hoặc connection pool đúng cách.
7. **Đo và thử nghiệm:** kiểm tra latency bình thường, độ trễ đuôi, mất gói, reset kết nối, server phản hồi chậm và trường hợp server đã commit nhưng response bị mất.

Một số tình huống giúp kiểm tra thiết kế:

| Tình huống | Hành vi mong đợi |
|---|---|
| Kết nối TCP không hoàn tất trước connect timeout | Kết thúc attempt; chỉ retry nếu còn deadline và lỗi có thể tạm thời. |
| TCP kết nối được nhưng server không gửi byte nào | Read timeout hoặc deadline tổng kết thúc request; không chờ vô hạn. |
| Server gửi từng byte chậm hơn idle timeout | Idle timeout có thể liên tục được gia hạn; deadline tổng vẫn phải kết thúc request. |
| UDP datagram bị mất | Ứng dụng chỉ retry nếu giao thức ứng dụng định nghĩa timeout, ID và xử lý trùng lặp. |
| Server xử lý xong nhưng phản hồi bị mất | Retry phải dùng idempotency key hoặc cơ chế tra cứu kết quả để tránh tác dụng phụ lặp. |
| Nhiều client cùng timeout khi upstream quá tải | Backoff có jitter và retry budget hạn chế đợt retry đồng loạt. |
| Request cha hết hạn trong lúc service con đang chạy | Deadline/cancellation được truyền xuống; service con dừng công việc có thể hủy. |

## 10. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Đặt timeout riêng cho từng lần gọi mà không có deadline tổng | Tổng thời gian có thể tăng theo số bước và số retry. | Dùng một deadline xuyên suốt yêu cầu. |
| Reset timeout tổng sau mỗi retry | Request có thể kéo dài vô hạn khi liên tục gặp lỗi. | Tính thời gian còn lại từ deadline ban đầu. |
| Retry ngay lập tức | Tăng tải đúng lúc upstream đang gặp sự cố. | Backoff lũy thừa có jitter và retry budget. |
| Retry mọi lỗi | Lãng phí tài nguyên với lỗi không thể tự hết. | Phân loại lỗi và chỉ retry lỗi tạm thời phù hợp. |
| Retry thao tác ghi mà không có bảo vệ trùng lặp | Có thể tạo đơn hàng, giao dịch hoặc tác dụng phụ nhiều lần. | Dùng idempotency key hoặc thiết kế thao tác idempotent. |
| Cho mỗi tầng một ngân sách retry riêng | Số lần gọi phía dưới bị nhân lên. | Phân công rõ tầng retry và truyền deadline xuống dưới. |
| Nghĩ rằng application timeout dừng TCP ngay lập tức | Socket hoặc tác vụ nền có thể tiếp tục giữ tài nguyên. | Hủy thao tác và giải phóng tài nguyên theo đúng API. |
| Dùng TCP RTO làm deadline cho API | Thời gian truyền lại ở tầng vận chuyển không phản ánh giới hạn nghiệp vụ. | Quản lý deadline riêng ở tầng ứng dụng. |

## 11. Ghi nhớ

- Timeout của một thao tác giới hạn một bước; deadline giới hạn toàn bộ request.
- Retry budget giới hạn số lần, thời gian và tải bổ sung do retry tạo ra.
- Mọi bước và mọi attempt phải dùng chung deadline; timeout hiệu lực không vượt quá thời gian còn lại.
- Dùng monotonic clock để đo thời gian trôi qua trong tiến trình. Khi truyền ngữ cảnh qua dịch vụ, truyền deadline hoặc remaining budget và tránh kéo dài deadline của caller.
- Backoff có jitter giảm retry đồng loạt; retry chỉ phù hợp với lỗi tạm thời và thao tác có thể lặp an toàn.
- TCP retransmission phục vụ độ tin cậy của luồng byte; nó không thay thế deadline ứng dụng. UDP không tự retransmit.
- Hết timeout ở client không chứng minh server chưa thực hiện thao tác. Với thao tác có tác dụng phụ, cần idempotency hoặc cơ chế tra cứu kết quả.
- Hủy request hết hạn, giới hạn retry ở cấp dịch vụ và quan sát từng giai đoạn giúp hệ thống phục hồi tốt hơn khi mạng hoặc upstream chậm.

### Tự kiểm tra

1. Một request có deadline 1.500 ms và đã dùng 900 ms. Vì sao không thể bắt đầu một attempt mới với timeout 800 ms?
2. Một socket read timeout là 400 ms và server gửi một byte mỗi 300 ms. Vì sao thao tác đọc vẫn có thể kéo dài quá 1 giây? Cơ chế nào giới hạn tổng thời gian?
3. TCP đã retransmit thành công một segment nhưng API vẫn hết deadline. Hai sự kiện này có mâu thuẫn không? Giải thích phạm vi của từng bộ định thời.
4. Client gửi yêu cầu tạo giao dịch, server commit thành công nhưng phản hồi bị mất. Vì sao retry có thể gây giao dịch trùng và idempotency key giải quyết ra sao?
5. Nếu client, gateway và service đều retry nhiều lần, tải lên database có thể tăng thế nào? Hãy đề xuất một cách giới hạn tổng số attempt.
6. Với UDP, ứng dụng cần bổ sung những thông tin và quy tắc nào nếu muốn timeout và retry mà vẫn phát hiện được phản hồi trùng hoặc đến muộn?
