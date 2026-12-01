# Ngăn retry làm tăng tải dây chuyền khi hệ thống đang suy giảm

Retry giúp một thao tác vượt qua lỗi tạm thời như mất gói tin, kết nối bị reset hoặc một instance vừa được thay thế. Tuy nhiên, khi dịch vụ đã quá tải hoặc một dependency đang suy giảm, retry không giới hạn có thể làm tăng số request, giữ connection lâu hơn và tạo thêm công việc đúng lúc hệ thống ít khả năng xử lý nhất. Lưu lượng tăng khiến thời gian phản hồi dài hơn, timeout xảy ra nhiều hơn và client tiếp tục retry. Vòng lặp này có thể biến một sự cố cục bộ thành gián đoạn diện rộng.

Trong thiết kế fault tolerance, retry phải có giới hạn, có thời gian chờ, có phân loại lỗi và phải tôn trọng ngân sách thời gian của request. Nó cần phối hợp với timeout, deadline, circuit breaker, bulkhead, rate limit, load shedding và cơ chế idempotency. Nhóm cũng cần tránh nhiều tầng cùng retry một thao tác, vì số lần gọi downstream có thể tăng theo cấp số nhân.

Trong Operational Readiness, việc ngăn retry amplification là điều kiện để chứng minh dịch vụ có thể suy giảm có kiểm soát. Nhóm cần có cấu hình rõ ràng, kiểm thử khi dependency chậm hoặc lỗi, telemetry về retry và runbook giúp người trực nhận biết vòng lặp quá tải. Nội dung này thuộc module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, kết nối khả năng chịu lỗi với SLI/SLO, năng lực, cảnh báo, ứng phó sự cố và quyết định phát hành.

## Retry amplification là gì?

Retry amplification xảy ra khi một lỗi ban đầu khiến client hoặc dịch vụ gọi lại thao tác, làm số lần gọi tăng vượt nhu cầu gốc. Nếu dependency đang suy giảm, các lần gọi bổ sung chiếm connection, thread, CPU, I/O và hàng đợi, khiến khả năng phục hồi giảm thêm.

Một tình huống thường gặp:

1. API nhận 1.000 request/giây và gọi một dịch vụ downstream.
2. Downstream bắt đầu chậm, thời gian phản hồi vượt timeout của caller.
3. Caller retry các request timeout, trong khi request đầu có thể vẫn đang chạy ở downstream.
4. Downstream nhận cả công việc cũ lẫn lần thử mới; queue và số request đang xử lý tăng.
5. Thời gian phản hồi tiếp tục tăng, nhiều timeout hơn và nhiều retry hơn.
6. Các service khác cũng retry, khiến tải lan qua nhiều tầng.

Một lỗi đơn lẻ có thể kích hoạt nhiều lần thực thi. Nếu thao tác không idempotent, retry còn có thể tạo giao dịch trùng, ghi dữ liệu hai lần hoặc gửi nhiều thông báo. Vì vậy, retry là một quyết định về tải và tính đúng đắn của nghiệp vụ, không chỉ là xử lý exception.

### Hệ số khuếch đại qua nhiều tầng

Giả sử một thao tác đi qua ba tầng có retry độc lập (ví dụ gateway, service nghiệp vụ và adapter), mỗi tầng gọi tầng kế tiếp tối đa ba lần tính cả lần đầu. Trong trường hợp xấu nhất, một request đầu vào có thể tạo ra:

\[
3\times3\times3=27
\]

lần gọi đến dependency cuối cùng. Nếu cấu hình “3 retries” nghĩa là một lần đầu cộng thêm ba lần retry, số lần thử mỗi tầng là bốn và hệ số có thể thành:

\[
4^3=64
\]

Đây là cách minh họa trường hợp xấu nhất; số lần thực tế phụ thuộc lỗi, timeout và tầng nào retry. Tuy vậy, nó cho thấy vì sao phải định nghĩa rõ “max attempts” bao gồm hay không bao gồm lần gọi đầu tiên, đồng thời tránh retry trùng lặp ở nhiều tầng.

Một nguyên tắc hữu ích là chọn một tầng chịu trách nhiệm retry cho một loại thao tác. Các tầng khác nên trả lỗi có ý nghĩa và để tầng sở hữu thao tác quyết định có thử lại hay không. Nếu retry ở nhiều tầng là bắt buộc, phải tính tổng số lần gọi tối đa và chứng minh nó nằm trong giới hạn năng lực.

## Phân biệt lỗi tạm thời và lỗi không nên retry

Không phải mọi lỗi đều có khả năng tự hết khi gọi lại. Retry một lỗi cấu hình, quyền truy cập hoặc dữ liệu không hợp lệ chỉ làm tăng tải và kéo dài thời gian phát hiện nguyên nhân.

