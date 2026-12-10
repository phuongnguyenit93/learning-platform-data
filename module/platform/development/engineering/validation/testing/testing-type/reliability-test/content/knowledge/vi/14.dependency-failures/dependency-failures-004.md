# Chuỗi gọi nhiều tầng và lỗi lan truyền

Một request của người dùng thường đi qua nhiều dịch vụ trước khi hoàn tất. API gateway có thể gọi order service; order service gọi inventory, pricing và payment; các dịch vụ này lại gọi database, cache hoặc nhà cung cấp bên ngoài. Khi một mắt xích chậm hoặc lỗi, ảnh hưởng có thể lan ngược lên các tầng gọi và lan ngang sang những chức năng khác cùng dùng tài nguyên.

Retry và timeout giúp một lời gọi vượt qua lỗi tạm thời, nhưng khi được cấu hình độc lập ở nhiều tầng, chúng có thể khuếch đại tải đúng lúc hệ thống yếu nhất. Một request ban đầu có thể tạo ra hàng chục hoặc hàng trăm attempt ở các dependency sâu. Timeout dài giữ thread và connection; retry đồng loạt tạo burst; caller tiếp tục thử lại khi server vẫn đang xử lý request cũ. Kết quả là lỗi cục bộ biến thành cascading failure, hàng đợi tăng, tài nguyên cạn và nhiều dịch vụ khỏe cũng bắt đầu thất bại.

Bài học này tập trung vào chuỗi gọi nhiều tầng, cách lỗi lan truyền qua đồ thị phụ thuộc và các cơ chế kiểm soát khuếch đại tải. Mục tiêu là xây dựng kịch bản kiểm thử có thể chỉ ra request nào tạo ra tải ở từng hop, retry phát sinh ở đâu, deadline còn bao nhiêu, tài nguyên nào bị giữ và hệ thống có giới hạn được phạm vi sự cố hay không.

## 1. Chuỗi gọi nhiều tầng và phạm vi lỗi

Một chuỗi gọi nhiều tầng (multi-hop call chain) là đường đi mà một request thực hiện qua nhiều thành phần để hoàn tất một hành trình. Một ví dụ đơn giản:

~~~text
Client
  |
  v
API Gateway
  |
  v
Order Service
  |-------------------|
  v                   v
Inventory Service   Pricing Service
  |                   |
  v                   v
Inventory DB         Pricing DB
  |
  v
Payment Service
  |
  v
Payment Provider
~~~

Trong hệ thống thực tế, một dịch vụ có thể gọi nhiều dependency tuần tự hoặc song song. Một dependency cũng có thể được nhiều luồng nghiệp vụ dùng chung. Do đó, sự cố ở một dịch vụ không chỉ ảnh hưởng request trực tiếp gọi nó mà còn ảnh hưởng mọi nhánh phụ thuộc.

Cần phân biệt:

- **Caller:** thành phần khởi tạo lời gọi.
- **Callee:** thành phần nhận lời gọi.
- **Hop:** một cạnh gọi giữa hai thành phần.
- **Call chain:** chuỗi hop của một request.
- **Fan-out:** một request tạo nhiều lời gọi con.
- **Fan-in:** một thành phần nhận lời gọi từ nhiều caller.
- **Critical path:** đường phụ thuộc quyết định thời gian hoàn tất của hành trình.
- **Shared dependency:** dependency được nhiều hành trình dùng chung.

Một request có thể có fan-out lớn dù số tầng không nhiều. Ví dụ order service gọi 8 dịch vụ định giá hoặc kiểm tra chính sách song song. Ngược lại, một chuỗi có ít nhánh nhưng nhiều hop tuần tự có thể có latency cao vì thời gian từng hop cộng dồn.

## 2. Vì sao lỗi ở một hop có thể lan truyền

Giả sử service B chậm. Service A gọi B và giữ request thread chờ phản hồi. Khi số request chờ tăng, A sử dụng hết thread pool hoặc connection pool. A bắt đầu trả timeout cho gateway. Gateway có thể retry request, làm số lời gọi tới A tăng. Nếu A cũng retry B, tải lên B tăng thêm. Những request không liên quan nhưng dùng chung pool của A có thể bị chậm hoặc thất bại.

Một chuỗi lan truyền thường diễn ra như sau:

1. Dependency bắt đầu chậm hoặc trả lỗi.
2. Caller giữ thread, connection, buffer hoặc slot trong thời gian dài.
3. Số request in-flight và queue depth tăng.
4. Timeout xuất hiện ở caller hoặc phía client.
5. Retry tạo thêm attempt trong khi attempt cũ có thể vẫn đang chạy.
6. Tải mới làm dependency chậm hơn.
7. Các caller dùng chung dependency hoặc tài nguyên cũng suy giảm.
8. Health check, retry và background task có thể tăng tải thêm.
9. Nhiều tầng cùng vượt ngưỡng và outage lan rộng.

