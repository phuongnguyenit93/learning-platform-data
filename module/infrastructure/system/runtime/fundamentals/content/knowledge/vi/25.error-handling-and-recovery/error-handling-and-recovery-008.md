# Thử lại có giới hạn, độ trễ giữa lần thử và điều kiện an toàn

## Mục tiêu học tập

Trong chương **Lỗi và phục hồi** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Phân biệt lỗi tạm thời có thể thử lại với lỗi vĩnh viễn hoặc lỗi cần thay đổi đầu vào.
2. Thiết kế số lần thử tối đa và deadline để retry không kéo dài vô hạn.
3. Hiểu fixed delay, exponential backoff, jitter và cách sử dụng thời gian chờ do dịch vụ trả về.
4. Xác định điều kiện an toàn trước khi retry, đặc biệt khi kết quả lần thử trước chưa rõ.
5. Phân biệt retry với idempotency, deduplication và transaction.
6. Tránh retry storm, retry lồng tầng và khuếch đại tải khi dependency đang quá tải.
7. Kết hợp retry với timeout, cancellation, circuit breaker, bulkhead và retry budget.
8. Đo lường hiệu quả retry và điều tra các lỗi lặp lại.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Retry có thể áp dụng cho I/O, mạng, lưu trữ, queue, transaction, worker hoặc thao tác thiết bị. Điều kiện retry an toàn phụ thuộc hợp đồng của API và tác động nghiệp vụ; không có một chính sách retry đúng cho mọi thao tác.

## 1. Retry là gì và vì sao cần giới hạn?

**Retry (thử lại)** là việc thực hiện lại một thao tác sau khi lần trước thất bại hoặc không trả về kết quả mà caller mong đợi.

Retry hữu ích khi lỗi có tính tạm thời:

- Một kết nối mạng bị reset trong lúc dịch vụ đang khởi động lại.
- Một request gặp lỗi quá tải trong thời gian ngắn.
- Một thao tác đọc bị gián đoạn.
- Một message chưa thể được xử lý vì dependency tạm thời không sẵn sàng.
- Một transaction bị xung đột và có thể chạy lại với trạng thái mới.

Nhưng retry cũng là một lần thực hiện mới, tiêu thụ CPU, network, connection, queue slot và tài nguyên ở dependency. Nếu nhiều client cùng retry liên tục, tải có thể tăng đúng lúc hệ thống đang yếu nhất.

Vì vậy, retry cần ít nhất ba giới hạn:

1. **Giới hạn số lần thử:** không lặp vô hạn.
2. **Giới hạn thời gian:** mọi lần thử và thời gian chờ phải nằm trong deadline tổng.
3. **Giới hạn điều kiện:** chỉ thử lại khi loại lỗi và semantics của thao tác cho phép.

Retry không phải cách sửa lỗi đầu vào, lỗi cấu hình hoặc lỗi logic. Nếu nguyên nhân không thay đổi, gửi lại cùng một thao tác thường chỉ tạo thêm tải và log.

## 2. Phân loại lỗi trước khi retry

Không nên retry chỉ vì một thao tác trả về lỗi. Cần xác định lỗi thuộc nhóm nào.

| Nhóm lỗi | Đặc điểm | Hướng xử lý thường gặp |
| --- | --- | --- |
| **Transient failure** | Có thể tự hết sau một khoảng thời gian | Có thể retry có giới hạn |
| **Permanent failure** | Lặp lại cùng đầu vào vẫn thất bại | Không retry; trả lỗi hoặc sửa dữ liệu/cấu hình |
| **Overload / throttling** | Dependency đang giới hạn tải hoặc yêu cầu chờ | Tôn trọng Retry-After/quota, backoff và giảm concurrency |
| **Conflict** | Trạng thái đã thay đổi hoặc transaction cạnh tranh | Đọc trạng thái mới rồi thử lại nếu hợp đồng cho phép |
| **Authentication / authorization** | Credential hoặc quyền không hợp lệ | Thường không retry cùng credential; cần làm mới token hoặc sửa quyền |
| **Validation error** | Đầu vào không hợp lệ | Không retry nếu đầu vào không đổi |
| **Unknown outcome** | Caller không biết thao tác đã được thực hiện hay chưa | Kiểm tra trạng thái hoặc dùng idempotency/deduplication trước khi retry |

Ví dụ lỗi mạng như timeout hoặc connection reset có thể là tạm thời, nhưng không tự động có nghĩa thao tác nghiệp vụ chưa xảy ra. Một request có thể đã tới server và được commit trước khi response bị mất.

### Lỗi tạm thời không đồng nghĩa retry luôn an toàn

