# Lập ngân sách timeout, retry, backoff và giới hạn tải

Một dịch vụ mạng có thể gặp timeout khi peer chậm, packet bị mất, hàng đợi đầy hoặc một dependency quá tải. Retry có thể giúp vượt qua lỗi tạm thời, nhưng retry không giới hạn thường làm hệ thống quá tải nặng hơn. Nếu nhiều client cùng retry ngay lập tức, lượng request tăng đúng lúc dịch vụ đang khó xử lý nhất.

Thiết kế vận hành tốt cần phối hợp bốn cơ chế:

- **Timeout và deadline:** giới hạn thời gian một thao tác hoặc toàn bộ request được phép tiêu tốn.
- **Retry và backoff:** thử lại có điều kiện sau lỗi tạm thời, với số lần và thời gian chờ hữu hạn.
- **Jitter và retry budget:** phân tán thời điểm retry và giới hạn tổng lưu lượng retry.
- **Load limits:** giới hạn concurrency, tốc độ request, kích thước queue và dung lượng dữ liệu để bảo vệ tài nguyên.

Trong module NETWORK_PROTOCOL_TCP_UDP, bài học này kết nối hành vi TCP/UDP với thiết kế client/server chịu lỗi. Sau bài học, bạn có thể lập ngân sách thời gian end-to-end, phân biệt timeout ở từng giai đoạn, chọn thao tác có thể retry an toàn, tính backoff có jitter, giới hạn tải và chẩn đoán khi retry đang khuếch đại sự cố.

## 1. Timeout, deadline và thời gian thực tế của request

**Timeout** là giới hạn thời gian cho một thao tác cụ thể. **Deadline** là thời điểm tuyệt đối mà request phải hoàn tất. Một request end-to-end thường đi qua nhiều bước:

~~~text
Client
  |
  +-- chờ slot trong connection pool
  |
  +-- DNS lookup
  |
  +-- TCP connect
  |
  +-- TLS handshake
  |
  +-- gửi request
  |
  +-- chờ response / đọc dữ liệu
  |
  v
Service A
  |
  +-- gọi Service B
  |      |
  |      +-- queue -> connect -> xử lý -> response
  |
  +-- truy vấn database
  |
  v
Response về client
~~~

Nếu mỗi bước đều được cấp một timeout dài độc lập, tổng thời gian có thể vượt xa kỳ vọng của người dùng. Deadline end-to-end giúp mọi bước chia sẻ cùng một ngân sách thời gian.

Ví dụ, client cho request tối đa 2 giây. Nếu Service A đã dùng 700 ms trước khi gọi Service B, Service B chỉ còn khoảng 1,3 giây, trừ phần thời gian cần dành cho response và xử lý ở A. Không nên bắt đầu một dependency call mới với timeout 2 giây như thể request vừa bắt đầu.

### Deadline propagation

Khi một service gọi service khác, hãy truyền deadline hoặc thời gian còn lại qua context/header của giao thức nội bộ. Service nhận tính:

~~~text
remaining_budget = propagated_deadline - current_time
~~~

Timeout của thao tác tiếp theo phải nhỏ hơn hoặc bằng ngân sách còn lại. Cần dành một phần thời gian cho xử lý sau dependency, serialize response và truyền response về caller.

Nếu giao thức không truyền deadline tuyệt đối, có thể truyền timeout còn lại. Khi dùng timeout tương đối, phải trừ thời gian đã tiêu tốn giữa các hop; nếu mỗi hop khởi động lại cùng một timeout, tổng request vẫn có thể kéo dài không giới hạn.

## 2. Phân biệt các loại timeout

Không phải timeout nào cũng có cùng ý nghĩa:

| Loại timeout | Giới hạn điều gì? | Ví dụ vấn đề |
|---|---|---|
| Queue/pool wait timeout | Thời gian chờ slot hoặc connection | Pool cạn, concurrency quá cao |
| DNS timeout | Thời gian phân giải tên | Resolver chậm hoặc không phản hồi |
| Connect timeout | Thời gian thiết lập TCP connection | Route, firewall, peer không phản hồi |
| TLS handshake timeout | Thời gian thương lượng TLS | Peer chậm, certificate hoặc middlebox |
| Write timeout | Thời gian ghi request vào socket | Send buffer đầy, peer không đọc |
| Read/idle timeout | Thời gian chờ dữ liệu tiếp theo | Server xử lý chậm hoặc stream bị ngừng |
| Overall request deadline | Tổng thời gian từ đầu đến cuối | Request vượt SLO hoặc deadline caller |