Đây là vòng phản hồi dương: lỗi làm tăng tải, tải làm lỗi tăng, rồi lỗi lại kích hoạt thêm retry. Một timeout ở tầng ngoài không chứng minh công việc bên trong đã dừng. Nếu server tiếp tục xử lý sau khi client timeout, retry có thể chạy song song với request cũ và tạo tác động trùng.

## 3. Đọc đồ thị phụ thuộc và xác định blast radius

Trước khi kiểm thử, hãy lập đồ thị gọi của hành trình quan trọng. Mỗi node là một service hoặc dependency; mỗi cạnh ghi hướng gọi, giao thức, timeout, retry policy và tài nguyên dùng chung.

Ví dụ bảng inventory:

| Caller | Callee | Kiểu gọi | Timeout | Retry | Tài nguyên đáng chú ý |
|---|---|---|---|---|---|
| Gateway | Order API | HTTP đồng bộ | 2 giây | 1 lần ở client | Gateway worker |
| Order | Inventory | HTTP đồng bộ | 500 ms | 1 lần | Connection pool |
| Order | Pricing | HTTP đồng bộ | 400 ms | Không | Pricing quota |
| Order | Payment | HTTP đồng bộ | 1 giây | Theo idempotency | Payment sandbox |
| Payment | Provider | HTTP bên ngoài | 700 ms | Có giới hạn | Provider quota |
| Order | Notification | Message bất đồng bộ | Theo broker | Broker redelivery | Queue và consumer |

Các con số chỉ là ví dụ. Cấu hình thật cần được đọc từ ứng dụng, client library, service mesh và gateway; không suy luận timeout/retry chỉ từ sơ đồ kiến trúc.

Với mỗi dependency, xác định:
- Nó có nằm trên critical path không?
- Một lỗi ở đó làm hỏng toàn bộ hành trình hay chỉ một chức năng phụ?
- Có fallback hoặc degraded mode không?
- Nó có được nhiều caller dùng chung không?
- Retry được thực hiện ở caller, proxy, mesh hay callee?
- Timeout có hủy công việc phía server hay chỉ ngừng chờ ở client?
- Tác động của một attempt bị lặp có idempotent không?
- Khi dependency phục hồi, tải backlog và retry có dồn tới cùng lúc không?

Blast radius là phạm vi dịch vụ, request, tenant hoặc người dùng bị ảnh hưởng khi một thành phần lỗi. Đồ thị giúp chọn điểm tiêm lỗi và biết những hành trình nào cần theo dõi trong lúc thử.

## 4. Fan-out làm tăng số lời gọi

Một service có thể gọi nhiều dependency để tạo một response. Nếu một request gọi đồng thời N dependency, số lời gọi con trên mỗi request tăng theo fan-out. Nếu mỗi dependency lại gọi thêm các thành phần khác, tổng số lời gọi ở tầng sâu có thể lớn hơn nhiều số request đầu vào.

Ví dụ một request tìm kiếm gọi 4 dịch vụ xếp hạng, mỗi dịch vụ gọi 2 nguồn dữ liệu. Một request đầu vào có thể tạo:
- 4 lời gọi ở tầng thứ nhất.
- 8 lời gọi ở tầng tiếp theo.
- Tổng cộng 12 lời gọi dependency, chưa tính retry.

Nếu một nhánh lỗi và caller retry toàn bộ workflow, các nhánh đã thành công cũng có thể bị gọi lại. Đây là một lý do cần retry ở phạm vi nhỏ nhất có thể và lưu kết quả từng bước khi có thể.

Không phải mọi fan-out đều xấu. Gọi song song có thể giảm latency tổng thể nếu các nhánh độc lập. Nhưng cần giới hạn concurrency, timeout và số nhánh tùy chọn. Nếu một nhánh optional chậm làm toàn bộ response chờ, có thể chuyển sang fallback hoặc bỏ nhánh đó theo hợp đồng nghiệp vụ.

## 5. Retry nhiều tầng tạo khuếch đại tải

Retry hữu ích khi lỗi ngắn và thao tác có thể thử lại an toàn. Vấn đề xuất hiện khi nhiều tầng cùng retry mà không biết tầng khác cũng đang retry.

Giả sử một request đi qua ba tầng gọi liên tiếp: A gọi B, B gọi C. Mỗi tầng cho phép tối đa 3 attempts, tính cả lần đầu. Nếu mỗi attempt của A kích hoạt một lần thực thi B và mỗi attempt của B có thể gọi C ba lần, một request đầu vào có thể tạo tối đa:

\[
3 \times 3 \times 3 = 27
\]

lời gọi tới C trong trường hợp mọi attempt đều thất bại và mỗi tầng thực hiện đủ số lần thử. Nếu cấu hình “3 retries” nghĩa là 1 lần đầu cộng 3 lần retry, số attempts mỗi tầng là 4 và giới hạn lý thuyết ở C có thể lên tới:

\[
4^3 = 64
\]