Có hai câu hỏi riêng:

- **Có khả năng thành công nếu thử lại không?** Đây là câu hỏi về tính tạm thời của lỗi.
- **Nếu lần trước thực ra đã thành công, thực hiện lại có gây hại không?** Đây là câu hỏi về an toàn nghiệp vụ.

Chỉ retry khi cả hai câu hỏi đã được xử lý phù hợp.

## 3. Phân biệt số lần thử và số lần retry

Trong cấu hình, cụm “max retries” có thể được hiểu khác nhau:

- **Maximum attempts:** tổng số lần thực hiện, bao gồm lần đầu.
- **Maximum retries:** số lần thực hiện lại sau lần đầu.

Ví dụ, maximum attempts = 3 nghĩa là tối đa một lần đầu và hai lần retry. Maximum retries = 3 thường có nghĩa tổng cộng tối đa bốn lần thử.

Nên đặt tên cấu hình rõ ràng để tránh lệch một lần:

~~~text
max_attempts = 3

attempt 1: lần đầu
attempt 2: retry lần 1
attempt 3: retry lần 2
không thử lần 4
~~~

Log và metric cũng nên phân biệt attempt number với retry count. Điều này giúp vận hành biết một request đã được gửi bao nhiêu lần.

## 4. Retry có giới hạn số lần

Một chính sách đơn giản là dừng khi đạt số lần thử tối đa:

~~~text
attempt = 1

while attempt <= max_attempts:
    result = perform_operation()

    nếu thành công:
        return result

    nếu lỗi không retry được:
        return error

    nếu attempt == max_attempts:
        return error

    wait(backoff_for(attempt))
    attempt = attempt + 1
~~~

Đây là mã giả. Trong triển khai thực tế, cần tính cả deadline, cancellation, lỗi trong lúc chờ, tài nguyên cần cleanup và kết quả chưa xác định.

### Chọn max attempts

Số lần thử nên dựa trên:

- Tỷ lệ lỗi tạm thời của dependency.
- Độ dài deadline của caller.
- Chi phí mỗi attempt.
- Tải phát sinh do retry.
- Khả năng thao tác an toàn khi lặp.
- Chính sách quota hoặc rate limit của dependency.

Số lần thử lớn không tự làm tỷ lệ thành công tăng đáng kể. Nếu lỗi kéo dài hoặc dependency quá tải, retry nhiều lần chỉ kéo dài request và tăng áp lực.

## 5. Retry phải nằm trong deadline tổng

Giới hạn số lần thử chưa đủ. Ba lần thử, mỗi lần chờ 10 giây, vẫn có thể vượt xa deadline mà người gọi chấp nhận.

**Deadline tổng** là thời điểm cuối cùng mà thao tác còn được phép tiếp tục. Mỗi attempt và khoảng backoff phải dùng ngân sách thời gian còn lại.

~~~text
deadline = monotonic_now() + total_budget

while attempts_remain:
    remaining = deadline - monotonic_now()
    nếu remaining <= 0:
        return deadline_exceeded

    attempt_timeout = min(per_attempt_limit, remaining)
    result = perform_operation(timeout = attempt_timeout)

    nếu thành công:
        return result

    nếu không retry được:
        return error

    delay = backoff_for(next_attempt)
    remaining = deadline - monotonic_now()
    nếu delay >= remaining:
        return deadline_exceeded

    wait(delay)
~~~

Đồng hồ monotonic phù hợp để đo khoảng thời gian và deadline nội bộ vì không bị nhảy ngược do chỉnh wall clock. Trong hệ phân tán, không so sánh tùy tiện monotonic timestamp giữa hai máy; hãy truyền deadline hoặc duration theo giao thức đã định nghĩa.

### Chừa thời gian cho cleanup

Nếu deadline hết, hệ thống có thể vẫn cần thời gian để:

- Hủy request hoặc task đang chạy.
- Đóng socket hoặc loại connection lỗi khỏi pool.
- Rollback transaction.
- Trả buffer và tài nguyên về pool.
- Ghi nhận trạng thái cuối.

Không nên dùng hết toàn bộ budget cho lần thử cuối rồi không còn thời gian xử lý cleanup.

## 6. Fixed delay: chờ một khoảng cố định

Fixed delay dùng cùng một khoảng chờ giữa các lần retry:

~~~text
attempt 1 -> thất bại
wait 200 ms
attempt 2 -> thất bại
wait 200 ms
attempt 3
~~~

Ưu điểm:

- Dễ hiểu và dễ cấu hình.
- Phù hợp với một số thao tác có nhịp phục hồi ổn định.
- Dễ dự đoán thời gian chờ tối đa khi số lần thử đã biết.

