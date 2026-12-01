# Kiểm tra ranh giới giao dịch và hành vi khi xử lý thất bại giữa chừng

Một yêu cầu tạo đơn hàng có thể ghi dữ liệu vào database, gọi dịch vụ thanh toán, phát message và gửi thông báo. Nếu tiến trình dừng sau khi đã trừ tiền nhưng trước khi ghi nhận đơn hàng, hệ thống có thể để lại một giao dịch không nhất quán. Nếu client timeout sau khi database đã commit, người dùng có thể gửi lại yêu cầu và tạo đơn trùng. Nếu message được gửi hai lần, worker có thể thực hiện cùng một tác vụ nhiều lần.

Những tình huống này không nhất thiết xuất phát từ một lỗi duy nhất. Chúng thường xuất hiện khi một quy trình đi qua nhiều thành phần, mỗi thành phần có ranh giới lưu trữ và thời điểm xác nhận riêng. Vì vậy, đánh giá Operational Readiness cần xác định rõ **ranh giới giao dịch**, trạng thái dữ liệu sau từng bước và cách hệ thống phục hồi khi tiến trình thất bại giữa chừng.

Một thiết kế tốt phải trả lời được: thao tác nào cần nguyên tử, khi nào dữ liệu được xem là đã commit, điều gì xảy ra nếu phản hồi bị mất, request hoặc message được gửi lại thì có tạo tác dụng phụ trùng không, và ai có thể xác minh cũng như xử lý các trạng thái dở dang.

## 1. Ranh giới giao dịch là gì?

**Transaction boundary (ranh giới giao dịch)** xác định nhóm thao tác dữ liệu nào được xem là một đơn vị xử lý nhất quán. Trong một transaction cơ sở dữ liệu, các thay đổi thuộc transaction thường được commit cùng nhau hoặc rollback cùng nhau theo bảo đảm của hệ quản trị dữ liệu.

Ví dụ, khi tạo đơn hàng, một transaction cục bộ có thể:

- Tạo bản ghi đơn hàng.
- Tạo các dòng chi tiết đơn.
- Ghi nhận trạng thái ban đầu.
- Ghi một sự kiện vào bảng outbox để phát thông báo sau commit.

Nếu một thao tác trong nhóm thất bại trước commit, toàn bộ thay đổi trong transaction được rollback. Nếu commit thành công, các thay đổi thuộc transaction trở thành dữ liệu đã được xác nhận theo cơ chế của database.

Ranh giới giao dịch không tự động bao gồm các hệ thống bên ngoài. Một transaction database không thể tự rollback một khoản thanh toán đã được nhà cung cấp xử lý, một email đã gửi hoặc một message đã được consumer nhận. Khi quy trình đi qua nhiều hệ thống, cần thiết kế cách phối hợp, trạng thái trung gian và hành động bù.

### Một transaction nên bảo vệ điều gì?

Hãy bắt đầu từ invariant (bất biến nghiệp vụ): điều kiện nào phải luôn đúng trong dữ liệu đã commit?

Ví dụ:

- Tổng tiền của các dòng đơn phải khớp tổng tiền đơn hàng theo quy tắc làm tròn.
- Một mã giao dịch thanh toán không được gắn vào hai đơn hàng khác nhau.
- Số lượng tồn kho không được giảm xuống dưới giới hạn nghiệp vụ.
- Một yêu cầu chỉ được ghi nhận thành công một lần theo idempotency key.
- Trạng thái đơn không được chuyển từ Cancelled trở lại Paid nếu quy trình không cho phép.

Transaction boundary cần bao phủ các thay đổi cục bộ cần thiết để giữ invariant. Nếu invariant trải qua nhiều database hoặc dịch vụ độc lập, một transaction đơn lẻ có thể không đủ; cần xác định giao thức nhất quán phù hợp.

## 2. ACID và giới hạn của transaction database

Transaction trong hệ quản trị dữ liệu quan hệ thường được mô tả qua bốn thuộc tính ACID:

- **Atomicity:** các thay đổi trong transaction được áp dụng cùng nhau hoặc không được áp dụng.
- **Consistency:** transaction đưa dữ liệu từ một trạng thái hợp lệ sang một trạng thái hợp lệ theo constraint và invariant được hệ thống bảo vệ.
- **Isolation:** các transaction đồng thời không nhìn thấy hoặc can thiệp lẫn nhau ngoài mức mà isolation level cho phép.
- **Durability:** sau khi commit thành công, dữ liệu được lưu bền vững theo cam kết của hệ quản trị và cấu hình lưu trữ.