Một số thư viện HTTP có cấu hình riêng cho connect timeout và read timeout. Read timeout thường là thời gian tối đa chờ giữa các lần nhận dữ liệu, không nhất thiết là giới hạn tổng thời gian đọc toàn bộ response. Nếu server gửi từng byte chậm nhưng đều đặn, tổng thời gian có thể vượt read timeout dự kiến.

Tương tự, socket timeout thường giới hạn thời gian của từng thao tác blocking; nhiều lần recv() liên tiếp có thể kéo dài tổng thời gian hơn timeout một lần. Muốn có deadline tổng, ứng dụng cần tính thời gian còn lại bằng đồng hồ monotonic trước mỗi thao tác.

### Dùng đồng hồ monotonic

Để đo deadline trong một process, dùng đồng hồ monotonic như time.monotonic() trong Python. Đồng hồ này không bị nhảy khi hệ thống đồng bộ lại giờ hoặc người quản trị chỉnh clock. Không nên dùng wall-clock như datetime.now() để đo khoảng thời gian chờ.

~~~python
import time

deadline = time.monotonic() + 2.0

def remaining_seconds():
    return max(0.0, deadline - time.monotonic())

budget = remaining_seconds()
if budget <= 0:
    raise TimeoutError("Request deadline exceeded")
~~~

## 3. Lập ngân sách timeout end-to-end

Bắt đầu từ SLO hoặc yêu cầu của ứng dụng, sau đó phân bổ ngân sách cho các bước. Ví dụ một request cần hoàn tất trong 1.5 giây:

| Giai đoạn | Ngân sách minh họa |
|---|---:|
| Chờ admission/connection pool | 100 ms |
| DNS, connect và TLS | 250 ms |
| Một lần gọi backend | 450 ms |
| Backoff nếu đủ điều kiện retry | 100 ms |
| Lần gọi backend tiếp theo | 400 ms |
| Xử lý và gửi response | 200 ms |
| **Tổng** | **1.5 giây** |

Đây chỉ là ví dụ phân bổ. Không phải request nào cũng có đủ hai lần thử; nếu bước trước dùng nhiều thời gian hơn, ngân sách phía sau phải giảm theo deadline còn lại. Một thiết kế khác có thể dành toàn bộ 700 ms cho một backend call và không retry.

Các nguyên tắc:

1. Đặt deadline tổng cho request ở entry point.
2. Phân bổ timeout cho từng giai đoạn dựa trên số liệu latency thực tế.
3. Truyền deadline hoặc remaining budget đến dependency.
4. Chừa thời gian cho xử lý và response sau dependency.
5. Không bắt đầu retry nếu backoff cộng thời gian thử tiếp theo vượt deadline.
6. Hủy hoặc ngừng chờ công việc khi deadline hết; truyền cancellation nếu giao thức hỗ trợ.

Timeout quá ngắn gây lỗi giả khi hệ thống bình thường có biến động latency. Timeout quá dài giữ connection, thread, memory và queue lâu hơn, khiến hệ thống khó phục hồi khi peer chậm. Hãy dùng histogram latency, percentile, SLO và điều kiện mạng để chọn giá trị; không chọn chỉ dựa trên một lần ping.

## 4. Timeout ở TCP không giống timeout của ứng dụng

TCP có cơ chế retransmission riêng. Khi segment không được ACK, TCP stack có thể truyền lại theo retransmission timeout (RTO), điều chỉnh thời gian chờ và congestion control theo thuật toán. Ứng dụng không trực tiếp điều khiển từng lần retransmission TCP bằng logic retry request.

Có hai tầng thời gian khác nhau:

- **TCP retransmission:** phục hồi segment bị mất trong một kết nối TCP đang tồn tại.
- **Application timeout/retry:** quyết định request nghiệp vụ đã chờ quá lâu và có nên gửi lại thao tác hay không.

Một request có thể vẫn đang được TCP retransmit khi deadline ứng dụng đã hết. Đóng socket hoặc hủy tác vụ ở client không bảo đảm server đã dừng xử lý request. Server có thể đã nhận và thực hiện side effect, nhưng response bị mất trên đường về.

Do đó, timeout ở client tạo ra trạng thái **kết quả không xác định**: thao tác có thể chưa đến server, đã đến nhưng chưa xử lý, hoặc đã hoàn tất nhưng response không về kịp. Không được giả định “timeout nghĩa là server chưa làm gì”.

## 5. Khi nào nên retry?

Retry chỉ phù hợp khi lỗi có khả năng tạm thời và thao tác có thể thực hiện lại an toàn.