Hạn chế:

- Nhiều client có thể retry cùng thời điểm.
- Không thích ứng với lỗi kéo dài.
- Khoảng chờ quá ngắn có thể tạo tải liên tục; quá dài làm phục hồi chậm.

Fixed delay có thể phù hợp cho tác vụ nền với tần suất ổn định, nhưng với nhiều client đồng thời thường cần thêm jitter.

## 7. Exponential backoff

**Exponential backoff** tăng thời gian chờ theo cấp số nhân sau mỗi lần thất bại:

\[
d_n = \min(d_{\max}, d_0 \times 2^{n-1})
\]

Trong đó:

- \(d_0\): độ trễ ban đầu.
- \(n\): số thứ tự của lần chờ.
- \(d_{\max}\): độ trễ tối đa.

Ví dụ với độ trễ ban đầu 100 ms và trần 2 giây:

| Lần chờ | Delay trước jitter |
| --- | ---: |
| Sau lần thử 1 | 100 ms |
| Sau lần thử 2 | 200 ms |
| Sau lần thử 3 | 400 ms |
| Sau lần thử 4 | 800 ms |
| Sau lần thử 5 | 1.600 ms |
| Sau lần thử 6 trở đi | Tối đa 2.000 ms |

Exponential backoff giảm tần suất retry khi lỗi kéo dài. Trần delay ngăn thời gian chờ tăng vô hạn.

### Cần giới hạn phép tính

Trong triển khai, số mũ có thể tăng lớn và gây tràn số hoặc delay vượt giới hạn timer. Hãy:

- Clamp số mũ hoặc kết quả trước khi chuyển đổi kiểu số.
- Giới hạn delay tối đa.
- Tránh nhân số nguyên không kiểm tra overflow.
- Tính lại theo deadline còn lại.
- Không sleep nếu delay đã vượt ngân sách.

Backoff là chính sách giảm tải, không phải bảo đảm dependency sẽ phục hồi sau một số giây cụ thể.

## 8. Jitter: tránh các client retry cùng nhịp

Nếu hàng nghìn client gặp lỗi cùng lúc và dùng exponential backoff giống hệt nhau, chúng có thể tiếp tục retry theo cùng lịch. Khi dependency vừa phục hồi, một đợt request lớn lại đổ vào.

**Jitter** thêm độ ngẫu nhiên vào thời gian chờ để phân tán các lần retry.

Một số biến thể:

| Biến thể | Cách tính khái niệm | Đặc điểm |
| --- | --- | --- |
| **Full jitter** | Chọn ngẫu nhiên từ 0 tới exponential cap | Phân tán mạnh; delay thực tế có thể ngắn |
| **Equal jitter** | Giữ một phần delay, phần còn lại ngẫu nhiên | Giảm khả năng delay gần 0 |
| **Decorrelated jitter** | Delay mới phụ thuộc delay trước và một khoảng ngẫu nhiên | Tạo chuỗi delay ít đồng bộ hơn |

Ví dụ full jitter:

~~~text
cap = min(max_delay, base_delay * 2^retry_index)
delay = random(0, cap)
~~~

Ví dụ equal jitter:

~~~text
cap = min(max_delay, base_delay * 2^retry_index)
delay = cap / 2 + random(0, cap / 2)
~~~

Các công thức trên là ví dụ; chọn biến thể theo yêu cầu latency và đặc điểm hệ thống. Jitter không thay thế max attempts, deadline hoặc retry budget.

## 9. Tôn trọng Retry-After và tín hiệu từ dependency

Một số dịch vụ trả thông tin cho biết client nên chờ bao lâu trước khi gửi lại, ví dụ header HTTP Retry-After khi bị giới hạn tải hoặc dịch vụ tạm thời không sẵn sàng.

Giá trị có thể biểu diễn:

- Một khoảng delay tính bằng giây.
- Một thời điểm theo định dạng ngày giờ HTTP.

Khi nhận tín hiệu này:

1. Parse theo đúng định dạng.
2. Áp dụng giới hạn tối đa của client và deadline còn lại.
3. Không retry sớm hơn thời điểm được yêu cầu nếu hợp đồng yêu cầu tôn trọng.
4. Có thể thêm jitter phù hợp nếu chính sách dịch vụ cho phép.
5. Nếu thời gian chờ vượt deadline, trả lỗi thay vì giữ request quá hạn.

Không phải mọi lỗi đều có Retry-After. Không tự diễn giải một header hoặc mã lỗi tùy ý thành chỉ thị retry nếu API không định nghĩa semantics đó.

