# Thiết kế retry có giới hạn, giãn cách và độ ngẫu nhiên phù hợp

Khi một dịch vụ gọi database, API nội bộ hoặc nhà cung cấp bên ngoài, một số lỗi chỉ tồn tại trong thời gian ngắn: kết nối vừa bị reset, một instance đang khởi động lại, hệ thống tạm thời quá tải hoặc một gateway chưa có backend khỏe mạnh. Retry cho phép thử lại thao tác sau lỗi tạm thời để tăng khả năng hoàn tất công việc. Tuy nhiên, nếu retry không có giới hạn hoặc nhiều client thử lại cùng lúc, chính cơ chế phục hồi có thể khuếch đại sự cố, làm tăng tải lên dependency và kéo dài thời gian gián đoạn.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, nhóm cần thiết kế retry có giới hạn, giãn cách và độ ngẫu nhiên phù hợp trước khi đưa dịch vụ vào production. Chính sách phải xác định lỗi nào được thử lại, thử tối đa bao nhiêu lần, mỗi lần chờ bao lâu, tổng thời gian được phép là bao nhiêu, thao tác có an toàn khi thực hiện lặp lại không và khi nào phải dừng. Các quyết định này cần được kiểm thử, quan sát qua metrics và ghi trong runbook để đội vận hành hiểu hành vi của dịch vụ khi dependency suy giảm.

## Retry giải quyết vấn đề gì?

Retry là việc gửi lại một thao tác sau khi lần thực hiện trước thất bại hoặc không nhận được kết quả trong thời gian cho phép. Nó hữu ích khi lỗi có tính tạm thời và lần thử tiếp theo có cơ hội thành công cao hơn.

Ví dụ:

- Một kết nối TCP bị reset trong lúc một instance backend được thay thế.
- Một API trả HTTP 503 trong thời gian ngắn khi hệ thống đang chuyển tải.
- Một dịch vụ trả HTTP 429 và thông báo thời điểm có thể thử lại.
- Một truy vấn gặp lỗi kết nối tạm thời trong lúc database failover.
- Một request bị timeout do một gói tin phản hồi bị mất, trong khi dịch vụ đích vẫn có thể xử lý yêu cầu.

Retry không sửa được lỗi có tính ổn định hoặc lỗi nghiệp vụ. Nếu request sai schema, người dùng không có quyền, hostname không tồn tại hoặc certificate đã hết hạn, gửi lại cùng request thường chỉ lặp lại thất bại. Retry cũng không thay thế timeout, circuit breaker, bulkhead, queue hoặc phương án khôi phục dependency.

Một chính sách tốt cần đạt hai mục tiêu đồng thời:

1. Tăng cơ hội hoàn tất các thao tác gặp lỗi tạm thời.
2. Giới hạn lượng tải bổ sung và thời gian chờ để không làm hệ thống suy giảm nặng hơn.

Đây là một đánh đổi. Retry có thể cải thiện tỷ lệ thành công cuối cùng nhưng làm tăng latency và số request đến dependency. Với một số luồng, trả lỗi sớm hoặc đưa công việc vào hàng đợi sẽ an toàn hơn việc chờ nhiều lần trong request đồng bộ.

## Xác định lỗi nào có thể retry

Không nên bật retry cho mọi exception hoặc mọi HTTP status. Hãy phân loại theo nguyên nhân, khả năng phục hồi và tính an toàn của thao tác.

| Nhóm lỗi | Ví dụ | Cách xử lý thường phù hợp |
|---|---|---|
| Lỗi kết nối tạm thời | Connection reset, connection closed, một số lỗi connect timeout | Có thể retry có giới hạn nếu request chưa được xử lý hoặc thao tác có tính idempotent |
| Quá thời gian chờ | Read timeout, gateway timeout, deadline exceeded | Chỉ retry khi còn ngân sách thời gian và có thể xử lý kết quả không rõ của lần trước |
| Quá tải tạm thời | HTTP 429, 503; một số trường hợp 502 hoặc 504 | Có thể retry theo chính sách, tôn trọng Retry-After và giảm tốc độ gửi |
| Lỗi máy chủ không xác định | HTTP 500 hoặc lỗi nội bộ | Chỉ retry nếu hệ thống xác định đây có thể là lỗi tạm thời; không mặc định mọi 500 đều an toàn |
| Lỗi xác thực/phân quyền | HTTP 401, 403 | Không retry liên tục; 401 có thể cần làm mới token một lần theo luồng xác thực riêng |
| Lỗi request hoặc nghiệp vụ | HTTP 400, dữ liệu không hợp lệ, trạng thái không cho phép | Không retry cùng request; cần sửa dữ liệu hoặc xử lý theo quy tắc nghiệp vụ |
| Không tìm thấy tài nguyên | HTTP 404 trong API thông thường | Thường không retry, trừ khi có ngữ nghĩa eventual consistency được định nghĩa |
| Lỗi cấu hình ổn định | DNS NXDOMAIN do sai tên, certificate hết hạn, sai port | Không retry lặp lại; cần sửa cấu hình hoặc chuyển cấp |
| Hết quota hoặc giới hạn dài hạn | Quota bị cấu hình quá thấp, tài khoản bị khóa | Không retry liên tục; cần chờ quota được cấp hoặc xử lý nguyên nhân |