ACID không có nghĩa mọi lỗi đều được tự động sửa. Constraint chỉ bảo vệ những điều kiện đã được khai báo; transaction không biết quy tắc nghiệp vụ chưa được mô hình hóa. Durability cũng phụ thuộc cấu hình database, replication, storage và chính sách phục hồi.

Transaction database thường bảo vệ dữ liệu trong một resource manager. Nếu quy trình gọi thêm Payment API hoặc gửi message ra broker, commit database không làm các hệ thống đó cùng commit trong một thao tác nguyên tử.

Không nên kéo dài transaction chỉ để chờ một lời gọi mạng. Việc giữ lock và connection trong lúc chờ dependency làm tăng contention, dễ gây deadlock, cạn pool và làm transaction thất bại khi dependency chậm.

## 3. Chọn ranh giới transaction hợp lý

Một transaction nên đủ lớn để bảo vệ invariant nhưng đủ ngắn để giảm thời gian giữ lock và tài nguyên.

Khi thiết kế, hãy xác định:

1. Những bản ghi nào phải thay đổi cùng nhau?
2. Constraint nào cần được database bảo vệ?
3. Có thể kiểm tra điều kiện trước transaction nhưng vẫn phải xác minh lại trong transaction không?
4. Có lời gọi mạng hoặc thao tác chậm nào đang nằm bên trong transaction không?
5. Nếu transaction rollback, có tác dụng phụ bên ngoài nào đã xảy ra không?
6. Nếu commit thành công nhưng phản hồi bị mất, caller sẽ xác định kết quả thế nào?
7. Có thể chia quy trình thành các bước với trạng thái trung gian và hành động bù không?

Ví dụ tạo đơn hàng, transaction cục bộ có thể tạo Order ở trạng thái PendingPayment và ghi PaymentRequested vào outbox. Sau commit, một worker gửi yêu cầu thanh toán. Khi có kết quả, một transaction khác cập nhật trạng thái thanh toán và đơn hàng.

Cách chia này giúp transaction database ngắn và không giữ lock trong lúc chờ nhà cung cấp. Đổi lại, quy trình có trạng thái trung gian và cần xử lý message lặp, timeout cũng như kết quả đến trễ.

## 4. Isolation level và lỗi khi có transaction đồng thời

Khi nhiều request cùng đọc và ghi dữ liệu, kết quả có thể phụ thuộc isolation level và cách khóa.

Các hiện tượng thường gặp:

- **Dirty read:** transaction đọc dữ liệu chưa commit của transaction khác.
- **Non-repeatable read:** cùng một hàng được đọc hai lần nhưng giá trị thay đổi do transaction khác commit giữa hai lần đọc.
- **Phantom read:** truy vấn cùng điều kiện ở hai thời điểm trả về tập hàng khác nhau do transaction khác thêm hoặc xóa hàng phù hợp.
- **Lost update:** hai transaction cùng đọc một giá trị, cùng tính toán rồi ghi đè khiến một cập nhật bị mất.
- **Write skew:** hai transaction cập nhật các hàng khác nhau dựa trên cùng một điều kiện tổng thể, khiến invariant bị vi phạm.

Isolation level và cách triển khai cụ thể khác nhau giữa các hệ quản trị dữ liệu. Không nên giả định tên isolation level có cùng hành vi chi tiết trên mọi database.

Các kỹ thuật bảo vệ thường dùng:

- Constraint, unique index, foreign key và check constraint.
- Khóa hàng hoặc khóa theo phạm vi khi cần tuần tự hóa thao tác.
- Optimistic concurrency bằng version hoặc compare-and-swap.
- Pessimistic locking cho các thao tác cạnh tranh cao và cần giữ quyền cập nhật.
- Serializable isolation khi invariant cần bảo đảm ở mức transaction, kèm khả năng xử lý serialization failure.

Ví dụ, hai request cùng đặt sản phẩm cuối cùng trong kho. Nếu cả hai chỉ đọc quantity = 1 rồi ghi quantity = 0, cả hai có thể tạo đơn dù chỉ còn một sản phẩm. Cần dùng cập nhật có điều kiện, khóa phù hợp hoặc constraint để chỉ một transaction thành công.

## 5. Commit, rollback và các điểm thất bại giữa chừng

Một quy trình cần phân tích các điểm mà tiến trình có thể dừng:

| Thời điểm thất bại | Trạng thái có thể xảy ra | Cách xử lý cần có |
|---|---|---|
| Trước khi bắt đầu transaction | Chưa có thay đổi dữ liệu | Client có thể thử lại theo chính sách |
| Trong transaction, trước commit | Một số lệnh đã chạy nhưng chưa commit | Database rollback khi transaction bị hủy hoặc kết nối kết thúc theo semantics của hệ quản trị |
| Trong lúc commit | Caller không biết commit thành công hay chưa | Tra cứu bằng transaction/business key; không giả định rollback |
| Sau commit, trước khi trả response | Dữ liệu đã được ghi nhưng client có thể timeout | Retry phải idempotent hoặc tra cứu kết quả cũ |
| Sau commit, trước khi phát message | Database đã đổi nhưng downstream chưa biết | Dùng outbox hoặc cơ chế phát sự kiện có thể phục hồi |
| Sau khi gửi message, trước khi đánh dấu đã gửi | Message có thể được gửi lại | Consumer phải idempotent hoặc có deduplication |
| Sau side effect bên ngoài, trước khi ghi nhận kết quả | Provider đã xử lý nhưng dịch vụ chưa cập nhật | Tra cứu trạng thái, dùng idempotency key hoặc reconciliation |

Điểm quan trọng là **timeout không đồng nghĩa với rollback**. Nếu client mất kết nối đúng lúc commit, database có thể đã commit thành công dù caller không nhận được xác nhận. Tương tự, nếu một HTTP request tới payment provider timeout, provider có thể đã xử lý giao dịch.

Khi kết quả không chắc chắn, hệ thống cần một cách tra cứu trạng thái theo định danh ổn định. Không nên gửi lại một thao tác có side effect chỉ vì chưa nhận được response.

## 6. Idempotency để xử lý request gửi lại

**Idempotency** là thuộc tính mà việc thực hiện cùng một yêu cầu nhiều lần với cùng định danh hoặc cùng nội dung được kiểm soát sẽ tạo ra kết quả nghiệp vụ tương đương với việc thực hiện một lần.

Idempotency đặc biệt quan trọng khi:

- Client retry do timeout hoặc mất kết nối.
- Gateway hoặc proxy tự gửi lại request.
- Worker nhận lại message sau khi visibility timeout.
- Người dùng nhấn nút nhiều lần.
- Một tiến trình bị restart sau khi side effect đã xảy ra nhưng trước khi ghi nhận hoàn tất.

Một mẫu phổ biến là idempotency key:

1. Client tạo key duy nhất cho một thao tác logic và gửi trong request.
2. Server lưu key cùng trạng thái xử lý và định danh kết quả.
3. Nếu key đã hoàn tất, server trả lại kết quả đã lưu.
4. Nếu key đang xử lý, server trả trạng thái phù hợp hoặc cho phép client truy vấn sau.
5. Nếu key được dùng lại với payload khác, server từ chối để tránh nhập nhằng.

Key cần được lưu với unique constraint để hai request đồng thời không cùng tạo hai bản ghi. Việc lưu key và kết quả phải có ranh giới transaction phù hợp với dữ liệu nghiệp vụ.

Không nên dùng một key cho hai thao tác nghiệp vụ khác nhau. Cũng cần xác định thời hạn lưu idempotency record dài hơn khoảng thời gian client, gateway hoặc hệ thống bên ngoài có thể retry.

## 7. Idempotency không đồng nghĩa với exactly-once delivery

Trong hệ thống phân tán, message có thể được giao lại khi consumer không xác nhận kịp, broker mất kết nối hoặc consumer restart. Nhiều hệ thống cung cấp at-least-once delivery: message có thể được giao một hoặc nhiều lần, nhưng hệ thống cố gắng không làm mất message đã được xác nhận theo hợp đồng.

Exactly-once processing trên toàn bộ quy trình nhiều hệ thống là một cam kết khó đạt được. Một broker có thể bảo đảm một số semantics trong phạm vi riêng của nó, nhưng side effect ở database, payment provider và dịch vụ khác vẫn cần cơ chế phối hợp.

Thiết kế thực tế thường kết hợp:

- At-least-once delivery.
- Consumer idempotency hoặc inbox/deduplication table.
- Unique business key.
- Transaction cục bộ để ghi kết quả và đánh dấu message đã xử lý cùng nhau.
- Retry có giới hạn và dead-letter queue.
- Reconciliation cho các trạng thái không chắc chắn.

Consumer nên lưu message ID hoặc business event ID đã xử lý trong cùng transaction với thay đổi nghiệp vụ. Nếu message được giao lại, consumer phát hiện ID đã tồn tại và không lặp lại side effect.

## 8. Transactional Outbox để tránh mất sự kiện

Một lỗi phổ biến là ghi database thành công rồi gửi message riêng. Nếu tiến trình dừng giữa hai thao tác, dữ liệu đã commit nhưng sự kiện không được phát. Nếu gửi message trước rồi database rollback, consumer có thể nhận sự kiện cho một thay đổi chưa tồn tại.

**Transactional Outbox** giải quyết khoảng trống này bằng cách ghi dữ liệu nghiệp vụ và bản ghi sự kiện vào cùng một transaction database.

