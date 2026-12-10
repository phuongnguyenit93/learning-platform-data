# Xác minh quá tải không biến thành sai dữ liệu âm thầm

## Mục tiêu

Khi hệ thống quá tải, request có thể timeout, worker có thể bị dừng giữa giao dịch, queue có thể redeliver message và dependency có thể trả kết quả chậm hoặc không rõ. Một hệ thống có thể tiếp tục trả HTTP 200 cho một phần request nhưng vẫn ghi thiếu bản ghi, tạo tác dụng phụ trùng, ghi đè cập nhật mới bằng dữ liệu cũ hoặc đánh dấu công việc hoàn tất trước khi dữ liệu được lưu bền vững. Những lỗi này nguy hiểm vì dashboard throughput có thể vẫn trông bình thường trong khi dữ liệu đã sai.

Kiểm thử độ tin cậy cần xác minh rằng quá tải được xử lý có kiểm soát và không làm mất tính đúng đắn của dữ liệu. Điều đó bao gồm việc đo lượng công việc hoàn tất có ích (goodput), theo dõi backlog và thời gian xả backlog sau khi tải giảm, đồng thời đối soát các giao dịch đã nhận, đã commit, đang chờ, bị retry hoặc có kết quả chưa rõ. Goodput chỉ có ý nghĩa khi công việc được hoàn tất đúng và bền vững; số request được nhận hoặc số message được ACK không tự chứng minh dữ liệu đúng.

Bài học này thuộc chương **Tài nguyên và quá tải** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách nhận diện sai dữ liệu do overload, thiết kế invariant và reconciliation, phân biệt throughput với goodput, ước lượng thời gian drain backlog, kiểm thử retry/idempotency/transaction, và xác minh bằng chứng trước, trong và sau giai đoạn quá tải. Mục tiêu là chứng minh hệ thống có thể bảo vệ tính toàn vẹn dữ liệu ngay cả khi phải từ chối, trì hoãn hoặc xử lý lại công việc.

## 1. Quá tải có thể gây sai dữ liệu như thế nào?

Quá tải xảy ra khi tốc độ công việc đến, chi phí xử lý hoặc thời gian giữ tài nguyên vượt khả năng phục vụ trong một khoảng thời gian. Hệ thống thường phản ứng bằng queueing, timeout, retry, shedding hoặc scale-out. Nếu các cơ chế này không phối hợp đúng, một thao tác nghiệp vụ có thể đi qua nhiều trạng thái không nhất quán.

Các tình huống thường gặp:

- Request đã được ghi vào database nhưng response timeout; caller retry và tạo bản ghi hoặc thanh toán lần thứ hai.
- Worker thực hiện side effect nhưng chết trước khi ACK message; broker redeliver và side effect bị lặp.
- Worker ACK message trước khi transaction commit; process chết và công việc biến mất khỏi queue dù dữ liệu chưa được lưu.
- Một transaction cập nhật nhiều bảng nhưng chỉ một phần được ghi do thiếu transaction boundary.
- Retry của request cũ ghi đè dữ liệu mới hơn vì không kiểm tra version hoặc thứ tự.
- Queue đầy khiến hệ thống loại bỏ message mà không ghi nhận trạng thái từ chối rõ ràng.
- Consumer quá tải xử lý message ngoài thứ tự, làm trạng thái cuối lùi về một version cũ.
- Timeout ở tầng gateway bị hiểu nhầm là operation thất bại, trong khi dependency vẫn tiếp tục commit.
- Autoscaler hoặc worker shutdown làm task bị xử lý đồng thời ở hai worker.
- Cache hoặc read replica trả dữ liệu cũ, khiến caller đưa ra quyết định ghi dựa trên trạng thái stale.

### Vì sao lỗi có thể âm thầm?

Lỗi âm thầm xuất hiện khi hệ thống báo thành công hoặc tiếp tục hoạt động nhưng kết quả nghiệp vụ sai. Một số ví dụ:
- Số message trong queue giảm nhưng số giao dịch hoàn tất hợp lệ không tăng tương ứng.
- API trả success nhưng bản ghi không tồn tại khi đọc từ nguồn có thẩm quyền.
- Một đơn hàng được tạo hai lần nhưng cả hai request đều trả 200.
- Tổng số dư lệch khỏi tổng các ledger entry mà không có exception.
- Một event đã ACK nhưng không có tác dụng nghiệp vụ tương ứng.
- Một retry ghi đè trạng thái mới hơn mà không tạo lỗi kỹ thuật.

Do đó, kiểm thử phải đối chiếu kết quả ở cấp nghiệp vụ và dữ liệu bền vững, không chỉ theo dõi HTTP status, throughput hoặc queue depth.

## 2. Định nghĩa goodput và phân biệt với throughput

