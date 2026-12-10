# Thiết kế timeout theo thao tác và toàn bộ chuỗi xử lý

Timeout là giới hạn thời gian mà một thao tác được phép chờ hoặc tiếp tục tiêu thụ tài nguyên. Trong hệ thống phân tán, một request thường đi qua nhiều bước: nhận kết nối, xác thực, lấy connection từ pool, gọi dịch vụ phụ trợ, truy vấn database, ghi message và tổng hợp kết quả. Nếu mỗi bước tự đặt timeout độc lập mà không xét thời gian của toàn bộ chuỗi, request có thể kéo dài quá lâu, giữ thread và connection sau khi caller đã bỏ cuộc, hoặc bị timeout ở một tầng trong khi tầng khác vẫn tiếp tục xử lý.

Thiết kế timeout đáng tin cậy cần bắt đầu từ yêu cầu nghiệp vụ, phân loại thao tác và lập ngân sách thời gian end-to-end. Sau đó, từng thao tác con nhận giới hạn phù hợp với phần ngân sách còn lại, có hành vi rõ khi hết hạn và có thể giải phóng tài nguyên. Bài học này thuộc module kiểm thử độ tin cậy, tập trung vào timeout của dependency, quá tải, tính nhất quán dữ liệu, SLI/SLO và bằng chứng phục hồi theo RTO/RPO.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt timeout kết nối, timeout đọc/ghi, timeout lấy tài nguyên, timeout xử lý và deadline toàn request.
- Phân loại thao tác theo đặc tính latency và yêu cầu nghiệp vụ.
- Thiết kế ngân sách thời gian cho toàn bộ call chain và từng bước tuần tự hoặc song song.
- Chọn timeout cho HTTP/RPC, database, cache, message queue, lock và tác vụ nền.
- Kết hợp timeout với retry, backoff, circuit breaker, cancellation và idempotency.
- Xử lý kết quả chưa rõ khi caller timeout nhưng dependency có thể đã commit side effect.
- Kiểm thử timeout bằng latency injection, dependency outage, queueing và tải kéo dài.
- Đo SLI/SLO, tài nguyên bị giữ sau timeout và khả năng phục hồi theo RTO/RPO.

## 1. Timeout bảo vệ điều gì?

Một request chờ lâu không chỉ làm người dùng phải đợi. Trong thời gian chờ, hệ thống có thể giữ thread, connection, buffer, memory, lock, slot concurrency hoặc message visibility lease. Khi nhiều request cùng chờ dependency chậm, các tài nguyên này tích lũy và tạo hiệu ứng dây chuyền.

Timeout giúp:

- Giới hạn thời gian một thao tác giữ tài nguyên.
- Ngăn request cũ tiếp tục chiếm năng lực khi kết quả không còn hữu ích.
- Giới hạn thời gian chờ dependency và giúp caller có thể chuyển sang fallback.
- Tạo điểm kết thúc rõ ràng cho retry, cancellation và xử lý lỗi.
- Bảo vệ SLO tổng thể khi một bước phụ thuộc bị chậm hoặc không phản hồi.

Timeout quá dài khiến tài nguyên bị giữ lâu, queue tăng và lỗi lan rộng. Timeout quá ngắn lại từ chối thao tác hợp lệ, làm tăng retry và giảm tỷ lệ thành công. Vì vậy, không nên chọn timeout theo cảm tính hoặc dùng một giá trị duy nhất cho mọi thao tác.

### 1.1. Timeout khác deadline

Timeout thường là khoảng thời gian tối đa cho một thao tác, ví dụ chờ kết nối tối đa 200 ms. Deadline là thời điểm muộn nhất mà toàn bộ request hoặc operation cần hoàn tất. Remaining budget là thời gian còn lại trước deadline tại thời điểm hiện tại.

Nếu một request có deadline 1.5 giây, gateway tiêu tốn 100 ms và service xử lý thêm 200 ms, lời gọi tiếp theo chỉ có thể dùng phần ngân sách còn lại sau khi trừ thời gian cần để tổng hợp và trả response. Không được đặt lại timeout 1.5 giây ở mỗi tầng.

### 1.2. Timeout không phải cơ chế hủy chắc chắn

Khi caller hết thời gian chờ, thao tác ở downstream có thể vẫn tiếp tục. Một HTTP client có thể đóng socket nhưng provider vẫn đang xử lý; database có thể đã commit nhưng phản hồi chưa đến; một task Java có thể bỏ qua interrupt. Do đó cần phân biệt:

- Caller ngừng chờ.
- Client gửi yêu cầu hủy.
- Dependency xác nhận thao tác đã dừng.
- Side effect đã commit hay chưa.

Không suy luận rằng timeout đồng nghĩa với rollback. Với thao tác ghi, cần idempotency key, operation ID hoặc cơ chế truy vấn trạng thái để xác định kết quả trước khi retry.

## 2. Phân loại timeout theo thao tác

Một kết nối mạng hoặc thao tác lưu trữ có nhiều pha. Mỗi pha có thể cần timeout riêng, nhưng tổng thời gian phải nằm trong ngân sách của thao tác cha.

| Loại timeout | Giới hạn điều gì? | Ví dụ tình huống |
|---|---|---|
| Connection acquisition | Thời gian chờ lấy connection từ pool | Pool database đã hết connection rảnh |
| Connect timeout | Thời gian thiết lập TCP connection | Host không phản hồi hoặc route lỗi |
| TLS/handshake timeout | Thời gian thương lượng TLS hoặc giao thức | Handshake bị chậm do dependency hoặc chứng thư |
| Write timeout | Thời gian gửi request/body | Socket ghi bị nghẽn hoặc peer không nhận dữ liệu |
| Read/response timeout | Thời gian chờ dữ liệu phản hồi | Provider xử lý lâu hoặc không trả response |
| Idle timeout | Thời gian kết nối không có hoạt động | Connection keep-alive không được sử dụng |
| Query timeout | Thời gian thực thi câu lệnh database | Query chậm hoặc chờ lock |
| Lock wait timeout | Thời gian chờ khóa | Transaction khác đang giữ lock |
| Pool/queue wait timeout | Thời gian chờ slot xử lý | Executor hoặc queue đã bão hòa |
| Request deadline | Tổng thời gian cho toàn bộ request | Caller cần kết quả trong 1.2 giây |
| Business operation timeout | Thời hạn của nghiệp vụ nhiều bước | Thanh toán hoặc xử lý đơn hàng phải hoàn tất trong thời hạn riêng |

Tên và semantics của timeout khác nhau giữa thư viện. Ví dụ, một thư viện HTTP có thể định nghĩa `readTimeout` là thời gian chờ giữa hai lần đọc dữ liệu, không phải tổng thời gian của toàn response. Với streaming, mỗi chunk có thể đến trước khi idle timeout hết, khiến tổng thời gian truyền kéo dài hơn nhiều. Cần đọc đúng hợp đồng của framework và bổ sung deadline tổng nếu cần.

## 3. Phân loại thao tác trước khi đặt timeout

Timeout phải phản ánh tính chất của operation và giá trị của kết quả. Hãy phân nhóm theo latency, kích thước dữ liệu, mức độ quan trọng và khả năng tiếp tục bất đồng bộ.

### 3.1. Thao tác tương tác ngắn

Ví dụ: đọc hồ sơ, kiểm tra quyền, tra cứu trạng thái hoặc xác nhận dữ liệu nhỏ. Caller thường cần kết quả nhanh và có thể retry theo chính sách. Timeout nên được xác định từ latency distribution và SLO, có tính đến gateway, mạng và thời gian xử lý response.

### 3.2. Thao tác ghi quan trọng

Ví dụ: tạo đơn, giữ hàng, thu tiền hoặc cập nhật số dư. Timeout cần đủ cho transaction hợp lệ nhưng phải đi kèm idempotency và khả năng tra cứu trạng thái. Khi hết hạn mà kết quả chưa rõ, trả trạng thái pending/unknown theo hợp đồng thay vì khẳng định thao tác thất bại.

### 3.3. Thao tác nặng hoặc kéo dài

Ví dụ: export dữ liệu, báo cáo, import file hoặc tính toán lớn. Không nên giữ HTTP request mở trong thời gian dài nếu có thể chuyển thành job bất đồng bộ. API nhận việc có timeout ngắn để xác nhận job đã được ghi nhận; job có deadline nghiệp vụ và timeout từng bước riêng.