Phân loại này chỉ là điểm khởi đầu. Mỗi dependency có thể định nghĩa status code và lỗi tạm thời khác nhau. Ví dụ HTTP 500 có thể đại diện cho một lỗi logic không thể phục hồi, trong khi một API cụ thể có thể dùng mã 409 để báo trạng thái xung đột có thể giải quyết bằng cách đọc lại trạng thái. Chính sách cần dựa trên hợp đồng của dependency, không chỉ dựa trên mã lỗi.

### Timeout không đồng nghĩa với thao tác chưa xảy ra

Timeout là trường hợp đặc biệt quan trọng. Client có thể hết thời gian chờ sau khi server đã nhận và hoàn tất thao tác, nhưng phản hồi bị mất trên đường về. Nếu client gửi lại một lệnh tạo giao dịch, hệ thống có thể tạo hai giao dịch.

Trước khi retry, cần phân biệt:

- Kết nối thất bại trước khi request được gửi đến server.
- Request đã được gửi nhưng chưa biết server có xử lý hay không.
- Server đã xử lý xong nhưng client không nhận được response.
- Server trả lỗi rõ ràng cho biết thao tác chưa được thực hiện.

Nếu không xác định được trạng thái, cần dùng idempotency key, mã giao dịch duy nhất, truy vấn trạng thái hoặc quy trình đối soát. Không được giả định rằng timeout có nghĩa là server chưa thực hiện công việc.

## Bảo đảm thao tác an toàn khi thực hiện lặp lại

Retry chỉ an toàn khi lặp lại thao tác không tạo ra tác động ngoài ý muốn, hoặc hệ thống có cơ chế nhận diện và xử lý trùng.

**Idempotency** là tính chất mà việc thực hiện cùng một thao tác nhiều lần với cùng định danh và cùng đầu vào tạo ra hiệu quả tương đương với thực hiện một lần. Ví dụ, đặt trạng thái đơn hàng thành `SHIPPED` có thể được thiết kế idempotent; tạo một giao dịch thanh toán mới thường không tự động idempotent.

Các biện pháp thường dùng:

- Dùng idempotency key duy nhất cho một ý định nghiệp vụ và gửi lại cùng key trong mọi lần retry.
- Lưu key cùng kết quả xử lý để server trả lại kết quả trước đó khi nhận request trùng.
- Dùng unique constraint hoặc transaction để ngăn tạo bản ghi trùng.
- Thiết kế consumer xử lý message theo hướng idempotent vì message broker có thể giao lại message.
- Cung cấp API tra cứu trạng thái khi client không biết thao tác trước đã hoàn tất hay chưa.
- Tách bước tiếp nhận và bước hoàn tất; trả mã tác vụ để client theo dõi thay vì lặp lại lệnh tạo công việc.

Các phương thức HTTP GET, PUT và DELETE được định nghĩa có ngữ nghĩa idempotent ở cấp giao thức, nhưng implementation vẫn phải tuân thủ ngữ nghĩa đó. POST thường không idempotent nếu không có cơ chế bổ sung. Không nên suy ra tính an toàn chỉ từ tên HTTP method; hãy xem xét side effect thực tế của endpoint.

## Giới hạn số lần thử và tổng thời gian

Retry cần có giới hạn rõ ràng để một request không chờ vô thời hạn và không tạo tải vô hạn lên dependency.

Hai giới hạn cơ bản:

- **Maximum attempts:** tổng số lần gọi tối đa, thường bao gồm lần gọi đầu tiên. Ví dụ `maxAttempts = 4` nghĩa là một lần ban đầu và tối đa ba lần retry.
- **Overall deadline:** thời gian tối đa cho toàn bộ thao tác, bao gồm thời gian thực hiện từng attempt và thời gian chờ giữa các attempt.

Ngoài ra, cần có timeout riêng cho mỗi attempt. Nếu không có timeout, một attempt có thể treo vô hạn và làm vô nghĩa giới hạn số lần thử.

Ví dụ cấu hình khái niệm:

~~~yaml
retry:
  max-attempts: 4
  per-attempt-timeout: 500ms
  overall-deadline: 3s
  initial-delay: 100ms
  max-delay: 500ms
  backoff-multiplier: 2
  jitter: full
  retryable:
    - connection-reset
    - connect-timeout
    - http-429
    - http-503