| Nhóm lỗi | Ví dụ | Hướng xử lý thường dùng |
|---|---|---|
| Lỗi mạng tạm thời | Connection reset, packet loss ngắn, DNS timeout thoáng qua | Có thể retry có giới hạn nếu thao tác an toàn và còn deadline |
| Quá tải hoặc throttling | HTTP 429, một số phản hồi 503 có `Retry-After` | Giảm tốc độ, tôn trọng thời gian chờ, dùng backoff và giới hạn retry; cân nhắc load shedding |
| Timeout với kết quả chưa rõ | Caller không nhận phản hồi sau khi gửi lệnh ghi | Chỉ retry khi có idempotency key hoặc cơ chế xác minh kết quả; tránh tạo tác dụng phụ trùng |
| Lỗi ứng dụng tạm thời | Instance vừa restart, leader đang chuyển đổi, lock contention ngắn | Retry chọn lọc, có jitter và giới hạn; kiểm tra cơ chế phục hồi của hệ thống |
| Lỗi xác thực/phân quyền | Token hết hạn, thiếu role, chữ ký không hợp lệ | Thực hiện luồng refresh hoặc xử lý quyền đúng thiết kế; không retry vô hạn cùng credential |
| Lỗi dữ liệu/yêu cầu | Schema sai, tham số không hợp lệ, business rule từ chối | Không retry tự động; trả lỗi để caller sửa yêu cầu |
| Lỗi cấu hình hoặc tương thích | Endpoint sai, schema database không tương thích, thiếu secret | Dừng retry; cảnh báo và xử lý cấu hình hoặc release |
| Dependency ngừng hoạt động kéo dài | Database mất kết nối, nhà cung cấp outage | Mở circuit, từ chối hoặc suy giảm có kiểm soát; không tiếp tục bơm retry vào dependency |

Phân loại phải dựa trên hợp đồng API và ngữ nghĩa thao tác. Cùng một mã HTTP có thể biểu thị tình huống khác nhau tùy dịch vụ. Ví dụ, 409 có thể là xung đột nghiệp vụ không thể retry, hoặc là tín hiệu concurrency conflict mà client có thể xử lý bằng cách đọc lại trạng thái rồi thử một lệnh mới. Không xây dựng chính sách chỉ dựa trên mã trạng thái mà bỏ qua ngữ cảnh.

### Timeout không chứng minh thao tác chưa được thực hiện

Khi caller timeout, nó chỉ biết chưa nhận được phản hồi trong thời hạn. Downstream có thể đã xử lý và commit thành công nhưng phản hồi bị mất trên mạng. Nếu caller gửi lại một lệnh tạo đơn hàng, thanh toán hoặc gửi thông báo, thao tác có thể được thực hiện hai lần.

Với thao tác có side effect, cần dùng một hoặc nhiều cơ chế:

- Idempotency key ổn định cho cùng một ý định nghiệp vụ; lần gọi lặp lại trả về kết quả đã ghi nhận thay vì thực hiện lại.
- Unique constraint hoặc deduplication key ở nơi lưu trạng thái bền vững.
- API tra cứu trạng thái thao tác khi kết quả lần trước chưa rõ.
- Transactional outbox/inbox hoặc cơ chế tương đương để phối hợp ghi dữ liệu và phát sự kiện.
- Thiết kế command có version hoặc điều kiện cập nhật để ngăn áp dụng lệnh cũ nhiều lần.

Không tạo idempotency key mới cho mỗi lần retry. Khóa phải đại diện cho cùng một thao tác logic và được giữ ổn định qua các lần thử. Phạm vi lưu khóa, thời gian retention và hành vi khi cùng khóa nhưng payload khác nhau phải được định nghĩa.

## Chính sách retry an toàn

Một chính sách retry nên xác định tối thiểu: lỗi nào được retry, tổng số lần thử, thời gian chờ, deadline tối đa, cách thêm jitter, giới hạn retry toàn hệ thống, tầng chịu trách nhiệm, tính idempotent và hành vi khi hết ngân sách.

### Giới hạn số lần thử

Đặt `maxAttempts` rõ ràng và tính cả lần gọi đầu tiên trong tên hoặc tài liệu. Ví dụ, `maxAttempts: 3` nghĩa là tối đa một lần đầu và hai lần retry. Nếu cấu hình dùng `maxRetries`, phải nêu rõ tổng số lần có thể gọi là `1 + maxRetries`.

Số lần thử cần căn cứ vào:

- Xác suất lỗi có thể tự hết trong thời gian ngắn.
- Chi phí và tác động của mỗi lần gọi.
- Deadline của request gốc và thời gian còn lại.
- Mức tải của caller và dependency.
- Khả năng thực hiện lặp an toàn.
- Cơ chế phục hồi khác như failover hoặc circuit breaker.