### 3.4. Streaming và kết nối dài

Ví dụ: WebSocket, server-sent events, streaming response hoặc long polling. Idle timeout dùng để dọn kết nối không còn hoạt động, nhưng không thay thế giới hạn tuổi kết nối hoặc deadline nghiệp vụ. Cần định nghĩa heartbeat, thời gian không có dữ liệu, thời gian tối đa của phiên và cách reconnect.

### 3.5. Tác vụ nền và lịch chạy

Worker cần timeout cho từng lần gọi dependency, từng bước và toàn bộ operation. Một job có thể được retry nhiều lần trong khoảng hạn nghiệp vụ. Khi hết hạn, cần xác định có dead-letter, bù, chuyển xử lý thủ công hay bỏ qua theo chính sách.

## 4. Thiết kế ngân sách timeout end-to-end

### 4.1. Bắt đầu từ SLO của request

Xác định thời gian tối đa caller chấp nhận và percentile cần đáp ứng. Nếu API có SLO p99 dưới 1 giây, timeout tổng không nên đặt quá sát 1 giây nếu cần có chỗ cho xử lý lỗi và trả response. Cũng không nên đặt timeout quá dài khiến request chậm vượt SLO nhưng vẫn giữ tài nguyên.

Đặt deadline tổng dựa trên:

- Yêu cầu trải nghiệm hoặc hợp đồng API.
- Latency baseline và biến thiên theo tải.
- Số bước tuần tự và song song.
- Thời gian xử lý ở gateway, authentication, serialization và response.
- Khả năng fallback hoặc trả kết quả một phần.
- Mức độ an toàn khi hủy operation.

### 4.2. Phân bổ ngân sách cho các bước tuần tự

Với các bước tuần tự, thời gian tiêu tốn cộng dồn. Giả sử request có 1.000 ms:

```text
Tổng deadline: 1000 ms
Gateway/authentication: 100 ms
Order Service logic:    120 ms
Inventory call:         250 ms
Payment call:           300 ms
Response/cleanup:       100 ms
Margin:                 130 ms
```

Đây là ví dụ phân bổ, không phải cấu hình khuyến nghị chung. Nếu Inventory dùng hết 400 ms thay vì 250 ms, Payment không được tiếp tục nhận 300 ms đầy đủ. Service phải tính lại remaining budget và giảm timeout của bước sau hoặc bỏ qua bước không còn đủ thời gian.

### 4.3. Phân bổ ngân sách cho lời gọi song song

Với fan-out, tổng request thường chờ nhánh chậm nhất hoặc chờ quorum. Nếu ba lời gọi chạy song song, không cộng thời gian của cả ba như khi chạy tuần tự, nhưng phải tính thời gian khởi tạo, tổng hợp kết quả và xử lý nhánh bị hủy.

Nếu chỉ cần hai trong ba kết quả, khi đủ quorum có thể hủy nhánh còn lại. Nếu mọi nhánh đều bắt buộc, deadline tổng phải đủ cho nhánh có latency cao nhất trong phạm vi SLO. Kiểm thử cần xác minh nhánh bị hủy không tiếp tục chiếm tài nguyên vô thời hạn.

### 4.4. Công thức timeout cho dependency

Tại thời điểm gọi dependency, tính ngân sách còn lại:

\[
R = D - N - M
\]

Trong đó \(D\) là deadline, \(N\) là thời điểm hiện tại trong cùng miền thời gian, \(M\) là margin cần giữ cho sai số và xử lý sau lời gọi.

Timeout của dependency có thể được giới hạn bởi:

\[
T_{dep} = \min(T_{cap}, R - T_{post})
\]

`T_cap` là giới hạn cục bộ tối đa và `T_post` là thời gian cần cho service cha hoàn tất response/cleanup. Nếu kết quả không dương, không bắt đầu lời gọi mới.

Trong một tiến trình, nên dùng monotonic clock để đo duration và thời gian đã trôi qua. Khi truyền deadline tuyệt đối giữa các máy, cần xem xét clock skew hoặc dùng cơ chế timeout tương đối có semantics rõ ràng theo giao thức/framework. Không để mỗi tầng tự tạo một timeout mới bằng tổng deadline ban đầu.

### 4.5. Dành ngân sách cho cleanup và lỗi

Timeout không nên tiêu thụ toàn bộ thời gian đến mức service không còn thời gian giải phóng tài nguyên hoặc trả lỗi. Dành margin hữu hạn cho:

- Hủy RPC/query hoặc đóng stream.
- Trả connection về pool và giải phóng semaphore/lock.
- Ghi trạng thái hoặc audit cần thiết.
- Tổng hợp lỗi và trả response.

Nếu cleanup cần tiếp tục sau request, chuyển nó thành công việc bền vững riêng. Không giữ thread đồng bộ vô thời hạn chỉ để ghi log hoặc gửi thông báo hậu xử lý.

## 5. Chọn timeout cho từng loại dependency

### 5.1. HTTP và RPC

Một lời gọi HTTP/RPC có thể gồm chờ connection pool, DNS, TCP connect, TLS handshake, gửi request, chờ response header và đọc response body. Đặt riêng timeout cho từng pha khi thư viện hỗ trợ, đồng thời đặt call deadline tổng.

Các nguyên tắc:

- Connection timeout phải ngắn đủ để phát hiện endpoint không thể kết nối.
- Read/response timeout dựa trên latency của operation và remaining budget.
- Write timeout cần xét kích thước request và tốc độ truyền.
- Tổng thời gian của mọi pha không vượt deadline cha.
- Timeout ở proxy/gateway phải tương thích với timeout ở client và upstream.
- Streaming cần idle timeout và maximum duration riêng.

Không cấu hình gateway timeout ngắn hơn mọi downstream timeout mà không xác định hành vi khi gateway đóng kết nối. Nếu gateway trả timeout nhưng backend tiếp tục ghi dữ liệu, caller có thể retry và tạo side effect trùng.

### 5.2. Database

Database thường cần nhiều giới hạn khác nhau:

- Connection pool acquisition timeout: thời gian chờ connection rảnh.
- Connection establishment timeout: thời gian tạo kết nối mới.
- Query/statement timeout: thời gian thực thi câu lệnh.
- Lock wait timeout: thời gian chờ khóa.
- Transaction timeout: thời gian tối đa của toàn transaction.
- Socket/read timeout: thời gian chờ phản hồi từ server.

Query timeout và transaction timeout không hoàn toàn tương đương. Một query có thể dừng nhưng transaction vẫn giữ lock hoặc connection nếu cleanup không chạy đúng. Kiểm thử cần xác minh rollback, giải phóng connection và trạng thái commit thực tế.

Với thao tác ghi, timeout xảy ra khi commit response bị mất có thể để lại kết quả không rõ. Dùng transaction ID, idempotency hoặc truy vấn trạng thái để xác định dữ liệu đã commit chưa trước khi retry.

### 5.3. Cache

Cache thường có latency thấp nhưng vẫn có thể chậm khi failover, network partition, cluster rebalance hoặc connection pool bão hòa. Timeout quá dài cho cache có thể làm request chính bị treo; timeout quá ngắn có thể gây cache miss tăng mạnh và dồn tải sang database.

Kiểm thử cần đo hit/miss, timeout, latency, fallback và tải database khi cache chậm hoặc mất. Nếu fallback đọc database, giới hạn concurrency và admission control để tránh cache outage biến thành database outage.

### 5.4. Message broker

Producer timeout khi gửi message có thể không biết broker đã nhận hay chưa. Consumer timeout có thể xảy ra sau khi xử lý side effect nhưng trước khi ack. Cần phân biệt:

- Publish timeout và kết quả publish chưa rõ.
- Consumer processing timeout.
- Visibility/ack timeout hoặc session timeout.
- Message TTL/expiry và business deadline.
- Timeout khi commit offset hoặc xác nhận transaction.

Dùng message ID, outbox/inbox, deduplication và idempotent consumer để xử lý redelivery. Timeout không được dẫn đến mất message đã commit hoặc xử lý trùng không kiểm soát.

### 5.5. Lock, semaphore và connection pool

Mọi thao tác chờ tài nguyên hữu hạn cần timeout hoặc cơ chế cancellation. Đặt timeout riêng cho acquire lock/semaphore và đo thời gian chờ. Nếu không lấy được slot trong thời hạn, trả lỗi hoặc từ chối sớm thay vì giữ request vô thời hạn.