## 10. Điều kiện an toàn: thao tác có thể lặp lại không?

Trước khi retry, cần phân loại tác động của thao tác:

- **Read-only:** thường ít side effect hơn, nhưng vẫn có thể tiêu thụ tài nguyên hoặc đọc dữ liệu thay đổi theo thời gian.
- **Idempotent operation:** lặp lại cùng thao tác không làm thay đổi kết quả nghiệp vụ ngoài lần đầu theo hợp đồng.
- **Non-idempotent operation:** mỗi lần thực hiện có thể tạo thêm side effect.
- **Unknown outcome:** caller không biết lần trước đã được thực hiện tới đâu.

Ví dụ:

| Thao tác | Khả năng retry | Điều kiện cần xem xét |
| --- | --- | --- |
| Đọc một tài nguyên | Thường có thể | Dữ liệu có thể thay đổi; cần deadline và tải hợp lý |
| Ghi cùng một giá trị vào một field | Có thể idempotent | Cùng điều kiện/version và semantics ghi |
| Tạo một đơn hàng mới | Có thể không an toàn | Dùng idempotency key hoặc kiểm tra trạng thái |
| Tăng số dư thêm một lượng | Không idempotent nếu lặp trực tiếp | Transaction, operation ID hoặc deduplication |
| Gửi email/thông báo | Có thể gửi trùng | Idempotency hoặc tracking trạng thái gửi |
| Xóa một tài nguyên | Tùy API | Lần đầu có thể đã xóa; phản hồi lần sau có thể khác |

Không suy ra idempotency chỉ từ HTTP method hoặc tên hàm. Phải xem hợp đồng nghiệp vụ và cách server xử lý lặp.

## 11. Ambiguous outcome: timeout không chứng minh thao tác thất bại

Một tình huống nguy hiểm:

1. Client gửi yêu cầu tạo giao dịch.
2. Server nhận đủ dữ liệu.
3. Server commit giao dịch thành công.
4. Response bị mất trên mạng hoặc đến sau deadline.
5. Client timeout và chỉ thấy lỗi.

Client không biết giao dịch đã commit hay chưa. Nếu gửi lại cùng yêu cầu như một thao tác mới, có thể tạo giao dịch thứ hai.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Gửi lệnh tạo giao dịch
    S->>S: Commit thành công
    S--xC: Response bị mất
    C->>C: Timeout
    Note over C: Kết quả lần đầu chưa xác định
    C->>S: Retry
~~~

Đây là **ambiguous outcome**. Trước khi retry, client cần một cách xác định lần trước đã được xử lý hay bảo đảm rằng lặp lại không tạo side effect trùng.

Các cách xử lý:

- Truy vấn trạng thái bằng operation ID.
- Gửi idempotency key ổn định cho mọi attempt của cùng một ý định.
- Dùng unique constraint hoặc deduplication ở server.
- Thiết kế thao tác theo dạng set-state thay vì increment nếu nghiệp vụ cho phép.
- Dùng transaction/outbox hoặc workflow có trạng thái rõ ràng.

## 12. Idempotency key và deduplication

**Idempotency key** là định danh duy nhất cho một ý định nghiệp vụ. Client gửi cùng key trong mọi lần retry của cùng thao tác; server dùng key để nhận ra request lặp và trả lại kết quả đã ghi nhận thay vì thực hiện side effect lần nữa.

Một thiết kế thường cần:

1. Client tạo key trước lần thử đầu tiên.
2. Key được giữ nguyên qua các lần retry của cùng ý định.
3. Server lưu key cùng trạng thái và kết quả thao tác.
4. Việc ghi nhận key và side effect được phối hợp nguyên tử hoặc bằng giao thức phục hồi rõ ràng.
5. Request khác nội dung nhưng dùng lại key phải bị từ chối hoặc xử lý theo hợp đồng.
6. Thời gian lưu key đủ dài để bao phủ cửa sổ retry và khả năng gửi lại.

~~~text
operation_id = tạo_một_lần()

for mỗi attempt:
    gửi request(
        operation_id = operation_id,
        payload = cùng_ý_định_nghiệp_vụ
    )
~~~

Server có thể dùng unique key để bảo vệ thao tác. Nếu hai request cùng key tới đồng thời, chỉ một request được phép thực hiện; request còn lại chờ hoặc nhận kết quả đã lưu.

### Deduplication có giới hạn

Deduplication chỉ có hiệu lực trong phạm vi key, thời gian lưu và kho trạng thái mà server quản lý. Nếu key bị xóa quá sớm, một retry đến muộn có thể bị coi là thao tác mới. Nếu hai client tạo key khác nhau cho cùng một ý định, server có thể không nhận ra chúng là trùng.