Không chọn số lần retry lớn để “tăng độ tin cậy” nếu thời gian chờ khiến kết quả đến sau khi caller đã bỏ cuộc. Retry chỉ hữu ích khi lần thử tiếp theo có khả năng thành công và kết quả vẫn còn giá trị.

### Exponential backoff

Exponential backoff tăng thời gian chờ sau mỗi lần thất bại để giảm tốc độ gọi lại. Một công thức cơ bản:

\[
d_n=\min(d_{max},d_0\times2^n)
\]

Trong đó `d0` là thời gian chờ ban đầu, `n` là số thứ tự lần retry bắt đầu từ 0 và `dmax` là giới hạn trên. Ví dụ, với `d0 = 200 ms` và `dmax = 2 s`, các khoảng chờ trước jitter lần lượt là 200 ms, 400 ms, 800 ms, 1.600 ms rồi tối đa 2.000 ms.

Backoff làm giảm tốc độ retry nhưng chưa đủ để tránh nhiều client cùng gọi lại tại một thời điểm. Nếu hàng nghìn client cùng gặp lỗi, chúng có thể nhận lỗi gần như đồng thời và tạo một đợt retry mới đồng bộ.

### Jitter để tránh đồng bộ retry

Jitter thêm độ ngẫu nhiên vào thời gian chờ, giúp phân tán các lần retry. Một cách thường dùng là full jitter:

\[
d_n=U(0,\min(d_{max},d_0\times2^n))
\]

`U(0,x)` là giá trị ngẫu nhiên phân bố trong khoảng từ 0 đến `x`. Một biến thể khác dùng equal jitter hoặc decorrelated jitter; lựa chọn cụ thể cần nhất quán với thư viện và được kiểm thử. Mục tiêu là tránh hàng loạt client thức dậy cùng lúc, không phải tạo thời gian chờ tùy tiện vượt deadline.

### Giới hạn tổng thời gian retry

Retry phải nằm trong deadline của request. Nếu caller còn 500 ms, không nên bắt đầu một lần thử có timeout 2 giây và thêm backoff 1 giây. Trước mỗi lần retry, kiểm tra thời gian còn lại, timeout của lần thử tiếp theo và thời gian chờ dự kiến.

Một deadline nên được truyền xuyên các tầng hoặc chuyển thành ngân sách thời gian còn lại. Mỗi tầng phải dành thời gian cho xử lý, gọi dependency và trả kết quả. Không để mỗi service tự đặt timeout dài hơn deadline của caller.

Ví dụ, request có deadline 2 giây. Gateway dành tối đa 200 ms cho xác thực và routing, service chính cần 300 ms xử lý, còn dependency có ngân sách 1.2 giây. Phần còn lại là dự phòng cho serialization và mạng. Nếu dependency đã tiêu hết ngân sách, service không nên bắt đầu một retry mới chỉ vì cấu hình còn lượt thử.

### Retry budget

Retry budget giới hạn lượng lưu lượng phát sinh từ retry trong một khoảng thời gian hoặc theo một nhóm request. Có thể đo tỷ lệ retry so với request gốc, số retry tuyệt đối, hoặc số lần retry được phép dựa trên tổng request thành công/đến. Khi budget cạn, hệ thống ngừng retry tự động hoặc chuyển sang phản hồi lỗi nhanh hơn.

Retry budget khác `maxAttempts`:

- `maxAttempts` giới hạn số lần thử của một thao tác.
- Retry budget giới hạn tổng tác động của retry trên một client, service, dependency hoặc toàn hệ thống.

Ví dụ, một service có thể cho phép tối đa hai lần retry cho một request, nhưng chỉ khi tỷ lệ retry tổng thể trong cửa sổ đo còn dưới ngưỡng. Khi dependency quá tải và retry ratio tăng cao, budget cạn sẽ ngăn lưu lượng bổ sung tiếp tục tăng. Ngưỡng cụ thể cần dựa trên tải nền, năng lực và SLO; không có một tỷ lệ chung phù hợp mọi dịch vụ.

## Tránh retry ở nhiều tầng

Hãy vẽ đường đi của thao tác và ghi tầng nào sở hữu retry. Ví dụ:

```mermaid
flowchart LR
    C[Client] --> G[API Gateway]
    G --> A[Order API]
    A --> P[Payment Adapter]
    P --> V[Payment Provider]
```

Nếu client, gateway, Order API và Payment Adapter đều retry, số lần gọi provider có thể tăng mạnh. Chọn một nơi hiểu rõ ngữ nghĩa nghiệp vụ và có thể giữ idempotency key làm tầng retry chính. Các tầng trung gian nên dùng timeout, circuit breaker và truyền lỗi để tránh tự nhân số lần gọi.

Một số nguyên tắc:

- Chỉ retry tại tầng có đủ thông tin để quyết định thao tác có an toàn và còn giá trị hay không.
- Không retry lại một request mà downstream đã tự retry nếu caller không biết số lần thử đã xảy ra.
- Truyền attempt count hoặc trace metadata khi cần để quan sát tổng số lần thử qua các tầng.
- Không để SDK, HTTP client, service mesh và ứng dụng cùng có chính sách retry mặc định mà không được rà soát.
- Đảm bảo retry ở tầng ngoài không vượt deadline và retry budget của tầng trong.

Service mesh hoặc gateway có thể retry một số lỗi kết nối trước khi request đến ứng dụng, nhưng thường không hiểu đầy đủ ngữ nghĩa giao dịch. Cần kiểm tra rõ retry policy ở từng lớp, bao gồm cả thư viện client và nền tảng mạng.

## Kết hợp retry với các cơ chế bảo vệ

Retry chỉ là một thành phần của khả năng chịu lỗi. Khi dependency suy giảm, các cơ chế bảo vệ cần phối hợp để giới hạn công việc mới và giữ tài nguyên cho các request có khả năng hoàn thành.

### Timeout và deadline

Timeout giới hạn thời gian chờ của một thao tác; deadline giới hạn thời điểm cuối cùng mà toàn bộ request còn có giá trị. Đặt timeout cho connect, TLS handshake, request/response, database query và message processing. Timeout cần dựa trên latency phân vị, yêu cầu người dùng và thời gian còn lại, không đặt quá ngắn gây retry vô ích hoặc quá dài giữ tài nguyên.

Timeout ở caller không tự động hủy công việc ở server. Cần hỗ trợ cancellation hoặc deadline propagation để downstream dừng công việc không còn cần thiết khi có thể. Với thao tác ghi, việc hủy ở caller không chứng minh transaction đã rollback; phải dựa vào kết quả commit và idempotency.

### Circuit breaker

Circuit breaker ngăn gọi liên tục đến dependency khi tỷ lệ lỗi hoặc timeout vượt điều kiện đã định. Các trạng thái phổ biến:

- **Closed:** request được phép đi qua; breaker theo dõi lỗi và độ trễ.
- **Open:** request bị từ chối nhanh hoặc chuyển sang fallback trong thời gian chờ.
- **Half-open:** cho một số ít request thử nghiệm để xác định dependency đã phục hồi chưa.

Breaker cần giới hạn số probe ở half-open và có chính sách reset phù hợp. Nếu nhiều instance cùng mở breaker rồi cùng chuyển half-open một lúc, có thể tạo đợt tải mới. Jitter hoặc phân tán thời điểm thử giúp giảm hiện tượng đồng bộ.

Không đặt circuit breaker chỉ dựa trên mọi lỗi HTTP. Lỗi nghiệp vụ hoặc validation không nhất thiết biểu thị dependency hỏng. Theo dõi các lỗi có ý nghĩa về sức khỏe phụ thuộc và tránh để một nhóm tenant lỗi riêng mở breaker cho toàn bộ lưu lượng nếu kiến trúc cần cô lập theo tenant hoặc endpoint.

### Bulkhead và giới hạn concurrency

Bulkhead chia tài nguyên thành các vùng độc lập để một dependency hoặc loại request không chiếm hết worker, thread, connection hay queue của dịch vụ. Ví dụ, đặt pool riêng cho cuộc gọi báo cáo và giao dịch, giới hạn số request đồng thời đến payment provider, hoặc tách worker theo loại message.

Khi đạt giới hạn, hệ thống nên từ chối nhanh, xếp hàng trong giới hạn hoặc áp dụng backpressure. Không tạo hàng đợi không giới hạn vì queue chỉ chuyển quá tải thành độ trễ và sử dụng bộ nhớ. Mỗi queue cần giới hạn kích thước, tuổi tối đa và chính sách khi đầy.

### Rate limiting và load shedding

Rate limiting giới hạn tốc độ request theo client, tenant, route hoặc dependency. Load shedding loại bỏ công việc ít quan trọng khi hệ thống gần bão hòa để bảo vệ hành trình cốt lõi. Có thể ưu tiên giao dịch quan trọng, từ chối truy vấn báo cáo nặng, giảm tần suất refresh hoặc trả phản hồi có thể retry sau.

Khi trả 429 hoặc 503, có thể cung cấp `Retry-After` nếu phù hợp. Caller phải tôn trọng thời gian chờ và vẫn áp dụng deadline, retry budget và jitter. Nếu mọi client retry đúng tại thời điểm `Retry-After` hết hạn, vẫn có thể tạo burst; cần thêm jitter trong giới hạn hợp đồng.

### Cache và fallback