Các trường hợp thường có thể cân nhắc retry:

- Kết nối bị reset hoặc tạm thời không thể thiết lập.
- Timeout do network hoặc dependency tạm thời chậm, nếu request còn deadline.
- HTTP 429 khi server cho phép retry và có hướng dẫn thời gian chờ.
- HTTP 502, 503 hoặc 504 trong một số kiến trúc gateway/service.
- Một số lỗi database hoặc message broker được tài liệu xác định là transient.

Các trường hợp thường không nên retry tự động:

- Dữ liệu đầu vào sai hoặc vi phạm validation.
- Thiếu quyền, authentication thất bại hoặc token không hợp lệ.
- Lỗi cấu hình cố định, hostname sai hoặc port không có listener.
- Request vượt giới hạn kích thước hoặc policy.
- Một lỗi nghiệp vụ có kết quả xác định như tài khoản không đủ điều kiện.

Không phân loại lỗi chỉ bằng tên exception chung. Hãy xác định lỗi xảy ra ở giai đoạn DNS, connect, TLS, write, read hay response nghiệp vụ; cùng một TimeoutError có thể có ý nghĩa khác nhau tùy nơi phát sinh.

### Retry phải tôn trọng deadline

Nếu request chỉ còn 80 ms nhưng backoff dự kiến 200 ms, không nên ngủ rồi thử lại. Retry chỉ có ý nghĩa khi còn đủ thời gian cho cả backoff và một lần thực hiện có cơ hội hoàn tất.

### Không retry mọi lỗi HTTP

| Kết quả | Hướng xử lý phổ biến |
|---|---|
| 400 Bad Request | Sửa request; không retry nguyên trạng |
| 401 Unauthorized | Làm mới credential nếu flow hỗ trợ, rồi thử có giới hạn |
| 403 Forbidden | Không retry liên tục |
| 404 Not Found | Thường không retry, trừ khi tài nguyên có thể xuất hiện theo eventual consistency |
| 408 Request Timeout | Có thể retry nếu thao tác an toàn và còn deadline |
| 429 Too Many Requests | Tôn trọng Retry-After và retry budget |
| 500 Internal Server Error | Chỉ retry khi biết thao tác an toàn và lỗi có thể tạm thời |
| 502/503/504 | Có thể retry với backoff, giới hạn và deadline |

Chính sách cụ thể phụ thuộc API và hợp đồng dịch vụ. Ví dụ 500 có thể là lỗi lập trình cố định; 404 có thể là trạng thái tạm thời trong hệ thống eventual consistency. Phải dùng ngữ nghĩa của endpoint thay vì chỉ nhìn status code.

## 6. Idempotency và nguy cơ thực hiện trùng

Một thao tác **idempotent** có thể được lặp lại mà kết quả nghiệp vụ cuối cùng không thay đổi sau lần thực hiện đầu tiên. Ví dụ đọc dữ liệu thường idempotent; đặt một tài nguyên về trạng thái cụ thể bằng PUT thường có thể idempotent nếu API được thiết kế đúng.

Một thao tác **không idempotent** có thể tạo thêm side effect mỗi lần gọi. Ví dụ POST tạo đơn hàng hoặc chuyển tiền có thể tạo hai giao dịch nếu client retry sau khi response đầu tiên bị mất.

### Ví dụ kết quả không xác định

~~~text
Client                         Server
  |                              |
  |------ POST /orders --------->|
  |                              | tạo đơn hàng #123
  |<---- response bị mất --------X
  |                              |
  | timeout                      |
  |                              |
  |------ POST /orders --------->|  retry
  |                              | tạo đơn hàng #124
  |<--------- 201 Created -------|
~~~

Client chỉ nhận được một response nhưng server có thể đã tạo hai đơn hàng.

### Idempotency key

Với thao tác không idempotent cần retry, API có thể hỗ trợ idempotency key:

1. Client tạo một key duy nhất cho một ý định nghiệp vụ.
2. Mọi lần retry của cùng ý định dùng lại key đó.
3. Server lưu key cùng trạng thái/kết quả xử lý.
4. Khi nhận lại key đã hoàn tất, server trả kết quả đã lưu thay vì thực hiện side effect lần nữa.
5. Key có thời hạn lưu đủ dài so với cửa sổ retry và yêu cầu nghiệp vụ.

Key phải được ràng buộc với caller và nội dung request phù hợp. Server cần xử lý đồng thời hai request có cùng key một cách nguyên tử; nếu không, hai request đến gần nhau vẫn có thể tạo side effect trùng.