Không đặt lock wait timeout lớn hơn deadline request. Đồng thời tránh nhả lock quá sớm khi thao tác nghiệp vụ chưa an toàn; timeout phải đi cùng quy tắc rollback hoặc trạng thái pending rõ ràng.

## 6. Timeout, retry và circuit breaker

Timeout xác định khi nào một lần thử kết thúc; retry quyết định có thử lại hay không; circuit breaker quyết định có tiếp tục gọi dependency đang lỗi hay không. Ba cơ chế phải phối hợp.

### 6.1. Chỉ retry lỗi phù hợp

Không phải mọi timeout đều có thể retry. Lỗi connect trước khi gửi request có thể ít mơ hồ hơn timeout sau khi gửi body. Lỗi đọc response sau thao tác ghi có thể xảy ra sau khi provider đã commit. Phân loại theo pha và semantics operation.

Trước khi retry, kiểm tra:

1. Lỗi có khả năng tạm thời không?
2. Thao tác có idempotent hoặc có idempotency key không?
3. Còn đủ remaining budget cho backoff, một lần thử và response không?
4. Retry budget còn không?
5. Circuit breaker có đang mở hoặc provider có đang quá tải không?

### 6.2. Backoff, jitter và retry budget

Backoff tăng dần làm giảm áp lực khi dependency lỗi kéo dài. Jitter phân tán thời điểm retry. Tuy nhiên, thời gian backoff cũng tiêu thụ deadline. Nếu không còn đủ ngân sách, không bắt đầu retry mới.

Retry ở nhiều tầng có thể nhân số lần gọi. Ví dụ client, gateway và SDK đều retry độc lập có thể tạo tải lớn hơn nhiều so với request ban đầu. Cần xác định tầng sở hữu retry policy hoặc dùng retry budget tổng được truyền qua context.

### 6.3. Circuit breaker và fast-fail

Khi dependency có tỷ lệ lỗi hoặc slow-call cao, circuit breaker có thể ngừng gửi request mới trong một khoảng thời gian. Nếu remaining budget đã quá thấp, service cũng có thể từ chối sớm thay vì bắt đầu một lời gọi chắc chắn không thể hoàn tất.

Kiểm thử cần xác minh breaker mở, half-open và đóng lại đúng điều kiện; probe không tạo burst; request bị fast-fail không chiếm thread hoặc connection lâu; và fallback không làm quá tải dependency khác.

## 7. Cancellation và kết quả chưa rõ

### 7.1. Truyền cancellation

Khi deadline cha hết, service cần yêu cầu hủy các thao tác con còn chạy nếu giao thức và thư viện hỗ trợ. Với task nội bộ, dùng cancellation token hoặc interrupt có kiểm soát. Với database, gửi cancel statement nếu driver hỗ trợ và xác minh transaction được rollback hoặc kết thúc đúng trạng thái.

Cancellation là tín hiệu hợp tác, không phải bảo đảm cưỡng bức dừng. Một thư viện có thể bỏ qua interrupt; một provider từ xa có thể tiếp tục xử lý sau khi socket đóng. Vì vậy cần quan sát thời gian từ lúc yêu cầu hủy đến khi tài nguyên thực sự được giải phóng.

### 7.2. Side effect đã commit nhưng response bị mất

Đây là tình huống quan trọng nhất với thao tác ghi. Ví dụ, Payment Service đã thu tiền nhưng response bị mất; Order Service hết timeout và nghĩ thao tác thất bại. Nếu retry không có idempotency, khách hàng có thể bị thu tiền hai lần.

Thiết kế cần:

- Operation ID hoặc idempotency key ổn định qua các lần thử.
- API truy vấn trạng thái theo operation ID.
- Lưu trạng thái pending/confirmed/failed/unknown rõ ràng.
- Reconciliation để đối chiếu dữ liệu authoritative của provider.
- Không đánh dấu thất bại cuối cùng khi kết quả vẫn chưa xác định.

### 7.3. Hết timeout trong workflow nhiều bước

Một workflow có thể đã hoàn tất một số bước trước khi bước tiếp theo timeout. Không thể đơn giản rollback mọi thứ bằng cách dừng request. Cần mô hình trạng thái workflow, compensation hoặc tiếp tục bất đồng bộ. Deadline của request chờ kết quả và deadline nghiệp vụ của workflow có thể khác nhau.

## 8. Thiết kế timeout cho các mẫu xử lý đặc biệt

### 8.1. Fan-out và quorum

Với fan-out, một request gọi nhiều dependency. Nếu cần tất cả kết quả, thời gian hoàn tất phụ thuộc nhánh chậm nhất. Nếu chỉ cần quorum, khi đủ kết quả có thể hủy nhánh còn lại. Giới hạn số nhánh và concurrency để tránh một request tạo quá nhiều lời gọi con.

### 8.2. Streaming và long polling

Read timeout có thể là idle timeout giữa hai chunk; nó không nhất thiết giới hạn tổng tuổi kết nối. Định nghĩa heartbeat, idle timeout, maximum session duration và cách reconnect. Với long polling, timeout server nên ngắn hơn giới hạn của proxy/client một khoảng hợp lý để server có thể trả response có kiểm soát.

### 8.3. Batch và bulk operation

Một batch có thể gồm nhiều item và chạy lâu hơn deadline đồng bộ. Chia batch thành chunk, có checkpoint, giới hạn concurrency và deadline riêng cho từng chunk. Nếu một chunk timeout, cần biết đã xử lý bao nhiêu item và retry có idempotent không.

### 8.4. Tác vụ nền

Worker cần giới hạn cho từng lần gọi dependency, thời gian xử lý message và deadline toàn job. Nếu job cần nhiều lần retry, thời gian tổng phải nằm trong business deadline. Job hết hạn cần chuyển trạng thái rõ ràng, không để queue chứa công việc vô hạn.

## 9. Kiểm thử timeout theo thao tác và call chain

Kiểm thử phải bao phủ từng pha của operation và tổng thời gian end-to-end. Chỉ test một timeout HTTP không chứng minh timeout pool, database, queue và cancellation hoạt động đúng.

### 9.1. Ma trận timeout theo tầng

| Tầng/thao tác | Fault injection | Điều cần xác minh |
|---|---|---|
| Gateway | Thêm delay trước khi forward | Downstream nhận deadline đã giảm; gateway không reset timeout |
| DNS/connect | Làm phân giải hoặc TCP connect chậm | Connect timeout có hiệu lực; request kết thúc trong deadline tổng |
| TLS handshake | Làm handshake chậm hoặc lỗi | Handshake timeout và lỗi chứng thư được phân loại đúng |
| Connection pool | Chiếm hết connection | Acquisition timeout, rejection và metric pool hoạt động |
| HTTP response | Provider delay header/body | Read/response timeout không vượt remaining budget |
| Streaming | Ngừng gửi chunk hoặc heartbeat | Idle timeout và maximum duration hoạt động riêng |
| Database query | Query chậm hoặc chờ lock | Query/lock timeout, cancellation và cleanup connection |
| Transaction commit | Commit thành công nhưng làm mất response | Kết quả được truy vấn/đối soát; retry không tạo ghi trùng |
| Cache | Tăng latency hoặc làm cache unavailable | Fallback có giới hạn, database không bị stampede |
| Message publish | Broker nhận message nhưng response ack bị mất | Producer xác định trạng thái hoặc retry idempotent |
| Consumer | Xử lý lâu hơn ack/visibility timeout | Không xử lý trùng ngoài chính sách; side effect được bảo vệ |
| Lock/semaphore | Giữ lock/slot lâu | Acquire timeout, contention metric và release đúng |
| Fan-out | Một nhánh treo, các nhánh khác nhanh | Quorum/required branch đúng; nhánh thừa được cancel |
| Retry | Dependency trả lỗi tạm thời | Backoff và retry budget nằm trong deadline tổng |
| Shutdown | Dừng service khi request đang chạy | Task được drain/cancel theo thời hạn và không mất trạng thái không rõ |

### 9.2. Ví dụ: request tạo đơn hàng

Giả sử API tạo đơn có deadline 1.5 giây và gọi Customer Service, Inventory Service, Payment Service rồi ghi Order Database.