Cache có thể giảm tải dependency nếu dữ liệu cho phép stale read. Fallback có thể dùng dữ liệu gần nhất, chế độ chỉ đọc hoặc một kết quả suy giảm được định nghĩa. Tuy nhiên, fallback phải có giới hạn tuổi dữ liệu, phạm vi chức năng và cách thông báo cho người dùng. Không trả dữ liệu cũ như thể vừa được xác nhận nếu nghiệp vụ yêu cầu tính nhất quán cao.

Không retry vô hạn khi fallback đã được chọn. Ghi nhận trạng thái suy giảm, theo dõi cache hit/miss và có điều kiện quay lại dependency khi phục hồi.

### Hedged request không phải retry miễn phí

Hedged request gửi một bản sao của request đến replica khác khi lần đầu chậm hơn ngưỡng, nhằm giảm tail latency. Cách này có thể hữu ích khi hệ thống khỏe và có capacity dư, nhưng nó chủ động tạo thêm tải. Chỉ dùng khi thao tác idempotent hoặc có cơ chế deduplication, có giới hạn tỷ lệ hedge, hủy request thua cuộc và tắt khi hệ thống quá tải. Không dùng hedging như biện pháp mặc định trong sự cố capacity.

## Retry cho API đồng bộ và tác vụ bất đồng bộ

### API đồng bộ

Đối với API đồng bộ, caller chờ kết quả trong deadline. Retry nên ngắn, ít lần và chỉ áp dụng với lỗi tạm thời. Nếu deadline sắp hết, trả lỗi có thể hành động thay vì giữ request và connection lâu hơn.

Với thao tác đọc, retry thường an toàn hơn nếu dữ liệu và API có ngữ nghĩa ổn định. Với thao tác ghi, dùng idempotency key hoặc endpoint có semantics rõ ràng. Nếu client không biết kết quả lần trước, API có thể cung cấp endpoint truy vấn trạng thái thao tác để tránh gửi lại lệnh tạo mới.

### Message queue và worker

Với message bất đồng bộ, retry có thể được thực hiện bằng redelivery, delayed retry queue hoặc scheduler. Cần phân biệt lỗi tạm thời với message poison không thể xử lý. Nếu một message lỗi liên tục được giao lại ngay lập tức, nó có thể chiếm worker và làm chậm toàn bộ queue.

Thiết kế nên có:

- Số lần giao/xử lý tối đa hoặc thời gian retry tối đa.
- Backoff và jitter giữa các lần redelivery.
- Visibility timeout hoặc lease đủ dài cho thời gian xử lý dự kiến, nhưng không giữ message vô hạn.
- Ack chỉ sau khi kết quả được commit bền vững.
- Idempotent handler hoặc deduplication để chịu được redelivery.
- Dead-letter queue (DLQ) cho message đã vượt giới hạn.
- Công cụ xem, phân loại, sửa và phát lại DLQ có kiểm soát.
- Giám sát queue depth, oldest message age, redelivery count và DLQ growth.

Không tự động phát lại toàn bộ DLQ khi dependency đang quá tải. Trước khi replay, xác định nguyên nhân, kiểm tra payload, giới hạn tốc độ và xác nhận năng lực downstream. Replay hàng triệu message cùng lúc có thể tạo một đợt retry storm mới.

### Batch và tác vụ định kỳ

Job batch có thể retry cả batch hoặc chỉ phần thất bại. Ưu tiên checkpoint theo đơn vị công việc và idempotency để không xử lý lại phần đã hoàn tất. Nếu retry cả batch, cần đánh giá tải phát sinh, thời gian còn lại trước cửa sổ nghiệp vụ và ảnh hưởng đến các job khác.

Không để lịch retry của nhiều job cùng hội tụ vào một thời điểm. Có thể phân tán bằng jitter, giới hạn concurrency và scheduler có quota theo nhóm công việc.

## Ví dụ cấu hình retry có giới hạn

YAML dưới đây minh họa một chính sách cho API gọi dependency. Đây không phải schema chuẩn của một thư viện cụ thể; tên trường và cách diễn giải phải được ánh xạ sang framework thực tế.

```yaml
dependency: payment-provider
retry_policy:
  max_attempts: 3 # gồm lần gọi đầu tiên
  retryable_conditions:
    - connection_reset_before_response
    - connect_timeout
    - http_503_with_retry_after
  non_retryable_conditions:
    - validation_error
    - authorization_error
    - business_decline
  backoff:
    strategy: exponential_full_jitter
    initial_delay_ms: 100
    max_delay_ms: 800
  total_retry_deadline_ms: 1500
  respect_retry_after: true
  idempotency:
    required_for_write: true
    key_source: request_id
  retry_budget:
    scope: service_dependency
    max_retry_ratio: 0.10
    window: 1m
  circuit_breaker:
    failure_threshold: "configured-from-observed-baseline"
    open_duration_ms: 5000
    half_open_max_calls: 2
```