Đây là mô hình đơn giản để thấy sự khuếch đại; số thực tế còn phụ thuộc vào lỗi, điều kiện dừng, timeout, fan-out và việc các tầng có retry cùng một thao tác hay không.

Cần ghi rõ cấu hình dùng số lần thử hay số lần retry. “3 attempts” khác “3 retries”. Một sai khác nhỏ trong cách diễn đạt có thể làm số request tăng mạnh khi nhân qua nhiều tầng.

### Ví dụ đếm attempt

Giả sử:
- Gateway retry Order tối đa 2 attempts.
- Order retry Inventory tối đa 3 attempts cho mỗi lần Order chạy.
- Inventory client retry Database tối đa 2 attempts cho mỗi lần Inventory chạy.

Một request gốc có thể tạo tối đa 2 lần gọi Order, 6 lần gọi Inventory và 12 lần gọi Database. Nếu mỗi tầng lại fan-out sang nhiều dependency, số lượng tiếp tục tăng.

Không nên chỉ đo số request ở gateway. Phải đếm attempts ở từng hop và liên kết chúng với cùng trace hoặc request ID để thấy hệ số khuếch đại.

## 6. Timeout không tự hủy công việc phía sau

Timeout thường có nghĩa caller ngừng chờ sau một khoảng thời gian. Nó không tự động bảo đảm callee dừng xử lý. Một HTTP client có thể đóng socket, nhưng server vẫn tiếp tục chạy code, giữ database transaction hoặc gửi request tới dependency tiếp theo.

Các trường hợp cần phân biệt:

- **Connect timeout:** không thiết lập được kết nối trong thời gian cho phép.
- **Read/response timeout:** đã gửi request nhưng không nhận được phản hồi đúng hạn.
- **Request deadline:** thời hạn tổng mà caller cho phép toàn bộ hành trình hoàn tất.
- **Server-side processing timeout:** server tự giới hạn thời gian xử lý.
- **Idle timeout:** kết nối không có hoạt động trong một khoảng thời gian.
- **Queue wait timeout:** công việc chờ trong hàng đợi quá lâu.

Nếu timeout chỉ được áp dụng ở client mà không có cancellation propagation, request phía sau có thể tiếp tục chạy. Khi client retry, hai request cùng thực hiện một nghiệp vụ. Điều này làm tăng tải và có thể tạo dữ liệu trùng.

Cần kiểm tra cancellation xuyên suốt:
1. Caller hết deadline.
2. Caller gửi tín hiệu cancel nếu giao thức và framework hỗ trợ.
3. Callee nhận cancellation và dừng công việc có thể dừng an toàn.
4. Database query hoặc downstream request được cancel khi phù hợp.
5. Transaction rollback hoặc hoàn tất theo semantics đã định.
6. Tài nguyên được giải phóng.
7. Nếu không thể hủy sau khi commit, caller có thể truy vấn kết quả bằng idempotency key.

Không phải mọi thao tác đều có thể hủy giữa chừng. Một giao dịch đã commit không thể được xem là chưa xảy ra chỉ vì phản hồi bị mất.

## 7. Deadline propagation và ngân sách thời gian

Thay vì đặt timeout độc lập cho từng hop, hãy xác định deadline tổng cho hành trình rồi phân bổ ngân sách thời gian cho từng bước. Mỗi tầng phải biết thời gian còn lại để tránh tiếp tục xử lý khi caller đã hết hạn.

Ví dụ hành trình có deadline 2 giây:

| Bước | Ngân sách minh họa |
|---|---:|
| Gateway và xác thực | 150 ms |
| Order xử lý nội bộ | 200 ms |
| Inventory | 350 ms |
| Pricing | 250 ms |
| Payment | 700 ms |
| Dự phòng serialize/return | 200 ms |
| Tổng | 1.850 ms |

Phần còn lại là margin cho biến động. Đây là ví dụ phân bổ, không phải cấu hình phổ quát. Các nhánh chạy song song không nhất thiết cộng latency như bảng; nhưng deadline tổng vẫn giới hạn thời gian hoàn tất toàn hành trình.

Một quy tắc quan trọng: timeout của downstream không nên vượt quá deadline còn lại của caller. Nếu gateway còn 300 ms nhưng Order gọi Payment với timeout 1 giây, Order có thể tiếp tục xử lý sau khi gateway đã trả timeout. Điều này làm request mồ côi và tăng tải.

Khi truyền deadline qua HTTP, gRPC hoặc message metadata, cần:
- Dùng một định dạng rõ và đồng bộ thời gian phù hợp.
- Trừ thời gian đã tiêu thụ ở mỗi hop.
- Giới hạn timeout tối đa ở server để tránh caller gửi deadline vô hạn.
- Dừng retry khi không còn đủ ngân sách.
- Ghi deadline còn lại trong trace hoặc log.
- Xác định hành vi khi header deadline thiếu hoặc không hợp lệ.

Với hệ thống bất đồng bộ, deadline của request tiếp nhận và deadline hoàn tất công việc có thể khác nhau. Cần ghi riêng thời hạn xử lý job và thời hạn phản hồi của API.