Quy trình:

1. Transaction tạo hoặc cập nhật dữ liệu nghiệp vụ.
2. Cùng transaction ghi một outbox event với event ID duy nhất.
3. Commit transaction.
4. Một publisher đọc các outbox event chưa gửi và publish tới broker.
5. Publisher chỉ đánh dấu event đã gửi sau khi broker xác nhận publish; nếu xác nhận bị mất, event có thể được gửi lại và cần xử lý như trường hợp message trùng.
6. Consumer xử lý event theo cách idempotent.

Nếu publisher gửi message thành công nhưng chết trước khi đánh dấu sent, nó có thể gửi lại sau khi khởi động. Vì vậy, outbox tránh mất sự kiện nhưng không tự loại bỏ message trùng; consumer vẫn cần idempotency.

Ví dụ:

~~~mermaid
flowchart TD
    A[Create order request] --> B[DB transaction]
    B --> C[Insert order]
    B --> D[Insert outbox event]
    C --> E[Commit]
    D --> E
    E --> F[Outbox publisher]
    F --> G[Message broker]
    G --> H[Idempotent consumer]
    H --> I[Update downstream state]
~~~

Outbox cần có chính sách retry, số lần thử, tuổi event, dead-letter hoặc trạng thái lỗi, retention và cách xử lý event bị kẹt. Cần theo dõi outbox backlog và thời gian từ lúc commit đến lúc event được publish.

## 9. Inbox pattern và xử lý message trùng

Inbox pattern giúp consumer ghi nhận message đã nhận hoặc đã xử lý. Message ID cần có unique constraint trong phạm vi phù hợp.

Một transaction consumer có thể:

1. Kiểm tra hoặc insert message ID vào inbox.
2. Nếu ID đã tồn tại và đã xử lý, bỏ qua tác dụng phụ trùng.
3. Nếu mới, áp dụng thay đổi nghiệp vụ.
4. Ghi trạng thái processed.
5. Commit thay đổi và inbox record cùng nhau.
6. Chỉ xác nhận message với broker sau khi transaction commit thành công.

Nếu consumer commit database nhưng chết trước khi ack message, broker có thể giao lại. Inbox giúp lần giao lại nhận ra message đã xử lý. Nếu ack trước khi commit và consumer chết, message có thể bị mất khỏi luồng xử lý trong khi dữ liệu chưa được ghi.

Inbox cần xác định retention. Xóa deduplication record quá sớm có thể khiến message cũ được xử lý lại nếu broker hoặc hệ thống replay message sau đó. Thời hạn lưu phải phù hợp với chính sách replay và vòng đời sự kiện.

## 10. Giao dịch phân tán và Saga

Khi một nghiệp vụ đi qua nhiều dịch vụ độc lập, không nên giả định có thể dùng một transaction ACID duy nhất cho tất cả. Một lựa chọn là **Saga**: chia quy trình thành các local transaction, mỗi bước commit độc lập và có hành động bù (compensation) khi quy trình không thể tiếp tục.

Ví dụ tạo đơn:

1. Order Service tạo đơn ở trạng thái Pending.
2. Inventory Service giữ hàng.
3. Payment Service yêu cầu thanh toán.
4. Order Service chuyển đơn sang Confirmed.

Nếu thanh toán thất bại sau khi giữ hàng, Saga có thể gọi hành động bù để giải phóng hàng và chuyển đơn sang PaymentFailed hoặc Cancelled.

Compensation không phải lúc nào cũng là rollback vật lý. Nếu email đã gửi hoặc khách hàng đã nhìn thấy thông báo, không thể xóa sự kiện đã xảy ra. Hành động bù thường là một nghiệp vụ mới nhằm đưa hệ thống về trạng thái được chấp nhận, ví dụ hoàn tiền, hủy giữ hàng hoặc gửi thông báo điều chỉnh.

Saga có thể được điều phối theo hai cách:

- **Orchestration:** một coordinator quản lý trạng thái và gọi từng bước.
- **Choreography:** các dịch vụ phản ứng với sự kiện của nhau mà không có một coordinator trung tâm.

Orchestration dễ quan sát trình tự và trạng thái tổng thể hơn, nhưng coordinator trở thành một thành phần cần vận hành. Choreography giảm phụ thuộc vào coordinator nhưng luồng sự kiện có thể khó theo dõi khi có nhiều nhánh.

Saga cần xử lý timeout, retry, message trùng, sự kiện đến sai thứ tự, bước bù thất bại và quy trình can thiệp thủ công. Trạng thái Saga phải được lưu bền vững để tiến trình có thể tiếp tục sau restart.

## 11. Thiết kế state machine cho quy trình nhiều bước