Các giá trị số chỉ minh họa. `max_retry_ratio` cần được định nghĩa chính xác về tử số, mẫu số, cửa sổ và cách xử lý lưu lượng thấp. `failure_threshold` phải được cấu hình theo baseline và kiểm thử; không sao chép nguyên mẫu sang production.

Một cách triển khai logic có thể diễn đạt bằng pseudocode:

```text
function callDependency(request, deadline):
    for attempt in 1..maxAttempts:
        remaining = deadline - monotonicNow()
        if remaining <= minimumUsefulAttemptTime:
            return deadlineExceeded

        result = invokeWithTimeout(request, min(perAttemptTimeout, remaining))
        if result.success:
            return result

        if not isRetryable(result) or not isSafeToRepeat(request):
            return result

        if attempt == maxAttempts or retryBudgetExhausted():
            return result

        delay = fullJitterBackoff(attempt - 1)
        if delay + minimumUsefulAttemptTime >= remaining:
            return deadlineExceeded

        sleep(delay)

    return lastResult
```

Trong code thực tế, cần dùng monotonic clock để tính `remaining`, truyền cancellation/deadline xuống client và bảo đảm việc chờ không chặn thread không cần thiết. Nếu server trả `Retry-After`, logic cần kết hợp giá trị đó với deadline, giới hạn delay và jitter theo hợp đồng. Không retry khi request đã bị caller hủy.

## Kiểm thử retry và tình huống suy giảm

Kiểm thử phải chứng minh retry giúp phục hồi lỗi ngắn mà không làm tải vượt kiểm soát khi lỗi kéo dài. Không chỉ kiểm tra rằng client cuối cùng nhận được HTTP 200.

| Tình huống | Cách kiểm thử | Kết quả mong đợi |
|---|---|---|
| Packet loss hoặc connection reset ngắn | Fault injection với tỷ lệ lỗi nhỏ trong môi trường test | Thao tác an toàn có thể retry trong giới hạn và hoàn tất trong deadline |
| Dependency phản hồi chậm | Tăng latency đến gần hoặc vượt timeout | Không giữ connection vô hạn; retry bị giới hạn theo deadline |
| Dependency trả 429/503 | Trả phản hồi có và không có `Retry-After` | Caller tôn trọng hướng dẫn, backoff và jitter; không tạo burst đồng bộ |
| Dependency outage kéo dài | Từ chối toàn bộ request trong một khoảng | Circuit breaker mở, retry budget cạn hoặc load shedding bảo vệ hệ thống |
| Nhiều tầng cùng lỗi | Làm lỗi dependency qua gateway và nhiều service | Số lần gọi downstream không vượt giới hạn tính toán; không có retry nhân chéo |
| Timeout sau khi commit | Cho server commit nhưng làm mất response | Retry với cùng idempotency key không tạo giao dịch trùng |
| Retry storm đồng thời | Khởi động nhiều client cùng gặp lỗi | Jitter phân tán lần thử; concurrency và rate limit giữ tải trong giới hạn |
| Queue redelivery | Làm worker lỗi trước và sau commit | Ack đúng thời điểm; message poison chuyển DLQ; redelivery không nhân side effect |
| DLQ replay | Phát lại một nhóm message với tốc độ giới hạn | Downstream không quá tải; kết quả và số lượng replay được kiểm soát |
| Caller cancellation | Hủy request khi đang chờ retry | Không bắt đầu lần thử mới; downstream được cancel khi có thể |
| Dependency phục hồi | Khôi phục dependency sau khi breaker mở | Half-open thử giới hạn; lưu lượng tăng dần, không dồn tất cả request |

Đo số request gốc, tổng attempt, retry ratio, concurrency, latency, queue depth, lỗi và SLI. Kiểm tra cả tải ở caller, service trung gian và dependency. Nếu chỉ nhìn tỷ lệ thành công của caller, nhóm có thể bỏ sót việc downstream đang nhận số lần gọi gấp nhiều lần.

## Quan sát và cảnh báo retry amplification

Các chỉ số nên được phân tách theo service, dependency, endpoint, tenant và loại lỗi khi phù hợp:

- Request gốc và tổng số attempt.
- Retry count và retry ratio theo cửa sổ thời gian.
- Tỷ lệ thành công của lần đầu so với sau retry.
- Số lần thử trung bình và p95 attempts trên mỗi request logic.
- Số lần retry bị bỏ qua do deadline hoặc retry budget cạn.
- Backoff duration và thời gian request chờ retry.
- Timeout, connection reset, 429, 503 và các lỗi theo dependency.
- Circuit breaker state, số lần open/half-open và số request bị fail fast.
- In-flight requests, connection pool usage, thread/worker saturation và queue age.
- DLQ count, redelivery count và số lần replay.
- SLI/SLO và error budget trong cùng khoảng thời gian.