## 8. Exponential backoff, jitter và retry đồng loạt

Retry ngay lập tức có thể tạo burst khi dependency vừa gặp lỗi. Nếu hàng nghìn caller cùng timeout và retry sau đúng 1 giây, chúng có thể quay lại cùng lúc và tạo retry storm.

Exponential backoff tăng khoảng chờ sau mỗi lần thử. Ví dụ:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Trong đó \(d_0\) là khoảng chờ ban đầu, \(d_{\max}\) là giới hạn và \(n\) là số lần retry đã thực hiện. Jitter thêm biến thiên ngẫu nhiên để các client không đồng bộ lịch retry.

Một số chiến lược jitter:
- Full jitter: chọn ngẫu nhiên khoảng chờ từ 0 tới backoff cap.
- Equal jitter: giữ một phần cố định và ngẫu nhiên phần còn lại.
- Decorrelated jitter: khoảng chờ mới phụ thuộc khoảng chờ trước đó trong giới hạn.

Cần xác minh semantics của thư viện retry. Một số thư viện tính backoff trước lần thử đầu, một số chỉ áp dụng sau lỗi. Hãy ghi rõ attempt count, delay thực tế và tổng thời gian retry.

Backoff không thay thế retry budget. Nếu request deadline ngắn hơn tổng thời gian backoff, không nên tiếp tục thử. Jitter cũng không cứu được một policy cho phép vô hạn attempts hoặc nhiều tầng cùng retry.

## 9. Chọn lỗi nào được retry

Không phải mọi lỗi đều có thể thử lại. Phân loại lỗi cần dựa trên semantics của thao tác và hợp đồng của dependency.

| Loại kết quả | Retry có thể phù hợp? | Điều kiện |
|---|---|---|
| Connection reset trước khi gửi request | Có thể | Không có tác động nghiệp vụ đã xảy ra |
| DNS/network tạm thời | Có thể | Còn deadline và retry budget |
| HTTP 429 | Có thể | Tuân thủ Retry-After/quota policy |
| HTTP 502/503/504 | Có thể | Thao tác idempotent hoặc có key |
| HTTP 400/401/403 do request/credential | Thường không | Sửa đầu vào hoặc quyền trước |
| HTTP 404 nghiệp vụ | Thường không | Trừ khi tài nguyên có thể xuất hiện theo semantics |
| Timeout sau khi gửi lệnh ghi | Chưa rõ | Phải truy vấn trạng thái hoặc dùng idempotency |
| Validation error | Không | Retry cùng input không thay đổi kết quả |
| Circuit open | Thường không retry ngay | Dùng fallback hoặc chờ theo policy |
| Bulkhead full / admission rejected | Chỉ khi có backoff phù hợp | Không tạo vòng retry gây quá tải caller |

Retry một thao tác không idempotent có thể tạo tác động trùng. Ví dụ, gửi lệnh charge thanh toán rồi timeout không cho biết provider đã xử lý hay chưa. Trước khi thử lại, cần tra cứu bằng transaction ID hoặc gửi cùng idempotency key nếu provider bảo đảm semantics đó.

## 10. Retry budget và giới hạn tổng số lần thử

Retry budget giới hạn phần tải bổ sung do retry tạo ra. Có thể đặt theo tỷ lệ retry trên tổng request, số retry tối đa trong một khoảng thời gian, hoặc ngân sách riêng cho dependency.

Ví dụ một policy có thể cho phép retry traffic không vượt quá 10% số request gốc trong một cửa sổ. Khi budget cạn, request mới không được retry dù lỗi thuộc loại có thể retry; hệ thống trả lỗi có kiểm soát hoặc fallback.

Các dạng budget:
- **Per-request attempt limit:** giới hạn attempts cho một request.
- **Per-client retry budget:** giới hạn retry của một process hoặc client pool.
- **Per-dependency budget:** giới hạn retry tổng tới một dependency.
- **Global retry budget:** giới hạn retry trên toàn cụm hoặc toàn dịch vụ.
- **Time budget:** chỉ retry nếu còn đủ deadline.
- **Concurrency budget:** giới hạn số retry đang in-flight.

Nếu mỗi instance có retry budget độc lập, autoscaling có thể làm tổng retry budget tăng cùng số instance. Cần hiểu phạm vi áp dụng. Một giới hạn 10% ở mỗi pod không đồng nghĩa giới hạn 10% trên toàn service nếu số pod tăng nhanh.

Theo dõi retry ratio, retry success ratio, attempts per original request và retry budget exhaustion. Nếu retry success thấp trong khi retry volume cao, policy có thể đang tiêu tốn năng lực mà không giúp phục hồi.

## 11. Chọn một tầng chịu trách nhiệm retry

Nhiều tầng cùng retry là nguyên nhân phổ biến gây khuếch đại. Với mỗi thao tác, xác định tầng nào sở hữu retry policy và tầng khác chỉ truyền kết quả hoặc retry theo một điều kiện được phối hợp.