Idempotency key không phải “exactly once” tuyệt đối trên toàn hệ thống. Nó là cơ chế deduplication có phạm vi và thời hạn cụ thể. Các side effect ngoài database, như gửi email hoặc gọi hệ thống thanh toán khác, cũng cần idempotency hoặc outbox/deduplication ở tầng tương ứng.

## 7. Exponential backoff

Retry ngay lập tức làm nhiều client cùng tạo tải mới. Exponential backoff tăng thời gian chờ sau mỗi lần thất bại:

~~~text
delay_n = min(max_delay, base_delay × 2^(n - 1))
~~~

Ví dụ base_delay = 100 ms, max_delay = 2 s:

| Lần chờ trước retry | Delay không jitter |
|---:|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1.600 ms |
| 6 trở đi | 2.000 ms |

Backoff giúp giảm tốc độ retry khi lỗi kéo dài. Nhưng nếu tất cả client dùng cùng một lịch cố định, chúng có thể đồng loạt thức dậy và retry cùng lúc, tạo **thundering herd**.

## 8. Jitter phân tán thời điểm retry

Jitter thêm yếu tố ngẫu nhiên vào thời gian chờ. Một cách phổ biến là full jitter:

~~~text
cap_n = min(max_delay, base_delay × 2^(n - 1))
delay = random(0, cap_n)
~~~

Ví dụ lần chờ thứ ba có cap 400 ms, mỗi client chọn ngẫu nhiên một thời điểm từ 0 đến 400 ms. Các client không còn đồng loạt gửi lại ở cùng một mốc.

Một số biến thể khác:

- **Equal jitter:** kết hợp một phần cố định với phần ngẫu nhiên trong khoảng.
- **Decorrelated jitter:** tính delay mới dựa trên delay trước đó và một khoảng ngẫu nhiên, tránh nhịp retry đồng bộ.

Chọn một thuật toán nhất quán và đặt cap rõ ràng. Jitter không thay thế giới hạn số lần thử hoặc retry budget.

### Tôn trọng Retry-After

Server có thể trả Retry-After trong HTTP 429 hoặc 503. Header có thể là số giây hoặc một HTTP-date. Client nên:

- Parse đúng định dạng.
- Không retry sớm hơn thời gian server yêu cầu.
- Kiểm tra thời gian đó có nằm trong deadline và policy của client không.
- Nếu thời gian chờ vượt deadline, trả lỗi cho caller thay vì ngủ quá deadline.
- Vẫn áp dụng giới hạn tải và retry budget sau thời gian chờ.

Không được bỏ qua Retry-After rồi tiếp tục retry với delay ngắn hơn.

## 9. Giới hạn số lần thử và retry budget

Một retry policy phải có giới hạn hữu hạn:

- max_attempts bao gồm cả lần gọi đầu tiên.
- max_elapsed_time hoặc deadline tổng.
- max_backoff để thời gian chờ không tăng vô hạn.
- Chỉ retry các lỗi được phân loại là transient.
- Chỉ retry thao tác có ngữ nghĩa an toàn hoặc có idempotency key.

Ví dụ tối đa 3 attempts nghĩa là một lần gọi ban đầu và tối đa hai lần retry. Đừng gọi đó là “3 retries” nếu cấu hình thực tế chỉ cho tổng cộng 3 lần thử; tên biến phải rõ ràng để tránh sai lệch.

### Retry budget

Retry budget giới hạn tỷ lệ hoặc số lượng request retry so với request gốc trong một khoảng thời gian. Ví dụ service cho phép retry chiếm tối đa 5% số request gốc trong một cửa sổ đo. Khi ngân sách cạn, client trả lỗi thay vì tiếp tục tạo tải.

Retry budget có thể được triển khai theo:

- Token bucket dành riêng cho retry.
- Tỷ lệ retry trên tổng request.
- Giới hạn retry toàn process, tenant hoặc service.
- Giới hạn retry theo dependency để một backend lỗi không làm ảnh hưởng mọi dependency khác.

Budget cần được quan sát bằng metric. Nếu retry rate tăng đột biến, đó có thể là tín hiệu sự cố hoặc timeout được cấu hình quá chặt.

## 10. Tránh retry amplification qua nhiều tầng

Nếu nhiều lớp đều retry độc lập, số lần gọi downstream có thể nhân lên:

~~~text
API gateway: 3 attempts
  -> Service A: 3 attempts mỗi lần gateway gọi
      -> Service B: 3 attempts mỗi lần A gọi

Số lần Service B có thể nhận: 3 × 3 × 3 = 27
~~~