Throughput đo lượng công việc được xử lý hoặc hoàn tất trong một đơn vị thời gian. Goodput đo lượng công việc hữu ích được hoàn tất đúng theo tiêu chí nghiệp vụ và có thể được xác nhận.

Ví dụ, một service nhận 1.000 request/giây nhưng:
- 100 request bị từ chối.
- 200 request timeout.
- 50 giao dịch bị ghi trùng.
- 30 giao dịch được báo thành công nhưng không có bản ghi bền vững.

Nếu chỉ nhìn số request được xử lý hoặc số response, hệ thống có thể trông nhanh. Goodput phải đếm các logical operation hợp lệ, đã commit và không bị trùng hoặc sai invariant.

### Công thức khái niệm

\[
\text{Goodput} =
\frac{\text{Số logical operation hoàn tất hợp lệ}}
{\text{Thời gian đo}}
\]

Một logical operation có thể tạo nhiều network attempt hoặc worker attempt. Chỉ tính một lần khi kết quả cuối cùng được xác minh theo định nghĩa nghiệp vụ.

Có thể báo song song:
- Offered load: tốc độ công việc được tạo ra.
- Admitted rate: tốc độ công việc được hệ thống chấp nhận.
- Attempt throughput: số lần thử xử lý mỗi giây.
- Completion throughput: số lần xử lý được đánh dấu hoàn tất mỗi giây.
- Goodput: số logical operation hoàn tất đúng và bền vững mỗi giây.

Không gộp các đại lượng này thành một con số. Khi retry tăng, attempt throughput có thể tăng trong khi goodput giảm.

### Goodput có điều kiện

Định nghĩa “hoàn tất hợp lệ” phải rõ. Tùy nghiệp vụ, một operation chỉ được tính vào goodput khi:
- Có kết quả commit từ nguồn dữ liệu có thẩm quyền.
- Mọi invariant bắt buộc vẫn đúng.
- Không có tác dụng phụ trùng ngoài chính sách.
- Trạng thái cuối được xác định, không còn unresolved.
- Nếu operation bất đồng bộ, task đã đạt trạng thái hoàn tất theo hợp đồng.

Nếu operation bị từ chối trước khi được nhận, nó không thuộc goodput. Nếu được nhận nhưng còn trong queue, nó chưa phải goodput. Nếu response timeout nhưng database đã commit, nó có thể là một operation đã hoàn tất; cần reconciliation để xác định và tránh retry tạo tác dụng phụ lần nữa.

## 3. Xác định invariant dữ liệu trước khi thử

Invariant là điều kiện phải luôn đúng đối với dữ liệu hoặc trạng thái nghiệp vụ. Đây là nền tảng để phát hiện lỗi âm thầm mà metric hạ tầng không thể nhìn thấy.

Ví dụ invariant:
- Một idempotency key chỉ tạo tối đa một tác dụng nghiệp vụ.
- Tổng debit và credit của một ledger transaction phải cân bằng.
- Một đơn hàng đã xác nhận phải tham chiếu tới trạng thái thanh toán hợp lệ.
- Số lượng tồn kho không được âm nếu nghiệp vụ cấm tồn kho âm.
- Version của đối tượng không được giảm.
- Một event được đánh dấu processed phải có kết quả xử lý tương ứng.
- Mỗi message được ACK phải có trạng thái hoàn tất hoặc trạng thái xử lý lỗi được lưu bền vững.
- Tổng số bản ghi theo partition phải khớp với manifest hoặc nguồn đếm độc lập.
- Quan hệ parent-child phải thỏa điều kiện tham chiếu.
- Một trạng thái terminal không được tự quay về trạng thái cũ nếu không có workflow bù trừ hợp lệ.

### Invariant cần kiểm tra ở đâu?

| Lớp | Ví dụ kiểm tra |
|---|---|
| Request/API | Response và operation ID nhất quán |
| Application | State transition hợp lệ, idempotency |
| Database | Constraint, transaction atomicity, version |
| Message broker | ACK, offset, redelivery và dead-letter |
| Workflow | Bước hoàn tất, compensation và trạng thái cuối |
| Báo cáo/analytics | Tổng hợp khớp nguồn dữ liệu có thẩm quyền |

Một invariant nên có:
- Phạm vi đối tượng và thời điểm kiểm tra.
- Công thức hoặc truy vấn xác minh.
- Nguồn dữ liệu có thẩm quyền.
- Mức sai lệch được phép nếu có.
- Cách xử lý khi vi phạm.
- Evidence ID để truy nguyên.

Không tạo invariant chỉ dựa trên một metric tổng hợp. Ví dụ queue depth bằng zero không chứng minh mọi message đã tạo đúng kết quả nghiệp vụ.

## 4. Phân loại trạng thái của một logical operation

Để đối soát, cần phân biệt các trạng thái. Một request có thể đã được nhận nhưng chưa hoàn tất; một response có thể timeout trong khi transaction đã commit.