~~~

Các giá trị chỉ để minh họa. Chính sách thực tế phải dựa trên SLO của luồng nghiệp vụ, timeout của dependency, latency quan sát được và thời gian còn lại trong request. Với ví dụ trên, tổng deadline 3 giây là giới hạn cứng; nếu các attempt và khoảng chờ đã dùng hết ngân sách, client phải dừng dù chưa đạt `max-attempts`.

### Tính cả thời gian chờ và thời gian xử lý

Tổng thời gian của một thao tác có thể biểu diễn như sau:

~~~text
T_total =
  T_attempt_1 + T_wait_1
  + T_attempt_2 + T_wait_2
  + ...
  + T_attempt_n
~~~

Trong đó, mỗi `T_attempt` là thời gian thực hiện một lần gọi và `T_wait` là thời gian giãn cách trước lần tiếp theo. Tổng này phải nhỏ hơn hoặc bằng deadline của luồng gọi.

Nếu request đến từ người dùng có SLO latency 1 giây, một retry policy có thể chờ tổng cộng 5 giây sẽ làm trải nghiệm xấu đi dù cuối cùng nhận được response thành công. Với tác vụ nền, thời gian chờ có thể dài hơn vì người dùng không phải giữ kết nối mở; tuy nhiên, vẫn cần deadline nghiệp vụ hoặc giới hạn tuổi của message.

## Dùng exponential backoff để giãn cách lần thử

Nếu nhiều client retry ngay lập tức, dependency có thể tiếp tục bị quá tải. Exponential backoff tăng thời gian chờ sau mỗi lần thất bại, giúp hệ thống có thời gian phục hồi và giảm tốc độ gửi lại.

Một công thức phổ biến cho thời gian chờ trước lần retry thứ k:

~~~text
backoff_k = min(max_delay, initial_delay × multiplier^(k - 1))
~~~

Trong đó:

- `initial_delay` là khoảng chờ ban đầu.
- `multiplier` thường lớn hơn 1, ví dụ 2.
- `max_delay` giới hạn thời gian chờ tối đa.
- `k` bắt đầu từ 1 cho lần retry đầu tiên sau lần gọi ban đầu.

Ví dụ `initial_delay = 200 ms`, `multiplier = 2`, `max_delay = 2 s`:

| Lần retry | Khoảng chờ trước jitter |
|---|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1.600 ms |
| 5 | 2.000 ms (đã chạm giới hạn) |
| 6 trở đi | 2.000 ms |

Backoff có giới hạn ngăn khoảng chờ tăng quá lớn, nhưng exponential backoff đơn thuần vẫn có một vấn đề: nhiều client có thể cùng thất bại tại một thời điểm, tính ra cùng khoảng chờ và retry đồng loạt. Hiện tượng này gọi là synchronized retry hoặc thundering herd.

## Thêm jitter để tránh retry đồng bộ

Jitter là độ ngẫu nhiên được thêm vào khoảng chờ. Mục đích là phân tán thời điểm retry của nhiều client để dependency không phải tiếp nhận một đợt request mới cùng lúc.

Các chiến lược thường gặp:

| Chiến lược | Cách tính | Đặc điểm |
|---|---|---|
| Full jitter | Chọn ngẫu nhiên từ 0 đến giá trị backoff đã giới hạn | Phân tán rộng, giảm đồng bộ mạnh; thời gian chờ trung bình thấp hơn cap |
| Equal jitter | Chờ ít nhất một nửa cap, phần còn lại chọn ngẫu nhiên trong nửa còn lại | Giữ một mức chờ tối thiểu, giảm đồng bộ nhưng có thể chậm hơn full jitter |
| Decorrelated jitter | Chọn ngẫu nhiên dựa trên khoảng chờ trước đó và giới hạn tối đa | Thời gian chờ biến thiên qua các lần retry, tránh các client cùng đi theo một chuỗi cố định |
| Jitter theo tỷ lệ | Nhân backoff với hệ số ngẫu nhiên trong một khoảng quanh 1 | Giữ gần giá trị backoff, nhưng độ phân tán phụ thuộc tỷ lệ được chọn |

Với full jitter:

~~~text
cap_k = min(max_delay, initial_delay × multiplier^(k - 1))
wait_k = random(0, cap_k)
~~~

Ví dụ, nếu cap của lần retry thứ ba là 800 ms, mỗi client sẽ chọn một thời điểm ngẫu nhiên từ 0 đến 800 ms. Các client không còn cùng chờ đúng 800 ms rồi đồng loạt gửi lại.

Với equal jitter:

~~~text
wait_k = cap_k / 2 + random(0, cap_k / 2)
~~~

Với decorrelated jitter, một dạng công thức thường dùng là:

~~~text
wait_k = min(max_delay, random(initial_delay, previous_wait × 3))
~~~

Phải dùng bộ sinh số ngẫu nhiên phù hợp và tránh seed giống nhau cho mọi instance theo cách khiến chuỗi retry đồng bộ. Không cần tạo jitter cho mọi loại công việc; chính sách phải phù hợp với mục tiêu latency và khả năng phục hồi của dependency. Với retry theo lịch dài hạn hoặc batch lớn, jitter còn giúp phân tán tải giữa nhiều worker.

## Tôn trọng Retry-After và tín hiệu từ dependency

Một số API trả HTTP 429 hoặc 503 cùng header `Retry-After` để hướng dẫn client thời điểm nên thử lại. Giá trị có thể là số giây cần chờ hoặc một HTTP-date.

Khi nhận được tín hiệu này:

1. Parse đúng định dạng và kiểm tra giá trị có hợp lệ không.
2. Không retry sớm hơn thời điểm server yêu cầu.
3. So sánh với overall deadline và giới hạn chờ của client.
4. Nếu thời điểm được yêu cầu vượt deadline, dừng request đồng bộ hoặc chuyển công việc sang queue theo thiết kế.
5. Có thể thêm jitter sau thời điểm tối thiểu để tránh nhiều client cùng retry đúng một mốc, nếu hợp đồng API cho phép.

Không được bỏ qua Retry-After rồi tiếp tục retry nhanh hơn. Nếu server đang chủ động yêu cầu giảm tốc, việc không tuân thủ có thể làm tình trạng throttling kéo dài. Nếu header không hợp lệ, áp dụng fallback policy có giới hạn và ghi nhận sự kiện để điều tra.

## Retry budget và giới hạn tải bổ sung

Giới hạn số attempt cho từng request chưa đủ để kiểm soát tổng tải. Khi hàng triệu request đồng thời đều có quyền retry ba lần, dependency vẫn có thể nhận lượng request bổ sung rất lớn.

**Retry budget** giới hạn phần tải bổ sung mà một dịch vụ được phép tạo ra trong một khoảng thời gian. Có thể triển khai bằng token bucket, quota theo tỷ lệ hoặc giới hạn retry toàn cục theo dependency.

Ví dụ về nguyên tắc:

- Cho phép tối đa một tỷ lệ retry nhất định so với số request gốc trong cửa sổ đo.
- Mỗi lần retry tiêu thụ một token; token được bổ sung theo tốc độ định trước.
- Khi budget cạn, request mới không được retry và phải trả lỗi hoặc đưa vào hàng đợi theo thiết kế.
- Theo dõi budget riêng cho từng dependency hoặc nhóm luồng quan trọng.

Giả sử một dịch vụ đặt budget minh họa là 10 retry cho mỗi 100 request gốc trong cửa sổ quan sát. Nếu lỗi dependency tăng khiến retry vượt mức này, các lần thử bổ sung bị từ chối và hệ thống giảm áp lực lên dependency. Tỷ lệ thực tế phải được hiệu chỉnh bằng tải production và mức chịu lỗi của dịch vụ; không có một tỷ lệ phù hợp cho mọi hệ thống.

Retry budget cần phối hợp với maximum attempts và deadline. Một request có thể còn attempt nhưng không còn token; một request có thể còn token nhưng deadline đã hết. Chỉ retry khi cả ba điều kiện đều cho phép.

## Tránh retry amplification qua nhiều tầng

Một hệ thống thường có nhiều lớp có thể tự retry: SDK, service client, application, service mesh, API gateway và message consumer. Nếu mỗi lớp đều thực hiện nhiều lần thử, số request đến dependency có thể tăng theo phép nhân.

Ví dụ, ba tầng cùng cấu hình tối đa ba attempts:

~~~text
Client: 3 attempts
  -> API service: 3 attempts cho mỗi lần nhận
      -> Dependency: 3 attempts cho mỗi lần gọi

Số lần gọi tối đa đến dependency = 3 × 3 × 3 = 27
~~~

Một thao tác ban đầu có thể tạo ra 27 lần gọi đến dependency. Trong sự cố quá tải, retry amplification làm giảm khả năng phục hồi.

Để tránh vấn đề này:

- Xác định rõ tầng nào sở hữu retry cho từng ranh giới gọi.
- Kiểm tra retry mặc định của SDK, HTTP client, database driver, service mesh và gateway.
- Tránh bật retry độc lập ở mọi tầng mà không tính tổng attempts.
- Truyền deadline hoặc remaining timeout xuyên suốt các service để tầng dưới không tiếp tục làm việc sau khi caller đã hết thời gian.
- Ghi nhận số attempt ở từng tầng và tổng số lần gọi thực tế.
- Khi dùng message broker, phân biệt retry của client đồng bộ với redelivery của broker và dead-letter policy.