Idempotency key cũng không tự giải quyết side effect ở hệ thống ngoài nếu server commit database nhưng chưa ghi nhận việc gửi email hoặc gọi dịch vụ khác. Cần transaction, outbox hoặc cơ chế phối hợp tương ứng.

## 13. Retry và transaction

Một transaction bị conflict có thể được thử lại sau khi transaction trước rollback. Nhưng cần chạy lại từ một snapshot hoặc trạng thái hợp lệ mới, không chỉ gửi lại một câu lệnh trong khi giữ nguyên dữ liệu đã lỗi thời.

Ví dụ:

~~~text
begin transaction
    đọc version của record
    tính giá trị mới
    ghi với điều kiện version chưa đổi
commit

nếu conflict:
    rollback
    đọc trạng thái mới
    tính lại
    thử transaction mới
~~~

Điều kiện an toàn:

- Transaction trước đã rollback hoặc trạng thái commit đã được xác định.
- Không có side effect ngoài transaction bị lặp ngoài ý muốn.
- Dữ liệu được đọc lại theo isolation semantics phù hợp.
- Retry có giới hạn và có backoff nếu xung đột liên tục.
- Logic tính toán có thể chạy lại mà không tạo tác động phụ không kiểm soát.

Nếu transaction đã commit nhưng response bị mất, đó là ambiguous outcome, không phải conflict có thể rollback. Cần truy vấn trạng thái hoặc dùng operation ID.

## 14. Retry storm và khuếch đại tải

**Retry storm** xảy ra khi nhiều client hoặc nhiều tầng cùng retry mạnh, làm dependency đang lỗi nhận thêm tải.

~~~mermaid
flowchart TD
    A["Dependency chậm hoặc lỗi"] --> B["Request timeout"]
    B --> C["Client retry ngay"]
    C --> D["Tải tăng thêm"]
    D --> E["Queue và latency tăng"]
    E --> B
~~~

Vòng lặp có thể khiến một sự cố ngắn trở thành quá tải kéo dài.

Các nguyên nhân:

- Không có giới hạn số lần thử.
- Delay quá ngắn hoặc không có jitter.
- Nhiều tầng cùng retry.
- Client retry cả lỗi permanent.
- Timeout quá ngắn tạo lỗi giả khi tải cao.
- Retry không giới hạn theo tenant hoặc dependency.
- Không có backpressure hoặc circuit breaker.

### Cách giảm retry storm

- Bounded attempts và deadline tổng.
- Exponential backoff với jitter.
- Tôn trọng Retry-After.
- Retry budget theo client, process hoặc dependency.
- Circuit breaker để tạm dừng gọi dependency đang lỗi.
- Bulkhead và concurrency limit để cô lập tài nguyên.
- Load shedding hoặc rate limit khi quá tải.
- Không retry ở nhiều tầng nếu tầng dưới đã có retry policy.

## 15. Retry lồng tầng và số lần gọi bị nhân lên

Nếu mỗi tầng có retry riêng, số lần gọi cuối cùng có thể tăng theo cấp số nhân.

Ví dụ:

- Gateway thử tối đa 3 lần.
- Service A thử tối đa 3 lần cho mỗi lần gateway gọi.
- Service B thử tối đa 3 lần cho mỗi lần service A gọi.

Trong trường hợp xấu nhất, một request ban đầu có thể tạo tới \(3 \times 3 \times 3 = 27\) lần gọi ở tầng B, chưa tính các request nội bộ khác.

Nên:

- Chọn một tầng sở hữu retry policy chính cho thao tác.
- Truyền deadline và retry budget xuống dependency.
- Các tầng dưới chỉ retry khi có lý do riêng và được tính trong ngân sách chung.
- Tránh retry lại một request mà thư viện/driver bên dưới đã tự retry.
- Ghi nhận attempt count xuyên suốt trace.

Retry ở tầng thấp có thể hợp lý với lỗi transport rất ngắn, nhưng phải được tính vào tổng ngân sách và không làm tầng trên hiểu sai số lần thực hiện.

## 16. Kết hợp timeout, cancellation và retry

Retry chỉ bắt đầu sau khi attempt trước kết thúc hoặc đã được xử lý theo trạng thái rõ ràng.

Một attempt cần có:

- Timeout riêng không vượt deadline còn lại.
- Cancellation khi caller hết hạn hoặc không còn cần kết quả.
- Cleanup socket, connection, buffer và transaction.
- Phân loại kết quả thành success, retryable failure, permanent failure hoặc unknown outcome.