Một state model tham khảo:

~~~text
CREATED
   |
   v
RECEIVED
   |
   v
ACCEPTED
   |
   v
PROCESSING
   |
   +------> REJECTED
   |
   +------> RETRY_PENDING
   |
   +------> COMMITTING
                 |
          +------+------+
          |             |
          v             v
      COMMITTED      FAILED
          |
          v
       VERIFIED
~~~

Các trạng thái ACCEPTED, COMMITTED và VERIFIED mang ý nghĩa khác nhau:
- Accepted: hệ thống nhận trách nhiệm xử lý công việc.
- Committed: thay đổi đã được lưu theo semantics transaction.
- Verified: kết quả được đối chiếu với invariant hoặc nguồn dữ liệu có thẩm quyền.

Nếu hệ thống chỉ có một trạng thái “success”, cần làm rõ nó tương ứng với bước nào. Một ACK ở message broker có thể chỉ xác nhận message đã được nhận, không nhất thiết xác nhận nghiệp vụ đã commit.

### Trạng thái unresolved

Một operation là unresolved khi không thể xác định chắc chắn kết quả cuối cùng, ví dụ caller timeout sau khi gửi request và không nhận response. Không tự coi unresolved là failed rồi gửi lại thao tác có side effect. Trước tiên cần tra cứu bằng idempotency key hoặc transaction ID.

## 5. Idempotency và xử lý retry an toàn

Retry là phản ứng phổ biến khi overload gây timeout hoặc mất kết nối. Nhưng retry chỉ an toàn nếu hệ thống có cách tránh thực hiện tác dụng phụ nhiều lần.

### Idempotency key

Caller gửi một key duy nhất đại diện cho logical operation. Server lưu key cùng trạng thái và kết quả:
- Nếu key mới, xử lý operation.
- Nếu key đã có kết quả cuối, trả lại kết quả đã lưu.
- Nếu key đang xử lý, trả trạng thái đang xử lý hoặc cho caller tra cứu.
- Nếu key được dùng lại với payload khác, từ chối theo contract.

Key cần có scope rõ, thời hạn lưu đủ dài so với retry horizon và được ghi bền vững. Nếu key chỉ được lưu trong cache ngắn hạn, retry sau khi cache hết hạn có thể tạo duplicate.

### Những điểm cần kiểm tra

- Cùng một key gửi đồng thời từ nhiều request.
- Retry sau timeout nhưng transaction ban đầu đã commit.
- Retry sau process restart.
- Retry qua nhiều instance.
- Key được dùng lại với payload khác.
- Key hết hạn trong khi caller vẫn retry.
- Một operation tạo nhiều side effect ở hệ thống ngoài.
- Kết quả idempotency được lưu atomically với transaction nghiệp vụ.

Idempotency ở API không tự bảo đảm downstream side effect cũng idempotent. Nếu service ghi database rồi gọi payment provider, cần có cơ chế phối hợp như outbox, idempotency key downstream hoặc reconciliation để xử lý crash giữa hai bước.

## 6. Transaction boundary và tính nguyên tử

Một operation có thể cập nhật nhiều bản ghi. Nếu quá tải hoặc timeout xảy ra giữa các bước, hệ thống cần bảo đảm transaction atomicity hoặc có workflow bù trừ rõ ràng.

### Transaction nguyên tử

Nếu các thay đổi thuộc cùng một database transaction:
- Tất cả thay đổi commit cùng nhau.
- Hoặc tất cả rollback.
- Không để một phần trạng thái được công bố như hoàn tất.

Kiểm thử cần tạo lỗi ở các điểm:
- Trước khi bắt đầu transaction.
- Sau khi ghi một phần nhưng trước commit.
- Trong lúc commit hoặc khi mất kết nối.
- Sau commit nhưng trước khi gửi response.
- Sau commit nhưng trước khi ACK message.

Trường hợp “commit thành công nhưng response mất” đặc biệt quan trọng: caller không biết kết quả, nhưng retry phải trả lại kết quả cũ thay vì tạo operation mới.

### Workflow nhiều dependency

Khi không thể dùng một transaction xuyên nhiều hệ thống, có thể dùng saga hoặc workflow với bước bù trừ. Cần ghi rõ:
- Mỗi bước đã commit ở đâu.
- Bước nào có thể retry.
- Bước nào cần compensation.
- Trạng thái workflow được lưu bền vững ra sao.
- Làm thế nào phát hiện workflow bị kẹt.
- Reconciliation xử lý trường hợp kết quả không rõ thế nào.

Không gọi một workflow là atomic nếu nó thực hiện nhiều side effect độc lập mà không có transaction hoặc cơ chế bù trừ.

## 7. Message queue, ACK và redelivery

Queue thường giúp hấp thụ burst, nhưng semantics ACK và redelivery có thể tạo lỗi dữ liệu khi consumer quá tải hoặc bị dừng.