1. Ghi baseline latency p50/p95/p99 của từng bước, pool wait, database query, tỷ lệ timeout và tỷ lệ giao dịch hoàn tất.
2. Đặt deadline tổng cho API; ghi lại timeout cục bộ của từng dependency và margin dành cho response/cleanup.
3. Làm Customer Service chậm 200 ms, Inventory chậm 300 ms; xác minh timeout của Payment được tính theo ngân sách còn lại.
4. Làm Payment Service chậm vượt thời gian còn lại; xác minh request trả timeout đúng hạn và cancellation được gửi xuống.
5. Cho Payment commit giao dịch rồi làm mất response; xác minh Order Service tra cứu operation ID trước khi retry.
6. Làm database pool hết connection; xác minh acquisition timeout xảy ra trước query timeout và connection không bị giữ vô hạn.
7. Gỡ fault; đối soát đơn, reservation và payment để xác định trạng thái cuối.
8. Đo thời gian từ lúc gỡ fault đến khi success rate, queue và latency trở về baseline.

Tiêu chí đạt: tổng thời gian nằm trong deadline đã định (có xét sai số đo), từng thao tác không vượt timeout được cấp, không có retry khi không đủ ngân sách, tài nguyên được giải phóng và dữ liệu nghiệp vụ không bị mất hoặc nhân đôi.

### 9.3. Kiểm thử timeout gần ranh giới

Chạy các lần thử với latency ngay dưới, xấp xỉ và ngay trên timeout. Điều này giúp phát hiện sai lệch do timer granularity, network overhead, scheduler delay hoặc timeout được áp dụng ở sai pha. Kiểm tra phân bố nhiều lần chạy thay vì chỉ một mẫu.

Nếu timeout là 500 ms, một response đến ở 499 ms có thể vẫn thất bại do phần xử lý sau response chưa được tính. Tiêu chí cần xét toàn bộ thời gian từ lúc bắt đầu operation đến lúc caller nhận kết quả, không chỉ thời điểm socket nhận byte cuối.

## 10. SLI/SLO cho timeout

Đo timeout cần cho biết request có hoàn tất trong thời hạn, tầng nào tiêu tốn ngân sách và tài nguyên có được giải phóng hay không.

Các SLI hữu ích:

- Tỷ lệ request hoàn tất trước deadline theo operation.
- Tỷ lệ timeout theo pha: pool acquisition, connect, handshake, read, query, lock wait và tổng request.
- Phân bố thời gian từng bước và remaining budget khi vào dependency.
- Số request bị timeout ở caller nhưng downstream vẫn tiếp tục xử lý.
- Tỷ lệ cancellation được xác nhận và thời gian giải phóng thread/connection/slot.
- Tỷ lệ retry, số lần gọi thực tế và retry traffic so với request gốc.
- Queue age, message expiry và số job vượt business deadline.
- Số side effect có kết quả chưa rõ và reconciliation mismatch.

SLO nên gắn với capability. Ví dụ, API đọc có thể yêu cầu 99% request hoàn tất trong 800 ms; thao tác ghi có thể yêu cầu response xác nhận hoặc trạng thái pending có thể truy vấn trong 1 giây. Các giá trị cụ thể phải dựa trên yêu cầu nghiệp vụ và baseline, không lấy ví dụ làm cấu hình mặc định.

Không tối ưu bằng cách tăng timeout cho đến khi tỷ lệ timeout giảm. Timeout dài có thể làm latency và resource occupancy tệ hơn. Cần xem cả success rate, latency percentile, queue, pool utilization và kết quả nghiệp vụ.

## 11. RTO, RPO và bằng chứng phục hồi

Timeout là một cơ chế bảo vệ trong vận hành bình thường; RTO/RPO đánh giá khả năng phục hồi khi dependency hoặc dịch vụ bị sự cố kéo dài.

**RTO** là thời gian tối đa chấp nhận để dịch vụ trở lại mức hoạt động đã định nghĩa. Khi dependency liên tục timeout, đo thời gian phát hiện, mở circuit breaker, chuyển sang fallback/provider dự phòng, khôi phục kết nối và xác minh giao dịch thành công.

**RPO** là lượng dữ liệu tối đa có thể mất được chấp nhận. Với thao tác timeout, xác định giao dịch đã commit, chưa commit hay chưa rõ. Đối chiếu transaction log, outbox/inbox, operation ID và dữ liệu authoritative. Không tính mọi request timeout là dữ liệu mất; cũng không giả định mọi request timeout đã rollback.

Bằng chứng cần lưu:

- Deadline tổng, timeout từng thao tác và cấu hình có hiệu lực.
- Trace ID, operation ID, idempotency key và timestamp của các bước.
- Log timeout theo pha, retry, cancellation và breaker transition.
- Pool/queue utilization và thời gian giải phóng tài nguyên.
- Trạng thái transaction, message và side effect chưa rõ.
- Thời điểm dependency phục hồi, backlog drain và SLI ổn định.
- RTO/RPO thực tế, sai lệch so với mục tiêu và quyết định ngoại lệ.

Một bài kiểm thử đạt khi dịch vụ phục hồi trong RTO, dữ liệu đáp ứng RPO, request hết hạn không giữ tài nguyên vô hạn, thao tác ghi có thể truy vết và retry an toàn, còn các số liệu đủ để giải thích tầng nào gây chậm và vì sao hệ thống phục hồi thành công.

## 12. Lỗi thiết kế và kiểm thử thường gặp

- **Dùng một timeout cho mọi thao tác:** không phản ánh latency và giá trị nghiệp vụ khác nhau.
- **Reset timeout ở từng tầng:** tổng thời gian vượt giới hạn caller ban đầu.
- **Chỉ cấu hình read timeout:** bỏ qua pool wait, DNS, connect, handshake và cleanup.
- **Nhầm idle timeout với tổng timeout:** stream có thể kéo dài vô hạn nếu liên tục có dữ liệu.
- **Đặt timeout con dài hơn timeout cha:** downstream tiếp tục giữ tài nguyên sau khi caller đã bỏ cuộc.
- **Retry không xét remaining budget:** tạo thêm tải nhưng không thể hoàn tất trong deadline.
- **Coi timeout là rollback:** side effect có thể đã commit và cần reconciliation.
- **Không hủy thao tác con:** request đã kết thúc nhưng query/RPC vẫn chạy.
- **Không kiểm tra pool acquisition:** request chờ connection lâu trước khi query timeout bắt đầu.
- **Chỉ test một lần gần timeout:** bỏ qua biến thiên scheduler, mạng và tải thực tế.
- **Tăng timeout để che saturation:** queue và tài nguyên bị giữ lâu hơn, làm sự cố nặng thêm.

## 13. Quy trình thực hành tổng hợp

Trước kiểm thử:

1. Liệt kê call chain, thao tác đồng bộ/bất đồng bộ và các tài nguyên phải chờ.
2. Phân loại thao tác theo SLO, độ quan trọng và khả năng hủy.
3. Đặt deadline tổng, timeout theo pha và margin cleanup/response.
4. Xác định retry budget, idempotency, cancellation và xử lý kết quả chưa rõ.
5. Ghi baseline latency, pool, queue và tỷ lệ timeout theo từng tầng.

Trong kiểm thử:

1. Tiêm latency và lỗi tại từng pha: pool, connect, handshake, read, query, lock và queue.
2. Kiểm tra lời gọi tuần tự, song song, fan-out và workflow nhiều bước.
3. Xác minh timeout con không vượt remaining budget và deadline không bị reset.
4. Kiểm tra cancellation, retry, breaker và giải phóng tài nguyên.
5. Tạo tình huống side effect đã commit nhưng response bị mất; đối soát bằng operation ID.

Sau kiểm thử:

1. Gỡ fault và xác minh pool, queue, breaker và dependency trở lại trạng thái ổn định.
2. Đối soát transaction, message và operation chưa rõ kết quả.
3. So sánh SLI/SLO, latency percentile, cancellation latency và RTO/RPO với mục tiêu.
4. Lưu trace, config revision, experiment ID và bằng chứng phục hồi.
5. Cập nhật runbook và cảnh báo cho timeout theo pha, remaining budget thấp và downstream tiếp tục chạy sau deadline.