Ví dụ:
- Client bên ngoài có thể retry request đọc idempotent theo một policy nhỏ.
- Gateway có thể không retry toàn bộ workflow nếu Order đã bắt đầu xử lý.
- Order có thể retry một lời gọi Inventory cụ thể với deadline còn lại.
- Payment client có thể dùng idempotency key và tra cứu trạng thái trước khi retry.
- Service mesh không nên tự động retry mọi POST nếu không hiểu semantics nghiệp vụ.

Không nhất thiết chỉ có một retry trong toàn hệ thống, nhưng cần tránh các policy độc lập không có giới hạn tổng. Nếu nhiều tầng phải retry, hãy phân bổ attempt budget chung và truyền deadline/correlation metadata xuyên suốt.

Một cách kiểm thử hữu ích là cố ý cấu hình retry ở nhiều tầng trong môi trường thử, đếm số attempt thực tế, sau đó tắt từng lớp để xác định nguồn khuếch đại. Kết quả nên cho thấy tầng nào tạo attempt, tầng nào có thể dừng và tổng tải thay đổi ra sao.

## 12. Kết hợp retry với circuit breaker và bulkhead

Retry giúp vượt qua lỗi ngắn; circuit breaker ngăn gọi liên tục tới dependency đang suy giảm; bulkhead giới hạn tài nguyên dành cho một dependency. Ba cơ chế bổ trợ nhau nhưng phải phối hợp.

Một luồng bảo vệ minh họa:

~~~text
Incoming request
      |
      v
Deadline / admission control
      |
      v
Bulkhead: giới hạn in-flight
      |
      v
Circuit breaker: kiểm tra trạng thái
      |
      v
Retry policy: attempt + backoff + budget
      |
      v
Per-attempt timeout
      |
      v
Dependency
~~~

Thứ tự thực tế phụ thuộc framework và semantics mong muốn. Ví dụ, nếu breaker bọc retry, nó có thể chỉ quan sát kết quả cuối của cả chuỗi attempts. Nếu retry bọc breaker, mỗi attempt có thể đi qua breaker riêng. Phải kiểm tra đúng cách thư viện tính failure và latency.

Các điều kiện cần kiểm chứng:
- Circuit OPEN ngăn retry tiếp tục gọi dependency.
- Retry không giữ bulkhead permit trong thời gian backoff nếu thiết kế không yêu cầu.
- Mỗi attempt có timeout và deadline còn lại.
- Số request in-flight không vượt concurrency limit.
- Lỗi circuit-open không kích hoạt retry loop ở caller.
- Khi dependency phục hồi, probe và traffic bình thường không tạo burst.

## 13. Bulkhead và giới hạn concurrency theo dependency

Một dependency chậm có thể giữ hết thread hoặc connection nếu mọi luồng dùng chung pool. Bulkhead chia tài nguyên thành các vùng giới hạn để lỗi ở một dependency không chiếm toàn bộ năng lực của service.

Có thể tách theo:
- Dependency endpoint.
- Loại nghiệp vụ.
- Tenant hoặc nhóm ưu tiên.
- Thread pool hoặc executor.
- Connection pool.
- Semaphore giới hạn in-flight requests.
- Queue riêng với dung lượng giới hạn.

Ví dụ, Order service có thể cấp tối đa 40 concurrent calls cho Inventory, 20 cho Pricing và 10 cho Payment. Các giới hạn cần dựa trên capacity thực tế và latency mục tiêu. Không nên chọn số tùy ý rồi xem là bảo đảm.

Khi bulkhead đầy, hệ thống nên từ chối sớm, trả fallback hoặc xếp hàng có giới hạn theo hợp đồng. Không tạo queue vô hạn. Queue quá dài chỉ chuyển overload thành latency và giữ tài nguyên lâu hơn.

## 14. Queue và retry bất đồng bộ

Với công việc bất đồng bộ, broker có thể redeliver message sau timeout hoặc consumer failure. Đây cũng là một dạng retry và có thể tạo khuếch đại nếu nhiều message cùng được giao lại khi dependency chậm.

Cần xác định:
- Delivery semantics: at-most-once hay at-least-once.
- Visibility timeout hoặc acknowledgment deadline.
- Consumer concurrency và prefetch.
- Retry delay và số lần giao lại.
- Dead-letter policy.
- Idempotency key hoặc deduplication.
- Backpressure khi dependency chậm.
- Cách xử lý message đã nhận nhưng chưa commit.

Nếu consumer xử lý message lâu hơn visibility timeout, broker có thể giao lại message trong khi consumer đầu vẫn chạy. Hai consumer cùng xử lý một nghiệp vụ có thể tạo duplicate. Cần đặt timeout, lease/visibility và xử lý idempotent phù hợp.

Khi dependency phục hồi, không tăng consumer concurrency đột ngột nếu backlog lớn. Ramp-up có kiểm soát và theo dõi oldest message age, retry count và downstream saturation.