Một lỗi nhỏ ở backend có thể tạo ra 27 lần công việc cho mỗi request gốc. Nếu nhiều client đồng thời, amplification còn lớn hơn.

Nguyên tắc thiết kế:

1. Chọn một tầng sở hữu retry cho một dependency call.
2. Các tầng khác truyền lỗi và deadline, không retry lại mù quáng.
3. Nếu nhiều tầng bắt buộc retry, phải tính tổng số attempts và deadline chung.
4. Gắn request ID/correlation ID và attempt number vào log.
5. Theo dõi số request gốc so với số lần gọi downstream thực tế.

## 11. Circuit breaker

Circuit breaker ngăn client liên tục gọi một dependency đang lỗi:

~~~text
             lỗi vượt ngưỡng
       +-------------------------+
       |                         v
   +--------+                +--------+
   | CLOSED |                |  OPEN  |
   +--------+                +--------+
       ^                         |
       |                         | hết thời gian nghỉ
       |                         v
       |                    +-----------+
       +---- probe thành công| HALF-OPEN |
                            +-----------+
                                  |
                                  +-- probe thất bại -> OPEN
~~~

- **Closed:** request được phép đi qua; breaker theo dõi lỗi.
- **Open:** từ chối nhanh hoặc chuyển sang fallback trong thời gian nghỉ.
- **Half-open:** chỉ cho một số probe giới hạn để kiểm tra dependency đã phục hồi chưa.

Circuit breaker giảm request vô ích, giải phóng tài nguyên client và giúp backend có thời gian phục hồi. Nó không thay retry, timeout hoặc load limit; cần phối hợp với các cơ chế này.

Không nên mở breaker chỉ dựa trên một lỗi đơn lẻ nếu traffic thấp hoặc lỗi là lỗi nghiệp vụ. Dùng cửa sổ đo, số mẫu tối thiểu và phân loại lỗi phù hợp. Thành công ở half-open sẽ đóng breaker; thất bại sẽ mở lại theo thời gian nghỉ có kiểm soát.

## 12. Giới hạn tải: concurrency, rate và queue

Ba loại giới hạn thường bị nhầm:

- **Concurrency limit:** số request đang xử lý đồng thời.
- **Rate limit:** số request hoặc lượng dữ liệu được phép trong một đơn vị thời gian.
- **Queue limit:** số request hoặc byte được phép chờ trước khi xử lý.

Ví dụ một service có thể cho tối đa 100 request đang chạy, tối đa 500 request/giây và queue chờ tối đa 200 request. Ba con số này bảo vệ tài nguyên theo những cách khác nhau.

### Concurrency limit

Giới hạn concurrency bằng semaphore hoặc connection pool. Khi đã hết slot:

- Chờ trong một queue có giới hạn và timeout ngắn.
- Hoặc từ chối sớm bằng lỗi overload phù hợp.
- Không tạo queue không giới hạn.

Queue wait phải được tính vào deadline end-to-end. Nếu request chờ hết gần toàn bộ deadline rồi mới bắt đầu xử lý, nó không còn cơ hội hoàn tất.

### Rate limit bằng token bucket

Token bucket cho phép tốc độ trung bình và burst có giới hạn:

- Token được thêm vào theo rate.
- Bucket có capacity giới hạn burst.
- Mỗi request tiêu thụ token theo policy.
- Nếu thiếu token, request chờ có giới hạn hoặc bị từ chối.

Rate limit có thể áp dụng theo IP, user, tenant, API key hoặc dependency. Giới hạn toàn cục giúp bảo vệ service; giới hạn theo tenant giúp một khách hàng không chiếm hết tài nguyên của khách hàng khác.

### Bounded queue và backpressure

Queue cần có giới hạn theo số request, byte hoặc thời gian chờ. Khi queue đầy, hệ thống nên từ chối, shed load hoặc báo backpressure thay vì tiếp tục giữ dữ liệu trong memory.

Với stream hoặc pipeline, backpressure truyền tín hiệu về producer để giảm tốc độ. Với HTTP request/response, có thể trả 429 hoặc 503 cùng Retry-After nếu phù hợp. Client phải tôn trọng phản hồi này và không retry ngay lập tức.

## 13. Giới hạn kích thước và tài nguyên

Giới hạn tải không chỉ là QPS:

| Tài nguyên | Giới hạn có thể cần |
|---|---|
| Request body | Số byte tối đa |
| Response body | Giới hạn bộ nhớ hoặc streaming |
| Header | Tổng kích thước và số lượng header |
| Connection | Số kết nối đồng thời và idle timeout |
| Connection pool | Số connection tối đa và thời gian chờ slot |
| Worker/thread | Số tác vụ đồng thời |
| Queue | Số item, byte và thời gian chờ |
| UDP receive buffer | Dung lượng phù hợp với tốc độ và khả năng xử lý |
| Retry | Attempts, deadline, retry budget |
| Dependency | Concurrency và rate riêng theo backend |

Một request rất lớn có thể tiêu thụ nhiều CPU/memory dù QPS thấp. Vì vậy, rate limit nên kết hợp giới hạn kích thước và concurrency. Với UDP, ứng dụng cần giới hạn kích thước datagram, số message đang reassemble và tổng memory dành cho mỗi peer.

## 14. TCP và UDP trong chính sách retry

### TCP

TCP đảm bảo truyền luồng byte có thứ tự trong phạm vi kết nối nếu kết nối còn có thể phục hồi. TCP retransmission xử lý mất segment; ứng dụng thường không cần tự gửi lại từng byte. Tuy nhiên, TCP không biết một request nghiệp vụ đã được server commit hay chưa.

Khi connect timeout hoặc connection reset:

- Nếu chưa gửi request, có thể thử kết nối lại khi lỗi transient và còn deadline.
- Nếu đã gửi một phần hoặc toàn bộ request, kết quả nghiệp vụ có thể không xác định.
- Nếu thao tác có side effect, cần idempotency key hoặc cơ chế deduplication trước khi retry.
- Không mở vô hạn connection mới khi backend đang quá tải; dùng connection pool, concurrency limit và circuit breaker.

### UDP

UDP không có handshake, ACK, retransmission hay congestion control tích hợp trong giao thức cơ bản. Một ứng dụng UDP muốn độ tin cậy phải tự thiết kế:

- Message ID hoặc sequence number.
- ACK/response và timeout.
- Retry hữu hạn, backoff và jitter.
- Deduplication để loại message trùng.
- Reassembly có giới hạn nếu chia message thành nhiều datagram.
- Congestion control/pacing để không làm quá tải mạng.

Không retry một datagram ngay lập tức chỉ vì chưa thấy response. Response có thể bị trễ, bị lọc hoặc ứng dụng server không được thiết kế để trả lời mọi datagram. Nếu retry tạo bản sao, server cần nhận diện request ID và tránh thực hiện side effect hai lần.

## 15. Ví dụ policy retry có deadline

Ví dụ Python dưới đây minh họa một policy tổng quát. Hàm operation(timeout=...) phải thực sự giới hạn thời gian của **toàn bộ một attempt** trong thư viện/giao thức đang dùng. Không phải mọi HTTP client đều diễn giải một tham số timeout theo cách này; cần adapter phù hợp.

~~~python
import random
import time


class PermanentError(Exception):
    pass


class TransientError(Exception):
    def __init__(self, message, retry_after=None):
        super().__init__(message)
        self.retry_after = retry_after


def call_with_retry(
    operation,
    *,
    total_budget_s=1.5,
    max_attempts=3,
    attempt_timeout_s=0.35,
    base_delay_s=0.05,
    max_delay_s=0.20,
):
    deadline = time.monotonic() + total_budget_s

    for attempt in range(1, max_attempts + 1):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Overall deadline exceeded")

        timeout = min(attempt_timeout_s, remaining)
        try:
            # operation phải thực thi timeout cho toàn attempt.
            return operation(timeout=timeout)
        except PermanentError:
            raise
        except (TransientError, TimeoutError) as exc:
            if attempt == max_attempts:
                raise

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Overall deadline exceeded") from exc

            cap = min(
                max_delay_s,
                base_delay_s * (2 ** (attempt - 1)),
            )
            delay = random.uniform(0.0, cap)  # full jitter

            retry_after = getattr(exc, "retry_after", None)
            if retry_after is not None:
                delay = max(delay, retry_after)

            if delay >= remaining:
                raise TimeoutError(
                    "Insufficient deadline budget for another attempt"
                ) from exc

            time.sleep(delay)

    raise RuntimeError("Unreachable")
~~~

Policy này có các đặc điểm:

- max_attempts=3 nghĩa là tối đa ba lần gọi, tính cả lần đầu.
- Deadline được tính bằng đồng hồ monotonic.
- Mỗi attempt nhận timeout không vượt ngân sách còn lại.
- Backoff tăng theo cấp số nhân và có full jitter.
- Retry-After được tôn trọng như thời gian chờ tối thiểu.
- Không bắt đầu attempt mới nếu thời gian chờ vượt deadline.
- Lỗi được phân loại permanent không bị retry.