### ACK trước hay sau commit?

Với consumer xử lý message tạo side effect, quy tắc phổ biến là chỉ ACK sau khi kết quả nghiệp vụ đã được lưu bền vững. Nếu ACK trước commit, worker crash có thể làm message biến mất trong khi tác dụng nghiệp vụ chưa được ghi.

Nếu commit thành công nhưng ACK thất bại, broker có thể redeliver. Khi đó consumer phải idempotent để xử lý lặp mà không tạo duplicate.

### Các tình huống cần kiểm thử

- Worker chết trước khi bắt đầu xử lý.
- Worker chết sau side effect nhưng trước ACK.
- ACK thành công nhưng response xác nhận bị mất.
- Visibility timeout hết trong khi worker vẫn xử lý.
- Hai worker cùng nhận một message do lease hoặc partition rebalance.
- Message hết hạn hoặc chuyển sang dead-letter.
- Retry vượt số lần cho phép.
- Consumer restart trong lúc backlog lớn.

### Queue depth không đủ để đánh giá

Queue depth có thể giảm vì:
- Message được xử lý đúng.
- Message bị drop.
- Message bị chuyển dead-letter.
- Message bị ACK quá sớm.
- Retention hoặc TTL xóa message.
- Consumer đọc message nhưng không hoàn tất side effect.

Vì vậy cần đối chiếu queue metrics với số logical operation đã commit, số message dead-letter, số task unresolved và invariant dữ liệu.

## 8. Đo backlog và thời gian xả backlog sau quá tải

Backlog là công việc đã được nhận nhưng chưa hoàn tất. Sau khi tải giảm, hệ thống cần xử lý backlog trong khi vẫn tiếp nhận traffic mới.

### Định nghĩa các đại lượng

- \(Q_0\): backlog tại thời điểm bắt đầu giai đoạn drain.
- \(\lambda\): tốc độ công việc mới đến trong giai đoạn drain.
- \(\mu\): tốc độ hoàn tất công việc hợp lệ trong cùng giai đoạn.
- \(Q(t)\): backlog còn lại theo thời gian.

Trong điều kiện trung bình ổn định, nếu \(\mu>\lambda\), thời gian drain xấp xỉ:

\[
T_{\mathrm{drain}} \approx \frac{Q_0}{\mu-\lambda}
\]

Nếu không có traffic mới, \(\lambda=0\), nên \(T_{\mathrm{drain}}\approx Q_0/\mu\).

Nếu \(\mu\leq\lambda\), backlog không giảm bền vững; hệ thống không thể xả hết queue trong điều kiện đó. Công thức là ước lượng gần đúng, giả định tốc độ đến và hoàn tất tương đối ổn định, không tính đầy đủ partition skew, retry, task priority và thời gian xử lý khác nhau.

### Ví dụ

Tại thời điểm giảm tải, queue còn 120.000 task. Trong giai đoạn drain:
- Công việc mới đến trung bình 200 task/giây.
- Good completion rate là 500 task/giây.

Tốc độ giảm backlog ròng là:

\[
500-200=300\ \text{task/giây}
\]

Thời gian drain xấp xỉ:

\[
T_{\mathrm{drain}}=\frac{120000}{300}=400\ \text{giây}
\]

Nếu completion throughput là 500 task/giây nhưng chỉ 420 task/giây là operation hợp lệ đã commit, dùng 420 cho ước lượng goodput-based drain:

\[
T_{\mathrm{drain}} \approx \frac{120000}{420-200}
\approx 545{,}5\ \text{giây}
\]

Phần chênh lệch cho thấy đếm attempt hoặc ACK như completion có thể đánh giá quá lạc quan thời gian phục hồi.

### Đo oldest age cùng queue depth

Queue depth giảm nhưng oldest message age vẫn cao có thể cho thấy:
- Một partition bị kẹt.
- Một nhóm task có priority thấp bị starvation.
- Message poison được retry liên tục.
- Consumer xử lý task mới trước task cũ.
- Một task đang in-flight quá lâu.

Cần đo cả depth, oldest age, enqueue/completion rate, in-flight, retry và dead-letter. Nếu queue có partition, xem từng partition và key distribution.

## 9. Định nghĩa goodput trong giai đoạn drain

Trong giai đoạn drain, throughput có thể gồm nhiều attempt lặp lại. Goodput nên đếm logical task hoàn tất hợp lệ trong khoảng thời gian, theo trạng thái cuối.

Một công thức thực hành:

\[
G = \frac{N_{\mathrm{unique,\ verified\ completions}}}{\Delta t}
\]

Trong đó:
- \(N_{\mathrm{unique,\ verified\ completions}}\) là số logical operation duy nhất được xác minh hoàn tất trong cửa sổ.
- \(\Delta t\) là thời lượng cửa sổ.