Một retry ratio tăng cùng lúc với latency và saturation là dấu hiệu cần điều tra. Cảnh báo nên gắn với tác động và khả năng cạn năng lực, không chỉ cảnh báo mỗi khi có một retry. Tránh label cardinality cao như request ID làm metric phình lớn; dùng trace/log cho chi tiết từng request.

Trace nên thể hiện attempt number, dependency, timeout, backoff và kết quả của từng lần thử. Giữ cùng trace ID cho một thao tác logic và dùng span riêng cho mỗi attempt. Không ghi dữ liệu nhạy cảm hoặc idempotency key nguyên vẹn nếu chính sách yêu cầu bảo vệ chúng.

## Runbook khi nghi ngờ retry storm

Khi phát hiện retry amplification, người trực cần bảo vệ dependency và ngăn các tầng tiếp tục nhân tải. Một quy trình tham khảo:

1. **Xác nhận triệu chứng:** kiểm tra retry ratio, attempts/request, latency, timeout, queue depth và saturation theo dependency.
2. **Khoanh vùng:** xác định lỗi bắt đầu ở service nào, endpoint/tenant nào và thay đổi gần đây nào có liên quan.
3. **Kiểm tra chính sách:** xem retry ở SDK, ứng dụng, gateway, service mesh, worker và scheduler; xác định có nhiều tầng retry không.
4. **Giảm tải bổ sung:** giảm hoặc tạm tắt retry không thiết yếu theo cấu hình đã phê duyệt; giới hạn concurrency, rate và queue.
5. **Bảo vệ dependency:** mở hoặc giữ circuit breaker, load shed, chuyển sang fallback an toàn hoặc từ chối nhanh với mã lỗi phù hợp.
6. **Giữ thao tác ghi an toàn:** không phát lại giao dịch có kết quả chưa rõ nếu thiếu idempotency hoặc cơ chế tra cứu trạng thái.
7. **Khôi phục từng bước:** xác minh dependency ổn định, cho half-open probe hoặc canary nhỏ, sau đó tăng lưu lượng từ từ.
8. **Xử lý backlog:** chỉ replay queue/DLQ sau khi xác định nguyên nhân và đặt tốc độ replay phù hợp năng lực.
9. **Theo dõi SLI/SLO:** kiểm tra error rate, latency, success rate và error budget sau mỗi thay đổi.
10. **Ghi nhận:** lưu timeline, cấu hình retry, số lần gọi, dependency bị ảnh hưởng, hành động và owner của việc khắc phục.

Không tăng số lần retry hoặc timeout trong lúc sự cố chỉ để giảm số lỗi hiển thị ở caller. Việc đó có thể giữ tài nguyên lâu hơn và làm sự cố kéo dài. Mọi thay đổi khẩn cấp về retry, circuit breaker hoặc rate limit cần có người quyết định, phạm vi, điều kiện rollback và ghi nhận sau sự cố.

## Tích hợp vào Operational Readiness Review

Trong ORR, nhóm cần chứng minh chính sách retry được thiết kế theo ngữ nghĩa thao tác và giới hạn năng lực. Người đánh giá nên xem:

1. Lỗi nào được retry, lỗi nào bị loại trừ và cơ sở phân loại là gì?
2. `maxAttempts` có bao gồm lần gọi đầu tiên không? Tổng số attempt qua mọi tầng là bao nhiêu?
3. Có exponential backoff và jitter không? Thời gian chờ có nằm trong deadline không?
4. Deadline và cancellation có được truyền qua các tầng không?
5. Retry budget có giới hạn tổng tải retry theo service/dependency không?
6. Tầng nào sở hữu retry? SDK, gateway, mesh và ứng dụng có chính sách trùng nhau không?
7. Các thao tác ghi có idempotency key hoặc cơ chế chống thực hiện trùng không?
8. Circuit breaker, bulkhead, rate limit và load shedding có phối hợp với retry không?
9. Worker có backoff, giới hạn redelivery, DLQ và quy trình replay không?
10. Có telemetry, dashboard, alert và runbook để nhận biết retry storm không?
11. Kiểm thử outage, timeout sau commit và retry đồng thời đã được thực hiện chưa?
12. Owner và người phê duyệt có được xác định cho thay đổi chính sách retry trong sự cố không?

Bằng chứng có thể gồm cấu hình client và service mesh, kết quả fault injection, biểu đồ attempts/request, trace mẫu, kiểm thử idempotency, DLQ replay report, dashboard retry ratio và biên bản diễn tập. Cần gắn bằng chứng với release candidate, môi trường, tải và phiên bản cấu hình.