Một chính sách hợp lý thường để một tầng chịu trách nhiệm retry cho một dependency cụ thể, trong khi các tầng khác truyền lỗi hoặc deadline lên trên. Nếu cần retry ở nhiều tầng, phải có ngân sách tổng và kiểm thử hành vi kết hợp.

## Phối hợp retry với timeout, circuit breaker và bulkhead

Retry không nên hoạt động độc lập.

### Timeout

Timeout giới hạn thời gian một attempt được phép chờ. Cần đặt timeout cho connect, read hoặc toàn bộ request tùy client. Timeout của tầng gọi nên lớn hơn tổng thời gian dự kiến của tầng dưới nhưng vẫn nằm trong deadline của luồng nghiệp vụ. Không để timeout tầng ngoài ngắn hơn nhiều so với tầng trong khiến công việc tiếp tục chạy sau khi caller đã bỏ cuộc.

### Circuit breaker

Circuit breaker theo dõi lỗi hoặc tỷ lệ thất bại và tạm ngừng gọi dependency khi nó có dấu hiệu không khỏe. Khi circuit mở, request mới được từ chối nhanh hoặc chuyển sang fallback thay vì tiếp tục retry. Sau một khoảng chờ, circuit cho phép một số request thăm dò (half-open) để xác định dependency đã phục hồi chưa.

Retry xử lý lỗi tạm thời của một request; circuit breaker ngăn một dependency đang suy giảm bị gọi liên tục bởi nhiều request. Hai cơ chế bổ sung cho nhau. Khi circuit đang open, không nên tiếp tục vòng retry bên trong cùng request.

### Bulkhead và giới hạn concurrency

Bulkhead giới hạn số công việc đồng thời hoặc tách pool tài nguyên theo dependency. Khi một dependency chậm, số worker hoặc connection bị chiếm giữ có thể tăng nhanh. Giới hạn concurrency giúp ngăn một dependency làm cạn toàn bộ thread pool hoặc connection pool của dịch vụ.

Retry cần được tính vào giới hạn concurrency và hàng đợi. Không giữ một lượng lớn thread chỉ để sleep giữa các lần retry; dùng scheduler hoặc cơ chế bất đồng bộ phù hợp nếu thời gian chờ dài.

### Queue và dead-letter queue

Với tác vụ nền, thay vì giữ request đồng bộ trong nhiều giây, có thể đưa công việc vào queue và retry theo lịch. Cần đặt giới hạn số lần redelivery, delay, tuổi tối đa của message và dead-letter queue (DLQ). Message vào DLQ phải có owner, cảnh báo, quy trình kiểm tra và replay an toàn. Replay cũng phải idempotent để không tạo tác động trùng.

## Chọn chiến lược retry theo loại luồng

| Loại luồng | Cách tiếp cận thường phù hợp |
|---|---|
| API đồng bộ phục vụ người dùng | Ít attempts, timeout ngắn, deadline chặt, jitter và trả lỗi rõ khi hết ngân sách |
| API đọc idempotent | Có thể retry một số lỗi kết nối hoặc quá tải với backoff, jitter và giới hạn |
| API ghi giao dịch | Cần idempotency key hoặc cơ chế kiểm tra trạng thái trước khi retry |
| Worker xử lý nền | Có thể dùng backoff dài hơn, queue, giới hạn redelivery và DLQ |
| Batch job | Retry theo từng đơn vị công việc, checkpoint và jitter giữa worker; tránh chạy lại toàn bộ batch nếu chỉ một phần thất bại |
| Gọi nhà cung cấp bên ngoài | Tôn trọng quota, Retry-After, giới hạn concurrency và retry budget riêng |
| Dependency đang mất hoàn toàn | Circuit breaker, fallback hoặc dừng retry; chuyển cấp theo runbook |

Không phải thao tác nào cũng nên retry tự động. Một số luồng quan trọng cần báo trạng thái “chưa xác định” và thực hiện reconciliation trước khi quyết định thử lại. Một số công việc có thể được xếp hàng và hoàn tất sau; một số khác phải thất bại nhanh để người dùng chọn hành động tiếp theo.

## Ví dụ: thiết kế retry cho dịch vụ xử lý đơn hàng

Giả sử API tạo đơn gọi một dịch vụ tồn kho và một nhà cung cấp thanh toán. Yêu cầu tạo đơn có idempotency key do client tạo. Nhóm xác định:

- API tạo đơn phải phản hồi nhanh để đáp ứng SLO latency.
- Lệnh giữ tồn kho là thao tác ghi; cần idempotency key theo order ID.
- Lệnh thanh toán phải dùng cùng payment intent ID trong mọi lần thử.
- HTTP 429 và 503 từ nhà cung cấp có thể retry theo Retry-After.
- Lỗi validation, authentication và lỗi nghiệp vụ không được retry tự động.
- Khi trạng thái thanh toán không rõ sau timeout, hệ thống phải truy vấn payment intent trước khi gửi lại lệnh.

