# Thiết lập retry và cách ly thông điệp không xử lý được

Trong hệ thống bất đồng bộ, message có thể không được xử lý thành công ngay lần đầu. Consumer có thể tạm thời mất kết nối database, dependency phản hồi chậm, broker redeliver message sau khi worker restart, hoặc payload không còn tương thích với schema hiện tại. Retry giúp vượt qua lỗi tạm thời; cách ly message giúp một message không thể xử lý không làm nghẽn cả queue hoặc bị thử lại vô hạn.

Retry và cách ly phải được thiết kế như một phần của luồng xử lý, với quy tắc rõ ràng về loại lỗi, số lần thử, thời gian chờ, idempotency, trạng thái message, quyền replay và bằng chứng vận hành. Mục tiêu là phục hồi tự động khi lỗi có thể hết, giữ lại message cần điều tra và bảo vệ các message còn lại khỏi một consumer hoặc payload bị lỗi.

## 1. Phân biệt retry, redelivery và replay

Các thuật ngữ này thường bị dùng lẫn nhau nhưng mô tả những hành động khác nhau:

- **Retry:** ứng dụng hoặc broker thực hiện lại một thao tác xử lý sau khi lần thử trước thất bại. Retry có thể xảy ra ngay trong consumer, qua retry topic hoặc bằng cách yêu cầu broker giao lại.
- **Redelivery:** broker giao lại cùng một message vì chưa nhận được acknowledgement, visibility lease hết hạn, consumer mất kết nối hoặc broker xác định lần giao trước chưa hoàn tất.
- **Replay:** người vận hành hoặc một quy trình có kiểm soát chủ động phát lại message đã lưu, thường từ DLQ, quarantine hoặc archive để xử lý lại sau khi nguyên nhân được khắc phục.
- **Redrive:** chuyển message từ DLQ/quarantine trở lại luồng xử lý chính hoặc một luồng retry được chỉ định. Redrive thường là một dạng replay có kiểm soát.

Một message có thể được redeliver dù consumer không chủ động retry. Một retry có thể tạo message mới ở retry topic. Một replay có thể chạy nhiều ngày sau lần xử lý đầu. Vì vậy, cần ghi nhận message identity, attempt, thời điểm và nguồn phát lại để phân biệt các trường hợp.

## 2. Phân loại lỗi trước khi retry

Không nên retry mọi lỗi. Retry chỉ có ích khi lỗi có khả năng tạm thời biến mất hoặc lần thử sau có thể thành công với cùng thao tác logic.

### Lỗi tạm thời có thể retry

Ví dụ:

- Kết nối đến database hoặc service phụ thuộc bị gián đoạn trong thời gian ngắn.
- HTTP 429 hoặc tín hiệu rate limit yêu cầu chờ trước khi thử lại.
- HTTP 502/503/504 hoặc lỗi gateway tạm thời, nếu hợp đồng của dependency cho phép retry.
- Timeout khi chưa rõ kết quả, với điều kiện thao tác có idempotency hoặc có thể xác minh trạng thái.
- Broker, DNS hoặc network tạm thời không khả dụng.
- Deadlock hoặc serialization conflict mà transaction có thể chạy lại an toàn.
- Resource tạm thời chưa sẵn sàng, ví dụ object storage hoặc service đang khởi động.

Ngay cả với lỗi tạm thời, retry cần giới hạn. Nếu dependency đang quá tải, retry ngay có thể làm tình trạng xấu hơn.

### Lỗi vĩnh viễn hoặc không nên retry tự động

Ví dụ:

- Payload sai định dạng, thiếu trường bắt buộc hoặc không deserialize được.
- Schema version không được consumer hỗ trợ.
- Giá trị nghiệp vụ vi phạm invariant hoặc không hợp lệ.
- Message tham chiếu đến entity không tồn tại và không có khả năng xuất hiện theo hợp đồng.
- Caller không có quyền hoặc message không qua được kiểm tra xác thực.
- Loại event không được consumer hỗ trợ.
- Dữ liệu vượt giới hạn đã công bố hoặc vi phạm policy.

Những lỗi này thường cần cách ly, sửa payload/contract hoặc can thiệp nghiệp vụ. Retry cùng payload không thay đổi thường chỉ lặp lại cùng lỗi và tiêu thụ tài nguyên.

### Lỗi chưa xác định

Một số lỗi như timeout khi gọi payment provider có thể không rõ thao tác đã hoàn tất hay chưa. Không nên coi mọi timeout là thất bại chắc chắn. Trước khi retry, cần tra cứu trạng thái theo transaction reference/idempotency key hoặc dùng quy trình đối soát. Nếu thao tác có side effect, retry mù có thể tạo giao dịch trùng.

### Bảng phân loại tham khảo