~~~mermaid
flowchart TD
    A["Bắt đầu với deadline và retry budget"] --> B["Thực hiện một attempt"]
    B --> C{"Kết quả?"}
    C -->|Thành công| D["Trả kết quả"]
    C -->|Permanent failure| E["Trả lỗi"]
    C -->|Unknown outcome| F["Tra cứu trạng thái / idempotency"]
    C -->|Transient và an toàn| G{"Còn attempts và budget?"}
    G -->|Không| E
    G -->|Có| H["Backoff + jitter"]
    H --> I["Kiểm tra cancellation/deadline"]
    I --> B
    F --> J["Xác định đã thực hiện hay chưa"]
    J --> D
~~~

Nếu caller hủy request, không nên tiếp tục retry chỉ vì policy nội bộ còn attempt. Cancellation phải lan tới retry loop và các thao tác đang chờ.

## 17. Circuit breaker, bulkhead và retry budget

Ba cơ chế này giải quyết các phần khác nhau:

| Cơ chế | Vai trò |
| --- | --- |
| **Retry** | Thử lại một thao tác có khả năng lỗi tạm thời |
| **Circuit breaker** | Ngừng tạm thời việc gọi dependency đang liên tục lỗi |
| **Bulkhead** | Giới hạn tài nguyên dành cho một dependency hoặc nhóm công việc |
| **Retry budget** | Giới hạn tổng số request phát sinh do retry |
| **Rate limit** | Giới hạn tốc độ request đi vào một thành phần |
| **Backpressure** | Điều tiết producer khi consumer hoặc dependency không theo kịp |

Retry budget có thể giới hạn tỷ lệ retry so với request gốc, số retry trong một cửa sổ thời gian hoặc tổng số retry đồng thời. Khi budget cạn, hệ thống trả lỗi sớm hoặc chờ theo chính sách thay vì tiếp tục khuếch đại tải.

Circuit breaker không thay thế retry limit. Một request đã qua breaker vẫn cần timeout và deadline. Bulkhead cũng không bảo đảm thao tác an toàn khi lặp; nó chỉ cô lập tài nguyên.

## 18. Retry trong queue và xử lý nền

Với message queue, retry có thể xảy ra ở broker hoặc consumer:

- Consumer không acknowledge message trước deadline; broker có thể giao lại.
- Consumer reject/nack message với yêu cầu requeue.
- Message lỗi nhiều lần được chuyển sang dead-letter queue.
- Scheduler trì hoãn message tới thời điểm retry tiếp theo.

Vì giao message at-least-once thường có thể tạo duplicate delivery, consumer cần idempotency hoặc deduplication.

### Không retry poison message vô hạn

Một message có schema sai hoặc dữ liệu không thể xử lý thường sẽ tiếp tục lỗi ở mọi lần giao. Retry vô hạn làm tắc queue và chiếm worker.

Cần:

- Phân loại lỗi permanent và transient.
- Giới hạn số lần delivery.
- Dùng delay/backoff cho lỗi tạm thời.
- Chuyển poison message sang dead-letter/quarantine.
- Lưu nguyên nhân, message ID và số lần thử.
- Có quy trình sửa dữ liệu hoặc replay có kiểm soát.

### Thứ tự message

Retry một message có thể làm các message sau vượt lên hoặc bị chặn, tùy broker và partition policy. Nếu thứ tự nghiệp vụ quan trọng, cần chọn chiến lược retry phù hợp với ordering key và không làm mất tính nhất quán.

## 19. Retry cho thao tác I/O và thiết bị

Retry một thao tác I/O cần hiểu API trả về điều gì:

- Read thất bại trước khi nhận byte nào hay đã nhận một phần?
- Write đã gửi được bao nhiêu byte?
- Thiết bị đã nhận command nhưng chưa báo completion?
- Driver timeout có nghĩa yêu cầu bị hủy hay chỉ ngừng chờ?
- Handle có còn hợp lệ để dùng tiếp không?

Với partial write, không gửi lại toàn bộ dữ liệu một cách mù quáng nếu một phần đã được chấp nhận. Cần tiếp tục từ offset phù hợp hoặc dùng protocol có sequence number/deduplication.

Với command tới thiết bị, timeout có thể xảy ra sau khi thiết bị đã thực hiện lệnh. Nếu lệnh không idempotent, cần truy vấn trạng thái hoặc có operation identifier trước khi gửi lại.

## 20. Chọn chính sách retry