Để tính goodput chính xác:
1. Chọn logical operation ID hoặc transaction ID.
2. Đếm mỗi operation tối đa một lần.
3. Xác nhận trạng thái commit hoặc kết quả cuối.
4. Loại retry attempt và duplicate khỏi numerator.
5. Xử lý các operation unresolved riêng.
6. Ghi rõ operation bị từ chối có thuộc mẫu số hay không.

### Các tỷ lệ bổ sung

Có thể báo cáo:
- Acceptance ratio = accepted / offered.
- Completion ratio = verified completed / accepted.
- Duplicate ratio = duplicate side effects / logical operations.
- Data error ratio = operations vi phạm invariant / operations được kiểm tra.
- Retry amplification = total attempts / logical operations.
- Dead-letter ratio = dead-lettered / accepted.
- Unresolved ratio = unresolved / accepted.

Các tỷ lệ cần có định nghĩa và cùng cửa sổ đo. Không cộng các nhóm chồng lấn nếu chúng không loại trừ nhau.

## 10. Kiểm tra thứ tự, version và lost update

Khi nhiều worker xử lý đồng thời, dữ liệu có thể được ghi theo thứ tự khác với thứ tự nghiệp vụ.

Ví dụ:
1. Event version 10 được xử lý chậm.
2. Event version 11 được xử lý nhanh và commit trước.
3. Event version 10 hoàn tất sau và ghi đè trạng thái version 11.

Kết quả cuối lùi về trạng thái cũ dù mọi message đều được ACK.

### Cơ chế bảo vệ

- Version number hoặc sequence number.
- Optimistic concurrency control.
- Conditional update chỉ khi version hiện tại khớp.
- Partitioning theo aggregate key để giữ thứ tự cần thiết.
- Compare-and-swap.
- Deduplication theo event ID.
- Transactional outbox/inbox.
- State machine từ chối chuyển trạng thái không hợp lệ.

### Kịch bản kiểm thử

- Gửi hai update cùng key với thời gian xử lý khác nhau.
- Tạo delay cho update cũ.
- Làm worker restart giữa hai update.
- Redeliver event cũ sau khi event mới đã commit.
- Xác minh version cuối không giảm và invariant vẫn đúng.

Không yêu cầu mọi message trong toàn hệ thống phải xử lý theo thứ tự toàn cục nếu nghiệp vụ chỉ yêu cầu thứ tự theo key. Xác định phạm vi ordering cần thiết để không làm giảm throughput không cần thiết.

## 11. Đối soát dữ liệu sau overload

Reconciliation so sánh những gì hệ thống đã nhận, đã xử lý và đã lưu với nguồn có thẩm quyền hoặc manifest độc lập. Đây là cách phát hiện mất, trùng hoặc sai dữ liệu sau khi hệ thống đã trở lại trạng thái bình thường.

### Đối soát theo ID

Với mỗi logical operation:
- Có record accepted không?
- Có transaction hoặc side effect tương ứng không?
- Trạng thái cuối là committed, rejected, compensated hay unresolved?
- Có duplicate không?
- Có version mới hơn bị ghi đè không?
- Có message trong dead-letter cần xử lý không?

### Đối soát theo số lượng và tổng kiểm

Một số kiểm tra tổng hợp:
- Số operation được tạo = số operation ở các trạng thái cuối + số unresolved.
- Tổng số transaction theo nguồn và đích khớp nhau.
- Tổng debit/credit cân bằng.
- Checksum hoặc hash theo partition khớp với manifest.
- Số lượng event đã publish khớp số event được tiêu thụ hoặc còn tồn.
- Tổng inventory trước/sau khớp với movement đã ghi.

Aggregate count có thể bỏ sót một bản ghi mất và một bản ghi trùng bù nhau. Vì vậy nên kết hợp count với ID-level reconciliation, checksum hoặc invariant nghiệp vụ.

### Nguồn dữ liệu có thẩm quyền

Xác định rõ nguồn nào được coi là truth:
- Database primary hoặc ledger.
- Event store có sequence bền vững.
- Transaction journal.
- Audit log.
- Manifest do workload generator tạo.

Không đối chiếu hai bản sao cùng chịu một lỗi ghi giống nhau rồi kết luận dữ liệu đúng. Khi có thể, dùng nguồn độc lập hoặc kiểm tra nhiều lớp.

## 12. Thiết kế fault injection để làm lộ sai dữ liệu

Các fault nên được đặt tại những ranh giới có thể làm kết quả không rõ hoặc làm gián đoạn thứ tự xử lý.