| Nhóm lỗi | Ví dụ | Hành động thường dùng |
|---|---|---|
| Transient dependency | Connection reset, service unavailable | Retry có backoff và giới hạn |
| Rate limited | HTTP 429, broker throttling | Tôn trọng retry-after, giảm tốc độ |
| Timeout, kết quả chưa rõ | Payment request timeout | Tra cứu trạng thái hoặc retry idempotent |
| Concurrency conflict | Deadlock, optimistic lock conflict | Retry transaction có giới hạn |
| Invalid payload | JSON/schema không hợp lệ | Cách ly, không retry liên tục |
| Unsupported schema/version | Consumer chưa hỗ trợ event version | Cách ly hoặc định tuyến đến consumer phù hợp |
| Business rule violation | Số lượng/transition không hợp lệ | Cách ly hoặc xử lý nghiệp vụ |
| Authorization/security failure | Chữ ký không hợp lệ, nguồn không được phép | Từ chối, quarantine theo policy và cảnh báo |
| Unknown exception | Lỗi chưa phân loại | Giới hạn thử lại, sau đó cách ly và điều tra |

Phân loại phải dựa trên exception type, response code, broker status và ngữ cảnh nghiệp vụ. Không chỉ dựa vào chuỗi thông báo lỗi vì nội dung có thể thay đổi theo phiên bản thư viện.

## 3. Thiết kế retry policy có giới hạn

Retry policy cần định nghĩa số lần thử, khoảng chờ, tổng thời gian, điều kiện retry, cách ghi nhận attempt và hành động khi hết giới hạn.

Một policy thường gồm:

- Danh sách lỗi được phép retry.
- Maximum attempts hoặc maximum delivery count.
- Initial delay và maximum delay.
- Backoff strategy.
- Jitter để phân tán các lần retry.
- Total retry window hoặc message expiry/deadline.
- Retry budget theo dependency/consumer.
- Hành động sau khi hết attempts: DLQ, quarantine hoặc terminal failure.
- Quy tắc idempotency và deduplication.
- Owner và runbook cho message bị cách ly.

### Giới hạn attempt và thời gian

Số lần thử không nên là vô hạn. Đặt maximum attempts phù hợp với thời gian phục hồi dự kiến và tác động của thao tác. Với message có deadline nghiệp vụ, retry sau khi message hết hạn có thể không còn giá trị hoặc gây side effect muộn.

Cần phân biệt số lần delivery với số lần ứng dụng thực sự bắt đầu xử lý. Broker có thể tăng delivery count khi consumer nhận message nhưng crash trước khi code xử lý. Ghi cả delivery attempt và application processing attempt nếu nền tảng hỗ trợ.

### Exponential backoff

Exponential backoff tăng thời gian chờ sau mỗi lần thất bại. Một dạng cơ bản:

\[
delay_n = \min(maxDelay,\ initialDelay \times multiplier^{n-1})
\]

Ví dụ, initial delay 1 giây, multiplier 2 và max delay 30 giây tạo chuỗi 1, 2, 4, 8, 16, 30, 30... giây trước khi áp dụng jitter. Đây chỉ là cấu hình minh họa; cần điều chỉnh theo dependency và SLA.

### Jitter

Nếu hàng nghìn message cùng thất bại, backoff cố định có thể khiến chúng retry đồng thời và tạo một đợt tải mới. Jitter thêm độ ngẫu nhiên vào delay để phân tán retry. Có thể dùng full jitter, equal jitter hoặc decorrelated jitter tùy thư viện và policy.

Khi dependency trả Retry-After hoặc tín hiệu tương đương, cần tôn trọng giới hạn đó trong phạm vi policy cho phép. Không đặt delay nhỏ hơn chỉ vì backoff nội bộ muốn thử lại sớm.

### Retry budget

Retry budget giới hạn lượng tải bổ sung do retry tạo ra. Có thể định nghĩa theo tỷ lệ retry trên request gốc, số attempt tối đa trong một cửa sổ hoặc quota theo consumer/dependency. Khi budget cạn, hệ thống giảm hoặc ngừng retry và chuyển sang cách ly/đợi phục hồi.

Retry budget giúp tránh tình trạng service đang suy giảm lại nhận thêm nhiều request do chính cơ chế phục hồi tạo ra. Theo dõi retry rate cùng success rate; retry tăng mạnh trong khi success không tăng là tín hiệu cần giảm tải.

## 4. Tránh retry storm và retry ở nhiều tầng

Một message có thể đi qua nhiều lớp: client, API, service, SDK, service mesh, broker và consumer. Nếu mọi tầng đều retry độc lập, số lần thử thực tế có thể nhân lên.

Ví dụ, client thử 3 lần, service thử dependency 3 lần và consumer thử message 5 lần có thể tạo ra nhiều hơn 5 lần thực thi ở downstream. Tổng attempt cần được xem xét xuyên suốt luồng, không chỉ từng cấu hình riêng.

Các nguyên tắc:

- Chọn tầng chịu trách nhiệm chính cho retry của từng thao tác.
- Tránh lồng nhiều retry policy không có coordination.
- Dùng deadline hoặc message expiry để giới hạn tổng thời gian.
- Dùng circuit breaker hoặc dependency health signal để ngừng gọi khi phụ thuộc đang lỗi diện rộng.
- Giảm consumer concurrency khi downstream quá tải.
- Tôn trọng broker throttling và retry-after.
- Không retry lỗi xác thực hoặc payload không hợp lệ.
- Có cơ chế pause/resume consumer hoặc tạm ngừng redrive khi cần.

Retry phải giúp hệ thống phục hồi khi lỗi tạm thời, không biến lỗi nhỏ thành sự cố diện rộng.

## 5. Idempotency và xử lý side effect an toàn

At-least-once delivery có nghĩa một message có thể được giao nhiều lần. Consumer có thể commit database rồi crash trước khi ack; broker sau đó giao lại message. Nếu consumer thực hiện side effect lần nữa, dữ liệu có thể bị ghi trùng.

### Idempotent consumer

Consumer cần xác định một thao tác đã được áp dụng hay chưa. Một mẫu phổ biến:

1. Lấy message ID hoặc business operation ID ổn định.
2. Mở transaction database.
3. Ghi dấu message/operation vào inbox hoặc bảng deduplication có unique constraint.
4. Nếu đã tồn tại, không áp dụng side effect lần nữa.
5. Nếu chưa tồn tại, thực hiện cập nhật nghiệp vụ và lưu kết quả.
6. Commit transaction.
7. Ack message sau khi commit thành công.

Dấu đã xử lý và thay đổi nghiệp vụ cần nằm trong cùng transaction nếu chúng cùng database. Nếu đánh dấu trước rồi thao tác thất bại, message có thể bị bỏ qua dù side effect chưa xảy ra. Nếu đánh dấu sau ở transaction riêng, crash có thể tạo xử lý trùng.

### Idempotency key khác message ID

Message ID định danh message; idempotency key định danh thao tác logic. Khi producer tạo lại một message mới cho cùng thao tác, message ID có thể khác nhưng idempotency key phải giữ nguyên theo contract. Với payment, provisioning hoặc gửi thông báo, cần xác định rõ khóa chống trùng ở hệ thống thực hiện side effect.

### Retention của deduplication record

Nếu deduplication record bị xóa trước khi message cũ được replay, side effect có thể chạy lại. Retention cần dài hơn cửa sổ redelivery, retry, DLQ và replay được phép. Với giao dịch có giá trị lâu dài, có thể cần lưu business operation state bền vững thay vì chỉ giữ deduplication cache ngắn hạn.

### Side effect bên ngoài database

Database transaction không bao trùm API của payment provider, email service hoặc hệ thống đối tác. Cần dùng idempotency key của provider nếu có, lưu trạng thái operation, transactional outbox/inbox hoặc saga/compensation. Nếu timeout làm kết quả không rõ, tra cứu trạng thái trước khi gửi lại.

## 6. Retry topic và delayed delivery

Có thể retry trong consumer hoặc chuyển message sang retry queue/topic có delay. Retry topic giúp consumer chính không phải giữ message trong lúc chờ, nhưng làm tăng độ phức tạp về routing và thứ tự.

### Retry trong consumer

Consumer có thể chờ rồi thử lại trong cùng process. Cách này đơn giản cho delay rất ngắn, nhưng giữ worker/partition/lease và giảm throughput. Nếu consumer bị block lâu, các message khác có thể bị trì hoãn.

Chỉ dùng inline retry cho khoảng chờ ngắn và có giới hạn. Với delay dài, nên dùng broker delay, retry topic hoặc scheduler bền vững.

### Retry queue/topic

Một mô hình:

1. Consumer nhận message từ primary topic.
2. Lỗi tạm thời được phân loại.
3. Message được chuyển sang retry topic có delay tương ứng, giữ metadata gốc.
4. Sau thời gian chờ, message được đưa lại vào luồng consumer.
5. Nếu vượt attempt/window, chuyển sang DLQ hoặc quarantine.

Khi chuyển message giữa topic, cần bảo đảm publish retry message thành công trước khi ack message nguồn. Nếu publish thành công nhưng ack thất bại, message có thể xuất hiện hai lần; consumer cần idempotency. Nếu ack trước khi publish thành công, message có thể mất. Có thể dùng broker transaction hoặc pattern outbox phù hợp để xử lý atomicity theo khả năng nền tảng.

### Delayed delivery và thứ tự

Retry queue có thể làm message sau vượt qua message trước. Nếu thứ tự theo key/aggregate là quan trọng, cần quyết định có chặn các message cùng key cho đến khi message lỗi được xử lý hay cho phép tiến trình tiếp tục. Không giả định retry topic bảo toàn thứ tự của primary queue.

## 7. Phân biệt poison message và lỗi phụ thuộc