Thiết kế timeout tốt bắt đầu từ giá trị và thời hạn của từng thao tác, rồi liên kết các giới hạn đó thành một ngân sách end-to-end. Khi mỗi tầng tôn trọng thời gian còn lại, dừng đúng lúc, giải phóng tài nguyên và xử lý an toàn kết quả chưa rõ, hệ thống có thể giữ khả năng đáp ứng ngay cả khi dependency chậm, quá tải hoặc mất kết nối.
# Thiết kế timeout theo thao tác và toàn bộ chuỗi xử lý

Một request nghiệp vụ thường không được xử lý bởi một hàm duy nhất. API có thể xác thực người dùng, lấy dữ liệu từ cache, gọi inventory, kiểm tra hạn mức, ghi database, phát event và chờ một dịch vụ khác xác nhận. Mỗi thao tác có thời gian xử lý và mức độ quan trọng khác nhau. Nếu mỗi lời gọi tự đặt timeout mà không xét thời hạn chung của request, chuỗi xử lý có thể kéo dài vượt thời gian caller chấp nhận. Ngược lại, nếu mọi thao tác dùng một timeout quá ngắn, các bước hợp lệ có thể bị hủy trước khi hoàn tất.

Thiết kế timeout theo thao tác và toàn bộ chuỗi xử lý là việc phân bổ ngân sách thời gian từ deadline đầu cuối xuống từng operation, attempt và dependency. Thiết kế phải tính cả thời gian chờ tài nguyên, kết nối, xử lý, retry, hủy công việc và trả kết quả. Timeout cần bảo vệ tài nguyên khi thành phần chậm, đồng thời giữ đúng semantics nghiệp vụ khi kết quả chưa rõ.

Bài học này trình bày cách mô hình hóa call chain, phân biệt operation timeout với attempt timeout và overall deadline, chia budget cho bước tuần tự/song song, truyền deadline xuyên service, kiểm soát retry, xử lý cancellation và unknown outcome, cùng cách kiểm thử và quan sát toàn chuỗi. Mục tiêu là chứng minh một operation kết thúc trong giới hạn đã cam kết mà không để lại công việc mồ côi hoặc side effect trùng.

## 1. Timeout theo thao tác và timeout toàn chuỗi

Timeout theo thao tác giới hạn một bước cụ thể, ví dụ lấy connection, đọc cache, truy vấn database hoặc gọi payment provider. Timeout toàn chuỗi giới hạn tổng thời gian từ lúc hệ thống nhận operation đến khi trả kết quả hoặc chuyển operation sang trạng thái xử lý bất đồng bộ.

| Loại giới hạn | Phạm vi | Ví dụ |
|---|---|---|
| Resource wait timeout | Chờ tài nguyên cục bộ | Chờ connection pool hoặc worker slot |
| Phase timeout | Một pha mạng | DNS, TCP connect, TLS hoặc đọc response |
| Operation timeout | Một thao tác logic | Kiểm tra inventory |
| Attempt timeout | Một lần gọi trong chuỗi retry | Lần gọi inventory thứ nhất |
| Workflow timeout | Một chuỗi bước nghiệp vụ | Tạo đơn và xác nhận payment |
| Overall deadline | Toàn bộ request từ caller | API phải kết thúc trong 1.5 giây |

Các giới hạn có quan hệ lồng nhau. Attempt timeout không được vượt operation budget còn lại; operation budget không được vượt workflow deadline; workflow không được kéo dài quá caller deadline trừ khi hợp đồng chuyển sang xử lý bất đồng bộ.

### 1.1. Timeout không đồng nghĩa deadline

Timeout thường là một khoảng thời gian chờ được cấu hình cho một lời gọi. Deadline là thời điểm cuối cùng mà operation còn được phép tiếp tục. Khi nhiều bước nối tiếp nhau, deadline giúp mọi bước biết còn bao nhiêu thời gian thay vì mỗi bước bắt đầu một timeout mới.

### 1.2. Timeout không chứng minh operation thất bại

Caller có thể hết thời gian chờ sau khi server đã commit side effect nhưng trước khi response đến. Kết quả khi đó là unknown đối với caller. Với thao tác ghi, cần operation ID hoặc idempotency key ổn định để tra cứu trạng thái trước khi retry.

## 2. Bắt đầu từ hợp đồng của operation

Trước khi chọn số millisecond, xác định operation cần hoàn tất điều gì. Một operation có thể:

- Trả dữ liệu đọc đồng bộ.
- Ghi một thay đổi bền vững.
- Gọi nhiều dependency rồi tổng hợp kết quả.
- Chấp nhận một job vào queue và trả mã theo dõi.
- Chờ một workflow gồm nhiều bước.

Timeout phải gắn với semantics đó. Với API đồng bộ, deadline thường giới hạn thời gian trả response. Với API nhận job, response chỉ cần xác nhận job đã được lưu bền vững; thời gian hoàn tất job có thể dài hơn và có deadline riêng.

### 2.1. Định nghĩa điểm bắt đầu và điểm kết thúc

Ghi rõ thời điểm bắt đầu tính timeout: khi gateway nhận request, khi application handler bắt đầu, hay khi operation được đưa vào queue. Tương tự, định nghĩa kết thúc là response được gửi, transaction commit, hay công việc nền hoàn tất. Nếu các lớp dùng mốc khác nhau, báo cáo latency và SLO sẽ không thể so sánh.

### 2.2. Xác định điều kiện hoàn tất

Một API tạo đơn có thể chỉ được xem là hoàn tất khi order record đã commit và operation status có thể truy vấn. Nếu payment authorization đang unknown hoặc outbox chưa ghi bền vững, trả success sớm có thể vi phạm hợp đồng. Timeout không thể sửa một định nghĩa hoàn tất mơ hồ.

## 3. Mô hình hóa toàn bộ call chain

Liệt kê mọi bước có thể tiêu thụ thời gian:

1. Gateway admission và authentication.
2. Queue hoặc worker scheduling.
3. Validate và xử lý nội bộ.
4. Chờ connection pool hoặc semaphore.
5. DNS, connect và TLS.
6. Gọi dependency và chờ response.
7. Retry/backoff nếu được phép.
8. Ghi transaction hoặc publish event.
9. Chờ các nhánh song song hoàn tất.
10. Serialize và gửi response.

Với từng bước, ghi operation ID, owner của timeout, dependency, số lần gọi tối đa, điều kiện cancel và phần budget được cấp. Call chain cần bao gồm cả proxy, service mesh, SDK và client library vì mỗi lớp có thể có timeout riêng.

~~~mermaid
flowchart TD
    A[Caller deadline starts] --> B[Gateway and application]
    B --> C[Operation A: inventory]
    B --> D[Operation B: pricing]
    C --> E[Join and validate]
    D --> E
    E --> F[Operation C: persist order]
    F --> G[Publish durable event]
    G --> H[Return response]
    C -. retry within budget .-> C
    D -. retry within budget .-> D
~~~

Sơ đồ cần phản ánh dependency thực tế, bao gồm nhánh optional, fallback và bước có side effect. Nếu một bước có thể chạy nền sau response, đánh dấu rõ điểm chuyển từ synchronous operation sang asynchronous workflow.

## 4. Chia budget cho các bước tuần tự

Với các bước phải thực hiện nối tiếp, thời gian tổng là tổng thời gian từng bước, thời gian xử lý nội bộ và overhead:

\[
T_{\text{chain}} \approx \sum_{i=1}^{n} T_i + T_{\text{local}} + T_{\text{overhead}}
\]

Ví dụ, operation có deadline 1.4 giây. Validate và local processing cần 120 ms; inventory có budget 250 ms; payment có budget 450 ms; persist cần 220 ms; serialize/response và reserve cần 360 ms. Tổng các phần phải nằm trong 1.4 giây.

Không chia đều deadline cho mọi bước nếu latency distribution và độ quan trọng khác nhau. Một bước có thể có budget nhỏ vì phản hồi thường nhanh; bước khác cần lớn hơn vì phụ thuộc hệ thống bên ngoài. Tuy nhiên, không để một bước tiêu thụ toàn bộ budget khiến các bước sau không còn thời gian.

### 4.1. Giữ reserve ở cuối chuỗi

Dành một phần ngân sách cho join, validation cuối, commit, serialize, scheduling và trả response. Nếu mọi dependency được phép dùng hết deadline, application có thể không còn thời gian xử lý kết quả dù các dependency trả lời đúng hạn.

### 4.2. Dừng trước khi gọi bước tiếp theo