Một policy minh họa cho lời gọi đồng bộ đến dependency:

| Thuộc tính | Giá trị minh họa |
|---|---|
| Maximum attempts | 3 lần, bao gồm lần gọi đầu |
| Per-attempt timeout | 400 ms |
| Overall deadline | 1.500 ms |
| Initial backoff | 100 ms |
| Multiplier | 2 |
| Maximum backoff | 400 ms |
| Jitter | Full jitter |
| Retryable conditions | Connection reset, connect timeout, HTTP 429/503 theo hợp đồng |
| Idempotency | Cùng key cho cùng một ý định nghiệp vụ |
| Khi hết budget/deadline | Dừng retry, trả trạng thái phù hợp hoặc chuyển sang luồng kiểm tra trạng thái |

Các giá trị trên chỉ là ví dụ. Nhóm phải kiểm thử với latency thực tế, timeout của dependency và SLO của API. Nếu lần đầu mất 400 ms, lần thứ hai mất 400 ms và lần thứ ba cũng cần 400 ms, tổng thời gian đã là 1.200 ms trước khi tính backoff. Overall deadline 1.500 ms có thể không cho phép dùng hết số attempts trong mọi tình huống. Điều đó là có chủ đích: deadline luôn có quyền dừng retry trước maximum attempts.

Với công việc gửi email sau khi đơn được tạo, nhóm có thể dùng queue thay vì retry trong request. Worker retry với exponential backoff và jitter, tôn trọng Retry-After, giới hạn tuổi message và đưa message vào DLQ khi vượt số lần cho phép. Người vận hành theo dõi oldest message age, queue depth, retry count và DLQ depth.

## Pseudocode cho một vòng retry có kiểm soát

Ví dụ dưới đây thể hiện các điều kiện chính, không phải thư viện production hoàn chỉnh:

~~~text
deadline = now + overall_timeout
attempt = 1
previous_delay = initial_delay

while attempt <= max_attempts:
    remaining = deadline - now
    if remaining <= 0:
        stop with deadline_exceeded

    attempt_timeout = min(per_attempt_timeout, remaining)
    result = call_dependency(timeout=attempt_timeout,
                             idempotency_key=same_key)

    if result is success:
        return result

    if result is permanent_failure:
        return result

    if result is ambiguous_write_result:
        query_operation_status()
        if status is completed:
            return stored_result
        if status is unknown:
            follow reconciliation policy

    if not retryable(result):
        return result

    if attempt == max_attempts:
        stop with attempts_exhausted

    if retry_budget_has_no_token():
        stop with retry_budget_exhausted

    delay = calculate_backoff_with_jitter(attempt,
                                          previous_delay)
    delay = max(delay, valid_retry_after_minimum(result))

    remaining = deadline - now
    if delay >= remaining:
        stop with deadline_exceeded

    sleep(delay)
    previous_delay = delay
    attempt = attempt + 1
~~~

Trong implementation thực tế, cần xử lý cancellation, thread interruption, clock monotonic, lỗi parse Retry-After, telemetry và exception mapping. Không dùng đồng hồ wall-clock để đo elapsed time nếu có thể bị điều chỉnh; deadline và khoảng thời gian nên dựa trên monotonic clock. Khi caller hủy request, các lần retry tiếp theo phải dừng và thao tác đang chạy cần được hủy nếu client cùng giao thức hỗ trợ.

## Quan sát retry trong production

Nếu chỉ theo dõi tỷ lệ request thành công cuối cùng, nhóm có thể không nhận ra hệ thống đang phụ thuộc ngày càng nhiều vào retry. Một dịch vụ có 99,9% request thành công nhưng trung bình mỗi request phải thử ba lần đang tạo tải và latency lớn hơn nhiều so với mức nhìn thấy ở success rate.

Nên theo dõi:

- Tổng số request gốc và tổng số attempt đến từng dependency.
- Retry count theo dependency, endpoint, loại lỗi và status code.
- Retry success rate: tỷ lệ request thất bại lần đầu nhưng thành công sau retry.
- Attempts exhausted và deadline exceeded.
- Retry budget còn lại và số lần bị từ chối retry do budget cạn.
- Phân bố backoff delay và thời gian chờ thực tế.
- Tỷ lệ HTTP 429/503, timeout, connection reset và circuit breaker open.
- Queue depth, oldest message age, redelivery và DLQ depth với tác vụ nền.
- Latency p50/p95/p99 của request gốc và từng attempt nếu cần.