Không nên biểu diễn một quy trình phân tán chỉ bằng một cờ success/failed. Cần các trạng thái phản ánh tiến trình thực tế.

Ví dụ đơn hàng:

| Trạng thái | Ý nghĩa | Chuyển tiếp hợp lệ ví dụ |
|---|---|---|
| Pending | Đơn đã được tiếp nhận | ReservingInventory |
| ReservingInventory | Đang giữ hàng | PendingPayment hoặc InventoryFailed |
| PendingPayment | Hàng đã giữ, chờ thanh toán | Confirmed hoặc PaymentFailed |
| Confirmed | Đơn đã xác nhận | Fulfillment |
| PaymentFailed | Thanh toán thất bại | ReleasingInventory |
| ReleasingInventory | Đang giải phóng hàng | Cancelled hoặc CompensationRequired |
| CompensationRequired | Hành động bù chưa hoàn tất | Compensating hoặc ManualReview |
| Cancelled | Quy trình đã hủy theo quy tắc | Không chuyển lại nếu không có luồng mới |

State machine nên định nghĩa:

- Trạng thái bắt đầu và trạng thái kết thúc.
- Sự kiện được phép tạo chuyển tiếp.
- Điều kiện và quyền thực hiện chuyển tiếp.
- Timeout cho trạng thái chờ.
- Retry policy và số lần thử.
- Hành động bù cho từng bước có side effect.
- Cách xử lý sự kiện đến trễ hoặc trùng.
- Trạng thái cần can thiệp thủ công.

Nên dùng constraint hoặc optimistic concurrency để tránh hai worker cùng chuyển trạng thái dựa trên một version cũ. Ví dụ, update chỉ thành công khi current_state = PendingPayment và version = 4; nếu một worker khác đã cập nhật, thao tác phải đọc lại trạng thái mới.

## 12. Ordering và tính nhất quán của sự kiện

Một số quy trình yêu cầu sự kiện được xử lý theo thứ tự. Ví dụ OrderCreated phải được xử lý trước PaymentCompleted. Nếu event đến sai thứ tự, consumer có thể cập nhật trạng thái không hợp lệ.

Các cách kiểm soát:

- Dùng aggregate ID hoặc partition key để giữ thứ tự trong phạm vi một thực thể.
- Gắn sequence number hoặc version vào event.
- Consumer kiểm tra version trước khi áp dụng.
- Lưu event đến sớm vào trạng thái pending nếu sự kiện tiền nhiệm chưa có.
- Bỏ qua event cũ hoặc trùng theo quy tắc đã xác định.
- Có cơ chế replay hoặc reconciliation khi thiếu event.

Không nên giả định broker bảo đảm thứ tự toàn cục nếu hợp đồng chỉ bảo đảm thứ tự trong một partition hoặc session. Cần hiểu chính xác phạm vi ordering của nền tảng.

Nếu hai sự kiện độc lập có thể xử lý song song, không cần tuần tự hóa toàn bộ hệ thống. Chỉ giữ ordering ở phạm vi aggregate hoặc business key cần thiết để tránh giảm throughput không cần thiết.

## 13. Eventual consistency và read-after-write

Trong kiến trúc nhiều dịch vụ, một thay đổi có thể được commit ở nguồn nhưng cần thời gian để lan sang các read model hoặc hệ thống downstream. Đây là **eventual consistency**: nếu không có thêm cập nhật và quá trình truyền sự kiện hoàn tất, các bản sao cuối cùng sẽ hội tụ.

Eventual consistency không có nghĩa người dùng phải chấp nhận dữ liệu sai mà không được thông báo. Cần xác định:

- Khoảng trễ đồng bộ có thể chấp nhận.
- Màn hình hoặc API thể hiện trạng thái Pending/Processing ra sao.
- Khi nào có thể đọc lại từ nguồn chính để xác nhận.
- Hệ thống xử lý sự kiện thiếu hoặc đến trễ thế nào.
- Có thể dùng version, watermark hoặc sequence để xác định dữ liệu mới nhất không.

Với read-after-write, nếu người dùng vừa tạo đơn rồi lập tức tra cứu, hệ thống cần quyết định đọc từ nguồn chính, chờ projection cập nhật hay trả trạng thái đang đồng bộ. Không nên hiển thị “không tìm thấy” như thể thao tác tạo đơn thất bại nếu write đã commit nhưng read model chưa cập nhật.

## 14. Deadlock, serialization failure và retry transaction

Database có thể từ chối transaction vì deadlock, serialization conflict, lock timeout hoặc mất kết nối. Một số lỗi có thể retry an toàn nếu transaction được thiết kế phù hợp.

Nguyên tắc:

- Retry toàn bộ transaction từ đầu khi database yêu cầu do serialization failure hoặc deadlock được xác định là retryable.
- Không chỉ retry câu lệnh cuối nếu các câu trước phụ thuộc vào snapshot hoặc dữ liệu đã đọc.
- Giới hạn số lần thử và dùng backoff để tránh nhiều transaction lặp lại cùng lúc.
- Giữ transaction ngắn và truy cập tài nguyên theo thứ tự nhất quán để giảm deadlock.
- Không retry lỗi constraint hoặc validation không thể tự phục hồi.
- Nếu kết quả commit không rõ do mất kết nối, tra cứu trạng thái bằng business key trước khi thực hiện lại.

Transaction retry phải không tạo side effect ngoài database trước khi commit. Nếu cần gọi dịch vụ ngoài, dùng outbox hoặc Saga thay vì gọi trong transaction rồi kỳ vọng database rollback sẽ hoàn tác lời gọi đó.

## 15. Reconciliation và xử lý trạng thái không chắc chắn

Trong thực tế, có thể xuất hiện bản ghi Pending quá lâu, outbox chưa publish, payment provider đã xử lý nhưng nội bộ chưa cập nhật hoặc consumer đã ghi dữ liệu nhưng chưa ack message.

**Reconciliation** là quy trình đối chiếu trạng thái giữa các hệ thống để tìm chênh lệch và đưa chúng về trạng thái nghiệp vụ có thể chấp nhận.

Một reconciliation job có thể:

1. Tìm các giao dịch ở trạng thái trung gian quá thời hạn.
2. Tra cứu trạng thái tại hệ thống có thẩm quyền, ví dụ payment provider.
3. Đối chiếu business ID, idempotency key, amount và currency.
4. Xác định trạng thái thực tế: đã thành công, thất bại, chưa xử lý hoặc không rõ.
5. Cập nhật trạng thái nội bộ hoặc tạo tác vụ bù theo quy tắc.
6. Đưa trường hợp không thể tự quyết định vào hàng đợi review thủ công.
7. Ghi audit record và kết quả đối chiếu.

Reconciliation cần idempotent và có giới hạn quyền. Không nên tự động hoàn tiền hoặc hủy đơn chỉ dựa trên một tín hiệu thiếu chắc chắn. Các hành động tài chính cần đối chiếu dữ liệu đủ mạnh và có quy trình phê duyệt phù hợp.

## 16. Ví dụ: lỗi giữa chừng trong quy trình đặt hàng

Giả sử khách hàng gửi yêu cầu tạo đơn. Order Service ghi đơn và outbox event trong một transaction. Publisher gửi PaymentRequested. Payment Service gọi nhà cung cấp thanh toán. Nhà cung cấp xử lý thành công nhưng response bị timeout trước khi Payment Service nhận được xác nhận.

Nếu Payment Service gửi lại một yêu cầu thanh toán mới mà không dùng idempotency key, khách hàng có thể bị trừ tiền hai lần. Nếu Payment Service đánh dấu thất bại chỉ vì timeout, đơn có thể bị hủy trong khi khoản thanh toán đã thành công.

Một thiết kế có thể xử lý như sau:

- Mỗi thao tác thanh toán có payment operation ID ổn định và idempotency key được gửi tới provider nếu hợp đồng hỗ trợ.
- Khi timeout, Payment Service chuyển trạng thái sang Unknown hoặc PendingConfirmation thay vì kết luận thất bại.
- Worker tra cứu trạng thái provider bằng operation ID hoặc merchant reference.
- Khi xác nhận thành công, service phát PaymentCompleted bằng outbox.
- Order Service xử lý event idempotent và chuyển đơn sang Confirmed.
- Nếu provider xác nhận thất bại, Saga giải phóng inventory và chuyển đơn theo quy tắc nghiệp vụ.
- Nếu không thể xác định trạng thái sau thời gian quy định, reconciliation tạo case để người vận hành kiểm tra.

Như vậy, timeout được xử lý như một trạng thái chưa chắc chắn. Hệ thống tránh lặp side effect và có cách hội tụ về kết quả cuối cùng.

## 17. Kiểm thử transaction boundary và partial failure

Kiểm thử thành công ở luồng bình thường chưa đủ. Cần chủ động tạo lỗi tại các điểm chuyển trạng thái để xác minh invariant được bảo vệ.

Các tình huống nên kiểm tra:

1. Lỗi trước khi transaction bắt đầu: không tạo dữ liệu một phần.
2. Lỗi sau một số câu lệnh nhưng trước commit: transaction rollback đúng.
3. Commit thành công nhưng response bị mất: request retry không tạo bản ghi trùng.
4. Deadlock hoặc serialization failure: transaction retry từ đầu và không tạo side effect lặp.
5. Publisher dừng sau khi publish nhưng trước khi đánh dấu outbox sent: event có thể gửi lại và consumer vẫn idempotent.
6. Consumer commit nhưng chết trước ack: message giao lại không lặp tác dụng phụ.
7. Event đến sai thứ tự: state machine từ chối hoặc giữ event theo quy tắc.
8. Dependency timeout sau khi có thể đã xử lý side effect: trạng thái chuyển sang Unknown/Pending và được reconciliation.
9. Compensation thất bại: Saga giữ trạng thái cần can thiệp và cảnh báo owner.
10. Hai request đồng thời cập nhật cùng aggregate: constraint hoặc concurrency control bảo vệ invariant.
11. Reconciliation chạy lặp: không tạo hoàn tiền, cập nhật hoặc thông báo trùng.
12. Backup/restore hoặc replay event: dữ liệu và deduplication state vẫn nhất quán theo thiết kế.

Nên kiểm thử cả lỗi process, network partition, timeout, broker redelivery và database failover trong môi trường phù hợp. Test phải có dữ liệu và điều kiện đủ để kiểm tra trạng thái cuối cùng, không chỉ kiểm tra HTTP status.

## 18. Observability cho transaction và consistency

Người vận hành cần biết quy trình đang ở bước nào, transaction nào thất bại và dữ liệu nào đang chờ đối chiếu.

Các chỉ số hữu ích:

- Transaction commit/rollback rate và latency.
- Deadlock, lock wait và serialization failure count.
- Số request retry và idempotency duplicate hit.
- Số outbox event pending, tuổi event lâu nhất và publish failure.
- Consumer lag, redelivery, dead-letter count và inbox duplicate count.
- Số Saga đang ở từng trạng thái và tuổi của trạng thái trung gian.
- Số compensation thành công/thất bại.
- Số giao dịch Unknown/PendingConfirmation.
- Reconciliation backlog, số case tự động xử lý và số case cần review.
- Độ trễ từ commit nguồn tới read model hoặc downstream.

Log và trace nên có correlation ID, business ID, transaction ID, event ID, Saga ID và version khi phù hợp. Không ghi dữ liệu thanh toán, token hoặc thông tin cá nhân không cần thiết. Các ID cần đủ để đối chiếu giữa dịch vụ nhưng không được dùng thay cho quyền kiểm soát truy cập.

Dashboard cần phân biệt lỗi mới với backlog tồn đọng. Một tỷ lệ lỗi thấp vẫn có thể che giấu hàng nghìn giao dịch Pending đã quá thời hạn. Cần theo dõi cả số lượng và tuổi của trạng thái trung gian.

## 19. Runbook cho giao dịch dở dang

Runbook cần hướng dẫn người trực xác định trạng thái thật trước khi thao tác sửa chữa.

Một runbook cơ bản nên gồm:

- Cách tra cứu theo business ID, transaction ID, idempotency key hoặc event ID.
- Nguồn dữ liệu có thẩm quyền cho từng loại trạng thái.
- Cách phân biệt chưa xử lý, đang xử lý, đã commit, đã gửi ra ngoài và chưa rõ kết quả.
- Dashboard và truy vấn kiểm tra outbox, inbox, Saga, queue và provider.
- Điều kiện retry an toàn và điều kiện không được retry.
- Cách chạy reconciliation hoặc compensation đã được phê duyệt.
- Tiêu chí chuyển case sang manual review.
- Cách xác nhận invariant sau khi xử lý.
- Cách ghi audit trail và thông báo cho Support Contact hoặc Business Owner.

Không hướng dẫn người trực sửa trực tiếp nhiều bảng để “làm cho trạng thái xanh” nếu không có quy trình được kiểm soát. Thao tác sửa dữ liệu phải có owner, lý do, bản ghi trước/sau, phê duyệt và cách xác minh.

## 20. Đưa transaction boundary vào Operational Readiness Review

ORR cần xác nhận các thao tác quan trọng có ranh giới giao dịch rõ, các lỗi giữa chừng không làm vi phạm invariant và trạng thái không chắc chắn có thể được xử lý.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Invariants | Điều kiện dữ liệu nào phải luôn đúng? | Business rule, database constraint và test |
| Transaction boundary | Các thay đổi cục bộ nào commit cùng nhau? | Transaction design, code path và integration test |
| Isolation/concurrency | Request đồng thời có gây lost update hoặc vi phạm invariant không? | Isolation setting, locking/version strategy và concurrency test |
| Partial failure | Điều gì xảy ra ở từng điểm trước/sau commit? | Failure matrix, fault injection result |
| Idempotency | Retry có tạo tác dụng phụ trùng không? | Idempotency key design, unique constraint và duplicate test |
| Messaging | Outbox/inbox, ack và redelivery được xử lý ra sao? | Schema, publisher/consumer logic và replay test |
| Distributed workflow | Saga có state, timeout và compensation không? | State machine, Saga record và compensation test |
| Consistency | Read model và downstream trễ bao lâu, người dùng thấy gì? | Freshness SLI, projection lag và UX behavior |
| Reconciliation | Trạng thái Unknown/Pending được đối chiếu thế nào? | Job schedule, runbook, audit record và test |
| Operations | Ai xử lý giao dịch dở dang và có công cụ gì? | On-call owner, dashboard, alert và runbook |