Trước mỗi operation, tính remaining budget. Nếu phần thời gian còn lại thấp hơn mức tối thiểu cần để thực hiện và trả kết quả, không bắt đầu lời gọi mới. Trả lỗi deadline hoặc chuyển sang trạng thái async theo hợp đồng.

## 5. Chia budget cho các nhánh song song

Nếu nhiều dependency chạy song song và tất cả đều bắt buộc, thời gian chờ thường bị chi phối bởi nhánh chậm nhất:

\[
T_{\text{parallel}} \approx \max(T_1,T_2,\ldots,T_n) + T_{\text{join}}
\]

Nếu chỉ cần một kết quả, hoặc cần một quorum, điều kiện hoàn tất khác đi. Ví dụ, đọc từ ba replica có thể chấp nhận hai phản hồi hợp lệ, nhưng cần định nghĩa cách xử lý replica chậm và cách hủy request thừa.

### 5.1. Hủy nhánh không còn cần thiết

Khi đủ kết quả, hủy các nhánh còn lại nếu operation và client hỗ trợ cancellation. Theo dõi xem server thực sự dừng công việc hay chỉ caller ngừng chờ. Nếu request đã tạo side effect, không được giả định cancellation sẽ đảo ngược side effect.

### 5.2. Fan-out làm tăng xác suất tail latency

Một request gọi càng nhiều dependency thì xác suất ít nhất một nhánh chậm càng tăng. Cần đo cả latency từng nhánh và latency đầu cuối. Không suy ra rằng end-to-end p99 sẽ tốt chỉ vì mỗi dependency riêng lẻ có p99 chấp nhận được.

### 5.3. Optional dependency

Một dependency chỉ phục vụ tính năng best-effort có thể có timeout ngắn hơn và không chặn critical path. Ví dụ, notification có thể được ghi vào outbox và gửi sau. Phân loại critical/optional phải dựa trên business contract, không chỉ dựa trên tiện lợi kỹ thuật.

## 6. Ngân sách phải bao gồm thời gian chờ tài nguyên

Request có thể tiêu thụ deadline trước khi gửi request đến dependency:

- Chờ connection pool.
- Chờ semaphore hoặc bulkhead slot.
- Chờ worker thread.
- Chờ queue nội bộ.
- Chờ rate limiter hoặc admission controller.

Nếu chỉ đặt timeout cho network call, request vẫn có thể chờ pool hoặc worker vô hạn. Mỗi resource wait cần giới hạn và được trừ vào cùng deadline.

### 6.1. Pool acquire timeout

Khi pool cạn, acquire timeout giúp trả lỗi sớm và bảo vệ số lượng request đang chờ. Giá trị nên nhỏ hơn phần budget còn lại cho query/call. Theo dõi pool wait duration, timeout count và active/idle connection.

### 6.2. Queue wait timeout

Một operation có thể chờ trong queue nội bộ trước khi worker bắt đầu. Nếu deadline hết trong queue, worker nên bỏ qua công việc không còn hợp lệ hoặc chuyển sang trạng thái phù hợp. Không xử lý một job đã quá hạn như thể vừa mới được nhận.

### 6.3. Scheduling và runtime pause

GC pause, CPU starvation hoặc event-loop blocking có thể làm timer callback chạy trễ. Đo elapsed time bằng monotonic clock và không chỉ dựa vào thời điểm callback được thực thi.

## 7. Timeout theo từng pha của một dependency call

Một network call có thể gồm:

| Pha | Câu hỏi | Giới hạn cần xác định |
|---|---|---|
| DNS | Resolve hostname mất bao lâu? | Resolver timeout và retry |
| Pool acquire | Có connection sẵn không? | Acquire timeout |
| Connect | TCP handshake có hoàn tất không? | Connect timeout |
| TLS/auth | Handshake và xác thực có hoàn tất không? | TLS/auth timeout |
| Request write | Gửi request có bị nghẽn không? | Write timeout nếu client hỗ trợ |
| First byte | Khi nào nhận response đầu tiên? | Response/header timeout |
| Body read | Đọc toàn bộ body mất bao lâu? | Read/idle và overall call timeout |
| Decode | Deserialize và validate mất bao lâu? | Operation budget và CPU limit |

Tên gọi và semantics khác nhau giữa HTTP client, database driver và RPC framework. Cần kiểm tra đúng thư viện đang dùng. Read timeout có thể là idle timeout giữa hai lần đọc, không phải tổng thời gian đọc body.

## 8. Attempt timeout và operation timeout

Một operation có thể có nhiều attempt. Attempt timeout giới hạn một lần gọi; operation timeout giới hạn toàn bộ lần thử và thời gian backoff.

Ví dụ:

- Operation deadline còn 700 ms.
- Attempt timeout tối đa 250 ms.
- Backoff giữa attempt tối đa 80 ms.
- Reserve cho xử lý kết quả là 100 ms.

Không thể thực hiện ba attempt 250 ms cộng hai backoff 80 ms và reserve 100 ms trong 700 ms. Retry policy phải tính tổng thời gian có thể tiêu thụ, không chỉ số lần thử.

### 8.1. Không cấp lại timeout đầy đủ cho mỗi attempt

Nếu mỗi attempt nhận lại 500 ms dù operation chỉ còn 300 ms, operation sẽ vượt deadline. Mỗi attempt phải dùng min(configured attempt timeout, remaining budget trừ reserve).

### 8.2. Timeout cho retry delay

Backoff cũng tiêu thụ deadline. Nếu thời gian chờ tiếp theo khiến attempt sau không còn đủ budget, dừng retry thay vì ngủ rồi gửi request chắc chắn bị caller bỏ.

## 9. Truyền deadline xuyên qua nhiều service

Khi service A gọi B rồi B gọi C, deadline gốc phải được truyền qua context hoặc metadata chuẩn của giao thức. Mỗi service tính remaining budget và đặt timeout của lời gọi con không vượt giới hạn đó.

\[
T_{\text{remaining}} = T_{\text{deadline}} - T_{\text{now}}
\]

Nếu remaining budget đã hết hoặc nhỏ hơn reserve tối thiểu, service không bắt đầu dependency call mới.

### 9.1. Deadline propagation trong RPC

Với RPC framework hỗ trợ deadline, dùng cơ chế native để server nhận biết thời gian còn lại. Tránh tạo header tùy biến không có quy ước chung giữa các service. Khi qua HTTP proxy hoặc message boundary, ghi rõ cách chuyển tiếp deadline.

### 9.2. Clock skew

Absolute deadline qua nhiều máy cần xét clock synchronization. Remaining duration tránh một số vấn đề wall-clock nhưng phải trừ thời gian đã tiêu thụ tại từng hop. Dùng framework đã chuẩn hóa semantics và monotonic clock trong process để đo duration.

### 9.3. Không reset deadline ở service con

Service có thể có default timeout cho request đến trực tiếp, nhưng khi nhận deadline từ caller, không được âm thầm thay bằng một deadline mới dài hơn. Nếu operation cần chuyển sang async, phải trả acknowledgement theo hợp đồng và tạo deadline riêng cho workflow nền.

## 10. Deadline của request đồng bộ và workflow bất đồng bộ

Không phải mọi công việc cần hoàn tất trước khi HTTP response trả về. Một API có thể:

1. Xác thực request.
2. Ghi job và operation ID bền vững.
3. Đưa job vào outbox/queue trong cùng transaction.
4. Trả 202 Accepted cùng URL hoặc ID để theo dõi.
5. Worker tiếp tục xử lý theo workflow deadline riêng.

Trong trường hợp này, HTTP deadline kết thúc khi job được chấp nhận bền vững. Worker deadline áp dụng cho từng bước và toàn bộ workflow. Không để caller hiểu rằng job đã hoàn tất chỉ vì API trả accepted.

### 10.1. Queue acceptance không phải business completion

Định nghĩa riêng trạng thái accepted, running, succeeded, failed và unknown. Theo dõi job age và deadline. Nếu worker không thể hoàn tất trước workflow deadline, cần retry, compensation hoặc escalation theo policy.

### 10.2. Caller disconnect

Nếu operation đã được commit vào queue, caller disconnect thường không nên hủy job trừ khi hợp đồng cho phép. Ngược lại, một request đọc chưa tạo side effect có thể được cancel khi caller bỏ cuộc.