Log nên ghi request/correlation ID, dependency, attempt number, lý do retry, delay, deadline còn lại và kết quả. Không ghi token, payload nhạy cảm hoặc idempotency key ở dạng có thể bị lạm dụng; dùng mã tham chiếu hoặc giá trị đã băm theo chính sách bảo mật.

Các cảnh báo hữu ích gồm retry ratio tăng bất thường, retry budget bị tiêu thụ nhanh, DLQ tăng, dependency liên tục trả 429/503 hoặc request latency tăng do retry. Cảnh báo cần chỉ rõ owner và hành động; không tạo một alert cho từng lần retry đơn lẻ nếu nó không cần hành động vận hành.

## Kiểm thử chính sách retry trước production

Kiểm thử cần xác minh cả trường hợp thành công và trường hợp chính sách phải dừng.

| Tình huống | Điều cần xác minh |
|---|---|
| Lỗi tạm thời một lần rồi phục hồi | Request retry đúng số lần và hoàn tất |
| Lỗi vĩnh viễn | Không retry ngoài chính sách |
| Dependency trả 429/503 cùng Retry-After | Client tôn trọng thời điểm tối thiểu và deadline |
| Timeout sau khi server đã xử lý thao tác ghi | Không tạo giao dịch trùng; kiểm tra idempotency hoặc trạng thái |
| Nhiều client thất bại cùng lúc | Jitter phân tán thời điểm retry, không tạo synchronized spike |
| Dependency suy giảm kéo dài | Retry budget và circuit breaker giới hạn tải |
| Deadline hết trước lần retry tiếp theo | Dừng đúng hạn và trả trạng thái phù hợp |
| Caller hủy request | Không tiếp tục retry sau cancellation |
| Nhiều tầng cùng có retry | Tổng số lần gọi không vượt giới hạn đã thiết kế |
| Worker retry message nhiều lần | DLQ, replay, idempotency và cảnh báo hoạt động đúng |
| Batch chạy đồng thời | Jitter và giới hạn concurrency tránh tạo đỉnh tải mới |

Nên thực hiện fault injection trong môi trường kiểm thử phù hợp: làm chậm dependency, reset kết nối, trả lỗi theo tỷ lệ, giới hạn quota hoặc làm mất response sau khi server đã commit. Kiểm tra cả tải bình thường và tải cao điểm để xem retry có làm latency, CPU, connection pool hoặc queue tăng ngoài dự kiến không.

Không chỉ kiểm tra rằng “retry đã chạy”. Cần xác minh số lần gọi thực tế, thời gian giữa các lần, tính ngẫu nhiên của delay, tác động đến downstream và hành vi khi hết ngân sách.

## Runbook khi retry tăng cao

Khi cảnh báo retry ratio hoặc retry budget kích hoạt, người trực cần xác định dependency và mức ảnh hưởng trước khi tăng giới hạn.

### Bước 1: Xác định phạm vi

- Xác định service, endpoint, dependency, vùng và thời điểm bắt đầu.
- So sánh request gốc với tổng attempt để đo mức khuếch đại.
- Xem lỗi chủ yếu là timeout, 429/503, connection reset hay lỗi khác.
- Kiểm tra thay đổi gần đây ở release, timeout, retry policy, service mesh, gateway hoặc nhà cung cấp.
- Xác định luồng nghiệp vụ critical có bị ảnh hưởng không.

### Bước 2: Kiểm tra sức khỏe dependency

- Xem latency, error rate, saturation, connection pool và quota.
- Kiểm tra circuit breaker, health check và trạng thái backend.
- Với nhà cung cấp, kiểm tra status page, quota và Retry-After nếu có.
- Với queue, xem backlog, tuổi message, tốc độ xử lý và DLQ.

### Bước 3: Giảm áp lực

Theo runbook đã phê duyệt, có thể giảm concurrency, tạm dừng batch không thiết yếu, giảm tốc độ producer, mở circuit breaker hoặc chuyển sang degraded mode. Không tăng max attempts hoặc bỏ jitter khi dependency đang quá tải. Nếu cần, tắt retry cho một lỗi đã xác định là không thể phục hồi.

### Bước 4: Xác minh tính đúng đắn của giao dịch

Với thao tác ghi có timeout hoặc kết quả không rõ, kiểm tra idempotency key, operation status và dữ liệu đối soát trước khi replay. Không phát lại giao dịch một cách mù quáng. Với message queue, xác nhận consumer idempotent và DLQ không chứa công việc quan trọng bị bỏ quên.

### Bước 5: Khôi phục và theo dõi

Sau khi dependency phục hồi, quan sát retry ratio, budget, latency, success rate và backlog. Mở circuit theo cơ chế half-open hoặc giảm dần giới hạn theo quy trình. Không giải phóng toàn bộ queue backlog cùng lúc nếu điều đó có thể tạo một đợt tải mới.

### Bước 6: Ghi nhận và phòng ngừa