| Fault | Điểm tạo lỗi | Rủi ro cần xác minh |
|---|---|---|
| Process kill | Sau commit, trước response | Retry tạo duplicate |
| Worker kill | Sau side effect, trước ACK | Redelivery và idempotency |
| Network timeout | Trong lúc commit | Caller không biết transaction đã commit chưa |
| Database latency | Trong peak load | Timeout, retry amplification và partial workflow |
| Connection reset | Khi đang gửi/nhận kết quả | Transaction outcome unknown |
| Queue rebalance | Trong lúc consumer xử lý | Message được giao lại đồng thời |
| Disk pressure | Khi ghi log/journal hoặc dữ liệu | Commit/flush failure và durability |
| Limiter/queue full | Khi nhận công việc | Drop hoặc accept không rõ trạng thái |
| Clock skew | Giữa producer và consumer | Ordering và expiry sai |
| Replica lag | Khi đọc sau ghi | Read-after-write trả dữ liệu cũ |

Fault injection cần có phạm vi, thời lượng, stop condition và cleanup. Dùng dataset thử có định danh; không tạo side effect ngoài môi trường được phép.

### Điểm fault quanh transaction

Đặc biệt kiểm tra:
- Trước transaction.
- Sau một phần write.
- Ngay trước commit.
- Ngay sau commit.
- Trước response.
- Trước ACK.
- Sau ACK.
- Trong lúc retry.

Mỗi điểm kiểm tra cần có expected outcome rõ ràng. Nếu outcome không thể xác định từ caller, reconciliation phải có thể tìm ra kết quả mà không tạo side effect trùng.

## 13. Thiết kế workload và phép thử overload

Một bài thử tốt kết hợp steady load, burst, peak và recovery. Chỉ phát một đợt burst ngắn có thể không đủ để tạo backlog hoặc kích hoạt các nhánh lỗi.

### Workload profile

Ghi:
- Offered request/task rate.
- Concurrency và payload size.
- Tỷ lệ operation đọc/ghi.
- Số key và phân bố key.
- Tenant mix và mức skew.
- Tỷ lệ timeout/retry/cancellation.
- Tốc độ producer và consumer.
- Thời lượng peak.
- Mức tải sau reduction.
- Dataset size và số logical operation.

Nên có cả workload đều và burst để phân biệt giới hạn throughput với khả năng hấp thụ đột biến.

### Các giai đoạn

1. Baseline: đo goodput và invariant khi tải bình thường.
2. Ramp-up: tăng tải theo bước.
3. Overload: vượt capacity đã xác định trong phạm vi an toàn.
4. Hold: duy trì đủ lâu để tạo backlog và kích hoạt retry/timeout.
5. Reduction: giảm offered load về mức mục tiêu.
6. Drain: quan sát backlog và goodput hợp lệ.
7. Reconciliation: đối chiếu mọi logical operation.
8. Cleanup: xử lý task thử và khôi phục môi trường.

Không dùng tải cao hơn mức an toàn chỉ để tạo lỗi dữ liệu. Đặt stop condition cho memory, disk, error ratio, queue age và tác động lên dependency.

## 14. Chỉ số cần theo dõi

### Load và throughput

- Offered rate.
- Admitted rate.
- Attempt throughput.
- Completion throughput.
- Verified goodput.
- Rejection và shedding rate.
- Retry amplification.

### Backlog và xử lý nền

- Queue depth theo queue/partition.
- Oldest message age.
- Enqueue/dequeue/completion rate.
- In-flight message và task.
- Consumer lag.
- Retry count và dead-letter count.
- Estimated và observed drain time.

### Data correctness

- Unique logical operation count.
- Duplicate side effect count.
- Missing operation count.
- Unresolved transaction count.
- Invariant violation count.
- Version regression/lost update count.
- Reconciliation mismatch.
- Commit/ACK ordering violations.

### Resource và dependency

- CPU, memory, GC pause.
- Active/idle/pending connection.
- Thread/worker count.
- Database lock wait và transaction latency.
- Disk I/O, fsync/commit latency.
- Circuit breaker state.
- Replica lag và storage health.

### Metric cần liên kết

Mọi số đo nên được gắn với Experiment ID, Run ID, workload profile, build/config version và fault timeline. Dùng logical operation ID trong log/trace hoặc reconciliation dataset; tránh đưa ID duy nhất vào label metric có cardinality cao.

## 15. Tiêu chí đạt/rớt

Tiêu chí phải được định nghĩa trước khi chạy và dựa trên contract dữ liệu, SLO cùng giới hạn tài nguyên.