Trong production, cần bổ sung retry budget, metric, cancellation và phân loại exception cụ thể. Nếu operation() chỉ giới hạn connect timeout nhưng không giới hạn read/total time, hàm bao ngoài này chưa bảo đảm deadline thực tế.

## 16. Chọn giá trị timeout và retry từ số liệu

Đừng sao chép timeout của một dịch vụ khác. Hãy xem phân bố latency của chính dependency:

1. Đo p50, p90, p95, p99 và timeout rate trong điều kiện tải bình thường.
2. Tách latency theo connect, TLS, queue wait, xử lý backend và response.
3. Xác định SLO của request end-to-end.
4. Dành ngân sách cho từng dependency theo mức quan trọng và số hop.
5. Chạy thử với timeout có giới hạn, quan sát false timeout và resource occupancy.
6. Điều chỉnh theo vùng mạng, loại client và workload nếu có khác biệt thực tế.

Ví dụ nếu p99 của một dependency là 180 ms trong điều kiện bình thường, đặt timeout 50 ms có thể tạo nhiều false timeout. Nhưng đặt 10 giây cho một request có SLO 1 giây cũng không hợp lý. Timeout cần phản ánh phân bố latency, mức biến động chấp nhận được và deadline của caller.

### Không dùng retry để che lỗi kéo dài

Nếu dependency thường xuyên chậm hơn deadline, retry chỉ tăng tải. Cần tìm bottleneck, điều chỉnh capacity, queue, query, connection pool hoặc xử lý overload. Retry dành cho lỗi transient, không thay thế sửa lỗi vận hành.

## 17. Quan sát timeout và retry

Log và metric cần trả lời:

- Request hết timeout ở giai đoạn nào?
- Deadline ban đầu và remaining budget tại mỗi dependency là bao nhiêu?
- Có bao nhiêu attempt cho một request gốc?
- Lỗi nào được retry và lý do gì?
- Retry delay được chọn bao nhiêu; có Retry-After không?
- Retry budget còn bao nhiêu?
- Queue wait, in-flight request và pool utilization thay đổi thế nào?
- Circuit breaker đang closed, open hay half-open?
- Bao nhiêu request bị reject do rate/concurrency/queue limit?

Metric gợi ý:

| Metric | Dùng để phát hiện |
|---|---|
| Request latency histogram | Tail latency và SLO |
| Timeout count theo stage | Nút thắt DNS/connect/read/backend |
| Retry attempts/request | Retry amplification |
| Retry budget remaining | Mức tiêu thụ ngân sách retry |
| Queue depth và queue wait | Tắc nghẽn trước khi xử lý |
| In-flight requests | Saturation/concurrency |
| Rate-limit rejects | Client vượt policy |
| Circuit breaker state | Dependency đang bị cô lập |
| TCP retransmissions/reset | Vấn đề transport |
| UDP loss/timeout | Mất datagram hoặc thiếu phản hồi |

Gắn correlation ID và attempt number vào log. Tránh ghi payload, token hoặc dữ liệu nhạy cảm chỉ để debug retry. Không dùng request ID duy nhất cho mỗi attempt nếu cần gom các lần thử của cùng một ý định; nên có logical operation ID và attempt ID riêng.

## 18. Kiểm thử failure và overload trong lab

Một bài kiểm thử có thể xác nhận policy:

1. Tạo một server test phản hồi bình thường với độ trễ ổn định.
2. Tạo chế độ phản hồi chậm hơn connect/read timeout.
3. Tạo lỗi transient có tỷ lệ kiểm soát, ví dụ trả 503 cho một phần request.
4. Tạo tải đồng thời tăng dần đến concurrency limit.
5. Quan sát attempts, backoff, queue wait, deadline và circuit breaker.
6. Xác nhận request không vượt overall deadline.
7. Xác nhận retry budget ngăn retry tăng vô hạn.
8. Xác nhận request không idempotent không bị thực hiện trùng khi response bị mất.
9. Dừng test nếu ảnh hưởng đến hệ thống ngoài lab.

Có thể dùng tc netem trong lab để thêm delay/loss cho traffic, nhưng cần nhớ qdisc gắn ở egress của interface được cấu hình. Muốn mô phỏng hai chiều phải cấu hình cả hai chiều. Đừng dùng tc để gây loss trên interface production.

### Kịch bản cần kiểm tra