| Tình huống | Chính sách thường cân nhắc | Điều kiện quan trọng |
| --- | --- | --- |
| Lỗi mạng tạm thời khi đọc dữ liệu | Retry có giới hạn, backoff+jitter | Request còn deadline và thao tác đọc có thể lặp |
| HTTP 429 hoặc throttling | Tôn trọng Retry-After, giảm tốc | Không vượt deadline hoặc quota |
| HTTP 5xx | Retry có chọn lọc | Không retry mọi mã 5xx một cách máy móc; xem semantics request |
| Validation 4xx | Thường không retry | Đầu vào hoặc quyền cần thay đổi |
| Transaction conflict | Rollback, đọc lại và thử transaction mới | Logic có thể tính lại an toàn |
| Timeout khi tạo giao dịch | Kiểm tra operation status hoặc idempotency key | Không biết server đã commit hay chưa |
| Queue message lỗi schema | Dead-letter/quarantine | Không retry cùng payload vô hạn |
| Thiết bị không phản hồi | Retry theo protocol và deadline | Xác định command trước đã được thực hiện chưa |

Các mã HTTP chỉ là tín hiệu theo hợp đồng của dịch vụ. Ví dụ, một số API có thể dùng 409 cho conflict có thể retry sau khi đọc lại; API khác dùng 409 cho lỗi nghiệp vụ không thể tự giải quyết. Phải hiểu semantics cụ thể.

## 21. Quan sát và đo lường retry

Nếu chỉ ghi một log “request failed”, rất khó biết retry có giúp hệ thống hay làm vấn đề nặng hơn.

Nên theo dõi:

| Metric | Ý nghĩa |
| --- | --- |
| **Attempt count** | Tổng số lần thực hiện trên mỗi thao tác |
| **Retry count** | Số lần thực hiện lại sau lần đầu |
| **Retry success rate** | Tỷ lệ request cuối cùng thành công sau retry |
| **Retry amplification** | Số attempt phát sinh trên mỗi request gốc |
| **Backoff duration** | Tổng thời gian chờ giữa các lần thử |
| **Deadline exhaustion** | Số thao tác hết deadline trước khi hoàn tất |
| **Retry budget exhaustion** | Số lần retry bị từ chối vì hết budget |
| **Error class** | Phân loại transient, permanent, overload hoặc unknown outcome |
| **Duplicate/dedup count** | Số request/event bị nhận diện trùng |
| **Dependency latency and saturation** | Tình trạng dịch vụ được gọi |
| **Circuit state** | Trạng thái breaker và số request bị fail-fast |

### Log và trace nên ghi gì?

- Operation/request ID và idempotency key nếu có.
- Attempt number và max attempts.
- Loại lỗi và lý do quyết định retry.
- Delay được chọn và thời gian thực sự chờ.
- Deadline còn lại trước attempt.
- Dependency và endpoint đã gọi.
- Kết quả attempt: success, failure, timeout, cancelled hoặc unknown.
- Trạng thái deduplication hoặc operation status nếu đã tra cứu.

Không ghi payload nhạy cảm hoặc credential vào log chỉ để debug retry.

## 22. Ví dụ thực tế

### Ví dụ A — Đọc API bị reset kết nối

Client gọi API đọc danh sách. Kết nối bị reset trước khi nhận response. Thao tác đọc có thể retry tối đa hai lần, dùng exponential backoff và jitter, miễn còn deadline.

Client cần tạo connection mới nếu connection cũ không còn hợp lệ; không tái sử dụng socket đã lỗi. Nếu dependency đang quá tải, retry budget hoặc circuit breaker có thể ngăn tiếp tục gửi.

### Ví dụ B — Tạo đơn hàng bị timeout

Client gửi yêu cầu tạo đơn hàng. Server có thể đã commit nhưng response bị mất. Client giữ nguyên idempotency key khi retry. Server trả lại kết quả đã lưu cho key đó thay vì tạo đơn mới.

Nếu server không hỗ trợ idempotency, client nên tra cứu trạng thái theo operation ID trước khi gửi lại.

### Ví dụ C — Transaction conflict

Hai worker cập nhật cùng record. Một transaction bị conflict. Worker rollback, đọc version mới, tính lại và thử transaction mới với số lần giới hạn. Không retry nguyên transaction cũ với snapshot lỗi thời.

### Ví dụ D — Dịch vụ bị throttling

Dịch vụ trả mã throttling và Retry-After 3 giây. Client kiểm tra deadline còn lại. Nếu còn đủ thời gian, nó chờ theo hướng dẫn, có thể thêm jitter phù hợp và gửi lại. Nếu deadline còn 1 giây, nó trả lỗi thay vì chờ quá hạn.

### Ví dụ E — Queue consumer gặp poison message