## 15. Cancellation, idempotency và kết quả không chắc chắn

Một trong những trường hợp nguy hiểm nhất là timeout sau khi callee đã thực hiện tác động nhưng trước khi caller nhận response. Caller thấy timeout và không biết thao tác đã thành công hay chưa.

Ví dụ:
1. Client gửi lệnh thanh toán.
2. Payment service gọi provider.
3. Provider đã ghi nhận giao dịch.
4. Response bị mất trên đường về.
5. Client timeout và retry.
6. Nếu không có idempotency hoặc tra cứu, provider có thể xử lý charge lần thứ hai.

Một thiết kế an toàn cần:
- Idempotency key ổn định qua mọi retry của cùng một business operation.
- Transaction ID có thể tra cứu.
- Lưu trạng thái request trước khi gửi downstream nếu cần.
- Phân biệt FAILED với UNKNOWN.
- Có cơ chế reconciliation cho giao dịch không rõ kết quả.
- Không tạo key mới khi retry cùng một thao tác.
- Định nghĩa thời gian lưu key và hành vi khi key hết hạn.

Cancellation cũng cần cẩn trọng. Nếu request bị cancel trước khi bắt đầu tác động, có thể dừng ngay. Nếu đã commit, cancellation không xóa tác động. API phải cho phép caller truy vấn kết quả bằng ID thay vì giả định timeout đồng nghĩa thất bại.

## 16. Thiết kế kịch bản kiểm thử chuỗi gọi nhiều tầng

Một kịch bản nên bắt đầu từ hành trình nghiệp vụ và đồ thị phụ thuộc, sau đó xác định điểm tiêm lỗi, tải, timeout và tiêu chí quan sát.

Các bước:

1. Chọn hành trình có nhiều hop hoặc fan-out.
2. Vẽ call graph với caller/callee và shared dependency.
3. Ghi timeout, retry, deadline, concurrency limit và idempotency của từng hop.
4. Chạy baseline với tải đại diện.
5. Tiêm lỗi tại một dependency: latency, timeout, 5xx hoặc connection reset.
6. Duy trì tải đủ để quan sát retry, in-flight và queue.
7. Thu trace và đếm attempt tại từng hop.
8. Xác minh circuit breaker, retry budget và bulkhead.
9. Gỡ fault, quan sát recovery và backlog.
10. Đối soát trạng thái nghiệp vụ và phân loại kết quả.

Chỉ thay đổi một biến trong lượt đầu để xác định quan hệ nhân quả. Sau đó có thể thử phối hợp nhiều lỗi như dependency chậm cùng lúc với tải đỉnh, nhưng phải có giả thuyết riêng và baseline phù hợp.

## 17. Các kịch bản fault cần bao phủ

| Kịch bản | Fault | Điều cần quan sát |
|---|---|---|
| Dependency chậm | Tăng latency nhưng vẫn trả thành công | Slow-call, deadline còn lại, thread/connection bị giữ |
| Timeout trước khi xử lý | Không thiết lập được kết nối | Retry có giới hạn, không tạo request mồ côi |
| Timeout sau khi commit | Làm mất response sau tác động | Idempotency, UNKNOWN state và reconciliation |
| 5xx ngắn | Một burst lỗi có kiểm soát | Backoff, jitter và retry budget |
| 429/quota | Dependency giới hạn tốc độ | Retry-After và admission control |
| Connection reset | Ngắt kết nối giữa chừng | Phân biệt lỗi trước/sau khi gửi request |
| Fan-out một nhánh lỗi | Một dependency trong nhóm song song chậm | Có bỏ nhánh optional hoặc fallback không |
| Shared dependency lỗi | Dependency được nhiều service dùng chung suy giảm | Blast radius và bulkhead isolation |
| Broker redelivery | Consumer xử lý lâu hơn ack/visibility deadline | Duplicate handling và queue backlog |
| Dependency phục hồi | Gỡ fault sau một khoảng lỗi | Retry burst, probe và ramp-up |

Với từng kịch bản, ghi trước điều kiện dừng. Ví dụ, dừng nếu queue vượt ngưỡng an toàn, retry ratio tăng quá mức, giao dịch không rõ kết quả vượt giới hạn hoặc telemetry mất khả năng phân biệt attempt.

## 18. Ví dụ: order workflow gọi Inventory, Pricing và Payment

Giả sử một request tạo đơn đi qua:
- Gateway gọi Order.
- Order gọi Inventory để giữ hàng.
- Order gọi Pricing để tính giá.
- Order gọi Payment để ủy quyền.
- Payment gọi provider bên ngoài.

Inventory và Pricing được gọi song song; Payment chỉ bắt đầu sau khi hai bước đó đạt.