| Nhóm | Điều kiện đạt | Điều kiện không đạt |
|---|---|---|
| Data integrity | Mọi invariant bắt buộc đúng | Có missing, duplicate hoặc sai trạng thái không được phép |
| Goodput | Verified goodput đạt mục tiêu khi tải nằm trong vùng cam kết | Attempt throughput cao nhưng goodput thấp |
| Backlog | Drain time và oldest age trong deadline | Backlog không giảm hoặc task quá hạn |
| Idempotency | Retry không tạo side effect trùng | Duplicate transaction hoặc duplicate write |
| Durability | Commit được xác nhận vẫn tồn tại sau restart/failover | Dữ liệu đã ACK/commit bị mất ngoài RPO |
| Ordering | Version/state transition tuân thủ contract | Update cũ ghi đè trạng thái mới |
| Error handling | Rejected/unresolved được ghi nhận rõ | Drop hoặc success giả không truy nguyên được |
| Recovery | SLI và queue trở lại ngưỡng sau reduction | Resource/queue còn suy giảm kéo dài |
| Observability | Có thể đối soát mọi logical operation | Thiếu ID hoặc telemetry khiến kết quả không rõ |

### Phân biệt lỗi dữ liệu và lỗi dịch vụ

Một request bị từ chối rõ ràng trước khi được nhận có thể là hành vi overload đúng. Một request được chấp nhận rồi bị mất không có trạng thái cuối là lỗi độ tin cậy. Một operation timeout nhưng sau đó được reconciliation xác nhận đã commit có thể là kết quả chưa rõ với caller, nhưng không phải data loss; hệ thống vẫn cần cơ chế tra cứu và idempotent retry.

Báo cáo cần phân loại:
- Rejected before acceptance.
- Accepted and pending.
- Committed and verified.
- Failed and compensated.
- Dead-lettered with owner/action.
- Unresolved.
- Data integrity violation.

Không gộp tất cả vào một error rate duy nhất.

## 16. Ví dụ thực hành: backlog giảm nhưng dữ liệu bị ghi trùng

Một hệ thống xử lý đơn hàng nhận 500 message/giây trong peak phase. Database chậm khiến worker timeout. Broker redeliver message sau visibility timeout.

### Dấu hiệu ban đầu

- Queue depth bắt đầu giảm sau khi tải producer giảm.
- Completion counter tăng nhanh.
- HTTP/API success ratio có vẻ bình thường.
- Nhưng số payment transaction trong ledger cao hơn số logical order duy nhất.
- Một số message ID xuất hiện trong log của hai worker.
- Retry count tăng mạnh trong cùng cửa sổ.

### Điều tra

1. Nhóm nối message ID với order ID và transaction ID.
2. Trace cho thấy worker A đã gọi payment provider nhưng không nhận response trước timeout.
3. Worker A không ghi kết quả cuối vào inbox/idempotency store.
4. Broker redeliver message cho worker B.
5. Worker B gọi payment provider lần nữa.
6. Cả hai side effect đều được ghi nhận.
7. Queue depth giảm nhưng goodput hợp lệ thấp hơn completion counter vì có duplicate.

### Cách xác minh bản sửa

- Lưu idempotency key bền vững theo logical order.
- Đảm bảo key và kết quả được ghi atomically với trạng thái nghiệp vụ khi có thể.
- Nếu downstream có API idempotency, truyền cùng key.
- Nếu không thể bảo đảm transaction xuyên hệ thống, dùng outbox/inbox và reconciliation.
- Lặp lại fault tại điểm sau side effect nhưng trước ACK.
- Xác minh một logical order chỉ tạo một payment effect.
- Đối chiếu ledger với order ID và manifest.
- Đo goodput dựa trên order duy nhất đã verified.
- Đo backlog drain bằng tốc độ hoàn tất hợp lệ, không chỉ ACK rate.

### Kết luận

Một queue có thể được drain nhanh trong khi dữ liệu bị trùng. Chỉ số queue và completion throughput cần được kết hợp với goodput và invariant. Bản sửa chỉ được xem là đạt khi cả backlog, trạng thái task và tác dụng nghiệp vụ đều đúng.

## 17. Xử lý kết quả chưa rõ và quy trình reconciliation

Khi caller timeout, không nên đoán operation đã thất bại. Quy trình xử lý:
1. Tra cứu bằng logical operation ID hoặc idempotency key.
2. Kiểm tra trạng thái commit tại nguồn có thẩm quyền.
3. Kiểm tra side effect downstream.
4. Nếu đã commit, trả lại kết quả cũ.
5. Nếu chưa commit và retry an toàn, tiếp tục theo chính sách.
6. Nếu trạng thái không thể xác định, giữ unresolved và chuyển cho reconciliation.
7. Ghi evidence, owner và thời hạn xử lý.

Không xóa hoặc retry mù các giao dịch unresolved. Với dữ liệu tài chính, inventory hoặc trạng thái có tác dụng thật, cần quy trình sửa chữa được kiểm soát và audit trail.

### Reconciliation không phải sửa số liệu để khớp

Reconciliation phải tìm ra chênh lệch và giải thích nguồn gốc. Không được sửa count, xóa duplicate hoặc tạo bù dữ liệu chỉ để dashboard đạt mục tiêu mà không có bằng chứng và quy trình được phê duyệt.