## 11. Retry có giới hạn trong toàn chuỗi

Retry ở nhiều tầng có thể nhân số attempt. Nếu gateway retry 3 lần, service A retry 3 lần và SDK retry 3 lần, một operation logic có thể tạo nhiều request đến dependency. Xác định một owner chính cho retry và đo attempt amplification.

Retry policy cần:

- Phân loại lỗi transient và permanent.
- Giữ operation ID/idempotency key.
- Có maximum attempts.
- Có exponential backoff và jitter.
- Có retry budget theo operation/dependency.
- Tôn trọng deadline còn lại.
- Không retry khi caller đã cancel.
- Không retry circuit-open rejection quá dày.

### 11.1. Backoff và jitter

Backoff tăng dần giúp giảm áp lực khi dependency đang lỗi. Jitter phân tán thời điểm retry để nhiều caller không gửi lại đồng loạt. Tổng delay vẫn phải nằm trong operation deadline.

### 11.2. Retry amplification

Đo số attempt trên mỗi operation logic. Nếu một request tạo trung bình 4 attempt, dependency có thể nhận tải gấp nhiều lần offered business load. Khi dependency suy giảm, retry amplification có thể tạo positive feedback và làm lỗi kéo dài.

### 11.3. Retry theo loại operation

Read có thể retry nếu còn budget và dữ liệu cho phép. Write cần idempotency hoặc operation lookup. Một payment timeout có thể là unknown outcome; không được retry với key mới. Validation error hoặc permission denied thường không nên retry.

## 12. Cancellation phải đi theo call chain

Khi overall deadline hết, cancellation cần truyền xuống các bước còn chạy:

- Hủy task nội bộ chưa bắt đầu side effect.
- Cancel downstream HTTP/RPC call nếu được hỗ trợ.
- Gửi query cancellation đến database driver.
- Đóng stream hoặc response body.
- Giải phóng semaphore và connection đúng trạng thái.
- Dừng retry timer.
- Ghi nhận công việc không thể cancel và operation ID để reconcile.

Cancellation thường là cooperative. Một thư viện có thể bỏ qua signal hoặc server có thể tiếp tục xử lý sau khi client disconnect. Cần đo thời gian từ cancel request đến lúc công việc thật sự kết thúc.

### 12.1. Orphan work

Orphan work là công việc tiếp tục tiêu thụ tài nguyên dù caller đã hết thời gian chờ. Nhiều orphan task có thể làm worker, database hoặc dependency quá tải. Theo dõi số task còn chạy sau deadline và tuổi của chúng.

### 12.2. Không cancel side effect đã được chấp nhận

Một job đã commit vào durable queue có thể cần tiếp tục sau khi HTTP request hết hạn. Hủy request đồng bộ không có nghĩa xóa job đã được chấp nhận. Phân biệt cancellation của waiter với cancellation của business operation.

## 13. Xử lý kết quả unknown cho thao tác có side effect

Timeout ở ranh giới network tạo ra trạng thái không chắc chắn:

- Request chưa đến server.
- Server nhận nhưng chưa xử lý.
- Server đang xử lý.
- Server đã commit nhưng response bị mất.
- Server trả response nhưng caller không nhận được.

Với thao tác ghi, thiết kế cần operation ID ổn định, idempotency key, endpoint tra cứu trạng thái và reconciliation. Trạng thái nên phân biệt not-started, in-progress, committed, rejected và unknown nếu cần.

Không chuyển unknown thành failed chỉ để đơn giản hóa API. Không tạo operation mới khi chưa tra cứu operation cũ. Nếu provider không hỗ trợ lookup, cần quy trình reconciliation dựa trên reference và audit record.

## 14. Timeout và circuit breaker/bulkhead

Timeout giới hạn thời gian một call; circuit breaker ngừng gửi call khi dependency liên tục thất bại; bulkhead giới hạn số công việc có thể chiếm tài nguyên. Ba cơ chế cần phối hợp:

| Cơ chế | Bảo vệ | Lỗ hổng nếu dùng riêng |
|---|---|---|
| Timeout | Giới hạn thời gian chờ | Nhiều call vẫn có thể cùng chờ đến timeout |
| Circuit breaker | Ngăn call mới khi lỗi liên tục | Call in-flight vẫn có thể bị treo |
| Bulkhead | Giới hạn concurrency/tài nguyên | Request có thể chờ slot nếu thiếu acquire timeout |
| Retry budget | Giới hạn attempt bổ sung | Không thay thế timeout/cancellation |

Một chuỗi an toàn thường có overall deadline, acquire timeout, attempt timeout, retry budget, breaker và concurrency limit. Các ngưỡng phải nhất quán để không tạo retry loop hoặc queue chờ vô hạn.

## 15. Timeout cho database, HTTP/RPC và broker

### 15.1. Database

Đặt giới hạn cho pool acquire, connect, statement/query và transaction. Query timeout không phải lúc nào cũng hủy statement ở server; xác minh driver/database semantics. Transaction dài có thể giữ lock sau khi caller timeout, nên theo dõi lock duration và cancellation result.

### 15.2. HTTP và RPC

Kiểm tra connect, TLS, response header, body read, overall call và deadline propagation. Proxy/service mesh có thể có timeout riêng. Ghi rõ lớp nào kết thúc call trước và tránh cấu hình mâu thuẫn.

### 15.3. Message broker

Publish timeout không chứng minh message chưa được nhận. Dùng message ID ổn định, producer confirmation và idempotent consumer. Với consumer, phân biệt processing timeout với visibility timeout, session timeout hoặc acknowledgement deadline.

### 15.4. Cache và object storage

Cache thường cần timeout ngắn và fallback có kiểm soát. Object storage cần timeout theo kích thước, multipart part, idle duration và overall upload/download. Khi timeout upload, kiểm tra multipart state trước khi gửi lại để tránh orphan part hoặc object không hoàn chỉnh.

## 16. Chọn giá trị dựa trên SLO và latency distribution

Không chọn timeout chỉ bằng latency trung bình. Thu thập phân bố latency theo operation, payload, zone, tải và trạng thái dependency:

- p50 và p90 cho hành vi thường gặp.
- p95/p99 cho tail latency.
- Timeout count và max duration.
- Pool wait, queue wait và server processing time.
- Latency ở tải bình thường, tải cao và recovery.

Timeout quá thấp tạo false timeout và retry không cần thiết. Timeout quá cao giữ tài nguyên lâu, tăng concurrency và làm chậm phát hiện failure. Chọn giá trị dựa trên SLO end-to-end, dependency distribution và phần reserve.

### 16.1. Không dùng timeout để che capacity problem

Nếu latency tăng do saturation, tăng timeout có thể làm nhiều request cùng chờ hơn. Cần xem queueing, pool occupancy, CPU, connection và downstream throughput trước khi nới timeout.

### 16.2. Cấu hình theo operation class

Read đơn giản, query báo cáo, upload lớn và payment write có semantics khác nhau. Có thể nhóm thành operation class có tên, owner và version. Tránh một timeout global cho mọi loại thao tác.

## 17. Quan sát timeout trên toàn chuỗi

Một metric timeout tổng không cho biết thời gian bị tiêu thụ ở đâu. Thu thập:

- Overall duration và deadline exceeded.
- Remaining budget ở đầu mỗi hop.
- Duration theo operation và dependency.
- Pool/queue/semaphore wait.
- DNS, connect, TLS, write, first byte, body read.
- Attempt count và retry delay.
- Cancellation requested/acknowledged.
- Orphan task count và duration.
- Circuit breaker state và bulkhead rejection.
- Server-side completion sau client timeout.

### 17.1. Trace theo operation

Gắn trace/correlation ID xuyên qua gateway và các service. Mỗi span nên thể hiện operation name, dependency, attempt number, timeout budget và kết quả. Không ghi secret hoặc payload nhạy cảm.

### 17.2. Phân biệt caller và server duration

Caller có thể dừng chờ trước khi server hoàn tất. So sánh client duration, server duration và downstream duration để phát hiện orphan work. Ghi cả event time và ingestion time nếu telemetry đến trễ.

### 17.3. Cardinality

Không dùng request ID hoặc operation ID không giới hạn làm metric label. Dùng metric theo operation class, dependency, service version và outcome; chi tiết ID để trong trace/log có kiểm soát.

## 18. Thiết kế policy timeout có version