Kịch bản kiểm thử:
1. Tạo order ID và idempotency key riêng.
2. Chạy workload ổn định và ghi baseline.
3. Tiêm latency 800 ms vào Payment Provider.
4. Xác minh Payment timeout/deadline theo cấu hình.
5. Đếm attempts ở Gateway, Order, Payment và Provider.
6. Theo dõi Inventory reservation có bị lặp do retry toàn workflow không.
7. Xác minh circuit breaker hoặc retry budget ngăn tải tăng không kiểm soát.
8. Gỡ fault và quan sát provider phục hồi.
9. Tra cứu trạng thái payment trước khi thử lại giao dịch chưa rõ.
10. Đối chiếu order, inventory và payment ledger.

Điều kiện đạt:
- Tổng attempts nằm trong giới hạn đã định.
- Retry không nhân bản reservation hoặc payment.
- Deadline được truyền và tôn trọng qua các hop.
- Một dependency chậm không làm cạn tài nguyên cho chức năng khác.
- Request hết hạn không tiếp tục tạo công việc mồ côi không kiểm soát.
- Giao dịch có kết quả cuối rõ hoặc trạng thái UNKNOWN có thể đối soát.
- Sau phục hồi, queue và retry không tạo burst vượt capacity.

## 19. Đo hệ số khuếch đại tải

Để biết retry có khuếch đại bao nhiêu, cần đo số request gốc và số attempt ở từng dependency.

Một số chỉ số:
- Original request count.
- Attempt count theo dependency và hop.
- Retry count và retry ratio.
- Attempts per original request.
- Retry success ratio.
- Timeout count theo từng lớp.
- Request in-flight và queue depth.
- Deadline remaining tại thời điểm gọi downstream.
- Cancelled request và downstream work còn chạy.
- Circuit breaker open count và bulkhead rejection.
- Dependency saturation và latency histogram.

Có thể tính hệ số khuếch đại ở một hop:

\[
A_h = \frac{\text{Attempts tại hop }h}{\text{Original requests liên quan}}
\]

Ví dụ, 1.000 request gốc tạo 2.400 attempts tới Payment Provider thì hệ số ở hop đó là 2,4. Chỉ số này cần tính trên cùng cửa sổ và cùng phạm vi request; không trộn các request nền không thuộc thí nghiệm.

Cũng có thể tính tổng attempt amplification bằng tổng số attempts qua các hop chia cho số request gốc, nhưng cần ghi rõ mẫu số và phạm vi. Không so sánh số này giữa hai hệ thống nếu cách đếm attempt khác nhau.

## 20. Trace và log để nối các hop

Distributed tracing giúp nối request qua nhiều service. Mỗi hop nên tạo span con và giữ trace context khi gọi downstream. Khi retry, cần phân biệt từng attempt bằng span riêng hoặc thuộc tính attempt number.

Các trường hữu ích:
- trace_id và span_id.
- parent_span_id.
- service.name và dependency.name.
- operation hoặc route.
- attempt number và retry reason.
- timeout/deadline và deadline remaining.
- status/error type.
- retry delay và budget state.
- idempotency key hash hoặc transaction reference an toàn.
- cancellation reason.
- run ID/scenario ID trong môi trường test.

Không ghi secret, token hoặc dữ liệu cá nhân nhạy cảm vào trace. Với idempotency key, có thể ghi hash hoặc correlation reference thay vì giá trị gốc.

Trace sampling cần đủ để quan sát các lỗi hiếm và request retry nhiều lần. Nếu chỉ sample request thành công, nhóm có thể bỏ lỡ chính chuỗi gây cascading failure. Dùng tail-based sampling hoặc tăng sampling có giới hạn trong cửa sổ thử nếu hạ tầng hỗ trợ.

## 21. Đặt ngưỡng dừng và tiêu chí PASS/FAIL/INCONCLUSIVE

Một reliability test cần dừng an toàn khi tải hoặc tác động vượt phạm vi. Xác định trước:
- Maximum in-flight requests.
- Maximum retry ratio.
- Maximum queue depth và oldest message age.
- Maximum dependency latency hoặc error rate.
- Resource saturation threshold.
- Số giao dịch UNKNOWN tối đa.
- Deadline tổng và thời lượng fault.
- Điều kiện kill switch và cleanup.

Phân loại kết quả:
- **PASS:** lỗi được cô lập; attempt amplification, latency, queue và tài nguyên nằm trong ngưỡng; nghiệp vụ giữ đúng bất biến; recovery đạt.
- **FAIL:** retry/timeout làm khuếch đại vượt budget, lỗi lan sang hành trình khác, dữ liệu trùng/sai hoặc SLO không đạt.
- **INCONCLUSIVE:** generator không đạt tải, fault không được xác nhận, trace thiếu để nối hop hoặc có nhiễu từ thí nghiệm khác.
- **ABORTED:** test dừng theo safety guard; ghi rõ nguyên nhân và trạng thái cleanup.

Không coi việc service trả 503 là tự động PASS. Từ chối sớm có thể bảo vệ hệ thống, nhưng phải xác minh đúng request bị từ chối, hành trình nào còn hoạt động và người dùng nhận được trạng thái phù hợp.