**Poison message** là message liên tục làm consumer thất bại do bản thân message, schema hoặc điều kiện xử lý của nó. Ví dụ payload malformed, event version không được hỗ trợ, giá trị gây exception xác định hoặc dữ liệu nghiệp vụ không thể áp dụng.

**Dependency outage** là lỗi do hệ thống phụ thuộc không sẵn sàng. Nhiều message hợp lệ có thể cùng thất bại trong lúc outage. Đưa tất cả vào DLQ quá sớm sẽ tạo khối lượng lớn message cần redrive sau đó.

Cách phân biệt:

- Nếu nhiều message khác nhau cùng thất bại ở một dependency, kiểm tra dependency health và retry policy.
- Nếu một message luôn thất bại cùng lỗi trong khi message khác xử lý được, nghi ngờ poison message hoặc dữ liệu đặc biệt.
- Nếu lỗi xảy ra trước deserialize/validation, kiểm tra schema, encoding và producer version.
- Nếu lỗi chỉ xảy ra với một business key, kiểm tra invariant, trạng thái entity và thứ tự event.
- Nếu lỗi chỉ xảy ra sau một deployment, kiểm tra compatibility giữa producer và consumer version.

Không nên kết luận poison message chỉ dựa trên việc message đã được giao nhiều lần; broker có thể redeliver do worker crash hoặc visibility timeout quá ngắn.

## 8. Cách ly message: DLQ, quarantine và parking lot

Cách ly đưa message không thể xử lý ra khỏi luồng chính để bảo vệ throughput và cho phép điều tra. Có nhiều mô hình; tên gọi khác nhau giữa nền tảng.

- **Dead-letter queue (DLQ):** nơi broker hoặc ứng dụng chuyển message sau khi vượt điều kiện delivery/retry hoặc gặp lỗi không thể xử lý.
- **Quarantine queue/store:** vùng lưu message bị nghi ngờ không hợp lệ, vi phạm policy hoặc cần review trước khi replay.
- **Parking lot queue:** vùng giữ message cần xử lý thủ công hoặc chờ một điều kiện dài hạn.
- **Error topic:** topic ghi nhận lỗi hoặc envelope chứa message gốc cùng thông tin xử lý thất bại.

Không nhất thiết phải có tất cả các vùng. Chọn mô hình phù hợp với broker, yêu cầu audit, retention và quy trình vận hành. Quan trọng là message bị cách ly có thể truy vết, được bảo vệ, có owner và không bị xóa tùy tiện.

### Khi nào chuyển vào cách ly?

Ví dụ:

- Hết maximum attempts hoặc retry window.
- Payload không deserialize được.
- Schema version không hỗ trợ.
- Business validation thất bại không thể tự phục hồi.
- Chữ ký hoặc nguồn message không hợp lệ theo policy.
- Message hết hạn và không còn giá trị xử lý.
- Consumer xác định lỗi cần con người hoặc workflow khác giải quyết.

Với lỗi security, cần tuân theo quy trình bảo mật. Không replay tự động message có chữ ký sai hoặc nguồn không tin cậy chỉ vì nó nằm trong DLQ.

### Không để DLQ trở thành queue bị lãng quên

DLQ cần có dashboard, alert, owner, retention, quy trình phân loại và quyết định replay/discard. Message tồn tại lâu trong DLQ có thể đại diện cho giao dịch bị treo hoặc nghĩa vụ nghiệp vụ chưa hoàn tất.

## 9. Metadata cần giữ khi cách ly

Khi chuyển message vào DLQ/quarantine, cần giữ đủ dữ liệu để điều tra mà không làm lộ secret.

Metadata thường gồm:

- Original message ID và business correlation ID.
- Causation ID hoặc parent operation ID nếu có.
- Original topic/queue, partition, offset/sequence và routing key khi nền tảng hỗ trợ.
- Producer/service/version và schema version.
- Consumer/group/handler đã xử lý.
- First-seen time, last-attempt time và quarantine time.
- Delivery count, application attempt count và retry history.
- Error category, error code và sanitized error summary.
- Original trace context hoặc trace reference.
- Expiry/deadline và business priority.
- Replay run ID, replay source và người phê duyệt khi có redrive.

Cần giữ nguyên payload gốc nếu policy cho phép và lưu hash/checksum để phát hiện thay đổi. Nếu payload chứa dữ liệu nhạy cảm, mã hóa, hạn chế quyền, redaction bản hiển thị hoặc lưu tham chiếu đến kho bảo mật. Không ghi payload đầy đủ vào log chỉ để tiện debug.

### Envelope lỗi

Có thể bọc message gốc trong một error envelope với metadata xử lý. Cần version hóa envelope, giới hạn kích thước và tránh lồng nhiều bản copy của payload qua mỗi retry. Một số broker có giới hạn kích thước message; metadata lỗi quá lớn có thể khiến chính thao tác gửi DLQ thất bại.