Policy nên được quản lý tập trung hoặc theo convention có kiểm soát:

- Operation/dependency class.
- Overall deadline.
- Attempt timeout.
- Phase timeout.
- Resource acquire timeout.
- Retry attempts, backoff và budget.
- Cancellation behavior.
- Fallback và unknown-outcome policy.
- Owner, version và lý do thay đổi.

Khi thay đổi timeout, rollout theo nhóm nếu tác động lớn. Giảm timeout cần theo dõi false timeout; tăng timeout cần theo dõi in-flight work và resource pressure. Không để hai phiên bản cùng xử lý một operation với policy khác nhau mà không gắn version vào telemetry.

## 19. Ví dụ: chuỗi tạo đơn hàng

Giả sử API tạo đơn có deadline 1.5 giây và thực hiện:

1. Validate request: 80 ms.
2. Inventory check: 250 ms.
3. Pricing lookup: 180 ms.
4. Payment authorization: 450 ms.
5. Persist order/outbox: 220 ms.
6. Serialize và response reserve: 320 ms.

Inventory và pricing có thể chạy song song; payment và persist phụ thuộc kết quả trước. Ngân sách thực tế phải tính join, scheduling và retry. Nếu payment trả timeout sau khi provider có thể đã commit, API không được coi đó là payment failure chắc chắn.

### 19.1. Chính sách khi hết budget

- Trước side effect: hủy các nhánh còn lại và trả lỗi deadline.
- Sau khi operation được ghi bền vững: trả trạng thái accepted/in-progress nếu hợp đồng async cho phép.
- Payment outcome unknown: giữ operation ID và reconciliation state.
- Outbox đã commit: event tiếp tục được worker phát theo workflow deadline riêng.

### 19.2. Bằng chứng

Ghi overall duration, từng span, remaining budget, attempt count, payment operation ID, transaction ID, cancellation result và trạng thái outbox. Đối soát order/payment để chứng minh không có side effect trùng.

## 20. Kịch bản kiểm thử timeout toàn chuỗi

| Kịch bản | Cách tạo | Điều cần xác minh |
|---|---|---|
| Một bước chậm | Delay một dependency | Timeout đúng operation và chain vẫn trong deadline |
| Nhiều bước tuần tự | Làm chậm từng bước | Tổng budget không bị reset ở mỗi bước |
| Fan-out | Một nhánh nhanh, một nhánh chậm | Join và cancellation đúng |
| Pool exhaustion | Giữ connection đến khi pool cạn | Acquire timeout tiêu thụ đúng budget |
| Queue wait | Làm worker bận | Deadline được kiểm tra trước khi bắt đầu xử lý |
| Nested retries | Bật retry ở nhiều lớp | Attempt amplification bị giới hạn |
| Deadline propagation | A gọi B gọi C | C nhận remaining budget, không timeout mới dài hơn |
| Caller cancel | Ngắt request giữa chuỗi | Công việc con dừng hoặc được theo dõi |
| Commit rồi mất response | Gây timeout sau side effect | Unknown outcome và idempotency đúng |
| Dependency recovery | Làm dependency chậm rồi phục hồi | Retry không tạo burst thứ hai |
| Async handoff | API ghi job rồi trả accepted | HTTP deadline tách khỏi workflow deadline |
| Policy drift | Phiên bản dùng timeout khác nhau | Drift được phát hiện và gắn version |

## 21. Cách tạo test có thể tái lập

Một bài test cần ghi:

- Experiment ID, commit, version và environment.
- Operation ID/idempotency key.
- Overall deadline và budget từng bước.
- Call graph, dependency và concurrency.
- Timeout theo pha và attempt.
- Retry/backoff policy.
- Fault location, intensity và duration.
- Workload, data fixture và seed.
- Expected outcome và business invariant.

Dùng fault proxy hoặc test hook để delay một pha cụ thể. Dùng barrier để đồng bộ thời điểm request bắt đầu, dependency bị làm chậm và caller bị cancel. Không dựa vào sleep ngẫu nhiên để chứng minh chính xác một race.

Sau test, kiểm tra không chỉ response mà cả server-side task, connection pool, queue, transaction, idempotency store và dependency load. Gỡ fault rồi xác minh hệ thống trở về steady state.

## 22. Tiêu chí đạt

Một thiết kế timeout có thể được xem là đạt khi:

- Overall deadline được xác định theo hợp đồng operation.
- Mỗi operation và attempt có timeout phù hợp.
- Ngân sách tuần tự/song song và reserve được tính rõ.
- Pool wait, queue wait và các pha mạng đều có giới hạn.
- Deadline được truyền qua toàn call chain, không bị reset.
- Retry nằm trong remaining budget và có retry budget.
- Cancellation được truyền xuống các công việc con.
- Orphan work được phát hiện và giới hạn.
- Thao tác ghi có idempotency và unknown-outcome handling.
- Timeout, breaker và bulkhead phối hợp để bảo vệ dependency.
- Telemetry phân biệt client timeout và server completion.
- SLI đầu cuối và business invariant đạt trong các fault scenario.

## 23. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Mỗi dependency tự cấp timeout đầy đủ | Tổng chuỗi vượt deadline caller | Chia budget từ deadline gốc |
| Chỉ có timeout ở network call | Pool/queue wait có thể vô hạn | Giới hạn mọi bước chờ |
| Dùng cùng timeout cho mọi operation | False timeout hoặc giữ tài nguyên quá lâu | Policy theo operation class |
| Retry cấp lại toàn bộ timeout | Tổng thời gian vượt deadline | Tính remaining budget từng attempt |
| Retry ở nhiều tầng không kiểm soát | Attempt amplification | Một retry owner và budget chung |
| Coi timeout là thất bại chắc chắn | Duplicate side effect | Operation lookup/idempotency |
| Caller cancel nhưng server tiếp tục chạy | Orphan work và overload | Propagate cancellation, đo server completion |
| Chỉ đo latency tổng | Không biết bước nào tiêu thụ budget | Trace theo operation/dependency |
| Đặt deadline mới ở mỗi hop | Caller chờ lâu hơn cam kết | Truyền deadline xuyên service |
| Dùng sync timeout cho job nền | Caller bị giữ lâu hoặc job bị hủy sai | Tách HTTP và workflow deadline |
| Không giữ reserve | Không còn thời gian trả response | Dành budget cho join/commit/response |
| Tăng timeout khi dependency saturation | Nhiều request cùng chờ hơn | Xử lý queueing và capacity |

## 24. Checklist trước khi kết luận

- [ ] Hợp đồng operation và điểm bắt đầu/kết thúc timeout được định nghĩa.
- [ ] Overall deadline gắn với SLO/caller.
- [ ] Call chain và dependency graph được lập.
- [ ] Ngân sách cho bước tuần tự, song song và reserve được tính.
- [ ] Mỗi operation/attempt có timeout và owner rõ.
- [ ] Pool, queue, semaphore và network phases có giới hạn.
- [ ] Remaining deadline được truyền xuyên qua các service.
- [ ] Retry có backoff, jitter, maximum attempts và budget chung.
- [ ] Cancellation được truyền xuống; orphan work được quan sát.
- [ ] Write operation có idempotency và reconciliation khi unknown.
- [ ] Sync request và async workflow có deadline riêng.
- [ ] Circuit breaker/bulkhead phối hợp với timeout.
- [ ] Trace cho thấy thời gian ở từng hop và từng attempt.
- [ ] Test bao gồm tuần tự, fan-out, retry, cancellation và commit-then-timeout.
- [ ] Sau khi gỡ fault, resource và SLI trở về steady state.

Thiết kế timeout tốt bắt đầu từ hợp đồng của operation và deadline mà caller thực sự chấp nhận. Từ deadline đó, nhóm phân bổ budget cho từng bước, từng attempt và thời gian chờ tài nguyên; truyền remaining budget qua toàn call chain; rồi giới hạn retry và hủy công việc không còn cần thiết. Với side effect, timeout phải đi kèm operation identity và xử lý trạng thái unknown để không tạo kết quả trùng. Khi kiểm thử đo được cả thời gian caller chờ, thời gian server tiếp tục làm việc và trạng thái nghiệp vụ cuối, nhóm có thể chứng minh timeout bảo vệ toàn bộ chuỗi xử lý thay vì chỉ làm một lời gọi riêng lẻ trả lỗi sớm.