Nếu không xác định được tổng số attempt tối đa, thao tác ghi không an toàn khi retry hoặc không có cách ngăn retry tiếp tục bơm tải vào dependency quá tải, đó là khoảng trống readiness. Việc chấp nhận ngoại lệ cần người có thẩm quyền, giới hạn rollout, biện pháp giảm thiểu và điều kiện dừng rõ ràng.

## Mẫu checklist xác minh

- [ ] Phân loại lỗi retryable/non-retryable theo hợp đồng và ngữ nghĩa thao tác.
- [ ] Số lần thử tối đa được định nghĩa rõ, bao gồm cách tính lần gọi đầu tiên.
- [ ] Backoff có giới hạn và jitter; không có retry đồng bộ hàng loạt.
- [ ] Mỗi lần thử có timeout; toàn bộ retry nằm trong deadline request.
- [ ] Cancellation và deadline được truyền xuống dependency khi có thể.
- [ ] Retry budget giới hạn tổng lưu lượng retry theo service/dependency.
- [ ] Một tầng được xác định là owner retry; các tầng khác không nhân retry ngoài dự kiến.
- [ ] Thao tác ghi dùng idempotency/deduplication và giữ khóa ổn định qua retry.
- [ ] Circuit breaker, bulkhead, rate limiting và load shedding được kiểm thử cùng retry.
- [ ] Queue có backoff, redelivery limit, DLQ và replay có giới hạn tốc độ.
- [ ] Telemetry có retry ratio, attempts/request, timeout, breaker state và dependency saturation.
- [ ] Runbook hướng dẫn giảm retry, bảo vệ dependency, xử lý backlog và phục hồi từng bước.
- [ ] Kiểm thử outage, latency, retry storm, timeout sau commit và caller cancellation đã đạt.
- [ ] Owner, người phê duyệt và điều kiện thay đổi khẩn cấp được xác định.

Mỗi mục đạt phải có bằng chứng gắn với phiên bản và cấu hình được đánh giá. Mục không áp dụng cần nêu lý do. Không kết luận readiness chỉ vì retry thành công trong một bài test lỗi mạng ngắn; cần chứng minh hệ thống vẫn giữ được giới hạn tải khi lỗi kéo dài và nhiều client cùng bị ảnh hưởng.

## Những sai lầm thường gặp

- **Retry mọi exception:** lỗi validation, quyền hoặc cấu hình không tự hết khi gọi lại. Phân loại theo nguyên nhân và hợp đồng.
- **Đặt số lần retry lớn để tăng độ tin cậy:** request có thể hết deadline và dependency nhận thêm tải. Giới hạn attempts và tổng thời gian.
- **Dùng backoff nhưng không có jitter:** nhiều client vẫn retry cùng lúc. Thêm jitter và kiểm thử tải đồng thời.
- **Retry ở mọi tầng:** số lần gọi downstream nhân lên. Chọn một tầng sở hữu retry và tính tổng attempt.
- **Không phân biệt timeout với thất bại nghiệp vụ:** thao tác có thể đã commit dù caller không nhận phản hồi. Dùng idempotency và tra cứu trạng thái.
- **Không có retry budget:** từng request có giới hạn nhưng tổng retry vẫn có thể vượt năng lực. Đặt ngân sách tổng thể.
- **Retry vượt deadline:** caller đã bỏ cuộc nhưng hệ thống vẫn tiếp tục tiêu thụ tài nguyên. Kiểm tra thời gian còn lại trước mỗi lần thử.
- **Breaker và retry không phối hợp:** breaker mở nhưng client vẫn xếp hàng retry hoặc half-open tạo burst. Kiểm soát đồng thời và phân tán probe.
- **Queue retry ngay lập tức:** message lỗi lặp lại chiếm worker và làm backlog tăng. Dùng delayed retry, backoff, DLQ và replay có giới hạn.
- **Replay DLQ toàn bộ cùng lúc:** backlog tạo tải đột biến lên dependency vừa phục hồi. Phân loại và giới hạn tốc độ replay.
- **Chỉ nhìn success rate:** tỷ lệ thành công sau retry có thể đẹp trong khi số attempt và chi phí tải tăng mạnh. Theo dõi cả request gốc lẫn attempt.
- **Không diễn tập sự cố:** chính sách chỉ hoạt động trên giấy và người trực không biết cách giảm retry. Kiểm thử outage và runbook trước phát hành.

Retry an toàn giúp vượt qua lỗi tạm thời mà không làm hệ thống tự khuếch đại sự cố. Khi số lần thử, backoff, jitter, deadline và retry budget được giới hạn; thao tác được bảo vệ bằng idempotency; và circuit breaker cùng các cơ chế kiểm soát tải hoạt động đúng, dịch vụ có thể thất bại nhanh hơn khi cần và phục hồi ổn định hơn. Bằng chứng kiểm thử và telemetry phải cho thấy điều đó trước khi nhóm kết luận dịch vụ sẵn sàng vận hành.