## 10. Bảo vệ thứ tự và tiến trình theo key

Với luồng event theo aggregate hoặc account, thứ tự có thể là một phần của tính đúng đắn. Nếu message thứ hai được xử lý trước message thứ nhất đang retry, trạng thái có thể sai.

Các lựa chọn:

- **Block theo partition/key:** tạm dừng xử lý các message sau cùng partition/key cho đến khi message lỗi được giải quyết. Bảo toàn thứ tự nhưng giảm throughput.
- **Retry riêng theo key:** đưa message lỗi vào retry flow riêng, đồng thời giữ sequence/version để consumer phát hiện gap.
- **Cho phép tiếp tục có điều kiện:** chỉ khi nghiệp vụ cho phép xử lý out-of-order hoặc event có thể được áp dụng độc lập.
- **Rebuild state:** lưu event/version và tái dựng aggregate khi có đủ event theo đúng thứ tự.

Cần xác định ordering guarantee của broker: thứ tự có thể chỉ được bảo đảm trong một partition hoặc message group, không phải toàn topic. Retry topic có thể thay đổi thứ tự giao lại. Consumer cần kiểm tra sequence/version nếu thiếu hoặc đảo thứ tự có thể gây sai dữ liệu.

## 11. Timeout, visibility lease và acknowledgement

Retry policy phải phối hợp với timeout xử lý và cơ chế ack của broker.

- Với broker dùng visibility timeout/lease, thời gian lease phải đủ cho xử lý hợp lệ hoặc được gia hạn bằng heartbeat.
- Nếu lease hết khi consumer vẫn xử lý, broker có thể giao message cho worker khác, tạo xử lý song song.
- Nếu ack trước khi side effect commit, crash có thể làm mất message dù dữ liệu chưa được ghi.
- Nếu commit xong nhưng ack thất bại, broker có thể redeliver; idempotency phải xử lý tình huống này.
- Nếu consumer giữ message quá lâu, cần heartbeat, timeout và cancellation phù hợp.
- Với Kafka-like consumer, offset commit cần được phối hợp với kết quả xử lý; commit offset trước khi xử lý bền vững có thể làm mất khả năng replay.

Không có một thứ tự ack/commit chung cho mọi broker. Cần đọc semantics nền tảng và chứng minh bằng failure test. Nguyên tắc là không đánh dấu message hoàn tất trước khi kết quả cần bảo toàn đã được commit hoặc chuyển giao bền vững.

## 12. Quản lý retry và DLQ khi dependency outage

Khi dependency ngừng hoạt động, nhiều message hợp lệ có thể thất bại cùng lúc. Cần tránh đưa toàn bộ message vào DLQ hoặc tạo retry storm.

Một quy trình tham khảo:

1. Phát hiện dependency degradation qua error rate, latency và health signal.
2. Giảm concurrency hoặc pause consumer nếu cần bảo vệ dependency.
3. Dùng circuit breaker hoặc retry delay dài hơn để tránh gọi liên tục.
4. Giữ message trong broker/retry store trong thời gian retention cho phép.
5. Theo dõi queue age, backlog, expiry và capacity.
6. Khi dependency phục hồi, tăng concurrency/drain rate từ từ.
7. Theo dõi retry success, duplicate, lag và business reconciliation.
8. Chỉ redrive DLQ sau khi nguyên nhân đã được xác định và xử lý.

Nếu message gần hết deadline, cần quyết định theo nghiệp vụ: bỏ qua, đánh dấu expired, chuyển sang xử lý bù hoặc yêu cầu can thiệp. Không tự động thực hiện một thao tác đã hết giá trị chỉ để làm queue giảm nhanh.

## 13. Replay và redrive an toàn

Replay có thể làm thay đổi dữ liệu production. Cần có quy trình như một thao tác release/operation, không phải nút bấm tùy ý.

Trước replay, xác minh:

- Nguyên nhân gốc đã được khắc phục.
- Consumer version hiện tại hỗ trợ schema/payload.
- Message vẫn còn giá trị nghiệp vụ và chưa hết deadline.
- Idempotency/deduplication còn hiệu lực.
- Side effect bên ngoài có thể được tra cứu hoặc bảo vệ bằng key.
- Thứ tự theo key/aggregate được giữ hoặc đã có phương án xử lý gap.
- Số lượng và tốc độ replay không vượt capacity.
- Có người phê duyệt và phạm vi replay rõ ràng.

### Chọn phạm vi replay

Có thể replay theo message ID, time range, partition, business key hoặc nhóm lỗi. Ưu tiên phạm vi nhỏ để xác minh trước. Không replay toàn bộ DLQ nếu trong đó có nhiều loại lỗi, schema version hoặc trạng thái nghiệp vụ khác nhau.

### Ghi nhận replay