Trước buổi review, Technical Owner nên chuẩn bị sơ đồ luồng dữ liệu, invariant, transaction boundary, failure matrix và kết quả kiểm thử partial failure. Với quy trình tài chính hoặc thao tác có side effect bên ngoài, cần có bằng chứng idempotency, tra cứu trạng thái và reconciliation.

Nếu một trạng thái trung gian chưa có timeout hoặc không có owner xử lý, ORR cần ghi thành rủi ro với hạn khắc phục. Không nên kết luận sẵn sàng chỉ vì luồng happy path đã chạy thành công.

## 21. Những lỗi thường gặp

- **Gộp mọi thao tác vào một transaction dài:** giữ lock trong khi chờ mạng và làm tăng contention.
- **Cho rằng rollback database hoàn tác được API bên ngoài:** side effect ở hệ thống khác cần idempotency hoặc compensation.
- **Coi timeout là thất bại chắc chắn:** thao tác có thể đã commit hoặc provider đã xử lý.
- **Retry không có idempotency:** tạo đơn, trừ tiền hoặc phát message trùng.
- **Publish event sau commit mà không có outbox:** tiến trình dừng giữa hai thao tác làm mất sự kiện.
- **Ack message trước khi commit dữ liệu:** consumer có thể mất message khi xử lý chưa hoàn tất.
- **Cho rằng exactly-once delivery giải quyết toàn bộ side effect:** semantics của broker không tự bảo vệ database và provider bên ngoài.
- **Không kiểm soát ordering:** event đến trễ có thể ghi đè trạng thái mới.
- **Không có trạng thái trung gian:** hệ thống không phân biệt đang xử lý với thất bại hoặc chưa rõ kết quả.
- **Compensation được xem như rollback tuyệt đối:** hành động bên ngoài có thể không thể đảo ngược.
- **Không có reconciliation:** các giao dịch Pending hoặc Unknown tồn tại vô thời hạn.
- **Runbook sửa dữ liệu thủ công thiếu audit:** khó giải thích và khôi phục khi thao tác sửa sai.

## 22. Checklist trước khi đưa dịch vụ vào production

1. Đã xác định invariant nghiệp vụ và constraint bảo vệ dữ liệu.
2. Transaction boundary rõ ràng, đủ ngắn và không giữ lock trong lúc chờ dependency không cần thiết.
3. Isolation level và concurrency control phù hợp với thao tác cạnh tranh.
4. Có failure matrix cho các điểm trước commit, trong commit và sau commit.
5. Timeout được xử lý như trạng thái chưa chắc chắn khi không thể biết kết quả.
6. Request có side effect hỗ trợ idempotency hoặc cơ chế tra cứu kết quả.
7. Message publisher dùng outbox hoặc cơ chế bảo đảm không mất sự kiện sau commit.
8. Consumer xử lý message trùng bằng inbox/deduplication và chỉ ack sau commit.
9. Ordering, version và sự kiện đến trễ có quy tắc rõ.
10. Quy trình phân tán có state machine, timeout, retry và compensation.
11. Reconciliation xử lý được trạng thái Pending/Unknown và có manual review khi cần.
12. Đã kiểm thử deadlock, concurrency, timeout, redelivery, partial failure và compensation failure.
13. Dashboard theo dõi transaction, outbox, consumer lag, Saga và reconciliation backlog.
14. Runbook có cách tra cứu, retry an toàn, đối chiếu và xác minh invariant.
15. Owner và tuyến escalation cho giao dịch dở dang đã được xác nhận trong service profile.

Ranh giới giao dịch rõ ràng giúp hệ thống biết phần dữ liệu nào phải thay đổi cùng nhau. Idempotency, outbox/inbox, state machine, Saga và reconciliation xử lý những khoảng trống phát sinh khi quy trình đi qua nhiều hệ thống. Khi các hành vi này được kiểm thử và có người chịu trách nhiệm, dịch vụ có thể phục hồi sau lỗi giữa chừng mà vẫn bảo vệ tính đúng đắn của dữ liệu và kết quả nghiệp vụ.