| Kịch bản | Kết quả mong muốn |
|---|---|
| Backend trả 503 một lần rồi phục hồi | Retry hữu hạn có backoff/jitter và thành công nếu còn deadline |
| Backend liên tục timeout | Hết attempts/deadline, breaker có thể mở, không retry vô hạn |
| Client nhận 429 kèm Retry-After | Không retry trước thời gian được yêu cầu |
| Queue đầy | Reject/backpressure rõ ràng, memory không tăng vô hạn |
| POST tạo tài nguyên response bị mất | Retry cùng idempotency key không tạo tài nguyên thứ hai |
| UDP response bị mất | Retry theo request ID, server deduplicate |
| Nhiều client cùng lỗi | Jitter và retry budget giảm đợt retry đồng bộ |

## 19. Những nhầm lẫn thường gặp

- **Timeout không chứng minh thao tác chưa được thực hiện.** Server có thể đã commit nhưng response bị mất.
- **TCP retransmission không phải application retry.** TCP phục hồi segment; ứng dụng quyết định có gửi lại request nghiệp vụ hay không.
- **Socket timeout không luôn là deadline tổng.** Nhiều API giới hạn từng thao tác blocking hoặc khoảng chờ giữa dữ liệu.
- **Retry ngay lập tức có thể khuếch đại sự cố.** Dùng backoff, jitter, attempts hữu hạn và retry budget.
- **Retry chỉ an toàn khi thao tác idempotent hoặc có deduplication.** POST tạo side effect cần idempotency key nếu được hỗ trợ.
- **Max attempts không phải max retries.** Ghi rõ con số có tính lần đầu hay không.
- **Mỗi tầng retry độc lập có thể nhân số lần gọi downstream.** Chọn một tầng sở hữu retry hoặc tính tổng attempts.
- **Retry-After là tín hiệu cần tôn trọng.** Không retry sớm hơn thời gian server yêu cầu.
- **Circuit breaker không thay timeout và load limit.** Nó ngăn gọi dependency đang lỗi nhưng cần phối hợp với deadline và giới hạn concurrency.
- **Rate limit, concurrency limit và queue limit là ba cơ chế khác nhau.** Dùng đúng cơ chế cho tài nguyên cần bảo vệ.
- **Queue không giới hạn không hấp thụ overload vô hạn.** Nó chỉ chuyển overload thành latency và memory pressure.
- **UDP không tự retransmit hoặc congestion control.** Ứng dụng phải tự thiết kế reliability và pacing nếu cần.

## Tự kiểm tra

1. Deadline end-to-end khác connect timeout ở điểm nào?
2. Vì sao phải dùng đồng hồ monotonic để tính remaining budget?
3. Một client timeout sau khi gửi POST tạo đơn hàng. Vì sao retry ngay có thể tạo đơn hàng trùng?
4. Exponential backoff và full jitter phối hợp ra sao?
5. max_attempts=3 thường có nghĩa là bao nhiêu lần gọi tổng cộng?
6. Vì sao retry ở gateway, service A và service B có thể làm backend nhận 27 lần gọi?
7. Circuit breaker có những trạng thái nào và mục đích của half-open là gì?
8. Concurrency limit khác rate limit và queue limit thế nào?
9. TCP retransmission có bảo đảm request nghiệp vụ chưa bị thực hiện trùng không?
10. UDP app cần bổ sung những cơ chế gì nếu muốn retry an toàn?

**Gợi ý trả lời:** (1) Deadline giới hạn tổng thời gian request qua mọi bước; connect timeout chỉ giới hạn thiết lập TCP. (2) Monotonic không bị nhảy theo chỉnh giờ hệ thống, nên đo khoảng thời gian ổn định. (3) Server có thể đã tạo đơn nhưng response bị mất; retry POST có thể tạo đơn thứ hai. (4) Exponential backoff tăng cap theo từng lần thử; full jitter chọn delay ngẫu nhiên từ 0 đến cap để phân tán client. (5) Ba lần gọi tổng cộng, gồm lần đầu và tối đa hai lần retry. (6) Mỗi tầng có thể gọi tầng sau ba lần, nên 3 × 3 × 3 = 27. (7) Closed, open và half-open; half-open cho một số probe giới hạn để kiểm tra phục hồi. (8) Concurrency giới hạn số request đang chạy; rate giới hạn số request theo thời gian; queue giới hạn lượng request đang chờ. (9) Không; TCP chỉ phục hồi byte trong kết nối, còn server có thể đã commit side effect trước khi response bị mất. (10) Request ID, ACK/response, timeout, retry hữu hạn, backoff/jitter, deduplication và congestion control/pacing.