Tạo replay run ID riêng, ghi người yêu cầu, người phê duyệt, nguồn message, consumer version, số lượng dự kiến, tốc độ, thời điểm và kết quả. Giữ original message ID và correlation ID để truy vết. Có thể tạo trace mới cho lần replay và liên kết với trace gốc.

### Xử lý kết quả replay

Message replay thành công cần được ghi nhận là resolved/processed theo policy. Message vẫn lỗi cần quay lại quarantine hoặc DLQ với attempt/error history mới, không tạo vòng lặp vô hạn giữa DLQ và primary queue. Message không còn hợp lệ có thể cần terminal disposition: discard có phê duyệt, compensation hoặc đánh dấu expired.

## 14. Quan sát retry, queue và DLQ

Chỉ số cần giúp operator biết message đang chậm, thất bại, bị thử lại hay bị cách ly.

Theo dõi tối thiểu:

- Queue depth/backlog và oldest message age.
- Consumer lag, processing rate và in-flight messages.
- Success/failure rate theo consumer, handler, error category và schema version.
- Retry count/rate, attempt distribution và retry delay.
- Retry topic depth và age.
- DLQ/quarantine depth, arrival rate và oldest message age.
- Tỷ lệ message được replay thành công, replay thất bại và terminally discarded.
- Redelivery count, visibility timeout expiry, ack/nack và commit failure.
- Idempotency hit/duplicate suppression rate.
- Dependency error rate, latency, circuit breaker state và rate-limit response.
- Message expiry, retention headroom và disk/storage capacity.

### Alert theo tác động

Alert có thể kích hoạt khi:

- DLQ có message thuộc luồng critical hoặc số lượng tăng đột biến.
- Oldest message age vượt SLA nghiệp vụ.
- Retry rate tăng cao đồng thời success rate giảm.
- Queue backlog tăng và drain rate không đủ bắt kịp.
- Một schema version bắt đầu thất bại hàng loạt.
- Consumer lag hoặc visibility timeout expiry tăng bất thường.
- DLQ message gần hết retention hoặc message quan trọng gần hết deadline.
- Replay thất bại lặp lại hoặc tạo side effect trùng.

Không phải mọi message trong DLQ đều cần page ngay. Có thể dùng severity theo loại event, business criticality, age và volume. Tuy nhiên, DLQ không có owner hoặc không có cảnh báo là rủi ro vận hành.

### Log và trace

Log nên có message ID, correlation ID, consumer, attempt, error category, original topic và replay run ID khi áp dụng. Trace cần thể hiện receive/process/ack và dependency calls. Không dùng message ID làm metric label nếu cardinality lớn; đưa ID vào log/trace và metric chỉ giữ dimension có tập giá trị được kiểm soát.

## 15. Runbook xử lý message bị cách ly

Runbook cần giúp người trực đi từ cảnh báo đến quyết định xử lý mà không phải đoán.

Một trình tự tham khảo:

1. Xác định queue/topic, consumer, thời điểm và mức độ nghiệp vụ.
2. Kiểm tra DLQ depth, oldest age, error category và schema version.
3. Chọn một số message đại diện; truy vấn metadata và sanitized payload.
4. Dùng correlation/message ID để tìm producer, trace, log và các bước nghiệp vụ liên quan.
5. Phân loại lỗi: transient, permanent, schema incompatibility, business validation, security hoặc unknown.
6. Kiểm tra dependency health, consumer deployment và thay đổi gần thời điểm lỗi.
7. Xác định message còn hiệu lực hay đã hết hạn.
8. Nếu lỗi tạm thời, xác nhận dependency phục hồi rồi redrive có giới hạn.
9. Nếu lỗi payload/schema, sửa producer/consumer hoặc chuyển đổi payload theo quy trình được review.
10. Nếu side effect có thể đã xảy ra, tra cứu trạng thái và đối soát trước khi replay.
11. Thực hiện replay theo phạm vi nhỏ, có phê duyệt và replay run ID.
12. Xác minh kết quả nghiệp vụ, duplicate suppression và queue/DLQ drain.
13. Ghi disposition cuối cùng, owner và action item để ngăn tái diễn.

Runbook cần chỉ rõ ai được replay, ai được xóa/discard, cách truy cập payload nhạy cảm và khi nào phải kích hoạt incident process.

## 16. Ví dụ: consumer không xử lý được event thanh toán

Payment Service phát event PaymentSucceeded vào topic payment-events. Order Service consume event để cập nhật đơn hàng. Sau một lần deploy, consumer mới thay đổi schema expectation và không đọc được trường paymentReference của một phiên bản event cũ.

Nếu consumer retry vô hạn, cùng message tiếp tục thất bại và có thể chặn partition. Nếu bỏ qua message, đơn hàng có thể giữ trạng thái chờ dù thanh toán đã thành công.

Quy trình xử lý:

1. Consumer phân loại lỗi deserialize/schema là permanent với phiên bản hiện tại.
2. Message được chuyển vào quarantine/DLQ với original message ID, correlation ID, schema version, producer version và lỗi đã sanitize.
3. Alert báo số message lỗi theo schema version và oldest age.
4. Nhóm xác định producer cũ vẫn phát schema version hợp lệ theo contract, nhưng consumer mới đã bỏ compatibility.
5. Nhóm triển khai consumer hỗ trợ cả schema cũ và mới, kiểm thử trên payload đại diện.
6. Kiểm tra idempotency store và trạng thái đơn hàng để xác định event đã được áp dụng hay chưa.
7. Replay một nhóm nhỏ theo message ID, xác minh trạng thái order và payment reference.
8. Sau khi đạt tiêu chí, redrive phần còn lại với concurrency giới hạn và theo dõi duplicate suppression.
9. Đối soát payment provider với order state và lưu replay report.

Nhóm không tạo một payment request mới và không đổi business correlation ID khi replay event. Replay chỉ áp dụng event đã phát, với kiểm tra idempotency và trạng thái hiện tại.

## 17. Kiểm thử retry và cách ly trước go-live

Cần kiểm thử cả trường hợp lỗi tạm thời, lỗi vĩnh viễn và lỗi không rõ kết quả.

| Kịch bản | Điều cần xác minh |
|---|---|
| Dependency timeout ngắn | Retry có backoff/jitter và thành công khi dependency phục hồi |
| Dependency outage kéo dài | Retry budget, circuit breaker, queue retention và pause behavior |
| HTTP 429/rate limit | Consumer tôn trọng retry-after hoặc policy throttling |
| Payload malformed | Message được cách ly, không retry vô hạn |
| Schema version không hỗ trợ | DLQ/quarantine giữ schema metadata và payload an toàn |
| Business validation failure | Có disposition và owner nghiệp vụ, không lặp vô nghĩa |
| Worker crash trước commit | Message được redeliver và side effect không bị nhân đôi |
| Crash sau commit trước ack | Redelivery được idempotency xử lý |
| Visibility lease hết hạn | Không tạo xử lý song song ngoài ý muốn hoặc side effect trùng |
| Retry topic publish/ack failure | Không mất message; duplicate được xử lý |
| DLQ storage unavailable | Có hành vi bảo vệ, alert và không ack làm mất message |
| Replay cùng message nhiều lần | Idempotency/deduplication giữ kết quả đúng |
| Out-of-order message | Sequence/version hoặc policy ordering phát hiện và xử lý |
| Message hết hạn | Không thực hiện side effect không còn giá trị |
| Replay sau schema migration | Consumer tương thích và có validation trước khi redrive |

### Tiêu chí pass/fail

Định nghĩa trước các tiêu chí như:

- Retry chỉ áp dụng cho lỗi đã phân loại.
- Số attempt và tổng retry window không vượt policy.
- Backoff/jitter phân tán tải khi nhiều message lỗi đồng thời.
- Retry không làm vượt retry budget hoặc gây dependency overload.
- Poison message được cách ly sau điều kiện đã định.
- DLQ/quarantine giữ đủ metadata để điều tra.
- Crash trước/sau commit không làm mất hoặc nhân side effect.
- Replay có quyền, audit, giới hạn tốc độ và kết quả truy vết.
- Queue age, DLQ depth và alert phản ánh đúng tình trạng.

## 18. Bằng chứng cần có trong Operational Readiness Review

ORR cần chứng minh message lỗi được xử lý có kiểm soát, không bị mất, retry vô hạn hoặc mắc kẹt không ai chịu trách nhiệm.

| Nhóm bằng chứng | Nội dung | Câu hỏi review |
|---|---|---|
| Error classification | Bảng lỗi retryable/permanent/unknown và mapping exception | Consumer có phân biệt lỗi tạm thời với poison message không? |
| Retry policy | Max attempts, backoff, jitter, retry window và budget | Retry có giới hạn và không khuếch đại tải không? |
| Delivery semantics | Ack/commit, redelivery, visibility/lease và ordering | Có hiểu hành vi broker khi crash và timeout không? |
| Idempotency | Inbox/deduplication, idempotency key và retention | Redelivery/replay có tạo side effect trùng không? |
| Retry routing | Retry topic/queue, delay, routing và publish/ack atomicity | Message có thể mất hoặc nhân đôi khi chuyển queue không? |
| DLQ/quarantine | Trigger, metadata, retention, encryption, access và owner | Message lỗi có được giữ an toàn và có người xử lý không? |
| Replay/redrive | Approval, scope, rate limit, replay ID và disposition | Có thể phát lại có kiểm soát và truy vết không? |
| Observability | Backlog, oldest age, attempt, error category, DLQ và replay metrics | Operator có phát hiện message bị kẹt hoặc lỗi hàng loạt không? |
| Resilience tests | Dependency outage, poison message, crash, duplicate và replay | Các failure mode quan trọng đã được thử chưa? |
| Runbook | Phân loại, điều tra, replay, discard, escalation và owner | Người trực có thể xử lý mà không tự suy đoán không? |