Ghi lại nguyên nhân, số request gốc, tổng attempts, thời gian ảnh hưởng, budget đã dùng, biện pháp giảm tải và kết quả xác minh. Tạo follow-up để điều chỉnh retry policy, timeout, idempotency, capacity, circuit breaker, alert hoặc thỏa thuận với nhà cung cấp.

## Bằng chứng cần có trong Operational Readiness Review

Trước khi chấp nhận dịch vụ vào production, người rà soát nên xác minh:

- Danh sách dependency và hợp đồng lỗi có thể retry của từng dependency.
- Maximum attempts, per-attempt timeout, overall deadline, backoff cap và jitter strategy được ghi rõ.
- Retry chỉ áp dụng cho lỗi đã phân loại; lỗi vĩnh viễn không bị retry lặp.
- Thao tác ghi có idempotency key, deduplication hoặc cơ chế tra cứu/đối soát trạng thái.
- Retry-After được xử lý đúng và deadline có thể dừng retry.
- Retry budget hoặc giới hạn tải bổ sung bảo vệ dependency.
- Retry mặc định ở SDK, gateway, service mesh và client khác đã được kiểm kê để tránh retry chồng tầng.
- Circuit breaker, bulkhead, concurrency limit và queue/DLQ được phối hợp khi phù hợp.
- Dashboard và cảnh báo thể hiện attempts, retry ratio, exhausted, budget, dependency health và DLQ.
- Kết quả kiểm thử fault injection chứng minh jitter, giới hạn attempts, deadline và idempotency hoạt động đúng.
- Runbook có hướng dẫn giảm tải, xác minh giao dịch, khôi phục và escalation.
- Rủi ro còn lại có owner, thời hạn và người có thẩm quyền chấp nhận nếu cần.

Nếu nhóm không chứng minh được thao tác ghi an toàn khi retry, không biết tổng số attempts qua các tầng hoặc không có cách dừng retry khi dependency quá tải, đây là khoảng trống đáng kể trong mức sẵn sàng vận hành. ORR cần ghi rõ phát hiện, tác động và điều kiện phải hoàn tất trước khi triển khai.

## Những sai lầm thường gặp

- **Retry mọi exception:** lặp lại cả lỗi cấu hình, xác thực và validation không thể phục hồi.
- **Không đặt maximum attempts:** request có thể tạo tải vô hạn hoặc chờ quá lâu.
- **Chỉ giới hạn attempts mà không có deadline:** một attempt có thể treo và vượt SLO.
- **Dùng fixed delay cho nhiều client:** các client có thể retry đồng bộ sau cùng một khoảng chờ.
- **Không có jitter:** tạo thundering herd khi một dependency phục hồi.
- **Retry thao tác ghi không idempotent:** có thể tạo giao dịch hoặc side effect trùng.
- **Bỏ qua Retry-After:** tiếp tục gửi request khi server yêu cầu giảm tốc.
- **Không tính retry ở nhiều tầng:** số lần gọi thực tế lớn hơn nhiều so với cấu hình ở một client.
- **Tăng retry khi dependency quá tải:** khuếch đại sự cố thay vì giảm tải.
- **Không quan sát retry ratio:** hệ thống có vẻ thành công nhưng phụ thuộc ngày càng nhiều vào attempt bổ sung.
- **Giữ thread trong lúc chờ dài:** làm cạn thread pool và gây nghẽn các request khác.
- **Replay DLQ không kiểm soát:** tạo tải đột biến hoặc xử lý trùng công việc.

## Duy trì chính sách retry sau khi triển khai

Retry policy cần được rà soát khi thay đổi dependency, SDK, service mesh, gateway, timeout, SLO, workload hoặc hợp đồng API. Sau mỗi sự cố, so sánh retry ratio trước và sau, xác định lỗi nào thực sự có thể phục hồi bằng retry và kiểm tra xem budget có đủ để giảm tác động mà không làm quá tải downstream.

Service owner chịu trách nhiệm về hành vi tổng thể của luồng; nhóm phát triển duy trì logic retry và idempotency; SRE/operations theo dõi budget, circuit breaker, cảnh báo và runbook; platform team kiểm kê retry ở gateway/service mesh; owner của dependency xác nhận status code, quota và Retry-After. Các thay đổi chính sách phải được kiểm thử cùng workload đại diện và lưu trong hồ sơ thiết kế.

Retry có giới hạn, backoff và jitter giúp dịch vụ phục hồi từ lỗi tạm thời mà vẫn kiểm soát được tải bổ sung. Khi chính sách gắn với deadline, idempotency, retry budget, quan sát và quy trình ứng phó, đội ngũ có thể chứng minh hành vi chịu lỗi trước production và xử lý sự cố mà không biến các lần thử lại thành nguồn gây gián đoạn mới.