## 22. Ví dụ cấu hình policy trung lập

Đoạn YAML dưới đây chỉ minh họa các quyết định cần quản lý, không phải schema của một thư viện cụ thể:

~~~yaml
dependency_call:
  name: payment-provider
  deadline_propagation: true
  total_request_deadline_ms: 1800
  per_attempt_timeout_ms: 500

  retry:
    max_attempts: 2
    retryable:
      - connection_reset_before_send
      - http_503
      - http_429_with_retry_after
    backoff:
      strategy: exponential
      initial_delay_ms: 80
      max_delay_ms: 250
      jitter: full
    retry_budget:
      max_ratio_percent: 10
      scope: dependency

  concurrency:
    max_in_flight: 20
    queue_limit: 0

  circuit_breaker:
    enabled: true
    failure_rate_percent: 50
    minimum_calls: 20
    open_wait_ms: 5000

  idempotency:
    required_for_writes: true
    key_scope: business_transaction
~~~

Khi ánh xạ sang cấu hình thực, cần xác minh:
- max_attempts có bao gồm lần đầu không.
- Timeout áp dụng cho mỗi attempt hay toàn chuỗi.
- Backoff có tính vào deadline không.
- 429 có tuân thủ Retry-After không.
- Retry budget có được chia sẻ giữa các instance không.
- Circuit breaker đếm attempt hay kết quả cuối.
- Cancellation có truyền tới server và downstream không.
- Queue limit bằng 0 có nghĩa từ chối ngay hay dùng cấu hình mặc định.

## 23. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phát hiện |
|---|---|---|
| Retry ở mọi tầng không có budget chung | Khuếch đại số attempts theo cấp số nhân | Trace và attempt count theo hop |
| Timeout chỉ ở client | Công việc phía server tiếp tục sau khi caller bỏ cuộc | Theo dõi request mồ côi và downstream work |
| Timeout từng hop độc lập | Tổng thời gian vượt deadline người dùng | Đo deadline remaining xuyên chuỗi |
| Retry thao tác ghi không idempotent | Giao dịch hoặc side effect trùng | Đối soát transaction ID và ledger |
| Retry ngay không jitter | Retry storm đồng thời | Histogram retry delay và request rate |
| Retry khi circuit OPEN | Tạo vòng lặp lỗi nhanh ở caller | Đếm circuit-open response và retry |
| Queue vô hạn | Backlog và latency tích tụ | Queue depth và oldest age |
| Không giới hạn concurrency | Một dependency chậm chiếm hết tài nguyên | In-flight, pool saturation và bulkhead |
| Retry cả nhánh đã thành công | Tăng tải và side effect không cần thiết | Span theo nhánh fan-out |
| Không truyền cancellation | Request hết hạn vẫn tiếp tục xử lý | Correlate cancel với downstream completion |

## 24. Checklist hoàn tất kiểm thử

- [ ] Đã vẽ call graph và xác định critical path, fan-out, fan-in.
- [ ] Đã liệt kê timeout, retry và concurrency policy tại từng hop.
- [ ] Đã phân biệt attempts với retries và xác định số lần thử tối đa.
- [ ] Đã tính nguy cơ khuếch đại khi nhiều tầng cùng retry.
- [ ] Đã xác minh deadline được truyền và giảm dần qua các tầng.
- [ ] Đã kiểm tra timeout có hủy hoặc dừng công việc phía server khi phù hợp.
- [ ] Đã phân loại lỗi có thể retry và lỗi không được retry.
- [ ] Đã dùng idempotency cho thao tác ghi và đối soát kết quả không rõ.
- [ ] Đã giới hạn retry budget, backoff, jitter và tổng thời gian.
- [ ] Đã kiểm tra circuit breaker, bulkhead và admission control phối hợp.
- [ ] Đã kiểm tra fan-out và tránh retry lại nhánh đã hoàn tất.
- [ ] Đã kiểm tra queue redelivery, visibility timeout và consumer idempotency.
- [ ] Đã thu attempt count, retry ratio, deadline remaining và trace theo hop.
- [ ] Đã đặt safety guard, ngưỡng dừng và cleanup.
- [ ] Đã đối chiếu dữ liệu, SLI/SLO và trạng thái cuối sau recovery.
- [ ] Kết luận phân biệt rõ PASS, FAIL, INCONCLUSIVE và ABORTED.

Chuỗi gọi nhiều tầng làm cho một lỗi cục bộ có thể trở thành sự cố toàn hành trình. Retry có thể giúp vượt lỗi ngắn nhưng cũng nhân số lời gọi; timeout có thể bảo vệ caller nhưng không tự dừng công việc phía sau; fan-out làm tăng tải theo nhánh và các dependency dùng chung mở rộng blast radius. Khi deadline, retry budget, idempotency, bulkhead và circuit breaker được phối hợp xuyên các hop, hệ thống có thể giới hạn khuếch đại và giữ lỗi trong phạm vi đã thiết kế.