Mỗi correction cần:
- Mã tham chiếu.
- Nguyên nhân.
- Dữ liệu trước/sau.
- Người hoặc automation thực hiện.
- Bằng chứng nguồn.
- Kết quả kiểm tra invariant sau sửa.

## 18. Những sai lầm thường gặp

**Dùng HTTP success làm goodput.** Response có thể không phản ánh commit hoặc kết quả cuối. Đếm logical operation đã verified.

**Dùng ACK rate làm completion rate.** ACK có thể xảy ra trước commit. Kiểm tra thứ tự ACK/commit.

**Coi queue depth giảm là dữ liệu đã xử lý đúng.** Message có thể bị drop, dead-letter hoặc ACK sớm. Đối chiếu ID và invariant.

**Retry thao tác có side effect mà không có idempotency.** Timeout không cho biết thao tác đã commit hay chưa. Tra cứu trạng thái trước retry.

**Chỉ kiểm tra tổng số bản ghi.** Một bản ghi thiếu và một bản ghi trùng có thể bù nhau. Kết hợp ID-level reconciliation, checksum và invariant.

**Đo drain time bằng attempt throughput.** Retry có thể làm throughput cao giả tạo. Dùng verified goodput.

**Tăng worker vô hạn để xả backlog.** Dependency có thể quá tải và tạo lỗi dữ liệu mới. Giữ concurrency cap và tăng capacity theo bước.

**Không kiểm tra thứ tự cập nhật.** Event cũ có thể ghi đè event mới. Dùng version/sequence và conditional write.

**Bỏ qua kết quả unresolved.** Operation timeout có thể đã commit. Tra cứu bằng ID và giữ trạng thái rõ.

**Chỉ thử happy path.** Lỗi thường xuất hiện sau commit, trước ACK hoặc trong retry. Inject fault quanh các ranh giới transaction.

**Không định nghĩa nguồn dữ liệu có thẩm quyền.** Đối chiếu hai bản sao cùng lỗi có thể cho kết quả khớp giả. Chọn nguồn truth và nguồn độc lập.

**Chỉnh acceptance criteria sau khi thấy kết quả.** Điều này làm mất tính khách quan. Định nghĩa invariant, goodput target và drain deadline trước run.

## 19. Checklist xác minh quá tải không gây sai dữ liệu âm thầm

### Trước khi chạy

- [ ] Logical operation ID, transaction ID và message ID được định nghĩa.
- [ ] Invariant dữ liệu và nguồn có thẩm quyền được xác định.
- [ ] Goodput được định nghĩa là logical operation hoàn tất hợp lệ.
- [ ] Baseline, offered load, admitted rate và completion target được ghi.
- [ ] Queue, retry, ACK và transaction semantics được mô tả.
- [ ] Idempotency key và retention horizon được kiểm tra.
- [ ] Stop condition và fault injection points được xác định.
- [ ] Dataset thử có thể đối soát độc lập.

### Trong quá tải và drain

- [ ] Offered rate, attempt throughput và verified goodput được đo riêng.
- [ ] Queue depth, oldest age, enqueue/completion rate và in-flight được theo dõi.
- [ ] Drain time được ước lượng và đo bằng completion hợp lệ.
- [ ] Retry amplification và duplicate được theo dõi.
- [ ] Permit, connection, worker và dependency không vượt giới hạn an toàn.
- [ ] ACK chỉ xảy ra theo semantics đã định.
- [ ] Fault quanh commit/response/ACK được kiểm tra.
- [ ] Version/order và concurrent update được xác minh.

### Sau khi giảm tải

- [ ] Backlog thuộc thí nghiệm được drain hoặc phân loại rõ.
- [ ] Dead-letter và task quá hạn có owner/action.
- [ ] Mọi logical operation có trạng thái cuối hoặc được đánh dấu unresolved.
- [ ] Không có duplicate side effect ngoài chính sách.
- [ ] Không có missing record hoặc invariant violation.
- [ ] Transaction và dữ liệu được đối soát từ nguồn có thẩm quyền.
- [ ] Goodput và drain time đáp ứng mục tiêu.
- [ ] SLI và resource metrics trở lại dải chấp nhận.
- [ ] Correction, nếu có, có audit trail.
- [ ] Bằng chứng gắn với Experiment ID, Run ID, build/config và fault timeline.

Xác minh quá tải không biến thành sai dữ liệu âm thầm đòi hỏi phải theo dõi một logical operation từ lúc được tạo tới khi có kết quả cuối đã xác minh. Khi goodput được tính theo công việc hợp lệ, backlog được đo bằng tốc độ hoàn tất ròng, retry và ACK tuân thủ idempotency/transaction semantics, đồng thời dữ liệu được đối soát bằng invariant độc lập, nhóm có thể chứng minh hệ thống phục hồi sau quá tải mà không che giấu mất mát, trùng lặp hoặc sai trạng thái nghiệp vụ.