Bằng chứng nên gồm retry configuration, broker policy, consumer code/config version, idempotency design, DLQ schema, access policy, dashboard, alert, test report và replay record. Ghi rõ broker/version, consumer group, topic/queue, môi trường, tải thử và giới hạn chưa kiểm chứng.

### Câu hỏi review trước go-live

- Các loại lỗi đã được phân loại và có hành động retry/cách ly tương ứng chưa?
- Retry có max attempts, backoff, jitter, deadline và retry budget không?
- Có retry ở nhiều tầng gây nhân tải không?
- Consumer có idempotent và xử lý crash trước/sau commit đúng không?
- Ack/offset/visibility lease có phù hợp thời gian xử lý không?
- Retry topic có giữ metadata và xử lý atomicity khi publish/ack lỗi không?
- Poison message có được đưa vào DLQ/quarantine trước khi chặn luồng chính không?
- DLQ có owner, retention, encryption, quyền truy cập và alert không?
- Replay có phê duyệt, giới hạn phạm vi/tốc độ, audit và idempotency không?
- Ordering theo key/partition có được bảo toàn hoặc phát hiện gap không?
- Có theo dõi backlog, oldest age, retry rate, DLQ depth và message expiry không?
- Runbook có hướng dẫn xác minh side effect trước replay không?

## 19. Những sai lầm thường gặp

- Retry mọi exception: lỗi payload hoặc business rule không tự biến mất.
- Retry ngay lập tức: tạo vòng lặp nóng và làm dependency quá tải.
- Không giới hạn attempt: message có thể chiếm tài nguyên vô hạn.
- Không có jitter: nhiều consumer retry cùng lúc sau outage.
- Retry ở mọi tầng: số attempt thực tế tăng theo cấp số nhân.
- Đưa mọi lỗi vào DLQ ngay lập tức: lỗi transient hàng loạt tạo backlog cách ly không cần thiết.
- Đưa poison message vào retry vô hạn: chặn partition hoặc làm queue age tăng.
- Ack trước khi commit: crash có thể làm mất message.
- Commit rồi ack nhưng không idempotent: redelivery có thể lặp side effect.
- Xóa dedupe record quá sớm: replay cũ có thể thực hiện lại thao tác.
- Replay toàn bộ DLQ một lần: tạo tải đột biến, sai thứ tự và side effect trùng.
- Không giữ original ID và error history: không thể dựng lại nguồn gốc lỗi.
- Cho phép mọi operator replay/discard: tăng rủi ro thay đổi dữ liệu không kiểm soát.
- Coi DLQ là nơi lưu trữ vĩnh viễn: message có thể hết retention hoặc bị quên xử lý.
- Không đo oldest message age: queue có thể ít message nhưng một giao dịch quan trọng đã bị treo lâu.
- Không đối soát sau replay: consumer thành công không chứng minh trạng thái nghiệp vụ đã đúng.

## 20. Checklist thiết lập retry và cách ly trước go-live

1. Đã phân loại transient, permanent, unknown và lỗi kết quả không xác định chưa?
2. Retry policy có max attempts, backoff, jitter, deadline và retry budget chưa?
3. Các tầng retry đã được phối hợp để tránh retry storm chưa?
4. Consumer có idempotency/deduplication phù hợp với side effect chưa?
5. Retention của idempotency record có dài hơn cửa sổ retry/redelivery/replay không?
6. Ack/commit, visibility lease, heartbeat và timeout có được kiểm thử khi worker crash không?
7. Retry topic/queue có delay, routing và metadata cần thiết không?
8. Publish retry message và ack message nguồn có xử lý failure window không?
9. Poison message, schema error và business validation failure có đường cách ly rõ không?
10. DLQ/quarantine có metadata, encryption, retention, owner và quyền truy cập phù hợp không?
11. Replay/redrive có phê duyệt, replay run ID, rate limit, idempotency và audit không?
12. Ordering, sequence/version và message expiry có được xử lý theo nghiệp vụ không?
13. Dashboard/alert có queue depth, oldest age, retry rate, DLQ depth và replay outcome không?
14. Runbook có hướng dẫn điều tra, xác minh side effect, replay hoặc terminal disposition không?
15. Đã thử dependency outage, poison message, crash trước/sau commit, duplicate và replay chưa?
16. Các giới hạn, ngoại lệ và rủi ro còn lại có owner và người chấp nhận phù hợp không?

Thiết lập retry và cách ly thông điệp không xử lý được giúp hệ thống tự phục hồi trước lỗi tạm thời, đồng thời cô lập lỗi không thể giải quyết tự động để bảo vệ các message khác. Khi retry có giới hạn, consumer idempotent, DLQ có owner và replay được kiểm soát bằng bằng chứng, ORR có thể xác nhận luồng bất đồng bộ đủ an toàn để vận hành production.