Một message chứa payload sai schema và lỗi ở mọi lần xử lý. Consumer không retry vô hạn; sau ngưỡng delivery, message được chuyển sang dead-letter queue cùng thông tin lỗi để điều tra.

## 23. Nguyên tắc thực hành

1. **Phân loại lỗi trước:** chỉ retry lỗi có khả năng tạm thời và được API cho phép.
2. **Giới hạn attempts:** định nghĩa rõ tổng số lần thử hay số lần retry.
3. **Có deadline tổng:** attempt và backoff phải nằm trong ngân sách thời gian còn lại.
4. **Dùng backoff và jitter:** giảm đồng bộ và giảm tải khi dependency lỗi kéo dài.
5. **Tôn trọng Retry-After:** khi dịch vụ cung cấp chỉ dẫn retry hợp lệ.
6. **Kiểm tra ambiguous outcome:** timeout không chứng minh thao tác chưa được thực hiện.
7. **Bảo vệ side effect:** dùng idempotency key, deduplication, transaction hoặc truy vấn trạng thái.
8. **Tránh retry lồng tầng:** tính tổng số attempt xuyên suốt các dependency.
9. **Kết hợp cancellation và cleanup:** không tiếp tục retry sau khi caller đã hủy hoặc deadline hết.
10. **Giới hạn tải phát sinh:** retry budget, circuit breaker, bulkhead, rate limit và backpressure.
11. **Không retry lỗi permanent:** sửa đầu vào, quyền hoặc cấu hình thay vì gửi lại cùng yêu cầu.
12. **Đo hiệu quả:** theo dõi retry success rate, amplification, deadline exhaustion và dependency saturation.

## 24. Bài tập tự kiểm tra

**Câu 1.** Vì sao không nên retry mọi lỗi?

**Gợi ý trả lời:** Lỗi permanent không tự hết khi gửi lại; retry làm tăng tải và kéo dài request mà không cải thiện kết quả.

**Câu 2.** Maximum attempts = 3 nghĩa là có bao nhiêu lần retry?

**Gợi ý trả lời:** Một lần đầu và tối đa hai lần retry.

**Câu 3.** Exponential backoff giải quyết vấn đề gì?

**Gợi ý trả lời:** Tăng dần thời gian giữa các lần thử để giảm tần suất retry khi dependency lỗi kéo dài.

**Câu 4.** Vì sao cần jitter?

**Gợi ý trả lời:** Phân tán thời điểm retry của nhiều client, tránh chúng cùng gửi lại theo một nhịp cố định.

**Câu 5.** Timeout khi tạo giao dịch có chứng minh giao dịch chưa được commit không?

**Gợi ý trả lời:** Không. Server có thể đã commit nhưng response bị mất; caller có ambiguous outcome.

**Câu 6.** Idempotency key nên thay đổi hay giữ nguyên qua các lần retry của cùng một ý định?

**Gợi ý trả lời:** Giữ nguyên để server nhận diện các attempt thuộc cùng thao tác nghiệp vụ.

**Câu 7.** Vì sao retry ở nhiều tầng có thể gây khuếch đại tải?

**Gợi ý trả lời:** Mỗi tầng có thể nhân số lần gọi của tầng dưới; tổng attempt tăng theo tích số giới hạn retry của các tầng.

**Câu 8.** Khi server trả Retry-After dài hơn deadline còn lại, nên làm gì?

**Gợi ý trả lời:** Không bắt đầu lần retry vượt deadline; trả lỗi hoặc trạng thái hết hạn theo hợp đồng.

**Câu 9.** Poison message nên được xử lý thế nào nếu cùng payload luôn gây lỗi?

**Gợi ý trả lời:** Giới hạn delivery/retry và chuyển sang dead-letter hoặc quarantine để điều tra, tránh retry vô hạn.

## 25. Ghi nhớ

Retry chỉ hữu ích khi lỗi có khả năng tạm thời, thao tác có thể được thực hiện lại an toàn và request còn thời gian. Hãy giới hạn số lần thử, dùng deadline tổng, exponential backoff và jitter; tôn trọng Retry-After khi hợp đồng dịch vụ yêu cầu. Mọi attempt và khoảng chờ đều tiêu thụ ngân sách thời gian và tài nguyên.

**Timeout không chứng minh thao tác phía xa chưa xảy ra.** Với kết quả chưa xác định, cần idempotency key, deduplication hoặc truy vấn trạng thái trước khi thực hiện lại side effect. Tránh retry lồng tầng và retry storm bằng retry budget, circuit breaker, bulkhead và backpressure. Một chính sách retry tốt phải giới hạn được cả số lần, thời gian, tải phát sinh và tác động nghiệp vụ.
